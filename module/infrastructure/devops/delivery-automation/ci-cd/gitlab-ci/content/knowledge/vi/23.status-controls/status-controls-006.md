# `interruptible` và việc hủy công việc đã lỗi thời

Bài học này thuộc chương **Trạng thái và điều khiển** của module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Khi một nhánh nhận nhiều commit liên tiếp, pipeline của commit cũ có thể vẫn đang chờ runner hoặc chạy test trong khi pipeline mới đã được tạo. Tiếp tục xử lý mọi pipeline cũ có thể lãng phí tài nguyên và làm chậm phản hồi cho commit mới nhất. GitLab có cơ chế tự động hủy pipeline dư thừa và thuộc tính `interruptible` để xác định job nào có thể bị hủy an toàn.

Không phải job nào cũng nên bị hủy. Build và test thường có thể dừng khi đã có commit mới thay thế. Một job đang triển khai production, chạy migration hoặc thực hiện thao tác có tác động bên ngoài có thể cần hoàn tất hoặc tự xử lý trạng thái trước khi dừng. Bài học này giúp phân loại công việc, cấu hình chế độ auto-cancel và bảo vệ những bước không thể ngắt tùy tiện.

## 1. Vì sao cần hủy công việc đã lỗi thời?

Giả sử một developer push ba commit liên tiếp lên cùng branch. Mỗi commit tạo một pipeline:

```text
Branch feature/search

Commit A  ── Pipeline A: build ── test ───────────────
Commit B       ── Pipeline B: build ── test ─────────
Commit C            ── Pipeline C: build ── test ────
                                               mới nhất
```

Khi pipeline C đã kiểm tra commit mới nhất, pipeline A và B có thể không còn giá trị cho quyết định merge. Nếu vẫn để chúng chạy, chúng có thể:

- Chiếm runner và làm pipeline mới phải chờ.
- Tải dependency, khởi động service hoặc chạy test tốn thời gian dù kết quả không còn được dùng.
- Tạo artifact từ commit cũ khiến người vận hành nhầm lẫn.
- Thực hiện các thao tác ngoài ý muốn nếu job cũ có quyền publish hoặc deploy.

GitLab có thể tự động hủy pipeline cũ trên cùng branch khi pipeline mới được tạo, nếu tính năng auto-cancel redundant pipelines được bật và chính sách cho phép. Thuộc tính `interruptible` giúp xác định job nào có thể bị dừng trong quá trình đó.

Điều quan trọng là phân biệt **công việc có thể thay thế** và **công việc có tác động cần bảo vệ**. Pipeline mới có thể thay thế kết quả build/test cũ, nhưng không phải lúc nào cũng nên ngắt một thao tác phát hành đang diễn ra.

## 2. Thuộc tính `interruptible` của job

`interruptible` là thuộc tính job trong `.gitlab-ci.yml`:

- `interruptible: true`: job có thể bị GitLab tự động hủy khi pipeline trở nên dư thừa theo chính sách auto-cancel.
- `interruptible: false`: job không bị tự động hủy bởi cơ chế auto-cancel job theo chế độ interruptible. Đây cũng là trạng thái mặc định nếu không khai báo.

Ví dụ:

```yaml
unit-tests:
  stage: test
  interruptible: true
  script:
    - ./scripts/test-unit.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy-production.sh
```

Unit test của commit cũ có thể dừng khi một pipeline mới thay thế nó. Job deploy production được đánh dấu không interruptible để tránh bị auto-cancel trong lúc thực hiện thao tác phát hành.

### `interruptible` không tự bật auto-cancel

Chỉ đặt `interruptible: true` không có nghĩa job sẽ tự dừng khi có commit mới. Cần bật và cấu hình tính năng auto-cancel redundant pipelines ở project hoặc bằng `workflow:auto_cancel:on_new_commit`. Khi không có chính sách auto-cancel áp dụng, thuộc tính này không tự tạo ra sự kiện hủy.

### Giá trị mặc định và phạm vi cấu hình

Nếu không khai báo, job mặc định là `interruptible: false`. Có thể đặt mặc định cho nhiều job bằng `default`:

```yaml
default:
  interruptible: true

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  script:
    - ./scripts/build.sh

test-app:
  stage: test
  script:
    - ./scripts/test.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy.sh
```

Với cấu hình này, job thông thường kế thừa `interruptible: true`; job deploy ghi đè thành `false`. Chỉ dùng mặc định toàn cục khi phần lớn job trong pipeline thực sự có thể dừng an toàn. Nếu có nhiều loại job với tác động khác nhau, khai báo tường minh giúp reviewer hiểu chính sách ngay tại job.

## 3. Ba chế độ `workflow:auto_cancel:on_new_commit`

GitLab cho phép chọn cách xử lý pipeline cũ khi có commit mới trên cùng branch bằng `workflow:auto_cancel:on_new_commit`. Ba giá trị chính là `conservative`, `interruptible` và `none`.

| Chế độ | Hành vi | Khi phù hợp |
| --- | --- | --- |
| `conservative` | Chỉ tự động hủy pipeline cũ nếu chưa có job không interruptible nào bắt đầu chạy | Muốn bảo vệ pipeline ngay khi một bước quan trọng đã bắt đầu |
| `interruptible` | Hủy các job có `interruptible: true`; job `false` tiếp tục chạy | Muốn dừng phần việc có thể thay thế nhưng vẫn để các bước quan trọng hoàn tất |
| `none` | Không tự động hủy pipeline cũ khi có commit mới | Pipeline cần giữ mọi lần chạy hoặc có quy trình điều khiển riêng |

Ví dụ chọn chế độ `interruptible`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  interruptible: true
  script:
    - ./scripts/build.sh

test-app:
  stage: test
  interruptible: true
  script:
    - ./scripts/test.sh

deploy-production:
  stage: deploy
  interruptible: false
  script:
    - ./scripts/deploy-production.sh
```

Khi pipeline mới được tạo, build/test của pipeline cũ có thể bị hủy nếu chúng vẫn đang chạy và được đánh dấu interruptible. Job deploy không interruptible có thể tiếp tục. Chế độ này hữu ích khi muốn tiết kiệm runner nhưng vẫn bảo vệ một bước có tác động quan trọng.

### Chế độ `conservative`

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative
```

Trong chế độ conservative, GitLab chỉ hủy pipeline cũ nếu chưa có job `interruptible: false` nào bắt đầu. Khi một job không interruptible đã bắt đầu chạy, pipeline cũ được bảo vệ khỏi việc auto-cancel toàn pipeline. Điều này tạo ra một ranh giới đơn giản: trước bước quan trọng, pipeline có thể bị thay thế; sau khi bước quan trọng bắt đầu, pipeline được phép hoàn tất.

Ví dụ, nếu build và test là interruptible, còn deploy là non-interruptible, pipeline cũ có thể bị hủy khi đang build/test. Khi deploy đã bắt đầu, pipeline cũ không bị hủy theo chế độ conservative.

Lưu ý: job `interruptible: false` đang pending hoặc manual nhưng chưa bắt đầu không tạo ra ranh giới bảo vệ này. Nếu pipeline mới xuất hiện trước khi job đó chạy, pipeline cũ vẫn có thể bị hủy trong conservative mode.

### Chế độ `none`

```yaml
workflow:
  auto_cancel:
    on_new_commit: none
```

Chế độ này tắt auto-cancel do commit mới. Pipeline cũ tiếp tục theo luồng bình thường, trừ khi người dùng hoặc một cơ chế khác hủy nó. Dùng khi mọi pipeline đều có ý nghĩa độc lập, ví dụ pipeline kiểm chứng một snapshot, benchmark cần lưu đủ kết quả hoặc quy trình phát hành cần kiểm soát riêng.

Chế độ `none` có thể làm tăng số job chạy đồng thời. Hãy kết hợp giới hạn concurrency, thời gian timeout và chính sách lưu artifact để tránh tích tụ công việc.

## 4. So sánh hành vi bằng timeline

Giả sử pipeline cũ có ba job: `build` và `test` interruptible; `deploy` non-interruptible. Pipeline mới được tạo trong lúc `test` đang chạy.

```mermaid
sequenceDiagram
    participant P1 as Pipeline cũ
    participant P2 as Pipeline mới
    participant G as GitLab auto-cancel
    P1->>P1: build (interruptible) hoàn tất
    P1->>P1: test (interruptible) đang chạy
    P2->>G: Pipeline mới được tạo trên cùng branch
    alt on_new_commit = interruptible
        G->>P1: Hủy test interruptible
        Note over P1: Job non-interruptible nếu đã chạy vẫn tiếp tục
    else on_new_commit = conservative
        G->>P1: Hủy pipeline nếu chưa có job non-interruptible bắt đầu
    else on_new_commit = none
        G-->>P1: Không tự động hủy
    end
```

Khác biệt quan trọng giữa `conservative` và `interruptible` xuất hiện khi pipeline cũ đã bắt đầu một job non-interruptible:

- `conservative`: không hủy pipeline cũ nữa.
- `interruptible`: vẫn hủy các job interruptible, trong khi job non-interruptible tiếp tục.
- `none`: không hủy vì commit mới.

Hãy chọn theo mục tiêu vận hành. Nếu muốn một bước quan trọng bảo vệ toàn bộ phần còn lại của pipeline, conservative dễ hiểu. Nếu muốn tiếp tục các job quan trọng nhưng dừng những job có thể thay thế, interruptible linh hoạt hơn.

## 5. Phân loại job trước khi đánh dấu interruptible

Không nên chọn `interruptible` chỉ dựa trên thời gian chạy. Hãy xem xét side effect và khả năng lặp lại của công việc.

| Loại job | Thiết lập thường phù hợp | Lý do |
| --- | --- | --- |
| Lint, format, static analysis | `true` | Kết quả của commit cũ được thay thế bởi commit mới |
| Unit test | `true` | Không cần hoàn tất test trên commit đã lỗi thời nếu commit mới sẽ được kiểm tra |
| Build artifact tạm | `true` | Binary cũ không cần tiếp tục nếu không được phát hành |
| Integration test với service tạm | `true` nếu cleanup an toàn | Có thể dừng, nhưng cần xử lý database/container tạm còn sót |
| E2E test trên review environment | Thường `true` nếu môi trường được cô lập | Pipeline mới sẽ kiểm tra trạng thái mới hơn; cần dọn môi trường cũ |
| Publish package ổn định | Thường `false` sau quality gate | Upload version hoặc tag có thể là side effect khó đảo ngược |
| Deploy staging/production | Thường `false` khi đã bắt đầu | Tránh ngắt giữa thao tác thay đổi môi trường |
| Database migration | Thường `false` khi đã bắt đầu | Migration có thể thay đổi schema và cần hoàn tất/rollback có kiểm soát |
| Benchmark hoặc snapshot có giá trị độc lập | Tùy mục tiêu | Có thể cần giữ kết quả của từng commit để so sánh |

Một job có thể được đánh dấu interruptible nếu script được thiết kế để dừng an toàn, không để lại trạng thái không nhất quán và không thực hiện side effect không thể đảo ngược. Ngược lại, job test cũng có thể cần xử lý cleanup nếu đã tạo resource bên ngoài.

## 6. Thiết kế ranh giới giữa công việc có thể dừng và không thể dừng

Với `conservative`, một job non-interruptible đã bắt đầu sẽ bảo vệ pipeline cũ khỏi auto-cancel. Có thể tận dụng đặc điểm này bằng cách đặt ranh giới trước bước phát hành.

Ví dụ:

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative

stages:
  - validate
  - release

validate:
  stage: validate
  interruptible: true
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

release:
  stage: release
  interruptible: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - ./scripts/publish-and-release.sh
```

Khi `release` bắt đầu, pipeline được bảo vệ trong conservative mode. Nếu commit mới xuất hiện khi validation đang chạy, pipeline cũ có thể bị hủy. Với tag protected, pipeline release thường không có một commit mới trên cùng branch để thay thế theo luồng thông thường, nhưng đánh dấu non-interruptible vẫn thể hiện rõ ý định vận hành.

### Đặt non-interruptible job quá sớm

Nếu một job kiểm tra nhỏ, không có side effect và chạy đầu tiên được đặt `interruptible: false`, conservative mode có thể không còn hủy pipeline cũ khi job đó đã bắt đầu. Điều này làm giảm hiệu quả tiết kiệm runner.

Chỉ đặt ranh giới non-interruptible tại thời điểm pipeline bắt đầu thực hiện công việc cần được bảo vệ. Trước đó, để các bước build/test có thể dừng khi bị thay thế.

### Đặt non-interruptible job quá muộn

Nếu một bước publish/deploy có side effect nhưng chỉ được bảo vệ sau khi đã bắt đầu, hãy xem xét thứ tự dependency và điều kiện trigger. Bảo đảm job quan trọng không bị chạy sớm ngoài dự kiến và chỉ nhận đầu vào đã được kiểm tra.

## 7. Ví dụ pipeline cho commit liên tiếp

Ví dụ dưới đây dùng chế độ `interruptible`: các job kiểm tra và build tạm có thể bị dừng, còn deploy được bảo vệ.

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - build
  - test
  - deploy

build-app:
  stage: build
  interruptible: true
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit-tests:
  stage: test
  interruptible: true
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  interruptible: true
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/

deploy-staging:
  stage: deploy
  interruptible: false
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  environment:
    name: staging
  resource_group: staging
  script:
    - ./scripts/deploy-staging.sh dist/
```

Pipeline mới có thể dừng các job build/test interruptible của pipeline cũ. Nếu deploy staging của pipeline cũ đã bắt đầu, nó không bị auto-cancel bởi chế độ interruptible. `resource_group: staging` tuần tự hóa các job dùng cùng resource group để tránh hai job deploy cùng lúc vào staging.

`resource_group` và `interruptible` giải quyết hai vấn đề khác nhau: `interruptible` quyết định khả năng bị auto-cancel khi pipeline dư thừa; `resource_group` điều phối quyền sử dụng tài nguyên dùng chung. Không dùng một thuộc tính thay cho thuộc tính còn lại.

## 8. `resource_group` không tự chọn pipeline mới nhất

Nếu hai pipeline cùng có job deploy staging, `resource_group` bảo đảm không có hai job cùng giữ resource group tại một thời điểm. Nhưng việc tuần tự hóa không tự động có nghĩa job mới nhất luôn chạy trước hoặc job cũ tự bị bỏ qua.

Để tránh deploy một commit đã lỗi thời:

- Dùng auto-cancel để dừng job có thể thay thế trước khi chúng tạo side effect.
- Kiểm tra commit/ref còn là phiên bản được phép triển khai ngay trước khi deploy.
- Dùng `resource_group` để serialize các thao tác cùng môi trường.
- Thiết kế deploy idempotent và có cơ chế rollback/compensation.
- Cân nhắc process mode của resource group nếu cần thứ tự xử lý cụ thể; kiểm tra cách cấu hình trên GitLab instance.

Ví dụ kiểm tra ref trước deploy:

```yaml
deploy-staging:
  stage: deploy
  interruptible: false
  resource_group: staging
  script:
    - ./scripts/assert-deployable-commit.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./scripts/deploy-staging.sh
```

`assert-deployable-commit.sh` là script của project, cần kiểm tra chính sách phiên bản được phép triển khai bằng nguồn dữ liệu đáng tin cậy. Không nên chỉ so sánh tên branch nếu release process có tag hoặc approval riêng.

## 9. Cleanup khi job bị hủy

Job interruptible có thể bị dừng trong lúc script đang chạy. Nếu script đã tạo tài nguyên bên ngoài, việc hủy tiến trình không bảo đảm tài nguyên đó tự biến mất.

Các tài nguyên cần quan tâm:

- Database/schema/tenant tạm được tạo cho integration test.
- Review app, namespace Kubernetes hoặc container service.
- Lock, lease hoặc reservation trong hệ thống bên ngoài.
- File tạm, process nền hoặc tunnel.
- Cloud resource được tạo trong job.
- Artifact chưa upload hoặc dữ liệu tạm trên runner.

### Thiết kế cleanup có thể lặp lại

- Dùng tên resource gắn với `CI_PIPELINE_ID` hoặc `CI_JOB_ID` để xác định chủ sở hữu.
- Tạo TTL/expiration cho resource bên ngoài để tự dọn nếu job không chạy tới cleanup.
- Dùng thao tác delete idempotent: resource đã xóa thì cleanup vẫn thành công.
- Nếu dùng shell script, có thể dùng trap để xử lý tín hiệu dừng khi môi trường hỗ trợ.
- Không phụ thuộc hoàn toàn vào `after_script` vì runner/host có thể bị dừng đột ngột hoặc không còn thời gian thực thi cleanup.
- Theo dõi và dọn tài nguyên mồ côi bằng job định kỳ hoặc controller riêng.

Ví dụ shell minh họa cleanup khi nhận tín hiệu kết thúc:

```bash
#!/usr/bin/env bash
set -euo pipefail

RESOURCE_NAME="review-${CI_PIPELINE_ID}-${CI_JOB_ID}"

cleanup() {
  ./scripts/delete-review-resource.sh "$RESOURCE_NAME" || true
}

trap cleanup EXIT INT TERM

./scripts/create-review-resource.sh "$RESOURCE_NAME"
./scripts/run-integration-tests.sh "$RESOURCE_NAME"
```

Trap giúp gọi cleanup khi shell nhận các tín hiệu được xử lý, nhưng không bảo đảm chạy khi máy runner bị mất điện, process bị kill cưỡng bức hoặc môi trường bị hủy. TTL ở hệ thống quản lý resource vẫn cần thiết.

### Cleanup không được làm lộ secrets

Lệnh cleanup có thể cần token để xóa resource. Chỉ cấp credential tối thiểu cho job, không in token ra log và không lưu file credential vào artifact/cache. Nếu job bị hủy, token ngắn hạn hoặc quyền có scope theo resource sẽ giảm tác động của bản sao còn sót.

## 10. Phân biệt auto-cancel với các cơ chế điều khiển khác

| Cơ chế | Mục đích | Không thay thế |
| --- | --- | --- |
| `interruptible` + auto-cancel | Dừng job/pipeline cũ khi có pipeline mới trên cùng branch theo chính sách | Retry, timeout hoặc tuần tự hóa deployment |
| `timeout` | Giới hạn thời gian tối đa job được chạy | Hủy pipeline cũ ngay khi có commit mới |
| `retry` | Chạy lại job khi gặp lỗi thuộc điều kiện retry | Hủy job không còn cần thiết |
| `resource_group` | Giới hạn số job cùng sử dụng một tài nguyên dùng chung | Xác định job nào đã lỗi thời |
| `rules` / `workflow:rules` | Quyết định pipeline/job có được tạo hay không | Dừng một job đã chạy chỉ vì commit mới |
| Manual cancel | Người có quyền chủ động hủy pipeline/job | Chính sách auto-cancel tự động |

Ví dụ, `timeout: 20 minutes` giúp dừng test bị treo sau 20 phút, nhưng không làm test của commit A dừng ngay khi commit B được push. Muốn hủy công việc cũ khi có commit mới, cần auto-cancel và `interruptible` phù hợp.

## 11. Giới hạn và các tình huống cần cân nhắc

### Pipeline mới phải thuộc cùng branch phù hợp

Auto-cancel redundant pipelines chủ yếu nhằm thay thế pipeline cũ khi có pipeline mới trên cùng branch. Nó không phải cơ chế toàn cục để hủy mọi pipeline khác branch hoặc mọi pipeline trong project. Merge request, tag, schedule và pipeline được tạo thủ công có thể có ngữ cảnh khác; kiểm tra setting và loại pipeline thực tế.

### Job đã hoàn tất không bị chạy ngược lại

`interruptible` không hoàn tác một job đã hoàn tất. Nếu job cũ đã publish package hoặc cập nhật môi trường, auto-cancel không tự xóa package hay rollback deployment. Cần quy trình promotion, retention, rollback và kiểm tra version riêng.

### Job non-interruptible vẫn có thể thất bại

Đánh dấu `interruptible: false` không bảo đảm job thành công hoặc không bị dừng bởi mọi nguyên nhân. Job vẫn có thể lỗi, timeout, bị người có quyền hủy hoặc runner gặp sự cố. Thuộc tính chỉ điều khiển hành vi auto-cancel theo chính sách commit mới.

### Pending/manual job không bảo vệ pipeline trong conservative mode

Một job non-interruptible chưa bắt đầu chưa tạo ranh giới bảo vệ conservative. Vì vậy, nếu pipeline có manual deploy đang chờ, commit mới vẫn có thể khiến pipeline cũ bị auto-cancel trước khi người dùng nhấn Play. Nếu quy trình cần giữ manual job để phát hành một commit cụ thể, hãy dùng chính sách pipeline/ref phù hợp và kiểm tra retention/artifact; không dựa vào `interruptible: false` của job chưa bắt đầu.

### Thay đổi cấu hình không tác động hồi tố mọi job

`interruptible` được xác định từ cấu hình của job trong pipeline đã tạo. Sửa `.gitlab-ci.yml` ở commit mới không thay đổi thuộc tính của job trong pipeline cũ đang chạy. Pipeline cũ được điều khiển theo cấu hình mà nó đã nhận khi được tạo.

## 12. Chẩn đoán khi pipeline cũ không bị hủy

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Pipeline cũ vẫn chạy sau commit mới | Auto-cancel redundant pipelines chưa bật hoặc `on_new_commit: none` | Kiểm tra project CI/CD settings và `workflow:auto_cancel` |
| Pipeline không bị hủy ở conservative mode | Một job `interruptible: false` đã bắt đầu | Xem job nào đã start và giá trị interruptible của nó |
| Test cũ vẫn chạy ở interruptible mode | Job được đặt `interruptible: false` hoặc pipeline mới không thuộc cùng branch phù hợp | Kiểm tra cấu hình job, ref và loại pipeline |
| Deploy cũ vẫn chạy | Deploy được đặt `interruptible: false` | Đây là hành vi bảo vệ dự kiến; dùng resource group và kiểm tra commit trước deploy |
| Pipeline cũ bị hủy trước manual deploy | Non-interruptible manual job chưa bắt đầu trong conservative mode | Xem lại ranh giới pipeline và chính sách giữ release job |
| Resource test vẫn tồn tại sau cancel | Cleanup không chạy hoặc hệ thống bên ngoài không nhận tín hiệu dừng | Kiểm tra TTL, cleanup logs và tài nguyên theo pipeline/job ID |
| Hai deploy vẫn tranh chấp | Chưa dùng resource group hoặc job dùng tên resource group khác nhau | Chuẩn hóa resource group theo môi trường |
| Job mới không thay thế job cũ | Pipeline mới không cùng branch/ref hoặc bị workflow rules chặn | Kiểm tra pipeline source, ref và workflow rules |

Quy trình điều tra:

1. Xác định branch/ref và pipeline ID của pipeline cũ và mới.
2. Kiểm tra project setting auto-cancel redundant pipelines.
3. Đọc `workflow:auto_cancel:on_new_commit` trong cấu hình pipeline.
4. Kiểm tra job cũ nào đã bắt đầu và giá trị `interruptible` tại thời điểm tạo pipeline.
5. Xác định chế độ `conservative`, `interruptible` hay `none`.
6. Kiểm tra side effect đã xảy ra trước thời điểm hủy hay chưa.
7. Kiểm tra resource group, cleanup và TTL của tài nguyên bên ngoài.

## 13. Mẫu cấu hình khuyến nghị

Ví dụ sau dùng conservative mode, đặt build/test có thể hủy và bảo vệ deploy. Deploy còn được serialize theo môi trường:

```yaml
workflow:
  auto_cancel:
    on_new_commit: conservative

default:
  interruptible: true

stages:
  - validate
  - package
  - deploy

lint-and-test:
  stage: validate
  script:
    - ./scripts/lint.sh
    - ./scripts/test.sh

package-release:
  stage: package
  script:
    - ./scripts/package.sh
  artifacts:
    paths:
      - dist/
    expire_in: 7 days

deploy-staging:
  stage: deploy
  interruptible: false
  resource_group: staging
  needs:
    - job: package-release
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: staging
  script:
    - ./scripts/assert-deployable-commit.sh "$CI_COMMIT_SHA"
    - ./scripts/deploy-staging.sh dist/
```

Với cấu hình này, các job kế thừa `interruptible: true`, còn deploy staging ghi đè thành `false`. Trong conservative mode, pipeline cũ có thể bị hủy trước khi deploy bắt đầu; sau khi deploy bắt đầu, pipeline được bảo vệ khỏi auto-cancel do commit mới. `resource_group` ngăn nhiều job deploy staging cùng chạy đồng thời.

Trước khi áp dụng, hãy xác minh các job build/test thật sự an toàn khi bị dừng, script deploy có thể chạy lặp lại, và resource group được dùng thống nhất cho mọi pipeline triển khai cùng môi trường.

## 14. Checklist trước khi bật auto-cancel

- Auto-cancel redundant pipelines được bật hoặc cấu hình rõ bằng `workflow:auto_cancel:on_new_commit`.
- Chọn `conservative`, `interruptible` hoặc `none` theo nhu cầu vận hành.
- Build, lint và test có thể thay thế được đánh dấu `interruptible: true`.
- Publish, migration và deploy có side effect được đánh giá riêng; job quan trọng thường là `interruptible: false`.
- Hiểu rằng non-interruptible job chỉ bảo vệ pipeline theo conservative sau khi job bắt đầu.
- Manual job chưa bắt đầu không được coi là ranh giới bảo vệ trong conservative mode.
- Dùng `resource_group` để serialize thao tác với môi trường hoặc tài nguyên dùng chung.
- Không giả định `resource_group` tự loại job lỗi thời hoặc chọn commit mới nhất.
- Script có cleanup an toàn, resource bên ngoài có TTL và thao tác delete có thể lặp lại.
- Không dùng auto-cancel như cơ chế rollback cho package/deployment đã hoàn tất.
- Theo dõi pipeline/job bị hủy để phát hiện cấu hình interruptible quá rộng hoặc quá hẹp.

`interruptible` giúp GitLab phân biệt công việc có thể dừng khi đã lỗi thời với công việc cần được bảo vệ. Khi kết hợp đúng chế độ auto-cancel, ranh giới non-interruptible, `resource_group` và cleanup có thể lặp lại, pipeline vừa tiết kiệm runner vừa tránh ngắt các thao tác phát hành đang có tác động đến hệ thống.
