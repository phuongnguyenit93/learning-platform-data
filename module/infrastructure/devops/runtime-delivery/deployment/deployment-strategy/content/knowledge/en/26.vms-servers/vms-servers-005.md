# Thực hiện Blue-Green bằng hai nhóm máy và kiểm soát điểm chuyển lưu lượng

Blue-Green là chiến lược triển khai duy trì hai nhóm máy chủ độc lập: nhóm **Blue** đang phục vụ phiên bản hiện tại và nhóm **Green** chạy phiên bản mới. Nhóm triển khai chuẩn bị Green, xác minh sức khỏe và hành trình nghiệp vụ, sau đó chuyển điểm định tuyến để traffic đi sang Green. Nếu bản mới gặp lỗi và trạng thái dữ liệu vẫn tương thích, traffic có thể được chuyển trở lại Blue trong thời gian ngắn.

Bài học này thuộc chương **Máy ảo và máy chủ** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ thiết kế hai nhóm máy, tạo môi trường Green từ image/config đã kiểm soát, xác định điểm chuyển traffic qua load balancer/reverse proxy/DNS, chuẩn bị health check và connection draining, thực hiện cutover có điều kiện, quan sát sau chuyển đổi và rollback.

## 1. Blue-Green hoạt động như thế nào?

Blue-Green duy trì hai nhóm máy có khả năng chạy cùng ứng dụng:

- **Blue:** nhóm đang nhận traffic production.
- **Green:** nhóm mới được dựng và kiểm tra trước khi nhận traffic production.

Một thời điểm chỉ một nhóm thường được chọn làm nhóm phục vụ chính, nhưng hai nhóm có thể cùng chạy trong giai đoạn chuẩn bị và rollback window. Điểm chuyển lưu lượng (traffic switch point) là thành phần quyết định request được gửi tới nhóm nào: load balancer, reverse proxy, gateway, service discovery hoặc DNS.

~~~text
                         Users
                           |
                           v
                 Traffic switch point
                 (LB / Proxy / Gateway)
                           |
                 +---------+---------+
                 |                   |
              Blue pool           Green pool
              VM group            VM group
              App v1              App v2
                 |                   |
                 +---------+---------+
                           |
                    Shared dependencies
                 DB / Cache / Queue / APIs
~~~

Trước cutover, điểm định tuyến gửi traffic production tới Blue. Green được dựng từ artifact và cấu hình đã xác định, chạy warm-up và kiểm tra qua đường truy cập riêng. Khi các gate đạt, traffic switch point được cập nhật để chuyển request sang Green. Blue được giữ lại trong thời gian rollback đã định nghĩa.

Blue-Green không tự bảo đảm rollback an toàn. Nếu Green đã ghi dữ liệu mà Blue không hiểu, hoặc đã phát event/side effect không thể đảo, việc chuyển traffic về Blue có thể làm hệ thống sai trạng thái. Database, cache, queue và hợp đồng API phải tương thích trong thời gian hai nhóm cùng tồn tại.

## 2. Vì sao triển khai bằng hai nhóm máy?

Với máy ảo hoặc máy chủ vật lý, nhóm máy có thể là:

- Hai Auto Scaling Group hoặc Managed Instance Group.
- Hai tập VM được quản lý bằng Terraform/Ansible hoặc công cụ provisioning.
- Hai server pool trong load balancer.
- Hai cụm máy độc lập trong hai subnet hoặc availability zone.
- Hai bộ instance được tạo từ cùng một golden image nhưng khác release/config revision.

Tách nhóm giúp đội triển khai chuẩn bị bản mới trong khi nhóm hiện tại tiếp tục phục vụ. Nó cũng tạo một ranh giới rõ để kiểm tra và chuyển traffic. Tuy nhiên, hai nhóm cần đủ tài nguyên và phải được cấu hình đồng nhất về network, IAM, firewall, monitoring, certificate và dependency access.

### Các thành phần trong một Blue-Green release

| Thành phần | Vai trò |
| --- | --- |
| Image/artifact | Định nghĩa chính xác phiên bản ứng dụng được cài trên VM |
| Configuration revision | Xác định cấu hình, feature flag và secret version của từng nhóm |
| Blue machine group | Nhóm ổn định đang nhận traffic |
| Green machine group | Nhóm mới được dựng và warm trước cutover |
| Traffic switch point | Chọn backend pool nhận traffic production |
| Health check | Xác minh máy và ứng dụng đủ điều kiện nhận request |
| Monitoring | So sánh lỗi, độ trễ, lưu lượng, saturation và nghiệp vụ |
| Shared state | Database, cache, queue, object storage hoặc session |
| Release controller/runbook | Điều phối build, verify, cutover, rollback và lưu bằng chứng |

## 3. Xây hai nhóm máy từ cùng một nguồn chuẩn

Blue và Green nên được tạo từ image bất biến hoặc quy trình provisioning có thể lặp lại. Không nên cấu hình thủ công từng máy vì drift giữa các instance có thể khiến kết quả test không đại diện cho cả nhóm.

Một VM group cần xác định:

- Image ID, image version hoặc checksum.
- Application build/commit và package version.
- Operating system, kernel và runtime.
- Startup service/systemd unit hoặc Windows service.
- Config revision và secret references.
- Security group/firewall/network route.
- IAM/service identity và quyền truy cập dependency.
- Disk layout, mount, log path và certificate.
- Monitoring agent, log shipping và alert labels.
- Instance type, CPU/memory/disk/network capacity.
- Health check endpoint và port.

### Image bất biến và cấu hình theo revision

Ưu tiên tạo image mới cho Green thay vì cập nhật package trực tiếp trên từng VM đang chạy. Image bất biến giúp xác định chính xác thành phần nào đã được kiểm thử.

Ví dụ metadata cho một nhóm:

~~~yaml
release:
  id: checkout-2026-11-30.2
  application_version: v5.2.1
  image_id: img-checkout-0521
  config_revision: R42
  secret_versions:
    database: S9
    tls_bundle: T12
  group: green
~~~

Đây là metadata minh họa, không phải định dạng bắt buộc của cloud provider. Không ghi secret value vào metadata; chỉ ghi version ID hoặc reference an toàn.

Nếu Green dùng OS patch, runtime, certificate hoặc instance type khác Blue, hãy ghi rõ và kiểm thử các khác biệt đó. Một lần cutover có thể đồng thời thay cả ứng dụng lẫn hạ tầng; khi có lỗi sẽ khó xác định nguyên nhân.

## 4. Chuẩn bị capacity cho hai nhóm

Blue-Green thường cần đủ capacity để giữ Blue hoạt động trong khi Green được dựng. Nếu Green cần phục vụ toàn bộ production traffic sau cutover, Green phải có khả năng đáp ứng peak load theo mục tiêu đã định.

Ước lượng đơn giản:

$$
C_{total} = C_{Blue} + C_{Green}
$$

Trong rollback window, cả hai nhóm có thể cùng tiêu thụ compute, disk, network và chi phí license. Nếu Blue giữ 100% capacity và Green được dựng thêm với capacity tương đương, chi phí compute tạm thời có thể gần gấp đôi phần ứng dụng đó, chưa tính shared dependency.

### Capacity checklist

- Green có đủ số máy và instance type để phục vụ tải dự kiến?
- Có đủ IP, subnet address, quota, VM quota và disk quota?
- Load balancer có giới hạn backend/target/connection không?
- Database có đủ connection và query capacity khi cả Blue/Green cùng chạy?
- Cache, broker và downstream API có chịu được warm-up từ Green?
- Autoscaling policy của Green có được cấu hình và kiểm thử?
- License có cho phép hai nhóm cùng chạy trong overlap window?
- Có đủ capacity nếu phải chuyển toàn bộ traffic về Blue hoặc Green?

Không dùng Blue-Green nếu Green chỉ đủ sức chạy smoke test nhưng không đủ sức nhận traffic production. Nếu cần giảm chi phí, có thể dựng Green nhỏ hơn để kiểm tra một phần, nhưng phải scale tới capacity mục tiêu và chờ Ready trước cutover.

## 5. Xác định traffic switch point

Traffic switch point là nơi quyết định request đi tới Blue hay Green. Chọn điểm này theo kiến trúc và yêu cầu chuyển đổi.

| Điểm chuyển | Cách hoạt động | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Layer 7 load balancer | Đổi backend pool/target group hoặc listener rule | Health check, routing theo host/path và cutover nhanh | Phụ thuộc thời gian cập nhật control plane và connection draining |
| Reverse proxy | Đổi upstream pool trong Nginx/HAProxy/Envoy | Kiểm soát tại edge, có thể reload cấu hình | Cần nhiều proxy đồng bộ và reload an toàn |
| API gateway | Đổi route/backend hoặc service destination | Hỗ trợ rule, auth và quan sát theo route | Cần kiểm tra propagation và cache |
| DNS | Đổi record sang IP/hostname của Green | Đơn giản, phù hợp chuyển endpoint ở mức tên miền | DNS cache/TTL làm cutover và rollback không tức thời |
| Virtual IP/floating IP | Gán địa chỉ ảo sang nhóm mới | Client không cần đổi hostname | Cần network/failover control và tránh IP conflict |
| Service discovery | Đổi danh sách instance/endpoint được client tra cứu | Có thể cập nhật theo service | Client cache và connection pool có thể giữ endpoint cũ |

### Ưu tiên một điểm chuyển có thể kiểm soát

Với ứng dụng web/API, load balancer hoặc gateway thường là điểm chuyển dễ quan sát vì có thể:

- Kiểm tra health của từng backend.
- Chọn backend pool rõ ràng.
- Giữ listener/public endpoint ổn định.
- Điều khiển connection draining.
- Ghi log backend đã xử lý request.
- Đổi route và xác minh kết quả ngay sau cutover.

DNS có thể phù hợp khi thay endpoint toàn vùng hoặc chuyển hệ thống lớn, nhưng không nên coi TTL là cam kết rằng mọi client sẽ đổi địa chỉ đúng thời điểm.

## 6. Chuẩn bị Blue và Green trong load balancer

Một mô hình phổ biến tạo hai backend pool:

- **checkout-blue:** các VM đang chạy v4.
- **checkout-green:** các VM đang chạy v5.

Listener production ban đầu forward tới Blue. Green được kiểm tra qua listener nội bộ, hostname test hoặc route giới hạn. Khi gate đạt, listener production chuyển sang Green.

### Mẫu cấu hình khái niệm

~~~text
Production listener :443
        |
        +---- current target group: checkout-blue
        |
        +---- standby target group: checkout-green

Before cutover:
  production -> checkout-blue
  validation -> checkout-green

After cutover:
  production -> checkout-green
  rollback standby -> checkout-blue
~~~

Tên target group và cách cấu hình phụ thuộc load balancer. Không cần đổi public DNS nếu listener và hostname được giữ ổn định.

### Health check cần kiểm tra gì?

Health check của load balancer nên kiểm tra ứng dụng có thể nhận traffic. Tùy service, endpoint có thể xác minh:

- Process và HTTP listener hoạt động.
- Config/secret critical đã load.
- Dependency bắt buộc có thể truy cập hoặc fallback đã sẵn sàng.
- Warm-up quan trọng hoàn tất.
- Instance không ở trạng thái Draining.

Không để health check thực hiện truy vấn nặng hoặc side effect. Nếu endpoint chỉ trả 200 khi process mở cổng, load balancer có thể gửi traffic tới máy chưa sẵn sàng.

### Health check và readiness khác nhau

VM agent/monitoring có thể báo máy đang chạy, nhưng ứng dụng vẫn chưa Ready. Tương tự, load balancer health check có thể thành công trong khi một journey nghiệp vụ lỗi. Dùng nhiều lớp xác minh: VM health, application readiness, synthetic journey và metric production.

## 7. Chuẩn bị Green trước khi cutover

Green cần được dựng và kiểm tra trong khi Blue vẫn phục vụ. Một quy trình chuẩn bị:

1. Provision VM từ image đã duyệt.
2. Gắn network, firewall, IAM và service identity.
3. Cài hoặc khởi chạy application package.
4. Nạp config revision và secret version.
5. Kiểm tra certificate, DNS, TLS và kết nối dependency.
6. Tạo connection pool và warm-up cache cần thiết.
7. Đăng ký Green vào backend pool ở trạng thái chưa nhận production traffic.
8. Chờ health check ổn định.
9. Chạy smoke test và critical business journey qua đường kiểm tra riêng.
10. So sánh metric của Green với baseline và xác nhận capacity.

Không để synthetic request tạo giao dịch thật. Dùng test tenant, sandbox provider hoặc read-only flow. Nếu phải ghi dữ liệu, dùng idempotency key và cleanup/reconciliation đã được chuẩn bị.

### Warm-up nhưng không gây tải lên hệ thống chung

Green có thể truy cập database, Redis hoặc API giống Blue. Warm-up quá mạnh có thể làm shared dependency quá tải trước khi cutover.

Giới hạn:

- Số connection được mở đồng thời.
- Số cache key được nạp và batch size.
- Tốc độ query/read từ database.
- Số request smoke chạy song song.
- Tốc độ autoscaling của Green.
- Số worker hoặc scheduler được phép chạy.

Nếu Blue và Green cùng chạy worker, đảm bảo không xử lý cùng một job hoặc phát side effect trùng. Có thể tắt scheduler/consumer trên Green cho tới khi cutover hoặc dùng cơ chế leader/lease/idempotency phù hợp.

## 8. Kiểm tra phiên bản và dữ liệu trước cutover

Blue-Green cho phép hai phiên bản cùng tồn tại, vì vậy shared state phải tương thích.

Kiểm tra:

- Blue và Green có cùng đọc/ghi schema database trong overlap window?
- Green có ghi field hoặc enum mà Blue không hiểu?
- Event do Green phát có được consumer hiện tại xử lý?
- Cache key/format có namespace theo version không?
- Session/token có dùng được giữa hai nhóm?
- Job/worker có thể chạy ở cả hai nhóm không?
- Migration có thể rollback hoặc cần roll-forward?
- Side effect như payment, email, shipment có được idempotent?

### Expand–migrate–contract

Khi thay database schema:

1. Expand schema để cả Blue và Green đều hoạt động được.
2. Deploy Green với code hiểu schema cũ và mới theo kế hoạch.
3. Backfill dữ liệu có checkpoint và đối soát.
4. Cutover traffic khi các invariant đạt.
5. Giữ schema cũ trong rollback window.
6. Chỉ contract sau khi Blue không còn là phương án rollback và mọi consumer cũ đã dừng.

Nếu Green đã ghi dữ liệu không tương thích, Blue có thể không phải rollback target hợp lệ. Việc giữ máy Blue không đồng nghĩa giữ được khả năng quay lại.

## 9. Cutover: chuyển traffic từ Blue sang Green

Cutover cần có người chịu trách nhiệm, gate đo được và một phương án dừng. Không nên chuyển traffic chỉ vì Green đã boot thành công.

### Pre-cutover checklist

- Release ID, image digest và config revision của Green đã được xác nhận.
- Tất cả VM Green cần thiết đang healthy.
- Green có đủ capacity cho traffic dự kiến.
- Application readiness và smoke test đạt.
- Critical business journey đạt.
- Database/API/event/cache compatibility được xác nhận.
- Shared dependency còn headroom.
- Monitoring/alert có thể phân biệt Blue và Green.
- Rollback target Blue còn healthy và tương thích state.
- Connection draining và session behavior đã được kiểm tra.
- Người quyết định cutover và người theo dõi sau cutover đã sẵn sàng.

### Trình tự cutover

1. Freeze thay đổi ngoài release đang thực hiện.
2. Chụp lại trạng thái Blue/Green, routing weight và metric baseline.
3. Xác nhận Blue đang phục vụ ổn định và Green vẫn Ready.
4. Cập nhật listener/backend target để production chuyển sang Green.
5. Xác minh request mới thực sự tới Green.
6. Theo dõi lỗi, latency, traffic, saturation và business metric.
7. Drain connection cũ tới Blue theo timeout đã định nghĩa.
8. Giữ Blue sẵn sàng trong rollback window.
9. Chỉ kết thúc release khi soak gate đạt và ownership được bàn giao.

### Chuyển traffic toàn bộ hay theo tỷ lệ?

Blue-Green thường được mô tả là chuyển toàn bộ traffic tại một điểm. Một số load balancer cho phép chuyển theo tỷ lệ hoặc tăng dần. Khi chuyển từng phần, cách vận hành có thể kết hợp với Canary: Green nhận một phần traffic để đánh giá rồi mới nhận toàn bộ.

Nếu cần canary percentage, phải xác minh load balancer thực sự hỗ trợ weighted routing và có thể quan sát traffic share. Đổi target group không mặc định tạo ra một bước chuyển 10%/50%.

## 10. Kiểm soát điểm chuyển lưu lượng bằng reverse proxy

Trong một số hệ thống VM tự quản lý, reverse proxy như Nginx hoặc HAProxy đứng trước hai nhóm máy. Proxy nhận traffic từ client rồi chuyển tới upstream Blue hoặc Green.

### Ví dụ Nginx upstream

~~~nginx
upstream checkout_blue {
    server 10.20.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.1.12:8080 max_fails=3 fail_timeout=10s;
}

upstream checkout_green {
    server 10.20.2.11:8080 max_fails=3 fail_timeout=10s;
    server 10.20.2.12:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name checkout.example.internal;

    location / {
        proxy_pass http://checkout_blue;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Trong ví dụ, production đang forward tới Blue. Để cutover, thay upstream trong proxy_pass sang checkout_green, kiểm tra cấu hình rồi reload theo quy trình đã kiểm thử. Cấu hình thực tế cần bổ sung TLS, timeout, logging, retry policy, health check chủ động và bảo vệ endpoint.

### Reload proxy an toàn

Trước reload:

1. Validate syntax bằng lệnh kiểm tra cấu hình của proxy.
2. Xác nhận tất cả proxy node nhận cùng revision.
3. Kiểm tra upstream Green reachable từ từng proxy.
4. Lưu cấu hình trước cutover để có thể phục hồi.
5. Reload graceful theo cơ chế của proxy.
6. Kiểm tra request mới và connection cũ.

Nếu có nhiều reverse proxy, thay đổi trên một node không có nghĩa toàn bộ edge đã chuyển. Theo dõi revision và trạng thái từng proxy/region.

## 11. DNS cutover và những giới hạn

DNS cutover thay record của hostname production từ endpoint Blue sang Green. Cách này có thể đơn giản với hệ thống có endpoint public hoặc global, nhưng propagation không đồng bộ.

Các yếu tố ảnh hưởng:

- TTL của record.
- Cache DNS của resolver, OS và ứng dụng.
- Connection pooling và keep-alive.
- Client hard-code IP hoặc dùng resolver riêng.
- DNS negative caching.
- Global load balancer và health-based routing.

Giảm TTL trước cutover có thể giúp một số client đổi nhanh hơn, nhưng không bảo đảm mọi client bỏ cache đúng TTL. Cần kiểm tra từ nhiều resolver và đo request thực tế tới từng nhóm.

### Khi rollback bằng DNS

Đổi record trở lại Blue cũng chịu các giới hạn cache tương tự. Trong thời gian hội tụ, một phần client vẫn có thể đi tới Green. Vì vậy, Blue và Green cần cùng tồn tại đủ lâu và cả hai phải có khả năng xử lý request hợp lệ trong overlap window.

Với yêu cầu cutover/rollback nhanh, load balancer hoặc gateway thường cung cấp khả năng kiểm soát backend trực tiếp và quan sát tốt hơn DNS thuần.

## 12. Connection draining, session và request đang chạy

Sau khi đổi routing, connection hiện có có thể vẫn kết nối tới Blue:

- HTTP keep-alive.
- HTTP/2 multiplexed streams.
- gRPC long-lived connection.
- WebSocket.
- TCP connection của client hoặc service-to-service.
- Session sticky theo cookie hoặc source IP.

Connection draining cho phép request hiện tại hoàn tất trong khi ngừng gửi request mới tới Blue. Cần xác định timeout tối đa và cách xử lý kết nối dài.

### Session state

Nếu session được lưu trong memory của từng VM, người dùng có thể mất session khi chuyển sang Green. Giải pháp:

- Dùng shared session store.
- Dùng signed token stateless với key rotation tương thích.
- Đồng bộ session theo cơ chế đã kiểm thử.
- Duy trì affinity trong thời gian chuyển tiếp nếu phù hợp, nhưng không để sticky routing giữ user ở backend lỗi.

Cache local có thể lạnh ở Green; cần warm-up hoặc fallback. Không xóa cache dùng chung chỉ để chuyển phiên bản.

### Request in-flight

Trước khi dừng Blue:

1. Ngừng nhận request mới.
2. Chờ request hiện tại hoàn tất trong giới hạn.
3. Đảm bảo transaction commit/rollback đúng.
4. Worker không ack message trước khi xử lý hoàn tất.
5. Ghi nhận request timeout/cancel và idempotency.
6. Chỉ terminate máy sau khi drain gate đạt hoặc timeout được xử lý theo runbook.

## 13. Worker, scheduler và tác vụ nền trong Blue-Green

Blue-Green thường dễ hình dung với web/API nhưng có rủi ro riêng cho worker:

- Nếu Blue và Green cùng chạy scheduler, job có thể được tạo hai lần.
- Nếu cả hai nhóm cùng consume queue, message có thể được xử lý đồng thời.
- Nếu Green chạy cron migration hoặc cleanup, dữ liệu có thể bị thay đổi trước cutover.
- Nếu worker mới ack message theo semantics khác, rollback consumer cũ có thể làm sai trạng thái.

Một số cách kiểm soát:

- Tắt scheduler/consumer trên Green khi dựng standby.
- Chỉ bật worker Green tại cutover theo thứ tự đã định.
- Dùng leader election, lease hoặc queue consumer group đúng semantics.
- Dùng idempotency key và deduplication.
- Giữ event schema tương thích giữa Blue/Green.
- Theo dõi lag, retry, DLQ và oldest message age.

Không giả định chuyển HTTP traffic đồng nghĩa chuyển ownership của background jobs. Worker cutover cần một gate riêng.

## 14. Rollback từ Green về Blue

Rollback có thể nhanh nếu Blue vẫn chạy, còn healthy và tương thích với state hiện tại. Nhưng cần phân biệt:

- **Traffic rollback:** chuyển request mới về Blue.
- **Application rollback:** khởi chạy lại artifact cũ nếu Blue đã dừng.
- **Data recovery:** sửa/khôi phục state nếu Green đã ghi dữ liệu không tương thích.
- **Compensation:** xử lý side effect nghiệp vụ đã xảy ra.

### Khi nào chuyển traffic về Blue?

- Error rate hoặc timeout của Green vượt gate.
- p95/p99 latency vi phạm SLO.
- Green gây saturation hoặc làm shared dependency quá tải.
- Business journey hoặc data correctness thất bại.
- Một dependency quan trọng không tương thích.
- Release có regression nghiêm trọng và Blue vẫn an toàn.

### Trình tự rollback traffic

1. Pause mọi bước promote và giữ lại telemetry.
2. Xác nhận Blue còn healthy và đủ capacity.
3. Kiểm tra schema, event và side effect Green đã tạo.
4. Chuyển traffic production về Blue qua cùng traffic switch point.
5. Xác minh request mới đi tới Blue và Green giảm traffic.
6. Drain connection còn lại tới Green theo policy.
7. Theo dõi SLO và business metric trên Blue.
8. Đối soát giao dịch, queue và dữ liệu phát sinh trong thời gian Green phục vụ.
9. Giữ Green isolated để điều tra; không xóa trước khi cần thu thập bằng chứng.

### Khi không thể rollback về Blue

Nếu Green đã contract schema, ghi enum mới, thay đổi format session hoặc phát event mà Blue không hiểu, chuyển traffic về Blue có thể làm hệ thống lỗi nặng hơn. Khi đó:

- Giữ traffic ở trạng thái an toàn hoặc giảm phạm vi.
- Tắt feature gây lỗi nếu có thể.
- Roll-forward một bản sửa tương thích.
- Dùng adapter/consumer hỗ trợ schema mới.
- Thực hiện data repair hoặc compensation có kiểm soát.

Giữ Blue chạy không đồng nghĩa Blue luôn là recovery target hợp lệ.

## 15. Giữ Blue trong rollback window

Sau cutover, không nên terminate Blue ngay nếu cần khả năng rollback. Xác định rollback window dựa trên:

- Thời gian soak và quan sát SLO.
- Chu kỳ batch/cron/queue quan trọng.
- TTL session/token/cache.
- Replication lag và data reconciliation.
- Khả năng tương thích schema/event.
- Mức độ rủi ro nghiệp vụ.
- Chi phí duy trì hai nhóm máy.

Trong rollback window:

- Giữ image/artifact và config revision của Blue.
- Giữ VM ở trạng thái đủ khả năng nhận traffic nếu cần.
- Duy trì health check nhưng tránh chạy job/consumer trùng.
- Theo dõi drift, patch và certificate expiry.
- Xác minh Blue không bị mất credential hoặc network access.
- Ghi rõ điều kiện kết thúc rollback window.

Nếu cần giảm chi phí, có thể scale Blue xuống mức standby sau khi đã đánh giá thời gian khởi động lại và capacity. Điều này làm rollback chậm hơn; cần ghi rõ RTO thực tế và kiểm thử trước.

## 16. Quan sát Blue và Green bằng cùng bộ metric

So sánh hai nhóm trên cùng metric semantics và cửa sổ thời gian:

| Tín hiệu | Metric | Câu hỏi |
| --- | --- | --- |
| Errors | 4xx/5xx theo semantics, timeout, business failure | Green có lỗi mới so với Blue không? |
| Latency | p50/p95/p99 theo route và dependency | Green có tail latency xấu hơn không? |
| Traffic | Request rate, route mix, response bytes, connection | Traffic đã thực sự chuyển tới Green chưa? |
| Saturation | CPU, memory, disk, network, pool, queue | Green có đủ headroom và có làm shared dependency quá tải không? |
| Business | Checkout success, order state, payment outcome | Người dùng có hoàn tất nghiệp vụ đúng không? |

Gắn release ID, machine group, image digest, config revision, region và backend pool vào telemetry. Tránh label có cardinality cao như user ID, order ID hoặc request ID.

### So sánh công bằng

Nếu Green chỉ nhận synthetic traffic, không thể so sánh RPS/CPU tổng với Blue đang phục vụ production. Dùng latency/error của smoke test để xác minh chức năng, sau đó quan sát Green dưới traffic production hoặc traffic đại diện có kiểm soát. Chuẩn hóa theo route mix và số request.

### Dashboard cutover

Dashboard nên có:

- Traffic share Blue/Green theo phút.
- Healthy/unhealthy VM theo backend pool.
- Error rate và latency theo group/release.
- CPU/memory/network/disk theo instance group.
- Database connections và query latency từ cả hai nhóm.
- Cache hit/miss và cache warm-up progress.
- Queue lag, consumer status và DLQ.
- Business success rate và reconciliation.
- Cutover/rollback event annotation trên timeline.

## 17. Tự động hóa cutover với gate và approval

Pipeline có thể tự động chuẩn bị Green, chạy kiểm tra và đề xuất cutover. Điểm chuyển production nên tuân theo gate và quyền điều phối phù hợp.

~~~text
Build immutable image
        |
        v
Provision Green VM group
        |
        v
Apply config and secret revisions
        |
        v
Wait for all required health checks
        |
        v
Run smoke and business tests
        |
        v
Evaluate SLO/capacity/data gates
        |
     +--+--+
     |     |
     v     v
   PASS   FAIL
     |     |
     v     v
Approve   Hold / repair
cutover   / destroy Green
     |
     v
Switch production traffic
     |
     v
Soak and monitor
     |
  +--+--+
  |     |
  v     v
PASS   FAIL
  |     |
  v     v
Accept  Route back to Blue
release and reconcile
~~~

### Gate tự động có thể kiểm tra

- Tất cả VM Green trong target inventory đã healthy.
- Image digest/config revision đúng release record.
- Smoke tests và critical journey đạt.
- Error/latency của Green không vượt ngưỡng.
- Capacity và shared dependency còn headroom.
- Database migration và compatibility gate đạt.
- Traffic switch point có thể đổi và có đường rollback.
- Blue còn đủ capacity và state tương thích.

Không tự động rollback chỉ dựa trên một metric nhiễu. Với lỗi nghiêm trọng như data corruption hoặc payment duplication, có thể cần containment ngay và mở incident. Ngưỡng, cửa sổ và hành động phải được định nghĩa trước.

## 18. Rủi ro thường gặp khi triển khai Blue-Green trên VM

| Rủi ro | Nguyên nhân | Kiểm soát |
| --- | --- | --- |
| Green healthy nhưng cutover lỗi | Listener/route/target group cấu hình sai | Test route riêng, xác minh backend và listener trước |
| Một số proxy vẫn gửi tới Blue | Proxy fleet chưa nhận config mới | Theo dõi proxy revision và request backend thực tế |
| DNS cutover không đồng nhất | Resolver/client cache | Giữ cả hai endpoint hoạt động trong convergence window |
| Green thiếu capacity | Chỉ dựng đủ cho smoke test | Scale và kiểm tra load/capacity trước cutover |
| Shared DB quá tải | Blue và Green cùng warm hoặc mở pool lớn | Tính connection budget và giới hạn warm-up |
| Session bị mất | Session local không chia sẻ | Shared session hoặc token tương thích |
| Job chạy trùng | Worker/scheduler hoạt động ở cả hai nhóm | Điều phối ownership, lease và idempotency |
| Rollback gây lỗi dữ liệu | Green ghi schema/event Blue không hiểu | Expand–migrate–contract và giữ compatibility window |
| Connection cũ không drain | Keep-alive, gRPC, WebSocket hoặc timeout dài | Drain policy và deadline rõ |
| Blue không còn khởi động được | Secret/certificate/network đã bị thu hồi | Giữ dependencies và kiểm tra standby định kỳ |
| Hai nhóm drift | Cập nhật thủ công khác nhau | Image/config immutable và configuration inventory |
| Chi phí tăng ngoài dự kiến | Giữ cả hai nhóm và license quá lâu | Đặt rollback window, owner và cleanup gate |

## 19. Thực hành: Blue-Green cho Checkout API trên hai nhóm VM

**Bối cảnh:** Checkout API v4 đang chạy trên nhóm Blue gồm 4 VM. Nhóm phát hành v5 trên nhóm Green gồm 4 VM. Cả hai nhóm dùng cùng database và Pricing Service. Load balancer có thể chọn backend pool Blue hoặc Green. Green cần warm cache và kiểm tra connection pool trước khi nhận traffic.

### Phần A — Chuẩn bị hai nhóm

1. Ghi image digest, application version và config revision của Blue.
2. Tạo Green từ image v5 bất biến, áp dụng cấu hình/secret revision đã kiểm tra.
3. Kiểm tra network, IAM, firewall, certificate và dependency access.
4. Xác nhận Green đủ 4 VM healthy và capacity tương đương mục tiêu.
5. Giới hạn warm-up để không làm quá tải database/cache.
6. Đảm bảo worker/scheduler trên Green chưa tạo side effect trùng.

### Phần B — Xác minh Green

1. Đăng ký Green vào backend pool standby.
2. Chạy health check từ load balancer.
3. Gọi smoke test qua route nội bộ tới Green.
4. Chạy checkout journey với test identity và dữ liệu an toàn.
5. Đối soát order record, event và payment sandbox nếu có.
6. Kiểm tra error, latency, CPU, memory, pool và queue.
7. Xác nhận v4 và v5 cùng tương thích với database schema hiện tại.

### Phần C — Cutover

1. Ghi lại baseline Blue và release ID.
2. Xác nhận Blue vẫn healthy và có thể nhận lại traffic.
3. Đổi listener/backend pool từ Blue sang Green.
4. Xác minh request production tới Green qua backend log/metric.
5. Theo dõi traffic share, error rate, p95/p99 và dependency load.
6. Drain kết nối cũ tới Blue.
7. Giữ Blue trong rollback window.

### Phần D — Rollback thử nghiệm

1. Trong môi trường thực hành, mô phỏng lỗi ở Green bằng test flag hoặc dependency lỗi có kiểm soát.
2. Xác định gate không đạt và quyết định rollback.
3. Kiểm tra Blue còn tương thích với state Green đã tạo.
4. Chuyển listener về Blue và xác minh request mới.
5. Theo dõi SLO, session, queue và data reconciliation.
6. Ghi rõ thời gian chuyển, request in-flight và giới hạn rollback.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Blue inventory | VM ID, image digest, config revision và health |
| Green inventory | VM ID, image digest, config revision và health |
| Capacity | Instance count/type, CPU/memory, DB connection và shared dependency headroom |
| Traffic switch | Listener/route/backend pool trước và sau cutover |
| Readiness | Health check, smoke test và critical journey |
| Data compatibility | Schema, event, cache, session và side effect |
| Cutover | Thời điểm, traffic convergence, drain và metric |
| Rollback | Điều kiện kích hoạt, route trở lại, thời gian và verification |
| Soak | Error, latency, traffic, saturation và business SLI |
| Closure | Rollback window, cleanup gate, owner và release evidence |

## 20. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích mô hình hai nhóm máy Blue và Green.
2. Xây dựng hai nhóm từ image và configuration revision có thể truy vết.
3. Tính capacity và chi phí trong giai đoạn hai nhóm cùng chạy.
4. Chọn traffic switch point phù hợp giữa load balancer, reverse proxy, gateway, DNS hoặc service discovery.
5. Cấu hình health check và xác minh Green trước cutover.
6. Bảo đảm database, API, cache, session và event tương thích giữa hai nhóm.
7. Thực hiện cutover có checklist, gate và quan sát backend thực tế.
8. Xử lý connection draining, request in-flight và worker ownership.
9. Rollback traffic về Blue và xác minh state/side effect.
10. Duy trì rollback window và quyết định thời điểm cleanup nhóm cũ.
11. Đọc dashboard theo group/release và ghi lại bằng chứng cutover.

Blue-Green bằng hai nhóm máy giúp chuẩn bị phiên bản mới trong khi phiên bản hiện tại vẫn phục vụ, sau đó chuyển traffic tại một điểm điều khiển có thể quan sát. Hiệu quả của chiến lược phụ thuộc vào capacity của Green, health gate, routing convergence, connection draining và khả năng tương thích của shared state. Chỉ kết thúc release khi Green đã được xác minh dưới tải phù hợp, rollback window được xử lý và đội vận hành có đủ bằng chứng để tiếp nhận.
