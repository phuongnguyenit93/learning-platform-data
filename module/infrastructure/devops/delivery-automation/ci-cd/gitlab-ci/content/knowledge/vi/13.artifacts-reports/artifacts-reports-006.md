# JUnit report để hiển thị kết quả kiểm thử trong GitLab

## Mục tiêu

Sau bài này, bạn có thể cấu hình job kiểm thử xuất báo cáo JUnit XML và để GitLab hiển thị kết quả trong pipeline hoặc merge request. Bạn sẽ biết cách khai báo `artifacts:reports:junit`, chọn đường dẫn cho một hay nhiều file báo cáo, giữ báo cáo khi kiểm thử thất bại và phân biệt trạng thái job với nội dung báo cáo.

Bài học thuộc module `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`, nơi bạn thực hành thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`. Trong quy trình build và kiểm thử, log console thường quá dài để reviewer tìm nhanh test nào thất bại. JUnit report chuẩn hóa kết quả theo test case để GitLab tổng hợp, giúp nhóm xem lỗi và so sánh kết quả ngay trong giao diện.

## JUnit report là gì?

JUnit report là tệp XML mô tả kết quả chạy kiểm thử theo cấu trúc test suite và test case. Nhiều framework có thể xuất định dạng JUnit XML, dù tên tùy chọn hoặc chi tiết XML khác nhau giữa các công cụ.

Một báo cáo thường chứa:

- **Test suite:** nhóm test được chạy, thường tương ứng module, class hoặc bộ kiểm thử.
- **Test case:** một test riêng lẻ với tên, class và thời gian chạy.
- **Failure:** test chạy nhưng assertion hoặc điều kiện mong đợi không đạt.
- **Error:** test gặp lỗi thực thi, chẳng hạn exception ngoài dự kiến hoặc lỗi khởi tạo.
- **Skipped:** test bị bỏ qua theo điều kiện hoặc cấu hình.

Ví dụ XML rút gọn:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites tests="3" failures="1" errors="0" skipped="1" time="0.42">
  <testsuite name="OrderServiceTest" tests="3" failures="1" errors="0" skipped="1" time="0.42">
    <testcase classname="OrderServiceTest" name="creates_order" time="0.12"/>
    <testcase classname="OrderServiceTest" name="rejects_invalid_address" time="0.08">
      <failure message="Expected validation error" type="AssertionError">
        Address must contain a postal code
      </failure>
    </testcase>
    <testcase classname="OrderServiceTest" name="uses_external_gateway" time="0.22">
      <skipped message="Gateway credentials are not configured"/>
    </testcase>
  </testsuite>
</testsuites>
```

GitLab đọc cấu trúc test suite/test case và các phần tử failure, error, skipped để tạo bản tổng hợp. Chỉ đổi tên file thành `.xml` không biến một tài liệu XML bất kỳ thành JUnit report; nội dung phải theo cấu trúc JUnit XML mà GitLab hỗ trợ.

## Khai báo `artifacts:reports:junit`

GitLab nhận JUnit report thông qua cấu hình `artifacts:reports:junit` trong job tạo báo cáo. Ví dụ sau dùng Maven Surefire để chạy kiểm thử Java và xuất file trong `target/surefire-reports/`:

```yaml
stages:
  - test

unit_tests:
  stage: test
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode test
  artifacts:
    when: always
    reports:
      junit:
        - target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
    expire_in: 1 week
```

Trong ví dụ:

- `mvn --batch-mode test` chạy bộ kiểm thử và Maven Surefire tạo JUnit XML.
- `artifacts:reports:junit` chỉ định các file GitLab cần đọc để tổng hợp test results.
- `artifacts:paths` lưu thư mục báo cáo như artifact thông thường để người có quyền có thể tải file XML gốc.
- `when: always` giúp lưu cả artifact thông thường ở `paths` khi job thất bại.
- `expire_in` đặt thời hạn lưu artifact theo cấu hình project.

Đường dẫn trong `reports:junit` được tính từ thư mục làm việc của repository trong job. Báo cáo phải được tạo trước khi job kết thúc và nằm đúng đường dẫn mà cấu hình chỉ định. Hãy kiểm tra tên file thực tế do framework tạo ra; Maven Surefire thường dùng mẫu `TEST-*.xml`, còn plugin hoặc framework khác có thể dùng tên khác.

`artifacts:reports` được GitLab tải lên bất kể job thành công hay thất bại, miễn job đi đến bước upload artifacts. Thuộc tính `when: always` trong ví dụ chủ yếu bảo đảm thư mục khai báo ở `artifacts:paths` cũng được lưu khi job thất bại; báo cáo thuộc `reports` vốn đã được upload trong cả hai trường hợp. Job bị hủy hoặc hết thời gian trước bước upload có thể không tạo được artifact.

## GitLab hiển thị kết quả ở đâu?

Khi GitLab nhận được JUnit report hợp lệ, kết quả có thể được tổng hợp ở các vị trí sau:

- **Pipeline details:** xem tổng quan số test, test thất bại, test bị bỏ qua và chi tiết từng test trong trang pipeline.
- **Merge request widget:** khi pipeline liên quan đến merge request có JUnit report, reviewer có thể xem tóm tắt test và nhận biết thay đổi về kết quả kiểm thử.
- **Job artifacts:** nếu cấu hình thêm `artifacts:paths`, người có quyền có thể tải file XML gốc để điều tra hoặc xử lý bằng công cụ khác.

Việc hiển thị trong merge request phụ thuộc pipeline được tạo cho merge request và report được upload thành công. Chỉ có một job push thông thường trên branch không tự tạo merge request widget.

GitLab có thể tổng hợp report từ nhiều file được khai báo trong cùng job và từ các job kiểm thử khác nhau trong pipeline. Vì vậy, có thể tách unit test, integration test và API test thành các job riêng, miễn mỗi job xuất JUnit XML đúng định dạng và khai báo report path của mình.

## Dùng nhiều file báo cáo

Một framework hoặc cấu hình test có thể tạo nhiều XML file, ví dụ mỗi module một file. Dùng danh sách hoặc glob pattern để GitLab thu thập các file:

```yaml
artifacts:
  reports:
    junit:
      - services/api/target/surefire-reports/TEST-*.xml
      - services/billing/target/surefire-reports/TEST-*.xml
```

Glob giúp thu thập nhiều file có cùng quy ước đặt tên. Đường dẫn phải trỏ tới file báo cáo, không chỉ tới một thư mục. Nếu muốn lưu cả thư mục để tải xuống, khai báo riêng trong `artifacts:paths`.

Ví dụ với một job chạy pytest có thể xuất một file XML duy nhất:

```yaml
python_tests:
  stage: test
  image: python:3.12
  script:
    - pip install -r requirements.txt
    - mkdir -p reports
    - pytest --junitxml=reports/pytest-junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/pytest-junit.xml
    paths:
      - reports/pytest-junit.xml
    expire_in: 1 week
```

Lệnh `pytest --junitxml` tạo report ở đường dẫn đã chỉ định. Nếu test thất bại, pytest thường trả mã thoát khác 0 nhưng vẫn ghi report; GitLab có thể upload report và hiển thị test thất bại trong khi job cũng mang trạng thái failed.

## JUnit report không tự quyết định trạng thái job

GitLab dùng exit code của script và các thiết lập job như `allow_failure` để xác định job thành công hay thất bại. JUnit report cung cấp dữ liệu chi tiết về test case cho giao diện; bản thân report không thay thế mã thoát của lệnh kiểm thử.

Ví dụ, nếu test framework ghi một test case có `<failure>` nhưng script vẫn trả mã thoát `0`, job có thể được đánh dấu thành công dù GitLab hiển thị test thất bại trong report. Điều này thường xảy ra khi script vô tình bỏ qua lỗi bằng `|| true`, `allow_failure` hoặc wrapper luôn trả thành công.

```yaml
unit_tests:
  stage: test
  script:
    - ./run-tests-and-write-junit.sh
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
```

Script `run-tests-and-write-junit.sh` cần bảo đảm:

1. Chạy toàn bộ test cần thiết.
2. Ghi JUnit XML ngay cả khi có test thất bại, nếu framework hỗ trợ.
3. Trả mã thoát khác 0 khi test thất bại.
4. Không xóa report trước khi GitLab Runner upload artifacts.

Tránh thêm `|| true` vào lệnh kiểm thử chỉ để pipeline tiếp tục. Nếu cần chạy thêm bước thu thập dữ liệu sau khi test thất bại, hãy lưu mã thoát ban đầu, thực hiện bước bổ sung và trả lại mã thoát đúng để job phản ánh kết quả thật.

## Phân biệt JUnit report với log và artifact thông thường

| Loại đầu ra | Mục đích | Cách khai báo |
| --- | --- | --- |
| Job log | Ghi lại lệnh, output và thông báo trong lúc thực thi. | `script` tự ghi ra stdout/stderr; GitLab lưu job trace. |
| JUnit report | Cung cấp cấu trúc test suite/test case để GitLab tổng hợp kết quả. | `artifacts:reports:junit`. |
| Artifact thông thường | Lưu file build, log phụ, report gốc hoặc package để tải xuống/truyền cho job sau. | `artifacts:paths`. |

Một JUnit XML có thể vừa được khai báo như report để GitLab phân tích, vừa được lưu trong `paths` để tải xuống. Hai cấu hình phục vụ hai mục đích khác nhau. Nếu chỉ khai báo `reports:junit`, GitLab vẫn xử lý report; thêm `paths` khi cần truy cập file gốc qua artifact browser hoặc tải xuống.

## Kết hợp nhiều job kiểm thử

Trong pipeline lớn, mỗi nhóm kiểm thử có thể chạy ở job riêng. Ví dụ:

```yaml
stages:
  - test

unit_tests:
  stage: test
  script:
    - npm ci
    - npm run test:unit -- --reporter=junit --outputFile=reports/unit.xml
  artifacts:
    when: always
    reports:
      junit: reports/unit.xml

api_tests:
  stage: test
  script:
    - npm ci
    - npm run test:api -- --reporter=junit --outputFile=reports/api.xml
  artifacts:
    when: always
    reports:
      junit: reports/api.xml
```

Cú pháp `--reporter` và `--outputFile` chỉ là minh họa; phải thay bằng tùy chọn mà framework đang dùng thực sự hỗ trợ. Mỗi job cần tạo report tại đúng đường dẫn được khai báo. GitLab tổng hợp report từ các job đã chạy, giúp nhóm xem kết quả chung mà vẫn giữ log và nguyên nhân lỗi ở từng job.

Nếu một job không chạy do `rules`, bị skipped hoặc không có runner phù hợp, job đó sẽ không tạo report. Không nên diễn giải việc thiếu report là không có test thất bại; hãy kiểm tra trạng thái job và log để biết test có thực sự được thực thi hay không.

## Định dạng và chất lượng report

Để report có thể được GitLab phân tích chính xác, hãy kiểm tra các điểm sau:

- File là JUnit XML hợp lệ, có test suite và test case theo cấu trúc mà GitLab hỗ trợ.
- Mỗi test case có tên ổn định và thông tin suite/class đủ để phân biệt các test.
- Failure và error chứa thông tin giúp reviewer hiểu nguyên nhân; tránh nhúng token, mật khẩu hoặc dữ liệu nhạy cảm vào thông báo lỗi.
- Thời gian test được ghi theo đơn vị mà framework xuất ra; không tự thay đổi đơn vị giữa các report.
- Các file được tạo trước khi job kết thúc và đường dẫn khớp với `reports:junit`.
- Khi dùng glob, pattern thu thập đúng các XML cần thiết và không thu nhầm file không phải test report.

Một số framework tạo XML theo biến thể JUnit riêng. Nếu GitLab không hiển thị test hoặc báo report không hợp lệ, mở XML đã lưu qua `artifacts:paths`, kiểm tra cấu trúc, encoding và các phần tử testcase/failure. Có thể dùng validator XML và tài liệu của framework để xác nhận file được tạo đúng.

Không đưa thông tin bí mật hoặc dữ liệu cá nhân vào tên test, thông báo assertion hay nội dung failure. Report có thể được hiển thị cho người có quyền xem pipeline hoặc merge request.

## Chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Pipeline không hiển thị test results | Job chưa khai báo `artifacts:reports:junit`, report không được tạo hoặc đường dẫn sai. | Kiểm tra cấu hình job, log tạo report và đường dẫn tính từ repository root. |
| Job failed nhưng không thấy report | Test dừng trước khi framework ghi XML, job bị cancel/timeout hoặc report path sai. | Kiểm tra log, xác nhận framework ghi report khi test fail và job đi đến bước upload artifacts. |
| Job success nhưng report có failure | Script hoặc wrapper trả mã thoát 0 dù test thất bại. | Sửa lệnh test để truyền exit code chính xác; rà soát `|| true` và `allow_failure`. |
| Một số test bị thiếu | Glob không khớp, một job không chạy hoặc framework ghi file ở thư mục khác. | Kiểm tra danh sách file thực tế và trạng thái từng job. |
| Report không hợp lệ | XML sai cấu trúc, encoding hoặc phần tử không tương thích. | Mở XML qua `artifacts:paths`, validate XML và điều chỉnh cấu hình reporter. |
| Không tải được XML gốc | Chỉ khai báo `reports:junit` mà chưa lưu file trong `artifacts:paths`, hoặc artifact đã hết hạn. | Thêm `paths` nếu cần tải file; kiểm tra `expire_in`. |
| Merge request không có test summary | Không có merge request pipeline phù hợp hoặc report không được upload. | Kiểm tra nguồn pipeline, job test và artifact report của pipeline gắn với MR. |

## Bài thực hành

1. Chọn một framework hỗ trợ JUnit XML và cấu hình job test tạo report.
2. Khai báo `artifacts:reports:junit` với đường dẫn report chính xác; thêm `artifacts:paths` nếu cần tải XML gốc.
3. Chạy pipeline với toàn bộ test thành công và xác nhận GitLab hiển thị tổng số test.
4. Tạo một test thất bại có thể tái hiện; xác nhận job failed, report vẫn được upload và GitLab hiển thị test failure.
5. Chia unit test và integration test thành hai job, mỗi job tạo một report riêng; quan sát kết quả tổng hợp trong pipeline.
6. Tạo một đường dẫn report sai có chủ đích, đọc log để tìm nguyên nhân rồi sửa cấu hình.
7. Mở merge request cho nhánh thử nghiệm và kiểm tra test summary nếu pipeline merge request được cấu hình chạy.

Khi hoàn thành, bạn có thể đưa kết quả kiểm thử vào giao diện GitLab bằng JUnit XML, giúp reviewer tìm test thất bại nhanh hơn và theo dõi kết quả giữa các pipeline. Hãy giữ cho mã thoát của lệnh test phản ánh đúng kết quả, đồng thời bảo đảm report được tạo và upload ngay cả khi có kiểm thử không đạt.
