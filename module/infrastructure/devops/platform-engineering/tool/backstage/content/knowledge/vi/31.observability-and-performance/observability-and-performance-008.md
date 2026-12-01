# Phân biệt độ sẵn sàng portal với tình trạng của hệ thống được hiển thị

## 1. Mục tiêu bài học

Backstage là developer portal tập hợp Software Catalog, Software Templates, TechDocs và các tích hợp DevOps trong một trải nghiệm thống nhất. Khi portal mở được, người dùng có thể đăng nhập, tìm Component và xem trang tài liệu. Tuy nhiên, điều đó không chứng minh service được hiển thị đang khỏe mạnh, pipeline còn hoạt động hay deployment platform có thể nhận yêu cầu.

Ngược lại, một service có thể vẫn phục vụ người dùng bình thường trong khi Backstage hoặc một integration plugin đang lỗi. Nếu dashboard gộp mọi trạng thái thành một đèn xanh duy nhất, đội vận hành có thể hiểu sai tình hình và đưa ra quyết định không phù hợp.

Bài học này xây dựng cách quan sát riêng cho:

- Độ sẵn sàng của chính Backstage portal.
- Tình trạng của các integration mà portal gọi tới.
- Tình trạng runtime của service/API/resource được hiển thị trong Catalog.
- Độ mới và tính toàn vẹn của metadata Catalog.
- Trạng thái tác vụ Scaffolder và quá trình build/publish TechDocs.

Sau bài học, người học có thể:

- Phân biệt portal availability với target-system health.
- Xác định SLI/SLO riêng cho portal và từng hệ thống tích hợp.
- Thiết kế status contract có source, timestamp, freshness và trạng thái unknown.
- Kết hợp synthetic monitoring, real-user telemetry và tín hiệu từ hệ thống nguồn.
- Hiển thị trạng thái từng lớp mà không đánh đồng Catalog metadata với runtime telemetry.
- Thiết kế graceful degradation khi một integration không phản hồi.
- Thiết lập alert, dashboard và quy trình triage theo phạm vi ảnh hưởng.
- Thực hành tình huống portal xanh nhưng service đỏ, và service xanh nhưng portal không truy cập được.

## 2. Bốn câu hỏi khác nhau khi nhìn vào một developer portal

Khi người dùng mở trang payments-api trong Backstage, cần trả lời riêng:

1. **Portal có phục vụ được người dùng không?** Frontend, backend, authentication và API nội bộ có hoạt động không?
2. **Portal có lấy được dữ liệu tích hợp không?** Monitoring, CI/CD, SCM, cloud hoặc deployment API có phản hồi không?
3. **Hệ thống đích có khỏe không?** Payments API có phục vụ request, đáp ứng SLO và xử lý nghiệp vụ không?
4. **Thông tin hiển thị có còn mới không?** Catalog entity, ownership, TechDocs và trạng thái đồng bộ có được cập nhật gần đây không?

Đây là các mặt phẳng quan sát độc lập. Chúng có thể cùng xanh, cùng đỏ hoặc có trạng thái khác nhau.

| Mặt phẳng | Đối tượng đo | Ví dụ tín hiệu | Không thể suy ra |
| --- | --- | --- | --- |
| Portal availability | Backstage frontend/backend | Page load, API success, login, task API | Service đích khỏe |
| Integration health | Kết nối từ portal tới hệ thống ngoài | SCM API, CI API, monitoring query | Runtime service chắc chắn khỏe |
| Target-system health | Service/API/resource thực tế | SLI, error rate, latency, saturation | Backstage portal đang truy cập được |
| Data freshness | Metadata và trạng thái được đồng bộ | Catalog refresh age, last successful poll | Dữ liệu cũ vẫn đúng hiện tại |

Không lấy một phép kiểm tra duy nhất để đại diện cho cả bốn mặt phẳng.

## 3. Kiến trúc tín hiệu và nơi phát sinh trạng thái

Backstage chủ yếu là lớp trình bày và điều phối trải nghiệm. Nhiều trạng thái cần được lấy từ hệ thống sở hữu dữ liệu:

~~~mermaid
flowchart TD
    U[Developer] --> P[Backstage portal]
    P --> C[Catalog API]
    P --> S[Scaffolder API]
    P --> T[TechDocs]
    P --> I[Integration backend plugins]
    I --> SCM[Source control]
    I --> CI[CI/CD platform]
    I --> MON[Monitoring / APM]
    I --> CL[Cloud / Kubernetes APIs]
    SCM --> ST[Integration status]
    CI --> ST
    MON --> H[Target service health]
    CL --> H
    C --> F[Catalog metadata freshness]
    S --> Q[Task status]
    T --> D[Documentation build / freshness]
    ST --> V[Status aggregation and cache]
    H --> V
    F --> V
    Q --> V
    D --> V
    V --> UI[Portal status cards]
~~~

Một số tín hiệu là dữ liệu trực tiếp từ nguồn, một số là kết quả tính toán ở backend và một số là metadata do Catalog lưu. Khi hiển thị, phải nêu rõ nguồn và thời điểm đo để người dùng biết họ đang nhìn vào điều gì.

### 3.1. Portal không phải hệ thống nguồn của mọi trạng thái

Ví dụ:

- Git provider là nguồn cho repository availability và trạng thái branch.
- CI/CD platform là nguồn cho pipeline/job status.
- Monitoring/APM là nguồn cho error rate, latency và alert của service.
- Kubernetes/cloud control plane là nguồn cho workload/infrastructure conditions.
- Backstage Catalog là nguồn cho entity metadata và ownership relation.
- Scaffolder task API là nguồn cho trạng thái task tạo tài nguyên.
- TechDocs build pipeline/storage là nguồn cho trạng thái build và publish tài liệu.

Không ghi đè trạng thái runtime vào Catalog entity chỉ để tiện hiển thị. Catalog metadata thường thay đổi theo chu kỳ ingest; nó không phải kho time-series cho health telemetry.

## 4. Định nghĩa Portal Availability

Portal availability đo khả năng người dùng hoàn thành các hành trình cốt lõi qua Backstage.

### 4.1. Các hành trình cần theo dõi

| Journey | Điều kiện tối thiểu |
| --- | --- |
| Mở portal | Frontend tải được và route chính render |
| Đăng nhập | Identity provider và Backstage auth hoàn tất |
| Tìm service | Catalog API trả entity và UI hiển thị kết quả |
| Xem entity | Entity page và các phần thiết yếu tải được |
| Mở TechDocs | Tài liệu cần thiết được tải từ nơi publish |
| Khởi chạy template | Scaffolder nhận request và tạo task |
| Theo dõi task | Task detail và log truy cập được |

Không phải mọi journey đều có cùng mức quan trọng. Ví dụ, một card GitHub bị lỗi có thể không làm portal mất khả năng tìm service; nhưng login hoặc Catalog API hỏng có thể ảnh hưởng phần lớn người dùng.

### 4.2. SLI cho portal

Các SLI có thể gồm:

- Frontend successful page load ratio.
- Login success ratio.
- Catalog API success ratio và latency.
- Scaffolder task creation success ratio.
- Task detail/log retrieval success ratio.
- TechDocs page availability.
- Portal synthetic journey success.

Định nghĩa denominator rõ ràng. Loại trừ request chủ động bị hủy bởi người dùng, health probe nội bộ hoặc traffic test theo quy tắc đã công bố; không loại lỗi thật chỉ để làm đẹp SLI.

### 4.3. Ví dụ SLO

| SLI | SLO mẫu | Cửa sổ |
| --- | ---: | --- |
| Portal home availability | 99.9% | 30 ngày |
| Login success | 99.9% | 30 ngày |
| Catalog read API | 99.9% | 30 ngày |
| Scaffolder task create | 99.5% | 30 ngày |
| p95 entity page API latency | dưới 500 ms | 30 ngày |

Đây là mục tiêu giả lập cho bài học, không phải cam kết mặc định của Backstage. Hãy đặt SLO theo mức độ quan trọng và năng lực vận hành thực tế.

## 5. Định nghĩa Target-system Health

Target-system health mô tả tình trạng của service/API/resource mà portal đang hiển thị. Tín hiệu nên đến từ monitoring hoặc health endpoint của chính hệ thống đó.

### 5.1. Các lớp tín hiệu

| Lớp | Tín hiệu | Câu hỏi |
| --- | --- | --- |
| Availability | Successful request ratio, probe success | Người dùng có sử dụng được không? |
| Latency | p50/p95/p99 | Request có chậm hơn bình thường không? |
| Errors | 4xx/5xx, exception, timeout | Có lỗi vượt ngưỡng không? |
| Saturation | CPU, memory, connection pool, queue | Hệ thống có gần hết capacity không? |
| Dependency | Database, cache, downstream API | Dependency có ảnh hưởng tới nghiệp vụ không? |
| Business | Order success, payment completion, event lag | Nghiệp vụ có hoàn thành đúng không? |

Pod Running hoặc process alive không đủ chứng minh một service khỏe. Một ứng dụng có thể trả health endpoint 200 nhưng business endpoint lỗi, database chậm hoặc queue backlog tăng.

### 5.2. Trạng thái workload và trạng thái nghiệp vụ

Nên hiển thị riêng:

- Kubernetes workload condition.
- Service-level SLI/SLO.
- Business transaction health.

Ví dụ: Deployment có 5/5 replicas Available nhưng tỷ lệ payment success giảm mạnh. Portal nên hiển thị workload healthy và business degraded, kèm nguồn monitoring, thay vì gộp thành một nhãn xanh.

### 5.3. Ownership và health

Catalog owner giúp người dùng biết đội chịu trách nhiệm khi service có vấn đề. Owner không phải nguồn đo sức khỏe. Hãy nối status card với entity reference và owner relation, nhưng lấy trạng thái từ monitoring/health source đã xác định.

## 6. Integration Health: portal có lấy được dữ liệu không?

Integration health đo đường kết nối giữa Backstage và một hệ thống ngoài. Ví dụ:

- SCM API có thể truy cập và credential còn hiệu lực.
- CI/CD API có thể trả build status.
- Monitoring API có thể trả service metrics.
- Kubernetes/cloud API có thể trả workload status.
- Identity provider có thể xác thực người dùng.

Một integration có thể lỗi trong khi target system vẫn khỏe. Ví dụ Monitoring API bị timeout nhưng Payments API vẫn phục vụ bình thường.

### 6.1. Tách lỗi kết nối khỏi trạng thái hệ thống đích

| Integration query | Target-system signal | Cách hiển thị |
| --- | --- | --- |
| Thành công, target healthy | Healthy | Có dữ liệu mới, service healthy |
| Thành công, target unhealthy | Unhealthy | Service có vấn đề |
| Thất bại, lần đo trước còn mới | Unknown/last known | Không thể xác nhận hiện tại; hiển thị lần đo gần nhất |
| Thất bại, dữ liệu quá hạn | Stale/Unknown | Tín hiệu cũ, cần kiểm tra nguồn |
| Target không có monitor | Not configured | Chưa tích hợp health source |

Không chuyển lỗi query thành màu đỏ của service nếu không có bằng chứng target thực sự lỗi. Cũng không giữ màu xanh vô thời hạn từ lần đo thành công trước.

### 6.2. Credential và permission của integration

Backend plugin có thể sử dụng service credential để truy vấn hệ thống ngoài. Cần:

- Credential quyền read-only nếu chỉ đọc status.
- Secret lưu ở backend secret provider/configuration phù hợp.
- Không gửi token qua frontend hoặc lưu trong Catalog annotation.
- Phân biệt 401/403 của integration với 5xx của target.
- Ghi request ID và source status, nhưng không log token.
- Có timeout, retry giới hạn và circuit breaker.

## 7. Freshness của Catalog và trạng thái đồng bộ

Catalog lưu entity metadata như name, owner, lifecycle, relations, annotations và source location. Những dữ liệu này có thể được provider refresh hoặc ingest theo chu kỳ.

Một entity tồn tại trong Catalog nhưng metadata có thể đã cũ:

- Repository đổi owner nhưng Catalog chưa refresh.
- Component đã decommission nhưng entity vẫn còn.
- API contract đã đổi nhưng descriptor chưa cập nhật.
- Source location không còn truy cập được.
- Group membership thay đổi nhưng identity provider chưa đồng bộ.

### 7.1. Các chỉ số freshness

- Last successful refresh time.
- Age of last successful ingestion.
- Processing error count.
- Source revision hoặc commit SHA nếu provider cung cấp.
- Owner reference resolution status.
- Time since entity metadata changed.

Catalog refresh thành công chỉ xác nhận metadata đã được xử lý, không chứng minh runtime service khỏe.

### 7.2. Không dùng Catalog làm time-series database

Tránh ghi error rate, CPU, latency hoặc heartbeat vài giây một lần vào Catalog annotation. Điều này tạo write churn, làm nhiễu lịch sử entity và không phù hợp với truy vấn theo thời gian.

Giữ Catalog cho metadata bền vững và relation. Giữ health metrics trong monitoring system. Status card lấy dữ liệu từ monitoring qua backend integration và cache ngắn hạn.

## 8. Mô hình trạng thái thống nhất

Để tránh đèn xanh/đỏ gây hiểu nhầm, định nghĩa status enum và ý nghĩa nhất quán:

| Status | Ý nghĩa | Hiển thị gợi ý |
| --- | --- | --- |
| Healthy | Có tín hiệu mới và nằm trong guardrail | Xanh |
| Degraded | Có lỗi hoặc SLI suy giảm nhưng chưa mất hoàn toàn chức năng | Vàng |
| Unhealthy | Có bằng chứng hệ thống không đáp ứng chức năng quan trọng | Đỏ |
| Unknown | Không có đủ dữ liệu đáng tin cậy để kết luận | Xám |
| Stale | Dữ liệu đã quá TTL, không đại diện trạng thái hiện tại | Xám/vàng |
| Maintenance | Có maintenance window được xác nhận | Xanh dương |
| Not configured | Chưa có health integration cho đối tượng | Xám |

Unknown không đồng nghĩa healthy. Stale cũng không đồng nghĩa unhealthy. Maintenance cần source/owner và khoảng thời gian hợp lệ; không tự gán maintenance chỉ vì service không phản hồi.

### 8.1. Status contract

Một status record nên có tối thiểu:

| Field | Mục đích |
| --- | --- |
| entityRef | Entity Backstage được liên kết |
| system | Tên nguồn: Prometheus, Datadog, Git provider... |
| subject | Service/cluster/pipeline được đo |
| status | Enum trạng thái đã chuẩn hóa |
| observedAt | Thời điểm nguồn tạo quan sát |
| fetchedAt | Thời điểm portal lấy dữ liệu |
| expiresAt | Thời điểm status hết hạn |
| summary | Mô tả ngắn, không chứa secret |
| detailsUrl | Link tới nguồn chi tiết |
| signalType | workload, SLO, integration, catalog hoặc docs |

Luôn phân biệt observedAt và fetchedAt. Portal vừa lấy được một cache cũ không có nghĩa tín hiệu gốc vừa được cập nhật.

### 8.2. Không gộp nhiều mặt phẳng thành một điểm tổng

Nếu portal healthy, CI integration degraded và service healthy, hiển thị ba kết quả đó. Một điểm tổng có thể che mất vấn đề quan trọng hoặc làm người dùng hiểu nhầm service đã lỗi.

Nếu bắt buộc cần summary, hãy dùng quy tắc rõ ràng và hiển thị trạng thái chi tiết ngay cạnh summary. Không dùng trung bình số học giữa các trạng thái.

## 9. Thiết kế status aggregation

Một status aggregator nhận dữ liệu từ nhiều nguồn, chuẩn hóa và trả kết quả cho frontend. Nó cần:

- Map entity reference tới service identifier của monitoring.
- Xác thực quyền truy vấn.
- Gọi API nguồn qua backend.
- Chuẩn hóa trạng thái và timestamp.
- Áp dụng timeout/TTL.
- Cache kết quả để tránh gọi API mỗi lần render.
- Giữ trạng thái unknown khi không đủ bằng chứng.
- Trả source link để người dùng điều tra sâu.

### 9.1. Ví dụ TypeScript status model

~~~typescript
type HealthStatus =
  | 'healthy'
  | 'degraded'
  | 'unhealthy'
  | 'unknown'
  | 'stale'
  | 'maintenance'
  | 'not-configured';

type HealthSignal = {
  entityRef: string;
  signalType: 'portal' | 'integration' | 'workload' | 'slo' | 'catalog' | 'docs';
  system: string;
  subject: string;
  status: HealthStatus;
  observedAt?: string;
  fetchedAt: string;
  expiresAt?: string;
  summary: string;
  detailsUrl?: string;
};
~~~

### 9.2. Quy tắc freshness

~~~typescript
function applyFreshness(
  signal: HealthSignal,
  now: Date,
): HealthSignal {
  if (!signal.observedAt || !signal.expiresAt) {
    return {
      ...signal,
      status: 'unknown',
      summary: 'Nguồn không cung cấp timestamp/expiry đáng tin cậy',
    };
  }

  const expiresAt = new Date(signal.expiresAt);
  if (Number.isNaN(expiresAt.getTime()) || expiresAt <= now) {
    return {
      ...signal,
      status: 'stale',
      summary: 'Dữ liệu đã quá thời hạn hiệu lực',
    };
  }

  return signal;
}
~~~

TTL phải được chọn theo tần suất cập nhật của nguồn. Một pipeline status có thể cập nhật theo event; workload metrics có thể lấy theo cửa sổ vài phút; Catalog ingestion có thể theo chu kỳ dài hơn. Không dùng cùng một TTL cho mọi loại tín hiệu.

### 9.3. Timeout và circuit breaker

Không để một API ngoài chậm làm treo entity page:

1. Đặt deadline cho từng integration call.
2. Cache last known result cùng timestamp.
3. Khi nguồn lỗi, trả unknown/stale và source error riêng.
4. Dùng circuit breaker để giảm request tới dependency đang lỗi.
5. Retry có giới hạn và jitter; tránh retry đồng loạt từ mọi browser session.
6. Không chuyển cache cũ thành healthy vô thời hạn.

## 10. Health endpoint, readiness và liveness không thay thế SLO

Một service có thể có các endpoint:

- Liveness: process còn chạy và không bị deadlock.
- Readiness: instance có thể nhận traffic theo điều kiện phục vụ.
- Startup: quá trình khởi tạo đã hoàn tất.
- Business health: các luồng nghiệp vụ đại diện hoạt động.

Readiness thường được dùng để quyết định instance có nhận traffic hay không. Nó không nhất thiết đo toàn bộ dependency hoặc business SLO. Liveness nên tránh phụ thuộc vào hệ thống ngoài không thiết yếu; nếu database chập chờn làm liveness fail đồng loạt, Kubernetes có thể restart hàng loạt instance và làm sự cố nặng hơn.

### 10.1. Ví dụ Deployment probes

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: registry.example.test/payments-api:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
~~~

Đây là cấu hình minh họa. Hãy định nghĩa semantics cho từng endpoint theo cách ứng dụng thực sự hoạt động. Portal nên hiển thị workload condition từ Kubernetes và business SLI từ monitoring thành hai tín hiệu riêng.

## 11. Synthetic monitoring và real-user monitoring

### 11.1. Synthetic journey cho portal

Synthetic probe mô phỏng hành trình người dùng theo lịch:

1. Mở portal home.
2. Hoàn tất đăng nhập bằng test identity được cấp riêng.
3. Tìm một Component test.
4. Mở entity page.
5. Mở TechDocs.
6. Tạo một Scaffolder task an toàn hoặc dry-run.
7. Đọc task status.

Không để synthetic test tạo repository, deployment hoặc tài nguyên production thật. Dùng tenant, namespace, test account và cleanup policy riêng.

### 11.2. Synthetic check cho target service

Gọi business endpoint test hoặc transaction canary có kiểm soát để xác minh luồng quan trọng. Kết quả này thuộc target-system health, không phải portal availability.

### 11.3. Real-user monitoring

Thu thập:

- Page load và route transition.
- API latency và error.
- Browser JS error.
- Login failure.
- Scaffolder task journey completion.

Redact token, form input nhạy cảm và dữ liệu cá nhân không cần thiết. RUM phản ánh trải nghiệm thực nhưng có thể bị ảnh hưởng bởi thiết bị/mạng người dùng; kết hợp với synthetic và server-side telemetry.

## 12. Theo dõi các capability trong Backstage

| Capability | Portal/integration signal | Target/source signal |
| --- | --- | --- |
| Software Catalog | Catalog API success/latency | Provider refresh, entity processing errors |
| Software Templates | Template list/form load, task create API | Task execution success, action dependency |
| SCM plugin | Backend integration request success | SCM provider availability/repository status |
| CI/CD plugin | CI API latency/error | Pipeline/job status từ CI provider |
| Kubernetes plugin | Cluster API connection/status query | Cluster/node/workload conditions |
| TechDocs | Docs route/page availability | Build/publish status, source revision, freshness |
| Authentication | Login/session success | Identity provider availability |

Ví dụ, trang TechDocs tải được nội dung đã publish nhưng build pipeline hiện tại đang lỗi. Portal content availability có thể healthy trong khi documentation freshness degraded. Hiển thị hai tín hiệu riêng.

## 13. Graceful degradation khi integration lỗi

Một integration lỗi không nên làm toàn bộ Backstage portal ngừng hoạt động nếu capability đó không thiết yếu cho trang đang xem.

### 13.1. Hành vi nên có

- Hiển thị Catalog metadata đã cache nếu còn phù hợp và ghi rõ thời điểm.
- Giữ entity page và tài liệu đã publish hoạt động khi CI API không phản hồi.
- Hiển thị “không lấy được trạng thái CI” thay vì “pipeline thất bại” nếu query lỗi.
- Giữ link tới nguồn ngoài để người dùng có đường kiểm tra trực tiếp.
- Không chặn các hành trình độc lập chỉ vì một card phụ bị lỗi.
- Có timeout và giới hạn số lần gọi để tránh cascade.

### 13.2. Khi nào phải fail closed?

Nếu hành động tạo side effect hoặc truy cập tài nguyên nhạy cảm cần kiểm tra quyền/approval mà hệ thống policy không sẵn sàng, không được giả định người dùng có quyền. Có thể vẫn cho xem metadata công khai, nhưng phải chặn hành động nhạy cảm cho tới khi authorization được xác minh.

Graceful degradation không có nghĩa bỏ qua security gate.

## 14. Thiết kế dashboard nhiều mặt phẳng

Dashboard vận hành nên có các khu vực riêng:

### 14.1. Portal health

- Home/login synthetic success.
- Catalog/Scaffolder API success và latency.
- Frontend error rate.
- Backend availability, restarts và saturation.
- Error budget burn cho portal SLO.

### 14.2. Integration health

- SCM/CI/monitoring/cloud API availability.
- Request latency, 401/403/429/5xx.
- Credential expiry hoặc permission failure.
- Cache age và last successful fetch.

### 14.3. Target-system health

- Service SLI/SLO.
- Error rate, latency, saturation.
- Workload conditions.
- Dependency health và business KPI.
- Active alerts/maintenance windows.

### 14.4. Data freshness

- Catalog refresh age.
- Entity processing errors.
- Owner resolution.
- TechDocs last successful build/source revision.
- CI status last fetched timestamp.

Không cộng tất cả thành một availability percentage. Portal có SLO riêng; mỗi target service có SLO riêng; integration có operational objective riêng.

## 15. Alerting và ngưỡng cảnh báo

Alert nên phản ánh tác động và người chịu trách nhiệm:

| Alert | Điều kiện mẫu | Owner nhận |
| --- | --- | --- |
| Portal journey failure | Synthetic journey thất bại liên tiếp | Portal platform team |
| Catalog API degraded | Error ratio/latency vượt SLO | Backstage backend owner |
| Integration stale | Không có successful fetch quá TTL | Integration owner |
| Target service unhealthy | Service SLO burn hoặc business failure | Component owner |
| Catalog ingestion errors | Processing errors tăng hoặc refresh quá hạn | Catalog/platform owner |
| TechDocs stale | Build/publish lỗi hoặc source revision quá cũ | Documentation/entity owner |

Ngưỡng cần dựa trên baseline và SLO. Tránh alert mỗi lần một API ngoài trả 500 đơn lẻ; dùng rate, duration, impact và deduplication.

Alert của integration phải chỉ rõ query thất bại. Alert của target phải chỉ rõ service đang không đạt guardrail. Hai loại alert có runbook khác nhau.

## 16. Quy trình triage khi các trạng thái không đồng nhất

### Tình huống A — Portal xanh, service đỏ

1. Kiểm tra portal journey SLI.
2. Mở status card của target và xem source, observedAt, fetchedAt.
3. Đối chiếu monitoring/APM và business SLI.
4. Kiểm tra workload, dependency và active alerts.
5. Liên hệ Component owner qua Catalog ownership.
6. Không kết luận portal có lỗi nếu portal đang phục vụ đúng thông tin unhealthy.

### Tình huống B — Portal đỏ, service xanh

1. Xác minh synthetic portal journey và backend API.
2. Kiểm tra auth, Catalog, frontend/backend deployment.
3. Kiểm tra status của service từ monitoring độc lập.
4. Nếu target vẫn healthy, ghi nhận đây là portal incident.
5. Dùng monitoring trực tiếp/runbook của service trong thời gian portal phục hồi.

### Tình huống C — Integration đỏ, target unknown

1. Xác định API tích hợp nào lỗi và status code.
2. Kiểm tra credential, quota, DNS, TLS và network từ backend.
3. Xem last successful observation và TTL.
4. Hiển thị target là unknown/stale nếu không có tín hiệu mới.
5. Kiểm tra target qua nguồn monitoring độc lập nếu cần.

### Tình huống D — Catalog xanh nhưng owner hoặc metadata đã cũ

1. Kiểm tra source location và last successful refresh.
2. Xem provider/processor errors.
3. Đối chiếu source descriptor và identity provider.
4. Xác minh owner Group và relations.
5. Refresh theo quy trình Catalog và kiểm tra entity sau ingest.

## 17. Ví dụ status card cho entity page

Một card tốt trình bày status theo lớp:

~~~text
Payments API

Portal
  Healthy — Entity page loaded 180 ms ago

Integration: Monitoring
  Healthy — Last query 25 seconds ago

Runtime
  Degraded — 5xx ratio 2.8%, threshold 1%
  Observed at 10:32:15 UTC

Catalog metadata
  Healthy — Last refresh 7 minutes ago

TechDocs
  Available — Published revision 8f2c1ab
  Latest source revision is 12 minutes newer

Owner
  group:default/payments-team
  On-call: payments-primary
~~~

Trong ví dụ, portal hoạt động và lấy được monitoring data, nhưng service runtime đang degraded và TechDocs có thể chưa theo kịp source. Người dùng không phải suy luận từ một màu duy nhất.

### 17.1. Yêu cầu UX

- Hiển thị tên nguồn và timestamp.
- Phân biệt “không có dữ liệu” với “hệ thống lỗi”.
- Cho phép mở dashboard/alert gốc.
- Hiển thị owner và escalation route.
- Dùng cùng màu/label cho cùng status semantics.
- Không để stale data trông giống dữ liệu hiện tại.
- Hỗ trợ trạng thái loading, partial failure và permission denied.

## 18. Bảo mật và quyền truy cập health data

Health data có thể tiết lộ tên dependency, topology, cluster, alert, release hoặc lỗ hổng. Cần phân loại và bảo vệ:

- Frontend chỉ nhận dữ liệu mà người dùng được phép xem.
- Backend plugin giữ credential và thực hiện query.
- API integration dùng read-only scope nếu chỉ đọc.
- Không đưa secret hoặc raw error payload vào Catalog annotation.
- Details URL phải tôn trọng permission của hệ thống nguồn.
- Không để status endpoint công khai lộ topology nhạy cảm.
- Log phải redacted và có retention phù hợp.

Nếu người dùng không có quyền xem dashboard nguồn, portal có thể hiển thị summary được phép và ẩn link/details nhạy cảm. Không dùng lỗi 403 để kết luận target unhealthy.

## 19. Kiểm thử trạng thái và các tình huống lỗi

Kiểm thử cần xác minh không chỉ trạng thái bình thường mà cả trạng thái dữ liệu cũ và lỗi nguồn:

| Scenario | Portal | Integration | Target | Kết quả mong đợi |
| --- | --- | --- | --- | --- |
| Normal | Healthy | Healthy | Healthy | Hiển thị tín hiệu mới |
| Target degradation | Healthy | Healthy | Degraded | Portal vẫn dùng được, service cảnh báo |
| Monitoring API down | Healthy | Unhealthy | Unknown | Không giả định target unhealthy |
| Cached data expired | Healthy | Unhealthy | Stale/Unknown | Hiển thị timestamp cũ và nguồn lỗi |
| Portal backend down | Unhealthy | Unknown | Healthy | Service vẫn có thể hoạt động ngoài portal |
| Catalog refresh failed | Healthy | Catalog stale | Runtime healthy | Metadata freshness cảnh báo riêng |
| TechDocs build failed | Healthy | Docs pipeline failed | Runtime healthy | Nội dung đã publish có thể còn truy cập |
| Permission denied | Healthy | Forbidden | Unknown | Hiển thị thiếu quyền, không hiển thị đỏ giả |
| Maintenance declared | Healthy | Available | Maintenance | Hiển thị thời gian và nguồn xác nhận |

### 19.1. Test freshness

1. Gửi status với observedAt hiện tại và expiresAt trong tương lai.
2. Xác minh status được hiển thị.
3. Làm cho expiresAt đã qua.
4. Xác minh status chuyển stale.
5. Làm cho source timeout.
6. Xác minh portal vẫn render và nêu last known time.

### 19.2. Test partial failure

Tắt một integration sandbox. Xác minh Catalog entity page và TechDocs vẫn tải được nếu chúng không phụ thuộc integration đó. Kiểm tra các card khác không bị treo theo.

### 19.3. Test target health độc lập

Giữ Backstage và integration query hoạt động, mô phỏng target trả lỗi business. Xác minh status card phản ánh target degraded dù portal healthy.

## 20. Bài thực hành: xây dashboard phân biệt portal và target health

### Bối cảnh

Developer portal quản lý 20 service và hiển thị:

- Catalog ownership và lifecycle.
- CI pipeline status.
- Kubernetes workload.
- Monitoring SLO.
- TechDocs.

Một sự cố xảy ra: Backstage home vẫn tải được nhưng Monitoring API timeout. Một service thanh toán thực tế đang tăng error rate, trong khi status card vẫn hiển thị healthy từ cache cũ.

### Phần A — Thiết kế health contract

1. Định nghĩa status enum: healthy, degraded, unhealthy, unknown, stale, maintenance và not-configured.
2. Xác định signalType cho portal, integration, workload, SLO, Catalog và docs.
3. Định nghĩa observedAt, fetchedAt và expiresAt.
4. Xác định source of truth và details URL cho từng signal.
5. Chọn TTL theo tần suất cập nhật.

**Deliverable:** health contract và status dictionary.

### Phần B — Xác định SLI/SLO

1. Chọn 3 portal journeys quan trọng.
2. Xác định SLI cho Catalog API, login và Scaffolder task create.
3. Chọn một service làm target health.
4. Xác định business SLI, error rate và latency guardrail.
5. Viết SLO riêng cho portal và service.

**Deliverable:** SLI/SLO specification.

### Phần C — Tạo status aggregator

1. Viết adapter lấy status từ fake Monitoring API.
2. Chuẩn hóa response thành HealthSignal.
3. Thêm cache và timeout.
4. Áp dụng TTL và unknown/stale behavior.
5. Không để một dependency chậm làm treo toàn entity page.

**Deliverable:** adapter/aggregator và test cases.

### Phần D — Hiển thị trên Backstage

1. Tạo entity card hoặc plugin component.
2. Hiển thị portal, integration, runtime, Catalog và TechDocs riêng.
3. Hiển thị source và timestamp.
4. Liên kết status tới entity owner và monitoring dashboard.
5. Kiểm tra permission và graceful degradation.

**Deliverable:** UI mock hoặc implementation lab.

### Phần E — Diễn tập incident

1. Giữ portal healthy.
2. Cho monitoring adapter timeout.
3. Cho target service error rate vượt threshold.
4. Kiểm tra card chuyển unknown/stale và target status không bị giả định.
5. Khôi phục integration.
6. Xác minh status mới được cập nhật và timestamp thay đổi.

**Deliverable:** incident timeline, dashboard screenshot và recovery notes.

## 21. Mẫu runbook

### Portal availability degraded

1. Kiểm tra frontend synthetic, auth và Catalog/Scaffolder API.
2. Kiểm tra Backstage backend replicas, restart, CPU/memory và database/task storage.
3. Kiểm tra deployment revision và recent config/plugin changes.
4. Xác định phạm vi: toàn portal hay một route/plugin.
5. Khôi phục portal theo runbook backend/frontend.
6. Xác minh journey end-to-end.

### Integration health degraded

1. Xác định integration, endpoint và status code.
2. Kiểm tra credential, permission, DNS, TLS, proxy và quota.
3. Kiểm tra latency/error của API nguồn.
4. Giữ portal ở chế độ degraded/unknown phù hợp.
5. Dùng cache trong TTL cho read-only status và ghi rõ timestamp.
6. Không mở quyền hoặc bỏ qua auth để làm card xanh.

### Target-system health degraded

1. Mở monitoring source độc lập.
2. Kiểm tra SLI/SLO, workload và dependency.
3. Tra owner/on-call từ Catalog.
4. Thực hiện incident response của target service.
5. Xác minh business flow và SLO sau recovery.
6. Đối chiếu status card với source sau khi dữ liệu mới tới.

### Catalog/TechDocs freshness degraded

1. Kiểm tra source location và provider refresh.
2. Xem processing errors và source revision.
3. Kiểm tra TechDocs build/publish pipeline.
4. Xác minh entity owner và docs owner.
5. Refresh/build theo quy trình.
6. Xác nhận revision hiển thị khớp source.

## 22. Chỉ số đánh giá hiệu quả quan sát

| Chỉ số | Ý nghĩa |
| --- | --- |
| Portal journey success | Người dùng hoàn thành hành trình cốt lõi |
| Target status freshness | Tín hiệu runtime còn trong TTL |
| Unknown status ratio | Tỷ lệ đối tượng không có dữ liệu đáng tin cậy |
| Integration error rate | Độ ổn định của API tích hợp |
| Stale cache duration | Thời gian portal phải dùng dữ liệu cũ |
| Detection delay | Khoảng từ target degradation tới khi card/alert phản ánh |
| Misclassification rate | Tỷ lệ integration failure bị gán nhầm thành target failure hoặc ngược lại |
| Ownership resolution | Tỷ lệ alert/entity có owner liên hệ được |

Mục tiêu là giảm thời gian phát hiện và chẩn đoán, đồng thời giảm trạng thái sai. Không tối ưu bằng cách biến unknown thành healthy.

## 23. Tiêu chí đánh giá

| Tiêu chí | Điểm | Bằng chứng |
| --- | ---: | --- |
| Phân biệt portal, integration, target và freshness | 15 | Mô hình và sơ đồ |
| SLI/SLO riêng cho portal và target | 10 | SLO specification |
| Health contract có source và timestamp | 15 | Schema/status dictionary |
| Status aggregator có TTL/timeout/cache | 15 | Code hoặc pseudocode và tests |
| UI hiển thị partial failure đúng | 10 | Card/mock hoặc screenshot |
| Graceful degradation và security | 10 | Test permission/timeout |
| Alert/runbook và ownership | 10 | Runbook/alert mapping |
| Lab và incident verification | 15 | Timeline, evidence, recovery |
| **Tổng** | **100** | |

**Điều kiện không đạt:** dùng portal home 200 để kết luận mọi service healthy; dùng lỗi monitoring API để kết luận target service unhealthy; giữ status xanh sau khi TTL hết hạn; hoặc đưa secret của integration ra frontend.

## 24. Checklist vận hành

### Portal

- [ ] Có synthetic journey cho login, Catalog và Scaffolder.
- [ ] Có SLI/SLO riêng cho frontend và backend API.
- [ ] Có alert theo user impact và error budget.
- [ ] Có dashboard deployment revision, restart và saturation.

### Integration

- [ ] Mỗi integration có owner, source và credential scope rõ.
- [ ] API call có timeout, cache và retry giới hạn.
- [ ] Có phân biệt 401/403/429/5xx.
- [ ] Khi query lỗi, status target chuyển unknown/stale phù hợp.
- [ ] Secret không đi qua frontend hoặc log.

### Target system

- [ ] Runtime status lấy từ monitoring/health source đáng tin cậy.
- [ ] Workload, SLO và business health được phân biệt.
- [ ] Có observedAt, fetchedAt và expiresAt.
- [ ] Status card liên kết tới owner và dashboard gốc.
- [ ] Có trạng thái maintenance và not-configured.

### Catalog và tài liệu

- [ ] Catalog freshness được theo dõi riêng runtime health.
- [ ] Processing errors và owner resolution có dashboard.
- [ ] TechDocs availability khác TechDocs build freshness.
- [ ] Không lưu time-series telemetry vào Catalog annotations.

### Recovery

- [ ] Có runbook riêng cho portal, integration, target và Catalog/Docs.
- [ ] Có test partial failure và stale data.
- [ ] Có quy trình đối chiếu status sau recovery.
- [ ] Không đóng incident khi business SLI chưa phục hồi.

**Ghi nhớ:** Backstage có thể đang hoạt động trong khi service hiển thị bị lỗi; service có thể khỏe trong khi portal hoặc integration không truy cập được. Hãy đo từng mặt phẳng bằng nguồn phù hợp, gắn timestamp và TTL cho dữ liệu, hiển thị unknown khi thiếu bằng chứng, và giữ SLO của portal tách biệt với SLO của hệ thống đích.
