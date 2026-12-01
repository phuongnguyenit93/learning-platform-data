# Giới hạn đồng thời và phân bổ năng lực giữa các project

GitLab Runner có thể thực thi nhiều job cùng lúc. Số job chạy đồng thời ảnh hưởng trực tiếp đến thời gian chờ trong hàng đợi, tốc độ phản hồi của pipeline và mức tiêu thụ CPU, bộ nhớ, đĩa cũng như mạng. Nếu giới hạn quá thấp, runner không tận dụng hết tài nguyên; nếu đặt quá cao, nhiều job có thể tranh chấp tài nguyên và làm chậm toàn bộ project đang dùng chung hạ tầng.

Bài học thuộc chương **Runner** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào giới hạn số job đang chạy và cách phân bổ năng lực giữa nhiều project dùng chung runner.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt giới hạn `concurrent`, `limit` và `request_concurrency` trong GitLab Runner.
- Ước lượng số job đồng thời dựa trên tài nguyên thực tế của máy hoặc cụm chạy job.
- Phân bổ runner pool cho workload dùng chung và workload quan trọng.
- Hiểu cách `tags`, runner scope và executor ảnh hưởng đến việc định tuyến job.
- Nhận diện tác động của `parallel`, DAG và `resource_group` lên nhu cầu năng lực.
- Chẩn đoán tình trạng job pending, runner quá tải và bất cân bằng giữa các project.

## 1. Đồng thời trong GitLab Runner có nghĩa gì?

Một pipeline gồm nhiều job. Khi các job đủ điều kiện chạy và có runner phù hợp, GitLab Runner có thể thực thi chúng đồng thời. Năng lực thực tế phụ thuộc vào cấu hình giới hạn của runner, số runner manager đang hoạt động và tài nguyên mà môi trường thực thi cung cấp.

Ví dụ, một pipeline có ba job độc lập: lint mất 1 phút, unit test mất 4 phút và build mất 5 phút. Nếu có đủ ba slot và runner có đủ tài nguyên, chúng có thể chạy cùng lúc; thời gian hoàn tất gần bằng job lâu nhất. Nếu runner chỉ có một slot, các job phải xếp hàng và tổng thời gian có thể gần bằng tổng thời lượng của cả ba.

```mermaid
flowchart TD
    A["Project A: lint, test, build"] --> Q["Hàng đợi job"]
    B["Project B: test, package"] --> Q
    C["Project C: deploy"] --> Q
    Q --> R["Runner manager"]
    R --> G["Giới hạn đồng thời"]
    G --> P1["Slot 1"]
    G --> P2["Slot 2"]
    G --> P3["Slot 3"]
    P1 --> X["Thực thi job"]
    P2 --> X
    P3 --> X
```

Số slot chỉ là giới hạn trên. Job còn cần CPU, bộ nhớ, dung lượng đĩa, băng thông mạng, image và dịch vụ phụ trợ. Có ba giới hạn cấu hình thường cần phân biệt: `concurrent`, `limit` và `request_concurrency`.

## 2. Phân biệt `concurrent`, `limit` và `request_concurrency`

Các tùy chọn này nằm trong cấu hình GitLab Runner, thường là `config.toml` trên máy runner manager. Chúng không phải các khóa đặt trực tiếp trong `.gitlab-ci.yml`.

| Tùy chọn | Phạm vi | Chức năng |
| --- | --- | --- |
| `concurrent` | Toàn bộ runner manager | Giới hạn tổng số job được xử lý đồng thời bởi tất cả cấu hình runner trong tiến trình manager đó |
| `limit` | Một cấu hình `[[runners]]` | Giới hạn số job đồng thời của runner được khai báo trong cấu hình đó; `0` nghĩa là không đặt giới hạn riêng ở cấp này |
| `request_concurrency` | Một cấu hình `[[runners]]` | Giới hạn số yêu cầu đồng thời mà runner gửi tới GitLab để lấy job mới; không phải số job đang thực thi |

Giới hạn thực thi tổng thể bị ràng buộc bởi `concurrent` và các `limit` riêng của runner. Ví dụ, nếu `concurrent = 8`, runner A có `limit = 6` và runner B có `limit = 4`, tổng số job cùng chạy trong manager vẫn không vượt quá 8. Nếu chỉ có runner A nhận job, runner A cũng không thể vượt quá 6 job cùng lúc.

`request_concurrency` giải quyết việc runner hỏi GitLab để nhận job mới. Nó có thể ảnh hưởng tốc độ lấp đầy slot, đặc biệt khi GitLab bật long polling hoặc runner có nhiều slot trống. Tăng giá trị này không làm tăng số job được phép thực thi vượt `concurrent` hoặc `limit`.

## 3. Ví dụ cấu hình giới hạn cho nhiều runner

Giả sử một máy runner manager phục vụ hai nhóm workload: build/test thông thường và phát hành production. Nhóm vận hành muốn dành tối đa 8 slot cho workload dùng chung và 2 slot cho workload phát hành, với tổng không vượt quá 10 job.

Ví dụ `config.toml` rút gọn:

```toml
concurrent = 10

[[runners]]
  name = "shared-build"
  url = "https://gitlab.com"
  token = "glrt-REPLACE_WITH_SHARED_RUNNER_TOKEN"
  executor = "docker"
  limit = 8
  request_concurrency = 4

  [runners.docker]
    image = "alpine:3.21"

[[runners]]
  name = "production-release"
  url = "https://gitlab.com"
  token = "glrt-REPLACE_WITH_RELEASE_RUNNER_TOKEN"
  executor = "docker"
  limit = 2
  request_concurrency = 2

  [runners.docker]
    image = "alpine:3.21"
```

Trong ví dụ, `concurrent = 10` là trần tổng cho manager. `shared-build` có thể chạy tối đa 8 job và `production-release` tối đa 2 job. Các runner cần được tạo/gán scope và tag tương ứng trong GitLab để project gửi đúng loại job tới từng runner.

Đây là cách chia slot có giới hạn riêng. Nếu pool production đang rảnh, các job `shared-build` vẫn không tự động dùng hai slot đã dành riêng vì `limit = 8` giữ trần cho runner đó. Cách phân bổ này phù hợp khi muốn giữ năng lực dự phòng cho phát hành, nhưng có thể để tài nguyên nhàn rỗi. Nếu ưu tiên tận dụng tối đa tài nguyên, có thể dùng pool chung với `concurrent` phù hợp và áp dụng chính sách định tuyến, quota hoặc hạ tầng riêng theo nhu cầu.

Token trong cấu hình là thông tin xác thực. Không commit `config.toml` có token thật vào repository hoặc chia sẻ log cấu hình. Hãy giới hạn quyền đọc file cấu hình và dùng cơ chế quản lý secrets phù hợp cho máy runner.

## 4. Ước lượng concurrency từ tài nguyên

Không nên đặt `concurrent` chỉ dựa trên số CPU logic hoặc số project. Hãy ước lượng mức tiêu thụ của một job điển hình và dành phần tài nguyên cho hệ điều hành, runner manager, cache, dịch vụ phụ trợ và các tiến trình khác.

Ví dụ máy runner có 16 CPU logic và 32 GiB RAM. Một job build trung bình sử dụng khoảng 2 CPU và 4 GiB RAM. Ước lượng lý thuyết theo từng tài nguyên:

\[
C_{CPU} = \left\lfloor \frac{16}{2} \right\rfloor = 8
\]

\[
C_{RAM} = \left\lfloor \frac{32}{4} \right\rfloor = 8
\]

Nếu chỉ xét CPU và RAM, có thể bắt đầu thử nghiệm ở mức 8 job. Nhưng cần trừ phần dự phòng cho hệ điều hành, runner manager và dao động sử dụng. Nếu build còn tiêu thụ nhiều I/O đĩa hoặc băng thông mạng, các tài nguyên đó có thể trở thành nút thắt trước CPU/RAM.

Một cách ước lượng khái quát:

\[
C_{effective} = \min(C_{config}, C_{CPU}, C_{RAM}, C_{disk}, C_{network}, C_{backend})
\]

Trong đó `C_config` là giới hạn do `concurrent` và `limit` cho phép; các thành phần còn lại là số job mà tài nguyên tương ứng có thể phục vụ ở mức hiệu năng chấp nhận được. Đây là mô hình ước lượng để định hướng đo đạc, không phải công thức đảm bảo hiệu năng.

### Đo tải thay vì đoán

Khi tăng concurrency, theo dõi:

- CPU usage và load average của máy runner.
- Bộ nhớ khả dụng, swap và tình trạng OOM kill.
- Dung lượng đĩa, tốc độ đọc/ghi và thời gian giải nén artifact/cache.
- Network throughput, thời gian tải image và dependency.
- Thời gian job nằm trong trạng thái pending so với thời gian thực thi.
- Thời lượng job theo loại workload và tỷ lệ retry/failure.

Nếu tăng slot làm CPU/RAM thường xuyên chạm ngưỡng, job chậm hơn hoặc bị OOM, hãy giảm concurrency hoặc tăng tài nguyên. Nếu tài nguyên còn dư nhưng job pending, kiểm tra runner scope, tag, `limit`, `concurrent` và tốc độ lấy job trước khi tăng máy.

## 5. Phân bổ năng lực giữa các project

Khi nhiều project dùng chung runner, một project có thể tạo nhiều job cùng lúc và chiếm phần lớn slot đang có. GitLab Runner không biến `tags` thành cơ chế ưu tiên hay quota công bằng theo project. Tag chủ yếu định tuyến job tới runner có tag tương ứng; nó không tự đặt hạn mức số job cho một project.

Có một số cách tổ chức năng lực:

| Cách tổ chức | Khi phù hợp | Đặc điểm |
| --- | --- | --- |
| Pool dùng chung | Nhiều project có mức độ tin cậy và yêu cầu tài nguyên tương tự | Dễ tận dụng slot, nhưng project tải lớn có thể làm tăng thời gian chờ của project khác |
| Pool theo group | Các project trong cùng đơn vị cần chia sẻ công cụ và capacity | Giới hạn phạm vi và giúp theo dõi tải theo nhóm |
| Runner chuyên dụng cho project | Project có workload nặng, môi trường đặc thù hoặc SLA riêng | Tách ảnh hưởng tải, nhưng có thể làm tài nguyên nhàn rỗi |
| Pool riêng cho phát hành | Deploy hoặc signing cần khả năng sẵn sàng và quyền truy cập hạn chế | Giữ slot và môi trường riêng cho tác vụ quan trọng |

Ví dụ tổ chức có ba project:

- `web-portal`: lint, unit test và build thông thường.
- `data-platform`: job xử lý dữ liệu nặng, dùng nhiều RAM và I/O.
- `payments-production`: job triển khai production cần quyền truy cập mạng riêng.

Có thể dùng group runner hoặc instance runner cho job kiểm tra thông thường, runner pool riêng cho workload dữ liệu và project runner chuyên dụng cho production. Gán tag rõ ràng để định tuyến:

```yaml
web_tests:
  stage: test
  tags:
    - shared-linux
  script:
    - ./scripts/test-web.sh

data_validation:
  stage: test
  tags:
    - data-large-memory
  script:
    - ./scripts/validate-data.sh

deploy_production:
  stage: deploy
  tags:
    - payments-production
  script:
    - ./scripts/deploy-production.sh
```

Các tag trong ví dụ phải được cấu hình trên runner tương ứng. Khi job khai báo nhiều tag, runner cần đáp ứng tất cả tag đó. Hãy tránh đặt cùng một tag định tuyến lên cả runner dùng chung và runner chuyên dụng nếu muốn tách biệt workload.

### Giới hạn theo runner không phải quota theo project

`limit` áp dụng cho một cấu hình runner, không phải cho một project riêng lẻ. Nếu nhiều project dùng chung một runner, `limit = 8` giới hạn tổng job của runner đó, chứ không tự chia thành 8 slot cho từng project hoặc phân bổ đều giữa các project.

Nếu cần một giới hạn cứng theo project, có thể gán project vào runner/pool riêng với giới hạn phù hợp, hoặc áp dụng quota tại hạ tầng thực thi (chẳng hạn namespace/resource quota trong Kubernetes). Cần thiết kế scope và quyền gán runner để project khác không sử dụng pool dành riêng. Không dựa vào tag đơn thuần như một biện pháp kiểm soát quota hoặc bảo mật.

## 6. Quản lý job fan-out và các tài nguyên dùng chung

Concurrency không chỉ đến từ số pipeline. Một job có thể tạo nhiều job con bằng `parallel` hoặc `parallel:matrix`; DAG với `needs` cũng cho phép nhiều job bắt đầu sớm hơn. Cả hai đều có thể làm số job cần slot tăng đột ngột.

Ví dụ `parallel` tạo năm job kiểm thử:

```yaml
integration_tests:
  stage: test
  parallel: 5
  tags:
    - shared-linux
  script:
    - ./scripts/integration-test.sh
```

Khi pipeline tới job này, GitLab tạo năm bản job. Chúng cần năm slot phù hợp để chạy cùng lúc; nếu pool chỉ có hai slot trống, phần còn lại sẽ chờ. Hãy chọn số lượng song song dựa trên thời gian chạy, tài nguyên mỗi bản job và khả năng của runner.

### `resource_group` dùng để khóa tài nguyên chung

Một số job không nên chạy cùng lúc vì cùng thay đổi một môi trường hoặc tài nguyên, ví dụ hai lần triển khai staging. Có thể dùng `resource_group`:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging-environment
  script:
    - ./scripts/deploy-staging.sh
```

Các job trong cùng project dùng cùng resource group sẽ được tuần tự hóa để tránh thao tác đồng thời lên tài nguyên đó. `resource_group` không phải giới hạn tổng concurrency của runner và không tạo quota CPU/RAM. Nó cũng không phải khóa phân tán chung giữa nhiều project; nếu nhiều project cùng điều khiển một hệ thống bên ngoài, cần cơ chế điều phối/khóa ở cấp hệ thống đó.

## 7. Runner autoscaling và executor

Với tải biến động, có thể dùng kiến trúc runner tự mở rộng để tăng hoặc giảm số môi trường thực thi theo nhu cầu. Ví dụ, Kubernetes executor tạo pod cho từng job; năng lực thực tế phụ thuộc tài nguyên còn trống của cluster, requests/limits của pod và quota namespace. Các mô hình runner autoscaling trên hạ tầng máy ảo cũng có thể bổ sung worker khi hàng đợi tăng.

Autoscaling không loại bỏ giới hạn concurrency. Runner manager vẫn có giới hạn số job có thể phân phối, còn cluster hoặc cloud vẫn có giới hạn số pod/máy có thể khởi tạo. Cần phối hợp:

- Giới hạn job tại runner manager.
- Resource requests và limits cho từng job/pod.
- Quota CPU, RAM và số pod của cluster hoặc namespace.
- Giới hạn chi phí và tốc độ scale-out của hạ tầng.
- Thời gian khởi tạo máy/pod, tải image và cache dependency.

Nếu đặt concurrency cao hơn khả năng cấp phát tài nguyên của cluster, nhiều job có thể nằm chờ ở tầng Kubernetes dù GitLab Runner đã nhận chúng. Khi đó cần xem cả log runner và trạng thái pod/cluster để xác định hàng đợi nằm ở đâu.

## 8. Theo dõi và chẩn đoán hàng đợi

Khi pipeline chậm, cần phân biệt job đang chờ runner với job đã chạy nhưng thực thi chậm. Hai tình trạng này cần cách xử lý khác nhau.

| Dấu hiệu | Nguyên nhân có thể có | Cách kiểm tra |
| --- | --- | --- |
| Job pending lâu, runner không có slot trống | `concurrent` hoặc `limit` đã đạt trần | Đọc `config.toml`, kiểm tra số job đang chạy và hàng đợi |
| Job pending dù runner còn tài nguyên | Tag không khớp, scope không cho phép, runner pause/offline hoặc protected không phù hợp | Kiểm tra project assignment, tag, trạng thái và protected branch/tag |
| Runner có slot nhưng nhận job chậm | `request_concurrency` thấp hoặc long polling làm chậm việc nhận job | Kiểm tra log runner và cấu hình request concurrency |
| Job bắt đầu nhanh nhưng thời lượng tăng khi tải cao | CPU, RAM, disk hoặc network bị tranh chấp | Đối chiếu metrics tài nguyên với thời lượng job |
| Một project thường xuyên chiếm hết pool | Nhiều pipeline hoặc `parallel` tạo lượng job lớn | Định tuyến project sang pool riêng hoặc đặt capacity riêng |
| Pod job pending trong Kubernetes | Cluster thiếu tài nguyên hoặc chạm quota | Kiểm tra pod events, requests/limits và quota namespace |

Một số chỉ số nên theo dõi thường xuyên:

- Số job pending và thời gian chờ trước khi bắt đầu.
- Số job đang chạy theo runner và theo pool.
- CPU, RAM, đĩa, mạng của runner host hoặc cluster.
- Thời gian chạy theo loại job và project.
- Tỷ lệ job retry, timeout, OOM và lỗi khởi tạo executor.

Khi thay đổi `concurrent`, `limit` hoặc số runner, hãy so sánh các pipeline tương đương trước và sau thay đổi. Một mức concurrency cao hơn có thể giảm thời gian xếp hàng nhưng tăng thời gian thực thi do tranh chấp tài nguyên; mục tiêu là giảm thời gian hoàn tất ổn định và giữ mức sử dụng tài nguyên an toàn.

## 9. Quy trình điều chỉnh năng lực

Có thể điều chỉnh capacity theo chu trình sau:

1. **Đo hiện trạng:** lấy thời gian pending, thời lượng job và metrics tài nguyên theo từng pool.
2. **Phân loại workload:** tách job CPU-bound, memory-bound, I/O-bound, job cần mạng nội bộ và job phát hành.
3. **Đặt giới hạn ban đầu:** cấu hình `concurrent` theo năng lực manager/host; đặt `limit` theo runner pool; cấu hình `request_concurrency` để runner lấy job kịp thời.
4. **Định tuyến:** dùng runner scope và tag để đưa project/job vào pool phù hợp.
5. **Thử tải có kiểm soát:** tăng hoặc giảm số slot từng bước, theo dõi pending, thời gian job và lỗi tài nguyên.
6. **Điều chỉnh:** tăng tài nguyên, tách pool, giảm `parallel` hoặc giảm concurrency nếu tranh chấp xuất hiện.
7. **Rà soát định kỳ:** cập nhật giới hạn khi số project, kích thước job hoặc mô hình triển khai thay đổi.

Không thay đổi nhiều giới hạn cùng lúc nếu chưa có số đo cơ sở. Thay đổi từng yếu tố giúp xác định nguyên nhân tác động và giữ khả năng quay lại cấu hình ổn định.

## Checklist hoàn thành

- [ ] Phân biệt `concurrent`, `limit` và `request_concurrency`.
- [ ] Hiểu `concurrent` áp dụng cho tổng job của runner manager và `limit` áp dụng cho từng runner config.
- [ ] Ước lượng concurrency từ CPU, RAM, disk, network và giới hạn backend.
- [ ] Biết phân bổ pool dùng chung, group và runner chuyên dụng theo workload.
- [ ] Hiểu tag định tuyến job nhưng không phải quota hoặc cơ chế ưu tiên.
- [ ] Đánh giá ảnh hưởng của `parallel`, DAG và `resource_group`.
- [ ] Biết đọc trạng thái pending và metrics để xác định điểm nghẽn.
- [ ] Điều chỉnh capacity theo số đo và kiểm tra lại thời gian pipeline.

Khi hiểu các giới hạn đồng thời và biết đo năng lực thực tế, bạn có thể cân bằng tốc độ pipeline với chi phí và độ ổn định, đồng thời giảm tình trạng một project làm ảnh hưởng đến các project khác dùng chung hạ tầng CI/CD.
