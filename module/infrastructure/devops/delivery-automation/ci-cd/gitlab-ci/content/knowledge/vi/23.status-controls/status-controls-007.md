# Job trì hoãn với `when: delayed` và `start_in`

Trong pipeline CI/CD, có những công việc cần bắt đầu sau một khoảng chờ: đợi hệ thống canary ổn định, cho phép người dùng kiểm tra môi trường staging, hoặc trì hoãn một bước rollout để quan sát chỉ số trước khi tiếp tục. GitLab hỗ trợ delayed job bằng `when: delayed` kết hợp `start_in`. Job được đưa vào trạng thái chờ theo thời lượng đã cấu hình và chỉ đủ điều kiện chạy sau khi hết thời gian chờ.

Bài học thuộc chương **Trạng thái và điều khiển** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách trì hoãn thời điểm bắt đầu job, điều khiển luồng pipeline và áp dụng delay trong quy trình triển khai.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích trạng thái delayed và thời điểm bắt đầu đếm `start_in`.
- Khai báo `when: delayed` và `start_in` trong `.gitlab-ci.yml`.
- Phân biệt trì hoãn job với `sleep`, manual job và scheduled pipeline.
- Hiểu delayed job ảnh hưởng tới stage tiếp theo và job phụ thuộc qua `needs` như thế nào.
- Kết hợp delayed job với `rules`, `allow_failure`, `interruptible` và `resource_group` phù hợp.
- Dùng delay để quan sát canary hoặc tạo khoảng chờ trước rollout.
- Điều tra job đã hết delay nhưng vẫn pending, bị cancel hoặc thất bại.

## 1. Delayed job là gì?

Delayed job là job được GitLab đưa vào trạng thái chờ một khoảng thời gian trước khi chuyển sang trạng thái có thể được runner thực thi. Cấu hình cần có hai khóa:

- `when: delayed`: cho GitLab biết job cần được trì hoãn.
- `start_in`: xác định thời lượng chờ trước khi job được phép bắt đầu.

Ví dụ:

```yaml
wait_before_deploy:
  stage: deploy
  script:
    - echo "The delay has elapsed. Continue deployment checks."
  when: delayed
  start_in: 10 minutes
```

Khi job đủ điều kiện chạy, GitLab hiển thị trạng thái delayed và đếm thời gian chờ. Khi hết thời gian, job chuyển sang trạng thái pending để chờ runner phù hợp nhận việc. Runner không cần giữ một tiến trình `sleep` trong suốt thời gian chờ; GitLab quản lý thời điểm job được đưa vào hàng đợi.

Delayed job phù hợp khi pipeline cần một khoảng thời gian trôi qua trước khi chạy bước tiếp theo, ví dụ quan sát canary hoặc đợi một dịch vụ bên ngoài ổn định.

## 2. Khai báo thời gian bằng `start_in`

`start_in` nhận một chuỗi thời lượng. Các đơn vị thường dùng gồm:

| Giá trị | Ý nghĩa |
| --- | --- |
| `30 seconds` | Chờ 30 giây |
| `5 minutes` | Chờ 5 phút |
| `1 hour` | Chờ 1 giờ |
| `2 days` | Chờ 2 ngày |
| `1 week` | Chờ 1 tuần |

Giá trị phải là thời lượng hợp lệ mà GitLab chấp nhận, trong khoảng từ 1 giây đến 1 tuần. Trong tài liệu và ví dụ, nên dùng dạng số kèm đơn vị rõ ràng như `10 minutes`, tránh chuỗi mơ hồ.

Ví dụ trì hoãn kiểm tra sau deploy:

```yaml
post_deploy_check:
  stage: verify
  script:
    - ./ci/check-service-health.sh
  when: delayed
  start_in: 5 minutes
```

Thời gian chờ bắt đầu khi job trở nên đủ điều kiện chạy, thường là sau khi các job ở stage trước hoàn tất hoặc các prerequisite được khai báo qua `needs` đã hoàn thành. Nếu job còn bị chặn bởi dependency, thời gian delay chưa giúp job vượt qua dependency đó.

Khi thời gian chờ kết thúc, job mới được đưa vào hàng đợi runner. Nếu không có runner phù hợp, job có thể tiếp tục ở trạng thái pending sau khi countdown đã hết.

## 3. Delayed job ảnh hưởng tới luồng pipeline

Một delayed job vẫn là job trong pipeline và có trạng thái riêng. Khi job thuộc một stage, pipeline thông thường phải chờ job đó hoàn tất trước khi chuyển sang stage tiếp theo.

Ví dụ:

```yaml
stages:
  - build
  - deploy
  - verify
  - report

build_app:
  stage: build
  script:
    - ./ci/build.sh

deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh

wait_and_verify:
  stage: verify
  script:
    - ./ci/check-staging.sh
  when: delayed
  start_in: 15 minutes

publish_result:
  stage: report
  script:
    - ./ci/publish-verification-result.sh
```

Trong ví dụ, `wait_and_verify` chỉ bắt đầu sau khi stage `deploy` hoàn tất và thời gian chờ 15 phút kết thúc. Stage `verify` chưa hoàn tất cho tới khi các job bắt buộc trong stage đó hoàn thành; vì vậy `publish_result` không thể được xem như đã hoàn tất toàn bộ stage trước khi delayed job kết thúc.

Nếu dùng DAG với `needs`, một job phụ thuộc vào delayed job phải chờ delayed job hoàn tất. Job không phụ thuộc có thể chạy sớm hơn nếu dependency và stage cho phép. Hãy mô tả quan hệ phụ thuộc rõ ràng để không vô tình cho package/deploy tiếp tục trước bước quan sát bắt buộc.

## 4. Phân biệt delay với `sleep`, manual job và schedule

Ba cách điều khiển thời điểm chạy thường bị nhầm lẫn:

| Cơ chế | Ai/quá trình nào điều khiển thời điểm? | Runner có bị chiếm trong lúc chờ? | Trường hợp phù hợp |
| --- | --- | --- | --- |
| `when: delayed` + `start_in` | GitLab chờ hết thời lượng rồi đưa job vào hàng đợi | Không cần giữ tiến trình runner chỉ để chờ | Khoảng chờ cố định trong cùng pipeline |
| `sleep 10m` trong `script` | Script của job tự chờ | Có, job đang chạy và giữ tài nguyên runner | Chờ ngắn bên trong một thao tác đã bắt đầu |
| `when: manual` | Người có quyền chọn Play | Không, khi job đang chờ thao tác | Cần phê duyệt hoặc quyết định của con người |
| Scheduled pipeline | Lịch do GitLab cấu hình kích hoạt pipeline | Không giữ runner trước thời điểm schedule | Chạy pipeline theo giờ/ngày định trước |

Ví dụ `sleep`:

```yaml
wait_inside_job:
  script:
    - sleep 600
    - ./ci/check-service-health.sh
```

Trong thời gian `sleep`, job đã được runner nhận và giữ tài nguyên thực thi. Nếu mục tiêu chỉ là chờ 10 phút trước khi bắt đầu một job, delayed job phù hợp hơn.

Manual job cần con người quyết định khi nào chạy; delayed job tự động đủ điều kiện sau thời lượng đã cấu hình. Scheduled pipeline phù hợp với mốc giờ/lịch lặp, còn `start_in` là khoảng thời gian tương đối trong một pipeline đã chạy.

## 5. Có thể bắt đầu delayed job sớm

Người có quyền có thể chủ động chạy delayed job trước khi countdown kết thúc bằng thao tác Play trong giao diện GitLab. Điều này hữu ích khi người vận hành đã xác nhận điều kiện cần chờ đã đạt và muốn tiếp tục sớm.

Tuy nhiên, Play sớm đồng nghĩa bỏ qua phần thời gian chờ còn lại. Nếu delay được dùng để quan sát canary, chờ cache ổn định hoặc thu thập metric trong một khoảng tối thiểu, cần có quy trình xác nhận trước khi cho phép chạy sớm.

Không coi delayed job là cơ chế phê duyệt. Một job có thể tự chạy khi hết thời gian mà không cần ai xác nhận. Nếu quy trình yêu cầu người chịu trách nhiệm chấp thuận, hãy dùng manual job hoặc deployment approval phù hợp.

## 6. Kết hợp delayed job với `rules`

`rules` quyết định job có được tạo trong pipeline hay không. `when: delayed` và `start_in` xác định cách job được thực thi sau khi job đã được đưa vào pipeline.

Ví dụ chỉ tạo delayed verification job trên default branch:

```yaml
delayed_production_check:
  stage: verify
  script:
    - ./ci/check-production-health.sh
  start_in: 10 minutes
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: delayed
```

Trong cấu hình này, `rules` lọc pipeline/branch và chọn hành vi `delayed` cho rule khớp. `start_in` vẫn được khai báo ở cấp job. Không đặt `start_in` như một thuộc tính bên trong từng rule. Hãy kiểm tra cấu hình bằng CI Lint của instance.

Khi cần nhiều điều kiện, có thể dùng `rules:if`, `changes` hoặc các biến predefined để quyết định job có xuất hiện. Cần kiểm tra các nguồn pipeline như push, merge request, tag và schedule để job trì hoãn không bị tạo nhầm hoặc bị bỏ qua trong pipeline phát hành.

## 7. Điều khiển lỗi bằng `allow_failure`

Delayed job có thể là bước bắt buộc hoặc tùy chọn. Nếu job là một quality/deployment gate, nên khai báo `allow_failure: false` rõ ràng:

```yaml
verify_after_delay:
  stage: verify
  script:
    - ./ci/check-release-health.sh
  when: delayed
  start_in: 10 minutes
  allow_failure: false
```

Nếu kiểm tra thất bại, pipeline không được tiếp tục theo đường thành công. Nếu job là một bước quan sát tùy chọn, có thể dùng `allow_failure: true`, nhưng phải xác định rõ bước sau có thể tiếp tục mà không có kết quả đó hay không.

Không đặt `allow_failure: true` cho delayed health check bắt buộc chỉ để pipeline không bị chặn. Điều này có thể khiến pipeline vẫn thành công dù kiểm tra sau thời gian chờ thất bại.

## 8. Dùng delay trong progressive delivery

Một ứng dụng có thể được triển khai theo từng giai đoạn: deploy một phần traffic tới canary, quan sát metric, sau đó mới mở rộng rollout. Delayed job tạo khoảng chờ tự động trước khi chạy bước đánh giá tiếp theo.

Ví dụ:

```yaml
stages:
  - build
  - canary
  - observe
  - rollout

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

deploy_canary:
  stage: canary
  script:
    - ./ci/deploy-canary.sh dist/
  environment:
    name: production/canary

observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh --window 15m
  when: delayed
  start_in: 15 minutes
  allow_failure: false

rollout_full:
  stage: rollout
  script:
    - ./ci/promote-canary-to-full.sh
  environment:
    name: production
```

Luồng hoạt động:

1. `build_app` tạo đầu ra ứng dụng.
2. `deploy_canary` triển khai phiên bản mới tới một phần traffic.
3. Sau khi stage canary hoàn tất, `observe_canary` chờ 15 phút.
4. Job kiểm tra metric trong cửa sổ quan sát và trả exit code.
5. Chỉ khi kiểm tra thành công, stage `rollout` mới tiếp tục mở rộng phát hành.

Script `check-canary-metrics.sh` cần truy vấn metric thực tế, so sánh với ngưỡng đã thống nhất và trả mã lỗi khác 0 khi vi phạm. Chỉ chờ 15 phút mà không kiểm tra sức khỏe không tạo thành quality gate.

Trong hệ thống có nhiều service, nên xác định rõ metric cần theo dõi như error rate, latency, saturation, crash rate hoặc business KPI. Cần có ngưỡng và cửa sổ đo để tránh quyết định dựa trên một mẫu dữ liệu ngắn hoặc nhiễu.

## 9. Kết hợp `needs` để biểu diễn dependency

Khi pipeline dùng DAG, `needs` cho biết job nào phải hoàn thành trước khi job hiện tại bắt đầu. Nếu job phụ thuộc vào delayed job, nó sẽ chờ cả thời gian delay và kết quả thực thi của delayed job.

Ví dụ:

```yaml
observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh
  when: delayed
  start_in: 10 minutes

promote_release:
  stage: rollout
  needs:
    - job: observe_canary
      artifacts: false
  script:
    - ./ci/promote-release.sh
```

`promote_release` không cần tải artifact từ `observe_canary`, nhưng phải chờ job đó hoàn tất. Nếu delayed job thất bại và là job bắt buộc, job promote không được chạy theo đường thành công.

Nếu job sau cần file từ job trước, khai báo artifact phù hợp và bật `artifacts: true`. Không dùng `needs:optional` cho delayed quality gate bắt buộc; nếu dependency có thể vắng mặt, pipeline có nguy cơ tiếp tục mà không có bước kiểm tra cần thiết.

## 10. Delayed job và `interruptible`

Pipeline mới có thể làm pipeline cũ trở nên dư thừa. Job đang ở trạng thái delayed cũng cần được xem xét trong chính sách auto-cancel.

Ví dụ delayed check có thể hủy khi có commit mới:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

wait_for_review_window:
  stage: verify
  script:
    - ./ci/check-preview.sh
  when: delayed
  start_in: 20 minutes
  interruptible: true
```

Với pipeline kiểm tra trên branch, delayed job cũ có thể không còn cần thiết khi contributor push commit mới. `interruptible: true` cho phép GitLab hủy job theo chính sách auto-cancel tương ứng.

Đối với delayed deployment bắt buộc, hãy cân nhắc `interruptible: false` nếu việc tự động hủy có thể làm gián đoạn quy trình. Tuy nhiên, thuộc tính này không ngăn người có quyền chủ động hủy pipeline; nó chủ yếu ảnh hưởng auto-cancel. Mọi thao tác deploy vẫn cần có cơ chế khôi phục nếu bị dừng.

## 11. Tránh xung đột giữa delay và triển khai song song

Nếu nhiều pipeline có thể deploy cùng một môi trường, delayed job có thể hết thời gian cùng lúc và cùng được đưa vào hàng đợi. Để tránh hai deployment đồng thời tác động lên một môi trường, có thể dùng `resource_group`:

```yaml
deploy_after_window:
  stage: deploy
  resource_group: production
  script:
    - ./ci/deploy-release.sh
  when: delayed
  start_in: 10 minutes
  interruptible: false
```

`resource_group` tuần tự hóa các job dùng chung resource group. Job vẫn phải kiểm tra trạng thái hiện tại của môi trường trước khi deploy, vì một pipeline khác có thể đã phát hành phiên bản mới trong lúc job đang chờ.

Delayed job không khóa môi trường trong suốt thời gian đếm ngược chỉ vì nó có `resource_group`; việc khóa tài nguyên gắn với quá trình job được thực thi theo cơ chế runner/resource group. Hãy kiểm tra thứ tự job và concurrency trên instance thực tế nếu quy trình yêu cầu tuần tự tuyệt đối từ trước thời điểm delay.

## 12. Delayed job không thay thế approval

Khoảng chờ tự động chỉ phù hợp khi quyết định chạy job có thể được đưa ra theo thời gian. Nếu cần con người đánh giá metric, xem release note hoặc chấp thuận rủi ro, dùng manual job hoặc deployment approval.

Ví dụ manual approval:

```yaml
approve_production:
  stage: deploy
  script:
    - ./ci/deploy-production.sh
  when: manual
  allow_failure: false
  environment:
    name: production
```

Job manual này chờ người có quyền chọn Play. Với `allow_failure: false`, nó là bước blocking. Một quy trình có thể kết hợp delayed observation rồi manual approval:

```yaml
observe_canary:
  stage: observe
  script:
    - ./ci/check-canary-metrics.sh
  when: delayed
  start_in: 15 minutes
  allow_failure: false

approve_rollout:
  stage: rollout
  script:
    - ./ci/promote-release.sh
  when: manual
  allow_failure: false
```

Ở đây, pipeline tự chờ và kiểm tra canary trước, sau đó dừng để chờ quyết định của người vận hành. Nếu chỉ dùng delayed job, pipeline sẽ tự chạy tiếp khi hết thời gian và không có bước phê duyệt thủ công.

## 13. Các lỗi thường gặp khi dùng `when: delayed`

| Triệu chứng | Nguyên nhân có thể có | Cách xử lý |
| --- | --- | --- |
| Job không có trạng thái delayed | Thiếu `when: delayed`, `start_in` sai vị trí hoặc rule khác đã loại job | Kiểm tra merged YAML và CI Lint |
| Pipeline chờ lâu hơn dự kiến | Countdown chỉ bắt đầu khi job đủ điều kiện; stage trước hoặc `needs` còn pending | Kiểm tra prerequisite và thời điểm job chuyển sang delayed |
| Countdown hết nhưng job vẫn pending | Không có runner phù hợp, runner bị pause hoặc concurrency đã đầy | Kiểm tra runner tags, trạng thái runner và queue |
| Job chạy ngay khi vừa tạo | Cấu hình thực tế không áp dụng `when: delayed` hoặc delay bị bỏ qua bởi cấu hình sai | Kiểm tra job YAML sau khi merge rules/includes |
| Stage sau không chạy | Delayed job là job bắt buộc trong stage trước và chưa hoàn tất | Chờ job, chạy sớm có kiểm soát hoặc sửa dependency theo yêu cầu |
| Pipeline xanh dù delayed check thất bại | Job có `allow_failure: true` hoặc kết quả kiểm tra không trả exit code lỗi | Đặt `allow_failure: false` và xác minh script policy |
| Job bị hủy khi có commit mới | `interruptible` và auto-cancel đang cho phép hủy | Điều chỉnh policy hoặc thiết kế job an toàn khi bị hủy |
| Rollout tiếp tục dù chưa quan sát đủ lâu | Delayed job không phải prerequisite của job rollout hoặc bị bỏ qua | Dùng stage/`needs` bắt buộc và kiểm tra rules |
| Hai pipeline deploy cùng môi trường | Không có tuần tự hóa hoặc trạng thái môi trường không được kiểm tra | Dùng `resource_group` và kiểm tra release hiện tại |

## 14. Quy trình thiết kế và kiểm tra delayed job

Trước khi đưa delayed job vào pipeline phát hành, hãy thực hiện các bước sau:

1. Xác định lý do cần chờ: cửa sổ quan sát, ổn định dịch vụ hay khoảng cách giữa hai hành động.
2. Chọn thời lượng có cơ sở từ đặc tính hệ thống và metric cần quan sát.
3. Đặt `when: delayed` và `start_in` ở cấp job.
4. Xác định prerequisite bằng stage hoặc `needs`.
5. Quyết định job là bắt buộc hay tùy chọn bằng `allow_failure`.
6. Xác định job có thể bị auto-cancel hay không bằng `interruptible`.
7. Nếu thao tác lên môi trường dùng chung, cân nhắc `resource_group`.
8. Kiểm tra cấu hình bằng CI Lint và merged YAML.
9. Chạy thử để xác nhận trạng thái delayed, thời điểm chuyển pending và hành vi khi job thất bại.
10. Thử hủy pipeline, commit mới và runner không khả dụng để kiểm tra trạng thái thực tế.

Khi thử nghiệm, dùng thời lượng ngắn trong project sandbox. Sau đó xác nhận job không giữ runner trong thời gian chờ, pipeline không đi tiếp trước gate bắt buộc và job sau chỉ chạy khi điều kiện đã đạt.

## Checklist hoàn thành

- [ ] Khai báo được `when: delayed` cùng `start_in`.
- [ ] Hiểu countdown bắt đầu khi job đủ điều kiện chạy.
- [ ] Phân biệt trạng thái delayed với pending sau khi hết thời gian.
- [ ] Hiểu delayed job ảnh hưởng stage và `needs` như thế nào.
- [ ] Phân biệt delayed job với `sleep`, manual job và scheduled pipeline.
- [ ] Biết người có quyền có thể chạy delayed job sớm và hiểu hệ quả.
- [ ] Dùng `rules` để chọn pipeline phù hợp và đặt delay ở cấp job.
- [ ] Đặt `allow_failure: false` cho delayed gate bắt buộc.
- [ ] Kết hợp delay với canary observation và kiểm tra metric thực tế.
- [ ] Đánh giá `interruptible`, `resource_group` và rủi ro cancel/deploy.
- [ ] Kiểm tra job bằng CI Lint và thử các tình huống pending, failure, cancel.

Khi dùng delayed job đúng chỗ, pipeline có thể tự tạo khoảng chờ có kiểm soát trước một hành động tiếp theo mà không chiếm runner chỉ để chạy lệnh `sleep`. Điều kiện quan trọng là job trì hoãn phải nằm đúng trong luồng dependency và có kiểm tra thực tế trước khi pipeline tiếp tục.
