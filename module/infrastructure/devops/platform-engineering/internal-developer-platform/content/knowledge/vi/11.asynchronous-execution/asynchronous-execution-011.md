# Đối chiếu kết quả công việc với trạng thái thực của tài nguyên đã tạo

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) cho phép lập trình viên gửi yêu cầu tự phục vụ để tạo dịch vụ, cấp môi trường, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nhiều thao tác được thực hiện bất đồng bộ vì cần phối hợp với cloud provider, Kubernetes, hệ thống mạng, kho secret, CI/CD hoặc quy trình phê duyệt. API có thể xác nhận đã tiếp nhận công việc trước khi tài nguyên thực sự sẵn sàng.

Khi workflow báo thành công, điều đó chỉ chứng minh các bước công việc đã đạt điều kiện kết thúc theo cách workflow định nghĩa. Nó chưa luôn chứng minh tài nguyên được tạo đang tồn tại, có cấu hình đúng, sẵn sàng phục vụ hoặc vẫn giữ trạng thái mong muốn. Một request có thể tạo được namespace nhưng workload chưa chạy; một database có thể đã được cấp nhưng chưa kết nối được; một deployment có thể hoàn tất rollout nhưng health check của ứng dụng vẫn thất bại.

Vì vậy, IDP cần đối chiếu kết quả của operation với trạng thái quan sát được từ hệ thống quản lý tài nguyên. Việc xác minh này giúp giao diện hiển thị trạng thái trung thực, tránh thông báo thành công quá sớm và phát hiện trường hợp workflow kết thúc nhưng tài nguyên chưa đạt mục tiêu. Đây là một phần quan trọng của thực thi bất đồng bộ và vận hành nền tảng như một sản phẩm đáng tin cậy.

## 1. Phân biệt trạng thái công việc và trạng thái tài nguyên

Một yêu cầu tự phục vụ thường tạo ra một operation hoặc job. Operation mô tả tiến trình xử lý yêu cầu: đã tiếp nhận, đang chạy, đang chờ, hoàn tất hay thất bại. Tài nguyên được tạo là đối tượng khác, có vòng đời và trạng thái riêng do hệ thống đích quản lý.

Ví dụ, người dùng yêu cầu tạo môi trường development cho dịch vụ `orders-api`. IDP gửi yêu cầu tới workflow engine. Workflow tạo namespace, cấu hình quyền, tạo secret reference và triển khai workload. Khi workflow hoàn tất, trạng thái operation có thể là `SUCCEEDED`. Nhưng Kubernetes có thể vẫn báo một pod đang `Pending`, image pull thất bại hoặc service chưa có endpoint sẵn sàng.

Cần phân biệt ít nhất ba lớp:

- **Request state:** trạng thái yêu cầu từ góc nhìn người dùng, ví dụ submitted, accepted, cancelled hoặc expired.
- **Operation/job state:** trạng thái thực thi các bước điều phối, ví dụ queued, running, waiting, succeeded hoặc failed.
- **Resource state:** trạng thái thực tế của tài nguyên trong hệ thống đích, ví dụ provisioning, ready, degraded, deleting hoặc missing.

Có thể bổ sung lớp **service health** để phản ánh ứng dụng có đáp ứng yêu cầu vận hành hay không. Tài nguyên có thể tồn tại và được provider báo ready nhưng ứng dụng vẫn không khỏe vì lỗi cấu hình hoặc phụ thuộc.

| Lớp trạng thái | Câu hỏi trả lời | Nguồn dữ liệu thường dùng |
|---|---|---|
| Request | Yêu cầu của người dùng đang ở đâu? | Request API hoặc workflow record |
| Operation | Các bước tự động đã thực hiện tới đâu? | Workflow engine/job store |
| Resource | Tài nguyên có tồn tại và đạt trạng thái mong muốn không? | Cloud API, Kubernetes API, database control plane |
| Service health | Dịch vụ có hoạt động đúng theo kiểm tra vận hành không? | Health check, telemetry, synthetic test |

Không nên gộp tất cả vào một trường `status`. Nếu giao diện chỉ hiển thị `Succeeded`, người dùng có thể hiểu nhầm rằng môi trường đã sẵn sàng. Tốt hơn là hiển thị kết quả operation cùng trạng thái tài nguyên và thời điểm xác minh gần nhất.

## 2. Định nghĩa rõ điều kiện hoàn tất của operation

Trước khi thực thi, mỗi loại workflow cần định nghĩa điều kiện nào đủ để xem operation là thành công. Một operation có thể kết thúc khi:

- Hệ thống đích xác nhận đã tạo tài nguyên.
- Tài nguyên có định danh ổn định và có thể truy vấn.
- Các cấu hình bắt buộc đã được áp dụng.
- Trạng thái quan sát đạt điều kiện readiness đã định nghĩa.
- Các kiểm tra sau cấp phát đạt.
- Metadata và liên kết cần thiết đã được ghi nhận vào service catalog.

Không phải tác vụ nào cũng cần đợi ứng dụng đạt health hoàn chỉnh. Ví dụ, một request chỉ tạo repository có thể được xem là thành công khi repository tồn tại, quyền truy cập đúng và metadata đã được đăng ký. Một request cấp cluster namespace có thể kết thúc ở mức namespace sẵn sàng, trong khi việc triển khai ứng dụng là operation riêng.

Do đó, điều kiện hoàn tất phải gắn với loại tài nguyên và mục tiêu của request. Cần phân biệt:

- **Provisioned:** provider đã tạo đối tượng.
- **Configured:** cấu hình bắt buộc đã được áp dụng.
- **Ready:** tài nguyên đáp ứng điều kiện sẵn sàng theo hệ thống đích.
- **Healthy:** kiểm tra sức khỏe của dịch vụ đạt.
- **Available to requester:** người dùng có thể truy cập hoặc sử dụng theo quyền được cấp.

Các mức này không đồng nghĩa. Một VM có thể provisioned nhưng chưa configured; một database có thể ready nhưng tài khoản ứng dụng chưa kết nối được; một endpoint có thể healthy nhưng requester chưa có quyền truy cập.

### Postcondition cần đo được

Postcondition là điều kiện phải đúng sau khi operation hoàn tất. Ví dụ với request tạo môi trường:

- Namespace có tồn tại với đúng tên và cluster.
- Resource quota và network policy được áp dụng.
- Service account có đúng quyền tối thiểu.
- Workload được triển khai với image digest đã yêu cầu.
- Readiness probe đạt trong thời gian quy định.
- Catalog có liên kết tới môi trường và owner.

Postcondition cần được kiểm tra bằng dữ liệu có thẩm quyền, không chỉ dựa trên thông báo thành công của bước trước. Nếu một điều kiện chưa đạt, workflow cần nêu rõ trạng thái đang chờ, lỗi hay cần can thiệp.

## 3. Theo dõi operation bằng định danh ổn định

Khi API tiếp nhận một tác vụ dài, nên trả về request ID hoặc operation ID để người dùng có thể truy vấn tiến độ sau khi kết nối ban đầu kết thúc.

Ví dụ:

~~~http
POST /platform/v1/environment-requests
Content-Type: application/json
Idempotency-Key: env-orders-dev-20261201

{
  "serviceId": "orders-api",
  "environment": "development",
  "profile": "standard"
}
~~~

Phản hồi:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "req-4821",
  "operationId": "op-7392",
  "status": "ACCEPTED",
  "statusUrl": "/platform/v1/operations/op-7392"
}
~~~

Mã `202 Accepted` cho biết hệ thống đã nhận yêu cầu để xử lý; nó không xác nhận tài nguyên đã được tạo. Client có thể truy vấn operation:

~~~http
GET /platform/v1/operations/op-7392
~~~

Phản hồi có thể chứa trạng thái công việc, các bước đã thực hiện, resource reference và kết quả xác minh. Cần giữ định danh operation ổn định xuyên suốt các lần retry hoặc cập nhật trạng thái để portal, CLI và pipeline cùng theo dõi một công việc.

Operation ID không nên bị dùng thay resource ID. Operation mô tả lần thực thi; resource ID xác định tài nguyên tồn tại sau đó. Một operation có thể tạo nhiều tài nguyên, và một tài nguyên có thể được cập nhật bởi nhiều operation khác nhau trong vòng đời.

## 4. Gắn operation với tài nguyên được tạo

Ngay khi hệ thống đích trả về định danh tài nguyên, workflow cần ghi lại mối liên hệ giữa operation và resource. Nếu chỉ lưu tên hiển thị, việc đối chiếu có thể sai khi tên bị đổi, trùng giữa namespace hoặc tái sử dụng sau khi xóa.

Resource reference nên có các trường phù hợp:

- Provider hoặc hệ thống quản lý tài nguyên.
- Loại tài nguyên.
- Định danh ổn định trong hệ thống đích.
- Scope như account, project, region, cluster hoặc namespace.
- Tên hiển thị.
- Service hoặc owner liên quan.
- Operation đã tạo hoặc cập nhật tài nguyên.
- Thời điểm phát hiện và thời điểm xác minh gần nhất.

Ví dụ:

~~~yaml
operation:
  id: op-7392
  requestId: req-4821
  state: SUCCEEDED
  completedAt: "2026-12-01T10:15:00Z"
resources:
  - provider: kubernetes
    kind: Namespace
    id: cluster-a/commerce-dev
    name: commerce-dev
    observedState: ACTIVE
    verifiedAt: "2026-12-01T10:15:04Z"
  - provider: kubernetes
    kind: Deployment
    id: cluster-a/commerce-dev/orders-api
    name: orders-api
    observedState: READY
    verifiedAt: "2026-12-01T10:15:20Z"
~~~

Đây là ví dụ minh họa. Schema thực tế cần phân biệt ID của provider với tên resource, đồng thời không lưu credential hoặc dữ liệu nhạy cảm trong record. Nếu provider trả về ARN, UID hoặc resource URI, nên lưu giá trị ổn định đó và các trường scope cần thiết để truy vấn.

### Một operation có thể tạo nhiều resource

Ví dụ một môi trường có thể bao gồm namespace, quota, service account, secret reference, network policy, deployment và service endpoint. Không nên đánh dấu toàn bộ request thành công chỉ vì một tài nguyên đầu tiên đã tồn tại.

Cần xác định tập tài nguyên bắt buộc và tùy chọn. Nếu một thành phần tùy chọn thất bại, workflow có thể hoàn tất với cảnh báo; nếu một thành phần bắt buộc chưa sẵn sàng, kết quả cần phản ánh chưa hoàn tất hoặc degraded. Cách phân loại phải được công bố theo loại request.

## 5. Đối chiếu desired state với observed state

Trong hệ thống điều phối, cần phân biệt trạng thái mong muốn (desired state) với trạng thái quan sát được (observed state).

- **Desired state:** người dùng hoặc workflow khai báo tài nguyên cần có và cấu hình cần đạt.
- **Observed state:** trạng thái mà provider hoặc controller báo cáo tại thời điểm truy vấn.
- **Reconciliation:** quá trình so sánh hai trạng thái và thực hiện hành động để đưa observed state về desired state khi được phép.

Ví dụ, desired state yêu cầu deployment có ba replica, dùng image digest cụ thể và có resource limit. Observed state có thể chỉ có hai replica ready do thiếu capacity. Operation tạo deployment đã hoàn tất, nhưng resource chưa đạt desired state.

Có thể biểu diễn:

~~~mermaid
flowchart TD
    A[Desired state from request] --> C[Reconciliation and verification]
    B[Observed state from provider] --> C
    C --> D{Matches required postconditions?}
    D -->|Yes| E[Mark resource condition satisfied]
    D -->|Not yet| F[Wait and observe again]
    D -->|Drift or failure| G[Repair, retry or report degraded]
    F --> C
    G --> C
~~~

Không phải mọi khác biệt đều cần tự động sửa. Một số thay đổi có thể do người dùng thực hiện có chủ đích hoặc do policy. Hệ thống cần phân biệt drift được phép, drift cần cảnh báo và drift bắt buộc phải sửa. Nếu không có quyền hoặc không thể tự động sửa an toàn, cần báo owner thay vì liên tục áp đặt cấu hình.

### Desired state phải được phiên bản hóa

Khi request thay đổi, desired state cũng thay đổi. Cần lưu revision hoặc hash của cấu hình mong muốn để biết observed state đang được so sánh với phiên bản nào.

Ví dụ, người dùng đổi profile từ `standard` sang `large` trong lúc workflow chờ capacity. Kết quả kiểm tra của revision trước không chứng minh revision mới đã được áp dụng. Operation cần đánh giá lại điều kiện, cập nhật desired state và chạy lại các postcondition liên quan.

## 6. Hiểu độ trễ nhất quán của hệ thống đích

Nhiều API cấp phát tài nguyên hoạt động theo mô hình eventual consistency. Sau khi API trả về thành công, một lần truy vấn ngay lập tức có thể chưa thấy tài nguyên hoặc vẫn nhận trạng thái cũ.

Các nguyên nhân phổ biến:

- API gateway và control plane cập nhật ở các thời điểm khác nhau.
- Resource controller cần thời gian reconcile.
- Cache hoặc index chưa được cập nhật.
- Sự kiện được truyền qua queue và xử lý trễ.
- Hệ thống đích trả về trạng thái accepted trước khi hoàn tất provisioning.
- Các thành phần phụ thuộc được tạo theo thứ tự và chưa đồng bộ.

Vì vậy, một lần GET trả về `NotFound` ngay sau POST không nhất thiết có nghĩa thao tác tạo thất bại. Nhưng cũng không thể chờ vô hạn hoặc coi mọi lỗi truy vấn là eventual consistency.

Cần phân biệt các phản hồi:

| Kết quả truy vấn | Cách diễn giải | Hành động |
|---|---|---|
| Resource chưa xuất hiện trong khoảng hội tụ cho phép | Có thể đang được tạo | Tiếp tục quan sát theo backoff |
| Resource xuất hiện ở trạng thái provisioning | Đã được tạo một phần hoặc đang tiến hành | Chờ điều kiện tiếp theo |
| Resource đạt trạng thái ready | Provider báo sẵn sàng | Chạy postcondition bổ sung nếu cần |
| Resource ở trạng thái failed/degraded | Có lỗi thực tế | Thu thập reason và xử lý |
| Provider trả lỗi xác thực/phân quyền | Không thể truy vấn đúng | Dừng xác minh và báo lỗi tích hợp |
| Provider không phản hồi | Chưa biết trạng thái thực | Retry có giới hạn, không suy diễn thành thất bại |
| Quá thời gian hội tụ tối đa | Không đạt điều kiện trong thời hạn | Chuyển timeout/degraded và điều tra |

Đội nền tảng nên xác định consistency window hoặc timeout xác minh dựa trên hành vi của provider và loại tài nguyên. Không nên hard-code một khoảng chờ giống nhau cho database, namespace, DNS và workload.

## 7. Xác minh bằng polling, event hoặc kết hợp

Có ba cách phổ biến để biết trạng thái tài nguyên đã thay đổi.

### Polling

Workflow định kỳ gọi API hệ thống đích để đọc trạng thái. Cách này đơn giản, dễ triển khai và không phụ thuộc webhook. Tuy nhiên, polling quá thường xuyên có thể tạo tải, còn polling quá thưa làm chậm phát hiện trạng thái sẵn sàng.

Nên sử dụng:

- Backoff tăng dần giữa các lần truy vấn.
- Jitter để tránh nhiều workflow gọi cùng lúc.
- Timeout và giới hạn số lần thử.
- Chỉ truy vấn các resource còn cần xác minh.
- Dừng polling khi đạt trạng thái terminal hoặc khi request bị hủy.

Ví dụ:

~~~text
Lần 1: sau 2 giây
Lần 2: sau 4 giây
Lần 3: sau 8 giây
Lần 4: sau 16 giây
Các lần tiếp theo: theo giới hạn đã cấu hình
~~~

Đây là lịch minh họa; cần điều chỉnh theo provider, loại tài nguyên và mục tiêu thời gian.

### Event hoặc webhook

Hệ thống đích gửi sự kiện khi resource thay đổi trạng thái. Workflow có thể phản ứng nhanh hơn mà không cần truy vấn liên tục. Tuy nhiên, event có thể bị trễ, trùng, đến sai thứ tự hoặc bị mất do lỗi truyền nhận.

Event nên có resource ID, event ID, thời điểm phát sinh, sequence/version nếu có và trạng thái quan sát. Consumer cần xác thực nguồn, xử lý trùng và kiểm tra trạng thái hiện tại khi event có vẻ cũ hoặc mâu thuẫn.

### Mô hình kết hợp

Một mô hình thực tế là dùng event để đánh thức workflow, sau đó gọi API hệ thống đích để xác minh trạng thái hiện tại. Polling có thể làm cơ chế dự phòng khi event không tới.

Cách này kết hợp tốc độ phản ứng với độ tin cậy của truy vấn trực tiếp. Event được xem là tín hiệu thay đổi; trạng thái đọc từ nguồn có thẩm quyền là cơ sở xác minh cuối cùng.

## 8. Thiết kế vòng xác minh có giới hạn

Một workflow không nên lặp vô hạn khi resource chưa đạt trạng thái mong muốn. Cần định nghĩa vòng xác minh:

1. Nhận resource reference từ bước tạo.
2. Truy vấn hệ thống đích bằng định danh ổn định.
3. Chuẩn hóa trạng thái provider về mô hình chung.
4. Đánh giá các postcondition bắt buộc.
5. Nếu đạt, ghi nhận thời điểm xác minh và kết thúc bước.
6. Nếu còn đang provisioning, chờ theo backoff rồi kiểm tra lại.
7. Nếu thất bại rõ ràng, chuyển sang xử lý lỗi hoặc compensation.
8. Nếu hết thời gian, chuyển operation sang timeout/degraded và thông báo owner.

Cần giới hạn cả thời gian tổng, số lần retry và thời gian của từng lần truy vấn. Retry chỉ phù hợp với lỗi tạm thời như timeout mạng, throttling hoặc trạng thái chưa hội tụ. Lỗi cấu hình, quyền hoặc policy thường cần can thiệp thay vì retry liên tục.

Không nên đánh dấu `SUCCEEDED` chỉ vì hết số lần polling mà không nhận được lỗi rõ ràng. Nếu trạng thái vẫn chưa biết, kết quả phải thể hiện `UNKNOWN`, `TIMED_OUT` hoặc `VERIFYING` theo mô hình của sản phẩm. Không biết không đồng nghĩa thành công.

## 9. Chuẩn hóa trạng thái resource và điều kiện readiness

Mỗi provider có cách biểu diễn trạng thái khác nhau. Kubernetes dùng điều kiện của object và workload; cloud provider có state riêng cho VM, database hoặc network; hệ thống DNS có trạng thái propagation khác. IDP cần chuẩn hóa thành mô hình dễ hiểu mà vẫn giữ lại thông tin nguồn.

Một mô hình resource condition có thể gồm:

- `observedState`: trạng thái tổng quát như pending, provisioning, ready, degraded, failed, deleting, deleted hoặc unknown.
- `conditions`: các điều kiện cụ thể như Available, Ready, Configured hoặc Bound.
- `reason`: mã lý do từ provider hoặc controller.
- `message`: thông tin giải thích đã được làm sạch.
- `observedAt`: thời điểm trạng thái được quan sát.
- `sourceVersion`: generation, resourceVersion hoặc revision của provider nếu có.

Ví dụ:

~~~yaml
resource:
  id: cluster-a/commerce-dev/orders-api
  kind: Deployment
  observedState: DEGRADED
  conditions:
    - type: Available
      status: "False"
      reason: MinimumReplicasUnavailable
    - type: Progressing
      status: "True"
      reason: ReplicaSetUpdated
  observedAt: "2026-12-01T10:16:30Z"
~~~

Không nên ánh xạ máy móc một trạng thái provider thành `READY`. Ví dụ, Kubernetes Deployment có thể tồn tại nhưng chưa đủ available replicas. Một database instance có thể ở trạng thái available nhưng chưa vượt qua kiểm tra kết nối từ workload. Readiness cần dựa trên mục tiêu của loại resource.

### Readiness theo tầng

Có thể xác minh theo nhiều tầng:

1. **Existence:** resource có tồn tại và định danh đúng không?
2. **Configuration:** cấu hình bắt buộc có được áp dụng không?
3. **Provider readiness:** provider báo resource sẵn sàng không?
4. **Connectivity:** thành phần liên quan có kết nối được không?
5. **Application health:** health check hoặc synthetic test có đạt không?
6. **Access:** requester hoặc workload có thể truy cập theo quyền được cấp không?

Một request chỉ nên tuyên bố hoàn tất ở mức đã cam kết. Nếu sản phẩm chỉ hứa tạo resource, không nên ngụ ý đã kiểm thử toàn bộ hành vi nghiệp vụ. Giao diện có thể hiển thị rõ “Đã cấp phát, đang kiểm tra ứng dụng” để người dùng hiểu phần nào đã đạt.

## 10. Xử lý kết quả một phần và nhiều tài nguyên

Một workflow tạo nhiều tài nguyên có thể thành công một phần. Ví dụ namespace và quota đã tạo, nhưng network policy bị từ chối; hoặc database đã provision nhưng secret reference không được tạo.

Không nên chỉ dùng một boolean `success` cho cả workflow. Cần lưu kết quả từng resource và từng bước:

| Thành phần | Kết quả | Ảnh hưởng |
|---|---|---|
| Namespace | Ready | Có thể tiếp tục |
| Resource quota | Applied | Đạt điều kiện |
| Service account | Ready | Đạt điều kiện |
| Network policy | Failed | Điều kiện bảo vệ chưa đạt |
| Deployment | Not started | Phụ thuộc network policy |

Sau khi xảy ra lỗi một phần, workflow cần chọn hành động:

- **Retry:** thử lại bước có lỗi tạm thời.
- **Compensation:** hoàn tác những thay đổi đã thực hiện nếu an toàn.
- **Continue with warning:** tiếp tục nếu thành phần lỗi không bắt buộc và policy cho phép.
- **Manual intervention:** giữ trạng thái degraded và yêu cầu owner xử lý.
- **Cleanup:** xóa tài nguyên tạm hoặc giải phóng reservation không còn cần thiết.

Compensation không luôn tương đương rollback hoàn hảo. Nếu resource đã chứa dữ liệu hoặc được hệ thống khác sử dụng, xóa nó có thể gây mất dữ liệu. Hành động bù cần được thiết kế theo loại tài nguyên và điều kiện an toàn.

## 11. Đảm bảo idempotency và tránh tạo trùng tài nguyên

Khi workflow bị timeout, hệ thống có thể không biết lệnh tạo đã tới provider hay chưa. Retry mù có thể tạo thêm tài nguyên trùng hoặc làm phát sinh chi phí.

Cần sử dụng idempotency key hoặc một định danh tài nguyên xác định từ request. Trước khi tạo lại, workflow nên kiểm tra resource đã tồn tại chưa và có thuộc operation hiện tại không.

Các nguyên tắc:

- Một request ID liên kết với một operation logic.
- Mỗi bước tạo resource có idempotency key riêng hoặc resource name có quy tắc duy nhất.
- Lưu provider resource ID ngay khi nhận được.
- Trước khi retry, truy vấn trạng thái thực tế của resource.
- Không xóa resource chỉ vì không tìm thấy operation record trong một lần đọc.
- Phân biệt resource được tạo bởi request hiện tại với resource có cùng tên do người khác sở hữu.

Ví dụ, nếu lần gọi tạo namespace timeout nhưng provider đã tạo thành công, retry phải tìm namespace theo định danh và xác minh ownership trước khi gửi yêu cầu tạo mới. Nếu namespace tồn tại nhưng owner hoặc metadata không khớp, cần báo conflict thay vì nhận quyền sở hữu một cách tự động.

## 12. Xử lý event trùng, sai thứ tự và trạng thái cũ

Trong hệ thống event-driven, một resource có thể phát nhiều sự kiện. Event `Ready` có thể tới sau event `Failed` dù trạng thái thực đã thay đổi; event cũ có thể tới muộn sau khi resource đã bị xóa.

Để tránh trạng thái bị lùi hoặc sai:

- Dùng event ID để phát hiện sự kiện trùng.
- Dùng sequence number, generation hoặc resourceVersion nếu provider hỗ trợ.
- So sánh thời điểm và phiên bản trước khi cập nhật trạng thái đã lưu.
- Không cho event cũ ghi đè trạng thái mới hơn.
- Khi có mâu thuẫn hoặc thiếu sequence, truy vấn lại provider.
- Lưu event thô hoặc metadata đủ để điều tra theo chính sách audit.

Thời điểm phát sinh event và thời điểm consumer nhận event là hai giá trị khác nhau. Dashboard nên thể hiện `observedAt` hoặc thời điểm đồng bộ gần nhất để người dùng biết dữ liệu có thể trễ.

Nếu provider không cung cấp sequence đáng tin cậy, không nên tự suy ra thứ tự chỉ từ timestamp nếu đồng hồ các hệ thống có thể lệch. Truy vấn trạng thái hiện tại là cách xác nhận phù hợp khi có mâu thuẫn.

## 13. Đối chiếu liên tục sau khi operation kết thúc

Xác minh sau khi tạo không phải điểm kết thúc vĩnh viễn. Resource có thể thay đổi sau đó do người dùng chỉnh sửa, controller khác tác động, autoscaler thay đổi replica, policy cập nhật hoặc provider gặp sự cố.

IDP có thể duy trì reconciliation định kỳ hoặc dựa trên event để phát hiện drift giữa desired state và observed state. Tuy nhiên, cần xác định rõ ai sở hữu trạng thái mong muốn và hành động nào được phép tự động sửa.

Có thể phân loại kết quả đối chiếu:

- **In sync:** trạng thái quan sát phù hợp với desired state.
- **Pending convergence:** thay đổi đã gửi nhưng hệ thống đích chưa hội tụ.
- **Drift detected:** trạng thái thực khác mong muốn.
- **Degraded:** tài nguyên tồn tại nhưng một số điều kiện không đạt.
- **Unknown:** không thể xác minh do hệ thống đích không phản hồi.
- **Orphaned:** tài nguyên còn tồn tại nhưng không tìm thấy owner hoặc operation liên quan.
- **Deleted externally:** tài nguyên bị xóa ngoài workflow quản lý.

Không nên tự động sửa mọi drift. Ví dụ, autoscaler có thể thay đổi số replica trong phạm vi được phép; việc ép số replica trở lại một giá trị cũ sẽ gây xung đột. Với thay đổi ngoài policy hoặc rủi ro bảo mật, có thể cần sửa tự động hoặc cảnh báo owner tùy quy tắc.

## 14. Cập nhật trạng thái cho portal và service catalog

Portal cần hiển thị thông tin phù hợp với người dùng. Không nên để người dùng phải đọc log workflow để biết tài nguyên đã sẵn sàng hay chưa.

Một trang request có thể trình bày:

- Trạng thái operation và bước hiện tại.
- Danh sách resource được tạo.
- Trạng thái observed của từng resource.
- Các điều kiện readiness đã đạt/chưa đạt.
- Thời điểm kiểm tra gần nhất.
- Lỗi hoặc cảnh báo và hướng xử lý.
- Liên kết tới tài nguyên, log, dashboard và runbook.
- Owner và kênh hỗ trợ khi cần can thiệp.

Service catalog có thể lưu resource reference, môi trường, deployment và trạng thái tổng hợp. Nhưng catalog không nên trở thành nguồn sự thật thay thế provider. Nó nên ghi nhận dữ liệu đồng bộ, thời điểm quan sát và nguồn cung cấp.

Nếu lần đồng bộ cuối đã quá cũ, giao diện cần biểu thị trạng thái stale thay vì hiển thị như trạng thái trực tiếp. Khi provider không phản hồi, có thể hiển thị “Chưa xác minh được trạng thái” cùng thời điểm truy vấn cuối.

## 15. Ví dụ: cấp môi trường cho orders-api

Một lập trình viên yêu cầu tạo môi trường development cho `orders-api`. Request được tiếp nhận và operation `op-7392` bắt đầu.

**Bước 1: Tiếp nhận.** IDP xác thực người gửi, kiểm tra policy và tạo operation record. API trả về `202 Accepted` cùng operation ID.

**Bước 2: Provision.** Workflow tạo namespace, quota, service account và network policy. Mỗi tài nguyên được lưu reference ngay khi provider trả về định danh.

**Bước 3: Deploy.** Workflow triển khai ứng dụng với image digest được yêu cầu và cấu hình môi trường. Provider xác nhận Deployment đã được tạo.

**Bước 4: Verify.** Workflow truy vấn Kubernetes để kiểm tra namespace, quota, policy và Deployment. Ban đầu chỉ có hai trong ba replica ready, nên resource condition là `Progressing`, chưa đạt postcondition.

**Bước 5: Observe again.** Workflow chờ theo backoff rồi truy vấn lại. Khi đủ replica ready, service endpoint tồn tại và health check đạt, operation đánh dấu các postcondition bắt buộc đã thỏa mãn.

**Bước 6: Publish result.** IDP cập nhật catalog với environment ID, namespace, deployment ID, image digest và thời điểm xác minh. Portal hiển thị môi trường đã sẵn sàng cùng liên kết tới log và dashboard.

Nếu sau thời gian tối đa vẫn chỉ có hai replica ready, operation có thể kết thúc ở trạng thái degraded hoặc timed out tùy contract. Người dùng thấy nguyên nhân, resource nào đã tạo thành công và bước nào cần xử lý. Hệ thống không báo môi trường hoàn tất chỉ vì lệnh tạo Deployment đã trả về thành công.

## 16. Những sai lầm cần tránh

- **Đồng nhất operation succeeded với resource ready:** workflow có thể xong nhưng tài nguyên chưa hội tụ.
- **Dùng tên resource thay định danh ổn định:** dễ đối chiếu nhầm khi tên trùng hoặc được tái sử dụng.
- **Chỉ kiểm tra một lần ngay sau khi tạo:** eventual consistency có thể khiến trạng thái chưa cập nhật.
- **Polling không giới hạn:** tạo tải và workflow treo vô hạn.
- **Tin event mà không kiểm tra nguồn và thứ tự:** event trùng hoặc cũ có thể làm trạng thái bị lùi.
- **Gộp nhiều resource thành một boolean:** không thể giải thích thành công một phần hoặc cleanup.
- **Retry thao tác tạo mà không idempotency:** có thể tạo tài nguyên trùng.
- **Đánh dấu thành công khi trạng thái không xác định:** không phản hồi không đồng nghĩa tài nguyên sẵn sàng.
- **Không phân biệt ready với healthy:** provider có thể báo sẵn sàng nhưng ứng dụng không hoạt động.
- **Tự sửa mọi drift:** có thể xung đột với autoscaler hoặc thay đổi hợp lệ do owner quản lý.
- **Không lưu thời điểm xác minh:** người dùng không biết dữ liệu trạng thái đã cũ hay mới.
- **Xóa tài nguyên một phần mà không kiểm tra ownership:** có thể gây mất dữ liệu hoặc ảnh hưởng hệ thống khác.

## 17. Đo lường chất lượng xác minh tài nguyên

Đội nền tảng cần đo cả độ tin cậy của workflow và độ chính xác của trạng thái được hiển thị. Một quy trình hoàn tất nhanh nhưng thường báo thành công khi tài nguyên chưa sẵn sàng sẽ làm giảm niềm tin của người dùng.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Provisioning | Thời gian từ accepted đến resource created | Đo tốc độ cấp phát |
| Readiness | Thời gian từ resource created đến ready | Đo thời gian hội tụ |
| Verification | Tỷ lệ operation có postcondition được xác minh | Đo mức độ kiểm chứng |
| Accuracy | Tỷ lệ operation succeeded nhưng resource chưa đạt điều kiện | Phát hiện báo thành công sai |
| Consistency | Thời gian từ provider state change đến IDP observed state update | Đo độ trễ đồng bộ |
| Retry | Số lần retry và tỷ lệ retry thành công | Đánh giá độ ổn định provider |
| Partial failure | Tỷ lệ operation tạo được một phần tài nguyên | Tìm điểm lỗi trong chuỗi |
| Drift | Số resource không còn khớp desired state | Theo dõi trạng thái sau cấp phát |
| Cleanup | Tỷ lệ compensation/cleanup thành công | Đo khả năng xử lý lỗi một phần |
| Experience | Số yêu cầu hỗ trợ vì trạng thái không rõ hoặc sai | Đánh giá trải nghiệm người dùng |

Cần xác định mẫu số và điều kiện áp dụng. Ví dụ, chỉ số thời gian readiness cần phân biệt loại resource; database có thể hội tụ lâu hơn namespace. Tỷ lệ operation succeeded nhưng resource chưa ready cần xác định cửa sổ đo sau khi operation kết thúc và điều kiện readiness tương ứng.

Nên theo dõi cả p50, p90 và p95 để nhận diện nhóm tài nguyên chậm. Có thể phân đoạn theo provider, region, loại môi trường, profile tài nguyên và golden path để xác định nơi cần cải thiện.

## 18. Tiêu chí của một quy trình đối chiếu đáng tin cậy

Một quy trình thực thi bất đồng bộ tốt thường đáp ứng các tiêu chí sau:

- Request, operation và resource có định danh riêng nhưng được liên kết rõ.
- Điều kiện hoàn tất và postcondition được định nghĩa theo loại tài nguyên.
- Workflow ghi resource reference ngay khi provider tạo đối tượng.
- Desired state và observed state được lưu riêng, có revision và thời điểm quan sát.
- Xác minh có xử lý eventual consistency, polling/event và timeout.
- Trạng thái provider được chuẩn hóa nhưng vẫn giữ reason và nguồn gốc.
- Nhiều resource được theo dõi riêng để thể hiện kết quả một phần.
- Retry có giới hạn, idempotency và ownership check.
- Event trùng, cũ hoặc sai thứ tự không làm trạng thái bị lùi.
- Drift sau khi operation kết thúc được phát hiện theo chính sách.
- Portal và catalog hiển thị trạng thái cùng thời điểm xác minh.
- Dashboard đo readiness, accuracy, consistency, retry và cleanup.

Khi đối chiếu kết quả công việc với trạng thái thực của tài nguyên, IDP có thể đưa ra xác nhận dựa trên bằng chứng từ hệ thống đích. Người dùng biết công việc đã hoàn tất tới đâu và tài nguyên có thật sự sẵn sàng hay chưa. Đội nền tảng có thể phát hiện lỗi hội tụ, trạng thái không nhất quán và tài nguyên bị bỏ lại. Nhờ đó, thực thi bất đồng bộ trở nên minh bạch, có thể truy vết và đáng tin cậy hơn.

