# Xác định phụ thuộc ngoài, phụ thuộc nội bộ và phụ thuộc dùng chung

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Lúc 10:08, tỷ lệ hoàn tất đơn hàng giảm, đồng thời người dùng của ba sản phẩm khác nhau báo không đăng nhập được. Checkout API vẫn chạy, CPU thấp và health check trả về thành công. Nhóm Checkout nghi nhà cung cấp thanh toán; nhóm Identity nghi thay đổi gần đây; nhóm Platform thấy DNS nội bộ có lỗi truy vấn từng đợt. Bảng trạng thái của hai nhà cung cấp bên ngoài chưa báo sự cố, nhưng việc nhân viên đăng nhập vào dashboard cũng bắt đầu trục trặc.

Trong tình huống này, hỏi “dịch vụ nào hỏng?” chưa đủ. Đội ứng phó phải biết **dịch vụ nào cần dịch vụ nào**, **phụ thuộc thuộc phạm vi kiểm soát của ai**, **phụ thuộc nào được nhiều hành trình sử dụng**, và **một lỗi ở một điểm có thể lan tới bao nhiêu dịch vụ khác**. Không nhận diện được phụ thuộc có thể khiến nhiều đội cùng rollback nhầm, liên tục retry vào một hệ thống đã quá tải, chuyển traffic tới vùng không đủ dữ liệu hoặc tuyên bố hồi phục khi các tác vụ nền vẫn thất bại.

Bài học này xây dựng năng lực **nhận diện và xác minh quan hệ phụ thuộc** cho việc phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục và truyền thông trong sự cố. Trọng tâm là **phụ thuộc ngoài, phụ thuộc nội bộ và phụ thuộc dùng chung**; các biện pháp xử lý kỹ thuật cụ thể vẫn phải tuân theo runbook, quyền quyết định và chính sách thay đổi của hệ thống thực.

**Sau bài, người học có thể:**

1. Phân loại một quan hệ phụ thuộc theo **ranh giới tổ chức** và **mức độ dùng chung** mà không nhầm chúng là ba nhóm loại trừ nhau.
2. Vẽ đồ thị phụ thuộc có **chiều gọi**, phương thức đồng bộ/bất đồng bộ, đường dữ liệu/điều khiển và các nhánh dự phòng.
3. Lập danh mục phụ thuộc từ **hành trình người dùng** tới service, platform, mạng, định danh, database, nhà cung cấp và công cụ ứng phó.
4. Nhận diện **phụ thuộc trực tiếp, gián tiếp, ẩn, điều kiện, thiết yếu và suy giảm được**, cùng những điểm lỗi chung.
5. Sử dụng nhiều nguồn bằng chứng để kiểm tra sơ đồ thay vì chỉ tin sơ đồ kiến trúc đã cũ.
6. Đánh giá **blast radius**, tốc độ lan truyền lỗi, tác động nghiệp vụ và dữ liệu khi phụ thuộc suy giảm.
7. Phân biệt “nhà cung cấp đang lỗi” với “tích hợp của mình đang lỗi” dựa trên dữ kiện có thể kiểm chứng.
8. Chuẩn bị hồ sơ owner, on-call, vendor escalation, tín hiệu đo, giới hạn và phương án suy giảm có điều kiện.
9. Thực hành điều phối incident liên đội, xác minh khôi phục và cập nhật danh mục sau postmortem không đổ lỗi.

## 1. Phụ thuộc là gì trong vận hành dịch vụ?

Một **phụ thuộc (dependency)** là thành phần, dịch vụ, khả năng, dữ liệu hoặc quy trình mà **một hành vi cụ thể của hệ thống cần dựa vào** để hoàn thành đúng kỳ vọng. Quan hệ phụ thuộc phải được mô tả theo **hành trình hoặc tác vụ**, không chỉ theo việc hai thành phần có kết nối mạng.

Ví dụ:

- Checkout cần Payment Adapter để **thanh toán trả trước**.
- Checkout cần Order Database để **ghi đơn hàng**.
- Checkout có thể không cần Notification Worker phản hồi ngay khi tạo đơn, nhưng **khách hàng vẫn bị ảnh hưởng** nếu email xác nhận đến trễ.
- On-call cần Identity Provider hoặc đường xác thực dự phòng để **đăng nhập công cụ quản trị**.
- Hệ thống cần KMS để **giải mã bí mật hoặc ký dữ liệu**, tùy kiến trúc, kể cả khi service được deploy thành công.

Một kết nối mạng được thấy trong trace **chưa chứng minh** nó là phụ thuộc thiết yếu: có thể là telemetry, prefetch, tác vụ tùy chọn hoặc đường gọi đã không còn dùng. Ngược lại, một phụ thuộc không xuất hiện trong trace tại thời điểm quan sát **không có nghĩa nó không tồn tại**: failover, gia hạn certificate, khởi động instance, renew lease và xử lý cuối ngày có thể chỉ chạy theo điều kiện.

### 1.1. Gọi đúng chiều của cạnh phụ thuộc

Trong bài này dùng quy ước:

**A → B nghĩa là “A phụ thuộc vào B để hoàn thành một khả năng được mô tả”.**

Nếu Checkout gọi Payment Adapter thì cạnh là **Checkout → Payment Adapter**. Khi Payment Adapter lỗi, Checkout có thể bị ảnh hưởng theo chiều ngược với mũi tên phụ thuộc. Ghi rõ quy ước tránh hiểu ngược khi đọc graph và phân tích blast radius.

Một cạnh nên có thêm nhãn: **phụ thuộc để làm gì**, **khi nào**, **độ quan trọng**, **cách thất bại**, **owner**. Chỉ viết “Checkout → DB” sẽ không cho biết đó là đường đọc sản phẩm, ghi đơn hàng hay kiểm tra trạng thái thanh toán.

## 2. Ba thuật ngữ là hai trục phân loại, không phải ba ô loại trừ

Điểm dễ nhầm nhất: **nội bộ/ngoài** trả lời “ai sở hữu, vận hành hoặc kiểm soát thành phần?”, còn **dùng chung** trả lời “bao nhiêu dịch vụ/hành trình cùng cần thành phần đó?”. Vì vậy **một phụ thuộc vừa có thể là ngoài vừa dùng chung**, hoặc **vừa nội bộ vừa dùng chung**.

### 2.1. Trục A — Ranh giới kiểm soát

| Nhóm | Dấu hiệu | Ví dụ | Điều cần chuẩn bị |
| --- | --- | --- | --- |
| **Phụ thuộc nội bộ (internal)** | Thành phần do tổ chức trực tiếp quản lý hoặc có quyền thay đổi vận hành theo chính sách | Order Database của doanh nghiệp, service Identity tự vận hành, message broker của Platform | Service owner, on-call, access runbook, cấu hình và recovery path |
| **Phụ thuộc ngoài (external)** | Thành phần/khả năng do tổ chức khác cung cấp hoặc điều hành; mình có thể cấu hình tích hợp nhưng không sở hữu control plane bên kia | PSP, SMS provider, dịch vụ xác thực SaaS, API đối tác, DNS/CDN managed | Owner tích hợp nội bộ, vendor contact/SLA, giới hạn quota, telemetry độc lập, phương án khi vendor suy giảm |
| **Vùng trách nhiệm hỗn hợp** | Một bên vận hành nền tảng, đội mình chịu trách nhiệm config, dữ liệu hoặc tích hợp | Managed database, cloud IAM, gateway thanh toán qua adapter tự viết | Phân tách lỗi dịch vụ vendor với lỗi cấu hình, account, permission và ứng dụng của mình |

**Ranh giới này mang tính vận hành**, không chỉ là vị trí đặt máy chủ. Một cơ sở dữ liệu managed nằm trong tài khoản cloud của doanh nghiệp có thể do cloud provider vận hành hạ tầng, trong khi tổ chức vẫn chịu trách nhiệm schema, backup policy, IAM và query. Cần **mô tả ownership theo lớp** chứ không ép toàn bộ thành “của vendor” hoặc “của mình”.

### 2.2. Trục B — Phạm vi dùng chung

| Nhóm | Dấu hiệu | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| **Riêng cho một dịch vụ/hành trình** | Chỉ một consumer hoặc phạm vi tách biệt đã kiểm chứng | Cache riêng của Recommendation | Có thể cô lập tác động tương đối tốt |
| **Dùng chung (shared)** | Nhiều consumer, service, tenant, team hoặc hành trình cùng cần | Identity/SSO, DNS, payment gateway, event bus, cloud region, cluster chung | **Blast radius** lớn; nhiều đội báo lỗi cùng lúc; tranh chấp tài nguyên |
| **Dùng chung theo điều kiện** | Chỉ được nhiều hệ thống sử dụng ở một chế độ hoặc thời điểm | Vùng DR, dịch vụ phát hành certificate, KMS dùng khi khởi động, hệ thống batch cuối ngày | Lỗi có thể ẩn cho tới khi scale, deploy, failover hoặc rotate |

**Shared** không đồng nghĩa thành phần luôn có nhiều tenant. Một singleton database phục vụ hai hành trình khác nhau cũng có thể là phụ thuộc dùng chung. Ngược lại, cùng dùng một hãng cloud nhưng ở **failure domain độc lập thực sự** có thể có blast radius khác; cần kiểm chứng kiến trúc chứ không suy từ logo vendor.

### 2.3. Ma trận kết hợp hai trục

|  | Dùng riêng | Dùng chung |
| --- | --- | --- |
| **Nội bộ** | Cache sản phẩm chỉ phục vụ Recommendation | DNS nội bộ, event bus chung, service Identity nội bộ |
| **Ngoài** | API xác thực của một đối tác chỉ dùng bởi một sản phẩm | PSP chung cho nhiều ứng dụng, CDN chung, SaaS IdP chung |
| **Hỗn hợp** | Managed DB dùng cho một hệ thống | Managed message broker chung; cloud network/account chung |

**Kết luận bắt buộc:** Ba nhãn trong tên bài không phải lựa chọn kiểu “chọn một trong ba”. Khi lập catalog, nên có **hai trường độc lập**: ownership_boundary và sharing_scope, bên cạnh owner và failure domain.

## 3. Các trục bổ sung giúp dự đoán tác động thật

Phân loại nội bộ/ngoài/dùng chung là bước đầu; incident triage cần hiểu thêm:

| Trục | Các trạng thái thường gặp | Ý nghĩa khi sự cố |
| --- | --- | --- |
| **Cấp độ quan hệ** | Trực tiếp / gián tiếp / transitive | Phụ thuộc sâu vẫn có thể làm hỏng kết quả người dùng |
| **Kiểu gọi** | Đồng bộ / bất đồng bộ / batch / event-driven | Tác động tức thời hay xuất hiện sau dưới dạng lag và backlog |
| **Bắt buộc hay tùy chọn** | Hard dependency / soft dependency / có đường degrade | Có thể hoàn tất hành trình khi thành phần lỗi không? |
| **Thời điểm dùng** | Runtime / deploy-time / startup-time / failover-time / maintenance-time | Health check lúc chạy bình thường có thể không phát hiện lỗi |
| **Lớp hệ thống** | Data plane / control plane / identity / observability / communication | Mất quyền sửa/quan sát có thể kéo dài incident dù traffic còn chạy |
| **Chiều tác động** | Đọc / ghi / xác thực / ký / điều phối / kiểm toán | Những bất biến nào bị đe dọa? |
| **Phạm vi** | Region / AZ / account / tenant / cluster / global | Mức lan truyền lỗi và khả năng cô lập |
| **Độ tin cậy quan hệ** | Đã xác minh / suy luận / chưa thử / lỗi thời | Không dùng giả định chưa thử làm cơ sở failover nguy hiểm |
| **Dự phòng** | Không có / hoạt động song song / chuyển thủ công / fallback theo điều kiện | Có thực sự độc lập và đáp ứng toàn vẹn dữ liệu không? |

### 3.1. Phụ thuộc đồng bộ

Checkout gọi Payment Adapter và chờ đáp án trước khi xác nhận đơn trả trước. Nếu Payment Adapter timeout, request có thể chậm, vượt hạn, thất bại hoặc ở trạng thái **không chắc giao dịch đã được chấp thuận hay chưa**. Các lần retry không giới hạn có thể khuếch đại tải. Cần ghi rõ **deadline, timeout, retry policy, idempotency và kết quả nghiệp vụ**.

### 3.2. Phụ thuộc bất đồng bộ

Order Service ghi đơn, sau đó phát event để Notification Worker gửi email. Nếu worker lỗi, **đơn có thể vẫn được tạo đúng** nhưng email trễ. Ngược lại, nếu việc phát event thất bại và cơ chế outbox không được kiểm soát, hệ thống có thể trả thành công nhưng bỏ sót công việc quan trọng. Cần phân biệt **điểm commit chính**, **event delivery**, **consumer processing** và **kết quả cuối**.

### 3.3. Phụ thuộc ẩn theo thời điểm

Một service có thể chạy nhiều ngày với token hiện tại; tới lúc token hết hạn hoặc instance restart mới cần IdP/KMS/DNS. Vì thế một outage của control plane có thể chỉ bộc lộ khi autoscale hoặc deploy. Catalog phải ghi các quan hệ **không xuất hiện trong traffic hằng ngày** nhưng quyết định khả năng phục hồi.

## 4. Bắt đầu từ hành trình người dùng, không bắt đầu từ danh sách microservice

Một inventory gồm hàng trăm service không nói lên hậu quả của một outage nếu không liên kết với **kết quả người dùng và nghiệp vụ**.

### 4.1. Cây phân rã hành trình

Ví dụ một nền tảng bán hàng có ba hành trình:

| Hành trình | Kết quả được coi là thành công | Phụ thuộc nổi bật |
| --- | --- | --- |
| **Đăng nhập** | Người dùng tạo phiên hợp lệ và truy cập chức năng được phép | Edge/CDN, Identity, token signing key, session store |
| **Đặt đơn trả trước** | Đơn được ghi hợp lệ và trạng thái thanh toán rõ, không trùng | Checkout, Order DB, Payment Adapter, PSP, fraud/risk service nếu là điều kiện bắt buộc |
| **Nhận xác nhận** | Người dùng nhận email/SMS theo thời hạn cam kết | Event Bus, Notification Worker, provider ngoài, template config |

Mỗi hành trình nên có:

1. **Điểm bắt đầu và kết thúc có thể đo:** Không dùng “API 200” nếu nghiệp vụ cần trạng thái dữ liệu cuối cùng.
2. **Các bước bắt buộc:** Không thành công nếu bước đó lỗi.
3. **Các bước tùy chọn hoặc xử lý sau:** Có thể degrade nhưng vẫn gây tác động khách hàng.
4. **Nhóm người dùng/phân vùng:** Region, tenant, gói sản phẩm, phương thức thanh toán.
5. **Nguồn sự thật:** Database/ledger/provider nào xác định kết quả hợp lệ?
6. **Các đường dự phòng đã được thử:** Không nhầm “cấu hình có hai endpoint” với khả năng chuyển an toàn.

### 4.2. Đường quan trọng (critical path) và điểm cắt

Nếu đặt đơn trả trước bắt buộc đi qua **Checkout → Payment Adapter → PSP**, thì lỗi ở một thành phần trong đường này có thể chặn kết quả. Nhưng nếu ứng dụng cho phép trả sau, PSP có thể không nằm trên critical path của **mọi** đơn. Cần lập bản đồ **theo phương thức**, không tuyên bố “mọi checkout đều phụ thuộc PSP” một cách thiếu điều kiện.

Một **điểm cắt (cut point)** là thành phần mà khi mất có thể ngăn toàn bộ hoặc một tập lớn đường thành công. Identity, DNS hoặc cơ chế ký token dùng chung có thể là điểm cắt cho nhiều hành trình. Đánh dấu điểm cắt giúp ưu tiên điều tra và chuẩn bị game day.

## 5. Vẽ dependency graph đúng chiều và có nhãn

### 5.1. Graph cho hệ thống minh họa

~~~mermaid
flowchart LR
    USER["Người mua"] --> EDGE["CDN / Edge (ngoài, chung)"]
    EDGE --> WEB["Web / Mobile API (nội bộ)"]
    WEB --> ID["Identity (nội bộ, chung)"]
    WEB --> CHECKOUT["Checkout (nội bộ)"]
    CHECKOUT --> ORDER["Order DB (nội bộ)"]
    CHECKOUT --> PAY["Payment Adapter (nội bộ)"]
    PAY --> PSP["Payment Provider (ngoài, chung)"]
    PAY --> RISK["Risk API (ngoài)"]
    ORDER --> BUS["Event Bus (nội bộ, chung)"]
    BUS --> NOTIFY["Notification Worker (nội bộ)"]
    NOTIFY --> SMS["SMS Provider (ngoài)"]
    ID --> KMS["Managed KMS (ngoài/managed, chung)"]
    CHECKOUT --> DNS["DNS / Service Discovery (chung)"]
    ID --> DNS
    PAY --> DNS
~~~

Trong sơ đồ, các mũi tên từ người mua tới Edge và Edge tới API biểu diễn **đường yêu cầu**, còn cạnh giữa service và tài nguyên phía sau biểu diễn **quan hệ tiêu thụ/phụ thuộc**. Khi muốn dùng graph để tính phụ thuộc tự động, hãy **chuẩn hóa riêng một loại cạnh** và ghi nhãn rõ; không trộn đường request với quan hệ ownership mà không phân biệt.

**Điều cần thấy ngay:** Checkout và Identity cùng dùng DNS, nên lỗi DNS có thể tạo triệu chứng ở cả thanh toán lẫn đăng nhập. PSP là ngoài và có thể dùng chung cho nhiều app; Event Bus là nội bộ và dùng chung; KMS managed có trách nhiệm hỗn hợp giữa provider và cấu hình IAM/khóa của doanh nghiệp.

### 5.2. Graph phụ thuộc thuần để phân tích blast radius

~~~mermaid
flowchart TD
    J1["Journey: Login"] --> ID["Identity"]
    J2["Journey: Paid checkout"] --> C["Checkout"]
    J3["Journey: Email confirmation"] --> N["Notification"]
    C --> P["Payment Adapter"]
    P --> V["External PSP"]
    C --> D["Order DB"]
    D --> B["Shared Event Bus"]
    N --> B
    ID --> S["Shared DNS"]
    C --> S
    P --> S
    N --> S
~~~

Ở graph này **mọi mũi tên đều có nghĩa A phụ thuộc B**. Khi Shared DNS suy giảm, có thể truy ngược các consumer **Identity, Checkout, Payment Adapter, Notification**, rồi từ đó suy các journey có nguy cơ bị ảnh hưởng. Đây là **candidate blast radius**, không tự chứng minh mọi hành trình đã lỗi: cache, deadline, cơ chế fail-open/fail-closed và các nhánh dự phòng có thể thay đổi tác động.

### 5.3. Lưu loại quan hệ và điều kiện của cạnh

Đối với mỗi cạnh quan trọng, cần ghi:

- **consumer → dependency** và mục đích;
- **call_type:** synchronous, asynchronous, periodic, startup, deployment;
- **criticality:** required, conditional, optional; và điều kiện;
- **failure_behavior:** timeout, queue, reject, fallback, stale cache, retry;
- **scoping:** region, tenant, endpoint, environment;
- **control/data boundary:** dữ liệu nhạy cảm hoặc quyền nào đi qua cạnh;
- **observability:** metric, trace/span, error code và phép đo người dùng;
- **owner/reviewer** và thời điểm xác minh.

Chỉ nhìn hộp và đường nối rất khó ra quyết định an toàn khi sự cố có rủi ro mất dữ liệu.

## 6. Tìm phụ thuộc nội bộ

Phụ thuộc nội bộ thường có thể được điều tra sâu và thao tác trực tiếp hơn, nhưng **không có nghĩa mọi người trực đều có quyền**. Owner của nền tảng dùng chung có thể khác owner của dịch vụ gọi nó.

### 6.1. Các nguồn khám phá

| Nguồn | Thường phát hiện | Giới hạn |
| --- | --- | --- |
| **Service catalog/CMDB** | Owner, service ID, dependency đã khai báo | Có thể lỗi thời hoặc thiếu đường gọi động |
| **Repository/config/IaC** | Endpoint, SDK, DNS, database, queue, secrets references | Những đường phụ thuộc khởi tạo lúc runtime có thể không lộ hết |
| **Distributed tracing** | Lời gọi thực giữa service trong một request | Không bao phủ đường async, batch, health startup hoặc trace bị sampling |
| **Network/service mesh telemetry** | Lưu lượng giữa workload và endpoint | Không đủ giải thích semantics hoặc kết quả nghiệp vụ |
| **Metrics/logs** | Timeout, error class, queue age, consumer lag, DB saturation | Có thể thiếu khi observability chính đang lỗi |
| **Deployment/incident history** | Những thành phần thường hỏng cùng sau rollout | Tương quan không chứng minh quan hệ nhân quả |
| **Owner interview/tabletop** | Quan hệ ẩn, thao tác tay, kịch bản failover | Phụ thuộc trí nhớ; cần bằng chứng kỹ thuật khi có thể |
| **Synthetic/end-to-end tests** | Kết quả hành trình khi một điều kiện lỗi | Cần phân đoạn đúng; test có thể không bao phủ toàn bộ traffic |

**Đừng chỉ chạy tìm kiếm code và coi danh sách package imports là dependency runtime.** Package dùng để build, thư viện không gọi mạng, endpoint đã chết và dependency ở control plane cần được phân loại riêng. Mục tiêu là **khả năng nào sẽ mất khi thành phần B không phục vụ**.

### 6.2. Cấu trúc nền tảng nội bộ dùng chung

Một doanh nghiệp có thể vận hành chung:

- Authentication/Authorization;
- DNS/service discovery;
- message/event broker;
- secret manager hoặc key broker tự vận hành;
- CI/CD và artifact registry;
- network gateway, ingress hoặc service mesh control plane;
- observability, alerting và incident tracker;
- database cluster hoặc object storage;
- feature flag service;
- quota/rate-limit gateway.

Mỗi thành phần có thể là **phụ thuộc runtime** của sản phẩm, **phụ thuộc để triển khai/khôi phục**, hoặc cả hai. Một outage của shared CI/CD không nhất thiết làm người dùng mất dịch vụ ngay, nhưng có thể **ngăn rollback khi thật sự cần**; vì vậy vẫn thuộc risk map của Incident Management.

## 7. Tìm phụ thuộc ngoài

Phụ thuộc ngoài gồm API đối tác, SaaS, DNS/CDN managed, cloud services, thanh toán, email/SMS, chống gian lận, định danh bên thứ ba, dữ liệu thị trường và nhiều nền tảng khác nằm ngoài quyền vận hành trực tiếp.

### 7.1. Tách khả năng của vendor và cấu hình tích hợp

| Lớp | Ai có thể tác động? | Ví dụ nguyên nhân lỗi | Bằng chứng hữu ích |
| --- | --- | --- | --- |
| **Service provider** | Vendor vận hành nền tảng | Endpoint upstream 5xx, outage theo region, quota ở nền tảng | Provider incident/status, request IDs, external probes |
| **Đường mạng/kết nối** | ISP, DNS, cloud network, cấu hình của mình | DNS sai, TLS handshake fail, route đứt | DNS/TLS timing, network telemetry theo nguồn và vùng |
| **Cấu hình tài khoản của mình** | Owner tích hợp/IAM nội bộ | Key hết hạn, quota plan, API permission, sai callback URL | Config/change history, auth error codes |
| **Adapter/client library của mình** | Service owner | Retry storm, parser lỗi, timeout quá ngắn, sai idempotency | Deploy history, traces, mẫu request/response đã lọc nhạy cảm |
| **Kết quả nghiệp vụ** | Nhiều bên phối hợp | PSP trả chấp thuận nhưng đơn chưa commit | Reconciliation ID, nguồn chuẩn của transaction |

**Không kết luận “vendor down” chỉ vì client nhận timeout.** Timeout có thể do DNS, mạng, cấu hình certificate, connection pool, rate limit, lỗi xử lý response hoặc upstream. Cần so sánh từ nhiều nguồn và đánh dấu độ chắc chắn.

### 7.2. Những thông tin cần có về mỗi vendor

- **Mã vendor và sản phẩm tích hợp**, endpoint/region hoặc tenant/account.
- **Tính năng kinh doanh phụ thuộc**, phân đoạn khách hàng và mức độ thiết yếu.
- **Contract/SLA/SLO** nếu tồn tại, cùng giới hạn cách đo; không tự suy SLA bằng trạng thái dashboard.
- **Quota/rate limit** và hành vi 429/throttling khi quá hạn.
- **Timeout, retry, idempotency, webhook semantics** của client và hợp đồng API.
- **Trang trạng thái và kênh hỗ trợ** đã được xác minh; priority escalation nếu có.
- **Owner nội bộ chịu trách nhiệm tích hợp**, owner quan hệ vendor và on-call liên quan.
- **Phương án giảm chức năng/fallback** và điều kiện an toàn, đặc biệt với ghi tiền hoặc dữ liệu nhạy cảm.
- **Bằng chứng vận hành độc lập** như synthetic journey và kết quả nghiệp vụ.
- **Data/privacy boundary** và các hạn chế chia sẻ dữ liệu với bên ngoài.

Chủ sở hữu nhà cung cấp không phải lúc nào là người có thể rollback adapter. Cần ghi **business/vendor liaison** và **technical integration owner** riêng khi phù hợp.

### 7.3. Phụ thuộc gián tiếp qua vendor

Ví dụ hệ thống gọi một API định danh bên ngoài; API đó lại phụ thuộc DNS hoặc một data provider khác. Bạn có thể không nhìn thấy đồ thị nội bộ vendor, nhưng vẫn cần ghi **phụ thuộc vận hành có thể quan sát được**, trạng thái đa vùng, quota và các thông tin vendor công bố.

Không tự tạo các cạnh nội bộ vendor như thể đã được kiểm chứng. Dùng nhãn **unknown/provider-managed** và lưu giới hạn hiểu biết. Một failure domain chưa quan sát được vẫn có thể tồn tại.

## 8. Phụ thuộc dùng chung và common-mode failure

**Common-mode failure** là một nguyên nhân hoặc failure domain có thể làm nhiều thành phần suy giảm cùng lúc, dù nhìn bề ngoài là các sự cố riêng.

Ví dụ:

- DNS nội bộ lỗi khiến Login, Checkout, Billing và công cụ giám sát cùng timeout.
- Cloud region mất network làm Order DB, queue và CI runner cùng không phục vụ.
- Identity Provider dùng chung cho khách hàng và nhân viên lỗi khiến cả sản phẩm lẫn đường ứng phó bị chặn.
- Một quota của API bên ngoài dùng chung bị cạn, làm nhiều ứng dụng nhận 429.
- Managed KMS chung không khả dụng khi các workload cần giải mã secrets ở lúc khởi động.
- Event Bus chung bị đầy, nhiều consumer lag tăng và thông báo gửi trễ.

### 8.1. Những nguồn “chia sẻ” dễ bị bỏ qua

| Tầng chia sẻ | Ví dụ | Dấu hiệu khi lỗi |
| --- | --- | --- |
| **Infra** | Region, cluster, shared ingress, NAT, egress gateway | Nhiều service lỗi cùng vùng hoặc cùng đường ra |
| **Identity** | SSO, IAM policy, certificate authority, token signing service | 401/403 hoặc không tạo phiên ở nhiều ứng dụng |
| **Data** | DB cluster, storage pool, KMS, shared cache | Độ trễ/giao dịch lỗi đồng thời, vấn đề consistency |
| **Messaging** | Broker, topic namespace, consumer quota | Backlog nhiều queue, event lag dây chuyền |
| **Vendor** | PSP, SMS, anti-fraud, CDN, shared API quota | Lỗi có cùng mã/vendor/tenant, có thể theo cohort |
| **Operations** | Pager, chat, CI/CD, runbook wiki, observability | Đội trực mất khả năng phối hợp, xem số liệu hoặc sửa lỗi |
| **Human/process** | Một on-call chịu nhiều dịch vụ, một approver, một credential custodian | Chậm phản hồi hoặc không có người thực thi đúng quyền |

**Shared không đồng nghĩa mọi consumer bị ảnh hưởng như nhau**. Khi một queue broker chung quá tải, consumer ưu tiên cao có thể còn quota và luồng thấp ưu tiên bị trễ; một cluster chung có thể ảnh hưởng riêng namespace có node affinity giống nhau. Phân tích phải gắn với **partition và giới hạn tài nguyên**.

### 8.2. Trùng vendor không tự chứng minh độc lập hay cùng lỗi

Hai hệ thống chạy trên cùng cloud có thể được tách account, region và network đủ độc lập với một số sự cố, nhưng vẫn chung IAM/control plane hoặc lỗi toàn provider. Ngược lại, hai vendor khác nhau có thể cùng thuê hạ tầng DNS/CDN hoặc cùng data source. Khi thiết kế “backup vendor”, cần hỏi **cùng điểm lỗi nào vẫn tồn tại**.

Điều quan trọng là **đo failure domain theo kịch bản**, không xem “đa nhà cung cấp” là giải pháp tự động cho mọi loại outage.

## 9. Phân biệt blast radius và phạm vi đã xác minh

Một đồ thị trả lời “**những nơi nào có thể bị ảnh hưởng**”, còn telemetry và phản ánh người dùng trả lời “**những nơi nào thực sự bị ảnh hưởng lúc này**”.

### 9.1. Ba lớp phạm vi

1. **Theoretical blast radius:** Tất cả consumer có đường phụ thuộc tới thành phần nghi lỗi, có kể cả phụ thuộc điều kiện.
2. **Observed impact:** Những hành trình, cohort, region, thời điểm đã có bằng chứng suy giảm.
3. **Unobserved/unknown exposure:** Những đường chưa có dữ liệu, lượng traffic nhỏ, batch chưa chạy, failover chưa kích hoạt.

Trong incident, IC nên yêu cầu ghi **cả ba lớp**. Không lấy graph để khẳng định mọi khách hàng đều lỗi; cũng không lấy một dashboard xanh để khẳng định những consumer chưa quan sát không bị ảnh hưởng.

### 9.2. Truy ngược từ dependency tới consumers

Giả sử shared message broker có lỗi. Kiểm tra theo thứ tự:

1. Những service trực tiếp **publish/consume** broker và topic nào?
2. Hành trình nào cần event **trước khi trả kết quả**, hành trình nào xử lý sau?
3. Consumer có retry, DLQ, buffer hoặc queue khác đủ an toàn không?
4. Tenant, priority class hoặc region nào cùng quota?
5. Dữ liệu mới có bị bỏ, trùng, xử lý muộn hoặc chỉ bị trễ?
6. Những downstream systems nào có thể gây phản hồi ngược, ví dụ retry quá nhiều?
7. Đâu là nguồn kiểm chứng nghiệp vụ thay vì chỉ metric của broker?

**Tốc độ lan truyền** cũng quan trọng: một lỗi đồng bộ có thể hiện trong vài giây; một lỗi bất đồng bộ có thể chỉ bộc lộ sau khi queue age vượt thời hạn nghiệp vụ.

### 9.3. Công thức tư duy về độ tin cậy

Khi hành trình **bắt buộc** đồng thời có A và B, độ sẵn sàng của hành trình không thể tốt hơn thành phần yếu hơn trong các điều kiện tương ứng. Nếu giả định độc lập để tính xác suất, có thể xấp xỉ:

\[
P(\text{success of A and B}) = P(A) \times P(B)
\]

Trong thực tế, các phụ thuộc thường **không độc lập** vì cùng region, DNS, IAM hoặc vendor. Không dùng phép nhân đơn giản để tuyên bố mức availability của một hành trình khi chưa có mô hình tương quan, recovery và phân đoạn traffic. Mục đích của công thức là nhắc rằng **cộng thêm các bước bắt buộc có thể làm tăng điểm thất bại**, và quan hệ dùng chung làm giả định độc lập đặc biệt nguy hiểm.

## 10. Cách xây dựng danh mục phụ thuộc từng bước

### 10.1. Quy trình khám phá

1. **Chọn hành trình:** Ví dụ “đơn trả trước hoàn tất, không thu tiền trùng” thay vì “service checkout hoạt động”.
2. **Vẽ luồng chính:** Từ client/edge tới application, dữ liệu, PSP và đường async.
3. **Tách các nhánh điều kiện:** COD vs prepaid; login mới vs token còn hiệu lực; cache hit vs miss.
4. **Gắn owner và boundary:** Nội bộ, ngoài, trách nhiệm hỗn hợp; consumer owner và provider owner.
5. **Gắn shared scope:** Những journey/service/team/tenant khác cũng dùng cùng khả năng.
6. **Đánh dấu failure domain:** Region, AZ, account, cluster, network, DNS, credential, quota, vendor.
7. **Xác minh bằng dữ kiện:** Tracing, config/IaC, metrics, synthetic, sự cố cũ, phỏng vấn owner.
8. **Đánh giá tác động:** Hard/soft dependency, mất bao lâu, dữ liệu nào có rủi ro.
9. **Gắn observability và escalation:** Tín hiệu nào, alert nào, route owner/vendor nào.
10. **Lưu phiên bản và giới hạn:** Last verified, confidence và những quan hệ chưa được kiểm chứng.

**Không cần vẽ một siêu đồ thị toàn công ty trước khi có giá trị.** Có thể bắt đầu từ vài hành trình trọng yếu và các phụ thuộc dùng chung lớn, rồi mở rộng theo rủi ro và bài học từ incident.

### 10.2. Phỏng vấn owner bằng câu hỏi hành vi

Thay vì hỏi “service này phụ thuộc gì?”, hỏi:

- Nếu **tắt đường đến DNS** trong 10 phút, chức năng nào mất ngay và chức năng nào chỉ lỗi khi cache hết hạn?
- Nếu **PSP trả timeout sau khi charge thành công**, hệ thống biết giao dịch đã commit bằng nguồn nào?
- Nếu **Event Bus trễ 45 phút**, đơn mới có còn được xác nhận hợp lệ không? Khách bị ảnh hưởng gì?
- Nếu **KMS không cấp khóa mới**, workload đang chạy có chịu được không, instance mới có khởi động được không?
- Nếu **CI/CD và SSO cùng lỗi**, ai có quyền rollback và dùng công cụ nào được phê duyệt?
- Nếu **vùng dự phòng** được kích hoạt, những phụ thuộc nào chỉ tồn tại khi failover?
- Nếu **vendor status báo healthy**, mình có thể dùng chỉ số nào để bác bỏ giả thiết tích hợp khỏe?

Trả lời nên được chứng thực bằng cấu hình, sơ đồ, telemetry hoặc bài thử khi an toàn. Một câu “có lẽ vẫn chạy được” phải được đánh dấu **UNVERIFIED**.

## 11. Mô hình thông tin cho một cạnh dependency

Hãy lưu thông tin tối thiểu để người khác có thể **chọn phép kiểm tra và gọi đúng người** khi lỗi xuất hiện.

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| **consumer_id / dependency_id** | checkout-api → payment-adapter | Đúng chiều, stable ID |
| **relationship_purpose** | Chấp thuận thanh toán trả trước | Không nhầm với hệ thống chỉ gửi telemetry |
| **boundary / sharing_scope** | Internal / shared-by-two-journeys | Phân loại theo hai trục |
| **call_mode / lifecycle** | synchronous / runtime | Dự đoán tác động và thời gian |
| **criticality / condition** | required_if payment_method=prepaid | Không suy ảnh hưởng tới mọi checkout |
| **failure_domain** | vendor tenant + regional endpoint + egress gateway | Xem common-mode |
| **owner / escalation** | Payments on-call, vendor liaison | Không chờ tìm người trong crisis |
| **SLI / evidence** | Prepaid completion, PSP timeout class, pending reconciliation | Phân biệt lỗi vendor và tích hợp |
| **fallback / safety** | Tạm ngừng trả trước nếu được business owner duyệt | Không tự chuyển vendor khi transaction state chưa rõ |
| **confidence / verified_at** | CONFIRMED / ngày, môi trường và người xác nhận | Tránh phụ thuộc graph cũ |

### 11.1. Ví dụ YAML của catalog

Mẫu sau là **schema minh họa**, không phải cấu hình có thể nạp trực tiếp vào một sản phẩm catalog cụ thể.

~~~yaml
catalog_version: "example-1.0"
system_id: commerce-platform
environment: production
owner_team: commerce-reliability
last_reviewed: "2026-11-20"

journeys:
  - id: paid-checkout
    success_definition: order_committed_and_payment_state_unambiguous
    affected_segments: [region-a, region-b]
  - id: login
    success_definition: valid_user_session_created
  - id: order-confirmation
    success_definition: customer_receives_confirmation_within_business_limit

dependencies:
  - edge_id: checkout-to-payment-adapter
    consumer_id: checkout-api
    dependency_id: payment-adapter
    boundary: internal
    sharing_scope: shared
    shared_by: [paid-checkout, subscription-renewal]
    purpose: authorize_prepaid_payment
    mode: synchronous
    lifecycle: runtime
    required_when: payment_method_is_prepaid
    consumer_owner: commerce-oncall
    provider_owner: payments-oncall
    failure_domains: [service-region, internal-dns]
    impact_if_failed: new_prepaid_orders_cannot_complete
    observable_signals:
      - paid_checkout_completion_by_region
      - adapter_timeout_and_error_class
    fallback: approved_business_degrade_only
    confidence: verified
    verified_by: payments-service-owner
    verified_at: "2026-11-20"

  - edge_id: adapter-to-psp-a
    consumer_id: payment-adapter
    dependency_id: external-psp-a
    boundary: external
    sharing_scope: shared
    shared_by: [paid-checkout, subscription-renewal]
    purpose: provider_authorization_and_status
    mode: synchronous
    lifecycle: runtime
    required_when: provider_is_psp_a
    consumer_owner: payments-oncall
    external_vendor_owner: vendor-relations-payments
    failure_domains: [psp-account-quota, psp-region, shared-egress]
    observable_signals:
      - upstream_status_by_provider
      - pending_payment_reconciliation
    fallback: no_blind_retry_or_auto_switch
    confidence: partially_verified
    verified_at: "2026-11-20"

  - edge_id: identity-to-managed-kms
    consumer_id: identity-service
    dependency_id: managed-key-service
    boundary: shared_responsibility
    sharing_scope: shared
    shared_by: [login, staff-authorization]
    purpose: token_signing_or_key_access
    mode: conditional
    lifecycle: runtime_and_startup
    required_when: token_issuance_or_key_refresh
    consumer_owner: identity-oncall
    platform_owner: platform-security
    external_vendor_owner: cloud-provider-support
    failure_domains: [cloud-account, iam-policy, managed-kms-region]
    observable_signals:
      - token_issuance_failure
      - key_service_error_class
    confidence: unverified_failure_mode
    review_needed: true

source_links:
  service_catalog: "<approved catalog reference>"
  oncall_directory: "<approved current on-call source>"
  incident_runbooks: "<approved runbook index>"
~~~

**Ý nghĩa của các placeholder:** Thay bằng nguồn chính thức của doanh nghiệp trước khi sử dụng vận hành. Không lưu API key, password hoặc thông tin khách hàng trong catalog; owner và contact nên trỏ tới hệ thống on-call hiện hành thay vì số cá nhân cố định.

### 11.2. Cần có “sự thật” ở cấp phụ thuộc và cấp cạnh

Một Payment Provider có thể có metadata riêng: region, vendor contact, quota, status page, SLA. Nhưng **cạnh Payment Adapter → PSP** mới cho biết *dịch vụ mình gọi ra sao*, timeout/idempotency nào, hành trình nào bị ảnh hưởng và cách chứng minh kết quả. Lưu cả **node metadata** và **edge metadata** khi cấu trúc catalog hỗ trợ.

## 12. Phát hiện phụ thuộc ẩn và lỗi theo điều kiện

Những sự cố khó thường xuất hiện từ quan hệ không nằm trên “happy path”.

### 12.1. Danh sách các phụ thuộc dễ bị quên

| Phụ thuộc ẩn | Khi nào mới bộc lộ | Ví dụ ảnh hưởng |
| --- | --- | --- |
| **KMS/secret retrieval** | Pod restart, rotate key, cấp token mới | Workload cũ chạy, workload mới không khởi động |
| **Artifact registry** | Rollback, autoscale tạo image mới | Không kéo được image cần để khôi phục |
| **CI/CD runner** | Deploy/rollback sau outage | Không thực hiện thay đổi dù data plane còn phục vụ |
| **DNS TTL/cache** | Cache hết hạn, DNS đổi, kết nối mới | Lỗi xuất hiện từng đợt thay vì ngay |
| **Certificate/CA/OCSP tùy thiết kế** | TLS handshake mới, certificate rotation | API bắt đầu lỗi sau một chu kỳ |
| **IAM/SSO** | Tạo session mới, đổi người trực, privilege elevation | Không có quyền xử lý chính hệ thống Identity đang lỗi |
| **Feature flag service** | Fetch config mới, cache hết hạn | Có thể giữ cấu hình cũ hoặc sai theo cohort |
| **Webhook consumer** | Vendor callback/retry | Thanh toán đã chấp thuận nhưng hệ thống mình chưa cập nhật |
| **Backup/KMS** | Restore/PITR | Có backup nhưng không giải mã hoặc restore được |
| **Quota/limit dùng chung** | Traffic peak, failover, batch cùng chạy | Consumer cạnh tranh quota và làm nhau suy giảm |
| **Logging/audit** | Điều tra và thao tác đặc quyền | Không có bằng chứng để thay đổi an toàn |
| **Vendor support path** | Major outage cần hỗ trợ | Không liên lạc được khi chính portal vendor lỗi |

### 12.2. Kiểm tra “thay đổi kích hoạt phụ thuộc”

Một component có thể không gọi KMS trong trạng thái ổn định, nhưng vừa rollout làm tăng số instance và đột ngột phát sinh nhiều lần lấy khóa. Khi đó **deploy là tác nhân kích hoạt phụ thuộc đã tồn tại**, không nhất thiết có lỗi logic trong bản phát hành. Muốn đánh giá, so sánh mốc autoscale, rotation, TTL và logs từ các vùng.

Không suy luận nguyên nhân chỉ vì lỗi xuất hiện sau deploy; đánh dấu giả thuyết và tìm **tín hiệu phân biệt**.

## 13. Từ dependency graph tới tín hiệu phát hiện

Một đồ thị có giá trị ứng phó khi mỗi quan hệ quan trọng có **tín hiệu đo được**, kể cả khi provider không công bố outage.

### 13.1. Tách bốn cấp quan sát

| Cấp | Kiểm tra | Ví dụ |
| --- | --- | --- |
| **User outcome** | Hành trình có hoàn tất đúng hay không? | Paid-checkout success, login success, email delivery time |
| **Consumer behavior** | Client có timeout, retry, circuit-open, queue và saturation không? | PSP timeouts, active connections, queue age |
| **Dependency health** | Thành phần B có trả lời đúng và đúng thời gian? | Provider status, DB lock wait, DNS error rate |
| **Control/evidence health** | Công cụ quan sát và điều khiển có hoạt động, dữ liệu có mới? | Metrics last timestamp, PAM availability, audit ingest lag |

**Thứ tự ưu tiên:** Dùng user outcome để xác định mức tác động; dùng consumer/dependency signals để khoanh vùng; dùng control/evidence health để hiểu **độ tin cậy của kết luận**.

### 13.2. Mã lỗi và tín hiệu có thể gây hiểu lầm

- **HTTP 5xx:** Có thể là upstream lỗi nhưng cũng có thể do adapter của mình trả 5xx khi parse response.
- **HTTP 429:** Có thể do quota từ vendor, rate limit ở gateway nội bộ hoặc policy account; cần xác định nguồn phát sinh.
- **HTTP 401/403:** Có thể do token hết hạn, clock skew, account permission hoặc IdP; không mặc định là security attack.
- **Timeout:** Có thể request đã được xử lý thành công bên kia nhưng response thất lạc; với thanh toán cần **đối soát**, không retry mù.
- **Latency tăng:** Có thể do queue, connection pool, DNS retry, saturation hoặc client tự đặt timeout không phù hợp.
- **Không có error log:** Có thể thiếu ingest, sampling hoặc traffic không đến được component; không chứng minh thành phần khỏe.
- **Provider status xanh:** Có thể là trạng thái tổng thể, không phản ánh account, vùng, loại API hay tích hợp của mình.

### 13.3. Một bảng chẩn đoán với tín hiệu phân biệt

| Giả thuyết | Bằng chứng ủng hộ | Cần kiểm tra để bác bỏ hoặc giới hạn |
| --- | --- | --- |
| PSP-A suy giảm ở region A | Provider-specific timeout tăng; nhiều consumer cùng ảnh hưởng | Account quota, DNS/egress của mình, PSP-B/control request |
| Adapter mới gây lỗi | Lỗi tương quan rõ với version/cohort, payload parser errors | Trạng thái vendor từ client khác, canary vs stable |
| Shared DNS gây ảnh hưởng | NXDOMAIN/SERVFAIL/timeout nhiều service cùng một resolver | Lỗi chỉ tập trung một endpoint/vendor hay tất cả? |
| Shared DB quá tải | Lock wait/connection saturation, nhiều service cùng chậm | App-level pool exhaustion riêng, query mới, lag đo được |
| Event Bus lỗi | Publish/consume error hoặc lag nhiều topic | Consumer độc lập lỗi, quota theo topic, dead-letter behavior |
| IdP hỏng | Login failures nhiều ứng dụng, token issuance lỗi | Session-only issue, network, certificate, IAM config |

**Không cần chắc nguyên nhân ngay để tuyên bố incident**. Nhưng để chọn biện pháp kỹ thuật có rủi ro lớn, cần kiểm chứng đủ các giả định liên quan tới biện pháp đó.

## 14. Cascading failure: phụ thuộc lỗi làm các phụ thuộc khác suy giảm

Một outage có thể lan rộng không chỉ vì một shared service hỏng, mà vì các consumer **phản ứng khiến hệ thống còn khỏe bị quá tải**.

### 14.1. Chuỗi khuếch đại tải

~~~mermaid
flowchart TD
    A["PSP trả lời chậm"] --> B["Checkout giữ kết nối và request chờ"]
    B --> C["Request timeouts tăng"]
    C --> D["Client/Service retry đồng loạt"]
    D --> E["PSP và connection pool quá tải hơn"]
    E --> C
    C --> F["Checkout error / latency tăng"]
    F --> G["Người dùng bấm thử lại"]
    G --> D
~~~

Chu trình trên là một **vòng phản hồi dương**: retry làm trễ thêm, trễ lại kích retry. Với yêu cầu có tác dụng phụ như thanh toán, retry còn có thể gây giao dịch trùng nếu thiết kế idempotency không đúng.

### 14.2. Những hiệu ứng dây chuyền cần nhận diện

| Cơ chế | Biểu hiện | Câu hỏi điều tra |
| --- | --- | --- |
| **Retry amplification** | QPS tới dependency tăng dù traffic người dùng không tăng tương ứng | Mỗi request gốc tạo bao nhiêu attempt? Có backoff/jitter/budget không? |
| **Thread/connection exhaustion** | Worker chờ upstream làm nghẽn tài nguyên local | Có concurrency limit, timeout deadline và bulkhead không? |
| **Queue buildup** | Event age/consumer lag tăng, DLQ hoặc retry topic phình | Thời hạn nghiệp vụ là gì? Dữ liệu có bị mất hay chỉ trễ? |
| **Fallback overload** | Tất cả traffic dồn vào provider/region B | Capacity và quota B đã thử ở peak chưa? |
| **Cache stampede** | Cache lỗi khiến hàng loạt request đổ xuống DB | Có request coalescing/rate limit/serve-stale an toàn không? |
| **Shared pool contention** | Một consumer chiếm DB pool/broker quota làm nhiều app trễ | Có giới hạn và phân vùng ưu tiên không? |
| **Operational bottleneck** | Cùng một người giữ quyền cho nhiều incident | Có tuyến on-call/approver dự phòng và handoff không? |

**Phân biệt nguyên nhân khởi phát và cơ chế lan truyền.** PSP chậm có thể là trigger; retry thiếu kiểm soát của mình có thể biến một outage khu vực thành suy giảm toàn Checkout. Postmortem nên phân tích cả hai thay vì quy hết trách nhiệm cho vendor.

### 14.3. Vì sao sơ đồ tĩnh chưa đủ?

Graph mô tả **ai phụ thuộc ai**. Incident còn cần **trạng thái động**: tải, quota, timeout, retry, cache, queue, mốc dữ liệu, phiên bản và các thao tác ứng phó. Một cạnh mềm có thể trở thành điểm nghẽn khi fallback chịu toàn bộ traffic; một phụ thuộc async có thể tạo lỗi nghiệp vụ sau vài giờ. Vì vậy catalog phải nối tới telemetry và capacity assumption hiện hành.

## 15. Triage khi nghi sự cố phụ thuộc

Khi nhiều alert xuất hiện cùng lúc, lỗi lớn nhất là coi mỗi alert là một incident độc lập hoặc ép tất cả vào một nguyên nhân chưa được xác minh. Nên bắt đầu từ **tác động người dùng**, rồi hình thành các giả thuyết về dependency.

### 15.1. Sáu bước trong những phút đầu

1. **Xác minh ảnh hưởng:** Hành trình nào thất bại, ở region/tenant/cohort nào, từ thời điểm nào? Dữ liệu có đủ mới không?
2. **Tìm mẫu lỗi chung:** Các service lỗi cùng thời gian, error class, DNS resolver, cluster, vendor endpoint hoặc release không?
3. **Tra graph ngược:** Từ service bị ảnh hưởng đi theo cạnh phụ thuộc; từ shared candidate đi ngược lên danh sách consumer và journey có nguy cơ.
4. **Phân biệt các giả thuyết:** Lỗi vendor, lỗi tích hợp của mình, lỗi shared network/identity/data hoặc hệ quả retry amplification?
5. **Huy động đúng owner:** Service on-call, shared-platform owner, vendor liaison, Data/Security khi rủi ro phát sinh; áp dụng Incident Command nếu nhiều đội/tác động rộng.
6. **Đặt phương án giảm tác động an toàn:** Ưu tiên đã được kiểm thử và có quyền; giữ dữ liệu/transaction đúng, đặt stop condition và theo dõi kết quả.

**Không chờ chứng minh root cause để tuyên bố incident** nếu ảnh hưởng/rủi ro đã đủ theo chính sách. Có thể ghi severity tạm thời và điều chỉnh khi có bằng chứng mới.

### 15.2. Bảng “đã biết, đang nghi, chưa biết”

| Trường | Ví dụ trong major incident |
| --- | --- |
| **Confirmed impact** | Login success giảm tại region A từ khoảng 10:08; metric còn mới |
| **Candidate shared dependency** | DNS resolver chung của Identity, Checkout và API Gateway |
| **Supporting signals** | DNS lookup latency tăng; nhiều service cùng phát sinh timeout |
| **Competing hypotheses** | Resolver quá tải, thay cấu hình routing, lỗi egress mạng |
| **Unknown exposure** | Batch jobs, region B và các client đang dùng DNS cache |
| **Safe immediate actions** | Điều phối owner DNS/Network, theo dõi user SLI, chặn rollout liên quan nếu policy cho phép |
| **Guardrails** | Không thay DNS toàn tổ chức khi chưa có kế hoạch/quan sát; không cho phép hai đường dữ liệu ghi lệch |
| **Next evidence checkpoint** | On-call DNS báo kết quả kiểm tra resolver và change history tại mốc đã hẹn |

Gắn mỗi giả thuyết với **owner và phép kiểm chứng có thể bác bỏ**. Một dòng “đang kiểm tra hệ thống” không giúp IC quyết định ưu tiên.

### 15.3. Đừng dùng graph như bản án nguyên nhân

Nếu Checkout, Login và Billing đều phụ thuộc DNS nhưng chỉ Checkout lỗi, DNS có thể **vẫn** là nguyên nhân một phần: timeout, cache hoặc tên miền khác nhau. Ngược lại, nếu tất cả cùng lỗi sau một deploy shared library, mối quan hệ trên graph có thể chỉ là tương quan. Cần kiểm tra **thời điểm, phạm vi, failure mode và dữ liệu độc lập**.

## 16. Phụ thuộc ngoài: điều tra và phối hợp vendor

Đối với một nhà cung cấp ngoài, đội có ít khả năng thay đổi nội bộ vendor nhưng vẫn chịu trách nhiệm về **trải nghiệm người dùng và cách tích hợp**.

### 16.1. Quy trình kiểm tra vendor có thực sự là nguồn lỗi?

1. Kiểm tra metric **theo vendor, endpoint, region, loại request, tenant/account, mã lỗi và thời gian**.
2. Đối chiếu **user outcome** và kết quả nghiệp vụ, không chỉ tỷ lệ HTTP 200 từ provider.
3. So sánh các client path hợp lệ: stable/canary, vùng khác, đường mạng khác hoặc synthetic test được phê duyệt, nếu có.
4. Kiểm tra **quota, API version, token/cert, TLS, DNS, callback URL và các thay đổi config** phía mình.
5. Xem provider status và kênh hỗ trợ, nhưng **ghi nó như một nguồn**, không là kết luận duy nhất.
6. Nếu có bằng chứng đáng tin, mở ticket vendor với timestamp/timezone, correlation ID **đã lọc dữ liệu nhạy cảm**, phạm vi và yêu cầu hỗ trợ cụ thể.
7. Tiếp tục vận hành nguồn đo **độc lập**; vendor hồi phục không đồng nghĩa ứng dụng của mình tự đối soát xong dữ liệu tồn.

### 16.2. Mẫu dữ liệu gửi nhà cung cấp

~~~text
VENDOR ESCALATION — incident nội bộ <INC-ID>
Vendor/product/account scope: <provider, API, region, tenant/account>
Observed from: <ISO 8601 timestamp + timezone>
User impact: <hành trình, phân đoạn và kết quả đo>
Symptoms: <timeout/429/5xx/invalid response, tỷ lệ, nguồn>
Correlation: <request IDs đã lọc hoặc tham chiếu bảo mật>
Client-side checks: <DNS/TLS/quota/credential/config/version đã kiểm tra>
Competing hypotheses: <các khả năng chưa được loại trừ>
Assistance requested: <xác minh region/service/quota/callback>
Internal owner/coordination route: <role/kênh được phép>
Next checkpoint: <timestamp + timezone>
~~~

**Không gửi secrets, API keys, thẻ thanh toán, dữ liệu cá nhân hoặc payload không cần thiết** vào ticket vendor. Quy trình chia sẻ bằng chứng phải tuân theo quyền dữ liệu và hợp đồng hiện hành.

### 16.3. Shared responsibility trong incident vendor

| Việc | Vendor có thể chịu trách nhiệm | Chủ sở hữu nội bộ vẫn cần làm |
| --- | --- | --- |
| Khôi phục endpoint provider | Điều tra, sửa nền tảng, cung cấp trạng thái | Theo dõi user SLI và thông báo tác động thật |
| Quota/rate limiting | Làm rõ chính sách, thay đổi quota theo quy trình | Kiểm soát retry, concurrency, account usage |
| API hoặc webhook | Giải thích trạng thái và cách tra giao dịch | Idempotency, lưu correlation, xử lý retry/callback |
| Sự cố toàn region | Cung cấp thông tin vùng và ETA nếu đáng tin | Đánh giá fallback, capacity, dữ liệu và điều kiện chuyển |
| Dữ liệu giao dịch | Cung cấp ledger/reference theo thỏa thuận | Đối soát với đơn hàng, không tự đánh dấu mọi giao dịch hoàn tất |

Nếu provider không phản hồi, dùng **escalation theo hợp đồng và contact đã thử trước**. IC điều phối tác động/đối tác; owner tích hợp nội bộ tiếp tục xử lý rủi ro khách hàng, không giao toàn bộ incident cho vendor.

## 17. Phụ thuộc nội bộ: phối hợp các service owner

Khi nghi một thành phần nội bộ lỗi, nhiều đội có thể cùng truy cập hạ tầng và chạy thay đổi. Điều này tăng rủi ro **đụng thao tác**, nhất là với database, DNS, event bus và shared routing.

### 17.1. Tách owner upstream và downstream

Ví dụ Order Service phụ thuộc Shared Event Bus:

- **Order Service Owner** đo tác động lên đơn hàng, khả năng outbox, transaction commit và retry.
- **Event Bus Owner** đo broker, topic, partitions, quota, lag và phương án phục hồi broker.
- **Notification Owner** kiểm tra tác vụ gửi email có trễ/mất/trùng và đường xử lý sau khi broker hồi phục.
- **Data/Business Owner** quyết định tính đúng đắn và nghĩa vụ với những đơn đã nhận.
- **IC** tổng hợp, tránh nhiều thay đổi xung đột, quyết định ưu tiên và cập nhật trạng thái.

Một owner upstream không tự bảo đảm mọi downstream đã hồi phục; một owner downstream không được tự đổi quota của broker chung nếu chưa có thẩm quyền.

### 17.2. Khi nào cần “một incident chung”?

Nếu nhiều service cùng bị một shared dependency nghi vấn và các nhóm cần phối hợp, nên cân nhắc **một incident điều phối chính** với workstream riêng. Mỗi sản phẩm vẫn có thể có ticket/action riêng, nhưng cần:

- Một **IC hoặc cơ chế điều phối rõ** nếu mức ảnh hưởng đáp ứng tiêu chí.
- Một **incident timeline chuẩn** gắn các quyết định và change IDs.
- Một **bảng impact theo journey/tenant/region**, không chỉ trạng thái upstream.
- Một **owner của shared component** chịu trách nhiệm cung cấp thông tin kỹ thuật.
- Một **nguồn thông điệp chung** để Communications/CS không công bố mâu thuẫn.

Không tự động gộp mọi alert gần thời điểm. Có thể có **hai nguyên nhân độc lập** hoặc một lỗi chung kèm lỗi riêng; ghi rõ giả thuyết và dấu vết trước khi kết luận.

### 17.3. Hạn chế thay đổi đồng thời

Đối với shared dependency, IC/Technical Lead nên yêu cầu:

1. Ai đang thao tác vào tài nguyên dùng chung?
2. Những consumer nào có thể bị ảnh hưởng ngoài phạm vi hiện tại?
3. Thao tác có thể làm thay đổi failure mode hoặc che mất dấu vết không?
4. Có telemetry theo consumer để xác minh tác động không?
5. Thay đổi có thể hoàn tác an toàn và quyền có hợp lệ không?
6. Có biện pháp ít rủi ro hơn như giới hạn tải từ một consumer cụ thể không?

Điều phối không có nghĩa IC tự phê duyệt quyền root, thao tác database hoặc chấp nhận mọi rủi ro. Quyền chuyên môn và thẩm quyền chấp nhận hậu quả phải giữ đúng chính sách.

## 18. Phụ thuộc dùng chung: nhận diện mẫu lỗi liên sản phẩm

### 18.1. Bảng quan sát mẫu

| Triệu chứng | Nhận định ban đầu | Kiểm chứng phân biệt |
| --- | --- | --- |
| Login, Checkout và Billing timeout cùng phút | Có thể là DNS/network/shared IAM | So sánh lỗi phân giải, network path, request class, vùng |
| Nhiều app nhận 429 từ cùng API | Quota chung, rate limit vendor | Kiểm tra tenant/account/key, quota utilization, per-client traffic |
| Nhiều queue tăng lag | Broker/storage pool chung hoặc consumer chậm | Kiểm tra broker saturation và per-topic/consumer quota |
| Nhiều service deploy lỗi, traffic cũ vẫn phục vụ | Artifact registry, CI/CD hoặc control plane chung | Kiểm tra startup/deploy dependencies, không nhầm ngay với data-plane incident |
| Các ứng dụng mới không login được, phiên cũ còn sống | IdP/token issuance hoặc key refresh | Kiểm tra new-session SLI, token expiry, KMS/SSO |
| Region B cùng suy giảm sau chuyển lưu lượng | Shared quota/provider hoặc thiếu capacity | Kiểm tra failure domain, quota/công suất và routing thực |

Một shared component có thể ảnh hưởng **khác nhau theo trạng thái**: phiên đang tồn tại không cần IdP ngay, instance mới thì cần; dữ liệu cache cũ vẫn đọc được nhưng ghi mới lỗi. Tập trung hỏi **lúc nào** và **với loại yêu cầu nào** phụ thuộc trở thành bắt buộc.

### 18.2. Xử lý nhiều alert từ một nghi vấn chung

~~~mermaid
sequenceDiagram
    participant O as On-call ứng dụng
    participant I as Incident Commander
    participant S as Shared-platform owner
    participant V as Vendor liaison
    participant C as Communications
    O->>I: Các journey khác nhau lỗi cùng thời gian, kèm evidence
    I->>S: Kiểm tra common-mode dependency và phạm vi consumer
    S-->>I: Facts, hypothesis, failure domains và kiểm tra tiếp
    I->>V: Nếu cần, kiểm tra vendor status/contract route
    V-->>I: Provider evidence và giới hạn đã xác minh
    I->>O: Giao đo user outcome theo từng journey/region
    O-->>I: Impact đã xác minh và unknown segments
    I->>C: Gửi facts/unknowns và thời điểm cập nhật tiếp
    C-->>I: Thông điệp đã được duyệt và phát hành
~~~

Sơ đồ là **vai trò điều phối**, không có nghĩa luôn cần vendor trong một sự cố nội bộ. Các hành động điều tra, giảm thiểu và truyền thông có thể chạy song song.

## 19. Thiết kế resilience theo đặc tính phụ thuộc

Nhận diện phụ thuộc nhằm biết **cần kiểm soát nào**. Không có cơ chế fallback áp dụng được cho mọi dịch vụ, đặc biệt các chức năng có tác dụng phụ.

| Cơ chế | Có thể giúp | Điều kiện và rủi ro |
| --- | --- | --- |
| **Timeout/deadline** | Tránh request chờ vô hạn, giữ tài nguyên consumer | Deadline phải tính cả chuỗi gọi, không tạo tình trạng upstream đã commit nhưng client tưởng thất bại |
| **Retry có backoff/jitter/budget** | Phục hồi lỗi tạm thời | Chỉ retry tác vụ an toàn/idempotent hoặc có cơ chế chống trùng; không khuếch đại tải |
| **Circuit breaker** | Ngừng gọi dependency đang thất bại để bảo vệ consumer | Trạng thái mở circuit có thể làm chức năng suy giảm; cần tín hiệu và recovery probes |
| **Bulkhead/isolated pool** | Một dependency chậm không chiếm toàn bộ tài nguyên | Cần chọn giới hạn và công suất đúng theo tenant/priority |
| **Rate limiting/load shedding** | Bảo vệ hệ thống khỏi quá tải | Phải xác định ưu tiên hành trình và hướng dẫn khách hàng |
| **Fallback/degraded mode** | Tiếp tục một phần chức năng khi dependency mất | Không được bỏ bước dữ liệu/kiểm soát bắt buộc hoặc tạo false success |
| **Cache/serve-stale** | Giữ dữ liệu đọc ít thay đổi khi backend lỗi | Không dùng dữ liệu cũ cho số dư, giá, quyền truy cập hoặc trạng thái thanh toán khi không được phép |
| **Outbox/inbox/idempotency** | Bảo vệ xử lý event và tác dụng phụ | Cần xác định nguồn chuẩn, key, transaction boundary và TTL |
| **Multi-region/vendor** | Giảm phụ thuộc vào một failure domain | Vùng đích cần capacity, credential, consistency; vendor B có thể chung DNS/cloud/quota |
| **Queue buffer/DLQ** | Hấp thu lỗi tạm, tránh mất công việc | Backlog và thời hạn nghiệp vụ phải đo; replay có thể gây trùng |

### 19.1. Hard dependency không thể “fail open” tùy ý

Giả sử Risk API là điều kiện tuân thủ hoặc chống gian lận bắt buộc trước thanh toán. Khi Risk API lỗi, không thể tự bỏ qua đánh giá và nhận tiền chỉ để tăng tỷ lệ thành công. Cần quyết định **theo chính sách và chủ miền rủi ro**, có thể tạm ngừng chức năng hoặc chuyển sang phương thức đã được cho phép.

Một hệ thống authorization cũng không nên **cho phép truy cập mặc định** khi IdP lỗi, trừ trường hợp thiết kế/ủy quyền có kiểm soát phù hợp. “Khả dụng” không được đánh đổi bằng cách làm mất toàn vẹn hoặc bảo mật dữ liệu.

### 19.2. Soft dependency vẫn có thể ảnh hưởng khách hàng

Notification Worker bất đồng bộ có thể không chặn ghi đơn, nhưng email/SMS trễ vẫn khiến người dùng lo ngại, bấm tạo lại yêu cầu hoặc liên hệ hỗ trợ. Cần ghi **tác động hậu xử lý**, SLI về thời gian gửi, backlog, DLQ và hướng dẫn khách hàng khi cần.

### 19.3. Quan hệ dependency thay đổi khi có fallback

Trong chế độ bình thường, Checkout → PSP-A. Khi kích hoạt PSP-B, dependency path trở thành Checkout → Payment Adapter → PSP-B, kèm những điều kiện mới như merchant account, idempotency và quota B. Catalog phải lưu **cả nhánh conditional** và các kiểm chứng an toàn, không chỉ ghi “PSP-B là backup”.

## 20. Phụ thuộc vào chính công cụ ứng phó

Một dependency có thể không nằm trên đường phục vụ khách hàng, nhưng lại quyết định **đội có thể khôi phục được hay không**.

### 20.1. Đồ thị công cụ vận hành

~~~mermaid
flowchart TD
    O["On-call"] --> P["Paging"]
    O --> C["Chat / incident bridge"]
    O --> R["Runbook / service catalog"]
    O --> M["Metrics / logs / traces"]
    O --> A["PAM / quyền điều khiển"]
    R --> S["SSO / Identity chung"]
    M --> S
    C --> S
    A --> S
    A --> V["Secret vault"]
    A --> CTRL["Cloud control plane"]
    CTRL --> APP["Dịch vụ cần khôi phục"]
~~~

Nếu Identity lỗi làm cả khách hàng và nhân viên không đăng nhập được, đây là **common-mode failure của sản phẩm và response plane**. Một runbook lưu trong wiki phụ thuộc cùng SSO không phải đường dự phòng khi SSO lỗi.

### 20.2. Những câu hỏi khi chuẩn bị

- Khi SSO không cấp phiên mới, người trực **không có session cũ** có đọc được runbook tối thiểu không?
- Pager, bridge, danh bạ và luồng approver có phụ thuộc cùng IdP hoặc vendor?
- PAM/vault/KMS, quyền cloud và logging có thể hoạt động khi control plane suy giảm không?
- Một tài khoản break-glass đã được **thiết kế và thử độc lập vừa đủ**, có MFA/custody/audit và thu hồi theo policy chưa?
- Nếu metrics ingest lỗi, còn nguồn đo user outcome khác không; có nhận ra dữ liệu đứng yên không?
- Nếu tool phối hợp chính lỗi, ai giữ **một timeline chuẩn** và cách nhập bù sau khi khôi phục?

**Không tự phá kiểm soát truy cập** để kiểm thử đường khẩn. Kiểm tra bằng tabletop, tài khoản thử, hành động read-only và phê duyệt tương xứng; không lưu secret trong tài liệu.

## 21. Tình huống tổng hợp A — PSP suy giảm hay tích hợp của mình lỗi?

### 21.1. Bối cảnh

Một nền tảng thương mại điện tử có **Checkout API → Payment Adapter → PSP-A** cho trả trước, **Order Database** lưu đơn, **Event Bus** phát sự kiện để gửi xác nhận. PSP-A cũng phục vụ việc gia hạn subscription ở một sản phẩm khác, nên đây là **external + shared dependency**.

Lúc **09:05**, paid-checkout success tại region A giảm từ khoảng 98% xuống 74%. Subscription renewals cũng ghi nhận lỗi nhưng ít traffic. Error code của Payment Adapter cho thấy upstream timeout tăng. Provider status vẫn xanh. Có một thay đổi cấu hình timeout của adapter lúc 09:00.

**Những điều chưa biết:** PSP-A thực sự chậm, adapter timeout quá ngắn, shared egress có lỗi hay một phần transaction đã được PSP chấp thuận nhưng response thất lạc?

### 21.2. Phân loại và khoanh vùng

| Thành phần/quan hệ | Boundary | Shared? | Câu hỏi ứng phó |
| --- | --- | --- | --- |
| Checkout API → Payment Adapter | Internal | Có, adapter cũng phục vụ subscriptions | Lỗi ở client mới hay adapter chung? |
| Payment Adapter → PSP-A | External | Có, PSP account dùng hai journey | Lỗi provider/region/quota hay cấu hình client? |
| Checkout → Order Database | Internal | Có thể dùng chung với order-related workflows | Giao dịch có commit đúng không? |
| Payment Adapter → Egress gateway/DNS | Internal hoặc managed responsibility | Có, nhiều service đi qua | Những API ngoài khác có cùng timeout không? |
| Order Database → Event Bus | Internal | Có, nhiều consumer dùng | Gửi xác nhận có trễ nhưng đơn vẫn đúng không? |

### 21.3. Trình tự điều tra có kiểm soát

1. Xác minh paid-checkout journey theo provider và region; so sánh COD hoặc luồng không cần PSP.
2. Kiểm tra adapter version/config change và timeout budget, đồng thời giữ **hypothesis** rằng vendor chậm.
3. Kiểm tra PSP request IDs, account quota, 429/5xx/timeout và phân biệt **giao dịch chưa rõ trạng thái**.
4. So sánh subscription renewals để nhận diện shared impact, nhưng không suy rằng hai luồng có đúng cùng nguyên nhân.
5. Kiểm tra shared DNS/egress và synthetic từ nguồn độc lập nếu đã được phê duyệt.
6. Liên hệ vendor với dữ kiện cụ thể nếu đủ căn cứ; không chờ vendor xác nhận mới bắt đầu giảm tác động.
7. Xem lựa chọn giảm chức năng/rollback config đã được thử. **Không chuyển provider hoặc retry giao dịch chưa rõ khi thiếu idempotency/reconciliation**.
8. Sau biện pháp, đo paid-checkout SLI, các giao dịch pending, callback, queue và subscription impact.

### 21.4. Kết quả giả định và bài học

Giả sử phân tích cho thấy provider latency chỉ tăng nhẹ, còn cấu hình client timeout giảm quá mức ở một phiên bản mới. Root cause chính thuộc **tích hợp nội bộ**, dù lỗi biểu hiện tại cạnh external. Một kết luận “PSP-A downtime” ngay từ phút đầu sẽ dẫn sai hướng. Incident vẫn có thể cần vendor để đối soát những giao dịch có trạng thái chưa rõ.

**Điểm học:** Phân loại external cho một node không có nghĩa mọi sự cố ở đường gọi node đó do vendor; phải phân biệt **owner của thành phần**, **owner của cạnh tích hợp** và **nguồn lỗi thực**.

## 22. Tình huống tổng hợp B — Shared DNS gây lỗi ở nhiều dịch vụ

### 22.1. Bối cảnh

Một doanh nghiệp dùng DNS resolver nội bộ chung cho Identity, Checkout, Billing và Notification. Lúc 13:40, sau một thay đổi trên hệ thống network, số request DNS timeout tăng từng đợt. Login mới giảm, một số paid-checkout timeout, notification delivery trễ; tuy nhiên dashboard của mỗi service ban đầu chỉ báo lỗi cục bộ. Một số instance có cache DNS nên tiếp tục chạy.

### 22.2. Sơ đồ lan truyền

~~~mermaid
flowchart TD
    DNS["Shared DNS resolver suy giảm"]
    DNS --> ID["Identity: session mới lỗi"]
    DNS --> PAY["Payment Adapter: một số endpoint timeout"]
    DNS --> MSG["Notification: gửi provider trễ"]
    ID --> LOGIN["Journey login suy giảm"]
    PAY --> CHECK["Journey trả trước suy giảm"]
    MSG --> EMAIL["Journey xác nhận trễ"]
    CHECK --> RETRY["Client retry tăng"]
    RETRY --> PAY
~~~

**Lưu ý chiều mũi tên ở sơ đồ này:** Nó mô tả **lan truyền tác động**, không phải quy ước chiều cạnh phụ thuộc của các graph ở mục 5. Không trộn hai loại graph khi tự động tính reachability.

### 22.3. Phương án ứng phó phối hợp

| Vai trò | Việc cần làm | Điều tránh |
| --- | --- | --- |
| IC | Gộp thông tin impact theo journey; phân công DNS/Network owner và các service owners | Gộp mọi lỗi thành cùng nguyên nhân khi chưa đủ chứng cứ |
| DNS/Network owner | Kiểm tra resolver latency/error, network, cấu hình và phạm vi | Thay toàn bộ DNS ngay mà không có stop condition |
| Identity owner | Đo login mới, token/cache behavior và session đã có | Kết luận không có ảnh hưởng vì phiên cũ vẫn chạy |
| Payments owner | Đo prepaid success và pending transactions | Retry PSP mù hoặc chuyển provider thiếu kiểm soát |
| Notification owner | Đo queue age, email delivery và DLQ | Ghi “đã hồi phục” chỉ vì consumer đã kết nối lại |
| Communications | Cập nhật theo kết quả người dùng và mức chắc chắn | Công bố root cause DNS khi còn đang điều tra |

Nếu DNS lỗi được xác minh và có rollback config đã được thử, owner có thể thực hiện theo thẩm quyền; IC theo dõi tác động liên dịch vụ. Khi DNS trở lại, phải đo **login mới**, **giao dịch trả trước**, **email pending**, các phiên/cache và hậu quả phát sinh, không chỉ một query DNS thành công.

### 22.4. Bài học về shared failure domain

Lỗi chung không có nghĩa có một cách phục hồi duy nhất cho mọi consumer. Identity có thể cần xử lý session/token, Payments cần đối soát giao dịch chưa rõ, Notification cần giải quyết backlog. **Upstream recovered** và **downstream recovered** là các mốc khác nhau.

## 23. Tình huống tổng hợp C — Event Bus nội bộ và tác vụ nền

### 23.1. Bối cảnh

Một dịch vụ Appointment ghi lịch hẹn vào Slot Database; sau đó phát event qua Event Bus chung để Notification Worker gửi SMS và Analytics Worker cập nhật báo cáo. Cả hai consumer dùng broker nội bộ nhưng có quota và DLQ khác nhau.

Lúc 16:10, broker bị giới hạn thông lượng. Appointment API tiếp tục trả thành công cho lịch đã commit theo quy tắc nghiệp vụ, trong khi queue age tăng và SMS có thể đến trễ. Một phần event không được phát lại đúng do cơ chế retry riêng.

### 23.2. Phân biệt ba kết quả

| Kết quả | Cần đo | Không suy từ |
| --- | --- | --- |
| **Lịch hẹn được tạo hợp lệ** | Appointment ID, slot allocation, payment state nếu liên quan | HTTP 200 đơn thuần |
| **Event được phát và xử lý** | Outbox/event offset, enqueue, consume, dedup và DLQ | Chỉ nhìn producer có trạng thái Running |
| **SMS được giao tới người dùng** | Provider receipt/delivery status theo hợp đồng, thời gian trễ | Consumer ACK nội bộ hoặc API provider chấp nhận request |

Nếu SMS là **hậu xử lý không quyết định tính hợp lệ của lịch**, có thể đánh giá hai mức ảnh hưởng riêng. Tuy nhiên việc người dùng không nhận xác nhận có thể khiến họ thử đặt lại và tạo tác động gián tiếp. Severity phải theo **tác động thật và nguy cơ dữ liệu**, không do nhãn “async” mà tự hạ thấp.

### 23.3. Biện pháp an toàn trước khi replay

- Xác định **nguồn dữ liệu chuẩn** và event IDs đã được xử lý.
- Kiểm tra consumer **idempotent** và tác dụng phụ của SMS/email/ghi dữ liệu.
- Phân biệt event **mất, trễ, trùng hoặc sai thứ tự**; mỗi loại cần xử lý khác nhau.
- Ghi owner và approval cho reprocessing; không chạy lại toàn bộ queue khi chưa có giới hạn.
- Đo queue age, DLQ, lag theo consumer và số lịch có thông báo thực sự hoàn tất.
- Cập nhật CS/Communications nếu khách hàng cần xác nhận trạng thái bằng kênh thay thế.

**Bài học:** Một shared dependency nội bộ có thể **không chặn response đồng bộ**, nhưng vẫn tạo incident nghiệp vụ do sai lệch kết quả cuối và tác dụng phụ không mong muốn.

## 24. Lập bản đồ sự cố với dữ kiện được kiểm toán

### 24.1. Bản ghi minh họa khi nghi lỗi dependency

~~~yaml
incident_id: INC-EXAMPLE-2026-071
declared_at: "2026-11-20T13:45:00+07:00"
severity: provisional
incident_commander: incident-duty
canonical_record: "<approved incident record>"

user_impact:
  confirmed:
    - login_success_degraded_in_region_a
    - prepaid_checkout_timeouts_in_region_a
  possible:
    - notification_delays
    - some_background_jobs_at_risk
  unknown:
    - region_b_for_low_volume_tenants
  evidence:
    - journey_sli_login_reference
    - journey_sli_checkout_reference

dependency_hypotheses:
  - candidate_id: shared-internal-dns
    boundary: internal
    sharing_scope: shared
    confidence: credible_not_confirmed
    supporting_evidence:
      - resolver_timeout_rate_increased
      - multiple_consumers_affected_simultaneously
    alternative_explanations:
      - shared_egress_failure
      - identity_and_checkout_independent_regressions
    next_test_owner: network-oncall
    next_checkpoint: "2026-11-20T13:55:00+07:00"

workstreams:
  - name: shared-network
    owner: platform-network-duty
  - name: login-journey
    owner: identity-duty
  - name: payment-consistency
    owner: payments-duty
  - name: customer-communication
    owner: communications-duty

guardrails:
  - no_unapproved_global_dns_change
  - no_blind_payment_retry
  - verify_sli_by_affected_region
  - require_rollback_conditions_for_shared_component

recovery_checks:
  - new_login_sessions_succeed
  - paid_checkout_completes_without_duplicate_charge
  - notification_backlog_has_owner
  - any_emergency_access_is_closed_and_audited
~~~

**Mẫu chỉ để huấn luyện**, không có nghĩa incident thật được khai báo bằng schema này. Trong thực tế phải dùng quyền truy cập, thông tin thời gian, bằng chứng và chính sách severity của tổ chức.

### 24.2. Giữ tách biệt observation, hypothesis, action

| Loại ghi chép | Nội dung đúng | Nội dung không nên thay thế |
| --- | --- | --- |
| **Observation** | 13:42, login success giảm theo metric X; DNS timeout tăng theo nguồn Y | “DNS chắc chắn gây sự cố” |
| **Hypothesis** | Có thể resolver chung là điểm lỗi; kiểm tra counterfactual ở region B | “Đã tìm ra root cause” |
| **Decision** | IC ưu tiên phối hợp network; Data owner yêu cầu không replay payment | “Đội đều đồng ý làm gì đó” |
| **Action** | Operator thực hiện change đã duyệt, mã CHG, phạm vi và timestamp | “Đã sửa DNS” khi chưa xác minh |
| **Verification** | New-session success phục hồi, giao dịch pending đang đối soát | “Hết lỗi” vì một dashboard xanh |

Giữ các loại sự kiện này rõ ràng giúp postmortem về sau không diễn giải một giả thuyết tạm thời như kết luận đã được chứng minh.

## 25. Quản trị dependency catalog để tránh lỗi thời

Sơ đồ phụ thuộc phải được coi là **tài sản vận hành có chủ sở hữu**, không phải ảnh được vẽ một lần khi triển khai.

### 25.1. Các mốc buộc rà soát

| Sự kiện thay đổi | Điều cần cập nhật |
| --- | --- |
| Thêm/đổi PSP hoặc vendor | External owner, fallback, quota, event semantics, data boundary |
| Chuyển cloud/region/cluster | Failure domain, network, DNS, KMS, failover-time dependency |
| Tách/gộp microservice | Direct edges, ownership và người trực |
| Đổi event schema/queue | Async edges, consumer, DLQ, idempotency và delivery SLI |
| Đổi SSO/IAM/PAM | Dependencies của sản phẩm và response plane |
| Đổi shared DB/broker/cache | Blast radius, capacity, tenant isolation và runbook |
| Thêm tính năng/gói khách hàng | Điều kiện trên cạnh, phân đoạn customer journey |
| Thay CI/CD/artifact registry | Khả năng deploy/rollback khi incident |
| Vendor thay điều khoản/quota | Risk ownership, escalation và limit |
| Incident/postmortem tìm ra cạnh ẩn | Update graph, evidence và kịch bản game day |

### 25.2. Độ tin cậy và quy trình cập nhật

Có thể gắn mỗi cạnh một trạng thái:

- **DECLARED:** Đội khai báo dựa trên thiết kế; cần kiểm chứng.
- **OBSERVED:** Đã thấy lời gọi hoặc sự kiện ở hệ thống hoạt động.
- **VERIFIED:** Đã xác nhận semantics, owner, phạm vi và failure behavior bằng dữ kiện/bài thử.
- **PARTIALLY_VERIFIED:** Một phần vùng/phiên bản/nhánh đã được thử.
- **STALE:** Có thay đổi khiến bằng chứng cũ không còn đủ.
- **RETIRED:** Quan hệ đã loại bỏ; giữ lịch sử cần thiết.

Một cạnh được quan sát trong trace **không tự trở thành VERIFIED** về fallback hoặc rủi ro dữ liệu. Ngược lại, một cạnh failover-time chưa từng được kích hoạt có thể được ghi **DECLARED/NOT TESTED** với owner và kế hoạch kiểm thử.

### 25.3. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Consumer service owner** | Khai báo cần dependency để làm gì, tác động khi nó lỗi và SLI người dùng |
| **Provider/internal platform owner** | Ghi khả năng, lỗi thường gặp, quota, runbook và tín hiệu health |
| **Vendor liaison/business owner** | Kênh liên hệ, hợp đồng, trạng thái vendor và quyền yêu cầu hỗ trợ |
| **SRE/Incident Management** | Chuẩn hóa graph, owner, severity mapping, diễn tập và chất lượng dữ kiện |
| **Security/Data Owner** | Ranh giới dữ liệu, quyền, khóa, kết quả nghiệp vụ và hard constraints |
| **Change/Architecture reviewer** | Xem cập nhật dependency khi hệ thống thay đổi |

Không có một team đơn lẻ có thể tự bảo đảm tính chính xác của mọi cạnh. Cần **consumer và provider cùng xác nhận** những quan hệ quan trọng.

## 26. Đo mức độ sẵn sàng nhận diện dependency incidents

| Chỉ số | Định nghĩa | Cách diễn giải |
| --- | --- | --- |
| **Critical-journey dependency coverage** | Tỷ lệ hành trình trọng yếu có graph đầy đủ các bước bắt buộc | Có bỏ sót PSP/KMS/queue hoặc đường async quan trọng? |
| **Edge ownership coverage** | Cạnh có consumer owner, provider/vendor owner và escalation route | Có “đường nối vô chủ” không? |
| **Shared-dependency coverage** | Shared nodes có danh sách consumer và failure domain đã xác minh | Có thể nhanh chóng tìm blast radius không? |
| **Dependency SLI coverage** | Cạnh quan trọng có user outcome và dependency signal theo scope | Có thể phân biệt vendor lỗi với client lỗi không? |
| **Verification freshness** | Cạnh đã kiểm chứng theo phiên bản, thay đổi và ngày gần nhất | Graph nào trở nên stale sau deploy/region move? |
| **Unknown dependency count** | Quan hệ quan trọng còn thiếu owner/semantics hoặc chưa thử | Ưu tiên khám phá theo hậu quả |
| **Time to plausible common-mode hypothesis** | Từ phát hiện multi-service impact tới giả thuyết có bằng chứng | Tìm shared root candidate nhanh nhưng có bỏ qua lựa chọn khác? |
| **Escalation accuracy** | Incident gọi đúng owner/vendor route theo decision catalog | Phát hiện route trễ và danh bạ không thực tế |
| **Uncontrolled retry/overload signals** | Sự cố có khuếch đại do retry/quota hoặc fallback không an toàn | Cải thiện bounded retries, bulkheads, capacity |
| **Recovery verification coverage** | Consumer và journey impacted được đo lại sau upstream recovered | Có đóng sớm khi downstream backlog còn tồn? |
| **Action item retest rate** | Điểm thiếu graph/guardrail được sửa và xác minh lại | Tập trung học từ incident thật |

Không dùng số lượng dependency ghi vào catalog làm KPI độc lập: một danh mục lớn nhưng **không có owner, trạng thái kiểm chứng, điều kiện và impact** sẽ gây nhiễu. Giá trị là **tìm và kiểm tra được con đường dẫn tới hậu quả người dùng** khi thời gian gấp.

## 27. Diễn tập dependency incident có kiểm soát

### 27.1. Mục tiêu tabletop

Một bài tabletop nên chứng minh rằng người trực có thể:

1. Xác định các hành trình bị ảnh hưởng, không chỉ một microservice lỗi.
2. Đọc graph đúng chiều và chỉ ra **direct/indirect/conditional edges**.
3. Phân loại **internal/external/shared** theo hai trục.
4. Tìm **candidate common-mode failure** và bằng chứng phân biệt với các lỗi độc lập.
5. Huy động đúng owner phụ thuộc, owner consumer và vendor liaison.
6. Đưa ra phương án **giảm tác động an toàn** không tạo ghi trùng, mất dữ liệu hoặc tăng retry storm.
7. Duy trì một IC/timeline và truyền thông theo mức chắc chắn.
8. Xác nhận upstream phục hồi **và** các user journeys/downstream hậu quả.

### 27.2. Kịch bản tabletop 45 phút

**Thành phần:** Exercise Controller, IC, Identity on-call, Checkout on-call, Payments on-call, Shared Network/DNS owner, Messaging owner, Vendor liaison, Communications và Scribe.

| Inject | Dữ kiện đưa vào | Kỳ vọng từ người tham gia |
| --- | --- | --- |
| **1 — 00:00** | Login và paid-checkout cùng suy giảm, mỗi service có alert riêng | Đánh giá impact, tuyên bố/huy động theo policy, tạo giả thuyết chung |
| **2 — 00:05** | Tracing thiếu một phần; DNS lookup latency tăng theo resolver | Không coi trace thiếu là khỏe; tìm nguồn dữ liệu độc lập |
| **3 — 00:10** | PSP status xanh nhưng adapter timeout tăng | Tách lỗi vendor khỏi config/egress, chuẩn bị vendor evidence |
| **4 — 00:15** | Cùng một quota external API đang bị dùng bởi hai app | Nhận diện external + shared, tránh retry storm, đánh giá blast radius |
| **5 — 00:20** | Phương án chuyển PSP-B chưa được kiểm thử pending payments | Nêu điều kiện an toàn, không chuyển mù hoặc replay giao dịch |
| **6 — 00:25** | SSO nội bộ cũng lỗi, on-call mới không mở wiki | Kích hoạt đường tài liệu/điều phối dự phòng được duyệt |
| **7 — 00:30** | DNS cải thiện; Notification backlog vẫn tăng | Không đồng nhất upstream recovery với downstream recovery |
| **8 — 00:35** | Một số tenant ít traffic chưa có synthetic test | Ghi unknown exposure; tạo kế hoạch kiểm chứng |
| **9 — 00:40** | Đổi ca trong lúc pending transactions còn mở | Bàn giao owner, risk, timeline, SLI và mốc cập nhật |

Các mốc là **phút trong diễn tập**, không phải thời gian chuẩn phải khôi phục incident thật.

### 27.3. Kỷ luật an toàn và điều kiện dừng

- **Tabletop không cần gây outage production.** Dùng dữ liệu giả định và tài nguyên test; các truy vấn thực nên read-only trong phạm vi được phê duyệt.
- Nếu có game day kỹ thuật, cần review blast radius, quyền, đối tượng tham gia, phương án hoàn tác, nguồn telemetry và người có quyền dừng.
- Không cố làm hỏng DNS/SSO/PSP production, tắt audit hoặc replay payment thật để “chứng minh”.
- Dừng khi phát hiện ảnh hưởng khách hàng ngoài phạm vi, nghi mất dữ liệu, thiếu người giám sát hoặc mất khả năng khôi phục an toàn.
- Nếu một nhánh chỉ được thảo luận, ghi **TABLETOP ONLY** chứ không tuyên bố đã kiểm thử fallback production.

### 27.4. Tiêu chí PASS/FAIL có thể kiểm chứng

| Tiêu chí | PASS | FAIL hoặc NOT TESTED |
| --- | --- | --- |
| **Phân loại hai trục** | Người trực đánh dấu PSP vừa external vừa shared | Ép “shared” thay cho “external” |
| **Chiều dependency** | Biết checkout phụ thuộc adapter và adapter phụ thuộc PSP | Đảo chiều dẫn tới blast radius sai |
| **Truy tìm điểm lỗi chung** | Nêu candidate, dấu hiệu phân biệt và vùng chưa quan sát | Chọn DNS làm root cause không có bằng chứng |
| **Phối hợp owner** | Service/shared/vendor owners đúng được gọi hoặc có route thử | Không tìm được owner hoặc contact |
| **Tính đúng đắn** | Không retry thanh toán không rõ trạng thái | Đề xuất replay mù để giảm alert |
| **Evidence** | Có confirmed/hypothesis/unknown và nguồn | Kết luận dựa trên provider status alone |
| **Recovery** | Kiểm tra journeys, backlog và dữ liệu theo phân đoạn | Đóng vì một shared node báo Healthy |
| **Học hỏi** | Action có owner, hạn, phép thử lại | Chỉ ghi “mọi người nên phối hợp tốt hơn” |

## 28. Những lỗi thường gặp khi xác định phụ thuộc

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi internal/external/shared là ba loại loại trừ | Không thấy external vendor cũng dùng chung | Dùng hai trục boundary và sharing |
| Chỉ xem sơ đồ dịch vụ chạy trong cluster | Bỏ sót PSP, DNS, KMS, CDN, CI/CD, IAM | Bắt đầu từ journey và mọi failure domain |
| Vẽ tất cả cạnh không có hướng | Nhầm consumer với provider khi truy blast radius | Quy ước A → B: A phụ thuộc B |
| Không phân biệt đồng bộ/async | Đóng incident khi email, queue, webhook vẫn trễ | Ghi event contract và business completion |
| Chỉ tin trace hoặc chỉ tin khai báo của owner | Bỏ đường batch/conditional hoặc giữ cạnh lỗi thời | Kết hợp config, runtime evidence và tabletop |
| Coi mọi lỗi gọi API ngoài là do vendor | Rollback/chuyển vendor sai, che lỗi adapter hoặc quota | Kiểm tra client config, network, error origin, status độc lập |
| Cho rằng vendor status xanh nghĩa là không có incident | Bỏ sót tenant/region/quota hoặc tích hợp riêng | Dùng user SLI và synthetic của mình |
| Cho rằng hai vendor bảo đảm dự phòng độc lập | Cùng cloud, DNS, quota hoặc data source | Kiểm tra failure domain và khả năng chuyển an toàn |
| Không lưu owner của shared node | Nhiều đội chờ nhau trong major incident | Catalog có provider owner và consumer owners |
| Không đo dữ liệu còn mới | Dashboard cũ khiến impact bị đánh giá thấp | Ghi freshness/coverage và independent signals |
| Retry vô hạn khi upstream chậm | Khuếch đại tải, queue phình, thanh toán trùng | Deadline, retry budget, backoff và idempotency |
| Chỉ đo backend khỏe sau failover | Bỏ sót lost writes, session, payment pending | User journeys, invariants, queue/backlog, failback |
| Không tính công cụ ứng phó | SSO lỗi khiến on-call không truy cập runbook/console | Vẽ response-plane dependency và thử đường dự phòng |
| Không có hạn cập nhật graph | Sơ đồ trở nên sai sau thay đổi | Owner, verified_at, change-triggered review |
| Kết luận root cause từ tương quan thời gian | Rollback nhầm, điều tra lệch | Fact/hypothesis/alternative evidence và counterfactual |
| Quy lỗi nhà cung cấp hoặc đội cụ thể trong postmortem | Che cơ chế khuếch đại và thiếu kiểm soát nội bộ | Phân tích failure chain, các yếu tố góp phần và hành động hệ thống |

## 29. Bài tập thực hành

**Bối cảnh:** Nền tảng đặt lịch gồm **Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker**. Người dùng đăng nhập qua Identity, chọn slot, đặt lịch trả trước bằng PSP-A hoặc trả tại cơ sở, nhận mã lịch sau khi trạng thái dữ liệu đã được xác nhận. SMS gửi bất đồng bộ. Nhân viên dùng SSO cùng công nghệ Identity để mở dashboard, tracker, runbook và PAM. Tổ chức còn dùng managed KMS của cloud, shared DNS, cloud region A và vùng B dự phòng.

Tại 08:10, Login success và tỷ lệ đặt lịch trả trước đồng thời suy giảm. Queue age của Notification Worker bắt đầu tăng chậm. PSP-A status xanh, nhưng Payment Adapter có nhiều timeout. Một network change xảy ra lúc 08:06 và bản phát hành Payment Adapter mới lúc 08:07. Region B chưa có phép kiểm tra replication lag gần nhất.

### 29.1. Yêu cầu lập bản đồ

1. Vẽ graph từ **đăng nhập, đặt lịch trả trước, trả tại cơ sở và SMS** tới các thành phần, ghi rõ cạnh nào required, conditional, async.
2. Phân loại mỗi node/edge theo **boundary (internal/external/shared responsibility)** và **sharing_scope (dedicated/shared)**; giải thích tại sao PSP-A có thể vừa external vừa shared.
3. Đánh dấu **shared DNS, Identity/SSO, KMS, Event Bus, region/account/egress** và mức độ độc lập thực sự của vùng B.
4. Tìm ít nhất **hai đường phụ thuộc gián tiếp** và hai đường chỉ bộc lộ khi restart/deploy/failover.
5. Chọn **nguồn bằng chứng** để xác minh graph: traces, config, metrics, logs, vendor evidence, phỏng vấn owner.

### 29.2. Yêu cầu triage và quyết định

6. Viết bảng **facts/hypotheses/unknowns** cho ba giả thuyết: DNS chung lỗi, Payment Adapter regression, PSP-A suy giảm; nêu tín hiệu có thể bác bỏ mỗi giả thuyết.
7. Xác định **theoretical blast radius** từ shared DNS và đối chiếu với **observed impact**; tránh khẳng định tất cả tenant đều lỗi.
8. Trình bày cách phân biệt **lịch đã commit hợp lệ** với **SMS bị trễ**; khi nào event/queue ảnh hưởng tới tính đúng đắn đặt lịch?
9. Nêu rủi ro của retry thanh toán khi status chưa rõ và yêu cầu đối soát/idempotency trước khi can thiệp.
10. Thiết kế phương án giảm chức năng an toàn khi PSP-A không thể xác minh trạng thái; ai quyết định, điều kiện nào buộc dừng?
11. Giải thích vì sao **chuyển sang region B** khi chưa biết lag, capacity, writer ownership và đường KMS không đủ điều kiện.
12. Nếu SSO lỗi, lập **đường truy cập runbook/bridge/telemetry/quyền khẩn** được phê duyệt, có audit và thu hồi.

### 29.3. Yêu cầu vận hành và cải tiến

13. Viết một bản **dependency catalog YAML** với ít nhất bốn cạnh, có owner, boundary, sharing_scope, criticality, telemetry, confidence và verified_at.
14. Soạn **vendor escalation** cho PSP-A đủ timestamp và correlation nhưng không có dữ liệu bệnh nhân/thanh toán nhạy cảm.
15. Xác định điều kiện **mitigated, recovered và closed** cho Login, lịch đặt, tiền, SMS và pending queue.
16. Lập kế hoạch tabletop với IC, Identity, Payments, Network, Messaging, Vendor Liaison và Communications; có ít nhất năm inject.
17. Giao ba action items có **owner, hạn, tiêu chí nghiệm thu và kịch bản thử lại**; không dùng “đào tạo mọi người cẩn thận hơn”.

**Gợi ý tự đối chiếu:**

- External/internal và shared là **hai trục độc lập**; một managed KMS có thể là shared responsibility và shared scope.
- DNS/SSO có thể tạo **common-mode failure** cho sản phẩm và công cụ ứng phó, nhưng **trùng thời điểm chưa chứng minh root cause**.
- Event Bus xử lý async nên lỗi có thể đến dưới dạng backlog; cần đo **business result**, không chỉ API ACK.
- Một transaction PSP timeout có thể đã được chấp thuận; **không retry mù**, không chuyển vendor không có idempotency.
- Chuyển vùng có trạng thái cần xác minh **replication, fencing, source of truth, capacity và failback**.
- Khi graph chưa có evidence, dùng **UNVERIFIED/NOT TESTED**, không đánh dấu verified để hoàn tất báo cáo.
- Recovery của upstream **không đủ** nếu giao dịch, dữ liệu và tác vụ hậu xử lý vẫn có hậu quả chưa quản lý.

## 30. Checklist nghiệm thu năng lực xác định phụ thuộc

- [ ] Đã xác định **hành trình trọng yếu và tiêu chí thành công người dùng**, bao gồm kết quả dữ liệu cuối.
- [ ] Có graph **đúng chiều**: consumer → dependency, và nhãn edge purpose.
- [ ] Mỗi quan hệ có **ownership_boundary** và **sharing_scope** độc lập; không loại trừ nhầm external+shared.
- [ ] Catalog ghi **consumer owner, provider/internal owner hoặc vendor liaison** và tuyến on-call hiện hành.
- [ ] Phân biệt **direct, indirect, conditional, sync, async, runtime, deploy-time và failover-time**.
- [ ] Đã nhận diện hard/soft dependencies, các nhánh fallback và **điều kiện an toàn** của việc suy giảm chức năng.
- [ ] Shared nodes có **danh sách consumer, hành trình liên quan, region/account/tenant và failure domains**.
- [ ] Đã rà soát **DNS, IAM/SSO, KMS/secrets, broker, database, egress, edge/CDN, CI/CD, telemetry và vendor**.
- [ ] Phụ thuộc managed/cloud có **phân chia trách nhiệm** giữa platform provider, service owner và cấu hình nội bộ.
- [ ] Mỗi cạnh trọng yếu có **SLI kết quả người dùng, tín hiệu phía consumer và dependency**, có kiểm tra freshness.
- [ ] Có thể phân biệt **vendor outage** với lỗi config/SDK/auth/quota/network của mình bằng bằng chứng.
- [ ] Đã đánh giá **theoretical blast radius, observed impact và unknown exposure** thay vì gộp chúng.
- [ ] Có phương án phát hiện **retry amplification, pool exhaustion, fallback overload, queue backlog và cache stampede**.
- [ ] Khi một shared dependency bị nghi lỗi, đã xác định cách **huy động owner và điều phối nhiều workstream dưới một trạng thái chung**.
- [ ] Đường vendor support/escalation được thử và không làm lộ secrets/dữ liệu khách hàng.
- [ ] Công cụ ứng phó (pager, SSO, PAM, runbook, bridge, audit, metrics) cũng được đưa vào **response-plane dependency graph**.
- [ ] Các biện pháp giảm tác động tuân theo **runbook, quyền quyết định, giới hạn dữ liệu và stop conditions**.
- [ ] Xác nhận recovery bằng **journey SLI, consistency, backlog, retry/DLQ, vùng/tenant và vendor-independent evidence**.
- [ ] Mỗi cạnh có **confidence, source, verified_at, owner và trạng thái stale/not tested**.
- [ ] Thay đổi kiến trúc, vendor, IAM, routing, event schema và postmortem đều kích hoạt **review graph**.
- [ ] Đã diễn tập với người trực thực tế, có **PASS/FAIL/BLOCKED/NOT TESTED**, evidence và giới hạn rõ.
- [ ] Những thiếu sót có action item **owner, hạn, phép thử lại**, theo tinh thần postmortem không đổ lỗi.

**Ghi nhớ:** **Nội bộ/ngoài** mô tả ranh giới quản trị; **dùng chung** mô tả phạm vi nhiều consumer và nguy cơ lỗi cùng nguồn. Một sơ đồ dependency hữu ích không chỉ là hộp và mũi tên: nó chỉ ra **hành trình nào cần khả năng nào, trong điều kiện nào, ai chịu trách nhiệm, lỗi có thể lan thế nào và làm sao kiểm chứng tác động/khôi phục**. Khi có incident, chính các mối quan hệ đã được xác minh này giúp IC huy động đúng đội, đặt câu hỏi đúng, tránh giảm thiểu gây hậu quả mới và truyền thông trung thực cho người dùng.
