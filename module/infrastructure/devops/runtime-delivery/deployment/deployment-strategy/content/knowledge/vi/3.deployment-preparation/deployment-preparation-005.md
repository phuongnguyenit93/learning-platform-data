# Thiết lập tiêu chí bắt đầu, tạm dừng, hủy và hoàn thành triển khai

> **Phạm vi bài học:** Chuẩn bị triển khai trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học xây dựng bộ tiêu chí Go, Pause, Abort và Complete cho các đợt phát hành sử dụng Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes và cloud. Trọng tâm là quyết định dựa trên sức khỏe hệ thống, lưu lượng, tài nguyên, tương thích dữ liệu và khả năng rollback.

## 1. Vì sao cần tiêu chí phát hành?

Một lệnh deploy thành công chỉ cho biết hệ thống điều khiển đã chấp nhận một thay đổi. Nó không chứng minh phiên bản mới xử lý request đúng, dữ liệu không bị sai, latency vẫn đạt SLO hay người dùng đã được chuyển sang phiên bản mới an toàn.

Một đợt phát hành cần có bốn quyết định được định nghĩa trước:

- **START / GO:** Có đủ điều kiện để bắt đầu thay đổi production hay không?
- **PAUSE / HOLD:** Có nên tạm dừng tiến trình để giữ nguyên trạng thái hiện tại và thu thập thêm bằng chứng hay không?
- **ABORT:** Có tín hiệu đủ nghiêm trọng để dừng bản phát hành và thực hiện rollback hoặc phương án khắc phục đã định hay không?
- **COMPLETE:** Có đủ bằng chứng để xác nhận phát hành ổn định, bàn giao vận hành và giải phóng tài nguyên phiên bản cũ hay chưa?

Nếu không xác định trước các tiêu chí này, nhóm triển khai dễ đưa ra quyết định theo cảm tính: tiếp tục vì đã đi được nửa chặng, rollback quá sớm do một cảnh báo nhiễu, hoặc xóa phiên bản cũ trước khi biết bản mới có thực sự ổn định.

Một chính sách tốt trả lời được **ai quyết định, dựa trên tín hiệu nào, trong cửa sổ thời gian nào, hành động tiếp theo là gì và ai xác nhận kết quả**.

## 2. Mô hình vòng đời phát hành

Có thể tổ chức một release thành các cổng kiểm soát nối tiếp:

~~~text
PLAN
  |
  v
PRE-FLIGHT ── thiếu điều kiện ──> NO-GO
  |
  v
START / GO
  |
  v
DEPLOY + SMOKE TEST
  |
  v
OBSERVE
  |             \
  |              \ tín hiệu bất thường
  |               v
  |             PAUSE / HOLD
  |               |       \
  |          đã hiểu       \ lỗi nghiêm trọng
  |          và an toàn     v
  |               |        ABORT
  |               v          |
  |             RESUME       v
  |               |       ROLLBACK / MITIGATE
  |               v          |
  +----------> OBSERVE <------+
                  |
            đủ điều kiện
                  v
              COMPLETE
                  |
                  v
           CLOSE / HANDOFF
~~~

Các trạng thái này mô tả quyết định vận hành, không nhất thiết là tên trạng thái của một công cụ. Argo Rollouts, Flagger, hệ thống CI/CD, cloud deployment service hoặc quy trình thủ công có thể dùng thuật ngữ và cách thể hiện khác nhau.

### Phân biệt bốn quyết định

| Quyết định | Mục đích | Hành động điển hình | Điều kiện để đi tiếp |
| --- | --- | --- | --- |
| **START / GO** | Cho phép thay đổi bắt đầu | Mở cổng triển khai, áp dụng manifest hoặc bắt đầu traffic shift | Tất cả gate bắt buộc PASS và có người chịu trách nhiệm |
| **PAUSE / HOLD** | Giữ tiến trình để điều tra hoặc chờ đủ dữ liệu | Dừng tăng traffic, tạm dừng rollout, giữ phiên bản cũ | Đã hiểu nguyên nhân, tín hiệu trở lại vùng cho phép hoặc có quyết định an toàn khác |
| **ABORT** | Chấm dứt đợt phát hành vì rủi ro vượt ngưỡng | Đưa traffic khỏi bản mới, rollback ứng dụng hoặc áp dụng phương án giảm thiểu | Đã xác minh dịch vụ ổn định và kiểm soát được dữ liệu/tác động |
| **COMPLETE** | Xác nhận phát hành đạt mục tiêu | Chuyển 100% traffic, đóng release, bàn giao và dọn tài nguyên theo kế hoạch | Đủ thời gian quan sát, SLO đạt, tác vụ hậu triển khai hoàn tất |

**Pause không phải abort.** Pause giữ trạng thái để đánh giá thêm; abort là quyết định dừng bản phát hành và kích hoạt kế hoạch khắc phục. **Complete cũng không đồng nghĩa với lệnh deploy kết thúc**: còn phải xác minh traffic, dữ liệu, tác vụ nền, cảnh báo và thời hạn giữ đường rollback.

## 3. Xây dựng tiêu chí START / GO

Trước khi bắt đầu, cần chứng minh cả bản phát hành lẫn môi trường đích đã sẵn sàng. Có thể chia kiểm tra thành các nhóm gate sau.

### 3.1. Phạm vi và quyền quyết định

- Có mã release, dịch vụ, môi trường, phiên bản nguồn và phiên bản đích rõ ràng.
- Có người sở hữu thay đổi, người theo dõi vận hành và người có quyền quyết định pause/abort.
- Có cửa sổ triển khai phù hợp với lịch kinh doanh, lịch bảo trì và năng lực hỗ trợ.
- Đã xác định các hệ thống, API, job, consumer, tenant hoặc vùng có thể chịu tác động.
- Các thay đổi liên quan được phối hợp theo cùng thứ tự; không có một đợt deploy khác làm thay đổi baseline hoặc schema ngoài kế hoạch.

### 3.2. Artifact và cấu hình

- Image/package đã được build từ commit được duyệt, có version hoặc digest bất biến.
- Artifact có thể tải từ registry/repository production; quyền truy cập, chữ ký và provenance được kiểm tra theo chính sách của tổ chức.
- Cấu hình, secret, biến môi trường, certificate và feature flag đã được xác nhận cho môi trường đích.
- Manifest hoặc deployment definition đã được review; selector, namespace, port, service account, resource request/limit và policy phù hợp.
- Có phiên bản artifact trước đó và cấu hình tương ứng để phục hồi; không dựa vào tag mutable như \`latest\` để xác định bản rollback.

### 3.3. Sức khỏe môi trường và năng lực

- Cluster/node pool, quota, IP, storage, registry và network đang ở trạng thái hoạt động bình thường.
- Có đủ CPU, memory, Pod capacity và quota cho giai đoạn các phiên bản cùng tồn tại.
- Autoscaler, scheduling, topology spread, affinity/anti-affinity và vùng sẵn sàng có thể đáp ứng cấu hình rollout.
- Database, cache, queue, DNS, service discovery và dịch vụ phụ thuộc đạt trạng thái chấp nhận được.
- Không có sự cố đang diễn ra hoặc thay đổi hạ tầng làm tăng rủi ro vượt mức cho phép.

Đặc biệt, phải tính năng lực theo **đỉnh trong quá trình chuyển đổi**, không chỉ theo trạng thái sau triển khai. Rolling Update với surge, Blue-Green và Canary đều có thể cần chạy đồng thời nhiều phiên bản.

### 3.4. Tương thích ứng dụng và dữ liệu

- v1 và v2 có thể cùng tồn tại trong thời gian rollout nếu chiến lược tạo ra giai đoạn chạy song song.
- API contract, event schema, message format, cache key, session và quyền truy cập tương thích với producer/consumer hiện có.
- Database migration theo hướng tương thích: phiên bản đang chạy không bị hỏng khi schema mở rộng.
- Backfill, dual-write hoặc chuyển đổi dữ liệu có kế hoạch, đo lường, giới hạn tải và cách xử lý khi chạy lại.
- Đã xác định migration nào không thể đảo ngược và thời điểm an toàn cuối cùng để rollback về ứng dụng cũ.

**Gate dữ liệu là gate bắt buộc.** Không nên START nếu rollback được mô tả là một lệnh đổi image trong khi migration có thể khiến phiên bản cũ không đọc được dữ liệu mới.

### 3.5. Health check và graceful shutdown

- Readiness phản ánh khả năng nhận request thực tế; Pod chưa sẵn sàng không được nhận traffic.
- Liveness không quá nhạy với sự cố phụ thuộc ngắn hạn gây restart dây chuyền.
- Startup probe cho phép ứng dụng khởi động chậm trong giới hạn dự kiến.
- Ứng dụng xử lý SIGTERM, ngừng nhận công việc mới, drain request và thoát trong thời gian grace period.
- Smoke test và synthetic check đã có endpoint, dữ liệu thử và kết quả mong đợi cụ thể.

### 3.6. Quan sát và khả năng can thiệp

- Dashboard có thể phân biệt phiên bản, nhóm traffic, môi trường hoặc cohort.
- Có metric request rate, error rate, latency, saturation, restart, readiness, queue lag và chỉ số nghiệp vụ.
- Alert và người nhận cảnh báo đang hoạt động; thời gian đồng bộ log/metric/tracing phù hợp với cửa sổ quan sát.
- Có lệnh hoặc thao tác để pause, đổi traffic về bản cũ, rollback và kiểm tra trạng thái sau rollback.
- Người vận hành có quyền cần thiết và đã kiểm tra đường truy cập vào cluster/cloud.

### 3.7. Backup và phục hồi

- Backup được tạo theo chính sách và có thể xác định thời điểm, phạm vi, retention.
- Với dữ liệu quan trọng, đã kiểm chứng khả năng restore hoặc có phương án phục hồi đã diễn tập.
- Biết rõ rollback ứng dụng có cần khôi phục DB, replay event hay bù trừ giao dịch hay không.
- Có giới hạn RPO/RTO phù hợp với dịch vụ.

Backup chưa từng restore thử chỉ là một giả định. Nếu thao tác release phụ thuộc vào khả năng khôi phục dữ liệu, cần có bằng chứng thực tế về quy trình đó.

### Mẫu bảng Go / No-Go

| Gate | Bằng chứng cần có | Điều kiện GO | Khi không đạt |
| --- | --- | --- | --- |
| Phạm vi | Release ID, commit, owner, lịch | Đầy đủ và được xác nhận | NO-GO |
| Artifact | Image digest, registry access, provenance | Đúng artifact đã duyệt | NO-GO |
| Hạ tầng | Capacity, quota, cluster health | Đủ năng lực cho peak rollout | NO-GO hoặc giảm phạm vi có phê duyệt |
| Dữ liệu | Migration plan, compatibility matrix | v1/v2 tương thích theo giai đoạn | NO-GO |
| Health | Probe, smoke test, shutdown | Có kiểm tra và kết quả mong đợi | NO-GO |
| Observability | Dashboard, alert, owner | Nhìn được tác động theo version | NO-GO |
| Rollback | Artifact, route, runbook, quyền thao tác | Có đường phục hồi khả thi | NO-GO |
| Điều phối | Người quyết định, liên lạc, thời gian | Có người trực và hiểu vai trò | NO-GO |

Không phải gate nào cũng cần cùng một loại bằng chứng. Ví dụ, kiểm tra image digest có thể tự động hóa trong CI; tương thích dữ liệu và mức chấp nhận downtime thường cần review của người sở hữu dịch vụ.

## 4. Thiết lập ngưỡng quan sát trước khi START

Ngưỡng chỉ có ý nghĩa khi được định nghĩa trước release. Không nên nhìn dashboard sau khi có lỗi rồi mới chọn một con số để biện minh cho việc tiếp tục hoặc rollback.

### 4.1. Baseline và SLI

Baseline là hành vi bình thường của dịch vụ trước release, được lấy trong khoảng thời gian đại diện và có tải tương đồng. Tối thiểu cần xác định:

- **Availability / success rate:** tỷ lệ request hoặc giao dịch thành công.
- **Latency:** p50, p95, p99 cho endpoint quan trọng.
- **Traffic:** request rate, số phiên, số giao dịch và phân bố theo vùng/cohort.
- **Errors:** HTTP 5xx, timeout, retry, lỗi nghiệp vụ và lỗi phụ thuộc.
- **Saturation:** CPU, memory, connection pool, thread pool, queue lag, I/O.
- **Health:** Pod Ready/Available, restart, OOMKilled, probe failure và scheduling.

Nếu dịch vụ ít traffic, tỷ lệ phần trăm có thể biến động mạnh khi chỉ có vài request. Cần đặt thêm ngưỡng số lượng mẫu tối thiểu, synthetic checks, kiểm tra nghiệp vụ hoặc thời gian quan sát dài hơn. Không kết luận an toàn chỉ vì không thấy lỗi trong một mẫu quá nhỏ.

### 4.2. Phân biệt tín hiệu kỹ thuật và tín hiệu nghiệp vụ

Một API có thể trả HTTP 200 nhưng vẫn tạo đơn hàng sai trạng thái. Một worker có thể không có HTTP error nhưng queue lag tăng liên tục. Vì vậy, cần theo dõi cả:

| Lớp | Tín hiệu ví dụ | Câu hỏi |
| --- | --- | --- |
| Hạ tầng | CPU, memory, disk, network, Pod scheduling | Bản mới có làm môi trường cạn tài nguyên không? |
| Ứng dụng | 5xx, exception, timeout, latency, restart | Request có được xử lý ổn định không? |
| Phụ thuộc | DB connections, cache hit, queue lag, downstream error | Bản mới có gây áp lực lên hệ thống khác không? |
| Nghiệp vụ | thanh toán thành công, đơn tạo đúng, đăng nhập, xử lý sự kiện | Kết quả người dùng nhận được có chính xác không? |
| Bảo mật | access denied bất thường, quyền vượt mức, secret/certificate lỗi | Release có tạo lỗ hổng hoặc vi phạm quyền không? |

### 4.3. Ví dụ ngưỡng minh họa

Bảng sau là **ví dụ để xây dựng chính sách**, không phải ngưỡng mặc định cho mọi dịch vụ. Nhóm cần hiệu chỉnh theo SLO, baseline, traffic, mức độ quan trọng và sai số đo lường.

| Chỉ số | Ví dụ điều kiện cảnh báo / HOLD | Ví dụ điều kiện ABORT |
| --- | --- | --- |
| Error rate của v2 | Cao hơn baseline đáng kể trong 3–5 phút, với đủ request | Vượt ngưỡng lỗi nghiêm trọng đã định hoặc gây vi phạm SLO |
| p95 latency | Cao hơn baseline khoảng 20% trong một cửa sổ quan sát | Vượt giới hạn SLO liên tục hoặc gây timeout diện rộng |
| Readiness | Một nhóm Pod chưa Ready hoặc rollout chậm hơn dự kiến | Không có backend khỏe, Pod liên tục restart hoặc rollout không thể tiến triển |
| Tài nguyên | CPU/memory tăng nhanh, còn headroom thấp | OOM, saturation hoặc ảnh hưởng đến workload quan trọng |
| DB/queue | Connection pool, lock wait hoặc queue lag tăng | Mất dữ liệu, duplicate side effect, queue không thể tiêu thụ |
| Nghiệp vụ | Chỉ số thành công giảm cần điều tra | Giao dịch sai, mất đơn, thanh toán sai hoặc dữ liệu bị hỏng |
| Bảo mật | Cảnh báo cần xác minh | Lộ secret, bypass authorization hoặc quyền truy cập trái phép |

Khi thiết lập ngưỡng cần chỉ rõ **metric, phép so sánh, cửa sổ thời gian, số mẫu tối thiểu, phạm vi phiên bản và hành động**. Ví dụ “error rate cao” chưa đủ rõ; “tỷ lệ HTTP 5xx của version v2 vượt 2% trong 5 phút và có ít nhất 500 request, trong khi stable vẫn dưới 0,5%” có thể dùng làm rule cụ thể nếu phù hợp với dịch vụ. Con số trong ví dụ chỉ để minh họa cách diễn đạt.

Đối với lỗi nghiêm trọng như dữ liệu sai, mất an toàn bảo mật hoặc thanh toán trùng, không cần chờ hết cửa sổ 5 phút mới dừng. Cần có điều kiện dừng tức thời.

## 5. Tiêu chí PAUSE / HOLD

Pause được dùng khi tiến trình cần thêm thông tin hoặc điều kiện hiện tại chưa đủ tin cậy để tiếp tục tăng phạm vi. Mục tiêu là giữ hệ thống trong trạng thái có thể kiểm soát.

### Khi nào nên PAUSE?

- Metric mới bắt đầu lệch baseline nhưng chưa đủ mẫu để xác định xu hướng.
- Dashboard hoặc pipeline telemetry bị chậm, mất dữ liệu hoặc không phân biệt được phiên bản.
- Pod mới chưa đạt Ready trong thời gian dự kiến nhưng chưa có dấu hiệu ảnh hưởng diện rộng.
- Capacity đang tiến gần giới hạn, autoscaler chưa kịp mở rộng.
- Một dependency có độ trễ tăng và chưa rõ nguyên nhân có liên quan đến release hay không.
- Canary mới đạt một bước traffic nhưng chưa đủ thời gian soak.
- Có cảnh báo cần xác minh, nhưng chưa có bằng chứng đủ để kết luận phải abort.

### Hành động khi PAUSE

1. Giữ nguyên tỷ lệ traffic hiện tại; không tăng thêm người dùng hoặc tenant tiếp cận bản mới.
2. Nếu đang Rolling Update, tạm dừng rollout theo cơ chế của công cụ; nếu đang Blue-Green, chưa chuyển route hoặc giữ route hiện tại; nếu Canary, giữ nguyên trọng số.
3. Ghi lại thời điểm, revision, traffic split, số Pod, metric và cảnh báo liên quan.
4. Phân công người điều tra ứng dụng, hạ tầng, dữ liệu hoặc dependency.
5. Đặt thời hạn xem xét lại và xác định bằng chứng cần có để resume hoặc abort.

Pause không có nghĩa là mọi thay đổi đã dừng hoàn toàn. Request đang xử lý, Pod đang khởi động, migration hoặc job nền có thể vẫn tiếp tục. Cần kiểm tra hành vi cụ thể của công cụ và ứng dụng.

### Điều kiện RESUME

Chỉ resume khi:

- Nguyên nhân đã được xác định hoặc rủi ro đã được kiểm soát.
- Chỉ số trở về vùng chấp nhận được hoặc đã có biện pháp giảm thiểu được phê duyệt.
- Có đủ mẫu và thời gian quan sát theo chính sách.
- Phiên bản ổn định vẫn khỏe và đường rollback còn khả dụng.
- Người quyết định xác nhận bước tiếp theo, tỷ lệ traffic và cửa sổ quan sát.

Nếu chưa hiểu nguyên nhân, không tăng traffic chỉ vì cảnh báo đã biến mất trong một khoảng ngắn. Cần xác nhận tín hiệu đó không tái diễn và không che giấu lỗi dữ liệu.

## 6. Tiêu chí ABORT và lựa chọn phương án phục hồi

Abort được kích hoạt khi tiếp tục release có thể làm tăng tác động vượt mức chấp nhận. Quyết định này phải gắn với runbook đã chuẩn bị, người chịu trách nhiệm và kiểm tra sau phục hồi.

### 6.1. Tín hiệu nên ABORT ngay

- Dữ liệu bị ghi sai, mất, nhân đôi hoặc không còn nhất quán.
- Giao dịch tài chính hoặc tác vụ có side effect bị thực hiện sai.
- Phát hiện lỗ hổng quyền truy cập, rò rỉ secret hoặc hành vi bảo mật nghiêm trọng.
- Không còn backend khỏe hoặc người dùng bị lỗi diện rộng vượt ngưỡng.
- Bản mới làm sập dependency dùng chung, cạn connection pool hoặc gây saturation có nguy cơ lan rộng.
- Migration đã làm phiên bản cũ không thể hoạt động và không có phương án tương thích an toàn.
- Bản phát hành không thể được quan sát hoặc kiểm soát trong khi vẫn tiếp tục tăng phạm vi.

### 6.2. Quy trình ABORT

1. **Ngừng mở rộng:** dừng promotion, giữ hoặc giảm traffic theo chiến lược.
2. **Bảo vệ dịch vụ:** đưa request mới về phiên bản ổn định nếu có thể; tắt feature flag hoặc đường xử lý lỗi đã xác định.
3. **Bảo toàn bằng chứng:** lưu revision, event, log, trace, metric, migration version và thời điểm phát hiện.
4. **Khôi phục ứng dụng:** dùng artifact/config đã biết là tốt, chuyển route hoặc rollback rollout.
5. **Đánh giá dữ liệu:** xác định dữ liệu đã được bản mới ghi; chạy bù trừ, replay, restore hoặc forward fix theo kế hoạch được duyệt.
6. **Xác minh:** kiểm tra health, request thực tế, chỉ số nghiệp vụ, queue và dependency.
7. **Thông báo và ghi nhận:** cập nhật trạng thái release, chủ sở hữu sự cố, tác động và quyết định tiếp theo.

### 6.3. Rollback hay forward fix?

| Tình huống | Hướng xử lý cần đánh giá | Lý do |
| --- | --- | --- |
| Code v2 lỗi, schema vẫn tương thích v1 | Rollback ứng dụng | Có thể quay lại artifact ổn định |
| v2 lỗi nhưng dữ liệu đã ghi theo định dạng mới | Kiểm tra tương thích; rollback có điều kiện hoặc forward fix | Đổi image có thể khiến v1 đọc sai dữ liệu |
| Migration phá hủy đã chạy | Forward fix hoặc phục hồi dữ liệu có kiểm soát | Không thể giả định schema cũ còn tồn tại |
| Lỗi do cấu hình/feature flag | Khôi phục cấu hình hoặc tắt flag | Có thể giảm tác động nhanh mà không cần đổi image |
| Dependency bên ngoài đang lỗi | Pause hoặc giảm tải, phối hợp phục hồi dependency | Rollback ứng dụng có thể không giải quyết nguyên nhân |
| Lỗi bảo mật | Dừng luồng bị ảnh hưởng, thu hồi secret/quyền và phát hành bản sửa | Rollback có thể đưa hệ thống về phiên bản còn lỗ hổng |

Rollback ứng dụng không tự động đảo ngược database migration, message đã phát, email đã gửi, khoản thanh toán, file đã ghi hoặc side effect ở hệ thống bên ngoài. Trước khi chạy lệnh undo, phải biết chính xác những gì lệnh đó thay đổi và những gì nó không thể khôi phục.

## 7. Tiêu chí COMPLETE

Một đợt phát hành chỉ được đánh dấu hoàn thành khi có bằng chứng ở cả lớp triển khai, traffic, ứng dụng và nghiệp vụ.

### 7.1. Điều kiện kỹ thuật

- Desired replicas đã đạt; Pod/instance mới Ready và Available theo chính sách.
- Không còn rollout đang treo, image pull error, crash loop hoặc restart bất thường.
- Service, EndpointSlice, Ingress/Gateway hoặc cloud target group trỏ đến backend dự kiến.
- Traffic thực tế đã đạt tỷ lệ mục tiêu, thường là 100% nếu đây là release toàn phần.
- Request đang xử lý ở backend cũ đã drain theo chính sách; không còn kết nối hoặc job cần giữ lại ngoài kế hoạch.
- Metric kỹ thuật ổn định trong toàn bộ cửa sổ soak sau khi đạt 100% traffic.

### 7.2. Điều kiện nghiệp vụ và dữ liệu

- Smoke test và các giao dịch đại diện đều thành công.
- Không có dấu hiệu mất, trùng hoặc sai dữ liệu; đối soát quan trọng đạt yêu cầu.
- Queue lag, scheduled job, consumer và tác vụ nền hoạt động bình thường.
- Migration/backfill hoàn tất theo giai đoạn; các consumer tương thích và không có lỗi serialization.
- Feature flag, cache và session ở trạng thái đã định; không còn đường xử lý tạm thời chưa được ghi nhận.

### 7.3. Điều kiện vận hành

- Dashboard và alert được bàn giao cho đội chịu trách nhiệm.
- Runbook ghi đúng phiên bản, thay đổi, ngưỡng, thao tác phục hồi và người liên hệ.
- Ghi nhận release ID, thời điểm, tỷ lệ traffic, thời gian soak, quyết định và sự cố phát sinh.
- Tài nguyên cũ chỉ được giải phóng sau khi hết thời hạn giữ rollback và có xác nhận dữ liệu tương thích.
- Các cảnh báo còn mở có owner và thời hạn xử lý.

### 7.4. Cửa sổ soak sau khi đạt 100%

Soak là khoảng thời gian tiếp tục quan sát sau khi đã chuyển hết traffic sang phiên bản mới. Độ dài phụ thuộc lưu lượng, chu kỳ nghiệp vụ, mức độ quan trọng và thời gian xuất hiện lỗi.

Ví dụ:

- API có traffic liên tục có thể dùng một cửa sổ ngắn hơn nếu đủ số request và bao phủ peak traffic.
- Dịch vụ xử lý batch theo giờ cần đợi ít nhất một chu kỳ batch đại diện.
- Hệ thống thanh toán cần quan sát các bước đối soát và trạng thái giao dịch.
- Tác vụ theo ngày hoặc theo kỳ có thể cần thời gian theo dõi dài hơn hoặc một release gate bổ sung sau chu kỳ đó.

Không dùng một mốc thời gian cố định cho mọi loại dịch vụ. Nếu một chu kỳ quan trọng chưa chạy, release có thể được đánh dấu **deployed but under observation** theo quy ước nội bộ thay vì complete hoàn toàn.

## 8. Điều chỉnh gate theo chiến lược triển khai

Bốn chiến lược Recreate, Rolling Update, Blue-Green và Canary có các điểm kiểm soát khác nhau. Bộ tiêu chí chung ở trên vẫn áp dụng, nhưng bằng chứng và hành động cụ thể phải phù hợp cách thay phiên bản và chuyển traffic.

### 8.1. Recreate

**Trước START**

- Đã được chấp nhận downtime hoặc có maintenance window.
- Người dùng và hệ thống phụ thuộc được thông báo khi cần.
- Có ước lượng thời gian dừng, khởi động, readiness và smoke test.
- Artifact cũ, cấu hình cũ và dữ liệu phục hồi đã sẵn sàng.
- Đã xác minh không có request hoặc job quan trọng bị bỏ dở khi dừng phiên bản.

**Trong triển khai**

- Theo dõi thời gian không có backend khỏe.
- Không mở lại traffic cho đến khi bản mới Ready và smoke test đạt.
- Nếu thời gian khởi động vượt giới hạn, giữ traffic ở trạng thái bảo trì và đánh giá rollback.

**ABORT / phục hồi**

- Triển khai lại phiên bản cũ nếu tương thích dữ liệu.
- Xác minh Service có endpoint khỏe và request thực tế thành công.
- Chấp nhận rằng rollback cũng có thể tạo thêm một khoảng downtime.

**COMPLETE**

- Backend mới phục vụ ổn định, traffic được mở lại và kiểm tra nghiệp vụ đạt.

### 8.2. Rolling Update

**Trước START**

- Chốt replicas, maxSurge, maxUnavailable, minReadySeconds và progressDeadlineSeconds.
- Có đủ capacity để tạo Pod surge; xác minh quota và scheduling.
- Đảm bảo v1/v2 tương thích trong giai đoạn cùng tồn tại.
- Probe, graceful termination và thời gian drain đã được thử.

**Trong triển khai**

- Quan sát số Pod Ready/Available và số Pod mới/ cũ.
- Kiểm tra error rate và latency theo version nếu telemetry hỗ trợ.
- Giữ rollout khi readiness hoặc metric bất thường; không tiếp tục chỉ vì controller vẫn tạo được Pod.
- Xác định thời điểm đủ điều kiện để thay nhóm Pod tiếp theo.

**ABORT / phục hồi**

- Dừng mở rộng rollout; dùng revision/manifest đã xác minh để quay về phiên bản cũ nếu dữ liệu tương thích.
- Theo dõi tiến trình rollback cho đến khi Pod cũ Ready và metric phục hồi.
- Lưu ý Deployment có thể báo ProgressDeadlineExceeded nhưng **không tự rollback** chỉ vì vượt progressDeadlineSeconds.

**COMPLETE**

- Toàn bộ replica mục tiêu đã Available, không còn Pod cũ ngoài kế hoạch, traffic ổn định và các chỉ số đạt ngưỡng.

### 8.3. Blue-Green

**Trước START**

- Blue đang phục vụ khỏe; Green được dựng với cấu hình, secret, network và dependency đúng.
- Có đủ tài nguyên cho hai môi trường cùng tồn tại.
- Smoke test và synthetic test có thể gọi Green trước khi chuyển traffic.
- Đã xác định cách xử lý session, cache, connection, job nền và side effect để không chạy trùng.
- Blue được giữ lại đủ lâu và dữ liệu vẫn tương thích nếu cần chuyển route ngược.

**Trong triển khai**

- Chỉ chuyển traffic khi Green Ready và test đạt.
- Sau khi đổi route, xác minh endpoint/target group và request thực tế.
- Quan sát connection drain, DNS/cache nếu có, error rate và metric nghiệp vụ.
- Có thể chuyển một phần traffic trước nếu lớp routing hỗ trợ; việc đó là bước kiểm soát bổ sung, không phải thuộc tính tự động của Blue-Green.

**ABORT / phục hồi**

- Chuyển route về Blue khi Blue còn khỏe và dữ liệu tương thích.
- Xác nhận request mới đến Blue; xử lý kết nối còn tồn tại trên Green.
- Không xóa Green/Blue trước khi đánh giá tác vụ nền và dữ liệu đã ghi.

**COMPLETE**

- Green nhận đủ traffic, qua cửa sổ soak, và quyết định giải phóng Blue được phê duyệt riêng theo thời hạn rollback.

### 8.4. Canary

**Trước START**

- Có routing hỗ trợ weighted traffic hoặc cohort rõ ràng.
- Metric có thể phân tách Canary và Stable; đủ lượng mẫu để so sánh.
- Đã định nghĩa các bước tăng traffic, ví dụ 5% → 20% → 50% → 100%, thời gian soak và guardrail cho từng bước.
- Đã tính sticky session, connection reuse, tenant distribution và năng lực Canary.
- Có hành động đặt Canary về 0% hoặc route toàn bộ về Stable.

**Trong triển khai**

- Chỉ tăng tỷ lệ khi bước hiện tại đạt guardrail.
- Giữ nguyên tỷ lệ nếu chưa đủ mẫu hoặc metric chưa ổn định.
- Pause khi cần điều tra; abort khi vượt ngưỡng nghiêm trọng.
- Kiểm tra cả lỗi kỹ thuật và chỉ số nghiệp vụ riêng cho cohort Canary.

**ABORT / phục hồi**

- Đặt trọng số Canary về 0 hoặc loại cohort khỏi bản mới.
- Xác minh request mới ngừng đến Canary; xử lý request đang mở và side effect.
- Đối soát dữ liệu đã ghi trước khi scale down Canary.

**COMPLETE**

- Canary được promote lên 100%, phiên bản mới đạt cửa sổ soak, Stable được giữ hoặc giải phóng theo thời hạn rollback.

### Bảng đối chiếu nhanh

| Gate | Recreate | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- | --- |
| Điều kiện downtime | Chấp nhận cửa sổ dừng | Mục tiêu duy trì backend khả dụng | Mục tiêu chuyển route nhanh | Mục tiêu giảm phạm vi tác động |
| Capacity peak | Có thể thấp hơn khi không chạy song song | Cần surge theo cấu hình | Thường cao vì hai môi trường | Tăng theo số Pod Canary và Stable |
| Compatibility v1/v2 | Quan trọng khi rollback hoặc dữ liệu dùng chung | Bắt buộc trong giai đoạn chạy đồng thời | Bắt buộc nếu dùng chung DB/state | Bắt buộc trong giai đoạn traffic chia sẻ |
| Bằng chứng trước traffic | Pod mới Ready, smoke test | Readiness và rollout health | Green test pass, Blue khỏe | Route weighted, metric tách phiên bản |
| Pause | Giữ traffic đóng/maintenance | Pause rollout | Giữ route ở Blue hoặc trạng thái hiện tại | Giữ trọng số hiện tại |
| Abort | Dừng mở traffic, có thể dựng lại v1 | Rollback revision/manifest | Chuyển route về Blue | Canary traffic về 0 |
| Complete | Mở lại dịch vụ ổn định | Replica mới Available | Green nhận traffic và qua soak | Promote 100% và qua soak |

## 9. Áp dụng vào Kubernetes

Kubernetes cung cấp trạng thái và lệnh để quan sát Deployment, nhưng quyết định Go/Pause/Abort/Complete vẫn cần chính sách của đội vận hành hoặc controller triển khai được cấu hình phù hợp.

### 9.1. Kiểm tra trước khi triển khai

~~~bash
# Kiểm tra trạng thái namespace và tài nguyên ứng dụng
kubectl -n production get deployment,replicaset,pod,service
kubectl -n production get endpointslices

# Xem chi tiết Deployment và các điều kiện tiến độ
kubectl -n production describe deployment checkout

# Kiểm tra image và rollout revision hiện tại
kubectl -n production get deployment checkout \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'
kubectl -n production rollout history deployment/checkout

# Xem event mới nhất để tìm lỗi scheduling, image pull hoặc probe
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Các lệnh chỉ là điểm bắt đầu. Cần bổ sung kiểm tra quota, node capacity, PVC, ingress/gateway, dependency và dashboard của môi trường cụ thể.

### 9.2. Theo dõi rollout

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -w
kubectl -n production describe deployment checkout
~~~

Lệnh rollout status xác nhận trạng thái rollout theo Deployment controller; nó không thay thế smoke test, kiểm tra request thực tế hay SLI nghiệp vụ.

### 9.3. Pause và resume

~~~bash
# Tạm dừng tiến trình rollout của Deployment
kubectl -n production rollout pause deployment/checkout

# Kiểm tra trạng thái trước khi quyết định tiếp
kubectl -n production rollout status deployment/checkout
kubectl -n production get pods -l app=checkout

# Chỉ tiếp tục sau khi gate HOLD đã được giải quyết
kubectl -n production rollout resume deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

Pause Deployment không phải cơ chế đóng băng mọi hoạt động trong cluster. Pod hiện có vẫn phục vụ, ứng dụng vẫn xử lý request, và các thao tác độc lập như migration hoặc job nền có thể tiếp tục. Nếu release sử dụng Gateway/Ingress để chia traffic, phải giữ hoặc thay đổi traffic rule bằng thao tác riêng.

### 9.4. Rollback Deployment

~~~bash
# Xem lịch sử revision trước khi chọn bản phục hồi
kubectl -n production rollout history deployment/checkout

# Quay về revision trước đó sau khi đã xác nhận tương thích dữ liệu
kubectl -n production rollout undo deployment/checkout

# Theo dõi quá trình phục hồi
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout
~~~

Nếu cần một revision cụ thể, có thể dùng \`--to-revision=N\` sau khi xác minh lịch sử. Cần kiểm tra cấu hình, Secret, ConfigMap và image của revision đó; rollback Deployment không bảo đảm các tài nguyên ngoài Deployment cũng quay lại.

### 9.5. progressDeadlineSeconds không phải auto-rollback

Ví dụ cấu hình:

~~~yaml
spec:
  progressDeadlineSeconds: 300
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

Nếu Deployment không tiến triển trong thời gian cho phép, Kubernetes có thể đặt condition \`Progressing=False\` với reason \`ProgressDeadlineExceeded\`. Điều này giúp phát hiện rollout bị kẹt. **Kubernetes Deployment không tự rollback** chỉ vì điều kiện này xuất hiện. Hệ thống CI/CD, rollout controller hoặc người vận hành cần quyết định pause, abort hay khắc phục.

## 10. Áp dụng trên cloud và hệ thống CI/CD

Các nền tảng cloud có thể dùng instance group, target group, managed container service hoặc deployment controller riêng. Tên gọi khác nhau, nhưng gate vận hành vẫn cần cùng một bộ bằng chứng.

| Khả năng nền tảng | Bằng chứng cần kiểm tra |
| --- | --- |
| Deployment group / service | Đúng ứng dụng, môi trường, cluster, region và desired capacity |
| Health check / target group | Target mới Healthy, đúng port/path và không bị loại khỏi pool |
| Traffic shifting | Tỷ lệ traffic đã áp dụng và tỷ lệ quan sát thực tế |
| Deployment alarm | Alarm đang theo dõi đúng metric, đúng version và đúng cửa sổ |
| Automatic rollback | Điều kiện kích hoạt, phạm vi rollback và hành vi khi alarm mất dữ liệu |
| Artifact / configuration | Revision, image digest, task definition, secret và biến môi trường |
| IAM / permission | Pipeline và người trực có đúng quyền triển khai, pause, route và rollback |
| Multi-zone / region | Năng lực dự phòng và hành vi khi một vùng không khỏe |

### Pipeline có gate thủ công và tự động

Một pipeline có thể tổ chức như sau:

~~~text
Build
  |
Unit / Integration / Security checks
  |
Package immutable artifact
  |
Deploy to staging
  |
Smoke + Compatibility checks
  |
Production pre-flight gate
  |
Manual or policy-based GO
  |
Deploy small scope / shift initial traffic
  |
Automated metrics + human observation
  |
  +---- HOLD: stop promotion and investigate
  |
  +---- ABORT: rollback / mitigation workflow
  |
  +---- PASS: promote next stage
  |
100% traffic + soak + business verification
  |
COMPLETE + handoff
~~~

Gate tự động nên xử lý các tín hiệu đo được và hành động có thể lặp lại an toàn. Gate thủ công phù hợp với quyết định cần hiểu tác động kinh doanh, migration, bảo mật hoặc phối hợp nhiều nhóm. Một alarm tự động không nên được phép chạy thao tác phá hủy dữ liệu nếu chưa có thiết kế và quyền rõ ràng.

### Thiết kế auto-rollback an toàn

Trước khi bật auto-rollback, phải kiểm tra:

- Alarm có đủ dữ liệu và tránh false positive do thiếu traffic.
- Chỉ số được phân tách theo version/cohort để không nhầm lỗi nền với lỗi release.
- Hành động rollback có tính idempotent và có thể retry.
- Không chạy nhiều rollback đồng thời cho cùng release.
- Sau rollback có bước xác minh và báo cáo kết quả.
- Khi rollback không thành công, có escalation rõ ràng cho người trực.
- Database migration và side effect ngoài ứng dụng có kế hoạch riêng.

## 11. Vai trò và quyền quyết định

Trong release có nhiều nhóm tham gia, nên ghi rõ quyền quyết định để tránh chờ đợi hoặc nhiều người cùng thao tác.

| Vai trò | Trách nhiệm |
| --- | --- |
| Release owner | Điều phối timeline, xác nhận phạm vi và tổng hợp trạng thái |
| Service owner | Chịu trách nhiệm behavior ứng dụng, SLO và quyết định kỹ thuật |
| Platform/SRE | Theo dõi cluster, capacity, routing, observability và phục hồi hạ tầng |
| Database/data owner | Đánh giá migration, consistency, backup và rollback dữ liệu |
| Security owner | Xác nhận các gate bảo mật khi thay đổi có tác động |
| Incident commander / người trực | Điều phối khi ABORT hoặc release gây sự cố |
| Business stakeholder | Xác nhận mức downtime, thời điểm và tác động nghiệp vụ chấp nhận được |

Một người có thể kiêm nhiều vai trò ở nhóm nhỏ. Dù vậy, phải có **một người có quyền chốt GO/HOLD/ABORT** và một người chịu trách nhiệm xác minh COMPLETE.

## 12. Mẫu checklist release có thể dùng lại

### Trước START

- [ ] Release ID, commit, artifact digest và môi trường đã xác định.
- [ ] Thay đổi đã được review và có owner.
- [ ] Capacity đủ cho peak rollout và có headroom.
- [ ] Cluster, node, network, storage và dependency khỏe.
- [ ] Cấu hình, secret, certificate và feature flag đã kiểm tra.
- [ ] v1/v2 tương thích trong giai đoạn chạy song song.
- [ ] Migration, backfill, backup và phương án dữ liệu đã được review.
- [ ] Readiness/liveness/startup probe và graceful shutdown đã xác minh.
- [ ] Smoke test và synthetic check sẵn sàng.
- [ ] Dashboard, alert, log, trace và metric theo version hoạt động.
- [ ] Rollback/forward-fix runbook đã kiểm tra; quyền thao tác sẵn có.
- [ ] Người trực, người quyết định và kênh liên lạc đã xác nhận.
- [ ] Điều kiện GO, HOLD, ABORT, COMPLETE và cửa sổ soak đã ghi rõ.

### Trong release

- [ ] Ghi lại baseline và thời điểm bắt đầu.
- [ ] Xác minh Pod/instance mới Ready trước khi tăng traffic.
- [ ] Theo dõi error rate, latency, saturation và nghiệp vụ theo version.
- [ ] Không tăng traffic khi chưa đủ mẫu hoặc có cảnh báo chưa giải thích.
- [ ] Ghi lại mỗi lần promote, pause, resume hoặc đổi route.
- [ ] Khi ABORT, thực hiện runbook và kiểm tra dữ liệu đã phát sinh.

### Trước COMPLETE

- [ ] Phiên bản mới đạt tỷ lệ traffic mục tiêu.
- [ ] Đã qua cửa sổ soak phù hợp với chu kỳ nghiệp vụ.
- [ ] SLI/SLO và metric kỹ thuật đạt ngưỡng.
- [ ] Không có lỗi dữ liệu, queue hoặc tác vụ nền chưa xử lý.
- [ ] Endpoint cũ đã drain theo kế hoạch.
- [ ] Thời hạn giữ phiên bản cũ/đường rollback đã được quyết định.
- [ ] Dashboard, runbook, release record và owner vận hành đã cập nhật.
- [ ] Các cảnh báo còn mở có người nhận và thời hạn xử lý.

## 13. Ví dụ tình huống: Canary cho dịch vụ checkout

Giả sử dịch vụ checkout đang chạy v1, nhóm chuẩn bị v2 với thay đổi xử lý tính phí. Dịch vụ có SLO availability và latency, metric nghiệp vụ về tỷ lệ thanh toán thành công, cùng Gateway hỗ trợ weighted routing.

**Trước GO**

- v2 đã qua integration test, security check và staging.
- Schema mới được mở rộng theo cách v1 vẫn đọc/ghi được.
- Stable v1 và Canary v2 có Service riêng, cả hai đều Ready.
- Dashboard phân tách error rate, p95, payment success theo version.
- Nhóm đặt các ngưỡng theo baseline; ví dụ error rate v2 không được vượt 1% với tối thiểu 500 request trong cửa sổ 5 phút, p95 không vượt SLO, payment success không giảm quá mức đã được business owner chấp nhận. Đây là ngưỡng giả định của bài tập, không phải chuẩn chung.
- Người trực xác nhận có thể đặt Canary về 0% và Stable nhận toàn bộ traffic.

**Giai đoạn 1: 5%**

Canary nhận đủ lượng request để quan sát. Error rate và latency nằm trong ngưỡng nhưng số giao dịch thanh toán còn thấp hơn mức mẫu yêu cầu. Quyết định đúng là **HOLD** ở 5% để chờ thêm dữ liệu, không promote chỉ vì dashboard chưa báo lỗi.

**Giai đoạn 2: 5% tiếp tục**

Sau khi đủ mẫu, metric kỹ thuật đạt nhưng payment success giảm rõ rệt so với Stable. Nhóm dừng tăng traffic và kiểm tra trace theo transaction. Nếu phát hiện v2 áp dụng sai quy tắc làm tròn giá, đây là lỗi nghiệp vụ nghiêm trọng: **ABORT**, đưa trọng số Canary về 0, xác minh Stable nhận traffic và đối soát giao dịch đã phát sinh.

**Sau ABORT**

- Kiểm tra các giao dịch xử lý trong thời gian Canary hoạt động.
- Xác định có giao dịch tính sai hay không và chạy quy trình điều chỉnh được phê duyệt.
- Giữ artifact/log/trace phục vụ điều tra.
- Chỉ bắt đầu release mới sau khi lỗi được sửa, test hồi quy và gate dữ liệu được xác nhận.

Tình huống này cho thấy metric kỹ thuật đạt không đủ để kết luận release an toàn; quyết định phải bao gồm kết quả nghiệp vụ.

## 14. Nhật ký quyết định và bàn giao

Mỗi lần thay đổi trạng thái cần được ghi lại để nhóm khác có thể hiểu vì sao release được tiếp tục hoặc dừng.

| Thời điểm | Trạng thái | Phiên bản / traffic | Tín hiệu và bằng chứng | Người quyết định | Hành động tiếp theo |
| --- | --- | --- | --- | --- | --- |
| 09:00 | GO | v1 100%, v2 0% | Pre-flight PASS | Release owner | Bắt đầu Canary |
| 09:10 | HOLD | v1 95%, v2 5% | Chưa đủ mẫu | Service owner | Giữ 5%, chờ dữ liệu |
| 09:25 | ABORT | v1 100%, v2 0% | Payment success giảm | Incident lead | Đối soát và điều tra |
| — | COMPLETE | — | Chỉ ghi khi release đạt toàn bộ gate | Release owner | Bàn giao |

Các mốc giờ trong bảng chỉ minh họa cách ghi. Nhật ký thực tế cần có timezone, release ID, revision, liên kết dashboard/log và người thực hiện thao tác.

Sau khi complete hoặc abort, bàn giao tối thiểu:

- Phiên bản cuối cùng đang phục vụ và tỷ lệ traffic.
- Trạng thái migration, backfill, queue và dữ liệu liên quan.
- Metric trong cửa sổ soak hoặc thời điểm abort.
- Cảnh báo còn mở, tác động đã biết và người phụ trách.
- Thời hạn giữ bản cũ, thời điểm được phép dọn tài nguyên.
- Bài học và thay đổi cần đưa vào lần release tiếp theo.

## 15. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| GO chỉ dựa trên CI xanh | CI không chứng minh production capacity, data compatibility hoặc route sẵn sàng | Thêm pre-flight gate và smoke test trên môi trường đích |
| Không định nghĩa ngưỡng trước release | Quyết định tùy cảm tính, khó thống nhất | Ghi metric, cửa sổ, mẫu tối thiểu và hành động trước START |
| Pause nhưng vẫn tăng traffic ở lớp khác | Phạm vi tác động tiếp tục tăng dù rollout đã dừng | Kiểm tra cả Deployment lẫn routing/controller |
| Dùng metric tổng cho Canary | Lỗi ở cohort nhỏ bị che khuất | Phân tách theo version, endpoint và nghiệp vụ |
| Abort chỉ rollback image | Dữ liệu hoặc side effect mới vẫn tồn tại | Đánh giá schema, event, giao dịch và phương án bù trừ |
| Xóa phiên bản cũ ngay sau khi traffic chuyển | Mất đường rollback khi lỗi xuất hiện muộn | Đặt thời hạn giữ và điều kiện giải phóng rõ ràng |
| Coi ProgressDeadlineExceeded là tự rollback | Release vẫn có thể giữ trạng thái lỗi và cần hành động | Có alert và runbook/controller quyết định |
| Complete ngay khi lệnh deploy kết thúc | Bỏ sót lỗi xuất hiện sau khi đủ traffic | Chạy soak, kiểm tra nghiệp vụ và bàn giao |
| Auto-rollback không kiểm tra dữ liệu | Có thể đưa ứng dụng về bản không đọc được state hiện tại | Thiết kế migration tương thích và điều kiện rollback dữ liệu |

## 16. Tự kiểm tra kiến thức

1. Một rollout chưa có lỗi nhưng dashboard telemetry mất dữ liệu trong 3 phút. Nên GO tiếp, HOLD hay ABORT? Bằng chứng nào cần có trước khi resume?
2. Vì sao một image được build và test thành công vẫn có thể không đủ điều kiện START trên production?
3. Canary có error rate thấp nhưng payment success giảm. Tín hiệu nào cần ưu tiên và vì sao?
4. Khi nào nên PAUSE thay vì ABORT? Hãy nêu một tình huống có đủ dữ liệu để tiếp tục sau khi điều tra.
5. Điều gì cần kiểm tra trước khi dùng \`kubectl rollout undo\` nếu release có database migration?
6. Vì sao Blue-Green cần giữ môi trường cũ sau khi chuyển traffic?
7. Một batch job chỉ chạy mỗi ngày. Có thể COMPLETE release ngay sau 10 phút soak không? Cần thêm bằng chứng gì?
8. Kubernetes báo \`ProgressDeadlineExceeded\`. Điều đó có tự động làm Deployment quay về revision cũ không?
9. Khi auto-rollback đặt Canary về 0%, cần xác minh thêm những gì trước khi xóa Pod Canary?
10. Ai có quyền chốt ABORT và ai xác nhận COMPLETE trong quy trình của nhóm?

**Gợi ý đối chiếu:** (1) HOLD vì mất khả năng quan sát; khôi phục telemetry và xác nhận đủ mẫu; (2) production còn có capacity, quyền, cấu hình, dependency và dữ liệu riêng; (3) ưu tiên chỉ số nghiệp vụ vì giao dịch có thể sai dù HTTP thành công; (4) HOLD khi tín hiệu chưa đủ kết luận nhưng hệ thống vẫn kiểm soát được; (5) schema và dữ liệu mới có tương thích với bản cũ không; (6) giữ đường quay lại khi phát hiện lỗi muộn; (7) chưa, cần quan sát ít nhất một chu kỳ batch đại diện hoặc có kiểm tra bổ sung; (8) không, cần controller hoặc người vận hành quyết định; (9) traffic mới đã ngừng, request đang mở, side effect và dữ liệu đã ghi; (10) phải được chỉ định rõ trong runbook, không để mơ hồ.

---

**Nguyên tắc vận hành:** một release được phép bắt đầu khi có đủ bằng chứng và người chịu trách nhiệm; được tạm dừng khi cần giữ trạng thái để hiểu rủi ro; phải hủy khi tác động vượt giới hạn chấp nhận; và chỉ hoàn thành khi phiên bản mới ổn định cả về kỹ thuật lẫn nghiệp vụ. Các tiêu chí đó cần được chuẩn bị trước, gắn với chiến lược triển khai, dữ liệu và khả năng phục hồi của chính dịch vụ.
