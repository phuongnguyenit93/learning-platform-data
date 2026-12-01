# Đo thời gian chờ runner, thời gian chạy và độ dài đường găng

## Mục tiêu

Sau bài này, bạn có thể đo riêng thời gian job chờ runner, thời gian job thực thi và thời gian pipeline hoàn tất. Bạn sẽ biết cách lấy số liệu từ giao diện hoặc Jobs API, đọc biểu đồ phụ thuộc, tính đường găng trên đồ thị `needs` và chọn cách tối ưu dựa trên bottleneck thực tế.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Đo hiệu năng giúp trả lời ba câu hỏi khác nhau: runner có đủ năng lực nhận job không, bản thân lệnh build/test chạy nhanh hay chậm, và chuỗi phụ thuộc nào quyết định thời điểm pipeline kết thúc. Nếu gộp các đại lượng này thành một con số, nhóm dễ tăng runner khi vấn đề nằm ở script hoặc tối ưu một job không nằm trên đường găng.

## Ba khoảng thời gian cần phân biệt

Với mỗi job, hãy phân biệt:

- **Thời gian chờ runner (queued duration):** khoảng thời gian job ở trạng thái chờ được runner nhận. Đây là tín hiệu về năng lực runner, số job đồng thời, runner tags và mức tải tại thời điểm chạy.
- **Thời gian thực thi (job duration):** khoảng thời gian runner thực sự chạy job, thường được thể hiện bằng `duration` hoặc tính từ `started_at` đến `finished_at`. Đây là nơi tìm chi phí của script, tải dependency, build, test và upload artifact.
- **Thời gian pipeline (pipeline elapsed time):** khoảng từ khi pipeline được tạo đến khi pipeline kết thúc. Nó chịu ảnh hưởng của phụ thuộc giữa job, runner queue, thời gian chạy, manual approval, resource locks và các bước chờ khác.

```mermaid
flowchart LR
    A[Job được xếp hàng] -->|queued_duration| B[Runner nhận job]
    B -->|duration| C[Job hoàn tất]
    C --> D[Job phụ thuộc có thể bắt đầu]
```

`queued_duration` không phải toàn bộ thời gian pipeline chờ một stage trước đó. Job có thể chưa đủ điều kiện chạy vì dependency hoặc stage chưa hoàn tất; khoảng chờ điều phối đó khác với thời gian job đã được xếp hàng chờ runner. Vì vậy, hãy xem thêm `created_at`, `started_at`, trạng thái job và đồ thị pipeline khi phân tích.

Ví dụ: một job được tạo lúc 10:00, bắt đầu lúc 10:05 và kết thúc lúc 10:08. API ghi `queued_duration` là 60 giây và `duration` là 180 giây. Không nên kết luận toàn bộ 5 phút trước khi bắt đầu là runner queue: phần còn lại có thể bao gồm thời gian chờ dependency hoặc thời điểm job đủ điều kiện được đưa vào hàng đợi.

## Đọc số liệu trên GitLab

Trong giao diện project, mở pipeline cần phân tích rồi xem pipeline graph và từng job. Tùy phiên bản GitLab, trang job hiển thị thời gian chạy, runner được chọn, trạng thái và log. Có thể dùng pipeline details để xác định:

- Job nào chạy song song và job nào phải đợi.
- Job nào pending lâu trước khi bắt đầu.
- Runner nào nhận job.
- Job nào có thời gian chạy lớn hoặc retry nhiều lần.
- Manual job, blocked state hoặc bước triển khai nào kéo dài thời gian hoàn tất.

Không so sánh hai pipeline chỉ bằng tổng thời gian nếu chúng khác commit, nguồn pipeline, runner, cache state hoặc số job. Hãy so sánh các lần chạy có workload tương tự và ghi nhận điều kiện chạy.

## Lấy queued duration và duration qua Jobs API

Jobs API của GitLab trả về các trường hữu ích như `created_at`, `started_at`, `finished_at`, `duration`, `queued_duration`, `status`, `stage` và thông tin runner. Endpoint liệt kê jobs của một pipeline có dạng:

```text
GET /projects/:id/pipelines/:pipeline_id/jobs
```

Ví dụ lấy job list của pipeline hiện tại bằng một token chỉ có quyền đọc API:

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/pipelines/${CI_PIPELINE_ID}/jobs?include_retried=true&per_page=100" \
  --output jobs.json
```

`GITLAB_READ_API_TOKEN` cần được lưu trong CI/CD variables phù hợp, có scope đọc API tối thiểu và không được in ra log. Không chạy ví dụ thu thập token này trong pipeline từ fork hoặc mã chưa tin cậy. Với pipeline có hơn 100 jobs, cần đọc các trang tiếp theo theo cơ chế pagination của GitLab.

Có thể trích xuất các trường chính bằng `jq`:

```sh
jq -r '.[] | [
  .name,
  .stage,
  .status,
  (.queued_duration // 0),
  (.duration // 0),
  (.runner.description // "-"),
  ((.runner.tag_list // []) | join(","))
] | @tsv' jobs.json
```

Đơn vị của `queued_duration` và `duration` trong Jobs API là giây. Dữ liệu có thể null với job chưa bắt đầu hoặc không có thời gian hoàn tất; không thay null bằng 0 khi tính thống kê nếu điều đó làm sai kết quả. Ví dụ `// 0` ở trên chỉ giúp bảng hiển thị gọn; khi phân tích chính thức, hãy giữ trạng thái thiếu dữ liệu riêng.

Tham số `include_retried=true` giúp lấy cả các lần chạy lại khi API version hỗ trợ. Nếu bỏ qua retry, bạn có thể đánh giá thấp thời gian và tài nguyên thực tế đã tiêu thụ. Hãy tách job attempt đầu tiên và các attempt retry trong báo cáo.

## Đo và so sánh runner wait

Không chỉ nhìn trung bình. Một số job có thể thường chạy ngay nhưng đôi lúc chờ rất lâu khi runner bận. Theo dõi ít nhất:

- Median (P50): thời gian chờ điển hình.
- P90/P95: thời gian chờ ở các lần chậm hơn.
- Maximum: trường hợp tệ nhất, cần xem xét nhưng có thể bị ảnh hưởng bởi một sự cố riêng lẻ.
- Tỷ lệ job có `queued_duration` vượt ngưỡng mục tiêu.
- Số job pending đồng thời và số runner online/available trong cùng khoảng thời gian.

Phân nhóm theo runner description/tag, executor, loại job, project, pipeline source và khung giờ. Nếu tất cả job dùng tag `linux-small` đều chờ lâu trong giờ cao điểm, có thể pool runner đó thiếu capacity. Nếu chỉ một job chờ lâu trong khi các job khác chạy ngay, kiểm tra tag hoặc runner restriction của job đó trước khi tăng toàn bộ pool.

### Ví dụ đọc số liệu

| Job | Runner tag | Queue (giây) | Run (giây) | Nhận định ban đầu |
| --- | --- | ---: | ---: | --- |
| `lint` | `linux-small` | 8 | 35 | Queue thấp, thời gian script ngắn. |
| `unit_tests` | `linux-small` | 95 | 210 | Chờ runner đáng kể; test cũng tiêu tốn thời gian. |
| `integration_tests` | `docker-medium` | 18 | 420 | Bottleneck chính nằm ở thực thi test. |
| `package` | `linux-small` | 12 | 75 | Chưa phải job chậm nhất. |

Trong ví dụ, chỉ tăng `linux-small` có thể giảm thời gian chờ của unit tests nhưng không giải quyết 420 giây của integration tests. Cần xem cả queue và execution để chọn biện pháp phù hợp.

## Đo thời gian thực thi job

Thời gian chạy job gồm nhiều hoạt động: chuẩn bị executor, tải image, checkout source, khôi phục cache, tải artifact, cài dependency, chạy lệnh và upload artifact. `duration` giúp biết tổng thời gian job, còn job trace cho biết bước nào tiêu tốn thời gian.

Để tìm nguyên nhân:

1. Chia script thành các bước có log thời điểm bắt đầu/kết thúc.
2. Đo riêng tải image, cài dependency, build, test và upload.
3. So sánh lần chạy cache hit với cache miss.
4. Kiểm tra artifact có quá lớn hoặc tải lên/tải xuống lặp lại không.
5. Kiểm tra retry, timeout và dịch vụ phụ trợ như database hoặc registry.
6. So sánh trên cùng runner/executor và cùng loại workload.

Ví dụ đo các bước trong shell:

```sh
set -eu
date -u +"%Y-%m-%dT%H:%M:%SZ"
mvn --batch-mode -DskipTests dependency:go-offline
date -u +"%Y-%m-%dT%H:%M:%SZ"
mvn --batch-mode test
date -u +"%Y-%m-%dT%H:%M:%SZ"
```

Đây là mốc log đơn giản để đối chiếu trace. Trong hệ thống lớn, nên dùng log có cấu trúc hoặc metrics có timestamp để tổng hợp qua nhiều pipeline. Tránh bật shell tracing (`set -x`) khi job có thể truy cập secrets.

## Độ dài đường găng là gì?

Pipeline có các job chạy song song và các quan hệ phụ thuộc. Đường găng (critical path) là chuỗi phụ thuộc có tổng thời gian dài nhất, quyết định thời điểm sớm nhất pipeline có thể hoàn tất nếu không bị giới hạn tài nguyên khác.

Ví dụ pipeline có DAG:

```mermaid
flowchart LR
    A[Build 3m] --> B[Lint 2m]
    A --> C[Integration tests 6m]
    B --> D[Package 2m]
    C --> D
    D --> E[Deploy 3m]
```

Build mất 3 phút. Sau đó lint và integration tests có thể chạy song song. Package chỉ bắt đầu khi cả hai hoàn tất; deploy chạy sau package.

Ta có hai đường:

- Build → Lint → Package → Deploy: 3 + 2 + 2 + 3 = 10 phút.
- Build → Integration tests → Package → Deploy: 3 + 6 + 2 + 3 = 14 phút.

Đường thứ hai dài nhất, nên critical path là 14 phút. Giảm lint từ 2 xuống 1 phút không làm thời gian pipeline lý tưởng ngắn hơn vì lint vốn hoàn tất trước integration tests. Giảm integration tests từ 6 xuống 3 phút làm critical path còn 11 phút, nếu các yếu tố khác không đổi.

## Tính critical path trên `needs` DAG

Với một đồ thị phụ thuộc không có chu trình, có thể tính thời điểm hoàn tất sớm nhất của mỗi job theo thứ tự topo:

1. Với job không có dependency, thời điểm bắt đầu sớm nhất là 0.
2. Với job có dependency, thời điểm bắt đầu sớm nhất bằng thời điểm hoàn tất lớn nhất của các dependency.
3. Thời điểm hoàn tất sớm nhất bằng thời điểm bắt đầu sớm nhất cộng duration của job.
4. Pipeline critical path là thời điểm hoàn tất lớn nhất của các job cần thiết để kết thúc luồng.

Công thức:

\[
ES(j) = \max_{p \in pred(j)} EF(p), \qquad EF(j) = ES(j) + d(j)
\]

Với job đầu tiên không có predecessor, quy ước `ES = 0`. `d(j)` là thời gian thực thi dùng để tính đường găng lý tưởng; nếu muốn mô hình gần với thời gian thực tế hơn, có thể phân tích thêm queue và các khoảng chờ quan sát được.

### Stage barrier và DAG dùng `needs`

Mặc định, GitLab chạy các stage theo thứ tự: job ở stage sau đợi stage trước hoàn tất. Điều này tạo ra các rào cản stage có thể làm pipeline chậm ngay cả khi một job chỉ phụ thuộc vào một job nhỏ.

`needs` cho phép khai báo dependency trực tiếp và tạo DAG để job bắt đầu ngay khi các dependency cần thiết hoàn tất, thay vì chờ toàn bộ stage trước. Ví dụ:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

lint:
  stage: test
  needs:
    - job: build_app
      artifacts: false
  script:
    - ./ci/lint.sh

unit_tests:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/unit-tests.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/package.sh dist/
```

`lint` và `unit_tests` có thể chạy song song sau `build_app`. `package_app` chỉ cần đợi build và unit tests; nó không cần đợi lint nếu chính sách project cho phép. Nếu lint là required quality gate, hãy thêm nó vào `needs` của package hoặc đảm bảo stage/rules khác vẫn chặn phát hành khi lint thất bại. Không loại dependency chỉ để rút ngắn pipeline nếu điều đó bỏ qua kiểm tra bắt buộc.

`needs:artifacts` điều khiển việc tải artifact từ job được khai báo. Job chỉ cần quan hệ thứ tự có thể đặt `artifacts: false`; job cần file đầu ra đặt `artifacts: true`. Thiết kế DAG cần thể hiện cả dependency điều khiển và dependency dữ liệu.

## Critical path thực tế có thể khác đường găng lý tưởng

Phép tính tổng duration trên DAG giả định tài nguyên luôn sẵn sàng và job bắt đầu ngay khi dependency hoàn tất. Trong thực tế:

- Runner queue có thể làm job trên đường găng bắt đầu muộn.
- Hai job song song có thể tranh CPU, memory, disk hoặc network.
- `resource_group` có thể khiến deployment đợi một job khác dùng cùng resource.
- Manual job hoặc approval tạo khoảng chờ ngoài thời gian thực thi.
- Stage barrier có thể buộc job chờ những job không nằm trong dependency tối thiểu.
- Retry hoặc flaky test có thể kéo dài một nhánh của DAG.

Vì vậy, hãy giữ hai góc nhìn:

- **Critical path theo job duration:** cho biết công việc nào dài nhất nếu tài nguyên sẵn sàng.
- **Critical chain theo thời gian thực tế:** xem timestamp start/finish, queue và các khoảng chờ để biết điều gì thực sự làm pipeline kết thúc muộn.

Nếu job trên đường găng có `duration` cao, tối ưu script/test. Nếu `queued_duration` cao, xử lý runner capacity hoặc scheduling. Nếu job có duration và queue thấp nhưng pipeline vẫn kéo dài, kiểm tra dependency, stage barriers, manual gates và resource locks.

## Phân biệt pipeline elapsed time với tổng runner time

Pipeline elapsed time là thời gian đồng hồ từ lúc pipeline bắt đầu tới khi kết thúc. Tổng runner time thường là tổng thời gian thực thi của các job, có thể cộng thêm retry theo cách tính của hệ thống báo cáo.

Hai đại lượng không bằng nhau:

- Các job chạy song song làm tổng runner time lớn hơn pipeline elapsed time.
- Pipeline có thể elapsed lâu do job chờ dependency hoặc manual approval, dù tổng thời gian CPU nhỏ.
- Queue duration là thời gian chờ runner; nó không phải CPU time.
- Job bị retry làm tăng tài nguyên tiêu thụ, dù pipeline cuối cùng chỉ hiển thị trạng thái thành công.

Ví dụ, ba job chạy song song mỗi job 4 phút có thể tiêu thụ tổng cộng khoảng 12 runner-minutes nhưng chỉ chiếm khoảng 4 phút đồng hồ nếu runner capacity đủ. Ngược lại, một job 2 phút chờ manual approval 20 phút có thể làm pipeline kéo dài khoảng 22 phút dù runner chỉ thực thi 2 phút.

## Ước lượng chi phí runner

Chi phí phụ thuộc GitLab SaaS plan, compute minutes, loại runner, cấu hình máy và cách tổ chức tính phí. Không nên dùng một đơn giá chung cho mọi GitLab instance.

Với runner tự quản lý, có thể ước lượng tài nguyên theo:

\[
Runner\ usage \approx \sum_j (vCPU_j \times duration_j)
\]

và

\[
Memory\ usage \approx \sum_j (GiB_j \times duration_j)
\]

Đây là chỉ số tài nguyên tích lũy, không phải hóa đơn chính xác. Cần cộng thêm chi phí máy idle, autoscaling, storage, network, registry và vận hành runner. Với GitLab-hosted runners, đối chiếu usage thực tế và giới hạn theo plan của instance.

Để giảm chi phí mà vẫn giữ chất lượng:

- Không tạo job không cần thiết cho thay đổi không ảnh hưởng component.
- Dùng cache cho dependency có thể tái sử dụng, nhưng không dùng cache làm nguồn dữ liệu đúng duy nhất.
- Chỉ truyền artifact mà job sau cần.
- Tách test thành shard khi workload đủ lớn và có thể chạy độc lập.
- Chọn image nhỏ, đã ghim phiên bản và không cài lại công cụ không cần thiết.
- Điều chỉnh runner autoscaling và concurrency theo tải thực tế.
- Tránh retry rộng cho lỗi script hoặc test; retry làm tăng thời gian và tài nguyên.

## Chọn biện pháp tối ưu theo số liệu

| Triệu chứng | Nút thắt có thể | Biện pháp nên thử |
| --- | --- | --- |
| Queue P95 cao trên nhiều job cùng runner tag | Thiếu runner capacity hoặc concurrency. | Tăng concurrency có kiểm soát, thêm runner/auto-scaling, phân bổ pool theo workload. |
| Chỉ một job có queue cao | Tag quá hạn chế, runner không phù hợp hoặc job cần runner đặc biệt. | Kiểm tra runner assignment, protected status, tags và availability. |
| Queue thấp nhưng job duration cao | Script, dependency download, test hoặc artifact chậm. | Đo từng bước, cache dependency, giảm thao tác dư thừa, tối ưu test. |
| Một test job chiếm critical path | Test suite dài hoặc chạy tuần tự. | Shard test, chạy song song, loại bỏ setup lặp nhưng vẫn giữ coverage bắt buộc. |
| Job ngoài critical path được tối ưu nhưng pipeline không nhanh hơn | Công việc đó không quyết định thời điểm kết thúc. | Tập trung vào nhánh dài nhất hoặc khoảng chờ thực tế. |
| Stage sau chờ job không liên quan | Stage barrier quá rộng. | Thiết kế `needs` DAG chính xác và giữ đủ required gates. |
| Pipeline elapsed cao nhưng tổng runner time thấp | Manual gate, dependency wait hoặc resource lock. | Đo thời gian chờ ngoài runner và xem trạng thái pipeline/job. |
| Runner time tăng do nhiều retry | Lỗi hạ tầng, test flaky hoặc retry policy rộng. | Phân loại failure reason, sửa nguyên nhân và giới hạn retry. |

Đừng tối ưu tất cả job cùng lúc. Chọn một bottleneck có số liệu, thay đổi một yếu tố, rồi so sánh lại trên workload tương đương. Nếu tăng runner concurrency, theo dõi cả thời gian queue, thời gian thực thi và mức sử dụng CPU/memory để tránh chuyển bottleneck sang tài nguyên máy.

## Thiết lập baseline và theo dõi xu hướng

Để đánh giá thay đổi có hiệu quả, hãy ghi lại baseline trước khi sửa pipeline:

- Pipeline ID, commit SHA, pipeline source và branch/tag.
- Tổng elapsed time và trạng thái pipeline.
- `queued_duration`, `duration`, runner tag và executor của từng job.
- Job attempts, retries, canceled jobs và manual waits.
- Cache hit/miss, artifact size và số lần tải image/dependency nếu đo được.
- Critical path dựa trên DAG và job duration.

So sánh P50/P95 qua nhiều lần chạy cùng loại workload thay vì chọn một pipeline đơn lẻ. Tách pipeline cold cache và warm cache; tách MR, branch, schedule và release pipeline; tách runner pool để số liệu không bị trộn.

Nếu có thể, đưa số liệu vào dashboard theo thời gian. Cảnh báo khi queue P95 hoặc pipeline elapsed vượt SLO đã thống nhất, nhưng đặt ngưỡng theo baseline thực tế của dự án.

## Bài thực hành

1. Chọn một pipeline có build, lint, unit test, integration test và package.
2. Ghi pipeline elapsed time, từng job `queued_duration`, `duration`, runner tag và số lần retry.
3. Dùng Jobs API lấy `jobs.json`; trích xuất tên job, stage, status, queue, duration và runner.
4. Vẽ dependency DAG từ stage và `needs`; xác định các nhánh chạy song song.
5. Tính tổng duration của từng đường phụ thuộc và tìm critical path.
6. Đối chiếu đường găng lý tưởng với timestamp thực tế; ghi nhận queue, manual gate và resource wait.
7. Nếu queue cao, thử tăng capacity hoặc sửa runner tags; nếu execution cao, đo và tối ưu script/test.
8. Nếu stage barrier làm chậm pipeline, thiết kế `needs` để job bắt đầu sớm hơn nhưng vẫn giữ required quality gates.
9. Chạy lại workload tương đương, so sánh P50/P95 queue, job duration, pipeline elapsed và runner time.
10. Ghi lại thay đổi, kết quả và trade-off chi phí để nhóm có thể quyết định có giữ tối ưu hay không.

Khi hoàn thành, bạn có thể chỉ ra pipeline chậm vì runner, vì công việc thực thi hay vì chuỗi phụ thuộc. Đo đúng từng khoảng thời gian và tính đường găng giúp nhóm tập trung vào nguyên nhân quyết định thời điểm hoàn tất, đồng thời cân bằng tốc độ với chi phí runner.
