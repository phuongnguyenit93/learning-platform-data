# Privacy owner và data owner

> **Chương:** Vai trò và trách nhiệm  
> **Phạm vi:** Thiết lập trách nhiệm quản trị quyền riêng tư và dữ liệu trong toàn bộ vòng đời thông tin cá nhân: xác định mục đích, giảm thu thập, minh bạch, căn cứ xử lý, quản lý đồng ý và lựa chọn, phân quyền, chia sẻ, lưu giữ, xóa dữ liệu, giải quyết quyền của chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Privacy Owner** và **Data Owner** là những vai trò quản trị nội bộ gì, có trách nhiệm ra sao và tại sao không nên gộp chúng vào một chức danh mơ hồ.
2. Phân biệt vai trò quản trị nội bộ với **controller/processor**, người phụ trách bảo vệ dữ liệu (**DPO**, nếu có) và các vai trò Data Steward, Data Custodian, Product Owner, Security, Legal và Vendor Owner.
3. Thiết kế một **RACI** rõ ràng từ việc tạo mục đích xử lý đến xóa dữ liệu, không để một quyết định nhạy cảm “không ai sở hữu”.
4. Phân công **quyền quyết định, quyền yêu cầu giải trình, nghĩa vụ tư vấn và cơ chế escalation**, đặc biệt khi Privacy Owner và Data Owner bất đồng.
5. Kết nối trách nhiệm với **data catalog, processing register, purpose-to-field mapping, retention policy, sharing register, consent notice, DSAR và PIA/DPIA**.
6. Tạo metadata, workflow và kiểm soát kỹ thuật để không triển khai một hoạt động mới khi thiếu owner, mục đích hoặc đánh giá bắt buộc.
7. Đánh giá chất lượng quản trị bằng bằng chứng về **quyết định và hành vi hệ thống thật**, không chỉ dựa vào việc một cột `owner` có giá trị.
8. Xử lý các tình huống thực tế như thay vendor, thay mục đích, yêu cầu xóa, dữ liệu bị lộ, thay nhân sự hoặc tổ chức có quy mô nhỏ.

## 1. Câu hỏi khởi đầu: “Ai chịu trách nhiệm cho dữ liệu này?”

Một nhóm phát triển ứng dụng đặt vé có email người mua, lịch sử đăng ký, số điện thoại tùy chọn, log đăng nhập và các sự kiện phân tích. Product muốn thêm SDK quảng cáo, Engineering muốn gửi toàn bộ JSON vì triển khai nhanh, Marketing muốn giữ dữ liệu vô thời hạn, còn Security hỏi quyền truy cập đã đủ chặt chưa.

Từng nhóm đều có lý do và chuyên môn riêng. Nhưng ai sẽ trả lời:

- **Vì sao** hoạt động mới cần sử dụng dữ liệu?
- **Trường nào** thật sự cần, loại nào phải bỏ?
- **Điều kiện pháp lý và yêu cầu minh bạch** đã được đánh giá chưa?
- **Ai được phê duyệt** việc chia sẻ cho đối tác mới?
- **Bao lâu** dữ liệu được lưu, ai kiểm tra xóa đúng hạn?
- Nếu cá nhân yêu cầu truy cập, sửa, xóa hoặc rút đồng ý, **ai điều phối**?
- Nếu Privacy và Business bất đồng, **ai có quyền quyết định và giới hạn gì**?

Nếu câu trả lời là “của cả công ty”, “của team kỹ thuật” hoặc “DPO lo hết” thì trên thực tế rất dễ xảy ra **khoảng trống trách nhiệm**.

Hai vai trò quản trị thường dùng để thu hẹp khoảng trống này là **Privacy Owner** và **Data Owner**. Chúng hợp tác nhưng không đồng nhất.

### 1.1. Định nghĩa làm việc

**Privacy Owner** là người hoặc nhóm được tổ chức giao trách nhiệm điều phối, thiết lập hoặc vận hành những yêu cầu, chính sách và biện pháp kiểm soát quyền riêng tư trong phạm vi được phân công. Vai trò có thể quản lý chương trình privacy, hỗ trợ đánh giá rủi ro, theo dõi nghĩa vụ minh bạch và quyền chủ thể, yêu cầu chứng cứ kiểm soát và báo cáo vấn đề.

**Data Owner** là người chịu trách nhiệm nghiệp vụ đối với một **tập dữ liệu, miền dữ liệu hoặc hoạt động dữ liệu xác định**: dữ liệu được tạo và sử dụng để làm gì, yêu cầu chất lượng, ai có nhu cầu hợp lệ, thời hạn, mức độ nhạy cảm và việc sử dụng đúng mục đích trong phạm vi thẩm quyền được giao.

**Quan trọng:** Đây là **cách định nghĩa vận hành để học thiết kế governance**, không phải hai chức danh pháp lý có nghĩa giống nhau ở mọi quốc gia hoặc tổ chức. Tên gọi có thể khác: Privacy Lead, Head of Privacy, Data Domain Owner, Business Data Owner, Information Asset Owner, Processing Owner. Phải gắn mỗi tên với **phạm vi, quyền quyết định và trách nhiệm cụ thể**, không suy rằng danh xưng tự tạo thẩm quyền pháp lý.

### 1.2. Ví dụ ngắn

Với dữ liệu **đăng ký và giao vé sự kiện**:

- Data Owner của miền `event_registration` chịu trách nhiệm nghiệp vụ rằng email cần cho việc giao vé, không tự đòi GPS, xác định kênh sử dụng hợp lệ, yêu cầu giữ chất lượng hồ sơ và có phương án disposition.
- Privacy Owner kiểm tra hoạt động có mục đích/căn cứ xử lý được đánh giá, thông báo đúng, chia sẻ với bên gửi vé có giới hạn, lựa chọn bản tin được tách, quyền chủ thể có đường xử lý và những rủi ro còn lại được báo cáo.
- Engineering thiết kế DTO tối thiểu, quyền theo đăng ký, cấu hình sender và job xóa; họ **không tự quyết định** một mục đích tiếp thị mới chỉ vì viết được API.
- Legal/DPO hoặc đầu mối tương ứng thực hiện chức năng pháp lý/tư vấn/giám sát theo vai trò thực tế và luật áp dụng.

Không ai trong các nhóm trên được dùng chức danh của mình để **bỏ qua điều kiện pháp luật bắt buộc**.

## 2. Bản đồ các vai trò: ai khác ai?

| Vai trò | Trọng tâm thường gặp | Câu hỏi vai trò phải trả lời |
| --- | --- | --- |
| **Privacy Owner** | Chương trình privacy, yêu cầu, risk/impact, minh bạch, quyền, kiểm soát, theo dõi và escalation | Hoạt động xử lý đã được đánh giá và có biện pháp phù hợp chưa? |
| **Data Owner** | Mục đích và giá trị nghiệp vụ của một miền/tập dữ liệu, chất lượng, phạm vi sử dụng, retention và nhu cầu truy cập | Dữ liệu này phục vụ nhiệm vụ nào, ai thực sự cần và khi nào hết cần? |
| **Processing Activity Owner** | Một quy trình xử lý cụ thể như gửi bản tin hoặc đánh giá hồ sơ | Tại sao quy trình cần chạy, phạm vi, đầu vào và đầu ra là gì? |
| **Product Owner** | Chức năng sản phẩm, hành trình người dùng, ưu tiên và lợi ích nghiệp vụ | Tính năng có đạt mục tiêu với dữ liệu ít hơn không? |
| **Data Steward** | Metadata, data dictionary, chất lượng dữ liệu, lineage và quy tắc thực hành | Trường này nghĩa là gì, đến từ đâu, ai duy trì? |
| **Data Custodian/Engineering** | Hệ thống lưu và truyền dữ liệu, quyền, bảo mật, triển khai, backup, xóa | Làm sao thi hành và kiểm chứng chính sách? |
| **Security Owner/CISO** | Bảo mật, toàn vẹn, khả dụng, threat/vulnerability, incident security | Ai có thể truy cập trái phép và biện pháp ngăn là gì? |
| **Legal/Compliance** | Xác minh quy định, hợp đồng, nghĩa vụ và giới hạn pháp lý | Điều kiện nào áp dụng tại địa bàn, ngành và thời điểm này? |
| **DPO, nếu có** | Chức năng tư vấn, giám sát và đầu mối theo luật áp dụng | Nghĩa vụ liên quan DPO là gì, sự độc lập và xung đột lợi ích được bảo vệ ra sao? |
| **Vendor/Third-party Owner** | Quan hệ, hợp đồng, xử lý tiếp, địa bàn và kết thúc với bên nhận | Bên ngoài được nhận gì, dùng thế nào và phải xóa khi nào? |
| **DSAR/Privacy Operations** | Tiếp nhận, phân loại, theo dõi và phối hợp yêu cầu quyền | Yêu cầu đã được xử lý đúng phạm vi và hạn chưa? |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng **vai trò vẫn cần tách trên hồ sơ quyết định**. Nếu không, các lợi ích có thể xung đột: người muốn thu nhiều dữ liệu cũng là người tự xác nhận không có privacy risk mà không qua rà soát.

### 2.1. Data Owner không phải người “sở hữu” dữ liệu cá nhân theo nghĩa được làm bất cứ điều gì

Tên gọi *Owner* là cách chỉ định **trách nhiệm quản trị nội bộ**, không phải quyền tài sản tuyệt đối trên thông tin của cá nhân.

Một Data Owner:

- Không được tùy ý bán hoặc chia sẻ dữ liệu ngoài mục đích.
- Không được tự tạo căn cứ xử lý bằng tuyên bố “dữ liệu do nhóm tôi tạo”.
- Không được sử dụng trách nhiệm chất lượng dữ liệu để giữ dữ liệu vô thời hạn.
- Không được từ chối mọi yêu cầu quyền chỉ vì “data thuộc phòng ban”.
- Không được tự phê duyệt một hoạt động mà pháp luật yêu cầu điều kiện hoặc cấp quyết định khác.

**Quyền của chủ thể dữ liệu và trách nhiệm pháp lý của tổ chức vẫn tồn tại**, dù dữ liệu có gắn owner nội bộ nào.

### 2.2. Privacy Owner không mặc nhiên có quyền phủ quyết hoặc ký thay mọi bộ phận

Trong một tổ chức, privacy owner có thể được giao quyền yêu cầu dừng mở luồng chưa đạt điều kiện, escalations hoặc quyết định một số kiểm soát. Nhưng quyền đó phải đến từ **quy chế quản trị đã được phê duyệt**, không tự phát sinh từ tên “Privacy Owner”.

Nếu Privacy Owner đồng thời là **DPO theo luật có yêu cầu độc lập**, cần bảo đảm vai trò tư vấn/giám sát, không bị chỉ đạo trái quy định và tránh xung đột lợi ích. Không tự đẩy DPO thành người quyết định mục đích và phương tiện xử lý nếu việc đó tạo xung đột với chức năng DPO. Người quản lý được ủy quyền của tổ chức vẫn phải có trách nhiệm giải trình.

## 3. Phân biệt vai trò nội bộ với các vai trò pháp lý

Đây là điểm dễ nhầm nhất khi học trách nhiệm trong hệ thống dữ liệu cá nhân.

### 3.1. Controller, processor và joint controller là gì?

Trong các khuôn khổ như GDPR:

- **Controller (bên kiểm soát)** là chủ thể quyết định mục đích và phương tiện xử lý theo định nghĩa luật áp dụng.
- **Processor (bên xử lý)** xử lý dữ liệu thay mặt controller trong phạm vi vai trò và chỉ dẫn tương ứng.
- **Joint controllers (đồng kiểm soát)** có thể tồn tại khi nhiều bên cùng quyết định những yếu tố liên quan theo điều kiện luật.
- **DPO** có vai trò được quy định riêng khi tổ chức thuộc trường hợp phải chỉ định hoặc tự chỉ định theo cấu trúc luật liên quan.

Các khái niệm pháp lý tại Việt Nam hoặc khu vực khác có thể khác về định nghĩa, nghĩa vụ, phạm vi và hiệu lực. **Không mặc định thuật ngữ GDPR áp dụng trực tiếp** cho mọi tổ chức Việt Nam; phải xác định luật và vai trò theo hoạt động thực tế.

### 3.2. Bảng tránh nhầm lẫn

| Trường hợp | Phân loại hợp lý |
| --- | --- |
| Một công ty giao chị A làm Data Owner của miền khách hàng | **Phân công nội bộ**; không biến chị A thành controller riêng |
| Công ty thuê nhà cung cấp gửi email theo phạm vi dịch vụ | Phải đánh giá **vai trò pháp lý của các tổ chức** dựa trên thực tế; không suy chỉ từ chữ vendor |
| Công ty có một Privacy Owner | Không tự động chứng minh đã có **DPO hợp lệ** hoặc đáp ứng yêu cầu pháp luật |
| Một DPO giám sát chương trình privacy | Không có nghĩa DPO tự chịu thay mọi nghĩa vụ pháp lý của controller |
| Hai doanh nghiệp cùng thiết kế cách sử dụng dữ liệu | Cần phân tích vai trò và thỏa thuận; không vì hai Data Owners mà tự kết luận joint controller |
| Nhân viên vận hành có quyền sửa một bảng | **Quyền kỹ thuật** không tự trao thẩm quyền ra quyết định về mục đích |

Điều cần ghi nhớ: **vai trò pháp lý gắn với hoạt động xử lý và thực tế ra quyết định**, trong khi Privacy/Data Owner là cơ chế giúp tổ chức phân công nghĩa vụ, thực thi kiểm soát và giải trình.

## 4. Trách nhiệm cốt lõi của Privacy Owner

Tùy cấu trúc tổ chức, Privacy Owner thường là đầu mối kết nối Product, Data, Engineering, Security, Legal và nhóm thực hiện quyền.

### 4.1. Quản trị mục đích và điều kiện xử lý

Privacy Owner phối hợp:

- Duy trì danh mục hoạt động xử lý, mục đích và tham chiếu căn cứ/điều kiện pháp lý đã rà soát.
- Kiểm tra hoạt động mới có được mô tả đủ cụ thể, đúng phạm vi và minh bạch không.
- Đưa tiêu chí data minimization, purpose limitation, privacy by default vào change review.
- Hỗ trợ nhận diện hoạt động tùy chọn cần lựa chọn hoặc đồng ý theo luật áp dụng.
- Theo dõi thay đổi quan trọng: thêm bên nhận, tăng thời gian lưu, tạo dữ liệu suy luận, chuyển địa bàn xử lý.

Privacy Owner **không nên tự suy căn cứ pháp lý** từ một ô checkbox hoặc một mã purpose trong code; kết luận pháp lý cần đúng thẩm quyền và điều kiện.

### 4.2. Quản trị thông báo và quyền

- Thiết kế tiêu chí minh bạch: ai xử lý, vì sao, loại dữ liệu, bên nhận, lưu giữ, quyền và liên hệ.
- Theo dõi phiên bản privacy notice, lớp đầu và thông báo đúng ngữ cảnh.
- Định nghĩa workflow quản lý lựa chọn/đồng ý khi cần, bao gồm rút lại và đồng bộ tới bên nhận.
- Điều phối DSAR/DSR: truy cập, sửa, xóa, hạn chế, phản đối, di chuyển và các quyền khác nếu áp dụng.
- Kiểm tra việc phản hồi đúng người, đúng hạn, không tiết lộ dữ liệu người khác.

Các yêu cầu quyền có ngoại lệ cần được đánh giá **theo từng quyền và từng tập dữ liệu**, không có một công tắc “deny all”.

### 4.3. Quản trị privacy risk và PIA/DPIA

Privacy Owner có thể:

1. Đặt tiêu chí screening và trigger đánh giá tác động.
2. Hướng dẫn nhóm mô tả **hậu quả đối với cá nhân**, không chỉ rủi ro bị phạt của tổ chức.
3. Yêu cầu data flow và các bên nhận thực tế.
4. Theo dõi inherent/residual risk, owner, mitigation và bằng chứng kiểm thử.
5. Escalate rủi ro chưa kiểm soát hoặc nghĩa vụ chưa đáp ứng.
6. Đề xuất dừng, đổi hoặc giới hạn tính năng theo quyền hạn đã được giao.
7. Lưu kết luận, phạm vi và lịch đánh giá lại.

Không dùng một điểm số `LOW` làm giấy phép bỏ qua nghĩa vụ bắt buộc hay DPIA khi luật yêu cầu.

### 4.4. Theo dõi hiệu quả thay vì chỉ phát hành chính sách

Một quy chế privacy đẹp nhưng SDK vẫn truyền dữ liệu không phù hợp là thất bại vận hành. Privacy Owner cần phối hợp kiểm chứng:

- Trạng thái chưa đồng ý không làm SDK tùy chọn gửi thông tin khi hoạt động cần consent.
- Mục đích chia sẻ khớp payload thật.
- Đối tác nhận yêu cầu xóa/sửa đúng phạm vi.
- Retention job và backup restore không hồi sinh dữ liệu đã được xử lý quyền hợp lệ.
- Bản dịch notice, phiên bản app và dữ liệu mới không mâu thuẫn.

Privacy Owner không phải tự chạy mọi test; họ phải giúp tổ chức **biết cần bằng chứng gì, từ ai và ai chịu trách nhiệm khi có sai lệch**.

## 5. Trách nhiệm cốt lõi của Data Owner

Data Owner được giao cho một **miền hoặc tập dữ liệu**, không phải chỉ là người đặt tên cột database.

### 5.1. Nhu cầu nghiệp vụ và tính cần thiết

Data Owner giải thích:

- Dữ liệu này phục vụ **mục đích nào** và kết quả nghiệp vụ nào?
- Có thể đạt mục tiêu bằng ít trường hơn, độ chính xác thấp hơn hoặc dữ liệu tổng hợp không?
- Những hệ thống nào đang tạo, sửa, sao chép hoặc dùng dữ liệu?
- Có bên nhận nào thật sự cần trường cụ thể không?
- Khi hoạt động kết thúc, dữ liệu nào phải được xóa, hạn chế hoặc bảo toàn theo nghĩa vụ?

Ví dụ miền dữ liệu vé sự kiện có thể cần `event_id`, `email`, `registration_id`; nhưng Data Owner phải có cơ sở rõ nếu muốn thu `date_of_birth`, GPS hoặc danh bạ. Việc Marketing nói “sau này có thể cần” không đủ để chứng minh dữ liệu cần thu bây giờ.

### 5.2. Chất lượng, ngữ nghĩa và nguồn gốc dữ liệu

- Định nghĩa các trường và mục đích, ví dụ `contact_phone` là số liên hệ để giao hàng, không phải mã chung cho mọi chiến dịch.
- Xác nhận trường nào là dữ liệu cá nhân, dữ liệu suy luận hoặc dữ liệu có thể liên kết về cá nhân.
- Ghi nguồn dữ liệu và mức tin cậy.
- Xác định ai được sửa, làm thế nào xử lý dữ liệu sai và bản ghi lịch sử.
- Phối hợp Steward/Custodian để theo dõi lineage, schema và thay đổi dữ liệu.

Data Owner không phải người duy nhất thao tác database, nhưng phải **chịu trách nhiệm nghiệp vụ cho cách dữ liệu được định nghĩa và dùng** trong phạm vi phân công.

### 5.3. Phân quyền và chia sẻ theo mục đích

Data Owner đề xuất/phê duyệt theo thẩm quyền:

- Những nhóm vai trò, dịch vụ hoặc đối tác nào cần truy cập.
- Phạm vi trường, số bản ghi, mục đích, thời gian và điều kiện.
- Cách tách dữ liệu cho từng consumer: API DTO, projection, báo cáo tổng hợp.
- Quy tắc chia sẻ liên tổ chức theo quyết định và đánh giá liên quan.
- Cách ngừng quyền khi người dùng, đối tác hoặc nhân viên không còn nhiệm vụ.

**Không nên phê duyệt truy cập chỉ theo tên phòng ban**. “Nhân viên Support” là điều kiện yếu nếu họ không được phân công vụ việc của người cần xem; cần object-level authorization và trường dữ liệu tối thiểu.

### 5.4. Retention và disposition

Data Owner giúp chỉ rõ **khi nào dữ liệu hết giá trị cho mục đích**, còn bộ phận Records/Legal kiểm tra nghĩa vụ giữ theo luật, hợp đồng hoặc legal hold khi áp dụng. Engineering vận hành xóa/archive, Privacy theo dõi mức phù hợp và quyền chủ thể.

Không nên tự đặt `retain_forever=true` vì Data Owner không biết thời hạn. Ngược lại cũng không tự xóa chứng từ mà chưa rà soát nghĩa vụ đang có.

### 5.5. Không được dùng tên miền dữ liệu để bỏ qua tác động privacy

Một Data Owner của `student_progress` không chỉ được hỏi “dashboard cần bao nhiêu bản ghi” mà còn cần cùng Privacy Owner xem **việc công khai thứ hạng có làm học sinh bị so sánh, kỳ thị hoặc bị theo dõi** hay không. Kết quả học tập có thể cần cho chức năng học, nhưng không tự mặc định được chia sẻ công khai.

## 6. Ranh giới trách nhiệm: Privacy Owner và Data Owner cùng quyết định điều gì?

| Chủ đề | Data Owner tập trung | Privacy Owner tập trung | Điểm cần phối hợp |
| --- | --- | --- | --- |
| Mục đích xử lý | Nhu cầu nghiệp vụ và dữ liệu thật sự cần | Giới hạn mục đích, minh bạch và điều kiện pháp lý được review | Không mở rộng purpose chỉ vì có sẵn dữ liệu |
| Thu thập | Field, nguồn và độ chính xác cần cho chức năng | Tối thiểu hóa, privacy by default và lựa chọn phù hợp | Chỉ thu khi nhu cầu/căn cứ được xác định |
| Chất lượng | Ngữ nghĩa, tính chính xác, người sửa, lineage | Rủi ro khi dữ liệu sai ảnh hưởng quyền hoặc quyết định | Có đường correction/rectification |
| Quyền truy cập | Vai trò/nhóm cần dữ liệu cho nhiệm vụ | Nguyên tắc truy cập tối thiểu và quyền cá nhân | Engineering triển khai và test object-level auth |
| Chia sẻ | Bên nhận, trường cần, contract nghiệp vụ | Điều kiện, vai trò pháp lý, minh bạch, rủi ro và quyền | Vendor/Legal/Security tham gia |
| Lưu giữ | Lý do lưu và thời điểm hết nhu cầu | Retention/privacy obligations và quyền xóa | Records/Legal xác minh ngoại lệ |
| Đồng ý/lựa chọn | Mục đích tùy chọn và hành trình kinh doanh | Điều kiện hợp lệ, bằng chứng và cơ chế rút | Không coi `consent=true` chung là đủ |
| Privacy notice | Mô tả xử lý thực tế, người nhận, thời hạn | Yêu cầu minh bạch, phiên bản, khả năng tiếp cận | Văn bản phải khớp data flow |
| DSAR/DSR | Tìm bản ghi, chứng minh mục đích và phối hợp sửa/xóa | Phân loại quyền, ngoại lệ, thời hạn và phản hồi | Legal xác minh khi có hạn chế |
| PIA/DPIA | Mô tả nghiệp vụ, hệ thống, dữ liệu và phương án thay thế | Rủi ro tới con người, biện pháp, workflow | Chủ thể pháp lý có trách nhiệm cuối theo luật |
| Incident | Xác định dữ liệu và người bị ảnh hưởng | Đánh giá tác động privacy và nghĩa vụ liên quan | Security vận hành ứng phó kỹ thuật |

**Kết luận:** Data Owner giúp trả lời **“Dữ liệu này phục vụ hoạt động gì và cần bao nhiêu?”**; Privacy Owner giúp trả lời **“Hoạt động đó giới hạn và bảo vệ quyền riêng tư ra sao, có thể giải trình bằng chứng gì?”**.

Hai câu hỏi đều cần thiết. Data Owner chỉ nghĩ tới KPI có thể thu quá mức; Privacy Owner chỉ viết policy mà không hiểu schema và quy trình thực có thể đánh giá thiếu hoặc sai.

## 7. RACI: đừng để “mọi người cùng chịu trách nhiệm” biến thành không ai làm

**RACI** là bảng phân vai cho một nhiệm vụ:

- **R – Responsible:** người thực hiện công việc.
- **A – Accountable:** người chịu trách nhiệm về kết quả/quyết định trong phạm vi governance nội bộ.
- **C – Consulted:** người được tham vấn trước hoặc trong quá trình ra quyết định.
- **I – Informed:** người cần được cập nhật.

Một RACI tốt thường chỉ định **một A rõ ràng cho mỗi hoạt động nội bộ**, nhưng không suy rằng chỉ có một cá nhân duy nhất chịu nghĩa vụ pháp lý của tổ chức. DPO hoặc bộ phận tư vấn có thể là **C** trong nhiều quyết định để bảo đảm chức năng độc lập theo pháp luật, không mặc nhiên là A cho quyết định mục đích và phương tiện xử lý.

### 7.1. Ma trận RACI minh họa

Bảng là **mẫu học tập**, cần điều chỉnh theo cơ cấu, pháp luật và phân quyền từng doanh nghiệp.

| Công việc | Product/Processing Owner | Data Owner | Privacy Owner | Engineering/Custodian | Security | Legal/DPO theo vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất mục đích/tính năng mới | **A/R** | C | C | C | C | C |
| Xác định dữ liệu cần và mapping trường | C | **A** | C | **R** | C | C |
| Rà soát privacy controls và phương án giảm dữ liệu | C | C | **A/R** | R | C | C |
| Xác định căn cứ và điều kiện pháp lý | A đối với quyết định nghiệp vụ trong phạm vi được giao | C | R điều phối | I | C | **C/chuyên môn** theo cấu trúc luật và thẩm quyền |
| Triển khai API/DB/SDK/retention controls | C | C | C | **A/R** | C | I |
| Định nghĩa dữ liệu cho đối tác mới | **A** | R | C | R | C | C |
| Kiểm tra điều kiện chia sẻ/notice/rủi ro | C | C | **A/R** về quy trình kiểm soát | R kiểm tra luồng | C | C |
| Đáp ứng DSAR – tìm và xử lý bản ghi | I | **A** cho tập dữ liệu được giao | R điều phối | **R** | C | C khi có ngoại lệ |
| Trả lời yêu cầu quyền đúng quy trình | I | C | **A/R** về vận hành phản hồi | R cung cấp bằng chứng | C | C |
| Kiểm thử quyền truy cập và cấu hình lưu | I | C | C | **R** | **A** về security verification | I |
| Duy trì catalog/lineage của miền dữ liệu | I | **A** | C | R | C | I |
| Điều tra sự cố bảo mật | I | C | C tác động privacy | R | **A/R** | C khi cần |
| Theo dõi privacy risk register | C | R cho dữ liệu của mình | **A/R** về quy trình register | R evidence | C | C |
| Quyết định triển khai thay đổi có rủi ro | **A** trong thẩm quyền phê duyệt được giao | R/C | C hoặc quyền chặn/escalate đã quy định | R | C | C |

**Đọc bảng cẩn thận:** Hàng “căn cứ pháp lý” không có ý nghĩa Product Owner có quyền tự diễn giải luật; nó thể hiện **người quản lý chịu trách nhiệm nghiệp vụ cho quyết định đưa sản phẩm vào vận hành**, còn kết luận pháp lý phải được đánh giá với các vai trò có thẩm quyền theo governance. Ở tổ chức cụ thể, A của quyết định này có thể là quản lý cao hơn, Compliance hoặc một hội đồng phê duyệt. Phải điều chỉnh cho chính xác.

### 7.2. Các lỗi RACI thường thấy

- Một hàng có **bốn A** nhưng không ai đứng ra kết luận.
- A chỉ là người xây dựng feature, tự xét mọi ngoại lệ mà không có tư vấn.
- DPO bị đặt làm A cho **mọi mục đích xử lý**, tạo nguy cơ xung đột vai trò giám sát.
- Privacy Owner là R cho việc xóa nhưng không có quyền kỹ thuật và không có Custodian R.
- Data Owner là một mailbox chung không có cá nhân hoặc chức danh trực tiếp chịu trách nhiệm.
- Mọi người là **C**, không ai là R cho kiểm thử và bằng chứng.
- RACI không cập nhật khi hệ thống chuyển đội hoặc Data Owner nghỉ việc.

### 7.3. Một A không có nghĩa quyết định vượt luật được chấp nhận

RACI là **công cụ phân công**, không phải giấy ủy quyền bỏ qua yêu cầu bắt buộc. Nếu người A muốn bật luồng chia sẻ nhưng chưa có căn cứ hoặc đánh giá cần thiết, quy trình phải dừng/escalate theo quy định thay vì “A đã đồng ý nên hợp lệ”.

## 8. Thiết lập phạm vi sở hữu: Data Owner cho dữ liệu nào?

Một công ty có thể có miền `customer`, `orders`, `payment`, `support`, `analytics`, `security_events`. Không nên chỉ ghi một người “owner toàn bộ dữ liệu” rồi không thể xác định trách nhiệm cho từng trường.

### 8.1. Bảng catalog ví dụ

| Data domain | Owner nghiệp vụ | Các loại dữ liệu | Custodian | Cần kết nối privacy |
| --- | --- | --- | --- | --- |
| `event_registration` | Event Operations Lead | Email, mã đăng ký, trạng thái vé | Event Platform Team | Gửi vé, bản tin tùy chọn, lưu/xóa |
| `customer_contact` | Customer Operations Lead | Email và số liên hệ đã được cung cấp | CRM Team | Mục đích liên lạc, sửa/xóa, sharing |
| `payment_records` | Finance Operations Lead | Chứng từ và giao dịch thuộc phạm vi | Payment Platform Team | Nghĩa vụ lưu, bên nhận, dữ liệu nhạy cảm |
| `learning_progress` | Learning Product Lead | Tiến độ, bài học, điểm và suy luận | Learning Engineering | Quyền của học viên, công khai, độ chính xác |
| `security_events` | Security Operations Lead | IP, device/session metadata, event | SRE/Security Platform | Hạn log, quyền xem, điều tra, disclosure |
| `analytics_optional` | Analytics Product Lead | Event/ID theo mục đích được duyệt | Data Platform Team | Giới hạn mục đích, lựa chọn, liên kết, retention |

Đây là **vai trò giả định**. Người thật và cấu trúc thực tế cần được Prime/đơn vị tổ chức xác định theo hoạt động; không lấy tên trong bảng như bằng chứng phân công đã được phê duyệt.

### 8.2. Vùng chồng lấn: ai sở hữu `email`?

Một email có thể xuất hiện trong CRM, vé sự kiện, support và billing. **“Một trường” không nhất thiết có một chủ sở hữu duy nhất cho mọi bản sao và mục đích**.

Cần phân biệt:

1. **Data domain owner:** trách nhiệm với định nghĩa, chất lượng và quản trị miền `customer_contact`.
2. **Processing owner:** mục đích gửi vé, bản tin hoặc giao dịch riêng.
3. **Custodian:** nơi lưu/sử dụng ở từng hệ thống.
4. **Privacy governance:** điều kiện và giới hạn xử lý theo từng mục đích/bên nhận.

Nếu chỉ gắn một Data Owner cho toàn bộ `email` nhưng không mapping từng cách dùng, hệ thống có thể dùng email giao dịch để quảng cáo ngoài phạm vi.

## 9. Dùng metadata để phân công trách nhiệm có thể kiểm tra

Metadata giúp liên kết lời hứa “đã có owner” với data flow và bằng chứng.

### 9.1. Trường khuyến nghị cho processing register

| Trường | Tác dụng |
| --- | --- |
| `processing_activity_id` | Mã ổn định cho một hoạt động xử lý |
| `business_purpose` | Mục đích cụ thể, không chỉ “improve service” |
| `data_domain_id` | Miền dữ liệu liên quan |
| `data_owner_id` | Owner có thẩm quyền cho miền/tập dữ liệu |
| `processing_owner_id` | Người chịu trách nhiệm hoạt động nghiệp vụ |
| `privacy_owner_id` | Người quản trị yêu cầu/đánh giá privacy cho hoạt động |
| `technical_custodian` | Đội chịu trách nhiệm implementation/evidence |
| `data_subject_groups` | Nhóm chủ thể và bối cảnh |
| `data_categories` | Trường/nhóm dữ liệu, kể cả dữ liệu suy luận khi cần |
| `lawful_basis_review_ref` | Tham chiếu đánh giá điều kiện xử lý đã được xác minh |
| `notice_id` và `version` | Thông báo liên quan, nếu cần theo dõi phiên bản |
| `recipients` | Hệ thống, đối tác, nhà thầu phụ được phê duyệt |
| `retention_policy_ref` | Lịch lưu/tiêu chí disposition được rà soát |
| `rights_workflow_ref` | Cách thực thi quyền qua các bản sao |
| `pia_dpia_ref` | Kết quả screening/đánh giá tác động nếu liên quan |
| `approval_state` | DRAFT, UNDER_REVIEW, APPROVED, SUSPENDED, RETIRED |
| `next_review_at` | Trigger hoặc thời điểm phải rà soát lại |

**Một hàng metadata không tự chứng minh hoạt động hợp pháp.** Ví dụ `lawful_basis_review_ref: reviewed` là nhãn không đủ nếu không có hồ sơ đánh giá đúng luật, mục đích và thời điểm.

### 9.2. Ví dụ YAML quản trị chưa phê duyệt

```yaml
processing_activity_id: ticket-delivery
data_domain_id: event_registration
purpose: deliver_registered_event_ticket
data_owner_id: event-operations-owner
processing_owner_id: event-product-owner
privacy_owner_id: privacy-program-owner
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
data_categories:
  - attendee_email
  - registration_reference
  - event_reference
recipients:
  - approved-ticket-email-provider
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_id: event-registration-notice
notice_version: PENDING_PUBLISHED_VERSION
retention_policy_ref: PENDING_RETENTION_APPROVAL
rights_workflow_ref: event-attendee-rights-process
pia_dpia_screening_ref: PENDING_SCREENING
approval_state: DRAFT
next_review_at: null
```

Những giá trị `PENDING` và `DRAFT` là **cảnh báo cố ý**: không được lấy ví dụ rồi triển khai thật như thể đã phê duyệt. Schema có thể được lưu trong CMS, database hoặc registry; YAML chỉ là một biểu diễn.

### 9.3. Khi Data Owner hoặc Privacy Owner thay đổi

Không nên sửa tên owner mới trong một bảng rồi xóa dấu vết owner cũ mà không có biên bản chuyển giao. Có thể cần:

- Ngày hiệu lực và người phê duyệt chuyển giao.
- Danh mục hoạt động, hệ thống, rủi ro, request đang mở và ngoại lệ chưa đóng.
- Những policy/notice/retention đang chờ rà soát.
- Quyền truy cập được chuyển đúng phạm vi; thu hồi quyền cũ kịp thời.
- Người thay thế xác nhận nhận trách nhiệm.

**Không để hệ thống tiếp tục mở chia sẻ mới vì `owner_id` của người đã nghỉ vẫn tồn tại trên database.**

## 10. Phân công trách nhiệm trong toàn bộ vòng đời dữ liệu

```mermaid
flowchart TD
    START[Đề xuất tính năng / mục đích] --> PO[Product / Processing Owner xác định nhu cầu]
    PO --> DO[Data Owner xác định trường, nguồn, chất lượng và mục đích]
    DO --> PR[Privacy Owner điều phối đánh giá quyền, rủi ro và minh bạch]
    PR --> LEG[Legal / DPO theo vai trò tư vấn và rà soát]
    LEG --> DEC{Đã đáp ứng điều kiện và cấp phê duyệt?}
    DEC -->|Chưa| HOLD[Tạm dừng hoặc điều chỉnh thiết kế]
    HOLD --> DO
    DEC -->|Rồi| ENG[Engineering thực thi DTO, quyền, retention và logs]
    ENG --> TEST[Security, QA và Privacy kiểm chứng]
    TEST --> RELEASE[Owner có thẩm quyền quyết định phát hành]
    RELEASE --> MONITOR[Đối soát dữ liệu thật, vendor, quyền và rủi ro]
    MONITOR --> CHANGE{Mục đích / dữ liệu / bên nhận thay đổi?}
    CHANGE -->|Có| DO
    CHANGE -->|Không| RET[Retention, quyền, xóa và review định kỳ]
```

Sơ đồ nhấn mạnh:

- **Data Owner biết dữ liệu và giới hạn nghiệp vụ**.
- **Privacy Owner biết các yêu cầu và rủi ro cần đánh giá**.
- **Legal/DPO giúp xác định nghĩa vụ theo vai trò**.
- **Engineering thực thi**, không tự thay thế quyết định governance.
- **Người phê duyệt được ủy quyền** quyết định phát hành dựa trên điều kiện thực tế, không chỉ một lời nói “OK”.

Một số tổ chức đặt Privacy Review trước/đồng thời với bước xác định trường; thứ tự công việc có thể thay đổi, nhưng các điều kiện kiểm soát bắt buộc phải được đáp ứng **trước khi mở xử lý cần chúng**.

## 11. Ví dụ: thêm tính năng bản tin cho ứng dụng sự kiện

**Bối cảnh:** Công ty đã có email người mua để gửi vé; Product muốn gửi bản tin về các sự kiện khác.

### 11.1. Quyết định nào thuộc ai?

**Data Owner:**

- Xác định mục đích `event_newsletter_email` độc lập với `ticket_delivery`.
- Xem nguồn email, tính chính xác, cách cập nhật, bên gửi thư và hạn lưu cho mục đích mới.
- Đánh giá có cần thêm trường mới hay không, ví dụ không tự lấy ngày sinh để phân nhóm.

**Privacy Owner:**

- Yêu cầu xác định căn cứ xử lý và thông báo cho mục đích bản tin theo luật áp dụng.
- Nếu hoạt động dựa vào đồng ý, kiểm tra giao diện lựa chọn và quy trình rút lại.
- Theo dõi dữ liệu đã đi sang nhà cung cấp nào và kiểm tra phạm vi dùng tiếp.
- Bảo đảm bản tin không tự bật với người chỉ đăng ký vé.
- Đánh giá các rủi ro liên kết, profiling và chia sẻ.

**Engineering/Custodian:**

- Lưu consent state theo `subject + purpose + context` khi phù hợp, bằng chứng và phiên bản.
- Tách sender giao dịch và sender bản tin.
- Kiểm tra trạng thái hiệu lực trước khi gửi, không dùng cache quá cũ.
- Dùng DTO chỉ chứa email/dữ liệu cần cho bản tin và không log PII thừa.
- Đồng bộ rút lại đến queue và vendor.

**Legal/DPO theo vai trò:** rà soát căn cứ, nghĩa vụ thông báo, quyền và các điều kiện có liên quan; không suy rằng checkbox tự hợp pháp hóa toàn bộ mục đích.

### 11.2. Những quyết định sai thường gặp

- Product nói “email đã có trong database nên cứ dùng”.
- Data Owner đồng ý vì chỉ cần trường hiện có, bỏ qua mục đích mới.
- Privacy Owner cập nhật notice nhưng không kiểm tra worker gửi bản tin.
- Engineering dùng cùng cờ `consent=true` cho mọi mục đích.
- Vendor được phép lưu/tiếp thị riêng vì hợp đồng chung không ghi giới hạn.
- Người dùng rút đồng ý nhưng chiến dịch cũ vẫn gửi.

Cần một **quy trình chung**, không chỉ trao đổi qua chat rồi coi là phê duyệt.

## 12. Ví dụ: dữ liệu học tập và bảng xếp hạng công khai

Một nền tảng học tập muốn công khai tiến độ và thứ hạng của học viên. Có thể có trẻ em trong nhóm người dùng.

| Câu hỏi | Data Owner trả lời | Privacy Owner và vai trò liên quan xem xét |
| --- | --- | --- |
| Tiến độ để làm gì? | Cho học viên tự theo dõi và giáo viên hỗ trợ | Công khai cho người khác có thật sự cần cho mục đích đó không? |
| Field nào cần? | Điểm, số bài học, khóa học | Có thể hiển thị tên giả hoặc số liệu tổng hợp mà không nhận diện không? |
| Ai có quyền xem? | Học viên, giáo viên đúng lớp | Mặc định riêng tư, quyền theo đối tượng; rủi ro lộ thông tin trẻ em |
| Bao lâu? | Theo kỳ học và nhu cầu giáo dục | Retention, archive, quyền sửa/xóa và ngoại lệ áp dụng |
| Có bên nhận không? | Nhà cung cấp hosting và phân tích | Vai trò, data contract, nguồn quốc gia, sử dụng tiếp |
| Có đánh giá tác động không? | Mô tả nghiệp vụ và lựa chọn thay thế | Screening PIA/DPIA theo luật/mức rủi ro, đặc biệt nhóm dễ bị tổn thương |

**Mẫu risk statement:** “Nếu tiến độ học được công khai theo mặc định, người không có nhu cầu chính đáng có thể liên kết học viên với kết quả cá nhân, gây kỳ thị, áp lực hoặc mất kiểm soát thông tin.”

Data Owner có thể đề xuất bảng xếp hạng chỉ dùng số liệu tổng hợp, trong khi Privacy Owner yêu cầu kiểm thử trạng thái private và quyền truy cập trước phát hành. Điều quan trọng là **người ra quyết định có đầy đủ thông tin và kiểm soát được thi hành**.

## 13. Xử lý bất đồng giữa Privacy Owner và Data Owner

Bất đồng không nhất thiết là một bên “cản trở doanh thu”. Nó thường phản ánh câu hỏi chưa được trả lời.

**Ví dụ:** Data Owner cho rằng lưu dữ liệu định danh ba năm giúp phân tích tốt hơn; Privacy Owner cho rằng mục đích hiện tại chỉ cần báo cáo tổng hợp ngắn hạn.

### 13.1. Quy trình escalation thực tế

1. **Định nghĩa vấn đề:** hoạt động nào, loại dữ liệu nào, những mục đích và thời hạn nào đang tranh luận?
2. **Thu thập bằng chứng:** nhu cầu nghiệp vụ, phân tích khả thi, data flow, điều kiện pháp luật, rủi ro cá nhân và phương án ít xâm lấn.
3. **Thử phương án thay thế:** thống kê tổng hợp, giảm độ chi tiết, thời hạn ngắn hơn, tính toán tại nguồn.
4. **Ghi nhận ý kiến của các bên:** kết luận chuyên môn, phần còn bất định và tác động.
5. **Escalate đúng cấp:** người quản lý/hội đồng rủi ro được ủy quyền; tôn trọng vai trò tư vấn, giám sát và độc lập của DPO nếu có.
6. **Không mở luồng trước điều kiện bắt buộc**; nếu chưa đáp ứng luật hoặc review cần thiết, phải dừng/thay đổi.
7. **Quyết định có phạm vi và điều kiện:** chấp thuận trong giới hạn nào, control, owner, deadline, cách kiểm tra.
8. **Rà soát lại** khi điều kiện, quy mô, nguồn dữ liệu hoặc luật thay đổi.

### 13.2. Mẫu decision record

```yaml
decision_id: DEC-PRIV-EXAMPLE-001
processing_activity_id: optional-event-analytics
question: retain-identified-event-history
proposed_by: analytics-data-owner
privacy_owner: privacy-program-owner
options:
  - retain-identified-history
  - aggregate-and-delete-direct-identifiers
  - disable-optional-analytics
data_owner_position: requires-evidence
privacy_position: minimize-and-review-legal-basis
legal_review_reference: PENDING
pia_dpia_reference: PENDING_SCREENING
decision_authority: designated-product-risk-approver
decision: NOT_APPROVED
conditions_to_reconsider:
  - demonstrate-purpose-necessity
  - complete-legal-and-privacy-review
  - validate-technical-controls
next_review_at: null
```

Đây là **biểu mẫu mô phỏng chưa được phê duyệt**. Không coi một dòng `decision_authority` là bằng chứng người được nêu có đúng quyền trong tổ chức.

### 13.3. Rủi ro “chấp nhận thay luật”

Hội đồng rủi ro có thể quyết định mức đầu tư, phạm vi thử nghiệm và việc chấp nhận **rủi ro còn lại trong giới hạn cho phép**. Nhưng không thể ký một biên bản “đồng ý bỏ qua quyền xóa” nếu luật yêu cầu thực hiện, hoặc tự tạo điều kiện xử lý vì mục tiêu kinh doanh.

## 14. Khi người dùng thực hiện quyền: trách nhiệm không dừng ở Privacy Team

**Tình huống:** Một người yêu cầu xóa dữ liệu không còn cần, nhưng email của họ có ở CRM, đơn hàng, hệ thống gửi bản tin, log, analytics và nhà cung cấp.

### 14.1. Phân công theo workflow

```mermaid
sequenceDiagram
    participant User as Chủ thể
    participant Privacy as Privacy/DSAR Owner
    participant Data as Data Owner
    participant Legal as Legal/Privacy review
    participant Eng as Custodian/Engineering
    participant Vendor as Bên nhận
    User->>Privacy: Gửi yêu cầu xóa/sửa/truy cập
    Privacy->>Privacy: Xác minh phù hợp và xác định luật, thời hạn
    Privacy->>Data: Yêu cầu xác định mục đích, tập dữ liệu và các bản sao
    Data-->>Privacy: Data inventory, retention, danh sách hệ thống
    Privacy->>Legal: Rà soát ngoại lệ khi có
    Legal-->>Privacy: Kết luận/phạm vi được phê duyệt
    Privacy->>Eng: Giao hành động đúng tập dữ liệu
    Eng->>Vendor: Chuyển yêu cầu phù hợp tới bên nhận
    Vendor-->>Eng: Xác nhận theo nghĩa vụ và khả năng kiểm chứng
    Eng-->>Privacy: Kết quả kỹ thuật và phần chưa hoàn thành
    Privacy-->>User: Phản hồi đúng phạm vi, hạn và trạng thái
```

Trong một hệ thống có nhiều Data Owner, Privacy có thể điều phối **nhiều miền dữ liệu**. Bên không tham gia kênh nhận yêu cầu vẫn phải cung cấp dữ liệu, giải trình và thực hiện nhiệm vụ được giao đúng phạm vi.

### 14.2. Bốn trạng thái không được nhầm

- `REQUEST_RECEIVED`: đã nhận, **chưa xác minh hoặc thực hiện**.
- `ACTION_QUEUED`: đã xếp hàng xử lý, **chưa hoàn thành**.
- `VENDOR_REQUEST_SENT`: đã gửi tới bên nhận, **chưa đồng nghĩa bên đó đã xử lý**.
- `CONFIRMED_COMPLETE`: có bằng chứng hành động đã hoàn thành trong phạm vi công việc cụ thể.

Privacy Owner chịu trách nhiệm điều phối và **phản hồi trung thực**; Data Owner xác minh các tập dữ liệu và lý do lưu; Custodian thực thi; Legal xem ngoại lệ; Vendor chịu nghĩa vụ tương ứng.

### 14.3. Ngoại lệ không cho phép giữ cả tài khoản

Nếu một chứng từ cần giữ theo nghĩa vụ hợp lệ, Data Owner của chứng từ và bộ phận Records/Legal phải xác minh **tập trường, thời hạn và giới hạn truy cập**. Data Owner bản tin không được tiếp tục giữ toàn bộ danh sách tiếp thị chỉ vì người dùng từng có đơn hàng.

Không biến sự khó khăn với backup, archive hoặc một đối tác thành lý do mặc định từ chối mọi quyền. Cần kế hoạch xử lý và trạng thái minh bạch theo luật áp dụng.

## 15. Khi dữ liệu được chia sẻ: ai chịu trách nhiệm trước và sau API call?

Một API trả `200 OK` chỉ chứng minh request kỹ thuật đã được xử lý theo ý nghĩa của endpoint. Nó không chứng minh việc chia sẻ **đúng mục đích, hợp pháp, tối thiểu, đã được thông báo và được lưu/xóa đúng hạn**.

### 15.1. RACI rút gọn cho sharing

| Bước | Data Owner | Privacy Owner | Engineering | Vendor Owner |
| --- | --- | --- | --- | --- |
| Xác định purpose và field cần | **A/R** trong phạm vi dữ liệu | C | C | C |
| Rà soát privacy/notice/choice | C | **A/R** về quy trình kiểm soát | C | C |
| Đánh giá hợp đồng, nơi xử lý và onward transfer | C | C | C | **A/R** cùng Legal/Security |
| Thiết kế DTO/endpoint/scope | C | C | **A/R** | C |
| Kiểm thử chỉ truyền trường được duyệt | R xác nhận mapping | C | **A/R** | C |
| Kiểm tra retention và sử dụng tiếp | **A** về nhu cầu nghiệp vụ | C về quyền/giới hạn | R dữ liệu nội bộ | R phối hợp bên nhận |
| Dừng chia sẻ và đóng hợp đồng | **A** về mục đích chấm dứt | C | R | **R** |

Quy trình thực tế có thể cần người phê duyệt độc lập hoặc Legal xác nhận một số nội dung. RACI không tự quyết định vai trò controller/processor hoặc nghĩa vụ thông báo theo pháp luật.

### 15.2. Câu hỏi bắt buộc trước khi thêm một đối tác

- Ai là **bên nhận thực tế**, bao gồm SDK chạy ở trình duyệt?
- Bên đó xử lý theo chỉ dẫn hay có mục đích riêng?
- Data Owner có chứng minh cần các trường `email`, `phone`, `address`, `location` riêng lẻ không?
- Privacy Owner đã đối soát notice, lựa chọn, quyền và rủi ro chưa?
- Legal/Vendor đã xem hợp đồng, nhà thầu phụ, địa bàn và nghĩa vụ liên quan chưa?
- Engineering đã chặn bulk export, URL chứa PII, token trong log và field ngoài DTO chưa?
- Ai kiểm tra xóa/trả lại dữ liệu khi hợp đồng kết thúc?

Nếu không biết ai có trách nhiệm với một câu hỏi, **đó chính là lỗ hổng governance cần sửa trước khi mở rộng luồng**.

## 16. DPO có phải là Privacy Owner không?

Không nhất thiết. **DPO là một vai trò có nội dung và yêu cầu riêng theo luật áp dụng**, trong khi Privacy Owner là nhãn quản trị nội bộ.

Có thể xảy ra các mô hình:

- Privacy Owner là lãnh đạo chương trình privacy, **DPO là người/đầu mối khác** có chức năng pháp lý và giám sát.
- Một cá nhân kiêm hai chức danh trong phạm vi hợp lệ, nhưng phải **kiểm tra xung đột lợi ích và điều kiện độc lập** theo luật áp dụng.
- Tổ chức không thuộc trường hợp phải có DPO theo luật liên quan nhưng vẫn có Privacy Owner để quản trị dữ liệu.
- Một tổ chức có nhiều Privacy Owners theo miền sản phẩm, còn DPO được chỉ định theo cấu trúc rộng hơn.

Trong GDPR, các Điều 37–39 mô tả trường hợp chỉ định và nhiệm vụ DPO, cùng các bảo đảm liên quan. Không suy rằng mọi công ty ở mọi nước phải có DPO theo chính xác cơ chế này. Khi luật yêu cầu DPO không được có xung đột lợi ích, tránh giao họ quyết định mục đích và phương tiện xử lý rồi tự giám sát quyết định đó.

**Thông điệp quan trọng:** Không đổ toàn bộ nghĩa vụ bảo vệ dữ liệu lên một DPO hoặc Privacy Owner đơn lẻ. Trách nhiệm của tổ chức/bên có vai trò pháp lý vẫn tồn tại và đòi sự tham gia của người quản lý, Data Owner, Product, Engineering và đối tác.

## 17. Privacy Owner, Data Owner và Security Owner: cộng tác nhưng không thay nhau

Một sự cố có thể có cả tác động security lẫn privacy, nhưng **đánh giá hậu quả cần hai góc nhìn**.

**Ví dụ:** Kho dữ liệu hỗ trợ bị cấu hình để người ngoài xem được tài liệu có thông tin sức khỏe.

- **Security Owner:** dừng public access, kiểm tra log truy cập, xác định lỗ hổng, khôi phục cấu hình, bảo toàn bằng chứng kỹ thuật.
- **Data Owner:** xác định hồ sơ nào, dữ liệu nào, nhóm người nào, nguồn/đối tác nào liên quan, độ chính xác của tập người bị ảnh hưởng.
- **Privacy Owner:** đánh giá tác động lên cá nhân, phối hợp nghĩa vụ thông báo/ứng phó privacy theo luật, quyền và kênh hỗ trợ.
- **Legal/DPO theo vai trò:** rà soát nghĩa vụ báo cáo/thông báo và điều kiện áp dụng.
- **Engineering:** sửa lỗi cấu hình, kiểm tra các bản sao, triển khai control và kiểm thử regression.
- **Management:** quyết định xử lý, nguồn lực và escalation theo phân quyền.

Chỉ sửa IAM rồi đóng incident có thể bỏ qua tác động lên cá nhân và nghĩa vụ thông tin. Chỉ gửi privacy notice mà không khắc phục truy cập công khai cũng không đủ.

### 17.1. Không nhầm privacy risk với business risk

Một Privacy Owner cần quan tâm tới **khả năng và mức độ tổn hại đối với cá nhân** từ theo dõi quá mức, sử dụng sai mục đích, dữ liệu không chính xác, phân biệt đối xử, thiếu minh bạch hoặc khó thực hiện quyền. Rủi ro phạt và mất uy tín công ty có thể được đánh giá bổ sung nhưng không thay cho tác động lên chủ thể.

Data Owner là người cung cấp bối cảnh nghiệp vụ để đánh giá hậu quả cụ thể; nếu chỉ ghi “risk cao vì công ty có thể bị phạt”, đánh giá quyền riêng tư chưa đầy đủ.

## 18. Tạo workflow phê duyệt thay đổi theo vai trò

Một release có thể thêm trường, thay SDK, sửa scope API, thay vendor hoặc kéo dài thời gian lưu. Những thay đổi này cần trigger review tương xứng.

### 18.1. Phân loại thay đổi

| Thay đổi | Data Owner cần làm | Privacy Owner cần làm | Điều kiện mở luồng |
| --- | --- | --- | --- |
| Thêm trường bắt buộc | Giải trình vì sao không có trường đó thì không hoàn thành chức năng | Kiểm tra mục đích, tối thiểu hóa, thông báo và quyền | Chỉ thu sau khi điều kiện được đáp ứng |
| Đổi trường từ private sang public | Xác định nhu cầu công khai và nhóm xem | Phân tích tác động, privacy by default và nghĩa vụ | Không tự bật cho người chưa có phạm vi phù hợp |
| Bật SDK analytics | Xác định event và kết quả nghiệp vụ cần | Xem bên nhận, điều kiện xử lý/consent và network | SDK chỉ truyền khi đủ điều kiện |
| Đổi nhà cung cấp email | Giải thích field, phạm vi công việc | Rà soát chia sẻ, địa bàn, notice, rủi ro | Vendor/Legal/Security kiểm tra điều kiện liên quan |
| Kéo dài retention | Chứng minh nhu cầu, loại dữ liệu | Xem quyền, rủi ro và nghĩa vụ theo luật | Phê duyệt policy và chỉnh job |
| Thêm scoring AI | Xác định mục tiêu, đầu vào, cách dùng kết quả | Đánh giá profiling, giải thích và PIA/DPIA khi cần | Review kỹ thuật/pháp lý/biện pháp theo rủi ro |
| Xuất dữ liệu cho bên thứ ba | Chốt data contract và field | Rà soát mục đích, quyền, notice và bên nhận | Policy gate và thử request thật |
| Dừng sản phẩm | Liệt kê bản ghi và nhu cầu lưu còn lại | Xem quyền, retention, thông báo và đối tác | Disposition theo từng nhóm dữ liệu |

**Thay đổi nhỏ về code có thể lớn về privacy.** Một dòng thêm `@JsonProperty` vào DTO, một flag bật SDK hoặc một quyền export mới có thể mở lượng dữ liệu lớn mà không thay đổi mục đích được mô tả trong ticket kỹ thuật.

### 18.2. Quy trình release gate

```mermaid
flowchart TD
    C[Pull request / proposal xử lý mới] --> DATA[Data Owner xác nhận purpose và field]
    DATA --> PRIV[Privacy Owner xem mức ảnh hưởng và kiểm soát]
    PRIV --> LEGAL{Cần review pháp lý / DPO / PIA-DPIA?}
    LEGAL -->|Có| REVIEW[Tham vấn đúng vai trò, ghi kết luận]
    LEGAL -->|Không| TECH[Engineering triển khai quy tắc]
    REVIEW --> TECH
    TECH --> QA[Kiểm thử field, quyền, notice, vendor, retention]
    QA --> GATE{Điều kiện bắt buộc và evidence đầy đủ?}
    GATE -->|Không| BLOCK[Không bật tính năng, lập remediation]
    GATE -->|Có| APPROVAL[Người có thẩm quyền phê duyệt phát hành]
    APPROVAL --> RUN[Giám sát và review khi thay đổi]
```

**Không gán mọi quyết định Legal/DPO vào một bước checkbox “approved”** nếu vai trò pháp lý thực tế chỉ tư vấn/giám sát. Cần lưu rõ ai đánh giá nội dung gì và ai quyết định theo thẩm quyền.

## 19. Quản lý metadata trên hệ thống: ví dụ PostgreSQL

Một database quản trị có thể lưu **ai được phân công**, cho miền dữ liệu và hoạt động nào, cùng trạng thái đánh giá. Mục tiêu là **hỗ trợ quản trị**, không tự hợp pháp hóa xử lý.

```sql
CREATE TABLE governance_role_assignment (
    assignment_id UUID PRIMARY KEY,
    scope_type TEXT NOT NULL CHECK (
        scope_type IN ('DATA_DOMAIN', 'PROCESSING_ACTIVITY')
    ),
    scope_id TEXT NOT NULL,
    role_type TEXT NOT NULL CHECK (
        role_type IN ('DATA_OWNER', 'PRIVACY_OWNER',
                      'PROCESSING_OWNER', 'CUSTODIAN')
    ),
    principal_reference TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approved_by TEXT NOT NULL,
    CHECK (effective_until IS NULL
           OR effective_until > effective_from)
);

CREATE TABLE governance_processing_activity (
    processing_activity_id TEXT PRIMARY KEY,
    data_domain_id TEXT NOT NULL,
    business_purpose TEXT NOT NULL,
    lawful_basis_review_reference TEXT,
    privacy_notice_reference TEXT,
    retention_policy_reference TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('DRAFT','UNDER_REVIEW','APPROVED',
                   'SUSPENDED','RETIRED')
    ),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE governance_decision (
    decision_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL REFERENCES
        governance_processing_activity(processing_activity_id),
    decision_type TEXT NOT NULL,
    rationale TEXT NOT NULL,
    reviewer_reference TEXT NOT NULL,
    authority_reference TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL
);
```

Trong thực tế cần bổ sung:

- Ràng buộc owner hiện hành theo scope/role, ngăn hai assignment đang hiệu lực chồng chéo khi governance không cho phép; có thể dùng exclusion constraint hoặc logic giao dịch phù hợp.
- Xác minh `principal_reference` là người/nhóm còn hoạt động và được phân quyền, không chỉ một chuỗi tùy ý.
- Danh mục domain/processing ID, kiểm tra liên kết hợp lệ và lịch sử version.
- Quyền truy cập database, audit, phân tách quyền sửa và duyệt.
- Data retention cho hồ sơ governance; không sao chép PII người dùng vào rationale.
- Cơ chế đảm bảo decision và assignment được chuyển giao khi nhân sự rời vai trò.

### 19.1. Truy vấn phát hiện hoạt động không có Data Owner hoặc Privacy Owner

```sql
-- Minh họa PostgreSQL, bỏ qua những scope nhiều cấp
-- mà tổ chức đã định nghĩa inheritance riêng.
SELECT p.processing_activity_id, p.status
FROM governance_processing_activity p
WHERE p.status = 'APPROVED'
  AND (
    NOT EXISTS (
      SELECT 1
      FROM governance_role_assignment a
      WHERE a.scope_type = 'PROCESSING_ACTIVITY'
        AND a.scope_id = p.processing_activity_id
        AND a.role_type = 'DATA_OWNER'
        AND a.effective_from <= CURRENT_TIMESTAMP
        AND (a.effective_until IS NULL
             OR a.effective_until > CURRENT_TIMESTAMP)
    )
    OR NOT EXISTS (
      SELECT 1
      FROM governance_role_assignment a
      WHERE a.scope_type = 'PROCESSING_ACTIVITY'
        AND a.scope_id = p.processing_activity_id
        AND a.role_type = 'PRIVACY_OWNER'
        AND a.effective_from <= CURRENT_TIMESTAMP
        AND (a.effective_until IS NULL
             OR a.effective_until > CURRENT_TIMESTAMP)
    )
  );
```

Truy vấn là **bài thực hành quản trị**, không kết luận hoạt động trái pháp luật. Nếu tổ chức phân vai ở cấp data domain và kế thừa xuống activity, query phải kết hợp quy tắc kế thừa được phê duyệt. Không có row cũng chưa chứng minh người thực tế đang không chịu trách nhiệm; điều nó phát hiện là **khoảng trống hoặc không nhất quán của metadata**.

## 20. Java 17/Spring Boot: kiểm tra owner trước khi mở hoạt động mới

Các đoạn mã dưới đây là **lát cắt kiến trúc minh họa**, không phải ứng dụng biên dịch độc lập. Các repository và policy catalog được mô tả như thành phần cần tự xây.

### 20.1. Vai trò và trạng thái quản trị

```java
public enum GovernanceRole {
    DATA_OWNER,
    PRIVACY_OWNER,
    PROCESSING_OWNER,
    CUSTODIAN
}

public enum ProcessingApprovalStatus {
    DRAFT,
    UNDER_REVIEW,
    APPROVED,
    SUSPENDED,
    RETIRED
}
```

### 20.2. Record có owner, mục đích và tham chiếu đánh giá

```java
import java.time.Instant;

public record ProcessingActivityGovernance(
    String processingActivityId,
    String dataDomainId,
    String purpose,
    String dataOwnerReference,
    String privacyOwnerReference,
    String processingOwnerReference,
    String lawfulBasisReviewReference,
    String retentionPolicyReference,
    String noticeReference,
    ProcessingApprovalStatus status,
    Instant reviewedAt
) {}
```

Dữ liệu này giúp phát hiện **thiếu thông tin quản trị**; một tên người hoặc `lawfulBasisReviewReference` không tự chứng minh sự đồng ý, tính cần thiết hay kết luận pháp lý.

### 20.3. Guard kiểm tra metadata trước khi kích hoạt

```java
public final class GovernanceApprovalGuard {

    public void requireReadyForEnable(
            ProcessingActivityGovernance activity) {

        if (activity.status() != ProcessingApprovalStatus.APPROVED) {
            throw new IllegalStateException(
                "Processing activity has no active approval");
        }

        if (isBlank(activity.dataOwnerReference())
                || isBlank(activity.privacyOwnerReference())
                || isBlank(activity.processingOwnerReference())
                || isBlank(activity.purpose())
                || isBlank(activity.lawfulBasisReviewReference())
                || isBlank(activity.retentionPolicyReference())
                || isBlank(activity.noticeReference())
                || activity.reviewedAt() == null) {
            throw new IllegalStateException(
                "Required governance metadata is missing");
        }
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

**Giới hạn của guard:**

- Đây chỉ là **kiểm tra cấu trúc metadata**; các tham chiếu cần được validate với registry tin cậy, phiên bản hiện hành, thẩm quyền và phạm vi.
- Không phải mọi hoạt động đều có cùng yêu cầu notice/retention; cấu trúc minh họa đặt tham chiếu cho mục đích dạy governance. Quy tắc sản xuất nên dựa trên phân loại hoạt động và nghĩa vụ thật.
- Trạng thái `APPROVED` không thay object authorization, hạn chế trường, consent khi cần hay các biện pháp tại thời điểm xử lý.
- Không để frontend tự gửi `status=APPROVED` hoặc `privacyOwnerReference` rồi được coi là kiểm soát hợp lệ.
- Phải có quyền phê duyệt độc lập khỏi tác nhân đề xuất khi cần để giảm xung đột lợi ích.

### 20.4. Dùng DTO theo mục đích thay vì serialize entity

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    UUID registrationReference,
    String attendeeEmail,
    String eventTitle
) {}
```

Ví dụ DTO chỉ chứa trường phù hợp với mục đích gửi vé khi đã được đánh giá. Không dùng `UserEntity` chứa số điện thoại, điểm rủi ro, lựa chọn tiếp thị và ghi chú hỗ trợ làm payload mặc định.

Data Owner chịu trách nhiệm **đánh giá field nào cần**, Privacy Owner tham gia rà soát mục đích và nguy cơ, Engineering chịu trách nhiệm **hiện thực hóa danh sách được phép bằng DTO/projection, object authorization và kiểm thử**.

## 21. Kiểm thử quyền quyết định, không chỉ kiểm thử endpoint

### 21.1. Unit test cho metadata gate

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class GovernanceApprovalGuardTest {

    private final GovernanceApprovalGuard guard =
        new GovernanceApprovalGuard();

    @Test
    void activityWithoutPrivacyOwnerCannotEnable() {
        var activity = new ProcessingActivityGovernance(
            "ticket-delivery",
            "event_registration",
            "send registered ticket",
            "event-data-owner",
            null,
            "event-product-owner",
            "legal-review-reference",
            "retention-policy-reference",
            "notice-reference",
            ProcessingApprovalStatus.APPROVED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertThrows(IllegalStateException.class,
            () -> guard.requireReadyForEnable(activity));
    }

    @Test
    void onlyCompleteMetadataPassesStructuralGuard() {
        var activity = new ProcessingActivityGovernance(
            "ticket-delivery",
            "event_registration",
            "send registered ticket",
            "event-data-owner",
            "privacy-program-owner",
            "event-product-owner",
            "legal-review-reference",
            "retention-policy-reference",
            "notice-reference",
            ProcessingApprovalStatus.APPROVED,
            Instant.parse("2026-11-30T00:00:00Z")
        );

        assertDoesNotThrow(
            () -> guard.requireReadyForEnable(activity));
    }
}
```

Unit test chỉ chứng minh **các field tối thiểu có/không có**, không xác nhận chủ sở hữu có tồn tại, có chấp nhận trách nhiệm hoặc mục đích hợp pháp. Cần integration test với quản trị IAM, policy registry, quyền duyệt và dữ liệu hệ thống.

### 21.2. Kiểm thử hành vi tổ chức

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Không có Data Owner cho activity mới | Không tự chuyển trạng thái sẵn sàng mà thiếu cơ chế phân công |
| Data Owner nghỉ việc | Có quy trình bàn giao, owner thay thế, thu hồi quyền và review dữ liệu |
| Privacy Owner không thuộc nhóm dự án | Có kênh review/escalation và deadline; không bỏ bước đánh giá bắt buộc |
| Người đề xuất tự gắn `APPROVED` | Bị từ chối bởi phân quyền workflow |
| Thêm field nhạy cảm vào entity | Response/API/đối tác không tự lộ field mới |
| Vendor mới tham gia | Có review hợp đồng, vai trò, nơi xử lý, notice và dữ liệu |
| Người dùng rút đồng ý | Đồng bộ tới sender/queue/vendor; không tiếp tục hoạt động dựa vào lựa chọn đã rút |
| Yêu cầu xóa đang chờ nhà cung cấp | Không báo hoàn tất khi bên nhận chưa xử lý phần nghĩa vụ liên quan |
| Retention policy hết hạn | Data Owner/Records/Privacy review và Engineering xử lý đúng |
| DPO có nguy cơ xung đột vai trò | Có kiểm tra tổ chức và phương án bảo đảm độc lập theo luật áp dụng |
| Incident có nhiều bản sao | Data Owner truy vết và Security/Privacy phối hợp tác động |
| Đánh giá tác động chưa hoàn thành khi phải có | Không mở luồng chỉ vì Product đã quyết định tiến độ |
| Risk register có planned control | Không coi residual risk đã giảm khi chưa có evidence |
| Nhiều tenant dùng chung nền tảng | Owner và quyền theo tenant/phạm vi; không mở truy cập chéo |
| Tính năng đang chạy không còn owner | Cảnh báo, chỉ định tạm thời và kế hoạch bàn giao; review rủi ro tương xứng |

## 22. Chỉ số quản trị để phát hiện khoảng trống trách nhiệm

Một dashboard tốt không dừng ở “98% bảng có owner”. Cần đo cả **tính hiệu quả của kiểm soát**.

| Chỉ số | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- |
| Tỷ lệ processing activity có Data Owner hiện hành | Ai giải thích nhu cầu của tập dữ liệu? | Một tên người trong DB có thể đã nghỉ hoặc không biết hệ thống |
| Tỷ lệ activity có Privacy Owner hoặc kênh review rõ | Ai điều phối nghĩa vụ privacy? | Có owner không chứng minh hoạt động đã review |
| Số purpose-to-field mapping được xác nhận | Field có mục đích thực tế không? | Mapping cần khớp code/data flow |
| Số luồng chia sẻ chưa có vendor/recipient review | Có đối tác nào nhận dữ liệu ngoài sổ? | SDK và subprocessor có thể bị bỏ sót |
| Số retention exception quá hạn rà soát | Có nguy cơ lưu không giới hạn không? | Cần kết quả thực thi sau review |
| Tỷ lệ DSAR có người phụ trách theo từng data domain | Có thể phối hợp tìm/sửa/xóa không? | ACK message không bằng hoàn thành |
| Số thay đổi purpose chưa rà soát notice/PIA | Có mục đích mới bị bỏ qua không? | Không mặc định mọi thay đổi đều cần cùng đánh giá |
| Tỷ lệ policy controls có bằng chứng test mới | Default và quyền có được thực thi không? | Test cần bao phủ luồng thực tế |
| Số hoạt động không có owner sau thay nhân sự | Bàn giao có hoạt động không? | Chỉ số phải có SLA giải quyết |
| Tỷ lệ incident có Data Owner + Privacy tham gia khi liên quan | Đánh giá đúng dữ liệu và tác động cá nhân? | Tên tham gia không bảo đảm phân tích chất lượng |
| Số quyết định có ngoại lệ thiếu approver/rationale | Quyền quyết định có bị lạm dụng? | Có metadata không bảo đảm căn cứ đúng |

**Không lấy số lượng phê duyệt hoặc tốc độ đóng ticket làm thước đo duy nhất.** Một workflow nhanh nhưng cấp quyền quá rộng hoặc giữ dữ liệu vô thời hạn vẫn có governance kém.

## 23. Privacy by Design: trách nhiệm phải xuất hiện ở từng sprint

Vai trò không chỉ họp một lần trước khi launch. Privacy by Design đưa trách nhiệm vào **user story, code review, test, deploy, vận hành, hỗ trợ và retirement**.

### 23.1. Ví dụ acceptance criteria cho một user story

**User story:** “Là người tham dự, tôi muốn nhận vé qua email sau khi đăng ký.”

Các tiêu chí nên có:

- Data Owner xác nhận trường cần cho gửi vé và không bắt số điện thoại nếu không cần.
- Processing Owner mô tả mục đích giao vé và luồng gửi.
- Privacy Owner xác nhận nghĩa vụ minh bạch/căn cứ đã được đánh giá theo quy trình áp dụng.
- DTO chỉ đưa email và dữ liệu vé cần cho provider đã phê duyệt.
- Người gọi API chỉ xem được vé của mình hoặc tài nguyên có quyền.
- Log không chứa nguyên request hoặc token.
- Retention cho đăng ký và file vé được nối với policy có owner.
- Có kênh xử lý quyền và người chịu trách nhiệm đối với dữ liệu ở vendor.
- Các tiêu chí được test, có review và bằng chứng trước khi bật.

Đây là **điểm giao giữa governance và code**: role names không chỉ để viết trên slide mà phải tạo hành động kiểm chứng được.

### 23.2. Definition of Done rút gọn

```text
[ ] Purpose được xác định và có owner
[ ] Data Owner xác nhận fields / source / retention need
[ ] Privacy review và legal obligations được xử lý theo phạm vi
[ ] Recipients / transfers / notice / choice được cập nhật khi cần
[ ] DTO / authorization / minimization đã được test
[ ] Rights workflow và lifecycle đã được xác định
[ ] Residual privacy risk có owner và bằng chứng
[ ] Release được phê duyệt theo governance
```

**Không dùng checkbox để thay thế việc review nội dung**. Nếu một ô thiếu nhưng nghĩa vụ vẫn cần, phải có action và người chịu trách nhiệm; nếu một nghĩa vụ không áp dụng, ghi lý do thay vì đánh dấu giả.

## 24. Khi một người kiêm Privacy Owner và Data Owner

Ở startup hoặc nhóm nhỏ, đôi khi một người vừa quản lý sản phẩm vừa quản lý dữ liệu và quyền riêng tư. Điều đó không mặc nhiên bị cấm trong mọi bối cảnh, nhưng có những rủi ro cần kiểm soát.

### 24.1. Vấn đề cần đánh giá

- Người đó tự đề xuất mở rộng thu thập và tự quyết rằng không có rủi ro?
- Có đủ năng lực chuyên môn về quyền riêng tư và luật liên quan không?
- Có đầu mối tư vấn pháp lý khi cần không?
- Ai kiểm tra quyết định có tác động cao hoặc ngoại lệ quyền?
- Ai thay thế khi họ nghỉ hoặc không có mặt?
- Nếu họ đồng thời giữ vai trò DPO theo luật, có yêu cầu độc lập hoặc xung đột lợi ích nào phải tránh?

### 24.2. Cách tổ chức tối thiểu

- **Ghi hai vai trò và phạm vi riêng** trong assignment register.
- Sử dụng **template đánh giá với căn cứ và bằng chứng**, không chỉ nhận định chủ quan.
- Dùng reviewer độc lập hoặc cấp phê duyệt khác cho quyết định rủi ro cao, theo governance.
- Tách quyền sửa nội dung đánh giá khỏi quyền ký phê duyệt khi cần.
- Thuê hoặc tham vấn chuyên môn theo điều kiện thực tế, nhất là với dữ liệu nhạy cảm.
- Xác định người thay thế và cách bảo toàn continuity.

Không nên dựng một bộ máy phức tạp vượt quá nhu cầu, nhưng **không được bỏ nguyên tắc trách nhiệm rõ và kiểm soát xung đột** chỉ vì doanh nghiệp nhỏ.

## 25. Quy trình thay owner và chuyển giao trách nhiệm

Thay đổi nhân sự là một trong những nguyên nhân khiến retention, DSAR và sharing risk bị bỏ quên.

### 25.1. Handover checklist

1. Liệt kê các data domain và processing activity mà người cũ sở hữu.
2. Gắn người/nhóm thay thế, phạm vi thẩm quyền và ngày hiệu lực.
3. Xác định những PIA/DPIA, rủi ro và ngoại lệ chưa hoàn thành.
4. Xác định DSAR đang mở, deadline, vendor responses còn chờ.
5. Bàn giao notice/version, retention schedule, data sharing register, incident follow-up.
6. Cập nhật quyền trên registry, issue tracker, hệ thống phê duyệt và kho dữ liệu.
7. Thu hồi quyền cũ sau thời điểm phù hợp, tránh mất continuity hoặc để quyền dư.
8. Người mới xác nhận đã đọc và chấp nhận các trách nhiệm, biết kênh escalation.
9. Cập nhật RACI và thử một luồng quan trọng: yêu cầu xóa, đổi vendor hoặc mở purpose.
10. Lưu lịch sử bàn giao đủ cần, không lưu vô hạn dữ liệu định danh chỉ vì audit.

### 25.2. Khi không tìm được người thay thế

Một hoạt động có dữ liệu cá nhân quan trọng nhưng owner vắng mặt cần được **escalate** tới cấp quản lý được chỉ định để phân công tạm thời. Không tự động coi “không còn owner” là lý do xóa mọi chứng từ hoặc bỏ qua yêu cầu quyền; cũng không tiếp tục triển khai mục đích mới như không có chuyện gì.

Quy tắc hợp lý là **ngừng mở rộng xử lý chưa được review**, bảo toàn những điều kiện vận hành và nghĩa vụ hiện có trong phạm vi được phép, giải quyết khoảng trống owner có người chịu trách nhiệm và mốc xử lý.

## 26. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Privacy Owner chịu hết mọi trách nhiệm privacy” | Product/Data/Engineering không thực thi phần của mình | RACI theo hoạt động và bằng chứng |
| “Data Owner là chủ sở hữu pháp lý của dữ liệu cá nhân” | Lạm quyền dùng/chia sẻ ngoài mục đích | Phân biệt phân công nội bộ với vai trò pháp lý |
| “Data Owner = database admin” | Chỉ quản lý kỹ thuật, không xác định mục đích | Giao người có thẩm quyền nghiệp vụ; Custodian riêng |
| “Có DPO là công ty đã tuân thủ” | Trách nhiệm tổ chức không được thực thi | Cơ chế owner, quyết định, điều kiện, kiểm thử |
| DPO phê duyệt mọi mục đích do chính họ quyết định | Có thể xung đột với chức năng độc lập | Rà soát luật, phân quyền và vai trò tư vấn/giám sát |
| Một hàng RACI có nhiều A không phân định | Không có người chịu trách nhiệm kết quả | Chỉ định A cho quyết định trong phạm vi rõ |
| Không có R thực thi biện pháp | Control tồn tại trên giấy | Custodian/Engineering được giao và kiểm thử |
| Owner là nhóm chung không có đầu mối | Không ai nhận việc khi khẩn cấp | Principal/role đang hoạt động và escalation |
| Chỉ một owner cho trường email ở mọi mục đích | Dùng chéo cho tiếp thị/giao dịch | Mapping data domain + processing purpose |
| Owner tự viết `APPROVED` trong YAML | Vượt kiểm soát thẩm quyền | Approval workflow có xác thực/quyền |
| Căn cứ pháp lý là chuỗi `LEGAL_OK` | Không thể chứng minh điều kiện | Tham chiếu review, thời điểm và phạm vi |
| Data Owner muốn giữ vô thời hạn cho analytics | Tăng rủi ro, thiếu giới hạn thời gian | Retention theo mục đích và nhu cầu được xác minh |
| Privacy chỉ sửa policy không xem hệ thống | Notice không khớp SDK/queue/vendor | Network, integration và data flow tests |
| Xóa trên DB chính rồi báo DSAR hoàn thành | Bản sao/bên nhận vẫn còn xử lý | Tracking kết quả theo từng kho và ACK |
| Đổi vendor không cập nhật owner/risk | Thiếu đánh giá địa bàn, phạm vi, nhà thầu phụ | Change review có trách nhiệm |
| Mất owner khi nhân sự nghỉ | Privacy risk, DSAR và retention bị treo | Handover và cảnh báo owner gap |
| Chấp nhận rủi ro để bỏ qua quy định bắt buộc | Nghĩa vụ không được đáp ứng | Dừng/khắc phục, review pháp lý |
| Dùng KPI số phiếu ký làm thước đo chính | Đẹp dashboard nhưng control không chạy | Bằng chứng test và kết quả quyền thực tế |

## 27. Bài tập tình huống

### Bài tập 1 — Tranh chấp trường dữ liệu bắt buộc

**Bối cảnh:** Nhóm Product yêu cầu `dateOfBirth`, `address`, `phone` để đăng ký nhận vé điện tử, dù chỉ cần email và mã đăng ký cho chức năng cơ bản.

**Yêu cầu:** Phân vai Data Owner, Privacy Owner, Product Owner và Engineering. Viết câu hỏi đánh giá tính cần cho từng trường; mô tả ai đề xuất, ai review và ai triển khai quyết định.

*Gợi ý:* Tách chức năng bắt buộc và tùy chọn; không suy trường có sẵn là cần. Nếu có yêu cầu tuổi thực sự, cân nhắc xác minh điều kiện thay vì thu ngày sinh đầy đủ.

### Bài tập 2 — Dùng email giao dịch cho bản tin

**Bối cảnh:** Marketing muốn gửi quảng cáo cho tất cả người từng nhận vé; Data Owner nói “email là dữ liệu của phòng tôi”.

**Yêu cầu:** Chỉ ra giới hạn của tuyên bố đó. Thiết kế quá trình đánh giá mục đích, thông báo, lựa chọn nếu cần, data contract và owner cho sender.

*Gợi ý:* Phân biệt giao vé và bản tin; rà soát căn cứ theo luật áp dụng, consent state theo purpose nếu dựa vào đồng ý, kiểm tra tại thời điểm gửi và quyền rút.

### Bài tập 3 — Chia sẻ với đối tác AI

**Bối cảnh:** Một hệ thống hỗ trợ muốn chuyển toàn bộ ticket chứa email, địa chỉ, lịch sử thanh toán và ghi chú sức khỏe cho đối tác AI để tóm tắt.

**Yêu cầu:** Lập RACI tối thiểu, nêu dữ liệu nào có thể bỏ hoặc giảm, ai đánh giá vai trò bên nhận và các điều kiện nào phải hoàn tất trước khi bật.

*Gợi ý:* Không dùng trực tiếp `SupportTicketEntity`; xem khả năng xử lý nội bộ hoặc loại trường nhạy cảm; rà soát bên nhận, hợp đồng, địa bàn, retention và PIA/DPIA khi cần.

### Bài tập 4 — DSAR có ngoại lệ retention

**Bối cảnh:** Khách yêu cầu xóa tài khoản, một chứng từ phải giữ theo nghĩa vụ đã được xác minh nhưng dữ liệu bản tin không còn cần. Vendor gửi mail chưa xác nhận xóa.

**Yêu cầu:** Phân vai xử lý từng tập dữ liệu, giải thích tại sao không thể gắn `COMPLETED` ngay khi job gửi vendor được tạo.

*Gợi ý:* Data Owner biết mục đích/chứng từ; Privacy điều phối, Legal xem ngoại lệ, Engineering xử lý, Vendor theo dõi ACK, phản hồi trung thực.

### Bài tập 5 — DPO và xung đột lợi ích

**Bối cảnh:** Một công ty định giao người phụ trách quyết định tất cả mục đích marketing đồng thời giữ vị trí DPO, và yêu cầu họ tự ký xác nhận việc thu thập của mình hoàn toàn phù hợp.

**Yêu cầu:** Giải thích điểm có thể tạo xung đột, phân biệt DPO với Privacy Owner, đề xuất cơ chế quyết định và giám sát.

*Gợi ý:* Vai trò và yêu cầu độc lập phụ thuộc luật áp dụng; không tự giả định cấm mọi kiêm nhiệm, cũng không cho một người tự giám sát quyết định có xung đột theo điều kiện luật.

### Bài tập 6 — Owner nghỉ việc và vendor đổi địa bàn

**Bối cảnh:** Data Owner của `customer_contact` nghỉ việc đúng lúc nhà cung cấp CRM chuyển nơi lưu dữ liệu và thêm subprocessor.

**Yêu cầu:** Đề xuất handover plan, chủ thể chịu trách nhiệm tạm, checklist thay đổi và trigger rà soát privacy.

*Gợi ý:* Assignment register, ngày hiệu lực, quyền truy cập, người duyệt, nơi nhận, điều kiện chuyển dữ liệu, notice, retention và kế hoạch nếu thiếu owner.

### Bài tập 7 — Leaderboard cho học viên nhỏ tuổi

**Bối cảnh:** Nền tảng học tập mặc định công khai điểm, nickname và lớp. Product muốn tăng tương tác, Data Owner muốn dễ so sánh kết quả, Privacy Owner lo tổn hại với học viên.

**Yêu cầu:** Viết risk statement, một phương án ít xâm lấn hơn, RACI và ít nhất năm tiêu chí test.

*Gợi ý:* Public-by-default, liên kết nickname với người thật, người xem theo lớp, tuổi, API/search, cache, quyền và khả năng rút chia sẻ.

### Bài tập 8 — Chứng minh governance hoạt động

**Bối cảnh:** Dashboard báo tất cả dataset đều có Data Owner, nhưng log API cho thấy dữ liệu không có trong notice đã được gửi qua một SDK; một số DSAR chờ vendor nhiều tuần.

**Yêu cầu:** Nêu vì sao chỉ số owner coverage không đủ; đề xuất các chỉ số bổ sung, bằng chứng cần thu và người chịu trách nhiệm khắc phục.

*Gợi ý:* Đối soát network với processing/sharing register, kiểm tra owner thực, notice, data minimization, SDK gate, trạng thái DSAR và control evidence.

### Bài tập 9 — Thiết kế mô hình cho startup nhỏ

**Bối cảnh:** Nhóm có một Product Lead, hai kỹ sư, một người phụ trách vận hành, không có phòng Privacy chuyên trách. Sản phẩm xử lý email, tiến độ học và log thiết bị.

**Yêu cầu:** Thiết kế mô hình phân vai tối thiểu nhưng không bỏ kiểm soát, nêu các quyết định cần reviewer ngoài nhóm hoặc escalation khi có rủi ro cao.

*Gợi ý:* Một người có thể nhiều nhiệm vụ nhưng vẫn giữ các vai trò riêng trên hồ sơ; kiểm tra xung đột và điều kiện DPO theo luật áp dụng, sử dụng template review và điểm kiểm soát bắt buộc.

## 28. Checklist triển khai Privacy Owner và Data Owner

- [ ] Mỗi miền/tập dữ liệu cá nhân có **Data Owner được chỉ định, còn hiệu lực và hiểu trách nhiệm**.
- [ ] Mỗi hoạt động xử lý có **Processing Owner** và đầu mối Privacy review rõ ràng.
- [ ] Có định nghĩa nội bộ cho Privacy Owner/Data Owner, quyền quyết định, phạm vi và kênh escalation.
- [ ] Phân biệt rõ owner nội bộ với controller/processor/DPO theo luật thực sự áp dụng.
- [ ] Không giao DPO tự quyết và tự giám sát mục đích khi điều đó gây xung đột theo luật.
- [ ] RACI chỉ rõ A/R/C/I cho mục đích, field, notice, sharing, retention, rights, incident và risk.
- [ ] Có data inventory/catalog theo domain, field, data subject groups và bản sao.
- [ ] Mỗi processing activity có purpose, căn cứ/điều kiện được review và owner chịu trách nhiệm.
- [ ] Có purpose-to-field mapping để không tự thu dữ liệu thừa hoặc sử dụng chéo mục đích.
- [ ] Privacy Owner và Data Owner cùng review thay đổi mục đích, field, SDK, bên nhận và retention.
- [ ] Privacy notice/lựa chọn được cập nhật khi cần và khớp luồng xử lý thật.
- [ ] Quyền truy cập theo nhiệm vụ, đối tượng, tenant, field và thời gian được Engineering/Security kiểm chứng.
- [ ] API/DTO, queue, log, analytics, SDK, archive, backup và nhà cung cấp có owner và giới hạn cụ thể.
- [ ] Retention schedule có Data Owner cho nhu cầu nghiệp vụ, Records/Legal xác minh ngoại lệ và Custodian thực thi.
- [ ] DSAR có đầu mối tiếp nhận, data owner cho từng tập, workflow xử lý tại bên nhận và trạng thái trung thực.
- [ ] Privacy risk register có owner, control owner, evidence, rủi ro còn lại và trigger rà soát.
- [ ] Có screening PIA/DPIA hoặc đánh giá tương ứng theo luật/mức rủi ro khi áp dụng.
- [ ] Vendor sharing có người chịu trách nhiệm hợp đồng, onward transfer, lưu/xóa và quyền.
- [ ] Không cho người đề xuất tự gắn `APPROVED` ngoài quy trình và thẩm quyền.
- [ ] Nếu bất đồng, có quyết định được giải thích; nghĩa vụ bắt buộc không bị ghi đè bởi risk acceptance.
- [ ] Có quy trình bàn giao khi owner thay đổi, thu hồi quyền cũ và giữ continuity.
- [ ] Có kiểm thử thực tế: exact-field response, object authorization, SDK network, consent, retention, DSAR, restore.
- [ ] KPI phản ánh **kết quả vận hành**, không chỉ tỷ lệ bảng có gắn tên owner.
- [ ] Hồ sơ governance cũng được phân quyền, tối thiểu hóa và lưu theo thời hạn phù hợp.

## 29. Tổng kết

1. **Data Owner** chịu trách nhiệm nghiệp vụ đối với một tập/miền dữ liệu: mục đích, sự cần thiết, chất lượng, người cần truy cập, bên nhận và vòng đời theo phạm vi được giao.
2. **Privacy Owner** chịu trách nhiệm chương trình/kiểm soát privacy: nguyên tắc, rủi ro, minh bạch, quyền và phối hợp đánh giá; không tự thay thế Data Owner hay Engineering.
3. **Owner nội bộ không đồng nghĩa controller/processor/DPO theo pháp luật.** Nghĩa vụ của tổ chức có vai trò pháp lý không biến mất khi đã bổ nhiệm một cá nhân.
4. **Quyết định phải có thẩm quyền và bằng chứng.** Một tên người, một YAML `APPROVED` hoặc một checklist đã tick không chứng minh căn cứ và kiểm soát hợp lệ.
5. **RACI gắn trách nhiệm với người thực thi và người quyết định**, có cơ chế tham vấn và escalation khi gặp bất đồng.
6. **Privacy by Design đòi cả hai vai trò phối hợp xuyên vòng đời**: ít thu, đúng mục đích, chia sẻ hạn chế, lưu/xóa đúng, và thực hiện quyền của chủ thể.
7. **Governance tốt phải hoạt động khi hệ thống thay đổi**: thêm SDK/vendor, đổi mục đích, thay nhân sự, incident hoặc yêu cầu quyền; không phải chỉ phân công một lần.

> **Câu hỏi code review và design review quan trọng nhất:** “Đối với *trường dữ liệu này* và *mục đích này*, ai có thể giải thích tại sao cần xử lý, ai xác nhận giới hạn quyền riêng tư, ai có quyền phê duyệt, ai thực thi trong code, ai kiểm chứng kết quả — và khi một trong những người đó không còn giữ vai trò, hệ thống vẫn bảo đảm trách nhiệm ra sao?”
