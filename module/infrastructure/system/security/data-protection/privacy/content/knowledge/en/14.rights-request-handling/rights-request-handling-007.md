# Phối hợp với bên xử lý dữ liệu

> **Chương:** Tiếp nhận và xử lý yêu cầu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích và tối thiểu hóa thu thập tới minh bạch, thực thi quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, Privacy/Legal, Procurement/Vendor Management, Security, Engineering, Data, SRE, Support và QA.  
> **Kết quả cần đạt:** Biết tổ chức một quy trình phối hợp có thể kiểm chứng với bên xử lý dữ liệu và bên xử lý phụ khi có yêu cầu thực hiện quyền của chủ thể; xác định trách nhiệm, đầu việc, thời hạn, bằng chứng, lỗi và ngoại lệ.

> **Lưu ý pháp lý:** Khung nghĩa vụ của bên kiểm soát, bên xử lý, bên thứ ba và quyền của cá nhân khác nhau theo quốc gia, quan hệ pháp lý, mục đích và hợp đồng. Ví dụ kỹ thuật và thời hạn nội bộ trong bài chỉ để thực hành. Khi áp dụng thật, Legal/Privacy phải xác minh văn bản pháp luật còn hiệu lực, yêu cầu chuyên ngành, quy định chuyển dữ liệu và thỏa thuận có hiệu lực; không dùng một thời hạn hoặc biểu mẫu chung cho mọi chế độ pháp lý.

## 1. Vì sao một yêu cầu của chủ thể không thể chỉ xử lý trong hệ thống chính?

Một khách hàng yêu cầu xóa thông tin phục vụ tiếp thị sau khi thôi sử dụng ứng dụng thương mại điện tử. Công ty đã xóa hồ sơ marketing trong database nội bộ và gửi thư “Đã hoàn tất”. Nhưng địa chỉ email còn trong nền tảng gửi bản tin, nhóm đối tượng quảng cáo vẫn nằm ở một nhà cung cấp khác, file xuất đã được bộ phận hỗ trợ tải xuống và bản sao ở hệ thống phân tích tiếp tục được dùng cho chiến dịch mới.

Vấn đề không chỉ là “chưa gọi đủ API xóa”. Tổ chức thiếu quy trình **phân định ai chịu trách nhiệm, bên nào đang xử lý cho mục đích gì, bên nào có quyền nhận hướng dẫn, phải phối hợp thế nào và kiểm chứng kết quả ra sao**. Khi dữ liệu đã được chia sẻ, một quyết định thực hiện quyền có thể đòi hỏi nhiều bên phối hợp theo những vai trò khác nhau.

**Phối hợp với bên xử lý dữ liệu** trong quy trình tiếp nhận và xử lý yêu cầu (*data subject rights request handling*) là việc bên chịu trách nhiệm quản trị hoạt động xử lý và những bên thực hiện xử lý theo giao việc trao đổi thông tin, chỉ dẫn, trạng thái và bằng chứng an toàn để đánh giá và thực hiện một yêu cầu hợp lệ.

Mục tiêu không phải chuyển toàn bộ yêu cầu sang nhà cung cấp rồi hết trách nhiệm. Mục tiêu là để người yêu cầu nhận **một quy trình nhất quán, minh bạch, đúng điều kiện và có thể kiểm tra**, ngay cả khi dữ liệu tồn tại ở nhiều hệ thống và nhà cung cấp.

### Sáu câu hỏi phải trả lời được

1. **Ai là bên kiểm soát, bên xử lý hoặc bên xử lý phụ** đối với hoạt động và dữ liệu đang xét?
2. **Yêu cầu thuộc quyền nào**, có hợp lệ và nằm trong phạm vi của bên nhận không?
3. **Dữ liệu của chủ thể ở đâu**, qua những dịch vụ, API, file xuất, bản sao và bên nhận nào?
4. **Bên xử lý được chỉ dẫn làm gì**, cần thông tin nào là đủ và có giới hạn gì?
5. **Khi nào cần hoàn thành từng bước**, ai theo dõi deadline, lỗi và ngoại lệ?
6. **Bằng chứng nào xác nhận đã hoàn tất**, khác gì với việc chỉ gửi yêu cầu hoặc nhận HTTP 200?

Sau bài này, bạn có thể vẽ luồng phối hợp, xác lập hợp đồng công việc và SLA vận hành, thiết kế request envelope tối thiểu, triển khai workflow idempotent, kiểm thử quyền xóa/tra cứu/sửa/hạn chế/rút lại và giám sát bên xử lý phụ.

## 2. Phân biệt vai trò trước khi gửi bất kỳ hướng dẫn nào

Tên gọi trong hợp đồng, sơ đồ kiến trúc và thực tế có thể không giống nhau. Vai trò phải được xác định **theo từng hoạt động xử lý và mục đích**, không chỉ dựa vào nhãn “vendor”.

| Vai trò | Mô tả thực hành | Ví dụ | Khi có yêu cầu thực hiện quyền |
| --- | --- | --- | --- |
| **Bên kiểm soát dữ liệu (controller)** | Quyết định mục đích và phương tiện cốt lõi của hoạt động xử lý trong phạm vi luật áp dụng | Công ty thương mại điện tử quyết định dùng email để gửi bản tin | Thường chịu trách nhiệm xác định điều kiện xử lý quyền, phạm vi và chỉ dẫn cần thiết; theo dõi kết quả |
| **Bên xử lý (processor)** | Xử lý dữ liệu thay mặt bên kiểm soát, trong phạm vi giao việc và luật áp dụng | Nhà cung cấp email gửi bản tin theo danh sách của công ty | Hỗ trợ và thực hiện chỉ dẫn phù hợp, báo trạng thái, không tự thay đổi mục đích |
| **Bên xử lý phụ (subprocessor)** | Được bên xử lý sử dụng cho một phần công việc theo điều kiện cho phép | Hạ tầng lưu email hoặc xử lý bounce của nhà gửi thư | Phối hợp qua chuỗi trách nhiệm/hướng dẫn được phê duyệt; có đầu mối và bằng chứng |
| **Bên kiểm soát độc lập** | Tự quyết mục đích và phương tiện của hoạt động xử lý riêng | Đối tác dùng thông tin cho nghĩa vụ riêng của mình trong bối cảnh được luật cho phép | Phải đánh giá trách nhiệm quyền riêng và cơ chế chuyển tiếp yêu cầu; không thể giả định có quyền ra lệnh xóa toàn bộ |
| **Bên kiểm soát chung (nếu áp dụng)** | Các bên cùng quyết định những yếu tố thuộc phạm vi kiểm soát chung | Hai tổ chức cùng thiết kế một hoạt động phân tích/chiến dịch | Cần phân định trách nhiệm, đầu mối và cách thực hiện quyền theo chế độ pháp lý liên quan |
| **Bên kiểm soát và xử lý dữ liệu cá nhân** | Thuật ngữ về vai trò được sử dụng trong pháp luật Việt Nam | Tổ chức đồng thời quyết định và trực tiếp thực hiện xử lý | Xác định đúng nghĩa vụ theo Luật Bảo vệ dữ liệu cá nhân và văn bản hướng dẫn |

**Một nhà cung cấp có thể giữ nhiều vai trò.** Ví dụ nhà cung cấp email có thể xử lý danh sách người nhận theo chỉ dẫn cho một mục đích, nhưng xử lý dữ liệu hóa đơn của chính họ cho mục đích và nghĩa vụ riêng. Quy trình xóa danh sách bản tin không tự cho phép buộc họ xóa mọi chứng từ hợp lệ; cũng không cho phép họ tiếp tục dùng email tiếp thị sau khi hoạt động thay mặt đã phải dừng.

### Ví dụ dễ nhầm

**Tình huống A — CRM thuê ngoài:** Công ty quyết định dùng CRM để chăm sóc khách hàng, cấu hình trường và chiến dịch; nhà cung cấp vận hành hệ thống theo hợp đồng xử lý. Có thể có quan hệ controller–processor.

**Tình huống B — Đơn vị vận chuyển:** Một đối tác nhận địa chỉ giao hàng để thực hiện việc vận chuyển, nhưng cũng có thể chịu nghĩa vụ và quyết định riêng ở một số hoạt động. Không tự kết luận toàn bộ quan hệ là xử lý thay mặt chỉ từ việc tích hợp API.

**Tình huống C — Nhà cung cấp SDK quảng cáo:** Nhà cung cấp có thể xác định mục đích riêng khi dùng dữ liệu của người dùng. Cần kiểm tra hợp đồng và hoạt động thực tế; không coi nhãn “bên xử lý” trong tài liệu marketing là chứng cứ đủ.

**Quy tắc:** Phân vai theo **dataset + activity + purpose + contractual terms + actual behavior**. Khi chưa xác định được, ghi trạng thái chờ Legal/Privacy review thay vì gửi dữ liệu hoặc yêu cầu có tác động không thể đảo ngược.

## 3. Khung trách nhiệm cần nhận thức

### 3.1. Theo GDPR của EU

GDPR **Điều 28(3)(e)** yêu cầu thỏa thuận giữa controller và processor quy định bên xử lý hỗ trợ bên kiểm soát, xét tính chất hoạt động xử lý và trong phạm vi có thể, thông qua biện pháp kỹ thuật và tổ chức phù hợp để đáp ứng nghĩa vụ trả lời yêu cầu thực hiện quyền của chủ thể theo Chương III.

Những quy định liên quan khác cần xem:

- **Điều 28(3)(a):** xử lý theo chỉ dẫn có tài liệu của controller, trừ yêu cầu luật áp dụng và những điều kiện liên quan.
- **Điều 28(2), 28(4):** điều kiện sử dụng bên xử lý phụ và nghĩa vụ tương ứng khi giao công việc tiếp.
- **Điều 28(3)(g):** khi kết thúc việc cung cấp dịch vụ, tùy lựa chọn của controller, xóa hoặc trả lại dữ liệu và xóa bản sao, trừ khi luật EU/quốc gia thành viên yêu cầu lưu theo điều kiện.
- **Điều 28(3)(h):** cung cấp thông tin cần thiết để chứng minh tuân thủ và tạo điều kiện cho hoạt động kiểm toán/kiểm tra trong phạm vi quy định.
- **Điều 12 và Chương III:** nghĩa vụ thông tin và thực hiện quyền, thời hạn/ngoại lệ tùy yêu cầu.
- **Điều 19:** những điều kiện thông báo việc sửa, xóa hoặc hạn chế cho bên nhận.
- **Điều 32:** bảo mật xử lý; quy định về biện pháp kỹ thuật và tổ chức thích hợp.

GDPR nhìn chung yêu cầu controller phản hồi yêu cầu về quyền **không chậm trễ và trong vòng một tháng** theo Điều 12, có thể gia hạn khi thỏa điều kiện; đây là **deadline pháp lý của quy trình phù hợp**, không phải mục tiêu để processor chờ đến sát ngày mới phản hồi. Bộ phận vận hành thường cần SLA nội bộ ngắn hơn để dành thời gian xác minh, hợp nhất bằng chứng và phản hồi người yêu cầu.

Nguồn: [GDPR — EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) (đặc biệt Điều 12, 15–22, 28 và 32).

### 3.2. Theo pháp luật Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**, cùng **Nghị định số 356/2025/NĐ-CP** quy định chi tiết và biện pháp thi hành. Pháp luật Việt Nam sử dụng các khái niệm về bên kiểm soát, bên xử lý, bên kiểm soát và xử lý, bên thứ ba; có những quy định riêng về quyền chủ thể, xử lý yêu cầu, chia sẻ và trách nhiệm theo vai trò.

Không sao chép một-một cấu trúc GDPR vào thủ tục tại Việt Nam. Cần đối chiếu **điều kiện quyền được yêu cầu, thủ tục đúng, thời hạn theo từng quyền, bên phải thực hiện, trường hợp giới hạn/không đáp ứng và trách nhiệm với bên xử lý hoặc bên thứ ba**. Chẳng hạn, thời hạn xử lý yêu cầu xóa được quy định trong **Điều 5 Nghị định 356/2025/NĐ-CP** theo các điều kiện cụ thể; không biến con số của một loại quyền thành SLA chung cho mọi yêu cầu.

Nguồn: [Luật số 91/2025/QH15 — Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm); [Nghị định số 356/2025/NĐ-CP — Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

### 3.3. Ba phân biệt rất quan trọng

1. **Hợp đồng xử lý dữ liệu không thay luật:** DPA (data processing agreement) phải phản ánh vai trò và yêu cầu áp dụng; việc có hợp đồng không đủ chứng minh mọi xử lý đều hợp pháp.
2. **Gửi yêu cầu tới processor không chuyển hết trách nhiệm:** Bên chịu trách nhiệm phản hồi/đánh giá quyền phải theo dõi, tổng hợp và quyết định theo luật/hợp đồng.
3. **Processor không được tự tạo cơ sở xử lý mới:** Khi nhận lệnh dừng marketing, không tự đổi nhãn sang “phân tích an ninh” để tiếp tục cùng hoạt động; các hoạt động thực sự có cơ sở độc lập cần được phân tách và đánh giá.

## 4. RACI và đường quyết định cho một yêu cầu

Một quy trình có thể tham khảo ma trận sau; R là thực hiện (*Responsible*), A là chịu trách nhiệm cuối cho công việc (*Accountable*), C là tham vấn (*Consulted*), I là được thông tin (*Informed*). RACI nội bộ **không tự thay thế** trách nhiệm pháp lý.

| Công việc | Privacy/Legal bên kiểm soát | Support/DSAR Operations | Engineering/Data bên kiểm soát | Bên xử lý | Security/Vendor Management |
| --- | --- | --- | --- | --- | --- |
| Chọn điều kiện/ngoại lệ và căn cứ đánh giá quyền | A/R | C | C | I/C khi cần | C |
| Tiếp nhận, theo dõi deadline và liên lạc chủ thể | A/C | R | I | I/C | I |
| Xác minh người yêu cầu và thẩm quyền | A/C | R | C | I theo phạm vi | C |
| Định vị dữ liệu và xây danh sách nơi nhận | A/C | C | R | R đối với hệ thống được giao | C |
| Gửi hướng dẫn chính thức tới processor | A | R | C | I | C |
| Thực thi tại hệ thống do processor vận hành | I/C | I | C | A/R trong phạm vi nhiệm vụ và hợp đồng | C |
| Điều phối subprocessor theo chuỗi đã cho phép | C | I | C | A/R | C |
| Kiểm tra bằng chứng và xử lý sai lệch | A | R | R | R cung cấp bằng chứng | R/C |
| Quyết định phản hồi cuối cho chủ thể | A | R | C | C theo phạm vi | C |
| Sửa DPA, runbook, SLA hoặc offboarding | A/C | C | C | C | R/A nội bộ |

**Không nên hiểu “A/R bên xử lý” là bên xử lý tự quyết ngoại lệ pháp lý**. A ở đây là trách nhiệm **đối với phần triển khai mà bên xử lý được giao**, không phải quyền quyết định mục đích hoặc quyền của chủ thể thay controller.

### Quy tắc phê duyệt

Những quyết định về phạm vi quyền, căn cứ tiếp tục lưu, nghĩa vụ thông tin, từ chối hoặc giới hạn yêu cầu phải có **đầu mối được phân quyền**. Processor cần biết người có quyền ra chỉ dẫn và cách từ chối/chuyển thẩm định hướng dẫn mâu thuẫn, ngoài hợp đồng hoặc có dấu hiệu trái luật.

## 5. Chuẩn bị trước khi yêu cầu đầu tiên xuất hiện

Nếu đợi đến khi người dùng gửi yêu cầu mới hỏi “dữ liệu nằm ở nhà cung cấp nào?”, tổ chức có thể đã không còn đủ thời gian xử lý. Một số thông tin cần chuẩn bị ngay khi lựa chọn và tích hợp vendor.

### 5.1. Hồ sơ bên xử lý gắn với data inventory

| Trường cần quản lý | Ý nghĩa |
| --- | --- |
| Vendor/processor ID | Mã ổn định, tên pháp nhân, đầu mối kỹ thuật và pháp lý |
| Vai trò theo activity | Processor, subprocessor, controller độc lập hoặc vai trò khác được xác minh |
| Controller/contract owner | Ai có quyền gửi chỉ dẫn và ai phụ trách hợp đồng |
| Purpose và dataset IDs | Mục đích nào, nhóm dữ liệu nào, chủ thể nào được xử lý |
| Data flows | Nguồn → processor → subprocessor, API, export, vùng lưu nếu liên quan |
| DPA và điều kiện hỗ trợ quyền | Dịch vụ hỗ trợ quyền gì, phạm vi, trách nhiệm, ngoại lệ và kiểm toán |
| Data locator | Cách tìm dữ liệu ở vendor mà không phát tán định danh thô không cần thiết |
| DSR contact/API | Endpoint, phương thức xác thực, kênh hỗ trợ, kênh khẩn |
| SLA nội bộ và escalation | Mốc phản hồi, xử lý, xác minh, retry, lỗi và đầu mối thay thế |
| Retention và deletion behavior | Kho chính, cache, log, backup, bản sao và điều kiện khi hợp đồng kết thúc |
| Evidence and audit | Loại xác nhận vendor có thể cung cấp, cách đối chiếu và quyền truy cập |
| Subprocessors | Danh sách, phạm vi, cách thông báo thay đổi và trách nhiệm truyền tiếp |
| Security constraints | Mã hóa, quyền, xác thực, phân vùng khách hàng, log và xử lý sự cố |
| Coverage / blind spots | Việc có thể làm qua API, cần support thủ công hoặc chưa kiểm chứng |

**Không cần tạo một bản sao dữ liệu cá nhân trong catalog.** Lưu metadata và đường dẫn đến hồ sơ bảo mật; chỉ truy cập bản ghi cụ thể khi có yêu cầu hợp lệ với phân quyền.

### 5.2. Câu hỏi mua sắm và thẩm định vendor

Trước ký hợp đồng/tích hợp, hỏi:

1. Vendor có API hoặc portal cho yêu cầu truy cập, sửa, xóa và hạn chế không?
2. Có thể tra dữ liệu theo **ID của bên kiểm soát**, hay phải cung cấp email/số điện thoại thô?
3. Khi xóa, dữ liệu ở kho chính, replica, search, cache, log và backup được xử lý ra sao?
4. Vendor có cho phép trả về dữ liệu ở định dạng hữu ích và bảo mật, không kèm dữ liệu người khác?
5. Vendor dùng những subprocessor nào, ở đâu, theo điều kiện gì và thay đổi được thông báo thế nào?
6. Ai được phép gửi request, có xác thực ký/mTLS/OAuth và cơ chế hạn chế phạm vi không?
7. Thời gian phản hồi và hoàn tất có phù hợp thời hạn mà controller phải đáp ứng không?
8. Vendor cung cấp những bằng chứng nào: ticket ID, kết quả per-record, báo lỗi, xác nhận xóa, báo cáo kiểm tra?
9. Có quy trình xử lý tranh chấp về luật chuyên ngành, legal hold hoặc nghĩa vụ giữ riêng không?
10. Khi chấm dứt dịch vụ, dữ liệu được trả lại/xóa ra sao và có thể xác minh không?

Một câu “chúng tôi tuân thủ GDPR” trong hồ sơ marketing **không phải câu trả lời đủ** cho các câu hỏi này.

## 6. Quy trình mười bước phối hợp khi chủ thể gửi yêu cầu

### Bước 1 — Tiếp nhận yêu cầu tại kênh được công bố

Tạo case ID, ghi thời điểm nhận, kênh và loại quyền người dùng muốn thực hiện. Tránh buộc người nhận hàng, người trong hồ sơ hỗ trợ hoặc chủ thể không có tài khoản phải đăng nhập bằng tài khoản mà họ không sở hữu.

**Đầu ra:** Case ở trạng thái RECEIVED, đầu mối DSAR Operations và danh sách việc cần xác minh.

### Bước 2 — Xác minh danh tính và quyền đại diện tương xứng

Xác minh trước khi cung cấp dữ liệu hoặc thực hiện hành động không thể đảo ngược, bằng phương pháp phù hợp với rủi ro. Đừng thu ảnh giấy tờ tùy thân đầy đủ chỉ vì vendor “thường làm vậy” nếu có phương án ít dữ liệu hơn. Nếu request liên quan người được đại diện, xác định phạm vi thẩm quyền theo luật áp dụng.

**Đầu ra:** Kết luận xác minh, bằng chứng tối thiểu được bảo vệ; không gửi toàn bộ hồ sơ xác minh cho mọi processor.

### Bước 3 — Legal/Privacy xác định loại quyền, điều kiện và chế độ

Yêu cầu “Không muốn nhận quảng cáo” có thể liên quan lựa chọn, phản đối, rút đồng ý hoặc xóa dữ liệu phục vụ tiếp thị; không tự coi là một lệnh xóa toàn bộ. Phân loại yêu cầu theo mục đích, quyền áp dụng, ngoại lệ và thời hạn theo chế độ pháp lý.

**Đầu ra:** Quyết định phạm vi yêu cầu, điều kiện, hạn phản hồi và điểm cần rà soát.

### Bước 4 — Data/Engineering tìm những bên đang xử lý dữ liệu liên quan

Từ inventory, data map và lineage, liệt kê kho chính, SaaS, nhà cung cấp, dữ liệu dẫn xuất, file xuất, pipeline, backup và subprocessor đã biết. Với mỗi bên, đánh giá dữ liệu **thực sự** đã tới đó hay chỉ được dự kiến sẽ tới.

**Đầu ra:** Bản kê vendor + dataset + mục đích + role + loại tác vụ.

### Bước 5 — Chia yêu cầu thành chỉ dẫn riêng cho từng bên

Gửi một request **đã xác thực, đủ thông tin nhưng tối thiểu**: case reference, subject/vendor reference, operation, scope, purpose, data category, căn cứ quyết định phù hợp, thời hạn nội bộ, kênh trả kết quả và cách escalation. Không đưa toàn bộ lịch sử giao dịch vào lệnh xóa nếu vendor chỉ cần contact ID.

**Đầu ra:** Instruction ID, request envelope và bằng chứng gửi.

### Bước 6 — Processor nhận và kiểm tra tính hợp lệ của chỉ dẫn

Bên xử lý xác minh kênh/controller được phép đưa chỉ dẫn, customer/tenant, subject mapping, hoạt động trong phạm vi hợp đồng, rủi ro với người khác và điều kiện kỹ thuật. Nếu chỉ dẫn không rõ hoặc có dấu hiệu ngoài thẩm quyền, processor phải thông báo/chuyển xử lý theo hợp đồng và luật, **không tự suy diễn rồi thực hiện rộng hơn**.

**Đầu ra:** ACK có mã ticket, thời điểm và trạng thái Accepted/Needs Clarification/Rejected with reason.

### Bước 7 — Processor điều phối bên xử lý phụ và thực thi

Processor thực hiện ở hệ thống mình kiểm soát, gửi chỉ dẫn phù hợp cho subprocessor được cho phép và theo dõi trạng thái từng nơi. Nếu dữ liệu ở một thành phần do bên thứ ba làm controller độc lập, cần quy trình trách nhiệm riêng, không giả định subprocessor.

**Đầu ra:** Per-system/per-subprocessor outcomes, danh sách phần đã thực hiện, ngoại lệ và lỗi.

### Bước 8 — Đối chiếu bằng chứng và các phần còn mở

Controller hoặc đầu mối có trách nhiệm kiểm tra kết quả vendor có đủ phạm vi chưa. API trả 200 hoặc “ticket closed” có thể chỉ xác nhận đã nhận. Cần phân biệt **queued, accepted, executed, verified**; đối chiếu dữ liệu đã xuất, bản sao và hành vi xử lý tiếp sau yêu cầu.

**Đầu ra:** Bảng tiến độ với bằng chứng; những phần chưa rõ có owner và deadline.

### Bước 9 — Giải quyết ngoại lệ, lỗi và deadline

Nếu vendor không tìm thấy dữ liệu, gặp lỗi hoặc viện dẫn nghĩa vụ lưu, cần phân loại và kiểm tra. Không tự đóng case; xác minh điều khoản nếu có lý do pháp lý, kênh hỗ trợ thay thế nếu API lỗi, và biện pháp hạn chế xử lý trong lúc chờ nếu phù hợp. Nếu nguy cơ ảnh hưởng đến hạn phản hồi, báo escalation sớm.

**Đầu ra:** Quyết định xử lý điểm mở và kế hoạch hợp lệ, không “gia hạn” tùy tiện.

### Bước 10 — Phản hồi chủ thể và cải tiến

Tổng hợp kết quả theo **phạm vi thực sự đã xác minh**, thông tin về phần được thực hiện hoặc lý do hợp lệ chưa thực hiện; bảo vệ dữ liệu của chủ thể khác và thông tin bí mật. Sau đó cập nhật vendor inventory, hợp đồng, test case hoặc kiểm soát nếu phát hiện điểm mù.

**Đầu ra:** Phản hồi đúng thực tế, hồ sơ quyết định và bằng chứng tối thiểu.

### Sơ đồ phối hợp

~~~mermaid
flowchart TD
    A["Chủ thể gửi yêu cầu"] --> B["Support / DSAR intake"]
    B --> C["Xác minh người yêu cầu<br/>và Privacy/Legal review"]
    C --> D["Data inventory + data map<br/>xác định các bên liên quan"]
    D --> E["Hướng dẫn có xác thực<br/>và scope tối thiểu"]
    E --> P1["Processor A"]
    E --> P2["Processor B"]
    P1 --> S["Subprocessor<br/>được cho phép"]
    P1 --> V["ACK / Execute / Verify"]
    S --> V
    P2 --> V
    V --> F{"Bằng chứng đủ<br/>phạm vi được duyệt?"}
    F -->|"Không"| G["Điều tra, retry, escalation<br/>hoặc xử lý ngoại lệ"]
    G --> V
    F -->|"Có"| H["Tổng hợp phản hồi,<br/>lưu dấu vết tối thiểu"]
    H --> A
~~~

## 7. Khi bên xử lý nhận yêu cầu trực tiếp từ chủ thể

Nhiều người dùng gửi thẳng yêu cầu vào trang hỗ trợ của nhà cung cấp email hoặc dịch vụ lưu trữ, dù dữ liệu đó được vendor xử lý thay mặt một doanh nghiệp khác. Nếu vendor tự động xóa hoặc cung cấp dữ liệu mà không xác định đúng vai trò, có thể gây mất dữ liệu, tiết lộ chéo khách hàng hoặc vi phạm hợp đồng.

### Quy trình tiếp nhận trực tiếp

1. **Phân loại hoạt động:** Vendor đang giữ dữ liệu với tư cách processor của controller nào, hay là controller độc lập đối với dữ liệu này?
2. **Không tiết lộ thông tin tenant:** Không xác nhận người đó có hồ sơ tại khách hàng X nếu chưa đủ điều kiện pháp lý và xác minh.
3. **Chuyển yêu cầu theo kênh thích hợp:** Trong quan hệ processor, thông báo cho controller và hỗ trợ theo DPA/chỉ dẫn; không tự lấy quyền quyết định cuối về phạm vi xóa.
4. **Bảo vệ deadline:** Chuyển sớm theo SLA nội bộ để controller còn đủ thời gian đánh giá, không đợi đến cuối thời hạn hợp đồng.
5. **Phân biệt quyền liên quan dữ liệu riêng của vendor:** Nếu vendor có hoạt động với tư cách controller độc lập, phải có quy trình quyền riêng cho phần đó.
6. **Ghi tối thiểu:** Case ID, nguồn, thời điểm, controller contact, trạng thái chuyển tiếp; không tự tạo thêm bản sao nội dung nhạy cảm ngoài nhu cầu.

### Bảng quyết định ngắn

| Yêu cầu nhận tại vendor | Tình huống | Bước hợp lý |
| --- | --- | --- |
| “Xóa email tôi khỏi danh sách gửi tin của công ty X” | Vendor gửi thư theo chỉ dẫn X | Tiếp nhận an toàn, xác định tenant, chuyển controller hoặc xử lý theo chỉ dẫn đã được phê duyệt. |
| “Cho tôi xem dữ liệu công ty X giữ về tôi” | Vendor không quyết mục đích của X | Không tự xuất toàn bộ; phối hợp X để xác minh và thực hiện. |
| “Xóa hóa đơn mua dịch vụ trực tiếp từ vendor” | Vendor có thể là controller của chính giao dịch đó | Kích hoạt quy trình của vendor với căn cứ/ngoại lệ riêng. |
| “Xóa mọi nội dung trên nhiều tài khoản doanh nghiệp” | Dữ liệu có thể thuộc nhiều controller | Không hợp nhất/trả dữ liệu chéo tenant; phân loại và chuyển đúng đầu mối. |

## 8. Phân loại loại quyền để giao đúng việc cho bên xử lý

Một lệnh chung “handleDSR” thường quá mơ hồ. Mỗi quyền có yêu cầu kỹ thuật, dữ liệu và ngoại lệ khác nhau, phụ thuộc khung luật.

| Loại yêu cầu | Công việc processor có thể được giao | Cần tránh |
| --- | --- | --- |
| **Truy cập/thông tin dữ liệu** | Tìm và xuất thông tin thuộc phạm vi controller, trong định dạng được duyệt | Trả dữ liệu của người khác hoặc metadata bí mật vượt quyền. |
| **Sửa dữ liệu không chính xác** | Cập nhật bản ghi đúng nguồn, index, bản sao, cơ chế đồng bộ | Sửa một bản sao rồi đêm sau bị nguồn cũ ghi đè. |
| **Xóa/hủy** | Xóa đúng bản ghi, dữ liệu dẫn xuất, cache và xử lý downstream khi có chỉ dẫn hợp lệ | Xóa cả hồ sơ có nghĩa vụ giữ hoặc ghi “done” khi mới enqueue. |
| **Hạn chế xử lý** | Gắn trạng thái/hạn chế đối với một hoạt động hoặc dữ liệu cụ thể; chặn job phù hợp | Xóa nhầm hoặc tiếp tục dùng dữ liệu cho mục đích bị hạn chế. |
| **Phản đối xử lý** | Dừng/chặn loại hoạt động được xác định sau đánh giá, điều chỉnh quyền | Xem phản đối là xóa mọi dữ liệu bất chấp căn cứ khác. |
| **Rút lại đồng ý** | Đồng bộ trạng thái mới, chặn tác vụ dựa trên consent bị rút | Coi withdrawal như yêu cầu xóa toàn bộ tài khoản hoặc tự dùng consent cũ. |
| **Di chuyển/cung cấp dữ liệu theo định dạng** | Chuẩn bị bản xuất cấu trúc ở phạm vi quyền và điều kiện áp dụng | Trả bản dump chứa thông tin nhân viên, khách khác hoặc token. |
| **Yêu cầu liên quan quyết định tự động** | Tìm dữ liệu đầu vào, model/version, kết quả và dấu vết phù hợp | Tự kết luận mọi người đều có quyền nhận toàn bộ mã nguồn/mô hình. |

**Khi yêu cầu thực tế không thuộc một quyền phổ biến hoặc có tình huống ngành đặc biệt**, phải ghi loại yêu cầu theo luật áp dụng và thiết kế công việc tương ứng, thay vì ép vào enum rồi tự phán đoán.

### Ví dụ: sửa email ở CRM

Controller xác nhận email người dùng đã thay đổi. CRM processor có thể cần cập nhật contact record, index tìm kiếm và job email gửi trong tương lai. Nếu hệ thống ERP vẫn gửi email cũ sang CRM mỗi đêm, yêu cầu sửa sẽ không bền vững. Data lineage giúp xác định **nguồn sự thật** và chiều đồng bộ, không chỉ cập nhật màn hình CRM.

## 9. Giao thức trao đổi: tối thiểu, có xác thực, không lộ dữ liệu thừa

Một yêu cầu gửi vendor cần đủ thông tin để thi hành nhưng không biến hệ thống điều phối thành kho chứa tài liệu nhân thân hoặc dữ liệu khách thô.

### 9.1. Trường đề xuất

| Trường | Mục đích |
| --- | --- |
| instruction_id | Khóa idempotency và tham chiếu giữa hai bên |
| controller_ref / tenant_ref | Biết ai có quyền chỉ dẫn theo hợp đồng |
| case_ref | Liên kết tới hồ sơ quyền được quản lý; tránh chứa tên thật |
| operation | ERASE, ACCESS_EXPORT, RECTIFY, RESTRICT, WITHDRAWAL_SYNC... |
| subject_locator | ID/khóa tương quan do vendor biết, tránh email thô nếu có thể |
| dataset_scope / purpose_scope | Giới hạn dữ liệu và hoạt động áp dụng |
| authorization_reference | Xác minh rằng yêu cầu đã được đánh giá và phê duyệt theo quy trình |
| requested_action / constraints | Trường, nơi lưu, loại bản sao, ngoại lệ, bảo vệ dữ liệu bên thứ ba |
| deadline / priority | SLA nội bộ và cảnh báo, không tự thay thế hạn pháp luật |
| response_channel | Endpoint và cơ chế xác thực cho ACK, tiến độ, kết quả |
| evidence_requirements | Trạng thái và loại bằng chứng tối thiểu cần trả |
| policy_version | Phát hiện thay đổi phạm vi hoặc lệnh cũ đã bị thay thế |

### 9.2. Ví dụ JSON giả lập

~~~json
{
  "instruction_id": "instr-example-0042",
  "case_ref": "DSAR-example-024",
  "controller_ref": "shop-example",
  "tenant_ref": "tenant-demo",
  "operation": "ERASE",
  "subject_locator": {
    "type": "vendor_contact_ref",
    "value": "contact-demo-123"
  },
  "purpose_scope": ["P-NEWSLETTER"],
  "dataset_scope": ["DS-MAILING-CONTACTS"],
  "authorized_by_role": "privacy-operations",
  "authorization_reference": "review-example-8",
  "policy_version": 3,
  "requested_at": "2026-11-30T08:00:00+07:00",
  "internal_due_at": "2026-12-03T08:00:00+07:00",
  "response_channel_ref": "verified-dsar-webhook",
  "requested_evidence": ["per_dataset_status", "executed_at", "exceptions"]
}
~~~

Ngày và ID trong ví dụ **chỉ là dữ liệu mô phỏng**. Không suy ra 03/12 là hạn pháp luật; giá trị chỉ minh họa SLA nội bộ. Hệ thống thật phải kiểm tra căn cứ yêu cầu, quyền đại diện, nơi xử lý và tính nhất quán với DPA.

### 9.3. Bảo vệ kênh trao đổi

- Xác thực cả hai phía và giới hạn tenant, API key hoặc credential theo phạm vi nhỏ nhất.
- Dùng kênh truyền được phê duyệt, kiểm soát replay, ký yêu cầu/webhook hoặc biện pháp tương đương theo kiến trúc.
- Có request ID, phiên bản, timestamp, TTL khi phù hợp và ràng buộc operation/subject.
- Không gửi toàn bộ export qua email thường nếu không có bảo vệ phù hợp.
- Che giá trị dữ liệu cá nhân trong log; audit metadata vẫn cần quyền và retention.
- Có cơ chế kiểm tra callback giả mạo và sai tenant; không tự tin webhook “completed” từ nguồn chưa xác thực.

## 10. Thời hạn: một đồng hồ pháp lý, nhiều đồng hồ vận hành

Controller phải hiểu thời điểm bắt đầu và hạn xử lý theo quy định áp dụng. Processor cần các **mốc nội bộ ngắn hơn** để controller còn thời gian hợp nhất bằng chứng, review ngoại lệ và phản hồi. Không để deadline của vendor quyết định trái với thời hạn pháp luật.

| Loại mốc | Ai theo dõi | Ví dụ hành động |
| --- | --- | --- |
| Ngày tiếp nhận yêu cầu | DSAR Operations | Ghi mốc, kênh, tính hợp lệ theo thủ tục |
| Ngày hoàn thành xác minh | Controller | Xác định chủ thể/quyền đại diện, không thu thừa |
| Hạn thông tin/phản hồi ban đầu | Controller theo khung áp dụng | Xác nhận đã nhận và cung cấp thông tin thủ tục theo yêu cầu |
| Hạn gửi yêu cầu đến vendor | Operations | Phát instruction đủ scope càng sớm càng phù hợp |
| SLA ACK của vendor | Vendor Management/processor | Xác nhận đã nhận, phạm vi hỗ trợ hoặc câu hỏi cần bổ sung |
| SLA thực thi tại vendor | Processor | Chạy công việc, báo lỗi, các ngoại lệ |
| Hạn xác minh kết quả | Controller + vendor | Đối chiếu dữ liệu còn tồn tại, subprocessor và yêu cầu còn mở |
| Hạn phản hồi/hoàn tất theo luật | Controller/bên có trách nhiệm theo luật áp dụng | Gửi phản hồi phù hợp, xem điều kiện gia hạn nếu hợp lệ |
| Mốc xử lý dữ liệu ở backup | Owner vận hành | Theo retention, restore guard và quy tắc thông tin phù hợp |

### Một kế hoạch thời gian mang tính minh họa

Giả sử quy trình có deadline nội bộ do tổ chức tự đặt là T+10 ngày để tổng hợp:

- T+0: Tiếp nhận, gắn chủ sở hữu, xác minh tình trạng và áp dụng mốc pháp luật thực tế.
- T+1: Xác định phạm vi, tìm vendor, gửi instruction đã phê duyệt.
- T+2: Vendor ACK hoặc hỏi làm rõ.
- T+5: Vendor thực thi và gửi trạng thái từng hệ thống.
- T+7: Controller đối chiếu, xử lý lỗi và yêu cầu bổ sung.
- T+10: Phản hồi nội bộ đã có kết quả hoặc escalation theo quy trình.

**Đây không phải SLA khuyến nghị cho mọi trường hợp**. Nếu luật yêu cầu sớm hơn hoặc quy trình có nhiều bên/loại dữ liệu đặc thù, phải thiết kế phù hợp. Thời hạn nội bộ cần có **buffer** cho ngày nghỉ, vùng giờ, sự cố, yêu cầu liên quan bên thứ ba và gia hạn chỉ khi pháp luật cho phép.

### Đừng tự “dừng đồng hồ”

Không tự coi việc chuyển ticket sang vendor, yêu cầu thêm tài liệu bất kỳ hoặc đổi trạng thái “Waiting” là lý do đương nhiên tạm dừng/gia hạn hạn pháp luật. Case manager phải ghi điều kiện và người xác minh căn cứ tính thời hạn, cùng bằng chứng đã thông báo khi cần.

## 11. Trạng thái phối hợp và tính idempotent

Một trạng thái “DONE” duy nhất quá thô. Có thể quản lý song song **case của controller** và **instruction của từng vendor**.

| Trạng thái instruction | Ý nghĩa |
| --- | --- |
| CREATED | Đã chuẩn bị nhưng chưa gửi |
| SENT | Đã gửi qua kênh được phê duyệt, chưa chắc vendor đã nhận |
| ACKNOWLEDGED | Vendor xác nhận nhận, xác định phạm vi sơ bộ |
| NEEDS_CLARIFICATION | Thiếu subject locator hoặc phạm vi chưa rõ |
| ACCEPTED | Vendor xác nhận có thể thực thi theo chỉ dẫn |
| IN_PROGRESS | Đang xử lý tại một hoặc nhiều thành phần |
| PARTIALLY_COMPLETED | Một phần xong, phần khác chưa xong/lỗi/ngoại lệ |
| EXECUTED | Vendor báo đã thực thi công việc |
| VERIFIED | Kết quả được đối chiếu đủ theo tiêu chí của phạm vi |
| REJECTED_WITH_REASON | Chỉ dẫn bị từ chối, có lý do và đường xử lý |
| ESCALATED | Cần đầu mối pháp lý/kỹ thuật/quản lý hợp đồng |
| CLOSED | Instruction hoàn tất theo quyết định được ghi; không thay thế đóng case quyền |

### Vì sao cần idempotency?

Webhook lỗi, client retry, message queue lặp và hệ thống vùng khác cập nhật muộn. Một chỉ dẫn có thể được nhận **nhiều lần**; processor phải không xóa nhầm đối tượng khác hoặc tạo kết quả mâu thuẫn. Sử dụng **instruction ID**, version và subject scope đã xác minh để bảo đảm chạy lại không làm sai trạng thái.

### Sự kiện không được ghi đè nhau trái thứ tự

Ví dụ instruction version 4 yêu cầu ngừng gửi bản tin, nhưng bản ghi cũ version 3 vẫn nói được gửi. Khi version 3 đến muộn, consumer không được khôi phục xử lý đã bị hạn chế. Có thể dùng kiểm tra phiên bản, transaction, sự kiện có thứ tự hoặc cơ chế tương đương phù hợp hệ thống.

### Một phản hồi “đã nhận” không phải “đã xóa”

Tách ba bằng chứng:

1. **Delivery/ACK evidence:** Thông điệp tới đúng processor và đã được tiếp nhận.
2. **Execution evidence:** Tác vụ cụ thể đã chạy, báo thành công/thất bại theo nơi lưu.
3. **Verification evidence:** Hệ thống còn dữ liệu hay không, liệu có bản sao/nguồn tạo lại và các điểm mở đã được xử lý phù hợp.

## 12. Điều phối bằng workflow: giả mã kỹ thuật

Đoạn code giả lập sau nhấn mạnh **quyền quyết định, phạm vi, idempotency và phân biệt kết quả thực thi với kết quả xác minh**; không phải mã production.

~~~typescript
type RightsAction =
  | "ACCESS_EXPORT"
  | "RECTIFY"
  | "ERASE"
  | "RESTRICT"
  | "WITHDRAWAL_SYNC";

type VendorInstruction = {
  instructionId: string;
  controllerId: string;
  vendorId: string;
  subjectRef: string;
  purposeIds: string[];
  datasetIds: string[];
  operation: RightsAction;
  policyVersion: number;
  decisionRef: string;
};

async function dispatchApprovedInstruction(item: VendorInstruction) {
  const decision = await loadVerifiedPrivacyDecision(item.decisionRef);
  if (!decision || !decision.permits(item)) {
    return { status: "REVIEW_REQUIRED" };
  }

  const contract = await loadActiveVendorContract(item.vendorId);
  if (!contract || !contract.covers(item)) {
    return { status: "ESCALATE_VENDOR_SCOPE" };
  }

  // Chặn gửi nhầm tenant/subject, giữ idempotency khi retry.
  const existing = await findInstruction(item.instructionId);
  if (existing && existing.policyVersion > item.policyVersion) {
    return { status: "STALE_INSTRUCTION_REJECTED" };
  }

  const response = await sendViaApprovedVendorChannel(item, {
    idempotencyKey: item.instructionId
  });

  await recordMinimalAudit({
    instructionId: item.instructionId,
    vendorId: item.vendorId,
    operation: item.operation,
    status: response.status
  });

  // Không coi accepted hoặc HTTP 200 là đã hoàn thành quyền.
  return { status: "AWAITING_EXECUTION_AND_VERIFICATION" };
}
~~~

**Không chạy mã minh họa trực tiếp:** Chưa có cơ chế xác thực hai phía, mapping chủ thể, phân quyền theo tenant, chống replay, hệ thống retry/outbox, chứng cứ chữ ký, kiểm soát phiên bản callback, logic ngoại lệ pháp lý hay quản lý dữ liệu nhạy cảm. Một hệ thống thực phải được Security, Privacy/Legal và Engineering review trước khi sử dụng.

### Event-driven hay API đồng bộ?

**API đồng bộ** có thể hợp với thao tác nhỏ có kết quả tức thời, nhưng không thay yêu cầu kiểm tra bản sao và hệ thống phụ. **Event-driven workflow** phù hợp chuỗi tác vụ dài và nhiều bên, nhưng cần correlation ID, trạng thái, idempotency, retry, dead-letter và cơ chế xác nhận không xử lý trùng ngoài phạm vi.

Không đưa dữ liệu cá nhân thô vào message queue chỉ vì tiện theo dõi; tham chiếu có kiểm soát thường phù hợp hơn khi có hệ thống tra cứu an toàn.

## 13. Bên xử lý phụ: trách nhiệm không dừng ở vendor cấp một

Giả sử công ty dùng nhà cung cấp gửi email **A**; A sử dụng dịch vụ lưu trữ **B** và dịch vụ phân tích gửi thư **C**. Yêu cầu xóa contact ở A **chưa chắc** đồng nghĩa B và C đã xử lý các bản sao liên quan.

~~~mermaid
flowchart LR
    U["Chủ thể dữ liệu"] --> C["Controller / DSAR team"]
    C --> A["Processor A:<br/>Email platform"]
    A --> B["Subprocessor B:<br/>Storage"]
    A --> D["Subprocessor C:<br/>Delivery analytics"]
    B --> A
    D --> A
    A --> R["Bằng chứng +<br/>ngoại lệ + trạng thái"]
    R --> C
    C --> U
~~~

### Những điều phải ghi trong chain

- **Ai được phép thuê subprocessor:** cơ chế chấp thuận/thông báo theo luật và DPA.
- **Đối tượng và dữ liệu nào đi tiếp:** field set, purpose, nơi lưu và thời hạn.
- **Đầu mối chuyển instruction:** controller chỉ dẫn A, A có nghĩa vụ phối hợp B/C trong phạm vi hợp đồng; không phát lệnh tùy tiện tới một bên chưa có quan hệ/thẩm quyền.
- **Cách nhận bằng chứng:** A tổng hợp theo từng nơi, nêu kết quả, giới hạn và ngoại lệ; controller có quyền kiểm tra theo thỏa thuận/quy định áp dụng.
- **Khi subprocessor thay đổi:** cập nhật bản đồ luồng, phạm vi quyền, nơi dữ liệu còn lưu và tài liệu minh bạch nếu cần.

### Trường hợp processor sử dụng bên xử lý phụ không được duyệt

Không xử lý bằng cách chỉ cập nhật danh sách vendor cho “khớp thực tế”. Cần xem xét **vi phạm quy trình/hợp đồng, rủi ro với chủ thể, dữ liệu đã chia sẻ và biện pháp ngăn/khắc phục**, cùng nghĩa vụ liên quan dưới luật áp dụng. Privacy/Legal, Security và Vendor Management phối hợp điều tra.

## 14. Quyền truy cập: thu dữ liệu từ vendor để phản hồi chủ thể

Một người yêu cầu xem dữ liệu của mình. Nhà cung cấp CRM có thể trả về contact, lịch sử giao tiếp, segment và dấu vết xử lý. Không thể tải toàn bộ database của tenant rồi gửi nguyên file cho người dùng.

### Quy trình tiếp cận có kiểm soát

1. Controller xác minh người yêu cầu và quyết định phạm vi quyền, điều kiện/ngoại lệ.
2. Data team xác định cách mapping ID của người đó tại CRM.
3. Processor chuẩn bị bản xuất giới hạn **đúng dataset và đúng người**, theo định dạng đã thỏa thuận.
4. Áp dụng lọc, đối chiếu với dữ liệu của người khác, tài liệu bí mật và yêu cầu bảo mật trước khi trả.
5. Controller tổng hợp dữ liệu từ nhiều nguồn và kiểm tra độ trùng, ngữ cảnh, tính chính xác.
6. Trả kết quả qua kênh xác thực/an toàn phù hợp, ghi bằng chứng tối thiểu.

### Kiểm tra chất lượng bản xuất

| Câu hỏi | Dấu hiệu lỗi |
| --- | --- |
| Đúng chủ thể không? | File có data của contact khác cùng email cũ hoặc cùng thiết bị. |
| Đủ phạm vi không? | Thiếu nhóm dữ liệu dẫn xuất mà controller đã đánh giá cần cung cấp. |
| Có thông tin người khác không? | Ticket có tên/điện thoại người mua hoặc nhân viên ngoài phạm vi. |
| Có dữ liệu bí mật không? | File chứa API key, token hoặc cấu hình hệ thống. |
| Có thể mở và hiểu không? | Export chỉ là mã nội bộ không có mô tả đủ dùng. |
| Có thể gửi an toàn không? | Link tải công khai không kiểm soát người nhận. |

**Bên xử lý trả dữ liệu để controller review không đồng nghĩa vendor tự phản hồi tất cả chủ thể**. Quy trình phân vai phải được quyết định trong DPA và theo luật áp dụng.

## 15. Quyền sửa: thay đổi phải bền vững xuyên nguồn và bản sao

Ví dụ khách đổi số điện thoại ở ứng dụng. Processor vận hành CRM và processor gửi SMS vẫn có số cũ. Nếu một job đồng bộ ngày mai lấy dữ liệu từ kho cũ, giá trị sai sẽ quay lại.

### Điều cần xác định

- **Nguồn sự thật (source of truth)** cho thuộc tính; ai có quyền sửa.
- **Hướng đồng bộ:** A → B → C, batch hay thời gian thực, thứ tự và xung đột.
- **Phiên bản dữ liệu và timestamp:** cập nhật mới không bị event cũ ghi đè.
- **Những nơi đã xuất dữ liệu:** có cần cập nhật, hạn chế hoặc thông tin cho bên nhận theo điều kiện áp dụng không?
- **Lịch sử thay đổi:** những dữ liệu cần giữ vì nghĩa vụ hoặc kiểm toán không bị chỉnh sai; phải có quyết định về cách ghi bổ sung phù hợp.
- **Bằng chứng xác minh:** đọc lại kho nguồn, CRM, công cụ gửi SMS và kiểm thử job ban đêm.

**Sửa nội dung một email/ticket chứa thông tin nhiều người** cần rà soát quyền của từng chủ thể; không tự sửa tài liệu pháp lý gốc khi cơ chế phù hợp là lập bản bổ sung/chỉnh lý theo quy định.

## 16. Quyền xóa, retention và bản sao lưu tại processor

Trong yêu cầu xóa, controller có thể phải gửi instruction tới một hoặc nhiều processor để xóa đúng dữ liệu. Nhưng **xóa tại vendor không nhất thiết là một API call có hiệu lực lập tức với mọi bản sao**.

### Ma trận vị trí cần kiểm tra

| Nơi dữ liệu | Ví dụ | Bằng chứng cần lấy từ processor |
| --- | --- | --- |
| Kho chính | Contact row, user profile | Xóa đã thực thi và có xác nhận đối chiếu |
| Replica/cache | Bản sao phục vụ truy vấn, cache gửi thư | Invalidation/replication status; kiểm tra tránh trả giá trị cũ |
| Search index | Chỉ mục tra cứu contact | Đã reindex hoặc xóa ID đúng phạm vi |
| Event/queue | Email job chưa gửi, dead-letter | Chặn hoạt động không còn được phép, tránh tái tạo |
| File export | CSV, dữ liệu tạm từ chiến dịch | Truy vết nơi lưu, owner, phạm vi xóa hoặc xử lý phù hợp |
| Analytics/derived data | Segment, thống kê cấp người | Xác định khả năng liên kết với cá nhân và phương án xử lý |
| Logs | Sự kiện chứa email hoặc metadata khác | Cần retention, giới hạn truy cập và điều kiện xử lý thích hợp |
| Backup/snapshot | Bản sao phục hồi | Chính sách vòng quay, kiểm soát restore, bảo vệ, cách tránh tái kích hoạt |
| Subprocessor | Storage/analytics bên thứ hai | Xác nhận phạm vi và kết quả qua chuỗi trách nhiệm |

### Backup không hỗ trợ xóa từng hàng

Vendor cần giải thích **cách lưu, thời hạn, quyền truy cập, liệu dữ liệu có được dùng ngoài khôi phục hay không, và điều gì xảy ra khi restore**. Một phương án có thể dùng deletion ledger tối thiểu để áp dụng lại quyết định xóa/hạn chế trước khi đưa dữ liệu phục hồi vào xử lý mới. Điều này không tự chứng minh mọi yêu cầu đáp ứng luật; Legal/Privacy phải đánh giá theo chế độ áp dụng.

### Nghĩa vụ giữ độc lập của vendor

Nếu processor hoặc một bên nhận có nghĩa vụ pháp lý riêng đối với dữ liệu nhất định, cần xem **vai trò pháp lý của hoạt động lưu đó**, điều khoản, dữ liệu tối thiểu và giới hạn sử dụng. Không để một lời giải thích “chúng tôi cần giữ vì compliance” chung chung làm cơ sở từ chối toàn bộ instruction.

## 17. Hạn chế xử lý, phản đối và rút lại đồng ý ở hệ thống bên ngoài

Không phải yêu cầu nào cũng là lệnh xóa.

### 17.1. Hạn chế xử lý

Có thể cần chặn một số hoạt động trong khi dữ liệu vẫn còn vì căn cứ được xác minh. Ví dụ một contact không được dùng cho quảng cáo nhưng thông tin giao dịch cần tiếp tục tồn tại trong phạm vi hợp lệ. Processor có thể cần **status theo purpose**, chính sách API và kiểm tra consumer; một thuộc tính “is_deleted=false” không đủ thể hiện phạm vi.

### 17.2. Phản đối xử lý

Quyền và hệ quả phụ thuộc cơ sở xử lý và tình huống. Khi controller kết luận cần dừng một mục đích, chỉ dẫn phải thể hiện **đúng hoạt động bị dừng**; không để vendor tự chuyển cùng hoạt động sang một căn cứ khác để tiếp tục.

### 17.3. Rút lại đồng ý

Nếu một hoạt động dựa trên consent, sự kiện withdrawal cần tới những nơi có thể tiếp tục chạy SDK, gửi thư, tạo segment, chấm điểm hoặc chia sẻ. Một hệ thống ghi “WITHDRAWN” tại controller không có nghĩa vendor đã cập nhật. Cần:

1. Tăng version hoặc ghi event có thứ tự.
2. Chặn tác vụ mới ở nơi thực thi.
3. Gửi yêu cầu cập nhật phạm vi tới processor và subprocessor liên quan.
4. Xác minh trạng thái bên nhận, xử lý retry và lỗi.
5. Rà soát dữ liệu đã xử lý trước đó, retention và quyền xóa khi điều kiện áp dụng.

**Rút lại đồng ý không tự động xóa mọi dữ liệu còn có cơ sở hợp lệ khác**, nhưng cũng không cho phép tiếp tục dùng dữ liệu cho mục đích đã bị rút lại.

## 18. Người không có tài khoản, dữ liệu nhiều người và yêu cầu đại diện

### 18.1. Người nhận hàng không có tài khoản

Một người nhận được đơn hàng từ người mua khác. Dữ liệu số điện thoại của họ nằm ở CRM, nền tảng giao vận và hệ thống thông báo. Họ liên hệ yêu cầu xóa số điện thoại sau khi giao.

Không được từ chối chỉ vì họ không có tài khoản người mua. Controller phải xác minh **liên hệ giữa người yêu cầu với dữ liệu** bằng cách tương xứng, đánh giá dữ liệu phải giữ và phân biệt các mục đích. Vendor có thể định vị bằng **order recipient reference** do controller cung cấp sau xác minh, tránh gửi nguyên dữ liệu đơn hàng có thông tin người mua.

### 18.2. Một ticket có dữ liệu của nhiều người

Người mua, người nhận và nhân viên hỗ trợ có thể cùng xuất hiện trong ticket. Khi một người yêu cầu truy cập/xóa/sửa, processor không nên đơn giản xuất hoặc xóa toàn bộ ticket. Cần xác định **phần liên quan, quyền và ngoại lệ**; có thể che thông tin, tách nội dung hoặc áp dụng biện pháp khác theo quyết định hợp lệ.

### 18.3. Người đại diện và dữ liệu trẻ em

Trước khi thực hiện yêu cầu từ phụ huynh/người giám hộ, cần xác minh thẩm quyền và phạm vi theo luật áp dụng. Processor không tự kết luận người có quyền quản lý tài khoản là người có quyền xem/xóa mọi dữ liệu của chủ thể khác. Tài liệu xác minh đại diện là dữ liệu có thể nhạy cảm; chỉ chia sẻ mức tối thiểu cần thiết.

### 18.4. Nhầm danh tính khi mapping

Email có thể thay đổi, được tái sử dụng hoặc trùng trong các hệ thống khác nhau. Một contact ID có thể liên kết nhiều địa chỉ; một tài khoản gia đình có nhiều chủ thể. Mapping thiếu kiểm soát có thể dẫn đến **xóa hoặc xuất dữ liệu nhầm người**. Với thao tác không thể đảo ngược hoặc phạm vi lớn, áp dụng kiểm tra bổ sung, dry-run và sự phê duyệt phù hợp rủi ro.

## 19. Tình huống xuyên suốt: yêu cầu xóa dữ liệu marketing tại sàn bán hàng

### 19.1. Bối cảnh

Sàn thương mại điện tử có:

- **CRM nội bộ:** lưu hồ sơ marketing, lựa chọn liên lạc.
- **Processor A — nhà cung cấp email:** lưu contact list và lịch sử chiến dịch trong phạm vi dịch vụ.
- **Processor B — nền tảng phân tích:** nhận sự kiện truy cập, tạo segment nếu được phép.
- **Subprocessor A1:** lưu thông tin giao nhận email cho A.
- **Đối tác vận chuyển C:** có thể có vai trò và nghĩa vụ độc lập theo hoạt động, cần xác minh.
- **Kho chứng từ:** lưu thông tin thuộc nghĩa vụ được đánh giá riêng.

Khách hàng Lan yêu cầu: “Dừng sử dụng thông tin của tôi để quảng cáo và xóa các hồ sơ tiếp thị không còn cần thiết”. Lan vẫn có một đơn hàng đang được vận chuyển.

### 19.2. Phân biệt mục đích

| Purpose | Xử lý đang diễn ra | Điều phải đánh giá |
| --- | --- | --- |
| P-AD | Gửi quảng cáo hoặc chia sẻ nhóm khách hàng | Điều kiện tiếp tục xử lý, lựa chọn của Lan, xóa/hạn chế, bên nhận |
| P-NEWS | Gửi bản tin khuyến mại | Lựa chọn, suppression logic, danh sách ở email vendor |
| P-ORDER | Thực hiện đơn hàng đang giao | Phạm vi dữ liệu cần thiết để giao dịch tiếp tục hợp lệ |
| P-INVOICE | Lập/lưu chứng từ khi có nghĩa vụ | Nguồn luật, dữ liệu phải lưu, thời hạn và quyền |
| P-SECURITY | Chống lạm dụng/xác thực theo điều kiện áp dụng | Dữ liệu log nào thực sự cần và retention |

Một lệnh “erase all user data” tới tất cả vendor có thể làm ảnh hưởng đơn hàng và nghĩa vụ hợp lệ; ngược lại một lệnh “unsubscribe” tại frontend **không đủ** nếu bộ phận quảng cáo vẫn dùng segment cũ.

### 19.3. Bản đồ trao đổi

~~~mermaid
sequenceDiagram
    participant U as Lan / chủ thể
    participant C as Controller / Privacy
    participant A as Email processor A
    participant A1 as Subprocessor A1
    participant B as Analytics processor B
    U->>C: Yêu cầu dừng và xóa marketing
    C->>C: Xác minh, tách P-AD/P-NEWS khỏi P-ORDER
    C->>A: ERASURE/RESTRICTION theo contact và purpose
    C->>B: Dừng xử lý P-AD + dữ liệu liên quan
    A->>A1: Chuyển instruction trong phạm vi hợp lệ
    A1-->>A: Kết quả và ngoại lệ
    A-->>C: ACK rồi EXECUTED/VERIFIED
    B-->>C: Kết quả ở segment, event, downstream
    C->>C: Kiểm tra job cũ, dữ liệu dẫn xuất và quyền
    C-->>U: Phản hồi phần đã xử lý và phần giữ hợp lệ
~~~

### 19.4. Một bảng quyết định minh họa

| Dataset / bên giữ | Hướng xử lý cho yêu cầu của Lan | Cần xác minh |
| --- | --- | --- |
| CRM marketing nội bộ | Hạn chế/xóa phần không còn được phép theo quyết định | Dữ liệu khác mục đích và trạng thái quyền |
| Email contacts tại A | Chỉ dẫn về suppression/xóa tương ứng; phân biệt danh sách cần để không gửi nhầm | Cách vendor duy trì danh sách chặn có phạm vi và retention phù hợp |
| Segment quảng cáo tại B | Dừng tạo/sử dụng, xử lý segment đã có theo điều kiện áp dụng | Event ở kho phụ, đối tác và dữ liệu dẫn xuất |
| Subprocessor A1 | A điều phối và cung cấp bằng chứng về phạm vi dữ liệu liên quan | Bản sao, retention và trạng thái xóa |
| Đơn hàng đang giao và C | Không tự hủy giao dịch hoặc xóa địa chỉ chỉ vì yêu cầu dừng quảng cáo | Nghĩa vụ và dữ liệu cần cho giao hàng |
| Chứng từ | Có thể giữ phần thuộc nghĩa vụ hợp lệ, truy cập hạn chế | Điều khoản, thời hạn, mục đích và hệ thống |
| Queue marketing | Hủy job không còn được phép; kiểm tra consumer | Job gửi mail đã enqueue trước yêu cầu |

### 19.5. Thất bại cần phát hiện

- A trả HTTP 202 nhưng chưa có kết quả xử lý, controller lại báo “đã xóa”.
- B xóa segment hiện tại nhưng job hằng đêm tạo lại từ event cũ.
- Subprocessor A1 giữ bản sao lâu hơn dự kiến và A không có thông tin.
- Email contact đã xóa nhưng suppression bị thiết kế sai, khiến người dùng được nhập lại và gửi bản tin.
- Đối tác vận chuyển bị gửi lệnh xóa toàn bộ địa chỉ trong khi đơn chưa hoàn tất.
- Case thiếu deadline và không có owner khi vendor ngừng phản hồi.

### 19.6. Tiêu chí hoàn thành

Controller có thể chứng minh đã đánh giá đúng yêu cầu, gửi instruction đúng phạm vi, chặn các hoạt động marketing không còn được phép, kiểm tra kết quả từng bên nhận, giải quyết ngoại lệ hợp lệ và phản hồi rõ ràng. Không coi việc có một số ticket thành công là đủ cho toàn bộ chuỗi dữ liệu.

## 20. Tình huống thứ hai: học viên yêu cầu dữ liệu tại nhà cung cấp EdTech

Một nền tảng học trực tuyến thuê processor lưu video bài luyện nói và subprocessor phân tích âm thanh. Học viên yêu cầu truy cập và xóa bản ghi giọng nói. Một số bản ghi còn nằm trong dự án thử nghiệm mô hình gợi ý.

### Các câu hỏi phải giải quyết

1. Nền tảng và đối tác giữ vai trò gì đối với **lưu video**, **phân tích âm thanh** và **huấn luyện mô hình**? Vai trò có giống nhau cho cả ba hoạt động không?
2. Yêu cầu đến từ học viên, phụ huynh hay người đại diện? Cần xác minh gì theo bối cảnh?
3. Video có chứa tiếng nói hoặc hình ảnh của người khác không?
4. Những phiên bản/bản sao nào ở hệ thống lưu trữ, CDN, feature store và subprocessor?
5. Việc dùng dữ liệu cho huấn luyện mô hình có được đánh giá như mục đích riêng không?
6. Nếu processor chỉ xóa file gốc, embeddings và output dẫn xuất có còn liên quan đến học viên không?
7. Có điều kiện lưu giữ riêng hoặc ngoại lệ hợp lệ nào không?
8. Bằng chứng nào chứng minh hoạt động đã dừng hoặc dữ liệu đã được xử lý theo quyết định?

**Hướng triển khai:** Data mapping theo source → processor → subprocessor → derived output; tách quyền đối với dữ liệu học tập khỏi mục đích mô hình; Legal/Privacy đánh giá điều kiện và ngoại lệ; processor hỗ trợ theo chỉ dẫn đúng phạm vi. Không tự kết luận việc xóa file âm thanh khiến mô hình đã được huấn luyện “quên hoàn toàn” dữ liệu.

## 21. Xử lý lỗi, tranh chấp và sự cố

### 21.1. Vendor nói “không tìm thấy dữ liệu”

Có thể đúng vì không có dữ liệu, nhưng cũng có thể do locator sai, dữ liệu ở subprocessor, dữ liệu đã dẫn xuất, hoặc vendor tìm sai tenant. Controller cần so data flow và bằng chứng đã chuyển dữ liệu; yêu cầu vendor kiểm tra bằng ID tương quan khác đã được cho phép. **Không tự ghi “không có dữ liệu” chỉ từ một lookup thất bại**.

### 21.2. Vendor viện dẫn nghĩa vụ giữ dữ liệu

Yêu cầu văn bản và vai trò áp dụng, loại dữ liệu, mục đích, thời hạn và giới hạn truy cập. Legal/Privacy xem liệu bên đó là processor đang giữ theo chỉ dẫn, controller riêng cho hoạt động khác hay có căn cứ giữ hợp lệ. Không tự bắt vendor xóa chứng từ có nghĩa vụ độc lập; cũng không để họ dùng câu “compliance” để giữ toàn bộ dữ liệu marketing.

### 21.3. API vendor lỗi kéo dài

Chuyển sang kênh support được phê duyệt, kích hoạt escalation, ghi trạng thái PARTIALLY_COMPLETED và thời hạn; cân nhắc chặn luồng dữ liệu mới tới vendor nếu phù hợp rủi ro. Không gửi dữ liệu cá nhân sang email riêng của nhân viên vendor để “làm nhanh” nếu kênh đó chưa được phê duyệt.

### 21.4. Dữ liệu đã xử lý ngoài phạm vi

Nếu phát hiện processor dùng dữ liệu sai mục đích hoặc gửi cho bên không được phê duyệt, đây không còn chỉ là yêu cầu quyền thông thường. Cần cân nhắc **quy trình điều tra/sự cố, giới hạn luồng, đánh giá tác động, nghĩa vụ thông báo và quyền cá nhân** theo chế độ áp dụng, với phối hợp Security và Legal/Privacy.

### 21.5. Yêu cầu có dấu hiệu xóa nhầm/chống điều tra

Kẻ tấn công có thể giả chủ tài khoản yêu cầu xóa log; nhân viên có thể gửi instruction ngoài thẩm quyền. Phải xác minh và phân quyền tương xứng, có cơ chế review hoạt động không thể đảo ngược. Không mặc định từ chối mọi yêu cầu xóa vì lý do an ninh không được cụ thể hóa.

## 22. Kiểm thử tích hợp và kiểm soát hợp đồng

| Test | Dữ liệu/kịch bản thử | Kết quả cần chứng minh |
| --- | --- | --- |
| Vendor nhận đúng tenant | Request cho tenant X, ID có thể trùng tenant Y | Chỉ tác động X; không tiết lộ/yêu cầu xử lý của Y |
| Request không có chỉ dẫn hợp lệ | API gọi trực tiếp thiếu authorization | Vendor từ chối/chuyển xác minh, không xuất hay xóa |
| Phạm vi mục đích hẹp | Yêu cầu xóa P-NEWS, giữ mục đích giao dịch hợp lệ | Không xóa hoặc cung cấp ngoài scope |
| Một người có nhiều ID | Mã CRM khác mã email vendor | Mapping chính xác, không bỏ sót và không nhầm người |
| Dữ liệu của nhiều chủ thể | Một ticket có khách và nhân viên | Không tiết lộ/xóa sai phần người khác |
| Lệnh lặp | Gửi instruction cùng ID hai lần | Idempotent, không đảo/nhân đôi kết quả |
| Lệnh cũ đến sau | Version 3 tới sau version 4 | Không khôi phục lựa chọn/xử lý trái trạng thái mới |
| Vendor ACK nhưng chưa thực thi | Trả accepted/202 | Case không được đóng là VERIFIED |
| Vendor xử lý một phần | Main DB xong, cache lỗi | PARTIAL; retry, owner và bằng chứng riêng |
| Subprocessor không phản hồi | Processor đã chạy nhưng subprocessor pending | Không tuyên bố tất cả xong; escalation theo trách nhiệm |
| Dữ liệu xuất sang bên thứ ba | Bên nhận có vai trò độc lập | Chuyển đúng quy trình pháp lý, không tự ra lệnh ngoài quyền |
| Queue xử lý sau withdrawal | Message marketing chờ trong hàng đợi | Chặn side effect không còn được phép |
| Backup restore | Khôi phục snapshot trước yêu cầu xóa | Không tái kích hoạt dữ liệu đã phải xử lý xóa |
| Access export | Vendor gửi file có record khác người | Filter/redact, không đưa dữ liệu người khác cho chủ thể |
| Deadline sát hạn | Vendor timeout và case chờ review | Escalation trước hạn, thông báo/gia hạn chỉ khi hợp lệ |
| Kết thúc hợp đồng | Processor trả hoặc xóa dữ liệu theo thỏa thuận/luật | Biên bản, bản sao, subprocessor và bằng chứng phù hợp |

### Mức độ bằng chứng

Tùy rủi ro, bằng chứng có thể gồm receipt có xác thực, per-dataset result, thống kê thực thi, kiểm tra truy vấn bằng tài khoản test, xác nhận subprocessor, log đối chiếu field contract, hồ sơ kiểm toán phù hợp. **Không đòi vendor gửi nguyên bản dữ liệu cá nhân đã xóa để “chứng minh trước khi xóa”** nếu có phương án minh chứng ít dữ liệu hơn.

### Thử nghiệm trước khi tích hợp chính thức

Dùng dữ liệu giả lập, mô phỏng cả timeout, retry, duplicate, out-of-order, wrong tenant, wrong subject, partial failure, legal hold, vendor suspension và restore. Kiểm tra đường vận hành thật ngoài API: ai tiếp nhận escalation, ai có quyền yêu cầu lại, ai xác nhận cuối và thông tin sẽ gửi cho người dùng.

## 23. Hợp đồng DPA và offboarding phải hỗ trợ quyền thực tế

Một hợp đồng xử lý dữ liệu có thể đề cập các nghĩa vụ rộng, nhưng vẫn thiếu **API, đầu mối, phạm vi hỗ trợ và bằng chứng** khiến quy trình quyền không khả thi. Khi xây/chỉnh DPA, cần trao đổi với Legal/Privacy và Procurement:

| Nội dung | Câu hỏi thương lượng/kiểm tra |
| --- | --- |
| Chỉ dẫn có tài liệu | Ai được phép chỉ dẫn, kênh nào, phạm vi nào và khi nào processor phải báo mâu thuẫn? |
| Hỗ trợ quyền chủ thể | Quyền nào được hỗ trợ, bằng kỹ thuật hay thủ công, có giới hạn và phí nào? |
| Thời hạn và escalation | ACK, thực thi, xác minh, khẩn cấp, thứ tự ưu tiên, liên hệ thay thế |
| Phân quyền | Chống yêu cầu giả, tách tenant, log và kiểm soát dữ liệu trong hồ sơ quyền |
| Subprocessor | Điều kiện chấp thuận, ràng buộc tương đương, chuỗi trách nhiệm và báo cáo |
| Xóa và trả dữ liệu | Format export, cơ chế xóa, bản sao, backup, thời hạn và chứng nhận phù hợp |
| Quyền kiểm tra | Hồ sơ và khả năng audit/kiểm tra theo quy định và hợp đồng |
| Dữ liệu dẫn xuất | Analytics, log, AI, feature store và phạm vi dùng riêng của processor |
| Chấm dứt dịch vụ | Dữ liệu cần chuyển về, xóa, tạm giữ hợp lệ, subprocessor, bằng chứng cuối |
| Thay đổi dịch vụ | Tích hợp, schema, bên nhận, vùng lưu, purpose mới, thông báo thay đổi |

### Quy trình offboarding

Khi thay vendor, không chỉ tắt API key. Cần xác định hoạt động còn diễn ra, dữ liệu cần chuyển để duy trì dịch vụ và quyền của cá nhân, dữ liệu cần xóa/trả theo luật và hợp đồng, dữ liệu đang giữ vì nghĩa vụ hợp lệ, các bản sao/subprocessor, bằng chứng và kênh liên hệ cho các yêu cầu còn mở.

Các ticket quyền chưa hoàn thành phải **được bàn giao có chủ sở hữu**; không để yêu cầu “mất” do đổi nhà cung cấp hoặc xóa tài khoản quản trị cũ.

## 24. Mẫu runbook cho DSAR vendor coordination

Mẫu dưới đây dùng **metadata và định danh giả lập**, không được coi là mẫu pháp lý bắt buộc hay cấu hình đã được phê duyệt.

~~~yaml
case_id: "DSAR-demo-024"
request_type: "ERASURE"
request_received_at: "2026-11-30T08:00:00+07:00"
case_owner: "Privacy Operations"
jurisdiction_and_deadline:
  legal_review_status: "pending_verified_framework"
  legal_deadline: "to_be_calculated_from_applicable_rules"
  internal_review_due: "set_by_case_owner"
identity_and_authority:
  result: "verified_for_training_example"
  evidence_ref: "restricted-proof-demo"
purpose_scope:
  - "P-NEWSLETTER"
data_subject_ref: "subject-demo-01"
data_map_reference: "map-demo-001"
vendor_instructions:
  - instruction_id: "instr-demo-0042"
    vendor_id: "processor-email-A"
    vendor_role: "processor"
    tenant_ref: "tenant-demo"
    subject_locator_ref: "contact-demo-123"
    operation: "ERASE"
    dataset_scope: ["DS-EMAIL-CONTACTS"]
    policy_version: 3
    status: "ACKNOWLEDGED"
    subprocessor_follow_up: "pending"
    result_evidence_ref: "pending"
    escalation_owner: "Vendor Management"
  - instruction_id: "instr-demo-0043"
    vendor_id: "processor-analytics-B"
    vendor_role: "processor"
    subject_locator_ref: "analytics-demo-456"
    operation: "RESTRICT"
    dataset_scope: ["DS-AD-SEGMENTS"]
    policy_version: 2
    status: "IN_PROGRESS"
    result_evidence_ref: "pending"
decision_and_exceptions:
  reviewed_by: "Legal/Privacy"
  legal_hold_status: "pending_if_applicable"
  restricted_retention: "evaluate_if_applicable"
verification:
  completed_vendor_scopes: []
  open_scopes: ["processor-email-A", "processor-analytics-B"]
  callback_authentication: "required"
  stale_event_prevention: "versioned"
  resynchronization_test: "pending"
subject_communications:
  acknowledgement: "pending"
  final_response: "not_sent_until_scoped_outcomes_verified"
audit:
  store_only_necessary_metadata: true
  retention_policy_ref: "pending_review"
review_triggers:
  - "vendor_failure"
  - "new_subprocessor"
  - "subject_mapping_conflict"
  - "request_scope_change"
  - "deadline_risk"
~~~

### Diễn giải

Mỗi vendor có một instruction riêng, dataset scope riêng và trạng thái riêng. Một vendor hoàn thành không khiến case tự hoàn thành. Trường **legal_deadline** cần được tính theo khung luật cụ thể, không dùng SLA nội bộ làm thay thế. **Evidence_ref** nên trỏ tới hồ sơ đã phân quyền, không chép nguyên nội dung của chủ thể vào YAML quản lý chung.

## 25. Chỉ số đo chất lượng phối hợp

| Chỉ số | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| Tỷ lệ processor có owner, DPA và DSR contact | Mức độ sẵn sàng trước yêu cầu | Có đầu mối không chứng minh họ phản hồi được. |
| Tỷ lệ dataset có vendor/subprocessor map | Mức độ nhìn thấy luồng | Không chứng minh mọi luồng ngoài catalog đã được phát hiện. |
| Thời gian từ tiếp nhận tới instruction hợp lệ | Khả năng điều phối ban đầu | Gửi nhanh nhưng sai phạm vi có thể gây hại. |
| Tỷ lệ instruction có ACK trong SLA | Khả năng nhận và xác nhận | ACK không phải thực thi. |
| Tỷ lệ thực thi đã được xác minh | Mức độ kết thúc có bằng chứng | Chứng nhận bề mặt không thay kiểm tra phù hợp rủi ro. |
| Số subprocessor chưa có trạng thái | Khoảng trống downstream | Cần phân loại rủi ro và mức quyền để không đòi vô lý. |
| Số case có nguy cơ trễ hạn theo luật | Cần escalation sớm | Hạn tính sai có thể khiến chỉ số đánh lừa. |
| Số sai lệch wrong-subject/wrong-tenant | Sự cố nghiêm trọng về phân quyền/mapping | Mục tiêu phải là phòng ngừa, không chỉ thống kê. |
| Số trường hợp dữ liệu tái sinh sau xóa/rút lại | Chất lượng orchestration và đồng bộ | Cần kiểm tra nguyên nhân ở producer/consumer và vendor. |
| Tỷ lệ vendor được test khi thay đổi schema/API | Khả năng chống drift | Kiểm tra tài liệu thôi chưa đủ, cần quan sát thực. |

### Điều không nên tối ưu

Không chạy theo tỷ lệ “đóng ticket nhanh” bằng cách mặc định trạng thái VERIFIED, bỏ qua ngoại lệ, giấu lỗi hoặc yêu cầu thêm dữ liệu cá nhân vô ích. Chỉ số tốt phải giúp **phát hiện vấn đề và xử lý quyền đúng**, không làm mất minh bạch.

## 26. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi mọi bên nhận là processor | Đưa chỉ dẫn sai vai trò, bỏ qua controller độc lập | Phân vai theo hoạt động và mục đích, có Legal/Privacy review |
| Controller giao toàn bộ việc cho vendor | Không còn đầu mối pháp lý/tổng hợp phản hồi | Gắn case owner và quyết định tập trung với phạm vi được xác minh |
| Chỉ ghi vendor chính, bỏ subprocessor | Dữ liệu còn ở bản sao ngoài sơ đồ | Duy trì subprocessor map và trách nhiệm qua chuỗi hợp đồng |
| Dùng email thô để xác định mọi tài khoản | Sai hoặc lộ dữ liệu giữa người/tenant | Mapping theo tham chiếu có thẩm quyền và xác minh |
| Gửi cả giấy tờ tùy thân cho mọi vendor | Tạo thêm nơi lưu dữ liệu nhạy cảm | Tối thiểu hóa thông tin xác minh, dùng attestation phù hợp |
| Một lệnh DELETE cho tất cả purpose | Xóa nhầm hồ sơ hợp lệ và quyền người khác | Chia scope theo hoạt động, dataset, chủ thể và ngoại lệ |
| Processor tự quyết “dữ liệu này cần giữ mãi” | Vượt vai trò hoặc giữ thừa | Yêu cầu nguồn luật/điều kiện, review theo vai trò |
| API trả 200 là đã xóa | Thực tế mới ACK hoặc job chưa hoàn tất | Tách ACK, EXECUTED, VERIFIED |
| Không xử lý lỗi partial | Case đóng dù một số hệ thống chưa xong | Per-vendor status, retry, escalation và phản hồi chính xác |
| Batch cũ tái tạo dữ liệu sau withdrawal | Tiếp tục xử lý ngoài phạm vi | Recheck policy, versioning, chặn consumer |
| Báo kết quả trước khi có vendor evidence | Người dùng được thông tin không đúng thực tế | Tổng hợp phần đã xác minh, ghi điểm mở |
| Dùng SLA vendor thay hạn pháp luật | Trễ hoặc tính sai thời hạn | Cấu hình mốc theo luật, có buffer nội bộ |
| Không test wrong tenant hoặc người không có account | Xóa nhầm/lộ dữ liệu hoặc bỏ sót chủ thể | Test identity, authorization, subject relation và alternative intake |
| Chỉ sửa privacy notice khi phát hiện sai luồng | Xử lý ngoài phạm vi vẫn diễn ra | Hạn chế/khắc phục hoạt động, review điều kiện, cập nhật tài liệu phù hợp |
| Khi rời vendor chỉ tắt API | Bản sao và case cũ tồn tại ngoài quản trị | Offboarding với return/delete, subprocessor và chứng cứ |

## 27. Bài tập thực hành có hướng dẫn

### Bài tập A — Hai processor và một subprocessor không phản hồi

Một khách hàng yêu cầu xóa hồ sơ quảng cáo. CRM nội bộ đã xóa; nhà gửi email A xác nhận thực hiện; bên phân tích B chưa trả lời; A có subprocessor C chưa xác minh đã xử lý bản sao. Deadline phản hồi đang đến gần.

**Yêu cầu:**

1. Vẽ sơ đồ controller–A–B–C, phân biệt vai trò và nguồn dữ liệu.
2. Tạo bảng status từng instruction, không gộp thành DONE.
3. Nêu chủ sở hữu escalation của B và A/C.
4. Xác định phần nào có thể xác nhận đã xử lý, phần nào còn mở.
5. Viết phản hồi cho khách không tuyên bố đã xóa hoàn tất khi chưa có bằng chứng.

**Định hướng:** Controller giữ ownership của case; A chịu trách nhiệm phối hợp C theo DPA; B phải được escalation; có thể phân biệt kết quả đã xong và chưa xác minh, cùng quyền/thời hạn áp dụng.

### Bài tập B — Vendor nhận yêu cầu trực tiếp từ người dùng

Một người nhắn đến nhà cung cấp email: “Hãy cho tôi biết công ty X đã thu thập những gì về tôi”. Vendor tìm thấy ba tenant chứa cùng địa chỉ email, nhưng chưa xác minh được người gửi.

**Yêu cầu:** Thiết kế quy trình tiếp nhận, phân vai, bảo vệ dữ liệu cross-tenant, chuyển đúng controller và ghi bằng chứng tối thiểu. Trả lời vì sao vendor không thể tự gửi ba bản xuất.

**Định hướng:** Không coi cùng email là đủ chứng minh quyền xem mọi hồ sơ; phải xác định vai trò theo tenant và phạm vi, không tiết lộ dữ liệu hoặc quan hệ khách hàng sai thẩm quyền.

### Bài tập C — Lỗi đồng bộ khi sửa dữ liệu

Khách đổi số điện thoại ở ứng dụng. CRM vendor đã sửa, nhưng kho ERP cũ tiếp tục gửi thông tin trước sửa mỗi đêm.

**Yêu cầu:** Xác định source of truth, điểm mapping, version xung đột, job cần sửa, metadata chứng minh và ba ca kiểm thử sau khi sửa.

**Định hướng:** Quyền sửa không hoàn thành khi chỉ thay ở một nơi; phải bảo đảm dữ liệu đúng không bị nguồn cũ ghi đè và những bên nhận liên quan được cập nhật phù hợp.

### Bài tập D — Yêu cầu xóa của người nhận hàng không có tài khoản

Người nhận hàng Bình yêu cầu xóa điện thoại sau giao hàng. Dữ liệu ở hệ thống đơn hàng, bên vận chuyển và nhà gửi SMS. Người mua An có tài khoản và một phần thông tin riêng.

**Yêu cầu:** Xác minh quyền của Bình mà không tiết lộ đơn hàng của An; xác định vai trò của vận chuyển/SMS theo từng hoạt động; lập instruction tối thiểu cho mỗi bên; nêu những điều kiện phải review trước khi xóa.

**Định hướng:** Chủ thể không cần là người mua để có dữ liệu liên quan; không xóa hoặc tiết lộ thông tin của An vô căn cứ; xét nghĩa vụ giao vận và dữ liệu lưu theo luật nếu có.

### Bài tập E — Rút lại đồng ý trong hàng đợi

Người dùng rút lại đồng ý nhận bản tin lúc 12:00. Vendor A đã enqueue email lúc 11:00, sẽ gửi lúc 16:00. Hệ thống B nhận sự kiện WITHDRAWN version 10, nhưng một sự kiện GRANTED version 9 đến muộn.

**Yêu cầu:** Xác định các điểm chặn, cách so version, kết quả cần lưu ở A và B, điều gì phải được trả cho người dùng và các test concurrency.

**Định hướng:** Việc xếp hàng trước đó không tự cho phép gửi sau khi điều kiện xử lý thay đổi; consumer cần kiểm tra trạng thái thích hợp, version cũ không được đảo withdrawal.

### Bài tập F — Offboarding nền tảng SaaS

Công ty chuyển CRM sang nhà cung cấp mới. Nhà cung cấp cũ nói đã xóa dữ liệu chính nhưng giữ log và backup trong thời hạn do họ quy định; có hai yêu cầu truy cập đang chờ.

**Yêu cầu:** Lập checklist chuyển dữ liệu, xác minh backup/log, subprocessor, nghĩa vụ giữ hợp lệ, cách xử lý request chưa xong, nguồn bằng chứng và owner duyệt kết thúc hợp đồng.

**Định hướng:** Không coi khóa tài khoản admin là offboarding hoàn tất. Kiểm tra điều khoản, vai trò, retention, xử lý quyền dang dở và bằng chứng có thể đối chiếu.

## 28. Checklist trước phát hành tính năng xử lý quyền với vendor

- [ ] Đã xác định đúng vai trò của từng bên theo dataset, mục đích và hoạt động.
- [ ] Có hồ sơ vendor/subprocessor, DPA hoặc cơ chế tương ứng, đầu mối kỹ thuật và pháp lý.
- [ ] Có data inventory, data flow và data subject linkage đủ để định vị dữ liệu.
- [ ] Quy trình tiếp nhận không bỏ sót chủ thể không có tài khoản.
- [ ] Việc xác minh danh tính/đại diện có phạm vi tương xứng và bảo vệ dữ liệu nhạy cảm.
- [ ] Legal/Privacy xác minh loại quyền, điều kiện, ngoại lệ và thời hạn theo khung áp dụng.
- [ ] Có case owner và thẩm quyền quyết định; vendor không tự suy đoán phạm vi quyền.
- [ ] Chỉ dẫn tới vendor được xác thực, giới hạn tenant, subject, purpose và dataset.
- [ ] Không gửi dữ liệu thô hoặc tài liệu xác minh vượt mức cần cho vendor.
- [ ] Có SLA ACK, execution, verification và escalation nội bộ phù hợp deadline luật.
- [ ] Controller không coi ACK hoặc HTTP 200 là bằng chứng hoàn tất.
- [ ] Có status riêng theo vendor và theo subprocessor; lỗi partial không bị giấu.
- [ ] Có idempotency, versioning, retry, dead-letter và kiểm soát callback.
- [ ] Có biện pháp chống đồng bộ cũ/tác vụ chờ tạo lại dữ liệu không còn được phép.
- [ ] Quy trình xóa xét log, backup, cache, index, dữ liệu dẫn xuất và vendor.
- [ ] Quyền truy cập/xuất dữ liệu có kiểm soát thông tin người khác và kênh truyền.
- [ ] Quyền sửa có source of truth và kiểm tra đồng bộ nhiều chiều.
- [ ] Consent withdrawal và hạn chế xử lý được truyền tới đúng mục đích và bên nhận.
- [ ] Có cơ chế xử lý yêu cầu trực tiếp đến processor, controller độc lập và tranh chấp vai trò.
- [ ] Có quyết định, bằng chứng, phản hồi người dùng trung thực về phần đã làm/chưa xong.
- [ ] Audit log của chính quy trình có mục đích, quyền truy cập, dữ liệu tối thiểu và retention.
- [ ] Có test wrong-subject, wrong-tenant, subprocessor, retry, timeout, restore và offboarding.

### Tiêu chí hoàn thành

Người review có thể lần theo một yêu cầu bất kỳ:

**Chủ thể → xác minh và quyền → controller/processor roles → purpose/dataset/recipient map → chỉ dẫn có thẩm quyền → trạng thái từng vendor/subprocessor → ngoại lệ và deadline → bằng chứng thực thi/xác minh → phản hồi chủ thể**.

Nếu một mắt xích chưa rõ, phải ghi **điểm chưa xác minh**, đầu mối, rủi ro và bước xử lý; không tự đặt status hoàn tất chỉ vì trường dữ liệu trong dashboard đã chuyển sang màu xanh.

## 29. Câu hỏi tự kiểm tra cuối bài

1. Vì sao bên nhận dữ liệu không mặc nhiên là processor đối với mọi hoạt động?
2. GDPR Điều 28(3)(e) liên quan thế nào đến việc controller trả lời yêu cầu của chủ thể?
3. Tại sao controller không thể coi việc gửi yêu cầu tới vendor là hoàn tất trách nhiệm?
4. Một processor nhận yêu cầu trực tiếp từ người dùng nên làm gì trước khi cung cấp dữ liệu?
5. Cần những metadata tối thiểu nào để vendor xử lý một instruction xóa đúng đối tượng và mục đích?
6. Tại sao không nên gửi bản sao CCCD/hộ chiếu tới tất cả nhà cung cấp để xác minh chủ thể?
7. ACK, EXECUTED và VERIFIED khác nhau như thế nào?
8. Vì sao một subprocessor chậm phản hồi có thể ảnh hưởng đến kết luận về case?
9. Cách tránh event cũ khôi phục consent hoặc dữ liệu đã xóa là gì?
10. Một người nhận hàng không có tài khoản có thể có dữ liệu ở những bên nào?
11. Vendor tuyên bố phải giữ toàn bộ dữ liệu vì “compliance”; controller nên yêu cầu giải thích gì?
12. Lệnh rút đồng ý quảng cáo có được tự động xóa hồ sơ đơn hàng còn căn cứ hợp lệ không?
13. Vì sao quyền sửa phải truy theo source of truth và lineage?
14. Các thành phần nào của backup/restore cần kiểm tra khi vendor xử lý yêu cầu xóa?
15. Những ca kiểm thử nào phát hiện việc gửi dữ liệu người khác trong bản xuất quyền truy cập?
16. Khi kết thúc hợp đồng, vì sao các DSAR còn mở vẫn cần owner và chứng cứ?

**Gợi ý trả lời:** Vai trò xác định theo mục đích và hoạt động thực tế, không chỉ danh xưng vendor. Controller phải điều phối và xác minh, processor hỗ trợ theo chỉ dẫn và trách nhiệm phù hợp; subprocessor nằm trong chuỗi cần được quản trị. Mỗi instruction cần scope, identity mapping, xác thực, version và bằng chứng. ACK chỉ nhận yêu cầu, EXECUTED cho biết đã chạy, VERIFIED cho biết kết quả được đối chiếu. Không dùng một lệnh xóa/withdrawal cho mọi mục đích; xử lý dữ liệu nhiều người và bản sao cần review. Deadline, ngoại lệ và việc thông báo phải theo luật áp dụng.

## 30. Tài liệu tham khảo và nguyên tắc sử dụng

1. **EU GDPR — Regulation (EU) 2016/679**, đặc biệt Điều 12, Chương III, Điều 19, Điều 28 và Điều 32. Văn bản chính thức: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **European Data Protection Board (EDPB)** — hướng dẫn cho tổ chức về vai trò controller/processor và nghĩa vụ khi xử lý dữ liệu: [Hướng dẫn EDPB về controller và processor](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-072020-concepts-controller-and-processor-gdpr_en).
3. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, hiệu lực từ 01/01/2026: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
4. **Việt Nam — Nghị định số 356/2025/NĐ-CP**, hiệu lực từ 01/01/2026, quy định chi tiết một số điều và biện pháp thi hành Luật Bảo vệ dữ liệu cá nhân: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

**Khi áp dụng thật:** tra cứu bản có hiệu lực hiện tại, quy định ngành, tình huống bên kiểm soát/chung/bên xử lý, hợp đồng, chuyển dữ liệu và điều kiện của từng quyền. Bài tập và giả mã trong bài không thay kết luận của đầu mối pháp lý có thẩm quyền.

## 31. Ghi nhớ và áp dụng

**Một yêu cầu thực hiện quyền của chủ thể không kết thúc tại ranh giới hệ thống của tổ chức.** Khi dữ liệu nằm ở SaaS, nhà cung cấp, subprocessor hoặc bên nhận độc lập, tổ chức phải biết ai chịu trách nhiệm gì, ra chỉ dẫn đúng thẩm quyền, theo dõi từng nơi và kiểm chứng phạm vi đã hoàn thành. Bên xử lý phải được thiết kế để hỗ trợ quyền riêng tư từ đầu, chứ không chỉ nhận một email khi sự cố xảy ra.

Trong dự án tiếp theo, hãy chọn **một yêu cầu quyền của chủ thể có liên quan ít nhất hai vendor**, vẽ controller–processor–subprocessor và data flow, tạo instruction envelope cho từng bên, mô phỏng một trường hợp vendor ACK nhưng chưa EXECUTED cùng một lỗi ở subprocessor, rồi viết phản hồi thể hiện đúng phần đã xác minh. Đó là cách biến **Privacy by Design, minh bạch và quyền chủ thể** thành một quy trình phối hợp có chủ sở hữu, thời hạn, kiểm soát và bằng chứng đáng tin cậy.
