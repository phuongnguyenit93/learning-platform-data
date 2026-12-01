# Thay thế cấu hình lỗi thời dựa trên phiên bản GitLab đang dùng

## Mục tiêu

Sau bài này, bạn có thể rà soát một cấu hình CI/CD cũ, xác định keyword hoặc hành vi nào đã deprecated, bị loại bỏ hoặc chỉ khả dụng từ một phiên bản nhất định, rồi thay thế theo khả năng của GitLab instance đang chạy. Bạn sẽ biết cách kiểm tra phiên bản GitLab và Runner, tra lịch sử tính năng, chuyển các cấu hình thường gặp sang cú pháp mới, kiểm thử hành vi trước khi rollout và giữ phương án quay lui.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Cấu hình CI/CD tồn tại qua nhiều lần nâng cấp GitLab. Một cú pháp vẫn được chấp nhận để tương thích ngược có thể đã không còn được khuyến nghị; một cú pháp mới trên tài liệu hiện hành có thể chưa có trong instance cũ hoặc còn phụ thuộc feature flag, tier hay loại triển khai.

## Phân biệt các trạng thái của cấu hình

Trước khi sửa, xác định chính xác trạng thái của tính năng. Những trạng thái này không đồng nghĩa:

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Supported/current | Được tài liệu phiên bản đang chạy hỗ trợ và còn được khuyến nghị. | Tiếp tục dùng; vẫn kiểm tra điều kiện và hành vi. |
| Deprecated | Vẫn có thể hoạt động để tương thích, nhưng không còn được khuyến nghị và có thể bị loại bỏ trong bản sau. | Lập kế hoạch thay thế trước mốc removal; không mặc định rằng nó đã hỏng ngay. |
| Removed | Không còn được phiên bản đó hỗ trợ. | Phải dùng giải pháp thay thế tương thích; cú pháp cũ có thể khiến pipeline lỗi hoặc không tạo job. |
| Feature-flagged | Chỉ hoạt động khi feature flag được bật hoặc rollout tới instance. | Kiểm tra trạng thái flag và phạm vi bật; không dựa vào tính năng khi chưa được bảo đảm. |
| Tier/Offering-limited | Chỉ có ở một số tier hoặc GitLab.com, Self-Managed hay Dedicated. | Xác minh đúng subscription và loại triển khai. |
| Behavior changed | Keyword vẫn tồn tại nhưng mặc định, cách diễn giải hoặc kết quả đã đổi. | So sánh hành vi trước/sau; không chỉ kiểm tra cú pháp. |

GitLab mô tả deprecated keywords là các keyword vẫn có thể dùng để duy trì tương thích ngược nhưng có thể được lên lịch loại bỏ trong một major milestone. Trang deprecations cũng lưu ý GitLab.com có thể triển khai removal trong tháng trước bản phát hành. Vì vậy, cần kiểm tra cả ngày hiệu lực và deployment type của instance. [Deprecated keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/) · [Deprecations and removals by version](https://docs.gitlab.com/update/deprecations/)

## Xác định phiên bản GitLab và Runner

Đừng lấy phiên bản trên tài liệu mới nhất làm phiên bản của project. Trước khi chọn cú pháp mới, hãy xác định:

- GitLab instance đang dùng phiên bản nào, gồm cả minor và patch.
- Instance là GitLab.com, Self-Managed hay Dedicated.
- Tier/subscription và feature flags liên quan.
- GitLab Runner version của từng runner pool đang chạy pipeline.
- Executor và image/toolchain có yêu cầu riêng hay không.

Với GitLab Self-Managed hoặc Dedicated, người dùng đã đăng nhập có thể mở **Help > Help** ở cuối sidebar; phiên bản hiển thị ở đầu trang. Với GitLab.com, xem trang `https://gitlab.com/help`. [Find the GitLab version](https://docs.gitlab.com/user/version/)

Runner có phiên bản riêng. GitLab khuyến nghị giữ major.minor của GitLab Runner trùng với major.minor của GitLab instance và cập nhật patch release. Runner cũ hơn vẫn có thể hoạt động, nhưng tính năng mới có thể không dùng được hoặc không ổn định khi lệch phiên bản; một số tính năng minor mới yêu cầu Runner cùng minor. [GitLab Runner versions](https://docs.gitlab.com/runner/)

Ví dụ, việc GitLab server chấp nhận một keyword mới không chứng minh mọi runner pool đã có khả năng thực thi đúng. Khi thay cấu hình, kiểm tra cả parser phía GitLab lẫn khả năng runtime của Runner.

## Nguồn tra cứu theo thứ tự

Với mỗi keyword hoặc tính năng cần thay, tra cứu theo thứ tự sau:

1. **Deprecated keywords:** kiểm tra keyword có còn được khuyến nghị hay đã deprecated.
2. **Deprecations and removals by version:** tìm phiên bản deprecated, phiên bản dự kiến/đã removal và hướng thay thế.
3. **Release notes và upgrade notes:** xác định thay đổi trong từng phiên bản trên đường nâng cấp của instance.
4. **CI/CD YAML syntax reference:** xem cú pháp hiện hành, phần History, phiên bản giới thiệu, thay đổi và feature flag.
5. **Feature support và tier:** xác nhận tính năng khả dụng trên đúng offering/tier và trạng thái maturity.
6. **Archived documentation:** nếu keyword đã bị loại bỏ, dùng tài liệu archive để hiểu hành vi cũ trước khi thay.

Trang release notes được nhóm theo major/minor; trang deprecations có liên kết tới upgrade notes và RSS breaking changes. Không chỉ đọc trang keyword hiện hành: phần History thường ghi phiên bản giới thiệu hoặc thay đổi quan trọng. [GitLab release notes](https://docs.gitlab.com/releases/) · [CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/) · [Feature development stages](https://docs.gitlab.com/policy/development_stages_support/)

## Lập bảng tương thích trước khi sửa

Với mỗi cấu hình cũ, ghi lại:

| Trường | Câu hỏi cần trả lời |
| --- | --- |
| Vị trí | File chính, file include, component hay template nào khai báo? |
| Cú pháp cũ | Keyword và giá trị thực tế đang dùng là gì? |
| Phiên bản | Được giới thiệu, deprecated hoặc removed từ phiên bản nào? |
| Phạm vi | Áp dụng cho GitLab.com, Self-Managed, Dedicated và tier nào? |
| Cú pháp mới | Keyword hoặc cơ chế thay thế là gì? |
| Khác biệt hành vi | Thứ tự rule, default, pipeline source, artifact hoặc quyền có thay đổi không? |
| Kiểm thử | Những pipeline source, branch, tag, environment và runner nào phải được kiểm tra? |
| Kế hoạch | Ai review, khi nào rollout và cách quay lui? |

Không thay mọi lần xuất hiện của một chuỗi bằng tìm/replace toàn cục. Cùng một từ có thể là tên biến, tên job hoặc giá trị script, không phải keyword CI/CD. Chỉ sửa đúng cấu trúc YAML và kiểm tra cấu hình đã merge sau `include`/`extends`.

## Thay `only` và `except` bằng `rules`

`only` và `except`, bao gồm các dạng `only:refs`, `only:variables`, `only:changes`, `only:kubernetes` và các dạng `except` tương ứng, đã deprecated. GitLab khuyến nghị dùng `rules`. Tuy nhiên, chuyển đổi cần giữ nguyên tập pipeline được phép chạy.

### Ví dụ: branch pipeline trừ default branch

Cấu hình cũ:

```yaml
test_feature_branch:
  stage: test
  script:
    - ./ci/test.sh
  only:
    - branches
  except:
    - main
```

Có thể chuyển thành:

```yaml
test_feature_branch:
  stage: test
  script:
    - ./ci/test.sh
  rules:
    - if: '$CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
    - when: never
```

Điều kiện này chọn pipeline có branch khác default branch. Cần chú ý: pipeline schedule chạy trên một branch cụ thể, vì vậy `only: branches` cũ cũng có thể bao gồm schedule. Biểu thức trên cũng chọn schedule nếu có `CI_COMMIT_BRANCH`. Nếu ý định thực sự là chỉ chạy khi push, hãy thêm điều kiện nguồn:

```yaml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH && $CI_COMMIT_BRANCH != $CI_DEFAULT_BRANCH'
    - when: never
```

Đây là thay đổi hành vi có chủ đích nếu trước đó schedule được phép chạy. Hãy xác nhận yêu cầu của project trước khi chọn một trong hai mẫu.

### Ví dụ: chỉ chạy trong merge request pipeline

Cấu hình cũ:

```yaml
mr_checks:
  script:
    - ./ci/check.sh
  only:
    - merge_requests
```

Cấu hình mới:

```yaml
mr_checks:
  script:
    - ./ci/check.sh
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - when: never
```

`CI_PIPELINE_SOURCE` giúp phân biệt merge request pipeline với branch pipeline. Đừng thay bằng điều kiện tên branch nếu mục tiêu là nhận diện đúng nguồn pipeline.

### Quy tắc quan trọng khi chuyển sang `rules`

- Các mục trong mảng `rules` được xét theo thứ tự; rule đầu tiên khớp sẽ quyết định job được thêm và các thuộc tính như `when`, `allow_failure`, `variables` hoặc `needs`.
- Nhiều điều kiện trong cùng một rule, như `if`, `changes` và `exists`, phải cùng thỏa mãn.
- Nhiều rule riêng biệt thường biểu diễn các trường hợp thay thế nhau; hãy viết thứ tự rõ ràng và có fallback `when: never` khi cần.
- Nếu job không có `only`, `except` hoặc `rules`, GitLab có hành vi mặc định tương đương branch và tag; đừng để việc xóa keyword làm thay đổi tập pipeline ngoài dự kiến.
- `workflow:rules` quyết định có tạo pipeline hay không; `job rules` quyết định job có được đưa vào pipeline đã tạo hay không.

### Chuyển `only:changes` sang `rules:changes`

Cấu hình cũ:

```yaml
build_docs:
  script:
    - ./ci/build-docs.sh
  only:
    refs:
      - branches
    changes:
      - docs/**/*
      - mkdocs.yml
```

Cấu hình mới cho branch pipeline:

```yaml
build_docs:
  script:
    - ./ci/build-docs.sh
  rules:
    - if: '$CI_COMMIT_BRANCH'
      changes:
        paths:
          - docs/**/*
          - mkdocs.yml
    - when: never
```

`rules:changes` có quy tắc so sánh khác nhau theo pipeline source và commit base. Với pipeline không có push/MR diff phù hợp, điều kiện changes có thể được đánh giá là đúng nếu không chỉ rõ `compare_to`. Nếu project chạy schedule, web, trigger hoặc pipeline API, hãy thêm điều kiện nguồn và chọn `compare_to` phù hợp khi cần. Thử cả trường hợp có file thay đổi và không có file thay đổi.

### Chuyển `only:kubernetes` sang biến predefined

Cấu hình cũ:

```yaml
deploy:
  script:
    - ./ci/deploy.sh
  only:
    kubernetes: active
```

Cấu hình mới:

```yaml
deploy:
  script:
    - ./ci/deploy.sh
  rules:
    - if: '$CI_KUBERNETES_ACTIVE == "true"'
    - when: never
```

Biến `CI_KUBERNETES_ACTIVE` phản ánh trạng thái Kubernetes integration theo tài liệu GitLab. Xác minh biến có giá trị trong đúng loại project/instance đang dùng trước khi rollout.

## Chuyển keyword toàn cục sang `default`

Việc khai báo toàn cục các keyword `image`, `services`, `cache`, `before_script` và `after_script` đã deprecated. Dùng `default` để đặt cấu hình mặc định cho job.

Cấu hình cũ:

```yaml
image: node:22-alpine
services:
  - name: postgres:16
before_script:
  - npm ci
cache:
  paths:
    - .npm/
after_script:
  - rm -rf .tmp/

test:
  script:
    - npm test
```

Cấu hình mới:

```yaml
default:
  image: node:22-alpine
  services:
    - name: postgres:16
  before_script:
    - npm ci
  cache:
    paths:
      - .npm/
  after_script:
    - rm -rf .tmp/

test:
  script:
    - npm test
```

Điểm cần kiểm tra: cấu hình `default` được sao chép vào job nếu job chưa khai báo keyword đó. Nó không merge sâu với keyword cùng loại ở job. Nếu job có `image`, `services`, `cache`, `before_script` hoặc `after_script` riêng, giá trị ở job sẽ thay thế default tương ứng. Vì vậy, một job có `before_script` riêng có thể không còn chạy lệnh `npm ci` từ default.

Ví dụ giữ cả lệnh chung và riêng:

```yaml
default:
  before_script:
    - ./ci/setup-common.sh

test:
  before_script:
    - ./ci/setup-test-data.sh
  script:
    - npm test
```

Trong cấu hình trên, `test` không tự động nhận `setup-common.sh`. Nếu cần cả hai, khai báo cả hai lệnh ở job hoặc dùng YAML anchors/template theo cách có thể đọc và kiểm tra rõ ràng.

## Chuyển GitLab Pages sang `pages.publish`

Keyword `publish` ở cấp job và tên job `pages` đã deprecated cho GitLab Pages. Dùng keyword `pages` và thuộc tính `pages.publish`.

Cấu hình cũ:

```yaml
pages:
  stage: deploy
  script:
    - npm run build
  publish: dist
```

Cấu hình mới:

```yaml
deploy_pages:
  stage: deploy
  script:
    - npm run build
  pages:
    publish: dist
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Tên job được đổi thành `deploy_pages` để tránh dùng tên `pages` đã deprecated cho job deployment. `pages.publish` chỉ định thư mục nội dung; trong GitLab 17.10 trở lên, đường dẫn này tự được thêm vào `artifacts:paths`. Nếu instance cũ hơn, kiểm tra yêu cầu artifact path của phiên bản đó và khai báo tường minh khi cần. `pages.publish` được chuyển vào bên trong `pages` từ GitLab 17.9.

## Di chuyển Kubernetes dashboard fields

GitLab hiện đánh dấu `environment:kubernetes:namespace` và `environment:kubernetes:flux_resource_path` là deprecated khi đặt trực tiếp dưới `kubernetes`. Đưa chúng vào nhánh `dashboard`:

Cấu hình cũ:

```yaml
deploy:
  environment:
    name: production
    kubernetes:
      agent: platform/cluster:prod
      namespace: app
      flux_resource_path: helm.toolkit.fluxcd.io/v2/namespaces/flux-system/helmreleases/orders
```

Cấu hình mới:

```yaml
deploy:
  environment:
    name: production
    kubernetes:
      agent: platform/cluster:prod
      dashboard:
        namespace: app
        flux_resource_path: helm.toolkit.fluxcd.io/v2/namespaces/flux-system/helmreleases/orders
```

Đây là thay đổi vị trí cấu hình dashboard. Kiểm tra GitLab version và agent integration đang dùng trước khi áp dụng; không nhầm namespace của Kubernetes workload trong script/Helm chart với trường namespace dành cho dashboard trong GitLab CI environment.

## Kiểm tra các thay đổi mặc định theo phiên bản

Không phải thay đổi nào cũng xuất hiện dưới dạng keyword deprecated. Một bản nâng cấp có thể thay image, template hoặc hành vi mặc định mà pipeline vẫn hợp lệ về YAML.

Ví dụ, hướng dẫn breaking changes của GitLab 19.0 ghi nhận Auto DevOps cập nhật Cloud Native Buildpacks builder từ `heroku/builder:22` sang `heroku/builder:24`. Pipeline dùng Auto Build stage có thể bị ảnh hưởng dù `.gitlab-ci.yml` không đổi. Nếu cần giữ builder cũ trong thời gian chuyển tiếp, GitLab nêu biến `AUTO_DEVOPS_BUILD_IMAGE_CNB_BUILDER=heroku/builder:22`; cần kiểm tra thời hạn hỗ trợ và kế hoạch chuyển tiếp trước khi giữ override.

Điều này cho thấy cần rà soát cả:

- Keyword và schema YAML.
- CI/CD templates và components được include.
- Image mặc định hoặc image do Auto DevOps chọn.
- Predefined variables và API fields.
- Runner/helper image, executor và toolchain.
- Feature flags và thay đổi hành vi mặc định.

Đừng chỉ tìm các chuỗi keyword trong `.gitlab-ci.yml`; kiểm tra các file include và template có thể thay đổi hành vi của pipeline.

## Kiểm tra tính năng mới có thực sự khả dụng

Trước khi dùng cú pháp mới, kiểm tra phần History trong YAML syntax reference và trạng thái maturity. Một tính năng có thể:

- Được giới thiệu ở một minor version cụ thể.
- Chỉ bật bằng feature flag, mặc định tắt.
- Chỉ có trên GitLab.com hoặc một số tier.
- Đang ở trạng thái experiment hoặc beta.
- Được bật ở GitLab.com trước Self-Managed/Dedicated.

Ví dụ, tài liệu YAML có thể ghi một keyword được giới thiệu trong một phiên bản nhưng còn bị kiểm soát bởi feature flag. Đọc mỗi phần mô tả cú pháp mà bỏ qua History có thể dẫn tới cấu hình hợp lệ trên một instance nhưng không chạy trên instance khác.

Không dùng tính năng experiment trong pipeline phát hành quan trọng nếu chưa đánh giá rủi ro. Với beta, kiểm tra điều kiện hỗ trợ và khả năng breaking change. Nếu replacement yêu cầu feature flag, thống nhất với administrator về thời điểm bật và phạm vi rollout.

## Kiểm thử cấu hình sau khi thay thế

CI Lint kiểm tra cú pháp và lỗi logic trong cấu hình, bao gồm các file `include`. Pipeline Editor có thể mô phỏng việc tạo pipeline; mô phỏng mặc định là sự kiện push trên default branch. Vì vậy, một lần lint/simulation thành công chưa đủ để chứng minh mọi pipeline source có cùng hành vi.

Quy trình kiểm thử:

1. Tạo branch migration riêng và giữ bản cấu hình trước thay đổi để so sánh.
2. Chạy CI Lint cho cấu hình sau khi merge includes.
3. Dùng Pipeline Editor để simulate pipeline default branch.
4. Tạo pipeline thử cho merge request, branch push, tag, schedule, web/API hoặc trigger nếu project dùng các nguồn đó.
5. So sánh danh sách job, thứ tự, `when`, `allow_failure`, `needs`, artifact và environment với pipeline trước.
6. Kiểm tra trường hợp changes khớp và không khớp; branch mặc định và branch tính năng; tag; pipeline có schedule.
7. Kiểm tra runner version và runner tags mà các job mới sẽ chọn.
8. Kiểm tra secrets, protected refs, deployment approvals và quyền job token không bị mở rộng.
9. Chạy thử trên môi trường staging hoặc project đại diện trước khi áp dụng diện rộng.
10. Lưu kết quả CI Lint, pipeline URL và các sai khác đã được chấp thuận.

GitLab hướng dẫn CI Lint trong **Build > Pipeline editor > Validate**; công cụ có thể kiểm tra syntax và mô phỏng pipeline để phát hiện vấn đề với `needs` và `rules`. Simulation là push trên default branch, nên phải kiểm tra riêng các nguồn pipeline còn lại. [Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/)

## Rollout và kế hoạch quay lui

Không thay đồng loạt mọi project trong một lần nếu cấu hình được chia sẻ rộng. Dùng rollout theo nhóm:

1. Chọn một project đại diện có pipeline đơn giản.
2. Thay một nhóm keyword có cùng mục tiêu và kiểm thử hành vi.
3. Đưa cấu hình mới vào template dùng chung sau khi có kết quả ổn định.
4. Áp dụng cho một nhóm project nhỏ, theo dõi job skipped/added, duration và failure rate.
5. Mở rộng sau khi xác nhận các pipeline source và runner pool đều hoạt động.

Giữ commit trước migration để có thể revert nhanh. Nếu keyword đã bị removed trong phiên bản đích, quay lại cú pháp cũ không phải phương án khôi phục; cần giữ sẵn một cấu hình thay thế tương thích với phiên bản đích hoặc kế hoạch hạ cấp GitLab theo quy trình được hỗ trợ.

Đối với thay đổi feature flag hoặc default behavior, ghi rõ giá trị trước/sau và owner có quyền bật/tắt. Đối với thay đổi Pages, deployment hoặc `rules`, xác nhận không có job production bị thêm ngoài ý muốn.

## Checklist rà soát trước khi merge

- [ ] Đã xác định GitLab version và offering/tier của instance.
- [ ] Đã xác định phiên bản GitLab Runner của các pool liên quan.
- [ ] Đã tra deprecation/removal và phần History trong tài liệu đúng phiên bản.
- [ ] Đã phân biệt deprecated, removed, feature-flagged và behavior changed.
- [ ] Đã kiểm tra các file include, template, component và job extends.
- [ ] Đã giữ đúng pipeline source và điều kiện tạo job.
- [ ] Đã kiểm tra sự khác nhau giữa `rules`, `workflow:rules` và `rules:changes`.
- [ ] Đã kiểm tra default/job-level override và các keyword không merge.
- [ ] Đã chạy CI Lint và test các nguồn pipeline quan trọng.
- [ ] Đã xác nhận runner, artifact, secrets và deployment permissions.
- [ ] Đã có owner, kế hoạch rollout và cách quay lui.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `jobs config should contain...` hoặc unknown keyword | Cú pháp mới chưa được GitLab version hỗ trợ hoặc keyword đặt sai cấp. | Kiểm tra version, syntax reference và vị trí keyword. |
| Job biến mất sau khi chuyển sang `rules` | Biểu thức `if`, thứ tự rule hoặc fallback không khớp. | So sánh từng pipeline source và thêm rule rõ ràng. |
| Schedule chạy ngoài dự kiến | Điều kiện branch cũng khớp schedule; hành vi cũ `only: branches` có thể bao gồm schedule. | Kiểm tra `CI_PIPELINE_SOURCE` và thêm điều kiện push nếu đó là mục tiêu. |
| Job chạy cả khi không có file liên quan | `rules:changes` được đánh giá true ở source không có diff base phù hợp. | Thêm source condition hoặc `compare_to` và kiểm tra schedule/API/web. |
| Lệnh chung không còn chạy ở một job | Job-level `before_script` thay thế default thay vì merge. | Khai báo lại cả phần chung và riêng hoặc dùng template/anchor rõ ràng. |
| Pages job không publish thư mục mong muốn | `publish` vẫn ở cấp job hoặc path không nằm trong build root. | Đưa path vào `pages.publish`, xác nhận output directory và `index.html`. |
| CI Lint pass nhưng MR pipeline thiếu job | Simulation chỉ kiểm tra push trên default branch. | Tạo MR pipeline thử và kiểm tra `CI_PIPELINE_SOURCE`. |
| Keyword được docs mới nhất hỗ trợ nhưng instance báo lỗi | Instance cũ, feature flag tắt hoặc offering/tier không hỗ trợ. | Kiểm tra version/flag/tier; chọn replacement tương thích. |
| Pipeline hợp lệ nhưng job runtime lỗi sau nâng cấp | Runner/helper image hoặc toolchain lệch phiên bản. | Kiểm tra Runner major.minor, executor, image và release notes. |

## Bài thực hành

1. Xác định GitLab version từ Help > Help và ghi lại version của runner pool.
2. Tìm một pipeline thử nghiệm có global `image`/`before_script` và `only`/`except`.
3. Chuyển global keywords sang `default`; tạo một job có `before_script` riêng và kiểm tra hành vi override.
4. Chuyển một job `only: branches`/`except: main` sang `rules`; thử branch feature, default branch và schedule.
5. Chuyển `only:changes` sang `rules:changes`; thử pipeline có thay đổi docs và pipeline không thay đổi docs.
6. Nếu project dùng Pages, chuyển top-level `publish` sang `pages.publish` và đổi tên job deployment.
7. Tra trang deprecations và release notes của phiên bản mục tiêu; ghi một mục đã deprecated và một mục có thay đổi mặc định.
8. Chạy CI Lint, simulate default branch và tạo MR/tag/schedule pipeline thử theo nhu cầu project.
9. So sánh job graph, artifact, environment và quyền truy cập trước/sau.
10. Chuẩn bị commit revert và runbook rollout; chỉ merge khi các kiểm tra đạt.

Khi hoàn thành, bạn có thể thay cấu hình lỗi thời theo phiên bản GitLab thực tế mà vẫn giữ đúng ý định của pipeline. Quy trình dựa trên version, lịch sử deprecation, kiểm thử nhiều nguồn pipeline và rollout có kiểm soát giúp tránh lỗi do dùng cú pháp quá mới hoặc giữ keyword sắp bị loại bỏ.

## Tài liệu tham khảo

- [Deprecated CI/CD keywords](https://docs.gitlab.com/ci/yaml/deprecated_keywords/)
- [Deprecations and removals by version](https://docs.gitlab.com/update/deprecations/)
- [GitLab release notes](https://docs.gitlab.com/releases/)
- [CI/CD YAML syntax reference and keyword history](https://docs.gitlab.com/ci/yaml/)
- [Find the GitLab version](https://docs.gitlab.com/user/version/)
- [Validate GitLab CI/CD configuration](https://docs.gitlab.com/ci/yaml/lint/)
- [GitLab Runner versions](https://docs.gitlab.com/runner/)
- [A guide to the breaking changes in GitLab 19.0](https://about.gitlab.com/blog/a-guide-to-the-breaking-changes-in-gitlab-19-0/)
