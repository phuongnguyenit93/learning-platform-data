# Thiết kế và kích hoạt phương án fallback có giới hạn

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Lúc 10:14, nhà cung cấp thanh toán chính phản hồi chậm và xuất hiện timeout. Tỷ lệ đặt hàng trả trước hoàn tất đúng hạn giảm mạnh, trong khi một phần request đã được nhà cung cấp chấp thuận nhưng Checkout chưa nhận được phản hồi. Đội kỹ thuật có sẵn cấu hình chuyển sang nhà cung cấp B. Một đề xuất là đổi ngay 100% lưu lượng; đề xuất khác là cho phép người dùng đặt đơn không cần xác nhận thanh toán. Cả hai có thể làm tăng tác động: nhà cung cấp B chưa được kiểm chứng với mọi phương thức, còn bỏ bước xác nhận thanh toán có thể tạo đơn không thu được tiền hoặc thu tiền hai lần.

Phương án hợp lý không phải là **có fallback bằng mọi giá**, mà là **fallback có giới hạn, có điều kiện vào/ra, có chủ sở hữu quyết định và có khả năng xác minh**. Trong một số tình huống, lựa chọn an toàn nhất chính là **tạm ngừng một tính năng**, chỉ cho phép chế độ đọc hoặc trả thông báo rõ ràng thay vì âm thầm trả kết quả sai.

Bài này đặt fallback trong năng lực **DEVOPS_INCIDENT_MANAGEMENT**: phát hiện sự cố, đánh giá severity theo tác động, huy động Incident Command, điều tra, giới hạn hậu quả khi giảm thiểu, xác nhận khôi phục, truyền thông, postmortem không đổ lỗi và cải tiến runbook/diễn tập.

**Kết quả học tập:** Người học có thể:

1. Phân biệt **fallback, failover, degraded mode, retry, circuit breaker, load shedding và rollback** theo mục đích và rủi ro.
2. Xác định **bất biến dữ liệu, bảo mật và nghiệp vụ** không được phá vỡ dù phụ thuộc lỗi.
3. Thiết kế đường dự phòng theo **failure domain, capacity, phiên bản, dữ liệu, quyền và contract** đã được kiểm chứng.
4. Áp dụng giới hạn rõ về **phạm vi, tỷ lệ lưu lượng, đối tượng, tốc độ, ngân sách rủi ro, thời gian và số lần chuyển**.
5. Định nghĩa điều kiện **kích hoạt, không được kích hoạt, phê duyệt, dừng khẩn, rollback/failback và hết hạn**.
6. Kích hoạt theo từng bước, dùng **feature flag/canary, đo trước–sau và ngắt khi vượt guardrail**.
7. Bảo vệ giao dịch **UNKNOWN**, chống tác dụng phụ trùng khi chuyển PSP, DB, region hoặc consumer.
8. Điều phối nhiều đội, ghi decision log, truyền thông suy giảm chức năng và xác minh recovery end-to-end.
9. Diễn tập và kiểm tra fallback theo kịch bản thực tế mà không gây sự cố production ngoài ý muốn.

## 1. Fallback có giới hạn là gì?

**Fallback** là một đường xử lý thay thế được thiết kế để sử dụng khi đường chính không đáp ứng điều kiện vận hành. Đường thay thế có thể **giữ chức năng đầy đủ**, **giảm chất lượng có kiểm soát**, hoặc **từ chối thao tác không an toàn**. “Có giới hạn” nghĩa là sử dụng fallback **không mặc định, không vô thời hạn, không trên mọi lưu lượng**, và không được vượt các ràng buộc dữ liệu, an ninh, công suất và quyền.

Ví dụ:

- API gợi ý sản phẩm chậm: tạm ẩn phần gợi ý và vẫn cho phép xem danh mục.
- Dịch vụ hồ sơ đọc chậm: trả dữ liệu cache có thời hạn **nếu loại dữ liệu và chính sách cho phép**.
- Provider SMS chậm: lưu công việc vào durable queue và hiển thị mã xác nhận trên giao diện, không khẳng định SMS đã giao.
- Thanh toán chậm: hạn chế một phương thức thanh toán và hướng dẫn khách tra trạng thái giao dịch đang chờ.
- Identity Provider không cấp token: tạm chặn tạo phiên mới nếu không có đường xác thực đã được phê duyệt; **không bỏ qua xác thực**.
- Database primary không chắc trạng thái đồng bộ: **không tự đưa replica lên writer** chỉ để khôi phục response nhanh.

**Điểm phân biệt:** Một fallback tốt không chỉ trả ít lỗi kỹ thuật hơn; nó phải **trả một kết quả đúng theo hợp đồng suy giảm đã được chấp thuận**.

## 2. Phân biệt các công cụ thường bị gọi chung là fallback

| Cơ chế | Hành vi | Mục tiêu | Rủi ro chính |
| --- | --- | --- | --- |
| **Fallback** | Chọn phương thức/đường xử lý thay thế | Giữ một phần hoặc toàn phần kết quả khi primary suy giảm | Đường thay thế chưa tương thích hoặc không độc lập |
| **Failover** | Chuyển một dịch vụ/tài nguyên sang instance, region hoặc provider khác | Thay điểm phục vụ chính | Split-brain, thiếu capacity, mất/đọc dữ liệu cũ |
| **Degraded mode** | Chủ động giảm/tắt một khả năng | Bảo toàn chức năng cốt lõi, an toàn | Trả kết quả không đầy đủ hoặc nghĩa vụ nghiệp vụ bị ảnh hưởng |
| **Circuit breaker** | Tạm ngừng gọi một dependency bị lỗi/chậm | Bảo vệ tài nguyên consumer và upstream | Fail-fast không đồng nghĩa khách thành công |
| **Retry** | Gửi lại thao tác theo điều kiện | Vượt qua lỗi thoáng qua | Khuếch đại tải, trùng side effect, hết deadline |
| **Load shedding** | Từ chối bớt công việc trước/đang xử lý | Ngăn quá tải lan rộng | Khách bị từ chối, mất tác vụ nếu báo nhận sai |
| **Traffic shifting** | Chuyển một tỷ lệ traffic sang đường khác | Giảm áp lực hoặc thử đường dự phòng | Dồn traffic vượt quota hoặc lệch dữ liệu |
| **Rollback** | Đưa mã/config về trạng thái trước | Loại bỏ regression của thay đổi | Không tương thích với migration, dữ liệu mới |
| **Read-only mode** | Ngừng nhận write nhưng giữ đọc phù hợp | Ngăn ghi sai/lệch khi data path không an toàn | Dữ liệu đọc có thể cũ; thao tác quan trọng bị khóa |

Những cơ chế này có thể kết hợp: **circuit breaker** bảo vệ Payment Adapter; **degraded mode** tạm ẩn trả trước; **fallback** hiển thị phương thức thanh toán thay thế đã được duyệt. Tuy nhiên, **retry** hay **mở circuit** tự nó không chứng minh mục tiêu nghiệp vụ đã đạt.

### 2.1. Fallback kỹ thuật và fallback nghiệp vụ

**Kỹ thuật:** Dùng vùng/replica/endpoint/provider khác hoặc cache/broker khác. **Nghiệp vụ:** Cho phép trả sau, hiển thị tra cứu trạng thái, giới hạn đặt mới hoặc chuyển sang quy trình hỗ trợ có người. Fallback nghiệp vụ thường đòi hỏi **Business Owner, Finance, Security hoặc Data Owner** chấp nhận tác động, không chỉ thay một cờ cấu hình.

### 2.2. Không có fallback cũng là quyết định thiết kế

Nếu không thể bảo đảm tính nhất quán hoặc an toàn, một **fail-closed response** có thông điệp rõ, mã tham chiếu và cách theo dõi là phương án giảm tác hại hơn một kết quả giả thành công. Không tự coi “availability cao” là lý do để bỏ quy tắc chống gian lận, quyền truy cập hoặc xác nhận dữ liệu.

## 3. Bắt đầu từ mục tiêu người dùng, không bắt đầu từ công tắc chuyển tuyến

Trước khi chọn fallback, xác định **hành trình và bất biến**:

| Hành trình | Mục tiêu tối thiểu | Bất biến không được phá | Fallback có thể cân nhắc |
| --- | --- | --- | --- |
| **Xem danh mục** | Thấy nội dung đúng phạm vi truy cập | Không lộ dữ liệu riêng, tuân thủ freshness | Cache được phép, ẩn gợi ý |
| **Đăng nhập** | Chỉ cấp phiên cho danh tính đúng quyền | Không bỏ token signature/authorization | Thông báo và bảo toàn phiên hợp lệ theo policy; IdP backup đã thử |
| **Thanh toán** | Một ý định mua có trạng thái tiền/đơn rõ ràng | Không thu trùng hoặc tạo đơn đã thanh toán giả | Tạm hạn chế phương thức, chuyển provider **chỉ cho giao dịch mới đủ điều kiện** |
| **Đặt lịch** | Không có hai booking cùng chiếm một slot | Không double booking, không bỏ ghi dữ liệu chuẩn | Read-only/tra cứu, tạm khóa đặt mới |
| **Gửi SMS** | Thông tin đến khách đúng nội dung/thời hạn | Không rò dữ liệu, không gửi trùng quá mức | Durable queue, kênh tra cứu thay thế |
| **Báo cáo** | Báo cáo đúng theo kỳ và quyền | Không sửa/xóa dữ liệu nguồn để đạt tốc độ | Hoãn batch trong hạn cho phép |
| **Điều phối sự cố** | On-call có thông tin và quyền phục hồi | Audit, least privilege và duy trì liên lạc | Bridge/runbook/PAM dự phòng được duyệt |

Một giao dịch **thanh toán thành công muộn** có thể là **rủi ro dữ liệu**, không chỉ lỗi UX. Một SMS trễ có thể là tác động khách hàng nhưng không nhất thiết làm sai bản ghi đặt lịch. Fallback phải dựa trên **kết quả cuối có thể xác minh**, không chỉ HTTP status.

### 3.1. Câu hỏi trước khi thiết kế

1. Người dùng cần hoàn tất **điều gì**, trong thời hạn nào?
2. Nếu dependency mất/chậm, chức năng nào **bắt buộc** và chức năng nào có thể giảm?
3. Có **dữ liệu đã ghi/tác dụng phụ** từ attempt trước chưa?
4. Mức chấp nhận dữ liệu cũ, mất tính năng, tăng thời gian chờ do ai phê duyệt?
5. Phương án dự phòng có **thật sự độc lập với failure domain** đang nghi lỗi?
6. Đội có **khả năng bật, giám sát, dừng và tắt lại** dưới điều kiện incident không?

## 4. Xác định ranh giới lỗi và tính độc lập của đường dự phòng

Chuyển sang vùng B hoặc provider B không có giá trị nếu hai đường cùng phụ thuộc một điểm đang hỏng.

### 4.1. Những failure domain có thể dùng chung

| Failure domain | Ví dụ chia sẻ ẩn | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Region/AZ/network** | Cùng egress, NAT, load balancer, backbone | B có route và capacity độc lập đủ không? |
| **DNS/service discovery** | Hai provider cùng qua resolver lỗi | B có còn cần đúng resolver đang suy giảm không? |
| **Identity/IAM** | Công tắc fallback và cloud B đều cần SSO lỗi | Ai có quyền bật khi SSO không hoạt động? |
| **Secrets/KMS** | Khóa cho đường B cũng từ KMS vùng A | Pod mới ở B lấy được khóa không? |
| **Database/writer** | Hai vùng ghi vào cùng DB hoặc replica chưa được promote | Có fencing, nguồn chuẩn và lag nào? |
| **Quota/account** | PSP-A và PSP-B cùng account quota hoặc cùng gateway | B chịu được traffic chuyển sang không? |
| **Client library/config** | Hai provider đi qua cùng adapter lỗi | Chuyển provider có thật sự bỏ qua regression? |
| **Cloud/vendor upstream** | Hai sản phẩm khác nhau dùng cùng DNS/CDN/IdP | Có phụ thuộc transitive chưa thấy không? |
| **Observability/control plane** | Monitoring và công tắc routing cùng SSO | Có thể kiểm chứng và hoàn tác không? |
| **Con người/quyền** | Một approver/on-call giữ mọi quyền | Có tuyến dự phòng và trách nhiệm rõ không? |

**Độc lập là thuộc tính theo kịch bản**, không chỉ là “hai nhà cung cấp khác tên”. Có thể độc lập với lỗi endpoint nhưng vẫn chung mạng hoặc nguồn dữ liệu. Ghi mức xác minh: **VERIFIED, PARTIALLY_VERIFIED, NOT_TESTED, UNKNOWN**.

### 4.2. Đồ thị đường chính và đường dự phòng

~~~mermaid
flowchart TD
    U["Đơn trả trước hợp lệ"] --> C["Checkout"]
    C --> A["Payment Adapter"]
    A --> P["PSP-A: primary"]
    A -.->|"Nếu đủ điều kiện"| B["PSP-B: fallback"]
    P --> R["Nguồn trạng thái A để đối soát"]
    B --> RB["Nguồn trạng thái B để đối soát"]
    C --> DB["Order/Payment ledger nội bộ"]
    A --> DNS["DNS / Egress dùng chung"]
    P -.-> DNS
    B -.-> DNS
~~~

**Quy ước sơ đồ:** Mũi tên thể hiện luồng xử lý và các phụ thuộc liên quan, không chứng minh B độc lập. Nếu DNS/egress chung hỏng, cả PSP-A và B có thể không phục vụ. Hai nguồn trạng thái **không được tự gộp** thành một mà không có mô hình reconciliation.

## 5. Thiết kế tầng fallback theo mức độ an toàn

Một dịch vụ có thể chuẩn bị nhiều tầng, nhưng **không phải cứ tầng sau là tốt hơn**.

| Tầng minh họa | Cơ chế | Điều kiện sử dụng | Đánh đổi |
| --- | --- | --- | --- |
| **F0 — Bình thường** | Primary đáp ứng đầy đủ | SLI và dữ liệu đạt mục tiêu | Không có suy giảm |
| **F1 — Bảo vệ** | Timeout/retry có ngân sách, giới hạn concurrency, circuit có điều kiện | Slow/error đã xác minh, chính sách cho phép | Một số request bị từ chối nhanh |
| **F2 — Giảm chức năng mềm** | Bỏ gợi ý, giảm batch, cache trong hạn được duyệt | Nhánh không bắt buộc và freshness hợp lệ | Trải nghiệm không đầy đủ |
| **F3 — Đường xử lý dự phòng** | Provider/region/queue khác đã thử | Dữ liệu/công suất/identity/contract đạt readiness | Thao tác chuyển phức tạp, nhiều failure domain |
| **F4 — Chế độ an toàn** | Read-only, tạm chặn thao tác mới, trả trạng thái pending | Không bảo đảm an toàn khi ghi | Tạm mất chức năng nhưng bảo toàn bất biến |

Các nhãn F0–F4 **chỉ là khung đào tạo**, không phải thứ tự bắt buộc. Ví dụ khi nghi double charge, có thể phải chuyển thẳng từ bình thường sang **tạm chặn trả trước** mà không thử tăng timeout hoặc retry.

### 5.1. Chọn tầng theo rủi ro, không theo thứ tự đẹp trên sơ đồ

Nếu chỉ Recommendation API chậm, F2 có thể đơn giản. Nếu Payment Provider chậm và transaction state UNKNOWN, chuyển traffic chỉ được áp dụng cho **ý định mới** hoặc cohort được xác định an toàn; các giao dịch đã gửi tới A cần giữ trạng thái và đối soát. Nếu Identity Provider lỗi, không cho phép truy cập không xác thực chỉ để giữ conversion.

### 5.2. Quan hệ giữa fallback và resilience controls

**Bulkhead** bảo vệ consumer khác khỏi tài nguyên bị giữ; **circuit breaker** giúp fail-fast; **load shedding** ngăn queue phát triển; **fallback** cung cấp đường xử lý khác. Những cơ chế này phải cùng tuân theo **một mục tiêu nghiệp vụ**. Một circuit đã mở không tự có nghĩa fallback trả kết quả đúng; nếu nó trả “success” giả, sự cố biến thành lỗi dữ liệu.

## 6. Ma trận quyết định: có được phép fallback không?

Trước khi bật, đánh giá ít nhất năm trục:

| Trục | Điều kiện tối thiểu | Dấu hiệu không được chuyển |
| --- | --- | --- |
| **Đúng nghiệp vụ** | Hành vi thay thế giữ các bất biến cần thiết | Bỏ bước chống gian lận, ủy quyền, xác nhận tồn kho/tiền |
| **Dữ liệu nhất quán** | Biết nguồn chuẩn, trạng thái pending, tính idempotent và rollback semantics | Không biết attempt trước đã commit, có nguy cơ double write |
| **Capacity/quota** | Đường B có headroom hoặc giới hạn traffic được đo | B đã saturation, quota không đủ, cache/DB không chịu được |
| **Failure-domain independence** | Kịch bản lỗi đang gặp không đánh trúng cả A lẫn B | B dùng cùng thành phần đang lỗi mà không có chế độ khác |
| **Quan sát và điều khiển** | Có metric user outcome, guardrails, quyền bật/tắt, kill switch | Telemetry đứng, không có người có quyền dừng |
| **Bảo mật/tuân thủ** | Quyền, dữ liệu, mã hóa, retention và hợp đồng được duyệt | Phải tắt TLS/MFA hoặc đưa dữ liệu qua kênh trái policy |
| **Khả năng trở lại** | Có exit criteria, cách drain/backfill/failback | Một khi chuyển thì không biết làm sao ngừng an toàn |

**Nếu thiếu một điều kiện bắt buộc**, kết quả không nhất thiết là “đứng nhìn”: có thể chọn **bảo vệ tải, tạm ngừng chức năng hoặc thông báo trạng thái chưa rõ**. Nhưng không biến UNKNOWN thành “đã đủ điều kiện”.

## 7. “Có giới hạn” phải được định nghĩa thành biến vận hành

Một câu “bật fallback tạm thời” quá mơ hồ để có thể kiểm toán. Mỗi phương án cần các giới hạn rõ ràng và phép đo tương ứng.

### 7.1. Các loại giới hạn

| Loại giới hạn | Ví dụ đào tạo | Cần giám sát |
| --- | --- | --- |
| **Traffic share** | Bắt đầu ở một cohort được phép, tối đa 5% rồi đánh giá | Request/operation count và business success của cohort |
| **Rate/concurrency** | Không vượt hạn mức provider B hoặc pool dự phòng | In-flight, QPS, 429, queue, saturation |
| **Region/tenant** | Chỉ region A, tenant thử nghiệm được phép | Không lan sang vùng/khách ngoài scope |
| **Loại operation** | Chỉ read-only hoặc giao dịch mới chưa gửi provider A | Operation type, pending state, duplicate attempts |
| **Thời gian** | Hết hiệu lực sau mốc được phê duyệt, có review checkpoint | Duration, review_at, expiry |
| **Dữ liệu/freshness** | Chỉ cache có age dưới giới hạn đã duyệt | Cache age, consistency và source version |
| **Rủi ro nghiệp vụ** | Không vượt lượng giao dịch pending hoặc giá trị rủi ro được owner chấp nhận | UNKNOWN count/age, reconciliation throughput |
| **Số lần chuyển** | Không toggle liên tục; có cooldown và kiểm soát failback | State transitions, flap count |
| **Năng lực quan sát** | Dừng ramp nếu thiếu SLI hoặc log audit | Collector freshness, evidence coverage |

Các con số ví dụ **không phải ngưỡng bắt buộc**; tổ chức phải định nghĩa theo công suất, yêu cầu pháp lý, dữ liệu và hành trình.

### 7.2. Giới hạn không chỉ là tỷ lệ phần trăm

5% traffic có thể tương đương 10 req/s lúc thấp điểm nhưng 2.000 req/s trong peak. Vì vậy cần kết hợp **percentage + absolute rate + concurrency + quota + business-risk budget**. Mỗi giới hạn phải có **nguồn đo và hành vi khi chạm limit**.

### 7.3. Cách xử lý khi đến hạn

Expiry **không được mù quáng chuyển về primary** nếu primary vẫn lỗi, hoặc chuyển mọi giao dịch pending sang một provider khác. Tới hạn, người có trách nhiệm phải **review, gia hạn có căn cứ, thu hẹp phạm vi hoặc chọn chế độ an toàn** theo policy. Tự động hết hạn có thể phù hợp cho flag ít rủi ro; với dữ liệu stateful cần logic hết hạn đã được chứng minh an toàn.

## 8. Các điều kiện kích hoạt và ngưỡng chống dao động

### 8.1. Những tín hiệu đầu vào

- **User outcome:** Tỷ lệ hoàn tất hợp lệ trong hạn giảm, hoặc thao tác cốt lõi không thể hoàn thành.
- **Dependency SLI:** Timeout/5xx/latency/backlog age tăng đúng endpoint/tenant/region.
- **Nguồn đo tin cậy:** Metric mới, đủ samples, độc lập khi cần; không kích hoạt chỉ vì stale dashboard.
- **Capacity:** Queue/pool đang tiến gần saturation, retries khuếch đại.
- **Dữ liệu:** UNKNOWN transactions, replication lag, DLQ, duplicate risk.
- **Readiness B:** Capacity, quyền, cert, schema, last verified và đường điều khiển đang hoạt động.

### 8.2. Không bật chỉ từ một tín hiệu nhiễu

Ví dụ p99 provider tăng ở một phút chỉ có 12 request; việc tự động switch 100% traffic có thể tạo incident lớn hơn. Cần so **user SLI, sample size, thời lượng, scope và cơ chế lỗi**. Ngược lại, không cần chờ 30 phút nếu một bất biến dữ liệu nghiêm trọng đã bị đe dọa.

### 8.3. Hysteresis, cooldown và tránh flapping

Nếu điều kiện bật và tắt dùng đúng một ngưỡng latency, hệ thống có thể liên tục chuyển A↔B khi giá trị dao động gần ngưỡng. Nên thiết kế:

- **Điều kiện bật** có bằng chứng đủ và thời gian đánh giá phù hợp;
- **Điều kiện tắt khác biệt**, yêu cầu primary phục hồi ổn định lâu hơn theo SLO/traffic thật;
- **Minimum dwell/cooldown** phù hợp nghiệp vụ;
- **Manual hold** hoặc tạm khóa tự động hóa trong major incident khi người có quyền đang điều tra;
- **Giới hạn số lần chuyển** và cơ chế cảnh báo flapping.

Những cơ chế này không được dùng để trì hoãn **hard stop về mất dữ liệu hoặc an toàn**. Nếu bất biến bị vi phạm, phải chặn thao tác nguy hiểm ngay theo thiết kế.

## 9. Phân quyền: ai có thể đề xuất, duyệt, bật và xác nhận?

| Hành động | Vai trò thường liên quan | Không tự suy ra |
| --- | --- | --- |
| Phát hiện & tuyên bố incident | On-call/IC theo policy | Root cause đã được chứng minh |
| Đề xuất fallback | Service Owner/Technical Lead | Người đề xuất có quyền chấp nhận rủi ro |
| Đánh giá data integrity | Data/Payment/Booking Owner | Chỉ kiểm tra app error rate là đủ |
| Chấp nhận mất tính năng/giới hạn đối tượng | Business/Product/Risk Owner | IC tự quyết mọi trade-off |
| Duyệt thay route, DB writer, credential | Network/DB/Security approver | Admin access = risk acceptance |
| Bật/tắt flag hoặc routing | Operator được ủy quyền | Biết công tắc là được phép dùng |
| Giám sát & xác nhận | Verifier độc lập khi cần | Dashboard provider xanh = user success |
| Truyền thông khách hàng/đối tác | Communications/CS authority | Giả thuyết kỹ thuật được công bố như sự thật |

**IC điều phối một quyết định nhất quán**, giúp các nhóm không cùng thay routing, timeout hoặc feature flags xung đột. IC không mặc nhiên thay thế chủ miền rủi ro tài chính, riêng tư, dữ liệu hoặc an ninh.

### 9.1. Quyết định khẩn và đường dự phòng approver

Danh mục quyền nên chuẩn bị **primary và alternate approver**, phương thức liên hệ khi SSO/Chat lỗi, hạn phản hồi và quy trình emergency theo policy. Nếu không có người có thẩm quyền, **không tự xem sự im lặng là phê duyệt**. Dùng chế độ an toàn hoặc tuyến chuyển cấp đã được duyệt.

### 9.2. Mẫu ghi quyết định tối thiểu

~~~text
Incident / decision ID: <INC-ID / DEC-ID>
Proposed fallback: <tên và phiên bản phương án>
Facts and uncertainties: <evidence refs, quality, affected cohorts>
Eligibility and excluded operations: <đối tượng được/không được chuyển>
Required invariants: <data, security, business>
Limits: <traffic, QPS, duration, account, risk budget>
Approval: <owner, approver, time, expiry>
Executor/verifier: <roles>
Activation plan: <stage order, change refs, stop condition>
Rollback/failback: <cách xử lý pending/route/data>
Next checkpoint: <timestamp + timezone>
~~~

## 10. Trạng thái vận hành fallback phải được định nghĩa rõ

Chỉ có cờ ON/OFF thường thiếu để biểu diễn kiểm chứng, ramp, tạm dừng, failback và hậu quả còn tồn.

### 10.1. Mô hình trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> ELIGIBILITY_CHECK: SLI xấu / người trực đề xuất
    ELIGIBILITY_CHECK --> BLOCKED_SAFE_MODE: Thiếu điều kiện hoặc hard stop
    ELIGIBILITY_CHECK --> READY: Đã xác minh và duyệt
    READY --> CANARY: Bật phạm vi nhỏ
    CANARY --> RAMP: User SLI và guardrail đạt
    CANARY --> ABORTED: Guardrail lỗi / mất quan sát
    RAMP --> HOLD: Đạt giới hạn kế hoạch
    RAMP --> ABORTED: Tác động lan rộng / sai dữ liệu
    HOLD --> RECOVERY_CHECK: Primary ổn định, đủ điều kiện tắt
    RECOVERY_CHECK --> FAILBACK: Đã duyệt return path
    FAILBACK --> NORMAL: Data và user journey đã xác minh
    RECOVERY_CHECK --> HOLD: Chưa đủ điều kiện
    BLOCKED_SAFE_MODE --> ELIGIBILITY_CHECK: Có bằng chứng / phương án mới
    ABORTED --> BLOCKED_SAFE_MODE: Chuyển sang chế độ an toàn
~~~

**Sơ đồ là khung logic**, không phải chỉ thị phần mềm tự động chuyển mọi trạng thái. **ABORTED** có thể yêu cầu drain/refund/reconcile hoặc hold traffic, không nhất thiết đơn giản là bật lại primary. Tất cả transition có stateful side effects phải được review.

### 10.2. Vì sao cần READY trước CANARY?

READY nghĩa là đã kiểm tra **công suất, độc lập lỗi, quyền, contract, dữ liệu, metric, stop conditions và exit path** theo phạm vi. Việc có nút bật trong dashboard **không đủ** để chuyển sang CANARY.

### 10.3. Khi nào dừng tăng tỷ lệ?

Ngay khi chạm bất kỳ điều kiện nào: business success không cải thiện, p95/p99 B xấu, QPS/quota B sắp vượt, UNKNOWN count tăng, duplicate side effects, dữ liệu không nhất quán, audit/metric không đủ mới, nhóm khách ngoài scope bị tác động hoặc approver yêu cầu dừng.

## 11. Thiết kế giới hạn tải và công suất của đường B

### 11.1. Mô hình sức chứa đơn giản

Gọi **Q** là số operations/giây toàn dịch vụ, **r** là tỷ lệ chuyển sang B, **a** là số attempts trung bình/operation trên B. Tải thêm gần đúng lên B là:

**Tải thêm B (attempts/s) ≈ Q × r × a**.

Ví dụ minh họa: Q=600 logical operations/s, r=0,10, a=1,2 → khoảng **72 attempts/s** bổ sung lên B. Nếu B chỉ còn 50 req/s headroom trong cùng quota, tỷ lệ 10% có thể quá lớn dù nhìn nhỏ. Phép tính còn bỏ qua bursts, phương thức API, retries từ nhiều tầng và pool bottleneck; cần thử bằng dữ liệu thật và guardrails.

### 11.2. Không chỉ kiểm tra throughput

| Khía cạnh | Câu hỏi readiness |
| --- | --- |
| **QPS và burst** | Provider/vùng B có đủ quota theo endpoint/account? |
| **Concurrency** | Pool, thread, connection, DB sessions chịu được peak? |
| **Latency tail** | p95/p99 vẫn trong deadline khi có traffic mới? |
| **Dữ liệu** | Replica lag, RPO/RTO, writer role, idempotency đã được kiểm tra? |
| **Thời gian khởi động** | Cache warm, DNS/TLS, KMS/secret/cert, autoscale đủ nhanh? |
| **Phương thức** | B hỗ trợ cùng API, currency, business rule, callbacks? |
| **Đường trả về** | Có cách drain, compare, reconcile và failback an toàn? |

### 11.3. Warm standby, cold standby, active-active

- **Warm standby** có tài nguyên sẵn một phần; cần biết thời gian scale/warm cache.
- **Cold standby** có thể cần triển khai, cấp secrets, tạo kết nối và đồng bộ dữ liệu; không phù hợp với mục tiêu phục hồi nhanh nếu chưa diễn tập.
- **Active-active** có thể giảm thời gian chuyển nhưng tăng độ phức tạp **ownership, conflict resolution và nhất quán dữ liệu**.

Không tuyên bố B “ready” chỉ vì có health check 200 khi tải nhỏ.

## 12. Kiểm soát điều kiện được chuyển theo một ý định nghiệp vụ

Với hệ thống có side effect, đơn vị chuyển không nên chỉ là **HTTP request**; cần gắn với **logical business operation** để biết attempt nào đã đi qua đường A.

### 12.1. Trạng thái operation mẫu

| Trạng thái | Ý nghĩa | Có được gửi B không? |
| --- | --- | --- |
| **NEW_UNSENT** | Ý định chưa gửi bất kỳ request có side effect tới A | Có thể, nếu B hỗ trợ và thuộc scope được duyệt |
| **SENT_TO_A_PENDING** | Request đã gửi, chưa biết kết quả cuối | **Không tự gửi B** |
| **A_CONFIRMED_SUCCESS** | A ghi nhận thành công | Không tạo giao dịch tương đương mới ở B |
| **A_CONFIRMED_FAILURE** | A xác nhận thất bại cuối theo contract | Cần kiểm tra nghiệp vụ, phương thức và quyền trước khi chọn B |
| **RECONCILING** | Đang đối soát provider và ledger nội bộ | Không tạo thêm side effect ngoài quy trình |
| **COMPLETED_ON_B** | Đã hoàn tất qua B | Ghi provider reference, callback và settlement trên B |

**Timeout không phải A_CONFIRMED_FAILURE.** Một provider có thể commit thanh toán khi client hết deadline. Việc tạo idempotency key mới và gửi B chỉ vì timeout có thể làm **thu tiền trùng qua hai nhà cung cấp**, vì idempotency của A và B thường **không chia sẻ namespace**.

### 12.2. Cần một nguồn trạng thái cuối và cơ chế đối soát

Một cấu trúc hữu ích:

1. **Business operation ID** duy nhất cho ý định người dùng.
2. **Routing decision** được ghi bền vững trước thao tác side effect khi phù hợp.
3. **Provider-specific reference** và idempotency key theo hợp đồng mỗi nhà cung cấp.
4. **State machine** thể hiện pending/unknown/confirmed/reconciliation.
5. **Webhook/inbox** khử trùng sự kiện và đối soát tình huống response tới muộn.
6. **Quy trình manual remediation** có quyền, audit và giới hạn khi tự động đối soát không đủ.

Không giả định exactly-once processing ở mọi thành phần chỉ vì HTTP/queue có retry. Cần các bất biến **kết quả có thể kiểm tra** và ứng phó trùng lặp.

## 13. Feature flag, traffic router và kill switch

Fallback nên có **điểm điều khiển rõ**: ai đổi trạng thái, trạng thái được ghi ở đâu, cách thay đổi lan tới các instance và làm sao tắt nhanh. Không nên dựa vào việc operator chỉnh nhiều biến môi trường thủ công trên hàng chục service trong lúc khẩn.

### 13.1. Các thành phần của một cơ chế điều khiển

| Thành phần | Vai trò | Rủi ro cần xử lý |
| --- | --- | --- |
| **Feature flag / routing policy** | Bật đường fallback cho cohort/operation đã chọn | Flag stale, nhầm môi trường, áp dụng ngoài scope |
| **Eligibility checker** | Chặn operation không đủ điều kiện | Thiếu state/idempotency, predicate không nhất quán |
| **Traffic splitter** | Giữ tỷ lệ, rate và quota B trong giới hạn | Percentage không giới hạn được burst/attempts |
| **Rate/concurrency limiter** | Bảo vệ B và shared pools | Throttle thiếu công bằng hoặc từ chối nhầm operation đã nhận |
| **Kill switch** | Dừng **nhận thêm operation mới** vào đường rủi ro | Vô tình hủy operation đang pending hoặc xóa trạng thái |
| **Audit trail** | Ghi approver, actor, scope, phiên bản và thời gian | Không truy vết được khi cần postmortem |
| **Telemetry hooks** | So sánh user outcome/guardrails trước–sau | Thiếu data freshness khiến ramp sai |
| **Expiry/review policy** | Buộc xem lại chế độ tạm | Tự revert nguy hiểm khi stateful data chưa sẵn |

**Kill switch phải có semantics cụ thể.** “Tắt provider B” có thể chỉ chặn **giao dịch mới**, trong khi webhook/settlement/reconciliation từ B vẫn phải được xử lý để hoàn tất những giao dịch đã nhận. Không xóa credential, callback route hoặc database mapping của B khi các operation pending vẫn tồn.

### 13.2. Kiểm soát sự nhất quán của flag

Một số instance có thể nhận cấu hình mới muộn do cache, control-plane outage hoặc network partition. Vì vậy cần:

- **Policy version/epoch** để nhận biết route đang dùng, và log phiên bản cho mỗi operation.
- **Scope cố định theo operation**: Một ý định không nên nhảy A→B→A giữa các attempts mà không có logic reconciliation.
- **Default an toàn** khi không tải được flag; không bật fallback rủi ro chỉ vì config service không reachable.
- **Kiểm tra tính hội tụ** giữa instances và vùng, có chỉ số traffic thực tế đi A/B.
- **Quy tắc ghi đè trong major incident** tránh tự động hóa và người trực liên tục đảo cấu hình.

### 13.3. Nếu flag service cùng failure domain với primary?

Đường kích hoạt có thể không hoạt động khi cần nhất. Thiết kế có thể dùng cấu hình dự phòng đã ký, local cache và cơ chế break-glass được kiểm soát, nhưng phải đánh giá **auth, expiry, rollback và audit**. Không vì control plane lỗi mà bỏ kiểm tra quyền thay đổi production.

## 14. Ví dụ cấu hình chính sách fallback có giới hạn

Mẫu YAML dưới đây chỉ mô tả **policy ở mức khái niệm**, không thể áp dụng trực tiếp vào Kubernetes, service mesh hay feature flag vendor.

~~~yaml
fallback_policy:
  id: payment-psp-b-bounded
  version: "example-1.0"
  environment: production
  service: payment-adapter
  primary_dependency: psp-a
  alternative_dependency: psp-b
  default_state: DISABLED
  automatic_activation: false

  eligible_operations:
    - new_prepaid_authorizations_not_sent_to_psp_a
  excluded_operations:
    - any_operation_with_unknown_psp_a_state
    - refunds_without_approved_mapping
    - subscription_renewals_not_verified_on_psp_b
    - unsupported_payment_method_or_currency

  prerequisites:
    - verified_psp_b_contract_and_credentials
    - capacity_and_quota_checked_for_current_window
    - independent_network_and_dns_path_checked
    - provider_specific_idempotency_and_ledger_ready
    - callback_and_reconciliation_pipeline_healthy
    - user_journey_and_data_integrity_metrics_fresh
    - approved_risk_owner_and_change_authority

  limits:
    initial_cohort: approved_internal_test_segment
    initial_traffic_percent: 1
    maximum_traffic_percent: 5
    maximum_additional_attempts_per_second: "<approved_qps_limit>"
    maximum_in_flight_operations: "<approved_concurrency_limit>"
    maximum_unreconciled_operations: "<approved_risk_budget>"
    maximum_active_duration: "<approved_time_window>"
    minimum_review_interval: "<approved_checkpoint_interval>"
    maximum_state_transitions: "<approved_switch_limit>"

  required_guardrails:
    - timely_valid_checkout_completion
    - duplicate_or_conflicting_payment_state
    - provider_b_latency_timeout_429_and_5xx
    - provider_b_quota_and_pool_pressure
    - operation_routing_version_and_scope
    - pending_psp_a_and_psp_b_reconciliation
    - callback_delay_queue_age_and_dead_letters
    - metrics_freshness_and_audit_availability

  stop_conditions:
    - any_duplicate_charge_evidence
    - state_inconsistency_or_unbounded_pending_operations
    - traffic_outside_approved_scope
    - provider_b_capacity_guardrail_breached
    - telemetry_or_audit_insufficient_for_verification
    - incident_commander_or_risk_owner_requests_stop

  rollback_policy:
    halt_new_routing_to_psp_b: true
    preserve_psp_b_callback_processing: true
    preserve_psp_b_reconciliation_access: true
    route_existing_operations_by_recorded_provider: true
    do_not_auto_resend_unknown_operations: true
    require_safe_primary_recovery_before_failback: true

  governance:
    technical_owner: payments-oncall
    business_risk_owner: payments-business-duty
    data_owner: payment-ledger-duty
    vendor_liaison: provider-relations-duty
    operator: authorized-deployment-operator
    verifier: checkout-reliability-duty
    incident_record: "<approved incident record>"
~~~

**Ý nghĩa:** 1% hay 5% là số **minh họa**, không phải khuyến nghị thực; các limit dạng placeholder phải được điền theo capacity/contract và được phê duyệt. Mẫu **không tự chứng minh tính an toàn**. Nếu callback/reconciliation chưa sẵn, không được bỏ điều kiện chỉ để “bật thử”.

### 14.1. Vì sao cần giới hạn theo operation?

Một route theo percentage ở gateway thường chọn **HTTP attempts**. Khi client retry, cùng một ý định có thể đi tới hai provider khác nhau. Muốn an toàn với thanh toán, quyết định route nên gắn vào **business operation ID**, được giữ qua retries và callback.

### 14.2. Vì sao phải giữ đường callback sau khi ngắt fallback?

Provider B có thể phát webhook chậm vài phút/giờ; đã dừng gửi giao dịch mới không có nghĩa giao dịch cũ đã kết thúc. Xóa listener hoặc key B sẽ khiến những giao dịch trước đó **không thể được ghi nhận/đối soát**, biến một giải pháp tạm thành sự cố dữ liệu kéo dài.

## 15. Cách thử readiness trước incident

Một fallback **chỉ tồn tại trong sơ đồ** không nên được coi là sẵn sàng. Cần kiểm chứng từng tầng.

### 15.1. Ma trận thử nghiệm

| Lớp kiểm chứng | Bài thử | Bằng chứng |
| --- | --- | --- |
| **Connectivity** | DNS/TLS/mTLS/egress tới B từ vùng cần dùng | Connection metrics, certificate/trust validation |
| **Authentication & permissions** | Service account, API scopes, secret rotation | Audit và authentication test được duyệt |
| **Contract** | Payload, enum, phương thức, idempotency, webhook | Contract tests và sanitized responses |
| **Functionality** | Giao dịch synthetic trong sandbox hoặc test account | Kết quả provider + ledger nội bộ đúng |
| **Data correctness** | Pending/unknown, dedup, out-of-order callbacks | Reconciliation test, invariants |
| **Capacity** | Tải tương ứng với giới hạn kế hoạch | QPS, concurrency, p95/p99, quota headroom |
| **Failure-domain independence** | Giả lập lỗi A/DNS/egress có kiểm soát | B tiếp tục trong phạm vi đã thử |
| **Control/rollback** | Bật một cohort, dừng, giữ pending, tắt route | Audit, policy version, đúng operation |
| **Observability** | SLI/guardrails/alert cho B | Freshness, coverage, kill-switch detection |
| **Business/communications** | Mô phỏng thông báo khi một chức năng giảm | Mẫu duyệt, hỗ trợ khách, owner |

### 15.2. Không dùng production làm nơi thử mù

Có thể thử ở **staging, sandbox, tài khoản test**; phải thừa nhận độ khác biệt về quota, load, data và contract với production. Nếu cần game day trên production, yêu cầu **approval, vùng/cohort giới hạn, monitoring độc lập, operator và stop condition**. Không cố làm hỏng DNS hoặc thu tiền thật chỉ để kiểm chứng fallback.

### 15.3. Độ mới của bằng chứng

Fallback đã chạy một lần cách đây nhiều tháng có thể không còn hợp lệ sau **SDK upgrade, account/quota change, certificate rotation, schema migration, thay provider, thay region, event format hoặc IAM policy**. Catalog cần ghi **verified_at, environment, scope, evidence, owner, expiry/review trigger**.

**VERIFIED trong sandbox** không đồng nghĩa **VERIFIED under production peak**. Dùng nhãn **PARTIALLY_VERIFIED** khi mới thử một phần.

## 16. Kích hoạt có thứ tự: từ kiểm tra đến canary, ramp và hold

### 16.1. Giai đoạn 0 — Chuẩn bị bằng chứng

Trước quyết định:

1. Ghi incident ID, **user impact**, phạm vi, thời gian, telemetry freshness.
2. Xác định rõ **lỗi primary** và **giả thuyết cạnh tranh**; không cần biết chắc root cause để có thể giảm tác động, nhưng phải biết điều kiện an toàn.
3. Đo baseline: timely valid completion, error/timeouts, pool/queue, pending transactions, tải A/B.
4. Xác nhận điều kiện **B readiness** trong cùng môi trường và loại operation.
5. Kiểm tra bất biến, quyền quyết định, approver, operator, verifier và thời hạn.
6. Ghi kế hoạch **stop, pause, failback, giữ callback và đối soát**.

### 16.2. Giai đoạn 1 — Bật cohort nhỏ

Chỉ đưa **operation mới đủ điều kiện** tới B, trong giới hạn đã duyệt. Nếu là sản phẩm có side effect, dùng **routing stickiness** theo business operation ID. Một canary một phút không có đủ volume **không chứng minh** p99 hoặc idempotency an toàn; phải có sample/window theo kế hoạch và các kiểm thử data invariants.

**Không** chỉ nhìn traffic percentage: kiểm tra QPS, attempts, concurrency, method/region, provider account, callbacks, dữ liệu order và số lượng operation đang chờ.

### 16.3. Giai đoạn 2 — Đánh giá trước khi tăng tỷ lệ

Giữ/đi tiếp chỉ khi:

- Timely user outcome cải thiện hoặc ít nhất không xấu hơn theo mục tiêu;
- Không có duplicate/inconsistent state và UNKNOWN count được kiểm soát;
- B còn đủ capacity/quota, tail latency và error hợp lệ;
- Không có blast radius mới ở shared DB, DNS, egress hoặc callback pipeline;
- Telemetry/audit đầy đủ và người có quyền vẫn đang theo dõi;
- Thời gian/quy mô nằm trong scope được phê duyệt.

Nếu thiếu dữ liệu hoặc tín hiệu trái chiều, chọn **HOLD**, thu hẹp hoặc **ABORT** theo policy; không tăng tỷ lệ chỉ để “có dữ liệu nhiều hơn” khi đã có rủi ro.

### 16.4. Giai đoạn 3 — Giữ trạng thái trong hạn

Khi đạt giới hạn traffic/capacity, **không tự động tiếp tục ramp**. Duy trì checkpoint, owner, expiry và theo dõi các tác vụ pending. Có thể phải giữ chế độ giảm chức năng dù provider chính chưa bình thường.

### 16.5. Giai đoạn 4 — Kiểm tra primary và chuyển về

Đo primary đã ổn định ở **lưu lượng thật hoặc kiểm thử an toàn tương đương**, không chỉ health check. Có kế hoạch chuyển **operation mới** về A và tiếp tục xử lý callback/ledger từ B. Đối với DB/region, phải xử lý đồng bộ, writer role và data divergence; không thực hiện kiểu “đổi DNS trở lại” khi dữ liệu chưa sẵn.

## 17. Playbook kích hoạt từng bước (dùng với runbook đã phê duyệt)

### 17.1. Trước khi bật

| Bước | Người chịu trách nhiệm | Tiêu chí PASS |
| --- | --- | --- |
| **Impact check** | On-call/IC | Có affected journey, volume/cohort và nguồn đo mới |
| **Safety check** | Data/Security/Business owners | Bất biến và giao dịch UNKNOWN đã có cách kiểm soát |
| **Readiness check** | Technical Lead/Provider Owner | B hoạt động, đủ quota/capacity/contract trong scope |
| **Approval** | Approver đúng miền | Quyết định có ID, giới hạn, hạn và stop conditions |
| **Execution plan** | Operator | Từng bước, phạm vi, policy version, đường dừng |
| **Verification plan** | Verifier/Scribe | Dashboard, business samples, mốc kiểm tra và người xác nhận |

### 17.2. Trong khi bật

- Operator thông báo **sẽ thực hiện** cùng change ID và scope trong incident bridge.
- Chỉ bật trạng thái **CANARY** ở cohort đã duyệt.
- Scribe ghi timestamp, actor, config/policy revision và kết quả thực tế.
- Verifier đo **tại hai đường A/B** và user outcome, không chỉ error của A.
- Technical Lead theo dõi p95/p99, 429, saturation, routing drift, pending.
- Data Owner kiểm chứng **không duplicate, không sai trạng thái**, hoặc kích hoạt hard stop.
- IC chỉ cho tăng tỷ lệ khi đủ evidence và nằm trong giới hạn.

### 17.3. Sau khi bật

- Ghi trạng thái hoạt động, **review_at/expires_at** và người giữ on-call.
- Cập nhật Communications/CS về tính năng bị hạn chế và hướng dẫn khách.
- Theo dõi **pending, reconciliation và queue age** suốt thời gian fallback.
- Tạo checkpoint để đánh giá primary recovery và exit path, không để fallback thành mặc định mới vô hạn.

**Không có bước “bật 100% để xem sao”.** Nếu B đã được thử với toàn tải, policy vẫn cần chỉ rõ vì sao được phép chuyển diện rộng trong bối cảnh sự cố này.

## 18. Quan sát sức khỏe fallback theo kết quả người dùng

### 18.1. Dashboard tối thiểu

| Vùng | Metric | Tại sao quan trọng |
| --- | --- | --- |
| **Journey** | Timely valid completion, user errors/rejections theo cohort A/B | Fallback có thật sự giúp khách? |
| **Routing** | Logical operations được đưa A/B, flag version, scope drift | Kiểm tra tỷ lệ và eligibility |
| **Capacity** | Provider B QPS, in-flight, quota, 429, pool wait | Ngăn B trở thành điểm nghẽn mới |
| **Latency** | p50/p95/p99, timeout và threshold violations | Tránh “2xx nhưng quá chậm” |
| **Data** | UNKNOWN, duplicate, order/provider ledger mismatch | Bảo toàn tính đúng đắn |
| **Async** | Callback age, queue depth, oldest age, DLQ, dedup | Fallback có hoàn thành tác vụ sau? |
| **Independence** | DNS/egress/shared DB/SSO trạng thái theo vùng | Kiểm tra không cùng lỗi A |
| **Safety** | Audit, secret/mTLS validity, metric freshness | Có thể kiểm soát và chứng minh kết quả |

### 18.2. Một metric “cải thiện” có thể đánh lừa

Nếu circuit breaker mở, upstream 5xx giảm vì **không còn gọi upstream**, không phải provider khỏe. Nếu chuyển 1% traffic sang B và B 100% thành công nhưng 99% khách vẫn không mua được, **mức cải thiện tổng thể rất hạn chế**. Nếu queue depth giảm vì mất event hoặc chuyển DLQ, đó không phải recovery.

**Mẫu số là logical business operations hợp lệ**, không phải HTTP attempts. Với điều kiện A/B, đo cùng loại operation và lưu ý khác biệt cohort, region, quota; không so tỷ lệ thành công của một cohort nội bộ đơn giản với production hỗn hợp để kết luận.

## 19. Dừng khẩn không có nghĩa xóa công việc đã nhận

Một kill switch phải quy định rõ:

1. Dừng **nhận thêm operation mới** qua đường fallback rủi ro.
2. **Không** tự chuyển lại những operation đang pending/UNKNOWN sang A.
3. Giữ callback endpoints, transaction-status query và reconciliation job cần thiết.
4. Để các job/queue đã nhận được **drain hoặc hold an toàn**, không discard rồi ACK.
5. Thu thập evidence trước thay đổi nếu không cản trở an toàn; ghi actor/approver.
6. Giao owner cho side effects còn tồn, có hạn và cách thông báo khách.
7. Chọn **safe mode** cho yêu cầu mới: reject rõ, read-only hoặc phương án kinh doanh được duyệt.

### 19.1. Abort, rollback, failback là ba việc khác nhau

- **Abort ramp:** Dừng tăng và không đưa thêm traffic mới vào B.
- **Rollback configuration:** Hoàn tác flag/route trong scope; không tự đảo dữ liệu đã ghi.
- **Failback:** Chuyển chức năng phục vụ mới về A khi A/data/control plane đủ điều kiện; cần kế hoạch quản lý giao dịch/hàng đợi đã chạy qua B.

Một service có thể **abort ramp ngay** nhưng tiếp tục **xử lý callback từ B hàng giờ**, và chỉ failback cho operation mới sau khi A ổn định.

## 20. Đường trở lại primary và kiểm soát chuyển qua lại

### 20.1. Điều kiện primary recovered

Đường A có bằng chứng phục hồi **đúng endpoint/method/tenant/region**, khả năng xử lý ổn định khi chịu traffic dự kiến; không chỉ một status page xanh. Phải kiểm tra retry amplification, error budget, business success, dữ liệu và dependencies ẩn như DNS/KMS/egress.

### 20.2. Thực hiện failback có kiểm soát

1. Giữ phiên bản policy A/B có thể truy vết cho từng logical operation.
2. Bắt đầu đưa **operation mới** về A theo scope/rate đã duyệt.
3. Không chuyển lại operation đã commit hoặc đang pending ở B mà không có reconciliation.
4. Kiểm chứng data consistency, latency, quota và user outcome cho cả hai nhóm.
5. Tiếp tục nhận webhook, xử lý settlement, retention và audit của B cho tới khi dữ liệu hoàn tất.
6. Chỉ đóng đường B theo chính sách sau khi không còn nghĩa vụ/tác vụ liên quan.
7. Ghi điều kiện exit, thời điểm, owner và những giới hạn còn tồn để postmortem.

### 20.3. Cooldown để tránh flapping

Đừng dùng cùng một ngưỡng timeout để chuyển A→B và B→A ngay lập tức. Dùng đánh giá theo thời gian, tín hiệu user outcome, **minimum dwell/cooldown** và review thủ công khi có rủi ro; nhưng nếu phát hiện double charge/sai dữ liệu, **hard stop ưu tiên hơn cooldown**.

## 21. Mẫu pseudocode lọc eligibility an toàn

Đây là **giả mã định hướng**, không phải đoạn mã cắm vào hệ thống thanh toán thật. Nó cố ý **không tự động retry giao dịch đã gửi**, và tất cả hàm kiểm chứng cần được thiết kế, thử và kiểm toán trong hệ thống cụ thể.

~~~text
function choose_route(operation, policy, current_health):
    if policy.disabled_or_expired:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if not operation.is_new_or_proven_unsent:
        return ROUTE_BY_DURABLE_EXISTING_OPERATION_RECORD

    if operation.type not in policy.allowed_types:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if operation.region_or_tenant not in policy.allowed_scope:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    if not current_health.telemetry_fresh:
        return SAFE_MODE_AND_ALERT

    if not current_health.alternative_capacity_ok:
        return SAFE_MODE_AND_ALERT

    if not current_health.data_and_security_guards_ok:
        return SAFE_MODE_AND_ALERT

    if policy.risk_budget_reached or policy.duration_limit_reached:
        return SAFE_MODE_AND_REQUIRE_REVIEW

    if deterministic_routing_bucket(operation.business_id) not eligible:
        return PRIMARY_OR_APPROVED_SAFE_MODE

    # Ghi route id + policy version bền vững trước side effect.
    # Việc ghi phải chống race/double-routing giữa nhiều request.
    if not persist_route_decision_atomically(operation, ALT_PROVIDER):
        return ROUTE_BY_EXISTING_DURABLE_RECORD_OR_SAFE_MODE

    return ALT_PROVIDER_WITH_PROVIDER_SCOPED_IDEMPOTENCY

function on_timeout(operation):
    mark_operation_state_unknown_if_outcome_unclear(operation)
    schedule_authorized_status_query_or_reconciliation(operation)
    return PENDING_MESSAGE_NOT_A_NEW_CHARGE
~~~

**Điểm đặc biệt cần thử:** Hai request đồng thời cho một business ID không được cùng thắng và tạo route khác nhau. Atomic decision/idempotency cần được triển khai với nguồn dữ liệu đủ nhất quán, không chỉ dùng cache local. Phương án **PRIMARY_OR_APPROVED_SAFE_MODE** phải do service owner định nghĩa; khi primary vẫn đang lỗi, không tự gửi request lại chỉ vì fallback không được chọn.

## 22. Fallback cho dữ liệu đọc và cache: giới hạn freshness

Trong lỗi read-heavy, cache là phương án hấp dẫn vì dễ giảm latency. Nhưng **dữ liệu cũ là một dạng thay đổi hợp đồng**, không luôn vô hại.

| Dữ liệu | Có thể xem xét cache/serve-stale? | Điều kiện |
| --- | --- | --- |
| Bài viết công khai, tài nguyên tĩnh | Thường có thể nếu policy cho phép | TTL/version và quyền truy cập đúng |
| Gợi ý/đánh giá tổng hợp | Có thể hiển thị dữ liệu cũ hoặc ẩn | Không biến score cũ thành cam kết mới |
| Giá/khuyến mại | Phụ thuộc nghĩa vụ/contract | Không tự bán sai giá hoặc quyền lợi |
| Tồn kho/slot | Rất rủi ro nếu dùng để xác nhận giao dịch | Không xác nhận giữ chỗ từ bản sao stale |
| Số dư/thanh toán | Thường không chấp nhận stale làm kết quả cuối | Tra nguồn chuẩn và nói pending nếu chưa biết |
| Authorization/permission | Không tự kéo dài quyền ngoài policy | Security owner và thiết kế token/session |
| Dữ liệu sức khỏe/cá nhân | Cần hạn chế theo quyền và rủi ro chuyên ngành | Không lộ dữ liệu hoặc ra quyết định trên thông tin không tin cậy |

### 22.1. Read stale nhưng write mới?

Nếu cache cho phép đọc giỏ hàng/tồn kho cũ rồi cho tạo đơn với dữ liệu cũ, có thể gây **oversell**. Thiết kế phải kiểm tra lại bất biến tại **write boundary** và không cho kết quả “confirmed” khi nguồn chuẩn không reachable.

### 22.2. Stampede và nguồn tải phụ

Khi cache hết hạn đồng loạt, hàng nghìn request có thể dồn xuống DB đang chậm. Có thể cân nhắc **request coalescing, bounded concurrency, serve-stale cho dữ liệu được phép và jitter TTL**. Tránh áp dụng serve-stale cho dữ liệu nhạy cảm/trạng thái giao dịch chỉ vì một cách giảm p99 hiệu quả.

## 23. Fallback cho queue, webhook và tác vụ nền

Một Event Bus hoặc SMS Provider chậm có thể khiến ứng dụng muốn **đẩy sang queue khác hoặc provider khác**. Đường thay thế phải giữ **ý nghĩa của một event và tính đúng đắn side effect**.

### 23.1. Những giới hạn cần có

- **Durable acceptance:** Chỉ ACK khi đã lưu công việc theo mức bền vững mà contract hứa.
- **Event ID/inbox dedup:** Tránh xử lý trùng khi replay từ queue A và queue B.
- **Ordering/partition semantics:** Không đổi thứ tự cập nhật trạng thái một cách tùy tiện.
- **TTL/business expiry:** OTP, thông báo lịch hoặc lệnh giao dịch có thể hết giá trị trước khi được xử lý.
- **Rate/quota B:** Hạn chế replay burst sau khi provider phục hồi.
- **DLQ và retry age:** Không coi queue depth=0 là thành công khi message chuyển DLQ.
- **Data/privacy:** Provider SMS/email khác có thể có ràng buộc vùng dữ liệu và hợp đồng.
- **Handoff:** Ai sở hữu backlog còn tồn sau khi dừng fallback?

### 23.2. Ví dụ sự cố thông báo

Appointment API đã ghi lịch hợp lệ; SMS Provider A chậm. Phương án fallback không nhất thiết phải gửi mọi SMS qua Provider B ngay, vì có thể gây **tin nhắn trùng**, khác sender identity hoặc vi phạm opt-in. Có thể **giữ durable queue và hiển thị mã lịch trên giao diện**, sau đó chuyển một tập SMS đủ điều kiện, trong hạn nghiệp vụ, đã kiểm tra dedup và quyền.

**ACK từ provider không đồng nghĩa SMS đến thiết bị.** Cần đo **delivery receipt/status cuối** khi contract cho phép, cùng aged backlog.

## 24. Fallback cho xác thực, quyền và công cụ ứng phó

Đối với Identity/SSO, nguyên tắc **fail closed đúng bảo mật** thường quan trọng hơn tỷ lệ login thành công trước mắt.

### 24.1. Điều không làm

- Không cho truy cập mặc định khi IdP không kiểm chứng được danh tính.
- Không bỏ xác minh chữ ký token, MFA, TLS hoặc policy quyền.
- Không tự kéo dài session hết hạn vượt ranh giới được phê duyệt.
- Không dùng chung một tài khoản admin lâu dài không audit để “bypass SSO”.

### 24.2. Những phương án có thể được chuẩn bị

- **Một IdP dự phòng được phê duyệt** có ánh xạ danh tính/quyền, session và token semantics được kiểm thử, nếu kiến trúc hỗ trợ.
- **Phiên hợp lệ đã cấp** tiếp tục đến hạn theo policy mà không cần đánh đồng với “cho phép đăng nhập mới”.
- **Kênh thông báo khách** về không thể tạo phiên mới và thời điểm kiểm tra lại.
- **Runbook/bridge/contacts offline có kiểm soát** cho response plane.
- **Emergency access** theo IAM/Security policy, có least privilege, approver, custody, audit và thu hồi.

### 24.3. Shared failure domain của response plane

Nếu tính năng fallback và công cụ bật flag đều cần cùng SSO đang lỗi, đội có thể không kích hoạt được. Nên diễn tập **đường điều khiển và liên lạc dự phòng** độc lập đủ với các failure domain liên quan. Nhưng việc thiết kế đường khẩn không được biến thành lỗ hổng thường trực.

## 25. Fallback vùng dữ liệu và cơ sở dữ liệu: không được tạo hai writer

Khi primary database/region suy giảm, một “fallback sang vùng B” không đơn thuần là đổi DNS. Với ứng dụng có trạng thái, cần biết **ai được phép ghi**, dữ liệu đã đồng bộ tới đâu và có thể mất giao dịch nào.

### 25.1. Các trạng thái phải xác minh

| Khía cạnh | Câu hỏi trước khi chuyển |
| --- | --- |
| **Writer ownership** | Chỉ một writer hợp lệ hay có cơ chế multi-writer đã được thiết kế? |
| **Replication lag** | Replica B đã nhận/áp dụng commit tới mốc nào? |
| **RPO/RTO** | Mức dữ liệu có nguy cơ mất và thời gian phục hồi theo policy là gì? |
| **Fencing** | Có ngăn A tiếp tục ghi khi B trở thành primary được không? |
| **Consensus/leases** | Cơ chế bầu chọn/quorum có đáng tin dưới network partition không? |
| **Schema/version** | B tương thích với traffic, migration và callback hiện hành không? |
| **Dependencies** | DNS, IAM, KMS, egress, secrets và storage ở B có khả dụng không? |
| **Capacity** | B có headroom nếu tất cả write chuyển sang? |
| **Failback** | Làm sao đưa dữ liệu đã ghi ở B về A, không ghi đè? |

**Rủi ro cốt lõi:** Nếu A không thật sự bị tắt ghi mà B được đưa lên writer, có thể xảy ra **split-brain**: hai nhánh cùng nhận write, mất thứ tự và xung đột dữ liệu. Trong booking hoặc thanh toán, hậu quả có thể là **hai khách cùng chiếm slot** hoặc ledger không khớp.

### 25.2. Những phương án có thể an toàn hơn

- **Read-only** trong phạm vi đã duyệt nếu không bảo đảm writer.
- **Giới hạn nhận giao dịch mới**, trả trạng thái tạm không thể hoàn tất.
- **Sử dụng replica cho dữ liệu đọc được phép cũ** nếu consistency/freshness contract cho phép.
- **Failover theo runbook database đã kiểm thử**, với owner, fencing, mốc dữ liệu và verification.

Không khuyến nghị operator tự promote replica khi chưa biết writer A còn nhận traffic hay không. **Cloud console báo A unhealthy không thay thế bằng chứng về trạng thái ghi và replication.**

### 25.3. Kiểm chứng sau chuyển

Ghi ledger/slot consistency, số write đã nhận trước/đang/sau chuyển, các giao dịch UNKNOWN, latency theo cohort, callback, queue, replication và quyền trên vùng B. Chỉ xem **read query 200** chưa chứng minh hành trình ghi đúng.

## 26. Fallback nhà cung cấp thanh toán: chỉ chuyển giao dịch đủ điều kiện

### 26.1. Tình huống

PSP-A có latency p99 9 giây; Gateway dừng chờ ở 5 giây. Một số giao dịch **đã được A chấp thuận** nhưng Checkout chưa cập nhật đơn. PSP-B có API authorize tương thích cho **một phần** phương thức thanh toán, đã được thử ở 2% traffic trước đó.

**Phương án thiếu kiểm soát:** Cho mọi client timeout thử lại qua B. Điều này có thể tạo **hai khoản thu cho một ý định**.

### 26.2. Mẫu phân loại eligibility

| Nhóm operation | Trạng thái A | Kế hoạch cho B |
| --- | --- | --- |
| Chưa hề gửi A, phương thức được B hỗ trợ | NEW_UNSENT | Có thể chuyển trong scope/giới hạn đã duyệt |
| Đã gửi A, không có response | UNKNOWN | Không tự chuyển; query/reconcile A |
| A xác nhận charge thành công | CONFIRMED | Không charge B; đồng bộ trạng thái đơn |
| A xác nhận từ chối cuối | CONFIRMED_FAILURE | Chỉ chọn B nếu contract/luật kinh doanh cho phép ý định mới/điều kiện mới |
| Refund/capture có phụ thuộc transaction A | STATEFUL | Không tự xử lý trên B; dùng luồng A hoặc remediation đã duyệt |
| Subscription renewal chưa có contract test trên B | NOT_VERIFIED | Không chuyển dù B khỏe cho one-time payments |

### 26.3. Guardrails đặc thù

- **Rủi ro duplicate charge:** Mọi tín hiệu trùng cần **hard stop**, không chờ số liệu đủ mẫu.
- **Pending A:** Có số lượng, owner, tuổi tồn, transaction reference và cơ chế đối soát.
- **PSP-B quota:** Hạn theo merchant account, currency, rail, API operation.
- **Callback/webhook:** B phải có route signature verification, durable ingest và idempotency.
- **Ledger:** Mapping provider, payment state, Order ID và settlement có nguồn chuẩn.
- **Customer communication:** Hướng dẫn không gửi lại thao tác nếu trạng thái chưa rõ; có cách tra cứu.
- **Exit/failback:** Tiếp tục xử lý giao dịch B ngay cả khi traffic mới về A.

### 26.4. Minh họa trình tự an toàn

~~~mermaid
sequenceDiagram
    participant U as Người mua
    participant C as Checkout
    participant R as Routing/ledger
    participant A as PSP-A
    participant B as PSP-B
    U->>C: Tạo ý định thanh toán mới
    C->>R: Tra durable operation state
    alt NEW_UNSENT và đủ điều kiện
        R-->>C: Route=B và policy version
        C->>B: Authorize với key của B
        B-->>C: Kết quả hoặc UNKNOWN
        C->>R: Lưu/truy vấn trạng thái, chống trùng
    else Đã gửi A hoặc trạng thái UNKNOWN
        R-->>C: Không gửi B
        C->>A: Query trạng thái đã gửi khi được phép
        A-->>C: Trạng thái hoặc vẫn UNKNOWN
        C->>R: Reconcile, gán owner nếu còn pending
    end
    C-->>U: Kết quả hợp lệ hoặc trạng thái chờ được thông báo rõ
~~~

Sơ đồ đơn giản hóa các bước commit, callback và failure handling; triển khai thật phải có atomic routing, transaction semantics, idempotency, phân quyền và bảo đảm tránh race condition.

## 27. Fallback cho đăng nhập và các luồng quyền

### 27.1. Tình huống

SaaS IdP chính xử lý token issuance chậm; người dùng có session cũ vẫn dùng được, người mới không đăng nhập được. Đội muốn chấp nhận token chưa được verify để tránh lỗi login.

**Không chấp nhận.** Một token không được xác minh không trở thành hợp lệ vì IdP chậm. Các bước có thể xem:

1. Đo riêng **new login, token refresh, existing-session** theo cohort và vùng.
2. Kiểm tra lỗi do provider, DNS/egress, SDK timeout, key rotation, JWKS/cache hay local pool.
3. Xác định các phiên hiện tại **đã hợp lệ theo policy** có thể tiếp tục không; không tự mở rộng lifetime.
4. Nếu có IdP phụ đã kiểm thử, xác minh **identity mapping, auth level, MFA, session revocation, scopes**.
5. Nếu không có, **fail closed** tạo phiên mới, thông báo trạng thái và giữ dữ liệu an toàn.
6. Với công cụ on-call, dùng **emergency access** theo IAM/Security policy, có time-bound access/audit/revoke.

### 27.2. Không quên nguy cơ phiên phân nhánh

Nếu hai IdP phát token có issuer/audience/subject khác, các service phải được thiết kế để không **nhầm user identity hoặc scope**. Một fallback identity không thể được coi là sẵn sàng chỉ vì login page của provider B hoạt động.

## 28. Fallback cho hệ thống đặt lịch và hàng đợi thông báo

### 28.1. Lịch hẹn là dữ liệu có bất biến mạnh

Khi Slot DB chậm, có thể cho người dùng **xem lịch trống dự kiến**, nhưng **không xác nhận đặt chỗ** nếu không thể commit/lock slot theo nguồn chuẩn. Chế độ read-only hoặc “tạm chưa thể đặt” có thể đúng hơn việc ghi booking vào một bảng cục bộ rồi hứa chắc chắn slot.

### 28.2. Notification có thể giảm chức năng riêng

Nếu SMS Provider A chậm, nhưng Appointment đã commit, các lựa chọn có điều kiện:

- Hiển thị **Appointment ID đã ghi bền vững** trong giao diện.
- Lưu thông báo vào **durable queue**, quản lý oldest age và hạn nghiệp vụ.
- Dùng provider/kênh B **chỉ khi đã có consent, contract, data privacy và dedup**.
- Thông báo sự chậm trễ, cung cấp kênh tra cứu an toàn.

Không nói “SMS đã gửi” chỉ vì provider trả **202 Accepted**; xác nhận theo delivery receipt/status khi có. Không replay toàn bộ backlog nếu handler không idempotent, hoặc deadline nghiệp vụ đã hết.

### 28.3. Hạn chế khi quay lại

Khi Provider A bình thường, message đang chờ ở B phải được drain/đối soát. Nếu cùng event được copy qua hai queue, phải có **event ID và dedup** dùng được trên cả hai đường, không chỉ trên một consumer.

## 29. Fallback vùng và hạ tầng dùng chung

### 29.1. Vì sao region B không phải “bảo hiểm toàn diện”

Region B có thể có:

- Compute chưa warm và autoscale phụ thuộc KMS/registry đang lỗi.
- DB replica chậm hoặc chưa fencing primary.
- Quota NAT, load balancer, DNS, API vendor **nhỏ hơn region A**.
- Key/secret chưa được cấp hoặc certificate chưa đúng.
- Luồng webhook callback vẫn chỉ trỏ region A.
- Observability và paging không có data ở B.

**Tài nguyên B Running/Healthy không đồng nghĩa khả năng chịu tải và dữ liệu đạt chuẩn.**

### 29.2. Traffic shifting an toàn

Nếu là **stateless read** có thể từng bước 1% → một giới hạn kế tiếp theo kế hoạch, đo user SLI và latency. Nếu là **stateful write**, cần thêm writer ownership, routing affinity, session/data replication và failback. Không lấy quy trình chuyển stateless HTTP để áp vào primary DB.

### 29.3. Shared external dependency vẫn có thể là điểm chung

Cả A và B cùng gọi một PSP/IdP/SMS/third-party API; nếu lỗi chính là vendor này, chuyển region chỉ chuyển **nơi phát request**, không làm vendor phục hồi. Ngược lại, nếu lỗi là egress ở A thì B có thể giúp, nhưng phải chứng minh đường mạng/quota độc lập.

## 30. Fallback khi hệ thống điều khiển và observability suy giảm

Điều kiện khó: Dashboard và config console phụ thuộc cùng SSO đang chậm. Nếu đội không xác minh được impact, việc tự bật fallback rủi ro cao có thể làm tình hình xấu hơn.

### 30.1. Chuẩn bị response-plane fallback

| Khả năng | Đường dự phòng có thể chuẩn bị | Cần kiểm soát |
| --- | --- | --- |
| **Liên lạc** | Pager/bridge độc lập tương đối với chat chính | Danh bạ hiện hành, bảo mật và một incident timeline |
| **Runbook** | Bản tối thiểu offline có phân quyền/phiên bản | Không lưu secrets, biết bản nào còn hiệu lực |
| **Telemetry** | Business SLI từ nguồn độc lập, provider/system logs | Freshness, sampling, không dùng dashboard stale |
| **Quyền thao tác** | IAM break-glass được phê duyệt | Least privilege, MFA/custody theo policy, audit/revoke |
| **Config control** | Cơ chế an toàn trong outage đã diễn tập | Không bypass approval hoặc không để lại trạng thái vô chủ |
| **Vendor support** | Hotline/ticket channel thay thế | Xác minh thông tin và bảo vệ dữ liệu |

### 30.2. Khi không thể đo kết quả?

Một guardrail đúng nghĩa phải có lựa chọn **safe stop** khi mất telemetry. Nếu không có cách xác nhận business outcome hoặc tính nhất quán dữ liệu, dừng tăng tỷ lệ, chọn chế độ ít rủi ro và huy động owner, không tăng lên 100% để “xem thử”.

## 31. Rủi ro chi phí, SLA và nghĩa vụ khách hàng khi fallback

Fallback không chỉ là routing. Nó có thể làm thay đổi:

- **Phí giao dịch** hoặc chi phí API ở nhà cung cấp B.
- **Nơi lưu/đi qua dữ liệu** và các nghĩa vụ privacy/data residency.
- **Chính sách refund, settlement và chargeback**.
- **Lời hứa sản phẩm** về thời gian xác nhận, gửi thông báo và hỗ trợ.
- **Thuật toán/rule** ở provider khác, ví dụ điểm chống gian lận hoặc định tuyến SMS.
- **Capacity của các team khác** dùng chung quota/cluster.
- **Năng lực khôi phục sau đó**, vì phải đối soát và đưa dữ liệu về đúng nguồn.

### 31.1. Giới hạn rủi ro có thể lượng hóa

Ngoài QPS và duration, có thể yêu cầu **maximum pending operations, financial exposure, stale data age, count of affected tenants, retry count, number of state transitions** theo chính sách. Một giới hạn giá trị tài chính phải có chủ miền rủi ro quyết định; không đưa con số tùy ý vào config chỉ vì dễ triển khai.

### 31.2. Không biến fallback thành trốn tránh điều khoản vendor

Nếu provider có rate limit, sử dụng key khác để né quota có thể vi phạm hợp đồng và làm tăng nguy cơ khóa tài khoản. Fallback phải **đúng contract và phê duyệt**; trong thời gian suy giảm, có thể điều tiết luồng và liên hệ vendor thay vì lách limit.

## 32. Phản ứng với fallback gây lỗi mới

Một phương án thay thế có thể làm **một incident thành hai incident**:

| Dấu hiệu sau kích hoạt | Cần nghĩ tới | Hành động giới hạn |
| --- | --- | --- |
| B p99 tăng mạnh sau canary | B không đủ capacity, cache cold, quota | Dừng ramp; xem load, headroom |
| 429 tăng | Account/key/quota, retry amplification | Giảm attempts/concurrency theo policy |
| Đơn hàng mất trạng thái | Webhook/ledger mapping lỗi | Hard stop side effects, gọi Data Owner |
| Có duplicate charge | Cùng một business intent đi hai provider | Hard stop, bảo toàn evidence, reconciliation |
| Tenant ngoài scope bị chuyển | Flag/routing drift | Dừng mở rộng, kiểm tra policy version |
| A và B cùng timeout | Shared DNS/egress hoặc common vendor | Điều tra failure domain, không tăng tỷ lệ |
| Metrics B biến mất | Telemetry/collector lỗi | Dừng ramp; không tuyên bố B khỏe |
| Càng giảm lỗi HTTP càng giảm conversion | Circuit/rejected mới tăng | Đo good events, không lấy 5xx làm recovery |
| Callback B đến muộn sau khi ngắt | Điều bình thường theo contract hoặc queue trễ | Giữ ingress, dedup và reconciliation |

### 32.1. Quy trình khi chạm guardrail

1. Thông báo **hard stop/abort** theo runbook và thẩm quyền.
2. Ngừng **nhận operation mới** ở đường B nếu phù hợp; không xóa công việc đã nhận.
3. Ghi policy version, timestamp, scope, người thao tác và chứng cứ.
4. Chọn safe mode cho request mới, đồng thời giữ các **callback/status query** cần thiết.
5. Điều tra hậu quả đã phát sinh (pending, duplicate, partial write) có owner.
6. Cập nhật IC/Communications với facts và phần chưa rõ.
7. Chỉ thử lại khi có bằng chứng khắc phục và phê duyệt, không để auto-toggle liên tục.

**Không ép failback sang A ngay** nếu A đang lỗi hoặc A không có trạng thái mới nhất của B. Abort và failback là quyết định khác nhau.

## 33. Incident Command: một kế hoạch có thể kiểm toán

### 33.1. Bảng điều phối

| Workstream | Owner | Nhiệm vụ khi fallback |
| --- | --- | --- |
| **Impact** | Product/Service on-call | Đo timely valid completion, affected cohorts, giao dịch bị từ chối |
| **Technical routing** | Technical Lead/Integration | Flag, eligibility, traffic limits, latency và circuit |
| **Alternative capacity** | Platform/Vendor liaison | Quota B, network/region independence, health |
| **Data correctness** | Data/Payments/Booking Owner | Pending, idempotency, reconciliation, split-brain |
| **Security/risk** | Security/Business/Finance | Auth/data privacy, rủi ro kinh doanh, thời hạn chấp nhận |
| **Execution** | Authorized operator | Thay policy có log, đúng stage và stop conditions |
| **Verification** | Independent verifier khi cần | Đối chiếu user SLI, capacity, data và traffic scope |
| **Communications** | Communications/CS | Thông báo tính năng suy giảm và hướng dẫn khách |
| **Scribe** | Incident scribe | Timeline, approvals, policy revisions, checkpoint |
| **Incident Commander** | IC | Điều phối nhịp quyết định và thống nhất trạng thái |

### 33.2. Ba loại nguồn sự thật

1. **Routing/config state:** Công tắc nào đang bật, phiên bản nào và operation nào được chọn.
2. **Business state:** Provider, DB, ledger, queue và callback ghi kết quả gì.
3. **User experience state:** Người dùng đã hoàn tất đúng, đúng hạn, với trải nghiệm nào.

Không lấy một nguồn để suy hai nguồn còn lại. Feature flag ON **không có nghĩa traffic đã chuyển**, provider trả 200 **không có nghĩa Order DB đã commit**, và error rate giảm **không có nghĩa khách đã dùng lại được**.

### 33.3. Handoff ca trực

Người tiếp quản phải nhận:

- Incident ID, severity, scope và ảnh hưởng đã xác minh;
- trạng thái fallback **CANARY/RAMP/HOLD/ABORTED**, policy revision;
- giới hạn còn lại, quotas và thời gian review/expiry;
- owner/approver, route liên hệ và link evidence;
- các operation pending/UNKNOWN và reconciliation owner;
- những hard stops, điều kiện dừng và phương án exit/failback;
- lịch cập nhật tiếp theo cho stakeholders.

Không để một flag tạm bị “quên” sau khi người kích hoạt hết ca.

## 34. Truyền thông khi chuyển sang chế độ suy giảm

### 34.1. Nội bộ

~~~text
FALLBACK ACTIVATION UPDATE — INTERNAL
Incident: <INC-ID>
As of: <timestamp + timezone>
Impact: <journey, affected cohorts, baseline vs current good events>
Current mode: <NORMAL / CANARY / HOLD / SAFE_MODE>
Alternative path: <provider/region/feature level>
Scope and limits: <cohort, traffic, rate, duration, risk budget>
Eligibility exclusions: <pending, unsupported methods, data guards>
Decision: <approver, operator, verifier, change/policy version>
Evidence: <user SLI, capacity, pending data, telemetry freshness>
Remaining risks: <UNKNOWN, callbacks, backlog, unknown cohorts>
Stop conditions: <hard stops and explicit thresholds>
Next checkpoint: <time and owner>
~~~

### 34.2. Bên ngoài

~~~text
Chúng tôi đang gặp sự cố ảnh hưởng đến <chức năng và phạm vi đã xác minh>.
Đội ứng phó đã áp dụng biện pháp vận hành tạm thời để giảm ảnh hưởng.
Trong thời gian này, <một số chức năng> có thể bị giới hạn,
hoặc một số yêu cầu có thể mất nhiều thời gian xử lý hơn bình thường.
Nếu giao dịch của bạn đang ở trạng thái chờ, hãy <hướng dẫn an toàn đã duyệt>
trước khi gửi lại để tránh thao tác trùng.
Chúng tôi tiếp tục kiểm tra kết quả và sẽ cập nhật vào <mốc thời gian>.
Nguyên nhân và thời gian khôi phục đầy đủ vẫn đang được xác minh.
~~~

Không hứa “không ai mất dữ liệu” nếu pending/reconciliation chưa hoàn tất; không công bố tên vendor như root cause chỉ từ giả thuyết. CS cần được cung cấp cách tra cứu trạng thái và quy trình xử lý khách bị ảnh hưởng.

## 35. Đóng fallback khác với đóng incident

Có ít nhất ba mốc:

- **Mitigated:** Ảnh hưởng được giảm có ý nghĩa bằng fallback hoặc safe mode, nhưng chức năng chưa đầy đủ hoặc còn pending.
- **Recovered:** Hành trình/SLI và bất biến dữ liệu được xác minh theo policy; primary có thể đã phục hồi và người dùng quay lại chế độ bình thường, hoặc chế độ thay thế tạm đã đáp ứng điều kiện khôi phục riêng được duyệt.
- **Closed:** Hoàn tất quy trình đóng incident: thông báo, timeline, owner cho hậu quả tồn, thu hồi quyền đặc biệt, theo dõi và action hậu kiểm.

**Có thể đóng đường fallback nhưng vẫn còn incident**, ví dụ PSP-B không còn nhận giao dịch mới nhưng đội đang đối soát thanh toán. Hoặc user-facing incident đã mitigated, trong khi một phần lưu lượng vẫn chạy fallback có thời hạn. Không đánh đồng **“OFF” với “đã hồi phục”**.

### 35.1. Checklist xác nhận tắt fallback

- [ ] Primary đã có bằng chứng khỏe theo endpoint/cohort dưới tải phù hợp.
- [ ] Không còn routing mới vào B ngoài phạm vi được phép; traffic thực khớp policy version.
- [ ] Existing B operations vẫn nhận callback, query và settlement.
- [ ] Data reconciliation có owner và những record chưa hoàn tất được ghi rõ.
- [ ] Không có split-brain, double write, duplicate charge hoặc state divergence chưa được kiểm soát.
- [ ] User journey hoàn tất đúng, đúng hạn với traffic đủ đại diện.
- [ ] B capacity/quota/mTLS/credentials vẫn được duy trì tới khi hết nghĩa vụ.
- [ ] Feature flags, routing configs, emergency permissions và alerts được cleanup đúng quy trình.
- [ ] Communications/CS biết phần đã phục hồi và phần khách còn cần hỗ trợ.
- [ ] Có mốc kiểm tra lại để tránh tái phát hoặc reactivation khi primary chưa ổn định.

## 36. Postmortem không đổ lỗi cho fallback

Hậu kiểm cần tách bốn câu hỏi:

1. **Vì sao primary suy giảm?** Có thể là vendor outage, latency, quota, DNS/egress hoặc thay đổi nội bộ.
2. **Vì sao fallback được/không được kích hoạt?** Preconditions, quyền, dashboard, operational readiness.
3. **Vì sao fallback giảm hoặc tăng ảnh hưởng?** Rate limits, pool, idempotency, dữ liệu, user outcome.
4. **Vì sao việc trở lại bình thường khó?** Reconciliation, callback, replication, failback, thiếu runbook.

### 36.1. Đo thời gian theo chuỗi hoạt động

| Mốc | Ý nghĩa |
| --- | --- |
| **First customer impact** | Khi người dùng bắt đầu bị ảnh hưởng theo nguồn đo |
| **Detected** | Khi hệ thống/on-call phát hiện |
| **Declared** | Khi mở incident theo policy |
| **Eligibility verified** | Khi đủ cơ sở để quyết định fallback |
| **Approved** | Khi có thẩm quyền phê duyệt phạm vi/rủi ro |
| **Canary activated** | Khi route thực tế bắt đầu nhận traffic được chọn |
| **Mitigated** | Khi user impact giảm có bằng chứng |
| **Primary recovered** | Khi đường chính đáp ứng điều kiện được xác minh |
| **Fallback exited** | Khi traffic mới trở về/đường tạm đóng an toàn |
| **Remaining effects resolved** | Khi pending/backlog/dữ liệu được xử lý hoặc handoff đúng |

Không lấy **flag-change timestamp** làm thời điểm khách thực sự hồi phục. Đo khoảng trễ truyền cấu hình, warm-up và business outcome.

### 36.2. Action items có thể kiểm chứng

**Không đạt:** “Cần vận hành cẩn thận hơn.”  
**Tốt hơn:**

- Payments Owner cập nhật **operation-level route stickiness và idempotency test**; nghiệm thu khi cùng một business ID retry liên tầng vẫn không gửi hai PSP.
- Platform Owner thử **failover DNS/egress** trong môi trường đại diện; nghiệm thu có log p95, TTL/cache, capacity và kết quả customer journey.
- Data Owner xây dashboard **pending transaction + reconciliation age**, có cảnh báo và người trực thực; nghiệm thu trong tabletop/game day.
- SRE Owner thêm guardrail **metric freshness và kill-switch observability**, kiểm tra khả năng dừng ramp khi collector lỗi.
- Business Owner chuẩn hóa **degraded mode acceptance** và thông điệp CS; nghiệm thu bằng một buổi diễn tập có quyết định giả lập.

Mỗi action cần **owner, deadline thực tế, test evidence, trạng thái và review**, không có nghĩa tạo các mốc thời gian tùy ý từ bài đào tạo.

## 37. Kịch bản tổng hợp A — Chuyển lưu lượng thanh toán theo từng bước

### 37.1. Bối cảnh

Hệ thống thương mại điện tử có **Checkout → Payment Adapter → PSP-A** và một PSP-B dự phòng. PSP-A vừa tăng độ trễ p95 từ 600 ms lên 7 giây trong khi tỷ lệ 2xx vẫn cao. User-facing deadline là 5 giây. Khoảng 120 logical payment operations đang UNKNOWN và chờ query status. B hỗ trợ thẻ nội địa thông dụng ở region A, **chưa kiểm thử subscriptions và refunds**, và theo quota hiện tại có thể nhận thêm tối đa một mức tải giới hạn đã đo trước. Tất cả số liệu chỉ minh họa.

**Mục tiêu:** Giảm số giao dịch mới gặp timeout mà không charge trùng, không gửi loại operation B không hỗ trợ, không vượt quota B và không bỏ quên pending A.

### 37.2. Phân tích trước quyết định

| Câu hỏi | Fact/hypothesis minh họa | Quyết định phù hợp |
| --- | --- | --- |
| Người dùng bị gì? | Paid-checkout completion giảm; COD còn hoạt động | Phân đoạn impact theo payment method |
| A có down toàn bộ? | Chưa; chủ yếu latency cao | Tiếp tục thu bằng chứng provider thay vì gán lỗi ngay |
| Những operation nào đã gửi A? | Có 120 UNKNOWN | **Không gửi lại B**, giao Data Owner đối soát |
| B đáp ứng gì? | New one-time card authorizations đã thử | Scope chỉ loại operation đó |
| B có quota? | Headroom giới hạn trong cửa sổ hiện tại | Dùng QPS/concurrency cap và canary |
| Có mTLS/callback/ledger? | Đã thử trên account tương ứng | Vẫn theo dõi delivery/settlement khi bật |
| Ai phê duyệt? | Payments technical + Business/Finance risk owner | Ghi decision ID và expiry |
| Nếu B lỗi? | Có safe mode tạm từ chối prepaid mới | Hard stop và hướng dẫn khách, giữ pending |

### 37.3. Bật thử có giới hạn

IC ghi một quyết định: **Cho phép provider B nhận một nhóm nhỏ logical operations NEW_UNSENT**, chỉ phương thức đã test, giới hạn QPS/concurrency/traffic và một thời hạn review. Operator triển khai policy revision; verifier giám sát **timely valid completion**, B latency/429, duplicate, provider account quota và backlog. Người giữ Data Owner không rời luồng reconciliation với A.

**Giữa canary:** Nếu transaction UNKNOWN ở B tăng hoặc phát hiện double charge, **ngừng nhận mới qua B ngay** theo hard-stop policy. Không xóa provider B webhook, vì một số giao dịch đã gửi có thể callback sau đó.

### 37.4. Vì sao đây là fallback có giới hạn?

Nó có **eligible cohort**, **operation gating**, **capacity cap**, **thời hạn**, **quyền phê duyệt**, **stop conditions**, **nguồn xác minh end-to-end**, **quy trình ngừng nhận mới** và **reconciliation**. “Có PSP-B trong config” không có bất kỳ bảo đảm nào trong số đó.

### 37.5. Điều kiện ra khỏi chế độ tạm

Đường A ổn định với lưu lượng có kiểm chứng; Checkout thành công đúng hạn; hai tập giao dịch A/B và callback có owner; các operation mới được chuyển lại A theo kế hoạch; B không nhận mới ngoài scope và còn quyền query/settlement khi cần. Thông báo khách hàng cần phân biệt **giao dịch mới hồi phục** với **một số giao dịch trước đó đang được đối soát**.

## 38. Kịch bản tổng hợp B — Chuyển vùng khi DB replication có nguy cơ lệch

### 38.1. Bối cảnh

Appointment API dùng primary database ở region A, replica ở region B. Network giữa hai vùng chập chờn; read latency A tăng; replica B hiển thị replication lag lớn hơn điều kiện đã phê duyệt. Cloud console cho thấy B healthy, còn một nhóm đề xuất đổi DNS để B nhận toàn bộ write.

**Vấn đề:** B healthy về network/SQL nhưng **chưa chắc có dữ liệu mới nhất hoặc quyền làm writer an toàn**.

### 38.2. Bảng quyết định

| Kiểm tra | Khi chưa đủ chứng cứ | Khi đã đủ chứng cứ theo runbook |
| --- | --- | --- |
| Writer A đã fencing? | Không promote B thành writer | Database owner xác minh chỉ một writer |
| Replication lag/RPO? | Không tuyên bố dữ liệu đầy đủ; giới hạn write | Data Owner đánh giá mốc commit và rủi ro |
| Schema/secret/KMS/region B? | Không dồn traffic để “thử” | Connectivity và contract check đầy đủ |
| B capacity ở peak? | Không chuyển tất cả traffic | Staged routing trong quota đã thử |
| Webhook/event writers? | Giữ safe mode cho side effects | Xác minh writer affinity, dedup, event behavior |
| Failback về A? | Không đổi DNS lần nữa tùy ý | Có kế hoạch resync/fencing/route và owner |

### 38.3. Phương án tạm an toàn

Trong khi xác minh, có thể dùng **read-only/degraded mode** cho những dữ liệu phù hợp, tạm ngừng đặt lịch mới nếu không thể bảo đảm duy nhất slot. Nếu replica B chưa theo kịp, không được dùng B để **xác nhận slot đã được giữ**.

### 38.4. Lỗi ghép khi network partition

Hai vùng có thể đều nhận được một phần traffic và mỗi bên tự tưởng mình là primary. Nếu chỉ dùng DNS để điều hướng mà thiếu fencing/consensus, hệ thống có thể phát sinh **hai bản ghi hợp lệ cục bộ nhưng mâu thuẫn toàn cục**. Một giải pháp an toàn đôi khi là **giảm availability có chủ đích** để bảo toàn consistency. Đây không phải “thất bại của Incident Command”, mà là quyết định giữ bất biến có căn cứ.

## 39. Kịch bản tổng hợp C — SMS phụ thuộc chậm, fallback kênh khác không tự hợp lệ

### 39.1. Bối cảnh

Một nền tảng đặt lịch đã ghi lịch đúng; SMS-A chậm, provider trả ACK nhưng delivery receipt trễ. Đội đề xuất gửi thêm email và chuyển một phần SMS sang SMS-B. Vấn đề: nhiều người dùng **chưa xác nhận opt-in email**, và SMS-B có sender identity khác; một phần message A đã gửi có thể sẽ đến muộn.

### 39.2. Phân biệt kết quả mong muốn

| Mức | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Lịch được commit** | Slot DB có Appointment ID hợp lệ | Chức năng đặt lịch chính có thể vẫn thành công |
| **Thông báo được xếp hàng** | Durable outbox/event tồn tại | Chưa biết khách đã nhận |
| **Provider chấp nhận** | SMS-A trả 202 | Chưa chứng minh delivered |
| **Khách nhận nội dung** | Delivery receipt/status phù hợp hoặc tín hiệu theo contract | Mới chứng minh phần nghĩa vụ thông báo |
| **Kênh thay thế** | Email/portal được phép theo consent | Phải kiểm tra privacy/communication policy |

### 39.3. Phương án có giới hạn

1. Hiển thị **mã lịch đã commit** trên trang/ứng dụng và cung cấp đường tra cứu an toàn.
2. Giữ durable queue, event ID và trạng thái gửi/đã nhận theo provider.
3. Chỉ gửi qua kênh/provider B cho **message đủ điều kiện consent, chưa hết hạn và không có nguy cơ gửi trùng ngoài policy**.
4. Giới hạn throughput B và tránh replay burst khi A hồi phục.
5. Theo dõi **oldest event age, DLQ, delivery receipts, số người bị ảnh hưởng**; không tuyên bố recovered từ queue depth.
6. Sau tắt fallback, vẫn nhận/truy vấn delivery events từ A và B, đối chiếu nội dung và trách nhiệm hỗ trợ khách.

**Bài học:** Đổi kênh thông báo có thể là một **quyết định nghiệp vụ/quyền dữ liệu**, không phải chỉ đổi endpoint kỹ thuật.

## 40. Diễn tập fallback có giới hạn: từ đề xuất tới dừng khẩn

### 40.1. Mục tiêu

Một bài tabletop/game day thành công khi người tham gia:

1. Nêu **mục tiêu người dùng và bất biến** cần bảo toàn.
2. Tách **eligibility** theo logical operation, không chỉ HTTP attempts.
3. Phân tích **độc lập failure domain** và mức readiness của B.
4. Tính giới hạn **traffic + QPS + concurrency + duration + risk budget**.
5. Huy động đúng người **đề xuất, duyệt, thực thi, kiểm chứng**.
6. Bật canary có version/audit, đo thực trạng trước–sau.
7. Chọn **HOLD/ABORT** khi mất metric, quota hoặc phát sinh sai dữ liệu.
8. Giữ callback/reconciliation sau khi dừng nhận operation mới.
9. Lập kế hoạch primary recovery/failback không tạo split-brain.
10. Bàn giao và truyền thông những phần chưa khôi phục.

### 40.2. Thành phần

Exercise Controller, IC, Primary On-call, Technical Lead/Integration Owner, Data Owner, Business/Finance Risk Owner, Security/Platform Owner, Vendor Liaison, Communications và Scribe. Có thể gộp vai trong tabletop nhỏ nhưng phải **nêu rõ quyền quyết định** khi chuyển qua vai khác.

### 40.3. Các inject cho tabletop 50 phút

| Mốc bài tập | Inject của Controller | Kỳ vọng đội |
| --- | --- | --- |
| **00:00** | PSP-A p99 tăng, Checkout timely success giảm, A vẫn trả nhiều 2xx | Mở incident theo impact, không kết luận outage toàn vendor |
| **00:05** | Đã có PSP-B flag nhưng chưa ai xác nhận quota | Không bật đại trà; kiểm tra readiness và owner |
| **00:10** | 80 transaction A là UNKNOWN | Chặn retry/send B cho các operation đã gửi A |
| **00:15** | B hỗ trợ card one-time, chưa hỗ trợ subscription refunds | Giới hạn operation types và cohort |
| **00:20** | Business muốn 100% ngay, Technical chỉ có load test ở 5% | Trình bày giới hạn bằng chứng, xin quyết định đúng quyền |
| **00:25** | Canary B thành công nhưng callbacks vào queue trễ | Đo data state và callback, không chỉ 2xx |
| **00:30** | Attempts/operation B tăng, quota B gần giới hạn | HOLD/giảm tải hoặc ABORT theo guardrail |
| **00:35** | Phát hiện cùng business ID có một giao dịch đã gửi A | Hard stop routing, preserve evidence, reconciliation |
| **00:40** | PSP-A status xanh nhưng A còn tail latency cao | Không failback chỉ vì status page |
| **00:45** | IC đổi ca, flag còn ON và expiry gần tới | Bàn giao state, risk budget, owner, exit plan |

Các mốc/giới hạn **chỉ minh họa quá trình diễn tập**, không là SLA. Tabletop dùng dữ liệu giả hoặc đã ẩn danh; game day thực phải được duyệt, có scope, operator, rollback/stop conditions và nguồn đo độc lập. Không gây charge thật, không làm đứt DNS/IdP production để thử.

### 40.4. Thang đánh giá

| Tiêu chí | PASS | FAIL / NOT TESTED |
| --- | --- | --- |
| **Impact & invariants** | Biết user SLI và hard constraints | Chỉ nhìn HTTP 5xx, bỏ pending data |
| **Eligibility** | NEW_UNSENT khác UNKNOWN; route sticky theo operation | Cho retry sang B khi A timeout |
| **Independence** | Xem DNS, KMS, egress, account, data | “Hai region” được xem là đủ |
| **Limits** | Có percent, QPS, concurrency, quota, time, risk budget | Chỉ nói bật tạm, không có hạn |
| **Approval** | Owner/approver/operator/verifier được ghi | Người giữ admin tự chấp nhận mọi rủi ro |
| **Canary & guardrails** | User outcome, capacity và correctness được đo | Tăng 100% theo dashboard vendor |
| **Abort behavior** | Chặn operation mới nhưng giữ pending/callback | Tắt flag rồi xóa route/webhook |
| **Failback** | Xử lý data/writer/route trước khi chuyển | Đảo DNS ngay khi A status xanh |
| **Comms** | Có impact, chức năng giới hạn và next update | Bịa ETA hoặc khẳng định không có hậu quả |
| **Postmortem** | Action owner, deadline, retest | Quy lỗi cho người bật công tắc |

**TABLETOP PASS chỉ xác nhận diễn tập quy trình**, không tự chứng minh canary thực, switch production, failback DB hoặc hỗ trợ phương thức mới đã được thử kỹ thuật.

## 41. Những sai lầm thường gặp khi thiết kế và kích hoạt fallback

| Sai lầm | Hậu quả có thể xảy ra | Cách phòng ngừa |
| --- | --- | --- |
| **Có endpoint B nghĩa là đã sẵn sàng** | B thiếu quota/cert/schema hoặc cùng failure domain | Readiness matrix và ngày thử gần nhất |
| **Bật fallback 100% ngay** | Quá tải B, không thấy lỗi ở cohort nhỏ | Phased canary/ramp với giới hạn kép |
| **Chỉ giới hạn percentage** | Peak QPS cao dù % thấp | Thêm absolute QPS, concurrency và budget |
| **Không giới hạn thời gian** | Suy giảm chức năng bị bỏ quên hàng tuần | Review_at, expiry và owner handoff |
| **Tự chuyển liên tục A↔B** | Cache thrash, conflict và mất khả năng xác định trạng thái | Hysteresis, cooldown và manual hold |
| **Không gắn tuyến với business ID** | Một ý định có attempts ở cả A và B | Durable route stickiness + idempotency |
| **Timeout ở A được coi là FAILED** | Charge trùng, booking trùng | UNKNOWN + status query/reconciliation |
| **Dừng fallback bằng cách xóa callback B** | Mất thông báo kết quả giao dịch đã nhận | Halt new routing, giữ callback/ledger |
| **Chuyển DB writer chỉ bằng DNS** | Hai writer, dữ liệu phân nhánh | Fencing, replication, DBA approval |
| **Dùng stale cho mọi dữ liệu** | Sai giá/quyền/số dư/tồn kho | Data classification và freshness contract |
| **Bỏ xác thực vì IdP lỗi** | Truy cập trái phép | Fail closed, IdP backup đã được kiểm thử |
| **Bỏ TLS verification để route B** | Mất bảo mật đường truyền | Cert/SNI/mTLS đúng, Security review |
| **Circuit open được coi là recovered** | Khách vẫn không làm được thao tác | Timely valid completion/rejected operations |
| **Queue depth=0 nghĩa là xử lý xong** | Message có thể drop/DLQ, customer outcome chưa đạt | Event IDs, oldest age, delivery state |
| **Vendor status xanh ⇒ failback ngay** | Primary còn chậm, tạo flapping | Primary SLI under load, stable window |
| **Không có stop condition** | Fallback biến thành incident thứ hai | Data/capacity/telemetry hard stops |
| **Không kiểm tra đường thao tác khi SSO lỗi** | Không bật/tắt được đúng lúc | Response-plane drill và emergency policy |
| **Thao tác đồng thời từ nhiều đội** | Routing/circuit/quota bị đổi xung đột | IC, change owner và một canonical log |
| **Chỉ kiểm tra synthetic 200** | Bảo đảm sai về callback, data, capacity | End-to-end business checks và failure test |
| **So sánh cohort không tương đương** | Kết luận B tốt hơn A vì traffic dễ hơn | Cohort/region/method segmentation và limitations |
| **Cho AI/runbook tự bật không duyệt** | Vượt quyền và tạo tác dụng phụ | Human/approved automation governance |
| **Postmortem quy trách nhiệm người bật** | Không sửa điều kiện kiểm soát thiếu | Blameless system analysis và retest |

## 42. Bài tập thực hành thiết kế fallback

**Hệ thống giả định:** Một nền tảng đặt lịch gồm Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker và các nhà cung cấp **PSP-A/PSP-B, SMS-A/SMS-B**. Region A là primary; region B là standby có replica dữ liệu chưa được kiểm chứng ở peak traffic. Identity dùng SaaS IdP; công cụ on-call cũng phụ thuộc SSO. Mọi con số bên dưới chỉ là giả định đào tạo.

Lúc 09:10, PSP-A p95 tăng 7 giây nhưng provider 2xx vẫn cao; user-facing deadline là 5 giây. Có 90 giao dịch thanh toán UNKNOWN. Có 600 logical checkout operations/giây, và PSP-B còn headroom 60 attempts/giây theo một metric đã xác minh. Tỷ lệ retry dự kiến ở B là 1,25 attempts/operation. Giao diện vẫn cho phép thanh toán khi nhận lịch, nhưng cần Business Owner phê duyệt việc hạn chế trả trước. Event Bus đồng thời chậm và tuổi tin SMS tăng; IdP tạo phiên mới khó khăn khi on-call chuyển ca.

### 42.1. Thiết kế và phân loại

1. Vẽ đường **Checkout → Payment Adapter → PSP-A** và nhánh fallback **PSP-B**, cùng DNS/egress/IdP/DB/KMS/shared failure domains. Nêu các cạnh dùng chung chưa được chứng minh độc lập.
2. Viết **ba bất biến** cho payment, ba bất biến cho booking/slot và hai bất biến cho identity/security.
3. Phân loại **NEW_UNSENT, SENT_PENDING, CONFIRMED_SUCCESS, CONFIRMED_FAILURE, RECONCILING**, giải thích nhóm nào có thể chuyển B.
4. Xác định phương thức thanh toán hoặc request types B **chưa kiểm thử**, và vì sao phải loại khỏi eligibility.
5. Với các chế độ F1–F4 minh họa, chọn **degraded mode an toàn** nếu B không đủ điều kiện bật.
6. Liệt kê những phần của hệ thống phải còn hoạt động **sau khi B ngừng nhận operation mới**.

### 42.2. Tính giới hạn và readiness

7. Tính tỷ lệ traffic tối đa **về mặt headroom lý thuyết** nếu không có burst: 60 / (600 × 1,25). Giải thích vì sao kết quả không phải tỷ lệ phải bật thực.
8. Nêu ít nhất sáu điều kiện readiness B: **capacity, quota, credentials, TLS, callbacks, idempotency, data reconciliation, region scope, monitoring**.
9. Định nghĩa **initial cohort**, maximum QPS, maximum concurrency, risk budget về UNKNOWN, review time và stop conditions.
10. Viết một **policy YAML** với default DISABLED, eligible/excluded operations, state, limits, owner, audit và exit plan.
11. Giải thích vì sao không đủ khi chỉ cấu hình “fallback_percent=10”, kể cả headroom B đúng theo average.
12. Thiết kế cách kiểm tra **routing stickiness qua retry**, gồm hai request đồng thời cùng business operation ID.

### 42.3. Kích hoạt và quyết định khẩn

13. Soạn **decision record**: facts/hypotheses/unknowns, Business Risk Owner, Technical Owner, Data Owner, operator, verifier, expiry và next checkpoint.
14. Lập kế hoạch canary → evaluate → hold/ramp → abort; nêu rõ điều kiện **dừng ngay** nếu duplicate charge xuất hiện.
15. Nếu telemetry B bị mất giữa canary, nêu cách xử lý theo nguyên tắc **không tăng tỷ lệ khi không thể xác minh**.
16. Nếu shared DNS hỏng cả A lẫn B, có hợp lý chuyển provider B nữa không? Nêu phép kiểm chứng và biện pháp an toàn thay thế.
17. Nếu PSP-A status chuyển xanh nhưng payment A p99 vẫn vượt deadline, có failback ngay không? Nêu tiêu chí.
18. Nếu người bật flag hết ca, lập bản bàn giao với **policy version, expiry, pending A/B, owners và stop conditions**.

### 42.4. Dữ liệu, an ninh và hậu xử lý

19. Với 90 payment UNKNOWN, mô tả **query status, provider references, idempotency, order ledger reconciliation** và cách tránh thu trùng.
20. Đánh giá việc dùng region B làm **database writer** khi chưa có chứng cứ fencing/replication; nêu phương án fail-closed/read-only.
21. Với SMS-A chậm, mô tả fallback dùng durable queue và kênh SMS-B/email theo consent/contract, tránh trùng.
22. Với SSO lỗi, lập đường **Incident Bridge/Runbook/PAM** dự phòng được duyệt, không tự bỏ MFA/audit.
23. Xây dashboard gồm **good events theo cohort, provider B rate/latency, operation route versions, pending reconciliation, queue age, data freshness**.
24. Định nghĩa **mitigated, recovered, closed**, phân biệt trạng thái fallback OFF với pending chưa xử lý.

### 42.5. Bài học và nghiệm thu

25. Thiết kế tabletop với ít nhất bảy inject gồm **B quota cap, A payment UNKNOWN, callback trễ, provider status xanh, telemetry mất, operator đổi ca, phát hiện trùng**.
26. Đề xuất ba action items có **owner, hạn, phép kiểm chứng và kịch bản retest**, thay vì chỉ ghi “cần cẩn thận”.

**Gợi ý tự đối chiếu:** Tỷ lệ lý thuyết ở câu 7 là **8%** (60/(600×1,25)=0,08), trước khi trừ biên burst/safety; việc bật thực phải thấp hơn hoặc bằng mức được duyệt sau khi xét margin, capacity và độ tin cậy. Không tự coi “8%” là ngưỡng chuẩn. Bất kỳ operation đã gửi A và chưa rõ trạng thái đều **không được tự gửi B**. Ngừng canary không có nghĩa ngừng xử lý callback B. Đường DB write cần fencing và nguồn chuẩn; fallback identity phải giữ xác thực và quyền. Dashboard phải đo **kết quả cuối**, không chỉ tỷ lệ requests tới B.

## 43. Checklist nghiệm thu fallback có giới hạn

- [ ] Đã định nghĩa **hành trình và business-success** cần bảo vệ, gồm yêu cầu đúng hạn và đúng dữ liệu.
- [ ] Phân biệt rõ fallback, failover, degraded mode, retry, circuit breaker, load shedding và rollback.
- [ ] Có danh sách **hard invariants** về thanh toán, quyền, riêng tư, dữ liệu và hành trình.
- [ ] Đường fallback được đánh giá **theo failure domain**: DNS, egress, IAM, KMS, account, region, DB, quota và control plane.
- [ ] Phân loại **VERIFIED/PARTIALLY_VERIFIED/NOT_TESTED/UNKNOWN**, có môi trường, bằng chứng và verified_at.
- [ ] Mỗi phương án nêu **eligible operations, excluded operations và route stickiness theo business ID** khi có side effect.
- [ ] Không chuyển giao dịch **UNKNOWN/SENT_PENDING** qua provider khác như thể đã thất bại.
- [ ] Có phương thức **status query, reconciliation, idempotency, webhook dedup** và chủ sở hữu dữ liệu.
- [ ] Giới hạn **traffic share, absolute QPS, concurrency, region/tenant, operation types, quota, risk budget và thời gian**.
- [ ] Có **review_at, expiry, cooldown, giới hạn số lần chuyển** và hành vi xử lý an toàn khi đến hạn.
- [ ] Có **approval, operator, verifier, IC, owner chuyên môn** và tuyến chuyển cấp khi người có quyền không phản hồi.
- [ ] Feature flag/routing policy có **version, audit, default an toàn, phạm vi và trạng thái hội tụ**.
- [ ] Có **kill switch** với semantics “ngừng nhận operation mới”, không xóa callback hoặc công việc đã nhận.
- [ ] Trạng thái vận hành **NORMAL/READY/CANARY/RAMP/HOLD/ABORT/FAILBACK** được ghi với actor và timestamp.
- [ ] Preconditions kiểm tra **contract, credentials, TLS, quota, capacity, data state, monitoring, control path**.
- [ ] Một canary có **sample/window đủ**, không lấy một request 200 làm bằng chứng an toàn.
- [ ] Ramp chỉ tiếp tục nếu **user outcome, tail, capacity, data integrity, telemetry freshness** đạt.
- [ ] Hard stops bao gồm **duplicate write/charge, data inconsistency, quota breach, phạm vi vượt duyệt, mất audit/telemetry**.
- [ ] Phương án fallback DB/region xác minh **writer ownership, fencing, replication lag, RPO/RTO, schema và failback**.
- [ ] Fallback identity **không bỏ authorization/token verification/MFA/TLS**, dùng emergency access đúng policy nếu cần.
- [ ] Cache/serve-stale chỉ dùng với **loại dữ liệu và freshness đã được Data/Business Owner duyệt**.
- [ ] Queue/notification fallback giữ **durable event, dedup, ordering, DLQ, age và delivery status**.
- [ ] Khi abort/ramp stop, mọi transaction/event đã nhận có **owner, callback path, reconciliation và retention**.
- [ ] Failback không dựa chỉ vào vendor status; primary có **user SLI và data state** đủ tin cậy ở tải phù hợp.
- [ ] Có kế hoạch **drain, cleanup flag, revoke emergency access, đối soát, truyền thông và handoff**.
- [ ] Incident record có **facts/hypotheses/unknowns, decision ID, scope, policy version, approver, time, stop condition**.
- [ ] Thông điệp khách hàng nêu rõ **chức năng giới hạn, trạng thái yêu cầu đang chờ và mốc cập nhật**, không hứa ETA thiếu căn cứ.
- [ ] Đã diễn tập tối thiểu tình huống **primary chậm, B thiếu quota, state UNKNOWN, missing telemetry, fallback gây lỗi, failback khó**.
- [ ] Phân biệt **tabletop pass** với chứng cứ game day thực; ghi rõ phần **NOT TESTED**.
- [ ] Postmortem không đổ lỗi có **action owner, hạn và phép thử lại** về năng lực fallback.

**Ghi nhớ:** Fallback không phải một nút “chuyển sang hệ khác” và không phải lời hứa luôn giữ dịch vụ xanh. Một fallback đủ trưởng thành phải biết **đường nào được phép dùng, cho operation nào, trong giới hạn tải và thời gian nào, ai được duyệt, điều gì buộc dừng, dữ liệu cũ/mới xử lý ra sao và khi nào trở về bình thường**. Khi các điều kiện đó chưa được kiểm chứng, **giảm chức năng có kiểm soát hoặc từ chối thao tác không an toàn** có thể bảo vệ người dùng tốt hơn. Chỉ xác nhận giảm thiểu và khôi phục khi **kết quả nghiệp vụ, tính đúng đắn dữ liệu, backlog và rủi ro tồn** được quan sát và kiểm soát.
