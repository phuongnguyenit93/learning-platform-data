# Phân biệt catalog với CMDB và nguồn trạng thái vận hành trực tiếp

Trong một tổ chức có nhiều service, lập trình viên cần biết một thành phần phần mềm dùng để làm gì, ai sở hữu, mã nguồn ở đâu và nó phụ thuộc vào những hệ thống nào. Khi cần điều tra sự cố, họ lại cần biết workload hiện đang chạy ở đâu, lần triển khai gần nhất thành công hay thất bại và service có đang đáp ứng yêu cầu hay không. Những câu hỏi này liên quan với nhau nhưng thường được trả lời bởi các hệ thống khác nhau.

Software catalog, CMDB và các nguồn trạng thái vận hành trực tiếp có thể chia sẻ dữ liệu, nhưng mỗi loại phục vụ một mục đích. Software catalog giúp khám phá và hiểu phần mềm trong bối cảnh phát triển. CMDB quản lý các configuration item, tài sản và quan hệ phục vụ quản trị dịch vụ IT. Hệ thống runtime và observability cung cấp dữ liệu về những gì đang được triển khai, đang tồn tại và đang hoạt động tại thời điểm quan sát.

Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, cần kết nối các nguồn này để lập trình viên có một điểm vào thống nhất. Catalog có thể tập hợp metadata, quan hệ và liên kết vận hành; khi cần trạng thái hiện tại, giao diện phải lấy dữ liệu từ nguồn vận hành phù hợp hoặc thể hiện rõ thời điểm dữ liệu được cập nhật.

## 1. Ba câu hỏi khác nhau cần ba góc nhìn

Hãy xét một service xử lý đơn hàng. Người mới tham gia nhóm muốn biết service này thuộc domain nào, ai chịu trách nhiệm và repository ở đâu. Nhóm quản trị IT cần biết service và database liên quan được quản lý như những configuration item nào, thuộc môi trường nào và có quan hệ với tài sản nào. Người trực sự cố cần biết pod hiện có bao nhiêu replica, lần deploy gần nhất ra sao và tỷ lệ lỗi trong vài phút gần đây.

Ba nhóm câu hỏi tương ứng với ba góc nhìn:

- **Software catalog:** service là gì, ai sở hữu, cung cấp hoặc sử dụng API nào, thuộc system nào, tài liệu và công cụ liên quan nằm ở đâu?
- **CMDB (Configuration Management Database):** những configuration item nào đang được quản lý, thuộc loại nào, có quan hệ và trạng thái quản trị ra sao, thay đổi nào đã được ghi nhận?
- **Nguồn trạng thái vận hành trực tiếp:** điều gì đang xảy ra trong runtime hoặc hệ thống quan sát tại thời điểm hiện tại, ví dụ workload có sẵn sàng không, deployment đang tiến hành hay latency đang tăng?

Một hệ thống có thể hỗ trợ nhiều chức năng, nhưng điều đó không làm các khái niệm trở thành một. Điều quan trọng là xác định mục đích của từng bản ghi, nguồn có thẩm quyền cho từng trường và cách biểu diễn dữ liệu khi được đồng bộ sang nơi khác.

## 2. Software catalog: bản đồ phần mềm dành cho người phát triển

Software catalog là danh mục có cấu trúc mô tả các thành phần phần mềm và quan hệ của chúng. Một mục có thể đại diện cho system, service, component, API, resource hoặc một loại thực thể khác mà tổ chức cần quản lý trong quá trình phát triển và vận hành phần mềm.

Catalog tập trung vào khả năng khám phá. Người dùng có thể tìm theo tên nghiệp vụ, tên kỹ thuật, domain, owner hoặc tag; sau đó đi từ một system đến các service, từ service đến API và dependency, rồi mở repository, tài liệu, dashboard, log, trace hoặc runbook.

Một bản ghi service thường chứa:

- Định danh ổn định và tên hiển thị.
- Mô tả trách nhiệm và domain nghiệp vụ.
- Owner hoặc nhóm chịu trách nhiệm.
- Repository, tài liệu thiết kế và API specification.
- System hoặc component liên quan.
- API được cung cấp và API được tiêu thụ.
- Dependency tới service hoặc resource khác.
- Lifecycle như development, production, deprecated hoặc retired.
- Liên kết đến pipeline, dashboard, log, trace và runbook.

Catalog không cần sao chép toàn bộ nội dung từ các công cụ khác. Giá trị của nó nằm ở metadata đủ tốt để người dùng tìm đúng thành phần và chuyển nhanh đến nơi có thông tin chuyên sâu.

### 2.1. Catalog mô tả phần mềm theo ngữ nghĩa của tổ chức

Tên repository hoặc workload trong cluster không nhất thiết nói lên chức năng nghiệp vụ. Một repository có thể chứa nhiều component; một service có thể có nhiều deployment; một workload có thể được tạo lại nhiều lần. Catalog cung cấp lớp ngữ nghĩa giúp liên kết các định danh kỹ thuật đó với một service mà con người hiểu được.

Ví dụ, người dùng tìm “quản lý đơn hàng” có thể tìm thấy service có tên kỹ thuật là **order-api**, nhóm owner là Commerce, thuộc system Order Management và cung cấp API Order v2. Những thông tin này hữu ích ngay cả khi service đang tạm thời không có pod nào chạy.

### 2.2. Lifecycle không phải health

Catalog có thể ghi service ở lifecycle **production**, nghĩa là service đã được đưa vào sử dụng trong môi trường production. Giá trị đó không khẳng định service đang khỏe mạnh tại thời điểm truy vấn.

Tương tự, **deprecated** có nghĩa service hoặc API đang trong giai đoạn ngừng khuyến nghị sử dụng theo quy trình vòng đời. Nó không cho biết workload đã bị dừng hay chưa. Một service deprecated vẫn có thể đang phục vụ traffic và cần được vận hành cho đến khi consumer di chuyển xong.

## 3. CMDB: quản lý configuration item và quan hệ tài sản

CMDB là cơ sở dữ liệu dùng để quản lý configuration item (CI) cùng các thuộc tính và quan hệ có ý nghĩa đối với hoạt động quản trị dịch vụ IT. Tùy mô hình tổ chức, CI có thể là máy chủ, thiết bị mạng, ứng dụng, database, cloud resource, giấy phép phần mềm hoặc một thành phần được đưa vào phạm vi kiểm soát cấu hình.

CMDB thường hỗ trợ các hoạt động như:

- Quản lý cấu hình và inventory của tài sản được kiểm soát.
- Theo dõi quan hệ giữa CI và dịch vụ IT.
- Phân tích tác động của thay đổi.
- Hỗ trợ incident, problem và change management.
- Gắn thông tin vòng đời, môi trường, trạng thái quản trị và owner.
- Phục vụ audit, compliance, procurement hoặc quản lý chi phí khi được tích hợp.

CMDB có thể chứa bản ghi ứng dụng hoặc service tương tự catalog. Tuy nhiên, cách mô hình hóa thường hướng đến quản trị cấu hình và tài sản: CI nào đang được quản lý, có quan hệ gì, thay đổi nào ảnh hưởng đến CI đó và dữ liệu nào cần được lưu cho hoạt động IT.

### 3.1. Configuration item không nhất thiết trùng với service trong catalog

Một service logic có thể được triển khai thành nhiều workload, mỗi workload lại sử dụng nhiều cloud resource. Ngược lại, một cloud resource như cluster hoặc database server có thể phục vụ nhiều service.

Do đó, không nên mặc định một service catalog entry tương ứng đúng một CMDB CI. Quan hệ có thể là một-nhiều, nhiều-một hoặc nhiều-nhiều tùy cách tổ chức quản lý tài sản.

Ví dụ:

- Catalog có một mục **checkout-api**.
- Runtime có deployment **checkout-api** ở development, staging và production.
- CMDB có các CI riêng cho application service, production deployment, database instance, network component và managed platform.
- Các CI liên kết với nhau theo quan hệ được CMDB quản lý.
- Catalog liên kết service logic với những CI hoặc runtime entity liên quan khi người dùng cần xem chi tiết.

### 3.2. CMDB không tự động là inventory hoàn hảo

CMDB có thể nhận dữ liệu từ discovery tool, cloud inventory, endpoint management, pipeline hoặc quy trình thay đổi. Nếu discovery không đầy đủ, quy tắc reconciliation yếu hoặc owner không cập nhật, CMDB vẫn có thể thiếu hoặc cũ.

Vì vậy, cần đánh giá chất lượng theo từng lớp: phạm vi CI nào được quản lý, discovery có bao phủ không, định danh có ổn định không, quan hệ có được kiểm chứng không và thời điểm cập nhật gần nhất là khi nào. Không nên coi một bản ghi trong CMDB là bằng chứng tuyệt đối rằng tài nguyên vẫn tồn tại hoặc đang hoạt động.

## 4. Nguồn trạng thái vận hành trực tiếp: điều gì đang xảy ra lúc này?

Trạng thái vận hành được sinh ra từ các hệ thống trực tiếp quan sát hoặc điều khiển workload. Tùy loại câu hỏi, nguồn phù hợp có thể là:

| Câu hỏi | Nguồn nên truy vấn |
|---|---|
| Deployment hiện có bao nhiêu replica mong muốn và replica sẵn sàng? | Orchestrator hoặc deployment controller |
| Workload đang chạy ở node, namespace hay region nào? | Kubernetes API, cloud control plane hoặc runtime inventory |
| Lần triển khai gần nhất thành công hay thất bại? | CI/CD hoặc deployment system |
| Service có đang đáp ứng request không? | Health endpoint, synthetic monitoring hoặc service monitoring |
| Latency, error rate và traffic hiện tại là bao nhiêu? | Metrics backend và observability platform |
| Có trace hoặc log nào giải thích lỗi không? | Distributed tracing và log platform |
| Có incident đang mở ảnh hưởng service không? | Incident management system |
| Cloud resource hiện ở trạng thái nào? | Cloud provider API hoặc resource control plane |

Không có một endpoint duy nhất trả lời mọi câu hỏi về health. Một deployment có thể ở trạng thái Available nhưng ứng dụng vẫn trả lỗi nghiệp vụ. Một health check có thể thành công trong khi latency P99 vượt SLO. Một service có thể không có traffic trong vài phút nhưng không có nghĩa là đã hỏng.

### 4.1. Phân biệt các loại trạng thái

Từ “status” thường bị dùng cho nhiều ý nghĩa khác nhau. Nên tách ít nhất các loại sau:

- **Lifecycle status:** vị trí của service trong vòng đời sản phẩm, như experimental, production, deprecated hoặc retired.
- **Desired state:** trạng thái mà hệ thống điều khiển được cấu hình để đạt tới, ví dụ mong muốn có ba replica.
- **Deployment state:** tiến trình rollout, cập nhật, rollback hoặc hoàn tất một bản phát hành.
- **Runtime state:** workload, container, instance hoặc tài nguyên đang tồn tại và trạng thái điều khiển của chúng.
- **Health status:** đánh giá khả năng phục vụ dựa trên health check, metrics hoặc SLI.
- **Incident status:** tình trạng xử lý một sự cố đã được ghi nhận, ví dụ investigating, mitigating hoặc resolved.

Các trạng thái này có quan hệ nhưng không thể thay thế nhau. Một service có lifecycle production, deployment rollout đang diễn ra, runtime có hai trong ba replica sẵn sàng và health đang degraded. Nếu catalog chỉ có một trường status: healthy, người dùng sẽ mất ngữ cảnh quan trọng.

### 4.2. Desired state và observed state

Trong hệ thống điều khiển như Kubernetes, desired state mô tả trạng thái được khai báo; observed state mô tả trạng thái hệ thống thực tế quan sát được. Hai giá trị có thể khác nhau trong lúc controller đang hội tụ hoặc khi có lỗi.

Ví dụ, manifest khai báo ba replica. Deployment controller quan sát được hai replica sẵn sàng. Việc hiển thị replicas: 3 như trạng thái hiện tại sẽ gây hiểu nhầm nếu trường đó chỉ là desired count. Cần hiển thị riêng số replica mong muốn và số replica ready, kèm thời điểm quan sát.

## 5. So sánh mục tiêu và dữ liệu của ba hệ thống

| Tiêu chí | Software catalog | CMDB | Nguồn vận hành trực tiếp |
|---|---|---|---|
| Mục tiêu chính | Khám phá và hiểu phần mềm | Quản lý CI, tài sản và cấu hình | Quan sát hoặc điều khiển trạng thái runtime |
| Người dùng chính | Developer, platform team, architect, operator | IT service management, operations, asset/configuration manager | SRE, operator, developer on-call |
| Đơn vị dữ liệu | System, service, component, API, resource | Configuration item và quan hệ | Deployment, pod, instance, metric, event, trace, incident |
| Câu hỏi trọng tâm | Đây là gì, ai sở hữu, liên quan đến gì? | CI nào được quản lý và thay đổi ảnh hưởng ra sao? | Điều gì đang xảy ra ngay lúc này? |
| Dữ liệu điển hình | Mô tả, owner, domain, repository, dependency, lifecycle | CI type, attributes, relationships, lifecycle, change record | Ready count, latency, errors, rollout, resource state |
| Nguồn cập nhật | Metadata từ repository, owner, pipeline và hệ thống khác | Discovery, inventory, change và quy trình quản trị | Runtime API, telemetry, deployment và incident tools |
| Độ trễ chấp nhận | Có thể đồng bộ theo sự kiện hoặc lịch; cần freshness rõ | Theo discovery và quy trình quản lý | Thường cần gần thời gian thực hoặc theo chu kỳ quan sát ngắn |
| Giá trị nổi bật | Điểm vào thống nhất để khám phá và hành động | Quản trị cấu hình và phân tích tác động | Điều tra, phản ứng và vận hành hiện tại |

Ba hệ thống có thể cùng lưu owner, môi trường hoặc dependency. Điều đó không nhất thiết là dữ liệu trùng vô ích nếu mỗi hệ thống dùng trường đó cho một mục đích khác nhau. Nhưng phải xác định nguồn nào có thẩm quyền và cách đồng bộ để tránh các giá trị mâu thuẫn.

## 6. Chọn nguồn có thẩm quyền theo từng trường dữ liệu

Một lỗi thiết kế phổ biến là tuyên bố một hệ thống là “single source of truth” cho tất cả dữ liệu. Trong thực tế, nguồn đáng tin cậy phụ thuộc vào trường đang xét.

Ví dụ:

| Trường dữ liệu | Nguồn có thể là nguồn gốc | Catalog nên làm gì |
|---|---|---|
| Mô tả và domain của service | Metadata được owner quản lý trong repository hoặc catalog workflow | Lưu hoặc đồng bộ để tìm kiếm |
| Owner team | Hệ thống identity/team directory hoặc metadata có quy trình xác nhận | Hiển thị nhóm đã được phân giải và liên kết liên hệ |
| Repository | Git hosting hoặc metadata service được xác nhận | Lưu liên kết và kiểm tra quyền truy cập |
| API contract | Repository hoặc API registry | Liên kết đến spec và phiên bản được công bố |
| Cloud resource inventory | Cloud control plane hoặc discovery service | Liên kết resource với service logic |
| CI/CD deployment result | Pipeline hoặc deployment controller | Hiển thị kết quả gần nhất cùng thời điểm và link chi tiết |
| Replica và trạng thái workload | Orchestrator hoặc runtime API | Truy vấn trực tiếp hoặc hiển thị snapshot có timestamp |
| Latency và error rate | Metrics/observability backend | Hiển thị dashboard hoặc số liệu đã truy vấn |
| Incident đang mở | Incident management system | Liên kết incident và trạng thái được cập nhật |
| CI lifecycle hoặc change record | CMDB/ITSM theo quy trình tổ chức | Liên kết CI và change record liên quan |

Nguồn gốc của một trường cần được định nghĩa trong data contract. Ví dụ, owner có thể được khai báo trong repository nhưng phải phân giải thành một nhóm tồn tại trong identity directory. Nếu hai nguồn khác nhau, tổ chức cần quy tắc ưu tiên và quy trình sửa dữ liệu.

### 6.1. Ghi nhận nguồn gốc và thời điểm

Với dữ liệu được đồng bộ hoặc cache, cần biết:

- Nguồn dữ liệu nào đã cung cấp giá trị.
- Thời điểm nguồn ghi nhận hoặc cập nhật.
- Thời điểm catalog đồng bộ thành công.
- Quy trình hoặc phiên bản mapping đã chuyển đổi dữ liệu.
- Trạng thái đồng bộ gần nhất: current, delayed, stale hoặc unavailable.

Không nên hiển thị một snapshot cũ như thể là dữ liệu live. Nếu nguồn chưa truy cập được, giao diện nên nói rõ không lấy được trạng thái mới và hiển thị thời điểm gần nhất nếu còn hữu ích.

## 7. Catalog nên tích hợp với CMDB như thế nào?

Catalog và CMDB có thể liên kết qua định danh và quan hệ. Catalog cung cấp ngữ nghĩa developer-centric; CMDB cung cấp góc nhìn configuration management. Tích hợp cần tránh tạo ra hai bản ghi độc lập không thể đối chiếu.

### 7.1. Ánh xạ định danh

Một service có thể có định danh catalog, CMDB CI ID, repository slug và runtime labels khác nhau. Cần một quy tắc mapping rõ ràng, có thể dùng một external reference hoặc bảng liên kết.

Không nên dùng tên hiển thị làm khóa duy nhất vì tên có thể thay đổi, trùng nhau hoặc khác giữa các môi trường. Định danh ổn định nên được tạo và duy trì theo hợp đồng.

### 7.2. Xác định chiều đồng bộ

Không phải mọi trường đều cần đồng bộ hai chiều. Ví dụ:

- Catalog hoặc repository là nguồn cho mô tả và domain.
- Identity directory là nguồn cho thông tin nhóm.
- Cloud discovery là nguồn cho resource inventory.
- CMDB là nguồn cho CI classification và change record.
- Runtime API là nguồn cho trạng thái workload hiện tại.

Nếu catalog cho phép chỉnh sửa một trường do hệ thống khác quản lý, cần chỉ rõ liệu thay đổi có được gửi về nguồn gốc hay chỉ là ghi đè tạm thời. Tránh để hai hệ thống liên tục ghi đè nhau.

### 7.3. Quan hệ có thể khác nhau theo mục đích

Trong catalog, quan hệ “service A consumes API B” giúp developer hiểu dependency phần mềm. Trong CMDB, quan hệ có thể mô tả CI A hosted on CI B hoặc depends on CI C để phục vụ phân tích thay đổi. Hai quan hệ có thể cùng nói về một phần kiến trúc nhưng có ngữ nghĩa khác nhau.

Khi chuyển dữ liệu, phải giữ loại quan hệ và nguồn gốc. Không nên chuyển mọi quan hệ thành một danh sách dependency chung vì điều đó làm mất thông tin về cung cấp API, sử dụng API, chạy trên hạ tầng hay được quản lý như CI.

## 8. Catalog nên hiển thị trạng thái vận hành như thế nào?

Catalog là điểm vào thuận tiện để xem trạng thái service, nhưng cần phân biệt dữ liệu được lưu trong catalog với dữ liệu lấy từ nguồn trực tiếp.

Có ba cách thường gặp:

### 8.1. Liên kết đến nguồn trực tiếp

Catalog hiển thị link đến dashboard, deployment view, cloud console hoặc incident page. Đây là cách đơn giản và phù hợp khi nguồn vận hành có giao diện tốt, quyền truy cập riêng và dữ liệu thay đổi liên tục.

Ưu điểm là người dùng xem dữ liệu ở nơi có thẩm quyền. Hạn chế là phải chuyển qua nhiều công cụ và có thể khó tổng hợp nhanh.

### 8.2. Truy vấn trực tiếp qua API

Catalog backend hoặc frontend gọi API của runtime, deployment system hoặc observability platform để lấy dữ liệu hiện tại. Cách này tạo trải nghiệm thống nhất nhưng cần xử lý authentication, authorization, rate limit, timeout và lỗi từng nguồn.

Không nên gọi nhiều API chậm trong luồng tải trang mà không có giới hạn. Có thể truy vấn bất đồng bộ, tải dần từng phần và hiển thị trạng thái của từng nguồn độc lập.

### 8.3. Đồng bộ snapshot có thời hạn

Một worker có thể nhận event hoặc poll nguồn vận hành rồi cập nhật snapshot vào catalog. Cách này giúp trang tải nhanh và giảm truy vấn đến nguồn. Tuy nhiên, dữ liệu chỉ là ảnh chụp tại thời điểm đồng bộ.

Nếu dùng snapshot, giao diện phải hiển thị timestamp và freshness threshold. Ví dụ, số replica được cập nhật cách đây 30 giây có thể đủ cho trang khám phá; nhưng khi điều tra sự cố, operator có thể cần mở nguồn runtime trực tiếp.

### 8.4. Quy tắc hiển thị trạng thái

Một thẻ trạng thái nên thể hiện tối thiểu:

- Loại trạng thái: lifecycle, deployment, runtime health hay incident.
- Giá trị và ý nghĩa.
- Nguồn cung cấp.
- Thời điểm quan sát.
- Trạng thái freshness hoặc lỗi truy vấn.
- Liên kết để xem chi tiết tại nguồn.

Ví dụ:

| Nhãn hiển thị | Giá trị | Nguồn | Cập nhật |
|---|---|---|---|
| Lifecycle | Production | Catalog metadata | Theo thay đổi owner |
| Deployment | Rollout complete | Deployment controller | 10:42:15 |
| Runtime | 3/3 replicas ready | Kubernetes API snapshot | 10:42:19 |
| Health | Degraded | Monitoring platform | 10:42:20 |
| Incident | Investigating | Incident system | 10:41:50 |

Các thời điểm trên chỉ minh họa cách hiển thị. Hệ thống thực tế cần dùng timestamp trả về từ nguồn và timezone nhất quán.

## 9. Luồng dữ liệu tham khảo

Một kiến trúc tích hợp có thể đưa dữ liệu từ nhiều nguồn về catalog và CMDB, đồng thời giữ đường truy vấn trực tiếp cho những thông tin cần độ mới cao.

~~~mermaid
flowchart LR
    REPO[Repository metadata] --> INGEST[Catalog ingestion]
    ID[Identity and team directory] --> INGEST
    PIPE[CI/CD and deployment events] --> INGEST
    INGEST --> CAT[Software catalog]
    CLOUD[Cloud inventory and discovery] --> CMDB[CMDB]
    CHANGE[ITSM and change records] --> CMDB
    CAT <-->|Stable IDs and selected relations| CMDB
    CAT --> PORTAL[Developer portal]
    RUNTIME[Runtime and orchestrator APIs] --> LIVE[Operational status API]
    OBS[Metrics, logs and traces] --> LIVE
    INC[Incident management] --> LIVE
    LIVE --> PORTAL
    CAT --> PORTAL
~~~

Trong mô hình này:

- Catalog ingestion chuẩn hóa metadata phần mềm và quan hệ.
- CMDB nhận CI và quan hệ từ discovery hoặc quy trình quản trị.
- Stable ID giúp liên kết thực thể tương ứng giữa hai hệ thống.
- Operational status API lấy dữ liệu từ runtime, observability và incident system.
- Developer portal trình bày ngữ cảnh phần mềm cùng trạng thái vận hành, đồng thời giữ liên kết đến nguồn chi tiết.

Không phải tổ chức nào cũng cần một service trung gian riêng cho trạng thái. Có thể portal gọi trực tiếp API của các hệ thống nguồn hoặc dùng integration layer hiện có. Dù chọn cách nào, quyền truy cập và timestamp phải được bảo toàn.

## 10. Ví dụ: một service trong ba góc nhìn

Giả sử có service **checkout-api**.

### 10.1. Bản ghi trong software catalog

~~~yaml
kind: Service
metadata:
  name: checkout-api
  title: Checkout API
  description: Xử lý tạo đơn hàng và điều phối thanh toán
  tags:
    - commerce
    - payment
spec:
  owner: group:commerce
  system: system:commerce
  lifecycle: production
  provides:
    - api:checkout-v1
  consumes:
    - api:inventory-v2
    - api:payment-v1
  links:
    repository: https://git.example.internal/commerce/checkout-api
    runbook: https://docs.example.internal/runbooks/checkout
~~~

Bản ghi này trả lời service làm gì, ai sở hữu, API nào liên quan và nơi tìm mã nguồn hoặc runbook. Lifecycle production không nói rằng service đang khỏe.

### 10.2. Bản ghi CI trong CMDB

~~~yaml
ci:
  id: CI-APP-00421
  class: ApplicationService
  name: Checkout API
  environment: production
  owner_group: Commerce
  lifecycle: managed
  relationships:
    - type: depends_on
      target_ci: CI-DB-00117
    - type: hosted_on
      target_ci: CI-RUNTIME-00008
  last_discovered_at: "2026-12-01T10:42:00+07:00"
~~~

Bản ghi này minh họa cách CMDB có thể theo dõi application service như CI, môi trường và quan hệ với database hoặc runtime CI. Class, schema và quan hệ thực tế phụ thuộc mô hình CMDB của tổ chức.

### 10.3. Snapshot từ runtime

~~~json
{
  "service": "checkout-api",
  "environment": "production",
  "deployment": {
    "desiredReplicas": 3,
    "readyReplicas": 2,
    "rolloutState": "progressing"
  },
  "observedAt": "2026-12-01T10:42:19+07:00",
  "source": "runtime-observer"
}
~~~

Snapshot này trả lời điều gì đang được quan sát trong runtime tại một thời điểm. Nó không thay thế metadata owner, domain hoặc lifecycle. Khi operator cần dữ liệu mới nhất, giao diện nên cung cấp đường truy vấn trực tiếp hoặc nút mở runtime dashboard.

## 11. Độ tươi dữ liệu, cache và xử lý dữ liệu lỗi thời

Dữ liệu có thể đúng tại thời điểm thu thập nhưng sai sau khi hệ thống thay đổi. Độ tươi (freshness) vì vậy là một thuộc tính cần quản lý, không chỉ là vấn đề kỹ thuật của cache.

### 11.1. Đặt ngưỡng freshness theo loại dữ liệu

Không có một TTL phù hợp cho mọi trường:

| Loại dữ liệu | Đặc điểm cập nhật | Cách xử lý gợi ý |
|---|---|---|
| Mô tả, domain | Thay đổi không thường xuyên | Đồng bộ khi metadata được cập nhật hoặc theo lịch |
| Owner | Có thể thay đổi khi tổ chức tái cơ cấu | Đồng bộ theo event và xác minh định kỳ |
| Dependency khai báo | Thay đổi cùng code hoặc kiến trúc | Cập nhật theo commit/pipeline và kiểm tra định kỳ |
| Cloud inventory | Thay đổi khi tạo hoặc xóa resource | Discovery theo event hoặc chu kỳ ngắn phù hợp |
| Deployment result | Thay đổi theo release | Nhận event từ CI/CD hoặc truy vấn khi mở trang |
| Runtime readiness | Thay đổi liên tục | Truy vấn trực tiếp hoặc snapshot với TTL ngắn |
| Metrics và health | Liên tục thay đổi | Truy vấn observability backend theo time window |
| Incident | Thay đổi theo hoạt động ứng phó | Đồng bộ theo event hoặc truy vấn incident system |

Ngưỡng cụ thể cần dựa trên yêu cầu vận hành và khả năng của nguồn. Dữ liệu health hiển thị trong trang service không nên dùng cùng TTL dài như mô tả service.

### 11.2. Xử lý nguồn không truy cập được

Khi nguồn trực tiếp timeout hoặc trả lỗi, catalog không nên đổi trạng thái service thành healthy hoặc unhealthy theo suy đoán. Hãy hiển thị trạng thái như “Không lấy được dữ liệu hiện tại” cùng thời điểm snapshot cuối cùng và link đến nguồn nếu có thể.

Cần phân biệt:
- Nguồn trả về trạng thái degraded.
- Nguồn không truy cập được.
- Snapshot đã quá ngưỡng freshness.
- Không có dữ liệu vì service chưa được đăng ký hoặc chưa phát telemetry.

Các trạng thái này có ý nghĩa vận hành khác nhau. “Unknown” hoặc “Unavailable” thường chính xác hơn việc gán một trạng thái health giả định.

### 11.3. Reconciliation và phát hiện sai lệch

Dữ liệu khai báo và dữ liệu quan sát có thể không khớp. Ví dụ, catalog nói service phụ thuộc vào database A, nhưng runtime phát hiện workload đang kết nối database B. Đây có thể là thay đổi chưa cập nhật metadata, cấu hình sai hoặc một kết nối tạm thời.

Reconciliation cần:

1. Chuẩn hóa định danh từ các nguồn.
2. So sánh thực thể và quan hệ theo quy tắc đã định nghĩa.
3. Phân biệt sai lệch có chủ ý và sai lệch cần xử lý.
4. Ghi nhận nguồn và bằng chứng của từng giá trị.
5. Thông báo owner hoặc mở tác vụ sửa dữ liệu khi cần.
6. Không tự động ghi đè trường do owner quản lý nếu chưa có quy tắc rõ.

## 12. Bảo mật và quyền truy cập khi hợp nhất dữ liệu

Catalog, CMDB và observability có thể chứa thông tin nhạy cảm: tên hệ thống nội bộ, quan hệ phụ thuộc, cấu hình mạng, incident, log hoặc thông tin về workload. Việc tập hợp dữ liệu làm tăng giá trị khám phá nhưng cũng cần kiểm soát quyền.

Các nguyên tắc cần áp dụng:

- Xác thực người dùng trước khi truy vấn dữ liệu nguồn.
- Áp dụng authorization theo service, environment và loại dữ liệu.
- Không để catalog làm lộ metadata mà người dùng không được xem qua API tìm kiếm hoặc trang chi tiết.
- Không lưu secret, token, private key hoặc payload nhạy cảm trong catalog.
- Dùng credential riêng cho integration service và cấp scope tối thiểu.
- Giữ audit trail cho truy vấn hoặc thay đổi dữ liệu nhạy cảm khi yêu cầu.
- Tuân thủ retention và masking của log, trace và incident data.
- Không truyền thông tin nhạy cảm trong link hoặc query parameter nếu nguồn không bảo vệ chúng.

Quyền xem một service trong catalog không đồng nghĩa với quyền xem log production, truy cập cloud console hoặc đọc incident có giới hạn. Portal cần tôn trọng quyền của từng nguồn thay vì cấp quyền rộng chỉ vì dữ liệu được hiển thị chung một trang.

## 13. Dùng từng góc nhìn trong các tình huống thực tế

### 13.1. Onboarding lập trình viên

Bắt đầu từ catalog để tìm service, owner, repository, tài liệu và dependency. Nếu cần hiểu CI hoặc hạ tầng được quản lý, mở CMDB hoặc liên kết CI tương ứng. Không cần truy vấn runtime health trừ khi người học đang tìm hiểu môi trường chạy.

### 13.2. Phân tích tác động của thay đổi

Dùng catalog để xem consumer của API, system và dependency phần mềm. Dùng CMDB để xem CI hạ tầng và dịch vụ IT có thể bị ảnh hưởng. Dùng deployment/runtime để xác nhận workload đang triển khai và observability để kiểm tra hành vi sau thay đổi.

### 13.3. Điều tra incident

Bắt đầu từ service catalog để xác định owner, criticality, dependency và runbook. Mở incident system để xem phạm vi sự cố. Truy vấn runtime và observability để xác định trạng thái hiện tại, sau đó dùng CMDB nếu cần hiểu quan hệ tài sản hoặc thay đổi cấu hình gần đây.

### 13.4. Thu hồi service

Catalog cho biết service đã deprecated hay retired, owner và consumer liên quan. CMDB hỗ trợ xác định CI, tài sản và quan hệ cần cập nhật hoặc thu hồi. Runtime và cloud inventory xác nhận workload hoặc resource nào còn tồn tại trước khi xóa. Không nên xóa chỉ vì lifecycle catalog đã chuyển sang retired.

### 13.5. Audit và quản trị

CMDB có thể là nơi quản lý CI và change record theo quy trình ITSM. Catalog giúp đội phát triển tìm owner và hiểu quan hệ phần mềm. Các nguồn identity, cloud inventory, pipeline và audit log cung cấp bằng chứng bổ sung. Cần xác định rõ báo cáo nào lấy từ nguồn nào và thời điểm dữ liệu được chốt.

## 14. Những sai lầm thường gặp

### 14.1. Xem catalog là CMDB mới

Catalog có thể hiển thị resource và dependency, nhưng không mặc nhiên thay thế các quy trình quản trị CI, change, asset và audit. Nếu tổ chức muốn dùng catalog cho một phần CMDB, cần định nghĩa rõ phạm vi, schema, owner và kiểm soát dữ liệu.

### 14.2. Dùng CMDB làm giao diện khám phá developer duy nhất

CMDB có thể chứa dữ liệu phong phú nhưng mô hình và thuật ngữ thường hướng đến IT service management. Lập trình viên vẫn cần góc nhìn service, repository, API, domain và tài liệu. Catalog có thể lấy thông tin CI liên quan mà không buộc developer thao tác trực tiếp trên toàn bộ mô hình CMDB.

### 14.3. Hiển thị snapshot cũ như trạng thái live

Nếu dữ liệu runtime được đồng bộ mỗi giờ, không nên gắn nhãn “trạng thái hiện tại” mà không hiển thị timestamp. Khi cần độ mới cao, hãy truy vấn nguồn trực tiếp hoặc ghi rõ giới hạn snapshot.

### 14.4. Gộp mọi trạng thái vào một trường

Lifecycle, deployment, runtime readiness, health và incident có ý nghĩa khác nhau. Gộp chúng thành một trường status khiến người dùng không biết service đang deprecated, rollout hay degraded.

### 14.5. Đồng bộ hai chiều không có quy tắc

Nếu catalog và CMDB cùng ghi owner hoặc lifecycle mà không có nguồn có thẩm quyền, dữ liệu có thể bị ghi đè qua lại. Hãy định nghĩa owner của từng trường, chiều đồng bộ và quy trình xử lý xung đột.

### 14.6. Ghép bản ghi bằng tên hiển thị

Tên có thể trùng, đổi hoặc khác giữa repository, CMDB và runtime. Dùng stable ID và mapping có kiểm soát; ghi nhận trường hợp không thể ghép thay vì tự kết luận.

### 14.7. Cho portal quyền rộng để đọc mọi nguồn

Một giao diện thống nhất không có nghĩa mọi người dùng được quyền xem mọi dữ liệu. Tôn trọng quyền nguồn, phân loại dữ liệu và audit ở từng lớp.

## 15. Đo lường chất lượng tích hợp

Có thể đo hiệu quả theo ba nhóm:

| Nhóm | Chỉ số tham khảo |
|---|---|
| Catalog | Tỷ lệ service có owner hợp lệ, metadata đủ, dependency hợp lệ, liên kết còn hoạt động |
| CMDB integration | Tỷ lệ CI được ánh xạ đúng, tỷ lệ quan hệ hợp lệ, thời gian reconciliation và số xung đột dữ liệu |
| Operational status | Độ trễ cập nhật, tỷ lệ truy vấn thành công, tỷ lệ snapshot stale, thời gian tải trạng thái và mức độ khớp với nguồn |
| Trải nghiệm người dùng | Thời gian tìm owner/repository, số lần chuyển công cụ, thời gian xác định dependency và mức hài lòng |
| Quản trị | Tỷ lệ truy cập đúng quyền, số phát hiện dữ liệu nhạy cảm và thời gian xử lý sai lệch |

Không nên chỉ tối ưu số lượng trường hoặc số nguồn đã tích hợp. Một catalog ít trường nhưng có owner, quan hệ và liên kết chính xác có thể hữu ích hơn một catalog chứa nhiều snapshot không rõ nguồn. Hãy đo liệu người dùng có tìm đúng thông tin và hoàn thành công việc nhanh hơn hay không.

## 16. Lộ trình tích hợp thực tế

Một tổ chức có thể triển khai theo từng bước:

1. **Xác định câu hỏi người dùng cần trả lời.** Chọn các tình huống như tìm owner, tìm repository, xem dependency hoặc kiểm tra deployment gần nhất.
2. **Định nghĩa mô hình catalog tối thiểu.** Thống nhất entity, stable ID, owner, lifecycle, system và quan hệ API/dependency.
3. **Xác định CMDB CI cần liên kết.** Chọn class và loại quan hệ thực sự giúp phân tích cấu hình hoặc thay đổi.
4. **Lập bản đồ nguồn có thẩm quyền.** Chỉ rõ hệ thống nào quản lý từng trường, chiều đồng bộ và quy tắc xung đột.
5. **Tích hợp một nguồn vận hành trước.** Ví dụ deployment result hoặc runtime readiness; ghi timestamp và freshness.
6. **Bổ sung observability và incident.** Hiển thị link hoặc snapshot theo quyền, có fallback khi nguồn lỗi.
7. **Thiết lập reconciliation và chất lượng dữ liệu.** Phát hiện bản ghi trùng, quan hệ mồ côi, owner thiếu và snapshot cũ.
8. **Đo kết quả và mở rộng.** Theo dõi thời gian tìm kiếm, độ tươi, độ chính xác và mức sử dụng trước khi thêm nguồn mới.

Bắt đầu với một domain hoặc một nhóm service giúp kiểm chứng định danh và cách hiển thị trước khi áp dụng toàn tổ chức. Không cần tích hợp mọi nguồn cùng lúc; mỗi nguồn mới nên giải quyết một câu hỏi người dùng đã xác định.

## 17. Nguyên tắc thực hành

- Dùng software catalog làm bản đồ khám phá service, owner, API, dependency và tài liệu.
- Dùng CMDB cho configuration item, tài sản và quan hệ phục vụ quản trị cấu hình, change và ITSM.
- Lấy trạng thái hiện tại từ runtime, deployment, observability hoặc incident system phù hợp với câu hỏi.
- Phân biệt lifecycle, desired state, deployment state, runtime state, health và incident status.
- Định nghĩa nguồn có thẩm quyền theo từng trường; không tuyên bố một hệ thống là nguồn duy nhất cho mọi dữ liệu.
- Dùng stable ID để liên kết service, CI, repository và runtime entity.
- Ghi source, timestamp và freshness cho dữ liệu đồng bộ; không trình bày snapshot cũ như dữ liệu live.
- Bảo toàn ngữ nghĩa quan hệ khi đồng bộ giữa catalog và CMDB.
- Tôn trọng quyền truy cập của từng nguồn và không lưu secret trong catalog.
- Đo chất lượng bằng độ chính xác, độ tươi và khả năng giúp người dùng hoàn thành tác vụ.

Software catalog, CMDB và nguồn trạng thái vận hành bổ sung cho nhau khi mỗi hệ thống giữ đúng vai trò và công bố rõ nguồn dữ liệu. Catalog giúp lập trình viên hiểu phần mềm và tìm đúng nơi làm việc; CMDB giúp tổ chức quản lý configuration item cùng quan hệ; runtime và observability cho biết điều gì đang xảy ra trong hệ thống. Khi IDP kết nối ba góc nhìn qua định danh ổn định, hợp đồng dữ liệu và quyền truy cập phù hợp, người dùng có một điểm khám phá thống nhất mà vẫn có thể kiểm tra trạng thái từ nguồn có thẩm quyền.

