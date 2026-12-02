# Ưu tiên giữa nhiều dịch vụ và hành trình nghiệp vụ cùng bị ảnh hưởng

Một chiến dịch bán hàng đang diễn ra thì người dùng bắt đầu gặp lỗi đăng nhập, một số lượt thanh toán bị timeout và hệ thống gửi email xác nhận chậm. Cùng thời điểm, nhóm dữ liệu phát hiện hàng đợi đối soát giao dịch tăng nhanh; một kỹ sư nghi có giao dịch được thử lại nhiều lần. Bốn dịch vụ đều hiển thị cảnh báo đỏ. Nhóm Identity muốn xử lý đăng nhập trước; nhóm Checkout muốn chuyển tuyến payment provider; nhóm Messaging muốn tăng số worker; đội Business yêu cầu khôi phục đặt hàng ngay vì thời điểm bán hàng sắp hết.

Nếu chỉ xếp thứ tự theo **số lượng cảnh báo** hoặc **service có tên “quan trọng”**, nhóm có thể dồn toàn bộ nhân lực vào một màn hình sai và bỏ qua nguy cơ dữ liệu không thể đảo ngược. Nếu chỉ so **doanh thu tức thời**, tổ chức có thể ưu tiên tăng số đơn hàng trong khi một lỗi idempotency vẫn có nguy cơ trừ tiền hai lần. Nếu cố “sửa tất cả cùng lúc”, thay đổi trên shared dependency có thể khiến một luồng cải thiện còn luồng khác suy giảm.

Câu hỏi điều phối là: **hành động nào sẽ giảm được tác động tổng thể lớn nhất mà vẫn bảo vệ sự an toàn của người dùng, dữ liệu và các dịch vụ còn hoạt động?** Đó là bài toán ưu tiên giữa *nhiều dịch vụ và nhiều hành trình nghiệp vụ*, chứ không phải cuộc thi xem đội nào có dashboard đỏ nhất.

Bài học thuộc chương **Sự cố nghiêm trọng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Ở đây, trọng tâm là **đánh giá đồng thời nhiều hành trình bị ảnh hưởng, chọn thứ tự và cách phân bổ nguồn lực có căn cứ, giải quyết xung đột giữa các đội và đánh giá lại ưu tiên khi có thông tin mới**.

> **Nguyên tắc:** Ưu tiên không phải bảng xếp hạng vĩnh viễn của các service. Đó là **quyết định theo thời điểm** dựa trên mức tác động đã biết, rủi ro có căn cứ, độ nhạy thời gian, phụ thuộc giữa hành trình, nguồn lực và tính an toàn của phương án. Những rủi ro nghiêm trọng về dữ liệu, bảo mật hoặc hậu quả khó đảo ngược có thể đòi hỏi chặn/kiểm soát ngay, kể cả khi service đó chưa có nhiều 5xx.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **service health**, **journey success**, **severity của incident**, **mức ưu tiên công việc**, **mức rủi ro** và **thứ tự thay đổi production**.
2. Vẽ mối liên hệ giữa các hành trình nghiệp vụ với dịch vụ, dependency và tài nguyên chung để thấy ảnh hưởng lan truyền hoặc nguyên nhân chung.
3. Đánh giá đa chiều về người dùng bị ảnh hưởng, tính trọng yếu của hành trình, dữ liệu, an toàn, độ rộng, tốc độ lan, thời điểm kinh doanh và khả năng phục hồi.
4. Ưu tiên các hành động chặn hậu quả không thể đảo ngược trước khi tối ưu các chỉ số dễ thấy trên dashboard.
5. Phân tích các tín hiệu kỹ thuật và nghiệp vụ có **mẫu số, phạm vi và thời điểm rõ**, không suy từ số request lỗi thành số khách hàng hoặc giao dịch không thành công.
6. Dùng một *impact and priority board* để trình bày các lựa chọn, sự phụ thuộc, người chịu trách nhiệm, điều kiện an toàn, tác động dự kiến và mốc đánh giá lại.
7. Phân bổ kỹ sư, quyền thay đổi, hạn mức tài nguyên và luồng truyền thông khi nhiều nhóm cùng tranh nguồn lực.
8. Ra quyết định giữa sửa shared dependency và giảm thiểu riêng từng hành trình; kiểm soát thay đổi chồng chéo và *blast radius*.
9. Thiết kế cơ chế đánh giá lại ưu tiên sau rollback, failover, tăng tải hoặc có evidence mới.
10. Vận dụng vào kịch bản đa dịch vụ với login, checkout, order, notification và settlement; thực hiện bài tập, checklist và runbook.

## 2. Vì sao “nhiều service cùng đỏ” là một bài toán khác?

Một dịch vụ kỹ thuật thường chỉ đại diện **một mắt xích** trong hành trình mà người dùng thực hiện. Một hành trình có thể đi qua nhiều dịch vụ; một dịch vụ cũng có thể phục vụ nhiều hành trình. Do đó, số lượng alert **không bằng** số người dùng bị ảnh hưởng, và độ nghiêm trọng riêng của một service không đủ quyết định thứ tự ứng phó.

Ví dụ:

| Service hoặc thành phần | Metric quan sát | Hành trình liên quan | Ngộ nhận dễ xảy ra |
| --- | --- | --- | --- |
| `identity-api` | 30% yêu cầu `/login` lỗi | Đăng nhập, checkout của người chưa có session, Support portal | “Identity chỉ ảnh hưởng login” |
| `checkout-api` | 18% `/checkout` timeout | Đặt hàng và thanh toán | “Checkout phải là root cause vì tỷ lệ 5xx cao” |
| `payment-gateway` | p99 latency tăng | Thanh toán, hoàn tiền, lưu payment method | “Provider chậm thì đổi tuyến ngay, không cần đánh giá idempotency” |
| `order-service` | Queue xử lý đơn backlog tăng | Tạo đơn, cập nhật trạng thái đơn, xử lý hoàn hàng | “Nếu HTTP 200 thì mọi đơn đã được xử lý” |
| `notification-worker` | Hàng đợi email tồn 20 phút | Xác nhận đơn, mật khẩu một lần, cảnh báo bảo mật | “Notification luôn là việc thấp vì không tạo doanh thu trực tiếp” |
| `settlement-job` | Reconciliation chưa hoàn tất | Tính đúng tiền, hoàn trả, sổ cái | “Không có alert 5xx nên không cấp bách” |

Một lỗi `identity-api` có thể làm cả login và checkout của người dùng mới thất bại. Nhưng nếu `notification-worker` gửi OTP để đăng nhập, chậm OTP có thể khiến chính hành trình login bị chặn dù lỗi HTTP nằm ở service khác. **Độ ưu tiên phải được đánh giá theo hậu quả ở hành trình, không theo tên service.**

### 2.1. Các tình huống nhiều service cùng ảnh hưởng

- **Một shared dependency lỗi:** Identity, DNS, DB primary, message broker, network edge hoặc cloud control plane gây triệu chứng ở nhiều service.
- **Một vấn đề lan truyền:** retry storm từ Checkout làm saturation DB, khiến Order và Support cũng chậm.
- **Nhiều lỗi độc lập trùng thời điểm:** Payment provider chậm và email worker hết quota, không nhất thiết có root cause chung.
- **Tác động thứ cấp từ mitigation:** chuyển traffic sang region dự phòng làm queue và database ở region đích quá tải.
- **Thiếu telemetry chung:** các dashboard đỏ vì collector mất dữ liệu hoặc labels sai; ảnh hưởng người dùng thực chưa được xác minh.
- **Nhiều hành trình chia sẻ service nhưng khác mức trọng yếu:** notification chậm không nhất thiết nghiêm trọng, trừ khi thông báo đó mang OTP/ cảnh báo an toàn tức thời.

Vì vậy, IC và Technical Lead (TL) cần **một bức tranh chéo hành trình–dịch vụ–nguồn lực**, chứ không chỉ nhóm các alert theo hostname.

## 3. Những khái niệm cần tách trước khi xếp thứ tự

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Service health** | Hệ thống kỹ thuật này có hoạt động trong phạm vi đo không? | `checkout-api` 5xx = 18% trên 2.000 requests/5 phút |
| **Business journey success** | Người dùng có đạt được kết quả họ cần không? | Tỷ lệ đơn được xác nhận và thanh toán thành công giảm |
| **Incident severity** | Tác động/rủi ro của toàn sự cố ở mức nào theo policy? | SEV-1 theo ma trận nội bộ giả định |
| **Workstream/task priority** | Cần điều tra/xử lý việc nào trước để hỗ trợ quyết định? | P0 xác minh khả năng ghi trùng; P1 điều tra timeout |
| **Change sequence** | Thay đổi production nào trước, sau hoặc phải giữ lại? | Chặn retry có điều kiện rồi mới chuyển provider |
| **Business criticality** | Hành trình có vai trò quan trọng theo ngữ cảnh nào? | Checkout trong đợt bán hàng; login trong giờ người dùng trở lại |
| **Blast radius** | Một lỗi/thao tác có thể ảnh hưởng bao rộng? | Thay route ở edge có thể ảnh hưởng mọi giao dịch |
| **Reversibility** | Hậu quả của hành động/lỗi có đảo ngược dễ, an toàn không? | Tắt feature flag thường dễ đảo hơn rollback schema có dữ liệu mới |
| **Confidence** | Kết luận dựa trên nguồn nào, phủ bao nhiêu? | 300/400 request có runtime version labels |
| **Root cause** | Cơ chế và điều kiện góp phần gây lỗi là gì? | Chưa kết luận khi mới thấy timeout tương quan rollout |

**Severity toàn incident không phải thứ hạng của từng service.** Có thể khai báo một major incident SEV-1 vì hành trình thanh toán gián đoạn, nhưng bên trong có luồng P0 về data integrity, luồng P1 khôi phục checkout và luồng P2 tìm nguyên nhân notification delay. Một hành động P0 không nhất thiết tương đương incident SEV-0.

**Thứ tự điều tra không luôn là thứ tự triển khai thay đổi.** SRE có thể đồng thời đo login và checkout, nhưng chỉ cho phép một thay đổi lớn trên shared identity dependency tại một thời điểm để đủ khả năng đánh giá tác động.

### 3.1. Rủi ro lớn nhất không nhất thiết là dashboard xấu nhất

Một batch settlement vẫn đang chạy với mức 5xx bằng 0 nhưng có dấu hiệu double settlement; đây có thể là rủi ro tài chính và tính toàn vẹn **cao hơn** một lỗi email xác nhận có thể phát lại sau. Khi tồn tại hậu quả khó đảo ngược, cần **hành động kiểm soát/giảm nguy cơ theo quyền**, không mặc định cố tăng throughput để dashboard xanh trước.

Ngược lại, nếu email worker đang gửi mã xác thực hoặc cảnh báo bảo mật thiết yếu, trì hoãn email có thể ngăn người dùng truy cập hoặc làm tăng nguy cơ an toàn; khi đó mức ưu tiên khác hoàn toàn email marketing. **Cùng tên service, độ ưu tiên thay đổi theo loại message và hành trình.**

## 4. Vẽ bản đồ hành trình nghiệp vụ và phụ thuộc

Một **journey–service dependency map** giúp nhận diện service nào ảnh hưởng nhiều hành trình và nguy cơ khi thay đổi shared dependency. Có thể dùng đồ thị hiện có, service catalog hoặc một sơ đồ vẽ nhanh trong incident; không cần hoàn thiện CMDB trước khi ra quyết định khẩn.

### 4.1. Ví dụ sơ đồ luồng

~~~mermaid
flowchart LR
    U["Người dùng"] --> L["Hành trình đăng nhập"]
    U --> C["Hành trình checkout"]
    U --> R["Theo dõi đơn hàng"]
    U --> P["Khôi phục mật khẩu"]
    L --> ID["Identity API"]
    C --> ID
    C --> CO["Checkout API"]
    CO --> ORD["Order Service"]
    CO --> PG["Payment Gateway"]
    ORD --> MQ["Message Broker"]
    MQ --> NOTI["Notification Worker"]
    NOTI --> P
    P --> ID
    PG --> DB["Transaction Ledger"]
    ORD --> DB
    ID --> CACHE["Shared Cache"]
    CO --> CACHE
~~~

Đây chỉ là **kiến trúc minh họa**. Mũi tên diễn đạt sự phụ thuộc trực tiếp hoặc gián tiếp, không nhất thiết là một lời gọi đồng bộ hay thứ tự chính xác trong mọi hệ thống. Một sản phẩm thực có thể tách đăng nhập khỏi checkout cho người đã có session, có fallback OTP khác hoặc các service không dùng chung cache.

### 4.2. Bảng chuyển từ service sang hành trình

| Hành trình | Những service cần để thành công | Biện pháp thay thế/fallback | Câu hỏi ưu tiên |
| --- | --- | --- | --- |
| **Đăng nhập người mới** | Identity, session storage, có thể OTP/notification | Đăng nhập bằng phương thức khác đã được duyệt | Có thật mọi cohort đều cần OTP? Bao nhiêu người không vào được? |
| **Checkout của người đã có session** | Checkout, Order, Payment, Ledger | Degraded mode an toàn nếu nghiệp vụ cho phép | Có thể tách khỏi lỗi login? Giao dịch đang xử lý có nhất quán? |
| **Đặt hàng chưa thanh toán** | Order, inventory, checkout | Queue đơn rồi xác nhận sau nếu hợp đồng/chính sách cho phép | Có tạo đơn trùng hoặc giữ hàng sai không? |
| **Tra cứu tình trạng đơn** | Order, cache/read model | Read-only dữ liệu gần nhất có cảnh báo phù hợp | Dữ liệu cũ có gây hiểu nhầm hay quyết định sai? |
| **Email xác nhận đơn** | Broker, notification worker, email provider | Retry có kiểm soát và thông báo trong ứng dụng | Có đủ metadata để phát lại đúng một lần? |
| **Đối soát giao dịch** | Ledger, settlement processor, queue | Tạm ngừng ghi nguy hiểm theo quyền, xử lý tồn theo batch | Có khả năng sai tiền/mất dữ liệu không? |

Trước khi ưu tiên “sửa một service”, hãy hỏi **service đó nằm trong bao nhiêu đường hành trình đang bị ảnh hưởng** và **biện pháp sửa nó có thể làm hỏng đường khác không**.

### 4.3. Tìm điểm nghẽn chung có *leverage* cao

Một shared dependency có *leverage* cao khi khôi phục nó có thể cải thiện nhiều journey cùng lúc:

- Khôi phục Identity giúp login, checkout mới và Support portal.
- Sửa routing edge có thể khôi phục cả checkout và order status.
- Khắc phục broker có thể giảm tồn ở notification, order processing và analytics.

Nhưng leverage không đồng nghĩa ưu tiên tuyệt đối. Sửa shared dependency có thể **blast radius rất rộng, rủi ro mất dữ liệu và thời gian thao tác dài**. Một fallback có phạm vi nhỏ có thể bảo vệ người dùng ngay trong lúc nhóm khác nghiên cứu nguyên nhân chung.

### 4.4. Mâu thuẫn giữa “sửa root dependency” và “cứu user journey”

Ví dụ, Identity đang lỗi ở một phần cohort; nhóm Platform muốn khởi động lại shared cache để giải quyết triệt để, nhưng restart có thể làm mất session của nhóm người dùng đang hoạt động. Nhóm Checkout có thể tạm cho phép session đã xác thực tiếp tục checkout qua đường an toàn được phê duyệt, giảm tác động tức thời. IC cần so sánh:

| Lựa chọn | Phạm vi lợi ích | Rủi ro | Điều kiện trước khi làm |
| --- | --- | --- | --- |
| Restart shared cache | Có thể khôi phục nhiều journey nếu đúng nguyên nhân | Mất session, tăng traffic DB, mất dấu vết volatile | Cache owner + scope + kế hoạch warm-up/rollback/verify |
| Tạm giảm phụ thuộc cache cho checkout | Cứu một journey quan trọng | Rủi ro xác thực, consistency, security policy | Identity/Security Owner duyệt fallback |
| Rollback Identity service | Khôi phục hành trình login nếu do release | Schema/session compatibility, tác động vùng khác | Deployment/Identity Owner kiểm tra |
| Chờ điều tra thêm | Giảm thao tác khi chưa hiểu | Tác động người dùng kéo dài | Hạn thời gian, owner, nguồn và rủi ro nếu chờ |

Không có một phương án tối ưu cho mọi hệ. Điều cần là **decision record nêu các giả định, người có quyền, scope và phép kiểm chứng**.

## 5. Các chiều ưu tiên: ảnh hưởng, rủi ro, thời gian và khả năng giảm thiểu

Để tránh “đội nào nói to hơn được ưu tiên”, IC có thể đánh giá từng journey và action theo các chiều nhất quán.

### 5.1. Bảng tiêu chí

| Chiều đánh giá | Câu hỏi thực tế | Bằng chứng cần tìm | Cảnh báo |
| --- | --- | --- | --- |
| **An toàn/tính toàn vẹn** | Có nguy cơ mất/trùng/sai dữ liệu, lạm dụng quyền hoặc gây hại khó khắc phục? | Ledger/reconciliation, security audit, owner assessment | Không chờ lượng request lớn nếu nguy cơ nghiêm trọng có căn cứ |
| **Mức mất chức năng** | Người dùng không làm được gì, hay chỉ chậm? | Business success, synthetic, SLI | HTTP 200 không bảo đảm giao dịch thành công |
| **Phạm vi** | Bao nhiêu người, transaction, tenant, region và nhóm trọng yếu? | Cohort metrics, unique entities theo quyền, support | Không đồng nhất request count với unique users |
| **Tốc độ lan** | Lỗi có đang tăng nhanh, cascade hoặc mất dự phòng? | Burn rate, queue growth, saturation, failover health | Chỉ số aggregate có thể che cohort xấu |
| **Nhạy thời gian** | Có deadline giao dịch, phiên hết hạn, đợt sale, nghiệp vụ không thể xử lý lại? | Business calendar, cutoffs, queue TTL | Không đưa deadline suy đoán vào decision |
| **Tính đảo ngược** | Nếu chưa làm ngay, hậu quả có thể hồi phục an toàn không? | Replay ability, backup/ledger, idempotency | “Có backup” không tự bảo đảm khôi phục toàn vẹn |
| **Leverage phụ thuộc** | Một biện pháp giúp nhiều hành trình hay chỉ một nhánh? | Journey map, topology, traffic | Rủi ro blast radius của thay đổi chung |
| **Hiệu quả/khả thi** | Có phương án giảm tác động nhanh, có điều kiện an toàn và owner không? | Runbook, access, approvals, telemetry | Phương án dễ làm không mặc định có tác dụng |
| **Nguồn lực** | Có bao nhiêu lead, capacity, quota, region dự phòng? | Rota, quota, load estimates, vendor limits | Chuyển tải có thể quá tải vùng khác |
| **Tin cậy dữ liệu** | Điều nào là fact, hypothesis hay unknown? | E IDs, query, UTC, scope, sample | Không kết luận nhân quả từ tương quan |
| **Trách nhiệm cam kết** | SLA/hợp đồng, nhóm người dùng có yêu cầu đặc thù? | Business/Legal/Support owner theo quyền | Không đánh đổi an toàn nhóm khác chỉ vì tiếng nói lớn |

Các tiêu chí có thể cùng áp dụng nhưng **không nhất thiết cộng thành một điểm duy nhất**. Đặc biệt, dữ liệu, an toàn và yêu cầu pháp lý/hợp đồng có thể là **điều kiện bắt buộc** thay vì biến số có thể bù bằng doanh thu.

### 5.2. Mô hình “safety gates → journey impact → options”

Một quy trình ưu tiên hữu ích có ba lớp:

1. **Safety gates:** xác định nguy cơ không thể bỏ qua (mất tiền/giao dịch sai, dữ liệu, security/privacy, an toàn người dùng hoặc pháp lý theo chính sách). Nếu có rủi ro có căn cứ, lập owner và hành động kiểm soát trước khi cho phép thay đổi làm nguy cơ tăng.
2. **Journey impact:** xem hành trình nào hiện bị chặn mạnh nhất, phạm vi và độ nhạy thời gian, đặc biệt những luồng mà người dùng không có phương án thay thế.
3. **Action options:** so phương án trong điều kiện nguồn lực và quyền thực tế: mục tiêu, lợi ích, blast radius, thời gian, reversibility, dependencies và xác minh.

Thứ tự này **không có nghĩa mọi thao tác đều phải đợi hoàn thành toàn bộ điều tra dữ liệu**. Có thể chạy giảm thiểu an toàn song song với đối soát. Nhưng không được tăng retry rate bừa bãi khi rủi ro double settlement chưa được quản lý.

### 5.3. Hard gate và tiêu chí mềm khác nhau

**Hard gate** trong bài là điều kiện an toàn mà hành động không được bỏ qua nếu policy và risk owner yêu cầu:

- Có owner đánh giá idempotency trước khi chuyển provider cho giao dịch đang chạy.
- Không rollback schema/data khi chưa kiểm tra compatibility và đường phục hồi.
- Không gửi raw token/PII vào war room; security access theo quy trình.
- Không tăng throughput của một luồng đang nghi gây ghi sai dữ liệu khi chưa có kiểm soát rủi ro.
- Không chuyển toàn bộ traffic sang region mà chưa xác minh capacity và giới hạn dữ liệu liên quan.

**Tiêu chí mềm** có thể dùng để so sánh và tái ưu tiên: tần suất lỗi, lượng khách hàng, thời gian khôi phục ước lượng có cơ sở, deadline nghiệp vụ, số người trực và mức thuận tiện triển khai. Các tổ chức có thể quyết định khác nhau; mọi tiêu chí phải gắn với chính sách và dịch vụ cụ thể.

### 5.4. Đừng cho một điểm tổng hợp che một rủi ro không thể bù

Một bảng chấm 1–5 về “impact, confidence, ease” có thể giúp trao đổi, nhưng **không phù hợp để tự động chọn hành động** nếu cho phép 5 điểm doanh thu bù 1 điểm nguy cơ mất dữ liệu. Khi dùng scoring, phải:

- Ghi rõ mục đích (sắp xếp thảo luận, không thay approval).
- Có hard gates và veto/safety escalation đúng thẩm quyền.
- Hiển thị từng chiều và mức bất định, không chỉ tổng điểm.
- Cập nhật khi có evidence mới; không lưu điểm như sự thật bất biến.
- Ghi các trade-off đã được IC/Business/Data/Security Owner chấp nhận.
- Kiểm tra tính công bằng với nhóm người dùng nhỏ nhưng chịu hậu quả lớn.

**Không có một công thức chung** cho tất cả dịch vụ: chính sách ưu tiên phải dựa trên hậu quả thực tế và cam kết từng tổ chức.

## 6. Đo tác động khi nhiều hành trình cùng thất bại

### 6.1. Đo theo hành trình trước khi tổng hợp

Một dashboard nên phân biệt **technical SLI** và **business journey outcome**:

| Hành trình | Tín hiệu trải nghiệm | Tín hiệu kỹ thuật hỗ trợ | Phạm vi cần ghi |
| --- | --- | --- | --- |
| Đăng nhập | Login attempts thành công; session tạo/refresh | Identity 5xx, token issue latency | Region, phương thức xác thực, cohort |
| Checkout | Orders được xác nhận và thanh toán hợp lệ | 5xx, p95, gateway latency | Route, payment method, tenant, region |
| Tạo đơn | Orders created đúng số, không duplicate | Order API errors, queue age | Channel, inventory, transaction window |
| Email xác nhận | Thông báo quan trọng delivered/accepted | Queue lag, provider failures | Loại thông báo, TTL và mức ưu tiên |
| Đối soát | Sổ cái nhất quán, pending có owner | Settlement jobs, mismatch count | Batch/cutoff, phạm vi tài khoản đúng quyền |

Khi cùng một transaction đi qua nhiều dịch vụ, cần **tránh đếm trùng ảnh hưởng**. Ví dụ, 100 lượt checkout thất bại có thể tạo 100 log lỗi Checkout và 100 log timeout Payment; đó không phải mặc định là 200 giao dịch thất bại. Cần dùng transaction/session/journey IDs có phân quyền phù hợp để đối chiếu.

### 6.2. Tỷ lệ lỗi không đủ khi mẫu số biến đổi

Giả sử trước mitigation `checkout-api` nhận 1.000 request/phút, lỗi 20% (200 lỗi/phút). Sau chuyển tuyến, chỉ còn 100 request/phút vào service nguồn và tỷ lệ lỗi giảm xuống 2% (2 lỗi/phút). Đây là **cải thiện ở nguồn**, nhưng chưa chứng minh 900 request/phút còn lại thành công. Cần biết traffic chuyển tới đâu, nó được phục vụ thành công hay bị drop.

Tương tự:

- Email queue không tăng nữa có thể do producer ngừng gửi, không phải worker hồi phục.
- Login attempts giảm có thể do người dùng bỏ cuộc, không phải hệ ổn.
- SLO của một service xanh có thể do error budget chỉ đo các request thực sự đến backend, bỏ qua lỗi ở edge.
- “Không thấy double charge” không có nghĩa không xảy ra nếu ledger reconciliation chưa chạy hoặc dữ liệu sampled.

### 6.3. Phân biệt số request, số lượt giao dịch và số người

| Đại lượng | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| HTTP requests | Số request trong query/filter và cửa sổ | Gọi là số khách hàng |
| Journey attempts | Lần người dùng thử hoàn tất hành trình | Đồng nhất với số giao dịch cuối cùng |
| Unique sessions/users | Thực thể phân biệt theo phương pháp định danh | Không xét quyền/PII và người dùng nhiều thiết bị |
| Payment transactions | Transaction IDs/idempotency keys và outcome | Đếm retry requests thành giao dịch mới |
| Orders | Đơn hàng thật trong source of record | Đồng nhất order API 200 với thanh toán hợp lệ |
| Notifications | Message IDs và delivery/acceptance state | Cho rằng email provider nhận là người dùng đã thấy |

Đối với dữ liệu người dùng, use-case đối soát cần phương pháp và quyền phù hợp. Trong incident doc chung, nên ghi **số tổng hợp, phạm vi, kỹ thuật lọc và Evidence IDs**, không sao chép danh sách PII/credential.

### 6.4. SLO/error budget có vai trò gì?

SLO burn rate cho biết độ suy giảm của một chỉ báo trong các cửa sổ, hữu ích để xác định **độ khẩn cấp** và dự báo tác động nếu tiếp tục. Nhưng không dùng một burn rate để so doanh thu, rủi ro dữ liệu và tính công bằng một cách cơ học. Hai service có SLO khác nhau, error budgets khác nhau; một chỉ số burn cao có thể chỉ phản ánh một tập request nhỏ.

Nếu có SLO theo user journey, ưu tiên đối chiếu vì nó gần tác động hơn. Nếu chưa có, sử dụng business outcomes, synthetic, ticket và technical SLIs hiện có, ghi rõ khoảng trống telemetry như một follow-up cho postmortem.

### 6.5. Cửa sổ UTC và độ trễ tín hiệu

Số liệu từ hệ thanh toán có thể đến muộn do batch settlement; Support ticket có độ trễ báo cáo; metric được gom theo bucket; provider status có thể công bố sau thực tế. Mỗi chỉ số cần:

- Tên chỉ báo và nguồn.
- Query/filter và định nghĩa tử số/mẫu số.
- Khoảng UTC và thời điểm xuất báo cáo.
- Region/route/cohort/version.
- Độ bao phủ/sampling/ingestion lag.
- Giới hạn của phép đo và câu hỏi còn chưa biết.

Một giá trị cũ không nên tiếp tục quyết định ưu tiên nếu **tình hình thay đổi hoặc nguồn không còn đáng tin**.

## 7. Tạo *Impact & Priority Board* để toàn đội cùng nhìn

Scribe/Business Lead có thể giữ một bảng tóm tắt theo hành trình, song song với bảng action. Tránh trộn một board thành quá nhiều chi tiết; **mỗi dòng phải giúp IC biết việc nào cần quyết định**.

### 7.1. Board mẫu

| Journey / ID | Scope và tác động | Rủi ro chính | Ưu tiên hiện tại | Owner | Đề xuất / trở ngại | Review |
| --- | --- | --- | --- | --- | --- | --- |
| **J1 Login** | 35% login attempts lỗi ở sg, còn thiếu EU | Khách không vào được; shared identity | P1 cao, cần xác minh cohort | Identity Lead | P01 rollback flag, kiểm tra session safety | 10:18Z |
| **J2 Checkout** | 22% attempts không hoàn tất ở sg | Doanh thu và retry, có thể liên quan J1 | P1 cao, song song identity | Checkout Lead | P02 route fallback, cần Payments owner | 10:18Z |
| **J3 Settlement** | Chưa xác định double charge; queue retry tăng | Tính toàn vẹn giao dịch, hậu quả khó đảo | **P0 safety investigation/containment** | Payments/Data Lead | Đối soát và đặt guard theo policy | 10:13Z |
| **J4 Order status** | Một số trạng thái đến chậm | Người dùng nhìn trạng thái cũ | P2 nếu không có hại dữ liệu | Order Lead | Read-only tracking, update Support | 10:30Z |
| **J5 Email confirmation** | Queue lag 20 phút, chưa phân loại message | Có thể gồm email thiết yếu | P1 nếu OTP/security; P2 nếu chỉ xác nhận thường | Messaging Lead | Phân loại queue theo message class/TTL | 10:23Z |

Dữ liệu và mức ưu tiên trong bảng **giả định**. “P0” của J3 không tự đồng nghĩa shutdown toàn bộ settlement: hành động phải do Data/Business Owner đánh giá, có thể là dừng một worker có vấn đề, hạn chế retry hoặc giám sát có điều kiện theo runbook.

### 7.2. Thêm confidence và tác động dự kiến

Một board hữu ích có thể mở rộng những cột:

- `impact_confidence`: CONFIRMED/PARTIAL/REPORTED/UNKNOWN.
- `trend`: WORSENING/STABLE/IMPROVING/UNVERIFIED.
- `hard_gate`: dữ liệu, bảo mật, approval trước khi production change.
- `resource_conflict`: cùng một SRE, cùng hạn mức region/provider, cùng DB.
- `option_eta_confidence`: mức tin cậy về *thời gian thao tác* nếu có, không hứa recovery ETA.
- `expected_user_benefit`: hành trình/cohort nào có thể được cải thiện.
- `next_decision_at_utc`: mốc IC cần chốt hoặc rà lại.

Board nên được **đánh dấu lúc cập nhật**. Một bảng 30 phút tuổi có thể gây hại hơn là tạm ghi UNKNOWN khi người dùng đang chịu ảnh hưởng nhanh.

### 7.3. Những dòng cần escalation ngay

Nếu WS-DATA phát hiện có căn cứ double settlement đang tiếp tục, IC không đợi kỳ review tiếp của J3; **rủi ro dữ liệu được nâng ngay** qua luồng thích hợp. Nếu login bắt đầu phục hồi trong khi checkout suy giảm ở vùng khác, thứ tự ưu tiên cần được tính lại; không giữ J1 mãi vị trí đầu chỉ vì nó được khai báo trước.

### 7.4. Không coi board là công cụ phê duyệt tự động

Một dòng `P0` hoặc `APPROVED` trong bảng là **hồ sơ trạng thái**, không tự cấp quyền IAM, không thay change control và không cho phép người thực hiện vượt Data/Security approver. Khi action có tác động chéo, cần bản ghi D/A với decision owner và prerequisite evidence.

## 8. Ưu tiên khôi phục shared dependency hay giảm thiểu từng service?

Một major incident đa dịch vụ thường có hai hướng xử lý song song:

1. **Chặn lan truyền và ổn định nền chung:** bảo vệ DB, broker, identity, network, shared provider.
2. **Cứu những hành trình trọng yếu theo cách an toàn:** failover có giới hạn, degraded mode, queue buffering, feature-flag rollback, traffic shift có điều kiện.

Điểm quan trọng là **phân biệt hành động ngăn hại với hành động khôi phục năng lực**.

### 8.1. Ví dụ retry storm từ Checkout sang Database

Checkout gặp timeout, khách hàng/ứng dụng retry. Số connections vào DB tăng, làm Order và Support chậm. Hai nhóm đề xuất:

- Checkout Lead: tăng retry attempts để “giúp checkout thành công”.
- DB Lead: tăng connection pool toàn hệ.
- Reliability Lead: giảm retry amplification theo runbook, giới hạn concurrency và bảo vệ DB.
- Business Lead: nếu quá rủi ro, tạm giữ giao dịch dưới trạng thái rõ ràng thay vì ghi lặp.

Nếu chưa biết idempotency và DB saturation, **tăng retries và pool có thể khuếch đại cascade**. Một lựa chọn thường cần ưu tiên là **ngăn hành vi làm suy giảm shared dependency**, nhưng cách làm (backoff, circuit breaker, load shedding, queueing) phải theo design/runbook thực và có owner phê duyệt.

### 8.2. Không sửa một service bằng cách âm thầm chuyển tác động sang service khác

| Biện pháp | Giúp gì | Có thể gây gì ở nơi khác? | Phép kiểm tra bắt buộc |
| --- | --- | --- | --- |
| Chuyển Checkout sang provider Q | Giảm timeout provider P | Capacity Q, phí, idempotency, giới hạn địa bàn | Actual split, success, duplicate risk, queue |
| Failover Identity sang region khác | Khôi phục login | Database/session replication lag, region overload | Login success, session correctness, region RPS |
| Mở rộng worker thông báo | Giảm backlog | Rate limit provider, DB load, gửi trùng | Message IDs, delivered outcomes, provider quota |
| Tăng DB connections | Giảm chờ nếu pool quá hẹp | Exhaust server connections, ảnh hưởng service khác | DB utilization, error, lock/queue |
| Tắt một feature mới | Giảm một đường code có rủi ro | Mất chức năng hoặc thay flow nghiệp vụ | Effective variant, downstream outcomes |
| Chế độ read-only | Bảo vệ tính toàn vẹn khi write nguy hiểm | Tạm khóa một số hành trình | Định nghĩa fallback, user message, dữ liệu |
| Dừng settlement job theo quyền | Chặn nhân rộng dữ liệu sai | Chậm đối soát/thu hồi tiền | Risk owner, backlog, replay plan an toàn |

Một phương án có thể phù hợp khi **rủi ro thấp hơn hậu quả đang diễn ra**; không mặc định “phương án dễ làm nhất” là ưu tiên cao nhất.

### 8.3. Sơ đồ lựa chọn dựa trên rủi ro

~~~mermaid
flowchart TD
    A["Nhiều journey/service đang suy giảm"] --> B["Vẽ shared dependency và tác động người dùng"]
    B --> C{"Có nguy cơ mất/sai dữ liệu, security hoặc hậu quả khó đảo?"}
    C -- "Có" --> D["Owner chuyên trách đánh giá containment/safety gate ngay"]
    C -- "Không/đã kiểm soát" --> E["So sánh tác động, thời gian, leverage và khả thi"]
    D --> E
    E --> F{"Có biện pháp shared dependency an toàn, leverage cao?"}
    F -- "Có" --> G["Đề xuất thay đổi scoped + phê duyệt + verification đa journey"]
    F -- "Chưa rõ" --> H["Cứu critical journey bằng fallback/degraded mode có giới hạn"]
    G --> I["Đo lại toàn bộ journey, traffic và backlog"]
    H --> I
    I --> J{"Rủi ro còn lớn hoặc tác động lan?"}
    J -- "Có" --> B
    J -- "Không" --> K["Handoff, monitoring, de-escalation theo policy"]
~~~

Sơ đồ chỉ là logic thảo luận. **Đánh giá rủi ro dữ liệu không cho phép tạm hoãn tất cả hành động an toàn cứu người dùng**; các bước có thể song song khi người chịu trách nhiệm và thẩm quyền rõ.

## 9. Chọn thứ tự hành động khi có dependency và nhiều nhóm tranh nhân lực

Một thứ tự hợp lý thường phải xét **prerequisites, nguy cơ thay đổi đồng thời và lượng nguồn lực**. Nếu WS-IDENTITY cần cùng Platform SRE với WS-CHECKOUT, IC nên hỏi hành động nào giảm ảnh hưởng nhiều hành trình hơn, hành động nào có thể giao người khác, và liệu một biện pháp phải chạy trước để hành động sau an toàn.

### 9.1. Từ priority board sang action sequence

| Bước | Mục tiêu | Công việc có thể chạy song song | Hành động cần phối hợp |
| --- | --- | --- | --- |
| **0. Điều phối/an toàn** | Có IC, timeline, P0 risks và quyền | Query read-only, phân đoạn impact, hỗ trợ người dùng | Containment/data integrity nếu có nguy cơ lớn |
| **1. Chặn khuếch đại** | Tránh retries/saturation làm hại thêm | Đo DB/queue, kiểm tra version/flag | Chốt limit/circuit breaker/throttle theo quyền |
| **2. Phục hồi đường trọng yếu** | Cải thiện user journey có impact lớn | Nhánh Identity/App/Network điều tra | Một change chính trên shared resource, có stop rule |
| **3. Xác nhận các tác động phụ** | Biết luồng nào phục hồi, luồng nào còn lỗi | Synthetic, business reconciliation, Support feedback | Mở rộng phạm vi khi đạt điều kiện |
| **4. Xử lý backlog và thứ yếu** | Giảm delay, xử lý giao dịch tồn | Notification worker, read model repair | Không đẩy tải vượt quota hệ đang phục hồi |
| **5. Hậu kiểm/cleanup** | Trả hệ về trạng thái bền vững | Phân tích root cause, runbook, telemetry | Change dài hạn qua policy bình thường |

Đây **không phải chuỗi bắt buộc mọi hệ**, vì một service có thể cần khôi phục danh tính trước khi thanh toán hoạt động; hoặc safety gate buộc dừng một batch ngay trước các bước khác. Mỗi giai đoạn chỉ cung cấp câu hỏi giúp IC chọn lựa.

### 9.2. Hành động có phụ thuộc trước–sau

Một ví dụ:

- P01: tăng worker notification, **chỉ** sau khi DB/queue bảo đảm không bị quá tải.
- P02: chuyển payment traffic, **chỉ** sau khi capacity provider Q và idempotency được duyệt.
- P03: rollback Checkout, **chỉ** sau khi schema/version compatibility được xác minh.
- P04: failover Identity, **chỉ** sau khi session/replica consistency và security controls sẵn.

Các điều kiện phải được viết vào *dependency/action board*, không giữ trong trí nhớ của hai lead. Khi thời gian khẩn, có thể chọn biện pháp nhỏ, dễ đảo và có quyền hơn thay vì đợi một phương án quy mô lớn nhiều rủi ro.

### 9.3. Tránh đánh đồng *work in progress* với *progress*

Năm nhóm cùng “đang investigate” không chứng minh công việc tiến triển. Mỗi nhánh phải có câu hỏi, bằng chứng cần lấy, owner và thời điểm cập nhật. Khi không ra kết quả, báo blocker và chuyển nguồn lực theo ưu tiên mới, không duy trì một workstream chỉ vì đã huy động nó.

### 9.4. Trạng thái action để không chạy thay đổi chồng chéo

| Action ID | Phạm vi | Trạng thái | Owner | Prerequisite | Phép kiểm chứng |
| --- | --- | --- | --- | --- | --- |
| A01: hạn chế retry checkout | checkout/prod/sg/cohort C1 | PROPOSED | Checkout Lead | SRE/Payments đánh giá idempotency/availability | Retry RPS, success, DB load |
| A02: chuyển provider 10% | checkout/prod/sg | BLOCKED | Network Lead | Capacity Q và Payments approval | Route split, double settlement, SLI |
| A03: rollback Identity | identity/prod/sg | ON_HOLD | Identity Lead | Session compatibility, security review | Login success, token/session health |
| A04: scale notification worker | notification/prod/sg | DEFERRED | Messaging Lead | Chờ broker/DB headroom, phân loại OTP | Queue age theo message class |
| A05: đối soát transaction | payment ledger/read-only | ACTIVE | Payments Lead | Quyền data, window và nguồn hợp lệ | Đếm đúng giao dịch và pending |

IC có thể phân bổ **một người chịu trách nhiệm kỹ thuật cho mỗi action** và một verifier. Không thay `ON_HOLD` bằng `APPROVED` chỉ vì một nhóm đã đề nghị; cần quyết định có thẩm quyền và audit.


## 10. Phân bổ nguồn lực khan hiếm giữa các dịch vụ

Một tổ chức có thể có ba kỹ sư SRE trực nhưng bốn workstreams cùng cần họ. Một Database Specialist biết cách failover an toàn chỉ có một người; provider dự phòng cũng có hạn mức throughput. Vì vậy, “ưu tiên dịch vụ” phải biến thành **phân bổ con người, quyền quyết định, tài nguyên và cửa sổ thực hiện**.

### 10.1. Nhận diện nguồn lực dùng chung

| Nguồn lực | Xung đột dễ gặp | Quy tắc điều phối |
| --- | --- | --- |
| **SRE/On-call** | Identity và Checkout cùng muốn SRE đo/sửa | Giao verifier độc lập, phân task theo kỹ năng; gọi backup khi cần |
| **DB/Data Owner** | Settlement cần đối soát còn Order muốn nâng pool | Bảo vệ tính đúng dữ liệu và shared DB trước thay đổi tăng tải |
| **Network/Edge Owner** | Login và Checkout đều muốn failover | Chọn sequence, scope và giám sát vùng đích |
| **Vùng dự phòng** | Hai service đổ tải vào một region thiếu headroom | Capacity plan, staged traffic, stop conditions |
| **Payment provider quota** | Checkout retries cạnh tranh với giao dịch capture/settlement | Admission control theo policy, không tăng retries vô hạn |
| **Message broker** | OTP và confirmation messages cùng dùng queue | Phân loại message, TTL và quyền xử lý thay vì FIFO mù |
| **Thẩm quyền phê duyệt** | IC cần Data/Security/Change approvers | Escalate đúng người, không coi quyền shell là quyền quyết định |
| **Kênh cập nhật khách hàng** | Nhiều team muốn đăng thông báo khác nhau | Comms tổng hợp trạng thái theo hành trình và scope |

### 10.2. Phân bổ theo công việc không thể trì hoãn

Giả sử chỉ có hai SRE đủ quyền thao tác khẩn:

- **SRE A** được giao làm Verification Owner theo dõi cả login/checkout, giữ bằng chứng độc lập khi các đội deploy.
- **SRE B** phụ trách shared infrastructure có thể ảnh hưởng nhiều journey; service owners thực thi tác vụ riêng trong quyền của họ.
- **Payments/Data Lead** được huy động ngay để đánh giá nguy cơ transaction trùng hoặc mất trước khi mở rộng retry/routing.
- **Identity và Checkout Leads** tiếp tục investigation read-only song song, đưa proposal có scope; không phải chờ IC cho từng truy vấn.
- **Backup/Duty Manager** hỗ trợ huy động người khi cần và bảo vệ khả năng ứng phó của những service chưa bị ảnh hưởng.

Đây không phải cấu hình vĩnh viễn. Nếu có bằng chứng một hành động đang gây double settlement, IC phải **tái phân bổ ngay**, có thể tạm dừng việc tối ưu notification để bảo vệ dữ liệu.

### 10.3. Quyết định hoãn phải có owner và tín hiệu gọi lại

Một ví dụ tốt:

> “WS-NOTIFICATION tạm chưa thực hiện scale worker vì WS-DATA đang kiểm soát rủi ro ledger và broker có dấu hiệu saturation. Messaging Lead tiếp tục theo dõi queue age theo loại message; nếu OTP hoặc thông báo bảo mật vượt TTL, báo IC ngay. Review lại tại 10:30 UTC. Chưa xác nhận nguyên nhân delay.”

Không nói “Email không quan trọng” chung chung; **OTP chậm có thể trực tiếp làm login thất bại**, trong khi email quảng cáo có thể chờ. Nếu phải hoãn, ghi hậu quả có thể xảy ra, người giám sát và deadline đánh giá lại.

### 10.4. Giới hạn WIP và bảo vệ các hệ chưa bị lỗi

Khi năm workstreams cùng muốn thay production, IC có thể giới hạn số **thay đổi lớn đồng thời trên shared resource** để giữ khả năng đo nhân quả và không nhân đôi blast radius. Không nhất thiết giới hạn số phép kiểm tra read-only an toàn. Nếu phải thao tác song song vì khẩn cấp, ghi lý do, owner, timing, scope và chấp nhận giới hạn trong việc quy kết hiệu quả từng thay đổi.

## 11. Xử lý yêu cầu ưu tiên mâu thuẫn giữa Service Owner và Business Owner

Identity Lead muốn rollback ngay vì login lỗi. Checkout Lead muốn chuyển provider vì đang mất đơn. Data Owner yêu cầu đánh giá idempotency trước mọi hành động tăng throughput. Security Lead có thể cần revoke token nhưng lo làm hỏng login nếu đồng bộ cấu hình không kịp.

**Đây là xung đột về thứ tự, rủi ro và quyền quyết định**, không phải cuộc bình chọn xem team nào “đúng”.

### 11.1. Vai trò và thẩm quyền

| Vai trò | Trách nhiệm ưu tiên |
| --- | --- |
| **Incident Commander** | Giữ bức tranh đa journey, điều phối thứ tự, owner, nguồn lực, review và mốc thông báo |
| **Technical Lead** | So sánh options/constraints, dependency, tính khả thi, rollback và verification |
| **Business/Journey Owner** | Xác định giá trị/tác động nghiệp vụ, deadline và tính chấp nhận của degraded mode |
| **Service/Platform Owner** | Xác minh rủi ro kỹ thuật và thực thi trong quyền đối với service mình |
| **Payments/Data Owner** | Điều kiện toàn vẹn giao dịch, reconciliation và safety gate |
| **Security/Privacy Lead** | Những yêu cầu bảo mật/riêng tư có quyền chuyên biệt và điều phối availability |
| **Verification Owner** | Đo phục hồi ở hành trình thực, không chỉ healthcheck/deploy job |
| **Scribe/Communications** | Ghi lý do quyết định và thông tin đã phê duyệt theo đối tượng |

IC **không tự thay thế** quyền phê duyệt Data, Security, Business, Change hoặc quyền truy cập IAM. Khi một action chạm tài nguyên nhiều team, IC giúp huy động đúng approvers và chốt trình tự trong phạm vi quyền.

### 11.2. Quy trình giải quyết mâu thuẫn

1. **Gọi tên xung đột cụ thể:** cùng người trực, cùng DB, cùng traffic target, cùng thời gian hoặc cùng một rủi ro dữ liệu.
2. **Đòi dữ liệu đúng phạm vi:** journey outcome, numerator/denominator, UTC, cohort, nguồn và mức tin cậy.
3. **Làm rõ safety gates:** hành động nào không được thực thi trước approval/chứng cứ?
4. **So options:** tác động mong đợi, leverage, blast radius, reversibility, năng lực, thời gian, risk owner.
5. **Chọn sequence có điều kiện:** một thay đổi nhỏ trước, action khác `ON_HOLD`; hoặc triển khai song song có kiểm soát nếu thật sự cần.
6. **Ghi decision ID:** ai chốt, tại sao, lựa chọn không được chọn, owner, điều kiện dừng, mốc review.
7. **Thông báo toàn workstream:** người chưa được chọn vẫn có việc có giá trị như đo, chuẩn bị fallback và canh rủi ro.
8. **Đo lại:** bằng chứng mới có thể khiến IC đổi thứ tự, không cố bảo vệ quyết định cũ.

### 11.3. Ví dụ ra quyết định có thể kiểm tra

~~~yaml
incident_id: INC-20261014-226
decision_id: D07
decided_at_utc: "2026-10-14T10:25:00Z"
decided_by_role: Incident Commander
priority_order:
  - "Contain credible duplicate-payment risk under Payments/Data policy"
  - "Restore safe login for affected cohort via scoped mitigation"
  - "Improve checkout with provider fallback after capacity/idempotency gates"
on_hold:
  action_id: A04
  reason: "Notification scaling may increase load on recovering broker"
  re_evaluate_if: "OTP/security messages exceed delivery/expiry threshold"
resource_allocation:
  verification: "On-call SRE A"
  shared_platform: "On-call SRE B"
  data_integrity: "Payments Lead"
required_approvals:
  - "Payments/Data Owner before rerouting in-flight transactions"
  - "Identity Owner before auth rollback"
evidence_ids: [E03, E08, E12]
unknown_ids: [U01, U03, U06]
next_review_at_utc: "2026-10-14T10:35:00Z"
comms_owner_role: Communications Lead
state: DECIDED
~~~

Toàn bộ mã, giờ và thứ tự trên là **giả định để học**. Bản ghi chỉ mô tả quyết định điều phối; nó không tự cấp quyền thực hiện hành động trên production hoặc xác nhận các prerequisite đã đạt.

### 11.4. Nếu chưa có đồng thuận

- **Tranh luận về sự thật:** giao phép kiểm tra phân biệt, không bỏ phiếu về root cause.
- **Tranh luận về quyền:** escalation tới đúng approver, không dùng câu “IC đã bảo” để vượt policy.
- **Tranh luận về giá trị nghiệp vụ trong giới hạn an toàn:** IC tham vấn Business/Journey Owner và công bố trade-off.
- **Rủi ro cấp bách chưa đủ dữ liệu:** có thể chọn containment hoặc phương án nhỏ, dễ đảo theo runbook; ghi bất định và review sớm.

Người không đồng ý vẫn có trách nhiệm đưa bằng chứng rủi ro mới tới IC. **Phản biện an toàn không phải bất tuân**, và quyết định ban đầu không bất biến.

## 12. Không để nhóm nhỏ hoặc hành trình ít doanh thu bị bỏ quên

Một tỷ lệ lỗi toàn hệ 2% có thể che việc một tenant nhỏ bị **100% lỗi**. Một nhóm người dùng dùng phương thức xác thực đặc biệt có thể không có fallback. Một hành trình không tạo doanh thu trực tiếp có thể ảnh hưởng bảo mật hoặc quyền truy cập dữ liệu quan trọng.

### 12.1. Phân đoạn trước khi so sánh

| Phân đoạn | Điều cần xác định |
| --- | --- |
| Region/zone | Có vùng nào mất hoàn toàn dù số tổng vẫn ổn? |
| Tenant/contract | Có nhóm chịu tác động đặc biệt nghiêm trọng hoặc có cam kết riêng? |
| Journey stage | Login, checkout, capture, settlement, refund, recovery… lỗi ở bước nào? |
| Client/method | Mobile, web, API, OTP, session cũ/mới, accessibility cohort |
| Time window | Cutoff giao dịch, lịch gửi thông báo, phiên hết hạn, đợt sale |
| Data integrity/security | Có rủi ro cao mà doanh thu không thể đo thay? |
| Shared resource | Một phương án có đẩy lỗi sang nhóm khác hoặc vùng dự phòng? |

Trong báo cáo chung, dùng số liệu tổng hợp/an toàn; không copy PII hoặc thuộc tính nhạy cảm vào bảng xếp hạng chỉ để làm rõ cohort.

### 12.2. Ưu tiên không chỉ theo “mất bao nhiêu tiền”

Doanh thu ước tính có thể là một tín hiệu nghiệp vụ, nhưng **không được tự động bù trừ** với hậu quả mất dữ liệu, an toàn, bảo mật, quyền người dùng hoặc trách nhiệm bắt buộc. Một cohort ít người nhưng không thể truy cập tài khoản thiết yếu có thể cần xử lý gấp hơn một sự chậm trễ nhẹ của chức năng đông người.

### 12.3. Degraded mode phải rõ điều được và không được phép

Nếu tổ chức cho phép tạo đơn ở trạng thái “đang xác nhận” trong lúc gateway lỗi, phải kiểm tra: trạng thái hiển thị có đúng không, đơn có bị tạo hai lần, tiền có bị giữ/trừ sai, backlog có owner, timeout/retry giới hạn gì và ai chấp thuận theo policy. Không dùng “degraded mode” để bỏ qua authorization, giả mạo thanh toán thành công hoặc làm mất bằng chứng giao dịch.

## 13. Một sự cố có nhiều triệu chứng hay nhiều sự cố độc lập?

Không phải mọi service đỏ cùng thời điểm đều có chung root cause. Có thể shared DNS/Identity lỗi gây cascade; cũng có thể email provider outage độc lập với lỗi checkout.

### 13.1. Khi một incident thống nhất hữu ích

- Có cùng hành trình hoặc phụ thuộc dùng chung.
- Quyết định thay đổi ở service A ảnh hưởng trực tiếp service B.
- Một shared recovery plan và thông điệp stakeholder cần được điều phối.
- Có evidence đáng tin về tương tác/cascade, hoặc chưa rõ nhưng cần ngăn hành động xung đột.

Một incident thống nhất vẫn phải **giữ giả thuyết riêng và evidence refs cho từng nhánh**; không ghi “chung root cause” chỉ vì timestamp gần nhau.

### 13.2. Khi cần nhiều Incident IDs và một lớp điều phối nguồn lực

- Hai lỗi độc lập, service owners và user impact khác nhau.
- Một sự cố security/privacy có hồ sơ và quyền hạn chuyên biệt.
- Mỗi incident cần trạng thái/truyền thông khác nhưng cùng tranh một số SRE/Network Owner.

Khi đó có thể có **mỗi incident một IC** và Duty Manager/Incident Program Coordinator điều phối người và shared capacity. Nguyên tắc một đầu mối áp dụng **trong phạm vi một incident**; không ép hai sự cố độc lập nhập chung chỉ để giảm số war room.

### 13.3. Tránh nhầm tương quan thành nguyên nhân

Ví dụ, `checkout-api` và `notification-worker` đều lỗi sau release, nhưng một service có permission error, service kia bị provider rate limit. Nếu không có bằng chứng chung, việc rollback một shared module cho cả hai có thể làm hỏng những journey vẫn khỏe. Cần Technical Lead ghi điều quan sát, giả thuyết và test phân biệt trước khi đưa change proposal.

Nếu gộp/hợp nhất incidents, giữ timeline và các quyết định trước đó, ghi lúc chuyển command; không xóa lịch sử. Nếu tách, giao liaison giữa ICs để tránh lệnh mâu thuẫn trên shared resource.

## 14. Truyền thông trạng thái theo hành trình, không theo danh sách service

Khách hàng thường không biết tên internal service. Họ muốn biết **có thể đăng nhập, đặt hàng, thanh toán hoặc nhận thông báo không**, có giao dịch cần theo dõi và khi nào có cập nhật tiếp.

### 14.1. Một command brief phục vụ IC

~~~text
[PRIORITY / IMPACT UPDATE]
Incident: INC-20261014-226
At UTC: 2026-10-14T10:30:00Z
Mode: MAJOR_ACTIVE (hypothetical policy)

J1 LOGIN:
  Elevated failures in sg cohort; actual recovery not yet verified.
J2 CHECKOUT:
  Completion degraded; provider fallback proposal on hold for safety.
J3 SETTLEMENT:
  Reconciliation U01 active; no conclusion on duplicate settlements.
J4 NOTIFICATIONS:
  Backlog high; Messaging Lead separating OTP from confirmations.

TOP RISK:
  Retry amplification / potential data inconsistency; Payments Owner engaged.

PRIORITIES:
  Safety containment, safe login recovery, scoped checkout mitigation.
  Noncritical notification scaling deferred; re-evaluate if OTP expiry.

DECISIONS / ACTIONS:
  D07 defines sequence; A02 pending approvals; E20 verification planned.

NEXT:
  IC review 10:35 UTC; stakeholder update 10:40 UTC.
~~~

Bản brief cho command cần link E/D/A/U IDs đến nguồn được phân quyền, không copy ledger PII hoặc secrets. Nếu có thông tin mâu thuẫn, ghi mâu thuẫn và owner điều tra thay vì chọn câu chuyện thuận lợi hơn.

### 14.2. Một cập nhật nội bộ mẫu

> “10:30 UTC — Login và checkout tại prod/sg còn suy giảm trong phạm vi quan sát. Đội Payments đang ưu tiên kiểm tra nguy cơ giao dịch retry không nhất quán trước khi mở rộng tuyến thanh toán dự phòng; Identity Lead chuẩn bị phương án rollback có điều kiện để phục hồi đăng nhập. Notification queue đang tồn, Messaging Lead kiểm tra mức ảnh hưởng đến OTP và thông báo thiết yếu; các bản xác nhận đơn thông thường được theo dõi riêng. Chưa có kết luận về nguyên nhân gốc chung. IC sẽ đánh giá lại thứ tự vào 10:35 UTC hoặc ngay khi có rủi ro mới.”

### 14.3. Thông báo với khách hàng

> “Chúng tôi đang xử lý tình trạng một số người dùng gặp khó khăn khi đăng nhập hoặc hoàn tất thanh toán. Chúng tôi tiếp tục kiểm tra trạng thái các giao dịch phát sinh trong thời gian ảnh hưởng; một số thông báo xác nhận có thể đến chậm. Đội kỹ thuật đang thực hiện biện pháp giảm ảnh hưởng và sẽ cập nhật qua kênh trạng thái chính thức khi có thông tin được xác minh.”

Đây là **mẫu diễn đạt**, không được phát hành nếu chưa đúng scope/phê duyệt. Không nói “không có giao dịch bị trùng” khi chưa đối soát; không nói “email chỉ chậm” nếu nó chứa OTP cần dùng trong vài phút.

### 14.4. Tránh một ETA chung cho tất cả các service

Login có thể khôi phục trước Checkout; Settlement và Notification còn backlog sau đó. **Mốc cập nhật tình hình** khác với **ETA phục hồi**. Communications Lead nên tách trạng thái theo hành trình, thống nhất cách gọi `MONITORING`, `RECOVERED_VERIFIED` và công việc còn tồn theo policy, thay vì một dòng “all systems operational” sớm.

## 15. Đánh giá lại ưu tiên và hạ chế độ khẩn

Ưu tiên ban đầu là một quyết định theo **bằng chứng tại thời điểm đó**. Sau rollout/failover, service khác có thể trở thành điểm nghẽn; khi phát hiện notification đang chứa OTP sắp hết hạn, nhóm có thể phải nâng ưu tiên dù ban đầu chỉ xem là secondary.

### 15.1. Tín hiệu làm thay đổi thứ tự ngay

| Tín hiệu mới | Ý nghĩa ưu tiên |
| --- | --- |
| Credible double settlement hoặc data corruption | Safety gate, containment/evaluation khẩn bởi Data Owner |
| Một region mới suy giảm | Blast radius và leverage của shared fix thay đổi |
| Failover làm service khác mất khả dụng | Phải xem action sequence, stop/backout |
| Cohort nhỏ bị lỗi 100%, aggregate che khuất | Phạm vi/mức nghiêm trọng ban đầu bị đánh giá thấp |
| Login hồi phục nhưng checkout completion vẫn thấp | Chuyển nguồn lực sang bottleneck còn lại |
| OTP hoặc security notification vượt thời hạn hữu ích | Notification trở thành hành trình blocking |
| Provider đích gần quota hoặc DB saturation tăng | Ngừng mở rộng traffic/worker nếu có nguy cơ cascade |
| Metric dùng xếp ưu tiên bị lọc sai time/cohort | Đánh giá lại toàn rationale và thông điệp |
| Bằng chứng thiết yếu sắp hết retention | Ưu tiên snapshot/thu thập có phê duyệt đúng scope |
| Sắp tới cutoff thanh toán hoặc kỳ nghiệp vụ | Hậu quả theo thời gian thay đổi |

### 15.2. Vòng ra quyết định và tái ưu tiên

~~~mermaid
flowchart TD
    A["Đo impact từng journey"] --> B["Đánh giá safety gates, confidence, dependency"]
    B --> C["So options và nguồn lực chung"]
    C --> D["IC + approvers chốt sequence, owner và checkpoint"]
    D --> E["Thực hiện action theo quyền, scope, stop rule"]
    E --> F["Verification theo journey và downstream effects"]
    F --> G{"Tác động/rủi ro còn thay đổi?"}
    G -- "Có" --> A
    G -- "Chưa đủ dữ kiện" --> H["Owner bổ sung evidence an toàn"]
    H --> A
    G -- "Đã ổn/được kiểm soát" --> I["Release workstreams, handoff, follow-ups"]
~~~

Không có nghĩa mọi câu hỏi phải được trả lời trước khi cứu dịch vụ. Việc điều tra read-only, giao tiếp và giảm thiểu an toàn có thể song song. Một sự kiện P0 mới kích hoạt review **ngay**, không chờ lịch.

### 15.3. Khi thay ưu tiên phải ghi điều gì?

- Priority cũ/mới và ngày giờ UTC.
- Evidence IDs mới, giới hạn/cỡ mẫu/phạm vi.
- Lý do nâng/hạ, những phương án bị hoãn, rủi ro chưa giải quyết.
- Người chốt, các approvers theo quyền.
- Workstreams/nguồn lực chuyển giao, người nhận ACK.
- Actions đang chạy cần dừng/tiếp tục, verification plan và stop conditions.
- Stakeholder message có cần đính chính hay không.
- Mốc đánh giá lại hoặc điều kiện mở lại quyết định.

Không xóa lịch sử priority cũ để postmortem nhìn như đội “đã biết từ đầu”. Phải đánh giá quyết định theo **thông tin có sẵn lúc đó**, không theo hindsight.

### 15.4. De-escalation không đồng nghĩa tất cả hậu quả đã biến mất

Trước khi kết thúc major-response mode, IC cần kiểm tra:

1. Các **hành trình trọng yếu** trong phạm vi ảnh hưởng đạt tiêu chí phục hồi theo runbook, không chỉ HTTP 5xx giảm.
2. Traffic nguồn/đích, requests và denominator hợp lệ; synthetic và business outcomes đã xác minh.
3. Retry/queue/backlog/settlement và dữ liệu có trạng thái an toàn hoặc owner theo dõi đúng thẩm quyền.
4. Shared dependencies/region dự phòng ổn trong cửa sổ theo chính sách.
5. Các rủi ro Security/Privacy đang được xử lý trong luồng chuyên trách nếu còn.
6. Workstreams và người nhận ca đã ACK; tệp chứng cứ có retention và ACL đúng; stakeholder update rõ.
7. Unknowns hậu kiểm có owner, review time và tiêu chí đóng.

**De-escalate major mode** và **resolve incident** có thể là hai mốc khác nhau. Không buộc root cause hoàn hảo trước khi phục hồi an toàn, nhưng cũng không dùng trạng thái `RESOLVED` để che một nguy cơ dữ liệu quan trọng chưa được kiểm soát.


## 16. Tình huống xuyên suốt: đăng nhập, checkout, OTP và settlement cùng suy giảm

Tình huống dưới đây **hoàn toàn giả định** để học cơ chế ưu tiên đa dịch vụ. Các ngưỡng, số lượng, thời gian, service names và ma trận ưu tiên không phải chuẩn áp dụng cho hệ thống thật.

### 16.1. Bối cảnh và tín hiệu đầu tiên

Ngày 14/10/2026, hệ thống thương mại điện tử có chương trình bán hàng kéo dài đến 11:30 UTC. Người dùng mới cần đăng nhập để thanh toán; người dùng có session còn hợp lệ có thể tiếp tục checkout. Một số yêu cầu yêu cầu OTP gửi qua notification provider. Hệ thống dùng payment provider P và có provider Q dự phòng với hạn mức riêng. Các thành phần Identity, Checkout, Order, Notification và Settlement cùng đi qua database/message broker chung ở một số bước.

| UTC | Quan sát | Mã bằng chứng | Điều *đã biết* và giới hạn |
| --- | --- | --- | --- |
| 09:56 | CD job identity v4.2.1 báo complete | E01 | Job complete, chưa xác minh actual serving |
| 10:00 | Payment routing rule mới publish cho cohort C1 | E02 | Publish không chứng minh request nào đã nhận rule |
| 10:03–10:08 | Login failures 30% của 1.200 attempts tại sg/5 phút | E03 | 360 failed attempts trong filter; chưa phải 360 unique users |
| 10:04–10:09 | Checkout noncompletion 24% của 800 attempts tại sg/5 phút | E04 | 192 failed attempts theo định nghĩa business; có thể trùng users J1 |
| 10:06 | OTP queue age vượt 8 phút ở một loại message, TTL giả định 5 phút | E05 | OTP có thể vô hiệu khi đến; cần kiểm tra đường login thực |
| 10:07 | Retry queue settlement tăng; Support báo khả năng bị thử thanh toán nhiều lần | E06/E07 | Có rủi ro cần điều tra, **chưa xác nhận double settlement** |
| 10:08 | Shared DB connections tăng, broker backlog tăng | E08 | Chưa rõ nguyên nhân hay hậu quả của retry |
| 10:09 | IC kích hoạt major incident theo policy giả định | D01 | Quyết định điều phối, không phải kết luận RCA |
| 10:10 | Provider P tăng latency trong sampled traces | E09 | Tín hiệu tại một nguồn, không chứng minh mọi lỗi do P |
| 10:11 | Hai workstreams đề nghị Identity rollback và provider failover | P01/P02 | Hai proposals chưa được approve |

Đặc biệt, E03 và E04 **không được cộng** thành “552 khách hàng khác nhau bị lỗi”, vì một người có thể thử login rồi thử checkout nhiều lần. E05 cũng không thể coi là “email thường chậm 8 phút”: nếu message là OTP và TTL chỉ 5 phút, nó có thể trực tiếp chặn đăng nhập.

### 16.2. Bước đầu: lập impact map thay vì đua chữa alert

IC yêu cầu bốn luồng xác minh song song:

| Workstream | Owner | Câu hỏi cần trả lời ngay | Đầu ra |
| --- | --- | --- | --- |
| WS-IMPACT | SRE Verification Lead | Login/checkout success theo cohort, RPS, vùng đích và mức liên quan? | E10 journey impact map |
| WS-IDENTITY | Identity Lead | Lỗi có theo runtime version/flag/session state không? | E11 + P01 |
| WS-PAYMENT | Checkout/Network Lead | Provider P chậm ở phạm vi nào, Q đủ capacity không? | E12 + P02 |
| WS-DATA | Payments/Data Lead | Giao dịch có bị trùng/sai, retry có đang gây thêm hại? | E13 safety assessment |
| WS-MESSAGING | Messaging Lead | Loại message nào tồn, OTP đang hết TTL hay chỉ confirmation? | E14 message-class breakdown |
| WS-COMMS | Communications Lead | Thông báo đúng tác động và cập nhật tiếp theo | C01 |
| WS-SCRIBE | Incident Scribe | Timeline, U/D/A/E refs, priority changes | Tài liệu chuẩn |

IC giữ một trạng thái toàn incident; lead khác chịu trách nhiệm dữ kiện trong nhánh của mình. Những kiểm tra read-only có quyền có thể chạy song song; không chờ IC mở từng query. Những thay đổi production đụng shared database/broker/traffic phải có phối hợp.

### 16.3. Trước quyết định: hard gates thay thứ tự cảm tính

Bảng lúc 10:12 UTC:

| Journey | Tác động | Risk và confidence | Thứ tự công việc |
| --- | --- | --- | --- |
| **J-SETTLEMENT** | Retry tăng; outcome chưa xác minh | Rủi ro sai giao dịch có căn cứ, chưa có bằng chứng trừ tiền hai lần | **P0 kiểm soát/đánh giá ngay** bởi Payments/Data Owner |
| **J-LOGIN** | 30% attempts fail trong scope sg | Ảnh hưởng lớn; rollback có rủi ro session | **P1 khôi phục có kiểm soát**; ưu tiên khi an toàn |
| **J-CHECKOUT** | 24% attempts không hoàn tất, traffic còn cao | Có deadline bán hàng; failover có rủi ro idempotency | **P1 cao**, chuẩn bị P02 song song |
| **J-OTP** | Queue age 8 phút, TTL 5 phút giả định | Chặn login của cohort cần OTP; cần phân loại message chính xác | **P1 hoặc P0 theo hậu quả/policy**, không để mặc định cuối |
| **J-ORDER-STATUS** | Read model chậm, chưa thấy dữ liệu sai | Thường có thể xử lý sau với thông báo phù hợp | P2 nếu không có thêm hậu quả |

Bảng không nói “Settlement là service có nhiều lỗi nhất”, cũng không đưa ra shutdown mọi hệ. Nó nói **rủi ro giao dịch phải được kiểm soát** và ảnh hưởng các journey cần giảm song song, với đường quyền rõ. Ngưỡng P0/P1/P2 là minh họa, cần dùng policy thực tế.

### 16.4. Nguồn lực và dependency

Giả sử chỉ có hai SRE cho các tác vụ production chung, một Payments Lead và một Network Lead:

- SRE A nhận đo impact/verification của login, checkout, target region, business success.
- SRE B phụ trách shared DB/broker/platform telemetry và cảnh báo capacity.
- Payments Lead đánh giá idempotency, retry safety, pending/duplicate settlement theo ledger trong kho hạn chế.
- Identity Lead chuẩn bị rollback nếu có bản tương thích và kiểm tra session.
- Network Lead kiểm tra capacity Q và route split, chờ Payments safety gate.
- Messaging Lead phân loại OTP/confirmation và chuẩn bị phương án giảm backlog **không làm quá tải broker**.

Một *dependency board*:

| ID | Điều kiện | Cần để làm gì? | Owner |
| --- | --- | --- | --- |
| DEP-01 | Ledger/idempotency safety check trong scope | P02 chuyển provider | Payments Lead |
| DEP-02 | Session/version compatibility | P01 Identity rollback | Identity/Deployment Owner |
| DEP-03 | Capacity Q và đường quay về P | P02 theo phạm vi nhỏ | Network Lead |
| DEP-04 | Broker/DB có headroom và message class đã phân loại | P03 scale OTP worker | Messaging + Platform Leads |
| DEP-05 | Traffic count/success trước action | Đánh giá mọi thay đổi | SRE Verification Owner |

Nếu thiếu DEP-01, IC có thể vẫn cho phép **hành động bảo vệ dữ liệu đã được ủy quyền** nhưng không tự duyệt P02 toàn vùng. Các phê duyệt là quyết định có thẩm quyền, không phải việc IC tự khẳng định mọi điều kiện đã đạt.

### 16.5. Quyết định thứ tự đầu tiên

**D02, 10:14 UTC (giả định):** IC ưu tiên ngăn retry amplification và kiểm soát nguy cơ settlement theo runbook có quyền, giao Payments Lead phụ trách; Identity Lead kiểm tra đường rollback cho login; Network Lead chuẩn bị fallback 10% C1, nhưng không đổi traffic khi chưa có safety gate. Messaging Lead xác nhận OTP đang trễ và yêu cầu điều tra phương án xử lý message class có ảnh hưởng login.

Đây là **quyết định điều phối**; action containment cụ thể (giảm retry, tạm pause worker hoặc hạn mức) phải do owner có quyền chốt, có stop conditions và xác minh tác động. Không thể chỉ viết “hạn chế retry” mà biết chắc tất cả hệ có idempotency và retry policy như nhau.

Một command brief sau D02:

~~~text
10:14 UTC — Priority D02
P0: Payments/Data reviews credible transaction consistency risk, owner assigned.
P1: Identity rollback option pending compatibility checks.
P1: Checkout provider-Q fallback prepared, pending Payments approval + Q capacity.
P1: OTP delay affecting login under investigation, Messaging Lead assigned.
P2: Ordinary order confirmation delay tracked with Support.
No simultaneous provider shift + Identity rollback until action sequencing reviewed.
Next priority review 10:24 UTC or sooner on data/security risk.
Root cause not confirmed.
~~~

### 16.6. Phân biệt “thao tác đã chạy” và “hành trình đã hồi”

Giả sử các bước tiếp diễn:

| UTC | Sự kiện | Tác động lên priority |
| --- | --- | --- |
| 10:16 | Payments Lead xác định cách hạn chế nguy cơ retry trong scope; action A01 chạy theo runbook | J-SETTLEMENT vẫn P0 cho tới khi có bằng chứng; không tự nói hết rủi ro |
| 10:18 | Identity Lead xác minh rollback compatibility và thực hiện A02 có phê duyệt | Chờ actual runtime và kiểm chứng session |
| 10:23 | Runtime xác nhận version/variant mục tiêu; login success cải thiện ở cohort đã đo | Giảm urgency của J-LOGIN theo scope, không tự nói toàn hệ phục hồi |
| 10:25 | J-CHECKOUT vẫn 23% noncompletion, request count còn cao | Chuyển năng lực sang bottleneck checkout |
| 10:27 | Payments/Network Owners chấp thuận fallback giới hạn cho C1 | P02 trở thành D03/A03 với scope cụ thể |
| 10:31 | 10% C1 đã sang provider Q; capacity/checkout success ở Q được đo | Không mở rộng ngay khi mới có vài sample |
| 10:38 | E23 cho thấy C1 success cải thiện trong cửa sổ kiểm tra, settlement vẫn còn pending | J-CHECKOUT giảm impact cục bộ, J-SETTLEMENT còn theo dõi |
| 10:45 | Payments đối soát phần lớn attempts trong scope, còn 28 pending có owner | Phân biệt “không thấy double settlement trong tập đã đối soát” với “không còn hậu quả” |
| 10:52 | OTP backlog bắt đầu giảm sau xử lý quota và worker theo điều kiện đã duyệt | J-OTP vẫn kiểm tra delivered-before-expiry |
| 11:10 | Login/checkout/synthetic ổn trong các cohort được duyệt; backlog và pending có kế hoạch hợp lệ | IC cân nhắc de-escalation, không tự đồng nhất root cause đã biết |

Tất cả kết quả là **giả định**. Không kết luận do Identity rollback hay provider Q là nguyên nhân gốc duy nhất chỉ vì improvement xuất hiện sau thao tác; có thể nhiều điều kiện cùng thay đổi.

### 16.7. Ưu tiên động: tại sao thứ tự đổi?

Ở 10:12, login và checkout đều ảnh hưởng lớn nhưng Settlement có risk gate. Đến 10:25, login cải thiện trong scope, Checkout vẫn là bottleneck; IC chuyển một số nhân lực sang xác minh Payment. Đến 10:38, checkout C1 cải thiện, nhưng pending transactions và OTP cần theo dõi. Đây là **tái phân bổ theo dữ kiện**, không phải coi đội Identity “quan trọng hơn” Payments hoặc Messaging.

Một priority history ngắn:

| Time UTC | Priority đổi | Evidence/decision | Ai được thông báo |
| --- | --- | --- | --- |
| 10:12 | J-SETTLEMENT nâng P0 safety | E06/E07; IC phân công Data Owner | IC, Payments, Checkout, Scribe |
| 10:23 | J-LOGIN giảm khẩn trong cohort đo | E18 runtime/session verification | TL, SRE, Comms |
| 10:25 | J-CHECKOUT thành bottleneck phục hồi chính | E19 checkout noncompletion | IC, Network, Payments, Verification |
| 10:38 | J-CHECKOUT theo dõi sau fallback giới hạn | E23 scoped journey outcomes | IC, Support, Comms |
| 10:52 | J-OTP ưu tiên xác nhận delivered-before-expiry | E24 message class/queue | Identity, Messaging, Support |

Một dòng “J-LOGIN giảm khẩn” **không đồng nghĩa tự đóng workstream Identity**: có thể vẫn cần giám sát session correctness và tái kích hoạt nếu cohort khác xấu.

### 16.8. Thông báo nào đúng sau 10:38?

**Đúng:** “Đăng nhập đã cải thiện trong các nhóm người dùng được kiểm tra. Checkout vẫn được theo dõi trong lúc chúng tôi thử chuyển một phần lưu lượng sang tuyến thanh toán dự phòng. Đối soát giao dịch và xử lý các thông báo bị chậm tiếp tục có đầu mối. Chưa có kết luận cuối về cơ chế gây sự cố.”

**Sai:** “Đã khắc phục toàn bộ hệ thống sau khi tìm ra lỗi Identity, không có giao dịch nào bị ảnh hưởng”, bởi E23 mới chỉ xác minh C1 và Payments còn pending.

### 16.9. Kết luận case

- **Journey và data safety** mới là đơn vị ưu tiên; alert count/service name chỉ là tín hiệu hỗ trợ.
- **Một action có leverage cao** có thể cải thiện nhiều journey, nhưng cần đánh giá blast radius và an toàn.
- **Con người, vùng đích, provider quota và phê duyệt** là nguồn lực chung phải điều phối.
- **Không cộng lỗi service thành tổng khách hàng ảnh hưởng** khi hành trình chồng nhau.
- **Có thể chạy nhiều phép kiểm tra an toàn song song**, nhưng production changes chồng chéo cần quyết định thứ tự và kiểm chứng.
- **Priority thay đổi theo dữ kiện**, giữ lịch sử để postmortem đánh giá công bằng.
- **Khôi phục SLI** chưa phải toàn bộ hậu quả nghiệp vụ đã xử lý; pending transactions và OTP cần owner/tiêu chí riêng.

## 17. Bài tập thực hành: chọn thứ tự giữa bốn hành trình

### 17.1. Bài tập A — không chỉ nhìn phần trăm lỗi

Một hệ giả định vào lúc 09:30 UTC có:

| Hành trình | Dữ kiện 5 phút | Thông tin phụ |
| --- | --- | --- |
| Login | 18% failed trong 500 attempts | Một số user có session cũ vẫn dùng được |
| Checkout | 30% failed trong 1.200 attempts | Còn 10 phút trước cutoff đơn hàng |
| OTP delivery | Queue age 7 phút | OTP TTL giả định 5 phút; chưa tách loại message |
| Settlement | 40 pending transactions | Không có bằng chứng confirmed double settlement; retry tiếp tục |
| Order-status view | p95 tăng gấp đôi | Chưa xác định người dùng bị sai trạng thái hay chỉ chậm |

**Yêu cầu:**

1. Tính số attempts lỗi trong các cửa sổ được cung cấp. Những số ấy có bằng số khách hàng duy nhất không?
2. Xác định safety gate nào phải có owner ngay cả khi không có 5xx.
3. Viết priority board với P0/P1/P2 **giả định**, ghi điều chưa biết cần xác minh trước khi chốt.
4. Có thể gọi OTP là P2 vì “chỉ email” không? Phân biệt OTP và thông báo xác nhận đơn.
5. Chọn ba phép đo business journey bổ sung giúp xác định tác động thực.
6. Đề xuất một quyết định có thứ tự và mốc review, không tự hứa ETA phục hồi.

**Đáp án gợi ý:** Login có `500 × 18% = 90` failed attempts; Checkout có `1.200 × 30% = 360` failed attempts trong những bộ lọc đã cho. **Không kết luận có 450 người khác nhau bị ảnh hưởng**, vì mỗi user có thể retry và hai hành trình chồng nhau. Settlement cần Data/Payments Owner đánh giá rủi ro dữ liệu đang tiếp diễn; chưa được gọi là “đã có 40 giao dịch bị trùng”. OTP 7 phút với TTL 5 phút có khả năng làm nhiều mã vô hiệu, cần phân loại và kiểm tra tỷ lệ login thực tế. Checkout có deadline gần, cần ưu tiên giảm tác động **trong giới hạn an toàn giao dịch**. Order-status view có thể thấp hơn nếu chỉ chậm đọc và không làm sai dữ liệu, nhưng phải kiểm chứng, không tự khẳng định.

### 17.2. Bài tập B — hai service tranh region dự phòng

Giả sử vùng dự phòng chỉ còn **1.500 requests/giây headroom** được xác minh. Nhóm Identity đề xuất chuyển thêm 900 requests/giây; nhóm Checkout đề xuất thêm 800 requests/giây. Bỏ qua overhead trong phép tính sơ bộ nhưng phải đánh giá overhead thực tế trước change.

**Yêu cầu:**

- Cộng tổng tải đề xuất và xác định có vượt headroom không.
- Đề xuất sequence có phạm vi nhỏ, stop conditions và người xác minh.
- Nêu vì sao không thể tự cho cả hai nhóm failover 100%.
- Liệt kê những dữ liệu cần kiểm tra ngoài throughput trung bình.

**Đáp án gợi ý:** `900 + 800 = 1.700 req/s`, vượt mức headroom 1.500 req/s **200 req/s** ngay cả khi bỏ qua các hệ số dự phòng. Cần không cho phép cả hai failover toàn phần cùng lúc; xem shared dependencies, DB/write capacity, p95/p99, regional routing, quota, error budget, availability của vùng đích và tính nhất quán session/giao dịch. Có thể chọn staged traffic hoặc thứ tự action theo impact/safety. IC điều phối, Network/Service Owners đánh giá và thực thi theo quyền, Verification Owner kiểm tra. Không tự đặt “chuyển 50% là chắc chắn an toàn” khi chưa có capacity test và policy.

### 17.3. Bài tập C — 5xx xanh nhưng lỗi chuyển sang nơi khác

Trước failover, Checkout ở region sg có 1.000 requests/phút, 20% lỗi. Sau failover, service nguồn còn 100 requests/phút và 2% lỗi. Provider đích chưa gửi outcome data.

**Yêu cầu:**

1. Tính số request lỗi tại nguồn trước và sau theo phép đo.
2. Có đủ căn cứ công bố “Checkout phục hồi” không?
3. Cần ba phép kiểm tra nào đối với lưu lượng đích?
4. Nếu retry queue tăng sau failover, ưu tiên cần thay đổi ra sao?

**Đáp án gợi ý:** Trước đó có khoảng **200 lỗi/phút** tại nguồn; sau đó còn **2 lỗi/phút** tại nguồn theo số đã cho. Nhưng không biết phần request còn lại đã tới đâu và có thành công không; không được coi là phục hồi toàn hành trình. Kiểm tra target RPS, target success/latency, business checkout outcome, queue/retries và transaction consistency; nếu dữ liệu bị sai hoặc retry gây quá tải, nâng risk gate và xem xét stop/backout theo runbook.

### 17.4. Bài tập D — viết decision khi nhóm không đồng ý

Giả định Business Owner yêu cầu ưu tiên Checkout vì sales cutoff; Security Owner yêu cầu rotation một credential có thể bị lộ; Data Owner chưa xác nhận idempotency cho tuyến thanh toán dự phòng; Identity Lead đang chuẩn bị rollback.

Hãy viết:

- **Known facts** với nguồn và thời điểm; không giả định token đã bị lạm dụng khi chưa có audit.
- **Safety gates** phải được giữ cho credential/data changes.
- **Options** có lợi ích, rủi ro, người có thẩm quyền và verification.
- **Priority decision** giải thích chọn/hoãn, action owner và review trigger.
- **Thông báo nội bộ** không quy lỗi hoặc hứa thời gian khôi phục thiếu căn cứ.

Một lời giải đạt yêu cầu **không dùng yêu cầu kinh doanh để bỏ security/data controls** và cũng không mặc định mọi thao tác availability phải dừng khi Security đang điều tra: hai nhóm có thể phối hợp kế hoạch có điều kiện để bảo vệ cả an toàn và phục hồi.

### 17.5. Bài tập E — phân biệt một incident nhiều triệu chứng với hai incident

Có hai cảnh báo cùng giờ: Identity 5xx tăng trong một khu vực, và email provider marketing gửi chậm toàn cầu. Một nhóm đề xuất gộp cả hai vì “đều đỏ sau deploy”. Hãy nêu:

1. Những bằng chứng nào cần để kết luận có chung dependency?
2. Nếu không có liên hệ, cách duy trì hai Incident IDs và chia sẻ SRE/Comms ra sao?
3. Nếu notification chứa OTP phục vụ login, quyết định có thay đổi không?
4. Rủi ro gì nếu gộp và cấp quyền raw logs rộng cho đối tác?
5. Đường báo cáo nào không được làm chậm phản ứng trước nguy cơ dữ liệu?

**Đáp án gợi ý:** Timestamps gần nhau chưa chứng minh RCA chung. Cần service topology, runtime config, traffic, tracing, provider/queue refs và actual journey mapping. Nếu hai tác động độc lập, giữ incident owners riêng và điều phối nguồn lực chung. Nếu OTP đi qua nhà cung cấp đó và đang hết TTL, notification trở thành thành phần của hành trình login, mức ưu tiên cần xét lại. Raw logs/PII phải ở kho hạn chế theo role, không chia cho mọi bên chỉ vì incident có liên kết.

### 17.6. Tiêu chí tự chấm

Một bài làm tốt phải:

- Phân biệt technical service, business journey, severity, action priority và root-cause hypothesis.
- Xem xét an toàn dữ liệu, bảo mật, nhóm người dùng không có fallback và hậu quả khó đảo.
- Dùng đúng tử số/mẫu số và không cộng số request lỗi thành unique users.
- Chỉ rõ nguồn, scope, UTC, confidence và các unknowns.
- Nhận diện shared dependencies/capacity và không “sửa một luồng bằng cách phá luồng khác”.
- Có owner/chức năng phê duyệt riêng, action sequence và stop criteria.
- Báo cáo vì sao một phương án được ưu tiên, các việc chưa chọn có next review.
- Đo recovery end-to-end và downstream effects, không chỉ action completed.
- Có phương án escalations và thông tin stakeholder phù hợp.
- Đưa khoảng trống observability/runbook vào postmortem không đổ lỗi.

## 18. Những lỗi ưu tiên thường gặp và bài học hậu kiểm

### 18.1. Bảng lỗi điển hình

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn service có số alert cao nhất | Có thể bỏ qua journey thật sự bị chặn | Journey–service dependency map + business success |
| Chọn theo team nói to nhất | Tài nguyên bị phân sai, mất niềm tin | Priority board có căn cứ/owner và quyết định được ghi |
| Chọn theo phần trăm lỗi không nhìn mẫu số | Phóng đại ít request, che outage một cohort | Count, RPS, scope, per-cohort view |
| Cộng login errors và checkout errors thành khách hàng khác nhau | Đếm trùng tác động | Unique entity method, privacy-safe reconciliation |
| Ưu tiên doanh thu mà bỏ rủi ro giao dịch trùng | Hậu quả tài chính khó khắc phục | Hard safety gate và Payments/Data Owner |
| Coi notification luôn là thứ yếu | OTP/cảnh báo an toàn có thể hết hạn | Phân loại message theo journey và TTL |
| Tự mở rộng retries để cải thiện success | Retry storm hoặc duplicate settlement | Backoff/admission/idempotency theo runbook |
| Cùng lúc scale DB pool, workers và retries | Saturation/cascade, khó quy hiệu quả | Change sequence + shared capacity monitoring |
| Chuyển traffic 100% mà không đo vùng đích | Target region/provider quá tải | Capacity/prerequisites, staged rollout và stop conditions |
| Chọn shared fix bất chấp rủi ro | Có thể ảnh hưởng nhiều journey hơn | So leverage và blast radius, lựa chọn có phạm vi |
| Coi tỷ lệ 5xx giảm khi RPS giảm là phục hồi | Tác động bị dịch chuyển khỏi service nguồn | Target RPS, synthetic, business outcomes |
| Root cause chưa rõ nên không cứu dịch vụ | Kéo dài gián đoạn | Mitigation an toàn + RCA cho hậu kiểm |
| Tự kết luận root cause từ improvement sau rollback | Thiên lệch tương quan | Ghi H/E và bằng chứng phản bác |
| Priority một lần không đánh giá lại | Tập trung vào journey đã hồi, bỏ bottleneck mới | Event-driven review và checkpoint |
| Một tenant nhỏ bị lỗi 100% nhưng aggregate xanh | Bỏ sót nhóm chịu ảnh hưởng nặng | Segmented SLI và cam kết/ngữ cảnh |
| Một IC giữ mọi người trong war room vô thời hạn | Mệt mỏi, giảm khả năng ứng phó khác | Release workstream theo điều kiện và owner |
| Không nói lý do hoãn một team | Team tự thao tác, cập nhật mâu thuẫn | Decision rationale, P/A board và next review |
| Đóng major mode khi settlement còn rủi ro | Hậu quả dữ liệu không owner | Recovery + data safety + handoff |
| Phát một ETA chung cho mọi journey | Hứa sai, giảm tin cậy | Trạng thái riêng theo hành trình và mốc cập nhật |
| Postmortem đổ lỗi “chọn sai team” | Bỏ qua nguyên nhân hệ thống | Xem telemetry, priority policy, quyền, capacity và phối hợp |

### 18.2. Câu hỏi hậu kiểm không đổ lỗi

Postmortem nên tìm **điều kiện khiến quyết định khó đúng hơn**:

1. Service catalog/journey map có phản ánh chính xác phụ thuộc thật không?
2. Có thiếu business SLI hoặc không thể phân biệt failures theo tenant/region/flow?
3. Những risk gates nào không được nêu sớm vì không có Data/Business Owner trong war room?
4. Vì sao hai service cùng tranh một người trực, có thể lập backup/rota tốt hơn không?
5. Action board có cho thấy những thay đổi cùng lúc trên DB/traffic/worker không?
6. Provider dự phòng có đủ capacity hoặc diễn tập failover từ trước chưa?
7. Những báo cáo stakeholder nào đã giả định “không có lỗi” khi thực ra thiếu telemetry?
8. Priority được thay đổi khi có evidence mới hay giữ nguyên vì áp lực từ một phòng ban?
9. Các message classes (OTP, confirmation, marketing) có bị gom vào một queue gây sai ưu tiên không?
10. Có giữ được timeline quyết định, evidence giới hạn, người phê duyệt và phương án bị hoãn không?

Không đánh giá người trực bằng thông tin chỉ biết sau khi sự cố kết thúc. Một lựa chọn từng hợp lý theo evidence hiện có có thể không mang lại kết quả mong muốn; mục tiêu là **cải thiện hệ thống đo, giao thức decision và runbook**, không tìm cá nhân nhận trách nhiệm thay cho một mô hình ưu tiên thiếu rõ ràng.

### 18.3. Action items có tiêu chí nghiệm thu

| Khoảng trống | Cải tiến có thể thực hiện | Owner vai trò | Acceptance criteria |
| --- | --- | --- | --- |
| Chưa có journey map đáng tin | Gắn service/dependency với critical user journeys | Reliability/Service Catalog Owner | Drill xác định đúng shared components và fallback |
| Dashboard chỉ có aggregate 5xx | Thêm business success theo region/cohort/transaction class | Observability + Product Owners | Triage phân biệt được lỗi nguồn/đích và số attempts |
| Không nhận ra OTP nằm trong queue thường | Phân loại message type và alert expiry | Messaging Owner | Drill nhận diện OTP delay trước khi message hết hiệu lực |
| Không biết provider Q có bao nhiêu headroom | Capacity/quota visibility và staged failover test | Network/Integration Owner | Kiểm chứng không vượt quota trong failover drill |
| Action đồng thời làm shared DB overload | Change dependency board và stop triggers | Incident Tooling Owner | Diễn tập chặn conflicting approvals hoặc ghi rõ ngoại lệ |
| Data Owner không có on-call backup | Rota/escalation cho transaction safety | Operations + Payments Owner | P0 data risk có người xác nhận thẩm quyền |
| Thông tin từ hai service không thống nhất | Per-journey status + command brief mẫu | Comms + IC Program | Stakeholder nhận cùng phạm vi/trạng thái trong drill |
| Priority history bị ghi đè | Decision log có reason, UTC, old/new priority | Scribe/Incident Tool Owner | Có thể tái dựng quyết định tại từng checkpoint |
| Queue/backlog bỏ sót sau recovery | Recovery verification gồm downstream outcomes | SRE + Business Owners | Drill không đóng trước khi pending có owner/risk control |

## 19. Runbook mẫu và checklist cuối bài

### 19.1. Mẫu runbook “Multi-service & journey prioritization”

~~~markdown
# Major incident: Cross-service and business-journey priorities

## A. Incident command and impact
- Incident ID / severity / mode / UTC declared:
- IC / Technical Lead / Scribe / Verification / Communications:
- Services involved and links to known shared dependencies:
- Critical user journeys, regions, cohorts and time windows:
- Data/Security/Business authority contacts:
- Current source-of-truth document and war room:

## B. Journey impact board
| Journey | Source + UTC | Failure/volume | Business outcome | Risk/unknown | Priority | Owner | Review |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Login | E... | ... | ... | ... | ... | ... | ... |
| Checkout | E... | ... | ... | ... | ... | ... | ... |
| Settlement | E... | ... | ... | ... | ... | ... | ... |
| Notifications | E... | ... | ... | ... | ... | ... | ... |

- Data quality: numerator/denominator, sampling, cohort and gaps:
- Avoided double-counting: request vs transaction vs unique user:
- Known hard safety gates and approver roles:
- Deadline/contract/fallback constraints:

## C. Dependency and mitigation options
- Journey-to-service dependency refs:
- Shared capacity: DB, broker, SRE, region/provider quota:
- Proposals (P IDs) and expected effect on each journey:
- Prerequisite/approval/dependency matrix:
- Conflicting production changes and actions ON_HOLD:
- Decision IDs (D), scope, rationale, ownership and review:

## D. Execution and verification
- Active action IDs (A), owner, started/completed UTC:
- Stop/backout conditions and status:
- Verification Owner and measured recovery per journey:
- Target/source traffic split, business success and backlog:
- Pending transaction/data-security risks and accountable owner:
- New evidence, hypothesis changes and priority revisions:

## E. Communication and handoff
- Internal command brief / stakeholder-safe status:
- Next review and stakeholder update (not unsupported recovery ETA):
- Workstreams released or awaiting approval:
- Handoff owners ACK and continued monitoring:
- De-escalation and incident closure criteria:
- Open unknowns, retention-sensitive evidence, postmortem actions:
~~~

Đây là **mẫu ghi quyết định**, không tự cấp IAM, áp chính sách retention hoặc thực thi thay đổi production. Mọi giá trị tại môi trường thật phải lấy từ policy và telemetry được phê duyệt. Không đưa secrets/PII, signed links hoặc dữ liệu giao dịch raw vào bản chia sẻ rộng.

### 19.2. Checklist khi nhiều dịch vụ cùng đỏ

- **Hành trình:** Người dùng đang không làm được gì, thay vì chỉ service nào báo lỗi?
- **Mẫu số:** Tỷ lệ lỗi có count/traffic/baseline và phân đoạn region/cohort không?
- **Đếm trùng:** Có tránh coi nhiều request của cùng transaction là nhiều khách hàng không?
- **Dữ liệu và bảo mật:** Có rủi ro khó đảo, ai có quyền phê duyệt containment?
- **Dependency:** Service nào chia sẻ Identity/DB/Broker/Network/Provider?
- **Blast radius:** Một thao tác cứu journey A có thể làm hỏng B không?
- **Quyền:** IC điều phối; Data/Security/Service Owners vẫn giữ phê duyệt chuyên trách?
- **Nguồn lực:** SRE, regions, quotas và approvals đang bị tranh chấp, owner và backup là ai?
- **Thời gian:** Có deadline/cutoff/TTL làm ưu tiên đổi theo thời điểm không?
- **Phương án:** Có scope, prerequisites, reversibility, stop/backout, verification?
- **Action board:** Những thay đổi production nào đang chạy/được duyệt/bị giữ?
- **Cập nhật:** Priority board có UTC, evidence IDs, confidence và next review?
- **Truyền thông:** Thông báo theo journey, không gộp “all systems operational” quá sớm?
- **Hậu quả:** Có backlog, retry, settlement, session correctness và OTP delivery cần tiếp tục?
- **Handoff:** Khi đổi người hoặc hạ major mode, các unknowns có owner và ACK?
- **Học hỏi:** Có action items cải tiến journey map, telemetry, capacity và runbook?

**Ghi nhớ:** Ưu tiên trong sự cố nghiêm trọng không phải chọn ra “dịch vụ quan trọng nhất” một lần rồi giữ nguyên. Hãy đánh giá **hành trình người dùng, rủi ro dữ liệu/bảo mật, tác động theo cohort, deadline và shared dependencies**, sau đó so các phương án có tính đến nguồn lực, quyền, lợi ích và blast radius. Chặn tác động khó đảo ngược trong khi khôi phục an toàn những luồng thiết yếu; đo kết quả end-to-end, cập nhật thứ tự theo bằng chứng và ghi quyết định để ca sau tiếp tục. Làm được như vậy, Incident Command có thể phối hợp nhiều service mà không biến sự khẩn cấp thành các thay đổi chồng chéo; truyền thông chính xác hơn, postmortem không đổ lỗi có cơ sở và runbook/diễn tập ngày càng sát thực tế.





