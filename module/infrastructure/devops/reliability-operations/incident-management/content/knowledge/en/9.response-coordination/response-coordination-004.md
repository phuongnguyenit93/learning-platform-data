# Phân chia luồng điều tra, giảm thiểu và truyền thông

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao ứng phó sự cố cần triển khai đồng thời ba luồng công việc **điều tra (investigation)**, **giảm thiểu (mitigation)** và **truyền thông (communications)** dưới một cơ chế Incident Command thống nhất.
2. Xác định đầu vào, đầu ra, người chịu trách nhiệm, điểm bàn giao và giới hạn quyền quyết định của từng luồng, kể cả khi một người phải kiêm nhiệm nhiều vai trò.
3. Thiết kế cơ chế cập nhật hai chiều để kết quả điều tra thay đổi kế hoạch giảm thiểu, kết quả giảm thiểu cập nhật điều tra, và truyền thông luôn dựa trên dữ kiện đã xác nhận.
4. Quản lý những phụ thuộc, xung đột và thay đổi khẩn cấp bằng danh sách hành động, nhật ký quyết định và điểm đánh giá rõ ràng.
5. Điều phối một tình huống thực tế từ phát hiện sự cố đến giảm ảnh hưởng, xác nhận phục hồi, truyền thông và bàn giao hậu kiểm.

Đây là bài thuộc chương **Điều phối ứng phó** trong năng lực **DEVOPS_INCIDENT_MANAGEMENT**: quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung tập trung vào cách **phân chia công việc đang diễn ra** để bảo vệ người dùng và duy trì quyết định nhất quán; nguyên nhân gốc có thể được xác minh đầy đủ ở giai đoạn hậu kiểm.

> **Nguyên tắc:** Tách luồng công việc để nhiều việc quan trọng tiến triển song song, nhưng giữ **một mã sự cố, một người/chức năng điều phối rõ ràng và một bức tranh hiện trạng được cập nhật liên tục**. Ba luồng phải trao đổi kết quả, phụ thuộc và rủi ro qua kênh chính; không được trở thành ba “đội tác chiến” độc lập.

## 1. Vì sao phải chia luồng thay vì để mọi người cùng debug?

Khi một hệ thống đang suy giảm, công việc phát sinh cùng lúc:

- Cần tìm **chuyện gì đang hỏng và bằng chứng nào có thể phân biệt các giả thuyết**.
- Cần **giảm tác động ngay**, đôi khi trước cả khi biết nguyên nhân.
- Cần nói với người dùng, hỗ trợ khách hàng và các bên liên quan rằng **điều gì đã xác minh, đang làm gì, khi nào sẽ cập nhật**.
- Cần kiểm soát quyết định, người thực hiện, giới hạn an toàn và sự phối hợp giữa các nhóm.

Nếu cả nhóm tập trung điều tra nguyên nhân gốc, tác động có thể tiếp tục kéo dài dù đã tồn tại cách giảm thiểu tương đối an toàn. Nếu tất cả chạy thay đổi khẩn cấp mà không có người tổng hợp chứng cứ, những thay đổi có thể xung đột và làm mất dấu nguyên nhân. Nếu truyền thông chỉ được nhớ đến khi xử lý xong, người bị ảnh hưởng thiếu thông tin để ứng phó.

### 1.1. Ba luồng cùng một mục tiêu

| Luồng | Câu hỏi chính | Đầu ra cần giao | Tránh điều gì? |
| --- | --- | --- | --- |
| **Điều tra** | Biểu hiện nào, phạm vi nào, bằng chứng nào ủng hộ hoặc bác bỏ giả thuyết? | Bản phát hiện đã kiểm chứng, mức độ tin cậy, câu hỏi còn mở, kết quả phép thử, đề xuất đáng đánh giá. | Kết luận nguyên nhân quá sớm, debug vô hạn, thử nghiệm ảnh hưởng production không được phối hợp. |
| **Giảm thiểu** | Làm sao giảm ảnh hưởng an toàn trong thời gian ngắn nhất có thể? | Phương án, rủi ro, quyết định có thẩm quyền, người thực hiện, thời điểm và kết quả đo. | Thao tác trái chiều, rollback/retry không đánh giá, đánh đồng metric cải thiện với khôi phục hoàn toàn. |
| **Truyền thông** | Ai cần biết điều gì, khi nào và qua kênh nào? | Thông điệp nhất quán về tác động, tiến triển, điều chưa rõ, mốc cập nhật và hướng dẫn được phê duyệt. | Đưa giả thuyết thành sự thật, tiết lộ dữ liệu nhạy cảm, hứa ETA thiếu căn cứ, bỏ lỡ bản cập nhật. |

Ba luồng là **phạm vi trách nhiệm**, không nhất thiết là ba phòng ban hoặc ba cuộc họp. Với sự cố nhỏ, một người có thể tạm kiêm điều tra và giảm thiểu; nhưng cần nêu người đang giữ từng trách nhiệm. Với sự cố nghiêm trọng, Incident Commander (IC) nên tách người làm kỹ thuật, người tổng hợp bằng chứng, người phụ trách thông điệp và người ghi lại timeline khi có đủ nguồn lực.

### 1.2. Chia luồng không có nghĩa tách kênh chỉ huy

Mỗi luồng có thể có thread, nhóm debug hoặc phiên làm việc chuyên biệt, nhưng các thông tin sau phải trở lại **kênh điều phối chính**:

- Phát hiện thay đổi đánh giá tác động, severity, độ tin cậy của giả thuyết hoặc mức rủi ro.
- Đề xuất hành động gây thay đổi production, đặc biệt hành động có thể làm mất dữ liệu, gây gián đoạn hoặc khó đảo ngược.
- Kết quả sau hành động: đã triển khai gì, ở đâu, lúc nào, đo được gì, tác dụng phụ ra sao.
- Điều cần Comms công bố/điều chỉnh và mốc cập nhật kế tiếp.
- Bất kỳ thay đổi nào về owner, blocker, quyền phê duyệt, phương án dự phòng hoặc điểm dừng.

Incident record/timeline là nơi lưu vết bền vững. Kênh chính là nơi điều phối thời gian thực. Không nên để một quyết định chỉ nằm trong cuộc gọi hoặc tin nhắn riêng.

## 2. Ai chịu trách nhiệm xuyên suốt?

**IC chịu trách nhiệm điều phối ưu tiên, phân công và tính nhất quán**, không có nghĩa tự mình đưa ra mọi quyết định kỹ thuật hoặc được quyền vượt quy trình phê duyệt của tổ chức.

| Vai trò | Trách nhiệm liên quan ba luồng |
| --- | --- |
| **Incident Commander (IC)** | Chốt ảnh hưởng và mục tiêu trước mắt, chọn thứ tự ưu tiên, quản lý xung đột giữa luồng, bảo đảm quyết định lớn và mốc cập nhật được ghi lại. |
| **Operations Lead (Ops)** | Điều phối thực thi giảm thiểu và xác minh khôi phục; yêu cầu điều tra cung cấp dữ kiện hoặc đánh giá rủi ro phục vụ hành động. |
| **Investigation Lead** *(nếu cần tách)* | Phân công giả thuyết/phép thử, tổng hợp bằng chứng và hạn chế điều tra trùng lặp; đưa phát hiện có ích về kênh chính. |
| **Communications Lead (Comms)** | Chuẩn bị và điều phối thông báo nội bộ/đối ngoại với IC, CS và người có quyền công bố; theo dõi mốc cập nhật. |
| **Scribe / Timeline Keeper** | Ghi sự kiện, quyết định, người thực hiện, thời điểm và liên kết bằng chứng; hỗ trợ bàn giao không mất ngữ cảnh. |
| **SME / On-call chuyên môn** | Đánh giá cấu phần thuộc phạm vi phụ trách, thực thi việc được giao, báo kết quả và rủi ro theo cam kết. |
| **Security/Privacy Lead** *(khi có liên quan)* | Điều phối nội dung bảo mật, tính toàn vẹn bằng chứng, phân quyền và quy trình thông báo đặc thù. |

Trong sự cố nhỏ, Ops có thể kiêm Investigation Lead; IC có thể tạm kiêm Comms nội bộ. Khi tải tăng, việc tách vai giúp IC không bị cuốn vào phân tích log hoặc soạn tin nhắn mà mất khả năng theo dõi toàn cảnh.

**Vai trò phải có xác nhận nhận nhiệm vụ (ACK).** “Đã tag”, “đã page” hoặc “đã tham gia call” chưa đủ để coi một luồng đã có owner. Ghi rõ ai đang kiêm tạm trong lúc chờ người phù hợp và kích hoạt người dự phòng theo runbook.

### 2.1. Ma trận quyền quyết định tham khảo

| Quyết định / hành động | Người dẫn dắt | Cần thống nhất, phê duyệt hoặc nhận thông tin |
| --- | --- | --- |
| Chốt mục tiêu ưu tiên của incident | IC | Ops, Investigation, Comms |
| Lựa chọn giả thuyết và phép kiểm tra ít rủi ro | Investigation Lead / SME | Ops nếu dùng nguồn lực hoặc tác động production |
| Đề xuất rollback, failover, vô hiệu tính năng | Ops | IC và người có thẩm quyền kỹ thuật/chính sách |
| Thực hiện hành động rủi ro cao, sửa dữ liệu, replay giao dịch | Người được ủy quyền theo runbook | IC, Ops, Security/DB tùy rủi ro; tuân thủ phê duyệt bắt buộc |
| Thay đổi severity và trạng thái điều phối | IC hoặc vai trò được quy định | Ops cung cấp bằng chứng, Comms nhận cập nhật |
| Công bố cho khách hàng/đối tác | Người có quyền theo quy trình truyền thông, phối hợp Comms | IC xác nhận tình hình; chuyên gia nghiệp vụ/pháp lý khi cần |
| Xác minh và tuyên bố khôi phục | Vai trò được chính sách giao quyền, dựa trên bằng chứng của Ops | IC, Comms và chủ dịch vụ liên quan |

Đây là ma trận minh họa. **Không mặc định IC được bỏ qua giới hạn bảo mật, change management, quyền truy cập dữ liệu hoặc phê duyệt triển khai**. Nếu quyền quyết định chưa rõ, ghi blocker và gọi người có thẩm quyền; song song chuẩn bị các hành động an toàn được phép.

## 3. Khởi động ba luồng trong những phút đầu

Ngay khi incident đã được tuyên bố (hoặc kích hoạt điều phối khẩn theo chính sách), IC thực hiện một vòng **triage ngắn** dựa trên tác động, rủi ro và nguồn lực hiện có. Không cần chờ “đủ người” mới nêu các luồng, nhưng phải công bố chủ sở hữu tạm và nhu cầu huy động.

Quy trình gợi ý:

1. **Chốt ngữ cảnh chung:** incident ID, severity hiện tại, dịch vụ/luồng người dùng bị ảnh hưởng, kênh chính, thời điểm đo gần nhất, IC đang nhận vai và các rủi ro chưa rõ.
2. **Đặt mục tiêu trước mắt:** ví dụ “ngăn tăng lỗi thanh toán và không tạo giao dịch ghi trùng”; nêu kết quả cần đạt, không khóa vào một thao tác cụ thể.
3. **Chia công việc có hợp đồng đầu ra:** giao Investigation tìm bằng chứng phân biệt giả thuyết, Ops đánh giá biện pháp giảm thiểu an toàn, Comms xây dựng bản tin dựa trên tác động đã xác nhận.
4. **Ghi mốc báo lại:** mỗi owner phản hồi ACK, thời điểm báo cáo và điều kiện báo ngay (ảnh hưởng mở rộng, dữ liệu có nguy cơ sai, thao tác thất bại).
5. **Thiết lập cách ra quyết định chung:** phương án cần chốt bởi ai, thay đổi production có cần khóa/điểm kiểm soát nào, nơi lưu timeline và bản hiện trạng.
6. **Bắt đầu làm song song:** không buộc luồng giảm thiểu chờ kết luận root cause nếu đã có hành động an toàn và được phép; không để Comms chờ đến khi biết toàn bộ nguyên nhân.

Một tin nhắn kích hoạt:

```text
[WORKSTREAM KICKOFF] INC-20260416-0042 | 09:16 ICT
Mục tiêu chung: Giảm checkout thất bại tại APAC, bảo vệ tính toàn vẹn giao dịch.
IC: @ic-oncall (đã ACK) | Severity: SEV-2 (tạm)

INVESTIGATION — Owner đề nghị: @sre-investigation
Đầu ra: phân biệt lỗi Gateway/Payments/DB, vùng ảnh hưởng và bằng chứng.
Phản hồi: [ACK INVESTIGATION], cập nhật trước 09:23.

MITIGATION — Owner đề nghị: @ops-lead
Đầu ra: phương án giảm lỗi an toàn, điều kiện đảo ngược và phép đo sau thay đổi.
Phản hồi: [ACK MITIGATION], cập nhật trước 09:22.
Giới hạn: không replay giao dịch khi chưa kiểm tra idempotency.

COMMUNICATIONS — Owner đề nghị: @comms-oncall
Đầu ra: bản cập nhật nội bộ dựa trên tác động đã biết; dự thảo đối ngoại
theo quy trình phê duyệt; cập nhật tiếp trước 09:27.
Phản hồi: [ACK COMMS].

Incident record / timeline: <link>
Mọi thay đổi ảnh hưởng lớn, quyết định production và blocker báo ở kênh chính.
```

Nếu một owner chưa ACK, công khai “chờ ACK, người xử lý tạm: …” và áp dụng escalation theo quy tắc trực. Không gắn tên một người vào bảng trách nhiệm như thể họ đã chấp nhận khi chưa có xác nhận.

## 4. Luồng điều tra: biến tín hiệu thành bằng chứng phục vụ quyết định

Mục đích của điều tra trong ứng phó là **rút ngắn bất định có liên quan đến bảo vệ người dùng và chọn phương án giảm thiểu**. Điều tra nguyên nhân gốc ở độ sâu đầy đủ có thể tiếp tục sau phục hồi, trong postmortem không đổ lỗi.

### 4.1. Đầu vào, cách làm và đầu ra

**Đầu vào** thường bao gồm: SLO/SLI, error rate, độ trễ, độ bão hòa tài nguyên, backlog, synthetic tests, log/trace có kiểm soát, thay đổi gần đây, báo cáo CS và quan sát của Ops.

Một chu trình điều tra ngắn:

1. **Nêu triệu chứng đã xác minh:** ví dụ “tỷ lệ timeout checkout ở APAC tăng trong 09:09–09:16 ICT”, có nguồn dữ liệu, mẫu số và baseline.
2. **Khoanh phạm vi ảnh hưởng:** theo service, vùng, phiên bản, loại request hoặc nhóm người dùng. Xác định phần vẫn hoạt động bình thường để giới hạn giả thuyết.
3. **Đề xuất ít giả thuyết có thể kiểm tra:** mỗi giả thuyết có dự đoán quan sát được và phép thử để ủng hộ/bác bỏ.
4. **Chọn phép thử ít ảnh hưởng:** ưu tiên quan sát, truy vấn an toàn, so sánh dashboard và kiểm thử giới hạn được phép; phối hợp Ops trước khi thử trên production.
5. **Báo phát hiện ngắn gọn:** nêu điều đã biết, điều chưa rõ, mức độ tin cậy, hậu quả đối với lựa chọn giảm thiểu và yêu cầu quyết định nếu có.
6. **Cập nhật giả thuyết:** khi có kết quả từ thao tác giảm thiểu, đánh giá lại. Không “bám” nguyên nhân từng được đoán ban đầu.

| Câu hỏi điều tra | Dữ liệu/kiểm tra có thể dùng | Kết quả đủ hữu ích để gửi IC |
| --- | --- | --- |
| Lỗi nằm ở một vùng hay toàn hệ thống? | Tỷ lệ lỗi theo region và synthetic theo địa điểm | “Chỉ region A thấy lỗi cao trong 10 phút quan sát; region B bình thường.” |
| Tác động có liên quan bản triển khai mới? | So sánh theo version, cửa sổ rollout và request path | “Version v2 có timeout cao hơn v1; chưa khẳng định quan hệ nhân quả.” |
| Có rủi ro dữ liệu không? | Đối soát trạng thái giao dịch, kiểm tra idempotency và retry | “Một số request timeout đã ghi thành công; replay đại trà không an toàn.” |
| Thành phần phụ thuộc nào suy giảm? | Trace, latency p95/p99, pool usage, queue lag | “Timeout tăng ở DB pool của nhóm request checkout, cần Ops xem giới hạn an toàn.” |
| Thay đổi giảm thiểu có hiệu quả? | So sánh trước/sau theo cùng chỉ số, cùng phạm vi và cửa sổ phù hợp | “Error rate giảm sau giảm traffic; chưa có đủ bằng chứng chứng minh nguồn gốc.” |

**Không suy ra nhân quả chỉ từ tương quan thời gian.** “Lỗi tăng sau deploy” là một hướng điều tra, chưa đủ làm kết luận. Cũng không diễn giải vắng dữ liệu monitoring thành dịch vụ bình thường nếu pipeline đo lường gặp lỗi.

### 4.2. Mẫu báo phát hiện cho luồng điều tra

```text
[FINDING] INC-20260416-0042 | 09:20 ICT
Owner: @sre-investigation
Quan sát đã xác minh: Payments timeout tăng chủ yếu tại APAC;
                    Gateway 5xx ~16% request (09:15–09:19, dashboard <link>).
So sánh: Vùng EU chưa thấy cùng mức tăng trong cửa sổ đo.
Giả thuyết H1: Routing mới khiến request đến cụm DB quá tải.
Bằng chứng ủng hộ: pool saturation tăng trên cụm A.
Bằng chứng chưa có: chưa đối chiếu đủ theo version/route.
Giả thuyết thay thế H2: phụ thuộc DB độc lập với thay đổi routing.
Phép thử tiếp: đối chiếu trace theo route, không can thiệp production.
Hàm ý cho Ops: cân nhắc cô lập route A; cần đánh giá khả năng ghi trùng.
Cập nhật tiếp: 09:25 ICT hoặc ngay nếu thấy dấu hiệu rủi ro dữ liệu.
```

Thông điệp cần phản ánh **giới hạn phạm vi bằng chứng** và “điều gì thay đổi quyết định tiếp theo”. Một log dài không có diễn giải hoặc một tuyên bố “đã tìm thấy thủ phạm” khi chưa kiểm chứng sẽ làm IC khó điều phối.

### 4.3. Điều tra tránh phá bằng chứng hoặc làm nặng sự cố

- Đọc log, dashboard, trace qua công cụ được cấp quyền; tránh sao chép token hoặc dữ liệu khách hàng vào kênh rộng.
- Không tự chạy load test, restart, thay đổi cấu hình, xóa hàng đợi hoặc thao tác dữ liệu production với danh nghĩa “thử giả thuyết” nếu chưa thống nhất quyền và rủi ro.
- Phân biệt **thời điểm quan sát**, **thời điểm sự kiện xảy ra** và **thời điểm ghi vào timeline**.
- Nếu vấn đề liên quan an ninh/riêng tư, dùng quy trình chuyên biệt, giữ bằng chứng đúng yêu cầu và hạn chế quyền truy cập.
- Tránh phân công nhiều chuyên gia cùng kiểm tra một giả thuyết trên cùng thành phần nếu không làm tăng giá trị thông tin; Investigation Lead điều phối phép thử.

## 5. Luồng giảm thiểu: giảm ảnh hưởng nhanh nhưng có kiểm soát

**Giảm thiểu (mitigation)** là hành động làm giảm tác động của sự cố, ngay cả khi hệ thống chưa trở lại trạng thái bình thường hoặc chưa xác định root cause. Ví dụ: dừng rollout, chuyển traffic, giảm tải, bật circuit breaker, cô lập thành phần, mở rộng capacity an toàn hoặc rollback.

**Khôi phục (recovery)** là quá trình đưa chức năng và dữ liệu về điều kiện vận hành được chấp nhận, với bằng chứng xác nhận. Một bước giảm 5xx có thể chỉ là thành công một phần nếu còn giao dịch thất bại, backlog chưa xử lý hoặc dữ liệu có nguy cơ không nhất quán.

### 5.1. Hợp đồng đầu ra của Ops

Một đề xuất giảm thiểu cần:

- **Tác động mục tiêu:** nhóm người dùng và chỉ số nào dự kiến cải thiện.
- **Phương án:** thao tác rõ, phạm vi triển khai, người thực hiện.
- **Giả định:** kết quả điều tra nào đang dựa vào; điều gì chưa xác minh.
- **Rủi ro và giới hạn:** dữ liệu, tính khả dụng, blast radius, quyền và phê duyệt bắt buộc.
- **Khả năng đảo ngược:** cách dừng hoặc rollback phương án, điều kiện kích hoạt.
- **Phép đo trước/sau:** dashboard, synthetic, đối soát dữ liệu và cửa sổ quan sát.
- **Điểm quyết định:** ai có thẩm quyền chấp thuận, lúc nào sẽ xem kết quả và khi nào cần nâng cấp.

| Phương án | Tác dụng mong muốn | Rủi ro cần đánh giá | Ví dụ tiêu chí kiểm chứng |
| --- | --- | --- | --- |
| Tạm dừng rollout | Ngăn thay đổi lan sang thêm instance/vùng | Trạng thái triển khai dở dang, mất cân bằng phiên bản | Không có instance mới nhận version nghi vấn; lỗi không lan rộng. |
| Rollback có kiểm soát | Quay lại hành vi trước thay đổi | Schema/data compatibility, trạng thái không tương thích, rollback gây tải | Lỗi giảm ở các vùng được rollback; giao dịch vẫn nhất quán. |
| Chuyển traffic / failover | Né thành phần suy giảm | Capacity đích, session/data replication, độ trễ và ràng buộc vùng | Luồng người dùng thành công ở đích, không tăng lỗi nơi nhận traffic. |
| Circuit breaker / giảm tải | Ngăn cascade và bảo vệ phụ thuộc | Phải trả lỗi có kiểm soát cho một số request; rủi ro hàng đợi | Phụ thuộc ổn định, lỗi giảm theo chiến lược và không phát sinh tác dụng phụ dữ liệu. |
| Tạm ngừng một tính năng | Bảo vệ luồng cốt lõi | Ảnh hưởng nghiệp vụ đến nhóm người dùng cụ thể | Tính năng bị ngừng được thông báo; chức năng quan trọng ổn định. |
| Thử lại/replay giao dịch | Xử lý công việc tồn đọng | Ghi trùng, mất thứ tự, tác dụng phụ và tính idempotent chưa rõ | Chỉ chạy sau kiểm tra/phê duyệt; đối soát trước/sau không phát hiện trùng. |

Không có một phương án mặc định đúng cho mọi hệ thống. **Ưu tiên những hành động được runbook cho phép, có thể kiểm soát phạm vi và có tiêu chí dừng**. Hành động khó đảo ngược cần cân nhắc kỹ và tuân thủ quyền phê duyệt phù hợp.

### 5.2. Mẫu đề xuất và quyết định

```text
[MITIGATION PROPOSAL] INC-20260416-0042 | 09:21 ICT
Owner: @ops-lead
Mục tiêu: Giảm checkout 5xx tại APAC, không làm mất/ghi trùng giao dịch.
Phương án: Dừng rollout; chuyển một phần traffic sang pool ổn định.
Căn cứ: Pool A saturation cao; synthetic thất bại tại route A.
Giới hạn: Chỉ chuyển trong phạm vi capacity đã được xác minh; không replay.
Rủi ro: Pool đích có thể quá tải; cần theo dõi latency và DB connections.
Đường lui: Dừng chuyển traffic, đưa route về cấu hình an toàn đã kiểm tra.
Approval cần: <vai trò có quyền theo runbook>.
Phép đo: 5xx theo route, synthetic checkout, DB pool, trạng thái giao dịch.
Điểm đánh giá: 09:27 ICT; báo ngay nếu lỗi lan rộng hoặc xuất hiện ghi trùng.

[DECISION] INC-20260416-0042 | 09:22 ICT
Người phê duyệt theo runbook: @authorized-operator
IC xác nhận ưu tiên giảm ảnh hưởng; Ops được triển khai theo phạm vi đã duyệt.
Owner thao tác: @ops-lead | Scribe ghi thời điểm và kết quả vào timeline.
```

Khi hạ tầng hỗ trợ change lock hoặc cơ chế kiểm soát can thiệp, Ops phải dùng đúng cơ chế đó để không có hai thay đổi xung đột diễn ra đồng thời. Nếu sự cố khẩn có quy trình emergency change riêng, thực hiện theo chính sách và lưu lại dấu vết, không suy ra mọi thay đổi đều có thể bỏ qua bước phê duyệt.

### 5.3. Đo kết quả thực sự của hành động

Scribe/Ops ghi **before → action → after**:

1. **Trước:** mức ảnh hưởng, cửa sổ dữ liệu và trạng thái hệ thống.
2. **Hành động:** ai làm, lúc nào, phạm vi/version/flag/route nào.
3. **Sau:** chỉ số trong cùng phạm vi, khoảng quan sát phù hợp, kiểm tra chức năng người dùng và rủi ro phụ.
4. **Kết luận tạm:** cải thiện, không thay đổi, xấu hơn hoặc chưa đủ dữ liệu.
5. **Bước tiếp:** tiếp tục quan sát, mở rộng từng phần, rollback hành động hoặc đổi phương án.

Nếu metric vừa giảm nhưng synthetic hoặc báo cáo người dùng vẫn thất bại, **không công bố “đã phục hồi”**. Tránh đo tác động của một bước bằng hai cửa sổ không tương đương hoặc khi traffic volume thay đổi lớn mà không ghi rõ.

## 6. Luồng truyền thông: thông tin đúng người, đúng mức chắc chắn, đúng nhịp

Truyền thông khẩn cấp không phải “báo cáo để đủ thủ tục”. Nó giúp các nhóm và người dùng đưa ra quyết định an toàn: có nên tạm dừng thao tác, cần hướng dẫn nào, ai hỗ trợ, và khi nào nhận tin mới.

### 6.1. Ai cần nhận thông tin?

| Đối tượng | Điều họ thường cần | Kênh và người điều phối |
| --- | --- | --- |
| **Đội ứng phó** | Dữ kiện kỹ thuật có thể hành động, mục tiêu, owner, rủi ro, quyết định | Kênh Incident Command; IC/Scribe/Ops. |
| **Hỗ trợ khách hàng (CS)** | Triệu chứng, nhóm người dùng ảnh hưởng, cách tiếp nhận báo cáo, hướng dẫn đã duyệt và mốc cập nhật | Kênh cập nhật nội bộ; Comms phối hợp CS. |
| **Đội nghiệp vụ / vận hành liên quan** | Ảnh hưởng lên giao dịch, quy trình đối soát hoặc phương án kinh doanh tạm | Comms cùng chủ nghiệp vụ và IC. |
| **Quản lý/điều hành trực** | Mức ảnh hưởng, rủi ro, quyết định cần hỗ trợ, phụ thuộc và mốc báo cáo | Bản tóm tắt ngắn, theo chính sách escalation. |
| **Khách hàng/đối tác** | Chức năng ảnh hưởng, hành động đang thực hiện, hướng dẫn an toàn phù hợp, lần cập nhật tiếp | Status page, thông báo được phê duyệt; Comms/đầu mối có quyền công bố. |
| **Security/Privacy/Legal** *(khi áp dụng)* | Bằng chứng, phạm vi nhạy cảm, nghĩa vụ và quyết định theo playbook riêng | Kênh hạn chế quyền, phê duyệt theo quy định. |

**Không phát cùng một lượng chi tiết cho mọi đối tượng.** Một dashboard nội bộ có thể chứa tên hệ thống, cấu hình, log và thông tin nhạy cảm; thông báo bên ngoài chỉ cần dữ kiện ảnh hưởng được xác minh và nội dung đã duyệt. Khi chưa có ETA tin cậy, hẹn **thời điểm cập nhật tiếp** thay cho lời hứa khôi phục.

### 6.2. Truyền thông lấy gì từ hai luồng còn lại?

Từ **Investigation**:

- Phạm vi và biểu hiện đã kiểm chứng, độ tin cậy của con số.
- Điều chưa rõ quan trọng, rủi ro mới xuất hiện.
- Giả thuyết chỉ dùng làm đầu vào nội bộ, chưa tự động đưa ra bên ngoài.

Từ **Mitigation**:

- Hành động đã bắt đầu/hoàn tất, hệ thống hoặc người dùng chịu ảnh hưởng.
- Kết quả đo được, liệu chỉ đang cải thiện hay đã đạt điều kiện khôi phục.
- Hướng dẫn người dùng chỉ khi đã được chuyên gia nghiệp vụ, bảo mật hoặc người có quyền chấp thuận.

Từ **IC**:

- Severity, state chính thức, mốc cập nhật, mục tiêu hiện tại.
- Những quyết định phải thông báo và nhu cầu hỗ trợ/escalation.
- Người có quyền phê duyệt bản tin theo chính sách.

### 6.3. Mẫu cập nhật theo mức độ chắc chắn

**Khi đang điều tra:**

```text
[INTERNAL UPDATE] INC-20260416-0042 | 09:17 ICT
Một phần yêu cầu checkout tại APAC đang thất bại.
Đã xác minh lỗi tăng trên Gateway và synthetic checkout; phạm vi
khách hàng chính xác và nguyên nhân vẫn đang được điều tra.
Đội ứng phó đang đánh giá phương án giảm ảnh hưởng và rủi ro giao dịch.
Đầu mối: <kênh incident> | Cập nhật tiếp: trước 09:27 ICT.
```

**Khi biện pháp có dấu hiệu hiệu quả:**

```text
[INTERNAL UPDATE] INC-20260416-0042 | 09:28 ICT
Tỷ lệ lỗi checkout tại APAC đã giảm sau thay đổi giảm thiểu.
Đội ngũ đang xác minh luồng thanh toán end-to-end và trạng thái
giao dịch còn tồn đọng. Chưa xác nhận khôi phục hoàn toàn.
Cập nhật tiếp: trước 09:38 ICT.
```

**Mẫu thông báo khách hàng** *(chỉ phát hành khi đã duyệt)*:

```text
Chúng tôi đang xử lý tình trạng một số giao dịch thanh toán không hoàn tất.
Dịch vụ đã có dấu hiệu cải thiện và chúng tôi tiếp tục kiểm tra.
Thông tin mới sẽ được cập nhật trong bản thông báo tiếp theo.
```

Không cần tiết lộ bản nghi vấn deploy, URL kênh nội bộ, tên người trực, token, nội dung giao dịch hoặc con số chưa xác minh. Nếu phát hiện tác động rộng hơn, Comms cập nhật ngay theo chính sách, không chờ đủ nhịp định kỳ.

### 6.4. Bảo vệ nhịp cập nhật khi chưa có phát hiện mới

Khi đến mốc cập nhật mà dữ liệu chưa đổi, Comms vẫn có thể phát: “Chưa có thay đổi mới đã xác minh; Investigation đang kiểm tra A, Ops đang đánh giá B; lần cập nhật tiếp lúc …”. Việc giữ nhịp giúp phân biệt **đang điều phối** với **mất liên lạc**.

Comms nên theo dõi một bảng đơn giản: đối tượng, phiên bản thông báo, thời điểm gửi, người phê duyệt, kênh, lần cập nhật kế tiếp. Thông tin cho các nhóm có thể khác mức chi tiết nhưng không được mâu thuẫn về tác động và trạng thái chính thức.

## 7. Cơ chế đồng bộ ba luồng dưới Incident Command

Điều phối hiệu quả không cần một cuộc họp liên tục của toàn bộ chuyên gia. Nó cần các **điểm giao tiếp có chủ đích** khi xuất hiện thông tin đủ để đổi quyết định.

```mermaid
flowchart TD
    A["Incident được tuyên bố, có mã và IC"] --> B["IC chốt tác động, mục tiêu và owner ba luồng"]
    B --> I["Điều tra: quan sát, kiểm chứng giả thuyết"]
    B --> M["Giảm thiểu: đề xuất, đánh giá rủi ro, thực thi có quyền"]
    B --> C["Truyền thông: soạn, phê duyệt, gửi cập nhật"]
    I --> D["Điểm đồng bộ: evidence, risk, actions, status"]
    M --> D
    C --> D
    D --> E{"Có thay đổi ảnh hưởng, quyết định hoặc rủi ro?"}
    E -- "Có" --> F["IC chốt mục tiêu/phương án và cập nhật SITREP"]
    E -- "Chưa" --> G["Tiếp tục công việc, theo mốc cập nhật"]
    F --> I
    F --> M
    F --> C
    G --> D
```

### 7.1. “Hợp đồng giao tiếp” giữa các luồng

| Cạnh giao tiếp | Thông tin cần chuyển | Vì sao quan trọng |
| --- | --- | --- |
| Investigation → Mitigation | Giả thuyết có chứng cứ, vùng ảnh hưởng, rủi ro và cách đo hiệu quả | Chọn phương án ít rủi ro, đúng phạm vi. |
| Mitigation → Investigation | Thao tác đã làm, thời điểm, phạm vi, kết quả đo và tác dụng phụ | Dùng thay đổi như dữ kiện mới để cập nhật giả thuyết; tránh kết luận nhân quả vội. |
| Investigation → Comms | Phạm vi/ảnh hưởng đã xác nhận, điều chưa rõ, dữ kiện mới tác động đến thông điệp | Không phát tán suy đoán hoặc số liệu sai mẫu số. |
| Mitigation → Comms | Hành động đã hoàn tất, mức cải thiện có chứng cứ và điều kiện còn phải xác nhận | Truyền thông “đang cải thiện” đúng lúc, không gọi là phục hồi quá sớm. |
| Comms → IC/Ops/Investigation | Báo cáo khách hàng, câu hỏi lặp lại, thay đổi kỳ vọng và phản ánh ảnh hưởng | Bổ sung tín hiệu điều tra, điều chỉnh phạm vi ưu tiên. |
| IC → cả ba | Mục tiêu, severity/state, quyết định, owner, rủi ro và mốc kế tiếp | Ngăn tối ưu riêng từng luồng mà bỏ mục tiêu chung. |

Luồng truyền thông cũng là **nguồn tín hiệu hai chiều**: số cuộc gọi hỗ trợ, lỗi theo hành trình khách hàng hoặc phản hồi đối tác có thể cung cấp bằng chứng tác động chưa xuất hiện trên APM. Tuy nhiên phải phân biệt số ticket với số người dùng bị ảnh hưởng.

### 7.2. Họp đồng bộ ngắn theo nhu cầu

Một mẫu “command sync” có thể gồm các câu hỏi sau, theo nhịp tùy severity/runbook:

1. **IC:** Hiện ảnh hưởng đến ai? Có nguy cơ an toàn/dữ liệu mới không? Mục tiêu nào là ưu tiên?
2. **Investigation:** Một dữ kiện mới quan trọng nhất là gì? Giả thuyết nào đã bị bác bỏ? Ops cần biết gì?
3. **Mitigation:** Biện pháp nào đang chạy, ai chịu trách nhiệm, hiệu quả và rủi ro ra sao? Có cần phê duyệt?
4. **Comms:** Thông tin nào đã được công bố? Bản mới cần gì, ở mốc nào? CS/khách hàng phản ánh gì?
5. **Scribe:** Quyết định, owner, điều kiện dừng và mốc báo lại đã có trong timeline chưa?

Kết thúc đồng bộ, người tham gia biết **việc cần làm tiếp và điều kiện phải báo ngay**. Không chờ đến phiên sync nếu đã thấy mất dữ liệu, lỗi lan rộng, phương án trở nên nguy hiểm hoặc khách hàng cần chỉ dẫn khẩn.

### 7.3. Nhịp cập nhật không phải đồng hồ cố định cho mọi sự cố

Nhịp có thể ngắn ở mức nghiêm trọng, dài hơn khi rủi ro đã được kiểm soát. Thời hạn phản hồi/on-call và cadence nên lấy từ chính sách nội bộ. Tách ba loại thời gian:

- **Mốc báo của từng task**: chủ việc cung cấp kết quả.
- **Mốc SITREP của IC**: công bố hiện trạng và mục tiêu mới.
- **Mốc Comms**: phát cập nhật cho đối tượng liên quan theo cam kết.

Ba mốc có thể khác nhau nhưng phải phối hợp. Ví dụ Comms cần số liệu xác minh trước 09:27, nên Investigation/Ops cần báo phần liên quan sớm hơn một chút theo thỏa thuận thực tế. Không tạo lời hứa khôi phục từ một hạn báo cáo.

## 8. Bảng hành động, quyết định và phụ thuộc

Khi công việc chạy đồng thời, điều quan trọng là **mỗi việc có owner, kết quả mong đợi và điểm hoàn tất rõ ràng**, đồng thời mọi quyết định làm thay đổi production có bằng chứng và quyền phê duyệt tương ứng.

### 8.1. Action board

| ID việc | Luồng | Nội dung | Owner | Phụ thuộc/giới hạn | Mốc báo | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| INV-01 | Investigation | So sánh timeout theo route/version, ghi bằng chứng | @investigation | Chỉ quan sát, không đổi production | 09:23 | Đang làm |
| INV-02 | Investigation | Kiểm tra giao dịch timeout đã commit hay chưa | @db-oncall | Truy cập dữ liệu có quyền, giới hạn PII | 09:25 | Đang làm |
| MIT-01 | Mitigation | Đánh giá dừng rollout và chuyển traffic | @ops-lead | Cần kiểm tra capacity và phê duyệt nếu có | 09:22 | Chờ quyết định |
| MIT-02 | Mitigation | Đo lại synthetic và error rate sau biện pháp | @ops-secondary | Bắt đầu sau MIT-01 | 09:30 | Chưa bắt đầu |
| COM-01 | Communications | Soạn bản tin ảnh hưởng đã xác nhận | @comms-oncall | IC xác nhận hiện trạng, quy trình duyệt | 09:27 | Đang làm |

Đây là bảng minh họa; hệ thống thật có thể dùng ticket, incident board hoặc bot. Nên có **một người chịu trách nhiệm chính cho mỗi việc**; nhiều người cùng hỗ trợ nhưng không để “cả nhóm” là owner duy nhất. Nếu deadline không đạt, chủ việc cần báo blocker và thời điểm đánh giá mới.

### 8.2. Decision log

```text
[DECISION] INC-20260416-0042 | D-03
Thời điểm: 09:22 ICT
Vấn đề: Có chuyển traffic tránh pool A hay không?
Bằng chứng: Pool A saturation cao, route A 5xx tăng; pool B còn capacity.
Các lựa chọn: (1) giữ nguyên; (2) chuyển từng phần; (3) rollback toàn bộ.
Quyết định: Chuyển từng phần trong phạm vi runbook cho phép.
Người chốt/approval: <đầu mối có thẩm quyền> | IC: @ic-oncall
Owner thực thi: @ops-lead
Điều kiện dừng: pool B quá tải, latency tăng vượt ngưỡng vận hành,
                hoặc phát sinh dấu hiệu bất nhất giao dịch.
Đo lại: Gateway 5xx theo route, synthetic, DB pool, transaction integrity.
Review: 09:27 ICT | Kết quả: chờ cập nhật
```

Một bản ghi quyết định tốt tách **người đề xuất**, **người có quyền phê duyệt**, **người thực thi** và **IC điều phối** khi những vai trò này khác nhau. Không đánh dấu việc “hoàn tất” chỉ vì lệnh đã chạy; cần ghi kết quả và tác động thực sự.

### 8.3. Quản lý phụ thuộc và xung đột

Các dạng xung đột thường gặp:

- Investigation chuẩn bị thử route A trong lúc Ops đang chuyển traffic khỏi A, làm kết quả thử không còn đại diện.
- Ops muốn restart database trong lúc DB team đang lấy bằng chứng phục vụ điều tra sự cố dữ liệu hoặc an ninh.
- Hai nhóm muốn rollback và hotfix cùng một service, khiến khó phân biệt tác dụng.
- Comms định thông báo “đã phục hồi” khi Ops vẫn đang kiểm tra backlog.

Cách xử lý là **công bố phụ thuộc, người chốt và điểm thời gian**. Ops có thể “khóa” thay đổi production trong giai đoạn thực hiện theo cơ chế phù hợp; Investigation tiếp tục những phép đo không can thiệp; IC chốt ưu tiên nếu tranh chấp nguồn lực. Comms dựa vào kết luận đã được thống nhất cho từng mốc, không suy diễn từ một đồ thị đơn lẻ.

## 9. Tình huống thực hành xuyên suốt: checkout lỗi, có nguy cơ ghi giao dịch hai lần

Giả sử một nền tảng thương mại điện tử có Checkout API, Payments Service và hàng đợi callback. Cảnh báo 5xx tăng ở khu vực APAC, synthetic checkout thất bại và CS báo người dùng nhận lỗi giao diện dù có trường hợp thanh toán đã được ghi nhận. Các con số và thời gian chỉ là **dữ liệu mô phỏng cho học tập**, không phải ngưỡng chung.

### 9.1. Phân tách mục tiêu

**Mục tiêu IC:** Giảm thất bại checkout tại APAC mà không gây ghi trùng hoặc mất giao dịch; duy trì thông tin nhất quán cho CS và khách hàng.

| Luồng | Nhiệm vụ đầu tiên | Tránh |
| --- | --- | --- |
| Investigation | Đối chiếu Gateway 5xx theo route, thay đổi gần đây, transaction state và idempotency. | Kết luận “deploy gây lỗi” chỉ vì gần thời điểm. |
| Mitigation | Dừng rollout có kiểm soát, đánh giá cô lập route lỗi/chuyển traffic, kiểm tra capacity và điểm dừng. | Replay toàn bộ giao dịch hoặc rollback schema mà chưa đánh giá rủi ro. |
| Communications | Thông báo phạm vi checkout bị ảnh hưởng, mức độ chưa rõ, hướng dẫn phù hợp và mốc cập nhật. | Khẳng định giao dịch “không bị ghi trùng” trước khi DB xác minh. |

### 9.2. Timeline thể hiện vòng phản hồi

| Giờ ICT | Diễn biến | Luồng và quyết định phối hợp |
| --- | --- | --- |
| **09:09** | Gateway 5xx tăng từ baseline khoảng 0,4% lên 16% trong một vùng; synthetic checkout lỗi. | Investigation xác minh tín hiệu, Ops bắt đầu đánh giá tác động. |
| **09:12** | On-call tuyên bố `INC-20260416-0042`, severity tạm `SEV-2`, mở kênh điều phối. | IC chốt mục tiêu chung, ghi timeline và gọi owner ba luồng. |
| **09:16** | Investigation tìm thấy lỗi tập trung ở route A; chưa rõ dữ liệu giao dịch. | Ops đánh giá phương án cô lập route A. Comms công bố checkout có ảnh hưởng, chưa rõ nguyên nhân. |
| **09:19** | DB xác nhận có request timeout nhưng backend đã commit thành công ở một số mẫu. | Investigation báo phát hiện rủi ro ngay; IC/Ops chặn ý tưởng replay đại trà, bổ sung guardrail dữ liệu. |
| **09:22** | Ops đề xuất chuyển traffic từng phần tránh pool A, có kiểm tra capacity và đường lui. | Người có thẩm quyền duyệt theo runbook; IC ghi quyết định và owner thực hiện. |
| **09:27** | 5xx giảm còn khoảng 5%; synthetic bắt đầu cải thiện nhưng còn callback backlog. | Mitigation báo kết quả; Investigation tiếp tục kiểm tra backlog; Comms cập nhật “đang cải thiện”, chưa báo khôi phục. |
| **09:34** | Đối soát giao dịch chưa xong; một vùng có latency cao bất thường. | IC giữ mục tiêu kiểm tra an toàn và thu hẹp phạm vi xác minh, không mở rộng traffic vội. |
| **09:42** | Synthetic, tỷ lệ lỗi theo vùng và đối soát theo tiêu chí runbook đạt yêu cầu. | Ops tổng hợp bằng chứng khôi phục; IC/đầu mối có thẩm quyền xác nhận trạng thái, Comms cập nhật. |
| **Sau ứng phó** | Timeline lưu quyết định và giả thuyết đã kiểm tra. | Chuẩn bị postmortem không đổ lỗi, action items cho runbook, quan sát và diễn tập. |

Tại 09:19, **luồng điều tra tạo ra giới hạn an toàn mới cho luồng giảm thiểu**. Tại 09:27, **luồng giảm thiểu tạo ra kết quả để điều tra đánh giá lại**, còn **luồng truyền thông** phản ánh mức cải thiện nhưng chưa chốt khôi phục. Đây chính là giá trị của điều phối ba luồng, thay vì xử lý nối đuôi hoặc cô lập từng nhóm.

### 9.3. Trích đoạn đối thoại phối hợp

```text
09:16 [IC] INC-20260416-0042 | Mục tiêu: giảm lỗi, bảo vệ dữ liệu.
      Investigation kiểm tra phạm vi/commit; Ops đề xuất phương án có đường lui;
      Comms phát nội bộ theo tình hình đã xác nhận.

09:19 [FINDING] @db-oncall: Một số timeout đã commit ở backend.
      Chưa rõ ảnh hưởng của retry; đề nghị KHÔNG replay cho đến khi đối soát.

09:20 [IC DECISION] Chặn replay tự phát. Ops kiểm tra phương án chuyển route;
      Investigation xác minh điều kiện idempotency. Scribe ghi thay đổi rủi ro.

09:22 [MITIGATION PROPOSAL] @ops-lead: Chuyển traffic từng phần tránh pool A;
      capacity đích đã kiểm tra, có điều kiện dừng và đánh giá lúc 09:27.
      Cần approval theo runbook.

09:27 [MITIGATION RESULT] 5xx giảm từ ~16% xuống ~5% trong cửa sổ đo;
      synthetic cải thiện; backlog chưa xác minh.

09:28 [COMMS UPDATE] Đã có dấu hiệu cải thiện, tiếp tục kiểm tra giao dịch
      tồn đọng và tính ổn định. Chưa thông báo khôi phục hoàn toàn.
```

Trích đoạn là mô phỏng. Trong vận hành thật, dùng thời điểm từ hệ thống, link dashboard/timeline và danh tính người có quyền phê duyệt được ghi trong công cụ quản lý. Không lấy các giá trị minh họa làm cam kết SLA hoặc điều kiện khôi phục mặc định.

## 10. Khi cần đổi cách chia luồng

### 10.1. Một người đang kiêm quá nhiều vai trò

Một kỹ sư vừa điều tra, vừa triển khai thay đổi, vừa trả lời khách hàng có thể bỏ lỡ quyết định và rủi ro. IC cần công khai tình trạng kiêm nhiệm, ưu tiên **bảo vệ người dùng và đầu mối điều phối**, gọi backup hoặc chuyển bớt trách nhiệm theo runbook. Trong lúc chưa có người, giảm số công việc song song thay vì giả định một người có năng lực vô hạn.

### 10.2. Tìm được giả thuyết mạnh, mọi người chuyển hết sang điều tra

Giả thuyết tốt vẫn cần kiểm chứng, nhưng không được ngừng đánh giá biện pháp giảm ảnh hưởng đã biết là an toàn và có quyền thực hiện. IC giữ một owner cho mitigation và một owner cho investigation; quyết định phân bổ lại nếu kết quả điều tra tạo ra phương án mới đáng tin cậy hơn.

### 10.3. Mitigation đã chạy nhưng không ai đo hiệu quả

Ops cần có người phụ trách đo trước/sau và tiêu chí dừng. Nếu không thể đo trực tiếp, ghi hạn chế và chọn nguồn thay thế có căn cứ (synthetic, CS, đối soát). Không để việc triển khai thành công về mặt lệnh bị hiểu là sự cố đã được khắc phục.

### 10.4. Comms bị tách khỏi các quyết định kỹ thuật

IC nên gửi cập nhật ngắn mỗi khi thay đổi phạm vi, severity, trạng thái, rủi ro người dùng hoặc phương án khắc phục. Comms có quyền hỏi lại “điều này đã được xác nhận chưa?” và đề nghị owner cung cấp chứng cứ trước khi phát hành; không tự ý viết nguyên nhân hoặc ETA.

### 10.5. Có thông tin an ninh hoặc khả năng mất dữ liệu

Bổ sung nhánh Security/Privacy theo playbook. Có thể hạn chế thông tin kỹ thuật trong kênh quyền truy cập hẹp, nhưng vẫn cần **đầu mối điều phối và thông tin phù hợp** cho IC, Ops, Comms. Tránh sao chép bằng chứng nhạy cảm sang kênh công khai; không dùng hành động xóa/sửa dữ liệu để “giảm lỗi” khi còn yêu cầu bảo toàn bằng chứng.

### 10.6. Nhiều dịch vụ, nhiều nhóm hoặc nhiều sự cố cùng lúc

Có thể chia Investigation thành các nhánh theo dependency và Ops theo workstream, nhưng mỗi nhánh có owner báo về đầu mối tổng hợp. Với **hai incident độc lập**, giữ hai ID, hai kênh điều phối và liên kết quan hệ nếu có ảnh hưởng lẫn nhau; không gộp chỉ vì cùng thời điểm. Nếu một incident ảnh hưởng nhiều service có cùng mục tiêu khôi phục, giữ một kênh chỉ huy và chỉ định đầu mối theo nhóm để tránh các quyết định chồng chéo.

### 10.7. Bàn giao ca hoặc điều phối kéo dài

Trước khi rời, owner của từng luồng cần cung cấp tình hình, giả thuyết còn mở, thao tác đang chạy, rủi ro/guardrail, người có quyền chốt và mốc cập nhật. Người mới phải **ACK nhận trách nhiệm** và có quyền truy cập công cụ trước khi người cũ rời; Scribe ghi thời gian bàn giao. Nếu Comms đổi ca, bàn giao cả các thông báo đã gửi và thời điểm đã hứa cập nhật cho từng đối tượng.

## 11. Chỉ số cải tiến và những sai lầm cần tránh

| Dấu hiệu vận hành | Cách hiểu / cách cải tiến |
| --- | --- |
| Thời gian từ tuyên bố đến khi có owner đã ACK cho ba luồng | Cho thấy khả năng huy động, nhưng cần kiểm tra năng lực và quyền thực tế, không chỉ số ACK. |
| Số hành động sản xuất thiếu quyết định/owner/kết quả đo | Là lỗ hổng truy vết và an toàn; cải tiến mẫu change và decision log. |
| Khoảng cách từ phát hiện rủi ro đến khi Ops/Comms biết | Đo chất lượng trao đổi hai chiều, không quy lỗi cá nhân khi kênh hoặc cơ chế báo chưa rõ. |
| Số bản cập nhật truyền thông trễ hoặc mâu thuẫn | Xem lại nguồn SITREP, vòng duyệt, lịch cập nhật và chủ sở hữu Comms. |
| Số giả thuyết có phép thử và kết quả | Đánh giá chất lượng điều tra dựa trên quyết định được cải thiện, không dựa vào số lượng giả thuyết. |
| Tần suất hai hành động kỹ thuật xung đột | Xem lại change coordination, workstream ownership và giới hạn can thiệp. |
| Thời gian từ mitigation đến bằng chứng xác minh khôi phục | Phản ánh việc đo sau thao tác và độ khó phục hồi, cần xem trong bối cảnh từng sự cố. |
| Chất lượng timeline và bàn giao | Xem có tái dựng được “ai biết gì, quyết định gì, khi nào” hay không. |

Những chỉ số này dùng để cải thiện runbook, lịch trực, công cụ và diễn tập. **Postmortem không đổ lỗi** phân tích các điều kiện hệ thống khiến công việc không đồng bộ, nguồn dữ liệu thiếu hoặc quyết định chậm; tránh đánh giá cá nhân chỉ bằng một thước đo tốc độ.

### Những phản mẫu điển hình

| Phản mẫu | Tác hại | Điều chỉnh |
| --- | --- | --- |
| “Tất cả vào call debug, chưa cần Comms.” | Các bên liên quan thiếu thông tin, nhiều người cùng hỏi IC. | Phân công Comms hoặc người kiêm rõ ràng từ đầu. |
| “Chờ tìm được root cause rồi mới mitigation.” | Kéo dài tác động dù có biện pháp an toàn. | Điều tra và đánh giá giảm thiểu song song. |
| “Rollback thành công nên đóng incident.” | Chưa chắc người dùng, backlog và dữ liệu đã ổn định. | Kiểm chứng theo tiêu chí phục hồi trước khi kết luận. |
| “Mỗi team tự thao tác, sau cùng báo kết quả.” | Xung đột thay đổi và không rõ trách nhiệm. | Có owner, điều phối production change và decision log. |
| “Giả thuyết được mọi người đồng ý nên thông báo là nguyên nhân.” | Dẫn đến thông tin sai và thiên lệch điều tra. | Gắn nhãn giả thuyết cho tới khi đủ bằng chứng. |
| “Không có gì mới nên không cập nhật.” | Người dùng và các đội hiểu nhầm đã mất kiểm soát. | Gửi cập nhật đúng nhịp, ghi rõ điều chưa thay đổi và việc đang làm. |
| “Mời đủ người rồi coi như đã có owner.” | Khoảng trống trách nhiệm khi người được gọi chưa nhận. | ACK vai trò, ghi người đang kiêm và escalation khi cần. |
| “Nhiều thread thì có nhiều quyết định.” | Không biết kênh chính và trạng thái thật. | Trả kết quả về kênh Incident Command/timeline dùng chung. |

## 12. Checklist điều phối ba luồng

**Trước khi phát động công việc:**

- [ ] Có incident ID chuẩn, IC đã nhận vai, kênh chính và SITREP có timestamp.
- [ ] Có mục tiêu giảm ảnh hưởng và giới hạn an toàn rõ ràng.
- [ ] Investigation, Mitigation và Communications đã có owner được xác nhận; thiếu người có chủ sở hữu tạm/escalation.
- [ ] Mỗi luồng biết đầu ra cần cung cấp, mốc báo lại và điều kiện phải báo ngay.
- [ ] Các quyền phê duyệt hành động production hoặc thông báo bên ngoài đã rõ.

**Trong quá trình ứng phó:**

- [ ] Investigation báo bằng chứng và giả thuyết riêng biệt, nêu mức độ chắc chắn và giới hạn đo.
- [ ] Mitigation công bố phương án, rủi ro, điều kiện dừng, owner và cách xác minh.
- [ ] Comms dùng số liệu đã thống nhất, đúng đối tượng, bảo đảm cadence và phê duyệt.
- [ ] Phát hiện ảnh hưởng lớn/rủi ro dữ liệu được thông báo ngay cho IC và luồng liên quan.
- [ ] Quyết định, hành động, người thực hiện và kết quả đều vào timeline.
- [ ] Hành động thay đổi production được phối hợp để tránh xung đột.
- [ ] IC cập nhật mục tiêu khi giả thuyết sai, mitigation không hiệu quả hoặc có vấn đề mới.

**Khi chuyển sang xác nhận phục hồi/hậu kiểm:**

- [ ] Ops xác minh chức năng end-to-end, telemetry và backlog/side effects theo runbook.
- [ ] IC hoặc người có quyền đã chốt trạng thái dựa trên bằng chứng; Comms cập nhật các bên.
- [ ] Các vai trò đã bàn giao hoặc giải phóng rõ, công việc còn mở chuyển sang ticket có owner.
- [ ] Timeline đầy đủ để hỗ trợ postmortem không đổ lỗi, cải tiến runbook và diễn tập.

## 13. Bài tập thực hành

### Bài tập A — Chia luồng từ một bản tin rối

Có sự cố đăng nhập tại EU: error rate tăng, synthetic login thất bại; gần đây hệ thống đổi cấu hình rate limiting. Nhóm hỗ trợ nhận nhiều báo cáo nhưng chưa biết khách hàng nào bị ảnh hưởng. Một kỹ sư đề nghị rollback, người khác muốn bật rate limiting chặt hơn.

**Yêu cầu:**

1. Viết một mục tiêu chung của IC, có giới hạn an toàn.
2. Giao một nhiệm vụ cụ thể cho từng luồng, có owner và đầu ra cần báo.
3. Chỉ ra thông tin nào Investigation phải đưa cho Ops trước khi họ chốt phương án.
4. Soạn cập nhật cho CS với điều đã biết và điều chưa rõ.

*Gợi ý đáp án:* Mục tiêu là khôi phục đăng nhập an toàn ở EU, không làm lỗi lan thêm. Investigation đối chiếu tỷ lệ lỗi theo route/version, kiểm tra rate-limited responses so với 5xx và tác động theo client. Ops đánh giá rollback/rate limit theo phạm vi, capacity và rủi ro; chỉ làm theo quyền cho phép. Comms nêu đăng nhập EU đang bị ảnh hưởng, nguyên nhân chưa xác nhận và mốc cập nhật. Không khẳng định thay đổi rate limiting là thủ phạm chỉ vì cùng thời điểm.

### Bài tập B — Quyết định khi điều tra và giảm thiểu xung đột

Investigation muốn restart DB pool để “kiểm tra giả thuyết”; Ops chuẩn bị chuyển traffic sang pool khác. Không bên nào ghi điều kiện dừng.

**Yêu cầu:** Đóng vai IC, nêu ba câu hỏi cần trả lời và cách đồng bộ trước khi thao tác.

*Gợi ý đáp án:* (1) Restart có thể ảnh hưởng dữ liệu và khả năng phục vụ không? (2) Thứ tự thực hiện nào giữ bằng chứng và tránh kết quả thử bị nhiễu? (3) Ai có quyền duyệt, làm, đo, dừng và rollback? IC yêu cầu Ops/Investigation thống nhất thứ tự, ưu tiên quan sát không can thiệp, ghi quyết định/owner/phạm vi/guardrail và đo trước/sau. Không tiến hành hai thay đổi xung đột không phối hợp.

### Bài tập C — Một luồng đã cải thiện nhưng Comms muốn kết thúc

Gateway 5xx giảm mạnh sau chuyển traffic. Nhưng CS còn báo khách hàng nhận lỗi checkout và DB chưa hoàn tất đối soát. Communications Lead đề xuất thông báo “toàn bộ dịch vụ đã khôi phục”.

**Yêu cầu:** Viết bản phản hồi của IC và một cập nhật thay thế.

*Gợi ý đáp án:* IC ghi nhận 5xx cải thiện nhưng chưa đủ bằng chứng khôi phục end-to-end; giữ điều tra các báo cáo khách hàng và đối soát. Cập nhật thay thế: “Dịch vụ đang cải thiện sau biện pháp giảm thiểu. Chúng tôi đang kiểm tra giao dịch và theo dõi khả năng hoàn tất thanh toán; chưa xác nhận khôi phục hoàn toàn. Cập nhật tiếp lúc …” theo quy trình phê duyệt.

### Bài tập D — Diễn tập nhóm bốn vai trò

Bốn người lần lượt giữ IC, Investigation Lead, Ops Lead và Comms (một người có thể kiêm Scribe trong diễn tập). Người hướng dẫn phát ba gói tín hiệu:

1. 09:10: Checkout tăng lỗi 5xx, chưa rõ nguyên nhân.
2. 09:15: Có dấu hiệu lỗi tập trung một route, đồng thời một số request timeout được ghi thành công.
3. 09:25: Sau chuyển traffic, lỗi giảm nhưng synthetic chưa ổn định và CS còn phản ánh.

Mỗi vòng, nhóm thực hiện:

- Phát hành SITREP ngắn với dữ kiện và điều chưa rõ.
- Giao nhiệm vụ của ba luồng có owner, deadline báo lại và guardrail.
- Ghi một quyết định có căn cứ/approval nếu cần và một kết quả phép đo.
- Phát hành hoặc chuẩn bị cập nhật cho CS/khách hàng theo quyền hạn.
- Đánh giá xem có xung đột tài nguyên hoặc quyết định giữa các luồng không.

Nhóm quan sát kiểm tra xem chỉ bằng kênh chính và timeline, một thành viên mới có thể trả lời được **hiện ai đang làm gì, mục tiêu nào quan trọng, dữ liệu nào chắc chắn, quyết định nào chưa chốt, lần cập nhật tiếp khi nào**.

### Câu hỏi tự đánh giá

1. Khi nào có thể tiến hành giảm thiểu trước khi biết root cause? Phải kiểm soát những rủi ro gì?
2. Vì sao Investigation, Mitigation và Communications cần trao đổi hai chiều thay vì lần lượt chờ nhau?
3. Một phát hiện kỹ thuật cần có nội dung nào để IC và Ops hành động được?
4. Sự khác nhau giữa hành động đã triển khai, tác động đã giảm và hệ thống đã khôi phục là gì?
5. Khi dữ kiện từ customer support mâu thuẫn với dashboard, Comms nên làm gì?
6. Tại sao mỗi hành động production cần chủ sở hữu, người có thẩm quyền, phép đo và điểm dừng?
7. Khi một vai trò vắng mặt, điều gì chứng minh người thay thế đã tiếp nhận trách nhiệm?
8. Những tài liệu nào phải được giữ lại để postmortem có thể tái dựng quyết định mà không đổ lỗi?

**Kết quả mong đợi:** Người học biết cách phân chia và kết nối các công việc điều tra, giảm thiểu và truyền thông dưới Incident Command, để **bằng chứng phục vụ hành động, hành động được kiểm chứng, thông tin công bố phản ánh đúng trạng thái** và mọi quyết định quan trọng đều có thể truy vết.
