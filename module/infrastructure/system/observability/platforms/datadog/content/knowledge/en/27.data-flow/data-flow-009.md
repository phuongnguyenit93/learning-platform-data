# Jobs Monitoring trong Data Observability cho tác vụ dữ liệu

Một báo cáo chưa có dữ liệu mới có thể do job chưa được khởi chạy, job thất bại, một stage xử lý quá lâu hoặc đầu ra đã ghi nhưng không đạt yêu cầu dữ liệu. Chỉ nhìn CPU của cluster hoặc trạng thái cuối cùng của scheduler sẽ khó phân biệt các trường hợp này.

Data Observability: Jobs Monitoring trong Datadog tập trung vào việc thực thi tác vụ dữ liệu: độ tin cậy, thời gian chạy, tài nguyên và hiệu quả sử dụng compute. Bài này trình bày cách chọn đường thu phù hợp, định danh job/run, điều tra một lần chạy, nối với lineage và kiểm chứng bằng các events OpenLineage tổng hợp.

## 1. Đặt Jobs Monitoring vào đúng phạm vi quan sát

| Góc nhìn | Câu hỏi chính | Ví dụ |
|---|---|---|
| Jobs Monitoring | Tác vụ nào lỗi, chạy lâu hoặc dùng tài nguyên kém hiệu quả? | Job tổng hợp đơn hàng mất 45 phút thay vì 10 phút |
| Quality Monitoring | Dữ liệu đầu ra có đạt điều kiện mong đợi không? | Bảng cập nhật nhưng thiếu rows hoặc tăng nulls |
| Data Streams Monitoring | Event đi qua producer, queue và consumer ra sao? | Lag của luồng Kafka trước bước tổng hợp |
| Infrastructure Monitoring | Máy/cluster có giới hạn hoặc lỗi gì? | Executor thiếu memory, CPU throttling hoặc disk pressure |
| Scheduler/orchestrator | Tác vụ nào được lên lịch, chờ hoặc điều phối? | DAG chưa được cấp slot để khởi chạy |

Jobs Monitoring cho phép xem các jobs/runs, lỗi thực thi và tài nguyên liên quan, rồi so sánh nhiều lần chạy. Khả năng chi tiết phụ thuộc công nghệ và đường tích hợp. [Data Observability: Jobs Monitoring](https://docs.datadoghq.com/data_observability/jobs_monitoring/).

Một run báo thành công chưa chứng minh dữ liệu đúng hoặc đã sẵn sàng đúng hạn cho mọi downstream consumer. Ngược lại, một freshness alert không tự cho biết stage nào của job gây chậm. Hai góc nhìn cần được nối bằng định danh dữ liệu, lineage và timeline.

Tên sản phẩm cũng không có nghĩa mọi Kubernetes Job đã tự xuất hiện thành data job. Nếu workload chạy trên Kubernetes, vẫn phải chọn đường Jobs Monitoring được hỗ trợ cho công nghệ thực thi hoặc gửi events theo integration phù hợp.

## 2. Phân biệt job, run và những cấp thực thi bên trong

Một job là định nghĩa logic có thể chạy nhiều lần. Một run là một lần thực thi cụ thể của định nghĩa đó. Tùy công nghệ, bên trong còn có workflow tasks, Spark jobs, stages hoặc tasks của Spark.

```mermaid
flowchart TD
    J[Job logic: daily_orders] --> R1[Run ngày thứ nhất]
    J --> R2[Run ngày thứ hai]
    R2 --> T1[Task ingest]
    R2 --> T2[Task aggregate]
    T2 --> S1[Spark stage đọc và lọc]
    T2 --> S2[Spark stage shuffle và tổng hợp]
    S2 --> K1[Parallel task 1]
    S2 --> K2[Parallel task 2]
    S2 --> K3[Parallel task 3]
```

Không gọi mọi ô trong sơ đồ là cùng một “job”. Scheduler task thành công có thể chỉ chứng minh đã gửi một application đi chạy nếu code không đợi kết quả cuối. Một workflow có retry hoặc nhiều nhánh cũng có thể che một attempt lỗi trong kết quả tổng cuối cùng.

Bản ghi điều tra cần giữ các lớp định danh:

```text
Platform / account / workspace / environment:
Job name và định danh ổn định:
Run ID và khoảng thời gian:
Logical date hoặc data interval:
Attempt / retry / backfill nếu có:
Task/application/stage đang điều tra:
Release/code version và cluster configuration:
Inputs / outputs cùng partition dữ liệu liên quan:
```

Các dòng trên là mẫu quản lý bằng chứng, không phải danh sách field được mọi integration cung cấp giống nhau. Dùng attributes thật của nguồn đang xem; ghi rõ phần do ứng dụng bổ sung.

Giữ tên job ổn định qua các lần chạy. Không thêm UUID vào tên job để phân biệt runs vì cách đó làm mất lịch sử so sánh của cùng một tác vụ. Run ID và logical date phục vụ những mục đích khác: retry cùng kỳ dữ liệu vẫn cần xác định được từng lần thực thi.

## 3. Chọn đường thu theo công nghệ và cách triển khai

Tài liệu Jobs Monitoring có hướng dẫn riêng cho Databricks, Airflow, dbt, AWS Glue, Azure Data Factory và Spark trên Kubernetes, EMR, Dataproc. Hãy chọn theo workload thật, không suy ra từ tên cloud provider. [Supported Jobs Monitoring setup paths](https://docs.datadoghq.com/data_observability/jobs_monitoring/#setup).

| Workload | Điều cần xác định trước khi cấu hình |
|---|---|
| Databricks | Workspace, kiểu compute, cách thu job metadata và tài nguyên |
| Spark trên nền tảng quản lý hoặc Kubernetes | Driver/executors, phiên bản và cơ chế cài integration |
| Airflow hoặc dbt | Integration/provider hoặc cơ chế events tương ứng |
| Tác vụ nội bộ/custom ETL | Có thể phát lifecycle/lineage events theo contract nào |
| Pipeline nhiều công nghệ | Nguồn nào sở hữu mỗi cấp run và quan hệ giữa chúng |

Spark metric collection thông thường và Jobs Monitoring là hai khả năng cần phân biệt. Tài liệu Spark integration nêu rõ check đó phục vụ metrics/logs; có Spark dashboard chưa đủ để kết luận Jobs Monitoring đã có run timeline tương ứng. [Spark integration](https://docs.datadoghq.com/integrations/spark/).

### Ví dụ Databricks classic và serverless

Đường Jobs Monitoring cho Databricks bắt đầu từ integration của workspace. Với all-purpose/job clusters, Agent được cài lên clusters; serverless không yêu cầu bước cài Agent lên compute. Global init script còn phụ thuộc access mode, nên cần chọn nhánh setup phù hợp thay vì áp một cách lên mọi cluster. [Jobs Monitoring for Databricks](https://docs.datadoghq.com/data_observability/jobs_monitoring/databricks/).

Kiểm tra job metadata và cluster telemetry như hai lớp bằng chứng. Thấy workspace trong integration không tự chứng minh tất cả clusters đã chạy init script thành công. Với serverless, cũng không nên tìm một host Agent giống classic cluster để làm tiêu chí bắt buộc.

### Ví dụ OpenLineage và Agent proxy

Custom jobs có thể gửi OpenLineage events trực tiếp tới Datadog. Khi muốn tập trung API key và cấu hình đường gửi, Datadog Agent có thể đóng vai trò OpenLineage proxy; lúc đó ứng dụng gửi tới địa chỉ proxy đã cấu hình. [OpenLineage Agent proxy](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/datadog_agent_for_openlineage/).

Proxy chỉ là đường chuyển events. Nó không tự tạo lifecycle cho một script chưa phát events, và không biến metadata ít ỏi thành Spark stage metrics. Tránh nạp hai đường phát cho cùng một run nếu chưa có quy tắc chống trùng và định danh thống nhất.

## 4. Định nghĩa thành công và thời gian trước khi đọc biểu đồ

Một job chạy lâu có thể do nhiều khoảng thời gian khác nhau:

```text
Giờ dự kiến bắt đầu
  -> chờ scheduler / dependency
  -> cấp hoặc khởi động compute
  -> bắt đầu thực thi
  -> đọc / biến đổi / ghi
  -> kết thúc run
  -> dữ liệu sẵn sàng cho consumer
```

Kiểm tra duration trong giao diện bao phủ khoảng nào theo công nghệ đó. Đừng mặc định mọi nền tảng tính cả queue time, compute startup và thời gian xuất bản dữ liệu giống nhau.

Ví dụ một tác vụ cần dữ liệu sẵn sàng trước 08:00:

| Run minh họa | Bắt đầu thực thi | Kết thúc | Duration | Dữ liệu sẵn sàng | Đánh giá nghiệp vụ |
|---|---|---|---:|---|---|
| A | 07:00 | 07:20 | 20 phút | 07:22 | Đúng hạn |
| B | 07:45 | 08:05 | 20 phút | 08:07 | Trễ dù runtime không tăng |
| C | 07:00 | 07:40 | 40 phút | 07:42 | Runtime tăng nhưng còn đúng hạn |

Duration alert giúp phát hiện C khác baseline; để phát hiện B cần quan sát lịch thực thi, deadline hoặc độ mới dữ liệu thích hợp. Một job không khởi chạy có thể không tạo run để monitor failure/duration đánh giá, nên phải có cơ chế kiểm tra lần chạy được kỳ vọng hoặc freshness ở đầu ra.

Không phát COMPLETE ngay khi code mới gửi một câu lệnh ghi bất đồng bộ. Thành công phải tương ứng với mốc do job contract quy định, chẳng hạn output đã commit và bước kiểm tra bắt buộc đã hoàn tất. Những yêu cầu chất lượng riêng vẫn cần được đo ở lớp dữ liệu phù hợp.

## 5. Duyệt từ danh sách jobs tới một run bất thường

Trong Jobs Monitoring, chọn phạm vi account/workspace/environment và thời gian điều tra. Bắt đầu bằng những jobs lỗi, duration thay đổi hoặc dùng nhiều compute. Chọn một job để xem lịch sử runs, rồi mở run cụ thể và các lỗi/cấu hình liên quan. Với Spark, run view có thể cung cấp breakdown theo job/stage, resource metrics và task metrics để điều tra skew. [Explore Jobs Monitoring](https://docs.datadoghq.com/data_observability/jobs_monitoring/#explore-data-observability-jobs-monitoring).

Một lần so sánh có ích cần giữ cùng điều kiện càng nhiều càng tốt:

- Cùng job logic và loại chạy: lịch thường, backfill hay retry.
- Khối lượng/phạm vi input tương đương hoặc có ghi khác biệt.
- Cùng phiên bản code, hoặc biết rõ release thay đổi gì.
- Cấu hình compute, số workers và loại node được lưu lại.
- Cùng mốc duration và cách đếm attempts.

So một backfill sáu tháng với một run xử lý một ngày có thể tạo kết luận sai về regression. Ngược lại, runtime giữ nguyên nhưng input giảm mạnh có thể che việc hiệu suất đã kém đi.

## 6. Điều tra lỗi và Spark stage chạy lâu

### Từ failure tới nguyên nhân có thể sửa

Giữ run ID và thời điểm lỗi trước khi xem stack trace. Phân biệt lỗi logic, schema/permissions, thiếu dữ liệu đầu vào, dependency timeout, mất executor và lỗi compute startup.

| Bằng chứng | Giả thuyết cần kiểm tra | Probe tiếp theo |
|---|---|---|
| Lỗi parse/cast tại cùng transformation | Schema hoặc dữ liệu đầu vào thay đổi | Schema, partition và code version |
| Permission denied trước khi xử lý | Quyền truy cập nguồn/đích | Identity và grants của runtime |
| Executor mất/OOM trong một stage | Memory pressure hoặc partition quá lớn | Task sizes, spill, GC và executor logs |
| Hàng loạt timeouts tới một hệ thống | Dependency hoặc network | Dependency metrics cùng network/runtime config |
| Retry thành công nhưng tổng thời gian tăng | Lỗi tạm thời hoặc capacity không ổn định | Attempts, thời điểm retry và tài nguyên |
| Scheduler báo thành công nhưng output thiếu | Mốc success của wrapper chưa đủ | Kết quả thực thi bên trong và commit đầu ra |

Một stack trace chỉ ra nơi phát hiện lỗi, chưa chắc là nơi đầu tiên tạo lỗi. Ví dụ bước ghi thất bại vì một phép biến đổi trước đó làm phình dữ liệu. Nối trace/logs với input/output và timeline thực thi để tránh sửa ở triệu chứng cuối cùng.

Nếu gửi lỗi dưới dạng metadata, loại bỏ credentials, SQL chứa giá trị nhạy cảm và payload khách hàng. Giữ error class, thông điệp đã rút gọn và định danh run đủ cho điều tra.

### Từ duration tới stage và task phân bố lệch

Với Spark, bắt đầu từ stage chiếm thời gian hoặc lệch nhiều so với run baseline. Kiểm tra input, shuffle, spill, thời gian tasks và tài nguyên driver/executors trong cùng khoảng thời gian. CPU trung bình thấp toàn cluster có thể đi cùng một task cuối rất chậm.

Ví dụ minh họa:

```text
Run baseline:
  stage đọc: 2 phút
  stage join: 4 phút
  stage ghi: 2 phút

Run bất thường:
  stage đọc: 2 phút
  stage join: 22 phút
  stage ghi: 2 phút
```

Không bắt đầu bằng tăng toàn bộ workers. Trước hết kiểm tra stage join:

| Dạng bằng chứng | Hướng điều tra |
|---|---|
| Một vài tasks đọc nhiều dữ liệu và chạy lâu hơn phần lớn | Skew theo key hoặc partition |
| Nhiều tasks spill mạnh | Memory/partition sizing và kiểu phép toán |
| Shuffle tăng sau release | Join strategy, plan và dữ liệu trung gian |
| Rất nhiều tasks nhỏ, overhead lớn | Phân mảnh input hoặc partition quá nhỏ |
| Executors rảnh nhưng một task còn chạy | Parallelism hữu dụng hoặc straggler |
| Driver bận hoặc thiếu memory | Phần xử lý tập trung ở driver |

Spark có các cơ chế tối ưu partitions, join strategy và Adaptive Query Execution; hành vi cụ thể phụ thuộc phiên bản và plan. Đối chiếu tài liệu/runtime thật trước khi đổi cấu hình, rồi kiểm chứng bằng workload tương đương. [Apache Spark performance tuning](https://spark.apache.org/docs/latest/sql-performance-tuning.html).

Các mẫu trên là giả thuyết vận hành. Một task dài có thể do node hoặc I/O bất thường, không chỉ skew. Cần kiểm tra nhiều bằng chứng trước khi sửa key distribution hay tăng memory.

### So sánh hiệu quả với cùng đơn vị

Có thể bổ sung phép tính nội bộ:

```text
Throughput hữu ích = lượng dữ liệu/record hợp lệ được xử lý / thời gian
Chi phí trên đơn vị = chi phí được phân bổ / output hữu ích
Tỷ lệ retry = số attempts thêm / số runs logic theo định nghĩa đã chọn
```

Định nghĩa denominator trước khi tính. Không chia chi phí của cả cluster shared cho output của một job rồi coi đó là giá chính xác của job ấy. Output lớn hơn cũng chưa chắc hữu ích hơn nếu đó là dữ liệu trùng do retry hoặc join sai.

## 7. Dùng lineage để đánh giá nguyên nhân và ảnh hưởng

Một job thất bại không chỉ ảnh hưởng chính run đó. Nó có thể làm bảng phục vụ báo cáo không cập nhật, rồi làm model hoặc dashboard downstream dùng dữ liệu cũ.

```mermaid
flowchart LR
    I[raw_orders] --> J[Job daily_orders]
    J --> O[orders_daily]
    O --> F[Job finance_summary]
    F --> B[Finance dashboard]
```

Trong Lineage, chọn job hoặc output asset làm anchor để xem upstream/downstream. Quan hệ được suy ra từ metadata và hoạt động đã thu; cửa sổ thời gian ảnh hưởng những dependencies xuất hiện. [Data Observability Lineage](https://docs.datadoghq.com/data_observability/lineage/).

Các câu hỏi nên trả lời:

1. Job đang lỗi có chờ dữ liệu từ một upstream job trễ không?
2. Output nào chưa được cập nhật trong kỳ đang điều tra?
3. Downstream jobs/dashboards nào có thể dùng output đó?
4. Owner và deadline quan trọng nhất của nhánh ảnh hưởng là gì?
5. Nếu chạy lại, partition/data interval nào cần được sửa?

Lineage thể hiện quan hệ và phạm vi ảnh hưởng tiềm năng. Một cạnh trên graph không chứng minh mọi downstream lần này đã đọc đúng phiên bản output lỗi. Đối chiếu runtime, kỳ dữ liệu và freshness/quality để xác định ảnh hưởng thực tế.

Một cạnh không xuất hiện cũng chưa chứng minh không có dependency. Kiểm tra coverage integration, tên dataset và cửa sổ hoạt động. Sai namespace hoặc đổi cách đặt tên có thể tách một asset logic thành nhiều nodes.

Khi xử lý sự cố, tránh retry toàn bộ DAG ngay nếu chỉ một partition thiếu hoặc output chưa được ghi theo kiểu idempotent. Quyết định rerun cần đi kèm kiểm tra side effects, dữ liệu đã commit và những downstream đã chạy.

## 8. Thiết kế cảnh báo cho failure và duration

Job monitors yêu cầu Jobs Monitoring đã có dữ liệu từ công nghệ hỗ trợ. Hai check chính là failure theo số runs thất bại liên tiếp và duration theo ngưỡng cố định hoặc Anomalies; chọn cả hai sẽ tạo hai monitors. Duration đang ở Preview, và Anomalies cần 24 giờ lịch sử completed runs trước khi đánh giá. dbt Cloud được đánh giá khi run kết thúc; đa số công nghệ khác có thể được theo dõi lúc đang chạy. [Data Observability job monitors](https://docs.datadoghq.com/monitors/types/data_observability/#job-monitors).

Trong luồng tạo monitor, chọn Technology, tập jobs và các checks phù hợp. Dùng bộ lọc thật của integration để kiểm tra đúng jobs được match. Nhóm jobs có runtime rất khác nhau cần ngưỡng hoặc mô hình phù hợp, thay vì một số cố định áp cho tất cả.

Ví dụ quyết định vận hành:

| Tình huống | Thiết kế cảnh báo có thể dùng |
|---|---|
| Job tài chính không được phép lỗi một kỳ | Failure alert ngay theo chính sách criticality |
| Job thường tự phục hồi qua retry | Phân biệt attempt failure với kết quả run logic |
| Job có runtime ổn định và deadline rõ | Duration threshold còn đủ thời gian điều tra |
| Nhiều jobs có runtime khác nhau | Xem phương pháp theo baseline và lịch sử đủ dùng |
| Không có lần chạy được kỳ vọng | Bổ sung schedule/deadline hoặc freshness check |

Không giả định duration alert bao luôn trường hợp job chưa từng bắt đầu. Một integration chỉ gửi terminal event cũng không thể cung cấp cùng mức phát hiện đang chạy với một đường có progress updates.

Mẫu thông điệp vận hành nên có:

```text
Job và môi trường:
Tại sao job quan trọng / deadline đầu ra:
Run và khoảng dữ liệu liên quan:
Liên kết job/run và dashboard điều tra:
Owner và runbook:
Kiểm tra đầu tiên: input, lỗi, compute hay stage bất thường:
Điều kiện cho phép retry/rerun:
```

Sau khi cấu hình, thử có kiểm soát bằng job lab. Kiểm tra cả route thông báo, tập jobs được chọn và trạng thái phục hồi thực tế. Việc một monitor chuyển về OK không thay cho đối soát output của run từng thất bại.

## 9. Contract lifecycle cho custom jobs dùng OpenLineage

OpenLineage mô hình hóa các cập nhật trạng thái của một run, kèm job và datasets liên quan. Một lần thực thi cần định danh nhất quán qua các events; metadata có thể được bổ sung trong vòng đời run. [OpenLineage run cycle](https://openlineage.io/docs/spec/run-cycle/).

Trong đường custom jobs của Datadog, cần `jobType` job facet. Gửi START, có thể gửi RUNNING để cập nhật lúc đang chạy, rồi COMPLETE hoặc FAIL với cùng run ID. Inputs/outputs phục vụ lineage và phải dùng cách đặt tên dataset mà Datadog hiểu. [Custom Jobs using OpenLineage](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/).

Ví dụ thiết kế:

```text
Job ổn định:
  namespace = lab://data-platform/jobs
  name = orders_daily_lab

Lần thực thi A:
  runId = UUID-A
  START -> RUNNING -> COMPLETE

Lần thực thi B:
  runId = UUID-B
  START -> RUNNING -> FAIL
```

Mỗi run mới dùng UUID mới. Không tạo một UUID khác cho COMPLETE của cùng lần chạy, vì như vậy backend không còn cùng khóa để ghép lifecycle. Khi retry việc gửi telemetry, giữ định danh và nội dung event cần gửi lại thay vì giả tạo một run mới.

Không phát COMPLETE trong `finally` bất kể công việc thực sự lỗi. Chọn terminal event dựa trên kết quả của tác vụ. Đồng thời, lỗi gửi telemetry và lỗi job là hai loại lỗi riêng: cần ghi nhận cả hai, tránh biến mất tín hiệu thành job thành công hoặc tự khai job nghiệp vụ thất bại chỉ vì endpoint quan sát tạm thời không tới được.

## 10. Lab: kiểm chứng lifecycle bằng custom events tổng hợp

Lab này kiểm tra đường ingest và hiển thị job/run. Nó không chạy Spark, không đọc bảng và không tạo kết quả ETL thật. Vì vậy kết quả không thể dùng để kết luận executor metrics, lineage datasets hoặc chi phí cluster đã được thu đủ.

Chuẩn bị:

1. Một Datadog organization/site có khả năng sử dụng Jobs Monitoring và phạm vi lab phù hợp.
2. API key được cấp qua secret mechanism của môi trường cho direct HTTP intake.
3. Node.js 22 trở lên, có `fetch` và `AbortSignal.timeout` phục vụ lời gọi HTTP có deadline.
4. Outbound HTTPS tới đúng intake endpoint của site và quyền xem job/run.

Node có các API HTTP và timeout dùng trong ví dụ dưới đây. [Node.js global APIs](https://nodejs.org/api/globals.html#fetch).

Đặt biến môi trường theo shell/secret mechanism đang dùng:

```text
DD_API_KEY=<API_KEY_DUOC_CAP_CHO_LAB>
DD_DATA_OBS_LINEAGE_URL=<FULL_HTTPS_INTAKE_URL_CUA_SITE>
```

Với site US1, tài liệu Datadog dùng `https://data-obs-intake.datadoghq.com/api/v1/lineage` và Bearer API key. Site khác phải chọn đúng endpoint của site; đừng tự thay một hostname phỏng đoán. Đây là ví dụ direct intake, cách xác thực/địa chỉ khi dùng Agent proxy cần theo cấu hình proxy riêng. [Custom jobs intake](https://docs.datadoghq.com/data_observability/jobs_monitoring/openlineage/#step-1-send-a-start-event).

Lưu ví dụ sau thành `jobs-lab.mjs` trong môi trường lab:

```javascript
import { randomUUID } from "node:crypto";
import { setTimeout as pause } from "node:timers/promises";

function required(name) {
  const value = process.env[name];
  if (!value) throw new Error(`Missing configuration: ${name}`);
  return value;
}

async function main() {
  const mode = process.argv[2] ?? "success";
  if (!["success", "failure", "slow"].includes(mode)) {
    throw new Error("Use success, failure, or slow");
  }
  const endpoint = new URL(required("DD_DATA_OBS_LINEAGE_URL"));
  if (endpoint.protocol !== "https:" || endpoint.username || endpoint.password ||
      endpoint.search || endpoint.hash || endpoint.pathname !== "/api/v1/lineage") {
    throw new Error("Use the configured direct HTTPS lineage intake URL");
  }
  const apiKey = required("DD_API_KEY");
  const runId = randomUUID();
  const producer = "https://example.invalid/jobs-monitoring-lab/v1";
  const job = {
    namespace: "lab://data-platform/jobs",
    name: "orders_daily_lab",
    facets: {
      jobType: {
        _producer: producer,
        _schemaURL: "https://openlineage.io/spec/facets/2-0-3/JobTypeJobFacet.json",
        processingType: "BATCH",
        integration: "custom",
        jobType: "JOB"
      }
    }
  };

  async function emit(eventType) {
    const event = {
      eventType,
      eventTime: new Date().toISOString(),
      run: { runId },
      job,
      inputs: [],
      outputs: [],
      producer,
      schemaURL: "https://openlineage.io/spec/2-0-2/OpenLineage.json#/$defs/RunEvent"
    };
    const response = await fetch(endpoint, {
      method: "POST",
      redirect: "error",
      headers: {
        Authorization: `Bearer ${apiKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify(event),
      signal: AbortSignal.timeout(10000)
    });
    await response.body?.cancel();
    if (!response.ok) {
      throw new Error(`Lineage HTTP status: ${response.status}`);
    }
    console.log(JSON.stringify({
      stage: "event_accepted_http", runId, eventType, status: response.status
    }));
  }

  console.log(JSON.stringify({ stage: "lab_started", runId, mode }));
  await emit("START");
  const iterations = mode === "slow" ? 9 : 1;
  const delayMs = mode === "slow" ? 10000 : 1000;
  for (let i = 0; i < iterations; i++) {
    await pause(delayMs);
    await emit("RUNNING");
  }
  const terminal = mode === "failure" ? "FAIL" : "COMPLETE";
  await emit(terminal);
  console.log(JSON.stringify({ stage: "lab_finished", runId, terminal }));
  if (terminal === "FAIL") process.exitCode = 1;
}

main().catch(() => {
  console.error("Lab telemetry emission failed; inspect configuration and delivery evidence");
  process.exitCode = 2;
});
```

Ví dụ dùng schema pointer tới RunEvent và facet schema riêng. Giữ chúng gắn với contract/schema đã đối chiếu khi sửa emitter. [OpenLineage RunEvent schema](https://openlineage.io/spec/2-0-2/OpenLineage.json).

Mỗi lần gọi script tạo một UUID mới, còn mọi event trong lần đó giữ cùng UUID và job identity. `producer` là URI định danh emitter, không phải địa chỉ mà script truy cập. Không có dataset giả trong inputs/outputs nên lab không kiểm chứng graph lineage.

Chạy từng chế độ một trong terminal lab đã được cấp cấu hình:

```sh
node jobs-lab.mjs success
node jobs-lab.mjs failure
node jobs-lab.mjs slow
```

Chế độ failure kết thúc với exit code 1 theo kịch bản tổng hợp; lỗi gửi telemetry dùng code 2. Chế độ slow chờ khoảng 90 giây cộng thời gian HTTP và phát progress updates có giới hạn. Các lệnh này gửi metadata tới Datadog, nên dùng namespace/job lab rõ ràng và không chèn dữ liệu nghiệp vụ vào payload.

### Kiểm tra kết quả trong Jobs Monitoring

Ghi run IDs từ console, rồi tìm `orders_daily_lab` trong cửa sổ thời gian vừa chạy. Xác nhận một job logic có các runs tương ứng, trạng thái kết thúc và duration hợp lý với timestamps đã gửi.

| Trường hợp lab | Bằng chứng cần thấy |
|---|---|
| Success | START/progress và terminal COMPLETE thuộc cùng run |
| Failure | Một run khác kết thúc FAIL |
| Slow | Một run có thời gian dài hơn và progress updates |
| Lỗi intake | HTTP/configuration evidence, không gọi là run thành công |

HTTP 2xx chỉ xác nhận request đã được intake chấp nhận ở lớp HTTP. Cần thêm bằng chứng job/run được xử lý và hiển thị đúng; đợi chu kỳ ingest theo môi trường trước khi kết luận thiếu dữ liệu.

Nếu thử duration monitor với slow run, đặt ngưỡng lab phù hợp và kiểm tra trạng thái Preview, evaluation/ingest timing thực tế. Một lần thử ngắn không bảo đảm alert sẽ tới trước terminal event. Anomalies cũng không có baseline chỉ nhờ ba runs tổng hợp.

Ví dụ chưa có error facet hoặc stack trace cho run FAIL. Thêm chúng theo schema và policy dữ liệu của emitter khi cần chẩn đoán chi tiết. Dùng integration thực nếu mục tiêu là quan sát Spark stages, logs hoặc resources; script tổng hợp không tạo các bằng chứng đó.

## 11. Chẩn đoán thiếu job/run hoặc dữ liệu không khớp

| Hiện tượng | Kiểm tra trước | Bằng chứng tiếp theo |
|---|---|---|
| Không thấy job nào | Site/org, sản phẩm, phạm vi thời gian và đường gửi | Intake status hoặc integration diagnostics |
| Một run dường như không kết thúc | Terminal event, run ID và emitter shutdown | Event delivery cùng lifecycle thật |
| Mỗi event thành một đối tượng khác | Job identity và run ID có thay đổi sai không | So namespace/name/runId giữa events |
| Job có status nhưng không có tài nguyên Spark | Đường tích hợp và loại workload | Agent/listener/driver-executor telemetry |
| Không có lineage datasets | Inputs/outputs và naming convention | Dataset identity được integration nhận diện |
| Cùng run xuất hiện không nhất quán | Nguồn phát trùng hoặc khóa không đồng nhất | Xác định integration/emitter sở hữu lifecycle |
| Duration alert chưa đánh giá | Tập jobs, lịch sử, updates và giới hạn công nghệ | Run evidence và trạng thái monitor |

Với native integration, dùng chẩn đoán của nền tảng tương ứng. Ví dụ init script chỉ chạy lúc cluster startup; cần xác nhận nó đã được chạy thành công trên cluster đang thử theo hướng dẫn Databricks. Đừng restart mọi production cluster chỉ vì một filter trong UI chưa đúng.

Với custom emitter, giữ local evidence không nhạy cảm gồm run ID, event type, timestamp và trạng thái gửi. Một tiến trình bị kill có thể không kịp gửi terminal event; cần kết hợp scheduler/process evidence để phân biệt job còn chạy với emitter đã mất.

Emitter production cần thiết kế delivery tin cậy: timeout, retry có giới hạn, backoff, khả năng giữ event chưa gửi và cách xử lý shutdown. Khi retry cùng event, giữ nguyên định danh và event time của sự kiện đó. Ví dụ lab chủ động dừng khi lỗi gửi, nên không đóng vai trò hàng đợi telemetry bền vững.

## 12. Quản lý overhead, metadata và chi phí

Jobs Monitoring có hai họ đường thu đáng chú ý: Agent/listener trên compute và lifecycle events từ OpenLineage. Trên Spark, listener phản ứng theo sự kiện scheduler; Agent còn thu metrics và có thể thu logs. Overhead thực phụ thuộc cấu hình và workload, nên đo trên môi trường của bạn. [Data Observability integration overhead](https://docs.datadoghq.com/data_observability/integration_overhead/#jobs-monitoring-overhead).

Một baseline triển khai nên ghi:

```text
Runtime/client/integration versions:
CPU/memory footprint của thành phần quan sát:
Số jobs/runs/stages và telemetry volume:
Driver/worker logs đang được thu:
Sampling/filtering hoặc cấu hình tạm thời:
Chi phí compute và dữ liệu chi phí thực có:
```

Tắt hoặc lọc logs không cần thiết sau đợt điều tra, nhưng giữ bằng chứng lỗi đủ dùng cho owner. Không bật mọi nguồn cùng lúc rồi kết luận một con số overhead chung áp dụng cho toàn bộ data platform.

Trong Databricks, các khả năng Jobs Monitoring, Infrastructure Monitoring, Log Management và Cloud Cost Management bổ sung những góc nhìn khác nhau. Có compute metrics không tự chứng minh DBU/cloud cost đã được tích hợp đầy đủ. [Databricks monitoring capabilities](https://docs.datadoghq.com/integrations/databricks/).

Khi đọc hiệu quả chi phí, phân biệt resource allocation, utilization và chi phí được phân bổ. Idle CPU là một dấu hiệu cần điều tra, không tự chứng minh có thể giảm workers mà không ảnh hưởng deadline hoặc memory.

Giữ metadata ổn định như environment, team, job logic và workspace. Run ID là định danh điều tra, không nên được biến thành tên job mới hoặc custom metric dimension không giới hạn. Dataset names, SQL và lỗi cũng cần được xem là metadata có thể nhạy cảm; chỉ gửi phần cần thiết cho quan sát.

## 13. Kết thúc bằng bằng chứng về run và đầu ra

Một triển khai đạt mục tiêu khi trả lời được:

- Job nào và những lần chạy nào đã được thu đúng phạm vi?
- Trạng thái, duration và mốc success được định nghĩa ra sao?
- Có thể nối một run lỗi/chậm với log, stage hoặc resource evidence phù hợp không?
- Inputs/outputs và downstream ảnh hưởng đã có coverage nào, còn thiếu gì?
- Cảnh báo chọn đúng jobs và có hành động điều tra cụ thể không?
- Output thực đã sẵn sàng và đạt yêu cầu dữ liệu nào, ngoài trạng thái run?

Với lab tổng hợp, lưu ba run IDs, timestamps, HTTP results và kết quả hiển thị; ghi rõ chưa kiểm chứng Spark internals, chi phí hoặc dataset quality. Gỡ cấu hình/monitor lab không còn dùng theo phạm vi sở hữu và khôi phục mức log thu thập tạm thời.

Jobs Monitoring giúp biến câu hỏi “pipeline dữ liệu hôm nay có chạy không” thành bằng chứng cụ thể về lần chạy, chặng lỗi, tài nguyên và ảnh hưởng. Kết hợp nó với lineage và kiểm tra chất lượng đầu ra giúp phân biệt thực thi thành công với dữ liệu thực sự sẵn sàng cho người sử dụng.