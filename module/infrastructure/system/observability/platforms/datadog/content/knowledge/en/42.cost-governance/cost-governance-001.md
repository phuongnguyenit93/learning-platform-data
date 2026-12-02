# Xác định các đơn vị sử dụng của từng sản phẩm đang bật

Chi phí quan sát không được quyết định bởi một con số chung như “số máy” hoặc “lượng dữ liệu”. Trong cùng organization Datadog, một sản phẩm có thể theo dõi hosts, sản phẩm khác đo bytes, số bản ghi, sessions, test runs hoặc seats. Một sản phẩm cũng có thể có nhiều billing dimensions.

Bước đầu của quản trị chi phí là lập được danh mục: **đang dùng sản phẩm nào, dùng những meter nào và mỗi meter được đếm bằng đơn vị gì**. Khi chưa có danh mục này, so sánh usage hoặc dự báo từ một graph tổng dễ dẫn tới kết luận sai.

Bài học hướng dẫn cách xác định đơn vị từ tài khoản, tài liệu và điều khoản đang áp dụng. Các organization, số liệu và bảng mẫu là tình huống học tập; chúng không mô tả một tài khoản thật hay một bảng giá áp dụng chung.

## 1. Bắt đầu từ sản phẩm và billing dimension

Một sản phẩm là nhóm khả năng người dùng nhận biết, chẳng hạn Log Management. Billing dimension là một chiều đo cụ thể liên quan tới usage hoặc phí của nhóm đó.

Ví dụ:

```text
Log Management
├── Ingested Logs
├── Indexed Logs theo cấu hình retention
└── Các dimensions khác nếu được sử dụng theo plan

APM
├── APM hosts hoặc mô hình tài nguyên tương ứng
├── Ingested span volume
└── Indexed spans
```

Đây là mô hình định hướng, không phải khẳng định mọi organization có đầy đủ các dòng trên.

Một dòng “Logs: 500” thiếu đơn vị và phạm vi gần như không thể sử dụng. Nó có thể là 500 GB, 500 triệu indexed events hoặc một đại lượng khác.

Một dòng dùng được cần nêu:

```text
Product:
Billing dimension/meter:
Quantity:
Unit:
Period:
Scope:
View/source:
Pricing model áp dụng:
```

Đừng gom nhiều dimensions thành một số lượng duy nhất chỉ vì chúng nằm trong cùng tab sản phẩm.

## 2. Phân biệt các lớp số liệu

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Tài nguyên vận hành | Hệ thống đang có gì? | VM, pod, database, user |
| Raw usage | Meter đã ghi nhận gì trong khoảng thời gian? | Host count mỗi giờ, bytes ingest |
| Aggregated usage | Các phép đo được tổng hợp thế nào? | Sum, average, high watermark |
| Billable usage | Lượng nào đóng góp vào cách tính phí? | Sau phân loại theo mô hình áp dụng |
| Pricing block | Đơn giá được niêm yết trên bao nhiêu đơn vị? | Mỗi GB, mỗi nghìn sessions |
| Cost | Số tiền theo điều khoản và kỳ liên quan | Estimated, projected hoặc đã chốt |

Không lấy “pod count” thay cho “billable infrastructure hosts” nếu chưa có quy tắc đối chiếu. Không lấy tổng số user trong organization thay cho một meter seats hoặc active users có định nghĩa riêng.

Một pricing block như “per 1,000 sessions” cũng không làm session biến thành một đơn vị tiền tệ. Cần giữ quantity gốc và hệ số quy đổi rõ ràng.

Có thể biểu diễn đường đi:

```text
Tài nguyên và dữ liệu
→ meter ghi nhận
→ tổng hợp theo kỳ/mô hình
→ áp dụng quy tắc plan/commitment/allotment
→ tính phí theo điều khoản
```

Bài này tập trung xác định các đầu vào và đơn vị của đường đi đó. Không thể suy toàn bộ hóa đơn chỉ từ một count.

## 3. Xác định “đang bật” bằng nhiều loại bằng chứng

Một mục xuất hiện trên menu chưa đủ chứng minh đang có billable usage. Ngược lại, không còn dữ liệu ở màn hình hiện tại chưa đủ chứng minh mọi nghĩa vụ của sản phẩm đã kết thúc.

Lập trạng thái theo từng sản phẩm:

| Trạng thái | Cần ghi |
| --- | --- |
| Có cấu hình thu thập và usage | Các meters phát sinh và owner |
| Có cấu hình nhưng chưa thấy usage | Cửa sổ, độ trễ và nguyên nhân cần kiểm tra |
| Đang trial | Trial status, ngày kết thúc và usage liên quan |
| Có trong hợp đồng | Commitment/SKU và nguồn xác nhận |
| Tạm ngừng thu thập | Phần usage trong kỳ và nội dung còn giữ |
| Chưa rõ | Người xác minh và câu hỏi cụ thể |

Không dùng một dấu tick “enabled” để thay cho tất cả trạng thái trên.

Plan & Usage có thông tin plan, usage, lịch sử billing và trial theo khả năng tài khoản. Tài liệu Datadog lưu ý usage của trial có thể xuất hiện trong giao diện dù không được tính phí trong thời gian trial. [Plan & Usage](https://docs.datadoghq.com/account_management/plan_and_usage/).

Vì vậy, khi thấy một sản phẩm mới trong usage, kiểm tra nó thuộc paid usage, trial hoặc trạng thái khác trước khi kết luận chi phí tăng tương ứng.

Không cần tự bật một sản phẩm để tìm đơn vị của nó. Công việc kiểm kê bắt đầu bằng các nguồn đang có và quyền đọc phù hợp.

## 4. Sử dụng nguồn đúng cho từng câu hỏi

| Câu hỏi | Nguồn cần đối chiếu |
| --- | --- |
| Đang phát sinh những dimensions nào? | Bill Overview/Usage Details của tài khoản |
| Meter dùng đơn vị gì? | Detail view, schema usage và tài liệu sản phẩm |
| Hợp đồng dùng mô hình nào? | Subscription/order/contract đang áp dụng |
| Có gì được bao gồm? | Allotment và quy tắc của plan |
| Đơn giá/commitment là gì? | Điều khoản tài khoản và kỳ tương ứng |
| Số tiền kỳ đã chốt là gì? | Hồ sơ billing/invoice phù hợp |
| Ai tạo usage? | Breakdown và attribution được hỗ trợ |

Subscription Details có thông tin quantity, contract price và on-demand price cho committed products theo khả năng hỗ trợ của tài khoản. [Billing — Subscription Details](https://docs.datadoghq.com/account_management/billing/#view-your-subscription-details).

Tài liệu công khai giúp giải thích định nghĩa và mô hình. Nó không thay thế điều khoản cụ thể khi tài khoản dùng một cấu hình thương mại khác.

Nếu chưa có quyền xem một nguồn, ghi “chưa xác nhận” cùng người có thể xác nhận. Đừng điền một quy tắc nhớ từ tài khoản khác để làm bảng trông đầy đủ.

Mỗi phát biểu quan trọng nên có nguồn và ngày đối chiếu, đặc biệt khi sản phẩm hoặc pricing model đang thay đổi.

## 5. Đọc Bill Overview và Usage đúng phạm vi

Bill Overview hiện mô tả các filters theo product category, billing dimension, sub-organization và kỳ billing. Product List đặt usage và cost cạnh nhau; product detail giúp xem chiều con. [Bill Overview](https://docs.datadoghq.com/account_management/plan_and_usage/bill_overview/).

Một trình tự đọc:

1. Chọn đúng organization hoặc tập sub-org.
2. Chọn kỳ và timezone/phạm vi theo nguồn.
3. Liệt kê toàn bộ dòng sản phẩm/dimension liên quan.
4. Mở detail để đọc unit và các sub-dimensions.
5. Ghi nguồn của quantity cùng thời điểm cập nhật.
6. Đối chiếu với plan và contract model.

Usage Details phân biệt **All** usage với **Billable** usage theo khả năng tài khoản. All có thể chứa usage không tính phí, còn Billable giúp xem phần đóng góp vào phí cùng commitment/allotment/on-demand. [Usage Details](https://docs.datadoghq.com/account_management/plan_and_usage/usage_details/).

Giữ cột `view` trong bảng kiểm kê:

```text
view: all_usage
view: billable_usage
view: estimated_metric
view: projected_cost
```

Không so sánh All của tháng này với Billable của tháng trước rồi xem phần chênh là tăng trưởng thật.

Tương tự, total cost to date và projected end-of-month không phải cùng một loại số. Lưu nhãn gốc khi chép dữ liệu sang báo cáo.

## 6. Lập một dòng cho mỗi meter cần theo dõi

Mẫu dưới đây là cấu trúc tài liệu học tập, không phải schema API Datadog:

```yaml
product: Log Management
billing_dimension: Ingested Logs
organization: learning-org
pricing_model: cần đối chiếu theo tài khoản
raw_measure: log bytes ingested
raw_unit: bytes
display_unit: GB theo định nghĩa của nguồn
period: kỳ được chọn
time_aggregation: tổng volume trong kỳ
scope: organization đã xác định
view: loại usage đang xem
source: màn hình hoặc API đã đối chiếu
source_updated_at: thời điểm nguồn cập nhật
captured_at: thời điểm ghi nhận
owner: đội chịu trách nhiệm
confidence: verified hoặc pending
notes: giới hạn và phần chưa xác nhận
```

Các trường quan trọng:

| Trường | Tránh lỗi gì? |
| --- | --- |
| Dimension | Nhầm product thành một meter duy nhất |
| Raw/display units | Nhầm bytes, GB hoặc hệ số hiển thị |
| Aggregation | Cộng nhầm một gauge hoặc lấy average của total |
| Period | So sánh hai cửa sổ khác nhau |
| Scope | Nhầm parent total với child usage |
| View | Nhầm estimated, all và billable |
| Model | Áp sai cách đếm |
| Owner/source | Không biết hỏi ai hoặc kiểm tra ở đâu |

Nếu sản phẩm có ba meters, tạo ba dòng hoặc một cấu trúc con rõ ràng. Không nhét ba quantity khác đơn vị vào cùng một ô.

## 7. Infrastructure: hosts, containers và thời gian

Trong Datadog, host có định nghĩa tài nguyên được theo dõi, không chỉ là số Agent processes. Billing documentation mô tả hosts gồm các OS instances vật lý hoặc ảo được monitor qua các cơ chế tương ứng. [Billing — Hosts](https://docs.datadoghq.com/account_management/billing/#hosts).

Khi lập dòng Infrastructure Hosts, ghi:

```text
Đơn vị meter:
Host count theo thời điểm/khoảng lấy mẫu.

Mô hình áp dụng:
Đã xác nhận HWMP, MHP hoặc điều khoản cụ thể khác chưa?

Định danh/phạm vi:
Những host nào thuộc organization và sản phẩm này?
```

Tài liệu pricing phân biệt high watermark plan với hybrid monthly/hourly plan cho các sản phẩm host-based. Host hours và một số lượng hosts theo high watermark không thể thay thế trực tiếp cho nhau. [Billing Plans](https://docs.datadoghq.com/account_management/billing/pricing/#billing-plans).

Đối với containers hoặc Fargate tasks, lập các dòng riêng nếu có. Chúng có cách lấy mẫu và quy đổi thời gian riêng theo tài liệu/plan. Không suy “một pod bằng một host” hoặc “một task luôn bằng một container”. [Infrastructure Pricing Units](https://docs.datadoghq.com/account_management/billing/pricing/#infrastructure-monitoring).

Những kiểm tra cần làm:

- Có đang cộng số host nhìn thấy trong nhiều giờ như tổng unique hosts không?
- Có gộp các resources thuộc loại sản phẩm khác nhau không?
- Có đếm lifecycle ngắn bằng một snapshot tại một thời điểm không?
- Có dùng định nghĩa tài nguyên Kubernetes thay cho định nghĩa meter không?
- Có đối chiếu lượng included hoặc cách tính theo thời gian không?

Không chọn công thức chỉ vì môi trường có autoscaling. Trước hết xác định mô hình tài khoản đang áp dụng.

## 8. Custom metrics: xác định pricing model trước khi đếm

Custom metrics hiện có hơn một mô hình cần phân biệt.

### Timeseries/cardinality pricing

Tài liệu cardinality-based mô tả custom metric được nhận diện từ metric name và tổ hợp tag values, gồm host tag; billable usage được tổng hợp theo trung bình các số lượng distinct theo giờ trong tháng. Metrics without Limits có thể làm xuất hiện ingested và indexed volumes riêng. [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Với mô hình này, đếm số metric names thường chưa đủ.

Ví dụ giả định một gauge có bốn tổ hợp thực sự được gửi trong một giờ:

```text
learning.queue_depth{host:a,service:checkout,env:learning}
learning.queue_depth{host:b,service:checkout,env:learning}
learning.queue_depth{host:c,service:checkout,env:learning}
learning.queue_depth{host:d,service:checkout,env:learning}
```

Một tên không có nghĩa chỉ có một timeseries. Đồng thời, đừng mặc định mọi tổ hợp lý thuyết của tags đều tồn tại; đối chiếu tổ hợp được ghi nhận và quy tắc metric type.

### Metric Name pricing

Datadog cũng mô tả mô hình theo unique metric names và datapoint volumes, với các SKUs Metric-Name, Indexed Points và Ingested Points. Nó áp dụng cho hợp đồng dùng Metric Name pricing và khác Timeseries pricing. [Metric Name Pricing](https://docs.datadoghq.com/account_management/billing/metric_name_pricing/).

Không áp câu “tần suất gửi không ảnh hưởng usage metrics” từ một mô hình sang mô hình datapoint-based.

Một dòng kiểm kê cần ghi rõ:

| Cần xác nhận | Ví dụ ghi |
| --- | --- |
| Model | Timeseries hoặc Metric Name theo hợp đồng |
| Meter chính | Indexed custom metrics, metric names hoặc points |
| Meters liên quan | Ingested/indexed theo model đang dùng |
| Aggregation | Theo giờ/tháng và định nghĩa SKU |
| Quy tắc đặc thù | Metric type, cấu hình tags và allowances cần đối chiếu |
| Nguồn | Contract + usage dimension + tài liệu phù hợp |

Bài này không dùng một baseline hoặc hệ số cụ thể để tính phí cho mọi metric. Phải đọc quy tắc của model đang được tài khoản sử dụng.

## 9. Logs: volume ingest khác số indexed events

Hai quantity quan trọng:

| Dimension | Cần đọc bằng đơn vị nào? |
| --- | --- |
| Ingested Logs | Dung lượng log được ingest |
| Indexed Logs | Số log events được index, kèm retention/tier tương ứng |

Tài liệu pricing mô tả ingestion theo GB và indexing theo số events với retention đã chọn. [Log Management Units](https://docs.datadoghq.com/account_management/billing/pricing/#log-management).

Hai dịch vụ có cùng số log events có thể gửi lượng bytes khác nhau. Hai dịch vụ có cùng bytes cũng có thể có số events khác nhau.

Ví dụ giả định:

```text
Nguồn A:
1.000 bản ghi nhỏ.

Nguồn B:
1.000 bản ghi dài hơn nhiều.

Số events có thể bằng nhau.
Dung lượng không nhất thiết bằng nhau.
```

Khi lập danh mục, ghi thêm:

- Standard indexing, Flex hoặc cơ chế lưu/query liên quan.
- Retention của dòng indexed usage.
- Có meter scanning hoặc phân tích bổ sung không?
- Allotment và commitment thuộc dimension nào?
- Index breakdown có thể giúp tìm nguồn phát sinh không?

Log Management Billing mô tả theo dõi indexed log events và usage theo index. [Log Management Billing](https://docs.datadoghq.com/account_management/billing/log_management/).

Nếu dùng Flex Logs, kiểm tra các thành phần storage và compute theo lựa chọn thực tế; không áp toàn bộ cách đọc Standard Indexed Logs cho Flex. Tài liệu Flex mô tả việc tách storage và compute cùng các lựa chọn khác nhau. [Flex Logs](https://docs.datadoghq.com/logs/log_configuration/flex_logs/).

Giảm indexing không tự chứng minh ingestion giảm tương ứng. Cần quan sát đúng meter ở bước dữ liệu liên quan.

## 10. APM và profiling: một trace không phải một đơn vị phí chung

Với APM, cần tách host/resource dimension khỏi span ingestion và span indexing. Tài liệu billing mô tả ingested spans bằng dung lượng GB và indexed spans bằng số spans; tiers/allotments có liên quan theo plan. [APM Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/).

Một danh mục mẫu:

```text
APM resource usage:
Định nghĩa host/task/serverless hoặc model áp dụng.

Ingested span volume:
Đọc đúng bytes/GB của dimension.

Indexed spans:
Đọc số spans được index theo kỳ.

Profiling:
Kiểm tra profiled hosts/containers và bundle nếu dùng.
```

Không lấy số traces trong một màn hình search làm số indexed spans. Một trace có thể chứa nhiều spans; màn hình điều tra cũng có scope và sampling riêng.

Nếu raw telemetry có cả span count và bytes, ghi rõ đang dùng trường nào. Một nhãn gần giống “ingested spans” không đủ để suy ra đơn vị của một API field.

Với Continuous Profiler, phân biệt tài nguyên được profiling với mọi containers đang chạy. Một container không chạy profiler không được xem như cùng loại profiled container chỉ vì ở trên cùng host. [APM and Profiling Notes](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/).

Không mặc định bật APM làm mọi dòng profiling có giá riêng hoặc đều miễn phí. Đối chiếu tier/bundle và các meters thực tế.

## 11. RUM và Session Replay: sessions khác users và page views

Một RUM session là hành trình người dùng, có thể chứa nhiều page views và telemetry. Nó không đồng nhất với một người dùng duy nhất trong tháng. [RUM & Session Replay Billing](https://docs.datadoghq.com/account_management/billing/rum/).

Một danh mục RUM cần xác định:

| Mặt | Câu hỏi |
| --- | --- |
| Ứng dụng | Browser, mobile hay cả hai? |
| Plan/model | Mô hình RUM nào đang dùng? |
| Session meters | Có ingested và indexed/retained sessions riêng không? |
| Replay | Billing dimension và quantity nào liên quan? |
| Sampling/retention | Tác động tới bước nào? |
| Pricing block | Quantity gốc có được hiển thị theo nghìn sessions không? |

RUM without Limits tách session ingestion khỏi indexing/retention. Vì vậy, lượng được giữ lại để điều tra không phải lượng đã ingest. [RUM without Limits](https://docs.datadoghq.com/real_user_monitoring/rum_without_limits/).

Không dùng số replays đang hiển thị để suy toàn bộ RUM usage. Cũng không dùng page views trong công cụ phân tích khác để thay session meter của Datadog.

Khi một người mở nhiều phiên trong các khoảng khác nhau, “một user” và “nhiều sessions” có thể cùng đúng. Danh mục cần định nghĩa meter, không chỉ tên đối tượng kinh doanh.

Nếu có browser và mobile liên quan cùng hành trình, đối chiếu cách SDK và plan xử lý. Không cộng độc lập các màn hình nếu chưa biết đó là các populations riêng hay cùng session được liên kết.

## 12. Synthetic Monitoring: đếm executions, không chỉ test definitions

Một test được tạo có thể chạy nhiều lần theo lịch, locations hoặc CI. Số test definitions không thể thay cho số test runs.

Tài liệu pricing mô tả API test runs và browser test executions với pricing blocks khác nhau. [Synthetic Monitoring Units](https://docs.datadoghq.com/account_management/billing/pricing/#synthetic-monitoring).

Ví dụ kế hoạch giả định:

```text
10 test definitions
Mỗi test chạy mỗi 5 phút
3 locations
30 ngày
```

Nếu chỉ ước lượng các lượt chạy lịch theo những giả định trên:

```text
10 × (24 × 60 / 5) × 3 × 30 = 259.200 lượt chạy theo lịch
```

Đây chưa phải billable quantity đã đối soát. Còn phải xác định loại test, steps, các lần chạy bổ sung và quy tắc đếm được áp dụng.

Datadog có estimated usage metrics cho API và browser test runs; tài liệu cũng lưu ý việc đếm browser runs liên quan số steps. [Synthetic Estimated Usage](https://docs.datadoghq.com/synthetics/guide/monitor-usage/).

Danh mục nên tách:

- API, browser và loại tests khác đang dùng.
- Scheduled executions và CI/manual executions cần theo dõi.
- Locations và frequency như drivers.
- Test run definition/pricing block.
- Các dimensions khác trong plan nếu có.

Driver giải thích tại sao usage tăng; nó không thay thế meter chính thức.


## 13. Database, serverless và các sản phẩm bổ sung

Với Database Monitoring, kiểm tra database hosts và normalized queries theo các dimensions/allowances liên quan. Database host count không phải số SQL statements ứng dụng đã thực thi. [Database Monitoring Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/#database-monitoring).

Với Lambda serverless, tài liệu billing mô tả active functions và invocations, cùng các phần APM liên quan. Không thay chúng bằng APM host count của môi trường VM. [Serverless Billing](https://docs.datadoghq.com/account_management/billing/serverless/).

Một danh mục mở rộng có thể bắt đầu như sau:

| Nhóm đang sử dụng | Những loại meter cần tìm trong tài khoản |
| --- | --- |
| Database Monitoring | Database hosts, normalized queries nếu áp dụng |
| Serverless | Active functions, invocations và các dimensions bổ sung |
| Network | Hosts, devices hoặc flows theo đúng sản phẩm |
| Security/scanning | Đối tượng được bảo vệ hoặc volume được phân tích/quét |
| Observability Pipelines | Volume liên quan pipeline theo dimension đang dùng |
| CI/CD hoặc Code Security | Committers, spans hoặc meters của SKU thực tế |
| Incident Management | Seats hoặc active users theo model |
| AI application observability | Billing dimensions thực tế của sản phẩm/SKU được bật |

Bảng là danh sách việc cần xác minh, không phải công thức billing cho tất cả sản phẩm trong từng nhóm.

Estimated Usage Metrics liệt kê nhiều loại meter như pipeline ingested bytes, scanner scanned bytes, committers hoặc seats. Dùng chúng làm đầu mối, rồi đối chiếu định nghĩa billable của sản phẩm. [Estimated Usage Types](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/#types-of-usage).

Không lấy token usage của nhà cung cấp mô hình AI làm Datadog billable meter nếu chưa có ánh xạ được xác nhận. Tương tự, số commits trong Git không tự bằng billable committers.

Nếu dimension chưa được giải thích đầy đủ, giữ trạng thái pending và ghi câu hỏi. Không biến một đầu mối estimated thành quy tắc hợp đồng.

## 14. Ghi cả cách tổng hợp theo thời gian

Một đơn vị đúng nhưng aggregation sai vẫn tạo báo cáo sai.

| Dạng đo | Ví dụ | Cách đọc cần xác minh |
| --- | --- | --- |
| Count theo giờ | Tài nguyên hiện diện trong giờ | Average, watermark hoặc mô hình thời gian áp dụng |
| Volume phát sinh | Bytes/events trong khoảng | Tổng trên những khoảng không chồng nhau |
| Counter tích lũy MTD | Quantity từ đầu tháng đến nay | Không cộng lại các snapshots MTD |
| Unique theo kỳ | Tên/tài khoản/định danh distinct | Cần đúng định nghĩa unique |
| Capacity/seat | Năng lực hoặc chỗ dùng theo model | Không suy từ số sự kiện |

Ví dụ toán học chỉ để thấy khác biệt:

```text
Ba giá trị count theo ba giờ bằng nhau:
10, 10, 40

Sum của các count:
60

Average của các count:
20

Maximum:
40
```

Chúng không phải ba cách hiển thị tương đương của một quantity. Nếu mỗi count là số tài nguyên cho một giờ, tổng có thể phục vụ tính resource-hours trong điều kiện đã xác định; nó không có nghĩa 60 unique resources.

Ví dụ khác:

```text
MTD snapshot ngày 1: 100 events
MTD snapshot ngày 2: 180 events
```

Không cộng thành 280 events của hai ngày. Snapshot ngày 2 đã bao gồm phần tích lũy trước đó theo định nghĩa MTD.

Khi export dữ liệu, giữ tên cột chỉ rõ hourly increment, hourly count hay cumulative quantity. Không để người phân tích phải đoán từ một cột tên `usage`.

## 15. Host count, host-hours và unique hosts trong tháng

Ba con số thường bị đánh đồng:

| Quantity | Mô tả |
| --- | --- |
| Concurrent/period host count | Số hosts được meter ghi nhận theo khoảng |
| Host-hours | Lượng thời gian hosts đóng góp theo quy tắc |
| Monthly unique host IDs | Số định danh khác nhau thấy trong cả tháng |

Một đội thay một host mỗi giờ có thể có nhiều monthly unique IDs dù số hosts hoạt động đồng thời ổn định. Một snapshot cuối ngày có thể bỏ qua những tài nguyên đã hoạt động và dừng trước đó.

Vì vậy, với host-based products, ghi cả model và cách tổng hợp theo thời gian. Tài liệu Datadog phân biệt HWMP với MHP; không mặc định luôn dùng average hoặc maximum đơn giản. [Host-Based Billing Models](https://docs.datadoghq.com/account_management/billing/pricing/#billing-plans).

Danh mục nên dùng một field:

```text
aggregation_rule:
Đã đối chiếu với model tài khoản.
Không suy từ graph đang mở.
```

Đừng cố tái dựng quantity cuối kỳ chỉ từ Infrastructure List ở thời điểm hiện tại. Danh sách phục vụ vận hành và lịch sử metering có vai trò khác nhau.

Tương tự, lifecycle của một pod không tự định nghĩa lifecycle của host-based meter. Cần map đúng loại resource và sản phẩm.

## 16. Một tài nguyên có thể liên quan nhiều sản phẩm

Một host có thể là nơi chạy Agent, tracing và profiling. Nó có thể xuất hiện trong nhiều nhóm usage có ý nghĩa khác nhau.

Điều cần tránh:

```text
Infra hosts + APM hosts + profiled hosts
= tổng số máy vật lý
```

Phép cộng đó trộn các dimensions sản phẩm. Nó không tạo ra một inventory máy mới và cũng chưa chứng minh bị tính trùng sai.

Ngược lại, cùng một host được nhìn thấy qua Agent và một integration có thể cần được nhận diện đúng để tránh hiểu nhầm nhiều nguồn là nhiều hosts. Billing documentation mô tả trường hợp Agent và cloud VM được đếm là một instance trong phạm vi host billing tương ứng. [Host Counting](https://docs.datadoghq.com/account_management/billing/#hosts).

Một bảng đối chiếu có thể ghi:

| Resource | Product dimension | Quan hệ |
| --- | --- | --- |
| Host mẫu A | Infrastructure Hosts | Theo dõi hạ tầng |
| Host mẫu A | APM Hosts | Theo dõi tracing theo model |
| Host mẫu A | Profiled resources | Profiling nếu bật |
| Dữ liệu từ A | Logs ingestion/indexing | Usage dữ liệu khác đơn vị |

Giữ các dòng riêng và đối chiếu bundle/allotment. Không tự kết luận “một host chỉ có thể liên quan một dòng phí”, cũng không mặc định mọi dòng đều tạo phí bổ sung.

Mục tiêu của kiểm kê là hiểu meter nào đo điều gì.

## 17. Commitment và allotment không đổi tên đơn vị gốc

Một commitment là phần điều khoản về quantity hoặc chi tiêu; allotment là lượng được bao gồm theo quy tắc của plan. Chúng ảnh hưởng cách tính phí nhưng không làm quantity phát sinh biến mất khỏi All usage.

Ví dụ giả định:

```text
Indexed logs thực tế:
Một lượng events đã được index.

Allotment/commitment:
Một lượng thuộc điều khoản đang áp dụng.

On-demand:
Phần cần xác định theo cách tính của model.
```

Không ghi `usage = 0` chỉ vì chưa có on-demand trong view đang xem.

Cũng không suy rằng giảm usage xuống dưới một commitment lập tức giảm tổng phí cam kết tương ứng. Cần phân biệt lượng dùng, phần vượt và điều khoản. Tài liệu Log Management Billing minh họa sự khác nhau giữa lượng indexed events và monthly commitment. [Log Commitments](https://docs.datadoghq.com/account_management/billing/log_management/).

Trong danh mục, nên có các cột riêng:

```text
Observed usage:
Billable usage view:
Included/allotment:
Commitment:
On-demand quantity:
Price basis source:
```

Không điền một allowance nhớ từ gói mặc định vào một tài khoản dùng điều khoản khác.

Các đơn vị cũng có thể khác giữa màn hình và pricing block. Giữ quantity gốc, hệ số hiển thị và đơn vị của commitment để có thể so sánh đúng.

## 18. Estimated usage phục vụ phát hiện sớm

Estimated usage metrics giúp quan sát gần thời gian thực, nhưng tài liệu Datadog lưu ý chúng không luôn khớp billable usage. [Estimated Usage Metrics](https://docs.datadoghq.com/account_management/billing/usage_metrics/estimated_usage_metrics/).

Vì vậy, sử dụng chúng để:

- Phát hiện một nguồn đang tăng.
- Theo dõi tác động một thay đổi.
- Tìm phạm vi đội/service liên quan khi được hỗ trợ.
- Đặt câu hỏi điều tra trước khi kỳ billing hoàn tất.

Không dùng một graph estimated như chứng từ thay cho số đã đối soát.

Một hàng dữ liệu có thể ghi:

```text
quantity_type: estimated
dimension: tên đã đối chiếu
unit: đơn vị đã đọc từ metric/schema
window: cửa sổ
source_updated_at: thời điểm có dữ liệu
limitation: chưa phải billable quantity cuối kỳ
```

Khi sử dụng metric, cần biết metric type và cách query phù hợp. Một space aggregation để cộng các groups không thay thế phép tổng hợp theo thời gian hoặc quy tắc billing tháng.

Nếu graph tăng sau deploy, trước hết kiểm tra quantity và đơn vị của graph. Một metric đo bytes tăng không trực tiếp cho biết số indexed events tăng cùng tỷ lệ.

## 19. Usage cập nhật chậm cần một mốc hoàn chỉnh

Usage Metering API có dữ liệu hourly/daily/monthly; tài liệu hiện mô tả dữ liệu có thể trễ tới 72 giờ. [Usage Metering](https://docs.datadoghq.com/api/latest/usage-metering/).

Vì vậy, một số 0 hoặc mức thấp ở cuối cửa sổ có thể là dữ liệu chưa cập nhật.

Một bản ghi cần ít nhất hai mốc:

```text
Data period:
Khoảng thời gian quantity mô tả.

Captured at:
Thời điểm người dùng lấy số liệu.

Data complete through:
Mốc hoàn chỉnh đã biết hoặc mức trễ cần tính đến.
```

Không kết luận một thay đổi vừa triển khai đã giảm billable usage chỉ từ phần ngày hiện tại còn thiếu.

Khi so sánh hai giai đoạn:

1. Dùng cùng loại nguồn và view.
2. Chọn cửa sổ có mức hoàn chỉnh phù hợp.
3. Giữ timezone và ranh giới kỳ nhất quán.
4. Xem thay đổi model, retention hoặc plan có nằm giữa hai kỳ không.
5. Ghi giới hạn của phép so sánh.

Estimated metrics và delayed billing reports có thể cùng hữu ích vì phục vụ hai câu hỏi khác nhau. Không ép chúng khớp tức thời rồi xem khác biệt là lỗi thu thập.

## 20. Parent, child organization và attribution

Một danh mục có thể tổng hợp nhiều organizations, nhưng phải giữ phạm vi rõ.

Ví dụ:

```text
Parent overall:
Đã gồm usage các child theo view được chọn.

Child A:
Usage của A.

Child B:
Usage của B.
```

Không cộng parent overall với child A và B một lần nữa nếu các quantities đã bao gồm nhau.

Plan & Usage và Usage Details có các khả năng xem multi-org theo phạm vi tài khoản. [Plan & Usage Reports](https://docs.datadoghq.com/account_management/plan_and_usage/#usage-reports).

Usage Attribution hỗ trợ phân rã một số usage theo tags, nhưng không phải mọi sản phẩm đều hỗ trợ cùng cách attribution. [Usage Attribution](https://docs.datadoghq.com/account_management/billing/usage_attribution/).

Ghi riêng:

| Trường | Ý nghĩa |
| --- | --- |
| Meter quantity | Số lượng theo nguồn sản phẩm |
| Organization scope | Nơi quantity phát sinh/tổng hợp |
| Attribution rule | Cách phân bổ cho đội/service |
| Coverage | Phần có tags, thiếu tags hoặc không hỗ trợ |
| Allocation limitation | Phần chưa phân bổ đáng tin cậy |

Một lượng usage chưa gắn team không phải usage bằng 0. Đó là phần chưa phân bổ, cần owner hoặc cách xử lý rõ ràng.

Cũng không coi phần trăm usage của một đội là phần trăm mọi loại chi phí của organization. Bundle, commitment và nhiều đơn vị khác nhau có thể khiến ánh xạ cần thêm quy tắc.

## 21. Đặt tên cột để người khác không suy sai

Tránh các cột chung:

```text
Product | Usage | Cost
```

Nếu phải giữ gọn, ít nhất dùng:

```text
Product / Dimension
Quantity
Unit
Period
Aggregation
Scope
View
Model
Source
Owner
Status
```

Ví dụ tên cột rõ:

| Tên mơ hồ | Tên nên dùng theo ngữ cảnh |
| --- | --- |
| Hosts | Hourly infrastructure host count |
| Logs | Ingested log bytes in period |
| Spans | Indexed span count in period |
| Metrics | Indexed custom timeseries theo model |
| Sessions | Ingested RUM sessions theo plan |
| Tests | API test runs theo định nghĩa đã xác nhận |
| Users | Seats hoặc active users theo SKU |

Không gắn một tên gọn rồi để toàn bộ ý nghĩa trong trí nhớ người tạo. Danh mục thường được người khác dùng để dự báo, điều tra hoặc báo cáo sau đó.

Một dòng đang pending nên được nhận diện ngay, không chỉ bằng một ghi chú ở cuối file.

## 22. Ví dụ danh mục cho một tổ chức học tập

Giả sử `learning-org` đã xác nhận đang dùng Infrastructure, custom metrics theo Timeseries pricing, logs, APM và Synthetic Monitoring.

Bảng này chỉ minh họa cấu trúc, không phải usage thực tế:

| Product/dimension | Quantity cần lấy | Unit | Cách đọc |
| --- | --- | --- | --- |
| Infrastructure Hosts | Đọc từ usage cùng model đã xác nhận | Hosts/host-hours theo model | Không thay bằng snapshot VM |
| Indexed Custom Metrics | Distinct series theo giờ và tổng hợp tháng | Custom timeseries | Model Timeseries đã được xác nhận |
| Ingested Logs | Volume trong kỳ | Bytes/GB theo nguồn | Tách khỏi indexed event count |
| Indexed Logs | Events theo retention/tier | Events | Giữ retention trong dòng |
| APM resource usage | Quantity theo model môi trường | Host/task hoặc meter áp dụng | Không trộn với spans |
| APM ingested volume | Dung lượng spans ingest | Bytes/GB | Không thay bằng trace count |
| APM indexed spans | Spans được index trong kỳ | Spans | Đối chiếu allowance |
| Synthetic API runs | Executions trong kỳ | Test runs | Không đếm test definitions |

Sau đó, giả sử phát hiện RUM đang trial. Thêm các dòng RUM phù hợp, đánh dấu trial và kiểm tra các meters liên quan. Không sửa tất cả quantities thành billable chỉ vì chúng đã được thêm vào bảng.

Nếu hợp đồng custom metrics chuyển sang Metric Name pricing, cần cập nhật model và các dòng names/points phù hợp cho kỳ áp dụng. Không chỉ đổi label mà giữ công thức Timeseries cũ.

Một danh mục được duy trì phải phản ánh thay đổi của sản phẩm và hợp đồng, không chỉ trạng thái lúc tạo lần đầu.

## 23. Xử lý một meter chưa hiểu

Giả sử có một dòng mới mang tên sản phẩm hoặc SKU chưa quen.

Không đoán unit từ tên. Tạo một mục xác minh:

```text
Tên hiển thị:
Mã dimension/SKU nếu có:
Sản phẩm:
Organization/kỳ:
Quantity đang thấy:
Unit hiển thị:
Nguồn:
Câu hỏi chưa rõ:
Người xác minh:
Ngày dự kiến cập nhật:
```

Các câu hỏi tốt:

- Quantity là count, bytes, thời gian hay capacity?
- Nó là increment hay MTD cumulative?
- Có bao gồm trial hoặc non-billable usage không?
- Là một dimension độc lập hay dòng con của dòng tổng?
- Giá áp dụng trên một đơn vị hay một block?
- Có thay đổi model trong kỳ không?
- Có nguồn detail/API nào xác nhận định nghĩa không?

“Chưa xác minh” là trạng thái thông tin hợp lệ. Nó tốt hơn một con số chính xác về hình thức nhưng sai ý nghĩa.

Sau khi xác minh, ghi lại bằng chứng và điều kiện áp dụng. Nếu vấn đề là điều khoản riêng của tài khoản, lưu phần cần thiết ở nơi có quyền phù hợp thay vì công khai toàn bộ hợp đồng.

## 24. Sai lầm làm hỏng danh mục usage

| Sai lầm | Cách sửa |
| --- | --- |
| Một dòng cho toàn bộ Datadog | Tách product và billing dimensions |
| Đơn vị chung là “data” | Ghi bytes, events, spans, sessions hoặc đơn vị thật |
| Đếm máy thay mọi loại host-based usage | Đối chiếu resource definition và model |
| Mọi custom metrics đều theo cardinality | Xác nhận Timeseries hay Metric Name pricing |
| Cộng snapshots MTD | Dùng cumulative quantity hoặc increments phù hợp |
| Dùng số trace thay spans/GB | Đọc đúng meter |
| Dùng page views thay RUM sessions | Giữ định nghĩa session của sản phẩm |
| Đếm test definitions | Đối chiếu executions và run definition |
| Gộp logs ingest với indexing | Giữ dimensions và units riêng |
| Trial usage bằng paid usage | Giữ trạng thái trial và view |
| Dữ liệu cuối cửa sổ thấp nghĩa là đã giảm | Kiểm tra độ trễ cập nhật |
| Parent total cộng thêm child totals | Tránh cộng phạm vi đã bao gồm nhau |
| Không có tag team nghĩa là không có usage | Giữ phần unallocated |
| Không có on-demand nghĩa là không có phí | Đối chiếu commitment/allowance |
| Bất kỳ graph usage nào cũng là hóa đơn | Ghi loại nguồn và mức hoàn chỉnh |

Mỗi sửa đổi bắt đầu từ việc làm rõ định nghĩa, trước khi quyết định tối ưu thu thập.

## 25. Bài thực hành lập danh mục các sản phẩm đang dùng

### Bước 1 — Chọn phạm vi

Ghi organization/site, kỳ quan sát, nguồn quyền đọc và owner danh mục. Nếu là multi-org, nêu rõ tổng hợp hay từng child.

### Bước 2 — Liệt kê sản phẩm và trạng thái

Dùng nguồn usage, plan và trial có sẵn. Phân biệt:

```text
Có usage
Có cấu hình nhưng chưa thấy usage
Đang trial
Có commitment/SKU
Chưa xác minh
```

Không cần thay plan, bật sản phẩm hoặc gửi thêm dữ liệu để thực hiện bước này.

### Bước 3 — Tách meters

Với mỗi sản phẩm, ghi mọi dimension cần theo dõi. Đọc cả đơn vị, aggregation, scope và model.

Nếu có logs, thử phân biệt volume ingest với indexed events. Nếu có metrics, xác định pricing model trước khi ghi công thức đếm.

### Bước 4 — Đối chiếu một quantity

Chọn một meter có dữ liệu đủ hoàn chỉnh. Ghi quantity, unit, period và view từ nguồn gốc.

Giải thích vì sao không được thay nó bằng một operational count gần giống.

### Bước 5 — Ghi phần chưa rõ

Mọi dòng chưa xác nhận cần có câu hỏi và người xử lý, không điền 0 hoặc lấy quy tắc từ tài khoản khác.

### Bước 6 — Bàn giao danh mục

Một bàn giao dùng được có:

```text
Danh sách sản phẩm và trạng thái:
Các billing dimensions:
Units và quy tắc tổng hợp:
Pricing models đã xác nhận:
Nguồn/kỳ/mốc dữ liệu:
Owner:
Các mục pending:
Thời điểm xem lại:
```

Bài thực hành đạt mục tiêu khi mỗi sản phẩm thực sự trong phạm vi đều có meters được giải thích rõ, hoặc phần chưa rõ được ghi nhận để xác minh có trách nhiệm.
