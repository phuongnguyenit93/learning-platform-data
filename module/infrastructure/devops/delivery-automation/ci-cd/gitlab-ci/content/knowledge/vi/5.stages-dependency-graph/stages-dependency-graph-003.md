# Job không cần chờ bằng needs rỗng

Thông thường, GitLab CI/CD chạy pipeline theo thứ tự stage: job ở stage sau chỉ bắt đầu khi các job bắt buộc ở stage trước hoàn thành thành công. Tuy nhiên, có những công việc độc lập với kết quả build hoặc kiểm thử. Nếu chúng không cần chờ bất kỳ job nào khác, ta có thể khai báo `needs: []` để GitLab cho phép chúng bắt đầu ngay khi pipeline được tạo và có runner phù hợp.

Bài học thuộc chương **Stage và đồ thị phụ thuộc** của module **Thực hành thiết kế pipeline GitLab CI/CD bằng .gitlab-ci.yml**. Người học sẽ hiểu cách `needs: []` bỏ phụ thuộc vào các stage trước, phân biệt nó với job chạy theo thứ tự stage và job dùng danh sách `needs` thông thường, đồng thời nhận biết ảnh hưởng tới artifact và cách thiết kế pipeline an toàn.

## 1. Cách pipeline chạy theo stage mặc định

Khi file `.gitlab-ci.yml` khai báo các stage, GitLab nhóm job theo stage và điều phối theo thứ tự đã khai báo. Nếu job không có cấu hình phụ thuộc riêng, các job trong stage sau chờ những job bắt buộc ở stage trước hoàn tất thành công.

Ví dụ:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - echo "Build ứng dụng"

unit_tests:
  stage: test
  script:
    - echo "Chạy unit test"

package_app:
  stage: package
  script:
    - echo "Đóng gói ứng dụng"
```

Luồng thực thi mặc định:

1. GitLab tạo pipeline và đưa job `build_app` vào hàng đợi.
2. Khi `build_app` hoàn thành thành công, job `unit_tests` có thể bắt đầu.
3. Khi các job bắt buộc ở stage `test` hoàn thành thành công, `package_app` có thể bắt đầu.

Nếu có nhiều job trong cùng một stage, chúng có thể chạy song song khi runner và tài nguyên đáp ứng. Stage sau vẫn chờ các job bắt buộc của stage trước hoàn thành.

Cách chạy theo stage dễ đọc và phù hợp với pipeline tuần tự đơn giản. Nhưng đôi khi có một job chỉ đọc mã nguồn, kiểm tra metadata hoặc xác minh quy tắc repository. Job đó không cần file build, artifact hay kết quả kiểm thử. Chờ toàn bộ stage trước hoàn thành sẽ làm tăng thời gian chờ không cần thiết.

## 2. Ý nghĩa của needs: []

Khai báo `needs: []` nghĩa là job không phụ thuộc vào job nào khác trong pipeline. GitLab có thể lập lịch job ngay khi pipeline được tạo, bất kể job được đặt trong stage nào.

Ví dụ:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - echo "Build ứng dụng"

unit_tests:
  stage: test
  script:
    - echo "Chạy unit test"

repository_check:
  stage: package
  needs: []
  script:
    - echo "Kiểm tra metadata và quy tắc repository"
```

Trong ví dụ này, `repository_check` được đặt ở stage `package` nhưng không cần chờ `build_app` hoặc `unit_tests`. Job có thể bắt đầu cùng thời điểm với `build_app`, miễn là GitLab đã tạo pipeline, job được đưa vào pipeline theo các điều kiện cấu hình và có runner phù hợp để nhận job.

Điều đó cho thấy stage vẫn có ý nghĩa để nhóm job và hiển thị pipeline, nhưng với job dùng `needs: []`, thứ tự stage không còn là điều kiện chờ. Đồ thị phụ thuộc của job mới quyết định nó cần chờ ai.

### Những điều needs: [] không làm

`needs: []` không:

- Bỏ qua việc kiểm tra cú pháp và tạo pipeline.
- Buộc job chạy nếu `rules` hoặc `workflow: rules` không đưa nó vào pipeline.
- Tự tạo runner hoặc bảo đảm có runner sẵn sàng.
- Làm cho script thành công; mã thoát của script vẫn quyết định kết quả job.
- Tự lấy artifact từ các job build hoặc test trước đó.

Job vẫn cần runner, quyền truy cập và các biến cần thiết. Nếu runner không phù hợp hoặc đang bận, job có thể ở trạng thái pending dù không có phụ thuộc.

## 3. So sánh ba cách khai báo phụ thuộc

Có thể phân biệt ba trường hợp thường gặp:

| Cấu hình | Điều kiện bắt đầu | Mục đích |
|---|---|---|
| Không khai báo `needs` | Theo thứ tự stage mặc định | Pipeline tuần tự, job chờ stage trước |
| `needs: []` | Không chờ job nào; có thể chạy ngay khi pipeline được tạo | Job độc lập với các bước khác |
| `needs: [build_app]` hoặc danh sách job | Chờ các job được liệt kê hoàn thành | Tạo luồng DAG, chỉ chờ những đầu vào thực sự cần |

Ví dụ dùng danh sách `needs`:

```yaml
stages:
  - build
  - test
  - package

build_app:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    paths:
      - dist/

unit_tests:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - ./ci/test-built-app.sh

package_app:
  stage: package
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/package.sh
```

`unit_tests` chỉ cần chờ `build_app` và nhận artifact của job đó. `package_app` chờ cả build và kiểm thử, đồng thời chỉ tải artifact từ `build_app`. Các job khác trong những stage trước không tự động trở thành phụ thuộc của job có `needs`.

Với `needs: []`, danh sách phụ thuộc hoàn toàn rỗng. Job không cần chờ build hay test và cũng không nhận artifact từ các job đó qua cơ chế `needs`. Vì vậy, chỉ dùng khai báo rỗng khi script thực sự có thể chạy độc lập.

## 4. needs rỗng ảnh hưởng đến artifact như thế nào?

Đây là điểm cần chú ý khi chuyển một job từ thứ tự stage mặc định sang `needs: []`.

Khi job không khai báo `needs`, GitLab mặc định tải artifact từ các job ở những stage trước, nếu artifact được tạo và còn hiệu lực. Khi job khai báo `needs`, GitLab chỉ tải artifact từ những job được liệt kê trong `needs` và được phép cung cấp artifact. Với danh sách rỗng, không có job nguồn nào được liệt kê, nên job không nhận artifact từ các job trước theo cơ chế này.

Ví dụ:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - mkdir -p dist
    - echo "Nội dung ứng dụng" > dist/app.txt
  artifacts:
    paths:
      - dist/

check_repository:
  stage: test
  needs: []
  script:
    - echo "Kiểm tra cấu trúc repository"
    - test -f .gitlab-ci.yml

test_built_app:
  stage: test
  needs:
    - job: build_app
      artifacts: true
  script:
    - test -f dist/app.txt
    - echo "Đã nhận artifact build"
```

`check_repository` chỉ kiểm tra file cấu hình trong repository, vì vậy không cần artifact. Nó có thể chạy ngay và không tải artifact của `build_app`.

`test_built_app` cần file `dist/app.txt` do `build_app` tạo ra, nên phải khai báo `needs` trỏ tới job tạo artifact và bật tải artifact. Nếu đổi job này thành `needs: []`, file `dist/app.txt` sẽ không được cung cấp từ job build; kiểm tra file sẽ thất bại.

Khi job cần dữ liệu đầu ra của job khác, hãy khai báo phụ thuộc rõ ràng. Không dùng `needs: []` chỉ vì muốn job bắt đầu sớm hơn nếu công việc thực tế vẫn cần artifact hoặc kết quả từ bước trước.

## 5. Quan sát đồ thị phụ thuộc

Giả sử pipeline có bốn job:

- `build_app` tạo artifact ứng dụng.
- `repository_check` kiểm tra metadata repository và có `needs: []`.
- `unit_tests` cần artifact từ `build_app`.
- `package_app` cần build thành công và unit test hoàn thành.

Đồ thị phụ thuộc:

```mermaid
flowchart TD
    A[Pipeline được tạo] --> B[repository_check<br/>needs: []]
    A --> C[build_app]
    C --> D[unit_tests<br/>needs: build_app]
    C --> E[package_app<br/>needs: build_app và unit_tests]
    D --> E
```

`repository_check` có thể chạy song song với `build_app`. `unit_tests` chỉ bắt đầu khi build hoàn thành và artifact được cung cấp. `package_app` chờ các đầu vào được khai báo.

Đồ thị giúp trả lời câu hỏi quan trọng: job cần kết quả của ai để làm việc? Nếu câu trả lời là không cần job nào, `needs: []` có thể phù hợp. Nếu cần một artifact hoặc kết quả kiểm thử, hãy khai báo job nguồn trong `needs`.

## 6. Khi nào nên sử dụng needs: []?

`needs: []` hữu ích khi job thực sự độc lập với những job khác. Một số trường hợp phù hợp:

- Kiểm tra định dạng hoặc cú pháp file cấu hình được lưu trong repository.
- Kiểm tra metadata, tên nhánh, quy ước commit hoặc cấu trúc thư mục.
- Chạy một kiểm tra nhanh chỉ cần mã nguồn đã checkout.
- Tạo báo cáo thông tin không cần artifact từ build.
- Kiểm tra tài liệu hoặc license mà không cần sản phẩm được biên dịch.

Ví dụ một job kiểm tra nhanh:

```yaml
stages:
  - build
  - test

build_app:
  stage: build
  script:
    - ./ci/build.sh

lint_pipeline_config:
  stage: test
  needs: []
  image: alpine:3.20
  script:
    - test -f .gitlab-ci.yml
    - echo "Đã tìm thấy cấu hình pipeline"
```

Job `lint_pipeline_config` không cần chờ build vì chỉ kiểm tra sự tồn tại của file cấu hình. Nếu cần thực thi công cụ lint YAML thật, hãy bổ sung công cụ và lệnh tương ứng vào image hoặc script.

Không nên dùng `needs: []` cho các job như:

- Kiểm thử cần binary hoặc artifact do job build tạo ra.
- Đóng gói cần thư mục đầu ra từ bước build.
- Triển khai cần image hoặc package đã được kiểm tra.
- Job cần kết quả kiểm thử bảo mật trước khi phát hành.

Các công việc này cần phụ thuộc rõ ràng vào job tạo dữ liệu hoặc xác nhận điều kiện trước đó.

## 7. Rủi ro khi bỏ qua phụ thuộc

Một job đặt trong stage `deploy` với `needs: []` có thể bắt đầu ngay khi pipeline được tạo, kể cả khi build và test chưa hoàn thành. Nếu script của job đó có quyền triển khai, cấu hình này có thể tạo ra luồng phát hành không an toàn.

Ví dụ cấu hình không phù hợp:

```yaml
stages:
  - build
  - test
  - deploy

build_app:
  stage: build
  script:
    - ./ci/build.sh

unit_tests:
  stage: test
  script:
    - ./ci/test.sh

deploy_production:
  stage: deploy
  needs: []
  script:
    - ./ci/deploy-production.sh
```

`deploy_production` không chờ build hoặc test. Nó có thể được lên lịch ngay khi pipeline bắt đầu. Đây là cấu hình nguy hiểm nếu ý định là chỉ phát hành phiên bản đã build và kiểm thử thành công.

Cấu hình phù hợp cần nêu rõ phụ thuộc:

```yaml
deploy_production:
  stage: deploy
  needs:
    - job: build_app
      artifacts: true
    - job: unit_tests
      artifacts: false
  script:
    - ./ci/deploy-production.sh
```

Ngoài phụ thuộc, job triển khai còn cần các điều kiện bảo vệ phù hợp như môi trường được bảo vệ, quyền người dùng, điều kiện nhánh hoặc phê duyệt thủ công tùy chính sách tổ chức. Chỉ định nghĩa đúng đồ thị phụ thuộc không thay thế toàn bộ cơ chế kiểm soát phát hành.

## 8. Kết hợp needs: [] với rules và stage

Job có `needs: []` vẫn chịu tác động của các điều kiện đưa job vào pipeline. Ví dụ:

```yaml
quick_check:
  stage: test
  needs: []
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - echo "Kiểm tra nhanh cho merge request"
```

Job này không chờ job nào khác, nhưng chỉ xuất hiện khi pipeline được tạo từ sự kiện merge request. Nếu rule không khớp, job không được thêm vào pipeline.

Cần phân biệt hai câu hỏi:

- **Job có được đưa vào pipeline không?** GitLab đánh giá `workflow: rules` và `rules` để quyết định.
- **Nếu job được đưa vào pipeline, nó phải chờ ai?** `needs` xác định phụ thuộc; danh sách rỗng nghĩa là không chờ job nào.

Stage vẫn có thể giúp phân loại job trong giao diện. Nhưng với `needs: []`, stage không tạo ra rào cản chờ các stage trước. Vì vậy, khi xem pipeline, đừng suy luận thời điểm chạy chỉ dựa vào tên stage; hãy kiểm tra cấu hình phụ thuộc.

## 9. Bài thực hành: so sánh job theo stage và needs rỗng

Thực hiện trong nhánh thử nghiệm hoặc project sandbox. Sử dụng các lệnh kiểm tra không có quyền thay đổi môi trường phát hành.

**Bước 1 — Tạo pipeline theo stage mặc định.**

```yaml
stages:
  - build
  - test

build_demo:
  stage: build
  script:
    - echo "Bắt đầu build"
    - sleep 10
    - echo "Build hoàn tất"

check_demo:
  stage: test
  script:
    - echo "Kiểm tra độc lập"
```

Chạy pipeline và quan sát: `check_demo` chờ stage build hoàn tất dù script của nó không dùng kết quả build.

**Bước 2 — Thêm needs rỗng.**

Thay job `check_demo` bằng:

```yaml
check_demo:
  stage: test
  needs: []
  script:
    - echo "Kiểm tra độc lập, không chờ build"
```

Chạy pipeline lần nữa. Quan sát thời điểm `check_demo` bắt đầu so với `build_demo`. Job có thể chạy ngay khi pipeline được tạo và runner sẵn sàng, trong khi build vẫn đang chạy.

**Bước 3 — Kiểm tra artifact.**

Tạo một job build có artifact và một job test cần file đó. So sánh job dùng `needs: []` với job khai báo `needs` trỏ tới job build. Xác nhận chỉ job khai báo nguồn artifact mới nhận file đầu ra tương ứng.

**Bước 4 — Kiểm tra điều kiện job.**

Thêm `rules` để job chỉ xuất hiện trên merge request. Chạy pipeline từ nhánh hoặc sự kiện khác nhau và quan sát sự khác biệt giữa việc job được chọn và việc job phải chờ.

**Bước 5 — Kiểm tra đồ thị trước khi áp dụng.**

Vẽ các job và mũi tên phụ thuộc. Xác định job nào độc lập, job nào cần artifact, job nào phải chờ kiểm thử và job nào có quyền triển khai. Chỉ dùng `needs: []` cho job thực sự không cần đầu vào từ job khác.

Khi hoàn thành, người học cần giải thích được:

1. Vì sao job ở stage sau có thể chạy trước job ở stage trước khi khai báo `needs: []`?
2. Job có `needs: []` cần runner và điều kiện gì để bắt đầu?
3. Vì sao job có `needs: []` không nhận artifact từ job build trước đó?
4. Khi nào nên dùng danh sách `needs` có job cụ thể?
5. Vì sao không nên đặt `needs: []` cho job triển khai cần chờ build và test?

## 10. Nguyên tắc thiết kế

Khi tối ưu thời gian pipeline, hãy bắt đầu từ dữ liệu và kết quả mà từng job thực sự cần. Job độc lập có thể chạy sớm bằng `needs: []`. Job cần artifact hoặc kết quả của job khác phải khai báo các phụ thuộc đó. Job triển khai cần chờ đầy đủ những bước xác nhận chất lượng và bảo vệ phát hành.

Đồ thị phụ thuộc nên phản ánh quan hệ dữ liệu và điều kiện thực tế. Khai báo ít phụ thuộc hơn có thể rút ngắn thời gian chờ, nhưng bỏ một phụ thuộc cần thiết sẽ khiến job chạy thiếu đầu vào hoặc bỏ qua cổng chất lượng. Hãy kiểm tra cả thứ tự chạy, artifact được truyền và trạng thái pipeline sau khi thay đổi.

## 11. Kết luận

`needs: []` khai báo một job không phụ thuộc vào job nào khác. Job có thể bắt đầu ngay khi pipeline được tạo và runner phù hợp sẵn sàng, kể cả khi job nằm ở stage phía sau. Cấu hình này hữu ích cho kiểm tra nhanh và các công việc độc lập, giúp giảm thời gian chờ theo stage.

Vì job không có job nguồn trong danh sách `needs`, nó cũng không nhận artifact từ các job trước qua cơ chế phụ thuộc này. Khi công việc cần dữ liệu build, kết quả test hoặc điều kiện phát hành, hãy khai báo job nguồn rõ ràng. Đồ thị phụ thuộc chính xác giúp pipeline chạy song song an toàn và phản ánh đúng trình tự giao phần mềm.

