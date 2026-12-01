# Tránh vòng lặp tự kích hoạt và pipeline trùng

## Mục tiêu

Sau bài này, bạn có thể thiết kế pipeline có trigger và automation mà không tự kích hoạt lặp vô hạn hoặc tạo nhiều pipeline cho cùng một thay đổi. Bạn sẽ biết cách nhận diện nguồn pipeline, giới hạn điều kiện tạo pipeline bằng `workflow:rules`, kiểm soát job gọi API hoặc downstream pipeline, và phân biệt cơ chế chống lặp với cơ chế tuần tự hóa công việc.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Pipeline có thể tạo commit, gọi trigger token, khởi chạy downstream project hoặc gọi API GitLab. Nếu pipeline mới lại chạy cùng automation và lặp hành động đó, một thay đổi nhỏ có thể tạo ra chuỗi pipeline không dừng. Một push cũng có thể đồng thời tạo branch pipeline và merge request pipeline nếu cấu hình không kiểm soát nguồn.

## Hai vấn đề cần phân biệt

**Vòng lặp tự kích hoạt** xảy ra khi pipeline A tạo sự kiện làm pipeline A chạy lại, hoặc hai pipeline gọi qua lại nhau. Ví dụ job cập nhật file version rồi push commit; commit mới tạo pipeline; pipeline lại cập nhật file và push tiếp.

**Pipeline trùng** xảy ra khi cùng một thay đổi tạo nhiều pipeline không cần thiết. Ví dụ một lần push lên branch đang có merge request vừa tạo branch pipeline vừa tạo merge request pipeline, trong khi cả hai chạy cùng bộ kiểm thử.

```mermaid
flowchart TD
    A[Pipeline A] --> B[Job tạo commit hoặc trigger]
    B --> C[Sự kiện push hoặc downstream]
    C --> D[Pipeline A chạy lại]
    D --> B
    E[Một lần push] --> F[Branch pipeline]
    E --> G[Merge request pipeline]
```

Vòng lặp cần được chặn bằng điều kiện nguồn và thiết kế automation có giới hạn. Pipeline trùng cần được xử lý bằng quy tắc chọn một loại pipeline phù hợp với ngữ cảnh. `resource_group` chỉ tuần tự hóa job dùng chung resource; nó không tự ngăn pipeline được tạo.

## Nhận diện nguồn pipeline

GitLab cung cấp biến predefined `CI_PIPELINE_SOURCE` để cho biết pipeline được tạo từ đâu. Một số giá trị thường gặp:

| Giá trị | Nguồn tạo pipeline |
| --- | --- |
| `push` | Push commit hoặc tag lên repository. |
| `merge_request_event` | Sự kiện merge request. |
| `schedule` | Pipeline schedule. |
| `web` | Người dùng chạy pipeline từ giao diện. |
| `api` | Pipeline được tạo qua Pipelines API. |
| `trigger` | Trigger token gọi pipeline trigger API. |
| `pipeline` | Multi-project downstream pipeline. |
| `parent_pipeline` | Child pipeline được tạo từ parent pipeline. |

Giá trị nguồn giúp cấu hình job chỉ chạy trong đúng ngữ cảnh. Ví dụ, job tạo release có thể chỉ chạy từ push lên default branch; job kiểm thử merge request chỉ chạy với `merge_request_event`; job đồng bộ định kỳ chỉ chạy từ `schedule`.

Không suy luận nguồn pipeline chỉ từ tên branch hoặc commit message. Dùng `CI_PIPELINE_SOURCE` để phân biệt sự kiện, sau đó kết hợp với branch, tag, quyền và các điều kiện khác.

## Kiểm soát pipeline ngay từ `workflow:rules`

`workflow:rules` quyết định pipeline có được tạo hay không. Đây là lớp phù hợp để xác định những nguồn pipeline project chấp nhận và loại các trường hợp trùng.

Ví dụ dưới đây ưu tiên merge request pipeline; nếu branch đã có merge request mở thì bỏ branch pipeline do push tạo ra; vẫn cho phép branch push pipeline khi chưa có merge request và schedule:

```yaml
workflow:
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH'
    - if: '$CI_PIPELINE_SOURCE == "schedule"'
    - when: never

stages:
  - test

unit_tests:
  stage: test
  image: node:22-alpine
  script:
    - npm ci
    - npm test
```

Trong ví dụ:

- Merge request pipeline được tạo khi nguồn là `merge_request_event`.
- Branch push pipeline bị bỏ qua nếu `CI_OPEN_MERGE_REQUESTS` cho biết branch đang có merge request mở.
- Branch push pipeline vẫn được tạo khi chưa có merge request.
- Schedule vẫn được phép chạy.
- Các nguồn khác bị từ chối bởi rule cuối.

Đây là chính sách mẫu, không phải cấu hình phù hợp cho mọi project. Nếu project cần pipeline tag, API, trigger token, multi-project hoặc child pipeline, hãy thêm rule rõ ràng cho từng nguồn cần hỗ trợ. Kiểm tra cả pipeline schedule trên branch có merge request mở để bảo đảm điều kiện push không vô tình chặn schedule.

`workflow:rules` kiểm soát việc tạo pipeline. `rules` ở job kiểm soát job nào được đưa vào pipeline đã tạo. Hai lớp phải nhất quán: cho phép nguồn MR ở workflow nhưng mọi required job lại chỉ có rule cho `push` thì MR pipeline có thể không chạy kiểm tra cần thiết.

## Giới hạn job tạo commit hoặc push ngược về repository

Một automation thường cần ghi kết quả về repository, ví dụ cập nhật version, tạo changelog hoặc đồng bộ generated files. Nếu commit do job tạo lại kích hoạt chính pipeline đã chạy job đó, automation có thể lặp.

Trước khi tạo commit, hãy kiểm tra:

- Job chỉ chạy trên branch/ref được phép, thường là default branch hoặc branch automation riêng.
- Chỉ commit khi nội dung thực sự thay đổi; không tạo commit rỗng hoặc cập nhật timestamp không cần thiết.
- Chỉ stage đúng các file automation được phép thay đổi.
- Có quy ước nhận diện commit do bot tạo và chính sách rõ ràng cho pipeline của commit đó.
- Nếu commit cần pipeline tiếp theo, giới hạn job nào được chạy ở pipeline tiếp theo để không lặp lại chính bước tạo commit.

Ví dụ job chỉ cập nhật metadata khi file nguồn thay đổi và chỉ chạy trên default branch:

```yaml
update_generated_metadata:
  stage: prepare
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      changes:
        paths:
          - "specs/**/*"
          - "tools/metadata-generator/**/*"
    - when: never
  script:
    - ./ci/update-metadata.sh
    - git diff --quiet -- generated/metadata.json || ./ci/commit-generated-metadata.sh
```

Điều kiện `changes` giảm số lần job chạy khi không có đầu vào liên quan. Script cần bảo đảm chỉ tạo commit khi file đầu ra khác với repository. Tuy nhiên, nếu commit được tạo lại làm các path `specs/` hoặc `tools/metadata-generator/` thay đổi, job có thể tiếp tục chạy; cần thêm cơ chế nhận diện commit automation hoặc tách luồng tạo và kiểm tra.

## Chọn cách xử lý commit automation

Có một số cách để kiểm soát pipeline sau khi automation push commit. Chọn theo việc commit đó có cần được kiểm thử hay không.

### Cách 1: Cho pipeline commit automation chạy nhưng bỏ qua job tạo commit

Đây thường là cách phù hợp khi commit generated file vẫn cần được lint, test hoặc kiểm tra trong pipeline mới. Có thể dùng một dấu nhận diện ổn định trong commit message và để job tạo commit chỉ chạy khi commit không mang dấu đó:

```yaml
update_generated_metadata:
  stage: prepare
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_MESSAGE !~ /\[automation-generated\]/'
      changes:
        paths:
          - "specs/**/*"
          - "tools/metadata-generator/**/*"
    - when: never
  script:
    - ./ci/update-metadata.sh
    - git diff --quiet -- generated/metadata.json || ./ci/commit-generated-metadata.sh
```

Script tạo commit cần thêm marker `[automation-generated]` vào message. Pipeline do commit đó tạo vẫn chạy các job kiểm tra khác, nhưng job cập nhật metadata không lặp lại. Marker chỉ là tín hiệu định tuyến job; không dùng commit message làm cơ chế xác thực quyền.

### Cách 2: Dùng skip CI cho commit không cần pipeline

GitLab hỗ trợ chỉ thị `[skip ci]` hoặc `[ci skip]` trong commit message để bỏ qua pipeline của commit đó. Push option `ci.skip` cũng có thể bỏ qua branch pipeline do push tạo ra.

Ví dụ commit message:

```text
chore: update generated metadata [skip ci]
```

Cách này phù hợp khi commit chỉ chứa đầu ra đã được xác minh bởi pipeline hiện tại và không cần một pipeline mới. Nhưng nó cũng bỏ qua các kiểm tra trên commit mới. Ngoài ra, push option `ci.skip` bỏ qua branch pipeline, không bỏ qua merge request pipeline. Vì vậy, skip CI không phải cách thay thế cho `workflow:rules` hoặc thiết kế chống lặp.

Không dùng `[skip ci]` để che lỗi hoặc né required checks. Nếu commit có mã nguồn, dependency, script hoặc cấu hình có thể ảnh hưởng build/deploy, hãy để pipeline kiểm tra commit đó.

### Cách 3: Dùng `CI_JOB_TOKEN` khi push được hỗ trợ

GitLab có tùy chọn cho phép job token push vào repository trong các phiên bản hỗ trợ. Khi push được xác thực bằng `CI_JOB_TOKEN` theo cơ chế này, GitLab không tạo pipeline mới cho lần push đó. Tính năng và quyền sử dụng phụ thuộc phiên bản, project setting và quyền job token; hãy xác nhận trên instance đang dùng.

Không mặc định rằng mọi loại token đều có hành vi giống nhau. Push bằng personal access token, project access token hoặc deploy credential có thể tạo pipeline như một push thông thường. Hãy kiểm tra loại token, setting và pipeline source thực tế trước khi chọn giải pháp.

Job token có phạm vi và thời hạn ngắn hơn token dài hạn, nhưng vẫn cần giới hạn quyền và bảo vệ log. Nếu push không tạo pipeline mới theo cơ chế này, pipeline hiện tại vẫn phải kiểm tra nội dung trước khi commit; commit mới không tự được kiểm tra bởi một pipeline thứ hai.

## Tránh vòng lặp giữa các project hoặc trigger API

Vòng lặp cũng có thể xảy ra giữa nhiều project:

1. Pipeline project A trigger project B.
2. Pipeline project B trigger project A.
3. Mỗi lần chạy lại tiếp tục gọi project còn lại.

Giải pháp là xác định rõ chiều phụ thuộc và chỉ cho phép trigger theo chiều đó. Ví dụ project ứng dụng gọi project triển khai, nhưng project triển khai không gọi ngược project ứng dụng trong cùng luồng.

Với multi-project pipeline, có thể khai báo trigger job và giới hạn nguồn:

```yaml
trigger_deployment_project:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  trigger:
    project: platform/deployment
    branch: main
```

Downstream multi-project pipeline được tạo với nguồn `pipeline`. Trong project downstream, hãy định nghĩa rõ những job nào được phép chạy cho nguồn đó. Không để downstream trigger lại project upstream một cách vô điều kiện.

Nếu dùng trigger token qua API, giữ token trong CI/CD variable hoặc secret manager, chỉ cho job cần thiết sử dụng và không in token ra log. Giới hạn project/ref đích bằng allowlist; không nhận project path hoặc ref tùy ý từ dữ liệu bên ngoài.

Ví dụ gọi trigger API bằng token lưu trong biến `DOWNSTREAM_TRIGGER_TOKEN`:

```sh
curl --fail --request POST \
  --form "token=${DOWNSTREAM_TRIGGER_TOKEN}" \
  --form "ref=main" \
  --form "variables[UPSTREAM_PROJECT]=${CI_PROJECT_PATH}" \
  --form "variables[UPSTREAM_SHA]=${CI_COMMIT_SHA}" \
  "${CI_API_V4_URL}/projects/${DOWNSTREAM_PROJECT_ID}/trigger/pipeline"
```

`DOWNSTREAM_PROJECT_ID` nên là giá trị cấu hình được quản lý, không phải project ID tùy ý từ người dùng. Nếu dùng biến do caller cung cấp, kiểm tra nó với allowlist trước khi gọi API. Các biến `UPSTREAM_PROJECT` và `UPSTREAM_SHA` giúp downstream truy vết nguồn, nhưng không tự xác thực quyền hoặc tính toàn vẹn của sản phẩm.

## Phân biệt child pipeline và multi-project pipeline

GitLab dùng các nguồn khác nhau cho hai loại pipeline:

| Kiểu | Nguồn ở pipeline được tạo | Mục đích |
| --- | --- | --- |
| Child pipeline | `parent_pipeline` | Chia nhỏ cấu hình hoặc workload trong cùng project và pipeline cha. |
| Multi-project pipeline | `pipeline` | Điều phối pipeline ở project khác. |
| Trigger token API | `trigger` | Một hệ thống hoặc script gọi trigger endpoint bằng trigger token. |
| Pipelines API | `api` | Tạo pipeline qua API với quyền truy cập API phù hợp. |

Khi viết `workflow:rules` ở project downstream hoặc child config, hãy xét đúng `CI_PIPELINE_SOURCE`. Rule chỉ cho `push` có thể khiến downstream pipeline được tạo nhưng không có job phù hợp.

Ví dụ một job downstream chỉ chạy khi được gọi từ project khác:

```yaml
deploy_from_upstream:
  stage: deploy
  rules:
    - if: '$CI_PIPELINE_SOURCE == "pipeline"'
    - when: never
  script:
    - ./ci/deploy.sh
```

Nếu project cũng cần chạy deploy thủ công hoặc theo schedule, hãy bổ sung nguồn tương ứng và điều kiện quyền rõ ràng. Không mở mọi nguồn chỉ để khắc phục job bị skipped.

## Chống gọi lặp khi retry hoặc nhiều event đến gần nhau

Job có thể được retry thủ công, pipeline có thể chạy lại và webhook/API có thể gửi cùng một yêu cầu nhiều lần. Nếu mỗi lần đều tạo downstream pipeline hoặc thực hiện deploy, hệ thống có thể tạo tác động trùng.

Thiết kế thao tác theo hướng idempotent:

- Xác định một khóa nghiệp vụ từ project, commit SHA, môi trường và loại thao tác.
- Trước khi tạo release hoặc deploy, kiểm tra trạng thái hiện tại để biết thao tác đó đã hoàn tất chưa.
- Dùng version hoặc release ID bất biến để tránh publish cùng một version với nội dung khác.
- Dùng lock hoặc cơ chế tuần tự hóa cho thao tác trên cùng môi trường.
- Ghi lại nguồn yêu cầu và ID pipeline upstream để truy vết.
- Khi API đích hỗ trợ idempotency key, dùng cùng một key cho các lần retry của cùng yêu cầu.

Không giả định GitLab tự loại bỏ mọi request trigger trùng nhau. Nếu cùng một API request được gửi hai lần, có thể có hai pipeline riêng. Việc kiểm tra trùng phải nằm trong thiết kế orchestration hoặc hệ thống đích.

## Dùng `resource_group` đúng mục đích

`resource_group` bảo đảm các job dùng cùng tên resource không chạy đồng thời. Nó phù hợp để tránh hai job cùng deploy vào production hoặc cùng cập nhật một tài nguyên dùng chung:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

Nếu hai pipeline cùng có job này, GitLab xếp các job theo cơ chế resource group để tránh chạy đồng thời. Tuy nhiên, cả hai pipeline vẫn tồn tại; sau khi job trước hoàn tất, job tiếp theo có thể tiếp tục. `resource_group` không deduplicate pipeline và không ngăn job trigger tạo pipeline mới.

Để tránh chạy deployment cũ sau deployment mới, cần kết hợp kiểm tra revision/version trước khi deploy, chính sách cancel hoặc kiểm tra trạng thái phát hành. Tuần tự hóa chỉ giải quyết cạnh tranh đồng thời.

## Giảm pipeline trùng do push và merge request

Một branch có merge request mở có thể tạo cả branch pipeline và merge request pipeline nếu cấu hình cho phép cả hai. Khi cả hai chạy cùng bộ kiểm thử, runner bị dùng hai lần và trạng thái dễ gây nhầm lẫn.

Pattern `workflow:rules` ở phần trước chọn MR pipeline khi merge request mở và bỏ branch pipeline do push cho branch đó. Khi áp dụng, kiểm tra:

- Job kiểm thử bắt buộc có rule cho `merge_request_event`.
- Pipeline schedule vẫn được cho phép nếu project cần.
- Tag pipeline, API, trigger và multi-project pipeline được thêm riêng khi cần.
- Không có job rules cũ làm một pipeline source được tạo nhưng thiếu required jobs.
- Merge check sử dụng đúng pipeline gắn với merge request.

Đừng cố giải quyết pipeline trùng bằng cách bỏ bớt job bắt buộc hoặc đặt `allow_failure: true`. Hãy chọn một loại pipeline làm nguồn kiểm tra chính và bảo đảm nó bao phủ đầy đủ required checks.

## Auto-cancel không phải cơ chế chống vòng lặp

GitLab có thể tự hủy pipeline cũ khi pipeline mới hơn được tạo trên cùng ref, tùy cấu hình project. Điều này giúp giảm tải khi developer push liên tục, nhưng không ngăn pipeline tạo commit, gọi API hoặc trigger downstream lặp lại.

Job an toàn khi bị dừng giữa chừng có thể khai báo `interruptible: true`. Tránh bật cho job có side effect không thể dừng an toàn như deploy, publish hoặc migration nếu chưa có cơ chế khôi phục.

Auto-cancel giảm công việc dư thừa sau khi pipeline mới xuất hiện; nó không ngăn pipeline mới được tạo và không bảo đảm một chuỗi trigger sẽ kết thúc.

## Chẩn đoán pipeline lặp hoặc trùng

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Mỗi pipeline tạo thêm một pipeline mới | Job push commit hoặc gọi API lại chạy trong pipeline vừa được tạo. | Kiểm tra job trigger, `CI_PIPELINE_SOURCE`, commit marker và điều kiện branch/path. |
| Hai project trigger qua lại | Cả upstream và downstream đều có trigger job vô điều kiện. | Xác định một chiều điều phối, giới hạn nguồn và ref đích. |
| Một lần push tạo hai pipeline | Branch pipeline và MR pipeline cùng được cho phép. | Dùng `workflow:rules` để chọn MR pipeline khi MR mở. |
| Pipeline schedule không chạy | Rule chỉ cho phép `push` hoặc rule chống trùng vô tình chặn schedule. | Thêm rule rõ ràng cho `schedule` và kiểm tra lịch chạy. |
| Downstream pipeline được tạo nhưng không có job | `workflow:rules` hoặc job `rules` không cho phép nguồn `pipeline`, `trigger` hoặc `parent_pipeline`. | Xác định loại downstream và thêm đúng source condition. |
| Retry tạo deploy hoặc publish trùng | Thao tác có side effect nhưng không idempotent. | Dùng release ID bất biến, kiểm tra trạng thái và khóa tài nguyên. |
| `resource_group` vẫn có nhiều pipeline | Resource group chỉ tuần tự hóa job. | Thêm điều kiện tạo pipeline/deduplication ở tầng orchestration. |
| Commit bot không được kiểm thử | Dùng `[skip ci]` hoặc push option skip pipeline. | Bỏ skip nếu commit cần validation; dùng marker để chỉ bỏ job tạo commit. |

Khi điều tra, đối chiếu pipeline ID, parent/upstream pipeline ID, project, ref, commit SHA, `CI_PIPELINE_SOURCE` và job đã gọi API hoặc push. Chuỗi thời gian này giúp tìm ra sự kiện nào tạo pipeline tiếp theo.

## Bài thực hành

1. Tạo branch có merge request mở; cấu hình workflow để chỉ chạy MR pipeline cho branch đó và xác nhận không có branch push pipeline trùng.
2. Thêm schedule rule và xác nhận lịch vẫn tạo pipeline theo yêu cầu.
3. Tạo job cập nhật một file generated; chạy job hai lần và xác nhận lần thứ hai không tạo commit nếu nội dung không đổi.
4. Thêm commit marker cho automation; bảo đảm pipeline của commit bot vẫn chạy test nhưng không chạy lại job tạo commit.
5. Tạo một downstream project trigger; giới hạn trigger ở default branch và xác nhận downstream không gọi ngược upstream.
6. Thử gửi cùng một yêu cầu trigger hai lần; quan sát hai pipeline và thiết kế kiểm tra idempotency ở thao tác downstream.
7. Thêm `resource_group` cho job deploy thử nghiệm; xác nhận hai deployment không chạy đồng thời nhưng cả hai job vẫn có thể được xếp hàng.
8. So sánh hành vi khi dùng `[skip ci]` với cách chỉ bỏ job automation; xác định trường hợp nào vẫn cần pipeline validation.

Khi hoàn thành, bạn có thể kiểm soát nguồn tạo pipeline, giới hạn job trigger và thiết kế automation có thể chạy lặp an toàn. Kết hợp `workflow:rules`, điều kiện job, idempotency và quyền truy cập rõ ràng sẽ giúp pipeline không tự kích hoạt vô hạn và giảm các lần chạy trùng không cần thiết.
