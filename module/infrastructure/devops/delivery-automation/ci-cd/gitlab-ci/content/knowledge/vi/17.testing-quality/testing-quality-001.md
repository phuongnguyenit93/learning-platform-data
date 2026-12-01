# Phân chia kiểm thử đơn vị, tích hợp và đầu cuối thành các job phù hợp

Bài học này thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Module hướng dẫn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Một pipeline kiểm thử tốt không gom mọi loại test vào một lệnh duy nhất. Kiểm thử đơn vị, kiểm thử tích hợp và kiểm thử đầu cuối có phạm vi, tốc độ, phụ thuộc và cách chẩn đoán khác nhau. Tách chúng thành các job phù hợp giúp phản hồi lỗi nhanh, cấp đúng dịch vụ và tài nguyên cho từng loại test, đồng thời làm rõ chất lượng mà mỗi bước đang xác nhận.

Sau bài học, người học có thể phân biệt ba tầng kiểm thử, thiết kế job và stage tương ứng trong `.gitlab-ci.yml`, khai báo dependency và service cần thiết, thu thập báo cáo kiểm thử, tổ chức test song song và xử lý các test chậm hoặc không ổn định.

## 1. Phân biệt ba tầng kiểm thử

Ba tầng test khác nhau chủ yếu ở phạm vi mà chúng xác minh và số lượng thành phần thật cần tham gia.

| Loại kiểm thử | Phạm vi xác minh | Phụ thuộc thường gặp | Tốc độ và chi phí | Lỗi thường phát hiện |
| --- | --- | --- | --- | --- |
| Unit test | Một hàm, lớp hoặc thành phần nhỏ được cô lập | Mã nguồn, thư viện test, mock/fake | Nhanh, thường chạy nhiều test | Logic sai, điều kiện biên, xử lý dữ liệu và ngoại lệ |
| Integration test | Tương tác giữa nhiều thành phần hoặc với hệ thống phụ trợ | Database, cache, message broker, filesystem hoặc API test | Trung bình; cần khởi động dịch vụ và chuẩn bị dữ liệu | Sai truy vấn, mapping, transaction, serialization, giao tiếp và cấu hình |
| End-to-end (E2E) test | Luồng nghiệp vụ từ điểm vào của người dùng đến kết quả cuối | Ứng dụng chạy thật, frontend/API, database, dịch vụ liên quan và trình duyệt hoặc client | Chậm và tốn tài nguyên hơn | Luồng nghiệp vụ hỏng, tích hợp giữa nhiều lớp, điều hướng và cấu hình môi trường |

Ví dụ với chức năng đặt hàng:

- Unit test xác minh hàm tính tổng tiền áp dụng đúng giảm giá và thuế.
- Integration test xác minh service đặt hàng ghi dữ liệu đúng vào PostgreSQL và phát sự kiện đến message broker.
- E2E test đăng nhập, thêm sản phẩm vào giỏ, thanh toán bằng cổng giả lập và xác nhận đơn hàng xuất hiện trong giao diện.

Một test không được phân loại chỉ dựa trên tên thư mục hoặc framework. Hãy nhìn vào các thành phần thật mà test cần khởi chạy. Test gọi database thật thường là integration test; test đi qua trình duyệt và toàn bộ luồng ứng dụng thường là E2E.

## 2. Thiết kế job theo đặc điểm của từng loại test

Một job nên có một mục tiêu kiểm thử rõ ràng, thời gian chạy có thể quan sát và tập phụ thuộc tối thiểu. Có thể tổ chức các stage như sau:

```mermaid
flowchart TD
    A[Commit hoặc merge request] --> B[Build]
    B --> C[Unit tests]
    B --> D[Integration tests]
    C --> E[Quality gate]
    D --> E
    E --> F[Deploy review environment]
    F --> G[End-to-end tests]
    G --> H[Package hoặc release]
```

Unit và integration test có thể chạy song song sau khi build hoàn tất. E2E test thường chạy sau khi ứng dụng đã được triển khai vào một môi trường kiểm thử riêng. Pipeline có thể dùng `needs` để diễn đạt dependency trực tiếp, tránh buộc một job phải chờ những job không liên quan.

### Unit test job

Unit test thường không cần database hay dịch vụ ngoài. Job nên tập trung vào việc cài dependency, chạy test nhanh và xuất báo cáo:

```yaml
unit-tests:
  stage: test
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
    paths:
      - reports/unit/
    expire_in: 1 week
```

Job này có thể dùng image build chung, cache dependency và runner phổ thông. Không cần khai báo service container nếu test đã mock hoặc fake các phụ thuộc bên ngoài. Nếu unit test cần truy cập mạng hoặc database thật, hãy xem lại ranh giới test vì nó có thể đang kiểm tra nhiều hơn một đơn vị nhỏ.

### Integration test job

Integration test cần các thành phần thực tế mà ứng dụng tương tác. Khai báo chúng bằng `services` hoặc chuẩn bị môi trường test riêng. Ví dụ dùng PostgreSQL:

```yaml
integration-tests:
  stage: test
  image: node:22-bookworm
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-test-only"
    DATABASE_URL: "postgres://runner:ci-test-only@db:5432/app_test"
  script:
    - ./scripts/wait-for-postgres.sh db 5432
    - ./scripts/test-integration.sh
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    paths:
      - reports/integration/
    expire_in: 1 week
```

Mật khẩu trong ví dụ chỉ dùng cho database tạm của CI, không dùng cho môi trường thật. Với dữ liệu nhạy cảm hoặc dịch vụ dùng chung, hãy quản lý credential qua CI/CD variables/secrets và chỉ cấp cho job cần thiết.

Job cần kiểm tra readiness trước khi chạy test. Container ở trạng thái running chưa chắc database đã sẵn sàng nhận kết nối. Script `wait-for-postgres.sh` nên thử kết nối trong thời gian giới hạn, trả lỗi rõ ràng nếu hết thời gian và không lặp vô hạn.

### End-to-end test job

E2E test cần ứng dụng đang chạy. Có thể triển khai một review environment riêng cho pipeline hoặc khởi chạy stack tạm thời trong job. Ví dụ job E2E nhận URL của môi trường review:

```yaml
e2e-tests:
  stage: e2e
  image: mcr.microsoft.com/playwright:v1.51.0-noble
  variables:
    E2E_BASE_URL: "$REVIEW_APP_URL"
  script:
    - test -n "$E2E_BASE_URL"
    - ./scripts/wait-for-http.sh "$E2E_BASE_URL/health"
    - npx playwright test
  artifacts:
    when: always
    reports:
      junit: reports/e2e/junit.xml
    paths:
      - reports/e2e/
      - test-results/
    expire_in: 1 week
```

Image Playwright cần tương thích với phiên bản Playwright trong dự án; nên pin phiên bản image phù hợp thay vì dùng tag thay đổi tùy ý. `REVIEW_APP_URL` phải được tạo từ job deploy review hoặc được cung cấp bởi môi trường test đã quản lý. Nếu E2E test cần dữ liệu, hãy seed dữ liệu riêng cho pipeline và dọn sau khi chạy.

## 3. Dùng stages và needs để thể hiện dependency

`stages` nhóm job theo chặng và cung cấp thứ tự mặc định. Job ở cùng stage có thể chạy song song khi runner và tài nguyên cho phép. `needs` cho phép job khai báo phụ thuộc trực tiếp, nhờ đó pipeline có thể bắt đầu công việc sớm hơn khi đầu vào đã sẵn sàng.

Ví dụ:

```yaml
stages:
  - build
  - test
  - deploy-review
  - e2e

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/

unit-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/test-integration.sh dist/

deploy-review:
  stage: deploy-review
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - ./scripts/deploy-review.sh dist/
  environment:
    name: review/$CI_COMMIT_REF_SLUG

e2e-tests:
  stage: e2e
  needs:
    - job: deploy-review
      artifacts: false
  script:
    - ./scripts/test-e2e.sh "$REVIEW_APP_URL"
```

`unit-tests` và `integration-tests` cùng chờ build nhưng có thể chạy song song. Job integration nhận artifact vì cần đầu ra build; unit test chỉ cần trạng thái build nên không tải artifact. Job deploy review đợi build và cả hai nhóm test. E2E test chỉ bắt đầu sau khi môi trường review đã sẵn sàng.

Trong pipeline thực tế, `deploy-review` cần cung cấp URL cho `e2e-tests` bằng một cơ chế rõ ràng, ví dụ dotenv report được tạo từ URL môi trường hoặc biến environment có scope phù hợp. Không giả định biến shell của job trước tự động tồn tại trong job sau.

## 4. Chọn runner và image phù hợp cho từng tầng

Không nhất thiết mọi loại test phải chạy trên cùng runner hoặc cùng image. Chọn môi trường theo công cụ và quyền mà test cần:

| Job | Image/runner thường dùng | Yêu cầu đáng chú ý |
| --- | --- | --- |
| Unit | Image build của dự án; runner Linux phổ thông | JDK/Node/.NET SDK phù hợp, dependency cache và tài nguyên vừa phải |
| Integration | Image build cộng service database/cache/broker | Network giữa job và service, readiness, port và dữ liệu test cô lập |
| E2E | Image browser automation hoặc client test | Browser/driver tương thích, đủ CPU/RAM, URL môi trường và quyền truy cập giới hạn |

Nếu E2E test cần browser, tránh cài browser và driver khác phiên bản trong mỗi lần chạy. Dùng image đã chuẩn hóa theo phiên bản framework test. Nếu integration test cần database, dùng service container riêng theo job thay vì database dùng chung lâu dài nếu có thể.

Runner có quyền truy cập staging hoặc production không nên được dùng tùy tiện cho test từ fork hoặc mã chưa được tin cậy. Hãy tách runner theo mức độ tin cậy, protected refs và quyền environment. Test không cần secret production thì không được cấp secret đó.

## 5. Quản lý dữ liệu kiểm thử

Dữ liệu test quyết định tính lặp lại của kết quả. Ba tầng kiểm thử thường có cách chuẩn bị và dọn dữ liệu khác nhau:

- **Unit:** dùng fixture, factory, mock hoặc fake trong bộ nhớ. Test không nên phụ thuộc thứ tự chạy hoặc dữ liệu dùng chung.
- **Integration:** tạo database/schema hoặc namespace riêng cho job; chạy migration và seed dữ liệu tối thiểu; dọn dữ liệu khi kết thúc hoặc dùng service tạm có vòng đời theo job.
- **E2E:** tạo tenant/user/cart/order riêng cho mỗi pipeline hoặc shard; tránh dùng tài khoản và dữ liệu chung khiến các test tranh chấp.

Không đưa dữ liệu cá nhân hoặc production dump chưa được xử lý vào test environment. Dữ liệu kiểm thử nên giả lập, được ẩn danh hoặc chỉ chứa thông tin tổng hợp. Credential dùng cho test phải có quyền nhỏ, vòng đời ngắn và không truy cập tài nguyên production.

### Tránh test phụ thuộc thứ tự

Một test cần tự chuẩn bị dữ liệu và dọn phần mình tạo. Nếu test B chỉ chạy được sau test A vì A tạo một record dùng chung, việc chạy song song có thể làm kết quả không ổn định. Hãy dùng fixture độc lập, transaction rollback hoặc namespace riêng để test có thể chạy theo bất kỳ thứ tự nào.

### Cô lập giữa pipeline và shard

Khi nhiều pipeline chạy cùng lúc, dùng định danh duy nhất dựa trên `CI_PIPELINE_ID`, `CI_JOB_ID` hoặc shard index để tạo schema/tenant riêng. Không dùng tên database cố định chung cho mọi pipeline nếu runner có thể thực thi đồng thời.

Ví dụ:

```yaml
integration-tests:
  variables:
    TEST_SCHEMA: "ci_${CI_PIPELINE_ID}_${CI_JOB_ID}"
  script:
    - ./scripts/create-test-schema.sh "$TEST_SCHEMA"
    - ./scripts/test-integration.sh "$TEST_SCHEMA"
  after_script:
    - ./scripts/drop-test-schema-if-exists.sh "$TEST_SCHEMA"
```

`after_script` có thể chạy khi `script` thất bại, nhưng không phải cơ chế cleanup bảo đảm trong mọi trường hợp như runner bị kill hoặc host mất kết nối. Với tài nguyên bên ngoài, nên có TTL hoặc cơ chế dọn định kỳ để thu hồi dữ liệu bị bỏ lại.

## 6. Thu thập báo cáo và chất lượng kiểm thử

GitLab có thể hiển thị báo cáo JUnit, coverage và một số báo cáo chất lượng trong giao diện merge request/pipeline. Job cần tạo đúng định dạng và đường dẫn đã khai báo.

```yaml
unit-tests:
  script:
    - ./scripts/test-unit.sh --junit reports/unit.xml
  artifacts:
    when: always
    reports:
      junit: reports/unit.xml
    paths:
      - reports/unit.xml
    expire_in: 7 days
```

`reports:junit` cho phép GitLab đọc kết quả test và hiển thị tổng số test, test thất bại và thông tin liên quan. `paths` giúp người dùng tải file report như artifact thông thường. Đảm bảo report được tạo kể cả khi test thất bại nếu muốn điều tra; `when: always` không thể tạo report nếu tiến trình bị dừng trước khi ghi file.

### Coverage

Coverage có thể được lấy từ report định dạng được GitLab hỗ trợ hoặc từ output của test tool qua `coverage:` regex. Regex phải khớp với dòng output thực tế của công cụ. Không dùng một regex chung cho mọi ngôn ngữ/framework nếu định dạng output khác nhau.

Ví dụ minh họa:

```yaml
unit-tests:
  script:
    - ./scripts/test-with-coverage.sh
  coverage: '/TOTAL.*\s+(\d{1,3}%)/'
```

Regex chỉ là ví dụ; hãy kiểm tra output của công cụ test trong project để tránh báo cáo coverage rỗng hoặc sai. Nếu cần ngưỡng tối thiểu, tạo quality gate riêng hoặc dùng cấu hình coverage threshold của công cụ test để làm job thất bại khi không đạt yêu cầu.

### Artifact không chứa secrets

Report và log test có thể chứa request header, token, connection string hoặc dữ liệu nhạy cảm. Chỉ lưu thư mục báo cáo cần thiết, redaction dữ liệu nhạy cảm và đặt `expire_in` phù hợp. Không upload toàn bộ workspace chỉ để giữ một file JUnit.

## 7. Chạy test song song có kiểm soát

Unit test thường có thể chia nhỏ theo package/module vì chạy nhanh và ít phụ thuộc. Integration và E2E cũng có thể chia shard, nhưng cần cô lập dữ liệu và tránh tranh chấp tài nguyên.

GitLab hỗ trợ `parallel` để chạy nhiều instance của cùng job:

```yaml
unit-tests:
  stage: test
  parallel: 4
  script:
    - ./scripts/test-unit.sh --shard "$CI_NODE_INDEX/$CI_NODE_TOTAL"
```

`CI_NODE_INDEX` và `CI_NODE_TOTAL` có thể dùng để phân chia test nếu công cụ hỗ trợ. Với `parallel: 4`, GitLab tạo bốn job instance. Nếu script không phân chia test theo index, cả bốn job có thể chạy lại cùng một bộ test, tốn tài nguyên mà không rút ngắn thời gian.

Có thể dùng `parallel:matrix` để chạy test trên nhiều phiên bản runtime hoặc hệ điều hành:

```yaml
compatibility-tests:
  stage: test
  parallel:
    matrix:
      - JAVA_VERSION: [17, 21]
        OS_IMAGE: ["ubuntu", "alpine"]
  image: "registry.example.invalid/ci/java-$JAVA_VERSION:$OS_IMAGE"
  script:
    - java -version
    - ./scripts/test-compatibility.sh
```

Image được tạo từ biến matrix phải tồn tại và phù hợp với từng tổ hợp. Ví dụ này cần registry có các image tương ứng; không nên dùng chuỗi động nếu GitLab không thể phân giải image hoặc nếu tag không được quản lý. Với E2E test, giới hạn số shard để tránh quá tải môi trường review hoặc dịch vụ bên ngoài.

## 8. Chọn test chạy theo loại pipeline

Không nhất thiết chạy toàn bộ E2E suite trên mọi push. Có thể chạy unit test nhanh cho mọi branch/MR, integration test cho các thay đổi liên quan backend, và E2E đầy đủ trên merge request hoặc branch mặc định.

Ví dụ dùng `rules`:

```yaml
unit-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_PIPELINE_SOURCE == "push"'
  script:
    - ./scripts/test-unit.sh

integration-tests:
  stage: test
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/test-integration.sh

e2e-tests:
  stage: e2e
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  script:
    - ./scripts/test-e2e.sh
```

`rules` được đánh giá theo thứ tự. Nếu không có quy tắc nào khớp, job không được thêm vào pipeline. Trong project thực tế, hãy phối hợp `workflow:rules` với job rules để tránh tạo pipeline push và merge request trùng lặp ngoài ý muốn.

Không dùng rules để bỏ qua test bắt buộc chỉ vì thời gian chạy dài. Nếu E2E suite quá chậm, hãy phân shard, chọn subset theo thay đổi có căn cứ hoặc chạy full suite ở một điểm kiểm soát rõ ràng trước phát hành.

## 9. Xử lý flaky tests và timeout

Flaky test là test có lúc pass, lúc fail với cùng mã và điều kiện đầu vào do timing, dữ liệu dùng chung, phụ thuộc mạng, thứ tự chạy hoặc môi trường không ổn định. Retry có thể giúp pipeline bớt bị chặn bởi lỗi tạm thời, nhưng không nên che giấu test lỗi.

Một số nguyên nhân phổ biến:

- E2E test chờ theo thời gian cố định thay vì đợi điều kiện UI/API.
- Integration test dùng chung database, port hoặc tài khoản giữa nhiều job.
- Test phụ thuộc thứ tự hoặc dữ liệu còn lại từ lần chạy trước.
- Service chưa sẵn sàng nhưng test đã bắt đầu.
- Test phụ thuộc dịch vụ bên ngoài, mạng công cộng hoặc giới hạn rate.
- Runner thiếu CPU/RAM khi nhiều job chạy song song.
- Test không dọn process, container hoặc dữ liệu tạm.

Biện pháp xử lý:

1. Dùng readiness/condition-based wait thay cho sleep cố định nếu có thể.
2. Cô lập dữ liệu, schema, tenant và tài khoản theo pipeline/job.
3. Đặt timeout phù hợp cho từng test và cho toàn job.
4. Lưu screenshot, browser trace, service log hoặc report khi fail, nhưng redaction secrets.
5. Theo dõi tần suất flaky và gán owner để sửa nguyên nhân.
6. Chỉ retry lỗi có khả năng tạm thời; không biến retry thành quality gate thay thế.

GitLab có thể cấu hình `retry` cho job, nhưng retry toàn bộ job có thể chạy lại nhiều test đã pass và làm tăng tải. Nếu framework test hỗ trợ retry từng test, hãy dùng có giới hạn và báo cáo test flaky riêng. Một test chỉ pass sau retry vẫn cần được điều tra.

## 10. Chẩn đoán khi một tầng kiểm thử thất bại

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Unit test fail nhanh | Logic, fixture, dependency hoặc compile lỗi | Đọc assertion/stack trace và chạy lại test độc lập |
| Integration test connection refused | Service chưa ready, sai alias/port hoặc container không cùng network | Kiểm tra service log, readiness, hostname và port |
| Integration test fail khi chạy song song | Dữ liệu/schema/port dùng chung hoặc test phụ thuộc thứ tự | Tách namespace theo job và kiểm tra cleanup |
| E2E test timeout | Ứng dụng chưa ready, browser mismatch, selector không ổn định hoặc môi trường chậm | Kiểm tra health endpoint, browser version, trace và screenshot |
| Job không có report | Test tool không tạo file, đường dẫn sai hoặc job dừng trước khi ghi report | Kiểm tra log, `artifacts:reports` và workspace |
| Job test không xuất hiện | `rules` hoặc `workflow:rules` không khớp | Kiểm tra pipeline source, ref và thứ tự rules |
| Job pending | Không có runner phù hợp hoặc hết concurrency | Kiểm tra tags, runner, resource và trạng thái dependency |
| Test chỉ fail trên CI | Khác biệt timezone, locale, OS, architecture, quyền hoặc biến môi trường | So sánh image, runtime, config và metadata giữa local/CI |

Khi điều tra, tách ba câu hỏi: test có được tạo trong pipeline không; job có được runner thực thi không; và test có thất bại trong môi trường ứng dụng/service không. Cách phân loại này giúp tránh thay đổi test code khi nguyên nhân thực tế nằm ở `rules`, runner hoặc service.

## 11. Một pipeline tham khảo cho ba tầng test

Ví dụ tổng hợp dưới đây mô tả build, unit, integration và E2E. Các script, report path, image và URL cần được điều chỉnh theo cấu trúc ứng dụng thực tế.

```yaml
stages:
  - build
  - test
  - deploy-review
  - e2e

build-app:
  stage: build
  script:
    - ./scripts/build.sh
  artifacts:
    paths:
      - dist/
    expire_in: 1 day

unit-tests:
  stage: test
  needs:
    - job: build-app
      artifacts: false
  script:
    - ./scripts/test-unit.sh
  artifacts:
    when: always
    reports:
      junit: reports/unit/junit.xml
    expire_in: 1 week

integration-tests:
  stage: test
  services:
    - name: postgres:16
      alias: db
  variables:
    POSTGRES_DB: app_test
    POSTGRES_USER: runner
    POSTGRES_PASSWORD: "ci-test-only"
    TEST_DATABASE_URL: "postgres://runner:ci-test-only@db:5432/app_test"
  needs:
    - job: build-app
      artifacts: true
  script:
    - ./scripts/wait-for-postgres.sh db 5432
    - ./scripts/test-integration.sh dist/
  artifacts:
    when: always
    reports:
      junit: reports/integration/junit.xml
    expire_in: 1 week

deploy-review:
  stage: deploy-review
  needs:
    - job: build-app
      artifacts: true
    - job: unit-tests
      artifacts: false
    - job: integration-tests
      artifacts: false
  script:
    - REVIEW_APP_URL="$(./scripts/deploy-review.sh dist/)"
    - test -n "$REVIEW_APP_URL"
    - printf 'REVIEW_APP_URL=%s\n' "$REVIEW_APP_URL" > review.env
  artifacts:
    reports:
      dotenv: review.env
    expire_in: 1 day
  environment:
    name: review/$CI_COMMIT_REF_SLUG

e2e-tests:
  stage: e2e
  needs:
    - job: deploy-review
      artifacts: true
  script:
    - ./scripts/wait-for-http.sh "$REVIEW_APP_URL/health"
    - ./scripts/test-e2e.sh "$REVIEW_APP_URL"
  artifacts:
    when: always
    reports:
      junit: reports/e2e/junit.xml
    paths:
      - reports/e2e/
    expire_in: 1 week
```

Trong ví dụ, build tạo đầu ra `dist/`; unit test kiểm tra logic độc lập; integration test dùng PostgreSQL service; deploy review tạo môi trường tạm; E2E test chạy trên URL được chuyển qua dotenv artifact. Job deploy review chỉ chạy sau khi unit và integration test thành công theo dependency mặc định. Nếu deploy script tạo URL theo cách khác, hãy sửa phần tạo `review.env` cho đúng và không ghi credential vào dotenv report.

Đối với project lớn, có thể tách unit/integration/E2E thành các file YAML riêng và dùng `include`, nhưng cần giữ rõ quy ước tên job, stage, report path và dependency để người bảo trì đọc được toàn bộ pipeline.

## 12. Checklist thiết kế job kiểm thử

- Mỗi job có mục tiêu và phạm vi test rõ ràng.
- Unit test không khởi động dịch vụ ngoài nếu không cần thiết.
- Integration test khai báo service, readiness, credential và dữ liệu riêng.
- E2E test có môi trường ứng dụng, browser/client và dữ liệu được cô lập.
- `stages`/`needs` thể hiện đúng dependency và cho phép các nhánh độc lập chạy song song.
- JUnit/coverage report có đường dẫn đúng và được lưu cả khi test thất bại nếu cần điều tra.
- Artifact chỉ chứa report hoặc đầu ra cần thiết, không chứa secrets.
- Parallel/shard có cách phân chia test và dữ liệu không tranh chấp.
- Timeout và retry được đặt có chủ đích; flaky tests có owner và kế hoạch sửa.
- Runner và secrets được phân quyền theo mức độ tin cậy của pipeline.
- `rules` không vô tình bỏ qua quality gate bắt buộc hoặc tạo pipeline trùng lặp.

Phân chia unit, integration và E2E thành các job riêng giúp pipeline thể hiện chính xác điều gì đang được kiểm tra, cần môi trường nào và lỗi thuộc tầng nào. Khi dependency, dữ liệu, report và runner được tổ chức rõ ràng, nhóm có thể nhận phản hồi nhanh ở mỗi commit mà vẫn giữ một cổng kiểm thử đầy đủ trước khi phát hành.
