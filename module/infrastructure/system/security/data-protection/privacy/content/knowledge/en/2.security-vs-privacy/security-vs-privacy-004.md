# Tại sao bảo mật tốt chưa đủ để bảo vệ privacy

> **Chương:** Bảo mật và quyền riêng tư  
> **Phạm vi học tập:** Bảo vệ dữ liệu cá nhân trong suốt vòng đời xử lý, với trọng tâm phân biệt các biện pháp an toàn thông tin và những yêu cầu riêng của quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **security (an toàn/bảo mật thông tin)** với **privacy (quyền riêng tư và bảo vệ dữ liệu cá nhân)** bằng câu hỏi, mục tiêu và ví dụ cụ thể.
2. Giải thích vì sao mã hóa, xác thực đa yếu tố, phân quyền, giám sát và kiểm thử bảo mật tuy cần thiết nhưng **không tự chứng minh việc thu thập, sử dụng, chia sẻ dữ liệu là phù hợp**.
3. Nhận diện các rủi ro quyền riêng tư ngay cả khi không có tấn công hay rò rỉ dữ liệu: thu thập quá mức, dùng sai mục đích, theo dõi quá sâu, thiếu minh bạch, chia sẻ không phù hợp và lưu giữ quá lâu.
4. Áp dụng **Privacy by Design**, **Privacy by Default** và các câu hỏi về vòng đời dữ liệu vào thiết kế một tính năng phần mềm.
5. Biết cách phối hợp giữa Product, Engineering, Security và Privacy/Legal trong đánh giá tác động quyền riêng tư và thực hiện quyền của chủ thể dữ liệu.

## 1. Tình huống mở đầu: hệ thống an toàn nhưng người dùng vẫn bị xâm phạm quyền riêng tư

Một nền tảng học trực tuyến triển khai:

- HTTPS/TLS cho mọi kết nối và mã hóa dữ liệu lưu trữ.
- Đăng nhập đa yếu tố cho quản trị viên; API kiểm tra quyền theo từng tài khoản.
- Nhật ký truy cập, cảnh báo bất thường, kiểm thử xâm nhập định kỳ.
- Hạ tầng sao lưu và phục hồi đã được thử nghiệm.

Không có dấu hiệu bị tấn công hoặc lộ cơ sở dữ liệu. Tuy nhiên, đội sản phẩm âm thầm thu thập từng lượt mở bài học, thời điểm đăng nhập, IP, thông tin thiết bị, nội dung tìm kiếm; ghép chúng thành hồ sơ “khả năng bỏ học”; chuyển hồ sơ cho một đối tác tiếp thị; và lưu vô thời hạn. Người học không biết quy mô theo dõi, không được giải thích rõ mục đích và không có kênh thuận tiện để kiểm soát dữ liệu.

**Điều gì đã sai?** Các biện pháp security có thể đang hoạt động đúng, nhưng việc xử lý dữ liệu vẫn gây ảnh hưởng quyền riêng tư. Người dùng bị quan sát, suy luận và chia sẻ thông tin vượt quá kỳ vọng hoặc phạm vi phù hợp. Không cần có hacker thì rủi ro này mới xuất hiện.

Đó là luận điểm xuyên suốt bài học:

> **Security giúp ngăn dữ liệu bị truy cập, thay đổi hoặc thất thoát trái phép. Privacy còn quyết định dữ liệu nào được phép thu thập, cho mục đích gì, ai được sử dụng, trong bao lâu và cá nhân có thể thực hiện quyền gì.**

Một hệ thống chỉ chú trọng bảo mật có thể bảo vệ rất chặt **một hoạt động xử lý vốn đã không phù hợp**. Ngược lại, một mục đích xử lý hợp lệ cũng không miễn trừ nghĩa vụ bảo vệ dữ liệu trước tấn công và truy cập sai quyền. Hai lĩnh vực hỗ trợ nhau nhưng không thể thay thế nhau.

## 2. Security và privacy trả lời những câu hỏi khác nhau

### 2.1. Security nhìn vào cách dữ liệu được bảo vệ

Các mục tiêu thường được diễn đạt theo bộ ba **CIA**:

- **Confidentiality – Tính bí mật:** người không được phép không thể đọc dữ liệu.
- **Integrity – Tính toàn vẹn:** dữ liệu không bị sửa hoặc phá hỏng trái phép.
- **Availability – Tính sẵn sàng:** người và dịch vụ hợp lệ có thể truy cập khi cần.

Để đạt các mục tiêu này, kỹ sư áp dụng xác thực, phân quyền, mã hóa, quản lý khóa, bảo vệ API, phân vùng mạng, theo dõi sự kiện, sao lưu, phát hiện xâm nhập và xử lý lỗ hổng.

Câu hỏi điển hình của security là: **“Tác nhân này có được phép truy cập tài nguyên này bằng cách này không, và hệ thống có chống được các mối đe dọa kỹ thuật không?”**

### 2.2. Privacy nhìn vào tính phù hợp của toàn bộ hoạt động xử lý

Privacy đặt thêm những câu hỏi trước và sau thời điểm truy cập:

- **Có nên thu thập dữ liệu này không?** Có thể đạt mục tiêu với ít dữ liệu hơn không?
- **Vì sao xử lý?** Mục đích cụ thể, cần thiết và căn cứ xử lý hợp lệ là gì?
- **Người có dữ liệu được biết gì?** Thông báo có rõ, đúng lúc và đúng thực tế không?
- **Ai dùng và chia sẻ cho ai?** Có vượt mục đích đã xác định không?
- **Tồn tại bao lâu?** Có điều kiện dừng lưu và xóa được các bản sao không?
- **Cá nhân có thể thực hiện quyền gì?** Truy cập, sửa, xóa, phản đối/hạn chế xử lý, rút lại sự đồng ý hoặc các quyền khác khi áp dụng ra sao?
- **Nếu dùng dữ liệu để suy luận, phân loại hoặc ra quyết định**, hậu quả có hợp lý, minh bạch và được kiểm soát không?

Các yêu cầu pháp lý cụ thể về căn cứ xử lý, sự đồng ý, quyền của chủ thể dữ liệu, thời hạn phản hồi và chuyển dữ liệu qua biên giới phụ thuộc khu vực pháp lý, loại dữ liệu và vai trò của tổ chức. Ví dụ trong bài là nguyên tắc thiết kế; khi triển khai phải đối chiếu pháp luật áp dụng và chính sách đã được phê duyệt.

### 2.3. Bảng đối chiếu

| Góc nhìn | Security | Privacy |
| --- | --- | --- |
| Mục tiêu trung tâm | Bảo vệ tài sản, dữ liệu và dịch vụ khỏi truy cập, thay đổi hoặc gián đoạn trái phép | Bảo đảm việc xử lý dữ liệu cá nhân phù hợp, có giới hạn và tôn trọng quyền của cá nhân |
| Câu hỏi khởi đầu | “Ai có thể truy cập và làm gì?” | “Vì sao dữ liệu này cần tồn tại trong hệ thống?” |
| Đối tượng đánh giá | Tài sản, tài khoản, điểm yếu, mối đe dọa, quyền truy cập | Chủ thể dữ liệu, mục đích, bối cảnh sử dụng, kỳ vọng, tác động và vòng đời dữ liệu |
| Điều khiển thường gặp | MFA, TLS, mã hóa, RBAC/ABAC, audit log, sao lưu | Giới hạn mục đích, tối thiểu hóa, thông báo, kiểm soát chia sẻ, thời hạn lưu, thực hiện quyền |
| Một dấu hiệu thất bại | Tài khoản A đọc trái phép dữ liệu của B | Đội có quyền truy cập lại phân tích dữ liệu của B cho mục đích không phù hợp |
| Câu hỏi khi đánh giá kết quả | “Có ngăn được sự cố hoặc truy cập sai không?” | “Toàn bộ hành vi xử lý có chính đáng, tương xứng, giải trình được không?” |

Security là một **thành phần thiết yếu** của bảo vệ quyền riêng tư; privacy bao trùm cả những quyết định về chính sách, sản phẩm, nghiệp vụ và tác động lên con người mà công cụ an ninh mạng không thể tự trả lời.

## 3. Vì sao “không bị hack” vẫn chưa đủ?

### 3.1. Thu thập quá mức ngay từ đầu

Giả sử một biểu mẫu đăng ký khóa học yêu cầu họ tên, email, ngày sinh đầy đủ, địa chỉ nhà, số điện thoại và vị trí GPS. Nhóm kỹ thuật đã mã hóa mọi trường và chặn các truy cập trái phép. Nhưng nếu trải nghiệm học cơ bản chỉ cần email và tên hiển thị, các trường còn lại tạo rủi ro quyền riêng tư không cần thiết.

Khi thu thập thêm một trường, tổ chức cũng tạo thêm trách nhiệm: giải thích mục đích, kiểm soát sử dụng, cấp quyền, xử lý yêu cầu của cá nhân, giới hạn lưu giữ và giảm hậu quả nếu có sự cố.

**Giảm dữ liệu là kiểm soát phòng ngừa cả về privacy lẫn security.** Dữ liệu không thu thập thì không cần bảo vệ trong kho của tổ chức, không thể bị nhân viên dùng sai mục đích từ kho đó và không cần tìm để xóa về sau.

### 3.2. Dùng đúng quyền kỹ thuật nhưng sai mục đích

Nhân viên bộ phận phân tích có quyền đọc một tập dữ liệu học tập. Hệ thống phân quyền cho phép họ chạy truy vấn; không có đăng nhập trái phép. Họ kết hợp điểm số, hoạt động và lịch truy cập để lập danh sách người “kém tập trung” gửi cho bộ phận tuyển dụng hoặc đối tác quảng cáo.

Vấn đề nằm ở **mục đích sử dụng, phạm vi cho phép và tác động**, không đơn thuần ở lỗ hổng phân quyền. Cần kiểm soát ai được dùng dữ liệu cho **tác vụ, mục đích và bối cảnh** nào, thay vì chỉ kiểm tra vai trò có quyền xem bảng.

### 3.3. Mã hóa rất tốt nhưng thiếu minh bạch

Một ứng dụng thu thập dữ liệu hành vi thông qua SDK bên thứ ba và mã hóa toàn bộ đường truyền. Điều đó bảo vệ dữ liệu trong quá trình gửi, nhưng không cho biết người dùng đã được thông báo rõ về SDK, loại dữ liệu, bên nhận, mục đích hoặc cách thực hiện lựa chọn hay chưa.

**TLS không thay thế thông báo quyền riêng tư.** Mã hóa cũng không chứng minh bên nhận có quyền sử dụng dữ liệu cho mọi mục đích của họ.

### 3.4. Không thất thoát nhưng lưu giữ vô thời hạn

Hệ thống giữ mọi IP, nhật ký truy cập và dữ liệu định danh nhiều năm chỉ vì “biết đâu cần đối soát”. Cơ sở dữ liệu được phân quyền và sao lưu cẩn thận nhưng không có thời hạn, chủ sở hữu hoặc tác vụ dọn dẹp.

Rủi ro tăng theo thời gian vì số bản sao và người được cấp quyền có thể thay đổi; dữ liệu cũ dễ bị dùng cho mục đích mới mà cá nhân không lường trước. Chính sách giữ dữ liệu cần dựa trên mục đích và nghĩa vụ thực tế, có thời điểm/điều kiện kết thúc và ngoại lệ hợp lệ.

### 3.5. Có log để bảo mật nhưng log trở thành kho dữ liệu cá nhân

Security cần nhật ký để phát hiện hành vi bất thường. Tuy nhiên, nếu middleware ghi **toàn bộ request body**, mật khẩu, token, câu trả lời riêng tư, nội dung tin nhắn hoặc dữ liệu nhạy cảm có thể đi vào log. Một hệ thống log được bảo vệ tốt vẫn thu thập nhiều dữ liệu hơn mục đích giám sát đòi hỏi.

Cách xử lý là thiết kế sự kiện giám sát tối thiểu, lọc/che dữ liệu nhạy cảm, phân quyền log và đặt hạn lưu, đồng thời giữ đủ thông tin cần cho điều tra.

### 3.6. Phân tích và suy luận gây hại dù dữ liệu thô không lộ

Mô hình có thể suy ra trạng thái cá nhân, sở thích hoặc nguy cơ từ lịch sử sử dụng. Dữ liệu gốc an toàn không có nghĩa việc gắn nhãn hoặc dùng điểm dự đoán là phù hợp. Rủi ro có thể là phân biệt đối xử, ra quyết định thiếu căn cứ, giám sát quá mức hoặc không có cơ chế sửa thông tin sai.

Bảo vệ privacy phải xem xét **dữ liệu suy luận**, người có thể nhìn thấy kết quả, lý do sử dụng, độ chính xác, khả năng phản hồi và thời gian giữ.

## 4. Ma trận: hệ thống có thể vừa an toàn vừa xâm phạm quyền riêng tư

| | **Xử lý phù hợp về privacy** | **Xử lý không phù hợp về privacy** |
| --- | --- | --- |
| **Security mạnh** | Dữ liệu tối thiểu, đúng mục đích, có thông báo và quyền; được bảo vệ kỹ thuật đầy đủ. **Đích cần hướng tới.** | Không bị tấn công nhưng theo dõi quá mức, chia sẻ sai mục đích hoặc giữ vô hạn. **Security không bù được lỗi privacy.** |
| **Security yếu** | Mục đích thu thập có thể hợp lệ, nhưng dữ liệu dễ bị đọc/sửa/lộ. **Vẫn là rủi ro nghiêm trọng.** | Thu thập quá mức và thiếu bảo vệ, tạo rủi ro ở cả hai phía. **Cần xử lý đồng thời.** |

Một hành vi có thể vi phạm cả hai lĩnh vực, nhưng cũng có thể chỉ bộc lộ rõ dưới góc nhìn privacy. Không nên đánh đồng đánh giá xâm nhập thành công với đánh giá quyền riêng tư đã hoàn tất.

### Hai luồng đánh giá khác nhau nhưng cần gặp nhau

~~~mermaid
flowchart TD
    F["Tính năng muốn xử lý dữ liệu cá nhân"] --> S["Đánh giá Security"]
    F --> P["Đánh giá Privacy"]
    S --> S1["Mối đe dọa, xác thực, phân quyền,<br/>mã hóa, giám sát, phục hồi"]
    P --> P1["Mục đích, tính cần thiết, căn cứ,<br/>minh bạch, quyền, thời hạn, chia sẻ"]
    S1 --> G{"Đã kiểm soát được<br/>các rủi ro còn lại?"}
    P1 --> G
    G -->|Chưa| R["Sửa thiết kế hoặc giảm phạm vi"]
    R --> F
    G -->|Có| D["Quyết định triển khai có căn cứ<br/>và theo dõi vận hành"]
~~~

Sơ đồ nhấn mạnh hai hướng đánh giá độc lập về câu hỏi, nhưng phải được đưa vào **một quyết định sản phẩm có trách nhiệm**.

## 5. Khác biệt ở cấp kiến trúc: “được truy cập” chưa đồng nghĩa “được xử lý”

Trong hệ thống phân quyền kiểu RBAC, một dịch vụ có thể có quyền đọc bảng `learner_events` để phục vụ nhiều tính năng. Kiểm tra `role=analyst` chỉ trả lời dịch vụ này có quyền về mặt hệ thống hay không. Nó chưa trả lời sự kiện đọc dữ liệu có phù hợp với mục đích đang thực hiện hay không.

Cần bổ sung kiểm soát theo **mục đích** trong kiến trúc và nghiệp vụ, ví dụ:

- Tách dữ liệu dùng để vận hành khóa học khỏi dữ liệu dùng cho tiếp thị hoặc phân tích tùy chọn.
- Tách tài khoản dịch vụ và phạm vi dữ liệu theo mục đích, dùng quyền tối thiểu.
- Không xuất mọi trường của đối tượng người dùng chỉ vì một màn hình có quyền truy cập.
- Duy trì dấu vết về mục đích thu thập và điều kiện sử dụng của mỗi tập dữ liệu.
- Tự động áp dụng lựa chọn hợp lệ của người dùng cho luồng xử lý liên quan, khi căn cứ xử lý yêu cầu.
- Kiểm tra bên nhận và hợp đồng/điều kiện trước khi bật SDK hay truyền dữ liệu.

Ví dụ về **hợp đồng dữ liệu** (mẫu tài liệu, không phải cấu hình có thể dùng nguyên trạng):

~~~yaml
data_asset: learner_progress
data_subject: learner
primary_purpose: resume_learning_and_show_completion
required_fields:
  - learner_id
  - course_id
  - completion_state
optional_fields: []
authorized_consumers:
  - learning_service
  - learner_self_service
marketing_use: requires_separate_assessment
data_sharing: none_by_default
retention_policy: approved_policy_for_learning_progress
deletion_workflow: learner_data_request_workflow
accountable_owner: learning_product_owner
~~~

Tài liệu này hữu ích khi security xác định quyền tối thiểu, product xác nhận mục đích và đội quyền riêng tư kiểm tra tính phù hợp. Trong triển khai thực tế, một “cờ đồng ý” chung cho mọi dữ liệu là không đủ: **căn cứ xử lý có thể khác nhau theo mục đích** và không phải mọi hoạt động đều dựa vào sự đồng ý.

## 6. Privacy là vấn đề của toàn bộ vòng đời dữ liệu

Một công cụ bảo mật thường kiểm soát dữ liệu **khi dữ liệu đã có trong hệ thống**. Quyền riêng tư phải được xem xét từ quyết định tạo dữ liệu, chuyển qua bên thứ ba đến lúc không được giữ nữa.

| Giai đoạn | Security kiểm soát chủ yếu | Câu hỏi privacy cần thêm |
| --- | --- | --- |
| Thiết kế và xác định mục đích | Mối đe dọa, biên tin cậy, kiến trúc bảo vệ | Có cần xử lý dữ liệu cá nhân không? Mục đích và căn cứ là gì? |
| Thu thập | Kênh truyền, xác thực và kiểm tra đầu vào | Thu thập vừa đủ chưa? Thông báo và lựa chọn có phù hợp không? |
| Lưu trữ | Mã hóa, phân quyền, sao lưu, độ bền | Dữ liệu sẽ tồn tại bao lâu? Có thể tách dữ liệu hoặc giảm khả năng liên kết không? |
| Sử dụng/phân tích | Kiểm soát truy cập, audit, chống lạm dụng quyền | Có dùng vượt mục đích? Kết quả suy luận có ảnh hưởng bất lợi đến cá nhân không? |
| Chia sẻ | Bảo mật kết nối, quản lý API key, kiểm soát đối tác | Bên nhận được dùng trường nào, mục đích gì, có nghĩa vụ và điều kiện phù hợp không? |
| Thực hiện quyền | Xác minh yêu cầu, chống truy cập sai tài khoản | Cá nhân có truy cập/sửa/xóa/kiểm soát các hoạt động xử lý được áp dụng không? |
| Lưu giữ và xóa | Xóa an toàn, kiểm soát bản sao lưu | Thời hạn và ngoại lệ là gì? Đã xử lý cả cache, analytics, search và bên nhận chưa? |

Sơ đồ vòng đời minh họa:

~~~mermaid
flowchart LR
    A["Mục đích và căn cứ xử lý"] --> B["Thu thập tối thiểu"]
    B --> C["Lưu trữ và bảo vệ"]
    C --> D["Sử dụng đúng phạm vi"]
    D --> E["Chia sẻ được kiểm soát"]
    D --> F["Hết mục đích / hết thời hạn giữ"]
    E --> F
    F --> G["Xóa hoặc ẩn danh phù hợp"]
    H["Quyền của chủ thể dữ liệu"] -.-> C
    H -.-> D
    H -.-> E
    H -.-> G
~~~

Không có cách chứng minh bảo vệ privacy chỉ bằng bảng kiểm “TLS đang bật, dữ liệu đã mã hóa”. Bảng kiểm đó chỉ bao phủ **một phần** của vòng đời trên.

## 7. Phân tích một tình huống: tính năng “gợi ý bài học thông minh”

Đội sản phẩm muốn gợi ý các bài học phù hợp với từng học viên. Hai phương án đều có khả năng triển khai bằng hệ thống có xác thực, mã hóa và phân quyền tốt.

**Phương án A: thu càng nhiều càng tốt**

SDK ghi từng màn hình mở, IP chi tiết, dấu vân tay thiết bị, lịch sử tìm kiếm, thời gian xem, các lựa chọn học tập. Dữ liệu được gửi nguyên dạng cho nhà cung cấp phân tích và giữ lâu dài để huấn luyện nhiều mô hình trong tương lai. Người học chỉ thấy thông báo chung “chúng tôi cải thiện trải nghiệm”.

**Phương án B: chọn dữ liệu theo mục đích**

Hệ thống bắt đầu từ tiến độ học và chủ đề người dùng chủ động quan tâm; thử phương pháp đơn giản trước. Các tín hiệu mới chỉ được bổ sung sau khi xem xét tính cần thiết, căn cứ xử lý và tác động. Dữ liệu phục vụ gợi ý được giới hạn quyền truy cập, có tiêu chí lưu giữ, thông báo đúng thực tế và quy trình xử lý quyền của học viên. Nếu cần bên thứ ba, nhóm đánh giá phạm vi truyền dữ liệu và điều kiện xử lý trước.

| Câu hỏi so sánh | Phương án A | Phương án B |
| --- | --- | --- |
| Có thể bảo vệ bằng TLS/mã hóa? | Có | Có |
| Có thể chống truy cập trái phép? | Có | Có |
| Dữ liệu có tối thiểu cho mục đích không? | Không chứng minh được; nhiều trường vượt nhu cầu ban đầu | Có quy trình kiểm chứng từng trường |
| Mục đích dùng dữ liệu về sau có bị mở rộng? | Rộng, mơ hồ, dễ thay đổi | Đánh giá lại khi mục đích thay đổi |
| Cá nhân có hiểu và kiểm soát việc xử lý phù hợp? | Không rõ | Được thiết kế thành yêu cầu sản phẩm |
| Có thể xóa/giới hạn bản sao đúng quy trình? | Khó do nhiều nơi và giữ lâu dài | Được thiết kế ngay từ đầu |

**Kết luận của tình huống:** một cấu hình security tốt không làm phương án A trở nên phù hợp về privacy. Phương án B vẫn phải triển khai security đầy đủ; chỉ riêng việc giảm dữ liệu không chống được mọi cuộc tấn công.

### Chuyển bài toán thành yêu cầu có thể kiểm tra

Thay vì yêu cầu mơ hồ “phải bảo mật và bảo vệ quyền riêng tư”, hãy viết các tiêu chí chấp nhận:

1. Dịch vụ gợi ý chỉ đọc các trường đã được duyệt cho mục đích gợi ý.
2. SDK phân tích không tự gửi dữ liệu cá nhân chưa được đánh giá; mọi thay đổi nhà cung cấp đều cần review.
3. Người học được thông báo cách dữ liệu học tập được dùng để gợi ý và có cơ chế thực hiện các quyền áp dụng.
4. Hệ thống có chính sách lưu giữ đã phê duyệt, có khả năng xử lý bản sao và các tác vụ xóa thất bại.
5. Security kiểm thử quyền truy cập, logging, mã hóa và khả năng phục hồi trên **đúng luồng dữ liệu đã được đánh giá privacy**.

## 8. Những biện pháp kỹ thuật dễ gây cảm giác “đã đủ”

### 8.1. Mã hóa và băm

**Mã hóa** giảm nguy cơ đọc trộm nhưng bên sở hữu khóa vẫn có thể giải mã và sử dụng. Dữ liệu mã hóa vẫn có thể là dữ liệu cá nhân nếu có thể gắn với cá nhân khi xử lý.

**Băm** cũng không tự làm dữ liệu vô danh. Email băm bằng hàm phổ biến có thể bị đoán và đối chiếu; mã định danh băm vẫn có thể dùng để liên kết hành vi của cùng một người giữa nhiều bảng hoặc nhiều lần truy cập.

**Giả danh hóa** thay định danh trực tiếp bằng mã và giữ thông tin ánh xạ riêng, giúp giảm một số rủi ro. Nếu tổ chức vẫn có thể liên kết trở lại người thật, dữ liệu đó vẫn cần được bảo vệ theo yêu cầu áp dụng.

**Ẩn danh hóa thực sự** đòi hỏi đánh giá khả năng nhận diện lại bằng các phương tiện có thể sử dụng một cách hợp lý, kể cả khi kết hợp với nguồn khác. Việc xóa cột `name` hoặc thay `user_id` không đủ để tự tuyên bố dữ liệu đã vô danh.

### 8.2. Phân quyền

RBAC/ABAC giúp giới hạn ai và điều kiện nào được truy cập. Nhưng nếu bộ phận tiếp thị được cấp quyền đối với dữ liệu học tập mà **không có mục đích phù hợp**, việc truy cập có thể diễn ra đúng cấu hình kỹ thuật trong khi vẫn vi phạm nguyên tắc giới hạn mục đích.

Bởi vậy, quy trình cấp quyền nên yêu cầu **lý do nghiệp vụ, dữ liệu tối thiểu và thời hạn quyền**; kiểm tra lại khi mục đích thay đổi.

### 8.3. Nhật ký kiểm toán

Audit log giúp giải trình và điều tra nhưng bản thân log có thể chứa định danh, hành vi và vị trí. Không ghi mọi thứ mặc định. Chỉ lưu trường cần thiết, hạn chế quyền xem log, bảo vệ bí mật và đặt thời hạn lưu.

### 8.4. Sao lưu

Sao lưu giảm rủi ro mất dữ liệu, nhưng có thể duy trì nhiều bản sao thông tin cá nhân hơn người thiết kế nhìn thấy. Một quy trình xóa cần tính đến chu kỳ hết hạn backup và xử lý lại các yêu cầu xóa nếu dữ liệu được phục hồi; không nên tuyên bố đã xóa khỏi mọi nơi khi chưa có bằng chứng.

### 8.5. Điểm số “đạt chuẩn” security

Một đợt pentest không phát hiện lỗ hổng, hoặc chứng nhận một hệ thống quản lý bảo mật, không thay thế được việc đánh giá mục đích xử lý, căn cứ pháp lý, tính cần thiết, minh bạch và tác động. Đây là **những bằng chứng bổ trợ**, không phải phép chứng minh toàn diện rằng mọi hoạt động xử lý dữ liệu đều phù hợp.

## 9. Privacy by Design biến yêu cầu riêng tư thành hành vi hệ thống

**Privacy by Design** nghĩa là cân nhắc và giảm rủi ro quyền riêng tư khi xác định yêu cầu, thiết kế, code, thử nghiệm và vận hành. **Privacy by Default** nghĩa là ở cấu hình mặc định, hệ thống xử lý lượng dữ liệu và phạm vi cần thiết; các hoạt động bổ sung không tự động bật khi chưa đáp ứng yêu cầu áp dụng.

Có thể dùng trình tự thiết kế sau:

1. **Xác định kết quả sản phẩm:** người dùng được lợi gì, vì sao cần dữ liệu cá nhân?
2. **Kiểm tra phương án ít dữ liệu hơn:** chỉ số tổng hợp, xử lý phía thiết bị hoặc dữ liệu giả có đủ không?
3. **Xác định căn cứ xử lý và thông báo:** mục đích nào dựa trên căn cứ nào, yêu cầu sự đồng ý ở đâu nếu áp dụng?
4. **Lập bản đồ dữ liệu:** nguồn, API, database, log, queue, cache, analytics, SDK, đối tác, backup.
5. **Thiết kế quyền và phạm vi:** ai cần trường nào, được dùng cho mục đích nào, bao lâu?
6. **Thiết kế quyền của chủ thể dữ liệu:** truy cập, sửa, xóa, phản đối/hạn chế hoặc rút lại sự đồng ý theo điều kiện áp dụng.
7. **Lưu giữ và kết thúc xử lý:** điều kiện xóa, ngoại lệ giữ lại, cách kiểm tra hoàn tất và phục hồi backup.
8. **Đánh giá rủi ro còn lại:** khả năng và mức độ ảnh hưởng đến cá nhân; thay đổi thiết kế nếu chưa tương xứng.

### Ví dụ: giảm dữ liệu tại API

Yêu cầu giao diện chỉ cần tên hiển thị và tiến độ học. Cách xuất bản nguyên hồ sơ chứa email, IP gần nhất, lịch sử thanh toán và vai trò nội bộ vừa tăng rủi ro security nếu API bị lạm dụng, vừa vi phạm nguyên tắc tối thiểu hóa khi client không có nhu cầu sử dụng các trường đó.

~~~json
{
  "displayName": "Học viên A",
  "courseProgress": {
    "courseId": "course-17",
    "completedLessons": 5
  }
}
~~~

Payload trên là ví dụ **trả đúng dữ liệu cần thiết cho màn hình**. Backend vẫn phải xác thực và kiểm tra quyền đối với tài khoản/tài nguyên, không tin một `user_id` tùy ý gửi từ client. Tối thiểu hóa payload và kiểm tra quyền server là hai kiểm soát bổ sung cho nhau.

## 10. Quyền của chủ thể dữ liệu: tính năng security không tự cung cấp

Một người đăng nhập được vào tài khoản chưa chắc đã có thể truy cập toàn bộ dữ liệu cá nhân về họ; tính năng “đổi mật khẩu” cũng không phải chức năng “sửa/xóa dữ liệu”.

Tùy pháp luật và bối cảnh áp dụng, cá nhân có thể có quyền được thông tin, truy cập, sửa, xóa, hạn chế/phản đối xử lý, rút lại sự đồng ý hoặc yêu cầu chuyển dữ liệu. Cần có quy trình sản phẩm và vận hành để:

- Cung cấp kênh tiếp nhận phù hợp.
- Xác minh đúng người yêu cầu, tránh lộ dữ liệu khi xử lý quyền.
- Xác định phạm vi dữ liệu và quyền thực sự áp dụng, kiểm tra ngoại lệ hoặc nghĩa vụ giữ lại.
- Tìm dữ liệu qua hệ thống chính, log phù hợp, cache, chỉ mục, kho phân tích và bên xử lý khi cần.
- Thực hiện, theo dõi lỗi và phản hồi đúng thời hạn áp dụng.
- Lưu bằng chứng tối thiểu về việc xử lý yêu cầu để giải trình mà không tạo thêm hồ sơ cá nhân quá mức.

Ví dụ: người học rút lại sự đồng ý nhận thông báo tiếp thị. Security có thể bảo đảm chỉ người đó thay đổi cài đặt của mình, nhưng privacy còn yêu cầu luồng tiếp thị ngừng dùng dữ liệu theo lựa chọn hợp lệ và đồng bộ đến các bên nhận liên quan. Việc này không mặc nhiên đồng nghĩa phải xóa dữ liệu phục vụ học tập còn được xử lý theo căn cứ độc lập phù hợp.

### Xử lý yêu cầu xóa theo nhiều hệ thống

~~~text
Tiếp nhận → Xác minh yêu cầu
          → Xác định dữ liệu, căn cứ và ngoại lệ giữ lại
          → Xóa/ẩn danh phần đủ điều kiện trong nguồn chính
          → Đồng bộ sang cache, search, analytics, nhà xử lý
          → Theo dõi từng tác vụ, thử lại tác vụ thất bại
          → Áp dụng quy tắc hết hạn backup và xử lý sau khôi phục
          → Phản hồi kết quả và lý do phần không thể xóa
~~~

Không thể đánh giá quy trình xóa chỉ bằng việc API trả HTTP 200. Cần kiểm tra tác vụ sau đó, các bản sao liên quan và ngoại lệ được ghi nhận.

## 11. Chia sẻ dữ liệu: kênh truyền an toàn chưa chứng minh bên nhận phù hợp

Khi một hệ thống gọi API đối tác qua TLS, security có thể xác nhận đường truyền, khóa API và quyền truy cập. Privacy phải xem thêm:

| Câu hỏi trước khi chia sẻ | Vì sao quan trọng |
| --- | --- |
| Bên nhận thực sự là ai? Vai trò của họ trong xử lý dữ liệu là gì? | Xác định trách nhiệm, phạm vi sử dụng và yêu cầu hợp đồng. |
| Dữ liệu nào là cần thiết cho dịch vụ nhận? | Tránh chuyển bản ghi dư thừa và suy luận không cần thiết. |
| Mục đích của bên nhận có tương thích với mục đích đã xác định? | Tránh biến dữ liệu vận hành thành dữ liệu quảng cáo hoặc mục đích khác. |
| Có thông báo, căn cứ xử lý và lựa chọn phù hợp không? | Bảo đảm hoạt động chia sẻ có cơ sở và minh bạch. |
| Dữ liệu được giữ bao lâu, có được dùng nhà thầu phụ hoặc chuyển khu vực không? | Kiểm soát vòng đời và các nghĩa vụ theo pháp luật áp dụng. |
| Khi cá nhân sửa/xóa dữ liệu, bên nhận sẽ thực hiện ra sao? | Tránh xử lý quyền chỉ ở hệ thống chính. |

Ví dụ: nhà cung cấp gửi email nhắc lịch học thường chỉ cần địa chỉ nhận, nội dung/mẫu thông báo và dữ liệu cần để cá nhân hóa hợp lý. Họ không mặc nhiên cần lịch sử truy cập, điểm đánh giá hoặc toàn bộ profile. Hợp đồng xử lý phù hợp và đánh giá rủi ro nhà cung cấp phải đi cùng kiểm soát kỹ thuật.

## 12. Đánh giá tác động privacy: kiểm tra tác hại mà threat modeling thường bỏ sót

Threat modeling security thường xét tài sản, ranh giới tin cậy, tác nhân tấn công, bề mặt tấn công và các tình huống mất bí mật/toàn vẹn/sẵn sàng. **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** trong bối cảnh áp dụng kiểm tra thêm sự cần thiết, tính tương xứng và tác động của hoạt động xử lý đến cá nhân.

Cần cân nhắc đánh giá sớm khi tính năng xử lý dữ liệu nhạy cảm, kết hợp nhiều nguồn dữ liệu, theo dõi hành vi quy mô lớn, xây hồ sơ dự đoán, đưa ra quyết định có ảnh hưởng đáng kể, mở rộng phạm vi chia sẻ hoặc sử dụng nhà cung cấp mới. Ngưỡng bắt buộc, biểu mẫu và thủ tục pháp lý khác nhau theo khu vực pháp lý.

Một bảng đánh giá sơ bộ cho tính năng “dự đoán người học bỏ cuộc”:

| Tình huống rủi ro | Security có thể xử lý | Việc privacy cần đánh giá thêm |
| --- | --- | --- |
| Hacker lấy trộm kết quả dự đoán | Mã hóa, phân quyền, giám sát, kiểm thử | Hậu quả khi cá nhân bị lộ nhãn và thời hạn lưu kết quả |
| Cố vấn được cấp quyền xem nhãn | Kiểm soát tài khoản cố vấn | Cố vấn có thực sự cần xem? Mục đích có minh bạch và phù hợp không? |
| Mô hình suy luận sai | Bảo vệ pipeline khỏi bị sửa trái phép | Rủi ro gắn nhãn bất công, giải thích, kiểm tra độ chính xác, quyền sửa thông tin |
| Đội marketing dùng điểm dự đoán | Có thể chặn bằng quyền và chính sách truy cập | Mục đích mới có phù hợp? Có cơ sở và thông báo cần thiết không? |
| Kết quả được giữ vô hạn | Bảo vệ kho lưu trữ | Hạn lưu có hợp lý không? Khi nào phải xóa hoặc ẩn danh? |

Một PIA/DPIA thiết thực thường bao gồm: mô tả xử lý và bản đồ dữ liệu; kiểm tra mục đích/căn cứ và tính cần thiết; nhận diện cá nhân/nhóm bị ảnh hưởng; đánh giá khả năng và mức độ tác hại; biện pháp giảm thiểu; rủi ro còn lại; người chịu trách nhiệm và điều kiện triển khai. Nếu rủi ro đáng kể vẫn chưa giảm được, đội sản phẩm cần thay đổi phạm vi hoặc chuyển cấp đánh giá theo quy trình tổ chức và pháp luật áp dụng.

## 13. Làm việc liên chức năng để tránh “khoảng trống trách nhiệm”

Không nhóm nào có thể một mình hoàn tất bảo vệ quyền riêng tư:

| Vai trò | Đóng góp trọng tâm |
| --- | --- |
| **Product/Business** | Xác định mục đích, lợi ích người dùng, yêu cầu dữ liệu, tình huống chia sẻ và trải nghiệm minh bạch. |
| **Engineering/Architecture** | Thiết kế data flow, giới hạn trường, phân quyền theo mục đích, thực hiện quyền và vòng đời xóa dữ liệu. |
| **Security/Operations** | Threat modeling, mã hóa, xác thực, giám sát, quản lý bí mật, kiểm thử và ứng phó sự cố. |
| **Privacy/Legal/Compliance** | Xác định yêu cầu áp dụng, căn cứ xử lý, nội dung thông báo, đánh giá tác động và các ngoại lệ hợp lệ. |
| **Data/Analytics** | Quản trị tập dữ liệu dẫn xuất, giới hạn mục đích phân tích, giảm nguy cơ tái nhận diện và theo dõi bản sao. |
| **Support** | Tiếp nhận và chuyển xử lý yêu cầu chủ thể dữ liệu; xác minh hợp lý và phản hồi đúng quy trình. |

Ví dụ cuộc họp review một tính năng mới:

- Product: “Vì sao chúng ta cần vị trí chính xác thay vì chỉ biết múi giờ?”
- Privacy: “Mục đích xử lý này có căn cứ gì và người học được thông báo ở đâu?”
- Engineering: “SDK sẽ gửi trường nào, tới những đích nào, và cơ chế xóa ra sao?”
- Security: “Ai truy cập được, rủi ro lộ dữ liệu và phương án bảo vệ là gì?”
- Data: “Dữ liệu này có vào kho phân tích, dashboard hoặc mẫu huấn luyện không?”

Nếu chưa trả lời được một câu hỏi trọng yếu, cần bổ sung thông tin trước quyết định phát hành. Chỉ báo “security review passed” không đại diện cho các đánh giá còn lại.

## 14. Kiểm tra nhanh một tính năng trước khi phát hành

Dùng bảng kiểm sau kết hợp với quy trình security hiện hữu:

- [ ] Đã nêu **mục đích cụ thể** cho từng loại dữ liệu cá nhân và xác định chủ sở hữu xử lý.
- [ ] Đã kiểm tra **tính cần thiết** của từng trường, sự kiện telemetry và dữ liệu suy luận.
- [ ] Đã xác định **căn cứ xử lý** theo pháp luật áp dụng; sự đồng ý chỉ dùng khi phù hợp và được thực hiện đúng yêu cầu.
- [ ] Đã cung cấp **thông báo minh bạch**, lựa chọn và hành vi mặc định phù hợp thực tế.
- [ ] Đã lập bản đồ từ nguồn thu thập đến API, database, log, cache, kho phân tích, sao lưu và đối tác.
- [ ] Đã thiết kế **phân quyền kỹ thuật** gắn với nhu cầu nghiệp vụ và mục đích sử dụng.
- [ ] Đã đánh giá bên nhận dữ liệu, trường chia sẻ, điều kiện xử lý và khả năng thực hiện quyền.
- [ ] Đã thiết lập **thời hạn/tiêu chí lưu giữ**, quy trình xóa và xử lý các bản sao.
- [ ] Đã thiết kế đường thực hiện **quyền của chủ thể dữ liệu** khi áp dụng, bao gồm xác minh và theo dõi tác vụ.
- [ ] Đã thực hiện threat modeling/security testing và đánh giá tác động privacy phù hợp với mức rủi ro.
- [ ] Đã có người chịu trách nhiệm xem xét thay đổi mục đích, nhà cung cấp, loại dữ liệu và rủi ro còn lại.

### Bài tập tự kiểm tra

**Tình huống:** ứng dụng không có lỗ hổng đã biết, tất cả kết nối được mã hóa và chỉ nhân viên được phân quyền mới xem được hồ sơ. Bộ phận vận hành muốn giữ toàn bộ ảnh giấy tờ của học viên vô thời hạn “để tiện khi có khiếu nại”.

Hãy trả lời:

1. Các biện pháp security đang giải quyết rủi ro nào?
2. Mục đích lưu ảnh được mô tả đủ cụ thể chưa? Có cần giữ **toàn bộ ảnh** hay chỉ kết quả xác minh hoặc một phần thông tin?
3. Có nghĩa vụ pháp lý nào phải giữ ảnh không, nếu có thì phạm vi và thời hạn là gì?
4. Người học được thông báo và có thể thực hiện quyền nào?
5. Khi hết căn cứ giữ, quy trình xử lý ảnh ở hệ thống chính, bản sao, công cụ hỗ trợ và nhà cung cấp ra sao?

**Gợi ý đáp án:** mã hóa và phân quyền bảo vệ ảnh khỏi truy cập không phù hợp nhưng không tự chứng minh ảnh cần được lưu vô thời hạn. Nhóm phải xác minh mục đích, căn cứ, tính cần thiết, phạm vi và thời hạn giữ; cân nhắc giảm dữ liệu; thiết kế minh bạch, quyền phù hợp và quy trình xóa có kiểm chứng. Các ngoại lệ phải căn cứ vào nghĩa vụ thực tế, không được giả định.

## Ghi nhớ

**Bảo mật tốt là điều kiện quan trọng để bảo vệ dữ liệu cá nhân, nhưng chưa đủ để bảo vệ privacy.** Một hệ thống có thể ngăn hacker thành công mà vẫn thu thập quá nhiều, dùng dữ liệu sai mục đích, theo dõi không minh bạch, chia sẻ không phù hợp hoặc không bao giờ xóa. Để bảo vệ quyền riêng tư, phải kết hợp biện pháp security với quyết định về **mục đích, tối thiểu hóa, minh bạch, quyền của cá nhân, chia sẻ, lưu giữ/xóa và đánh giá tác động** ngay từ thiết kế sản phẩm.
