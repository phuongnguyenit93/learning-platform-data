# Kế hoạch xử lý và theo dõi rủi ro

> **Chương:** Đánh giá rủi ro privacy  
> **Phạm vi:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa dữ liệu, thông báo minh bạch, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Bài học tập trung vào cách **chuyển kết quả nhận diện, đánh giá rủi ro thành biện pháp cụ thể, bằng chứng kiểm chứng và hoạt động giám sát liên tục**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của **kế hoạch xử lý rủi ro privacy (privacy risk treatment plan)** và phân biệt kế hoạch với danh sách vấn đề hoặc bảng chấm điểm rủi ro.
2. Phân biệt **rủi ro ban đầu, kiểm soát hiện có, rủi ro còn lại, rủi ro mục tiêu**, cùng vai trò của chủ sở hữu rủi ro và người thực hiện biện pháp.
3. Chọn và giải thích phương án **tránh, giảm thiểu, thay đổi/chia sẻ một phần rủi ro hoặc chấp nhận rủi ro còn lại** trong giới hạn trách nhiệm và quy định áp dụng.
4. Thiết kế biện pháp bảo vệ cụ thể trên chuỗi **thu thập → sử dụng/suy luận → chia sẻ → lưu giữ → thực hiện quyền → xóa/khôi phục**.
5. Xác định **hành động, trách nhiệm, thời hạn nội bộ, nguồn lực, điều kiện nghiệm thu, bằng chứng và mức rủi ro còn lại**.
6. Dùng chỉ số **KRI/KCI**, kiểm thử, cảnh báo, sự kiện kích hoạt đánh giá lại và quy trình báo cáo/chuyển tuyến để theo dõi rủi ro sau triển khai.
7. Ra quyết định **go / conditional go / no-go** có căn cứ và nhận biết khi nào cần đánh giá tác động, tham vấn hoặc biện pháp pháp lý bổ sung theo quy định áp dụng.

## 1. Tình huống mở đầu: bảng rủi ro “Đỏ” nhưng không ai biết phải làm gì

Một nền tảng học trực tuyến mở tính năng **gợi ý bài ôn** từ lịch sử học tập. Đội dự án đã nhận diện ba rủi ro:

- **R-01 — Thu thập quá mức:** event gửi tới dịch vụ phân tích gồm email và mã thiết bị dù chức năng chỉ cần mã tham chiếu cùng trạng thái bài.
- **R-02 — Mục đích sử dụng tiếp không rõ:** kết quả dự đoán “cần hỗ trợ” có thể được xuất cho nhóm tiếp thị.
- **R-03 — Dữ liệu không kết thúc vòng đời:** hồ sơ đã xóa ở database chính có thể bị tái tạo từ queue hoặc backup.

Trong một bảng tính, cả ba được tô màu đỏ và cột ghi chú viết **“Cần tuân thủ privacy”**. Một tháng sau, không có thay đổi nào được triển khai: kỹ thuật nghĩ nhóm pháp lý sẽ xử lý, nhóm pháp lý nghĩ kỹ thuật sẽ bổ sung kiểm soát, còn product vẫn muốn phát hành đúng lịch.

Một **kế hoạch xử lý rủi ro** phải trả lời được các câu hỏi mà bảng chấm điểm không trả lời:

> Rủi ro ảnh hưởng tới **ai**, do **luồng dữ liệu nào**, biện pháp nào sẽ **làm thay đổi rủi ro**, **ai thực hiện**, **trước khi nào**, **kiểm chứng bằng gì**, **ai được phê duyệt** và **điều gì xảy ra nếu biện pháp thất bại**?

Mục tiêu không phải biến mọi ô đỏ thành xanh trên báo cáo. Mục tiêu là **giảm hoặc ngăn những tác động không phù hợp đến cá nhân**, có thể chứng minh biện pháp hoạt động và quản lý phần rủi ro còn lại một cách có trách nhiệm.

## 2. Các khái niệm trọng tâm

### 2.1. Rủi ro privacy luôn cần góc nhìn của cá nhân

Trong đánh giá quyền riêng tư, rủi ro cần được diễn đạt từ **sự kiện xử lý dữ liệu** dẫn đến **hậu quả có thể xảy ra đối với người có dữ liệu**.

Ví dụ:

> “SDK ghi nhận hành vi và gửi định danh thiết bị cho bên nhận ngoài mục đích người dùng dự đoán; người học có thể bị theo dõi hoặc phân nhóm ngoài kỳ vọng, ảnh hưởng đến quyền tự chủ và kiểm soát thông tin của họ.”

Đây là câu mô tả rủi ro cụ thể hơn:

> “Không tuân thủ chính sách — mức độ cao.”

Rủi ro pháp lý, uy tín và tổn thất tài chính của tổ chức có thể là các hệ quả bổ sung. Tuy nhiên, **không được dùng chi phí đối với tổ chức để thay thế đánh giá tác động lên cá nhân**.

### 2.2. Một câu rủi ro tốt có bốn phần

| Thành phần | Câu hỏi | Minh họa |
| --- | --- | --- |
| **Nguồn / nguyên nhân** | Điều gì trong thiết kế hay vận hành tạo điều kiện rủi ro? | Payload sự kiện chứa email ở nhiều consumer |
| **Sự kiện rủi ro** | Điều gì có thể xảy ra? | Bản sao dữ liệu được gửi hoặc dùng ngoài mục đích |
| **Cá nhân bị ảnh hưởng** | Ai có dữ liệu và ở phạm vi nào? | Người học dùng tính năng gợi ý |
| **Hậu quả** | Điều gì có thể ảnh hưởng quyền, tự chủ, công bằng hoặc an toàn? | Theo dõi ngoài kỳ vọng, lộ lịch học, suy luận sai |

Khung viết gợi ý:

> **Do** [nguyên nhân/điểm yếu], **khi** [sự kiện], **dữ liệu của** [nhóm cá nhân] **có thể** [bị xử lý không phù hợp], **dẫn đến** [hậu quả cụ thể].

Không cần dự đoán chắc chắn sự cố sẽ xảy ra. Một rủi ro được xác định để **ngăn hoặc giảm tác động có thể xảy ra**, chứ không phải khẳng định đã có vi phạm.

### 2.3. Rủi ro ban đầu, hiện tại và còn lại

| Thuật ngữ | Nghĩa |
| --- | --- |
| **Inherent risk (rủi ro vốn có/ban đầu)** | Mức rủi ro xem xét trước các biện pháp kiểm soát liên quan, theo phương pháp đã chọn |
| **Existing controls (kiểm soát hiện có)** | Biện pháp được xác minh đang hoạt động, không chỉ nằm trong kế hoạch |
| **Current/residual risk (rủi ro còn lại hiện tại)** | Rủi ro còn lại sau các kiểm soát **thực tế đã có** |
| **Target residual risk (rủi ro mục tiêu)** | Mức muốn đạt sau các hành động dự kiến, chưa phải kết quả đã đạt |
| **Risk treatment** | Những hành động làm thay đổi xác suất, mức tác động, phạm vi hoặc khả năng phục hồi |
| **Risk owner** | Người chịu trách nhiệm theo dõi, điều phối và quyết định/chuyển tuyến trong thẩm quyền |
| **Control owner / action owner** | Người triển khai, vận hành hoặc kiểm chứng biện pháp cụ thể |
| **Risk acceptance** | Quyết định có thẩm quyền về phần rủi ro còn lại, khi việc chấp nhận được phép |

Không chấm một rủi ro thành “đã giảm” chỉ vì đã tạo ticket sửa lỗi. **Rủi ro mục tiêu** chỉ trở thành **rủi ro còn lại được xác nhận** sau khi biện pháp được triển khai, kiểm thử và đánh giá lại.

## 3. Đầu vào của kế hoạch xử lý

Đánh giá rủi ro nên tạo ra **đủ ngữ cảnh để hành động**. Một risk item tối thiểu cần:

1. Mục đích xử lý và chức năng nghiệp vụ.
2. Nhóm người có dữ liệu, đặc điểm dễ bị ảnh hưởng nếu liên quan.
3. Nguồn, loại, độ chi tiết và khả năng liên kết dữ liệu.
4. Hệ thống, người nhận, khu vực xử lý, bản sao và đường lưu/xóa.
5. Sự kiện rủi ro, nguyên nhân và tác động đến cá nhân.
6. Kiểm soát hiện có cùng bằng chứng xác nhận.
7. Đánh giá khả năng xảy ra, mức tác động và độ bất định.
8. Điều kiện pháp lý, hợp đồng và yêu cầu tổ chức cần xem xét.
9. Những phương án xử lý có thể lựa chọn cùng hiệu quả kỳ vọng.
10. Phần rủi ro còn lại và người chịu trách nhiệm phê duyệt, theo dõi.

### 3.1. Gắn rủi ro với bản đồ dữ liệu

Không thể điều phối biện pháp xóa dữ liệu tại các điểm không biết đang lưu dữ liệu. Tương tự, không thể giảm rủi ro chia sẻ nếu không biết SDK hoặc nhà cung cấp nào nhận những trường nào.

~~~~mermaid
flowchart TD
    U[Người học] --> UI[Ứng dụng]
    UI --> DB[(Tài khoản / tiến độ)]
    UI --> SDK[SDK phân tích]
    DB --> Q[(Queue / retry / DLQ)]
    Q --> WH[(Kho phân tích)]
    WH --> ML[Mô hình gợi ý / suy luận]
    ML --> O[Đầu ra gắn tài khoản]
    O --> BI[Báo cáo / người được xem]
    DB --> CA[(Cache / replica)]
    DB --> BK[(Backup)]
    SDK --> V[Nhà cung cấp]
    Q --> MAP[Data map / risk register]
    WH --> MAP
    BI --> MAP
    CA --> MAP
    BK --> MAP
    V --> MAP
    MAP --> ACT[Kế hoạch xử lý theo từng luồng]
~~~~

Các mũi tên chỉ luồng **giả định** phục vụ học tập. Trong hệ thống thật, phải đối chiếu request, schema, quyền truy cập, cấu hình, retention, hợp đồng và bản export. Không coi sự hiện diện của một thành phần trong sơ đồ là bằng chứng nó đang nhận dữ liệu.

### 3.2. Dữ liệu gián tiếp và dữ liệu suy luận

Risk treatment plan không nên chỉ theo dõi tên, email và số điện thoại. Mã thiết bị, IP, lịch hoạt động, embedding, điểm dự đoán và nhãn phân nhóm cũng có thể liên kết đến cá nhân. Giả danh hoặc mã hóa **không tự đồng nghĩa ẩn danh**.

Nếu mô hình dự đoán “người học có nguy cơ bỏ dở khóa”, hậu quả sai lệch có thể đến từ **bản thân dự đoán và cách nhân viên sử dụng**, ngay cả khi dữ liệu đầu vào chưa từng bị rò rỉ.

## 4. Cách ưu tiên rủi ro mà không biến điểm số thành sự thật tuyệt đối

Đánh giá thường sử dụng hai chiều:

- **Khả năng xảy ra (likelihood):** mức độ có thể phát sinh sự kiện trong điều kiện thực tế, xét tần suất, bề mặt tiếp xúc, điểm yếu và các biện pháp đang có.
- **Mức tác động (impact):** mức độ bất lợi có thể xảy ra cho cá nhân; gồm mất quyền tự chủ, lộ thông tin, phân biệt đối xử, tổn thất cơ hội hoặc khả năng khó khắc phục.

Có thể thêm **quy mô/số người ảnh hưởng, khả năng phát hiện, thời gian kéo dài và mức bất định**, nhưng không nên cộng mọi yếu tố thành một con số giả chính xác nếu chưa có phương pháp nhất quán.

### 4.1. Thang định tính minh họa

| Mức | Khả năng xảy ra — ví dụ mô tả | Tác động đến cá nhân — ví dụ mô tả |
| --- | --- | --- |
| **Thấp** | Cần nhiều điều kiện khó xảy ra; điểm chặn được kiểm chứng | Phạm vi hẹp, tác động có thể khắc phục và ít hệ quả |
| **Trung bình** | Có đường phát sinh khả thi; một số kiểm soát phụ thuộc quy trình | Có thể gây bất tiện hoặc ảnh hưởng quyền/lựa chọn đáng kể trong bối cảnh |
| **Cao** | Luồng hiện hữu dễ tạo sự kiện hoặc kiểm soát quan trọng còn thiếu | Có thể gây giám sát ngoài kỳ vọng, lộ dữ liệu nhạy cảm, mất cơ hội hoặc tác động lâu dài |

Thang trên **không phải bảng chuẩn pháp luật hoặc thước đo thống kê được hiệu chỉnh**. Tổ chức phải định nghĩa tiêu chí rõ, nhất quán và ghi lý do cho từng mức.

### 4.2. Vì sao hai rủi ro cùng điểm vẫn cần phản ứng khác nhau?

Rủi ro **SDK gửi dữ liệu sai bên nhận** có thể đòi hỏi chặn ngay outbound traffic. Rủi ro **thiếu hướng dẫn trong nội bộ về cách phản hồi quyền** có thể cần sửa quy trình, đào tạo và kiểm thử. Dù có cùng màu đỏ, biện pháp, mức độ khẩn cấp và khả năng khắc phục khác nhau.

Đặc biệt:

- **Thiếu điều kiện xử lý bắt buộc** không thể được giải quyết chỉ bằng chấp nhận một điểm rủi ro.
- Một tác động lớn tới nhóm dễ bị tổn thương có thể cần ưu tiên dù tần suất thấp.
- “Chưa có dữ liệu về sự cố” không có nghĩa sự cố khó xảy ra; có thể cơ chế quan sát đang thiếu.
- Rủi ro hiện tại và rủi ro mục tiêu phải được ghi **riêng**, tránh lẫn mục tiêu với kết quả.

## 5. Lựa chọn phương án xử lý rủi ro

Kế hoạch xử lý thường cân nhắc **tránh, giảm, chia sẻ/chuyển một phần, hoặc chấp nhận phần còn lại**. Đây là những lựa chọn quản trị, không phải quyền được bỏ qua nghĩa vụ bảo vệ dữ liệu.

### 5.1. Tránh rủi ro (avoid)

**Tránh** nghĩa là không tiến hành, dừng hoặc thay đổi hoạt động tạo rủi ro.

Ví dụ:

- Bỏ yêu cầu thu vị trí chính xác khi gợi ý bài học không cần vị trí.
- Không triển khai bảng xếp hạng công khai theo điểm suy luận của người học.
- Không bật SDK chưa xác định payload, mục đích hoặc điều kiện bên nhận.
- Dùng báo cáo tổng hợp thay vì xuất danh sách người học kèm hành vi chi tiết.

Đây thường là phương án mạnh khi **giá trị nghiệp vụ không đủ để biện minh cho rủi ro** hoặc hoạt động không đáp ứng điều kiện bắt buộc. Tránh không nhất thiết có nghĩa dừng toàn bộ sản phẩm; có thể **loại riêng trường, luồng, nhà cung cấp hoặc mục đích**.

### 5.2. Giảm thiểu (mitigate/reduce)

**Giảm** nghĩa là thay đổi xác suất hoặc tác động bằng các biện pháp được triển khai:

| Rủi ro | Biện pháp giảm ví dụ | Bằng chứng cần |
| --- | --- | --- |
| Event chứa quá nhiều PII | Thu gọn schema, bỏ email ở consumer không cần, allowlist trường | Payload test trước/sau, contract test và kiểm tra log |
| Nhân viên xem dữ liệu ngoài nhiệm vụ | RBAC/ABAC theo mục đích, kiểm tra tenant, giới hạn export | Negative tests, log phân quyền, bảng quyền duyệt |
| Dữ liệu bị dùng lại để tiếp thị | Tách purpose, quyền và pipeline; kiểm tra điều kiện xử lý | Ma trận mục đích, cấu hình consumer và thử thay lựa chọn |
| Dữ liệu tồn tại quá lâu | Retention theo nơi lưu, TTL/lifecycle, hạn chế bản sao | Kết quả job, đối soát DB/queue/backup/export |
| Score ML gây đánh giá sai | Kiểm tra nhãn, độ tin cậy, proxy, giám sát con người thực chất | Model card, thử sửa dữ liệu, kiểm tra quyết định |
| Yêu cầu xóa không tới vendor | Điều phối có trạng thái sent/acknowledged/verified | Sandbox test, xác nhận và quy trình xử lý lỗi |

Một biện pháp có thể giảm xác suất nhưng không giảm mức tác động. Ví dụ mã hóa có thể giảm rủi ro lộ thông tin khi mất thiết bị, nhưng **không giải quyết** mục đích thu thập quá mức hoặc quyết định sai do suy luận.

### 5.3. Chia sẻ/chuyển một phần rủi ro

Một số trách nhiệm thực hiện có thể được phân bổ qua hợp đồng, bảo hiểm hoặc chọn nhà cung cấp có năng lực bảo vệ phù hợp. Tuy nhiên:

- Chuyển công việc xử lý cho vendor **không tự chuyển hết trách nhiệm** của tổ chức theo luật hoặc quan hệ với cá nhân.
- Bảo hiểm không xóa được tác động lên người có dữ liệu.
- Chứng nhận bảo mật của nhà cung cấp không chứng minh mục đích, lựa chọn hoặc cơ sở xử lý của sản phẩm đã phù hợp.
- Vẫn cần hợp đồng/quy trình, phạm vi dữ liệu, quyền kiểm tra và cơ chế thực hiện yêu cầu.

Vì vậy, phương án này phải đi kèm **biện pháp giảm và giám sát**, không chỉ một dòng “đã giao đối tác chịu trách nhiệm”.

### 5.4. Chấp nhận rủi ro còn lại

Chỉ nên xem xét **chấp nhận** khi:

1. Hoạt động đã đáp ứng những **nghĩa vụ và điều kiện bắt buộc** áp dụng.
2. Những phương án tránh/giảm phù hợp đã được đánh giá và biện pháp cần thiết đã được triển khai.
3. Mức rủi ro còn lại được mô tả rõ về **cá nhân bị ảnh hưởng và hậu quả**.
4. Người có **thẩm quyền thực sự** phê duyệt theo quy trình, với lý do và phạm vi.
5. Có giới hạn thời gian/phạm vi rà soát và **ngưỡng theo dõi/chuyển tuyến** tương ứng.

**Không thể “accept risk” để hợp thức hóa hoạt động chưa có cơ sở xử lý, bỏ quyền của cá nhân hoặc từ chối biện pháp bắt buộc.** Khi còn rủi ro cao không thể giảm trong hoạt động có nghĩa vụ đánh giá/tư vấn bổ sung, cần thực hiện đúng bước pháp lý liên quan trước khi xử lý dữ liệu.

### 5.5. Phương án kết hợp

Một rủi ro thường cần nhiều biện pháp:

> **Thu quá nhiều event để phân tích:** bỏ trường không cần (tránh một phần) → giới hạn quyền và retention cho event còn lại (giảm) → kiểm tra vai trò vendor và hợp đồng (phân bổ trách nhiệm phù hợp) → đánh giá phần rủi ro còn lại và giám sát sau release.

Đừng chọn phương án xử lý dựa vào tên gọi. Hãy hỏi **biện pháp cụ thể nào làm thay đổi điều kiện tạo rủi ro và kết quả kiểm chứng là gì**.

## 6. Viết kế hoạch xử lý có thể thực thi

Một action item cần đủ chi tiết để người khác thực hiện và kiểm tra, không phụ thuộc người viết ban đầu.

### 6.1. Mẫu một dòng kế hoạch

| Trường | Nội dung nên ghi |
| --- | --- |
| **Risk ID** | Mã ổn định liên kết với danh mục rủi ro |
| **Risk statement** | Nguyên nhân → sự kiện → nhóm cá nhân → tác động |
| **Scope** | Dịch vụ, môi trường, dữ liệu, mục đích, nhóm người và bên nhận |
| **Current risk and evidence** | Đánh giá hiện tại với lý do và bằng chứng |
| **Treatment decision** | Tránh/giảm/chia sẻ/chấp nhận theo phạm vi |
| **Action** | Thay đổi kỹ thuật, nghiệp vụ, hợp đồng hoặc trải nghiệm cụ thể |
| **Risk owner** | Người chịu trách nhiệm cuối về rủi ro và escalations |
| **Action/control owner** | Người trực tiếp triển khai và duy trì biện pháp |
| **Target milestone** | Mốc hoàn tất **nội bộ**, không phải thời hạn pháp lý suy đoán |
| **Dependencies/resources** | Ticket, hệ thống phụ thuộc, ngân sách, người phối hợp |
| **Acceptance criteria** | Kết quả có thể quan sát, test được, bao gồm các trường hợp lỗi |
| **Evidence** | Contract test, E2E, policy, hợp đồng, config, audit tối thiểu |
| **Residual risk** | Đánh giá sau triển khai và rủi ro chưa xử lý |
| **Monitoring** | Chỉ số, ngưỡng cảnh báo, tần suất, người xử lý, điều kiện đánh giá lại |
| **Decision** | Người phê duyệt phạm vi, lý do và điều kiện go/no-go |

### 6.2. Từ câu mơ hồ tới biện pháp kiểm chứng được

**Không đủ:**

> “R-01: Bảo vệ dữ liệu event tốt hơn. Owner: kỹ thuật. Deadline: sớm.”

**Cụ thể hơn:**

> “R-01: Trong luồng sự kiện hoàn thành bài học, bỏ email và mã thiết bị khỏi payload gửi sang consumer phân tích nếu không phục vụ mục đích đã thẩm định; triển khai allowlist trường tại producer và kiểm thử contract ở consumer. Chặn phát hành SDK cho người dùng thật trước khi kiểm tra network payload. Engineering thực hiện, Privacy xác nhận phạm vi mục đích, QA thử event thường và event lỗi. Chỉ đóng khi bằng chứng cho thấy payload, log và retry không còn chứa các trường bị cấm theo scope.”

Thời hạn kế hoạch có thể là **mốc sprint do nhóm quyết định**. Không được nhầm mốc kỹ thuật đó với thời hạn luật định về thực hiện quyền hay thông báo sự cố.

### 6.3. Phân biệt owner và người phê duyệt

**Risk owner** không nhất thiết là người trực tiếp sửa code. **Action owner** không nhất thiết là người có thẩm quyền chấp nhận rủi ro còn lại. **Reviewer** không nên tự xác nhận một kiểm soát mà chính mình chưa có khả năng kiểm chứng.

Rủi ro liên bộ phận cần có một **đầu mối chịu trách nhiệm điều phối**, tránh việc chia thành sáu task nhưng không ai sở hữu kết quả E2E.

## 7. Quản lý tiến độ và bằng chứng theo trạng thái

Không nên chỉ có hai trạng thái **OPEN/CLOSED**. Một vấn đề có thể đã có giải pháp nhưng chưa triển khai, đã triển khai nhưng test thất bại, hoặc đã xử lý trong một môi trường nhưng chưa áp dụng ở nơi cần.

### 7.1. State machine minh họa

~~~~mermaid
flowchart TD
    A[Risk identified] --> B[Assessed and prioritized]
    B --> C[Treatment selected]
    C --> D[Action assigned and planned]
    D --> E[Implementation in progress]
    E --> F[Verification / evidence review]
    F --> G{Control effective?}
    G -->|Không| H[Rework / escalation]
    H --> E
    G -->|Có| I[Residual risk reassessment]
    I --> J{Obligations met and release permitted?}
    J -->|Chưa| K[Additional treatment / no-go]
    K --> C
    J -->|Đủ phạm vi| L[Authorized decision]
    L --> M[Continuous monitoring]
    M --> N{Change, breach or threshold?}
    N -->|Có| B
    N -->|Không| M
~~~~

Một item có thể được **đóng ở mức remediation** nhưng rủi ro vẫn cần giám sát. Không đồng nhất “đã hoàn thành ticket” với “không còn rủi ro”.

### 7.2. Phân loại bằng chứng

| Trạng thái | Bằng chứng điển hình | Điều chưa được chứng minh |
| --- | --- | --- |
| **Đã thiết kế** | Tài liệu kiến trúc, tiêu chí kiểm soát | Kiểm soát đã chạy ở runtime |
| **Đã triển khai** | Commit, cấu hình, deployment record | Đang hoạt động đúng, không có bypass |
| **Đã kiểm thử** | Unit/contract/integration/E2E, negative tests | Mọi môi trường và bản sao đều giống test |
| **Đã xác minh phạm vi** | Data map đối soát, kết quả vendor, audit theo mục đích | Không có rủi ro khác ngoài phạm vi |
| **Được phê duyệt** | Decision record có chủ sở hữu và điều kiện | Không cần giám sát hoặc đánh giá lại |

Với rủi ro về quyền riêng tư, kiểm thử chỉ case thành công thường không đủ. Cần thử **người truy cập trái quyền, event đến muộn, vendor không phản hồi, cache cũ, backup restore và lựa chọn thay đổi** khi phù hợp.

### 7.3. Không tạo quá nhiều dữ liệu trong chứng cứ

Ảnh chụp màn hình, bản xuất và log kiểm thử có thể chứa dữ liệu cá nhân. Ưu tiên fixture tổng hợp, tham chiếu kết quả, tên test, version cấu hình và số liệu tổng hợp. Hồ sơ bằng chứng có **quyền, mục đích và retention riêng**.

## 8. Xử lý rủi ro theo toàn bộ vòng đời dữ liệu

Một kế hoạch tốt tránh chỉ vá lỗi ở một màn hình. Bảng sau nối **điểm trong vòng đời** với biện pháp và bằng chứng thường dùng.

| Giai đoạn | Rủi ro cụ thể | Biện pháp xử lý có thể chọn | Bằng chứng để theo dõi |
| --- | --- | --- | --- |
| **Xác định mục đích** | Dùng lại dữ liệu ngoài mục đích ban đầu | Tách purpose, ngăn consumer mới khi chưa thẩm định | Ma trận purpose × data × recipient, review thay đổi |
| **Thu thập** | Form/SDK lấy quá nhiều dữ liệu | Bỏ trường, giảm chi tiết, allowlist payload | Network capture/test schema bằng dữ liệu thử |
| **Sử dụng** | Nhân viên hoặc service truy cập ngoài nhiệm vụ | Phân quyền theo mục đích, tenant isolation | Negative tests, truy vấn audit phù hợp |
| **Suy luận** | Điểm model làm cá nhân bị đánh giá sai | Kiểm tra độ tin cậy, giới hạn sử dụng, can thiệp con người khi cần | Model card, kiểm thử false positive, cơ chế phản hồi |
| **Chia sẻ** | Vendor nhận hoặc dùng tiếp dữ liệu quá phạm vi | Thu gọn payload, đánh giá hợp đồng, bảo vệ chuyển giao | Data flow, vendor evidence, request tests |
| **Lưu giữ** | Log, warehouse, export tồn tại không xác định | Retention theo mục đích, lifecycle và owner | Chính sách, cấu hình, kết quả xóa/expire |
| **Sửa/xóa** | Hồ sơ không đồng bộ hoặc sống lại từ queue | Orchestration, version/tombstone, kiểm tra replay | E2E, đối soát nguồn và bản sao |
| **Quyền của cá nhân** | Kênh yêu cầu không hoạt động hoặc phản hồi sai | Workflow xác minh, scope, theo dõi và giao tiếp | DSAR E2E, kiểm tra truy cập chéo người dùng |
| **Ngừng dịch vụ** | Dữ liệu để lại ở vendor hoặc backup | Exit plan, lịch xóa/giữ có căn cứ, restore runbook | Kết quả exit test và đối soát |

### 8.1. Kiểm soát về thông báo không thay thế kiểm soát hành vi

Nếu sản phẩm gửi dữ liệu tới một bên nhận không phù hợp điều kiện đã thẩm định, thêm dòng **“Chúng tôi có thể chia sẻ”** vào privacy notice không tự làm luồng đó phù hợp. Kế hoạch phải xem **có cần dừng luồng, giảm dữ liệu hoặc đổi mục đích hay không**, bên cạnh việc cung cấp thông tin đúng.

### 8.2. Kiểm soát đồng ý và lựa chọn phải chạy xuyên pipeline

Giả sử người dùng rút đồng ý cho một hoạt động đang dựa trên đồng ý. Rủi ro nằm ở việc UI lưu lựa chọn mới nhưng batch job hoặc SDK vẫn xử lý theo mục đích đã dừng. Kế hoạch phải xác định:

1. Nguồn trạng thái lựa chọn có thẩm quyền.
2. Các producer, consumer, job định kỳ và vendor sử dụng trạng thái đó.
3. Cách xử lý sự kiện đã xếp hàng hoặc dữ liệu đã có theo điều kiện áp dụng.
4. Kiểm thử khi bật/tắt, logout, offline/reconnect, retry và khôi phục.
5. Monitoring khi một producer vẫn phát dữ liệu ngoài phạm vi cho phép.

Không nên tuyên bố **“tắt tất cả theo dõi”** nếu thực tế chỉ dừng một mục đích hoặc tính năng.

### 8.3. Chia sẻ cho bên khác cần quản lý rủi ro còn lại

Nhà cung cấp có thể giúp xử lý dữ liệu đúng phạm vi, nhưng vẫn tồn tại rủi ro do subprocessor, retention, vị trí xử lý, lỗi API hoặc hành vi dùng tiếp dữ liệu. Kế hoạch nên có **owner quản lý nhà cung cấp, điều kiện hợp đồng, cơ chế trao đổi yêu cầu quyền và điểm kiểm chứng định kỳ**.

## 9. Chọn chỉ số theo dõi: KRI, KCI và kết quả thực tế

Sau khi sửa lỗi, làm thế nào biết rủi ro đang tăng trở lại? Một **risk treatment plan** cần một hệ thống tín hiệu đủ hữu ích để phát hiện kiểm soát suy giảm hoặc luồng dữ liệu thay đổi.

### 9.1. Phân biệt KRI, KCI và KPI

| Loại | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Tín hiệu nào cho thấy khả năng/tác động rủi ro đang tăng? | Số luồng gửi dữ liệu không có trong inventory; backlog yêu cầu quyền quá hạn theo quy tắc áp dụng |
| **KCI — Key Control Indicator** | Kiểm soát có hoạt động và đạt độ bao phủ mong đợi không? | Tỷ lệ payload hợp schema, tỷ lệ quyền được thử bằng negative test |
| **KPI — Key Performance Indicator** | Quy trình đạt mục tiêu vận hành nào? | Thời gian xử lý công việc, tỷ lệ job thành công |

Một KPI đẹp không bảo đảm privacy. Ví dụ **99,9% lệnh xuất dữ liệu thành công** không cho biết tệp có chứa thông tin của người khác hoặc có được gửi đúng người hay không.

### 9.2. KRI và KCI nên đo được, có owner và ngưỡng hành động

| Rủi ro | KRI gợi ý | KCI gợi ý | Hành động khi bất thường |
| --- | --- | --- | --- |
| **Thu trường ngoài phạm vi** | Số trường/payload mới phát hiện nhưng chưa thẩm định | Tỷ lệ contract/payload test đạt với schema duyệt | Chặn/giới hạn producer, so sánh bản build |
| **Chia sẻ ngoài mục đích** | Endpoint hoặc bên nhận mới có dữ liệu cá nhân | Mức bao phủ inventory và vendor review | Ngừng traffic liên quan, xác định nguồn và phạm vi |
| **Truy cập trái quyền** | Lượt từ chối do truy cập chéo tenant, bất thường quyền | Negative tests, review quyền theo role/purpose | Điều tra lý do, khóa đường truy cập có rủi ro |
| **Retention không thực thi** | Bảng hoặc bucket vượt tiêu chí lưu đã duyệt | Tỷ lệ lifecycle jobs/đối soát thành công | Sửa job, đánh giá phạm vi và dữ liệu tồn đọng |
| **DSAR không hoàn tất** | Tác vụ quyền pending/failed gần mốc cần xử lý | Tỷ lệ hệ thống thuộc scope đã xác minh | Chuyển tuyến, khắc phục consumer/vendor |
| **Consent không được áp dụng** | Event liên quan vẫn phát sau khi trạng thái đổi | E2E bật/tắt/replay đạt trên các producer/consumer | Dừng luồng, kiểm tra trạng thái chính sách |
| **Suy luận sai gây hại** | Số quyết định bị đảo sau sửa dữ liệu; khiếu nại có căn cứ | Kiểm tra sai lệch/metric theo nhóm, review thực chất | Giới hạn dùng score, đánh giá tác động lại |
| **Dữ liệu tái xuất hiện** | Số trường hợp phục hồi bản cũ ngoài phạm vi | Restore/replay test và version checks đạt | Chặn consumer/restore, sửa chặn ghi đè |

**Lưu ý về đo lường:** số cảnh báo tăng đôi khi phản ánh **phát hiện tốt hơn**, không nhất thiết rủi ro tăng cùng tỷ lệ. Ngược lại, không có cảnh báo có thể do thiếu log và khả năng quan sát. Phải đọc chỉ số cùng phạm vi quan sát và thay đổi hệ thống.

### 9.3. Đặt ngưỡng có căn cứ

Ví dụ nội bộ:

> “Không chấp nhận trường email xuất hiện trong event gợi ý gửi cho consumer phân tích khi contract được duyệt chỉ cho phép mã tài khoản và trạng thái bài.”

Đây là ngưỡng **theo contract cụ thể**, có thể tự động chặn build hoặc luồng. Với chỉ số tỷ lệ lỗi hoặc độ trễ, ngưỡng phải dựa vào mức rủi ro, SLA vận hành và **thời hạn/điều kiện được thẩm định**, không tự sao chép con số từ tổ chức khác.

Một chỉ số có ý nghĩa nên xác định:

- Cách tính và nguồn dữ liệu.
- Tần suất đo và cửa sổ thời gian.
- Mẫu số/độ bao phủ và loại trừ hợp lý.
- Mức cảnh báo, mức phải can thiệp hoặc chặn.
- Owner phản ứng và kênh chuyển tuyến.
- Bằng chứng để biết hành động khắc phục đã hiệu quả.

## 10. Theo dõi chủ động và theo dõi sau sự cố

### 10.1. Tín hiệu chủ động (leading indicators)

Các chỉ số giúp phát hiện vấn đề **trước khi xảy ra hậu quả rõ ràng**:

- Thay đổi schema, endpoint, SDK hoặc quyền truy cập.
- Số luồng chưa map hoặc chưa xác nhận mục đích.
- Ticket sửa lỗi trọng yếu gần mốc nhưng chưa có bằng chứng.
- Retention job thất bại hoặc không có owner.
- Một nhóm dữ liệu mới được phép truy cập từ nhiều vai trò hơn dự kiến.
- Đánh giá vendor/PIA/notice bị thiếu ở một thay đổi có ảnh hưởng.

### 10.2. Tín hiệu kết quả (lagging indicators)

Những dấu hiệu có thể xuất hiện sau khi rủi ro đã tạo ảnh hưởng:

- Khiếu nại về sử dụng dữ liệu ngoài kỳ vọng.
- Sự kiện chia sẻ sai dữ liệu hoặc truy cập trái quyền đã được xác nhận.
- Yêu cầu truy cập/sửa/xóa không được đáp ứng đúng phạm vi và thời hạn áp dụng.
- Quyết định dựa vào dữ liệu sai phải đảo ngược.
- Dữ liệu đã xử lý xóa tái xuất hiện qua restore hoặc replay.

**Không dựa chỉ vào lagging indicators**, vì người bị ảnh hưởng có thể không nhận biết hoặc không có khả năng báo cáo sự cố.

### 10.3. Quan sát chính công cụ quan sát

Monitoring có thể tạo **log chứa dữ liệu cá nhân mới**. Cần tránh việc để chứng minh quyền riêng tư mà thu lại toàn bộ payload nhạy cảm ở một kho giám sát khác.

Nên ưu tiên:

1. Metadata được giới hạn, đếm theo loại sự kiện và mã tham chiếu giả.
2. Log có phân quyền, vòng đời và che nội dung cần thiết.
3. Test bằng dữ liệu tổng hợp.
4. Cơ chế cảnh báo không đính kèm hồ sơ đầy đủ vào email/chat.
5. Chứng cứ ở mức vừa đủ để tái hiện và khắc phục trong phạm vi cho phép.

## 11. Mô hình cảnh báo, chuyển tuyến và xử lý khi rủi ro tăng

Kế hoạch giám sát thiếu tác dụng nếu cảnh báo chỉ gửi đến dashboard không ai xem. Cần thiết kế đường **phát hiện → xác minh → quyết định → xử lý → kiểm chứng → cập nhật rủi ro**.

### 11.1. Quy trình phản ứng

~~~~mermaid
flowchart TD
    A[Metric / test / phản hồi phát hiện vấn đề] --> B[Kiểm tra tính xác thực và phạm vi]
    B --> C{Có rủi ro đang phát sinh hoặc nghĩa vụ cấp bách?}
    C -->|Có| D[Giới hạn / dừng xử lý theo thẩm quyền]
    C -->|Chưa rõ| E[Điều tra và bổ sung bằng chứng]
    E --> C
    D --> F[Thông tin tới owner và các nhóm liên quan]
    F --> G[Đánh giá rủi ro, nghĩa vụ, tác động cá nhân]
    G --> H[Kế hoạch khắc phục và quản lý dữ liệu đã xử lý]
    H --> I[Kiểm thử, đối soát kết quả]
    I --> J{Kiểm soát đạt và còn được phép vận hành?}
    J -->|Chưa| H
    J -->|Có| K[Phê duyệt phạm vi hoạt động và theo dõi]
    K --> L[Cập nhật risk register, KRI/KCI, lessons learned]
~~~~

Không phải mọi sự kiện privacy đều là **sự cố an ninh** hoặc đều phải thông báo cho cơ quan có thẩm quyền. Tuy nhiên, không được bỏ qua một luồng xử lý vượt phạm vi chỉ vì chưa xác định có “breach”. Nhóm pháp lý/quyền riêng tư và đầu mối ứng phó cần đánh giá **nghĩa vụ tương ứng theo thực tế và luật áp dụng**.

### 11.2. Phân tầng chuyển tuyến

| Mức phản ứng nội bộ | Tình huống minh họa | Hành động |
| --- | --- | --- |
| **Theo dõi/khắc phục thường kỳ** | Bằng chứng review cần cập nhật nhưng luồng không thay đổi đáng kể | Assign owner và mốc rà soát |
| **Ưu tiên cao** | Retention job thất bại hoặc một consumer mới chưa có review | Kiểm tra phạm vi, giảm dữ liệu và tăng tần suất theo dõi |
| **Chặn hoặc dừng luồng liên quan** | Rò rỉ chéo tenant; SDK gửi PII ngoài phạm vi được duyệt | Giới hạn xử lý, điều tra, khắc phục và test lại trước mở |
| **Chuyển thẩm định pháp lý/đánh giá tác động** | Mục đích mới tác động đáng kể đến quyền lợi; còn rủi ro cao chưa kiểm soát | Dừng quyết định phát hành phần liên quan cho đến khi đáp ứng điều kiện |

Mức và người có thẩm quyền phải được tổ chức quy định; các ví dụ không phải hệ thống phân loại sự cố pháp lý bắt buộc.

### 11.3. Đặt điều kiện khôi phục

Một feature bị tắt do phát hiện payload thừa không nên bật lại chỉ vì không còn thông báo lỗi trên UI. Điều kiện khôi phục có thể gồm:

- Đã chặn đúng luồng/field gây rủi ro.
- Test mạng, schema và luồng retry cho kết quả đạt.
- Đã xem xét dữ liệu từng gửi đi và bước xử lý theo nghĩa vụ áp dụng.
- Vendor và bên nhận đã được đánh giá lại khi liên quan.
- Notice, lựa chọn và quyền được rà soát nếu hoạt động thay đổi.
- Người có thẩm quyền ghi nhận phạm vi và bằng chứng mở lại.

## 12. Risk register và action tracker: cấu trúc thông tin

Risk register là **danh mục rủi ro**; action tracker là **hệ thống theo dõi biện pháp**. Chúng có thể nằm chung một công cụ, nhưng cần tách:

- Một rủi ro có thể cần **nhiều action**, nhiều owner triển khai.
- Một action có thể giảm **nhiều rủi ro**.
- Hoàn tất một action không tự đóng rủi ro nếu còn yếu tố khác.
- Mức residual có thể thay đổi ngay cả khi action không thay đổi do thêm vendor hoặc đổi mục đích.

### 12.1. Ví dụ bản ghi YAML nội bộ

~~~~yaml
privacy_risk:
  id: PRIV-R-010
  title: "Sự kiện học tập đi tới consumer không cần dữ liệu định danh"
  lifecycle_stage: collection_and_sharing
  purpose: learning_progress_analytics
  data_subject_group: learners
  risk_statement:
    cause: "Event payload chứa email và device_id ngoài nhu cầu consumer"
    event: "Consumer hoặc vendor nhận/giữ dữ liệu ngoài phạm vi"
    harm: "Theo dõi ngoài kỳ vọng, khó kiểm soát chia sẻ và lưu giữ"
  scope:
    systems:
      - learning_event_producer
      - event_broker
      - analytics_consumer
    data_categories:
      - account_reference
      - email
      - device_identifier
  assessment:
    inherent: high_illustrative
    current_residual: high_pending_verification
    target_residual: reassess_after_controls
    legal_requirements_review: pending
  treatment:
    strategy:
      - avoid_unnecessary_data_fields
      - reduce_downstream_access
    risk_owner: product_privacy_owner
    actions:
      - id: ACT-010A
        description: "Producer allowlist; bỏ trường không cần ở event"
        owner: platform_engineering
        milestone: next_approved_release_gate
        state: in_progress
      - id: ACT-010B
        description: "Contract và negative test consumer, log, retry"
        owner: quality_engineering
        milestone: before_external_traffic_enabled
        state: planned
      - id: ACT-010C
        description: "Rà soát vendor, purpose và privacy notice"
        owner: privacy_and_vendor_owner
        milestone: before_release_decision
        state: pending_review
  acceptance:
    prohibited_fields_in_analytics_event:
      - email
      - device_identifier
    evidence_required:
      - verified_payload_contract
      - runtime_network_test
      - retry_and_log_test
      - purpose_and_vendor_review
  monitoring:
    kri: unexpected_fields_sent_to_analytics
    kci: contract_test_coverage
    alert_owner: platform_on_call
    reassessment_trigger:
      - schema_change
      - new_consumer_or_vendor
  decision:
    release_status: NO_GO_FOR_EXTERNAL_DATA
    approver: not_yet_assigned
    next_review: before_release
~~~~

**Đây là dữ liệu minh họa**, không phải chính sách hay cấu hình đang chạy. Các giá trị **high_illustrative**, **pending**, **NO_GO_FOR_EXTERNAL_DATA** và mốc theo gate chỉ thể hiện phương pháp; không được dùng làm bằng chứng tổ chức đã đánh giá pháp lý, định mức rủi ro hoặc phê duyệt release.

### 12.2. Tránh các lỗi quản trị dữ liệu của risk register

- Không nhập danh sách học viên hoặc bản sao PII vào mô tả rủi ro khi chỉ cần mô tả loại dữ liệu.
- Không cấp quyền xem toàn bộ rủi ro cho mọi nhân viên nếu hồ sơ chứa thông tin hạn chế.
- Không sửa lịch sử quyết định theo kiểu ghi đè mất dấu phiên bản; ghi nhận trạng thái mới và cơ sở thay đổi.
- Không để trường **owner** trống với lý do “đây là trách nhiệm chung”.
- Không xóa rủi ro khỏi danh mục chỉ vì một lần chạy test PASS.

## 13. Lập lịch theo dõi và đánh giá lại

Theo dõi không phải một cuộc họp lặp lại mà thiếu kết quả. Cần xác định **chu kỳ theo mức rủi ro, sự kiện kích hoạt và các quyết định có thể thực hiện**.

### 13.1. Ba lớp giám sát

| Lớp | Cách giám sát | Ai cần tham gia? |
| --- | --- | --- |
| **Tự động/hoạt động thường ngày** | Contract test, schema monitor, retention jobs, DSAR status, access events | Kỹ thuật, SRE, Security và các owner vận hành |
| **Rà soát theo chu kỳ phù hợp** | Đọc xu hướng KRI/KCI, backlog, vendor evidence, rủi ro còn lại | Risk owner, Product, Privacy, Data, Operations |
| **Đánh giá lại theo thay đổi** | Feature mới, mục đích mới, bên nhận mới, sự cố, quyền thay đổi | Nhóm dự án và người phê duyệt tương ứng |

Tần suất cụ thể phải do tổ chức xác định theo tính nghiêm trọng, khả năng quan sát, năng lực vận hành và nghĩa vụ áp dụng. **Không có một lịch “30 ngày” tự động phù hợp cho mọi privacy risk**.

### 13.2. Các trigger không chờ đến cuộc họp định kỳ

- Thêm trường dữ liệu, SDK, API, nhà cung cấp hoặc subprocessor.
- Mở rộng mục đích từ hỗ trợ học tập sang tiếp thị, xếp hạng hay ra quyết định.
- Đổi model, feature, ngưỡng tự động hoặc cách sử dụng score.
- Thêm role, nhóm người nhận, chức năng export hoặc khu vực xử lý.
- Sửa retention, backup policy, job xóa hoặc kiến trúc queue/cache.
- Có DSAR thất bại, dữ liệu tái xuất hiện, phản ánh của người dùng hoặc phát hiện xử lý ngoài kỳ vọng.
- KRI chạm ngưỡng, KCI suy giảm hoặc nguồn giám sát bị gián đoạn.
- Thay đổi luật, hướng dẫn hoặc phạm vi áp dụng được xác định.

### 13.3. Khi đánh giá lại cần thay đổi gì?

Không chỉ chỉnh màu rủi ro. Cần xem:

1. Nguyên nhân và phạm vi còn đúng không?
2. Kiểm soát cũ còn chạy, còn đủ cho mục đích mới không?
3. Có người hoặc nhóm dễ bị ảnh hưởng mới không?
4. Xác suất, tác động hoặc mức bất định đã đổi ra sao?
5. Có nghĩa vụ thông báo/PIA/DPIA hoặc biện pháp mới không?
6. Biện pháp nào cần bổ sung, bỏ hoặc thay thế?
7. Owner, thời hạn, evidence và quyết định phát hành có phải cập nhật?

## 14. Quyết định phát hành và chấp nhận rủi ro còn lại

Một risk treatment plan phải hỗ trợ quyết định **có thể tiếp tục xử lý dữ liệu trong phạm vi nào**, không chỉ cho biết đội đã họp bao nhiêu lần.

### 14.1. Bốn kết quả ra quyết định

| Kết quả | Ý nghĩa và giới hạn |
| --- | --- |
| **GO** | Các điều kiện bắt buộc đã được xác định và đáp ứng; biện pháp/rủi ro còn lại được phê duyệt đúng thẩm quyền trong phạm vi cụ thể |
| **CONDITIONAL GO** | Chỉ phát hành phạm vi giới hạn, có điều kiện và giám sát khi điều đó **được phép**; không miễn nghĩa vụ bắt buộc |
| **NO-GO** | Không kích hoạt hoạt động có rủi ro trong tình trạng hiện tại |
| **REVIEW REQUIRED** | Thiếu dữ liệu, bằng chứng hoặc thẩm định; cần làm rõ trước quyết định |

**Chấp nhận rủi ro còn lại không thể thay thế cơ sở xử lý hợp lệ, quyền của cá nhân hay biện pháp pháp lý bắt buộc.**

### 14.2. Quy tắc chặn điển hình

Nên xem xét **NO-GO** hoặc dừng luồng liên quan khi:

- Có bằng chứng gửi dữ liệu cá nhân ngoài người nhận và mục đích được cho phép.
- Có lỗ hổng cross-user/cross-tenant cho phép truy cập dữ liệu không đúng quyền.
- Tính năng nói cho người dùng rằng họ có lựa chọn, nhưng consumer hoặc vendor không tuân thủ.
- Một mô hình tự động quyết định cơ hội quan trọng trong khi điều kiện và biện pháp bảo vệ chưa được thẩm định.
- Không xác định được ai nhận/lưu dữ liệu hoặc nguồn nào có trách nhiệm thực hiện quyền.
- Rủi ro cao còn tồn tại trong hoạt động có nghĩa vụ đánh giá/tham vấn bổ sung mà bước đó chưa hoàn thành.
- Biện pháp chủ chốt chỉ tồn tại trên tài liệu và chưa có bằng chứng chạy trong môi trường đại diện.

Không nhất thiết chặn toàn bộ ứng dụng: có thể tắt feature, chặn SDK hoặc giới hạn mục đích có rủi ro nếu **giải pháp còn lại đáp ứng đầy đủ điều kiện**.

### 14.3. Quyết định phải có giới hạn

Một phê duyệt cần mô tả **phiên bản build, mục đích, môi trường, nhóm người, hệ thống, bên nhận, điều kiện, bằng chứng và điểm phải review lại**. Không sử dụng một dòng “Approved” vô hạn cho mọi mục đích về sau.

## 15. Phân công trách nhiệm và báo cáo

### 15.1. RACI định hướng

| Công việc | Product | Engineering/Data | Privacy/Legal | Security/Operations | Risk approver |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích và tác động cá nhân | Chủ trì | Phối hợp | Thẩm định | Phối hợp | Nhận thông tin |
| Bản đồ dữ liệu, SDK, model và bản sao | Xác nhận phạm vi | Chủ trì | Rà soát | Phối hợp | Nhận bằng chứng |
| Đánh giá điều kiện xử lý/quyền | Phối hợp | Cung cấp thực tế | Chủ trì | Phối hợp | Xem quyết định |
| Thiết kế và triển khai control | Xác định yêu cầu | Chủ trì | Rà soát nghĩa vụ | Kiểm thử/triển khai liên quan | Nhận kết quả |
| Đo KRI/KCI, theo dõi drift | Chịu trách nhiệm nghiệp vụ | Cung cấp telemetry | Diễn giải rủi ro | Vận hành cảnh báo | Nhận báo cáo phù hợp |
| Phê duyệt residual risk và phát hành | Đề xuất phạm vi | Xác nhận kỹ thuật | Xác nhận điều kiện áp dụng | Xác nhận kiểm soát | Quyết định theo thẩm quyền |

Bảng là gợi ý phân công, không phải RACI bắt buộc cho mọi tổ chức. Điểm cần giữ là **có người chịu trách nhiệm đầu cuối** cho từng rủi ro, trong khi từng nhóm xác nhận đúng phần mình có năng lực và thẩm quyền.

### 15.2. Báo cáo dành cho cấp quyết định

Một báo cáo hữu ích không chỉ là biểu đồ số rủi ro đỏ/vàng/xanh. Cần thể hiện:

- Những **rủi ro trọng yếu đối với cá nhân** và thay đổi từ kỳ trước.
- Biện pháp đã **triển khai và xác minh**, so với còn chờ.
- Mức residual sau kiểm chứng và lý do.
- Rủi ro đang vượt ngưỡng hoặc điều kiện bắt buộc còn thiếu.
- Sự cố/khuyến nghị từ người dùng, vendor và quá trình thực hiện quyền.
- Công việc có owner, mốc giải quyết, phụ thuộc và quyết định cần cấp phê duyệt.

### 15.3. Chống “đóng rủi ro để đẹp báo cáo”

Đặt quy tắc:

- Action hoàn tất **không đồng nghĩa risk closed**.
- Một thay đổi về bên nhận/mục đích có thể **mở lại** đánh giá dù không phát hiện lỗi bảo mật.
- Đánh giá residual cần người phù hợp và **bằng chứng đủ mới**.
- Không thay đổi định nghĩa metric hoặc mẫu số mà không chú thích, vì có thể làm xu hướng đẹp lên giả.
- Không ghi mọi rủi ro là “đã chấp nhận” khi thiếu người có thẩm quyền.

## 16. Case study: kế hoạch xử lý rủi ro cho hệ thống gợi ý bài học

### 16.1. Bối cảnh

Một nền tảng có 10.000 tài khoản người học đang triển khai:

- Lưu email, mục tiêu học và tiến độ để vận hành học tập.
- Tính số lượt hoàn thành theo bài để nhóm nội dung cải thiện tài liệu.
- Dùng feature store và mô hình để gợi ý bài tiếp theo.
- Gửi thông báo qua một nhà cung cấp bên ngoài.
- Có cache, event broker, warehouse, BI và bản sao lưu.

Ba vấn đề xuất hiện trước khi phát hành chức năng gợi ý:

**R-01 — Thu quá mức:** SDK gửi định danh thiết bị và email cho nhà cung cấp phân tích, trong khi chỉ số sản phẩm không cần email.

**R-02 — Sai phạm vi người nhận:** giảng viên có thể xem điểm “nguy cơ ngừng học” của người không thuộc lớp mình, và đội tiếp thị muốn dùng điểm đó để phân nhóm.

**R-03 — Dữ liệu cũ được dùng lại:** xóa hồ sơ ở database không ngăn event đã tồn tại trong queue tạo lại feature; bản xuất BI chưa có chính sách kết thúc rõ.

### 16.2. Ưu tiên và lựa chọn xử lý

| Rủi ro | Hậu quả cá nhân | Phương án chính | Vì sao |
| --- | --- | --- | --- |
| **R-01** | Theo dõi và chia sẻ ngoài kỳ vọng | Tránh trường dư + giảm quyền/retention | Tối thiểu hóa ngay từ nguồn hiệu quả hơn việc chỉ che ở báo cáo |
| **R-02** | Nhãn suy luận ảnh hưởng cách đối xử và bị dùng sai mục đích | Chặn người nhận không được phép + giảm quyền + giới hạn mục đích | Rủi ro do chia sẻ và lạm dụng kết quả, không chỉ bảo mật model |
| **R-03** | Người học mất kiểm soát dữ liệu sau yêu cầu xóa | Kiểm soát vòng đời và chống replay | Một bước xóa thành công không đủ để xử lý bản sao và consumer |

### 16.3. Kế hoạch hành động mẫu

| ID | Hành động | Owner thực hiện | Tiêu chí nghiệm thu | Theo dõi |
| --- | --- | --- | --- | --- |
| **A-01** | Loại email/mã thiết bị không cần khỏi sự kiện phân tích | Platform engineering | Contract + network tests xác nhận không có trường bị loại trong payload/log/retry | KRI: unexpected fields |
| **A-02** | Cập nhật data map và rà soát vendor/notice cho mục đích gợi ý | Privacy + vendor owner | Bên nhận, payload và điều kiện xử lý được thẩm định | Trigger: vendor/SDK change |
| **A-03** | Hạn chế điểm suy luận theo lớp/role và purpose | Backend + Security | Negative tests chặn truy cập chéo lớp/tenant | KCI: auth tests coverage |
| **A-04** | Ngăn dùng điểm suy luận cho tiếp thị khi chưa được thẩm định | Product + Data | Consumer marketing không thể đọc/nhận output ngoài scope | Trigger: purpose change |
| **A-05** | Thống nhất quy trình sửa/xóa trên DB, queue, feature store và warehouse | Data platform + Operations | E2E sửa/xóa, retry và đối soát đạt trong sandbox | KRI: resurrection/reconciliation failures |
| **A-06** | Thiết kế retention cho event, feature, model log, báo cáo và bản xuất | Data governance + SRE | Có cấu hình/lịch và test lifecycle, ngoại lệ được ghi | KCI: retention jobs verified |
| **A-07** | Kiểm tra quyền, thông báo và luồng phản hồi người học | UX + Rights operations | Thông báo đúng runtime, kênh quyền chạy được | KRI: failed rights requests |

**Phụ thuộc:** A-01 và A-02 cần thống nhất schema/mục đích trước khi mở traffic. A-03 và A-04 cần kiểm thử quyền trước khi BI được bật. A-05 và A-06 cần kiểm tra cả nguồn lẫn dẫn xuất trước khi tuyên bố quy trình xóa đã hoàn tất.

### 16.4. Xử lý một biện pháp bị trễ

Giả sử A-05 chưa thể kiểm chứng vì tính năng restore backup mới chưa có trong sandbox.

Không nên:

> “A-05 = Done vì API xóa trả 200; residual risk = Low.”

Nên:

1. Ghi **nhánh restore chưa kiểm chứng**, tác động có thể tạo lại dữ liệu.
2. Giữ residual ở trạng thái **chưa được xác minh đầy đủ**.
3. Xác định có thể dừng riêng nguồn tạo rủi ro hoặc giới hạn phạm vi phát hành không.
4. Đánh giá nghĩa vụ và biện pháp bắt buộc; không tự cho phép sử dụng dữ liệu thật khi còn điều kiện chưa đáp ứng.
5. Giao owner và mốc test restore, chuyển tuyến nếu ảnh hưởng release.
6. Chỉ cập nhật residual và quyết định khi có bằng chứng phù hợp.

### 16.5. Quyết định và theo dõi sau phát hành

Trong tình huống giả định, tổ chức chọn **NO-GO cho chức năng mới xử lý dữ liệu thật** cho đến khi R-01/R-02 được kiểm soát và phần quyền/xóa trọng yếu được xác minh theo phạm vi. Các test với dữ liệu tổng hợp vẫn được tiếp tục trong môi trường kiểm soát.

Sau khi đạt điều kiện, một kế hoạch theo dõi cần:

- Giám sát schema/network của SDK và thay đổi endpoint.
- Theo dõi quyền truy cập điểm suy luận và các request bị từ chối.
- Theo dõi tác vụ xóa/sửa, vendor ack và lỗi replay.
- Đánh giá lại khi model, feature, mục đích, role hoặc vendor thay đổi.
- Cập nhật thông báo và hồ sơ rủi ro theo dữ liệu thực tế.

Không nên dùng trạng thái “đã release” để kết luận rủi ro bằng không.

## 17. Trường hợp đặc biệt: rủi ro từ mô hình và quyết định tự động

Một kế hoạch xử lý về phân tích hoặc học máy cần theo dõi không chỉ **bảo vệ dữ liệu đầu vào** mà còn **hậu quả của kết quả suy luận**.

### 17.1. Rủi ro khi score bị xem như sự thật

Điểm “khả năng hoàn thành khóa” có thể bị dùng để từ chối học bổng hoặc hạn chế lớp học dù được xây cho mục đích gợi ý hỗ trợ. Kế hoạch cần:

- Xác định **mục đích được phép và mục đích bị cấm** cho model output.
- Hạn chế người có quyền đọc và hành động trên score.
- Đánh giá tính cần thiết và proxy của các feature.
- Kiểm tra nhãn, metric, false positive/negative, calibration và khác biệt theo nhóm.
- Không mô tả score nội bộ là xác suất chắc chắn nếu chưa được kiểm chứng.
- Bảo đảm quyền, biện pháp bảo vệ hoặc human review thực chất khi điều kiện áp dụng yêu cầu.
- Có cơ chế sửa nguồn, tính lại kết quả và xử lý quyết định cũ bị ảnh hưởng.

### 17.2. KRI cho sai lệch cần đọc trong bối cảnh

Tỷ lệ khiếu nại thấp không tự chứng minh mô hình công bằng: người dùng có thể không biết mình bị phân nhóm. Cần đánh giá **sự khác biệt hiệu năng và tác động theo những nhóm/điều kiện phù hợp**, bảo vệ dữ liệu phục vụ đánh giá và tránh thu thêm thông tin nhạy cảm chỉ vì muốn tạo dashboard.

### 17.3. Khi nào cần đánh giá lại mục đích?

Ngay cả khi không sửa code model, việc chuyển score từ **gợi ý nội dung** sang **định giá, học bổng, phân nhóm tiếp thị hoặc giám sát người học** là thay đổi có thể làm tăng rủi ro và nghĩa vụ. Risk register và treatment plan phải được mở đánh giá lại **trước khi dùng mới**.

## 18. Kết nối với PIA/DPIA và quyết định pháp lý

Một **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** khi phù hợp thường giúp mô tả hoạt động, đánh giá sự cần thiết/tương xứng, rủi ro đối với cá nhân và các biện pháp giảm thiểu. **Treatment plan** là phần chuyển đánh giá thành việc có người làm, tiêu chí đo và giám sát.

### 18.1. Những điểm cần phối hợp

| Đầu ra đánh giá | Đưa vào kế hoạch xử lý thế nào? |
| --- | --- |
| Mô tả hoạt động và data map | Định nghĩa phạm vi, hệ thống cần kiểm soát |
| Danh mục rủi ro và tác động | Tạo risk statement và ưu tiên |
| Đánh giá điều kiện xử lý | Xác định các yêu cầu bắt buộc, điều không thể “accept” |
| Biện pháp đề xuất | Chuyển thành action có owner, mốc và evidence |
| Rủi ro còn lại | Ghi lý do, thẩm quyền quyết định và điều kiện xem xét lại |
| Kết luận phải tham vấn hoặc thẩm định thêm nếu áp dụng | Chặn release phần liên quan đến khi hoàn tất bước cần thiết |
| Kế hoạch giám sát | KRI/KCI, trigger và báo cáo thay đổi |

### 18.2. Đừng đánh đồng DPIA với giấy chứng nhận an toàn

Có bản đánh giá được ký không chứng minh biện pháp đã triển khai. Cần kiểm tra **control thực tế**, rủi ro mới sau thay đổi và quyền của cá nhân. Ngược lại, phần mềm vượt qua bộ test kỹ thuật không tự chứng minh mọi điều kiện pháp lý đã đáp ứng.

### 18.3. Những giới hạn cần nói rõ

Không quy định một **ngưỡng residual risk toàn cầu** hoặc thời hạn giám sát cố định trong bài này. Yêu cầu thẩm định, nghĩa vụ tham vấn, điều kiện chấp nhận và trách nhiệm pháp lý phụ thuộc luật, vai trò, loại dữ liệu và hoạt động cụ thể. Khi chưa có đánh giá, cần ghi **chưa đủ căn cứ**, không điền suy đoán để hồ sơ trông hoàn tất.

## 19. Bài tập thực hành

Một nền tảng đào tạo dự kiến phát hành tính năng **“hỗ trợ học viên bằng phân tích AI”**:

1. Ghi email, ID học viên, lịch học, điểm luyện tập, khung giờ đăng nhập và loại thiết bị.
2. Gửi event sang một SDK phân tích mới; chưa kiểm tra các trường SDK tự động đính kèm.
3. Dùng mô hình để tạo score “cần hỗ trợ”, hiện cho giảng viên và đội tiếp thị.
4. Một lựa chọn “Không cá nhân hóa” chỉ ẩn danh sách gợi ý trên UI, consumer vẫn chạy.
5. Khi học viên yêu cầu xóa, tài khoản biến mất khỏi database chính nhưng warehouse, queue và backup chưa có test.
6. Một báo cáo đánh giá rủi ro ghi: “Rủi ro chung: Cao. Giải pháp: tuân thủ quy định và nâng cao nhận thức.”
7. Product muốn mở cho toàn bộ người dùng vì kế hoạch tiếp thị đã được công bố.

### Câu hỏi

1. Viết **ít nhất bốn risk statements** theo cấu trúc nguyên nhân → sự kiện → nhóm người → hậu quả.
2. Chọn phương án **tránh/giảm/chia sẻ/chấp nhận** cho từng rủi ro và giải thích vì sao không thể chỉ “chấp nhận rủi ro” khi còn điều kiện bắt buộc.
3. Chỉ ra **trường dữ liệu hoặc mục đích có thể bỏ** để giảm rủi ro ngay từ thiết kế.
4. Tạo một bảng action plan có **risk owner, action owner, mốc hoàn tất, tiêu chí nghiệm thu, evidence và mức residual dự kiến**.
5. Đề xuất ít nhất **ba KRI và ba KCI** kèm cách tính, nguồn dữ liệu, owner và phản ứng khi vượt ngưỡng.
6. Thiết kế test cho **bật/tắt tính năng, SDK payload, cross-role access, replay queue và yêu cầu xóa**.
7. Phân biệt **đã gửi lệnh xử lý cho vendor** với **đã được xác nhận/kiểm chứng**; xử lý thế nào khi vendor timeout?
8. Đưa ra quyết định **GO/CONDITIONAL GO/NO-GO** cho hiện trạng, nêu việc phải hoàn tất và trách nhiệm trước khi thay đổi quyết định.
9. Nêu những thay đổi trong ba tháng sau phát hành (nếu được phép) phải **kích hoạt đánh giá lại ngay**, không chờ lịch cố định.
10. Đề xuất cách báo cáo rủi ro lên người có thẩm quyền mà **không sao chép toàn bộ PII** vào báo cáo.

<details>
<summary>Gợi ý đối chiếu</summary>

- Risk statements có thể xoay quanh SDK gửi dữ liệu ngoài mục đích, score dùng cho tiếp thị, UI tắt nhưng pipeline tiếp tục xử lý, dữ liệu sống lại sau xóa và quyền xem điểm quá rộng.
- Tránh có thể là bỏ loại thiết bị, không chia sẻ score cho marketing hoặc tắt SDK; giảm gồm schema allowlist, tách purpose, phân quyền, đồng bộ lựa chọn, retention và E2E xóa. Chia sẻ trách nhiệm qua vendor không thay nghĩa vụ của tổ chức. Không chấp nhận phần rủi ro gắn với điều kiện pháp lý bắt buộc chưa đáp ứng.
- Action plan phải nối dữ liệu và người bị ảnh hưởng với giải pháp thật, không dùng “đào tạo toàn bộ nhân viên” để thay việc sửa pipeline.
- KRI ví dụ: trường không được duyệt trong outbound payload; job xử lý quyền thất bại; trường hợp dữ liệu tái xuất hiện sau replay. KCI ví dụ: tỷ lệ contract test cho các event trọng yếu, mức bao phủ data inventory và tỷ lệ kiểm thử quyền trên API đạt.
- Test cần dùng fixture tổng hợp, thử các trường hợp trái quyền và sự kiện đến muộn; không chỉ API 200.
- Vendor timeout phải giữ trạng thái chưa hoàn tất, có owner, retry/escalation và phản hồi trung thực.
- Với hiện trạng thiếu đánh giá mục đích, SDK và thực thi quyền, **NO-GO đối với luồng dữ liệu thật chưa được kiểm soát** là phương án thận trọng. Có thể tiếp tục làm việc trên sandbox tổng hợp khi được phép.
- Trigger cần rà soát ngay gồm thay model/feature, bên nhận mới, mục đích mới, mở quyền, sự cố, DSAR lỗi hoặc mất hiệu lực kiểm soát.

</details>

## 20. Checklist kế hoạch xử lý và theo dõi rủi ro

### A. Đầu vào và ưu tiên

- [ ] Rủi ro mô tả **nguyên nhân, sự kiện, cá nhân bị ảnh hưởng và hậu quả**, không chỉ tổn thất doanh nghiệp.
- [ ] Có mục đích xử lý, nhóm dữ liệu và **data flow** đủ để xác định phạm vi.
- [ ] Đã phân biệt **inherent/current/target residual** và ghi mức bất định.
- [ ] Các điều kiện pháp lý bắt buộc, quyền và nghĩa vụ liên quan đã được xem xét.
- [ ] Đã kiểm tra dữ liệu cung cấp, quan sát, suy luận, metadata và khả năng liên kết.

### B. Phương án và hành động

- [ ] Đã cân nhắc **tránh hoạt động hoặc dữ liệu không cần** trước khi chỉ bổ sung kiểm soát.
- [ ] Mỗi biện pháp có giải thích **nó giảm xác suất, tác động hoặc phạm vi bằng cách nào**.
- [ ] Không dùng vendor, bảo hiểm hoặc “risk accepted” để miễn trách nhiệm bắt buộc.
- [ ] Mỗi rủi ro có **risk owner**, mỗi action có **action owner**, phụ thuộc và mốc cụ thể.
- [ ] Có tiêu chí nghiệm thu **kiểm thử được**, không chỉ “cải thiện nhận thức”.
- [ ] Biện pháp bao phủ thu thập, mục đích, truy cập, chia sẻ, lưu giữ, quyền và xóa khi liên quan.

### C. Kiểm chứng

- [ ] Kế hoạch phân biệt **đã thiết kế, đã triển khai, đã test, đã xác minh, đã phê duyệt**.
- [ ] Đã kiểm tra API, SDK, queue/retry, cache, warehouse, log, export, vendor và backup thuộc phạm vi.
- [ ] Có test tiêu cực về **người dùng/tenant/role không được phép**.
- [ ] Có test **đổi lựa chọn, dữ liệu đến muộn, replay, restore** khi rủi ro liên quan.
- [ ] Có bằng chứng kiểm tra quyền và phản hồi yêu cầu thực tế trong phạm vi.
- [ ] Bằng chứng được bảo vệ, không nhân bản PII quá mức.

### D. Giám sát và chuyển tuyến

- [ ] Có **KRI/KCI rõ nguồn, cách tính, tần suất, phạm vi, ngưỡng và owner**.
- [ ] Theo dõi cả chỉ số chủ động và kết quả, không coi số cảnh báo bằng không là hết rủi ro.
- [ ] Đã xác định ai nhận cảnh báo, điều kiện **dừng luồng, điều tra và mở lại**.
- [ ] Có lịch đánh giá lại theo rủi ro và **trigger tức thời** khi thay đổi mục đích, dữ liệu, model, vendor, quyền hoặc retention.
- [ ] Hành động quá hạn hoặc không đạt test được escalated, không đóng giả.
- [ ] Có bản ghi quyết định, residual risk và phạm vi phê duyệt được cập nhật.

### E. Quyết định và học hỏi

- [ ] Có người có thẩm quyền phê duyệt **GO/CONDITIONAL GO/NO-GO** và các điều kiện cần.
- [ ] Rủi ro còn lại chỉ được cập nhật sau khi kiểm soát **hoạt động thật và được đánh giá lại**.
- [ ] Conditional go không bỏ qua nghĩa vụ bắt buộc hoặc biến dữ liệu thật thành môi trường thử chưa được phép.
- [ ] Rủi ro có thể **mở lại** khi giả định, data flow, luật hoặc kết quả giám sát thay đổi.
- [ ] Báo cáo nêu được tác động lên cá nhân, việc còn thiếu, owner và quyết định cần thực hiện.

## 21. Thuật ngữ cần nhớ

| Thuật ngữ | Nghĩa ngắn |
| --- | --- |
| **Privacy risk treatment plan** | Kế hoạch lựa chọn và triển khai biện pháp giảm/ngăn rủi ro đối với cá nhân, có người chịu trách nhiệm và bằng chứng |
| **Risk event** | Sự kiện xử lý dữ liệu có thể dẫn đến tác động bất lợi |
| **Inherent risk** | Rủi ro xem xét trước kiểm soát theo phương pháp đánh giá |
| **Residual risk** | Rủi ro còn lại sau kiểm soát thực tế được xác minh |
| **Target residual risk** | Mức rủi ro mong muốn sau những hành động chưa hoàn tất |
| **Risk owner / action owner** | Người chịu trách nhiệm quản trị rủi ro / người thực hiện một biện pháp cụ thể |
| **Avoid / mitigate / share / accept** | Tránh, giảm, phân bổ một phần hoặc chấp nhận phần rủi ro còn lại khi được phép |
| **Control effectiveness** | Mức kiểm soát thật sự ngăn hoặc giảm sự kiện/tác động, có thể xác minh |
| **KRI** | Chỉ số cảnh báo nguy cơ hoặc tác động rủi ro đang tăng |
| **KCI** | Chỉ số phản ánh độ bao phủ và hiệu lực của kiểm soát |
| **Risk register** | Danh mục rủi ro, trạng thái, đánh giá và quyết định |
| **Evidence register** | Hồ sơ tham chiếu bằng chứng triển khai và kết quả test |
| **Risk acceptance** | Quyết định có thẩm quyền đối với rủi ro còn lại, không thay thế nghĩa vụ pháp lý |
| **Privacy drift** | Sự sai lệch của luồng dữ liệu và xử lý thực tế so với phạm vi đã được đánh giá |
| **Data resurrection** | Dữ liệu cũ xuất hiện lại từ queue, cache, backup hoặc bản sao sau xử lý |
| **PIA/DPIA** | Đánh giá tác động/rủi ro quyền riêng tư hoặc bảo vệ dữ liệu khi phù hợp |
| **Go / no-go** | Quyết định cho phép hoặc chặn phát hành dựa trên điều kiện và bằng chứng |
| **Privacy by Design** | Tích hợp biện pháp bảo vệ quyền riêng tư từ lúc xác định mục đích đến vận hành và kết thúc |

**Ghi nhớ:** kế hoạch xử lý rủi ro privacy có giá trị khi biến một rủi ro được diễn đạt rõ thành **việc phải làm, người chịu trách nhiệm, điều kiện nghiệm thu, bằng chứng và cơ chế giám sát**. Chỉ báo đẹp hoặc một lần phê duyệt không chứng minh rủi ro đã biến mất. Quy trình phải có khả năng phát hiện khi luồng dữ liệu, mục đích và hệ quả thay đổi để **đánh giá và can thiệp lại kịp thời**.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung quản trị rủi ro quyền riêng tư và lựa chọn biện pháp kiểm soát trong tổ chức.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — tham khảo quản trị rủi ro của hệ thống phân tích/AI có tác động tới con người.
- [ISO 31000 Risk Management — ISO](https://www.iso.org/iso-31000-risk-management.html) — tham khảo nguyên tắc quản trị rủi ro nói chung; phạm vi tiêu chuẩn và quyền sử dụng cần kiểm tra.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — ví dụ một khung pháp luật về xử lý dữ liệu cá nhân, nguyên tắc, nghĩa vụ và đánh giá tác động trong phạm vi áp dụng.
- [European Data Protection Board](https://www.edpb.europa.eu/) — tham khảo hướng dẫn liên quan bảo vệ dữ liệu trong phạm vi EU, cần xem phiên bản và hiệu lực.

> **Lưu ý áp dụng:** bài học là hướng dẫn thiết kế và quản lý rủi ro quyền riêng tư, không phải báo cáo đánh giá cho một hệ thống thật hoặc tư vấn pháp lý. Thang điểm, ngưỡng chấp nhận, thời hạn, điều kiện xử lý, quyền, nghĩa vụ PIA/DPIA và các yêu cầu tham vấn phải được xác định theo luật, hợp đồng, vai trò, dữ liệu và hệ quả thực tế. Các ví dụ risk register, chỉ số và quyết định phát hành không được dùng để tuyên bố “đã tuân thủ” khi chưa có thẩm định có thẩm quyền và bằng chứng triển khai phù hợp.
