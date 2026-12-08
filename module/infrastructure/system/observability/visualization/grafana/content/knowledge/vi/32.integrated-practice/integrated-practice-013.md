# Đánh giá dashboard hoàn chỉnh theo câu hỏi vận hành ban đầu

> **Chương:** Thực hành tổng hợp  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố. Bài thực hành tổng hợp đánh giá một dashboard từ câu hỏi vận hành ban đầu tới khả năng hỗ trợ người dùng ra quyết định, điều tra và hành động.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

1. Chuyển một câu hỏi vận hành thành mục tiêu, quyết định, người dùng và tiêu chí nghiệm thu có thể kiểm chứng.
2. Đánh giá dashboard có trả lời đúng câu hỏi ban đầu hay chỉ hiển thị nhiều biểu đồ.
3. Kiểm tra coverage của metrics, logs, traces, annotations và các tín hiệu trạng thái.
4. Xác minh query scope, units, aggregations, thresholds, time range, freshness và No data semantics.
5. Kiểm tra variables, repeated panels, transformations, data links, Explore và correlation workflow.
6. Thực hiện các hành trình người dùng theo tình huống bình thường, cảnh báo, incident và thiếu telemetry.
7. Đánh giá tính dễ đọc, thứ tự thông tin, accessibility và khả năng thao tác của dashboard.
8. Đo tốc độ tải, query latency, số series/points, backend cost và tác động khi nhiều người xem.
9. Kiểm tra Viewer/Editor permissions, tenant boundaries, privacy và provisioning ownership.
10. Thu thập evidence để chứng minh kết quả, ghi rõ assumptions và giới hạn.
11. Chấm điểm theo rubric có trọng số, phân loại blocker và ưu tiên remediation.
12. Kiểm thử lại sau sửa đổi và đưa ra quyết định accept, conditional accept hoặc reject.
13. Bàn giao dashboard cùng runbook, owner, revision, datasource contract và quy trình bảo trì.

**Câu hỏi trọng tâm:** “Dashboard này có giúp đúng người dùng trả lời đúng câu hỏi vận hành, đủ nhanh, đủ chính xác và có thể hành động dựa trên bằng chứng hay không?”

## 2. Bắt đầu từ câu hỏi vận hành, không bắt đầu từ danh sách panels

Một dashboard chỉ có giá trị khi nó hỗ trợ một quyết định cụ thể. Trước khi đánh giá, viết lại câu hỏi ban đầu thành một câu rõ ràng, có chủ thể, phạm vi và hành động.

Ví dụ câu hỏi còn mơ hồ:

- Hệ thống có khỏe không?
- Checkout có vấn đề gì không?
- Dashboard có đủ metrics không?

Ví dụ câu hỏi có thể kiểm chứng:

- Khi error ratio của checkout ở production vượt ngưỡng trong một khoảng thời gian, on-call có thể xác định service/region bị ảnh hưởng, đánh giá mức độ qua request rate và p95 latency, rồi mở log và trace của một request lỗi trong vòng vài phút hay không?
- Khi không có dữ liệu metrics, người trực có phân biệt được traffic bằng 0, scrape failure, query error và stale telemetry hay không?
- Khi deployment vừa diễn ra, dashboard có cho phép so sánh trạng thái trước/sau release và nhận diện dependency gây chậm hay không?

### 2.1. Câu hỏi vận hành phải chứa đủ ngữ cảnh

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Người dùng | Ai sử dụng? | On-call engineer |
| Đối tượng | Theo dõi thành phần nào? | Checkout service |
| Môi trường | Scope nào? | Production |
| Tình huống | Khi nào cần mở dashboard? | Error ratio tăng |
| Quyết định | Người dùng cần quyết định gì? | Khoanh vùng service/dependency |
| Hành động | Sau khi biết, làm gì? | Mở logs/traces, rollback hoặc chuyển incident |
| Thời gian | Cần phản hồi trong bao lâu? | Overview hữu ích trong vài giây |
| Độ tin cậy | Dữ liệu cần mới đến mức nào? | Trong giới hạn scrape/ingest SLO |

### 2.2. Một dashboard có thể có nhiều câu hỏi

Nếu dashboard phục vụ nhiều personas hoặc mục tiêu khác nhau, tách câu hỏi chính và câu hỏi phụ. Không để một dashboard cố trả lời mọi việc bằng cách thêm vô hạn panels.

### 2.3. Xác định điều dashboard không thể kết luận

Dashboard có thể chỉ ra correlation, nhưng không tự chứng minh causal root cause. Một error spike trùng deployment là bằng chứng tương quan; cần logs, traces, change events và kiểm tra bổ sung trước khi kết luận.

## 3. Viết decision contract

Decision contract mô tả điều kiện để dashboard hỗ trợ một quyết định. Đây là đầu vào của rubric và test cases.

Ví dụ:

| Trường | Contract mẫu |
|---|---|
| Operational question | Checkout production có đang gây lỗi cho khách hàng? |
| Persona | On-call / service owner |
| Trigger | Error ratio tăng hoặc p95 vượt SLO |
| Scope | Environment, service, region, time range |
| Primary signals | RPS, error ratio, p95, freshness |
| Drill-down | Service → logs → trace |
| Action | Xác định dependency/operation và điều phối xử lý |
| Freshness | Theo ingest/scrape SLO của hệ thống |
| Response target | Dashboard overview usable dưới budget nội bộ |
| Evidence | Query results, log record, trace ID/span, timestamps |

### 3.1. Acceptance criteria phải quan sát được

Không viết “dashboard dễ dùng”. Viết:

- On-call xác định được service có error ratio cao nhất trong scenario đã chuẩn bị.
- Link mở đúng dashboard đích, giữ environment/service/time range.
- Log record có trace ID khớp trace detail.
- Viewer mở được nguồn dữ liệu đúng scope.
- Panel stale/no data hiển thị trạng thái khác zero.
- p95 và error ratio được tính đúng semantics.

### 3.2. Đặt ngưỡng theo tổ chức

Response-time budgets, freshness SLO, tolerance và error thresholds phải được team/service owner xác định từ nhu cầu thật. Các con số minh họa trong bài không phải default Grafana hoặc SLO áp dụng chung.

## 4. Mô hình đánh giá toàn diện

~~~mermaid
flowchart TD
    A["Operational question"] --> B["Decision contract"]
    B --> C["Coverage and data correctness"]
    C --> D["User journey and actionability"]
    D --> E["Performance and freshness"]
    E --> F["Security and ownership"]
    F --> G["Evidence and scoring"]
    G --> H{"Critical gates pass?"}
    H -->|Yes| I["Accept / conditional accept"]
    H -->|No| J["Reject / remediate"]
    J --> K["Retest"]
    K --> G
~~~

Đánh giá theo sáu nhóm:

1. Relevance: dashboard có trả lời đúng câu hỏi?
2. Correctness: dữ liệu và cách diễn giải có đúng?
3. Usability: người dùng có tìm và thao tác được?
4. Investigation: drill-down/correlation có hoạt động?
5. Operations: performance, freshness, reliability có đạt?
6. Governance: permissions, privacy, ownership và provisioning có rõ?

## 5. Inventory trước khi chấm điểm

Lập inventory thực tế, không đoán từ title.

### 5.1. Dashboard metadata

| Trường | Ghi nhận |
|---|---|
| Dashboard UID | |
| Title | |
| Folder/organization | |
| Revision/source commit | |
| Owner/team | |
| Grafana version | |
| Provisioning source | |
| Last reviewed | |
| Primary operational question | |
| Tier/criticality | |

### 5.2. Panel inventory

| ID | Panel | Question | Datasource | Query targets | Unit | Critical? |
|---|---|---|---|---:|---|---|
| 1 | Request rate | Traffic thay đổi? | Prometheus | | req/s | Yes |
| 2 | Error ratio | Request lỗi bao nhiêu? | Prometheus | | % | Yes |
| 3 | p95 latency | Request chậm? | Prometheus | | s/ms | Yes |
| 4 | Service health | Service nào bất thường? | Prometheus | | state | Yes |
| 5 | Error logs | Lỗi cụ thể? | Loki | | logs | Yes |
| 6 | Trace detail link | Request đi qua đâu? | Tempo | | trace | Yes |

### 5.3. Dependency inventory

Ghi:

- Datasource UIDs và types;
- Plugin IDs/versions;
- Variables và refresh modes;
- Repeated panels/rows;
- Transformations;
- Library panel references;
- Data links/dashboard links;
- Annotations;
- Alert rules liên quan;
- Folder/datasource permissions;
- Provisioning/IaC source.

### 5.4. Không đánh giá panel chỉ bằng số lượng

Một dashboard có 6 panels đúng câu hỏi có thể tốt hơn dashboard có 30 panels không có thứ tự. Chấm coverage và decision value, không chấm độ dài.

## 6. Ma trận câu hỏi → tín hiệu → panel → hành động

Đây là tài liệu quan trọng nhất của bài đánh giá.

| Câu hỏi | Tín hiệu | Panel/Workflow | Hành động được hỗ trợ | Bằng chứng |
|---|---|---|---|---|
| Traffic có giảm? | Request rate | RPS trend | Xác định outage/traffic shift | Query + time range |
| Lỗi có tăng? | 5xx ratio/count | Error panel | Chọn service cần điều tra | Numerator/denominator |
| Độ trễ có tăng? | Histogram p95/p99 | Latency panel | Xác định mức ảnh hưởng | Query semantics |
| Service nào bị ảnh hưởng? | Service/region labels | Table/top list | Chọn drill-down | Rows/labels |
| Lỗi cụ thể là gì? | Structured logs | Loki/Explore | Xác định exception/message | Log record |
| Request đi qua đâu? | Distributed trace | Tempo | Xác định span/dependency | Trace ID/span |
| Lỗi có liên quan deploy? | Annotations/change events | Timeline | So sánh trước/sau | Deploy timestamp |
| Dữ liệu còn mới? | Scrape/ingest health | Freshness panel | Phân biệt stale/no data | Last sample/ingest |
| Có thể hành động? | Runbook/links | Data links | Mở đúng bước tiếp theo | Resolved destination |

### 6.1. Coverage gaps

Mỗi câu hỏi bắt buộc phải có:

- Một tín hiệu đáng tin;
- Một cách hiển thị phù hợp;
- Một hành động tiếp theo;
- Evidence để xác minh.

Nếu một mắt xích thiếu, ghi gap. Không bù gap bằng panel không liên quan.

### 6.2. Câu hỏi chưa được hỗ trợ

Ghi rõ dashboard không trả lời được điều gì. Ví dụ dashboard tổng quan có thể xác định payment đang chậm nhưng không cho biết database query nào gây ra chậm; cần trace/log hoặc công cụ khác.

## 7. Đánh giá metric correctness

### 7.1. Request rate

Xác minh metric là counter, reset handling và aggregation. Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Không dùng phép tính cho counter như thể gauge.

### 7.2. Error ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Kiểm tra numerator/denominator có cùng scope, request population và time window. Nếu metric labels khác, sửa theo schema thực.

### 7.3. p95 latency

Classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

Giữ le khi tổng hợp bucket. Không lấy trung bình các p95 từng pod để tạo p95 toàn service.

### 7.4. Units và precision

Xác minh seconds/milliseconds, ratio/percent, bytes/MB/MiB, decimals và thresholds. Đối chiếu raw query result với formatted panel value.

### 7.5. No data, zero và stale

Đánh giá panel có phân biệt:

- Giá trị đo được bằng zero;
- Không có traffic;
- Không có samples;
- Scrape/ingest failure;
- Query error;
- Stale cached data.

No data không mặc định là Healthy.

### 7.6. Freshness

Ghi scrape interval, ingest delay, last sample timestamp và freshness target. Nếu panel chỉ hiển thị giá trị nhưng không có dấu hiệu stale, người trực có thể tin dữ liệu cũ.

### 7.7. Cardinality và aggregation

Kiểm tra labels có cần thiết cho quyết định không. Không đưa request_id/trace_id/user_id vào metric labels thông thường. Tổng hợp phải giữ dimensions cần phân tích.

## 8. Đánh giá log và trace coverage

### 8.1. Logs

Kiểm tra:

- Timestamp;
- Service/environment/region;
- Level/status;
- Message;
- Trace ID/span ID;
- Parsing/structured fields;
- Redaction/PII;
- Retention;
- Query filters và limits.

Ví dụ LogQL:

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Chỉ dùng labels/fields tồn tại trong log schema thật.

### 8.2. Traces

Kiểm tra:

- Trace propagation;
- Service/resource attributes;
- Parent-child spans;
- Error status/events;
- Duration;
- Sampling;
- Retention;
- Tenant scope.

Ví dụ TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Cú pháp/attribute support phụ thuộc Tempo/TraceQL version.

### 8.3. Correlation

Trace ID trong log phải mở đúng trace; service/environment/time context phải khớp. Nếu dùng exemplars, kiểm tra exemplar label mapping và trace availability.

### 8.4. Không giả định mọi request đều có trace

Sampling, export failure và retention có thể khiến trace không tồn tại. Dashboard phải thể hiện giới hạn đó, có fallback search và không tạo liên kết giả.

## 9. Đánh giá UX và khả năng đọc

### 9.1. Hierarchy

Màn hình đầu tiên nên cho người dùng biết:

1. Hệ thống đang ở trạng thái nào?
2. Điều gì bất thường?
3. Phạm vi ảnh hưởng ở đâu?
4. Bước tiếp theo là gì?

### 9.2. Panel titles

Tên panel cần nói rõ metric, scope và đơn vị. “Latency” quá chung; “Checkout request latency p95 (seconds)” rõ hơn.

### 9.3. Legends và axes

Kiểm tra series labels có phân biệt service/region đúng không; trục có unit và scale rõ không; legend có bị quá dài hoặc che biểu đồ không.

### 9.4. Thresholds và colors

Màu sắc phải có ý nghĩa nhất quán, kèm text/state. Không chỉ dùng màu đỏ/xanh để truyền trạng thái.

### 9.5. Table usability

Kiểm tra sort, column order, truncation, links, pagination và khả năng đọc khi nhiều rows. Không hiển thị hàng nghìn records nếu người dùng chỉ cần Top N.

### 9.6. Time controls

Time range và timezone phải dễ thấy. Người dùng cần nhận ra đang xem Last 15m, Last 24h hay absolute incident window.

### 9.7. Variables

Default values hợp lý, labels dễ hiểu, dependencies không gây empty options. All không được mở rộng query ngoài dự kiến.

### 9.8. Responsive và accessibility

Kiểm tra viewport mục tiêu, contrast, text, keyboard navigation và thông tin không phụ thuộc màu sắc. Nếu mobile không nằm trong scope, ghi rõ.

## 10. Đánh giá user journey

Một dashboard hoàn chỉnh phải hỗ trợ hành trình liên tục, không chỉ các panel riêng lẻ.

~~~mermaid
flowchart TD
    A["Open overview"] --> B["Check freshness and SLO"]
    B --> C["Identify affected service"]
    C --> D["Set incident time window"]
    D --> E["Open service detail"]
    E --> F["Inspect logs"]
    F --> G["Open matching trace"]
    G --> H["Inspect failing span"]
    H --> I["Record evidence and action"]
~~~

### 10.1. Đếm thao tác

Ghi số clicks, số lần nhập lại service/time, số lần chuyển tab và thời gian tới evidence. Giảm thao tác thủ công bằng links có context, nhưng không bỏ bước xác minh.

### 10.2. Không làm mất context

Khi chuyển dashboard hoặc datasource, kiểm tra:

- Environment;
- Service;
- Region/cluster;
- From/to;
- Trace ID;
- Tenant/organization.

### 10.3. Link phải có đích hợp lệ

Kiểm tra UID, folder, datasource UID, URL encoding và permission. Một link đẹp nhưng mở No data hoặc sai tenant là FAIL.

### 10.4. Workflow fallback

Nếu exemplar không có, người dùng có thể tìm logs theo service/time. Nếu trace bị sampling, dashboard phải báo trace unavailable và vẫn giữ log evidence.

## 11. Scenario testing

Chuẩn bị các scenario có expected outcomes trước khi mở dashboard.

| Scenario | Tình huống | Expected dashboard behavior |
|---|---|---|
| S-01 | Bình thường | RPS/error/latency trong baseline |
| S-02 | 5xx tăng ở checkout | Service nổi bật, error ratio đúng |
| S-03 | Payment dependency chậm | p95/dependency signal tăng |
| S-04 | Traffic bằng zero | Không nhầm với No data |
| S-05 | Prometheus scrape fail | Freshness/target health cảnh báo |
| S-06 | Loki logs thiếu trace ID | Correlation gap được nhận diện |
| S-07 | Trace bị sampling | Trace unavailable có giải thích |
| S-08 | Deployment vừa diễn ra | Annotation đúng thời điểm |
| S-09 | Viewer thiếu datasource permission | Access denied rõ ràng |
| S-10 | All variable quá rộng | Query/repeat load được kiểm soát |
| S-11 | Time range quá hẹp | Thiếu samples được giải thích |
| S-12 | Query timeout | Error state rõ, không hiển thị số cũ như current |

### 11.1. Scenario phải có dữ liệu xác minh

Mỗi scenario cần:

- Input/fixture hoặc sự kiện đã biết;
- Time range;
- Expected values/state;
- Expected links;
- Expected permissions;
- Pass/fail criteria.

### 11.2. Không dùng production để cố tình tạo lỗi

Dùng lab/staging hoặc replay fixture có kiểm soát. Không tạo outage, tăng traffic hay phát tán dữ liệu nhạy cảm chỉ để test dashboard.

## 12. Đánh giá Explore và drill-down

### 12.1. Explore là công cụ điều tra

Kiểm tra người dùng có thể mở datasource, giữ query/time context và tiếp tục truy vấn ad hoc. Dashboard không cần nhúng toàn bộ log lines/traces nếu Explore là bước tiếp theo được thiết kế rõ.

### 12.2. Query context

Khi chuyển sang Explore, xác minh datasource UID, query, time range và variables có được giữ như mong đợi hay không.

### 12.3. Query scope

Logs/traces phải được giới hạn theo service/environment/time/tenant. Không mở search toàn bộ 24 giờ hoặc toàn tenant nếu không cần.

### 12.4. Data links

Kiểm tra placeholders, URL encoding, field names và behavior với null/empty values. Không truyền credentials/PII qua URL.

### 12.5. Evidence capture

Người trực cần có cách ghi trace ID, log timestamp, span status, query và time range để người khác tái hiện.

## 13. Đánh giá performance và tải

### 13.1. Các lớp đo

| Lớp | Số đo |
|---|---|
| Browser | Time to usable, render duration, memory |
| Grafana | Dashboard/API/query orchestration latency |
| Datasource | Request duration, errors, queue |
| Backend | Query duration, CPU, memory, samples/bytes |
| Data volume | Series, points, rows, logs, spans |
| User workload | Sessions, refresh interval, concurrency |

### 13.2. Baseline

Ghi Grafana/plugin/backend versions, absolute time range, variables, viewport, user role, cache state và sessions.

### 13.3. p50/p95

Đo nhiều lần và báo p50/p95. Một lần mở dashboard nhanh không chứng minh performance ổn định.

### 13.4. Refresh load

Nếu N là logical query executions mỗi tick, T là refresh seconds và U là sessions:

\[
Q_{\text{minute}}\approx U\times N\times\frac{60}{T}
\]

Đây là ước lượng logic, không phải số HTTP requests hay CPU. Phải đo backend work riêng.

### 13.5. Resolution và cardinality

Kiểm tra Max data points, query step, rate window, series count, transformations và repeated content. Không tăng step tới mức làm mất incident spikes chỉ để dashboard nhanh hơn.

### 13.6. Performance budget

Budget do team đặt theo SLO và hạ tầng. Ví dụ lab có thể đặt target first useful overview dưới 3 giây, nhưng phải đánh dấu là target thực hành, không phải cam kết của Grafana.

## 14. Đánh giá permissions, privacy và governance

### 14.1. Persona tests

Test ít nhất các personas thực tế:

- Viewer/on-call;
- Editor/service owner;
- Admin/platform operator;
- Service account/provisioning identity.

### 14.2. Datasource permissions

Một Viewer có thể mở dashboard nhưng không query được datasource. Kiểm tra datasource access và tenant scope theo role.

### 14.3. Variables không phải security control

Hidden variables, dashboard filters và links không thay thế backend authorization.

### 14.4. Privacy

Kiểm tra logs/traces/labels không lộ:

- Access tokens;
- Passwords;
- Payment data;
- User PII;
- Internal hostnames/URLs ngoài scope;
- Tenant identifiers không được phép.

### 14.5. Export

Raw CSV có thể chứa fields không thấy trên panel. Test download permissions và privacy riêng.

### 14.6. Ownership

Ghi owner, reviewer, escalation contact, source revision, provisioning path và lịch review. Dashboard không có owner sẽ nhanh chóng stale.

## 15. Đánh giá annotations, links và actionability

### 15.1. Annotations

Deployment/incident markers cần đúng timestamp, environment và scope. Marker sai giờ có thể dẫn điều tra sai nguyên nhân.

### 15.2. Runbook links

Link phải mở đúng runbook và phù hợp service. Kiểm tra người dùng mục tiêu có quyền.

### 15.3. Actionability

Dashboard nên nói người trực cần làm gì tiếp theo qua panel descriptions, links hoặc runbook. Tránh chỉ hiển thị một trạng thái đỏ mà không có hướng điều tra.

### 15.4. Correlation không phải causal proof

Một deployment cùng thời điểm với error spike là manh mối. Cần so logs/traces, dependency metrics và thay đổi liên quan trước khi kết luận.

## 16. Rubric chấm điểm

Dùng thang 0–4 cho mỗi nhóm. Điểm cuối có trọng số.

| Điểm | Mức | Mô tả |
|---:|---|---|
| 0 | Absent | Không có hoặc không hoạt động |
| 1 | Weak | Có nhưng sai/khó dùng, thiếu bằng chứng |
| 2 | Partial | Hoạt động một phần, còn gap đáng kể |
| 3 | Meets | Đạt yêu cầu với evidence |
| 4 | Strong | Đạt tốt, có kiểm thử biên và vận hành rõ |

### 16.1. Trọng số

| Nhóm | Trọng số |
|---|---:|
| Relevance/decision coverage | 20% |
| Data correctness/freshness | 25% |
| UX/user journey | 15% |
| Investigation/correlation | 15% |
| Performance/reliability | 15% |
| Security/governance | 10% |
| **Tổng** | **100%** |

### 16.2. Công thức

Với điểm nhóm từ 0 đến 4:

\[
Score=\sum_i Weight_i\times\frac{Rating_i}{4}
\]

Kết quả nằm trong thang 0–100.

### 16.3. Ví dụ tính điểm

| Nhóm | Trọng số | Rating | Điểm quy đổi |
|---|---:|---:|---:|
| Relevance | 20 | 4 | 20 |
| Correctness | 25 | 3 | 18.75 |
| UX | 15 | 3 | 11.25 |
| Investigation | 15 | 2 | 7.5 |
| Performance | 15 | 3 | 11.25 |
| Security | 10 | 4 | 10 |
| **Tổng** | **100** | | **78.75/100** |

### 16.4. Ngưỡng đề xuất cho bài lab

- 90–100: Strong acceptance;
- 80–89.99: Accept;
- 70–79.99: Conditional accept, có remediation owner/deadline;
- Dưới 70: Reject, cần sửa và test lại.

Ngưỡng này là rubric của bài thực hành, không phải tiêu chuẩn Grafana hoặc chính sách bắt buộc của tổ chức.

### 16.5. Critical gates

Điểm tổng cao không được bù cho lỗi nghiêm trọng. Các gate sau phải PASS:

- Query/metric semantics sai ở panel trọng yếu;
- Viewer không truy cập được workflow on-call;
- Tenant isolation hoặc data privacy bị vi phạm;
- Link điều tra mở sai dữ liệu/tenant;
- No data/stale bị hiển thị như Healthy;
- Dashboard Tier 0 vượt performance budget gây không sử dụng được;
- Không có owner hoặc source of truth cho dashboard production.

Nếu một critical gate FAIL, quyết định cuối là Reject hoặc Blocked cho tới khi xử lý.

## 17. Phân loại findings và ưu tiên remediation

| Severity | Ý nghĩa | Ví dụ | Xử lý |
|---|---|---|---|
| Critical | Quyết định sai hoặc lộ dữ liệu/không dùng được | Error ratio sai, cross-tenant leak | Block release |
| High | Hỏng workflow quan trọng | Trace link/Viewer access lỗi | Sửa trước acceptance |
| Medium | Giảm usability/performance | Legend khó đọc, query chậm hơn budget | Có owner/deadline |
| Low | Cải thiện nhỏ | Title/description chưa rõ | Backlog |

### 17.1. Finding phải có cấu trúc

Ghi:

- ID;
- Severity;
- Scenario;
- Expected;
- Actual;
- Evidence;
- Impact;
- Root cause hoặc hypothesis;
- Owner;
- Remediation;
- Due date;
- Retest result.

### 17.2. Không chỉ ghi “panel sai”

Ghi panel UID/ID, datasource UID, query/refId, time range, variable selection và expected/actual values. Điều này giúp tái hiện.

## 18. Evidence pack

Một evaluation có thể được review lại phải lưu evidence đủ.

| Artifact | Nội dung |
|---|---|
| Dashboard source | UID/revision/JSON export |
| Environment | Grafana/plugin/backend versions |
| Decision contract | Câu hỏi/persona/action/SLO |
| Panel inventory | Panels, targets, units, datasources |
| Query evidence | Query Inspector requests/results |
| Data evidence | Golden values, timestamps, labels |
| Scenario results | Input/expected/actual |
| UX evidence | Screenshots/interaction notes |
| Performance | p50/p95, points, series, resource |
| Security | Role tests, permission matrix |
| Findings | Severity/owner/remediation |
| Approval | Reviewer/decision/date |

### 18.1. Redact evidence

Loại bỏ secrets, tokens, PII và headers nhạy cảm. Giữ bản raw evidence trong nơi có access control nếu policy cho phép.

### 18.2. Reproducibility

Ghi absolute time range, timezone, variable values, user role, cache state và source revision. Nếu thiếu các điều kiện này, người khác có thể không tái hiện kết quả.

## 19. Capstone walkthrough: checkout reliability dashboard

### 19.1. Câu hỏi ban đầu

“Khi checkout production có error ratio tăng, on-call có xác định service/region bị ảnh hưởng, biết mức độ qua RPS/p95 và mở được log/trace của request lỗi không?”

### 19.2. Contract

- Persona: on-call engineer;
- Trigger: error ratio vượt ngưỡng do service owner đặt;
- Signals: RPS, 5xx ratio, p95, freshness;
- Drill-down: service → Loki log → Tempo trace;
- Context: environment, service, region, time range, tenant;
- Action: xác định dependency/operation và mở incident/runbook;
- Evidence: query, log timestamp, trace ID, failing span.

### 19.3. Scenario baseline

Traffic ổn định, error ratio thấp, p95 trong SLO. Dashboard phải hiển thị dữ liệu có freshness hợp lý và không báo lỗi.

### 19.4. Scenario incident

Tạo lỗi payment timeout trong lab. Kỳ vọng:

1. Error ratio checkout tăng;
2. p95 tăng;
3. Service detail khoanh vùng checkout/payment;
4. Logs có error message và trace ID;
5. Tempo mở trace cùng ID;
6. Payment span có error/duration phù hợp;
7. Viewer có quyền xem đúng dữ liệu.

### 19.5. Scenario missing telemetry

Dừng scrape target hoặc làm log pipeline thiếu trace_id trong lab. Dashboard phải thể hiện stale/no data hoặc correlation gap, không tạo kết luận Healthy.

### 19.6. Scenario access control

Dùng Viewer không có quyền một datasource/tenant. Kỳ vọng access denied rõ, không fallback sang datasource rộng hơn hoặc lộ dữ liệu.

### 19.7. Kết luận

Chỉ accept nếu các critical gates PASS, score đạt ngưỡng đã chọn và findings còn lại có owner/deadline được chấp thuận.

## 20. Quy trình evaluation từng bước

1. Chốt operational question và decision contract.
2. Chốt personas và tier của dashboard.
3. Export source/revision và ghi environment versions.
4. Lập panel/datasource/variable/dependency inventory.
5. Mapping câu hỏi sang signals, panels, links và actions.
6. Kiểm tra query semantics, units, aggregation và freshness.
7. Kiểm tra logs/traces/correlation.
8. Thực hiện user journeys bằng Viewer.
9. Chạy scenario baseline và incident.
10. Chạy negative cases: no data, stale, timeout, missing trace, denied access.
11. Đo performance ở cùng điều kiện.
12. Test privacy, RBAC và tenant isolation.
13. Thu evidence pack.
14. Chấm rubric và critical gates.
15. Ghi findings, owners và remediation.
16. Sửa dashboard và chạy lại affected tests.
17. Reviewer đưa ra accept/conditional/reject.
18. Bàn giao owner, runbook và review date.

## 21. Lab: đánh giá một dashboard hoàn chỉnh

### 21.1. Điều kiện

- Grafana lab/staging;
- Dashboard checkout hoặc service tương đương;
- Prometheus datasource;
- Loki/Tempo nếu có;
- Viewer và Editor accounts;
- Query Inspector;
- Một incident fixture hoặc known time window;
- Quyền export dashboard/evidence.

Nếu không có một datasource, đánh giá phần còn lại và ghi BLOCKED/NOT APPLICABLE đúng lý do. Không tạo kết quả giả.

### 21.2. Bước A — Viết câu hỏi

Viết một câu hỏi có persona, scope, trigger, decision và action. Nhóm review xác nhận câu hỏi có thể test.

### 21.3. Bước B — Lập inventory

Điền dashboard metadata, panel inventory, datasource UIDs, variables, transformations, links, annotations và permissions.

### 21.4. Bước C — Tạo traceability matrix

Với mỗi câu hỏi, ghi panel/query/signal, action và evidence. Đánh dấu gaps.

### 21.5. Bước D — Kiểm tra data correctness

Chọn absolute time range. Xác minh RPS, error ratio, p95, units, labels, numerator/denominator, no data và freshness.

### 21.6. Bước E — Thực hiện user journey

Bằng Viewer:
- Mở overview;
- Xác định service;
- Chọn time range;
- Mở detail;
- Mở logs;
- Mở trace;
- Ghi span lỗi;
- Mở runbook/action.

Ghi thời gian và số thao tác.

### 21.7. Bước F — Chạy scenarios

Dùng baseline, error spike, dependency latency, no traffic, scrape failure, missing trace, timeout và permission denial.

### 21.8. Bước G — Performance

Chạy cùng time range/variables/viewport và ghi p50/p95, query errors, series/points, response size và browser render. Nếu không có backend metrics, ghi giới hạn evidence.

### 21.9. Bước H — Security/governance

Test Viewer/Editor, datasource permissions, tenant boundaries, CSV export, sensitive labels và dashboard ownership/provisioning.

### 21.10. Bước I — Chấm điểm

| Nhóm | Weight | Rating 0–4 | Weighted score | Evidence |
|---|---:|---:|---:|---|
| Relevance | 20 | | | |
| Correctness | 25 | | | |
| UX | 15 | | | |
| Investigation | 15 | | | |
| Performance | 15 | | | |
| Security/governance | 10 | | | |
| **Total** | **100** | | | |

Tính điểm bằng công thức ở mục 16 và kiểm tra critical gates riêng.

### 21.11. Bước J — Remediation

Với từng finding, ghi severity, impact, owner, due date và test cần chạy lại. Không đóng finding chỉ bằng lời hứa.

### 21.12. Bước K — Final decision

Chọn một trạng thái:

- ACCEPT: score đạt và mọi critical gates PASS;
- CONDITIONAL ACCEPT: chỉ còn findings được phép chấp nhận, có owner/deadline;
- REJECT: score dưới ngưỡng hoặc critical gate FAIL;
- BLOCKED: thiếu quyền/môi trường/evidence để kết luận.

### 21.13. Bước L — Bàn giao

Ghi dashboard owner, source revision, runbook, datasource dependencies, review cadence và cách báo lỗi khi dashboard stale.

## 22. Mẫu evaluation report

~~~text
Dashboard UID:
Title:
Owner:
Revision:
Grafana version:
Datasource/plugin versions:
Operational question:
Persona:
Decision/action:
Scope and time range:
Critical panels:
Data correctness:
Freshness:
User journey result:
Logs/traces correlation:
Performance p50/p95:
Viewer/RBAC:
Privacy:
Critical gates:
Weighted score:
Findings:
Remediation owners:
Final decision:
Reviewer:
Review date:
Next review:
~~~

### 22.1. Báo cáo phải phân biệt fact và assumption

Nếu không đo được backend CPU, ghi NOT MEASURED. Nếu exemplar path chưa được cấu hình, ghi NOT AVAILABLE/BLOCKED. Không thay bằng ước lượng không có cơ sở.

### 22.2. Quyết định phải truy ngược được

Mỗi PASS quan trọng có evidence; mỗi FAIL có finding; mỗi exception có người chấp nhận và hạn xử lý.

## 23. Ma trận nghiệm thu

| ID | Hạng mục | PASS khi |
|---|---|---|
| E-01 | Operational question | Rõ persona/scope/trigger/action |
| E-02 | Decision contract | Có acceptance criteria đo được |
| E-03 | Inventory | Panels/datasources/variables được ghi |
| E-04 | Traceability | Câu hỏi map tới signal/panel/action |
| E-05 | Coverage | Không thiếu tín hiệu bắt buộc |
| E-06 | Query semantics | PromQL/LogQL/TraceQL đúng |
| E-07 | Units | Scale/precision đúng |
| E-08 | Freshness | Stale/no data/zero phân biệt |
| E-09 | Aggregation | Không làm sai SLO/percentile |
| E-10 | UX hierarchy | Tín hiệu quan trọng dễ thấy |
| E-11 | Legends/titles | Scope/unit rõ |
| E-12 | Variables | Default/interpolation đúng |
| E-13 | Time context | From/to/timezone giữ đúng |
| E-14 | Data links | Destination và context đúng |
| E-15 | Correlation | Logs/traces match đúng request |
| E-16 | Explore | Workflow tiếp tục được |
| E-17 | Scenario baseline | Expected state đúng |
| E-18 | Incident scenario | Service/lỗi được khoanh vùng |
| E-19 | Negative cases | No data/timeout/access denied rõ |
| E-20 | Performance | Trong budget nội bộ |
| E-21 | Concurrency | Kịch bản nhiều viewers được đánh giá |
| E-22 | RBAC | Viewer/Editor scope đúng |
| E-23 | Privacy | Không lộ dữ liệu nhạy cảm |
| E-24 | Ownership | Có owner/source of truth |
| E-25 | Provisioning | Redeploy và revision rõ |
| E-26 | Evidence | Có artifacts tái hiện |
| E-27 | Scoring | Rubric và critical gates áp dụng |
| E-28 | Remediation | Findings có owner/deadline |
| E-29 | Retest | Affected tests chạy lại |
| E-30 | Handoff | Runbook/review cadence rõ |

PASS/FAIL/BLOCKED/NOT APPLICABLE phải kèm evidence. Critical gates được đánh giá độc lập với điểm tổng.

## 24. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Đánh giá theo số panel | Không biết dashboard trả lời câu hỏi nào | Traceability matrix |
| Câu hỏi quá mơ hồ | Không thể nghiệm thu | Decision contract |
| Chỉ xem screenshot | Không chứng minh query/data/permissions | Multi-layer evidence |
| Chỉ test Admin | Viewer workflow hỏng | Persona tests |
| Panel có số là đúng | Unit/aggregation có thể sai | Golden data/invariants |
| No data coi là zero | Che scrape failure | Freshness/state tests |
| Error ratio thiếu denominator scope | Tỷ lệ sai | Validate numerator/denominator |
| Avg p95 các pod | Percentile sai | Histogram aggregation |
| Link chỉ mở URL | Có thể mất service/time/tenant | Context-preservation test |
| Trace ID làm metric label | Cardinality bùng nổ | Exemplars/log correlation |
| Không test missing trace | Workflow đứt khi telemetry thiếu | Negative scenarios |
| Refresh quá nhanh | Tăng tải không tăng freshness | SLO-based refresh |
| All mặc định | Query/repeated content quá rộng | Default scope hẹp |
| Cache che stale data | Quyết định dựa dữ liệu cũ | Freshness indicator |
| Chỉ đo average latency | Che tail | p50/p95 |
| Không kiểm tra export | CSV có thể lộ fields | Export/privacy test |
| Không có owner | Dashboard stale | Ownership/review cadence |
| Chấm điểm che critical failure | Dashboard nguy hiểm vẫn được accept | Critical gates |
| Finding không có owner | Không sửa được | Severity/owner/deadline |
| Đóng change không retest | Regression còn tồn tại | Retest evidence |

## 25. Bài tập tự đánh giá

### Bài A — Operational question

Viết lại câu “Hệ thống có khỏe không?” thành decision contract có persona, trigger, scope và action.

### B — Coverage

Một dashboard có RPS, CPU, memory nhưng không có error ratio hoặc latency. Có đủ trả lời câu hỏi “checkout có đang ảnh hưởng khách hàng?” không? Giải thích.

### C — Semantics

Error ratio là 0.034 nhưng panel ghi 0.034%. Xác định lỗi có thể nằm ở query hay field unit.

### D — Freshness

Panel hiển thị giá trị cũ sau khi Prometheus scrape fail. Cần thêm evidence và state nào?

### E — Correlation

Logs có trace_id nhưng Tempo không tìm thấy. Nêu các hypothesis và thứ tự kiểm tra.

### F — User journey

Thiết kế tối đa các bước từ overview tới failing span và ghi context phải giữ qua mỗi bước.

### G — Scenario

Thiết kế expected outcomes cho traffic zero, scrape failure và query timeout. Vì sao ba trường hợp không được hiển thị cùng một state?

### H — Performance

Một dashboard có 20 panels, query p95 tốt nhưng browser render chậm. Nêu những lớp cần đo.

### I — RBAC

Admin mở được dashboard nhưng Viewer không truy cập Loki. Critical gate nào fail và quyết định release?

### J — Scoring

Tính weighted score khi ratings lần lượt là Relevance 3, Correctness 4, UX 3, Investigation 2, Performance 3, Security 4.

**Đáp án tham khảo:** 80/100. Các thành phần lần lượt là 15 + 25 + 11.25 + 7.5 + 11.25 + 10.

### K — Critical gate

Dashboard đạt 95 điểm nhưng cross-tenant leak. Có thể accept không? Giải thích.

### L — Evidence

Liệt kê evidence tối thiểu để reviewer khác tái hiện scenario incident.

### M — Remediation

Một data link mất time range nhưng mọi panels đều đúng. Phân severity, owner và retest.

### N — Scope

Dashboard phục vụ cả on-call và capacity planning. Nên tách hay dùng chung? Đưa ra tiêu chí.

### O — Conditional accept

Khi nào conditional accept hợp lý và cần điều kiện nào để tránh findings tồn tại vô thời hạn?

## 26. Ghi nhớ

**Đánh giá dashboard phải quay lại câu hỏi vận hành ban đầu.** Một dashboard tốt giúp đúng persona nhận biết trạng thái, khoanh vùng phạm vi, hiểu dữ liệu và đi tới hành động. Số lượng panels, vẻ đẹp của chart hay việc dashboard import thành công không chứng minh nó hữu ích.

Hãy tạo decision contract, map câu hỏi tới signals/panels/actions, xác minh query semantics và freshness, chạy user journeys cùng scenario baseline/incident/negative, đo performance, kiểm tra Viewer/RBAC/privacy và lưu evidence có thể tái hiện. Chấm điểm theo rubric nhưng luôn áp dụng critical gates độc lập; lỗi dữ liệu, lộ tenant hoặc mất workflow on-call không được bù bằng điểm UX cao.

Sau remediation, chạy lại đúng test bị ảnh hưởng và ghi rõ owner, revision, runbook, review date. **Chỉ accept khi dashboard trả lời đúng câu hỏi, hỗ trợ đúng quyết định, đáp ứng budget và có bằng chứng đủ để người khác kiểm tra lại.**
