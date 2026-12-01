# Cho phép nhóm ứng dụng điều chỉnh trong phạm vi được hỗ trợ

Nền tảng thực thi (runtime platform) cung cấp môi trường và các khả năng dùng chung để ứng dụng chạy ổn định: compute, mạng, danh tính workload, lưu trữ, quan sát, triển khai và cơ chế mở rộng. Internal Developer Platform (IDP) giúp nhóm ứng dụng sử dụng các khả năng này qua template, profile và API tự phục vụ. Tuy nhiên, các ứng dụng có nhu cầu khác nhau. Một API xử lý giao dịch cần giới hạn độ trễ; worker nền cần điều chỉnh concurrency; dịch vụ xử lý ảnh có thể cần nhiều CPU hoặc GPU; một ứng dụng nội bộ nhỏ không cần cùng mức tài nguyên với dịch vụ quan trọng.

Nếu nền tảng khóa mọi tham số, nhóm ứng dụng khó đáp ứng nhu cầu thực tế và thường tìm cách tạo đường triển khai riêng. Nếu mở toàn bộ cấu hình runtime, một thay đổi có thể ảnh hưởng đến bảo mật, độ tin cậy, chi phí hoặc các workload khác. Cách tiếp cận phù hợp là công bố **phạm vi điều chỉnh được hỗ trợ**: nhóm ứng dụng được chọn và thay đổi những tham số có ý nghĩa với vận hành ứng dụng, trong giới hạn đã kiểm thử; nền tảng giữ quyền kiểm soát các cấu hình hạ tầng và guardrail bắt buộc.

## 1. Phân định trách nhiệm giữa nhóm ứng dụng và nhóm nền tảng

Nhóm ứng dụng hiểu hành vi, tải và yêu cầu nghiệp vụ của dịch vụ. Nhóm nền tảng hiểu khả năng của runtime, giới hạn hạ tầng, bảo mật và cách vận hành dùng chung. Quyền điều chỉnh cần được phân chia theo nơi có đủ thông tin để đưa ra quyết định.

| Nhóm trách nhiệm | Nhóm ứng dụng | Nhóm nền tảng |
|---|---|---|
| Hành vi ứng dụng | Chọn cấu hình ứng dụng, feature flag, concurrency và timeout theo thiết kế dịch vụ | Cung cấp schema, giới hạn và cách truyền cấu hình |
| Tài nguyên runtime | Chọn profile hoặc request/limit trong khoảng được hỗ trợ | Định nghĩa loại node, quota, giới hạn và chính sách scheduling |
| Mở rộng | Chọn ngưỡng hoặc mục tiêu autoscaling trong phạm vi cho phép | Cung cấp controller, giới hạn tối thiểu/tối đa và bảo vệ năng lực dùng chung |
| Mạng và danh tính | Khai báo nhu cầu kết nối theo hợp đồng | Quản lý network policy, ingress, workload identity và trust boundary |
| Health và rollout | Khai báo readiness, liveness, startup và tiêu chí ứng dụng sẵn sàng | Cung cấp chuẩn probe, rollout controller và cơ chế rollback |
| Quan sát | Chọn dashboard hoặc mức chi tiết phù hợp | Cung cấp metrics, logs, traces, alerting và chuẩn telemetry |
| Ngoại lệ | Giải thích nhu cầu và tác động của dịch vụ | Đánh giá rủi ro, phê duyệt, giới hạn và thời hạn ngoại lệ |

Ranh giới này nên được công bố trong hợp đồng runtime và tài liệu self-service. Người dùng cần biết trường nào được thay đổi, trường nào chỉ đọc, trường nào do nền tảng tự tính và trường nào yêu cầu approval. Khi có sự cố, hai nhóm cũng cần biết ai sở hữu hành động khắc phục.

## 2. Xác định các tham số ứng dụng được phép điều chỉnh

Tham số được mở cho nhóm ứng dụng nên tác động trực tiếp đến hành vi hoặc nhu cầu tài nguyên của workload và có thể kiểm tra bằng schema hoặc policy. Một số nhóm tham số thường gặp:

| Nhóm tham số | Ví dụ | Giới hạn hoặc điều kiện cần công bố |
|---|---|---|
| Runtime profile | `small`, `standard`, `compute-intensive` | Profile được hỗ trợ, loại workload phù hợp và chi phí tương đối |
| CPU và memory | Request, limit hoặc memory class | Min/max, bước tăng, quota và giới hạn theo môi trường |
| Replica | Số instance tối thiểu và tối đa | Giới hạn năng lực, khả năng phân tán và mức sẵn sàng |
| Autoscaling | CPU target, request rate, queue depth | Metric được hỗ trợ, khoảng giá trị, cooldown và giới hạn replica |
| Concurrency | Số request hoặc job đồng thời | Ngưỡng đã kiểm thử, khả năng chịu tải và giới hạn phụ thuộc |
| Timeout và retry | Request timeout, retry count, backoff | Giới hạn để tránh giữ tài nguyên lâu hoặc tạo retry storm |
| Health check | Path, port, initial delay và probe period | Quy tắc an toàn, thời gian tối thiểu/tối đa và semantics của probe |
| Rollout | Max unavailable, surge hoặc tỷ lệ canary | Chính sách deployment và giới hạn ảnh hưởng |
| Logging | Log level hoặc sampling phù hợp | Giới hạn dung lượng, dữ liệu nhạy cảm và retention |

Không phải mọi tham số đều phù hợp để mở. Ví dụ, nhóm ứng dụng có thể chọn `logLevel` trong `info`, `debug` hoặc `warn` ở môi trường phát triển, nhưng không được tự đặt retention của audit log. Nhóm có thể chọn profile tài nguyên, nhưng không tự thay node pool, security group hoặc IAM role dùng chung.

## 3. Dùng runtime profile để đơn giản hóa lựa chọn

Runtime profile đóng gói một tập cấu hình đã được nền tảng kiểm thử. Profile giúp người dùng chọn theo đặc tính workload thay vì phải hiểu từng thông số hạ tầng.

Ví dụ profile minh họa:

| Profile | Đặc điểm | Trường hợp phù hợp |
|---|---|---|
| `small` | Tài nguyên cơ bản, giới hạn chi phí thấp | Dịch vụ nội bộ ít tải, môi trường development |
| `standard` | Cấu hình cân bằng, có autoscaling và quan sát mặc định | API và worker phổ biến |
| `memory-intensive` | Ưu tiên memory, giới hạn CPU và memory được điều chỉnh tương ứng | Cache ứng dụng hoặc xử lý dữ liệu trong bộ nhớ |
| `compute-intensive` | Nhiều CPU hơn và quota riêng | Tác vụ tính toán hoặc xử lý batch |
| `latency-sensitive` | Giới hạn scheduling và autoscaling phù hợp với độ trễ | Dịch vụ cần phản hồi ổn định |

Profile là sản phẩm được quản lý, không chỉ là bí danh cho vài con số. Mỗi profile cần có owner, phiên bản, phạm vi môi trường, giới hạn, giả định tải, yêu cầu quan sát và mức hỗ trợ. Khi profile thay đổi, nền tảng cần công bố tác động đến workload hiện có và cách chuyển phiên bản.

Nhóm ứng dụng có thể chọn profile phù hợp và điều chỉnh thêm một số trường trong phạm vi profile. Nếu cần vượt giới hạn, họ phải chuyển sang profile khác hoặc gửi yêu cầu ngoại lệ. Cách này giúp giữ được khả năng tùy chỉnh mà vẫn duy trì tập lựa chọn đã được kiểm thử.

## 4. Thiết kế hợp đồng cấu hình runtime có kiểu và giới hạn

IDP nên công bố schema cho cấu hình workload. Schema định nghĩa kiểu dữ liệu, trường bắt buộc, giá trị mặc định, enum, khoảng hợp lệ và các trường không được người dùng gửi. Hợp đồng phải được kiểm tra ở phía máy chủ, bất kể yêu cầu đến từ portal, CLI hay API.

Ví dụ một manifest workload rút gọn:

```yaml
apiVersion: platform.example/v1
kind: WorkloadRuntime
metadata:
  serviceId: svc-orders-api
  environment: staging
spec:
  profile: standard
  replicas:
    min: 2
    max: 6
  resources:
    cpuRequest: 500m
    memoryRequest: 512Mi
    memoryLimit: 1Gi
  scaling:
    metric: cpu
    targetUtilization: 65
  health:
    readinessPath: /ready
    livenessPath: /live
  rollout:
    strategy: rolling
```

Đây là cấu trúc minh họa, không phải schema dùng trực tiếp cho mọi nền tảng. Hợp đồng thực tế cần quy định đơn vị, giới hạn theo profile, ý nghĩa từng trường và cách chuyển đổi sang cấu hình runtime. Trường do nền tảng kiểm soát như node selector, service account, network policy hoặc security context không nên được mở tùy ý qua manifest người dùng.

Schema nên từ chối trường không được hỗ trợ thay vì âm thầm bỏ qua. Nếu `replicas.max` vượt quota, API cần trả reason code và giới hạn hợp lệ. Nếu `readinessPath` sai định dạng, lỗi cần chỉ rõ trường cần sửa trước khi tạo hoặc cập nhật workload.

## 5. Áp dụng validation ở nhiều lớp

Validation cấu hình runtime cần được thực hiện trước khi thay đổi workload và cả sau khi render cấu hình cuối cùng.

| Lớp kiểm tra | Mục đích | Ví dụ |
|---|---|---|
| Schema validation | Kiểm tra cấu trúc và kiểu dữ liệu | `replicas.min` là số nguyên dương |
| Profile validation | Đảm bảo tham số phù hợp profile đã chọn | Profile `small` không cho phép memory limit vượt ngưỡng |
| Authorization | Kiểm tra nhóm có quyền thay đổi dịch vụ và môi trường | Developer được sửa workload `dev`, nhưng production cần service owner |
| Policy evaluation | Kiểm tra guardrail tổ chức | Replica max, region, security context và quota đáp ứng policy |
| Rendered configuration | Kiểm tra cấu hình runtime cuối cùng | Pod không chạy privileged và có resource limit bắt buộc |
| Runtime observation | Xác minh workload thực tế đáp ứng mục tiêu | Pod ready, không restart liên tục và không vượt quota |

Không nên chỉ dựa vào validation giao diện. Người dùng có thể gọi API trực tiếp hoặc dùng manifest đã sửa. Điểm thực thi chính sách ở phía máy chủ cần áp dụng cùng quy tắc cho mọi kênh. Kiểm tra rendered configuration cũng quan trọng vì template hoặc controller có thể bổ sung giá trị ngoài payload ban đầu.

## 6. Giữ các guardrail nền tảng không thể bị ghi đè

Guardrail là giới hạn và cấu hình bắt buộc nhằm bảo vệ runtime, dữ liệu và các workload khác. Những trường này thường do nhóm nền tảng sở hữu và cần được áp dụng độc lập với lựa chọn của nhóm ứng dụng.

Các guardrail thường gặp:

- Workload phải chạy với danh tính riêng, quyền tối thiểu và không dùng credential quản trị dùng chung.
- Container không được chạy privileged hoặc truy cập host namespace trừ trường hợp ngoại lệ được phê duyệt.
- Image phải đến từ registry được phép và được kiểm tra theo chính sách chuỗi cung ứng.
- Network access phải tuân theo network policy và phạm vi ingress/egress được duyệt.
- Secret phải được lấy qua cơ chế quản lý bí mật; không nhúng vào image hoặc manifest công khai.
- Resource request/limit, quota và giới hạn replica phải bảo vệ năng lực dùng chung.
- Audit, telemetry và nhãn ownership bắt buộc phải được gắn theo chuẩn.
- Production phải đáp ứng các yêu cầu về health, backup hoặc phục hồi tùy loại dịch vụ.

Nếu một guardrail không thể đáp ứng vì đặc thù ứng dụng, cần có quy trình ngoại lệ. Không nên tạo một trường `disableSecurityChecks` hoặc `skipPlatformDefaults` mà người dùng có thể tự bật. Ngoại lệ phải gắn với tài nguyên, người sở hữu, lý do, người phê duyệt, phạm vi và thời hạn.

## 7. Cho phép điều chỉnh CPU, memory và replica có kiểm soát

CPU, memory và replica là các tham số phổ biến nhất mà nhóm ứng dụng cần điều chỉnh. Chúng ảnh hưởng trực tiếp đến hiệu năng, chi phí và khả năng lập lịch.

**CPU request** giúp scheduler biết workload cần bao nhiêu CPU để được xếp lịch. **CPU limit** giới hạn thời gian CPU mà container có thể sử dụng và có thể dẫn đến throttling. **Memory request** hỗ trợ lập lịch theo nhu cầu bộ nhớ; **memory limit** đặt giới hạn, vượt quá có thể khiến container bị kết thúc do OOM.

Không nên chọn giá trị chỉ dựa trên một lần đo. Nhóm ứng dụng cần quan sát mức sử dụng trong điều kiện tải đại diện, xác định peak, thời gian tăng tải và yêu cầu độ trễ. Nền tảng có thể cung cấp profile ban đầu, dashboard và hướng dẫn điều chỉnh.

Replica tối thiểu và tối đa cần phù hợp với khả năng chịu tải, quota và topology. Một dịch vụ có `min: 1` có thể mất khả năng phục vụ khi instance duy nhất lỗi; một dịch vụ có `max: 1000` có thể làm cạn cluster hoặc phụ thuộc downstream. Mức replica nên bị giới hạn theo environment và profile.

## 8. Cho phép cấu hình autoscaling trong phạm vi hỗ trợ

Autoscaling giúp workload điều chỉnh số instance theo tải. Nhóm ứng dụng hiểu metric phản ánh nhu cầu của mình, nhưng nền tảng cần cung cấp controller, metric adapter, giới hạn và cơ chế bảo vệ.

Các tham số có thể mở gồm:

- Số replica tối thiểu và tối đa.
- Metric mục tiêu như CPU utilization, request rate hoặc queue depth nếu được hỗ trợ.
- Target value và cửa sổ quan sát.
- Scale-up/scale-down behavior và cooldown trong giới hạn đã kiểm thử.
- Quy tắc tránh scale quá nhanh hoặc dao động liên tục.

CPU utilization không phải lúc nào cũng phản ánh đúng tải. Một worker có thể cần scale theo độ dài queue; API có thể cần theo request rate hoặc concurrency. Nếu metric phụ thuộc vào hệ thống ngoài cluster, nền tảng cần quản lý adapter và quyền truy cập metric.

Autoscaling không thay thế thiết kế capacity. Khi replica tăng, database connection, downstream rate limit và chi phí cũng có thể tăng. Nhóm ứng dụng cần kiểm tra rằng ứng dụng có thể chạy nhiều instance an toàn, không phụ thuộc state cục bộ và không tạo hiệu ứng khuếch đại tải.

## 9. Cho phép cấu hình timeout, retry và concurrency an toàn

Timeout, retry và concurrency ảnh hưởng đến độ ổn định của cả dịch vụ lẫn hệ thống phụ thuộc. Nền tảng có thể mở các trường này trong giới hạn nhưng cần hướng dẫn mối quan hệ giữa chúng.

- **Timeout:** giới hạn thời gian chờ một thao tác. Timeout quá dài giữ connection và worker; quá ngắn có thể làm hỏng yêu cầu hợp lệ.
- **Retry:** thử lại lỗi tạm thời. Retry cần giới hạn số lần, backoff và jitter; retry không kiểm soát có thể tạo retry storm.
- **Concurrency:** số công việc xử lý đồng thời. Giá trị cao có thể tăng throughput nhưng làm cạn connection pool, memory hoặc quota downstream.
- **Queue depth:** ngưỡng backlog có thể kích hoạt scaling hoặc cảnh báo, nhưng cần xét tốc độ xử lý và thời gian chờ mục tiêu.

Hợp đồng nên đặt min/max và cung cấp profile mặc định. Với thao tác không idempotent, retry cần có idempotency key hoặc cơ chế chống thực thi trùng. Các giới hạn phải được đánh giá cùng nhau: tăng concurrency mà không tăng connection pool hoặc capacity downstream có thể làm tỷ lệ lỗi tăng.

## 10. Để nhóm ứng dụng cấu hình health check theo hợp đồng

Health check giúp runtime xác định ứng dụng đã sẵn sàng nhận traffic hay cần khởi động lại. Ba loại probe phổ biến trong Kubernetes có mục đích khác nhau:

- **Startup probe:** cho ứng dụng đủ thời gian khởi động trước khi liveness/readiness được đánh giá.
- **Readiness probe:** cho biết instance có thể nhận traffic hay chưa.
- **Liveness probe:** cho biết tiến trình có cần được khởi động lại hay không.

Nhóm ứng dụng nên cung cấp endpoint và hành vi phù hợp với contract. Readiness có thể kiểm tra khả năng phục vụ yêu cầu, nhưng cần cẩn thận khi phụ thuộc vào tất cả downstream. Nếu một dịch vụ phụ trợ tạm thời chậm và readiness của mọi instance cùng thất bại, hệ thống có thể loại toàn bộ instance khỏi load balancer dù chúng vẫn xử lý được một phần yêu cầu.

Liveness không nên thất bại chỉ vì một dependency bên ngoài không sẵn sàng; nếu không, runtime có thể liên tục restart ứng dụng mà không khắc phục được nguyên nhân. Nền tảng có thể cho phép nhóm điều chỉnh path, port, delay và period trong giới hạn, đồng thời cung cấp giá trị mặc định đã kiểm thử.

## 11. Cấu hình rollout mà không làm mất kiểm soát phát hành

Nhóm ứng dụng có thể cần điều chỉnh cách rollout để phù hợp với mức độ quan trọng và đặc tính dịch vụ. Nền tảng có thể cung cấp các chiến lược như rolling update, canary hoặc blue-green dưới dạng lựa chọn được hỗ trợ.

| Tham số rollout | Phạm vi có thể mở | Kiểm soát nền tảng cần giữ |
|---|---|---|
| Strategy | Chọn `rolling`, `canary` hoặc `blue-green` nếu workload hỗ trợ | Controller, quyền triển khai và policy môi trường |
| Max unavailable | Chọn trong giới hạn đã xác định | Không để mất quá nhiều capacity của dịch vụ quan trọng |
| Max surge | Điều chỉnh số instance tạm thời | Quota và giới hạn tài nguyên trong quá trình rollout |
| Canary percentage | Chọn tỷ lệ traffic hoặc instance theo bước | Quy tắc phân phối traffic, metrics và điều kiện dừng |
| Analysis window | Chọn cửa sổ đánh giá trong khoảng hỗ trợ | Metric nguồn, ngưỡng an toàn và quyền rollback |

Không nên cho phép nhóm ứng dụng bỏ qua kiểm tra artifact, policy hoặc approval chỉ vì chọn một chiến lược rollout khác. Canary cần có tiêu chí tiếp tục/dừng dựa trên metrics, error rate hoặc SLO; blue-green cần quản lý việc chuyển traffic và khả năng quay lại phiên bản trước.

## 12. Giữ mạng, danh tính và bảo mật ở lớp nền tảng

Một số cấu hình runtime liên quan trực tiếp đến ranh giới bảo mật. Nhóm ứng dụng có thể khai báo nhu cầu như “dịch vụ cần gọi API thanh toán” hoặc “cần nhận traffic từ gateway”, nhưng nền tảng nên quản lý cách hiện thực hóa bằng network policy, service identity, certificate và ingress controller.

Ví dụ, thay vì cho phép người dùng tự nhập security group ID hoặc mở port tùy ý, IDP có thể cung cấp một lựa chọn kết nối được hỗ trợ như `internal-api` hoặc `approved-external-egress`. Nền tảng ánh xạ lựa chọn đó thành rule cụ thể và kiểm tra policy. Tương tự, người dùng chọn secret reference hoặc workload identity profile; nền tảng cấp quyền tối thiểu theo service và environment.

Các trường nhạy cảm như `privileged`, host networking, hostPath, service account đặc quyền hoặc public ingress cần bị khóa hoặc yêu cầu quy trình ngoại lệ. Nếu mở một tùy chọn, cần có lý do kỹ thuật, giới hạn, audit và người chịu trách nhiệm.

## 13. Hiển thị cấu hình hiệu lực và nguồn gốc giá trị

Khi người dùng thay đổi tham số, họ cần biết giá trị cuối cùng mà runtime sẽ áp dụng. Cấu hình hiệu lực có thể khác payload ban đầu vì profile, policy, default hoặc giới hạn quota đã điều chỉnh một số trường.

IDP nên cung cấp bản tóm tắt gồm:

- Giá trị người dùng đã yêu cầu.
- Giá trị cuối cùng được chấp nhận.
- Nguồn gốc giá trị: user input, profile, platform default hoặc policy.
- Trường bị điều chỉnh hoặc từ chối và lý do.
- Phiên bản schema, profile và policy được áp dụng.
- Thời điểm cấu hình có hiệu lực và request ID.

Không nên âm thầm thay đổi `replicas.max` từ 20 xuống 5 mà không giải thích. Nếu nền tảng tự áp dụng giới hạn, giao diện cần hiển thị giá trị hiệu lực và cho biết người dùng có thể gửi yêu cầu nâng giới hạn theo quy trình nào.

Ví dụ bản tóm tắt:

| Tham số | Giá trị yêu cầu | Giá trị hiệu lực | Nguồn |
|---|---:|---:|---|
| Profile | `standard` | `standard` | Người dùng |
| CPU request | `1000m` | `1000m` | Người dùng trong giới hạn profile |
| Memory limit | `4Gi` | `2Gi` | Policy giới hạn theo môi trường |
| Replica max | `12` | `6` | Quota của project |
| Network mode | `private` | `private` | Cấu hình nền tảng bắt buộc |

## 14. Quản lý phiên bản và tương thích của cấu hình runtime

Schema, profile và runtime controller đều thay đổi. Cần phiên bản hóa hợp đồng và công bố cách thay đổi ảnh hưởng đến workload.

Các nguyên tắc gồm:

- Mỗi schema và profile có version hoặc revision rõ ràng.
- Trường mới cần có default và hành vi tương thích được mô tả.
- Thay đổi ý nghĩa hoặc loại bỏ trường cần migration hoặc phiên bản API mới.
- Profile đã ngừng hỗ trợ phải có thời hạn chuyển đổi và lựa chọn thay thế.
- Workflow ghi lại schema, profile, policy và controller version dùng khi áp dụng cấu hình.
- Thay đổi runtime ảnh hưởng production cần rollout theo đợt và có phương án rollback.

Không nên tự động thay đổi cấu hình của mọi workload chỉ vì profile mặc định đã được cập nhật. Có thể công bố phiên bản mới, kiểm thử với nhóm pilot và để nhóm ứng dụng nâng cấp theo lịch, trừ trường hợp bản vá bảo mật bắt buộc cần quy trình khẩn cấp.

## 15. Phát hiện và xử lý configuration drift

Configuration drift xảy ra khi cấu hình runtime thực tế khác với cấu hình được quản lý trong manifest hoặc IDP. Drift có thể đến từ thao tác trực tiếp trên cluster, controller khác, thay đổi thủ công hoặc một lần triển khai không qua pipeline chuẩn.

Nền tảng cần đối chiếu desired state và observed state, sau đó phân loại:

- **Drift được phép:** thay đổi tạm thời đã được phê duyệt và có thời hạn.
- **Drift cần cảnh báo:** trường không quan trọng lệch khỏi manifest nhưng chưa gây rủi ro ngay.
- **Drift vi phạm policy:** cấu hình làm mất guardrail, mở rộng quyền hoặc vượt giới hạn tài nguyên.

Không phải mọi drift đều nên tự động sửa ngay. Một thay đổi thủ công trong lúc xử lý sự cố có thể cần được giữ tạm thời. Với vi phạm bảo mật hoặc rủi ro nghiêm trọng, nền tảng có thể khóa thao tác tiếp theo, cảnh báo owner và thực hiện remediation theo policy. Nếu tự động reconcile, cần bảo đảm thao tác an toàn, idempotent và có audit.

## 16. Thiết kế quy trình ngoại lệ có thời hạn

Một số workload có yêu cầu đặc biệt vượt khỏi profile chuẩn. Ví dụ, tác vụ xử lý dữ liệu cần memory lớn hơn giới hạn hoặc dịch vụ cần một giao thức mạng chưa có trong danh sách hỗ trợ. Nền tảng nên có quy trình ngoại lệ rõ ràng.

Yêu cầu ngoại lệ nên nêu:

1. Dịch vụ, môi trường và tham số cần vượt giới hạn.
2. Giá trị hiện tại và giá trị đề xuất.
3. Lý do kỹ thuật và bằng chứng tải hoặc kiểm thử.
4. Tác động đến bảo mật, độ tin cậy, năng lực và chi phí.
5. Biện pháp giảm thiểu rủi ro.
6. Người sở hữu, người phê duyệt và thời hạn ngoại lệ.
7. Kế hoạch đánh giá lại hoặc quay về profile chuẩn.

Ngoại lệ cần gắn với đúng workload và môi trường, không trở thành quyền chung của cả nhóm. Khi hết hạn, hệ thống phải nhắc đánh giá, yêu cầu gia hạn hoặc đưa cấu hình về trạng thái chuẩn theo quy trình đã công bố.

## 17. Ví dụ: nhóm ứng dụng điều chỉnh runtime cho API

Nhóm `team-commerce` vận hành `orders-api`. Ban đầu dịch vụ dùng profile `standard`, hai replica, CPU request 500m và memory limit 1Gi. Sau khi quan sát tải giờ cao điểm, nhóm nhận thấy CPU thường xuyên gần ngưỡng và thời gian phản hồi tăng.

Nhóm mở dashboard do nền tảng cung cấp, xác định workload cần thêm CPU và tăng giới hạn replica. Họ cập nhật manifest với CPU request 1000m, replica min 3 và max 6, đồng thời đặt CPU target cho autoscaling trong khoảng được profile hỗ trợ. IDP kiểm tra schema, quota, policy và giới hạn môi trường; hiển thị cấu hình hiệu lực trước khi áp dụng.

Sau rollout, nhóm theo dõi latency, error rate, CPU throttling, memory, replica count và chi phí. Nếu workload không cải thiện hoặc có dấu hiệu gây tải lớn lên database, nhóm điều chỉnh concurrency hoặc rollback cấu hình. Nếu cần vượt max replica do quota, họ gửi ngoại lệ kèm dữ liệu tải và kế hoạch capacity.

Trong toàn bộ quá trình, nhóm ứng dụng tự điều chỉnh những tham số thuộc hợp đồng; nền tảng tiếp tục kiểm soát node pool, network, workload identity, policy và giới hạn cluster. Cách phân chia này giúp nhóm phản ứng với nhu cầu dịch vụ mà không phải tự quản lý hạ tầng dùng chung.

## 18. Đo lường hiệu quả của khả năng tùy chỉnh runtime

Khả năng tùy chỉnh chỉ có giá trị khi giúp dịch vụ đáp ứng nhu cầu tốt hơn mà không làm tăng rủi ro chung. Một số chỉ số nên theo dõi:

- Tỷ lệ yêu cầu cấu hình được chấp nhận ngay lần đầu.
- Số lần nhóm phải gửi ticket hoặc yêu cầu ngoại lệ để điều chỉnh workload.
- Thời gian từ khi thay đổi manifest đến khi cấu hình có hiệu lực.
- Tỷ lệ workload sử dụng profile được hỗ trợ và phiên bản còn hiệu lực.
- Số lần policy từ chối cấu hình và nhóm reason code phổ biến.
- Số drift vi phạm guardrail và thời gian xử lý.
- Tác động của thay đổi đến latency, error rate, availability và chi phí.
- Tỷ lệ rollback hoặc sự cố liên quan đến cấu hình runtime.

Nếu ngoại lệ tăng liên tục cho cùng một nhu cầu, có thể profile hiện tại chưa phản ánh workload thực tế. Nếu policy thường xuyên từ chối một trường, tài liệu hoặc giao diện có thể chưa giải thích giới hạn. Nếu nhiều thay đổi được áp dụng nhưng hiệu năng không cải thiện, nhóm cần xem xét giả thuyết về bottleneck thay vì tiếp tục tăng tài nguyên.

## 19. Mẫu rà soát phạm vi tùy chỉnh runtime

Trước khi mở một tham số mới cho nhóm ứng dụng, nhóm nền tảng nên rà soát:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Tham số giải quyết nhu cầu vận hành nào của ứng dụng? |
| Người sở hữu | Nhóm ứng dụng hay nhóm nền tảng chịu trách nhiệm về giá trị? |
| Hợp đồng | Schema, kiểu, đơn vị, default và giới hạn đã rõ chưa? |
| Profile | Có profile được kiểm thử phù hợp không? |
| Policy | Ai được thay đổi, ở môi trường nào và có cần approval không? |
| Guardrail | Cấu hình nền tảng nào không được ghi đè? |
| Tương tác | Tham số ảnh hưởng đến CPU, memory, network hoặc dependency ra sao? |
| Quan sát | Có metric và dashboard để đánh giá tác động không? |
| Hiệu lực | Người dùng xem được giá trị yêu cầu, giá trị cuối và nguồn gốc không? |
| Phiên bản | Schema/profile thay đổi và migration được quản lý thế nào? |
| Drift | Phát hiện và xử lý cấu hình ngoài luồng ra sao? |
| Ngoại lệ | Ai phê duyệt, thời hạn và kế hoạch quay lại là gì? |

Cho phép nhóm ứng dụng điều chỉnh trong phạm vi được hỗ trợ giúp runtime platform phục vụ nhiều loại workload mà vẫn duy trì chuẩn chung. Khi tham số được công bố rõ, profile đã kiểm thử, policy thực thi ở phía máy chủ và cấu hình hiệu lực có thể truy vết, nhóm ứng dụng có đủ quyền để vận hành dịch vụ của mình còn nhóm nền tảng giữ được an toàn, độ tin cậy và khả năng quản lý của môi trường dùng chung.
