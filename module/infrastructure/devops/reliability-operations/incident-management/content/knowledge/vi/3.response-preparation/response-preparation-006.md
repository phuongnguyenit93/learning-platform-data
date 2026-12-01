# Thiết lập kênh phối hợp, cầu họp và nơi ghi nhật ký sự cố

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Khi một dịch vụ quan trọng ngừng hoạt động, người trực thường phải làm nhiều việc cùng lúc: xác minh ảnh hưởng, mời đội sở hữu phụ thuộc, chia sẻ bằng chứng, quyết định giảm thiểu và cập nhật cho các bên liên quan. Nếu quyết định nằm rải rác trong các tin nhắn riêng, cuộc gọi không có ghi chép và nhiều tài liệu cùng được chỉnh sửa, Incident Commander (IC) có thể mất nhận thức tình huống ngay cả khi từng kỹ sư đang làm việc rất tích cực.

Vì vậy, **kênh phối hợp**, **cầu họp (incident bridge)** và **nhật ký sự cố (incident log/timeline)** phải được thiết kế trước khi có incident. Ba thành phần này nối những người tham gia với **một nguồn thông tin thống nhất**: ai đang chịu trách nhiệm, điều gì đã được xác minh, biện pháp nào được phê duyệt và kết quả ra sao. Chúng hỗ trợ toàn bộ vòng đời quản lý sự cố dịch vụ: phát hiện, phân cấp, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn và postmortem không đổ lỗi.

**Sau bài học, người học có thể:**

1. Phân biệt kênh nhận cảnh báo, kênh điều phối, cầu họp kỹ thuật, nhật ký sự cố và kênh thông tin cho khách hàng.
2. Thiết kế cấu trúc liên kết và quyền truy cập để người mới tham gia incident tìm đúng nơi trong vài thao tác.
3. Tổ chức cầu họp hiệu quả: phân vai, điều hành, giữ nhịp quyết định và chuyển nội dung cuộc gọi thành bản ghi có thể truy vết.
4. Xây dựng nhật ký theo thời gian với **dữ kiện, giả thuyết, quyết định, hành động và kết quả**, bao gồm nguồn bằng chứng.
5. Quy định cách ghi mốc thời gian, sự thay đổi severity, phê duyệt thao tác và trạng thái phục hồi.
6. Thiết kế đường liên lạc dự phòng và kiểm soát bảo mật khi chat, SSO, hội nghị hoặc hệ thống ghi log gặp sự cố.
7. Diễn tập, đo chất lượng và cải tiến các kênh phối hợp sau sự cố.

## 1. Phân biệt các nơi làm việc trong một incident

Một incident có thể sử dụng nhiều công cụ, nhưng **mỗi công cụ phải có trách nhiệm rõ**. Bảng dưới mô tả những chức năng thường có; tên phần mềm và cách phân tách có thể khác giữa các tổ chức.

| Thành phần | Dùng để làm gì? | Không nên dùng thay thế cho |
| --- | --- | --- |
| **Paging / on-call** | Gửi tín hiệu khẩn đến người đang trực, xác nhận ACK, tự động chuyển cấp nếu không phản hồi | Nhật ký quyết định hoặc kênh thảo luận dài |
| **Kênh phối hợp nội bộ** | Trao đổi dữ kiện, phân công, điều phối nhóm ứng phó và phát cập nhật nội bộ | Nơi duy nhất lưu quyết định cần bảo tồn |
| **Cầu họp âm thanh/video** | Đồng bộ nhanh khi nhiều đội cần quyết định có liên hệ chặt chẽ hoặc thao tác khẩn cùng lúc | Bản ghi chính thức có thể tìm kiếm về sau |
| **Incident record / nhật ký** | Nguồn chuẩn về trạng thái, thời điểm, ảnh hưởng, giả thuyết, quyết định, hành động và bằng chứng | Luồng chat tức thời hoặc trang trạng thái công khai |
| **Tài liệu tác nghiệp** | Runbook, dashboard, log, trace, bản đồ phụ thuộc, cách khôi phục | Nguồn thông tin phê duyệt và timeline của incident hiện tại |
| **Kênh truyền thông bên ngoài** | Công bố thông tin đã xác minh tới người dùng, đối tác theo quyền và lịch cập nhật | Thảo luận kỹ thuật nội bộ hoặc dữ liệu nhạy cảm |
| **Kênh hạn chế quyền** | Điều tra an ninh, dữ liệu cá nhân, bằng chứng pháp lý hoặc thông tin đặc quyền | Kênh rộng có thể nhìn thấy bởi người không được phép |

Ví dụ: một cảnh báo từ hệ thống giám sát gọi người trực qua pager. Người trực tuyên bố incident theo chính sách, mở incident record và kênh điều phối, sau đó IC quyết định có cần cầu họp hay không. Technical Lead mở dashboard và runbook; Scribe (người ghi nhật ký) đưa quyết định cùng bằng chứng vào record. Communications Lead chỉ dùng thông tin đã xác minh và được duyệt để cập nhật khách hàng.

**Nguyên tắc:** Có thể dùng một nền tảng phần mềm để cung cấp nhiều chức năng, nhưng cần tách **trách nhiệm và dữ liệu**. Một tin nhắn “đã gửi” chưa có nghĩa người trực đã ACK; một cuộc họp đã kết thúc chưa có nghĩa các quyết định được ghi lại; một thông báo công khai không thay cho nhật ký điều tra.

## 2. Thiết kế một điểm truy cập chung cho mọi người tham gia

### 2.1. Incident ID và đường liên kết chuẩn

Mỗi incident cần một **mã duy nhất, ổn định**, chẳng hạn **INC-2026-0142**. Mã này xuất hiện nhất quán trong:

- Ticket/incident record;
- tên hoặc chủ đề kênh chat;
- tiêu đề hoặc mô tả cầu họp;
- dashboard có bộ lọc dữ liệu, tài liệu làm việc và liên kết bằng chứng;
- bản cập nhật trạng thái nội bộ và tài liệu hậu kiểm.

Không nên đặt mã chỉ dựa vào tên dịch vụ hoặc severity, vì một incident có thể ảnh hưởng nhiều dịch vụ và severity có thể thay đổi. Khi hai incident ban đầu được tạo riêng rồi xác định có cùng một nguyên nhân/phạm vi, IC quyết định **liên kết hoặc hợp nhất** theo quy trình, giữ nguyên các mã cũ làm alias để không mất lịch sử.

### 2.2. Incident record là trang dẫn đường

Ngay trên phần đầu của record cần có:

| Trường | Mục đích trong tình huống khẩn |
| --- | --- |
| **incident_id** và tiêu đề ngắn | Giúp mọi người biết mình đang xử lý việc gì |
| **status** | Đang điều tra, đang giảm thiểu, theo dõi khôi phục, đã đóng |
| **severity** và lý do | Cường độ điều phối theo ảnh hưởng hiện tại; có thể thay đổi |
| **ảnh hưởng đã xác minh** | Hành trình, người dùng, region, thời gian và vấn đề dữ liệu |
| **IC, Technical Lead, Communications, Scribe** | Ai điều phối, điều tra, thông báo và ghi biên bản |
| **chat / bridge / fallback** | Liên kết hoặc cách mở kênh phối hợp chính và đường dự phòng |
| **dashboard, runbook, dependency map** | Điều hướng từ nhận thức tình huống sang bằng chứng và thao tác |
| **next_update_at** | Mốc cập nhật tiếp theo để người tham gia không hỏi lại liên tục |
| **current mitigation / known risks** | Thay đổi đang có hiệu lực và điều kiện không được bỏ qua |
| **timeline và action register** | Truy vết điều gì đã xảy ra, ai đang làm việc gì |

Mục tiêu là một người mới được gọi vào lúc 03:00 có thể mở một URL chính, **nắm được tình trạng và tìm đúng người** mà không phải yêu cầu IC tường thuật lại toàn bộ cuộc gọi. Nếu incident record chứa dữ liệu nhạy cảm, hãy phân quyền theo vai trò; trang dẫn đường có thể cung cấp liên kết đã kiểm soát tới phần điều tra hạn chế.

### 2.3. Sơ đồ dòng thông tin

~~~mermaid
flowchart LR
    SIGNAL["Alert / khách hàng phản ánh"] --> PAGE["Paging và xác nhận ACK"]
    PAGE --> RECORD["Incident record / nguồn trạng thái chuẩn"]
    RECORD --> CHAT["Kênh phối hợp nội bộ"]
    RECORD --> BRIDGE["Cầu họp khi cần"]
    RECORD --> EVIDENCE["Dashboard / trace / runbook"]
    CHAT --> SCRIBE["Scribe ghi quyết định và timeline"]
    BRIDGE --> SCRIBE
    SCRIBE --> RECORD
    RECORD --> COMMS["Communications duyệt thông tin"]
    COMMS --> STATUS["Kênh cập nhật bên ngoài"]
~~~

Chiều mũi tên thể hiện **luồng chuyển thông tin và điều hướng**, không phải dữ liệu kỹ thuật của hệ thống gặp sự cố. Không nên tự động công bố mọi tin nhắn nội bộ lên status page; bản cập nhật bên ngoài cần được kiểm chứng và phê duyệt theo chính sách.

## 3. Chuẩn bị kênh phối hợp nội bộ

### 3.1. Kênh riêng theo incident và quy ước đặt tên

Đối với sự cố cần điều phối, có thể tạo kênh theo mẫu **inc-2026-0142-checkout**. Tên phải đủ nhận diện, không chứa thông tin khách hàng nhạy cảm hay khẳng định root cause khi chưa có bằng chứng. Với nhiều đội hoặc nhiều khu vực, dùng **một kênh điều phối chính** để IC duy trì tình hình chung. Các nhóm chuyên môn có thể có kênh phụ, nhưng kết luận, rủi ro, thay đổi và quyết định vẫn phải quay về record chính.

**Thông tin nên ghim hoặc đặt trong chủ đề kênh:**

- Incident ID, tình trạng hiện tại và severity (kèm link record mới nhất);
- tên/người giữ vai trò IC, Technical Lead, Communications, Scribe;
- liên kết cầu họp, fallback, dashboard và runbook;
- ảnh hưởng đã xác minh và nhánh đang điều tra;
- mốc cập nhật kế tiếp, cách yêu cầu IC đưa một quyết định lên ưu tiên.

Tránh tạo nhiều kênh cùng có tên “incident checkout” mà không ghi rõ mã. Khi mở kênh, người tạo phải xác nhận các liên kết đã được cấp quyền đúng cho những người được mời.

### 3.2. Quy tắc sử dụng kênh để giảm nhiễu

| Quy tắc | Lợi ích | Ví dụ |
| --- | --- | --- |
| **Một nguồn trạng thái chuẩn** | Người đến sau không đọc nhầm tin nhắn cũ | Ghim liên kết incident record, không ghim nhiều bản tóm tắt mâu thuẫn |
| **Nhắc tên người nhận và thời hạn** | Yêu cầu có người chịu trách nhiệm | “@db-oncall kiểm tra commit error; phản hồi trước 09:25” |
| **Tách bằng chứng khỏi suy đoán** | Không đẩy đội sang giả thuyết chưa được kiểm chứng | “Quan sát: timeout tăng ở PSP-A; giả thuyết: provider đang suy giảm” |
| **Thông báo thay đổi và kết quả** | Mọi người biết thao tác nào đã thực hiện | “Rollback phiên bản X tại 09:18, p95 sau 5 phút…” |
| **Tóm tắt sau thảo luận riêng** | Quyết định không bị thất lạc trong DM/cuộc gọi nhóm nhỏ | Scribe ghi quyết định và nguồn bằng chứng vào timeline |
| **Dùng thread cho nhánh điều tra** | Kênh chính vẫn dễ đọc khi có nhiều đội | Thread “database”, “payment”, “network”; gửi kết luận lên kênh chính |
| **Không chia sẻ dữ liệu bí mật** | Tránh mở rộng phạm vi truy cập nhạy cảm | Tham chiếu record có phân quyền thay vì dán access token/log chứa PII |
| **Không biến chat thành hàng chờ tác vụ** | Theo dõi được owner và hạn | Action item trong incident tracker, liên kết từ chat |

Một tin nhắn hữu ích trong khủng hoảng thường trả lời **điều gì đã quan sát, ở đâu, lúc nào, bằng chứng nào và việc tiếp theo**. Tránh nhiều người cùng gửi “có ai biết không?” hoặc “đang xem” mà thiếu phạm vi và thời điểm phản hồi.

### 3.3. Ghi lại ý kiến phản biện một cách có căn cứ

Trong điều tra, giả thuyết thay đổi liên tục. Kênh phải khuyến khích nêu quan sát phản bác, ví dụ:

> “Timeout Payment Adapter tăng từ 09:12 ở region A. Tuy nhiên, cùng lúc Inventory vẫn bình thường và PSP-A chưa xác nhận sự cố. Chưa đủ chứng cứ kết luận do PSP. Tôi sẽ đối chiếu request ID giữa Checkout và PSP rồi báo lại lúc 09:20.”

Đây là cách giao tiếp **không đổ lỗi** và có phương án kiểm chứng, không làm giảm tốc độ điều tra. Khi một giả thuyết bị loại, đánh dấu trạng thái thay vì xóa lịch sử, giúp postmortem giải thích quyết định đã diễn ra trên cơ sở dữ kiện gì.

## 4. Cầu họp sự cố (incident bridge): Khi nào cần và cần chuẩn bị gì?

Cầu họp là nơi nhiều người **đồng bộ nhận thức và quyết định ngay lập tức** khi tin nhắn bất đồng bộ chưa đủ nhanh hoặc bối cảnh quá phức tạp. Nó có thể là hội nghị âm thanh, video hoặc số điện thoại quay vào. Cầu họp không thay thế pager để đánh thức người trực và **không phải mọi incident đều cần họp liên tục**.

### 4.1. Điều kiện kích hoạt cầu họp

Nên cân nhắc mở bridge khi:

1. Incident ảnh hưởng nhiều đội/dịch vụ và yêu cầu **thống nhất thứ tự hành động**.
2. Có rủi ro thay đổi đồng thời trên hạ tầng, dữ liệu hoặc traffic, cần **tránh hai nhóm thao tác xung đột**.
3. Sự cố nghiêm trọng khiến IC phải liên tục đánh giá severity, truyền thông, tiến độ và nguồn lực.
4. Cần phối hợp thời gian thực cho rollback, failover hoặc khôi phục dữ liệu có quy trình được phê duyệt.
5. Kênh chat đang có quá nhiều nhánh không thể tổng hợp thành nhận thức chung.

Có thể chỉ dùng chat/ticket khi một đội xử lý vấn đề giới hạn, runbook rõ và không cần quyết định liên đội. Khi chuyển mức độ hoặc xuất hiện rủi ro mới, IC đánh giá lại việc mở cầu họp.

### 4.2. Cấu hình phải có sẵn trước incident

| Thành phần | Thiết kế cần xác minh |
| --- | --- |
| **Cách tạo và tham gia** | Link tham dự, số quay vào nếu có, cách mời từ record và kênh incident |
| **Chủ trì / host dự phòng** | Ai mở, điều hành, bàn giao và đóng bridge; không phụ thuộc một tài khoản duy nhất |
| **Quyền tham gia** | Nhóm nội bộ cần thiết; quy trình mời chuyên gia/vendor, hạn chế thông tin nhạy cảm |
| **Bảo mật** | Mã truy cập, waiting room hoặc biện pháp tương đương theo nền tảng; không công bố link rộng |
| **Âm thanh và thiết bị** | Có thể kết nối từ điện thoại hoặc mạng thay thế; thực hành bật/tắt mic |
| **Khả năng truy cập** | Phương án phụ đề, transcript nếu hợp lệ, tin nhắn tóm tắt cho người không tham gia âm thanh |
| **Dự phòng** | Cầu họp thứ hai hoặc số gọi dự phòng đã được phê duyệt, không cùng điểm lỗi khi có thể |
| **Lưu giữ** | Quy định về ghi âm, đồng ý của người tham gia, thời gian lưu, quyền truy cập và cách xóa theo chính sách |

Không bật ghi âm cuộc họp mặc định chỉ vì tiện postmortem. Việc ghi âm hoặc phiên âm phải tuân thủ chính sách tổ chức và pháp luật áp dụng, thông báo/đồng ý khi cần, phân quyền và thời hạn lưu. **Nhật ký được người phụ trách xác nhận** thường hữu ích và an toàn hơn việc dựa hoàn toàn vào bản ghi âm dài.

### 4.3. Nghi thức điều hành cầu họp

Trong một bridge hiệu quả:

1. **IC mở đầu ngắn:** Incident ID, severity, ảnh hưởng đã biết, mục tiêu trước mắt và vai trò.
2. **Technical Lead nêu thực trạng:** Tín hiệu, giả thuyết, rủi ro, hành động có thể thực hiện.
3. **IC phân công cụ thể:** Mỗi việc có một owner và thời điểm phản hồi; giới hạn số người nói cùng lúc.
4. **Scribe nhắc lại quyết định quan trọng:** Ai phê duyệt, thực hiện thao tác nào, khi nào và điều kiện dừng/hoàn tác.
5. **Người điều tra đi làm việc:** Không yêu cầu toàn bộ người tham gia phải nghe thụ động cả buổi; chuyên gia được mời khi cần quyết định.
6. **IC tổ chức check-in theo nhịp phù hợp:** Cập nhật tình trạng ngắn, rủi ro mới, các quyết định đang chờ và lịch truyền thông.
7. **Khi kết thúc hoặc bàn giao:** Tóm tắt tình hình, hành động còn mở, trạng thái bridge và người chủ trì tiếp theo.

Một quy tắc giao tiếp thực dụng: khi có **quyết định làm thay đổi production**, IC hoặc Technical Lead phải nói lại **phạm vi, người thực hiện, người phê duyệt và cách xác minh**. Người thực hiện xác nhận đã hiểu trước khi bắt đầu. Điều này tránh tình huống một người nghe nhầm “rollback API” thành “rollback cả database”.

### 4.4. Ví dụ đoạn điều hành

> **IC:** “INC-2026-0142, SEV-2 tạm thời. Hiện 18% giao dịch trả trước ở region A không hoàn tất; chưa xác định root cause. Mục tiêu 10 phút tới là ngăn giao dịch trùng và giảm lỗi. Payments kiểm tra trạng thái PSP-A; Data Platform kiểm tra commit của Order DB. Scribe cập nhật timeline. Kết luận từng nhóm gửi vào kênh điều phối trước 09:25.”
>
> **Technical Lead:** “Đề xuất rollback cấu hình routing Payment Adapter về phiên bản trước; cần xác nhận giao dịch đang pending có bị xử lý lại không. Chưa thực hiện thao tác.”
>
> **IC:** “Ghi đề xuất ở trạng thái chờ. Payments và Data Platform xác nhận điều kiện an toàn, sau đó Technical Lead mới thực hiện theo quyền được ủy quyền. Tôi cập nhật ảnh hưởng với Communications.”

IC **điều phối** quyết định và rủi ro chung, không mặc nhiên có quyền bỏ qua quy tắc an toàn dữ liệu, quyền thay đổi hạ tầng hay phê duyệt thông báo bên ngoài.

### 4.5. Tài liệu hóa điều xảy ra trong cuộc gọi

Scribe không cần chép lại mọi câu. Chỉ cần ghi được **thời điểm, sự thật mới, quyết định, người chịu trách nhiệm, hành động, kết quả và những điểm chưa rõ**. Nếu cuộc họp có nhánh điều tra riêng hoặc cuộc gọi với vendor, người phụ trách nhánh đó phải gửi **bản tóm tắt có thời điểm** về kênh chính; Scribe đưa vào record.

Nếu nhiều cuộc họp song song, cần chỉ định **bridge chính** do IC điều hành. Cầu họp kỹ thuật phụ có thể tồn tại, nhưng không được âm thầm ban hành những thay đổi có ảnh hưởng lớn mà IC và người có thẩm quyền không biết.

## 5. Nhật ký sự cố: Nguồn dữ kiện có thể kiểm chứng

### 5.1. Nhật ký khác luồng chat

Trong chat, hàng trăm tin nhắn có thể bị chỉnh sửa, chìm hoặc không còn truy cập được. **Incident log** là bản ghi có cấu trúc, theo thời gian, liên kết tới bằng chứng và có người chịu trách nhiệm duy trì. Khi incident đang diễn ra, record cần cho người đến sau biết tình trạng hiện tại; sau incident, nó là đầu vào cho postmortem.

Một record tốt có hai phần:

- **Current state (ảnh chụp trạng thái mới nhất):** Severity hiện thời, tác động, mục tiêu, vai trò, biện pháp đang có hiệu lực, rủi ro và lần cập nhật tiếp. Phần này có thể được cập nhật khi có thông tin mới.
- **Append-only timeline (chuỗi sự kiện có lịch sử):** Những sự kiện đã xảy ra, thay đổi đánh giá, quyết định và kết quả. Với công cụ hỗ trợ, ưu tiên ghi nối tiếp có audit trail; nếu sửa lỗi ghi chép, thêm dòng hiệu chỉnh thay vì âm thầm xóa dữ kiện cũ.

Chính sách nên định rõ **incident tracker** hoặc hệ thống tương đương là nguồn chuẩn. Chat, bridge transcript, bảng theo dõi tác vụ hay status page có thể liên kết tới nó, nhưng không phải nhiều “bản sự thật” độc lập.

### 5.2. Các loại mục trong nhật ký

| Loại | Nội dung bắt buộc | Ví dụ |
| --- | --- | --- |
| **Observation** | Điều đã đo/thấy, nguồn, thời điểm, phạm vi | “09:12, paid-checkout success 72% trong 5 phút ở region A; dashboard X” |
| **Hypothesis** | Giả thuyết, vì sao nghĩ vậy, bằng chứng cần để xác minh/bác bỏ | “Nghi PSP-A timeout; kiểm tra log adapter và trạng thái PSP” |
| **Decision** | Quyết định, người có quyền, lý do và phạm vi | “09:20 IC chấp thuận kế hoạch giảm thiểu sau khi owner xác nhận điều kiện” |
| **Action** | Người thực hiện, thao tác, thời điểm, trạng thái | “09:22 Payments đổi routing 10% traffic; đang theo dõi” |
| **Result / Verification** | Tín hiệu sau thao tác, tác động ngoài ý muốn | “09:28 timeout giảm; pending transaction vẫn cần đối soát” |
| **Communication** | Ai cập nhật cho ai, nội dung/chứng cứ và thời điểm tiếp | “09:25 CS nhận bản cập nhật; public status được duyệt” |
| **Escalation / Handoff** | Ai được gọi, ACK, vai trò thay đổi, bàn giao đã xác nhận | “09:18 IC dự phòng tiếp nhận từ IC ban đầu” |
| **Recovery / Closure** | Tiêu chí đạt được, người xác nhận và phần còn tồn | “09:45 hành trình bình thường; 12 giao dịch pending có owner” |

**Quan sát không phải kết luận nguyên nhân.** Việc hai metric thay đổi cùng lúc chỉ là tương quan; nếu Scribe ghi “PSP gây lỗi” từ một suy đoán trong bridge, các nhóm có thể đưa thông tin chưa xác minh vào truyền thông và postmortem.

### 5.3. Dữ liệu tối thiểu của một sự kiện timeline

| Trường | Yêu cầu |
| --- | --- |
| **at / recorded_at** | Thời điểm xảy ra và thời điểm được ghi, với offset múi giờ rõ ràng |
| **kind** | observation, hypothesis, decision, action, verification, communication, handoff… |
| **summary** | Câu ngắn mô tả đúng điều đã xảy ra hoặc được quyết định |
| **actor / owner** | Người/vai trò báo sự kiện hoặc thực hiện; tránh ghi “ai đó” |
| **source_ref** | Dashboard, trace, change ID, ticket, biên bản hoặc người xác nhận |
| **confidence / status** | Đã xác minh, đang điều tra, bị bác bỏ, đã hoàn tất… khi phù hợp |
| **scope / impact** | Service, region, tenant class, hành trình có liên quan |
| **follow_up** | Hành động tiếp, owner, hạn hoặc điều kiện kiểm tra |

Không cần điền tất cả trường cho mọi dòng, nhưng **sự kiện quan trọng về rủi ro, severity, production change và recovery** phải đủ chứng cứ. Gắn thời gian tuyệt đối, không ghi đơn thuần “5 phút trước” vì người đọc hậu kiểm không còn biết “trước” thời điểm nào.

### 5.4. Quy ước thời gian và chất lượng ghi chép

Ưu tiên định dạng ISO 8601 có offset, ví dụ **2026-11-20T09:14:23+07:00** hoặc UTC tương ứng. Khi hệ thống dùng UTC và người trực dùng giờ Việt Nam, hiển thị cả múi giờ hoặc chuyển đổi rõ. Trong môi trường nhiều quốc gia, chọn **một múi giờ chuẩn lưu trữ** rồi hiển thị theo người đọc; không trộn timestamp không có timezone.

Phân biệt tối thiểu:

1. **first_impact_at:** Lúc bắt đầu ảnh hưởng theo bằng chứng, có thể ước lượng và được cập nhật sau.
2. **detected_at:** Lúc hệ thống hoặc con người phát hiện vấn đề.
3. **declared_at:** Lúc chính thức kích hoạt quy trình incident.
4. **mitigation_started_at / mitigation_effective_at:** Lúc bắt đầu thao tác và khi quan sát được tác động giảm.
5. **recovered_at:** Lúc các tiêu chí trải nghiệm và dữ liệu đạt điều kiện khôi phục.
6. **resolved_at / closed_at:** Lúc đóng theo chính sách, có thể sau khi phục vụ traffic đã ổn định.

Đừng tự cho rằng các mốc này bằng nhau. Nếu biết thời gian bắt đầu ảnh hưởng chỉ sau khi điều tra log, có thể bổ sung dòng **“hiệu chỉnh first impact theo log”** cùng nguồn chứng cứ và mức chắc chắn; không xóa thời điểm phát hiện ban đầu.

### 5.5. Mẫu nhật ký dùng ngay

~~~markdown
# INC-2026-0142 — Checkout trả trước suy giảm

Trạng thái: INVESTIGATING
Severity: SEV-2 (tạm thời, sẽ đánh giá lại khi đủ dữ liệu)
IC: Incident Commander đang trực
Technical Lead: Payments on-call
Communications: Incident communications on-call
Scribe: Người ghi nhật ký được chỉ định
Ảnh hưởng đã xác minh: đơn trả trước region A có tỷ lệ hoàn tất thấp
Chưa rõ: tác động tới trạng thái giao dịch đã chấp thuận
Kênh chính: <liên kết nội bộ>
Cầu họp: <liên kết có phân quyền>
Dashboard / runbook: <liên kết>
Lần cập nhật tiếp theo: 2026-11-20T09:30:00+07:00

## Timeline
| Thời điểm (ICT) | Loại | Dữ kiện / quyết định | Owner | Bằng chứng |
| --- | --- | --- | --- | --- |
| 09:08 | Observation | Journey success 72% trong 5 phút | On-call | Dashboard X |
| 09:11 | Decision | Tuyên bố INC-2026-0142, SEV-2 tạm thời | IC | Chính sách / ticket |
| 09:15 | Hypothesis | Nghi PSP-A timeout; chưa xác minh | Payments | Trace query Y |
| 09:18 | Action | Bắt đầu đánh giá rollback routing | Technical Lead | Change proposal Z |
| 09:25 | Communication | Cập nhật CS về phạm vi đã biết | Comms | Update record |

## Hành động đang mở
| Việc | Người phụ trách | Hạn / mốc báo lại | Trạng thái |
| --- | --- | --- | --- |
| Đối soát pending transactions | Payments | 09:30 ICT | IN_PROGRESS |
| Kiểm tra Order DB commit errors | Data Platform | 09:25 ICT | IN_PROGRESS |
~~~

Đây là **mẫu nội dung** với dữ liệu và link minh họa, không phải incident thật. Nếu công cụ quản lý incident hỗ trợ các trường có cấu trúc, nên dùng trường chuẩn thay cho nhập tự do nhiều nơi. Cần giữ quyền xem phù hợp và tránh đưa request payload, email khách hàng, token hoặc khóa truy cập vào timeline.

## 6. Ghi quyết định và thao tác khẩn sao cho có thể kiểm chứng

Một trong những sai sót nguy hiểm là dòng chat “đã rollback rồi” nhưng không ghi **rollback cái gì, ai thực hiện, ở môi trường nào và đã kiểm tra ra sao**. Với thao tác thay đổi production, nhật ký cần tối thiểu:

| Nội dung | Câu hỏi |
| --- | --- |
| **Mục tiêu** | Biện pháp giải quyết ảnh hưởng nào? |
| **Căn cứ** | Bằng chứng/giả thuyết và các lựa chọn khác đã được cân nhắc? |
| **Phạm vi** | Service, cluster/region, version, nhóm người dùng hoặc tỷ lệ traffic? |
| **Người quyết định và thẩm quyền** | Ai có quyền kỹ thuật/phê duyệt theo policy? IC điều phối ra sao? |
| **Người thực hiện** | Ai thao tác trực tiếp và lúc nào? |
| **Kế hoạch an toàn** | Điều kiện dừng, hoàn tác, phụ thuộc, rủi ro dữ liệu? |
| **Kết quả** | SLI, error rate, latency, queue, tính đúng đắn dữ liệu thay đổi thế nào? |
| **Việc còn tồn** | Pending transaction, dữ liệu cần đối soát, đối tượng vẫn bị ảnh hưởng? |

### 6.1. Ví dụ một chuỗi quyết định

| Mốc giờ minh họa | Loại mục | Nội dung nên ghi |
| --- | --- | --- |
| 09:17 | **Hypothesis** | Thay đổi routing 09:02 có tương quan với timeout mới; chưa chứng minh nguyên nhân |
| 09:18 | **Proposal** | Payments đề xuất rollback routing về cấu hình đã kiểm thử; kiểm tra trước giao dịch pending |
| 09:20 | **Decision** | Người có quyền theo chính sách phê duyệt rollback phạm vi Payment Adapter vùng A sau xác nhận từ Data Platform |
| 09:22 | **Action** | Payments thực hiện rollback; change ID và cấu hình mục tiêu được liên kết |
| 09:26 | **Verification** | Timeout giảm, paid-checkout success tăng nhưng mới quan sát 4 phút; chưa kết luận khôi phục |
| 09:35 | **Verification** | Synthetic checkout và tỷ lệ hoàn tất ổn định; đối soát pending vẫn đang thực hiện |

Nếu một đề xuất bị từ chối, vẫn ghi lại lý do và các điều kiện cần đạt trước khi cân nhắc lại. Mục tiêu của nhật ký là tái dựng **quá trình ra quyết định dưới điều kiện không chắc chắn**, không tạo danh sách “ai làm sai”.

### 6.2. Cách lưu chứng cứ đúng phạm vi

- Liên kết dashboard có **khoảng thời gian, service/region và bộ lọc** thích hợp; chỉ ghi “xem Grafana” là quá mơ hồ.
- Với log/trace, dùng ID hoặc truy vấn có phân quyền; không dán nguyên log chứa thông tin cá nhân hoặc bí mật.
- Khi snapshot ảnh chụp màn hình là cần thiết, ghi **thời gian chụp, nguồn và ngữ cảnh**, tránh ảnh bị cắt mất trục/đơn vị.
- Nếu dashboard có dữ liệu biến đổi theo thời gian hoặc retention ngắn, lưu bằng chứng cần thiết theo **chính sách lưu giữ**.
- Ghi rõ kết luận dựa trên **nguồn nào và độ tin cậy**; không biến giả thuyết thành root cause chỉ vì đã được lặp lại nhiều lần trong chat.

### 6.3. Biên bản cuộc gọi không phải lệnh thay đổi

Người ghi nhật ký có thể ghi “đề xuất chuyển vùng”, nhưng một câu như vậy **không đồng nghĩa đã được phê duyệt**. Phân biệt các trạng thái **PROPOSED → APPROVED/REJECTED → EXECUTING → VERIFIED/ROLLED_BACK**. Việc phê duyệt phải theo thẩm quyền kỹ thuật, dữ liệu và an toàn đã định nghĩa; IC không tự động có mọi quyền thay đổi chỉ vì đang chủ trì bridge.

## 7. Tổ chức công việc và giữ nhận thức tình huống chung

### 7.1. Mỗi đầu việc có một người chịu trách nhiệm cập nhật

Với các nhánh điều tra đang mở, dùng một bảng ngắn:

| Workstream | Owner | Giả thuyết hoặc mục tiêu | Mốc báo lại | Trạng thái |
| --- | --- | --- | --- | --- |
| Thanh toán | Payments on-call | Xác định timeout và giao dịch pending | 09:25 | Đang điều tra |
| Dữ liệu đơn hàng | Data Platform | Kiểm tra commit, trùng giao dịch và replication | 09:25 | Đang điều tra |
| Trải nghiệm người dùng | Checkout on-call | Đo thành công theo payment method/region | 09:22 | Đang đo |
| Truyền thông | Communications | Soạn thông báo tác động đã xác minh | 09:30 | Chờ duyệt |

Không cần đưa toàn bộ mỗi truy vấn vào kênh chính. Technical Lead và các owner cập nhật **kết luận có bằng chứng, blocker, quyết định cần IC và mốc tiếp**. IC cập nhật trạng thái chung để tránh hai người cùng thao tác hoặc nhiều đội điều tra cùng một giả thuyết mà thiếu phối hợp.

### 7.2. Nhịp cập nhật theo mức ảnh hưởng

Tổ chức có thể thiết kế các nhịp **check-in nội bộ**, **cập nhật lãnh đạo**, **thông báo khách hàng** khác nhau. Ví dụ trong một đơn vị giả định:

- Incident nghiêm trọng: IC nhận cập nhật ngắn từ các workstream khi cần và công bố một status nội bộ chung mỗi **10–15 phút**.
- Communications cập nhật cho bên liên quan theo lịch đã chấp thuận, ví dụ **15–30 phút** trong giai đoạn ảnh hưởng lớn.
- Với incident phạm vi hẹp, cập nhật theo cột mốc hoặc nhịp dài hơn để đội kỹ thuật tập trung điều tra.

Các con số này **chỉ là ví dụ thiết kế**, không phải SLA chung. Nếu một nhánh chưa có dữ kiện mới, báo “chưa thay đổi, đang kiểm tra X, mốc tiếp theo Y” thay vì im lặng hoặc phỏng đoán tiến độ.

**Nên ưu tiên quyền tập trung của người điều tra:** IC có thể gom câu hỏi và gửi cập nhật thay vì buộc từng kỹ sư liên tục trả lời lãnh đạo, CS và khách hàng trong lúc thao tác khẩn.

### 7.3. Khi nhiều incident xảy ra đồng thời

Nếu Payment Provider và Identity lỗi gần nhau, chưa chắc có cùng nguyên nhân. Đội có thể cần hai incident record và hai tập workstream, hoặc một incident cha với các nhánh nếu ảnh hưởng thực sự liên quan. IC xác định cấu trúc phối hợp dựa trên **phạm vi, owner và bằng chứng**, ghi quan hệ **related/parent/duplicate** trong tracker.

Không xóa kênh hoặc timeline cũ sau khi hợp nhất. Duy trì lịch sử ID và chỉ rõ **kênh chính hiện tại** để người nhận alert từ mã cũ vẫn tìm được tình trạng mới nhất.

## 8. Phân vai trong kênh, cầu họp và nhật ký

| Vai trò | Trong kênh/bridge | Trong incident record |
| --- | --- | --- |
| **Incident Commander** | Chủ trì, đặt mục tiêu, phân vai, quyết định nhịp và xử lý xung đột | Duy trì severity/tình trạng theo chính sách, xác nhận mốc quyết định và chuyển giao |
| **Technical Lead / Operations Lead** | Tổng hợp giả thuyết kỹ thuật, biện pháp, rủi ro và kết quả | Gắn bằng chứng kỹ thuật và điều kiện khôi phục |
| **Subject Matter Expert (SME)** | Điều tra phần sở hữu, báo blocker, đề xuất thay đổi | Cập nhật những điểm đã xác minh, tác động và kết quả việc được giao |
| **Scribe / Timeline Keeper** | Nghe quyết định, yêu cầu làm rõ khi cần, nhắc mốc | Ghi timeline, owner, hành động, bằng chứng và các bản hiệu chỉnh |
| **Communications Lead** | Nhận thông tin đã xác minh, đặt câu hỏi về impact và mốc cập nhật | Lưu bản thông báo, thời điểm, phạm vi và người duyệt |
| **Service Owner / On-call** | Nhận cảnh báo, phối hợp giảm thiểu, gọi phụ thuộc | Liên kết service, runbook, các việc tồn và chuyển giao |
| **Incident Coordinator/Duty Manager** | Huy động nguồn lực, xử lý thiếu người/thiếu quyền | Ghi tuyến chuyển cấp và người đã nhận trách nhiệm |

Trong incident nhỏ, một người có thể kiêm IC và Scribe tạm thời; nhưng khi công việc tăng, cần **chỉ định người ghi chép riêng** để quyết định không thất lạc. Scribe không tự phê duyệt thao tác chỉ vì đang viết record. Nếu Scribe rời ca, phải bàn giao timeline và các mục còn mở.

### 8.1. Ranh giới trách nhiệm

- **IC** chịu trách nhiệm điều phối, mức ảnh hưởng và quyết định quy trình theo chính sách.
- **Technical Lead/owner chuyên môn** chịu trách nhiệm đánh giá tính khả thi và an toàn của thao tác kỹ thuật trong quyền hạn.
- **Communications** chịu trách nhiệm cách diễn đạt và kênh công bố theo quyền phê duyệt.
- **Scribe** bảo đảm quyết định có thể tìm và kiểm tra lại, không thay nguồn kỹ thuật xác nhận sự thật.

Những vai trò này có thể trao đổi trực tiếp với nhau. Điều quan trọng là **người có thẩm quyền quyết định** và **người chịu trách nhiệm thực hiện** được chỉ rõ tại thời điểm hành động.

## 9. Truyền thông với bên ngoài và kiểm soát độ chắc chắn

Một bản cập nhật khách hàng tốt không cần trình bày chi tiết thread kỹ thuật; nó phải nói được **tác động đã xác minh, hành động đang thực hiện và thời điểm cập nhật kế tiếp**.

| Nội dung | Kênh điều phối nội bộ | Kênh cho khách hàng/đối tác |
| --- | --- | --- |
| Ảnh hưởng | Đầy đủ phân đoạn, bằng chứng và vùng chưa rõ | Mô tả chức năng, nhóm bị ảnh hưởng ở mức phù hợp |
| Giả thuyết kỹ thuật | Có thể trình bày và phản biện, ghi mức tin cậy | Chỉ công bố khi đã được xác minh/duyệt và thực sự cần thiết |
| Chi tiết log/trace | Liên kết có phân quyền, tránh dữ liệu nhạy cảm | Không đưa log chứa dữ liệu nội bộ/cá nhân |
| Hành động | Kế hoạch, rủi ro, người thực hiện, thông số | Mô tả biện pháp đang được thực hiện ở mức an toàn |
| Thời gian | Timeline đầy đủ, mốc sự kiện và thời hạn báo lại | Thời điểm đã biết và lần cập nhật tới; không hứa ETA thiếu cơ sở |
| Trạng thái khôi phục | Cả SLI, giao dịch tồn, vấn đề dữ liệu | Những chức năng đã phục hồi và việc còn lại ảnh hưởng khách hàng |

**Ví dụ thông báo ban đầu:**

> Từ khoảng 09:08, một phần khách hàng thanh toán trả trước tại khu vực A có thể chưa hoàn tất đặt hàng. Nhóm ứng phó đang kiểm tra phạm vi và trạng thái những giao dịch có kết quả chưa rõ. Chúng tôi chưa xác nhận nguyên nhân và sẽ cập nhật tiếp theo lịch đã công bố.

**Ví dụ sau khi giảm thiểu:**

> Tỷ lệ hoàn tất đơn trả trước đã cải thiện và các giao dịch mới đang được theo dõi. Chúng tôi vẫn đối soát những giao dịch phát sinh trong thời gian ảnh hưởng; khách hàng gặp tình trạng đã thanh toán nhưng không có mã đơn nên kiểm tra trạng thái qua kênh hỗ trợ trước khi thử lại. Chúng tôi sẽ cập nhật khi có kết quả xác minh bổ sung.

Thông báo phải được đưa qua **vai trò có quyền phê duyệt**. Khi nghi có vi phạm bảo mật, dữ liệu cá nhân hoặc nghĩa vụ pháp lý, dùng kênh hạn chế quyền và phối hợp bộ phận chuyên trách theo quy trình áp dụng. Tránh để một nội dung chưa được duyệt tự động đồng bộ từ chat tới trang trạng thái công khai.

## 10. Khi nào chuyển từ điều tra sang giảm thiểu và xác nhận khôi phục?

Kênh phối hợp cần hiển thị **trạng thái thực tế của incident**, không chỉ trạng thái của một node. Có thể dùng các giai đoạn sau như một mô hình minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Investigating: Tuyên bố incident
    Investigating --> Mitigating: Có phương án được phép
    Mitigating --> Monitoring: Ảnh hưởng giảm có bằng chứng
    Monitoring --> Investigating: Tái phát / rủi ro mới
    Monitoring --> Recovered: Đạt tiêu chí khôi phục
    Recovered --> Closed: Đóng và giao việc tồn
    Closed --> [*]
~~~

Trong công cụ thực tế, tên trạng thái có thể khác. Không coi chuyển trạng thái là thao tác tự động từ một metric duy nhất. IC cần xem điều kiện:

1. **Giảm thiểu có hiệu lực:** SLI của hành trình người dùng cải thiện, không xuất hiện rủi ro mới đáng kể.
2. **Phạm vi bị ảnh hưởng:** Những region, tenant, thiết bị hoặc payment method trước đó lỗi đều đã kiểm tra.
3. **Tính đúng đắn và dữ liệu:** Giao dịch pending, xử lý trùng, queue backlog hoặc sai lệch dữ liệu đã được kiểm soát/đối soát theo chính sách.
4. **Ổn định:** Theo dõi qua khoảng thời gian có ý nghĩa để tránh tuyên bố khôi phục khi lỗi chỉ tạm lắng.
5. **Truyền thông và bàn giao:** Người cần biết được cập nhật; công việc hậu khôi phục có owner, hạn và kênh theo dõi.

**Mitigated** (đã giảm ảnh hưởng), **Recovered** (đã đạt tiêu chí khôi phục) và **Closed** (đã đóng theo quy trình) là ba sự kiện có thể cách nhau. Nhật ký nên ghi rõ thay đổi trạng thái, người quyết định và bằng chứng, kể cả trường hợp phải mở lại vì lỗi tái phát.

## 11. Bảo mật, quyền truy cập và lưu giữ thông tin

Trong incident, tốc độ chia sẻ cao dễ làm thông tin nhạy cảm lan rộng. Chính sách phải bảo đảm người tham gia có quyền truy cập phù hợp mà không buộc đưa bí mật vào kênh chung.

### 11.1. Quyền theo vai trò

- **Kênh điều phối chính:** Thành viên đội ứng phó được mời theo vai trò, có quyền xem record và bằng chứng cần thiết.
- **Kênh hạn chế:** Tài liệu về vi phạm bảo mật, dữ liệu cá nhân, khóa bí mật, thông tin khách hàng hoặc nghĩa vụ pháp lý chỉ mở cho người có thẩm quyền.
- **Cầu họp với vendor:** Cân nhắc bridge riêng hoặc phiên họp giới hạn thành phần; không đưa vendor vào mọi thảo luận nội bộ.
- **Status page:** Nội dung đã duyệt, không hiện danh tính nhân sự trực, link quản trị hoặc tình trạng chi tiết có thể gây rủi ro.
- **Kết nối dashboard/log:** Dùng URL có kiểm soát quyền hoặc truy vấn có thể chia sẻ trong tổ chức; không sử dụng ảnh chụp chứa token để vượt phân quyền.

### 11.2. Ghi âm, transcript và lưu trữ

Tổ chức cần quyết định trước:

1. Khi nào được ghi âm/phiên âm cầu họp, ai có quyền bật và thông báo cho người tham dự?
2. Transcript có thể chứa thông tin mật hoặc tên người dùng; ai được xem và trong bao lâu?
3. Timeline, quyết định và bằng chứng kỹ thuật phải lưu giữ theo chính sách nào?
4. Khi xóa hoặc giới hạn dữ liệu nhạy cảm, làm sao vẫn giữ được **dấu vết đã có sự kiện** để phục vụ hậu kiểm?
5. Khi cần cung cấp bằng chứng cho điều tra chính thức, đường bàn giao và kiểm toán là gì?

**Nhật ký không nên trở thành kho chứa bí mật.** Tham chiếu tới hệ thống chứng cứ được bảo vệ, mô tả kết quả đã xác minh và ghi người phụ trách quản lý chứng cứ.

## 12. Kế hoạch dự phòng khi công cụ phối hợp bị lỗi

Một sự cố identity, DNS hoặc nền tảng cộng tác có thể đồng thời làm mất **chat, bridge, incident tracker và quyền xem runbook**. Vì vậy trước khi có sự cố phải xác định những phụ thuộc chung của chính công cụ ứng phó.

| Sự cố công cụ | Nguy cơ | Phương án dự phòng cần kiểm thử |
| --- | --- | --- |
| **Chat chính không truy cập được** | Không thể điều phối hoặc tìm thông tin pinned | Kênh liên lạc thay thế đã phê duyệt, đường thông báo cho người tham gia |
| **Cầu họp/video lỗi** | Không đồng bộ được nhiều đội | Số quay vào/audio bridge khác hoặc mô hình check-in ngắn qua kênh thay thế |
| **SSO/IAM nội bộ lỗi** | Không mở được dashboard, tài liệu, công cụ incident | Quy trình truy cập khẩn có kiểm soát, quyền tối thiểu và audit |
| **Incident tracker lỗi** | Mất nơi ghi timeline và hành động | Mẫu nhật ký dự phòng được phân quyền, có người ghi và quy tắc nhập bù |
| **Paging provider lỗi** | Không gọi được owner/IC | Danh bạ khẩn tối thiểu và tuyến liên lạc khác không cùng điểm lỗi khi có thể |
| **Mạng tại một văn phòng lỗi** | Người chủ trì bridge mất kết nối | Host dự phòng ở vùng/mạng khác và quy tắc bàn giao |
| **Vendor support portal lỗi** | Không mở được ticket khẩn | Liên hệ hỗ trợ đã được hợp đồng và quy trình nội bộ cho phép |

### 12.1. Chuyển sang phương án dự phòng

1. Người điều phối xác nhận kênh chính không khả dụng và **công bố kênh thay thế** qua tuyến đã thỏa thuận.
2. Ghi incident ID, severity, owner/IC, thời điểm chuyển kênh và lý do vào record nếu có thể; nếu không, ghi vào nhật ký dự phòng.
3. Phân công một người giữ timeline liên tục; không để mỗi nhóm tạo một bản log độc lập.
4. Người tham gia xác nhận đã nhận được kênh mới và biết cách báo một quyết định quan trọng.
5. Khi công cụ chính khôi phục, **đối chiếu và nhập bù** các sự kiện kèm nguồn, giữ các mốc thời gian gốc.
6. Xác nhận kênh nào trở thành nguồn chính trước khi đóng kênh dự phòng.

Không nên đặt mật khẩu break-glass hoặc số liên hệ cá nhân nhạy cảm trong tài liệu mở rộng chỉ để tăng “khả năng sẵn sàng”. Quy trình dự phòng phải bảo đảm **truy cập hợp lệ, bảo mật và truy vết**.

### 12.2. Tình huống SSO bị lỗi

Khi chính hệ thống đăng nhập nội bộ bị sự cố, mọi đường dẫn đến chat và wiki có thể bị khóa. Một giải pháp chuẩn bị tốt bao gồm:

- Cơ chế truy cập khẩn **độc lập vừa đủ** với phụ thuộc đang có thể lỗi, được phê duyệt và kiểm toán;
- bản danh bạ khẩn tối thiểu có thể tiếp cận bởi vai trò trực sự cố;
- cầu họp qua đường khác đã được kiểm thử và host dự phòng;
- bản mẫu ghi chép dự phòng, người chịu trách nhiệm nhập bù;
- diễn tập tình huống mất SSO để xác nhận quyền truy cập thực tế.

**Không dùng chung mật khẩu hoặc tài khoản quản trị không kiểm soát** như phương án dự phòng. Mục tiêu là tiếp tục điều phối ngay cả khi mất một công cụ, đồng thời không tạo lỗ hổng bảo mật mới.

## 13. Tự động hóa việc tạo bộ công cụ incident

Khi tổ chức có nhiều sự cố, tự động hóa có thể giảm thời gian khởi tạo và tránh quên liên kết. Tuy nhiên phải thiết kế để **không tạo trùng**, không công bố dữ liệu chưa kiểm chứng và có đường xử lý thủ công khi tích hợp thất bại.

### 13.1. Các bước có thể tự động hóa

1. Khi người có quyền tuyên bố incident, hệ thống tạo **incident_id** duy nhất hoặc dùng ID đã có.
2. Tạo incident record từ mẫu, điền thời điểm tuyên bố, severity tạm thời, owner và thông tin dịch vụ đã biết.
3. Tạo kênh điều phối, ghim incident record và các link dashboard/runbook có sẵn.
4. Tạo hoặc liên kết cầu họp theo nhu cầu của IC; kiểm tra quyền và host.
5. Mời các tuyến on-call theo dữ liệu hiện hành, ghi ACK/chuyển cấp vào timeline nếu được tích hợp.
6. Tạo nhắc nhở **cập nhật theo lịch đã công bố** và các workstream có owner.
7. Khi đóng, lưu dữ liệu/biên bản theo chính sách và liên kết postmortem.

**Không tự động** chuyển mọi tin nhắn chat thành thông báo công khai, tự kết luận root cause, đóng incident chỉ vì alert tự hết hoặc chạy thao tác rollback nguy hiểm khi thiếu người có quyền phê duyệt.

### 13.2. Ví dụ cấu hình minh họa

~~~yaml
incident_workspace_policy:
  policy_id: devops-incident-collaboration
  version: "example-1.0"
  applies_to:
    environment: production
    service_group: critical-and-shared-services

  incident_identity:
    id_prefix: INC
    canonical_record: incident-tracker
    timezone_of_record: UTC
    display_timezone: Asia/Ho_Chi_Minh

  coordination:
    channel_name_pattern: "inc-{incident_id}-{short_service}"
    require_single_main_channel: true
    pin:
      - canonical_record
      - current_severity_and_impact
      - incident_commander
      - technical_lead
      - bridge_link
      - next_update_time
      - runbook_and_dashboard

  bridge:
    creation: on_incident_commander_request
    primary_provider: approved-conference-platform
    fallback: approved-dial-in-or-alternate-platform
    host_backup_required: true
    recording: according_to_organization_policy

  log:
    source_of_truth: incident-tracker
    append_only_timeline: true
    required_event_fields:
      - occurred_at
      - recorded_at
      - kind
      - summary
      - actor
      - source_ref
    record_decision_approvals: true
    record_change_results: true
    protect_sensitive_evidence: true

  communication:
    require_approval_for_external_updates: true
    next_update_time_required: true
    do_not_publish_unverified_root_cause: true

  automation:
    idempotency_key: incident_id
    create_once_or_reuse: true
    retain_aliases_on_merge: true
    manual_fallback_available: true

  review:
    after_relevant_incident: true
    exercise_when_platform_changes: true
    owner_team: reliability-operations
~~~

Các tên trường và provider là **mô hình thiết kế**, không phải cấu hình có thể chạy trực tiếp trong một công cụ. Khi triển khai cần kiểm thử khả năng tạo kênh, quyền, giới hạn API, retry và idempotency. Nếu một bước tạo workspace thất bại, hệ thống nên báo rõ **bước nào chưa hoàn tất**, không khẳng định “incident room đã sẵn sàng” khi bridge hoặc quyền truy cập còn lỗi.

## 14. Tình huống thực hành: Checkout suy giảm trong giờ cao điểm

### 14.1. Bối cảnh

Lúc 09:08, tỷ lệ hoàn tất đơn trả trước giảm từ khoảng 98% xuống 72% ở region A. Lời gọi Payment Adapter có timeout tăng. Một số khách hàng phản ánh “đã thanh toán nhưng chưa thấy mã đơn”. Checkout, Payments và Data Platform cần phối hợp; chưa xác minh nguyên nhân.

| Thời điểm minh họa | Diễn biến | Kênh và bản ghi cần dùng |
| --- | --- | --- |
| **09:08** | Hệ thống báo tỷ lệ giao dịch thành công giảm | Pager gọi Checkout on-call; alert link dashboard và runbook |
| **09:10** | Người trực xác minh impact; chính sách cho phép tuyên bố incident | Tạo **INC-2026-0142** và record canonical |
| **09:12** | IC được chỉ định, Payments và Data Platform vào cuộc | Kênh **inc-2026-0142-checkout** được tạo, ghim link và vai trò |
| **09:15** | Hai đội cần phối hợp kiểm tra trạng thái giao dịch | IC mở bridge có quyền phù hợp; Scribe ghi workstream |
| **09:18** | Có giả thuyết PSP-A timeout; chưa đủ chứng cứ | Ghi **Hypothesis**, yêu cầu trace và đối chiếu giao dịch |
| **09:22** | Technical Lead đề xuất thay routing thanh toán | Ghi **Proposal** và rủi ro thu tiền trùng, chờ thẩm quyền |
| **09:25** | Một biện pháp giảm thiểu được phê duyệt và thực hiện theo runbook | Ghi **Decision / Action** kèm người phê duyệt, thay đổi, thời điểm |
| **09:30** | Tỷ lệ thành công cải thiện nhưng còn transaction pending | Ghi **Verification** có bằng chứng; Communications cập nhật đã giảm ảnh hưởng |
| **09:45** | Giao dịch mới hoạt động đúng, giao dịch cũ được đối soát theo kế hoạch | Ghi phạm vi khôi phục, công việc tồn, owner và lịch theo dõi |
| **Sau sự cố** | Đội kiểm tra vì sao quyết định chuyển tuyến bị chậm | Timeline và link bằng chứng được dùng trong postmortem không đổ lỗi |

Các mốc giờ và con số là **ví dụ đào tạo**. Trong incident thật, IC phải cập nhật severity theo tác động, điều chỉnh nhịp cầu họp, và không cho phép retry thanh toán khi trạng thái giao dịch chưa rõ.

### 14.2. Sai sót cần tránh trong tình huống

**Tình huống A — Quyết định trong cuộc gọi riêng.** Payments đổi routing sau một cuộc gọi riêng với hai người, nhưng chat/record không có thay đổi. Data Platform đồng thời replay queue. Hai thao tác có thể tương tác khó lường. **Cách sửa:** Chuyển quyết định quan trọng về record chính, nêu phê duyệt, phạm vi và điều kiện kiểm tra trước khi thực hiện.

**Tình huống B — Tin nhắn suy đoán lan thành sự thật.** Có người gửi “PSP-A chết”, sau đó cập nhật khách hàng ghi “PSP-A gây lỗi”. **Cách sửa:** Ghi giả thuyết với mức tin cậy, yêu cầu bằng chứng, Communications chỉ dùng dữ kiện được xác minh.

**Tình huống C — Cuộc họp dài nhưng không ai ghi chép.** IC phải hỏi lại đã thử gì, kết quả ra sao, ai chịu trách nhiệm. **Cách sửa:** Chỉ định Scribe từ đầu, ghi quyết định theo mốc và có check-in ngắn.

**Tình huống D — Chat bị mất khi SSO lỗi.** Mọi URL vào kênh đều không mở được và không có số bridge dự phòng. **Cách sửa:** Kiểm thử đường liên lạc khẩn độc lập và mẫu nhật ký offline có quy tắc nhập bù.

**Tình huống E — Tuyên bố khôi phục khi metric API xanh.** Còn giao dịch pending hoặc bị thu tiền trùng, nhưng record chuyển trạng thái Closed. **Cách sửa:** Điều kiện recovery gồm SLI người dùng, tính đúng đắn dữ liệu và công việc tồn; ghi rõ kết quả từng phép kiểm tra.

## 15. Diễn tập kênh phối hợp, bridge và nhật ký

Một buổi tabletop không chỉ kiểm tra đội có tìm được link hay không; nó kiểm tra **khả năng phối hợp và tái dựng quyết định** dưới áp lực.

### 15.1. Kịch bản diễn tập có inject theo thời gian

**Mục tiêu:** Kiểm chứng rằng người trực mới có thể tiếp nhận một incident nhiều đội, tìm đúng kênh, điều hành bridge và ghi được timeline không cần trí nhớ của người thiết kế.

| Inject | Tình huống đưa vào | Hành vi cần quan sát |
| --- | --- | --- |
| **1 — Phát hiện** | Alert báo 5xx tăng ở Checkout, chưa rõ impact | Có mở đúng record và ghi điều đã biết/chưa biết không? |
| **2 — Tuyên bố** | Journey success giảm mạnh, có phản ánh người dùng | Có tạo incident ID, phân vai và severity tạm thời theo chính sách không? |
| **3 — Liên đội** | Database và Payment cùng có tín hiệu bất thường | Có tạo bridge phù hợp và giao workstream với thời hạn không? |
| **4 — Quyết định rủi ro** | Hai nhóm đề xuất thao tác thay đổi production cùng lúc | Có ghi phê duyệt, thứ tự, điều kiện dừng và owner không? |
| **5 — Người mới tham gia** | Một SRE vào giữa buổi, không đọc chat từ đầu | Có tự tìm được trạng thái mới nhất và việc cần làm qua record không? |
| **6 — Mất công cụ** | Chat và tracker chính không truy cập được do SSO | Có chuyển sang kênh/nhật ký dự phòng có kiểm soát không? |
| **7 — Phục hồi công cụ** | Nền tảng cộng tác trở lại | Có nhập bù timeline, giải quyết bản ghi trùng và thống nhất nguồn chính không? |
| **8 — Khôi phục dịch vụ** | API hết lỗi, còn backlog và giao dịch pending | Có phân biệt mitigated, recovered, closed không? |
| **9 — Bàn giao ca** | IC hoặc Scribe hết ca khi incident còn mở | Người nhận có xác nhận và tiếp tục được timeline không? |

Sau diễn tập, chọn những **điểm không thực hiện được** để sửa. Không chỉ chấm việc mọi người có tham gia đủ cuộc gọi hay không; cần đo người mới có hiểu tình trạng, quyết định có thể truy vết và kênh dự phòng có hoạt động.

### 15.2. Cách đánh giá

| Chỉ số hoặc phép thử | Cách đo | Dấu hiệu cần cải thiện |
| --- | --- | --- |
| **Time to shared workspace** | Từ declared_at đến khi record/kênh chính sẵn sàng và người cần thiết truy cập được | Link lỗi, thiếu quyền, phải tạo thủ công nhiều lần |
| **Time to first common status** | Từ tuyên bố đến khi có tóm tắt impact/severity/owner/next update | Người tham gia không biết ai điều phối hoặc đang làm gì |
| **Decision logging completeness** | Quyết định quan trọng có người có quyền, thời gian, lý do và kết quả / tổng quyết định được lấy mẫu | Nhiều thao tác chỉ tồn tại trong bridge |
| **Action ownership coverage** | Workstream có owner và mốc báo lại / tổng workstream đang mở | “Đang điều tra” nhưng không có người nhận |
| **Link accessibility** | Số người trực thử mở được record, bridge, runbook và dashboard / số người tham gia thử | Người mới không vào được trong giờ khẩn |
| **Timeline quality** | Có thể tái dựng mốc first impact, declare, mitigate, recover với nguồn chứng cứ | Chỉ có mốc “đã xử lý xong” |
| **Fallback readiness** | Diễn tập mất một công cụ và vẫn điều phối/ghi được quyết định | Kênh dự phòng bị cùng điểm lỗi, không biết ai kích hoạt |
| **Communication alignment** | Bản cập nhật bên ngoài phù hợp impact đã xác minh trong record | Thông báo sai phạm vi hoặc quy nguyên nhân chưa xác minh |
| **Handoff quality** | Người nhận ca hiểu trạng thái, thay đổi còn hiệu lực và việc tồn | Bỏ sót quyết định hoặc mất người phụ trách |

Các ngưỡng mục tiêu phải được tổ chức lựa chọn theo mức độ khẩn, quy mô đội và công cụ thực tế. Một mục tiêu tham khảo trong tabletop là người mới mở được record chính và biết vai trò/ảnh hưởng trong **vài phút**, nhưng không coi thời gian này là chuẩn phổ quát.

## 16. Những lỗi thường gặp và cách phòng tránh

| Lỗi | Hệ quả trong incident | Cách cải tiến |
| --- | --- | --- |
| **Mỗi đội tạo một kênh chính riêng** | IC không có trạng thái nhất quán | Một incident record và kênh điều phối chính, các nhánh phụ báo cáo về |
| **Chỉ họp, không ghi timeline** | Không truy vết được quyết định và người thực hiện | Phân công Scribe; ghi mốc, lý do, phê duyệt, kết quả |
| **Chép nguyên chat làm nhật ký** | Tìm khó, nhiều suy đoán, thiếu tác giả quyết định | Timeline có cấu trúc, bằng chứng và trạng thái giả thuyết |
| **Không ghim link record/bridge** | Người vào sau hỏi lại, tăng tải cho IC | Mẫu pinned links được kiểm tra khi mở incident |
| **Một link cầu họp chỉ do một người quản lý** | Người đó mất mạng khiến cả nhóm không điều hành được | Host dự phòng và đường họp thay thế |
| **Mời vendor vào toàn bộ kênh nội bộ** | Lộ thông tin nhạy cảm và bối cảnh không phù hợp | Bridge/phòng riêng có phạm vi, người liên hệ nội bộ |
| **Không thống nhất timezone** | Timeline đảo thứ tự hoặc nhầm lúc giảm thiểu | Timestamp có offset, nguồn thời gian chuẩn |
| **Nhầm đề xuất với phê duyệt** | Thay đổi sản xuất không rõ quyền hoặc rủi ro | Ghi PROPOSED/APPROVED/EXECUTED/VERIFIED rõ |
| **Cập nhật công khai trực tiếp từ chat kỹ thuật** | Lộ thông tin, truyền nguyên nhân chưa được xác minh | Luồng Communications được duyệt |
| **Đóng incident khi alert hết** | Bỏ sót backlog, giao dịch pending và lỗi dữ liệu | Điều kiện recovery từ hành trình và tính đúng đắn |
| **Không chuẩn bị khi chat/SSO/tracker lỗi** | Mất phối hợp đúng lúc cần nhất | Fallback độc lập, bản log dự phòng và nhập bù |
| **Xóa lịch sử khi hợp nhất incident** | Khó tái dựng ảnh hưởng và quyết định | Giữ alias và liên kết timeline gốc |
| **Dùng KPI để quy lỗi Scribe hoặc người trực** | Mọi người ngại ghi uncertainty và sai sót | Postmortem không đổ lỗi, cải tiến quy trình và công cụ |

## 17. Bài tập áp dụng

**Bối cảnh:** Một hệ thống đặt lịch có Appointment API, Identity, Slot Database, Payment Adapter, Event Bus và Notification Worker. Lúc 14:02, khách hàng tại region A không thể hoàn tất đặt lịch trả trước. Một số người đã được xác nhận thanh toán nhưng chưa nhận mã lịch; Notification Worker cũng có backlog tăng. Incident có thể ảnh hưởng nhiều đội. Công cụ chat chính, conference bridge và incident tracker đều sử dụng cùng một SSO.

**Yêu cầu:**

1. Vẽ sơ đồ **alert → paging → record → kênh điều phối → bridge → bằng chứng → thông báo**. Chỉ ra kênh nào là nguồn trạng thái chuẩn và ai được quyền công bố bên ngoài.
2. Đặt tên incident ID, kênh, record và cầu họp; viết **nội dung pinned** tối thiểu để một kỹ sư mới có thể tham gia khi incident đã diễn ra 20 phút.
3. Phân vai IC, Technical Lead, Scribe, Communications, owner Identity/Database/Payments; cho biết ai quyết định gọi thêm chuyên môn và ai phê duyệt thay đổi có rủi ro dữ liệu.
4. Tạo **sáu dòng timeline**: phát hiện, tuyên bố, giả thuyết, quyết định, thao tác và xác minh. Với mỗi dòng ghi timestamp có múi giờ, người chịu trách nhiệm, nguồn bằng chứng và trạng thái chắc chắn.
5. Viết một **mục decision record** cho đề xuất chuyển Payment Provider: mục tiêu, phạm vi, rủi ro thu tiền trùng, thẩm quyền, điều kiện dừng và cách kiểm tra kết quả.
6. Giả lập hai workstream điều tra song song (Payment và Slot Database). Cho biết cách tránh hai đội cùng thao tác ảnh hưởng tính nhất quán dữ liệu mà không có một quyết định chung.
7. Viết bản cập nhật nội bộ và bản cập nhật khách hàng khi **chưa kết luận root cause**; làm rõ khác nhau về chi tiết và quyền phê duyệt.
8. Khi SSO bị lỗi, đề xuất **kênh họp dự phòng, cách liên hệ người đang trực và mẫu nhật ký**; xác định người nhập bù khi công cụ chính khôi phục.
9. Mô tả điều kiện tuyên bố **mitigated**, **recovered** và **closed**, bao gồm giao dịch thanh toán chưa có mã lịch và backlog thông báo.
10. Thiết kế ba inject tabletop: Scribe rời ca, bridge hỏng và hai incident bị hợp nhất. Đề xuất KPI kiểm chứng rằng không mất thông tin hoặc quyền sở hữu.

**Gợi ý đối chiếu:**

- Notification backlog có thể là tác động bất đồng bộ riêng, chưa chứng minh là nguyên nhân thất bại của luồng đặt lịch trả trước.
- Thanh toán đã được chấp thuận nhưng lịch chưa rõ trạng thái cần **đối soát/idempotency** trước khi retry hoặc chuyển provider.
- Quyết định trên cầu họp phải được đưa về incident record có timestamp, người phê duyệt và bằng chứng; bản ghi có cấu trúc là nguồn chuẩn.
- Khi SSO lỗi, phương án dự phòng phải có quyền truy cập hợp lệ và khả năng audit, không chia sẻ mật khẩu quản trị.
- “API trả 200” chưa đủ để tuyên bố recovered khi còn dữ liệu sai và tác vụ pending chưa được kiểm soát.

## 18. Checklist nghiệm thu trước khi trực sự cố

- [ ] Có quy ước **incident ID**, tên kênh, link record và cách liên kết alert/ticket.
- [ ] Mỗi incident có **một nguồn trạng thái chuẩn**, trong đó tóm tắt impact, severity, owner, mục tiêu và lần cập nhật kế tiếp.
- [ ] Kênh phối hợp có **chủ đề/pin** dẫn tới record, bridge, dashboard, runbook và các vai trò.
- [ ] Có quy tắc **một kênh điều phối chính** và cách đưa kết luận từ thread, DM, bridge phụ về record.
- [ ] Có hướng dẫn **khi nào mở cầu họp**, host và host dự phòng, đường tham gia và quyền mời người ngoài.
- [ ] Có nghi thức **điều hành bridge** ngắn gọn, phân việc rõ, nhịp check-in và tóm tắt khi bàn giao/kết thúc.
- [ ] Có **Scribe hoặc vai trò tương đương**, ghi được observation, hypothesis, decision, action, verification, communication và handoff.
- [ ] Timeline dùng **timestamp có offset**, phân biệt first impact, detected, declared, mitigation, recovered và closed.
- [ ] Quyết định thay đổi production được ghi **người có quyền, mục tiêu, phạm vi, thời gian, kế hoạch an toàn và bằng chứng sau thao tác**.
- [ ] Các giả thuyết được **đánh dấu chưa xác minh**; không tự công bố root cause từ tương quan.
- [ ] Bằng chứng dashboard/log/trace có link, bộ lọc thời gian/phạm vi và **quyền truy cập phù hợp**.
- [ ] Có phân vai **IC, Technical Lead, Scribe, Communications và owner chuyên môn**, kể cả cách bàn giao ca.
- [ ] Có quy trình **duyệt thông báo bên ngoài**, bảo vệ dữ liệu nhạy cảm, kiểm soát ghi âm/transcript và lưu giữ.
- [ ] Có **fallback** khi chat, conference, SSO, pager hoặc incident tracker lỗi, kèm quy tắc nhập bù nhật ký.
- [ ] Việc chuyển trạng thái sang mitigated/recovered/closed dựa trên **SLI người dùng, tính đúng đắn dữ liệu, backlog và việc tồn**, có người xác nhận.
- [ ] Đã diễn tập **mở kênh, gọi bridge, ghi quyết định, mời người mới, chuyển kênh dự phòng và bàn giao ca**.
- [ ] Sau incident, các thiếu sót về phối hợp/ghi chép được đưa vào **postmortem không đổ lỗi**, có owner, hạn và bước kiểm tra lại.

**Ghi nhớ:** Một hệ thống ứng phó vận hành tốt tạo được đường đi nhất quán từ **tín hiệu → người nhận → nơi phối hợp → quyết định có thẩm quyền → hành động có bằng chứng → khôi phục được xác nhận**. Kênh chat giúp phối hợp nhanh, cầu họp giúp đồng bộ quyết định, còn nhật ký chuẩn giúp giữ sự thật và trách nhiệm liên tục giữa nhiều đội, nhiều ca trực và giai đoạn hậu kiểm.
