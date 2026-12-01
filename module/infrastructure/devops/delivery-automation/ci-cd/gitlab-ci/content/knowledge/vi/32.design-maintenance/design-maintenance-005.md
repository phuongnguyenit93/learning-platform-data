# Di chuyển từ pipeline tuần tự sang DAG theo từng bước

Pipeline GitLab CI/CD theo stage thường có các hàng rào: job ở stage sau chờ các job của stage trước hoàn tất. Cách tổ chức này dễ hiểu, nhưng có thể làm pipeline chờ lâu khi các job chỉ phụ thuộc vào một phần kết quả của stage trước. DAG (Directed Acyclic Graph) cho phép mô tả quan hệ phụ thuộc trực tiếp giữa các job bằng `needs`, để một job bắt đầu ngay khi các prerequisite thực sự của nó hoàn thành.

Di chuyển sang DAG là quá trình làm rõ quan hệ dữ liệu và điều kiện thực thi của từng job, sau đó chuyển từng nhóm phụ thuộc sang `needs`. Mục tiêu là giảm thời gian chờ mà vẫn giữ nguyên các điều kiện kiểm thử, bảo mật, đóng gói và phê duyệt trước khi phát hành.

Trong module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, người học thiết kế pipeline bằng `.gitlab-ci.yml` từ job, stage, rule và Runner đến build, kiểm thử, đóng gói và triển khai; đồng thời quản lý artifact, cache, secrets, merge request và môi trường phát hành. DAG kết nối các nội dung đó bằng một đồ thị thực thi có thể đọc, kiểm tra và tối ưu.

## 1. Vì sao pipeline tuần tự có thể chờ lâu?

Trong pipeline chỉ dựa vào `stages`, GitLab thường đợi toàn bộ job của stage hiện tại hoàn tất trước khi bắt đầu stage tiếp theo. Ví dụ:

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build-api:
  stage: build
  script:
    - ./gradlew :api:assemble

build-web:
  stage: build
  script:
    - npm --prefix web run build

test-api:
  stage: test
  script:
    - ./gradlew :api:test

test-web:
  stage: test
  script:
    - npm --prefix web test

package-release:
  stage: package
  script:
    - ./ci/package-release.sh

deploy-production:
  stage: deploy
  script:
    - ./ci/deploy.sh
~~~

`test-api` có thể chỉ cần kết quả `build-api`, còn `test-web` chỉ cần `build-web`. Tuy nhiên, cả hai job test phải đợi mọi job của stage build hoàn tất. Tương tự, `package-release` chờ cả stage test, kể cả khi một job test đã hoàn thành từ lâu.

Hàng rào stage hữu ích khi muốn một nhóm công việc luôn chạy theo thứ tự chung. Nó tạo thời gian chờ thừa khi các job có prerequisite độc lập và có thể chạy ngay sau khi dữ liệu cần thiết sẵn sàng.

## 2. DAG mô tả quan hệ phụ thuộc trực tiếp

DAG là đồ thị có hướng và không có chu trình. Trong GitLab CI/CD, mỗi job là một nút; một cạnh biểu diễn job cần đợi kết quả của job khác. Khi khai báo `needs`, job chỉ phải chờ các dependency được chỉ định thay vì chờ toàn bộ job ở mọi stage trước đó.

~~~mermaid
flowchart TD
    A[build-api] --> C[test-api]
    B[build-web] --> D[test-web]
    C --> E[package-release]
    D --> E
    G[static-analysis] --> H[quality-gate]
    C --> H
    D --> H
    H --> E
    E --> F[deploy-production]
~~~

`test-api` có thể bắt đầu ngay khi `build-api` hoàn tất, dù `build-web` vẫn đang chạy. `test-web` không cần chờ build API. `package-release` chỉ bắt đầu sau khi các test và các build cần đóng gói đã hoàn tất.

Stage vẫn hữu ích để nhóm job và hiển thị pipeline theo từng giai đoạn. Job không khai báo `needs` vẫn chịu thứ tự stage thông thường; job có `needs` được lập lịch dựa trên dependency đã khai báo.

## 3. W1 — Ghi nhận hành vi hiện tại trước khi thay đổi

Trước khi sửa YAML, ghi lại baseline của pipeline hiện tại. Một thay đổi chỉ có giá trị khi nhóm chứng minh được rằng hành vi nghiệp vụ được giữ nguyên và thời gian thực thi cải thiện.

Thu thập các thông tin:

- Các stage theo thứ tự hiện tại.
- Job được tạo trong từng pipeline source: push, merge request, schedule, tag, parent/child hoặc trigger.
- `rules`, `only/except` còn tồn tại, `when` và `allow_failure` của từng job.
- Thời lượng thực thi, thời gian chờ Runner và thời điểm bắt đầu/kết thúc.
- Artifact được tạo, job nào đọc artifact và thời hạn lưu trữ.
- Cache được dùng để tăng tốc, không phải để truyền dữ liệu bắt buộc.
- Biến, secret, environment, resource group, approval và side effect.
- Các job có thể chạy song song nhưng hiện bị ngăn bởi hàng rào stage.

Nên lấy nhiều lần chạy đại diện, gồm pipeline thành công, pipeline có test fail, merge request và release/tag. Một lần chạy duy nhất có thể bị ảnh hưởng bởi cache lạnh, tải Runner hoặc registry chậm.

### Phân biệt thời gian chờ và thời gian chạy

Thời gian pipeline không chỉ là tổng thời lượng lệnh. Một job có thể chạy trong 30 giây nhưng chờ 5 phút trước khi Runner nhận việc. Khi tối ưu DAG, phân biệt:

- Queue time: thời gian job chờ Runner.
- Execution time: thời gian Runner thực thi job.
- Dependency wait: thời gian job chờ prerequisite.
- Transfer/setup time: checkout source, tải artifact, khởi tạo executor và image.

DAG có thể giảm dependency wait. Nó không tự tăng số Runner, CPU, quota hay tốc độ tải artifact. Nếu queue time đang chiếm phần lớn thời gian, cần giải quyết capacity hoặc phân bổ Runner song song cùng với việc chỉnh đồ thị.

## 4. W2 — Lập bản đồ prerequisite thật của từng job

Không chuyển stage sang `needs` theo kiểu máy móc. Hãy xác định job nào thực sự cần kết quả của job nào.

| Job | Cần job nào hoàn tất? | Cần artifact nào? | Có thể chạy khi nào? |
| --- | --- | --- | --- |
| `build-api` | Source checkout | Không | Khi pipeline tạo job |
| `build-web` | Source checkout | Không | Khi pipeline tạo job |
| `test-api` | `build-api` | Output API build | Ngay sau build API |
| `test-web` | `build-web` | Output web build | Ngay sau build web |
| `static-analysis` | Source checkout | Không | Ngay khi pipeline tạo job |
| `package-release` | Hai build và hai test | Output API và web | Khi tất cả prerequisite hoàn tất |
| `deploy-production` | `package-release` | Release bundle | Khi package hoàn tất |

Hỏi với từng job:

1. Job có đọc file do job khác tạo ra không?
2. Job có phụ thuộc vào kết quả kiểm thử hoặc phê duyệt không?
3. Job có ghi dữ liệu dùng chung hoặc thay đổi môi trường không?
4. Job có thể chạy độc lập từ source checkout không?
5. Nếu dependency bị bỏ qua bởi `rules`, job này có được phép tiếp tục không?
6. Nếu dependency thất bại, job downstream phải skip, chạy cleanup hay vẫn tạo báo cáo?

Một job cần biết job khác đã hoàn thành không nhất thiết cần tải artifact của job đó. Ngược lại, nếu job downstream cần file đầu ra, cạnh dependency phải cho phép truyền artifact.

## 5. W3 — Chuyển một nhánh nhỏ sang needs

Bắt đầu từ một nhánh độc lập có ít side effect, chẳng hạn build API và test API. Thêm `needs` cho job test để nó chờ đúng build tương ứng.

~~~yaml
test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew :api:test
~~~

`needs` làm cho `test-api` bắt đầu ngay khi `build-api` hoàn tất. `artifacts: true` yêu cầu tải artifact từ job dependency đó. Trong danh sách `needs`, artifact được tải mặc định nếu không đặt `artifacts: false`; khai báo tường minh giúp người review thấy dữ liệu cần chuyển.

Job test cũng cần tạo output riêng nếu muốn GitLab hiển thị test report:

~~~yaml
test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew :api:test
  artifacts:
    when: always
    reports:
      junit: api/build/test-results/test/TEST-*.xml
~~~

Ví dụ giả định build API tạo output cần thiết trong workspace/artifact và đường dẫn JUnit khớp cấu trúc project. Điều chỉnh lệnh cùng path theo build tool thực tế. `needs` không tự chuyển file nếu job upstream không khai báo artifact phù hợp.

Sau khi chuyển một nhánh, chạy pipeline lab và kiểm tra:

- Job test bắt đầu ngay sau build tương ứng.
- Job không đọc file từ nhánh khác ngoài dependency đã khai báo.
- Test fail vẫn làm pipeline thất bại theo policy.
- JUnit/report artifact vẫn được upload theo cấu hình.
- Các job không liên quan không bị chạy sớm ngoài dự kiến.

## 6. Ví dụ pipeline DAG hoàn chỉnh

Ví dụ sau chuyển pipeline có hai thành phần API và web sang DAG. Các build chạy song song; mỗi test chờ build tương ứng; phân tích tĩnh chạy độc lập; package đợi cả hai build và test; deploy đợi package.

~~~yaml
stages:
  - build
  - test
  - package
  - deploy

build-api:
  stage: build
  script:
    - ./gradlew --no-daemon :api:assemble
  artifacts:
    expire_in: 1 day
    paths:
      - api/build/libs/

build-web:
  stage: build
  script:
    - npm --prefix web ci
    - npm --prefix web run build
  artifacts:
    expire_in: 1 day
    paths:
      - web/dist/

static-analysis:
  stage: test
  needs: []
  script:
    - ./ci/static-analysis.sh

test-api:
  stage: test
  needs:
    - job: build-api
      artifacts: true
  script:
    - ./gradlew --no-daemon :api:test
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: api/build/test-results/test/TEST-*.xml

test-web:
  stage: test
  needs:
    - job: build-web
      artifacts: true
  script:
    - npm --prefix web test
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: web/test-results/junit.xml

package-release:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: build-web
      artifacts: true
    - job: test-api
      artifacts: false
    - job: test-web
      artifacts: false
    - job: static-analysis
      artifacts: false
  script:
    - ./ci/package-release.sh
  artifacts:
    expire_in: 1 week
    paths:
      - release/

deploy-production:
  stage: deploy
  needs:
    - job: package-release
      artifacts: true
  script:
    - ./ci/deploy.sh release/
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
~~~

Điểm cần chú ý:

- `static-analysis` dùng `needs: []` nên có thể bắt đầu ngay khi pipeline tạo job; nó không đợi build.
- `test-api` chỉ chờ `build-api`; `test-web` chỉ chờ `build-web`.
- `package-release` tải artifact từ hai build; các job test và static analysis chỉ là điều kiện hoàn tất nên đặt `artifacts: false`.
- `deploy-production` chỉ nhận release bundle từ package job và vẫn giữ manual gate theo ví dụ.
- `stages` vẫn tổ chức các job để hiển thị, nhưng quan hệ `needs` cho phép bỏ qua hàng rào stage khi prerequisite đã xong.

Các lệnh và đường dẫn artifact là ví dụ. Nếu package cần thêm file từ job khác, khai báo job đó trong `needs` và đặt `artifacts: true`. Không dựa vào việc một file tình cờ còn trong workspace: mỗi job có workspace riêng và phải nhận dữ liệu qua artifact hoặc cơ chế lưu trữ phù hợp.

## 7. Hiểu rõ needs rỗng trước khi dùng

`needs: []` nghĩa là job không có dependency job nào. Nó có thể bắt đầu ngay khi pipeline được tạo, không phải chờ các job ở stage trước.

Điều này hữu ích cho:

- Lint hoặc static analysis chỉ cần source checkout.
- Kiểm tra cấu hình, metadata hoặc policy độc lập.
- Công việc chuẩn bị không cần build output.

Nhưng không nên dùng cho:

- Deploy cần artifact từ build/package.
- Publish image cần test/security gate.
- Migration hoặc thay đổi production cần phê duyệt.
- Job tạo release khi chưa xác minh nguồn đầu vào.

Nếu job phải đợi kiểm thử, hãy khai báo các test job trong `needs` thay vì để danh sách rỗng. Một cấu hình `needs: []` vô tình thêm vào job deploy có thể làm thay đổi thứ tự phát hành nghiêm trọng.

## 8. Quản lý artifact khi dùng DAG

Với pipeline stage-based truyền thống, artifact thường được tải từ các job thành công ở stage trước theo quy tắc mặc định. Khi dùng `needs`, job downstream chỉ tải artifact từ các job được liệt kê trong `needs` và có `artifacts: true`.

| Cấu hình | Hành vi |
| --- | --- |
| `needs: [build-api]` | Chờ `build-api` và tải artifact từ job đó theo mặc định |
| `needs: [{ job: build-api, artifacts: true }]` | Chờ job và tải artifact tường minh |
| `needs: [{ job: static-analysis, artifacts: false }]` | Chờ job hoàn tất nhưng không tải artifact của nó |

Một job có thể có nhiều artifact sources. Tránh để nhiều job tạo file cùng tên ở cùng đường dẫn vì lúc tải xuống có thể xảy ra ghi đè hoặc xung đột. Đặt output theo thư mục riêng, ví dụ `artifacts/api/` và `artifacts/web/`.

### Không dùng dependencies cùng với needs

`dependencies` là cơ chế chọn artifact từ các stage trước trong mô hình stage-based. Khi chuyển job sang `needs`, hãy cấu hình artifact ngay trên từng phần tử `needs`. Không kết hợp `dependencies` với `needs` trong cùng một job.

Ví dụ không nên dùng:

~~~yaml
package-release:
  stage: package
  needs:
    - build-api
  dependencies:
    - build-web
~~~

Hãy sửa thành một danh sách `needs` duy nhất:

~~~yaml
package-release:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: build-web
      artifacts: true
~~~

## 9. Phân biệt artifact với cache

Artifact là đầu ra cần chuyển giữa job hoặc lưu để tải xuống/review. Cache là dữ liệu có thể tái tạo nhằm giảm thời gian tải dependency hoặc lặp lại công việc.

| Loại dữ liệu | Nên dùng | Lý do |
| --- | --- | --- |
| Binary/package build cần test hoặc deploy | Artifact | Là đầu ra của một job cụ thể và phải được truyền đúng phiên bản |
| JUnit, coverage, security report | `artifacts:reports` | GitLab cần phân tích báo cáo |
| Package manager download cache | Cache | Có thể tải lại nếu cache miss |
| Compiler cache | Cache | Tăng tốc build, không phải nguồn dữ liệu duy nhất |
| Release bundle | Artifact hoặc package registry | Phải truy vết được đúng commit/build |
| File cấu hình được tạo trong job và dùng ở job sau | Artifact hoặc dotenv report nếu phù hợp | Cần truyền dữ liệu có chủ đích |

Không dựa vào cache để đảm bảo job downstream có file đầu vào. Cache có thể hết hạn, bị eviction, không được restore hoặc có key khác. Nếu thiếu artifact phải làm job thất bại, hãy truyền artifact và kiểm tra file tồn tại.

## 10. Xử lý dependency có thể không được tạo bởi rules

Một job có thể không xuất hiện trong pipeline vì `rules`, `only/except` hoặc workflow conditions. Nếu job downstream bắt buộc `needs` một job không được tạo, pipeline có thể không hợp lệ.

Dùng `optional: true` khi dependency có thể vắng mặt và downstream được phép tiếp tục mà không cần nó:

~~~yaml
security-scan:
  stage: test
  script:
    - ./ci/security-scan.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

publish-report:
  stage: package
  needs:
    - job: build-api
      artifacts: true
    - job: security-scan
      optional: true
      artifacts: false
  script:
    - ./ci/publish-report.sh
~~~

Nếu `security-scan` có trong pipeline, `publish-report` vẫn đợi nó hoàn tất. Nếu scan job không được tạo, dependency optional được bỏ qua.

Chỉ dùng `optional: true` khi absence là một trạng thái hợp lệ theo policy. Không dùng nó để che việc thiếu một security gate hoặc test bắt buộc. Nếu production release luôn cần security scan, hãy điều chỉnh `rules` để scan được tạo trong mọi pipeline release liên quan, thay vì làm dependency thành optional.

## 11. Ràng buộc và giới hạn của needs

Khi thiết kế đồ thị, nhớ các quy tắc:

- `needs` chỉ tham chiếu job trong cùng pipeline; không dùng tên job như thể đó là dependency của một pipeline khác.
- Job không thể `needs` một job thuộc stage phía sau nó trong cấu hình stage thông thường; kiểm tra thứ tự stage và đồ thị để tránh dependency không hợp lệ.
- Một job có thể `needs` job trong cùng stage để tạo quan hệ thứ tự chi tiết.
- `needs: []` làm job bắt đầu ngay khi pipeline tạo, nên phải xem xét kỹ điều kiện bảo mật và side effect.
- `needs` có giới hạn số dependency mỗi job theo cấu hình GitLab; nếu đồ thị quá rộng, chia job hoặc gom artifact có chủ đích.
- Các job chạy `parallel` có thể tạo nhiều job instances. Khi chỉ cần một phần matrix, dùng `needs:parallel:matrix` nếu phiên bản GitLab hỗ trợ và kiểm tra thứ tự identifier.
- Với artifact từ nhiều job song song, tránh file trùng đường dẫn để không ghi đè ngoài ý muốn.

Nếu cần phụ thuộc qua pipeline khác, tìm đúng cơ chế dành cho parent-child hoặc multi-project pipeline, chẳng hạn `needs:pipeline:job` hoặc `needs:project` theo use case và phiên bản. `needs:project` lấy artifact từ pipeline thành công gần nhất của ref được chỉ định; nó không chờ một pipeline khác đang chạy hoàn tất. Không dùng nó thay cho quan hệ đồng bộ cần bảo đảm.

## 12. Giữ nguyên điều kiện release và side effect

DAG thay đổi thời điểm job có thể chạy. Vì vậy, khi di chuyển, rà soát đặc biệt các job:

- Deploy, rollback, migration và thay đổi traffic.
- Publish package, container image hoặc release tag.
- Ký artifact và tạo provenance.
- Thay đổi protected environment hoặc secret.
- Job có `resource_group`, `when: manual` hoặc approval gate.
- Job cleanup có thể xóa dữ liệu mà job khác cần.

Một deploy job phải chờ đúng artifact, test và security gate. Không để job deploy chạy chỉ vì stage trước đó đã bị thay bằng một dependency thiếu. Với môi trường production, giữ protected environment, required approvals, protected refs và quyền Runner phù hợp. `needs` không thay thế cơ chế bảo vệ môi trường.

Nếu nhiều pipeline có thể cùng deploy một môi trường, dùng `resource_group` hoặc cơ chế tuần tự hóa phù hợp. DAG cho phép job độc lập chạy đồng thời; nó không tự ngăn hai release cạnh tranh cùng cập nhật production.

## 13. Tính toán lợi ích bằng critical path

Trong pipeline tuần tự, tổng thời gian gần với tổng thời lượng các stage cộng queue/setup. Trong DAG, thời gian lý tưởng bị chi phối bởi đường đi dài nhất từ job đầu đến job cuối (critical path), cộng thời gian queue và truyền artifact.

Ví dụ:

| Job | Thời lượng giả định | Dependency |
| --- | ---: | --- |
| `build-api` | 4 phút | Không |
| `build-web` | 3 phút | Không |
| `test-api` | 5 phút | `build-api` |
| `test-web` | 2 phút | `build-web` |
| `package-release` | 1 phút | Cả hai build và test |
| `deploy-production` | 2 phút | Package |

Nếu Runner có capacity để chạy build song song và test song song, đường dài nhất là build API (4) + test API (5) + package (1) + deploy (2) = 12 phút, chưa tính queue/setup. Pipeline tuần tự có thể đợi build web kết thúc rồi mới bắt đầu test API, sau đó đợi test web dù test API đã xong; thời gian có thể gần 17 phút trong mô hình này.

Đây là ước lượng lý tưởng. Trong thực tế, nếu Runner chỉ có một slot, job không thể thực thi song song; nếu hai job tải cùng dependency lớn, thời gian transfer có thể tăng. Đo lại queue time và duration sau mỗi thay đổi để xác định lợi ích thật.

## 14. Kiểm thử đồ thị và rollout từng phần

Không chuyển toàn bộ pipeline cùng lúc nếu chưa hiểu đầy đủ các cạnh phụ thuộc. Chuyển từng nhánh, review graph và xác nhận output trước khi áp dụng rộng.

Checklist sau mỗi bước:

1. CI Lint chấp nhận cấu hình.
2. Pipeline graph thể hiện đúng các cạnh `needs`.
3. Job downstream chỉ tải artifact cần thiết.
4. File output có đúng đường dẫn, nội dung và phiên bản.
5. Test, security scan và quality gate vẫn chặn release khi thất bại.
6. `rules` tạo đúng tập job cho push, MR, tag, schedule và trigger.
7. Manual jobs và protected environment vẫn yêu cầu đúng phê duyệt.
8. Child/downstream pipeline vẫn nhận artifact theo cơ chế được thiết kế.
9. Job có side effect vẫn được tuần tự hóa.
10. Pipeline thành công và thất bại đều có log/report đủ để điều tra.

Nên kiểm thử tối thiểu các trường hợp:

| Tình huống | Kết quả cần xác nhận |
| --- | --- |
| Tất cả build/test thành công | Package và deploy được lập lịch theo policy |
| API test thất bại | Package/deploy không chạy nếu test là gate bắt buộc |
| Web test thất bại | Package/deploy không chạy nếu test là gate bắt buộc |
| Static analysis thất bại | Quality gate chặn release theo policy |
| Optional scan không được tạo | Downstream tiếp tục chỉ khi policy cho phép |
| Artifact thiếu hoặc hết hạn | Job downstream thất bại rõ ràng, không dùng cache thay thế |
| Pipeline MR | Không xuất hiện deploy production ngoài ý muốn |
| Pipeline tag/release | Manual gate và protected environment vẫn được giữ |
| Runner capacity thấp | Queue tăng được ghi nhận, không kết luận DAG không hiệu quả chỉ từ một lần chạy |

So sánh baseline và DAG bằng cùng loại commit, Runner class, cache state gần tương đương và cùng pipeline source. Ghi lại median/p95 pipeline duration, queue time, job failure rate và artifact transfer. Khi thay đổi gây sai khác hành vi hoặc không có lợi ích đáng kể, sửa hoặc rollback cạnh DAG liên quan trước khi mở rộng.

## 15. Quy trình migration đề xuất

Có thể triển khai theo các bước có thể review:

**Bước 1 — Chọn một luồng có ranh giới rõ.** Chọn một thành phần build/test độc lập, tránh bắt đầu bằng job deploy hoặc migration production.

**Bước 2 — Ghi lại input/output.** Xác định file đầu vào, artifact, report, cache và side effect của từng job.

**Bước 3 — Vẽ đồ thị hiện tại và đồ thị đích.** Đánh dấu prerequisite thực, dependency chỉ để chờ và các gate không được bỏ qua.

**Bước 4 — Thêm `needs` cho một nhánh.** Chỉ khai báo các job cần thiết; bật artifact transfer đúng nơi.

**Bước 5 — Chạy kiểm thử failure-path.** Cố ý làm test fail trong môi trường lab để xác nhận job downstream không vượt gate.

**Bước 6 — Mở rộng theo nhóm.** Chuyển các nhánh độc lập tiếp theo, kiểm tra artifact collision, optional dependency và capacity.

**Bước 7 — So sánh số liệu.** Đo critical path, queue, setup và transfer; xác định nút thắt mới nếu có.

**Bước 8 — Chuẩn hóa và ghi lại.** Cập nhật sơ đồ, mô tả job, owner và quy ước dependency để thay đổi pipeline sau này không làm đứt đồ thị.

## 16. Lỗi thường gặp khi chuyển sang DAG

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Pipeline không được tạo | `needs` trỏ tới job không được tạo bởi `rules` | Dùng `optional: true` nếu thực sự optional hoặc sửa rules để gate luôn tồn tại |
| Job bắt đầu quá sớm | Thiếu dependency bắt buộc hoặc dùng `needs: []` sai chỗ | Bổ sung job prerequisite và kiểm tra release gate |
| File build không có ở downstream | Thiếu `artifacts: true`, artifact path sai hoặc job upstream không upload artifact | Kiểm tra artifact declaration và job download log |
| Job chạy được nhưng dùng output cũ | Dựa vào cache hoặc tải artifact từ ref/pipeline không đúng | Truyền artifact gắn với job hiện tại |
| Test fail nhưng package vẫn chạy | Job test không nằm trong needs hoặc được đặt optional/allow_failure ngoài ý muốn | Khai báo test gate bắt buộc và rà soát policy |
| Job downstream tải quá nhiều file | Nhiều dependency để mặc định tải artifact dù không cần | Đặt `artifacts: false` cho dependency chỉ dùng để chờ |
| File bị ghi đè | Nhiều parallel jobs xuất cùng tên/path | Tạo thư mục riêng theo component hoặc matrix |
| Queue time tăng sau migration | Runner capacity không đủ cho mức song song mới | Điều chỉnh concurrency/capacity và theo dõi host resources |
| Child pipeline thiếu output | Dùng dependency cục bộ thay cho cơ chế cross-pipeline phù hợp | Dùng cơ chế artifact parent-child hoặc multi-project đúng mục đích |

## 17. Thực hành

Tạo một pipeline lab có hai nhánh độc lập: API và web. Ban đầu cấu hình chỉ bằng stage để quan sát hàng rào tuần tự. Ghi lại thời điểm bắt đầu/kết thúc từng job và thời gian pipeline.

Sau đó, thêm artifact cho từng build. Chuyển `test-api` sang `needs: build-api` và `test-web` sang `needs: build-web`. Thêm `static-analysis` với `needs: []` để kiểm tra một job độc lập có thể bắt đầu ngay.

Chuyển package job để chờ cả hai build và hai test. Chỉ tải artifact từ build; đặt `artifacts: false` cho test nếu package không cần file của chúng. Chuyển deploy sang chờ package và giữ manual/protected gate.

Tạo các tình huống API test fail, web test fail, artifact bị thiếu và scan job không được tạo. Xác nhận package/deploy không vượt qua gate bắt buộc, còn optional dependency chỉ được bỏ qua khi đúng policy. Cuối cùng, so sánh thời gian pipeline và queue time với baseline, vẽ DAG cuối cùng và ghi lại từng cạnh cùng lý do tồn tại.

## Tài liệu tham khảo

- [GitLab Docs: Make jobs start earlier with needs](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Control how jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: Pipeline editor and visualization](https://docs.gitlab.com/ci/pipeline_editor/)
- [GitLab Docs: Parent-child pipelines](https://docs.gitlab.com/ci/pipelines/downstream_pipelines/)
- [GitLab Docs: CI/CD YAML syntax reference](https://docs.gitlab.com/ci/yaml/)
