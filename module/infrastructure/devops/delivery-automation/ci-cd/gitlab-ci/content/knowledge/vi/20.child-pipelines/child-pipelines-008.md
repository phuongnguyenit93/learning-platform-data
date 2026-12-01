# Quản lý hủy, thử lại và lỗi một phần trong chuỗi pipeline

Pipeline phân cấp giúp chia một quy trình CI/CD lớn thành pipeline cha và nhiều pipeline con theo ứng dụng, dịch vụ hoặc nhóm công việc. Cách tổ chức này làm cấu hình dễ quản lý hơn, nhưng cũng tạo thêm tình huống vận hành: một pipeline con có thể thất bại trong khi pipeline con khác đã hoàn tất; người dùng có thể hủy pipeline cha khi pipeline con vẫn đang chạy; một job có thể cần thử lại sau lỗi runner; hoặc một lần retry có thể lặp lại hành động đã tạo tác động bên ngoài.

Bài học thuộc chương **Pipeline phân cấp** của module **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI**. Module hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng cần biết quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn. Bài học này tập trung vào cách quản lý hủy, retry và lỗi một phần trong chuỗi parent-child pipeline, đồng thời giữ trạng thái phát hành phản ánh đúng kết quả thực tế.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích trạng thái trigger job và trạng thái pipeline con ảnh hưởng tới pipeline cha như thế nào.
- Chọn `strategy: mirror` hoặc `strategy: depend` để chờ và nhận kết quả pipeline con.
- Hủy pipeline cha/con và hiểu tác động tới các job đang chạy.
- Cấu hình tự động hủy pipeline cũ bằng `interruptible` và `workflow:auto_cancel`.
- Retry job sau lỗi hạ tầng có thể phục hồi mà không lặp lại tùy tiện lỗi sản phẩm.
- Xử lý nhiều pipeline con khi chỉ một phần thất bại.
- Thiết kế bước deploy an toàn trước retry, cancel và chạy song song.
- Điều tra trạng thái không đồng nhất giữa trigger job, pipeline cha và pipeline con.

## 1. Trạng thái trong chuỗi parent-child pipeline

Trong GitLab, job cha dùng `trigger` để tạo child pipeline. Job này thường được gọi là *trigger job* hoặc *bridge job*. Pipeline cha và pipeline con có trạng thái riêng, nhưng trạng thái của trigger job có thể liên kết hai pipeline.

Ví dụ một pipeline cha tạo hai pipeline con cho hai dịch vụ:

```text
Parent pipeline
  ├── trigger_api  ─────> Child pipeline: API
  └── trigger_web  ─────> Child pipeline: Web
```

Mỗi child pipeline có job, stage, runner và artifact riêng. Pipeline cha điều phối việc tạo child pipeline và có thể chờ kết quả của chúng trước khi thực hiện bước tiếp theo.

Các trạng thái thường gặp:

| Thành phần | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Trigger job | Pending/running | Đang chờ runner thực thi bridge hoặc đang khởi tạo downstream pipeline |
| Trigger job | Success | Trigger job hoàn tất; nếu không cấu hình strategy chờ, điều này có thể chỉ có nghĩa child pipeline đã được tạo |
| Trigger job | Failed | Việc tạo downstream thất bại hoặc trạng thái downstream được truyền về trigger job và không đạt |
| Trigger job | Canceled | Trigger job hoặc downstream bị hủy theo cách được phản ánh về bridge |
| Child pipeline | Running | Các job trong pipeline con đang thực thi |
| Child pipeline | Failed | Có job bắt buộc thất bại hoặc pipeline không thể hoàn tất thành công |
| Parent pipeline | Failed | Một job bắt buộc ở parent, bao gồm trigger job chờ child, thất bại |

Điểm quan trọng là phải phân biệt **tạo được pipeline con** với **pipeline con hoàn thành thành công**. Nếu không cấu hình strategy chờ, trigger job có thể kết thúc ngay sau khi child pipeline được tạo; pipeline cha khi đó không tự động phản ánh lỗi xảy ra muộn hơn trong child pipeline.

## 2. Dùng `strategy` để nhận kết quả child pipeline

Trong trigger job, `trigger:strategy` quyết định trigger job có chờ downstream pipeline hay không và cách trạng thái downstream được phản ánh về parent.

### Không khai báo strategy

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
```

Không có strategy chờ, trigger job thường thành công khi child pipeline được tạo. Parent pipeline có thể tiếp tục sang stage tiếp theo trong khi child pipeline vẫn đang chạy. Cấu hình này phù hợp khi parent chỉ có nhiệm vụ khởi chạy công việc bất đồng bộ và không cần quyết định dựa trên kết quả của child ngay trong cùng luồng.

Nếu parent phải chặn publish/deploy cho tới khi child pipeline hoàn tất, cần chọn strategy chờ phù hợp.

### `strategy: mirror`

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
```

`mirror` chờ downstream pipeline hoàn tất và phản ánh trạng thái của nó vào trigger job. Trigger job có trạng thái tương ứng với child pipeline, giúp stage tiếp theo của parent chỉ đi tiếp sau khi child pipeline kết thúc.

`mirror` được hỗ trợ từ GitLab 18.2. Đây là lựa chọn nên ưu tiên khi phiên bản GitLab của tổ chức hỗ trợ vì nó phản ánh trạng thái downstream chính xác hơn, bao gồm các tình huống manual job đang chặn pipeline.

### `strategy: depend`

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: depend
```

`depend` cũng chờ downstream pipeline hoàn tất trước khi đánh dấu trigger job thành công hoặc thất bại. Đây là cơ chế cũ hơn. GitLab không khuyến nghị dùng `depend` cho cấu hình mới khi có thể dùng `mirror`, vì cách xử lý một số trạng thái manual job và trạng thái downstream có thể không phản ánh chính xác như mong muốn.

### So sánh

| Cấu hình | Parent chờ child? | Kết quả child có ảnh hưởng trigger job? | Khi dùng |
| --- | --- | --- | --- |
| Không có strategy | Không chờ child hoàn tất | Không theo kết quả cuối của child | Chỉ cần khởi chạy downstream bất đồng bộ |
| `strategy: depend` | Có | Có, nhưng có giới hạn với một số trạng thái manual | Tương thích cấu hình cũ |
| `strategy: mirror` | Có | Có, phản ánh trạng thái downstream | Lựa chọn ưu tiên trên GitLab 18.2+ |

Hãy kiểm tra phiên bản GitLab của instance trước khi dùng `mirror`. Nếu instance chưa hỗ trợ, dùng `depend` và kiểm tra kỹ hành vi manual job, hoặc thiết kế quy trình tương thích với phiên bản đang chạy.

## 3. Hủy pipeline cha và pipeline con

Khi người dùng hủy parent pipeline trong giao diện GitLab hoặc qua API, các job đang chạy của parent được yêu cầu dừng. Với quan hệ parent-child, việc hủy parent pipeline cũng hủy các child pipeline thuộc chuỗi đó. Runner cần thời gian xử lý tín hiệu dừng; một tiến trình bị treo hoặc executor không phản hồi có thể không kết thúc ngay lập tức.

Khi child pipeline bị hủy trực tiếp, trạng thái downstream được phản ánh về trigger job nếu trigger job đang chờ bằng `strategy: mirror` hoặc `depend`. Nếu parent không chờ child, trigger job có thể đã hoàn tất trước đó và không còn phản ánh trạng thái hủy xảy ra sau này.

Trước khi hủy, hãy xác định:

- Pipeline nào đang chạy: parent, child hay pipeline độc lập.
- Child pipeline nào thuộc parent đang được chọn.
- Có job deploy hoặc thao tác ghi dữ liệu bên ngoài đang chạy không.
- Job đã được đánh dấu `interruptible` hay không.
- Việc hủy có thể để lại trạng thái triển khai dở dang hoặc tài nguyên tạm cần dọn không.

Hủy pipeline không phải là rollback. Nếu một job đã cập nhật hệ thống bên ngoài trước khi nhận tín hiệu dừng, thao tác đó có thể đã có hiệu lực. Cần quy trình rollback hoặc reconciliation riêng để đưa hệ thống về trạng thái mong muốn.

## 4. Hủy job an toàn với `interruptible`

`interruptible` xác định job có thể bị hủy khi GitLab tự động hủy pipeline dư thừa trong một số tình huống, chẳng hạn có commit mới trên cùng ref và cấu hình auto-cancel cho phép.

Job test/lint thường phù hợp với `interruptible: true`:

```yaml
unit_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/run-tests.sh
```

Job deploy có thể cần `interruptible: false` để tránh bị tự động dừng giữa lúc cập nhật môi trường:

```yaml
deploy_staging:
  stage: deploy
  interruptible: false
  environment:
    name: staging
  script:
    - ./ci/deploy-staging.sh
```

`interruptible: false` không ngăn người có quyền chủ động hủy pipeline; nó chủ yếu ảnh hưởng hành vi auto-cancel redundant pipeline. Nếu deployment bị hủy thủ công, vẫn cần kiểm tra trạng thái hệ thống đích.

Đặt `interruptible: true` chỉ khi job có thể dừng an toàn hoặc có khả năng chạy lại mà không làm hỏng dữ liệu. Job tạo báo cáo tạm hoặc chạy test thường phù hợp. Job publish package, migrate database hoặc cập nhật production cần được đánh giá kỹ.

## 5. Tự động hủy pipeline dư thừa khi có commit mới

Khi developer push nhiều commit liên tiếp, pipeline cũ có thể vẫn chạy dù một pipeline mới đã được tạo. GitLab hỗ trợ `workflow:auto_cancel:on_new_commit` để quản lý tình huống này.

Ví dụ:

```yaml
workflow:
  auto_cancel:
    on_new_commit: interruptible

stages:
  - test
  - child
  - deploy

fast_tests:
  stage: test
  interruptible: true
  script:
    - ./ci/test-fast.sh

deploy_staging:
  stage: deploy
  interruptible: false
  script:
    - ./ci/deploy-staging.sh
```

Các chế độ chính:

| Giá trị | Hành vi khái quát |
| --- | --- |
| `conservative` | Chế độ mặc định trong nhiều cấu hình: chỉ hủy pipeline cũ khi chưa có job không interruptible bắt đầu chạy |
| `interruptible` | Hủy các job interruptible của pipeline cũ khi có pipeline mới; job non-interruptible có thể tiếp tục |
| `none` | Tắt auto-cancel do commit mới |

Nếu child pipeline có cấu hình riêng, cần kiểm tra hành vi auto-cancel trên cả parent và child theo phiên bản GitLab đang dùng. Đừng giả định một job `interruptible: true` sẽ tự động làm mọi pipeline con bị hủy trong mọi cách cấu hình.

## 6. Hủy các job còn lại sau khi có lỗi

Một pipeline có thể tiếp tục chạy các job khác sau khi một job thất bại, tùy stage, `needs`, `when`, `allow_failure` và cấu hình pipeline. Với pipeline có nhiều nhánh công việc tốn tài nguyên, có thể muốn dừng các job đang chạy khi một lỗi bắt buộc đã làm cho kết quả cuối cùng không thể thành công.

GitLab hỗ trợ `workflow:auto_cancel:on_job_failure` ở các phiên bản có tính năng này:

```yaml
workflow:
  auto_cancel:
    on_job_failure: all
```

`all` yêu cầu GitLab hủy các job đang chạy trong pipeline khi một job thất bại. Có thể dùng `none` để không áp dụng hành vi auto-cancel này. Hãy xác minh phiên bản GitLab và thử nghiệm trong project sandbox trước khi bật, đặc biệt với pipeline có job cleanup, upload artifact hoặc bước có side effect.

Auto-cancel do job failure không thay thế xử lý lỗi trong script. Nếu job đã tạo tài nguyên tạm hoặc bắt đầu một thao tác bên ngoài, cần cơ chế cleanup/rollback phù hợp. Job bị hủy có thể không chạy hết `script`; không dựa vào một lệnh cleanup ở cuối script như cơ chế duy nhất.

## 7. Retry job khi lỗi có thể phục hồi

Retry chạy lại một job sau khi job thất bại. Đây là cách hữu ích cho lỗi hạ tầng tạm thời, ví dụ runner gặp sự cố hoặc kết nối API của GitLab bị gián đoạn. Retry không sửa được lỗi logic trong code, test thất bại ổn định hoặc cấu hình sai.

Ví dụ retry tối đa hai lần khi runner gặp lỗi hệ thống:

```yaml
integration_tests:
  stage: test
  script:
    - ./ci/integration-tests.sh
  retry:
    max: 2
    when:
      - runner_system_failure
      - stuck_or_timeout_failure
```

`max: 2` là số lần retry tối đa sau lần chạy đầu tiên. `when` giới hạn loại lỗi được retry. Các tên failure reason cần được hỗ trợ bởi phiên bản GitLab đang dùng.

Không nên cấu hình retry rộng cho mọi `script_failure` nếu script có thể thất bại vì test hoặc lỗi ứng dụng. Việc chạy lại không làm thay đổi nguyên nhân; nó chỉ tiêu tốn thêm tài nguyên và có thể che khuất lỗi không ổn định.

### Chọn lỗi nào được retry

| Nhóm lỗi | Retry tự động? | Lý do |
| --- | --- | --- |
| Runner system failure | Thường phù hợp | Runner hoặc executor có thể gặp sự cố tạm thời |
| Stuck/timeout do hạ tầng | Có thể phù hợp sau khi xác định nguyên nhân | Có thể do runner quá tải hoặc scheduler tạm thời |
| API/network transient failure | Có thể phù hợp nếu thao tác an toàn | Dịch vụ ngoài có thể phục hồi |
| Unit test thất bại do assertion | Thường không | Đây thường là lỗi sản phẩm hoặc test |
| Compile error hoặc YAML invalid | Không | Cần sửa code/cấu hình |
| Security/quality gate thất bại | Không tự retry để bỏ qua finding | Cần xử lý vi phạm hoặc ngoại lệ có duyệt |
| Deploy thất bại sau khi đã ghi một phần | Chỉ khi thao tác idempotent và có kiểm soát | Retry có thể tạo side effect trùng lặp |

## 8. Retry job bên trong child pipeline

Job trong child pipeline có thể khai báo retry như job thông thường:

```yaml
# services/api/.gitlab-ci.yml
stages:
  - test

api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  retry:
    max: 2
    when:
      - runner_system_failure
```

Nếu job thất bại vì runner system failure, GitLab thử lại job theo policy. Khi retry hoàn tất, trạng thái child pipeline được xác định lại theo kết quả các job và các điều kiện bắt buộc còn lại.

Người vận hành cũng có thể retry một job thất bại từ giao diện GitLab nếu có quyền. Retry một job chỉ chạy lại job được chọn; nó không mặc nhiên chạy lại tất cả job thành công trước đó. Nếu job cần artifact từ job trước đã hết hạn hoặc không còn khả dụng, retry có thể thất bại vì thiếu đầu vào. Khi đó, cần chạy lại job tạo artifact hoặc tạo lại pipeline con theo đúng quy trình.

Sau khi retry job trong child pipeline, kiểm tra:

- Job mới có chạy trên đúng commit và đúng cấu hình không.
- Artifact/report đầu vào còn khả dụng và thuộc đúng pipeline không.
- Trigger job của parent đã phản ánh trạng thái downstream chưa.
- Parent pipeline có cần tiếp tục/retry bridge job hoặc tạo pipeline mới theo trạng thái hiện tại không.

Không giả định mọi trạng thái parent tự phục hồi giống nhau sau khi retry job ở child; hãy xác nhận bridge job và pipeline cha trên phiên bản GitLab thực tế.

## 9. Retry trigger job và tạo lại child pipeline

Trigger job khác với job test thông thường. Nó tạo một downstream pipeline. Khi retry trigger/bridge job, GitLab có thể tạo một downstream pipeline mới, không chỉ tiếp tục child pipeline cũ. Vì vậy, trước khi retry bridge job, hãy kiểm tra child pipeline hiện có và side effect đã xảy ra.

Ví dụ parent:

```yaml
trigger_api:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
```

Nếu child pipeline đã chạy deploy hoặc publish trước khi thất bại, retry bridge job có thể khởi chạy một lượt downstream mới. Trước khi thực hiện, xác định:

1. Child pipeline trước đã chạy đến job nào.
2. Artifact/package đã được publish chưa.
3. Hệ thống đích đã được cập nhật một phần hay chưa.
4. Lần chạy mới có thể lặp migration, release hoặc thao tác ghi dữ liệu không.
5. Có cần rollback hoặc dọn trạng thái trước khi chạy lại không.

Với lỗi chỉ nằm ở một job test trong child pipeline, retry chính job đó thường ít tốn tài nguyên hơn việc tạo lại toàn bộ child pipeline. Với lỗi cấu hình hoặc đầu vào của cả child pipeline, tạo pipeline mới sau khi sửa nguyên nhân có thể phù hợp hơn.

## 10. Xử lý lỗi một phần khi có nhiều child pipeline

Một parent pipeline có thể kích hoạt nhiều child pipeline song song. Có trường hợp một dịch vụ test thành công nhưng dịch vụ khác thất bại. Cần xác định child nào là bắt buộc và child nào có thể thất bại mà không chặn toàn bộ release.

Ví dụ:

```yaml
stages:
  - child
  - release

api_pipeline:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

docs_pipeline:
  stage: child
  trigger:
    include:
      - local: docs/.gitlab-ci.yml
    strategy: mirror
  allow_failure: true

release_bundle:
  stage: release
  script:
    - ./ci/package-release.sh
```

Trong ví dụ:

- `api_pipeline` là child pipeline bắt buộc. Nếu child thất bại, trigger job thất bại và release không được chạy.
- `docs_pipeline` là child pipeline tùy chọn. `allow_failure: true` cho phép parent tiếp tục dù child này thất bại.
- `release_bundle` nằm ở stage sau nên chờ các trigger job trong stage `child` hoàn tất; lỗi của bridge tùy chọn được cho phép theo `allow_failure`.

Chỉ đặt `allow_failure: true` cho child pipeline thực sự tùy chọn. Nếu test, scan hoặc kiểm tra bảo mật là điều kiện bắt buộc, không biến bridge job thành optional để pipeline cha xanh khi child thất bại.

### Bảng quyết định lỗi một phần

| Kết quả child | Vai trò | Cách xử lý parent |
| --- | --- | --- |
| Child thành công | Bắt buộc | Cho phép stage sau tiếp tục |
| Child thất bại | Bắt buộc | Parent thất bại; dừng release/deploy |
| Child thất bại | Tùy chọn | Có thể tiếp tục nếu bridge job `allow_failure: true` và rủi ro đã được chấp nhận |
| Child bị hủy | Bắt buộc | Xem như chưa hoàn thành; không phát hành |
| Child bị hủy | Tùy chọn | Chỉ tiếp tục nếu quy trình cho phép bỏ qua kết quả đó |
| Child chưa được tạo | Bắt buộc | Trigger job thất bại hoặc gate phải phát hiện thiếu pipeline |

Không nên chỉ đếm số child pipeline thành công. Cần kiểm tra từng child theo vai trò và điều kiện bắt buộc. Ví dụ API pipeline thành công không bù được cho security scan bắt buộc đã thất bại.

## 11. Phân biệt job thất bại được cho phép với lỗi pipeline

Trong child pipeline, job có `allow_failure: true` có thể thất bại nhưng không làm pipeline con thất bại theo cách thông thường. Khi đó, child pipeline có thể hoàn tất thành công và trigger job mirror trạng thái thành công.

Ví dụ job cảnh báo tùy chọn:

```yaml
non_blocking_lint:
  stage: quality
  script:
    - ./ci/experimental-lint.sh
  allow_failure: true
```

Đây là lựa chọn cho kiểm tra thử nghiệm hoặc cảnh báo không bắt buộc. Không áp dụng cho test, security gate hoặc kiểm tra phát hành mà tổ chức yêu cầu phải đạt.

Lưu ý rằng `allow_failure` có thể được đặt ở trigger job trong parent hoặc ở job bên trong child. Hai vị trí có ý nghĩa khác nhau:

- `allow_failure` trong child áp dụng cho job đó và ảnh hưởng cách child pipeline tổng hợp trạng thái.
- `allow_failure` trên trigger job quyết định parent có chấp nhận thất bại của downstream bridge hay không.

Hãy đặt đúng nơi theo chính sách. Không dùng `allow_failure` trên bridge như cách che một lỗi child pipeline bắt buộc.

## 12. Manual jobs trong child pipeline và trạng thái chờ

Child pipeline có thể chứa manual job, ví dụ bước deploy staging hoặc phê duyệt release. Với `strategy: mirror`, trigger job phản ánh trạng thái downstream, bao gồm trạng thái chờ manual job nếu đó là bước blocking. Parent pipeline có thể tiếp tục ở trạng thái chờ cho tới khi manual job được thực hiện hoặc pipeline bị hủy.

Ví dụ:

```yaml
deploy_staging:
  stage: deploy
  script:
    - ./ci/deploy-staging.sh
  when: manual
  allow_failure: false
```

`allow_failure: false` làm manual job trở thành bước blocking. Nếu manual job có `allow_failure: true`, nó có thể là bước tùy chọn và child pipeline có thể được xem là thành công dù người dùng chưa chạy bước đó.

`strategy: depend` có thể xử lý trạng thái manual khác với `mirror`; đây là một lý do GitLab khuyến nghị `mirror` khi phiên bản hỗ trợ. Hãy thử các tình huống pending, play, cancel và failure trong project sandbox trước khi áp dụng cho quy trình phát hành.

## 13. Retry và side effect: bảo đảm tính idempotent

Retry an toàn nhất khi chạy lại cùng một job không tạo ra tác động trùng lặp. Một thao tác idempotent có thể được thực hiện nhiều lần mà trạng thái cuối cùng vẫn đúng như khi thực hiện một lần.

Ví dụ:

- Chạy unit test có thể retry vì thông thường không thay đổi hệ thống bên ngoài.
- Build artifact vào thư mục job riêng có thể chạy lại nếu output được tạo mới và định danh theo commit.
- Upload package cần kiểm soát version và checksum để tránh ghi đè package không mong muốn.
- Deploy cần kiểm tra trạng thái hiện tại, dùng release ID/idempotency key và có cơ chế rollback.
- Database migration cần thiết kế an toàn khi chạy lại; không tự động retry nếu migration có thể chạy một phần.

Ví dụ dùng `resource_group` để tuần tự hóa deploy:

```yaml
deploy_production:
  stage: deploy
  resource_group: production
  interruptible: false
  environment:
    name: production
  script:
    - ./ci/deploy-idempotently.sh "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

`resource_group` giúp tránh nhiều job cùng lúc thao tác trên một resource production. Script deploy vẫn cần xử lý việc chạy lại an toàn; `resource_group` không tự tạo rollback hoặc idempotency.

Không retry tự động một deploy chỉ vì timeout nếu chưa biết hệ thống đích đã nhận lệnh hay chưa. Timeout có thể xảy ra sau khi deploy thành công nhưng trước khi runner nhận phản hồi. Hãy truy vấn trạng thái release trước khi gửi lệnh lần nữa.

## 14. Cleanup khi pipeline bị hủy hoặc thất bại

Pipeline con có thể tạo tài nguyên tạm như namespace test, preview environment, database tạm, cloud resource hoặc package staging. Nếu pipeline bị hủy giữa chừng, bước cleanup ở cuối script có thể không chạy.

Thiết kế cleanup nên:

- Có thể chạy độc lập sau khi pipeline thất bại hoặc bị hủy.
- Nhận định danh tài nguyên từ pipeline/job ID để tránh xóa nhầm tài nguyên khác.
- Có timeout và retry riêng phù hợp với API cleanup.
- Không cần production secret nếu tài nguyên thuộc môi trường thử nghiệm.
- Ghi log kết quả và tạo cảnh báo khi cleanup không hoàn tất.
- Có TTL hoặc cơ chế dọn rác định kỳ cho tài nguyên tạm bị bỏ sót.

Job cleanup có thể dùng `when: always` trong cùng pipeline để chạy sau trạng thái thành công/thất bại, nhưng vẫn không bảo đảm chạy được nếu pipeline bị hủy đột ngột, runner mất kết nối hoặc job không được tạo. Với tài nguyên bên ngoài, nên có cơ chế dọn dẹp độc lập dựa trên label/owner/expiration.

## 15. Ví dụ tổng hợp: child pipeline bắt buộc và tùy chọn

Pipeline cha:

```yaml
stages:
  - validate
  - child
  - release

validate_parent:
  stage: validate
  script:
    - ./ci/validate-root-config.sh

api_child:
  stage: child
  trigger:
    include:
      - local: services/api/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

web_child:
  stage: child
  trigger:
    include:
      - local: services/web/.gitlab-ci.yml
    strategy: mirror
  allow_failure: false

docs_child:
  stage: child
  trigger:
    include:
      - local: docs/.gitlab-ci.yml
    strategy: mirror
  allow_failure: true

release:
  stage: release
  script:
    - ./ci/create-release.sh
  interruptible: false
```

Trong ví dụ, API và Web là hai child pipeline bắt buộc; Docs là tùy chọn. Hai pipeline bắt buộc chạy song song. `release` chỉ chạy khi hai bridge job bắt buộc thành công. Docs có thể thất bại mà không chặn release theo policy đã chọn.

Child pipeline API:

```yaml
stages:
  - test
  - package

api_tests:
  stage: test
  script:
    - ./ci/test-api.sh
  retry:
    max: 2
    when:
      - runner_system_failure
  interruptible: true

api_package:
  stage: package
  script:
    - ./ci/package-api.sh
  artifacts:
    paths:
      - dist/api/
    expire_in: 1 week
```

Child pipeline Web có thể dùng cấu trúc tương tự. Nếu `api_tests` thất bại vì lỗi runner, GitLab retry theo policy. Nếu test thất bại do assertion, job thất bại và bridge `api_child` truyền lỗi về parent vì dùng `strategy: mirror`; release bị chặn.

## 16. Quy trình điều tra khi parent và child có trạng thái khác nhau

Khi parent pipeline hiển thị trạng thái không mong đợi, hãy kiểm tra theo thứ tự:

1. Mở parent pipeline và xác định trigger job liên quan.
2. Kiểm tra trigger job có `strategy: mirror`, `depend` hay không có strategy.
3. Mở child pipeline từ liên kết downstream của trigger job.
4. Xác định job nào thất bại, bị retry, bị skip, bị manual hoặc bị cancel.
5. Kiểm tra `allow_failure` ở job con và trigger job.
6. Kiểm tra `rules` để xác nhận job bắt buộc có được tạo trong child pipeline không.
7. Xác định pipeline bị hủy thủ công, do auto-cancel, timeout hay do một job thất bại.
8. Kiểm tra retry có tạo child pipeline mới hay chỉ retry job cũ.
9. Xác minh side effect đã xảy ra trước khi retry hoặc deploy lại.
10. Chỉ tiếp tục release khi tất cả child pipeline bắt buộc có trạng thái đạt theo policy.

Không kết luận parent thành công chỉ vì trigger job màu xanh nếu trigger job không chờ child hoàn tất. Mở downstream pipeline và kiểm tra trạng thái cuối cùng.

## 17. Các lỗi vận hành thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng xử lý |
| --- | --- | --- |
| Parent thành công nhưng child thất bại | Trigger job không dùng strategy chờ | Dùng `strategy: mirror` hoặc xử lý downstream bất đồng bộ bằng cơ chế riêng |
| Parent chờ mãi | Child có manual blocking job hoặc job chưa được runner nhận | Kiểm tra downstream job, runner và trạng thái manual |
| Child bị cancel nhưng parent không phản ánh | Bridge job đã kết thúc trước khi child hoàn tất hoặc dùng strategy không chờ | Kiểm tra strategy và trạng thái downstream |
| Retry bridge tạo công việc lặp | Retry trigger job khởi tạo child pipeline mới | Kiểm tra child cũ và side effect trước khi retry bridge |
| Job test thất bại lặp lại | Lỗi sản phẩm/test bị retry như lỗi hạ tầng | Thu hẹp `retry:when`; sửa nguyên nhân test |
| Pipeline cũ vẫn chạy sau commit mới | Auto-cancel chưa bật hoặc job non-interruptible | Kiểm tra `workflow:auto_cancel` và `interruptible` |
| Deploy bị dừng giữa chừng | Job bị cancel hoặc runner mất kết nối | Kiểm tra trạng thái hệ thống đích và chạy reconciliation/rollback |
| Release chạy dù child tùy chọn thất bại | Bridge có `allow_failure: true` | Xác nhận child đó thực sự tùy chọn và ghi nhận rủi ro |
| Release chạy dù child bắt buộc không được tạo | `rules` loại job hoặc dependency optional | Bảo đảm trigger job bắt buộc luôn xuất hiện trong pipeline release |
| Cleanup không hoàn tất | Pipeline bị hủy trước job cleanup hoặc runner không hoạt động | Dùng cleanup độc lập và TTL cho tài nguyên tạm |

## Checklist hoàn thành

- [ ] Phân biệt tạo child pipeline với chờ child pipeline hoàn tất.
- [ ] Biết dùng `strategy: mirror` và hiểu giới hạn phiên bản; nhận biết `depend` là cơ chế cũ.
- [ ] Hiểu hủy parent ảnh hưởng child pipeline trong chuỗi parent-child.
- [ ] Dùng `interruptible` cho job có thể dừng an toàn.
- [ ] Cấu hình `workflow:auto_cancel` theo chính sách commit mới/job thất bại.
- [ ] Retry có chọn lọc cho lỗi hạ tầng có thể phục hồi.
- [ ] Phân biệt retry job trong child với retry trigger job tạo child pipeline mới.
- [ ] Đánh dấu child pipeline bắt buộc và tùy chọn bằng `allow_failure` đúng chỗ.
- [ ] Kiểm tra manual job và trạng thái bridge khi dùng child pipeline.
- [ ] Thiết kế deploy idempotent, serialize bằng `resource_group` khi cần.
- [ ] Có cleanup/rollback cho tài nguyên được tạo trước khi pipeline bị hủy.
- [ ] Xác minh trạng thái cuối của tất cả child pipeline bắt buộc trước release.

Khi xác định rõ child pipeline nào bắt buộc, job nào có thể retry và thao tác nào có thể hủy an toàn, pipeline phân cấp sẽ xử lý được lỗi một phần mà vẫn giữ trạng thái phát hành trung thực và tránh lặp side effect ngoài ý muốn.
