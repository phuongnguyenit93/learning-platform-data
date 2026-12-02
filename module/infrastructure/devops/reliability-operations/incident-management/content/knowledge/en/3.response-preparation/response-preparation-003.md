# Chuẩn bị sơ đồ kiến trúc và bản đồ phụ thuộc có thể tra cứu

> **Chương:** Chuẩn bị ứng phó  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

Lúc 02:10, hệ thống giám sát phát cảnh báo tỷ lệ đăng nhập thất bại tăng mạnh. Người trực thấy hàng chục dịch vụ trên dashboard, nhưng không biết ứng dụng đăng nhập dùng identity provider nào, phụ thuộc DNS ở vùng nào hoặc nhóm nào sở hữu lớp gateway. Nếu phải tìm sơ đồ trong cuộc trò chuyện cũ, mở file thiết kế đã lỗi thời rồi gọi từng người để hỏi kiến trúc, thời gian điều tra sẽ bị tiêu hao trước khi có hành động giảm thiểu.

Một sơ đồ kiến trúc chỉ hữu ích trong ứng phó sự cố khi người xử lý **tìm được nhanh, đọc đúng, kiểm chứng được độ mới và chuyển từ một thành phần sang owner, tín hiệu, runbook và các phụ thuộc liên quan**. Bài học này tập trung vào cách **chuẩn bị, công bố, liên kết và duy trì** các bản đồ kiến trúc/phụ thuộc có thể tra cứu dưới áp lực incident.

Sau bài học, người học có thể:

1. Chọn loại sơ đồ và mức chi tiết phù hợp với câu hỏi điều tra, thay vì vẽ một hình bao quát nhưng khó sử dụng.
2. Thiết kế ký hiệu, chiều mũi tên, định danh và metadata thống nhất để đọc quan hệ phụ thuộc không mơ hồ.
3. Xây dựng bản đồ liên kết dịch vụ, hạ tầng, dữ liệu, luồng bất đồng bộ, bên thứ ba và owner vận hành.
4. Tổ chức nguồn lưu trữ, đường dẫn từ cảnh báo/runbook, tìm kiếm và phân quyền để truy cập được trong tình huống khẩn.
5. Đối chiếu sơ đồ với cấu hình, telemetry và thay đổi triển khai; quản lý phiên bản, độ tin cậy và dấu hiệu lỗi thời.
6. Dùng bản đồ để ước lượng phạm vi ảnh hưởng, phân công trong Incident Command và kiểm chứng khôi phục.

## 1. Sơ đồ sẵn sàng ứng phó khác sơ đồ dùng để trình bày như thế nào?

Một hình kiến trúc đẹp có thể phù hợp buổi giới thiệu hệ thống nhưng thất bại khi cần trả lời “ai đang dùng database này?”, “lỗi certificate gây ảnh hưởng cho luồng nào?” hoặc “nếu tắt tính năng này thì có phá giao dịch không?”.

Sơ đồ sẵn sàng ứng phó cần phục vụ **các thao tác cụ thể**:

| Câu hỏi khi có sự cố | Sơ đồ/dữ liệu cần có | Hành động được hỗ trợ |
| --- | --- | --- |
| Ảnh hưởng nằm ở đâu? | Ranh giới sản phẩm, hành trình, vùng triển khai và các dịch vụ | Ước lượng phạm vi người dùng, ưu tiên xác minh |
| Một cảnh báo tương ứng với thành phần nào? | Mã dịch vụ ổn định, alias của workload và môi trường | Tìm hồ sơ dịch vụ, dashboard, log, trace |
| Dịch vụ đang phụ thuộc vào gì? | Cạnh gọi đồng bộ, queue, data store, hạ tầng, vendor | Lập giả thuyết và thu hẹp hướng điều tra |
| Nếu một phụ thuộc hỏng, ai bị ảnh hưởng? | Quan hệ upstream và downstream, nhánh tùy chọn/bắt buộc | Tìm blast radius và chủ động cảnh báo các đội |
| Ai được gọi để xử lý? | Nhóm sở hữu, tuyến trực, người dự phòng, kênh leo thang | Giao việc đúng đội; IC phối hợp khi lỗi liên đội |
| Khôi phục bằng cách nào? | Runbook và các điểm kiểm tra end-to-end liên quan | Lựa chọn giảm thiểu an toàn, xác nhận dịch vụ trở lại |
| Sơ đồ có còn đúng không? | Nguồn chứng cứ, ngày kiểm chứng, commit/phiên bản, trạng thái | Biết đâu là dữ liệu tin cậy và đâu là giả thuyết |

**Đầu ra mong muốn không chỉ là một ảnh PNG.** Cần có sơ đồ có thể đọc, các nút/cạnh có thể tra cứu và liên kết điều hướng, metadata thể hiện độ tin cậy, cùng quy trình cập nhật. Hình ảnh là giao diện để hiểu quan hệ; dữ liệu có cấu trúc và đường dẫn là cơ sở để tìm kiếm và tự động hóa.

## 2. Chọn góc nhìn trước khi vẽ

Không có một sơ đồ duy nhất trả lời tốt mọi câu hỏi. Dùng nhiều góc nhìn có điểm nối bằng **mã định danh ổn định**.

| Góc nhìn | Phạm vi | Người dùng chính | Câu hỏi nên trả lời |
| --- | --- | --- | --- |
| **System context** | Người dùng, hệ thống chính, đối tác bên ngoài | IC, product, truyền thông | Hệ thống này phục vụ ai, phụ thuộc tổ chức nào? |
| **Service/container** | Dịch vụ, API, worker, queue, data store | On-call, developer, SRE | Dữ liệu/yêu cầu đi qua những dịch vụ nào? |
| **Deployment/topology** | Region, AZ, cluster, namespace, load balancer, network | SRE, platform, network | Lỗi vùng hoặc thành phần dùng chung ảnh hưởng tới đâu? |
| **Data/event flow** | Sự kiện, kho dữ liệu, producer/consumer, xử lý nền | Đội dữ liệu, vận hành ứng dụng | Dữ liệu đi đâu, backlog ở đâu, có nguy cơ mất/trùng không? |
| **Dependency/ownership map** | Cạnh phụ thuộc có owner, chỉ số sức khỏe và runbook | Người trực, IC | Gọi ai, xem gì trước, chuyển nhánh điều tra thế nào? |
| **Request/incident sequence** | Thứ tự thao tác trong một luồng cụ thể | Người điều tra | Lời gọi nào thất bại và trạng thái giao dịch ra sao? |

Góc nhìn **system context, container, component, deployment** gợi nhớ cách chia tầng của mô hình C4. Có thể dùng cách tổ chức này mà không buộc toàn bộ tổ chức chuyển sang một công cụ vẽ cụ thể. Quan trọng là **mục tiêu và ranh giới mỗi hình** được ghi rõ.

### 2.1. Chọn mức độ chi tiết theo người đọc

- **IC hoặc người đánh giá ảnh hưởng:** Cần góc nhìn tổng thể gồm các dịch vụ bị ảnh hưởng, hành trình bị chặn và nhóm có trách nhiệm; ít lợi ích từ tên từng pod.
- **Người trực dịch vụ:** Cần sơ đồ của dịch vụ đó, các phụ thuộc quan trọng, phương thức kết nối, dấu hiệu suy giảm, link dashboard/runbook.
- **Người phụ trách nền tảng:** Cần quan hệ namespace–cluster–zone, mạng, DNS, secret, storage, IAM và cơ chế failover.
- **Người điều tra tính đúng đắn dữ liệu:** Cần producer, event bus, consumer, trạng thái commit, replay, DLQ, thứ tự sự kiện và đối soát.

Không đưa mọi node vào một bức vẽ duy nhất. Chia thành **tổng quan một trang và các bản đồ chi tiết có liên kết đi sâu**. Giữ ranh giới rõ để tránh cùng một hình bị diễn giải khác nhau.

### 2.2. Khác nhau giữa sơ đồ tĩnh và topology thời gian thực

**Sơ đồ kiến trúc có chủ đích** mô tả thiết kế và mối quan hệ đã được review. **Topology quan sát được** thu thập từ hệ thống chạy thực tế qua service discovery, trace, metric hoặc cấu hình hạ tầng. Chúng bổ sung nhau:

- Sơ đồ tĩnh chỉ ra đường đi **được dự kiến**, kể cả phương án failover hiếm khi kích hoạt.
- Topology runtime cho biết các cạnh **đã quan sát thấy** trong một khoảng thời gian, có ích phát hiện drift.
- Runtime graph có thể thiếu cạnh vì sampling, không có traffic, code path hiếm, chặn từ DNS, queue bất đồng bộ hoặc phụ thuộc lúc startup.
- Sơ đồ tĩnh có thể lỗi thời sau deploy, thay đổi feature flag hoặc chuyển vùng.

Khi có mâu thuẫn, **ghi nhận sai lệch cần điều tra**; không tự tuyên bố một bên luôn đúng. Với trạng thái service thời gian thực, hiển thị rõ thời điểm dữ liệu; “không thấy lỗi” cũng không đồng nghĩa phụ thuộc khỏe hoặc hành trình thành công.

## 3. Quy ước để người khác đọc đúng bản đồ

### 3.1. Gắn định danh ổn định cho nút

Mỗi dịch vụ nên có **service_id** thống nhất giữa catalog, cảnh báo, trace, log, dashboard, tài liệu và ticket, ví dụ **checkout-api**. Nút kỹ thuật có thể có thêm:

| Thuộc tính nút | Ví dụ minh họa | Mục đích |
| --- | --- | --- |
| **id** | checkout-api | Tra cứu, tránh trùng tên hiển thị |
| **kind** | service / database / queue / provider / gateway | Biết đang nhìn đối tượng nào |
| **environment** | production | Tránh điều tra nhầm môi trường |
| **region / zone** | ap-southeast-1 / AZ cụ thể | Kiểm tra phạm vi sự cố vùng |
| **owner_team** | commerce-reliability | Xác định nhóm chịu trách nhiệm |
| **oncall_route** | commerce/checkout-primary | Dẫn đến lịch trực hiện tại |
| **observability** | dashboard, log, trace | Có chỗ xác minh giả thuyết |
| **runbook** | tài liệu điều tra/rollback | Đi từ nhận biết sang hành động |
| **lifecycle** | active / deprecated / retired | Không điều tra nhầm hệ thống đã dừng |
| **verified_at** | Ngày và thời điểm đã kiểm chứng | Cảnh báo thông tin có thể lỗi thời |

Mã của node có thể không trùng với tên workload hoặc tên repository. Ghi alias/selector để tra từ một alert chứa Kubernetes deployment sang đúng service_id. **Không dùng tên pod thay cho mã dịch vụ**: pod có thể đổi sau mỗi lần rollout.

### 3.2. Đặt quy tắc rõ ràng cho chiều mũi tên

Với **quan hệ phụ thuộc**, quy ước thống nhất là:

> **A → B** nghĩa là **A cần hoặc sử dụng B**; nếu B suy giảm, A có nguy cơ bị ảnh hưởng.

Ví dụ **checkout-api → payment-adapter** nghĩa là Checkout phụ thuộc Payment Adapter. Nếu Payment Adapter hỏng, để tìm bên bị ảnh hưởng cần đi **ngược chiều mũi tên** tới các bên sử dụng nó.

Đồ thị **luồng dữ liệu** đôi khi dùng mũi tên theo hướng dữ liệu chảy, chẳng hạn producer → event bus → consumer; chiều này có thể khác quy ước phụ thuộc ở trên. Không nên trộn hai ý nghĩa vào cùng một loại mũi tên mà không ghi chú. Chọn một trong hai cách:

1. Tách hình **dependency graph** và **data-flow graph**, ghi quy ước ở đầu mỗi hình.
2. Gắn nhãn loại cạnh như **calls**, **publishes-to**, **consumes-from**, **reads**, **writes**, **managed-by** và thêm phần chú giải.

Một cạnh “Service A liên hệ Service B” nhưng không có chiều hoặc loại quan hệ rất khó dùng khi khoanh vùng sự cố. Đồng thời, **quan hệ gọi** không chứng minh rằng B là bước bắt buộc; cần metadata **required / optional / conditional** theo hành trình tương ứng.

### 3.3. Ghi metadata có giá trị trong incident cho từng cạnh

| Thuộc tính cạnh | Ý nghĩa và ví dụ |
| --- | --- |
| **source, target** | consumer và provider theo quy ước dependency; ví dụ checkout-api → inventory |
| **relation** | calls, reads-from, writes-to, consumes-from, uses-dns, depends-on |
| **mode** | sync, async, batch, startup-only, failover-only |
| **criticality_for_journey** | Bắt buộc/tùy chọn/có điều kiện với luồng cụ thể |
| **failure_mode** | Timeout, 5xx, lag, dữ liệu cũ, mất quyền, không khởi động được |
| **timeout / retry / fallback** | Cơ chế ứng dụng thực sự làm khi phụ thuộc lỗi; có giới hạn an toàn |
| **owner / escalation** | Bên được gọi khi cạnh trở thành nghi vấn |
| **evidence** | Trace, deployment config, queue subscription, tài liệu đã kiểm chứng |
| **last_verified** | Ngày xác nhận; có thể ghi phiên bản triển khai hoặc vùng áp dụng |

Không cần in tất cả metadata lên nét vẽ. Để hình **dễ đọc**, chỉ hiển thị nhãn loại cạnh và cảnh báo quan trọng; cho phép mở chi tiết hoặc link đến bảng dữ liệu cạnh.

### 3.4. Ký hiệu và chú giải thống nhất

Chẳng hạn, dùng đường **liền** cho quan hệ đồng bộ, đường **đứt** cho quan hệ bất đồng bộ, khung ghi **external** cho vendor và nhóm theo **vùng triển khai**. Đây là quy ước nội bộ minh họa, không phải tiêu chuẩn bắt buộc. Cần một legend nhìn thấy ngay trên tài liệu; không dựa vào màu sắc duy nhất vì người dùng có thể xem bản in đen trắng hoặc gặp vấn đề phân biệt màu.

Tên hiển thị nên ngắn nhưng có mã để tìm kiếm. Gắn trạng thái **đã xác minh / phỏng đoán / đang thay đổi** bằng chú thích chữ và thời điểm, đặc biệt với sơ đồ lấy từ telemetry thời gian thực.

## 4. Ví dụ sơ đồ kiến trúc phục vụ điều tra

Hệ thống giả định gồm Web, API Gateway, Checkout API, Identity, Inventory, Payment Adapter, Order Database và các thành phần xử lý đơn bất đồng bộ.

~~~mermaid
flowchart LR
    USER["Khách mua hàng"] --> WEB["Web / Mobile"]
    WEB --> EDGE["API Gateway"]

    subgraph CORE["Vùng ứng dụng"]
        CHECKOUT["Checkout API"]
        ID["Identity"]
        INVENTORY["Inventory"]
        PAYMENT["Payment Adapter"]
        DB[("Order Database")]
        BUS[("Order Event Bus")]
        WORKER["Notification Worker"]
    end

    EDGE --> CHECKOUT
    CHECKOUT -->|"calls: sync"| ID
    CHECKOUT -->|"calls: sync"| INVENTORY
    CHECKOUT -->|"calls: sync"| PAYMENT
    CHECKOUT -->|"writes"| DB
    CHECKOUT -.->|"publishes: async"| BUS
    WORKER -.->|"consumes: async"| BUS

    PAYMENT -->|"calls: external"| PSP["Payment Provider"]
    WORKER -->|"calls: external"| EMAIL["Email Provider"]
~~~

**Cách đọc có trách nhiệm:**

- Đường **User → Web → Gateway → Checkout** là luồng truy cập của người dùng; các mũi tên từ Checkout sang những dịch vụ khác biểu diễn lời gọi/phụ thuộc.
- Đường **Checkout → Event Bus** và **Notification Worker → Event Bus** là các quan hệ producer/consumer với bus; nét đứt ở đây chỉ tính bất đồng bộ, **không** có nghĩa bus bắt buộc để trả lời thành công cho người mua.
- Mỗi cạnh có thể là bắt buộc hoặc tùy chọn ở một nhánh nghiệp vụ. Ví dụ guest checkout có thể có quy tắc xác thực khác checkout của người dùng đã đăng nhập.
- Để xác định **blast radius** khi Identity lỗi, không chỉ đọc mũi tên từ Checkout sang Identity; cần tra **tất cả upstream của Identity**, các hành trình dùng chúng và vùng/tenant bị ảnh hưởng.
- Đây là **hình khái niệm**, chưa thể suy ra thông số timeout, isolation hay phương án rollback. Chúng phải được mô tả ở bản đồ chi tiết/runbook.

### 4.1. Một bản đồ triển khai giúp xử lý lỗi theo vùng

~~~mermaid
flowchart TB
    DNS["DNS / Traffic Routing"]
    subgraph REGION_A["Region A"]
        LBA["Load Balancer A"]
        APPA["Checkout A"]
        DBA[("Order DB Primary")]
        LBA --> APPA
        APPA --> DBA
    end
    subgraph REGION_B["Region B"]
        LBB["Load Balancer B"]
        APPB["Checkout B"]
        DBB[("Order DB Replica")]
        LBB --> APPB
        APPB --> DBB
    end
    DNS --> LBA
    DNS --> LBB
    DBA -. "Replication" .-> DBB
~~~

Sơ đồ thứ hai **chỉ là tình huống minh họa**, không khẳng định Region B có thể tiếp nhận ghi ngay khi Region A hỏng. Trong thực tế phải nêu rõ primary/replica, độ trễ sao chép, quyền ghi, cơ chế promote, ràng buộc consistency, kiểm thử failover và người phê duyệt. Một mũi tên replication **không phải bằng chứng đã có chiến lược đa vùng an toàn**.

### 4.2. Trường hợp cần sequence diagram

Đối với sự cố “đã trừ tiền nhưng không có mã đơn”, đồ thị tĩnh chưa đủ. Dùng sequence diagram để làm rõ thứ tự tương tác:

~~~mermaid
sequenceDiagram
    participant U as Người mua
    participant C as Checkout
    participant P as Payment Adapter
    participant D as Order Database
    U->>C: Tạo đơn trả trước
    C->>P: Authorize (idempotency key)
    P-->>C: Thành công
    C->>D: Lưu đơn và trạng thái thanh toán
    alt Commit thành công
        D-->>C: Đã lưu
        C-->>U: Mã đơn
    else Commit thất bại hoặc kết quả không rõ
        D--xC: Lỗi / timeout
        Note over C,P: Đối soát trạng thái trước khi retry
        C-->>U: Chưa thể xác nhận kết quả
    end
~~~

Các tên bước là **mô hình diễn giải**, không phải thuật toán giao dịch hoàn chỉnh. Sequence cần liên kết tới runbook đối soát; **không retry thanh toán mù quáng** khi trạng thái chưa rõ vì có thể tạo giao dịch trùng.

## 5. Những phụ thuộc dễ bị bỏ sót

Sơ đồ chỉ gồm các lời gọi HTTP thường chưa đủ để điều tra một incident lớn. Cần xem ít nhất các nhóm sau:

| Phụ thuộc | Triệu chứng có thể gây ra | Cách đưa vào bản đồ |
| --- | --- | --- |
| **DNS / certificate / TLS** | Lỗi kết nối theo vùng/thiết bị, không thể cấp/đổi chứng chỉ | Nút nền tảng dùng chung, phạm vi domain và owner |
| **Identity, IAM, secrets** | Không xác thực được hoặc workload mới khởi động thất bại | Đánh dấu phụ thuộc runtime và startup riêng |
| **Database, cache, storage** | Ghi lỗi, stale read, mất tính nhất quán, pool cạn | Loại thao tác read/write, primary/replica, shard/region |
| **Message broker, queue, scheduler** | 202 Accepted nhưng tác vụ hoàn tất muộn hoặc mất | Producer/consumer, backlog, queue age, DLQ, lịch chạy |
| **Gateway, load balancer, network, NAT** | 5xx/timeout từ nhiều dịch vụ cùng lúc | Topology vùng, routing và các nhóm dùng chung |
| **Cloud control plane / CI/CD** | Deploy, autoscale, tạo node hoặc rollback thất bại | Phụ thuộc chỉ kích hoạt khi thay đổi hay khôi phục |
| **Feature flags / config service** | Phân nhánh traffic theo đối tượng, thay đổi không cần deploy | Vùng và đối tượng áp dụng, chủ sở hữu cấu hình |
| **Nhà cung cấp bên thứ ba** | Lỗi thanh toán, email, SMS, chống gian lận, SSO | Hợp đồng hỗ trợ, endpoint và liên hệ nội bộ |
| **Thành phần vận hành con người** | Không ai có quyền rollback, thiếu người xác nhận thay đổi | Owner, quyền quyết định, tuyến trực và leo thang |

Đặc biệt phân biệt **phụ thuộc khi xử lý request** với **phụ thuộc chỉ xuất hiện khi khởi tạo, thay đổi cấu hình, deploy hoặc failover**. Một dịch vụ vẫn phục vụ traffic dù hệ thống quản lý secret tạm thời lỗi, nhưng có thể không scale được sau khi instance cũ bị thay. Nếu chỉ quan sát luồng hiện tại, cạnh phụ thuộc này dễ bị bỏ qua.

### 5.1. Theo dõi phụ thuộc có điều kiện

Không phải nhánh nào cũng chạy cho tất cả người dùng: payment provider có thể khác theo quốc gia, bản phát hành canary có thể gọi API mới, hoặc feature flag chỉ bật cho nhóm khách hàng cụ thể. Ghi phạm vi như **region, environment, traffic cohort, version, tenant class** trên cạnh quan trọng.

Trong incident, nhóm cần biết **nhánh nào đang kích hoạt**, không chỉ biết “hệ thống có kết nối tới B”. Với các hành trình có rủi ro cao, một bảng “hành trình → bước bắt buộc → dịch vụ → phương án dự phòng” giúp diễn giải đồ thị kỹ thuật thành ảnh hưởng nghiệp vụ.

### 5.2. Phụ thuộc trực tiếp và gián tiếp

Ví dụ Checkout dùng Payment Adapter, Payment Adapter dùng DNS và nhà cung cấp thanh toán. Checkout **không gọi DNS một cách tường minh trong sơ đồ API**, nhưng vẫn có thể bị ảnh hưởng bởi lỗi DNS. Truy vết các cấp phụ thuộc để nhận diện **điểm chung** giữa nhiều dịch vụ cùng lỗi.

Tuy nhiên, “có đường đi trong đồ thị” mới là **khả năng ảnh hưởng**, không phải bằng chứng nguyên nhân gốc. Cần đối chiếu thời điểm lỗi, mã lỗi, metric, trace và phạm vi trước/sau thay đổi để kiểm tra giả thuyết.

## 6. Biến sơ đồ thành bản đồ có thể tra cứu

### 6.1. Cần tìm được bằng nhiều khóa

Người trực thường bắt đầu bằng một cảnh báo không rõ tên sản phẩm. Bản đồ nên hỗ trợ tìm theo:

- **service_id** và alias của deployment, job, queue hoặc database;
- mã môi trường, region, cluster, namespace, tên endpoint hoặc domain;
- tên đội chủ sở hữu, tuyến on-call, mã hành trình nghiệp vụ;
- tên nhà cung cấp ngoài và mã phụ thuộc dùng chung;
- nhãn cảnh báo (alert labels), tên chỉ số, dashboard hoặc runbook;
- trạng thái vòng đời và ngày kiểm chứng gần nhất.

Ví dụ cảnh báo chứa:

~~~yaml
# Nhãn minh họa của một alert, không phải cấu hình hệ thống giám sát cụ thể
alertname: CheckoutHighErrorRate
service_id: checkout-api
environment: production
region: ap-southeast-1
severity_hint: page
runbook_ref: docs://runbooks/checkout/high-error-rate
service_map_ref: catalog://services/checkout-api/dependencies
~~~

Hai trường **runbook_ref** và **service_map_ref** ở đây là đường dẫn ký hiệu; khi triển khai phải thay bằng liên kết thực hoạt động trong công cụ cảnh báo. **severity_hint** chỉ là nhãn định tuyến, không thay cho quyết định phân cấp incident theo ảnh hưởng.

### 6.2. Thiết kế chuỗi điều hướng từ tín hiệu tới hành động

Một lộ trình hữu dụng có thể là:

~~~mermaid
flowchart LR
    ALERT["Alert / Incident ticket"] --> SERVICE["Hồ sơ dịch vụ"]
    SERVICE --> MAP["Bản đồ phụ thuộc"]
    MAP --> NODE["Nút nghi vấn"]
    NODE --> OBS["Dashboard / Logs / Traces"]
    NODE --> OWNER["Owner / On-call"]
    NODE --> RUNBOOK["Runbook / Phục hồi"]
    MAP --> JOURNEY["Hành trình bị ảnh hưởng"]
~~~

Mỗi nút được chọn cần có đường dẫn tới các mục liên quan; tránh bắt người trực ghi nhớ URL hoặc truy tìm trong chat. Từ một database chung phải có cách **xem upstream** để biết những dịch vụ nào có thể bị ảnh hưởng; từ dịch vụ bị cảnh báo phải có cách **xem downstream** để điều tra phụ thuộc.

**Thao tác mẫu khi 02:10 có cảnh báo:**

1. Mở liên kết bản đồ từ alert, xác nhận đúng **production/region** và thời điểm sơ đồ được xác minh.
2. Mở nút dịch vụ báo động; kiểm tra owner, tuyến trực đang hoạt động, dashboard và runbook.
3. Từ dấu hiệu lỗi, xem downstream phù hợp (ví dụ payment, identity, DNS), đồng thời nhìn upstream để ước lượng vùng ảnh hưởng.
4. Gọi owner liên quan bằng tuyến đã có; chia sẻ **đường dẫn hoặc snapshot có phiên bản** vào timeline incident.
5. Đối chiếu dữ liệu thời gian thực, không lấy nét vẽ làm bằng chứng duy nhất.
6. Sau biện pháp giảm thiểu, kiểm tra hành trình và trạng thái dữ liệu; cập nhật sơ đồ nếu phát hiện cạnh mới hoặc cạnh đã thay đổi.

Đội có thể chọn mục tiêu diễn tập như **mở được đúng map và tuyến trực trong 2 phút**. Đây là **mục tiêu nội bộ gợi ý**, không phải SLA/tiêu chuẩn phổ quát; cần đo theo quy mô hệ thống và khả năng hỗ trợ thực tế.

### 6.3. Tổ chức chỉ mục và đường dẫn bền vững

Một cấu trúc tra cứu thường có:

**Trang chỉ mục hệ thống → hồ sơ dịch vụ → sơ đồ tổng quan → các góc nhìn chi tiết → runbook/dashboard/owner.**

Quy ước đặt tên nên đồng nhất với service_id và phân vùng truy cập. Ví dụ hệ thống tài liệu có thể dùng các đường dẫn logic:

~~~text
catalog://services/checkout-api
catalog://services/checkout-api/dependencies
catalog://services/checkout-api/deployment?region=ap-southeast-1
docs://runbooks/checkout-api/high-error-rate
observability://services/checkout-api
~~~

Các URI trên là **minh họa**, không phải đường dẫn hợp lệ sẵn có. Khi áp dụng, cần thay bằng URL có thể mở từ máy và tài khoản trực sự cố; định nghĩa redirect/alias khi chuyển tài liệu để liên kết cũ không đứt.

Trường hợp không có ứng dụng catalog chuyên dụng, một tập tài liệu Markdown và chỉ mục được tạo tự động từ metadata cũng có thể đáp ứng yêu cầu, miễn là **dễ tìm, quản lý thay đổi và có người duy trì**.

### 6.4. Quyền truy cập trong tình huống khẩn

- Sơ đồ cho đội ứng phó phải truy cập được theo **nhóm quyền phù hợp với dữ liệu**; không yêu cầu quyền quản trị toàn hệ thống chỉ để xem bản đồ.
- Người mới vào ca trực cần mở được link từ alert trên thiết bị và đường kết nối được hỗ trợ, kể cả ngoài giờ.
- Thông tin nhạy cảm như token, khóa bí mật, chuỗi kết nối có mật khẩu, dữ liệu khách hàng và đường truy cập đặc quyền **không đặt vào hình hoặc metadata công khai**.
- Với sơ đồ phân vùng mạng nhạy cảm, có thể dùng **góc nhìn đã giảm chi tiết** cho IC và liên kết tới bản chi tiết chỉ dành cho đội có thẩm quyền.
- Nếu công cụ tài liệu cũng đang bị sự cố, cần phương án **break-glass** hoặc bản tra cứu dự phòng được kiểm soát, đủ tối thiểu để gọi người, nhận diện phụ thuộc và mở runbook. Quy trình dự phòng phải được kiểm thử và có cơ chế cập nhật.
- Chú ý đăng nhập SSO: khi sự cố liên quan tới identity provider, người trực có thể **mất quyền đọc chính sơ đồ**. Dùng cơ chế truy cập khẩn đã được phê duyệt, quản lý kiểm toán và giới hạn quyền.

**Có thể tra cứu** gồm cả khả năng **truy cập, tìm kiếm, hiểu và tin cậy**; chỉ lưu file ở một wiki không đảm bảo bốn điều này.

## 7. Metadata và mẫu bản ghi để quản lý bản đồ

Nên lưu thông tin machine-readable bên cạnh sơ đồ để tìm kiếm, liên kết và kiểm tra tự động. Ví dụ dưới dùng một schema **minh họa**, không phải định dạng chuẩn của công cụ nào:

~~~yaml
map_id: checkout-api-dependencies
title: Phu thuoc cua Checkout API
scope:
  service_id: checkout-api
  environment: production
  regions:
    - ap-southeast-1
view_type: dependency
edge_direction: consumer_to_provider
legend:
  solid: synchronous_or_direct_dependency
  dashed: asynchronous_dependency
owner_team: commerce-reliability
reviewers:
  - platform-runtime
source_of_truth: catalog://maps/checkout-api-dependencies
diagram: docs://architecture/checkout-api/dependencies
status: verified
version: "2026.11.20"
verified_at: "2026-11-20T09:00:00+07:00"
verification_sources:
  - deployment-config
  - distributed-tracing
  - team-review
links:
  service_catalog: catalog://services/checkout-api
  dashboard: observability://services/checkout-api
  runbook: docs://runbooks/checkout-api
nodes:
  - id: checkout-api
    kind: service
    owner_team: commerce-reliability
    oncall_route: commerce/checkout-primary
  - id: payment-adapter
    kind: service
    owner_team: payments-reliability
    oncall_route: payments/primary
  - id: inventory
    kind: service
    owner_team: fulfillment-platform
    oncall_route: fulfillment/primary
edges:
  - source: checkout-api
    target: payment-adapter
    relation: calls
    mode: sync
    required_for: paid-checkout
    failure_signals:
      - payment_timeout
      - payment_5xx
    verified_by:
      - trace-prod
      - owner-review
  - source: checkout-api
    target: inventory
    relation: calls
    mode: sync
    required_for: stocked-items
    failure_signals:
      - inventory_timeout
    verified_by:
      - tracing
open_questions:
  - Kiem chung dependency cua canary khi bat payment-provider-moi
review_policy:
  on_change: true
  after_relevant_incident: true
  scheduled_review_days: 90
~~~

Trong hệ thống thực tế, **source_of_truth** phải chỉ rõ nguồn được chỉnh sửa, còn các bản HTML, PNG, đồ thị tự động là dữ liệu xuất bản. Nếu metadata owner đã tồn tại trong catalog, **tham chiếu** tới catalog thay vì bảo trì hai bản sao không đồng bộ. Nếu lịch trực thay đổi theo ca, mở nguồn on-call thật thay vì in tên cá nhân cố định vào YAML.

### 7.1. Làm rõ cấp độ “đã kiểm chứng”

Có thể áp dụng các trạng thái:

| Trạng thái | Ý nghĩa | Cách hiển thị |
| --- | --- | --- |
| **verified** | Owner đã xác nhận, đối chiếu nguồn kỹ thuật phù hợp, ghi thời điểm | Dùng làm tham chiếu chính trong incident, vẫn kiểm tra telemetry |
| **partially-verified** | Chỉ một số cạnh/nhánh đã đối chiếu | Đánh dấu cạnh chưa xác minh và giả định |
| **inferred** | Suy ra từ trace/log/code hoặc phỏng vấn, chưa được owner xác nhận | Nhắc là giả thuyết, không làm cơ sở duy nhất cho thay đổi rủi ro |
| **stale** | Quá kỳ review hoặc có thay đổi kiến trúc chưa cập nhật | Hiển thị cảnh báo nổi bật, ưu tiên xác minh |
| **retired** | Kiến trúc đã ngừng sử dụng | Giữ cho điều tra lịch sử, tránh hiển thị như production hiện hành |

**Ngày review không tự chứng minh sơ đồ đúng.** Review cần quy định kiểm tra nội dung gì, nguồn bằng chứng nào và với những vùng/nhánh traffic nào.

## 8. Thu thập dữ liệu và kiểm chứng bản đồ

### 8.1. Nguồn thu thập

| Nguồn | Điều kiểm chứng được | Giới hạn cần lưu ý |
| --- | --- | --- |
| **Infrastructure as Code / cloud config** | VPC, subnet, load balancer, database, queue, cấu hình vùng | Không phản ánh đầy đủ giao tiếp ứng dụng; drift thủ công có thể tồn tại |
| **Kubernetes / service discovery** | Namespace, workload, service, endpoint đang tồn tại | Tên kỹ thuật thay đổi; không mô tả ý nghĩa nghiệp vụ |
| **Distributed tracing** | Lời gọi đồng bộ được instrument, latency, error theo trace | Sampling, thiếu instrumentation và path hiếm |
| **Metrics / logs / service mesh** | Lưu lượng, lỗi, saturation, kết nối quan sát được | Thiếu quan hệ không có traffic; dữ liệu dễ nhiễu |
| **Queue và event broker** | Subscription, backlog, consumer lag, DLQ | Không tự mô tả điều kiện thành công cuối cùng |
| **Code/config review** | Client SDK, retry, timeout, feature flag, fallback | Code chưa triển khai hoặc nhánh chết có thể gây hiểu sai |
| **Phỏng vấn owner và incident history** | Ý nghĩa nghiệp vụ, hành vi khi lỗi, phụ thuộc vận hành | Có thể dựa vào trí nhớ chủ quan hoặc kiến trúc cũ |

Một cách kiểm chứng hiệu quả là **đối chiếu hai chiều**: từ sơ đồ tìm bằng chứng ngoài hệ thống, và từ dấu vết sản xuất tìm các cạnh chưa có trong sơ đồ. Với phụ thuộc hiếm, dùng game day có kiểm soát để kiểm tra fallback và tác động thực tế.

### 8.2. Phát hiện sai lệch kiến trúc (drift)

Giả sử trong catalog ghi Checkout chỉ gọi Payment Adapter phiên bản cũ, nhưng trace sản xuất cho thấy 10% lưu lượng canary gọi endpoint mới. Một kiểm tra tự động có thể xuất **cạnh mới chưa có trong bản đồ**. Tuy nhiên chưa nên tự thêm ngay như quan hệ chuẩn; cần xác minh điều kiện feature flag, vùng, chủ sở hữu và cách rollback.

Một quy trình xử lý drift thực tế:

1. Phát hiện sự khác biệt giữa **declared topology** và **observed topology**.
2. Phân loại: cạnh mới hợp lệ, cạnh cũ đã bỏ, sai tên/alias, thiếu instrument, hoặc traffic bất thường.
3. Giao owner xác minh, ghi nguồn chứng cứ và phạm vi (environment, version, region).
4. Cập nhật bản đồ/metadata và review thay đổi trước khi xuất bản nếu ảnh hưởng điều phối sự cố.
5. Đảm bảo các liên kết ngược từ alert, runbook và catalog vẫn hoạt động.

Không nên dùng đồ thị tạo tự động làm lý do bỏ review con người cho **quan hệ phụ thuộc quan trọng, quyền quyết định failover và tính đúng đắn dữ liệu**.

### 8.3. Kiểm tra tính chính xác có mục tiêu

Ưu tiên xác nhận các nút/cạnh có thể gây thiệt hại lớn:

- Dịch vụ dùng chung với nhiều upstream;
- Primary database, hệ thống ghi dữ liệu hoặc thanh toán;
- Identity, secrets, DNS, certificate và tuyến network quan trọng;
- Quan hệ liên vùng, multi-tenant, read replica và failover;
- Queue chứa giao dịch cần xử lý đúng một lần hoặc có nghĩa vụ thời gian;
- Nhà cung cấp ngoài và tuyến liên hệ hỗ trợ khẩn;
- Bất kỳ cạnh nào có biện pháp giảm thiểu thay đổi dữ liệu hoặc quyền truy cập.

Các cạnh ít quan trọng có thể được rà soát theo lịch ít thường xuyên hơn. Chu kỳ **30/60/90 ngày** là lựa chọn quản trị tùy biến; đội có thể chọn theo tốc độ thay đổi và rủi ro, không có một thời hạn chung cho mọi hệ thống.

## 9. Đưa việc cập nhật sơ đồ vào vòng đời thay đổi

Sơ đồ hỏng nhanh nhất khi chủ sở hữu chỉ cập nhật nó trong một đợt kiểm kê. Hãy gắn cập nhật bản đồ với những thay đổi có thể làm đổi quan hệ phụ thuộc.

| Tác nhân thay đổi | Câu hỏi cần rà soát | Bằng chứng hoàn tất |
| --- | --- | --- |
| **Tạo/tách/gộp dịch vụ** | Định danh, owner, on-call và downstream mới là gì? | Bản đồ và hồ sơ dịch vụ được review |
| **Thêm API/queue/data store** | Luồng nào gọi, sync hay async, đường lỗi ra sao? | Cạnh mới và giám sát liên quan được cập nhật |
| **Đổi cloud region/network/cluster** | Blast radius, tuyến kết nối, dữ liệu và failover thay đổi thế nào? | Deployment topology mới, kế hoạch khôi phục được kiểm tra |
| **Thêm vendor/đổi provider** | Tác động, quyền chuyển vendor, kênh hỗ trợ và ràng buộc dữ liệu? | Nút external/owner nội bộ, runbook và SLI |
| **Bật feature flag/canary** | Cạnh nào chỉ tồn tại với một phần lưu lượng? | Nhánh condition được ghi và có rollback |
| **Sau incident** | Cạnh nào thiếu/sai, điều gì mất thời gian điều tra? | Action item có owner, hạn và phép kiểm tra |
| **Ngừng dịch vụ** | Ai vẫn có thể phụ thuộc vào nó? Có alert/link nào còn trỏ tới? | Xác nhận không còn traffic, đánh dấu retired, lưu lịch sử |

### 9.1. Quyền sở hữu và review

Với mỗi góc nhìn nên xác định rõ:

- **Người chịu trách nhiệm nội dung:** Thường là owner của dịch vụ hoặc nền tảng được vẽ.
- **Người xác minh chéo:** Những owner của phụ thuộc quan trọng, nhất là database, network, security hoặc vendor.
- **Người vận hành hệ thống công bố:** Đảm bảo link, quyền truy cập, tìm kiếm và xuất bản hoạt động.
- **Người sử dụng trong incident:** On-call và IC được quyền báo thiếu/sai và mở yêu cầu cập nhật.

Không nhất thiết một người vẽ hết mọi hệ thống. Dùng **quy tắc đóng góp rõ** và cấu trúc dữ liệu có thể ghép được, tránh một “kiến trúc sư tổng” trở thành điểm nghẽn cập nhật.

### 9.2. Phiên bản hóa phục vụ postmortem

Mỗi lần xuất bản nên có:

- định danh và phiên bản bản đồ;
- người/nhóm phê duyệt;
- thời điểm thay đổi có hiệu lực;
- mô tả những nút/cạnh thay đổi;
- liên kết tới thay đổi triển khai hoặc ticket liên quan;
- khả năng xem lại **phiên bản tại thời điểm incident**.

Ví dụ sau một sự cố ngày 1/12, đội cần biết dịch vụ lúc đó phụ thuộc endpoint cũ hay mới. Sơ đồ hiện tại có thể đã được sửa sau khôi phục. Bảo tồn snapshot/version trong hồ sơ incident giúp điều tra diễn biến **không đổ lỗi** dựa trên dữ kiện lịch sử thay vì quy trách nhiệm theo trí nhớ.

## 10. Cách sử dụng bản đồ trong quy trình incident

Sơ đồ là **công cụ hỗ trợ quyết định**, không thay người điều tra hay chính sách Incident Command.

### 10.1. Khi phát hiện và phân cấp

1. Bắt đầu từ **dấu hiệu ảnh hưởng người dùng** và service_id trong cảnh báo.
2. Mở map đúng môi trường/vùng, tìm dịch vụ và các upstream của nó.
3. Ước lượng hành trình có thể bị ảnh hưởng; kiểm tra bằng SLI, ticket khách hàng và các phân đoạn traffic.
4. Đánh giá severity theo **ảnh hưởng đang xảy ra** và chính sách, không tự suy từ việc node được đánh dấu “critical”.
5. Khi sự cố lan nhiều đội, IC chỉ định người điều tra từng vùng/phụ thuộc và người phụ trách truyền thông.

Một bản đồ cho thấy “A phụ thuộc B” chưa chứng minh B gây lỗi. Khi truyền thông, dùng ngôn ngữ chắc chắn: **“Đang xác minh khả năng ảnh hưởng từ B”** cho tới khi có metric, trace hoặc thử nghiệm xác nhận.

### 10.2. Khi điều tra và giảm thiểu

Người điều tra có thể duyệt hai hướng:

- **Đi xuống downstream:** Checkout có thể bị lỗi bởi Identity, Inventory, Payment Adapter, DNS hoặc Order Database. Ưu tiên theo triệu chứng thực, thời điểm đổi cấu hình và tín hiệu phụ thuộc.
- **Đi lên upstream:** Nếu xác định database hoặc network gặp sự cố, xem những dịch vụ khác cũng phụ thuộc vào nó, dự đoán các cảnh báo sắp xuất hiện và huy động đội sở hữu.

Khi chọn giảm thiểu, **không chỉ dựa vào hình** để tắt, bypass hoặc failover. Mở runbook có điều kiện an toàn, quyền quyết định, phương án hoàn tác và bước xác nhận. Ví dụ bypass kiểm tra tồn kho để hoàn tất checkout có thể gây bán quá số lượng; chuyển database replica sang primary cần đánh giá tính nhất quán.

### 10.3. Khi xác nhận khôi phục

Ngay cả khi node gây lỗi có metric trở lại bình thường, các upstream có thể còn backlog, retry storm, cache lỗi hoặc dữ liệu chưa đối soát. Sử dụng bản đồ để:

1. Liệt kê những hành trình và phụ thuộc **đã bị ảnh hưởng thực tế**.
2. Kiểm tra SLI đầu cuối của từng hành trình: đăng nhập thành công, đơn hàng nhất quán, thanh toán không trùng.
3. Xem queue age, DLQ, tác vụ pending, trạng thái replica và dữ liệu phải bù trừ.
4. Xác nhận các region/tenant/nhánh feature flag trước đó lỗi đã phục hồi.
5. Ghi lại những cạnh chưa rõ hoặc lỗi thời làm chậm kết luận để sửa sau incident.

### 10.4. Khi viết postmortem và cải tiến runbook

Sơ đồ có phiên bản hỗ trợ câu hỏi: **“Tại thời điểm đó, hệ thống được kỳ vọng vận hành ra sao, điều gì thực sự đã xảy ra, và vì sao đội không thấy sớm quan hệ này?”**

Trong postmortem không đổ lỗi, phân biệt **sự thật quan sát**, **giả thuyết lúc xảy ra sự cố** và **kết luận có bằng chứng**. Các hành động cải tiến có thể là thêm instrument cho một cạnh, đưa link topology vào alert, tạo bản xem tổng thể cho IC hoặc diễn tập một nhánh failover chưa từng sử dụng.

## 11. Diễn tập khả năng tra cứu, không chỉ khả năng vẽ

**Kịch bản minh họa:** 03:00, có cảnh báo 5xx tăng ở Checkout tại một vùng. Cùng lúc Identity và Search phát vài cảnh báo timeout. Người trực mới không tham gia thiết kế hệ thống; một đội nghi ngờ Payment Provider, đội khác nghi ngờ DNS.

**Nhiệm vụ của người tham gia:**

1. Từ alert tìm đúng sơ đồ production, phiên bản, thời điểm kiểm chứng và nhóm owner của Checkout.
2. Chỉ ra các phụ thuộc downstream của Checkout, những dịch vụ **cùng dùng DNS** và nhánh nào chỉ tồn tại khi thanh toán trả trước.
3. Tìm tuyến trực của DNS/network, Payment Adapter và các nhóm upstream có thể bị ảnh hưởng.
4. Mở dashboard/log/trace để đối chiếu xem lỗi có cùng thời điểm, vùng hoặc mã DNS resolution error không.
5. Nêu ít nhất hai giả thuyết, dữ liệu nào bác bỏ/xác nhận mỗi giả thuyết, tránh kết luận chỉ vì cảnh báo xuất hiện đồng thời.
6. Nếu dùng phương án chuyển traffic vùng khác, chỉ ra runbook, giới hạn an toàn và những phụ thuộc cần kiểm chứng trước khi thực hiện.
7. Mô tả bằng chứng chứng minh checkout đã khôi phục end-to-end cùng các công việc đối soát còn lại.

**Kết quả cần ghi:** Thời gian tìm được bản đồ, số lần link lỗi hoặc thiếu quyền, node/cạnh không tìm thấy, owner nhận cuộc gọi hay không, số thông tin đã lỗi thời và những giả định nguy hiểm. Nếu người tham gia chỉ hoàn thành vì có mặt người thiết kế sơ đồ, kết quả chưa chứng minh được khả năng tự tra cứu.

### Phiếu đánh giá diễn tập

| Tiêu chí | Đạt khi | Hướng sửa nếu không đạt |
| --- | --- | --- |
| Tìm đúng bản đồ | Mở được từ alert và chọn đúng environment/region | Bổ sung nhãn, index và deep link |
| Hiểu chiều quan hệ | Chỉ ra đúng upstream/downstream và ý nghĩa mũi tên | Sửa legend, tách dependency với data flow |
| Gọi được owner | Có route primary/backup còn hiệu lực | Sửa catalog và lịch trực, thử gọi lại |
| Kiểm chứng giả thuyết | Tìm được dashboard/trace phù hợp | Thêm liên kết và telemetry |
| Nhận diện rủi ro | Nhìn thấy phụ thuộc dùng chung, conditional path, data correctness | Bổ sung view/metadata và runbook |
| Kiểm chứng khôi phục | Nêu được journey SLI, backlog và trạng thái dữ liệu | Cải tiến tiêu chí recovery và kiểm thử |
| Truy cập khi sự cố lớn | Mở được bản xem khẩn theo quyền phù hợp | Kiểm thử break-glass và dự phòng tài liệu |

## 12. Chỉ số đo chất lượng và khả năng duy trì

Thay vì đếm số bức hình, hãy đo hiệu quả sử dụng:

| Chỉ số | Cách tính/kiểm tra | Ý nghĩa |
| --- | --- | --- |
| **Độ phủ dịch vụ trọng yếu** | Số dịch vụ ưu tiên có map được review / tổng dịch vụ ưu tiên | Chỗ nào chưa được chuẩn bị |
| **Độ phủ cạnh trọng yếu** | Cạnh quan trọng có loại, chiều, owner và nguồn chứng cứ / tổng cạnh quan trọng đã biết | Đồ thị có đủ để điều tra không |
| **Khả năng truy cập** | Tỷ lệ người trực thử mở map, runbook và route thành công | Có thể sử dụng thật trong ca khẩn không |
| **Thời gian tra cứu** | Thời gian từ alert tới đúng map và owner trong diễn tập | Hệ thống tìm kiếm/link có hiệu quả không |
| **Độ mới và drift** | Bản đồ quá kỳ review; số cạnh runtime chưa được giải thích | Sai lệch tăng ở đâu |
| **Chất lượng liên kết** | Tỷ lệ URL hỏng, quyền truy cập từ chối ngoài dự kiến | Điểm nghẽn thực tế của điều tra |
| **Sai lệch phát hiện sau incident** | Số phụ thuộc thiếu/sai làm chậm phản ứng, kèm mức ảnh hưởng | Ưu tiên đầu tư cải tiến |
| **Khả năng tái dựng lịch sử** | Có thể xem phiên bản map tương ứng thời điểm incident | Postmortem có đủ dữ kiện không |

Mục tiêu có thể khác nhau giữa tổ chức. Chỉ số **được đo đúng mẫu số, cùng điều kiện diễn tập và có hành động sửa lỗi** hữu ích hơn việc công bố “100% sơ đồ đã hoàn thành” nhưng không có người kiểm chứng.

## 13. Những lỗi thường gặp

1. **Một hình khổng lồ chứa mọi thứ.** Quá nhiều node khiến người mới không nhận ra đường đi trọng yếu. Cách sửa: hệ thống nhiều tầng, có index và liên kết đi sâu.
2. **Mũi tên không có ý nghĩa rõ.** Người trực nhầm hướng dữ liệu với hướng phụ thuộc. Cách sửa: ghi loại cạnh, chiều và legend, tách đồ thị nếu cần.
3. **Ảnh tĩnh không có node ID hoặc owner.** Không thể đi từ lỗi tới người chịu trách nhiệm. Cách sửa: metadata có cấu trúc và deep link.
4. **Chỉ dùng dependency graph tự động từ trace.** Thiếu queue, data, DNS, startup, failover hoặc đường ít traffic. Cách sửa: đối chiếu telemetry với cấu hình và review chủ sở hữu.
5. **Chỉ vẽ production “bình thường”.** Không thể xử lý lỗi ở canary, vùng failover hoặc thay đổi feature flag. Cách sửa: lưu biến thể, vùng và phiên bản quan trọng.
6. **Lưu sơ đồ trong cùng hệ thống SSO dễ bị sự cố.** Khi identity hỏng, đội mất khả năng tra cứu. Cách sửa: chuẩn bị đường truy cập khẩn có kiểm soát và diễn tập.
7. **Để link và owner lỗi thời.** Điều phối viên gọi sai người dù bản vẽ vẫn đẹp. Cách sửa: kết nối hệ thống on-call làm nguồn chuẩn và kiểm tra link định kỳ.
8. **Cập nhật hình nhưng không lưu lịch sử.** Không thể tái dựng hệ thống tại lúc xảy ra incident. Cách sửa: phiên bản hóa và gắn snapshot với ticket sự cố.
9. **Coi liên kết trên đồ thị là bằng chứng nguyên nhân.** Gây lệch hướng điều tra hoặc truyền thông chắc chắn quá mức. Cách sửa: cần xác minh bằng telemetry, thời gian và kiểm thử giả thuyết.
10. **Dùng sơ đồ để quyết định thay đổi nhạy cảm mà không xem runbook.** Có thể gây lỗi dữ liệu hoặc hỏng an toàn. Cách sửa: gắn link runbook, quyền quyết định và phép kiểm tra trước/sau thao tác.

## 14. Bài tập thực hành: bản đồ cho hệ thống đặt lịch khám

**Bối cảnh:** Một nền tảng đặt lịch có Web/Mobile, API Gateway, Identity, Appointment API, Slot Database, Payment Adapter, nhà cung cấp thanh toán, Event Bus, Notification Worker và SMS Provider. Nền tảng chạy tại hai region; chỉ một region có quyền ghi dữ liệu đặt lịch chính. Hành trình **đặt lịch trả trước** cần Identity, kiểm tra slot, xác nhận thanh toán và ghi lịch. Hành trình **đặt lịch trả tại cơ sở** bỏ qua Payment Adapter. SMS gửi bất đồng bộ sau khi lịch đã được xác nhận.

Người trực nhận cảnh báo “Appointment API 5xx increased” tại region A, nhưng ở cùng thời điểm Notification Worker có queue backlog; bộ phận hỗ trợ báo một số khách đã được chấp thuận thanh toán nhưng chưa thấy mã lịch.

**Yêu cầu thực hiện:**

1. Vẽ **system context** và **service/dependency view** bằng Mermaid hoặc công cụ tương đương; ghi rõ **chiều mũi tên, nhãn sync/async**, các đường gọi bắt buộc và những nhánh có điều kiện.
2. Vẽ một **deployment view** cho hai region, xác định vai trò của database primary/replica và chỉ ra thông tin **chưa biết** cần tìm trước khi quyết định failover.
3. Tạo bảng tối thiểu gồm **node ID, environment, region, owner, on-call route, dashboard và runbook** cho Appointment API, Slot Database và Payment Adapter; dùng dữ liệu minh họa và đánh dấu điểm phải xác minh.
4. Tạo ít nhất sáu cạnh có **source, target, loại, điều kiện, hậu quả khi lỗi và nguồn chứng cứ**. Bổ sung DNS, secrets hoặc networking là một phụ thuộc dùng chung có thể bị quên.
5. Thiết kế đường tra cứu từ alert tới **bản đồ production → node → owner → dashboard → runbook**. Đề xuất cách truy cập nếu SSO không hoạt động.
6. Trình bày cách dùng đồ thị để tránh suy đoán sai rằng backlog SMS là nguyên nhân trực tiếp của lỗi tạo lịch.
7. Xác định tiêu chí khôi phục: đặt lịch trả trước/trả tại cơ sở thành công, không tạo lịch hoặc thu tiền trùng, backlog được xử lý theo cam kết và giao dịch pending đã được đối soát.
8. Lập một buổi tabletop: giao bản đồ cho người trực chưa quen hệ thống, đo khả năng tìm kiếm và ghi ít nhất ba cải tiến có owner/hạn hoàn thành.

**Gợi ý tự đối chiếu:**

- Tính “bắt buộc” phải gắn với **nhánh trả trước/trả tại cơ sở**, không gắn vĩnh viễn cho toàn bộ Appointment API.
- Event Bus và SMS có thể là hậu xử lý **không chặn xác nhận lịch** trong mô hình đề bài; backlog SMS vẫn là vấn đề cần xử lý và giám sát riêng.
- Khi người dùng đã bị chấp thuận thanh toán nhưng lịch chưa có, phải **đối soát và kiểm tra idempotency**; không retry giao dịch mù quáng.
- Bản đồ hai region phải làm rõ **đường ghi, trạng thái replication và quyền promote**. Không suy ra region B sẵn sàng ghi chỉ từ việc có một replica.
- Nếu chưa có bằng chứng cho cạnh phụ thuộc hoặc quy trình failover, đánh dấu **chưa xác minh** thay vì vẽ như cấu hình đã chắc chắn đúng.

## 15. Checklist nghiệm thu bản đồ có thể tra cứu

- [ ] Có **sơ đồ tổng quan** đúng phạm vi và các sơ đồ chi tiết cho service, deployment, data/event flow quan trọng.
- [ ] Các nút có **mã định danh ổn định**, environment, region và trạng thái vòng đời; có thể tìm từ nhãn cảnh báo.
- [ ] Các mũi tên có **quy ước chiều và loại quan hệ**, chú giải không phụ thuộc màu.
- [ ] Các phụ thuộc quan trọng gồm **đồng bộ, bất đồng bộ, dữ liệu, hạ tầng, control plane, vendor** và điều kiện kích hoạt.
- [ ] Có cách **xem upstream/downstream**, nhánh theo region, version hoặc feature flag khi cần.
- [ ] Có **owner, tuyến trực và escalation** thông qua nguồn dữ liệu đang hoạt động.
- [ ] Có link tới **dashboard, log/trace, runbook và kiểm tra khôi phục** của dịch vụ.
- [ ] Có **nguồn dữ liệu chuẩn**, phiên bản, thời điểm review, tình trạng xác minh và cách tái dựng bản đồ ở thời điểm incident.
- [ ] Có quy trình cập nhật khi **thay đổi kiến trúc, triển khai và sau incident**; các cạnh chưa chắc chắn được gắn cờ.
- [ ] Quyền truy cập phù hợp và có phương án **truy cập khẩn**, không phơi lộ secrets hay dữ liệu khách hàng.
- [ ] Người trực không tham gia vẽ sơ đồ đã **diễn tập tìm map, owner, downstream và runbook** thành công.
- [ ] Việc dùng sơ đồ để đánh giá impact, điều tra và xác nhận khôi phục dựa trên **bằng chứng thực tế**, không chỉ suy đoán từ nét vẽ.

**Điểm cốt lõi:** Một bản đồ sẵn sàng ứng phó cho phép người xử lý đi nhanh từ **triệu chứng → đúng dịch vụ và vùng → phụ thuộc có thể liên quan → owner/on-call → nguồn kiểm chứng → runbook → bằng chứng khôi phục**. Khi sơ đồ có thể tra cứu, được kiểm chứng và cập nhật qua thay đổi lẫn postmortem, nó mới thực sự hỗ trợ Incident Command, giảm thời gian chẩn đoán và giúp các đội phối hợp hiệu quả trong sự cố.
