# Threat intelligence

## Mở đầu: biến thông tin về mối đe dọa thành hiểu biết có thể hành động

Một doanh nghiệp nhận được cảnh báo rằng một nhóm tấn công đang nhắm vào các tổ chức trong ngành của mình. Cảnh báo liệt kê địa chỉ IP, tên miền, mẫu email lừa đảo và một số kỹ thuật chiếm quyền truy cập từ xa. Nếu chỉ sao chép các chỉ báo này vào công cụ giám sát, tổ chức có thể chặn được một số kết nối đã biết nhưng vẫn bỏ sót một cuộc tấn công sử dụng hạ tầng mới. Nếu phân tích sâu hơn, nhóm an toàn thông tin có thể nhận ra đối tượng đang khai thác tài khoản bị lộ, lợi dụng dịch vụ truy cập từ xa và tìm cách đánh cắp dữ liệu trước khi mã hóa hệ thống. Từ đó, tổ chức có thể rà soát tài khoản đặc quyền, kiểm tra nhật ký đăng nhập, xác minh cấu hình truy cập từ xa và đánh giá kịch bản rủi ro liên quan.

**Threat intelligence (tình báo mối đe dọa)** là thông tin về tác nhân, mục tiêu, năng lực, ý định, phương thức và bối cảnh của mối đe dọa đã được thu thập, xử lý, phân tích và diễn giải để hỗ trợ quyết định. Giá trị của threat intelligence nằm ở việc giúp tổ chức hiểu mối đe dọa nào liên quan đến mình, tài sản nào có thể bị ảnh hưởng, cách sự kiện có thể diễn ra và hành động nào nên được ưu tiên.

Trong module **SECURITY_GOVERNANCE_RISK**, threat intelligence hỗ trợ giai đoạn nhận diện rủi ro. Thông tin về mối đe dọa cần được liên kết với tài sản, điểm yếu, quy trình, kịch bản và mục tiêu của tổ chức. Từ đó, chủ sở hữu rủi ro có thể đánh giá khả năng xảy ra và tác động, lựa chọn biện pháp ứng phó, theo dõi rủi ro còn lại và lưu bằng chứng cho quyết định.

Một danh sách chỉ báo kỹ thuật chưa phải là intelligence hoàn chỉnh. Một cảnh báo hữu ích cần trả lời: điều gì đang diễn ra, vì sao có liên quan đến tổ chức, bằng chứng đáng tin đến đâu, tài sản nào có thể bị ảnh hưởng và ai cần làm gì tiếp theo.

## 1. Threat intelligence là gì?

Threat intelligence là kết quả của quá trình biến dữ liệu rời rạc thành hiểu biết có ngữ cảnh về mối đe dọa. Dữ liệu ban đầu có thể là địa chỉ IP, tên miền, mã độc, email lừa đảo, lỗ hổng, hành vi đăng nhập, báo cáo sự cố hoặc thông tin từ đối tác. Sau khi được xác minh, đối chiếu và phân tích, thông tin có thể cho biết:

- Tác nhân hoặc nhóm hoạt động nào có thể đứng sau một chiến dịch.
- Mục tiêu, ngành hoặc loại tổ chức đang bị nhắm đến.
- Năng lực, công cụ, hạ tầng và kỹ thuật được sử dụng.
- Điều kiện hoặc điểm yếu có thể bị khai thác.
- Dấu hiệu nhận biết và cách phát hiện hoạt động.
- Mức độ liên quan đến tài sản, công nghệ và hoạt động của tổ chức.
- Hành động phòng ngừa, phát hiện, ứng phó hoặc phục hồi nên được cân nhắc.

Threat intelligence khác với dữ liệu thô và cảnh báo đơn lẻ:

| Khái niệm | Nội dung | Ví dụ |
| --- | --- | --- |
| Dữ liệu (data) | Quan sát hoặc giá trị chưa có nhiều ngữ cảnh | Một địa chỉ IP xuất hiện trong nhật ký |
| Thông tin (information) | Dữ liệu đã được xử lý và đặt trong ngữ cảnh | IP đó có nhiều kết nối thất bại đến cổng truy cập từ xa |
| Intelligence | Phân tích có mục đích, giải thích mức liên quan và gợi ý hành động | Một chiến dịch đang dò tìm tài khoản truy cập từ xa của ngành; tổ chức cần rà soát xác thực mạnh và nhật ký tương ứng |
| Cảnh báo (alert) | Thông báo rằng một quy tắc hoặc điều kiện phát hiện đã được kích hoạt | SIEM cảnh báo đăng nhập bất thường từ IP đó |
| Sự cố (incident) | Sự kiện đã xảy ra và cần được xử lý theo quy trình | Tài khoản bị chiếm đoạt và dùng để truy cập trái phép |

Intelligence không nhất thiết phải dự đoán chính xác tương lai hoặc xác định được danh tính thật của tác nhân. Nó cần trình bày rõ điều đã biết, điều được suy luận, mức độ tin cậy và điều còn chưa chắc chắn.

### Threat intelligence và threat hunting

Threat intelligence cung cấp hiểu biết về mối đe dọa, kỹ thuật và dấu hiệu liên quan. Threat hunting là hoạt động chủ động tìm kiếm dấu hiệu xâm nhập hoặc hành vi đáng ngờ trong môi trường của tổ chức. Hai hoạt động hỗ trợ nhau: intelligence giúp hình thành giả thuyết săn tìm; kết quả hunting cung cấp dữ liệu nội bộ để xác nhận, bác bỏ hoặc làm giàu intelligence.

### Threat intelligence và vulnerability intelligence

Threat intelligence tập trung vào tác nhân, chiến dịch, phương thức và mối đe dọa. Vulnerability intelligence tập trung vào điểm yếu, mức độ khai thác, điều kiện ảnh hưởng và thông tin khắc phục. Hai loại thông tin cần kết hợp: một lỗ hổng nghiêm trọng đang được khai thác rộng rãi có thể làm tăng mức ưu tiên xử lý đối với hệ thống đang phơi nhiễm.

## 2. Vì sao threat intelligence quan trọng trong nhận diện rủi ro?

**Nhận diện mối đe dọa phù hợp.** Không phải mọi mối đe dọa trên Internet đều có ý nghĩa ngang nhau với mọi tổ chức. Intelligence giúp lọc theo ngành, địa lý, công nghệ, loại dữ liệu, mô hình hoạt động và mức phơi nhiễm.

**Bổ sung bối cảnh cho kịch bản rủi ro.** Thông tin về cách tác nhân xâm nhập, di chuyển, đánh cắp dữ liệu và gây gián đoạn giúp mô tả kịch bản cụ thể hơn.

**Ưu tiên điểm yếu và tài sản.** Khi một kỹ thuật đang được khai thác nhằm vào công nghệ tổ chức sử dụng, nhóm quản lý có căn cứ để ưu tiên kiểm tra và xử lý.

**Cải thiện khả năng phát hiện.** Các dấu hiệu và hành vi được phân tích có thể giúp điều chỉnh quy tắc giám sát, truy vấn hunting và quy trình điều tra.

**Hỗ trợ quyết định đầu tư.** Intelligence có thể chỉ ra khoảng trống về MFA, quản lý danh tính, phân đoạn mạng, sao lưu, giám sát hoặc năng lực ứng phó.

**Cập nhật đánh giá rủi ro.** Mối đe dọa, mức độ hoạt động và phương thức tấn công thay đổi theo thời gian. Hồ sơ rủi ro cần được xem xét lại khi có thông tin mới có ý nghĩa.

**Tăng khả năng phối hợp.** Các đơn vị an toàn thông tin, công nghệ, vận hành, pháp chế, quản lý rủi ro và lãnh đạo có thể sử dụng một bức tranh mối đe dọa chung để thống nhất hành động.

Threat intelligence không thay thế đánh giá rủi ro. Nó là một nguồn đầu vào. Tổ chức vẫn cần xem xét tài sản, mức phơi nhiễm, kiểm soát, tác động và khẩu vị rủi ro của chính mình.

## 3. Các cấp độ threat intelligence

Threat intelligence thường được phân thành các cấp độ theo người sử dụng, khoảng thời gian và loại quyết định cần hỗ trợ. Ranh giới giữa các cấp không tuyệt đối; một báo cáo có thể chứa thông tin thuộc nhiều cấp.

### 3.1. Strategic intelligence — tình báo chiến lược

Tập trung vào xu hướng, động cơ, bối cảnh địa chính trị, kinh tế, ngành và mức đe dọa tổng thể. Đối tượng sử dụng thường là hội đồng quản trị, ban điều hành, CISO và lãnh đạo quản lý rủi ro.

Ví dụ câu hỏi:

- Ngành của tổ chức đang bị nhắm đến bởi loại tác nhân nào?
- Xu hướng tấn công nào có thể ảnh hưởng đến kế hoạch chuyển đổi số?
- Rủi ro từ phụ thuộc nhà cung cấp hoặc chuỗi cung ứng đang tăng hay giảm?
- Tổ chức có cần điều chỉnh ưu tiên đầu tư và khẩu vị rủi ro không?

Đầu ra thường là bản tóm tắt xu hướng, đánh giá mức độ đe dọa, kịch bản chiến lược và khuyến nghị đầu tư hoặc quản trị.

### 3.2. Operational intelligence — tình báo vận hành

Tập trung vào chiến dịch, nhóm tác nhân, mục tiêu, phương thức và chuỗi hoạt động tấn công. Đầu ra hỗ trợ nhóm ứng phó sự cố, SOC, threat hunting và quản lý rủi ro.

Ví dụ câu hỏi:

- Nhóm tấn công nào đang triển khai chiến dịch nhắm đến tổ chức cùng ngành?
- Chúng thường xâm nhập qua email, tài khoản bị lộ hay dịch vụ công khai?
- Mục tiêu tiếp theo có thể là đánh cắp dữ liệu, gian lận hay gây gián đoạn?
- Những hành động nào cần thực hiện để kiểm tra xem tổ chức có bị ảnh hưởng?

### 3.3. Tactical intelligence — tình báo chiến thuật

Tập trung vào kỹ thuật, chiến thuật và quy trình (TTPs) mà tác nhân sử dụng. TTP thường bền vững hơn một chỉ báo kỹ thuật riêng lẻ.

Ví dụ:

- Lừa người dùng mở tệp hoặc liên kết độc hại.
- Đánh cắp thông tin xác thực và lạm dụng tài khoản hợp lệ.
- Dùng công cụ quản trị từ xa có sẵn trong hệ thống.
- Di chuyển ngang giữa các máy chủ.
- Tìm kiếm và thu thập dữ liệu trước khi đưa ra ngoài.

Đầu ra có thể được ánh xạ với MITRE ATT&CK để hỗ trợ đánh giá phạm vi phát hiện, kiểm soát và hunting.

### 3.4. Technical intelligence — tình báo kỹ thuật

Tập trung vào chỉ báo có thể dùng trực tiếp trong công cụ bảo mật:

- Địa chỉ IP và tên miền.
- URL, email hoặc dấu hiệu phishing.
- Hash của tệp độc hại.
- Chứng thư số, dấu vết mạng và thông tin hạ tầng.
- Quy tắc phát hiện, truy vấn và mẫu nhận diện.

Chỉ báo kỹ thuật thường hữu ích cho phát hiện và chặn nhanh nhưng có thể thay đổi hoặc hết giá trị nhanh. Một IP độc hại có thể được tái sử dụng bởi dịch vụ hợp pháp hoặc bị thay thế; hash chỉ nhận diện một mẫu tệp cụ thể. Cần kiểm tra ngữ cảnh và thời hạn trước khi tự động chặn.

### So sánh các cấp độ

| Cấp độ | Trọng tâm | Người sử dụng chính | Ví dụ đầu ra |
| --- | --- | --- | --- |
| Strategic | Xu hướng và tác động dài hạn | Lãnh đạo, hội đồng, CISO | Bản đánh giá đe dọa ngành và ưu tiên đầu tư |
| Operational | Chiến dịch và tác nhân | SOC, IR, quản lý rủi ro | Báo cáo chiến dịch, mục tiêu và kịch bản |
| Tactical | TTP và cách thức hoạt động | Threat hunter, SOC, kiến trúc sư bảo mật | Bản đồ ATT&CK, khoảng trống kiểm soát |
| Technical | Chỉ báo và dữ liệu máy đọc được | SIEM, EDR, firewall, email security | IOC, truy vấn và quy tắc phát hiện |

## 4. Vòng đời threat intelligence

Threat intelligence cần một vòng đời liên tục. Tổ chức không nên chỉ mua báo cáo hoặc tải IOC mà không xác định câu hỏi, cách phân tích và người sử dụng.

\`\`\`mermaid
flowchart TD
    A[Định hướng yêu cầu intelligence] --> B[Thu thập dữ liệu]
    B --> C[Xử lý và chuẩn hóa]
    C --> D[Phân tích và đánh giá]
    D --> E[Phổ biến theo đối tượng]
    E --> F[Áp dụng vào quyết định và kiểm soát]
    F --> G[Phản hồi và đánh giá hiệu quả]
    G --> A
\`\`\`

### 4.1. Direction — xác định yêu cầu

Tổ chức xác định câu hỏi cần trả lời, người sử dụng, phạm vi, thời hạn và quyết định cần hỗ trợ. Yêu cầu nên gắn với tài sản, mục tiêu và rủi ro cụ thể.

Ví dụ:

- Có chiến dịch nào nhắm đến hệ thống định danh và dịch vụ đám mây mà tổ chức sử dụng không?
- Những kỹ thuật nào thường được dùng để chiếm tài khoản đặc quyền?
- Lỗ hổng nào đang bị khai thác và có liên quan đến phiên bản phần mềm trong danh mục tài sản?
- Có dấu hiệu nào cho thấy nhà cung cấp trọng yếu bị xâm phạm?

Yêu cầu cần được ưu tiên. Nếu thu thập mọi thông tin về mọi mối đe dọa, nhóm phân tích dễ bị quá tải và khó tạo đầu ra có giá trị.

### 4.2. Collection — thu thập

Thu thập thông tin từ nguồn nội bộ và bên ngoài theo yêu cầu đã xác định. Cần ghi nguồn, thời điểm, phạm vi, quyền sử dụng và cách lấy dữ liệu. Việc thu thập phải tuân thủ pháp luật, hợp đồng, quyền riêng tư và chính sách của tổ chức.

### 4.3. Processing — xử lý

Dữ liệu được chuẩn hóa, loại trùng, làm giàu, gắn nhãn và tổ chức để phân tích. Ví dụ, tên miền có thể được chuyển về định dạng chuẩn, thời gian được chuẩn hóa múi giờ, bản ghi trùng được hợp nhất và IOC được liên kết với nguồn, thời điểm quan sát và mức độ tin cậy.

### 4.4. Analysis — phân tích

Nhà phân tích đánh giá độ tin cậy của nguồn, xác minh dữ kiện, tìm mối liên hệ, đặt thông tin trong bối cảnh tổ chức và diễn giải ý nghĩa. Phân tích cần tách dữ kiện đã xác nhận, suy luận và giả thuyết.

### 4.5. Dissemination — phổ biến

Kết quả được chuyển đến đúng đối tượng dưới dạng phù hợp: bản tóm tắt lãnh đạo, báo cáo chiến dịch, cảnh báo SOC, truy vấn hunting, bản đồ TTP hoặc khuyến nghị cho chủ sở hữu tài sản. Cần ghi mức phân loại, giới hạn chia sẻ và hành động được đề nghị.

### 4.6. Feedback — phản hồi

Người nhận cho biết intelligence có hữu ích không, hành động nào đã được thực hiện, kết quả kiểm tra ra sao và câu hỏi nào còn bỏ ngỏ. Phản hồi giúp điều chỉnh yêu cầu, nguồn và phương pháp phân tích.

## 5. Xác định yêu cầu intelligence theo nhu cầu tổ chức

Yêu cầu intelligence nên cụ thể, có thể trả lời và gắn với quyết định. Có thể xây dựng theo cấu trúc:

| Thành phần | Câu hỏi |
| --- | --- |
| Người sử dụng | Ai sẽ dùng kết quả: lãnh đạo, SOC, IT, chủ sở hữu rủi ro hay đơn vị nghiệp vụ? |
| Quyết định | Kết quả sẽ hỗ trợ quyết định hoặc hành động nào? |
| Tài sản/phạm vi | Hệ thống, dữ liệu, dịch vụ, nhà cung cấp hoặc khu vực nào liên quan? |
| Câu hỏi | Điều gì cần biết về tác nhân, chiến dịch, TTP, IOC hoặc lỗ hổng? |
| Thời hạn | Khi nào cần thông tin và thông tin cần mới đến mức nào? |
| Định dạng | Bản tóm tắt, cảnh báo, báo cáo kỹ thuật, truy vấn hay dữ liệu máy đọc được? |
| Mức độ ưu tiên | Hậu quả nếu không có thông tin kịp thời là gì? |
| Tiêu chí hoàn thành | Điều gì chứng minh yêu cầu đã được trả lời đủ để hành động? |

### Ví dụ intelligence requirement

**Yêu cầu:** Xác định liệu các chiến dịch đang nhắm vào tài khoản truy cập từ xa của doanh nghiệp cùng ngành có sử dụng kỹ thuật đánh cắp thông tin xác thực và lạm dụng phiên đăng nhập hay không.

**Người sử dụng:** CISO, SOC, nhóm IAM và chủ sở hữu dịch vụ truy cập từ xa.

**Quyết định cần hỗ trợ:** Ưu tiên rà soát MFA, tài khoản đặc quyền, phiên đăng nhập và nhật ký truy cập; cập nhật quy tắc phát hiện nếu có căn cứ.

**Phạm vi:** Cổng VPN, nền tảng truy cập từ xa, hệ thống định danh và tài khoản quản trị.

**Đầu ra:** Tóm tắt chiến dịch, TTP, IOC có thời hạn, mức tin cậy, tài sản liên quan và danh sách kiểm tra nội bộ.

**Tiêu chí hoàn thành:** Chủ sở hữu xác nhận phạm vi tài sản đã được đối chiếu; SOC biết truy vấn nào cần chạy; các phát hiện được chuyển vào quy trình xử lý sự cố hoặc quản lý rủi ro.

## 6. Nguồn threat intelligence

Nguồn có thể được chia thành nội bộ, bên ngoài và nguồn cộng tác. Không có một nguồn duy nhất luôn đầy đủ hoặc đáng tin cậy.

### 6.1. Nguồn nội bộ

- Nhật ký hệ thống, SIEM, EDR, NDR và công cụ bảo vệ email.
- Hồ sơ sự cố, điều tra số và báo cáo threat hunting.
- Dữ liệu quản lý lỗ hổng, kiểm thử xâm nhập và đánh giá cấu hình.
- Danh mục tài sản, phần mềm, dịch vụ đám mây và phụ thuộc nhà cung cấp.
- Kết quả diễn tập, kiểm tra kiểm soát và phản hồi từ nhóm vận hành.
- Thông tin từ người dùng, bộ phận hỗ trợ và quản lý đơn vị.

Nguồn nội bộ cho biết tổ chức thực sự quan sát được gì và có tài sản nào liên quan. Tuy nhiên, phạm vi giám sát không đầy đủ có thể tạo điểm mù.

### 6.2. Nguồn bên ngoài công khai

- Cơ quan an ninh mạng và cơ quan quản lý có thẩm quyền.
- CERT/CSIRT quốc gia hoặc ngành.
- Báo cáo từ hãng bảo mật và nhóm nghiên cứu.
- Cơ sở dữ liệu lỗ hổng và thông tin khai thác.
- Cộng đồng chia sẻ thông tin và nhóm ngành.
- Báo cáo nghiên cứu về chiến dịch, tác nhân và kỹ thuật.
- Nguồn OSINT có thể kiểm chứng.

OSINT (Open Source Intelligence) là thông tin được thu thập và phân tích từ nguồn công khai. OSINT có thể hỗ trợ threat intelligence nhưng không phải mọi nội dung công khai đều chính xác hoặc có quyền sử dụng lại.

### 6.3. Nguồn thương mại và đối tác

Tổ chức có thể nhận intelligence từ dịch vụ thuê bao, nhà cung cấp bảo mật, đơn vị ứng phó sự cố, đối tác kinh doanh, ISAC hoặc nhóm chia sẻ thông tin trong ngành.

Trước khi sử dụng, cần xem xét:

- Phương pháp thu thập và xác minh của nhà cung cấp.
- Phạm vi ngành, địa lý và công nghệ được bao phủ.
- Tần suất cập nhật và thời gian duy trì IOC.
- Mức độ trùng lặp với nguồn khác.
- Quyền sử dụng, quyền chia sẻ và điều khoản hợp đồng.
- Khả năng tích hợp với hệ thống nội bộ.
- Quy trình thông báo khi dữ liệu sai hoặc hết hiệu lực.

### 6.4. Đánh giá nguồn

Mỗi nguồn cần được đánh giá theo:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Nguồn gốc | Ai tạo thông tin? Có xác định được tổ chức hoặc người chịu trách nhiệm không? |
| Phương pháp | Thông tin dựa trên quan sát trực tiếp, phân tích mẫu, báo cáo bên thứ ba hay suy đoán? |
| Độ chính xác | Nguồn có lịch sử đúng và có thể kiểm chứng không? |
| Tính mới | Dữ liệu được quan sát khi nào và còn phù hợp không? |
| Mức bao phủ | Nguồn có liên quan đến ngành, công nghệ và khu vực của tổ chức không? |
| Độc lập | Nhiều nguồn có thực sự độc lập hay cùng sao chép một báo cáo gốc? |
| Quyền sử dụng | Có được phép lưu trữ, phân tích và chia sẻ thông tin không? |

Nhiều trang web cùng đăng lại một cảnh báo không đồng nghĩa có nhiều nguồn xác nhận độc lập. Cần truy tìm nguồn ban đầu khi có thể.

## 7. Đánh giá độ tin cậy và mức độ tin cậy của kết luận

Threat intelligence thường có dữ liệu chưa hoàn chỉnh, nguồn ẩn danh hoặc suy luận về tác nhân. Vì vậy, báo cáo cần phân biệt độ tin cậy của nguồn với mức độ tự tin vào kết luận.

### 7.1. Độ tin cậy của nguồn (source reliability)

Đánh giá nguồn có đáng tin trong việc cung cấp loại thông tin này không. Có thể dùng thang nội bộ như:

| Mức | Diễn giải |
| --- | --- |
| A - Rất đáng tin | Nguồn có phương pháp rõ, lịch sử tốt và thông tin thường được xác minh độc lập |
| B - Đáng tin | Nguồn có chuyên môn và phần lớn thông tin có thể kiểm chứng |
| C - Có điều kiện | Nguồn có thể hữu ích nhưng phạm vi hoặc phương pháp còn giới hạn |
| D - Chưa đáng tin | Nguồn có lịch sử sai hoặc thiếu cơ sở xác minh |
| E - Không đánh giá được | Chưa đủ thông tin về nguồn |

Đây là ví dụ thang nội bộ, không phải chuẩn bắt buộc. Tổ chức có thể dùng hệ thống đánh giá khác nhưng cần định nghĩa rõ.

### 7.2. Mức độ tự tin vào thông tin (information confidence)

Mức tự tin phản ánh bằng chứng hỗ trợ một nhận định cụ thể. Ví dụ, nguồn có thể rất đáng tin nhưng kết luận về danh tính tác nhân vẫn chỉ ở mức trung bình vì bằng chứng chưa đủ. Ngược lại, một nguồn mới có thể cung cấp một IOC đã được xác minh trực tiếp trong môi trường nội bộ.

Có thể dùng:

- **Cao:** nhiều bằng chứng độc lập, nhất quán, có quan sát trực tiếp hoặc xác minh mạnh.
- **Trung bình:** có bằng chứng phù hợp nhưng còn một số giả định hoặc thiếu xác minh.
- **Thấp:** dựa trên dữ liệu hạn chế, nguồn gián tiếp hoặc suy luận chưa được kiểm chứng.

Mức tự tin cần gắn với từng nhận định. Không nên ghi một mức duy nhất cho toàn bộ báo cáo nếu các phần có chất lượng bằng chứng khác nhau.

### 7.3. Đánh giá IOC và tuổi thọ chỉ báo

Một IOC cần có ngữ cảnh:

- Loại chỉ báo: IP, domain, URL, hash, email hoặc dấu hiệu khác.
- Nguồn và thời điểm quan sát.
- Mối liên hệ với chiến dịch hoặc kỹ thuật.
- Mức tin cậy và bằng chứng.
- Phạm vi và thời gian hiệu lực dự kiến.
- Hành động đề nghị và điều kiện trước khi chặn.

IOC có thể hết giá trị khi hạ tầng thay đổi, tên miền được chuyển chủ hoặc địa chỉ IP được tái sử dụng. Trước khi tự động chặn, cần xác minh phạm vi, mức tin cậy, tác động đến dịch vụ hợp pháp và thời hạn áp dụng.

### 7.4. Không khẳng định quá mức về quy kết tác nhân

Việc quy kết một chiến dịch cho một nhóm cụ thể thường khó. Các nhóm có thể dùng chung công cụ, hạ tầng hoặc kỹ thuật; dấu vết có thể bị giả mạo; nhà nghiên cứu có thể sử dụng tên gọi khác nhau.

Báo cáo nên dùng cách diễn đạt có mức độ:

- “Có dấu hiệu tương đồng với kỹ thuật từng được nhóm X sử dụng.”
- “Một số nguồn gán chiến dịch cho nhóm X, nhưng chưa có đủ bằng chứng độc lập để xác nhận.”
- “Chưa xác định được tác nhân; phân tích tập trung vào hành vi và kỹ thuật quan sát được.”

Đối với quản lý rủi ro, hiểu hành vi và điều kiện bị khai thác thường hữu ích hơn việc cố xác định danh tính thật của tác nhân khi bằng chứng chưa đủ.

## 8. Phân tích TTP và ánh xạ MITRE ATT&CK

TTP là viết tắt của Tactics, Techniques and Procedures:

- **Tactics (chiến thuật):** mục tiêu mà tác nhân muốn đạt được trong một giai đoạn, như truy cập ban đầu, duy trì hiện diện, leo thang đặc quyền hoặc lấy cắp dữ liệu.
- **Techniques (kỹ thuật):** cách tác nhân thực hiện mục tiêu đó.
- **Procedures (quy trình thực hiện):** cách cụ thể một tác nhân hoặc chiến dịch sử dụng kỹ thuật trong thực tế.

MITRE ATT&CK là cơ sở tri thức mô tả chiến thuật và kỹ thuật của đối thủ trong các môi trường như Enterprise, Mobile và ICS. Ánh xạ báo cáo vào ATT&CK giúp tổ chức dùng thuật ngữ chung để so sánh, xác định khoảng trống phát hiện và lập kế hoạch kiểm soát.

Ví dụ một chuỗi hoạt động có thể gồm:

1. Phishing hoặc khai thác dịch vụ công khai để truy cập ban đầu.
2. Đánh cắp hoặc lạm dụng thông tin xác thực.
3. Duy trì quyền truy cập bằng cơ chế hợp lệ bị lạm dụng.
4. Di chuyển ngang qua các hệ thống.
5. Thu thập và nén dữ liệu.
6. Đưa dữ liệu ra ngoài hoặc mã hóa hệ thống.

Ánh xạ ATT&CK không tự chứng minh tổ chức đã bị xâm nhập. Nó là cách mô tả hành vi quan sát được hoặc hành vi có liên quan để xây dựng giả thuyết phát hiện và đánh giá kiểm soát.

### Từ TTP đến câu hỏi kiểm soát

| TTP hoặc hành vi | Câu hỏi cho tổ chức | Kiểm soát có thể xem xét |
| --- | --- | --- |
| Lừa đảo lấy thông tin xác thực | Người dùng có thể báo cáo email đáng ngờ không? Có MFA chống phishing phù hợp không? | Bảo vệ email, MFA, đào tạo, xác minh đăng nhập |
| Lạm dụng tài khoản hợp lệ | Tài khoản đặc quyền có được quản lý và giám sát không? | PAM, quyền tối thiểu, xác thực mạnh, rà soát quyền |
| Di chuyển ngang | Mạng có phân đoạn và giới hạn kết nối quản trị không? | Phân đoạn mạng, firewall nội bộ, giám sát endpoint |
| Thu thập dữ liệu | Có phát hiện truy cập hoặc xuất dữ liệu bất thường không? | Nhật ký, DLP, giới hạn xuất dữ liệu, giám sát truy vấn |
| Exfiltration | Luồng dữ liệu ra ngoài có được giám sát và giới hạn không? | Egress filtering, proxy, DLP, cảnh báo lưu lượng |
| Mã hóa dữ liệu | Bản sao lưu có độc lập và kiểm thử khôi phục không? | Backup bất biến, phân tách quyền, diễn tập phục hồi |

## 9. Chuyển intelligence thành kịch bản rủi ro

Thông tin về mối đe dọa chỉ có giá trị quản trị khi được liên kết với bối cảnh của tổ chức. Có thể chuyển từ intelligence sang risk statement theo các bước:

1. Xác định hành vi hoặc chiến dịch được mô tả.
2. Đối chiếu công nghệ, tài sản, dữ liệu và nhà cung cấp của tổ chức.
3. Xác định điểm yếu hoặc điều kiện có thể bị khai thác.
4. Mô tả sự kiện có thể xảy ra trong môi trường tổ chức.
5. Xác định hậu quả đối với mục tiêu, khách hàng và nghĩa vụ.
6. Ghi mức tin cậy, nguồn và giả định.
7. Giao chủ sở hữu rủi ro để đánh giá likelihood, impact và kiểm soát.

### Ví dụ chuyển đổi

**Intelligence đầu vào:** Một báo cáo đáng tin cậy cho biết chiến dịch nhắm vào doanh nghiệp cùng ngành đang sử dụng thông tin xác thực bị lộ để truy cập cổng VPN, sau đó tìm cách chiếm tài khoản đặc quyền và lấy cắp dữ liệu.

**Bối cảnh nội bộ:** Tổ chức có cổng truy cập từ xa, một số tài khoản quản trị chưa được rà soát gần đây và hệ thống CRM lưu dữ liệu khách hàng.

**Kịch bản rủi ro:**

> Do một số tài khoản truy cập từ xa chưa được bảo vệ đầy đủ và quyền đặc quyền chưa được rà soát kịp thời, tác nhân có thể sử dụng thông tin xác thực bị lộ để truy cập mạng nội bộ, chiếm quyền trên hệ thống CRM và lấy cắp dữ liệu khách hàng, dẫn đến ảnh hưởng quyền riêng tư, nghĩa vụ xử lý sự cố và niềm tin khách hàng.

**Câu hỏi đánh giá tiếp:**

- Có bao nhiêu tài khoản truy cập từ xa và tài khoản đặc quyền trong phạm vi?
- MFA đã được bật và kiểm tra hiệu lực trên toàn bộ tài khoản chưa?
- Có đăng nhập bất thường hoặc dấu hiệu lộ thông tin xác thực không?
- Hệ thống CRM có phân đoạn, giám sát và giới hạn xuất dữ liệu không?
- Thời gian phát hiện và khống chế dự kiến là bao lâu?
- Hậu quả nếu dữ liệu khách hàng bị truy cập hoặc đưa ra ngoài là gì?

Intelligence giúp xác định kịch bản có cơ sở; dữ liệu nội bộ và phương pháp đánh giá rủi ro quyết định mức độ ưu tiên cụ thể.

## 10. Tích hợp threat intelligence vào hoạt động an toàn thông tin

### 10.1. SOC và giám sát

SOC có thể dùng intelligence để:

- Làm giàu cảnh báo bằng thông tin về IP, domain, hash và chiến dịch.
- Ưu tiên cảnh báo theo mức liên quan đến tài sản trọng yếu.
- Cập nhật quy tắc phát hiện khi TTP mới có liên quan.
- Tạo truy vấn hunting và kiểm tra dấu hiệu xâm nhập.
- Chia sẻ phát hiện nội bộ để cải thiện báo cáo intelligence.

Không nên tự động chặn mọi IOC nhận được. Cần kiểm tra mức tin cậy, tuổi thọ, ngữ cảnh và tác động nếu chỉ báo bị nhận diện sai.

### 10.2. Vulnerability management

Threat intelligence có thể giúp ưu tiên lỗ hổng theo khả năng khai thác thực tế, mục tiêu bị nhắm đến và mức phơi nhiễm của tài sản. Một lỗ hổng có điểm nghiêm trọng cao nhưng không ảnh hưởng đến tài sản đang sử dụng có thể có mức ưu tiên khác với lỗ hổng đang bị khai thác trên hệ thống công khai trọng yếu.

Thông tin cần kết hợp:

- Tài sản và phiên bản bị ảnh hưởng.
- Mức phơi nhiễm Internet hoặc quyền truy cập cần thiết.
- Bằng chứng khai thác đang diễn ra.
- Tác động nếu bị khai thác.
- Biện pháp giảm thiểu tạm thời và bản vá.

### 10.3. Incident response

Trong điều tra sự cố, intelligence hỗ trợ hiểu công cụ, kỹ thuật, hạ tầng và hành vi có thể liên quan. Nhóm ứng phó cần xác minh trên bằng chứng nội bộ, bảo toàn dữ liệu và tránh kết luận vượt quá bằng chứng.

Thông tin về chiến dịch có thể giúp mở rộng phạm vi điều tra, tìm dấu hiệu liên quan trên hệ thống khác và xác định khả năng dữ liệu đã bị truy cập hoặc đưa ra ngoài.

### 10.4. Quản lý tài sản và kiến trúc

Khi intelligence chỉ ra kỹ thuật nhắm vào một công nghệ hoặc mô hình kiến trúc, chủ sở hữu có thể rà soát danh mục tài sản, phiên bản, cấu hình và phụ thuộc. Kết quả giúp xác định tài sản cần kiểm tra hoặc thay đổi thiết kế.

### 10.5. Quản lý rủi ro và governance

Chức năng GRC có thể sử dụng intelligence để:

- Cập nhật sổ đăng ký rủi ro và kịch bản.
- Đánh giá lại likelihood khi bối cảnh đe dọa thay đổi.
- Trình bày rủi ro mới hoặc rủi ro vượt khẩu vị.
- Đề xuất ưu tiên đầu tư và phương án ứng phó.
- Theo dõi quyết định và rủi ro còn lại.
- Báo cáo xu hướng cho lãnh đạo và ủy ban rủi ro.

## 11. Chia sẻ intelligence và bảo vệ thông tin

Chia sẻ thông tin giúp các tổ chức phát hiện mối đe dọa rộng hơn, nhưng có thể tạo rủi ro về quyền riêng tư, bí mật kinh doanh, điều tra và hợp đồng.

Trước khi chia sẻ, cần xác định:

- Người nhận và mục đích sử dụng.
- Mức phân loại và giới hạn phân phối.
- Thông tin nào cần được ẩn danh hoặc loại bỏ.
- Có dữ liệu cá nhân, thông tin khách hàng hoặc bí mật điều tra không?
- Có quyền chia sẻ theo hợp đồng hoặc quy định không?
- Người nhận có được phép chuyển tiếp cho bên khác không?
- Cách cập nhật hoặc thu hồi thông tin sai, hết hiệu lực.

### TLP — Traffic Light Protocol

TLP là quy ước đánh dấu giới hạn chia sẻ thông tin. Tổ chức có thể sử dụng phiên bản TLP hiện hành của FIRST để hướng dẫn cách phân phối:

- **TLP:RED:** chỉ dành cho những người nhận được chỉ định; không chia sẻ tiếp.
- **TLP:AMBER+STRICT:** giới hạn trong tổ chức nhận.
- **TLP:AMBER:** chia sẻ trong phạm vi cần thiết theo điều kiện của quy tắc.
- **TLP:GREEN:** có thể chia sẻ trong cộng đồng phù hợp, không công khai rộng rãi.
- **TLP:CLEAR:** có thể phân phối công khai theo điều kiện của quy ước.

TLP không thay thế phân loại thông tin nội bộ, điều khoản hợp đồng hoặc nghĩa vụ pháp lý. Người nhận cần tôn trọng cả nhãn TLP và các giới hạn khác áp dụng cho dữ liệu.

### Chia sẻ có trách nhiệm

Một bản chia sẻ nên có:

- Tóm tắt sự kiện và lý do chia sẻ.
- Nguồn, thời điểm và mức tin cậy.
- TTP hoặc IOC liên quan.
- Phạm vi, mức độ ảnh hưởng và hành động đề nghị.
- Nhãn phân phối và điều kiện sử dụng.
- Đầu mối liên hệ để xác minh hoặc cập nhật.

Không chia sẻ dữ liệu nhạy cảm vượt quá mục đích cần thiết. Khi cần thông báo cho đối tác hoặc cơ quan có thẩm quyền, thực hiện theo quy trình được tổ chức phê duyệt.

## 12. Định dạng và chuẩn trao đổi intelligence

Khi cần tự động hóa chia sẻ, tổ chức có thể sử dụng các chuẩn và định dạng phổ biến:

- **STIX (Structured Threat Information Expression):** mô hình biểu diễn thông tin về mối đe dọa theo cấu trúc, gồm các đối tượng như indicator, malware, threat actor, campaign, relationship và report.
- **TAXII (Trusted Automated Exchange of Intelligence Information):** giao thức hỗ trợ trao đổi thông tin threat intelligence theo cách tự động giữa các hệ thống.
- **MISP:** nền tảng chia sẻ, lưu trữ và cộng tác về threat intelligence, hỗ trợ biểu diễn và trao đổi sự kiện/chỉ báo.
- **CSV hoặc JSON:** định dạng đơn giản cho dữ liệu có cấu trúc, nhưng cần có từ điển trường, phiên bản và quy tắc xác minh.

Chuẩn hóa giúp tích hợp nhưng không bảo đảm dữ liệu chính xác. Cần kiểm tra nguồn, thời điểm, mức tin cậy, quan hệ giữa đối tượng và quyền chia sẻ trước khi đưa dữ liệu vào hệ thống tự động.

## 13. Quản trị chương trình threat intelligence

Một chương trình threat intelligence cần có mục tiêu, chủ sở hữu, quy trình, nguồn lực và cách đo giá trị.

### 13.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| CISO hoặc lãnh đạo an toàn thông tin | Xác định định hướng, ưu tiên và cách sử dụng intelligence trong chương trình bảo mật |
| Threat intelligence analyst | Thu thập, xác minh, phân tích, viết báo cáo và nêu mức tin cậy |
| SOC | Sử dụng intelligence để làm giàu cảnh báo, phát hiện và ưu tiên điều tra |
| Incident response | Đối chiếu intelligence với bằng chứng sự cố và cập nhật phát hiện |
| Threat hunter | Chuyển TTP và giả thuyết thành hoạt động tìm kiếm trong môi trường |
| Vulnerability management | Kết hợp thông tin khai thác với tài sản và điểm yếu để ưu tiên xử lý |
| Chủ sở hữu tài sản/dịch vụ | Xác nhận mức liên quan, phơi nhiễm và hành động trong phạm vi |
| Chức năng GRC/quản lý rủi ro | Liên kết intelligence với kịch bản, đánh giá, khẩu vị và báo cáo rủi ro |
| Pháp chế/tuân thủ/quyền riêng tư | Tư vấn giới hạn thu thập, lưu trữ và chia sẻ |
| Kiểm toán nội bộ | Đánh giá độc lập chương trình và bằng chứng theo phạm vi |

Một nhóm nhỏ có thể kiêm nhiệm nhiều vai trò, nhưng cần xác định ai chịu trách nhiệm phân tích, ai quyết định hành động và ai theo dõi hiệu quả.

### 13.2. Chính sách và quy trình

Chương trình nên có quy định về:

- Mục tiêu, phạm vi và đối tượng sử dụng intelligence.
- Yêu cầu intelligence và cơ chế ưu tiên.
- Nguồn được phép sử dụng và quy tắc đánh giá nguồn.
- Thu thập, lưu trữ, xử lý và bảo vệ dữ liệu.
- Phương pháp phân tích, mức tin cậy và cách ghi giả định.
- Phân phối, phân loại và chia sẻ bên ngoài.
- Tích hợp vào SOC, IR, vulnerability management và GRC.
- Phản hồi, đo lường và cải tiến.
- Quản lý nhà cung cấp intelligence và chất lượng dịch vụ.

### 13.3. Quản lý nhà cung cấp intelligence

Khi mua dịch vụ, tổ chức cần đánh giá phạm vi bao phủ, phương pháp, nguồn dữ liệu, thời gian cập nhật, độ chính xác, khả năng tích hợp, quyền sử dụng, hỗ trợ và chi phí. Hợp đồng nên nêu rõ mức dịch vụ, quyền chia sẻ, xử lý dữ liệu, thông báo thay đổi và cách chấm dứt.

Không nên đánh giá nhà cung cấp chỉ bằng số lượng IOC. Nhiều chỉ báo không liên quan hoặc hết hiệu lực có thể làm tăng nhiễu và chi phí xử lý.

## 14. Đo lường hiệu quả threat intelligence

Đo lường cần phản ánh intelligence có giúp tổ chức đưa ra quyết định và giảm thời gian hoặc mức độ phơi nhiễm hay không. Một số chỉ số tham khảo:

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
| --- | --- | --- |
| Đáp ứng nhu cầu | Tỷ lệ intelligence requirement được trả lời đúng thời hạn | Đánh giá khả năng đáp ứng người sử dụng |
| Tính liên quan | Tỷ lệ báo cáo được chủ sở hữu xác nhận có liên quan đến tài sản/ngành | Theo dõi mức phù hợp của nguồn và phạm vi |
| Chất lượng IOC | Tỷ lệ IOC còn hiệu lực và được xác minh khi tích hợp | Giảm nhiễu do chỉ báo lỗi thời |
| Tác động phát hiện | Số quy tắc hoặc truy vấn được cải thiện dựa trên TTP có liên quan | Đánh giá chuyển đổi intelligence thành năng lực |
| Hỗ trợ ứng phó | Thời gian tìm được bối cảnh và kỹ thuật liên quan trong điều tra | Theo dõi giá trị trong xử lý sự cố |
| Quản lý lỗ hổng | Tỷ lệ tài sản phơi nhiễm được rà soát khi có cảnh báo khai thác | Đánh giá mức sử dụng intelligence để ưu tiên |
| Quản trị rủi ro | Số kịch bản rủi ro được cập nhật hoặc hành động được kích hoạt từ intelligence | Liên kết intelligence với quyết định GRC |
| Chất lượng nguồn | Tỷ lệ nguồn được đánh giá, cập nhật và có thể truy xuất | Đánh giá quản trị nguồn |
| Phản hồi | Tỷ lệ báo cáo có phản hồi và hành động theo dõi | Đo vòng phản hồi |

Không nên chỉ đếm số báo cáo, IOC hoặc cảnh báo được tạo. Chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, chủ sở hữu, tần suất và mục tiêu. Cần xem cả chất lượng và tác động đến quyết định.

## 15. Bằng chứng phục vụ quản trị và kiểm toán

Tổ chức cần lưu hồ sơ đủ để chứng minh intelligence được thu thập, phân tích, sử dụng và chia sẻ có kiểm soát:

- Danh sách intelligence requirements và mức ưu tiên.
- Danh mục nguồn, đánh giá độ tin cậy và điều khoản sử dụng.
- Hồ sơ thu thập, thời điểm, phương pháp và phạm vi.
- Báo cáo phân tích có dữ kiện, suy luận, giả định và mức tự tin.
- Danh sách IOC/TTP kèm nguồn, thời điểm và thời hạn.
- Bằng chứng đối chiếu với tài sản, công nghệ và dịch vụ nội bộ.
- Hồ sơ chuyển intelligence thành kịch bản rủi ro.
- Quyết định cập nhật kiểm soát, ưu tiên lỗ hổng hoặc ứng phó.
- Bằng chứng phân phối, nhãn TLP và quyền chia sẻ.
- Phản hồi người sử dụng và kết quả hành động.
- Báo cáo chất lượng, chỉ số và đánh giá nhà cung cấp.
- Lịch sử cập nhật, thu hồi hoặc đánh dấu IOC hết hiệu lực.

Hồ sơ cần có chủ sở hữu, phiên bản, thời điểm và quyền truy cập. Một IOC được đưa vào firewall cần liên kết được với nguồn và lý do áp dụng; khi IOC hết hiệu lực, tổ chức cần có cơ chế rà soát và gỡ bỏ để tránh ảnh hưởng dịch vụ hợp pháp.

## 16. Tình huống thực tế: đánh giá chiến dịch nhắm vào ngành dịch vụ

Một nguồn intelligence có uy tín công bố chiến dịch lừa đảo nhắm vào doanh nghiệp dịch vụ. Kẻ tấn công giả mạo thông báo chia sẻ tài liệu, lấy thông tin xác thực, sau đó lạm dụng tài khoản hợp lệ để truy cập email và kho dữ liệu.

**Bước 1 — Xác định yêu cầu.** CISO yêu cầu đánh giá mức liên quan của chiến dịch với tổ chức, xác định tài sản phơi nhiễm và hành động cần thực hiện trong 48 giờ.

**Bước 2 — Thu thập.** Nhóm phân tích lấy báo cáo nguồn, IOC, TTP và thông tin về mục tiêu, đồng thời thu thập danh mục cổng email, dịch vụ cộng tác, tài khoản và dữ liệu nội bộ.

**Bước 3 — Xử lý.** IOC được chuẩn hóa, kiểm tra trùng lặp, ghi thời điểm và nguồn. Các kỹ thuật được ánh xạ với ATT&CK; các nhận định về tác nhân được đánh dấu mức tin cậy riêng.

**Bước 4 — Phân tích mức liên quan.** Tổ chức xác nhận đang sử dụng cùng nền tảng cộng tác và có nhóm người dùng thường xuyên nhận tài liệu từ bên ngoài. Một số tài khoản chưa hoàn tất xác thực mạnh.

**Bước 5 — Chuyển thành kịch bản rủi ro.** Do người dùng có thể bị lừa cung cấp thông tin xác thực và một số tài khoản chưa được bảo vệ đầy đủ, tác nhân có thể chiếm quyền truy cập dịch vụ cộng tác, đọc dữ liệu và gửi email giả mạo tiếp theo, dẫn đến lộ thông tin và gian lận.

**Bước 6 — Hành động.** SOC kiểm tra đăng nhập và IOC; nhóm IAM rà soát MFA và phiên đăng nhập; bộ phận email tăng cường phát hiện; chủ sở hữu dữ liệu xác nhận phạm vi chia sẻ; nhóm GRC cập nhật kịch bản và chủ sở hữu rủi ro.

**Bước 7 — Theo dõi.** Kết quả hunting, tài khoản bị ảnh hưởng, phát hiện và hành động được ghi nhận. Nếu có dấu hiệu xâm nhập, tổ chức chuyển sang quy trình ứng phó sự cố. Nếu không có dấu hiệu, vẫn lưu bằng chứng kiểm tra và cập nhật trạng thái rủi ro.

**Bước 8 — Phản hồi intelligence.** Nhóm phân tích ghi nhận kỹ thuật nào phù hợp, IOC nào không liên quan, nguồn nào hữu ích và câu hỏi nào cần theo dõi tiếp.

Tình huống cho thấy intelligence không tự động chứng minh tổ chức đang bị tấn công. Nó cung cấp giả thuyết có căn cứ để tổ chức kiểm tra tài sản và kiểm soát, sau đó quyết định dựa trên bằng chứng nội bộ.

## 17. Những sai lầm thường gặp

- **Đồng nhất IOC với threat intelligence.** Một danh sách IP hoặc hash thiếu ngữ cảnh và hành động chưa tạo thành phân tích hữu ích.
- **Thu thập quá nhiều nguồn.** Dữ liệu lớn nhưng không gắn với câu hỏi và tài sản khiến nhóm phân tích quá tải.
- **Không xác định người sử dụng.** Báo cáo không phục vụ quyết định cụ thể thường ít được hành động.
- **Tin tuyệt đối vào một nguồn.** Nguồn có thể sai, lỗi thời hoặc có thiên lệch; cần xác minh và đối chiếu.
- **Nhầm độ tin cậy nguồn với độ tự tin kết luận.** Nguồn tốt không bảo đảm mọi suy luận đều đúng.
- **Quy kết tác nhân quá sớm.** Công cụ hoặc kỹ thuật giống nhau không chứng minh cùng một nhóm đứng sau.
- **Dùng IOC hết hạn.** Chặn chỉ báo cũ có thể gây gián đoạn dịch vụ hợp pháp hoặc bỏ sót hạ tầng mới.
- **Chỉ tập trung vào chỉ báo kỹ thuật.** TTP và hành vi thường bền vững hơn IOC riêng lẻ.
- **Không đối chiếu với tài sản nội bộ.** Mối đe dọa có thể không liên quan đến công nghệ tổ chức sử dụng.
- **Không chuyển intelligence thành kịch bản rủi ro.** Thông tin không được gắn với tài sản, hậu quả, chủ sở hữu và kiểm soát.
- **Tự động hóa mà thiếu kiểm tra.** IOC sai hoặc độ tin cậy thấp có thể gây tác động ngoài dự kiến.
- **Chia sẻ vượt quyền.** Báo cáo có thể chứa dữ liệu cá nhân, bí mật điều tra hoặc thông tin bị giới hạn hợp đồng.
- **Không thu nhận phản hồi.** Nhóm phân tích không biết intelligence đã được dùng hay có giá trị ra sao.

## 18. Tự kiểm tra chương trình threat intelligence

Khi đánh giá cách tổ chức sử dụng threat intelligence, hãy tự hỏi:

1. Intelligence có xuất phát từ yêu cầu và quyết định cụ thể không?
2. Người sử dụng, phạm vi tài sản và thời hạn có được xác định không?
3. Nguồn có được đánh giá về xuất xứ, phương pháp, độ mới và quyền sử dụng không?
4. Dữ liệu có được chuẩn hóa, loại trùng và gắn nguồn/thời điểm không?
5. Báo cáo có phân biệt dữ kiện, suy luận, giả định và mức tự tin không?
6. IOC có ngữ cảnh, thời hạn và quy tắc xác minh trước khi tự động chặn không?
7. TTP có được ánh xạ và chuyển thành câu hỏi kiểm soát hoặc hunting không?
8. Intelligence có được đối chiếu với danh mục tài sản và công nghệ nội bộ không?
9. Kết quả có được chuyển thành kịch bản rủi ro và giao chủ sở hữu không?
10. Có quy trình chia sẻ, phân loại và bảo vệ thông tin phù hợp không?
11. Có phản hồi về hành động và hiệu quả sử dụng intelligence không?
12. Có bằng chứng để truy xuất nguồn, phân tích, quyết định và kết quả không?

Nếu chưa thể trả lời rõ, cần xác định khoảng trống về yêu cầu, nguồn, năng lực phân tích, quyền chia sẻ hoặc trách nhiệm thực hiện trước khi mở rộng chương trình.

## Kết luận

Threat intelligence biến dữ liệu về tác nhân, chiến dịch, kỹ thuật và chỉ báo thành hiểu biết có ngữ cảnh để hỗ trợ quyết định. Một chương trình hiệu quả cần bắt đầu từ yêu cầu cụ thể, lựa chọn nguồn phù hợp, xử lý và xác minh dữ liệu, phân tích mức độ liên quan, phổ biến đúng đối tượng và thu nhận phản hồi.

Trong nhận diện rủi ro, intelligence cần được đối chiếu với tài sản, công nghệ, dữ liệu, điểm yếu và kiểm soát của tổ chức để hình thành kịch bản có thể đánh giá. Khi nguồn, mức tin cậy, giả định, hành động và bằng chứng được ghi nhận rõ, tổ chức có thể ưu tiên ứng phó theo bối cảnh, cập nhật rủi ro còn lại và giải trình quyết định với lãnh đạo cũng như kiểm toán.
