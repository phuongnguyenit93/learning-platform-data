# Lưu báo cáo kiểm thử, coverage và artifact phát hành

> **Trọng tâm bài học:** thiết kế và đọc bộ hồ sơ pytest, coverage và ứng viên phân phối sao cho truy được đúng bản mã, run và lần thử tạo ra từng tệp. **Nguyên tắc cốt lõi:** chỉ kết luận trong phạm vi bằng chứng còn hạn, nhất quán và được phép xem; lưu được artifact không đồng nghĩa kiểm thử đạt hoặc gói đã được phê duyệt phát hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết quả pytest, dữ liệu coverage, báo cáo coverage và gói phân phối.
- Đọc báo cáo để tách lỗi kiểm thử, thiếu bằng chứng và không đạt ngưỡng coverage.
- Gắn mỗi tệp với đúng mã nguồn, lượt chạy, lần thử lại và môi trường tạo nó.
- Chọn nội dung được giữ, người được xem và thời điểm hết hạn.
- Giải thích vì sao có artifact không đồng nghĩa với đã phê duyệt phát hành.

## Bối cảnh và phạm vi

Một lượt kiểm tra báo thành công chưa đủ để người bảo trì trả lời: đã kiểm tra mã nào, còn bỏ sót phần nào, tệp đóng gói nào thuộc lượt đó và bằng chứng còn tồn tại đến bao giờ? Bài này hướng dẫn thiết kế một bộ hồ sơ nhỏ, đọc được và có thời hạn cho ứng dụng Python.

**Tình huống học tập:** nhóm sở hữu ứng dụng giả định `ghi_chu_cli`, một CLI đọc tệp ghi chú mẫu rồi in bản tổng hợp ra màn hình. Chương trình không gọi mạng, không dùng tài khoản hay dữ liệu thật. Tất cả tên lượt chạy, bản sửa đổi, kết quả, kích thước và thời gian dưới đây đều là dữ liệu tổng hợp để đọc ngoại tuyến, không phải bằng chứng một hệ thống đã chạy thành công.

Bài học không yêu cầu cài công cụ, chạy kiểm thử, chạy CI, tạo bản build, tải lên, tải xuống hay triển khai. Không có workflow có thể kích hoạt, lệnh phát hành, thông tin đăng nhập hoặc địa chỉ dịch vụ ứng dụng. Các tùy chọn công cụ chỉ dùng để hiểu ý nghĩa một hồ sơ mẫu.

Tài liệu tham chiếu cho cú pháp là pytest 8.3.x, pytest-cov 7.1.0 và coverage.py 7.15.1. Đây là phạm vi tài liệu đã đối chiếu, **không phải** một bộ phiên bản đã được kiểm chứng tương thích hoặc khuyến nghị khóa phụ thuộc cho dự án thực tế. Liên kết `stable` có thể đổi phiên bản; khi áp dụng sau này phải đối chiếu lại tài liệu đúng phiên bản dự án.

## 1. Những thứ cần lưu khác nhau như thế nào?

| Thành phần | Trả lời câu hỏi nào? | Ví dụ trong hồ sơ học tập | Không chứng minh được điều gì? |
| --- | --- | --- | --- |
| Tóm tắt pytest | Có bao nhiêu ca đạt, lỗi hoặc bỏ qua? | `pytest-summary.txt` | Không thay thế chi tiết từng ca |
| JUnit XML | Ca nào có trạng thái gì, thuộc nhóm nào? | `junit.xml` | Không phải phép đo coverage |
| Báo cáo coverage XML/JSON | Phạm vi đo có bao nhiêu dòng được thực thi? | `coverage.xml`, `coverage.json` | Không chứng minh các assertion đủ tốt |
| Báo cáo coverage HTML | Người bảo trì cần xem chỗ nào còn thiếu? | `coverage-html/` | Không tự xác nhận đúng phiên bản mã nguồn |
| Dữ liệu coverage thô | Công cụ cần dữ liệu nào để dựng lại báo cáo? | `.coverage` | Không phải định dạng trao đổi ổn định cho mọi phiên bản |
| Gói phân phối | Tệp nào đang được giữ làm ứng viên phát hành? | wheel, source distribution | Không tự chứng minh đã kiểm tra đúng gói đó |
| Bản kê hồ sơ | Tệp nào thuộc lượt nào, giữ đến đâu? | `evidence-manifest.json` | Không tự trở thành chữ ký hay chứng thực nguồn gốc |

Trong thuật ngữ GitHub Actions, artifact là tệp hoặc tập tệp sinh ra từ một workflow run và được giữ sau khi job kết thúc. Cache nhằm tái sử dụng dữ liệu để tăng tốc, không thay thế kho bằng chứng. Khi xóa workflow run, các artifact đi kèm cũng bị xóa. Những điểm này giải thích vì sao không nên coi cache hoặc đường dẫn tới một run là bản lưu vĩnh viễn. [Nguồn: GitHub, Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts).

Ở đây, “artifact phát hành” có nghĩa là **tệp ứng viên được giữ để xem xét**, chưa phải một bản phát hành công khai. Theo hướng dẫn đóng gói của PyPA, `.whl` là built distribution và `.tar.gz` trong ví dụ đóng gói là source distribution. Chúng phục vụ hai nhu cầu khác nhau; không đổi phần mở rộng để biến loại này thành loại kia. [Nguồn: PyPA, Generating distribution archives](https://packaging.python.org/en/latest/tutorials/packaging-projects/#generating-distribution-archives).

Ví dụ tên tệp giả định:

```text
ghi_chu_cli-0.4.0-py3-none-any.whl
ghi_chu_cli-0.4.0.tar.gz
```

Chỉ từ tên này chưa thể suy ra tệp tồn tại, hợp lệ, đã được thử cài hay thực sự tương thích với mọi nền tảng. Nhãn tương thích cần phản ánh nội dung gói và bằng chứng kiểm tra tương ứng, không phải mong muốn của người đặt tên.

### Thiết kế từ câu hỏi điều tra

Giả sử một người dùng báo CLI hiển thị sai tổng số dòng. Một bộ hồ sơ hữu ích phải giúp người bảo trì xác định:

1. Đây có phải mã đã tạo ra tệp ứng viên đang được xem không?
2. Ca kiểm thử liên quan có chạy hay bị bỏ qua?
3. Coverage đo đúng mã ứng dụng hay chỉ đo mã kiểm thử?
4. Tệp ứng viên có còn trong thời hạn và người xem có quyền hợp lệ không?
5. Điều gì chưa được xác nhận, chẳng hạn kiểm tra trực tiếp gói wheel?

Một kho chứa rất nhiều log nhưng thiếu năm câu trả lời trên vẫn là hồ sơ kém.

## 2. Đọc đúng đầu ra pytest và coverage

### 2.1. Tùy chọn tạo báo cáo, không phải hướng dẫn thực thi

Bảng sau mô tả một cấu hình dự kiến cho ứng dụng thuộc sở hữu nhóm. Không chạy các tùy chọn trong bài thực hành ngoại tuyến này.

| Nhóm | Tùy chọn tham chiếu | Ý nghĩa cần nhận ra trong hồ sơ |
| --- | --- | --- |
| pytest | `--junit-xml=reports/junit.xml` | Chọn tệp kết quả JUnit XML |
| pytest-cov | `--cov=ghi_chu_cli` | Giới hạn nguồn đo vào package ứng dụng |
| pytest-cov | `--cov-report=term-missing` | Có tóm tắt và vị trí dòng chưa được phủ |
| pytest-cov | `--cov-report=xml:reports/coverage.xml` | Chọn báo cáo XML và đích ghi |
| pytest-cov | `--cov-report=json:reports/coverage.json` | Chọn báo cáo JSON và đích ghi |
| pytest-cov | `--cov-report=html:reports/coverage-html` | Chọn thư mục báo cáo HTML |
| pytest-cov | `--cov-fail-under=90` | Yêu cầu tổng coverage không thấp hơn 90% |

pytest hỗ trợ tạo JUnit XML bằng `--junit-xml`. Thời lượng JUnit mặc định tính cả setup, call và teardown; không nên tự hiểu nó chỉ là thời gian phần thân kiểm thử. [Nguồn: pytest 8.3, Creating JUnitXML format files](https://docs.pytest.org/en/8.3.x/how-to/output.html#creating-junitxml-format-files).

pytest-cov cho phép nhiều loại báo cáo từ cùng một lượt đo. Khi đã chỉ định báo cáo, báo cáo terminal mặc định không tự được thêm; nếu cần thì nêu rõ `term` hoặc `term-missing`. [Nguồn: pytest-cov 7.1.0, Reporting](https://pytest-cov.readthedocs.io/en/stable/reporting.html).

`--cov-fail-under` áp dụng ngưỡng tổng; `--cov-branch` bật đo nhánh. `--cov-append` nối vào dữ liệu đang có, vì vậy không dùng tùy tiện khi mục tiêu là quy thuộc một lượt độc lập. Các đường dẫn báo cáo là lựa chọn của dự án, không phải bằng chứng tệp đã được tạo. [Nguồn: pytest-cov 7.1.0, Configuration](https://pytest-cov.readthedocs.io/en/stable/config.html).

### 2.2. Trạng thái kiểm thử và trạng thái lưu hồ sơ

Phân biệt ít nhất ba trục:

- **Kết quả phép kiểm tra:** đạt, lỗi, bị ngắt hoặc không có ca kiểm thử.
- **Tính đầy đủ của hồ sơ:** có đủ tệp, tệp đọc được, đúng nguồn gốc.
- **Quyết định với ứng viên:** được giữ để điều tra, được giữ để xem xét hay chưa đủ bằng chứng.

Trong pytest 8.3, exit code `0` là kết thúc thành công; `1` là có kiểm thử thất bại; `5` là không thu thập được kiểm thử. Mã `0` không có nghĩa mọi ca dự kiến đều được thực thi: vẫn phải xem các ca bỏ qua và phạm vi thu thập. Một tệp XML tồn tại không thay thế thông tin kết thúc tiến trình. [Nguồn: pytest 8.3, Exit codes](https://docs.pytest.org/en/8.3.x/reference/exit-codes.html).

Không được diễn giải một mã thoát của công cụ bằng bảng mã thoát của công cụ khác. Chẳng hạn, `coverage report --fail-under` trong coverage.py 7.15.1 dùng mã `2` khi tổng coverage thấp hơn ngưỡng. Đây không phải kết luận về mã `2` của một lần gọi pytest. Báo cáo coverage dạng bảng có `Stmts`, `Miss` và `Cover` để phân biệt số câu lệnh thực thi được, số chưa được thực thi và tỷ lệ tương ứng. [Nguồn: coverage.py 7.15.1, Coverage summary](https://coverage.readthedocs.io/en/7.15.1/commands/cmd_report.html).

Trong hồ sơ tự thiết kế, giữ các trường `pytest_exit_code`, `coverage_gate`, `report_validation` và `candidate_status` riêng. Không biến lỗi thành đạt chỉ vì đã lưu được báo cáo. Cũng không xóa báo cáo lỗi chỉ vì ứng viên không được xem xét tiếp: báo cáo lỗi thường hữu ích nhất để điều tra.

### 2.3. Coverage cao chưa đủ

Đối với phép đo chỉ theo dòng trong bộ dữ liệu mẫu:

```text
coverage dòng = (số câu lệnh thực thi được - số chưa phủ)
                / số câu lệnh thực thi được × 100%
```

Coverage không đếm số khẳng định có ý nghĩa. Một kiểm thử có thể đi qua một dòng mà không kiểm tra kết quả đúng hay sai. Vì vậy cần biết cả phạm vi đo, các ca bị bỏ qua và mục đích kiểm thử.

Khi bật đo nhánh, coverage.py xét các đường chuyển tiếp có thể đi từ một dòng, không chỉ việc dòng đó từng chạy. Tỷ lệ tổng khi đo nhánh có tính cả các cơ hội thực thi dòng và nhánh; không so trực tiếp với tổng chỉ theo dòng mà bỏ qua khác biệt này. [Nguồn: coverage.py 7.15.1, Branch coverage measurement](https://coverage.readthedocs.io/en/7.15.1/branch.html).

Không đặt tên một trường chung chung là `coverage: 90` nếu người đọc không biết đó là tỷ lệ dòng, tỷ lệ nhánh riêng hay tổng kết hợp. Không cộng tỷ lệ phần trăm giữa các tệp hoặc lấy trung bình không trọng số khi số câu lệnh khác nhau.

## 3. Quy thuộc cùng lượt: báo cáo này nói về tệp nào?

Tên `coverage.xml` là chưa đủ. Hai tệp trùng tên có thể thuộc hai lần thử lại của cùng run, hai môi trường hoặc hai bản sửa đổi khác nhau.

### 3.1. Khóa nhận dạng hồ sơ

Một hồ sơ nên nêu rõ:

| Trường | Mục đích |
| --- | --- |
| `project` | Tách các ứng dụng thuộc quyền quản lý |
| `source_revision` | Xác định chính xác bản mã được kiểm tra |
| `run_id` | Xác định lượt thực hiện |
| `run_attempt` | Phân biệt lần đầu và các lần thử lại |
| `producer_job` | Xác định job tạo bằng chứng |
| `environment` | Phân biệt hệ điều hành, Python và cấu hình cần thiết |
| `measurement_scope` | Mã nào được đo, chế độ dòng hay nhánh |
| `tool_versions` | Giải thích định dạng và hành vi theo phiên bản |
| `created_at`, `expires_at` | Biết thời điểm tạo và hạn lưu theo UTC |
| Danh sách tệp | Đường dẫn tương đối, vai trò, kích thước và thông tin toàn vẹn |

Trong hệ thống thật, `source_revision` nên là định danh đầy đủ do nguồn quản lý mã cung cấp, không chỉ tên nhánh có thể dịch chuyển. Trong bài học, giá trị `rev-demo-018` chỉ là nhãn giả, **không phải commit SHA**. Tương tự, mọi `run-demo-*` là nhãn ngoại tuyến, không dùng để truy cập một run thật.

Nếu kiểm thử và đóng gói ở hai job khác nhau, giữ riêng `producer_job` của từng tệp, đồng thời nối chúng qua cùng bản mã và cùng run đã xác nhận. Không lấy hai báo cáo từ hai lần thử rồi cộng lại để làm cho một ứng viên có vẻ đầy đủ.

### 3.2. Bản kê không phải chứng thực

Một checksum giúp so sánh nội dung tệp với giá trị mong đợi từ nguồn đáng tin. Checksum đi kèm ngay trong một gói chưa được xác minh không tự chứng minh ai tạo gói đó. Nếu kẻ ngoài có thể thay cả tệp lẫn bản kê, phép so sánh giữa chúng chưa xác lập được nguồn gốc.

Trong bài này không có byte của wheel, không có checksum được tính thật và không có chữ ký. Các nhãn như `D-WHEEL-042` bên dưới chỉ giúp tập đối chiếu các dòng dữ liệu tổng hợp. Kết quả đối chiếu nhãn không được ghi thành “đã xác minh toàn vẹn bằng mật mã”.

Quy tắc đọc hồ sơ là: **đúng tên + đúng lượt + đúng bản mã + đúng lần thử + đủ bằng chứng**, rồi mới xem quyết định của người có thẩm quyền. Việc kiểm thử source tree không tự chứng minh wheel đã được thử cài hoặc thử chạy. Cần một bằng chứng riêng gắn với chính tệp phân phối nếu muốn đưa ra kết luận đó; bài này không tạo bằng chứng ấy.

## 4. Sản phẩm mẫu: Bộ hồ sơ tổng hợp để đọc ngoại tuyến

### 4.1. Cấu trúc logic

Đây là cây tên dự kiến, không phải các tệp được cung cấp để giải nén hay thực thi:

```text
run-demo-042/attempt-1/cli-py312/
├── evidence-manifest.json
├── reports/
│   ├── pytest-summary.txt
│   ├── junit.xml
│   ├── coverage.xml
│   ├── coverage.json
│   └── coverage-html/
│       ├── index.html
│       └── các tệp phụ trợ của báo cáo
└── distributions/
    ├── ghi_chu_cli-0.4.0-py3-none-any.whl
    └── ghi_chu_cli-0.4.0.tar.gz
```

Chọn đường dẫn chính xác thay vì giữ toàn bộ workspace. Với báo cáo HTML nhiều tệp, chỉ giữ `index.html` có thể làm mất trang chi tiết hoặc tài nguyên đi kèm. Với dữ liệu thô `.coverage`, chỉ giữ khi có nhu cầu dựng lại báo cáo được phê duyệt, kèm phiên bản công cụ và bản mã; đừng gom nó tự động vào mọi hồ sơ.

### 4.2. JUnit XML mẫu đã làm sạch

Đoạn XML dưới đây được viết cho bài học, rút gọn metadata và không chứa đầu ra chuẩn hoặc trace của dữ liệu thật:

```xml
<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="5" failures="0" errors="0"
             skipped="1" time="0.030">
    <testcase classname="tests.test_cli" name="test_help" time="0.004" />
    <testcase classname="tests.test_cli" name="test_summary" time="0.008" />
    <testcase classname="tests.test_cli" name="test_empty" time="0.005" />
    <testcase classname="tests.test_cli" name="test_invalid_input" time="0.006" />
    <testcase classname="tests.test_cli" name="test_optional_color" time="0.007">
      <skipped type="pytest.skip" message="Tính năng tùy chọn ngoài phạm vi mẫu" />
    </testcase>
  </testsuite>
</testsuites>
```

Cách đọc:

- Tổng cộng năm testcase, trong đó bốn testcase không có phần tử lỗi hoặc bỏ qua.
- Một testcase bị bỏ qua; không được ghi thành năm ca đã kiểm tra thành công.
- Không có failure hoặc error được ghi trong mẫu.
- Tình huống vẫn cần trường exit code trong bản kê để biết kết thúc tiến trình được ghi nhận thế nào.
- Thời gian `0.030` là số liệu mô phỏng, không dùng làm chuẩn hiệu năng.

Nếu XML bị cắt giữa chừng, có failure nhưng bản tóm tắt nói không lỗi, hoặc thiếu một phần của ma trận môi trường bắt buộc, đánh dấu hồ sơ không nhất quán. Không sửa nội dung kết quả để làm khớp bản tóm tắt; ghi nhận vấn đề trong đánh giá riêng.

### 4.3. Coverage mẫu: tính tổng đúng trọng số

Bảng sau là dữ liệu tổng hợp theo dòng, không đo nhánh:

| Mã ứng dụng | Stmts | Miss | Đã phủ | Tỷ lệ tính từ số đếm |
| --- | ---: | ---: | ---: | ---: |
| `ghi_chu_cli/cli.py` | 30 | 2 | 28 | 93,33% |
| `ghi_chu_cli/formatting.py` | 50 | 6 | 44 | 88,00% |
| Tổng | 80 | 8 | 72 | 90,00% |

Tổng đúng là `72 / 80 × 100 = 90%`, không phải trung bình `93,33%` và `88%`. Với ngưỡng tổng 90%, bộ số đếm này chạm ngưỡng. Nó không có nghĩa mọi tệp đều đạt 90%: `formatting.py` vẫn thấp hơn.

coverage.py có định dạng báo cáo JSON và tùy chọn chọn tệp đầu ra; dữ liệu coverage thô và báo cáo JSON là hai thứ khác nhau. [Nguồn: coverage.py 7.15.1, JSON reporting](https://coverage.readthedocs.io/en/7.15.1/commands/cmd_json.html).

Để không nhầm một bản tóm tắt do nhóm thiết kế với schema JSON chính thức của công cụ, bài này dùng tên và schema riêng:

```json
{
  "schema": "lesson.coverage-summary.v1",
  "synthetic": true,
  "run_id": "run-demo-042",
  "run_attempt": 1,
  "source_revision": "rev-demo-018",
  "measurement": "statement-only",
  "scope": ["ghi_chu_cli/cli.py", "ghi_chu_cli/formatting.py"],
  "statements": 80,
  "missing_statements": 8,
  "covered_statements": 72,
  "percent_from_counts": 90.0,
  "minimum_percent": 90.0,
  "gate": "meets-threshold"
}
```

Đây là bản ghi học tập, không phải nội dung `coverage.json` do coverage.py sinh ra. Trong hồ sơ thật, giữ báo cáo gốc đúng định dạng và ghi rõ phần tóm tắt nào là dữ liệu dẫn xuất. Nếu chỉ còn một con số làm tròn mà không còn số đếm hoặc chế độ đo, không đủ cơ sở quyết định trường hợp sát ngưỡng.

### 4.4. Bản kê hồ sơ đã che thông tin không cần thiết

```json
{
  "schema": "lesson.evidence-manifest.v1",
  "synthetic": true,
  "project": "ghi_chu_cli",
  "source_revision": "rev-demo-018",
  "run_id": "run-demo-042",
  "run_attempt": 1,
  "producer_job": "cli-py312",
  "environment": {"os": "linux-demo", "python": "3.12"},
  "tool_versions": {
    "pytest_docs": "8.3.x",
    "pytest_cov_docs": "7.1.0",
    "coverage_docs": "7.15.1"
  },
  "version_note": "Phiên bản tài liệu, không phải kết quả kiểm kê môi trường thật",
  "created_at": "2026-04-01T10:00:00Z",
  "expires_at": "2026-05-01T10:00:00Z",
  "pytest_exit_code": 0,
  "tests": {"total": 5, "passed": 4, "failed": 0, "errors": 0, "skipped": 1},
  "coverage_gate": "meets-threshold",
  "report_validation": "consistent-in-synthetic-records",
  "package_validation": "not-performed-in-this-exercise",
  "candidate_status": "retain-for-review-not-approved-for-release",
  "files": [
    {"path": "reports/junit.xml", "role": "test-result", "digest_alias": "D-JUNIT-042"},
    {"path": "reports/coverage.xml", "role": "coverage-machine", "digest_alias": "D-COVXML-042"},
    {"path": "reports/coverage.json", "role": "coverage-machine", "digest_alias": "D-COVJSON-042"},
    {"path": "distributions/ghi_chu_cli-0.4.0-py3-none-any.whl", "role": "candidate-wheel", "digest_alias": "D-WHEEL-042"},
    {"path": "distributions/ghi_chu_cli-0.4.0.tar.gz", "role": "candidate-sdist", "digest_alias": "D-SDIST-042"}
  ],
  "redaction": {
    "state": "reviewed-synthetic-only",
    "user_home": "[ĐÃ LOẠI BỎ]",
    "sample_input": "Dữ liệu mẫu không có thông tin cá nhân"
  }
}
```

`files` trong mẫu chỉ kê bằng chứng cốt lõi giữ 30 ngày. HTML và log tóm tắt có thời hạn riêng ở phần sau, không được ngầm hiểu rằng mọi tệp trong cây logic có cùng hạn. Tệp kê và bằng chứng cốt lõi phải được giữ cùng nhau để ngày thứ 20 vẫn giải thích được ứng viên.

Các giá trị `digest_alias` không phải digest thật. Trạng thái `consistent-in-synthetic-records` chỉ nói các bản ghi ví dụ tự khớp, không có nghĩa đã kiểm tra nội dung wheel hoặc xác thực danh tính người tạo.

### 4.5. Hoàn tất đánh giá đầu-cuối và phân tích thiết kế

**Đầu vào:** bản kê ở mục 4.4, JUnit ở mục 4.2 và số đếm coverage ở mục 4.3. Để khép kín tình huống ngoại tuyến, giả định bảng quan sát tổng hợp xác nhận đủ năm mục trong `files` khớp nhãn, vai trò và khóa `ghi_chu_cli / rev-demo-018 / run-demo-042 / attempt-1 / cli-py312`; không có byte gói nào được kiểm tra. Thời điểm đọc giả định là `2026-04-20T10:00:00Z`, người đọc là thành viên nhóm xem xét được chỉ định, và phép kiểm tra dự kiến chỉ gồm môi trường trong bản kê.

**Sản phẩm đầu ra hoàn chỉnh:** bản kê JSON ở trên kết hợp phiếu đánh giá sau. Phiếu là quyết định trên dữ liệu học tập, không phải chứng thư hay kết quả chạy công cụ.

| Hạng mục | Quan sát từ đầu vào | Kết luận ghi vào phiếu |
| --- | --- | --- |
| Quy thuộc | Năm mục cốt lõi cùng khóa và đúng nhãn tổng hợp | Nhất quán trong phạm vi bản ghi, chưa xác minh mật mã |
| Kiểm thử | `pytest_exit_code=0`; 5 ca gồm 4 đạt và 1 bỏ qua tùy chọn | Không ghi thành 5 ca đạt; không có failure/error trong mẫu |
| Coverage | Chỉ đo dòng trong hai tệp, `72/80 = 90%` | Đạt ngưỡng tổng 90%, không suy ra đo nhánh hay đủ assertion |
| Lưu giữ | Bản kê và năm mục cốt lõi hết hạn `2026-05-01T10:00:00Z` | Còn hạn tại thời điểm đọc; HTML hết hạn sớm không thay thế bằng chứng cốt lõi |
| Phạm vi chia sẻ | Bản ghi chỉ chứa dữ liệu tổng hợp đã rà soát | Chỉ nhóm xem xét được chỉ định đọc bộ hồ sơ này |
| Ứng viên | Không có bằng chứng kiểm tra trực tiếp wheel/sdist | `retain-for-review-not-approved-for-release`; chưa phê duyệt phát hành |

Ba lựa chọn thiết kế quan trọng:

1. **Tách kết quả khỏi hành vi lưu:** `pytest_exit_code`, `coverage_gate` và `candidate_status` riêng giúp tránh biến “lưu thành công” thành “kiểm thử đạt”. Khi có failure, vẫn giữ hồ sơ lỗi theo chính sách thay vì làm mất dấu điều tra.
2. **Gắn định danh và thời hạn với bằng chứng:** run cùng attempt, bản mã và môi trường giúp loại tệp cũ; giữ bản kê cùng hạn 30 ngày với gói giúp người đọc ngày thứ 20 vẫn giải thích được quan hệ đó.
3. **Phân biệt báo cáo nguồn và phần dẫn xuất:** JUnit/coverage XML/JSON phục vụ đối chiếu, phiếu chỉ tóm tắt. Nhãn giả, phạm vi đo và tình trạng chưa kiểm tra gói được ghi rõ để không tạo bảo đảm vượt quá dữ liệu.

**Nhánh ngoại lệ:** nếu thay giả định quan sát bằng một dòng nói wheel thuộc `attempt-2`, phiếu phải đổi thành “không đủ bằng chứng cùng lượt cho ứng viên attempt-1”. Không lấy JUnit attempt-1 để bù cho wheel attempt-2, không sửa bản kê hoặc báo cáo nguồn để ép khớp. Ghi vấn đề vào phiếu riêng; chờ bằng chứng đúng khóa từ nguồn được phép trước khi đánh giá lại. Nếu chỉ HTML đã hết hạn còn các mục cốt lõi đủ và còn hạn, giữ kết luận về hồ sơ cốt lõi, đồng thời ghi không còn phần xem HTML chi tiết.

## 5. Giữ cái gì, bao lâu và cho ai?

### 5.1. Tách nhóm lưu giữ theo mục đích

Chính sách minh họa cho nhóm sở hữu CLI:

| Nhóm hồ sơ | Thành phần được chọn | Thời hạn minh họa | Người được xem |
| --- | --- | --- | --- |
| Lượt kiểm tra thông thường | JUnit, coverage XML/JSON, bản kê của chính lượt đó | 14 ngày | Người bảo trì có nhiệm vụ |
| Lượt có lỗi | Bằng chứng lỗi đã làm sạch và bản kê | 14 ngày, xem xét lại nếu điều tra còn mở | Nhóm đang xử lý lỗi |
| Ứng viên được giữ để xem xét | Wheel/sdist, JUnit, coverage XML/JSON, bản kê quy thuộc cùng run | 30 ngày | Nhóm xem xét ứng viên được chỉ định |
| HTML coverage | Toàn bộ phần báo cáo cần để đọc | 7 ngày | Người cần xem chi tiết mã |
| Log tóm tắt | Kết quả tối thiểu đã làm sạch | 7 ngày | Người bảo trì liên quan |

Các số ngày này là quyết định minh họa, không phải yêu cầu của pytest hoặc thời hạn pháp lý. Nếu sau này có một bản phát hành được phê duyệt, nhóm phải có chính sách lưu dài hạn riêng cho gói và bằng chứng cần thiết. Không dựa vào artifact CI ngắn hạn để hứa khả năng truy vết lâu dài.

GitHub cho phép đặt `retention-days` cho từng artifact nhưng giá trị không được vượt giới hạn của repository, tổ chức hoặc enterprise. Vì vậy “muốn giữ 30 ngày” và “đã xác nhận hệ thống cho phép, thực sự giữ 30 ngày” là hai trạng thái khác nhau. Bài này chỉ lập chính sách, không thay đổi cài đặt hay tạo artifact trên GitHub. [Nguồn: GitHub, Configuring a custom artifact retention period](https://docs.github.com/en/actions/tutorials/store-and-share-data#configuring-a-custom-artifact-retention-period).

Khi xem xét thời hạn, luôn ghi cả mốc tạo và mốc hết hạn. Trong mẫu, từ `2026-04-01T10:00:00Z` đến `2026-05-01T10:00:00Z` là 30 ngày. Nếu báo cáo HTML chỉ giữ bảy ngày thì nó hết hạn ngày 8 tháng 4 lúc 10:00 UTC; sự vắng mặt sau mốc này là khác với chưa từng được tạo.

### 5.2. Giảm dung lượng mà không mất câu trả lời

Ưu tiên giữ định dạng máy đọc nhỏ và bằng chứng định danh lâu hơn HTML phục vụ xem nhanh. Tránh giữ các bản sao giống nhau chỉ vì tên khác. Ngược lại, đừng bỏ metadata quy thuộc chỉ để tiết kiệm vài kilobyte.

Bài toán dung lượng giả định, tính theo kích thước đã đóng gói, chưa tính bản sao dự phòng và metadata:

- 60 lượt thông thường mỗi ngày, mỗi bộ báo cáo 2 MiB, giữ 14 ngày: `60 × 2 × 14 = 1.680 MiB`.
- 2 lượt ứng viên mỗi ngày, mỗi lượt có 25 MiB gói và 2 MiB bằng chứng cốt lõi, giữ 30 ngày: `2 × (25 + 2) × 30 = 1.620 MiB`.
- HTML cho cả 62 lượt mỗi ngày, 10 MiB mỗi lượt, giữ 7 ngày: `62 × 10 × 7 = 4.340 MiB`.
- Tổng ổn định xấp xỉ `7.640 MiB`, tức khoảng `7,46 GiB` với `1 GiB = 1.024 MiB`.

Hai lượt ứng viên không nằm trong 60 lượt thông thường, nên không tính trùng phần báo cáo. Con số này là ước tính dung lượng, không phải hóa đơn của nhà cung cấp. Muốn giảm dung lượng, có thể giảm thời hạn HTML trước khi đụng tới bộ bằng chứng cốt lõi. Không tự rút ngắn một thời hạn đã cam kết trong khi điều tra vẫn cần dữ liệu.

### 5.3. Quyền tối thiểu và nội dung được phép giữ

Trong bài tập ngoại tuyến, người học chỉ cần quyền đọc các đoạn bản ghi trong bài. Không cần quyền repository, quyền quản trị CI, quyền xuất bản package hay thông tin đăng nhập.

Nếu thiết kế hồ sơ cho một hệ thống thật sau này:

- Chỉ cho người hoặc vai trò cần điều tra xem nhóm hồ sơ liên quan.
- Tách quyền đọc báo cáo khỏi quyền sửa mã và quyền phê duyệt phát hành.
- Chọn danh sách tệp rõ ràng, không lấy cả thư mục gốc hoặc toàn bộ thư mục người dùng.
- Không giữ môi trường ảo, bộ nhớ đệm, cấu hình tài khoản, tệp chứa bí mật, dữ liệu khách hàng hoặc bản dump môi trường trong gói báo cáo.
- Xem tên testcase tham số hóa, traceback, stdout/stderr, đường dẫn máy cá nhân và HTML chứa mã nguồn là các vị trí cần rà soát.
- Không mở rộng quyền, tìm bản sao ở nơi không được cấp quyền hoặc dùng tài khoản khác để vượt một lỗi truy cập.

Tên artifact và bản kê cũng có thể lộ thông tin. Dùng tên ca tổng quát như `test_invalid_input`, không đưa định danh khách hàng vào tên kiểm thử. Chỉ giữ những thuộc tính môi trường cần để giải thích kết quả, thay vì liệt kê mọi biến môi trường.

Một cách làm sạch bản ghi trình bày:

```text
Loại bỏ: đường dẫn thư mục nhà của người chạy
Giữ lại: ghi_chu_cli/cli.py, tên ca tổng quát, trạng thái kiểm tra
Loại bỏ: nội dung đầu vào cá nhân
Giữ lại: loại lỗi và quy tắc định dạng bị vi phạm trên dữ liệu mẫu
```

Nếu phát hiện một báo cáo thật có dữ liệu nhạy cảm, dừng việc chia sẻ bản đó, ghi nhận tình trạng và chuyển cho người có trách nhiệm theo quy trình được phê duyệt. Không chép nội dung nhạy cảm vào phiếu lỗi. Bản trình bày đã làm sạch phải có nhãn riêng; không sửa kết quả gốc để che một kiểm thử thất bại hoặc giả mạo nguồn gốc.

## 6. Ra quyết định khi hồ sơ thiếu hoặc mâu thuẫn

### 6.1. Trình tự đánh giá

```text
Xác định ứng viên đang được xem
        ↓
Khớp project, bản mã, run, lần thử và nơi tạo từng tệp
        ↓
Kiểm tra có đủ báo cáo bắt buộc, còn hạn và đọc được
        ↓
Đọc trạng thái pytest, số ca, ca bỏ qua và chế độ coverage
        ↓
Ghi kết luận về hồ sơ, tách khỏi kết luận về chất lượng ứng dụng
        ↓
Giữ để điều tra / giữ để xem xét / chờ bằng chứng còn thiếu
```

Không biến nhánh cuối thành hành động phát hành tự động. Bộ hồ sơ có thể nhất quán nhưng chưa bao gồm kiểm tra gói phân phối hoặc một môi trường bắt buộc khác.

Sơ đồ sau bổ sung các nhánh quyết định cho trình tự trên; mọi thao tác là đọc và ghi nhận trên bản ghi mẫu, không truy cập hệ thống CI:

```mermaid
flowchart TD
    A["Chọn ứng viên và khóa hồ sơ"] --> B{"Có quyền đọc hồ sơ?"}
    B -->|Không| C["Ghi thiếu quyền; dừng đánh giá phần đó"]
    B -->|Có| D{"Đủ tệp, đúng khóa và còn hạn?"}
    D -->|Không| E["Ghi thiếu, lệch lượt hoặc hết hạn"]
    D -->|Có| F["Đối chiếu JUnit, exit code và coverage"]
    F --> G{"Nhất quán và đạt tiêu chí kiểm tra?"}
    G -->|Không| H["Giữ bằng chứng lỗi để điều tra"]
    G -->|Có| I["Ghi kết luận hồ sơ và giới hạn kiểm tra gói"]
    E --> J["Chưa đủ bằng chứng cho ứng viên"]
    I --> K["Giữ để xem xét; không tự phê duyệt phát hành"]
```

## Lỗi thường gặp và cách sửa

| Hiện tượng / cách làm sai | Cách hiểu đúng | Nguyên nhân / hệ quả của cách làm sai | Kết luận và cách sửa cụ thể |
| --- | --- | --- | --- |
| JUnit có failure, báo cáo coverage vẫn có | Hai báo cáo trả lời hai câu hỏi khác nhau | Coi có báo cáo là đạt sẽ che lỗi kiểm thử | Giữ bằng chứng để điều tra, không đổi kết quả lỗi; ghi kết quả pytest và coverage ở hai trường riêng |
| Coverage 90% nhưng số ca là 0 | Tỷ lệ có thể không thuộc phép kiểm tra đang xét hoặc phép thu thập không đúng kỳ vọng | Dùng tỷ lệ đơn lẻ có thể nhận nhầm dữ liệu tồn dư | Chưa đủ bằng chứng; đối chiếu nguồn gốc và trạng thái thu thập, ghi rõ số ca bằng 0 thay vì đánh dấu đạt |
| Chỉ có HTML | Thiếu dữ liệu máy đọc mà chính sách đã yêu cầu | Chọn tệp theo nhu cầu xem nhanh làm thiếu đối chiếu tự động | Hồ sơ thiếu thành phần bắt buộc; liệt kê XML/JSON và bản kê còn thiếu, không coi HTML là bản thay thế |
| `junit.xml` thuộc attempt 1, wheel thuộc attempt 2 | Cùng run nhưng khác lần thử | Gộp theo run mà bỏ attempt làm mất liên kết bằng chứng | Không gộp thành một bộ đã kiểm tra; tách hai khóa hồ sơ và để trạng thái thiếu cho bộ chưa đủ |
| Tệp tên đúng nhưng revision khác | Tên không xác lập quan hệ với mã đang xét | Tái dùng tên tệp có thể đưa kết quả mã cũ vào ứng viên mới | Không dùng làm bằng chứng cho ứng viên này; ghi revision quan sát và revision cần đối chiếu trong phiếu |
| Báo cáo gốc có đường dẫn cá nhân | Nội dung chưa sẵn sàng chia sẻ rộng | Traceback hoặc metadata có thể lộ thông tin không cần thiết | Giới hạn chia sẻ, cần bản trình bày đã làm sạch; thay đường dẫn nhà bằng nhãn đã loại bỏ, không sửa trạng thái ca lỗi |
| Artifact đã hết hạn | Không còn bằng chứng cần kiểm tra tại nơi đó | Nhầm thiếu sau hạn với chưa từng tồn tại dẫn đến suy diễn | Ghi hết hạn, không tự suy đoán nội dung cũ; nêu mốc tạo và hết hạn thay vì điền lại báo cáo từ run khác |
| Không được phép xem artifact | Giới hạn quyền đang có hiệu lực | Tìm tài khoản hay bản sao ngoài phạm vi là vượt quyền | Ghi thiếu quyền, nhờ người có trách nhiệm xử lý đúng quy trình; không đổi tài khoản hoặc mở rộng truy cập |
| Wheel tồn tại nhưng không có bằng chứng kiểm tra wheel | Source test và package test chưa được nối | Suy từ kiểm thử mã nguồn sang tệp gói tạo bảo đảm sai | Chỉ giữ làm ứng viên, không tuyên bố gói đã được kiểm chứng; để `package_validation` ở trạng thái chưa thực hiện |

Với lượt bị hủy hoặc dừng giữa chừng, có thể chỉ có báo cáo từng phần. Ghi rõ `incomplete` hoặc “chưa xác nhận”; không điền các tệp thiếu bằng báo cáo còn sót từ run trước. Một quy tắc thiết kế tốt là dành không gian hồ sơ riêng cho mỗi lượt và lần thử, không tái dùng một thư mục kết quả không rõ nguồn gốc.

## Bài thực hành

Chỉ dùng dữ liệu tổng hợp dưới đây. Không mở hệ thống CI, không tìm artifact thật, không chạy mã và không tạo bản phát hành.

### Bài tập A: Chọn đúng bằng chứng

Ứng viên đang xét có khóa:

```text
project = ghi_chu_cli
source_revision = rev-demo-018
run_id = run-demo-042
run_attempt = 1
producer_job = cli-py312
```

Bản kê yêu cầu nhãn `D-JUNIT-042` và `D-WHEEL-042`. Danh sách quan sát giả định:

| Dòng | Tệp | Revision | Run / attempt | Nhãn đối chiếu |
| --- | --- | --- | --- | --- |
| A | `junit.xml` | `rev-demo-018` | `run-demo-042 / 1` | `D-JUNIT-042` |
| B | wheel phiên bản `0.4.0` | `rev-demo-018` | `run-demo-042 / 2` | `D-WHEEL-042-RETRY` |
| C | wheel phiên bản `0.4.0` | `rev-demo-018` | `run-demo-042 / 1` | `D-WHEEL-042` |
| D | `coverage.xml` | `rev-demo-017` | `run-demo-041 / 1` | `D-COVXML-041` |

Giả sử project và producer job ở cả bốn dòng đều như khóa trên, chỉ các cột hiển thị có khác biệt.

Câu hỏi:

1. Dòng nào khớp bản kê cho JUnit và wheel?
2. Có đủ coverage để đánh giá ứng viên không?
3. Có thể kết luận wheel đã được kiểm tra trực tiếp không?
4. Nếu nhãn đối chiếu khớp, đã xác minh mật mã chưa?

### Bài tập B: Coverage và thời hạn

Dùng số đếm trong phần 4 và chính sách trong phần 5:

1. Tổng coverage dòng có chạm ngưỡng 90% không? Tệp nào vẫn dưới 90%?
2. Tại `2026-04-20T10:00:00Z`, bằng chứng cốt lõi của ứng viên tạo ngày 1 tháng 4 có còn trong thời hạn 30 ngày không?
3. HTML giữ bảy ngày có bắt buộc còn ở thời điểm đó không?
4. Vì sao không nên chỉ giữ wheel 30 ngày nhưng giữ bản kê và JUnit bảy ngày?

### Bài tập C: Giữ hồ sơ lỗi và làm sạch bản trình bày

Một ca độc lập của cùng ứng dụng có khóa tổng hợp `rev-demo-021 / run-demo-053 / attempt-2 / cli-py312`. Bản kê và mọi tệp đều khớp khóa, tạo lúc `2026-05-02T09:00:00Z`. JUnit ghi 6 ca: 4 đạt, 1 failure, 0 error, 1 bỏ qua; mã thoát pytest là 1. Coverage chỉ theo dòng đạt 92% trên ngưỡng 90%. Danh sách dự kiến giữ gồm JUnit, coverage XML/JSON, bản kê, HTML và một bản dump môi trường không cần cho điều tra.

Bản trình bày JUnit có hai trường giả: `user_home=[NHÀ NGƯỜI CHẠY MẪU]` và `input_text=[GHI CHÚ MẪU RIÊNG]`; không có dữ liệu cá nhân thật. Nhóm xử lý lỗi có quyền xem bản đã rà soát; chưa cần wheel/sdist. Chính sách ca này giữ bằng chứng lỗi cốt lõi 14 ngày, HTML tối đa 7 ngày và không giữ bản dump môi trường.

Yêu cầu đầu ra: một phiếu ngắn nêu kết quả pytest, coverage, quyết định với ứng viên; danh sách giữ/loại kèm hai mốc hết hạn UTC; cách thay hai trường giả trong bản trình bày mà vẫn bảo toàn số ca, failure và định danh lượt. Không sửa bản ghi nguồn hoặc thực hiện thao tác lưu/xóa nào.

### Bài tập D: Thiết kế lưu giữ dưới giới hạn dung lượng

Một mô hình độc lập, không cộng vào phần 5: mỗi ngày có 8 lượt thông thường, mỗi lượt 2 MiB báo cáo cốt lõi, cần giữ ít nhất 10 ngày; 1 lượt ứng viên có 20 MiB gói và 2 MiB bằng chứng, cần giữ ít nhất 30 ngày. Chín lượt mỗi ngày đều có HTML 8 MiB/lượt, ban đầu đề xuất giữ 3 ngày. Các nhóm không trùng nhau; bỏ qua metadata và bản sao dự phòng. Ngân sách ổn định là 1.000 MiB, được giảm hạn HTML xuống số ngày nguyên dương, không được giảm hai hạn cốt lõi hoặc tách bản kê khỏi gói.

Yêu cầu đầu ra: tính tổng theo đề xuất ban đầu, chọn hạn HTML lớn nhất đáp ứng ngân sách, rồi lập bảng gồm nhóm, thành phần, hạn, người xem. Với một bộ tạo lúc `2026-05-01T09:00:00Z`, ghi thời điểm hết hạn từng nhóm theo phương án chọn. Chỉ lập chính sách trên giấy, không thay cài đặt hay tải lên bất kỳ tệp nào.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài A–D sau khi tự giải</summary>

**Bài A:** A và C khớp các trường đã cho. B thuộc lần thử lại, D thuộc bản mã và run khác. Không có coverage đúng khóa trong danh sách, nên bộ hồ sơ vẫn thiếu. Không có bằng chứng thử trực tiếp wheel. Các nhãn đối chiếu chỉ là ký hiệu trong bài, không phải digest được xác minh.

**Bài B:** `72/80 = 90%`, chạm ngưỡng tổng; `formatting.py` chỉ đạt 88%. Ngày 20 tháng 4 còn trước mốc hết hạn 1 tháng 5, nên bằng chứng cốt lõi vẫn phải còn theo chính sách minh họa. HTML đã qua hạn bảy ngày, không bắt buộc còn. Nếu bản kê và JUnit hết hạn sớm hơn wheel, người bảo trì mất khả năng giải thích wheel thuộc phép kiểm tra nào dù tệp gói vẫn tồn tại.

Đối với cả hai bài, câu trả lời đúng có thể là “chưa đủ bằng chứng”. Đây là kết luận về hồ sơ, không phải lời khẳng định ứng dụng chắc chắn có lỗi hoặc chắc chắn an toàn để phát hành.

**Bài C:** ghi pytest thất bại (`exit=1`, 4 đạt / 1 failure / 0 error / 1 bỏ qua trong 6 ca), coverage đạt ngưỡng riêng và ứng viên không được đánh dấu đạt; giữ hồ sơ để điều tra. Giữ JUnit, XML/JSON coverage và bản kê cùng hạn đến `2026-05-16T09:00:00Z`, HTML đến tối đa `2026-05-09T09:00:00Z`. Loại bản dump môi trường khỏi danh sách dự kiến giữ vì không phục vụ điều tra. Trong bản trình bày riêng, thay giá trị hai trường bằng `[ĐÃ LOẠI BỎ]`, ghi đã làm sạch đường dẫn nhà và đầu vào mẫu. Giữ nguyên khóa run/attempt, tên ca tổng quát, số ca, failure và mã thoát; không đổi bản nguồn để tạo cảm giác thành công. Coverage 92% không phủ nhận failure, còn thời hạn đi cùng bản kê giúp giải thích hồ sơ lỗi về sau.

**Bài D:** phần thông thường là `8 × 2 × 10 = 160 MiB`; ứng viên là `1 × 22 × 30 = 660 MiB`; HTML ban đầu là `9 × 8 × 3 = 216 MiB`. Tổng `1.036 MiB` vượt 1.000 MiB đúng 36 MiB. Phần còn lại cho HTML là `1.000 - 820 = 180 MiB`; mỗi ngày HTML tốn 72 MiB, nên hạn nguyên lớn nhất là 2 ngày. Tổng mới `820 + 144 = 964 MiB`, còn 36 MiB trong mô hình này.

| Nhóm | Thành phần giữ | Hạn chọn | Hết hạn cho bộ tạo ngày 1 tháng 5 | Người xem |
| --- | --- | --- | --- | --- |
| Thông thường | JUnit, coverage XML/JSON và bản kê | 10 ngày | `2026-05-11T09:00:00Z` | Người bảo trì có nhiệm vụ |
| Ứng viên | Gói và toàn bộ bằng chứng cốt lõi cùng bản kê | 30 ngày | `2026-05-31T09:00:00Z` | Nhóm xem xét ứng viên được chỉ định |
| HTML | Toàn bộ tệp cần để đọc báo cáo | 2 ngày | `2026-05-03T09:00:00Z` | Người cần xem chi tiết mã |

Chọn giảm HTML vì đề cho phép, vẫn giữ được liên kết gói–bằng chứng trong 30 ngày. Phương án chỉ chứng minh phù hợp mô hình dung lượng, chưa xác nhận nền tảng cho phép hạn này hoặc đã thực sự lưu các tệp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cache không nên được dùng thay cho bộ bằng chứng kiểm tra của một lượt?
2. `pytest_exit_code=0` có đủ để nói mọi ca dự kiến đã được thực thi không? Cần đọc thêm gì?
3. Vì sao dùng `--cov-append` tùy tiện có thể phá vỡ việc quy thuộc coverage cho một lượt độc lập?
4. Điều gì cần xem lại khi phép đo đổi từ chỉ theo dòng sang có đo nhánh nhưng vẫn báo cùng một tỷ lệ tổng?
5. Chính sách muốn giữ artifact 30 ngày nhưng giới hạn repository chỉ là 14 ngày thì có thể ghi “đã bảo đảm giữ 30 ngày” không?
6. Nếu thiếu quyền xem một artifact, vì sao kết luận “chưa đủ bằng chứng” tốt hơn tìm bản sao bằng tài khoản khác?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Cache nhằm tái sử dụng dữ liệu để tăng tốc, không phải bộ kết quả gắn với ứng viên và hạn lưu bằng chứng. Dựa vào cache có thể làm mất khả năng giải thích chính lượt đang xét.
2. Không. Cần đọc số ca thu thập, ca bỏ qua và phạm vi/môi trường dự kiến vì tiến trình thành công vẫn có thể bỏ qua ca tùy chọn hoặc không bao phủ phần cần đánh giá.
3. Nối dữ liệu đang có có thể đưa coverage của lần trước vào báo cáo mới. Khi chưa xác định nguồn của từng phần, không thể nói tỷ lệ đó chỉ thuộc run và attempt đang xem.
4. Phải xem chế độ đo, số đếm và phạm vi rồi mới so sánh. Tổng có nhánh tính thêm cơ hội thực thi nhánh, nên cùng tỷ lệ không chứng minh độ bao phủ tương đương phép đo chỉ theo dòng.
5. Không. 30 ngày mới là yêu cầu thiết kế; giới hạn 14 ngày khiến yêu cầu chưa được đáp ứng. Ghi rõ chênh lệch và phương án chờ người có thẩm quyền xử lý, không tuyên bố cài đặt hoặc bằng chứng lưu giữ đã tồn tại.
6. Đó là giới hạn bằng chứng hợp lệ trong quyền hiện có, không phải chứng minh ứng dụng lỗi. Dùng tài khoản khác để vượt hạn chế truy cập vi phạm phạm vi quyền; ghi thiếu quyền để xử lý đúng quy trình thay vì tự vượt qua.

</details>

## Checklist trước khi xuất bản

Checklist này nghiệm thu thiết kế hồ sơ trong bài, không phải phê duyệt phát hành ứng dụng.

- [ ] Mỗi tệp có project, revision, run, attempt và job/môi trường phù hợp ứng viên; không dùng riêng tên tệp để ghép.
- [ ] Tách rõ pytest exit code, số ca đạt/lỗi/bỏ qua, coverage gate và trạng thái ứng viên.
- [ ] Tổng ca khớp số ca từng trạng thái trong JUnit; ca bỏ qua không được cộng thành ca đạt.
- [ ] Coverage ghi phạm vi, chế độ đo, số đếm và ngưỡng; tính tổng theo số đếm thay vì trung bình tỷ lệ.
- [ ] XML/JSON bắt buộc, bản kê và gói ứng viên được liệt kê theo vai trò; phần dẫn xuất không giả làm báo cáo gốc.
- [ ] Mỗi nhóm có mốc tạo/hết hạn UTC và bản kê không hết hạn trước bằng chứng mà nó giải thích.
- [ ] Nếu giữ HTML, danh sách gồm cả tài nguyên và trang phụ cần để đọc; hạn HTML được tách khỏi hạn cốt lõi.
- [ ] Nội dung trình bày đã rà soát tên testcase, traceback, stdout/stderr, đường dẫn và đầu vào; không gom dump môi trường hoặc dữ liệu thật.
- [ ] Người xem từng nhóm được chỉ định theo nhu cầu; tình huống thiếu quyền chỉ ghi nhận, không mở rộng hay vượt quyền.
- [ ] Hồ sơ thiếu, bị hủy, lệch attempt hoặc hết hạn được đánh dấu riêng; không bù bằng run khác, không sửa kết quả lỗi.
- [ ] Phiếu nêu rõ nhãn giả không phải digest thật, kiểm thử source không xác nhận wheel và không có phê duyệt phát hành.
- [ ] Sản phẩm học tập chỉ là bản ghi tổng hợp ngoại tuyến; không có CI, kiểm thử, build, truyền tệp hay triển khai được thực hiện.

## 7. Điểm cần nhớ

- Tách báo cáo kiểm thử, báo cáo coverage và tệp phân phối theo vai trò.
- Liên kết bằng chứng bằng định danh đầy đủ của bản mã, run, lần thử và môi trường; đừng dựa riêng vào tên tệp.
- Giữ kết quả lỗi và trạng thái thiếu dữ liệu một cách trung thực.
- Coverage cần số đếm, phạm vi và chế độ đo; một tỷ lệ đơn lẻ dễ gây hiểu nhầm.
- Giữ bằng chứng cốt lõi ít nhất cùng thời gian với ứng viên mà nó giải thích.
- Chỉ giữ nội dung cần thiết, đã rà soát và đúng phạm vi quyền truy cập.
- Artifact có sẵn để xem xét không đồng nghĩa đã được kiểm tra trực tiếp hoặc được phê duyệt phát hành.

Với `ghi_chu_cli`, kết quả của bài học là một thiết kế hồ sơ và quyết định đọc dữ liệu tổng hợp. Không có kiểm thử, CI, bản build, thao tác truyền tệp hay phát hành nào được thực hiện.

## Tài liệu tham khảo

- [pytest 8.3: Creating JUnitXML format files](https://docs.pytest.org/en/8.3.x/how-to/output.html#creating-junitxml-format-files): tra tùy chọn tạo JUnit XML và ý nghĩa thời lượng của báo cáo.
- [pytest-cov: Reporting](https://pytest-cov.readthedocs.io/en/stable/reporting.html): tra các dạng báo cáo, chọn đường dẫn và hành vi báo cáo terminal khi chỉ định đầu ra.
- [coverage.py 7.15.1: Coverage summary](https://coverage.readthedocs.io/en/7.15.1/commands/cmd_report.html): tra số đếm coverage và ngưỡng của lệnh báo cáo; không lẫn mã thoát với pytest.
- [GitHub Actions: Workflow artifacts](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflow-artifacts): phân biệt artifact với cache và tra vòng đời artifact gắn với workflow run.
- [GitHub Actions: Configuring a custom artifact retention period](https://docs.github.com/en/actions/tutorials/store-and-share-data#configuring-a-custom-artifact-retention-period): tra thời hạn giữ từng artifact và giới hạn cấu hình cấp trên.
- [PyPA: Generating distribution archives](https://packaging.python.org/en/latest/tutorials/packaging-projects/#generating-distribution-archives): tra vai trò wheel và source distribution, không suy từ tên gói thành bằng chứng đã kiểm tra gói.
