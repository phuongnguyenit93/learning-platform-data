# Xác định phạm vi ảnh hưởng và tài nguyên được phép tác động

## Mục tiêu bài học

Fault injection chỉ có giá trị khi nhóm biết chính xác lỗi sẽ được đưa vào đâu và những thành phần nào được phép chịu tác động. Nếu phạm vi quá rộng hoặc target selector không đủ chặt, một thử nghiệm nhằm kiểm tra khả năng chịu lỗi của một replica có thể vô tình làm gián đoạn cả dịch vụ, ảnh hưởng tenant khác hoặc tác động đến dependency dùng chung.

Phạm vi ảnh hưởng (*blast radius*) mô tả mức độ lan rộng mà một fault có thể gây ra. Danh sách tài nguyên được phép tác động xác định các đối tượng cụ thể mà thử nghiệm được quyền thay đổi. Hai thông tin này cần được xác định trước, kiểm tra trong suốt quá trình chạy và dùng làm điều kiện bắt buộc trước khi áp dụng fault.

Sau bài học, bạn có thể:

- Xác định phạm vi thử nghiệm theo môi trường, dịch vụ, tenant, vùng, workload và thời gian.
- Phân biệt điểm gây lỗi, tài nguyên mục tiêu, dependency và blast radius.
- Lập allowlist tài nguyên với định danh ổn định, owner và giới hạn tác động.
- Nhận diện tài nguyên dùng chung, failure domain và đường lan truyền sang hệ thống khác.
- Thiết kế guardrail, denylist, dry-run, kill switch và giới hạn mở rộng phạm vi.
- Kiểm tra dữ liệu, người dùng và chức năng có thể bị ảnh hưởng trước khi fault bắt đầu.
- Xác minh fault chỉ tác động đúng target và môi trường đã trở lại trạng thái mong đợi sau thử nghiệm.

## 1. Phạm vi ảnh hưởng và blast radius

Phạm vi thử nghiệm là tập hợp các thành phần, dữ liệu, luồng nghiệp vụ và điều kiện vận hành mà một kịch bản được phép tác động. Blast radius là mức ảnh hưởng thực tế hoặc tối đa có thể xảy ra khi fault được áp dụng.

Ví dụ, nhóm muốn kiểm tra khả năng chuyển traffic khi một replica Order Service dừng hoạt động. Phạm vi có thể giới hạn ở một replica trong namespace thử nghiệm, một tenant giả lập và một workload đã định nghĩa. Nếu selector chỉ dựa vào nhãn `app=order`, công cụ có thể chọn tất cả replica Order Service, kể cả replica ở namespace khác. Khi đó, fault vượt phạm vi dự kiến.

### 1.1. Phân biệt các khái niệm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điểm gây lỗi (fault point) | Ta đưa điều kiện bất thường vào đâu? | Kết nối giữa Order API và Inventory Service |
| Tài nguyên mục tiêu (target) | Đối tượng cụ thể nào được phép tác động? | Một pod có UID xác định trong namespace test |
| Phạm vi thử nghiệm (scope) | Bài thử được giới hạn trong những ranh giới nào? | Cluster test, namespace reliability, tenant giả lập |
| Dependency | Thành phần nào có thể bị ảnh hưởng gián tiếp? | Database, broker, identity provider |
| Blast radius | Nếu fault lan truyền, phạm vi lớn nhất có thể bị ảnh hưởng là gì? | Một replica và các request đang được replica đó xử lý |
| Exclusion | Thành phần nào tuyệt đối không được chọn? | Production namespace và database dùng chung |

Không nên dùng tên dịch vụ làm mô tả đầy đủ cho phạm vi. Cần xác định cả tài nguyên cụ thể, đường phụ thuộc và các giới hạn có thể kiểm chứng.

### 1.2. Phạm vi dự kiến và phạm vi thực tế

Trước khi chạy, ghi phạm vi dự kiến (*planned scope*). Trong khi chạy, quan sát phạm vi thực tế (*observed scope*) qua log, metric, trace, trạng thái tài nguyên và event của công cụ fault injection.

Nếu fault tác động đến một target ngoài allowlist, dừng thử nghiệm và xử lý như một sự cố kiểm soát phạm vi. Không đợi đến khi toàn bộ dịch vụ suy giảm mới đánh giá blast radius.

## 2. Xác định ranh giới phạm vi

Một scope rõ ràng cần mô tả nhiều chiều. Chỉ giới hạn theo tên môi trường hoặc tên service thường chưa đủ.

### 2.1. Ranh giới môi trường và triển khai

Ghi rõ:

- Môi trường: local, development, staging, pre-production hoặc test chuyên biệt.
- Cloud account/project/subscription và cluster.
- Region, availability zone, node pool hoặc failure domain.
- Namespace, workload, service, pod/instance và phiên bản triển khai.
- Network segment, gateway, service mesh hoặc đường kết nối liên quan.

Mỗi ranh giới nên có định danh mà công cụ có thể xác minh. Tên hiển thị có thể thay đổi hoặc trùng; ID của account, cluster, namespace và resource thường đáng tin cậy hơn.

### 2.2. Ranh giới nghiệp vụ và traffic

Xác định chức năng nào được đưa vào thử nghiệm:

- Endpoint hoặc operation type cụ thể.
- Tenant, account thử nghiệm hoặc nhóm người dùng giả lập.
- Tỷ lệ traffic được chọn và cách chọn request.
- Workload generator và nguồn phát request.
- Thời điểm bắt đầu, thời lượng fault và thời hạn tự động kết thúc.

Ví dụ, thử nghiệm timeout của Inventory Service có thể chỉ áp dụng với request mang test tenant và header/correlation marker đã quy định. Không nên chỉ dựa vào URL hoặc tên service nếu cùng endpoint phục vụ nhiều nhóm người dùng.

### 2.3. Ranh giới dữ liệu

Ghi rõ dữ liệu nào có thể được tạo, đọc, cập nhật hoặc xóa:

- Dataset, snapshot, schema, bảng, bucket hoặc partition thử nghiệm.
- Tập operation ID và message ID được phép phát sinh.
- Nguồn dữ liệu chuẩn và các bản sao downstream.
- Dữ liệu cá nhân, dữ liệu nhạy cảm hoặc dữ liệu thuộc tenant khác cần loại trừ.
- Cách đối soát, phục hồi và cleanup sau thử nghiệm.

Một fault tại tầng ứng dụng có thể tác động dữ liệu ở nhiều hệ thống. Ví dụ, dừng worker có thể để lại message chưa ack; làm chậm database có thể tạo transaction timeout nhưng commit vẫn xảy ra. Scope phải bao gồm cả các side effect này.

### 2.4. Ranh giới thời gian và cường độ

Scope còn bao gồm thời gian và cường độ được phép:

- Thời điểm bắt đầu và thời điểm hết hạn.
- Thời lượng tối đa của fault.
- Tỷ lệ request, replica hoặc kết nối chịu tác động.
- Giới hạn latency, packet loss, CPU pressure hoặc queue delay được cấu hình.
- Ngưỡng dừng và thời gian tối đa để gỡ fault.

Một fault có target đúng nhưng kéo dài vô hạn vẫn có thể tạo blast radius vượt dự kiến. Mọi fault nên có timeout/TTL độc lập với việc runner còn hoạt động hay không.

## 3. Lập bản đồ dependency và miền lỗi

Để dự đoán blast radius, cần biết target phụ thuộc vào thành phần nào và thành phần nào cùng phụ thuộc vào target. Sơ đồ thành phần và đường gọi là đầu vào quan trọng cho việc chọn scope.

### 3.1. Dependency trực tiếp và gián tiếp

Với mỗi target, lập danh sách:

- Caller trực tiếp có thể nhận timeout hoặc lỗi.
- Dependency trực tiếp mà target gọi.
- Thành phần downstream nhận dữ liệu hoặc message từ target.
- Dịch vụ khác dùng chung database, broker, DNS, identity provider hoặc network path.
- Tác vụ nền có thể tiếp tục chạy sau khi request chính bị hủy.

Đánh dấu dependency bắt buộc, dependency có thể suy giảm và dependency dùng chung. Lỗi ở một dependency chung có thể ảnh hưởng nhiều luồng dù chúng không nằm trong cùng một service.

### 3.2. Failure domain

Failure domain là nhóm tài nguyên có thể cùng chịu tác động từ một sự cố chung. Ví dụ:

- Nhiều replica cùng nằm trên một node.
- Nhiều node dùng chung một rack hoặc zone.
- Nhiều service đi qua cùng gateway hoặc network appliance.
- Database primary và replica cùng phụ thuộc vào một storage system.
- Nhiều workload dùng chung broker, DNS hoặc identity provider.

Khi chọn target, kiểm tra fault có vô tình tác động toàn bộ failure domain không. Dừng một pod có thể chỉ là fault cấp instance; cô lập node có thể ảnh hưởng nhiều pod; tác động zone có thể ảnh hưởng nhiều dịch vụ cùng lúc.

### 3.3. Sơ đồ minh họa phạm vi

```mermaid
flowchart TB
    subgraph TestScope[Phạm vi được phê duyệt]
        Client[Test workload / tenant test]
        Gateway[Test gateway route]
        subgraph App[Order Service - test namespace]
            A[Replica A]
            B[Replica B - target]
        end
        Inventory[Inventory dependency - test endpoint]
        DB[(Test database/schema)]
        Broker[Test topic]
        Client --> Gateway
        Gateway --> A
        Gateway --> B
        A --> Inventory
        B --> Inventory
        A --> DB
        B --> DB
        A --> Broker
        B --> Broker
    end
    Prod[(Production resources)]
    Shared[Shared identity / DNS]
    Gateway -. excluded route .-> Prod
    Inventory --> Shared
```

Trong ví dụ, Replica B là target dự kiến. Test database và topic nằm trong phạm vi quan sát/dữ liệu thử; production resources bị loại trừ. Identity và DNS là dependency dùng chung nên cần đánh giá tác động, dù không phải target được phép gây lỗi.

## 4. Chọn tài nguyên được phép tác động

Danh sách tài nguyên được phép tác động (*allowlist*) là nguồn xác định target có thẩm quyền. Công cụ fault injection chỉ được chọn tài nguyên khớp các điều kiện trong allowlist.

### 4.1. Định danh target ổn định

Ưu tiên các định danh có thể kiểm tra và ít mơ hồ:

- Cloud account/project/subscription ID.
- Cluster ID và namespace UID.
- Kubernetes object UID hoặc pod UID hiện tại.
- VM/instance ID, node ID hoặc database instance ID.
- Resource ARN/URI hoặc ID của queue/topic/bucket.
- Tenant ID hoặc test account ID.
- Network interface, security group hoặc route ID cụ thể.

Label hoặc tag có thể hỗ trợ chọn target, nhưng cần kết hợp với ranh giới cứng như account, cluster, namespace và owner. Label chung như `app=api` có thể khớp nhiều môi trường.

### 4.2. Nội dung của allowlist

Mỗi mục nên có:

| Trường | Ý nghĩa |
|---|---|
| `resource_id` | Định danh chính xác của tài nguyên |
| `resource_type` | Pod, VM, database, queue, network rule... |
| `environment` | Môi trường được phép |
| `owner` | Nhóm chịu trách nhiệm |
| `run_id` | Phiên thử nghiệm sở hữu mục tiêu |
| `allowed_action` | Loại fault được phép áp dụng |
| `max_intensity` | Cường độ tối đa |
| `max_duration` | Thời lượng tối đa |
| `scope_limit` | Số lượng/tỷ lệ tài nguyên tối đa |
| `expires_at` | Thời điểm quyền tác động hết hạn |
| `rollback_ref` | Cách gỡ fault hoặc hoàn nguyên |

Allowlist cần được lưu cùng hồ sơ run để có thể kiểm tra target thực tế so với target đã phê duyệt.

### 4.3. Denylist và quy tắc từ chối mặc định

Denylist nêu rõ các tài nguyên không được chọn, chẳng hạn production account, namespace hệ thống, control plane, database dùng chung hoặc tenant thật. Tuy nhiên, denylist không thay thế allowlist.

Thiết kế an toàn nên từ chối mặc định: chỉ cho phép target khi tất cả điều kiện allowlist đều khớp. Nếu thiếu metadata, không xác minh được owner, resource ID thay đổi hoặc target khớp đồng thời một điều kiện loại trừ, không áp dụng fault.

### 4.4. Quyền sở hữu và phê duyệt

Xác minh ai sở hữu target và ai có quyền cho phép fault. Với tài nguyên dùng chung, cần xác định owner của dependency và người chịu trách nhiệm vận hành. Một worker test có quyền kỹ thuật gọi API không đồng nghĩa mọi tài nguyên mà API có thể truy cập đều thuộc phạm vi được phép.

Ghi lại người/nhóm phê duyệt, mục đích, thời gian hiệu lực và phạm vi. Khi quyền hoặc approval hết hạn, fault phải tự dừng hoặc bị từ chối.

## 5. Phân loại tài nguyên theo loại fault

Mỗi loại fault có cách xác định target và blast radius khác nhau.

| Loại tài nguyên | Ví dụ fault | Ranh giới cần xác minh |
|---|---|---|
| Compute/process | Dừng một instance, pause worker, giới hạn CPU/memory | Instance ID, node, replica count, workload owner |
| Network | Latency, jitter, packet loss, partition | Source/destination, protocol, port, route và vùng mạng |
| Database/storage | Tăng latency, giới hạn connection, failover có kiểm soát | Instance/schema/tenant, replica role, dữ liệu và backup |
| Message broker | Làm chậm consumer, giới hạn publish, ngắt một consumer | Topic/partition/group, message ownership và offset |
| Dependency API | Timeout, lỗi tỷ lệ nhỏ, rate limit | Endpoint, tenant, request class, quota và caller |
| Scheduler/background job | Pause một job hoặc giảm worker | Job ID, schedule, queue và tác vụ phụ thuộc |
| Control plane/configuration | Thay đổi routing, feature flag hoặc policy | Resource ID, version, owner và rollback snapshot |

Không phải mọi tài nguyên đều phù hợp để fault trực tiếp. Với một dependency dùng chung, có thể đưa lỗi vào một proxy hoặc test endpoint cô lập để mô phỏng hành vi thay vì tác động vào dịch vụ thật.

## 6. Đánh giá blast radius trước khi chạy

Trước khi áp dụng fault, dự đoán những thành phần và chức năng có thể bị ảnh hưởng. Dự đoán cần dựa trên dependency map, failure domain, workload và cơ chế bảo vệ hiện có.

### 6.1. Các câu hỏi đánh giá

1. Nếu target mất hoàn toàn, caller nào thất bại?
2. Nếu target chỉ chậm, tài nguyên nào ở caller có thể bị giữ lâu?
3. Có dependency dùng chung nào làm lỗi lan sang dịch vụ khác không?
4. Fault có thể tác động dữ liệu hoặc message ngoài tenant thử không?
5. Có retry, reconnect hoặc failover tự động làm tăng blast radius không?
6. Replica dự phòng có đủ capacity và nằm trong failure domain độc lập không?
7. Có control plane hoặc công cụ điều khiển nào phụ thuộc vào target đang bị fault không?
8. Nếu runner mất kết nối, fault có tự hết hạn và có thể được gỡ độc lập không?

### 6.2. Xếp mức blast radius

Có thể phân loại mức phạm vi để chọn thứ tự thử nghiệm:

| Mức | Phạm vi ví dụ | Điều kiện mở rộng |
|---|---|---|
| R0 — cô lập | Một instance hoặc một tài nguyên giả lập riêng | Baseline, allowlist và rollback đã xác minh |
| R1 — thành phần | Một nhóm replica nhỏ trong namespace test | R0 đạt, telemetry cho thấy không lan ngoài scope |
| R2 — dịch vụ | Một dịch vụ test và dependency được giới hạn | Có bằng chứng cô lập và capacity dự phòng |
| R3 — miền lỗi | Một node pool hoặc zone thử nghiệm | Có phê duyệt rõ, phương án failover và giới hạn tác động |
| R4 — nhiều dịch vụ | Một hành trình liên dịch vụ hoặc nhiều miền lỗi | Kịch bản tổng hợp được đánh giá riêng và có điều phối vận hành |

Các mức chỉ là cách phân loại minh họa, không phải chuẩn chung. Mỗi tổ chức cần đặt tên và giới hạn phù hợp với kiến trúc. Không tự động mở rộng lên mức cao hơn chỉ vì mức thấp đã chạy xong.

### 6.3. Phân tích tác động theo người dùng và nghiệp vụ

Đánh giá không chỉ theo số lượng tài nguyên. Một fault ảnh hưởng một database nhỏ nhưng phục vụ thanh toán có thể nghiêm trọng hơn fault ảnh hưởng nhiều worker cho tác vụ báo cáo không quan trọng.

Ghi rõ:

- Chức năng nghiệp vụ bị ảnh hưởng.
- Tenant hoặc nhóm người dùng có thể thấy lỗi.
- Tỷ lệ traffic dự kiến bị tác động.
- Dữ liệu hoặc giao dịch có thể ở trạng thái chưa xác định.
- SLI/SLO nào có thể suy giảm.
- Hành vi fallback hoặc graceful degradation mong đợi.

## 7. Thiết kế guardrail để giới hạn tác động

Guardrail là các điều kiện kỹ thuật và vận hành ngăn fault vượt quá phạm vi được phép.

### 7.1. Guardrail ở bước chọn target

- Kiểm tra environment/account/cluster trước khi chọn resource.
- Yêu cầu resource ID nằm trong allowlist đang hiệu lực.
- Xác minh owner, run ID, resource type và tag bắt buộc.
- Kiểm tra target không nằm trong denylist.
- Đếm số target sẽ được chọn và so với `max_targets`.
- Dừng nếu selector trả về 0 target hoặc nhiều target hơn dự kiến.

### 7.2. Guardrail ở bước áp dụng fault

- Giới hạn cường độ và thời lượng.
- Áp dụng theo từng đợt nhỏ thay vì đồng loạt.
- Có TTL hoặc tự động hết hạn độc lập với runner.
- Có kill switch nằm ngoài failure domain đang thử.
- Không cho phép thay đổi target sau khi run bắt đầu nếu chưa có bước xác minh lại.
- Ghi event khi fault được yêu cầu, có hiệu lực, thay đổi và được gỡ.

### 7.3. Guardrail trong lúc chạy

Theo dõi các ngưỡng dừng như:

- Error rate, latency hoặc goodput vượt giới hạn.
- Queue depth, message age hoặc retry rate tăng bất thường.
- Capacity của replica còn lại xuống dưới ngưỡng.
- Fault tác động đến target ngoài allowlist.
- SLI của chức năng không thuộc scope bắt đầu suy giảm.
- Telemetry hoặc control channel không còn hoạt động.

Nếu bất kỳ điều kiện dừng nào xảy ra, dừng tạo fault mới, gỡ fault đang hoạt động theo runbook và xác minh trạng thái. Không phụ thuộc duy nhất vào dashboard của chính thành phần đang bị fault.

### 7.4. Kill switch và đường điều khiển độc lập

Kill switch cần nằm ngoài target và failure domain mà thử nghiệm có thể làm gián đoạn. Ví dụ, nếu fault tác động network path của service, lệnh dừng không nên chỉ đi qua đúng network path đó.

Xác minh quyền và đường điều khiển trước khi chạy. Có thể cần TTL, controller độc lập hoặc cơ chế tự khôi phục cấu hình nếu runner mất kết nối.

## 8. Dry-run và xác minh target trước khi gây lỗi

Dry-run hiển thị những tài nguyên sẽ bị tác động mà chưa áp dụng fault. Đây là bước quan trọng để phát hiện selector quá rộng hoặc sai môi trường.

### 8.1. Quy trình dry-run

1. Nạp scope và allowlist của Run ID.
2. Giải quyết selector thành danh sách resource ID cụ thể.
3. Hiển thị environment, owner, resource type và số lượng target.
4. So sánh danh sách với allowlist và denylist.
5. Kiểm tra blast radius dự kiến và dependency liên quan.
6. Xác nhận cường độ, thời lượng, TTL và rollback reference.
7. Lưu kết quả dry-run vào artifact của run.
8. Chỉ cho phép bước apply khi mọi kiểm tra bắt buộc đạt.

Dry-run cần sử dụng cùng logic chọn target với bước apply. Nếu apply tự tính selector theo cách khác, kết quả dry-run không chứng minh được target thực tế.

### 8.2. Kiểm tra lại ngay trước apply

Resource có thể bị thay thế giữa lúc dry-run và lúc apply. Ví dụ, pod được restart và có UID mới nhưng label cũ vẫn khớp selector. Trước apply, đọc lại resource identity và xác minh target vẫn thuộc allowlist.

Nếu resource ID, owner, namespace hoặc version thay đổi, yêu cầu dry-run lại. Không tự động chuyển fault sang resource mới chỉ vì nó có cùng tên hoặc label.

### 8.3. Đếm target và kiểm tra số lượng

Đặt số lượng mục tiêu cụ thể. Ví dụ, kịch bản chỉ cho phép đúng một pod trong một namespace test. Nếu selector trả về hai pod, từ chối apply thay vì tự chọn ngẫu nhiên.

Với thử nghiệm theo tỷ lệ traffic, ghi rõ mẫu số, cách lấy mẫu và giới hạn tối đa. Tỷ lệ 5% trên một tenant thử nghiệm khác với 5% toàn bộ traffic của hệ thống.

## 9. Ví dụ cấu hình scope và allowlist

Ví dụ YAML dưới đây mô tả một thử nghiệm dừng một replica Order Service trong namespace test. Đây là cấu trúc minh họa; tên trường và cú pháp cần điều chỉnh theo công cụ thực tế.

```yaml
experiment:
  id: REL-EXP-2026-021
  run_id: RUN-20261210-0042
scope:
  environment: staging-isolated
  cloud_project_id: project-test-01
  cluster_id: cluster-reliability-01
  namespace: reliability-order
  tenant_ids:
    - tenant-chaos-test
  max_targets: 1
  max_traffic_percent: 10
allowlist:
  - resource_id: pod-uid-7f2a
    resource_type: pod
    owner: order-platform-team
    namespace: reliability-order
    allowed_actions:
      - terminate_one_replica
    max_duration: 60s
    expires_at: "2026-12-10T04:00:00Z"
denylist:
  - resource_id: production-cluster
  - resource_id: shared-payment-database
fault:
  type: instance_unavailable
  target_ref: pod-uid-7f2a
  duration: 30s
  ttl: 60s
guardrails:
  require_dry_run: true
  require_target_count_exact: 1
  stop_if_outside_allowlist: true
  stop_if_test_tenant_mismatch: true
  kill_switch_ref: independent-chaos-controller
  rollback_ref: restore-replica-and-verify-routing
```

Các ID, thời lượng và tỷ lệ chỉ là ví dụ, không phải cấu hình mặc định an toàn. Trước khi chạy thực tế, cần xác minh resource ID hiện hành, quyền phê duyệt, giới hạn môi trường và hành vi của công cụ fault injection.

### 9.1. Vì sao cần cả allowlist và denylist?

Allowlist cho biết chính xác những gì được phép tác động. Denylist bổ sung lớp bảo vệ cho các tài nguyên nhạy cảm hoặc dùng chung. Nếu một tài nguyên vừa khớp allowlist vừa khớp denylist, quy tắc từ chối phải được ưu tiên.

### 9.2. Vì sao cần `max_targets`?

Selector có thể trả về nhiều đối tượng hơn dự kiến do label được tái sử dụng, pod mới được tạo hoặc namespace bị cấu hình sai. Giới hạn số lượng giúp chặn lỗi chọn target trước khi fault được áp dụng.

## 10. Theo dõi phạm vi thực tế khi fault đang chạy

Sau khi apply, tiếp tục xác minh fault chỉ tác động đến target được duyệt.

### 10.1. Bằng chứng tại target

Ghi:

- Resource ID và owner tại thời điểm apply.
- Fault event ID, loại fault, cường độ và TTL.
- Thời điểm yêu cầu, thời điểm có hiệu lực và thời điểm gỡ.
- Trạng thái resource trước, trong và sau fault.
- Kết quả từ công cụ xác nhận target thực tế.

### 10.2. Bằng chứng ngoài target

Quan sát caller, dependency, vùng và tenant có liên quan. Mục tiêu là phát hiện lỗi lan ra ngoài scope, không chỉ xác nhận target đã bị fault.

Theo dõi:

- Availability, latency, goodput và error rate theo tenant/endpoint.
- Replica còn lại, routing và capacity.
- Queue depth, retry, connection pool và replication lag.
- Các service dùng chung có dấu hiệu suy giảm.
- Request hoặc trace không thuộc test tenant nhưng xuất hiện lỗi bất thường.

### 10.3. Khi phát hiện tác động ngoài scope

Nếu quan sát thấy target ngoài allowlist bị tác động hoặc chức năng ngoài phạm vi suy giảm bất thường:

1. Dừng việc mở rộng fault và ngừng tạo fault event mới.
2. Kích hoạt kill switch hoặc quy trình gỡ fault đã chuẩn bị.
3. Xác định resource ID, tenant, service và thời điểm bị ảnh hưởng.
4. Bảo toàn log, metric, trace và fault timeline.
5. Chuyển sang quy trình xử lý sự cố của môi trường.
6. Không tiếp tục thử nghiệm cho đến khi phạm vi và nguyên nhân được làm rõ.

## 11. Xác minh sau khi gỡ fault

Gỡ fault là một sự kiện riêng và cần được xác nhận ở cả target lẫn các thành phần chịu ảnh hưởng.

### 11.1. Xác nhận target và cấu hình

- Fault rule hoặc impairment đã hết hiệu lực.
- Target trở về trạng thái mong đợi hoặc được thay thế theo cơ chế triển khai.
- Routing, replica count và policy khớp trạng thái đã định.
- Không còn override hoặc job điều khiển của run.

### 11.2. Xác nhận chức năng và dữ liệu

- Chạy giao dịch đầu-cuối trong tenant thử nghiệm.
- Kiểm tra operation ID để tìm thao tác timeout hoặc chưa rõ kết quả.
- Đối soát dữ liệu tại nguồn chuẩn và downstream.
- Xác minh message, retry và backlog đã xử lý theo chính sách.
- Đo goodput, latency và availability sau phục hồi.

### 11.3. Xác nhận phạm vi cuối cùng

So sánh danh sách resource thực tế đã bị tác động với allowlist. Ghi riêng mọi tài nguyên được giữ lại để điều tra, mọi deviation và lý do. Tài nguyên không thuộc allowlist không được xem là một sai khác nhỏ; đó là vi phạm phạm vi cần được ghi nhận và xử lý.

## 12. Những sai lầm thường gặp

- **Chỉ giới hạn theo tên service:** selector có thể khớp nhiều môi trường hoặc nhiều replica.
- **Dùng label chung làm định danh duy nhất:** label có thể trùng hoặc thay đổi.
- **Không kiểm tra dependency dùng chung:** fault cục bộ có thể ảnh hưởng nhiều dịch vụ.
- **Không xác định failure domain:** nhiều replica tưởng độc lập nhưng cùng phụ thuộc một node/zone.
- **Chỉ có denylist:** không chứng minh target được chọn là tài nguyên được phép.
- **Không giới hạn số target:** selector rộng có thể tác động hàng loạt.
- **Không có TTL:** fault còn tồn tại khi runner đã dừng hoặc mất kết nối.
- **Dry-run và apply dùng selector khác nhau:** danh sách xem trước không phản ánh target thực tế.
- **Không kiểm tra lại resource identity:** tài nguyên bị thay thế giữa dry-run và apply.
- **Chỉ theo dõi target:** bỏ sót caller, tenant hoặc dependency ngoài scope bị ảnh hưởng.
- **Không có kill switch độc lập:** đường điều khiển bị lỗi cùng target.
- **Không lưu danh sách target thực tế:** không thể chứng minh fault chỉ tác động tài nguyên được duyệt.

## 13. Checklist hoàn thành

- [ ] Đã xác định môi trường, account/project, cluster, namespace và region/zone.
- [ ] Đã xác định chức năng, tenant, workload và traffic được phép tác động.
- [ ] Đã xác định dữ liệu, message và side effect có thể bị ảnh hưởng.
- [ ] Đã lập dependency map và xác định failure domain dùng chung.
- [ ] Đã dự đoán blast radius và phân loại mức tác động.
- [ ] Đã lập allowlist với resource ID, owner, action, intensity, duration và expiry.
- [ ] Đã lập denylist và áp dụng quy tắc từ chối mặc định.
- [ ] Đã kiểm tra approval, quyền truy cập, rollback và kill switch.
- [ ] Dry-run dùng cùng logic chọn target với apply và trả đúng số lượng dự kiến.
- [ ] Đã xác minh lại resource identity ngay trước khi áp dụng fault.
- [ ] Đã theo dõi target và thành phần ngoài target trong suốt fault window.
- [ ] Đã dừng thử nghiệm nếu phát hiện tác động vượt allowlist.
- [ ] Đã gỡ fault, xác minh chức năng/dữ liệu và so sánh target thực tế với allowlist.
- [ ] Đã lưu scope, dry-run result, fault event, deviation và recovery evidence theo Run ID.

Phạm vi ảnh hưởng được kiểm soát khi mỗi target có định danh rõ, nằm trong allowlist còn hiệu lực, có giới hạn về hành động/cường độ/thời lượng và được quan sát trong suốt thử nghiệm. Kết hợp dependency map, denylist, dry-run, kill switch và xác minh sau fault giúp nhóm kiểm tra độ tin cậy mà vẫn biết chính xác tài nguyên nào được phép chịu tác động và phạm vi thực tế có nằm trong giới hạn đã duyệt hay không.
