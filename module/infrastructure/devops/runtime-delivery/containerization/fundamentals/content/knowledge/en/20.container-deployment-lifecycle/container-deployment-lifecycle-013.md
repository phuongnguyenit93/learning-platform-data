# Kiểm chứng sau triển khai bằng log, sức khỏe ứng dụng và thao tác nghiệp vụ mẫu

## Bối cảnh và mục tiêu

Một lần triển khai kết thúc thành công ở mức công cụ không đồng nghĩa ứng dụng đã hoạt động đúng. Lệnh docker compose up có thể trả về thành công trong khi tiến trình ứng dụng crash vài giây sau đó. Kubernetes Deployment có thể hoàn tất rollout nhưng một endpoint nghiệp vụ vẫn trả dữ liệu sai. Container có thể ở trạng thái Running nhưng ứng dụng chưa kết nối được database, chưa nạp cấu hình hoặc chưa sẵn sàng nhận traffic.

Kiểm chứng sau triển khai là quá trình thu thập bằng chứng cho thấy phiên bản mới đã được khởi chạy đúng, sẵn sàng phục vụ và thực hiện được những thao tác nghiệp vụ quan trọng. Quy trình cần kết hợp nhiều lớp:

- **Trạng thái triển khai:** đúng image, digest, cấu hình, replica và revision đã được áp dụng.
- **Sức khỏe tiến trình và ứng dụng:** process còn chạy, startup hoàn tất, readiness đạt và dependency quan trọng có thể truy cập.
- **Log:** không xuất hiện lỗi khởi động, lỗi cấu hình, exception hoặc vòng lặp retry bất thường.
- **Metrics:** error rate, latency, traffic, restart, CPU, memory và các chỉ số vận hành nằm trong ngưỡng chấp nhận.
- **Thao tác nghiệp vụ mẫu:** một luồng sử dụng đại diện thực hiện thành công từ đầu đến cuối, có thể kiểm tra kết quả và dọn dữ liệu thử nghiệm an toàn.

Không một tín hiệu riêng lẻ nào đủ để xác nhận toàn bộ hệ thống. Running chỉ cho biết container runtime đang chạy process; healthcheck có thể chỉ kiểm tra một endpoint; log không có lỗi chưa chứng minh request thành công; HTTP 200 cũng chưa chắc dữ liệu nghiệp vụ được ghi đúng.

Bài học thuộc chương **Vòng đời triển khai và cập nhật ứng dụng an toàn** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Xây dựng checklist kiểm chứng sau deploy theo từng lớp.
- Xác nhận đúng image, digest, cấu hình và revision đang chạy.
- Phân biệt trạng thái Running, Started, Ready, Healthy và Available.
- Thiết kế startup, readiness và liveness probe phù hợp.
- Đọc log theo thời điểm, container instance và correlation ID.
- So sánh metrics trước và sau rollout.
- Thực hiện smoke test và thao tác nghiệp vụ mẫu an toàn.
- Kiểm tra kết quả nghiệp vụ thay vì chỉ kiểm tra HTTP status.
- Đặt tiêu chí tiếp tục, tạm dừng hoặc rollback rollout.
- Lưu bằng chứng triển khai và kết quả kiểm chứng để phục vụ hậu kiểm.

## Kiểm chứng sau deploy cần trả lời những câu hỏi nào?

Một quy trình có thể được tổ chức thành năm câu hỏi liên tiếp:

1. **Đúng phiên bản đã được triển khai chưa?** Image reference, digest, cấu hình, secret reference và revision có đúng với release đã phê duyệt không?
2. **Ứng dụng đã khởi động ổn định chưa?** Process có còn chạy, startup có hoàn tất, health và readiness có đạt không?
3. **Ứng dụng có nhận và xử lý traffic đúng không?** Endpoint, network, dependency và error rate có hoạt động bình thường không?
4. **Luồng nghiệp vụ quan trọng có hoàn thành không?** Một thao tác đại diện có tạo ra kết quả đúng, lưu đúng dữ liệu và trả về trạng thái mong đợi không?
5. **Có đủ bằng chứng để tiếp tục rollout không?** Log, metrics, traces, test result và trạng thái hạ tầng có nằm trong ngưỡng chấp nhận không?

Các câu hỏi này đi từ cấu hình và runtime đến hành vi người dùng. Nếu một lớp thất bại, dừng mở rộng rollout và xác định nguyên nhân trước khi chuyển sang lớp tiếp theo.

## Xác nhận phiên bản và trạng thái triển khai

### Kiểm tra image thực tế

Trước tiên xác nhận workload đang chạy image đã được phê duyệt. Với Docker:

    docker ps --no-trunc
    docker inspect api

Có thể trích xuất một số trường:

    docker inspect --format \
      'image={{.Config.Image}} image_id={{.Image}} status={{.State.Status}} started={{.State.StartedAt}}' \
      api

Nếu deployment dùng digest, đối chiếu reference với release record. Tag có thể được di chuyển; vì vậy chỉ nhìn tag hiển thị chưa đủ để xác định nội dung image. Kiểm tra RepoDigests hoặc metadata runtime khi cần.

Với Docker Compose:

    docker compose ps
    docker compose images
    docker compose config

docker compose config cho biết cấu hình sau khi merge và nội suy biến; docker compose images giúp xem image gắn với service; docker inspect xác nhận metadata của container đã tạo.

### Kiểm tra rollout trong Kubernetes

Với Deployment:

    kubectl rollout status deployment/api -n production
    kubectl rollout history deployment/api -n production
    kubectl get deployment api -n production -o wide
    kubectl get pods -n production -l app=api -o wide

rollout status cho biết controller đã hoàn tất điều kiện rollout theo trạng thái Kubernetes. Nó không kiểm tra mọi thao tác nghiệp vụ của ứng dụng.

Kiểm tra image khai báo:

    kubectl get deployment api -n production \
      -o jsonpath='{.spec.template.spec.containers[*].image}'

Kiểm tra imageID của container đang chạy:

    kubectl get pods -n production -l app=api \
      -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'

Đối chiếu Pod template, imageID, revision, ConfigMap/Secret reference và số replica. Nếu một Pod vẫn chạy image cũ trong quá trình rollout, xác định đó là hành vi rolling update bình thường hay rollout bị kẹt.

### Kiểm tra cấu hình runtime

Một release có thể dùng đúng image nhưng sai biến môi trường, port, mount, resource limit hoặc secret reference.

Docker:

    docker inspect api

Kubernetes:

    kubectl get deployment api -n production -o yaml
    kubectl describe pod POD_NAME -n production

Không in giá trị secret ra terminal hoặc log kiểm chứng. Chỉ xác nhận secret reference, key tồn tại và ứng dụng có thể sử dụng credential qua một thao tác được kiểm soát.

## Phân biệt trạng thái process, container và ứng dụng

### Running không đồng nghĩa Ready

Container runtime có thể báo Running ngay sau khi process chính được tạo. Ứng dụng có thể vẫn đang:

- Nạp cấu hình.
- Chạy database migration.
- Khởi tạo cache.
- Thiết lập connection pool.
- Đọc certificate hoặc secret.
- Tải model hoặc dữ liệu khởi tạo.
- Chờ dependency trở nên sẵn sàng.

Nếu traffic được chuyển đến quá sớm, request có thể lỗi dù container đã Running.

### Healthcheck của Docker

Docker hỗ trợ HEALTHCHECK trong Dockerfile hoặc healthcheck cấu hình khi chạy container. Ví dụ:

    HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
      CMD ["/app/healthcheck"]

Healthcheck có thể gọi executable đã có trong image. Với distroless image, không nên giả định có curl, wget hoặc shell để chạy lệnh dạng shell. Có thể dùng một healthcheck binary nhỏ được build cùng ứng dụng hoặc kiểm tra từ bên ngoài.

Xem trạng thái:

    docker inspect --format '{{json .State.Health}}' api

Health status có thể là starting, healthy hoặc unhealthy. Docker đánh dấu trạng thái health nhưng bản thân Docker Engine không tự động restart container chỉ vì healthcheck chuyển sang unhealthy. Chính sách restart chủ yếu phản ứng với việc container process thoát; orchestration hoặc automation bên ngoài có thể có hành vi riêng.

Trong Compose, healthcheck có thể được dùng cùng điều kiện depends_on để điều phối startup. Nó không thay thế việc ứng dụng tự xử lý dependency mất kết nối sau khi đã khởi động.

### Kubernetes startupProbe

startupProbe dành cho ứng dụng cần thời gian khởi động dài. Trong thời gian startup probe chưa thành công, Kubernetes chưa chạy liveness và readiness probe theo hành vi probe lifecycle.

Ví dụ:

    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 30

Cấu hình trên cho phép một khoảng thời gian startup tối đa xấp xỉ 150 giây nếu probe thất bại liên tục theo chu kỳ đã đặt. Cần tính toán dựa trên thời gian khởi động thực tế và tránh đặt ngưỡng quá dài khiến lỗi khởi động bị phát hiện muộn.

### Kubernetes readinessProbe

readinessProbe xác định container có sẵn sàng nhận traffic hay không. Khi readiness thất bại, Pod không được coi là Ready; endpoint controller sẽ loại endpoint không Ready khỏi các endpoint phục vụ Service theo cơ chế Kubernetes.

Ví dụ:

    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      timeoutSeconds: 2
      failureThreshold: 3

Readiness nên kiểm tra khả năng phục vụ request của ứng dụng. Nó có thể xác minh dependency quan trọng nếu ứng dụng thật sự không thể xử lý request khi dependency đó lỗi. Không nên đưa mọi dependency phụ vào readiness nếu điều đó khiến toàn bộ service ngừng nhận traffic khi một tính năng không thiết yếu gặp sự cố.

### Kubernetes livenessProbe

livenessProbe giúp phát hiện process bị treo hoặc ứng dụng không thể tự phục hồi. Khi liveness thất bại đủ số lần, kubelet có thể restart container.

Ví dụ:

    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      timeoutSeconds: 2
      failureThreshold: 3

Liveness không nên phụ thuộc trực tiếp vào database hoặc service bên ngoài nếu sự cố dependency có thể khiến toàn bộ replica bị restart đồng loạt. Restart liên tục không sửa được dependency down và có thể làm sự cố lan rộng.

### Bảng phân biệt probe

| Cơ chế | Câu hỏi | Hành động khi thất bại |
|---|---|---|
| Startup probe | Ứng dụng đã hoàn tất khởi động chưa? | Kubernetes tiếp tục chờ theo ngưỡng; thất bại đủ lần sẽ restart container |
| Readiness probe | Container có nên nhận traffic không? | Pod không Ready và endpoint phục vụ bị loại khỏi traffic thông thường |
| Liveness probe | Ứng dụng có còn hoạt động và có thể tự phục hồi không? | Kubelet restart container sau số lần thất bại quy định |
| Docker healthcheck | Container có vượt qua lệnh kiểm tra sức khỏe không? | Docker cập nhật health status; hành động tiếp theo phụ thuộc runtime/orchestrator/automation |

Probe cần đo một điều kiện có ý nghĩa. Một endpoint luôn trả 200 nhưng không kiểm tra trạng thái ứng dụng có thể tạo cảm giác khỏe giả. Ngược lại, probe quá phức tạp hoặc phụ thuộc quá nhiều dịch vụ có thể đánh dấu workload unhealthy khi chỉ một thành phần phụ bị chậm.

## Kiểm chứng bằng log sau triển khai

### Xác định khoảng thời gian cần xem

Sau rollout, tập trung log theo:

- Thời điểm bắt đầu rollout.
- Thời điểm container hoặc Pod được tạo.
- Thời điểm process bắt đầu.
- Thời điểm readiness đạt.
- Thời điểm bắt đầu nhận traffic.
- Thời điểm chạy smoke test hoặc thao tác nghiệp vụ mẫu.

Dùng timestamp có timezone thống nhất. Nếu hệ thống log tập trung nhận log chậm, phân biệt timestamp do ứng dụng ghi với timestamp collector nhận.

### Docker logs

    docker logs --since 10m --timestamps api
    docker logs --tail 200 --timestamps api
    docker logs --follow --tail 100 api

Nếu container đã restart hoặc bị thay thế, xác định đúng container ID và lần chạy. Tên container có thể được tái sử dụng; log của container cũ không tự động là log của container mới.

Docker logs thường hiển thị stdout/stderr theo logging driver. File log mà ứng dụng tự ghi vào volume cần được thu thập theo cơ chế riêng.

### Kubernetes logs

    kubectl logs POD_NAME -n production -c api --since=10m
    kubectl logs POD_NAME -n production -c api --tail=200
    kubectl logs POD_NAME -n production -c api --previous

--previous lấy log của container instance trước nếu runtime còn giữ. Nếu Pod đã bị xóa hoặc node đã mất, log cục bộ có thể không còn; hệ thống log tập trung giúp giữ lịch sử qua vòng đời Pod.

Xem event liên quan:

    kubectl describe pod POD_NAME -n production
    kubectl get events -n production --sort-by=.lastTimestamp

Tìm các dấu hiệu:

- Configuration missing hoặc invalid.
- Authentication/authorization failure.
- Database connection refused hoặc timeout.
- Migration failed.
- Port bind failure.
- Repeated retry hoặc crash loop.
- Out of memory hoặc process bị SIGKILL.
- Certificate, DNS hoặc secret loading error.
- Lỗi khi xử lý thao tác nghiệp vụ mẫu.

### Structured logs và correlation ID

Log có cấu trúc giúp lọc theo service, version, environment, severity và trace ID. Ví dụ một record:

    {
      "timestamp": "2026-12-01T10:15:30Z",
      "level": "INFO",
      "service": "orders-api",
      "version": "2.4.2",
      "event": "order_created",
      "order_id": "test-order-001",
      "correlation_id": "deploy-check-20261201-01"
    }

Ví dụ trên chỉ minh họa cấu trúc; tránh ghi thông tin cá nhân, credential hoặc toàn bộ payload nhạy cảm. Correlation ID giúp nối request, log và trace trong cùng một lần kiểm thử.

### Log không có lỗi chưa chứng minh thành công

Một ứng dụng có thể không ghi log khi request bị drop ở ingress, bị chặn bởi NetworkPolicy hoặc chưa tới được process. Một số lỗi bị nuốt hoặc chỉ trả mã lỗi mà không log. Do đó, cần kết hợp log với kết quả request, metrics và dữ liệu nghiệp vụ.

Cũng cần theo dõi log rate. Một vòng lặp retry có thể tạo hàng nghìn dòng log nhưng không cải thiện khả năng xử lý request.

## Kiểm chứng bằng metrics và telemetry

### Chỉ số cần theo dõi

Một dashboard sau deploy nên có ít nhất:

| Nhóm | Chỉ số | Điều cần quan sát |
|---|---|---|
| Traffic | Request rate, throughput | Traffic có đến đúng service và replica không? |
| Errors | HTTP 5xx, business failure, exception rate | Lỗi có tăng sau rollout không? |
| Latency | p50, p95, p99 | Độ trễ có vượt SLO hoặc baseline không? |
| Availability | Ready replicas, unavailable replicas | Đủ replica sẵn sàng phục vụ không? |
| Runtime | Restart count, OOMKilled, exit code | Container có restart hoặc bị kill bất thường không? |
| Resources | CPU, memory, throttling | Workload có vượt giới hạn hoặc bị throttling không? |
| Dependency | DB pool, queue lag, cache errors | Dependency có trở thành bottleneck không? |
| Business | Order success, payment authorization, job completion | Thao tác nghiệp vụ có hoàn thành đúng không? |

Không phải mọi ứng dụng đều có sẵn business metrics. Có thể instrument các event nghiệp vụ quan trọng trong ứng dụng hoặc đo từ kết quả của synthetic check.

### So sánh với baseline

Đừng chỉ so sánh metrics với một ngưỡng cố định. Cần xem:

- Cùng service ở release trước.
- Cùng khung giờ hoặc pattern traffic tương đương.
- Cùng môi trường và loại workload.
- Tỷ lệ lỗi theo request thay vì chỉ số lượng lỗi tuyệt đối.
- Latency percentile thay vì chỉ average.
- Tài nguyên trên mỗi request hoặc mỗi job.

Một service có traffic tăng gấp đôi có thể có số lỗi tuyệt đối tăng nhưng error ratio vẫn ổn định. Ngược lại, số lỗi nhỏ trong service ít traffic có thể là tỷ lệ lỗi nghiêm trọng.

### Theo dõi trong rollout

Với canary hoặc rolling deployment, phân tách metrics theo version/revision nếu có thể. Nếu metrics chỉ gắn service mà không có version, khó xác định release mới có gây regression hay không.

Các dấu hiệu cần dừng rollout:

- Error ratio tăng rõ rệt so với baseline.
- p95/p99 latency vượt ngưỡng.
- Readiness thất bại hoặc số Ready replicas giảm.
- Restart/OOM tăng.
- Queue lag hoặc dependency error tăng.
- Thao tác nghiệp vụ mẫu trả kết quả sai.
- Log cho thấy migration hoặc cấu hình không tương thích.

Ngưỡng cụ thể cần được định nghĩa trước rollout theo SLO và đặc tính ứng dụng, không nên quyết định tùy hứng sau khi sự cố xảy ra.

## Smoke test và thao tác nghiệp vụ mẫu

### Smoke test kiểm tra điều gì?

Smoke test là tập kiểm tra nhỏ để xác nhận các chức năng thiết yếu hoạt động sau deploy. Nó thường tập trung vào đường đi quan trọng và chạy nhanh.

Ví dụ:

- Endpoint health trả trạng thái đúng.
- API đọc cấu hình hoặc dữ liệu tham chiếu.
- API xác thực với một tài khoản kiểm thử.
- Một request tạo tài nguyên thử nghiệm thành công.
- Tài nguyên vừa tạo có thể đọc lại.
- Một worker nhận và hoàn thành một job thử nghiệm.

Smoke test không phải full regression test. Nó chỉ bao phủ một tập hành vi tối thiểu để phát hiện lỗi nghiêm trọng sớm.

### Thao tác nghiệp vụ mẫu cần kiểm tra kết quả cuối

Một request trả HTTP 200 chưa chứng minh thao tác nghiệp vụ thành công. Ví dụ API tạo đơn hàng có thể trả 200 nhưng trạng thái đơn bị sai, dữ liệu không được commit hoặc event không được phát tới queue.

Một kiểm tra end-to-end nên gồm:

1. Tạo dữ liệu thử nghiệm bằng tenant/account được dành riêng.
2. Gửi request với correlation ID hoặc idempotency key duy nhất.
3. Xác nhận response có mã tài nguyên và trạng thái mong đợi.
4. Đọc lại tài nguyên qua API hoặc giao diện truy vấn được hỗ trợ.
5. Kiểm tra side effect cần thiết như event, job hoặc trạng thái downstream.
6. Xác nhận không tạo bản ghi trùng.
7. Dọn dữ liệu thử nghiệm nếu quy trình cho phép.

Nếu hệ thống hỗ trợ idempotency key, dùng key duy nhất cho lần kiểm thử và lưu lại để tránh gửi lặp tạo nhiều giao dịch.

### Ví dụ thao tác tạo đơn hàng thử nghiệm

Giả sử API có endpoint tạo đơn và truy vấn đơn. Trong môi trường staging, có thể thực hiện:

    curl -i \
      -H "Content-Type: application/json" \
      -H "Authorization: Bearer <test-token>" \
      -H "Idempotency-Key: deploy-check-20261201-01" \
      -H "X-Correlation-ID: deploy-check-20261201-01" \
      -d '{"sku":"TEST-SKU","quantity":1}' \
      https://staging.example.com/api/orders

Lấy order ID từ response rồi truy vấn:

    curl -i \
      -H "Authorization: Bearer <test-token>" \
      https://staging.example.com/api/orders/<order-id>

Kiểm tra:
- Response có đúng status code và schema.
- Order ID được trả về và đọc lại được.
- SKU, quantity và trạng thái khởi tạo đúng.
- Event hoặc job liên quan được phát nếu nghiệp vụ yêu cầu.
- Không có bản ghi trùng khi retry cùng idempotency key.

Token và endpoint trên chỉ là placeholder cho môi trường lab. Không ghi token thật vào shell history, tài liệu hoặc log CI. Dùng secret store và tài khoản thử nghiệm có quyền tối thiểu.

### Tránh thao tác có tác động thật

Không chạy thao tác kiểm chứng có thể:
- Thu tiền thật hoặc hoàn tiền thật.
- Gửi email/SMS tới khách hàng thật.
- Tạo đơn hàng thật trong hệ thống fulfillment.
- Gửi lệnh tới thiết bị hoặc đối tác bên ngoài.
- Xóa hoặc sửa dữ liệu production không thể khôi phục.

Nếu bắt buộc kiểm tra production, dùng chức năng dry-run, sandbox tenant, tài khoản test được phê duyệt hoặc thao tác đọc không gây side effect. Nếu phải tạo dữ liệu thật, cần có quy trình kiểm soát và cleanup được xác định trước.

### Synthetic check và thao tác người dùng thật

Synthetic check chạy request giả lập theo lịch hoặc sau deploy từ một vị trí xác định. Nó giúp phát hiện lỗi endpoint và luồng cơ bản, nhưng có thể không đại diện đầy đủ trải nghiệm người dùng thật.

Real user monitoring ghi nhận hành vi thật ở client. Nó cho biết tác động sau khi traffic thực đi qua release mới, nhưng không thay thế kiểm thử chủ động trước khi mở rộng rollout.

Kết hợp:
- Smoke test ngay sau deploy.
- Synthetic check định kỳ.
- Metrics và logs của traffic thực.
- Business KPI để xác nhận kết quả nghiệp vụ.

## Quy trình kiểm chứng sau deploy theo từng bước

### Bước 1: Ghi nhận release baseline

Trước khi triển khai, lưu:
- Release version và image digest.
- Deployment revision hoặc Compose config.
- Thời điểm bắt đầu.
- Số replica và resource requests/limits.
- Metrics baseline: traffic, error ratio, latency, restart và resource usage.
- Health status và dependency status.
- Các thao tác nghiệp vụ mẫu cùng dữ liệu test.

Baseline giúp so sánh trước/sau và phân biệt lỗi mới với vấn đề đã tồn tại.

### Bước 2: Xác nhận rollout hoàn tất

Docker Compose:

    docker compose ps
    docker compose images

Kubernetes:

    kubectl rollout status deployment/api -n production
    kubectl get pods -n production -l app=api

Kiểm tra số replica, image, revision và Pod condition. Nếu rollout chưa hoàn tất, chưa chuyển sang kiểm chứng nghiệp vụ trên toàn bộ traffic.

### Bước 3: Kiểm tra health và readiness

Docker:

    docker inspect --format '{{json .State.Health}}' api

Kubernetes:

    kubectl get pods -n production -l app=api
    kubectl describe pod POD_NAME -n production

Xác nhận tất cả replica dự kiến đã Ready, startup probe thành công và không có liveness failure lặp.

### Bước 4: Đọc log khởi động và log lỗi

Lọc theo khoảng thời gian sau deploy. Tìm:
- Lỗi parse config.
- Secret hoặc certificate không đọc được.
- Migration thất bại.
- Connection pool không tạo được.
- DNS/connection timeout.
- Crash hoặc restart.
- Warning mới xuất hiện sau release.

Đối chiếu container ID, Pod UID và version để không trộn log từ revision cũ.

### Bước 5: Chạy smoke test

Kiểm tra:
- Endpoint health/readiness.
- Endpoint đọc dữ liệu.
- Xác thực.
- Một API quan trọng.
- Một đường đi dependency quan trọng.

Chạy từ vị trí đại diện cho client thật: trong cùng network, qua ingress hoặc từ synthetic runner. Kiểm tra cả TLS, DNS và routing nếu chúng nằm trong phạm vi release.

### Bước 6: Chạy thao tác nghiệp vụ mẫu

Dùng test tenant/account và dữ liệu có thể nhận diện. Tạo hoặc thực hiện một thao tác đại diện, đọc lại kết quả và xác nhận side effect. Lưu correlation ID để tìm log và trace tương ứng.

### Bước 7: Theo dõi metrics trong cửa sổ quan sát

Theo dõi đủ lâu để traffic thực đi qua và các job nền có cơ hội chạy. Cửa sổ quan sát phụ thuộc workload: service có traffic liên tục cần ít nhất một khoảng đủ để có mẫu; batch job cần chờ một chu kỳ thực thi phù hợp.

Không tuyên bố thành công chỉ vì một request test đã qua nếu release còn ảnh hưởng scheduler, queue consumer hoặc tác vụ định kỳ chưa chạy.

### Bước 8: Quyết định tiếp tục, dừng hoặc rollback

Tiếp tục rollout khi:
- Replica Ready ổn định.
- Không có lỗi khởi động hoặc restart bất thường.
- Error ratio và latency trong ngưỡng.
- Smoke test và nghiệp vụ mẫu thành công.
- Dependency và queue không có dấu hiệu suy giảm.
- Không có cảnh báo bảo mật hoặc resource mới nghiêm trọng.

Dừng hoặc rollback khi có lỗi ảnh hưởng người dùng, dữ liệu sai, mất khả năng phục vụ, migration không tương thích hoặc vượt ngưỡng đã định. Ghi lại bằng chứng và người quyết định.

### Bước 9: Lưu bằng chứng và kết thúc release

Lưu release ID, digest, revision, thời điểm, dashboard snapshot hoặc query link, log correlation ID, kết quả smoke test, kết quả nghiệp vụ và quyết định rollout. Cập nhật runbook nếu phát hiện thiếu probe, metric hoặc log cần thiết.

## Kiểm chứng khi dùng Docker Compose

### Xác nhận service và health

    docker compose ps
    docker compose logs --since=10m --timestamps api
    docker inspect api

Nếu service có healthcheck, kiểm tra trạng thái health. Nếu Compose dùng depends_on với condition service_healthy, nhớ rằng điều kiện này chủ yếu điều phối startup; nó không thay thế readiness trong suốt thời gian chạy.

### Chạy smoke test từ đúng network

Nếu API chỉ publish port trên host, có thể gọi qua host port. Nếu test từ container cùng Compose network, dùng service name và container port:

    docker run --rm \
      --network project_default \
      curlimages/curl:8.12.1 \
      -fsS http://api:8080/health/ready

Tên network phụ thuộc project name và Compose config. Xác nhận bằng docker network ls/inspect trước khi dùng.

### Kiểm tra thao tác nghiệp vụ

Chạy request mẫu từ runner được phép hoặc máy test, dùng endpoint staging và token thử nghiệm. Sau đó đọc lại tài nguyên vừa tạo và tìm correlation ID trong logs.

Nếu Compose chạy nhiều service, kiểm tra cả dependency như database, queue và worker. API có thể trả response thành công nhưng worker xử lý bất đồng bộ chưa hoàn thành.

## Kiểm chứng khi dùng Kubernetes

### Kiểm tra rollout và replica

    kubectl rollout status deployment/api -n production
    kubectl get deployment api -n production
    kubectl get replicasets -n production
    kubectl get pods -n production -l app=api -o wide

Kiểm tra desired, current, ready và available replicas. Nếu rollout bị kẹt, xem events, image pull, probe failure, scheduling và resource constraints.

### Kiểm tra Service endpoints

    kubectl get svc api -n production
    kubectl get endpointslice -n production \
      -l kubernetes.io/service-name=api

Pod Ready là điều kiện quan trọng để endpoint được đưa vào Service theo cấu hình mặc định. Nếu không có endpoint, kiểm tra selector, labels, readiness và targetPort.

### Chạy request trong cluster

Có thể dùng một Pod test hoặc ephemeral runner có công cụ HTTP để gọi Service DNS:

    curl -fsS http://api.production.svc.cluster.local:8080/health/ready

Tên cluster domain có thể khác cấu hình mặc định. Dùng namespace và Service thực tế của cluster.

Nếu cần kiểm chứng từ bên ngoài cluster, gọi qua ingress/load balancer bằng URL mà client thực sự dùng. Kiểm tra cả TLS, routing, authentication và response body.

### Theo dõi rollout canary

Với canary deployment, phân tách metrics theo version label hoặc revision. So sánh error rate, latency và business success giữa canary và stable. Không mở rộng traffic chỉ vì canary Pod Ready nếu thao tác nghiệp vụ mẫu hoặc metrics còn bất thường.

## Tiêu chí chấp nhận và quyết định rollback

### Acceptance criteria cần định nghĩa trước

Một checklist có thể gồm:

| Hạng mục | Tiêu chí ví dụ | Bằng chứng |
|---|---|---|
| Artifact | Đúng image digest đã phê duyệt | Deployment spec, inspect/imageID |
| Rollout | Đủ replica Ready/Available | rollout status, Pod conditions |
| Startup | Không có startup failure | Probe status, startup logs |
| Health | Readiness ổn định, không liveness restart | Pod status, healthcheck |
| Errors | Error ratio không vượt ngưỡng release | Metrics dashboard |
| Latency | p95/p99 trong SLO hoặc baseline | Metrics |
| Resources | CPU/memory không tăng bất thường | Runtime/cgroup metrics |
| Logs | Không có lỗi mới nghiêm trọng | Log query theo version |
| Smoke test | Endpoint thiết yếu thành công | Test report |
| Business flow | Tạo/đọc/hoàn tất thao tác test đúng | Business record, correlation ID |
| Dependency | DB, queue và downstream hoạt động | Metrics, logs, test |
| Rollback | Có artifact/revision trước đó và cách khôi phục | Release record/runbook |

Các con số cụ thể phải được xác định theo SLO và loại workload. Không áp một ngưỡng chung cho mọi service.

### Rollback không chỉ là quay lại image cũ

Rollback cần xét:
- Image digest và cấu hình phiên bản trước.
- ConfigMap/Secret compatibility.
- Database schema migration.
- Message schema hoặc event contract.
- Persistent data format.
- Side effect đã tạo bởi release mới.
- Tính tương thích giữa producer/consumer trong quá trình rolling update.

Nếu release đã chạy migration phá hủy khả năng đọc schema cũ, chỉ rollback container image có thể khiến hệ thống lỗi nặng hơn. Thiết kế migration theo hướng expand-and-contract giúp giữ khả năng tương thích qua các bước deploy.

### Sau rollback vẫn phải kiểm chứng

Khi rollback:
1. Xác nhận revision/image cũ được áp dụng.
2. Đợi replica Ready.
3. Đọc log để xác nhận startup.
4. Chạy smoke test.
5. Thực hiện thao tác nghiệp vụ đọc hoặc test an toàn.
6. Theo dõi error rate, latency và dependency.
7. Xác nhận dữ liệu không bị sai hoặc nhân đôi.

Rollback thành công về mặt controller chưa chứng minh dịch vụ đã phục hồi.

## Lỗi thường gặp khi kiểm chứng sau deploy

| Nhầm lẫn | Hậu quả | Cách kiểm tra đúng |
|---|---|---|
| Container Running nghĩa là ứng dụng khỏe | Traffic có thể đến trước khi app sẵn sàng | Readiness/health và request test |
| Rollout status thành công nghĩa nghiệp vụ đúng | Controller không kiểm tra business result | Thao tác nghiệp vụ mẫu và đọc lại dữ liệu |
| HTTP 200 chứng minh giao dịch đã commit | Response có thể không phản ánh trạng thái cuối | Query tài nguyên và kiểm tra side effect |
| Log không có ERROR nghĩa không có lỗi | Request có thể bị drop hoặc lỗi không được log | Metrics, synthetic check, response và trace |
| Liveness kiểm tra database trực tiếp | Dependency down có thể gây restart đồng loạt | Tách liveness khỏi readiness/dependency |
| Readiness chỉ cần process tồn tại | Process chạy nhưng không nhận request đúng | Kiểm tra khả năng phục vụ thiết yếu |
| kubectl rollout status đủ để kết thúc release | Không kiểm tra latency, errors hoặc business KPI | Dashboard và smoke/functional test |
| Test trên localhost đại diện client thật | Bỏ qua ingress, DNS, TLS, auth và routing | Test từ đường truy cập tương tự người dùng |
| Một request test thành công đủ kết luận | Có thể bỏ sót queue, worker hoặc batch job | Theo dõi một cửa sổ quan sát phù hợp |
| Rollback image luôn an toàn | Schema/data mới có thể không tương thích | Kiểm tra migration và compatibility |
| Test production bằng giao dịch thật là bình thường | Có thể tạo thanh toán, thông báo hoặc đơn thật | Sandbox, test tenant, dry-run và cleanup |
| Không lưu correlation ID | Khó nối request với log/trace | Gắn ID cho thao tác kiểm chứng |

## Mẫu báo cáo kiểm chứng sau triển khai

Một báo cáo ngắn nên lưu được:

    Release: api-2.4.2
    Image: registry.example.com/team/api@sha256:<digest>
    Environment: staging
    Deployment revision: 42
    Started at: 2026-12-01T10:00:00Z
    Rollout: complete
    Ready replicas: 3/3
    Startup/readiness: pass
    Restart/OOM: none observed
    Error rate: within threshold
    p95 latency: within SLO
    Smoke test: pass
    Business test: pass
    Test correlation ID: deploy-check-20261201-01
    Decision: continue rollout
    Evidence: dashboard, log query, test result

Các giá trị là ví dụ định dạng. Báo cáo thật cần ghi số liệu đo được, digest/revision thật, thời gian và liên kết bằng chứng. Nếu một mục không được đo, ghi rõ chưa kiểm chứng thay vì đánh dấu pass.

## Bài thực hành: kiểm chứng một release trong môi trường staging

Mục tiêu là xác nhận một service mới triển khai có đúng image, Ready, không có lỗi mới và thực hiện được thao tác nghiệp vụ thử nghiệm.

### Bước 1: Chuẩn bị release record

Ghi image digest, version, revision, số replica, thời điểm triển khai và metrics baseline. Xác nhận endpoint và test account được phép dùng trong staging.

### Bước 2: Kiểm tra trạng thái workload

Docker Compose:

    docker compose ps
    docker compose images

Kubernetes:

    kubectl rollout status deployment/api -n staging
    kubectl get pods -n staging -l app=api

Xác nhận đúng image và đủ replica.

### Bước 3: Kiểm tra health và log

Docker:

    docker inspect --format '{{json .State.Health}}' api
    docker compose logs --since=10m api

Kubernetes:

    kubectl describe pod POD_NAME -n staging
    kubectl logs POD_NAME -n staging -c api --since=10m

Tìm lỗi startup, dependency và restart bất thường.

### Bước 4: Chạy smoke test

Gọi health/readiness endpoint và một API đọc dữ liệu bằng runner phù hợp. Kiểm tra response code, body, latency và TLS/routing theo đường truy cập dự kiến.

### Bước 5: Thực hiện nghiệp vụ mẫu

Tạo một tài nguyên thử nghiệm bằng test tenant, dùng idempotency key và correlation ID duy nhất. Đọc lại tài nguyên và kiểm tra trạng thái cùng side effect. Không gọi cổng thanh toán hoặc hệ thống gửi thông báo thật.

### Bước 6: Đối chiếu log và metrics

Tìm correlation ID trong log. Kiểm tra error rate, latency, restart count, resource usage và dependency metrics trong cửa sổ quan sát.

### Bước 7: Ra quyết định

Nếu mọi tiêu chí đạt, ghi nhận pass và tiếp tục rollout theo kế hoạch. Nếu có tiêu chí không đạt, dừng mở rộng traffic, lưu bằng chứng và đánh giá rollback hoặc hotfix.

### Bước 8: Dọn dữ liệu thử nghiệm

Xóa hoặc đánh dấu dữ liệu test theo quy trình môi trường. Xác nhận cleanup không ảnh hưởng dữ liệu thật và lưu kết quả cuối cùng trong release record.

## Ghi nhớ

Kiểm chứng sau triển khai cần xác nhận đúng artifact và cấu hình, rollout hoàn tất, process và ứng dụng khỏe, log không có lỗi mới nghiêm trọng, metrics nằm trong ngưỡng và thao tác nghiệp vụ mẫu cho kết quả đúng. Running, Healthy, Ready và Available là các trạng thái khác nhau; probe cần được thiết kế theo đúng mục đích startup, readiness và liveness.

CLI như docker inspect/logs hoặc kubectl rollout/describe/logs giúp xác minh runtime và Pod. Metrics cùng log tập trung cung cấp baseline, lịch sử, error rate, latency và khả năng tương quan theo version. Smoke test kiểm tra đường đi thiết yếu; thao tác nghiệp vụ mẫu cần đọc lại kết quả và xác nhận side effect, không chỉ nhìn HTTP status.

Dùng test tenant, tài khoản thử nghiệm, idempotency key và correlation ID để tránh tác động thật và hỗ trợ điều tra. Định nghĩa acceptance criteria trước rollout, theo dõi đủ cửa sổ quan sát và lưu release evidence. Nếu kiểm chứng thất bại, dừng mở rộng rollout và đánh giá rollback cùng khả năng tương thích dữ liệu/schema; sau rollback vẫn phải chạy lại các bước kiểm chứng.
