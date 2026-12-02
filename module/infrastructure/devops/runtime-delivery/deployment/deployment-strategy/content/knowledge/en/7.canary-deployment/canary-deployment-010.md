# Xác nhận hoàn tất Canary và thu hồi phiên bản đối chứng

Một đợt Canary chỉ hoàn tất khi phiên bản mới đã nhận toàn bộ lưu lượng dự kiến, đáp ứng các tiêu chí vận hành và nghiệp vụ trong khoảng quan sát đã thống nhất, đồng thời các đường đi còn lại tới phiên bản đối chứng đã được xử lý. Sau đó, đội vận hành mới thu hồi phiên bản đối chứng theo kế hoạch giữ khả năng rollback.

Bài học này thuộc chương **Triển khai Canary** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Nội dung hướng dẫn cách xác nhận bản Canary đủ điều kiện trở thành phiên bản ổn định, kiểm tra traffic đã hội tụ, xử lý kết nối và tác vụ còn gắn với bản đối chứng, bảo toàn khả năng phục hồi rồi thu hồi tài nguyên cũ an toàn trên Kubernetes hoặc cloud.

## 1. Phân biệt hoàn tất Canary, promote và thu hồi phiên bản đối chứng

Trong một đợt Canary, có hai phiên bản cùng tồn tại:

- **Phiên bản đối chứng (control/stable):** bản đang phục vụ phần lớn lưu lượng và cung cấp baseline để so sánh.
- **Phiên bản Canary (candidate):** bản mới nhận một phần lưu lượng hoặc một cohort được chọn để đánh giá.

Khi Canary đạt 100% lưu lượng, điều đó có nghĩa router đã đặt phiên bản mới làm backend phục vụ chính theo cấu hình. Đây là bước **promote**. Đợt phát hành vẫn cần thời gian ổn định sau promote và xác minh các đường đi khác như worker, webhook, callback hoặc kết nối dài.

**Thu hồi phiên bản đối chứng** là bước ngừng phục vụ và giải phóng tài nguyên của bản cũ sau khi không còn nhu cầu dùng nó làm control hoặc rollback trực tiếp. Thu hồi không đồng nghĩa xóa ngay image, manifest, cấu hình và thông tin release. Những thành phần này cần được lưu theo thời hạn rollback và chính sách lưu trữ của tổ chức.

| Giai đoạn | Trạng thái traffic | Việc cần chứng minh |
| --- | --- | --- |
| Canary | Stable nhận phần lớn, Canary nhận một phần | Bản mới có tín hiệu đủ tốt trên phạm vi thử nghiệm |
| Promote | Tăng dần hoặc chuyển Canary lên 100% | Bản mới đáp ứng SLO và luồng nghiệp vụ ở quy mô production |
| Stabilize | Canary là backend chính; control được giữ làm dự phòng | Không còn lỗi mới, traffic đã hội tụ và dữ liệu nhất quán |
| Retire control | Control không còn nhận traffic hoặc tác vụ | Không còn kết nối, consumer hay phụ thuộc cần bản cũ; rollback vẫn có đường thực hiện |
| Close release | Release mới được ghi nhận là ổn định | Hồ sơ, dashboard, runbook và cấu hình mong muốn đã cập nhật |

Không nên gộp các giai đoạn này thành một thao tác. Việc đổi weight sang 100% có thể hoàn thành trong vài giây, trong khi connection draining, quan sát lỗi hiếm và đối soát dữ liệu có thể cần lâu hơn.

## 2. Xác định tiêu chí hoàn tất trước khi promote

Trước khi bắt đầu Canary, nhóm cần thống nhất điều kiện để tăng tỷ lệ, promote, dừng hoặc rollback. Tiêu chí không nên được đặt sau khi đã nhìn thấy kết quả vì khi đó quyết định dễ bị ảnh hưởng bởi áp lực hoàn thành phát hành.

Một bộ tiêu chí promote nên bao gồm:

1. **Đủ phạm vi:** các endpoint, luồng nghiệp vụ, tenant hoặc cohort quan trọng đã được thử nghiệm; không chỉ có một endpoint health trả về thành công.
2. **Đủ mẫu:** số request, người dùng hoặc giao dịch tối thiểu đã đạt yêu cầu của kế hoạch; các luồng ít xảy ra nhưng quan trọng đã được kiểm tra riêng.
3. **Đạt SLO:** tỷ lệ lỗi, latency, availability và các chỉ số tài nguyên nằm trong ngưỡng đã thống nhất so với baseline.
4. **Đúng nghiệp vụ:** kết quả tạo đơn, tính phí, thanh toán, cập nhật trạng thái và các tác vụ liên quan chính xác.
5. **Dữ liệu an toàn:** không có sai lệch chưa giải thích, ghi trùng, mất dữ liệu, lỗi constraint hoặc backlog event bất thường.
6. **Có thể phục hồi:** artifact, cấu hình, migration và runbook rollback còn truy xuất được; phiên bản đối chứng có thể tiếp tục đọc trạng thái dữ liệu hiện tại hoặc đã có phương án roll forward.
7. **Có người xác nhận:** chủ dịch vụ và người chịu trách nhiệm phát hành đã xem bằng chứng và ghi nhận quyết định.

| Chỉ số | Ví dụ điều kiện promote | Bằng chứng |
| --- | --- | --- |
| HTTP 5xx / timeout | Không vượt ngưỡng so với stable và SLO | Dashboard phân theo release/backend |
| Latency p95/p99 | Không tăng quá mức cho phép trong cửa sổ đo | Histogram theo phiên bản và endpoint |
| Giao dịch nghiệp vụ | Không có lỗi nghiêm trọng; tỷ lệ thành công đạt mục tiêu | Đối soát đơn, thanh toán hoặc giao dịch mẫu |
| Queue và worker | Lag, retry và dead-letter trong giới hạn | Metric broker và kết quả consumer |
| Tài nguyên | CPU/RAM, throttling, restart và connection pool đủ capacity | Dashboard Pod/node và log |
| Dữ liệu | Bản ghi, trạng thái và event nhất quán | Truy vấn đối soát hoặc báo cáo kiểm tra |

Ngưỡng cụ thể phải lấy từ SLO và mức độ quan trọng của dịch vụ. Một lỗi nghiêm trọng như sai số tiền, lộ dữ liệu hoặc mất giao dịch có thể là điều kiện dừng ngay dù tỷ lệ lỗi tổng vẫn thấp. Với lưu lượng ít, cần tăng thời gian quan sát hoặc dùng kiểm thử nghiệp vụ bổ sung thay vì kết luận từ vài request thành công.

## 3. Promote Canary lên 100% lưu lượng

Promote có thể diễn ra theo từng nấc hoặc bằng một lần chuyển cuối, tùy chiến lược đã chọn. Nếu các giai đoạn trước đã dùng weight, bước cuối thường đưa toàn bộ traffic tới Canary và đặt control về 0.

Ví dụ lộ trình minh họa:

| Chặng | Stable/control | Canary/candidate | Điều kiện đi tiếp |
| --- | ---: | ---: | --- |
| Thử nghiệm đầu | 95% | 5% | Route đúng, không có lỗi nghiêm trọng |
| Mở rộng | 75% | 25% | Đủ mẫu và chỉ số vận hành đạt |
| Gần hoàn tất | 25% | 75% | Luồng nghiệp vụ, dữ liệu và capacity đạt |
| Promote | 0% | 100% | Chủ dịch vụ xác nhận và route đã hội tụ |

Không bắt buộc phải dùng các tỷ lệ trên. Một số hệ thống cần bước 1%, 10%, 50%; hệ thống khác dùng cohort nội bộ rồi mới chuyển toàn bộ. Mỗi bước cần có thời gian quan sát và điều kiện quyết định riêng.

Ví dụ `HTTPRoute` của Gateway API khi promote:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
  namespace: checkout
spec:
  parentRefs:
    - name: edge-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 0
        - name: checkout-canary
          port: 80
          weight: 100
```

Đây là cấu hình minh họa. Gateway, listener, controller và hai Service phải tồn tại; controller phải hỗ trợ weighted backend. `weight: 0` loại backend stable khỏi phần phân phối mới theo semantics của Gateway API, nhưng không tự đóng các kết nối đã được thiết lập trước đó.

Sau khi cập nhật route, kiểm tra trạng thái resource và quan sát traffic thực:

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl describe httproute checkout-route -n checkout
kubectl get pods -n checkout -l app=checkout-api -L release
kubectl get endpointslice -n checkout
```

Trạng thái route được controller chấp nhận chỉ chứng minh cấu hình đã được xử lý ở lớp điều khiển. Cần xác nhận data plane đã nhận cấu hình và request mới thực sự tới phiên bản Canary từ các điểm vào, zone và đường truy cập quan trọng.

Nếu dùng ingress controller, cloud load balancer hoặc service mesh, thao tác promote sẽ khác. Hãy thay đổi đúng nguồn cấu hình được quản lý, kiểm tra trạng thái áp dụng và không coi lệnh ghi cấu hình thành công là bằng chứng traffic đã chuyển hoàn toàn.

## 4. Xác minh không còn traffic mới tới phiên bản đối chứng

Sau promote, phiên bản đối chứng có thể vẫn nhận traffic ngoài dự kiến từ một route bị bỏ sót, client nội bộ, hostname cũ hoặc rule riêng. Cần xác minh theo toàn bộ request path.

Kiểm tra các đường vào sau:

- Public API, internal API, host/path phụ và endpoint dành cho quản trị.
- Gateway, Ingress, load balancer, reverse proxy và service mesh ở mọi cluster/region.
- Callback, webhook, scheduled task và client tích hợp gọi trực tiếp địa chỉ cũ.
- Sticky session, cookie affinity, DNS cache và connection pool của client.
- Consumer, worker hoặc scheduler chạy cùng release cũ nhưng không đi qua HTTP router.

### Dùng telemetry để chứng minh traffic đã chuyển

Metric và log nên có nhãn ổn định như `service`, `release`, `version`, `slot`, `backend` hoặc `cluster`. Theo dõi tối thiểu:

| Bằng chứng | Cách diễn giải |
| --- | --- |
| Request counter theo release | Phiên bản đối chứng không còn nhận request mới trong khoảng quan sát |
| Access log tại gateway/proxy | Backend được chọn cho từng request và route |
| Connection count | Số kết nối đang mở tới phiên bản cũ giảm về 0 hoặc mức đã giải thích |
| Endpoint/target health | Backend cũ không còn nằm trong tập nhận request mới |
| Queue consumer identity | Consumer cũ đã dừng hoặc được thay thế đúng cách |
| Synthetic test | Request qua từng hostname/path quan trọng đi tới release mới |

Không kết luận “không còn traffic” chỉ từ một khoảng metric bằng 0 nếu telemetry có thể mất mẫu, label bị đổi hoặc một route không được instrument. Kết hợp log tại điểm định tuyến, metric tại ứng dụng và kiểm tra synthetic từ các đường vào khác nhau.

Một số request có thể còn xuất hiện trong log phiên bản cũ sau khi weight đã về 0 do kết nối được thiết lập trước promote. Phân biệt request mới với request đang tiếp tục trên kết nối cũ bằng timestamp, connection ID, upstream selection hoặc log lifecycle.

## 5. Drain kết nối và xử lý session còn gắn với control

Thay đổi route chủ yếu ảnh hưởng đến kết nối mới. Kết nối đang mở có thể tiếp tục sử dụng backend cũ cho tới khi hoàn tất hoặc bị đóng. Các trường hợp cần kiểm tra gồm:

- HTTP keep-alive và HTTP/2 multiplexing.
- WebSocket và gRPC streaming.
- Request dài, upload/download hoặc tác vụ đồng bộ.
- Session lưu trong memory của Pod.
- Sticky session, cookie affinity và token được phát hành bởi phiên bản cũ.
- Client có DNS cache hoặc connection pool giữ endpoint cũ.

Trước khi thu hồi control, xác định thời gian tối đa của request và kết nối, timeout tại load balancer/proxy/client, chính sách drain và cách client reconnect. Không dừng Pod cũ chỉ vì route đã chuyển. Nếu đóng kết nối quá sớm, người dùng có thể gặp reset hoặc mất phiên giữa chừng.

Với session, xác nhận phiên bản mới có thể xác minh token và đọc session do bản cũ tạo. Nếu session nằm trong bộ nhớ của Pod cũ, cần chuyển sang kho dùng chung, migrate trạng thái hoặc chờ phiên hết hạn theo chính sách đã thông báo. Thu hồi Pod không được làm mất giỏ hàng, trạng thái thanh toán hoặc dữ liệu nghiệp vụ đang chờ ghi.

Với cloud load balancer, dùng cơ chế deregistration delay/connection draining nếu được hỗ trợ. Với reverse proxy, reload graceful và theo dõi worker cũ. Với Kubernetes, phối hợp readiness, `preStop`, `terminationGracePeriodSeconds` và thời gian drain của ingress/controller. Mỗi nền tảng có semantics khác nhau; phải diễn tập trên đúng implementation.

## 6. Thu hồi worker, scheduler và các thành phần nền

Đổi HTTP traffic sang Canary không tự chuyển các tác vụ nền. Nếu phiên bản đối chứng còn worker hoặc scheduler chạy, nó có thể tiếp tục ghi dữ liệu, phát event hoặc xử lý job sau khi API đã promote.

Trước khi dừng thành phần nền cũ:

1. Xác định producer và consumer đang chạy theo release nào.
2. Đảm bảo consumer mới có thể đọc message tồn đọng được tạo bởi phiên bản cũ.
3. Dừng nhận job mới ở worker cũ và chờ job đang chạy hoàn tất hoặc checkpoint an toàn.
4. Kiểm tra retry, visibility timeout, dead-letter queue và idempotency để tránh xử lý lặp.
5. Chuyển scheduler/cron sang một owner duy nhất; dùng leader election hoặc distributed lock nếu phù hợp.
6. Xác minh queue lag, số job đang chạy và kết quả nghiệp vụ trước khi scale worker cũ về 0.

Không để hai scheduler cùng phát một tác vụ định kỳ chỉ vì cả hai Deployment còn tồn tại. Nếu cần giữ worker cũ để rollback, có thể tắt quyền nhận job hoặc scale về 0 nhưng vẫn giữ manifest và image để khởi động lại khi cần.

## 7. Đối soát dữ liệu và kết thúc thay đổi tương thích

Canary và control thường dùng chung database, cache hoặc message broker. Trong giai đoạn hai phiên bản cùng hoạt động, dữ liệu phải tương thích với cả hai. Sau khi promote, cần xác minh những thay đổi do Canary thực hiện và quyết định khi nào có thể loại bỏ cấu trúc cũ.

Các bước đối soát có thể gồm:

- So sánh số bản ghi, tổng tiền, trạng thái đơn hoặc các chỉ số nghiệp vụ quan trọng trước và sau promote.
- Kiểm tra bản ghi mới, bản ghi được cập nhật, dữ liệu null và các trường hợp biên.
- Đối chiếu event đã phát với event đã xử lý; kiểm tra message tồn đọng và dead-letter queue.
- Xác minh cache, search index, object/file và session không còn phụ thuộc định dạng cũ.
- Kiểm tra tác vụ retry và giao dịch được xử lý gần thời điểm chuyển traffic.
- Ghi nhận sai lệch, người chịu trách nhiệm và cách sửa trước khi đóng release.

Nếu đã dùng mẫu **expand → migrate → contract**, chỉ thực hiện contract sau khi:

1. Không còn Pod, worker, job hoặc consumer nào cần schema cũ.
2. Backfill đã hoàn tất và kết quả đối soát đạt.
3. Hết cửa sổ rollback cần hỗ trợ phiên bản cũ.
4. Chủ dữ liệu chấp thuận việc loại bỏ cấu trúc cũ.
5. Có backup và phương án phục hồi phù hợp với thay đổi phá hủy.

Không xóa cột, field, event version hoặc cache format cũ ngay sau khi Canary đạt 100%. Promote traffic không tự chứng minh mọi consumer đã ngừng sử dụng hợp đồng cũ.

## 8. Xác định thời hạn giữ khả năng rollback

Trước khi thu hồi control, đội vận hành cần quyết định mức độ sẵn sàng rollback mong muốn và thời gian phải giữ phiên bản cũ. Thời hạn này phụ thuộc RTO, RPO, độ phức tạp của dữ liệu, tốc độ phát hiện lỗi và yêu cầu nghiệp vụ.

Có thể chọn một trong các cách giữ sau:

| Cách giữ | Mức sẵn sàng | Chi phí / giới hạn |
| --- | --- | --- |
| Giữ control chạy nhưng không nhận traffic | Cao; có thể chuyển route lại nhanh | Tốn compute và cần tránh worker cũ tiếp tục ghi |
| Giữ Deployment/VM nhưng scale về 0 hoặc stop | Cần thời gian khởi động lại và warm-up | Tiết kiệm compute; phải bảo đảm image, config, secret và capacity còn sẵn |
| Chỉ giữ artifact, manifest và cấu hình bất biến | Phải triển khai lại trước khi rollback | Chi phí thấp hơn; RTO thường dài hơn và phụ thuộc registry/hạ tầng |

Hồ sơ rollback cần giữ:

- Image/artifact theo digest hoặc định danh bất biến.
- Manifest, Helm chart, cấu hình và phiên bản IaC/GitOps đã dùng.
- Tham chiếu tới Secret/ConfigMap và key cần thiết; không lưu secret thô trong hồ sơ.
- Phiên bản schema, migration, feature flag và event contract.
- Cách dựng lại target/backend pool, route và các phụ thuộc.
- Hướng dẫn kiểm tra sau rollback và giới hạn tương thích dữ liệu.

Thời hạn giữ control phải dài hơn khoảng thời gian cần để phát hiện lỗi tiềm ẩn theo đặc điểm dịch vụ. Nếu một lỗi đối soát chỉ xuất hiện sau kỳ chốt ngày, việc xóa artifact hoặc schema cũ ngay sau một giờ quan sát có thể làm rollback không còn khả thi.

## 9. Thu hồi phiên bản đối chứng trên Kubernetes

Giả sử `checkout-stable` phục vụ `v1`, `checkout-canary` phục vụ `v2`, cả hai chạy trong namespace `checkout`. Sau khi route đã promote và các điều kiện drain/đối soát đạt, nhóm có thể dừng workload đối chứng.

### Kiểm tra trước khi scale down

```bash
kubectl get httproute checkout-route -n checkout -o yaml
kubectl get pods -n checkout -l app=checkout-api -L release
kubectl get endpointslice -n checkout
kubectl get deployment checkout-stable checkout-canary -n checkout
```

Xác nhận route ưu tiên Canary, không còn request mới tới stable và các kết nối/job cũ đã được xử lý. Kiểm tra lại tên Deployment và label theo manifest thực tế.

### Scale workload đối chứng về 0

Nếu quyết định giữ manifest và cấu hình để có thể khởi động lại trong cửa sổ rollback:

```bash
kubectl scale deployment/checkout-stable -n checkout --replicas=0
kubectl rollout status deployment/checkout-stable -n checkout
kubectl get pods -n checkout -l release=stable
```

Scale về 0 chỉ phù hợp sau khi worker, scheduler và mọi side effect của release cũ đã được dừng hoặc chuyển giao. Nếu Deployment chứa cả API lẫn worker có lifecycle khác nhau, cần tách quy trình thu hồi theo workload.

Không xóa Deployment ngay nếu còn cần rollback nhanh. Trong thời gian giữ, có thể cần duy trì một số replica standby nếu RTO yêu cầu khởi động gần như tức thì. Nếu dùng GitOps, cập nhật desired state trong repository/nguồn cấu hình được quản lý; lệnh `kubectl scale` trực tiếp có thể bị reconciler ghi đè.

### Xóa workload sau khi hết cửa sổ rollback

Khi thời hạn giữ đã kết thúc và người chịu trách nhiệm đã xác nhận không cần khởi động lại control, có thể xóa Deployment hoặc target group cũ theo quy trình quản lý hạ tầng. Trước khi xóa, bảo đảm không còn Service selector, route, HPA, PDB, NetworkPolicy, monitor, alert hoặc automation tham chiếu nhầm workload đó. Lưu release record và artifact theo chính sách lưu trữ.

Không xóa namespace dùng chung, Service chính, Secret dùng chung, PVC hoặc database chỉ vì đang thu hồi một phiên bản ứng dụng. Chỉ xóa tài nguyên được xác định là riêng của phiên bản đối chứng và đã xác minh không còn phụ thuộc.

## 10. Thu hồi control trên load balancer, proxy và cloud

Với load balancer, bỏ backend cũ khỏi listener/target group sau khi traffic mới đã ổn định, connection draining hoàn tất và không còn route nào tham chiếu. Có thể giữ target group rỗng hoặc cấu hình cũ trong thời hạn rollback nếu nền tảng và chi phí cho phép.

Với reverse proxy, loại upstream cũ khỏi cấu hình mong muốn sau khi worker cũ đã drain. Kiểm tra và reload tất cả proxy instance; xác nhận không còn kết nối hoặc upstream selection tới địa chỉ cũ.

Với service mesh hoặc Gateway, gỡ destination/subset và policy cũ sau khi route không còn tham chiếu. Xác minh control plane và data plane đã hội tụ, rồi mới dọn workload cũ.

Với VM hoặc server cloud, stop/disable instance cũ trước khi terminate. Kiểm tra health check, autoscaling group, startup automation, monitoring và backup policy để tránh instance cũ tự khởi động hoặc bị xóa ngoài kế hoạch.

Trước khi xóa backend cũ, kiểm tra DNS, certificate, firewall/security group, IAM role, secret và quyền truy cập. Tài nguyên có thể được dùng chung với phiên bản mới; việc thu hồi nhầm có thể làm gián đoạn cả release vừa promote.

## 11. Cập nhật hồ sơ release và vận hành sau promote

Khi Canary đã trở thành phiên bản ổn định, cập nhật nguồn cấu hình và hồ sơ để các nhóm khác không tiếp tục xem release cũ là stable.

Các việc cần hoàn tất:

- Đánh dấu release mới là stable/current trong hệ thống quản lý release.
- Cập nhật GitOps/IaC, image digest, chart, manifest và cấu hình mong muốn.
- Cập nhật dashboard, alert, SLO và nhãn phiên bản mặc định.
- Cập nhật runbook, hướng dẫn rollback, danh sách dependency và người trực.
- Ghi lại tỷ lệ cuối, thời gian promote, thời gian quan sát và thời điểm control ngừng phục vụ.
- Lưu kết quả đối soát, quyết định promote, người xác nhận và các ngoại lệ còn tồn tại.
- Tạo công việc riêng cho contract migration hoặc dọn feature flag nếu còn phụ thuộc.

Không xóa metric hoặc dashboard của release cũ ngay khi thu hồi workload. Dữ liệu lịch sử giúp so sánh hiệu năng, điều tra sự cố và chứng minh thời điểm control ngừng nhận traffic.

## 12. Các lỗi thường gặp khi kết thúc Canary

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chuyển weight sang 100% rồi tuyên bố hoàn tất ngay | Chưa biết data plane, kết nối và tác vụ đã hội tụ chưa | Kiểm tra traffic thực, connection drain và thời gian ổn định |
| Xóa control ngay sau promote | Mất đường rollback nhanh khi lỗi tiềm ẩn xuất hiện | Đặt rollback window và giữ artifact/cấu hình bất biến |
| Chỉ kiểm tra HTTP request | Worker, webhook hoặc scheduler cũ vẫn tiếp tục ghi | Kiểm kê và xác minh riêng từng loại workload |
| Không đối soát dữ liệu | Sai lệch hoặc giao dịch trùng tồn tại sau phát hành | Chạy truy vấn đối soát và kiểm tra queue/event |
| Contract schema quá sớm | Bản cũ không thể đọc dữ liệu nếu cần rollback | Tách contract thành change riêng sau cửa sổ tương thích |
| Chỉ cập nhật live route, bỏ qua GitOps | Reconciler có thể đưa route về cấu hình cũ | Cập nhật nguồn desired state và xác nhận reconciliation |
| Xóa tài nguyên dùng chung | Phiên bản mới mất secret, volume, service hoặc policy | Kiểm tra owner và dependency trước khi xóa |
| Không ghi lại quyết định | Ca trực sau không biết release nào là stable và cách rollback | Cập nhật release record, runbook và dashboard |

## 13. Thực hành: promote Canary và thu hồi control

**Bối cảnh:** `checkout-api:v1` là stable/control và `checkout-api:v2` là Canary. Gateway API đang chia 25% traffic cho `v2` và 75% cho `v1`. Hai phiên bản dùng chung database tương thích; hệ thống có API, worker xử lý đơn và scheduler định kỳ.

### Phần A — Xác nhận đủ điều kiện promote

1. Kiểm tra số request, cohort, endpoint và thời gian quan sát so với kế hoạch.
2. So sánh 5xx, timeout, p95/p99, CPU/RAM và restart giữa hai release.
3. Đối soát kết quả tạo đơn, phí, trạng thái thanh toán và event.
4. Kiểm tra worker, queue lag, retry, dead-letter và scheduler.
5. Ghi nhận quyết định promote cùng người xác nhận và bằng chứng.

### Phần B — Promote lên 100%

1. Cập nhật route để stable/control có weight 0 và Canary/candidate có weight 100.
2. Kiểm tra trạng thái route, Gateway và backend health.
3. Gửi synthetic request qua public hostname, internal hostname và các path quan trọng.
4. Quan sát traffic theo release từ nhiều điểm vào; xác minh request mới tới `v2`.
5. Bắt đầu cửa sổ ổn định sau promote và tiếp tục theo dõi SLO.

### Phần C — Drain và thu hồi control

1. Xác minh không còn traffic mới tới `v1`; phân biệt request cũ trên kết nối đang mở.
2. Drain HTTP/WebSocket/gRPC, session affinity và connection pool theo thời gian đã định.
3. Dừng nhận job mới ở worker `v1`; chờ job đang chạy hoàn tất hoặc checkpoint.
4. Chuyển scheduler sang owner mới và xác minh không có job trùng.
5. Đối soát dữ liệu/event lần cuối.
6. Scale control về 0 nhưng giữ manifest/artifact trong rollback window.

### Phần D — Đóng release

Sau khi hết rollback window, xác nhận không có sự cố tiềm ẩn, dữ liệu đã ổn định và contract migration được phê duyệt. Dọn workload/tài nguyên riêng của control theo quy trình; cập nhật release record, GitOps, dashboard và runbook.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Quyết định promote | SLO, sample size, luồng nghiệp vụ, người xác nhận |
| Route cuối | Stable 0%, Canary 100%, trạng thái controller và thời điểm hội tụ |
| Traffic control | Thời điểm request mới cuối cùng tới control; log/metric xác nhận |
| Kết nối và session | Thời gian drain, số kết nối còn lại, session được xử lý |
| Worker/scheduler | Consumer cũ dừng, job đang chạy, queue và scheduler owner |
| Đối soát dữ liệu | Số bản ghi/giao dịch/event, sai lệch và cách xử lý |
| Rollback window | Thời hạn, artifact/config được giữ, RTO dự kiến |
| Thu hồi | Workload scale down/xóa, tài nguyên giữ lại và thời điểm |
| Hồ sơ release | Release stable, GitOps, dashboard, alert và runbook đã cập nhật |

## 14. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt promote Canary, giai đoạn ổn định và thu hồi phiên bản đối chứng.
2. Xây dựng tiêu chí promote dựa trên SLO, số mẫu, dữ liệu và kết quả nghiệp vụ.
3. Chuyển Canary lên 100% và xác minh cấu hình lẫn traffic thực đã hội tụ.
4. Chứng minh không còn traffic mới tới control qua mọi route và điểm vào quan trọng.
5. Drain kết nối, session, worker, scheduler và queue trước khi dừng workload cũ.
6. Đối soát dữ liệu và xác định thời điểm an toàn để contract schema.
7. Chọn cách giữ rollback phù hợp RTO, thời hạn phục hồi và chi phí.
8. Thu hồi workload cũ mà không xóa nhầm tài nguyên dùng chung.
9. Cập nhật release record, GitOps, dashboard, alert và runbook sau promote.

Một đợt Canary chỉ thực sự khép lại khi phiên bản mới đã được xác nhận là stable, traffic và tác vụ đã chuyển hoàn toàn, dữ liệu được đối soát và phiên bản đối chứng được thu hồi theo thời hạn rollback đã thống nhất. Giữ lại bằng chứng của từng bước giúp ca trực tiếp theo biết chính xác release nào đang phục vụ và có thể phục hồi bằng cách nào.
