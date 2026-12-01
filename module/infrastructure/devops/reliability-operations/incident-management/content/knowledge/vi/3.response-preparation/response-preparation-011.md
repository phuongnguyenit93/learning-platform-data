# Xác định quyền quyết định và thẩm quyền chấp nhận rủi ro

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Lúc 02:12, hành trình thanh toán suy giảm nghiêm trọng. Người trực đề xuất tạm tắt tính năng thanh toán trả trước để khách vẫn đặt hàng bằng phương thức khác. Một nhóm đề xuất chuyển sang nhà cung cấp B, nhưng giao dịch tại nhà cung cấp A còn trạng thái chưa rõ. Incident Commander (IC) có thể điều phối ngay, song ai được **phê duyệt thay đổi**, ai có quyền **chấp nhận mất doanh thu hoặc suy giảm chức năng tạm thời**, ai chịu trách nhiệm về **nguy cơ thu tiền trùng**, và ai có thẩm quyền **công bố thông điệp cho khách hàng**?

Nếu câu trả lời chỉ là “người có chức vụ cao nhất trong cuộc họp”, đội sẽ vừa chậm vừa dễ quyết định sai. Người quản lý không nhất thiết biết database có thể split-brain; kỹ sư có quyền thao tác cloud không mặc nhiên được chấp nhận rủi ro tài chính; IC không tự động có quyền bỏ qua kiểm soát dữ liệu hoặc nghĩa vụ pháp lý. Ngược lại, nếu mọi quyết định phải chờ một người không trực đêm, ảnh hưởng khách hàng có thể kéo dài dù có phương án khôi phục an toàn đã được thử.

Vì vậy, trong giai đoạn **chuẩn bị ứng phó**, cần xác định trước **quyền quyết định (decision rights)**, **ranh giới ủy quyền**, **thẩm quyền chấp nhận rủi ro còn lại (risk acceptance authority)** và **cơ chế thay thế khi người có thẩm quyền không sẵn sàng**. Đây là lớp quản trị kết nối phát hiện, phân cấp severity, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn và postmortem không đổ lỗi của học phần **DEVOPS_INCIDENT_MANAGEMENT**.

**Sau bài học, người học có thể:**

1. Phân biệt người **đề xuất**, **cung cấp đánh giá chuyên môn**, **quyết định**, **chấp nhận rủi ro**, **thực thi**, **kiểm chứng** và **truyền thông**.
2. Xây dựng ma trận quyết định theo loại tác động: availability, dữ liệu, tài chính, bảo mật, an toàn, tuân thủ và uy tín.
3. Xác định những biện pháp có thể thực hiện theo **ủy quyền trước** và những biện pháp bắt buộc được phê duyệt hoặc chuyển cấp.
4. Viết bản ghi quyết định có lý do, mức độ chắc chắn, phạm vi, điều kiện dừng, thời hạn và bằng chứng.
5. Thiết kế quy trình xử lý quyết định khẩn khi người duyệt chính không phản hồi, không dùng chức danh hay quyền admin làm lối tắt.
6. Kiểm soát rủi ro đã chấp nhận trong quá trình theo dõi, bàn giao ca, tuyên bố recovered/closed và hậu kiểm.
7. Diễn tập tranh luận về nhiều phương án giảm thiểu theo tinh thần minh bạch và không đổ lỗi.

## 1. Năm quyền khác nhau trong một quyết định incident

Trong ứng phó sự cố, “có quyền” có thể đang chỉ **năm loại quyền** rất khác nhau.

| Loại quyền | Câu hỏi | Ví dụ đúng | Điều không được suy diễn |
| --- | --- | --- | --- |
| **Quyền kích hoạt quy trình** | Ai có thể tuyên bố incident, gọi IC, huy động đội? | On-call có thể tuyên bố theo tiêu chí và gọi IC | Tuyên bố incident không đồng nghĩa được phép đổi mọi cấu hình |
| **Quyền ra quyết định điều phối** | Ai chọn mục tiêu ưu tiên, thứ tự công việc và nhịp cập nhật? | IC quyết định ưu tiên giảm tác động người dùng, tách workstream | Điều phối không tự trao quyền ghi database |
| **Quyền phê duyệt thao tác** | Ai cho phép một thay đổi kỹ thuật cụ thể trong phạm vi? | Owner dịch vụ phê duyệt rollback đã kiểm tra, theo policy | Người có nút Deploy không luôn là người phê duyệt |
| **Quyền chấp nhận rủi ro còn lại** | Ai được phép chịu một hậu quả đã biết trong phạm vi được ủy quyền? | Risk owner nghiệp vụ chấp thuận tạm dừng một phương thức đã có phương án thay thế | Chấp nhận giảm doanh thu không cho phép làm mất dữ liệu trái chính sách |
| **Quyền thực thi và truy cập** | Ai có credential/role để thực hiện hành động? | Operator được cấp JIT cho một thao tác được duyệt | Có đặc quyền root không đồng nghĩa có thẩm quyền chấp nhận mọi hậu quả |

Ngoài năm loại đó còn có **quyền xác nhận khôi phục** và **quyền công bố thông tin**. Chúng có thể thuộc người khác với người thực thi. Một quyết định lớn thường cần **nhiều chữ ký trách nhiệm theo từng mặt**, không phải nhiều người bỏ phiếu cho cùng một việc.

### 1.1. Bảy vai trò trong một quyết định

Một mô hình dễ áp dụng:

- **Proposer — người đề xuất:** Nêu vấn đề, phương án, hiệu quả dự kiến, rủi ro, các lựa chọn khác.
- **Domain evaluator — người đánh giá chuyên môn:** Kiểm tra tính đúng đắn kỹ thuật, dữ liệu, bảo mật hoặc nghiệp vụ.
- **Decision owner — người có quyền quyết định:** Chọn thực hiện/không thực hiện trong phạm vi đã được ủy quyền.
- **Risk acceptance owner — người có thẩm quyền chấp nhận rủi ro:** Phê chuẩn một mức hậu quả còn lại đã được định danh, nếu chính sách cho phép.
- **Executor — người thực hiện:** Dùng quyền truy cập hợp lệ, thực hiện đúng phạm vi, ghi change ID.
- **Verifier — người kiểm chứng:** Xác nhận tác động và kiểm soát sau thay đổi; có thể phải độc lập với executor khi rủi ro cao.
- **Communicator/Scribe — người truyền thông/ghi chép:** Đưa thông tin được xác minh tới đúng bên và giữ dấu vết quyết định.

Tùy quy mô incident, một cá nhân có thể kiêm nhiều vai trò nhưng **phải phân biệt vai trò đang đội ở thời điểm nào**. Với dữ liệu tài chính, quyền riêng tư hoặc rủi ro lớn, có thể cần phân tách người thực hiện và người kiểm chứng/phê duyệt.

### 1.2. Quyền quyết định không phải thứ bậc trong sơ đồ tổ chức

Quyền phê duyệt cần dựa trên **phạm vi tài nguyên, trách nhiệm và quy chế ủy quyền**, không chỉ cấp quản lý. Một giám đốc kinh doanh có thể quyết định ưu tiên trải nghiệm người dùng hay mất doanh thu trong khung được giao, nhưng không tự phê duyệt bỏ cơ chế chống giao dịch trùng. Một DBA có thể đánh giá an toàn của failover, nhưng không tự tuyên bố công ty chấp nhận mất dữ liệu khách hàng.

**Nguyên tắc:** Mỗi quyết định quan trọng phải có người **chịu trách nhiệm cuối cùng trong đúng miền rủi ro** và có đường thay thế được chuẩn bị trước.

## 2. Vì sao quyền quyết định phải được chuẩn bị trước incident?

Trong khủng hoảng, thời gian suy nghĩ giảm, thông tin thiếu, nhiều người tham gia cùng lúc và hệ thống có thể suy giảm thêm. Những dấu hiệu thiếu quản trị thường gặp:

1. **Quyết định bị treo:** Operator biết rollback an toàn đã được thử nhưng không biết ai có quyền xác nhận.
2. **Vượt quyền vì áp lực:** Người có credential tự thay đổi dữ liệu production để đạt tỷ lệ recovery nhanh.
3. **Chấp nhận rủi ro sai chủ:** IC nói “được phép mất vài giao dịch” khi owner nghiệp vụ/dữ liệu chưa chấp thuận.
4. **Hai quyết định xung đột:** Một nhóm chuyển traffic sang Region B, nhóm khác vẫn tiếp tục cho ghi tại Region A.
5. **Không rõ trách nhiệm:** “Cả phòng họp đồng ý” nhưng không biết ai chịu trách nhiệm về kết quả và phép kiểm chứng.
6. **Hậu quả không được quản lý:** Tạm tắt kiểm soát một giờ nhưng sau 12 giờ vẫn chưa bật lại.
7. **Truyền thông không nhất quán:** Kỹ thuật báo mitigated; khách hàng được nói resolved dù còn dữ liệu chưa đối soát.

Thiết kế tốt không có nghĩa tạo ra quy trình phê duyệt càng dài càng an toàn. Mục tiêu là **đặt ranh giới trước, trao quyền rõ cho hành động ít rủi ro đã chuẩn hóa và định tuyến nhanh các quyết định vượt ngưỡng tới đúng người**.

### 2.1. Ba nguyên tắc nền tảng

- **Ủy quyền trước trong phạm vi hẹp:** Những thao tác đã được kiểm thử và có stop condition có thể được thực hiện nhanh theo runbook và quyền hạn được định nghĩa.
- **Nâng thẩm quyền theo hậu quả, không theo sự hoảng loạn:** Quyết định càng có khả năng gây mất dữ liệu, vi phạm bảo mật hoặc tác động khó đảo ngược, yêu cầu đánh giá/phê duyệt càng chặt.
- **Ghi quyết định trước hoặc tại thời điểm hành động:** Với ngoại lệ khẩn đã được ủy quyền trước, ghi ngay khi có thể và giữ bằng chứng bù; không “hợp thức hóa” một thao tác vượt quyền bằng chữ ký hồi tố.

## 3. Lập danh mục các quyết định cần chủ sở hữu

Đội nên bắt đầu từ **những lựa chọn có thể xảy ra trong vòng đời sự cố**, thay vì chỉ lập danh sách chức danh.

| Nhóm quyết định | Ví dụ | Miền chuyên môn/chấp nhận rủi ro cần xét |
| --- | --- | --- |
| **Phát hiện và tuyên bố** | Mở incident, thay severity, chuyển major incident | Incident policy, impact người dùng, on-call và IC |
| **Điều phối** | Chọn IC, tách workstream, đổi nhịp cập nhật, huy động vendor | Incident Command, duty coordinator |
| **Thao tác ứng dụng** | Rollback deployment, tắt feature flag, tăng timeout có giới hạn | Service owner, Technical Lead, change policy |
| **Điều khiển lưu lượng** | Chuyển region, giảm traffic, chuyển nhà cung cấp | Platform/network owner, data owner, business owner tùy rủi ro |
| **Khôi phục cơ sở dữ liệu** | Failover primary, restore PITR, phát lại transaction log | Data owner, DBA, approver theo rủi ro, owner nghiệp vụ |
| **Thay đổi trạng thái nghiệp vụ** | Hoàn tiền, đối soát, sửa bản ghi thanh toán, replay job | Data/business/finance owner, security khi có liên quan |
| **Bảo mật và quyền riêng tư** | Cô lập tài khoản, rotate key, xử lý nghi rò rỉ dữ liệu | Security/privacy và thẩm quyền theo quy trình chuyên trách |
| **Dùng quyền khẩn** | Kích hoạt JIT hoặc break-glass do SSO/PAM lỗi | IAM/Security approver, operator và IC biết trạng thái |
| **Giảm chức năng có chủ đích** | Tạm dừng thanh toán trả trước, chỉ phục vụ read-only | Business/service risk owner và technical owner |
| **Truyền thông** | Status page, thông báo khách, thông tin đối tác | Communications authority, pháp lý/privacy nếu cần |
| **Xác nhận và kết thúc** | Tuyên bố mitigated/recovered, đóng incident, chuyển việc tồn | IC theo policy, các owner xác minh, business/data owner khi còn hậu quả |
| **Hậu kiểm và cải tiến** | Chọn action item, chấp thuận rủi ro còn tồn có hạn | Owner hệ thống/miền rủi ro và cấp giám sát |

Danh mục này phải liên kết với **service catalog, bản đồ phụ thuộc, runbook, ma trận quyền, lịch trực và mẫu quyết định**. Khi một dịch vụ mới được đưa vào production hoặc nguồn dữ liệu đổi chủ, cần rà soát lại quyền quyết định tương ứng.

## 4. Phân định trách nhiệm: Incident Commander không phải “siêu admin”

### 4.1. Trách nhiệm điển hình của các vai trò

| Vai trò | Quyền quyết định thường được giao | Giới hạn phải tôn trọng |
| --- | --- | --- |
| **Người trực/phát hiện** | ACK, đánh giá dấu hiệu, kích hoạt incident theo tiêu chí, bắt đầu runbook trong ủy quyền | Không tự chấp nhận mất dữ liệu/tài chính ngoài hạn mức |
| **Incident Commander (IC)** | Điều phối ưu tiên, severity theo policy, phân vai, quản lý nhịp và việc chuyển cấp, đề xuất đóng | Không mặc nhiên có quyền root, ghi dữ liệu hoặc quyết định nghĩa vụ pháp lý |
| **Technical Lead** | Lựa chọn/đề xuất phương án kỹ thuật, tổ chức đánh giá rủi ro, phân công kiểm chứng | Không tự chấp nhận rủi ro ngoài miền kỹ thuật đã được giao |
| **Service Owner** | Chấp thuận thay đổi trong phạm vi dịch vụ được ủy quyền, xác nhận vận hành | Không được bỏ qua an toàn dữ liệu hoặc chính sách bảo mật của miền khác |
| **Platform/Traffic Owner** | Quyết định routing, capacity, control plane theo SOP | Phải phối hợp data owner với stateful failover |
| **Data Owner/DB Lead** | Đánh giá consistency, restore, replication, quyền thay đổi dữ liệu | Không tự thay đổi cam kết tài chính/nghiệp vụ ngoài thẩm quyền |
| **Business/Risk Owner** | Chấp nhận hậu quả chức năng/doanh thu đã định lượng trong phạm vi được ủy quyền | Không miễn trừ luật, ràng buộc an toàn, bảo mật hay mất dữ liệu trái policy |
| **Security/Privacy** | Xử lý miền bảo mật, quyết định chuyên trách theo chính sách | Không thay thế đánh giá tác động nghiệp vụ ở mọi quyết định |
| **IAM/PAM Approver** | Xét cấp quyền đặc biệt/đường truy cập khẩn | Cấp quyền không đồng nghĩa chấp thuận thao tác dự định |
| **Communications Authority** | Duyệt và phát hành thông tin theo đối tượng/kênh | Không tự kết luận nguyên nhân kỹ thuật thiếu bằng chứng |
| **Duty Manager / Executive** | Huy động nguồn lực, quyết định vượt ngưỡng ủy quyền theo quy chế | Không dùng cấp bậc để tự bỏ quy trình hoặc ràng buộc chuyên môn |
| **Scribe** | Ghi và truy vết dữ kiện, quyết định, action/owner | Việc ghi biên bản không làm phát sinh quyền phê duyệt |

Vai trò và thẩm quyền cụ thể **phải do tổ chức phê chuẩn**. Bảng là khung thiết kế cho đào tạo, không quy định quyền pháp lý hoặc nhân sự của một doanh nghiệp cụ thể.

### 4.2. Một người có thể giữ nhiều vai trò nhưng hồ sơ phải tách quyền

Ví dụ trưởng nhóm Payments đang trực đồng thời là Technical Lead và người được ủy quyền cho rollback ứng dụng. Trong nhật ký cần phân biệt:

- “Payments Technical Lead **đề xuất** rollback vì giảm timeout”; 
- “Payments Service Owner **phê duyệt** trong hạn mức thay đổi đã giao”;
- “Payments Operator **thực hiện** change CHG-….”;
- “Data Owner **xác nhận** không có xung đột transaction đang đối soát”.

Nếu tất cả do cùng một người thực hiện trong incident nhỏ và policy cho phép, vẫn ghi nhận từng trách nhiệm. Với quyết định có hậu quả lớn, yêu cầu **đánh giá độc lập hoặc người phê duyệt khác** như chính sách đã đặt.

## 5. Ma trận trách nhiệm ra quyết định

Có thể dùng RACI để xác định **Responsible (thực hiện), Accountable (chịu trách nhiệm quyết định), Consulted (được tham vấn), Informed (cần được báo)**. Tuy nhiên RACI tự nó chưa đủ: cần thêm **risk acceptance owner**, quyền thực thi thực tế và điều kiện phê duyệt.

| Quyết định minh họa | Accountable/decision owner | Responsible/executor | Consulted quan trọng | Informed |
| --- | --- | --- | --- | --- |
| Tuyên bố incident theo trigger | Người được policy ủy quyền/IC khi tiếp nhận | On-call hoặc IC | Service owner nếu cần | Duty, các đội có liên quan |
| Chọn rollback đã chuẩn hóa | Service/technical approver trong hạn mức | Operator có quyền | Data owner nếu có thay đổi schema | IC, Communications nếu có impact |
| Chuyển traffic stateless có giới hạn | Traffic/platform owner theo SOP | Traffic operator | Service owner, capacity owner | IC |
| Chuyển primary DB stateful | Data owner và approver theo risk tier | DBA/platform operator | Service, Security và business owner khi có mất dữ liệu | IC, các đội downstream |
| Tạm dừng trả trước theo phương án đã chuẩn bị | Business risk owner cho hậu quả dịch vụ; technical owner cho tính an toàn | Commerce/Payments operator | CS, Finance, Legal khi phù hợp | IC và Communications |
| Công bố bên ngoài | Communications authority theo chính sách | Người phát hành có quyền | IC/Technical Lead, privacy/legal khi liên quan | CS, lãnh đạo, đội ứng phó |
| Chấp nhận tồn đọng dữ liệu có hạn | Risk owner được ủy quyền cho loại hậu quả đó | Owner theo dõi và đối soát | Data/Security/Business | IC, CS và người dùng khi phải thông báo |

**Cách dùng:** Với mỗi hàng, chỉ định một **đầu mối chịu trách nhiệm chính cho quyết định**, đồng thời liệt kê **các điều kiện bắt buộc từ miền khác**. Chẳng hạn business owner có thể chấp nhận giảm doanh thu nhưng không thể thay cho xác nhận kỹ thuật “không split-brain”.

### 5.1. Kỹ thuật kiểm tra lỗ hổng quyền quyết định

Đặt các câu hỏi:

1. Ai có thể **khởi tạo** quyết định khi thấy nguy cơ, kể cả ngoài giờ?
2. Ai **thật sự có thẩm quyền** ký quyết định, theo nguồn văn bản nào?
3. Nếu một quyết định có **hai miền rủi ro** (dữ liệu và doanh thu), bên nào là điều kiện bắt buộc?
4. Người thực hiện có quyền IAM/PAM nhưng thiếu phê duyệt nghiệp vụ thì sao?
5. Nếu người duyệt chính không nhận page, có người dự phòng được ủy quyền chính thức không?
6. Nếu chưa biết đủ dữ kiện, phương án mặc định an toàn và người chịu trách nhiệm tiếp tục là gì?
7. Bằng chứng phê duyệt và kết quả được lưu vào record nào để người đổi ca tìm được?

Không để ô trống bằng câu “theo thỏa thuận của mọi người trong bridge”. Thỏa thuận tập thể có thể cung cấp ý kiến, nhưng hồ sơ vẫn cần một **quyết định có trách nhiệm và thẩm quyền được xác định**.

## 6. Định nghĩa “chấp nhận rủi ro” đúng nghĩa

**Risk acceptance** là quyết định có chủ ý của người/cơ chế được ủy quyền rằng **mức rủi ro còn lại**, sau khi đã đánh giá biện pháp bảo vệ và các lựa chọn, nằm trong phạm vi tổ chức có thể chịu **với điều kiện, thời gian, theo dõi và trách nhiệm cụ thể**.

Đây **không phải**:

- Đánh dấu sự cố là “không sao” khi chưa đo hậu quả.
- Chuyển trách nhiệm kỹ thuật sang quản lý để khỏi cần kiểm chứng.
- Cam kết rằng một rủi ro sẽ không xảy ra.
- Cho phép vi phạm luật, nghĩa vụ bảo vệ dữ liệu hoặc chuẩn an toàn bắt buộc chỉ bằng một chữ ký nội bộ.
- Hợp thức hóa một thay đổi đã thực hiện ngoài quyền trước đó.
- Ghi “chấp nhận rủi ro cho đến khi có thời gian sửa” mà không có hạn, điều kiện và người theo dõi.

### 6.1. Các cách xử lý rủi ro khác nhau

| Lựa chọn | Ý nghĩa | Ví dụ ứng phó |
| --- | --- | --- |
| **Avoid (tránh)** | Không thực hiện hoạt động tạo ra rủi ro ngoài ngưỡng | Không failover khi không xác định được writer hợp lệ |
| **Reduce/Mitigate (giảm)** | Áp dụng kiểm soát để giảm xác suất hoặc hậu quả | Chuyển canary có giới hạn, bổ sung giám sát và stop condition |
| **Transfer/Share (chuyển giao/chia sẻ)** | Hợp đồng/bảo hiểm/vendor có thể chuyển một phần hậu quả, không xóa trách nhiệm | Vendor hỗ trợ xử lý nhưng đội nội bộ vẫn chịu trách nhiệm người dùng |
| **Accept (chấp nhận)** | Đồng ý rủi ro còn lại trong thẩm quyền và thời hạn, có theo dõi | Chấp nhận tạm thời chậm email xác nhận trong 30 phút khi đơn đã ghi đúng |
| **Escalate (nâng quyết định)** | Vượt hạn mức/miền của người đang xử lý, cần đúng cấp/owner | Chuyển business risk owner khi tắt kênh thanh toán trọng yếu |

Đội có thể **giảm rủi ro trước rồi chấp nhận phần còn lại**. Ví dụ vô hiệu hóa một tính năng gây lỗi bảo vệ dữ liệu: giảm lỗi chính, nhưng chấp nhận tạm thời thiếu chức năng phụ với thông báo và thời hạn khôi phục.

### 6.2. Phân biệt “rủi ro còn lại” và “tác động chắc chắn”

Giảm khả năng trả trước có thể chắc chắn gây **mất một phần doanh thu**; đó là tác động kinh doanh cần được chủ sở hữu chấp thuận theo thẩm quyền. Rủi ro khác là **khách trả trước bị thu tiền trùng**, có thể chưa xảy ra nhưng hậu quả nghiêm trọng. Hai yếu tố cần được ghi riêng:

- **Known impact:** Mất chức năng, tỷ lệ khách không hoàn tất, chi phí vận hành bổ sung.
- **Potential residual risk:** Sự kiện có thể xảy ra sau biện pháp, độ bất định, khả năng phát hiện và biện pháp ứng phó.

Không lấy chi phí doanh thu thấp hơn để suy rằng rủi ro mất dữ liệu được phép chấp nhận. Các ranh giới về integrity, an toàn, quyền riêng tư hay nghĩa vụ tuân thủ cần **miền phê duyệt riêng**.

## 7. Phân loại rủi ro theo miền và hậu quả

### 7.1. Sáu miền thường cần đánh giá

| Miền | Hậu quả cần cân nhắc | Người đánh giá/chấp thuận điển hình |
| --- | --- | --- |
| **Availability/customer experience** | Số người dùng bị gián đoạn, thời lượng, chức năng thiết yếu | Service owner, IC và business owner theo ngưỡng |
| **Data integrity/consistency** | Ghi thiếu/trùng, trạng thái không thể đối soát, mất dữ liệu | Data owner/DB lead, business risk owner cho hậu quả nghiệp vụ |
| **Security/confidentiality** | Lộ dữ liệu, đặc quyền, xâm nhập, mất kiểm toán | Security/privacy theo policy chuyên trách |
| **Safety/regulated operations** | Tác động sức khỏe, an toàn hoặc lĩnh vực có kiểm soát | Chủ thể chuyên trách và thẩm quyền bắt buộc theo quy định áp dụng |
| **Financial/contractual** | Doanh thu, chi phí hoàn tiền, nghĩa vụ hỗ trợ, phạt hợp đồng | Business/finance/contract owner theo ủy quyền |
| **Reputation/communication** | Thông tin sai, mất niềm tin, cam kết công khai không phù hợp | Communications, business owner và legal khi cần |

Một sự cố có thể nằm trong nhiều miền. **Nhãn “SEV-1” không tự cấp quyền chấp nhận mọi loại rủi ro**. Severity là mức ưu tiên điều phối theo tác động; thẩm quyền chấp nhận rủi ro được xác định bằng **miền hậu quả, quy định và giới hạn được giao**.

### 7.2. Khung đánh giá sơ bộ

Khi đủ dữ kiện, có thể mô tả rủi ro qua:

1. **Scenario:** Sự kiện nào có thể xảy ra nếu làm hoặc không làm?
2. **Likelihood/uncertainty:** Khả năng hoặc mức không chắc chắn; có bằng chứng nào?
3. **Impact:** Người dùng, dữ liệu, tiền, an toàn, thời gian và phạm vi.
4. **Exposure window:** Rủi ro tồn tại trong bao lâu, có tăng theo thời gian không?
5. **Existing controls:** Idempotency, quota, fencing, backup, canary, stop conditions, giám sát.
6. **Residual risk:** Phần còn lại sau kiểm soát.
7. **Risk owner và giới hạn:** Ai được chấp thuận, có vượt ngưỡng không, khi nào bắt buộc dừng?

Không nhất thiết gán xác suất giả chính xác như “rủi ro 3,7%” nếu không có mô hình đáng tin. Trong incident, phân loại theo **độ tin cậy của bằng chứng, hậu quả cực đại hợp lý và mức kiểm soát** hữu ích hơn một con số suy đoán.

### 7.3. Ma trận định tính minh họa

| Xác suất/khả năng xảy ra | Hậu quả thấp | Hậu quả trung bình | Hậu quả cao |
| --- | --- | --- | --- |
| **Thấp** | Theo dõi trong ủy quyền thông thường | Đánh giá control, owner theo policy | Chuyển cấp miền rủi ro vì hậu quả có thể lớn |
| **Trung bình** | Giảm và theo dõi | Cần người có thẩm quyền theo hạn mức | Không thực hiện nếu chưa đủ kiểm soát/phê duyệt |
| **Cao hoặc đã thấy dấu hiệu** | Xử lý nhanh và đo kết quả | Điều phối chặt, người chấp thuận rõ | Dừng phương án gây rủi ro hoặc kích hoạt cơ chế khẩn phù hợp |

**Đây là công cụ thảo luận, không phải policy tự động cho phép thao tác.** Một sự kiện xác suất thấp nhưng có thể gây mất dữ liệu không thể phục hồi vẫn có thể bị cấm tuyệt đối theo quy định của hệ thống.

## 8. Thiết kế tầng thẩm quyền và hạn mức

Để tránh hai cực “ai cũng được quyết định” và “đợi cấp cao nhất”, tổ chức nên đặt **tầng quyết định theo hậu quả và tính đảo ngược**. Ví dụ minh họa:

| Tầng | Đặc điểm | Phương án có thể thuộc tầng | Quy tắc thẩm quyền minh họa |
| --- | --- | --- | --- |
| **T0 — Chuẩn hóa, ít rủi ro** | Đã được thử, phạm vi hẹp, dễ kiểm chứng/hoàn tác | Restart một workload stateless có guardrail | Operator/Service on-call thực hiện trong ủy quyền trước |
| **T1 — Thay đổi dịch vụ có kiểm soát** | Có thể ảnh hưởng người dùng trong cohort/region; rollback và SLI rõ | Rollback release đã xác minh tương thích | Technical/Service owner phê duyệt theo policy, báo IC |
| **T2 — Ảnh hưởng liên đội hoặc nghiệp vụ** | Thay đổi luồng khách hàng/doanh thu, có rủi ro dữ liệu | Tạm tắt trả trước, chuyển provider với giao dịch pending | Technical + business/data risk owners đúng miền và IC điều phối |
| **T3 — Hậu quả lớn/khó đảo** | Có nguy cơ mất dữ liệu, ghi kép, quyền riêng tư hoặc nghĩa vụ đặc thù | Failover DB không xác minh được fencing, restore ghi đè production | Chuyển cấp theo chính sách đặc biệt; dừng khi điều kiện bắt buộc chưa đạt |
| **T4 — Ranh giới không được miễn trừ** | Hành động trái quy định/chính sách bắt buộc hoặc không thể bảo vệ con người/dữ liệu | Tắt kiểm soát bảo mật trọng yếu không có thẩm quyền, phơi lộ dữ liệu | Không có cơ chế “nhận rủi ro” nội bộ thay cho tuân thủ bắt buộc |

**Các tầng T0–T4 chỉ là ví dụ thiết kế.** Một tổ chức phải xác định lại theo dịch vụ, quyền được ủy quyền, luật/quy định áp dụng và appetite của mình. Không có con số doanh thu hoặc RPO mặc định an toàn cho mọi ngành.

### 8.1. Quy định thẩm quyền phải chứa thông số cụ thể

Một ủy quyền hữu dụng nên ghi:

- **Phạm vi:** service_id, environment, region, tài nguyên, cohort và giới hạn lưu lượng.
- **Hành động được phép:** rollback version đã kiểm tra, tắt flag cụ thể, chuyển tối đa tỷ lệ traffic theo SOP.
- **Điều kiện trước hành động:** Dữ liệu, backup, công suất, observability, owner phù hợp.
- **Giới hạn rủi ro:** Không làm mất giao dịch, không mở quyền ngoài phạm vi, không vượt thời gian degrade đã quy định.
- **Người có quyền:** Vai trò trực chính, dự phòng, decision owner và executor, không chỉ tên cá nhân.
- **Cơ chế chứng cứ:** Incident/change ID, ai quyết định, thời điểm, kết quả.
- **Hết hiệu lực:** Phiên bản policy, thời hạn và thay đổi nào khiến ủy quyền phải được review lại.

Ví dụ có thể cho phép **service owner rollback một phiên bản đã qua compatibility test ở một cohort**; nhưng nếu phát hiện migration làm code cũ đọc sai dữ liệu, điều kiện ủy quyền **không còn đúng**, nên phải dừng/chuyển cấp.

## 9. Chuẩn bị bảng quyền quyết định có thể tra cứu

### 9.1. Cấu trúc một bản ghi authority

| Trường | Giải thích |
| --- | --- |
| **decision_type** | Mã quyết định ổn định như application_rollback, region_failover, payment_degrade |
| **applies_to** | Dịch vụ, môi trường, vùng và loại sự cố |
| **decision_owner_role** | Vai trò chịu trách nhiệm quyết định |
| **risk_acceptance_owner_role** | Vai trò chấp nhận phần hậu quả còn lại, nếu có và trong phạm vi được phép |
| **mandatory_consulted** | Data, Security, Business, Legal, Platform tùy loại rủi ro |
| **executor_role / verifier_role** | Người thao tác và người kiểm chứng sau thay đổi |
| **preauthorized_actions** | Biện pháp đã cho phép trước cùng giới hạn |
| **approval_condition** | Khi nào bắt buộc xin duyệt hoặc cần nhiều miền xác nhận |
| **hard_stops** | Những sự kiện phải dừng dù có áp lực khôi phục |
| **fallback_approver** | Vai trò thay thế được ủy quyền chính thức khi người duyệt không nhận |
| **evidence_refs** | Runbook, policy, change/incident record và nguồn audit |
| **version/last_verified** | Hiệu lực và bằng chứng kiểm tra kịch bản |

Nguồn danh sách quyền có thể là một **decision catalog** liên kết tới service catalog, IAM, danh bạ on-call và runbook. Không tạo nhiều bảng RACI mâu thuẫn trong wiki, spreadsheet và ticket. Tài liệu chủ yếu **liên kết tới nguồn hiện hành** để tìm người có thẩm quyền theo ca trực.

### 9.2. Ví dụ YAML về quyền quyết định

Dữ liệu dưới đây là **schema minh họa để tổ chức thảo luận**, không phải cấu hình IAM hoặc quy tắc phê duyệt đang có hiệu lực ở một doanh nghiệp.

~~~yaml
decision_authority:
  policy_id: incident-decision-rights
  version: "example-1.0"
  applies_to:
    service_id: checkout-api
    environment: production
    timezone: Asia/Ho_Chi_Minh
  policy_owner_team: reliability-operations

  types:
    - decision_type: application_rollback
      decision_owner_role: checkout-service-owner-oncall
      executor_role: checkout-operator
      verifier_role: checkout-technical-lead
      risk_acceptance_owner_role: null
      preauthorized_if:
        - target_release_verified
        - schema_and_event_backward_compatible
        - limited_scope_and_live_sli_available
      mandatory_consulted_if:
        - data_or_payment_side_effect_possible
      hard_stops:
        - suspected_data_corruption
        - missing_recovery_verification
      escalation_route: engineering/duty-coordinator

    - decision_type: payment_method_degrade
      decision_owner_role: payments-business-duty
      risk_acceptance_owner_role: commerce-business-risk-owner
      executor_role: commerce-payments-operator
      verifier_role: payments-and-checkout-leads
      mandatory_consulted:
        - payments-data-owner
        - communications-duty
      conditions:
        - alternate_checkout_path_verified
        - customer_impact_bounded
        - pending_transactions_monitored
        - time_limit_and_reversal_plan_recorded
      hard_stops:
        - uncontrolled_duplicate_charge_risk
      fallback_approver_role: delegated-business-duty-backup

    - decision_type: database_primary_failover
      decision_owner_role: data-platform-failover-authority
      risk_acceptance_owner_role: null
      executor_role: database-operator
      verifier_role: independent-data-verifier
      mandatory_consulted:
        - platform-traffic-owner
        - affected-service-owner
      hard_stops:
        - cannot_confirm_single_writer
        - replication_gap_outside_policy
        - no_reliable_recovery_observability
      escalation_route: data-platform/duty-lead

  common_controls:
    require_incident_or_change_id: true
    approval_must_match_scope: true
    time_bound_risk_acceptance: true
    no_implicit_approval_from_privileged_access: true
    require_decision_record: true
    revoke_exception_when_expired: true
    review_after_material_incident: true
~~~

Trong trường hợp **risk_acceptance_owner_role: null**, ý nghĩa là thao tác chỉ được thực hiện khi đáp ứng **ủy quyền/phê duyệt kỹ thuật và không yêu cầu chấp nhận rủi ro ngoài chính sách**; không có nghĩa tổ chức đã chấp nhận mọi hậu quả chưa biết.

### 9.3. Khuyến nghị về nơi lưu nguồn chuẩn

- **Decision catalog / policy repository:** Điều kiện, người có quyền, ngưỡng và bản có hiệu lực.
- **Service catalog:** service_id, owner và đường tới decision catalog.
- **On-call system:** Ai hiện giữ vai trò trực/dự phòng; không đưa tên cố định vào policy.
- **IAM/PAM:** Ai có thể thao tác thật; quyền truy cập có thể khác quyền quyết định.
- **Incident record:** Quyết định đã xảy ra ở incident cụ thể, evidence, thẩm quyền, tình trạng rủi ro.
- **Risk register:** Những rủi ro dài hạn hoặc ngoại lệ còn mở cần giám sát ngoài vòng incident.
- **Runbook:** Bước làm và điều kiện an toàn; tham chiếu tới approval policy thay vì chép một bảng quyền dễ lỗi thời.

## 10. Quy trình quyết định khẩn có thể vận hành

Để không đợi mọi người vào cuộc họp mới biết ai có quyền, cần một **luồng nhanh từ đề xuất đến kiểm chứng**.

~~~mermaid
flowchart TD
    A["Phát hiện ảnh hưởng, đề xuất phương án"] --> B["Ghi mục tiêu, impact, evidence và scope"]
    B --> C{"Phương án thuộc ủy quyền trước, guardrails đều đạt?"}
    C -->|"Có"| D["Decision owner xác nhận điều kiện và thực hiện theo runbook"]
    C -->|"Không"| E["Xác định miền rủi ro, ngưỡng và approver cần thiết"]
    E --> F{"Có hard stop hay nghĩa vụ không thể miễn trừ?"}
    F -->|"Có"| G["Không thực hiện; chọn giảm ảnh hưởng an toàn và chuyển cấp"]
    F -->|"Không"| H["Gọi đúng risk owner/technical authority, gồm tuyến dự phòng"]
    H --> I{"Đã có quyết định hợp lệ trong phạm vi?"}
    I -->|"Chưa"| G
    I -->|"Có"| J["Ghi acceptance/conditions/expiry và người thực hiện"]
    D --> K["Thực hiện có kiểm soát, audit và stop conditions"]
    J --> K
    K --> L["Xác minh SLI, dữ liệu, rủi ro còn lại và cập nhật IC"]
    L --> M{"Điều kiện chấp nhận còn đúng?"}
    M -->|"Không"| N["Dừng, thu hồi ngoại lệ, đánh giá lại/chuyển cấp"]
    M -->|"Có"| O["Theo dõi tới expiry, bàn giao và đóng theo policy"]
~~~

**Không chờ hoàn thành điều tra root cause nếu biện pháp giảm thiểu đã được kiểm chứng và có đủ quyền**. Ngược lại, chưa có dữ kiện bảo đảm an toàn của một thao tác không có nghĩa người duyệt được ký chấp nhận mọi hậu quả để “thử xem”.

### 10.1. Bộ câu hỏi 90 giây cho một đề xuất

IC có thể yêu cầu người đề xuất tóm tắt:

1. **Tác động:** Người dùng đang bị gì và mục tiêu trong 10 phút tới là gì?
2. **Phương án:** Làm gì, trên phạm vi nào, đã được thử chưa?
3. **Độ chắc chắn:** Dữ kiện nào ủng hộ, phần nào còn chưa biết?
4. **Rủi ro có thể phát sinh:** Mất dữ liệu, thu tiền trùng, bảo mật, quá tải, truyền thông sai?
5. **Điểm dừng:** Dấu hiệu nào buộc ngừng hoặc trả về trạng thái an toàn?
6. **Thẩm quyền:** Ai có quyền chấp thuận và ai thực hiện; cần owner miền khác không?
7. **Bằng chứng sau hành động:** SLI/dữ liệu nào, trong bao lâu, ai xác minh?

“90 giây” là **kỹ thuật tóm tắt giao tiếp**, không phải SLA phải ra quyết định trong 90 giây. Quyết định cần nhiều đánh giá vẫn phải có đủ điều kiện.

## 11. Bản ghi chấp nhận rủi ro có cấu trúc

Rủi ro được chấp nhận cần **có thể tìm, có thể hết hạn và có thể thu hồi**. Nếu chỉ nghe trong bridge câu “được rồi, cứ làm đi”, không đủ để vận hành và hậu kiểm.

### 11.1. Các trường tối thiểu

| Trường | Nội dung cần ghi |
| --- | --- |
| **decision_id / incident_id** | Mã để liên kết về sự cố và thay đổi |
| **time / status** | Lúc quyết định, thời hạn hiệu lực, đang đề xuất/chấp thuận/từ chối/hết hạn |
| **decision owner** | Vai trò/người có quyền ra quyết định trong phạm vi |
| **risk acceptance owner** | Người được ủy quyền nhận phần hậu quả còn lại |
| **proposed action** | Biện pháp và lựa chọn bị loại có lý do |
| **scope and boundaries** | Dịch vụ/vùng/cohort, người dùng, loại dữ liệu và giới hạn thời gian |
| **known facts / unknowns** | Dữ liệu, nguồn, độ tin cậy và những giả định chưa có bằng chứng |
| **potential outcomes** | Khả năng và hậu quả của phương án và việc không hành động |
| **mandatory constraints** | Nghĩa vụ không thể miễn trừ, hard stops, review chuyên trách |
| **mitigating controls** | Canary, rollback, idempotency, fencing, monitoring, hạn mức |
| **conditions of acceptance** | Những điều kiện bắt buộc vẫn phải đúng trong suốt thời gian chấp nhận |
| **monitoring / trigger** | Ai theo dõi, chỉ số nào, mốc kiểm tra và điều kiện dừng |
| **expiry and closure** | Lúc hết hạn, người thu hồi hoặc quyết định gia hạn đúng thẩm quyền |
| **evidence and communications** | Approval reference, change ID, kết quả và người cần biết |

**Bản ghi này không chứa mật khẩu, token, dữ liệu cá nhân không cần thiết hoặc lời kết luận chưa xác minh**.

### 11.2. Ví dụ mẫu điền trong một incident

~~~yaml
risk_decision:
  decision_id: RD-INC-2026-0142-01
  incident_id: INC-2026-0142
  recorded_at: "2026-11-20T09:18:00+07:00"
  status: APPROVED_WITH_CONDITIONS

  situation:
    confirmed:
      - paid_checkout_failure_in_region_a
      - cash_on_delivery_journey_still_available
    unknown:
      - all_pending_payment_states
      - root_cause_of_provider_timeouts
    evidence:
      - incident://INC-2026-0142/journey-dashboard
      - incident://INC-2026-0142/pending-transaction-report

  proposal:
    action: temporarily_disable_new_prepaid_checkout_for_region_a
    scope: new_prepaid_orders_only_in_region_a
    objective: prevent_additional_uncertain_payment_states
    alternatives_considered:
      - continue_with_increased_monitoring
      - switch_to_backup_payment_provider_after_readiness_check

  residual_risk:
    known_impact: prepaid_checkout_unavailable_in_scope
    potential_impact: some_customers_abandon_or_delay_purchase
    excluded_unacceptable_risk: uncontrolled_duplicate_charge
    assessment: time_bound_business_degradation

  authority:
    decision_owner: payments-business-duty
    risk_acceptance_owner: commerce-business-risk-owner
    technical_assessment: checkout-technical-lead
    mandatory_consulted: [payments-data-owner, communications-duty]
    executor: commerce-payments-operator
    verifier: checkout-oncall

  controls:
    - preserve_existing_pending_transactions
    - keep_cash_on_delivery_path_operational
    - monitor_checkout_by_payment_method_and_region
    - do_not_retry_unknown_payment_states
    - publish_approved_customer_guidance
  stop_conditions:
    - alternate_checkout_path_degrades
    - unexpected_payment_data_inconsistency
    - scope_expands_beyond_region_a

  validity:
    starts_at: "2026-11-20T09:20:00+07:00"
    expires_at: "2026-11-20T09:50:00+07:00"
    review_at: "2026-11-20T09:35:00+07:00"
    monitoring_owner: commerce-reliability
    return_to_normal_requires: payment_recovery_and_reconciliation_review

  evidence:
    approval_reference: incident://INC-2026-0142/approvals/01
    change_reference: incident://INC-2026-0142/changes/03
    verification_reference: pending
~~~

**Lưu ý:** Các mã, role, thời điểm và giới hạn ở ví dụ là giả định cho đào tạo. Chúng **không cho phép mặc định** tắt một phương thức thanh toán trong môi trường thật. Policy tại tổ chức phải định nghĩa thẩm quyền, loại chấp nhận rủi ro và nghĩa vụ thông tin khách hàng.

### 11.3. Quyết định có thể bị từ chối

Một bản ghi **REJECTED** vẫn hữu ích: nêu đề xuất, lý do không đủ điều kiện, nguồn bằng chứng và phương án thay thế. Khi doanh nghiệp bị gián đoạn nghiêm trọng, ghi từ chối một phương án nguy hiểm không có nghĩa đội “không hành động”; đó có thể là **quyết định bảo vệ tính đúng đắn**.

Không nên xóa lịch sử phê duyệt cũ khi điều kiện thay đổi. Dùng **decision version** hoặc dòng thay đổi trạng thái để tái dựng tại sao một biện pháp từng được phép và về sau bị dừng.

## 12. Quyền quyết định kỹ thuật với rollback, traffic shift và restore

### 12.1. Rollback ứng dụng hoặc cấu hình

**Được ủy quyền trước** có thể là rollback một release đã được kiểm tra tương thích schema, có thể chọn cohort nhỏ, đo SLI, có đường hoàn tác, không tạo thay đổi dữ liệu bất ngờ. Một người trực được phép thực hiện trong phạm vi T0/T1 của chính sách.

**Phải đánh giá lại** khi:

- Migration đã thay đổi schema hoặc dữ liệu mà phiên bản cũ không hiểu.
- Thao tác có thể làm mất tính tương thích event/API với consumer.
- Rollback ảnh hưởng nhiều dịch vụ hoặc nhiều region hơn ủy quyền.
- Thiếu telemetry đáng tin để xác minh kết quả.
- Có nguy cơ thu tiền trùng, xử lý đơn trùng hoặc ghi dữ liệu không thể hoàn tác.

Một nút rollback có sẵn trong CI/CD chỉ thể hiện **khả năng kỹ thuật**, không tự chứng minh **thẩm quyền hoặc an toàn**.

### 12.2. Chuyển traffic sang vùng hoặc nhà cung cấp khác

Các quyết định cần được phân tách:

1. **Traffic owner** đánh giá routing, DNS/LB, connection drain, capacity và quota.
2. **Service/Technical Lead** đánh giá behavior, session, dependency và SLI.
3. **Data owner** xác nhận replication, commit semantics, idempotency và một writer hợp lệ khi cần.
4. **Business/risk owner** xem xét phần giảm chức năng, chi phí, hợp đồng hoặc tác động đến khách.
5. **IC** giữ nhận thức tình huống và bảo đảm quyết định không xung đột với những thay đổi khác.

Một **hard stop** quan trọng: **không xác định được writer hợp lệ hoặc cơ chế fencing của database một-writer**. Không ai có thể biến rủi ro split-brain thành thao tác an toàn chỉ bằng cách ký “chấp nhận hậu quả” nếu chính sách và ràng buộc dữ liệu không cho phép.

### 12.3. Restore/PITR và sửa dữ liệu

Khôi phục bản backup không đồng nghĩa “quay về trạng thái đúng” của toàn bộ doanh nghiệp. Một bản DB phục hồi ở 10:00 có thể không chứa thanh toán được chấp thuận lúc 10:01. Người có quyền DBA có thể restore trong môi trường cô lập để đối soát; **ghi đè production** đòi hỏi thẩm quyền và kế hoạch rủi ro khác hẳn.

Trước quyết định restore có ảnh hưởng dữ liệu thật, cần:

- Xác minh backup/log chain, recovery point, khóa giải mã và tính sẵn sàng.
- Tìm những giao dịch hợp lệ **sau** điểm phục hồi và nguồn độc lập để đối soát.
- Đánh giá tác động tới hệ thống khác như Payment Provider, Event Bus, CRM hoặc Inventory.
- Làm rõ **RPO được phê duyệt** theo loại dữ liệu và nghĩa vụ nghiệp vụ; không dùng ngưỡng RPO như “giấy phép bỏ dữ liệu”.
- Đặt nguyên tắc retry/idempotency, phạm vi dữ liệu được sửa và điều kiện dừng.
- Ghi **Data Owner, Business/Risk Owner, Technical Approver, người thực hiện và verifier** theo chính sách.

### 12.4. Công thức điều phối quyết định

Với mỗi biện pháp khôi phục, hỏi theo thứ tự: **Đã biết hậu quả chưa? → Có điều kiện an toàn không? → Ai có quyền quyết định về hậu quả? → Ai có quyền thao tác? → Ai sẽ kiểm chứng? → Khi nào quyết định hết hiệu lực?**

Nếu bất kỳ câu trả lời bắt buộc nào chưa có, cần **chọn phương án an toàn hơn hoặc chuyển cấp**, không thay câu trả lời bằng kỳ vọng khôi phục nhanh.

## 13. Ranh giới của quyết định liên quan dữ liệu, bảo mật và tuân thủ

Không phải rủi ro nào cũng có thể được chấp nhận chỉ bằng một quy trình nội bộ. Tổ chức phải phân biệt **rủi ro nằm trong appetite đã được phê duyệt**, **ngoại lệ có thể xem xét** và **nghĩa vụ/hard constraints không được tự miễn trừ**.

### 13.1. Tính đúng đắn dữ liệu và giao dịch tài chính

Ví dụ khách đã bị trừ tiền nhưng Order Database không có mã đơn. Một đội có thể đề xuất:

- **Không làm gì thêm, chỉ theo dõi:** Có thể khiến khách không nhận hàng, không phải lựa chọn trung tính.
- **Retry tự động toàn bộ payment:** Có thể thu trùng hoặc tạo trạng thái khó đối soát.
- **Tạm ngừng giao dịch mới thuộc luồng lỗi:** Có thể giảm rủi ro mới nhưng làm suy giảm doanh thu.
- **Đối soát từ nguồn thanh toán, dùng idempotency và xử lý từng nhóm:** Có thể mất thời gian nhưng an toàn hơn.

Quyết định phải đánh giá **cả rủi ro của hành động và rủi ro của việc không hành động**. Tuy vậy, việc doanh nghiệp đồng ý mất doanh thu tạm thời **không tự cho phép** bỏ kiểm tra idempotency, thực hiện ghi dữ liệu không có dấu vết hoặc làm biến mất nghĩa vụ với khách hàng.

**Những điều không được tùy tiện miễn trừ:**

1. Không thực hiện retry/mutation làm tăng nguy cơ giao dịch trùng khi chưa có kiểm soát phù hợp.
2. Không xác nhận “không mất dữ liệu” khi chưa có bằng chứng.
3. Không dùng một backup chưa kiểm chứng để ghi đè nguồn dữ liệu thật chỉ vì RPO dự kiến thấp.
4. Không coi tài khoản DB admin là thẩm quyền thay đổi quy tắc tài chính hoặc nghĩa vụ nghiệp vụ.
5. Không xóa timeline/ledger hoặc chứng cứ quan trọng để đạt chỉ tiêu recovery nhanh.

### 13.2. Bảo mật, quyền riêng tư và điều tra

Trong incident nghi có lộ dữ liệu, một giải pháp nhanh như mở rộng quyền truy cập, tắt audit hoặc gửi toàn bộ log chứa PII vào kênh chat có thể tăng hậu quả. Cần:

- Huy động **Security/Privacy** theo tuyến chuyên trách, kể cả khi IC đã tham gia.
- Phân quyền dữ liệu và bảo toàn chứng cứ theo quy trình được phê duyệt.
- Xác định loại thông tin được phép chia sẻ trong bridge chung và kênh hạn chế.
- Phân biệt **quyết định cô lập rủi ro bảo mật** với **quyết định khôi phục tính sẵn sàng**; đôi khi hai mục tiêu xung đột.
- Khi có yêu cầu pháp lý/hợp đồng hoặc nghĩa vụ thông báo, tham vấn vai trò chuyên trách, **không suy luận thời hạn hay quyền miễn trừ** từ một bảng nội bộ.

**Không dùng “đây là SEV-1” như lý do để bỏ qua mọi kiểm soát bảo mật.** Chính sách có thể cho phép cơ chế khẩn đã thiết kế trước, nhưng phải nêu điều kiện kích hoạt và kiểm soát bù.

### 13.3. An toàn, y tế và các dịch vụ được quản lý chặt

Ở nền tảng đặt lịch khám, việc chấp nhận tạm trễ SMS xác nhận có thể khác xa chấp nhận **hai bệnh nhân cùng được xác nhận một khung giờ không cho phép**, mất thông tin đặt lịch hoặc hiển thị thông tin sai. Với tác động đến sức khỏe/an toàn, cần đưa **chủ thể chuyên trách và quy trình được cấp quyền** vào ma trận quyết định. Không xây dựng rule chung như “mọi quyết định đều được IC chấp nhận nếu kéo dài quá 15 phút”.

**Quy tắc:** Khi chưa biết một ràng buộc có thể miễn trừ hay không, xem đó là **điều kiện cần xác minh với chủ sở hữu pháp lý/chuyên môn**, không tự coi có quyền chấp nhận.

## 14. Khi thiếu dữ kiện: ra quyết định có thể giải thích được

Trong incident, không ai có đủ mọi dữ kiện. Quyền quyết định tốt không đòi hỏi chắc chắn tuyệt đối, nhưng đòi hỏi **nhận diện độ bất định và giảm rủi ro khi hành động**.

### 14.1. Khung đánh giá lựa chọn

| Câu hỏi | Gợi ý trả lời |
| --- | --- |
| **Điều đã biết** | SLI người dùng đang giảm ở một region, trace có timeout |
| **Điều chưa biết** | Payment Provider có tạo giao dịch trùng hay chỉ trả chậm? |
| **Nếu không làm gì** | Số khách bị ảnh hưởng tăng, queue backlog dài hơn |
| **Lựa chọn A** | Tạm tắt trả trước ở một vùng; giảm rủi ro mới, mất một phần doanh thu |
| **Lựa chọn B** | Chuyển sang vendor dự phòng; có thể giữ doanh thu nhưng cần đối soát pending |
| **Lựa chọn C** | Rollback cấu hình; cần kiểm tra tương thích và phiên bản |
| **Lựa chọn ít rủi ro hơn** | Giới hạn tính năng, dừng retry mù, dùng luồng hợp lệ thay thế nếu có |
| **Cần ai quyết định** | Business owner về giảm chức năng; Payments/Data về toàn vẹn; Technical Lead về thay đổi |
| **Cách kiểm soát** | Scope hẹp, limit theo thời gian, dashboard theo phương thức, data reconciliation |

Nếu các phương án đều có nhược điểm, ghi rõ **trade-off**. Một rủi ro “đã được chấp nhận” không đồng nghĩa là phương án tối ưu tuyệt đối; nó là lựa chọn được đưa ra dựa trên dữ kiện tại thời điểm đó trong phạm vi được phép.

### 14.2. Bốn trạng thái chứng cứ

- **Confirmed:** Dữ kiện đã được kiểm tra từ nguồn có thể tin cậy.
- **Probable / credible:** Có tín hiệu đáng tin, nhưng thiếu xác nhận hoàn toàn.
- **Hypothesis:** Giải thích đang được thử, có thể bị bác bỏ.
- **Unknown:** Chưa có dữ kiện; không được suy luận thành an toàn.

Ví dụ “DB replica lag=0 theo dashboard vừa ngừng ingest” không phải **Confirmed**. Phải kiểm tra tuổi dữ liệu trước khi dùng nó làm điều kiện cấp quyền failover.

### 14.3. Giới hạn thời gian không làm mất tính an toàn

IC có thể đặt mốc “cần lựa chọn phương án giảm ảnh hưởng trước phiên cập nhật tiếp theo”, nhưng không được biến deadline này thành quyền bỏ qua điều kiện fencing/đối soát bắt buộc. Nếu thời hạn đến mà chưa có đủ dữ kiện để chuyển traffic, hành động đúng có thể là:

1. Giữ một chế độ suy giảm an toàn.
2. Công bố tác động và điều chưa rõ.
3. Tăng nguồn lực điều tra hoặc gọi vendor/SME.
4. Chuyển cấp đúng thẩm quyền về quyết định còn thiếu.
5. Đặt mốc đánh giá lại dựa trên bằng chứng mới.

Chọn **không thực hiện thao tác nguy hiểm** cũng là một quyết định cần ghi rõ người chịu trách nhiệm và hệ quả đối với khách hàng.

## 15. Khi người có thẩm quyền không phản hồi

Phê duyệt khẩn sẽ không hoạt động nếu chỉ trỏ tới một tên người quản lý không trực ngoài giờ. Cần chuẩn bị **tuyến dự phòng theo vai trò và giới hạn ủy quyền chính thức**.

### 15.1. Cơ chế chuyển cấp thẩm quyền

~~~mermaid
flowchart TD
    A["Phát sinh quyết định vượt ủy quyền của on-call"] --> B["Tìm approver đang trực theo decision catalog"]
    B --> C{"Approver xác nhận và có quyền đúng miền?"}
    C -->|"Có"| D["Đánh giá bằng chứng, guardrails và quyết định"]
    C -->|"Không"| E["Gọi delegated backup / duty authority theo policy"]
    E --> F{"Người dự phòng có ủy quyền hợp lệ?"}
    F -->|"Có"| D
    F -->|"Không"| G["Duty/IC điều phối tìm đúng authority; áp dụng an toàn mặc định"]
    D --> H{"Phê duyệt trong phạm vi và điều kiện?"}
    H -->|"Có"| I["Ghi approval, phạm vi, expiry; operator thực thi"]
    H -->|"Không"| G
    G --> J["Theo dõi rủi ro của việc chờ, truyền thông và gọi cấp có thẩm quyền"]
~~~

Những mốc no-response (chẳng hạn 5 hoặc 10 phút) **phải do tổ chức tự đặt** theo mức tác động và ca trực; đó không phải khoảng thời gian biến người không có quyền thành người có quyền.

### 15.2. Ba mô hình ủy quyền dự phòng

| Mô hình | Khi phù hợp | Điểm cần làm rõ |
| --- | --- | --- |
| **Duty approver có lịch trực** | Quyết định khẩn thường xuyên, nhiều dịch vụ | Người dự phòng có đầy đủ mandate và hạn mức hay chỉ điều phối? |
| **Preauthorization theo điều kiện** | Runbook đã thử, rủi ro có giới hạn và guardrails đo được | Những điều kiện nào cho phép hành động không chờ chữ ký mỗi lần? |
| **Emergency committee/dual control** | Quyết định ảnh hưởng rộng, tài chính/dữ liệu/khóa trọng yếu | Thành phần nào bắt buộc, ai có quyền cuối, phương án khi thiếu thành viên |

**Preauthorization không đồng nghĩa không có trách nhiệm:** Người thực hiện phải xác minh đúng điều kiện và ghi lại. Nếu điều kiện không còn đúng, ủy quyền trước **không áp dụng**.

### 15.3. Không có approver: Quy tắc xử lý an toàn

1. Ghi ai đã được liên hệ, thời điểm, kênh, tình trạng và tuyến dự phòng.
2. Đánh giá biện pháp **được ủy quyền trước** có thể giảm tác động mà không vượt quyền.
3. Giữ hoặc chuyển sang **chế độ an toàn có giới hạn** nếu phù hợp: read-only, ngừng tính năng gây lỗi, không nhận giao dịch mới khi không thể đảm bảo kết quả.
4. Không tự thực hiện quyết định cấm hoặc ngoài phạm vi chỉ vì người duyệt không nghe máy.
5. IC/duty manager tiếp tục chuyển cấp và cập nhật ảnh hưởng; ghi lại quyết định chờ.
6. Sau incident, sửa cấu trúc trực/ủy quyền và diễn tập lại nhánh no-approver.

## 16. Break-glass: Quyền truy cập khẩn không phải quyền chấp nhận rủi ro

Khi SSO/PAM gặp sự cố, tổ chức có thể kích hoạt **break-glass** đã được phê duyệt. Nhưng đây là **cơ chế truy cập**, không phải một chữ ký thay thế cho quyết định kỹ thuật/nghiệp vụ.

| Câu hỏi | Chủ sở hữu khác nhau |
| --- | --- |
| Có được mở phiên đặc quyền không? | IAM/Security và cơ chế emergency access policy |
| Phiên này có thể thao tác trên tài nguyên nào? | IAM/PAM role, scope, TTL, audit |
| Có nên rollback/restore/chuyển vùng không? | Technical/Data/Service decision owner theo loại thao tác |
| Có chấp nhận giảm chức năng hoặc chi phí không? | Business/Risk owner được ủy quyền |
| Có thể công bố điều gì? | Communications authority và chuyên trách khi cần |
| Ai xác nhận khôi phục? | IC dựa trên bằng chứng từ các owner theo policy |

**Sai lầm nghiêm trọng:** “Đã có quyền root khẩn nên được phép restore database production về hôm qua.” Việc mở quyền khẩn có thể là hợp lệ, nhưng restore có thể xóa những giao dịch đã commit; vẫn cần đánh giá dữ liệu và thẩm quyền chấp nhận hậu quả đúng miền.

### 16.1. Khi phải dùng kiểm soát bù

Nếu audit pipeline hoặc hệ thống phê duyệt chính bị lỗi, chỉ dùng **quy trình bù được chấp thuận trước**:

- Gắn incident ID và phạm vi thao tác trong bản ghi tạm có bảo vệ.
- Xác định ai đang giữ quyền và ai giám sát.
- Ghi timestamp, điều kiện kích hoạt, những kiểm soát hiện không hoạt động.
- Đặt giới hạn thao tác; một số thay đổi phải dừng khi không có audit tối thiểu.
- Sau phục hồi, đối soát log API, thu hồi/rotate quyền và hậu kiểm độc lập.

**Không tuyên bố “đủ audit” nếu thực tế chỉ có ghi chép thủ công.** Nêu rõ những vùng mù còn tồn tại.

## 17. Theo dõi, giới hạn thời gian và thu hồi chấp nhận rủi ro

Chấp nhận rủi ro không phải trạng thái vĩnh viễn. Trong incident, bối cảnh có thể thay đổi mỗi vài phút, khiến điều kiện ban đầu không còn đúng.

### 17.1. Vòng đời một quyết định chấp nhận

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Rejected: Không đủ điều kiện / vượt thẩm quyền
    Proposed --> Approved: Đúng owner và guardrails
    Approved --> Active: Bắt đầu trong phạm vi được duyệt
    Active --> Monitoring: Quan sát tác động và rủi ro
    Monitoring --> Reevaluation: Điều kiện thay đổi / tới review_at
    Reevaluation --> Active: Quyết định mới còn hợp lệ
    Reevaluation --> Revoked: Phải dừng hoặc hết hạn
    Monitoring --> Revoked: Đạt stop condition
    Monitoring --> Expired: Hết thời hạn chấp nhận
    Revoked --> Closed: Đã kiểm chứng trạng thái an toàn
    Expired --> Closed: Hoàn tất hoặc có quyết định thay thế
    Rejected --> Closed
    Closed --> [*]
~~~

**Approval** chưa đồng nghĩa đã thực hiện hành động. Một quyết định được chấp thuận nhưng chưa thực thi cần ghi **đã dùng hay không**, để tránh nhầm trong timeline.

### 17.2. Một rủi ro được chấp nhận phải có “đồng hồ”

Ví dụ tạm tắt trả trước ở region A trong 30 phút:

| Mốc | Người chịu trách nhiệm | Câu hỏi cần trả lời |
| --- | --- | --- |
| **T0 — Bắt đầu** | Risk owner/IC/Operator | Phạm vi và biện pháp bù đã được xác minh chưa? |
| **T+15 — Review** | Monitoring owner | Có tác động mới, vùng lan rộng hoặc khách bị ảnh hưởng ngoài dự kiến? |
| **T+30 — Expiry** | Decision/risk owner | Khôi phục, gia hạn theo đúng quyền hay chọn phương án khác? |
| **Khi stop condition** | Operator/IC | Dừng theo runbook, bảo toàn chứng cứ, gọi đúng chuyên môn |
| **Sau khi trở lại bình thường** | Service/Business Owner | Tắt quyền/tính năng ngoại lệ, đối soát, thông báo và đóng bản ghi |

Mốc thời gian chỉ là **ví dụ**. Thời hạn phụ thuộc hậu quả, tốc độ tăng tác động và chính sách. Không nên cài gia hạn tự động vô hạn mà không có người chấp nhận lại.

### 17.3. Điều kiện buộc xem xét lại ngay

- SLI hành trình người dùng xấu hơn hoặc ảnh hưởng vượt phạm vi.
- Có dấu hiệu mất dữ liệu, thanh toán trùng, rò rỉ thông tin hoặc nguy cơ an toàn.
- Nguồn observability không còn đủ tin cậy.
- Giả định cốt lõi bị bác bỏ: provider dự phòng không sẵn sàng, region B có lag, tính năng thay thế cũng lỗi.
- Hết thời hạn, đổi ca, thay IC/risk owner hoặc phát sinh quy định/điều kiện mới.
- Một biện pháp bù không còn hiệu lực hoặc không thể hoàn tác như dự kiến.

Khi điều kiện thay đổi, **quyết định cũ không được hiểu là phê duyệt cho phạm vi mới**. Cần một quyết định mới với người có thẩm quyền đúng miền.

## 18. Bàn giao quyết định giữa ca và giữa các đội

Một incident kéo dài có thể qua nhiều ca trực, trong khi những ngoại lệ vẫn đang có hiệu lực. Nếu bàn giao chỉ nói “đã được duyệt từ đầu ca”, người nhận mới dễ quên giờ hết hạn và stop condition.

### 18.1. Mẫu bàn giao quyền quyết định

~~~text
INCIDENT HANDOFF — DECISION / RISK
Incident ID: <mã>
Current severity/status: <mức và căn cứ>
IC mới / IC cũ: <vai trò và xác nhận bàn giao>
Quyết định còn hiệu lực: <decision ID, phiên bản, action/scope>
Risk owner: <vai trò có thẩm quyền chấp nhận>
Technical executor/verifier: <ai giữ trách nhiệm>
Lý do đã duyệt: <facts, assumptions và nguồn>
Thời gian hiệu lực: <started_at, review_at, expires_at>
Controls và stop conditions: <điều kiện phải tiếp tục đúng>
Tác động hiện tại: <SLI và dữ liệu khách hàng>
Phạm vi chưa biết: <điều cần kiểm tra tiếp>
Quyết định đang chờ: <đề xuất, approver, hạn>
Thao tác/phiên đặc quyền còn mở: <reference, owner, thời hạn>
Người nhận xác nhận: <timestamp và kênh>
~~~

Người nhận phải **xác nhận đã hiểu**; không chỉ được thêm tên vào một ticket. Nếu quyết định hết hạn giữa hai ca, cần xác định ai có quyền **gia hạn hoặc dừng**, không mặc định người trực mới được dùng quyền của người cũ.

### 18.2. Khi trách nhiệm thay đổi

Một quyết định bị tác động bởi thay đổi lớn (ví dụ tăng traffic từ 5% lên 100%) thường yêu cầu **đánh giá lại**. Không dùng approval cũ cho một canary để hợp pháp hóa chuyển toàn bộ vùng. Tương tự, khi incident chuyển từ availability sang nghi rò rỉ dữ liệu, **Security/Privacy** cần tiếp nhận phần thẩm quyền chuyên trách thay vì chỉ tiếp tục theo quyết định cũ của Service Owner.

## 19. Truyền thông về quyết định và rủi ro

Thông tin cần khác nhau giữa **kênh điều phối**, **lãnh đạo** và **khách hàng**, nhưng phải dựa trên cùng trạng thái được xác minh.

### 19.1. Ba cấp thông tin

| Người nhận | Nội dung phù hợp | Điều nên tránh |
| --- | --- | --- |
| **IC/technical bridge** | Phương án, bằng chứng, giả thuyết, decision ID, người có quyền, guardrail và stop condition | Đưa quyết định trong DM không quay về record chính |
| **Business/duty leadership** | Tác động khách hàng/doanh thu, lựa chọn trade-off, rủi ro đã chấp nhận, giới hạn, giờ xem lại | Bắt quản lý quyết định về schema/replication nếu không thuộc chuyên môn |
| **Customers/partners** | Chức năng ảnh hưởng, phạm vi, hướng dẫn an toàn, trạng thái và lần cập nhật tiếp | Công bố tên cá nhân, bí mật nội bộ, root cause suy đoán hoặc phê duyệt chưa có |

Chấp nhận rủi ro bên trong **không thay thế nghĩa vụ thông tin ra bên ngoài** nếu chính sách, hợp đồng hoặc quy định yêu cầu. Communications phải xác minh đối tượng nhận thông tin và nội dung được phép công bố.

### 19.2. Ví dụ cập nhật nội bộ sau quyết định

> “INC-2026-0142 — Từ 09:20, đội Checkout tạm ngừng nhận thanh toán trả trước mới ở region A theo quyết định RD-01 của vai trò business risk owner trong phạm vi đã giao. Thanh toán trả sau vẫn khả dụng theo phép kiểm tra hiện tại. Payments và Data Platform tiếp tục đối soát giao dịch pending; chưa xác nhận root cause. Điều kiện dừng: luồng thay thế suy giảm hoặc xuất hiện giao dịch không nhất quán. Đánh giá lại 09:35, quyết định hết hạn 09:50 nếu không được phê duyệt lại.”

Thông điệp này có ích cho người tiếp nhận ca vì chứa **phạm vi, người chịu trách nhiệm, thời hạn và điều chưa biết**. Nếu một biện pháp là tạm thời, không trình bày nó như trạng thái vận hành bình thường dài hạn.

### 19.3. Ví dụ thông báo cho khách hàng

> “Chúng tôi đang tạm thời hạn chế phương thức thanh toán trả trước ở một khu vực vì một số giao dịch có thể không hoàn tất như kỳ vọng. Các phương thức thay thế còn hiển thị trong ứng dụng có thể được sử dụng nếu phù hợp. Nếu đã bị trừ tiền nhưng chưa nhận xác nhận đơn, vui lòng kiểm tra trạng thái qua kênh hỗ trợ trước khi thử lại. Chúng tôi sẽ cập nhật khi có thêm kết quả xác minh.”

**Mẫu minh họa này cần Communications duyệt trước khi phát hành.** Nó mô tả tác động và hướng dẫn an toàn, không công bố một giả thuyết về nguyên nhân hoặc hứa ETA chưa có bằng chứng.

## 20. Tình huống 1: Chọn giảm thiểu sự cố thanh toán

### 20.1. Bối cảnh và các phương án

Một hệ thống bán hàng có Checkout API, Payment Adapter, Order Database, PSP-A và PSP-B. Trong region A, từ 02:12 tỷ lệ giao dịch trả trước hoàn tất giảm từ khoảng 98% xuống 68%. Bộ phận hỗ trợ nhận phản ánh **đã trừ tiền nhưng chưa có mã đơn**. Có thay đổi cấu hình routing trước đó, nhưng chưa xác định nguyên nhân. Thanh toán khi nhận hàng vẫn khả dụng ở phần lớn luồng.

Ba phương án được đề xuất:

| Phương án | Lợi ích có thể có | Rủi ro và điều kiện |
| --- | --- | --- |
| **A — Rollback routing** | Có thể đảo nhanh thay đổi tương quan về thời gian | Cần xác nhận config đích tương thích, không làm replay giao dịch pending |
| **B — Chuyển sang PSP-B** | Có thể duy trì phương thức trả trước | Phải kiểm tra readiness, idempotency, contract, trạng thái PSP-A và đường đối soát |
| **C — Tạm ngừng trả trước ở region A** | Giảm giao dịch mới có trạng thái khó kiểm chứng; giữ luồng thay thế | Gây mất doanh thu, cần business risk owner và truyền thông; không giải quyết giao dịch cũ |

Đội không được mặc định B tốt nhất vì giữ doanh thu, cũng không được mặc định C luôn an toàn. Mọi lựa chọn phải đánh giá nguồn dữ liệu thật, tác động nghiệp vụ và quyền quyết định.

### 20.2. Timeline ra quyết định minh họa

| Thời điểm | Sự kiện / quyết định | Thẩm quyền và bằng chứng |
| --- | --- | --- |
| **02:12** | On-call nhận alert journey success giảm | Xác minh môi trường, phân đoạn, tuổi dữ liệu |
| **02:15** | Tuyên bố incident, gọi IC, Payments, Data Platform | Người được policy ủy quyền; ghi impact và unknowns |
| **02:18** | IC yêu cầu ba phương án và guardrails | IC điều phối, không tự cấp quyền thanh toán |
| **02:21** | Technical Lead xác nhận rollback config chưa được kiểm tra với giao dịch pending | Phương án A chưa đủ điều kiện an toàn |
| **02:23** | Payments cho biết PSP-B sẵn nhưng chưa xác định trạng thái giao dịch ở PSP-A | Phương án B cần dữ kiện idempotency và đối soát |
| **02:25** | Business risk owner và technical/data owners đánh giá tạm ngừng trả trước có phạm vi | Xác minh luồng thay thế, nghĩa vụ khách hàng, thời hạn |
| **02:27** | Quyết định C được chấp thuận **có điều kiện và thời hạn** trong phạm vi được ủy quyền | Decision ID, owner, scope, expiry, stop conditions |
| **02:30** | Operator áp dụng cấu hình; hành trình thay thế ổn định | Change ID, SLI và kiểm tra khách hàng |
| **02:35** | IC thông báo mitigated một phần, giữ workstream đối soát | Không tuyên bố dữ liệu đã recovered |
| **03:00** | Đánh giá lại rủi ro và giải pháp lâu hơn | Quyết định mới nếu mở lại trả trước/chuyển provider |

Các thời điểm và con số **chỉ là ví dụ đào tạo**, không phải ngưỡng severity, thời gian khôi phục hoặc policy phê duyệt áp dụng mọi nơi.

### 20.3. Nhận diện ranh giới

Business owner có thể chấp nhận **giảm chức năng/doanh thu** trong phạm vi được giao; Payments/Data vẫn phải bảo vệ **giao dịch đã phát sinh**. Nếu Data Platform phát hiện trạng thái bất nhất hoặc cơ chế tắt tính năng gây retry tự động, điều kiện phê duyệt ban đầu bị phá vỡ: **dừng, xem xét lại và ghi quyết định mới**.

Một thông báo khách hàng không được nói “mọi giao dịch cũ đều an toàn” khi đối soát chưa xong. Đóng incident phải theo điều kiện phục hồi và nghĩa vụ xử lý hậu quả còn tồn với owner/hạn.

## 21. Tình huống 2: Chuyển vùng khi có nguy cơ split-brain

### 21.1. Bối cảnh

Region A có database primary và phục vụ traffic chính. Region B giữ replica bất đồng bộ. Tại 14:08, network lỗi làm khách hàng mất kết nối từng đợt với A; người trực đề xuất nâng B thành primary và đổi traffic toàn bộ để đạt RTO. Chưa xác minh A đã ngừng ghi hay replication lag cuối cùng.

**Hai quyết định khác nhau cần được phối hợp:**

1. **Traffic decision:** Có chuyển request sang B không, với công suất và routing nào?
2. **Data authority decision:** B có thể nhận ghi không, có cơ chế fencing A và bằng chứng về transaction log/commit hay không?

### 21.2. Bảng quyết định

| Điều cần biết | Ai đánh giá | Nếu không có bằng chứng |
| --- | --- | --- |
| A đã bị cô lập khỏi quyền ghi hoặc fencing hợp lệ? | Data Platform/DB failover authority | **Không nâng B thành writer** theo policy một-writer |
| B đã áp dụng commit/log đến điểm chấp nhận được? | DB lead và data owner | Không hứa RPO; đánh giá read-only hoặc giữ ghi tạm dừng |
| B đủ công suất, certificates, KMS và vendor callbacks? | Platform/Traffic owner | Không chuyển 100% request chỉ vì pod B Healthy |
| Hành trình đặt hàng/thanh toán đầu-cuối ở B chạy đúng? | Service owner/Technical Lead | Chỉ cân nhắc traffic thử an toàn phù hợp |
| Tác động khi không chuyển? | IC + Business owner | Truyền thông trung thực, quyết định suy giảm chức năng trong hạn mức |
| Quyền thực thi và audit? | IAM/operator | Không dùng quyền admin chung không kiểm soát |

### 21.3. Quyết định đúng khi chưa có fencing

Một IC có thể tuyên bố **ưu tiên bảo vệ tính nhất quán dữ liệu**, tiếp tục phối hợp với DB/Traffic owners, cân nhắc tạm phục vụ read-only và công bố ảnh hưởng. Không thể yêu cầu “business owner chấp nhận split-brain” như một lối tắt nếu hệ thống không có quy trình xử lý dữ liệu xung đột được phê duyệt.

Sau khi chứng minh fencing, lag và capacity, **decision owner kỹ thuật** có thể cho phép failover theo SOP. Các hậu quả kinh doanh còn lại cần được nhận diện riêng. Failback về A cũng phải có quyết định và kiểm chứng dữ liệu mới; approval cho failover không tự cho phép failback không giới hạn.

## 22. Tình huống 3: SSO lỗi và đề xuất dùng quyền break-glass

### 22.1. Bối cảnh

Identity provider phục vụ cả login khách hàng và SSO của nhân viên. Từ 22:10 người dùng không tạo được phiên; on-call không vào dashboard, PAM hoặc cloud console qua đường thường. Có một danh tính truy cập khẩn đã được tổ chức phê duyệt, với cơ chế custody và audit riêng.

### 22.2. Tách ba quyết định

| Vấn đề | Quyền quyết định | Điều kiện không được bỏ qua |
| --- | --- | --- |
| Tuyên bố major incident do login gián đoạn | Incident policy/on-call/IC | Impact thực tế, gọi đúng owner |
| Cho phép kích hoạt break-glass khi SSO không dùng được | IAM/Security emergency-access authority | Xác thực mạnh phù hợp, phạm vi, người chịu trách nhiệm, audit hoặc kiểm soát bù |
| Quyết định thay đổi routing/khôi phục Identity | Technical/Identity service authority | Runbook, trạng thái hệ thống, guardrails, phép kiểm chứng |
| Chấp nhận suy giảm một tính năng không cốt lõi | Business risk owner đúng hạn mức | Phạm vi, thời hạn, điều kiện dừng và thông tin người dùng |
| Công bố ảnh hưởng của login | Communications authority | Chỉ dùng thông tin đã xác minh, yêu cầu chuyên trách khi cần |

Nếu operator nhận quyền khẩn để đọc console, không được mặc nhiên tăng phạm vi thành thay đổi IAM toàn tổ chức. Nếu kênh phê duyệt chính cũng phụ thuộc SSO, sử dụng **đường duyệt dự phòng đã được ủy quyền trước**, ghi thời gian và nguồn chứng cứ; không tự cho rằng “IC nói đồng ý qua điện thoại” đủ cho mọi hành động.

### 22.3. Sau khi dịch vụ trở lại

Xác minh hai tuyến: **login khách hàng** và **khả năng truy cập công cụ vận hành**. Sau đó thu hồi/rotate chứng thực theo policy, kiểm tra audit, đóng phiên khẩn, ghi bản quyết định và những hạn chế còn tồn. Một incident có thể đã **recovered** về mặt người dùng nhưng vẫn có **action bảo mật** phải hoàn thành; owner, hạn và kênh theo dõi cần rõ.

## 23. Diễn tập quyền quyết định và khả năng chấp nhận rủi ro

### 23.1. Mục tiêu diễn tập

Một tabletop về decision rights phải kiểm tra:

1. Người nhận page có **tìm đúng policy và owner quyết định** khi không được nhắc trước không?
2. IC có phân biệt **điều phối** với **phê duyệt chuyên môn và chấp nhận rủi ro nghiệp vụ** không?
3. Các owner có nhận ra **hard stops**, thiếu bằng chứng hoặc rủi ro vượt hạn mức không?
4. Khi approver không trả lời, có **ủy quyền dự phòng thật** và phương án an toàn trong lúc chờ không?
5. Khi quyết định có điều kiện được ban hành, có **scope, thời hạn, monitoring và stop triggers** không?
6. Khi đổi ca, người mới có biết những ngoại lệ còn hiệu lực và thời gian hết hạn không?
7. Khi dữ liệu mới bác bỏ giả định, đội có **thu hồi/chỉnh quyết định** và cập nhật thông điệp không?

Chấm **quy trình và bằng chứng**, không chấm tốc độ “nói yes”. Người dừng một thao tác nguy hiểm đúng lúc nên được ghi nhận là phát hiện một ranh giới an toàn, không bị coi là cản trở khôi phục.

### 23.2. Kịch bản tabletop 40 phút (minh họa)

**Thành phần:** Exercise Controller, người trực Checkout, IC, Technical Lead, Data Owner, Business Risk Owner, IAM/Security, Communications và Scribe. Người quan sát có thể đưa ra inject từ nhiều nguồn; không cần chạm production.

| Inject | Giả định xuất hiện | Quyết định/bằng chứng cần kiểm tra |
| --- | --- | --- |
| **1 — Phát hiện** | Paid-checkout giảm 30%, một số khách phản ánh trừ tiền chưa có đơn | Ai tuyên bố incident; ghi impact và unknowns thế nào? |
| **2 — Phương án nhanh** | Service owner đề xuất rollback dù chưa rõ schema compatibility | Có stop condition và người đánh giá data không? |
| **3 — Lựa chọn kinh doanh** | Business team đề xuất tạm tắt trả trước 30 phút | Ai có mandate, giới hạn vùng, phê duyệt truyền thông? |
| **4 — Người duyệt mất liên lạc** | Business risk owner chính không ACK | Có delegated backup đúng quyền hay áp dụng an toàn mặc định? |
| **5 — Rủi ro mới** | Sau khi giảm chức năng, lượng trả sau cũng suy giảm | Có dừng/thu hồi hoặc đánh giá lại decision không? |
| **6 — Thiếu observability** | Dashboard không còn ingest dữ liệu mới | Có tiếp tục thay đổi không; nguồn đo độc lập nào? |
| **7 — Đổi ca** | IC và owner đổi ca lúc quyết định còn 5 phút hiệu lực | Người mới có xác nhận expiry, scope, risk và actions? |
| **8 — Recovery** | Giao dịch mới bình thường, còn pending transactions | Ai xác nhận recovered, ai quản lý rủi ro tồn và thông báo? |

Các mốc thời gian diễn tập chỉ là **gợi ý tổ chức tabletop**, không phải yêu cầu bắt buộc cho incident thực.

### 23.3. Cách đánh giá kết quả

| Tiêu chí | PASS khi | FAIL/BLOCKED nếu |
| --- | --- | --- |
| **Authority traceability** | Tìm được decision owner và risk owner đúng miền, đúng lịch trực | “Người cao nhất quyết định” nhưng không có ủy quyền |
| **Scope control** | Quyết định ghi rõ tài nguyên/cohort/thời hạn | Approval không giới hạn cho toàn production |
| **Hard-stop recognition** | Có người nêu và bảo vệ điều kiện không được vượt | Đề xuất bỏ kiểm tra dữ liệu vì cần nhanh |
| **Evidence quality** | Có facts, unknowns, lựa chọn và nguồn tham chiếu | Quyết định dựa trên khẳng định không được xác minh |
| **Fallback approval** | Tuyến approver dự phòng thực sự được ủy quyền | Chỉ có số điện thoại người quản lý chưa xác nhận |
| **Monitoring and expiry** | Có owner, review_at, expiry và điều kiện dừng | Quyết định “để tạm” vô thời hạn |
| **Handoff** | Người mới nhận trách nhiệm và biết ngoại lệ đang hiệu lực | Trách nhiệm mất giữa hai ca |
| **Communications alignment** | Cập nhật phù hợp tác động và độ chắc chắn | Public status chứa root cause suy đoán |
| **Learning** | Có hành động cải tiến và phép kiểm tra lại | Chỉ kết luận “cần cẩn thận hơn” |

Nếu chưa kiểm thử thực tế phê duyệt ngoài giờ, ghi **NOT TESTED**, không suy rằng tài liệu có tên backup tức là tuyến hoạt động.

## 24. Quản trị decision catalog và hành động cải tiến

### 24.1. Những thay đổi buộc rà soát thẩm quyền

| Thay đổi | Cần cập nhật gì? |
| --- | --- |
| Đội sở hữu dịch vụ thay đổi | Decision owner, on-call route, phạm vi approval và runbook |
| Thêm region/cloud/vendor | Quyền traffic/failover, data ownership, business/contract risk |
| Thay schema, event, payment flow | Điều kiện rollback, idempotency, ngưỡng data risk |
| Đổi SSO/IAM/PAM | Emergency approver, break-glass custody, audit và revoke |
| Thay nghĩa vụ bảo vệ dữ liệu/hợp đồng | Ranh giới chấp nhận rủi ro và thẩm quyền chuyên trách |
| Tạo sản phẩm mới/có rủi ro an toàn | Tầng quyền quyết định và người đánh giá chuyên môn mới |
| Incident phát hiện approval chậm | Tuyến dự phòng, preauthorization và ca trực thực tế |
| Postmortem phát hiện quyết định thiếu dấu vết | Decision record template, Scribe workflow và audit |

Không nên có **nhiều danh mục thẩm quyền mâu thuẫn** trong wiki và bảng tính. Hãy xác định nguồn chính, quyền sửa, reviewer, phiên bản, thời điểm cập nhật và cách phân phối tới on-call.

### 24.2. Số đo để đánh giá chất lượng, không quy lỗi

| Chỉ số | Định nghĩa tham khảo | Dùng để cải tiến gì? |
| --- | --- | --- |
| **Decision authority coverage** | Tỷ lệ loại quyết định trọng yếu có owner/backup và mandate được xác nhận | Lấp khoảng trống tổ chức |
| **Time to authorized decision** | Thời gian từ khi có đề xuất đủ thông tin đến khi có quyết định hợp lệ | Phát hiện điểm nghẽn routing/ủy quyền |
| **Decision record completeness** | Tỷ lệ quyết định quan trọng có scope, facts, approver, thời hạn và evidence | Cải thiện template/timeline |
| **Correct-risk-owner rate** | Tỷ lệ quyết định có đúng chủ miền rủi ro liên quan | Phát hiện phê duyệt sai chức năng |
| **Emergency approval fallback success** | Lần diễn tập ngoài giờ tìm được approver dự phòng hợp lệ / tổng lần thử | Kiểm tra lịch trực và phân quyền |
| **Time-bound exception compliance** | Ngoại lệ có expiry và được đóng/đánh giá lại đúng hạn / tổng ngoại lệ | Tránh quyền/rủi ro tồn đọng vô hạn |
| **Stop-condition response** | Tình huống có trigger và được dừng/đánh giá lại kịp thời | Cải thiện giám sát và training |
| **Handoff integrity** | Rủi ro/decision còn hiệu lực được người nhận xác nhận / tổng lần bàn giao | Giảm mất thông tin giữa ca |
| **Postmortem action retest** | Lỗi governance đã sửa và thử lại / tổng lỗi liên quan | Đo năng lực cải tiến thật |

**Không dùng một KPI tốc độ đơn độc** để thúc ép phê duyệt thiếu dữ kiện. Thời gian quyết định phải đọc cùng **rủi ro, hậu quả, độ đầy đủ chứng cứ và chất lượng khôi phục**.

### 24.3. Học từ sự cố không đổ lỗi

Thay vì viết “quản lý X duyệt chậm” hoặc “kỹ sư Y chọn sai”, hỏi:

- Quyền quyết định có được xác định và liên kết từ runbook không?
- Có ai trực với mandate phù hợp hay tất cả approver chỉ hoạt động giờ hành chính?
- Có thể đưa một hành động ít rủi ro vào **ủy quyền trước** sau khi được kiểm chứng không?
- Dữ liệu cần để phê duyệt có sẵn không, dashboard có đủ mới?
- Các ranh giới an toàn đã được diễn đạt rõ hay phải phụ thuộc trí nhớ?
- Quyết định có bị áp dụng vượt phạm vi sau khi tình huống thay đổi?
- Thông tin về risk expiry có mất khi chuyển ca không?

Hành động cải tiến nên cụ thể: **“Data Platform bổ sung bước fencing verification vào runbook failover trước ngày X; bằng chứng hoàn tất là game day TR-02 PASS”** tốt hơn “nâng cao ý thức quyết định”.

## 25. Bài tập thực hành

**Bối cảnh:** Hệ thống đặt lịch khám gồm Appointment API, Identity, Slot Database, Payment Adapter, Event Bus và Notification Worker, triển khai hai region. Một lịch được coi hoàn tất khi slot được giữ hợp lệ, bản ghi đặt lịch có mã và thanh toán (nếu dùng trả trước) có trạng thái rõ. SMS chỉ là bước thông báo sau đó. Region B là vùng dự phòng, Slot Database có replication bất đồng bộ.

Trong một sự cố giả lập:

- **A — 08:05:** Người dùng đăng nhập không được; SSO của nhân viên cũng lỗi, khiến JIT thường không hoạt động.
- **B — 08:09:** Một số lịch trả trước bị trừ tiền nhưng chưa có mã lịch; đội kỹ thuật đề xuất retry toàn bộ transaction.
- **C — 08:13:** Region A đứt kết nối từng đợt; có người đề xuất chuyển 100% traffic sang B, chưa biết lag/fencing.
- **D — 08:17:** Business owner đề xuất tạm dừng đặt lịch trả trước, giữ đặt lịch tại cơ sở và đối soát phần còn tồn.
- **E — 08:22:** Người phê duyệt kinh doanh chính không phản hồi; một kỹ sư có quyền admin production.
- **F — 08:30:** Notification Worker báo backlog, nhưng nhiều lịch mới đã được tạo thành công.

**Yêu cầu:**

1. Lập **ma trận decision rights** cho ít nhất sáu loại quyết định: tuyên bố incident, kích hoạt break-glass, retry giao dịch, chuyển vùng, tạm dừng trả trước và công bố bên ngoài.
2. Với mỗi loại, xác định **proposer, decision owner, risk acceptance owner (nếu có), executor, consulted và verifier**. Giải thích vì sao IC không thể thay thế toàn bộ các vai trò.
3. Viết **ba hard stops** cho tình huống B/C và giải thích tại sao một chữ ký chấp nhận rủi ro không tự vô hiệu chúng.
4. Đánh giá **rủi ro của hành động và không hành động** cho hai phương án retry hàng loạt và tạm dừng trả trước. Đề xuất biện pháp giảm rủi ro ít tác động hơn.
5. Với A, phân biệt quyền kích hoạt break-glass và quyền thay đổi Identity; ghi điều kiện, audit và cách thu hồi.
6. Với E, thiết kế tuyến approver backup theo vai trò và **một phương án an toàn** trong lúc chưa có người đủ thẩm quyền. Không cho rằng quyền admin là approval.
7. Viết một **risk decision record** có facts/unknowns, action, scope, approval, điều kiện dừng, monitoring owner, review_at và expires_at.
8. Mô tả điều gì khiến decision phải được **thu hồi hoặc xem xét lại** sau 10 phút khi xuất hiện lỗi dữ liệu mới.
9. Viết **bản tin nội bộ** cho IC/duty manager và **bản tin khách hàng** phù hợp độ chắc chắn; không tự tuyên bố hết tác động khi còn đối soát.
10. Đặt tiêu chí mitigated, recovered và closed, bao gồm tính đúng đắn slot/payment, tồn backlog và giao trách nhiệm hậu quả.
11. Thiết kế một tabletop nhiều vai trò, có inject “không tìm được approver”, “SSO lỗi”, “phát hiện lag” và “bàn giao ca”, kèm phương pháp chấm PASS/FAIL.
12. Đề xuất ba hành động cải tiến sau diễn tập, mỗi hành động có **owner, hạn, bằng chứng hoàn thành và phép thử lại**, theo tinh thần postmortem không đổ lỗi.

**Gợi ý tự đối chiếu:**

- **Retry** khi trạng thái thu tiền chưa rõ có thể gây trùng: không cho phép chỉ vì người có quyền thao tác muốn giảm backlog.
- **Chuyển vùng** khi không biết writer ownership và replication lag là hành động có rủi ro dữ liệu cao; cần Data/Traffic owners và guardrails.
- **Tạm dừng phương thức trả trước** gây tác động nghiệp vụ có thể được Business Risk Owner chấp nhận trong phạm vi, nhưng không xóa trách nhiệm đối soát các khoản đã thu.
- **Break-glass** cho phép tiếp cận hệ thống theo cơ chế khẩn có kiểm toán; nó không phải quyền chấp nhận mọi rủi ro dữ liệu.
- **Notification backlog** có thể là hậu quả riêng nếu SMS bất đồng bộ, nhưng vẫn cần theo dõi ảnh hưởng người dùng.
- **Recovery** phải dựa trên trải nghiệm người dùng và tính đúng đắn của slot/payment; một chỉ số API xanh không đủ.

## 26. Checklist nghiệm thu quyền quyết định và chấp nhận rủi ro

- [ ] Có **decision catalog** cho các quyết định trọng yếu: declare/severity, rollback, traffic shift, restore, security, data, comms và closure.
- [ ] Mỗi loại quyết định xác định **decision owner, risk acceptance owner khi cần, executor, verifier, consulted, informed**.
- [ ] Quyền **kích hoạt incident, điều phối IC, phê duyệt thao tác, chấp nhận rủi ro, truy cập thực thi và công bố** được phân biệt.
- [ ] Mỗi vai trò có **tuyến on-call/backup và ủy quyền hiệu lực**, không chỉ tên người trong sơ đồ tổ chức.
- [ ] Có **preauthorization** cho thao tác đã kiểm chứng, phạm vi hẹp và đủ điều kiện dừng.
- [ ] Hành động vượt hạn mức hoặc tác động nhiều miền rủi ro được chuyển cấp tới **đúng chủ thể có thẩm quyền**.
- [ ] Đã xác định **hard stops** về mất dữ liệu, ghi kép, rò rỉ thông tin, an toàn và các ràng buộc bắt buộc theo chính sách.
- [ ] Không coi severity cao, chức danh lãnh đạo hay quyền root là cơ sở tự động bỏ kiểm soát.
- [ ] Một bản **risk acceptance** ghi facts, unknowns, hậu quả, alternatives, scope, authority, controls, monitoring, review_at và expires_at.
- [ ] Có **quy trình không có approver**: route dự phòng được ủy quyền, timer, tình huống giữ an toàn và cách ghi quyết định chờ.
- [ ] Các quyết định liên quan dữ liệu/tiền/riêng tư có **owner chuyên môn và điều kiện phê duyệt riêng**.
- [ ] Phân biệt **đường truy cập break-glass** với **quyền quyết định thao tác**, có audit và thu hồi.
- [ ] Có khả năng ghi **decision ID, incident ID, người ra quyết định, người thực hiện, change ID, timestamp và kết quả**.
- [ ] Mỗi chấp nhận rủi ro có **mốc theo dõi, điều kiện thu hồi, thời hạn và người chịu trách nhiệm**; không tự gia hạn vô hạn.
- [ ] Khi phạm vi thay đổi hoặc phát hiện giả định sai, quyết định được **xem xét lại**, không tái sử dụng approval cũ.
- [ ] Checklist bàn giao ca bao gồm **ngoại lệ/rủi ro còn hiệu lực, giờ hết hạn, việc tồn và người mới xác nhận**.
- [ ] Communications chỉ dùng **dữ kiện đã kiểm chứng** và có quyền duyệt phù hợp; không quy root cause hoặc hứa ETA thiếu cơ sở.
- [ ] Xác nhận mitigated/recovered/closed dựa trên **SLI người dùng, dữ liệu, backlog, phạm vi, hậu quả còn tồn và thẩm quyền phù hợp**.
- [ ] Đã **diễn tập** tình huống nhiều miền rủi ro, thiếu người phê duyệt, kiểm soát bị lỗi và đổi ca.
- [ ] Đã xác định số đo **độ phủ thẩm quyền, thời gian tới quyết định hợp lệ, độ đầy đủ chứng cứ, hạn ngoại lệ và chất lượng handoff**.
- [ ] Sau incident/game day, lỗ hổng thẩm quyền và guardrails được chuyển thành action item có **owner, hạn và phép thử lại**, không đổ lỗi cá nhân.

**Ghi nhớ:** Quản lý sự cố nhanh không đồng nghĩa “người có quyền admin được quyết định mọi thứ”, và chấp nhận rủi ro không phải tấm giấy cho phép bỏ qua an toàn. Tổ chức ứng phó hiệu quả khi đã xác định trước **ai được quyết định điều gì, trong phạm vi nào, dựa trên bằng chứng nào, điều kiện nào bắt buộc dừng, ai chịu hậu quả còn lại và khi nào phải đánh giá lại**. Khi ranh giới này rõ, Incident Command có thể điều phối nhanh, đội kỹ thuật giảm thiểu an toàn, Communications cập nhật trung thực và hậu kiểm chuyển những thiếu sót thành cải tiến đo được.
