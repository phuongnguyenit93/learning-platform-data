# Tiêu chí kích hoạt chế độ xử lý sự cố nghiêm trọng

Một hệ thống thanh toán bắt đầu trả HTTP 5xx tăng mạnh. Đội trực vận hành chưa xác định được lỗi do bản phát hành mới, dependency hay hạ tầng. Tỷ lệ lỗi trên dashboard mới tăng trong một cửa sổ quan sát ngắn, nhưng giao dịch của nhiều khách hàng đang thất bại và có nguy cơ bị retry trùng. Một kỹ sư muốn “chờ đủ bằng chứng root cause” rồi mới khai báo sự cố nghiêm trọng; người khác muốn kích hoạt ngay để gọi Incident Commander, tập hợp các đội phụ trách và thống nhất kênh truyền thông.

Câu hỏi không phải *đã tìm ra nguyên nhân hay chưa*. Câu hỏi là: **mức ảnh hưởng hiện tại hoặc rủi ro có cơ sở đã đủ để cần một cơ chế chỉ huy, phối hợp và ra quyết định đặc biệt chưa?**

Chế độ xử lý sự cố nghiêm trọng (*major-incident response mode*) giúp tổ chức sớm tập trung trách nhiệm, rút ngắn khoảng trống điều phối và giao tiếp nhất quán khi dịch vụ cốt lõi bị gián đoạn hoặc đối mặt nguy cơ lớn. Tuy nhiên, kích hoạt quá tùy tiện có thể gây báo động liên tục và làm loãng năng lực ứng phó; kích hoạt quá muộn có thể khiến người dùng chịu ảnh hưởng lâu hơn. Bài học này hướng dẫn thiết kế và áp dụng tiêu chí **dựa trên tác động, rủi ro và nhu cầu phối hợp**, không dựa duy nhất vào màu của dashboard hay cấp bậc người đưa ra cảnh báo.

Bài thuộc chương **Sự cố nghiêm trọng** trong mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun phát triển năng lực quản lý sự cố từ phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời bao gồm truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Mục tiêu cụ thể của bài là biết **khi nào cần chuyển từ xử lý vận hành thông thường sang chế độ sự cố nghiêm trọng**, ai có quyền kích hoạt, cần làm gì ngay khi kích hoạt và khi nào có thể điều chỉnh hoặc kết thúc chế độ này.

> **Nguyên tắc:** Có thể kích hoạt chế độ nghiêm trọng trên cơ sở *tác động đã xác nhận* hoặc *rủi ro nghiêm trọng có căn cứ*, ngay cả khi nguyên nhân gốc chưa biết. Phải ghi rõ bằng chứng và mức độ bất định, đặt người chịu trách nhiệm, đánh giá lại theo nhịp định sẵn. Không chờ tất cả tiêu chí định lượng cùng vượt ngưỡng nếu một tiêu chí an toàn quan trọng đã đủ điều kiện theo chính sách.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao một số sự cố cần chế độ Incident Command riêng, thay vì chỉ giao một người trực tự xử lý.
2. Phân biệt **triệu chứng**, **mức độ nghiêm trọng (*severity*)**, **quyết định kích hoạt major-incident mode**, **ưu tiên xử lý** và **nguyên nhân gốc**.
3. Xây dựng tiêu chí kích hoạt dựa trên tác động tới khách hàng, hành trình nghiệp vụ trọng yếu, độ rộng lan truyền, rủi ro dữ liệu, bảo mật, thời gian kéo dài và nhu cầu phối hợp.
4. Đọc dashboard/alert cùng thông tin nghiệp vụ để tránh dùng một ngưỡng kỹ thuật đơn lẻ làm quyết định.
5. Dùng **hard triggers**, **soft triggers** và cơ chế **kích hoạt tạm thời** với quy trình xác minh và đánh giá lại.
6. Xác định quyền khai báo, đường escalation và trách nhiệm của Incident Commander, Technical Lead, Scribe và Communications Lead.
7. Ghi quyết định kích hoạt, thời gian, căn cứ, phạm vi, giả định, chủ sở hữu và lịch đánh giá lại.
8. Điều phối những phút đầu: tạo incident ID, tập hợp war room, phân vai, công bố tình trạng và ưu tiên giảm thiểu.
9. Hạ cấp/kết thúc chế độ nghiêm trọng dựa trên điều kiện phục hồi được kiểm chứng, không chỉ do alert đã tắt hoặc một thao tác triển khai hoàn tất.
10. Áp dụng tiêu chí vào các tình huống chưa rõ mức ảnh hưởng, mô phỏng cuộc diễn tập và cải tiến runbook sau hậu kiểm.

## 2. “Sự cố nghiêm trọng” là gì và chế độ phản ứng thay đổi điều gì?

### 2.1. Sự cố nghiêm trọng không nhất thiết là sự cố có nguyên nhân phức tạp

Một lỗi cấu hình chỉ cần đảo một feature flag cũng có thể trở thành sự cố nghiêm trọng nếu làm phần lớn người dùng không thanh toán được. Ngược lại, một lỗi kỹ thuật rất khó điều tra nhưng chỉ ảnh hưởng tới một hệ thử nghiệm cô lập có thể không cần quy trình major incident. **Mức nghiêm trọng gắn với tác động và rủi ro; độ khó kỹ thuật là một yếu tố hỗ trợ, không phải tiêu chí duy nhất.**

Thông thường, tổ chức xác lập mức SEV/priority và quy trình major incident riêng. Tên gọi có thể là SEV-0/1/2, P0/P1, Critical/High hoặc Major Incident. Không có một bảng ánh xạ bắt buộc phổ quát cho mọi công ty. Vì vậy, bài này dùng các ví dụ như `SEV-1`, `SEV-2` **chỉ để minh họa**; khi vận hành phải dùng ma trận đã được phê duyệt.

### 2.2. Chế độ xử lý nghiêm trọng là một thay đổi về tổ chức công việc

Khi kích hoạt, đội chuyển từ xử lý phân tán sang một cơ chế có:

| Khía cạnh | Xử lý thông thường | Khi kích hoạt major-incident mode |
| --- | --- | --- |
| **Đầu mối chỉ huy** | On-call/owner tự điều phối | IC được chỉ định và có quyền điều phối trong phạm vi quy định |
| **Mức độ ưu tiên** | Theo backlog và nhiệm vụ của đội | Ưu tiên khôi phục dịch vụ/rủi ro khách hàng theo chính sách |
| **Trách nhiệm kỹ thuật** | Người trực có thể làm nhiều việc | Technical Lead và các SME được điều phối, tránh tranh quyền thao tác |
| **Thông tin chuẩn** | Chat/ticket riêng từng nhóm | Incident document/timeline và một kênh điều phối chính |
| **Truyền thông** | Theo nhu cầu nội bộ từng nhóm | Communications Lead và nhịp cập nhật có người duyệt |
| **Bằng chứng** | Log/ticket để phục vụ sửa lỗi | Evidence IDs, quan sát/giả thuyết/quyết định/action phân biệt rõ |
| **Giảm thiểu** | On-call chọn giải pháp trong quyền | IC ghi ưu tiên, đề xuất, owner, rủi ro và điều kiện kiểm chứng |
| **Bàn giao và hậu kiểm** | Tùy đội | Handoff, trạng thái sự cố, postmortem và follow-up có owner |

Kích hoạt major-incident mode **không tự cấp quyền phá vỡ chính sách an toàn**, không tự cho phép thay production database, bypass security control hoặc xem raw dữ liệu cá nhân. Những thay đổi rủi ro vẫn cần thẩm quyền, đánh giá tác động và quy trình phù hợp.

### 2.3. Phân biệt năm khái niệm thường bị gộp

| Khái niệm | Trả lời câu hỏi | Không tự chứng minh điều gì |
| --- | --- | --- |
| **Alert** | Hệ giám sát thấy điều kiện gì, lúc nào? | Người dùng đã chịu ảnh hưởng tới mức nào |
| **Severity** | Tác động/rủi ro được phân loại ở cấp nào theo policy? | Nguyên nhân gốc và giải pháp |
| **Major-incident activation** | Có cần cơ chế IC/war room/truyền thông tăng cường không? | Mọi alert đều phải mở phòng họp khẩn |
| **Priority** | Đội cần dành năng lực xử lý sớm đến đâu? | Sự cố nhất thiết thuộc một severity cụ thể |
| **Root-cause finding** | Cơ chế nào góp phần gây sự cố theo bằng chứng? | Có thể đợi đến hậu kiểm; không là điều kiện mặc định để kích hoạt |

Một incident có thể tạm được phân loại `SEV-2` nhưng được **kích hoạt major mode** vì ảnh hưởng lan nhanh, nhiều đội phụ thuộc hoặc có nguy cơ dữ liệu. Ngược lại, một `SEV-1` theo chính sách thường tự động kích hoạt major mode, nhưng chỉ nếu tổ chức **quy định** như vậy. Việc thay mức severity và việc bật/tắt chế độ phối hợp cần được ghi riêng để không mâu thuẫn timeline.

## 3. Nguyên tắc thiết kế tiêu chí kích hoạt

Một bộ tiêu chí tốt phải **nhanh để áp dụng khi căng thẳng**, đủ rõ để những người trực khác nhau ra quyết định tương đối nhất quán, đồng thời cho phép xử lý trường hợp chưa đủ số liệu.

### 3.1. Dựa trên ảnh hưởng thực tế và rủi ro có cơ sở

Sự cố có thể đáng kích hoạt khi:

- Người dùng không thực hiện được hành trình cốt lõi như đăng nhập, thanh toán, đặt hàng, truy cập dữ liệu hoặc nhận thông báo khẩn.
- Có khả năng mất/sai/hỏng dữ liệu hoặc xử lý giao dịch không nhất quán.
- Mất khả dụng trên phạm vi rộng (vùng, tenant trọng yếu, nhiều dịch vụ liên kết) hoặc ảnh hưởng lan nhanh.
- Tính bí mật/toàn vẹn/thẩm quyền truy cập bị đe dọa và cần kích hoạt quy trình liên quan; các sự cố bảo mật có thể dùng cơ chế chỉ huy riêng hoặc phối hợp.
- Dịch vụ vẫn đáp ứng một phần nhưng SLO, năng lực, độ trễ hoặc tỷ lệ thành công đã suy giảm đủ để gây tác động đáng kể.
- Khả năng phục hồi đang giảm: dự phòng mất, failover không sẵn sàng, chỉ còn một vùng phục vụ, các lớp bảo vệ cùng suy yếu.
- Cần nhiều team hoặc nhà cung cấp cùng hành động, một on-call đơn lẻ không thể phối hợp hiệu quả trong thời gian cho phép.
- Có thời điểm kinh doanh hoặc sự kiện quan trọng làm cùng một mức lỗi kỹ thuật dẫn tới tác động rất khác.

Tuy nhiên, không phải mọi yếu tố trên tự động là “major” ở mọi môi trường. **Dịch vụ, phạm vi, mức khẩn cấp và ngưỡng cụ thể** phải đến từ ma trận đã được tổ chức phê duyệt, không suy đoán từ một bài học.

### 3.2. Hard trigger, soft trigger và đánh giá chủ động

**Hard trigger** là điều kiện mà policy quy định phải kích hoạt hoặc escalation ngay khi xác nhận đủ căn cứ, chẳng hạn một đường nghiệp vụ trọng yếu gần như ngừng hoạt động, nghi vấn dữ liệu bị phá hủy ngoài khả năng khôi phục thông thường, hoặc sự cố bảo mật thuộc cấp bắt buộc điều phối khẩn. Mục tiêu là giảm chậm trễ.

**Soft trigger** là dấu hiệu cảnh báo rằng có thể cần major mode nhưng phải xem ngữ cảnh: error budget burn tăng, có nhiều cảnh báo tương quan, báo cáo người dùng tăng, telemetry mất đồng thời trên nhiều thành phần, nhà cung cấp chính đang suy giảm. Một soft trigger không đồng nghĩa root cause.

**Kích hoạt theo đánh giá của IC/người trực** áp dụng khi dữ liệu chưa đầy đủ nhưng rủi ro lớn và chi phí chờ đợi cao. Cơ chế này cần cho phép một người đã được quy định **raise the alarm** và chuyển tới IC/on-call có quyền xác nhận, không yêu cầu họ tự chứng minh toàn bộ thiệt hại trước khi nhận hỗ trợ.

### 3.3. Một khung câu hỏi nhanh

Khi alert phát ra hoặc có báo cáo nghiêm trọng, hỏi:

1. **Dịch vụ nào và hành trình nào?** Nó có trọng yếu trong giờ hiện tại không?
2. **Ảnh hưởng đã thấy gì?** SLI, synthetic, ticket, customer report, business success?
3. **Phạm vi?** Một pod, một zone, cả region, nhiều tenant, toàn bộ critical path?
4. **Số người và mức nghiêm trọng của hậu quả?** Có rủi ro giao dịch/dữ liệu, thu phí sai hoặc ngừng thao tác thiết yếu?
5. **Xu hướng?** Đang mở rộng, ổn định hay co lại? Có nguy cơ mất redundancy?
6. **Thời gian và khả năng tự khôi phục?** Kéo dài qua cửa sổ cho phép, có phương án giảm thiểu nhanh và an toàn?
7. **Khả năng điều phối?** Một đội đủ xử lý, hay cần IC + nhiều owner + truyền thông?
8. **Độ tin cậy của dữ liệu?** Có sampling/clock skew/mất traffic khiến metric đánh lừa?
9. **Rủi ro nếu chờ?** Có thể mất chứng cứ, dữ liệu hỏng, khách hàng tiếp tục chịu thiệt hại?
10. **Ai có quyền kích hoạt?** Có thể gọi IC ngay với dữ kiện hiện có không?

Nếu phần lớn số liệu chưa sẵn sàng nhưng có bằng chứng rủi ro nghiêm trọng, nên làm theo **quy trình kích hoạt tạm thời/escalation** đã quy định thay vì trả lời mọi ô “chưa biết” rồi dừng.

## 4. Các nhóm tiêu chí kích hoạt chính

### 4.1. Mất khả dụng hoặc suy giảm hành trình cốt lõi

Tác động của một request `GET /health` báo lỗi khác với việc người dùng thực sự không đăng nhập hay thanh toán được. Kích hoạt nên ưu tiên **user journeys** và *service level indicators (SLIs)* gần trải nghiệm thực.

| Tín hiệu | Ý nghĩa | Lưu ý để không đánh giá sai |
| --- | --- | --- |
| HTTP 5xx tăng | Server-side errors trong phạm vi đo | Phân tách route, region, version; có request count |
| Tỷ lệ giao dịch nghiệp vụ thành công giảm | Người dùng không hoàn tất hành trình | Chỉ số này thường sát tác động hơn healthcheck |
| p95/p99 latency tăng | Hành trình quá chậm dù không trả 5xx | Có baseline, traffic và SLO phù hợp |
| Timeout/queue tăng | Hệ đang quá tải hoặc dependency suy giảm | Queue có thể tồn đọng sau khi HTTP lỗi giảm |
| Synthetic end-to-end thất bại | Hành trình kiểm thử không hoàn thành | Một vài điểm test không đại diện mọi cohort |
| Tăng ticket/support reports | Có tín hiệu ảnh hưởng thật từ người dùng | Thời điểm báo thường trễ; không tự cho biết toàn bộ phạm vi |
| SLO/error-budget burn bất thường | Mức tiêu thụ ngân sách lỗi nhanh theo policy | Cần hiểu cửa sổ đo và threshold đã phê duyệt |

**Không coi tỷ lệ lỗi gần 0 là phục hồi nếu traffic rơi gần bằng 0.** Một hệ thống bị routing sai có thể không nhận request, nên mẫu số biến mất làm dashboard trông xanh. Kết hợp error rate, request volume và business success.

### 4.2. Rủi ro mất dữ liệu hoặc sai tính nhất quán

Một số tình huống cần escalation nhanh ngay khi **có chỉ dấu có căn cứ**, dù số người dùng ban đầu chưa lớn:

- Giao dịch có nguy cơ bị ghi lặp, thất lạc, trừ tiền nhiều lần hoặc idempotency không hoạt động.
- Dữ liệu quan trọng có dấu hiệu bị xóa, ghi đè, không đồng bộ hoặc không thể phục hồi từ đường thông thường.
- Replication lag hoặc split-brain có thể dẫn tới quyết định sai về nguồn dữ liệu được phép ghi.
- Quá trình migration/rollback có thể làm binary cũ không tương thích schema hoặc dữ liệu đã ghi.
- Job/queue đã chạy sai logic có thể tiếp tục lan tác động nếu không dừng có kiểm soát.

Không tự động tắt database, xóa message hoặc rollback schema khi vừa thấy nghi vấn. **Kích hoạt cơ chế phối hợp** để owner đánh giá và chọn biện pháp an toàn, với việc bảo toàn bằng chứng cần thiết.

### 4.3. Bảo mật, riêng tư và nghĩa vụ bên ngoài

Dấu hiệu credential bị lạm dụng, data exposure hoặc integrity compromise có thể cần xử lý khẩn theo **Security Incident Response**, đôi khi độc lập hoặc phối hợp với Major Incident Command. Tiêu chí cụ thể, quyền truy cập bằng chứng và nghĩa vụ thông báo phụ thuộc policy/hợp đồng/pháp luật áp dụng.

Cần xác định:

- Ai chịu trách nhiệm kích hoạt security track và tương tác với IC availability?
- Có cần hạn chế chia sẻ log, trace, tài khoản hoặc thông tin về điều tra?
- Có credential nào cần revoke/rotate nhưng thao tác có nguy cơ gây outage thứ cấp?
- Việc lưu chứng cứ/hold cần quyền của Security/Privacy/Legal nào?
- Phạm vi phát ngôn đã được duyệt; không tuyên bố vi phạm dữ liệu khi mới có giả thuyết.

**Không biến một alert “suspicious login” thông thường thành sự cố nghiêm trọng nếu chưa xét policy và bối cảnh**; nhưng cũng không chờ xác nhận toàn bộ phạm vi rò rỉ nếu có nguy cơ nghiêm trọng cần phối hợp tức thời.

### 4.4. Phạm vi lan truyền và khả năng chịu lỗi giảm

Một zone lỗi với load balancer tự chuyển traffic có thể chưa gây ảnh hưởng tới user journey, nhưng rủi ro tăng nếu:

- Chỉ còn một vùng phục vụ, failover đích cũng có dấu hiệu suy giảm.
- Autoscaling/auto-healing liên tục thay node và số replica ready giảm.
- Database primary và replica đều bị ảnh hưởng hoặc cơ chế failover mất an toàn.
- Nhiều service dùng chung identity, DNS, network, message broker hay cloud account đang lỗi.
- Sự cố có khả năng *cascading failure*: retry storm, queue buildup, connection exhaustion.
- Một critical dependency của nhiều tổ chức/đối tác đang suy giảm, chưa có phương án thay thế.

Đây là nhóm tiêu chí **rủi ro phía trước**. Ngay cả khi tổng số người dùng bị ảnh hưởng còn nhỏ, việc mất nhiều lớp dự phòng có thể tạo lý do kích hoạt trước khi sự cố lan rộng, theo chính sách đã phê duyệt.

### 4.5. Ảnh hưởng kinh doanh và cam kết dịch vụ

Tác động không chỉ thể hiện bằng phần trăm lỗi của một API. Cần xem:

- Các luồng tạo doanh thu, đối soát, giao nhận, đặt lịch, cấp quyền hoặc báo cáo bắt buộc.
- Số lượng và loại khách hàng bị ảnh hưởng; có khách hàng thuộc cam kết đặc biệt không?
- Thời điểm xảy ra: đợt mở bán, kỳ đối soát, giờ cao điểm, thay đổi lịch thanh toán.
- Khả năng xử lý thủ công/fallback và giới hạn năng lực của phương án.
- Tác động tích lũy trong thời gian kéo dài và deadline nghiệp vụ sắp tới.
- Tổn thất tiềm năng hoặc nghĩa vụ hợp đồng **nếu đã có phương pháp tính**, không tự bịa con số.

Một minor technical event trong môi trường dự phòng có thể **không** là major; cùng lỗi ấy ở dịch vụ xác thực trung tâm trong giờ cao điểm có thể là major. Phải ghi ngữ cảnh khi phân loại.

### 4.6. Mức độ phức tạp điều phối và không chắc chắn

Một nhóm kỹ thuật có thể tự khôi phục trong phạm vi quyền với một runbook an toàn. Nhưng khi cần cùng lúc Platform, Database, Application, Security, Customer Support và nhà cung cấp bên ngoài, **vấn đề điều phối tự nó có thể là lý do nâng chế độ**.

Các dấu hiệu:

- Nhiều đội đang thao tác production mà không có một người chốt ưu tiên.
- Không rõ service owner hoặc quyền điều khiển failover.
- Chưa có kênh chung để giữ timeline và quyết định.
- Người dùng đã bị ảnh hưởng nhưng mỗi dashboard cho câu chuyện khác.
- Truyền thông khách hàng/đối tác cần phối hợp nhiều bên.
- Thiếu người theo dõi hậu quả dữ liệu khi đội kỹ thuật tập trung giảm 5xx.

Độ phức tạp không thay thế tác động; nhưng khi ảnh hưởng là đáng kể, nhu cầu phối hợp có thể làm quyết định kích hoạt cấp thiết hơn.

## 5. Thiết kế decision matrix thay vì một ngưỡng duy nhất

### 5.1. Ma trận nền tảng cho runbook

| Nhóm tín hiệu | Tiêu chí kích hoạt có thể cấu hình | Chứng cứ tối thiểu cần thu | Quyết định khuyến nghị theo policy |
| --- | --- | --- | --- |
| **Critical journey unavailable** | Người dùng không thể hoàn tất luồng trọng yếu vượt ngưỡng tác động/độ dài cho phép | Synthetic, business success, request count, ticket | Hard trigger nếu đạt ngưỡng được duyệt |
| **Data integrity risk** | Có bằng chứng khả tín về mất/trùng/sai dữ liệu quan trọng | Ledger/queue status, error samples, service owner assessment | Escalate ngay, có thể activate tạm theo risk |
| **High-blast-radius outage** | Nhiều vùng/tenant/service cùng suy giảm | Per-region SLI, dependency topology, user impact | Activate hoặc escalate theo policy |
| **Security/privacy threat** | Nghi vấn đáng tin về rò rỉ hoặc lạm dụng quyền mức nghiêm trọng | Security signals, scope được phép chia sẻ | Kích hoạt security track/IC tương ứng |
| **Rapid SLO deterioration** | Burn rate hoặc latency/error vượt mức trong cửa sổ đã định | SLI queries, numerator/denominator, baseline | Soft/hard tùy policy và journey |
| **Redundancy at risk** | Dự phòng suy giảm, nguy cơ cascades | Health/replication/capacity/failed-over traffic | Escalate và cân nhắc proactive activation |
| **Multi-team coordination** | Nhiều owner phải thao tác cùng lúc, chưa có người chốt | Team dependencies, actions/risk list | Activate để thiết lập command |
| **Business deadline exposure** | Deadline quan trọng sắp trôi qua và hành trình không hoạt động | Business owner report + technical impact | Activate theo risk/priority được duyệt |
| **Unknown but credible severe impact** | Chưa đủ telemetry nhưng có báo cáo tin cậy về hậu quả lớn | Source/report, why credible, unknowns | Provisional activation, xác minh nhanh |

Đây là **khung gợi ý để thiết kế**, không phải chính sách mặc định. Tổ chức cần thêm ngưỡng, owner, nguồn SLI, giới hạn đo và đường escalation cụ thể. Những mục “kích hoạt nếu vượt ngưỡng” chỉ có thể vận hành nhất quán khi ngưỡng đó đã được phê duyệt và thử nghiệm.

### 5.2. Ví dụ ngưỡng định lượng *hoàn toàn giả định*

Giả sử một tổ chức hư cấu vận hành checkout có quy tắc:

| Trigger minh họa | Tiêu chí giả định | Tính chất |
| --- | --- | --- |
| T1 | Tỷ lệ checkout thất bại ≥ 20% trong 5 phút, với ít nhất 200 request đo được, áp dụng cho prod ở một region hoạt động | Hard theo policy ví dụ |
| T2 | Synthetic checkout thất bại liên tục ở ít nhất hai điểm đo độc lập, đồng thời business success giảm đáng kể | Hard theo policy ví dụ |
| T3 | Có dấu hiệu đáng tin cậy về double charge/mất giao dịch bất kể chưa đủ số request | Risk trigger/escalation tức thời |
| T4 | Có hai lớp dự phòng độc lập đồng thời suy yếu trong critical path | Provisional activation nếu blast radius có thể lớn |
| T5 | Dự kiến cần ba team trở lên cùng thay đổi production để khôi phục một user journey quan trọng | Coordination trigger cần IC đánh giá |

Các con số **20%, 5 phút, 200 request, hai điểm đo, ba team** chỉ dùng để minh họa cách viết điều kiện cụ thể; **không** phải khuyến nghị chuẩn cho production. Mỗi dịch vụ phải có mức nền, SLO, lưu lượng, loại giao dịch và rủi ro riêng.

### 5.3. Đọc ngưỡng với mẫu số, phân đoạn và baseline

Giả sử một service xử lý 10 request trong 5 phút và có hai lỗi: error rate 20% nhưng chỉ có 2 request lỗi. Nếu user journey không trọng yếu hoặc nguồn ở staging, có thể không nên tự kích hoạt major mode chỉ dựa trên tỉ lệ. Ngược lại, tỷ lệ lỗi aggregate 1% với một tenant đặc biệt có 100% giao dịch thất bại có thể là major theo policy.

Luôn kiểm tra:

- **Numerator/denominator:** số lỗi và tổng request, tránh chia cho 0 hoặc tập thiếu traffic.
- **Phân đoạn:** region, route, tenant/cohort, version, error type, business tier.
- **Baseline:** tải hiện tại so với bình thường và giờ cao điểm.
- **Độ trễ telemetry:** dữ liệu metrics/log/trace có thể trễ, sampled hoặc bị downsample.
- **Nguồn sự thật khác:** synthetic, ticket, customer report, business transaction outcome.
- **Clock/timestamp:** event time khác alert fired time; bucket không đồng nghĩa timestamp chính xác đến giây.
- **Định nghĩa “failure”:** HTTP 200 với giao dịch không hoàn tất vẫn có thể là thất bại nghiệp vụ.

### 5.4. Ngưỡng định lượng không triệt tiêu quyền escalation của con người

Một dashboard có thể chưa đủ 200 request vì lưu lượng tụt đột ngột; nhưng Support xác nhận khách hàng đang không thể đăng nhập và SRE thấy authentication dependency mất sẵn sàng toàn vùng. Đội **không phải chờ tích đủ mẫu số** nếu chính sách cho phép kích hoạt theo rủi ro có căn cứ.

Một câu mô tả decision hợp lý:

> “Các ngưỡng định lượng chưa đánh giá được vì traffic thấp bất thường. Tuy nhiên, synthetic login liên tục thất bại ở các điểm kiểm thử và identity service dùng chung đang mất khả năng phục vụ; IC kích hoạt major-incident mode tạm thời với giả định tác động rộng, yêu cầu xác minh số user/region ngay sau đó.”

Kích hoạt tạm không có nghĩa phỏng đoán chắc chắn nguyên nhân; nó là **quyết định điều phối dưới bất định**.

## 6. Kích hoạt tạm thời và cơ chế đánh giá lại

### 6.1. Vì sao cần provisional activation?

Có những phút đầu không có số liệu đáng tin: dashboard hỏng cùng hệ thống đang lỗi, alert từ nhiều nguồn mâu thuẫn hoặc đối tác báo sự cố trước khi monitor nội bộ phản ánh. Chờ “xác nhận mọi thứ” có thể bỏ lỡ thời điểm khống chế blast radius.

**Provisional activation** là cơ chế công khai điều chưa biết trong khi chuẩn bị phản ứng đầy đủ:

- Kích hoạt IC/war room để xác minh tác động và giảm thiểu sớm.
- Ghi lý do, tín hiệu và giới hạn hiện tại.
- Phân công owner cho các unknown quan trọng.
- Đặt mốc đánh giá lại cụ thể theo severity/policy.
- Có thể tiếp tục, nâng hoặc hạ chế độ sau khi có dữ kiện.

Không được dùng “provisional” để né quy trình phê duyệt các thao tác nguy hiểm hoặc bỏ qua security controls. Quyền thực hiện rollback/failover/thay dữ liệu vẫn có đường phê duyệt riêng.

### 6.2. Ba trạng thái cần phân biệt

| Trạng thái làm việc | Ý nghĩa | Hành động |
| --- | --- | --- |
| **CANDIDATE / ESCALATED** | Có tín hiệu nghiêm trọng, đang gọi người có quyền đánh giá | Bảo toàn alert, tác động ban đầu, gọi IC/on-call |
| **PROVISIONAL_ACTIVE** | Kích hoạt tạm chế độ chỉ huy trong khi xác minh | Mở war room, Scribe/Technical Lead, ưu tiên user impact |
| **ACTIVE_CONFIRMED** | Đã có căn cứ đáp ứng trigger/policy hoặc IC chốt rõ | Duy trì command, cập nhật theo cadence, giảm thiểu và verify |
| **DE-ESCALATED / NORMAL_HANDLING** | Điều kiện major không còn, owner được bàn giao | Thu hồi nhịp ứng phó khẩn, giữ evidence và follow-up |
| **RESOLVED_INCIDENT** | Các tiêu chí phục hồi/thẩm quyền được đáp ứng | Chốt thời gian trạng thái, kiểm chứng và postmortem |

Đây là một **mô hình mẫu**, không phải trạng thái bắt buộc của ticketing system. Đặc biệt, **tắt major mode** và **đóng incident** là hai quyết định có thể xảy ra khác thời điểm. Nếu vẫn còn khắc phục tồn đọng, incident có thể tiếp tục mở trong chế độ vận hành bình thường.

### 6.3. Quy trình quyết định và vòng phản hồi

~~~mermaid
flowchart TD
    A["Alert, customer report hoặc rủi ro phát hiện"] --> B["Xác định journey, phạm vi và tác động ban đầu"]
    B --> C{"Đạt hard trigger có căn cứ?"}
    C -- "Có" --> D["Khai báo major mode theo quyền/policy"]
    C -- "Chưa rõ" --> E{"Có credible severe risk hoặc cần phối hợp khẩn?"}
    E -- "Có" --> F["Provisional activation + thời điểm review"]
    E -- "Không" --> G["Xử lý thường, theo dõi và escalation trigger"]
    D --> H["IC/Scribe/TL/Comms điều phối và giảm thiểu"]
    F --> H
    G --> B
    H --> I["Kiểm chứng SLI, business, scope, unknowns"]
    I --> J{"Mức tác động/rủi ro còn cần major mode?"}
    J -- "Có" --> H
    J -- "Không" --> K["IC de-escalate và bàn giao"]
    K --> L["Tiếp tục theo dõi/đóng incident theo tiêu chí riêng"]
~~~

Sơ đồ không tạo ra một cơ chế tự động đòi vòng lặp vô hạn. Các chu kỳ đánh giá lại phải có cadence phù hợp với tác động, mốc cập nhật stakeholder, quyết định lớn và độ trễ telemetry.

## 7. Quyền khai báo và đường escalation

### 7.1. “Ai có thể báo động?” khác “ai có thể chốt?”

Mô hình phổ biến là **bất kỳ người có tín hiệu đáng tin** (on-call, Support, SRE, SME, account manager...) đều có thể báo nguy và yêu cầu triage; một người hoặc vai trò được policy quy định có quyền **chốt activation/severity**. Như vậy, không chặn người phát hiện đầu tiên vì họ không nằm trong đúng bộ phận.

| Hành động | Vai trò gợi ý | Giới hạn |
| --- | --- | --- |
| Raise alarm/escalate | Bất kỳ nhân sự có thông tin và kênh báo phù hợp | Cung cấp nguồn, không phóng đại số liệu |
| Triage ban đầu | On-call/Service Owner hoặc Duty Manager | Xác định journey, scope, severity tạm |
| Quyết định kích hoạt | Incident Commander/Duty Manager hoặc vai trò được policy ủy quyền | Ghi trigger, decision ID và timestamp |
| Phân công chỉ huy | IC hoặc lịch phân công đã định | Có handoff nếu IC chính không sẵn |
| Chỉ đạo kỹ thuật | Technical Lead và các owner | Thao tác trong thẩm quyền, tránh nhiều người thay đổi đồng thời |
| Lưu timeline/bằng chứng | Scribe | Không tự thay thế chuyên môn xác nhận |
| Phát ngôn | Communications Lead theo người duyệt | Không lộ raw secrets, không suy nguyên nhân |
| Bảo mật riêng | Security Incident Lead/Privacy Owner | Quyền hạn và luồng chuyên biệt khi có security case |

Nếu policy cho phép SRE on-call **tự kích hoạt ngay để tránh chậm**, điều đó vẫn cần recorded decision và thông báo cho IC nhận bàn giao. Nếu người có thẩm quyền không phản hồi, runbook phải nêu escalation tier tiếp theo và điều kiện provisional mode; không để một lỗi gọi điện biến thành “không ai được làm gì”.

### 7.2. Đường escalation khi không phản hồi

Một runbook có thể quy định:

1. Primary on-call xác nhận báo động và đánh giá ban đầu.
2. Gọi IC/duty role theo hệ thống paging; ghi mốc gửi và hồi đáp.
3. Nếu chưa nhận, chuyển secondary/on-call backup và quản lý trực theo thời gian do policy xác định.
4. Trong lúc chờ, triển khai **các hành động an toàn nằm trong thẩm quyền sẵn có**, không tự ý vượt quyền.
5. Khi IC tiếp quản, truyền impact, evidence, actions, chưa biết và decisions đã thực hiện.
6. Thêm role Scribe/Comms khi cần, giảm nguy cơ IC vừa xử lý kỹ thuật vừa gánh tất cả truyền thông.

Mốc escalation phải được tổ chức thiết lập và diễn tập, không giả định một giá trị phút chung cho mọi hệ.

### 7.3. Chống trùng Incident Command

Khi hai đội nhìn cùng một lỗi dependency và đều mở major incident riêng, có thể xuất hiện hai IC đưa chỉ thị trái nhau. Cần một **Incident ID chuẩn**, cơ chế hợp nhất/liên kết incident và phạm vi chỉ huy rõ. Trong trường hợp có nhiều sự cố độc lập thực sự, có thể cần nhiều IC và một cấp điều phối chung, tùy policy.

Không nhập nhằng giữa **incident bridge**, **security incident room** và **customer communication channel**. Chúng có thể liên kết nhưng không mặc định có cùng thành viên hoặc mức quyền xem bằng chứng.

## 8. Bằng chứng tối thiểu khi quyết định kích hoạt

Một quyết định kích hoạt nên nhanh nhưng vẫn **có thể kiểm tra lại**. Không cần root cause, nhưng cần ghi nguồn nào đưa ra tín hiệu và điều gì còn chưa biết.

### 8.1. Bản ghi tối thiểu

| Trường | Nội dung |
| --- | --- |
| **Incident ID** | Mã duy nhất để gắn alert, evidence, decision, action và truyền thông |
| **Decided at UTC** | Thời điểm quyết định kích hoạt, phân biệt alert/fire và event start |
| **Raised by / decided by** | Người báo, vai trò chốt và owner IC |
| **Journey/service** | Luồng/đường nghiệp vụ quan trọng nào |
| **Impact scope** | User, region, tenant, route, dependency; các giới hạn chưa xác định |
| **Evidence refs** | Alert ID, SLI/query, synthetic, support report, event windows |
| **Trigger type** | Hard/soft/provisional + điều khoản policy hoặc lý do risk-based |
| **Current severity** | Theo ma trận hiện hành, có thể tạm và cần review |
| **Credibility/uncertainty** | Điều đã kiểm tra, điều còn chờ xác minh |
| **Immediate objective** | Giảm tác động gì trước: failover, rollback, capacity, incident containment |
| **Owners** | IC, TL, Scribe, Communications, Verification |
| **Next review/next update** | Mốc rà soát ngưỡng và stakeholder cadence |
| **Sensitive data boundary** | Nơi raw evidence được giữ và ai có quyền; không dán token/PII |

### 8.2. Ví dụ declaration

~~~yaml
incident_id: INC-20261014-104
mode: PROVISIONAL_ACTIVE
declared_at_utc: "2026-10-14T10:07:00Z"
declared_by_role: Duty Incident Commander
service: checkout-api
critical_journey: "POST /checkout payment completion"
environment: prod
region: sg
severity: "SEV-1 (hypothetical policy)"
trigger:
  type: CREDIBLE_SEVERE_IMPACT
  policy_ref: "ORG-MAJOR-INCIDENT-EXAMPLE"
  rationale: "Business success giam, synthetic payment that bai; risk retry/duplicate"
observations:
  - "E01: 5xx checkout tang trong cua so 10:04-10:05 UTC"
  - "E02: synthetic checkout that bai o 2 diem do"
unknowns:
  - "U01: so giao dich/khach hang bi anh huong chua biet"
  - "U02: co duplicate settlement hay khong"
  - "U03: root cause chua xac nhan"
response:
  incident_commander_role: Incident Commander
  technical_lead_role: Payments Technical Lead
  scribe_role: Scribe
  communications_role: Communications Lead
  verification_role: On-call SRE
  next_review_at_utc: "2026-10-14T10:17:00Z"
  next_stakeholder_update_at_utc: "2026-10-14T10:20:00Z"
  first_priority: "Restore safe payment flow and confirm no duplicate effects"
evidence_access: "Incident refs sanitized; raw evidence in restricted systems"
~~~

Đây là **tình huống, thời gian, policy và severity giả định**. Mã incident, E/U IDs phải dẫn đến nguồn có thật trong hệ thống thực. Mốc review không phải ETA phục hồi. Việc khai báo `PROVISIONAL_ACTIVE` được sử dụng theo cơ chế có thẩm quyền đã được quy định; nó không hợp thức hóa các thao tác production chưa được phê duyệt.

### 8.3. Ghi mốc thời gian đúng để tránh đánh giá sai tốc độ

Phân biệt rõ:

- `first_observed_event_window`: cửa sổ đầu tiên thấy triệu chứng, không tự chính xác đến giây.
- `alert_fired_at`: thời điểm alert engine kích hoạt.
- `person_acknowledged_at`: khi on-call thực sự nhận/ack.
- `escalation_requested_at`: lúc gọi người có quyền.
- `major_mode_declared_at`: khi quyền chốt đã được sử dụng.
- `mitigation_started_at` và `mitigation_completed_at`: lúc hành động diễn ra, không nhầm với decision.
- `service_recovery_verified_at`: bằng chứng kiểm chứng ảnh hưởng người dùng.
- `major_mode_deescalated_at` và `incident_resolved_at`: hai mốc riêng nếu có.

Những mốc này phục vụ cải tiến **detect → triage → declare → mitigate → recover**, không dùng để quy trách nhiệm cá nhân khi hệ thống paging, telemetry hoặc authority chain có vấn đề. Nếu clock skew hoặc ingestion delay, ghi nguồn và độ bất định; không tự chuẩn hóa thành timestamp giả chính xác.


## 9. Những phút đầu sau khi kích hoạt

Kích hoạt major-incident mode không chỉ là đổi nhãn ticket từ “High” thành “Critical”. Giá trị của quyết định chỉ xuất hiện khi **cấu trúc điều phối thực sự hoạt động**.

### 9.1. Ưu tiên theo thứ tự hợp lý

Trong giai đoạn đầu, IC nên điều phối đồng thời những việc sau:

1. **Xác nhận và công bố mục tiêu ứng phó:** hệ thống/hành trình nào đang chịu ảnh hưởng, điều gì cần khôi phục an toàn trước.
2. **Lập nơi tập hợp thông tin thống nhất:** incident ID, một kênh điều phối chính, tài liệu chuẩn và nơi lưu evidence refs.
3. **Đặt owner cho các luồng:** Technical Lead, Scribe, Communications, Verification và các SME cần thiết. Khi thiếu người, IC xác định nhiệm vụ tối thiểu và escalation.
4. **Đo phạm vi/tác động:** SLI, synthetic, traffic count, business success và dữ liệu cần bảo toàn trước thao tác.
5. **Lựa chọn biện pháp giảm tác động:** xem khả năng rollback, tắt feature flag, chuyển tuyến, degraded mode, rate limit, failover… kèm rủi ro.
6. **Ghi quyết định và hành động:** ai phê duyệt, scope, lý do, điều kiện an toàn, action owner, thời điểm bắt đầu/hoàn tất.
7. **Thông báo trạng thái:** kênh phù hợp, cadence, người duyệt và nội dung đã được xác minh.
8. **Đặt mốc đánh giá lại:** severity, major mode, unknowns P0 và điều kiện tiếp tục/giảm mức.

Không bắt buộc làm tuần tự từng bước mới được giảm thiểu; nhiều việc có thể chạy song song. **Không trì hoãn cứu dịch vụ để đạt “tài liệu hoàn hảo”**, nhưng mọi quyết định quan trọng phải được Scribe ghi lại sớm nhất có thể.

### 9.2. Vai trò của IC là điều phối, không phải debug tất cả

| Vai trò | Hành động ngay sau kích hoạt | Đầu ra kỳ vọng |
| --- | --- | --- |
| **Incident Commander** | Nêu priority, phạm vi, phân quyền quyết định, giải quyết xung đột | Trạng thái, owner và nhịp quyết định |
| **Technical Lead** | Xác định hệ bị ảnh hưởng, giả thuyết và phép kiểm tra phân biệt, phương án giảm thiểu | Bằng chứng E IDs, phương án và rủi ro |
| **Scribe** | Ghi timeline UTC, known/unknown, decision/action, người làm và link | Tài liệu sự cố chuẩn có thể bàn giao |
| **Operations/Action Owner** | Triển khai hành động đã được duyệt, xác minh đúng tài nguyên | Action ID, change/job refs, kết quả |
| **Verification Owner** | Đo phục hồi theo SLO/luồng người dùng/queue/data | Bằng chứng trước–sau, rủi ro còn lại |
| **Communications Lead** | Chuẩn bị nội dung, đối tượng nhận, mốc cập nhật | Thông điệp nhất quán có phê duyệt |
| **Service/Business SME** | Xác định ảnh hưởng kinh doanh, tính nhất quán dữ liệu, dependency | Định nghĩa user impact và các vấn đề phải xử lý |
| **Security/Privacy Lead khi cần** | Xử lý nghi vấn bảo mật/dữ liệu theo quyền riêng | Scope an toàn và đường điều phối phù hợp |

Một người có thể kiêm vai trò khi nhóm nhỏ, nhưng phải nêu rõ **đầu mối ra quyết định**, tránh hai người cùng restart/rollback một workload hoặc một người đổi cấu hình trong lúc người khác xác minh một trạng thái khác.

### 9.3. Bảng "first response" tối giản

~~~markdown
## Major incident first response — <INCIDENT_ID>

- Mode: PROVISIONAL_ACTIVE / ACTIVE_CONFIRMED
- Severity (per policy): ...
- Declared at UTC / approved by: ...
- Critical journey / impacted scope: ...
- Evidence and confidence: E01..., E02..., known unknowns...
- IC / Technical Lead / Scribe / Comms / Verification owners: ...
- Immediate risks: data integrity, security, regional blast radius ...
- First mitigation option: ...
- Decision/action IDs and stop conditions: ...
- Next reassessment time: ...
- Next stakeholder update time: ...
- Source-of-truth document and restricted evidence locations: ...
~~~

Việc điền câu “impacted scope” theo mức **đã xác minh** rất quan trọng. “Toàn bộ khách hàng bị lỗi” không phù hợp nếu mới có vài trace mẫu; có thể ghi “không thể xác định toàn bộ phạm vi, nhưng hiện có báo cáo đồng thời từ hai vùng và synthetic fail”.

## 10. Đánh giá lại severity, phạm vi và mức phản ứng

### 10.1. Severity là đánh giá tại một thời điểm

Một sự cố thường thay đổi theo diễn biến. Lúc 10:05 có thể chỉ thấy một vùng lỗi. Lúc 10:09, hai dependency khác bắt đầu suy giảm, đội nâng severity. Lúc 10:25, failover thành công nhưng queue chưa drain hết, đội chưa hạ mức ngay. Phải ghi **severity history** thay vì chỉnh âm thầm giá trị cũ.

| Mốc UTC | Mode | Severity giả định | Vì sao | Quyết định |
| --- | --- | --- | --- | --- |
| 10:07 | PROVISIONAL_ACTIVE | SEV-2 | 5xx tăng ở checkout sg, còn thiếu scope | D01: activate tạm |
| 10:12 | ACTIVE_CONFIRMED | SEV-1 | Business success giảm mạnh, nhiều cohort bị ảnh hưởng | D02: nâng severity |
| 10:26 | ACTIVE_CONFIRMED | SEV-1 | HTTP lỗi giảm, backlog/dữ liệu chưa xác minh | D03: giữ major mode |
| 10:42 | MONITORING_WITH_MAJOR_MODE | SEV-2 tạm | SLI ổn nhưng còn giám sát/đối soát | D04: review mức |
| 11:05 | DE-ESCALATED | Theo policy | Các điều kiện major không còn, owner đã nhận follow-up | D05: bàn giao |

Các mốc và mapping chỉ là ví dụ. Trong tổ chức thật, có thể không tồn tại trạng thái `MONITORING_WITH_MAJOR_MODE`. Không nên tự sáng tạo trạng thái trong công cụ khi không có policy; quy trình có thể biểu diễn bằng decision log và trạng thái sẵn có.

### 10.2. Những tín hiệu buộc đánh giá lại sớm

Không chờ đúng lịch nếu:

- Có báo cáo mới về dữ liệu sai hoặc tài khoản bị ảnh hưởng ngoài scope ban đầu.
- Một dependency mới suy giảm hoặc dự phòng mất nốt.
- SLI đang phục hồi nhưng business success chưa tăng tương ứng.
- Mitigation gây tác động phụ, lỗi lan sang region mới.
- Nhà cung cấp thông báo outage có phạm vi lớn hơn dự kiến.
- Security/Privacy phát hiện rủi ro khiến phải kích hoạt luồng chuyên trách.
- Telemetry trước đó bị sai: metric tag/clock skew/traffic denominator, làm severity dựa trên dữ kiện không còn hợp lệ.

**Thay severity/mode phải có lý do mới và chủ sở hữu rõ**, không vì sự cố “đã kéo dài đủ lâu” hay người điều tra cảm thấy căng thẳng.

### 10.3. Nguy cơ dùng thời gian xử lý làm tiêu chí duy nhất

Một lỗi 10 phút ở hệ critical có thể nghiêm trọng hơn một lỗi 3 giờ ở chức năng phụ. Thời gian kéo dài là yếu tố quan trọng nhưng không tự quyết định mọi thứ. Một policy có thể nêu “sự cố đã kéo dài vượt thời gian X cần escalation”, song phải kết hợp **dịch vụ, tác động, mức suy giảm và rủi ro đang tiếp diễn**.

### 10.4. Không dùng “nhiều người trong war room” làm bằng chứng severity

Cơ chế huy động có thể rộng để xử lý sự cố chưa rõ, không có nghĩa tác động thật chắc chắn lớn. Severity cần dựa trên **tác động/rủi ro và policy**, không suy từ số người tham gia họp. Tương tự, ít kỹ sư tham gia không chứng minh sự cố không nghiêm trọng: một vấn đề dữ liệu độc hại có thể chỉ do vài chuyên gia điều tra nhưng tác động cao.

## 11. Hạ cấp chế độ nghiêm trọng và xác nhận khôi phục

Bước **de-escalation** không nên là hành động phản xạ ngay khi đồ thị 5xx đi xuống. Đội cần chứng minh các điều kiện kích hoạt major mode đã mất hiệu lực hoặc rủi ro đã được quản lý theo cơ chế khác.

### 11.1. Major mode de-escalation không đồng nghĩa incident resolution

Ba quyết định có thể khác nhau:

1. **Mitigation applied:** đã thực hiện một hành động; chưa chắc người dùng hết lỗi.
2. **De-escalate major mode:** không còn cần mô hình chỉ huy khẩn với nhịp cao, nhưng còn monitoring, follow-up hoặc một số vấn đề phải xử lý.
3. **Resolve incident:** dịch vụ đạt tiêu chí recovery/closure và IC hoặc người có thẩm quyền xác nhận theo quy trình.

Một sự cố có thể chuyển từ major sang normal handling trong khi vẫn mở một ticket nghiệp vụ đối soát giao dịch. Ngược lại, nếu có rủi ro nghiêm trọng đang lan, chỉ số ứng dụng có thể tạm ổn mà vẫn cần giữ major mode.

### 11.2. Câu hỏi để cân nhắc de-escalation

| Khía cạnh | Kiểm chứng cần có |
| --- | --- |
| **User journey** | Synthetic và business success đã trở lại mức được phê duyệt trong scope liên quan? |
| **SLI/SLO** | Error, latency, availability, RPS/traffic và thời gian ổn định đúng runbook? |
| **Blast radius** | Những region/tenant/cohort có ảnh hưởng đã được kiểm tra, còn nhóm nào chưa? |
| **Độ an toàn của mitigation** | Rollback/flag/failover có hiệu lực thực ở runtime, dữ liệu/config tương thích? |
| **Backlog** | Queue, retry, dead-letter, long-running jobs có đang được xử lý an toàn? |
| **Data integrity** | Có giao dịch trùng/mất/sai trạng thái chưa được đánh giá? |
| **Security/Privacy** | Còn vấn đề thuộc luồng bắt buộc xử lý khẩn không? |
| **Tài nguyên và dự phòng** | Dự phòng đã khôi phục hay vẫn còn single point of failure đáng kể? |
| **Truyền thông** | Thông điệp phục hồi đã được duyệt và lịch cập nhật follow-up rõ? |
| **Ownership** | Ai nhận monitoring, open unknowns, postmortem và khách hàng còn tồn đọng? |

Không thể kết luận “không còn ảnh hưởng” chỉ vì tổng error rate bằng 0 khi **lưu lượng đã bị chuyển đi** hoặc các request không còn tới service lỗi. Phải xem cả vùng đích, số lượng request, customer outcomes và việc làm sạch backlog.

### 11.3. Ghi quyết định hạ cấp

Một mẫu quyết định:

> “D08, 11:05 UTC — IC quyết định kết thúc major response mode cho checkout/sg sau khi verification E21–E26 cho thấy 5xx/p95 và business checkout success ổn định theo tiêu chí của runbook, routing mục tiêu có hiệu lực, backlog đang được xử lý an toàn và Payments SME chấp nhận kế hoạch đối soát các transaction pending. Incident tiếp tục được theo dõi trong ticket vận hành; 2 unknowns hậu kiểm có owner và mốc review. Không tuyên bố root cause đã xác định.”

Nếu còn nghi vấn double charge có thể tác động tài chính trực tiếp và chưa có biện pháp kiểm soát rủi ro, **không dùng de-escalation để đẩy rủi ro chưa quản lý sang ca sau**. Cần IC và chủ sở hữu nghiệp vụ/bảo mật xem xét điều kiện chốt theo policy.

### 11.4. Kết thúc major mode không được làm mất chứng cứ

Ngay sau khi hạ cấp, người tiếp nhận cần:

- Incident ID, decision/action/evidence IDs và bản tóm tắt trạng thái.
- Timeline có event, decision, completed, verified times phân biệt.
- Những giả thuyết chưa xác nhận, log/trace sắp hết retention.
- Các quyết định rollback/failover, trạng thái runtime, config/flag và việc dọn dẹp tạm thời.
- Đối soát giao dịch và các rủi ro còn tồn đọng.
- Lịch cập nhật khách hàng/đối tác, postmortem owner.
- Quyền truy cập vào nguồn phù hợp, không tiếp tục để guest/raw evidence ở kênh rộng.

## 12. Những trường hợp khó phân loại

### 12.1. Bảng tình huống đánh giá nhanh

| Tình huống | Tín hiệu | Quyết định hợp lý cần cân nhắc | Điều cần xác minh |
| --- | --- | --- | --- |
| **Một pod staging CrashLoop** | Không có production impact, không có dữ liệu chung bị đe dọa | Thường xử lý vận hành thông thường | Tách biệt môi trường và dependency |
| **Checkout 25% thất bại ở region chính** | Tác động tới user journey + traffic đủ mẫu | Major mode nếu đáp ứng policy; không chờ RCA | Business success, denominator, scope |
| **Một tenant có toàn bộ giao dịch lỗi** | Aggregate toàn hệ vẫn xanh | Escalate theo hợp đồng/tầm quan trọng và policy | Mức ảnh hưởng tenant, customer tier, fallback |
| **Database replication lag, chưa thấy 5xx** | Rủi ro consistency/data loss | Provisional activation hoặc chuyên trách nếu hậu quả lớn | Replica state, write safety, failover risk |
| **Một cụm cache lỗi nhưng autoscaling tự hồi ngay** | Có hoặc không có tác động người dùng | Theo dõi thông thường nếu hồi an toàn; kích hoạt nếu nguy cơ cascades | Synthetic, DB fallback, cache warm-up, load |
| **Login chung lỗi ở nhiều dịch vụ** | Identity dependency shared | Có thể là major với blast radius lớn | Authentication success theo application/cohort |
| **Provider thanh toán công bố outage** | Nguồn bên ngoài; nội bộ có thể chưa phản ánh | Escalate/activate nếu critical journey/khả năng failover có rủi ro | Nội bộ phụ thuộc endpoint nào, transaction impact |
| **Alert 5xx 100% nhưng chỉ 1 request** | Mẫu số quá nhỏ | Chưa đủ định lượng, kiểm tra khách hàng và rủi ro | Traffic thật, route trọng yếu, thời gian |
| **Chuyển traffic làm 5xx về 0 ở vùng lỗi** | Nguồn không còn request | Không tự hạ cấp khi chưa kiểm tra đường đích | Target RPS, success, latency, queue |
| **Nghi credential bị lộ** | Rủi ro security, chưa biết dùng được không | Kích hoạt luồng bảo mật theo policy, phối hợp availability nếu cần | Credential type, exposure, validation, scope |
| **Mất hai AZ dự phòng, user chưa thấy lỗi** | Capacity/redundancy suy giảm nghiêm trọng | Provisional theo threat-to-availability khi có căn cứ | Dự phòng cuối, traffic, restore plan |
| **Khách hàng báo giao dịch trừ tiền hai lần** | Tác động dữ liệu quan trọng dù ít reports | Escalate nhanh tới business/security owner; major nếu policy/risk yêu cầu | Idempotency/ledger, có đang tiếp tục lặp không |

Không có “đáp án major/non-major” cứng cho mọi dòng. Mục đích là thực hành **đặt câu hỏi đúng**, ghi bằng chứng và áp dụng ma trận dịch vụ thực tế. Một báo cáo đơn lẻ vẫn có thể kích hoạt nhanh nếu hậu quả có thể nghiêm trọng hoặc mất khả năng khôi phục.

### 12.2. Trường hợp dữ liệu giám sát bị mất

Nếu monitoring mất đúng lúc API quan trọng ngừng hoạt động, số 0 từ metrics có thể là “không ghi nhận dữ liệu” thay vì “không lỗi”. Hỏi:

- Collector có hoạt động và ingest đúng không?
- Request count/traffic có vẫn đến edge/gateway không?
- Synthetic và báo cáo user có thất bại độc lập không?
- Có sự kiện mạng/control plane/identity chung khiến cả monitoring lẫn ứng dụng suy giảm?
- Có cơ sở để bật provisional mode dù chưa có error-rate chuẩn không?

Không ngừng kích hoạt chỉ vì không thể mở dashboard. Tuy nhiên, cần ghi rõ **độ tin cậy của từng nguồn** và tránh công bố một tỷ lệ lỗi không đo được.

### 12.3. Planned maintenance và thay đổi có dự kiến

Một giai đoạn bảo trì đã thông báo không tự là major incident nếu tác động đúng kế hoạch và được phê duyệt. Nhưng nếu:

- tác động vượt phạm vi hoặc thời gian được phê duyệt,
- rollback/fallback không hoạt động,
- dữ liệu không an toàn,
- khách hàng ngoài scope bị ảnh hưởng,
- đội mất khả năng phối hợp,

thì cần triage và có thể kích hoạt major mode theo policy. Không dùng nhãn “đang bảo trì” để miễn đánh giá impact ngoài dự kiến.

### 12.4. “Đã từng báo nhầm” không phải lý do bỏ qua rủi ro mới

Nếu một alert trước đây nhiễu, cần sửa rule/triage để giảm false positives; không được mặc định mọi lần xuất hiện sau đều vô hại. Dữ kiện khách hàng, business success hoặc redundancy mới có thể làm cùng alert trở thành một rủi ro khác. Khuyến khích **nâng báo động có trách nhiệm**, không trừng phạt người đưa ra cảnh báo hợp lý.

## 13. Truyền thông trong quá trình phân loại và kích hoạt

Kích hoạt chế độ nghiêm trọng thường tạo nhu cầu cập nhật nhiều nhóm. **Không nên chờ root cause được xác nhận để có thông báo đầu tiên**; thông điệp cần tách điều đã biết, điều đang điều tra và bước tiếp theo.

### 13.1. Nội dung cho từng đối tượng

| Đối tượng | Điều cần biết | Tránh |
| --- | --- | --- |
| **War room** | Current impact, severity/mode, owners, quyết định, evidence IDs, next review | Mệnh lệnh trùng lặp, giả thuyết được ghi như fact |
| **Đội vận hành liên quan** | Incident ID, action owner, phạm vi tài nguyên, điều kiện dừng và kênh cập nhật | Tự thao tác production ngoài command structure |
| **Lãnh đạo/nghiệp vụ** | Mức độ ảnh hưởng, ưu tiên, rủi ro chính, kế hoạch, lịch cập nhật | Con số khách hàng/doanh thu chưa có nguồn |
| **Customer Support** | Hành trình bị ảnh hưởng, workaround được duyệt, trạng thái và lịch tiếp theo | Danh sách raw account/transaction ID trong nhóm rộng |
| **Khách hàng/đối tác** | Tính năng/region ảnh hưởng, đang xử lý/đã khôi phục, cách liên hệ và cập nhật | Topology, secrets, root cause suy đoán, ETA không có căn cứ |
| **Security/Privacy** | Nghi vấn liên quan dữ liệu/credential có scope và evidence đúng quyền | Phát tán raw nhạy cảm cho toàn bộ war room |

### 13.2. Thông điệp đầu tiên có thể ngắn

Ví dụ nội bộ:

> “10:07 UTC — Chúng tôi kích hoạt chế độ xử lý sự cố nghiêm trọng tạm thời cho checkout tại prod/sg vì synthetic checkout thất bại và tỷ lệ HTTP 5xx tăng trong cửa sổ gần đây. Phạm vi khách hàng và nguyên nhân gốc đang được xác minh. IC đã được chỉ định; đội kỹ thuật đang đánh giá phương án giảm tác động và bảo vệ tính nhất quán giao dịch. Thông tin và quyết định được ghi tại incident document; cập nhật tiếp theo lúc 10:20 UTC.”

Ở đây “10:20 UTC” là **mốc cập nhật tình hình giả định**, không hứa dịch vụ phục hồi hoặc root cause có kết quả vào thời điểm đó.

Ví dụ cho khách hàng nếu được phép công bố:

> “Chúng tôi đang điều tra tình trạng một số giao dịch thanh toán không hoàn tất. Đội kỹ thuật đã kích hoạt quy trình ứng phó tăng cường và đang thực hiện biện pháp giảm ảnh hưởng. Chúng tôi sẽ cập nhật tại kênh trạng thái chính thức khi có thông tin được xác minh.”

Không tự tuyên bố “chúng tôi đã xác định lỗi do deployment” hoặc “mọi thanh toán đều thất bại” khi chưa có bằng chứng.

### 13.3. Cập nhật về việc hạ cấp

Khi major mode kết thúc, thông điệp nên nêu:

- Luồng dịch vụ nào đã đạt tiêu chí phục hồi trong phạm vi nào.
- Những chỉ số nào được xác minh, trong cửa sổ nào.
- Còn việc đối soát dữ liệu/khách hàng nào và ai phụ trách.
- Mức độ chắc chắn về nguyên nhân và lịch hậu kiểm.
- Cách tiếp tục nhận hỗ trợ nếu còn người dùng bị ảnh hưởng.

Không dùng “incident resolved” trong thông báo bên ngoài nếu IC mới chỉ hạ cấp **nhịp điều phối khẩn** và người dùng vẫn có sự cố chưa xử lý. Cần thống nhất thuật ngữ giữa công cụ incident và status page.

## 14. Tình huống xuyên suốt: quyết định kích hoạt cho checkout

Tình huống dưới đây **hoàn toàn giả định** để thực hành áp dụng chính sách ví dụ ở mục 5.2. Ngày 14/10/2026, dịch vụ `checkout-api` tại vùng Singapore có HTTP 5xx tăng trong một phần lưu lượng. Đội chưa xác định root cause; một feature flag mới được bật và provider thanh toán cũng có dấu hiệu latency tăng.

### 14.1. Dữ kiện quan sát ban đầu

| Event time UTC | Nguồn | Nội dung | Điều được xác nhận |
| --- | --- | --- | --- |
| 09:54 | E01 — CI/CD | Release checkout v2.7.1 đã triển khai, job complete | Tool báo hoàn tất; chưa biết actual serving cho từng request |
| 10:01 | E02 — Config audit | Rule `new-payment-routing` được publish | Có thay đổi rule; chưa chứng minh đã có hiệu lực mọi cohort |
| 10:04–10:05 | E03 — Metrics | 5xx trên `POST /checkout` tăng trong bucket một phút | Triệu chứng có tín hiệu; chưa xác định start tới giây |
| 10:06 | E04 — Synthetic | Hai điểm kiểm thử checkout thất bại | Có user-journey signal độc lập trong hai điểm |
| 10:07 | E05 — Alert/on-call | Alert fired và on-call xác nhận | Mốc phát hiện/phản hồi, không phải root cause |
| 10:08 | E06 — Business monitoring | Checkout completion giảm, RPS vẫn duy trì mức đáng kể | Tác động có ý nghĩa đến hành trình |
| 10:09 | E07 — Trace sample | Một số `flag_on` spans timeout ở payment provider | Có cơ chế cần điều tra; sample không đại diện toàn bộ |
| 10:10 | E08 — Support | Có báo cáo giao dịch retry, một khách hàng nghi bị trừ tiền hai lần | Tín hiệu cần Payments SME kiểm tra; chưa xác nhận double settlement |

Giả sử monitoring tại 10:08 cho thấy tỷ lệ HTTP 5xx khoảng **24% với 500 request trong cửa sổ 5 phút** ở phạm vi được đo. Với policy giả định T1 (≥20% và ≥200 request/5 phút), điều kiện định lượng được đáp ứng **nếu metric query, denominator và scope được kiểm chứng**. Ngoài ra, E04 cho thấy thất bại end-to-end; E08 đưa ra rủi ro dữ liệu cần chủ sở hữu nghiệp vụ xem xét.

### 14.2. Tại sao không chờ “chứng minh do deploy”?

Có ít nhất bốn giả thuyết cạnh tranh:

| Mã | Giả thuyết | Kiểm tra phân biệt |
| --- | --- | --- |
| H01 | Bản v2.7.1 có lỗi xử lý thanh toán | Tỷ lệ lỗi theo runtime digest, version và variant |
| H02 | Rule flag mở đường gọi mới có timeout | So actual variant/trace, lỗi trên flag-on/off và scope |
| H03 | Provider suy giảm độc lập với release | Đo dependency latency, caller không thay version, provider status |
| H04 | Retry/configuration làm trầm trọng vấn đề vốn nhỏ | Xem retry volume, saturation, timeout, queue |

Việc chọn một trong bốn giả thuyết không phải điều kiện để IC khai báo major mode. **User impact đã có căn cứ** và sự phối hợp kỹ thuật/nghiệp vụ là cần thiết.

### 14.3. Quyết định kích hoạt và giao vai trò

**D01, 10:08 UTC (giả định):** Duty IC kích hoạt `ACTIVE_CONFIRMED`, phân loại `SEV-1` theo policy hư cấu. Căn cứ: E03, E04, E06 đáp ứng trigger critical checkout journey; E08 phát sinh rủi ro tính nhất quán cần xác minh. IC yêu cầu phân nhóm technical/verification, không tự kết luận release gây lỗi.

| Vai trò | Owner minh họa | Việc cần làm |
| --- | --- | --- |
| IC | Duty Incident Commander | Ưu tiên giảm tác động, chốt D02/D03, lịch update |
| Technical Lead | Checkout Tech Lead | Đối chiếu trace, config/flag, các giả thuyết |
| Scribe | Incident Scribe | Timeline UTC, evidence, unknowns, decisions |
| Action Owner | Feature Platform + Checkout Owner | Tắt flag/rollback nếu có phê duyệt an toàn |
| Business SME | Payments Lead | Đánh giá retry, idempotency, giao dịch pending |
| Verification Owner | On-call SRE | SLI, synthetic, transaction success, backlog |
| Communications Lead | Incident Comms | Thông báo theo scope đã duyệt |
| Security/Privacy nếu cần | Appropriate Lead | Chỉ xử lý nếu có tín hiệu riêng về dữ liệu/secret |

Câu hỏi chưa biết ban đầu:

- U01: Cửa sổ impact start chính xác và nhóm khách hàng bị ảnh hưởng?
- U02: Flag đã có hiệu lực trên request lỗi hay chỉ publish?
- U03: Có double settlement hoặc giao dịch pending bất thường không?
- U04: Provider suy giảm độc lập hay do nhánh mới gọi khác?
- U05: Có rủi ro rollback tương thích schema/idempotency không?

**U03 có thể là blocker của quyết định khôi phục hoàn tất**, không nên tự chuyển hết unknowns sang postmortem. U04 về root cause có thể được điều tra sau khi hệ thống phục hồi an toàn.

### 14.4. Phương án giảm tác động, không đồng nhất với quyết định kích hoạt

IC và Payments Lead cân nhắc:

| Phương án | Lợi ích tiềm năng | Rủi ro/cần đánh giá |
| --- | --- | --- |
| Tắt `new-payment-routing` | Thu hẹp vào nhánh đang nghi vấn | Propagation, request đang chạy, fallback consistency |
| Rollback image v2.7.1 | Trở về binary cũ | Schema/config compatibility, version mix |
| Chuyển traffic sang provider dự phòng | Giảm phụ thuộc provider chậm | Capacity, contractual scope, idempotency |
| Rate limit/degraded mode | Bảo vệ dependency và giảm retry storm | Khách hàng không thể hoàn tất một số hành trình |
| Chờ thêm telemetry | Tránh thay đổi khi chưa đủ hiểu | Kéo dài tác động thanh toán và nguy cơ dữ liệu |

Để minh họa, **D02, 10:13 UTC:** IC phê duyệt tắt flag có điều kiện sau khi Payments Lead xác nhận fallback không làm xử lý lặp những giao dịch đang chạy, Feature Owner có runbook/phạm vi an toàn và SRE chuẩn bị kiểm chứng. D02 là một **quyết định giảm thiểu riêng**, không phải nội dung tự động được cho phép khi kích hoạt major mode.

### 14.5. Kết quả và đánh giá lại

| UTC | Mốc | Bằng chứng/ý nghĩa |
| --- | --- | --- |
| 10:14 | Action owner publish flag OFF | E09 audit; **chưa** chứng minh effective |
| 10:16 | Runtime logs cho thấy actual flag evaluation OFF trong scope được kiểm tra | E10; đủ căn cứ cho scope đo |
| 10:24 | Checkout 5xx giảm dưới ngưỡng runbook ví dụ; RPS ổn | E11, query có numerator/denominator |
| 10:31 | Synthetic checkout thành công tại nhiều điểm đo | E12, kiểm tra hành trình |
| 10:38 | Queue/retry giảm, Payments SME tiếp tục đối soát | E13; rủi ro dữ liệu chưa kết luận |
| 10:44 | Payments SME xác nhận kết quả đủ để chuyển monitoring theo policy giả định; còn một số giao dịch pending có owner | E14; không nói “mọi giao dịch chắc chắn an toàn” |
| 10:50 | IC xem lại mode/severity | D03: duy trì theo dõi, quyết định de-escalation có điều kiện |
| 11:05 | IC bàn giao phần xử lý còn lại theo runbook | D04: de-escalate mode; incident status được quản lý riêng |

Điểm quan trọng: error rate giảm **không chứng minh** feature flag là root cause duy nhất. Có thể dependency phục hồi đồng thời, traffic composition thay đổi hoặc bộ lọc metric khác. Hậu kiểm cần xem cả bằng chứng ủng hộ và phản bác.

### 14.6. Tóm tắt kết luận của case

- Quyết định kích hoạt có căn cứ ở **tác động user journey và rủi ro dữ liệu**, không ở giả thuyết deploy.
- Hai nguồn quan trắc độc lập và metric có mẫu số giúp tránh chỉ nhìn màu cảnh báo.
- Việc tắt flag là hành động sau khi major mode hoạt động, vẫn cần phê duyệt.
- Hạ cấp cần xác nhận kết quả người dùng và trạng thái dữ liệu, không chỉ một CD/flag job.
- Unknowns về phiên bản, root cause và rủi ro giao dịch có owner và được theo dõi sau recovery.
- Truyền thông nêu điều đã biết và điều chưa xác nhận, không trừng phạt người bật flag trong postmortem.

## 15. Chuyển tiêu chí kích hoạt thành runbook có thể thực thi

Một quy tắc chỉ phát huy tác dụng nếu người trực **biết nơi xem dữ liệu, quyền chốt và cách liên lạc**. Chính sách “Major nếu ảnh hưởng lớn” mà không có chỉ số/owner/escalation cụ thể dễ tạo quyết định tùy hứng.

### 15.1. Cấu trúc runbook

~~~markdown
# Major-incident activation runbook — <SERVICE/JOURNEY>

## Scope
- Critical journeys / dependencies:
- Environments and regions:
- Business critical periods / special obligations:
- SLO/SLI and owner:

## Trigger criteria
| Trigger ID | Type | Condition | Evidence source | Owner |
| --- | --- | --- | --- | --- |
| T01 | HARD | <approved user impact threshold> | <business SLI> | ... |
| T02 | HARD/RISK | <data integrity or security risk> | <audit/reconciliation> | ... |
| T03 | SOFT | <multi-service or SLO risk> | <dashboards> | ... |
| T04 | PROVISIONAL | <credible severe impact with missing telemetry> | <reports> | ... |

- Policy reference and last review:
- Denominator, time window, region/cohort selection:
- Exceptions and ambiguity resolution:

## Activation authority and escalation
- Who may raise a concern:
- Who may declare major mode and severity:
- Primary/secondary duty IC contacts by role:
- When authority is unavailable:
- How to avoid duplicate incident bridges:

## First response
- Incident ID/document and war-room link:
- IC / TL / Scribe / Comms / Verification:
- Initial scope, user impact and evidence references:
- Known unknowns / sensitive evidence handling:
- Mitigation options, risk, owner, authorization:

## Reassessment
- Next impact/severity review and owner:
- Stakeholder update cadence:
- Evidence for continuing, upgrading or de-escalating:
- Recovery verification (SLI, synthetic, business, backlog, data):

## Closure and follow-up
- De-escalation authority and decision fields:
- Incident resolved criteria:
- Remaining business/security unknowns and owner:
- Evidence retention, postmortem and action items:
~~~

Những trường trong runbook phải trỏ tới **metric, policy và team thực** của dịch vụ, không điền số giả ở production. Tài liệu nên được thử trong diễn tập để đảm bảo người trực mở đúng dashboard, pager và ticket ngay cả khi hạ tầng quan trắc chính gặp vấn đề.

### 15.2. Cấu hình ngưỡng thay đổi thì điều gì cần review?

Nếu traffic tăng gấp nhiều lần hoặc architecture thay đổi từ một region sang đa vùng, một ngưỡng lỗi cố định có thể trở nên thiếu nhạy hoặc quá nhiễu. Người sở hữu SLO/runbook cần:

1. Đánh giá baseline và error budget theo hành trình.
2. Kiểm tra query có route/version/cohort đúng và denominator hợp lệ.
3. Xem các trường hợp đã bỏ sót hoặc kích hoạt quá nhiều lần.
4. Thảo luận với business owner về critical period và hậu quả dữ liệu.
5. Sửa threshold theo quy trình phê duyệt, ghi version và ngày hiệu lực.
6. Diễn tập một case có traffic giảm, một case một tenant lỗi hoàn toàn và một case mất cả monitoring.
7. Cập nhật training cho on-call, không chỉ thay dashboard.

Không tối ưu ngưỡng chỉ để “giảm số lần major được ghi nhận” nếu hậu quả là người trực khó báo động khi có rủi ro thật.

## 16. Diễn tập và đánh giá chất lượng quyết định

### 16.1. Mô hình diễn tập tabletop

Một buổi diễn tập mô phỏng có thể phân vai IC, Scribe, Technical Lead, Verification, Communications và người quan sát. Người điều phối cấp thông tin theo thời điểm; người tham gia không biết root cause ngay từ đầu.

~~~text
Inject A, 00:00:
  Login synthetic fail ở region sg; error-rate dashboard chưa có dữ liệu.
  Support báo người dùng không thể truy cập ứng dụng.

Inject B, 00:05:
  Identity service dùng chung có tăng timeout ở ba ứng dụng khác nhau.
  Capacity dự phòng giảm, chưa biết 5xx tổng thể.

Inject C, 00:10:
  Một kỹ sư đề xuất restart cluster; Security cảnh báo có session token trong logs.
  Chưa có chứng minh restart sẽ giúp.

Inject D, 00:20:
  Traffic được chuyển region; 5xx tại sg về gần 0,
  nhưng login business success toàn hệ chưa phục hồi.

Inject E, 00:30:
  Synthetic multi-region bắt đầu thành công. Queue còn backlog.
  Có lời đề nghị đóng incident vì "dashboard xanh".
~~~

Yêu cầu người học ở mỗi inject phải trả lời **kích hoạt hay chưa, mức tin cậy, owner, bước kiểm chứng tiếp và điều kiện đánh giá lại**.

### 16.2. Thước đo của một buổi diễn tập

| Năng lực | Điều cần quan sát |
| --- | --- |
| **Phát hiện và escalation** | Người nhận tin có biết raise alarm và đúng route liên hệ? |
| **Kích hoạt có căn cứ** | Trigger và rủi ro được nêu, không chỉ “cảm giác nghiêm trọng”? |
| **Tốc độ ra quyết định** | Có tránh chờ RCA trước khi triệu tập IC? |
| **Phân vai** | Có owner cho decision, technical, scribe, verification, communications? |
| **Đo ảnh hưởng** | Có dùng business success, synthetic, volume, phân đoạn và scope? |
| **An toàn thao tác** | Có đánh giá restart/failover và quyền trước khi thực hiện? |
| **Truyền thông** | Có câu đúng về tác động, bất định và lịch cập nhật? |
| **Đánh giá lại** | Có chuyển severity/mode dựa trên bằng chứng mới và ghi lịch sử? |
| **De-escalation** | Có kiểm tra traffic đích, backlog, dữ liệu và user journey? |
| **Hậu kiểm** | Có action item rõ với owner, bằng chứng và acceptance criteria? |

Không nên chấm một nhóm “thất bại” chỉ vì đã kích hoạt tạm một tình huống hóa ra nhỏ, nếu quyết định lúc đó **hợp lý theo thông tin có sẵn** và họ hạ cấp đúng quy trình. Mục tiêu diễn tập là cải thiện hệ thống phát hiện và điều phối, không tạo văn hóa ngại báo động.

## 17. Bài tập thực hành: chọn thời điểm kích hoạt

### 17.1. Đề bài A — lỗi login với telemetry không đầy đủ

Giả sử một dịch vụ identity dùng chung cho ứng dụng thương mại điện tử. Các mốc **hư cấu**:

~~~text
09:00 UTC | Monitoring: tỉ lệ 5xx /login tăng ở sg nhưng request count giảm.
09:02 UTC | Support: 12 khách hàng báo không đăng nhập được.
09:03 UTC | Synthetic sg thất bại liên tục 3 lần.
09:04 UTC | Monitoring eu chưa báo lỗi; chưa biết traffic eu có bị chuyển không.
09:06 UTC | Identity dependency timeout xuất hiện trong logs của 2 services.
09:07 UTC | Primary IC chưa ack; secondary đang được page.
09:08 UTC | Một nhóm đề xuất rollout config mới để chữa lỗi.
09:09 UTC | Business owner cho biết đây là khung giờ có nhiều người đăng nhập.
~~~

Nhiệm vụ:

1. Nêu ít nhất **ba lý do** nên hoặc không nên kích hoạt major mode; tách observation và unknown.
2. Áp dụng khung hard/soft/provisional với policy giả định chưa có ngưỡng cụ thể. Có được tự điền `SEV-1` không?
3. Ghi decision đề xuất với người cần có thẩm quyền chốt, Evidence ID dự kiến, priority và mốc review.
4. Xác định **các bước an toàn** trong lúc chưa có IC, và việc nào phải chờ owner/approval.
5. Soạn một thông báo nội bộ ngắn chưa khẳng định root cause.
6. Nêu tiêu chí kiểm tra user recovery sau khi config/traffic thay đổi, không dựa duy nhất vào 5xx.

**Gợi ý:** Tín hiệu 5xx tăng, synthetic login thất bại và dependency dùng chung là căn cứ cho **escalation khẩn**. Khi phạm vi chưa rõ và request count giảm, có thể đề xuất **provisional activation** theo quy trình, không tự gắn severity tùy tiện. Xác minh traffic, business login success, scope theo region/cohort, kết quả synthetic độc lập và dependency health. Không cho phép thay config chưa được đánh giá chỉ vì người trực muốn thử.

### 17.2. Đề bài B — đối chiếu ma trận điều kiện giả định

Tổ chức giả định dùng chính sách T1/T2/T3 của mục 5.2. Phân tích bốn tình huống:

| Case | Dữ kiện | Câu hỏi |
| --- | --- | --- |
| **B1** | Checkout sg 24% 5xx với 500 request/5 phút, metric cùng scope được xác minh | Có đạt T1? |
| **B2** | Checkout sg 30% 5xx nhưng chỉ 20 request/5 phút; synthetic thành công | Có đạt T1? Có nên ngừng triage? |
| **B3** | Một báo cáo khả tín có giao dịch bị double charge, số request chưa biết | T3 cần phản ứng thế nào? |
| **B4** | Monitoring báo 0% 5xx do RPS checkout giảm về gần 0, synthetic thất bại ở hai điểm, business completion giảm | Vì sao dashboard “xanh” có thể sai? |

**Đáp án gợi ý:**

- **B1:** T1 giả định được đáp ứng vì 24% ≥ 20%, 500 ≥ 200 trong đúng cửa sổ 5 phút. Nếu policy quy định T1 là hard trigger, người có thẩm quyền kích hoạt. Không cần biết root cause.
- **B2:** T1 **không** được đáp ứng vì mẫu số dưới 200. Nhưng điều đó không chứng minh an toàn: phải xem tác động đối tượng trọng yếu, cohort và các nguồn khác. Khi synthetic thành công và ảnh hưởng nhỏ, có thể tiếp tục triage thông thường theo policy với mốc review.
- **B3:** Escalate ngay theo risk trigger T3 tới IC/Payments SME, bảo vệ dữ liệu và đánh giá có cần major mode theo mức rủi ro, không chờ số request đủ lớn. Đừng tự khẳng định double settlement chỉ từ một báo cáo.
- **B4:** Mất traffic có thể làm tỷ lệ lỗi bị diễn giải sai. Phải xem synthetic, business success, nguồn/đích traffic và health của gateway; đây có thể là căn cứ mạnh cho major mode theo user journey dù error-rate aggregate thấp.

Một bản giải tốt phải phân biệt **“không đạt một trigger”** với **“không có lý do kích hoạt nào khác”**.

### 17.3. Đề bài C — viết declaration và handoff

Giả sử sau khi kích hoạt tạm, nhóm phát hiện phần lớn traffic checkout đã được chuyển sang region dự phòng và dịch vụ bắt đầu hồi phục. Hãy soạn:

- Bản declaration 6–10 trường có Incident ID, trigger, known facts, unknowns, severity theo policy, owner, review/update.
- Một decision riêng cho mitigation; nêu người chốt, action owner, scope, nguy cơ dữ liệu và verification.
- Một quyết định **chưa hạ cấp** dù 5xx nguồn đã về 0 vì chưa kiểm tra traffic đích/backlog.
- Một handoff sau de-escalation gồm open unknowns, postmortem owner, retention risks và next update.

Không ghi “đã hạ cấp” trước khi nguồn bài tập xác nhận quyết định của IC; hãy dùng `PROPOSED` nếu chỉ là đề xuất.

### 17.4. Tiêu chí tự chấm

Bài làm đạt nếu:

1. Không đồng nhất một alert hoặc một sự kiện deploy với major incident.
2. Biết dịch vụ/hành trình/khách hàng nào đang bị ảnh hưởng và mức độ chắc chắn.
3. Dùng ngưỡng kỹ thuật kèm denominator/time range/scope và một nguồn user/business impact.
4. Biết escalation sớm với dữ liệu chưa đầy đủ khi rủi ro có cơ sở.
5. Phân biệt người raise alarm, người chốt activation và owner thao tác production.
6. Có một incident document chuẩn, decision/action/evidence IDs, timeline UTC.
7. Không dùng major mode để bỏ qua quy trình bảo mật hoặc thay dữ liệu nguy hiểm.
8. Có mốc reassessment, nhịp truyền thông và kiểm chứng khách hàng thực tế.
9. Hạ cấp dựa trên recovery/risks đã quản lý, không chỉ một job successful.
10. Có mô tả những điều chưa biết và việc tiếp theo phục vụ postmortem không đổ lỗi.

## 18. Những lỗi thường gặp và checklist cuối bài

### 18.1. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chờ biết root cause mới khai báo | Kéo dài tác động, không có IC điều phối | Kích hoạt theo impact/credible risk, điều tra RCA sau |
| Chỉ nhìn error-rate và bỏ qua request volume | Tỷ lệ có thể nhiễu do mẫu số nhỏ hoặc mất traffic | Query số request, business success và phân đoạn |
| “Một service đỏ nên toàn hệ thống chết” | Phóng đại phạm vi, ưu tiên sai | Xác định critical journey/region/tenant thực |
| “Chỉ 1 tenant nên không major” | Bỏ qua khách hàng trọng yếu và cam kết | Xem business criticality, hợp đồng, khả năng xử lý |
| Ngưỡng cứng duy nhất cho mọi dịch vụ | Bỏ sót failure mode đặc thù | Thiết kế per-journey policy và risk triggers |
| Kích hoạt vì CEO hỏi, không ghi impact | Khó đánh giá nhất quán, dễ gây nhiễu | Ghi lý do theo chứng cứ và authority |
| Ngại raise alarm vì trước đó false positive | Bỏ lỡ rủi ro lớn có căn cứ | Văn hóa báo động có trách nhiệm, review threshold |
| Kích hoạt xong không có IC/Scribe | Nhãn ticket đổi nhưng điều phối vẫn hỗn loạn | First-response roles, source of truth và cadence |
| Hai đội lập hai war rooms cho cùng dependency | Chỉ đạo trái nhau, phân tán dữ kiện | Một incident ID/hợp nhất và phân vai |
| Chỉnh status severity cũ không để lịch sử | Không tái dựng quyết định lúc đó | Decision log có timestamp, reason và source |
| Không phân biệt deploy complete với runtime effective | Kết luận sai thời điểm và root cause | Ghi version/digest/traffic actual serving |
| Dùng “0 lỗi” sau khi traffic chuyển vùng | Báo hồi phục giả | Kiểm tra traffic đích, synthetic và business flow |
| Chỉ tập trung 5xx, bỏ qua giao dịch trùng/backlog | Dịch vụ xanh nhưng hậu quả dữ liệu tồn đọng | Data SME, reconciliation và closure criteria |
| Kích hoạt major = bỏ qua phê duyệt | Rủi ro tạo outage thứ cấp hoặc ảnh hưởng dữ liệu | Thao tác có thẩm quyền, stop trigger, verification |
| Phát thông báo “nguyên nhân do release” khi chỉ tương quan | Truyền thông sai, postmortem thiên lệch | Quan sát/giả thuyết/kết luận tách biệt |
| Đưa raw PII/secret lên war room vì “khẩn cấp” | Rò rỉ dữ liệu/credential | Evidence refs hạn chế, sanitized summaries |
| Hạ cấp ngay khi alert cleared | Chưa kiểm chứng recovery end-to-end | SLI + traffic + synthetic + backlog + risk |
| Duy trì major vô hạn dù không còn điều kiện | Fatigue, giảm khả năng ứng phó sự cố khác | Review cadence, de-escalation với owner |
| Đóng incident cùng lúc hạ cấp nhưng không giao ca | Unknowns không owner, mất chứng cứ | Handoff, postmortem, retention và ticket |
| Chấm lỗi người phát cảnh báo hợp lý nhưng sau đó sai | Tạo văn hóa giấu rủi ro | Đánh giá quyết định theo thông tin tại thời điểm |

### 18.2. Checklist khi cân nhắc kích hoạt

- **Dịch vụ/hành trình:** Hệ đang lỗi có trọng yếu tại thời điểm này không?
- **Người dùng:** Có bằng chứng từ SLI, synthetic, business outcome hoặc customer report?
- **Phạm vi:** Đã biết region, tenant, cohort, route và dependency nào; phần nào chưa?
- **Mẫu số:** Có numerator/denominator, traffic và baseline để đọc threshold?
- **Dữ liệu:** Có nguy cơ mất/trùng/sai giao dịch hoặc rò rỉ bảo mật cần escalation tức thời?
- **Lan truyền:** Có dấu hiệu cascade, mất dự phòng hoặc nhiều service cùng ảnh hưởng?
- **Phối hợp:** Có cần IC và nhiều owner để xử lý an toàn, tránh hành động mâu thuẫn?
- **Ngưỡng:** Hard/soft trigger nào theo policy hiện hành? Nếu chưa đủ số liệu, có provisional path?
- **Thẩm quyền:** Người có quyền chốt là ai, đường backup/escalation khi không phản hồi?
- **Chứng cứ:** Cần ghi alert/source/query/UTC, confidence và unknowns gì?
- **Kích hoạt:** Đã có Incident ID, IC, Technical Lead, Scribe, Comms, Verification Owner?
- **Truyền thông:** Có mốc cập nhật và thông tin đủ đúng, không bịa ETA/root cause?
- **An toàn:** Mitigation có đánh giá dữ liệu, privacy, quyền và rollback/failover preconditions?
- **Review:** Lúc nào và theo dữ kiện nào sẽ nâng/hạ severity hoặc major mode?
- **Hạ cấp:** Recovery có chứng minh end-to-end, traffic nguồn/đích, backlog và rủi ro còn lại?
- **Hậu kiểm:** Decision history, unknowns, owner, evidence và runbook improvement đã được bàn giao?

**Ghi nhớ:** *Sự cố nghiêm trọng* không có nghĩa “phải biết nguyên nhân chính xác” hay “cứ một alert đỏ thì mở war room”. Chế độ ứng phó nghiêm trọng được kích hoạt khi **tác động đã xác nhận hoặc rủi ro có căn cứ** đạt tiêu chí tổ chức, hoặc khi việc phối hợp khẩn là cần thiết để giảm tác động an toàn. Quyết định tốt dùng SLI cùng tín hiệu người dùng, scope, confidence và thẩm quyền; kích hoạt kịp thời, đánh giá lại theo bằng chứng, không làm mất quyền/kiểm soát an toàn và chỉ hạ cấp sau khi trạng thái phục hồi đã được kiểm chứng. Đó là nền tảng để Incident Command phối hợp hiệu quả, truyền thông rõ ràng, postmortem không đổ lỗi và cải tiến runbook/diễn tập liên tục.


