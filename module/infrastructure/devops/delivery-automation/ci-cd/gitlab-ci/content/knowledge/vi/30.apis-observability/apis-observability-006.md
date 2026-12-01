# Lập báo cáo độ ổn định, thời gian phản hồi và lỗi theo nhóm job

Một pipeline có thể gồm nhiều nhóm job với vai trò và đặc điểm khác nhau: build, kiểm thử, quét bảo mật, đóng gói và triển khai. Khi pipeline chậm hoặc thường xuyên thất bại, chỉ nhìn trạng thái tổng thể không cho biết nhóm job nào đang gây ra vấn đề. Cần thu thập dữ liệu job, nhóm theo tên, stage và Runner, sau đó tính các chỉ số có cùng cách hiểu qua từng khoảng thời gian.

GitLab cung cấp CI/CD Analytics để theo dõi xu hướng pipeline và Jobs/Pipelines REST API để lấy dữ liệu chi tiết. Có thể kết hợp Job Events và Pipeline Events webhook để nhận thay đổi trạng thái gần thời gian thực. Báo cáo tốt cần phân biệt kết quả cuối cùng của một job với các lần retry, thời gian chạy với thời gian chờ Runner và lỗi làm pipeline bị chặn với lỗi được cho phép bỏ qua.

## 1. Xác định câu hỏi mà báo cáo cần trả lời

Một báo cáo theo nhóm job thường cần trả lời bốn câu hỏi:

1. **Độ ổn định:** Nhóm job nào thường thành công, thất bại, bị hủy hoặc phải retry?
2. **Thời gian phản hồi:** Job mất bao lâu để thực thi sau khi Runner bắt đầu? Job phải chờ Runner bao lâu trước khi chạy?
3. **Nguồn lỗi:** Job thất bại do script, Runner, timeout, cấu hình hay dịch vụ phụ thuộc?
4. **Xu hướng:** Chỉ số có xấu đi theo thời gian, branch, pipeline source hoặc loại Runner nào không?

Phạm vi cần được xác định trước khi tính:

- Project hoặc danh sách project được đưa vào báo cáo.
- Khoảng thời gian, ví dụ 7 ngày gần nhất hoặc một sprint.
- Branch/ref và pipeline source cần so sánh.
- Có tính child pipeline hay không.
- Báo cáo theo kết quả cuối cùng của job hay theo từng lần thực thi.
- Những trạng thái nào thuộc mẫu số của tỷ lệ thành công/thất bại.

Không gộp các project, branch hoặc loại pipeline có đặc điểm khác nhau vào một tỷ lệ duy nhất nếu chúng có chính sách chạy khác nhau. Một pipeline scheduled chạy toàn bộ integration tests không nên được so sánh trực tiếp với pipeline merge request chỉ chạy lint và unit tests.

## 2. Nguồn dữ liệu trong GitLab

| Nguồn | Dữ liệu chính | Khi nào dùng |
|---|---|---|
| Analyze > CI/CD analytics | Số pipeline, success/failure rate, median và P95 duration. | Theo dõi xu hướng pipeline nhanh trong giao diện. |
| Jobs API | Job name, stage, status, duration, queued_duration, failure_reason, Runner, pipeline và timestamps. | Tạo báo cáo theo nhóm job và phân tích lỗi chi tiết. |
| Pipelines API | Pipeline status, source, ref, SHA, duration, queued duration, thời điểm tạo/chạy/kết thúc. | Lấy danh sách pipeline theo khoảng thời gian và nối job với pipeline. |
| Job Events webhook | Thay đổi trạng thái job và thông tin retry. | Cập nhật báo cáo gần thời gian thực. |
| Pipeline Events webhook | Thay đổi trạng thái pipeline. | Theo dõi pipeline hoàn tất hoặc chuyển trạng thái. |
| Job logs | Lệnh và thông báo lỗi thực tế. | Điều tra nguyên nhân sau khi số liệu chỉ ra nhóm job có vấn đề. |

### CI/CD Analytics có sẵn

Trong project, mở **Analyze > CI/CD analytics**. GitLab cung cấp các chỉ số pipeline như tổng số pipeline runs, median duration, failure rate, success rate và tỷ lệ trạng thái khác như canceled/skipped. Biểu đồ duration hiển thị median (P50) và P95; biểu đồ status cho biết phân bố successful, failed và other.

CI/CD Analytics có ở Free, Premium và Ultimate trên GitLab.com, Self-Managed và Dedicated. Tuy nhiên, phần **CI/CD job performance metrics** có điều kiện riêng:

- Được giới thiệu ở GitLab 18.9 trong trạng thái limited availability.
- Hiện được mô tả cho GitLab.com Premium/Ultimate.
- Không có mặc định trên GitLab Self-Managed hoặc Dedicated; cần cấu hình ClickHouse để xem job performance metrics.
- Bảng theo job name hiển thị P50 duration, P95 duration và failure rate.

Nếu instance không có phần job performance metrics, có thể tự tạo báo cáo từ Jobs API. Không suy ra rằng tính năng có sẵn chỉ vì project có trang CI/CD Analytics.

## 3. Những trường API cần thu thập

Jobs API trả về dữ liệu đủ để lập báo cáo theo nhóm:

| Trường | Ý nghĩa | Dùng trong báo cáo |
|---|---|---|
| **id** | Job ID duy nhất. | Khử trùng lặp và truy vết job. |
| **name** | Tên job trong pipeline. | Nhóm job theo chức năng. |
| **stage** | Stage của job. | Nhóm build/test/deploy hoặc stage tùy chỉnh. |
| **status** | success, failed, canceled, skipped, pending, running... | Đếm kết quả và trạng thái đang chờ. |
| **allow_failure** | Job có được phép thất bại mà không chặn pipeline không. | Phân biệt lỗi mềm và lỗi chặn pipeline. |
| **failure_reason** | Nguyên nhân thất bại do GitLab ghi nhận. | Phân loại sự cố ban đầu. |
| **duration** | Thời gian thực thi job, tính bằng giây. | Median, P95 và xu hướng thời gian chạy. |
| **queued_duration** | Thời gian job chờ trước khi bắt đầu. | Đo độ trễ do năng lực Runner hoặc lịch chạy. |
| **created_at** | Thời điểm tạo job. | Xác định khoảng thời gian và độ trễ trước khi chạy. |
| **started_at** | Thời điểm bắt đầu thực thi. | Tính thời gian chạy và kiểm tra dữ liệu thiếu. |
| **finished_at** | Thời điểm kết thúc. | Chỉ đưa job đã kết thúc vào chỉ số hoàn tất. |
| **runner / runner_manager** | Runner, manager, platform, architecture và trạng thái. | So sánh độ ổn định giữa các nhóm Runner. |
| **pipeline.id, pipeline.sha, ref, source** | Ngữ cảnh pipeline, commit, branch và nguồn kích hoạt. | Phân nhóm theo pipeline/ref/source. |
| **tag_list** | Tags của Runner/job trong phản hồi API. | So sánh nhóm Runner theo tag. |

Pipelines API cung cấp thêm status, source, ref, SHA, created_at, started_at, finished_at, duration, queued_duration và web_url. Dùng pipeline_id để nối job với pipeline tương ứng.

## 4. Phân biệt thời gian chạy và thời gian chờ

Trong báo cáo, không nên gộp mọi khoảng thời gian thành một chỉ số “response time”.

| Chỉ số | Cách hiểu | Nguyên nhân thường gặp khi tăng |
|---|---|---|
| Job execution duration | Thời gian job thực sự chạy sau khi bắt đầu. Jobs API cung cấp trường duration, đơn vị giây. | Build/test nặng, dependency lớn, script kém hiệu quả, CPU/disk/network chậm. |
| Job queued duration | Thời gian job chờ Runner nhận thực thi. Jobs API cung cấp trường queued_duration, đơn vị giây. | Thiếu Runner, concurrency thấp, tag không khớp, Runner offline hoặc tải cao. |
| Pipeline duration | Thời gian tổng hợp của pipeline theo cách GitLab tính. | Nhiều stage nối tiếp, job chậm, phụ thuộc hoặc khoảng trống giữa các nhóm job. |
| API collection latency | Thời gian hệ thống báo cáo mất để gọi REST API và nhận phản hồi. | API rate limit, mạng, GitLab quá tải hoặc phân trang quá nhiều. |

Một job có thể chạy nhanh nhưng chờ Runner rất lâu. Nếu chỉ theo dõi duration, nhóm sẽ không thấy vấn đề capacity. Ngược lại, queued_duration thấp nhưng duration cao thường chỉ ra workload hoặc script cần tối ưu.

Pipeline duration không bằng tổng duration của tất cả job. Nhiều job chạy song song nên cộng duration sẽ đếm trùng thời gian. GitLab tính tổng thời gian pipeline theo phần hợp của các khoảng chạy job; thời gian pending/queue bị loại khỏi phép tính. Với job retry, lần chạy ban đầu bị bỏ khỏi tổng pipeline duration và chỉ lần chạy mới nhất được tính.

## 5. Định nghĩa chỉ số ổn định

Để các nhóm có thể so sánh, phải công bố cách tính và mẫu số. Một cách tính đơn giản cho kết quả cuối cùng của job:

| Chỉ số | Công thức | Cách đọc |
|---|---|---|
| Completed jobs | Số job có trạng thái terminal và đã kết thúc. | Quy mô mẫu trong kỳ. |
| Success rate | success / (success + failed) × 100% | Tỷ lệ job kết thúc thành công trong số job success/failed. |
| Failure rate | failed / (success + failed) × 100% | Tỷ lệ job thất bại trong số job success/failed. |
| Canceled rate | canceled / completed jobs × 100% | Tỷ lệ job bị hủy. Báo cáo riêng để không nhầm với lỗi script. |
| Retry rate | logical jobs có ít nhất một lần retry / logical jobs × 100% | Tỷ lệ job cần chạy lại. |
| Soft-failure count | Số job failed có allow_failure=true. | Lỗi không chặn pipeline nhưng vẫn cần theo dõi. |

Với success/failure rate, mẫu số loại canceled, skipped, manual, pending, running và các trạng thái chưa hoàn tất. Hiển thị riêng các trạng thái này để người đọc biết vì sao tổng tỷ lệ không cộng thành 100%.

Một job có allow_failure=true vẫn có status failed. Nên giữ nó trong raw failure count và báo riêng số soft failures; nếu chỉ đếm pipeline failed, các lỗi này có thể bị che khuất.

### Phân biệt kết quả cuối cùng với từng lần retry

Jobs API theo pipeline mặc định không trả về các job đã retry. Có thể đặt include_retried=true để lấy cả những lần chạy trước. Dùng hai chế độ cho hai mục đích:

- **Kết quả cuối cùng:** dùng mặc định include_retried=false. Đây là góc nhìn phù hợp để đo kết quả job cuối cùng của pipeline.
- **Retry và độ ổn định thực thi:** dùng include_retried=true hoặc Job Events có retries_count để đếm số lần chạy lại và tìm job thường xuyên phải retry.

Không trộn mọi lần retry vào mẫu số success/failure chính mà không ghi rõ. Ví dụ, một job thất bại lần đầu rồi thành công sau retry có thể được tính là một kết quả cuối cùng thành công, đồng thời có một lần retry. Báo cáo nên hiển thị cả hai thông tin để không che giấu sự không ổn định.

Khi dùng include_retried=true, có thể nhóm các attempt theo pipeline ID và tên job đầy đủ (bao gồm phần mở rộng của matrix nếu có). Nhóm có nhiều job ID là nhóm đã chạy lại; retry count bằng số attempt trừ một. Nếu dùng Job Events, có thể dùng retries_count của event và đối soát với trạng thái hiện tại qua Jobs API.

## 6. Đo thời gian bằng P50 và P95

Trung bình có thể bị kéo lệch bởi một số job bất thường. Dùng percentile để hiểu thời gian điển hình và trường hợp chậm:

- **P50 (median):** một nửa số job có duration nhỏ hơn hoặc bằng giá trị này; một nửa còn lại lớn hơn hoặc bằng.
- **P95:** 95% số job hoàn tất trong khoảng thời gian bằng hoặc thấp hơn giá trị này; 5% chậm hơn.
- **P99:** hữu ích với workload lớn, nhưng dễ dao động khi số mẫu ít.

Tính riêng P50/P95 cho duration và queued_duration. Ví dụ:

| Nhóm job | Số mẫu | P50 chạy | P95 chạy | P50 chờ | P95 chờ |
|---|---:|---:|---:|---:|---:|
| unit_tests | 240 | 42 giây | 96 giây | 3 giây | 18 giây |
| build_image | 80 | 180 giây | 420 giây | 8 giây | 65 giây |
| deploy_staging | 32 | 55 giây | 88 giây | 5 giây | 12 giây |

Số liệu trong bảng chỉ minh họa cách trình bày. Luôn hiển thị số mẫu cùng percentile. P95 của nhóm chỉ có 3 lần chạy không có độ tin cậy như P95 của nhóm có hàng trăm lần chạy.

Chỉ đưa job đã có started_at, finished_at và duration hợp lệ vào phân tích duration. Job pending hoặc bị hủy trước khi bắt đầu có thể không có duration. Đừng tự gán 0 giây cho trường null, vì điều đó làm percentile thấp giả tạo.

## 7. Phân loại lỗi theo nhóm job

Trường failure_reason là điểm bắt đầu để chia nhóm sự cố:

| Nhóm nguyên nhân | Ví dụ dữ liệu | Hướng điều tra |
|---|---|---|
| Script/application | script_failure | Xem log job, test assertion, command exit code và thay đổi commit. |
| Runner/system | runner_system_failure | Kiểm tra Runner manager, executor, host, container runtime và network. |
| Timeout/stuck | stuck_or_timeout_failure, job_execution_timeout | Xem queue time, timeout cấu hình, thời lượng job và trạng thái Runner. |
| API/scheduler | api_failure, scheduler_failure | Kiểm tra GitLab API, scheduler, service phụ thuộc và thời điểm xảy ra. |
| Runner configuration | runner_configuration_error | Kiểm tra executor, image, volumes, tags và cấu hình Runner. |

Các giá trị failure reason có thể thay đổi theo phiên bản GitLab và loại lỗi. Hãy giữ nguyên giá trị gốc trong dữ liệu thô, sau đó ánh xạ sang nhóm phân tích nội bộ. Nếu failure_reason là null hoặc không đủ chi tiết, cần đọc job log để xác định nguyên nhân.

Không đưa toàn bộ job log vào báo cáo tổng hợp. Log có thể chứa dữ liệu nhạy cảm hoặc secret bị in nhầm. Lưu job ID và URL để người có quyền mở log trong GitLab khi cần điều tra.

## 8. Chọn cách nhóm job

Nhóm theo name và stage là điểm bắt đầu:

| Khóa nhóm | Dùng khi |
|---|---|
| project_id + name | Theo dõi một job logic qua các pipeline của cùng project. |
| project_id + stage + name | Cùng tên job có thể xuất hiện ở stage khác nhau. |
| project_id + name + runner_type | So sánh job trên các loại Runner/executor. |
| project_id + name + ref | So sánh default branch với merge request hoặc release branch. |
| project_id + name + source | So sánh push, merge request, schedule, web và trigger pipelines. |

Đặt tên job ổn định giúp dữ liệu lịch sử có thể so sánh. Nếu đổi tên job, báo cáo có thể tạo một nhóm mới và làm chuỗi thời gian cũ bị chia đôi. Với matrix jobs, tên thực tế có thể chứa giá trị matrix; cần chuẩn hóa về job family bằng một mapping được quản lý, ví dụ test:linux:node22 và test:linux:node24 cùng thuộc unit_tests.

Không chỉ nhóm theo stage. Một stage test có thể chứa unit test, integration test, security test và performance test với thời gian, tỷ lệ lỗi và cách xử lý khác nhau.

## 9. Thu thập dữ liệu bằng Pipelines API và Jobs API

Dùng token chỉ có quyền đọc API cần thiết. Lưu token trong secret manager hoặc CI/CD variable được bảo vệ; không ghi token vào source, URL, log hoặc artifact. Ví dụ bên dưới dùng biến môi trường GITLAB_READ_API_TOKEN.

### Lấy pipeline trong khoảng thời gian

Endpoint liệt kê pipeline của project:

~~~text
GET /api/v4/projects/:id/pipelines
~~~

Ví dụ:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines?created_after=2026-11-24T00:00:00Z&created_before=2026-12-01T00:00:00Z&per_page=100&order_by=id&sort=desc"
~~~

Pipelines API hỗ trợ lọc theo created_after, created_before, ref, source, status và một số thuộc tính khác. Endpoint project pipelines dùng phân trang page/per_page; mặc định 20 kết quả, tối đa 100 mỗi trang. Theo dõi header Link để lấy trang tiếp theo.

Child pipelines không được trả về mặc định. Nếu báo cáo cần tính cả child pipelines, gọi thêm endpoint với source=parent_pipeline và khử trùng lặp theo pipeline ID. Sau khi đã có pipeline ID, Jobs API theo pipeline có thể trả về job của pipeline đó.

### Lấy job trong từng pipeline

Endpoint:

~~~text
GET /api/v4/projects/:id/pipelines/:pipeline_id/jobs
~~~

Ví dụ lấy kết quả cuối cùng:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=false"
~~~

Để điều tra các lần retry:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipelines/$PIPELINE_ID/jobs?per_page=100&include_retried=true"
~~~

Endpoint job-by-pipeline cũng phân trang. Với pipeline có nhiều job, phải lấy đủ các trang trước khi tính số lượng, tỷ lệ hoặc percentile.

### Lấy toàn bộ lịch sử job của project

Endpoint:

~~~text
GET /api/v4/projects/:id/jobs
~~~

Jobs API cho phép lọc theo scope trạng thái. Endpoint project jobs hỗ trợ cả offset và keyset pagination; khi lấy nhiều trang liên tiếp, GitLab khuyến nghị keyset pagination:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_READ_API_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/jobs?pagination=keyset&per_page=100&order_by=id&sort=desc"
~~~

Dùng header Link để theo URL rel="next" do GitLab trả về. Không tự dựng cursor hoặc giả định số trang tiếp theo. Endpoint project jobs không có bộ lọc khoảng thời gian giống Pipelines API; khi dùng nó cho báo cáo thời gian, lọc created_at hoặc finished_at ở phía collector và lưu watermark để không phải quét lại toàn bộ lịch sử.

## 10. Thu thập gần thời gian thực bằng webhook

Có thể cấu hình project webhook để nhận:

- **Job event:** được gửi khi trạng thái job thay đổi.
- **Pipeline event:** được gửi khi trạng thái pipeline thay đổi.

Job event có thể cung cấp job ID, trạng thái, thời gian thay đổi trạng thái, số lần retry và failure reason. Từ GitLab 19.7, payload có các trường build_status_changed_at và build_status_changed_at_iso; retries_count cho biết job có được retry hay không.

Webhook giúp cập nhật nhanh nhưng không nên là nguồn dữ liệu duy nhất:

- Sự kiện có thể đến trễ; trong một số cấu hình xử lý webhook và khi tải cao, sự kiện có thể đến sai thứ tự.
- Một số sự kiện có thể không được xử lý trong trường hợp actor bị block.
- Trigger jobs không nằm trong Job Events.
- Webhook chỉ gửi sự kiện phát sinh sau khi đã cấu hình, không thay thế việc backfill lịch sử.

Thiết kế consumer theo hướng idempotent:

1. Lưu payload thô và thời điểm nhận.
2. Dùng project ID, job ID, trạng thái và build_status_changed_at_iso làm khóa/metadata để khử trùng lặp.
3. Không giả định sự kiện đến theo thứ tự.
4. Khi nhận sự kiện cũ hơn trạng thái hiện tại, không ghi đè trạng thái mới.
5. Dùng Jobs API để truy vấn lại trạng thái hiện tại khi có mâu thuẫn hoặc thiếu sự kiện.
6. Chạy tác vụ đối soát định kỳ để phát hiện webhook bị mất.

Mô hình kết hợp:

~~~mermaid
flowchart TD
    A["GitLab Job/Pipeline Events"] --> B["Webhook receiver"]
    B --> C["Queue và deduplication"]
    C --> D["Job/Pipeline event store"]
    E["Scheduled collector"] --> F["Pipelines API"]
    F --> G["Jobs API"]
    G --> H["Backfill và reconciliation"]
    H --> D
    D --> I["Aggregate theo job name/stage/Runner"]
    I --> J["Báo cáo P50/P95, success/failure, retry"]
    J --> K["Dashboard và alert"]
~~~

## 11. Xử lý phân trang, rate limit và dữ liệu lớn

Một project hoạt động lâu năm có thể có hàng trăm nghìn job. Collector nên:

- Dùng per_page=100 khi endpoint hỗ trợ.
- Ưu tiên keyset pagination cho Project Jobs API khi lấy lịch sử liên tiếp.
- Theo dõi header Link và chỉ đi tiếp theo URL GitLab trả về.
- Lưu watermark của lần đồng bộ thành công, ví dụ updated_at hoặc created_at lớn nhất đã xử lý.
- Khi đồng bộ tăng dần, lùi watermark một khoảng nhỏ để lấy lại các job cập nhật muộn rồi khử trùng lặp.
- Giới hạn số request đồng thời; không tạo một request cho từng job nếu endpoint theo pipeline có thể gom nhiều job.
- Nếu nhận HTTP 429 Too Many Requests, tôn trọng Retry-After, giảm tốc độ và retry với backoff.
- Ghi lại thời gian gọi API riêng để phân biệt API chậm với job chậm.

Pipeline list endpoint dùng offset pagination, còn Project Jobs endpoint hỗ trợ keyset. Đừng giả định mọi endpoint có cùng kiểu phân trang hoặc cùng filter. Kiểm tra API docs của phiên bản GitLab đang chạy trước khi triển khai collector.

## 12. Mô hình dữ liệu cho báo cáo

Một bảng dữ liệu job chuẩn hóa có thể gồm:

| Cột | Ví dụ | Ghi chú |
|---|---|---|
| project_id | 42 | Khóa project. |
| pipeline_id | 84521 | Pipeline chứa job. |
| job_id | 912345 | Khóa duy nhất của lần chạy job. |
| job_name | unit_tests | Tên job nguyên bản. |
| job_family | unit_tests | Nhóm logic sau chuẩn hóa nếu cần. |
| stage | test | Stage của job. |
| status | failed | Trạng thái job. |
| allow_failure | false | Job có được phép fail không. |
| failure_reason | script_failure | Giữ giá trị gốc. |
| duration_seconds | 42.7 | Thời gian thực thi. |
| queued_seconds | 8.3 | Thời gian chờ Runner. |
| runner_id | 18 | Runner đã nhận job. |
| runner_platform | linux | Platform của Runner manager. |
| ref | main | Branch/tag. |
| source | push | Nguồn pipeline. |
| commit_sha | a81f... | Commit liên quan. |
| created_at | ISO 8601 | Thời điểm tạo job. |
| started_at | ISO 8601 | Thời điểm bắt đầu. |
| finished_at | ISO 8601 | Thời điểm kết thúc. |
| collected_at | ISO 8601 | Thời điểm collector lấy dữ liệu. |

Giữ raw JSON hoặc payload gốc trong kho dữ liệu có quyền truy cập hạn chế để có thể đối chiếu khi schema thay đổi. Không đưa job log, secret hoặc thông tin cá nhân không cần thiết vào bảng phân tích.

## 13. Ví dụ tổng hợp báo cáo bằng Python

Ví dụ sau nhận một file jobs.json đã thu thập từ Jobs API. Nó nhóm theo stage và name, đếm kết quả cuối cùng, tính tỷ lệ thành công/thất bại, đồng thời tính P50/P95 cho thời gian chạy và thời gian chờ. Đây là đoạn xử lý dữ liệu cục bộ; phần gọi API và phân trang cần được thực hiện trước đó.

~~~python
import json
import math
from collections import defaultdict


def percentile(values, p):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    position = (len(values) - 1) * p
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return values[lower]
    weight = position - lower
    return values[lower] * (1 - weight) + values[upper] * weight


with open("jobs.json", encoding="utf-8") as file:
    jobs = json.load(file)

groups = defaultdict(list)
for job in jobs:
    key = (job.get("stage"), job.get("name"))
    groups[key].append(job)

report = []
for (stage, name), rows in sorted(groups.items()):
    # Chỉ tính các trạng thái đã kết thúc; giữ canceled/skipped riêng.
    success = sum(row.get("status") == "success" for row in rows)
    failed = sum(row.get("status") == "failed" for row in rows)
    canceled = sum(row.get("status") == "canceled" for row in rows)
    skipped = sum(row.get("status") == "skipped" for row in rows)
    soft_failed = sum(
        row.get("status") == "failed" and row.get("allow_failure") is True
        for row in rows
    )

    finished = success + failed
    run_times = [
        row.get("duration")
        for row in rows
        if row.get("started_at")
        and row.get("finished_at")
        and row.get("duration") is not None
    ]
    queue_times = [
        row.get("queued_duration")
        for row in rows
        if row.get("started_at") and row.get("queued_duration") is not None
    ]

    report.append({
        "stage": stage,
        "job": name,
        "success": success,
        "failed": failed,
        "canceled": canceled,
        "skipped": skipped,
        "soft_failed": soft_failed,
        "success_rate_pct": round(success * 100 / finished, 1) if finished else None,
        "failure_rate_pct": round(failed * 100 / finished, 1) if finished else None,
        "p50_duration_s": round(percentile(run_times, 0.50), 1) if run_times else None,
        "p95_duration_s": round(percentile(run_times, 0.95), 1) if run_times else None,
        "p50_queue_s": round(percentile(queue_times, 0.50), 1) if queue_times else None,
        "p95_queue_s": round(percentile(queue_times, 0.95), 1) if queue_times else None,
    })

print(json.dumps(report, ensure_ascii=False, indent=2))
~~~

Đoạn mã minh họa giả định jobs.json đã chứa kết quả cuối cùng, tức dữ liệu lấy với include_retried=false. Nếu dùng dữ liệu có retry, cần xây dựng khóa logical job và tính retry rate riêng; không dùng mỗi lần chạy lại như một job độc lập trong mẫu số kết quả cuối cùng.

Với dữ liệu thực tế, nên bổ sung kiểm tra schema, khoảng thời gian, project ID, pipeline ID và trạng thái trước khi tổng hợp. Có thể xuất kết quả thành CSV hoặc đưa vào hệ thống dashboard.

## 14. Ví dụ cách đọc báo cáo và tìm nút thắt

Giả sử báo cáo tuần có kết quả:

| Nhóm job | Success rate | Retry rate | P50 chạy | P95 chạy | P95 chờ | Failure reason nổi bật |
|---|---:|---:|---:|---:|---:|---|
| lint | 99,4% | 0,8% | 12 giây | 21 giây | 4 giây | script_failure |
| unit_tests | 96,2% | 8,5% | 48 giây | 130 giây | 9 giây | script_failure |
| build_image | 98,7% | 2,1% | 190 giây | 510 giây | 74 giây | runner_system_failure |
| deploy_staging | 99,0% | 1,0% | 58 giây | 82 giây | 7 giây | api_failure |

Đây là dữ liệu giả định để minh họa:

- unit_tests có failure và retry rate cao: kiểm tra test flaky, dữ liệu test, dịch vụ phụ thuộc và cách cô lập test.
- build_image có P95 chờ cao: xem Runner tags, concurrency, thời gian pull image và capacity. P95 chạy cao cũng có thể do Docker build cache hoặc registry chậm.
- deploy_staging có api_failure: đối chiếu thời điểm lỗi với API đích, rate limit và network.
- lint ổn định nhưng vẫn có failure: mở một số job log đại diện để xem lỗi có tập trung ở một rule hoặc branch không.

Không kết luận nguyên nhân chỉ từ một chỉ số. Ví dụ, P95 queue tăng cùng lúc với Runner offline là tín hiệu mạnh hơn P95 queue tăng đơn lẻ. Hãy nối dữ liệu job với Runner status, thời điểm triển khai hạ tầng và thay đổi cấu hình pipeline.

## 15. Thiết lập ngưỡng cảnh báo

Alert nên phản ánh thay đổi bất thường và tác động thực tế:

| Tín hiệu | Ví dụ điều kiện cảnh báo | Phản ứng ban đầu |
|---|---|---|
| Failure rate tăng | Failure rate của unit_tests vượt ngưỡng trong 3 cửa sổ liên tiếp và có đủ số mẫu. | Mở job failures, nhóm theo failure_reason và commit. |
| Retry rate tăng | Retry rate gấp đôi baseline 4 tuần. | Kiểm tra flaky test, Runner và dịch vụ bên ngoài. |
| P95 duration tăng | P95 của build_image tăng trên 30% so với baseline. | So sánh cache, image size, dependency và Runner resource. |
| Queue time tăng | P95 queued_duration tăng vượt SLO. | Kiểm tra concurrency, tags, Runner capacity và pending jobs. |
| Runner failure tăng | Tỷ lệ runner_system_failure tăng đột ngột. | Kiểm tra Runner manager, executor, host và network. |
| Dữ liệu báo cáo thiếu | Không nhận job event hoặc API collector không cập nhật watermark. | Kiểm tra webhook delivery, API auth, rate limit và pagination. |

Các ngưỡng phần trăm chỉ là ví dụ; hãy xác lập baseline từ dữ liệu của chính project. Đặt điều kiện số mẫu tối thiểu để tránh alert vì một job lỗi trong nhóm ít chạy. Dùng cửa sổ trượt và so sánh cùng loại ngày/branch/source nếu lịch chạy có tính chu kỳ.

## 16. Những lỗi thường gặp khi lập báo cáo

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Tỷ lệ thành công cao bất thường | Chỉ tính pipeline status, bỏ qua failed job có allow_failure=true. | Báo job failure và soft failure riêng. |
| Số job thấp hơn giao diện pipeline | Jobs API theo pipeline mặc định bỏ job đã retry hoặc collector chưa lấy đủ trang. | Dùng include_retried=true khi phân tích retry và đọc hết Link pagination. |
| Báo cáo không có child pipeline | Pipelines API mặc định không trả child pipelines. | Lấy thêm pipeline với source=parent_pipeline và khử trùng lặp ID. |
| P95 duration bằng 0 hoặc quá thấp | Trường null được thay bằng 0 hoặc tính cả job chưa bắt đầu. | Loại mẫu thiếu timestamp/duration và báo số mẫu hợp lệ. |
| Pipeline duration không bằng tổng job duration | Job chạy song song và GitLab tính phần hợp của khoảng chạy. | Không cộng duration của mọi job để suy ra wall-clock pipeline time. |
| Tỷ lệ lỗi thay đổi sau khi job được retry | Báo cáo đang trộn từng lần chạy với kết quả cuối cùng. | Tách final-result metrics và attempt/retry metrics. |
| Job cùng chức năng bị chia thành nhiều nhóm | Tên job thay đổi hoặc matrix thêm giá trị vào tên. | Duy trì mapping job family và giữ nguyên tên nhóm chuẩn hóa. |
| Queue time cao nhưng runtime thấp | Runner thiếu capacity hoặc tag không khớp. | Phân tích queued_duration theo Runner, tag và thời điểm. |
| Job fail nhưng failure_reason không rõ | Lỗi thực tế chỉ có trong trace hoặc trạng thái không có reason. | Lưu job URL/ID và kiểm tra log với quyền phù hợp. |
| Webhook làm trạng thái lùi về cũ | Event đến sai thứ tự hoặc bị gửi lại. | Dùng timestamp trạng thái, idempotency và đối soát bằng Jobs API. |
| API collector nhận 429 | Gọi quá nhiều request hoặc quét toàn bộ lịch sử liên tục. | Tôn trọng Retry-After, dùng watermark, keyset pagination và giới hạn concurrency. |
| Thời gian API báo cáo tăng nhưng job không chậm | Đang gộp API collection latency với job duration. | Đo hai loại latency độc lập. |

## 17. Bài thực hành

Tạo một báo cáo cho project thử nghiệm trong 7 ngày:

1. Tạo Project Access Token hoặc credential đọc API với scope tối thiểu cần thiết; lưu an toàn trong môi trường collector.
2. Lấy danh sách pipeline qua Pipelines API với created_after, created_before và per_page=100.
3. Theo dõi Link header để lấy đủ các trang.
4. Lấy thêm child pipelines bằng source=parent_pipeline nếu project sử dụng parent-child pipeline.
5. Với mỗi pipeline ID, gọi Jobs API để lấy job và các trường duration, queued_duration, status, failure_reason, allow_failure, runner.
6. Lấy một tập dữ liệu thứ hai với include_retried=true để đo retry rate.
7. Chuẩn hóa job name thành job family và nhóm theo stage.
8. Tính success/failure rate, canceled/skipped count, soft failures, retry rate, P50/P95 runtime và queue time.
9. Xuất bảng báo cáo gồm số mẫu và thời gian thu thập.
10. Cấu hình Job Event webhook trong project thử nghiệm; kiểm tra consumer khử trùng lặp và xử lý event sai thứ tự.
11. Tạo một job test cố ý thất bại rồi retry; xác nhận báo cáo final-result vẫn phản ánh kết quả cuối, còn retry metrics ghi nhận lần chạy lại.
12. Tạo một job chạy lâu hoặc đặt Runner ít concurrency trong môi trường thử nghiệm; quan sát sự khác biệt giữa duration và queued_duration.
13. Đối chiếu một số job thất bại với log trong GitLab và kiểm tra failure_reason có phản ánh nguyên nhân thực tế hay không.
14. Thiết lập một cảnh báo thử nghiệm cho P95 hoặc failure rate và xác nhận alert có đủ ngữ cảnh project, job name, pipeline ID và job URL.

Không tạo job gây tải hoặc lỗi trên Runner production. Dùng project, Runner và webhook endpoint riêng cho bài thực hành.

## 18. Tự kiểm tra

- [ ] Tôi biết CI/CD Analytics hiển thị pipeline success/failure, median và P95 duration.
- [ ] Tôi biết giới hạn availability của CI/CD job performance metrics theo GitLab offering/tier.
- [ ] Tôi truy xuất được pipeline và job bằng REST API.
- [ ] Tôi lấy đủ dữ liệu qua pagination và xử lý child pipelines.
- [ ] Tôi phân biệt kết quả cuối cùng của job với các lần retry.
- [ ] Tôi tính success/failure rate với mẫu số được công bố rõ.
- [ ] Tôi báo riêng canceled, skipped và allow_failure jobs.
- [ ] Tôi phân biệt duration, queued_duration, pipeline duration và API collection latency.
- [ ] Tôi dùng P50/P95 và hiển thị số mẫu.
- [ ] Tôi nhóm được job theo name, stage, Runner, ref và pipeline source.
- [ ] Tôi dùng failure_reason để phân loại lỗi và job log để điều tra sâu.
- [ ] Tôi thiết kế webhook consumer idempotent và đối soát bằng API.
- [ ] Tôi xử lý rate limit, watermark, retry và dữ liệu đến trễ.
- [ ] Tôi thiết lập được báo cáo và alert có thể truy vết đến pipeline/job cụ thể.

## Tài liệu tham khảo

- [GitLab Docs: CI/CD analytics](https://docs.gitlab.com/user/analytics/ci_cd_analytics/)
- [GitLab Docs: Jobs API](https://docs.gitlab.com/api/jobs/)
- [GitLab Docs: Pipelines API](https://docs.gitlab.com/api/pipelines/)
- [GitLab Docs: REST API pagination](https://docs.gitlab.com/api/rest/#pagination)
- [GitLab Docs: Webhook events](https://docs.gitlab.com/user/project/integrations/webhook_events/)
- [GitLab Docs: How pipeline duration is calculated](https://docs.gitlab.com/ci/pipelines/#how-pipeline-duration-is-calculated)
- [GitLab Docs: API rate limits](https://docs.gitlab.com/administration/instance_limits/)
