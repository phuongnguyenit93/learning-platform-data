# Thu thập độ bao phủ và áp dụng ngưỡng theo yêu cầu dự án

Kiểm thử tự động giúp phát hiện lỗi, còn **độ bao phủ mã nguồn (code coverage)** cho biết những phần nào của chương trình đã được chạy trong quá trình kiểm thử. Trong pipeline GitLab CI/CD, bạn có thể thu thập phần trăm coverage từ log job, tải báo cáo dạng XML để GitLab hiển thị phần thay đổi được kiểm thử trong merge request, và đặt ngưỡng tối thiểu để job thất bại khi chất lượng kiểm thử giảm dưới yêu cầu.

Ba việc này có liên quan nhưng có cách thực hiện khác nhau. GitLab dùng thuộc tính **coverage** để đọc phần trăm từ log; **artifacts:reports:coverage_report** để nhận báo cáo chi tiết; còn việc chặn pipeline khi không đạt ngưỡng thường do công cụ coverage hoặc script kiểm tra trả về exit code khác 0. Bài này hướng dẫn ghép các phần đó thành một quality gate có thể giải thích và duy trì.

## 1. Coverage đo điều gì?

Coverage đo mức độ mã nguồn được thực thi khi chạy bộ kiểm thử. Tùy công cụ, báo cáo có thể cung cấp nhiều chỉ số:

| Chỉ số | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Line coverage | Bao nhiêu dòng mã có thể thực thi đã được chạy? | 85 trong 100 dòng được chạy, coverage là 85%. |
| Statement coverage | Bao nhiêu câu lệnh đã được thực thi? | Một dòng có thể chứa nhiều statement; chạy một statement không nhất thiết chạy tất cả. |
| Function coverage | Bao nhiêu hàm hoặc phương thức đã được gọi? | 40 trong 50 hàm được gọi, coverage là 80%. |
| Branch coverage | Bao nhiêu nhánh quyết định đã được đi qua? | Với điều kiện if/else, cần kiểm tra cả hai hướng để đạt đủ nhánh. |

Các công cụ có thể định nghĩa hoặc tính những chỉ số này hơi khác nhau. Khi chọn một ngưỡng, hãy ghi rõ metric, phạm vi file và cách công cụ tính toán để nhóm không so sánh các con số không cùng ý nghĩa.

Coverage cao không chứng minh chương trình đúng. Một dòng có thể được thực thi mà không kiểm tra kết quả; một test có thể đi qua nhánh nhưng không xác nhận hành vi mong đợi. Vì vậy, coverage nên được đọc cùng với chất lượng assertion, độ ổn định của test, review và các kiểm tra bảo mật.

## 2. Thu thập coverage trong GitLab CI/CD

GitLab có hai cơ chế chính để nhận dữ liệu coverage:

| Cơ chế | Cấu hình | Kết quả |
|---|---|---|
| Phần trăm coverage từ log | Keyword **coverage** ở job, kèm regular expression có nhóm bắt giá trị. | GitLab ghi nhận phần trăm coverage tổng thể của job và pipeline để hiển thị trong giao diện. |
| Báo cáo coverage chi tiết | **artifacts:reports:coverage_report** với định dạng Cobertura hoặc JaCoCo. | GitLab có thể chú thích các dòng được cover hoặc chưa cover trong diff của merge request. |

Hai cơ chế này độc lập. Khai báo **coverage** không tạo báo cáo dòng mã; khai báo **coverage_report** cũng không tự động đặt ngưỡng phần trăm tối thiểu. Muốn có cả số liệu tổng thể và chú thích trên diff, hãy cấu hình cả hai nếu công cụ hỗ trợ.

## 3. Lấy phần trăm từ log bằng keyword coverage

Keyword **coverage** nhận một regular expression. GitLab tìm trong log job một dòng phù hợp và lấy giá trị từ nhóm capture. Ví dụ, script in ra dòng có định dạng ổn định:

~~~text
TOTAL_COVERAGE=86.4%
~~~

Job có thể khai báo:

~~~yaml
test_coverage:
  stage: test
  script:
    - npm run test:coverage
  coverage: '/TOTAL_COVERAGE=([0-9.]+%)/'
~~~

Regex ở đây tìm chuỗi **TOTAL_COVERAGE=** và capture phần trăm phía sau. Hãy bảo đảm script luôn in đúng định dạng, không đổi tên marker hoặc thêm ký tự không mong muốn. Nếu log không có dòng khớp, GitLab không thể ghi nhận coverage cho job.

Không nên phụ thuộc vào một bảng log dài của package manager nếu có thể tạo marker riêng. Định dạng đầu ra ổn định giúp regex ít bị ảnh hưởng khi nâng phiên bản công cụ hoặc thay đổi cách trình bày báo cáo.

Keyword **coverage** chỉ thu thập số liệu để hiển thị. Nó không so sánh phần trăm với ngưỡng và không làm job thất bại khi coverage thấp. Việc áp dụng ngưỡng cần được thực hiện trong công cụ kiểm thử hoặc một bước kiểm tra riêng.

## 4. Tạo báo cáo chi tiết cho merge request

GitLab nhận báo cáo qua artifact report:

~~~yaml
artifacts:
  reports:
    coverage_report:
      coverage_format: cobertura
      path: coverage/cobertura-coverage.xml
~~~

GitLab hỗ trợ định dạng **Cobertura** và **JaCoCo** cho coverage report. Đường dẫn phải trỏ đến file XML mà công cụ thực sự tạo ra trong working directory của job. Với một số công cụ, tên file hoặc thư mục đầu ra cần được cấu hình rõ ràng.

Khi report được tải lên thành công, GitLab dùng dữ liệu đó để hiển thị thông tin coverage trên các dòng thay đổi trong merge request diff. Người review có thể nhận ra dòng nào được test thực thi và dòng nào chưa được cover, từ đó yêu cầu test bổ sung cho phần thay đổi quan trọng.

Coverage report có thể được upload ngay cả khi job thất bại. Tuy nhiên, file báo cáo vẫn phải được công cụ tạo ra; GitLab không thể tạo report nếu quá trình kiểm thử dừng trước khi sinh XML.

Để người dùng tải file XML hoặc JSON tổng hợp, khai báo thêm **artifacts:paths**. Report giúp GitLab phân tích dữ liệu; paths giữ file trong archive artifact thông thường.

## 5. Ví dụ hoàn chỉnh với Node.js, nyc và Mocha

Ví dụ dưới đây dùng **nyc** (Istanbul) để đo coverage cho ứng dụng Node.js, tạo báo cáo Cobertura và JSON summary, rồi kiểm tra ngưỡng trước khi job kết thúc.

Trong **package.json**, khai báo script:

~~~json
{
  "scripts": {
    "test:coverage": "nyc mocha",
    "coverage:check": "nyc check-coverage --lines 85 --statements 85 --functions 80 --branches 75"
  },
  "devDependencies": {
    "mocha": "^11.0.0",
    "nyc": "^17.1.0"
  }
}
~~~

Tạo file cấu hình **.nycrc.json**:

~~~json
{
  "all": true,
  "include": [
    "src/**/*.js"
  ],
  "exclude": [
    "src/generated/**",
    "**/*.test.js"
  ],
  "reporter": [
    "text",
    "cobertura",
    "json-summary"
  ],
  "report-dir": "coverage"
}
~~~

Trong cấu hình này:

- **all: true** yêu cầu công cụ tính cả file mã nguồn phù hợp trong phạm vi include, kể cả file chưa được test import.
- **include** giới hạn phạm vi vào mã ứng dụng.
- **exclude** loại file sinh tự động và file test khỏi mẫu số, nếu đây là chính sách đã thống nhất của dự án.
- **reporter** tạo bảng text, XML Cobertura và JSON summary.
- **report-dir** gom các báo cáo vào thư mục **coverage/**.

Sau đó khai báo job:

~~~yaml
test_coverage:
  stage: test
  image: node:22-bookworm
  script:
    - npm ci
    - |
      set +e
      npm run test:coverage
      test_status=$?

      if [ -f coverage/coverage-summary.json ]; then
        node -e "const total = require('./coverage/coverage-summary.json').total; console.log('TOTAL_COVERAGE=' + total.lines.pct + '%')"
      fi

      if [ "$test_status" -ne 0 ]; then
        exit "$test_status"
      fi

      npm run coverage:check
  coverage: '/TOTAL_COVERAGE=([0-9.]+%)/'
  artifacts:
    when: always
    paths:
      - coverage/cobertura-coverage.xml
      - coverage/coverage-summary.json
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage/cobertura-coverage.xml
    expire_in: 14 days
~~~

Script chạy test trước, ghi lại exit code, rồi in marker từ JSON summary nếu file báo cáo đã tồn tại. Nếu test thất bại, job trả lại exit code lỗi của test. Nếu test thành công, lệnh **nyc check-coverage** so sánh từng metric với ngưỡng đã cấu hình; khi bất kỳ metric nào thấp hơn ngưỡng, lệnh trả về lỗi và job thất bại.

Thứ tự này giúp GitLab có thể đọc phần trăm từ log kể cả khi coverage gate thất bại, miễn là công cụ đã tạo JSON summary. **artifacts:when: always** yêu cầu Runner cố gắng tải các file paths kể cả khi job thất bại; báo cáo vẫn chỉ tồn tại nếu công cụ đã sinh chúng.

Ví dụ giả định dự án đã cấu hình Mocha và các test trong repository. Hãy xác nhận phiên bản Node.js, Mocha và nyc tương thích với ứng dụng; dùng lockfile và **npm ci** để cài đúng dependency.

## 6. Đặt ngưỡng theo yêu cầu dự án

Không có một con số coverage phù hợp cho mọi hệ thống. Ngưỡng nên phản ánh rủi ro, loại sản phẩm, mức độ trưởng thành của bộ test và khả năng duy trì. Một dự án mới có thể bắt đầu với baseline hiện tại rồi tăng dần; hệ thống xử lý thanh toán hoặc phân quyền có thể cần ngưỡng cao hơn ở các module rủi ro.

Ví dụ bảng chính sách:

| Phạm vi | Line | Branch | Function | Cách áp dụng |
|---|---:|---:|---:|---|
| Mục tiêu baseline ban đầu | 70% | 60% | 65% | Ghi nhận mức hiện tại, lập kế hoạch cải thiện. |
| Module nghiệp vụ cốt lõi | 90% | 85% | 90% | Bắt buộc test cho luồng quan trọng và các nhánh quyết định. |
| Module mới hoặc thay đổi lớn | 85% | 80% | 85% | Đặt ngưỡng trước khi merge để tránh giảm chất lượng. |

Các con số trên chỉ là ví dụ minh họa chính sách. Hãy thống nhất ngưỡng với nhóm phát triển và chủ sở hữu sản phẩm dựa trên baseline thực tế, rủi ro và chi phí kiểm thử. Đừng sao chép ngưỡng mẫu vào mọi repository mà không xem xét cấu trúc mã nguồn.

Có thể chọn một trong các chiến lược:

1. **Ngưỡng toàn dự án:** tổng coverage của repository phải đạt một mức tối thiểu. Dễ triển khai, nhưng module mới có thể bị che bởi lượng mã cũ lớn.
2. **Ngưỡng theo module:** áp dụng mức khác nhau cho thư mục hoặc thành phần quan trọng. Phù hợp khi rủi ro giữa các phần của hệ thống khác nhau.
3. **Ngưỡng cho phần thay đổi:** yêu cầu code mới hoặc diff trong merge request có coverage phù hợp. Giúp tránh giảm chất lượng khi thêm chức năng mà không cần nâng ngay toàn bộ baseline cũ.
4. **Ngưỡng tăng dần:** giữ baseline hiện tại, không cho giảm và tăng mục tiêu theo từng giai đoạn. Phù hợp với repository cũ có nhiều mã chưa được kiểm thử.

GitLab hiển thị diff coverage từ report nhưng việc đặt ngưỡng để chặn merge cần một job hoặc công cụ kiểm tra riêng. Không nhầm chú thích coverage trên merge request với một quality gate tự động.

## 7. Chọn metric và phạm vi đo hợp lý

Line coverage dễ hiểu nhưng có thể bỏ sót nhánh logic chưa được kiểm thử. Ví dụ, test gọi hàm với giá trị hợp lệ có thể chạy dòng **if** nhưng chưa đi qua nhánh xử lý lỗi. Branch coverage giúp phát hiện thiếu trường hợp này.

Khi xây dựng chính sách:

- Chọn line hoặc statement làm chỉ số tổng quan dễ theo dõi.
- Dùng branch coverage cho logic điều kiện, phân quyền, tính tiền và xử lý lỗi.
- Dùng function coverage để nhận diện các hàm chưa được gọi, nhưng không coi việc gọi hàm là bằng chứng hành vi đúng.
- Theo dõi diff coverage để tập trung vào phần mã mới hoặc thay đổi.
- Đánh giá riêng mã sinh tự động, mã vendor, migration, adapter và file cấu hình; chỉ loại khỏi coverage khi có lý do rõ ràng và áp dụng nhất quán.

Không loại file chỉ để làm phần trăm đẹp hơn. Nếu bỏ qua generated code hoặc adapter khó kiểm thử, hãy ghi lại phạm vi loại trừ và cân nhắc kiểm tra ở cấp tích hợp.

## 8. Áp dụng ngưỡng bằng các công cụ khác

Mỗi hệ sinh thái có công cụ riêng để tạo báo cáo và làm job thất bại khi coverage thấp:

| Hệ sinh thái | Công cụ thường dùng | Ví dụ đặt ngưỡng |
|---|---|---|
| Node.js | nyc/Istanbul, Jest | nyc check-coverage; Jest coverageThreshold. |
| Python | coverage.py, pytest-cov | pytest --cov và --cov-fail-under. |
| Java | JaCoCo với Maven hoặc Gradle | Cấu hình rule check trong JaCoCo Maven plugin hoặc verification task tương ứng. |
| Go | go test, go tool cover | Tạo profile coverage rồi dùng script kiểm tra phần trăm hoặc các package bắt buộc. |

Ví dụ với Python:

~~~yaml
python_coverage:
  stage: test
  image: python:3.12
  script:
    - pip install -r requirements-dev.txt
    - mkdir -p coverage
    - pytest --cov=app --cov-report=term --cov-report=xml:coverage/coverage.xml --cov-fail-under=85
  artifacts:
    when: always
    paths:
      - coverage/coverage.xml
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage/coverage.xml
    expire_in: 14 days
~~~

Tham số **--cov-fail-under=85** làm pytest-cov trả về trạng thái thất bại nếu tổng coverage thấp hơn 85%. Báo cáo XML được tạo để GitLab sử dụng; định dạng XML cần tương thích với Cobertura mà GitLab hỗ trợ.

Với Java, JaCoCo có thể tạo báo cáo XML và áp dụng rule kiểm tra bundle, package hoặc class theo các counter như LINE, BRANCH và INSTRUCTION. Đặt rule trong build tool để Maven hoặc Gradle trả về lỗi khi không đạt. Sau đó cấu hình GitLab report theo định dạng **jacoco** và đúng đường dẫn XML được plugin tạo ra.

Với Go, lệnh **go test -coverprofile=coverage.out ./...** tạo profile. Có thể dùng **go tool cover -func=coverage.out** để xem coverage theo hàm; nếu cần ngưỡng toàn repository, viết script đọc kết quả và trả exit code khác 0 khi dưới mức yêu cầu. GitLab không tự áp dụng ngưỡng từ file profile.

## 9. Phân biệt coverage tổng thể và diff coverage

Coverage tổng thể phản ánh phạm vi mã nguồn trong báo cáo của một lần chạy. Diff coverage tập trung vào các dòng thay đổi trong merge request. Hai con số có thể khác nhau đáng kể:

~~~text
Coverage toàn dự án: 88%
Coverage trên phần thay đổi của merge request: 52%
~~~

Một dự án có thể có coverage tổng thể cao nhờ các module cũ đã được test kỹ, trong khi thay đổi mới lại thiếu test. Ngược lại, một merge request nhỏ có thể có diff coverage cao dù baseline toàn dự án còn thấp.

Hãy dùng coverage tổng thể để theo dõi sức khỏe dài hạn và diff coverage để review thay đổi mới. Nếu dự án cần chặn merge khi diff coverage thấp, tạo quality gate đọc dữ liệu report hoặc dùng công cụ phân tích hỗ trợ chính sách đó. Đảm bảo gate dùng cùng định nghĩa file, nhánh so sánh và metric với báo cáo GitLab.

## 10. Kiểm tra báo cáo và ngưỡng sau mỗi lần chạy

Sau khi pipeline chạy, kiểm tra theo thứ tự:

1. **Log job:** tìm marker coverage hoặc bảng tổng hợp để xác nhận regex có khớp.
2. **Coverage trong giao diện:** mở pipeline/job và xác nhận GitLab hiển thị phần trăm.
3. **Artifact XML:** tải hoặc mở artifact để kiểm tra file report không rỗng và đúng định dạng.
4. **Merge request diff:** xác nhận các dòng thay đổi có chú thích coverage nếu report được nhận thành công.
5. **Threshold gate:** cố ý hạ ngưỡng trong nhánh thử nghiệm hoặc dùng test fixture có coverage thấp để xác nhận job trả về trạng thái thất bại.
6. **Phạm vi đo:** xác nhận các file được include/exclude đúng chính sách, không bỏ sót mã mới hoặc vô tình tính file sinh tự động.

Nếu coverage không hiển thị, kiểm tra regex có nhóm capture, log có marker và job có chạy công cụ tạo summary. Nếu diff không có chú thích, kiểm tra đường dẫn XML, định dạng report, artifact upload và việc file chứa thông tin line coverage cho đúng commit.

## 11. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Job có report nhưng GitLab không hiện phần trăm | Regex của keyword coverage không khớp log hoặc thiếu capture group. | In marker ổn định và kiểm tra regex với đúng log. |
| Coverage hiển thị nhưng job vẫn thành công dưới ngưỡng | Keyword coverage chỉ thu thập số liệu, không áp dụng quality gate. | Dùng check-coverage hoặc tùy chọn fail-under của công cụ. |
| Merge request không có chú thích dòng | XML không đúng định dạng, sai path hoặc không được upload. | Kiểm tra coverage_report, Cobertura/JaCoCo và file được tạo. |
| Coverage giảm bất ngờ | Phạm vi include/exclude thay đổi hoặc test không chạy một phần mã. | So sánh cấu hình công cụ và báo cáo giữa các commit. |
| Test thất bại và không có report | Công cụ dừng trước khi sinh XML hoặc script kết thúc quá sớm. | Cấu hình reporter tạo dữ liệu khi test lỗi và dùng artifacts:when phù hợp. |
| Coverage cao nhưng lỗi vẫn lọt | Test thực thi dòng mã nhưng assertion chưa kiểm tra hành vi. | Review chất lượng assertion, nhánh lỗi, boundary và dữ liệu đầu vào. |
| Ngưỡng quá cao làm pipeline khó duy trì | Mục tiêu không dựa trên baseline và rủi ro thực tế. | Bắt đầu từ baseline, tăng dần và đặt ngưỡng riêng cho module quan trọng. |
| File generated làm coverage thấp | Công cụ tính cả mã sinh tự động hoặc vendor. | Đặt include/exclude rõ ràng, có lý do và review định kỳ. |

Không sửa regex hoặc hạ ngưỡng chỉ để pipeline xanh mà chưa xác định nguyên nhân. Mỗi thay đổi trong chính sách coverage cần có lý do, phạm vi và người chịu trách nhiệm.

## 12. Bài thực hành

Trong repository thử nghiệm, hãy thực hiện:

1. Cấu hình công cụ coverage cho ứng dụng và tạo báo cáo text, JSON summary cùng XML Cobertura hoặc JaCoCo.
2. Thêm keyword **coverage** với regex bắt marker phần trăm từ log.
3. Thêm **artifacts:reports:coverage_report** và **artifacts:paths** để GitLab nhận report và người dùng tải file.
4. Đặt ngưỡng line, branch và function theo yêu cầu của một module thử nghiệm.
5. Chạy pipeline khi đạt ngưỡng, sau đó giảm test để một metric thấp hơn ngưỡng và xác nhận job thất bại.
6. Tạo merge request thay đổi một nhánh logic; kiểm tra diff coverage và bổ sung test cho nhánh chưa được cover.
7. Thử loại một file generated khỏi phạm vi đo, ghi lại lý do và xác nhận coverage được tính theo chính sách đã chọn.
8. So sánh coverage tổng thể và diff coverage, giải thích tại sao hai số có thể khác nhau.

## 13. Tự kiểm tra

- [ ] Tôi phân biệt line, statement, function và branch coverage.
- [ ] Tôi hiểu keyword **coverage** lấy phần trăm từ log bằng regex capture.
- [ ] Tôi biết **coverage** không tự động chặn pipeline khi dưới ngưỡng.
- [ ] Tôi biết khai báo **artifacts:reports:coverage_report** với Cobertura hoặc JaCoCo.
- [ ] Tôi phân biệt coverage tổng thể và diff coverage trên merge request.
- [ ] Tôi biết đặt ngưỡng trong công cụ coverage hoặc script trả exit code thất bại.
- [ ] Tôi xác định được include/exclude và phạm vi mã nguồn được đo.
- [ ] Tôi kiểm tra log, XML report, artifact upload và quality gate sau pipeline.
- [ ] Tôi hiểu coverage cao không thay thế assertion tốt và review chất lượng test.

## Tài liệu tham khảo

- [GitLab Docs: Code coverage](https://docs.gitlab.com/ci/testing/code_coverage/)
- [GitLab Docs: Coverage visualization](https://docs.gitlab.com/ci/testing/code_coverage/#coverage-visualization)
- [GitLab Docs: Job artifacts and reports](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [Istanbul nyc: Check coverage](https://github.com/istanbuljs/nyc#checking-coverage)
- [pytest-cov: Fail under](https://pytest-cov.readthedocs.io/en/latest/config.html)
