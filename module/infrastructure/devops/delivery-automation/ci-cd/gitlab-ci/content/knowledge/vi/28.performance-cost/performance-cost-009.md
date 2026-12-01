# Theo dõi hạn mức compute, lưu trữ và chi phí của runner

## Mục tiêu

Sau bài này, bạn có thể theo dõi mức sử dụng compute và storage của GitLab CI/CD, phân biệt hạn mức theo gói dịch vụ với năng lực runner, và nhận diện những thành phần đang tạo chi phí. Bạn sẽ biết cách đo thời gian job, theo dõi dung lượng repository/artifact/package/container image, đặt retention, dự báo nhu cầu và chọn biện pháp tối ưu mà vẫn giữ đủ dữ liệu cho kiểm thử, phát hành và rollback.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Theo dõi hạn mức giúp nhóm tránh hết compute minutes giữa chu kỳ, runner quá tải, storage tăng ngoài dự kiến hoặc chi phí hạ tầng tự quản lý vượt ngân sách.

## Ba nhóm tài nguyên cần theo dõi

Chi phí pipeline thường đến từ ba nhóm khác nhau:

1. **Compute:** thời gian job chạy trên runner được tính vào quota hoặc billing, CPU/memory/network mà runner tiêu thụ, và chi phí máy runner tự quản lý.
2. **Storage:** repository, Git LFS, job artifacts, package registry, container registry, logs và dữ liệu khác được lưu trong GitLab hoặc object storage.
3. **Runner capacity:** số runner online, concurrency, autoscaling, thời gian chờ job và thời gian máy ở trạng thái idle.

Ba nhóm này liên quan nhưng không thay thế nhau. Tăng số runner có thể giảm thời gian chờ nhưng tăng chi phí máy. Giảm `expire_in` có thể giảm artifact storage nhưng làm mất dữ liệu cần cho rollback. Giảm job count có thể giảm compute nhưng cũng có thể bỏ qua kiểm tra chất lượng.

## Phân biệt compute minutes và năng lực runner

GitLab-hosted runners và self-managed runners có mô hình quota/chi phí khác nhau:

| Loại runner | Hạn mức compute | Chi phí cần theo dõi |
| --- | --- | --- |
| GitLab-hosted runners | Job có thể tiêu thụ compute minutes theo gói dịch vụ và chính sách GitLab hiện hành. | Mức sử dụng quota, giới hạn concurrency, chi phí bổ sung nếu gói có tính phí vượt mức. |
| Self-managed runners | Thông thường không tiêu thụ GitLab-hosted compute minutes theo cách tương tự. | VM/instance, CPU, RAM, disk, network, autoscaling, storage, vận hành và thời gian idle. |
| Runner do cloud hoặc nhà cung cấp khác quản lý | Phụ thuộc cách tích hợp và hợp đồng dịch vụ. | Phí compute, egress, disk, registry/cache và các dịch vụ phụ trợ ở nhà cung cấp đó. |

Không dùng một con số giá hoặc giới hạn chung cho mọi project. Hạn mức phụ thuộc GitLab.com hay self-managed instance, subscription, loại runner, mức sử dụng của namespace và chính sách hiện hành. Kiểm tra trang Usage/Quotas và thông tin billing của đúng namespace trước khi lập ngân sách.

### Tổng runner time khác pipeline elapsed time

Giả sử bốn job chạy song song, mỗi job thực thi 5 phút. Nếu chúng được cấp runner cùng lúc, pipeline có thể hoàn tất sau khoảng 5 phút cộng thời gian điều phối, nhưng tổng thời gian job là 20 runner-minutes.

```mermaid
flowchart TD
    A[Pipeline bắt đầu] --> B[Job A: 5 phút]
    A --> C[Job B: 5 phút]
    A --> D[Job C: 5 phút]
    A --> E[Job D: 5 phút]
    B --> F[Pipeline hoàn tất]
    C --> F
    D --> F
    E --> F
```

Chạy song song rút ngắn thời gian chờ của người dùng nhưng không làm biến mất tổng tài nguyên thực thi. Nếu quota được tính theo thời gian job, nhiều job chạy song song vẫn có thể tiêu thụ tổng compute lớn hơn thời gian đồng hồ của pipeline.

Với self-managed runners, concurrency cao có thể tăng mức dùng CPU/RAM và làm job tranh tài nguyên. Theo dõi cả job duration, runner utilization và pipeline elapsed để tránh tối ưu một chỉ số làm xấu chỉ số khác.

## Theo dõi compute usage và quota

Trong GitLab, mở khu vực **Usage quotas** hoặc trang sử dụng tài nguyên của project/group/namespace theo phiên bản và quyền truy cập hiện có. Kiểm tra:

- Compute minutes đã dùng trong chu kỳ hiện tại.
- Hạn mức còn lại và ngày reset chu kỳ.
- Project hoặc nhóm project tiêu thụ nhiều compute nhất.
- Job/pipeline có mức tăng bất thường.
- Loại runner đang thực thi job.
- Giới hạn concurrency và tình trạng job pending.

Với GitLab self-managed, administrator có thể cần xem thêm cấu hình instance, runner fleet và hệ thống billing nội bộ. Trang Usage Quotas có thể không hiển thị giống GitLab.com hoặc không có cùng tính năng ở mọi tier/version.

### Đo theo pipeline và job

Jobs API có thể cung cấp `duration`, `queued_duration`, `status`, `stage` và thông tin runner cho từng job. Dùng các số liệu này để xác định project/job nào tiêu thụ nhiều thời gian thực thi và job nào chỉ chờ runner.

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/pipelines/${CI_PIPELINE_ID}/jobs?include_retried=true&per_page=100" \
  --output jobs.json

jq -r '.[] | [
  .name,
  .status,
  (.duration // ""),
  (.queued_duration // ""),
  (.runner.description // "-"),
  ((.runner.tag_list // []) | join(","))
] | @tsv' jobs.json
```

Token đọc API phải có quyền tối thiểu, được lưu trong CI/CD variable phù hợp và không được in ra log. Không cấp token này cho pipeline từ fork hoặc mã chưa review. Với pipeline có nhiều hơn một trang kết quả, cần theo pagination; giữ `include_retried=true` nếu muốn tính cả các lần retry.

Để theo dõi xu hướng, tổng hợp theo ngày/tuần và phân nhóm theo project, pipeline source, branch, runner tag và loại job. Theo dõi P50/P95 thay vì chỉ lấy trung bình, vì một số job dài hoặc retry nhiều có thể làm tổng usage tăng nhanh.

## Ước lượng chi phí self-managed runner

Với runner tự quản lý, cần tính cả compute được sử dụng và năng lực đã cấp nhưng đang idle. Một ước lượng đơn giản:

\[
C_{compute} = \sum_i (vCPU_i \times hours_i \times rate_i)
\]

\[
C_{memory} = \sum_i (GiB_i \times hours_i \times memory\_rate_i)
\]

Đây là mô hình phân bổ chi phí, không phải công thức hóa đơn chung cho mọi cloud. Giá thực tế còn phụ thuộc instance type, discount, reserved capacity, autoscaling, disk, network egress, region và chi phí vận hành.

Các khoản cần đưa vào bảng theo dõi:

- VM hoặc node runner, bao gồm thời gian idle.
- CPU/RAM và disk được cấp.
- Autoscaling controller và thời gian khởi tạo runner.
- Object storage cho cache và artifacts nếu tự quản lý.
- Network egress khi tải image, dependency hoặc upload artifact.
- Container registry và package storage.
- Bảo trì OS, runner version, monitoring và trực vận hành.

Nếu runner chạy liên tục nhưng chỉ có job vào giờ hành chính, chi phí idle có thể lớn. Autoscaling hoặc runner ephemeral có thể giảm phần này, nhưng cần tính thời gian khởi động, tải image và chi phí node tối thiểu.

## Theo dõi storage theo loại dữ liệu

Không gộp mọi dung lượng thành một số duy nhất. Hãy phân loại:

| Thành phần | Ví dụ dữ liệu | Điều cần theo dõi |
| --- | --- | --- |
| Repository | Git objects, branches, tags, history | Repository size, binary lớn, file bị commit nhầm, lịch sử tăng nhanh. |
| Git LFS | Binary được quản lý qua LFS | Tổng dung lượng object và mức tăng theo version. |
| Job artifacts | Build output, test report, package tạm, logs | Số artifact, kích thước, thời hạn lưu và artifact được giữ lại. |
| Package Registry | Generic packages, Maven/npm packages | Version cũ, package trùng, retention và quyền truy cập. |
| Container Registry | Image và layer | Image tag không còn dùng, layer trùng, cleanup policy và digest cần giữ. |
| Cache | Dependency cache, build cache | Kích thước, key churn, hit/miss, thời hạn và chi phí object storage. |
| Uploads/other project data | File upload, wiki, snippets hoặc dữ liệu phụ trợ | Chính sách lưu trữ và nhu cầu thực tế của project. |

Storage quota và storage billing có thể không tính cùng một tập dữ liệu. Cache có thể được lưu ở object storage riêng và không được tính giống project repository/package quota; runner disk cũng là tài nguyên khác. Hãy xác định nguồn đo và quy tắc tính của instance thay vì suy ra từ tổng dung lượng một thư mục.

## Đo project storage qua API

Project API có thể trả về thống kê storage khi được yêu cầu bằng `statistics=true` và người gọi có quyền phù hợp:

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}?statistics=true" \
  --output project.json

jq '.statistics | {
  repository_size,
  lfs_objects_size,
  job_artifacts_size,
  packages_size,
  container_registry_size,
  uploads_size,
  wiki_size,
  snippets_size
}' project.json
```

Các trường thống kê có thể khác nhau theo GitLab version, tier, tính năng và trạng thái cập nhật dữ liệu. Một số trường có thể không được trả về hoặc chưa được tính ngay lập tức. Xem API documentation của instance và so sánh với trang Usage Quotas để hiểu đúng phạm vi.

Không gọi API liên tục trong mọi job chỉ để đo storage. Nên thu thập theo lịch từ một job quản trị hoặc hệ thống monitoring có quyền đọc, rồi lưu số liệu theo thời gian để phân tích tăng trưởng.

## Quản lý artifact bằng retention

Artifact giữ dữ liệu cần thiết cho job sau, debugging và release. Giữ mọi artifact vô thời hạn làm storage tăng nhanh; xóa quá sớm có thể phá vỡ promotion và rollback.

Ví dụ đặt thời hạn cho test report và build output:

```yaml
build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "build-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 7 days

test:
  stage: test
  script:
    - ./ci/test.sh
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    expire_in: 14 days
```

Chọn `expire_in` theo mục đích:

- Artifact tạm của branch/merge request có thể giữ ngắn.
- Test report cần đủ lâu cho review và điều tra lỗi.
- Artifact dùng cho promotion cần tồn tại qua toàn bộ thời gian chờ phê duyệt.
- Release artifact cần được lưu theo retention policy và yêu cầu hỗ trợ/rollback của tổ chức.

GitLab có thể có thiết lập giữ artifact của pipeline mới nhất theo ref. Cơ chế này có thể ảnh hưởng việc artifact hết hạn; kiểm tra project settings trước khi dự đoán storage sẽ giảm bao nhiêu sau khi đổi `expire_in`.

Đừng lưu cùng một binary ở nhiều job nếu job sau có thể tải từ một artifact nguồn duy nhất. Dùng `needs:artifacts` để truyền đúng output cần thiết và tránh nhân bản không cần thiết.

## Quản lý Package Registry và Container Registry

Package và image version có thể tăng nhanh khi mỗi commit đều publish. Để kiểm soát:

- Chỉ publish package/image từ branch hoặc tag phù hợp với chính sách.
- Dùng version bất biến hoặc commit SHA để truy vết.
- Không publish lại cùng version với nội dung khác.
- Đặt cleanup policy cho image tag không còn được sử dụng.
- Giữ các release version và digest cần thiết cho rollback.
- Xóa package thử nghiệm hoặc snapshot theo lịch và theo chính sách owner.
- Kiểm tra retention của package registry riêng với retention của job artifacts.

Ví dụ image cleanup: giữ các release tag được bảo vệ và các image mới nhất theo chính sách; xóa tag thử nghiệm cũ sau khi xác nhận không còn deployment nào tham chiếu. Không xóa image chỉ dựa vào tuổi nếu chưa kiểm tra digest đang được staging, production hoặc rollback sử dụng.

Package Registry có thể không có cùng một cơ chế cleanup tự động cho mọi package format. Với định dạng không hỗ trợ policy phù hợp, dùng quy trình cleanup có kiểm soát qua API, có allowlist và log các package bị xóa.

## Cache: tối ưu tốc độ nhưng kiểm soát dung lượng

Cache dùng để tăng tốc, không phải kho lưu trữ sản phẩm. Cache lớn, key thay đổi liên tục hoặc nhiều nhánh tạo cache riêng có thể tăng storage và giảm hit rate.

```yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push

install_dependencies:
  image: node:22-alpine
  script:
    - npm ci --cache .npm --prefer-offline
```

Ví dụ này dùng lock file làm một phần cache key để cache gắn với dependency resolution. Hãy đánh giá `policy` theo vai trò job: job tạo cache có thể `pull-push`, trong khi nhiều consumer chỉ cần `pull` để tránh ghi đè cache chung.

Để giảm storage và giữ cache hiệu quả:

- Chỉ cache dependency có thể tái tạo từ manifest/lock file.
- Không cache `node_modules` hoặc build output nếu cách cache đó gây archive lớn và không ổn định cho môi trường runner.
- Đặt key dựa trên lock file và hệ điều hành/runtime khi cần.
- Dùng prefix riêng cho branch hoặc trust boundary nếu cache không nên chia sẻ.
- Đặt TTL/cleanup ở backend object storage nếu instance cho phép.
- Đo hit/miss và kích thước cache trước khi mở rộng phạm vi.

Cache miss phải làm pipeline chậm hơn, không được làm pipeline sai. Không lưu secrets, credential hoặc artifact phát hành duy nhất trong cache.

## Lập ngân sách và cảnh báo

Đặt ngân sách dựa trên baseline thay vì một giới hạn tùy ý. Có thể lập bảng theo project hoặc nhóm:

| Chỉ số | Baseline | Ngưỡng cảnh báo gợi ý | Hành động |
| --- | --- | --- | --- |
| Compute minutes | Trung bình theo chu kỳ gần đây | 70%, 85%, 95% quota | Xác định project/job tăng usage; dự báo tới ngày reset. |
| Runner queue P95 | Theo runner pool | Vượt SLO đã thống nhất | Kiểm tra capacity, concurrency, tag và autoscaling. |
| Self-managed runner cost | Theo tháng | Vượt ngân sách tháng hoặc forecast | Kiểm tra idle time, instance size và lịch scale down. |
| Artifact storage | Theo project/group | Tăng nhanh hoặc gần quota | Rà retention, duplicate artifacts và package copy. |
| Container registry | Theo project/group | Tăng liên tục theo tuần | Rà image tags, layer và cleanup policy. |
| Cache storage | Theo backend | Cache tăng nhưng hit rate thấp | Sửa key, TTL, phạm vi cache hoặc bỏ cache không hiệu quả. |

Các tỷ lệ 70/85/95% chỉ là ví dụ để xây dựng cảnh báo nội bộ, không phải ngưỡng GitLab mặc định. Điều chỉnh theo chu kỳ reset, tốc độ tăng usage và thời gian cần để xử lý.

Forecast đơn giản:

\[
Projected\ usage = Current\ usage + (Average\ daily\ usage \times Days\ remaining)
\]

Nếu projected usage vượt quota, hãy xem xét tối ưu hoặc nâng hạn mức trước khi hết chu kỳ. Đừng đợi tới khi pipeline release bị chặn mới xử lý.

## Tối ưu chi phí theo đơn vị giá trị

Đừng chỉ giảm số phút runner. Hãy xem chi phí để tạo ra một kết quả hữu ích, ví dụ một build đã kiểm thử, một release thành công hoặc một merge request được xác minh.

Các biện pháp thường có hiệu quả:

- Loại bỏ job trùng lặp giữa branch pipeline và MR pipeline bằng `workflow:rules`.
- Dùng `rules:changes` hoặc impact analysis để bỏ job không liên quan, nhưng giữ full validation khi không xác định được phạm vi ảnh hưởng.
- Dùng DAG `needs` để giảm elapsed time mà vẫn giữ required quality gates.
- Cache dependency có chọn lọc và đo hit rate.
- Chỉ upload artifact cần thiết, dùng retention theo mục đích.
- Tách test thành shard khi parallelism giảm critical path nhiều hơn chi phí setup.
- Dùng runner phù hợp workload; không cấp máy lớn cho job lint ngắn.
- Autoscale self-managed runners theo queue và giảm capacity khi nhàn rỗi.
- Hạn chế retry không cần thiết và xử lý nguyên nhân flaky tests.

Trước khi áp dụng, đo baseline và thay đổi từng yếu tố. Một cấu hình giảm compute nhưng làm giảm coverage, tăng failure lọt qua hoặc khiến rollback không thể thực hiện không phải là tối ưu tốt.

## Quy trình rà soát hàng tháng

1. Xuất compute usage theo namespace/project và so sánh với quota cùng kỳ trước.
2. Xếp hạng pipeline/job theo tổng duration và retry attempts.
3. Đối chiếu queued duration với runner capacity để tìm pool thiếu tài nguyên.
4. Kiểm tra storage breakdown: repository, LFS, artifacts, packages và container registry.
5. Tìm artifact/package/image cũ không còn được tham chiếu.
6. Kiểm tra cache size, hit rate và TTL.
7. Dự báo usage tới cuối chu kỳ và so với ngân sách.
8. Giao owner cho các hành động cleanup hoặc tối ưu.
9. Kiểm tra lại sau thay đổi để xác nhận quota, elapsed time và chất lượng không xấu đi.

## Chẩn đoán vấn đề thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Compute quota tăng nhanh | Pipeline trùng, nhiều retry, test chạy trên mọi ref hoặc job duration tăng. | Phân tích Jobs API, pipeline source, retries và nhóm job tiêu thụ nhiều nhất. |
| Queue tăng nhưng compute minutes không tăng tương ứng | Runner capacity hoặc concurrency không đủ. | Xem pending jobs, runner availability, tags và autoscaling. |
| Storage tăng dù repository ít thay đổi | Artifact, package, image hoặc LFS tăng. | Đọc storage breakdown và kiểm tra retention từng loại dữ liệu. |
| Đổi `expire_in` nhưng storage chưa giảm | Latest artifacts được giữ, cleanup chưa chạy hoặc dữ liệu thuộc loại khác. | Kiểm tra project settings, cleanup schedule và storage category. |
| Cache lớn nhưng pipeline vẫn chậm | Cache miss, key churn, archive quá lớn hoặc restore chậm. | Đo hit rate và thời gian restore; thu hẹp paths/key hoặc bỏ cache kém hiệu quả. |
| Self-managed runner tốn tiền khi ít job | Runner luôn bật hoặc autoscaling không scale down. | Đo idle time, cấu hình min/max capacity và lịch scale. |
| Xóa image làm deployment lỗi | Image digest vẫn được môi trường hoặc rollback sử dụng. | Kiểm tra deployment references và release inventory trước cleanup. |
| Usage API khác giao diện | Thống kê trễ, quyền hoặc phạm vi dữ liệu khác nhau. | Đối chiếu thời điểm cập nhật, tier, API fields và namespace scope. |

Khi xử lý cleanup, xác định owner và phạm vi trước khi xóa. Giữ lại release artifact, image digest, SBOM và dữ liệu cần cho điều tra theo chính sách của tổ chức.

## Bài thực hành

1. Mở Usage Quotas của namespace/project và ghi compute quota, usage hiện tại, chu kỳ reset.
2. Lấy danh sách jobs của một pipeline qua Jobs API; tính tổng duration, queued duration và số lần retry.
3. So sánh pipeline elapsed với tổng runner time để thấy ảnh hưởng của parallel jobs.
4. Lấy project statistics qua API hoặc trang usage; lập bảng repository, LFS, artifacts, packages và container registry.
5. Đặt `expire_in` khác nhau cho build artifacts và test reports; quan sát tác động sau cleanup.
6. Kiểm tra package/image cũ và tạo cleanup policy trong project thử nghiệm; bảo vệ release digest đang dùng.
7. Đo cache size và hit rate; thử thu hẹp paths hoặc đổi key theo lock file.
8. Với self-managed runner, ước lượng chi phí compute, memory, disk, network và idle time.
9. Lập forecast tới cuối chu kỳ và đặt cảnh báo ở các ngưỡng nội bộ.
10. Chọn một tối ưu, đo lại compute, storage, queue và chất lượng pipeline để xác nhận hiệu quả.

Khi hoàn thành, bạn có thể đọc được cả mức sử dụng quota, dung lượng lưu trữ và chi phí năng lực runner. Theo dõi riêng từng nhóm tài nguyên, đặt retention theo nhu cầu phát hành và tối ưu dựa trên số liệu giúp pipeline duy trì ổn định mà không lãng phí compute hoặc làm mất dữ liệu cần thiết.
