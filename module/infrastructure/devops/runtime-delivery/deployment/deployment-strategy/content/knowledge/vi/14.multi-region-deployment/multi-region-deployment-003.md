# Chọn thứ tự vùng theo lưu lượng, mức quan trọng và khả năng quan sát

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, triển khai đa vùng (multi-region deployment) đưa phiên bản mới đến nhiều region theo một thứ tự có kiểm soát. Thứ tự này quyết định nhóm người dùng nào tiếp xúc với phiên bản mới trước, mức tải và phạm vi ảnh hưởng nếu có lỗi, cũng như khả năng phát hiện vấn đề trước khi mở rộng sang các region tiếp theo.

Không nên chỉ chọn region có ít traffic nhất rồi lần lượt đi đến region lớn nhất. Region nhỏ có thể không đủ mẫu để phát hiện lỗi, không đại diện cho kiến trúc hoặc hành vi người dùng ở nơi khác. Ngược lại, đưa phiên bản mới vào region lớn hoặc có dịch vụ quan trọng ngay từ đầu có thể tạo blast radius rất lớn. Cần cân bằng ba nhóm tiêu chí chính: lưu lượng và tính đại diện, mức quan trọng của dịch vụ/người dùng, và khả năng quan sát cùng ứng phó tại từng region.

Bài học này giúp người học lập thứ tự rollout theo region, đánh giá rủi ro và năng lực quan sát, chọn pilot phù hợp, thiết kế checkpoint giữa các region, xử lý khác biệt dữ liệu và định tuyến toàn cầu, đồng thời xác định điều kiện tiếp tục, tạm dừng hoặc rollback trong môi trường Kubernetes hoặc cloud.

## 1. Vì sao thứ tự region ảnh hưởng đến rủi ro phát hành?

Trong hệ thống đa vùng, các region có thể khác nhau về:

- Tỷ lệ traffic, số người dùng, số giao dịch và mức tải đỉnh.
- Mức quan trọng của khách hàng, dịch vụ hoặc quy trình nghiệp vụ.
- Loại workload, phiên bản dependency, cấu hình mạng và topology hạ tầng.
- Độ trễ đến database, cache, message broker hoặc hệ thống dùng chung.
- Quy định lưu trú dữ liệu, residency, yêu cầu bảo mật và cửa sổ vận hành.
- Độ đầy đủ của metric, log, trace, alert và khả năng gọi người trực.
- Cơ chế replication dữ liệu và khả năng failover sang region khác.

Một lỗi chỉ xuất hiện ở một region có thể bị che khuất nếu dashboard chỉ hiển thị metric toàn cầu. Một bản phát hành có thể hoạt động tốt ở region ít tải nhưng quá tải ở region có peak traffic cao. Một region có cấu hình mạng khác biệt có thể phát hiện lỗi kết nối mà các region còn lại không gặp. Vì vậy, thứ tự rollout cần tạo ra bằng chứng đại diện và tăng dần mức rủi ro có thể chấp nhận.

## 2. Ba tiêu chí chính để xếp thứ tự

### 2.1. Lưu lượng và tính đại diện

Đánh giá không chỉ tổng request mà cả loại traffic và phân bố tải:

- Request/giây trung bình và peak; concurrency; tỷ lệ request dài hoặc streaming.
- Số người dùng, tenant, giao dịch và tỷ lệ các luồng nghiệp vụ quan trọng.
- Phân bố theo API, phiên bản client, thiết bị, locale và loại dữ liệu.
- Tính mùa vụ, giờ cao điểm và khác biệt ngày làm việc/cuối tuần.
- Tỷ lệ traffic có thể chuyển hoặc giới hạn bằng global load balancer.

Region có traffic nhỏ thường giúp giới hạn blast radius ban đầu. Tuy nhiên, nếu chỉ có vài trăm request mỗi giờ hoặc chỉ phục vụ một loại client đặc biệt, nó có thể không tạo đủ mẫu để phát hiện lỗi hoặc không đại diện cho các region còn lại.

### 2.2. Mức quan trọng và blast radius

Mức quan trọng không chỉ là lượng traffic. Một region có traffic thấp vẫn có thể phục vụ khách hàng quan trọng, quy trình thanh toán, dữ liệu có yêu cầu residency hoặc dịch vụ mà downtime gây thiệt hại lớn.

Đánh giá:

- **Business criticality:** mức ảnh hưởng nếu region lỗi, bao gồm giao dịch, doanh thu, SLA và khách hàng quan trọng.
- **Blast radius:** số user, tenant, request hoặc dependency bị ảnh hưởng khi rollout có lỗi.
- **Failure domain:** region có dùng chung control plane, database, network hoặc dependency với region khác không?
- **Recovery capability:** có thể chuyển traffic, failover, rollback và phục hồi dữ liệu trong thời gian mục tiêu không?
- **Compliance constraints:** dữ liệu hoặc traffic có được phép chuyển sang region khác không?

Region có mức quan trọng hoặc blast radius cao thường cần nhiều bằng chứng hơn trước khi rollout, nhưng không nhất thiết luôn phải để cuối. Nếu region đó có kiến trúc riêng hoặc là nơi duy nhất dùng một dependency mới, có thể cần kiểm tra sớm ở một tỷ lệ nhỏ để phát hiện vấn đề đặc thù.

### 2.3. Khả năng quan sát và ứng phó

Một region chỉ phù hợp làm pilot khi nhóm có thể nhận biết và xử lý vấn đề ở đó. Kiểm tra:

- Dashboard phân biệt metric theo region, version và loại request.
- Log/trace có thể truy vết request xuyên qua gateway, service và dependency.
- Alert có ngưỡng và người nhận rõ ràng; on-call có thể phản hồi trong cửa sổ rollout.
- Health check phản ánh khả năng phục vụ thật, không chỉ trạng thái VM/Pod đang chạy.
- Có thể kiểm tra tỷ lệ traffic thực tế, endpoint và cấu hình routing.
- Có thể dừng rollout tại region đó mà không ảnh hưởng các region đã ổn định.
- Có runbook chuyển traffic hoặc rollback đã được diễn tập.

Nếu region thiếu telemetry hoặc không có người ứng phó, không nên chọn làm pilot chỉ vì traffic nhỏ. Trước tiên cần nâng mức quan sát hoặc chọn một region khác có khả năng tạo bằng chứng tương đương và có thể vận hành an toàn.

## 3. Phân biệt region pilot, region mở rộng và region rủi ro cao

Có thể chia region thành ba nhóm để lập kế hoạch. Đây là cách phân loại theo mục đích rollout; một region có thể thay đổi nhóm khi lưu lượng hoặc mức quan trọng thay đổi.

| Nhóm | Đặc điểm | Vai trò trong thứ tự |
|---|---|---|
| Pilot có kiểm soát | Blast radius thấp hoặc trung bình, đủ traffic đại diện, observability tốt, rollback rõ | Phát hành đầu tiên để xác minh phiên bản và quy trình |
| Expansion | Traffic hoặc kiến trúc đại diện cho phần lớn hệ thống, rủi ro có thể kiểm soát | Mở rộng sau khi pilot đạt guardrail |
| High criticality / high blast radius | Traffic lớn, khách hàng quan trọng, dependency phức tạp hoặc yêu cầu phục hồi nghiêm ngặt | Mở rộng khi đã có bằng chứng đủ mạnh và năng lực ứng phó cao |

Không đồng nhất “pilot” với “region ít traffic nhất”. Một pilot tốt phải đủ traffic để tạo mẫu có ích, có luồng nghiệp vụ đại diện và có telemetry đáng tin. Nếu region ít traffic không đáp ứng các điều kiện này, có thể chọn region có traffic trung bình rồi giới hạn canary ở 1–5% traffic của chính region đó.

## 4. Ma trận đánh giá và xếp hạng region

Trước rollout, lập bảng đánh giá cho từng region. Có thể chấm điểm từ 1 đến 5 cho từng tiêu chí, trong đó điểm cao thể hiện đặc tính thuận lợi hoặc mức rủi ro cao tùy cột. Nên ghi rõ chiều điểm để tránh hiểu ngược.

Một ma trận mẫu:

| Tiêu chí | Câu hỏi cần trả lời | Cách dùng khi chọn thứ tự |
|---|---|---|
| Traffic volume | Region chiếm bao nhiêu phần trăm request, user và giao dịch? | Traffic thấp giúp giảm blast radius; traffic quá thấp có thể không đủ mẫu |
| Traffic representativeness | Region có đại diện cho API, client, tenant và luồng nghiệp vụ chính không? | Ưu tiên region tạo được bằng chứng có thể áp dụng cho nơi khác |
| Business criticality | Mức thiệt hại nếu phát hành lỗi tại đây là gì? | Region quan trọng cao cần guardrail và phê duyệt chặt hơn |
| Observability maturity | Có metric/log/trace/alert theo region và version không? | Chỉ rollout khi có thể phát hiện và chẩn đoán lỗi |
| Recovery readiness | Có thể chuyển traffic, rollback và phục hồi dữ liệu không? | Khả năng phục hồi tốt làm giảm rủi ro vận hành |
| Architecture difference | Region có dependency, topology hoặc cấu hình riêng không? | Region khác biệt có thể cần kiểm thử riêng, không suy diễn từ pilot khác |
| Data constraints | Có replication lag, residency hoặc schema khác biệt không? | Xác minh tương thích và quyền chuyển dữ liệu trước rollout |

Có thể dùng điểm tổng hợp để hỗ trợ thảo luận, nhưng không để điểm số tự động quyết định. Hard constraint như thiếu quyền residency, không có rollback hoặc không quan sát được lỗi phải chặn rollout dù tổng điểm có vẻ tốt.

Ví dụ cách ghi thứ tự dự kiến:

| Region | Traffic share | Criticality | Observability | Vai trò dự kiến | Lý do |
|---|---:|---|---|---|---|
| Region A | 8% | Trung bình | Cao | Pilot | Traffic đủ tạo mẫu, phạm vi ảnh hưởng hạn chế, telemetry và rollback tốt |
| Region B | 27% | Trung bình-cao | Cao | Expansion | Đại diện cho phần lớn API và loại client, có năng lực vận hành |
| Region C | 65% | Cao | Cao | Mở rộng cuối | Traffic lớn và nghiệp vụ quan trọng, cần bằng chứng từ A/B cùng diễn tập rollback |

Đây chỉ là ví dụ. Nếu Region A chỉ có traffic nội bộ hoặc không đại diện cho user thật, Region B có thể là pilot tốt hơn. Nếu Region C có dependency độc nhất, có thể cần một thử nghiệm giới hạn tại C trước khi mở rộng toàn vùng.

## 5. Tính mức tiếp xúc theo cả tỷ lệ region và tỷ lệ canary

Tỷ lệ traffic toàn cầu đến phiên bản mới phụ thuộc vào traffic share của region và tỷ lệ canary bên trong region đó.

\[
GlobalExposure=\sum_{r=1}^{k} TrafficShare_r\times CanaryShare_r
\]

Trong đó `TrafficShare_r` là tỷ trọng traffic toàn cầu của region `r`, còn `CanaryShare_r` là phần traffic của region đó được gửi đến phiên bản mới.

Ví dụ, Region A chiếm 8% traffic toàn cầu và canary nhận 10% traffic trong A:

\[
GlobalExposure_A=8\%\times10\%=0,8\%
\]

Nếu tiếp tục mở Region B chiếm 27% traffic với canary 10%, tổng exposure toàn cầu xấp xỉ 3,5% (0,8% + 2,7%), giả sử traffic share không đổi và hai vùng độc lập về định tuyến.

Không nên chỉ theo dõi global exposure. Cần theo dõi tỷ lệ trong từng region vì lỗi có thể tập trung ở một vùng nhưng bị trung bình toàn cầu che khuất. Cũng cần đo request thực tế, user/session và các luồng nghiệp vụ thay vì chỉ suy ra từ weight hoặc số Pod.

## 6. Trình tự rollout theo giai đoạn

Một quy trình điển hình có thể gồm:

1. **Preflight toàn hệ thống:** xác nhận artifact, config, schema, dependency, health check, dashboard, alert và runbook đã sẵn sàng ở tất cả region dự kiến.
2. **Pilot một region:** chọn region đủ đại diện, blast radius kiểm soát được và có telemetry tốt; bắt đầu với tỷ lệ nhỏ.
3. **Quan sát và đánh giá:** so sánh metric theo region và version, kiểm tra mẫu, error rate, latency, dependency và nghiệp vụ.
4. **Expansion có kiểm soát:** tăng traffic trong pilot hoặc mở region tiếp theo theo checkpoint đã định.
5. **Mở region có mức quan trọng cao:** chỉ thực hiện sau khi các region trước đạt điều kiện và phương án phục hồi đã được kiểm tra.
6. **Hoàn tất và xác nhận:** kiểm tra mọi region đang chạy đúng version, cấu hình routing nhất quán, dữ liệu đồng bộ và không còn rollout treo.

```mermaid
flowchart TD
    A[Preflight tất cả region] --> B[Chọn pilot theo traffic, criticality, observability]
    B --> C[Canary nhỏ trong pilot]
    C --> D{Guardrail và mẫu đạt?}
    D -- Chưa --> E[Giữ, tạm dừng hoặc rollback pilot]
    D -- Đạt --> F[Tăng tỷ lệ trong pilot]
    F --> G{Pilot ổn định qua cửa sổ quan sát?}
    G -- Chưa --> E
    G -- Đạt --> H[Mở region expansion]
    H --> I{Các region đạt guardrail?}
    I -- Không --> J[Dừng mở rộng, xử lý region lỗi]
    I -- Có --> K[Mở region criticality cao]
    K --> L[Xác nhận toàn hệ thống]
```

Không nhất thiết phải hoàn tất 100% traffic ở một region trước khi bắt đầu region tiếp theo. Với một số kiến trúc, có thể mở từng region ở tỷ lệ nhỏ để kiểm tra khác biệt topology. Tuy nhiên, không nên mở rộng quá nhiều region đồng thời vì khó xác định nguồn lỗi và làm tăng blast radius tổng thể.

## 7. Checkpoint và điều kiện giữa các region

Mỗi region cần có checkpoint độc lập. Không nên dùng một kết quả toàn cầu để quyết định tiếp tục nếu một region đang có dấu hiệu suy giảm.

### 7.1. Điều kiện trước khi bắt đầu một region

- Region đã có đủ capacity và dependency khỏe.
- Image, manifest, config, secret và policy đã được đồng bộ đúng phiên bản.
- Data replication và schema tương thích với phiên bản mới và phiên bản có thể rollback.
- Traffic routing có thể giới hạn tỷ lệ và xác minh backend thực tế.
- Dashboard, alert và on-call đã sẵn sàng theo múi giờ của region.
- Có thể dừng rollout riêng region đó và giữ các region ổn định tiếp tục phục vụ.

### 7.2. Điều kiện tiếp tục mở rộng

- Error rate, latency p95/p99 và saturation nằm trong ngưỡng đã định.
- Chỉ số nghiệp vụ không suy giảm và không có dữ liệu sai.
- Request sample đủ lớn và bao phủ các luồng quan trọng.
- Không có cảnh báo nghiêm trọng hoặc replication lag vượt ngưỡng.
- Region đã hoàn thành thời gian quan sát tối thiểu, bao gồm peak traffic nếu cần.
- Người chịu trách nhiệm xác nhận Go/No-Go và phương án rollback còn khả dụng.

### 7.3. Điều kiện dừng hoặc rollback

Tạm dừng mở rộng nếu telemetry thiếu, dependency chung gặp sự cố hoặc kết quả giữa các nguồn mâu thuẫn. Rollback region hoặc đưa traffic khỏi phiên bản mới nếu hard guardrail bị vi phạm, dữ liệu sai, lỗi giao dịch hoặc latency ảnh hưởng SLO. Khi sự cố có khả năng lan qua dependency dùng chung, cần đánh giá toàn hệ thống thay vì chỉ rollback một region.

## 8. Quan sát phải theo region, version và luồng nghiệp vụ

Dashboard toàn cầu hữu ích để nhìn tổng quan nhưng không đủ cho quyết định rollout đa vùng. Tối thiểu cần phân tách theo:

- Region, zone và cluster.
- Service, version, deployment revision và canary cohort.
- API/route, loại request và mã trạng thái.
- Tenant hoặc phân khúc đã được phép theo dõi, tránh đưa định danh nhạy cảm vào metric label.
- Dependency: database, cache, queue, object storage và API ngoài.

Các metric cần theo dõi:

| Nhóm | Metric | Mục tiêu |
|---|---|---|
| Traffic | Request/giây, user/session, concurrency, tỷ lệ route đến version | Xác nhận exposure thực tế trong từng region |
| Reliability | 4xx/5xx, timeout, retry, crash, error budget burn | Phát hiện lỗi và mức ảnh hưởng |
| Performance | p50/p95/p99 latency, throughput | Phát hiện suy giảm tốc độ xử lý |
| Saturation | CPU, memory, throttling, connection pool, queue lag | Phát hiện quá tải hoặc thiếu capacity |
| Data | Replication lag, conflict, failed write, schema error | Bảo vệ tính đúng đắn và khả năng rollback |
| Business | Thanh toán thành công, tạo đơn, login, job completion | Xác nhận luồng nghiệp vụ thực sự hoạt động |
| Routing | Health check, endpoint count, target status, DNS/route convergence | Xác nhận traffic đi đúng region và backend |

So sánh canary với stable trong cùng region và cùng thời điểm để giảm ảnh hưởng của khác biệt múi giờ hoặc tải nền. Sau đó mới so sánh các region với nhau để tìm khác biệt cấu hình hoặc dependency.

## 9. Dữ liệu và dependency đa vùng

Triển khai ứng dụng đa vùng thường đi cùng database replication, cache, queue và các dịch vụ dùng chung. Một region có thể nhận traffic mới nhưng dữ liệu chưa được đồng bộ đủ nhanh, dẫn đến đọc cũ, ghi xung đột hoặc rollback không an toàn.

Trước khi mở region:

- Xác định database là single-writer, multi-writer hay có leader theo region.
- Đo replication lag và xác định ngưỡng chấp nhận cho luồng nghiệp vụ.
- Kiểm tra schema tương thích giữa phiên bản cũ và mới trong tất cả region.
- Xác định quyền ghi, thứ tự migration và cách xử lý conflict.
- Kiểm tra queue/event có thể được xử lý ở nhiều region mà không tạo duplicate side effect.
- Xác định cache invalidation, session affinity và key namespace có nhất quán không.
- Đảm bảo backup/restore và kế hoạch phục hồi dữ liệu không phụ thuộc duy nhất vào region đang rollout.

Với migration, ưu tiên cách mở rộng tương thích như Expand-Migrate-Contract: thêm cấu trúc mới, triển khai code đọc được dữ liệu cũ/mới, chuyển đổi dữ liệu, rồi chỉ xóa cấu trúc cũ sau khi hết thời gian rollback và không còn phiên bản cũ chạy ở bất kỳ region nào.

Không giả định rollback ứng dụng ở một region sẽ đảo ngược các ghi dữ liệu mà phiên bản mới đã thực hiện. Nếu dữ liệu được replicate toàn cầu, side effect có thể đã lan sang các region khác. Runbook phải nêu rõ khi nào cần rollback toàn hệ thống, khi nào chỉ chuyển traffic và khi nào cần phục hồi dữ liệu riêng.

## 10. Global traffic management và failover

Global load balancer, DNS routing, Anycast hoặc traffic manager có thể phân phối người dùng đến các region. Khi rollout, cần biết cơ chế nào điều khiển traffic giữa region và cơ chế nào điều khiển traffic giữa các version bên trong region.

Hai lớp điều khiển này cần được tách rõ:

- **Global routing:** chọn region nhận request, có thể dựa trên latency, health, geography hoặc weight.
- **Regional routing:** chọn stable/canary hoặc Blue/Green backend trong region đó.

Đưa weight một region về 0 không nhất thiết ngắt ngay các kết nối đang mở. DNS cache, TTL, connection reuse và session affinity có thể làm traffic tiếp tục đến region cũ. Cần theo dõi request thực tế và connection draining.

Failover không phải lúc nào cũng là rollback. Nếu region A lỗi và traffic chuyển sang B, B có thể tăng tải đột biến. Cần xác minh capacity dự phòng, dữ liệu đã replicate, quyền residency và dependency ở B trước khi thực hiện. Nếu B đang chạy phiên bản mới, failover có thể làm nhiều người dùng tiếp xúc với phiên bản đó hơn dự kiến.

## 11. Chọn chiến lược triển khai bên trong mỗi region

Thứ tự region và chiến lược triển khai bên trong region là hai quyết định liên quan nhưng khác nhau.

| Chiến lược | Cách dùng trong từng region | Lưu ý khi mở rộng đa vùng |
|---|---|---|
| Recreate | Thay workload trong cửa sổ bảo trì hoặc khi chỉ một phiên bản có thể chạy | Downtime có thể khác theo từng region; phải xác nhận failover và capacity nơi khác |
| Rolling Update | Thay Pod/instance theo batch trong region | Cấu hình surge/unavailable và capacity phải phù hợp với tải vùng đó |
| Blue-Green | Giữ hai môi trường trong region rồi chuyển route nội vùng | Tốn tài nguyên; phải xác nhận global routing trỏ đúng region và dữ liệu tương thích |
| Canary | Tăng traffic đến phiên bản mới theo từng bước trong region | Đo traffic share thực tế theo region; không suy ra từ số Pod hoặc weight toàn cầu |

Ví dụ, nhóm có thể chọn Canary 5% trong pilot Region A, sau đó Rolling Update có kiểm soát ở Region B và Blue-Green ở Region C nếu yêu cầu chuyển đổi nhanh cùng năng lực tài nguyên phù hợp. Cần giữ cách đo và guardrail nhất quán để so sánh kết quả.

## 12. Ví dụ thực hành: chọn thứ tự cho ba region

Giả sử dịch vụ đặt hàng chạy ở ba region:

| Region | Traffic share | Mức quan trọng | Observability | Đặc điểm |
|---|---:|---|---|---|
| A | 8% | Trung bình | Cao | Có đủ luồng checkout và search; rollback đã diễn tập |
| B | 27% | Trung bình-cao | Cao | Đại diện cho phần lớn client và có tải đỉnh rõ ràng |
| C | 65% | Cao | Cao | Phục vụ phần lớn giao dịch; có dependency dữ liệu quan trọng |

**Bước 1 — Preflight.** Xác nhận cả ba region dùng schema tương thích, image/config đúng revision, replication lag nằm trong ngưỡng, dashboard theo region hoạt động và global routing có thể điều chỉnh độc lập.

**Bước 2 — Pilot tại A.** Bắt đầu Canary 5% trong Region A. Theo dõi error rate, p95 latency, thanh toán thành công, queue lag và request share thực tế. Nếu traffic chưa đủ mẫu, giữ 5% lâu hơn hoặc chọn thêm một pilot có traffic đại diện; không kết luận chỉ từ số Pod.

**Bước 3 — Expansion tại B.** Sau khi A đạt guardrail và qua cửa sổ quan sát, mở B ở 1–5% trước rồi tăng dần. So sánh riêng các loại client và API để xác định khác biệt theo region.

**Bước 4 — Region C.** Trước khi mở vùng chiếm 65% traffic, kiểm tra capacity dự phòng, replication, failover, on-call và quy trình rollback. Có thể bắt đầu tỷ lệ nhỏ hơn hoặc giữ Blue-Green standby nếu cần chuyển nhanh. Chỉ mở rộng khi B ổn định và các điều kiện dữ liệu/khả năng phục hồi đạt.

**Bước 5 — Xác nhận toàn hệ thống.** Kiểm tra phiên bản, config, route, metric và dữ liệu ở cả ba region. Xác nhận không có region nào còn nhận traffic ngoài dự kiến hoặc đang chạy revision không đồng nhất.

Nếu trong lúc mở B phát hiện lỗi chỉ xảy ra ở B, dừng rollout tại B và giữ A ổn định. Cần đánh giá xem lỗi có đến từ phiên bản mới hay dependency riêng của B trước khi mở C. Nếu lỗi liên quan schema hoặc message đã replicate toàn cầu, có thể cần dừng rollout trên cả ba region và thực hiện phương án phục hồi dữ liệu chung.

## 13. Checklist chọn thứ tự region

### Lưu lượng và đại diện

- [ ] Đã đo traffic share, peak request, concurrency và loại giao dịch theo region.
- [ ] Pilot có đủ mẫu để phát hiện vấn đề và đại diện cho các luồng quan trọng.
- [ ] Đã xem xét khác biệt user, tenant, client, API, locale và thời gian cao điểm.
- [ ] Đã tính global exposure khi kết hợp traffic share vùng với canary share nội vùng.

### Mức quan trọng và phục hồi

- [ ] Đã đánh giá business criticality, blast radius và failure domain của từng region.
- [ ] Đã kiểm tra capacity dự phòng và khả năng nhận traffic failover.
- [ ] Có thể dừng hoặc rollback một region độc lập khi kiến trúc cho phép.
- [ ] Yêu cầu residency/compliance và quyền chuyển dữ liệu đã được xác nhận.

### Observability và dữ liệu

- [ ] Dashboard phân biệt region, version, route và dependency.
- [ ] Alert, on-call và runbook có người chịu trách nhiệm ở từng cửa sổ triển khai.
- [ ] Health check và traffic routing được kiểm chứng bằng request thực tế.
- [ ] Replication lag, schema, conflict và khả năng rollback dữ liệu đã được đánh giá.
- [ ] Có checkpoint, cỡ mẫu và thời gian quan sát trước khi mở region kế tiếp.

### Quyết định rollout

- [ ] Thứ tự region có lý do rõ ràng dựa trên traffic, criticality và observability.
- [ ] Không mở quá nhiều region đồng thời khiến khó xác định nguồn lỗi.
- [ ] Có điều kiện Hold, Continue, Pause và Abort cho từng region.
- [ ] Đã xác định khi nào sự cố một region trở thành sự cố toàn hệ thống.
- [ ] Sau rollout, đã xác nhận version, config, route và metric đồng nhất trên toàn bộ region.

Thứ tự triển khai đa vùng tốt phải giới hạn blast radius ban đầu nhưng vẫn tạo đủ bằng chứng đại diện, mở rộng theo mức quan trọng và năng lực ứng phó, đồng thời duy trì quan sát độc lập ở từng region. Lưu lượng cho biết mức tiếp xúc, criticality cho biết hậu quả nếu lỗi xảy ra, còn observability quyết định nhóm có phát hiện và xử lý được lỗi trước khi mở rộng hay không.
