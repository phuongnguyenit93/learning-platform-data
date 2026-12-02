# Đánh giá định kỳ chương trình privacy

> **Chương:** Quản trị chính sách  
> **Phạm vi module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân, từ mục đích, giảm thu thập, minh bạch và quyền của chủ thể dữ liệu đến quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động. Bài này tập trung vào **cách đánh giá định kỳ chương trình quản trị quyền riêng tư của tổ chức dựa trên bằng chứng**, không chỉ rà soát một chính sách hoặc một tính năng.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **đánh giá định kỳ chương trình privacy** là một vòng kiểm chứng hiệu lực quản trị, không phải việc hằng năm ký lại một chính sách.
2. Phân biệt **theo dõi vận hành liên tục**, **tự đánh giá của đơn vị**, **đánh giá độc lập**, **kiểm toán** và **đánh giá của lãnh đạo**.
3. Xây dựng kế hoạch đánh giá dựa trên **rủi ro, sự thay đổi, nghĩa vụ áp dụng, phạm vi hệ thống, dữ liệu, đối tượng bị ảnh hưởng và năng lực kiểm tra**.
4. Kiểm chứng các chủ đề cốt lõi: **mục đích và data inventory, tối thiểu hóa, thông báo, lựa chọn, quyền, phân quyền, bên nhận, retention/xóa, phân tích/AI, PIA/DPIA, rủi ro và ngoại lệ**.
5. Đọc **KRI/KCI/KPI, mẫu thử và bằng chứng** mà không nhầm “số liệu đẹp”, “không có khiếu nại” hoặc “tỷ lệ đã học chính sách” với sự phù hợp thực tế.
6. Viết **finding, corrective action, owner, hạn nội bộ, điều kiện đóng, rủi ro còn lại và quyết định lãnh đạo** có thể theo dõi.
7. Thiết kế chu trình **đánh giá → quyết định → sửa đổi → kiểm thử lại → theo dõi**, bao gồm kích hoạt đánh giá ngoài lịch khi xuất hiện thay đổi quan trọng.

## 1. Tình huống mở đầu: báo cáo ghi “đã tuân thủ” nhưng không có bằng chứng

Một nền tảng học trực tuyến tổ chức buổi “review privacy năm nay”. Các phòng ban báo cáo:

- **Product:** “Thông báo quyền riêng tư vẫn có trên trang đăng ký.”
- **Engineering:** “API chính đã phân quyền; chưa thấy lỗi nghiêm trọng.”
- **Data:** “Các báo cáo đã bỏ cột họ tên.”
- **Support:** “Đa số yêu cầu của người dùng đã đóng.”
- **Procurement:** “Nhà cung cấp phân tích đã ký hợp đồng.”
- **HR:** “Gần như toàn bộ nhân viên đã hoàn thành khóa đào tạo privacy.”

Buổi họp kết luận **“Chương trình đạt 100%”**. Nhưng một đợt thử có kiểm soát sau đó cho thấy:

1. SDK mới gửi định danh thiết bị và sự kiện học tập tới một endpoint chưa có trong inventory.
2. Trạng thái “không cá nhân hóa” chỉ ẩn gợi ý trên giao diện, còn batch job vẫn sinh đặc trưng.
3. Nhân viên nội dung có thể truy cập báo cáo chi tiết theo tài khoản dù chỉ cần số liệu tổng hợp.
4. Một yêu cầu xóa đã đóng trong ticket, nhưng bản dẫn xuất vẫn còn ở warehouse; sự kiện cũ trong queue có thể tạo lại bản ghi.
5. Báo cáo hoàn thành đào tạo không cho biết nhân viên đã xử lý đúng tình huống thực tế hay chưa.

**Vấn đề không phải mọi người cố ý báo cáo sai.** Họ đang đo những tín hiệu **đầu vào hoặc hình thức**, rồi suy ra kết luận về **hiệu lực kiểm soát** mà chưa kiểm chứng.

Một chương trình privacy có thể có policy, standard, người phụ trách và dashboard đầy đủ nhưng vẫn không đạt mục tiêu nếu dữ liệu thực tế đi ngoài phạm vi, quyền của cá nhân không thực hiện được hoặc sai lệch không được phát hiện và xử lý.

**Câu hỏi trung tâm của bài học:** sau một kỳ vận hành, tổ chức có bằng chứng nào cho thấy những nguyên tắc và nghĩa vụ privacy **đang được thực thi đúng trên các hoạt động xử lý thực**, và điều gì phải thay đổi khi bằng chứng không đủ?

## 2. Đánh giá định kỳ chương trình privacy là gì?

**Đánh giá định kỳ chương trình privacy** là hoạt động lặp lại có cấu trúc để xác định:

- Chương trình có còn **phù hợp** với mục đích, dữ liệu, quy định, đối tượng và rủi ro hiện tại không?
- Những chính sách, standard, control và quy trình có được **triển khai thực tế** không?
- Các biện pháp đó có **hiệu quả** trong tình huống bình thường lẫn lỗi, thay đổi, yêu cầu của cá nhân hoặc sự kiện bất thường không?
- Trách nhiệm, tài nguyên, đào tạo, phối hợp bên nhận và cơ chế báo cáo có **đủ để duy trì** quyền riêng tư không?
- Phát hiện nào cần khắc phục, đánh giá tác động lại, ngừng một hoạt động hoặc đưa ra quyết định có thẩm quyền?

Đánh giá tốt không chỉ trả lời **“có chính sách không?”** mà còn kiểm tra **“chính sách có được chuyển thành hành vi, được đo và được sửa khi sai không?”**

### 2.1. Phân biệt các hoạt động gần nhau

| Hoạt động | Nhịp điệu thường thấy | Mục tiêu và giới hạn |
| --- | --- | --- |
| **Continuous monitoring** | Khi hệ thống hoạt động | Quan sát schema drift, lệnh xóa lỗi, quyền bất thường; không tự thay thẩm định toàn bộ chương trình |
| **Control self-assessment** | Theo lịch và khi có thay đổi | Owner tự kiểm tra control, bằng chứng; có nguy cơ thiên lệch hoặc bỏ sót |
| **Privacy program review** | Định kỳ theo rủi ro | Tổng hợp mức phù hợp, độ bao phủ, hiệu lực, rủi ro và kế hoạch cải tiến |
| **Independent assurance/audit** | Theo kế hoạch hoặc yêu cầu | Đánh giá độc lập hơn về tiêu chí, bằng chứng và phát hiện; phạm vi phải được xác định rõ |
| **Management review** | Theo chu kỳ và tình huống cần quyết định | Lãnh đạo xem kết quả, nguồn lực, ưu tiên, rủi ro và quyết định |
| **PIA/DPIA cho hoạt động cụ thể** | Trước xử lý và khi có thay đổi cần thiết | Đánh giá tác động của một hoạt động; không thay kiểm tra hiệu lực toàn chương trình |

Tổ chức có thể kết hợp một số hoạt động trong một chu kỳ, nhưng phải **phân biệt ai kiểm tra, bằng chứng nào được kiểm tra và quyết định nào được đưa ra**.

### 2.2. “Định kỳ” không có nghĩa cùng một ngày cho tất cả

Nhịp đánh giá cần được lựa chọn theo rủi ro, nghĩa vụ, tốc độ thay đổi và khả năng kiểm chứng. Luồng dữ liệu mới gửi tới vendor có thể cần đánh giá trước khi bật và ngay sau một thay đổi trọng yếu; một quy trình ổn định có thể được kiểm tra theo chu kỳ phù hợp hơn.

Không nên khẳng định rằng **mọi tổ chức phải thực hiện privacy review mỗi 30 ngày** hoặc **một lần/năm luôn đủ**. Những chu kỳ cụ thể phải được phê duyệt theo hoạt động, luật, hợp đồng, kết quả đánh giá và yêu cầu quản trị hiện hành.

## 3. Ba lớp câu hỏi: phù hợp, triển khai, hiệu lực

Một chương trình có thể thất bại ở ba lớp khác nhau:

| Lớp | Câu hỏi | Ví dụ bằng chứng | Rủi ro suy luận sai |
| --- | --- | --- | --- |
| **Design adequacy** | Chính sách/standard thiết kế có đúng mục đích và nghĩa vụ không? | Review phạm vi, yêu cầu, quyền, data map và thẩm định | Chính sách đẹp có thể không áp dụng đúng hoạt động thật |
| **Implementation** | Các kiểm soát có được triển khai ở những hệ thống liên quan? | Cấu hình, schema, deployment, role matrix, workflow | Có code/config không có nghĩa control được bật hoặc không bị bypass |
| **Operating effectiveness** | Kiểm soát có hoạt động trong điều kiện thực, kể cả trường hợp lỗi? | Negative/E2E tests, kết quả job, mẫu vận hành, vendor ack, audit | Một test thành công không tự bao phủ mọi thời gian, tenant hoặc bản sao |

### 3.1. Ví dụ theo ba lớp

**Yêu cầu:** người học thay đổi lựa chọn về cá nhân hóa.

1. **Thiết kế:** policy/notice nêu phạm vi lựa chọn, standard định nghĩa những luồng phải cập nhật.
2. **Triển khai:** frontend lưu trạng thái; gateway, batch, consumer và vendor tích hợp trạng thái khi cần.
3. **Hiệu lực:** trong kịch bản test có event chờ, người học đổi lựa chọn; dữ liệu không tiếp tục được xử lý ngoài phạm vi còn được phép; hệ thống phản hồi trung thực.

Nếu chỉ thấy nút bật/tắt hoạt động, **chưa thể kết luận** mục đích xử lý đã dừng xuyên pipeline.

### 3.2. Cách viết câu kết luận đúng độ tin cậy

**Không phù hợp:**

> “Đã kiểm toán 100%, chương trình hoàn toàn tuân thủ mọi quy định.”

**Cụ thể hơn:**

> “Trong phạm vi review các luồng sự kiện học tập đã chọn và những tiêu chí được thẩm định, thử nghiệm phân quyền trên hai tenant đạt; kiểm tra xóa dữ liệu tại warehouse còn một finding, chưa có bằng chứng khắc phục. Kết luận này không bao phủ nhà cung cấp mới và các hệ thống ngoài mẫu.”

Một kết luận tốt chỉ ra **phạm vi, tiêu chí, phương pháp, bằng chứng, ngoại lệ, giới hạn và hành động tiếp theo**.

## 4. Xác định mục tiêu và ranh giới của đợt đánh giá

### 4.1. Những câu hỏi khởi tạo

Trước khi lấy mẫu, nhóm đánh giá cần biết:

1. **Tại sao review?** Kiểm tra định kỳ, thay đổi luật, một rủi ro trọng yếu, finding chưa đóng, mua lại hệ thống hay sự cố?
2. **Đối tượng:** người học, giảng viên, nhân viên, khách hàng B2B, người ngoài nền tảng hoặc nhóm đặc thù nào?
3. **Phạm vi hoạt động:** tạo tài khoản, lưu tiến độ, gợi ý, analytics, marketing, hỗ trợ, thanh toán, báo cáo, tuyển sinh?
4. **Hệ thống:** app, API, database, queue, cache, warehouse, log, backup, file export, vendor và những thành phần phụ thuộc?
5. **Thời gian:** trạng thái tại một ngày, các sự kiện trong một khoảng, các release giữa hai kỳ đánh giá?
6. **Tiêu chí:** luật và điều kiện áp dụng đã thẩm định, policy, standard, hợp đồng, biện pháp trong PIA và quyết định rủi ro?
7. **Bằng chứng:** ai cung cấp, nơi lưu, mức truy cập, cách lấy mẫu và đối chiếu độ tin cậy?
8. **Giới hạn:** nhóm hệ thống nào chưa được kiểm tra, điều gì do vendor xác nhận, điều gì chỉ được mock?

Không cần rà soát **mọi bảng ở mọi kỳ**, nhưng phần không rà soát phải được **nêu rõ** và có lý do.

### 4.2. Phạm vi theo các lớp

| Lớp phạm vi | Thành phần | Lý do |
| --- | --- | --- |
| **Tổ chức** | Policy owner, governance committee, budgets, training, risk decision | Trách nhiệm và nguồn lực |
| **Hoạt động xử lý** | Purpose, nguồn dữ liệu, nhóm cá nhân, cơ sở/điều kiện | Hợp lệ, phù hợp và đúng kỳ vọng |
| **Kiểm soát kỹ thuật** | Access, schema, logs, lifecycle, integration, DSAR | Biện pháp đang chạy |
| **Đối tác** | Vendor, processor, subprocessor, bên nhận | Chuỗi trách nhiệm, chia sẻ và quyền |
| **Trải nghiệm người dùng** | Notice, lựa chọn, kênh quyền, hỗ trợ | Người có dữ liệu hiểu và hành động được |
| **Đầu ra phân tích** | Score, nhóm, quyết định và báo cáo | Rủi ro suy luận và sử dụng tiếp |

## 5. Lập lịch đánh giá dựa trên rủi ro và sự kiện kích hoạt

### 5.1. Nguyên tắc lựa chọn nhịp

Mức độ giám sát và tần suất review có thể tăng khi:

- Hoạt động xử lý **quy mô lớn**, dữ liệu nhạy cảm hoặc suy luận tác động đáng kể.
- Có nhiều hệ thống phân tán, bên nhận, bản sao và khó xóa/kiểm chứng.
- Có người dễ bị tổn thương hoặc quyết định ảnh hưởng cơ hội, quyền lợi.
- Từng có finding nghiêm trọng, lỗi lặp lại hoặc rủi ro còn lại cao.
- Hệ thống phát hành thường xuyên, thay SDK, model hoặc mục đích.
- Bằng chứng yếu, vendor chưa đáp ứng yêu cầu hoặc inventory chưa đầy đủ.

Một chức năng mới có thể cần **review trước release**, theo dõi chặt hơn sau khi vận hành hợp lệ rồi chuyển sang chu kỳ ổn định; thời điểm cụ thể do tổ chức quyết định trên cơ sở đánh giá và yêu cầu áp dụng.

### 5.2. Nhịp review ví dụ theo lớp

| Hoạt động | Cơ chế đề xuất | Trigger ngoài lịch |
| --- | --- | --- |
| Kiểm tra event contract và outbound endpoint | Tự động theo build/runtime và xem xu hướng | Thêm SDK, consumer hoặc trường |
| Tình trạng DSAR và job retention | Theo dõi vận hành, báo cáo cho owner | Có lỗi gần mốc xử lý, job thất bại, backlog bất thường |
| Vendor processing register | Rà soát theo rủi ro và chu kỳ hợp đồng | Thay vendor/subprocessor, mục đích, nơi xử lý |
| Notice và lựa chọn | Test trước thay đổi UI/purpose, rà soát chu kỳ | Thêm mục đích, thiết lập mặc định, quyền mới |
| Model/profiling | Review theo phiên bản, tác động và sử dụng output | Đổi feature, ngưỡng, nhóm người nhận hoặc dùng score cho quyết định |
| Privacy program review | Tập hợp findings, KRI/KCI và control evidence theo lịch quản trị | Sự cố, thay đổi nghĩa vụ, nhiều finding chưa đóng |
| Management review | Theo lịch quản trị với đầu vào đủ | Rủi ro vượt thẩm quyền hoặc cần quyết định nguồn lực |

### 5.3. Những trigger không nên đợi kỳ định kỳ

- Phát hiện truy cập chéo tenant hoặc dữ liệu được gửi ngoài bên nhận đã duyệt.
- Quy trình lựa chọn hoặc quyền được công bố nhưng không có hiệu lực.
- Dữ liệu cá nhân xuất hiện ở một kho/log/bản xuất ngoài inventory.
- Một vendor thay điều kiện sử dụng dữ liệu, nơi lưu hoặc nhà thầu phụ.
- Dùng mô hình đã có cho mục đích mới có tác động lớn hơn.
- Điều khoản pháp lý hoặc hợp đồng liên quan thay đổi và được xác định có ảnh hưởng.
- Sự cố, khiếu nại có căn cứ, dữ liệu tái xuất hiện sau xóa hoặc rủi ro từ backup restore.

**Đánh giá định kỳ là lưới an toàn bổ sung**, không phải lý do trì hoãn xử lý một rủi ro đang xảy ra.

## 6. Trách nhiệm và tính độc lập của người đánh giá

### 6.1. Phân công theo đối tượng

| Vai trò | Cần thực hiện |
| --- | --- |
| **Privacy program owner** | Xác định kế hoạch, điều phối tổng thể, đề xuất cải tiến và báo cáo |
| **Product/business owner** | Xác nhận mục đích, hệ quả, thay đổi nghiệp vụ và rủi ro tới người dùng |
| **Engineering/data owner** | Data map, source of truth, schema, pipeline, model và bằng chứng triển khai |
| **Security/Operations** | Phân quyền, logging an toàn, retention, backup, incident và kiểm thử |
| **Privacy/Legal** | Đối chiếu nghĩa vụ áp dụng, thông báo, quyền, điều kiện và ngoại lệ |
| **Vendor/procurement owner** | Bên nhận, hợp đồng, phụ thuộc, bằng chứng bên xử lý và thay đổi |
| **Rights/Support team** | Kênh tiếp nhận, xác minh, xử lý quyền, phản hồi và dữ liệu ticket |
| **Assurance/auditor khi có** | Kiểm tra khách quan hơn về scope, test, bằng chứng, kết luận và giới hạn |
| **Lãnh đạo có thẩm quyền** | Phê duyệt ưu tiên, nguồn lực, xử lý rủi ro và thay đổi chương trình |

### 6.2. Ba tuyến đánh giá thực tế

Đội vận hành có thể **tự đánh giá** trước để xác định điểm yếu. Một nhóm khác đủ chuyên môn có thể **kiểm chứng mẫu** về việc kiểm soát hoạt động. Với phạm vi quan trọng hoặc nghĩa vụ cụ thể, hoạt động **assurance độc lập** cần được tổ chức theo chức năng và mức độ độc lập phù hợp.

Không nên để một người vừa cấu hình quyền truy cập, vừa chọn mẫu, vừa tuyên bố “độc lập xác nhận không có lỗ hổng” mà không nêu giới hạn.

Độc lập không phải chỉ là khác tên phòng ban; cần xem **khả năng truy cập bằng chứng, thẩm quyền đưa finding, xung đột lợi ích, áp lực tiến độ và cơ chế báo cáo**.

### 6.3. Ai chịu trách nhiệm cuối?

Việc giao privacy team tổ chức đánh giá **không tự chuyển toàn bộ trách nhiệm thực thi** khỏi product, engineering, data và vendor owners. Cần có **một owner cho mỗi hành động khắc phục**, và một đầu mối quản trị rủi ro liên bộ phận khi nhiều hệ thống liên quan.

## 7. Phương pháp đánh giá: từ tiêu chí đến bằng chứng

### 7.1. Quy trình chuẩn

~~~~mermaid
flowchart TD
    A[Xác định mục tiêu / luật / chuẩn / rủi ro] --> B[Phạm vi và kế hoạch đánh giá]
    B --> C[Data inventory / evidence inventory]
    C --> D[Phỏng vấn, walkthrough, chọn mẫu]
    D --> E[Đối chiếu cấu hình / test / bằng chứng vận hành]
    E --> F[Đánh giá thiết kế, triển khai, hiệu lực]
    F --> G{Khoảng trống hay bất định?}
    G -->|Có| H[Finding / yêu cầu bổ sung bằng chứng]
    G -->|Không| I[Nhận định có giới hạn phạm vi]
    H --> J[CAPA: owner, hạn, nghiệm thu]
    I --> K[Management review]
    J --> K
    K --> L[Quyết định và phân bổ nguồn lực]
    L --> M[Khắc phục, kiểm thử lại]
    M --> N[Theo dõi KRI/KCI và trigger]
    N --> B
~~~~

**CAPA** ở đây là *Corrective and Preventive Action* — hành động khắc phục nguyên nhân và phòng ngừa tái diễn. Đóng một ticket không tự đồng nghĩa CAPA đã có hiệu lực.

### 7.2. Những nguồn bằng chứng

| Nguồn | Có thể chứng minh | Điều không được tự suy ra |
| --- | --- | --- |
| Policy/standard phiên bản hiệu lực | Yêu cầu đã được ban hành trong phạm vi | Yêu cầu đã được thực thi |
| Processing register/data inventory | Luồng được khai báo và owner | Runtime chỉ có đúng những luồng đã khai báo |
| Source code và cấu hình | Có logic hoặc cấu hình dự kiến | Luôn được bật ở production và không bị bypass |
| Kết quả test có version/scope | Hành vi đã được kiểm tra trong trường hợp cụ thể | Bao phủ mọi dữ liệu hoặc mọi tenant |
| Dashboard KRI/KCI | Xu hướng của chỉ số có định nghĩa | Không có việc ngoài hệ thống giám sát |
| Ticket thực hiện quyền | Có quy trình tiếp nhận và trạng thái | Tất cả hệ thống/vender đã thực hiện đúng |
| Hợp đồng/vendor attestation | Một số nghĩa vụ và tuyên bố của vendor | Nhà cung cấp thực hiện đúng mọi luồng hiện hữu |
| Phản hồi của người dùng | Rủi ro hoặc trở ngại cụ thể | Không có phản hồi thì không có vấn đề |
| Incident/exception register | Các phát hiện đã được ghi | Không tồn tại sự cố hoặc ngoại lệ chưa phát hiện |

### 7.3. Walkthrough giúp phát hiện sai khác

Đối với một người học giả lập:

1. Tạo tài khoản, xem thông báo và trạng thái cài đặt mặc định.
2. Kích hoạt một chức năng xử lý cụ thể.
3. Theo luồng dữ liệu qua request, event, consumer, warehouse và vendor sandbox.
4. Xem ai đọc được bản ghi/báo cáo, kể cả qua API hoặc tệp export.
5. Thử thay lựa chọn và gửi yêu cầu sửa/xóa thuộc phạm vi thẩm định.
6. Mô phỏng retry, sự kiện cũ hoặc restore trong môi trường an toàn.
7. Đối chiếu phản hồi hiển thị với trạng thái thực tế ở từng hệ thống.

Một walkthrough E2E thường cung cấp bằng chứng mạnh hơn việc chỉ hỏi **“quy trình này có không?”** nhưng vẫn cần chú thích phạm vi mẫu.

## 8. Chọn mẫu và kiểm soát thiên lệch trong đánh giá

Không phải mọi tổ chức đủ nguồn lực kiểm tra mọi event và mọi yêu cầu. Chọn mẫu giúp đi sâu nhưng phải tránh **chọn toàn trường hợp dễ**.

### 8.1. Các tầng mẫu hữu ích

| Nhóm mẫu | Nội dung |
| --- | --- |
| **Theo loại dữ liệu** | Hồ sơ, tiến độ, dữ liệu quan sát, suy luận, dữ liệu từ vendor |
| **Theo mục đích** | Vận hành dịch vụ, gợi ý, báo cáo, tiếp thị, hỗ trợ |
| **Theo hệ thống** | Primary DB, queue, cache, warehouse, search, log, export, backup |
| **Theo quyền** | Người dùng, support, giảng viên, marketing, service account, vendor |
| **Theo thay đổi** | Feature mới, schema mới, model version, vendor mới |
| **Theo loại yêu cầu** | Truy cập, sửa, xóa, hạn chế, phản đối, chuyển dữ liệu nếu áp dụng |
| **Theo kết quả** | Thành công, thất bại, pending, ngoại lệ, trường hợp đến muộn |
| **Theo đối tượng** | Tenant/region hoặc nhóm người chịu tác động khác nhau |

### 8.2. Chọn mẫu có trọng số rủi ro

Có thể kết hợp:

- **Mẫu ngẫu nhiên** trong một tổng thể đã định nghĩa.
- **Mẫu mục tiêu** tại các điểm có rủi ro cao, ngoại lệ, thay đổi mới hoặc lỗi cũ.
- **Mẫu tiêu cực (negative)** để kiểm tra khả năng truy cập trái quyền hoặc xử lý sai phạm vi.
- **Mẫu cực trị**: dữ liệu cũ, bản ghi có nhiều bên nhận, yêu cầu nhiều bước, vendor timeout, queue replay.

Cần ghi: **tổng thể, tiêu chí chọn, số mẫu, khoảng thời gian, mức độ đại diện và giới hạn suy rộng**. Không thể kết luận “toàn bộ chương trình đạt” chỉ từ một vài happy-path cases.

### 8.3. Xác minh mẫu thật sự kiểm tra điều cần kiểm tra

Khi thử xóa trong warehouse, cần xác minh fixture **đã từng tồn tại ở warehouse**. Nếu warehouse ban đầu không có dữ liệu A, test “sau xóa không thấy A” có thể PASS giả.

Khi thử quyền chéo tenant, phải tạo **hai tenant và hai người dùng có dữ liệu phân biệt**; nếu mọi test đều chạy với quyền admin, test không phản ánh quyền thực.

Khi đánh giá nhà cung cấp, không suy kết quả từ stub luôn trả thành công; phải ghi rõ **đã mock**, và có kế hoạch xác minh tích hợp thật trong phạm vi được phép.

### 8.4. Bảo vệ dữ liệu trong lúc đánh giá

Quá trình đánh giá không nên trở thành hoạt động sao chép hồ sơ cá nhân sang spreadsheet, ticket và hệ thống báo cáo không có kiểm soát.

- Ưu tiên dữ liệu tổng hợp hoặc tài khoản kiểm thử.
- Dùng bằng chứng tham chiếu, hash/ID được kiểm soát và mô tả phạm vi thay vì đính toàn bộ record.
- Hạn chế quyền đọc kết quả review; xác định nơi lưu và retention cho evidence.
- Không nhập dữ liệu thật vào công cụ AI/đối tác chỉ để nhờ tóm tắt findings khi chưa thẩm định điều kiện xử lý.
- Khi phải kiểm tra dữ liệu thật trong phạm vi có căn cứ, dùng biện pháp giảm thiểu và quyền tương xứng.

**Hash hoặc mã tham chiếu không tự là dữ liệu ẩn danh** khi có thể liên kết lại với cá nhân.

## 9. Kiểm tra quản trị mục đích và data inventory

Đây là nền tảng cho phần lớn đánh giá: nếu không biết dữ liệu đang đi đâu, khó kiểm chứng quyền, lưu giữ và chia sẻ.

### 9.1. Những câu hỏi cần trả lời

1. Có **danh mục mục đích xử lý** theo hoạt động và owner không?
2. Mỗi hoạt động có mô tả **nhóm cá nhân, loại dữ liệu, nguồn, người nhận và vòng đời**?
3. Có xác định điều kiện/cơ sở xử lý theo luật áp dụng bằng thẩm định phù hợp?
4. Dữ liệu từ SDK, log, queue, backup, export, bên nhận và dữ liệu suy luận có được kiểm kê?
5. Có bằng chứng data map được cập nhật khi thêm mục đích, model, consumer hoặc vendor?
6. Có kiểm tra việc **dùng lại dữ liệu** ngoài mục đích ban đầu?

### 9.2. Phương pháp đối chiếu ngược

Không chỉ đi **từ danh mục xuống code**. Hãy đi ngược:

1. Chọn một event/endpoint/SDK đang chạy.
2. Xem payload thật bằng dữ liệu được phép.
3. Tìm **purpose ID, nguồn, owner, người nhận, retention** trong inventory.
4. Kiểm tra thông báo và điều kiện tương ứng.
5. Ghi finding nếu luồng không có trong bản đồ, ngay cả khi không thấy sự cố bảo mật.

Hệ thống có thể có tất cả các dòng được khai báo, nhưng vẫn có **luồng chưa khai báo**. Chính phép đối chiếu ngược giúp giảm điểm mù.

### 9.3. Ví dụ

| Phát hiện | Chỉ số hình thức | Thử thực tế | Kết luận |
| --- | --- | --- | --- |
| “Inventory 100% hoàn chỉnh” | Toàn bộ trường bắt buộc trong spreadsheet đã điền | SDK gửi thêm user agent/ID thiết bị sang endpoint mới | Độ đầy đủ của biểu mẫu khác độ đầy đủ luồng thực |
| “Mọi service có owner” | Mỗi repository có một nhóm code owner | Warehouse có bảng dẫn xuất do job cũ tạo, không ai quản lý retention | Owner code chưa đủ cho owner dữ liệu |
| “Mọi dữ liệu đã giả danh” | Không có email trong bảng phân tích | Account_ref vẫn nối được với hồ sơ ở nguồn khác | Giả danh không đồng nghĩa ẩn danh |

## 10. Kiểm tra chính sách, standard và sự minh bạch

### 10.1. Đánh giá tài liệu theo tính hiệu lực

- Tài liệu có **owner, phiên bản, ngày hiệu lực, phạm vi, người phê duyệt**?
- Phần yêu cầu bắt buộc có đủ rõ để biết ai phải làm gì, khi nào, bằng chứng nào?
- Có mâu thuẫn giữa policy nội bộ, standard, procedure, hợp đồng và lời hứa với người dùng?
- Nhân viên thuộc nhóm liên quan có tìm đúng **bản đang hiệu lực**, không dùng bản cũ?
- Đã kiểm tra tác động từ thay đổi luật, dịch vụ hoặc vendor?
- Có ngoại lệ quá hạn hoặc không được duyệt theo thẩm quyền?

### 10.2. Đối chiếu privacy notice với runtime

Một notice có thể được viết rõ và được phê duyệt từ trước nhưng **trở nên thiếu chính xác khi sản phẩm đổi cách thu hoặc dùng dữ liệu**.

Chọn các hoạt động có tác động để xác minh:

| Mục cần kiểm tra | Câu hỏi E2E |
| --- | --- |
| **Nhóm dữ liệu** | UI nói thu gì, request và SDK gửi thật những trường nào? |
| **Mục đích** | Có consumer/model/báo cáo dùng ngoài mục đích mô tả không? |
| **Người nhận** | Endpoint và bên nhận có khớp thông tin được cung cấp không? |
| **Quyết định tự động** | Output là gợi ý hay có thể làm thay đổi quyền lợi/cơ hội? |
| **Lưu giữ** | Tiêu chí nêu ra có được job/cấu hình thực thi không? |
| **Quyền/lựa chọn** | Người dùng có thể tìm kênh, thay lựa chọn và nhận kết quả thật? |

Không được dùng một bản notice dài để **thay thế việc giảm thu thập trái phạm vi hoặc sửa một luồng không được phép**.

### 10.3. Đào tạo và hiểu chính sách

“100% đã bấm xác nhận đã đọc” đo **tỷ lệ hoàn thành một bước**, không đo người thực hiện xử lý đúng.

Thử các tình huống theo vai trò:

- Developer biết phải làm gì khi thêm trường vào event?
- Product nhận diện mục đích tiếp thị mới từ dữ liệu tiến độ?
- Support có biết cách tiếp nhận người dùng muốn sửa kết quả dự đoán?
- Procurement có nhận diện vendor gửi dữ liệu ra nơi khác?
- Data scientist biết score của mô hình cũ không tự được phép dùng để từ chối học bổng?

Đo hiệu quả bằng **hành vi và bằng chứng**, không chỉ điểm quiz hoặc số lần đăng nhập LMS.

## 11. Kiểm tra thực hiện quyền của chủ thể dữ liệu

Một chương trình thường có kênh yêu cầu nhưng rủi ro nằm ở **phần thực thi phía sau**.

### 11.1. Kiểm tra hành trình E2E

~~~~mermaid
flowchart TD
    U[Người có dữ liệu] --> I[Tiếp nhận và phân loại]
    I --> V[Xác minh tương xứng / đại diện]
    V --> S[Đánh giá phạm vi, điều kiện, ngoại lệ]
    S --> M[Đối chiếu data map]
    M --> DB[(Nguồn / bản dẫn xuất)]
    M --> Q[(Queue / cache / log)]
    M --> X[Vendor / export / backup]
    DB --> R[Đối soát và xác minh]
    Q --> R
    X --> R
    R --> O[Phản hồi qua kênh được bảo vệ]
    O --> E[Evidence / theo dõi việc còn mở]
~~~~

Sơ đồ chỉ mô tả các điểm phải xét, **không có nghĩa mọi loại yêu cầu đều được xử lý giống nhau ở mọi hệ thống**, hoặc mọi dữ liệu nhất thiết bị xóa.

### 11.2. Ma trận kiểm tra

| Loại yêu cầu | Kiểm chứng cần thực hiện nếu thuộc phạm vi | Lỗi thường gặp |
| --- | --- | --- |
| **Truy cập** | Xác minh đúng người, trả đúng phạm vi và bảo vệ dữ liệu người khác | Link tải lộ dữ liệu; bản trả thiếu dữ liệu dẫn xuất |
| **Sửa** | Nguồn có thẩm quyền, đồng bộ/giới hạn bản liên quan | Event cũ ghi đè giá trị mới |
| **Xóa** | Xác định điều kiện/ngoại lệ, xử lý bản thuộc phạm vi, chống tái tạo | Đóng ticket khi DB chính đã xóa |
| **Hạn chế/phản đối** | Mục đích và xử lý tương ứng ngừng hoặc đổi đúng điều kiện | Consumer tiếp tục dùng danh sách cũ |
| **Rút lại đồng ý** | Kiểm tra activity thực sự dựa vào đồng ý và trạng thái xuyên pipeline | UI đổi nhưng SDK/job vẫn thu thập |
| **Chuyển dữ liệu** | Đúng phạm vi, định dạng/kênh theo quyền áp dụng | Lộ file hoặc dữ liệu người khác trong bản xuất |
| **Quyết định tự động** | Thẩm định quyền/biện pháp, can thiệp và phản hồi thực chất khi áp dụng | Người duyệt chỉ bấm xác nhận hình thức |

### 11.3. Kiểm tra thời hạn một cách đúng đắn

Không đưa ra một **thời hạn pháp lý toàn cầu**. Reviewer cần xác định khung pháp luật, loại quyền, điều kiện, mốc tính và ngoại lệ/gia hạn được phép; sau đó so từng case với **quy tắc đã được thẩm định**.

Những phép đo hữu ích:

- Số yêu cầu theo loại và trạng thái.
- Số yêu cầu chưa xác minh, chờ bên nhận, đã quá hạn theo quy tắc áp dụng.
- Số case có phần tác vụ hoàn tất nhưng bằng chứng chưa đủ.
- Mẫu phản hồi có đúng kết quả thật và giải thích phần không được đáp ứng?

Không dùng “90% ticket đã đóng” làm bằng chứng 90% yêu cầu đã được xử lý đúng.

## 12. Kiểm tra retention, deletion và dữ liệu tái xuất hiện

### 12.1. Những nơi dễ bị bỏ qua

| Nơi lưu | Rủi ro | Bằng chứng cần xem |
| --- | --- | --- |
| **Primary DB** | Bản ghi không kết thúc theo lịch | Policy/record và test lifecycle |
| **Replica/search index** | Dữ liệu cũ tiếp tục được trả về | Độ trễ, quyền truy cập và invalidate |
| **Message broker/retry/DLQ** | Event cũ chứa PII hoặc tái tạo record | Topic retention, replay behavior, version checks |
| **Warehouse/BI** | Bản dẫn xuất và report còn định danh | Bảng map, quyền drill-down, đối soát và lịch lưu |
| **Cache** | Thông tin cũ còn được phân phối | TTL, key mapping, logic xóa/hạn chế |
| **Log/monitoring** | Payload lỗi và debug chứa PII quá mức | Sample log an toàn, quyền và retention |
| **Export/email/shared folders** | Bản CSV/PDF đã phát tán | Inventory và khả năng giới hạn/thu hồi trong phạm vi kiểm soát |
| **Backup/snapshot** | Khôi phục làm xuất hiện dữ liệu cũ | Lịch giữ, quyền restore, post-restore reconciliation |
| **Vendor/subprocessor** | Bản lưu và xử lý ngoài hệ thống chính | Thỏa thuận, quy trình quyền và xác nhận phù hợp |

### 12.2. Xóa đúng phạm vi, không hứa điều không thể kiểm chứng

Đánh giá phải phân biệt:

1. Dữ liệu thuộc yêu cầu và điều kiện được xử lý xóa/hạn chế.
2. Dữ liệu có căn cứ lưu trong phạm vi ngoại lệ và **không được sử dụng tiếp ngoài điều kiện**.
3. Dữ liệu tại nơi đang chờ xóa/đối soát.
4. Bản đã gửi cho bên khác cần cơ chế phối hợp theo trách nhiệm.
5. Backup có lịch vòng đời và kiểm soát khôi phục riêng.

Không chấm lỗi tự động chỉ vì một bản backup được lưu theo lịch đã thẩm định; cũng không bỏ qua nó khỏi review chỉ vì không thể truy vấn trực tiếp.

### 12.3. Kiểm thử data resurrection

Một bài test hữu ích:

1. Seed hồ sơ A tại nguồn và một event cũ ở queue.
2. Thực hiện xử lý xóa/sửa/hạn chế trong phạm vi được phê duyệt.
3. Xác nhận dữ liệu hoặc trạng thái mới ở các nguồn cần kiểm tra.
4. Replay event cũ hoặc restore sandbox snapshot.
5. Kiểm tra không tái sử dụng dữ liệu trái trạng thái hiện hành.
6. Ghi nhận phần nào đã giả lập và bằng chứng nào cần ở môi trường đại diện.

Kết quả kiểm thử nên gắn với **model/version, queue policy, consumer và thời điểm**, không chỉ một nhãn PASS chung.

## 13. Kiểm tra bên nhận, vendor và chuỗi chia sẻ

### 13.1. Review vendor không chỉ là hợp đồng

Đánh giá chương trình cần xác minh:

- Danh mục bên nhận và vai trò xử lý có **đúng luồng thực tế** không?
- Payload và metadata được gửi tới vendor là gì; có trường phát sinh khi lỗi?
- Những hoạt động sử dụng tiếp nào được phép hoặc bị hạn chế?
- Subprocessor, nơi lưu/chuyển dữ liệu và điều kiện liên quan đã được xem xét?
- Vendor có quy trình tiếp nhận/cung cấp bằng chứng về yêu cầu quyền, retention, kết thúc hợp đồng và sự cố?
- Khi vendor lỗi hoặc không phản hồi, tổ chức có owner/escalation và báo cáo trạng thái trung thực?

### 13.2. Phân biệt bằng chứng bên nhận

| Trạng thái | Có thể biết | Chưa đủ để kết luận |
| --- | --- | --- |
| **Request sent** | Đã gửi yêu cầu xử lý | Vendor đã thực hiện |
| **Accepted/acknowledged** | Vendor nhận yêu cầu | Tất cả dữ liệu trong phạm vi đã được xử lý |
| **Completed claimed** | Vendor nói đã hoàn tất | Đã xác minh độc lập mọi bản sao |
| **Verified per approved method** | Có đối soát hoặc xác nhận phù hợp phương pháp được chấp thuận | Không còn rủi ro nào ngoài phạm vi đã đánh giá |

Những phần không có quyền truy cập trực tiếp phải ghi **phương pháp assurance và giới hạn bằng chứng**, không viết “toàn bộ dữ liệu đã được xóa ở mọi nơi” khi chỉ nhận một email thông báo.

### 13.3. Khi vendor thay đổi

Thêm SDK hoặc đổi nhà cung cấp không chỉ thay một dòng trong danh sách. Nó có thể làm thay đổi **người nhận, quyền, địa điểm, retention, mục đích, lựa chọn và nghĩa vụ hợp đồng**. Review phải kiểm tra cả cấu hình runtime và thông báo tới người dùng khi cần, không chỉ bản hợp đồng có chữ ký.

## 14. Kiểm tra analytics, mô hình và quyền riêng tư từ thiết kế

Một chương trình đang sử dụng phân tích/AI cần bổ sung câu hỏi về **dữ liệu suy luận và tác động của đầu ra**, không chỉ bảo mật nguồn dữ liệu.

### 14.1. Các điểm cần rà soát

| Chủ đề | Câu hỏi |
| --- | --- |
| **Training và inference** | Dữ liệu dùng huấn luyện có mục đích/điều kiện khác với khi phục vụ dự đoán không? |
| **Feature/label** | Có biến proxy hoặc nhãn sai, thiếu ngữ cảnh người dùng không? |
| **Output** | Score, nhãn, embedding có liên kết đến cá nhân, lưu/chia sẻ ở đâu? |
| **Recipients** | Giảng viên, marketing, bên tuyển sinh dùng output theo quyền/mục đích nào? |
| **Impact** | Gợi ý có thể bỏ qua hay quyết định ảnh hưởng cơ hội/quyền lợi? |
| **Quality** | Accuracy có che false positive/negative hoặc sai lệch theo nhóm không? |
| **Explainability** | Có giải thích trung thực, phản hồi và sửa dữ liệu khi cần không? |
| **Human oversight** | Có đánh giá độc lập thực chất nếu biện pháp bảo vệ áp dụng yêu cầu? |
| **Lifecycle** | Training snapshot, feature store, log, output và model artifact có retention và quyền? |
| **Change management** | Thay model/feature/ngưỡng/mục đích có kích hoạt review lại? |

### 14.2. Một thay đổi mục đích dễ bị bỏ sót

Giả sử năm trước mô hình dùng tiến độ để gợi ý bài ôn; năm nay đội tuyển sinh muốn dùng cùng score để ưu tiên học bổng. **Không đổi code** vẫn có thể là **thay đổi mục đích và tác động đáng kể**.

Đánh giá định kỳ phải kiểm tra **ai thực sự sử dụng output** chứ không chỉ version mô hình. Có thể cần xem lại điều kiện xử lý, quyền, minh bạch, PIA/DPIA và biện pháp giám sát theo phạm vi pháp luật áp dụng.

### 14.3. Không kết luận công bằng từ một metric

“Mô hình chính xác 95%” chưa nói rõ nhãn được xác định thế nào, sai ở nhóm nào, có ảnh hưởng bất lợi gì hay điểm nội bộ có phải xác suất hiệu chỉnh không. Risk review cần đặt metric vào **quyết định cụ thể và hệ quả tới cá nhân**.

## 15. KRI, KCI và KPI: đo đúng chất lượng chương trình

Một privacy scorecard chỉ hữu ích nếu mỗi chỉ số có **định nghĩa, nguồn, phạm vi, mẫu số, xu hướng, ngưỡng phản ứng và người chịu trách nhiệm**.

### 15.1. Phân biệt ba loại

| Loại | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **KRI (Key Risk Indicator)** | Tín hiệu nào cho thấy rủi ro tăng? | Luồng dữ liệu ngoài inventory, backlog yêu cầu quyền có nguy cơ trễ |
| **KCI (Key Control Indicator)** | Kiểm soát có được bao phủ và hoạt động không? | Phần trăm API nhạy cảm có negative test đang đạt |
| **KPI (Key Performance Indicator)** | Quy trình hoạt động hiệu quả thế nào? | Thời gian trung bình để hoàn thành một bước xử lý |

Số lượng policy được phê duyệt là **output quản trị**, không tự là chỉ số về tác động tới cá nhân.

### 15.2. Ma trận scorecard

| Chỉ số | Cách đo/nguồn | Chủ sở hữu | Giới hạn diễn giải |
| --- | --- | --- | --- |
| **Coverage của inventory** | Hoạt động phát hiện có record hợp lệ / hoạt động đã phát hiện trong phạm vi | Data governance | Không thể chứng minh không có luồng chưa phát hiện |
| **Unreviewed data flows** | Số endpoint/consumer mới có PII chưa được thẩm định | Platform + Privacy | Phụ thuộc phát hiện runtime |
| **Notice/runtime mismatch** | Số mismatch xác nhận trong mẫu chức năng đã kiểm | Product + Privacy | Chỉ đại diện cho mẫu đã chọn |
| **Negative access test coverage** | API/purpose trọng yếu có test quyền đạt / tổng API/purpose thuộc phạm vi | Security + QA | Test không thay thế phát hiện lỗi ngoài kịch bản |
| **Rights backlog at risk** | Yêu cầu gần/vượt mốc theo chính sách áp dụng | Rights operations | Phải phân biệt loại quyền, điều kiện và ngoại lệ |
| **Vendor evidence aging** | Số vendor có hồ sơ quá hạn rà soát theo kế hoạch | Vendor owner | Hợp đồng hiện hành không chứng minh runtime đúng |
| **Retention verification** | Kho thuộc scope có lifecycle được kiểm chứng / tổng kho thuộc scope | Data/SRE | Chính sách trên giấy không đủ |
| **Data resurrection events** | Trường hợp tái xuất hiện trái trạng thái sau xử lý | Data platform | Không có cảnh báo có thể do thiếu test hoặc giám sát |
| **Overdue high-risk findings** | Finding trọng yếu quá mốc có căn cứ được duyệt | Program owner | Mốc nội bộ không tự là deadline pháp lý |
| **Repeat findings** | Finding tương tự tái diễn sau khi đóng CAPA | Governance/Assurance | Cần phân loại nguyên nhân gốc, không chỉ đếm |
| **Training effectiveness** | Tỷ lệ xử lý tình huống đúng trong bài thử theo vai trò | HR + Owners | Tình huống giả không chứng minh mọi hành vi thật |
| **Model-purpose drift** | Trường hợp output bị dùng ngoài mục đích model đã duyệt | Data + Product | Phụ thuộc khả năng phát hiện consumer/bên nhận |

### 15.3. Định nghĩa mẫu số trước khi dùng tỷ lệ

Chỉ số “95% hệ thống đã có retention policy” dễ gây hiểu lầm nếu tổ chức chỉ đếm 20 hệ thống trong danh mục cũ, trong khi SDK mới và bucket export chưa được phát hiện.

Khi báo cáo tỷ lệ cần kèm:

1. **Universe:** tổng thể thuộc phạm vi được xác định thế nào?
2. **Numerator/denominator:** một hệ thống được tính “đạt” khi điều kiện nào thực sự đúng?
3. **Freshness:** bằng chứng được cập nhật cho phiên bản và khoảng thời gian nào?
4. **Exceptions:** phần chưa kiểm chứng hoặc ngoài scope là bao nhiêu?
5. **Trend:** thay đổi do kiểm soát tốt hơn hay chỉ do mẫu số thay đổi?
6. **Decision:** chỉ số vượt ngưỡng cần người nào làm gì?

### 15.4. Không có khiếu nại không đồng nghĩa không có rủi ro

Người dùng có thể không biết dữ liệu đã được chia sẻ hoặc không thể nhận diện một quyết định sai. Chỉ số khiếu nại thấp cần được đọc cùng **audit logs tối thiểu, negative tests, runtime discovery và khả năng tiếp cận kênh phản hồi**.

Tương tự, cảnh báo nhiều hơn có thể do hệ thống giám sát phát hiện tốt hơn. Không nên tự diễn giải một số đơn lẻ mà thiếu ngữ cảnh.

## 16. Chấm mức độ trưởng thành: hữu ích nhưng không phải chứng nhận

Một mô hình maturity nội bộ giúp xác định ưu tiên phát triển chương trình. Các mức sau chỉ mang tính **minh họa**, không phải thang tuân thủ pháp luật.

| Mức | Dấu hiệu thường gặp | Cần cải thiện |
| --- | --- | --- |
| **1 — Ad hoc** | Chủ yếu xử lý khi có sự cố; owner không rõ | Xác định hoạt động, trách nhiệm và yêu cầu tối thiểu |
| **2 — Documented** | Có policy và thủ tục nhưng bằng chứng thực thi chưa đủ | Ánh xạ control, triển khai và kiểm chứng |
| **3 — Implemented** | Control có ở phần lớn phạm vi trọng yếu | Kiểm tra end-to-end, vendor, bản sao và thay đổi |
| **4 — Measured** | KRI/KCI có nguồn, owner; finding có CAPA và kiểm thử lại | Nâng chất lượng phát hiện, cảnh báo và trách nhiệm |
| **5 — Adaptive** | Program điều chỉnh theo rủi ro, dữ liệu thực và thay đổi | Kiểm chứng liên tục, tránh tự mãn, đánh giá độc lập khi phù hợp |

Không nên lấy trung bình một cách máy móc. Ví dụ chương trình có training, notice, kiểm thử tốt nhưng **cho phép truy cập chéo tenant** vẫn có vấn đề trọng yếu. Điểm trung bình không được che **điều kiện bắt buộc chưa đáp ứng**.

### 16.1. Hai chiều cần báo cáo tách biệt

1. **Program capability:** tổ chức có policy, role, tool, quy trình, kiểm thử và cải tiến ở mức nào?
2. **Actual privacy risk and compliance gap:** những rủi ro đối với cá nhân hoặc yêu cầu còn thiếu trong thực tế là gì?

Một chương trình có năng lực cao vẫn có thể phát hiện nhiều finding hơn vì quan sát tốt hơn. Một chương trình có ít finding chưa chắc trưởng thành nếu chưa nhìn đủ.

## 17. Findings, nguyên nhân gốc và CAPA

Đầu ra quan trọng nhất của review thường không phải slide màu xanh mà là **những thay đổi cần thực hiện và kiểm chứng**.

### 17.1. Cấu trúc finding

| Trường | Nội dung |
| --- | --- |
| **Finding ID** | Mã ổn định, liên kết lần kiểm tra và risk register |
| **Criteria** | Chính sách, standard, nghĩa vụ hoặc điều kiện đã xác định |
| **Condition** | Hệ thống/thực tế đang làm gì khác yêu cầu |
| **Evidence** | Bằng chứng theo nguồn, phiên bản, scope và thời điểm |
| **Cause** | Vì sao sai lệch xảy ra: process, owner, tech, training, change management? |
| **Impact** | Cá nhân nào có thể bị ảnh hưởng, hậu quả và phạm vi |
| **Risk level / uncertainty** | Đánh giá có lý do và phần chưa chắc chắn |
| **Action and owner** | Biện pháp khắc phục/phòng ngừa và người chịu trách nhiệm |
| **Milestone/dependencies** | Mốc nội bộ, phụ thuộc và việc cần chặn trước đó |
| **Acceptance criteria** | Bằng chứng kiểm thử và trạng thái vận hành cần đạt |
| **Residual risk and decision** | Mức còn lại sau kiểm chứng, người phê duyệt và điều kiện |
| **Verification and closure** | Ai thử lại, cách lấy mẫu và lúc đóng |

### 17.2. Khắc phục triệu chứng khác sửa nguyên nhân

**Phát hiện:** một report chứa dữ liệu của tenant khác.

**Vá triệu chứng:** xóa tệp report đã phát hiện.

**Sửa nguyên nhân:** đánh giá quyền truy vấn nguồn, cách gắn tenant ở pipeline, quyền object storage, quy tắc export, negative tests và cơ chế phát hiện tương tự. Việc xử lý dữ liệu đã phát tán cần được đánh giá riêng theo nghĩa vụ thực tế.

Tương tự, nếu queue replay làm dữ liệu đã sửa quay về giá trị cũ, chạy lại job một lần không giải quyết nguyên nhân: cần version/tombstone hoặc quy tắc kiểm tra trạng thái khi event đến muộn.

### 17.3. Đóng finding theo bằng chứng

**Không đủ:** “Ticket đã Merge”, “Owner bảo đã xong”, “Kế hoạch đào tạo đã gửi”.

**Đầy đủ hơn:** “Bản build được triển khai trong phạm vi X; negative tests cho A/B và tenant C đạt; mô phỏng retry và restore không tái tạo dữ liệu ngoài phạm vi; cập nhật procedure và monitoring; reviewer xác minh kết quả.”

Không có nghĩa mọi finding cần cùng test. Tiêu chí phải phù hợp rủi ro và **phần hệ thống thực sự bị ảnh hưởng**.

### 17.4. Khi không đủ bằng chứng

Ghi trạng thái như **OPEN**, **REMEDIATION IN PROGRESS**, **PENDING VERIFICATION**, **CLOSED VERIFIED** và người chịu trách nhiệm tương ứng. Không tự đổi finding thành “không áp dụng” chỉ vì không ai cung cấp log.

Một ngoại lệ quản trị nội bộ, nếu được phép, phải có **phạm vi, lý do, biện pháp bù, rủi ro còn lại, owner, người duyệt và mốc rà soát**. Không dùng ngoại lệ để miễn nghĩa vụ pháp lý hoặc hợp thức hóa việc chia sẻ trái điều kiện.

## 18. Đánh giá của lãnh đạo: chuyển kết quả thành quyết định

Management review nên giúp người có thẩm quyền quyết định **nguồn lực, ưu tiên, rủi ro, thay đổi và điều kiện tiếp tục hoạt động**.

### 18.1. Đầu vào cần chuẩn bị

- Phạm vi, tiêu chí, phương pháp và giới hạn của kỳ đánh giá.
- Các thay đổi đáng kể về hoạt động xử lý, luật/điều kiện, vendor và hệ thống.
- Kết quả kiểm soát, KRI/KCI và tình trạng bằng chứng.
- Findings nghiêm trọng, tìm thấy lặp lại và bài học từ sự cố/yêu cầu quyền.
- Kế hoạch CAPA, công việc quá hạn, phụ thuộc và nguồn lực thiếu.
- Rủi ro còn lại và các quyết định chấp nhận/giới hạn/không tiếp tục cần người có thẩm quyền.
- Những yêu cầu đánh giá tác động hoặc tham vấn bổ sung còn mở khi áp dụng.

### 18.2. Những quyết định lãnh đạo có thể thực hiện

| Quyết định | Ví dụ |
| --- | --- |
| **Phân bổ nguồn lực** | Ưu tiên đội data platform sửa luồng xóa thay vì chỉ bổ sung tài liệu |
| **Thay policy/standard** | Yêu cầu event mới có contract allowlist và owner retention |
| **Giới hạn hoạt động** | Dừng một SDK chưa rõ người nhận và điều kiện xử lý |
| **Chấp thuận hành động trong phạm vi** | Triển khai giải pháp giảm rủi ro đã có bằng chứng |
| **Yêu cầu rà soát bổ sung** | PIA/DPIA, review pháp lý hoặc đánh giá nhà cung cấp cần thiết |
| **Nâng mức giám sát** | Kiểm tra runtime sau thay đổi model, consumer hoặc vùng lưu |
| **Đánh giá lại rủi ro** | Một score nội bộ bắt đầu được dùng để quyết định quyền lợi |

### 18.3. Ghi decision record có ích

Một quyết định nên nêu:

- Ai quyết định, với thẩm quyền nào?
- Dựa trên những bằng chứng và phạm vi nào?
- Điều kiện bắt buộc nào đã đáp ứng, điều gì còn chưa rõ?
- Có phải **GO, CONDITIONAL GO, NO-GO hoặc REVIEW REQUIRED** cho một hoạt động cụ thể?
- Ai chịu trách nhiệm từng action, cần kiểm chứng trước mốc nào?
- Khi có thay đổi/sự cố nào phải quay lại để xem xét?

**Chấp nhận rủi ro còn lại không thay thế điều kiện xử lý hoặc nghĩa vụ pháp lý bắt buộc.** Conditional go chỉ có ý nghĩa khi phạm vi giới hạn đó thực sự được phép và có kiểm soát.

## 19. Mẫu kế hoạch đánh giá và hồ sơ bằng chứng

Một bản ghi cấu trúc giúp liên kết mục tiêu, kiểm soát, finding và quyết định mà không phải chép dữ liệu thật vào báo cáo.

### 19.1. Mẫu YAML plan

~~~~yaml
privacy_program_review:
  id: PRIV-REVIEW-DEMO-009
  version: draft-v1
  status: planning_not_approved
  program: SECURITY_DATA_PROTECTION_PRIVACY
  objective:
    - verify_operational_effectiveness
    - identify_gaps_and_improvement_actions
  scope:
    environment: controlled_test_and_approved_samples
    subjects:
      - learners
    processing_purposes:
      - learning_progress
      - personalized_suggestions
    systems:
      - learning_api
      - event_broker
      - analytics_warehouse
      - recommendation_service
    time_window: to_be_approved
  criteria:
    applicable_legal_review: pending
    internal_policy_version: pending
    internal_standard_versions: pending
  methods:
    - document_review
    - risk_based_sampling
    - negative_access_tests
    - rights_request_end_to_end_walkthrough
    - runtime_data_flow_reconciliation
  reviewers:
    program_owner: privacy_governance
    technical_evidence_owner: data_platform
    independent_validation: to_be_assigned
  evidence:
    inventory_validation: pending
    notice_runtime_match: pending
    consent_choice_e2e: pending
    access_negative_tests: pending
    retention_replay_tests: pending
    vendor_evidence: pending
  reporting:
    management_review: pending
    decision: not_issued
    residual_risk_assessment: pending
  reassessment_triggers:
    - new_purpose
    - new_vendor_or_sdk
    - major_model_or_rights_workflow_change
    - critical_privacy_finding
~~~~

**Đây là ví dụ minh họa chưa được phê duyệt**; không có lịch hoặc tiêu chí pháp lý thực tế. Trường pending không phải dữ liệu đã đạt.

### 19.2. Mẫu finding và CAPA

~~~~yaml
privacy_finding:
  id: FIND-DEMO-003
  review_ref: PRIV-REVIEW-DEMO-009
  topic: deletion_consistency
  criteria_ref: approved_deletion_standard_pending
  condition: "Event cũ có thể tái tạo bản ghi sau thao tác xóa trong test"
  evidence_ref: sandbox_replay_test_003
  affected_scope:
    - event_broker
    - derived_feature_store
  risk_to_individuals:
    - continued_processing_beyond_expected_scope
  severity: pending_risk_assessment
  root_cause: consumer_does_not_check_current_subject_state
  corrective_actions:
    - id: ACT-003A
      owner: data_platform
      action: version_check_and_tombstone_enforcement
      status: planned
    - id: ACT-003B
      owner: quality_engineering
      action: add_replay_restore_e2e
      status: planned
  verification:
    criteria: no_unapproved_resurrection_in_approved_test_scope
    independent_reviewer: to_be_assigned
    status: pending
  release_decision: no_go_for_affected_processing_until_review
~~~~

Không đặt **CLOSED VERIFIED** khi chưa có test đạt hoặc thẩm định cần thiết. Mẫu này không đại diện cho finding đang tồn tại ở tổ chức.

### 19.3. Bộ hồ sơ tối thiểu nên có

| Hồ sơ | Mục đích |
| --- | --- |
| Kế hoạch review và scope | Cho người đọc biết điều gì được/không được kiểm |
| Tiêu chí và nguồn chuẩn | Biết căn cứ đánh giá và phiên bản áp dụng |
| Danh sách mẫu và phương pháp | Tránh chọn toàn trường hợp dễ, hỗ trợ tái thực hiện |
| Bằng chứng có kiểm soát | Xác minh điều được quan sát mà không nhân PII quá mức |
| Finding và quyết định phạm vi | Không bỏ mất các điểm chưa phù hợp |
| CAPA/action tracker | Chuyển kết luận thành hành động có owner |
| Báo cáo quản trị | Cho người có thẩm quyền quyết định |
| Bằng chứng retest và theo dõi | Chứng minh việc sửa có hiệu lực và bền vững |

## 20. Case study: review chương trình privacy của nền tảng học trực tuyến

### 20.1. Bối cảnh

Một nền tảng có:

- Tài khoản người học, mục tiêu học và tiến độ.
- Bài luyện tập và kết quả đánh giá.
- Event pipeline, queue, cache, search index, warehouse và BI.
- Tính năng gợi ý bài tiếp theo dựa trên lịch sử học.
- Dịch vụ gửi email, analytics SDK và một số nhà cung cấp.
- Quy trình tiếp nhận yêu cầu truy cập/sửa/xóa.

Trong kỳ trước, công ty đã ban hành policy mới và đào tạo nhân viên. Kỳ này muốn biết **chương trình có thực sự bảo vệ người học qua toàn bộ các hệ thống không**.

### 20.2. Phạm vi và tiêu chí review

Để có chiều sâu, nhóm chọn:

1. **Hai mục đích**: lưu tiến độ và gợi ý bài học.
2. **Ba nhóm dữ liệu**: dữ liệu do người học cung cấp, sự kiện quan sát và score gợi ý.
3. **Những điểm xử lý trọng yếu**: web/app, API, event broker, warehouse, feature store, vendor analytics, log, backup và bản export.
4. **Những chức năng quyền**: truy cập, sửa/xóa thuộc phạm vi giả định được thẩm định.
5. **Các trường hợp lỗi**: người xem trái quyền, timeout vendor, stale event và restore.

Những hệ thống không thuộc mẫu được ghi rõ; không tuyên bố đã đánh giá toàn bộ nếu không đủ bằng chứng.

### 20.3. Phát hiện qua các lớp

| ID | Phát hiện | Lớp thất bại | Hệ quả có thể có |
| --- | --- | --- | --- |
| **F-01** | Inventory đã ghi SDK nhưng thiếu endpoint phụ khi lỗi | Độ đầy đủ/hiện thực | Dữ liệu được gửi ngoài phạm vi mô tả |
| **F-02** | Notice có nút tắt gợi ý nhưng batch còn chạy | Triển khai và hiệu lực | Tiếp tục xử lý ngoài kỳ vọng/điều kiện áp dụng |
| **F-03** | Quyền BI theo team chứ không theo mục đích/tenant cần thiết | Thiết kế và hiệu lực | Truy cập dữ liệu cá nhân rộng hơn nhiệm vụ |
| **F-04** | Ticket xóa đóng khi primary DB phản hồi, vendor còn pending | Hiệu lực E2E | Phản hồi sai về trạng thái xử lý |
| **F-05** | Consumer replay sự kiện tiến độ cũ sau yêu cầu sửa | Hiệu lực vòng đời | Dữ liệu đã sửa bị ghi đè |
| **F-06** | 96% nhân viên đã học nhưng support không biết xử lý yêu cầu về score | Đào tạo và quy trình | Người học không được hướng dẫn đúng kênh |

**F-06 không được kết luận chỉ dựa trên một cá nhân kiểm thử.** Cần đánh giá mẫu, tiêu chí, phạm vi và mức độ ảnh hưởng.

### 20.4. Bằng chứng cần thu

| Finding | Bằng chứng tối thiểu |
| --- | --- |
| F-01 | Data map version, sandbox network trace, payload/schema đã kiểm |
| F-02 | Kịch bản thay lựa chọn, event gửi sau đó, consumer state và version |
| F-03 | Role/purpose matrix, negative tests cross-user và cross-tenant |
| F-04 | Rights request ID thử, trạng thái per-service và vendor sandbox ack |
| F-05 | Trạng thái trước/sau sửa, replay event cũ và kết quả ở cache/feature store |
| F-06 | Test tình huống theo vai trò và kết quả đánh giá, không lưu hồ sơ thật |

### 20.5. Action plan có điều kiện đóng

| Action | Owner | Thay đổi cần làm | Bằng chứng đóng |
| --- | --- | --- | --- |
| **A-01** | Platform + Vendor owner | Kiểm tra và giới hạn payload SDK, cập nhật inventory | Network/schema test và review vendor |
| **A-02** | Product + Data platform | Đồng bộ lựa chọn tới batch và consumer | E2E bật/tắt, offline và retry đạt |
| **A-03** | Security + BI owner | Chặn quyền xem chi tiết ngoài purpose/tenant | Negative tests và permission review |
| **A-04** | Rights operations + Vendor owner | Theo dõi trạng thái vendor sent/ack/verified và phản hồi | DSAR E2E timeout/retry đạt |
| **A-05** | Event platform | Versioning và ngăn stale event ghi đè | Replay/restore test đạt |
| **A-06** | Support lead + Privacy | Bổ sung procedure và huấn luyện tình huống | Thử tình huống theo vai trò, có retest |

### 20.6. Quyết định lãnh đạo

Trong giả định, nhóm đề xuất **NO-GO với việc mở rộng tính năng gợi ý tới dữ liệu người dùng mới** khi những kiểm soát bắt buộc và rủi ro trọng yếu chưa được xử lý, đồng thời tiếp tục các hoạt động thử nghiệm dùng dữ liệu tổng hợp trong môi trường đã được phép.

Đối với hoạt động đang chạy, cần **đánh giá ngay phạm vi dữ liệu đã xử lý, việc hạn chế hoạt động liên quan và những nghĩa vụ thực tế**, không chỉ chờ kỳ đánh giá tiếp theo.

Quyết định minh họa nên được cập nhật sau khi:

1. Những điều kiện pháp lý/contract còn mở được thẩm định.
2. Control có bản build được triển khai trong phạm vi cần thiết.
3. Negative/E2E tests đạt và evidence không chỉ ở stub.
4. Rủi ro còn lại được xác định và quyết định bởi người có thẩm quyền.
5. KRI/KCI, owner và ngưỡng phản ứng được duy trì sau phát hành.

### 20.7. Bài học từ case study

Một chương trình có thể **đủ tài liệu nhưng thiếu hiệu lực**; ngược lại, nhóm kỹ thuật có thể có test tốt nhưng thiếu khả năng giải thích **mục đích, điều kiện xử lý và quyền của cá nhân**. Đánh giá định kỳ phải nối hai phía: **governance + runtime + quyền và tác động tới con người**.

## 21. Những hiểu lầm thường gặp

**“Đã rà soát policy một lần/năm là đã review privacy program.”**  
Không đủ. Review phải xem cả triển khai, kiểm thử, kết quả vận hành và rủi ro chưa được xử lý.

**“Không có sự cố hoặc khiếu nại nghĩa là chương trình an toàn.”**  
Không. Người dùng có thể không nhận biết, và hệ thống có thể chưa phát hiện việc xử lý ngoài phạm vi.

**“Có dashboard xanh thì control đã hiệu quả.”**  
Không. Phải hiểu định nghĩa chỉ số, nguồn, mẫu số và phần chưa quan sát.

**“Vendor đã ký hợp đồng thì không cần kiểm tra nữa.”**  
Không. Payload, nơi xử lý, sử dụng tiếp, điều kiện và subprocessor có thể thay đổi.

**“Có bản PIA/DPIA được duyệt thì không cần kiểm tra control.”**  
Không. Bằng chứng triển khai và hiệu lực vẫn phải được xem xét.

**“DSAR đã CLOSED là dữ liệu đã được xóa ở tất cả nơi liên quan.”**  
Không. Cần phân biệt tiếp nhận, tác vụ downstream, ngoại lệ và đối soát.

**“Privacy review nên lấy dữ liệu thật càng nhiều càng tốt.”**  
Không. Đánh giá cũng là hoạt động xử lý dữ liệu; nên ưu tiên dữ liệu tổng hợp và hạn chế bằng chứng chứa PII.

**“Mẫu test nhỏ đạt thì toàn bộ hệ thống đạt.”**  
Không. Kết luận chỉ áp dụng trong scope và giới hạn mẫu đã mô tả.

**“Đánh giá viên là người khác phòng ban nên chắc chắn độc lập.”**  
Không nhất thiết. Cần xem xung đột lợi ích, phương pháp, quyền đưa finding và thẩm quyền.

**“Đã sửa code là finding phải được đóng.”**  
Chưa. Cần kiểm chứng ở môi trường/version liên quan và xem nguyên nhân gốc.

**“Lãnh đạo có thể ký chấp nhận mọi rủi ro để đáp ứng lịch phát hành.”**  
Không. Quyết định kinh doanh không tự miễn điều kiện xử lý hay biện pháp bắt buộc theo luật áp dụng.

**“Một chương trình trưởng thành không có finding.”**  
Chưa chắc. Một chương trình quan sát tốt có thể tìm được nhiều vấn đề hơn và sửa chúng kịp thời.

## 22. Bài tập thực hành

Một nền tảng đào tạo có **ba sản phẩm**, các mục đích lưu tiến độ, gợi ý bài, marketing và phân tích hoạt động. Kỳ review sắp tới, nhóm nhận được báo cáo:

1. 100% bộ phận đã xác nhận đọc privacy policy.
2. 98% API phản hồi kiểm thử thành công trong CI.
3. 90% các kho trong inventory có retention policy.
4. Tỷ lệ ticket yêu cầu quyền đóng trong kỳ đạt 94%.
5. Có ba nhà cung cấp mới nhưng review mới hoàn thành cho hai nhà cung cấp.
6. Một model mới sử dụng score gợi ý cho mục đích tuyển sinh.
7. Người dùng có nút tắt gợi ý, nhưng một batch job cũ không kiểm tra lựa chọn.
8. Data warehouse có bảng lịch sử chưa có owner retention.
9. Support ghi nhận nhiều yêu cầu sửa dữ liệu sau khi gợi ý bài sai.
10. Không có báo cáo sự cố bảo mật nghiêm trọng trong kỳ.

### Nhiệm vụ

1. Nêu **ít nhất sáu lý do** tại sao những tỷ lệ đẹp chưa chứng minh chương trình đã đáp ứng quyền riêng tư trong thực tế.
2. Xây kế hoạch review gồm **mục tiêu, tiêu chí, phạm vi, mẫu và giới hạn**. Tách kiểm tra tài liệu, thiết kế, triển khai và hiệu lực.
3. Chọn **năm trigger** buộc đánh giá ngay, không chờ lịch định kỳ.
4. Thiết kế một walkthrough E2E cho tài khoản thử A: nhận thông báo, tắt gợi ý, theo event, yêu cầu sửa/xóa và kiểm tra kết quả.
5. Viết ba **negative tests**, trong đó một bài thử truy cập chéo tenant và một bài thử event cũ được replay sau khi thay lựa chọn.
6. Đề xuất **ba KRI và ba KCI** với công thức, dữ liệu nguồn, owner, mẫu số và ngưỡng cần phản ứng.
7. Viết **hai finding** có criteria, condition, impact tới cá nhân, evidence, cause, owner và acceptance criteria.
8. Nêu điểm khác nhau giữa **đóng ticket**, **đóng action** và **đóng finding sau xác minh**.
9. Đề xuất phần cần xuất hiện trong **management review** và quyết định GO/NO-GO/REVIEW REQUIRED có phạm vi.
10. Xác định bằng chứng được phép lưu mà **không nhân thêm dữ liệu người học** vào một kho review thiếu kiểm soát.

<details>
<summary>Gợi ý đối chiếu</summary>

- 100% đọc policy không đo hành vi; 98% API thành công không đo quyền truy cập chéo; 90% kho có policy không đo job chạy và chưa chắc mẫu số đủ; 94% ticket đóng không đo vendor, cache/warehouse; không có incident chưa chắc không có luồng ngoài scope.
- Vendor chưa duyệt, model dùng score cho mục đích tuyển sinh, lựa chọn không có hiệu lực, warehouse thiếu owner và yêu cầu sửa tăng là tín hiệu review ngay.
- Walkthrough phải đối chiếu notice với network/runtime, kiểm tra producer/consumer sau thay lựa chọn, dữ liệu dẫn xuất, yêu cầu quyền và replay.
- KRI có thể gồm outbound endpoint chưa review, DSAR pending gần/vượt mốc và data resurrection; KCI gồm coverage negative tests, lifecycle verification và processing-inventory reconciliation. Mẫu số và nguồn dữ liệu phải rõ.
- Finding cần mô tả hậu quả với người học, biện pháp có owner và điều kiện nghiệm thu từ retest; không đóng chỉ bằng PR đã merge.
- Management review cần phạm vi, giới hạn, findings, residual risk, nguồn lực, điều kiện cần hoàn tất và người quyết định.
- Trong tình huống này không nên cho mục đích tuyển sinh mới xử lý dữ liệu thật trước khi thẩm định đầy đủ điều kiện và tác động. Những chức năng không liên quan có thể tiếp tục theo đánh giá riêng; không cần kết luận NO-GO toàn sản phẩm một cách máy móc.

</details>

## 23. Checklist đánh giá định kỳ chương trình privacy

### A. Kế hoạch và phạm vi

- [ ] Có mục tiêu, phạm vi, tiêu chí, giai đoạn thời gian, owner và người đánh giá.
- [ ] Chu kỳ theo rủi ro, thay đổi và nghĩa vụ được xác định; có trigger đánh giá ngoài lịch.
- [ ] Có danh mục dữ liệu, mục đích, bên nhận, hệ thống và nhóm cá nhân thuộc phạm vi.
- [ ] Có cách lựa chọn mẫu, mô tả tổng thể và giới hạn suy rộng.
- [ ] Có phương pháp bảo vệ dữ liệu của chính hoạt động đánh giá.

### B. Thiết kế và triển khai

- [ ] Policy, standard, procedure, notice có phiên bản và được đối chiếu với luật/điều kiện áp dụng.
- [ ] Mục đích, data flow, cơ sở/điều kiện, người nhận và retention được kiểm chứng ở runtime.
- [ ] Các lựa chọn và quyền công bố cho cá nhân hoạt động xuyên pipeline trong phạm vi liên quan.
- [ ] Có phân quyền đúng user, role, purpose, tenant và service account; đã thử trường hợp trái quyền.
- [ ] Vendor và subprocessor, payload, hợp đồng và cơ chế thực hiện quyền được rà soát phù hợp.
- [ ] AI/profiling được xem theo mục đích, nguồn, output, tác động và kiểm soát sử dụng tiếp.

### C. Hiệu lực kiểm soát

- [ ] Có evidence version/scope và test đủ cho kiểm soát trọng yếu.
- [ ] Đã đối soát dữ liệu từ DB, cache, queue, warehouse, log, export và backup khi liên quan.
- [ ] Có kiểm tra lỗi, retry, vendor timeout, dữ liệu cũ và restore.
- [ ] Từng quyền được kiểm tra end-to-end theo điều kiện/ngoại lệ áp dụng.
- [ ] Không đánh đồng job sent, HTTP 200 hoặc ticket CLOSED với kết quả đã xác minh.
- [ ] Những phần chưa kiểm chứng được nêu rõ thay vì mặc định đạt.

### D. Chỉ số và kết luận

- [ ] KRI/KCI/KPI có tên, định nghĩa, nguồn, mẫu số, phạm vi, owner và ngưỡng hành động.
- [ ] Kết luận phân biệt design adequacy, implementation và operating effectiveness.
- [ ] Maturity score không che các thiếu sót bắt buộc hoặc finding trọng yếu.
- [ ] Tất cả phát hiện có impact tới cá nhân, bằng chứng, rủi ro và owner.
- [ ] Báo cáo cho lãnh đạo nêu rõ rủi ro còn lại, phần chưa chắc chắn và quyết định cần đưa ra.

### E. Khắc phục và cải tiến

- [ ] CAPA có nguyên nhân gốc, action, owner, mốc, điều kiện nghiệm thu và người retest.
- [ ] Finding chỉ đóng khi có bằng chứng kiểm chứng phù hợp, không phải khi ticket vừa được tạo.
- [ ] Exception có giới hạn và không thay thế nghĩa vụ pháp lý bắt buộc.
- [ ] Decision record nêu GO/CONDITIONAL GO/NO-GO/REVIEW REQUIRED theo đúng phạm vi, thẩm quyền và điều kiện.
- [ ] Sau review có lịch, metric và trigger để kiểm tra kiểm soát còn hiệu quả.
- [ ] Những thay đổi purpose, SDK, model, vendor, quyền, retention hoặc quy định kích hoạt đánh giá lại khi liên quan.

## 24. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Privacy program review** | Đánh giá định kỳ sự phù hợp, triển khai và hiệu lực của chương trình quyền riêng tư |
| **Continuous monitoring** | Theo dõi tín hiệu vận hành giữa các lần review |
| **Control self-assessment** | Đơn vị sở hữu tự kiểm tra biện pháp và bằng chứng |
| **Independent assurance** | Kiểm chứng có tính độc lập phù hợp về tiêu chí và bằng chứng |
| **Management review** | Lãnh đạo xem kết quả và quyết định nguồn lực, rủi ro, ưu tiên |
| **Design adequacy** | Tính phù hợp của thiết kế policy/standard/control với yêu cầu |
| **Implementation** | Việc biện pháp đã được triển khai trong hệ thống/quy trình |
| **Operating effectiveness** | Hiệu lực của biện pháp trong điều kiện thực tế và khi có lỗi |
| **Sampling universe** | Tổng thể mà các mẫu được chọn đại diện trong phạm vi xác định |
| **Finding** | Sai lệch hoặc khoảng trống có tiêu chí, bằng chứng và tác động |
| **CAPA** | Corrective and Preventive Action: khắc phục nguyên nhân, phòng ngừa tái diễn |
| **KRI/KCI/KPI** | Chỉ số tín hiệu rủi ro / hiệu lực kiểm soát / hiệu quả vận hành |
| **Privacy maturity** | Mức phát triển năng lực quản trị; không tự là chứng nhận tuân thủ |
| **Data inventory / lineage** | Danh mục và luồng/nguồn gốc dữ liệu, bản sao, bên nhận và owner |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại sau sửa/xóa/hạn chế từ event hoặc backup |
| **Residual risk** | Rủi ro còn lại sau kiểm soát thực tế được xác minh |
| **PIA/DPIA** | Đánh giá tác động quyền riêng tư hoặc bảo vệ dữ liệu khi áp dụng |
| **Evidence scope** | Phạm vi mà bằng chứng thực sự chứng minh |
| **Go / no-go** | Quyết định cho phép hoặc giới hạn/chặn hoạt động theo điều kiện và thẩm quyền |

**Ghi nhớ:** đánh giá định kỳ chương trình privacy không chỉ để xác nhận **“chúng ta đã có chính sách”**. Nó phải kiểm chứng **chính sách có phù hợp, các kiểm soát có thật và chúng có hoạt động qua dữ liệu, hệ thống, nhà cung cấp và quyền của cá nhân hay không**. Kết luận phải nêu đúng giới hạn, findings phải dẫn đến hành động có bằng chứng, và chương trình phải có khả năng **học từ sai lệch và điều chỉnh trước những thay đổi mới**.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị và đo lường rủi ro quyền riêng tư trong tổ chức.
- [NIST Privacy Framework: Resource Repository](https://www.nist.gov/privacy-framework/privacy-framework-resource-repository) — nguồn tài liệu tham khảo để ánh xạ hoạt động và cách triển khai.
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework) — tham khảo về quản trị và kiểm soát an ninh, không thay cho quản trị mục đích sử dụng dữ liệu.
- [ISO/IEC 27701 — ISO](https://www.iso.org/search.html?q=27701) — hệ thống quản lý thông tin quyền riêng tư; cần xác minh phiên bản, phạm vi và yêu cầu cấp phép tiêu chuẩn khi sử dụng.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — các nguyên tắc quản trị thông tin cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ khung quy định về nguyên tắc, trách nhiệm giải trình, quyền và đánh giá tác động trong phạm vi áp dụng.

> **Lưu ý áp dụng:** bài học là phương pháp quản trị và đánh giá kỹ thuật/quy trình, không phải báo cáo audit hay tư vấn pháp lý cho một tổ chức cụ thể. Chu kỳ, quyền, thời hạn, cơ sở xử lý, ngoại lệ, nghĩa vụ đánh giá/tham vấn và yêu cầu với bên nhận phụ thuộc luật, hợp đồng, vai trò, dữ liệu và hệ quả thực tế. Một mẫu review, kết quả kiểm thử hoặc điểm maturity không được dùng để tuyên bố tuân thủ toàn diện nếu chưa xác minh đủ phạm vi và được phê duyệt thích hợp.
