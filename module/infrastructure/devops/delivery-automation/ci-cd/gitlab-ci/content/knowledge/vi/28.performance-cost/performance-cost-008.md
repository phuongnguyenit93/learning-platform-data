# Giới hạn mức song song để không làm quá tải hệ thống đích

GitLab CI/CD cho phép nhiều pipeline và job chạy đồng thời. Điều này giúp build và kiểm thử nhanh hơn, nhưng có thể gây quá tải nếu nhiều job cùng cập nhật một cluster, database, môi trường staging, registry hoặc API có giới hạn tài nguyên. Hai lệnh triển khai cùng lúc có thể ghi đè trạng thái của nhau; nhiều migration đồng thời có thể khóa bảng; một đợt test tải lớn có thể vượt quota của dịch vụ bên ngoài.

Để kiểm soát tình huống này, cần phân biệt ba lớp giới hạn: số job được tạo trong pipeline, số job Runner có thể thực thi cùng lúc và số thao tác được phép tác động lên hệ thống đích. GitLab có các cơ chế khác nhau cho từng lớp. `parallel` và `parallel:matrix` tạo nhiều job; Runner `concurrent` và `limit` giới hạn sức chứa thực thi; `resource_group` tuần tự hóa các job cùng truy cập một tài nguyên trong một project.

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thiết kế pipeline bằng `.gitlab-ci.yml`, từ job, stage và rule đến build, kiểm thử, đóng gói và triển khai. Bài này tập trung vào việc giới hạn mức song song để hệ thống đích có đủ thời gian và tài nguyên xử lý, trong khi các công việc độc lập vẫn có thể chạy đồng thời.

## 1. Vì sao phải giới hạn mức song song?

Giả sử nhóm có ba pipeline được tạo gần nhau. Mỗi pipeline đều có job deploy production. Nếu không có cơ chế khóa, ba job có thể cùng cập nhật một cluster.

~~~text
Pipeline A: build -> test -> deploy production ───────┐
Pipeline B: build -> test -> deploy production ────┐  │
Pipeline C: build -> test -> deploy production ─┐  │  │
                                                ▼  ▼  ▼
                                         Production cluster
                                         3 deploy cùng lúc
~~~

Các tình huống thường gặp:

- **Triển khai đồng thời:** nhiều job cùng thay đổi deployment, service hoặc infrastructure state.
- **Database migration:** hai migration hoặc maintenance task cùng khóa bảng, thay đổi schema hoặc cập nhật dữ liệu.
- **Kiểm thử tích hợp:** nhiều test suite cùng gọi một sandbox hoặc API có giới hạn kết nối.
- **Cloud provisioning:** nhiều job đồng thời tạo VM, cluster, load balancer hoặc resource tính phí.
- **Thiết bị dùng chung:** nhiều job cùng flash firmware hoặc kiểm tra một thiết bị vật lý.
- **API quota:** nhiều job gọi cùng API, vượt giới hạn request hoặc gây HTTP 429.
- **Registry và package service:** nhiều job push hoặc cleanup cùng repository có chính sách giới hạn.

Không phải mọi job đều cần chạy tuần tự. Build, lint và unit test thường độc lập, nên vẫn nên chạy song song. Chỉ giới hạn các job hoặc đoạn công việc cùng tranh chấp một tài nguyên.

## 2. Ba lớp concurrency trong GitLab CI/CD

| Lớp | Cơ chế chính | Giới hạn điều gì? | Phạm vi |
| --- | --- | --- | --- |
| Tạo job | `parallel`, `parallel:matrix` | Số job instance được tạo từ một job | Một pipeline |
| Thực thi job | Runner `concurrent`, `limit` | Số job Runner thực thi cùng lúc | Một Runner process hoặc một runner entry |
| Truy cập tài nguyên đích | `resource_group` | Số job cùng dùng một khóa tài nguyên | Các pipeline trong cùng project |

Ba lớp này không thay thế nhau:

- `parallel:matrix` có thể tạo 20 job, nhưng không có nghĩa 20 job đều bắt đầu ngay.
- Runner có thể chạy 20 job đồng thời, nhưng điều đó không có nghĩa database chịu được 20 migration cùng lúc.
- `resource_group` có thể tuần tự hóa job deploy tới production, trong khi build và test vẫn chạy đồng thời.

Cần xác định giới hạn từ hệ thống đích trước. Nếu database chỉ cho phép một migration thay đổi schema tại một thời điểm, dùng một khóa tài nguyên chung cho migration. Nếu một API chấp nhận tối đa 10 request đồng thời, cần kiểm soát số request trong script hoặc qua rate limiter; khóa một job không tự giới hạn số luồng bên trong job đó.

## 3. Phân biệt stage, needs và resource_group

Ba cơ chế thường bị nhầm lẫn:

- **Stage:** điều khiển thứ tự giữa các nhóm job trong cùng pipeline. Job ở stage sau thường đợi stage trước hoàn tất.
- **`needs`:** tạo dependency graph để job có thể chạy ngay khi các job phụ thuộc hoàn tất, không cần đợi toàn bộ stage trước.
- **`resource_group`:** tuần tự hóa các job có cùng resource key giữa nhiều pipeline trong cùng project.

Ví dụ, hai pipeline có thể cùng hoàn tất stage test và cùng tạo job deploy. Stage và `needs` không ngăn hai job deploy chạy đồng thời; resource group mới thực hiện khóa tài nguyên chung.

~~~mermaid
flowchart TD
  A["Pipeline A: build/test"] --> B["deploy A"]
  C["Pipeline B: build/test"] --> D["deploy B"]
  B --> L["resource_group: production"]
  D --> L
  L --> E["Chỉ một deploy giữ khóa tại một thời điểm"]
  E --> F["Production cluster"]
~~~

Dùng stage và `needs` để tối ưu dependency trong pipeline. Dùng resource group để kiểm soát tranh chấp giữa các pipeline.

## 4. Dùng resource_group để tuần tự hóa job

Keyword `resource_group` tạo một nhóm khóa logic mà các job cùng tên phải sử dụng tuần tự. Khi một job đang giữ khóa, các job khác có cùng resource group sẽ chờ cho đến khi khóa được giải phóng. Bản thân keyword không tạo hay cấu hình tài nguyên cloud; nó chỉ điều phối thời điểm job được phép chạy.

Phân biệt `environment` và `resource_group`: environment ghi nhận đích triển khai, lịch sử deployment và URL; resource group mới thực hiện khóa concurrency. Khai báo `environment: production` mà không có `resource_group` không tự ngăn hai pipeline deploy production cùng lúc.

Ví dụ tối thiểu:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh production
  environment:
    name: production
  resource_group: production
~~~

Nếu nhiều pipeline cùng tạo `deploy_production`, chỉ một job được giữ resource group `production` tại một thời điểm. Các job build và test không dùng khóa này vẫn có thể chạy đồng thời.

Resource group là cơ chế mutual exclusion, tương tự semaphore có một slot. Một job chỉ khai báo một resource group. Khi job hoàn tất hoặc bị hủy, khóa được giải phóng để job tiếp theo có thể chạy.

## 5. Chọn khóa theo tài nguyên thực sự bị chia sẻ

Tên resource group phải đại diện cho tài nguyên mà các job cùng tranh chấp. Không nhất thiết mỗi job hoặc mỗi branch có một khóa riêng.

Ví dụ:

| Tài nguyên đích | Khóa đề xuất | Vì sao |
| --- | --- | --- |
| Production cluster dùng chung | `production-cluster` | Tất cả deployment vào cluster phải tuần tự |
| Database schema production | `production-db-migration` | Migration không được chạy chồng lấn |
| Staging environment dùng chung | `staging` | Mọi pipeline dùng cùng staging phải chờ nhau |
| Thiết bị phần cứng số 1 | `device-01` | Một thiết bị chỉ được một job điều khiển tại một thời điểm |
| API sandbox dùng chung | `sandbox-api` | Các test tích hợp cùng dùng quota/tài nguyên |

Nếu dùng `resource_group: "$CI_COMMIT_REF_SLUG"`, mỗi branch có thể có khóa khác nhau. Điều này không bảo vệ một staging environment dùng chung vì hai branch khác nhau sẽ dùng hai khóa khác nhau và vẫn có thể deploy đồng thời.

Ví dụ, nếu tất cả branch cùng deploy vào staging, hãy dùng khóa cố định:

~~~yaml
deploy_staging:
  stage: deploy
  script:
    - ./scripts/deploy.sh staging
  environment:
    name: staging
  resource_group: staging
~~~

Nếu mỗi branch có một review app độc lập, khóa theo slug có thể phù hợp:

~~~yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh "$CI_COMMIT_REF_SLUG"
  environment:
    name: "review/$CI_COMMIT_REF_SLUG"
  resource_group: "review/$CI_COMMIT_REF_SLUG"
~~~

Nguyên tắc: cùng một tài nguyên vật lý hoặc logic phải dùng cùng một khóa. Hai tên khóa khác nhau không tạo ra một khóa chung.

## 6. Giới hạn từng môi trường nhưng vẫn cho phép môi trường khác chạy song song

Có thể dùng biến CI/CD trong `resource_group`. Điều này hữu ích khi cùng một job triển khai nhiều môi trường:

~~~yaml
deploy:
  stage: deploy
  parallel:
    matrix:
      - TARGET_ENV: [development, staging, production]
  environment:
    name: "$TARGET_ENV"
  resource_group: "deploy-$TARGET_ENV"
  script:
    - ./scripts/deploy.sh "$TARGET_ENV"
~~~

Kết quả:

- Hai job cùng deploy staging trong các pipeline khác nhau phải chờ nhau vì dùng `deploy-staging`.
- Hai job deploy production phải chờ nhau vì dùng `deploy-production`.
- Job deploy staging và production có khóa khác nhau, nên có thể chạy song song nếu Runner và hệ thống đích cho phép.

Nếu nhiều môi trường thực chất cùng tác động một cluster hoặc database, hãy dùng chung khóa ở cấp cluster/database. Không tách khóa theo tên môi trường khi tài nguyên bên dưới vẫn là một.

## 7. Kết hợp parallel:matrix với resource_group

`parallel:matrix` tạo nhiều job instance với các giá trị biến khác nhau. Nó không tự giới hạn số job được phép truy cập cùng một hệ thống đích.

Ví dụ bốn job triển khai bốn stack:

~~~yaml
deploy_stacks:
  stage: deploy
  parallel:
    matrix:
      - STACK: [api, web, worker, scheduler]
  environment:
    name: production
  resource_group: production
  script:
    - ./scripts/deploy-stack.sh "$STACK"
~~~

Cả bốn job có thể được tạo trong pipeline, nhưng vì cùng dùng `resource_group: production`, chúng được thực thi tuần tự. Nếu một pipeline khác cũng deploy production, các job đó cũng phải chờ khóa.

Nếu bốn stack thực sự độc lập và có thể deploy đồng thời an toàn, hãy cân nhắc khóa riêng theo stack:

~~~yaml
deploy_stacks:
  stage: deploy
  parallel:
    matrix:
      - STACK: [api, web, worker, scheduler]
  environment:
    name: "production/$STACK"
  resource_group: "production-$STACK"
  script:
    - ./scripts/deploy-stack.sh "$STACK"
~~~

Khi đó mỗi stack có một khóa riêng, nhưng hai pipeline vẫn không thể deploy cùng stack cùng lúc.

GitLab cho phép `parallel` từ 1 đến 200 job instance cho một job. `parallel:matrix` có thể tạo tối đa 200 tổ hợp. Nếu số job tạo ra vượt sức chứa Runner, các job còn lại ở trạng thái chờ Runner; nếu vượt giới hạn hoạt động của instance, pipeline có thể không tạo được.

## 8. Resource group chỉ khóa một job tại một thời điểm

Một điểm quan trọng: `resource_group` không phải cấu hình giới hạn số lượng tùy ý như 2, 3 hoặc 5 job. Nó đảm bảo các job cùng khóa không chạy đồng thời, tức một slot tại một thời điểm.

Nếu hệ thống đích cho phép tối đa 3 deployment hoặc 5 tác vụ đồng thời, cần một cơ chế semaphore có số slot cụ thể ở hệ thống điều phối hoặc dịch vụ khóa bên ngoài. Có thể dùng một deployment controller, distributed semaphore, queue service hoặc API gateway để cấp slot.

Không nên tạo ba resource group tên `slot-1`, `slot-2`, `slot-3` rồi để job tự chọn ngẫu nhiên một khóa nếu không có cơ chế cấp phát slot độc quyền. Hai job có thể cùng chọn một slot hoặc hệ thống không phân bổ đều.

Ngoài ra, một job có thể khởi chạy nhiều request hoặc nhiều thread bên trong script. Resource group chỉ giới hạn số job giữ khóa; nó không tự giới hạn fan-out nội bộ. Hãy đặt worker pool hoặc semaphore trong script nếu một job có thể tạo nhiều thao tác song song.

## 9. Chọn process mode cho hàng đợi resource group

Resource group có bốn process mode. Mặc định là `unordered`.

| Process mode | Cách chọn job tiếp theo | Khi phù hợp |
| --- | --- | --- |
| `unordered` | Job nào sẵn sàng có thể được chọn; không đảm bảo thứ tự | Thứ tự deploy không quan trọng |
| `oldest_first` | Pipeline ID nhỏ hơn được ưu tiên trước | Cần áp dụng thay đổi theo thứ tự tạo pipeline |
| `newest_first` | Pipeline ID lớn hơn được ưu tiên trước | Muốn ưu tiên phiên bản mới; job phải idempotent |
| `newest_ready_first` | Chọn job mới nhất trong số các job đã sẵn sàng chờ khóa | Muốn ưu tiên job mới mà không chờ job mới hơn chưa sẵn sàng; job phải idempotent |

### unordered

Đây là chế độ mặc định. GitLab đảm bảo không có hai job cùng resource group chạy đồng thời, nhưng không đảm bảo thứ tự. Dùng khi mỗi job độc lập và việc deploy phiên bản nào trước không ảnh hưởng kết quả cuối.

### oldest_first

Job từ pipeline cũ được xử lý trước. Chế độ này phù hợp nếu mọi thay đổi cần được áp dụng tuần tự, ví dụ các bước cập nhật trạng thái phải theo thứ tự. Nhược điểm là pipeline cũ có thể làm chậm phiên bản mới.

### newest_first

Job từ pipeline mới hơn được ưu tiên. Điều này hữu ích khi phiên bản mới nhất quan trọng hơn các lần deploy cũ. Tuy nhiên, job cũ vẫn có thể được thực hiện sau job mới nếu chưa bị loại bỏ. Hãy kết hợp với tính năng ngăn deployment lỗi thời và thiết kế job idempotent.

### newest_ready_first

GitLab chọn job mới nhất trong hàng đợi các job đã sẵn sàng chờ resource. Chế độ này có thể tránh việc một pipeline mới hơn nhưng còn bị chặn bởi dependency làm trì hoãn job hiện đã sẵn sàng.

Với `newest_first` và `newest_ready_first`, job nên idempotent: chạy lại cùng một thao tác không làm hệ thống đích rơi vào trạng thái sai hoặc tạo tài nguyên trùng lặp.

## 10. Thay đổi process mode bằng Resource Groups API

Process mode được cấu hình qua API, không phải bằng một subkey trong `.gitlab-ci.yml`.

Endpoint:

~~~text
PUT /projects/:id/resource_groups/:key
~~~

Ví dụ đặt resource group `production` sang `newest_ready_first`:

~~~bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data "process_mode=newest_ready_first" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production"
~~~

Các giá trị hợp lệ:

- `unordered`
- `oldest_first`
- `newest_first`
- `newest_ready_first`

Resource group cần tồn tại trong project. Có thể kiểm tra danh sách resource group bằng:

~~~bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups"
~~~

Chỉ người có quyền phù hợp mới nên thay đổi process mode. Lưu ý API dùng project ID hoặc project path được URL-encode; key cũng cần URL-encode nếu chứa ký tự đặc biệt.

## 11. Phân biệt resource_group với Runner concurrency

GitLab Runner có ba thiết lập thường gặp trong `config.toml`:

| Thiết lập | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `concurrent` | Toàn bộ Runner process | Số job tối đa có thể chạy đồng thời qua các runner entry trong process đó |
| `limit` | Một `[[runners]]` entry | Số job tối đa mà runner entry đó xử lý đồng thời |
| `request_concurrency` | Một `[[runners]]` entry | Số request đồng thời để hỏi GitLab cấp job mới |

Ví dụ:

~~~toml
concurrent = 12

[[runners]]
  name = "build-runner"
  executor = "docker"
  limit = 8
  request_concurrency = 2

[[runners]]
  name = "integration-runner"
  executor = "docker"
  limit = 4
  request_concurrency = 2
~~~

Trong ví dụ:

- Toàn Runner process không chạy quá 12 job cùng lúc.
- Entry `build-runner` tối đa 8 job.
- Entry `integration-runner` tối đa 4 job.
- `request_concurrency` điều khiển việc hỏi GitLab có job mới, không phải số job đang thực thi.

`concurrent` là trần toàn cục, còn tổng job thực tế còn bị giới hạn bởi `limit` của các runner entry và số job phù hợp đang chờ. Cần theo dõi tải CPU, RAM, disk, network và autoscaler trước khi tăng các giá trị.

Không dùng `request_concurrency` như một cách giới hạn số deployment. Nó không điều khiển số request mà script gửi đến API của hệ thống đích.

## 12. Khi nào nên dùng Runner limit và khi nào nên dùng resource_group?

| Nhu cầu | Cơ chế phù hợp |
| --- | --- |
| Giới hạn toàn bộ job trên một Runner host | `concurrent` |
| Giới hạn job trên một runner entry hoặc executor pool | `limit` |
| Chỉ cho phép một job deploy production tại một thời điểm | `resource_group: production` |
| Các job build/test vẫn chạy song song nhưng deploy phải tuần tự | `resource_group` trên job deploy |
| Nhiều project cùng tác động một cluster | Deployment project chung hoặc external lock |
| Một job tạo nhiều request song song | Giới hạn worker pool hoặc semaphore trong script |
| Giới hạn số request mỗi giây/phút | Rate limiter hoặc API gateway |
| Giảm pipeline cũ không còn cần thiết | Auto-cancel redundant pipelines và `interruptible` |

Runner limit giới hạn các job được Runner đó nhận, kể cả những job không liên quan đến hệ thống đích đang được bảo vệ. Resource group nhắm đúng các job có cùng tài nguyên, nên thường phù hợp hơn để ngăn hai deployment tranh chấp nhau.

## 13. Resource group có phạm vi trong một project

Resource group được quản lý theo project. Hai project khác nhau cùng khai báo `resource_group: production` không tạo ra một khóa dùng chung. Vì vậy, nếu nhiều repository cùng deploy vào một cluster hoặc database, khóa trong từng project không đủ để bảo vệ tài nguyên chung.

Có hai hướng xử lý:

- **Central deployment project:** các project ứng dụng build/test độc lập rồi trigger pipeline trong project triển khai trung tâm. Resource group trong project trung tâm điều phối các thay đổi tới cùng tài nguyên.
- **External distributed lock/semaphore:** dùng hệ thống khóa hoặc deployment controller bên ngoài để mọi project cùng xin quyền trước khi tác động hệ thống đích.

Ví dụ parent pipeline giữ resource group trong khi chờ child deployment pipeline:

~~~yaml
# .gitlab-ci.yml - project điều phối
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh

test:
  stage: test
  script:
    - ./scripts/test.sh

deploy:
  stage: deploy
  trigger:
    include:
      - local: deploy.gitlab-ci.yml
    strategy: mirror
  resource_group: shared-production
~~~

`strategy: mirror` giúp trigger job phản ánh trạng thái downstream pipeline và giữ khóa cho đến khi child pipeline hoàn tất. Nếu không chờ downstream hoàn tất, khóa có thể được giải phóng trong khi hệ thống đích vẫn đang triển khai.

## 14. Tránh deadlock khi kết hợp parent-child pipeline

Không nên để trigger job ở parent chờ child pipeline trong khi một job khác của parent và job trong child cùng yêu cầu một resource group. Với process mode `oldest_first`, cấu hình như vậy có thể tạo deadlock: job deploy của parent được ưu tiên trong hàng đợi nhưng chưa thể chạy vì trigger job đang chờ child; child lại đứng sau job deploy của parent trong hàng đợi.

Cấu hình dễ gây deadlock:

~~~yaml
# Parent pipeline - không nên dùng mẫu này
test:
  stage: test
  trigger:
    include: child-pipeline.yml
    strategy: mirror

deploy:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  resource_group: production
~~~

Nếu child pipeline cũng cần `resource_group: production`, trigger job ở parent có thể chờ child hoàn tất, trong khi job deploy thuộc pipeline cha đã đứng trước child trong hàng đợi `oldest_first`. Job deploy của parent không thể bắt đầu trước khi trigger job kết thúc, còn child không lấy được khóa để kết thúc.

Cách thiết kế phù hợp là đặt khóa trên trigger job của parent để giữ khóa cho toàn bộ downstream operation, rồi để các job trong child không tự giành lại cùng khóa:

~~~yaml
# Parent pipeline
deploy_child:
  stage: deploy
  trigger:
    include:
      - local: child-deploy.yml
    strategy: mirror
  resource_group: production
~~~

Hãy thiết kế một điểm sở hữu khóa rõ ràng. Nếu nhiều pipeline hoặc nhiều tầng child cùng dùng resource group, kiểm tra thứ tự dependency để tránh vòng chờ.

## 15. Ngăn deployment lỗi thời ghi đè phiên bản mới

Resource group đảm bảo các deployment không chạy đồng thời, nhưng không tự đảm bảo deployment mới nhất luôn chạy sau cùng.

Ví dụ:

1. Pipeline A được tạo từ commit cũ.
2. Pipeline B được tạo từ commit mới hơn.
3. Job deploy B chạy trước và hoàn tất.
4. Job deploy A chạy sau và ghi đè phiên bản mới bằng phiên bản cũ.

GitLab có thiết lập **Prevent outdated deployment jobs** để ngăn job deploy cũ chạy sau khi đã có deployment mới hơn. Khi job bị xem là lỗi thời, nó có thể thất bại với thông báo deployment job cũ hơn latest deployment.

Để bật trong project, mở **Settings > CI/CD > General pipelines**, chọn **Prevent outdated deployment jobs** rồi lưu thay đổi. Cũng tại đây có tùy chọn **Allow job retries for rollback deployments**; hãy giữ chính sách rollback phù hợp với yêu cầu vận hành và quyền production.

Thiết lập này bổ sung cho resource group:

- Resource group ngăn hai deployment cùng chạy.
- Prevent outdated deployment jobs ngăn job cũ ghi đè deployment mới.
- Process mode quyết định job chờ khóa nào được chọn tiếp theo.

Cần hiểu rằng tuổi job được xác định theo thời điểm job bắt đầu, không đơn giản chỉ theo commit SHA. Nếu cần rollback về phiên bản cũ, hãy dùng quy trình rollback được kiểm soát hoặc pipeline mới theo chính sách của project. Không tắt bảo vệ outdated deployment chỉ để ép một job cũ chạy lại.

## 16. Dùng auto-cancel và interruptible để giảm tải pipeline lỗi thời

Khi người dùng push nhiều commit liên tiếp, pipeline cũ có thể không còn giá trị. GitLab có thể tự hủy pipeline dư thừa để tiết kiệm Runner và tránh chạy test trên code đã bị thay thế.

Có thể bật **Auto-cancel redundant pipelines** trong **Settings > CI/CD > General pipelines**. Cấu hình YAML `workflow:auto_cancel` cho phép tinh chỉnh hành vi cho từng pipeline.

Ví dụ:

~~~yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - validate
  - test
  - deploy

lint:
  stage: validate
  interruptible: true
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  interruptible: true
  script:
    - ./scripts/test.sh

deploy_production:
  stage: deploy
  interruptible: false
  resource_group: production
  environment:
    name: production
  script:
    - ./scripts/deploy.sh
~~~

Với `on_new_commit: interruptible`, GitLab có thể hủy các job được đánh dấu `interruptible: true` khi có commit mới. Job deploy đặt `interruptible: false` để không bị hủy giữa chừng do pipeline mới.

Có thể dùng `on_new_commit: conservative` nếu muốn hủy cả pipeline chỉ khi chưa có job không thể hủy bắt đầu. Chọn chế độ dựa trên khả năng rollback và tính an toàn của script. Không đánh dấu một job đang cập nhật hệ thống đích là interruptible nếu hủy giữa chừng có thể để lại trạng thái không nhất quán.

Auto-cancel giảm công việc lỗi thời, nhưng không thay thế resource group. Hai pipeline khác nhau vẫn có thể cùng deploy một target nếu không có khóa.

## 17. Concurrency khác với rate limiting

Concurrency là số thao tác đang chạy cùng lúc. Rate limiting là số thao tác được phép trong một khoảng thời gian.

Ví dụ:

- API cho phép tối đa 5 request đồng thời: cần giới hạn concurrency.
- API cho phép tối đa 60 request mỗi phút: cần giới hạn tốc độ request.
- Một job giữ resource group nhưng gửi 100 request song song: tài nguyên vẫn có thể bị quá tải dù chỉ có một job đang chạy.

Nếu hệ thống đích có quota theo thời gian:

- Dùng token bucket hoặc leaky bucket trong client/API gateway.
- Tôn trọng HTTP 429 và header `Retry-After` nếu có.
- Dùng exponential backoff và jitter khi retry.
- Giới hạn số worker bên trong script.
- Tránh nhiều job cùng retry theo chu kỳ cố định khiến request dồn lại.

Ví dụ retry có backoff cho một request:

~~~bash
attempt=0
max_attempts=5

while [ "$attempt" -lt "$max_attempts" ]; do
  if curl --fail --silent --show-error "$TARGET_API"; then
    exit 0
  fi

  attempt=$((attempt + 1))
  delay=$((2 ** attempt))
  sleep "$delay"
done

echo "Target API did not recover after retries" >&2
exit 1
~~~

Ví dụ trên chỉ minh họa exponential backoff cơ bản. Trong môi trường có nhiều client, nên thêm jitter để tránh tất cả job retry cùng thời điểm và cần xử lý riêng HTTP 429/Retry-After theo hợp đồng API.

## 18. Giữ khóa trong toàn bộ thời gian tài nguyên còn bị tác động

Một job không nên giải phóng resource group ngay sau khi gửi lệnh triển khai bất đồng bộ nếu rollout vẫn đang chạy.

Ví dụ không an toàn:

~~~bash
kubectl apply -f deployment.yaml
exit 0
~~~

Lệnh `kubectl apply` có thể trả về trước khi rollout hoàn tất. Job kết thúc, resource group được giải phóng và pipeline khác có thể bắt đầu deploy trong khi rollout trước vẫn đang thay đổi workload.

Cách tốt hơn là chờ hệ thống đích hoàn tất:

~~~bash
kubectl apply -f deployment.yaml

kubectl rollout status deployment/orders-api \
  --namespace=production \
  --timeout=300s
~~~

Nếu dùng công cụ triển khai bất đồng bộ, hãy đợi operation ID chuyển sang trạng thái hoàn tất hoặc để một downstream pipeline thực hiện toàn bộ quy trình và dùng `strategy: mirror` ở trigger job.

Nếu một quy trình gồm migration, deploy và smoke test phải được bảo vệ như một giao dịch duy nhất, giữ khóa qua toàn bộ chuỗi. Có thể gom vào một job điều phối hoặc một child pipeline được parent trigger giữ resource group. Nếu chỉ khóa từng job riêng lẻ, pipeline khác có thể chen vào giữa các bước.

## 19. Theo dõi hàng đợi và xác định điểm nghẽn

Khi job chờ, cần phân biệt đang đợi Runner hay đang đợi resource group.

| Trạng thái/triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `pending` | Chưa có Runner phù hợp hoặc Runner hết slot | Kiểm tra Runner online, tag, `concurrent`, `limit` |
| `waiting_for_resource` | Resource group đang được job khác giữ | Mở job và xem job currently using resource |
| Job chạy chậm dù Runner còn slot | Tài nguyên đích chậm, quota hoặc lock bên ngoài | Xem log, latency, HTTP 429 và metrics của target |
| Job chờ lâu trong `oldest_first` | Pipeline cũ hoặc dependency cũ đang đứng trước | Kiểm tra upcoming jobs và pipeline đang chặn |
| Child pipeline chờ khóa trong khi parent cũng chờ child | Deadlock do cùng resource group ở parent và child | Kiểm tra `trigger:strategy`, process mode và nơi khai báo khóa |
| Deploy cũ chạy sau deploy mới | Chưa bật Prevent outdated deployment jobs hoặc queue order chưa phù hợp | Kiểm tra process mode và deployment safety settings |

Theo dõi các chỉ số:

- Số job `pending` và `waiting_for_resource`.
- Thời gian chờ Runner và thời gian chờ resource group.
- Số job đồng thời tác động lên từng target.
- CPU, RAM, connection pool, database locks và API latency.
- Tỷ lệ HTTP 429, timeout, retry và deployment failure.
- Số pipeline bị auto-cancel và số deployment bị đánh dấu outdated.

Resource Groups API cũng cho phép xem job đang giữ khóa và các job đang chờ:

~~~bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production/current_job"

curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  "$CI_API_V4_URL/projects/$CI_PROJECT_ID/resource_groups/production/upcoming_jobs"
~~~

API trả về thông tin job hiện tại hoặc danh sách job trong hàng đợi, bao gồm trạng thái như `waiting_for_resource`, pipeline, ref và thời điểm tạo. Dùng dữ liệu này để tìm job đang giữ khóa hoặc pipeline cũ đang đứng trước trong queue.

Đo riêng thời gian queue và thời gian thực thi giúp biết nên tăng Runner capacity hay giảm mức song song tới target. Tăng Runner không giải quyết được một resource group đang khóa đúng cách; giảm concurrency không giải quyết được một API rate limit nếu một job tự gửi quá nhiều request.

## 20. Tình huống thực hành: bảo vệ staging và production

Giả sử nhóm có các pipeline build/test song song, nhưng staging và production là môi trường dùng chung. Cấu hình sau tạo hai khóa riêng:

~~~yaml
stages:
  - build
  - test
  - deploy

build:
  stage: build
  script:
    - ./scripts/build.sh
  interruptible: true

tests:
  stage: test
  parallel: 4
  script:
    - ./scripts/test-shard.sh "$CI_NODE_INDEX" "$CI_NODE_TOTAL"
  interruptible: true

deploy_staging:
  stage: deploy
  needs:
    - build
    - tests
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy.sh staging
    - ./scripts/verify.sh staging
  interruptible: false

deploy_production:
  stage: deploy
  needs:
    - build
    - tests
  environment:
    name: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh production
    - ./scripts/verify.sh production
  interruptible: false
  allow_failure: false
~~~

Kết quả mong đợi:

1. Một pipeline có thể chạy bốn test shard song song nếu Runner có đủ slot.
2. Nhiều pipeline có thể build và test cùng lúc.
3. Mỗi thời điểm chỉ có một job deploy staging.
4. Mỗi thời điểm chỉ có một job deploy production.
5. Deploy staging và production có thể chạy đồng thời vì chúng có khóa khác nhau, nếu hai môi trường không chia sẻ tài nguyên gây tranh chấp.
6. Production chỉ xuất hiện cho protected tag và cần thao tác manual.

Nếu staging và production cùng dùng một database hoặc một cluster không hỗ trợ hai thao tác deploy đồng thời, hãy dùng chung khóa cho tài nguyên đó thay vì tách theo environment.

## 21. Checklist thiết kế concurrency an toàn

- [ ] Xác định tài nguyên nào thực sự bị tranh chấp: cluster, database, API, thiết bị hoặc quota.
- [ ] Phân biệt số job được tạo, số job Runner chạy và số thao tác lên hệ thống đích.
- [ ] Giữ build/lint/unit test song song khi các job độc lập.
- [ ] Dùng `resource_group` cho các job cùng cập nhật một target.
- [ ] Dùng cùng một resource key cho mọi pipeline và branch tác động cùng tài nguyên.
- [ ] Không dùng tên khóa theo branch nếu môi trường đích được chia sẻ.
- [ ] Nhớ resource group có phạm vi trong một project; cùng key ở project khác không tạo khóa chung.
- [ ] Dùng deployment project trung tâm hoặc external lock nếu nhiều project cùng tác động target.
- [ ] Chọn process mode phù hợp: unordered, oldest_first, newest_first hoặc newest_ready_first.
- [ ] Đảm bảo job trong newest modes idempotent.
- [ ] Cân nhắc Prevent outdated deployment jobs để tránh phiên bản cũ ghi đè phiên bản mới.
- [ ] Dùng `interruptible` và auto-cancel cho build/test có thể hủy an toàn.
- [ ] Không hủy job deploy giữa chừng nếu có thể để lại trạng thái không nhất quán.
- [ ] Giữ resource lock đến khi rollout hoặc thao tác bất đồng bộ hoàn tất.
- [ ] Tránh parent-child pipeline cùng chờ một resource group gây deadlock.
- [ ] Hiểu Runner `concurrent`, `limit` và `request_concurrency` đúng phạm vi.
- [ ] Không nhầm concurrency với rate limit; giới hạn request/minute riêng.
- [ ] Kiểm soát fan-out bên trong script nếu một job tạo nhiều request song song.
- [ ] Theo dõi `pending`, `waiting_for_resource`, thời gian queue, latency và lỗi target.
- [ ] Kiểm thử với nhiều pipeline cùng chạy trước khi áp dụng cho production.

## 22. Tài liệu tham khảo

- [Resource groups](https://docs.gitlab.com/ci/resource_groups/) — khóa job giữa các pipeline, process mode, parent-child pipeline và troubleshooting.
- [Resource Groups API](https://docs.gitlab.com/api/resource_groups/) — xem và thay đổi process mode của resource group.
- [GitLab Well-Architected: deployment and recovery](https://about.gitlab.com/resources/well-architected/best-practices/recommendations/design-deployment-and-recovery/) — resource group có phạm vi project và cách điều phối khi nhiều project cùng cập nhật một target.
- [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) — `parallel`, `parallel:matrix`, `resource_group`, `interruptible` và `needs`.
- [GitLab Runner advanced configuration](https://docs.gitlab.com/runner/configuration/advanced-configuration/) — cấu hình `concurrent`, `limit` và `request_concurrency`.
- [Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/) — tuần tự hóa deployment, ngăn deployment lỗi thời và bảo vệ môi trường.
- [Auto-cancel redundant pipelines](https://docs.gitlab.com/ci/pipelines/settings/) — hủy pipeline lỗi thời và cấu hình `workflow:auto_cancel`.

