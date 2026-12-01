# Xuất kết quả JUnit và lưu bằng chứng khi kiểm thử thất bại

Một job kiểm thử có thể kết thúc với trạng thái failed, nhưng chỉ nhìn thấy dòng lệnh màu đỏ trong pipeline thường chưa đủ để tìm nguyên nhân. Nhóm phát triển cần biết test nào thất bại, mong đợi điều gì, thực tế nhận được gì và lỗi xảy ra trong môi trường nào. Với kiểm thử giao diện hoặc tích hợp, ảnh chụp màn hình, log trình duyệt, log dịch vụ và thông tin môi trường còn giúp tái hiện sự cố.

GitLab CI/CD hỗ trợ nhận báo cáo JUnit XML thông qua `artifacts:reports:junit`. GitLab phân tích báo cáo để hiển thị kết quả kiểm thử trong pipeline và merge request. Có thể đồng thời lưu các file báo cáo, log và bằng chứng khác bằng `artifacts:paths` để người có quyền tải xuống sau khi job kết thúc. Thiết kế đúng vòng đời lưu trữ giúp giữ được bằng chứng ngay cả khi test thất bại.

Bài học này thuộc module thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage và runner đến build, kiểm thử, đóng gói và triển khai. Trong chương Kiểm thử và chất lượng, người học sẽ tạo báo cáo JUnit, cấu hình artifacts, thu thập bằng chứng khi job lỗi và bảo vệ dữ liệu được lưu từ pipeline.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của báo cáo JUnit XML trong GitLab CI/CD.
- Cấu hình `artifacts:reports:junit` để GitLab đọc kết quả kiểm thử.
- Lưu báo cáo và file bằng chứng để tải xuống bằng `artifacts:paths`.
- Dùng `artifacts:when: always` và `after_script` để giữ bằng chứng khi test thất bại.
- Phân biệt kết quả kiểm thử dạng báo cáo với log và file chẩn đoán.
- Xử lý nhiều báo cáo từ các suite hoặc shard khác nhau.
- Giới hạn thời gian lưu, quyền truy cập và nội dung nhạy cảm trong artifacts.

## Báo cáo JUnit XML là gì?

JUnit XML là định dạng XML được nhiều framework kiểm thử hỗ trợ để mô tả test suite và từng test case. Dù tên gọi bắt nguồn từ hệ sinh thái JUnit, định dạng này được nhiều công cụ khác xuất ra, chẳng hạn pytest, Maven Surefire, Gradle và các reporter dành cho JavaScript.

Một báo cáo thường mô tả:

- Tên test suite và số lượng test.
- Tên từng test case, thời gian chạy và lớp hoặc module chứa test.
- Test case thất bại với thông tin failure hoặc error.
- Test case bị bỏ qua (skipped).
- Thông tin đầu ra hoặc thông điệp chẩn đoán nếu framework hỗ trợ.

Ví dụ rút gọn:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites tests="2" failures="1" errors="0" skipped="0">
  <testsuite name="cart-tests" tests="2" failures="1" errors="0" skipped="0">
    <testcase classname="tests.test_cart" name="test_add_item" time="0.02"/>
    <testcase classname="tests.test_cart" name="test_remove_item" time="0.03">
      <failure message="Expected cart count 0, got 1" type="AssertionError">
        Assertion failed in test_remove_item
      </failure>
    </testcase>
  </testsuite>
</testsuites>
~~~

Trong ví dụ, suite có hai test case; một test thành công và một test thất bại. GitLab có thể đọc cấu trúc này để tổng hợp số lượng test và hiển thị các test thất bại. Trong dự án thực tế, nên để framework tạo XML thay vì tự ghép chuỗi XML trong shell, vì framework biết cách escape ký tự và biểu diễn failure đúng định dạng.

## GitLab nhận báo cáo JUnit như thế nào?

Trong job, khai báo đường dẫn file XML dưới `artifacts:reports:junit`:

~~~yaml
unit_test:
  stage: test
  script:
    - pytest --junitxml=reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
~~~

Khi job hoàn tất, Runner gửi report artifact lên GitLab. GitLab phân tích báo cáo và dùng dữ liệu đó để hiển thị kết quả test trong trang pipeline, trang job và các khu vực tổng hợp phù hợp, chẳng hạn merge request. Báo cáo giúp người xem chuyển từ trạng thái job tổng quát sang danh sách test case cụ thể.

Đường dẫn trong cấu hình được tính từ thư mục làm việc của project trên Runner, thường là `CI_PROJECT_DIR`. Hãy bảo đảm framework ghi báo cáo đúng vị trí và file tồn tại trước khi job kết thúc. Nếu tên hoặc vị trí file thay đổi, cần cập nhật cả lệnh chạy test lẫn khai báo report.

GitLab yêu cầu báo cáo có cấu trúc JUnit XML mà nó hỗ trợ. Một file XML bất kỳ hoặc log văn bản được đổi tên thành `.xml` không trở thành JUnit report. Nếu framework dùng định dạng riêng, hãy bật plugin/reporter JUnit hoặc chuyển đổi bằng công cụ tương thích trước khi upload.

## Lưu báo cáo để tải xuống bằng artifacts:paths

`artifacts:reports` phục vụ việc GitLab đọc và hiển thị dữ liệu báo cáo. Nếu muốn người dùng tải file XML cùng log hoặc ảnh chụp từ trang job, khai báo thêm `artifacts:paths`:

~~~yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - pytest --junitxml=reports/junit.xml
  artifacts:
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 1 week
~~~

Trong ví dụ, GitLab đọc `reports/junit.xml` để tổng hợp test result và đồng thời lưu thư mục `reports/` như job artifact có thể tải xuống. `expire_in` đặt thời gian lưu để giới hạn dung lượng và thời gian tồn tại của file.

Hai cấu hình có vai trò khác nhau:

| Cấu hình | Mục đích |
|---|---|
| `artifacts:reports:junit` | Đăng ký báo cáo để GitLab phân tích và hiển thị test result |
| `artifacts:paths` | Lưu file để tải xuống hoặc dùng như job artifact |
| `artifacts:expire_in` | Đặt thời hạn lưu artifact |
| `artifacts:when` | Quyết định khi nào các artifact thông thường được upload |

Report được khai báo dưới `artifacts:reports` được GitLab upload bất kể job thành công hay thất bại, miễn là Runner có thể hoàn tất bước upload. Đối với file trong `artifacts:paths`, mặc định là chỉ upload khi job thành công. Đặt `artifacts:when: always` để lưu cả log và bằng chứng thông thường khi job thất bại.

## Vì sao cần when: always?

Nếu chỉ khai báo `artifacts:paths` mà không đặt `when`, job test thất bại có thể không lưu những file bằng chứng cần điều tra. Ví dụ:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/run-tests.sh
  artifacts:
    paths:
      - reports/
      - evidence/
~~~

Với cấu hình mặc định, artifacts thông thường được upload khi job thành công. Nếu `run-tests.sh` trả mã lỗi, các file trong `reports/` và `evidence/` có thể không được lưu. Sửa cấu hình:

~~~yaml
test:
  stage: test
  script:
    - ./scripts/run-tests.sh
  artifacts:
    when: always
    paths:
      - reports/
      - evidence/
    expire_in: 1 week
~~~

`when: always` áp dụng cho upload artifacts thông thường của job, kể cả khi script thất bại. Nó không thể bảo đảm upload nếu Runner bị mất kết nối, máy bị dừng đột ngột, job bị timeout trước khi hoàn tất hoặc bước upload không thể truy cập storage. Vì vậy, bằng chứng quan trọng cần được ghi ra file sớm trong quá trình chạy.

Với JUnit report, GitLab đã upload report bất kể kết quả job. Tuy nhiên, nếu muốn tải file XML trực tiếp như một file artifact, vẫn cần thêm đường dẫn của nó vào `artifacts:paths`.

## Thu thập bằng chứng sau khi kiểm thử thất bại

Báo cáo JUnit cho biết test nào thất bại và thông điệp lỗi mà framework ghi nhận. Để điều tra sâu hơn, nhóm có thể lưu thêm:

- Log đầy đủ của lệnh test, gồm stdout và stderr.
- Ảnh chụp màn hình tại thời điểm UI test thất bại.
- Browser trace, video hoặc console log nếu công cụ kiểm thử hỗ trợ.
- Log của service hoặc container phụ thuộc.
- File cấu hình đã loại bỏ secrets, phiên bản runtime và thông tin môi trường.
- Mã thoát của lệnh test, thời điểm bắt đầu/kết thúc và định danh pipeline/job.

Nên tổ chức thư mục có tên rõ ràng, ví dụ:

~~~text
reports/
├── junit.xml
├── pytest.log
└── test-status.txt
evidence/
├── screenshot/
├── browser-trace/
└── service-logs/
~~~

Không phải job nào cũng cần tất cả loại bằng chứng. Chỉ thu thập dữ liệu phục vụ chẩn đoán của loại test đang chạy để tránh artifacts quá lớn và khó tìm.

## Dùng after_script để hoàn tất việc thu thập

GitLab Runner chạy `after_script` sau phần `script` của job và trước bước upload artifacts. Vì vậy, đây là nơi phù hợp để sao chép log, gom ảnh chụp hoặc tạo một bản tóm tắt sau khi test kết thúc, kể cả khi lệnh test trả lỗi.

Ví dụ:

~~~yaml
unit_test:
  stage: test
  image: python:3.12
  script:
    - mkdir -p reports
    - |
      set +e
      pytest --junitxml=reports/junit.xml > reports/pytest.log 2>&1
      test_status=$?
      printf 'pytest_exit_code=%s\n' "$test_status" > reports/test-status.txt
      exit "$test_status"
  after_script:
    - mkdir -p evidence
    - cp reports/pytest.log evidence/pytest.log || true
    - cp reports/test-status.txt evidence/test-status.txt || true
    - if [ -d screenshots ]; then cp -R screenshots evidence/screenshots; fi
  artifacts:
    when: always
    expire_in: 1 week
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
      - evidence/
~~~

Phần `script` tắt chế độ dừng ngay khi có lệnh lỗi bằng `set +e`, chạy pytest và lưu mã thoát vào biến. Sau đó script ghi mã thoát ra file rồi trả lại đúng mã đó. Vì vậy, job vẫn thất bại khi test thất bại; việc lưu log không biến test fail thành pass.

Sau khi phần script kết thúc, `after_script` sao chép log và mã thoát sang thư mục bằng chứng. Các lệnh copy dùng `|| true` để việc thiếu một file phụ không ngăn các bước thu thập còn lại. Cuối cùng, Runner upload JUnit report và các đường dẫn artifacts.

Lưu ý:

- `after_script` chạy trong một shell riêng; biến shell được khai báo trong `script` không tự động tồn tại ở đó. Dùng file hoặc biến CI/CD đã được cấp để chuyển dữ liệu cần thiết.
- Lỗi trong `after_script` không thay đổi trạng thái thành công/thất bại của job đã được quyết định bởi `script`.
- `after_script` thường chạy khi script thất bại, nhưng không thể dựa vào nó nếu Runner bị dừng, job bị timeout trước khi đến bước này hoặc môi trường không còn hoạt động.
- Các file cần upload phải nằm trong workspace mà Runner có thể thu thập. Đường dẫn tương đối được tính từ thư mục project.
- Nếu lệnh test có thể bị timeout, hãy cấu hình timeout hợp lý và ghi log liên tục ra file thay vì chỉ giữ trong bộ nhớ.

## Ví dụ với các framework kiểm thử

Framework cần được cấu hình để xuất JUnit XML. GitLab không tự chuyển mọi log test sang định dạng này.

### Python và pytest

Pytest có tùy chọn tích hợp để tạo JUnit XML:

~~~sh
pytest --junitxml=reports/junit.xml
~~~

Sau đó khai báo:

~~~yaml
artifacts:
  reports:
    junit: reports/junit.xml
  paths:
    - reports/
  when: always
~~~

Nếu test thất bại, pytest vẫn có thể tạo báo cáo chứa test case và failure. Tuy nhiên, nếu pytest không khởi động được, plugin lỗi hoặc quá trình bị dừng trước khi tạo file, JUnit report có thể không tồn tại. Khi đó log và bằng chứng phụ vẫn hữu ích để điều tra.

### Java và Maven Surefire

Maven Surefire thường tạo XML report trong thư mục `target/surefire-reports/`. Có thể khai báo glob để nhận nhiều file:

~~~yaml
java_tests:
  stage: test
  script:
    - mvn test
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 1 week
~~~

Nếu dự án dùng integration test, kiểm tra plugin tương ứng và đường dẫn report thực tế. Đừng giả định mọi plugin Maven ghi kết quả vào cùng thư mục.

### JavaScript và Jest

Jest có thể dùng reporter JUnit từ package tương thích, chẳng hạn `jest-junit`. Cấu hình reporter để ghi XML vào thư mục reports rồi khai báo đường dẫn đó:

~~~yaml
javascript_tests:
  stage: test
  script:
    - npm ci
    - npm test -- --ci
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
~~~

Tên file và vị trí đầu ra phụ thuộc cấu hình reporter. Kiểm tra package đã được cài trong project và xác nhận file thực sự được tạo trong một lần chạy thử.

## Nhiều suite hoặc nhiều shard

Pipeline lớn có thể chia test thành nhiều suite hoặc shard để chạy song song. Mỗi job nên ghi báo cáo vào đường dẫn riêng, tránh các job cùng ghi vào một workspace hoặc file dùng chung.

Ví dụ:

~~~yaml
test_unit:
  stage: test
  script:
    - ./scripts/test-unit.sh --junit reports/unit.xml
  artifacts:
    when: always
    reports:
      junit: reports/unit.xml
    paths:
      - reports/

test_integration:
  stage: test
  script:
    - ./scripts/test-integration.sh --junit reports/integration.xml
  artifacts:
    when: always
    reports:
      junit: reports/integration.xml
    paths:
      - reports/
~~~

GitLab có thể tổng hợp các báo cáo JUnit từ nhiều job trong cùng pipeline. Nếu một job tạo nhiều file XML, có thể dùng pattern phù hợp:

~~~yaml
artifacts:
  reports:
    junit:
      - reports/unit-*.xml
      - reports/integration.xml
~~~

Đường dẫn glob cần khớp đúng các file report được tạo. Tránh pattern quá rộng có thể bắt nhầm XML không phải JUnit, ví dụ file cấu hình hoặc dữ liệu kiểm thử. Nếu một shard thất bại trước khi tạo report, các shard còn lại vẫn có thể gửi báo cáo của chúng; log của shard lỗi cần được lưu riêng.

## Đọc và sử dụng kết quả trong GitLab

Sau khi job upload report thành công, người xem có thể mở pipeline hoặc job để xem tổng quan test result và danh sách test case. Trong merge request, GitLab có thể hiển thị thay đổi về kết quả kiểm thử để reviewer nhận biết test mới thất bại hoặc số lượng test thay đổi.

JUnit report giúp trả lời:

- Có bao nhiêu test được chạy?
- Bao nhiêu test thành công, thất bại, lỗi hoặc bị bỏ qua?
- Test case nào thất bại?
- Test thất bại trong suite hoặc class nào?
- Thời gian chạy của test case ra sao?

Để xem log đầy đủ, ảnh chụp hoặc browser trace, người xem cần tải artifacts thông thường nếu job đã khai báo paths. Report UI và file artifact bổ sung cho nhau: report hỗ trợ đọc kết quả nhanh; bằng chứng giúp điều tra chi tiết.

## Bảo vệ và quản lý bằng chứng

Artifacts có thể chứa dữ liệu nhạy cảm. Log trình duyệt có thể chứa cookie, URL có token, dữ liệu người dùng thử nghiệm hoặc header xác thực. Ảnh chụp màn hình có thể hiển thị thông tin cá nhân hoặc dữ liệu production. Trước khi upload, cần xác định nội dung nào được phép lưu và ai có quyền xem.

Thực hành nên áp dụng:

- Không ghi access token, mật khẩu, private key, cookie hoặc authorization header vào log.
- Che hoặc loại bỏ dữ liệu nhạy cảm khỏi screenshot, trace và service logs.
- Chỉ thu thập thư mục cần thiết; tránh upload toàn bộ workspace.
- Đặt `expire_in` phù hợp với thời gian điều tra và yêu cầu lưu trữ.
- Giới hạn quyền truy cập project, job artifacts và pipeline theo chính sách của tổ chức.
- Không lưu dữ liệu thật của khách hàng nếu test có thể dùng dữ liệu giả lập.
- Kiểm tra nội dung artifacts trước khi mở rộng quyền truy cập hoặc chia sẻ link.
- Nếu phát hiện secret đã được upload, xử lý như một sự cố lộ bí mật: thu hồi hoặc xoay vòng credential và rà soát bản sao còn lưu.

Không dùng artifacts để lưu file cần giữ lâu dài hoặc làm nguồn phân phối chính thức nếu hệ thống package registry hay kho lưu trữ chuyên dụng phù hợp hơn.

## Thời hạn lưu trữ và dung lượng

Mỗi lần chạy pipeline có thể tạo nhiều report, log, screenshot và trace. Nếu không đặt giới hạn, dung lượng artifacts tăng nhanh và làm chậm upload/download.

Một số cách kiểm soát:

- Đặt `expire_in` ngắn cho log và screenshot phục vụ điều tra thông thường.
- Chỉ giữ bằng chứng dài hơn cho pipeline phát hành hoặc sự cố cần audit.
- Giới hạn số ảnh, thời lượng video và kích thước log.
- Nén trace hoặc log lớn nếu công cụ hỗ trợ và người điều tra vẫn có thể sử dụng.
- Tránh lưu cùng một file ở nhiều đường dẫn artifacts.
- Dùng chính sách retention của project/group nếu tổ chức quản lý thời hạn ở cấp cao hơn.

Thời hạn của artifact có thể chịu ảnh hưởng bởi cấu hình GitLab ở cấp instance, group hoặc project. Kiểm tra chính sách thực tế nếu file tồn tại lâu hơn hoặc ngắn hơn mong đợi.

## Lỗi thường gặp và cách khắc phục

### GitLab không hiển thị test result

Kiểm tra `artifacts:reports:junit` có đúng cú pháp và đường dẫn không. Xác nhận framework tạo file XML, file không rỗng và có cấu trúc JUnit hợp lệ. Nếu report nằm trong thư mục con, khai báo đúng đường dẫn tương đối từ thư mục project.

### Report có nhưng không tải được từ job

`artifacts:reports` được dùng để GitLab phân tích. Muốn tải file XML trực tiếp, thêm cùng đường dẫn vào `artifacts:paths`. Kiểm tra thời hạn lưu và quyền truy cập artifacts.

### Log hoặc screenshot mất khi test thất bại

Đặt `artifacts:when: always` cho artifacts thông thường. Xác nhận file được tạo trước khi job kết thúc và đường dẫn có nằm trong `artifacts:paths` hay không. Nếu cần gom file sau lỗi, dùng `after_script`.

### Job thất bại trước khi tạo JUnit XML

Lệnh test có thể không khởi động, dependency thiếu hoặc Runner dừng trước khi framework ghi report. Lưu stdout/stderr vào file từ đầu, kiểm tra bước setup và giữ log làm bằng chứng ngay cả khi không có JUnit report.

### after_script không thấy biến shell của script

`after_script` chạy trong shell riêng. Biến shell cục bộ không được chia sẻ tự động. Ghi thông tin cần chuyển vào file trong workspace hoặc dùng biến CI/CD có phạm vi phù hợp.

### Artifact quá lớn hoặc chứa thông tin nhạy cảm

Thu hẹp `paths`, giới hạn số file và thời lượng trace, đặt `expire_in`, loại bỏ secrets và dữ liệu người dùng. Không upload toàn bộ thư mục home, cache hoặc workspace chỉ để thuận tiện.

### Nhiều job ghi vào cùng tên file

Mỗi job có workspace riêng nhưng nếu chúng cùng tạo artifact có cấu trúc hoặc tên giống nhau, việc tải về và giải nén có thể gây nhầm lẫn. Dùng tên file và thư mục có tiền tố theo suite hoặc shard, ví dụ `reports/unit-1.xml` và `reports/integration-2.xml`.

### Test pass nhưng report không có test case

Kiểm tra reporter có được kích hoạt trong cấu hình test không, glob có khớp file không và framework có tạo report cho đúng lệnh được chạy không. Đảm bảo report được tạo sau khi test hoàn tất và không bị xóa bởi bước cleanup trước khi upload.

## Quy trình thiết kế báo cáo và bằng chứng

Khi thêm báo cáo vào job kiểm thử, hãy thực hiện theo thứ tự:

1. Xác định framework và bật reporter JUnit XML được hỗ trợ.
2. Chọn đường dẫn report ổn định, tương đối từ thư mục project.
3. Khai báo `artifacts:reports:junit` để GitLab phân tích.
4. Thêm report vào `artifacts:paths` nếu cần tải file trực tiếp.
5. Thêm log, screenshot hoặc trace cần thiết vào các thư mục bằng chứng riêng.
6. Dùng `after_script` để gom dữ liệu có thể thu thập sau khi script thất bại.
7. Đặt `artifacts:when: always` cho các file bằng chứng cần giữ khi job lỗi.
8. Đặt `expire_in`, giới hạn dung lượng và kiểm tra quyền truy cập.
9. Chạy thử cả trường hợp pass và fail; xác nhận report UI, file tải xuống và nội dung bằng chứng.
10. Kiểm tra tình huống timeout hoặc Runner gián đoạn để hiểu giới hạn của quá trình thu thập.

## Ghi nhớ

- JUnit XML mô tả suite và test case để GitLab tổng hợp kết quả kiểm thử.
- `artifacts:reports:junit` đăng ký report cho GitLab phân tích; `artifacts:paths` lưu file để tải xuống.
- Report được upload bất kể job thành công hay thất bại nếu Runner hoàn tất được bước upload.
- `artifacts:when: always` giúp lưu artifacts thông thường như log và screenshot khi job thất bại.
- `after_script` chạy sau `script` và trước khi upload artifacts; nó có thể gom bằng chứng nhưng không cứu được trường hợp Runner bị dừng đột ngột.
- Nhiều suite hoặc shard nên ghi report vào file riêng và dùng glob có kiểm soát.
- Bằng chứng cần được giới hạn, che secrets, đặt thời hạn lưu và bảo vệ quyền truy cập.
- Kiểm thử cả pass và fail để xác nhận JUnit report cùng bằng chứng đều được lưu đúng.

## Câu hỏi tự kiểm tra

1. `artifacts:reports:junit` và `artifacts:paths` khác nhau ở mục đích nào?
2. Vì sao report JUnit có thể được upload khi job thất bại trong khi log khai báo ở `paths` có thể không được lưu theo mặc định?
3. `after_script` hỗ trợ thu thập bằng chứng thất bại như thế nào và có những giới hạn gì?
4. Một pipeline chia test thành bốn shard. Bạn sẽ đặt tên report và khai báo glob ra sao để GitLab nhận đủ kết quả?
5. Vì sao screenshot và browser trace cần được kiểm tra trước khi lưu thành artifacts?

