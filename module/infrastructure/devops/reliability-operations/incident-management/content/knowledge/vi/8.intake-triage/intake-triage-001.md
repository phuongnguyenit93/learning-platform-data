# Tiếp nhận cảnh báo và xác định dịch vụ bị nghi ngờ

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Tiếp nhận và đánh giá

Một sự cố dịch vụ thường bắt đầu bằng tín hiệu chưa đầy đủ: tỷ lệ lỗi tăng, một kiểm tra tổng hợp thất bại, người dùng báo không thanh toán được hoặc hệ thống quan sát mất dữ liệu. Nhiệm vụ của người trực vận hành là **tiếp nhận tín hiệu, đánh giá nhanh mức ảnh hưởng và xác định dịch vụ cần điều tra trước**. Ở bước này chưa cần chứng minh nguyên nhân gốc rễ.

Bài học thuộc lộ trình quản lý sự cố dịch vụ: từ phát hiện và phân cấp ảnh hưởng, phối hợp Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp đến postmortem không đổ lỗi và cải tiến runbook. Tiếp nhận và đánh giá đúng giúp các bước sau dựa trên cùng một bức tranh tình huống.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **cảnh báo**, **triệu chứng**, **sự cố**, **dịch vụ bị ảnh hưởng**, **dịch vụ bị nghi ngờ** và **nguyên nhân gốc rễ**.
2. Tiếp nhận cảnh báo từ hệ thống quan sát hoặc người dùng, kiểm tra độ tin cậy, gom các tín hiệu liên quan và lưu mốc thời gian.
3. Định lượng sơ bộ phạm vi ảnh hưởng theo hành trình người dùng, môi trường, khu vực, tỷ lệ lỗi, độ trễ và thời lượng.
4. Dùng nhãn cảnh báo, sơ đồ phụ thuộc, metrics, logs, traces và thay đổi gần đây để lập danh sách dịch vụ nghi ngờ có bằng chứng.
5. Chuyển giao một hồ sơ triage đủ rõ cho người phụ trách xử lý hoặc Incident Commander, kể cả khi nguyên nhân còn chưa biết.

## 2. Hiểu đúng điều đang được phát hiện

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Signal / tín hiệu** | Một quan sát có thể liên quan đến sức khỏe dịch vụ | Số HTTP 5xx tăng trong 5 phút |
| **Alert / cảnh báo** | Tín hiệu được hệ thống hoặc con người đưa vào luồng xử lý | `High5xxRate` chuyển sang trạng thái firing |
| **Symptom / triệu chứng** | Biểu hiện quan sát được, chưa khẳng định nguyên nhân | API `checkout` trả 502 |
| **Incident / sự cố** | Gián đoạn hoặc suy giảm cần được điều phối theo quy trình tổ chức | Nhiều khách không hoàn tất thanh toán |
| **Affected service / dịch vụ bị ảnh hưởng** | Dịch vụ, chức năng hoặc hành trình đang thể hiện suy giảm | `checkout-api` |
| **Suspected service / dịch vụ bị nghi ngờ** | Ứng viên cần điều tra dựa trên bằng chứng hiện có | `payment-adapter` |
| **Root cause / nguyên nhân gốc rễ** | Giải thích đã được kiểm chứng sau quá trình điều tra | Một thay đổi cấu hình gây cạn kết nối |

**Cảnh báo chỉ ra nơi phát hiện triệu chứng, không nhất thiết chỉ ra nơi phát sinh lỗi.** API gateway trả 502 có thể do chính gateway, dịch vụ phía sau, DNS nội bộ hoặc một hệ thống thanh toán bên ngoài. Nhãn `service=edge-gateway` là dữ liệu định tuyến ban đầu, chưa phải kết luận rằng gateway gây ra sự cố.

Triage cần trả lời ba câu hỏi theo thứ tự thực dụng: **Điều gì đang xảy ra? Ai hoặc chức năng nào bị ảnh hưởng? Nên điều tra ở đâu trước?** Câu hỏi “vì sao xảy ra?” được tiếp tục trong giai đoạn điều tra.

## 3. Dữ liệu tối thiểu khi tiếp nhận cảnh báo

Một cảnh báo hữu ích cần đủ ngữ cảnh để người nhận khác hiểu được mà không phải hỏi lại từ đầu.

| Nhóm dữ liệu | Cần ghi nhận | Vì sao cần |
|---|---|---|
| Danh tính | Alert ID, nguồn, tên rule, URL dashboard hoặc ticket | Truy vết bản gốc, chống bỏ sót và trùng lặp |
| Thời gian | `first_seen`, thời điểm nhận, lần quan sát mới nhất, múi giờ | Phân biệt sự cố mới, kéo dài hay đã kết thúc |
| Vị trí | Environment, cluster, namespace, region, tenant nếu có | Tránh nhầm staging với production và khoanh vùng phạm vi |
| Tài nguyên | Nhãn service, workload, endpoint, pod/host, upstream | Có đầu mối tra cứu topology |
| Triệu chứng | Metric/query, giá trị đo, ngưỡng, khoảng thời gian, log/trace liên quan | Xác minh độ nghiêm trọng và tính nhất quán |
| Ảnh hưởng | Hành trình người dùng, số request/khách hàng, loại lỗi, khu vực | Ưu tiên hành động theo tác động thực |
| Trách nhiệm | Người đã nhận, kênh phối hợp, người điều tra tiếp | Không để cảnh báo “đã xem” nhưng không có chủ sở hữu |
| Trạng thái | New, acknowledged, investigating, linked, resolved theo quy ước đội | Giúp bàn giao và tránh điều tra lặp |

Khi cảnh báo không có đủ nhãn, **ghi `unknown` rồi tìm thêm bằng chứng**. Không điền tên dịch vụ hoặc mức ảnh hưởng bằng suy đoán như thể đó là dữ kiện đã xác nhận. Không đưa token, dữ liệu cá nhân, thông tin thanh toán hoặc payload nhạy cảm vào ticket và kênh sự cố.

### Nguồn tín hiệu thường gặp

- **SLI/SLO và metrics:** tỷ lệ lỗi, độ trễ, mức độ sẵn sàng, tốc độ tiêu hao error budget.
- **Synthetic monitoring:** kiểm tra đăng nhập, tìm kiếm, thanh toán từ vị trí bên ngoài.
- **Logs và distributed traces:** lỗi ứng dụng, timeout, đường đi của một request qua nhiều service.
- **Hạ tầng và nền tảng:** pod restart, node pressure, saturation, lưu lượng bất thường, mất scrape.
- **Báo cáo từ con người:** ticket hỗ trợ, phản hồi khách hàng hoặc đội kinh doanh.

Một báo cáo người dùng có thể đến trước cảnh báo tự động. Ngược lại, một cảnh báo CPU cao có thể chưa ảnh hưởng đến người dùng. Cả hai đều cần được phân loại bằng bằng chứng.

## 4. Quy trình intake và triage

### Bước 1 — Nhận, xác nhận và giữ dấu vết

Người trực xác nhận đã nhận cảnh báo trong công cụ trực ca, mở liên kết nguồn và ghi mốc thời gian. Lưu trạng thái firing/resolved tại thời điểm xem; lưu ID và đường dẫn truy vấn để đồng đội tái lập quan sát. Nếu nhiều cảnh báo có cùng khoảng thời gian, khu vực và hành trình bị ảnh hưởng, liên kết chúng vào một vụ việc theo quy tắc của tổ chức. **Không mặc định một cảnh báo là một sự cố riêng**, cũng không tự động gộp hai sự cố chỉ vì chúng xuất hiện cùng phút.

Nếu có người khác đã nhận quyền điều phối, bổ sung bằng chứng vào cùng hồ sơ và báo kênh điều phối thay vì mở luồng xử lý cạnh tranh.

### Bước 2 — Kiểm tra tín hiệu có đáng tin không

Đối chiếu ít nhất một nguồn quan sát độc lập khi có thể:

- Alert còn firing hay đã tự hồi phục? Metric hiện tại có dữ liệu mới không?
- Mẫu số lưu lượng có đủ lớn? Một lỗi trong tổng hai request không tương đương 50% lỗi trên hàng triệu request.
- Dashboard có bị thiếu scrape, sai nhãn hoặc lệch thời gian không?
- Synthetic check ở nhiều khu vực có đồng thời thất bại không? Người dùng thật có báo cùng triệu chứng không?
- Có bảo trì đã thông báo hoặc thay đổi định tuyến cảnh báo làm đổi cách đo không?

**Mất telemetry cũng là sự kiện cần xử lý**: không có dữ liệu không đồng nghĩa dịch vụ khỏe. Nếu không xác minh được, ghi trạng thái `unverified` và nêu rõ lý do, thay vì đóng cảnh báo là false positive.

### Bước 3 — Xác định ảnh hưởng và mức ưu tiên tạm thời

Bắt đầu từ hành trình người dùng: đăng nhập, xem sản phẩm, thanh toán, tạo đơn, đọc dữ liệu. Sau đó xác định môi trường, vùng địa lý, phân khúc khách, tỷ lệ request thất bại, độ trễ, thời điểm bắt đầu và xu hướng lan rộng.

Có thể dùng **bốn tín hiệu vàng** như khung quan sát: latency (độ trễ), traffic (lưu lượng), errors (lỗi), saturation (mức bão hòa). Đọc chúng trong cùng khung thời gian để tránh kết luận dựa trên một đồ thị đơn lẻ.

Mức độ nghiêm trọng ban đầu là **đánh giá tạm thời theo ma trận severity của tổ chức**. Ví dụ, hành trình thanh toán production bị chặn có thể cần huy động ngay cả khi chưa tìm ra dịch vụ gây lỗi. Nếu mức độ ảnh hưởng chưa rõ nhưng có khả năng lớn, chủ động escalates theo runbook, ghi `severity: provisional` và cập nhật khi có số liệu.

### Bước 4 — Đi từ điểm quan sát đến chuỗi phụ thuộc

Tìm entry point của hành trình lỗi rồi lần theo tuyến request hoặc dependency map. Ví dụ:

```mermaid
flowchart LR
    U[Người dùng] --> E[edge-gateway]
    E --> C[checkout-api]
    C --> P[payment-adapter]
    P --> X[Nhà cung cấp thanh toán]
    C --> O[order-db]
```

Khi gateway trả 502, hãy xem trace lỗi đi qua nhánh nào. Nếu request tới `checkout-api` được xử lý, nhưng span gọi `payment-adapter` timeout, ứng viên ưu tiên có thể chuyển từ gateway sang adapter hoặc upstream của nó. Khi nhiều service cùng suy giảm, kiểm tra phụ thuộc chung như database, message broker, DNS, mạng, secret/certificate hoặc hệ thống xác thực.

Sơ đồ phụ thuộc là **giả thuyết cấu trúc**; đối chiếu với định tuyến thực tế, service discovery và trace ở thời điểm sự cố, vì topology triển khai có thể đã thay đổi.

### Bước 5 — Xếp hạng dịch vụ nghi ngờ bằng bằng chứng

Mỗi ứng viên nên có ít nhất một dấu hiệu ủng hộ và một việc cần kiểm chứng tiếp. Đối chiếu các lớp thông tin:

| Dấu hiệu quan sát | Hướng điều tra ưu tiên | Điều chưa được phép kết luận |
|---|---|---|
| Gateway tăng 502 nhưng backend log có timeout | Backend hoặc upstream mà backend gọi | Gateway chính là nguyên nhân |
| Một route lỗi, route khác cùng gateway vẫn khỏe | Service/path phụ trách route lỗi | Toàn bộ gateway ngừng hoạt động |
| Nhiều service tăng latency đồng thời | Phụ thuộc hoặc hạ tầng dùng chung | Tất cả service cùng phát sinh lỗi riêng |
| Lỗi bắt đầu ngay sau deploy một service | Thay đổi vừa triển khai và các thay đổi liên quan | Deploy chắc chắn gây lỗi |
| Synthetic bên ngoài lỗi, SLI nội bộ ổn định | DNS, CDN, edge, auth, đường mạng hoặc khác biệt góc đo | Không có ảnh hưởng thực tế |
| Alert im lặng và nhiều target mất scrape | Hệ thống quan sát và khả năng mất telemetry | Dịch vụ đã khôi phục |

Một cách ghi **độ tin cậy** đơn giản:

- **Thấp:** chỉ có nhãn cảnh báo hoặc tương quan thời gian.
- **Trung bình:** nhiều nguồn độc lập cùng chỉ về một ứng viên, nhưng vẫn có cách giải thích khác.
- **Cao:** trace, logs và metrics nhất quán; đã xác minh đường lỗi và ranh giới phụ thuộc. Vẫn chưa đồng nghĩa đã chứng minh root cause.

Ví dụ: `payment-adapter — medium confidence; nhiều trace checkout lỗi tại lời gọi adapter, cần kiểm tra provider và connection pool`. Có thể giữ **nhiều ứng viên**; thứ tự ưu tiên thay đổi khi xuất hiện bằng chứng mới.

### Bước 6 — Định tuyến, huy động và chuyển giao

Gửi hồ sơ triage đến owner theo service catalog/on-call rotation; nếu chưa xác định owner, dùng quy tắc escalation của hệ thống đang trực. Khi tác động đủ lớn hoặc nhiều đội cần phối hợp, báo Incident Commander theo quy trình, nêu rõ mức ảnh hưởng và những gì chưa biết. Incident Commander điều phối người, ưu tiên, quyết định và nhịp cập nhật; người triage tiếp tục cung cấp bằng chứng, không tự nhận mọi trách nhiệm.

Nếu đang có sự cố ảnh hưởng nghiêm trọng, **không chờ chứng minh nguyên nhân rồi mới huy động**. Thực hiện giảm thiểu (rollback, chuyển traffic, ngắt tính năng...) chỉ theo quyền hạn, runbook và đánh giá rủi ro của đội xử lý; bài này tập trung vào intake và xác định đầu mối.

### Bước 7 — Cập nhật khi giả thuyết thay đổi

Ghi mỗi mốc theo cấu trúc “thời gian — quan sát — bằng chứng — quyết định — người thực hiện”. Phân biệt **fact** (dữ kiện), **hypothesis** (giả thuyết) và **next check** (kiểm tra tiếp). Khi adapter hết timeout nhưng checkout vẫn lỗi, cập nhật danh sách nghi ngờ và thông báo cho người điều phối; không giữ kết luận cũ chỉ vì đã đưa vào ticket ban đầu.

## 5. Lưu đồ quyết định trong những phút đầu

```mermaid
flowchart TD
    A["Nhận alert hoặc báo cáo người dùng"] --> B["Xác nhận nhận việc; ghi ID và thời gian"]
    B --> C{"Tín hiệu có thể xác minh?"}
    C -- "Chưa" --> D["Ghi unverified; kiểm tra telemetry và nguồn độc lập"]
    C -- "Có" --> E["Đo ảnh hưởng người dùng và phạm vi"]
    D --> E
    E --> F{"Có ảnh hưởng lớn hoặc rủi ro lan rộng?"}
    F -- "Có" --> G["Escalate và huy động theo runbook"]
    F -- "Chưa rõ/không" --> H["Tiếp tục triage có chủ sở hữu"]
    G --> I["Lần theo entry point, traces và dependency map"]
    H --> I
    I --> J["Xếp ứng viên theo bằng chứng và confidence"]
    J --> K["Ghi hồ sơ, owner, next check và thời điểm cập nhật"]
    K --> L["Điều tra/giảm thiểu và liên tục cập nhật giả thuyết"]
```

Không có quy định chung rằng mọi sự cố phải được khoanh vùng trong một số phút cố định. Đội trực cần áp dụng mục tiêu nhận cảnh báo, thời điểm escalation và nhịp cập nhật đúng theo chính sách vận hành của mình.

## 6. Bộ công cụ điều tra ban đầu

Những ví dụ sau chỉ để minh họa **thao tác đọc**. Tên metric, nhãn, namespace và service phải được thay bằng tên thực tế; kiểm tra quyền truy cập trước khi sử dụng.

**PromQL — quan sát tỷ lệ lỗi HTTP 5xx theo service** (giả sử `http_requests_total` có nhãn `service` và `status`):

```promql
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service) (rate(http_requests_total[5m])),
  1e-9
)
```

Tỷ lệ trên cần đọc cùng tổng lưu lượng và độ rộng cửa sổ đo: mẫu số nhỏ làm tỷ lệ biến động mạnh. Một số hệ thống dùng `http_server_requests_seconds_count`, `code` hoặc `status_code` thay cho ví dụ này.

**PromQL — độ trễ p95** (chỉ áp dụng nếu dịch vụ có histogram bucket tương ứng):

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

**Kubernetes — kiểm tra trạng thái workload và sự kiện**, với context/namespace được xác nhận:

```bash
kubectl --context prod-context -n commerce get deploy,pods -l app=payment-adapter
kubectl --context prod-context -n commerce get events --sort-by=.lastTimestamp
```

Pod `Running` không chứng minh request nghiệp vụ thành công; còn pod restart có thể là hệ quả tải tăng hoặc triệu chứng của lỗi khác. Dùng trace và chỉ số request để đặt các phát hiện này vào đúng ngữ cảnh.

Khi tìm logs/traces, ưu tiên `trace_id`, request route, thời gian, mã lỗi, span gọi downstream và thời lượng. Dùng mã tương quan để nối nhiều service; hạn chế tìm bằng nội dung payload người dùng. Với tracing, thuộc tính tài nguyên OpenTelemetry `service.name` giúp xác định service phát sinh span, nhưng cần theo dõi đầy đủ cả upstream và downstream.

## 7. Ví dụ thực hành: báo lỗi ở checkout, nghi ngờ payment-adapter

Giả sử một hệ thống thương mại điện tử gồm `edge-gateway`, `checkout-api`, `payment-adapter` và nhà cung cấp thanh toán bên ngoài. Các số liệu sau **hoàn toàn giả định** để minh họa cách triage.

| Thời điểm (ICT, UTC+7) | Quan sát | Hành động / suy luận |
|---|---|---|
| 14:02 | Alert `High5xxRate` tại `edge-gateway` cho route checkout | Nhận alert, lưu ID và đồ thị, mở hồ sơ |
| 14:04 | Synthetic checkout ở hai điểm đo thất bại; các route tìm kiếm vẫn ổn | Ảnh hưởng hiện tập trung ở checkout |
| 14:06 | Tỷ lệ lỗi checkout tăng từ gần 0% lên khoảng 18% trên lưu lượng đáng kể | Xác nhận suy giảm hướng người dùng; đánh giá severity tạm |
| 14:07 | Nhiều trace lỗi đi từ `checkout-api` sang `payment-adapter` và kết thúc bằng timeout | Xếp adapter và dependency bên ngoài thành ứng viên ưu tiên |
| 14:09 | Độ trễ p95 của adapter tăng mạnh; chưa có bằng chứng provider gặp sự cố | Tăng độ tin cậy với hướng điều tra adapter, chưa chốt root cause |
| 14:11 | Owner adapter nhận điều tra; Incident Commander được thông báo theo mức ảnh hưởng | Bàn giao evidence, phân công kiểm tra connection pool và provider |

**Những gì đã biết:** một tỷ lệ đáng kể yêu cầu checkout thất bại; triệu chứng xác minh từ synthetic và metrics; các trace lỗi thường dừng ở lời gọi adapter.

**Những gì chưa biết:** lỗi nằm trong adapter, kết nối mạng hay nhà cung cấp bên ngoài; tất cả vùng và nhóm khách có cùng bị ảnh hưởng hay không; có thay đổi cấu hình nào liên quan hay không.

Ví dụ một bản ghi triage đầy đủ:

```yaml
incident_id: INC-EXAMPLE-001
state: investigating
first_seen: "14:02 ICT"
environment: production
affected_journey: checkout
observed_symptom: "HTTP 502/timed out requests, ~18% trong cửa sổ 5 phút"
confirmed_scope: "Route checkout tại hai điểm synthetic; phạm vi khách hàng còn cần đo"
severity: "provisional; áp dụng ma trận nội bộ"
suspected_services:
  - name: payment-adapter
    confidence: medium
    evidence: "Trace timeout ở downstream call; p95 adapter tăng"
  - name: external-payment-provider
    confidence: low
    evidence: "Là phụ thuộc của adapter; chưa xác minh trạng thái provider"
known_unknowns:
  - "Phạm vi theo region và tenant"
  - "Adapter hay provider gây timeout"
next_checks:
  - "Kiểm tra connection pool và error logs của adapter"
  - "So sánh timeout theo region; kiểm tra trạng thái provider"
owner: "On-call của payment-adapter"
communications: "Đã báo Incident Commander theo quy trình"
evidence_links: "Liên kết alert, dashboard và trace phải được điền trong ticket thực"
next_update: "Theo nhịp cập nhật của incident"
```

Đặt `payment-adapter` ở vị trí nghi ngờ không có nghĩa đội adapter chịu lỗi. Mục đích là chuyển người có chuyên môn và bằng chứng đến nơi cần xác minh nhanh nhất; postmortem sau này phải phân tích hệ thống và điều kiện góp phần, không quy trách nhiệm cá nhân.

## 8. Mẫu bàn giao ngắn cho Incident Commander hoặc đội tiếp nhận

Khi trao đổi khẩn cấp, dùng câu ngắn, ưu tiên thông tin có thể hành động:

```text
[Thời gian / múi giờ] [ID incident] [Trạng thái]
Ảnh hưởng: hành trình nào, production/staging, region, tỷ lệ lỗi/độ trễ.
Bằng chứng: alert, metric, synthetic, trace ID và liên kết liên quan.
Dịch vụ bị nghi ngờ: tên + confidence + lý do.
Chưa rõ: các giả thuyết hoặc khoảng trống dữ liệu.
Đã làm: xác nhận, liên kết alert, escalation hoặc kiểm tra an toàn.
Đề nghị: owner/đội cần hỗ trợ, phép kiểm chứng tiếp theo.
Lần cập nhật tiếp: thời điểm hoặc cadence theo runbook.
```

Ví dụ: “14:11 ICT, INC-EXAMPLE-001: production checkout lỗi khoảng 18% trong 5 phút, synthetic hai vị trí cùng thất bại. Trace cho thấy nhiều timeout tại lời gọi `payment-adapter`; nghi ngờ adapter mức trung bình, chưa rõ provider. Đã chuyển owner adapter, đề nghị kiểm tra pool kết nối và latency provider. Sẽ cập nhật theo nhịp incident.”

Người phát thông tin rộng hơn cho khách hàng hoặc các bên liên quan tuân theo vai trò truyền thông và tần suất do Incident Command quy định; không đưa giả thuyết kỹ thuật chưa kiểm chứng ra ngoài như nguyên nhân chính thức.

## 9. Sai lầm thường gặp và cách tránh

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Coi nhãn `service` của alert là root cause | Điều tra nhầm đội hoặc thành phần | Lần theo request và tìm bằng chứng bổ sung |
| Chỉ nhìn tỷ lệ lỗi mà không nhìn mẫu số | Đánh giá quá mức hoặc quá thấp | Ghi cả tỷ lệ, request count và cửa sổ thời gian |
| Coi “không thấy lỗi trên dashboard” là hệ thống khỏe | Bỏ sót lỗi monitoring hoặc góc nhìn người dùng | Đối chiếu freshness và synthetic/user reports |
| Đợi có RCA mới báo incident | Chậm huy động và khắc phục | Escalate dựa trên ảnh hưởng và rủi ro tạm tính |
| Gộp tất cả alert cùng thời gian | Che mất nhiều nguyên nhân độc lập | Kiểm tra quan hệ triệu chứng, topology và phạm vi |
| Chỉ ghi suy luận, không ghi link và timestamp | Đồng đội không tái hiện được | Lưu facts, evidence, hypothesis, next check |
| Không có owner sau khi acknowledge | Cảnh báo bị bỏ quên | Chỉ rõ người chịu trách nhiệm bước tiếp theo |
| Công bố “đã khôi phục” khi alert im lặng | Kết thúc sớm trong khi khách vẫn lỗi | Xác nhận khôi phục bằng SLI và hành trình thực tế |

## 10. Tình huống tự kiểm tra

**Tình huống A.** Dashboard cho thấy `api-gateway` 5xx tăng, nhưng cùng thời điểm ba service khác cũng timeout khi gọi `auth-service`. Service nào nên điều tra trước?  
**Gợi ý trả lời:** `auth-service` hoặc phụ thuộc chung của nó là ứng viên ưu tiên vì có nhiều nguồn cùng chỉ về một nhánh; gateway vẫn là nơi thấy triệu chứng. Kiểm tra tracing, error logs và sức khỏe của auth rồi cập nhật confidence.

**Tình huống B.** Tỷ lệ 5xx của một endpoint là 50%, nhưng chỉ có hai request trong 10 phút; synthetic ở hai điểm vẫn thành công. Có nên khẳng định đang xảy ra incident nghiêm trọng?  
**Gợi ý trả lời:** Chưa đủ dữ liệu. Kiểm tra lưu lượng thường lệ, thời gian lấy mẫu, loại request lỗi, ảnh hưởng thực tế và các tín hiệu độc lập; nếu endpoint nghiệp vụ quan trọng và gần như không có lưu lượng thì cần chủ động kiểm tra hơn, không tự kết luận an toàn.

**Tình huống C.** Hệ thống metrics ngừng cập nhật đúng lúc người dùng báo không đăng nhập được. Có nên đóng alert vì không còn series 5xx?  
**Gợi ý trả lời:** Không. Ghi rõ telemetry không đáng tin, xác minh từ logs, synthetic, thông tin người dùng và hệ thống đo độc lập; cân nhắc cả sự cố observability.

## 11. Checklist hoàn tất triage

- [ ] Đã có người nhận và hồ sơ/ticket liên kết với cảnh báo gốc.
- [ ] Đã ghi mốc thời gian, múi giờ, môi trường, vùng và triệu chứng.
- [ ] Đã kiểm tra độ mới và độ tin cậy của dữ liệu quan sát.
- [ ] Đã ghi phạm vi ảnh hưởng người dùng hoặc nêu rõ phần chưa biết.
- [ ] Đã gán mức ưu tiên/severity **tạm thời** theo quy trình của đội.
- [ ] Đã phân biệt service phát cảnh báo với service bị nghi ngờ.
- [ ] Đã có danh sách ứng viên, mức tin cậy, bằng chứng và kiểm tra tiếp theo.
- [ ] Đã có owner, quyết định escalation và lịch cập nhật.
- [ ] Đã chia sẻ liên kết metrics/logs/traces phù hợp quyền truy cập, không lộ dữ liệu nhạy cảm.

**Đầu ra quan trọng nhất của bước intake:** một bản ghi chung, có thể kiểm chứng và có chủ sở hữu, cho phép đội xử lý bắt đầu điều tra hoặc giảm thiểu mà không phải dựng lại bối cảnh từ đầu. Root cause và xác nhận phục hồi được xử lý tiếp ở các giai đoạn sau của quy trình quản lý sự cố.
