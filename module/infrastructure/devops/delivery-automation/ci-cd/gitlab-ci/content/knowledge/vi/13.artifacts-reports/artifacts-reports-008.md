# Phân biệt artifact thông thường với report được GitLab diễn giải

Bài học thuộc chương **Artifact và báo cáo** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Trong GitLab CI/CD, một job có thể tạo file đầu ra để tải xuống hoặc chuyển cho job khác. Job cũng có thể tạo báo cáo theo định dạng mà GitLab hiểu được, chẳng hạn JUnit, coverage, code quality hoặc dotenv. Hai mục đích này có liên quan nhưng khác nhau: artifact thông thường lưu file như một archive; report được khai báo theo loại dữ liệu để GitLab đọc, hiển thị hoặc dùng trong các tính năng của pipeline và merge request.

Hiểu đúng `artifacts:paths` và `artifacts:reports` giúp nhóm vừa giữ được file gốc để tải hoặc tái sử dụng, vừa cung cấp dữ liệu có cấu trúc cho giao diện GitLab và các bước tự động hóa tiếp theo.

## 1. Artifact thông thường: lưu file để tải xuống hoặc truyền cho job khác

`artifacts:paths` chọn file và thư mục mà GitLab đóng gói sau khi job chạy. Các file này thường được dùng làm đầu ra build, gói cài đặt, log, báo cáo gốc hoặc dữ liệu đầu vào cho job ở stage sau.

```yaml
build_app:
  stage: build
  script:
    - npm ci
    - npm run build
  artifacts:
    name: "${CI_PROJECT_NAME}-${CI_COMMIT_SHORT_SHA}"
    paths:
      - dist/
      - build-info.txt
    expire_in: 7 days
```

Trong ví dụ, GitLab đóng gói thư mục `dist/` và file `build-info.txt`. Người có quyền có thể tải archive qua giao diện hoặc API; job downstream cũng có thể nhận file theo cấu hình `needs` hoặc `dependencies`.

Artifact thông thường không được GitLab tự hiểu nội dung nghiệp vụ. Nếu `dist/` chứa HTML, JavaScript hoặc file nhị phân, GitLab lưu chúng theo đường dẫn đã khai báo. Việc diễn giải file phụ thuộc vào công cụ hoặc job tiếp theo sử dụng nó.

## 2. Report: file có định dạng được GitLab nhận diện

`artifacts:reports` khai báo một hoặc nhiều loại báo cáo được GitLab hỗ trợ. Mỗi loại report có định dạng và schema riêng. GitLab thu thập report, phân tích nội dung và đưa kết quả vào các khu vực tương ứng, ví dụ:

- JUnit: hiển thị kết quả test, số test thành công/thất bại và thông tin lỗi trong pipeline hoặc merge request.
- Coverage report: cung cấp dữ liệu coverage để GitLab hiển thị chú giải trên diff của merge request.
- Code Quality: cung cấp các phát hiện chất lượng mã để GitLab hiển thị trong merge request.
- Dotenv: đọc các cặp `KEY=value` từ file để tạo biến môi trường cho các job tiếp theo.
- Báo cáo bảo mật: các loại như SAST, dependency scanning, container scanning hoặc secret detection được GitLab xử lý theo tính năng và phiên bản hỗ trợ.

Ví dụ JUnit:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/run-tests-with-junit.sh reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
```

`junit` cho GitLab biết file là báo cáo kiểm thử theo định dạng JUnit XML. Nếu chỉ khai báo `reports`, GitLab có thể phân tích kết quả nhưng file report không nhất thiết xuất hiện trong archive tải xuống thông thường. Nếu nhóm cũng cần tải file XML gốc hoặc dùng file đó ở job khác, hãy thêm đường dẫn vào `artifacts:paths`.

## 3. Khác biệt giữa `paths` và `reports`

| Khía cạnh | `artifacts:paths` | `artifacts:reports` |
| --- | --- | --- |
| Mục đích | Lưu file hoặc thư mục dưới dạng artifact thông thường | Khai báo dữ liệu báo cáo để GitLab phân tích |
| Cấu hình | Danh sách đường dẫn | Loại report được hỗ trợ và đường dẫn tương ứng |
| Định dạng nội dung | Có thể là bất kỳ file nào cần lưu | Phải đúng định dạng/schema của loại report |
| Hiển thị trong GitLab | Có thể tải archive hoặc file theo quyền | GitLab diễn giải và hiển thị kết quả ở tính năng tương ứng |
| Dùng trong job sau | Có thể tải qua `needs`/`dependencies` | Report được lưu như artifact báo cáo; để lấy file gốc trong archive, nên khai báo thêm `paths` |
| Khi job thất bại | Mặc định artifact thông thường được tải khi job thành công; có thể dùng `when: always` hoặc `on_failure` | Report được upload bất kể kết quả job, nếu job đi đến bước upload artifact |

Một job có thể dùng đồng thời `paths` và `reports` cho cùng một file. `reports` yêu cầu GitLab phân tích nội dung; `paths` giúp lưu file gốc trong archive thông thường để người dùng tải xuống hoặc job khác sử dụng.

## 4. Lưu cả báo cáo được diễn giải và file gốc

Ví dụ sau vừa đưa kết quả JUnit vào giao diện GitLab, vừa lưu XML và log để tải xuống khi cần điều tra:

```yaml
unit_tests:
  stage: test
  script:
    - mkdir -p reports/logs
    - ./scripts/run-tests-with-junit.sh reports/junit.xml
    - ./scripts/collect-test-logs.sh reports/logs/
  artifacts:
    when: always
    name: "junit-${CI_COMMIT_SHORT_SHA}-${CI_PIPELINE_ID}"
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/logs/
    expire_in: 1 week
```

GitLab xử lý `reports/junit.xml` như báo cáo JUnit và lưu các đường dẫn đã khai báo trong `paths` thành artifact thông thường. `when: always` giúp lưu cả XML và log thông thường khi test thất bại, miễn là Runner còn thực hiện được bước upload. Report được khai báo trong `reports` vốn được upload bất kể job thành công hay thất bại; tuy nhiên, nếu job bị hủy đột ngột hoặc Runner không đến được bước upload thì không có bảo đảm file được gửi lên.

`expire_in` áp dụng thời hạn lưu artifact. Hãy đặt thời hạn đủ dài cho việc xem lại lỗi và bảo đảm job downstream chạy trước khi artifact hết hạn. Tùy chọn giữ artifact của pipeline thành công mới nhất trên ref cũng có thể ảnh hưởng thời điểm xóa thực tế.

## 5. Các loại report thường dùng

### JUnit: kết quả kiểm thử

JUnit report thường là XML chứa test suite, test case, thời lượng và thông tin failure/error. GitLab dùng dữ liệu này để tổng hợp kết quả kiểm thử trong pipeline và merge request.

```yaml
test:
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
```

Đường dẫn report phải trỏ tới file JUnit XML hợp lệ. Nếu công cụ test chỉ ghi kết quả dạng text hoặc JSON tùy biến, cần cấu hình plugin/reporter để xuất JUnit XML trước khi khai báo `reports:junit`.

### Coverage report: dữ liệu độ bao phủ mã nguồn

Coverage có hai cơ chế dễ bị nhầm:

- Keyword `coverage` ở cấp job dùng regular expression để lấy phần trăm coverage từ log của job.
- `artifacts:reports:coverage_report` cung cấp file coverage có cấu trúc để GitLab chú giải dòng mã được bao phủ trên diff của merge request.

Ví dụ dùng định dạng Cobertura:

```yaml
coverage_test:
  script:
    - ./scripts/test-with-coverage.sh
  coverage: '/TOTAL.*\s([0-9]{1,3}%)/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage/cobertura-coverage.xml
    paths:
      - coverage/cobertura-coverage.xml
```

`coverage_format` cho GitLab biết định dạng file; `path` chỉ ra báo cáo được tạo ở đâu. Ví dụ này giả định script tạo được `coverage/cobertura-coverage.xml`. Regular expression của `coverage` phải phù hợp chính xác với dòng log mà công cụ test in ra; nó không thay thế file coverage report.

### Code Quality: phát hiện vấn đề chất lượng mã

Code Quality report dùng định dạng JSON theo schema mà GitLab hỗ trợ. GitLab có thể hiển thị phát hiện trong merge request, giúp reviewer xem vấn đề mới hoặc thay đổi so với nhánh đích.

```yaml
code_quality:
  stage: test
  script:
    - ./scripts/run-code-quality.sh --output gl-code-quality-report.json
  artifacts:
    reports:
      codequality: gl-code-quality-report.json
    paths:
      - gl-code-quality-report.json
    expire_in: 1 week
```

Không thể đổi tên một file JSON bất kỳ thành `codequality` rồi mong GitLab hiểu được. Công cụ phải xuất đúng cấu trúc report mà GitLab mong đợi. Nếu JSON sai schema, report có thể không được phân tích hoặc không xuất hiện trong giao diện.

### Dotenv: truyền biến động cho job sau

Dotenv report cho phép job tạo file gồm các dòng `KEY=value`; GitLab đọc file và cung cấp các biến đó cho job tiếp theo khi artifact được truyền theo luồng pipeline.

```yaml
stages:
  - deploy
  - verify

prepare_review:
  stage: deploy
  script:
    - echo "REVIEW_APP_URL=https://review-${CI_PIPELINE_ID}.example.test" > review.env
  artifacts:
    reports:
      dotenv: review.env
    paths:
      - review.env

smoke_test:
  stage: verify
  needs:
    - job: prepare_review
      artifacts: true
  script:
    - echo "Kiểm tra ứng dụng tại ${REVIEW_APP_URL}"
    - ./scripts/smoke-test.sh "$REVIEW_APP_URL"
```

Job `prepare_review` ghi URL động vào file `review.env`. GitLab đọc report dotenv và cung cấp biến cho `smoke_test`, job nhận artifact thông qua `needs`. `paths` được thêm để người dùng cũng có thể tải file gốc.

Dotenv report phù hợp với metadata không nhạy cảm như URL review, tên image hoặc phiên bản được tạo trong pipeline. Không dùng dotenv để truyền password, token hoặc private key: nội dung report được lưu thành artifact và có thể được truy cập theo quyền artifact. Dotenv cũng có giới hạn định dạng và kích thước; không hỗ trợ giá trị nhiều dòng như một file cấu hình tùy ý.

## 6. Báo cáo được upload khi job thất bại

Một điểm quan trọng của `artifacts:reports` là GitLab upload report bất kể job kết thúc thành công hay thất bại, miễn là Runner hoàn tất được bước upload artifact. Điều này hữu ích với test và công cụ phân tích: ngay cả khi test fail, GitLab vẫn có thể đọc JUnit report để hiển thị test case thất bại.

Với artifact thông thường được khai báo qua `paths`, hành vi mặc định là upload khi job thành công. Nếu cần lưu log hoặc file chẩn đoán khi job thất bại, khai báo:

```yaml
artifacts:
  when: always
  paths:
    - logs/
```

`when: always` áp dụng cho artifact thông thường và yêu cầu upload dù job thành công hay thất bại. `when: on_failure` có thể dùng khi chỉ muốn lưu file đường dẫn trong trường hợp job thất bại. Việc này không bảo đảm upload sau khi Runner bị mất, tiến trình bị kill mạnh hoặc job bị hủy trước khi đến bước hậu xử lý.

Để có cả dữ liệu GitLab diễn giải và file điều tra, có thể khai báo report và paths trong cùng job:

```yaml
test:
  script:
    - |
      test_status=0
      ./scripts/test.sh --junit reports/junit.xml || test_status=$?
      ./scripts/collect-logs.sh reports/logs/ || true
      exit "$test_status"
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml
      - reports/logs/
```

Đoạn script minh họa việc giữ mã thoát của lệnh test trong khi vẫn thu thập log trước khi job kết thúc. Trong project thực tế, nên xử lý lỗi có chủ đích để bảo đảm biến trạng thái được khởi tạo và mọi lệnh hậu xử lý đều an toàn khi test thất bại.

## 7. Truyền report và artifact cho job downstream

Artifact thông thường có thể được tải bởi job downstream thông qua `needs:artifacts` hoặc `dependencies`. Report cũng được lưu trong cơ chế artifact của GitLab; nếu job sau cần đọc file gốc, hãy bảo đảm file được truyền tới job đó và đường dẫn được khai báo rõ.

```yaml
stages:
  - test
  - analyze

unit_tests:
  stage: test
  script:
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/junit.xml

analyze_results:
  stage: analyze
  needs:
    - job: unit_tests
      artifacts: true
  script:
    - ./scripts/summarize-junit.sh reports/junit.xml
```

Ở đây, `unit_tests` tạo report để GitLab diễn giải và lưu file XML trong archive. `analyze_results` tải artifact qua `needs` rồi đọc file gốc. Nếu job sau chỉ cần GitLab hiển thị report, không cần tạo một job khác để parse lại cùng dữ liệu.

Không nhầm report với cache. Cache chủ yếu giúp tái sử dụng dependency hoặc dữ liệu có thể tạo lại nhằm tăng tốc pipeline; artifact/report lưu kết quả đầu ra và bằng chứng thực thi. Chọn đúng cơ chế giúp tránh phụ thuộc vào dữ liệu cũ hoặc mất kết quả kiểm thử.

## 8. Bảo vệ dữ liệu trong report

Report thường xuất hiện trong giao diện GitLab hoặc merge request, nơi nhiều người tham gia review có thể xem. Vì vậy, trước khi upload cần kiểm tra nội dung:

- JUnit có thể chứa tên test, đường dẫn, thông báo lỗi và đôi khi cả dữ liệu đầu vào. Không đưa token hoặc dữ liệu khách hàng vào message của test.
- Code Quality và coverage report có thể chứa đường dẫn source, tên file và chi tiết vấn đề. Đây là dữ liệu phát triển, nhưng vẫn cần tuân theo quyền project.
- Dotenv report lưu các biến được tạo ra. Chỉ truyền metadata không nhạy cảm và giới hạn job nào nhận artifact.
- Báo cáo bảo mật có thể chứa đường dẫn, phiên bản dependency và mô tả lỗ hổng. Cần giới hạn quyền truy cập theo chính sách project và gói GitLab đang dùng.
- `artifacts:access` có thể hạn chế tải qua UI/API theo vai trò được hỗ trợ, nhưng không phải cơ chế mã hóa file và không thay thế việc kiểm soát job downstream.

Không lưu secret trong report hoặc artifact với kỳ vọng GitLab sẽ tự che nội dung. Masking log không tự động làm sạch file XML, JSON, dotenv hoặc archive.

## 9. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Report không xuất hiện trong giao diện | Sai đường dẫn, file không được tạo hoặc format/schema không hợp lệ | Kiểm tra file thực tế, log tool và định dạng mà GitLab yêu cầu |
| JUnit XML có trong archive nhưng không có test summary | Chỉ khai báo `paths`, chưa khai báo `reports:junit` hoặc XML không hợp lệ | Thêm `reports:junit` và xác minh XML |
| GitLab hiển thị report nhưng không tải được file gốc | Chỉ khai báo `reports`, không có `paths` | Thêm cùng file vào `artifacts:paths` nếu cần tải archive |
| Report không có sau khi test fail | Job bị hủy đột ngột hoặc Runner không hoàn tất upload; file report có thể chưa được tạo | Kiểm tra trạng thái job, log Runner và cấu hình công cụ xuất report |
| Coverage percentage không hiển thị | Regex `coverage` không khớp log hoặc report coverage không đúng format | Kiểm tra riêng regex log và `coverage_report` |
| Dotenv variable không có trong job sau | Job sau không nhận artifact hoặc file sai cú pháp | Kiểm tra `needs`/`dependencies`, file `KEY=value` và log upload |
| Report chứa dữ liệu nhạy cảm | Tool đưa input hoặc credential vào output | Làm sạch dữ liệu trước upload, hạn chế quyền và không truyền secret qua report |

## 10. Tình huống tự kiểm tra

**Tình huống 1:** Job tạo `reports/junit.xml`. Nhóm muốn GitLab hiển thị test summary và vẫn tải được XML gốc. Cần khai báo gì?

**Trả lời:** Khai báo `artifacts:reports:junit: reports/junit.xml` để GitLab diễn giải, đồng thời thêm `reports/junit.xml` vào `artifacts:paths` để lưu file gốc trong archive.

**Tình huống 2:** Một job test thất bại nhưng file JUnit XML đã được tạo. GitLab có thể nhận report không?

**Trả lời:** Có. Report được upload bất kể kết quả job nếu Runner đi đến bước upload. Với log hoặc file thông thường trong `paths`, dùng `artifacts:when: always` nếu cần giữ cả khi thất bại.

**Tình huống 3:** Job có `artifacts:reports:coverage_report` nhưng không có phần trăm coverage lấy từ log. Điều này có nhất thiết là lỗi không?

**Trả lời:** Không. `coverage_report` cung cấp dữ liệu để GitLab chú giải coverage trên diff. Muốn lấy phần trăm coverage từ log, cần cấu hình keyword `coverage` với regex phù hợp.

**Tình huống 4:** Nhóm muốn truyền URL review được tạo động từ job deploy sang job smoke test. Có thể dùng loại report nào?

**Trả lời:** Dùng `artifacts:reports:dotenv` với file chứa dòng `REVIEW_APP_URL=value`, sau đó bảo đảm job smoke test nhận artifact qua `needs` hoặc cơ chế phụ thuộc phù hợp. Không truyền credential qua dotenv.

**Tình huống 5:** Một file JSON bất kỳ được khai báo là `artifacts:reports:codequality`, nhưng GitLab không hiển thị phát hiện. Cần kiểm tra gì?

**Trả lời:** Kiểm tra JSON có đúng schema Code Quality mà GitLab hỗ trợ hay không, file có được tạo đúng đường dẫn và log có lỗi phân tích report hay không. Chỉ đổi tên hoặc khai báo loại report không làm JSON tùy ý trở thành báo cáo hợp lệ.

## Kết luận

`artifacts:paths` lưu file để tải xuống hoặc chuyển cho job khác; `artifacts:reports` khai báo loại dữ liệu để GitLab phân tích và hiển thị trong các tính năng tương ứng. Một file có thể được khai báo ở cả hai nơi khi vừa cần report được diễn giải vừa cần tải file gốc. Hãy chọn đúng loại report, tạo nội dung theo schema yêu cầu, dùng `when: always` cho file thông thường cần giữ khi job thất bại và kiểm tra kỹ dữ liệu trước khi upload.
