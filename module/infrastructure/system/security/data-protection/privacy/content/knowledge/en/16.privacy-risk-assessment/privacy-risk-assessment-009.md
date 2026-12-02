# Ma trận rủi ro và mức chấp nhận

> **Chương:** Đánh giá rủi ro privacy  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và tối thiểu hóa dữ liệu đến minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Cách lập **ma trận rủi ro quyền riêng tư**, đánh giá khả năng xảy ra và mức độ tác động lên cá nhân, xác định rủi ro trước/sau kiểm soát, ngưỡng xử lý và người có thẩm quyền chấp nhận. Điểm số chỉ hỗ trợ ra quyết định; không thay thế yêu cầu pháp luật hoặc đánh giá tác động chuyên sâu.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định **rủi ro privacy đối với chủ thể dữ liệu** và phân biệt nó với rủi ro an ninh, tài chính, danh tiếng hoặc chậm tiến độ của tổ chức.
2. Viết kịch bản rủi ro gồm **nguồn/nguyên nhân, sự kiện xử lý, nhóm người bị ảnh hưởng, hậu quả và bằng chứng**.
3. Xây dựng thang đánh giá **khả năng xảy ra (likelihood)** và **mức độ nghiêm trọng của hậu quả (severity/impact)** đủ nhất quán cho một tổ chức.
4. Sử dụng ma trận 5×5 như **công cụ sàng lọc**, hiểu cách tính `likelihood × impact` và các trường hợp phải ưu tiên dù tích số không quá lớn.
5. Phân biệt **rủi ro vốn có (inherent risk)**, **hiệu quả kiểm soát** và **rủi ro còn lại (residual risk)**; không giảm điểm chỉ vì một biện pháp được ghi trong kế hoạch.
6. Xác định **ngưỡng chấp nhận, quyền quyết định, điều kiện chặn phát hành và thời điểm tái đánh giá**.
7. Chọn cách xử lý rủi ro bằng **tránh, giảm, hạn chế/chuyển trách nhiệm theo hợp đồng trong phạm vi phù hợp, hoặc chấp nhận có căn cứ**, không dùng quyết định nội bộ để miễn nghĩa vụ pháp lý.
8. Lập risk register cho một tính năng phần mềm, liên hệ kết quả với **PIA/DPIA, data map, threat modeling, kiểm thử quyền dữ liệu và giám sát sau triển khai**.

## 1. Tình huống mở đầu: “Rủi ro trung bình, có thể phát hành?”

Một nền tảng học tập có ý tưởng thu thập **tọa độ GPS chính xác** mỗi lần người học mở ứng dụng để xác định múi giờ và cá nhân hóa giờ nhắc bài. Nhóm Product nhận định:

- Việc lấy vị trí là tính năng tiện lợi.
- Backend đã bật HTTPS và mã hóa database.
- Sự cố lộ dữ liệu có xác suất thấp vì hệ thống bảo mật tốt.
- Mức rủi ro được ghi là “Trung bình” và xin phê duyệt phát hành.

Nhưng việc chấm điểm trên còn thiếu các câu hỏi căn bản:

- **Có thật cần GPS chính xác để biết múi giờ không?** Người học có thể tự chọn múi giờ hoặc ứng dụng dùng thiết lập trên thiết bị.
- Dữ liệu vị trí chính xác có thể **suy luận nhà riêng, nơi làm việc, lịch sinh hoạt hoặc thông tin nhạy cảm** không?
- Ai là người bị ảnh hưởng, trong đó có **trẻ em** hoặc nhóm dễ bị tổn thương?
- Dữ liệu có được gửi cho SDK, analytics, log, vendor hoặc giữ trong backup không?
- Rủi ro chỉ xuất hiện khi hacker tấn công, hay **ngay cả việc thu thập đúng như thiết kế** cũng là vấn đề?
- Có cơ sở/điều kiện xử lý và thông báo phù hợp không? Nếu không, tổ chức không thể lấy “điểm rủi ro chấp nhận được” làm lý do bỏ qua.

Một thiết kế khác có thể dùng **múi giờ do người dùng chọn hoặc múi giờ hệ điều hành**, không thu GPS. Đây là ví dụ cho thấy đánh giá privacy tốt có thể dẫn tới **đổi thiết kế hoặc bỏ dữ liệu**, chứ không chỉ thêm mã hóa.

> **Điểm mấu chốt:** Ma trận rủi ro là phương tiện **ưu tiên, so sánh, giải trình và theo dõi**. Việc tổ chức chấp nhận một số rủi ro còn lại **không hợp thức hóa** hoạt động xử lý thiếu căn cứ, vượt mục đích hoặc vi phạm quyền của chủ thể dữ liệu.

## 2. Rủi ro privacy khác gì rủi ro an ninh và rủi ro kinh doanh?

### 2.1. Góc nhìn của người chịu ảnh hưởng

Rủi ro an ninh thường bắt đầu từ tính bí mật, toàn vẹn và sẵn sàng của hệ thống. Rủi ro kinh doanh có thể đánh giá doanh thu, chi phí, pháp lý, vận hành hoặc uy tín. Rủi ro privacy cần hỏi thêm:

**“Việc xử lý dữ liệu này có thể gây hậu quả gì cho quyền, tự do và lợi ích của những người có dữ liệu?”**

| Tình huống | Rủi ro an ninh/vận hành | Rủi ro privacy đối với cá nhân |
| --- | --- | --- |
| Rò rỉ lịch sử học | Mất tính bí mật, sự cố hệ thống | Người khác suy luận năng lực, sức khỏe, sở thích; kỳ thị hoặc mất cơ hội. |
| Thu GPS dù chỉ cần múi giờ | Có thể không có lỗi bảo mật nào | Thu thập quá mức, theo dõi sinh hoạt, suy luận địa điểm nhạy cảm. |
| Bỏ qua yêu cầu rút lại đồng ý | Job/cached state lỗi | Dữ liệu tiếp tục bị dùng cho mục đích mà cá nhân đã rút lại trong phạm vi áp dụng. |
| Hồ sơ học mặc định công khai | Có thể hoạt động đúng specification | Người học không dự đoán việc tiết lộ điểm số, chứng chỉ hoặc danh tính. |
| Xuất dữ liệu trả nhầm tài khoản | Lỗi kiểm tra quyền | Tiết lộ dữ liệu một người cho người khác; ảnh hưởng quyền riêng tư. |
| Định dạng báo cáo có nhóm quá nhỏ | Không phải tấn công hạ tầng | Có thể nhận diện lại người học từ tổ hợp số liệu. |

Một hệ thống có bảo mật mạnh vẫn có thể gây rủi ro privacy vì **mục đích xử lý không phù hợp, thu thập quá mức, thiếu minh bạch hoặc quyết định tự động bất công**.

### 2.2. Không chấm điểm từ góc độ phạt tiền của doanh nghiệp

Có thể lập risk register riêng về tiền phạt, chi phí pháp lý hoặc danh tiếng công ty. Nhưng **ma trận rủi ro privacy** cần ưu tiên tác động với chủ thể dữ liệu: mất kiểm soát thông tin, phân biệt đối xử, thiệt hại kinh tế, tổn hại thể chất/tinh thần, mất cơ hội, bị theo dõi hoặc không thực hiện được quyền.

Nếu một rủi ro gây hại nghiêm trọng cho một nhóm nhỏ nhưng doanh nghiệp ít chịu thiệt hại, không được tự đánh giá nó là “thấp” chỉ vì **financial exposure** thấp.

### 2.3. Vi phạm nghĩa vụ không phải lựa chọn theo khẩu vị rủi ro

Ma trận có thể cho điểm một tình huống, nhưng phải kiểm tra riêng các **điều kiện bắt buộc**: căn cứ xử lý, giới hạn mục đích, thông báo, quyền cá nhân, điều kiện chia sẻ/chuyển dữ liệu, retention và những nghĩa vụ khác theo luật áp dụng. Nếu chưa đáp ứng, cần sửa vấn đề tuân thủ thay vì ký “accept risk” và tiếp tục.

## 3. Một rủi ro được mô tả đầy đủ cần những thành phần nào?

Một risk statement tốt không chỉ là “Có nguy cơ lộ dữ liệu”.

Mẫu hữu ích:

> **Do** [nguồn/nguyên nhân hoặc điều kiện] **khi** [hoạt động xử lý], **có thể xảy ra** [sự kiện], **dẫn đến** [hậu quả cụ thể] **đối với** [nhóm chủ thể dữ liệu], **trong bối cảnh** [phạm vi, dữ liệu, bên nhận].

### 3.1. Ví dụ chưa tốt và đã cải thiện

**Chưa tốt:** “Risk-01: Data privacy, mức cao”.

**Rõ hơn:** “Do `Analytics Service` phát event tiến độ kèm `learner_id` cho tất cả consumer không giới hạn mục đích, một consumer marketing có thể nối dữ liệu học tập vào hồ sơ quảng cáo; người học có thể bị theo dõi ngoài kỳ vọng, mất kiểm soát dữ liệu và chịu tác động từ phân loại hành vi không phù hợp”.

**Chưa tốt:** “Risk-02: Có thể bị hacker tấn công”.

**Rõ hơn:** “Nếu kho lưu bài kiểm tra không thực thi kiểm soát quyền theo người dùng, người ngoài có thể truy vấn kết quả của tài khoản khác qua ID dự đoán được; người học có thể bị tiết lộ điểm, đánh giá và lịch sử học”.

### 3.2. Danh mục thông tin tối thiểu

| Thành phần | Câu hỏi |
| --- | --- |
| **Risk ID** | Rủi ro có mã ổn định để đối soát qua các lần review không? |
| **Processing activity** | Mục đích/hoạt động xử lý cụ thể nào tạo rủi ro? |
| **Data subjects** | Ai bị ảnh hưởng: học viên, trẻ em, giảng viên, nhân viên, đối tác? |
| **Data categories** | Dữ liệu trực tiếp, gián tiếp, nhạy cảm, suy luận hoặc dẫn xuất nào? |
| **Threat/event** | Điều gì có thể xảy ra, kể cả khi hệ thống vận hành đúng ý định? |
| **Consequences** | Quyền/lợi ích nào của cá nhân bị ảnh hưởng và đến mức nào? |
| **Existing controls** | Những biện pháp nào **đã hoạt động và được chứng minh**? |
| **Likelihood and severity** | Căn cứ đánh giá khả năng xảy ra và tác động là gì? |
| **Residual risk** | Sau kiểm soát, mức rủi ro còn lại là gì? |
| **Owner and decision** | Ai chịu trách nhiệm xử lý, ai có thẩm quyền kết luận? |
| **Evidence and review trigger** | Kết quả kiểm thử, mốc kiểm tra lại, sự kiện thay đổi nào? |

Không cần đưa dữ liệu cá nhân thật vào risk register. Dùng nhóm dữ liệu, sơ đồ luồng, ví dụ giả và tham chiếu tới bằng chứng được phân quyền.

## 4. Xác định ranh giới đánh giá trước khi chấm điểm

Một rủi ro không thể được chấm đúng nếu chưa biết **ranh giới xử lý**.

### 4.1. Phạm vi cần được chốt

1. **Mục đích:** tại sao tổ chức muốn xử lý?
2. **Dữ liệu:** trường nào cần, mức chi tiết nào, có dữ liệu suy luận không?
3. **Đối tượng:** ai được xử lý và nhóm nào cần bảo vệ đặc biệt?
4. **Hoạt động:** thu, đọc, biến đổi, phân tích, chia sẻ, lưu, xóa hay ra quyết định?
5. **Hệ thống:** client, gateway, service, broker, warehouse, cache, backup, vendor.
6. **Thời gian:** tần suất thu, độ trễ, retention, vòng đời dữ liệu dẫn xuất.
7. **Điều kiện pháp lý:** căn cứ, lựa chọn, quyền và ngoại lệ theo khu vực pháp lý.
8. **Đầu ra/hệ quả:** ai xem hoặc dùng kết quả, quyết định có ảnh hưởng thế nào?

### 4.2. Data map là điểm xuất phát

~~~mermaid
flowchart LR
    U["Người học"] --> APP["Web / Mobile"]
    APP --> API["Learning API"]
    API --> DB[("Learning Database")]
    API --> OUT["Event Outbox"]
    OUT --> BUS["Message Broker"]
    BUS --> ANA["Analytics Consumer"]
    BUS --> REC["Recommendation Consumer"]
    BUS --> NOTI["Notification Consumer"]
    ANA --> WH[("Warehouse")]
    REC --> CACHE[("Personalized Cache")]
    NOTI --> V["Email Provider"]
    APP -.-> SDK["Optional SDK"]
    DB --> BACKUP[("Backup")]
    WH -.-> RISK["Privacy Risk Assessment"]
    V -.-> RISK
    SDK -.-> RISK
~~~

Sơ đồ biểu diễn **những bề mặt cần hỏi về rủi ro**, không khẳng định mọi cạnh đều được phép. Phải đối chiếu design với payload thực tế, consumer, nhà cung cấp và nơi lưu dữ liệu.

### 4.3. Đánh giá cả hoạt động “bình thường”

Threat modeling an ninh thường hỏi kẻ xấu khai thác điều gì. Đánh giá privacy phải hỏi thêm:

- Một pipeline cá nhân hóa chạy **đúng theo thiết kế** có đang lập hồ sơ quá mức không?
- Một nhà cung cấp xử lý dữ liệu đúng hợp đồng nhưng với **mục đích chưa được minh bạch** có tạo tác động không?
- Một dashboard không bị hack nhưng cho phép nhân viên xem quá nhiều thông tin có gây mất quyền kiểm soát không?
- Một kết quả AI đúng về mặt thống kê có thể tạo **suy luận nhạy cảm** hoặc gây bất công cho một nhóm không?

## 5. Phân loại nguyên nhân và hậu quả để tránh bỏ sót

### 5.1. Nhóm tình huống rủi ro

| Nhóm | Ví dụ |
| --- | --- |
| **Thu thập quá mức** | Thu GPS chính xác trong khi chỉ cần múi giờ hoặc khu vực. |
| **Mục đích không rõ/mở rộng** | Dùng log đăng nhập phục vụ bảo mật để quảng cáo hành vi. |
| **Thiếu minh bạch** | Người dùng không biết dữ liệu được chuyển cho một nền tảng bên ngoài. |
| **Lựa chọn không có hiệu lực** | Công tắc OFF nhưng SDK vẫn gửi sự kiện. |
| **Lộ dữ liệu/không kiểm soát quyền** | IDOR/API cho phép truy cập điểm của học viên khác. |
| **Liên kết và tái nhận diện** | Kết hợp nhóm thời gian, khóa học hiếm và khu vực để nhận ra cá nhân. |
| **Dữ liệu sai hoặc suy luận sai** | Hệ thống đánh giá người học “nguy cơ cao” từ dữ liệu không đầy đủ. |
| **Lưu giữ quá lâu** | Log chi tiết, bản export hoặc thông tin hỗ trợ không có cơ chế xóa. |
| **Không thực hiện quyền** | Yêu cầu xóa dừng ở DB chính trong khi warehouse/vendor tiếp tục xử lý. |
| **Chuyển dữ liệu/bên thứ ba** | Bên nhận mới có mục đích, quyền và nơi lưu chưa được đánh giá. |
| **Thiếu kiểm soát quyết định tự động** | Gắn nhãn ảnh hưởng cơ hội học tập mà không có cơ chế xem xét phù hợp. |
| **Rủi ro phục hồi** | Backup khôi phục dữ liệu đã xóa hoặc trạng thái consent cũ. |

### 5.2. Nhóm hậu quả với cá nhân

Có thể ghi nhận nhiều chiều hậu quả song song, không chỉ một điểm tổng:

- Mất bí mật, mất kiểm soát hoặc bị tiết lộ thông tin riêng tư.
- Theo dõi, giám sát hoặc phân loại ngoài kỳ vọng.
- Tổn hại danh tiếng, quan hệ xã hội hoặc cảm xúc.
- Thiệt hại tài chính, gian lận, chiếm đoạt danh tính.
- Phân biệt đối xử, bị loại khỏi cơ hội học tập, việc làm hoặc dịch vụ.
- Tác động đến an toàn cá nhân, tự do đi lại hoặc sức khỏe.
- Không thể thực hiện quyền, không thể sửa dữ liệu sai hoặc xóa dữ liệu đủ điều kiện.
- Mất tự chủ trước quyết định tự động hoặc suy luận không thể kiểm chứng.
- Tác động kéo dài vì dữ liệu đã được chia sẻ, sao chép hoặc khó thu hồi.

Một rủi ro có thể có xác suất thấp nhưng hậu quả **nghiêm trọng hoặc không thể đảo ngược**. Đó là lý do không được dùng phép nhân giản đơn để che lấp các trường hợp hậu quả đặc biệt.

## 6. Chấm khả năng xảy ra (Likelihood) theo thang 1–5

**Likelihood** là đánh giá mức khả dĩ của **kịch bản rủi ro được mô tả**, trong một phạm vi và khoảng thời gian xác định. Không nên hiểu chỉ là “xác suất hacker xâm nhập”.

Thang ví dụ:

| Điểm | Mức | Diễn giải định tính | Gợi ý bằng chứng |
| --- | --- | --- | --- |
| **1** | Rất khó xảy ra | Điều kiện cần cho sự kiện hiếm và có bằng chứng giảm khả năng đáng kể | Thiết kế ít dữ liệu, đường xử lý đóng, kiểm soát đã kiểm chứng, không có đường tiếp xúc dễ dàng |
| **2** | Khó xảy ra | Có đường xảy ra nhưng bị hạn chế rõ và được giám sát | Phân quyền theo mục đích, giới hạn tần suất/đích, kết quả test |
| **3** | Có thể xảy ra | Sự kiện khả dĩ trong hoạt động thông thường hoặc khi có một số sai sót | Lịch sử lỗi tương tự, nhiều thao tác thủ công hoặc consumer |
| **4** | Dễ xảy ra | Nhiều điều kiện thuận lợi, đã từng có sai lệch hoặc xử lý lặp lại với quy mô lớn | Log sự cố, bài kiểm tra phát hiện lặp, thiếu chặn ở một số điểm |
| **5** | Gần như chắc chắn | Sự kiện nằm ngay trong thiết kế hiện tại hoặc có thể lặp lại thường xuyên | Tính năng đang thu/chia sẻ dữ liệu ngoài phạm vi, chứng cứ thử nghiệm trực tiếp |

**Quan trọng:** mức 5 có thể áp dụng khi **việc xử lý gây rủi ro đang được thực hiện như thiết kế**, không cần có hacker. Ví dụ SDK gửi dữ liệu mỗi phiên dù người dùng đã chọn từ chối là một hành vi có thể lặp lại đều đặn, không phải sự kiện tấn công ngẫu nhiên.

### 6.1. Chọn khoảng thời gian và cơ sở so sánh

“Khả năng xảy ra” cần nêu phạm vi: một request đơn lẻ, một người dùng trong tháng, toàn bộ người dùng trong năm hay một đợt phát hành? Nếu không, đội A chấm 2 theo “một phiên” còn đội B chấm 4 theo “một năm”, khiến kết quả không thể so sánh.

Đối với hệ thống mới thiếu dữ liệu thực tế, ghi rõ **độ bất định và giả định**, không tự cho điểm 1 vì “chưa từng có sự cố”.

### 6.2. Những yếu tố có thể làm likelihood tăng

- Nhiều bên nhận, consumer hoặc chỗ sao chép dữ liệu.
- Dữ liệu xuất vào log, URL, CSV hoặc hệ thống không có phân quyền thích hợp.
- Event/batch chạy thường xuyên hoặc xử lý quy mô lớn.
- Người dùng không thể đổi lựa chọn, hạn chế hoặc ngăn chia sẻ.
- Vendor không hỗ trợ dừng xử lý hay đối soát quyền dữ liệu.
- Cấu hình mặc định làm phát sinh hoạt động xử lý ngoài mục đích.
- Thiếu kiểm thử, monitoring và ownership ở ranh giới hệ thống.

## 7. Chấm mức độ nghiêm trọng (Severity/Impact) theo thang 1–5

**Impact** đánh giá **mức độ hậu quả đối với con người** nếu kịch bản xảy ra. Không nên dùng duy nhất số bản ghi hoặc thiệt hại của doanh nghiệp.

| Điểm | Mức | Mô tả hậu quả đối với cá nhân |
| --- | --- | --- |
| **1** | Không đáng kể | Ảnh hưởng rất hạn chế, ngắn, dễ khắc phục, ít xâm phạm quyền/lợi ích |
| **2** | Nhẹ | Bất tiện hoặc mất kiểm soát có giới hạn, có thể khắc phục tương đối dễ, ít hệ quả lâu dài |
| **3** | Đáng kể | Lộ/khai thác thông tin hoặc sai lệch có thể ảnh hưởng thực tế đến cá nhân; cần can thiệp và có thể kéo dài |
| **4** | Nghiêm trọng | Có thể dẫn đến thiệt hại đáng kể về quyền, tài chính, danh tiếng, cơ hội hoặc mức theo dõi khó thu hồi |
| **5** | Rất nghiêm trọng | Có thể gây hậu quả nghiêm trọng, khó đảo ngược, ảnh hưởng an toàn, tự do, đối xử công bằng hoặc nhóm dễ bị tổn thương |

Thang này là **mẫu học tập**. Tổ chức cần hiệu chỉnh bằng các trường hợp thực tế, ngữ cảnh pháp lý và đánh giá của người có trách nhiệm. Không mặc định trẻ em hoặc dữ liệu nhạy cảm luôn phải chấm một số cố định, nhưng phải **xem xét khả năng và mức hậu quả đặc thù**.

### 7.1. Đánh giá nhiều chiều, không “trung bình hóa” tổn hại nghiêm trọng

Một trường hợp có thể có:

| Chiều tác động | Mức sơ bộ |
| --- | --- |
| Tổn hại tài chính | 2 |
| Lộ dữ liệu nhạy cảm hoặc suy luận sức khỏe | 5 |
| Tổn hại danh tiếng | 4 |
| Khả năng khắc phục | Rất khó |
| Quy mô đối tượng | Nhóm nhỏ nhưng dễ nhận diện |

Không nên lấy trung bình `(2+5+4)/3` rồi kết luận 3,67 và bỏ qua mức 5. Có thể dùng **mức tác động nghiêm trọng nhất có căn cứ**, hoặc quy tắc kết hợp đã được công bố của tổ chức, cùng ghi rõ các chiều hậu quả.

### 7.2. Quy mô và đặc điểm đối tượng

Số người bị ảnh hưởng có thể tăng mức độ nghiêm trọng và nhu cầu ưu tiên, nhưng không phải điều kiện duy nhất. Một bản ghi của **một trẻ em** có thông tin cực kỳ nhạy cảm hoặc một trường hợp có nguy cơ bạo lực có thể cần xử lý cấp bách hơn một lỗi bất tiện ở hàng nghìn người.

Các yếu tố cần cân nhắc: tuổi, quan hệ quyền lực, khả năng lựa chọn, mức độ phụ thuộc vào dịch vụ, điều kiện dễ bị tổn thương, tính nhạy cảm của dữ liệu, khả năng liên kết lại, phạm vi chia sẻ và tính đảo ngược.

## 8. Ma trận rủi ro 5×5: cách tính và cách đọc

Một mô hình phổ biến dùng:

~~~text
Risk score = Likelihood (1..5) × Severity (1..5)
~~~

Ví dụ quy ước sàng lọc:

- **1–4:** Thấp (L).
- **5–9:** Trung bình (M).
- **10–16:** Cao (H).
- **17–25:** Rất cao/Cấp thiết (C).
- **Quy tắc bổ sung:** nếu `Severity = 5`, ít nhất đánh dấu **Cao**, ngay cả khi tích số bằng 5; các điều kiện bắt buộc có thể yêu cầu escalations khác.

Đây **không phải thang chuẩn pháp lý**, cũng không phải một ước tính xác suất bằng phần trăm. Ngưỡng chỉ có ý nghĩa khi tổ chức thống nhất định nghĩa, cách hiệu chỉnh và người duyệt.

### 8.1. Bảng ma trận minh họa

Dòng là **Impact**, cột là **Likelihood**. Mỗi ô ghi `điểm / mức`, trong đó **L** = thấp, **M** = trung bình, **H** = cao, **C** = rất cao.

| Impact ↓ / Likelihood → | **1** Rất khó | **2** Khó | **3** Có thể | **4** Dễ | **5** Gần chắc chắn |
| --- | --- | --- | --- | --- | --- |
| **5 — Rất nghiêm trọng** | 5/H* | 10/H | 15/H | 20/C | 25/C |
| **4 — Nghiêm trọng** | 4/L | 8/M | 12/H | 16/H | 20/C |
| **3 — Đáng kể** | 3/L | 6/M | 9/M | 12/H | 15/H |
| **2 — Nhẹ** | 2/L | 4/L | 6/M | 8/M | 10/H |
| **1 — Không đáng kể** | 1/L | 2/L | 3/L | 4/L | 5/M |

\* Ô `5/H` dùng quy tắc nâng mức khi tác động cực kỳ nghiêm trọng. Tổ chức có thể chọn quy tắc nghiêm hơn, nhưng **không được bỏ qua sự bất định hoặc yêu cầu bắt buộc** chỉ vì ô có điểm số thấp.

### 8.2. Các ví dụ đọc ma trận

- **Likelihood 4, Impact 4:** `4 × 4 = 16` → **Cao**.
- **Likelihood 2, Impact 3:** `2 × 3 = 6` → **Trung bình**.
- **Likelihood 5, Impact 4:** `5 × 4 = 20` → **Rất cao**.
- **Likelihood 1, Impact 5:** `1 × 5 = 5` nhưng được **nâng lên Cao** theo quy tắc xử lý hậu quả cực kỳ nghiêm trọng.

Chấm điểm không phải mục tiêu. Điều quan trọng là **quyết định quản trị và thay đổi thiết kế** từ kết quả đó.

## 9. Mức chấp nhận rủi ro: từ “màu sắc” đến hành động

**Risk appetite** là mức rủi ro tổ chức sẵn sàng gánh chịu trong khuôn khổ mục tiêu, nghĩa vụ và sự bảo vệ quyền của cá nhân. **Risk tolerance** có thể diễn đạt khoảng dao động cho từng hoạt động. **Risk acceptance** là **quyết định có trách nhiệm đối với một rủi ro còn lại cụ thể** sau đánh giá.

Không nên đồng nhất:

- “Rủi ro được đánh giá thấp” với “hoạt động xử lý chắc chắn hợp pháp”.
- “Product Owner đồng ý” với “đã đáp ứng mọi nghĩa vụ pháp luật”.
- “Có bảo hiểm/vendor” với “tác động tới cá nhân đã biến mất”.
- “Có chữ ký chấp nhận” với “không cần biện pháp xử lý nào khác”.

### 9.1. Một quy tắc quyết định minh họa

| Mức còn lại | Hướng xử lý thông thường | Quyền quyết định gợi ý |
| --- | --- | --- |
| **Thấp** | Có thể vận hành nếu toàn bộ nghĩa vụ pháp lý và kiểm soát tối thiểu đã được đáp ứng; theo dõi định kỳ | Chủ hoạt động xử lý theo quy trình được duyệt |
| **Trung bình** | Lập biện pháp, thời hạn và owner; có thể chấp nhận có điều kiện khi phù hợp | Product/Data Owner cùng Privacy/Security review theo phân công |
| **Cao** | Ưu tiên đổi thiết kế/giảm rủi ro; review chuyên sâu, DPIA khi cần; không tự phát hành | Cấp quản trị có thẩm quyền cùng Privacy/Legal; điều kiện chặn rõ |
| **Rất cao/Cấp thiết** | Dừng/chưa triển khai hoạt động theo phương án hiện tại; xem xét tránh hoặc thiết kế lại; escalation | Quy trình quản trị cấp cao và chuyên môn bắt buộc, không mặc định được ký chấp nhận |

Bảng trên chỉ là **một policy mẫu**, không phải quy định bắt buộc áp dụng cho mọi tổ chức. Điểm rủi ro đơn lẻ không thể trao quyền bỏ qua nghĩa vụ. Có trường hợp phải dừng dù ma trận chỉ chấm trung bình vì **thiếu căn cứ xử lý hoặc vi phạm quy tắc bắt buộc**.

### 9.2. Các “điều kiện chặn” ngoài ma trận

Nên có một danh sách **hard stops hoặc escalations** riêng:

1. Hoạt động thiếu căn cứ/điều kiện xử lý theo luật áp dụng.
2. Dữ liệu thu thập vượt mức cần thiết cho mục đích mà không có phương án giải thích phù hợp.
3. Không thể cung cấp thông báo bắt buộc hoặc thực hiện quyền cơ bản khi áp dụng.
4. Dữ liệu nhạy cảm, trẻ em hoặc nhóm dễ bị tổn thương có nguy cơ cao chưa được đánh giá.
5. Chuyển/chia sẻ dữ liệu không đáp ứng điều kiện hoặc nhà cung cấp không có kiểm soát phù hợp.
6. DPIA bắt buộc chưa hoàn tất hoặc còn **rủi ro cao cần xử lý theo luật**.
7. Quyết định tự động có tác động đáng kể nhưng thiếu đánh giá hoặc biện pháp bảo vệ theo yêu cầu.
8. Không có chủ sở hữu chịu trách nhiệm cho một hệ quả nghiêm trọng.

**Các cổng tuân thủ phải được kiểm tra riêng**. Không tính trung bình chúng thành điểm risk score.

## 10. Rủi ro vốn có, kiểm soát và rủi ro còn lại

### 10.1. Inherent risk

**Rủi ro vốn có (inherent risk)** là mức đánh giá của kịch bản **trước khi tính các kiểm soát giảm thiểu được thiết kế cho kịch bản đó**, theo một giả định cơ sở được ghi rõ.

Không nên hiểu inherent risk là “không có bất kỳ cơ chế nào của thế giới thực”. Mục tiêu là có baseline nhất quán để so sánh, không bịa một môi trường không tồn tại.

Ví dụ: pipeline gửi dữ liệu tiến độ mức cá nhân cho nhiều bên nhận. Trước khi giới hạn consumer, quyền truy cập, dữ liệu hoặc lưu giữ, kịch bản liên kết dữ liệu để lập hồ sơ ngoài kỳ vọng có thể được đánh giá `L=4, I=4, score=16 (Cao)`.

### 10.2. Control design và control effectiveness

**Control design:** biện pháp nào được đề xuất? Ví dụ tách purpose, giảm dữ liệu, kiểm tra consent, RBAC, TTL.

**Control effectiveness:** biện pháp đã **triển khai, hoạt động, được kiểm thử và có owner** chưa? Một dòng “Encrypt at rest” trong tài liệu chưa đủ để chứng minh loại rủi ro cần xét đã giảm. Mã hóa lưu trữ cũng không ngăn một service có quyền dùng dữ liệu cho mục đích không phù hợp.

### 10.3. Residual risk

**Rủi ro còn lại (residual risk)** là mức sau khi tính **hiệu lực thực tế của các biện pháp đã được áp dụng**. Không tính bằng cách tự trừ một số điểm cố định.

Ví dụ:

| Bước | Likelihood | Impact | Mức |
| --- | --- | --- | --- |
| Trước kiểm soát | 4 | 4 | 16 — Cao |
| Đề xuất giảm trường dữ liệu, giới hạn consumer và TTL | Chưa chấm lại nếu chưa có bằng chứng | Chưa chấm lại | Trạng thái kế hoạch |
| Sau khi triển khai và kiểm thử giới hạn dữ liệu + quyền + retention | 2 | 3 | 6 — Trung bình |
| Sau khi xác minh phương án tổng hợp không còn hồ sơ mức cá nhân ở đích | Cần đánh giá lại rủi ro mới | Cần đánh giá lại | Không tự suy “vô danh tuyệt đối” |

Bước giảm có thể thay đổi **likelihood**, **impact** hoặc cả hai. Phải giải thích cơ chế. Ví dụ giới hạn quyền truy cập có thể giảm likelihood truy cập sai; loại bỏ GPS chính xác có thể giảm **mức nghiêm trọng nếu lộ**. Nếu chỉ thêm dashboard cảnh báo, nhiều khả năng cải thiện khả năng phát hiện/ứng phó chứ chưa chắc làm giảm tác động của hoạt động xử lý đúng thiết kế.

## 11. Ba điều kiện để được ghi nhận control là “đã có hiệu lực”

Một control không nên được dùng để giảm điểm rủi ro chỉ vì nó xuất hiện trong backlog.

| Điều kiện | Ví dụ bằng chứng | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Đã thiết kế phù hợp** | Threat/privacy review, data contract, policy | Biện pháp có thực sự chặn đúng kịch bản đã mô tả không? |
| **Đã triển khai** | Code review, cấu hình runtime, migration, quyền | Tất cả đường xử lý chính đã được áp dụng, kể cả batch và vendor chưa? |
| **Đã kiểm chứng** | Test, audit event, network capture, reconciliation | Có bằng chứng ở môi trường và phạm vi phù hợp không? |

Nên gắn `control_owner`, `implementation_status`, `test_reference`, `last_verified_at`, `expiry_or_review_trigger` vào risk register. Nếu kiểm soát bị tắt hoặc mất hiệu lực, **risk score phải được xem lại**, không tiếp tục giữ số dư giảm như cũ.

### 11.1. Nguy cơ “hạ điểm bằng giấy”

Một nhóm có thể nói: “Sẽ có quy trình xóa dữ liệu”, “Sắp có dashboard”, “Đã gửi yêu cầu vendor”. Các hành động này hữu ích nhưng **chưa chứng minh** dữ liệu đã bị xóa, luồng đã dừng hoặc quyền đã được bảo vệ.

Rủi ro còn lại trước phát hành phải phản ánh **điều đang được bảo đảm tại thời điểm quyết định**, đồng thời đánh dấu rủi ro tương lai nếu các nhiệm vụ mới được hoàn thành.

## 12. Chọn biện pháp xử lý rủi ro

Không phải rủi ro nào cũng nên được xử lý bằng thêm một lớp mã hóa.

| Chiến lược | Ý nghĩa trong privacy | Ví dụ |
| --- | --- | --- |
| **Tránh (avoid)** | Bỏ hoạt động hoặc thay thiết kế để không tạo kịch bản rủi ro | Không thu GPS khi chỉ cần múi giờ. |
| **Giảm (mitigate)** | Hạn chế khả năng xảy ra và/hoặc hậu quả đối với cá nhân | Tối thiểu hóa trường, phân quyền, giới hạn thời gian, tách mục đích và kiểm tra quyền. |
| **Hạn chế chia sẻ hoặc phân bổ trách nhiệm** | Dùng hợp đồng/quy trình nhà xử lý để tăng kiểm soát và trách nhiệm thực thi | Điều khoản nhà xử lý, hạn vendor, review và đối soát yêu cầu xóa. |
| **Chấp nhận có điều kiện (accept)** | Cấp có thẩm quyền ghi nhận rủi ro còn lại trong mức chấp nhận, có bằng chứng và theo dõi | Chấp nhận độ trễ kỹ thuật nhỏ đã đánh giá sau khi kiểm soát đầy đủ và đáp ứng nghĩa vụ. |
| **Dừng hoặc chưa triển khai** | Không đủ điều kiện pháp lý hoặc mức rủi ro chưa thể xử lý phù hợp | Không mở pipeline chia sẻ dữ liệu nhạy cảm khi không có điều kiện và biện pháp cần thiết. |

Trong quản trị rủi ro chung có thể dùng thuật ngữ **transfer/share risk** qua hợp đồng hoặc bảo hiểm. Tuy nhiên, **không thể chuyển hậu quả với cá nhân ra khỏi thực tế**, và hợp đồng không tự chuyển hết nghĩa vụ của bên kiểm soát xử lý. Vì vậy trong privacy, cách diễn đạt hữu ích là **quản lý trách nhiệm và giảm rủi ro bên nhận**, không coi việc mua bảo hiểm là đã xử lý tác động với chủ thể dữ liệu.

### 12.1. Thứ tự ưu tiên theo Privacy by Design

Thường nên xem xét theo trình tự:

1. Không xử lý dữ liệu cá nhân nếu mục đích không cần.
2. Giảm trường, độ chi tiết, tần suất, quy mô hoặc thời gian giữ.
3. Xử lý tại nguồn, tạo thống kê tổng hợp phù hợp hoặc giảm chia sẻ ra ngoài.
4. Tách hệ thống và kiểm soát mục đích/quyền.
5. Bảo mật, giám sát, kiểm tra trước khi xử lý và đáp ứng quyền.
6. Đánh giá rủi ro còn lại và quyết định theo thẩm quyền.

Không phải thứ tự cứng cho mọi trường hợp; nó giúp tránh tình huống **thu thập quá nhiều trước rồi cố khắc phục bằng mã hóa sau**.

## 13. Những biện pháp gắn với từng giai đoạn vòng đời dữ liệu

| Giai đoạn | Rủi ro điển hình | Kiểm soát cần đánh giá |
| --- | --- | --- |
| **Xác định mục đích** | Mục đích mơ hồ, mở rộng không kiểm soát | Purpose register, review căn cứ, giới hạn sử dụng lại |
| **Thu thập** | Thu quá nhiều, không minh bạch | Field allowlist, notice theo ngữ cảnh, giảm chi tiết, lựa chọn phù hợp |
| **Truyền và chia sẻ** | Lộ payload, bên nhận mới | Data contract, encryption in transit, recipient allowlist, kiểm tra vendor |
| **Lưu trữ** | Truy cập sai, dữ liệu cũ bị liên kết | RBAC/ABAC, phân vùng, retention, mã hóa và log có giới hạn |
| **Phân tích và suy luận** | Lập hồ sơ ngoài kỳ vọng, suy luận nhạy cảm | Purpose check, hạn đặc trưng, đánh giá bias/ảnh hưởng, mô hình giải thích |
| **Hiển thị** | Công khai ngoài ý muốn, search/cache lưu cũ | Privacy-protective defaults, authorization server-side, cache invalidation |
| **Thực hiện quyền** | Bỏ qua request hoặc xử lý nhầm | Rights workflow, xác minh tương xứng, task per service, evidence |
| **Xóa/retention** | Dữ liệu tồn lâu ở log, warehouse, backup | TTL, lịch dọn, vendor confirmation, restore control |
| **Sự cố và thay đổi** | Rủi ro mở rộng sau feature mới | Incident review, change gate, đánh giá lại khi có dữ liệu/vendor mới |

Mỗi biện pháp cần trả lời **giảm kịch bản rủi ro nào, bằng cơ chế gì**. Không nên sao chép một bộ “checklist security” chung rồi mặc nhiên hạ điểm mọi rủi ro privacy.

## 14. Ví dụ tính toán 1: vị trí chính xác để đề xuất giờ học

### 14.1. Thiết kế ban đầu

Ứng dụng dự định lấy GPS có độ chính xác cao mỗi khi mở để ước lượng múi giờ, ghi lịch sử tọa độ vào cơ sở dữ liệu và gửi trường `location` cùng event tới analytics.

**Mục đích thật sự:** hiển thị thời khóa biểu theo múi giờ.

**Kịch bản rủi ro:** việc thu vị trí chính xác có thể tạo chuỗi dữ liệu cho phép suy luận nhà riêng hoặc nơi sinh hoạt; khi bị chia sẻ, truy cập hoặc phân tích ngoài kỳ vọng, người học có thể bị theo dõi hoặc mất kiểm soát thông tin.

Chấm sơ bộ:

- `Likelihood = 4`: hoạt động thu diễn ra thường xuyên, dữ liệu được lưu và gửi nhiều đích.
- `Impact = 4`: địa điểm chính xác có thể tiết lộ sinh hoạt và địa điểm nhạy cảm.
- **Inherent score = 4 × 4 = 16 (Cao)**.

### 14.2. So sánh biện pháp

| Phương án | Dữ liệu cần | Ảnh hưởng privacy | Hiệu quả chức năng |
| --- | --- | --- | --- |
| Thu GPS chính xác và lưu lịch sử | Tọa độ nhiều thời điểm | Cao do tạo lịch sử vị trí | Quá chi tiết nếu chỉ để hiển thị giờ |
| Chỉ lấy múi giờ từ thiết bị khi mở app | Chuỗi múi giờ, không có tọa độ | Thấp hơn đáng kể | Đủ cho đa số hiển thị theo giờ |
| Cho người dùng tự chọn múi giờ | Giá trị múi giờ do người dùng nhập | Rất hạn chế | Đủ nếu UI quản lý được trường hợp du lịch |
| Lưu quốc gia hoặc vùng rộng | Dữ liệu thô hơn GPS, vẫn có thể là dữ liệu cá nhân | Phụ thuộc mục đích, vẫn cần đánh giá | Có thể không chính xác cho khu vực nhiều múi giờ |

Nếu chuyển sang **múi giờ do người dùng chọn** và không thu lịch sử vị trí chính xác, một phần kịch bản rủi ro ban đầu có thể được **tránh từ thiết kế**. Không nhất thiết phải gọi đó là “residual GPS risk = 1”; phù hợp hơn là **đóng rủi ro của luồng GPS không được triển khai**, rồi đánh giá rủi ro còn lại của luồng múi giờ thực tế.

### 14.3. Bài học

**Loại bỏ dữ liệu không cần thiết** đôi khi mang lại hiệu quả lớn hơn nhiều biện pháp bảo mật thêm vào một pipeline quá rộng. Bản ghi đánh giá cần nêu rõ hoạt động đã bị loại bỏ, các payload/SDK/log liên quan cũng không còn thu vị trí, và việc kiểm chứng này đã hoàn tất.

## 15. Ví dụ tính toán 2: chia sẻ sự kiện học tập với bên phân tích

### 15.1. Kịch bản

`Learning Service` phát `lesson.completed` gồm `learner_id`, `course_id`, timestamp chính xác và metadata thiết bị. Topic có nhiều consumer, trong đó có hệ thống báo cáo và một nhà cung cấp analytics ngoài tổ chức.

**Risk statement:** do sự kiện chứa định danh ổn định và metadata chi tiết được phát tới nhiều bên nhận, một consumer/vendor có thể kết hợp chúng để tạo hồ sơ hành vi học tập ngoài mục đích đã được đánh giá; cá nhân có thể bị theo dõi, suy luận đặc điểm và mất khả năng kiểm soát.

### 15.2. Đánh giá vốn có

| Thành phần | Đánh giá | Lý do |
| --- | --- | --- |
| Likelihood | **4** | Nhiều consumer, payload rộng, dữ liệu chảy thường xuyên và vendor ngoài. |
| Impact | **4** | Hồ sơ liên kết dài hạn có thể ảnh hưởng kỳ vọng, tự chủ và thông tin riêng tư. |
| Score | **16 — Cao** | Cần thiết kế lại và đánh giá điều kiện xử lý. |

### 15.3. Biện pháp dự kiến

- Tách `course_progress` khỏi `optional_analytics` theo mục đích.
- Không phát bản ghi chi tiết không cần thiết cho mọi consumer.
- Tạo luồng báo cáo nội bộ với thống kê/giảm độ chi tiết phù hợp.
- Kiểm soát điều kiện xử lý trước khi gửi cho vendor.
- Dùng data contract allowlist trường và recipient allowlist.
- Có thời hạn lưu và quyền truy cập rõ cho broker, warehouse, log, DLQ.
- Kiểm tra nhà xử lý về mục đích, nhà thầu phụ, nơi lưu và khả năng thực hiện quyền.
- Ghi network/integration test và cơ chế ngừng xử lý sau thay đổi lựa chọn.

### 15.4. Đánh giá còn lại có điều kiện

Giả sử các biện pháp đã **triển khai và được kiểm chứng**:

- `Likelihood = 2`: đường gửi ngoài được hạn và kiểm soát.
- `Impact = 3`: dữ liệu ở đích giảm chi tiết; còn một số nguy cơ liên kết/hậu quả cần theo dõi.
- **Residual score = 2 × 3 = 6 (Trung bình)**.

Đây là **số học minh họa**, không tự là kết luận pháp lý hoặc phê duyệt phát hành. Cần có bằng chứng test, xác định trách nhiệm và xem liệu vẫn còn quyền nào bị ảnh hưởng nghiêm trọng. Nếu vendor không xác nhận kiểm soát hoặc SDK vẫn gửi raw data, **không được dùng residual score=6**.

### 15.5. Nếu biện pháp không đạt?

Nếu chỉ viết “sẽ giảm dữ liệu trong Q1 tới”, đánh giá hiện tại vẫn nên phản ánh đường xử lý đang có hoặc trạng thái chưa sẵn sàng phát hành. Risk acceptance không được ghi như thể control đã hoạt động.

## 16. Ví dụ 3: xác suất hiếm nhưng hậu quả rất nghiêm trọng

Một công cụ hỗ trợ có chức năng export hồ sơ học tập và dữ liệu nhạy cảm của người dùng. Một nhân viên có thể vô tình gửi nhầm file tới sai người; sự kiện này ít xảy ra nhờ kiểm tra quyền và xác nhận người nhận.

Giả sử đánh giá sơ bộ:

- `Likelihood = 1` — rất khó xảy ra theo bằng chứng hiện có.
- `Impact = 5` — dữ liệu nhạy cảm có thể gây tác hại nặng, khó thu hồi.
- Tích số bằng `1 × 5 = 5`; theo bảng sàng lọc đơn thuần là Trung bình, nhưng **quy tắc nâng mức đưa lên Cao**.

**Hành động phù hợp** không phải mặc định “được chấp nhận vì xác suất hiếm”, mà xem:

- Có thể tránh gửi file qua email, thay bằng cổng tải bảo mật theo đúng người không?
- Có kiểm tra hai bước hoặc approval với export nhạy cảm không?
- Có giảm trường và tự động hết hạn link không?
- Có phát hiện gửi nhầm, thu hồi và phản ứng sự cố không?
- Có cần DPIA/đánh giá chuyên môn theo hoạt động và luật áp dụng không?

Tình huống này minh họa hạn chế của phép nhân: **một mức hậu quả rất cao không nên bị triệt tiêu chỉ bằng con số likelihood thấp thiếu bằng chứng**.

## 17. Risk register: cấu trúc nên lưu

Một risk register tốt cần đọc được bởi Product, Privacy, Engineering, Legal và người phê duyệt.

### 17.1. Các trường quan trọng

| Nhóm | Nội dung |
| --- | --- |
| **Nhận diện** | Risk ID, tiêu đề, processing activity ID, phiên bản đánh giá |
| **Ngữ cảnh** | Mục đích, đối tượng, nhóm dữ liệu, ranh giới, bên nhận |
| **Kịch bản** | Nguồn/nguyên nhân, sự kiện và hậu quả cụ thể với cá nhân |
| **Đánh giá vốn có** | Likelihood, impact, lý do, độ bất định, cơ sở dữ liệu/evidence |
| **Kiểm soát** | Control ID, cơ chế, owner, trạng thái, test và bằng chứng |
| **Đánh giá còn lại** | Likelihood/impact sau kiểm soát, lý do và giới hạn |
| **Tuân thủ** | Căn cứ/điều kiện xử lý, hard stop, PIA/DPIA khi cần |
| **Quyết định** | Avoid, mitigate, accept hoặc chưa triển khai; thẩm quyền |
| **Tiến độ** | Việc cần làm, thời hạn, phụ thuộc và trạng thái |
| **Tái đánh giá** | Trigger, ngày review, người kiểm tra, sự cố hoặc thay đổi |

### 17.2. Mẫu YAML minh họa

~~~yaml
risk_id: PRIV-RISK-EXAMPLE-017
assessment_version: "1.0"
title: "Liên kết lịch sử học cho mục đích ngoài phạm vi"
processing_activity_id: optional_learning_analytics
purpose_id: learning_usage_reporting

data_subjects:
  - learners
data_categories:
  - learning_event
  - pseudonymous_user_reference
  - fine_grained_timestamp

data_flow:
  source: learning_service
  destinations:
    - analytics_warehouse
    - approved_vendor_pending_review

scenario:
  cause: "Event chứa định danh ổn định và nhiều consumer"
  event: "Dữ liệu bị kết hợp ngoài mục đích hoặc được mở quyền quá rộng"
  consequence: "Theo dõi hành vi và suy luận ảnh hưởng quyền riêng tư"

inherent:
  likelihood: 4
  impact: 4
  score: 16
  level: HIGH
  evidence_ref: "REVIEW_SOURCE_REQUIRED"
  uncertainty: "Vendor configuration pending verification"

controls:
  - id: CTRL-PURPOSE-GATE
    mechanism: "Kiểm tra mục đích tại điểm xử lý"
    status: IMPLEMENTATION_PENDING
    owner: data_platform_team
    evidence_ref: null
  - id: CTRL-SCHEMA-REDUCTION
    mechanism: "Giảm trường và độ chi tiết ở luồng analytics"
    status: TEST_PENDING
    owner: analytics_team
    evidence_ref: null

residual:
  status: NOT_YET_CONFIRMED
  likelihood: null
  impact: null
  level: null

legal_and_privacy_gate:
  applicable_law_review: REQUIRED
  lawful_processing_conditions: VERIFY
  dpia_screening: REQUIRED

decision:
  state: DO_NOT_LAUNCH_UNTIL_REVIEW
  risk_owner: product_data_owner
  required_approvers:
    - privacy
    - accountable_business_owner
  accepted_at: null

review:
  trigger:
    - "new_consumer_or_vendor"
    - "data_category_change"
    - "consent_policy_change"
    - "control_failure"
  due_date: SET_BY_OWNER
~~~

Mẫu trên **cố ý để residual chưa có điểm** vì kiểm soát chưa được chứng minh. Không điền con số dư rủi ro “mong muốn” vào hồ sơ phát hành rồi xem như bằng chứng.

### 17.3. Khi nào cần tách nhiều rủi ro?

Nếu cùng pipeline có hai kịch bản **khác hậu quả hoặc cách kiểm soát**, nên tách. Ví dụ:

- Rủi ro A: SDK phát dữ liệu trái với lựa chọn người dùng.
- Rủi ro B: warehouse giữ dữ liệu quá lâu.
- Rủi ro C: một admin xem dữ liệu của người khác ngoài nhiệm vụ.
- Rủi ro D: báo cáo nhóm nhỏ dẫn tới nhận diện lại.

Không tạo một dòng “Privacy Risk” duy nhất với điểm trung bình vì sẽ khó xác định biện pháp và chủ sở hữu phù hợp.

## 18. Quy trình đánh giá và ra quyết định

~~~mermaid
flowchart TD
    A["Đề xuất tính năng hoặc thay đổi xử lý"] --> B["Xác định mục đích,<br/>căn cứ, dữ liệu và data map"]
    B --> C{"Đã đáp ứng điều kiện<br/>pháp lý bắt buộc?"}
    C -->|"Không / chưa rõ"| X["Dừng hoặc làm rõ trước<br/>không dùng risk acceptance để bỏ qua"]
    C -->|"Có căn cứ để đánh giá"| D["Viết các kịch bản rủi ro<br/>hậu quả với cá nhân"]
    D --> E["Chấm likelihood / impact<br/>và mức bất định"]
    E --> F["Xác định biện pháp<br/>Privacy by Design"]
    F --> G{"Control đã thực thi<br/>và kiểm chứng?"}
    G -->|"Chưa"| H["Giữ rủi ro chưa giảm;<br/>theo dõi việc cần làm"]
    H --> F
    G -->|"Rồi"| I["Chấm residual risk<br/>và rà DPIA/PIA"]
    I --> J{"Còn rủi ro cao, hard stop<br/>hoặc điều kiện đặc biệt?"}
    J -->|"Có"| K["Escalate / đổi thiết kế /<br/>thủ tục bắt buộc khi áp dụng"]
    J -->|"Không"| L["Quyết định theo thẩm quyền,<br/>đặt owner và thời điểm review"]
    L --> M["Triển khai, giám sát,<br/>đánh giá lại khi thay đổi"]
~~~

Điểm mấu chốt là **các cổng không thể thay nhau**: phải đánh giá điều kiện xử lý, sau đó mức rủi ro và biện pháp, rồi quyết định quyền phát hành. Trong trường hợp luật yêu cầu tham vấn cơ quan giám sát trước xử lý vì còn rủi ro cao không được giảm thiểu đủ, **phê duyệt nội bộ không thay thế quy trình đó**.

## 19. DPIA/PIA và ma trận rủi ro: liên quan nhưng không giống nhau

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** là hoạt động đánh giá có cấu trúc hơn: xem sự cần thiết, tương xứng, hoạt động xử lý, hậu quả với người có dữ liệu, kiểm soát và rủi ro còn lại.

**Ma trận rủi ro** là một công cụ **bên trong** đánh giá đó, giúp trình bày các kịch bản và ưu tiên hành động. Một bảng 5×5 không thay thế hồ sơ DPIA nếu luật áp dụng yêu cầu.

### 19.1. Ví dụ GDPR

Trong phạm vi **GDPR Điều 35**, DPIA được yêu cầu khi một loại xử lý có khả năng gây **rủi ro cao đối với quyền và tự do của cá nhân** theo điều kiện luật; cần xét đặc điểm xử lý, mục đích, mức độ và ngữ cảnh. Với **Điều 36**, một số trường hợp còn rủi ro cao không được giảm thiểu đủ có thể yêu cầu **tham vấn trước** với cơ quan giám sát.

Bài học không áp dụng tự động điều khoản GDPR cho mọi dịch vụ tại Việt Nam. Tổ chức phải xác định **luật áp dụng và quy định chi tiết tại thời điểm triển khai**, đồng thời xem các nghĩa vụ đánh giá tác động ở Việt Nam hoặc khu vực liên quan.

### 19.2. DPIA thường đi sâu hơn điểm số

| Câu hỏi | Ma trận 5×5 | Đánh giá tác động chuyên sâu |
| --- | --- | --- |
| Kịch bản nào ưu tiên xử lý? | Hỗ trợ sàng lọc | Xem hệ quả rộng và liên hệ giữa các rủi ro |
| Dữ liệu có cần để đạt mục đích không? | Không tự kết luận | Phân tích tính cần thiết và phương án ít xâm phạm |
| Hoạt động có tương xứng không? | Không thể tính tự động từ điểm | Xem tác động/quyền, lựa chọn thay thế, safeguards |
| Người dùng bị ảnh hưởng thế nào? | Tóm tắt trên thang severity | Phân tích nhóm, hậu quả ngắn/dài hạn, tính đảo ngược |
| Kiểm soát có đủ không? | Hỗ trợ chấm lại residual | Đánh giá mức bao phủ, hiệu quả và rủi ro còn lại |
| Có nghĩa vụ tham vấn hay thông báo không? | Không tự trả lời | Xác định theo luật, loại xử lý, kết luận đánh giá |
| Có thể phát hành không? | Hỗ trợ quyết định | Phải đáp ứng pháp luật, governance và các điều kiện bắt buộc |

## 20. Quyền quyết định chấp nhận rủi ro: ai làm gì?

### 20.1. Vai trò minh họa

| Vai trò | Trách nhiệm |
| --- | --- |
| **Product/Data Owner** | Mô tả mục đích, giá trị sản phẩm, người bị ảnh hưởng và các phương án thay thế |
| **Engineering/Architecture** | Cung cấp data map, thiết kế kiểm soát, bằng chứng kiểm thử và khả năng xử lý quyền |
| **Security** | Đánh giá các kịch bản lộ dữ liệu, vượt quyền, giả mạo, sự cố và biện pháp bảo vệ |
| **Privacy/DPO nếu có** | Đánh giá tác động với cá nhân, tính tối thiểu hóa, minh bạch, quyền và quy trình quản trị |
| **Legal/Compliance** | Xác định nghĩa vụ và điều kiện pháp lý, trường hợp phải thực hiện DPIA/tham vấn theo luật |
| **Risk Owner** | Chịu trách nhiệm theo dõi rủi ro còn lại và thực hiện kế hoạch xử lý |
| **Approver có thẩm quyền** | Ra quyết định theo policy, ghi điều kiện, phạm vi và trách nhiệm; không bỏ qua hard stop |

Một người có thể nắm nhiều vai trò trong tổ chức nhỏ, nhưng nên **tránh tự đánh giá, tự kiểm chứng và tự chấp nhận mọi rủi ro nghiêm trọng** mà không có đánh giá độc lập phù hợp.

### 20.2. Một quyết định chấp nhận hợp lệ về mặt quản trị cần gì?

- Risk ID và kịch bản chính xác.
- Trạng thái điều kiện pháp lý.
- Inherent score, residual score và bằng chứng kiểm soát.
- Lý do vì sao phần còn lại nằm trong ngưỡng, hoặc giải trình quy trình escalation khi ngoại lệ được phép.
- Người chấp nhận có thẩm quyền, thời điểm và phạm vi áp dụng.
- Thời hạn hiệu lực, trigger và ngày đánh giá lại.
- Nghĩa vụ giám sát và cơ chế dừng khi rủi ro tăng.
- Các việc còn mở cùng owner và deadline; không che dấu biện pháp bắt buộc chưa làm.

Một dòng `accepted_by=PM` không đủ nếu chính sách yêu cầu Privacy/Legal hoặc đã phát hiện hard stop.

## 21. Chấp nhận rủi ro có điều kiện và ngoại lệ tạm thời

Trong thực tế, một tính năng có thể tồn tại rủi ro còn lại không bằng 0. Điều đó không có nghĩa mọi dự án phải chờ rủi ro bằng 0 mới được vận hành, nhưng sự chấp nhận cần **có giới hạn và dựa trên bằng chứng**.

### 21.1. Ví dụ điều kiện chấp nhận

Một luồng thống kê tổng hợp không còn gửi lịch sử học mức cá nhân cho vendor, đã có test về nhóm quá nhỏ, data map và retention. Residual được đánh giá Trung bình, không có hard stop hoặc nghĩa vụ đánh giá chưa hoàn tất.

Quyết định có thể ghi:

- Phạm vi chỉ bao gồm `monthly_course_completion_summary`, không bao gồm dữ liệu cá nhân ở cấp sự kiện.
- Cho phép vận hành sau khi test suppression/giảm chi tiết và phân quyền đã đạt.
- Tái đánh giá nếu thêm chiều phân nhóm, export mới, consumer mới hoặc retention dài hơn.
- Chủ sở hữu kiểm tra mỗi kỳ đã xác định và báo cáo sự cố/ngoại lệ.
- Không cho dùng quyết định này làm phê duyệt cho mục đích tiếp thị cá nhân.

### 21.2. Ngoại lệ phải có thời hạn

Một ngoại lệ tạm thời nên có `exception_id`, phạm vi, lý do, owner, ngày hết hạn, các biện pháp tạm thời, trigger ngừng hoạt động và người phê duyệt. **Không tự gia hạn vô hạn** chỉ bằng cách lùi deadline.

Trong trường hợp không thể đáp ứng nghĩa vụ bắt buộc, không tạo “ngoại lệ kinh doanh” để tiếp tục xử lý trái yêu cầu.

## 22. Tính bất định và sai lệch khi chấm điểm

Ma trận là **thang thứ bậc định tính**, không phải phép đo xác suất có độ chính xác khoa học. Dễ xảy ra các sai lệch:

- **Optimism bias:** chấm likelihood thấp vì tin “đội mình làm tốt”.
- **Absence-of-evidence bias:** không thấy sự cố nên coi không có rủi ro.
- **Availability bias:** một sự cố gần đây khiến mọi kịch bản tương tự đều bị đánh giá quá cao mà thiếu bối cảnh.
- **False precision:** coi điểm 12 chính xác gấp đôi điểm 6.
- **Averaging bias:** lấy trung bình để che một hậu quả nghiêm trọng với nhóm nhỏ.
- **Organizational-interest bias:** tối ưu tác động kinh doanh thay vì hậu quả với chủ thể dữ liệu.
- **Control optimism:** giảm điểm nhờ biện pháp chưa triển khai.
- **Scope blindness:** bỏ qua SDK, vendor, warehouse, export và dữ liệu suy luận.

### 22.1. Cách giảm sai lệch

1. Dùng định nghĩa thang điểm với **ví dụ chuẩn**.
2. Chấm kịch bản cụ thể, không chấm chung tên công nghệ.
3. Mời nhiều góc nhìn: Product, Privacy, Engineering, Security, Legal và người hiểu nhóm người dùng.
4. Ghi giả định, bằng chứng và **độ tin cậy** của mỗi điểm.
5. Xem tác động nghiêm trọng nhất có căn cứ, không chỉ số người và tiền phạt.
6. Dùng chính sách escalation độc lập với phép nhân.
7. Hiệu chỉnh đánh giá từ sự cố, khiếu nại, test, feedback và thay đổi thiết kế.
8. Với rủi ro không chắc chắn nhưng có khả năng hậu quả rất nặng, cân nhắc **đánh giá chuyên sâu trước khi phát hành**.

### 22.2. Ghi mức tin cậy

~~~yaml
assessment_confidence:
  likelihood: low
  reason: "Chưa kiểm tra thực tế danh sách consumer và vendor"
  impact: medium
  reason_impact: "Đã biết loại dữ liệu; chưa đánh giá nhóm trẻ em"
  action: "Thu thập bằng chứng rồi chấm lại trước quyết định phát hành"
~~~

Không tự biến `confidence=low` thành lý do hạ rủi ro. Nó là dấu hiệu cần bổ sung bằng chứng hoặc chọn phương án ít xâm phạm hơn.

## 23. Giám sát sau triển khai và trigger đánh giá lại

Rủi ro privacy thay đổi khi dữ liệu, sản phẩm, con người và bên nhận thay đổi. Một đánh giá lúc thiết kế có thể trở nên lỗi thời.

### 23.1. Các trigger quan trọng

- Bổ sung mục đích xử lý hoặc tái sử dụng dữ liệu cho mục đích khác.
- Thêm trường dữ liệu nhạy cảm, vị trí chính xác hoặc lịch sử hành vi chi tiết.
- Thay đổi từ thống kê tổng hợp sang theo dõi theo người dùng.
- Mở rộng đối tượng sang trẻ em hoặc nhóm dễ bị tổn thương.
- Thêm vendor, consumer, SDK, nơi lưu hoặc vùng xử lý dữ liệu.
- Tăng retention hoặc mở bản export dữ liệu mới.
- Bổ sung AI/profiling/quyết định có ảnh hưởng đáng kể.
- Tăng quy mô người dùng hoặc tần suất sự kiện.
- Một control bị tắt, kiểm thử thất bại hoặc xảy ra sự cố.
- Có khiếu nại, yêu cầu quyền dữ liệu hoặc phát hiện hậu quả không dự kiến.
- Thay đổi pháp luật, chính sách xử lý hoặc hướng dẫn áp dụng.

### 23.2. Chỉ số nên đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Rủi ro Cao/Rất cao chưa có quyết định xử lý | Tồn đọng cần escalation |
| Control chưa kiểm chứng nhưng đã giảm residual | Sai lệch cần sửa ngay |
| Bên nhận hoặc consumer chưa có data map/purpose | Nguy cơ xử lý ngoài phạm vi |
| Dữ liệu cá nhân xuất hiện bất ngờ trong log | Thiếu tối thiểu hóa và bảo vệ |
| Job chạy sau withdrawal | Hiệu lực lựa chọn có vấn đề |
| Yêu cầu xóa chậm hoặc vendor chưa xác nhận | Rủi ro không thực hiện quyền |
| Record quá hạn retention | Nguy cơ tăng dần theo thời gian |
| Thay đổi schema chưa được privacy review | Mở rộng dữ liệu ngoài kiểm soát |
| Rủi ro được đánh giá lại sau sự cố/feature | Khả năng thích ứng của governance |

Không nên xây dashboard giám sát toàn bộ hành vi cá nhân chỉ để theo dõi chỉ số rủi ro. Dùng thống kê tổng hợp và bằng chứng có quyền truy cập giới hạn.

## 24. Gắn ma trận với pipeline kỹ thuật và release gate

Một risk register chỉ có giá trị khi quyết định được chuyển thành công việc và kiểm tra cụ thể.

### 24.1. Từ risk ID đến acceptance criteria

Ví dụ `PRIV-RISK-017` về chia sẻ event tiến độ:

| Hành động | Chủ sở hữu | Tiêu chí kiểm chứng |
| --- | --- | --- |
| Loại trường thừa trong event | Backend | Contract test không còn raw IP/location/PII không cần |
| Giới hạn consumer | Platform | Chỉ consumer đã duyệt nhận topic, kiểm tra permission |
| Chặn mục đích analytics khi không đủ điều kiện | Analytics | Integration test không phát event ra vendor sau DENY/WITHDRAW |
| TTL cho DLQ và warehouse | Data Platform | Cấu hình và kiểm thử dọn dữ liệu |
| Kiểm tra vendor | Privacy/Procurement | Phạm vi dữ liệu, mục đích, nơi xử lý và cơ chế quyền đã xác nhận |
| Xóa dữ liệu dẫn xuất đủ điều kiện | Data Owner | Rights workflow thực thi và đối soát từng đích |
| Review residual | Privacy/Risk Owner | Bằng chứng control đủ, chấm lại có lý do |

### 24.2. Ví dụ rule trong release checklist

~~~text
if any legally_required_condition == NOT_MET:
    block_release()
else if residual_risk == CRITICAL:
    block_release_and_escalate()
else if residual_risk == HIGH:
    require_specialized_review_and_required_assessments()
    release_only_if_all_applicable_conditions_are_met()
else:
    require_named_owner_and_review_schedule()
    release_according_to_approved_governance_policy()
~~~

Đây là **mã giả quản trị**, không phải bộ máy tự xác định luật. Mức `HIGH` không có nghĩa có thể vượt mọi nghĩa vụ nếu được ký đủ chữ; các thủ tục bắt buộc phải được hoàn tất trước khi phát hành theo yêu cầu áp dụng.

## 25. Tình huống tổng hợp: nền tảng học cho nhiều đối tượng

**Bối cảnh giả định:** `LearningHub` phục vụ học viên tự đăng ký, người dùng trẻ tuổi và các tổ chức đào tạo. Đội sản phẩm đề xuất ba thay đổi:

- **A — Gợi ý lộ trình:** dùng lịch sử học chi tiết và sở thích để cá nhân hóa.
- **B — Báo cáo cho doanh nghiệp:** xuất tỷ lệ hoàn thành khóa học theo nhóm nhân viên.
- **C — Chia sẻ với đối tác quảng cáo:** gửi event hoạt động học tập kèm ID ổn định cho một nền tảng tiếp thị ngoài hệ thống.

### 25.1. Bước 1: viết kịch bản rủi ro

**A:** nếu mô hình gợi ý dựa trên dữ liệu không đủ đại diện hoặc suy luận ngoài mục đích, người học có thể bị xếp hạng sai hoặc không được giới thiệu cơ hội học phù hợp; rủi ro tăng nếu kết quả quyết định quyền lợi đáng kể.

**B:** nếu nhóm nhân viên quá nhỏ hoặc nhiều bộ lọc được cho phép, người quản lý có thể suy ra kết quả của một cá nhân, dù báo cáo được gọi là “tổng hợp”.

**C:** nếu event cá nhân được chuyển và liên kết với dữ liệu bên thứ ba, người học có thể bị theo dõi/lập hồ sơ ngoài kỳ vọng; tác động tăng nếu dữ liệu về khóa học tiết lộ chủ đề nhạy cảm.

### 25.2. Bước 2: đánh giá vốn có minh họa

| Kịch bản | Likelihood | Impact | Score / Mức | Giả định cần kiểm tra |
| --- | --- | --- | --- | --- |
| A — Cá nhân hóa gây suy luận sai | 3 | 3 | 9 — Trung bình | Mô hình chỉ gợi ý, chưa ảnh hưởng quyết định quan trọng |
| B — Nhận diện lại từ nhóm nhỏ | 4 | 4 | 16 — Cao | Có bộ lọc chi tiết và nhóm rất nhỏ |
| C — Liên kết hồ sơ quảng cáo | 4 | 5 | 20 — Rất cao | ID ổn định, chia sẻ rộng, dữ liệu hoạt động nhạy cảm |

Đây là **số điểm giả định để học cách áp dụng thang**, không phải đánh giá một dịch vụ thực tế. Nếu nhóm người dùng có trẻ em hoặc kết quả AI ảnh hưởng lớn tới quyền lợi, cần xem lại kịch bản A và có thể thay thang tác động.

### 25.3. Bước 3: chọn biện pháp theo kịch bản

| Kịch bản | Thiết kế giảm thiểu hoặc tránh | Bằng chứng cần |
| --- | --- | --- |
| A | Chỉ dùng chủ đề cần thiết, nêu rõ gợi ý không quyết định quyền lợi; cho đổi lựa chọn và sửa dữ liệu sai | Mô tả mục đích, kiểm thử đầu ra, quyền, mô hình và data contract |
| B | Không xuất nhóm quá nhỏ, hạn bộ lọc, kiểm tra liên kết nhiều dashboard; chỉ cho quản lý xem báo cáo phù hợp | Test differencing/small groups, export control, permission |
| C | Xem phương án **không chia sẻ event cá nhân**, dùng số liệu tổng hợp nếu đáp ứng; đánh giá căn cứ, vendor và mục đích độc lập | Data map, privacy/legal review, test outbound, DPA/điều kiện chia sẻ phù hợp |

### 25.4. Bước 4: quyết định có điều kiện

- **A:** có thể tiếp tục đánh giá nếu mục đích, căn cứ và tác động được xác định; không tự coi “gợi ý” là luôn vô hại.
- **B:** chưa mở chức năng bộ lọc chi tiết nếu nhóm nhỏ có thể nhận diện lại; ưu tiên thử phương án tổng hợp/hạn chế xuất.
- **C:** nếu không chứng minh được mục đích và điều kiện xử lý phù hợp hoặc hậu quả còn rất cao, **không triển khai theo phương án hiện tại**; risk appetite không thay nghĩa vụ pháp luật.

### 25.5. Bước 5: đánh giá sau thay đổi

Khi biện pháp đã thực thi:

| Kịch bản | Residual giả định | Điều kiện đi kèm |
| --- | --- | --- |
| A | 2 × 2 = 4 — Thấp | Đã test dữ liệu tối thiểu, quyền thay đổi và giới hạn sử dụng kết quả |
| B | 2 × 3 = 6 — Trung bình | Đã kiểm thử nhóm nhỏ, hạn bộ lọc, export và nhận diện lại |
| C | Nếu bỏ toàn bộ luồng cá nhân, **đóng rủi ro của luồng không triển khai** | Đánh giá riêng rủi ro của báo cáo thay thế, nếu có |

Không tự chọn những con số residual này nếu thiếu bằng chứng. Điểm học tập: **tránh một hoạt động rủi ro có thể tốt hơn cố giảm điểm cho chính hoạt động đó**.

## 26. Bài tập tự luyện: chấm điểm và chọn cách xử lý

### Đề bài

Một ứng dụng học trực tuyến có bốn phát hiện:

1. `R-01`: Backend log đầy đủ request body của chức năng cập nhật hồ sơ, có thể chứa email, thông tin riêng và token.
2. `R-02`: Dashboard báo cáo tỷ lệ học viên hoàn thành theo tháng và lớp học, cho phép chọn bộ lọc đến nhóm 1–2 người.
3. `R-03`: Người dùng rút lại đồng ý phân tích tùy chọn, nhưng consumer còn chờ trong queue không kiểm tra lại trạng thái khi xử lý.
4. `R-04`: Sự kiện email dịch vụ được gửi tới một nhà cung cấp đã có hợp đồng nhưng chưa có bằng chứng quá trình xóa bản sao khi nhận yêu cầu hợp lệ.

Hãy thực hiện:

- Viết **một risk statement** cho mỗi phát hiện theo mẫu nguyên nhân → sự kiện → hậu quả → người bị ảnh hưởng.
- Chấm `Likelihood` và `Impact` từ 1 đến 5, giải thích lý do và mức bất định.
- Tính điểm, xác định ngưỡng, xem có **hard stop/escalation** nào không.
- Chọn một hoặc nhiều biện pháp: tránh, giảm, thay đổi vendor, thu hẹp dữ liệu hoặc chưa triển khai.
- Xác định **bằng chứng kiểm thử** cần có trước khi chấm lại residual.
- Nêu ai là risk owner và ai phải review/phê duyệt theo policy tổ chức.
- Xác định trigger đánh giá lại sau khi sản phẩm thay đổi.

### Gợi ý phân tích

**R-01 — Log payload:** có thể xảy ra thường xuyên nếu middleware ghi mọi request. Hậu quả phụ thuộc loại dữ liệu thực tế; token/PII có thể tăng mức nghiêm trọng. Ưu tiên **không log nội dung thừa**, loại/che trường, giảm quyền truy cập và retention; test log thực tế trước khi giảm điểm.

**R-02 — Nhóm quá nhỏ:** nếu dashboard cho phép nhóm 1–2 người, có đường suy ra thông tin cá nhân dù không lộ tên. Kiểm tra số lượng nhóm tối thiểu phù hợp, truy vấn chênh lệch giữa nhiều bộ lọc, hạn export và quyền; không tự gọi số liệu là vô danh.

**R-03 — Queue sau withdrawal:** nếu consumer vẫn xử lý mỗi lần, likelihood có thể cao dù hạ tầng không bị tấn công. Đưa **policy check tại điểm thực thi**, revision, idempotency và test event cũ đến trễ; kiểm tra tác vụ tồn và nhà nhận.

**R-04 — Vendor evidence:** không có xác nhận xóa có thể là rủi ro **không thực hiện đầy đủ quyền**. Cần xem vai trò bên nhận, quy định/hợp đồng, callback/ticket, đối soát và retention của vendor. Không tự đánh dấu yêu cầu hoàn tất chỉ vì đã gửi API.

**Bài học:** điểm số chỉ là một phần. Có tình huống cần **dừng xử lý hoặc sửa điều kiện pháp lý** dù phép nhân không cao. Mỗi quyết định cần gắn với rủi ro cụ thể và bằng chứng kiểm soát thực tế.

## 27. Checklist đánh giá và chấp nhận rủi ro privacy

### Mô tả và phạm vi

- [ ] Mục đích, căn cứ/điều kiện xử lý và phạm vi pháp lý đã được xác định.
- [ ] Đã lập data map qua client, API, service, event broker, warehouse, log, backup và vendor.
- [ ] Đã xác định nhóm người có dữ liệu, gồm trẻ em hoặc nhóm dễ bị tổn thương nếu có.
- [ ] Rủi ro được viết thành kịch bản có nguyên nhân, sự kiện, hậu quả cụ thể.
- [ ] Đã xét các nguy cơ xảy ra **ngay cả khi hệ thống chạy đúng thiết kế**.

### Chấm điểm và độ bất định

- [ ] Thang likelihood/impact có định nghĩa và kỳ đánh giá nhất quán.
- [ ] Impact phản ánh tác động với quyền/lợi ích của cá nhân, không chỉ thiệt hại doanh nghiệp.
- [ ] Đã xem tác động nghiêm trọng với nhóm nhỏ, dữ liệu nhạy cảm và tính khó khắc phục.
- [ ] Có ma trận, ngưỡng và quy tắc escalation ngoài phép nhân.
- [ ] Mỗi điểm có lý do, bằng chứng và mức độ tin cậy; chưa đủ thông tin thì không tự chấm thấp.

### Kiểm soát và residual

- [ ] Đã cân nhắc loại bỏ mục đích hoặc dữ liệu không cần trước khi thêm kiểm soát.
- [ ] Mỗi control gắn một kịch bản cụ thể và chỉ rõ cơ chế giảm likelihood/impact.
- [ ] Chỉ dùng biện pháp **đã triển khai và kiểm chứng** để giảm điểm residual.
- [ ] Đã kiểm thử quyền truy cập, default, chia sẻ, retention, quyền cá nhân và các đường async.
- [ ] Rủi ro vốn có, kế hoạch và rủi ro còn lại được lưu tách biệt.
- [ ] Không dùng bảo hiểm/hợp đồng để giả định đã loại bỏ ảnh hưởng tới cá nhân.

### Chấp nhận và tuân thủ

- [ ] Đã kiểm tra hard stop/điều kiện pháp luật riêng với risk score.
- [ ] Đã xem PIA/DPIA và thủ tục cần thiết theo luật áp dụng.
- [ ] Có risk owner, người review, approver đủ thẩm quyền và quyết định có phạm vi.
- [ ] Quyết định chấp nhận có lý do, thời hạn, chỉ số giám sát và trigger đánh giá lại.
- [ ] Không phát hành khi còn biện pháp bắt buộc chưa hoàn tất hoặc rủi ro không được xử lý theo nghĩa vụ.

### Giám sát vận hành

- [ ] Có chỉ số và quy trình phát hiện dữ liệu thừa, sai mục đích, vendor chưa xác nhận và quyền chưa được thực thi.
- [ ] Có cơ chế mở lại đánh giá sau thay đổi schema, purpose, SDK, vendor, quy mô hoặc retention.
- [ ] Đã định nghĩa đường escalation cho rủi ro cao, sự cố hoặc hậu quả bất ngờ.
- [ ] Audit/risk evidence được phân quyền, tối thiểu hóa và giới hạn thời hạn lưu phù hợp.
- [ ] Các ví dụ, ma trận và phương án xử lý được hiệu chỉnh qua kiểm thử thực tế.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 5 (nguyên tắc xử lý), Điều 24–25 (trách nhiệm và bảo vệ dữ liệu theo thiết kế/mặc định), Điều 32 (an ninh xử lý), Điều 35 (DPIA) và Điều 36 (tham vấn trước khi áp dụng).
- **EDPB / Nhóm công tác Điều 29:** Hướng dẫn về **Data Protection Impact Assessment (DPIA) và xác định trường hợp có nguy cơ cao** (WP248 rev.01, được EDPB xác nhận). Nên đối chiếu tài liệu chính thức tại [EDPB](https://www.edpb.europa.eu/) khi triển khai.
- **ISO 31000:** *Risk management — Guidelines*, tham khảo nguyên tắc quản trị, ranh giới, phân tích, đánh giá, xử lý và giám sát rủi ro. **Không đồng nghĩa** có một ma trận số 5×5 bắt buộc cho privacy.
- **ISO/IEC 29134:** *Guidelines for privacy impact assessment*, tham khảo cách lập kế hoạch, thực hiện và báo cáo đánh giá tác động quyền riêng tư. Kiểm tra phiên bản tiêu chuẩn hiện hành khi sử dụng thực tế.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15** và các quy định chi tiết, pháp luật chuyên ngành có hiệu lực tại thời điểm xử lý. Các điều kiện đánh giá, quản lý và bảo vệ dữ liệu cần được xác định theo bối cảnh thực tế, không tự áp dụng nguyên mẫu GDPR hoặc điểm số minh họa.

Các nguồn là định hướng học tập, **không phải căn cứ để kết luận một hoạt động xử lý cụ thể đã tuân thủ pháp luật**. Tổ chức cần xác định luật áp dụng, quyền/lợi ích của cá nhân, điều kiện xử lý, quy trình và thẩm quyền tương ứng.

## Ghi nhớ

**Ma trận rủi ro privacy giúp chuyển một nguy cơ mơ hồ thành kịch bản có thể đánh giá, ưu tiên và kiểm chứng.** Hãy mô tả hậu quả **đối với người có dữ liệu**, chấm likelihood và impact có lý do, ghi rõ rủi ro vốn có, **chỉ giảm điểm khi biện pháp đã hoạt động**, rồi đánh giá rủi ro còn lại theo ngưỡng và thẩm quyền. **Mức chấp nhận của tổ chức không thay thế nghĩa vụ pháp lý, không xóa đi tác động với cá nhân và không phải lý do bỏ qua DPIA hoặc những điều kiện bắt buộc.** Privacy by Design ưu tiên tránh thu thập/chia sẻ không cần thiết, giảm dữ liệu, kiểm soát mục đích và quyền, theo dõi bằng chứng và đánh giá lại khi hệ thống thay đổi.
