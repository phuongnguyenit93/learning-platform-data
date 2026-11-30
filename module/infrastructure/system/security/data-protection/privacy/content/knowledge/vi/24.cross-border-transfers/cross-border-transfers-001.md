# Cross-border data transfer là gì?

> **Chương:** Chuyển dữ liệu xuyên biên giới  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích trước khi xử lý, tối thiểu hóa dữ liệu, minh bạch, quyền chủ thể, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, Data Engineering, Cloud/Platform, Security, Privacy/Legal, Vendor Management, Compliance, SRE và người phụ trách hoạt động xử lý dữ liệu.  
> **Kết quả cuối bài:** Xác định được một luồng dữ liệu có dấu hiệu xuyên biên giới, mô tả vai trò và đường đi, phân biệt rủi ro kỹ thuật với yêu cầu pháp lý của từng khu vực, lập hồ sơ kiểm soát và biết khi nào phải dừng để đánh giá.

> **Giới hạn quan trọng:** Đây là tài liệu đào tạo, không phải tư vấn pháp lý hoặc phê duyệt một giao dịch chuyển dữ liệu cụ thể. Định nghĩa pháp lý, trường hợp ngoại lệ, cơ chế chuyển, thủ tục và thời hạn khác nhau giữa quốc gia và có thể thay đổi. Các ví dụ là giả định; Privacy/Legal phải xác minh quy định có hiệu lực và toàn bộ chuỗi bên nhận trước khi triển khai.

## 1. Đặt vấn đề: dữ liệu không chỉ ở nơi đặt máy chủ

Một nền tảng học trực tuyến tại Việt Nam sử dụng cloud đặt ở Singapore để lưu tiến độ học viên. Nhân viên hỗ trợ của nhà cung cấp ở một quốc gia khác có quyền truy cập từ xa; log lỗi được gửi đến dịch vụ quan sát tại một khu vực nữa; nhóm Data thử gửi một phần lịch sử học tới AI API để phân tích.

Người dùng thấy ứng dụng tiếng Việt, đăng nhập bằng tài khoản trong nước và thanh toán bằng VND. Đội sản phẩm có thể cho rằng “dữ liệu vẫn thuộc doanh nghiệp Việt Nam”, nhưng thực tế có nhiều câu hỏi:

- Bản ghi hoặc bản sao dữ liệu cá nhân đang được lưu, xử lý và đọc từ những quốc gia nào?
- Ai quyết định mục đích, ai xử lý theo chỉ dẫn, ai là bên nhận tiếp theo?
- Có luồng nào được pháp luật liên quan xem là **chuyển dữ liệu cá nhân xuyên biên giới**?
- Những điều kiện pháp lý và nghĩa vụ đánh giá/hồ sơ nào phải thực hiện trước hoặc trong hoạt động?
- Dữ liệu đi qua vendor, subprocessor, API, backup, telemetry hoặc AI như thế nào?
- Nếu người học yêu cầu sửa, xóa, hạn chế xử lý hoặc có sự cố, dữ liệu ở nước ngoài được xử lý ra sao?

**Cross-border data transfer** (chuyển dữ liệu xuyên biên giới) là cách gọi chung cho việc dữ liệu được chuyển, tiết lộ, cho tiếp cận hoặc đưa vào hoạt động xử lý vượt qua ranh giới quốc gia/khu vực pháp lý. Tuy nhiên, **phạm vi pháp lý chính xác** không thể suy ra từ định nghĩa đời thường này: mỗi chế độ pháp luật đặt tiêu chí, trường hợp và thủ tục khác nhau.

### Tư duy cốt lõi

Một sơ đồ kiến trúc vẽ database ở Việt Nam và chữ “TLS” trên đường kết nối **không chứng minh mọi hoạt động đã ở trong nước**, cũng không đủ kết luận luồng chuyển hợp lệ. Cần truy vết **dữ liệu, danh tính, nơi lưu, nơi truy cập, bên nhận, mục đích và bản sao downstream**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt lưu trữ, truyền, truy cập từ xa, xử lý trên nền tảng nước ngoài và onward transfer.
2. Nhận biết dấu hiệu cross-border transfer trong kiến trúc cloud, SaaS, API, webhook, nhân sự hỗ trợ, backup và AI.
3. Phân vai exporter/importer, controller/processor/subprocessor theo hoạt động, không theo tên công ty.
4. Hiểu sự khác nhau giữa đánh giá tính hợp lệ của **hoạt động xử lý** và đánh giá **cơ chế chuyển xuyên biên giới**.
5. Mô tả các hướng tiếp cận pháp lý tiêu biểu của GDPR và Việt Nam mà không nhập nhằng giữa hai hệ thống.
6. Lập transfer inventory, bản đồ luồng, đánh giá rủi ro, phương án giảm dữ liệu và kiểm soát kỹ thuật.
7. Xây checklist/thí nghiệm kiểm tra vị trí, quyền, vendor, quyền chủ thể, retention và sự cố.

## 2. Phân biệt các thuật ngữ quan trọng

| Thuật ngữ | Giải thích vận hành | Câu hỏi gợi ý |
| --- | --- | --- |
| **Personal data** | Thông tin liên quan đến một người được xác định hoặc có thể xác định theo luật áp dụng | Trường này liên kết được tới ai, trực tiếp hay gián tiếp? |
| **Data export** | Gửi hoặc cung cấp dữ liệu từ hệ thống/vai trò hiện tại cho bên nhận khác | Xuất qua API, file, SDK, stream hay account nào? |
| **Cross-border transfer** | Khái niệm chung về hoạt động dữ liệu vượt biên giới; tiêu chí pháp lý khác nhau | Luật nào áp dụng, nơi nào là nguồn/đích? |
| **Cross-border access** | Người/hệ thống ở nước ngoài có thể truy cập dữ liệu | Ai truy cập, từ đâu, có tải/ghi log không? |
| **Remote processing** | Công việc xử lý được thực hiện từ địa điểm khác | Xử lý ở đâu và trong pháp nhân nào? |
| **Data localization** | Yêu cầu nhất định về vị trí lưu/xử lý theo luật riêng | Có quy định nội địa hóa cho loại dữ liệu/dịch vụ không? |
| **Data residency** | Lựa chọn/đặc tính nơi lưu dữ liệu | Chỉ primary storage hay cả log, backup, hỗ trợ? |
| **Data sovereignty** | Quan hệ giữa dữ liệu và quyền tài phán/kiểm soát pháp lý | Pháp luật và yêu cầu truy cập nào liên quan? |
| **Exporter / importer** | Bên xuất và bên nhận theo thuật ngữ/cơ chế cụ thể | Ai cung cấp cho ai, vai trò gì? |
| **Onward transfer** | Bên nhận tiếp tục chuyển dữ liệu cho một bên khác | Subprocessor hoặc destination tiếp theo ở đâu? |
| **Transfer mechanism** | Cơ chế/điều kiện pháp lý cho phép hoạt động chuyển theo luật áp dụng | Có adequacy, safeguards, hồ sơ/điều kiện tương ứng? |
| **Transfer impact/risk assessment** | Đánh giá tác động hoặc rủi ro do việc chuyển trong phạm vi quy định/cơ chế áp dụng | Có hồ sơ, quyết định, biện pháp và review không? |

### 2.1. “Chuyển” không nhất thiết là gửi một file

Một file CSV tải lên máy chủ nước ngoài là ví dụ trực quan. Nhưng dòng xử lý thực có thể là **một API call**, hệ thống cloud xử lý request theo khu vực khác, quyền hỗ trợ từ xa, đồng bộ log, truy cập BI, đồng bộ feature store hoặc backup tự động.

### 2.2. “Có Internet” không tự động nghĩa là chuyển pháp lý

Kết nối đi qua một nút mạng nước ngoài, một cá nhân đi du lịch với thiết bị có dữ liệu, hoặc người dùng tự gửi thông tin tới dịch vụ khác có thể được phân loại khác nhau theo các quy tắc liên quan. Cần **xác định đối tượng, bên nhận, quan hệ pháp lý và hoạt động thực tế**, không áp đặt một nhận định cho tất cả.

### 2.3. “Dữ liệu được mã hóa” không có nghĩa là không còn dữ liệu cá nhân

Nếu bên nhận có khóa giải mã hoặc bên xuất còn khả năng liên kết, dữ liệu vẫn có thể thuộc phạm vi dữ liệu cá nhân. Mã hóa là biện pháp giảm rủi ro; không tự biến hoạt động chuyển thành không chịu luật hoặc miễn mọi thủ tục.

## 3. Những tình huống thực tế cần rà soát

| Tình huống | Dữ liệu có thể vượt ranh giới thế nào? | Cần kiểm tra |
| --- | --- | --- |
| SaaS CRM nước ngoài | Đồng bộ hồ sơ khách qua API | Bên nhận, vai trò, quốc gia xử lý, mục đích |
| Cloud khu vực khác | DB, object storage, dịch vụ tính toán | Region, replica, backup, hỗ trợ, logging |
| Remote technical support | Nhân viên vendor ở nước ngoài mở màn hình/console | Danh tính, pháp nhân, dữ liệu được xem/xuất |
| CDN và telemetry | IP, request path, identifier và log được xử lý qua mạng lưới | Cấu hình, vùng log, retention và bên nhận |
| Email/SMS provider | Contact, template hoặc metadata tới vendor | Trường tối thiểu, subprocessor, cơ chế gửi |
| App analytics SDK | Thiết bị, sự kiện, ID gửi tới server nước ngoài | Thu tự động khi nào, mục đích, điều kiện |
| AI API | Prompt, tài liệu, embedding, log, output | Input có PII không, training/retention, vendor |
| Disaster recovery | Snapshot/backup được copy sang khu vực khác | Restore, khóa, retention, nghĩa vụ chuyển |
| Global HR platform | Hồ sơ người lao động lưu trên SaaS | Phân loại theo luật, trường hợp đặc thù và miễn thủ tục nếu có |
| Cross-border group company | Nhóm ở quốc gia khác nhận dữ liệu từ pháp nhân địa phương | Pháp nhân, vai trò, hợp đồng, onward sharing |
| Outsourced call center | Bên ngoài nghe/đọc ticket khách hàng | Nơi truy cập, record/call recording, quyền |
| Model experimentation | Dataset/feature gửi sang notebook/model registry | Mục đích nghiên cứu, giảm dữ liệu, đường xóa |

**Không kết luận chỉ dựa vào vendor có tên miền .com, tên tiếng nước ngoài hoặc invoice từ công ty toàn cầu.** Cần biết đúng hoạt động, nơi dữ liệu đi, nơi truy cập và pháp nhân thực tế.

## 4. Ba lớp phải đánh giá riêng

### Lớp A — Hoạt động xử lý dữ liệu cá nhân

Mục đích là gì, dữ liệu nào, nhóm chủ thể nào, có điều kiện/căn cứ phù hợp hay không, minh bạch ra sao, có quyền hạn chế/rút đồng ý hoặc yêu cầu khác không? Nếu hoạt động xử lý không đủ điều kiện, việc chọn máy chủ trong nước hay nước ngoài không sửa được gốc vấn đề.

### Lớp B — Hoạt động chuyển/tiết lộ xuyên biên giới

Luật áp dụng có coi luồng này là transfer không? Có điều kiện, cơ chế, đánh giá tác động, hồ sơ, thông báo hoặc thủ tục gì? Trường hợp miễn trừ cụ thể có áp dụng không? Bên nhận có được chia sẻ tiếp không?

### Lớp C — Kiểm soát bảo mật và vận hành

Identity/authorization, encryption/key management, vùng xử lý, network egress, log, subprocessor, DSAR, backup, incident và offboarding có được cấu hình và kiểm chứng không?

| Có A? | Có B? | Có C? | Đánh giá |
| --- | --- | --- | --- |
| Có | Có | Có | Có cơ sở để tiếp tục review và triển khai trong scope đã duyệt |
| Có | Thiếu | Có | Không lấy bảo mật thay cơ chế chuyển |
| Thiếu | Có | Có | Không lấy cơ chế chuyển thay điều kiện xử lý |
| Có | Có | Thiếu | Chưa đủ kiểm soát rủi ro thực tế |
| Chưa rõ | Chưa rõ | Chưa rõ | Không xuất dữ liệu thật để “thử” rồi đánh giá sau |

Trong hệ thống thực, ba lớp còn phụ thuộc pháp luật ngành, dữ liệu nhạy cảm, nghĩa vụ hợp đồng, quyền của chủ thể và yêu cầu của cơ quan có thẩm quyền.

## 5. Vai trò pháp lý và dòng dữ liệu

Một tổ chức có thể vừa là bên kiểm soát dữ liệu cho dịch vụ của mình, vừa là bên xử lý theo chỉ dẫn ở dịch vụ khác. **Vai trò gắn với hoạt động xử lý cụ thể, không chỉ tên của tổ chức.**

### Các quan hệ thường gặp

| Quan hệ | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Controller → Processor | Doanh nghiệp đưa dữ liệu khách vào SaaS để gửi thông báo | Chỉ dẫn, DPA, bảo mật, hỗ trợ quyền và xóa |
| Processor → Subprocessor | SaaS dùng cloud khác để lưu/giám sát | Điều kiện dùng bên xử lý phụ và onward transfer |
| Controller → Independent controller | Hai tổ chức dùng dữ liệu theo mục đích độc lập | Mỗi bên quyết định điều gì, căn cứ và trách nhiệm nào? |
| Joint controllers | Hai bên cùng quyết định một phần mục đích/phương tiện | Phân chia trách nhiệm theo luật áp dụng |
| Nội bộ cùng pháp nhân ở nhiều nơi | Nhân viên công ty truy cập từ nước khác | Quy tắc transfer từng chế độ và nghĩa vụ bảo mật vẫn cần xem |
| Pháp nhân trong cùng tập đoàn | Công ty con ở nước khác xử lý dữ liệu | Là bên pháp lý khác; không tự coi là “nội bộ miễn thủ tục” |

### Exporter/importer không thay tự động controller/processor

Thuật ngữ exporter và importer được sử dụng trong các cơ chế chuyển. Có trường hợp exporter là processor và importer là subprocessor hoặc controller. Mỗi hoạt động cần **bản đồ pháp nhân, quan hệ hợp đồng, quyền quyết định, nơi xử lý và các bên nhận tiếp theo**.

### Chia sẻ về sau cũng quan trọng

Luồng Việt Nam → quốc gia A → subprocessor quốc gia B có thể có nghĩa vụ bổ sung, ngay cả khi bên nhận đầu tiên có hợp đồng đầy đủ. Không chỉ lưu địa chỉ API đầu tiên mà bỏ qua chuỗi onward transfer.

## 6. Sơ đồ minh họa một chuỗi chuyển xuyên biên giới

~~~mermaid
flowchart LR
    U["Học viên tại Việt Nam"] --> A["Nền tảng học<br/>Controller"]
    A --> VDB[("Kho dữ liệu chính<br/>VN")]
    A --> C["Cloud / SaaS<br/>vùng nước ngoài A"]
    C --> SP["Subprocessor<br/>nước ngoài B"]
    C --> L["Logs / Analytics<br/>khu vực C"]
    C --> SUP["Remote support<br/>quốc gia D"]
    C --> BK[("Backup / DR<br/>vùng E")]
    A --> AR["Transfer register<br/>+ policy"]
    AR -.-> C
    AR -.-> SP
    AR -.-> L
    AR -.-> SUP
    AR -.-> BK
~~~

**Chú ý:** Mũi tên thể hiện đường xử lý cần khảo sát, không tự kết luận tất cả là “chuyển xuyên biên giới” theo một chế độ pháp luật. Có thể chưa biết quốc gia thực, vai trò hoặc khả năng truy cập; ghi UNKNOWN và yêu cầu nhà cung cấp xác minh thay vì tự điền theo tên vùng marketing.

### Sơ đồ phải bao gồm cả dữ liệu ẩn

Ngay cả khi database chính ở Việt Nam, **crash logs, truy cập hỗ trợ, CDN request, object thumbnail, AI prompt, metrics, backup, email và file export** có thể có dữ liệu cá nhân hoặc định danh gián tiếp. Data map nên chứa luồng tự động và thủ công.

## 7. Dữ liệu nào cần đưa vào transfer inventory?

Một transfer inventory không chỉ liệt kê “họ tên, email”. Nó cần phân loại dữ liệu cá nhân và bối cảnh tái nhận diện.

| Nhóm dữ liệu | Ví dụ | Điểm rủi ro |
| --- | --- | --- |
| Định danh trực tiếp | Tên, điện thoại, email, giấy tờ nhận dạng | Liên hệ trực tiếp, gian lận, lộ danh tính |
| Định danh gián tiếp | Stable ID, cookie, IP, device ID | Có thể ghép nguồn để nhận diện |
| Nghiệp vụ | Đơn hàng, tiến độ học, tương tác, vị trí | Suy luận hành vi hoặc quan hệ |
| Nội dung tự do | Ticket, chat, audio, ảnh, file upload | Có dữ liệu bất kỳ của nhiều chủ thể |
| Dữ liệu nhạy cảm | Sức khỏe, biometrics hoặc dữ liệu thuộc nhóm pháp lý đặc biệt | Yêu cầu bảo vệ/điều kiện cao tùy luật |
| Trẻ em và người được đại diện | Hồ sơ học sinh, người giám hộ | Nghĩa vụ quyền/đại diện cần đánh giá |
| Dữ liệu dẫn xuất | Profiling score, embedding, feature store | Vẫn có thể liên kết cá nhân |
| Thông tin vận hành | Logs, error traces, auth metadata | Dễ bị sao chép nhiều nơi |
| Dữ liệu đã biến đổi | Hashed/pseudonymized identifiers | Không mặc nhiên là ẩn danh |
| Backup/snapshot | Bản sao toàn bộ hoặc một phần dataset | Thời hạn lâu, restore tái sinh dữ liệu |

### Phải hiểu người nào bị ảnh hưởng

Một đơn hàng có người mua và người nhận; ticket có khách, nhân viên hỗ trợ và người được nhắc tên; dữ liệu học có thể có học viên, giáo viên và người giám hộ. Không giới hạn transfer inventory chỉ trong những người có account.

## 8. Chuyển, lưu, truy cập và dữ liệu đi qua: phân biệt đúng

### 8.1. Lưu tại nước ngoài

Tổ chức chủ động đưa hồ sơ người dùng tới database hoặc object storage đặt ngoài Việt Nam là tình huống dễ nhận diện. Cần biết cả nơi chính, replica, backup, search index và logs.

### 8.2. Truy cập từ nước ngoài

Nhân viên vendor có thể mở trang hỗ trợ và đọc hồ sơ mà không download file. Về rủi ro, **dữ liệu đã được tiếp cận bởi actor ở vị trí khác**, nên phải kiểm soát danh tính, vai trò, quyền, ghi nhận và phạm vi pháp lý phù hợp. Trong một số hệ luật, không phải mọi truy cập từ xa đều là transfer theo định nghĩa của riêng cơ chế đó.

### 8.3. Chuyển cho pháp nhân nước ngoài

Một công ty thuộc cùng tập đoàn ở nước khác có thể là bên nhận độc lập về mặt pháp lý. Không dùng nhãn “intra-group” để bỏ qua quan hệ controller/processor, hợp đồng và yêu cầu chuyển.

### 8.4. Nền tảng quốc tế xử lý dù giao diện nội địa

Một ứng dụng chạy tại Việt Nam nhưng gửi sự kiện/truy vấn lên dịch vụ AI hoặc SaaS nước ngoài có thể rơi vào định nghĩa chuyển của một số luật. Không mặc định rằng chỉ vì không lưu dài hạn ở nước ngoài thì không có chuyển.

### 8.5. Transit hoặc routing mạng

Các gói có thể đi qua nhiều điểm mạng. Không nên coi mỗi hop kỹ thuật là cùng một giao dịch transfer theo mọi hệ luật. Đối chiếu **ai thực sự nhận/được cho tiếp cận, xử lý gì và quy định áp dụng**; đồng thời vẫn đánh giá bảo mật kênh truyền.

### 8.6. Dữ liệu do chính chủ thể chuyển

Khi người dùng tự gửi dữ liệu của mình tới một dịch vụ ngoài nước, vai trò và nghĩa vụ có thể khác hoạt động do doanh nghiệp chuyển. Không tự suy luận miễn mọi nghĩa vụ khi doanh nghiệp thu/nhận/xử lý dữ liệu đó về sau.

### 8.7. Lưu trong nước không bảo đảm mọi truy cập đều trong nước

Region selection có thể chỉ bao phủ primary storage; nhà cung cấp có thể hỗ trợ từ xa, log ở region khác hoặc kích hoạt DR ở nơi khác. Cần xác minh giới hạn contractual và control-plane, không chỉ xem “region = VN” trong dashboard.

## 9. Luật nào áp dụng cho một hoạt động chuyển?

**Câu hỏi sai:** “Dữ liệu đi tới Singapore nên chỉ cần xem luật Singapore.”

**Câu hỏi đúng hơn:** “Dữ liệu của ai, ai xuất, ai nhận, tổ chức và hoạt động xử lý thuộc phạm vi những chế độ pháp luật nào, quy tắc chuyển của từng chế độ là gì và chúng tương tác ra sao?”

| Yếu tố | Cần xác minh |
| --- | --- |
| Chủ thể và nơi liên hệ | Không tự lấy quốc tịch làm tiêu chí duy nhất |
| Exporter | Pháp nhân, nơi thành lập, hoạt động xử lý |
| Importer | Pháp nhân, vai trò, nơi xử lý, hoạt động độc lập |
| Nguồn/đích | Dữ liệu đang ở đâu, truy cập từ đâu, địa điểm sau chuyển |
| Pháp luật áp dụng | Quy tắc lãnh thổ/hoạt động, luật ngành, nghĩa vụ hợp đồng |
| Mục đích | Dùng để làm gì, trong phạm vi nào |
| Cơ chế chuyển | Hồ sơ, biện pháp, quyết định hoặc điều kiện theo từng chế độ |
| Onward transfer | Bên nhận có thể chuyển tiếp theo cơ chế nào |
| Quyền và sự cố | Khả năng thực thi, thông báo, khắc phục và xóa |

### Đừng đánh đồng khái niệm của GDPR và Việt Nam

GDPR sử dụng một bài kiểm tra transfer có cấu trúc theo các tiêu chí của EDPB trong Chương V. Pháp luật Việt Nam định nghĩa các tình huống trong luật riêng. **Không thể lấy một checklist ba tiêu chí của EDPB làm định nghĩa thay thế cho Điều 20 Luật Bảo vệ dữ liệu cá nhân của Việt Nam, hoặc ngược lại.**

### Không có một “giấy phép toàn cầu” chung

Một hợp đồng vendor, chứng nhận bảo mật, SCC hoặc quyết định về tính đầy đủ trong một chế độ không tự đáp ứng mọi quy định chuyển dữ liệu của các nước khác. Phải đánh giá hoạt động theo mỗi chế độ áp dụng, tránh kết luận một tài liệu có hiệu lực toàn cầu.

## 10. GDPR: khi nào một luồng được coi là transfer theo Chương V?

Trong cách hướng dẫn của **European Data Protection Board (EDPB), Guidelines 05/2021, phiên bản cuối ngày 24/02/2023**, có ba tiêu chí tích lũy để nhận diện transfer thuộc Chương V GDPR:

1. Một controller hoặc processor **thuộc phạm vi GDPR cho hoạt động xử lý liên quan**.
2. Bên đó (**exporter**) tiết lộ, truyền hoặc bằng cách khác cung cấp dữ liệu cá nhân cho **một controller, joint controller hoặc processor khác** (**importer**).
3. Importer đặt tại **nước thứ ba** hoặc là **tổ chức quốc tế**, kể cả khi importer cũng thuộc phạm vi GDPR đối với hoạt động liên quan.

Đây là **cách đánh giá trong phạm vi GDPR**, không phải định nghĩa phổ quát cho mọi luật. Xem [EDPB Guidelines 05/2021, bản cuối](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en).

### 10.1. Ví dụ đáp ứng cả ba điều kiện

Một doanh nghiệp thuộc phạm vi GDPR truyền dữ liệu khách hàng cho một processor **là pháp nhân khác** tại nước thứ ba để cung cấp dịch vụ. Cần đánh giá Chương V, ngoài các nguyên tắc và điều kiện xử lý thông thường.

### 10.2. Ví dụ cần phân tích khác

Nhân viên của **cùng một pháp nhân** đi công tác nước ngoài và mở từ xa dữ liệu mà doanh nghiệp kiểm soát. Theo hướng dẫn EDPB, việc không có một importer là controller/processor **khác** có thể khiến kịch bản này không đáp ứng bài kiểm tra transfer của Chương V. Tuy nhiên, **rủi ro và nghĩa vụ bảo mật, quyền truy cập, kiểm soát thiết bị và các luật khác vẫn còn**.

Ngược lại, nhà thầu hỗ trợ thuộc **pháp nhân khác** ở nước thứ ba được phép truy cập dữ liệu có thể là tình huống transfer theo cơ chế GDPR, dù không download tệp.

### 10.3. Không đánh giá chỉ theo nơi người dùng cư trú

GDPR có quy tắc phạm vi lãnh thổ tại Điều 3. Việc controller/processor không đặt trụ sở trong EU không tự loại bỏ GDPR với một số hoạt động; và **một importer có thuộc GDPR** không tự làm mất yêu cầu xem Chương V khi các tiêu chí transfer được đáp ứng.

### 10.4. Dữ liệu đi về đâu mới là điều kiện cần nhưng chưa đủ

Một hostname ngoài EU, một tuyến mạng quốc tế hoặc một nhân viên làm việc từ xa không tự quyết định toàn bộ bài kiểm tra. Cần biết **exporter, importer, vai trò, sự tiết lộ dữ liệu và quốc gia/khu vực áp dụng**.

## 11. GDPR: những con đường chuyển được quy định trong Chương V

GDPR Chương V (Điều 44–50) yêu cầu transfer tới nước thứ ba/tổ chức quốc tế đáp ứng các điều kiện tương ứng, kể cả onward transfer. Các nhóm cần phân biệt:

| Cơ chế | Ý nghĩa khái quát | Không nên suy ra |
| --- | --- | --- |
| **Adequacy decision — Điều 45** | Quyết định của Ủy ban châu Âu về mức bảo vệ đầy đủ cho nước/khu vực/ngành/tổ chức theo phạm vi | Mọi bên nhận, mọi trường hoặc mọi mục đích tự nhiên hợp lệ |
| **Appropriate safeguards — Điều 46** | Những biện pháp bảo đảm quyền và biện pháp khắc phục hữu hiệu theo điều kiện được quy định | Chỉ ký giấy tờ là đủ nếu thực tế không thể bảo vệ |
| **Binding Corporate Rules — Điều 47** | Quy tắc ràng buộc nội bộ tập đoàn được phê duyệt theo điều kiện áp dụng | Bất kỳ “chính sách tập đoàn” nào cũng là BCR hợp lệ |
| **Một số derogations — Điều 49** | Ngoại lệ cho những tình huống cụ thể trong điều kiện chặt chẽ | Cơ chế mặc định cho chuyển định kỳ, quy mô lớn |

### 11.1. Adequacy không phải danh sách suy đoán

Kiểm tra **quyết định chính thức, trạng thái hiệu lực và phạm vi thực tế** (quốc gia, vùng, ngành hoặc khuôn khổ được chỉ rõ). Đừng giả định một nước “có luật privacy tốt” đồng nghĩa có adequacy dưới GDPR.

### 11.2. SCC là gì?

**Standard Contractual Clauses (SCCs)** là một dạng điều khoản hợp đồng tiêu chuẩn được sử dụng làm cơ chế phù hợp trong các trường hợp được quy định. SCC không tự loại bỏ việc đánh giá **khả năng thực thi bảo vệ tại nơi nhận**, vấn đề truy cập của cơ quan nhà nước và biện pháp bổ sung khi cần.

### 11.3. BCR là gì?

**Binding Corporate Rules** là khuôn khổ có điều kiện/phê duyệt cho những chuyển dữ liệu trong nhóm doanh nghiệp theo GDPR. Không tự đổi tên policy HR hoặc quy tắc bảo mật tập đoàn thành BCR.

### 11.4. Derogations không phải đường tắt

Điều 49 có các trường hợp riêng (chẳng hạn một số tình huống có đồng ý rõ ràng sau khi được thông tin về rủi ro, hoặc nhu cầu cụ thể trong hợp đồng theo điều kiện áp dụng). Không chọn một mục trong Điều 49 theo thói quen để thay đánh giá các con đường chính. Privacy/Legal phải xem tính cần thiết, phạm vi, tính lặp lại và điều kiện chặt chẽ của từng trường hợp.

### 11.5. Chương V không thay tất cả nghĩa vụ GDPR khác

Ngay cả khi đã có cơ chế chuyển phù hợp, controller/processor vẫn phải xem **mục đích, minimization, transparency, rights, Art 28 processing arrangements, security, DPIA nếu cần và accountability**. GDPR có thể áp dụng với dữ liệu được thu hoặc xử lý ngoài EU trong phạm vi Điều 3; không chỉ nhìn máy chủ địa lý.

Nguồn: [GDPR tại EUR-Lex, Chương V](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).

## 12. Transfer Impact Assessment (TIA) trong thực hành GDPR

Khi dựa vào một số cơ chế chuyển như SCC, tổ chức có thể cần đánh giá hoàn cảnh chuyển và **khả năng bảo vệ dữ liệu trong thực tế**, bao gồm pháp luật và thực tiễn của nơi nhận cùng biện pháp bổ sung nếu cần. Cách làm thường được gọi là **Transfer Impact Assessment (TIA)**.

### 12.1. Những đầu vào quan trọng

| Nhóm | Ví dụ cần khảo sát |
| --- | --- |
| Luồng dữ liệu | Từng nguồn–đích, mục đích, tần suất, onward transfer |
| Bên nhận | Pháp nhân, vai trò, nơi nhận/tiếp cận, subprocessor |
| Dữ liệu | Loại, độ nhạy cảm, khả năng liên kết, quy mô |
| Cơ chế chuyển | Adequacy, safeguards hoặc trường hợp riêng có áp dụng |
| Pháp luật và thực tiễn nước nhận | Các yêu cầu có thể ảnh hưởng tới khả năng bảo vệ/tiếp cận dữ liệu |
| Bảo đảm hợp đồng | Instruction, rights, audit, notifications, challenge requests |
| Biện pháp bổ sung | Mã hóa, quản lý khóa, minimization, pseudonymization, phân tách |
| Residual risk | Điều gì chưa kiểm chứng hoặc không thể khắc phục? |
| Quyết định | Tiếp tục, thay thiết kế, hạn chế hoặc không thực hiện |

### 12.2. Không có một câu hỏi “dữ liệu có mã hóa không?” là đủ

Nếu vendor cần xử lý dữ liệu ở dạng rõ và nắm khóa giải mã, việc lưu ciphertext tại rest không ngăn mọi trường hợp tiếp cận nội dung. TIA/đánh giá rủi ro phải xem **ai thực tế đọc được dữ liệu, dữ liệu có thể bị buộc cung cấp hay không và biện pháp có còn hiệu quả trong hoạt động cụ thể không**.

### 12.3. Vai trò của biện pháp bổ sung

Có thể gồm giữ khóa tại bên xuất trong thiết kế phù hợp, pseudonymization có tách bảng ánh xạ, hạn chế support access, minimization, logging/audit, contractual commitments và organizational safeguards. **Không biện pháp nào được mặc định bảo đảm hợp lệ trong mọi kịch bản**, đặc biệt khi importer cần plaintext để thực hiện dịch vụ.

### 12.4. Không nhầm TIA với mọi DPIA

**Data Protection Impact Assessment (DPIA)** đánh giá rủi ro của hoạt động xử lý theo điều kiện của GDPR, trong khi **TIA** tập trung hoàn cảnh transfer/cơ chế chuyển. Chúng có thể liên quan và chia sẻ bằng chứng nhưng **không thay thế nhau**.

Nguồn để đọc sâu: [EDPB Recommendations 01/2020 về supplemental measures](https://www.edpb.europa.eu/our-work-tools/our-documents/recommendations/recommendations-012020-measures-supplement-transfer_en).

## 13. Việt Nam: Luật Bảo vệ dữ liệu cá nhân và phạm vi chuyển

Tại thời điểm bài học này (30/11/2026), **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**. **Điều 20** mô tả các trường hợp chuyển dữ liệu cá nhân xuyên biên giới, gồm:

1. Dữ liệu cá nhân đang lưu trữ tại Việt Nam được đưa tới hệ thống lưu trữ ngoài lãnh thổ Việt Nam.
2. Cơ quan, tổ chức hoặc cá nhân tại Việt Nam chuyển dữ liệu cá nhân cho tổ chức hoặc cá nhân ở nước ngoài.
3. Cơ quan, tổ chức hoặc cá nhân tại Việt Nam hoặc nước ngoài sử dụng **nền tảng ngoài lãnh thổ Việt Nam** để xử lý dữ liệu cá nhân **được thu thập tại Việt Nam**.

Đây là các nhóm tình huống được nêu trong luật; việc áp dụng cho kiến trúc cụ thể phải đối chiếu **nguyên văn luật, nghị định hướng dẫn và tình tiết thực tế**. Chẳng hạn, một truy cập từ xa, việc tải dữ liệu qua web, vùng cloud và cách triển khai nền tảng cần được đánh giá theo phạm vi quy định thay vì suy luận một chiều từ EDPB.

Nguồn chính thức: [Công báo — Luật 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578/57730.htm).

### 13.1. Yêu cầu hồ sơ đánh giá tác động

Điều 20 quy định việc lập **hồ sơ đánh giá tác động chuyển dữ liệu cá nhân xuyên biên giới** và gửi theo thủ tục/thời hạn pháp luật, **trừ các trường hợp được quy định ở khoản 6**. Văn bản luật nêu mốc **60 ngày kể từ ngày đầu tiên chuyển** đối với việc gửi hồ sơ trong phạm vi nghĩa vụ tại khoản 2.

Không nên hiểu mốc này là “doanh nghiệp luôn được tự do chuyển trong 60 ngày mà không cần làm gì”. Phải xem đủ **điều kiện xử lý, yêu cầu bảo vệ, nghĩa vụ liên quan và quy định chi tiết**; quy trình nội bộ nên yêu cầu **review trước khi vận hành luồng** dù một thủ tục gửi hồ sơ có mốc tính từ lần chuyển đầu tiên.

### 13.2. Trường hợp không phải thực hiện quy định về đánh giá tác động chuyển

Khoản 6 Điều 20 liệt kê một số trường hợp, trong đó có:

- Việc chuyển dữ liệu cá nhân xuyên biên giới của cơ quan nhà nước có thẩm quyền.
- Cơ quan, tổ chức lưu trữ dữ liệu cá nhân của **người lao động thuộc cơ quan, tổ chức đó** trên dịch vụ điện toán đám mây.
- Chủ thể dữ liệu cá nhân **tự chuyển** dữ liệu cá nhân của chính mình xuyên biên giới.
- Các trường hợp khác theo quy định của Chính phủ.

**Điểm cực kỳ quan trọng:** Đây là ngoại lệ đối với **quy định về đánh giá tác động chuyển** theo phạm vi nêu trong luật, **không phải giấy phép miễn tất cả nguyên tắc bảo vệ, quyền chủ thể, điều kiện xử lý hoặc biện pháp bảo mật**. Một HR SaaS có nhiều hoạt động và dữ liệu của ứng viên, người thân, nhà thầu hoặc bên khác không được tự gom hết vào ngoại lệ “dữ liệu người lao động”.

### 13.3. Cập nhật hồ sơ và thay đổi hoạt động

Điều 22 quy định việc cập nhật hồ sơ đánh giá tác động xử lý và chuyển dữ liệu xuyên biên giới theo các trường hợp, thời điểm được quy định. Hệ thống vendor/transfer register cần theo dõi **mục đích mới, thay đổi tổ chức, nhà cung cấp, nơi xử lý, subprocessor hoặc ngành nghề liên quan**, và chuyển Legal/Privacy xác minh có phải cập nhật hồ sơ chính thức không.

### 13.4. Nghị định hướng dẫn

**Nghị định 356/2025/NĐ-CP** quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân, có hiệu lực **01/01/2026**. Khi xử lý thực tế phải kiểm tra quy định chi tiết về điều kiện, thành phần, trình tự và trường hợp liên quan, không chỉ dựa vào một đoạn tóm tắt Điều 20. Nguồn: [Cổng văn bản Chính phủ — Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).

### 13.5. Các yêu cầu có thể cùng tồn tại

Tùy ngành và hoạt động, nghĩa vụ từ pháp luật bảo vệ dữ liệu cá nhân có thể cùng tồn tại với quy định về dữ liệu, an ninh mạng, lưu trữ, tài chính, viễn thông, y tế hoặc hợp đồng. Không đồng nhất **đánh giá tác động chuyển** với **yêu cầu nội địa hóa dữ liệu** — chúng là những câu hỏi pháp lý riêng cần kiểm tra khi áp dụng.

## 14. Bảng so sánh nhằm tránh áp dụng nhầm

| Câu hỏi | GDPR Chương V | Việt Nam theo Luật 91/2025/QH15 |
| --- | --- | --- |
| Cách nhận diện luồng | EDPB hướng dẫn ba tiêu chí tích lũy với exporter/importer khác và importer ở nước thứ ba/tổ chức quốc tế | Điều 20 mô tả các tình huống lưu, chuyển cho bên ở nước ngoài và dùng nền tảng ngoài lãnh thổ xử lý dữ liệu thu thập tại Việt Nam |
| Cơ chế pháp lý | Xem adequacy, appropriate safeguards, BCR và derogations cụ thể | Xem nghĩa vụ/ngoại lệ hồ sơ đánh giá tác động chuyển, điều kiện và thủ tục theo luật/nghị định |
| Hợp đồng | SCC và các công cụ khác tùy cơ chế | Hợp đồng/quản trị bên xử lý cần phù hợp; không tự coi SCC thay hồ sơ theo luật Việt Nam |
| Impact assessment | TIA theo công cụ/hoàn cảnh và DPIA khi Điều 35 áp dụng | Hồ sơ đánh giá tác động chuyển theo Điều 20, cập nhật theo Điều 22 và quy định hướng dẫn |
| Truy cập từ nước khác | Cần xét có importer khác hay không, nhưng vẫn phải quản lý rủi ro | Cần đánh giá theo các trường hợp luật Việt Nam và hoạt động thực tế |
| Onward transfer | Chương V bao phủ chuyển tiếp trong phạm vi áp dụng | Cần rà soát bên nhận tiếp và nghĩa vụ theo luật/hợp đồng |
| Ngoại lệ | Điều 49 có điều kiện riêng, không phải lối đi mặc định | Khoản 6 Điều 20 có một số trường hợp không phải đánh giá tác động chuyển |
| Bảo mật | Yêu cầu phù hợp, không thay điều kiện xử lý/chuyển | Yêu cầu bảo vệ phù hợp, không thay điều kiện và hồ sơ |

**Không dùng bảng so sánh để tự ra kết luận pháp lý.** Đây là khung xác định **đúng câu hỏi** trước khi đọc quy định cụ thể, không phải bảng chuyển đổi tự động giữa hai hệ thống.

## 15. Lỗi phổ biến khi hiểu thuật ngữ “chuyển dữ liệu”

| Nhận định | Vì sao không đủ chính xác? |
| --- | --- |
| “Dữ liệu vẫn thuộc công ty Việt Nam nên không phải chuyển” | Pháp nhân sở hữu không quyết định nơi lưu, nơi xử lý hay bên nhận |
| “Cloud region tại Việt Nam nên không có xử lý ngoài nước” | Còn support, logs, backup, subprocessor, DR, AI API |
| “Chỉ có remote view, không download nên không có gì cần xem” | Tiếp cận dữ liệu từ xa có rủi ro và có thể liên quan định nghĩa từng luật |
| “GDPR luôn coi nhân viên cùng công ty ở nước ngoài là importer” | EDPB có tiêu chí bên nhận là controller/processor khác; không áp dụng máy móc |
| “Dùng SaaS quốc tế chắc chắn luôn vi phạm” | Phải xem hoạt động, điều kiện, luật và cơ chế chuyển; không kết luận bằng tên vendor |
| “Mã hóa hoặc hash xong thì không còn dữ liệu cá nhân” | Có thể vẫn giải mã, liên kết hoặc tái nhận diện |
| “Đã ký SCC nên đáp ứng mọi luật” | SCC không phải cơ chế chung của mọi quốc gia |
| “Có DPA nên không cần làm hồ sơ tác động” | Hợp đồng và thủ tục đánh giá là những công việc khác nhau |
| “Dùng consent là không cần cơ chế chuyển” | Điều kiện xử lý và điều kiện chuyển là hai lớp khác nhau |
| “Ngoại lệ hồ sơ nghĩa là miễn mọi bảo vệ” | Ngoại lệ có phạm vi hẹp, không hủy các nghĩa vụ khác |
| “Dữ liệu đi về nơi khác chỉ khi copy database” | API, SDK, remote support và logs cũng có thể tạo luồng |
| “Vendor lớn có chứng nhận nên chuyển luôn hợp lệ” | Chứng nhận không quyết định vai trò, phạm vi, cơ chế chuyển hay onward transfer |

## 16. Khi một hoạt động có nhiều chế độ pháp lý áp dụng

Một doanh nghiệp Việt Nam cung cấp dịch vụ cho khách hàng EU, xử lý dữ liệu từ Việt Nam qua cloud ở nước ngoài và có vendor khác ở EU. Có thể cần xem:

1. **Hoạt động nào thuộc GDPR** theo phạm vi Điều 3?
2. Nếu thuộc GDPR, **có transfer theo tiêu chí Chương V** không và công cụ nào phù hợp?
3. Dữ liệu nào **được thu thập tại Việt Nam** hoặc lưu/chuyển từ Việt Nam theo Luật 91/2025/QH15?
4. Nghĩa vụ và trường hợp ngoại lệ đối với hồ sơ đánh giá tác động chuyển tại Việt Nam là gì?
5. Có luật ngành hoặc nghĩa vụ hợp đồng nào bổ sung?
6. Có thay đổi nào về bên nhận, khu vực, log, backup và subprocessor không?

**Cần tạo ma trận theo hoạt động và luật**, không một dòng “GDPR compliant = global compliant”.

### Ví dụ ma trận phân tích — chưa phải kết luận

| Transfer ID | Nguồn | Đích | Activity | GDPR review | Việt Nam review |
| --- | --- | --- | --- | --- | --- |
| T-01 | VN app | Cloud region nước ngoài | Lưu tiến độ học viên VN | Xem phạm vi Điều 3 và Chương V | Xem Điều 20 và nghị định |
| T-02 | VN support | Vendor nước ngoài | Hỗ trợ ticket | Xem exporter/importer nếu GDPR áp dụng | Xem chuyển cho tổ chức/cá nhân ở nước ngoài |
| T-03 | EU service | Processor ở nước thứ ba | Chia sẻ analytics | Xem Chương V và công cụ chuyển | Chỉ áp dụng nếu sự kiện đủ phạm vi luật VN |
| T-04 | Cloud VN | Cùng người quản trị đi công tác ngoài nước | Remote admin | Xem tiêu chí importer khác và rủi ro | Xem tình huống thực theo luật VN |

Mỗi ô **review** phải có owner, nguồn pháp lý, quyết định và bằng chứng, không kết luận dựa trên trực giác.

## 17. Data flow mapping: tìm đúng đường chuyển xuyên biên giới

### 17.1. Không bắt đầu bằng hợp đồng

Trước khi hỏi vendor có hợp đồng mẫu nào, hãy **vẽ luồng dữ liệu thực**. Hợp đồng có thể mô tả “lưu tại Singapore”, trong khi log hỗ trợ hoặc failover diễn ra tại khu vực khác. Một bản kiểm kê đúng giúp xác định những bên cần review và khả năng kiểm chứng.

### 17.2. Các bước vẽ dữ liệu

1. Liệt kê hệ thống thu thập dữ liệu và nhóm chủ thể.
2. Liệt kê service/workload tạo, đọc, cập nhật hoặc xóa dữ liệu.
3. Đánh dấu mọi API, webhook, SDK, file export, ETL, message queue, BI và AI.
4. Xác định bên nhận là **pháp nhân nào**, không chỉ tên sản phẩm.
5. Tìm primary storage, replica, backup, cache, logs, support console, DR region.
6. Với mỗi nơi, xác định **lưu ở đâu, có thể truy cập từ đâu, ai được xem và dữ liệu tồn tại bao lâu**.
7. Theo vết subprocessor và onward transfer.
8. Gắn mục đích, điều kiện, loại dữ liệu, retention, quyền, owner và đánh giá pháp lý.
9. Đánh dấu thông tin còn UNKNOWN và người cần xác minh.
10. Kiểm tra lại bằng cấu hình và hành vi thực, không chỉ sơ đồ bán hàng của vendor.

### 17.3. Ma trận nguồn–đích

| Từ | Đến | Cơ chế | Dữ liệu | Khác quốc gia? | Bên nhận | Mục đích |
| --- | --- | --- | --- | --- | --- | --- |
| App VN | DB cloud region A | API/database replication | Tiến độ, account | Cần xác minh cấu hình | Cloud provider | Vận hành |
| DB cloud A | Backup region B | Backup job | Snapshot | Có thể | Cloud provider | Phục hồi |
| App VN | SaaS email C | HTTPS API | Contact và template | Có thể | Email processor | Thông báo |
| SaaS C | Subprocessor D | Internal vendor processing | Delivery logs | Có thể | Subprocessor | Cung cấp dịch vụ |
| Monitoring | Telemetry E | SDK/event exporter | IP, traces, IDs | Có thể | Observability vendor | Phát hiện lỗi |
| Data warehouse | AI API F | Prompt/inference | Text và ID | Có thể | AI vendor | Phân tích |

Các cột “có thể” hoặc UNKNOWN phải là **yêu cầu kiểm tra có owner**, không phải dấu “không có rủi ro”.

### 17.4. Trường hợp do nhân viên gây ra

Remote desktop, tải CSV, đính kèm log vào ticket vendor, chia sẻ screenshot, copy file vào drive của nhóm quốc tế cũng có thể làm dữ liệu rời khỏi phạm vi ban đầu. Inventory cần bao phủ cả các đường thủ công và quyền privileged access, không chỉ hệ thống tự động.

## 18. Transfer inventory: hồ sơ quyết định theo từng hoạt động

Một tổ chức không nên ghi một dòng “Cloud A: approved globally”. Cùng vendor có thể nhận các loại dữ liệu/mục đích khác nhau, xử lý tại các vùng khác nhau hoặc có subprocessor mới.

### Trường tối thiểu

| Nhóm | Trường và mục đích |
| --- | --- |
| Định danh | transfer_id, activity_id, owner, system |
| Hoạt động | Purpose ID, xử lý gì, cần vì sao |
| Pháp nhân | Exporter/importer và vai trò theo luật áp dụng |
| Dữ liệu | Nhóm chủ thể, data categories, nhạy cảm, quy mô |
| Đường đi | Source/destination, mechanism, region, remote access |
| Bên nhận tiếp | Subprocessor, onward transfer, support location |
| Luật áp dụng | GDPR, VN, pháp luật ngành hoặc chế độ khác được review |
| Cơ chế/điều kiện | Decision refs, hợp đồng, thủ tục/hồ sơ nếu cần |
| Rủi ro | Impact, threat scenarios, kiểm soát và residual risk |
| Quyền và vòng đời | DSAR, consent/objection khi áp dụng, retention/xóa |
| Bằng chứng | Data-flow diagram, test, settings, DPA, log metadata |
| Trạng thái | PENDING/APPROVED_FOR_SCOPE/BLOCKED/REVIEW_REQUIRED |
| Thay đổi | last_review, next_review, trigger và người theo dõi |

### Một transfer có thể gồm nhiều hop

Một activity gửi dữ liệu tới SaaS có thể có ba hop: controller → SaaS, SaaS → cloud storage, SaaS → support/telemetry. Đánh giá phải xác định **chỗ nào thực sự có disclosure, ai có quyền và trường hợp pháp lý nào áp dụng**, không mặc định hop nào cũng được xử lý giống nhau.

### Tránh lưu PII thô trong inventory

Không nhập email, số điện thoại, giấy tờ hoặc dữ liệu thật vào bảng inventory. Dùng **dataset reference, category, purpose và case ID**; tài liệu có thông tin nhạy cảm cần được phân quyền và có retention riêng.

## 19. Đánh giá rủi ro cho người bị ảnh hưởng

Một đánh giá chuyển dữ liệu tốt nhìn vào **ảnh hưởng tới con người**, không chỉ số máy chủ và mã hóa.

| Rủi ro | Ví dụ | Cách giảm hoặc xử lý |
| --- | --- | --- |
| Truy cập ngoài phạm vi | Nhân viên vendor được quyền xem mọi tenant | JIT, tenant-scoped access, audit |
| Chia sẻ tiếp không minh bạch | Vendor dùng subprocessor mới | Contract, change notification và review |
| Mục đích thứ cấp | AI dùng prompt cho training | Giới hạn tính năng/contract hoặc không gửi |
| Không thực hiện quyền | Người dùng muốn xóa nhưng vendor không hỗ trợ | Đánh giá năng lực, quy trình, hợp đồng |
| Tái nhận diện | Pseudonymized dataset kết hợp nguồn phụ | Kiểm tra linkability, minimization, tách mapping |
| Retention quá mức | Backup/log giữ không rõ hạn | Policy theo nơi, evidence và deletion plan |
| Can thiệp/thay đổi dữ liệu | Hệ thống remote sửa thông tin không đúng | IAM, integrity, approval, rollback |
| Truy cập theo yêu cầu nước nhận | Yêu cầu pháp lý có thể ảnh hưởng bảo vệ | Đánh giá trong TIA/luật áp dụng và safeguards |
| Incident khó phát hiện | Telemetry hoặc vendor không cung cấp log | Monitoring, notification, audit rights |
| Phụ thuộc nhà cung cấp | Không thể xuất/xóa khi kết thúc | Exit plan, test migration, data portability |
| Dữ liệu trẻ em/nhạy cảm | Hồ sơ học sinh hoặc sức khỏe | Đánh giá chuyên biệt, giảm dữ liệu, kiểm soát chặt |
| Hệ thống AI | Input/embedding/outputs chứa thông tin cá nhân | Policy training, logging và lifecycle |

### Đánh giá cả khả năng xảy ra và mức tác động

Một bản ghi nhạy cảm bị lộ có thể tạo hậu quả nghiêm trọng ngay cả khi volume thấp. Ngược lại, dữ liệu phân tích nhiều triệu event có thể cho phép profiling dù không chứa tên. Tầng rủi ro cần xét **nhóm chủ thể, độ nhạy, mức liên kết, quyền truy cập, vị trí, quy mô, thời gian và khả năng thu hồi**.

### Dữ liệu chưa đủ rõ không được đánh dấu rủi ro thấp

Khi không biết nhà cung cấp dùng subprocessor nào hoặc nơi remote support ở đâu, trạng thái phù hợp là **UNKNOWN/PENDING_REVIEW**, không tự cho điểm “low” vì chưa có bằng chứng vi phạm.

## 20. Privacy by Design: giảm hoặc tránh chuyển dữ liệu khi có thể

Trước khi chọn cơ chế chuyển, hãy hỏi **có cần chuyển tập dữ liệu này không?** Một số giải pháp giảm dữ liệu mà vẫn đáp ứng mục đích:

### 20.1. Xử lý gần nguồn dữ liệu

Thực hiện tính toán tại hệ thống/region được phê duyệt, chỉ chia sẻ kết quả cần thiết. Ví dụ bộ đếm hoàn thành theo khóa có thể được tổng hợp tại source thay vì gửi mọi sự kiện học viên cho nền tảng bên ngoài.

### 20.2. Chia sẻ kết quả aggregate

Thay lịch sử cấp người bằng số liệu nhóm có kiểm tra nhóm nhỏ và khả năng suy luận. Không tự coi aggregation là ẩn danh nếu một nhóm chỉ có một cá nhân hoặc có thông tin phụ trợ nhận diện.

### 20.3. Synthetic data cho thử nghiệm

Dùng dữ liệu giả lập, kịch bản synthetic và tài khoản test khi tích hợp SaaS, QA, mô hình thử. Không đưa bản dump production ra nước ngoài chỉ vì test hoặc demo.

### 20.4. Field-level minimization

Chỉ gửi những trường bắt buộc cho operation. Một notification provider không mặc nhiên cần lịch sử mua/học đầy đủ; một API phân tích không cần ảnh giấy tờ định danh nếu mục tiêu chỉ là thống kê.

### 20.5. Pseudonymization có kiểm soát

Có thể thay ID trực tiếp bằng token, giữ bảng ánh xạ ở phạm vi hẹp. Nhưng dữ liệu bút danh vẫn có thể là dữ liệu cá nhân. Đánh giá liên kết, khóa, cách dùng và khả năng vendor kết hợp với nguồn khác.

### 20.6. Hạn chế plaintext và quyền

Mã hóa, key separation, access control, remote support JIT, tenant isolation và hạn chế export giảm rủi ro. Cần kiểm tra **vendor thực tế có cần đọc plaintext không** và biện pháp có còn ý nghĩa khi dữ liệu được xử lý.

### 20.7. Giữ và xóa đúng thời hạn

Giới hạn thời gian tồn tại tại source, transit queue, destination, analytics, logs và backup; tránh copy theo chu kỳ nếu không có nhu cầu. Offboarding cần xử lý cả dữ liệu tại subprocessor.

### 20.8. Thay đổi nhà cung cấp hoặc mô hình xử lý

Nếu không thể chứng minh mức bảo vệ/điều kiện cần thiết cho một luồng có rủi ro cao, hãy xem **chọn region khác, processor khác, xử lý tại nguồn hoặc ngừng tính năng**. Privacy by Design có thể đòi hỏi thay thiết kế, không chỉ bổ sung một điều khoản.

## 21. Cloud region, data residency và control plane

### 21.1. “Region” trong console nghĩa là gì?

Một nhà cung cấp có thể cho chọn vùng primary database hoặc object storage, nhưng **identity service, billing, telemetry, crash reporting, CDN, key management, snapshot, remote support và disaster recovery** có cấu hình/địa điểm khác.

### 21.2. Mẫu review cloud

| Thành phần | Câu hỏi |
| --- | --- |
| Primary storage | Vị trí thực của dữ liệu chính? |
| Replica | Có cross-region replication mặc định không? |
| Backup/DR | Snapshot và restore location? |
| Compute | Workload xử lý và memory dump ở đâu? |
| Control plane | Metadata và account info được xử lý ở đâu? |
| Identity/support | Ai có thể truy cập từ xa, theo role nào? |
| Monitoring | Log/trace/metrics được thu ở vùng nào? |
| Network/CDN | IP/request data/cookie có được xử lý bởi bên khác không? |
| AI/add-on | Prompt/feature/embedding được gửi đến service khác không? |
| Subprocessor | Cloud provider dùng đối tác nào, thay đổi ra sao? |

### 21.3. Không có một công tắc giải quyết tất cả

Tắt replication giúp giới hạn một luồng nhưng không nhất thiết dừng support hoặc telemetry. Tắt logging có thể giảm PII thừa nhưng làm giảm khả năng điều tra; thiết kế tốt là **logging tối thiểu, phân quyền và theo đúng khu vực/retention được duyệt**, không tự tắt mọi bằng chứng.

### 21.4. Remote admin từ nước khác

Xem service console, account role, quyền decrypt, quản trị key, screen sharing, session recording và khả năng export. Tách các hoạt động **truy cập xem**, **thao tác**, **sao chép** và **chia sẻ tiếp** để đánh giá rủi ro và pháp lý phù hợp.

## 22. SaaS, vendor và bên xử lý phụ

### 22.1. Một hợp đồng phải phản ánh hoạt động thực

Một DPA/thỏa thuận xử lý dữ liệu hoặc cơ chế pháp lý tương ứng cần phản ánh **mục đích, loại dữ liệu, vai trò, chỉ dẫn, bảo mật, rights, incident, retention, kiểm tra và kết thúc** theo luật áp dụng. Không mặc định DPA của GDPR thay mọi nghĩa vụ của Việt Nam.

### 22.2. Due diligence cho transfer

| Chủ đề | Câu hỏi ưu tiên |
| --- | --- |
| Pháp nhân | Bên nhận chính và các pháp nhân thực tế được chia sẻ? |
| Dịch vụ | Những tính năng nào có thể dùng dữ liệu cho mục đích riêng? |
| Nơi xử lý | Data residency, log, backup, support và vùng DR? |
| Subprocessor | Ai nhận tiếp, ở đâu, làm gì, thông báo thay đổi thế nào? |
| Pháp luật | Điều kiện/cơ chế chuyển, quy định ngành và trách nhiệm? |
| Bảo mật | IAM, encryption, key custody, monitoring, audit evidence? |
| Quyền chủ thể | Truy cập, sửa, hạn chế, xóa/trả theo phạm vi ra sao? |
| Retention | Các bản sao, training dataset, logs, backups giữ thế nào? |
| Incident | Đầu mối, dữ liệu timeline, kênh phản hồi và hợp tác? |
| Exit | Chuyển/trả dữ liệu, xác minh xóa và thu hồi quyền ra sao? |

### 22.3. Nhà cung cấp thay subprocessor

Một subprocessor mới ở nước thứ ba có thể tạo **onward transfer** hoặc thay đổi rủi ro/điều kiện. Quy trình cần nhận thông báo, so scope, đánh giá role/pháp lý, nơi xử lý, kiểm soát, quyền, cập nhật hợp đồng và data map, sau đó quyết định theo thẩm quyền.

### 22.4. Hợp đồng không tự thực thi

Một điều khoản “data is processed only in approved regions” phải có **configuration, egress monitoring, support-access logs, vendor attestations hoặc audit evidence** tương ứng. Không chỉ lưu PDF hợp đồng và đánh dấu PASS.

### 22.5. Vendor sử dụng AI training

Nếu SaaS đổi điều khoản cho phép dùng input để huấn luyện model hoặc “product improvement”, đây có thể là hoạt động/purpose riêng cần review. Không tự gọi log hoặc model training là “xử lý kỹ thuật phụ trợ” để bỏ qua mục đích và bên nhận.

## 23. Quyền chủ thể, consent và xử lý sau chuyển

### 23.1. Điều kiện chuyển không thay lựa chọn của chủ thể

Một cơ chế chuyển hợp lệ không tự cho phép sử dụng dữ liệu cho mọi mục đích. Nếu activity dựa trên consent, cần kiểm tra consent đúng mục đích/scope; với các hoạt động trên căn cứ khác, xác định điều kiện tương ứng. Không áp consent marketing vào mọi chức năng nền tảng.

### 23.2. Quyền truy cập, sửa, hạn chế và xóa

Khi người dùng thực hiện quyền hợp lệ, hệ thống phải biết dữ liệu thuộc các bên nhận nào và cách xử lý theo đúng vai trò, ngoại lệ và luật áp dụng. Không thể chỉ sửa database nội địa trong khi vendor ở nước ngoài còn bản sao/feature.

### 23.3. Phân biệt trạng thái nhận và thực hiện

| Trạng thái | Ý nghĩa | Không thể suy ra |
| --- | --- | --- |
| SENT | Tổ chức đã gửi instruction | Bên nhận đã xử lý |
| ACKNOWLEDGED | Vendor đã nhận instruction | Đã xóa/sửa dữ liệu |
| EXECUTED | Vendor báo đã chạy tác vụ | Mọi bản sao đã xác minh |
| PARTIAL | Có nơi chưa hoàn tất hoặc có ngoại lệ | Quyền được xử lý trọn vẹn |
| VERIFIED | Đã đối chiếu theo tiêu chí/scope | Không tồn tại bất kỳ bản sao chưa biết trên toàn thế giới |

### 23.4. Data deletion sau transfer

Xóa tại source không tự xóa tại importer, subprocessor, search index, cache, feature store, log, backup hoặc bản xuất thủ công. Cần quy trình phối hợp và **bằng chứng trong phạm vi khả thi**; retention hợp lệ của từng loại bản ghi phải được Privacy/Legal xác minh.

### 23.5. Chủ thể không có tài khoản vẫn có quyền cần xem

Ví dụ dữ liệu người nhận hàng, người được nhắc trong ticket hay người giám hộ có thể được chuyển dù họ không đăng nhập hệ thống. Data inventory và quy trình quyền cần bao gồm họ, không chỉ danh sách user ID.

## 24. Retention, restore và offboarding dữ liệu xuyên biên giới

### 24.1. Các nơi dễ bị bỏ sót

- Snapshot cloud và disaster recovery ở khu vực khác.
- Cache, search index, CDN logs và web analytics.
- Hệ thống hỗ trợ kỹ thuật và file export theo ticket.
- Queue và dead-letter queue chứa payload.
- AI prompt/output/embedding/model checkpoint có thể liên kết cá nhân.
- Subprocessor và dịch vụ giám sát lỗi.
- Notebook, dashboard, BI extracts của nhóm ở nhiều quốc gia.

### 24.2. Retention phụ thuộc mục đích và nghĩa vụ

Đừng gán một hạn lưu chung cho mọi bản sao để đơn giản hóa bảng tính. Mỗi data category/storage cần **mục đích, thời hạn hoặc điều kiện xác định, người chịu trách nhiệm, quyền truy cập, cách xóa và ngoại lệ hợp lệ**.

### 24.3. Tránh dữ liệu đã xóa bị tái sinh

Restore backup cũ có thể đưa dữ liệu đã xóa/hạn chế hợp lệ trở lại. Cần restore guard, trạng thái/quy tắc phiên bản mới, giới hạn job replay và test trước khi phục hồi vào luồng vận hành.

### 24.4. Khi chấm dứt hợp đồng

1. Dừng luồng export mới, API/webhook và đồng bộ.
2. Xác minh dữ liệu nào còn cần trả/migrate hợp lệ.
3. Yêu cầu xử lý các bản sao theo hợp đồng và pháp luật.
4. Thu hồi workload identity, token, key và quyền hỗ trợ.
5. Kiểm tra subprocessor, logs, backup và các yêu cầu quyền chưa hoàn tất.
6. Ghi bằng chứng và residual risk, không đóng khi mới có một email ACK.

### 24.5. Migration có thể làm nhân đôi dữ liệu

Khi chuyển cloud region hoặc vendor, dữ liệu có thể cùng tồn tại tại nguồn, đích và staging. Giai đoạn coexistence, rollback, TTL và xóa bản sao cũ cần được thiết kế trước; không dùng lý do migration để sao chép toàn bộ hồ sơ sang bất cứ nơi nào.

## 25. Sự cố khi chuyển dữ liệu xuyên biên giới

Một sự cố có thể là truy cập trái phép vào cloud, gửi dữ liệu sai vùng, lộ key/credential, vendor chia sẻ cho subprocessor chưa được duyệt, dữ liệu nhạy cảm vào AI logs hoặc backup không được xóa. **Không cần có hacker mới có thể phát sinh sự cố quyền riêng tư**.

### Quy trình phản ứng

1. **Triage:** Phát hiện, thời điểm, loại hoạt động, hệ thống và nguồn tin.
2. **Containment:** Giới hạn export/API/webhook, quyền hỗ trợ, credential hoặc subprocessor theo kế hoạch có thẩm quyền.
3. **Bảo vệ bằng chứng tối thiểu:** Transfer ID, event, cấu hình region, actor, access logs, policy version.
4. **Đánh giá dữ liệu:** Nhóm chủ thể, loại dữ liệu, khả năng bị truy cập/tiết lộ, số lượng ước tính có căn cứ.
5. **Theo vết downstream:** Vendor, các khu vực, backup, logs, AI/model, subprocessor và file export.
6. **Chuyển Privacy/Legal:** Xem nghĩa vụ xử lý sự cố, quyền cá nhân và báo cáo/thông báo theo các chế độ áp dụng.
7. **Liên hệ bên nhận qua kênh hợp lệ:** Yêu cầu containment, xác minh, xóa/trả, hợp tác và cập nhật bằng chứng.
8. **Khắc phục gốc:** Cập nhật IAM/egress, data map, hợp đồng, policy, transfer decision và test.
9. **Đối chiếu kết quả:** Phân biệt những gì đã chặn, đã thực hiện, đã xác minh và chưa thể biết.
10. **Ngăn tái diễn:** Review drift theo sự kiện, audit và người chịu trách nhiệm.

### Không kết luận thiếu căn cứ

| Câu khẳng định | Cần xác minh |
| --- | --- |
| “Vendor không nhận dữ liệu” | Có request thành công, timeout sau khi gửi, queue và server-side logs không? |
| “Không ai tải xuống” | Audit có bao phủ đường xem, export, backup và support không? |
| “Đã xóa dữ liệu ở nước ngoài” | Kết quả theo dataset, subprocessor, bản sao, ngoại lệ và backup ra sao? |
| “Mã hóa nên không ảnh hưởng” | Ai giữ khóa, plaintext được giải mã ở đâu, credential có lộ không? |
| “Đã chặn mọi luồng” | API, SDK, job, DR, logs và vendor subprocessor đã dừng chưa? |

### Nghĩa vụ báo cáo là quyết định pháp lý

Không tự áp thời hạn của GDPR cho mọi sự cố tại Việt Nam, cũng không lấy một ngưỡng nội bộ để miễn nghĩa vụ luật. Ghi thời điểm phát hiện và chuyển những sự kiện có thể phải báo cáo cho người có thẩm quyền **ngay trong quy trình**, nhất là khi nhiều chế độ cùng áp dụng.

## 26. Workflow ra quyết định trước khi mở hoặc thay đổi transfer

~~~mermaid
flowchart TD
    A["Nhu cầu sản phẩm / dịch vụ"] --> B["Xác định dữ liệu, chủ thể,<br/>mục đích và pháp nhân"]
    B --> C["Vẽ nguồn, đích, truy cập,<br/>bản sao và subprocessor"]
    C --> D["Privacy/Legal:<br/>phạm vi luật và tiêu chí transfer"]
    D --> E{"Đủ điều kiện xử lý<br/>và chuyển theo luật?"}
    E -->|"Chưa rõ / chưa đạt"| X["Chặn luồng dữ liệu thật;<br/>giảm dữ liệu hoặc bổ sung điều kiện"]
    X --> D
    E -->|"Đạt về mặt review"| F["Security/Data: thiết kế<br/>kiểm soát kỹ thuật"]
    F --> G["Hồ sơ, hợp đồng,<br/>thủ tục và phê duyệt"]
    G --> H{"Gate triển khai<br/>đã đạt?"}
    H -->|"Không"| X
    H -->|"Có"| I["Triển khai có giám sát<br/>đúng scope"]
    I --> J["DSAR / retention / audit<br/>incident / review thay đổi"]
    J --> K{"Mục đích, field, vùng,<br/>vendor hoặc luật đổi?"}
    K -->|"Có"| C
    K -->|"Không"| J
~~~

### Phân biệt bốn loại quyết định

| Kết quả | Nghĩa |
| --- | --- |
| **APPROVED_FOR_SCOPE** | Đã review và đáp ứng điều kiện trong phạm vi được ghi nhận; không phải phê duyệt vĩnh viễn cho mọi dữ liệu |
| **CONDITIONAL / PENDING** | Còn điều kiện, hồ sơ, bằng chứng hoặc kiểm soát cần giải quyết; không thực hiện phần luồng chưa được phép |
| **REJECTED / BLOCKED** | Không có điều kiện/cơ chế phù hợp hoặc rủi ro không thể chấp nhận; cần thay thiết kế |
| **REASSESSMENT_REQUIRED** | Hoạt động thay đổi đáng kể; dùng lại quyết định cũ có thể không hợp lệ |

### Không tự cho phép trong lúc chờ hồ sơ

Các chế độ pháp luật có thể xác định thời điểm và thủ tục nộp hồ sơ khác nhau. **Vận hành chính sách nội bộ** nên yêu cầu review các điều kiện trước khi bắt đầu export dữ liệu thật; không giải thích một thời hạn nộp hồ sơ là cơ chế miễn mọi yêu cầu trong thời gian đó.

## 27. Case study A — Nền tảng EdTech Việt Nam dùng cloud quốc tế

### Bối cảnh

Một công ty cung cấp khóa học trực tuyến cho học viên tại Việt Nam. Database chứa email, lớp học, tiến độ, lịch sử hỗ trợ. Hạ tầng chính chạy ở một vùng cloud nước ngoài, log phục vụ phát hiện lỗi được gửi tới vùng thứ hai và đội vendor có hỗ trợ từ xa.

### 27.1. Các luồng cần phân biệt

| Luồng | Dữ liệu | Đánh giá cần làm |
| --- | --- | --- |
| App → primary DB ngoại quốc | Tài khoản, tiến độ | Kiểm tra điều kiện và trường hợp theo Điều 20 VN nếu áp dụng |
| DB → backup region khác | Snapshot | Thêm destination và transfer downstream vào inventory |
| App → observability vendor | Logs/IP/request ID | Kiểm tra log có PII, retention, nơi xử lý |
| Vendor remote support → console | Dữ liệu có thể được xem | Vai trò nhân sự/pháp nhân, quyền, địa điểm, bằng chứng |
| Analytics API → bên khác | Event/đặc trưng | Purpose, fields, recipient, pháp lý riêng |

### 27.2. Phương án giảm dữ liệu

- Giới hạn field và xử lý vùng được đánh giá, không tự đồng bộ cả profile vào telemetry.
- Redact request body và các token khỏi log.
- Tách credential, JIT remote support, audit session phù hợp.
- Chỉ dùng analytics aggregate/synthetic khi đáp ứng nhu cầu.
- Đánh giá subprocessor, backup region, restore và thời hạn lưu.

### 27.3. Bộ hồ sơ đầu ra

Data flow + vendor register + transfer assessment theo luật áp dụng + risk review + hợp đồng/biện pháp + các bằng chứng cấu hình region/backup/support. Privacy/Legal đánh giá thủ tục/hồ sơ theo Việt Nam và những luật khác nếu liên quan; Security xác minh kiểm soát kỹ thuật.

### 27.4. Test chấp nhận

Không có event thừa PII đi vào log khu vực khác; quyền hỗ trợ chỉ truy cập đúng tenant/case; backup nằm trong vùng được duyệt; khi đổi region/subprocessor, hoạt động được review; quyền chủ thể có đường xử lý tại vendor.

**Bài học:** Một ứng dụng có giao diện Việt Nam và database “ở một region” vẫn cần hiểu **toàn bộ data lifecycle**, không chỉ đường lưu chính.

## 28. Case study B — Nhân viên hỗ trợ từ xa và pháp nhân nhận dữ liệu

### Bối cảnh

Một tổ chức có hệ thống dữ liệu khách tại EU. Một nhân viên cùng pháp nhân đi công tác sang nước thứ ba và mở hệ thống từ xa. Trong tình huống khác, một nhà thầu hỗ trợ thuộc công ty ngoài EU truy cập để giải quyết ticket.

### Hai hoạt động có thể khác nhau

| Yếu tố | Nhân viên cùng pháp nhân | Nhà thầu thuộc pháp nhân khác |
| --- | --- | --- |
| Người truy cập | Nhân viên của exporter | Người của đơn vị khác |
| Vai trò và quan hệ | Không mặc nhiên có importer khác | Có thể có importer riêng |
| GDPR Chương V | Cần đánh giá theo ba tiêu chí EDPB, có thể không đủ tiêu chí transfer | Có thể đáp ứng tiêu chí nếu những điều kiện khác cùng đúng |
| Rủi ro thực tế | Thiết bị, network, quyền, shoulder surfing, tải dữ liệu | Hợp đồng, chỉ dẫn, quyền, audit và onward transfer |
| Luật khác | Vẫn cần xem | Vẫn cần xem |

### Những gì không được suy ra

Không nói “nhân viên ở nước ngoài luôn là GDPR transfer”, nhưng cũng **không** nói “không phải GDPR Chapter V nên không có trách nhiệm bảo vệ”. Tổ chức vẫn cần xem luật và rủi ro liên quan đến truy cập từ xa, thiết bị, việc tải file, log và khả năng tiếp cận của các bên khác.

### Hành động kiểm soát

1. Chặn copy/download ngoài mục đích, tách quyền xem và export.
2. Thiết lập identity/MFA, device posture và access JIT khi phù hợp.
3. Ghi audit metadata tối thiểu, có review hành vi.
4. Với nhà thầu, xác minh pháp nhân, vai trò, hợp đồng, nơi xử lý và quyền của subject.
5. Xác minh phạm vi từng luật trước khi kết luận có transfer theo cơ chế tương ứng.

### Bài học

**Ranh giới pháp nhân và hoạt động** có thể quan trọng không kém vị trí địa lý. Kiểm soát an ninh vẫn cần ngay cả khi một cơ chế chuyển cụ thể không bị kích hoạt.

## 29. Case study C — Hồ sơ người lao động trên HR cloud

### Bối cảnh

Doanh nghiệp Việt Nam lưu dữ liệu nhân sự của người lao động đang làm việc trên một SaaS HR đặt ở nước ngoài. Cùng nền tảng có thể chứa hồ sơ ứng viên chưa tuyển, người phụ thuộc và thông tin nhà thầu. SaaS có tính năng AI phân tích năng suất và nhiều subprocessor.

### 29.1. Điểm pháp lý cần phân định

Khoản 6 Điều 20 Luật 91/2025/QH15 nêu trường hợp liên quan **cơ quan, tổ chức lưu trữ dữ liệu cá nhân của người lao động thuộc cơ quan, tổ chức đó trên dịch vụ điện toán đám mây** trong nhóm trường hợp không phải thực hiện quy định về **đánh giá tác động chuyển dữ liệu cá nhân xuyên biên giới**.

Không tự mở rộng từ ví dụ này sang:

- Mọi dữ liệu ứng viên, nhà thầu, người phụ thuộc hoặc bên thứ ba.
- Mọi hoạt động phân tích, AI training, quảng cáo và chuyển tiếp.
- Mọi nghĩa vụ khác về quyền, mục đích, bảo mật, hợp đồng và thông báo.

Phạm vi cụ thể của ngoại lệ và các quy định hướng dẫn cần được Legal/Privacy đánh giá.

### 29.2. Câu hỏi thẩm định

| Câu hỏi | Hành động |
| --- | --- |
| Dữ liệu thuộc nhóm nào? | Phân loại người lao động/ứng viên/người khác |
| SaaS chỉ lưu hay còn phân tích dùng mục đích riêng? | Tách activity, điều kiện và vai trò |
| Vendor giữ dữ liệu ở đâu? | Data flow chính, backup, support, subprocessor |
| Có data fields nhạy cảm? | Đánh giá riêng theo luật |
| Có quyền của nhân viên? | Truy cập/sửa/hạn chế/xóa theo phạm vi |
| Có biến đổi về cách dùng dữ liệu? | Change review và cập nhật hồ sơ tương ứng |

### 29.3. Kết luận

Một **ngoại lệ đối với thủ tục đánh giá tác động** là phạm vi hẹp; nó không biến một nền tảng HR quốc tế thành không có rủi ro. Đặc biệt, các hoạt động AI/analytics cần được xác định mục đích, trách nhiệm và điều kiện riêng.

## 30. Case study D — AI SaaS và dữ liệu hỗ trợ khách hàng

### Bối cảnh

Đội Support tại Việt Nam gửi ticket qua API tới AI SaaS ở nước ngoài để tóm tắt. Ticket có tên, email, thông tin thanh toán, lời nhắn tự do và dữ liệu về người không trực tiếp có tài khoản. Vendor muốn dùng prompt để cải thiện model, còn log API và model checkpoint có thể lưu ở các vùng khác.

### 30.1. Bản đồ dữ liệu

~~~mermaid
flowchart LR
    A["Ticket system VN"] --> B["Minimization / Policy gate"]
    B --> C["AI API nước ngoài"]
    C --> D["Inference service"]
    C --> L[("Prompt/API logs")]
    D --> O["Summary output"]
    D -.-> M[("Model training<br/>nếu được bật")]
    L -.-> S["Logging subprocessor"]
    O --> A
~~~

### 30.2. Những câu hỏi cần xử lý trước

1. Có cần gửi raw ticket, ảnh, giấy tờ và toàn bộ cuộc trò chuyện không?
2. Dữ liệu thuộc những chủ thể nào, có loại nhạy cảm hoặc trẻ em không?
3. Mục đích inference khác training/model improvement như thế nào?
4. Vai trò vendor và subprocessor với input, output, logs, embeddings là gì?
5. Khu vực lưu, xử lý, hỗ trợ và backup có được công bố/kiểm soát không?
6. Hoạt động có thuộc định nghĩa chuyển theo các luật áp dụng không?
7. Những cơ chế, hồ sơ, hợp đồng và phê duyệt nào cần được xem?
8. Có đáp ứng quyền truy cập/sửa/xóa hoặc quy tắc lưu dữ liệu theo phạm vi không?

### 30.3. Phương án giảm rủi ro

- Dùng synthetic tickets để thử tích hợp và đo chất lượng ban đầu.
- Chỉ gửi nội dung cần tóm tắt; che/loại thông tin thừa, phân vùng nội dung nhạy cảm.
- Tắt hoặc giới hạn data training khi không có cơ sở/điều kiện được đánh giá.
- Giới hạn token, recipient, model endpoint, logs và access; kiểm tra cấu hình thật.
- Có hợp đồng, điều kiện chuyển và quy trình xóa input/output/dẫn xuất tương ứng.
- Kiểm tra AI model có ghi nhớ hoặc tiết lộ dữ liệu nguồn trong phạm vi phù hợp.

### 30.4. Điểm học tập

Một request inference ngắn cũng có thể **là hoạt động xử lý và chuyển dữ liệu cần đánh giá**, bất kể vendor tuyên bố “không lưu data quá lâu”. Không dùng HTTPS hoặc tên sản phẩm AI như căn cứ pháp lý.

## 31. RACI và trách nhiệm khi chuyển dữ liệu

RACI: **R = người thực hiện; A = người chịu trách nhiệm cuối cho nhiệm vụ; C = người cần tham vấn; I = người nhận thông tin**. Bảng là mẫu, cần tùy chỉnh theo tổ chức và tách quyết định khi có nhiều trách nhiệm khác nhau.

| Công việc | Business/Data Owner | Privacy/Legal | Security | Platform/Data Engineering | Vendor Management | Operations |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích, trường và chủ thể | A/R | C | C | C | I | I |
| Xác định luật áp dụng và cơ chế/điều kiện chuyển | C | A/R | C | C | C | I |
| Đánh giá hồ sơ/thủ tục và ngoại lệ pháp lý | C | A/R | C | I | R hỗ trợ bằng chứng | I |
| Vẽ data flow, region, backup và access | C | C | C | A/R | R lấy thông tin vendor | C |
| Threat modeling và security standard | C | C | A/R | R triển khai | C | C |
| Xác minh role, DPA và subprocessor | C | A về nội dung pháp lý | C | C | R điều phối | I |
| Triển khai IAM, egress, key, logs | I | C | A về tiêu chuẩn bảo mật | R | C | R phần vận hành |
| Kiểm thử controls/flow thực | C | C | A về security test | R | C | R hỗ trợ |
| Quyết định scope nghiệp vụ của tính năng | A/R | C về điều kiện | C | C | I | I |
| Incident triage kỹ thuật | I | C | A/R | R | R liên hệ vendor | R |
| Quyết định nghĩa vụ báo cáo pháp lý | C | A/R | C evidence | C | C | I |
| Xác minh quyền chủ thể tại downstream | C | A về phạm vi quyền | C | R thao tác | R điều phối vendor | R theo dõi |
| Kết thúc quan hệ và thu hồi dữ liệu | A về nhu cầu kinh doanh | A về yêu cầu pháp lý riêng | C | R phần kỹ thuật | R điều phối | R phần hạ tầng |

**Cần tránh hai người A cho cùng một quyết định trong RACI chính thức:** Ví dụ tách “phê duyệt kết thúc dịch vụ” khỏi “xác minh nghĩa vụ giữ/xóa” và “thực thi kiểm soát hạ tầng”. RACI không có quyền thay pháp luật hay hợp đồng.

## 32. Mẫu transfer inventory và hồ sơ phê duyệt

Mẫu YAML dưới đây **chỉ để minh họa**, không phải hồ sơ đánh giá tác động chính thức theo pháp luật Việt Nam, biểu mẫu SCC hay DPIA. Nó không chứa thông tin người thật. Trạng thái PENDING nghĩa là **chưa cho phép sử dụng dữ liệu cá nhân thật** trong hoạt động đang đề xuất.

~~~yaml
transfer_id: "TR-DEMO-EDTECH-001"
title: "Lưu trữ tiến độ học trên cloud khu vực nước ngoài"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
activity:
  purpose_id: "P-LEARNING-SERVICE"
  business_owner: "Learning Product"
  data_owner: "Education Data Steward"
  description: "Lưu và truy xuất tiến độ học viên"
  legal_processing_conditions_ref: "PENDING"
parties:
  exporter_ref: "VN-LEARNING-CONTROLLER"
  exporter_role: "to_be_verified_per_activity"
  importer_ref: "CLOUD-PROVIDER-DEMO"
  importer_role: "to_be_verified_per_activity"
  downstream_subprocessors: "PENDING_VENDOR_EVIDENCE"
data_scope:
  subject_groups:
    - "registered_learners"
  dataset_refs:
    - "DS-LEARNER-PROGRESS"
  fields:
    - "learner_reference"
    - "course_reference"
    - "completion_state"
  excluded_fields:
    - "government_id"
    - "support_ticket_text"
  sensitivity_review: "PENDING"
transfer_flow:
  source_country: "VN"
  destination_region: "PENDING_CONFIGURATION_REVIEW"
  primary_storage: "PENDING"
  backup_regions: []
  remote_support_locations: []
  onward_destinations: []
  interface_types:
    - "service_api"
    - "database_replication_if_enabled"
  data_map_ref: "flow-demo-education"
jurisdiction_review:
  vietnam:
    article20_screening: "PENDING"
    impact_assessment_applicability: "PENDING"
    procedure_and_filing_review: "PENDING"
    exemption_review: "NOT_ASSUMED"
  gdpr:
    article3_applicability: "PENDING"
    chapter_v_criteria: "PENDING"
    transfer_mechanism: "PENDING_IF_APPLICABLE"
  sectoral_or_other_laws: "PENDING"
controls:
  approved_region_enforcement: "PENDING_TEST"
  data_minimization: "PENDING_TEST"
  tenant_scoped_iam: "PENDING_TEST"
  encrypt_in_transit_and_at_rest: "PENDING_TEST"
  key_control_review: "PENDING"
  egress_recipient_allowlist: "PENDING_TEST"
  support_access_review: "PENDING"
  log_data_minimization: "PENDING_TEST"
  backup_and_restore_guard: "PENDING"
  privacy_rights_support: "PENDING"
  incident_and_vendor_contacts: "PENDING"
data_lifecycle:
  retention_rule_ref: "PENDING"
  deletion_and_restore_plan_ref: "PENDING"
  offboarding_plan_ref: "PENDING"
assessment:
  threat_model_ref: "PENDING"
  legal_review_ref: "PENDING"
  privacy_impact_review_ref: "PENDING"
  vendor_contract_ref: "PENDING"
  validation_evidence_refs: []
  residual_risks: []
approval:
  business_scope_approval: "PENDING"
  legal_privacy_review: "PENDING"
  security_review: "PENDING"
  authorized_risk_decision: "PENDING"
  deployment_status: "NOT_APPROVED_FOR_LIVE_PERSONAL_DATA"
change_triggers:
  - "new_purpose_or_subject_group"
  - "new_data_field"
  - "new_cloud_region_or_remote_support_location"
  - "new_vendor_or_subprocessor"
  - "new_ai_training_or_analytics_activity"
  - "change_in_applicable_law_or_contract"
  - "incident_or_rights_request_failure"
~~~

### Cách đọc mẫu

1. Định danh transfer/activity để không nhầm với hoạt động khác cùng vendor.
2. Lưu **quốc gia hoặc khu vực thực được chứng minh**, không dùng địa chỉ trụ sở vendor làm nơi lưu mặc định.
3. Pháp luật Việt Nam/GDPR được **screening riêng**, có trường not applicable nếu review có căn cứ.
4. Không coi thiếu thông tin subprocessor là “không có subprocessor”.
5. Hồ sơ ở đây là **control register vận hành**, phải liên kết tới thủ tục/phụ lục/hồ sơ chính thức do Legal thực hiện nếu luật yêu cầu.
6. Hạn chế quyền truy cập register, đặc biệt với thông tin cấu hình bảo mật, danh sách bên nhận và contact; không nhập PII thô.

## 33. Pseudocode: cổng kiểm soát chuyển dữ liệu

Một **transfer gate** có thể ngăn việc xuất dữ liệu sang recipient hoặc region chưa được phê duyệt. Gate kỹ thuật không tự quyết luật; nó thực thi **quyết định đã được phê duyệt và có phiên bản**.

~~~typescript
type TransferIntent = {
  purposeId: string;
  activityId: string;
  datasetId: string;
  tenantRef: string;
  subjectScopeRef: string;
  recipientRef: string;
  destinationRef: string;
  fields: string[];
  operation: "READ" | "EXPORT" | "SYNC";
};

type TransferDecision =
  | { kind: "ALLOW"; approvalVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function decideTransfer(
  workload: VerifiedWorkloadIdentity,
  intent: TransferIntent
): Promise<TransferDecision> {
  if (!await authorizeCallerAndTenant(workload, intent)) {
    return { kind: "BLOCK", reason: "ACTOR_SCOPE_INVALID" };
  }

  const scope = await loadActiveTransferApproval(
    intent.activityId, intent.purposeId
  );
  if (!scope) {
    return { kind: "REVIEW", reason: "NO_APPROVED_TRANSFER_SCOPE" };
  }

  if (!scope.allowsRecipientAndDestination(
    intent.recipientRef, intent.destinationRef
  )) {
    return { kind: "BLOCK", reason: "UNAPPROVED_DESTINATION" };
  }
  if (!scope.allowsDataAndOperation(
    intent.datasetId, intent.fields, intent.operation
  )) {
    return { kind: "BLOCK", reason: "DATA_OUTSIDE_APPROVED_SCOPE" };
  }

  const conditions = await verifyCurrentProcessingConditions(
    intent, scope
  );
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_SATISFIED" };
  }

  return { kind: "ALLOW", approvalVersion: scope.version };
}

async function exportApprovedData(
  workload: VerifiedWorkloadIdentity,
  intent: TransferIntent
) {
  let decision: TransferDecision;
  try {
    decision = await decideTransfer(workload, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "POLICY_UNAVAILABLE" };
  }

  auditDecisionMetadataOnly(workload, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_EXPORTED" };
  }

  // Thiết kế production phải xử lý thay đổi phiên bản/race gần lúc gửi.
  // Chỉ xuất dữ liệu theo projection và recipient được duyệt.
  return executeScopedExportWithVersionCheck(
    workload, intent, decision.approvalVersion
  );
}
~~~

### Những giới hạn không được bỏ qua

- Các hàm giả định như **loadActiveTransferApproval** phải tham chiếu tới quyết định pháp lý/quản trị thật, không thể suy ra tự động từ country code.
- Một tên destination hợp lệ không đủ: kiểm tra identity, DNS/IP, endpoint, region và actual egress phù hợp kiến trúc.
- Điều kiện theo mục đích có thể đổi giữa lúc enqueue và lúc gửi; cần recheck ở điểm side effect.
- Nếu hoạt động cần xét consent hoặc hạn chế xử lý, logic phải có scope/phiên bản; không dùng một boolean cho mọi mục đích.
- Chưa mô tả transaction, retry, idempotency, token, IAM, SSRF, legal filing, DPIA hoặc TIA thật. Code chỉ biểu diễn mô hình phê duyệt.
- Không đặt điều kiện chuyển dựa trên một file YAML do developer tự sửa rồi tự duyệt; cần quy trình quyền và audit độc lập.

## 34. Bộ kiểm thử luồng chuyển xuyên biên giới

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| XBT-01 | Dataset synthetic theo contract tới vùng được duyệt | Luồng thử hoạt động, ghi audit phù hợp |
| XBT-02 | Export dữ liệu thật khi chưa có review | Bị chặn/đưa review |
| XBT-03 | Workload đổi destination bằng tham số | Không chuyển tới đích chưa duyệt |
| XBT-04 | Thêm trường email/ID ngoài allowlist | Chặn dữ liệu thừa |
| XBT-05 | SDK mới gửi IP, URL, device ID | Phát hiện/đánh giá trước triển khai |
| XBT-06 | API token staging gọi vendor production | Từ chối hoặc không có quyền |
| XBT-07 | Worker sai tenant/subject | Không xuất nhầm dữ liệu |
| XBT-08 | Bật replica cross-region ngoài register | Drift detection và review |
| XBT-09 | Bật DR failover sang vùng chưa đánh giá | Gate/cảnh báo/kiểm soát xử lý phù hợp |
| XBT-10 | Vendor mới thêm subprocessor | Change review trước luồng mới theo điều kiện áp dụng |
| XBT-11 | Remote support account mở quyền export toàn tenant | Kiểm soát least privilege, alert |
| XBT-12 | Log error chứa request body của học viên | Redaction và kiểm tra log |
| XBT-13 | AI API có chế độ training mặc định mới | Review và chặn mục đích chưa duyệt |
| XBT-14 | Dữ liệu đã hash còn liên kết được | Review không gọi nhầm là anonymous |
| XBT-15 | Cloud provider đổi vùng lưu backup | Có bằng chứng và reassessment |
| XBT-16 | Transfer policy service timeout | Không fail-open cho luồng chưa xác minh |
| XBT-17 | Consent thay đổi khi event nằm trong queue | Recheck trước chuyển nếu hoạt động dựa consent |
| XBT-18 | DLQ replay một event đã cũ | Không tạo xử lý trái phạm vi |
| XBT-19 | User yêu cầu xóa và vendor ACK | Không tự đánh dấu VERIFIED |
| XBT-20 | Vendor xóa kho chính nhưng subprocessor báo lỗi | Trạng thái PARTIAL và escalation |
| XBT-21 | Restore snapshot cũ | Không tái sinh dữ liệu đã xử lý xóa/hạn chế hợp lệ |
| XBT-22 | Vendor offboard nhưng key còn hoạt động | Phát hiện và thu hồi |
| XBT-23 | Contract nói lưu vùng A, log thấy gửi vùng B | Điều tra data residency drift |
| XBT-24 | One-time migration copy cả full production dump | Review necessity, minimization, TTL và quyền |
| XBT-25 | Trường free-text chứa dữ liệu người thứ ba | Không xuất ngoài phạm vi đã duyệt |
| XBT-26 | Một subprocessor từ chối cung cấp danh sách nơi xử lý | Giữ UNKNOWN; không tự PASS |
| XBT-27 | Thiếu evidence về remote support | Trạng thái chưa xác minh có owner |
| XBT-28 | Vendor API trả timeout sau khi nhận | Không kết luận thất bại, reconcile |
| XBT-29 | Chính sách pháp lý hoặc vùng xử lý thay đổi | Có trigger review và update hồ sơ |
| XBT-30 | Chứng nhận bảo mật còn hạn nhưng scope không bao gồm AI add-on | Review tính phù hợp, không suy từ chứng nhận |
| XBT-31 | Tập aggregation có nhóm một cá nhân | Kiểm tra suy luận/tái nhận diện |
| XBT-32 | Người dùng không có account yêu cầu quyền với dữ liệu đã gửi | Có quy trình xác minh và phối hợp downstream |
| XBT-33 | Nhân viên đi công tác dùng cùng pháp nhân | Review GDPR criteria đúng và vẫn kiểm soát remote access |
| XBT-34 | Một sự cố chuyển sai vùng đã xảy ra | Containment, evidence, pháp lý và downstream |
| XBT-35 | Policy cho phép purpose A nhưng job dùng purpose B | Không dùng lại quyền/cơ chế tự động |
| XBT-36 | Export qua bản tải về thủ công thay vì API | Cùng nguyên tắc scope, region, owner và audit |

### Xác minh tại đúng điểm dữ liệu

Để chứng minh “không chuyển sang vùng B”, kiểm tra **cấu hình thực, network egress, data-plane logs, vendor console hoặc evidence được cung cấp**, không chỉ nhìn một biến môi trường REGION=A. Nếu không có khả năng kiểm chứng, ghi phần chưa xác minh; không suy từ việc thiếu log.

### Kiểm thử phải an toàn

Dùng synthetic data, canary giả và môi trường được phép. Không cố gửi dữ liệu cá nhân thật sang một endpoint chưa được phê duyệt để xem có bị chặn không. Không chủ động truy cập hệ thống bên ngoài hoặc region không có quyền trong bài test.

## 35. Theo dõi thay đổi và các chỉ số vận hành

### 35.1. Review theo sự kiện

Khi **mục đích, loại dữ liệu, chủ thể, bên nhận, subprocessor, khu vực, support access, backup, cloud feature, AI processing, hợp đồng hoặc luật** đổi, cần phân tích tác động và cập nhật quyết định/hồ sơ tương ứng. Không đợi kỳ audit nếu data flow đã thay đổi hôm nay.

### 35.2. Review theo chu kỳ

Tổ chức nên đặt kỳ review dựa trên rủi ro và chính sách; kiểm tra vendor attestations, region configuration, egress, quyền, retention, DSAR, incident và open findings. Lịch nội bộ không được dùng để trì hoãn thời hạn thủ tục pháp lý cụ thể.

### 35.3. Chỉ số hữu ích

| Chỉ số | Dùng để biết | Hạn chế |
| --- | --- | --- |
| % transfer có owner và data flow | Độ bao phủ inventory | Sơ đồ có thể lỗi thời |
| % transfer có quyết định luật/role rõ | Tránh dùng giả định | Quyết định cần có phiên bản và bằng chứng |
| Số destination/region chưa xác minh | Điểm mù đang mở | UNKNOWN không tự là LOW |
| Số subprocessor mới chưa review | Rủi ro onward transfer | Cần xét scope hoạt động |
| % data exports theo field allowlist | Mức giảm dữ liệu thừa | Phải kiểm tra payload thật |
| Số policy gate BLOCK/REVIEW | Khả năng phát hiện ngoại lệ | Không đo hiệu quả chỉ bằng số chặn |
| % DSAR downstream VERIFIED | Khả năng thực hiện quyền | ACK không phải VERIFIED |
| Số backup/log region drift | Phát hiện nơi lưu ngoài dự kiến | Cần đối chiếu kiến trúc thực |
| Số residual risk quá hạn | Việc chưa khắc phục | Không nên đóng hình thức cho đẹp KPI |
| % transfer có offboarding plan | Khả năng kết thúc có kiểm soát | Chỉ có kế hoạch chưa đủ, cần test |

### 35.4. Những tín hiệu đáng cảnh báo

- Thêm vùng cloud, account hoặc endpoint outbound mới.
- Vendor đổi điều khoản sử dụng input để training.
- Support team nước khác được cấp quyền admin dài hạn.
- Một dataset nhạy cảm bắt đầu bị xuất thường xuyên qua BI hoặc API.
- Có sự cố hoặc lệnh xóa bị mắc ở vendor/subprocessor.
- Contract hoặc chứng nhận hết hạn/trở nên lệch với phạm vi dịch vụ.
- Backup được restore từ snapshot không xét trạng thái quyền mới.
- Tính năng môi trường test bắt đầu chuyển dữ liệu thật tới vendor.

Mỗi cảnh báo cần **owner, kênh xử lý, bằng chứng, SLA/escalation theo mức rủi ro và kết quả**, không chỉ một email không ai đọc.

## 36. Bài tập tình huống

### Bài tập A — Vẽ lại toàn bộ luồng cloud

Một công ty Việt Nam lưu dữ liệu khách trong cloud region nước ngoài, backup tự động tới vùng khác, observability dùng dịch vụ quốc tế và nhân viên vendor hỗ trợ từ xa.

**Yêu cầu:**

1. Vẽ sơ đồ nguồn–đích với ít nhất bốn điểm xử lý ngoài hệ thống gốc.
2. Xác định loại dữ liệu, nhóm chủ thể, quyền truy cập và thời hạn theo từng điểm.
3. Nêu phần cần đánh giá theo Điều 20 Luật 91/2025/QH15 và quy định hướng dẫn.
4. Phân biệt quyết định pháp lý với biện pháp IAM, mã hóa, key, audit.
5. Đề xuất ba kiểm thử chứng minh vùng/recipient không thay đổi ngoài phạm vi.

**Gợi ý:** Chọn primary region không có nghĩa mọi log và DR đều cùng khu vực. Trạng thái UNKNOWN cần người làm rõ.

### Bài tập B — Cùng một pháp nhân hay pháp nhân khác?

Một nhân viên cùng công ty của exporter truy cập từ nước thứ ba. Một trường hợp khác, công ty thuê một nhà thầu ở nước thứ ba truy cập cùng dữ liệu để hỗ trợ.

**Yêu cầu:** So sánh ba tiêu chí EDPB Guidelines 05/2021 cho từng trường hợp, giải thích vì sao kết luận về GDPR Chương V có thể khác; sau đó đề xuất kiểm soát quyền truy cập từ xa và nêu những luật khác cần được xem xét.

**Gợi ý:** Vai trò importer là tiêu chí quan trọng trong GDPR, nhưng “không đáp ứng Chương V” không có nghĩa không cần bảo vệ.

### Bài tập C — HR SaaS và phạm vi ngoại lệ

Một công ty Việt Nam dùng HR cloud quốc tế chứa hồ sơ nhân viên, ứng viên chưa tuyển, người phụ thuộc và contractor. Hệ thống có AI module đánh giá hiệu suất.

**Yêu cầu:**

1. Phân loại các nhóm chủ thể và activity khác nhau.
2. Chỉ ra phạm vi nào cần Legal/Privacy xem xét khi đọc khoản 6 Điều 20.
3. Giải thích vì sao không thể tự coi toàn bộ SaaS được miễn nghĩa vụ.
4. Đề xuất data minimization và cơ chế kiểm soát AI training.
5. Lập danh mục hồ sơ và bằng chứng vận hành cần có.

**Gợi ý:** Một ngoại lệ liên quan thủ tục đánh giá tác động chuyển không tự thay quyền, bảo mật, mục đích hoặc nghĩa vụ khác.

### Bài tập D — Dùng SCC nhưng không biết subprocessor

Một doanh nghiệp có hoạt động thuộc GDPR muốn chuyển dữ liệu tới processor ở nước thứ ba. Vendor đưa SCC nhưng không công bố tất cả nơi hỗ trợ từ xa, subprocessor và backup.

**Yêu cầu:** Nêu các đầu vào còn thiếu cho việc đánh giá cơ chế và rủi ro chuyển, phương án thẩm định, supplementary measures cần xem, dữ liệu có thể giảm, tiêu chí để BLOCK hoặc tiếp tục. Không kết luận SCC tự đủ.

**Gợi ý:** Giải thích rõ khả năng importer truy cập plaintext và giới hạn của mã hóa khi bên nhận giữ khóa.

### Bài tập E — AI API nhận ticket có dữ liệu nhạy cảm

Support muốn gửi toàn bộ ticket cho AI API ở nước khác để tóm tắt. Một số ticket chứa thông tin sức khỏe, người nhà và ảnh đính kèm.

**Yêu cầu:** Thiết kế một data-sharing contract tối thiểu, phân vai, bản đồ prompt/log/model/checkpoint, quyết định mục đích, điều kiện chuyển, data protection controls và quyền xóa. So sánh phương án synthetic test, tóm tắt tại nguồn và truyền raw ticket.

**Gợi ý:** AI inference không tự đồng nghĩa được phép training. Dữ liệu dẫn xuất/embeddings có thể vẫn liên quan cá nhân.

### Bài tập F — Migration cloud sang vùng mới

Doanh nghiệp chuyển primary database sang region mới. Trong ba tuần dự kiến, bản sao tại vùng cũ và mới cùng tồn tại; backup và logs còn ở một vùng thứ ba.

**Yêu cầu:**

1. Vẽ sơ đồ trước, trong và sau migration.
2. Xác định nơi bản sao dữ liệu tăng lên và ai có quyền.
3. Xác minh quyết định pháp lý và transfer inventory cần cập nhật.
4. Đặt mốc cắt luồng, ngừng replica, retention/cleanup và restore guard.
5. Thiết kế kiểm thử không còn dữ liệu thừa tại vùng cũ sau khi kết thúc hợp lệ.

**Gợi ý:** “Migration thành công” chưa đồng nghĩa offboarding khỏi vùng cũ đã hoàn tất.

### Bài tập G — Người dùng yêu cầu xóa sau khi dữ liệu đã đi qua ba quốc gia

Một controller gửi dữ liệu học viên cho processor A ở nước khác; A dùng subprocessor B và log processor C. Người dùng gửi yêu cầu xóa phần dữ liệu thuộc phạm vi được chấp thuận.

**Yêu cầu:** Lập bản đồ nguồn–đích, phân biệt vai trò, xác minh quyền, dữ liệu được phép giữ vì nghĩa vụ, cách gửi instruction, trạng thái ACK/EXECUTED/VERIFIED và phương án khi B không phản hồi.

**Gợi ý:** Không tự gửi lệnh trực tiếp cho bên không có quan hệ/ủy quyền phù hợp; dùng chuỗi trách nhiệm và escalation.

### Bài tập H — Chuyển dữ liệu sai vùng và không đủ log

Một cấu hình mới khiến request event chứa stable user ID bị gửi đến region không được duyệt. Khi kiểm tra, đội vận hành chỉ có log gateway của một nửa traffic.

**Yêu cầu:** Viết incident response gồm containment, evidence, phạm vi chưa rõ, đánh giá nghĩa vụ pháp lý, liên hệ vendor, bản sao, remediation, giám sát sau sửa và cách phản hồi trung thực về những điều chưa xác minh.

**Gợi ý:** Thiếu log không phải bằng chứng không có dữ liệu đã chuyển. Không tự kết luận an toàn dựa trên dự đoán hoặc chứng nhận vendor.

### Thang tự đánh giá

Chấm mỗi tiêu chí: **0 = chưa có; 1 = có ý tưởng nhưng thiếu phạm vi/bằng chứng; 2 = có mô tả, owner và cách kiểm chứng**.

| Tiêu chí | Đạt mức 2 khi |
| --- | --- |
| Khái niệm và luật | Phân biệt transfer tổng quát với tiêu chí của từng chế độ |
| Dòng dữ liệu | Biết nguồn–đích, nơi truy cập, backup, vendor, onward transfer |
| Mục đích và dữ liệu | Xác định chủ thể, purpose, trường tối thiểu và điều kiện |
| Đánh giá | Biết phần cần Legal, các hồ sơ/cơ chế và residual risk |
| Kiểm soát | Có IAM, region/egress, keys, vendor controls, test |
| Vòng đời và sự cố | Có rights, retention, restore/offboarding và incident plan |

Mục tiêu tự học đề xuất **10/12 điểm** và ít nhất hai negative tests được quan sát tại điểm data-plane. Đây không phải kết luận tuân thủ pháp lý.

## 37. Checklist trước khi chuyển dữ liệu cá nhân xuyên biên giới

### A. Mục đích, dữ liệu và chủ thể

- [ ] Có nhu cầu nghiệp vụ được mô tả cụ thể; đã xem phương án không chuyển hoặc giảm dữ liệu.
- [ ] Data inventory có nhóm chủ thể, loại dữ liệu, mức nhạy cảm và dữ liệu dẫn xuất.
- [ ] Không gửi trường thừa, free-text/attachments/ID ổn định ngoài scope.
- [ ] Có phương án quản lý dữ liệu của trẻ em, người được đại diện và người không có account khi liên quan.
- [ ] Có sự phân biệt hoạt động gốc với mục đích mới như marketing, profiling hoặc AI training.

### B. Pháp nhân và đường đi

- [ ] Exporter/importer và vai trò theo activity được xác định, không suy từ tên vendor.
- [ ] Nguồn, nơi lưu chính, replica, backup, DR, telemetry, remote support được vẽ.
- [ ] Subprocessor, onward transfer và quốc gia/vùng xử lý được hỏi và có evidence.
- [ ] Các điểm UNKNOWN có owner và kế hoạch xác minh.
- [ ] Luồng thủ công, BI export, notebook, API, SDK và vendor support được xét.

### C. Pháp lý và thủ tục

- [ ] Privacy/Legal xác định những chế độ pháp luật áp dụng cho hoạt động cụ thể.
- [ ] GDPR Điều 3/Chương V được xem theo tiêu chí EDPB nếu liên quan.
- [ ] Cơ chế chuyển theo GDPR được lựa chọn dựa trên điều kiện cụ thể, không tự coi SCC hoặc consent là đủ.
- [ ] Luật Việt Nam, Điều 20, Điều 22 và nghị định hướng dẫn được xem khi liên quan.
- [ ] Ngoại lệ nếu có được đánh giá theo phạm vi hẹp và có lý do/bằng chứng.
- [ ] Hồ sơ đánh giá tác động chuyển, các thủ tục/hạn nộp và cập nhật được người có thẩm quyền xác nhận.
- [ ] Điều kiện xử lý cơ bản, minh bạch, quyền và luật ngành được kiểm tra riêng.
- [ ] Hợp đồng/DPA, trách nhiệm, subprocessor và onward transfer phù hợp hoạt động.

### D. Bảo mật và Privacy by Design

- [ ] Chỉ truyền field/dataset cần thiết hoặc dùng aggregate/synthetic khi phù hợp.
- [ ] Identity, tenant, subject, purpose, recipient và operation được ràng buộc.
- [ ] TLS, encryption, key custody và khả năng giải mã của bên nhận được review.
- [ ] Cloud region/replication/DR có chính sách cấu hình và kiểm soát drift.
- [ ] Remote support có least privilege, JIT và evidence theo rủi ro.
- [ ] API/egress và vendor integration không gửi tới recipient/vùng chưa duyệt.
- [ ] Log, telemetry và backup không thành đường transfer ngoài phạm vi.
- [ ] Policy gate không fail-open cho hoạt động chưa xác minh điều kiện.

### E. Vòng đời và giải trình

- [ ] Có retention và xóa/trả dữ liệu cho source, vendor, subprocessor, log, backup.
- [ ] DSAR, hạn chế xử lý, sửa/xóa và lựa chọn được xử lý qua downstream khi cần.
- [ ] Không đánh đồng HTTP 200, ACK và VERIFIED.
- [ ] Restore/replay không làm sống lại dữ liệu đã xử lý xóa/hạn chế hợp lệ.
- [ ] Có incident contacts, kênh thông báo/escalation và dữ liệu audit tối thiểu.
- [ ] Có kế hoạch exit/migration và điều kiện thu hồi quyền.
- [ ] Có test drift/negative test và owner cho mọi FAIL/PARTIAL/UNKNOWN.
- [ ] Thay đổi mục đích, dữ liệu, region, vendor, AI hoặc luật kích hoạt review lại.

### Tiêu chí hoàn thành

Một reviewer độc lập có thể lần theo chuỗi:

**Business need → Subject/data/purpose → Exporter/importer → Source/destination/remote access → Luật áp dụng/cơ chế/hồ sơ → Biện pháp và bằng chứng → Onward recipients → Rights/retention → Incident/offboarding → Decision owner**.

Nếu một phần quan trọng chưa thể xác minh, không tự gắn “approved globally”. Đánh dấu **PENDING/REVIEW_REQUIRED**, xác định phạm vi dữ liệu chưa được phép chuyển và đề xuất cách khắc phục.

## 38. Câu hỏi tự kiểm tra

1. Cross-border data transfer là gì trong ngôn ngữ vận hành và vì sao không đủ để kết luận pháp lý?
2. Data residency, data localization, data sovereignty khác nhau thế nào?
3. Một database ở Việt Nam có thể dẫn tới luồng xử lý ngoài nước qua những đường nào?
4. Remote access của vendor khác với sao chép file ra nước ngoài ở những điểm nào?
5. Có phải mọi hop của Internet đều là “transfer” theo mọi chế độ pháp luật?
6. Dữ liệu đã mã hóa hoặc hash có luôn không còn là dữ liệu cá nhân không?
7. Exporter/importer và controller/processor có thể trùng hoặc khác vai trò ra sao?
8. Onward transfer là gì và vì sao cần hỏi subprocessor?
9. Ba tiêu chí tích lũy theo EDPB Guidelines 05/2021 là gì?
10. Nhân viên cùng pháp nhân ở nước thứ ba có luôn tạo importer khác theo GDPR không?
11. Adequacy decision, appropriate safeguards, BCR và derogations khác nhau ra sao?
12. Vì sao SCC không tự giải quyết mọi rủi ro chuyển và luật khác?
13. TIA và DPIA xem những câu hỏi gì, có tự thay nhau không?
14. Điều 20 Luật 91/2025/QH15 liệt kê ba nhóm tình huống chuyển nào?
15. Khoản 6 Điều 20 đưa ra ngoại lệ của loại nghĩa vụ nào?
16. Vì sao không thể dùng ngoại lệ liên quan HR cloud để miễn mọi hoạt động AI/analytics?
17. Việc luật có mốc gửi hồ sơ tính từ lần chuyển đầu có phải giấy phép bỏ qua review trước không?
18. Data flow map phải có primary, replica, log, backup và support vì sao?
19. Khi vendor không công bố nơi subprocessor xử lý, có thể kết luận rủi ro thấp không?
20. Mã hóa ở rest có đủ nếu importer cần đọc plaintext để xử lý không?
21. Có thể giảm chuyển bằng synthetic hoặc aggregation khi nào?
22. Một ticket chứa dữ liệu nhiều người cần lưu ý gì trước khi gọi AI API?
23. Khi subject yêu cầu xóa, điều gì xảy ra với dữ liệu tại processor và backup?
24. Vì sao một HTTP 202 không chứng minh importer đã xóa dữ liệu?
25. Khi restore snapshot cũ, những trạng thái quyền nào có thể cần áp dụng lại?
26. Điều gì phải trigger reassessment khi cloud provider thay region?
27. Vì sao không nên coi contract region promise là đủ nếu không kiểm tra cấu hình thật?
28. Những trường hợp nào cần dừng luồng khi hồ sơ pháp lý chưa rõ?
29. Một sự cố đã gửi dữ liệu tới vùng sai cần xác minh những nguồn bằng chứng gì?
30. Business Owner, Privacy/Legal, Security và Data Engineering chịu trách nhiệm khác nhau thế nào?

**Gợi ý trả lời:** Định nghĩa chung về dữ liệu vượt biên giới là điểm xuất phát; quyết định pháp lý cần xác định luật, bên, vai trò, hành động và nơi xử lý thực tế. GDPR và Việt Nam có phạm vi/điều kiện/hồ sơ riêng. Không dùng mã hóa, consent, SCC, chứng nhận hoặc region choice làm kết luận chung cho mọi luật. Luồng phải được theo dõi tới backup, logs, subprocessor và DSAR, có evidence và owner khi điều kiện thay đổi.

## 39. Tài liệu tham khảo

### Văn bản và hướng dẫn chính thức

1. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, hiệu lực 01/01/2026: đọc **Điều 20** về chuyển dữ liệu cá nhân xuyên biên giới, **Điều 22** về cập nhật hồ sơ, và các điều về hoạt động xử lý/quyền liên quan. [Công báo Chính phủ — Luật số 91/2025/QH15](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578/57730.htm).
2. **Việt Nam — Nghị định 356/2025/NĐ-CP**, quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân, hiệu lực 01/01/2026: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=216387&pageid=27160).
3. **EU GDPR, Regulation (EU) 2016/679**, Điều 3, các nguyên tắc Điều 5, trách nhiệm bên kiểm soát/bên xử lý, Chương V (Điều 44–50), DPIA khi áp dụng: [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
4. **EDPB Guidelines 05/2021 — Interplay between Article 3 and Chapter V**, bản cuối ngày 24/02/2023, đặc biệt ba tiêu chí nhận diện transfer: [EDPB Guidelines 05/2021](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en).
5. **EDPB Recommendations 01/2020**, về những biện pháp bổ sung cho công cụ chuyển và việc đánh giá hoàn cảnh: [EDPB Recommendations 01/2020](https://www.edpb.europa.eu/our-work-tools/our-documents/recommendations/recommendations-012020-measures-supplement-transfer_en).

### Khuôn khổ hỗ trợ thiết kế và kiểm soát

6. **NIST Privacy Framework**, hướng quản lý rủi ro quyền riêng tư trong toàn bộ hoạt động xử lý và chia sẻ: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
7. **NIST Cybersecurity Framework**, gợi ý quản trị rủi ro công nghệ, bảo vệ, phát hiện và phản hồi: [NIST CSF](https://www.nist.gov/cyberframework).
8. **OWASP Cheat Sheet Series**, thực hành kiểm soát API, xác thực, secrets, logging, data protection và outbound HTTP: [OWASP](https://cheatsheetseries.owasp.org/).

**Cách sử dụng:** Nguồn luật và hướng dẫn chính thức là căn cứ để xác định phạm vi/điều kiện ở thời điểm triển khai; khung NIST/OWASP hỗ trợ thiết kế kỹ thuật. Trước khi kết luận một luồng cụ thể được phép, phải kiểm tra **văn bản hiện hành, các quy định ngành, quan hệ pháp nhân, trường hợp áp dụng và bằng chứng hệ thống thật**. Bài viết này không cung cấp tư vấn pháp lý, danh sách quốc gia “được phép chuyển” hay quyết định miễn thủ tục cho mọi tổ chức.

## 40. Ghi nhớ và áp dụng

**Cross-border data transfer không đơn giản là mang một file ra nước ngoài.** Nó có thể xuất hiện qua cloud, API, SaaS, backup, remote support, telemetry, AI và các bên xử lý phụ. Để hiểu một luồng, phải biết **dữ liệu của ai, nguồn ở đâu, bên nào được cung cấp/tiếp cận, xử lý cho mục đích gì, chịu luật nào và điều gì xảy ra sau khi dữ liệu đi tiếp**.

Ba điều không được đánh đồng: **đủ điều kiện xử lý**, **đáp ứng cơ chế/nghĩa vụ chuyển theo từng luật**, và **kiểm soát kỹ thuật có hiệu lực**. Một luồng chỉ thật sự được quản trị tốt khi ba lớp được liên kết, có người chịu trách nhiệm, bằng chứng, khả năng phát hiện thay đổi và cách hỗ trợ quyền, lưu, xóa, sự cố và rời vendor.

Trong một dự án thực hành, hãy chọn **một SaaS hoặc cloud quốc tế đang được đề xuất**, vẽ tối thiểu năm nguồn/đích (kể cả một bản sao hoặc subprocessor), tạo transfer inventory, mô tả phạm vi dữ liệu, **phân biệt các câu hỏi cần Legal xác minh cho GDPR và Việt Nam**, đề xuất ba cách giảm dữ liệu và năm negative tests, rồi diễn tập một tình huống thay region hoặc phát sinh DSAR.

Khi người khác có thể đọc hồ sơ của bạn và trả lời được **“dữ liệu của ai đã đi đâu, theo điều kiện nào, ai kiểm soát, còn bản sao nào và bằng chứng ở đâu?”**, bạn đã chuyển *Privacy by Design* thành một **năng lực nhận diện và quản trị chuyển dữ liệu cá nhân xuyên biên giới có thể giải trình**.
