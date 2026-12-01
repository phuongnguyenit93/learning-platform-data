# Ngăn một pipeline cũ ghi đè phiên bản mới đã được triển khai

Trong CI/CD, nhiều pipeline có thể chạy đồng thời khi nhóm liên tục push commit. Một pipeline cũ có thể build chậm, trong khi pipeline mới hoàn tất nhanh và triển khai trước. Nếu job cũ tiếp tục deploy sau đó, phiên bản đã phát hành mới sẽ bị ghi đè bởi mã nguồn cũ. Đây là một race condition trong quy trình phát hành.

GitLab cung cấp các cơ chế phối hợp để giảm rủi ro này: **Prevent outdated deployment jobs** chặn job triển khai đã lỗi thời, **resource group** tuần tự hóa các deployment cùng môi trường, **process mode** điều khiển thứ tự lấy job trong hàng đợi, và **auto-cancel redundant pipelines** dừng các công việc cũ còn có thể hủy. Pipeline cũng cần triển khai artifact bất biến theo commit và có bước kiểm tra phiên bản ngay trước khi cập nhật môi trường.

Bài học thuộc chương **Phát hành và quay lui** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ phân tích tình huống pipeline cũ ghi đè phiên bản mới, cấu hình các cơ chế bảo vệ theo thứ tự phù hợp, chọn process mode, phân biệt hủy pipeline với chặn deployment cũ, thiết kế rollback có chủ đích và chẩn đoán job bị đánh dấu outdated hoặc chờ resource.

## 1. Vì sao pipeline cũ có thể ghi đè phiên bản mới?

Mỗi lần push commit, GitLab có thể tạo một pipeline mới. Các pipeline khác nhau chạy độc lập và các job trong cùng stage có thể chạy song song. Thời gian build, kiểm thử và chờ runner không nhất thiết tỷ lệ với thứ tự commit.

Giả sử có hai commit trên nhánh mặc định:

- Commit `A` được push trước và tạo Pipeline A.
- Commit `B` mới hơn được push sau và tạo Pipeline B.
- Pipeline A build image trong 12 phút.
- Pipeline B build image trong 3 phút.

Nếu không kiểm soát, Pipeline B có thể deploy trước. Sau đó Pipeline A hoàn tất build và deploy image cũ lên cùng môi trường. Kết quả cuối cùng là production chạy phiên bản A dù commit B mới hơn.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant PA as Pipeline A (commit cũ)
    participant PB as Pipeline B (commit mới)
    participant Prod as Production

    Dev->>PA: Push commit A
    Dev->>PB: Push commit B
    PA->>PA: Build lâu
    PB->>PB: Build nhanh
    PB->>Prod: Deploy commit B
    PA->>Prod: Deploy commit A
    Note over Prod: Phiên bản cũ ghi đè phiên bản mới
```

Vấn đề không nằm ở việc build song song. Build và test song song thường giúp rút ngắn feedback. Rủi ro xuất hiện khi nhiều deployment job cùng có thể thay đổi một môi trường mà không có quy tắc về thứ tự hoặc độ mới.

Mục tiêu của thiết kế an toàn là:

1. Chỉ một deployment job được thao tác trên cùng tài nguyên tại một thời điểm.
2. Một job cũ không được bắt đầu sau khi một deployment mới hơn đã được ghi nhận.
3. Pipeline dư thừa được hủy khi có commit mới nếu các job đó có thể hủy an toàn.
4. Job deploy luôn sử dụng đúng artifact/image gắn với commit của pipeline.
5. Rollback là một hành động có chủ đích, có lịch sử và có thể kiểm tra.

## 2. Phân biệt các cơ chế bảo vệ

Không có một keyword duy nhất giải quyết mọi trường hợp. Các cơ chế của GitLab có vai trò khác nhau:

| Cơ chế | Chức năng | Giới hạn |
|---|---|---|
| Prevent outdated deployment jobs | Chặn deployment job cũ khi một deployment job mới hơn đã bắt đầu | Không tự tuần tự hóa các job đang chạy đồng thời |
| `resource_group` | Giữ khóa để chỉ một job dùng tài nguyên triển khai tại một thời điểm | Mặc định không bảo đảm job mới chạy trước job cũ |
| Resource group process mode | Chọn thứ tự lấy job từ hàng đợi | `newest_first` và `newest_ready_first` yêu cầu job idempotent |
| `workflow:auto_cancel:on_new_commit` | Hủy pipeline cũ khi có pipeline mới trên cùng ref | Chỉ hủy được những job/pipeline còn đủ điều kiện hủy |
| `interruptible` | Cho biết job có thể bị hủy khi pipeline trở nên dư thừa | Deployment đang chạy thường không nên bị hủy giữa chừng |
| Kiểm tra freshness trong script/deploy platform | Xác minh phiên bản được phép cập nhật môi trường | Cần triển khai logic tại hệ thống đích hoặc script deploy |

Có thể phối hợp các cơ chế theo cách sau:

- Dùng `interruptible: true` cho build và test có thể chạy lại.
- Dùng `interruptible: false` cho deployment để tránh hủy giữa lúc cập nhật môi trường.
- Dùng `resource_group` để tuần tự hóa các deployment cùng môi trường.
- Bật Prevent outdated deployment jobs để job cũ không chạy sau job mới.
- Chọn `newest_ready_first` nếu muốn ưu tiên job deploy mới nhất trong số các job đã sẵn sàng.
- Dùng artifact/image bất biến và kiểm tra phiên bản ở hệ thống triển khai để tăng độ an toàn.

## 3. Bật Prevent outdated deployment jobs

Đây là cơ chế trực tiếp nhất để ngăn một deployment job cũ ghi đè deployment mới. Khi một deployment job mới hơn đã bắt đầu, GitLab có thể từ chối chạy deployment job cũ hơn.

Cấu hình được bật trong project:

1. Mở project trên GitLab.
2. Chọn **Settings → CI/CD**.
3. Mở mục **General pipelines**.
4. Bật **Prevent outdated deployment jobs**.
5. Kiểm tra tùy chọn **Allow job retries for rollback deployments** theo chính sách rollback của project.
6. Chọn **Save changes**.

Khi một deployment job cũ bị chặn, GitLab đánh dấu job là `failed outdated deployment job`. Trong trang job, thông báo có thể hiển thị:

```text
The deployment job is older than the latest deployment, and therefore failed.
```

Nếu job cũ là manual deployment, nút **Run** có thể bị vô hiệu hóa cùng thông báo rằng job đã cũ và không thể chạy.

### GitLab xác định job cũ như thế nào?

Một chi tiết quan trọng: tuổi của deployment job được xác định theo **thời điểm job bắt đầu**, không chỉ theo commit SHA hoặc thứ tự commit.

Điều này có thể gây bất ngờ với manual deployment:

- Pipeline A được tạo từ commit cũ.
- Pipeline B được tạo sau đó từ commit mới hơn.
- Cả hai đều có deployment job manual.
- Người dùng bấm chạy job của Pipeline A sau khi Pipeline B đã được tạo.
- Job A có thể trở thành deployment job mới hơn theo thời điểm bắt đầu; job B có thể bị đánh dấu outdated dù commit B mới hơn.

Vì vậy, không nên dùng manual job cũ như một cách phát hành lại phiên bản tùy ý. Khi cần rollback, hãy tạo một pipeline mới rõ ràng từ commit ổn định trước đó theo quy trình rollback. Người vận hành cần kiểm tra commit, artifact và deployment history trước khi bấm Run.

### Trường hợp tính năng này không thay thế resource group

Prevent outdated deployment jobs bảo vệ thứ tự và độ mới của deployment, nhưng không phải khóa độc quyền cho hệ thống đích. Nếu hai deployment job bắt đầu gần như cùng lúc, chúng vẫn có thể tác động đồng thời nếu không có cơ chế tuần tự hóa.

Hãy kết hợp với `resource_group` để tránh hai script triển khai cùng ghi vào production tại một thời điểm.

## 4. Dùng resource_group để tuần tự hóa deployment

GitLab mặc định cho phép các pipeline chạy đồng thời. Nếu hai pipeline cùng deploy production, hai script có thể thay đổi hạ tầng hoặc ứng dụng cùng lúc. `resource_group` tạo một khóa tài nguyên để các job dùng chung khóa phải chờ nhau.

Ví dụ:

```yaml
deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh
  environment:
    name: production
  resource_group: production
```

Mọi job sử dụng `resource_group: production` trong project sẽ dùng cùng một nhóm tài nguyên. Khi một job đang giữ khóa, job khác chờ trạng thái **Waiting for resource** cho tới khi khóa được giải phóng.

Điều này giúp:

- Tránh hai deployment job chạy song song lên cùng môi trường.
- Cho phép build và test tiếp tục chạy đồng thời.
- Giảm nguy cơ hai script thay đổi cùng một deployment target.
- Dễ dàng phân tách khóa theo môi trường, ví dụ `staging`, `production` hoặc `production-eu`.

### resource_group không tự bảo đảm phiên bản mới nhất

Process mode mặc định là `unordered`. GitLab chọn job sẵn sàng theo thứ tự không được bảo đảm. Ví dụ:

1. Pipeline A có job deploy cũ.
2. Pipeline B có job deploy mới.
3. Cả hai cùng chờ khóa `production`.
4. B có thể được chọn trước A.
5. Sau khi B hoàn tất, A vẫn có thể được chọn nếu không có cơ chế ngăn job cũ.

Như vậy, `resource_group` bảo đảm không triển khai đồng thời; nó không tự loại bỏ deployment cũ. Để bảo đảm phiên bản cuối cùng là phiên bản mong muốn, hãy kết hợp với Prevent outdated deployment jobs và chọn process mode phù hợp.

## 5. Chọn resource group process mode

GitLab hỗ trợ bốn process mode cho resource group:

| Process mode | Cách chọn job | Khi phù hợp |
|---|---|---|
| `unordered` | Chạy job sẵn sàng; không bảo đảm thứ tự | Không quan trọng phiên bản nào chạy trước |
| `oldest_first` | Ưu tiên pipeline ID nhỏ hơn trước | Cần xử lý lần lượt theo thứ tự pipeline |
| `newest_first` | Ưu tiên pipeline ID lớn hơn trước | Muốn ưu tiên pipeline mới; job phải idempotent |
| `newest_ready_first` | Ưu tiên job mới nhất trong số các job đang chờ resource | Muốn ưu tiên bản mới đã sẵn sàng mà không phải chờ pipeline mới còn đang build; job phải idempotent |

`newest_first` chọn theo pipeline ID giảm dần trong hàng đợi; `newest_ready_first` cũng ưu tiên pipeline ID lớn hơn nhưng chỉ xét các job đã sẵn sàng và đang chờ resource. Hai mode này hữu ích khi các deployment job có thể được thực hiện lặp lại mà không tạo tác dụng phụ ngoài ý muốn. Job idempotent có nghĩa là chạy lại cùng một phiên bản nhiều lần vẫn đưa hệ thống về cùng trạng thái đích.

Ví dụ, triển khai image theo tag commit SHA hoặc chạy lệnh khai báo trạng thái mong muốn thường dễ làm idempotent hơn các script chỉ thực hiện thao tác cộng dồn như tạo thêm bản ghi, tăng số lượng hoặc áp dụng migration không thể chạy lặp.

### Thay đổi process mode qua API

Process mode được cập nhật qua Resource Groups API, không khai báo trực tiếp trong `.gitlab-ci.yml`.

Ví dụ chọn `newest_ready_first` cho resource group `production`:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --data "process_mode=newest_ready_first" \
  --url "https://gitlab.example.com/api/v4/projects/PROJECT_ID/resource_groups/production"
```

Các giá trị hợp lệ là:

- `unordered`
- `oldest_first`
- `newest_first`
- `newest_ready_first`

Trong ví dụ, `PROJECT_ID` là ID hoặc đường dẫn project được API chấp nhận. Token phải có quyền cập nhật resource group và được truyền qua biến môi trường an toàn.

### Nên chọn mode nào?

- Nếu hệ thống cần triển khai mọi phiên bản theo thứ tự, dùng `oldest_first`.
- Nếu chỉ cần triển khai trạng thái mới nhất và deployment idempotent, cân nhắc `newest_ready_first`.
- Nếu muốn chọn job mới nhất trong toàn bộ hàng đợi, có thể dùng `newest_first`, nhưng cần đánh giá độ trễ của pipeline mới và bảo đảm idempotence.
- Nếu thứ tự không quan trọng, giữ `unordered` và bật Prevent outdated deployment jobs để loại job cũ.

Trong continuous deployment, `newest_ready_first` thường là lựa chọn phù hợp khi build/test của các pipeline có thời lượng khác nhau. Nó ưu tiên job mới nhất đã sẵn sàng, tránh để một pipeline mới chưa hoàn tất build làm chậm một deployment đã đủ điều kiện.

## 6. Hủy pipeline dư thừa bằng workflow:auto_cancel

Nếu có commit mới trên cùng branch, các pipeline cũ có thể không còn cần chạy hết. GitLab hỗ trợ Auto-cancel redundant pipelines. Có thể cấu hình trong `.gitlab-ci.yml`:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh
  interruptible: true

build_image:
  stage: package
  script:
    - ./scripts/build-and-push.sh "$CI_COMMIT_SHA"
  interruptible: true

deploy_production:
  stage: deploy
  script:
    - ./scripts/deploy.sh "$CI_COMMIT_SHA"
  environment:
    name: production
  resource_group: production
  interruptible: false
```

Các chế độ của `workflow:auto_cancel:on_new_commit`:

| Giá trị | Hành vi |
|---|---|
| `conservative` | Hủy pipeline nếu chưa có job `interruptible: false` nào bắt đầu; đây là hành vi mặc định |
| `interruptible` | Chỉ hủy các job có `interruptible: true` |
| `none` | Không tự động hủy job khi có commit mới |

Với `on_new_commit: interruptible`, build và test của pipeline cũ có thể bị hủy khi pipeline mới xuất hiện, còn deployment được khai báo `interruptible: false` tiếp tục hoàn tất nếu đã bắt đầu.

Không nên đặt `interruptible: true` cho deployment job đang thay đổi môi trường. Nếu job bị hủy giữa lúc cập nhật, hệ thống có thể ở trạng thái dở dang. Hãy thiết kế script deploy có bước kiểm tra, retry và khôi phục phù hợp; chỉ đánh dấu job interruptible khi có thể dừng an toàn ở mọi thời điểm.

### Auto-cancel không thay thế outdated deployment protection

Một pipeline cũ có thể đã đi qua các job không interruptible, hoặc deployment job đã bắt đầu và không thể hủy. Khi đó auto-cancel không bảo đảm loại bỏ được job cũ. Prevent outdated deployment jobs và resource group vẫn cần thiết để bảo vệ bước deploy.

Ngoài ra, `interruptible` chỉ có tác dụng khi tính năng auto-cancel được bật. Rerun cùng commit không phải trường hợp thay thế pipeline do commit mới; keyword này không tự hủy job chỉ vì người dùng tạo pipeline mới cho cùng SHA.

## 7. Kết hợp các cơ chế trong một pipeline

Một pipeline triển khai production có thể được tổ chức theo hướng:

1. Pipeline mới xuất hiện thì hủy các bước build/test cũ còn có thể hủy.
2. Build tạo artifact hoặc container image gắn với commit SHA.
3. Deployment job chỉ dùng artifact/image của chính pipeline đó.
4. Job deploy không bị hủy giữa chừng.
5. `resource_group` giữ khóa production trong suốt quá trình deploy.
6. Prevent outdated deployment jobs chặn job cũ khi một deployment mới hơn đã bắt đầu.
7. Process mode ưu tiên job mới nhất đã sẵn sàng nếu deployment idempotent.

Ví dụ:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS'
      when: never
    - if: '$CI_COMMIT_BRANCH'

stages:
  - test
  - package
  - deploy

unit_tests:
  stage: test
  image: alpine:3.21
  script:
    - ./scripts/test.sh
  interruptible: true

build_image:
  stage: package
  image: docker:27.5.1-cli
  script:
    - docker build --tag "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  interruptible: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.21
  needs:
    - build_image
  resource_group: production
  interruptible: false
  environment:
    name: production
    url: https://app.example.com
  script:
    - ./scripts/deploy-image.sh "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH && $CI_COMMIT_REF_PROTECTED == "true"'
```

Ví dụ này minh họa cấu trúc. Runner cần có công cụ và credentials phù hợp để build/push image; job deploy cần truy cập artifact/image của commit đã build.

Điểm quan trọng là deploy không dùng tag di động như `latest` làm định danh duy nhất. Nếu Pipeline A và Pipeline B cùng push `latest`, job deploy của A có thể lấy nội dung B hoặc ngược lại tùy thời điểm. Dùng tag riêng theo commit SHA và không tái sử dụng tag đó; nếu registry hỗ trợ, bật immutable tags hoặc triển khai theo image digest để bảo đảm nội dung không bị thay thế.

Cần bật **Prevent outdated deployment jobs** trong Settings → CI/CD → General pipelines. `resource_group` và `workflow:auto_cancel` trong YAML không tự bật tùy chọn project này.

## 8. Kiểm tra độ mới ngay tại hệ thống triển khai

Các cơ chế GitLab bảo vệ hàng đợi job và deployment history. Với hệ thống production quan trọng, nên bổ sung một kiểm tra ở phía deploy platform để tránh một client cũ ghi đè trạng thái mới.

Một cách thiết kế là lưu phiên bản đang triển khai cùng một thứ tự phát hành đơn điệu, ví dụ deployment sequence hoặc commit ancestry đã được xác minh. Script deploy kiểm tra phiên bản dự định triển khai trước khi thay đổi trạng thái:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ]; then
  echo "Usage: deploy-image.sh IMAGE_REF" >&2
  exit 2
fi

TARGET_ENV="production"
IMAGE_REF="$1"
RELEASE_SHA="$CI_COMMIT_SHA"

CURRENT_SHA="$(./ops/get-deployed-sha "$TARGET_ENV")"

if ./ops/is-stale-release "$RELEASE_SHA" "$CURRENT_SHA"; then
  echo "Refusing stale deployment: $RELEASE_SHA"
  exit 1
fi

./ops/deploy-immutable-image "$TARGET_ENV" "$IMAGE_REF"
./ops/record-deployed-sha "$TARGET_ENV" "$RELEASE_SHA"
```

Đây là ví dụ minh họa; các lệnh `ops/*` là giao diện giả định của hệ thống triển khai. Một triển khai thực tế cần:

- Xác định cách so sánh phiên bản hợp lệ: commit ancestry, release sequence hoặc revision từ hệ thống phát hành.
- Đọc và cập nhật trạng thái theo thao tác atomic/compare-and-swap để tránh hai job cùng vượt qua kiểm tra đồng thời.
- Ghi nhận image digest hoặc artifact ID thực sự đã triển khai.
- Cho phép rollback có chủ đích bằng một quyền hoặc workflow riêng, không bỏ qua kiểm tra freshness một cách tùy tiện.
- Ghi log lý do từ chối để người vận hành phân biệt stale deployment với lỗi deploy thông thường.

Không nên chỉ so sánh chuỗi SHA theo thứ tự từ điển; SHA không biểu diễn thứ tự thời gian. Nếu dùng commit ancestry, cần xử lý merge commit và nhánh phát hành theo quy tắc của repository. Nếu có nhiều nhánh cùng triển khai một môi trường, cần một release sequence hoặc cơ chế khóa chung tại hệ thống đích.

## 9. Rollback đúng cách khi deployment mới có lỗi

Prevent outdated deployment jobs có thể chặn deployment cũ, nhưng rollback là nhu cầu hợp lệ. Khi phiên bản mới gây lỗi, nhóm có thể cần đưa production về một commit ổn định trước đó.

Không nên xử lý rollback bằng cách chạy lại tùy tiện một job cũ. Hãy tạo một pipeline mới trên commit ổn định cần quay lại:

1. Xác định deployment đang chạy và commit/image digest của phiên bản đó.
2. Chọn commit ổn định trước đó đã được kiểm thử.
3. Tạo pipeline mới trên commit đó.
4. Chạy test và các bước tạo artifact cần thiết.
5. Chạy deployment job rollback tới production theo quy trình phê duyệt.
6. Kiểm tra health check và xác nhận deployment history ghi nhận một deployment mới trỏ tới commit cũ.
7. Ghi lại lý do rollback và liên kết incident/change record.

GitLab ghi nhận rollback như một deployment mới với job ID riêng, trỏ tới commit được quay lui. Job script phải thực hiện thao tác deploy; GitLab không tự tái tạo mọi artifact từ các job trước đó. Nếu pipeline có bước tạo plan, package hoặc migration artifact, cần chạy lại các bước cần thiết trước deployment.

Trong Settings → CI/CD → General pipelines có tùy chọn **Allow job retries for rollback deployments**. Tùy chọn này mặc định cho phép job retry phục vụ rollback. Với project nhạy cảm, có thể bỏ chọn để hạn chế retry các deployment rollback. Dù dùng tùy chọn nào, quy trình rollback có chủ đích vẫn nên tạo pipeline mới từ commit trước đó thay vì phụ thuộc vào retry một job cũ.

### Không nhầm retry với rollback

| Thao tác | Mục đích | Khi dùng |
|---|---|---|
| Retry job | Chạy lại cùng job trong cùng pipeline | Lỗi tạm thời, runner/network gặp sự cố và thao tác an toàn để chạy lại |
| Redeploy | Triển khai lại phiên bản đã chọn cho environment | Cần áp dụng lại cùng release sau khi khắc phục hạ tầng |
| Rollback | Tạo deployment mới trỏ tới phiên bản ổn định trước đó | Phiên bản mới có lỗi và cần quay lại bản cũ |
| New pipeline on previous commit | Tạo quy trình phát hành mới từ source revision trước đó | Cách rõ ràng để kiểm thử, tạo artifact và rollback theo lịch sử |

Nếu rollback cần dữ liệu hoặc schema database tương thích, phải có kế hoạch riêng cho migration. Không phải thay đổi database nào cũng có thể đảo ngược bằng cách chỉ deploy lại image cũ.

## 10. Theo dõi deployment history và xác minh phiên bản

GitLab lưu lịch sử deployment cho từng environment. Sau mỗi lần deploy, người vận hành cần xác minh:

- Environment đang chạy commit SHA nào.
- Image digest hoặc artifact ID nào đã được sử dụng.
- Deployment job thuộc pipeline nào.
- Thời gian bắt đầu và hoàn thành.
- Trạng thái deployment.
- Deployment nào bị đánh dấu `failed outdated deployment job`.
- Có rollback hoặc redeploy nào vừa xảy ra không.

Có thể xem trong **Operate → Environments → production**. Trang environment hiển thị deployment hiện tại và lịch sử các lần phát hành. Khi cần tự động hóa giám sát, có thể dùng Deployments API để truy vấn deployment theo environment, trạng thái và thời gian.

Ví dụ truy vấn deployment production thành công gần đây:

```bash
curl --header "PRIVATE-TOKEN: $GITLAB_TOKEN" \
  --url "https://gitlab.example.com/api/v4/projects/PROJECT_ID/deployments?environment=production&status=success&order_by=finished_at&sort=desc"
```

API trả về deployment records; hệ thống giám sát có thể đối chiếu SHA/deployment ID với release metadata của ứng dụng. Không ghi token thật vào script hoặc log.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Phiên bản cũ ghi đè phiên bản mới | Chưa bật Prevent outdated deployment jobs hoặc không tuần tự hóa deploy | Kiểm tra project setting và `resource_group` |
| Job cũ bị fail ngay với nhãn outdated | GitLab chặn deployment job cũ | Xác minh deployment mới nhất và quyết định có cần rollback không |
| Job deploy chờ `Waiting for resource` | Job khác đang giữ resource group | Mở job đang giữ khóa và kiểm tra upcoming jobs |
| Job mới không được chọn trước | Process mode là `unordered` hoặc `oldest_first` | Kiểm tra process mode qua Resource Groups API |
| Pipeline cũ vẫn chạy build/test | Auto-cancel chưa bật hoặc job không interruptible | Kiểm tra project setting, `workflow:auto_cancel` và job `interruptible` |
| Deployment bị hủy giữa chừng | Job deploy được đánh dấu interruptible hoặc bị hủy thủ công | Đặt `interruptible: false`; kiểm tra cơ chế recovery |
| Job mới hơn lại bị đánh dấu outdated | Deployment job manual cũ được bắt đầu sau job mới | Kiểm tra thời điểm job bắt đầu, không chỉ commit SHA |
| Rollback button bị ẩn hoặc disabled | Prevent outdated deployment jobs đang chặn rollback cũ | Dùng pipeline mới trên commit ổn định trước đó và kiểm tra rollback retry option |
| Pipeline deploy sai image | Dùng tag di động như `latest` thay vì commit SHA/digest | Kiểm tra image reference trong job và registry |
| Child pipeline giữ khóa gây deadlock | Parent/child pipeline cùng cần resource group nhưng parent giữ khóa trong lúc chờ child | Đặt resource group trên trigger job ở parent và cấu hình strategy chờ downstream phù hợp |
| Nhiều project cùng deploy một target | Khóa resource group trong từng project không tạo khóa chung cho toàn bộ project | Dùng project điều phối deployment hoặc lock tại hệ thống đích |

Khi job ở trạng thái `Waiting for resource`, không phải lúc nào cũng là lỗi. Nếu resource đang được một job `running` hoặc `pending` giữ, hàng đợi hoạt động bình thường. Với process mode `oldest_first` hoặc `newest_first`, job có thể ở trạng thái `created` do một job trước đó trong pipeline chưa hoàn tất. Hãy kiểm tra job đang giữ resource, các job chờ và stage upstream trước khi hủy thủ công.

Nếu dùng parent-child pipeline, tránh tình huống parent giữ `resource_group` trong lúc chờ child pipeline nhưng child cũng cần cùng khóa. Đặt khóa tại trigger job của parent và để downstream hoàn tất trước khi giải phóng khóa.

## 12. Bài thực hành: mô phỏng hai pipeline cạnh tranh deployment

Thực hiện trong project thử nghiệm và environment staging. Không mô phỏng bằng cách cố tình triển khai image cũ lên production.

**Bước 1 — Tạo hai phiên bản.**

Tạo commit A và commit B trên nhánh thử nghiệm. Mỗi commit ghi một version marker khác nhau để có thể nhận diện phiên bản đã deploy.

**Bước 2 — Tạo job build có thời lượng khác nhau.**

Cấu hình Pipeline A build chậm hơn Pipeline B. Push hai commit gần nhau để hai pipeline chạy đồng thời.

**Bước 3 — Quan sát khi chưa bật bảo vệ.**

Dùng environment staging và một deploy script giả lập. Quan sát thứ tự hoàn thành build/deploy; ghi nhận trường hợp pipeline mới deploy trước và pipeline cũ hoàn tất sau.

**Bước 4 — Bật Prevent outdated deployment jobs.**

Vào Settings → CI/CD → General pipelines, bật Prevent outdated deployment jobs. Chạy lại tình huống cạnh tranh. Xác nhận job cũ có thể bị đánh dấu `failed outdated deployment job`.

**Bước 5 — Thêm resource_group.**

Đặt `resource_group: staging` cho deployment job. Chạy lại hai pipeline và quan sát job thứ hai chờ resource. Xác nhận hai deployment không chạy đồng thời.

**Bước 6 — Thử process mode.**

Dùng Resource Groups API để thử `oldest_first`, `newest_first` và `newest_ready_first`. Quan sát thứ tự job trong hàng đợi. Chỉ thử mode mới nhất với deploy script idempotent.

**Bước 7 — Thử auto-cancel.**

Bật `workflow:auto_cancel:on_new_commit: interruptible`. Đặt build/test là `interruptible: true`, deploy là `interruptible: false`. Push commit mới khi build cũ đang chạy và quan sát job nào bị hủy.

**Bước 8 — Kiểm tra artifact bất biến.**

Đổi script deploy để dùng image tag theo `$CI_COMMIT_SHA`. Xác nhận Pipeline A chỉ có thể triển khai image A và Pipeline B chỉ triển khai image B.

**Bước 9 — Thử rollback có chủ đích.**

Tạo pipeline mới từ commit A sau khi B đã deploy thành công. Chạy quy trình rollback trên staging, xác nhận deployment history có record mới trỏ tới commit A.

**Bước 10 — Ghi lại chính sách.**

Đề xuất cấu hình project setting, resource group process mode, auto-cancel, interruptible và rollback. Giải thích vì sao từng cơ chế cần có và trường hợp nào cần tắt.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao pipeline cũ có thể hoàn tất sau pipeline mới dù commit cũ được push trước?
2. Prevent outdated deployment jobs khác `resource_group` như thế nào?
3. Vì sao `resource_group` với `unordered` không bảo đảm phiên bản mới nhất deploy cuối cùng?
4. `newest_first` và `newest_ready_first` khác nhau ở cách chọn job nào?
5. Vì sao deployment job thường nên có `interruptible: false`?
6. Prevent outdated deployment jobs xác định tuổi job dựa trên yếu tố nào?
7. Vì sao rollback nên là pipeline mới trên commit ổn định trước đó?
8. Vì sao image tag theo commit SHA an toàn hơn tag `latest`?
9. Khi nào cần thêm freshness check ở hệ thống triển khai?
10. Vì sao nhiều project deploy chung một target cần cơ chế điều phối bổ sung?

## 13. Nguyên tắc thiết kế

Hãy để build và test chạy song song, nhưng tuần tự hóa thao tác thay đổi môi trường. Bật Prevent outdated deployment jobs cho project có continuous deployment; gắn cùng một `resource_group` cho mọi job có thể cập nhật cùng target; chọn process mode theo chính sách phát hành và bảo đảm deployment idempotent nếu ưu tiên phiên bản mới.

Dùng auto-cancel để tiết kiệm runner cho công việc cũ có thể hủy an toàn. Giữ deployment job không interruptible trong lúc cập nhật môi trường. Dùng artifact/image bất biến theo commit SHA hoặc digest, kiểm tra phiên bản trước khi ghi trạng thái và lưu deployment history.

Rollback cần được xem là một release mới có chủ đích. Tạo pipeline mới từ commit ổn định trước đó, tái tạo artifact cần thiết, triển khai và xác minh trạng thái. Không dùng retry tùy tiện để vượt qua cơ chế bảo vệ phiên bản.

## 14. Kết luận

Pipeline cũ có thể ghi đè phiên bản mới nếu các job deploy chạy đồng thời hoặc được lấy từ hàng đợi theo thứ tự không phù hợp. GitLab giúp kiểm soát tình huống này bằng Prevent outdated deployment jobs, `resource_group`, process mode và auto-cancel redundant pipelines.

Các cơ chế này bổ trợ nhau: resource group ngăn triển khai đồng thời, process mode chọn thứ tự job, outdated deployment protection chặn job cũ, auto-cancel dừng công việc dư thừa có thể hủy an toàn. Dùng artifact bất biến và freshness check ở hệ thống đích giúp xác định chính xác phiên bản được phép phát hành. Khi cần quay lui, tạo pipeline mới từ commit ổn định trước đó để rollback có lịch sử rõ ràng và có thể kiểm tra.

## Tài liệu tham khảo

- [GitLab Docs: Deployment safety](https://docs.gitlab.com/ci/environments/deployment_safety/)
- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: Customize pipeline configuration](https://docs.gitlab.com/ci/pipelines/settings/)
- [GitLab Docs: CI/CD YAML syntax reference — workflow:auto_cancel and interruptible](https://docs.gitlab.com/ci/yaml/)
- [GitLab Docs: Deployments and rollback](https://docs.gitlab.com/ci/environments/deployments/)
- [GitLab Docs: Resource Groups API](https://docs.gitlab.com/api/resource_groups/)
- [GitLab Docs: Projects API](https://docs.gitlab.com/api/projects/)

