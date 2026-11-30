# Chia sẻ nội bộ và chia sẻ bên ngoài

> **Chương:** Chia sẻ và tiết lộ dữ liệu  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Hiểu và quản trị các hoạt động cho phép cá nhân, nhóm, hệ thống hoặc tổ chức khác tiếp cận dữ liệu cá nhân: từ trao đổi giữa phòng ban đến chuyển cho nhà cung cấp, đối tác, cơ quan có thẩm quyền hay công khai trên Internet. Phân biệt nguồn dữ liệu, bên nhận, mục đích, vai trò, cơ sở/điều kiện xử lý; áp dụng giới hạn truy cập, tối thiểu hóa, minh bạch, hợp đồng, kiểm chứng kỹ thuật, lưu giữ/xóa và trách nhiệm giải trình.

Một nền tảng học tập lưu tên, email, tiến độ học và yêu cầu hỗ trợ. Đội sản phẩm muốn chia tiến độ học cho bộ phận chăm sóc khách hàng để hỗ trợ học viên. Đội tiếp thị muốn nhận email để quảng bá khóa mới. Một công ty đối tác xin danh sách học viên hoàn thành khóa để cấp chứng nhận. Nhà cung cấp phân tích muốn được cấp API theo dõi sự kiện. Nhân viên hỗ trợ định gửi một tệp CSV cho đồng nghiệp qua nhóm chat để xử lý một trường hợp phức tạp.

Các yêu cầu trên đều có thể được gọi chung là **“chia sẻ dữ liệu”**, nhưng chúng không giống nhau về **mục đích, bên nhận, quyền truy cập, phạm vi, cơ sở/điều kiện xử lý, minh bạch, hợp đồng, rủi ro và thời hạn giữ**. Chỉ một câu “dữ liệu vẫn ở trong công ty” hoặc “đối tác đã ký bảo mật” không đủ để kết luận hoạt động phù hợp.

Một quy trình tốt phải trả lời được bảy câu hỏi:

1. **Ai** là người hoặc tổ chức nhận dữ liệu, với vai trò thực tế gì?
2. **Dữ liệu nào** được tiếp cận, ở độ chi tiết và khối lượng nào?
3. **Để làm gì**, khác gì mục đích thu thập ban đầu?
4. **Dựa trên điều kiện nào**, và ai có thẩm quyền phê duyệt?
5. **Qua kênh nào**, với khả năng xem, tải, kết hợp và chia sẻ tiếp ra sao?
6. **Giữ bao lâu**, có thể đính chính, hạn chế hoặc xóa ở những đâu?
7. **Chứng minh thế nào** rằng thông báo, quyền, kiểm soát và những cam kết đã được thực hiện?

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, chia sẻ nội bộ và bên ngoài phải được nhìn như một phần của **toàn bộ vòng đời dữ liệu cá nhân**: xác định mục đích, giảm thu thập/chia sẻ, thông báo minh bạch, quyền của chủ thể, Privacy by Design, kiểm soát lưu giữ/xóa và đánh giá tác động đến quyền riêng tư.

> **Lưu ý pháp lý:** Thuật ngữ controller, processor, joint controller, recipient, disclosure và transfer có định nghĩa, điều kiện và hậu quả khác nhau theo từng hệ thống luật. Bài học dùng một số khái niệm quen thuộc từ GDPR như ví dụ phân tích, **không mặc định GDPR áp dụng tại Việt Nam hay mọi hoạt động được phép chỉ bằng hợp đồng hoặc sự đồng ý**. Khi áp dụng thực tế phải xem pháp luật Việt Nam hiện hành nếu liên quan, pháp luật các nơi xử lý dữ liệu, vai trò của từng bên, nghĩa vụ bảo vệ dữ liệu, chuyển dữ liệu, thông báo và thẩm quyền cung cấp. Đây là tài liệu đào tạo và vận hành, không phải tư vấn pháp lý.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **truy cập nội bộ**, **chia sẻ giữa nhóm/hệ thống**, **chia sẻ ra bên ngoài**, **tiết lộ** và **công khai**.
2. Giải thích vì sao tổ chức là cùng một pháp nhân **không tự cho phép mọi nhân viên hay phòng ban xem mọi dữ liệu**.
3. Phân biệt người nhận là **nhân viên được ủy quyền, processor, controller độc lập, các bên cùng kiểm soát, vendor/subprocessor, cơ quan nhận dữ liệu hoặc công chúng** theo hoạt động và luật áp dụng.
4. Xác định mục đích, tính cần thiết, cơ sở/điều kiện xử lý và cách minh bạch trước khi cho người khác tiếp cận dữ liệu.
5. Giới hạn dữ liệu theo nguyên tắc **need-to-know, least privilege, purpose limitation và data minimization**.
6. Đánh giá chia sẻ qua **dashboard, CSV, email, API, webhook, SDK, cloud, truy cập hỗ trợ từ xa, AI hoặc cơ chế đồng bộ**.
7. Thiết kế quy trình duyệt bên nhận, hợp đồng/thoả thuận phù hợp, giới hạn chia sẻ tiếp, thời hạn lưu, xử lý quyền và sự cố.
8. Xác định những điểm cần sàng lọc **PIA/DPIA**, đánh giá chuyển dữ liệu xuyên biên giới hoặc điều kiện pháp lý đặc thù.
9. Thực thi kiểm soát kỹ thuật như **authorization theo đối tượng/tenant, field allowlist, giới hạn export, credential riêng, audit và egress control**.
10. Xử lý các tình huống gửi nhầm, chia sẻ quá phạm vi, vendor đổi mục đích, rút lại lựa chọn, sửa/xóa dữ liệu và yêu cầu từ bên ngoài.

## 2. Từ vựng cơ bản: truy cập, chia sẻ, tiết lộ và công khai

### 2.1. Truy cập (access)

Một người, ứng dụng hoặc hệ thống **có thể đọc, sử dụng hoặc tác động** đến dữ liệu. Truy cập không nhất thiết tạo bản sao: một nhân viên có thể xem hồ sơ qua dashboard, một service có thể đọc qua API hoặc một nhà thầu xem màn hình hỗ trợ từ xa.

**Điểm cần nhớ:** Cho phép người khác **xem** dữ liệu cũng có thể là hoạt động xử lý cần kiểm soát, dù không tải xuống hoặc gửi một tệp.

### 2.2. Chia sẻ (sharing)

Cho một người, nhóm, hệ thống hoặc tổ chức khác quyền tiếp cận hoặc nhận dữ liệu trong một phạm vi xử lý. Chia sẻ có thể diễn ra:

- Trong một phòng ban hoặc giữa các phòng ban.
- Giữa các dịch vụ kỹ thuật cùng tổ chức.
- Giữa các công ty trong một tập đoàn.
- Với nhà cung cấp xử lý thay mặt.
- Với đối tác sử dụng cho mục đích riêng được xác định.
- Với cá nhân liên quan hoặc người đại diện hợp lệ.

**“Chia sẻ” là mô tả thực tế**, không tự cho biết hoạt động có hợp pháp, cần consent hay có chuyển controller hay không.

### 2.3. Tiết lộ (disclosure)

Trong ngôn ngữ quản trị, **tiết lộ** thường nhấn mạnh việc làm dữ liệu được biết đến hoặc sẵn có cho một bên khác. Nó có thể là:

- **Được phép và có kiểm soát**, ví dụ cung cấp thông tin trong phạm vi yêu cầu hợp lệ của một chủ thể.
- **Ngoài phạm vi hoặc trái phép**, ví dụ gửi hồ sơ cho sai địa chỉ email.
- **Công khai**, ví dụ một endpoint không yêu cầu xác thực hiển thị hồ sơ.

Không nên mặc định rằng từ “tiết lộ” luôn đồng nghĩa **sự cố rò rỉ**. Một số hình thức tiết lộ là hoạt động xử lý hợp lệ khi đáp ứng điều kiện tương ứng; một số khác cần được báo và ứng phó như sự cố.

### 2.4. Công khai (publication)

Khi dữ liệu có thể được một tập người nhận rộng hoặc không xác định xem, sao chép hay lưu lại, **khả năng kiểm soát hậu quả thường giảm**. Ví dụ bảng thành tích có tên thật mở cho mọi người có liên kết hoặc API public chứa hồ sơ. Cần phân biệt:

- Người dùng chủ động chọn hiển thị một số trường, có thông tin và điều kiện xử lý phù hợp.
- Hệ thống tự công khai theo mặc định.
- Công khai do cấu hình quyền sai.

**Có link khó đoán không đồng nghĩa đã giới hạn người có quyền.** Người nhận có thể chuyển tiếp link, và URL có thể xuất hiện trong lịch sử trình duyệt, log hay referrer.

### 2.5. “Chuyển dữ liệu” có nhiều nghĩa

Trong kỹ thuật, chuyển có thể chỉ là **copy hoặc truyền dữ liệu**. Trong pháp luật, một số thuật ngữ như **chuyển dữ liệu ra nước ngoài** có điều kiện riêng. Không được dùng các khái niệm này hoán đổi mà không xem định nghĩa pháp lý.

### 2.6. Một bảng so sánh nhanh

| Tình huống | Bên có thể tiếp cận | Đây có phải vấn đề chia sẻ/tiết lộ cần quản trị? |
| --- | --- | --- |
| Nhân viên xem hồ sơ theo nhiệm vụ | Người thuộc tổ chức | Có: cần mục đích, quyền và audit phù hợp |
| Cấp quyền dashboard cho toàn công ty | Nhiều nhân viên không chắc có nhu cầu | Có: nguy cơ chia sẻ nội bộ quá rộng |
| Backend gọi CRM vendor | Nhà cung cấp | Có: cần xem vai trò, dữ liệu, hợp đồng và luồng thực tế |
| Marketing gửi CSV tới đối tác | Tổ chức ngoài | Có: cần xem mục đích, điều kiện, phạm vi, bên nhận và retention |
| Người dùng tải dữ liệu của chính mình | Chủ thể dữ liệu | Có: cần xác minh, bảo vệ gói và quyền của người khác |
| Công bố danh sách hoàn thành khóa | Một nhóm hoặc công chúng | Có: cần xem phạm vi, lựa chọn, khả năng sao chép và hậu quả |
| Gửi nhầm email cho người khác | Người nhận không được phép | Có: có thể là sự cố dữ liệu cần xử lý |

## 3. Chia sẻ nội bộ không phải “vùng miễn quy tắc”

### 3.1. Cùng pháp nhân không có nghĩa cùng nhu cầu

Một bộ phận thanh toán có thể cần thông tin hóa đơn; Support có thể cần trạng thái giao dịch; Product cần số liệu tổng hợp về hiệu quả tính năng; Marketing muốn thực hiện chiến dịch. **Cùng làm trong tổ chức không tạo nhu cầu mặc định để xem mọi trường hoặc mọi mục đích**.

Một công ty có thể có nhiều đội:

| Nhóm | Nhu cầu ví dụ | Dữ liệu có thể không cần |
| --- | --- | --- |
| Support | Trạng thái tài khoản, mã ticket, lỗi kỹ thuật | Lịch sử sức khỏe hoặc toàn bộ tài chính ngoài phạm vi |
| Billing | Mã hóa đơn, giao dịch và chứng từ cần thiết | Nội dung chat cá nhân không liên quan |
| Learning operations | Tiến độ học của lớp được phụ trách | Mọi lớp khác và toàn bộ dữ liệu hành vi quảng cáo |
| Product analytics | Số liệu sử dụng tính năng, tỷ lệ hoàn thành | Danh sách tên thật và địa chỉ nếu chỉ cần thống kê |
| Security | Sự kiện bảo mật và chỉ báo liên quan | Toàn bộ nội dung thư riêng khi không cần cho điều tra |
| Marketing | Dữ liệu trong phạm vi mục đích tiếp thị được phép | Dữ liệu nhạy cảm hoặc chi tiết học tập không cần |

Bảng là ví dụ chức năng, không tự quyết định quyền cụ thể. **Nhu cầu phải được đánh giá trong ngữ cảnh**, không suy từ tên phòng ban.

### 3.2. Nguyên tắc need-to-know

Người dùng nội bộ chỉ được tiếp cận những dữ liệu **cần cho nhiệm vụ hợp lệ đang thực hiện**. “Tôi có tài khoản quản trị” không phải lý do để tra cứu hồ sơ của bạn bè, đồng nghiệp, người nổi tiếng hoặc một người dùng không liên quan ticket.

### 3.3. Nguyên tắc least privilege

Cấp đúng quyền:

- Chỉ xem những trường liên quan.
- Chỉ thao tác đọc/sửa/xóa/xuất cần thiết.
- Chỉ trong nhóm dữ liệu hoặc tenant được giao.
- Chỉ trong thời hạn cần thiết.
- Có giới hạn export và truy cập hàng loạt.
- Thu hồi khi chuyển vai trò, nghỉ việc hoặc dự án kết thúc.

Không nhất thiết mọi người phải được xem cùng một thông tin ở mọi thời điểm; **quyền theo đối tượng, trạng thái công việc và mục đích** có thể quan trọng hơn vai trò chung.

### 3.4. Nội bộ qua email và chat vẫn là chia sẻ

Một nhân viên gửi cả danh sách khách hàng cho đồng nghiệp qua email nội bộ để nhờ kiểm tra một bản ghi. Dù người nhận là nhân viên, hành động đó tạo **bản sao mới** trong hộp thư, chỉ mục tìm kiếm, backup và có thể cả thiết bị di động. Nếu chỉ cần mã ticket hoặc một bản ghi đã che thông tin, gửi toàn bộ file thường không tương xứng.

### 3.5. Dashboard, BI và kho phân tích nội bộ

Một dashboard có thể chứa tên người dùng trong những bảng chi tiết, dù màn hình chính chỉ hiển thị biểu đồ tổng hợp. Người được cấp quyền có thể tải raw data hoặc tạo bộ lọc với nhóm một người. Cần đánh giá:

- Quyền drill-down và export.
- Nhóm dữ liệu ít người, nguy cơ suy luận.
- Hệ thống BI có tích hợp vendor/cloud hoặc trợ lý AI không.
- Mục đích của truy vấn và retention của bản sao kết quả.
- Quyền theo khu vực, dự án, lớp hoặc tenant.

**Đưa dữ liệu vào data warehouse nội bộ không tự làm phát sinh quyền sử dụng cho mục đích chưa xác định.**

### 3.6. Break-glass và quyền khẩn cấp

Trong sự cố, SRE hoặc Security có thể cần quyền mở rộng. Quyền nên được cấp **có điều kiện, theo thời hạn, có audit và được rà soát**. Khẩn cấp không đồng nghĩa được dùng dữ liệu cho mục đích cá nhân hoặc tự chuyển cho người ngoài.

### 3.7. Audit truy cập không được biến thành kho PII mới

Audit có thể ghi ai, thời điểm, mục đích/ticket, tài nguyên, thao tác và kết quả ở mức cần để giải trình. Không nên ghi toàn bộ payload, mật khẩu, token hoặc nội dung hồ sơ nhạy cảm khi chỉ cần mã tham chiếu.

## 4. Chia sẻ giữa các hệ thống nội bộ

### 4.1. Microservice cũng có ranh giới mục đích

Một hệ thống có thể gồm:

- Account service có email và trạng thái tài khoản.
- Learning service có lịch sử bài học.
- Payment service có giao dịch.
- Recommendation service có dữ liệu gợi ý.
- CRM/support service có ticket và kênh liên hệ.

Việc cùng triển khai dưới một domain hoặc cùng cloud account không tự làm mọi service có quyền đọc mọi bảng. Cần mô tả **mục đích, trường cần, consumer được phép và vòng đời bản sao**.

### 4.2. Đẩy sự kiện (event) không có nghĩa được đẩy toàn bộ hồ sơ

Khi phát sự kiện **CourseCompleted**, bên tiêu thụ có thể chỉ cần:

- Mã tham chiếu người học trong phạm vi cho phép.
- Mã khóa học, mốc hoàn thành.
- Trạng thái cần thực hiện nghiệp vụ.

Không nhất thiết cần email, số điện thoại, địa chỉ, bản ghi điểm chi tiết hoặc nội dung chat. Nếu nhiều consumer dùng cùng một event, **việc thêm trường có thể làm nhiều bên nhận dữ liệu hơn dự kiến**.

### 4.3. API nội bộ không tự an toàn

API gọi trong private network vẫn phải xác thực và phân quyền theo service, tài nguyên và mục đích. Một lỗi kiểm tra tenant có thể làm service A đọc dữ liệu của khách B; gateway nội bộ không thay kiểm tra quyền ở server.

### 4.4. Event bus và queue chứa bản sao

Dữ liệu có thể còn tại message retention, dead-letter queue, replay log, consumer cache hoặc APM. Khi người dùng rút lại lựa chọn, sửa/xóa dữ liệu hoặc khi mục đích kết thúc, cần biết **dữ liệu đang có trong những hàng đợi và bộ tiêu thụ nào**.

### 4.5. Hạn chế quyền dùng lại giữa mục đích

Một consumer nhận event để cấp chứng chỉ không nên tự dùng event đó cho tiếp thị nếu mục đích phụ chưa được đánh giá. **Khả năng truy cập dữ liệu không đồng nghĩa có điều kiện dùng cho mọi mục đích**.

## 5. Chia sẻ bên ngoài: nhiều loại bên nhận khác nhau

### 5.1. Nhà cung cấp xử lý thay mặt (processor)

Một tổ chức có thể thuê hạ tầng cloud, tổng đài, email, lưu trữ hoặc công cụ quản lý hỗ trợ để xử lý dữ liệu trong phạm vi chỉ dẫn và điều kiện phù hợp. Trong những khung luật sử dụng thuật ngữ **processor**, vai trò phụ thuộc **ai quyết định mục đích/phương tiện thiết yếu và bản chất hoạt động**, không chỉ tên hợp đồng.

Ví dụ một nhà cung cấp gửi email giao dịch theo danh sách được tổ chức cấp có thể thực hiện chức năng processor đối với hoạt động đó. Nhưng nếu họ **tự dùng danh sách cho mục đích quảng cáo riêng**, cần đánh giá lại vai trò và tính phù hợp của việc dùng dữ liệu; không thể gọi tất cả mục đích là “xử lý thay mặt” chỉ bằng nhãn hợp đồng.

### 5.2. Controller độc lập

Một bên nhận có thể tự quyết định mục đích và cách xử lý trong phạm vi luật cho phép. Ví dụ một đối tác dịch vụ tiếp nhận dữ liệu phục vụ nghĩa vụ riêng có thể có vai trò độc lập. Khi đó phải xem:

- Vì sao được chuyển.
- Mục đích của mỗi bên.
- Cơ sở/điều kiện xử lý và thông tin đối với chủ thể.
- Quyền của cá nhân sau khi dữ liệu đến bên nhận.
- Giới hạn chia sẻ tiếp và nghĩa vụ thông tin/phối hợp.

**Hợp đồng giữa hai bên không tự tạo căn cứ hợp pháp cho việc chuyển dữ liệu từ bên gửi.**

### 5.3. Các bên cùng kiểm soát (joint controllers)

Trong một số khuôn khổ, khi nhiều bên **cùng xác định mục đích và phương tiện thiết yếu** của cùng hoạt động xử lý, có thể phát sinh nghĩa vụ liên quan đến các bên cùng kiểm soát. Không được suy rằng cứ ký hợp tác hay cùng truy cập dashboard là tự động thuộc nhóm này; cần xem **quyết định thực tế của từng bên đối với hoạt động cụ thể**.

### 5.4. Nhà xử lý phụ (subprocessor)

Một processor có thể dùng các nhà cung cấp khác để xử lý một phần hoạt động. Cần xem hợp đồng và luật về việc sử dụng bên phụ, quyền được phê duyệt/thông báo khi áp dụng, phạm vi dữ liệu, nơi xử lý, bảo vệ, quyền của chủ thể và cơ chế ứng phó sự cố.

### 5.5. Công ty con, công ty mẹ và doanh nghiệp cùng tập đoàn

“Cùng tập đoàn” không đồng nghĩa cùng một pháp nhân hoặc có quyền chia sẻ tự do. Có thể là chia sẻ giữa các controller hoặc processor khác nhau, có chuyển dữ liệu xuyên biên giới và mục đích độc lập. Cần xác định vai trò theo từng luồng, không chỉ nhìn thương hiệu chung.

### 5.6. Cơ quan nhà nước hoặc bên có thẩm quyền

Một yêu cầu từ cơ quan có thẩm quyền có thể có cơ sở/điều kiện riêng theo luật và nghĩa vụ của tổ chức. Support không nên tự xuất hồ sơ vì email có logo cơ quan; cần xác minh tính hợp lệ, thẩm quyền, phạm vi, căn cứ, hạn và người phê duyệt theo quy trình. Cũng không được tự động từ chối một yêu cầu hợp lệ khi pháp luật yêu cầu cung cấp.

### 5.7. Công chúng

Công khai thường có rủi ro khác biệt do **khả năng người nhận không xác định, sao chép, lập chỉ mục và chia sẻ tiếp**. Những thông tin từng “được một nhóm nhỏ xem” có thể trở nên khó thu hồi sau khi công khai; phải đánh giá riêng về mục đích, kỳ vọng và hậu quả đối với cá nhân.

## 6. Vai trò pháp lý không xác định bằng nhãn kỹ thuật

### 6.1. Câu hỏi xác định vai trò

Đối với **mỗi hoạt động**:

1. Ai quyết định vì sao dữ liệu được xử lý?
2. Ai quyết định những phương tiện thiết yếu và cách dùng tiếp?
3. Một bên có chỉ xử lý theo chỉ dẫn được phép của bên kia không?
4. Hợp đồng có phản ánh quyền quyết định thực tế không?
5. Bên nhận có tự kết hợp dữ liệu với nguồn khác hoặc khai thác mục đích riêng không?
6. Ai nhận và xử lý yêu cầu quyền, điều tra sự cố, xóa/giữ dữ liệu?
7. Có bên nào cùng xác định mục đích và phương tiện thiết yếu không?

### 6.2. Một bên có thể có nhiều vai trò trong nhiều hoạt động

Nhà cung cấp CRM có thể xử lý dữ liệu hỗ trợ **thay mặt** khách hàng trong một hoạt động, nhưng xử lý dữ liệu quản lý tài khoản khách doanh nghiệp của chính mình với vai trò khác. Không được gán một nhãn duy nhất cho **toàn bộ quan hệ thương mại** khi các hoạt động có mục đích khác nhau.

### 6.3. Bên nhận không đồng nghĩa processor

Một đơn vị vận chuyển, ngân hàng, cơ quan chức năng hoặc khách hàng cá nhân có thể nhận thông tin nhưng không nhất thiết là processor. Phải xác định vai trò bằng bản chất xử lý và luật, không áp dụng một mẫu hợp đồng processor cho mọi bên nhận.

### 6.4. Người được ủy quyền nội bộ khác tổ chức độc lập

Nhân viên hành động dưới quyền tổ chức thường có quan hệ trách nhiệm khác với một doanh nghiệp ngoài. Nhưng nhân viên vẫn cần **phạm vi ủy quyền và mục đích**; một tài khoản nhân sự trong cùng công ty không tự làm hành vi xem dữ liệu bất kỳ trở nên hợp lệ.

### 6.5. Phân vai không thay kiểm soát kỹ thuật

Ngay cả khi hợp đồng ghi bên nhận chỉ xử lý theo chỉ dẫn, nếu API cho phép họ tải toàn bộ dữ liệu và giữ vô hạn, tổ chức vẫn cần xem lại **quyền thực tế, thiết kế kỹ thuật, audit và việc xác minh cam kết**.

## 7. Mục đích, tính cần thiết và cơ sở/điều kiện xử lý

### 7.1. Mỗi luồng chia sẻ phải có mục đích cụ thể

Một mô tả tốt:

> “Chỉ chuyển mã đơn, địa chỉ giao hàng và số liên hệ giao nhận của đơn đã xác nhận cho đơn vị vận chuyển để thực hiện giao hàng; không chuyển lịch sử học tập, thông tin tiếp thị hoặc nội dung hỗ trợ.”

Mô tả kém:

> “Chia sẻ dữ liệu khách hàng với đối tác để nâng cao dịch vụ.”

Mô tả thứ hai không cho biết **ai nhận, trường nào, mục đích gì, giữ bao lâu và quyền gì**.

### 7.2. Mục đích thu ban đầu và mục đích chia sẻ

Người dùng cung cấp email để tạo tài khoản. Chia sẻ email cho email provider để gửi mã xác thực có thể có mục đích khác với chia sẻ email cho mạng quảng cáo. Không tự chuyển căn cứ/điều kiện xử lý của mục đích đăng ký thành quyền quảng cáo hoặc lập hồ sơ ngoài kỳ vọng.

### 7.3. Tối thiểu hóa dữ liệu tại bên gửi

Giới hạn:

- **Trường:** Chỉ thuộc tính thực sự cần.
- **Bản ghi:** Chỉ người/giao dịch thuộc phạm vi.
- **Độ chi tiết:** Có thể chuyển khu vực thay tọa độ chính xác không?
- **Tần suất:** Cần đồng bộ liên tục hay gửi sự kiện khi phát sinh?
- **Thời hạn:** Bên nhận cần dữ liệu trong bao lâu?
- **Quyền:** Chỉ xem một bản ghi hay phải export toàn bộ?
- **Mục đích phụ:** Có cần bên nhận dùng cho phân tích riêng không?

Nếu một bên chỉ cần xác nhận “đã đủ điều kiện nhận chứng chỉ”, có thể đánh giá phương án chuyển **cờ trạng thái** thay vì toàn bộ lịch sử học.

### 7.4. Cơ sở xử lý không tự đến từ hợp đồng chia sẻ

Hợp đồng thương mại/DPA có thể phân bổ nghĩa vụ và kiểm soát giữa các bên, nhưng **không tự thay thế cơ sở/điều kiện xử lý cần thiết đối với cá nhân**. Tùy luật áp dụng, một hoạt động có thể dựa trên điều kiện khác nhau; không có công thức “mọi chia sẻ đều cần consent” hoặc “bên ngoài chỉ cần NDA”.

### 7.5. Khi sử dụng sự đồng ý

Nếu pháp luật yêu cầu hoặc tổ chức thực sự dựa vào sự đồng ý cho một mục đích chia sẻ:

- Người dùng cần hiểu bên nhận/nhóm bên nhận và mục đích ở mức luật yêu cầu.
- Mục đích độc lập có thể cần lựa chọn riêng theo điều kiện tương ứng.
- Không coi checkbox đánh dấu sẵn hoặc hành vi chỉ xem trang là bằng chứng tự động.
- Có cách thay đổi/rút lại khi luật yêu cầu.
- Hệ thống kỹ thuật phải ngăn chia sẻ ngoài điều kiện cho phép, kể cả SDK, batch và queue.
- Không tự đổi căn cứ xử lý để né lựa chọn sau khi cá nhân rút lại mà chưa đánh giá.

**Một câu “Bằng cách sử dụng dịch vụ, bạn đồng ý mọi chia sẻ” không phải giải pháp mặc định cho mọi loại bên nhận và mục đích.**

### 7.6. Không dùng “mục đích tương thích” một cách tùy tiện

Trong các khuôn khổ cho phép đánh giá sử dụng tiếp dữ liệu theo điều kiện nhất định, cần xem quan hệ giữa mục đích, bối cảnh thu, kỳ vọng hợp lý, loại dữ liệu, hậu quả và biện pháp bảo vệ. Không đủ chỉ kết luận “đều vì lợi ích công ty” hoặc “cùng nhóm sản phẩm”.

## 8. Minh bạch: người dùng cần biết điều gì về chia sẻ?

### 8.1. Thông báo phải mô tả thực chất

Tùy luật và hoạt động, thông báo quyền riêng tư có thể cần giải thích:

- Chủ thể chịu trách nhiệm và thông tin liên hệ.
- Mục đích và cơ sở/điều kiện xử lý.
- Nhóm dữ liệu được chia sẻ.
- Bên nhận hoặc nhóm bên nhận, có mức chi tiết phù hợp.
- Chuyển dữ liệu ngoài vùng pháp lý áp dụng và bảo đảm liên quan khi cần.
- Retention hoặc tiêu chí xác định tại các bên trong phạm vi nghĩa vụ.
- Quyền của cá nhân và cách thực hiện.
- Hoạt động lập hồ sơ/quyết định tự động nếu có nghĩa vụ thông tin.
- Những thay đổi đáng kể trong bên nhận hoặc mục đích.

Không nhất thiết phải nhồi toàn bộ vào một hộp thoại; có thể dùng thông tin theo lớp, nhưng **không che một mục đích quan trọng sau nhiều đường dẫn khó tìm**.

### 8.2. Người dùng cần biết ý nghĩa của việc từ chối

Ví dụ:

> “Địa chỉ và số liên hệ giao nhận sẽ được chuyển cho bên vận chuyển để giao đơn bạn đặt. Nếu không cung cấp thông tin giao nhận cần thiết, chúng tôi có thể không thể thực hiện lựa chọn giao tận nơi. Việc sử dụng thông tin này cho mục đích tiếp thị là hoạt động khác và sẽ được xử lý theo điều kiện tương ứng.”

Đoạn này là **mẫu minh họa**, cần điều chỉnh theo điều kiện và dịch vụ thật. Nó không tự xác định sự đồng ý là căn cứ xử lý của hoạt động giao hàng.

### 8.3. Không hứa “không chia sẻ với bên thứ ba” khi thực tế dùng vendor

Một dịch vụ có thể thuê cloud, công cụ chăm sóc khách hàng và email provider. Việc họ có phải “third party” theo định nghĩa luật cụ thể hay là processor/recipient cần phân loại. Tuy nhiên lời hứa rộng “không ai ngoài công ty tiếp cận dữ liệu” là thiếu chính xác nếu nhân viên nhà cung cấp có quyền hỗ trợ truy cập hoặc hệ thống tự chuyển dữ liệu cho họ.

### 8.4. Bên nhận thay đổi thì thông báo và kiểm soát cũng phải được xem lại

Khi tích hợp thêm vendor, bật mục đích mới hoặc chuyển dữ liệu sang vùng khác, cần xem:

1. Bản đồ luồng đã thay đổi gì?
2. Vai trò và điều kiện pháp lý có đổi không?
3. Người dùng có cần được thông tin hoặc lựa chọn bổ sung không?
4. Có phải đánh giá tác động hoặc điều kiện chuyển dữ liệu không?
5. Những quyền và dữ liệu cũ của người dùng có bị ảnh hưởng không?

Sửa một dòng trong chính sách **không tự hợp thức hóa** mọi thay đổi kỹ thuật.

## 9. Nội bộ hay bên ngoài: ma trận câu hỏi quyết định

| Câu hỏi | Chia sẻ nội bộ | Chia sẻ bên ngoài |
| --- | --- | --- |
| Ai nhận? | Vai trò, nhân viên, nhóm, service | Pháp nhân, vendor, đối tác, cơ quan, cá nhân |
| Vì sao cần? | Nhiệm vụ, chức năng và mục đích được giao | Mục đích/hoạt động cụ thể của mỗi bên |
| Có quyền không? | Need-to-know, RBAC/ABAC, tenant scope | Vai trò pháp lý, hợp đồng, điều kiện, quyền kỹ thuật |
| Chuyển dữ liệu gì? | Trường/bản ghi tối thiểu, giới hạn export | Data contract, schema, số lượng, tần suất |
| Ai kiểm soát tiếp? | Owner nội bộ, IAM, audit, retention | Bên nhận, subprocessor, điều kiện chia sẻ tiếp |
| Có cần minh bạch? | Xem nghĩa vụ và kỳ vọng với hoạt động nội bộ | Xem bên nhận, mục đích, quyền và luật áp dụng |
| Lưu ở đâu? | DB, log, BI, ticket, cache | SaaS, cloud, API, tệp, nơi xử lý ở các quốc gia |
| Hết mục đích? | Thu hồi quyền, xóa/hạn lưu, đóng ticket | Chấm dứt trao đổi, xử lý tại bên nhận, xác nhận khi cần |
| Khi xảy ra sự cố? | Truy cập sai quyền, export trái phép | Chuyển nhầm, dùng sai mục đích, vendor lộ dữ liệu |

**Kết luận trung gian:** Hai nhóm khác nhau về tổ chức và cơ chế quản trị, nhưng cùng cần **mục đích, điều kiện xử lý, tính cần thiết, giới hạn, minh bạch, kiểm soát kỹ thuật và trách nhiệm giải trình**.

## 10. Lập bản đồ chia sẻ và danh mục bên nhận

### 10.1. Bắt đầu từ dữ liệu, mục đích và người dùng

Một bản đồ chia sẻ phải trả lời được:

- **Hệ thống nguồn:** Dữ liệu đến từ biểu mẫu, cảm biến, giao dịch, hồ sơ hỗ trợ hay đối tác?
- **Chủ thể:** Người mua, người học, nhân viên, người nhận quà, trẻ em hay người thứ ba?
- **Loại dữ liệu:** Định danh trực tiếp, sự kiện, nội dung riêng tư, thông tin nhạy cảm hay suy luận?
- **Mục đích nguồn:** Dữ liệu được thu và dùng ban đầu để làm gì?
- **Mục đích của bên nhận:** Bên nhận dùng để thực hiện chức năng nào, có dùng tiếp không?
- **Vai trò:** Bên nhận là đơn vị nội bộ, processor, controller độc lập hoặc thuộc loại khác theo hoạt động?
- **Luồng:** API, SDK, batch, dashboard, tệp, quyền remote hay bản sao phân tích?
- **Điều kiện:** Căn cứ/điều kiện xử lý, thông báo, hợp đồng, chuyển dữ liệu hoặc lựa chọn liên quan?
- **Retention/quyền:** Ai giữ, bao lâu, có thể sửa/xóa/hạn chế và trả lời yêu cầu không?
- **Kiểm chứng:** Làm sao biết luồng thật trùng bản đồ?

### 10.2. Ví dụ bản đồ dữ liệu nền tảng học tập

~~~mermaid
flowchart LR
    A[Người học] --> B[Account service]
    A --> C[Learning service]
    B --> D[Support CRM nội bộ]
    C --> E[Dashboard vận hành học tập]
    B --> F[Email provider giao dịch]
    C --> G[Đối tác cấp chứng nhận]
    B --> H[Marketing service - mục đích riêng]
    C --> I[(Data warehouse)]
    I --> J[BI dashboard]
    F --> K[Provider phụ khi được phép]
    B --> L[Quản lý retention và quyền]
    C --> L
    D --> L
    E --> L
    F --> L
    G --> L
    H --> L
    I --> L
~~~

Sơ đồ chỉ minh họa **khả năng tồn tại luồng**, không mặc định mọi mũi tên đều được phép. Ví dụ **Marketing service** phải được đánh giá riêng về mục đích/điều kiện, và đối tác cấp chứng nhận có thể chỉ cần một số trường theo yêu cầu cụ thể.

### 10.3. Một danh mục bên nhận tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| Recipient ID/tên | Xác định bên nhận có thể kiểm chứng |
| Vai trò theo hoạt động | Internal authorized user, processor, independent/joint controller... khi phù hợp |
| Owner nội bộ | Người chịu trách nhiệm đối với luồng |
| Mục đích và cơ sở/điều kiện | Tại sao gửi và đã đánh giá theo luật nào |
| Nhóm chủ thể/dữ liệu | Dữ liệu của ai, loại nào, trường nào |
| Cơ chế truyền/quyền | API, dashboard, event, file, truy cập từ xa |
| Nơi xử lý/nhà xử lý phụ | Các điểm có quyền truy cập hoặc bản sao |
| Retention/xóa | Vòng đời ở mỗi bên và yêu cầu quyền |
| Hợp đồng/thoả thuận | Tài liệu phù hợp với vai trò và luật |
| Trạng thái phê duyệt | Chưa xem, có điều kiện, được phép, tạm dừng |
| Lần kiểm chứng | Network trace, log, test hoặc bằng chứng khác |
| Điều kiện đánh giá lại | Vendor thay đổi, schema mới, mục đích mới, sự cố |

### 10.4. Danh sách nhà cung cấp mua dịch vụ chưa phải bản đồ dữ liệu

Một công ty có thể ký hợp đồng với nhiều SaaS nhưng chỉ một số nhận dữ liệu cá nhân. Ngược lại, một SDK tải qua tag manager có thể gửi metadata tới bên nhận chưa xuất hiện trong danh sách mua hàng. Vì vậy phải **đối chiếu hợp đồng, cấu hình và luồng thực tế**.

### 10.5. Dữ liệu đã được chia sẻ có thể nằm ở đâu?

Không dừng ở endpoint:

- Hàng đợi, retry và dead-letter queue.
- Snapshot, backup và object storage.
- Dashboard/BI, bảng trích xuất và notebook.
- Email gửi đi, file CSV, đường dẫn tải và chat nội bộ.
- Log API, APM, monitoring và hệ thống cảnh báo.
- Nhà xử lý phụ, trung tâm hỗ trợ và vùng xử lý phụ.
- Cache, công cụ tìm kiếm và bộ lập chỉ mục.

Những vị trí này ảnh hưởng khả năng giải trình, phản hồi quyền và xử lý sự cố.

## 11. Các kênh chia sẻ: cùng dữ liệu, rủi ro khác nhau

### 11.1. Dashboard và ứng dụng nội bộ

Một dashboard có thể cung cấp quyền xem tạm mà không tạo tệp, nhưng:

- Người dùng có thể chụp màn hình.
- Tính năng export có thể không được giới hạn.
- Phân quyền theo menu có thể không bảo vệ API.
- Bộ lọc nhỏ có thể suy ra thông tin cá nhân.
- Tài khoản dùng chung làm mất audit.

Nên ưu tiên hiển thị theo nhiệm vụ, giới hạn drill-down, export và kiểm soát truy cập ở server.

### 11.2. Tệp CSV/Excel và email

Tệp chứa dữ liệu cá nhân dễ bị gửi nhầm, chuyển tiếp, tải về, đồng bộ và giữ vô hạn. Nếu nghiệp vụ không cần tệp, cân nhắc **API hoặc portal có phân quyền và TTL**. Nếu thực sự cần:

1. Xác định người nhận và mục đích.
2. Trích đúng trường/bản ghi.
3. Kiểm tra quyền, địa chỉ người nhận và kênh.
4. Sử dụng bảo vệ file/link phù hợp.
5. Đặt hạn sử dụng và quyền tải.
6. Ghi nhận người phụ trách và xử lý sau mục đích.

**Một tệp đã được tải xuống có thể còn bản sao**, nên quyền thu hồi link về sau không bảo đảm xóa mọi bản đã tải.

### 11.3. API

API có thể trả dữ liệu theo yêu cầu hoặc theo batch. Cần:

- Xác thực client và cấp quyền theo role/scope/purpose khi phù hợp.
- Kiểm tra **object-level và tenant-level authorization** tại backend.
- Chỉ trả field trong allowlist.
- Giới hạn số lượng, phân trang và export.
- Log metadata được tối thiểu hóa.
- Thời hạn credential, rotation và thu hồi.
- Test khi bên nhận đổi mục đích hoặc bị vô hiệu hóa quyền.

### 11.4. Webhook và event bus

Webhook có thể tự gửi dữ liệu mỗi lần sự kiện phát sinh. Một khi được đăng ký, hàng nghìn sự kiện có thể ra ngoài mà không ai nhấn “Gửi”. Cần:

- Chỉ cho subscriber/endpoint đã được phê duyệt.
- Ký và xác thực thông điệp phù hợp.
- Payload tối thiểu và phiên bản schema.
- Chính sách retry và dead-letter.
- Khả năng dừng khi bên nhận không còn được phép.
- Tránh đưa dữ liệu nhạy cảm vào URL hoặc log lỗi.

### 11.5. SDK và tag manager

Một SDK có thể tự thu IP, URL, user agent, device ID, vị trí gần đúng hoặc sự kiện người dùng khi khởi tạo. Việc đưa SDK vào website/app có thể **tạo luồng chia sẻ bên ngoài trước khi đội gọi API trực tiếp**.

Phải kiểm tra:

- Dữ liệu gửi trước/sau lựa chọn liên quan.
- Mã nhận diện có liên kết nhiều phiên/thiết bị không.
- Endpoint của vendor và subprocessor.
- Mục đích thực tế: bảo mật, phân tích, quảng cáo, cá nhân hóa?
- Thay đổi khi SDK cập nhật hoặc remote config.

### 11.6. Cloud storage và cấp quyền từ xa

Khi một vendor hoặc nhà thầu có quyền đọc bucket/database, đó có thể là **khả năng tiếp cận dữ liệu** dù chưa thấy file export trong log. Cần giới hạn policy/IAM, thời hạn, region, mạng và theo dõi hành vi thực tế.

### 11.7. Màn hình chia sẻ và cuộc gọi hỗ trợ

Một phiên hỗ trợ từ xa có thể vô tình tiết lộ thông tin khác hiện trên màn hình. Cần chỉ hiển thị nội dung liên quan, xin phép theo quy trình, tránh ghi hình quá mức, ngừng phiên khi xong và kiểm soát bản ghi nếu có.

### 11.8. AI và công cụ hỗ trợ nhà cung cấp

Đưa nội dung ticket, hồ sơ khách hoặc log debug có PII vào AI bên ngoài là một luồng dữ liệu cần đánh giá. Phải xác định:

- Công cụ có được phê duyệt cho loại dữ liệu đó không?
- Dữ liệu được lưu và dùng cho mục đích nào?
- Nhà cung cấp có huấn luyện mô hình hoặc xử lý tiếp không?
- Người ngoài có thể truy cập prompt/output/log không?
- Có thể dùng fixture/tóm tắt đã giảm định danh thay thế không?

Không dùng câu “AI chỉ giúp tóm tắt” làm căn cứ mặc định để chia sẻ mọi nội dung thật.

## 12. Data contract: giới hạn những gì được gửi

### 12.1. Bản hợp đồng dữ liệu khác hợp đồng pháp lý

**Data contract** trong kỹ thuật mô tả schema, phiên bản, trường và quy tắc gửi. **Hợp đồng pháp lý hoặc thỏa thuận xử lý/chia sẻ** xác định quyền và nghĩa vụ giữa các bên. Hai lớp **bổ trợ, không thay thế nhau**.

Ví dụ đối tác cấp chứng nhận có thể chỉ cần:

- Mã tham chiếu học viên trong phạm vi đã cho phép.
- Tên hiển thị trên chứng nhận khi phù hợp.
- Mã khóa học.
- Trạng thái/chuẩn đạt và thời điểm xác nhận.

Không nhất thiết cần địa chỉ nhà, số điện thoại, vị trí hoặc lịch sử hỗ trợ.

### 12.2. Ví dụ ma trận field

| Trường | Support nội bộ | Email giao dịch | Đối tác chứng nhận | Marketing độc lập |
| --- | --- | --- | --- | --- |
| Account reference | Có thể cần | Có thể cần | Có thể cần mã thay thế | Chỉ khi điều kiện xử lý phù hợp |
| Email | Khi ticket cần | Cho gửi thông điệp giao dịch | Không mặc định cần | Chỉ trong phạm vi mục đích được phép |
| Tên trên chứng nhận | Khi hỗ trợ chứng nhận | Không mặc định | Có thể cần | Không mặc định |
| Tiến độ chi tiết | Khi đúng nghiệp vụ | Không cần | Không mặc định; có thể dùng trạng thái đạt | Không mặc định |
| Địa chỉ nhà | Thường không cần | Không cần | Không cần | Không tự được phép |
| Lựa chọn tiếp thị | Chỉ khi xử lý quyền/lựa chọn | Không phải nội dung email giao dịch | Không cần | Cần thực thi trạng thái phù hợp |
| Token phiên/OTP | Không cung cấp | Không gửi bí mật ngoài luồng xác thực thiết kế | Không bao giờ cần | Không bao giờ cần |

Không coi bảng là quyết định pháp lý cho mọi dịch vụ. Nó minh họa **đánh giá theo bên nhận và mục đích**, thay vì mọi consumer đều nhận một object user đầy đủ.

### 12.3. Cho phép cụ thể thay vì tự động sao chép object

Nếu backend có đối tượng **userRecord** gồm 30 trường, không nên gửi toàn bộ JSON cho vendor rồi kỳ vọng vendor tự bỏ trường không cần. Tạo **payload riêng theo mục đích**, kiểm tra ở backend trước khi ra khỏi hệ thống.

### 12.4. Giới hạn theo bản ghi và thời điểm

Không phải hợp đồng đã duyệt schema nghĩa là vendor được tải **mọi tài khoản**. Có thể cần chỉ chuyển bản ghi của người đã thực hiện giao dịch hoặc những tài khoản thuộc chương trình cụ thể, theo sự kiện và thời điểm đã xác định.

### 12.5. Phiên bản schema và thay đổi nguy cơ

Khi thêm thuộc tính **birthDate**, **preciseLocation** hoặc **healthCategory** vào event cũ, đó không chỉ là thay đổi API. Bên nhận có thể đột nhiên biết thêm thông tin nhạy cảm. Cần **review privacy theo thay đổi field**, kiểm thử payload và điều kiện xử lý, không tự gửi chỉ vì phiên bản code build thành công.

### 12.6. Kiểm soát suy luận

Ngay cả khi gửi dữ liệu “ít trường”, một bên có thể suy luận cá nhân từ:

- Các mã liên kết ổn định.
- Chuỗi sự kiện thời gian và địa điểm chi tiết.
- Nhóm quá nhỏ trong báo cáo.
- Kết hợp nguồn ngoài.
- Quan hệ mạng xã hội hoặc hành vi hiếm.

Do đó tối thiểu hóa nên xem **khả năng liên kết và suy luận**, không chỉ số cột.

## 13. Hợp đồng, cam kết và trách nhiệm của bên nhận

### 13.1. Vì sao cần thỏa thuận phù hợp?

Với bên nhận bên ngoài, tổ chức cần xác định ai được xử lý dữ liệu, theo mục đích và phạm vi gì, có trách nhiệm bảo vệ, hỗ trợ quyền, xử lý sự cố, lưu giữ/xóa và chia sẻ tiếp thế nào. Tùy vai trò và luật, tài liệu có thể là hợp đồng dịch vụ, điều khoản xử lý dữ liệu (DPA), thỏa thuận chia sẻ dữ liệu, quy định giữa các controller, thỏa thuận joint controller, công cụ chuyển dữ liệu hoặc nghĩa vụ theo luật.

**Không có một mẫu DPA duy nhất áp dụng đúng cho mọi loại bên nhận.** Trước hết phải xác định vai trò thực tế và điều kiện xử lý.

### 13.2. Nội dung nên xem trong hồ sơ/hợp đồng

| Chủ đề | Câu hỏi kiểm tra |
| --- | --- |
| Vai trò | Bên nhận xử lý thay mặt hay có mục đích riêng? |
| Mục đích | Các hoạt động được phép/không được phép là gì? |
| Loại dữ liệu | Có danh mục trường và nhóm chủ thể không? |
| Chỉ dẫn | Khi là processor, cơ chế nhận chỉ dẫn hợp lệ ra sao? |
| Bảo mật | Phân quyền, mã hóa, logging, ứng phó và kiểm tra |
| Nhà xử lý phụ | Ai có thể nhận tiếp, điều kiện thông báo/phê duyệt khi áp dụng? |
| Nơi xử lý | Có quyền truy cập/chuyển xuyên biên giới không? |
| Quyền cá nhân | Ai tiếp nhận, phối hợp, sửa/xóa/truy xuất trong thời hạn nào? |
| Retention | Khi kết thúc dịch vụ, dữ liệu và bản sao đi đâu? |
| Sự cố | Kênh báo, nội dung, phối hợp điều tra và chứng cứ |
| Kiểm tra | Khả năng xác minh cam kết ở mức phù hợp |
| Kết thúc hợp đồng | Thu hồi quyền, export, xóa/trả lại, xử lý backup |

Danh sách minh họa không đồng nghĩa tất cả nội dung phải có cùng cách diễn đạt ở mọi thỏa thuận; phải xem yêu cầu pháp luật và tình huống.

### 13.3. NDA không thay điều kiện xử lý

Một cam kết không tiết lộ thông tin (NDA) có thể hạn chế việc công bố, nhưng chưa trả lời:

- Bên nhận có được **dùng dữ liệu để huấn luyện mô hình** không?
- Họ được giữ bao lâu, chuyển cho ai?
- Căn cứ/điều kiện chia sẻ dữ liệu cá nhân là gì?
- Chủ thể có thể thực hiện quyền thế nào?
- Khi xảy ra sự cố, bên nào phải làm gì?

### 13.4. Quyền audit không đủ nếu không bao giờ kiểm tra

Các điều khoản kiểm tra có giá trị khi có cơ chế thực hiện tương xứng: tự đánh giá, báo cáo chứng nhận, bằng chứng kỹ thuật, kiểm tra cấu hình hoặc xem cách xử lý quyền/sự cố. Không tự cho rằng một dòng “vendor bảo mật” là chứng cứ quyền ở bên nhận đã được giới hạn.

### 13.5. Chia sẻ tiếp

Một vendor có thể chuyển dữ liệu tới cloud hosting, trung tâm hỗ trợ, nhà xử lý thanh toán, công cụ phân tích hoặc subprocessor. Cần biết chuỗi phụ thuộc quan trọng theo luật/hợp đồng; không phải lúc nào tổ chức nhận danh sách đầy đủ mọi nhà thầu của vendor, nhưng phải có **thông tin và cơ chế kiểm soát đáp ứng nghĩa vụ áp dụng**.

### 13.6. Kết thúc hợp đồng

Khi chấm dứt quan hệ, cần:

1. Dừng API, webhook, SDK hoặc quyền tài khoản.
2. Thu hồi secret, token, khóa và quyền truy cập.
3. Xác định dữ liệu phải trả lại, xóa hoặc giữ theo nghĩa vụ.
4. Phối hợp xử lý bản sao và nhà xử lý phụ.
5. Xác minh kết quả trong phạm vi có thể và theo hợp đồng.
6. Kiểm tra dữ liệu có thể tái xuất hiện qua queue/restore.
7. Cập nhật thông báo, danh mục bên nhận và runbook khi cần.

Một hợp đồng hết hạn không tự ngắt kết nối kỹ thuật hoặc xóa bản sao đã có.

## 14. Chuyển và truy cập xuyên biên giới

### 14.1. “Không tải file ra nước ngoài” chưa chắc không có chuyển dữ liệu

Một nhân viên hỗ trợ ở nước khác có quyền truy cập từ xa tới database, một cloud vendor xử lý ở nhiều vùng, một SDK truyền sự kiện tới endpoint ở ngoài lãnh thổ hoặc một subprocessor được bổ sung đều có thể làm phát sinh vấn đề **chuyển/truy cập dữ liệu xuyên biên giới** theo luật liên quan.

Việc có thuộc phạm vi một khái niệm chuyển dữ liệu pháp lý cụ thể hay không cần được đánh giá theo định nghĩa và điều kiện của hệ thống luật áp dụng.

### 14.2. Câu hỏi sàng lọc

- Dữ liệu của chủ thể thuộc phạm vi luật nào?
- Ai là tổ chức chuyển, ai nhận, vai trò của họ?
- Dữ liệu lưu ở vùng nào, ai có quyền truy cập từ đâu?
- Có subprocessor hoặc hỗ trợ từ xa không?
- Luồng trực tiếp qua SDK/third-party có khác luồng do server gửi không?
- Công cụ, hợp đồng, điều kiện bảo vệ hoặc hồ sơ đánh giá nào được yêu cầu?
- Có nghĩa vụ thông tin, đánh giá tác động, đăng ký hoặc thủ tục khác theo luật không?
- Nếu người nhận thay nơi xử lý, có cơ chế đánh giá lại trước khi thay đổi không?

### 14.3. Ví dụ về cơ chế pháp lý

Trong những hệ thống luật khác nhau, có thể có yêu cầu về bảo đảm phù hợp, điều khoản chuyển dữ liệu, đánh giá quốc gia/vùng nhận, thẩm định tác động, quyết định của cơ quan có thẩm quyền hoặc ngoại lệ theo điều kiện cụ thể. **Không gán cơ chế từ một hệ thống luật cho mọi nơi** và không tự nói dữ liệu được phép chuyển chỉ vì một nhà cung cấp có máy chủ bảo mật.

### 14.4. Trách nhiệm sau khi chuyển

Ngay cả khi việc chuyển đáp ứng điều kiện ban đầu, tổ chức vẫn cần quản lý:

- Thay đổi bên nhận hoặc subprocessor.
- Dùng tiếp cho mục đích mới.
- Sự cố ở nhà cung cấp.
- Quyền của cá nhân và thời hạn lưu.
- Hủy/thu hồi khi hợp đồng chấm dứt.
- Chất lượng thông báo, data catalog và bằng chứng kiểm tra.

### 14.5. Chia sẻ nội bộ xuyên quốc gia vẫn phải xem

Một công ty có văn phòng trong và ngoài nước, dùng hệ thống hỗ trợ chung, vẫn có thể phát sinh luồng cần đánh giá về tổ chức/pháp nhân, người có quyền và nơi truy cập. “Chỉ nhân viên tập đoàn xem” không tự giải quyết nghĩa vụ chuyển.

## 15. Privacy by Design trong quyết định chia sẻ

### 15.1. Thiết kế theo nguyên tắc “không chia sẻ nếu không cần”

Khi đề xuất chia sẻ, nên hỏi:

1. Có thể **không truyền dữ liệu cá nhân** mà vẫn đạt mục đích?
2. Có thể dùng **kết quả xác minh hoặc trạng thái** thay hồ sơ chi tiết?
3. Có thể xử lý **cục bộ tại hệ thống nguồn** và trả kết quả tổng hợp không?
4. Có thể giảm độ chính xác, tần suất hoặc số trường?
5. Có thể không giữ bản sao lâu dài ở bên nhận?
6. Có thể giới hạn quyền đến đúng người dùng hoặc đối tượng?
7. Có thể thay dữ liệu thật bằng **fixture/dữ liệu tổng hợp** khi mục tiêu chỉ là kiểm thử không?
8. Nếu gửi, có cách kiểm chứng và chặn sử dụng lại ngoài mục đích không?

### 15.2. Ví dụ: cấp chứng nhận

Đối tác cần xác nhận học viên hoàn thành khóa. Các thiết kế có mức tiếp xúc khác nhau:

- Gửi toàn bộ lịch sử học tập và điểm: nhiều dữ liệu hơn nhu cầu thường thấy.
- Gửi họ tên, mã khóa và kết quả đạt: ít hơn nhưng vẫn cần điều kiện phù hợp.
- Cung cấp API xác nhận một mã chứng nhận có hợp lệ không: có thể giảm dữ liệu, nhưng phải kiểm soát khả năng dò mã và suy luận người học.
- Cho người dùng chủ động chia sẻ một chứng nhận trong phạm vi được thông tin và pháp luật cho phép: có thể nâng khả năng kiểm soát, nhưng không tự giải quyết mọi nghĩa vụ.

Không có một phương án luôn tối ưu trong mọi bối cảnh; cần đánh giá chức năng, rủi ro và điều kiện.

### 15.3. Giới hạn bởi mục đích và thời hạn

Một đối tác chỉ cần kiểm tra điều kiện trong ba ngày có thể không cần giữ dữ liệu vĩnh viễn. Tuy nhiên **thời hạn thực tế** phải được xác định theo mục đích và nghĩa vụ áp dụng, không lấy con số minh họa làm hạn luật định.

### 15.4. Mặc định riêng tư

Trừ khi chức năng và điều kiện thực sự yêu cầu khác, tránh mặc định:

- Bảng xếp hạng có tên thật cho mọi người.
- Profile public sau khi tạo tài khoản.
- Chia sẻ vị trí liên tục cho các đối tác.
- Cho phép export toàn bộ chỉ vì vai trò “support”.
- Bật SDK tùy chọn trước khi đủ điều kiện.

### 15.5. Thiết kế quyền truy cập dựa trên dữ liệu tối thiểu

Hệ thống nên đưa cho người dùng nội bộ **giao diện đúng nhiệm vụ** thay vì một bảng hồ sơ đầy đủ rồi đặt trách nhiệm tự lọc lên nhân viên. Bảo vệ ở UI và backend đều quan trọng.

## 16. Kiểm soát kỹ thuật: không chỉ bảo vệ đường truyền

### 16.1. Tại sao TLS chưa đủ?

TLS có thể bảo vệ dữ liệu trên đường truyền, nhưng không ngăn:

- Gửi đúng kênh tới **bên nhận không được phép**.
- Gửi **quá nhiều trường** trong payload.
- Bên nhận dùng dữ liệu cho mục đích khác.
- Bản sao tồn tại quá hạn.
- Truy cập chéo tenant do lỗi authorization.
- Export ra CSV và chuyển qua chat.

### 16.2. Những lớp kiểm soát nên xem xét

| Lớp | Kiểm soát | Câu hỏi kiểm chứng |
| --- | --- | --- |
| Danh tính | SSO/MFA, tài khoản dịch vụ riêng | Ai thực sự truy cập? |
| Quyền | RBAC/ABAC, tenant/resource/purpose scope | Có thể đọc bản ghi không thuộc nhiệm vụ không? |
| Dữ liệu | Field allowlist, masking thực chất khi cần | Payload có trường thừa không? |
| Số lượng | Rate limit, export threshold, pagination | Có thể tải hàng loạt ngoài nhu cầu không? |
| Kênh | TLS, endpoint allowlist, kiểm tra certificate | Có gửi đến host/vendor ngoài danh mục không? |
| Bí mật | Vault, rotation, short-lived token | Token bị dùng sai hoặc giữ sau hợp đồng không? |
| Đồng bộ | Event schema, consumer allowlist, stop/retry logic | Dữ liệu còn tiếp tục đi sau khi bị hạn chế không? |
| Giám sát | Audit, cảnh báo export/truy cập bất thường | Có phát hiện sai phạm vi đủ sớm không? |
| Retention | TTL, xóa, bản sao, vendor confirmation | Dữ liệu còn tồn ở đâu sau mục đích? |
| Phát hành | Review change, kiểm thử SDK/API | Bản cập nhật có tự tạo bên nhận mới không? |

### 16.3. Phân quyền ở server, không chỉ ẩn UI

Nếu menu dashboard bị ẩn nhưng API vẫn trả dữ liệu của mọi tenant cho bất kỳ tài khoản đăng nhập, việc chia sẻ vượt phạm vi vẫn xảy ra. Kiểm tra quyền phải tại điểm có thể truy cập dữ liệu, không chỉ tại lớp trình bày.

### 16.4. Ngăn truyền sai bằng network egress policy

Đối với dữ liệu nhạy cảm hoặc API vendor, có thể dùng danh sách endpoint cho phép, project riêng, proxy có kiểm soát hoặc giải pháp phù hợp để chặn các điểm đích không được đánh giá. **Đường ra bị giới hạn không thay mục đích/căn cứ xử lý**, nhưng giúp ngăn sai cấu hình.

### 16.5. Kiểm soát xuất hàng loạt

Có thể cần:

- Quyền export riêng với quyền xem.
- Giới hạn phạm vi theo tenant/lớp/dự án.
- Phê duyệt bổ sung với trường nhạy cảm hoặc lượng lớn.
- Link tải ngắn hạn và kênh an toàn.
- Ghi audit về người/đối tượng/phạm vi, không lưu lại toàn bộ nội dung tệp.
- Hạn lưu của tệp xuất và cơ chế thu hồi.

### 16.6. Audit phải đủ giải trình nhưng không giữ payload thừa

Ghi những thông tin cần để kiểm chứng: mã hoạt động, bên nhận, mã data contract, thời điểm, loại hành động, phạm vi bản ghi, số lượng và trạng thái. Không mặc định lưu nội dung cá nhân trong log lâu hơn dữ liệu nghiệp vụ.

## 17. Ranh giới giữa chia sẻ hợp lệ và chia sẻ quá mức

### 17.1. Một công việc có thật vẫn có thể dùng quá nhiều dữ liệu

Bộ phận hỗ trợ thực sự cần giúp khách. Nhưng khi nhân viên gửi toàn bộ lịch sử mua hàng của một triệu khách cho nhà thầu để kiểm tra một lỗi nhỏ, nhu cầu hỗ trợ **không chứng minh quy mô chia sẻ là cần thiết**.

### 17.2. Một đối tác đã ký hợp đồng vẫn có thể nhận sai dữ liệu

Hợp đồng nêu nhà vận chuyển nhận thông tin giao hàng. Nếu API tự gửi thêm lịch sử học, ngày sinh và cờ tiếp thị, đây là vấn đề **payload, mục đích và phạm vi**, không giải quyết bằng việc viện dẫn hợp đồng đang có.

### 17.3. “Dữ liệu đã băm” vẫn có thể là dữ liệu cá nhân

Hash email, device ID hoặc mã bút danh có thể cho phép liên kết với một người, nhất là khi bên nhận có nguồn đối chiếu. Không tự phân loại thành dữ liệu không cá nhân vì một phép biến đổi.

### 17.4. Thống kê tổng hợp cần xét nhóm nhỏ

Báo cáo “tỷ lệ tham gia chương trình sức khỏe của từng phòng ban” có thể làm lộ thông tin khi một phòng chỉ có một người. Giảm khả năng truy xuất chi tiết, bảo vệ ngưỡng nhóm và các bộ lọc có thể cần thiết.

### 17.5. Chia sẻ lặp lại khác chia sẻ một lần

Một CSV được gửi một lần và một API đồng bộ toàn bộ dữ liệu mỗi phút có rủi ro khác nhau. Cần xét **tần suất, sự tích lũy, khả năng giám sát và chấm dứt luồng**, không chỉ schema.

### 17.6. Một quyền đã cấp từ lâu không mặc định còn cần

Khi nhân viên chuyển nhóm, vendor kết thúc dự án hoặc chương trình kết thúc, quyền API, bucket hoặc dashboard cần được xem lại. **Không được để quyền cũ trở thành kênh chia sẻ không còn mục đích**.

## 18. Quyền của chủ thể dữ liệu trong hệ sinh thái chia sẻ

### 18.1. Chia sẻ tạo thêm trách nhiệm về khả năng tìm và xử lý dữ liệu

Khi một người đề nghị xem, sửa, xóa, hạn chế, phản đối hoặc rút lại lựa chọn đối với một hoạt động xử lý theo luật áp dụng, tổ chức cần biết **dữ liệu đã đi đến những nơi nào**. Nếu chỉ tìm trong database gốc mà không có bản đồ vendor, cache, queue và dữ liệu dẫn xuất, kết quả có thể không phản ánh thực tế.

### 18.2. Quyền của chủ thể không giống nhau ở mọi luật

Ví dụ trong một số khung pháp lý có quyền được thông tin/truy cập, đính chính, xóa, hạn chế, phản đối, chuyển dữ liệu, rút lại sự đồng ý hoặc quyền liên quan quyết định tự động với điều kiện cụ thể. **Không mặc định mọi quyền, thời hạn và ngoại lệ áp dụng như nhau** cho tất cả quốc gia, loại dữ liệu và mục đích.

### 18.3. Quy trình phối hợp nhiều bên

1. **Tiếp nhận:** Support nhận diện yêu cầu và ghi mã hồ sơ.
2. **Xác minh phù hợp:** Kiểm tra người yêu cầu/thẩm quyền trước khi cung cấp hoặc thay đổi dữ liệu.
3. **Đánh giá phạm vi:** Privacy/Legal và owner xác định quyền, dữ liệu, điều kiện và ngoại lệ theo luật.
4. **Tra cứu lineage:** Operations/Data xác định hệ thống, bên nhận, bản sao và mục đích có liên quan.
5. **Thực thi:** Gửi yêu cầu cho những hệ thống/vendor thuộc phạm vi và cập nhật trạng thái.
6. **Kiểm chứng:** Không đồng nhất “đã gửi lệnh” với “bên nhận đã thực thi”.
7. **Phản hồi:** Chỉ nêu phần đã được xác minh, phần chưa hoàn tất và phần có ngoại lệ được phê duyệt.
8. **Theo dõi:** Ngăn batch/queue tái tạo dữ liệu hoặc tiếp tục chia sẻ trái điều kiện.

### 18.4. Không phải mọi bên nhận có cùng nghĩa vụ

Một processor có thể cần hỗ trợ bên kiểm soát thực thi quyền theo hợp đồng và luật. Một controller độc lập có thể có nghĩa vụ riêng và cơ chế phối hợp khác. Việc tổ chức gửi dữ liệu cho một bên không cho phép **tự hứa sẽ xóa mọi bản sao độc lập ngay lập tức** nếu không kiểm chứng và không có thẩm quyền.

### 18.5. Rút lại sự đồng ý không tự xóa toàn bộ lịch sử hợp lệ

Nếu một mục đích chia sẻ dựa trên consent và người dùng rút lại theo điều kiện áp dụng, phải ngừng hoạt động nằm trong phạm vi khi cần; có thể vẫn tồn tại nghĩa vụ lưu giữ dữ liệu thuộc mục đích/cơ sở khác. Phải phân biệt **dừng xử lý tương lai**, **xử lý dữ liệu đã chuyển** và **các ngoại lệ giữ lại**.

### 18.6. Dữ liệu đã công khai khó thu hồi

Khi một bảng thành tích đã được người khác sao chép hoặc công cụ tìm kiếm lập chỉ mục, việc tắt public ở nguồn không chứng minh mọi bản sao bên ngoài biến mất. Cần minh bạch về phạm vi có thể thực hiện và đánh giá nghĩa vụ/khắc phục phù hợp.

### 18.7. Sửa dữ liệu sai tại bên nhận

Nếu địa chỉ hoặc chứng nhận bị sai và đã chuyển cho đối tác, cần biết quy trình cập nhật, tác động của dữ liệu lịch sử và bên nhận nào có nghĩa vụ/khả năng sửa. Không chỉ sửa giao diện tài khoản rồi coi mọi tài liệu đã phát hành là chính xác.

## 19. Lưu giữ và chấm dứt chia sẻ

### 19.1. Mỗi bên nhận có vòng đời riêng

Một luồng gửi dữ liệu cho vendor có thể tạo:

- Bản ghi nghiệp vụ.
- Bản sao trong cache và hàng đợi.
- Trace, log, báo cáo giám sát.
- Backup và snapshot.
- Tệp xuất do người được cấp quyền tải về.
- Dữ liệu dẫn xuất, suy luận hoặc thống kê.

Nên xác định **mục đích, hạn lưu, chính sách xóa, quyền truy cập và khả năng truy vết** theo loại bản sao.

### 19.2. Retention không chỉ là một con số trong hợp đồng

Khi hợp đồng ghi “xóa khi hết dịch vụ”, cần biết:

1. Kết thúc dịch vụ được xác định thế nào?
2. Những nguồn nào nằm trong phạm vi?
3. Ai khởi tạo lệnh xóa?
4. Có thời gian xử lý hoặc lịch backup riêng không?
5. Nhà xử lý phụ có nhận yêu cầu tương ứng không?
6. Có ngoại lệ giữ để đáp ứng nghĩa vụ pháp lý cụ thể không?
7. Bằng chứng xóa đủ mức nào để tổ chức giải trình?

Không có thời hạn giữ/xóa chung hợp lệ cho mọi loại dữ liệu và hệ thống. **Hạn phải dựa trên mục đích, nghĩa vụ và điều kiện thực tế**.

### 19.3. Dừng API không xóa bản sao bên nhận

Thu hồi API token ngăn một số yêu cầu tiếp theo nhưng không tự xử lý dữ liệu đã tải. Cần tách **ngăn tiếp cận mới** với **xử lý dữ liệu đang lưu**.

### 19.4. Xóa tại nguồn không ngăn queue gửi lại

Một hệ thống có thể xóa bản ghi trong database nhưng một job retry gửi thông tin cũ sau đó. Cần trạng thái/tín hiệu hạn chế và quy trình không tái tạo, đồng bộ tới những hệ thống thuộc phạm vi áp dụng.

### 19.5. Backup là một trường hợp cần quản trị riêng

Không tự hứa mọi backup biến mất ngay hoặc tất cả backup được phép giữ vô thời hạn. Cần xem luật, mục đích dự phòng, thời hạn, quyền truy cập, cách restore và quy trình ngăn dữ liệu đã phải xóa tái hoạt động.

### 19.6. Chia sẻ tối thiểu giảm gánh nặng về sau

Nếu bên nhận chỉ được một cờ “đủ điều kiện” thay vì toàn bộ lịch sử học, việc bảo vệ, đính chính, xóa và điều tra sẽ có phạm vi ít xâm lấn hơn. **Giảm chia sẻ từ thiết kế thường hiệu quả hơn tạo nhiều bản sao rồi cố xóa về sau**.

## 20. Quản lý thay đổi bên nhận và hoạt động xử lý

### 20.1. Điều gì kích hoạt review lại?

- Bổ sung nhà cung cấp hoặc subprocessor.
- Vendor thay vùng xử lý hoặc mở quyền hỗ trợ từ xa.
- API/event có trường mới, nhất là dữ liệu nhạy cảm.
- Thay đổi mục đích hoặc căn cứ/điều kiện xử lý.
- Bật SDK/tag manager mới.
- Tăng tần suất đồng bộ hoặc số lượng bản ghi.
- Thêm quyền export cho người dùng/nhà thầu.
- Chuyển từ báo cáo tổng hợp sang hồ sơ có định danh.
- Bật chức năng public hoặc chia sẻ link không xác thực.
- Thay retention, backup, AI processing hoặc điều kiện dùng dữ liệu.
- Có sự cố, khiếu nại hoặc sai lệch phát hiện qua audit.

### 20.2. Review theo dữ liệu, không chỉ theo code

Một thay đổi API “thêm field” có thể dẫn đến chia sẻ mới dù không làm thay trải nghiệm trực tiếp. Một thay đổi remote config có thể khởi tạo SDK quảng cáo trước khi người dùng thực hiện lựa chọn. Cần xem **luồng thực tế** bằng kiểm thử network/payload và dữ liệu catalog, không chỉ danh sách commit.

### 20.3. Cổng phát hành

Trước khi kích hoạt:

1. Xác định bên nhận và vai trò thực tế.
2. Ghi mục đích và trường/bản ghi cần.
3. Rà soát cơ sở/điều kiện xử lý và minh bạch.
4. Hoàn tất hợp đồng và điều kiện vendor/chuyển dữ liệu nếu cần.
5. Đánh giá rủi ro và PIA/DPIA theo trường hợp.
6. Kiểm thử quyền, payload, default state, data retention và đường dừng.
7. Phê duyệt theo thẩm quyền và lưu bằng chứng.
8. Đặt trigger rà soát khi bên nhận hoặc hoạt động thay đổi.

### 20.4. Rollback không tự thu hồi dữ liệu đã gửi

Khi phát hiện chia sẻ sai rồi tắt tích hợp, dữ liệu có thể đã đi tới bên nhận, log, analytics hoặc backup. Kế hoạch xử lý cần xem **dòng dữ liệu đã phát sinh**, không chỉ trạng thái code hiện tại.

## 21. Đánh giá rủi ro privacy khi chia sẻ

### 21.1. Viết kịch bản lấy cá nhân làm trung tâm

Một bản ghi rủi ro không nên chỉ viết “rò rỉ dữ liệu gây phạt tiền”. Hãy mô tả:

> “Khi bảng chứng nhận được công khai theo tên thật, người không thuộc chương trình có thể xem tiến độ học, khiến cá nhân mất quyền kiểm soát việc tiết lộ thông tin về hoạt động học tập và có thể chịu áp lực hoặc ảnh hưởng danh tiếng theo bối cảnh.”

### 21.2. Likelihood và impact là hai chiều riêng

- **Likelihood:** Kịch bản có thể xảy ra đến đâu trong phạm vi và thời hạn xét, dựa trên cấu hình, quyền, tần suất, exposure và bằng chứng?
- **Impact:** Hậu quả đối với cá nhân có thể nghiêm trọng ra sao, khó đảo ngược thế nào, có nhóm bị ảnh hưởng đặc biệt không?
- **Độ bất định:** Có biết rõ API, bên nhận, subprocessor và bản sao không?

Một sự kiện **công khai theo mặc định** có thể có likelihood rất cao vì xảy ra theo thiết kế, dù không có lỗ hổng. Một tệp dữ liệu sức khỏe gửi sai người có thể ít xảy ra hơn nhưng impact rất nghiêm trọng.

### 21.3. Ma trận rủi ro minh họa

| Kịch bản | Yếu tố likelihood | Yếu tố impact | Hướng giảm |
| --- | --- | --- | --- |
| Nhân viên xem hồ sơ ngoài nhiệm vụ | Quyền rộng, không có audit, dễ tra cứu | Riêng tư, danh tiếng, nguy cơ lạm dụng | Quyền theo nhiệm vụ, giám sát phù hợp |
| CSV gửi nhầm email | Xuất thủ công, không xác minh người nhận | Quy mô, loại dữ liệu, khả năng phát tán | Thay bằng portal, giảm trường, link hết hạn |
| SDK gửi ID cho quảng cáo | Khởi tạo trước điều kiện, tự chạy nhiều phiên | Liên kết hành vi, suy luận ngoài kỳ vọng | Kiểm tra điều kiện, gate SDK, giảm payload |
| API trả chéo tenant | Kiểm tra object-level authorization yếu | Lộ hồ sơ khách khác | Phân quyền tại server, test cross-tenant |
| Vendor tự dùng dữ liệu để huấn luyện | Hợp đồng mơ hồ, thiếu kiểm tra mục đích | Tiết lộ và dùng tiếp ngoài kỳ vọng | Giới hạn mục đích, thay dữ liệu, kiểm soát vendor |
| Báo cáo nhóm quá nhỏ | Bộ lọc tự do, dữ liệu hiếm | Suy luận sức khỏe/hoàn cảnh cá nhân | Ngưỡng nhóm, hạn chế drill-down |
| Công khai link gói dữ liệu | Link dài hạn, không xác minh tải | Dữ liệu nhiều nguồn, khó thu hồi | Xác thực, TTL, quyền theo job |

### 21.4. Khi nào cần sàng lọc PIA/DPIA?

Những hoạt động nên xem xét sâu theo luật và hoàn cảnh:

- Theo dõi hành vi/vị trí chi tiết, kết hợp nhiều nguồn.
- Chia sẻ thông tin nhạy cảm hoặc về nhóm dễ bị tổn thương.
- Quy mô lớn, mục đích thứ cấp hoặc nhiều bên nhận.
- Lập hồ sơ và quyết định tự động có tác động quan trọng.
- Chia sẻ công khai hoặc người nhận không xác định.
- Công nghệ mới hoặc khó giám sát dữ liệu dùng tiếp.
- Chuyển dữ liệu hoặc chuỗi subprocessor phức tạp.

Đây **không phải danh sách tiêu chí luật đầy đủ**. Trong GDPR, Điều 35 có khung DPIA cho những hoạt động có khả năng dẫn đến rủi ro cao đối với quyền và tự do của cá nhân; luật khác có điều kiện khác. Không dùng một ngưỡng điểm nội bộ như “L×I ≥ 12” làm định nghĩa pháp lý.

### 21.5. Không dùng biện pháp an ninh thay nguyên tắc privacy

Mã hóa hoặc TLS có thể giảm rủi ro truy cập trái phép nhưng không tự xử lý:

- Gửi cho bên nhận không đúng mục đích.
- Dùng dữ liệu quá mức hoặc quá lâu.
- Thiếu minh bạch hay điều kiện xử lý.
- Tự công khai thông tin đúng theo code nhưng ngoài kỳ vọng.
- Khó thực hiện quyền ở bên nhận.

**Privacy by Design** cần cả lựa chọn về **có nên chia sẻ không** và **chia sẻ như thế nào**.

## 22. Quy trình phê duyệt chia sẻ mới

### Giai đoạn A — Đề xuất

Người đề nghị phải ghi:

- Mục đích và nghiệp vụ cụ thể.
- Bên nhận, vai trò dự kiến và người chịu trách nhiệm.
- Nhóm chủ thể, dữ liệu, bản ghi và độ chi tiết.
- Phương án không chia sẻ hoặc chia sẻ ít hơn.
- Kênh, tần suất, nơi lưu và thời hạn.
- Những hoạt động phụ hoặc chia sẻ tiếp.

Nếu đề nghị chỉ nói “đối tác muốn toàn bộ data để phân tích”, chưa đủ căn cứ thẩm định.

### Giai đoạn B — Rà soát điều kiện

Đầu mối có thẩm quyền xem:

- Mục đích ban đầu và mục đích của bên nhận.
- Cơ sở/điều kiện xử lý theo luật.
- Nghĩa vụ thông báo và lựa chọn.
- Vai trò/controller-processor và hợp đồng phù hợp.
- Chuyển dữ liệu, nhà xử lý phụ và địa điểm truy cập.
- Rủi ro privacy và PIA/DPIA nếu cần.
- Retention, quyền, khả năng xóa và sự cố.

### Giai đoạn C — Thiết kế kiểm soát kỹ thuật

Engineering/Ops chuẩn bị:

- API/data contract với allowlist trường.
- Phân quyền theo tài khoản, tenant, đối tượng và mục đích khi phù hợp.
- Cơ chế giới hạn số lượng và tần suất.
- Credential riêng và quyền thu hồi.
- Kiểm soát mạng/endpoint/vendor.
- Audit tối thiểu và cảnh báo.
- Gating trạng thái lựa chọn nếu luồng phụ thuộc vào điều kiện đó.
- Kế hoạch retention, xóa và dừng đồng bộ.

### Giai đoạn D — Kiểm thử và phê duyệt

Không chỉ test “vendor nhận được dữ liệu” mà phải thử:

- Người/bên không có quyền không nhận được.
- Các trường không được phép không xuất hiện.
- Người đã từ chối/rút lại mục đích liên quan không bị gửi ngoài điều kiện cho phép.
- API không đọc dữ liệu tenant khác.
- Retry không gửi lại dữ liệu đã bị hạn chế.
- Đường dừng và hết hạn hoạt động đúng.
- Vendor xử lý dữ liệu trong phạm vi hợp đồng được kiểm chứng ở mức phù hợp.

### Giai đoạn E — Vận hành và đánh giá lại

Khi phát hành:

- Ghi owner, phiên bản data contract và thời điểm bắt đầu.
- Theo dõi truy cập, xuất và thay đổi bên nhận.
- Có đường nhận phản ánh từ người dùng.
- Rà soát vendor và các quyền đã cấp theo lịch phù hợp.
- Chặn hoặc chuyển đánh giá khi thay mục đích, field, region hoặc subprocessor.

### Giai đoạn F — Chấm dứt

- Ngừng API/event/SDK và thu hồi quyền.
- Xử lý bản sao theo mục đích/nghĩa vụ.
- Đối soát yêu cầu quyền còn mở và vendor.
- Ghi kết quả, giới hạn và các ngoại lệ có căn cứ.
- Cập nhật bản đồ, thông báo và tài liệu hỗ trợ.

### 22.1. Sơ đồ phê duyệt

~~~mermaid
flowchart TD
    A[Đề nghị chia sẻ] --> B[Xác định chủ thể, dữ liệu, mục đích và bên nhận]
    B --> C{Có thể đạt mục đích mà không chia sẻ dữ liệu cá nhân?}
    C -- Có --> D[Không chia sẻ hoặc dùng kết quả tổng hợp]
    C -- Không --> E[Đánh giá cần thiết, vai trò và điều kiện xử lý]
    E --> F{Có nghĩa vụ đánh giá sâu hoặc chuyển dữ liệu?}
    F -- Có --> G[PIA/DPIA, review pháp lý và bảo đảm phù hợp]
    F -- Không --> H[Thiết kế data contract và kiểm soát]
    G --> H
    H --> I[Test API, quyền, payload, vendor và quyền cá nhân]
    I --> J{Tất cả điều kiện bắt buộc đã đạt?}
    J -- Chưa --> K[Giảm phạm vi, sửa hoặc tạm hoãn]
    K --> H
    J -- Có --> L[Phê duyệt đúng thẩm quyền và kích hoạt]
    L --> M[Giám sát và xử lý quyền]
    M --> N[Rà soát khi đổi mục đích, field, bên nhận, nơi xử lý]
    N --> E
    M --> O[Chấm dứt, thu hồi quyền, xóa/giữ đúng điều kiện]
~~~

**Sơ đồ quản trị không tự thay thế các nghĩa vụ luật định**, và không có nghĩa mọi chia sẻ đều phải thực hiện tuần tự từng bước trong trường hợp ứng phó khẩn cấp có quy trình đặc thù; nhưng những quyết định bắt buộc vẫn phải được thực hiện bởi người có thẩm quyền.

## 23. Phân vai RACI cho chia sẻ dữ liệu

### 23.1. Những vai trò thường tham gia

- **Business/Product owner:** Định nghĩa nhu cầu, mục đích và phạm vi.
- **Data owner:** Nắm nguồn và yêu cầu truy cập, quyết định trong thẩm quyền.
- **Engineering/Data team:** Thiết kế schema, quyền, API và kiểm thử.
- **Operations/SRE:** Vận hành credential, egress, retention, vendor và ngừng luồng.
- **Security:** Đánh giá kiểm soát, giám sát, điều tra và ứng phó sự cố.
- **Privacy/Legal:** Rà soát cơ sở/điều kiện xử lý, nghĩa vụ thông tin, hợp đồng, quyền và đánh giá tác động.
- **Procurement/Vendor owner:** Quản lý nhà cung cấp và hợp đồng.
- **Support:** Tiếp nhận phản ánh, yêu cầu quyền và giao tiếp đã được xác minh.

Không yêu cầu mọi doanh nghiệp phải có các phòng riêng; điều quan trọng là **phân định trách nhiệm**, kể cả khi một người kiêm nhiệm.

### 23.2. RACI minh họa

R = thực hiện, A = chịu trách nhiệm quyết định/giải trình trong quy trình nội bộ, C = tham vấn, I = được thông tin. **RACI không thay định nghĩa vai trò pháp lý hoặc thẩm quyền theo luật.**

| Hoạt động | Product/Owner | Data/Engineering | Ops/Security | Privacy/Legal | Vendor owner |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích chia sẻ | **A/R** | C | I | C | I |
| Đánh giá tính cần thiết và trường tối thiểu | A | **R** | C | C | C |
| Xác định điều kiện pháp lý, quyền và thông báo | C | C | C | **A/R** theo quy chế | C |
| Đánh giá vai trò/hợp đồng bên ngoài | C | I | C | **A/R** về nội dung pháp lý | **R** điều phối |
| Triển khai API và data contract | A về phạm vi nghiệp vụ | **R** | **A** về kiểm soát vận hành theo quy chế | C | I |
| Kiểm tra cross-tenant, export, egress | I | R | **A/R** về an ninh theo quy chế | C | C |
| Kích hoạt luồng theo quyết định đã duyệt | **A** trong thẩm quyền | R | R | C/phê duyệt điều kiện bắt buộc | C |
| Xử lý yêu cầu quyền ở bên nhận | C | R | R | **A** về phạm vi quyền | R phối hợp vendor |
| Điều tra truy cập/chia sẻ sai | I | R | **A/R** điều phối sự cố | C/đánh giá nghĩa vụ | R liên hệ đối tác |
| Chấm dứt, xóa và xác minh | A về mục đích | R | **R** | C | **R** phối hợp bên nhận |

Tùy tổ chức có thể đặt người A khác. Khi có DPO hoặc đầu mối chuyên môn cần tính độc lập, không gán mặc định toàn bộ rủi ro hoặc quyết định kinh doanh cho họ.

### 23.3. Ba ranh giới cần giữ

1. Người có **quyền kỹ thuật export** không tự có quyền quyết định mục đích.
2. Người **thẩm định pháp lý** không tự thực thi việc xóa ở mọi hệ thống.
3. Người **gửi phản hồi Support** không tự kết luận vendor đã xóa mọi bản sao nếu chưa có bằng chứng.

### 23.4. Khi tổ chức nhỏ không tách được người

Có thể dùng kiểm soát tương xứng: phê duyệt độc lập cho trường nhạy cảm/export rộng, log không tự sửa, quyền có thời hạn và rà soát sau tác vụ. Vẫn cần bảo đảm người thực hiện biết lúc nào phải **dừng và xin đánh giá đúng thẩm quyền**.

## 24. Xử lý chia sẻ nhầm hoặc ngoài phạm vi

### 24.1. Sự cố thường bắt đầu từ lỗi nhỏ

Ví dụ:

- Email tự hoàn thành sai địa chỉ người nhận.
- Link gói export mở cho người không đăng nhập.
- API bỏ kiểm tra tenant.
- Vendor nhận thêm trường sau một lần cập nhật SDK.
- Nhân viên tải danh sách về laptop và đồng bộ cloud cá nhân.
- Tệp hỗ trợ gửi cho nhóm chat có người ngoài dự án.
- Cổng công khai thông tin cá nhân theo mặc định.

### 24.2. Bước đầu cho người phát hiện

1. **Ghi dữ kiện tối thiểu:** Mã luồng/tệp, thời điểm, bên nhận, biểu hiện và dấu hiệu ảnh hưởng.
2. **Báo theo kênh sự cố** được chỉ định khi có khả năng dữ liệu đã tiếp cận ngoài phạm vi.
3. **Không phát tán thêm:** Tránh chụp/sao chép toàn bộ hồ sơ vào nhiều kênh chat.
4. **Khoanh vùng theo runbook:** Hạn chế link/quyền/egress nếu được ủy quyền.
5. **Bảo toàn chứng cứ phù hợp:** Không tự xóa hết log rồi tuyên bố đã giải quyết.
6. **Không kết luận sớm:** Chưa biết dữ liệu nào đã được tải hoặc ai đã xem thì ghi là chưa xác minh.

### 24.3. Những thông tin nhóm ứng phó cần xác định

| Câu hỏi | Nguồn kiểm chứng ví dụ |
| --- | --- |
| Dữ liệu gì, của những ai? | Schema, log phạm vi, dataset owner |
| Bên nào có thể xem/tải? | IAM, ACL, link setting, audit |
| Bắt đầu từ khi nào, kéo dài bao lâu? | Deploy/config history, access log |
| Đã có bản sao ngoài hệ thống chưa? | Download log, email, vendor records |
| Có nguồn nào tiếp tục chia sẻ không? | SDK, batch, queue, cron, API |
| Hậu quả với cá nhân có thể thế nào? | Loại dữ liệu, mục đích, nhóm bị ảnh hưởng |
| Có nghĩa vụ thông báo hoặc hành động pháp lý không? | Đánh giá của Privacy/Legal theo luật thực tế |

### 24.4. Thu hồi link không bảo đảm thu hồi tệp đã tải

Khi bên nhận đã download, cần đánh giá liệu có thể yêu cầu xóa/xác nhận hoặc có nghĩa vụ khác không; lời hứa từ người nhận chưa tự chứng minh mọi bản sao đã bị xóa. Hậu quả cần được đánh giá và ghi rõ giới hạn xác minh.

### 24.5. Nghĩa vụ thông báo không có một mốc chung

Thời hạn, ngưỡng, đối tượng và nội dung thông báo sự cố tùy luật áp dụng và đặc điểm sự kiện. Không tự áp một mốc từ GDPR hoặc một quy định ở nơi khác cho mọi tổ chức tại Việt Nam. Đội có thẩm quyền phải xem cả pháp luật, hợp đồng, mức rủi ro và phạm vi dữ liệu.

### 24.6. Kết thúc sự cố phải xử lý nguyên nhân

Nếu lỗi do endpoint thiếu kiểm tra tenant, chỉ đổi link hoặc xóa bản ghi không giải quyết nguyên nhân. Cần vá, test truy cập chéo, rà soát quyền và dữ liệu đã bị lộ, đánh giá nghĩa vụ, cập nhật runbook và bảo vệ quyền người liên quan.

## 25. Mẫu YAML: đăng ký một luồng chia sẻ

Đây là **mẫu giả định cho mục đích đào tạo**, không phải một hồ sơ pháp lý được phê duyệt. Các giá trị **pending** nghĩa là điều kiện tương ứng **chưa được xác minh**; không được dùng hồ sơ này để bật luồng chia sẻ dữ liệu thật.

~~~yaml
sharing_id: "PRIV-SHARE-EXAMPLE-001"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
chapter: "Chia sẻ và tiết lộ dữ liệu"
topic: "Chia sẻ nội bộ và chia sẻ bên ngoài"
source:
  system: "learning-service"
  data_owner: "learning-data-owner"
  data_subject_group: "Người học tham gia khóa"
  original_purpose: "Quản lý tiến độ học tập"
recipient:
  reference: "certificate-provider-demo"
  category: "external_organization"
  legal_role: "pending_activity_specific_assessment"
  subprocessor_review: "pending"
  processing_locations: "pending"
sharing_purpose:
  name: "Xác nhận điều kiện cấp chứng nhận"
  rationale: "Bên nhận chỉ cần xác minh hoàn thành khóa"
  prohibited_reuses:
    - "Tiếp thị độc lập"
    - "Lập hồ sơ hành vi ngoài phạm vi"
    - "Huấn luyện AI trên dữ liệu học viên"
data_scope:
  allowed_fields:
    - "certificateReference"
    - "courseReference"
    - "completionStatus"
  excluded_fields:
    - "homeAddress"
    - "phone"
    - "fullLearningHistory"
    - "supportChatContent"
    - "passwordHash"
    - "sessionToken"
  allowed_subjects: "Chỉ hồ sơ thuộc chương trình trong phạm vi"
  transfer_frequency: "Theo sự kiện được xác minh"
legal_and_privacy:
  purpose_compatibility_review: "pending"
  lawful_condition_review: "pending"
  privacy_notice_review: "pending"
  rights_and_objections_review: "pending"
  cross_border_review: "pending_if_applicable"
  pia_dpia_screening: "pending"
agreement:
  type: "pending_role_assessment"
  reference: null
technical_controls:
  transport: "Protected channel and approved endpoint"
  field_allowlist_enforced_server_side: true
  authenticated_recipient: true
  tenant_and_object_scope: "must_be_tested"
  live_payload_verified: false
  rate_and_export_limits: "must_be_defined"
  logging: "Metadata only, no raw personal-data payload"
  stop_and_revoke_mechanism: "must_be_tested"
lifecycle:
  retention_basis: "pending_purpose_and_law_review"
  deletion_or_return_on_end: "pending_agreement"
  downstream_copy_inventory: "pending"
  backup_handling: "pending_review"
  rights_request_contact: "pending"
incident:
  escalation_channel: "approved_incident_channel"
  recipient_notification_process: "pending_agreement"
governance:
  business_owner: "certificate-program-owner"
  technical_owner: "learning-integration-owner"
  privacy_reviewer: "designated-privacy-role"
  vendor_owner: "designated-vendor-role"
  authorized_decision: "not_approved"
  approval_reference: null
  change_triggers:
    - "Thêm field hoặc consumer"
    - "Thay mục đích hoặc vai trò bên nhận"
    - "Đổi region hoặc subprocessor"
    - "Thay retention hoặc cơ chế xóa"
    - "Sự cố, khiếu nại hoặc phát hiện sai payload"
status: "draft_do_not_activate"
~~~

### 25.1. Trạng thái phê duyệt phải có nguồn tin cậy

Không thể chỉ sửa **authorized_decision** thành **approved** bằng tay rồi coi như đã đáp ứng điều kiện. Hệ thống vận hành cần xác thực **ai phê duyệt, căn cứ, phiên bản, phạm vi và hạn hiệu lực**, đồng thời ngăn người cấu hình API tự mạo nhận thẩm quyền.

### 25.2. Mẫu YAML giúp quản trị nội bộ lẫn bên ngoài

Với **chia sẻ nội bộ**, trường recipient có thể mô tả nhóm/vai trò/service được ủy quyền; hợp đồng bên ngoài có thể không áp dụng nhưng vẫn cần quyền, mục đích và retention. Với **chia sẻ bên ngoài**, cần xem vai trò, hợp đồng/điều kiện, bên nhận, subprocessor và những nghĩa vụ khác.

### 25.3. Không lưu dữ liệu cá nhân thô trong sổ đăng ký

Hồ sơ chia sẻ chỉ cần **schema, nhóm dữ liệu, tham chiếu hợp đồng, mục đích, chủ sở hữu và bằng chứng**, không cần đính danh sách người học, email thật, ảnh giấy tờ hoặc gói export. Những thông tin audit và quản trị này cũng cần phân quyền và thời hạn lưu phù hợp.

### 25.4. Lý do giới hạn completionStatus

Trong ví dụ, bên cấp chứng nhận chỉ cần xác nhận điều kiện hoàn thành. Nếu tích hợp mới yêu cầu **điểm từng bài học và giờ truy cập**, cần giải thích tại sao những dữ liệu thêm là cần thiết, kiểm tra thông báo, điều kiện xử lý và thay đổi hợp đồng trước khi gửi.

## 26. Ví dụ TypeScript: tạo payload chia sẻ bằng allowlist

Đoạn code dưới đây minh họa việc **không đưa toàn bộ đối tượng người dùng cho bên nhận**, thay vào đó tạo một payload riêng với trường cần thiết. Đây không phải SDK sản xuất, hệ thống phân quyền đầy đủ hay bộ xác định điều kiện pháp lý.

~~~ts
type LearningRecord = {
  subjectId: string;
  tenantId: string;
  certificateReference: string;
  courseReference: string;
  completionStatus: "completed" | "not_completed";
  email: string;
  phone?: string;
  homeAddress?: string;
  supportChatContent?: string;
  detailedLearningHistory?: unknown;
};

type RecipientScope = {
  recipientId: string;
  allowedTenantIds: ReadonlySet<string>;
  allowedCourseReferences: ReadonlySet<string>;
  active: boolean;
  technicalContractVersion: "certificate-v1";
  // Cờ này phải được xác minh ở dịch vụ thẩm quyền có tin cậy,
  // không nhận từ request body hoặc đối tượng người dùng tự gửi.
  approvedForCertificatePurpose: boolean;
};

type CertificatePayload = {
  certificateReference: string;
  courseReference: string;
  completionStatus: "completed" | "not_completed";
};

type SharingDecision =
  | { allowed: true; payload: CertificatePayload }
  | { allowed: false; reason: string };

function prepareCertificateDisclosure(
  record: LearningRecord,
  recipient: RecipientScope
): SharingDecision {
  if (!recipient.active || !recipient.approvedForCertificatePurpose) {
    return { allowed: false, reason: "Bên nhận chưa đủ điều kiện" };
  }

  if (!recipient.allowedTenantIds.has(record.tenantId)) {
    return { allowed: false, reason: "Ngoài phạm vi tenant" };
  }

  if (!recipient.allowedCourseReferences.has(record.courseReference)) {
    return { allowed: false, reason: "Ngoài phạm vi khóa học" };
  }

  if (recipient.technicalContractVersion !== "certificate-v1") {
    return { allowed: false, reason: "Phiên bản data contract sai" };
  }

  // Chủ động tạo payload từ allowlist, KHÔNG spread cả record.
  const payload: CertificatePayload = {
    certificateReference: record.certificateReference,
    courseReference: record.courseReference,
    completionStatus: record.completionStatus
  };

  return { allowed: true, payload };
}

const exampleRecord: LearningRecord = {
  subjectId: "fake-student-001",
  tenantId: "fake-tenant-A",
  certificateReference: "CERT-EXAMPLE-1",
  courseReference: "COURSE-EXAMPLE-7",
  completionStatus: "completed",
  email: "learner@example.invalid",
  phone: "NOT-FOR-EXTERNAL-DISCLOSURE",
  homeAddress: "NOT-FOR-EXTERNAL-DISCLOSURE",
  detailedLearningHistory: [{ testOnly: true }]
};

const exampleRecipient: RecipientScope = {
  recipientId: "fake-cert-provider",
  allowedTenantIds: new Set(["fake-tenant-A"]),
  allowedCourseReferences: new Set(["COURSE-EXAMPLE-7"]),
  active: true,
  technicalContractVersion: "certificate-v1",
  approvedForCertificatePurpose: true
};

const exampleResult = prepareCertificateDisclosure(
  exampleRecord,
  exampleRecipient
);

// Kết quả hợp lệ của demo chỉ có:
// certificateReference, courseReference và completionStatus.
// Các trường email/phone/address/learningHistory không được gửi.
void exampleResult;
~~~

### 26.1. Những giả định của code phải được nói rõ

Để dùng trong hệ thống thật, cần thêm:

- Xác thực bên gọi và cơ chế lấy RecipientScope từ dịch vụ tin cậy.
- Quyết định pháp lý và mục đích được phê duyệt, không chỉ boolean.
- Kiểm tra người yêu cầu/chủ thể và tình trạng lựa chọn khi liên quan.
- Đồng bộ quyền và trạng thái từ nguồn, ngăn dữ liệu stale.
- Chống lạm dụng, export hàng loạt, rate limit, replay.
- Bảo vệ vận chuyển, secret, audit và môi trường.
- Chính sách retention/xóa bên nhận và quy trình sự cố.
- Test tích hợp chứng minh request thực tế không có field ngoài contract.

### 26.2. Vì sao không dùng toán tử spread?

Một cách làm nguy hiểm là tạo object mới bằng **toàn bộ record** rồi loại vài trường được nhớ đến. Khi schema nguồn bổ sung trường nhạy cảm, payload có thể tự mở rộng. **Allowlist theo mục đích** giảm rủi ro này.

### 26.3. Dữ liệu giả vẫn phải tránh gửi tới live vendor

Đoạn code dùng email miền **example.invalid** và dữ liệu giả; khi chạy thử nên sử dụng sandbox/mock endpoint. Không dùng một danh sách địa chỉ thật chỉ để kiểm tra rằng các trường đã bị loại.

### 26.4. Giới hạn của việc chỉ bỏ trường

Một mã chứng nhận có thể cho phép người ngoài suy luận danh tính nếu mã được liên kết với hồ sơ công khai. Cần xem **cách bên nhận truy vấn, khả năng đoán mã, nơi công bố và khả năng liên kết** ngoài dữ liệu trực tiếp.

## 27. Ví dụ TypeScript: cổng chia sẻ theo mục đích và trạng thái

Chia sẻ thuộc mục đích phụ có thể cần kiểm tra điều kiện xử lý hoặc lựa chọn trước khi gửi. Đoạn mã chỉ minh họa **một cơ chế chặn kỹ thuật**, không tự suy quyết định pháp lý. Nó đặt trạng thái “chưa xác định” ở hướng **không tự chia sẻ** đối với một luồng thực sự phụ thuộc vào điều kiện được kiểm tra.

~~~ts
type SharingPurpose = "marketing" | "transactional";
type ChoiceStatus = "unknown" | "granted" | "denied" | "revoked";

type PurposeAuthorization = {
  purpose: SharingPurpose;
  recipientId: string;
  active: boolean;
  conditionVerifiedByTrustedService: boolean;
  noticeVersion: string;
  policyVersion: string;
};

type SubjectChoice = {
  purpose: "marketing";
  status: ChoiceStatus;
  verifiedAtEpochMs: number;
  choiceVersion: string;
};

type GateResult = { canShare: boolean; explanation: string };

function mayDiscloseForMarketing(
  authorization: PurposeAuthorization,
  choice: SubjectChoice | null,
  requiredChoiceVersion: string,
  nowEpochMs: number
): GateResult {
  if (authorization.purpose !== "marketing") {
    return { canShare: false, explanation: "Sai mục đích" };
  }
  if (!authorization.active ||
      !authorization.conditionVerifiedByTrustedService) {
    return { canShare: false, explanation: "Chưa đủ điều kiện xử lý" };
  }
  if (!authorization.noticeVersion || !authorization.policyVersion) {
    return { canShare: false, explanation: "Thiếu phiên bản điều kiện" };
  }
  if (!choice ||
      choice.purpose !== "marketing" ||
      choice.choiceVersion !== requiredChoiceVersion ||
      choice.status !== "granted") {
    return { canShare: false, explanation: "Không có lựa chọn đủ phạm vi" };
  }
  if (choice.verifiedAtEpochMs > nowEpochMs) {
    return { canShare: false, explanation: "Dấu thời gian bất thường" };
  }
  return { canShare: true, explanation: "Qua cổng lựa chọn minh họa" };
}

// Hàm KHÔNG xác định hoạt động marketing cụ thể có bắt buộc
// dựa trên consent theo luật hay không. Nó chỉ minh họa một
// luồng mà tổ chức đã xác định là cần kiểm tra trạng thái này.
// Server và batch/queue/vendor phải áp dụng gating tương ứng.
// Không dùng trạng thái từ client không đáng tin cậy.
~~~

### 27.1. Không dùng cùng một cổng cho mọi hoạt động

Email giao dịch thực sự cần cho dịch vụ chính có thể thuộc hoạt động và điều kiện khác với email quảng cáo. Không được tự dùng kết quả cổng marketing để chặn mọi giao dịch hoặc tự dùng “transactional” làm nhãn che một chiến dịch tiếp thị.

### 27.2. Race condition và hàng đợi

Nếu một job marketing được xếp hàng khi trạng thái đang hợp lệ nhưng người dùng rút lại trước lúc gửi, cần xác định **khi nào kiểm tra lại trạng thái, cách hủy/suppress job và cách phối hợp nhà cung cấp** theo nghĩa vụ áp dụng. Không chỉ kiểm tra tại thời điểm bấm nút rồi để mọi batch sau đó chạy không kiểm soát.

### 27.3. Dữ liệu đã chia sẻ trước khi rút lại

Thay đổi lựa chọn có thể yêu cầu ngừng chia sẻ tương lai và xử lý dữ liệu đã chuyển trong phạm vi quyền/điều kiện áp dụng. Không tự tuyên bố “mọi dữ liệu đã bị xóa ở tất cả bên nhận” chỉ vì hàm trả **canShare: false**.

### 27.4. Kiểm tra đúng mục đích và phiên bản

Một lựa chọn cho **mục đích A** không tự được dùng cho **mục đích B**. Khi mục đích hoặc thông tin thay đổi đáng kể, cần đánh giá phạm vi lựa chọn/điều kiện hiện tại và cập nhật giao diện, dữ liệu trạng thái và cổng xử lý tương ứng.

## 28. Kiểm thử chia sẻ nội bộ và bên ngoài

### 28.1. Kiểm thử phân quyền

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Nhân viên Support xem hồ sơ thuộc ticket được giao | Chỉ các trường cần trong phạm vi được phép |
| Nhân viên thử truy cập hồ sơ không thuộc nhiệm vụ | Bị từ chối hoặc kiểm soát phù hợp tại backend |
| Tài khoản tenant A yêu cầu dữ liệu tenant B | Không trả dữ liệu khác tenant |
| Vendor hết hợp đồng gọi API cũ | Credential/quyền bị thu hồi |
| Người dùng có quyền xem nhưng không có quyền export | API export từ chối |
| Tài khoản break-glass hết thời hạn | Quyền mở rộng không còn hiệu lực |
| Nhà thầu chuyển nhóm | Không giữ quyền dự án cũ vô hạn |

### 28.2. Kiểm thử data contract

- Gọi API và ghi nhận **danh sách field** của response thực tế trong môi trường thử, không cần lưu giá trị thật.
- Xác nhận không có trường ngoài allowlist khi schema nguồn cập nhật.
- Kiểm tra số bản ghi, tenant, khóa học, chương trình và thời gian được phép.
- Kiểm tra event retry/dead-letter không đính toàn bộ object cá nhân.
- Xác nhận không có token/OTP/passwordHash trong log hoặc payload.
- Kiểm tra cách xử lý bản ghi null, lịch sử, người đại diện và dữ liệu của người thứ ba.

### 28.3. Kiểm thử trạng thái lựa chọn

1. Chưa có lựa chọn cho mục đích cần lựa chọn.
2. Người dùng từ chối.
3. Người dùng đồng ý đủ phạm vi.
4. Người dùng rút lại.
5. Lựa chọn thay đổi ở một thiết bị nhưng batch chạy ở thiết bị/server khác.
6. Phiên bản thông báo hoặc mục đích thay đổi.
7. SDK tải trước khi UI hiển thị lựa chọn.
8. Vendor có dữ liệu cũ và nhận tín hiệu dừng/xóa theo yêu cầu phù hợp.

### 28.4. Kiểm thử vendor và kênh

| Kênh | Kiểm tra |
| --- | --- |
| Email/CSV | Đúng người nhận, giảm trường, quyền tải, hạn file |
| API | Mức quyền, rate limit, credential và endpoint |
| SDK | Network request trước/sau điều kiện, data field và recipient |
| Dashboard | Quyền drill-down, export, filter nhóm nhỏ |
| Webhook | Subscriber, chữ ký phù hợp, payload, retry và cách dừng |
| Cloud bucket | ACL, quyền tải, vùng lưu, bản sao và TTL |
| Remote support | Ai xem được, thời hạn và ghi hình theo quy trình |
| AI | Prompt, log, nơi nhận, lưu và dùng tiếp ngoài mục đích |

### 28.5. Test phát hành sau thay đổi

Khi thêm field mới vào event hoặc nâng SDK, cần kiểm tra **so sánh payload trước và sau**, destination/host, thông báo và điều kiện liên quan. Không chỉ dựa trên unit test chức năng của tích hợp.

### 28.6. Không dùng dữ liệu thật để kiểm tra việc không rò rỉ

Ưu tiên dữ liệu giả, tài khoản thử, bản ghi tình huống và môi trường sandbox; việc dùng dữ liệu cá nhân thật trong kiểm thử có thể tạo rủi ro mới và cần đánh giá riêng. Không tự gửi hàng nghìn hồ sơ khách thật tới vendor chỉ để chứng minh API đã giới hạn trường.

## 29. Tám tình huống thực hành

Các tình huống dưới đây là **giả định để thực hành**, không đưa ra kết luận về doanh nghiệp có thật hoặc tự xác định hành vi là hợp pháp/bất hợp pháp theo một quốc gia cụ thể.

### Tình huống A — Bộ phận nội bộ muốn xem mọi hồ sơ học viên

Đội Product muốn dùng dashboard dữ liệu học tập cho mọi nhân viên để “hiểu người dùng”. Dashboard chứa tên thật, bài học đã xem, thời gian truy cập, điểm và nội dung khiếu nại. Phần lớn nhân viên chỉ cần tỷ lệ hoàn thành tổng thể.

**Phân tích:** Cùng một tổ chức không tự tạo nhu cầu xem hồ sơ cá nhân chi tiết. Mục tiêu phân tích tổng thể có thể đạt bằng báo cáo tổng hợp hoặc dữ liệu đã được xử lý giảm khả năng nhận diện phù hợp.

**Hướng xử lý:**

1. Tách báo cáo thống kê khỏi hồ sơ chi tiết.
2. Giới hạn drill-down theo vai trò, nhiệm vụ và nhóm người học.
3. Xem nguy cơ suy luận từ nhóm nhỏ.
4. Kiểm tra quyền export ở backend.
5. Rà soát mục đích và retention của BI/data warehouse.
6. Cấp quyền theo thời hạn, audit truy cập bất thường.

**Bài học:** **Chia sẻ nội bộ quá rộng vẫn có thể xâm phạm quyền riêng tư.**

### Tình huống B — Email giao dịch dùng lại để gửi quảng cáo

Khách hàng nhập email khi đăng ký học. Hệ thống dùng một provider gửi mã xác thực. Sau đó Marketing đề nghị provider gửi chiến dịch khóa học mới tới toàn bộ địa chỉ, viện dẫn “email đã được chia sẻ cho vendor rồi”.

**Phân tích:** Dữ liệu đã đến email provider cho mục đích giao dịch không tự cho phép mục đích tiếp thị. Cần phân biệt loại thông điệp, cơ sở/điều kiện xử lý, lựa chọn/điều kiện liên quan và việc dùng tiếp ở vendor.

**Hướng xử lý:**

1. Xác định mục đích và phạm vi đã được phê duyệt.
2. Xem thông báo/điều kiện cho marketing theo luật áp dụng.
3. Tách danh sách và luồng gửi theo mục đích.
4. Gate trạng thái xử lý tại nguồn và provider khi cần.
5. Kiểm tra batch/queue khi cá nhân thay đổi lựa chọn.
6. Không gắn nhãn mọi email là “giao dịch” để né kiểm soát.

**Bài học:** **Cùng một nhà cung cấp, cùng một trường email nhưng mục đích chia sẻ có thể khác nhau.**

### Tình huống C — CSV gửi nhầm cho đối tác

Nhân viên xuất CSV gồm họ tên, địa chỉ, email và lịch sử thanh toán để giúp đối tác xử lý một giao dịch. Hệ thống autocomplete chọn một địa chỉ email gần giống tên người nhận; tệp được gửi đi. Người nhận báo đã mở file nhưng nói sẽ xóa.

**Phân tích:** Có thể đã có tiết lộ cho người không được phép; mức hậu quả phụ thuộc loại dữ liệu, số người, khả năng tải/sao chép và tình huống. Cam kết xóa của người nhận chưa tự chứng minh mọi bản sao đã được xử lý.

**Hướng xử lý:**

1. Báo sự cố theo kênh phù hợp ngay khi phát hiện.
2. Xác định tệp, phạm vi người nhận, loại dữ liệu và thời điểm.
3. Hạn chế truy cập hoặc thu hồi link khi khả thi, không phá bằng chứng.
4. Đầu mối chuyên trách đánh giá nghĩa vụ thông báo và khắc phục.
5. Chuyển quy trình sang portal/transfer có quyền hạn khi phù hợp.
6. Giảm trường và kiểm tra người nhận trước lần gửi tiếp theo.

**Bài học:** **Dữ liệu thừa trong tệp làm tăng hậu quả của một lỗi chọn địa chỉ đơn giản.**

### Tình huống D — Đối tác cấp chứng nhận xin toàn bộ lịch sử học

Một đối tác cần xác nhận ai đủ điều kiện được cấp chứng nhận, nhưng muốn nhận cả lịch sử từng bài học, thời điểm truy cập, địa chỉ và nội dung hỗ trợ “để có cái nhìn toàn diện”.

**Phân tích:** Mục tiêu cấp chứng nhận có thể chỉ cần trạng thái đạt, thông tin trên chứng nhận và mã khóa tương ứng. Việc chia sẻ sâu hơn cần chứng minh tính cần thiết và điều kiện riêng; không tự dùng lời giải thích “đối tác cần” thay đánh giá.

**Hướng xử lý:**

1. Xác định những điều kiện cấp chứng nhận thật sự.
2. Thiết kế data contract gửi kết quả tối thiểu.
3. Kiểm tra vai trò và mục đích dùng dữ liệu của đối tác.
4. Xem thông báo, cơ sở/điều kiện và quyền của cá nhân.
5. Test API với fixture, chặn trường ngoài allowlist.
6. Quy định retention và xử lý dữ liệu sau khi cấp chứng nhận.

**Bài học:** **Chỉ gửi bằng chứng cần thiết cho nghiệp vụ, không tự chia toàn bộ hành vi người dùng.**

### Tình huống E — Vendor CRM thêm công cụ AI và nhà xử lý phụ

Nhà cung cấp CRM thông báo tích hợp AI để tóm tắt mọi ticket và mở quyền hỗ trợ từ một khu vực mới. Product nói chỉ là “cải thiện dịch vụ”, không cần xem lại vì hợp đồng đang còn hiệu lực.

**Phân tích:** Dữ liệu ticket có thể gồm nội dung nhạy cảm hoặc thông tin người khác. Luồng AI và nơi hỗ trợ mới có thể thay đổi bên nhận, mục đích dùng tiếp, quyền truy cập, retention và điều kiện chuyển dữ liệu theo luật áp dụng.

**Hướng xử lý:**

1. Xác định payload nào được đưa vào AI, có thể dùng tóm tắt đã giảm không.
2. Xem vai trò và hợp đồng đối với AI/subprocessor.
3. Đánh giá quốc gia/vùng truy cập và điều kiện liên quan.
4. Kiểm tra quyền, retention, khả năng tắt và xóa.
5. Cập nhật thông báo/đánh giá tác động nếu yêu cầu.
6. Không bật tự động chỉ vì vendor giới thiệu tính năng.

**Bài học:** **Thay đổi tính năng phía nhà cung cấp có thể là thay đổi chia sẻ dữ liệu đáng kể dù UI của tổ chức không đổi.**

### Tình huống F — Truy cập chéo tenant qua API

Một API hỗ trợ dùng endpoint **/student/{id}**. Người dùng đăng nhập tenant A có thể thay ID trên URL để đọc hồ sơ tenant B vì backend chỉ kiểm tra trạng thái đăng nhập.

**Phân tích:** Đây là lỗi phân quyền theo đối tượng/tenant dẫn đến khả năng tiết lộ ngoài phạm vi. Không thể khắc phục chỉ bằng ẩn link khỏi UI.

**Hướng xử lý:**

1. Khoanh vùng theo incident runbook, đánh giá quyền đã bị dùng.
2. Kiểm tra authorization ở backend với tenant và tài nguyên.
3. Rà soát những endpoint khác dùng cùng mẫu quyền.
4. Test chéo tenant bằng dữ liệu giả, với cả quyền đọc/export.
5. Đánh giá dữ liệu đã tiếp cận và nghĩa vụ liên quan.
6. Cập nhật audit và kiểm thử hồi quy.

**Bài học:** **Xác thực tài khoản không đồng nghĩa được phép xem mọi đối tượng dữ liệu.**

### Tình huống G — Người học rút lại lựa chọn nhưng queue vẫn gửi

Người học đã từ chối một mục đích cá nhân hóa dựa trên dữ liệu chia sẻ cho vendor. UI hiện từ chối, nhưng sự kiện trong queue và job retry tiếp tục gửi ID thiết bị, thời điểm học và khóa vừa xem tới bên nhận.

**Phân tích:** Trạng thái lựa chọn ở giao diện không đủ; cần xem điều kiện xử lý ở thời điểm phát sự kiện và thực thi tại queue/batch/vendor. Các bản ghi đã gửi trước đó có thể cần xử lý riêng theo luật/điều kiện.

**Hướng xử lý:**

1. Xác định chính xác mục đích và điều kiện được yêu cầu.
2. Dừng luồng đang tiếp diễn ngoài phạm vi khi phù hợp.
3. Kiểm tra cách đánh giá lại trạng thái trước khi gửi từ queue.
4. Phân biệt hoạt động đang ngừng với dữ liệu đã đến vendor.
5. Phối hợp bên nhận xử lý nghĩa vụ phát sinh.
6. Test đa thiết bị, rút lại và retry, không chỉ nhấn nút UI.

**Bài học:** **Quyền lựa chọn chỉ có ý nghĩa khi toàn bộ luồng chia sẻ thực thi trạng thái đó.**

### Tình huống H — Bảng thành tích được công khai theo mặc định

Ứng dụng học tập ra mắt bảng xếp hạng có tên thật, điểm từng bài và thứ hạng, ai có link cũng xem được. Sau khi có phản ánh, đội phát triển tắt trang public nhưng kết quả đã được người khác chụp ảnh và chia sẻ lại.

**Phân tích:** Công khai dữ liệu có thể tạo hậu quả khó đảo ngược; điều kiện cần xem gồm mục đích, mức kỳ vọng, tính cần thiết của tên thật, lựa chọn và cơ chế hiển thị, nhóm người chịu ảnh hưởng. Tắt trang ở nguồn không thu hồi mọi bản sao đã phát tán.

**Hướng xử lý:**

1. Đánh giá và dừng/giới hạn hiển thị theo quy trình nếu cần.
2. Xác định phạm vi đã công khai và hậu quả đối với cá nhân.
3. Xem nghĩa vụ thông báo/khắc phục và tiếp nhận yêu cầu quyền.
4. Thiết kế riêng tư theo mặc định khi phù hợp, giảm trường.
5. Kiểm tra server-side authorization thay vì link bí mật.
6. Giải thích phạm vi có thể thu hồi và giới hạn của bản sao bên ngoài.

**Bài học:** **Công khai là một hình thức chia sẻ có khả năng mất kiểm soát dữ liệu đặc biệt cao.**

## 30. Bảng kiểm trước, trong và sau hoạt động chia sẻ

### 30.1. Trước khi chia sẻ nội bộ

| Câu hỏi | Dấu hiệu đã đáp ứng |
| --- | --- |
| Người yêu cầu có nhiệm vụ và mục đích cụ thể? | Ticket/nguồn công việc hoặc nghiệp vụ rõ |
| Có thể dùng dữ liệu tổng hợp, bút danh hoặc ít trường hơn? | Đã xem phương án giảm dữ liệu |
| Tài khoản/người nhận có quyền phù hợp? | RBAC/ABAC, đối tượng, tenant, thời hạn |
| Truy cập có giới hạn ở nhiệm vụ đang thực hiện? | Need-to-know, không cấp quyền toàn hệ thống tùy tiện |
| Dữ liệu nhạy cảm/nhóm dễ bị tổn thương có cần review? | Kiểm soát, thẩm quyền và rủi ro được xem |
| Giao diện chỉ hiển thị những gì cần? | UI và backend cùng áp dụng giới hạn |
| Có khả năng export hoặc chụp/tải dữ liệu hàng loạt? | Quyền export riêng và giám sát phù hợp |
| Có bị tạo bản sao qua email, chat, BI hoặc log? | Data flow và retention được quản lý |
| Quyền có hết hạn/thu hồi được không? | Có owner, trigger xem lại quyền |
| Audit đủ giải trình mà không ghi thêm dữ liệu thừa? | Mã tham chiếu, người, mục đích và thao tác |

### 30.2. Trước khi chia sẻ bên ngoài

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Bên nhận là ai và ở vai trò nào? | Hồ sơ vai trò theo hoạt động |
| Có mục đích cụ thể và cần thiết không? | Mô tả nghiệp vụ, lý do và phương án ít dữ liệu |
| Người dùng được thu dữ liệu ban đầu vì mục đích gì? | Data catalog, thông tin đã cung cấp |
| Có cơ sở/điều kiện xử lý phù hợp chưa? | Rà soát theo luật và hoạt động |
| Có thông báo/lựa chọn liên quan cần đáp ứng không? | Bản thông báo, trạng thái và cơ chế kỹ thuật |
| Có dữ liệu nhạy cảm hoặc nhóm dễ tổn thương không? | Sàng lọc tác động và kiểm soát |
| Có hợp đồng/thỏa thuận hoặc cơ chế pháp lý cần thiết không? | Tài liệu hợp với vai trò và luật |
| Bên nhận có dùng dữ liệu cho mục đích riêng? | Ranh giới mục đích và quyền dùng tiếp |
| Có subprocessor hoặc truy cập từ nơi khác không? | Bản đồ vendor và điều kiện chuyển dữ liệu |
| Field và bản ghi được giới hạn ở nguồn chưa? | Data contract, allowlist và scope |
| Có cơ chế dừng, thu hồi hoặc sửa/xóa không? | Runbook, endpoint, đầu mối và chính sách |
| Có biết retention và bản sao tại bên nhận? | Cam kết, cơ chế và bằng chứng phù hợp |
| Có đường báo sự cố và phối hợp? | Contact, trách nhiệm, nội dung báo và quy trình |
| Có cần PIA/DPIA hoặc review chuyên môn không? | Sàng lọc và quyết định theo luật |
| Ai phê duyệt và ai kiểm tra sau phát hành? | Owner, review, ngày, điều kiện và test |

### 30.3. Kiểm tra kỹ thuật trước khi kích hoạt

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Gọi từ client không thuộc danh mục | Từ chối trước khi trả dữ liệu |
| Truy cập sai tenant hoặc sai object | Bị chặn tại server |
| Request export không có quyền | Bị từ chối |
| Payload có field không được phê duyệt | Không xuất hiện ở đích |
| Schema nguồn được thêm dữ liệu nhạy cảm | Contract không tự gửi thêm |
| SDK chạy khi chưa đủ điều kiện cho mục đích | Không gửi ngoài phạm vi được phép |
| Người dùng từ chối/rút lại mục đích liên quan | Luồng được kiểm soát ở API, batch, queue, vendor |
| Vendor đổi endpoint trái cấu hình | Egress/policy chặn hoặc chuyển review |
| Token/hợp đồng hết hạn | Quyền bị thu hồi |
| Sai dữ liệu trong gói chia sẻ | Có cách đính chính/cập nhật phù hợp |
| Kết thúc mục đích | Dừng luồng, xử lý bản sao và audit |
| Thay người phụ trách | Owner mới và quyền được rà soát |

### 30.4. Khi hoạt động đang vận hành

Theo dõi:

- Có thêm người nhận hoặc tài khoản không thuộc dự kiến?
- Payload thực tế có nhiều trường hơn data contract?
- Có đợt export lớn khác thường hoặc ngoài thời gian làm việc?
- SDK/tag manager có thay endpoint hay loại dữ liệu?
- Bên nhận có đổi mục đích, subprocessor, vùng xử lý hoặc chính sách lưu?
- Có yêu cầu quyền nào còn chờ xác nhận từ bên nhận?
- Có phản ánh người dùng về quảng cáo, công khai hoặc thông tin sai?
- Quyền cũ có được xem lại sau khi dự án hoàn tất?
- Có sự cố hoặc near-miss cần cập nhật hồ sơ rủi ro?

Không sử dụng việc “không có báo cáo sự cố” làm chứng cứ duy nhất rằng mọi chia sẻ đều đúng. Có thể hệ thống chưa giám sát đủ hoặc người dùng không biết dữ liệu đã đến đâu.

### 30.5. Khi ngừng chia sẻ

1. Xác nhận mục đích đã kết thúc hoặc quyết định dừng theo quy trình.
2. Thu hồi quyền IAM, API key, webhook, SDK/subscription trong phạm vi.
3. Kiểm tra batch, queue, retries và bản sao dự kiến.
4. Xác định dữ liệu cần xóa/trả lại/giữ theo nghĩa vụ.
5. Phối hợp bên nhận và subprocessor có liên quan.
6. Kiểm chứng kết quả trong phạm vi thực tế; không hứa vượt bằng chứng.
7. Cập nhật data catalog, hồ sơ quyền và thông báo khi cần.
8. Xem lại rủi ro, các quyền của cá nhân và yêu cầu đang mở.

### 30.6. Bảng kiểm cho yêu cầu từ cơ quan hoặc bên ngoài

- Người yêu cầu có xác thực và thẩm quyền phù hợp chưa?
- Căn cứ yêu cầu, phạm vi dữ liệu và điều kiện cung cấp là gì?
- Có lệnh hoặc nghĩa vụ bảo toàn dữ liệu hay giới hạn thông báo không?
- Ai có quyền quyết định và ai thực thi?
- Có dữ liệu của người không liên quan cần loại bỏ không?
- Có thời hạn/biện pháp bảo vệ trong chuyển giao không?
- Audit thế nào mà không làm lộ thêm hồ sơ?
- Thủ tục xem xét lại, khiếu nại hoặc thông báo theo luật có liên quan không?

**Support tuyến đầu không tự xác nhận một yêu cầu chỉ bằng logo hoặc cách xưng danh của người gửi.** Không tự chặn yêu cầu hợp lệ khi pháp luật buộc hợp tác, mà chuyển đúng người có thẩm quyền để xác minh và xử lý.

### 30.7. Kênh giao tiếp với cá nhân

Nếu người dùng hỏi “Dữ liệu của tôi đã được chia sẻ cho ai?”, một câu trả lời trách nhiệm cần dựa trên **hồ sơ bên nhận thực tế, mục đích và các quyền trong luật áp dụng**, không chỉ liệt kê các hãng lớn mà bỏ sót dịch vụ phụ. Nếu chưa xác minh được, tiếp nhận yêu cầu và chuyển đầu mối phù hợp; không suy đoán hoặc khẳng định tuyệt đối.

## 31. Những ngộ nhận thường gặp

**“Chia sẻ trong công ty thì không có rủi ro privacy.”** Sai. Nhân viên có quyền nhưng không có mục đích hợp lệ vẫn có thể dùng dữ liệu ngoài nhiệm vụ.

**“Cùng tập đoàn nghĩa là cùng một controller.”** Không tự động. Vai trò phụ thuộc tổ chức và hoạt động, có thể có nhiều pháp nhân và mục đích.

**“Bên nhận nào cũng là processor.”** Không. Có thể là controller độc lập, joint controller, cơ quan có thẩm quyền, cá nhân hoặc nhóm nội bộ.

**“Đã ký NDA thì mọi chia sẻ đều được phép.”** NDA không thay điều kiện xử lý, tính cần thiết, thông báo, retention hoặc quyền.

**“Hợp đồng dịch vụ tạo ra căn cứ hợp pháp để gửi mọi dữ liệu.”** Hợp đồng giữa các tổ chức không tự đáp ứng mọi điều kiện đối với cá nhân.

**“Chỉ tải về mới là chia sẻ, xem dashboard không tính.”** Truy cập xem cũng có thể tạo hoạt động xử lý và cần kiểm soát.

**“Tên bị xóa khỏi tập dữ liệu nghĩa là dữ liệu đã vô danh.”** Có thể còn khả năng tái nhận diện từ vị trí, chuỗi sự kiện, ID hoặc kết hợp nguồn.

**“Hash email chắc chắn an toàn để gửi cho mạng quảng cáo.”** Hash có thể cho phép liên kết hoặc đối chiếu; mục đích và điều kiện xử lý vẫn cần xem.

**“Mã hóa bảo đảm bên nhận không thể lạm dụng dữ liệu.”** Bên nhận được phép giải mã có thể dùng tiếp ngoài mục đích nếu không có kiểm soát phù hợp.

**“Chia sẻ theo API luôn an toàn hơn gửi file.”** API có thể đồng bộ liên tục, trả sai tenant hoặc truyền nhiều field; cần đánh giá cả thiết kế và tần suất.

**“Bên nhận đã có email nên có thể dùng cho mọi chiến dịch.”** Cùng trường dữ liệu nhưng mục đích giao dịch và quảng cáo có thể khác nhau.

**“Bảng thành tích public không phải tiết lộ vì người dùng có tài khoản.”** Công khai ngoài phạm vi/kỳ vọng vẫn cần xem mục đích, điều kiện và hậu quả.

**“Một link khó đoán là đủ xác thực người xem.”** Link có thể bị chuyển tiếp hoặc lộ qua log, lịch sử; phải thiết kế quyền truy cập tương xứng.

**“Công khai đã tắt là mọi bản sao đã biến mất.”** Người khác có thể đã tải/chụp lại; cần đánh giá hậu quả và giới hạn.

**“Nhà cung cấp không xuất hiện trong danh sách hợp đồng thì chắc không nhận dữ liệu.”** SDK, tag manager hoặc SaaS phụ có thể tạo luồng chưa được ghi nhận.

**“Cập nhật chính sách là đủ để chia sẻ dữ liệu mới.”** Cần xem điều kiện pháp lý và hành vi kỹ thuật, không chỉ văn bản.

**“Người dùng đồng ý một mục đích là đủ cho mọi mục đích khác.”** Mục đích và phạm vi lựa chọn phải được đánh giá theo điều kiện áp dụng.

**“Tất cả chia sẻ đều phải dựa trên consent.”** Không tự động; cơ sở/điều kiện khác có thể áp dụng tùy luật và hoạt động.

**“Nếu người dùng rút lại consent thì bắt buộc xóa mọi dữ liệu từng xử lý.”** Cần phân biệt mục đích, dữ liệu, nghĩa vụ lưu và quyền theo luật.

**“API đã chặn gửi mới nên bên nhận không còn dữ liệu.”** Dữ liệu cũ có thể ở cơ sở dữ liệu, backup, log hoặc subprocessor.

**“Chia sẻ qua server ở Việt Nam thì không có vấn đề xuyên biên giới.”** Quyền remote access hoặc đường SDK/vendor có thể phát sinh xử lý ở nơi khác, tùy khái niệm luật áp dụng.

**“Mọi chuyển dữ liệu xuyên biên giới có một thủ tục duy nhất ở mọi quốc gia.”** Điều kiện khác nhau theo pháp luật, vai trò và hoạt động.

**“Vendor tuyên bố xóa tức là mọi subprocessor cũng đã xóa.”** Phải xem phạm vi cam kết và bằng chứng, không suy rộng ngoài xác minh.

**“Càng nhiều người có quyền xem thì hỗ trợ càng nhanh.”** Quyền rộng có thể tăng rủi ro lạm dụng, gửi nhầm và khó truy vết.

**“Ẩn nút export đủ để ngăn xuất dữ liệu.”** Nếu API export vẫn cho gọi, kiểm soát UI không đủ.

**“Một API dùng nội bộ không cần xác thực.”** Private network không thay kiểm tra service/object/tenant và mục đích.

**“Không có hacker nên không có sự cố dữ liệu.”** Gửi nhầm, công khai theo thiết kế sai phạm vi và dùng ngoài mục đích vẫn có thể gây tổn hại.

**“Rủi ro thấp theo ma trận tự cho phép chia sẻ.”** Điểm quản trị không thay thế điều kiện pháp lý và các nghĩa vụ cụ thể.

**“Không thấy log bên nhận tức là họ chưa truy cập.”** Có thể chưa đủ giám sát; cần ghi độ bất định và nguồn khác.

**“Muốn giải trình phải lưu toàn bộ payload vào audit.”** Audit chứa raw PII tạo thêm kho cần bảo vệ; thường có thể ghi metadata và mã tham chiếu phù hợp.

**“Chỉ nhà cung cấp lớn mới cần review.”** Một nhà thầu nhỏ có quyền đọc hồ sơ nhạy cảm cũng có thể tạo rủi ro lớn.

**“Privacy là việc của Legal, không phải Engineering/Ops.”** Luồng dữ liệu thật, quyền, SDK, queue, log và xóa phụ thuộc triển khai kỹ thuật hằng ngày.

## 32. Câu hỏi tự kiểm tra và bài tập

### 32.1. Câu hỏi kiểm tra khái niệm

1. Hãy phân biệt **truy cập**, **chia sẻ**, **tiết lộ** và **công khai** bằng bốn ví dụ khác nhau.
2. Vì sao một nhân viên trong cùng pháp nhân không tự có quyền đọc hồ sơ người khác khi không có nhiệm vụ?
3. Chia sẻ nội bộ qua dashboard khác gì việc gửi CSV qua email về khả năng bản sao và thu hồi?
4. Nêu ba tình huống một processor có thể khác controller độc lập theo hoạt động thực tế.
5. Tại sao tên “đối tác”, “vendor” hoặc “công ty con” không đủ để xác định vai trò pháp lý?
6. Vì sao hợp đồng thương mại hoặc NDA không tự tạo cơ sở/điều kiện xử lý?
7. Người học cung cấp email để đăng ký. Tổ chức có thể tự động đưa email cho mạng quảng cáo chỉ vì đã được cung cấp không?
8. Một event **CourseCompleted** cần những trường nào để cấp chứng nhận và những trường nào có thể loại bỏ?
9. Vì sao cần kiểm tra quyền object/tenant tại backend dù hệ thống chỉ dùng API nội bộ?
10. SDK tự gửi IP/device ID từ khi trang mở. Tại sao chỉ đọc hợp đồng với vendor có thể chưa đủ?
11. Vì sao quyền export cần phân biệt quyền xem?
12. Một webhook gửi theo thời gian thực khác một lần export CSV ở những rủi ro nào?
13. Khi một người rút lại lựa chọn liên quan, vì sao cần kiểm tra batch, queue và vendor?
14. Đóng tài khoản có tự khiến mọi bên nhận phải xóa mọi loại dữ liệu không?
15. Khi vendor thêm subprocessor ở vùng mới, những câu hỏi pháp lý và kỹ thuật nào phải xem?
16. Tại sao một báo cáo tổng hợp theo phòng ban nhỏ vẫn có thể làm lộ dữ liệu riêng tư?
17. Đối với một email gửi sai người nhận, những dữ kiện nào phải xác minh trước khi kết luận phạm vi ảnh hưởng?
18. RACI giúp gì và không thể thay thế vai trò pháp lý/controller-processor ở điểm nào?
19. Tại sao cập nhật privacy notice không tự làm hệ thống chia sẻ mới phù hợp?
20. Hãy nêu ba trường hợp có thể **không chia sẻ dữ liệu cá nhân** mà vẫn hoàn thành mục tiêu nghiệp vụ.

### 32.2. Bài tập A — Thiết kế quyền dữ liệu nội bộ

**Bối cảnh giả định:** Nền tảng học tập có các nhóm Support, Billing, Marketing, Product Analytics và Learning Operations. Hiện mọi nhân viên đều có quyền xem bảng user đầy đủ gồm email, số điện thoại, ngày sinh, lịch sử học, hóa đơn và nội dung ticket.

**Yêu cầu:**

1. Tạo ma trận **nhóm – mục đích – trường cần thiết – quyền xem/sửa/xuất**.
2. Chọn trường hoặc hoạt động không nên mở toàn tổ chức.
3. Đề xuất báo cáo tổng hợp hoặc dữ liệu được giảm định danh cho analytics.
4. Thiết kế quyền tenant/object và thời hạn cấp.
5. Xây bộ test hai người dùng khác tenant và một nhân viên ngoài nhiệm vụ.
6. Nêu cách giám sát truy cập bất thường mà không lưu toàn bộ payload vào audit.
7. Đề xuất quy trình thu hồi quyền khi nhân viên đổi nhóm hoặc nghỉ việc.

**Tiêu chí đạt:** Không dựa duy nhất vào tên nhóm; phân biệt nhu cầu thật, giới hạn trường, bản ghi và quyền kỹ thuật.

### 32.3. Bài tập B — Chia sẻ cho đối tác cấp chứng nhận

**Bối cảnh giả định:** Đối tác yêu cầu danh sách học viên hoàn thành khóa gồm tên thật, địa chỉ, điện thoại, điểm, thời gian từng bài và nội dung hỗ trợ. Họ đề nghị lưu dữ liệu không thời hạn để “hỗ trợ về sau”.

**Yêu cầu:**

1. Viết một câu mô tả mục đích rõ.
2. Phân tích từng trường: cần, có thể thay thế, không cần theo mục đích đã nêu.
3. Đề xuất mô hình chỉ chia sẻ trạng thái chứng nhận.
4. Xác định vai trò, hợp đồng và điều kiện xử lý cần đánh giá.
5. Thiết kế data contract và giới hạn số bản ghi.
6. Đề xuất retention, quyền sửa/xóa và quy trình phản hồi khi có tranh chấp.
7. Viết ba testcase chứng minh không gửi dữ liệu ngoài allowlist.

**Tiêu chí đạt:** Chỉ xuất dữ liệu cần thiết theo mục đích, không lấy yêu cầu tối đa của đối tác làm căn cứ mặc định.

### 32.4. Bài tập C — SDK gửi dữ liệu ngoài phạm vi

**Bối cảnh giả định:** Sau cập nhật SDK, request từ ứng dụng bắt đầu có thêm email đã băm và ID thiết bị, gửi sang hai endpoint mới. Người dùng từng từ chối mục đích cá nhân hóa. Data catalog chưa ghi nhận hai endpoint.

**Yêu cầu:**

1. Vẽ đường đi từ app/tag manager tới vendor và subprocessor khả dĩ.
2. Xác định vì sao hash email có thể còn khả năng liên kết cá nhân.
3. Kiểm tra trạng thái điều kiện xử lý và mục đích, không tự suy tất cả SDK cần cùng một consent.
4. Nêu những phép kiểm network trước/sau từ chối và sau rút lại.
5. Đề xuất cách ngăn request và kiểm soát remote config.
6. Xem nghĩa vụ liên quan dữ liệu đã gửi và cập nhật thông tin cho người dùng nếu cần.
7. Xây change gate để schema/vendor mới không tự mở luồng lần sau.

**Tiêu chí đạt:** Không chỉ cập nhật chính sách hoặc tắt nút ở UI; chứng minh luồng thực tế đã được kiểm soát.

### 32.5. Bài tập D — Chuyển dữ liệu qua các quốc gia

**Bối cảnh giả định:** Một tổ chức tại Việt Nam dùng CRM cloud. Dữ liệu lưu ở vùng A, nhưng nhóm hỗ trợ của nhà cung cấp ở vùng B được cấp remote access. Nhà cung cấp đề nghị thêm dịch vụ AI ở vùng C.

**Yêu cầu:**

1. Lập bản đồ tất cả bên nhận, nơi lưu và nơi truy cập.
2. Phân loại mục đích xử lý của CRM, hỗ trợ từ xa và AI.
3. Xác định những câu hỏi luật áp dụng và điều kiện chuyển cần kiểm tra, **không tự áp một thủ tục chung**.
4. Đánh giá vai trò của CRM vendor và nhà xử lý phụ theo hoạt động.
5. Nêu các field ticket có thể cần loại trước khi chuyển tới AI.
6. Đặt điều kiện chấp thuận hoặc tạm hoãn tích hợp.
7. Thiết kế cơ chế đổi vùng/nhà xử lý phụ mà không mất khả năng kiểm soát.

**Tiêu chí đạt:** Nhận diện truy cập từ xa cũng có thể cần xem xét; kết luận theo luật thực tế và bằng chứng, không suy từ tên cloud region.

### 32.6. Bài tập E — Gửi nhầm CSV có dữ liệu cá nhân

**Bối cảnh giả định:** Một nhân viên gửi CSV chứa tên, email, số điện thoại và dữ liệu học tập của nhiều học viên cho người ngoài được chọn nhầm bằng autocomplete.

**Yêu cầu:**

1. Viết bản ghi sự cố nội bộ chỉ với thông tin cần thiết.
2. Nêu các bước khoanh vùng, bảo vệ bằng chứng và đường leo thang.
3. Phân biệt dữ liệu đã gửi, đã mở và đã tải khi bằng chứng chưa đủ.
4. Xác định ai đánh giá nghĩa vụ thông báo và với ai.
5. Đề xuất cách giảm khối lượng và thay file bằng portal/API hạn quyền.
6. Nêu vì sao thu hồi link hoặc lời hứa xóa của người nhận có giới hạn.
7. Thiết kế kiểm tra ngăn lỗi tương tự nhưng không tạo thêm kho PII trong audit.

**Tiêu chí đạt:** Không kết luận vội, không phát tán thêm, có phối hợp kỹ thuật/pháp lý và sửa nguyên nhân.

### 32.7. Bài tập F — Quyền dữ liệu qua nhiều bên nhận

**Bối cảnh giả định:** Người dùng đề nghị ngừng một mục đích tiếp thị và xóa dữ liệu trong phạm vi được phép. Dữ liệu đang có ở account service, CRM, provider email, queue, analytics, vendor hỗ trợ và backup.

**Yêu cầu:**

1. Phân loại mục đích xử lý và loại dữ liệu ở từng nơi.
2. Xác định quyền và ngoại lệ phải đánh giá theo luật.
3. Thiết kế quy trình nhận–xác minh–thẩm định–thực thi–kiểm chứng–phản hồi.
4. Nêu cách stop/suppress job ở queue và xử lý vendor.
5. Liệt kê bằng chứng xác nhận từng nơi đã làm hoặc chưa làm.
6. Đặt trigger khi backup restore hoặc event replay làm dữ liệu xuất hiện lại.
7. Soạn phản hồi không hứa đã xóa mọi bản sao khi chưa kiểm chứng.

**Tiêu chí đạt:** Phản hồi đúng phạm vi và sự thật, phân biệt dừng luồng tương lai với xử lý dữ liệu đã đến bên nhận.

### 32.8. Bài tập nhóm — Tranh luận trước khi phát hành

Chia nhóm:

- **Product:** Muốn dùng dữ liệu để cải thiện chứng nhận và tiếp thị.
- **Engineering/Data:** Mô tả payload, quyền API, SDK và bản sao.
- **Security/Ops:** Kiểm soát quyền, egress, credential, incident và retention.
- **Privacy/Legal:** Xem mục đích, vai trò, điều kiện xử lý, thông báo và chuyển dữ liệu.
- **Vendor owner:** Xác nhận hợp đồng, subprocessor, khả năng xóa và kênh hỗ trợ.
- **Support:** Đưa ra câu hỏi người dùng có thể hỏi và quy trình xử lý quyền.

Hãy cùng lập:

1. Một **data sharing register** có nguồn, bên nhận và mục đích.
2. Ma trận field cần/không cần cho từng bên.
3. Sơ đồ kỹ thuật và điều kiện ngừng chia sẻ.
4. Danh sách điều chưa biết và cách kiểm chứng.
5. Điều kiện bắt buộc trước khi bật luồng.
6. Quy trình xử lý khi có yêu cầu quyền hoặc sự cố.
7. Quyết định: phát hành, giảm phạm vi hoặc tạm hoãn, có người chịu trách nhiệm.

### 32.9. Đáp án định hướng

Không có một hợp đồng, checklist hay sơ đồ tổ chức duy nhất phù hợp mọi trường hợp. Một bài làm đạt yêu cầu khi:

- **Đúng bản chất:** Phân biệt truy cập nội bộ, bên ngoài, công khai và vai trò thực tế của từng bên.
- **Đúng mục đích:** Mỗi luồng có nhu cầu được chứng minh, không dùng quyền kỹ thuật làm căn cứ xử lý.
- **Đúng dữ liệu:** Giảm trường, độ chi tiết, bản ghi, thời hạn, người nhận và khả năng dùng tiếp.
- **Đúng điều kiện:** Xác định pháp luật, thông báo, lựa chọn và hợp đồng/cơ chế liên quan.
- **Đúng thiết kế:** Server kiểm tra quyền, data contract allowlist, SDK/queue/vendor áp dụng điều kiện tương ứng.
- **Đúng vòng đời:** Có retention, đính chính/xóa, dừng chia sẻ, thu hồi quyền và quản lý bản sao.
- **Đúng bằng chứng:** Test, audit, hợp đồng, owner và trạng thái kiểm chứng; không tạo thêm kho dữ liệu cá nhân trong hồ sơ quản trị.
- **Đúng phản ứng:** Có kênh nhận phản ánh, xử lý chia sẻ sai, đánh giá nghĩa vụ và sửa nguyên nhân.
- **Đúng Privacy by Design:** Ưu tiên không chia sẻ hoặc chia sẻ ít dữ liệu cá nhân hơn khi vẫn đạt mục tiêu.

## Kết luận

**Chia sẻ nội bộ và chia sẻ bên ngoài** đều có thể làm dữ liệu cá nhân được tiếp cận, sao chép, kết hợp hoặc sử dụng cho mục đích mới. Điểm khác nằm ở **ai nhận, vai trò, thẩm quyền và cơ chế quản trị**, không phải ở việc một bên “ở trong công ty” thì tự an toàn hay một bên “đã ký hợp đồng” thì tự được phép. Ngay cả một quyền xem dashboard, một event nội bộ hoặc một SDK tự chạy cũng phải được đánh giá theo mục đích, dữ liệu, bên nhận và hậu quả đối với cá nhân.

Quy trình tốt bắt đầu bằng câu hỏi **“Có cần chia sẻ dữ liệu cá nhân không, và tối thiểu phải chia sẻ gì?”**. Sau đó tổ chức phải xác định cơ sở/điều kiện xử lý theo luật, thông báo minh bạch và lựa chọn khi áp dụng, vai trò và trách nhiệm của từng bên, hợp đồng hoặc cơ chế phù hợp, phân quyền thật ở server, kiểm soát API/SDK/CSV/AI, quản lý chia sẻ tiếp và chuyển dữ liệu khi liên quan. Quan trọng không kém là **retention, quyền của chủ thể dữ liệu, khả năng ngừng chia sẻ và kiểm chứng xóa hoặc xử lý bản sao**.

Khi được đưa vào bản đồ dữ liệu, data contract, cổng phát hành, IAM, vendor review, audit và quy trình ứng phó sự cố, **Privacy by Design** giúp tổ chức hợp tác hiệu quả mà vẫn giảm khả năng dữ liệu bị sử dụng ngoài mục đích, tiếp cận sai người hoặc tồn tại ngoài nhu cầu. Mục tiêu cuối cùng không phải chia sẻ càng nhiều càng tốt, mà là **chia sẻ đúng dữ liệu, đúng bên, đúng mục đích, đúng điều kiện và đúng vòng đời để bảo vệ quyền riêng tư của cá nhân**.
