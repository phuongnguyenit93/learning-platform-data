# Thu thập artifact ngay cả khi test lỗi hoặc job bị hủy

Một pipeline kiểm thử chỉ trả về trạng thái đỏ thường chưa đủ để tìm nguyên nhân. Khi test thất bại, nhóm cần log, báo cáo, trace, ảnh chụp và dữ liệu môi trường để tái hiện lỗi. Khi job bị hủy hoặc hết thời gian, việc thu thập còn khó hơn vì tiến trình test có thể đang chạy dở và chưa kịp tạo báo cáo cuối cùng. Do đó, quy trình CI/CD phải chuẩn bị artifact từ trước, ghi bằng chứng trong suốt quá trình chạy và có bước lưu artifact được thực thi khi job thất bại hoặc bị hủy nếu runner còn hoạt động.

Artifact là tệp được giữ lại sau một lần chạy để hỗ trợ kiểm tra, chẩn đoán, kiểm toán hoặc tái hiện. Artifact hữu ích gồm kết quả JUnit, báo cáo HTML, log, trace trình duyệt, screenshot, video, tệp HAR, cấu hình chạy và trạng thái kết thúc. Việc thu thập phải được thiết kế như một phần của pipeline; nếu chỉ tạo artifact ở cuối một test thành công, nhóm sẽ mất đúng những bằng chứng cần nhất khi có sự cố.

## 1. Xác định artifact cần lưu

Trước khi cấu hình CI, hãy xác định câu hỏi mà mỗi artifact cần trả lời. Không cần lưu mọi tệp của mọi lần chạy. Tập trung vào bằng chứng có ích cho việc xác định test nào thất bại, lỗi xảy ra ở đâu, môi trường nào bị ảnh hưởng và có thể tái hiện ra sao.

| Artifact | Nội dung | Giá trị khi điều tra |
|---|---|---|
| Kết quả máy đọc được | JUnit XML, JSON report, trạng thái từng test | Tổng hợp lỗi, phân loại và so sánh giữa các lần chạy |
| Báo cáo dễ đọc | HTML report, summary, danh sách test | Giúp người xem nhanh chóng xác định test và bước lỗi |
| Log | stdout/stderr, log ứng dụng, log runner | Trình tự sự kiện, exception, cảnh báo và thời điểm lỗi |
| Trace trình duyệt | Hành động, DOM snapshot, request, response, thời gian | Tái hiện luồng tương tác và trạng thái trang |
| Screenshot và video | Ảnh tại thời điểm lỗi, video thao tác | Quan sát trực tiếp bố cục và chuỗi thao tác |
| Network capture | HAR hoặc thông tin request/response đã làm sạch | Phân biệt lỗi UI, API, mạng và xác thực |
| Metadata lần chạy | Commit, build, browser, OS, seed, worker, locale, timezone | Tái tạo đúng cấu hình và so sánh các lần chạy |
| Thông tin kết thúc | Exit code, trạng thái fail/cancel/timeout, tín hiệu dừng | Biết job kết thúc như thế nào và phần nào chưa hoàn tất |

Một cấu trúc thư mục đơn giản giúp các công cụ và bước upload dùng chung một quy ước:

```text
artifacts/
  metadata/
    run.json
    environment.txt
    termination.txt
  logs/
    test-runner.log
    application.log
  reports/
    junit.xml
    summary.json
    html/
  browser/
    traces/
    screenshots/
    videos/
    network/
```

Không phải mọi test runner đều tạo đủ các thư mục trên. Hãy tạo thư mục gốc trước khi chạy, cấu hình từng reporter ghi vào đúng vị trí và cho phép bước upload xử lý trường hợp một số thư mục chưa có. Khi chạy ma trận nhiều browser hoặc shard, mỗi job cần có thư mục hoặc tên artifact riêng để tránh ghi đè và giúp ghép kết quả đúng nguồn.

## 2. Ghi artifact trong lúc chạy

Bằng chứng quan trọng cần được ghi dần, không chờ đến lúc suite kết thúc. Nếu tiến trình bị kill giữa chừng, báo cáo tổng hợp có thể chưa được đóng hoặc flush; log và trace được ghi theo từng test thường vẫn có cơ hội tồn tại.

Các biện pháp nên áp dụng:

- Tạo thư mục artifact ngay ở đầu job và ghi metadata cơ bản trước khi khởi chạy test.
- Ghi log theo dòng hoặc theo sự kiện, có timestamp và định danh test.
- Cấu hình reporter tạo kết quả từng test và lưu báo cáo máy đọc được.
- Lưu trace, screenshot hoặc video theo chính sách failure/retry phù hợp.
- Ghi lại build, commit, browser, phiên bản runtime, worker, shard, seed và biến cấu hình không nhạy cảm.
- Flush log sau các bước quan trọng nếu tiến trình hoặc logger có buffering.
- Đặt tên tệp duy nhất theo run ID, test ID hoặc worker để tránh ghi đè.

Ví dụ cấu hình Playwright Test:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  outputDir: 'artifacts/browser/test-results',
  reporter: [
    ['list'],
    ['junit', { outputFile: 'artifacts/reports/junit.xml' }],
    ['html', { outputFolder: 'artifacts/reports/html', open: 'never' }],
  ],
  use: {
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
});
```

Reporter JUnit và HTML giúp tạo kết quả có cấu trúc và báo cáo cho người đọc. Trace, screenshot và video cung cấp bằng chứng ở cấp test. Với retry, cân nhắc lưu trace của lần retry hoặc lần đầu thất bại theo nhu cầu điều tra; đừng chỉ giữ artifact của attempt cuối nếu lỗi ban đầu biến mất ở lần chạy lại.

Các tùy chọn `retain-on-failure` và `only-on-failure` phụ thuộc vào việc runner có đủ thời gian xử lý kết quả của test. Nếu tiến trình bị kết thúc đột ngột, artifact đang buffer có thể không hoàn chỉnh. Vì vậy, hãy giữ log tiến trình và metadata liên tục, đồng thời xem artifact của test như bằng chứng bổ sung chứ không phải bản ghi duy nhất.

## 3. Tách bước thu thập artifact khỏi bước chạy test

Nếu lệnh test thất bại, shell hoặc CI thường đánh dấu job là failed và bỏ qua các bước tiếp theo theo điều kiện mặc định. Bước upload phải có điều kiện chạy sau thất bại. Cách cấu hình cụ thể phụ thuộc nền tảng CI, nhưng nguyên tắc chung là:

1. Chạy test và để exit code phản ánh kết quả thật.
2. Luôn chạy bước thu thập hoặc upload artifact khi runner còn khả năng điều phối bước tiếp theo.
3. Cho phép thiếu một số tệp nếu test bị dừng trước khi tạo chúng, nhưng ghi cảnh báo rõ ràng.
4. Giữ nguyên trạng thái thất bại hoặc bị hủy của job; bước upload thành công không được biến kết quả test thành xanh.
5. Chỉ dọn thư mục tạm sau khi artifact đã được lưu hoặc khi chính sách retention đã xác nhận.

Không cần biến lỗi test thành exit code 0 để chạy bước upload. Dùng điều kiện của pipeline để bước upload chạy độc lập với trạng thái test. Nếu phải bắt exit code trong script wrapper, lưu lại mã ban đầu và trả lại mã đó sau khi đã ghi thông tin cần thiết.

## 4. Cấu hình GitHub Actions

Trong GitHub Actions, có thể dùng `if: always()` cho bước upload artifact để bước này được xét chạy ngay cả khi test thất bại. Ví dụ:

```yaml
name: Browser tests

on:
  pull_request:
  push:

jobs:
  e2e:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    strategy:
      fail-fast: false
      matrix:
        browser: [chromium, firefox, webkit]

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm

      - run: npm ci
      - run: npx playwright install --with-deps ${{ matrix.browser }}

      - name: Prepare artifact folders
        run: mkdir -p artifacts

      - name: Run tests
        run: npx playwright test --project=${{ matrix.browser }}

      - name: Upload test evidence
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: test-evidence-${{ matrix.browser }}
          path: |
            artifacts/
            test-results/
            playwright-report/
          if-no-files-found: warn
          retention-days: 14
```

`always()` cho phép bước upload được xét chạy dù bước test trước đó thất bại hoặc job bị hủy theo luồng điều phối thông thường. Tuy nhiên, không thể bảo đảm upload hoàn tất nếu runner bị mất, job bị cưỡng chế kết thúc, máy bị tắt hoặc thời gian còn lại không đủ. Vì vậy, cấu hình này là cơ chế best-effort, không phải bảo đảm lưu dữ liệu trong mọi kiểu sự cố.

`fail-fast: false` giúp các job trong ma trận tiếp tục chạy khi một job khác thất bại, nhờ đó có thể thu thập thêm bằng chứng từ các browser còn lại. Điều này tăng thời gian và tài nguyên sử dụng; chọn theo nhu cầu phát hiện lỗi. Tên artifact có browser giúp các job ma trận không ghi đè nhau. Nếu có shard, thêm chỉ số shard vào tên.

Khi pipeline bị hủy có chủ đích, hãy kiểm tra cách nền tảng xử lý điều kiện `always()` và thời gian kết thúc job trong loại runner đang dùng. Nếu có bước dọn dẹp dài hoặc có nguy cơ treo, không đặt nó trong một bước `always()` không giới hạn; bước hậu xử lý phải có thời gian hữu hạn để không cản trở việc kết thúc job.

## 5. Cấu hình GitLab CI

GitLab CI hỗ trợ lưu artifact khi job thất bại bằng `artifacts: when: always`. Có thể khai báo cả tệp báo cáo JUnit để hiển thị kết quả test trong giao diện pipeline:

```yaml
e2e-tests:
  image: node:22
  stage: test
  timeout: 30m
  script:
    - npm ci
    - mkdir -p artifacts/reports
    - npm run test:e2e
  artifacts:
    when: always
    expire_in: 14 days
    paths:
      - artifacts/
      - test-results/
    reports:
      junit: artifacts/reports/junit.xml
```

`when: always` yêu cầu GitLab lưu artifact bất kể trạng thái thành công hay thất bại thông thường của job. Nếu job hết timeout hoặc runner bị dừng trước khi giai đoạn upload bắt đầu, artifact vẫn có thể không được gửi lên. Đừng xem `when: always` là cơ chế chống mất dữ liệu khi máy runner mất kết nối hoặc bị kill.

Khai báo `reports:junit` giúp GitLab đọc kết quả test có cấu trúc. Tệp JUnit cần tồn tại và hợp lệ; nếu test bị hủy quá sớm, tệp có thể chưa được tạo hoặc chưa hoàn chỉnh. Vì thế nên lưu log thô và các bằng chứng được ghi dần trong `paths` để hỗ trợ điều tra khi report chưa hoàn tất.

## 6. Cấu hình Jenkins Pipeline

Trong Jenkins Declarative Pipeline, khối `post { always { ... } }` là nơi phù hợp để lưu artifact sau khi các stage kết thúc:

```groovy
pipeline {
  agent any

  stages {
    stage('Test') {
      steps {
        sh 'mkdir -p artifacts'
        sh 'npm ci'
        sh 'npm run test:e2e'
      }
    }
  }

  post {
    always {
      archiveArtifacts artifacts: 'artifacts/**, test-results/**',
                       allowEmptyArchive: true
      junit testResults: 'artifacts/reports/junit.xml',
            allowEmptyResults: true
    }
  }
}
```

Khối `always` chạy khi Pipeline đi đến phần hậu xử lý theo vòng đời thông thường, kể cả khi stage test thất bại hoặc build bị abort. `allowEmptyArchive` và `allowEmptyResults` tránh việc thiếu report làm che khuất lỗi gốc, nhưng cũng có thể khiến một job không tạo artifact mà vẫn đi qua bước archive. Hãy ghi cảnh báo khi thiếu tệp bắt buộc và theo dõi riêng tỷ lệ artifact rỗng.

Với Jenkins agent bị mất hoặc tiến trình bị kill cứng, không thể dựa vào `post` để bảo đảm artifact được archive. Các tệp cần thiết nên được ghi và đồng bộ thường xuyên vào workspace hoặc hệ thống lưu trữ phù hợp; nếu cần độ bền cao hơn, cân nhắc đẩy log đến hệ thống tập trung trong lúc chạy.

## 7. Xử lý job bị hủy hoặc nhận tín hiệu dừng

Job có thể bị hủy bởi người dùng, giới hạn thời gian, chính sách concurrency, runner shutdown hoặc mất tài nguyên. Các nền tảng thường yêu cầu tiến trình dừng theo tín hiệu như SIGINT hoặc SIGTERM trước khi cưỡng chế kết thúc. Khoảng thời gian này là cơ hội để đóng browser, flush log và ghi metadata kết thúc, nhưng không nên giả định lúc nào cũng có đủ thời gian.

Thiết kế ứng dụng kiểm thử để dừng có trật tự:

1. Khi nhận tín hiệu dừng, ngừng bắt đầu test hoặc tác vụ mới.
2. Yêu cầu test đang chạy dừng qua cơ chế cancellation của runner.
3. Đóng browser, kết nối, server test và tài nguyên do job tạo ra.
4. Ghi trạng thái `cancelled`, `timeout` hoặc tín hiệu kết thúc vào metadata.
5. Flush log và đóng reporter nếu runner còn đủ thời gian.
6. Để bước CI hậu xử lý upload các tệp đã có.

Không nên nuốt tín hiệu hủy rồi để tiến trình chạy vô hạn. Cũng không nên gọi `process.exit()` ngay khi nhận tín hiệu nếu logger hoặc reporter còn dữ liệu chưa ghi. Hãy dùng cơ chế shutdown được framework hỗ trợ, có deadline cho teardown và cho phép tiến trình thoát khi hết ngân sách.

Với script wrapper, có thể ghi một dấu mốc dừng vào tệp riêng khi nhận được tín hiệu, nhưng cần thử nghiệm hành vi thực tế trên shell và runner của dự án. Signal có thể đến tiến trình con thay vì shell cha; trap không đảm bảo chạy khi máy bị tắt hoặc tiến trình bị kill cưỡng chế. Không đặt việc tạo toàn bộ báo cáo cuối cùng vào signal handler vì handler có thể không có đủ thời gian hoặc trạng thái cần thiết.

## 8. Chuẩn bị artifact cho trường hợp bị kill giữa chừng

Khi job bị kill trước khi test runner kết thúc, có thể chỉ còn một phần artifact. Hãy chuẩn bị để phần dữ liệu đó vẫn có ích:

- Tạo thư mục output và ghi metadata trước khi chạy test.
- Ghi log theo thời gian thực hoặc flush thường xuyên.
- Lưu file theo từng test hoặc từng worker thay vì chỉ tạo một báo cáo duy nhất cuối suite.
- Lưu danh sách test đã bắt đầu, đã hoàn tất và đang chạy nếu runner cho phép.
- Tạo tệp `termination.txt` khi nhận được tín hiệu dừng, ghi thời điểm và loại tín hiệu.
- Đặt `if-no-files-found: warn` hoặc cơ chế tương đương để upload không che lấp lỗi gốc khi một số file chưa được tạo.
- Đặt timeout của suite thấp hơn timeout job để còn thời gian thu thập artifact.

Ví dụ metadata ban đầu:

```json
{
  "runId": "ci-4821",
  "commit": "<commit-sha>",
  "job": "e2e-chromium",
  "browser": "chromium",
  "status": "running",
  "startedAt": "2026-12-11T03:00:00Z",
  "worker": 1,
  "shard": "1/2"
}
```

Khi test kết thúc bình thường, cập nhật trạng thái và thời gian kết thúc. Khi job bị hủy, ghi trạng thái cuối nếu có thể. Nếu tệp metadata vẫn ghi `running`, đó cũng là dấu hiệu có ích cho biết tiến trình có thể đã bị kill trước khi hoàn tất bước shutdown. Các giá trị trong ví dụ là dữ liệu giả lập; metadata thật phải lấy từ biến CI và môi trường đang chạy.

## 9. Bảo mật, dung lượng và thời hạn lưu artifact

Artifact kiểm thử có thể chứa dữ liệu nhạy cảm: cookie, bearer token, header xác thực, email, thông tin cá nhân, dữ liệu tài khoản thử nghiệm, URL nội bộ hoặc payload từ hệ thống thật. Trước khi upload, xác định dữ liệu nào được phép lưu và ai có quyền truy cập.

Thực hành an toàn:

- Dùng dữ liệu giả lập và tài khoản kiểm thử riêng.
- Làm sạch token, cookie, mật khẩu, header bí mật và dữ liệu cá nhân khỏi HAR, log, screenshot và metadata.
- Không lưu file `.env`, private key, credential hoặc dump cơ sở dữ liệu đầy đủ.
- Giới hạn quyền đọc artifact theo quyền truy cập repository/project và chính sách tổ chức.
- Đặt thời hạn lưu phù hợp với chu kỳ điều tra và yêu cầu kiểm toán.
- Giới hạn dung lượng video, trace và log; tránh upload cả thư mục cache hoặc dependency.
- Dùng tên artifact có run ID, job, browser và shard để truy vết, nhưng không đưa dữ liệu bí mật vào tên tệp.

Chọn retention dựa trên loại pipeline. Artifact của pull request có thể chỉ cần lưu ngắn ngày; bằng chứng của release hoặc incident có thể cần được lưu lâu hơn theo chính sách. Không kéo dài retention cho mọi artifact vì dung lượng tăng nhanh và dữ liệu nhạy cảm tồn tại lâu hơn cần thiết.

## 10. Theo dõi chất lượng thu thập artifact

Việc upload thành công chưa đủ chứng minh pipeline thu thập được bằng chứng cần thiết. Theo dõi các chỉ số:

- Tỷ lệ job thất bại có JUnit/report hợp lệ.
- Tỷ lệ job bị hủy hoặc timeout có ít nhất log và metadata.
- Tỷ lệ artifact rỗng hoặc thiếu file bắt buộc.
- Thời gian từ khi test kết thúc đến khi artifact sẵn sàng.
- Dung lượng artifact trung bình và phân vị cao.
- Tỷ lệ artifact không thể mở, report không parse được hoặc trace không đầy đủ.
- Số lần phát hiện bí mật hoặc dữ liệu nhạy cảm trong artifact.

Định kỳ tạo một lần chạy thử có test cố ý thất bại và một lần job bị hủy có kiểm soát trong môi trường thử nghiệm. Xác nhận artifact có mặt, đọc được, liên kết đúng với run và không chứa bí mật. Không thử nghiệm việc kill cứng trên pipeline phát hành đang phục vụ người dùng; dùng job kiểm thử riêng để xác minh hành vi hủy.

## 11. Checklist trước khi hoàn tất pipeline

- [ ] Thư mục artifact được tạo trước khi test bắt đầu.
- [ ] Metadata run, commit, browser, worker và cấu hình được ghi ngay từ đầu.
- [ ] Log và kết quả từng test được ghi trong lúc chạy.
- [ ] Có reporter máy đọc được và báo cáo dễ đọc.
- [ ] Trace, screenshot hoặc video được cấu hình theo nhu cầu điều tra.
- [ ] Bước upload chạy sau test fail và có chính sách cho job bị hủy.
- [ ] Thiếu file được cảnh báo, không làm che lấp lỗi test gốc.
- [ ] Timeout suite còn khoảng dự phòng cho upload và cleanup.
- [ ] Tên artifact duy nhất theo browser, shard hoặc worker.
- [ ] Artifact được làm sạch bí mật, giới hạn quyền và đặt retention.
- [ ] Đã kiểm tra tình huống test fail, job cancel và timeout trong pipeline thử nghiệm.
- [ ] Kết quả upload không làm thay đổi trạng thái pass/fail thực của test.

Thu thập artifact ngay cả khi test lỗi hoặc job bị hủy giúp nhóm giữ được bằng chứng đúng lúc sự cố xảy ra. Khi dữ liệu được ghi dần, bước upload được điều kiện hóa phù hợp và metadata gắn với từng lần chạy, nhóm có thể truy vết lỗi, tái hiện điều kiện và cải thiện độ tin cậy của quy trình kiểm thử CI/CD.
