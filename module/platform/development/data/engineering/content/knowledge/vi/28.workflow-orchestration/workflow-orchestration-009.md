# Đánh giá Airflow, Dagster, Prefect và công cụ tương đương

## 1. Đánh giá một phương án triển khai, không chỉ một tên sản phẩm

Airflow, Dagster và Prefect đều có thể tham gia điều phối công việc dữ liệu. Câu hỏi hữu ích là: **phương án nào đáp ứng workload và cách vận hành của đội với chi phí, độ phức tạp và mức rủi ro có thể chấp nhận?**

Một phương án đánh giá cần được định danh đủ:

```text
sản phẩm
+ phiên bản core
+ phiên bản provider/integration
+ mô hình triển khai
+ hạ tầng thực thi
+ cơ chế lưu trạng thái và log
+ gói dịch vụ, nếu dùng dịch vụ quản lý
```

“Airflow trên Kubernetes tự vận hành” và một dịch vụ Airflow được quản lý có thể khác nhau đáng kể về quyền cấu hình, nâng cấp, chi phí và trách nhiệm xử lý sự cố. Điều tương tự áp dụng khi so sánh Dagster OSS với Dagster+ hoặc Prefect server tự vận hành với Prefect Cloud.

Bài tham chiếu tài liệu được kiểm tra khi soạn: nhánh Airflow 3.x, tài liệu Dagster hiện hành và Prefect 3. Các trang tài liệu động có thể thay đổi; hồ sơ PoC phải chốt phiên bản cài thực tế. Số liệu chấm điểm ở phần sau là dữ liệu giả lập để học phương pháp, không phải benchmark của ba sản phẩm.

Mục tiêu của bài:

- Chuyển nhu cầu Data Engineering thành tiêu chí có thể kiểm chứng.
- Hiểu điểm xuất phát của mô hình DAG/task, asset và flow/task.
- So sánh khả năng phục hồi, phân vùng, tích hợp dbt/Spark và vận hành.
- Thiết kế cùng một PoC cho các ứng viên.
- Phân biệt tính năng được mô tả, tính năng đã thử và kết quả đã vận hành.
- Ghi một quyết định có thể review và xem xét lại.

## 2. Đặt orchestrator vào đúng vị trí của nền tảng

Orchestrator quản lý ý định thực thi, phụ thuộc, trạng thái và việc phục hồi. Nó không tự thay thế kho dữ liệu, Spark, dbt, hệ lưu trữ snapshot hoặc công cụ kiểm tra chất lượng.

```mermaid
flowchart TD
    R["Yêu cầu: partition, snapshot, code version"] --> O["Lớp điều phối"]
    O --> E["Môi trường thực thi"]
    E --> D["dbt / SQL / Spark / ứng dụng xử lý"]
    D --> S["Kho dữ liệu / lakehouse / object storage"]
    O --> M["Metadata, trạng thái, log, lineage"]
    D --> M
    M --> U["Vận hành và người dùng sản phẩm dữ liệu"]
```

Trong mỗi phương án, phải xác định:

| Lớp | Câu hỏi |
|---|---|
| Điều phối | Ai nhận lịch/sự kiện và quyết định công việc nào chạy? |
| Thực thi | Process, container, pod hay dịch vụ ngoài nào thực hiện? |
| Dữ liệu | Đầu vào/đầu ra thực sự được lưu ở đâu? |
| Trạng thái | Task/run/asset state được ghi và phục hồi như thế nào? |
| Quan sát | Log, metric, metadata và bằng chứng chất lượng liên kết ra sao? |
| Công bố | Ai bảo đảm kết quả hợp lệ được đưa đến người dùng? |

Không truyền dữ liệu lớn qua cơ chế kết quả nhỏ của orchestrator chỉ vì API cho phép. Có thể truyền URI, snapshot ID, partition key và checksum; dữ liệu thực nằm ở hệ lưu trữ phù hợp.

Một graph đẹp trên UI chứng minh workflow được mô hình hóa, chưa chứng minh nguồn dữ liệu đầy đủ hoặc đầu ra có thể chạy lại an toàn.

## 3. Viết hồ sơ workload trước khi lập shortlist

Tình huống tự đặt trong bài: một đội có 6 kỹ sư dữ liệu và 2 người phụ trách nền tảng, xây dựng 40 sản phẩm dữ liệu. Đội dùng SQL/dbt trong kho dữ liệu, một số tác vụ Spark trên Kubernetes và dữ liệu đầu vào trong object storage.

Các yêu cầu minh họa:

| Nhóm | Nhu cầu |
|---|---|
| Lịch | Báo cáo ngày và đồng bộ theo giờ |
| Sự kiện | Phân vùng được công bố có thể đánh thức downstream |
| Lịch sử | Backfill một tập ngày cụ thể mà không đổi sang ngày hiện tại |
| Quy mô | Khoảng 2.000 task instance/ngày, có đợt fan-out lớn hơn thông thường |
| Chất lượng | Kiểm tra chặn công bố khi dữ liệu không hợp lệ |
| Phục hồi | Retry không tạo tác động đầu ra trùng |
| Thực thi | SQL, dbt và Spark; không bắt buộc mọi bước chạy trên cùng loại hạ tầng |
| Dữ liệu nhạy cảm | Phải kiểm soát vị trí lưu metadata, log và quyền truy cập |
| Đội ngũ | Có năng lực Python và Kubernetes, nguồn lực trực vận hành có giới hạn |
| Bảo trì | Cần quy trình nâng cấp, backup, khôi phục và theo dõi tích hợp |

Các số này mô tả tình huống học tập, không phải ngưỡng năng lực của bất kỳ sản phẩm nào.

Nên bổ sung các đặc trưng thường bị bỏ quên:

- Fan-out tối đa của một run, không chỉ tổng số task mỗi ngày.
- Thời gian chờ nguồn và số điều kiện cùng tồn tại.
- Tỷ lệ task ngắn, job dài và job ngoài tiến trình.
- Số nhóm tác giả code, mức cô lập dependency và quyền triển khai.
- Số partition phải hiển thị và giữ lịch sử.
- Tần suất code/schema thay đổi.
- Ai xử lý sự cố lúc không có tác giả workflow.
- Mức phụ thuộc vào UI, API hoặc công cụ catalog bên ngoài.

Một hệ thống chạy 2.000 task dài trong ngày có hành vi khác một hệ thống tạo 2.000 task trong vài phút. Tổng theo ngày chưa đủ để sizing scheduler, metadata store hoặc hạ tầng thực thi.

## 4. Tách điều kiện bắt buộc khỏi tiêu chí chấm điểm

Một phương án không đáp ứng điều kiện bắt buộc không nên thắng chỉ vì có UI thuận tiện hoặc nhiều integration.

Ví dụ các điều kiện bắt buộc của tình huống:

| Điều kiện | Bằng chứng cần có | Trạng thái hợp lệ |
|---|---|---|
| Chạy trong ranh giới hạ tầng được chấp thuận | Sơ đồ, luồng mạng, cấu hình triển khai | PASS / FAIL / UNKNOWN |
| Không công bố đầu ra khi kiểm tra chặn thất bại | Kịch bản PoC có lỗi dữ liệu | PASS / FAIL / UNKNOWN |
| Chạy lại đúng partition và code/đầu vào đã chọn | Run request và output lineage | PASS / FAIL / UNKNOWN |
| Không nhân đôi tác động khi retry sau lỗi | Đối chiếu output và lịch sử attempt | PASS / FAIL / UNKNOWN |
| Có cách backup/khôi phục trạng thái | Runbook và thử nghiệm phù hợp | PASS / FAIL / UNKNOWN |
| Có chủ sở hữu vận hành | Phân công trách nhiệm và quy trình | PASS / FAIL / UNKNOWN |

`UNKNOWN` không đồng nghĩa `FAIL`, nhưng cũng không được tự đổi thành `PASS`. Nó là một việc cần kiểm chứng trước quyết định phụ thuộc vào điều kiện đó.

Sau các điều kiện bắt buộc, mới chấm các tiêu chí ưu tiên như:

- Mức phù hợp với mô hình dữ liệu và partition.
- Thời gian phát triển/thay đổi workflow.
- Khả năng điều tra và phục hồi sự cố.
- Gánh nặng vận hành.
- Chi phí tích hợp với hệ đang có.
- Tổng chi phí và khả năng chuyển đi.

Cần ghi rõ phương án tự vận hành hay dịch vụ nào đang được xét. Một tính năng có trong tài liệu của sản phẩm không tự chứng minh nó có trong phiên bản, gói hoặc môi trường dự kiến.

## 5. Ba mô hình xuất phát và cách đọc chúng

Các mô hình dưới đây giúp định hướng thử nghiệm; chúng không chia ba sản phẩm thành ba tập tính năng loại trừ nhau.

| Điểm xuất phát | Cách đặt câu hỏi | Giá trị khi phù hợp | Việc vẫn phải kiểm tra |
|---|---|---|---|
| DAG/task | Bước nào phụ thuộc bước nào? | Nhìn rõ luồng thực thi và thao tác task/run | Partition, dữ liệu được tạo và quan hệ lineage |
| Asset | Dữ liệu nào nên tồn tại, được tạo từ đâu? | Gắn graph với sản phẩm dữ liệu và trạng thái phân vùng | Thực thi, công bố và phụ thuộc ngoài hệ thống |
| Flow/task | Hàm Python điều khiển công việc ra sao? | Diễn đạt logic ứng dụng và quyết định lúc chạy | Phục hồi, phiên bản, tài nguyên và quan sát dữ liệu |

Không dùng nhãn “tĩnh” và “động” để kết luận vội. Có nhiều loại động:

1. Tạo định nghĩa workflow từ cấu hình.
2. Chọn nhánh lúc thực thi.
3. Fan-out theo danh sách chỉ biết sau một task upstream.
4. Tạo thêm partition/dataset theo thông tin nguồn.
5. Chọn môi trường thực thi cho một run.

Một công cụ có thể hỗ trợ một số loại rất tốt và yêu cầu cách mô hình hóa khác cho loại còn lại. PoC phải nêu rõ loại động nào cần được chứng minh.

Cũng không đồng nhất asset với dữ liệu nằm trong orchestrator. Asset có thể đại diện một bảng hoặc tệp do hệ thống khác lưu; điều cần đánh giá là bằng chứng, dependency, version và trạng thái được liên kết thế nào.

## 6. Airflow: điều gì được xác nhận, điều gì cần PoC?

Airflow mô hình workflow bằng DAG chứa task và quan hệ phụ thuộc. Kiến trúc gồm các thành phần điều phối, API/UI, xử lý định nghĩa và metadata; executor cùng cấu hình thực thi quyết định cách task chạy. Providers và operator giúp kết nối các hệ thống ngoài. [Tài liệu kiến trúc Airflow](https://airflow.apache.org/docs/apache-airflow/stable/concepts/overview.html).

Airflow có task mapping lúc runtime dựa trên đầu ra upstream. Vì vậy câu “Airflow chỉ có graph tĩnh đã biết hết lúc viết code” không đủ chính xác để làm tiêu chí loại. [Tài liệu Airflow về mapped tasks](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/dynamic-task-mapping.html).

Airflow cũng có asset-aware scheduling, bao gồm các cách kết hợp tín hiệu asset và lịch. Phải kiểm tra ngữ nghĩa của timetable/asset expression trong phiên bản sử dụng. [Tài liệu Airflow về asset-aware scheduling](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html).

**Giả thuyết đáng kiểm chứng:** nếu đội đã có nhiều DAG, quy trình task/run và tích hợp với các hệ thống đang dùng, tiếp tục hoặc chuẩn hóa Airflow có thể giảm chi phí chuyển đổi.

**Những câu hỏi PoC nên trả lời:**

- Một partition nghiệp vụ được truyền và hiển thị qua các task thế nào?
- Khi một bước thất bại, người vận hành chọn chạy lại phần nào và đọc đầu vào nào?
- Fan-out runtime của workload thực tế có làm metadata hoặc UI khó dùng không?
- Sensor dài hạn có giữ worker/pool không; cơ chế chờ nào được triển khai?
- Provider cần dùng có đúng khả năng submit, theo dõi, hủy và lấy log remote job không?
- Việc deploy/nâng cấp core, provider và dependency Python được cô lập ra sao?
- Bằng chứng chất lượng và lineage của dbt/Spark xuất hiện ở đâu?

Không chấm điểm “tích hợp tốt” chỉ vì tên dịch vụ xuất hiện trong danh sách provider. Cần dùng đúng API, chế độ xác thực và đường thực thi của tổ chức.

## 7. Dagster: đánh giá qua sản phẩm dữ liệu và partition

Dagster định nghĩa asset là một đối tượng trong lưu trữ bền vững, như bảng, tệp hoặc mô hình; định nghĩa asset mô tả dữ liệu nên tồn tại và cách tạo/cập nhật nó. Đây là điểm xuất phát thuận tiện khi người dùng quan tâm “partition nào của sản phẩm đã có?” bên cạnh “task nào đã chạy?”. [Tài liệu Dagster về assets](https://dagster.io/docs/guides/build/assets).

Dagster có các cách mô hình partition theo thời gian, danh mục tĩnh, nhiều chiều và thông tin động. Cần chọn kiểu và mapping dependency theo workload, không chỉ thêm một ngày vào tên asset. [Tài liệu Dagster về partitioning assets](https://dagster.io/docs/guides/build/partitions-and-backfills/partitioning-assets).

Asset checks biểu diễn các kiểm tra thuộc tính dữ liệu. Có kết quả kiểm tra trên UI chưa đủ chứng minh nó đã chặn công bố đúng cách; chính sách chặn cần được cấu hình và thử. [Tài liệu Dagster về asset checks](https://dagster.io/docs/guides/test/asset-checks).

Với OSS, phải đánh giá các dịch vụ dài hạn, kho trạng thái, run launcher/executor và cách code location được triển khai. Chạy được một asset cục bộ chưa chứng minh cả quy trình lịch/sensor và thực thi phân tán đã sẵn sàng. [Tài liệu kiến trúc triển khai Dagster OSS](https://dagster.io/docs/deployment/oss/oss-deployment-architecture).

**Giả thuyết đáng kiểm chứng:** nếu pain point chính là quản lý sản phẩm dữ liệu, phụ thuộc theo partition, kiểm tra và trạng thái materialization, mô hình asset có thể làm quy trình của đội rõ hơn.

**Những câu hỏi PoC nên trả lời:**

- Bảng dbt, tác vụ Spark và dữ liệu ngoài được mô hình thành asset ở mức chi tiết nào?
- Partition mapping của báo cáo ngày, tháng và dữ liệu tham chiếu có đúng không?
- Chất lượng thất bại có ngăn downstream/công bố theo chính sách không?
- Một backfill nhiều ngày được chọn, giới hạn và theo dõi thế nào?
- Khi một asset có nhiều bước xử lý, người vận hành điều tra lỗi ở mức nào?
- Code location, dependency và quyền giữa các nhóm được cô lập thế nào?
- Đội có phải duy trì một graph dữ liệu trùng với catalog khác hay có thể đồng bộ?

Không suy rằng dùng asset đồng nghĩa tổ chức đã có một catalog doanh nghiệp hoàn chỉnh, lineage cấp cột hoặc chính sách dữ liệu đầy đủ. Phải kiểm tra phạm vi thực tế và công cụ bổ sung.

## 8. Prefect: đánh giá qua flow Python và môi trường thực thi

Trong Prefect, flow được định nghĩa bằng hàm Python có decorator; task/flow state, tham số và các cơ chế như retry/timeout được gắn vào vòng đời thực thi. Logic Python vẫn cần được thiết kế sao cho có thể quan sát và phục hồi. [Tài liệu Prefect về flows](https://docs.prefect.io/v3/concepts/flows).

Deployment lưu metadata để chạy flow từ xa, theo lịch hoặc sự kiện. Work pool kết nối lớp điều phối với hạ tầng thực thi; một số loại dùng worker, các loại khác có mô hình gửi việc khác. Vì vậy không coi “worker” là thành phần bắt buộc giống nhau cho mọi deployment Prefect. [Tài liệu Prefect về deployments](https://docs.prefect.io/v3/concepts/deployments), [work pools](https://docs.prefect.io/v3/concepts/work-pools).

Gọi task trực tiếp và submit task cho runner có ngữ nghĩa đồng thời khác nhau. Không suy rằng một vòng for gọi task Python sẽ tự chạy song song; cần chốt task runner, dependency và cách chờ kết quả. [Tài liệu Prefect về task runners](https://docs.prefect.io/v3/concepts/task-runners).

Automations có thể phản ứng với sự kiện hoặc sự vắng mặt của sự kiện được mong đợi. Phải kiểm tra trigger/action, phạm vi phiên bản và môi trường triển khai. [Tài liệu Prefect về automations](https://docs.prefect.io/v3/concepts/automations).

**Giả thuyết đáng kiểm chứng:** nếu đội có nhiều chương trình Python với nhánh quyết định lúc chạy và muốn thêm trạng thái, retry, lịch và triển khai từ xa, mô hình flow/task có thể phù hợp với cách viết ứng dụng đang có.

**Những câu hỏi PoC nên trả lời:**

- Phần nào cần là task để có retry và quan sát riêng?
- Task gọi trực tiếp, task submit và nested flow ảnh hưởng trạng thái/phục hồi thế nào?
- Work pool/queue và giới hạn đồng thời bảo vệ SQL/Spark ra sao?
- Code được lấy từ commit/image nào; worker có chạy đúng bản không?
- Partition/backfill và lineage dữ liệu cần mô hình thêm bao nhiêu?
- Khi host biến mất, trạng thái run và remote job được đối soát thế nào?
- Tính năng quản trị cần dùng có trong server/gói dịch vụ dự kiến hay không?

Không chấm điểm cao chỉ vì demo ban đầu ít dòng. Cần tính cả những phần phải thêm để có thể xử lý sự cố và công bố dữ liệu đúng.

## 9. Bảng so sánh để đặt câu hỏi, không để kết luận thay PoC

| Khía cạnh | Airflow | Dagster | Prefect |
|---|---|---|---|
| Điểm xuất phát thường dùng | DAG/task và vòng đời run | Asset, dependency và materialization; có job/op | Flow/task là hàm Python và vòng đời run |
| Khi cần xem “bước nào hỏng?” | Đánh giá thao tác task/run và log | Đánh giá bước thực thi bên trong asset/job | Đánh giá task/flow state và log |
| Khi cần xem “partition nào thiếu?” | Kiểm tra cách mô hình và liên kết metadata | Kiểm tra định nghĩa partition và mapping | Kiểm tra cách tham số hóa, metadata và registry |
| Khi cần runtime fan-out | Kiểm tra task mapping và giới hạn | Kiểm tra cách mô hình động phù hợp | Kiểm tra submit/map/runner và giới hạn |
| Khi chờ nguồn/remote job | Kiểm tra sensor/deferral và provider | Kiểm tra sensor/automation và vòng đời run | Kiểm tra automation/flow/task và cách chờ |
| Khi tích hợp dbt/Spark | Kiểm tra provider và đường submit/observe/cancel | Kiểm tra integration, asset mapping và execution | Kiểm tra integration/callable và deployment |
| Khi triển khai nhiều nhóm | Chốt cách đóng gói, quyền, executor, môi trường | Chốt code location, launcher/executor, quyền | Chốt deployment, work pool, worker/runner, quyền |
| Khi chuyển sang dịch vụ quản lý | Đối chiếu quyền cấu hình và trách nhiệm | Đối chiếu mô hình Dagster+ được chọn | Đối chiếu loại Cloud deployment/pool được chọn |

Các ô “kiểm tra” là chủ ý: bảng chỉ định **bằng chứng cần lấy**, không khẳng định ứng viên nào thiếu tính năng hoặc thắng trong mọi trường hợp.

Khi viết kết luận, tránh những câu khó kiểm chứng như:

- “Công cụ X luôn mở rộng tốt hơn.”
- “Công cụ Y chỉ phù hợp dự án nhỏ.”
- “Công cụ Z không hỗ trợ workflow động.”
- “Có lineage nên dữ liệu chắc chắn đúng.”
- “Đã có retry nên không thể tạo tác động trùng.”

Mỗi nhận định phải được thay bằng phiên bản, cấu hình, workload và kết quả cụ thể.

## 10. Công cụ tương đương có thể giải một phần bài toán khác

### Argo Workflows

Argo Workflows tổ chức công việc trong Kubernetes bằng các template, container, step hoặc DAG. Đây là ứng viên đáng kiểm chứng khi workload chủ yếu là container và đội đã vận hành Kubernetes. Cần đánh giá riêng lớp metadata sản phẩm dữ liệu, partition và catalog mà tổ chức cần. [Tài liệu Argo Workflows về core concepts](https://argo-workflows.readthedocs.io/en/latest/workflow-concepts/).

Không đồng nhất Argo Workflows với Argo CD. Một hệ thống quản lý triển khai GitOps và một workflow engine có trách nhiệm khác nhau, dù có thể cùng tồn tại trong hạ tầng.

### Temporal

Temporal tập trung vào workflow execution có trạng thái bền vững, có thể tiếp tục sau sự cố. Khi bài toán gồm quy trình ứng dụng dài, timer, tín hiệu và nhiều bước tương tác dịch vụ, cần xem liệu đó có phải lớp điều phối phù hợp hơn một scheduler batch. [Tài liệu Temporal về workflow execution](https://docs.temporal.io/workflow-execution).

Tác động ra môi trường được thực hiện qua Activities và vẫn cần thiết kế idempotency. Không hiểu durability của workflow thành bảo đảm mọi hệ ngoài chỉ nhận tác động đúng một lần. [Tài liệu Temporal về activity definitions](https://docs.temporal.io/activity-definition).

Temporal có thể tham gia một kiến trúc dữ liệu, nhưng khả năng phục hồi workflow không tự cung cấp trạng thái partition, mô hình asset hoặc lineage theo nhu cầu của nền tảng. Những phần đó cần được đánh giá riêng.

### Kubernetes CronJob hoặc scheduler sẵn có

Một job định kỳ đơn giản, độc lập có thể chỉ cần cơ chế lịch đang có trong hạ tầng. Kubernetes CronJob tạo Job theo lịch; việc tạo lịch có những tình huống bỏ lỡ/lặp cần được hiểu, và job nên chịu được thực thi lại. [Tài liệu Kubernetes về CronJob](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/).

Cần cân nhắc một nền tảng điều phối đầy đủ khi số phụ thuộc, quy trình phục hồi, backfill và khả năng quan sát vượt mức một job đơn giản. Nhưng cũng không bắt một đội vận hành nhiều dịch vụ chỉ để chạy một tác vụ độc lập ít thay đổi.

### Dịch vụ điều phối của nền tảng/cloud đang dùng

Đưa vào shortlist khi vị trí dữ liệu, cơ chế xác thực, cách submit job và vận hành đã nằm trong cùng nền tảng. Đánh giá giới hạn, ngữ nghĩa retry, versioning, quyền truy cập, chi phí và lối thoát ở chính dịch vụ dự kiến.

Không giả định một dịch vụ được quản lý sẽ giải quyết chất lượng đầu ra hoặc chính sách replay. Những trách nhiệm đó cần được ghi rõ trong thiết kế.

## 11. So sánh tự vận hành và dịch vụ quản lý

| Trách nhiệm | Tự vận hành cần có | Dịch vụ quản lý cần xác minh |
|---|---|---|
| Control plane | Cài đặt, scaling, giám sát, nâng cấp | Phạm vi nhà cung cấp quản lý và giới hạn |
| Metadata | Backup, restore, retention, migration | Chính sách lưu, xuất dữ liệu, khôi phục |
| Thực thi | Worker/container/pod và dependency | Compute nằm ở đâu, ai vá và cấp quyền |
| Mạng | Routing, firewall, endpoint, TLS | Kết nối private, egress, vùng triển khai |
| Danh tính | Xác thực, phân quyền, rotation | Tính năng có trong gói nào và phạm vi áp dụng |
| Log/quan sát | Thu thập, lưu, truy vấn, cảnh báo | Giới hạn, chi phí, xuất log/metric |
| Nâng cấp | Compatibility và rollback | Ai quyết định lịch nâng cấp, có trì hoãn không |
| Sự cố | On-call, runbook, RTO/RPO | SLA hỗ trợ, trách nhiệm và bằng chứng phục hồi |
| Chuyển đi | Xuất code/config/state | Định dạng và khả năng tái tạo môi trường khác |

Dịch vụ quản lý có thể giảm một phần công việc control plane, trong khi đội vẫn chịu trách nhiệm code, bí mật kết nối, worker trong hạ tầng của mình hoặc đầu ra dữ liệu. Ranh giới khác nhau theo phương án.

“Miễn phí giấy phép” không có nghĩa chi phí bằng 0. “Có phí dịch vụ” cũng không tự chứng minh tổng chi phí cao hơn. Phải cộng phần công việc đội sẽ thực sự phải làm.

Một sơ đồ trách nhiệm cần chỉ rõ ai được đánh thức khi scheduler không tạo run, khi worker không kết nối được API, khi metadata store không đáp ứng và khi Spark application chạy quá hạn. Nếu mọi ô đều ghi “nhà cung cấp”, cần kiểm tra lại hợp đồng và kiến trúc.

## 12. Bộ PoC chung: một sản phẩm dữ liệu có thể đối chiếu

Một PoC chỉ gồm “extract → transform → load thành công” thường không phân biệt được những vấn đề vận hành quan trọng. Cần cùng một hợp đồng dữ liệu và cùng các lỗi được đưa vào cho mọi ứng viên.

Tình huống PoC độc lập sau dùng ba partition:

| Partition | Các sự kiện đầu vào theo thứ tự | Tổng unique kỳ vọng |
|---|---|---:|
| `2025-03-01` | `E1=10`, `E2=20`, giao lại `E2=20` | 30 |
| `2025-03-02` | `E3=7`, `E4=8` | 15 |
| `2025-03-03` | `E5=0` | 0 |
| Tổng | 6 hàng vật lý, 5 event ID khác nhau | 45 |

Quy ước fixture:

- Mỗi partition có snapshot/manifest bất biến riêng.
- Event ID duy nhất trong fixture; giao lại phải có cùng partition và amount.
- Bản ghi amount bằng 0 hợp lệ.
- Dedup xảy ra trước phép tổng.
- Đầu ra theo khóa `(product, partition, revision)`.
- Replay cùng ý định không cộng thêm một bản sao vào tổng.
- Chất lượng thất bại chặn công bố.
- Code version và input snapshot được ghi cùng kết quả.
- Một lần thực thi thành công chưa được phép đồng nghĩa toàn bộ sản phẩm đúng nếu còn thiếu partition được yêu cầu.

Raw sum là 65 vì hàng giao lại E2 đóng góp thêm 20. Đầu ra đúng là 45. Đây là fixture số lượng nhỏ để phát hiện lỗi tác động trùng, không phải dữ liệu benchmark hiệu năng.

Một manifest minh họa:

```json
{
  "dataset": "raw_orders",
  "partition": "2025-03-01",
  "snapshot": "raw-orders-20250301-s1",
  "committed": true,
  "complete": true,
  "quality": "PASS"
}
```

Một yêu cầu chạy:

```json
{
  "product": "daily_orders_total",
  "partition": "2025-03-01",
  "revision": 1,
  "input_snapshot": "raw-orders-20250301-s1",
  "code_version": "orders-total-v1",
  "request_key": "daily_orders_total:2025-03-01:r1:orders-total-v1"
}
```

Request key trên là biểu diễn ngắn cho fixture. Trong thực tế, khóa cần phản ánh đúng các thành phần tạo ý định xử lý, bao gồm snapshot vector hoặc chính sách cố định snapshot. Không dùng duy nhất ngày nếu cùng ngày có thể có nhiều code version hoặc revision được phép.

Bộ PoC phải cố định cách tính unique, dữ liệu nguồn và giao thức công bố trước khi chấm công cụ. Nếu mỗi adapter làm một phép tính khác nhau, chênh lệch không còn đo điều phối.

## 13. Oracle Python tự chứa cho đầu ra PoC

Oracle dưới đây dùng Python 3.11 và thư viện chuẩn. Người học có thể lưu thành `orchestration_oracle.py` và tự chạy bằng `python orchestration_oracle.py`.

Oracle không chạy Airflow, Dagster, Prefect, dbt hoặc Spark. Nó xác định kết quả dữ liệu cần đạt và minh họa công bố theo khóa ổn định trong một tiến trình.

```python
from __future__ import annotations

from dataclasses import dataclass


ROWS = (
    ("2025-03-01", "E1", 10),
    ("2025-03-01", "E2", 20),
    ("2025-03-01", "E2", 20),
    ("2025-03-02", "E3", 7),
    ("2025-03-02", "E4", 8),
    ("2025-03-03", "E5", 0),
)
EXPECTED = {
    "2025-03-01": 30,
    "2025-03-02": 15,
    "2025-03-03": 0,
}


def batch_truth(
    rows: tuple[tuple[str, str, int], ...]
) -> dict[str, int]:
    seen: dict[str, tuple[str, int]] = {}
    totals: dict[str, int] = {}
    for partition, event_id, amount in rows:
        fingerprint = (partition, amount)
        previous = seen.get(event_id)
        if previous is not None:
            if previous != fingerprint:
                raise ValueError("Conflicting duplicate event_id")
            continue
        seen[event_id] = fingerprint
        totals[partition] = totals.get(partition, 0) + amount
    return totals


@dataclass(frozen=True)
class Publication:
    product: str
    partition: str
    revision: int
    input_snapshot: str
    code_version: str
    amount: int


class MemoryPublisher:
    def __init__(self) -> None:
        self.records: dict[tuple[str, str, int], Publication] = {}

    def publish(
        self, record: Publication, *, quality_pass: bool
    ) -> bool:
        if not quality_pass:
            raise ValueError("Quality gate rejected publication")
        key = (record.product, record.partition, record.revision)
        previous = self.records.get(key)
        if previous is not None:
            if previous != record:
                raise ValueError("Publication key reused with new content")
            return False
        self.records[key] = record
        return True


def main() -> None:
    truth = batch_truth(ROWS)
    assert truth == EXPECTED
    assert sum(amount for _, _, amount in ROWS) == 65
    assert sum(truth.values()) == 45

    publisher = MemoryPublisher()
    for partition, amount in sorted(truth.items()):
        compact_date = partition.replace("-", "")
        record = Publication(
            product="daily_orders_total",
            partition=partition,
            revision=1,
            input_snapshot=f"raw-orders-{compact_date}-s1",
            code_version="orders-total-v1",
            amount=amount,
        )
        assert publisher.publish(record, quality_pass=True) is True
        # Replay cung y dinh, khong them mot tac dong dau ra.
        assert publisher.publish(record, quality_pass=True) is False

    assert len(publisher.records) == 3
    assert sum(r.amount for r in publisher.records.values()) == 45

    rejected = MemoryPublisher()
    sample = Publication(
        "daily_orders_total",
        "2025-03-01",
        1,
        "raw-orders-20250301-s1",
        "orders-total-v1",
        30,
    )
    try:
        rejected.publish(sample, quality_pass=False)
    except ValueError:
        pass
    else:
        raise AssertionError("Quality failure must reject publication")
    assert rejected.records == {}

    print(truth)
    print("raw=65 unique=45 publications=3 replay_added=0")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng để đối chiếu:

```text
{'2025-03-01': 30, '2025-03-02': 15, '2025-03-03': 0}
raw=65 unique=45 publications=3 replay_added=0
```

`MemoryPublisher` không bền vững, không có transaction phân tán và không xử lý tranh chấp nhiều worker. Nó chỉ là oracle về ngữ nghĩa đầu ra. Adapter PoC phải dùng sink/metadata có ràng buộc thích hợp và kiểm tra sau lỗi.

Trong fixture, revision 1 chứa code và snapshot đã chốt. Một thay đổi nội dung với cùng khóa bị từ chối. Nếu muốn công bố điều chỉnh, phải định nghĩa revision mới cùng chính sách lựa chọn bản được người dùng nhìn thấy; không sửa âm thầm để làm assert chạy qua.

## 14. Cùng kịch bản lỗi cho mọi ứng viên

| Mã | Kịch bản | Điều phải quan sát | Tiêu chí đạt |
|---|---|---|---|
| P1 | Chạy đủ ba partition | Tham số, task/run, output | Tổng 30, 15, 0 và toàn bộ 45 |
| P2 | Giao lại tín hiệu của ngày 01 | Event/request/attempt | Không thêm tác động đầu ra |
| P3 | Worker chết sau output commit, trước xác nhận điều phối | State phục hồi và sink | Replay không làm tổng thành 75 hoặc tạo bản trùng |
| P4 | Lỗi mạng tạm thời khi hỏi remote job | Retry probe và job ID | Không submit job mới do nhầm lỗi quan sát |
| P5 | Kiểm tra chất lượng thất bại | Trạng thái và công bố | Không có bản công bố hợp lệ cho request lỗi |
| P6 | Nguồn ngày 02 đến muộn | Trạng thái chờ, timeout, tài nguyên | Không dùng nhầm dữ liệu ngày khác |
| P7 | Backfill chỉ ngày 01 và 03 | Tập partition được chọn | Không chạy hoặc thay ngày 02 ngoài phạm vi |
| P8 | Fan-out theo danh sách runtime | Số task, giới hạn, metadata | Đúng tập việc và không vượt budget |
| P9 | Restart thành phần điều phối/theo dõi | Run đang sống và deadline | Không mất nghĩa vụ hoặc đặt lại thời hạn sai |
| P10 | Triển khai code version mới | Code thực thi và lineage | Đọc được bản nào chạy, không chỉ nhãn version |
| P11 | Hủy khi remote job đang chạy | Local state và remote state | Theo đúng chính sách hủy/tiếp tục |
| P12 | Một nhóm không có quyền sửa workflow nhóm khác | Quyền UI/API/code/runtime | Đúng ranh giới được yêu cầu |

Trong P3, nếu ngày 01 đã công bố 30 rồi bị append thêm 30, tổng toàn bộ từ 45 thành 75. Một hệ thống có thể tránh lỗi bằng replace/upsert, output version bất biến hoặc giao thức khác phù hợp sink. Không bắt mọi công cụ dùng cùng một primitive, nhưng phải cùng đáp ứng hợp đồng.

“Task thành công sau retry” chưa đủ để P3 đạt. Phải đọc lại output và bằng chứng công bố.

Với P8, có thể thử hai mức fan-out như 10 và 500 phần tử theo ngân sách PoC. Đây là quy mô thử do đội chọn, không phải ngưỡng được hứa cho sản phẩm. Ghi rõ task duration, payload, số worker, backend và giới hạn; không suy hiệu năng từ một con số đơn lẻ.

Nếu PoC không được phép đưa lỗi vào môi trường dùng chung, dùng môi trường cô lập với dữ liệu fixture. Kế hoạch PoC trong bài không cấp quyền hủy hay phá hạ tầng thật.

## 15. Adapter cần giữ cùng hợp đồng

Pseudocode chung:

```text
nhận request bất biến
    -> xác minh readiness của input_snapshot
    -> xử lý đúng partition
    -> chạy quality gate
    -> công bố theo khóa product/partition/revision
    -> ghi output reference, code version, attempt và lineage
```

Ánh xạ thí nghiệm có thể bắt đầu như sau:

| Hợp đồng | Adapter Airflow | Adapter Dagster | Adapter Prefect |
|---|---|---|---|
| Định nghĩa công việc | DAG/task | Asset/job/op theo mô hình đã chọn | Flow/task |
| Partition input | Run params/data interval được chốt | Partition key và mapping phù hợp | Flow parameters/registry được chốt |
| Fan-out | Task mapping theo danh sách runtime | Mô hình execution/partition động phù hợp | Submit/map và task runner phù hợp |
| Chất lượng chặn | Task/điều kiện chặn công bố | Check và chính sách chặn được cấu hình | Task/flow gate trước công bố |
| Remote job | Submit/observe/cancel adapter | Resource/integration và execution adapter | Callable/integration và execution adapter |
| Replay | Retry/rerun có khóa sink | Re-execution/materialization có khóa sink | Retry/rerun có khóa sink |
| Quan sát | Run/task cùng output metadata | Asset/partition/run cùng metadata | Flow/task cùng output metadata |

Bảng không tuyên bố các đối tượng ở mỗi cột có ngữ nghĩa hoàn toàn bằng nhau. Adapter cần bổ sung những phần còn thiếu để đạt hợp đồng, và công sức đó phải được tính vào kết quả.

Không đổi phép tính hoặc sinh thêm một tầng cache cho riêng ứng viên có nguy cơ chậm. Nếu cần tối ưu, ghi rõ biến thể và đánh giá các phương án tương đương.

Nên tách business logic khỏi wrapper điều phối:

```text
thư viện nghiệp vụ:
    parse -> dedup -> transform -> validate -> tạo output

adapter điều phối:
    nhận request -> chọn hạ tầng -> retry/quan sát -> gọi thư viện
```

Không bắt buộc mọi phép tính phải là Python. Logic SQL/dbt hoặc Spark vẫn có thể nằm ngoài lớp điều phối; wrapper truyền tham số, snapshot và code artifact rõ ràng.

## 16. Đo điều gì để so sánh công bằng?

### Khả năng đúng và phục hồi trước hiệu năng

Một phương án chạy nhanh nhưng công bố sai không thắng một phương án đáp ứng hợp đồng. Ghi PASS/FAIL/UNKNOWN cho các điều kiện bắt buộc trước khi so p95 latency.

Số liệu nên có:

| Nhóm | Phép đo | Cách diễn giải |
|---|---|---|
| Tác giả workflow | Thời gian thêm partition/nhánh/quality gate | Gồm review và kiểm chứng, không chỉ gõ code |
| Phục hồi | Thời gian từ lỗi đến output hợp lệ | Bao gồm điều tra và thao tác vận hành |
| Lập lịch | Từ eligible đến request/queue/start | Tách độ trễ control plane và hạ tầng |
| Thực thi | Runtime business logic | Giữ cùng dữ liệu và tài nguyên so sánh |
| Chờ | Worker/pool/connection bị giữ | Không chỉ CPU |
| Mở rộng | Metadata, queue delay, UI/API khi tăng fan-out | Chốt backend và cấu hình |
| Chi phí | Control plane, compute, lưu log, công sức | Không chỉ tiền license |
| Khả năng quan sát | Có xác định partition/snapshot/code gây lỗi không? | Đánh giá tác vụ điều tra cụ thể |

### Chốt môi trường

Với mỗi kết quả, lưu:

```text
candidate_id
core_version
integration_versions
deployment_model
code_commit_or_image_digest
metadata_backend
worker/executor/runner configuration
source_and_sink
dataset_fixture_version
concurrency_limits
test_case_id
observed_at
result
evidence_reference
```

Nếu một ứng viên chạy local process còn ứng viên khác phải tạo pod mới cho mỗi task, runtime đầu cuối không chỉ phản ánh scheduler. Nên có hai góc nhìn: cấu hình thực tế đội định dùng và các phần thời gian được tách lớp để hiểu nguyên nhân.

Giữ rõ cold start và warm run, cache bật/tắt, số lần lặp và cách tính percentile. Không dùng một lần chạy nhanh nhất làm kết luận năng lực sản xuất.

### Đo trải nghiệm vận hành bằng công việc cụ thể

Giao cho người không viết workflow một tình huống như: “partition ngày 02 bị thiếu, hãy tìm nguyên nhân và khôi phục đúng phạm vi”. Ghi các bước, thời gian, lỗi thao tác và bằng chứng họ tìm được.

Không chỉ hỏi “UI nào đẹp hơn?”. UI có ích khi nó giúp trả lời câu hỏi thực tế nhanh và chính xác, đặc biệt khi người vận hành không nhớ mọi chi tiết code.

## 17. Chấm điểm có trọng số và mức tin cậy

Một thang điểm minh họa:

| Điểm | Ý nghĩa |
|---:|---|
| 1 | Đáp ứng yếu hoặc cần thay đổi lớn |
| 2 | Đáp ứng một phần, còn nhiều việc bổ sung |
| 3 | Đáp ứng được với cấu hình/công sức chấp nhận được |
| 4 | Phù hợp tốt, có bằng chứng trong PoC |
| 5 | Phù hợp rất tốt với nhu cầu đã định nghĩa và có bằng chứng mạnh |

Điểm chỉ có ý nghĩa khi đi cùng tiêu chí và bằng chứng. “5 vì có tính năng” và “5 vì đội đã vận hành qua lỗi” có mức tin cậy khác nhau.

Trọng số minh họa cho tình huống:

| Tiêu chí | Trọng số |
|---|---:|
| Mô hình dữ liệu và partition | 25 |
| Phục hồi và vận hành sự cố | 20 |
| Trải nghiệm tác giả workflow | 15 |
| Gánh nặng vận hành nền tảng | 15 |
| Tích hợp với hệ đang có | 15 |
| Chi phí chuyển đi và tính di động | 10 |
| Tổng | 100 |

Công thức:

```text
weighted_score = tổng(weight_i × score_i / 5)
```

Điểm nằm trong khoảng 20–100 khi mọi tiêu chí đều có điểm 1–5. Không tự thêm điểm 0 cho `UNKNOWN` rồi xếp hạng như thể đã biết ứng viên đáp ứng yếu. Một bằng chứng chưa có cần được ghi thành khoảng trống, không trộn với kết quả xấu đã xác nhận.

Các trạng thái bằng chứng nên tách:

| Trạng thái | Có thể dùng để kết luận gì? |
|---|---|
| `DOC_CONFIRMED` | Tài liệu phiên bản mô tả khả năng |
| `POC_OBSERVED` | Đã quan sát trong môi trường PoC được ghi nhận |
| `OPERATED` | Đã có lịch sử vận hành với workload liên quan |
| `ASSUMED` | Giả thuyết cần kiểm chứng |
| `UNKNOWN` | Chưa có dữ kiện cần thiết |

Một sản phẩm có thể có điểm tổng tạm tính cao nhưng không đủ điều kiện ra quyết định vì ranh giới hạ tầng hoặc khả năng phục hồi còn UNKNOWN.

### Dữ liệu chấm điểm giả lập

Để tránh biến ví dụ thành bảng xếp hạng sản phẩm, dùng tên A, B, C. Chúng không tương ứng Airflow, Dagster hoặc Prefect.

| Phương án giả lập | Dữ liệu | Phục hồi | Tác giả | Vận hành | Tích hợp | Chuyển đi | Điểm tổng |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 3 | 4 | 4 | 3 | 5 | 3 | 73 |
| B | 5 | 4 | 3 | 3 | 4 | 3 | 77 |
| C | 3 | 4 | 5 | 4 | 3 | 4 | 75 |

Giả sử A và B đạt mọi điều kiện bắt buộc, còn C chưa kiểm chứng điều kiện mạng riêng. C có điểm tạm tính 75 nhưng **chưa đủ điều kiện** để xếp cùng các phương án đã đạt bắt buộc.

B dẫn A 4 điểm theo bộ trọng số này. Chênh lệch đó có thể nhỏ hơn độ không chắc chắn của việc chấm điểm; cần xem tiêu chí nào quyết định và công sức để thu thập bằng chứng còn thiếu.

## 18. Mã Python minh họa bộ lọc bắt buộc và tính độ nhạy

Khối mã dùng Python 3.11, không có dependency ngoài. Người học có thể lưu thành `candidate_score.py` và tự chạy. Toàn bộ điểm là dữ liệu giả lập của mục trước.

```python
from __future__ import annotations


WEIGHTS = {
    "data_model": 25,
    "recovery": 20,
    "authoring": 15,
    "operations": 15,
    "integration": 15,
    "exit": 10,
}
ALTERNATIVE_WEIGHTS = {
    "data_model": 10,
    "recovery": 15,
    "authoring": 30,
    "operations": 25,
    "integration": 10,
    "exit": 10,
}
SCORES = {
    "A": {
        "data_model": 3, "recovery": 4, "authoring": 4,
        "operations": 3, "integration": 5, "exit": 3,
    },
    "B": {
        "data_model": 5, "recovery": 4, "authoring": 3,
        "operations": 3, "integration": 4, "exit": 3,
    },
    "C": {
        "data_model": 3, "recovery": 4, "authoring": 5,
        "operations": 4, "integration": 3, "exit": 4,
    },
}
GATES = {
    "A": {
        "approved_network": "PASS",
        "safe_replay": "PASS",
        "quality_blocks_publish": "PASS",
    },
    "B": {
        "approved_network": "PASS",
        "safe_replay": "PASS",
        "quality_blocks_publish": "PASS",
    },
    "C": {
        "approved_network": "UNKNOWN",
        "safe_replay": "PASS",
        "quality_blocks_publish": "PASS",
    },
}


def weighted_score(
    scores: dict[str, int], weights: dict[str, int]
) -> float:
    if scores.keys() != weights.keys():
        raise ValueError("Criteria do not match")
    if sum(weights.values()) != 100:
        raise ValueError("Weights must sum to 100")
    if any(weight <= 0 for weight in weights.values()):
        raise ValueError("Weights must be positive")
    if any(score not in {1, 2, 3, 4, 5} for score in scores.values()):
        raise ValueError("Scores must be integers from 1 to 5")
    return sum(weights[key] * scores[key] / 5 for key in weights)


def eligible(gates: dict[str, str]) -> bool:
    if not gates:
        raise ValueError("Mandatory gates must be explicit")
    if any(value not in {"PASS", "FAIL", "UNKNOWN"} for value in gates.values()):
        raise ValueError("Unknown gate state")
    return all(value == "PASS" for value in gates.values())


def ranking(weights: dict[str, int]) -> list[tuple[str, float]]:
    # Gate UNKNOWN khong duoc xem la PASS.
    result = [
        (candidate, weighted_score(scores, weights))
        for candidate, scores in SCORES.items()
        if eligible(GATES[candidate])
    ]
    return sorted(result, key=lambda row: (-row[1], row[0]))


def main() -> None:
    assert weighted_score(SCORES["A"], WEIGHTS) == 73
    assert weighted_score(SCORES["B"], WEIGHTS) == 77
    assert weighted_score(SCORES["C"], WEIGHTS) == 75
    assert eligible(GATES["C"]) is False

    assert ranking(WEIGHTS) == [("B", 77.0), ("A", 73.0)]
    assert ranking(ALTERNATIVE_WEIGHTS) == [("A", 73.0), ("B", 69.0)]
    assert weighted_score(SCORES["C"], ALTERNATIVE_WEIGHTS) == 82

    print("baseline:", ranking(WEIGHTS))
    print("alternative:", ranking(ALTERNATIVE_WEIGHTS))
    print("C: ineligible; approved_network=UNKNOWN")


if __name__ == "__main__":
    main()
```

Kết quả kỳ vọng:

```text
baseline: [('B', 77.0), ('A', 73.0)]
alternative: [('A', 73.0), ('B', 69.0)]
C: ineligible; approved_network=UNKNOWN
```

Bộ trọng số thay thế ưu tiên tác giả và gánh nặng vận hành hơn mô hình dữ liệu. Thứ tự A/B đổi. C có điểm tạm tính 82 ở bộ này nhưng vẫn không đủ điều kiện vì UNKNOWN chưa được giải quyết.

Phân tích độ nhạy cho biết kết luận phụ thuộc mức nào vào ưu tiên. Nó không cho phép thay trọng số sau khi xem điểm chỉ để chọn ứng viên mình thích.

Một quy trình tốt là thống nhất tiêu chí/trọng số trước PoC, ghi lý do nếu thay đổi, rồi tính lại cho tất cả phương án. Nếu nhiều lựa chọn gần nhau, có thể chọn PoC bổ sung nhắm vào rủi ro quyết định thay vì thêm hàng chục tiêu chí ít quan trọng.

## 19. Tổng chi phí và công việc vận hành

Tổng chi phí nên được so trên cùng một khoảng thời gian và cùng phạm vi workload:

```text
TCO =
    dịch_vụ_hoặc_giấy_phép
  + control_plane
  + compute_thực_thi
  + metadata_log_lưu_trữ_và_truyền_dữ_liệu
  + công_sức_vận_hành_và_nâng_cấp
  + công_sức_tích_hợp_và_đào_tạo
  + chuyển_đổi
  + chi_phí_sự_cố_và_chuyển_đi_có_cơ_sở
```

Không cộng hai lần một thành phần đã nằm trong giá dịch vụ. Cũng không bỏ worker của đội ra khỏi phép tính chỉ vì control plane do bên khác quản lý.

Các câu hỏi cần có dữ liệu:

| Thành phần | Cần đo/xác nhận |
|---|---|
| Dịch vụ | Đơn vị tính phí, giới hạn và tính năng trong gói |
| Worker/compute | Thời gian hoạt động, idle, cold start, nhu cầu peak |
| Metadata/log | Lượng ghi, retention, backup, truy vấn, egress |
| Nâng cấp | Số lần, thời gian kiểm tra tích hợp, rollback |
| Vận hành | Giờ on-call, việc định kỳ, công sức phục hồi |
| Tích hợp | Adapter có sẵn dùng được đến đâu, phần nào tự viết |
| Đào tạo | Tác giả workflow, người trực, người quản trị |
| Chuyển đổi | Port code, kiểm chứng lịch sử, chạy song song, dọn cũ |
| Thoát nền tảng | Xuất cấu hình, metadata, artifact và tái lập |

Một tác vụ bảo trì 2 giờ mỗi tuần tương đương khoảng 104 giờ trong 52 tuần. Con số nhỏ ở một tuần có thể thành phần đáng kể khi xét cả năm. Đây là phép tính công sức minh họa, không phải dữ liệu vận hành của sản phẩm cụ thể.

Đối với sự cố, nên dùng lịch sử hoặc kịch bản rõ thay vì một khoản phạt tùy ý để làm ứng viên kém hấp dẫn. Có thể báo theo khoảng ước tính và ghi độ không chắc chắn.

Chi phí cơ hội cũng cần cụ thể: nếu đội dành một tháng duy trì adapter tùy biến, sản phẩm dữ liệu nào bị trì hoãn? Không cần quy đổi mọi thứ ra tiền nếu dữ kiện chưa đủ, nhưng phải nhìn thấy phần công việc này.

Không dùng số task/runs của demo để tự suy hóa đơn. Cần xác nhận đơn vị tính giá của đúng dịch vụ và gói đang xét tại thời điểm ra quyết định.

## 20. Khả năng di chuyển và phiên bản thực thi

Khả năng chuyển đi không chỉ là xuất được code Python. Những phần sau có thể tạo phụ thuộc:

- Ngữ nghĩa lịch, logical date và ánh xạ data interval.
- Cách chọn partition và mapping upstream.
- Quy tắc retry, timeout và tiếp tục sau lỗi.
- Cách cache, lưu result và tham chiếu output.
- Metadata lineage, quality và dashboard vận hành.
- Integration có API riêng hoặc field riêng của dịch vụ.
- Quyền, lịch sử audit và quy trình triển khai.
- Kiến thức runbook đã hình thành trong đội.

Có thể giảm phụ thuộc bằng cách giữ:

```text
business logic tách khỏi adapter điều phối
request/manifest có schema rõ
partition và snapshot là tham số bất biến
container/image hoặc code commit được chốt
giao thức công bố có khóa ổn định
log và lineage có định danh dùng ngoài UI
```

Nhưng không nên viết một framework trừu tượng quá lớn chỉ để hứa rằng mọi workflow sẽ chuyển công cụ miễn phí. Trừu tượng cũng có chi phí bảo trì và có thể làm mất tính năng hữu ích. Tập trung vào ranh giới cần chuyển thực sự.

Một nhãn `version="v3"` không luôn làm runtime tự lấy đúng code v3. Cần chốt artifact thật: Git commit, image digest hoặc cơ chế đóng gói có bảo đảm phù hợp. PoC P10 nên đọc bằng chứng artifact đã chạy, không chỉ chuỗi version người viết tự nhập.

Với snapshot đầu vào, lưu reference chưa đủ nếu retention xóa dữ liệu trước khi cần replay. Khả năng tái lập phụ thuộc cả code, cấu hình, dependency, quyền và vòng đời dữ liệu.

Lối thoát cần có một bài tập cụ thể, chẳng hạn: “tái tạo một partition trong môi trường mới bằng request, snapshot và artifact đã lưu mà không dựa vào context cục bộ của worker cũ”.

## 21. Chuyển đổi từ công cụ hiện tại

Một ứng viên chỉ tốt hơn trên giấy có thể không đủ bù công sức chuyển đổi. Cần so với phương án **cải thiện hệ hiện tại**, không chỉ với một cài đặt mới lý tưởng.

Kế hoạch chuyển đổi nên theo đơn vị có thể kiểm chứng, như một sản phẩm hoặc một nhóm partition, thay vì chuyển toàn bộ workflow trong một lần.

Một quy trình minh họa:

1. Chốt output contract, request identity và snapshot của sản phẩm thử.
2. Tách business logic khỏi wrapper cũ nếu cần.
3. Triển khai adapter mới trong môi trường cô lập.
4. Chạy đối chiếu trên cùng snapshot với đầu ra riêng.
5. Thử retry, lỗi công bố và backfill theo bộ PoC.
6. Chọn mốc chuyển quyền sở hữu lịch/sự kiện.
7. Ngăn hai hệ cùng công bố cho cùng output key ngoài thiết kế.
8. Theo dõi, có đường quay lại và chỉ dọn hệ cũ sau khi đủ bằng chứng.

Chạy song song có hai chế độ rất khác:

| Chế độ | Mục đích | Yêu cầu |
|---|---|---|
| Đối chiếu bóng | So kết quả của adapter mới | Ghi vùng riêng, không tác động đầu ra người dùng |
| Cùng nhận công việc sản xuất | Chia workload giữa hệ cũ/mới | Ranh giới partition/request và quyền công bố rõ |

Không để hai scheduler cùng là chủ sở hữu không phối hợp của một partition. Hai hệ có thể đều nghĩ mình có quyền retry, dẫn đến nhiều job và nhiều lần công bố.

Đường quay lại cũng phải bảo vệ đầu ra. Tắt hệ mới rồi bật hệ cũ có thể kích hoạt catchup hoặc xử lý lại công việc đã hoàn tất; cần đối soát request/output registry trước.

Một quyết định dừng chuyển đổi có thể hợp lý nếu:

- Lợi ích không xuất hiện trong workload thật.
- Một điều kiện bắt buộc không đạt.
- Công sức bổ sung vượt ngân sách đã định.
- Phục hồi trở nên khó hơn với đội hiện tại.
- Tích hợp trọng yếu không có đường vận hành đáng tin cậy.

Dừng một PoC chưa đạt không phải thất bại của phương pháp. Nó là một kết quả giúp tránh quyết định thiếu dữ kiện.

## 22. Kết luận có điều kiện cho tình huống

Không có bảng điểm sản phẩm thật trong bài, nên chưa thể tuyên bố ứng viên thắng cho đội minh họa. Có thể lập hướng kiểm chứng:

| Nhu cầu nổi trội được xác nhận | Hướng PoC đáng ưu tiên |
|---|---|
| Nhiều workflow task/run đang vận hành ổn định và chi phí chuyển cao | So cải thiện hệ hiện tại với một ứng viên mới trên cùng lỗi/partition |
| Khó biết sản phẩm/partition nào thiếu và phụ thuộc dữ liệu ra sao | Thử mô hình asset và so công sức ánh xạ vào hệ hiện tại |
| Nhiều chương trình Python có quyết định runtime và cần triển khai từ xa | Thử flow/task cùng runner, phục hồi và metadata cần bổ sung |
| Công việc chủ yếu là container, Kubernetes là nền tảng chuẩn | Đưa phương án container workflow vào shortlist |
| Quy trình ứng dụng dài với timer/tín hiệu và phục hồi trạng thái | Xác định có cần lớp durable workflow riêng không |
| Chỉ có vài job độc lập theo lịch | So với scheduler sẵn có trước khi thêm nền tảng lớn |

Đây là hướng đặt thí nghiệm, không phải khuyến nghị mua hoặc triển khai ngay một sản phẩm.

Một kết luận có thể review nên có dạng:

> Chọn phương án X, phiên bản và mô hình triển khai Y, cho workload Z. Các điều kiện bắt buộc đã đạt bằng các bằng chứng A/B/C. Lợi ích chính nằm ở hai tiêu chí có trọng số cao. Chưa dùng phương án này cho phạm vi Q vì còn thiếu bằng chứng. Xem xét lại khi quy mô, yêu cầu hoặc ranh giới vận hành thay đổi.

Không viết “chọn vì hiện đại” hoặc “chọn vì phổ biến”. Nếu quy mô cộng đồng hoặc hệ sinh thái ảnh hưởng quyết định, hãy chỉ ra tác động cụ thể: integration cần dùng, người trực có thể tuyển/đào tạo, thời gian xử lý vấn đề hoặc lịch sử tương thích.

## 23. Bài tập thực hành

1. Một ứng viên có điểm tổng 90 nhưng điều kiện bắt buộc về mạng là UNKNOWN. Có thể chọn ngay vì hơn ứng viên 80 đã PASS mọi điều kiện không?
2. Trong fixture, raw sum và unique sum là bao nhiêu? Vì sao số hàng vật lý không bằng số event ID unique?
3. Sau khi đã công bố cả ba partition, replay ngày 01 theo kiểu append thêm 30 sẽ làm tổng thành bao nhiêu? Task retry thành công có chứng minh output đúng không?
4. Vì sao “có retry” chưa đáp ứng kiểm tra P3 worker chết sau output commit?
5. Nêu ba loại workflow động khác nhau cần hỏi khi so sánh, thay vì dùng một nhãn “dynamic”.
6. Bảng A/B/C có phải bảng xếp hạng Airflow/Dagster/Prefect không? Vì sao không được gán tên sản phẩm vào những hàng đó?
7. Theo bộ trọng số gốc, A/B được xếp thế nào? Theo bộ thay thế thì sao? Điều này nói gì về ưu tiên?
8. Work pool trong Prefect, pool/quota task và worker slot có phải cùng một tài nguyên không? Cần kiểm tra điều gì?
9. Vì sao một nhãn code version chưa chắc đủ để tái lập run?
10. Đề xuất cách chạy song song hệ cũ và mới để so kết quả mà không cùng công bố vào bảng sản xuất.
11. Một đội chỉ chạy hai job độc lập mỗi ngày. Hãy nêu những bằng chứng cần có trước khi kết luận nên vận hành một nền tảng điều phối mới.
12. Viết một ADR ngắn cho một workload của bạn: phạm vi, điều kiện bắt buộc, shortlist, PoC, bằng chứng còn thiếu và mốc xem xét lại.

## 24. Tự đối chiếu

1. Không thể dùng điểm bù cho điều kiện bắt buộc chưa xác nhận. Cần giải quyết UNKNOWN hoặc thay đổi yêu cầu bằng một quyết định rõ, không âm thầm coi nó là PASS.
2. Raw sum 65, unique sum 45. Có sáu hàng nhưng E2 được giao lại nên chỉ có năm event ID khác nhau.
3. Tổng thành 75. Retry thành công chỉ mô tả trạng thái thực thi; cần đọc lại output và kiểm tra tác động không trùng.
4. Retry có thể thực hiện lại phần đã tác động đến sink. Cần giao thức commit/idempotency hoặc công bố có phiên bản phù hợp và đối soát sau lỗi.
5. Có thể nêu: tạo graph từ cấu hình; nhánh runtime; fan-out theo kết quả upstream; partition động; chọn hạ tầng runtime. Mỗi loại có cách thử riêng.
6. Không. Điểm hoàn toàn giả lập và tên A/B/C không ánh xạ sản phẩm. Gán tên sẽ tạo một kết luận benchmark không có bằng chứng.
7. Gốc: B = 77, A = 73. Thay thế: A = 73, B = 69. Thứ tự phụ thuộc ưu tiên; cần thống nhất trọng số trước và phân tích độ nhạy.
8. Không. Work pool mô tả cầu nối/cấu hình hạ tầng điều phối; giới hạn đồng thời và worker/runner có phạm vi riêng. Phải biết cơ chế thực tế của deployment, không suy từ cùng chữ “pool”.
9. Nhãn có thể chỉ là metadata. Phải chốt artifact thực thi, dependency, cấu hình, đầu vào và retention cần cho replay.
10. Chạy adapter mới trong vùng đầu ra riêng với cùng snapshot và request, so nội dung/lineage/quality; hệ cũ vẫn giữ quyền công bố sản xuất cho đến mốc chuyển có kiểm soát.
11. Cần xem phụ thuộc, yêu cầu phục hồi, backfill, on-call, chi phí vận hành, khả năng quan sát và rủi ro scheduler hiện tại. Ít job không tự loại nền tảng mới, nhưng cũng không tự biện minh cho nó.
12. ADR đạt yêu cầu khi người đọc hiểu phương án nào được chọn cho phạm vi nào, dựa vào bằng chứng nào và còn điều gì có thể làm thay đổi quyết định.

Một bài thực hành mở rộng là chấm cùng workload bằng hai bộ trọng số do hai vai trò đề xuất: tác giả workflow và người trực nền tảng. Chênh lệch cần được giải thích bằng trách nhiệm vận hành, không giải quyết bằng cách lấy trung bình thiếu lý do.

## 25. Mẫu hồ sơ đánh giá và quyết định

```yaml
evaluation:
  workload: "<sản phẩm hoặc nhóm workflow>"
  scope: "<điều phối, thực thi, metadata cần đánh giá>"
  baseline: "<phương án đang có và thay đổi khả thi>"
  date: "<ngày chốt bằng chứng>"
  owner: "<người chịu trách nhiệm quyết định>"

candidate:
  product: "<tên>"
  core_version: "<phiên bản>"
  integration_versions: "<các integration trọng yếu>"
  deployment_model: "<self-hosted hoặc dịch vụ/gói cụ thể>"
  execution_environment: "<process/container/pod/remote service>"
  code_artifact: "<commit hoặc image digest>"

mandatory_gates:
  approved_boundary:
    result: "<PASS/FAIL/UNKNOWN>"
    evidence: "<tham chiếu>"
  safe_replay:
    result: "<PASS/FAIL/UNKNOWN>"
    evidence: "<tham chiếu>"
  quality_blocks_publication:
    result: "<PASS/FAIL/UNKNOWN>"
    evidence: "<tham chiếu>"

comparison:
  criteria_and_weights: "<bảng đã thống nhất>"
  observations: "<phiên bản fixture, cấu hình và kết quả>"
  operating_cost: "<phạm vi, khoảng ước tính và giả định>"
  unknowns: "<việc cần kiểm chứng và người phụ trách>"

decision:
  selected_option: "<phương án cho phạm vi đã nêu>"
  reasons: "<các lý do có bằng chứng>"
  excluded_scope: "<phạm vi chưa được xác nhận>"
  migration_and_rollback: "<mốc chuyển quyền và bảo vệ output>"
  review_trigger: "<thay đổi nào dẫn tới xem xét lại>"
```

Đây là hồ sơ review minh họa, không phải cấu hình có thể nạp vào orchestrator.

Một hồ sơ tốt giúp người khác phân biệt rõ:

- Khả năng được tài liệu mô tả.
- Kết quả đã quan sát trong PoC.
- Kinh nghiệm vận hành có liên quan.
- Giả định và phần chưa được kiểm chứng.
- Trách nhiệm thuộc orchestrator và trách nhiệm thuộc dữ liệu/sink/hạ tầng.

Quyết định chọn công cụ có giá trị khi nó gắn với workload cụ thể, bằng chứng phục hồi và đội sẽ vận hành nó mỗi ngày.
