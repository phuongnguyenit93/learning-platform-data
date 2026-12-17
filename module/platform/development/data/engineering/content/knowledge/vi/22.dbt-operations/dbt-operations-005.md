# Theo dõi thời gian chạy, lỗi, lượng dữ liệu và chi phí truy vấn

## 1. Theo dõi để biết việc gì xảy ra và cần sửa ở đâu

Một job dbt chậm có thể do SQL đọc nhiều dữ liệu hơn, warehouse đang chờ tài nguyên, một nhánh DAG kéo dài hoặc runner mất thời gian trước khi gửi query. Một lần build thành công cũng có thể xử lý thiếu ngày dữ liệu, tạo bảng rỗng hoặc làm chi phí tăng mạnh.

Bởi vậy, một màn hình chỉ có “success/fail” và tổng thời gian là chưa đủ để vận hành. Cần liên kết:

- Công việc nghiệp vụ và lần chạy logic.
- Những attempt, invocation và node thực sự đã thực hiện.
- Các query/job tương ứng trong nền tảng dữ liệu.
- Phạm vi đầu vào, đầu ra và các kiểm tra chất lượng.
- Đơn vị tiêu thụ tài nguyên, cách tính chi phí và phạm vi chưa được quy thuộc.

Mục tiêu của bài là xây một cách đo có định nghĩa rõ, tránh cộng trùng, phân biệt không có dữ liệu với giá trị 0 và điều tra hồi quy bằng bằng chứng phù hợp.

Ví dụ dùng telemetry tổng hợp tự chứa. Các con số giá trong bài là giả định để học cách tính, không phải bảng giá hiện tại của một nhà cung cấp. SQL minh họa có thể dùng một kho telemetry PostgreSQL; ví dụ query history theo BigQuery, Snowflake hoặc Spark phải được điều chỉnh theo nền tảng, quyền và phiên bản thực tế.

## 2. Xác định cấp độ quan sát và khóa nối

### 2.1. Một lịch chạy có thể tạo nhiều lần thực thi

| Cấp độ | Định danh minh họa | Ý nghĩa |
|---|---|---|
| Công việc nghiệp vụ | daily_usage | Sản phẩm/luồng cần được cập nhật |
| Run logic | R101 | Một ý định xử lý kỳ và bộ input cụ thể |
| Attempt điều phối | R101-A1 | Một lần thử thực hiện run logic |
| dbt invocation | I101 | Một lần gọi lệnh dbt |
| dbt node | model.usage_ops.fct_usage | Model/test/tài nguyên trong project |
| Query/job | Q103 | Một câu lệnh hoặc job tại nền tảng |
| Publication | PUB101 | Bộ đầu ra đã được chấp nhận/công bố |

Một attempt có thể gọi freshness, build và test riêng, tạo nhiều invocation. Một model có thể thực thi nhiều query như tạo bảng tạm, merge, grants hoặc kiểm tra metadata.

Không dùng tên model làm khóa duy nhất của telemetry. Một model chạy hằng ngày sẽ có nhiều bản ghi, mỗi lần có input và trạng thái khác nhau.

### 2.2. Khóa nối cần đủ môi trường và phạm vi nền tảng

Query ID có thể chỉ duy nhất trong một project/account/location hoặc phạm vi cụ thể. Một bảng query telemetry nên có khóa gồm hệ thống và phạm vi cần thiết, chẳng hạn:

```text
platform + account_or_project + location + query_id
```

Liên kết tới dbt cần ít nhất invocation_id và node_unique_id khi có bằng chứng đó. Run logic/attempt của orchestrator nên được giữ riêng, không thay thế invocation ID mà dbt sinh.

Một query phụ trợ có thể chưa gắn node. Ghi nó vào nhóm invocation/overhead chưa quy thuộc, không tự bịa node chỉ để mọi dòng đều có tên model.

### 2.3. Mỗi chỉ số phải có grain, đơn vị và nguồn

Một định nghĩa tốt có dạng:

```text
Tên: invocation_wall_seconds
Grain: một dbt invocation
Đơn vị: giây
Nguồn: thời điểm bắt đầu/kết thúc của invocation
Điều kiện: chỉ invocation đã kết thúc hoặc đo running riêng
Không bao gồm: thời gian chờ nguồn trước invocation
```

Tương tự, bytes_processed, rows_affected, output_row_count và billed_cost cần các định nghĩa khác nhau. Cùng một tên “rows” hoặc “cost” cho nhiều nghĩa sẽ làm dashboard sai từ lớp thu thập.

## 3. Các nguồn bằng chứng cần phối hợp

### 3.1. Artifact và logs của dbt

run_results.json có thông tin của một invocation, gồm elapsed_time và các kết quả node với trạng thái, execution_time, timing và adapter_response theo khả năng adapter. Nó không tự là một hóa đơn chi phí và không phải danh sách mọi node của toàn project. [Tài liệu run results](https://docs.getdbt.com/reference/artifacts/run-results-json).

Manifest bổ sung metadata như tên tài nguyên, cấu hình, đường dẫn và quan hệ phụ thuộc. Nối theo unique_id và dùng artifact đúng revision/phiên bản. [Tài liệu manifest](https://docs.getdbt.com/reference/artifacts/manifest-json).

Structured logs giúp hiểu tiến trình, sự kiện, lỗi và các khoảng chờ. Schema/log format khác nhau giữa các engine/phiên bản; không parse một chuỗi text bằng vị trí ký tự rồi coi đó là giao diện ổn định. [Tài liệu logs](https://docs.getdbt.com/reference/global-configs/logs).

### 3.2. Orchestrator bổ sung phần ngoài lệnh dbt

Cần lấy từ runner/orchestrator:

- Thời điểm yêu cầu/scheduled time.
- Thời gian chờ nguồn, hàng đợi worker và khởi tạo môi trường.
- Attempt/retry, lý do retry và backoff.
- Lệnh, selector, target và revision được thực hiện.
- Timeout/cancellation hoặc worker bị dừng.
- Thời điểm validation/publication/consumer hoàn tất.

Nếu đo từ lúc schedule tới lúc dashboard sẵn sàng, đó là latency sản phẩm, khác với elapsed_time của dbt.

### 3.3. Query history bổ sung công việc của engine

Nền tảng có thể cung cấp query/job ID, thời gian tạo/bắt đầu/kết thúc, queue, execution, bytes, slot time, rows, lỗi và các thông tin khác.

Không phải adapter_response luôn có đủ mọi query ID hoặc số liệu. Khi cần, dùng query comments, labels/tags, session metadata và nguồn query history được hỗ trợ để liên kết.

BigQuery JOBS có metadata job, DML statistics, bytes và tài nguyên tương ứng; phạm vi, location và quyền truy vấn phải đúng. [Tài liệu BigQuery JOBS](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs).

Snowflake QUERY_HISTORY có các thành phần thời gian và thông tin thực thi theo cơ chế của nền tảng. Nó không đồng nghĩa mọi dòng đều có một giá tiền hóa đơn hoàn chỉnh. [Tài liệu Snowflake QUERY_HISTORY](https://docs.snowflake.com/en/sql-reference/account-usage/query_history).

### 3.4. SQL/schema không giống nhau giữa mọi nơi

Một bảng telemetry chuẩn hóa là lớp của tổ chức. Nó cần ánh xạ có tài liệu từ từng nguồn:

| Trường chuẩn | Ví dụ nguồn có thể cung cấp | Điều cần giữ |
|---|---|---|
| elapsed_ms | Tổng thời gian query/job | Đơn vị và phần thời gian được bao gồm |
| queue_ms | Một hoặc nhiều loại chờ | Không cộng các thành phần trùng nhau |
| processed_bytes | Dữ liệu xử lý | Không đổi thành billed bytes nếu khác nghĩa |
| billed_bytes | Dữ liệu tính phí theo cơ chế tương ứng | Nullable khi không áp dụng |
| affected_rows | Thống kê DML | Không xem là tổng số dòng đích |
| resource_usage | slot-ms, executor time, credits | Đơn vị riêng và phương thức đo |
| cost_amount | Billing/allocation/estimate | Currency, method và phiên bản giá/chính sách |

Giữ cả dữ liệu raw và cờ/phiên bản phép chuẩn hóa cần thiết để điều tra. Không sửa trường không có thành 0 chỉ để các biểu đồ dễ cộng.

## 4. Fixture thời gian: một run có nhánh song song

### 4.1. DAG và timeline R101

R101 xử lý một bộ input bất biến ngày nghiệp vụ 10/11/2026. Mọi mốc sau là UTC.

```text
stg_events ──┐
             ├→ fct_usage → mart_daily_usage → test_mart_balance
dim_accounts ┘
```

Invocation I101 bắt đầu 07:00:00 và kết thúc 07:07:30, wall time **450 giây**.

| Node | Bắt đầu | Kết thúc | Khoảng node đo được |
|---|---|---|---:|
| stg_events | 07:00:20 | 07:01:20 | 60 giây |
| dim_accounts | 07:00:20 | 07:01:50 | 90 giây |
| fct_usage | 07:01:50 | 07:04:50 | 180 giây |
| mart_daily_usage | 07:04:50 | 07:06:50 | 120 giây |
| test_mart_balance | 07:06:50 | 07:07:20 | 30 giây |

20 giây trước node đầu và 10 giây sau node cuối là overhead invocation được quan sát trong fixture.

Tổng khoảng node là `60 + 90 + 180 + 120 + 30 = 480` giây. Nó lớn hơn wall time vì hai node đầu chạy chồng nhau 60 giây. Không báo “dbt tốn 480 giây thực tế” khi người dùng chờ invocation 450 giây.

Các khoảng trong fixture là số đo đã chuẩn hóa để học cách đọc timeline. Khi lấy artifact thật, phải kiểm tra ý nghĩa execution_time/timing của phiên bản thay vì mặc định mọi trường có cùng ranh giới.

### 4.2. Đường phụ thuộc quan trọng

Đường dim_accounts→fct_usage→mart→test có tổng 420 giây. Cộng 30 giây overhead được định nghĩa cho fixture cho wall 450 giây.

stg_events hoàn tất sớm hơn dim_accounts. Giảm nó từ 60 xuống 30 giây có thể không làm invocation ngắn hơn nếu dim_accounts vẫn là đầu vào chậm hơn.

Ngược lại, giảm fct_usage trên đoạn nối tiếp có thể giúp đường chính ngắn hơn nếu các điều kiện khác giữ nguyên.

Thêm threads chỉ hỗ trợ những công việc có thể chạy độc lập. Nó không cho mart chạy trước fact và cũng có thể làm queue/chi phí tăng do cạnh tranh tài nguyên.

### 4.3. Thời gian node khác thời gian query

Một node có thể có:

- Compile/Jinja hoặc metadata.
- Chờ query được engine nhận và cấp tài nguyên.
- Thực thi nhiều câu SQL.
- Chờ khóa, retry hoặc commit.
- Thực hiện các bước materialization/hook liên quan.

Không lấy node execution_time trừ một trường queue bất kỳ rồi gọi phần còn lại là CPU. Các nguồn thời gian có ranh giới, độ phân giải và phần chồng lấp khác nhau.

Chỉ phân rã khi biết các thành phần đo là không chồng lấp và cùng đối tượng. Với nhiều query song song trong node, tổng query elapsed cũng không bằng thời gian node.

## 5. Fixture query và lượng dữ liệu

### 5.1. Sáu query được quy thuộc cho năm node

Trong fixture, engine dùng cơ chế tính phí quét dữ liệu giả định. Đơn vị dữ liệu là TiB, với `1 TiB = 2^40 bytes`.

| Query | Node | Loại | Billed TiB giả định |
|---|---|---|---:|
| Q101 | stg_events | Tạo relation staging | 0.10 |
| Q102 | dim_accounts | Dựng dimension | 0.05 |
| Q103 | fct_usage | Chuẩn bị tập đầu vào | 0.80 |
| Q104 | fct_usage | Áp dụng vào đích | 1.20 |
| Q105 | mart_daily_usage | Tổng hợp | 0.40 |
| Q106 | test_mart_balance | Đối chiếu | 0.05 |

Bảng chỉ gồm các leaf query được tính một lần trong fixture. Không có một dòng script cha cộng thêm toàn bộ con.

Tổng là **2.60 TiB**. Fact có hai query, tổng **2.00 TiB**. Nếu join query với node rồi sum node duration trên mỗi query, fact 180 giây sẽ bị cộng hai lần. Phải tổng hợp đúng grain trước khi nối.

### 5.2. Những con số dòng của cùng run có nghĩa khác nhau

R101 có:

```text
Input events trong snapshot:          1000000 dòng
Output fct_usage:                      100000 dòng
Output mart_daily_usage:                    1 dòng
DML affected rows của một statement:    20000 dòng
Data test failing rows:                      0 dòng
```

Không con số nào có thể thay con số khác:

- Output 1 dòng của mart vẫn có thể đòi hỏi quét nhiều dữ liệu.
- DML affected 20000 không có nghĩa bảng đích chỉ có 20000 dòng.
- Test 0 dòng vi phạm không có nghĩa nguồn có 0 dòng.
- Nếu adapter trả rowcount=-1 khi không xác định được, đó không phải âm một dòng dữ liệu.

Nguồn input/output counts cần có phạm vi, cutoff và thời điểm đo. Không so count của bảng đang thay đổi với bytes của một snapshot cũ rồi suy hiệu quả.

### 5.3. R102 có cùng lượng nghiệp vụ nhưng tài nguyên tăng

R102 được so trong điều kiện đã ghi nhận tương đương với R101: cùng kỳ/phạm vi, cùng input 1000000 events, cùng output fact 100000 dòng và cùng nhóm tài nguyên warehouse cho mục đích fixture.

| Chỉ số | R101 | R102 |
|---|---:|---:|
| Invocation wall | 450 giây | 900 giây |
| Khoảng node fct_usage | 180 giây | 600 giây |
| Queue được quy thuộc cho các query fact | 20 giây | 300 giây |
| Billed data toàn run | 2.60 TiB | 10.40 TiB |
| Output fact | 100000 dòng | 100000 dòng |

Wall tăng 2 lần, lượng billed data tăng 4 lần. Queue tăng là một tín hiệu, nhưng chưa chứng minh toàn bộ chậm do queue; cũng chưa chứng minh một lỗi filter cụ thể chỉ từ bảng này.

Cần xem SQL, query plan/profile, phạm vi quét, concurrency, cache và điều kiện hạ tầng. Hai chỉ số cùng tăng không tự xác lập một nguyên nhân duy nhất.

### 5.4. Chuẩn hóa theo workload có ích nhưng có giới hạn

R101 tiêu thụ 2.60 TiB cho 1 triệu input events; R102 là 10.40 TiB cho cùng số lượng.

Có thể dùng chỉ số TiB trên một triệu event trong nhóm so sánh tương thích. Tuy nhiên event count bằng nhau chưa chứng minh dữ liệu có cùng kích thước, phân bố khóa, partition, skew hoặc lịch sử đích.

Một run backfill 30 ngày không nên được so thẳng với incremental 1 ngày rồi cảnh báo chỉ vì tổng bytes cao hơn. Phải gắn workload_mode và phạm vi vào baseline.


## 6. Chi phí: số đo, phép quy thuộc và hóa đơn

### 6.1. Ghi rõ loại chi phí đang được hiển thị

Một dashboard nên phân biệt ít nhất các lớp sau:

| Lớp | Ví dụ | Cách diễn giải |
|---|---|---|
| Usage đo được | 2.60 TiB billed; 800000 slot-ms | Đơn vị nền tảng báo, chưa chắc là tiền |
| Chi phí được quy thuộc | Một phần compute credits gắn query | Theo phương pháp quy thuộc của nguồn |
| Chi phí ước tính | TiB nhân đơn giá giả định | Phụ thuộc giá, phạm vi và giả định |
| Chi phí phân bổ nội bộ | Chia shared capacity theo chính sách | Dùng để quản trị, không phải giá riêng do engine lập hóa đơn |
| Chi phí đã đối soát | Billing export/hóa đơn theo kỳ | Có thể gồm hạng mục ngoài các query dbt |

Các trường tiền cần currency, cost_method, rate_version, thời điểm hiệu lực và phạm vi bao gồm. Không cộng USD với VND; không cộng một estimate với cùng khoản đã xuất hiện trong billing thực tế.

### 6.2. Tính ví dụ bằng đơn giá giả định

Trong toàn bộ các phép tính tiếp theo, giả định:

- Mọi TiB trong fixture thuộc cùng loại usage được tính phí.
- Đơn giá học tập cố định là **4 USD/TiB**.
- Không có miễn phí, chiết khấu, thuế hay hạng mục bổ sung.
- Các số TiB đã là số billed cuối cùng của fixture.

Đây là mô hình tính minh họa, không phải giá của BigQuery, Snowflake hay Spark.

```text
R101:  2.60 TiB × 4 USD/TiB = 10.40 USD
Fact:  2.00 TiB × 4 USD/TiB =  8.00 USD
R102: 10.40 TiB × 4 USD/TiB = 41.60 USD
```

Fact chiếm khoảng `2.00 / 2.60 = 76.92%` lượng billed data R101. Nó là nơi đáng điều tra, nhưng tỷ lệ cao tự nó không chứng minh query viết sai.

Không lấy bytes_processed nhân đơn giá nếu mô hình tính phí cần billed_bytes. Cũng không dùng công thức này cho shared capacity chỉ vì hệ thống có một cột bytes.

### 6.3. Đọc chỉ số theo nền tảng

**BigQuery.** Tách total_bytes_processed, total_bytes_billed, cache_hit và total_slot_ms. Bytes không tự trở thành khoản tiền của capacity billing. Khi tổng hợp JOBS cho multi-statement script, loại dòng SCRIPT cha theo hướng dẫn của nguồn để không cộng lại số liệu con. Một số thống kê có thể bị thiếu do cơ chế bảo mật. Kiểm tra định nghĩa trường theo phiên bản; total_slot_ms hiện mô tả lần thực thi cuối, không bao gồm các retry trước đó bên trong job. [Định nghĩa trường và lưu ý tổng hợp JOBS](https://docs.cloud.google.com/bigquery/docs/information-schema-jobs).

**Snowflake.** QUERY_ATTRIBUTION_HISTORY cung cấp compute credits được quy thuộc cho query, không bao gồm toàn bộ idle warehouse và các hạng mục như storage, transfer, cloud services hoặc serverless. Nguồn có độ trễ và ngoại lệ phạm vi, nên bản ghi chưa xuất hiện không có nghĩa query miễn phí. Đối chiếu với metering/billing cùng kỳ, giữ phần chưa quy thuộc riêng; không ép tổng query thành hóa đơn bằng một phép nhân tùy ý. [Phạm vi của query attribution](https://docs.snowflake.com/en/sql-reference/account-usage/query_attribution_history).

**Spark.** Theo dõi application/attempt, SQL execution, job, stage và task theo khả năng tích hợp. Web UI và event logs/History Server giúp giữ bằng chứng sau khi application kết thúc. [Tài liệu giám sát Spark](https://spark.apache.org/docs/latest/monitoring.html). Khi điều tra, xem các dấu hiệu như shuffle, spill, task chậm bất thường, retry và executor mất. Executor time hoặc shuffle bytes không tự là tiền; muốn ước tính phải có dữ liệu sử dụng cluster, đơn giá và phương pháp phân bổ driver/shared/idle rõ ràng.

Vì cách đo khác nhau, không so một query Snowflake theo credits với một query Spark theo giây rồi kết luận bên nào rẻ hơn. Phải đưa về cùng phạm vi công việc và một mô hình chi phí có tài liệu.

### 6.4. Retry vẫn tiêu thụ tài nguyên

Run logic **R103** là tình huống độc lập, dùng cùng bộ input và cùng quy tắc giá giả định. Nó có hai attempt:

| Attempt | Invocation | Kết quả | Query và billed TiB đã xác nhận |
|---|---|---|---|
| R103-A1 | I103A | Thất bại trước publication | Q301 thành công: 0.10; Q302 thất bại: 0.55 |
| R103-A2 | I103B | Build và validation thành công | Sáu query Q311–Q316, tổng 2.60 |

Trong fixture này, Q302 thất bại **vẫn có 0.55 billed TiB theo nguồn usage**. Không suy từ đây rằng mọi loại lỗi ở mọi nền tảng đều bị tính phí; phải dùng quy tắc và bản ghi thực tế.

```text
Attempt A1: (0.10 + 0.55) × 4 =  2.60 USD
Attempt A2:  2.60 × 4         = 10.40 USD
Run R103:   3.25 × 4         = 13.00 USD
```

Chi phí attempt thất bại bằng 20% tổng chi phí R103. Nếu chỉ hiển thị attempt thành công, dashboard bỏ sót 2.60 USD. So với một lần thành công tiêu thụ 2.60 TiB, tổng usage R103 cao hơn 25%.

R103 có eventual success, nhưng first-attempt success bằng false. Hai thông tin cần cùng tồn tại để đội vận hành thấy hệ thống đang phụ thuộc vào retry.

Không retry mù một thao tác có thể đã commit. Trước khi chạy lại, xác định trạng thái đích, cơ chế idempotency và phạm vi xử lý; nếu không, attempt sau có thể nhân đôi dữ liệu dù chi phí được đo đúng.

## 7. Liên kết dbt với query mà không đoán từ tên SQL

### 7.1. Giữ mapping invocation và attempt từ lúc khởi chạy

Orchestrator tạo run/attempt ID rồi ghi mapping sau:

```text
environment=prod
job=daily_usage
logical_run_id=R103
attempt_id=R103-A2
dbt_invocation_id=I103B
code_revision=<revision thực tế>
input_snapshot=<snapshot hoặc cutoff thực tế>
```

I103B là tên rút gọn của fixture; triển khai thật lưu nguyên invocation ID do dbt tạo. Nếu attempt gọi nhiều lệnh dbt, mỗi invocation có một mapping riêng.

Mapping cần được lưu bền vững. Giữ nó trong bộ nhớ runner rồi mất cùng pod sẽ làm các query sau đó khó quy thuộc khi artifact không được upload.

### 7.2. Query comments, labels và tags là bằng chứng bổ sung

dbt có query-comment và cho phép cấu hình comment động. Comment mặc định có metadata như target và node ID. Vị trí comment có thể khác theo adapter; cần kiểm tra nó còn tồn tại trong query history thật. [Cấu hình query-comment](https://docs.getdbt.com/reference/project-configs/query-comment).

Một payload telemetry do tổ chức thiết kế có thể mang:

```json
{
  "app": "dbt",
  "environment": "prod",
  "invocation_id": "I103B",
  "node_unique_id": "model.usage_ops.fct_usage"
}
```

Đây là **hợp đồng minh họa**, không phải khẳng định mọi adapter tự sinh đủ bốn khóa. Cấu hình macro/comment hoặc labels/tags phải theo phiên bản đang dùng. Với query không thuộc node, node_unique_id có thể null hoặc vắng mặt theo hợp đồng parser, không gán tên model gần nhất.

Để tin mapping, thực hiện một lần chạy nhỏ đã biết các node và xác minh query history giữ đúng ID ở cả các query phụ trợ/hook. Nếu chỉ một phần query giữ comment, đánh dấu coverage tương ứng.

Không dùng search chuỗi tên bảng làm bằng chứng duy nhất: nhiều model có thể đọc cùng bảng, SQL có thể bị rút gọn, và query metadata có thể đến muộn.

### 7.3. Bảo vệ dữ liệu và cardinality của telemetry

Chỉ đưa định danh kỹ thuật cần thiết vào comments/tags; không đưa token, mật khẩu, email khách hàng hay dữ liệu nhạy cảm. SQL và thông báo lỗi cũng có thể chứa literal cần hạn chế truy cập hoặc che trước khi gửi tới hệ thống quan sát.

Các ID invocation/query có cardinality cao. Chúng phù hợp để drill down trong logs/kho telemetry, nhưng đưa tất cả làm nhãn của mọi time series có thể làm chi phí giám sát tăng mạnh.

Dùng metric labels ổn định cho dashboard tổng hợp như environment, job, model, workload_mode và error_class. Giữ trace/query/invocation ID trong bản ghi chi tiết liên kết từ cảnh báo.

## 8. Pipeline telemetry phải chịu được lỗi và dữ liệu đến muộn

### 8.1. Lưu artifact theo invocation, tránh ghi đè

Một cấu trúc lưu trữ minh họa:

```text
telemetry/<environment>/<logical_run>/<attempt>/<invocation>/
  manifest.json
  run_results.json
  structured-log.jsonl
  provenance.json
```

Đây là thiết kế kho lưu trữ, không phải thao tác tạo file cho bài học. provenance lưu revision, dbt/adapter version, artifact schema version, command/selector an toàn, input scope và thời điểm thu thập.

Nếu nhiều lệnh dùng chung target directory, artifact mới có thể thay bản cũ. Thu thập từng invocation sau khi lệnh kết thúc, trước lệnh kế tiếp; dùng thư mục riêng khi môi trường hỗ trợ.

Đặt bước upload trong cơ chế cleanup/finally phù hợp để chạy cả khi lệnh dbt lỗi. Runner bị kill vẫn có thể khiến cleanup không chạy, vì thế collector phải phát hiện invocation có khai báo bắt đầu nhưng thiếu kết quả.

### 8.2. Tách raw, normalized và aggregate

Pipeline có thể đi theo các lớp:

```text
Artifacts + logs + orchestrator + query/billing history
                         ↓
           Raw có nguồn và ingestion timestamp
                         ↓
      Chuẩn hóa, kiểm tra khóa, dedup và mapping
                         ↓
       Node/query/attempt/run facts + coverage
                         ↓
          Dashboard, cảnh báo và đối soát
```

Raw cần đủ khả năng truy nguyên nhưng vẫn tuân theo giới hạn truy cập và retention. Parser phải nhận diện schema version và báo lỗi với cấu trúc chưa hỗ trợ, thay vì âm thầm trả bảng rỗng.

Một raw record có thể được lấy lại nhiều lần. Dùng upsert/merge theo khóa nguồn và quy tắc cập nhật rõ ràng. Không append lại cùng query vào fact mỗi lần polling.

### 8.3. Chấp nhận trạng thái tạm thời

Query usage có thể xuất hiện trước cost attribution hoặc ngược lại. Dashboard có thể hiển thị:

- provisional: đang đợi telemetry/cost hoàn thiện.
- reconciled: đã qua các kiểm tra đối soát được định nghĩa.
- incomplete: còn thiếu nguồn hoặc liên kết.
- unsupported: loại usage chưa có phương pháp tính.

Các trạng thái này là quy ước của lớp telemetry, không phải trạng thái dbt gốc.

Dùng cửa sổ lookback chồng lấp để lấy lại dữ liệu đến muộn, upsert rồi tính lại aggregate bị ảnh hưởng. Chọn độ dài dựa trên độ trễ nguồn thực tế; lưu ingestion_time khác event_time để biết dữ liệu chậm do công việc hay do collector.

Khi số tiền được cập nhật sau đối soát, giữ method/version để giải thích dashboard đã thay đổi. Không đổi NULL thành 0 ở lần lấy đầu rồi đóng sổ vĩnh viễn.

### 8.4. Theo dõi chính hệ thống theo dõi

Các tín hiệu cần có owner:

| Tín hiệu | Nguy cơ được phát hiện |
|---|---|
| Invocation bắt đầu nhưng không có kết thúc sau timeout hợp lý | Runner mất, command treo hoặc thiếu artifact |
| Số invocation dự kiến và số artifact đã nhận | Bỏ sót lần chạy |
| Query chưa có mapping | Usage/chi phí chưa được quy thuộc |
| Usage đã có nhưng cost_method/cost còn thiếu | Chi phí chưa hoàn thiện |
| Collector lag và parser error | Dashboard chậm hoặc sai vì pipeline telemetry |
| Khóa nguồn bị trùng | Tổng bị cộng nhiều lần |

Một dashboard trắng hoặc cost giảm về 0 có thể là collector hỏng. Cảnh báo nghiệp vụ cần đi kèm dấu hiệu về độ đầy đủ dữ liệu.

## 9. Thiết kế bảng và tổng hợp đúng grain

### 9.1. Các bảng tối thiểu

Đây là schema do tổ chức thiết kế; tên cột không phải API chuẩn của dbt.

| Bảng | Grain/khóa duy nhất | Trường tiêu biểu |
|---|---|---|
| logical_run | environment + logical_run_id | Job, kỳ xử lý, input scope, eventual outcome, publication |
| attempt | environment + attempt_id | Run ID, thứ tự thử, start/end, outcome, retry reason |
| invocation | environment + invocation_id | Attempt ID, command, revision, start/end, telemetry state |
| node_run | environment + invocation_id + node_unique_id | Trạng thái, khoảng node, error class |
| query_run | platform + account/project + location + query_id | Invocation/node mapping, usage, outcome |
| relation_measurement | relation + snapshot/cutoff + metric | Output/input count và thời điểm đo |
| cost_record | Khóa usage + cost component + method/version | Amount, currency, trạng thái đối soát |

Nếu một engine cho phép cùng node có nhiều lần thực thi trong một invocation theo cơ chế cụ thể, phải mở rộng khóa node_run bằng execution/attempt ID thích hợp. Không gộp mất các lần thực hiện.

Một query chạm nhiều relation không được gán 100% chi phí cho từng relation rồi cộng thành tổng sản phẩm. Giữ query cost một lần; nếu cần phân bổ theo relation, định nghĩa trọng số có tổng bằng 1 trong phạm vi phân bổ.

### 9.2. Tổng hợp query trước khi nối với node

SQL sau dùng **PostgreSQL và schema telemetry minh họa**. query_run đã được dedup theo khóa nền tảng; include_in_billed_usage đánh dấu các dòng được phép đưa vào phép cộng billed usage theo quy tắc đã kiểm chứng của nguồn.

```sql
WITH query_by_node AS (
    SELECT
        environment,
        invocation_id,
        node_unique_id,
        COUNT(*) AS queries_seen,
        COUNT(billed_tib) AS queries_with_billed_usage,
        SUM(billed_tib) AS billed_tib_seen
    FROM telemetry.query_run
    WHERE environment = 'prod'
      AND invocation_id = 'I101'
      AND include_in_billed_usage = TRUE
      AND node_unique_id IS NOT NULL
    GROUP BY environment, invocation_id, node_unique_id
)
SELECT
    n.node_unique_id,
    n.node_interval_seconds,
    COALESCE(q.queries_seen, 0) AS queries_seen,
    COALESCE(q.queries_with_billed_usage, 0)
        AS queries_with_billed_usage,
    q.billed_tib_seen
FROM telemetry.node_run AS n
LEFT JOIN query_by_node AS q
  ON q.environment = n.environment
 AND q.invocation_id = n.invocation_id
 AND q.node_unique_id = n.node_unique_id
WHERE n.environment = 'prod'
  AND n.invocation_id = 'I101';
```

Fact xuất hiện một dòng với 180 giây, 2 query và 2.00 TiB; không xuất hiện hai dòng 180 giây.

COUNT ở đây chỉ đếm bản ghi **đã thấy**. Có đủ billed_tib cho những query đã thấy chưa chứng minh đã thu thập mọi query. Muốn gọi số đó là tổng cuối cùng, còn cần kiểm tra coverage theo hợp đồng thu thập và đối soát invocation.

COALESCE cho số bản ghi đã thấy về 0 là hợp lý. billed_tib_seen vẫn để NULL khi không có giá trị; khi chỉ một phần query có usage, SUM là tổng phần đã biết và cần nhãn partial. Không trình bày nó như tổng đầy đủ.

### 9.3. Giữ các tổng không có node

SQL trên phục vụ drill down theo node, vì vậy chưa bao gồm query không gắn node. Để tính invocation/run, tổng hợp query trực tiếp ở grain tương ứng và giữ phần unassigned riêng.

Ví dụ một query 0.20 TiB chỉ có invocation ID vẫn thuộc usage invocation; không được bỏ nó khỏi tổng chỉ vì không nối được node_run.

Tổng node time sau phép nối vẫn không phải wall time. Tiền/bytes là đại lượng có thể cộng theo tập bản ghi không trùng đã định nghĩa; elapsed của các khoảng song song cần cách tổng hợp khác.


## 10. Đọc lỗi và kết quả theo đúng đối tượng

### 10.1. Không gom mọi kết quả thành một cờ success

Lưu nguyên trạng thái nguồn và một trạng thái chuẩn hóa có mapping theo phiên bản. Các nhóm sau phục vụ cách đọc, không phải danh sách enum dùng chung cho mọi dbt/adapter:

| Nhóm kết quả | Ví dụ | Hướng xử lý |
|---|---|---|
| Thành công thực thi | SQL hoàn tất | Tiếp tục kiểm tra dữ liệu/publication |
| Test phát hiện vi phạm | Số dòng vi phạm vượt điều kiện fail | Xác định dữ liệu, test và mức độ tác động |
| Warning | Test/cấu hình chỉ cảnh báo | Hiển thị riêng, xem chính sách cho phép công bố |
| Lỗi kỹ thuật | SQL lỗi, quyền thiếu, kết nối mất | Phân loại và tìm bằng chứng ở engine/runner |
| Skipped | Node không chạy do phụ thuộc thất bại | Theo upstream; không tính như đã chạy thành công |
| Cancelled/timeout | Worker hoặc query bị dừng | Kiểm tra công việc còn chạy và trạng thái đích |
| Unknown/incomplete | Không nhận artifact hoặc kết thúc | Điều tra telemetry và runner trước khi kết luận |

Node không nằm trong selector là **ngoài phạm vi lần gọi**, không tự động là skipped hoặc lỗi. Manifest có nhiều node hơn run_results không chứng minh dbt đã bỏ sót thực thi.

Một data test có thể query thành công nhưng báo vi phạm. Query success, test pass và sản phẩm được phép công bố là ba kết luận khác nhau.

### 10.2. Tách lỗi gốc và ảnh hưởng lan truyền

Nếu fct_usage lỗi rồi ba node phụ thuộc không chạy, một thông báo “4 lỗi” không cho biết có bốn nguyên nhân độc lập. Dashboard cần chỉ ra node lỗi đầu tiên trên từng nhánh và tập node bị chặn.

Phân loại lỗi bằng error code và ngữ cảnh đã chuẩn hóa khi có thể:

- SQL/compile/schema không tương thích.
- Quyền hoặc credential.
- Hạ tầng/kết nối.
- Hết tài nguyên hoặc cạnh tranh tài nguyên.
- Timeout/cancellation.
- Dữ liệu vi phạm kiểm tra.
- Không xác định, cần điều tra.

Đừng coi mọi lỗi cùng message là một nguyên nhân; cũng đừng đưa nguyên văn SQL/message nhạy cảm vào cảnh báo công khai. Giữ liên kết tới bằng chứng được kiểm soát truy cập.

### 10.3. Thành công sau retry vẫn phải phản ánh độ ổn định

Định nghĩa một cohort gồm các run logic đã đủ thời gian quan sát, cùng chính sách xử lý:

```text
First-attempt success rate
  = số run được chấp nhận ngay attempt đầu
    / số run thuộc cohort

Eventual success rate
  = số run cuối cùng được chấp nhận trong cửa sổ quan sát
    / số run thuộc cùng cohort
```

“Được chấp nhận” phải được định nghĩa: chỉ command thành công hay đã qua validation và publication? Không thay nghĩa giữa hai tỷ lệ.

Ví dụ có 10 run đã kết thúc: 8 run được chấp nhận ngay attempt đầu, 1 run như R103 thành công ở attempt thứ hai và 1 run thất bại cuối cùng. First-attempt success là **80%**, eventual success là **90%**.

Không tính một run đang đợi retry thành “thất bại cuối cùng” trước khi cửa sổ/chính sách hoàn tất. Cũng không xóa attempt lỗi khi attempt sau thành công; chúng cần cho phân tích ổn định và tổng chi phí.

## 11. Dashboard, baseline và cảnh báo có thể hành động

### 11.1. Một dashboard cần trả lời câu hỏi vận hành

| Câu hỏi | Góc nhìn phù hợp |
|---|---|
| Dữ liệu có sẵn đúng hạn? | Schedule→publication latency, freshness, kỳ đã công bố |
| dbt chậm ở đâu? | Invocation wall, timeline DAG, node/query queue và execution |
| Kết quả có đáng tin? | Outcome, test vi phạm, volume theo snapshot/cutoff |
| Tài nguyên tăng ở đâu? | Usage theo query/node/run và workload cohort |
| Chi phí đã hoàn thiện chưa? | Amount + method + currency + coverage + as-of time |
| Retry đang che vấn đề gì? | First-attempt/eventual success, attempts/run, usage attempt lỗi |

Drill down nên đi từ run logic tới attempt, invocation, node rồi query/profile. Mỗi màn hình cần giữ environment, revision và input scope để người xem không nhầm hai lần chạy có tên giống nhau.

SLO “dữ liệu sẵn sàng trước 08:00” cần timezone nghiệp vụ được ghi rõ; không suy từ UTC timestamps của engine. Metric latency phải bao gồm các đoạn cần thiết tới publication, thay vì chỉ nhìn lệnh dbt kết thúc.

### 11.2. Xây baseline theo nhóm công việc tương thích

Baseline có thể dùng lịch sử cùng job/model, target, workload_mode và phạm vi dữ liệu tương tự. Ghi nhận những thay đổi như revision, warehouse/resource class, full refresh, backfill, ngày cuối tháng hoặc cache.

Median/p50 mô tả trung tâm; p95 hữu ích để thấy phần đuôi nhưng cần đủ mẫu và cách tính percentile nhất quán. Một nhóm chỉ có hai run R101/R102 không đủ cơ sở để xây baseline ổn định.

Không lấy trung bình các p95 của nhiều nhóm rồi gọi đó là p95 toàn hệ thống. Muốn percentile chung, dùng các quan sát gốc hoặc cấu trúc tổng hợp percentile có khả năng hợp nhất đúng.

Trước khi dùng tỷ lệ, xem mẫu số:

```text
usage_per_million_events
  = billed_TiB / input_event_count × 1000000
```

Nếu input_event_count bằng 0 hoặc không biết, tỷ lệ là không xác định theo định nghĩa này. Không đặt về 0 và báo “hiệu quả tốt”. Một run rỗng vẫn có thể phát sinh usage.

### 11.3. Kết hợp nhiều tín hiệu

Các quy tắc dưới đây là **ví dụ thiết kế**, không phải ngưỡng áp dụng cho mọi hệ thống:

- Nếu có nguy cơ trễ publication, báo theo deadline/SLO dù node chưa kết thúc.
- Nếu usage trên đơn vị input tăng mạnh trong cohort đủ mẫu, mở điều tra kèm revision và query profile.
- Nếu output giảm bất thường trong cùng cutoff, kiểm tra nguồn và chất lượng kể cả command success.
- Nếu queue tăng nhưng scan ổn định, ưu tiên xem tải/concurrency/cấp tài nguyên.
- Nếu cost là provisional, nêu số đang biết và thời điểm dự kiến đối soát.
- Nếu collector lag hoặc mapping coverage giảm, báo sự cố telemetry thay vì kết luận công việc rẻ hơn.

Dùng điều kiện đủ mẫu, mức thay đổi tuyệt đối, thời gian duy trì và cách nhóm incident phù hợp. Owner đặt ngưỡng từ lịch sử, ngân sách và tác động; không sao chép một tỷ lệ tùy ý cho mọi model.

Một cảnh báo có ích cần:

```text
Job/run/attempt và environment
Triệu chứng + số hiện tại + baseline/phạm vi so sánh
Deadline hoặc consumer bị ảnh hưởng
Telemetry đầy đủ tới đâu, as-of lúc nào
Owner + liên kết runbook
Liên kết invocation/node/query/profile có quyền truy cập
```

Gộp các thông báo từ một nguyên nhân upstream vào cùng incident khi có bằng chứng. Cảnh báo đã ACK không có nghĩa dữ liệu đã được công bố; theo dõi resolution theo tiêu chí riêng.

### 11.4. Đối soát tài nguyên dùng chung

Với shared warehouse/capacity, chọn cùng cửa sổ, timezone và tập dịch vụ trước khi đối soát. Giữ ba nhóm riêng:

1. Usage/chi phí quy thuộc được cho công việc.
2. Phần chưa quy thuộc hoặc shared/idle theo chính sách.
3. Hạng mục ngoài phạm vi query telemetry như storage hay dịch vụ khác.

Nếu dùng phân bổ nội bộ, lưu phiên bản chính sách và denominator. Ví dụ chia một pool compute theo tỷ trọng resource usage chỉ là một phương pháp quản trị; nó không chứng minh mỗi query gây ra đúng khoản tiền đó.

Không ép số âm do lệch kỳ, độ trễ hoặc phạm vi thành 0 rồi coi đã khớp. Điều tra chênh lệch, ghi rõ phần chưa giải thích được và cập nhật khi dữ liệu hoàn thiện.

## 12. Runbook điều tra R102

### 12.1. Xác nhận vấn đề và phạm vi

R102 có wall tăng từ 450 lên 900 giây và billed usage từ 2.60 lên 10.40 TiB trong fixture. Trước tiên:

1. Xác minh mapping run/attempt/invocation và bộ query đã dedup.
2. Xem có retry, parent script hoặc query chưa gắn node bị đếm sai không.
3. Đối chiếu input snapshot, cutoff, selector, revision và workload_mode.
4. Kiểm tra coverage, độ trễ collector và cách tính tiền có đổi không.
5. Xác định publication/consumer có bị ảnh hưởng và deadline còn bao lâu.

Nếu telemetry thiếu, ghi kết luận tạm thời. Không gọi đó là hồi quy SQL đã xác nhận chỉ vì biểu đồ tăng.

### 12.2. Dùng timeline để chọn nhánh điều tra

Fact tăng từ 180 lên 600 giây, tức thêm 420 giây. Invocation tăng 450 giây. Đây là tín hiệu fact đáng ưu tiên, nhưng hai số đó chưa đủ giải thích toàn bộ DAG R102 vì chưa có timeline đầy đủ.

Queue quy thuộc cho các query fact tăng từ 20 lên 300 giây. Kiểm tra loại queue, ranh giới đo và sự chồng lấp giữa query trước khi lấy hiệu để gọi là “execution thuần”.

Thu thập:

- Query IDs và SQL đã chạy, cùng cấu hình/materialization.
- Plan/profile của từng query quan trọng.
- Phạm vi partition/filter, số dòng trung gian và join cardinality khi nguồn hỗ trợ.
- Concurrency, tài nguyên cấp, khóa/chờ và các thay đổi hạ tầng.
- Cache, cập nhật statistics hoặc dữ liệu phân bố lệch.

Các giả thuyết có thể cùng tồn tại: scan lớn hơn làm query nặng hơn, trong khi tải cạnh tranh làm queue dài hơn. Không chọn một nguyên nhân chỉ từ một cột.

### 12.3. Sửa có giả thuyết và xác minh kết quả dữ liệu

Ví dụ, chỉ sau khi profile chứng minh filter không cắt đúng phạm vi mới thử sửa điều kiện partition. Nếu bằng chứng cho thấy tranh chấp tài nguyên, xem lịch/concurrency hoặc cách cấp tài nguyên trước khi tăng threads.

Mỗi thay đổi nên có:

- Giả thuyết và bằng chứng làm căn cứ.
- Input/snapshot và điều kiện so sánh đã ghi.
- Số đo trước/sau cho wall, queue, usage và chi phí theo cùng method.
- Kiểm tra output grain, khóa duy nhất, completeness và đối chiếu nghiệp vụ.
- Phương án rollback và theo dõi các lần chạy tiếp theo.

Không chứng minh tối ưu thành công chỉ bằng “rẻ hơn” nếu một filter mới đã bỏ mất dữ liệu. Cũng không kết luận tăng warehouse luôn tốt nếu wall giảm nhưng chi phí/SLO không đáp ứng mục tiêu.

### 12.4. Ghi lại kết luận có giới hạn

Một kết luận có căn cứ có thể ghi:

> Sau khi xác minh mapping và cùng snapshot, profile cho thấy phạm vi quét thay đổi tại query cụ thể. Bản sửa giảm usage trong lần thử kiểm soát và giữ các đối chiếu dữ liệu đã định nghĩa. Cần quan sát thêm workload sản xuất để đánh giá phần đuôi thời gian chạy.

Nếu chưa có profile hoặc không tái lập được, giữ đó là giả thuyết chưa xác nhận. R101/R102 trong bài chỉ cung cấp dữ kiện để luyện cách điều tra, không cung cấp bằng chứng về nguyên nhân SQL cụ thể.

## 13. Bài tập thực hành

Các câu sau sử dụng duy nhất dữ kiện trong bài. Giá giả định là 4 USD/TiB ở mọi phép tính; đây không phải giá hiện hành.

### Bài 1 — Đọc thời gian song song

Với R101, tính tổng khoảng node, wall invocation và thời gian đường dim_accounts→fact→mart→test. Giải thích vì sao các số khác nhau. Nếu chỉ giảm stg_events từ 60 xuống 30 giây, wall có chắc giảm 30 giây không?

### Bài 2 — Phát hiện phép nối nhân số liệu

Một báo cáo join trực tiếp mỗi query Q101–Q106 với node_run rồi SUM node_interval_seconds. Tính tổng sai mà báo cáo thu được và độ lệch so với tổng khoảng node đúng. Đề xuất grain tổng hợp trước khi join.

### Bài 3 — Tính usage và estimate

Tính usage/chi phí R101, phần fact, tỷ trọng fact và chi phí R102. Tính mức tăng usage/chi phí R102 so với R101. Những con số này có đủ để khẳng định nguyên nhân là thiếu partition filter không?

### Bài 4 — Các nghĩa của “rows”

Một người viết: “Mart chỉ có 1 dòng, DML xử lý 20000 dòng và test trả 0, nên run xử lý rất ít dữ liệu, rẻ và không có rủi ro.”

Dùng các số liệu input/output/test của R101 để chỉ ra các suy luận không hợp lệ. Mỗi số rows cần thêm metadata gì để so sánh?

### Bài 5 — Retry và độ ổn định

Tính tổng TiB, chi phí R103, chi phí attempt thất bại và phần trăm của nó trong tổng R103. Nếu dashboard chỉ lấy A2, số tiền bị bỏ sót là bao nhiêu? Với cohort 10 run ở mục 10.3, tính hai tỷ lệ thành công.

### Bài 6 — Chi phí thiếu dữ liệu

Một invocation có 4 leaf query đã biết từ nguồn thực thi. Collector mới nhận được 3 query, trong đó billed TiB là 0.10, 0.20 và NULL; query thứ tư chưa đến. Tính tổng usage **đã biết**. Có thể báo tổng cuối cùng là 0.30 TiB và suy cost=1.20 USD không? Đề xuất các trường trạng thái/coverage cần hiển thị.

### Bài 7 — Điều tra hồi quy

Viết thứ tự điều tra R102 với ít nhất ba bước xác minh telemetry/phạm vi và ba loại bằng chứng về hiệu năng. Nêu một kết luận có thể đưa ra ngay từ fixture và hai kết luận chưa có căn cứ.

### Bài 8 — Thiết kế cảnh báo và tiếp nhận artifact

Thiết kế một cảnh báo cho daily_usage có nguy cơ trễ publication. Nêu thông tin giúp owner hành động và cách phân biệt công việc chậm với collector chậm.

Sau đó mô tả cách tiếp nhận artifact của hai invocation liên tiếp khi dùng chung thư mục target, cách chống nhận trùng query và cách xử lý cost đến muộn. Không cần dùng công cụ trả phí hay chạy warehouse thật.

## 14. Hướng dẫn tự đối chiếu

### Bài 1

- Tổng khoảng node: `60 + 90 + 180 + 120 + 30 = 480` giây.
- Wall invocation: 450 giây.
- Đường dim→fact→mart→test: `90 + 180 + 120 + 30 = 420` giây.
- Hai nhánh đầu chồng nhau 60 giây; overhead trước/sau là 30 giây. Vì vậy `480 - 60 + 30 = 450`.
- Giảm stg còn 30 giây không chắc giảm wall: dim 90 giây vẫn quyết định lúc fact được bắt đầu trong DAG fixture.

### Bài 2

Fact có hai query nên báo cáo sai cộng 180 giây hai lần:

```text
60 + 90 + 180 + 180 + 120 + 30 = 660 giây
Sai lệch so với tổng khoảng node 480 = 180 giây
```

Tổng hợp query về environment + invocation_id + node_unique_id trước khi nối node_run. Wall vẫn lấy ở invocation/timeline, không dùng 480 hoặc 660 thay cho 450.

### Bài 3

R101 là 2.60 TiB, estimate 10.40 USD. Fact là 2.00 TiB, estimate 8.00 USD và chiếm khoảng 76.92%.

R102 là 10.40 TiB, estimate 41.60 USD. Usage/estimate đều gấp 4, tức **tăng 300%** so với R101. Chênh lệch estimate là 31.20 USD.

Không đủ bằng chứng kết luận thiếu filter. Fixture không cho SQL/plan/profile hoặc kết quả xác minh partition pruning.

### Bài 4

Input có 1000000 events; fact output 100000 dòng; mart output 1 dòng; một DML statement affected 20000 dòng; test có 0 dòng vi phạm. Các đại lượng khác grain và ngữ nghĩa.

Output ít không chứng minh scan ít; R101 vẫn có 2.60 billed TiB. Test 0 vi phạm chỉ áp dụng cho kiểm tra đã chạy trên phạm vi đó, không bảo đảm mọi thuộc tính chất lượng. DML affected không phải tổng số dòng bảng đích.

Cần relation/statement/test ID, snapshot hoặc cutoff, thời điểm đo, phạm vi kỳ xử lý, grain và định nghĩa count. Nếu count không xác định, giữ trạng thái unknown thay vì đoán 0.

### Bài 5

```text
R103-A1 usage = 0.65 TiB; cost = 2.60 USD
R103-A2 usage = 2.60 TiB; cost = 10.40 USD
R103 total   = 3.25 TiB; cost = 13.00 USD
Tỷ trọng A1  = 2.60 / 13.00 = 20%
```

Chỉ lấy A2 bỏ sót 2.60 USD. Tổng usage cao hơn một attempt thành công 25%, khác với tỷ trọng 20% của phần thất bại trong tổng.

Cohort có first-attempt success `8/10 = 80%` và eventual success `9/10 = 90%`.

### Bài 6

Tổng đã biết là 0.30 TiB. Hai trong bốn query đã biết theo nguồn thực thi có số usage; collector mới nhìn thấy ba trong bốn query. NULL và query chưa nhận đều chưa được đo đủ.

Có thể ghi “usage đã biết: 0.30 TiB; estimate của phần đã biết: 1.20 USD”, nhưng không gọi đó là tổng cuối cùng. Không tự giả định phần còn lại bằng 0 hoặc suy một hóa đơn đầy đủ.

Nên hiển thị queries_expected=4 theo nguồn xác nhận, queries_seen=3, queries_with_usage=2, trạng thái incomplete/provisional, as_of, collector lag, cost_method và các khoản chưa quy thuộc. Nếu không có nguồn xác định queries_expected, để giá trị đó unknown.

### Bài 7

Các bước hợp lý:

1. Kiểm tra run/attempt/invocation mapping và dedup parent/child/query.
2. Xác minh collector coverage và độ trễ; không bỏ query/attempt lỗi.
3. So input scope, workload_mode, revision, selector và resource class.
4. Đọc DAG/timeline để tìm nhánh làm chậm publication.
5. Xem SQL/plan/profile, phạm vi quét và join cardinality.
6. Xem queue/concurrency, tài nguyên, cache và phân bố dữ liệu.

Kết luận ngay được: wall gấp 2 và billed usage gấp 4 trong phạm vi fixture; fact/queue có tín hiệu tăng.

Chưa thể kết luận một filter sai là nguyên nhân, hoặc toàn bộ wall tăng do queue. Cũng chưa thể cam kết tăng threads sẽ sửa vấn đề.

### Bài 8

Cảnh báo cần job/environment, kỳ xử lý và run/attempt ID, deadline/timezone, latency đã qua, dự báo/nguy cơ trễ nếu có phương pháp đáng tin, node đang chặn, số đo hiện tại/baseline, coverage/as_of, owner, runbook và liên kết bằng chứng.

Phân biệt collector chậm bằng heartbeat/lag/parser status và đối chiếu runner/query history. Công việc có thể đã hoàn tất nhưng dashboard chưa nhận artifact; khi đó outcome tạm thời cần ghi unknown/incomplete.

Thu nhận artifact ngay sau mỗi invocation, gắn revision/schema version/provenance và lưu đích riêng trước lệnh tiếp theo. Dùng cleanup cho đường lỗi, đồng thời phát hiện trường hợp cleanup không chạy. Dedup/upsert theo khóa nguồn đầy đủ; không dùng node name làm query key.

Lấy lại nguồn cost bằng cửa sổ chồng lấp, cập nhật record theo method/version, tính lại aggregate và đổi trạng thái khi đủ điều kiện đối soát. Không cộng cả estimate cũ và khoản actual của cùng usage như hai chi phí độc lập.

## 15. Phạm vi áp dụng của ví dụ

Bài dùng fixture tổng hợp để luyện cách liên kết thời gian, lỗi, volume và chi phí. SQL và hợp đồng telemetry là minh họa, chưa được thực thi trên warehouse đang vận hành.

Khi triển khai, kiểm tra schema/đơn vị/độ trễ/quyền của đúng dbt, adapter và nền tảng đang sử dụng; thử mapping và phép tổng hợp trên một workload đã biết trước khi dùng để quyết định vận hành.
