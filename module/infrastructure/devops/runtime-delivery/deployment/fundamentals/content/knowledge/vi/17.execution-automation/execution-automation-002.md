# Tự động hóa thực thi

## Khai báo trạng thái mong muốn và thực thi chuỗi lệnh triển khai

Triển khai một ứng dụng thường gồm nhiều thao tác có quan hệ phụ thuộc: xác minh artifact, chuẩn bị cấu hình, kiểm tra môi trường, cập nhật hạ tầng hoặc workload, chờ health check, chuyển traffic và xác minh sau phát hành. Nếu mỗi lần phát hành đều phải chạy các lệnh rời rạc theo trí nhớ, nhóm dễ bỏ sót bước, chạy sai thứ tự hoặc áp dụng cấu hình khác nhau giữa các môi trường.

Tự động hóa thực thi giải quyết vấn đề này bằng cách mô tả trạng thái cần đạt, tổ chức các thao tác thành một chuỗi có thứ tự và điều khiển việc thực thi bằng điều kiện rõ ràng. Hệ thống có thể so sánh trạng thái thực tế với trạng thái mong muốn, lập kế hoạch thay đổi, thực hiện các lệnh cần thiết và xác minh kết quả.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cách tiếp cận này giúp biến quy trình triển khai thành một quy trình có thể lặp lại, kiểm tra, quan sát và truy vết. Mỗi lần chạy cần biết triển khai artifact nào, vào môi trường nào, sử dụng cấu hình nào, các bước nào đã hoàn tất và trạng thái cuối cùng có đạt yêu cầu hay không.

### 1. Trạng thái mong muốn và trạng thái thực tế

Tự động hóa triển khai thường làm việc với hai trạng thái:

- **Desired state (trạng thái mong muốn):** mô tả ứng dụng và môi trường cần có sau khi triển khai. Nó có thể được khai báo trong manifest, file cấu hình, template, repository hạ tầng hoặc tham số của một release.
- **Actual state (trạng thái thực tế):** những gì đang tồn tại trong môi trường đích, được quan sát qua API, control plane, registry, inventory hoặc công cụ kiểm tra.

Ví dụ, desired state mô tả service `orders-api` chạy image digest cụ thể, có ba replica, dùng secret reference của production, mở port 8080 và có readiness probe. Actual state có thể đang chạy image digest cũ với hai replica. Công cụ triển khai so sánh hai trạng thái, xác định các thay đổi cần thực hiện rồi áp dụng.

Desired state cần mô tả những thuộc tính mà nhóm thực sự muốn quản lý. Một số giá trị như Pod IP, timestamp hoặc số lượng replica do autoscaler điều chỉnh có thể là trạng thái động và cần được loại khỏi phần so sánh hoặc giao quyền sở hữu cho controller tương ứng.

| Thành phần | Desired state | Actual state |
|---|---|---|
| Artifact | Image digest hoặc package version cần chạy | Digest/version hiện đang chạy |
| Số bản sao | Replica count hoặc autoscaling policy | Số instance hiện có |
| Cấu hình | Config version, key và reference | Cấu hình đang được workload sử dụng |
| Secret | Resource identifier và identity được phép đọc | Secret version mà workload đã nạp |
| Mạng | Port, route và policy mong muốn | Rule và endpoint thực tế |
| Sức khỏe | Startup/readiness/liveness policy | Trạng thái probe và instance |
| Traffic | Tỷ lệ hoặc backend được phép nhận traffic | Tỷ lệ traffic và endpoint đang hoạt động |

Mục tiêu là có thể trả lời hai câu hỏi: hệ thống hiện đang ở trạng thái nào và cần thay đổi gì để đạt trạng thái được khai báo.

### 2. Declarative và imperative: hai cách điều khiển triển khai

Có hai cách phổ biến để mô tả công việc.

**Imperative (mệnh lệnh):** người vận hành hoặc pipeline chỉ rõ từng thao tác cần thực hiện. Ví dụ: tạo deployment, tăng replica, cập nhật image, chờ rollout, sau đó đổi cấu hình load balancer. Người viết chuỗi lệnh chịu trách nhiệm xác định thứ tự và xử lý từng trạng thái trung gian.

**Declarative (khai báo):** người vận hành mô tả kết quả mong muốn. Công cụ đọc trạng thái hiện tại, tính toán khác biệt và thực hiện các thay đổi cần thiết để hội tụ về desired state. Người viết cấu hình tập trung vào kết quả, còn controller hoặc engine quản lý cách đạt kết quả đó.

| Tiêu chí | Imperative | Declarative |
|---|---|---|
| Mô tả | Các thao tác cần chạy | Trạng thái cần đạt |
| Thứ tự | Người viết chuỗi lệnh xác định | Engine/controller xác định theo dependency và quy tắc |
| Trạng thái hiện tại | Script thường phải tự truy vấn và quyết định | Công cụ so sánh desired với actual state |
| Lặp lại | Cần thiết kế lệnh để chạy lại an toàn | Thường có cơ chế hội tụ và reconciliation |
| Phù hợp | Tác vụ tuần tự, thao tác đặc thù hoặc workflow có nhiều quyết định | Quản lý hạ tầng, workload và cấu hình có trạng thái |
| Rủi ro | Bỏ sót bước hoặc giả định sai trạng thái trước đó | Khai báo sai hoặc quyền sở hữu thuộc tính không rõ có thể khiến controller sửa ngoài ý muốn |

Hai cách không loại trừ nhau. Một pipeline có thể dùng khai báo desired state để quản lý workload, đồng thời gọi các lệnh imperative cho preflight, migration, smoke test hoặc chuyển traffic. Điều quan trọng là xác định nguồn có thẩm quyền cho từng tài nguyên và tránh để nhiều cơ chế cùng sửa một thuộc tính.

### 3. Một bản khai báo triển khai cần chứa gì?

Desired state nên mô tả đủ thông tin để một lần triển khai có thể được tái tạo và đánh giá:

- **Service/application:** tên dịch vụ, thành phần và môi trường đích.
- **Artifact identity:** image digest, package checksum hoặc version bất biến.
- **Configuration:** phiên bản cấu hình hoặc reference đến cấu hình được quản lý.
- **Runtime:** command/entrypoint, port, resource request/limit và biến cấu hình không nhạy cảm.
- **Identity/secrets:** workload identity và secret reference, không chứa giá trị secret.
- **Capacity:** replica count, autoscaling policy hoặc giới hạn tài nguyên.
- **Health:** startup, readiness và liveness checks.
- **Network:** service endpoint, ingress, port và policy liên quan.
- **Rollout:** chiến lược, batch size, traffic weight, thời gian chờ và điều kiện dừng.
- **Dependencies:** migration, database compatibility, service phụ thuộc và điều kiện trước khi triển khai.
- **Verification:** smoke test, metric guardrail và điều kiện xác nhận thành công.

Ví dụ cấu hình khái niệm:

~~~yaml
deployment:
  service: orders-api
  environment: production
  artifact:
    image: registry.example.internal/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  runtime:
    replicas: 3
    port: 8080
    configRef: orders-api-production-v12
    identity: orders-api-prod
    secretRefs:
      - production/orders/database-password
  health:
    startupPath: /health/startup
    readinessPath: /health/ready
    livenessPath: /health/live
  rollout:
    strategy: rolling
    maxUnavailable: 0
    maxSurge: 1
~~~

Đây là schema minh họa, không phải manifest chuẩn của Kubernetes hay nhà cung cấp cụ thể. Trong thực tế, các trường phải theo schema của công cụ đang dùng. Giá trị digest phải là digest artifact đã build và kiểm thử; không dùng tag có thể bị ghi đè làm định danh duy nhất cho release production.

Không đưa password, token hoặc private key vào file desired state. Hãy khai báo identity và secret reference để workload lấy giá trị qua cơ chế được phân quyền. Nếu cấu hình chứa thông tin nhạy cảm, cần bảo vệ repository, state store, log và quyền xem bản plan.

### 4. Desired state phải bất biến theo từng lần phát hành

Một lần chạy triển khai cần gắn với một tập đầu vào xác định:

- Release identifier.
- Artifact digest và source revision.
- Phiên bản desired-state manifest.
- Config reference/version.
- Migration bundle hoặc schema version liên quan.
- Môi trường và region đích.
- Tham số rollout đã được phê duyệt.

Nếu một pipeline lấy tag `latest` hoặc đọc cấu hình thay đổi giữa lúc chạy, hai lần thực thi cùng tên release có thể triển khai nội dung khác nhau. Để có thể tái tạo, nên pin artifact bằng digest, pin hoặc version hóa cấu hình, và lưu lại các tham số thực tế đã dùng.

Tách build khỏi deploy cũng giúp tránh build lại cùng source cho từng môi trường. Một artifact đã được kiểm thử có thể được promote qua staging rồi production; môi trường chỉ cung cấp cấu hình và secret reference phù hợp. Điều này giảm nguy cơ mã chạy ở production khác với mã đã được xác minh trước đó.

### 5. Chuỗi lệnh triển khai và quan hệ phụ thuộc

Một deployment workflow là tập hợp các bước có thứ tự và điều kiện. Một chuỗi đơn giản có thể gồm:

1. Kiểm tra đầu vào và quyền truy cập môi trường.
2. Xác minh artifact, digest và chữ ký nếu có.
3. Lấy khóa triển khai để tránh hai release cùng sửa môi trường.
4. Chạy preflight cho cấu hình, network và dependency.
5. Áp dụng thay đổi schema hoặc chuẩn bị dữ liệu tương thích nếu cần.
6. Cập nhật cấu hình và workload theo desired state.
7. Chờ startup/readiness và kiểm tra instance mới.
8. Chuyển traffic theo chiến lược rollout.
9. Chạy smoke test và đánh giá metric.
10. Hoàn tất release, ghi bằng chứng và giải phóng khóa.

Không phải mọi bước đều phải chạy tuần tự. Ví dụ, xác minh artifact và kiểm tra quyền có thể độc lập; nhưng migration phải hoàn tất trước khi ứng dụng phụ thuộc vào schema mới được rollout. Smoke test cần chạy sau khi endpoint mới sẵn sàng và traffic hoặc route kiểm thử đã được thiết lập.

Hãy biểu diễn dependency thay vì chỉ dựa vào vị trí dòng lệnh. Khi một bước phụ thuộc đầu ra của bước trước, pipeline cần truyền output rõ ràng hoặc kiểm tra điều kiện trước khi chạy tiếp.

### 6. Dùng DAG để mô tả workflow

Với workflow có nhánh độc lập, có thể mô hình hóa dưới dạng directed acyclic graph (DAG). Mỗi node là một tác vụ; cạnh biểu diễn quan hệ phụ thuộc. Một node chỉ được chạy khi tất cả dependency cần thiết đã đạt.

Ví dụ:

~~~mermaid
flowchart TD
    A["Validate release inputs"] --> B["Verify artifact"]
    A --> C["Check environment access"]
    B --> D["Acquire deployment lock"]
    C --> D
    D --> E["Run preflight"]
    E --> F["Prepare compatible schema"]
    F --> G["Apply desired workload state"]
    G --> H["Wait for readiness"]
    H --> I["Shift traffic"]
    I --> J["Smoke test and observe metrics"]
    J --> K["Record release result"]
    K --> L["Release deployment lock"]
~~~

Nếu một node thất bại, các node phụ thuộc phía sau không nên tự động chạy. Pipeline cần ghi rõ node nào đã thành công, node nào bị bỏ qua và node nào thất bại. Với nhánh độc lập, có thể tiếp tục thu thập thông tin chẩn đoán dù một nhánh khác thất bại, nhưng không được để các bước thay đổi production chạy khi điều kiện bắt buộc chưa đạt.

### 7. Precondition, postcondition và gate

Mỗi lệnh triển khai cần có điều kiện trước và điều kiện sau.

- **Precondition:** trạng thái cần có trước khi thực hiện, ví dụ artifact đã được xác minh, môi trường đúng, database tương thích, deployment lock đã được lấy.
- **Postcondition:** trạng thái phải được xác minh sau khi lệnh kết thúc, ví dụ desired digest đang chạy, readiness đạt, endpoint đã cập nhật hoặc migration version đã được ghi.
- **Gate:** quyết định cho phép hoặc ngăn workflow tiếp tục dựa trên các điều kiện và bằng chứng.

Ví dụ, lệnh cập nhật workload có exit code 0 chỉ cho biết công cụ chấp nhận thao tác. Nó chưa chứng minh replica đã khởi động, readiness đã đạt hoặc traffic đã đi đến phiên bản mới. Sau lệnh apply cần có bước đọc lại actual state và chờ điều kiện postcondition.

| Bước | Precondition | Postcondition |
|---|---|---|
| Verify artifact | Release input và registry access hợp lệ | Digest đúng, artifact có thể tải và được tin cậy |
| Run migration | Backup/plan và migration lock đã sẵn sàng | Schema version đạt yêu cầu, migration history nhất quán |
| Apply workload | Schema/config/identity đã sẵn sàng | Workload khai báo đúng image và cấu hình |
| Wait readiness | Instance đã được tạo | Số instance tối thiểu Ready và không vượt timeout |
| Shift traffic | Readiness đạt, stable đủ capacity | Routing phản ánh tỷ lệ mục tiêu |
| Verify release | Traffic đã chuyển và telemetry hoạt động | Smoke test, guardrail và chỉ số nghiệp vụ đạt |

Nếu không thu thập được bằng chứng postcondition, trạng thái nên là UNKNOWN hoặc FAILED theo chính sách. Không nên suy ra PASS chỉ vì command kết thúc mà không báo lỗi.

### 8. Dry-run, plan và diff trước khi áp dụng

Trước khi thay đổi môi trường đích, nên xem trước tác động nếu công cụ hỗ trợ:

- **Dry-run:** mô phỏng hoặc kiểm tra thao tác mà không thực hiện thay đổi thật.
- **Plan:** tính toán các hành động dự kiến dựa trên desired state và actual state.
- **Diff:** hiển thị thuộc tính sẽ được thêm, sửa hoặc xóa.
- **Validation:** kiểm tra cú pháp, schema, policy và tham số đầu vào.

Một plan cần được đánh giá về phạm vi và hậu quả, không chỉ xem có lỗi cú pháp hay không. Đặc biệt chú ý:

- Tài nguyên nào sẽ bị xóa hoặc thay thế.
- Thay đổi có gây downtime hoặc giảm capacity không.
- Secret/config reference có trỏ đúng môi trường không.
- Có thay đổi network hoặc IAM làm mở rộng quyền không.
- Migration có lock hoặc data rewrite lớn không.
- Có tài nguyên stateful hoặc dữ liệu lâu dài bị ảnh hưởng không.
- Thứ tự thực hiện có đáp ứng dependency không.

Plan chỉ có giá trị đối với đầu vào và trạng thái mà nó đã đọc. Nếu actual state thay đổi trước lúc apply, cần refresh hoặc tạo plan mới. Không nên áp dụng một plan cũ khi môi trường đã thay đổi đáng kể.

### 9. Thực thi lệnh một cách an toàn

Khi pipeline gọi shell, CLI hoặc script, cần kiểm soát chính xác chương trình, tham số, working directory và environment.

Các nguyên tắc:

- Gọi executable và truyền arguments theo danh sách riêng khi công cụ hỗ trợ; tránh ghép chuỗi shell từ dữ liệu đầu vào.
- Dùng working directory đã xác định, không phụ thuộc thư mục hiện tại tình cờ của runner.
- Truyền environment cần thiết một cách tường minh và giới hạn biến được kế thừa.
- Kiểm tra exit code của từng lệnh; không bỏ qua lỗi chỉ vì bước sau có thể chạy.
- Đặt timeout cho lệnh có thể treo hoặc chờ dịch vụ.
- Ghi nhận stdout/stderr có chọn lọc, che dữ liệu nhạy cảm và giữ log gắn với run ID.
- Dùng đường dẫn và tên resource đã được xác thực; không để input tùy ý trở thành lệnh thực thi.
- Tránh bật debug trace khi command có thể in token, secret hoặc environment.

Không truyền password, access token hoặc private key trực tiếp trong command line nếu chúng có thể xuất hiện trong process list, shell history hoặc log. Dùng secret store, credential helper, file descriptor hoặc cơ chế identity của nền tảng phù hợp.

Nếu buộc phải dùng shell script, hãy kiểm tra đầu vào, quoting, working directory và cách xử lý lỗi. Trên shell có hỗ trợ, bật chế độ dừng khi lỗi và kiểm tra pipeline exit status; nhưng không nên cho rằng một cờ chung xử lý được mọi lỗi trong command substitution, background process hoặc pipeline nhiều lệnh. Cần kiểm tra hành vi của shell cụ thể.

### 10. Exit code, timeout và phân loại lỗi

Một lệnh thường trả exit code để báo kết quả. Pipeline nên định nghĩa ý nghĩa của các trạng thái:

- **Success:** lệnh hoàn tất và postcondition đạt.
- **Retryable failure:** lỗi tạm thời có thể thử lại, ví dụ rate limit, timeout mạng hoặc control plane tạm thời không phản hồi.
- **Permanent failure:** lỗi cần sửa đầu vào hoặc quyền, ví dụ manifest sai, thiếu permission hoặc artifact không tồn tại.
- **Unknown outcome:** lệnh timeout hoặc kết nối bị ngắt khi chưa biết thao tác đã được áp dụng hay chưa.
- **Cancelled:** workflow bị hủy theo yêu cầu hoặc chính sách.

Timeout không đồng nghĩa thao tác thất bại. Một lệnh apply có thể đã cập nhật tài nguyên ở server nhưng client mất kết nối trước khi nhận kết quả. Khi đó, retry mù quáng có thể lặp side effect hoặc tạo tài nguyên trùng. Hãy đọc lại actual state hoặc operation status trước khi quyết định chạy lại.

Retry nên có giới hạn, exponential backoff và jitter khi phù hợp. Không retry liên tục lỗi xác thực, lỗi cú pháp hoặc policy denial. Với thao tác không idempotent như tạo một giao dịch, phát message hoặc gửi thông báo, cần idempotency key hoặc kiểm tra trạng thái để tránh thực hiện hai lần.

### 11. Idempotency và khả năng chạy lại workflow

Một bước idempotent có thể được thực hiện nhiều lần mà trạng thái cuối vẫn như nhau, miễn các điều kiện đầu vào không đổi. Đây là thuộc tính quan trọng của automation vì pipeline có thể được chạy lại sau lỗi hoặc sau khi runner bị mất.

Ví dụ:

- Đặt replica count về 3 thường idempotent nếu công cụ quản lý desired state.
- Tạo resource với tên cố định và kiểm tra tồn tại trước thường có thể thiết kế idempotent.
- Chạy migration có version history giúp tránh áp dụng lại migration đã hoàn tất.
- Gửi email hoặc tạo một đơn hàng mới thường không idempotent nếu không có khóa chống trùng.

Để hỗ trợ retry an toàn:

- Dùng resource identifier ổn định.
- Lưu operation ID hoặc idempotency key cho tác vụ tạo side effect.
- Kiểm tra actual state trước khi tạo mới.
- Ghi checkpoint sau khi thao tác và postcondition đã xác nhận.
- Tách thao tác có side effect khỏi thao tác chỉ đọc.
- Thiết kế cleanup/compensation cho trường hợp thao tác chỉ hoàn tất một phần.

Không nên chỉ dựa vào việc “lệnh có thể chạy lại” mà không xác định nó tác động lên tài nguyên nào. Một script chạy lại có thể tạo thêm database user, gửi message trùng hoặc xóa một resource mới nếu logic không kiểm tra state.

### 12. Reconciliation: liên tục đưa môi trường về desired state

Trong mô hình declarative, controller có thể chạy vòng lặp reconciliation:

1. Đọc desired state từ nguồn có thẩm quyền.
2. Quan sát actual state.
3. Tính toán phần khác biệt.
4. Áp dụng thay đổi cần thiết.
5. Quan sát lại để xác nhận hội tụ.
6. Lặp lại khi desired hoặc actual state thay đổi.

Reconciliation có thể tự khôi phục một thuộc tính bị sửa ngoài quy trình, ví dụ replica count hoặc image digest. Tuy nhiên, tự động sửa mọi khác biệt không phải lúc nào cũng an toàn. Với tài nguyên stateful, database, network policy hoặc quyền IAM, cần hiểu nguyên nhân drift và đánh giá tác động trước khi controller áp dụng thay đổi.

Mỗi thuộc tính nên có một chủ sở hữu rõ ràng. Nếu autoscaler quản lý replica count, manifest không nên liên tục ghi đè giá trị đó. Nếu Terraform quản lý security group, một script khác không nên thay đổi cùng rule mà không cập nhật nguồn cấu hình chuẩn.

### 13. Kiểm soát đồng thời và khóa môi trường

Hai pipeline chạy cùng lúc trên một môi trường có thể ghi đè nhau hoặc tạo trạng thái trung gian khó hiểu. Ví dụ, release A đang chuyển traffic sang phiên bản mới trong khi release B bắt đầu rollout một digest khác.

Có thể dùng deployment lock hoặc cơ chế concurrency control để giới hạn một workflow thay đổi cùng một service/environment tại một thời điểm.

Một khóa nên gắn với:

- Service và môi trường hoặc resource scope.
- Run ID và release identifier.
- Chủ thể sở hữu khóa.
- Thời điểm bắt đầu và thời hạn/lease.
- Trạng thái workflow và cách giải phóng.

Khóa cần có lease hoặc cơ chế thu hồi để không bị giữ vô hạn khi runner crash. Tuy nhiên, timeout của lease phải đủ dài hoặc được gia hạn trong khi workflow còn hoạt động. Nếu một runner cũ vẫn có thể tiếp tục ghi sau khi lease hết hạn, cần fencing token hoặc kiểm tra generation/version để ngăn thao tác stale.

Concurrency control cũng cần xử lý release mới đến khi release cũ đang chạy. Chính sách có thể xếp hàng, hủy run cũ trước khi có thay đổi, hoặc từ chối run mới. Không nên để hai workflow cùng sửa desired state mà không có quy tắc xác định phiên bản nào thắng.

### 14. Quản lý phụ thuộc giữa các bước và tài nguyên

Thứ tự triển khai cần phản ánh dependency thực tế. Một ứng dụng có thể phụ thuộc vào:

- Network route và DNS trước khi truy cập database.
- Secret manager và workload identity trước khi nạp credential.
- Schema expansion trước khi chạy code cần cột mới.
- Service account và IAM policy trước khi workload gọi API.
- Config map hoặc configuration revision trước khi restart instance.
- Readiness trước khi load balancer thêm endpoint.
- Smoke test trước khi tăng traffic.

Một workflow tốt tách các dependency thành precondition có thể kiểm tra. Nếu bước tạo secret reference thất bại, bước deploy workload không nên tiếp tục với cấu hình thiếu. Nếu migration chưa hoàn tất, rollout ứng dụng mới cần dừng ở gate tương ứng.

Với tác vụ độc lập, pipeline có thể chạy song song để giảm thời gian. Nhưng cần tránh song song hóa các bước có thể tranh chấp cùng tài nguyên, cùng database lock hoặc cùng một cấu hình routing.

### 15. Hủy workflow và xử lý trạng thái một phần

Một deployment có thể bị hủy do người vận hành, timeout tổng thể hoặc một guardrail thất bại. Hủy pipeline không có nghĩa các thao tác đã gửi đến hệ thống đích tự động bị đảo ngược.

Khi nhận yêu cầu hủy:

- Ngừng khởi chạy các bước thay đổi mới.
- Chờ hoặc kết thúc tiến trình con theo chính sách.
- Xác định thao tác đang chạy có thể hủy an toàn hay không.
- Đọc lại actual state của tài nguyên đã tác động.
- Xác định bước nào đã hoàn tất, bước nào đang ở trạng thái không rõ.
- Giữ lại log và operation ID để điều tra.
- Chạy compensation hoặc rollback chỉ khi đã xác định trạng thái và điều kiện an toàn.

Ví dụ, nếu traffic đã chuyển 20% sang phiên bản mới và workflow bị hủy trước bước smoke test, hệ thống cần biết tỷ lệ hiện tại rồi quyết định giữ 20%, chuyển về stable hay pause. Không được giả định traffic tự trở về 0% chỉ vì pipeline đã dừng.

### 16. Rollback và compensation trong chuỗi lệnh

Rollback có thể là khôi phục artifact/cấu hình trước; compensation là một thao tác mới để bù lại tác động đã xảy ra. Không phải thao tác nào cũng có thể đảo ngược chính xác.

| Thao tác | Cách phục hồi có thể dùng | Giới hạn |
|---|---|---|
| Cập nhật image | Khôi phục digest trước | Chỉ an toàn nếu schema và dữ liệu còn tương thích |
| Tăng replica | Đặt lại desired count hoặc autoscaling policy | Có thể ảnh hưởng capacity và request đang chạy |
| Chuyển traffic | Đặt routing về stable | Request đã xử lý và side effect không tự mất |
| Thêm schema mở rộng | Thường giữ lại trong giai đoạn rollback | Không nên xóa ngay nếu phiên bản cũ/mới còn phụ thuộc |
| Backfill dữ liệu | Tiếp tục, sửa sai lệch hoặc chạy migration bù | Dữ liệu đã biến đổi có thể không đảo ngược |
| Gửi message | Dùng message bù hoặc xử lý idempotent | Consumer có thể đã thực hiện side effect |
| Tạo tài nguyên | Xóa tài nguyên nếu chưa có consumer và không chứa state cần giữ | Xóa nhầm tài nguyên stateful có thể gây mất dữ liệu |

Nên xác định rollback/compensation plan trong lúc thiết kế workflow, không đợi đến khi production gặp lỗi mới tìm cách đảo ngược. Với mỗi bước có side effect, ghi rõ trạng thái cần đọc, thao tác phục hồi và điều kiện không được tự động rollback.

### 17. Ví dụ chuỗi triển khai orders-api

Giả sử nhóm phát hành `orders-api` với image digest mới vào production. Workflow cần kiểm tra artifact, cấu hình, database compatibility, rollout và traffic.

**Đầu vào:** release ID, image digest, config version, môi trường production và rollout policy đã được phê duyệt.

**Bước 1 — Validate:** kiểm tra các trường bắt buộc, định dạng digest, tên môi trường và policy. Nếu release không có artifact identity bất biến, workflow dừng.

**Bước 2 — Verify artifact:** tải metadata từ registry, xác minh digest và chữ ký theo policy. Không build lại image trong bước deploy.

**Bước 3 — Lock:** lấy khóa cho `orders-api/production`; nếu có release khác đang thay đổi service, workflow xếp hàng hoặc dừng theo chính sách.

**Bước 4 — Preflight:** kiểm tra DNS, network, database, secret reference, workload identity và capacity. Các dependency bắt buộc phải đạt.

**Bước 5 — Prepare data:** xác nhận schema đã được expand và tương thích với cả phiên bản cũ lẫn mới. Nếu cần migration, chạy migration job riêng và kiểm tra postcondition.

**Bước 6 — Apply desired state:** cập nhật image digest, config reference, identity, replica policy và health probes. Công cụ tạo hoặc cập nhật workload theo manifest.

**Bước 7 — Wait readiness:** chờ đủ replica mới Ready trong timeout. Nếu readiness không đạt, không chuyển traffic và bắt đầu quy trình xử lý lỗi.

**Bước 8 — Shift traffic:** chuyển tỷ lệ nhỏ đến phiên bản mới, sau đó tăng theo các bước đã định. Mỗi bước cần xác minh routing thực tế.

**Bước 9 — Verify:** chạy smoke test, kiểm tra error rate, latency, database pool và tỷ lệ tạo đơn thành công. Nếu guardrail thất bại, pause và chuyển traffic về stable theo runbook.

**Bước 10 — Record:** lưu release digest, config version, kết quả từng gate, tỷ lệ traffic, metric và trạng thái cuối. Giải phóng deployment lock.

Workflow không nên coi bước 6 thành công là release hoàn tất. Chỉ khi readiness, routing và post-deployment verification đạt thì trạng thái release mới được đánh dấu thành công.

### 18. Ví dụ workflow khai báo kết hợp command sequence

Một file pipeline có thể khai báo thứ tự và gate theo cách khái niệm:

~~~yaml
workflow:
  name: deploy-orders-api
  target:
    service: orders-api
    environment: production
  inputs:
    artifactDigest: required
    configVersion: required
  steps:
    - id: validate
      command: validate-release-inputs
    - id: verify-artifact
      needs: [validate]
      command: verify-artifact-digest
    - id: acquire-lock
      needs: [verify-artifact]
      command: acquire-environment-lock
    - id: preflight
      needs: [acquire-lock]
      command: check-target-environment
    - id: prepare-data
      needs: [preflight]
      command: verify-compatible-schema
    - id: apply
      needs: [prepare-data]
      command: apply-desired-state
    - id: wait-ready
      needs: [apply]
      command: wait-for-readiness
    - id: verify
      needs: [wait-ready]
      command: run-post-deployment-checks
    - id: record
      needs: [verify]
      command: record-release-result
~~~

Đây là cấu trúc minh họa; một pipeline engine thực tế có cú pháp riêng cho dependencies, outputs, secrets, retries, timeout và cleanup. Không nên thực thi trực tiếp các giá trị `command` từ một file không tin cậy. Cấu hình workflow phải được review, giới hạn quyền và chỉ gọi các command đã được kiểm soát.

Trong triển khai thực tế, bước giải phóng lock cần chạy cả khi workflow thất bại hoặc bị hủy. Có thể dùng finally/finalizer hoặc lease tự hết hạn, đồng thời lưu trạng thái nếu cleanup không thực hiện được.

### 19. Quan sát tiến độ và lưu bằng chứng

Một workflow có thể chạy nhiều phút hoặc nhiều giờ. Người vận hành cần biết nó đang ở bước nào, đã tác động đến tài nguyên nào và điều kiện nào đang chờ.

Mỗi lần chạy nên lưu:

- Run ID, release ID, service và environment.
- Artifact digest, source revision và config version.
- Người hoặc service identity khởi chạy.
- Thời điểm bắt đầu/kết thúc của từng step.
- Command identifier, tham số không nhạy cảm và exit code.
- Precondition/postcondition và kết quả gate.
- Operation ID từ hệ thống đích.
- Retry count, timeout, cancellation và lỗi.
- Tài nguyên đã thay đổi và trạng thái cuối.
- Quyết định promote, pause, abort hoặc rollback.

Log cần có correlation ID để nối pipeline run với sự kiện từ orchestrator, cloud API, load balancer và ứng dụng. Không ghi secret, token hoặc payload nhạy cảm vào log. Nếu command output có thể chứa credential, cần mask hoặc loại bỏ trước khi lưu.

Ngoài log, nên có metric về thời gian triển khai, thời gian chờ readiness, tỷ lệ step thất bại, số lần retry, thời gian lock và tỷ lệ release cần rollback. Các metric này giúp phát hiện workflow chậm dần hoặc một bước thường xuyên gây lỗi.

### 20. Bảo mật và phân quyền cho execution automation

Pipeline triển khai có thể thay đổi workload, network, database và traffic nên là một principal có quyền cao. Quyền cần được giới hạn theo service, môi trường và thao tác.

- Dùng service identity riêng cho từng pipeline hoặc workload.
- Tách quyền build, publish artifact, migration và deploy khi có ranh giới tin cậy khác nhau.
- Chỉ cấp quyền trên resource scope cần thiết.
- Dùng credential ngắn hạn hoặc federation khi có thể.
- Yêu cầu phê duyệt hoặc protected environment cho production theo chính sách.
- Bảo vệ pipeline definition và repository khỏi thay đổi trái phép.
- Xác minh nguồn artifact và digest trước khi deploy.
- Ghi audit cho thay đổi desired state, routing, IAM và database.
- Không để pull request từ nguồn không tin cậy tiếp cận secret production.
- Xử lý runner như môi trường thực thi có quyền: giới hạn network, workspace và thời gian sống credential.

Một workflow chỉ an toàn khi cả file khai báo, command được gọi, runner và danh tính thực thi đều được bảo vệ. Nếu kẻ tấn công sửa pipeline để chạy lệnh tùy ý, quyền của pipeline có thể trở thành đường truy cập production.

### 21. Những sai lầm thường gặp

**Chỉ chạy lệnh và coi exit code 0 là triển khai thành công.** Lệnh có thể chỉ xác nhận yêu cầu được chấp nhận. Cần đọc lại actual state và kiểm tra postcondition.

**Dùng tag thay cho artifact digest.** Tag có thể bị trỏ sang image khác. Gắn release với digest bất biến để tái tạo và truy vết.

**Ghép dữ liệu đầu vào vào chuỗi shell.** Có thể gây lỗi quoting hoặc command injection. Truyền arguments có cấu trúc và xác thực input.

**Không kiểm tra trạng thái sau timeout.** Lệnh có thể đã áp dụng ở server dù client không nhận kết quả. Đọc operation status/actual state trước khi retry.

**Retry mọi lỗi.** Lỗi policy hoặc cấu hình không tự hết khi retry; thao tác không idempotent có thể tạo side effect trùng. Phân loại lỗi và đặt retry limit.

**Không khóa môi trường.** Hai release có thể ghi đè nhau. Dùng concurrency policy, lock hoặc fencing token.

**Nhiều công cụ cùng sở hữu một thuộc tính.** Controller và script có thể liên tục sửa qua lại. Xác định một nguồn có thẩm quyền cho từng thuộc tính.

**Không xử lý workflow bị hủy.** Pipeline dừng nhưng traffic, migration hoặc tài nguyên có thể ở trạng thái trung gian. Đọc lại actual state và chạy compensation phù hợp.

**Đưa secret vào manifest hoặc log.** Secret có thể bị lưu trong Git, artifact, pipeline history hoặc log. Chỉ lưu reference và dùng identity được phân quyền.

**Bỏ qua dry-run và diff.** Một apply có thể xóa hoặc thay thế tài nguyên ngoài dự kiến. Review plan và kiểm tra thay đổi có tác động lớn.

**Đánh dấu release thành công quá sớm.** Workload có thể đã cập nhật nhưng chưa Ready hoặc traffic chưa chuyển. Chỉ hoàn tất sau khi các gate và kiểm tra sau phát hành đạt.

### 22. Danh sách kiểm tra thiết kế execution workflow

Trước khi dùng automation để thay đổi môi trường đích, nhóm nên xác nhận:

- [ ] Desired state mô tả artifact, cấu hình, identity, capacity, health và rollout cần thiết.
- [ ] Artifact được pin bằng digest hoặc định danh bất biến.
- [ ] Mỗi resource/thuộc tính có một nguồn cấu hình có thẩm quyền.
- [ ] Workflow có dependency graph và thứ tự thực thi rõ ràng.
- [ ] Mỗi step có precondition, postcondition, timeout và cách xử lý lỗi.
- [ ] Có dry-run/plan/diff và review trước thay đổi rủi ro cao.
- [ ] Command được gọi với executable, arguments, working directory và environment xác định.
- [ ] Input được xác thực; không ghép dữ liệu không tin cậy vào shell command.
- [ ] Secret chỉ được tham chiếu qua cơ chế an toàn và không xuất hiện trong log.
- [ ] Retry có giới hạn, backoff và phân loại lỗi.
- [ ] Thao tác có side effect có idempotency key hoặc cơ chế kiểm tra trạng thái.
- [ ] Timeout/unknown outcome được xử lý bằng cách đọc lại actual state trước retry.
- [ ] Có deployment lock hoặc concurrency policy cho cùng service/environment.
- [ ] Workflow xử lý cancellation, partial failure và cleanup.
- [ ] Rollback/compensation plan được xác định cho từng bước có side effect.
- [ ] Readiness, traffic shift và post-deployment verification là các gate riêng.
- [ ] Log, metric và audit gắn với run ID, release ID và artifact digest.
- [ ] Release chỉ được đánh dấu hoàn tất khi postcondition và guardrail đạt.

### Kết luận

Tự động hóa thực thi hiệu quả cần kết hợp desired state rõ ràng với chuỗi lệnh có dependency và điều kiện kiểm tra. Mô hình declarative giúp mô tả kết quả cần đạt và hội tụ actual state; các bước imperative xử lý preflight, migration, kiểm thử hoặc điều phối traffic khi cần. Mỗi lần chạy nên gắn với artifact bất biến, có plan/diff, precondition, postcondition, timeout, retry an toàn, khóa môi trường và bằng chứng kiểm toán. Khi workflow biết cách xử lý trạng thái một phần, cancellation và side effect, nhóm có thể triển khai lặp lại mà vẫn kiểm soát được kết quả thực tế ở môi trường đích.
