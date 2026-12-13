# Dữ liệu thực thi và báo cáo độ bao phủ

Đánh giá chất lượng mã liên tục cần bằng chứng cho thấy phần mềm đã được kiểm thử như thế nào. Hai nguồn bằng chứng quan trọng là **dữ liệu thực thi** được thu thập khi chạy chương trình và **báo cáo độ bao phủ (coverage report)** được tạo từ dữ liệu đó. Chúng giúp nhóm biết những phần mã nào đã được thực thi trong các lần kiểm thử, nhánh điều khiển nào chưa được đi qua và liệu thay đổi mới có được kiểm tra đủ hay chưa.

Trong module **Continuous Inspection Fundamentals**, coverage là một trong các chỉ số được theo dõi cùng với duplication, complexity và các issue từ rule. Coverage report thường được tạo ở môi trường build/CI rồi được scanner nhập vào lần phân tích tương ứng. Để số liệu có ý nghĩa, nhóm phải bảo đảm test thực sự chạy, công cụ thu thập đúng mã, báo cáo được tạo đúng định dạng và scanner đọc báo cáo của cùng revision đang phân tích.

## 1. Dữ liệu thực thi là gì?

Dữ liệu thực thi (execution data) ghi nhận những phần của chương trình đã được thực thi trong một lần chạy hoặc một tập lần chạy. Dữ liệu này thường được thu thập bằng cách gắn instrumentation vào mã, dùng agent/runtime hỗ trợ hoặc chạy test với công cụ coverage. Tùy ngôn ngữ và công cụ, dữ liệu có thể được ghi dưới dạng file nhị phân, file trung gian hoặc bộ đếm trong bộ nhớ rồi xuất ra tệp.

Ví dụ, khi chạy test cho một hàm phân loại đơn hàng, công cụ có thể ghi nhận:

- Hàm `calculateDiscount` đã được gọi hay chưa.
- Những dòng lệnh nào trong hàm đã được thực thi.
- Nhánh `if` cho khách hàng đủ điều kiện có được đi qua không.
- Nhánh `else` cho khách hàng không đủ điều kiện có được đi qua không.
- Những điều kiện con nào trong biểu thức logic đã nhận giá trị đúng hoặc sai, nếu công cụ hỗ trợ đo mức này.

Dữ liệu thực thi là bằng chứng về **đường đi mà chương trình đã chạy**. Nó không tự chứng minh kết quả tính toán đúng, yêu cầu nghiệp vụ đã được đáp ứng hoặc mọi trường hợp rủi ro đã được kiểm tra. Muốn đánh giá hành vi, test cần có assertion và kỳ vọng rõ ràng.

## 2. Coverage và các loại độ bao phủ

Coverage là phép đo mức độ mã được thực thi trong một tập lần chạy. Công cụ thường biểu diễn số phần tử được thực thi trên tổng số phần tử thuộc phạm vi đo. Mẫu số và cách đếm phụ thuộc loại coverage, ngôn ngữ và công cụ.

### 2.1. Line coverage

Line coverage đo số dòng mã có thể thực thi đã được chạy ít nhất một lần. Nếu báo cáo cho biết 80 trên 100 dòng được thực thi, line coverage là 80%.

Line coverage dễ hiểu và hữu ích để tìm vùng mã chưa được chạy. Tuy nhiên, một dòng có thể chứa nhiều biểu thức hoặc điều kiện. Việc dòng đó được chạy không có nghĩa mọi nhánh logic trên dòng đều đã được kiểm tra.

### 2.2. Statement coverage

Statement coverage đo số câu lệnh thực thi đã được chạy. Một dòng có thể chứa nhiều statement, và một statement có thể trải trên nhiều dòng. Vì vậy, statement coverage có thể khác line coverage.

Tên gọi và cách tính cụ thể thay đổi theo ngôn ngữ và công cụ. Khi so sánh các dự án hoặc báo cáo, cần kiểm tra loại coverage mà hệ thống đang hiển thị thay vì mặc định mọi phần trăm đều cùng một phép đo.

### 2.3. Branch coverage

Branch coverage đo các nhánh có thể đi ra từ điểm rẽ nhánh, chẳng hạn hai hướng của câu lệnh `if`, các nhánh `switch` hoặc kết quả của biểu thức điều kiện theo cách công cụ định nghĩa.

Ví dụ:

```javascript
function canReceiveDiscount(customer) {
  if (customer.isActive && customer.totalSpent >= 1000) {
    return true;
  }
  return false;
}
```

Nếu test chỉ tạo khách hàng đang hoạt động và có tổng chi tiêu đủ lớn, nhánh trả về `true` được thực thi. Nhánh trả về `false` chưa chắc đã được kiểm tra. Để đi qua nhánh còn lại, có thể thêm test cho khách hàng không hoạt động hoặc có tổng chi tiêu dưới ngưỡng.

Branch coverage thường cung cấp thông tin sâu hơn line coverage đối với logic rẽ nhánh, nhưng vẫn không chứng minh mọi tổ hợp đầu vào hoặc mọi điều kiện nghiệp vụ đã được kiểm tra.

### 2.4. Function/method coverage

Function coverage đo số hàm hoặc phương thức được gọi trong tập test. Chỉ số này giúp tìm các thành phần chưa được thực thi, nhưng một hàm có thể có nhiều nhánh nội bộ. Hàm được gọi một lần không có nghĩa mọi hành vi của nó đã được kiểm tra.

### 2.5. Condition coverage và các mức nâng cao

Condition coverage xem xét từng điều kiện con trong biểu thức logic, ví dụ `customer.isActive` và `customer.totalSpent >= 1000`. Một số công cụ hoặc tiêu chuẩn kiểm thử còn hỗ trợ các tiêu chí như Modified Condition/Decision Coverage (MC/DC), yêu cầu chứng minh từng điều kiện con có thể ảnh hưởng độc lập đến kết quả quyết định.

Các mức này hữu ích trong hệ thống có yêu cầu an toàn hoặc rủi ro cao, nhưng chi phí thiết kế và duy trì test thường lớn hơn. Nhóm cần chọn tiêu chí dựa trên yêu cầu hệ thống, quy định áp dụng và khả năng công cụ hỗ trợ.

### 2.6. Không so sánh phần trăm khi khác loại đo

Line coverage 85% và branch coverage 85% không có cùng ý nghĩa. Tương tự, hai công cụ có thể dùng cách loại trừ, cách tính generated code hoặc định nghĩa phần tử có thể thực thi khác nhau. Trước khi so sánh, hãy xác nhận:

- Loại coverage đang đo.
- Phạm vi source và các tệp bị loại trừ.
- Phiên bản công cụ và cách instrumentation.
- Tập test đã chạy và revision được đo.
- Cách gộp dữ liệu từ nhiều job hoặc nhiều lần chạy.

## 3. Báo cáo độ bao phủ chứa những gì?

Coverage report là bản trình bày hoặc dữ liệu trao đổi được tạo từ execution data. Báo cáo có thể cung cấp số liệu tổng hợp theo project, package, thư mục, file, class, function hoặc dòng mã. Một báo cáo chi tiết thường cho biết phần tử nào được thực thi và phần tử nào chưa được thực thi.

Các trường thường gặp gồm:

| Trường | Ý nghĩa |
|---|---|
| Covered elements | Số dòng, statement, branch hoặc phần tử đã được thực thi |
| Total elements | Tổng số phần tử có thể đo trong phạm vi |
| Coverage percentage | Tỷ lệ phần tử được thực thi trên tổng số phần tử |
| Uncovered lines/branches | Vị trí chưa được thực thi |
| File/package/class | Đơn vị mã được tổng hợp số liệu |
| Source path | Đường dẫn dùng để ánh xạ kết quả về mã nguồn |
| Session/build metadata | Thông tin lần chạy hoặc môi trường tạo báo cáo, nếu định dạng có hỗ trợ |

Ví dụ một bảng kết quả minh họa:

| Thành phần | Line coverage | Branch coverage |
|---|---:|---:|
| `DiscountService` | 92% | 75% |
| `OrderValidator` | 80% | 60% |
| `PaymentPolicy` | 100% | 100% |
| Toàn phạm vi | 88% | 70% |

Các con số chỉ minh họa cách đọc báo cáo. Số tổng hợp không nhất thiết là trung bình cộng phần trăm của từng file; nhiều công cụ tính từ tổng số phần tử đã cover và tổng số phần tử có thể cover.

### 3.1. Báo cáo tổng hợp và báo cáo chi tiết

Báo cáo tổng hợp giúp theo dõi xu hướng và so sánh các lần chạy. Báo cáo chi tiết giúp lập trình viên tìm vị trí chưa được kiểm thử và xác định test cần bổ sung. Khi một quality gate fail vì coverage trên mã mới thấp, người phát triển cần xem đến mức file hoặc dòng để hiểu vùng thiếu bằng chứng.

### 3.2. Báo cáo coverage khác báo cáo kết quả test

Test report cho biết test nào đã chạy, test nào pass/fail, thời lượng và thông tin lỗi. Coverage report cho biết mã nào đã được thực thi trong lần chạy đó. Hai báo cáo bổ sung cho nhau:

- Test report trả lời: các trường hợp kiểm thử có hoàn thành và đạt kỳ vọng không?
- Coverage report trả lời: các phần mã nào đã được đi qua trong quá trình chạy?

Một test suite có thể pass nhưng coverage thấp vì nhiều mã chưa được gọi. Coverage có thể cao nhưng test vẫn fail vì assertion phát hiện kết quả sai. Không nên thay thế một loại báo cáo bằng loại còn lại.

## 4. Nguồn tạo execution data và coverage report

Nguồn dữ liệu thường là test runner kết hợp với công cụ coverage hoặc runtime agent. Công cụ phù hợp tùy ngôn ngữ, framework và cách build.

### 4.1. Instrumentation khi chạy test

Instrumentation là kỹ thuật chèn hoặc kích hoạt cơ chế ghi nhận để biết mã nào đã chạy. Công cụ có thể sửa bytecode, thêm probe vào mã đã biên dịch, chuyển đổi mã nguồn hoặc dùng tính năng instrumentation của runtime.

Quy trình phổ biến:

1. Chuẩn bị mã nguồn và dependency.
2. Biên dịch hoặc instrument mã nếu công cụ yêu cầu.
3. Chạy test với agent hoặc runtime coverage được kích hoạt.
4. Thu thập dữ liệu thực thi.
5. Xuất dữ liệu thành coverage report.
6. Đưa report cho scanner hoặc lưu làm artifact.

Instrumentation có thể làm tăng thời gian chạy hoặc thay đổi đặc tính thực thi. Nếu cần đo hiệu năng, không nên mặc định kết quả từ lần chạy có instrumentation đại diện cho hiệu năng production.

### 4.2. Ví dụ công cụ theo hệ sinh thái

| Hệ sinh thái | Công cụ thường gặp | Đầu ra có thể dùng |
|---|---|---|
| Java/JVM | JaCoCo | Execution data và XML/HTML report |
| JavaScript/TypeScript | Istanbul/nyc, V8 coverage | LCOV, JSON hoặc HTML tùy cấu hình |
| Python | coverage.py | `.coverage`, XML, JSON hoặc HTML |
| .NET | Coverlet hoặc công cụ tương đương | Cobertura, OpenCover hoặc định dạng hỗ trợ khác |
| C/C++ | gcov/lcov hoặc công cụ tương đương | Dữ liệu gcov, LCOV hoặc report của công cụ |

Đây là ví dụ phổ biến, không phải danh sách đầy đủ hoặc bảo đảm mọi phiên bản đều tương thích với mọi analyzer. Hãy xác nhận định dạng mà công cụ phân tích chất lượng đang sử dụng hỗ trợ.

### 4.3. Ví dụ tạo coverage report

Ví dụ với Python và `coverage.py`:

```bash
python -m pip install coverage
coverage run -m pytest
coverage report
coverage xml -o coverage.xml
```

Lệnh đầu cài công cụ, lệnh tiếp theo chạy pytest dưới cơ chế thu thập coverage, sau đó hiển thị báo cáo và xuất XML. Trong dự án thực tế, nên khóa phiên bản dependency và dùng môi trường ảo hoặc môi trường build đã được khai báo.

Ví dụ với JavaScript, một dự án có thể cấu hình test runner để sinh LCOV:

```bash
npm ci
npm test -- --coverage
```

Đường dẫn đầu ra có thể là `coverage/lcov.info`, nhưng phải kiểm tra cấu hình thực tế của test runner. Tên thư mục hoặc file không được mặc định nếu dự án đã tùy chỉnh reporter.

## 5. Tích hợp dữ liệu thực thi vào CI

Trong CI, execution data thường được tạo trong job test. Scanner có thể chạy cùng job hoặc ở job khác sau khi nhận coverage report qua artifact. Điều quan trọng là báo cáo phải thuộc đúng source revision và được chuyển đến đúng bước phân tích.

### 5.1. Pipeline một job

Một pipeline đơn giản có thể thực hiện tuần tự:

```yaml
steps:
  - checkout_source
  - setup_runtime
  - install_dependencies
  - build_project
  - run_tests_with_coverage
  - verify_coverage_report_exists
  - run_code_quality_scanner
  - publish_analysis_result
```

Đây là pseudocode mô tả luồng, không phải cấu hình cụ thể của GitHub Actions, GitLab CI, Jenkins hoặc nền tảng khác. Khi triển khai, hãy dùng cú pháp và action/plugin được nền tảng hỗ trợ.

### 5.2. Pipeline nhiều job hoặc nhiều shard

Với dự án lớn, test có thể chạy song song trên nhiều job hoặc shard. Mỗi job tạo một phần execution data. Nếu muốn có coverage tổng thể, nhóm cần:

1. Gắn metadata để biết mỗi báo cáo thuộc cùng commit và cấu hình test nào.
2. Lưu từng file dữ liệu/báo cáo như artifact.
3. Thu thập artifact về bước tổng hợp.
4. Merge execution data theo hướng dẫn của công cụ coverage.
5. Tạo một báo cáo tổng hợp duy nhất hoặc cấu hình analyzer nhận nhiều báo cáo theo khả năng hỗ trợ.
6. Chạy scanner sau khi báo cáo tổng hợp đã sẵn sàng.

Không nên cộng trực tiếp các tỷ lệ phần trăm từ từng shard. Một shard có thể chạy ít test hoặc ít dòng hơn shard khác; tổng coverage cần được tính từ dữ liệu phần tử đã cover và tổng phần tử trong phạm vi hợp nhất. Cũng cần tránh merge nhiều báo cáo thuộc các commit khác nhau.

### 5.3. Đường dẫn báo cáo và cấu hình scanner

Scanner thường có thuộc tính để chỉ định đường dẫn coverage report. Tên thuộc tính phụ thuộc công cụ và ngôn ngữ. Cấu hình khái niệm:

```yaml
analysis:
  source_paths:
    - src/main
  test_paths:
    - src/test
  coverage_reports:
    - coverage/coverage.xml
```

Đây chỉ là cấu trúc minh họa, không phải cú pháp scanner cụ thể. Hãy dùng đúng property và định dạng được analyzer hỗ trợ. Kiểm tra log để xác nhận scanner tìm thấy và nhập report; việc chỉ cấu hình đường dẫn không bảo đảm báo cáo đã được đọc.

### 5.4. Giữ nhất quán revision và source mapping

Coverage report thường tham chiếu đến tên file hoặc đường dẫn source. Nếu test chạy ở một thư mục, report được tạo trong container khác, còn scanner chạy từ workspace khác, đường dẫn có thể không khớp. Điều này thường xảy ra khi:

- Job test và job scanner dùng workspace hoặc container khác nhau.
- Source được checkout vào thư mục con khác nhau.
- Build sinh mã hoặc biên dịch vào thư mục riêng.
- Đường dẫn tuyệt đối trong report không tồn tại ở runner của scanner.
- Report được tạo từ commit trước nhưng scanner phân tích commit mới.

Hãy bảo đảm source và report được chuyển giao cùng revision, dùng đường dẫn tương thích hoặc cấu hình source mapping theo hướng dẫn công cụ. Nếu cần artifact giữa các job, kiểm tra cả report lẫn source revision mà artifact đại diện.

## 6. Bảo đảm chất lượng của bằng chứng coverage

Một báo cáo có thể tồn tại nhưng vẫn không đáng tin cậy nếu thiếu test, sai phạm vi hoặc gắn với revision khác. Trước khi dùng số liệu làm điều kiện quality gate, nhóm cần kiểm tra chất lượng của bằng chứng.

### 6.1. Tính đầy đủ

Tập test cần bao phủ các mô-đun nằm trong phạm vi. Nếu một job test bị bỏ qua hoặc một shard không tải artifact, report tổng hợp sẽ thiếu dữ liệu. Kiểm tra:

- Tất cả job test bắt buộc đã hoàn thành.
- Không có test suite quan trọng bị skip ngoài dự kiến.
- Tất cả artifact cần thiết đã được tải về và hợp nhất.
- Báo cáo có số lượng source file và phần tử hợp lý.
- Không có cảnh báo parser hoặc file report bị bỏ qua.

### 6.2. Tính đúng đắn và khả năng ánh xạ

Report phải tương ứng với source được phân tích. Kiểm tra tên file, đường dẫn, module, phiên bản mã và định dạng. Nếu scanner báo không tìm thấy report hoặc không ánh xạ được file, cần xử lý nguyên nhân trước khi diễn giải phần trăm coverage.

### 6.3. Tính mới và khả năng truy vết

Mỗi report nên gắn với commit SHA, branch, build ID hoặc thông tin tương đương. Điều này giúp xác nhận dữ liệu thuộc lần chạy hiện tại. Không dùng report còn sót từ workspace/cache của lần build trước.

Trong CI, workspace sạch hoặc bước xóa đầu ra cũ có thể giúp tránh đọc nhầm file. Nếu dùng cache, không cache file coverage như dữ liệu đầu vào cho commit mới trừ khi quy trình có lý do rõ ràng và bảo đảm tính tương ứng.

### 6.4. Tính ổn định và khả năng lặp lại

Test chập chờn, phụ thuộc thời gian, mạng, dữ liệu dùng chung hoặc thứ tự thực thi có thể tạo execution data khác nhau giữa các lần chạy. Cần cô lập dữ liệu, kiểm soát dependency ngoài và tránh để test bị skip ngẫu nhiên. Khi so sánh coverage, hãy dùng cùng cấu hình test và môi trường đủ tương đồng.

### 6.5. Xử lý generated code và test helper

Generated code, test fixture, mock hoặc helper có thể ảnh hưởng đến mẫu số và số liệu coverage. Nhóm cần xác định phần nào thuộc mã sản phẩm, phần nào thuộc test và cách analyzer xử lý từng loại. Nếu loại trừ, hãy ghi lý do và dùng quy tắc nhất quán. Đừng loại trừ mã chỉ để tăng phần trăm coverage.

## 7. Diễn giải coverage đúng cách

Coverage là một tín hiệu về độ rộng thực thi của test. Nó không đo trực tiếp chất lượng assertion, tính đúng đắn của thiết kế, mức độ an toàn hay khả năng xử lý mọi tình huống.

### 7.1. Coverage cao không đồng nghĩa test tốt

Một test có thể gọi hàm và chạy qua tất cả dòng mã nhưng không kiểm tra kết quả. Ví dụ:

```javascript
test("calculates discount", () => {
  calculateDiscount({ isActive: true, totalSpent: 1500 });
});
```

Test trên có thể làm tăng coverage, nhưng không xác nhận kết quả trả về đúng. Một test hữu ích cần có assertion:

```javascript
test("applies discount to eligible customer", () => {
  const result = calculateDiscount({ isActive: true, totalSpent: 1500 });
  expect(result).toBe(true);
});
```

Ngay cả assertion cũng cần kiểm tra đúng điều kiện nghiệp vụ. Test chỉ xác nhận một giá trị dễ đoán có thể bỏ qua trường hợp biên hoặc lỗi trong logic.

### 7.2. Coverage thấp là tín hiệu để điều tra

Coverage thấp có thể cho thấy thiếu test, nhưng cũng có thể xuất phát từ cấu hình sai, report không được nhập, mã không nằm trong test suite, hoặc loại tệp được tính vào mẫu số chưa phù hợp. Trước khi yêu cầu viết thêm test, hãy xác minh báo cáo được tạo đúng và phạm vi đo đúng.

### 7.3. Tập trung vào mã mới và vùng rủi ro

Với repository lâu năm, nhóm có thể đặt mục tiêu coverage cho mã mới để ngăn chất lượng giảm thêm, đồng thời cải thiện mã cũ theo kế hoạch. Điều kiện trên mã mới cần dùng baseline đúng và được tính từ cùng revision với PR.

Không nên chỉ chạy theo một ngưỡng phần trăm toàn cục. Nên xem xét độ quan trọng của module, độ phức tạp, mức độ thay đổi, rủi ro lỗi và các trường hợp biên. Một hàm tính tiền hoặc kiểm tra quyền có thể cần test sâu hơn một hàm chuyển đổi hiển thị đơn giản, dù coverage tổng thể của hai vùng giống nhau.

### 7.4. Kết hợp với các bằng chứng khác

Coverage nên được đọc cùng:

- Test report và assertion để biết test có pass và kiểm tra kỳ vọng hay không.
- Code review để đánh giá thiết kế, khả năng đọc và các trường hợp chưa được mô hình hóa.
- Static analysis issues để phát hiện lỗi tiềm ẩn hoặc vi phạm rule.
- Duplication và complexity để nhận diện vùng khó bảo trì hoặc khó kiểm thử.
- Kiểm thử tích hợp/E2E để đánh giá tương tác giữa các thành phần.
- Dữ liệu lỗi production hoặc sự cố trước đây để xác định vùng rủi ro cần bổ sung test.

Các bằng chứng bổ sung giúp giải thích ý nghĩa coverage và quyết định nơi cần cải tiến.

## 8. Dùng coverage trong quality gate

Quality gate có thể chứa điều kiện về coverage tổng thể hoặc coverage trên mã mới. Cấu hình cần phù hợp với baseline, loại coverage và quy tắc loại trừ của dự án.

### 8.1. Coverage tổng thể và coverage mã mới

Coverage tổng thể phản ánh phạm vi mã được đo trong toàn project. Coverage mã mới tập trung vào phần được thêm hoặc thay đổi theo định nghĩa baseline của công cụ. Hai chỉ số có thể khác nhau đáng kể.

Ví dụ, một dự án có coverage tổng thể 62% nhưng phần mã mới của PR đạt 90%. Điều này có thể cho thấy nhóm đang cải thiện dần mã mới trong khi vẫn còn nợ test ở phần cũ. Ngược lại, coverage tổng thể 95% không bảo đảm một PR mới có test tốt nếu phần thay đổi chưa được kiểm tra.

### 8.2. Đặt ngưỡng có cơ sở

Ngưỡng coverage nên được đặt dựa trên số liệu nền, mức độ rủi ro và khả năng cải thiện thực tế. Có thể bắt đầu bằng việc đo hiện trạng, đặt mục tiêu cho mã mới, theo dõi các module quan trọng và tăng dần yêu cầu khi test suite ổn định.

Ngưỡng quá cao nhưng không đi kèm chất lượng assertion có thể khuyến khích viết test chỉ để chạy qua dòng mã. Ngưỡng quá thấp lại không tạo đủ động lực cải thiện. Nhóm nên xem cả coverage, branch coverage ở vùng quan trọng và chất lượng test trong review.

### 8.3. Khi thiếu report

Thiếu coverage report là vấn đề về bằng chứng hoặc pipeline, khác với coverage thấp. Tùy chính sách, nhóm có thể cấu hình CI fail khi report bắt buộc bị thiếu, hoặc báo trạng thái không xác định để người phụ trách điều tra. Không nên tự động chuyển thiếu dữ liệu thành coverage 0% mà không làm rõ nguyên nhân, cũng không nên âm thầm bỏ qua report bị thiếu.

## 9. Lỗi thường gặp và cách khắc phục

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có coverage report | Test chưa chạy với instrumentation hoặc reporter chưa được bật | Kiểm tra lệnh test, cấu hình plugin và log tạo report |
| Report tồn tại nhưng scanner không đọc | Sai property, đường dẫn tương đối hoặc định dạng không hỗ trợ | Kiểm tra log scanner và đường dẫn từ project base directory |
| Coverage bằng 0 hoặc giảm bất thường | Sai source mapping, report rỗng hoặc report của revision khác | Đối chiếu file nguồn, timestamp, commit SHA và số phần tử trong report |
| Coverage thiếu một số module | Job/shard không chạy hoặc artifact chưa được hợp nhất | Kiểm tra matrix job, artifact upload/download và bước merge |
| Tổng coverage không bằng trung bình các module | Công cụ tính theo tổng phần tử đã cover/tổng phần tử | Xem số tử số, mẫu số thay vì lấy trung bình phần trăm |
| Branch coverage thấp dù line coverage cao | Các nhánh điều kiện chưa được kiểm tra | Xem chi tiết branch và bổ sung test cho từng hướng |
| Coverage dao động giữa các lần chạy | Flaky test, dữ liệu test thay đổi hoặc cấu hình khác nhau | Chạy lại có kiểm soát và so sánh test/configuration |
| Coverage cao nhưng lỗi vẫn lọt | Test thiếu assertion hoặc thiếu trường hợp biên | Review kỳ vọng test và bổ sung kiểm thử theo rủi ro |
| Coverage tăng bất thường sau khi đổi cấu hình | Mẫu số hoặc exclusions thay đổi | So sánh source scope, exclusions và phiên bản công cụ |

Khi xử lý lỗi, nên kiểm tra theo thứ tự: test có chạy không, execution data có được tạo không, report có hợp lệ không, scanner có nhập được không, source mapping có khớp không và server có lưu đúng revision không. Trình tự này giúp phân biệt lỗi thu thập bằng chứng với vấn đề chất lượng thực sự.

## 10. Quy trình thực hành cho một PR

Giả sử PR thay đổi điều kiện áp dụng giảm giá. Nhóm có thể thực hiện:

1. Xác định source và test tương ứng với logic giảm giá.
2. Viết test cho khách hàng đủ điều kiện, không đủ điều kiện và các giá trị biên của ngưỡng.
3. Chạy test với công cụ coverage phù hợp.
4. Kiểm tra test report và coverage report được tạo đúng định dạng.
5. Xem line/branch chưa được cover và bổ sung test nếu đó là nhánh nghiệp vụ cần xác minh.
6. Trong CI, gắn report với đúng commit và chuyển report sang bước scanner.
7. Kiểm tra log xác nhận scanner đã đọc coverage report.
8. Đọc coverage của mã mới và các điều kiện quality gate trên PR.
9. Nếu gate fail, xác định thiếu test, sai cấu hình report hay baseline không đúng trước khi sửa.
10. Sau khi có commit mới, xác nhận CI chạy lại và kết quả mới gắn với revision mới nhất.

## 11. Checklist kiểm soát execution data và coverage

- [ ] Đã chọn loại coverage phù hợp với mục tiêu kiểm thử.
- [ ] Công cụ coverage tương thích với ngôn ngữ, runtime và test runner.
- [ ] Instrumentation/reporter được kích hoạt trong lệnh CI.
- [ ] Các test suite bắt buộc đã chạy và trạng thái được lưu trong test report.
- [ ] Execution data và coverage report được tạo mới cho đúng revision.
- [ ] Report có định dạng được scanner hỗ trợ.
- [ ] Đường dẫn report và source mapping đúng trong môi trường scanner.
- [ ] Báo cáo từ các job/shard được hợp nhất theo công cụ, không cộng trung bình phần trăm.
- [ ] Generated code, test helper và vendor được phân loại nhất quán.
- [ ] Log scanner xác nhận đã tìm thấy và nhập report.
- [ ] Coverage tổng thể và coverage mã mới được phân biệt rõ.
- [ ] Quality gate có cách xử lý minh bạch khi report thiếu hoặc không hợp lệ.
- [ ] Test có assertion hữu ích và bao phủ trường hợp biên theo rủi ro.
- [ ] Coverage được đọc cùng test report, review và các chỉ số chất lượng khác.

## 12. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Execution data | Dữ liệu ghi nhận các phần chương trình đã được thực thi |
| Instrumentation | Kỹ thuật gắn cơ chế ghi nhận vào quá trình chạy mã |
| Coverage | Mức độ mã hoặc phần tử có thể đo đã được thực thi |
| Line coverage | Tỷ lệ dòng có thể thực thi đã được chạy |
| Statement coverage | Tỷ lệ câu lệnh đã được chạy |
| Branch coverage | Tỷ lệ nhánh điều khiển đã được đi qua |
| Function coverage | Tỷ lệ hàm/phương thức đã được gọi |
| Condition coverage | Mức các điều kiện con được đánh giá theo tiêu chí của công cụ |
| Coverage report | Báo cáo được tạo từ execution data |
| Test report | Báo cáo trạng thái và kết quả các test case |
| Source mapping | Cách ánh xạ dữ liệu report về đúng tệp mã nguồn |
| New code coverage | Coverage tính cho phần mã mới theo baseline đã cấu hình |

Dữ liệu thực thi cho biết mã đã đi qua những đường nào; coverage report chuyển dữ liệu đó thành số liệu và vị trí có thể kiểm tra. Khi test có assertion tốt, report gắn đúng revision, scanner nhập đúng dữ liệu và nhóm hiểu giới hạn của từng loại coverage, chỉ số này trở thành bằng chứng hữu ích để theo dõi chất lượng mã mới và cải tiến test suite. Coverage cần được dùng cùng các bằng chứng khác để quality gate phản ánh rủi ro thực tế thay vì chỉ chạy theo một tỷ lệ phần trăm.
