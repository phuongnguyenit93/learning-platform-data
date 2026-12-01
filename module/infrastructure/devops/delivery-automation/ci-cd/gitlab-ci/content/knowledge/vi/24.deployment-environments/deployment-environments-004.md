# `on_stop` và `auto_stop_in` để quản lý môi trường tạm

Bài học thuộc chương **Môi trường triển khai** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Môi trường tạm như Review App, preview environment hoặc môi trường kiểm thử theo nhánh giúp reviewer và tester xem ứng dụng trong điều kiện gần với thực tế. Tuy nhiên, mỗi môi trường thường tạo tài nguyên bên ngoài như container, namespace, database, domain hoặc dịch vụ cloud. Nếu không thu hồi sau khi công việc kết thúc, các tài nguyên này có thể tiếp tục tiêu tốn chi phí và gây nhầm lẫn giữa các phiên bản.

GitLab CI/CD cung cấp hai thuộc tính phối hợp để quản lý vòng đời môi trường: `environment:on_stop` liên kết môi trường với job dừng/thu hồi, còn `environment:auto_stop_in` đặt thời hạn tự động dừng. Khi dùng đúng cặp deploy/stop job, nhóm có thể dừng môi trường thủ công, theo lịch hết hạn hoặc khi merge request được đóng, đồng thời thực thi script dọn dẹp tài nguyên thật ở hệ thống triển khai.

## 1. Phân biệt môi trường GitLab và tài nguyên triển khai

GitLab Environment là đối tượng theo dõi môi trường trong project. Nó lưu tên, URL, trạng thái và các deployment liên quan để người dùng xem môi trường nào đang hoạt động.

Tài nguyên thực tế có thể nằm ở hệ thống khác, ví dụ:

- Một namespace Kubernetes chứa Deployment, Service và Ingress.
- Một release Helm hoặc một stack Docker Compose.
- Một ứng dụng preview trên nền tảng cloud.
- Một database hoặc bucket riêng cho mỗi merge request.
- Một domain hoặc DNS record tạm.

GitLab quản lý trạng thái Environment và điều phối stop job. Script trong stop job mới thực hiện thao tác thu hồi tài nguyên bên ngoài. Vì vậy, chuyển Environment sang trạng thái stopped không tự động xóa namespace, database hay dịch vụ cloud nếu stop script không gọi API/lệnh tương ứng.

Ví dụ, `environment:name: review/feature-login` là tên đối tượng môi trường trong GitLab. Nếu ứng dụng thực tế được triển khai lên Kubernetes namespace `review-feature-login`, stop job phải gọi lệnh hoặc API để xóa namespace đó.

## 2. Vai trò của `on_stop`

`environment:on_stop` chỉ định tên job dùng để dừng môi trường. Giá trị phải khớp chính xác với tên job stop được khai báo trong cùng pipeline.

Ví dụ:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review

stop_review:
  stage: deploy
  script:
    - ./scripts/stop-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  when: manual
  allow_failure: true
```

Trong ví dụ:

- `deploy_review` tạo hoặc cập nhật môi trường có tên `review/$CI_COMMIT_REF_SLUG`.
- `on_stop: stop_review` liên kết môi trường đó với job `stop_review`.
- `stop_review` khai báo cùng tên environment và `action: stop` để GitLab nhận diện đây là job dừng môi trường.
- `when: manual` cho phép người có quyền kích hoạt việc dừng thủ công; `allow_failure: true` giúp job manual này không chặn pipeline nếu chưa được chạy.

Tên job được tham chiếu trong `on_stop` phải tồn tại. Nếu đổi tên `stop_review`, cần cập nhật cả giá trị `on_stop`. Job stop cũng phải dùng cùng tên Environment với job deploy để GitLab liên kết đúng môi trường.

## 3. Các điều kiện quan trọng của cặp deploy/stop job

Để stop action hoạt động đáng tin cậy, hãy giữ các điều kiện sau:

1. **Cùng environment name:** job deploy và stop phải dùng cùng biểu thức tên, bao gồm tiền tố và biến động như `CI_COMMIT_REF_SLUG`.
2. **Đúng job name:** giá trị `on_stop` phải khớp tên stop job.
3. **Cùng pipeline:** stop job phải được tạo trong cùng pipeline với job đã deploy môi trường đó.
4. **Rules tương ứng:** job stop cần có điều kiện `rules` phù hợp với job deploy để cả hai cùng xuất hiện trong pipeline. Nếu deploy job được tạo nhưng stop job bị loại, GitLab không có job được liên kết để thực hiện cleanup.
5. **Stage phù hợp:** đặt stop job trong cùng stage với deploy job hoặc một stage sau đó để job stop có thể được tạo trong pipeline.
6. **Stop action:** job thu hồi phải khai báo `environment: action: stop`.

Ví dụ hai job có điều kiện tạo giống nhau:

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review
  rules:
    - if: '$CI_MERGE_REQUEST_ID'

stop_review:
  stage: deploy
  script:
    - ./scripts/stop-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  when: manual
  allow_failure: true
```

Cả hai job cùng được thêm vào pipeline merge request. Nếu `rules` của stop job khác với deploy job, có thể xảy ra trường hợp môi trường được tạo nhưng không có stop job tương ứng trong pipeline đó.

## 4. Vai trò của `auto_stop_in`

`environment:auto_stop_in` đặt khoảng thời gian GitLab giữ môi trường hoạt động trước khi tự động dừng. Có thể dùng các khoảng thời gian như `1 day`, `3 days`, `1 week` hoặc `2 weeks`.

```yaml
deploy_review:
  stage: deploy
  script:
    - ./scripts/deploy-review.sh
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    on_stop: stop_review
    auto_stop_in: 3 days
```

Với cấu hình này, GitLab đặt thời hạn tự động dừng môi trường review sau ba ngày kể từ lần triển khai gần nhất. Mỗi lần triển khai mới thành công lên cùng environment sẽ làm mới thời hạn theo giá trị `auto_stop_in` được cấu hình.

`auto_stop_in` không phải thời gian timeout của job. Job timeout giới hạn thời gian một job được phép chạy; `auto_stop_in` quản lý thời gian tồn tại của Environment sau khi triển khai. Nó cũng không phải `artifacts:expire_in`, vốn quy định thời hạn lưu file artifact.

Nếu môi trường không có stop action được liên kết hoặc stop job không được tạo đúng cách, nhóm có thể không thu hồi được tài nguyên bên ngoài như mong muốn. Vì vậy, hãy cấu hình `on_stop` cùng `auto_stop_in` và xác minh stop job thực sự chạy được.

## 5. Ví dụ hoàn chỉnh: Review App theo merge request

Ví dụ sau triển khai một Review App riêng cho mỗi merge request, cho phép dừng thủ công và tự động dừng sau ba ngày:

```yaml
stages:
  - deploy

deploy_review:
  stage: deploy
  image: alpine:3.20
  variables:
    REVIEW_ENVIRONMENT: "review/$CI_COMMIT_REF_SLUG"
  script:
    - ./scripts/deploy-review.sh "$REVIEW_ENVIRONMENT" "$CI_COMMIT_SHA"
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    url: https://$CI_COMMIT_REF_SLUG.review.example.com
    on_stop: stop_review
    auto_stop_in: 3 days
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  rules:
    - if: '$CI_MERGE_REQUEST_ID'

stop_review:
  stage: deploy
  image: alpine:3.20
  variables:
    REVIEW_ENVIRONMENT: "review/$CI_COMMIT_REF_SLUG"
  script:
    - ./scripts/stop-review.sh "$REVIEW_ENVIRONMENT"
  environment:
    name: review/$CI_COMMIT_REF_SLUG
    action: stop
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  rules:
    - if: '$CI_MERGE_REQUEST_ID'
  when: manual
  allow_failure: true
```

Diễn biến:

1. Khi có pipeline merge request, `deploy_review` được tạo.
2. Script triển khai ứng dụng theo tên môi trường gắn với slug của nhánh và commit hiện tại.
3. GitLab đăng ký Environment với URL review, liên kết stop job và đặt thời hạn ba ngày.
4. Reviewer có thể mở URL để kiểm tra ứng dụng và có thể kích hoạt stop job thủ công khi không cần môi trường nữa.
5. Nếu môi trường còn hoạt động đến thời điểm hết hạn, GitLab thực hiện quy trình tự động dừng đã cấu hình.
6. `resource_group` giúp serialize các job deploy/stop có cùng tên môi trường để tránh hai thao tác cùng cập nhật một tài nguyên đồng thời.

Trong ví dụ, script cần biết cách tạo và xóa tài nguyên thực tế. GitLab không tự suy ra namespace hoặc release Helm từ tên Environment. Hãy bảo đảm `deploy-review.sh` và `stop-review.sh` dùng cùng quy ước định danh.

## 6. Dừng môi trường khi merge request được đóng

Review App thường chỉ cần tồn tại trong thời gian merge request đang được xem xét. Khi merge request được merge hoặc đóng, môi trường review không còn cần thiết và nên được dừng.

GitLab có thể dùng stop job được liên kết qua `on_stop` để dừng Review App khi merge request đóng. Để việc này hoạt động:

- Deploy job và stop job phải được tạo trong pipeline theo điều kiện tương ứng.
- Stop job phải tham chiếu đúng environment name đã được deploy.
- Stop job phải dùng `environment: action: stop`.
- Script stop phải thu hồi tài nguyên thực tế.
- Không để stop job phụ thuộc vào một điều kiện chỉ còn đúng khi merge request đang mở, nếu điều kiện đó khiến GitLab không thể tạo stop job trong pipeline liên quan.

Một số quy trình dùng `rules: if: $CI_MERGE_REQUEST_ID` cho cả deploy và stop job. Hãy kiểm tra hành vi với loại merge request pipeline và phiên bản GitLab của project, đặc biệt khi dùng merge trains, merged results pipelines hoặc cấu hình workflow tùy chỉnh.

`auto_stop_in` vẫn hữu ích như một giới hạn thời gian dự phòng nếu merge request bị bỏ quên hoặc không có sự kiện đóng được xử lý như mong muốn. Không nên chỉ dựa vào việc người dùng nhớ bấm Stop.

## 7. Viết stop script có thể chạy lặp lại an toàn

Stop job có thể được kích hoạt thủ công, bởi lịch tự động hoặc trong quy trình đóng merge request. Do đó, script nên chịu được việc tài nguyên đã bị xóa hoặc đã dừng từ trước.

Ví dụ script dọn namespace Kubernetes:

```bash
#!/usr/bin/env bash
set -euo pipefail

namespace="$1"

if kubectl get namespace "$namespace" >/dev/null 2>&1; then
  kubectl delete namespace "$namespace" --wait=true
else
  echo "Namespace $namespace đã được dọn trước đó"
fi
```

Script kiểm tra namespace tồn tại trước khi xóa. Nếu tài nguyên đã được thu hồi, job kết thúc thành công thay vì báo lỗi không cần thiết. Trong hệ thống thực tế, cần xử lý quyền Kubernetes, timeout xóa tài nguyên, finalizer và trường hợp API server tạm thời không sẵn sàng.

Với Helm, có thể kiểm tra release trong namespace rồi chạy `helm uninstall`; với cloud resource, truy vấn trạng thái resource trước khi gọi API delete. Không dùng tên môi trường làm chuỗi lệnh shell tùy ý; chuẩn hóa hoặc kiểm tra đầu vào trước khi truyền vào script.

## 8. Đặt tên môi trường tạm duy nhất

Mỗi merge request hoặc nhánh cần một tên môi trường ổn định và không va chạm với môi trường khác. GitLab cung cấp `CI_COMMIT_REF_SLUG` và `CI_MERGE_REQUEST_IID` để tạo tên.

Ví dụ:

```yaml
environment:
  name: review/$CI_COMMIT_REF_SLUG
```

`CI_COMMIT_REF_SLUG` chuẩn hóa tên ref để phù hợp hơn với URL hoặc resource name. Nếu muốn tên gắn trực tiếp với merge request, có thể dùng `review/mr-$CI_MERGE_REQUEST_IID` trong merge request pipeline.

Tên deploy và stop phải được tạo theo cùng một quy tắc. Nếu job deploy dùng `review/$CI_COMMIT_REF_SLUG` còn stop job dùng `review/$CI_COMMIT_REF_NAME`, chúng có thể trỏ tới hai Environment khác nhau, đặc biệt khi tên nhánh có dấu `/` hoặc ký tự được chuẩn hóa.

Với Kubernetes, tên namespace có giới hạn định dạng và độ dài. Hãy kiểm tra slug sau khi chuẩn hóa và bảo đảm không vượt giới hạn nền tảng đích. Nếu cần, dùng một hàm tạo tên ngắn, ổn định từ merge request IID hoặc hash.

## 9. `resource_group` để tránh deploy và stop đụng nhau

Một môi trường có thể được deploy lại trong khi người dùng đang dừng nó. Nếu hai job chạy đồng thời, stop job có thể xóa tài nguyên vừa được deploy hoặc deploy job có thể tạo lại tài nguyên sau khi stop hoàn tất.

`resource_group` giúp serialize các job cùng thao tác trên một tài nguyên:

```yaml
deploy_review:
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  # Các thuộc tính deploy khác

stop_review:
  resource_group: "review/$CI_COMMIT_REF_SLUG"
  # Các thuộc tính stop khác
```

Hai job dùng cùng resource group sẽ không chạy đồng thời. Điều này giảm race condition giữa deploy và cleanup. Tuy nhiên, `resource_group` không thay thế kiểm tra trạng thái hoặc tính idempotent của script; vẫn cần xử lý trường hợp tài nguyên đã được tạo/xóa một phần.

## 10. Điều gì xảy ra nếu stop job thất bại?

Nếu stop job không xóa được tài nguyên, Environment có thể không được dọn đúng như mong đợi. Các nguyên nhân thường gặp gồm credential hết hạn, quyền xóa thiếu, API cloud/Kubernetes lỗi, resource đang được sử dụng hoặc finalizer không hoàn tất.

Khi stop job thất bại:

1. Xem log stop job để xác định lệnh hoặc API nào lỗi.
2. Kiểm tra Environment trong GitLab và tài nguyên thực tế ở hệ thống triển khai.
3. Xác minh credential và quyền cleanup có còn hiệu lực.
4. Thử chạy lại stop job nếu thao tác an toàn và lỗi có thể phục hồi.
5. Nếu cần, dọn tài nguyên thủ công theo quy trình vận hành rồi xác nhận trạng thái Environment.
6. Điều tra vì sao auto-stop không hoàn tất để tránh lặp lại chi phí tài nguyên.

Không giả định Environment đã stopped đồng nghĩa mọi tài nguyên cloud đã bị xóa. Cần kiểm tra cả trạng thái trong GitLab và trạng thái hạ tầng.

## 11. Phân biệt `on_stop`, `auto_stop_in` và các cơ chế hết hạn khác

| Cơ chế | Điều khiển | Phạm vi |
| --- | --- | --- |
| `environment:on_stop` | Chọn job thực hiện stop action | Vòng đời Environment và thao tác cleanup được liên kết |
| `environment:auto_stop_in` | Đặt khoảng thời gian trước khi tự động dừng Environment | Thời hạn hoạt động của môi trường sau deployment |
| Job `timeout` | Giới hạn thời gian một job được phép chạy | Một lần thực thi job |
| `artifacts:expire_in` | Đặt thời hạn lưu artifact | File đầu ra của job |
| Cache expiration/policy | Quản lý khả năng tái sử dụng cache | Dữ liệu cache của pipeline/job |

Các cơ chế này không thay thế nhau. Ví dụ, `auto_stop_in: 3 days` không có nghĩa job deploy được chạy tối đa ba ngày, cũng không có nghĩa artifact tự bị xóa sau ba ngày. Nó quản lý thời hạn môi trường; stop job cần xử lý tài nguyên thực tế.

## 12. Bảo vệ thông tin và quyền cleanup

Stop job thường cần quyền xóa tài nguyên. Quyền này có thể mạnh hơn quyền triển khai thông thường, vì vậy cần giới hạn phạm vi:

- Chỉ cấp quyền cleanup trong namespace/project dành cho môi trường tạm.
- Không dùng credential production có quyền xóa rộng cho Review App.
- Dùng CI/CD variables được bảo vệ hoặc secret manager; không ghi token vào script hoặc artifact.
- Bảo đảm pipeline từ fork hoặc nguồn không tin cậy không nhận secret cleanup.
- Kiểm tra tên môi trường và resource identifier trước khi chạy lệnh xóa.
- Ghi log resource ID và kết quả cleanup nhưng không in credential.
- Giữ lại audit trail để biết job nào đã tạo và dừng môi trường.

Nếu stop script nhận tên namespace hoặc cloud resource từ biến CI, hãy kiểm tra giá trị thuộc phạm vi được phép. Một lỗi ghép chuỗi có thể khiến cleanup nhắm vào nhầm môi trường.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy Stop action trong Environment | Thiếu `on_stop`, tên job không khớp hoặc stop job không được tạo | Kiểm tra tên job, `environment.name` và rules của hai job |
| Bấm Stop nhưng Environment vẫn hoạt động | Stop script lỗi hoặc không thu hồi tài nguyên bên ngoài | Xem log job và trạng thái resource thực tế |
| Auto-stop đến hạn nhưng tài nguyên vẫn còn | Stop job không được liên kết hoặc cleanup script không xóa resource | Kiểm tra `on_stop`, job được tạo trong cùng pipeline và log cleanup |
| Stop job không xuất hiện trong pipeline | Rules khác với deploy job hoặc stage không phù hợp | Dùng điều kiện tương ứng và stage cùng/sau deploy |
| Dừng nhầm Environment khác | Deploy và stop tạo tên khác nhau | Dùng cùng một biểu thức `environment.name` và slug ổn định |
| Deploy chạy lại sau khi stop | Hai job chạy đồng thời trên cùng resource | Dùng cùng `resource_group` và kiểm tra trạng thái trong script |
| MR đóng nhưng Review App còn tồn tại | Stop job không có trong pipeline liên quan hoặc không cleanup thành công | Kiểm tra `on_stop`, rules và log; giữ `auto_stop_in` làm thời hạn dự phòng |
| Auto-stop diễn ra quá sớm hoặc quá muộn | `auto_stop_in` không phù hợp hoặc timer được làm mới bởi deployment mới | Xem lần deploy gần nhất và điều chỉnh thời lượng |
| Namespace không xóa được | Thiếu quyền, finalizer hoặc resource đang được sử dụng | Kiểm tra RBAC, finalizer, API và timeout cleanup |

## 14. Tình huống tự kiểm tra

**Tình huống 1:** Job deploy khai báo `on_stop: stop_review`. Điều kiện tối thiểu nào cần có để GitLab liên kết được stop action?

**Trả lời:** Cần có job tên `stop_review` trong cùng pipeline, khai báo cùng `environment.name` và dùng `environment: action: stop`. Rules của stop job phải phù hợp để job được tạo cùng pipeline với deploy.

**Tình huống 2:** `auto_stop_in: 3 days` được đặt trên Review App. Điều gì xảy ra khi môi trường được deploy lại trước khi hết hạn?

**Trả lời:** Thời hạn tự động dừng được làm mới theo lần triển khai mới và giá trị `auto_stop_in` đang cấu hình.

**Tình huống 3:** GitLab đánh dấu Environment đã dừng nhưng namespace Kubernetes vẫn còn. Cần kiểm tra phần nào?

**Trả lời:** Kiểm tra stop job và script cleanup. Trạng thái Environment trong GitLab không tự xóa namespace nếu script không thực hiện thao tác đó hoặc thao tác bị lỗi.

**Tình huống 4:** Deploy job dùng `review/$CI_COMMIT_REF_SLUG`, còn stop job dùng `review/$CI_COMMIT_REF_NAME`. Vì sao đây là cấu hình rủi ro?

**Trả lời:** Hai biến có thể tạo tên khác nhau, nhất là khi branch chứa ký tự được chuẩn hóa. Deploy và stop cần dùng cùng một biểu thức tên môi trường.

**Tình huống 5:** Reviewer bấm Stop trong lúc job deploy lại cùng Review App đang chạy. Cơ chế nào giúp tránh hai thao tác cùng sửa tài nguyên đồng thời?

**Trả lời:** Dùng cùng `resource_group` cho deploy job và stop job để GitLab serialize các thao tác trên cùng môi trường. Script vẫn cần idempotent và kiểm tra trạng thái tài nguyên.

## Kết luận

`on_stop` liên kết Environment với job dừng, còn `auto_stop_in` đặt thời hạn tự động dừng sau lần triển khai gần nhất. Deploy job và stop job cần cùng tên môi trường, cùng pipeline và rules tương ứng; stop job phải dùng `environment: action: stop` và thực sự thu hồi tài nguyên bên ngoài. Với Review App, kết hợp dừng thủ công, tự động hết hạn, cleanup script idempotent và `resource_group` giúp hạn chế môi trường bị bỏ quên, giảm chi phí và tránh xung đột giữa deploy với stop.
