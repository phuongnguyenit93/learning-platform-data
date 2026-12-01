# Ngăn nhiều pipeline triển khai cạnh tranh vào cùng môi trường

Trong module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**, người học thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Một project có thể có nhiều pipeline chạy đồng thời: developer push nhiều commit, nhiều merge request được merge gần nhau, hoặc scheduled pipeline cùng kích hoạt deploy. Nếu các job này cùng cập nhật một môi trường như staging hay production, chúng có thể ghi đè trạng thái của nhau.

Ví dụ, pipeline của commit A bắt đầu deploy production nhưng mất nhiều thời gian. Pipeline của commit B được tạo sau và deploy nhanh hơn. Nếu A hoàn tất sau B, phiên bản cũ A có thể ghi đè phiên bản mới B. Những lần triển khai đồng thời còn có thể xung đột khi chạy migration, cập nhật service, thay đổi cấu hình hoặc dọn tài nguyên.

Bài học này giải thích cách GitLab resource groups khóa một môi trường trong lúc job triển khai, cách chọn thứ tự xử lý hàng đợi và cách tránh deploy phiên bản cũ sau phiên bản mới. Sau bài học, người học có thể:

- Nhận diện race condition khi nhiều pipeline cùng deploy một môi trường.
- Dùng `resource_group` để chỉ cho phép một deployment job chạy tại một thời điểm.
- Chọn resource group key theo môi trường hoặc tài nguyên thực tế.
- Phân biệt resource locking với `environment` tracking và job dependencies.
- Chọn process mode phù hợp với thứ tự triển khai.
- Ngăn pipeline cũ triển khai sau khi phiên bản mới đã được phát hành.
- Giữ khóa trong toàn bộ thao tác downstream khi dùng trigger job.
- Xử lý deployment job bị hủy, manual gate và lỗi trong lúc giữ khóa.

## 1. Vấn đề khi nhiều pipeline triển khai cùng lúc

Một môi trường là tài nguyên dùng chung. Ví dụ, `production` có một cụm ứng dụng, một database và một bộ cấu hình. Nhiều pipeline có thể cùng muốn cập nhật những tài nguyên này.

Nếu không có cơ chế điều phối, có thể xảy ra các tình huống:

- Hai phiên bản ứng dụng được triển khai chồng lấn.
- Migration của phiên bản mới chạy trong khi phiên bản cũ vẫn đang cập nhật schema.
- Job rollback của pipeline cũ ghi đè phiên bản mới.
- Hai job cùng thay đổi ingress, service, config map hoặc biến môi trường.
- Job deploy và job stop của review environment chạy đồng thời.
- Pipeline nightly deploy chạy cùng lúc với pipeline release thủ công.

Đây là race condition: kết quả cuối phụ thuộc vào thứ tự và thời điểm các thao tác cạnh tranh hoàn tất. Thứ tự tạo pipeline không nhất thiết là thứ tự hoàn tất deployment.

Ví dụ một cuộc đua:

```mermaid
sequenceDiagram
    participant A as Pipeline A (commit cũ)
    participant B as Pipeline B (commit mới)
    participant P as Production
    A->>P: Bắt đầu deploy A
    B->>P: Bắt đầu deploy B
    B-->>P: Hoàn tất deploy B
    A-->>P: Hoàn tất deploy A
    Note over P: Production cuối cùng chạy phiên bản A cũ
```

Pipeline xanh riêng lẻ không đảm bảo môi trường có phiên bản mong muốn nếu các lần deploy có thể chồng lấn.

## 2. Resource group là khóa loại trừ lẫn nhau

GitLab cung cấp `resource_group` để tuần tự hóa các job sử dụng cùng một tài nguyên. Các job có cùng resource group key trong cùng project không chạy đồng thời. Nếu một job đang giữ khóa, job khác dùng cùng key phải chờ cho đến khi khóa được giải phóng.

Ví dụ:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy.sh production
```

Khi hai pipeline cùng tạo `deploy_production`, chỉ một job có thể chạy tại một thời điểm với resource group `production`. Job còn lại được xếp hàng và chỉ chạy khi job trước hoàn tất hoặc giải phóng khóa.

`resource_group` là cơ chế khóa ở cấp job. Nó không khóa toàn bộ pipeline và không tự động dừng pipeline khác. Các job không khai báo cùng resource group vẫn có thể chạy song song.

## 3. Phân biệt resource_group với environment

`environment` và `resource_group` giải quyết hai vấn đề khác nhau:

| Cấu hình | Mục đích | Tác động |
| --- | --- | --- |
| `environment` | Ghi nhận môi trường mà job triển khai hoặc dừng. | GitLab theo dõi deployment history, URL, trạng thái và thao tác stop. |
| `resource_group` | Điều phối quyền truy cập đồng thời vào tài nguyên dùng chung. | Chỉ một job cùng key được chạy tại một thời điểm trong project. |
| `needs` | Khai báo quan hệ phụ thuộc giữa các job. | Quyết định khi nào job đủ điều kiện bắt đầu và có tải artifact hay không. |
| `when: manual` | Yêu cầu người dùng kích hoạt job. | Kiểm soát thời điểm bắt đầu job, không tự khóa môi trường. |

Khai báo `environment: name: production` không tự ngăn hai pipeline deploy production cùng lúc. Nếu cần loại trừ lẫn nhau, hãy thêm `resource_group`.

Ngược lại, một resource group không tự tạo deployment record hoặc hiển thị lịch sử môi trường. Với job triển khai thực sự, thường nên khai báo cả hai:

```yaml
deploy_staging:
  stage: deploy
  resource_group: staging
  environment:
    name: staging
  script:
    - ./ci/deploy.sh staging
```

## 4. Chọn resource group key đúng phạm vi

Resource group key đại diện cho tài nguyên không được cập nhật đồng thời. Hãy chọn key theo tài nguyên thực tế, không chỉ theo tên job.

Ví dụ key tĩnh:

```yaml
deploy_staging:
  resource_group: staging
  script:
    - ./ci/deploy.sh staging

deploy_production:
  resource_group: production
  script:
    - ./ci/deploy.sh production
```

Hai job có thể chạy song song vì staging và production là hai tài nguyên riêng. Nếu cả hai cùng dùng `resource_group: deployment`, chúng sẽ chặn lẫn nhau dù deploy vào môi trường khác nhau.

Với nhiều môi trường review, có thể dùng tên động:

```yaml
deploy_review:
  stage: deploy
  environment:
    name: review/$CI_MERGE_REQUEST_IID
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"
```

Mỗi MR có một resource group riêng, nên các review app độc lập có thể được triển khai song song. Nếu tất cả review app cùng dùng một database hoặc cluster namespace dùng chung, chỉ khóa theo MR IID có thể chưa đủ; hãy khóa theo tài nguyên dùng chung hoặc cô lập tài nguyên theo MR.

Có thể dùng biến môi trường của GitLab để tạo key theo môi trường:

```yaml
deploy_environment:
  stage: deploy
  environment:
    name: "$DEPLOY_ENV"
  resource_group: "deploy-$DEPLOY_ENV"
  script:
    - ./ci/deploy.sh "$DEPLOY_ENV"
```

Biến `DEPLOY_ENV` phải được xác định trước khi job chạy và cần có giá trị được kiểm soát. Không dùng input không tin cậy để tạo resource key hoặc tên môi trường tùy ý mà không xác thực.

## 5. Phạm vi của resource group

Resource group được quản lý trong phạm vi một project GitLab. Các job trong cùng project dùng cùng key có thể chia sẻ khóa. Hai project khác nhau dùng cùng chuỗi `production` không tự động khóa lẫn nhau.

Điều này quan trọng khi nhiều repository cùng triển khai vào một cụm Kubernetes hoặc một tài khoản cloud:

- Nếu mọi deployment được điều phối trong một project trung tâm, resource group của project đó có thể tuần tự hóa các job đi qua project trung tâm.
- Nếu mỗi project tự deploy trực tiếp vào cùng một môi trường, resource group cùng tên trong từng project không bảo vệ được tài nguyên dùng chung.
- Với nhiều project, hãy dùng một deployment project chung, hệ thống lock bên ngoài, hoặc cơ chế điều phối ở nền tảng triển khai.

Resource group không phải distributed lock dùng chung toàn GitLab instance. Hãy thiết kế nơi sở hữu khóa sao cho mọi đường triển khai tới cùng tài nguyên đều đi qua cùng một bộ điều phối.

## 6. Thứ tự mặc định của hàng đợi

Khi nhiều job cùng chờ một resource group, GitLab dùng process mode để chọn job tiếp theo. Process mode mặc định là `unordered`, nghĩa là không bảo đảm thứ tự giữa các job đang chờ.

Các chế độ:

| Process mode | Cách chọn job | Khi phù hợp |
| --- | --- | --- |
| `unordered` | Không bảo đảm thứ tự. | Các job độc lập, không yêu cầu thứ tự phát hành. |
| `oldest_first` | Ưu tiên job thuộc pipeline cũ hơn trước. | Cần triển khai theo thứ tự pipeline được tạo. |
| `newest_first` | Ưu tiên job thuộc pipeline mới hơn trước. | Muốn xử lý bản mới trước; cần kiểm soát job cũ còn trong hàng đợi. |
| `newest_ready_first` | Ưu tiên job mới nhất trong số các job đã sẵn sàng chạy. | Muốn ưu tiên bản mới nhưng vẫn tôn trọng dependency của pipeline. |

Process mode chỉ điều khiển thứ tự lấy job từ hàng đợi resource group. Nó không thay thế `needs`, `rules`, kiểm tra tính hợp lệ của release hoặc chính sách hủy pipeline.

## 7. Chọn oldest_first khi cần thứ tự phát hành

`oldest_first` xử lý job theo thứ tự pipeline cũ trước, mới sau. Nếu các pipeline được tạo theo thứ tự commit, điều này giúp triển khai lần lượt và tránh phiên bản cũ hoàn tất sau khi phiên bản mới đã được triển khai.

Ví dụ:

```text
Pipeline 120: deploy commit A (cũ)
Pipeline 121: deploy commit B (mới)
Pipeline 122: deploy commit C (mới nhất)

Thứ tự chạy với oldest_first:
120 -> 121 -> 122
```

Chế độ này phù hợp nếu mọi release đều phải được triển khai theo thứ tự, chẳng hạn khi từng phiên bản thực hiện migration tuần tự hoặc quy trình phát hành yêu cầu không bỏ qua phiên bản trung gian.

Nhược điểm là một pipeline cũ bị chậm hoặc bị blocked có thể làm các lần deploy mới phải chờ lâu. Hãy xem xét manual jobs bắt buộc, dependency và pipeline bị bỏ quên trong hàng đợi. Không nên dùng `oldest_first` nếu hệ thống chỉ cần trạng thái cuối cùng là phiên bản mới nhất và các lần deploy cũ có thể được bỏ qua an toàn.

## 8. Chọn newest_first hoặc newest_ready_first

`newest_first` ưu tiên job thuộc pipeline mới hơn. `newest_ready_first` cũng ưu tiên pipeline mới, nhưng chỉ xét những job đã sẵn sàng chạy, tránh để job mới bị chặn bởi dependency chưa hoàn tất trong khi job khác đã sẵn sàng.

Ví dụ:

```text
Pipeline 120: deploy commit A (cũ)
Pipeline 121: deploy commit B
Pipeline 122: deploy commit C (mới nhất)

Thứ tự ưu tiên newest_first:
122 -> 121 -> 120
```

Điểm cần đặc biệt chú ý: `newest_first` và `newest_ready_first` chỉ thay đổi thứ tự xử lý; chúng không tự xóa các job cũ. Nếu tất cả job vẫn chạy, job cũ có thể được thực hiện sau job mới và ghi đè phiên bản vừa phát hành.

Vì vậy, nếu mục tiêu là “chỉ triển khai bản mới nhất”, cần kết hợp queue mode với một kiểm tra stale deployment. Job cũ nên xác minh rằng commit hoặc release của nó vẫn là phiên bản được phép triển khai trước khi thay đổi môi trường. Nếu đã lỗi thời, job có thể kết thúc mà không thực hiện deploy.

Các job chạy theo `newest_first` cần được thiết kế idempotent: chạy lại cùng một release không tạo ra trạng thái sai hoặc nhân đôi tài nguyên. Tuy nhiên, idempotency không tự ngăn một release cũ ghi đè release mới; stale check vẫn cần thiết khi bỏ qua phiên bản cũ là yêu cầu.

## 9. Cấu hình process mode bằng API

`resource_group` được khai báo trong `.gitlab-ci.yml`, còn process mode được cấu hình trên resource group qua GitLab API.

Ví dụ đặt `production` thành `oldest_first`:

```bash
curl --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_API_TOKEN" \
  --data "process_mode=oldest_first" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/resource_groups/production"
```

Các giá trị hợp lệ gồm:

```text
unordered
oldest_first
newest_first
newest_ready_first
```

Để thay đổi mode, resource group phải đã tồn tại. Có thể tạo nó bằng cách chạy job đầu tiên khai báo key tương ứng, sau đó cập nhật process mode qua API. Token cần có quyền phù hợp; không commit token vào repository hoặc in ra log.

Hãy ghi lại process mode được chọn trong tài liệu vận hành hoặc cấu hình hạ tầng. Người đọc `.gitlab-ci.yml` không thể biết mode hiện tại chỉ bằng cách xem `resource_group` key.

## 10. Ngăn pipeline cũ deploy sau pipeline mới

Resource group bảo đảm không có hai job cùng key chạy đồng thời, nhưng không tự xác định phiên bản nào còn hợp lệ. Để tránh stale deployment, có thể kiểm tra commit hiện tại trước khi triển khai.

Ví dụ job gọi script xác minh:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  interruptible: false
  script:
    - ./ci/assert-release-is-current.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./ci/deploy.sh production
```

`assert-release-is-current.sh` là script do dự án quản lý. Nó có thể truy vấn API GitLab hoặc hệ thống release để so sánh commit của job với commit/release được phép triển khai. Nếu job đã lỗi thời, script nên dừng trước khi thay đổi môi trường và ghi lý do rõ ràng.

Một kiểm tra khái niệm:

```bash
candidate_sha="$1"
branch_name="$2"
current_sha="$(./ci/get-current-branch-sha.sh "$branch_name")"

if [ "$candidate_sha" != "$current_sha" ]; then
  echo "Skip stale deployment: $candidate_sha is no longer current"
  exit 0
fi
```

Ví dụ trên giả định `get-current-branch-sha.sh` được triển khai an toàn và trả về SHA hiện tại từ nguồn đáng tin cậy. Nếu cần bảo đảm release đã được phê duyệt, hãy kiểm tra release manifest hoặc deployment authorization thay vì chỉ so sánh branch HEAD.

Job kết thúc thành công mà không deploy khi đã lỗi thời. Nếu cần hiển thị rõ là skipped, có thể thiết kế job kiểm tra riêng và điều khiển job deploy bằng rules/needs phù hợp; không giả định `exit 0` tự tạo trạng thái skipped.

## 11. Hủy pipeline cũ và interruptible

GitLab có thể tự động hủy pipeline redundant khi có commit mới, tùy cấu hình project và `workflow:auto_cancel`. Tính năng này có thể giảm hàng đợi deploy, nhưng cần phân biệt job chưa chạy với job đang thay đổi môi trường.

Nguyên tắc:

- Job kiểm tra hoặc build có thể phù hợp với `interruptible: true` nếu có thể dừng an toàn.
- Job đang triển khai production thường nên giữ `interruptible: false` để tránh bị dừng giữa chừng.
- Nếu job deploy bị hủy khi đang cập nhật nhiều tài nguyên, môi trường có thể ở trạng thái một phần.
- Resource group vẫn cần thiết để ngăn hai deployment chạy đồng thời; auto-cancel không thay thế khóa.
- Có thể hủy các job deploy cũ đang chờ nếu đã xác định chúng không còn cần thiết, nhưng cần giữ audit trail và tránh hủy nhầm release đã được phê duyệt.

Nếu hệ thống triển khai hỗ trợ transaction hoặc rollout có kiểm soát, hãy dùng cơ chế đó để xử lý rollback và phục hồi khi job bị ngắt. Đừng coi việc GitLab hủy job là rollback tự động của ứng dụng.

## 12. Giữ khóa trong toàn bộ downstream deployment

Nếu job triển khai chỉ gọi một child pipeline hoặc multi-project pipeline rồi kết thúc ngay, resource group của trigger job có thể được giải phóng trước khi downstream deployment hoàn tất. Khi đó, pipeline khác có thể bắt đầu deploy trong lúc child pipeline vẫn đang cập nhật môi trường.

Ví dụ trigger job cần giữ khóa cho tới khi child pipeline kết thúc:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  trigger:
    include:
      - local: '/ci/deploy-production.yml'
    strategy: mirror
```

`strategy: mirror` khiến trigger job chờ và phản ánh trạng thái child pipeline. Resource group của trigger job vì vậy được giữ trong thời gian downstream pipeline chạy.

Tránh khai báo cùng resource group `production` cho một trigger job đang giữ khóa và một job deploy bên trong child pipeline. Nếu cả hai cùng cần khóa, child job có thể phải chờ khóa do parent trigger job đang giữ, tạo deadlock. Hãy chọn một tầng sở hữu khóa:

- Parent trigger job giữ khóa trong toàn bộ thời gian child pipeline thực hiện deployment; child job không dùng lại cùng key.
- Hoặc trigger job không giữ khóa và child deploy job tự sở hữu khóa; khi đó mọi đường deploy phải đi qua child project/pipeline có cùng cơ chế điều phối.

Với multi-project pipeline, resource group ở project gọi và resource group cùng tên ở project được gọi là hai khóa riêng. Nếu nhiều project cùng triển khai vào một môi trường, cần một project điều phối chung hoặc distributed lock bên ngoài.

## 13. Khóa cả deploy và stop của cùng môi trường

Review environment thường có job tạo môi trường và job dừng môi trường. Nếu deploy và stop chạy đồng thời, stop job có thể xóa tài nguyên vừa được deploy hoặc deploy job có thể tạo lại tài nguyên trong lúc stop đang dọn.

Hãy dùng cùng resource group key cho các thao tác cùng thay đổi một môi trường:

```yaml
deploy_review:
  stage: deploy
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  environment:
    name: "review/$CI_MERGE_REQUEST_IID"
    on_stop: stop_review
  script:
    - ./ci/deploy-review.sh "$CI_MERGE_REQUEST_IID"

stop_review:
  stage: cleanup
  resource_group: "review-$CI_MERGE_REQUEST_IID"
  environment:
    name: "review/$CI_MERGE_REQUEST_IID"
    action: stop
  when: manual
  allow_failure: true
  script:
    - ./ci/stop-review.sh "$CI_MERGE_REQUEST_IID"
```

Hai job dùng cùng key nên không chạy đồng thời. Nếu stop job là bước bắt buộc trong quy trình đóng MR, hãy cấu hình manual/automatic behavior phù hợp; ví dụ trên để stop là thao tác thủ công tùy chọn.

## 14. Ví dụ pipeline staging và production

Pipeline sau cho phép staging và production triển khai độc lập, nhưng mỗi môi trường chỉ nhận một deployment tại một thời điểm:

```yaml
stages:
  - package
  - deploy

package_app:
  stage: package
  script:
    - ./ci/package.sh
  artifacts:
    paths:
      - dist/app.tar.gz
    expire_in: 14 days

deploy_staging:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  resource_group: staging
  environment:
    name: staging
  interruptible: false
  script:
    - ./ci/deploy.sh staging dist/app.tar.gz

deploy_production:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  resource_group: production
  environment:
    name: production
  interruptible: false
  when: manual
  allow_failure: false
  script:
    - ./ci/assert-release-is-current.sh "$CI_COMMIT_SHA" "$CI_COMMIT_REF_NAME"
    - ./ci/deploy.sh production dist/app.tar.gz
```

Trong ví dụ:

- `package_app` tạo artifact dùng chung cho các môi trường.
- `deploy_staging` và `deploy_production` tải cùng sản phẩm đã build.
- `resource_group: staging` tuần tự hóa các lần deploy staging.
- `resource_group: production` tuần tự hóa các lần deploy production.
- Hai môi trường có thể triển khai đồng thời vì dùng khóa khác nhau.
- Production là manual gate bắt buộc và job không bị đánh dấu interruptible.
- Script stale check xác minh release trước khi thay đổi production.

Trong project thực tế, cần cấu hình process mode của từng resource group qua API và xác định chính sách release. Nếu chỉ muốn phát hành theo thứ tự pipeline, `oldest_first` có thể phù hợp. Nếu muốn ưu tiên phiên bản mới, có thể chọn `newest_ready_first` kết hợp stale check để job cũ không deploy sau phiên bản mới.

## 15. Theo dõi hàng đợi và trạng thái resource group

Khi deployment job ở trạng thái pending, nguyên nhân có thể là runner chưa có slot hoặc resource group đang bị job khác giữ. Hãy phân biệt hai loại chờ:

- Runner queue: job chưa được runner nhận.
- Resource group queue: job đủ điều kiện nhưng phải chờ khóa tài nguyên.

Có thể kiểm tra:

- Job đang chạy nào giữ resource group.
- Các job khác đang chờ cùng key.
- Process mode của resource group.
- Pipeline ID, commit SHA và thời điểm tạo của từng job.
- Deployment history của environment.
- Job log của lần deploy gần nhất và kết quả rollout.

Biến predefined `CI_JOB_RESOURCE_GROUP` có thể giúp script hoặc log ghi lại key của resource group mà job đang sử dụng. Không ghi secrets hoặc thông tin nhạy cảm khi bổ sung log chẩn đoán.

Nếu job chờ quá lâu, hãy xác định pipeline cũ có bị blocked bởi manual job, dependency hoặc runner thiếu tài nguyên hay không. Đừng xóa resource group hoặc hủy hàng loạt job trước khi hiểu tác động tới release đang chạy.

## 16. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Hai pipeline cùng deploy production | Job không khai báo cùng `resource_group`. | Dùng một key chung cho mọi job cập nhật production trong project. |
| Staging và production chặn nhau | Dùng cùng một resource group cho hai môi trường độc lập. | Tách key theo môi trường. |
| Phiên bản cũ ghi đè phiên bản mới | Queue mode cho phép job cũ chạy sau hoặc không có stale check. | Chọn process mode phù hợp và bỏ qua job đã lỗi thời. |
| Job pending dù runner còn slot | Resource group đang bị job khác giữ. | Kiểm tra job đang giữ khóa và hàng đợi cùng key. |
| Job downstream chạy đồng thời với pipeline khác | Trigger job không chờ downstream hoặc giải phóng khóa quá sớm. | Dùng `strategy: mirror` để giữ khóa trong thời gian child chạy. |
| Child pipeline bị deadlock | Parent trigger và child deploy cùng yêu cầu một resource group. | Chỉ để một tầng sở hữu khóa hoặc thay đổi thiết kế điều phối. |
| Deploy và stop review app xung đột | Hai job dùng key khác nhau hoặc một job không có khóa. | Dùng chung key theo review environment. |
| Resource group cùng tên giữa hai project không khóa nhau | Resource group có phạm vi project. | Dùng project điều phối chung hoặc distributed lock bên ngoài. |
| Job deploy bị hủy giữa chừng | Job được đánh dấu interruptible hoặc pipeline auto-cancel. | Để bước cập nhật môi trường không interruptible và thiết kế recovery. |
| Queue tăng kéo dài | Nhiều pipeline, manual job bị bỏ quên hoặc deployment lâu. | Kiểm tra process mode, stale jobs, runner và quy trình phê duyệt. |

## 17. Nguyên tắc ngăn deployment cạnh tranh

- Xác định tài nguyên dùng chung thực tế: môi trường, cluster, namespace, database hoặc release slot.
- Dùng `resource_group` để tuần tự hóa mọi job có thể thay đổi cùng tài nguyên.
- Chọn key riêng cho staging, production và từng review environment độc lập.
- Nhớ rằng resource group chỉ chia sẻ trong cùng project; nhiều project cần bộ điều phối chung hoặc lock bên ngoài.
- Chọn `oldest_first` nếu phải phát hành tuần tự; chọn `newest_ready_first` hoặc `newest_first` khi ưu tiên bản mới và có stale check.
- Không giả định queue mode tự loại bỏ pipeline cũ.
- Thiết kế deploy idempotent và kiểm tra release còn hợp lệ trước khi cập nhật môi trường.
- Giữ job triển khai quan trọng không bị hủy giữa chừng; có quy trình rollback/recovery.
- Dùng `strategy: mirror` nếu trigger job phải giữ resource lock cho tới khi downstream deploy hoàn tất.
- Tránh để parent và child cùng chờ một resource group gây deadlock.
- Dùng chung resource group cho deploy/stop nếu hai thao tác thay đổi cùng một environment.
- Theo dõi hàng đợi, job đang giữ khóa và deployment history.

Resource group giúp các pipeline chia sẻ một môi trường theo thứ tự có kiểm soát. Khi kết hợp khóa đúng phạm vi, process mode phù hợp, kiểm tra phiên bản lỗi thời và quy trình hủy an toàn, nhóm có thể tránh các lần triển khai chồng lấn và giữ môi trường ở trạng thái nhất quán.

## Tài liệu tham khảo

- [GitLab Docs: Resource groups](https://docs.gitlab.com/ci/resource_groups/)
- [GitLab Docs: CI/CD YAML syntax — `resource_group`](https://docs.gitlab.com/ci/yaml/#resource_group)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [GitLab Docs: Downstream pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: Pipeline schedules and auto-cancel behavior](https://docs.gitlab.com/ci/pipelines/)
