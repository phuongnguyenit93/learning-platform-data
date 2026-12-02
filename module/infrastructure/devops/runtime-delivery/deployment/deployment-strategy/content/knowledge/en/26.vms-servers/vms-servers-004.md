# Thiết lập warm-up và kiểm tra máy mới trước khi phục vụ

> **Phạm vi bài học:** Máy ảo và máy chủ trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn chuẩn bị một VM/server mới, khởi động dịch vụ, làm nóng cache và connection pool, kiểm tra cấu hình/phụ thuộc, xác minh khả năng xử lý request rồi mới đưa máy vào Load Balancer. Các bước được áp dụng cho thay máy theo Rolling, Blue-Green, Canary và Recreate trên cloud hoặc hạ tầng tự quản lý.

## 1. Vì sao máy mới không nên nhận traffic ngay khi vừa khởi động?

Một VM có trạng thái RUNNING không có nghĩa ứng dụng trên máy đã sẵn sàng phục vụ. Máy có thể đã được cấp CPU/RAM và địa chỉ mạng nhưng vẫn đang:

- Chạy cloud-init hoặc bootstrap script.
- Cài agent giám sát, security agent và runtime.
- Gắn volume, mount filesystem hoặc tải artifact.
- Nhận cấu hình và secret.
- Khởi động database connection pool.
- Tải model, schema cache hoặc dữ liệu tham chiếu.
- Biên dịch JIT, khởi tạo thread pool và làm nóng cache.
- Kiểm tra kết nối đến database, queue, DNS và service phụ thuộc.
- Chạy smoke test để phát hiện lỗi cấu hình hoặc lỗi tương thích.

Nếu Load Balancer gửi traffic ngay khi process mở port, người dùng có thể gặp timeout, 5xx hoặc latency cao trong giai đoạn cold start. Một số lỗi chỉ xuất hiện ở request đầu tiên, khi cache chưa có dữ liệu hoặc connection pool chưa được thiết lập.

Ví dụ thay một máy checkout:

~~~text
VM được tạo
    |
    v
OS boot / cloud-init
    |
    v
Agent, volume, network, config, secret
    |
    v
Application process starts
    |
    v
Dependency preflight
    |
    v
Cache / JIT / connection pool warm-up
    |
    v
Synthetic validation
    |
    v
Readiness = PASS
    |
    v
Register / enable target in Load Balancer
    |
    v
Receive production traffic
~~~

Warm-up và validation tạo ra một cổng an toàn trước khi máy mới tham gia phục vụ. Máy chỉ được nhận traffic khi đã vượt qua những điều kiện phù hợp với vai trò của nó.

## 2. Phân biệt các trạng thái của VM và ứng dụng

Không nên gộp mọi trạng thái thành một chữ healthy. Một quy trình triển khai cần phân biệt ít nhất các lớp sau:

| Trạng thái | Ý nghĩa | Ví dụ bằng chứng |
| --- | --- | --- |
| Infrastructure provisioned | Cloud/provider đã tạo VM và cấp tài nguyên | Instance ID, power state, NIC, disk |
| OS booted | Hệ điều hành đã khởi động | Guest agent hoặc boot status |
| Bootstrap complete | Các bước cài đặt/cấu hình nền tảng hoàn tất | cloud-init/configuration management status |
| Process running | Ứng dụng đã chạy | systemd service active, process tồn tại |
| Application healthy | Process không ở trạng thái lỗi nghiêm trọng | Health endpoint, dependency status |
| Application ready | Ứng dụng có thể nhận request thật | Readiness endpoint thành công |
| Warmed | Các thành phần cần thiết đã được khởi tạo | Cache/pool/JIT warm-up hoàn tất |
| Validated | Kiểm tra chức năng và policy đã đạt | Smoke/synthetic test report |
| In service | Load Balancer đã cho phép nhận traffic | Target healthy và enabled |

Provider health check thường chỉ chứng minh VM hoặc agent của guest đang hoạt động. Nó không tự xác nhận nghiệp vụ của ứng dụng. Ngược lại, endpoint HTTP trả 200 cũng chưa đủ nếu endpoint đó không kiểm tra config, dependency hoặc warm-up state.

### 2.1. Health, readiness và warm-up trả lời các câu hỏi khác nhau

- **Liveness/health:** process có còn hoạt động và có cần restart hay không?
- **Readiness:** máy có thể nhận request mới ngay lúc này không?
- **Warm-up:** các tài nguyên cần thiết đã đạt trạng thái ổn định để phục vụ chưa?
- **Synthetic validation:** một luồng đại diện có thực sự hoạt động đúng không?

Một máy có thể healthy nhưng chưa ready. Ví dụ HTTP server vẫn chạy trong khi database pool chưa tạo được kết nối. Không nên restart process chỉ vì dependency tạm thời chưa sẵn sàng nếu restart không giải quyết được nguyên nhân.

## 3. Thiết kế quy trình warm-up theo các giai đoạn

Một quy trình dễ vận hành chia thành các giai đoạn có trạng thái và timeout riêng:

1. **Provision:** tạo VM, disk, network interface, security group/firewall và identity.
2. **Bootstrap:** cập nhật cấu hình nền, cài agent, mount volume và cài runtime.
3. **Configure:** tải artifact, config revision và secret reference.
4. **Start:** khởi động service và chờ process ổn định.
5. **Preflight:** xác thực config, DNS, TLS, quyền truy cập và dependency bắt buộc.
6. **Warm:** mở connection pool, nạp cache, JIT/model hoặc dữ liệu tham chiếu.
7. **Validate:** chạy smoke test/synthetic request không gây side effect ngoài ý muốn.
8. **Admit:** đăng ký hoặc enable target trong Load Balancer.
9. **Observe:** theo dõi latency, error, saturation và business signal khi traffic tăng.

~~~text
Provision -> Bootstrap -> Configure -> Start
                                     |
                                     v
                                  Preflight
                                     |
                                     v
                                    Warm
                                     |
                                     v
                                  Validate
                                     |
                               all gates PASS?
                                  /      \
                                No        Yes
                                |          |
                             Hold /      Admit target
                             Repair          |
                                |             v
                                +--------> Observe
                                              |
                                      Stable under traffic?
                                         /       \
                                       No         Yes
                                       |           |
                                  Drain/Disable   Complete
                                  and investigate
~~~

Mỗi giai đoạn nên ghi timestamp, kết quả và lý do thất bại. Nhờ vậy có thể phân biệt boot chậm, tải artifact chậm, dependency lỗi hay warm-up kéo dài.

## 4. Chuẩn bị image và bootstrap cho VM mới

Golden image hoặc machine image đã được chuẩn hóa giúp giảm thời gian bootstrap và hạn chế khác biệt giữa các instance. Image nên chứa những thành phần ổn định:

- OS baseline và security patch đã kiểm thử.
- Runtime, thư viện hệ thống và package cần thiết.
- Monitoring/logging/security agents.
- User, group, directory và permission cơ bản.
- Systemd unit hoặc service supervisor.
- Công cụ bootstrap và preflight.
- CA bundle và cấu hình trust không chứa private key.
- Phiên bản agent và metadata có thể truy vết.

Các giá trị phụ thuộc môi trường như endpoint, region, config revision và secret nên được inject khi provision hoặc lúc service khởi động theo policy.

### 4.1. Bootstrap phải idempotent

Bootstrap có thể bị gọi lại khi provisioning retry hoặc automation phục hồi. Script nên kiểm tra trạng thái trước khi thay đổi:

- Tạo thư mục bằng lệnh an toàn khi thư mục đã tồn tại.
- Cài package theo version được pin.
- Không append lặp cùng một dòng vào config.
- Không tạo user hoặc credential trùng.
- Không xóa dữ liệu ứng dụng đang tồn tại.
- Ghi trạng thái từng bước và trả lỗi rõ ràng.

Không dùng script bootstrap để thực hiện migration dữ liệu nghiệp vụ mỗi lần VM khởi động. Migration cần workflow riêng, ledger và cơ chế lock.

### 4.2. Ví dụ cloud-init tối giản

~~~yaml
#cloud-config
package_update: true
packages:
  - curl
  - jq
  - ca-certificates
write_files:
  - path: /usr/local/bin/instance-preflight
    owner: root:root
    permissions: "0755"
    content: |
      #!/usr/bin/env bash
      set -euo pipefail
      test -x /opt/checkout/bin/server
      test -r /etc/checkout/application.yaml
      test -d /var/lib/checkout
      curl --fail --silent --show-error \
        --max-time 3 http://127.0.0.1:8080/bootstrap-ready
runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, checkout.service]
  - [systemctl, start, checkout.service]
~~~

Đây là ví dụ minh họa; đường dẫn và endpoint phải được thay theo image/service thật. cloud-init cần hoàn tất các bước được giao trước khi pipeline đánh giá bootstrap complete. Việc service start thành công không tự chứng minh warm-up đã đạt.

### 4.3. Theo dõi cloud-init và systemd

Trên Linux VM, có thể kiểm tra:

~~~bash
cloud-init status --long
systemctl status checkout.service
journalctl -u checkout.service --since "10 minutes ago"
journalctl -u cloud-init --since "10 minutes ago"
~~~

Các lệnh này giúp xác định bước bootstrap hoặc service nào đang chậm/lỗi. Tên service và log path có thể khác giữa distro/image. Không coi việc cloud-init đã hoàn tất là điều kiện duy nhất để đưa máy vào LB.

## 5. Kiểm tra cấu hình và secret trước khi khởi động traffic

Máy mới phải nhận đúng cấu hình cho environment, region và release. Kiểm tra:

- Service name và application version.
- Image/package digest hoặc release ID.
- Config revision và schema version.
- Environment/region/cluster identity.
- Required key, type, range và unit.
- Secret reference có tồn tại và workload identity có quyền đọc.
- Certificate còn hạn, hostname/SAN đúng và trust chain hợp lệ.
- Endpoint dependency không trỏ nhầm staging hoặc region khác.
- Firewall/security group cho phép đúng luồng kết nối.

Không ghi secret value vào cloud-init log, process argument, metadata công khai hoặc output pipeline. Log chỉ nên ghi secret reference/version không nhạy cảm.

### 5.1. Fail closed với cấu hình quan trọng

Nếu thiếu database credential, TLS verification bị tắt ngoài policy hoặc currency/region sai, máy không được Ready. Không tự điền default nguy hiểm chỉ để qua health check.

### 5.2. Kiểm tra tương thích trước khi nhận traffic

Trong Rolling hoặc Blue-Green, máy cũ và mới có thể cùng truy cập database, queue và cache. Xác minh app mới tương thích với schema và message hiện tại. Nếu rollback cần quay về máy cũ, máy cũ phải tiếp tục đọc được dữ liệu mà phiên bản mới đã ghi.

## 6. Preflight dependency trước khi warm-up

Preflight xác nhận các điều kiện nền tảng cần cho service. Không phải dependency nào cũng phải có mặt để máy Ready; phân loại dependency bắt buộc và tùy chọn.

| Hạng mục | Kiểm tra | Ví dụ lỗi |
| --- | --- | --- |
| DNS | Resolve hostname đúng | Resolver sai hoặc record chưa propagate |
| Network | Kết nối đến port/endpoint cần thiết | Firewall hoặc route thiếu |
| TLS | Handshake và certificate validation | CA/SAN/expiry không hợp lệ |
| Database | Authentication và read-only query | Credential sai hoặc pool limit |
| Cache | Ping/read/write test an toàn | Endpoint sai hoặc auth lỗi |
| Queue | Kết nối và quyền consume/produce theo role | ACL thiếu |
| Object storage | Đọc object kiểm thử được phép | IAM policy sai |
| Secret manager | Resolve reference và permission | Workload identity thiếu quyền |
| Time sync | Clock lệch trong giới hạn | Token/TLS hoặc timestamp lỗi |

### 6.1. Tránh biến preflight thành tải gây sự cố

- Dùng request nhẹ và giới hạn số lần.
- Không chạy full table scan để chứng minh database hoạt động.
- Không publish message thật vào production queue chỉ để test.
- Không gửi email/payment/shipment thật.
- Không retry vô hạn khi dependency đang outage.
- Áp dụng timeout, backoff và jitter.

### 6.2. Dependency tùy chọn

Một service có thể vẫn phục vụ endpoint đọc dù analytics sink tạm thời không hoạt động. Readiness policy nên phản ánh khả năng phục vụ chức năng cốt lõi. Nếu mọi dependency đều bị đưa vào readiness, một lỗi phụ có thể loại toàn bộ fleet khỏi LB.

## 7. Warm-up ứng dụng: cache, pool, JIT và dữ liệu tham chiếu

Warm-up làm cho instance mới đạt hiệu năng gần steady state trước khi nhận phần traffic đáng kể.

### 7.1. Connection pool

Ứng dụng có thể tạo một số kết nối đến database hoặc dependency trước khi Ready. Cần kiểm soát:

- Min/max pool size.
- Connection lifetime và idle timeout.
- TLS/authentication.
- Tổng số connection khi nhiều VM cùng khởi động.
- Retry/backoff khi database chưa nhận connection.
- Health khi pool cạn hoặc connection bị stale.

Nếu đồng loạt tạo 100 VM và mỗi VM mở 50 connection, database có thể bị connection storm. Dùng staggered startup, giới hạn concurrency và pool sizing theo capacity database.

### 7.2. Cache

Cache có thể chứa:

- Danh mục hoặc cấu hình ít thay đổi.
- Routing table.
- Permission/policy snapshot.
- Metadata tenant/region.
- Reference data cần cho request phổ biến.

Warm cache bằng tập dữ liệu có giới hạn và nguồn chuẩn. Xác minh version/TTL. Không preload toàn bộ dữ liệu lớn nếu nó làm tăng thời gian boot, memory pressure hoặc gây tải database.

### 7.3. JIT và runtime initialization

Runtime có thể cần thời gian biên dịch JIT, tạo thread pool, tải class/module hoặc khởi tạo model. Synthetic workload nên đại diện các code path quan trọng nhưng có giới hạn concurrency để không gây overload.

### 7.4. Cache cục bộ và cache dùng chung

Cache local của từng VM cần warm riêng. Cache dùng chung có thể đã warm bởi fleet khác nhưng vẫn cần xác minh key/schema/namespace tương thích. Không để hai version ghi đè key cùng tên với format khác trong lúc rollout.

### 7.5. Warm-up phải an toàn khi chạy lặp

Warm-up script có thể chạy lại sau reboot hoặc retry. Hãy dùng thao tác đọc hoặc write test vào namespace riêng có TTL và cleanup. Không tạo đơn hàng/payment thật, không tiêu thụ queue production hoặc phát event nghiệp vụ chỉ để làm nóng máy.

## 8. Thiết kế readiness endpoint cho máy mới

Load Balancer cần một tín hiệu phản ánh khả năng nhận request. Endpoint readiness nên chỉ trả thành công khi các điều kiện bắt buộc đã đạt.

Ví dụ response:

~~~json
{
  "status": "ready",
  "service": "checkout",
  "version": "2.4.1",
  "config_revision": "checkout-config-v2",
  "warmup": {
    "database_pool": "ready",
    "reference_cache": "ready",
    "runtime": "ready"
  }
}
~~~

Ví dụ này minh họa payload nội bộ. Endpoint công khai cho LB có thể chỉ trả status code và không tiết lộ chi tiết dependency hoặc config.

### 8.1. Ba endpoint có thể tách riêng

- /livez: process còn hoạt động.
- /readyz: instance có thể nhận traffic mới.
- /warmup-status: tiến độ warm-up dành cho automation/monitoring nội bộ.

Nếu warm-up chưa xong, /readyz trả mã không thành công theo contract của LB. Khi hoàn tất, ứng dụng cập nhật trạng thái ready một cách nhất quán.

### 8.2. Không dùng liveness để chờ dependency

Nếu database tạm thời không truy cập được, readiness có thể false để ngừng nhận traffic mới. Liveness không nên fail chỉ vì dependency ngoài tạm thời lỗi, nếu restart process không giúp phục hồi. Tránh tạo restart loop khiến mọi VM cùng khởi động lại trong lúc dependency đang outage.

### 8.3. Readiness phải cập nhật khi instance bắt đầu drain

Khi chuẩn bị thay hoặc tắt máy:

1. Đánh dấu instance không nhận request mới.
2. Chờ LB ngừng gửi traffic mới.
3. Hoàn tất request đang chạy trong giới hạn grace period.
4. Flush telemetry/queue checkpoint nếu cần.
5. Dừng service và tắt VM.

Readiness và LB deregistration cần phối hợp; chỉ trả not-ready không đảm bảo mọi connection đang tồn tại lập tức biến mất.

## 9. Đưa máy vào Load Balancer theo cách có kiểm soát

Máy chỉ nên nhận traffic sau khi preflight, warm-up và validation đạt. Quy trình đăng ký target có thể khác theo cloud provider:

- Tạo instance/target group association.
- Đăng ký target ở trạng thái ban đầu chưa healthy.
- Health check từ LB đến readiness endpoint.
- Chờ target healthy liên tục theo số lần success yêu cầu.
- Bật traffic hoặc tăng weight.
- Theo dõi error/latency và saturation.

### 9.1. Health check không thay synthetic validation

Health check thường là request đơn giản, chạy định kỳ. Nó phù hợp xác nhận endpoint sẵn sàng nhưng không thay thế smoke test cho luồng nghiệp vụ. Pipeline nên chạy synthetic test nội bộ trước khi cho target nhận production traffic.

### 9.2. Slow start và gradual traffic

Một số Load Balancer/service mesh hỗ trợ slow start hoặc weighted routing. Có thể tăng traffic theo nấc, ví dụ:

~~~text
Target mới healthy
      |
      v
  1% traffic
      |
   Observe
      |
      v
  5% traffic
      |
   Observe
      |
      v
  25% traffic
      |
   Observe
      |
      v
  50% traffic
      |
   Observe
      |
      v
  100% traffic
~~~

Các tỷ lệ chỉ là ví dụ. Chọn ramp dựa trên blast radius, capacity, sample size và guardrail. Một VM mới có thể chịu 1% request nhưng vẫn bị quá tải nếu request nặng hoặc pool size nhỏ.

### 9.3. Connection draining

Khi loại máy cũ khỏi fleet, LB cần ngừng request mới và cho request đang chạy hoàn tất trong thời gian drain. Kiểm tra keep-alive, WebSocket, gRPC stream và long-running request. Drain timeout phải phù hợp với request duration và ứng dụng phải xử lý graceful shutdown.

## 10. Kiểm tra chức năng bằng synthetic test

Synthetic validation gửi request có kiểm soát để xác nhận hành vi đại diện. Có thể chạy từ pipeline runner hoặc một probe nội bộ đến địa chỉ riêng của VM trước khi đăng ký LB.

Ví dụ checklist:

- GET health/readiness endpoint.
- Đọc một record test hoặc reference data.
- Gọi dependency read-only.
- Xác thực response schema và version.
- Kiểm tra TLS và authentication.
- Chạy một transaction sandbox có thể cleanup nếu môi trường cho phép.
- Xác minh log/trace được tạo và mang đúng release metadata.

### 10.1. Không dùng production side effect trong smoke test

Không tạo payment, gửi email, tạo shipment hoặc publish event nghiệp vụ thật chỉ để chứng minh máy mới hoạt động. Nếu cần end-to-end test, dùng test tenant/account và provider sandbox, hoặc thiết kế operation idempotent có thể đối soát.

### 10.2. Synthetic test phải có timeout và cleanup

Mỗi test cần:

- Timeout tổng và timeout từng request.
- Correlation ID.
- Test data có owner và TTL.
- Cleanup an toàn.
- Kết quả có thể truy vết theo instance ID/release ID.
- Không ghi credential hoặc payload nhạy cảm vào report.

## 11. Warm-up trong Rolling Update trên VM/server

Rolling replacement thay từng máy hoặc từng nhóm máy trong fleet. Một quy trình tổng quát:

1. Tạo VM mới từ image đã kiểm thử.
2. Bootstrap và cấu hình.
3. Warm-up, validate và chờ LB target healthy.
4. Cho máy mới nhận traffic theo ramp.
5. Quan sát SLI và business metrics.
6. Chỉ sau khi máy mới ổn định mới deregister máy cũ.
7. Drain connection và tắt máy cũ.
8. Lặp lại cho nhóm tiếp theo.

### 11.1. Giữ đủ capacity trong lúc thay máy

Nếu fleet cần bốn máy để phục vụ peak traffic, không được loại máy cũ trước khi máy mới đủ capacity. Tạo surge capacity hoặc thay theo batch nhỏ. Tính cả thời gian VM boot, image pull, warm-up và LB health check.

### 11.2. Batch size và max unavailable

Một số VM fleet manager cung cấp tham số tương tự minimum healthy percentage, maximum batch size hoặc maximum unavailable. Đây là chính sách của công cụ/provider, không phải PDB của Kubernetes. Xác định rõ số máy có thể đồng thời ngừng phục vụ.

### 11.3. Không nhầm target healthy với fleet healthy

Một target mới healthy chưa chứng minh toàn fleet đủ capacity. Khi thay nhiều máy, theo dõi tổng healthy target count, traffic distribution, CPU/memory và dependency pool.

## 12. Warm-up trong Blue-Green

Blue-Green chạy hai pool riêng:

~~~text
                Load Balancer
                      |
                 traffic switch
                  /       \
                 /         \
          Blue pool       Green pool
          old image       new image
          warm/serving    warm/validate
          Config C1       Config C2
~~~

Trình tự:

1. Blue tiếp tục nhận traffic.
2. Tạo Green từ image/config revision mới.
3. Bootstrap toàn bộ VM Green.
4. Warm-up từng máy và kiểm tra target healthy.
5. Chạy synthetic test qua Green private route.
6. Xác nhận capacity Green đủ nhận traffic dự kiến.
7. Chuyển traffic theo nấc hoặc cutover.
8. Giữ Blue trong rollback window.
9. Nếu Green lỗi, chuyển traffic về Blue và xác minh data/config compatibility.

Không xóa Blue ngay sau khi Green vừa healthy. Blue còn là đường rollback cho đến khi release qua observation window và quyết định retire được phê duyệt.

## 13. Warm-up trong Canary

Canary chỉ đưa một phần traffic đến một nhóm VM candidate. Cần phân biệt warm-up traffic với user traffic:

- Warm-up request có thể được gửi nội bộ trước khi target được mở.
- Canary user traffic chỉ bắt đầu sau khi readiness và synthetic gate đạt.
- Theo dõi riêng candidate/stable theo version, region và instance pool.
- Không gộp lỗi warm-up vào error rate của user traffic mà không gắn nhãn.
- Dừng tăng traffic khi error, latency, saturation hoặc business guardrail xấu.

Một Canary có warm-up chưa đủ vẫn có thể nhận traffic nếu LB chỉ kiểm tra TCP port. Hãy dùng readiness endpoint và target registration policy để chặn tình trạng này.

## 14. Recreate và warm-up trước khi mở lại dịch vụ

Recreate dừng máy hoặc pool cũ rồi khởi động phiên bản mới. Chiến lược này có thể có downtime trong khoảng boot và warm-up.

Để giảm thời gian gián đoạn:

- Chuẩn bị image và config trước change window.
- Tạo snapshot/image có kiểm chứng.
- Chạy preflight trên staging hoặc máy test.
- Tải artifact và dependency trước nếu policy cho phép.
- Tách thời gian boot khỏi thời gian warm-up.
- Chỉ mở LB khi target healthy và synthetic test đạt.
- Giữ phương án khôi phục image/config cũ.

Nếu downtime không chấp nhận được, Recreate có thể không phù hợp. Nhưng dù chọn chiến lược nào, không bỏ qua validation chỉ để rút ngắn thời gian máy mới gia nhập fleet.

## 15. Quan sát warm-up và quyết định admit

Ghi nhận thời gian và kết quả từng giai đoạn để tìm bottleneck:

| Tín hiệu | Mục đích |
| --- | --- |
| vm_boot_duration_seconds | Thời gian từ create đến OS boot |
| bootstrap_duration_seconds | Thời gian cloud-init/configuration hoàn tất |
| artifact_fetch_duration_seconds | Thời gian tải artifact |
| app_start_duration_seconds | Thời gian process khởi động |
| dependency_preflight_failures_total | Lỗi kết nối/permission/dependency |
| warmup_duration_seconds | Thời gian warm-up |
| warmup_cache_entries | Số entry cache đã nạp |
| db_pool_ready_connections | Số connection đã sẵn sàng |
| synthetic_validation_total | Kết quả synthetic test |
| lb_target_healthy | Trạng thái target |
| time_to_first_successful_request | Thời gian đến request thành công đầu tiên |
| instance_cpu/memory | Saturation trong warm-up và sau admit |

### 15.1. Gắn nhãn theo release và instance

Telemetry nên có service, application version, image/build digest reference, config revision, environment, region, instance ID và deployment batch. Không dùng secret hoặc user identifier làm metric label.

### 15.2. Đặt ngưỡng dựa trên baseline

Ví dụ, nếu warm-up bình thường mất 90 giây nhưng máy mới mất 8 phút, pipeline nên cảnh báo hoặc giữ target chưa admit. Ngưỡng cần dựa trên loại instance, image, workload và dependency; không dùng một timeout chung cho mọi service.

### 15.3. Theo dõi sau khi admit

Một máy có thể vượt smoke test nhưng lỗi khi nhận tải thật. Trong giai đoạn đầu, theo dõi:

- 5xx/timeout và request rate.
- p95/p99 latency.
- CPU, memory, disk I/O và network.
- Connection pool exhaustion.
- Cache hit ratio và eviction.
- Queue lag/retry nếu máy chạy worker.
- Business success/error rate.
- LB target health và connection reset.

## 16. Xử lý warm-up thất bại và timeout

Nếu một bước thất bại, giữ máy ở trạng thái chưa nhận traffic. Phân loại lỗi:

| Nhóm lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Bootstrap | Package/configuration fail | Giữ out of service, xem log, retry idempotent step |
| Config/secret | Key thiếu, permission denied | Sửa nguồn config/identity, không dùng default nguy hiểm |
| Network | DNS/TLS/firewall fail | Kiểm tra route, SG/firewall, certificate |
| Dependency | Database/queue unavailable | Backoff có giới hạn, kiểm tra dependency health |
| Warm-up | Cache load/JIT/pool timeout | Xác định bottleneck, giữ readiness false |
| Synthetic test | Response sai hoặc side effect | Không admit, lưu evidence và điều tra |
| LB health | Target không healthy | Kiểm tra port/path/protocol/SG và readiness |
| Capacity | CPU/memory quá tải | Thay instance type, giới hạn warm-up concurrency hoặc scale capacity |

### 16.1. Timeout tổng và timeout từng bước

Đặt deadline cho từng stage và toàn bộ provisioning. Ví dụ:

- OS boot deadline.
- Bootstrap deadline.
- Application start deadline.
- Dependency preflight deadline.
- Warm-up deadline.
- Synthetic validation deadline.
- LB health stabilization window.

Tổng thời gian phải nằm trong RTO hoặc rollout deadline. Một retry không được kéo dài vô hạn.

### 16.2. Retry có backoff

Retry chỉ áp dụng cho lỗi transient. Dùng exponential backoff, jitter và maximum attempts. Lỗi config syntax, permission denied hoặc certificate mismatch thường cần sửa nguyên nhân, không retry liên tục.

### 16.3. Không admit khi trạng thái UNKNOWN

Nếu pipeline mất kết nối sau khi đăng ký target hoặc bật traffic, truy vấn trạng thái LB/provider trước khi retry. Không biết target đã nhận traffic hay chưa thì phải reconcile trước khi tiếp tục.

## 17. Bảo mật và an toàn vận hành

- Dùng instance identity/role thay credential tĩnh khi có thể.
- Giới hạn quyền bootstrap chỉ trong phạm vi cần thiết.
- Không đưa secret vào user-data có thể đọc rộng hoặc lưu log lâu dài.
- Ký/verify artifact hoặc dùng image provenance theo policy.
- Pin package/image version; tránh tải script mutable từ URL không kiểm chứng.
- Bật disk encryption và network policy phù hợp.
- Chỉ mở readiness/management endpoint trên network nội bộ.
- Bảo vệ warm-up endpoint khỏi request public có thể gây tải.
- Ghi audit ai tạo, admit, drain hoặc terminate instance.
- Xóa credential tạm và workspace sau khi bootstrap hoàn tất.
- Không cho phép synthetic test tạo side effect thật.

## 18. Runbook đưa một VM mới vào phục vụ

### Trước khi tạo máy

- Chọn image/version đã kiểm thử.
- Ghi release ID, image digest và config revision.
- Xác nhận capacity và placement.
- Xác nhận firewall, IAM/instance role và secret access.
- Xác định readiness contract và warm-up checklist.
- Xác định rollback pool/image và thời gian giữ máy cũ.

### Trong bootstrap

1. Tạo VM và ghi instance ID.
2. Chờ OS boot.
3. Chờ cloud-init/configuration management hoàn tất.
4. Xác minh agent, disk, mount và network.
5. Tải artifact/config/secret reference.
6. Khởi động application service.
7. Chạy dependency preflight.
8. Warm-up cache, pool và runtime.
9. Chạy synthetic validation.
10. Xác nhận readiness và version metadata.

### Khi admit

- Đăng ký target hoặc bật target theo cơ chế provider.
- Chờ LB health check đạt liên tục.
- Tăng traffic theo nấc nếu có thể.
- Theo dõi error, latency, saturation và business metric.
- Chỉ retire máy cũ khi capacity mới đã được xác nhận.

### Khi thất bại

- Giữ target mới out of service.
- Lưu bootstrap log, systemd journal, preflight report và instance metadata.
- Không xóa máy ngay nếu cần điều tra.
- Sửa lỗi hoặc thay máy mới từ image/config đã kiểm chứng.
- Nếu đã nhận traffic, drain target và xác minh request đang chạy.
- Quay traffic về pool ổn định nếu guardrail fail.
- Ghi lại thời gian warm-up và nguyên nhân.

## 19. Bài thực hành: warm-up VM checkout trước khi nhận traffic

### Mục tiêu

- Tạo một VM từ image chuẩn.
- Theo dõi bootstrap và application start.
- Kiểm tra config, secret reference và dependency.
- Warm-up database pool và reference cache.
- Chạy synthetic validation.
- Đăng ký target vào LB sau khi readiness đạt.
- Mô phỏng lỗi và giữ target out of service.
- Thực hành Rolling và Blue-Green cutover/rollback.

### Điều kiện lab

- Cloud account sandbox hoặc VM hypervisor nội bộ.
- Hai image checkout v1 và v2.
- Một Load Balancer/target group thử nghiệm.
- Database/cache sandbox.
- Readiness endpoint và synthetic test script.
- Monitoring dashboard.
- Không dùng dữ liệu khách hàng hoặc credential production.

### Thực hành A — Tạo VM và bootstrap

1. Tạo VM từ image đã pin.
2. Ghi instance ID, image version và config revision.
3. Theo dõi cloud-init status.
4. Xác nhận agent, disk mount, network và systemd service.
5. Kiểm tra log bootstrap.
6. Xác nhận application process chạy nhưng readiness vẫn false.

### Thực hành B — Preflight và warm-up

1. Kiểm tra DNS, TLS và database connectivity.
2. Xác minh secret reference được resolve.
3. Mở connection pool theo giới hạn.
4. Nạp reference cache với tập dữ liệu lab.
5. Chạy warm-up request trên network nội bộ.
6. Xác nhận cache/pool/runtime state đạt.
7. Ghi warmup duration và config revision.

### Thực hành C — Synthetic validation và admit

1. Gửi request read-only qua private endpoint.
2. Kiểm tra response schema và service version.
3. Chạy transaction test sandbox có cleanup.
4. Xác nhận readiness trả thành công.
5. Đăng ký target vào LB.
6. Chờ health check ổn định.
7. Tăng traffic theo nấc và theo dõi metric.

### Thực hành D — Failure drill

1. Tạo config thiếu key bắt buộc.
2. Xác nhận preflight fail và target không được admit.
3. Khôi phục config đúng và chạy lại bước idempotent.
4. Mô phỏng database unavailable trong warm-up.
5. Xác nhận readiness false nhưng process không restart loop.
6. Khôi phục database và kiểm tra warm-up retry.
7. Mô phỏng synthetic test trả response sai và giữ target out of service.

### Thực hành E — Rolling và Blue-Green

1. Giữ v1 đang nhận traffic.
2. Tạo nhóm VM v2.
3. Warm-up và validate từng máy v2.
4. Chuyển một phần traffic sang v2.
5. Theo dõi error, latency và business success.
6. Nếu gate fail, drain v2 và route về v1.
7. Nếu gate pass, tăng traffic rồi retire v1 sau rollback window.
8. Ghi release, image, config, warm-up và decision evidence.

### Nhật ký lab

| Mốc | Instance group | Stage | Readiness | LB traffic | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 | In service | PASS | 100% v1 | Stable |
| Provision | v2 | OS/bootstrap | Chưa đạt | 0% v2 | Hold |
| Configure | v2 | Preflight | Chưa đạt | 0% v2 | Dependency/config check |
| Warm | v2 | Cache/pool/JIT | Chưa đạt | 0% v2 | Warm-up |
| Validate | v2 | Synthetic | PASS | 0% v2 | Ready to admit |
| Canary | v1/v2 | Observe | PASS | 95/5 | Monitor |
| Failure drill | v2 | Synthetic fail | FAIL | 100% v1 | Drain/rollback |
| Complete | v2 | Stable | PASS | 100% v2 | Retire v1 after window |

Các tỷ lệ và trạng thái trong bảng chỉ minh họa. Ghi instance ID, image digest, config revision, stage timestamps, test report và LB target state để tái lập.

## 20. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| VM RUNNING được coi là Ready | Traffic đến máy chưa bootstrap xong | Tách infrastructure, process và application readiness |
| Chỉ kiểm tra TCP port | Process mở port nhưng dependency/cache chưa sẵn sàng | Readiness endpoint và synthetic test |
| Warm-up bằng production transaction | Tạo đơn/payment/event thật | Read-only hoặc sandbox test có cleanup |
| Mọi VM warm-up đồng thời | Connection/cache storm lên dependency | Stagger và giới hạn concurrency |
| Readiness phụ thuộc mọi dịch vụ phụ | Một dependency tùy chọn làm cả fleet out of service | Phân loại critical và optional dependency |
| Liveness fail khi DB tạm lỗi | Restart loop và tăng tải | Dùng readiness cho dependency availability |
| Cập nhật config sau khi boot mà app không reload | Máy dùng config cũ | Pin revision hoặc triển khai reload có xác minh |
| Admit ngay khi health check đầu tiên pass | Cold cache/latency spike | Yêu cầu success ổn định và soak/ramp |
| Không kiểm tra capacity toàn fleet | Target mới healthy nhưng tổng fleet thiếu năng lực | Theo dõi healthy count và traffic distribution |
| Không drain máy cũ | Request đang chạy bị cắt | Deregistration delay và graceful shutdown |
| Không giữ pool cũ trong rollback window | Không thể failback nhanh | Giữ Blue/stable theo policy |
| Retry vô hạn khi preflight fail | Tăng tải và che lỗi cấu hình | Deadline, backoff và phân loại lỗi |
| Không gắn version/config revision | Khó điều tra máy nào nhận traffic | Release metadata và telemetry |
| Xóa VM lỗi ngay | Mất log/bằng chứng | Giữ forensic evidence theo retention |
| Dùng script bootstrap mutable | Cùng image nhưng máy có trạng thái khác | Pin artifact/script và provenance |

## 21. Tự kiểm tra kiến thức

1. Vì sao VM ở trạng thái RUNNING chưa đủ điều kiện nhận traffic?
2. Phân biệt infrastructure health, application health, readiness và warm-up.
3. Vì sao bootstrap script cần idempotent?
4. Những dependency nào nên được preflight trước khi admit?
5. Vì sao không nên mở connection pool đồng loạt trên toàn bộ VM mới?
6. Cache/JIT warm-up nên được thực hiện thế nào để không tạo side effect?
7. Readiness và liveness khác nhau ra sao khi database tạm thời unavailable?
8. Vì sao synthetic validation nên chạy trước khi target nhận production traffic?
9. Load Balancer slow start và connection draining phục vụ mục tiêu nào?
10. Khi nào cần giữ Blue/stable pool trong rollback window?
11. Vì sao Canary warm-up traffic cần được phân biệt với user traffic?
12. Khi pipeline timeout sau khi đăng ký target, cần làm gì trước khi retry?
13. Vì sao một target healthy không chứng minh toàn fleet đủ capacity?
14. Những tín hiệu nào giúp tìm bottleneck trong warm-up?

**Gợi ý đối chiếu:** (1) OS có thể boot nhưng app/config/dependency/cache chưa sẵn sàng; (2) provider/OS, process, khả năng nhận request và trạng thái tối ưu steady-state là các lớp khác nhau; (3) retry/reboot không tạo trạng thái trùng hoặc sai; (4) DNS, network, TLS, database, cache, queue, object storage và secret theo vai trò; (5) tránh connection storm và làm quá tải dependency; (6) dùng request giới hạn, read-only hoặc dữ liệu test có cleanup; (7) readiness có thể false để ngừng traffic, liveness không nên restart chỉ vì dependency ngoài lỗi; (8) phát hiện lỗi chức năng/config trước khi ảnh hưởng user; (9) slow start tăng tải dần, draining ngừng request mới và cho request cũ hoàn tất; (10) khi cần đường failback nhanh trong observation/rollback window; (11) để phân biệt hoạt động chuẩn bị với traffic người dùng và đo đúng error/latency; (12) query trạng thái target/provider rồi reconcile trước retry; (13) capacity tổng còn phụ thuộc healthy count, request mix và saturation; (14) boot/bootstrap/artifact/app/preflight/warm-up duration, pool/cache, CPU/memory và dependency errors.

---

**Nguyên tắc vận hành:** chỉ đưa máy vào phục vụ khi bootstrap, cấu hình, dependency preflight, warm-up và synthetic validation đều đạt. Readiness phải phản ánh khả năng nhận request thật; Load Balancer chỉ tăng traffic sau khi target healthy ổn định. Giữ đủ capacity và pool rollback trong thời gian quan sát, đồng thời ghi lại image, config revision và thời gian từng giai đoạn để có thể chẩn đoán và tái lập.
