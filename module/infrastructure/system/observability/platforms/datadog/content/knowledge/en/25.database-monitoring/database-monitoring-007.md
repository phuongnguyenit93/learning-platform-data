# Liên kết APM với truy vấn SQL trong DBM

Khi một API chậm, APM giúp xác định thời gian đã đi vào database call nào. Database Monitoring giúp nhìn workload, trạng thái và hành vi query từ phía database. Liên kết hai phía cho phép đi từ ảnh hưởng với người dùng tới bằng chứng ở database, rồi quay lại xác định service và đường thực thi liên quan.

Trong bài này, bạn sẽ thiết lập và kiểm chứng mối liên hệ giữa database spans trong APM với SQL được thu trong DBM. Ví dụ chính dùng Python và PostgreSQL. Mục tiêu là điều tra có căn cứ, phân biệt một lần thực thi với thống kê tổng hợp và hiểu vì sao có SQL hoặc trace nhưng chưa có liên kết giữa chúng.

## 1. Hai góc nhìn có đơn vị đo khác nhau

Xét luồng `orders-api` đọc thông tin đơn hàng:

```mermaid
flowchart LR
    R[Yêu cầu người dùng] --> A[orders-api]
    A -->|Database client call| P[(PostgreSQL instance)]
    A -->|Trace và database span| AP[APM]
    AG[Agent có Postgres check] -->|Đọc statistics và hoạt động| P
    AG -->|Query metrics và samples| DM[DBM]
    AP <-->|Context liên kết| DM
```

Trong APM, một database span thuộc một trace của ứng dụng. Trong DBM, một normalized query có thể đại diện nhiều lần chạy từ nhiều service và user. Query sample là một quan sát ở một thời điểm; nó không phải bản ghi của mọi lần SQL được thực thi.

| Dữ liệu | Câu hỏi phù hợp | Giới hạn cần nhớ |
|---|---|---|
| Trace ứng dụng | Yêu cầu này đã đi qua thao tác nào? | Không đại diện toàn bộ workload database |
| Database client span | Thao tác database nhìn từ ứng dụng mất bao lâu? | Không tự chứa đủ nguyên nhân bên trong database |
| Query metrics | Nhóm SQL này thay đổi hiệu năng thế nào? | Là dữ liệu tổng hợp theo phạm vi và khoảng thời gian |
| Query sample | Tại thời điểm được thu, SQL đang có đặc điểm gì? | Không bao phủ mọi lần chạy |
| Explain plan | Database dự kiến hoặc ghi nhận cách thực thi ra sao theo loại plan? | Không đồng nghĩa toàn bộ thời gian người dùng chờ |

Việc hai phía nhìn cùng một hình dạng SQL chưa chứng minh chúng đang mô tả cùng một lần chạy. Nếu muốn trả lời “query sample này đến từ trace nào”, cần liên kết ở cấp lần thực thi và trace phải có dữ liệu truy vấn được.

## 2. Điều kiện cần có trước khi bật correlation

Datadog yêu cầu APM và DBM đã được thiết lập; khả năng correlation phụ thuộc engine, SDK, driver, propagation mode và phiên bản Agent. Với Python/PostgreSQL, tài liệu có liệt kê các driver được hỗ trợ như `psycopg2`, `psycopg` và `asyncpg` theo phiên bản tương ứng. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Chuẩn bị một bản ghi ngắn trước khi thay đổi:

```text
Ứng dụng / môi trường / version:
Runtime và Datadog SDK version:
ORM và database driver thực tế:
Database engine / version:
Database endpoint mà ứng dụng gọi:
Instance mà DBM đang giám sát:
Agent thu APM / Agent chạy database check:
Propagation mode dự định:
Đường có proxy hoặc pooler:
```

ORM là lớp thao tác của ứng dụng; driver phía dưới mới có thể là nơi instrumentation thực hiện SQL call. “Ứng dụng dùng ORM được hỗ trợ” chưa đủ nếu driver, phiên bản hoặc cách khởi tạo thực tế nằm ngoài đường hỗ trợ correlation.

Kiểm tra hai nền tảng độc lập trước:

1. APM nhìn thấy một trace lab và database span của ứng dụng.
2. DBM nhìn thấy query metrics hoặc sample từ đúng instance.

Nếu APM chưa có database span, ưu tiên sửa instrumentation. Nếu DBM chưa có SQL nào từ instance đích, ưu tiên quyền/prerequisite và check database. Bật propagation không thay thế hai phần này.

PostgreSQL DBM cần các bước cấu hình statistics, quyền Agent và check tương ứng; Agent thu SQL trực tiếp bằng user quan sát. Với nguồn tự quản lý, kết nối thu thập cần gắn đúng host, tránh đường pooler/load balancer làm đổi nguồn statistics giữa các lần thu. [Postgres DBM setup](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

## 3. Service identity và execution identity là hai mức liên hệ

Ở Python, `DD_DBM_PROPAGATION_MODE` có các lựa chọn cơ bản sau:

| Mode | Mục tiêu kiểm chứng |
|---|---|
| `disabled` | Chưa truyền context DBM từ ứng dụng |
| `service` | Liên hệ workload database với service gọi |
| `full` | Liên hệ database span với query event cụ thể khi có dữ liệu |

Giá trị mặc định và hỗ trợ cần đối chiếu với SDK đang chạy. [Python SDK: Database Monitoring configuration](https://docs.datadoghq.com/tracing/trace_collection/library_config/python/#database-monitoring).

Một service thực hiện một triệu lần cùng SQL thì liên hệ cấp service không tự chọn ra một trace duy nhất. Ngược lại, một sample có liên kết tới trace cụ thể không chứng minh mọi lần chạy cùng query đều có trace được giữ.

Các SDK/engine khác có thể có thêm mode hoặc cách truyền context riêng. Không sao chép cấu hình từ PostgreSQL sang Oracle, SQL Server hay driver khác rồi mặc định cơ chế giống nhau. Đối chiếu ma trận hiện hành của tổ hợp thực tế trước khi triển khai.

Với các đường SQL-comment propagation, tracer đưa metadata vào comment của statement. Database Agent đọc thông tin có thể dùng để liên hệ. Đây không phải cơ chế chuyển query qua Agent APM; ứng dụng vẫn kết nối database qua driver và đường mạng của nó.

Không tự ghép trace ID vào comment bằng chuỗi SQL. Trace/span context phải tương ứng với thao tác đang thực thi và được integration quản lý. Một comment có tên service tùy ý cũng không phải bằng chứng trace cụ thể đã được nối đúng.

## 4. Giữ đúng danh tính của ứng dụng và database

Ở ứng dụng, đặt danh tính ổn định:

```text
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=1.0
```

`env`, `service`, `version` là các tag chuẩn giúp liên kết telemetry và phân biệt tác động bản triển khai. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Trong bài lab, ứng dụng tên `orders-api`; instance database có danh tính của instance và có thể mang service quản lý như `orders-db`. Không đổi mọi database span và DBM instance thành cùng một tên để tạo cảm giác liên kết. Service gọi, tên hiển thị của dependency và danh tính database host có vai trò khác nhau.

Khi có nhiều nguồn như writer, replica và database analytics, xác nhận chính xác query đi tới đâu. Cùng SQL `SELECT ... FROM orders` có thể chạy trên nhiều database khác nhau. Nếu APM đang gọi replica B nhưng bạn chỉ lọc DBM ở writer A, thiếu sample khớp là điều cần dự kiến.

Không dùng host ứng dụng trong trace làm bằng chứng host database. Kiểm tra endpoint/dependency attributes thực tế, inventory database và phạm vi DBM cùng lúc. Với managed database, bổ sung Region hoặc định danh tài nguyên để tránh nhầm hai instance cùng tên logic.

## 5. Chuẩn bị lab có thể quan sát được

Lab dùng một PostgreSQL riêng và một ứng dụng Python ngắn, không tạo bảng hoặc sửa dữ liệu nghiệp vụ. Chuẩn bị:

- DBM đã thu được workload lab trên đúng instance, gồm query activity/samples theo cấu hình được hỗ trợ.
- User ứng dụng có quyền kết nối; user Agent giám sát là principal riêng với quyền phù hợp.
- APM đã có đường gửi dữ liệu từ ứng dụng tới Agent hoặc cơ chế được hỗ trợ trong môi trường.
- Python, `ddtrace` và `psycopg2` có phiên bản tương thích đã được cố định trong môi trường lab.
- DSN của ứng dụng được cấp qua secret/configuration riêng và không được in ra log.

Với Python, có thể instrument bằng cách khởi động entry point qua `ddtrace-run`; cấu hình chẩn đoán `ddtrace-run --info` giúp xem thiết lập khởi động, nhưng không phản ánh mọi thay đổi runtime trong code. [Tracing Python Applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/python/).

Integration `psycopg` của Datadog hỗ trợ instrument cả `psycopg` và `psycopg2`, được bật qua đường khởi tạo như `ddtrace-run` hoặc `ddtrace.auto`. [Python SDK integrations: psycopg](https://ddtrace.readthedocs.io/en/stable/integrations.html#psycopg).

Đặt propagation trong môi trường của process ứng dụng, trước khi process khởi động:

```text
DD_DBM_PROPAGATION_MODE=full
DD_SERVICE=orders-api
DD_ENV=lab
DD_VERSION=1.0
LAB_PG_DSN=<DSN_LAB_DO_SECRET_BACKEND_CAP>
```

Đây là danh sách cấu hình, không phải tệp chứa secret để commit vào repository. `DD_DBM_PROPAGATION_MODE` đặt trên Agent database thay vì process ứng dụng không tự làm driver đang chạy bắt đầu inject context.

## 6. Tạo workload có trace cha và SQL con

Đoạn code sau tạo 30 thao tác tuần tự, mỗi thao tác có một span cha và một query tổng hợp. Thời gian chờ được giới hạn để query có cơ hội xuất hiện trong activity sampling, đồng thời không tạo tải song song lớn.

```python
# lab_dbm.py
import json
import os
import time
import uuid

import psycopg2
from ddtrace import tracer


def main():
    run_id = str(uuid.uuid4())
    conn = psycopg2.connect(
        os.environ["LAB_PG_DSN"],
        application_name="orders-dbm-link-lab",
        connect_timeout=5,
        options="-c statement_timeout=2000",
    )
    conn.autocommit = True

    try:
        with conn.cursor() as cursor:
            for attempt in range(30):
                with tracer.trace(
                    "orders.lab.request", resource="lab/sql-correlation"
                ) as span:
                    span.set_tag("lab.run_id", run_id)
                    cursor.execute(
                        "SELECT pg_sleep(%s), %s::integer AS lab_value",
                        (0.4, attempt),
                    )
                    cursor.fetchone()

                print(json.dumps({
                    "stage": "lab_query_completed",
                    "run_id": run_id,
                    "attempt": attempt,
                }))
                time.sleep(0.2)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
```

Khởi động sau khi các biến cấu hình đã được cấp cho môi trường lab:

```sh
ddtrace-run python lab_dbm.py
```

`tracer.trace` tạo phạm vi thao tác ứng dụng; database span do integration của driver tạo bên trong phạm vi đó. Custom span không thay instrumentation của `psycopg2`. [Python custom instrumentation](https://docs.datadoghq.com/tracing/trace_collection/custom_instrumentation/python/).

Query dùng parameter binding qua `execute`, không ghép dữ liệu vào chuỗi SQL. Dùng cách truyền tham số đúng của Psycopg khi chuyển ví dụ sang query nghiệp vụ. [Psycopg basic usage](https://www.psycopg.org/docs/usage.html#passing-parameters-to-sql-queries).

`pg_sleep` ở đây cố ý làm chậm một câu SQL tổng hợp; nó không mô phỏng thiếu index, đọc nhiều page hoặc contention của workload thật. Không giữ lock trong transaction rồi sleep trên database phục vụ người dùng. [PostgreSQL delaying execution](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-DELAY).

Vòng chạy có giới hạn và chỉ dùng lab. Việc chạy một lần không bảo đảm có query sample khớp vì DBM sampling và APM sampling là những bước thu độc lập. Nếu cần thêm bằng chứng, lặp một đợt nhỏ trong phạm vi đã chọn sau khi xác nhận cấu hình, thay vì tăng mạnh concurrency hoặc kéo dài sleep vô hạn.

`lab.run_id` là dấu để tìm đợt thử trong trace; nó không phải trace ID và không tự liên kết DBM. Không đưa ID này vào metric tags hoặc tên service. Log chỉ ghi marker tổng hợp, không in DSN, mật khẩu hoặc SQL có dữ liệu khách hàng.

## 7. Kiểm chứng từ DBM trở lại APM

Sau khi chạy workload, chọn khoảng thời gian bao phủ đúng đợt thử và xác nhận instance/database đích. Trong DBM, mở Query Samples, tìm câu SQL lab rồi xem dấu hiệu APM correlation. Khi trace tương ứng được APM thu, Datadog cho phép xem sample trong ngữ cảnh trace. [Verify DBM/APM integration](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/#verify-the-integration).

Đối chiếu ít nhất các dữ kiện sau:

| Dữ kiện | Điều cần khớp |
|---|---|
| Môi trường | Cùng `lab`, không phải một bản production có SQL tương tự |
| Database source | Đúng PostgreSQL instance đã dùng trong DSN |
| Database/user | Phù hợp workload lab và user ứng dụng |
| Thời gian | Nằm trong đợt chạy được ghi lại |
| Service gọi | `orders-api` theo cấu hình ứng dụng |
| Trace/span mở được | Có span cha lab và database call dự kiến |

Không dừng ở việc nhìn thấy tên service. Đối với bài thử `full`, bằng chứng mạnh hơn là từ sample đi được tới trace cụ thể và xác định đúng database span trong trace đó.

Query Samples là snapshot của query đang chạy hoặc vừa hoàn tất; nó không biểu diễn mọi query. Có thể lọc theo nguồn, host, database, user và các thuộc tính có trong dữ liệu thu. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Nếu sample có nhưng link chưa mở được trace, ghi nhận trạng thái này riêng. Không cần chạy lại ngay với quyền database cao hơn: query đã được thu là một bằng chứng giúp chuyển hướng kiểm tra sang context, sampling, retention hoặc quyền xem dữ liệu trong Datadog.

## 8. Kiểm chứng từ APM sang DBM

Tìm trace lab bằng môi trường, service, resource và `lab.run_id` nếu thuộc tính đó đã có thể tìm trong scope truy vấn. Nếu chưa tìm được theo tag, mở service và khoảng thời gian đợt chạy để tìm thao tác `orders.lab.request`.

Trong trace, chọn database span rồi kiểm tra:

1. Database call nằm trong span cha nào?
2. SQL resource có hình dạng đúng câu lab không?
3. Dependency và database attributes có chỉ tới đích dự kiến không?
4. Có thông tin hoặc đường điều hướng DBM tương ứng không?
5. Dữ liệu được mở là một query group, một instance hay sample của lần chạy cụ thể?

Giao diện có thể cung cấp thông tin ở những mức khác nhau. Một đường dẫn tới trang database instance giúp xem trạng thái nguồn; một đường tới nhóm normalized query giúp xem xu hướng; liên kết với query event cụ thể giúp kiểm chứng một lần thực thi. Ghi đúng loại liên kết đã đạt, không gộp cả ba thành “đã nối hoàn toàn”.

Khi điều hướng, giữ nguyên mốc thời gian và nguồn cần so sánh. Nếu trang mới mở với filter mặc định rộng hơn, kiểm tra lại host/database/service trước khi diễn giải kết quả.

## 9. Dùng một lần thực thi để mở rộng sang xu hướng

Sau khi có sample/trace khớp, chuyển từ câu hỏi “lần này chậm ở đâu?” sang “đây là bất thường riêng lẻ hay workload đã đổi?”.

DBM Query Metrics theo dõi hiệu năng lịch sử của normalized queries. Khi lọc một query cụ thể, `query_signature` phù hợp hơn việc chỉ so chuỗi SQL có thể dài hoặc bị rút gọn. Query group vẫn phải được đọc trong scope instance và thời gian phù hợp. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Ví dụ tổng hợp:

```text
Sample đang điều tra: query mất khoảng 900 ms
Trung bình nhóm trong cửa sổ: khoảng 25 ms
Số lần thực thi nhóm tăng: từ 200 lên 2.000 lần/phút
Service có thay đổi version: orders-api 1.0 -> 1.1
```

Dữ liệu này gợi ra hai hướng khác nhau: query có outlier và tổng số lần gọi tăng. Nó chưa chứng minh version mới gây lỗi. Cần kiểm tra thời điểm rollout, traffic, đường code và những workload cùng dùng database.

Có thể ghi giả thuyết để kiểm chứng:

| Giả thuyết | Bằng chứng còn cần |
|---|---|
| Version mới gọi query nhiều lần trên mỗi request | So số database spans trên các trace tương đương |
| Query chờ lock trong một số thời điểm | Wait/lock evidence đúng instance và thời gian |
| Dependency database quá tải toàn cục | Workload và tài nguyên từ nhiều service cùng lúc |
| Chỉ một đường request có vấn đề | So resource, version và distribution latency trong APM |

Một nhóm SQL có trung bình thấp không phủ nhận việc có vài request rất chậm. Ngược lại, một outlier dài không chứng minh phần lớn traffic bị ảnh hưởng. Đối chiếu distribution và số lần thực thi theo đúng đơn vị đo.

## 10. Normalized query không phải execution ID

Các query khác tham số có thể được gom về một normalized query. Ví dụ:

```sql
SELECT status FROM lab_orders WHERE id = 101;
SELECT status FROM lab_orders WHERE id = 202;
```

Có thể được nhìn như cùng một hình dạng:

```sql
SELECT status FROM lab_orders WHERE id = ?;
```

DBM chuẩn hóa query để nhóm workload và theo dõi xu hướng; từng sample và trace cung cấp ngữ cảnh riêng của lần quan sát. [DBM normalized queries](https://docs.datadoghq.com/database_monitoring/data_collected/#normalized-queries).

Vì vậy:

- Query signature không thay trace ID.
- Hai span cùng SQL resource không mặc nhiên là cùng lần chạy.
- Số sample không phải số lần thực thi tổng cộng.
- Một query group có thể được nhiều service gọi.
- Một request có thể gọi cùng query group nhiều lần.

Nếu một endpoint có 100 database calls ngắn nối tiếp, tổng thời gian người dùng chờ có thể lớn dù từng query chưa nổi bật. APM giúp nhìn cấu trúc gọi lặp; DBM giúp đánh giá workload và chi phí SQL từ phía server. Đây là một trường hợp hai góc nhìn bổ sung cho nhau.

## 11. So sánh latency theo đúng ranh giới

Database client span và thời gian phía database không nhất thiết bằng nhau. Ranh giới đo phụ thuộc instrumentation, driver và dữ liệu DBM đang xem. Trước khi so số, xác định mỗi số mô tả gì.

Ví dụ giả định:

```text
Span ứng dụng bao thao tác nghiệp vụ: 1.200 ms
Database client span trong trace:       900 ms
Query sample tại database:              620 ms
Trung bình normalized query:             40 ms
```

Không được tự tính `900 - 620 = 280 ms mạng` rồi kết luận network có vấn đề. Khoảng chênh có thể liên quan đến phạm vi instrumentation, bước xử lý ở client hoặc việc bạn đang so một sample khác lần chạy. Trước hết phải chứng minh sample và span thực sự có liên hệ cụ thể.

Cũng không dùng 40 ms trung bình để thay cho thời gian query của request chậm. Trung bình nhóm được tính trên nhiều lần chạy trong cửa sổ, còn trace mô tả một đường thực thi.

Khi cần tìm thời gian chờ connection pool, instrument và xem đoạn lấy connection tương ứng. Không mặc định mọi driver span đều bao gồm toàn bộ thời gian ứng dụng chờ pool. Nếu đoạn này nằm ngoài database span, DBM không thể giải thích thay cho tín hiệu còn thiếu ở ứng dụng.

Với query song song, không cộng toàn bộ duration của các span chồng nhau để suy ra latency request. Với query nối tiếp, quan sát số lần gọi và tổng phần thời gian trên critical path. Cả hai tình huống đều cần trace để hiểu thứ tự thực thi.

### Explain plan là bằng chứng cần đặt đúng ngữ cảnh

Khi có explain plan, đối chiếu loại plan, nguồn instance, thời điểm và query group. Không mặc định mọi plan là kết quả thực thi của chính request đang mở. Tính năng thu plan và khả năng biểu diễn khác nhau theo engine/cấu hình.

Explain cost là giá trị không có đơn vị thời gian, phục vụ so sánh kế hoạch theo mô hình của database; không đọc cost bằng số ms hoặc chi phí cloud. [Query Samples: explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Nếu plan gợi ý thiếu index, vẫn cần xem selectivity, workload ghi, kích thước bảng và tác động triển khai. Liên kết APM–DBM giúp tìm bằng chứng để quyết định; nó không tự xác nhận một thay đổi schema sẽ cải thiện toàn hệ thống.

## 12. Sampling và retention quyết định phần dữ liệu nhìn được

Để một query sample mở được trace cụ thể, các mảnh dữ liệu liên quan phải hiện diện trong phạm vi truy vấn. Có thể hình dung các bước kiểm tra:

```text
Driver có instrumentation
  -> Span và context được tạo
  -> Context đi qua đường SQL phù hợp
  -> DBM thu được query event liên quan
  -> APM gửi trace
  -> Dữ liệu còn được giữ và người xem truy cập được
```

APM ingestion controls ảnh hưởng traces được ứng dụng gửi về Datadog. Đổi một retention filter không làm dữ liệu đã bị loại trước ingestion tự xuất hiện trở lại. [APM Ingestion Controls](https://docs.datadoghq.com/tracing/trace_pipeline/ingestion_controls/).

Retention filters áp dụng sau ingestion để giữ những spans phù hợp chính sách tài khoản. Một trace từng có trong lúc kiểm thử không có nghĩa sẽ còn truy vấn được ở mọi thời điểm sau đó. [Trace Retention](https://docs.datadoghq.com/tracing/trace_pipeline/trace_retention/).

DBM sampling lại là một đường thu riêng. Một query rất nhanh và hiếm có thể không có sample tại thời điểm bạn kiểm tra, dù APM đã instrument call đó. Ngược lại, DBM có thể thấy workload từ một batch job không có APM instrumentation.

Khi kiểm chứng trong lab, chọn lưu lượng nhỏ có giới hạn và chính sách đủ quan sát những lần thử theo phạm vi được phép. Nếu tăng sampling tạm thời, ghi lại thay đổi và khôi phục khi đã có bằng chứng. Không tăng thu thập toàn bộ hệ thống chỉ vì thiếu một link của một đợt lab.

Đếm số APM spans, số query samples và số lần SQL thực thi là các phép đo khác nhau. Muốn tính tỷ lệ liên kết trong một đợt thử, định nghĩa rõ mẫu số là những event nào đủ điều kiện được thu, thay vì chia mọi số đếm nhìn thấy với nhau.

## 13. Điều tra khi liên kết chưa xuất hiện

| Hiện tượng | Giả thuyết cần ưu tiên | Bước kiểm chứng |
|---|---|---|
| APM có request nhưng không có database span | Driver chưa instrument hoặc khởi tạo sai | Kiểm tra driver thực tế và thứ tự khởi tạo tracer |
| DBM có SQL nhưng không có service gọi | Propagation chưa bật hoặc context bị mất | Xem cấu hình hiệu lực ở process ứng dụng và đường SQL |
| Có service nhưng chưa chọn được trace cụ thể | Đang ở mức service hoặc trace không sẵn có | Kiểm tra mode, sampling và thời gian |
| Có trace nhưng không có query sample | DBM chưa bắt được event hoặc sai scope | Xem instance/database, thời điểm và activity collection |
| Chỉ một pod/version không liên kết | Rollout cấu hình chưa đồng đều | So runtime configuration của các instance ứng dụng |
| SQL trực tiếp có link, ORM không có | Đường thực thi/driver hoặc prepared statements khác | So call thực tế, phiên bản và hỗ trợ của tổ hợp |
| Qua proxy mất link, trực tiếp có link | Metadata hoặc semantics kết nối thay đổi | Kiểm tra comment/session context và routing trong lab |
| Link trước đây hoạt động nhưng không mở được | Retention, scope hoặc quyền truy cập | Kiểm tra dữ liệu còn lưu và quyền xem |
| SQL giống nhau nhưng số liệu khác lớn | Khác execution, instance hoặc cửa sổ | Đối chiếu context thay vì so riêng text SQL |

Để phân biệt lỗi truyền context với lỗi thu thập, dùng một đường chuẩn đơn giản: một process, một driver được hỗ trợ, một query lab, một instance DBM. Sau khi thành công mới đưa từng lớp ORM, proxy hoặc pooler trở lại và ghi thay đổi gây mất liên kết.

Prepared statements cần kiểm tra theo tracer, driver và engine; không thể suy luận chỉ từ việc query dùng tham số. Chẳng hạn, một số đường Java có cấu hình riêng và tác động lên session/pooling. Dùng hướng dẫn đúng tổ hợp hiện hành thay vì bật một biến cấu hình dành cho runtime khác.

Với pool ứng dụng, cần bảo đảm context thuộc thao tác hiện tại thay vì người dùng trước đã mượn cùng connection. Hãy để integration được hỗ trợ quản lý context; tránh tự lưu trace ID vào biến toàn cục hoặc session rồi quên cập nhật khi connection được tái sử dụng.

Nếu cần kiểm tra SQL comment, chỉ xem dữ liệu lab và vùng metadata cần thiết. Không bật log toàn bộ SQL production chỉ để tìm context. Nếu một proxy loại bỏ comment, sửa hoặc thay cơ chế theo hỗ trợ của hệ thống thay vì tăng quyền SQL của Agent.

Một kết luận chẩn đoán có ích là: “driver span có ở version 1.1, DBM thu đúng instance, nhưng link chỉ mất khi qua adapter X”. Nó chỉ ra một ranh giới để kiểm chứng, thay vì yêu cầu cài lại toàn bộ APM và DBM.

## 14. SQL comments, custom tags và dữ liệu cần giữ kín

Datadog cho phép thêm tags qua SQL comments theo định dạng được hỗ trợ; chúng có thể xuất hiện trong Propagated Tags của query sample. Custom tagging là cách thêm ngữ cảnh, không tự thay thế propagation của trace. [Tagging SQL Statements](https://docs.datadoghq.com/database_monitoring/guide/tag_database_statements/).

Nếu cần một tag ứng dụng bổ sung, chọn giá trị có tập hữu hạn như tên worker hoặc loại tác vụ. Không đưa password, token, email, nội dung đơn hàng hoặc customer ID vào comment để làm dấu tìm kiếm.

SQL comments có thể được thu và gửi mà không qua cùng bước obfuscation của bind parameters. Vì vậy không được suy luận rằng mọi dữ liệu đưa vào comment đều sẽ được che. [DBM query comments and sensitive information](https://docs.datadoghq.com/database_monitoring/data_collected/#query-comments).

Đánh giá cả người có thể đọc thông tin trong database, logs, proxy và Datadog. Việc propagation phục vụ observability không làm metadata trở thành cơ chế xác thực hoặc phân quyền. Không dùng tên service trong comment để quyết định ứng dụng được phép truy cập bảng nào.

Khi rollback, thay propagation mode theo cơ chế triển khai đã chọn và khởi động lại/rollout process để áp dụng cấu hình hiệu lực. Sau đó xác nhận trạng thái thực tế bằng một đợt lab mới. Tắt propagation không đồng nghĩa tắt APM spans hoặc dừng DBM thu statistics.

## 15. Thực hành so sánh ba mode và bàn giao kết quả

Giữ nguyên code workload, database và driver. Mỗi lượt chạy thay đúng propagation mode ở process ứng dụng, ghi thời gian và run ID riêng.

| Lượt | Cấu hình | Điều cần kiểm tra |
|---|---|---|
| A | `disabled` | APM và DBM độc lập vẫn hoạt động; chưa mong execution correlation từ lượt này |
| B | `service` | Có ngữ cảnh service phù hợp; không dùng nó làm bằng chứng trace cụ thể |
| C | `full` | Tìm ít nhất một sample/trace khớp nếu được các đường sampling thu |

Mỗi mode cần một process khởi động với cấu hình tương ứng. Không chỉ sửa biến môi trường trong terminal rồi mặc định một worker đang chạy từ trước đã nhận thay đổi.

Nếu lượt C chưa có sample khớp, báo đúng bằng chứng hiện có và bước tiếp theo. Không đánh dấu thành công chỉ vì đã đặt biến `full`; cũng không đánh dấu thất bại về propagation chỉ vì một lần query không được sample.

Sau khi có liên kết, thực hiện hai bài điều tra nhỏ:

1. Từ trace lab, chỉ ra database span và tìm dữ liệu DBM liên quan; ghi loại liên kết đạt được.
2. Từ query sample, tìm service/trace, rồi mở rộng sang query metrics để phân biệt lần chạy đó với xu hướng nhóm SQL.

Mẫu ghi kết quả:

```text
Environment / app service / version:
Runtime / SDK / ORM / driver:
Database engine / instance / database:
Agent version và nơi thu APM/DBM:
Propagation mode thực tế:
Thời điểm và run ID:
APM trace / database span đã thấy:
DBM query signature / sample đã thấy:
Mức liên kết đạt được: instance / query group / execution
Sampling và phạm vi thời gian đã kiểm tra:
So sánh latency nào hợp lệ:
Khoảng dữ liệu còn thiếu:
Giả thuyết và probe tiếp theo:
Cấu hình tạm thời cần khôi phục:
```

Kết thúc lab bằng cách dừng workload, khôi phục sampling hoặc cấu hình tạm thời và giữ lại bằng chứng không chứa secrets. Nếu thử nhiều version hoặc mode, ghi rõ lượt nào tạo ra sample và trace nào để tránh lấy dữ liệu cũ làm kết quả cho cấu hình mới.

Bạn đạt mục tiêu khi đi được giữa ngữ cảnh request trong APM và bằng chứng SQL trong DBM, đồng thời nói rõ mình đang xem service, nhóm query hay một lần thực thi. Từ đó, việc điều tra lỗi và độ trễ có thể bám vào đúng nguồn dữ liệu, thay vì dựa trên sự giống nhau của câu SQL hoặc một đường dẫn có sẵn trong giao diện.