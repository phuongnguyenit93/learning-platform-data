# Ngăn dùng dữ liệu cho mục đích cá nhân

> **Chương:** Sử dụng dữ liệu nội bộ  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.  
> **Trọng tâm:** Thiết kế quy tắc, quyền truy cập, quy trình và biện pháp kỹ thuật để **người có quyền truy cập dữ liệu trong tổ chức chỉ sử dụng dữ liệu cho nhiệm vụ, mục đích và phạm vi được phép**; ngăn tra cứu vì tò mò, lợi dụng vì lợi ích riêng, sử dụng cho dự án cá nhân hoặc chuyển dữ liệu sang tài khoản/dịch vụ không được duyệt.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mục đích xử lý đã được tổ chức xác định** với **động cơ cá nhân của người truy cập** và với những tính năng cá nhân hóa hợp lệ cho người dùng.
2. Giải thích vì sao **quyền truy cập kỹ thuật**, vai trò quản trị viên, khả năng xem dữ liệu trên dashboard hoặc việc đang là nhân viên **không tự tạo quyền sử dụng dữ liệu cho mục đích riêng**.
3. Nhận diện các hành vi lạm dụng: xem hồ sơ người quen, xuất danh sách cho kinh doanh cá nhân, đưa dữ liệu vào tài khoản AI cá nhân, sao chép sang thiết bị/tài khoản riêng hoặc dùng dữ liệu thật làm portfolio.
4. Thiết kế chính sách **purpose limitation**, **least privilege**, **need-to-know**, **separation of duties** và **just-in-time access** theo vai trò và công việc.
5. Xây dựng kiểm soát ở giao diện, API, warehouse, kênh export, môi trường phát triển, thiết bị, cloud, vendor và công cụ AI.
6. Dùng **RBAC/ABAC, policy enforcement point, case/ticket binding, masking, hạn chế export và DLP** phù hợp để ngăn hoặc giảm dữ liệu đi sai mục đích.
7. Thiết kế **audit trail và phát hiện bất thường** có khả năng điều tra nhưng vẫn bảo vệ quyền riêng tư của nhân viên và cá nhân có dữ liệu.
8. Xử lý đúng những tình huống đặc biệt: hỗ trợ khách hàng, kiểm thử sự cố, `break-glass`, nhà thầu, nhân viên đổi vai trò và yêu cầu của cơ quan có thẩm quyền.
9. Xây dựng quy trình sự cố, thông báo và khắc phục khi phát hiện sử dụng dữ liệu trái phép; liên hệ với retention, thực hiện quyền dữ liệu và PIA/DPIA khi cần.
10. Đánh giá một hệ thống học trực tuyến bằng tình huống, ma trận RACI, test cases và checklist triển khai.

## 1. Một nhân viên “xem được” chưa chắc “được phép xem”

Giả sử nền tảng học tập `LearningHub` có một trang quản trị hiển thị tiến độ, kết quả kiểm tra và email của học viên. Nhân viên hỗ trợ được cấp quyền xem trang này để xử lý các yêu cầu trợ giúp.

Một ngày, nhân viên thấy người quen đang dùng LearningHub. Không có ticket hỗ trợ và cũng không có nhiệm vụ liên quan, người này tra cứu hồ sơ, xem điểm và kể cho bạn bè rằng người quen đang học một khóa học nhất định.

Từ góc độ hệ thống:

- Nhân viên có tài khoản hợp lệ.
- Trang đã cho phép truy vấn.
- Không có mật khẩu bị đánh cắp.
- Không có lỗi tấn công từ Internet.
- API trả HTTP 200 và dữ liệu chính xác.

Nhưng từ góc độ privacy, **đây có thể là hành vi truy cập/sử dụng dữ liệu ngoài nhiệm vụ và mục đích được phép**. Nếu hệ thống chỉ kiểm tra “người này thuộc nhóm Support” mà không kiểm tra **vì sao và với trường hợp nào cần xem hồ sơ**, một lỗ hổng quản trị vẫn tồn tại dù hệ thống xác thực tốt.

> **Nguyên tắc:** Một tổ chức có thể được phép xử lý dữ liệu cho hoạt động hỗ trợ học viên. Điều đó **không có nghĩa mọi nhân viên có quyền kỹ thuật đều được tự ý tra cứu, sử dụng hoặc tiết lộ dữ liệu cho việc riêng**.

Chủ đề này không chỉ là chống đánh cắp dữ liệu có chủ đích. Nó còn bao gồm những việc tưởng như vô hại: xem vì tò mò, tự tải về để “nghiên cứu”, hỏi tài khoản AI cá nhân phân tích tệp thật, hay nhắn dữ liệu học viên qua nhóm chat không được duyệt để nhờ hỗ trợ.

## 2. “Mục đích cá nhân” trong bài này có nghĩa gì?

**Mục đích cá nhân của người nội bộ** là việc dùng quyền hoặc dữ liệu có được nhờ vị trí công việc để phục vụ nhu cầu riêng của người đó, **không nằm trong nhiệm vụ và mục đích xử lý được tổ chức cho phép**.

Ví dụ:

- Xem hồ sơ người thân, người nổi tiếng hoặc đồng nghiệp chỉ vì tò mò.
- Dùng danh sách email người học để quảng bá dịch vụ kinh doanh riêng.
- Xuất dữ liệu khách hàng làm bộ dữ liệu luyện tập, xây ứng dụng riêng hoặc viết portfolio.
- Sao chép tài liệu nội bộ có dữ liệu cá nhân vào cloud cá nhân để “làm việc cho tiện”.
- Dùng thông tin học tập, địa chỉ hoặc lịch sử truy cập để tìm, theo dõi hoặc liên hệ một người ngoài nhiệm vụ.
- Đưa nguyên hồ sơ người học vào chatbot hoặc công cụ AI bằng tài khoản cá nhân chưa được tổ chức đánh giá/cho phép.

### 2.1. Không nhầm với ba khái niệm khác

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| **Dùng dữ liệu cho mục đích cá nhân của nhân viên** | Dùng dữ liệu công việc phục vụ lợi ích riêng hoặc tò mò ngoài nhiệm vụ | Nhân viên xem hồ sơ bạn cũ không có ticket. |
| **Xử lý dữ liệu cá nhân (personal data processing)** | Các thao tác thu, xem, lưu, dùng, chia sẻ, xóa dữ liệu liên quan cá nhân | Service lưu tiến độ học để người học học tiếp. |
| **Cá nhân hóa dịch vụ (personalization)** | Dùng dữ liệu theo một mục đích thiết kế để điều chỉnh trải nghiệm người dùng | Gợi ý khóa học phù hợp theo lựa chọn/điều kiện xử lý đã đánh giá. |
| **Sử dụng dữ liệu nội bộ được phép** | Công việc được giao theo mục đích, vai trò và kiểm soát của tổ chức | Support tra cứu đúng tài khoản trong một yêu cầu hỗ trợ hợp lệ. |

Một hệ thống có thể dùng dữ liệu để **cá nhân hóa** khi hoạt động ấy được đánh giá và cho phép; điều đó không đồng nghĩa nhân viên được sử dụng dữ liệu để **làm việc riêng**.

### 2.2. “Tôi làm trong công ty” không phải căn cứ xử lý

Chức danh, hợp đồng lao động hay khả năng query database là căn cứ để tổ chức **cấp quyền làm việc có kiểm soát**, không phải giấy phép để một cá nhân tự đặt mục đích mới cho dữ liệu. Mọi sử dụng phải nằm trong nhiệm vụ, căn cứ/điều kiện xử lý, hướng dẫn và phân quyền áp dụng.

## 3. Vì sao đây là vấn đề privacy, không chỉ là security?

An ninh thông tin giúp chống truy cập không được ủy quyền, lộ dữ liệu và sửa đổi trái phép. Nhưng một nhân viên có quyền **hợp lệ về mặt kỹ thuật** vẫn có thể dùng dữ liệu sai mục đích.

| Tình huống | Hệ thống có bị tấn công? | Rủi ro privacy |
| --- | --- | --- |
| Support mở hồ sơ để sửa lỗi đăng nhập có ticket | Không | Có thể phù hợp nếu đúng phạm vi, truy cập cần thiết và có kiểm soát. |
| Support dùng cùng quyền để xem điểm người quen | Không | Truy cập vì tò mò, ngoài nhiệm vụ. |
| Data Analyst xuất toàn bộ lịch sử học để báo cáo tổng hợp | Không nhất thiết | Có thể thu/xử lý quá mức nếu báo cáo không cần dữ liệu cá nhân chi tiết. |
| Engineer sao chép production DB vào laptop cá nhân để debug | Không nhất thiết | Tạo bản sao ngoài kiểm soát, nguy cơ lộ, sai mục đích và retention. |
| Nhân viên tự dùng danh sách khách hàng cho kinh doanh riêng | Không cần tấn công hệ thống | Sử dụng và chia sẻ vì lợi ích cá nhân ngoài mục đích. |
| Quản trị viên mở log truy cập của đồng nghiệp không có nhu cầu | Không | Có thể là giám sát không phù hợp và xâm phạm quyền riêng tư nhân viên. |

Như vậy, một bộ kiểm soát tốt phải xem cả **ai được làm**, **đang làm việc gì**, **dữ liệu nào cần**, **mục đích nào được phê duyệt**, **giới hạn lưu/chia sẻ** và **khả năng chứng minh kết quả**.

### 3.1. Không quy mọi sự cố về động cơ xấu

Nhân viên có thể làm sai vì thiếu hướng dẫn, quyền quá rộng, công cụ khó sử dụng hoặc cần giải quyết tình huống khẩn. Chính sách nên rõ và có đường hỗ trợ chính thức, thay vì chỉ đe dọa kỷ luật. Sự cố cần được đánh giá theo **hành vi, dữ liệu, phạm vi, ý định khi có bằng chứng, tác động và biện pháp khắc phục**, không đoán động cơ từ một truy vấn đơn lẻ.

## 4. Nguyên tắc nền tảng: mục đích, nhiệm vụ và mức dữ liệu cần thiết

Để phân biệt một lần truy cập hợp lệ với lạm dụng, cần xác định ít nhất ba lớp:

1. **Mục đích xử lý của tổ chức:** ví dụ hỗ trợ người học giải quyết lỗi đồng bộ tiến độ.
2. **Nhiệm vụ cụ thể của người thực hiện:** ticket hoặc sự kiện vận hành nào đòi truy cập?
3. **Dữ liệu tối thiểu cho nhiệm vụ:** cần trạng thái đồng bộ, hay thật sự cần xem mọi khóa học, email và điểm số?

### 4.1. Ví dụ cùng một người, hai lần truy cập

**Lần A:** Support mở `CASE-241` với yêu cầu “Tiến độ bài 3 không được lưu”. Công cụ cho xem trạng thái sync và timestamp của khóa học liên quan. Nhân viên sửa lỗi và lưu bằng chứng vào ticket.

**Lần B:** Cùng nhân viên mở hồ sơ người quen trong giờ nghỉ, không có case, xuất lịch sử học về máy.

Dù cùng tài khoản, quyền và công cụ, **mục đích và phạm vi khác hẳn**. Cơ chế chỉ kiểm tra RBAC sẽ dễ bỏ sót lần B.

### 4.2. Tiêu chí quyết định truy cập

Một truy cập nên có thể trả lời:

- **Ai?** Vai trò, người thực hiện, tổ chức/bộ phận, quyền hiện tại.
- **Vì sao?** Mục đích được duyệt, ticket/case/incident hoặc công việc hợp lệ.
- **Với ai?** Chủ thể dữ liệu và quan hệ với nhiệm vụ.
- **Dữ liệu nào?** Những trường, khoảng thời gian và nguồn thực sự cần.
- **Hành động gì?** Xem, sửa, export, xóa, chia sẻ hay phân tích.
- **Trong bao lâu?** Cửa sổ cần quyền và thời hạn lưu kết quả.
- **Chuyển đi đâu?** Hệ thống/bên nhận được duyệt.
- **Kiểm chứng thế nào?** Audit metadata, review và kết quả nghiệp vụ.

Không phải mọi thao tác đều cần người nhập lý do thủ công, vì điều đó có thể tạo “lý do giả”. **Liên kết công việc và kiểm soát hệ thống** đáng tin hơn là một ô nhập `reason="for_work"` không được xác thực.

## 5. Những nhóm dữ liệu dễ bị dùng sai mục đích

| Nhóm | Ví dụ ở nền tảng học | Rủi ro khi bị dùng riêng |
| --- | --- | --- |
| **Định danh/liên hệ** | Họ tên, email, số điện thoại, địa chỉ | Quấy rối, tiếp thị cá nhân, giả mạo, lừa đảo. |
| **Học tập/đánh giá** | Điểm, chứng chỉ, lịch sử hoàn thành, bài nộp | Tiết lộ năng lực, kỳ thị, mất cơ hội, xâm phạm đời tư. |
| **Hành vi/telemetry** | Thời điểm đăng nhập, màn hình xem, thiết bị, IP | Theo dõi sinh hoạt hoặc suy luận sở thích. |
| **Hồ sơ suy luận** | Nhóm “nguy cơ bỏ học”, gợi ý cá nhân hóa | Nhãn sai, đánh giá cá nhân ngoài mục đích. |
| **Thanh toán/giao dịch** | Hóa đơn, mã giao dịch, tình trạng mua | Gian lận, tiết lộ thông tin tài chính. |
| **Dữ liệu trẻ em/nhóm nhạy cảm** | Tiến độ học, người giám hộ, thông tin liên hệ | Tác động cao hơn khi lộ hoặc bị lợi dụng. |
| **Dữ liệu hỗ trợ/khiếu nại** | Email yêu cầu, tài liệu xác minh, ghi chú cá nhân | Tiết lộ tranh chấp, danh tính và hoàn cảnh riêng. |
| **Dữ liệu nhân sự** | Hiệu suất, chấm công, địa chỉ, thông tin lương | Giám sát sai mục đích hoặc phân biệt đối xử. |

**Mức nhạy cảm không chỉ do tên trường.** Một danh sách học viên của khóa học có chủ đề đặc biệt hoặc một chuỗi login events có thể tiết lộ thông tin nhạy cảm khi kết hợp. Thậm chí báo cáo đã tổng hợp vẫn cần xét nhóm quá nhỏ và khả năng nhận diện lại.

## 6. Các kịch bản sử dụng cho mục đích riêng

### 6.1. Tra cứu vì tò mò

Một nhân viên muốn biết người quen đang học gì, điểm bao nhiêu hoặc gần đây đăng nhập lúc nào. Không có nhiệm vụ hợp lệ. Đây là hành vi truy cập cần bị ngăn và phát hiện trong phạm vi phù hợp, kể cả khi không export dữ liệu.

### 6.2. Tiếp thị hoặc kinh doanh cá nhân

Nhân viên dùng danh sách email học viên để giới thiệu lớp học riêng, sản phẩm phụ hoặc chương trình tuyển dụng không được phê duyệt. Đổi cách gửi từ email công ty sang tài khoản cá nhân không làm mục đích xử lý trở nên hợp lệ.

### 6.3. Dự án nghiên cứu, bài tập, portfolio cá nhân

Một kỹ sư sao chép dữ liệu production để học machine learning hoặc đăng ảnh màn hình dashboard lên portfolio. Nếu chưa có phê duyệt và biện pháp thích hợp, dữ liệu thật bị sử dụng ngoài phạm vi và có thể bị tiết lộ.

### 6.4. Công cụ AI hoặc cloud cá nhân

Nhân viên dán hồ sơ hỗ trợ vào chatbot bằng tài khoản cá nhân để nhờ tóm tắt, hoặc tải dữ liệu lên drive cá nhân để làm việc ở nhà. Dù mục đích “hoàn thành công việc”, **bên nhận và phương tiện mới** có thể chưa được tổ chức đánh giá, thiếu hợp đồng/quản trị, retention hoặc quyền kiểm soát.

### 6.5. Liên hệ ngoài nhiệm vụ

Một giảng viên, coach hoặc nhân viên hỗ trợ dùng số điện thoại, địa chỉ, lịch học của người học để liên hệ riêng, nhờ vả hoặc theo dõi. Quyền được liên hệ học viên trong một chương trình không cho phép mọi hình thức liên hệ khác.

### 6.6. Sử dụng tài khoản quản trị vượt phạm vi

Admin có quyền truy cập hệ thống để xử lý sự cố, nhưng dùng quyền đó để xem dữ liệu cá nhân không phục vụ nhiệm vụ. **Privilege cao** làm tăng tác động khi lạm dụng; không được suy nó đồng nghĩa có mục đích hợp lệ.

## 7. Policy cần nói gì để người nội bộ hiểu và thực hiện?

Một chính sách hữu ích không nên chỉ ghi “Không dùng dữ liệu trái phép” mà phải mô tả quy tắc thực tế.

### 7.1. Những thành phần tối thiểu

| Thành phần | Câu hỏi chính sách phải trả lời |
| --- | --- |
| **Phạm vi người áp dụng** | Nhân viên, nhà thầu, cộng tác viên, intern, admin, vendor support nào? |
| **Dữ liệu thuộc phạm vi** | Dữ liệu học viên, khách hàng, nhân sự, logs, bản sao, export, dữ liệu dẫn xuất nào? |
| **Mục đích công việc** | Hoạt động nào được tổ chức cho phép và ai phê duyệt? |
| **Truy cập cần biết** | Khi nào được xem, sửa, export hoặc phân tích? |
| **Mục đích bị cấm** | Tò mò, kinh doanh riêng, tiếp thị riêng, theo dõi, chia sẻ với người quen, portfolio từ dữ liệu thật. |
| **Công cụ/bên nhận** | Có được dùng AI, cloud, máy cá nhân, email ngoài hoặc vendor nào? |
| **Ngoại lệ chính đáng** | Support khẩn, incident, pháp lý và cách phê duyệt/truy vết. |
| **Báo cáo sai phạm** | Kênh nào giúp xin hỗ trợ/báo nhầm mà không đợi sự cố nghiêm trọng? |
| **Giám sát và quyền nhân viên** | Tổ chức kiểm tra truy cập thế nào, mục đích và giới hạn giám sát ra sao? |
| **Thời hạn và đào tạo** | Chính sách, attestation, thay đổi quyền, review và xử lý vi phạm theo quy định. |

### 7.2. Quy tắc dạng ngắn

> “Chỉ truy cập và sử dụng dữ liệu cá nhân khi cần cho nhiệm vụ được giao và mục đích xử lý được phê duyệt; dùng mức dữ liệu tối thiểu, trong công cụ được tổ chức cho phép. Không tra cứu vì tò mò, không dùng dữ liệu cho lợi ích cá nhân, không sao chép hoặc chuyển dữ liệu sang tài khoản/dịch vụ riêng. Khi chưa rõ quyền hoặc nhu cầu chia sẻ, hãy dừng và hỏi người chịu trách nhiệm.”

Đây là **ví dụ chính sách**, không thay văn bản pháp lý hoặc quy định lao động thực tế. Cần có hướng dẫn theo vai trò và hình thức triển khai tương ứng.

### 7.3. Không biến chính sách thành “cấm mọi thao tác tiện lợi”

Nếu công cụ chính thức quá khó và nhân viên không có môi trường debug an toàn, họ dễ tìm đường vòng. Policy cần đi cùng **công cụ được duyệt, môi trường test bằng dữ liệu giả, kênh AI doanh nghiệp được quản trị (nếu có), quy trình export và khả năng hỗ trợ nhanh**.

## 8. RACI và ranh giới quyền quyết định

Một kịch bản misuse có thể liên quan Product, Data, Security, Privacy, Legal, HR và các service owner. Cần phân chia trách nhiệm rõ theo **đầu ra**.

| Đầu ra | A gợi ý | R gợi ý | C/I |
| --- | --- | --- | --- |
| Danh mục hoạt động/mục đích xử lý | Processing Owner | Product + Privacy | Legal, Data Owner |
| Thiết kế phân quyền dữ liệu theo nhiệm vụ | Data/System Owner | Engineering + IAM | Privacy, Security |
| Policy và đào tạo sử dụng nội bộ | Privacy/Compliance Owner | Privacy + HR | Legal, Security |
| Kiểm soát export, copy, chia sẻ | Data Platform Owner | Engineering + Security | Privacy, Operations |
| Quy trình cấp quyền tạm và break-glass | IAM/Security Owner | IAM + Service Operations | Privacy, Incident Owner |
| Phát hiện hành vi bất thường | Security Monitoring Owner | Security Operations | Privacy, HR/Legal khi cần |
| Điều tra nghi ngờ sử dụng sai mục đích | Incident Owner có thẩm quyền | Security + Privacy | Legal/HR theo quy định |
| Xử lý tác động đối với chủ thể dữ liệu | Processing Owner | Privacy + Service Owners | Legal, Security |
| Chấm dứt quyền khi chuyển việc/nghỉ | IAM/People Operations Owner | HR + IAM | Team Manager, Security |
| Đánh giá lại chính sách và kiểm soát | Privacy Governance Owner | Privacy + Security + Data Owners | Legal, DPO khi có |

**RACI không tự chuyển nghĩa vụ pháp lý** của tổ chức sang người có chữ A. Nếu có DPO theo mô hình/quy định áp dụng, cần bảo vệ vai trò tư vấn/giám sát và tránh xung đột lợi ích trong quyết định xử lý.

## 9. Least privilege và need-to-know: không cấp một quyền “xem tất cả”

**Least privilege** là cấp quyền tối thiểu để hoàn thành nhiệm vụ. **Need-to-know** là giới hạn dữ liệu người đó thật sự cần biết cho công việc cụ thể. Hai nguyên tắc bổ trợ nhau.

### 9.1. So sánh ba mô hình quyền

| Mô hình | Cách vận hành | Hạn chế |
| --- | --- | --- |
| **Quyền rộng theo nhóm** | Tất cả Support xem mọi hồ sơ | Dễ tra cứu vì tò mò, bề mặt rủi ro lớn |
| **RBAC theo vai trò cụ thể** | Support xem nhóm trường hạn chế, Finance xem phần giao dịch cần thiết | Chưa tự biết một hồ sơ có liên quan ticket không |
| **ABAC/contextual access** | Kiểm tra vai trò + nhiệm vụ + quan hệ với đối tượng + phạm vi dữ liệu + thời gian | Cần policy, nguồn bối cảnh và audit được quản trị đúng |

Chọn thiết kế tương xứng với hệ thống. Không phải mọi ứng dụng cần engine ABAC phức tạp; nhưng **“Support có thể SELECT tất cả học viên”** thường là mô hình khó kiểm soát mục đích cá nhân.

### 9.2. Giảm trường hiển thị

Với case đồng bộ bài học, nhân viên có thể chỉ cần:

- Mã case và học viên được xác minh.
- Mã khóa học/bài học trong yêu cầu.
- Trạng thái đồng bộ, thời gian lỗi và mã lỗi.
- Hành động khắc phục được phép.

Không nhất thiết cần xem số điện thoại, toàn bộ chứng chỉ, lịch sử thanh toán hoặc khóa học khác. **Field-level masking** và màn hình theo nhiệm vụ giúp giảm khả năng lạm dụng lẫn việc xem nhầm.

### 9.3. Quyền cấp theo thời gian

Quyền phân tích dữ liệu mức cá nhân có thể được cấp **tạm thời theo case**, tự hết hạn, cần phê duyệt khi tăng phạm vi hoặc xuất dữ liệu, và được thu hồi khi nhiệm vụ hoàn tất.

## 10. Mô hình kiến trúc: kiểm soát tại điểm truy cập

~~~mermaid
flowchart LR
    EMP["Nhân viên / Nhà thầu"] --> SSO["SSO + MFA"]
    SSO --> APP["Công cụ nghiệp vụ"]
    APP --> PEP["Policy Enforcement Point"]
    PEP --> PDP["Policy Decision Point"]
    PDP --> IAM["Vai trò + quyền + trạng thái nhân sự"]
    PDP --> CASE["Case / Task Registry"]
    PDP --> PURPOSE["Purpose / Data Policy"]
    PDP --> DATA["Data classification / Scope"]
    PEP -->|"ALLOW giới hạn"| DB[("Approved Data View")]
    PEP -->|"DENY / MASK"| ERR["Giới hạn dữ liệu / Hướng dẫn xin quyền"]
    PEP --> AUD[("Privacy-aware Audit Trail")]
    DB --> EXP["Controlled Export / Sharing Gate"]
    EXP --> AUD
    AUD --> MON["Review / Anomaly Detection"]
    MON --> IR["Incident & Remediation"]
~~~

Sơ đồ nhấn mạnh **điểm thực thi** phải nằm ở service/warehouse/export, không chỉ nút UI. Người sử dụng có thể gọi API trực tiếp; quyền và phạm vi cần được kiểm tra ở backend.

### 10.1. Các đầu vào cho quyết định

- **Subject:** nhân viên, vai trò, tình trạng tài khoản và nhóm có trách nhiệm.
- **Resource:** học viên/tài khoản/dataset/trường dữ liệu.
- **Action:** view, update, export, download, share, delete.
- **Purpose:** nhiệm vụ và mục đích được phép, có tham chiếu cụ thể.
- **Context:** case status, liên kết case–tài khoản, thời gian quyền, điều kiện rủi ro.
- **Policy:** điều kiện, phạm vi dữ liệu và ngoại lệ được duyệt.

Không lấy **lý do do client tự nhập** làm bằng chứng duy nhất cho hành vi hợp lệ.

## 11. Policy-as-code cho truy cập theo nhiệm vụ

Ví dụ minh họa một policy sử dụng dữ liệu cho Support:

~~~yaml
policy_id: support_case_data_access
version: "1.0"
processing_activity_id: learner_support
allowed_purpose: resolve_verified_support_case

subject_requirements:
  active_workforce_identity: true
  role:
    - support_agent
    - support_supervisor
  training_current: true

context_requirements:
  case_id: required
  case_status:
    - open
    - in_progress
  staff_assigned_to_case: true
  target_account_matches_case: true

allowed_actions:
  - view_support_summary
  - view_sync_diagnostics

allowed_fields:
  - learner_reference
  - relevant_course_reference
  - sync_status
  - error_code
  - updated_at

denied_by_default:
  - export_full_profile
  - access_unrelated_course_history
  - view_payment_details
  - copy_to_personal_storage

exceptions:
  break_glass: separate_approved_workflow

audit:
  include:
    - staff_role_reference
    - case_id
    - action
    - resource_reference
    - decision
    - policy_version
    - server_timestamp
  exclude:
    - full_profile_payload
    - raw_credentials

retention:
  audit_policy_ref: APPROVED_RETENTION_REQUIRED
~~~

**Đây là mẫu chính sách học tập**, không phải cấu hình production. Cần mapping vào hệ thống IAM và điều kiện pháp lý có thật. Tên `training_current` không thay quyền và mục đích; việc hoàn thành khóa học bảo mật không đồng nghĩa có quyền xem mọi hồ sơ.

### 11.1. Mã giả kiểm soát API

~~~text
function viewLearnerSupportData(auth, caseId, learnerId):
    employee = verifyWorkforceIdentity(auth)
    case = loadAuthorizedCase(caseId)

    decision = purposeAccessPolicy.evaluate(
        subject = employee,
        action = VIEW_SUPPORT_SUMMARY,
        resource = learnerId,
        context = {
            case_id: caseId,
            case_status: case.status,
            assigned_staff: case.assignedStaff,
            target_learner: case.learnerId
        }
    )

    recordMinimalAudit(decision, employee.roleRef, caseId, learnerId)

    if decision is DENY:
        return FORBIDDEN

    return projectOnlyApprovedFields(
        loadRelevantDiagnostics(case, learnerId),
        decision.fieldAllowlist
    )
~~~

Ở đây hệ thống **không tin** client gửi `case_id` mà không đối chiếu assignment và target learner tại server. Cũng không trả full record rồi mới ẩn bằng CSS.

### 11.2. Quan hệ giữa RACI và ABAC

RACI định nghĩa **ai chịu trách nhiệm thiết kế và duyệt policy**. ABAC/RBAC thực thi **ai được thực hiện hành động nào trong ngữ cảnh nào**. Cả hai cần có, nhưng không thay thế nhau.

## 12. Ngăn tra cứu vì tò mò bằng thiết kế công cụ nội bộ

Nếu admin tool có thanh tìm kiếm toàn bộ email, nhân viên dễ tra cứu người quen ngoài case. Một số biện pháp có thể giảm nguy cơ:

1. Hiển thị hồ sơ qua **case/task đã xác minh**, không mặc định tìm kiếm mọi người.
2. Dùng định danh tham chiếu từ ticket thay vì gõ tùy ý email của cá nhân.
3. Giới hạn trường ở bảng kết quả; chi tiết nhạy cảm cần quyền/tác vụ cao hơn.
4. Có luồng **request additional access** khi nhu cầu thực sự vượt phạm vi.
5. Phân biệt **xem**, **export**, **chia sẻ** và **sửa** bằng permission khác.
6. Thêm thời hạn cho quyền điều tra và tự thu hồi khi case đóng.
7. Ghi audit metadata theo mục đích, có kiểm soát truy cập.
8. Kiểm tra định kỳ truy cập không gắn case hoặc vượt phạm vi.
9. Có cơ chế bảo vệ thông tin khi hỗ trợ người nổi tiếng, đồng nghiệp, trẻ em hoặc nhóm đặc thù.
10. Giải thích rõ tới nhân viên những hành vi bị cấm và đường xử lý chính đáng.

### 12.1. Không áp dụng cản trở vô lý

Một nhân viên trực khẩn có thể cần tra cứu nhanh lỗi dịch vụ diện rộng, chưa có ticket riêng cho từng học viên. Chính sách nên định nghĩa **task vận hành có phạm vi**, cách cấp quyền tạm và kiểm tra sau; không nên buộc nhân viên giả tạo case để đáp ứng giao diện.

### 12.2. Chú ý chức năng tìm kiếm và preview

Ngay cả khi không cho mở hồ sơ, trang search có thể lộ **tên, email, điểm hoặc trạng thái tài khoản** trong danh sách và autocomplete. Quyền cần được kiểm tra cả **result list, count, preview, detail API và export**, không chỉ trang chi tiết.

## 13. Just-in-time access và quyền truy cập đặc biệt

**Just-in-time (JIT) access** giới hạn quyền theo thời gian/ngữ cảnh, chỉ cấp khi có nhu cầu đã được kiểm tra.

### 13.1. Luồng minh họa

~~~mermaid
sequenceDiagram
    participant EMP as Nhân viên
    participant REQ as Access Request
    participant OWN as Data / Service Owner
    participant IAM as IAM / Policy Service
    participant APP as Internal App
    participant AUD as Audit Reviewer
    EMP->>REQ: Xin quyền cho case và dữ liệu cụ thể
    REQ->>OWN: Kiểm tra nhiệm vụ, mục đích, phạm vi
    OWN-->>REQ: Approve / Deny có giới hạn
    REQ->>IAM: Cấp quyền thời hạn ngắn
    IAM-->>APP: Cập nhật authorization
    EMP->>APP: Thực hiện thao tác đã duyệt
    APP->>AUD: Audit action + case + policy metadata
    IAM->>IAM: Hết hạn / thu hồi quyền
    AUD->>AUD: Review bất thường và kết quả
~~~

Quy trình cần dễ dùng cho công việc thật. Một quyền JIT được duyệt ở mức quá rộng vẫn có thể tạo rủi ro; **phạm vi và mục đích** quan trọng không kém thời hạn.

### 13.2. Break-glass cho tình huống khẩn

`Break-glass` là cơ chế truy cập khẩn khi kiểm soát bình thường không đáp ứng một tình huống quan trọng. Ví dụ incident cần xác định tài khoản bị ảnh hưởng để chặn lộ dữ liệu đang xảy ra.

Cần:

- Xác định trường hợp hợp lệ và người được phép kích hoạt.
- Ghi lý do, phạm vi, thời điểm và danh tính công việc.
- Cấp quyền ngắn hạn, hạn dữ liệu/hành động tối đa có thể.
- Theo dõi và review độc lập sau sử dụng.
- Tự thu hồi quyền, đối soát các thao tác đã thực hiện.
- Xử lý trường hợp dùng khẩn để che một nhu cầu cá nhân.

**Không biến “khẩn cấp” thành lý do vạn năng** để nhân viên truy cập dữ liệu bất kỳ.

## 14. Export, copy và chia sẻ: nơi rủi ro dễ mở rộng

Xem dữ liệu trong công cụ có kiểm soát khác với **tải một bản copy** có thể tồn tại lâu ngoài hệ thống.

| Hành động | Rủi ro | Kiểm soát gợi ý |
| --- | --- | --- |
| Xem một hồ sơ liên quan case | Truy cập ngoài nhiệm vụ | Case binding, field masking, audit |
| Export vài bản ghi cần điều tra | Tạo bản sao chứa định danh | Approval theo phạm vi, file TTL, hạn người nhận |
| Export toàn bộ dữ liệu học viên | Lộ tập dữ liệu lớn, mục đích mới | Quyền riêng, phê duyệt có căn cứ, giới hạn fields/rows, review |
| Chia sẻ qua email công ty | Gửi nhầm/bên nhận không cần biết | DLP, recipient check, link hạn dùng, quyền mở file |
| Chia sẻ qua email/cloud cá nhân | Thoát khỏi quản trị của tổ chức | Policy chặn và kênh làm việc thay thế |
| Paste vào công cụ AI cá nhân | Bên nhận mới, retention và sử dụng dữ liệu không rõ | Approved AI workflow hoặc dữ liệu giả/tối thiểu |
| Chụp màn hình | Lộ bảng điều khiển chứa dữ liệu cá nhân | Masking, hướng dẫn chia sẻ an toàn, chính sách tương xứng |
| Lưu dữ liệu vào máy cá nhân | Dữ liệu tồn lâu, mất quyền kiểm soát/xóa | Thiết bị quản lý, môi trường truy cập phù hợp và chính sách |
| Đưa dữ liệu thật vào code repository | Lộ qua commit, bản sao và fork | Secret/PII scanning, synthetic fixtures, review |

### 14.1. Không chỉ dựa vào DLP

**Data Loss Prevention (DLP)** có thể hỗ trợ phát hiện hoặc chặn chuyển dữ liệu qua kênh đã kiểm soát. Nhưng DLP không tự chứng minh mục đích xử lý hợp pháp, không quan sát mọi thao tác và có thể sinh false positives/false negatives.

Các biện pháp khác quan trọng hơn ở nhiều trường hợp: **không hiển thị trường thừa, không cấp export mặc định, tạo báo cáo tổng hợp ở nguồn, hỗ trợ chia sẻ đúng kênh**, và phân quyền.

### 14.2. Không chặn bằng cách giữ mọi payload vĩnh viễn

Một hệ thống DLP ghi lại toàn bộ email/file nhân viên để giám sát có thể trở thành một kho nhạy cảm mới. Phải xác định **mục đích, phạm vi, điều kiện xử lý, phân quyền, thời hạn và tính tương xứng của chính hoạt động giám sát**.

## 15. Dùng dữ liệu trong dev, staging, notebook và báo cáo

Rất nhiều trường hợp “dùng cho việc riêng” xuất hiện khi dữ liệu được sao chép khỏi môi trường production:

- Một developer tải production dump về laptop để học/test.
- Data Scientist dùng bảng thật trong notebook cá nhân.
- QA chụp lỗi có hồ sơ người dùng rồi chia sẻ qua công cụ không được phê duyệt.
- Nhân viên đưa data sample vào repository công khai.
- Người làm báo cáo tự mở quyền warehouse để thử ý tưởng ngoài dự án.

### 15.1. Thứ tự ưu tiên an toàn

1. Dùng **synthetic data** hoặc fixtures đã thiết kế cho test.
2. Dùng dữ liệu **tổng hợp hoặc đã giảm chi tiết** nếu đủ cho mục đích.
3. Nếu cần dữ liệu thật, phải có **mục đích, căn cứ/điều kiện, phạm vi, approval, môi trường kiểm soát, thời hạn và logging** phù hợp.
4. Không đưa dữ liệu thật lên dịch vụ hoặc máy cá nhân chỉ để tiết kiệm thao tác.
5. Sau khi kết thúc, xử lý bản sao và bằng chứng theo retention có kiểm soát.

### 15.2. Pseudonymization không đồng nghĩa vô danh

Thay email bằng mã ngẫu nhiên có thể giảm lộ định danh trực tiếp, nhưng nếu còn khóa liên kết hoặc tổ hợp sự kiện hiếm, dữ liệu vẫn có thể liên quan đến một cá nhân. **Không coi một bản dataset đã hash là miễn mọi hạn chế sử dụng**.

### 15.3. Notebook và mô hình AI

Một notebook cá nhân có thể lưu output, cache, checkpoint, vector embeddings, artifact và lịch sử chạy. Khi làm thử nghiệm, phải kiểm tra **bản sao phát sinh**, mục đích, quyền truy cập và retention. Không chỉ xóa file đầu vào rồi kết luận dữ liệu đã biến mất.

## 16. Công cụ AI: “nhờ tóm tắt công việc” vẫn có thể tạo bên nhận mới

Nhân viên Support có một cuộc hội thoại hỗ trợ dài về vấn đề riêng của học viên. Thay vì viết tóm tắt, người đó sao chép toàn bộ ticket có email, lịch sử học và ghi chú vào tài khoản AI cá nhân.

Động cơ có thể là **làm việc nhanh hơn**, nhưng công cụ là **bên nhận và nơi xử lý mới** chưa chắc được duyệt. Điều này cần được quản trị như một **hoạt động chia sẻ dữ liệu** chứ không chỉ là thao tác tiện ích.

### 16.1. Những câu hỏi trước khi dùng AI

- Công cụ/tài khoản nào được tổ chức cho phép?
- Có hợp đồng, chính sách xử lý, điều kiện dữ liệu và nhà thầu phụ phù hợp không?
- Nội dung gửi là dữ liệu thật, dữ liệu nhạy cảm hay có thể nhận diện người học?
- Có thể dùng thông tin đã **redact** hoặc dữ liệu giả thay không?
- Dữ liệu có được dùng để huấn luyện, lưu trữ, phân tích hoặc chuyển cho bên khác theo cấu hình cụ thể không?
- Ai có quyền truy cập lịch sử, file đính kèm và output?
- Kết quả AI có thể tạo thêm **suy luận hoặc bản sao** chứa dữ liệu cá nhân không?
- Có cách thực hiện quyền, xóa và kiểm tra dữ liệu khi áp dụng không?

### 16.2. Biện pháp thay thế

- Dùng công cụ AI **được phê duyệt và cấu hình phù hợp** khi tổ chức quyết định triển khai.
- Chỉ gửi những trường tối thiểu cần cho tác vụ; loại email, token, tên riêng khi không cần.
- Với việc học cá nhân, dùng **dữ liệu giả hoặc ví dụ tổng hợp**.
- Dùng môi trường truy cập dữ liệu có chính sách, theo dõi và retention riêng.
- Xem xét output trước khi dùng, đặc biệt khi AI tự suy luận thông tin nhạy cảm.

**Không cho rằng một dịch vụ AI an toàn chỉ vì có nhãn “enterprise”**, và cũng không cần mặc định cấm mọi công cụ AI. Đánh giá phải dựa trên mục đích, thiết lập thực tế, quyền, dữ liệu và hợp đồng.

## 17. Data warehouse, BI và analytics nội bộ

Warehouse là nơi nguy cơ mở rộng mục đích rất cao vì có thể kết hợp nhiều nguồn và xuất dữ liệu hàng loạt.

### 17.1. Phân tách quyền theo nhu cầu phân tích

| Nhiệm vụ | Dữ liệu cần | Quyền nên cân nhắc |
| --- | --- | --- |
| Product xem tỷ lệ hoàn thành khóa học | Metric tổng hợp theo nhóm đủ lớn | Không cần raw learner ID |
| Data Engineer debug một job | Trạng thái job, mã lỗi, subset đã phê duyệt | Truy cập tạm, phạm vi kỹ thuật |
| Privacy xử lý quyền truy cập/xóa | Tham chiếu đúng chủ thể, các kho dữ liệu liên quan | Quyền theo ticket và workflow |
| Security điều tra truy cập trái phép | Audit/trace cần thiết cho incident | Quyền theo incident và giới hạn thời gian |
| Marketing đánh giá chiến dịch | Metric theo mục đích được phê duyệt | Không mở toàn bộ dữ liệu học tập cá nhân |
| Nhân viên thử ý tưởng kinh doanh riêng | Không có nhiệm vụ được duyệt | Không được dùng dữ liệu production |

### 17.2. Kiểm soát kỹ thuật

- Dataset và view theo mục đích, không mặc định truy cập raw table.
- Row-level và column-level security khi phù hợp.
- Masking hoặc tokenization tại lớp dữ liệu và công cụ.
- Access request có scope, purpose và hạn hiệu lực.
- Hạn chế export/download theo rủi ro.
- Audit truy vấn, đặc biệt với bảng nhạy cảm hoặc lượng lớn.
- Review quyền người dùng, service account, BI dashboard, notebook và API token.
- Phân biệt quyền tạo metric tổng hợp với quyền xem dữ liệu mức cá nhân.

### 17.3. Báo cáo nhóm nhỏ và suy ra cá nhân

Ngay cả khi người làm báo cáo không nhìn thấy tên, một nhóm gồm một nhân viên/học viên có thể cho phép suy ra điểm hoặc tiến độ. Hãy kiểm tra **ngưỡng nhóm, quyền lọc, truy vấn chênh lệch giữa báo cáo và khả năng join**; không tự gọi “aggregate” là anonymous.

## 18. Audit log giúp giải trình nhưng phải không biến thành giám sát vô hạn

Để phát hiện dùng sai mục đích, cần biết ai truy cập dữ liệu nào, theo nhiệm vụ nào và hành động gì. Tuy nhiên **audit log cũng là dữ liệu cá nhân** của người học và người lao động.

### 18.1. Bản ghi audit tối thiểu minh họa

~~~json
{
  "audit_event_id": "AUD-EXAMPLE-017",
  "actor_role_ref": "support-role-12",
  "workforce_identity_ref": "restricted-employee-ref",
  "action": "VIEW_SUPPORT_SUMMARY",
  "resource_ref": "learner-ref-24",
  "processing_activity_id": "learner_support",
  "case_ref": "CASE-241",
  "purpose_policy_version": "2026.11",
  "access_decision": "ALLOW",
  "result": "VIEW_RENDERED",
  "server_recorded_at": "2026-11-30T03:30:00Z",
  "data_categories_exposed": [
    "sync_status",
    "relevant_course_reference"
  ],
  "raw_profile_payload_logged": false
}
~~~

Đây là **dữ liệu giả**, không phải bằng chứng một vụ việc thực. `workforce_identity_ref` được đặt trong cơ chế liên kết có quyền giới hạn; không cần gửi tên/email thật của nhân viên và học viên vào mọi hệ thống observability.

### 18.2. Audit cần làm rõ ba ý

1. **Quyền:** hệ thống có cho phép hay từ chối hành động?
2. **Bối cảnh:** hành động liên quan case/incident/mục đích nào?
3. **Kết quả:** đã hiển thị, export hoặc thay đổi dữ liệu thực tế chưa?

Một log `access_decision=ALLOW` không tự chứng minh việc dùng dữ liệu **đúng mục đích công việc**. Người có quyền kiểm tra cần đối chiếu case, nhiệm vụ, phạm vi và các dấu hiệu sai lệch.

### 18.3. Không ghi full dữ liệu để điều tra

Để chứng minh nhân viên xem trường nào, thường có thể ghi **data category hoặc field set** thay vì sao chép nguyên tên, điểm, nội dung cá nhân vào audit. Nếu cần bảo toàn chứng cứ sự cố cụ thể, dùng quy trình riêng, quyền hẹp và retention phù hợp.

## 19. Phát hiện bất thường: dấu hiệu để điều tra, không phải bản án

Một số tín hiệu có thể gợi ý sử dụng ngoài mục đích:

| Tín hiệu | Cần kiểm tra thêm | Lỗi suy diễn cần tránh |
| --- | --- | --- |
| Tra cứu nhiều tài khoản không gắn case | Nhiệm vụ, incident, vai trò và công cụ có liên quan? | Không mặc định mọi truy cập không có ticket là cố ý. |
| Xem hồ sơ ngoài nhóm được phân công | Điều chuyển công việc hay ca trực đặc biệt? | Không kết luận khi data assignment chưa đồng bộ. |
| Export số lượng lớn | Mục đích báo cáo, phê duyệt, nơi nhận, phạm vi? | Không tự coi mọi export lớn là trộm dữ liệu. |
| Truy cập ngoài giờ | Nhiệm vụ trực, múi giờ, quyền khẩn? | Không đánh giá đạo đức cá nhân qua giờ làm. |
| Lặp lại truy vấn một học viên | Có case khó hay liên hệ không phù hợp? | Không suy động cơ từ số lần xem riêng lẻ. |
| Truy cập bản ghi nhạy cảm không liên quan | Có nhiệm vụ, quyền và phê duyệt đặc biệt? | Không bỏ qua khả năng sửa lỗi kỹ thuật đúng nhiệm vụ. |
| Chuyển dữ liệu tới tài khoản không được duyệt | Kênh, dữ liệu và điều kiện chia sẻ? | Cần xác minh nội dung/phạm vi, tránh đọc toàn bộ dữ liệu vô tội vạ. |
| Tăng quyền rồi export ngay | Có workflow JIT/incident hợp lệ? | Kiểm tra phê duyệt và audit thay vì suy diễn tự động. |

### 19.1. Quy trình phát hiện và review

~~~mermaid
flowchart TD
    A["Audit metadata / DLP / Access signals"] --> B["Rule hoặc review phát hiện bất thường"]
    B --> C["Kiểm tra case, nhiệm vụ,<br/>quyền và bối cảnh"]
    C --> D{"Có giải thích<br/>công việc hợp lệ?"}
    D -->|"Có"| E["Ghi kết quả review tối thiểu<br/>và cải thiện rule nếu cần"]
    D -->|"Chưa rõ"| F["Escalate tới người có thẩm quyền<br/>với dữ liệu tối thiểu"]
    F --> G["Điều tra theo quy trình<br/>Privacy/Security/Legal/HR phù hợp"]
    G --> H{"Có vi phạm hoặc<br/>rủi ro thực tế?"}
    H -->|"Có"| I["Containment, đánh giá ảnh hưởng,<br/>khắc phục và nghĩa vụ thông báo"]
    H -->|"Không"| E
    I --> J["Review quyền, policy,<br/>đào tạo và kiểm soát"]
~~~

Phát hiện bất thường nên dẫn đến **xác minh có quy trình và thẩm quyền**, không tự động trừng phạt chỉ dựa trên điểm rủi ro hoặc mô hình AI.

### 19.2. Bảo vệ quyền riêng tư của nhân viên

Giám sát hành vi nội bộ cần có **mục đích, phạm vi, mức cần thiết/tương xứng, thông báo và điều kiện xử lý phù hợp theo luật áp dụng**. Hạn chế người xem, thời hạn, mục đích sử dụng log và các phân tích ngoài phạm vi bảo vệ dữ liệu.

Tránh tạo hệ thống theo dõi toàn bộ đời sống nhân viên hoặc dùng log security để đánh giá năng suất một cách tùy tiện. **Một chương trình ngăn lạm dụng dữ liệu không nên tự trở thành nguồn lạm dụng dữ liệu mới.**

## 20. Kiểm soát quyền không chỉ ở giao diện: API, DB, BI, cache và export

Một hệ thống có thể che nút “Download” nhưng vẫn tồn tại API trả toàn bộ hồ sơ. Ngăn lạm dụng đòi kiểm tra tại nơi dữ liệu thực sự được truy cập.

### 20.1. Các điểm cần bảo vệ

| Điểm | Lỗi thường gặp | Kiểm soát cần xem |
| --- | --- | --- |
| **Admin UI** | Tìm kiếm toàn bộ, preview tiết lộ dữ liệu | Case-based view, role-based masking |
| **Backend API** | Chỉ kiểm tra role, không kiểm tra target/case | Object-level authorization, ABAC/PDP |
| **Database trực tiếp** | Quyền SELECT toàn bảng cho nhiều nhân viên | View hạn trường, JIT, service identity |
| **BI/warehouse** | Query/export toàn bộ dữ liệu | Dataset theo mục đích, row/column permissions |
| **Cached search** | Kết quả cũ vượt phạm vi quyền | Authorization tại điểm đọc, invalidation |
| **Export jobs** | Dữ liệu thô được ghi vào file dài hạn | Approval, scope, TTL, nơi nhận |
| **Support tools** | Ticket chứa hồ sơ thừa, chia sẻ quá rộng | Metadata tối thiểu, phân quyền theo case |
| **Logs/APM** | Raw request, token hoặc profile nằm trong logs | Sanitization, hạn truy cập và retention |
| **Vendor console** | Nhân viên dùng admin account bên thứ ba | SSO/JIT nếu có, quyền vendor, audit |
| **Notebook/AI tools** | Dữ liệu được copy ngoài môi trường kiểm soát | Dữ liệu giả, sanctioned workspace và DLP tương xứng |

### 20.2. Kiểm soát end-to-end

Nếu UI chỉ cho xem một người học nhưng nhân viên có thể dùng cùng token gọi `GET /admin/learners` không giới hạn, **kiểm soát chưa có hiệu lực**. Mỗi API và đường export phải kiểm tra quyền phù hợp, kể cả service account, job và công cụ quản trị.

## 21. Nhân viên đổi vai trò, nghỉ việc và quyền tồn đọng

Những thay đổi nhân sự dễ tạo quyền cũ không cần thiết:

- Support chuyển sang Product nhưng vẫn giữ quyền xem tất cả hồ sơ.
- Nhà thầu hết hợp đồng nhưng token API chưa bị thu hồi.
- Kỹ sư được cấp quyền database để sửa incident rồi quên gỡ.
- Service account cũ tiếp tục có quyền export.
- Nhân viên nghỉ việc vẫn có bản sao dữ liệu trên thiết bị hoặc tài khoản cá nhân.

### 21.1. Joiner–Mover–Leaver

| Mốc | Việc cần thực hiện |
| --- | --- |
| **Joiner** | Cấp quyền theo nhiệm vụ và training, không cấp nhóm quyền rộng mặc định. |
| **Mover** | Review quyền cũ, thu hồi phần không còn cần và cấp mới theo vai trò. |
| **Leaver** | Vô hiệu tài khoản/phiên/token theo quy trình, thu hồi thiết bị/bản sao và chuyển giao công việc an toàn. |
| **Temporary access** | Tự hết hạn, có owner, case và evidence review. |
| **Periodic access review** | Đối chiếu quyền thực với nhiệm vụ, dataset, nhóm và vendor. |

Không nên chỉ kiểm tra nhân viên trên danh sách HR. Có thể còn **service tokens, notebook credentials, BI workspace, vendor accounts, share links, CSV export, cloud storage** và phiên đã cấp trước đó.

### 21.2. Không dùng mục đích thu hồi quyền để thu quá nhiều dữ liệu cá nhân khác

Quy trình offboarding có thể yêu cầu kiểm tra tài sản, quyền và kênh chứa dữ liệu công ty, nhưng phải được giới hạn theo luật và chính sách liên quan, đặc biệt với thiết bị có nội dung cá nhân. Không mặc nhiên cho phép đọc mọi nội dung đời tư trên thiết bị của người lao động.

## 22. Nhà thầu, tư vấn và vendor support

Tổ chức ngoài có thể được cấp quyền truy cập nội bộ tạm thời để triển khai, vận hành hoặc hỗ trợ. Hợp đồng và vai trò xử lý thực tế cần được đánh giá theo hoạt động cụ thể.

### 22.1. Quy tắc giao diện với bên ngoài

- Chỉ cấp tài khoản cá nhân xác thực được, hạn chia sẻ tài khoản chung.
- Quy định chính xác nhiệm vụ, mục đích, phạm vi dữ liệu và hành động.
- Dùng quyền thời hạn, environment đã quản trị và giới hạn export.
- Có điều khoản/hướng dẫn về bảo mật, xử lý dữ liệu, nhà thầu phụ và hoàn trả/xóa bản sao khi áp dụng.
- Ghi audit metadata và cơ chế yêu cầu trợ giúp/escalation.
- Xác định quyền truy cập console bên thứ ba và việc lưu session/log.
- Thu hồi khi kết thúc hợp đồng hoặc kết thúc nhiệm vụ.
- Có đầu mối nội bộ chịu trách nhiệm đối soát hành vi của nhà thầu.

### 22.2. Hợp đồng không thay kiểm soát

Một vendor ký cam kết “chỉ dùng dữ liệu để cung cấp dịch vụ” không tự chứng minh nhân viên vendor không thể xem hay export bất kỳ dữ liệu nào. Cần **data minimization, quyền kỹ thuật, audit, quyền kiểm toán/đánh giá phù hợp và cơ chế xử lý sự cố** trong phạm vi luật/hợp đồng.

### 22.3. Trường hợp SaaS controller–processor

Một nền tảng có thể xử lý điểm số theo chỉ dẫn của khách hàng tổ chức, đồng thời tự quyết định một số hoạt động xử lý tài khoản/dịch vụ. **Vai trò phải xét theo từng hoạt động**, không dùng một nhãn cho mọi dữ liệu. Dù nhân viên của bên cung cấp có quyền vận hành hệ thống, họ không thể tự dùng dữ liệu khách hàng cho mục đích riêng.

## 23. Dữ liệu cá nhân xuất hiện bất ngờ trong chat, email hoặc ticket

Lạm dụng hoặc lộ dữ liệu không phải lúc nào cũng bắt đầu từ database. Nhân viên có thể chuyển nội dung hỗ trợ có dữ liệu cá nhân tới kênh chat đông người để hỏi lỗi.

### 23.1. Nguyên tắc chia sẻ nội bộ

- Chia sẻ **đủ thông tin cho nhiệm vụ**, không gửi cả hồ sơ nếu chỉ cần mã lỗi.
- Chọn kênh đã được phê duyệt và có quyền truy cập phù hợp.
- Dùng tham chiếu `case_id`/`trace_id` có quyền thay vì copy nội dung cá nhân.
- Xóa/redact token, password, tài liệu định danh, nội dung bài tập nhạy cảm.
- Khi cần dữ liệu thật, liên kết tới nguồn được phân quyền thay vì sao chép.
- Kiểm soát thời hạn lưu và khả năng người ngoài được mời vào kênh.
- Khi gửi nhầm, dùng kênh báo cáo sự cố và quy trình thu hồi/đánh giá phù hợp.

### 23.2. Ví dụ nội dung gỡ lỗi

**Không phù hợp:**

~~~text
Anh/chị xem giúp em tài khoản này:
Email: learner@example.test
Toàn bộ điểm: [danh sách thật]
Access token: EXAMPLE_SECRET
Ảnh hồ sơ và bài nộp: [file thật]
~~~

**Phù hợp hơn:**

~~~text
CASE-241: lỗi cập nhật tiến độ ở Learning Service.
Trace: TRACE-EXAMPLE-07
Route: POST /courses/{course_id}/progress
Error category: COMMIT_CONFLICT
Cần service owner kiểm tra log đã phân quyền.
Không chia sẻ token hoặc nội dung bài nộp.
~~~

Giá trị đều là ví dụ; ngay cả trace/case ID cũng cần quyền và retention thích hợp.

## 24. Phản ứng khi phát hiện sử dụng sai mục đích

Một phát hiện như export danh sách cho tài khoản cá nhân cần được xử lý theo quy trình, không chỉ xóa file rồi coi sự việc kết thúc.

### 24.1. Vòng đời xử lý

1. **Tiếp nhận và bảo vệ chứng cứ:** ghi nhận thông tin tối thiểu, nguồn và thời điểm; giới hạn truy cập hồ sơ.
2. **Xác minh sơ bộ:** có thật là truy cập/chia sẻ ngoài nhiệm vụ không? Có tình huống khẩn hoặc lỗi phân quyền?
3. **Ngăn tiếp diễn:** hạn quyền, dừng export hoặc chặn luồng dữ liệu đang diễn ra theo thẩm quyền.
4. **Xác định phạm vi:** nhóm dữ liệu, số/chủ thể bị ảnh hưởng, bản sao, bên nhận, thời gian và khả năng sử dụng tiếp.
5. **Đánh giá nghĩa vụ:** Privacy/Legal/Security xác định quyền, rủi ro và nghĩa vụ thông báo/báo cáo nếu áp dụng.
6. **Xử lý bản sao:** yêu cầu thu hồi/xóa khi phù hợp, kiểm tra vendor/cloud/thiết bị, nhưng không khẳng định xóa hoàn toàn nếu chưa có bằng chứng.
7. **Khắc phục kỹ thuật:** giảm quyền, chặn API/exports, sửa cấu hình, thêm test phù hợp.
8. **Xử lý con người/quy trình:** đào tạo, điều chỉnh quy định hoặc biện pháp theo chính sách và pháp luật lao động áp dụng.
9. **Ghi kết luận và follow-up:** evidence, owner, deadline, quyết định và giới hạn còn mở.
10. **Đánh giá lại rủi ro:** có thêm đường truy cập hoặc mục đích mới chưa được kiểm soát không?

### 24.2. Phân biệt điều tra với kỷ luật

Không kết luận ý đồ từ một alert duy nhất. Quá trình đánh giá cần xét quyền được thông tin/giải trình, bằng chứng và quy trình nội bộ có thẩm quyền. Nếu có dấu hiệu lạm dụng nghiêm trọng, cần điều phối phù hợp với Legal/HR và cơ quan có thẩm quyền khi pháp luật yêu cầu.

### 24.3. Bằng chứng xóa bản sao không phải chỉ có lời hứa

Nếu một tệp đã rời hệ thống, cần phân biệt:

- “Đã yêu cầu người nhận xóa”.
- “Người nhận đã xác nhận tiếp nhận yêu cầu”.
- “Người nhận đã xác nhận thực hiện”.
- “Tổ chức đã kiểm tra trong phạm vi có thể”.
- “Không thể xác minh việc xóa mọi bản sao ngoài kiểm soát”.

**Chỉ tuyên bố mức hoàn tất mà bằng chứng hỗ trợ.**

## 25. Giám sát nội bộ không được trở thành một mục đích lạm dụng mới

Để phát hiện hành vi dùng dữ liệu sai mục đích, tổ chức có thể xem xét access log, DLP và anomaly detection. Nhưng điều này tạo thêm trách nhiệm xử lý dữ liệu cá nhân của **người lao động**.

### 25.1. Câu hỏi thiết kế chương trình giám sát

| Câu hỏi | Kiểm soát mong đợi |
| --- | --- |
| Mục đích giám sát là gì? | Ngăn/dò lạm dụng dữ liệu có rủi ro đã xác định, không giám sát toàn bộ đời sống riêng. |
| Dữ liệu nào thật sự cần? | Audit metadata theo hành động, dataset, case, quyết định; không lưu full màn hình mặc định. |
| Ai được xem? | Đội có nhiệm vụ cụ thể; tách quyền analyst, investigator và người phê duyệt. |
| Hệ thống có minh bạch? | Thông báo và quy định liên quan người lao động theo luật áp dụng. |
| Thời hạn? | Retention dựa trên nhu cầu và nghĩa vụ thực tế, không giữ vô hạn. |
| Kết luận có công bằng? | Alert là dấu hiệu; có review và cơ chế xem xét ngoại lệ. |
| Có nguy cơ tái sử dụng? | Không tự dùng log để chấm năng suất, hành vi đời tư hoặc mục đích khác. |
| Có công cụ AI đánh giá người lao động? | Xem độ chính xác, thiên lệch, tác động và quyền/biện pháp kiểm soát phù hợp. |

### 25.2. Giảm dữ liệu cho dashboard

Một dashboard an toàn có thể hiển thị tổng số lần truy cập ngoài case cần review, số export bất thường và trạng thái xử lý theo team, chỉ mở danh tính khi người có thẩm quyền cần điều tra. Không cho toàn công ty xem lịch sử truy cập của từng nhân viên.

### 25.3. Không tự đặt “nguy hiểm” dựa vào đặc điểm cá nhân

Không dùng các thuộc tính nhạy cảm hoặc giả định về nhân viên làm tiêu chí giám sát nếu không có căn cứ và sự cần thiết phù hợp. Ưu tiên **hành động truy cập có thể kiểm tra, mối liên hệ công việc và mức dữ liệu**, thay vì suy luận đáng ngờ từ đặc điểm đời tư.

## 26. Kiểm thử kiểm soát ngăn dùng sai mục đích

Các bài test phải chứng minh **hành vi thực tế**, không chỉ chính sách tồn tại.

| Tình huống | Kết quả cần đạt |
| --- | --- |
| Support có case hợp lệ với học viên A | Chỉ thấy dữ liệu cần cho case, có audit metadata. |
| Support mở học viên B không liên quan | Backend từ chối hoặc yêu cầu workflow hợp lệ. |
| Support sửa `case_id` trong request | Server kiểm tra assignment và learner binding; không tin client. |
| Support tìm tên người quen trên autocomplete | Danh sách kết quả không lộ dữ liệu ngoài phạm vi quyền. |
| Engineer có quyền read-only với dataset hạn chế | Không thể export full raw table nếu chưa được cấp quyền. |
| User đã rời nhóm Support | Quyền cũ được thu hồi qua IAM và các công cụ liên quan. |
| Nhà thầu hết hạn hợp đồng | Không dùng được session, token, BI/Vendor account cũ. |
| Có quyền JIT một giờ | Quyền tự hết hạn; audit review theo case. |
| Admin kích hoạt break-glass | Phạm vi/hạn rõ, review sau sự kiện, không có quyền vô hạn. |
| API export trả file | Giới hạn field/row/recipient, thời gian sống và bằng chứng tải. |
| Nhân viên dán dữ liệu vào kênh không được duyệt | DLP hoặc kiểm soát chia sẻ phát hiện/chặn trong phạm vi quan sát; có phương án đúng. |
| Notebook dùng dữ liệu thật | Cần approval/môi trường phù hợp, không mặc định cho phép tải về. |
| Truy vấn warehouse từ role Product | Chỉ trả metric/dataset theo mục đích, không raw learner ID khi không cần. |
| Có alert truy cập bất thường | Được review theo ngữ cảnh, không tự kỷ luật chỉ do điểm số. |
| Audit log có dữ liệu nhạy cảm | Không ghi full payload hoặc token; phân quyền và retention phù hợp. |
| Điều tra sự cố | Có evidence chain, hạn người xem, quyết định và kiểm tra bản sao. |
| Restore backup | Không tự mở lại quyền đã thu hồi hoặc cho phép dùng bản sao ngoài phạm vi. |

### 26.1. Một số bất biến kỹ thuật

~~~text
INVARIANT 1:
  Workforce role alone is insufficient for sensitive
  learner-record access where task-specific scope is required.

INVARIANT 2:
  A client-supplied purpose or case_id must be validated
  against server-side assignment and target resource.

INVARIANT 3:
  View, export, modify and share are distinct permissions;
  one does not automatically imply the others.

INVARIANT 4:
  Temporary privileges expire and cannot silently become permanent.

INVARIANT 5:
  An audit "ALLOW" event does not prove the human purpose was proper;
  case/task context and review are needed.

INVARIANT 6:
  Monitoring for misuse must not itself collect or expose
  unnecessary personal data of learners or employees.

INVARIANT 7:
  A closed ticket or deletion request accepted by a vendor
  is not proof that every copy was removed.
~~~

Các bất biến là nguyên tắc kiểm thử, không phải một bộ quy tắc pháp luật hay policy có thể áp dụng nguyên xi cho mọi tổ chức.

## 27. Tình huống xuyên suốt: nhân viên dùng dữ liệu học viên cho dự án cá nhân

### 27.1. Bối cảnh giả định

`LearningHub` phục vụ 80.000 người học, có Support Admin, Learning Database, Analytics Warehouse, Helpdesk, công cụ AI nội bộ đã được duyệt và một số vendor.

Nhân viên C là Data Analyst, được cấp quyền đọc báo cáo để tính tỷ lệ hoàn thành khóa học. C muốn xây một ứng dụng ngoài giờ nhằm gợi ý khóa học cho bạn bè và cần một bộ dữ liệu thử nghiệm.

C thực hiện các hành vi sau trong tình huống giả định:

1. Dùng BI để truy vấn lịch sử học có mã học viên.
2. Tải một CSV chứa tiến độ và chủ đề khóa học về máy cá nhân.
3. Tải CSV lên không gian cloud cá nhân để sử dụng với một notebook.
4. Dán một số bản ghi vào chatbot bằng tài khoản cá nhân để nhờ viết bộ phân loại.
5. Gửi demo dashboard cho bạn bè, trong đó còn một số nhóm học có rất ít người.

C tự cho rằng dữ liệu “đã bỏ email” và chỉ dùng để học nên không có vấn đề.

### 27.2. Phân tích sai phạm/rủi ro

| Hành vi | Vấn đề chính | Kiểm soát nên xem |
| --- | --- | --- |
| Truy vấn dữ liệu mức cá nhân không cần cho báo cáo | Purpose/need-to-know và quyền warehouse quá rộng | View tổng hợp, row/column controls, task scope |
| Export CSV ra máy riêng | Tạo bản sao ngoài kiểm soát | Export permission, approval, file TTL, managed workspace |
| Upload cloud cá nhân | Bên nhận và nơi lưu chưa được duyệt | Chặn/giám sát outbound phù hợp, sanctioned storage |
| Gửi dữ liệu vào AI cá nhân | Mục đích và bên xử lý mới, retention chưa rõ | Approved AI workflow, redaction/synthetic data |
| Demo nhóm nhỏ | Nguy cơ nhận diện lại dù không còn email | Small-group suppression và kiểm tra truy vấn chênh lệch |
| Tin rằng “mình có quyền đọc” nên được dùng riêng | Nhầm quyền kỹ thuật với phạm vi mục đích | Policy, đào tạo và kiểm soát access-by-task |

### 27.3. Cách thiết kế để phòng ngừa

**Bước 1 — Sửa quyền BI:** Data Analyst được xem bảng metric theo nhóm đủ lớn, không mặc định có quyền export raw learner records.

**Bước 2 — Luồng xin dữ liệu:** nhu cầu phân tích mức cá nhân phải nêu task/purpose, chủ xử lý, trường cần và thời hạn. Nếu chỉ học kỹ thuật, cấp synthetic fixtures thay vì production data.

**Bước 3 — Môi trường công việc:** dùng managed notebook và storage đã duyệt với quyền, logging, retention và kênh chia sẻ phù hợp.

**Bước 4 — AI governance:** có danh mục công cụ/tài khoản AI phù hợp và quy tắc không gửi dữ liệu cá nhân thô khi không cần.

**Bước 5 — Kiểm soát export:** tách permission xem/export, hạn field, dataset, bên nhận và file lifetime.

**Bước 6 — Detection:** review bất thường có ngữ cảnh, không kết luận chỉ từ khối lượng query. Cần phân biệt một job khẩn hợp lệ với hành vi ngoài nhiệm vụ.

**Bước 7 — Response:** nếu đã có dữ liệu rời môi trường, điều tra phạm vi, bản sao và nghĩa vụ, xử lý theo quy trình có thẩm quyền, cập nhật risk và kiểm soát.

### 27.4. Bài học quan trọng

**Mã học viên thay cho email không tự làm dữ liệu vô danh.** Và mục đích “làm dự án cá nhân” khác với mục đích xử lý mà công ty đã được phép thực hiện. Cách khắc phục không chỉ là nhắc nhở C: phải sửa **quyền, công cụ và đường xử lý hợp lệ** để hành vi an toàn là lựa chọn dễ thực hiện.

## 28. Bài tập thực hành và câu hỏi thảo luận

### Đề bài A — Xác định mục đích được phép

Hãy phân loại các trường hợp sau là **cần kiểm tra thêm**, **có thể phù hợp nếu đúng điều kiện**, hoặc **không được tự ý thực hiện**:

1. Support mở hồ sơ một người có ticket đăng nhập hợp lệ.
2. Support mở hồ sơ bạn thân chỉ để xem đã học khóa nào.
3. Data Engineer truy cập một tập dữ liệu đã cấp quyền tạm để sửa lỗi production.
4. Data Engineer giữ bản sao dữ liệu production trên laptop cá nhân sau khi ticket kết thúc.
5. Giảng viên gửi thông báo lớp tới nhóm học viên được giao qua kênh được duyệt.
6. Giảng viên dùng số điện thoại học viên để bán dịch vụ cá nhân.
7. Product xem metric tổng hợp có nhóm đủ lớn cho review tính năng.
8. Product xin raw telemetry chỉ để tạo portfolio.
9. Nhân viên dùng synthetic data để thử thư viện phân tích trên máy riêng khi chính sách cho phép.
10. Support dùng công cụ AI doanh nghiệp được duyệt với dữ liệu đã giảm và mục đích phù hợp.

**Gợi ý:** phân biệt mục đích, nhiệm vụ, dữ liệu, người nhận, điều kiện áp dụng và chính sách. Không kết luận chỉ từ chức danh.

### Đề bài B — Thiết kế chính sách truy cập cho Support

Công cụ hiện tại có API:

~~~http
GET /internal/learners/{learnerId}
Authorization: Bearer <workforce-token>
~~~

API kiểm tra mỗi điều kiện `role == SUPPORT` rồi trả toàn bộ hồ sơ, điểm, email, lịch sử học và thanh toán.

Hãy đề xuất:

- Endpoint hoặc query dạng **case-based**.
- Kiểm tra assignment, case state và target learner tại server.
- Field allowlist đủ cho một yêu cầu về lỗi đồng bộ.
- Quyền riêng cho export và dữ liệu nhạy cảm.
- JIT/break-glass cho tình huống hợp lệ ngoài workflow thông thường.
- Audit metadata không chứa full payload.
- Test truy cập người không liên quan và kiểm thử API trực tiếp.
- Cách xử lý khi một ticket được chuyển giữa nhân viên.

### Đề bài C — Điều tra có bảo vệ quyền nhân viên

Một cảnh báo cho thấy nhân viên truy cập 40 hồ sơ lúc 23:00. Hệ thống nên:

1. Tự động kết luận misuse và kỷ luật?
2. Hay kiểm tra có incident, ca trực, nhiệm vụ migration hoặc export được duyệt?
3. Cần ai có quyền mở chi tiết và giữ bao lâu?
4. Bằng chứng nào đủ để xem một truy cập là ngoài nhiệm vụ?
5. Làm sao phản hồi nếu alert là false positive mà vẫn cải thiện giám sát?

**Gợi ý:** alert là **dấu hiệu để review**, không phải kết luận ý định; đánh giá có giới hạn, tôn trọng quyền người lao động và luật áp dụng.

## 29. Checklist triển khai ngăn dùng dữ liệu cho mục đích cá nhân

### Chính sách và văn hóa

- [ ] Chính sách nêu rõ mục đích được phép, hành vi sử dụng cho việc riêng bị cấm và đối tượng áp dụng.
- [ ] Có đào tạo theo vai trò: Support, Engineering, Data, Marketing, Operations, nhà thầu.
- [ ] Có quy tắc về AI, cloud, email, thiết bị cá nhân, export, screenshot và portfolio.
- [ ] Có kênh hỏi/xin phê duyệt khi cần truy cập ngoài phạm vi thường ngày.
- [ ] Có phương án làm việc an toàn, không chỉ yêu cầu “đừng làm”.
- [ ] Xác định trách nhiệm theo RACI và thẩm quyền escalation.

### Quyền truy cập và kỹ thuật

- [ ] Có data inventory, purpose mapping và phân loại nhóm dữ liệu.
- [ ] RBAC/ABAC phản ánh nhiệm vụ, đối tượng, hành động và mục đích khi cần.
- [ ] Backend kiểm tra object-level authorization, không tin client khai case/reason.
- [ ] Chỉ trả field tối thiểu; list/search/preview/export đều có authorization.
- [ ] Quyền view, export, share, modify và delete được tách phù hợp.
- [ ] JIT access và break-glass có hạn, phạm vi, owner và review.
- [ ] Warehouse/BI/notebook dùng dataset/view theo mục đích; không mở raw data mặc định.
- [ ] Có kiểm soát thay đổi vai trò, offboarding và token/vendor accounts.
- [ ] Thử tình huống dùng API trực tiếp, quyền cũ và export trái phạm vi.

### Chia sẻ và dữ liệu ngoài hệ thống

- [ ] Có kênh cloud/AI/communication được tổ chức duyệt và cấu hình phù hợp.
- [ ] Hạn bản sao dữ liệu thật ở dev, staging, notebook hoặc môi trường cá nhân.
- [ ] DLP hoặc kiểm soát tương đương được thiết kế tương xứng và có phương án thay thế hợp lệ.
- [ ] Vendor và nhà thầu được hạn dữ liệu, quyền, mục đích, thời hạn và nghĩa vụ.
- [ ] Retention/xóa bao gồm export, file tạm, cloud, warehouse, log và backup theo phạm vi.
- [ ] Không mặc định dữ liệu đã hash là anonymous hoặc report tổng hợp không thể nhận diện lại.

### Audit, sự cố và quyền riêng tư của nhân viên

- [ ] Có audit metadata: actor role, action, resource, case/purpose, decision, outcome, thời gian.
- [ ] Audit không ghi raw profile, password, token hoặc nội dung không cần.
- [ ] Giám sát có mục đích rõ, thông báo/điều kiện xử lý phù hợp và quyền truy cập giới hạn.
- [ ] Alert có quy trình review, không tự kết luận vi phạm chỉ dựa trên thuật toán.
- [ ] Incident có owner, containment, điều tra, đánh giá nghĩa vụ, xử lý bản sao và retest.
- [ ] Kết quả xóa/thu hồi được mô tả đúng mức bằng chứng xác nhận.
- [ ] Có review rủi ro và PIA/DPIA khi biện pháp giám sát hoặc xử lý có tác động cao.
- [ ] Chính sách và quyền được kiểm tra định kỳ sau thay đổi nhân sự, hệ thống hoặc vendor.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), tham khảo nguyên tắc giới hạn mục đích và tối thiểu hóa dữ liệu (Điều 5), yêu cầu tổ chức và kỹ thuật phù hợp (Điều 24–25, 32), vai trò người xử lý theo chỉ dẫn (Điều 28–29) và đánh giá tác động khi áp dụng (Điều 35).
- **EDPB:** [Hướng dẫn và tài liệu](https://www.edpb.europa.eu/) về accountability, quyền, thiết kế bảo vệ dữ liệu, quan hệ controller–processor và đánh giá tác động khi GDPR áp dụng.
- **NIST Privacy Framework:** [Tài liệu NIST về quản trị rủi ro privacy](https://www.nist.gov/privacy-framework), tham khảo cách kết nối mục đích, kiểm soát, rủi ro và vận hành.
- **ISO/IEC 27001 và ISO/IEC 27701:** Tham khảo phân quyền, trách nhiệm, quản trị bảo mật và privacy; cần đối chiếu phiên bản và phạm vi áp dụng thực tế.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các văn bản chi tiết và quy định lao động/an ninh mạng có liên quan theo hiệu lực tại thời điểm triển khai. Cần đánh giá riêng điều kiện xử lý dữ liệu cá nhân của nhân viên khi giám sát nội bộ.

Các nguồn là định hướng học tập, **không thay tư vấn pháp lý cho một sự việc hoặc tổ chức cụ thể**. Căn cứ xử lý, quyền người lao động, nghĩa vụ thông báo sự cố, hợp đồng nhà xử lý và phạm vi điều tra phụ thuộc pháp luật và hoàn cảnh áp dụng.

## Ghi nhớ

**Ngăn dùng dữ liệu cho mục đích cá nhân là bảo đảm người nội bộ không biến quyền truy cập công việc thành quyền sở hữu hoặc quyền khai thác dữ liệu người khác.** Muốn làm được, tổ chức cần nối **mục đích được phép → nhiệm vụ cụ thể → trường dữ liệu tối thiểu → quyền và điểm thực thi → audit có giới hạn → review/khắc phục**, đồng thời tạo con đường hợp lệ để nhân viên hoàn thành công việc. Quyền theo vai trò, đăng nhập hợp lệ, mã giả danh hoặc hợp đồng không tự chứng minh việc sử dụng đúng mục đích. Hãy giảm dữ liệu và quyền từ thiết kế, bảo vệ các kênh export, thiết bị, notebook và công cụ AI, quản lý truy cập tạm thời và vendor, phát hiện bất thường có đánh giá ngữ cảnh và **tôn trọng quyền riêng tư của cả người có dữ liệu lẫn người lao động**. Khi phát hiện sai phạm, phản hồi dựa trên bằng chứng và luật áp dụng, không chỉ trên suy đoán hay trạng thái ticket.
