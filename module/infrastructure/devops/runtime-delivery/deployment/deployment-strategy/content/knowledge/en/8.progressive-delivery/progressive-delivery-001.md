# Hiểu progressive delivery là tăng phạm vi phát hành có kiểm soát bằng bằng chứng

## 1. Progressive delivery giải quyết vấn đề gì?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Các chiến lược này mô tả cách thay thế phiên bản hoặc chuyển lưu lượng. Tuy nhiên, một bản phát hành chỉ thực sự an toàn khi nhóm biết thay đổi đang ảnh hưởng tới ai, ở phạm vi nào, tín hiệu vận hành ra sao và khi nào nên tiếp tục hoặc dừng lại.

**Progressive delivery (phát hành tăng dần)** là cách đưa thay đổi vào sử dụng theo từng bước có kiểm soát. Ở mỗi bước, phạm vi tiếp xúc với phiên bản mới được mở rộng khi các bằng chứng về sức khỏe, hiệu năng và kết quả nghiệp vụ đáp ứng tiêu chí đã định. Nếu tín hiệu xấu, quy trình có thể tạm dừng, thu hẹp phạm vi, rollback hoặc chuyển sang phương án sửa lỗi.

Progressive delivery không chỉ là chia phần trăm traffic. Phạm vi có thể được mở rộng theo:

- Tỷ lệ request được định tuyến tới phiên bản mới.
- Nhóm người dùng, tenant hoặc tài khoản nội bộ.
- Khu vực địa lý, cluster, namespace hoặc nhóm node.
- Một tập chức năng được bật bằng feature flag.
- Loại thiết bị, phiên bản client hoặc nhóm nghiệp vụ.
- Mức độ quan trọng của tác vụ hoặc dữ liệu được xử lý.

Điểm cốt lõi là **mỗi lần mở rộng đều có tiêu chí quyết định và bằng chứng quan sát được**. Nhóm không nên tăng phạm vi chỉ vì đã hết một khoảng thời gian chờ nếu chưa có đủ dữ liệu để đánh giá.

Sau bài học, người học có thể:

1. Giải thích progressive delivery và phân biệt nó với một lần deploy thông thường.
2. Chọn cách chia phạm vi phát hành theo traffic, người dùng, khu vực hoặc tính năng.
3. Kết hợp Canary, Blue-Green, Rolling Update và feature flag trong một quy trình phát hành tăng dần.
4. Xác định guardrail, baseline, nhóm đối chứng và tiêu chí promote/pause/abort.
5. Đọc telemetry theo release để phát hiện tác động của phiên bản mới.
6. Thiết kế rollback và bảo đảm tương thích API, session, message cùng database trong thời gian nhiều phiên bản cùng tồn tại.

## 2. Phân biệt deploy, release và progressive delivery

Các khái niệm thường được dùng gần nhau nhưng mô tả những việc khác nhau.

| Khái niệm | Ý nghĩa | Câu hỏi chính |
|---|---|---|
| Build | Tạo artifact từ mã nguồn và dependency | Đã tạo ra artifact nào? |
| Deploy | Đưa artifact và cấu hình vào môi trường chạy | Phiên bản đã được cài ở đâu? |
| Release | Cho phép người dùng hoặc hệ thống sử dụng thay đổi | Ai đã được tiếp cận tính năng mới? |
| Rollout | Quá trình thay thế hoặc mở rộng phiên bản trên hạ tầng | Bao nhiêu instance đã chuyển sang bản mới? |
| Progressive delivery | Mở rộng mức tiếp xúc theo từng bước, dựa trên guardrail và bằng chứng | Khi nào được phép mở rộng tiếp? |

Một artifact có thể đã được deploy tới toàn bộ cluster nhưng tính năng mới vẫn bị tắt bằng feature flag. Ngược lại, một nhóm nhỏ có thể được đưa tới phiên bản mới qua routing trong khi phần lớn người dùng vẫn dùng phiên bản cũ. Vì vậy, trạng thái deploy và phạm vi release phải được theo dõi riêng.

Progressive delivery nối hai chiều kiểm soát:

1. **Hạ tầng và phiên bản:** Pod, container, VM, function, route hoặc backend nào đang chạy artifact mới?
2. **Mức tiếp xúc:** request, người dùng hoặc tính năng nào đang được xử lý theo hành vi mới?

Nếu dashboard chỉ hiển thị số Pod mới mà không thể xác định request hoặc người dùng đã tiếp xúc với thay đổi, nhóm sẽ khó đánh giá tác động thực tế.

## 3. Các nguyên tắc của phát hành tăng dần

### 3.1. Bắt đầu với phạm vi nhỏ có ý nghĩa

Nhóm đầu tiên nên đủ nhỏ để giới hạn ảnh hưởng nhưng đủ lớn để tạo ra tín hiệu có thể đánh giá. Một canary 0,1% traffic có thể quá ít request để phát hiện lỗi hiếm; một nhóm 20 người dùng nội bộ có thể hữu ích hơn nếu họ thực hiện được các luồng nghiệp vụ quan trọng.

Chọn phạm vi theo ba yếu tố:

- **Blast radius:** số người dùng, request hoặc dữ liệu có thể bị ảnh hưởng nếu bản mới lỗi.
- **Signal quality:** lượng mẫu và độ đa dạng của hành vi đủ để phát hiện lỗi hay chưa.
- **Operational cost:** chi phí giữ hai phiên bản, chạy phân tích, hỗ trợ và rollback.

Không có một tỷ lệ canary đúng cho mọi dịch vụ. 1%, 5%, 10% hoặc một tenant nội bộ chỉ là điểm bắt đầu có thể cân nhắc sau khi hiểu lưu lượng và rủi ro.

### 3.2. Mở rộng theo bằng chứng

Mỗi giai đoạn cần có câu hỏi rõ ràng. Ví dụ:

- Pod mới có Ready ổn định không?
- Request mới có tăng lỗi hoặc timeout không?
- p95/p99 latency có vượt ngưỡng không?
- CPU, memory, connection pool hoặc queue lag có tăng bất thường không?
- Luồng nghiệp vụ quan trọng có hoàn tất không?
- Tỷ lệ chuyển đổi hoặc tỷ lệ giao dịch thành công có thay đổi so với baseline không?

Bằng chứng nên đến từ telemetry gắn với release, không chỉ từ cảm nhận hoặc một lần kiểm thử thủ công.

### 3.3. Quyết định trước khi mở rộng

Đặt trước ngưỡng và hành động tương ứng. Nếu đợi đến lúc xảy ra sự cố mới thống nhất thế nào là lỗi nghiêm trọng, nhóm có thể mất thời gian tranh luận trong lúc blast radius tiếp tục tăng.

Các quyết định phổ biến:

- **Promote:** mở rộng sang giai đoạn tiếp theo khi tất cả guardrail bắt buộc đạt.
- **Pause:** giữ nguyên phạm vi để thu thập thêm mẫu hoặc điều tra tín hiệu chưa rõ.
- **Abort:** dừng rollout hoặc tắt tính năng mới khi có điều kiện lỗi.
- **Rollback:** chuyển hạ tầng hoặc routing về phiên bản trước nếu bản mới gây ảnh hưởng.
- **Roll forward:** triển khai bản sửa tiếp theo nếu rollback không an toàn hoặc dữ liệu đã thay đổi theo cách không thể quay lại.

### 3.4. Luôn có giới hạn ảnh hưởng

Progressive delivery giảm blast radius bằng cách giới hạn mức tiếp xúc ban đầu. Nó không loại bỏ lỗi. Nếu guardrail không đủ nhạy, telemetry không gắn release hoặc traffic được chia sai, một bản lỗi vẫn có thể lan rộng.

Cần đặt một giới hạn cứng cho giai đoạn thử nghiệm: tỷ lệ traffic tối đa, số tenant tối đa, số khu vực tối đa hoặc thời gian tối đa được phép giữ trạng thái mixed-version. Chỉ người hoặc quy trình được ủy quyền mới được nâng giới hạn.

## 4. Những cách chia phạm vi phát hành

### 4.1. Theo tỷ lệ traffic

Gateway, ingress, service mesh hoặc traffic controller phân phối một phần request tới phiên bản mới. Ví dụ: 5% request tới canary, 95% tới stable.

Cách này phù hợp với dịch vụ có lưu lượng đều và có thể gắn version vào response, log, metric hoặc trace. Cần lưu ý tỷ lệ cấu hình không phải lúc nào cũng tương đương tỷ lệ request quan sát được trong từng cửa sổ ngắn. Sticky session, kết nối dài, thuật toán cân bằng tải, retry và số lượng client đều có thể làm phân phối thực tế khác tỷ lệ mục tiêu.

### 4.2. Theo nhóm người dùng hoặc tenant

Chọn một tập người dùng nội bộ, tài khoản thử nghiệm hoặc tenant cụ thể. Cách này hữu ích khi cần đánh giá luồng nghiệp vụ đầy đủ, chẳng hạn đăng nhập, tạo đơn, thanh toán thử nghiệm hoặc thao tác quản trị.

Cần kiểm soát việc người dùng thử nghiệm có đại diện cho các loại dữ liệu và hành vi thực tế hay không. Một nhóm chỉ gồm nhân viên kỹ thuật có thể không phát hiện lỗi liên quan tới tenant lớn, locale khác hoặc cấu hình tài khoản đặc biệt.

### 4.3. Theo khu vực hoặc hạ tầng

Mở trước ở một cluster, vùng cloud, namespace hoặc nhóm node. Cách này hữu ích khi rủi ro liên quan tới hạ tầng, mạng, kiến trúc CPU, cấu hình vùng hoặc phụ thuộc tại chỗ.

Không nên chọn một khu vực có lưu lượng thấp đến mức không thể đánh giá tải. Cần xem xét cả tính đại diện của dữ liệu và mức độ khác biệt giữa các vùng.

### 4.4. Theo tính năng bằng feature flag

Feature flag cho phép deploy code mới nhưng chỉ bật hành vi mới cho một nhóm được chọn. Có thể tăng tỷ lệ bật flag từ nhóm nội bộ tới nhiều người dùng hơn mà không phải deploy lại ứng dụng ở mỗi lần thay đổi phạm vi.

Feature flag là một cơ chế điều khiển exposure; nó không tự thay thế kiểm soát phiên bản và hạ tầng. Code mới vẫn nằm trong artifact đã deploy, nên cần kiểm thử đường code bật/tắt, quyền truy cập flag, giá trị mặc định và hành vi khi hệ thống flag không khả dụng.

Flag nên có owner, mục đích, ngày hết hạn và kế hoạch dọn dẹp. Flag tồn tại lâu có thể tạo nhiều nhánh hành vi và làm tăng chi phí kiểm thử.

### 4.5. Shadow traffic

Shadowing gửi bản sao request tới phiên bản mới để so sánh kết quả trong khi response chính vẫn đến từ phiên bản hiện tại. Đây là cách đánh giá khả năng xử lý tải hoặc tính tương thích mà chưa đưa response mới tới người dùng.

Cần đặc biệt cẩn thận với side effect. Request shadow không được gửi email, trừ tiền, tạo đơn hàng, phát message hoặc ghi dữ liệu production như request thật. Có thể dùng dữ liệu đã ẩn danh, môi trường tách biệt, chế độ dry-run hoặc adapter chặn side effect. Shadow response thường được so sánh về nội dung, latency và lỗi; không tự động trở thành kết quả chính thức.

## 5. Progressive delivery kết hợp với các chiến lược triển khai

Progressive delivery là cách điều phối việc mở rộng phát hành. Recreate, Rolling Update, Blue-Green và Canary là các chiến lược hoặc cơ chế có thể được sử dụng bên trong quy trình đó.

| Cơ chế | Cách kết hợp | Điểm cần chú ý |
|---|---|---|
| Recreate | Phát hành theo cửa sổ bảo trì hoặc theo nhóm môi trường tuần tự | Mỗi lần thay phiên bản có downtime; không phù hợp nếu cần canary traffic trong cùng một Deployment |
| Rolling Update | Tăng dần số Pod mới hoặc rollout theo từng nhóm workload | Pod cũ và mới có thể cùng nhận request; cần tương thích API và dữ liệu |
| Blue-Green | Chuẩn bị green, kiểm thử, chuyển tuyến một nhóm hoặc một điểm vào trước rồi mở rộng | Hai môi trường cần đủ tài nguyên; cần quản lý connection drain và rollback |
| Canary | Tăng tỷ lệ request tới phiên bản mới qua các bước | Cần telemetry theo version và traffic routing có khả năng kiểm soát |
| Feature flag | Bật hành vi mới cho nhóm người dùng tăng dần | Flag không thay thế deploy, health check hoặc rollback artifact |

Một quy trình thực tế có thể dùng Rolling Update để đưa image tới các Pod, nhưng giữ feature flag tắt cho tới khi kiểm tra hạ tầng xong. Sau đó bật flag cho nhân viên nội bộ, rồi tenant thử nghiệm, rồi mở rộng dần. Một quy trình khác có thể dùng Blue-Green để dựng green, sau đó dùng gateway chuyển 1%, 10%, 50% rồi 100% traffic tới green. Cách triển khai phụ thuộc khả năng routing và kiến trúc dịch vụ.

### 5.1. Ví dụ các giai đoạn phát hành

Bảng dưới đây là ví dụ minh họa cho một API có lưu lượng đủ lớn. Tỷ lệ và thời lượng phải được điều chỉnh theo dữ liệu thực tế.

| Giai đoạn | Phạm vi | Thời gian quan sát tối thiểu | Điều kiện chuyển tiếp |
|---|---|---:|---|
| Kiểm tra trước release | CI, staging, smoke test | Trước khi mở production | Artifact, probe và kiểm thử bắt buộc đạt |
| Internal | Người dùng nội bộ hoặc tenant thử nghiệm | 15 phút | Không có lỗi nghiêm trọng; luồng nghiệp vụ chính đạt |
| Canary nhỏ | 1% request | 10 phút và đủ mẫu | Error rate, latency, saturation trong guardrail |
| Mở rộng | 5% rồi 20% request | Mỗi bước đủ mẫu và qua cửa sổ quan sát | So sánh với stable/control và không có regression |
| Phần lớn lưu lượng | 50% request | Theo mức tải và rủi ro | Chỉ số kỹ thuật và nghiệp vụ tiếp tục đạt |
| Hoàn tất | 100% request | Sau cutover và hết cửa sổ kiểm tra | Không còn request mới tới stable; rollback path còn hiệu lực theo kế hoạch |

Không được xem các thời lượng trong bảng là mặc định. Với một dịch vụ chỉ nhận vài chục request mỗi phút, 10 phút có thể không tạo đủ mẫu. Với hệ thống thanh toán có chu kỳ nghiệp vụ dài, cần theo dõi lâu hơn để thấy kết quả cuối cùng.

~~~mermaid
flowchart TD
    A["Build và kiểm thử artifact"] --> B["Deploy candidate"]
    B --> C["Health check và smoke test"]
    C --> D["Mở phạm vi nhỏ"]
    D --> E{"Guardrail đạt và đủ mẫu?"}
    E -->|Có| F["Promote sang bước kế tiếp"]
    F --> G{"Đã đạt phạm vi mục tiêu?"}
    G -->|Chưa| D
    G -->|Rồi| H["Hoàn tất release và tiếp tục quan sát"]
    E -->|Chưa rõ| I["Pause và thu thập thêm bằng chứng"]
    I --> E
    E -->|Vi phạm ngưỡng| J["Abort / rollback / roll forward"]
~~~

## 6. Thiết kế guardrail và bằng chứng

Guardrail là điều kiện giới hạn để quyết định có được mở rộng release hay không. Guardrail cần gắn với rủi ro cụ thể của dịch vụ.

### 6.1. Nhóm chỉ số kỹ thuật

| Nhóm | Chỉ số thường dùng | Câu hỏi |
|---|---|---|
| Độ tin cậy | Request success rate, 5xx, timeout, retry | Bản mới có làm tăng lỗi không? |
| Độ trễ | p50, p95, p99 latency | Người dùng có phải chờ lâu hơn không? |
| Tài nguyên | CPU, memory, throttling, file descriptor | Bản mới có tiêu thụ tài nguyên bất thường không? |
| Ổn định Pod | Restart count, OOMKilled, readiness failure | Container có khởi động và duy trì ổn định không? |
| Phụ thuộc | Database latency, connection pool, cache hit, broker errors | Bản mới có gây áp lực lên dependency không? |
| Hàng đợi | Queue lag, consumer lag, retry/dead-letter | Công việc có bị tồn đọng hoặc xử lý lỗi không? |

### 6.2. Nhóm chỉ số nghiệp vụ

Chỉ số kỹ thuật có thể bình thường trong khi người dùng không hoàn thành được công việc. Hãy chọn một số chỉ số phản ánh outcome:

- Tỷ lệ hoàn tất đăng ký hoặc đăng nhập.
- Tỷ lệ tạo đơn thành công.
- Tỷ lệ giao dịch được xác nhận.
- Tỷ lệ tác vụ xử lý đúng hạn.
- Tỷ lệ dữ liệu được ghi nhận hợp lệ.
- Tỷ lệ người dùng hoàn tất luồng chính.

Chỉ số nghiệp vụ cần được định nghĩa cùng mẫu số, cửa sổ thời gian và điều kiện loại trừ. Ví dụ, “tỷ lệ thanh toán thành công” phải phân biệt lỗi do ứng dụng với giao dịch bị từ chối hợp lệ bởi ngân hàng hoặc người dùng.

### 6.3. Baseline và nhóm đối chứng

Để biết candidate có gây regression hay không, cần so sánh với một baseline phù hợp. Có thể dùng:

- Phiên bản stable nhận traffic cùng thời điểm.
- Dữ liệu cùng khung giờ của các ngày tương đương.
- Một nhóm người dùng tương tự chưa bật tính năng mới.
- Baseline trước release, nếu lưu lượng và điều kiện vận hành đủ tương đồng.

So sánh trực tiếp hai nhóm cần đảm bảo chúng tương đồng về khu vực, loại người dùng, loại request, thiết bị và mức tải. Nếu canary chỉ nhận request đơn giản còn stable xử lý request nặng, chênh lệch latency không phản ánh công bằng chất lượng phiên bản.

### 6.4. Đủ mẫu và đủ thời gian quan sát

Không promote chỉ vì tỷ lệ lỗi quan sát đang bằng 0 khi candidate mới nhận 12 request. Cần quy định:

- Số request hoặc giao dịch tối thiểu.
- Cửa sổ thời gian tối thiểu.
- Các phân đoạn quan trọng phải có mẫu.
- Cách xử lý lưu lượng thấp hoặc traffic không đều.
- Khi nào kết quả được xem là không đủ dữ liệu.

Với lỗi hiếm, cần số mẫu lớn hơn để phát hiện. Với tác vụ chạy theo giờ hoặc theo ngày, cửa sổ quan sát phải đủ bao phủ chu kỳ. Nếu dữ liệu không đủ, trạng thái đúng là pause hoặc tiếp tục quan sát, không phải tự động promote.

### 6.5. Guardrail cứng và tín hiệu cảnh báo

Có thể phân loại:

- **Hard guardrail:** vi phạm thì dừng ngay, ví dụ mất dữ liệu, lỗi xác thực nghiêm trọng, tăng đột biến 5xx hoặc vi phạm giới hạn an toàn.
- **Soft signal:** cần điều tra hoặc kéo dài quan sát, ví dụ p95 latency tăng nhẹ nhưng chưa vượt SLO.
- **Business guardrail:** chỉ số nghiệp vụ suy giảm vượt mức cho phép.
- **Capacity guardrail:** mức sử dụng tài nguyên gần ngưỡng khiến bước mở rộng tiếp theo có thể gây quá tải.

Ví dụ chính sách minh họa:

~~~yaml
releasePolicy:
  candidate: catalog-v2
  stages:
    - exposure: 1
      unit: percent
      minDuration: 10m
      minRequests: 1000
    - exposure: 10
      unit: percent
      minDuration: 15m
      minRequests: 5000
    - exposure: 50
      unit: percent
      minDuration: 20m
      minRequests: 10000
  guardrails:
    max5xxRate: 0.5
    maxP95LatencyRegressionPercent: 10
    maxPodRestartIncrease: 0
    requireBusinessMetricCheck: true
~~~

Đây là cấu hình giả lập để minh họa ý tưởng, không phải schema của Kubernetes hay một controller cụ thể. Các ngưỡng 0,5%, 10% và số request phải được xác định từ SLO, baseline, mức rủi ro và năng lực quan sát của từng dịch vụ. Không sao chép nguyên các giá trị này sang production.

## 7. Gắn telemetry với release và cohort

Nếu metric chỉ có nhãn service chung, nhóm khó tách tín hiệu stable và candidate. Cần gắn metadata phiên bản nhất quán vào logs, metrics và traces.

Thông tin hữu ích:

- Service name và environment.
- Release ID hoặc deployment ID.
- Image digest hoặc version đã phát hành.
- Cohort, track hoặc feature flag variant.
- Region/cluster/namespace.
- Request route hoặc operation name.

Không nên đưa user ID, email, token hoặc dữ liệu cá nhân vào metric label. Nhãn có cardinality cao làm tăng chi phí và có thể gây quá tải hệ thống metrics. Dùng identifier đã kiểm soát hoặc sampling phù hợp trong traces/logs.

Ví dụ một log JSON có thể chứa:

~~~json
{
  "service": "catalog",
  "environment": "production",
  "release_id": "catalog-2026-11-30.2",
  "version": "2.0.0",
  "track": "canary",
  "region": "ap-southeast-1",
  "request_id": "req-example",
  "status_code": 200,
  "duration_ms": 84
}
~~~

Ví dụ chỉ minh họa cấu trúc metadata. request_id cần là mã truy vết không mang thông tin bí mật. Dùng cùng tên thuộc tính ở stable và candidate để dashboard có thể so sánh.

Một metric tổng hợp toàn service có thể che mất lỗi chỉ xuất hiện ở canary. Ngược lại, chỉ nhìn canary có thể bỏ qua việc tải tăng trên database dùng chung. Dashboard nên có cả góc nhìn theo cohort/version và góc nhìn toàn hệ thống/dependency.

## 8. Luồng quyết định: promote, pause, abort và rollback

Một giai đoạn phát hành cần một quyết định rõ ràng. Có thể dùng ma trận sau:

| Trạng thái bằng chứng | Quyết định | Hành động |
|---|---|---|
| Tất cả hard/soft guardrail đạt, đủ mẫu và đủ thời gian | Promote | Tăng phạm vi theo bước tiếp theo |
| Không thấy lỗi nhưng chưa đủ mẫu | Pause | Giữ nguyên exposure, chờ thêm request hoặc chu kỳ nghiệp vụ |
| Chỉ số dao động, nguyên nhân chưa rõ | Pause / investigate | Kiểm tra phân đoạn, dependency, tải và telemetry |
| Hard guardrail vi phạm | Abort | Dừng mở rộng, tắt flag hoặc rút traffic candidate |
| Candidate gây regression và stable còn tương thích | Rollback | Chuyển request về stable, giữ log và dữ liệu điều tra |
| Dữ liệu đã thay đổi khiến rollback không an toàn | Roll forward hoặc phục hồi dữ liệu | Triển khai bản sửa tương thích và xử lý dữ liệu theo runbook |

### 8.1. Phân biệt pause với abort

Pause giữ candidate ở phạm vi hiện tại. Nó hữu ích khi cần thêm mẫu hoặc điều tra. Tuy nhiên, cần giới hạn thời gian pause và xác định ai chịu trách nhiệm đưa ra quyết định tiếp theo. Một canary bị pause nhiều giờ vẫn có thể tiếp tục nhận request và tạo side effect.

Abort dừng quy trình mở rộng. Tùy kiến trúc, hành động có thể là đặt traffic weight về 0, tắt feature flag, scale candidate về 0 hoặc khôi phục phiên bản stable. Abort không nhất thiết xóa candidate ngay; giữ lại môi trường có thể cần thiết để thu thập bằng chứng.

### 8.2. Rollback không chỉ là đổi image

Rollback cần bao gồm:

1. Đưa request mới khỏi candidate.
2. Xác nhận stable còn Ready và đủ capacity.
3. Kiểm tra session, API, schema, message và side effect.
4. Khôi phục route hoặc feature flag.
5. Drain request đang chạy trên candidate.
6. Xác nhận error rate, latency và outcome nghiệp vụ phục hồi.
7. Ghi lại release ID, thời điểm, phạm vi ảnh hưởng và nguyên nhân.

Nếu candidate đã ghi dữ liệu theo schema mới, stable phải hiểu được dữ liệu đó. Nếu không, cần roll forward hoặc quy trình phục hồi dữ liệu. Không nên xóa candidate trước khi lưu lại log, trace và trạng thái cần điều tra.

## 9. Quản lý tương thích khi nhiều phiên bản cùng tồn tại

Progressive delivery thường tạo ra một khoảng thời gian stable và candidate cùng chạy hoặc cùng xử lý dữ liệu. Điều này đòi hỏi tương thích ngược và xuôi ở các hợp đồng liên quan.

### 9.1. API và client

Nếu candidate thay đổi response field hoặc semantics, client cũ có thể không hiểu response mới. Hãy duy trì hợp đồng tương thích trong cửa sổ phát hành hoặc version hóa API rõ ràng.

Nếu mobile client được phát hành qua app store, không thể giả định mọi người dùng cập nhật cùng lúc. Backend cần hỗ trợ các phiên bản client còn nằm trong chính sách hỗ trợ.

### 9.2. Database

Dùng expand–migrate–contract:

1. Thêm schema mới mà stable vẫn hoạt động.
2. Phát hành code có khả năng đọc/ghi tương thích.
3. Backfill dữ liệu và xác minh.
4. Mở rộng candidate theo bằng chứng.
5. Chỉ xóa schema cũ sau khi hết cửa sổ rollback.

Không để candidate thực hiện migration phá hủy trước khi quyết định promote cuối cùng.

### 9.3. Message và event

Consumer cũ có thể nhận message do producer mới phát. Cần giữ schema message tương thích, version hóa event và xử lý unknown field an toàn. Với queue, theo dõi consumer lag, retry, dead-letter và khả năng xử lý message được phát trước cutover.

### 9.4. Cache và session

Hai phiên bản có thể dùng key hoặc cấu trúc cache khác nhau. Hãy version hóa cache key khi cần, có chiến lược invalidation và kiểm tra session format. Nếu dùng sticky session, cần hiểu người dùng có thể tiếp tục gắn với phiên bản cũ bao lâu.

## 10. Ví dụ triển khai progressive delivery trên Kubernetes

Kubernetes Deployment hỗ trợ rollout theo RollingUpdate hoặc Recreate. Bản thân Deployment không cung cấp mọi khả năng traffic splitting theo tỷ lệ cho Canary. Để điều khiển tỷ lệ request, nhóm thường cần ingress/gateway, service mesh hoặc rollout controller có tích hợp routing và phân tích metric.

Một manifest Deployment có thể gắn version rõ ràng để quan sát:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-canary
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog
      track: canary
  template:
    metadata:
      labels:
        app: catalog
        track: canary
        app.kubernetes.io/version: "2.0.0"
      annotations:
        delivery.example.com/release-id: "catalog-2026-11-30.2"
    spec:
      containers:
        - name: app
          image: registry.example.com/catalog@sha256:REPLACE_WITH_FULL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

Manifest này chỉ tạo nhóm candidate và gắn metadata. Nó **không tự chia traffic 1%**. Cần cấu hình routing ở thành phần có hỗ trợ traffic weight, rồi xác nhận tỷ lệ thực tế bằng log hoặc metric. Thay digest giữ chỗ bằng digest đầy đủ đã được phê duyệt.

### 10.1. Các lệnh quan sát cơ bản

~~~bash
kubectl get deployments
kubectl get pods -l app=catalog -L track,app.kubernetes.io/version
kubectl get endpointslices -l kubernetes.io/service-name=catalog
kubectl rollout status deployment/catalog-canary
kubectl describe deployment catalog-canary
~~~

Đọc log theo release:

~~~bash
kubectl logs deployment/catalog-canary --since=10m
~~~

Các lệnh này cho biết trạng thái Kubernetes và log của candidate. Chúng không chứng minh routing controller đã phân phối đúng tỷ lệ hoặc toàn bộ request production đang đi theo kế hoạch. Hãy đối chiếu thêm cấu hình route, backend health, response version và telemetry ở gateway.

### 10.2. Pseudocode cho quyết định tự động

~~~text
for each release_stage:
    set_candidate_exposure(stage.exposure)
    wait_until(stage.minimum_duration)

    if hard_guardrail_failed:
        abort_release()
        route_traffic_to_stable()
        notify_owner()
        stop

    if sample_count < stage.minimum_samples:
        pause_release()
        collect_more_evidence()
        continue

    if business_or_technical_metrics_are_ambiguous:
        pause_release()
        investigate()
        continue

    if all_required_guardrails_pass:
        promote_to_next_stage()

if all_stages_pass:
    mark_release_complete()
    keep_observing_during_rollback_window()
~~~

Pseudocode diễn tả logic điều phối. Trong triển khai thật, cần định nghĩa timeout, retry, quyền phê duyệt, cách xử lý hệ thống metrics không khả dụng và cơ chế chống hai pipeline cùng thay đổi một route.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ dựa vào tỷ lệ traffic | Mẫu không đủ hoặc nhóm thử nghiệm không đại diện | Đặt cả tỷ lệ, số mẫu và điều kiện phân đoạn |
| Không gắn release ID | Không biết metric thuộc phiên bản nào | Chuẩn hóa metadata version trên logs/metrics/traces |
| Chỉ đo 5xx | Bỏ sót latency, dữ liệu sai và lỗi nghiệp vụ | Kết hợp technical và business guardrails |
| Tăng exposure theo timer | Mở rộng dù tín hiệu chưa rõ | Timer chỉ là điều kiện tối thiểu; cần đủ mẫu và guardrail |
| Canary chỉ nhận request nhẹ | So sánh không công bằng với stable | Phân tầng theo route, tenant, loại request |
| Không có baseline | Không biết biến động là do release hay tải | Dùng stable/control hoặc baseline cùng điều kiện |
| Rollback không kiểm tra dữ liệu | Phiên bản cũ không đọc được dữ liệu mới | Thiết kế schema tương thích và diễn tập rollback |
| Giữ feature flag vô thời hạn | Tăng nhánh logic và rủi ro cấu hình | Gắn owner, ngày hết hạn và task dọn dẹp |
| Tắt candidate quá sớm | Mất bằng chứng điều tra | Giữ log, trace và artifact theo chính sách |
| Metrics backend bị lỗi | Không thể đánh giá an toàn nhưng pipeline vẫn promote | Fail-safe: pause khi bằng chứng bắt buộc không sẵn có |

Một nguyên tắc quan trọng là **không đủ bằng chứng không đồng nghĩa với bằng chứng an toàn**. Nếu hệ thống metrics, tracing hoặc routing controller không hoạt động, quy trình cần chuyển sang trạng thái pause hoặc cơ chế xử lý đã định trước.

## 12. Bài thực hành: mở rộng release theo bằng chứng

### Mục tiêu

Triển khai một phiên bản catalog mới dưới dạng candidate, mở phạm vi cho một nhóm nội bộ rồi tăng dần traffic. Người học cần thu thập bằng chứng ở từng bước, đưa ra quyết định promote hoặc pause và diễn tập rollback.

### Chuẩn bị

- Một phiên bản stable đang phục vụ.
- Một artifact candidate có digest bất biến.
- Routing layer hỗ trợ chia traffic hoặc feature flag có thể chọn cohort.
- Response/log có release ID và version.
- Dashboard có error rate, latency, resource usage và ít nhất một chỉ số nghiệp vụ.
- Một endpoint hoặc test case có thể mô phỏng lỗi trong môi trường thử nghiệm.
- Stable và candidate tương thích với cùng database/session/message trong cửa sổ phát hành.

### Các bước

1. **Thiết lập baseline:** ghi lưu lượng, error rate, p95/p99 latency, CPU/memory và outcome nghiệp vụ của stable.
2. **Deploy candidate:** đưa image mới lên hạ tầng, chờ Pod Ready và chạy smoke test qua đường preview.
3. **Internal cohort:** bật tính năng hoặc route candidate cho nhóm nội bộ; xác nhận các luồng chính.
4. **Canary nhỏ:** mở 1% hoặc một cohort nhỏ. Chờ đủ thời gian và số request đã quy định.
5. **Đánh giá:** so sánh candidate với stable theo cùng loại request và khu vực; ghi lại mọi guardrail.
6. **Pause có chủ đích:** nếu mẫu chưa đủ, giữ exposure và chờ thêm dữ liệu. Không tự động promote chỉ vì timer kết thúc.
7. **Promote:** nếu bằng chứng đạt, tăng lên bước tiếp theo, ví dụ 10%, rồi 50%.
8. **Mô phỏng regression:** trong môi trường lab, làm candidate tăng latency hoặc trả lỗi cho một route cụ thể.
9. **Abort/rollback:** kích hoạt guardrail, đưa traffic về stable hoặc tắt flag; giữ lại telemetry để phân tích.
10. **Xác nhận phục hồi:** kiểm tra request, session, dữ liệu, queue và chỉ số nghiệp vụ.
11. **Hoàn tất:** khi đạt 100%, tiếp tục theo dõi trong cửa sổ rollback; chỉ dọn phiên bản cũ và flag theo kế hoạch.

### Bảng ghi bằng chứng

| Giai đoạn | Exposure | Số mẫu | Error rate candidate/stable | p95 candidate/stable | Business outcome | Quyết định |
|---|---:|---:|---|---|---|---|
| Internal |  |  |  |  |  |  |
| Canary |  |  |  |  |  |  |
| Mở rộng 1 |  |  |  |  |  |  |
| Mở rộng 2 |  |  |  |  |  |  |
| Hoàn tất |  |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao nhóm thử nghiệm có thể không đại diện cho toàn bộ người dùng?
- Tại sao cần cả số mẫu tối thiểu và thời gian quan sát?
- Nếu error rate ổn định nhưng p95 latency tăng, quyết định có nên promote không?
- Nếu candidate chỉ lỗi với tenant có dữ liệu lớn, dashboard cần phân đoạn như thế nào?
- Nếu metrics backend không khả dụng, pipeline nên xử lý ra sao?
- Khi nào pause là phù hợp và khi nào cần abort ngay?
- Nếu candidate đã ghi dữ liệu mới, rollback về stable có an toàn không?
- Làm sao chứng minh request thực tế đã đi tới candidate theo exposure mục tiêu?

### Tiêu chí hoàn thành

- Có release ID và digest xác định cho candidate.
- Có baseline và telemetry phân biệt stable/candidate.
- Mỗi giai đoạn có exposure, số mẫu, thời gian và guardrail.
- Có ít nhất một quyết định pause/promote dựa trên dữ liệu.
- Diễn tập abort/rollback và xác minh dữ liệu, session cùng request.
- Có báo cáo kết quả và đề xuất điều chỉnh ngưỡng cho lần phát hành sau.

## 13. Checklist trước khi mở rộng phạm vi

- [ ] Artifact candidate đã được kiểm thử và xác định bằng digest.
- [ ] Có release ID thống nhất trên logs, metrics và traces.
- [ ] Đã xác định cohort hoặc tỷ lệ exposure ban đầu.
- [ ] Cohort có tính đại diện cho hành vi cần kiểm tra.
- [ ] Có baseline hoặc nhóm stable/control để so sánh.
- [ ] Guardrail kỹ thuật và nghiệp vụ đã được định nghĩa.
- [ ] Có số mẫu tối thiểu và thời gian quan sát cho từng bước.
- [ ] Có giới hạn blast radius và exposure tối đa.
- [ ] Có người chịu trách nhiệm promote, pause, abort và rollback.
- [ ] Routing hoặc feature flag có thể kiểm tra trạng thái thực tế.
- [ ] Stable và candidate tương thích với API, database, session và message.
- [ ] Có phương án khi metrics hoặc controller không khả dụng.
- [ ] Đã diễn tập rollback và xác nhận dữ liệu không bị hỏng.
- [ ] Có kế hoạch dọn feature flag và thu hồi tài nguyên sau release.

## 14. Tự đánh giá

Người học hoàn thành bài khi có thể mô tả một quy trình phát hành bắt đầu từ phạm vi nhỏ, thu thập bằng chứng, đánh giá guardrail rồi mới mở rộng. Cần phân biệt deploy với release, hiểu các cách chọn cohort, biết kết hợp Canary/Blue-Green/feature flag và xác định cách rollback khi phiên bản mới gây regression.

**Sai lầm cần tránh:** coi progressive delivery chỉ là đặt traffic weight; promote khi chưa đủ mẫu; chỉ nhìn health check hoặc HTTP 200; không phân biệt metric stable và candidate; quên kiểm tra dữ liệu được ghi trong giai đoạn mixed-version; và tiếp tục mở rộng khi hệ thống quan sát không cung cấp bằng chứng đáng tin cậy.

Kết quả cuối cùng là một chính sách phát hành có các giai đoạn rõ ràng, mỗi giai đoạn có phạm vi, thời gian, số mẫu, guardrail và hành động khi đạt hoặc vi phạm ngưỡng. Nhóm có thể giải thích vì sao một release được mở rộng, bị pause hay rollback bằng bằng chứng quan sát được.

