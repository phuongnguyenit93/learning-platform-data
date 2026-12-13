# Tái hiện thiếu báo cáo để phân biệt với độ bao phủ thấp

Khi Quality Gate báo coverage thấp hoặc không có dữ liệu coverage, hai tình huống rất khác nhau có thể bị nhầm lẫn:

- **Coverage thấp thật:** test đã chạy, coverage report được tạo và nhập thành công, nhưng phần mã thực thi được test bao phủ còn thấp.
- **Thiếu coverage report:** test có thể đã chạy thành công, nhưng report không được tạo, không được chuyển tới bước phân tích, không được đọc hoặc không ánh xạ được với source code.

Nếu coi mọi trường hợp thiếu report là coverage 0%, nhóm có thể sửa mã hoặc viết thêm test trong khi lỗi thực tế nằm ở pipeline. Ngược lại, nếu coi mọi kết quả không có dữ liệu là lỗi import, nhóm có thể bỏ qua coverage thấp thật. Bài thực hành này hướng dẫn tái hiện có kiểm soát hai tình huống để phân biệt chúng bằng bằng chứng.

Trong Continuous Inspection, coverage thường được tạo bởi test runner hoặc coverage collector, sau đó được chuyển tới scanner hoặc nền tảng phân tích. Vì vậy, cần kiểm tra toàn bộ chuỗi từ chạy test, tạo report, lưu artifact, truyền artifact, import report, ánh xạ source tới tính metric và Quality Gate. Một dấu tick xanh ở bước test không tự chứng minh report đã được tạo và nhập đúng.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Mô tả luồng dữ liệu coverage từ test runner tới Quality Gate.
- Phân biệt report missing, empty, invalid, stale và report hợp lệ có coverage thấp.
- Tái hiện lỗi mất report trong môi trường thử nghiệm mà không thay đổi source code.
- Tái hiện coverage thấp thật bằng report hợp lệ trên cùng một mã mẫu.
- Xác minh report thuộc đúng commit, test run và module.
- Khoanh vùng lỗi ở bước generate, store, transfer, import hoặc source mapping.
- Đưa ra trạng thái pipeline phù hợp khi thiếu dữ liệu.
- Khôi phục artifact flow và xác minh kết quả sau sửa.
- Lưu bằng chứng để người khác có thể tái hiện và review.

Mục tiêu không phải đạt một phần trăm coverage cụ thể. Mục tiêu là xác định đúng nguyên nhân của kết quả và bảo đảm hệ thống không đưa ra kết luận Passed hoặc Failed dựa trên dữ liệu thiếu hay sai.

## 2. Mô hình luồng coverage trong CI

Coverage thường đi qua nhiều bước độc lập. Mỗi bước có thể hoàn tất hoặc thất bại riêng.

~~~text
Checkout source at commit SHA
          |
          v
Build / compile
          |
          v
Run tests with coverage instrumentation
          |
          v
Generate coverage report
          |
          v
Verify report path, size and format
          |
          v
Upload / archive report artifact
          |
          v
Download artifact in analysis job
          |
          v
Scanner imports coverage report
          |
          v
Map report entries to source files
          |
          v
Calculate coverage for configured scope
          |
          v
Evaluate Quality Gate and publish result
~~~

Cần phân biệt ít nhất bảy câu hỏi:

1. Test có thực sự được thực thi không?
2. Coverage instrumentation có được bật không?
3. Report có được tạo không?
4. Report có được lưu thành artifact không?
5. Job phân tích có nhận được đúng artifact không?
6. Scanner có đọc được format và ánh xạ report với source không?
7. Metric được tính trên đúng scope và baseline không?

Nếu một bước bị thiếu, kết quả cuối có thể là No Data hoặc Analysis Incomplete. Nếu tất cả bước đều hợp lệ nhưng tỷ lệ thấp, đó mới là bằng chứng coverage thấp trong scope đã đo.

## 3. Phân biệt các trạng thái coverage

Không nên dùng một con số 0 cho tất cả trường hợp.

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| Valid coverage, high | Report hợp lệ và tỷ lệ cao | Report được tạo, import thành công, có mẫu số và tử số |
| Valid coverage, low | Report hợp lệ nhưng tỷ lệ thấp | Có executable/coverable lines, covered lines thấp và import thành công |
| Missing report | Không tìm thấy report tại nơi được cấu hình | File không tồn tại hoặc artifact không được chuyển |
| Empty report | File tồn tại nhưng rỗng hoặc không có record coverage | Kích thước/record count và parser log |
| Invalid report | File không đúng format hoặc không parse được | Parser error, schema/format mismatch |
| Stale report | Report thuộc commit, branch hoặc run khác | Metadata report không khớp SHA/run hiện tại |
| Unmapped report | Report đọc được nhưng không ánh xạ được tới source | Source path mismatch, file count bằng 0 hoặc warning mapping |
| Partial coverage | Chỉ một phần module/test suite có report | Danh sách module/file và trạng thái từng artifact |
| No data | Không có đủ dữ liệu để tính metric | Không có report hợp lệ hoặc metric không áp dụng |

**No Data không đồng nghĩa với 0%.** Coverage 0% chỉ có thể được kết luận khi có dữ liệu hợp lệ cho thấy có mã đủ điều kiện nhưng không có dòng hoặc nhánh nào được cover theo định nghĩa metric. Nếu không có report, hệ thống chưa biết coverage là bao nhiêu.

Một số nền tảng có thể hiển thị 0, Unknown, N/A hoặc điều kiện không được đánh giá khi report thiếu. Cần hiểu đúng hành vi của công cụ và cấu hình Quality Gate; không suy luận chỉ từ màu sắc hoặc nhãn trên dashboard.

## 4. Phân biệt test thành công với coverage report thành công

Test job có thể trả exit code 0 nhưng không tạo report. Một số nguyên nhân:

- Test runner chạy mà coverage agent không được bật.
- Plugin hoặc dependency coverage không được nạp.
- Report generation bị tắt trong cấu hình build.
- Report được tạo ở đường dẫn khác với đường dẫn pipeline mong đợi.
- Test task không chạy do filter hoặc điều kiện.
- Report chỉ được tạo ở một module nhưng pipeline tìm ở thư mục gốc.
- Job upload artifact chỉ chạy khi điều kiện không xảy ra.
- Artifact hết hạn hoặc không được tải ở job tiếp theo.

Vì vậy, cần kiểm tra riêng ba trạng thái:

| Bước | Ví dụ trạng thái | Có thể kết luận gì? |
|---|---|---|
| Tests | Passed | Các test được cấu hình đã chạy và không thất bại |
| Coverage generation | Report found and non-empty | Có artifact coverage được tạo; cần kiểm tra nội dung |
| Coverage import | Imported with mapped files | Scanner đã đọc và ánh xạ được dữ liệu |
| Quality Gate | Passed/Failed | Điều kiện gate được đánh giá trên dữ liệu và scope cụ thể |

Test Passed không tự động kéo theo Coverage Generated. Coverage Generated cũng không tự động kéo theo Coverage Imported.

## 5. Chuẩn bị môi trường tái hiện an toàn

Thực hiện bài này trên repository mẫu, branch thử nghiệm hoặc pipeline không chặn phát hành thật. Không cố ý làm mất report trên nhánh chính hoặc thay đổi gate production để tạo lỗi.

Chọn một module nhỏ có:

- Source code đủ để có các dòng thực thi.
- Một số unit test chạy ổn định.
- Coverage collector hoặc test runner hỗ trợ report.
- Một scanner hoặc bước phân tích có thể nhập report.
- Một pipeline có thể quan sát artifact giữa các job.

Cố định trước khi thử:

- Repository và module.
- Commit SHA.
- Branch và target branch nếu có.
- Test command và test selection.
- Phiên bản runtime, build tool, test runner và coverage tool.
- Đường dẫn report dự kiến.
- Format report mà scanner hỗ trợ.
- Scanner version và cấu hình import.
- New Code Definition và Quality Gate.
- Runner image hoặc môi trường thực thi.

Lưu commit SHA để tất cả lần chạy có thể so sánh. Nếu source, test selection, scanner hoặc scope thay đổi giữa các lần chạy, không thể quy chênh lệch cho riêng việc mất report.

### Ví dụ dữ liệu thí nghiệm

Giả sử module Order có 100 dòng thực thi đủ điều kiện. Với toàn bộ test suite, report tham chiếu cho thấy 82 dòng được cover.

| Thuộc tính | Giá trị cố định |
|---|---|
| Project | order-service |
| Module | order-domain |
| Commit | a1b2c3d |
| Test suite | unit tests |
| Coverable lines | 100 |
| Covered lines trong run tham chiếu | 82 |
| Coverage tham chiếu | 82% |
| Report format | XML, theo cấu hình công cụ |
| Report path dự kiến | build/reports/coverage/coverage.xml |

Đây là dữ liệu minh họa. Trong thực hành thật, lấy giá trị từ report và pipeline của repository.

## 6. Tạo lần chạy tham chiếu có report hợp lệ

Trước khi cố ý tái hiện lỗi, cần chứng minh pipeline có thể tạo và nhập report khi mọi thứ hoạt động đúng.

Thực hiện:

1. Checkout commit đã cố định.
2. Chạy build và test suite đầy đủ.
3. Bật coverage instrumentation.
4. Xác minh test job hoàn tất.
5. Xác minh report tồn tại tại đường dẫn dự kiến.
6. Kiểm tra file không rỗng và có cấu trúc hợp lệ.
7. Upload report thành artifact của đúng run.
8. Tải artifact vào job phân tích.
9. Xác minh file sau khi tải có cùng kích thước hoặc checksum.
10. Cấu hình scanner đọc đúng đường dẫn.
11. Xem log import và xác minh số source file được ánh xạ.
12. Ghi lại coverage, analysis ID và Quality Gate.

### Những bằng chứng cần lưu

- Commit SHA và run ID.
- Test command, test count và test result.
- Coverage tool/version.
- Report path, size, timestamp và checksum nếu có.
- Artifact name và artifact download result.
- Scanner import path và log.
- Số file được ánh xạ.
- Covered lines, coverable lines và coverage percentage.
- Quality Gate result.

### Kiểm tra report trước khi upload

Ví dụ lệnh shell trên runner Linux:

~~~bash
test -s build/reports/coverage/coverage.xml
wc -c build/reports/coverage/coverage.xml
sha256sum build/reports/coverage/coverage.xml
~~~

Ví dụ PowerShell trên runner Windows:

~~~powershell
$report = "build/reports/coverage/coverage.xml"

if (-not (Test-Path -LiteralPath $report)) {
    throw "Coverage report is missing: $report"
}

$item = Get-Item -LiteralPath $report

if ($item.Length -le 0) {
    throw "Coverage report is empty: $report"
}

Get-FileHash -LiteralPath $report -Algorithm SHA256
~~~

Các lệnh chỉ minh họa cách kiểm tra file. Đường dẫn và lệnh phải được thay theo công cụ build/coverage của dự án.

Nếu lần chạy tham chiếu không tạo được report hợp lệ, dừng thí nghiệm và sửa setup trước. Không thể dùng một baseline không rõ chất lượng để kết luận các lần chạy sau.

## 7. Tái hiện tình huống thiếu report

Sau khi có lần chạy tham chiếu thành công, tạo một lần chạy mới trên cùng commit và cùng test command. Chỉ thay đổi một yếu tố: làm cho report không tới được job phân tích.

Có thể chọn một cách trong môi trường thử nghiệm:

- Tạm bỏ bước upload coverage artifact.
- Đổi artifact name ở bước upload nhưng giữ nguyên tên mà job phân tích tìm kiếm.
- Đổi đường dẫn download để scanner không nhận được report.
- Dùng một pipeline fixture có bước artifact transfer bị bỏ qua.
- Tạo điều kiện job khiến coverage upload không chạy trong lần thử.

Không thay đổi source code, test suite, threshold, Quality Profile hoặc scanner version trong lần tái hiện này.

### Ví dụ luồng cố ý thiếu artifact

~~~text
Test job:
  - checkout same commit
  - run same test command
  - generate coverage report
  - intentionally skip artifact upload

Analysis job:
  - checkout same commit
  - attempt to download coverage artifact
  - artifact is not found
  - scanner receives no coverage report
~~~

Trong kịch bản này, report có thể đã được tạo ở test job nhưng không được chuyển tới analysis job. Đây là lỗi transfer, không phải bằng chứng coverage thấp.

Có thể tạo thêm một biến thể khác: giữ bước upload nhưng cố tình cấu hình sai đường dẫn download. Biến thể này giúp phân biệt lỗi upload với lỗi download/path.

### Kết quả mong đợi

- Test vẫn Passed.
- Coverage report có thể tồn tại trong workspace test job.
- Artifact không có ở analysis job.
- Scanner log cho biết report không tìm thấy hoặc không được import.
- Coverage metric phải được đánh dấu No Data/Incomplete hoặc trạng thái tương ứng của nền tảng.
- Pipeline không được báo coverage đạt chỉ vì thiếu dữ liệu.
- Không được kết luận source có coverage 0% chỉ từ việc import thất bại.

Nếu nền tảng tự chuyển missing report thành 0%, ghi nhận đây là hành vi cần kiểm soát và điều chỉnh policy/pipeline để phân biệt rõ dữ liệu thiếu với coverage thật.

## 8. Tái hiện coverage thấp thật bằng report hợp lệ

Bây giờ tạo một lần chạy đối chứng khác trên cùng commit và source code. Lần này report phải được tạo, upload, download và import thành công, nhưng chỉ chạy một tập test được chọn trước có mức bao phủ thấp hơn.

Chỉ làm điều này trong branch hoặc fixture thử nghiệm. Mục tiêu là tạo dữ liệu hợp lệ với mẫu số lớn và số dòng được cover thấp hơn, không phải làm thay đổi coverage của hệ thống thật.

Ví dụ:

- Toàn bộ test suite trong lần tham chiếu cover 82/100 dòng.
- Một test subset có chủ đích chỉ cover 34/100 dòng.
- Coverage tool tạo report hợp lệ cho subset.
- Artifact được upload/download đúng.
- Scanner import thành công và ánh xạ đủ source files.
- Coverage được tính là 34% theo dữ liệu report và scope đó.

Cần xác minh test selection và report semantics của công cụ: một số collector ghi lại các file được thực thi, một số report thể hiện phạm vi module đã instrument. Đừng giả định mọi report từ test subset đều có cùng mẫu số với report full suite; hãy đọc counts thực tế.

### Kết quả mong đợi

- Test subset Passed.
- Report tồn tại, không rỗng và parse được.
- Artifact có đúng run ID và commit.
- Scanner import thành công.
- Có source files được ánh xạ.
- Có coverable lines lớn hơn 0.
- Covered lines thấp hơn lần tham chiếu.
- Coverage Gate có thể Failed nếu threshold cao hơn tỷ lệ thực tế.

Đây là coverage thấp thật trong phạm vi report đã tạo. Nếu chỉ chạy subset, phải ghi rõ đó là test subset và không dùng kết quả như coverage tổng của toàn bộ test suite trừ khi policy định nghĩa như vậy.

## 9. So sánh ba lần chạy

Ba lần chạy chính giúp phân biệt rõ ba trạng thái.

| Thuộc tính | Run A: tham chiếu | Run B: thiếu report | Run C: coverage thấp |
|---|---|---|---|
| Commit | Cùng SHA | Cùng SHA | Cùng SHA |
| Source code | Giống nhau | Giống nhau | Giống nhau |
| Test selection | Full suite | Full suite | Subset có chủ đích |
| Test result | Passed | Passed | Passed |
| Report generation | Thành công | Thành công ở test job | Thành công |
| Artifact transfer | Thành công | Cố ý thiếu | Thành công |
| Scanner import | Thành công | Không có report | Thành công |
| Source mapping | Có file | Không có dữ liệu | Có file |
| Coverage | 82% | No Data | 34% |
| Kết luận | Report hợp lệ | Thiếu report | Coverage thấp thật |

Số liệu 82% và 34% chỉ minh họa. Trong thực tế, lấy covered/coverable counts từ report đã import.

Điểm khác biệt quan trọng:

- Run B không có cơ sở để kết luận coverage là 0%.
- Run C có report hợp lệ và metric thấp, nên có thể đánh giá theo threshold.
- Run A chứng minh pipeline có một đường đi report hợp lệ trên cùng source commit.

## 10. Sơ đồ chẩn đoán theo tầng

Khi dashboard báo coverage thấp hoặc No Data, đi từ đầu chuỗi tới cuối chuỗi.

~~~mermaid
flowchart TD
    A["Coverage thấp hoặc không có dữ liệu"] --> B{"Test có thực sự chạy?"}
    B -->|Không| C["Kiểm tra job condition, test filter và build"]
    B -->|Có| D{"Coverage instrumentation được bật?"}
    D -->|Không| E["Sửa cấu hình coverage collector"]
    D -->|Có| F{"Report được tạo?"}
    F -->|Không| G["Kiểm tra task, output path và log generation"]
    F -->|Có| H{"Report không rỗng và hợp lệ?"}
    H -->|Không| I["Kiểm tra format, nội dung và module output"]
    H -->|Có| J{"Artifact tới analysis job?"}
    J -->|Không| K["Kiểm tra upload/download, name, path và retention"]
    J -->|Có| L{"Scanner import thành công?"}
    L -->|Không| M["Kiểm tra import path, format và scanner log"]
    L -->|Có| N{"Source files được ánh xạ?"}
    N -->|Không| O["Kiểm tra source root, module path và mapping"]
    N -->|Có| P{"Covered/coverable ratio thấp?"}
    P -->|Không| Q["Kiểm tra scope, baseline và metric display"]
    P -->|Có| R["Coverage thấp thật trong scope đã đo"]
~~~

Sơ đồ này giúp tránh nhảy thẳng từ dashboard tới hành động viết thêm test. Nếu report chưa tới scanner, chưa có phép đo coverage để đánh giá.

## 11. Chẩn đoán theo từng tầng

### Tầng 1: Test execution

Kiểm tra:

- Job test có thực sự chạy hay bị skip?
- Có test nào được phát hiện và thực thi?
- Test command có filter theo tag, class hoặc module không?
- Test result có thuộc đúng commit không?
- Có test retry hoặc shard khiến một phần report nằm ở job khác không?
- Test có bị fail trước bước finalize coverage không?

Nếu test không chạy, không thể kết luận coverage thấp theo cách thông thường. Trạng thái cần phản ánh test chưa được thực thi hoặc pipeline chưa đủ điều kiện đánh giá.

### Tầng 2: Coverage instrumentation và report generation

Kiểm tra:

- Agent/plugin coverage có được nạp không?
- Build/test task có bật instrumentation không?
- Có bước finalize/merge report không?
- Report được ghi ở đâu?
- File có kích thước lớn hơn 0 không?
- Report có record/source entry không?
- Có report riêng cho từng module không?
- Report có bị ghi đè bởi job khác không?

File tồn tại chưa chứng minh report hợp lệ. File có thể rỗng, bị cắt giữa chừng hoặc chỉ chứa metadata mà không có coverage record.

### Tầng 3: Artifact storage và transfer

Kiểm tra:

- Upload step có chạy không?
- Artifact name có khớp với tên job phân tích tìm không?
- Glob/pattern có bao gồm report không?
- Artifact có gắn với đúng run ID không?
- Download step có phụ thuộc đúng job không?
- Artifact retention có hết hạn không?
- Multi-module hoặc matrix jobs có tạo nhiều artifact cùng tên không?
- Có artifact nào bị ghi đè hoặc download nhầm không?

Một job có thể tạo report thành công nhưng artifact không được chuyển qua ranh giới giữa các job. Đây là nguyên nhân phổ biến trong pipeline tách test và scan thành hai stage.

### Tầng 4: Scanner import

Kiểm tra:

- Scanner được cấu hình đúng report path chưa?
- Path được tính từ working directory nào?
- Scanner có hỗ trợ format report hiện tại không?
- Log có báo file not found, parse error hoặc ignored report không?
- Có property/import setting bị đổi tên hoặc bỏ khỏi pipeline không?
- Scanner có chạy trước khi artifact được download không?
- Có nhiều report và scanner đọc nhầm report cũ không?

Đừng chỉ kiểm tra exit code của scanner. Một số pipeline có thể hoàn tất nhưng bỏ qua report không tìm thấy, khiến analysis có kết quả nhưng thiếu coverage data. Cần đọc import log và xác minh số file được ánh xạ.

### Tầng 5: Source mapping

Report có thể parse thành công nhưng không ánh xạ tới source code.

Nguyên nhân:

- Report ghi absolute path từ workspace khác.
- Scanner checkout source ở thư mục khác.
- Multi-module path không khớp.
- Source root hoặc package path thay đổi.
- Report thuộc build output cũ.
- Source file bị đổi tên hoặc di chuyển.
- Generated code/exclusion mapping khác nhau.
- Case sensitivity khác giữa runner hệ điều hành.

Dấu hiệu thường thấy là report được đọc nhưng số source file hoặc executable line được nhận diện bằng 0 hoặc thấp bất thường. Cần kiểm tra log mapping và đường dẫn thực tế.

### Tầng 6: Metric scope và Quality Gate

Khi report đã import, kiểm tra:

- Gate đang đánh giá New Code hay Overall?
- Metric là line coverage, branch coverage hay loại khác?
- Baseline/reference branch có đúng không?
- File nào nằm trong mẫu số?
- Exclusion có thay đổi không?
- Metric được tính cho project hay module?
- Threshold và operator có đúng policy không?
- Có report từ mọi module cần thiết không?

Nếu coverage thấp nhưng report hợp lệ và scope đúng, đây là vấn đề chất lượng test trong phạm vi đo. Nếu report chỉ bao gồm một module hoặc test subset, kết luận phải nêu rõ giới hạn đó.

## 12. Phân biệt missing, empty, invalid và stale report

Những trạng thái này cần cách xử lý khác nhau.

| Trạng thái | Kiểm tra | Hành động |
|---|---|---|
| Missing | File không tồn tại ở output hoặc download path | Tìm lỗi generation/upload/download/path |
| Empty | File tồn tại nhưng 0 byte hoặc không có record | Kiểm tra finalize task, output và test instrumentation |
| Invalid | Parser từ chối format hoặc cấu trúc | Dùng format được hỗ trợ, kiểm tra file bị cắt hoặc sai phiên bản |
| Stale | SHA/run/time không khớp | Loại khỏi analysis hiện hành và tạo report đúng commit |
| Unmapped | Parse được nhưng source không khớp | Sửa source root/module path và mapping |
| Partial | Chỉ có report của một số module/shards | Thu thập và hợp nhất đủ report theo cấu hình |
| Valid but low | Import và mapping thành công, ratio thấp | Điều tra test gaps và nhánh chưa cover |

### Không dùng file existence làm điều kiện duy nhất

Điều kiện “file có tồn tại” chỉ là kiểm tra ban đầu. Nên xác minh tối thiểu:

- File không rỗng.
- Format parse được.
- Có coverage records.
- Có source/module tương ứng.
- Report gắn đúng commit và run.
- Scanner xác nhận import.
- Số file/lines được ánh xạ hợp lý.

Nếu report có nội dung nhưng không có executable lines, có thể là module không có mã đủ điều kiện hoặc source mapping sai. Cần xem log và cấu hình trước khi kết luận.

## 13. Kiểm tra artifact trong pipeline nhiều job

Một pipeline phổ biến tách test và analysis thành hai job:

~~~yaml
jobs:
  test:
    steps:
      - checkout
      - build
      - run-tests-with-coverage
      - verify-coverage-report
      - upload-coverage-artifact

  analyze:
    needs: [test]
    steps:
      - checkout-same-commit
      - download-coverage-artifact
      - verify-artifact-metadata
      - run-scanner-with-coverage-import
      - publish-analysis-result
~~~

Đây là pseudoconfiguration, không phải YAML có thể chạy trực tiếp trên mọi CI provider. Tên action và cú pháp phụ thuộc nền tảng.

Điểm cần xác minh:

- Job analyze phụ thuộc vào test job hoàn tất.
- Hai job dùng cùng commit SHA.
- Artifact name chứa hoặc liên kết với run ID.
- Upload path đúng với nơi report được tạo.
- Download path đúng với scanner import path.
- Artifact không bị trộn giữa branch hoặc matrix shard.
- Job publish chỉ chạy sau khi analysis hoàn tất và đủ dữ liệu.
- Nếu report bắt buộc mà bị thiếu, job không được giả vờ gate đã Passed.

### Artifact name và matrix jobs

Nếu test chạy theo nhiều module hoặc shard, có thể cần artifact riêng cho từng phần:

~~~text
coverage-order-domain-run-1842
coverage-order-api-run-1842
coverage-order-worker-run-1842
~~~

Job tổng hợp phải tải đúng artifact của cùng run và đúng commit, sau đó merge report theo hướng dẫn của coverage tool. Không dùng artifact name chung dễ bị ghi đè giữa các shard.

## 14. Kiểm tra report format và import configuration

Coverage tools có thể tạo nhiều định dạng, chẳng hạn XML, LCOV hoặc định dạng riêng. Scanner chỉ nhập được format mà nó hỗ trợ và được cấu hình đúng.

Cần xác minh:

- Report format do tool tạo.
- Phiên bản report schema.
- Scanner hỗ trợ định dạng đó.
- Import property hoặc option có đúng không.
- Đường dẫn tương đối/absolute.
- Working directory tại thời điểm scanner chạy.
- Report có được tạo trước scanner không.
- Có report cũ trong workspace khiến scanner đọc nhầm không.

Không đổi report format hoặc scanner property trong lúc tái hiện lỗi thiếu artifact. Thay nhiều yếu tố cùng lúc làm mất khả năng xác định nguyên nhân.

### Đối chứng import độc lập

Nếu có thể, lấy report đã lưu từ Run A và import lại vào một analysis thử nghiệm với cùng source commit. Nếu import thành công, scanner và report format có thể hoạt động; khi đó cần tập trung vào artifact transfer trong Run B. Nếu import thất bại, kiểm tra compatibility và source mapping.

Đối chứng này không thay thế việc xác minh pipeline thực tế, nhưng giúp tách lỗi dữ liệu khỏi lỗi vận chuyển.

## 15. Kiểm tra coverage ở dự án nhiều module

Trong monorepo hoặc multi-module build, mỗi module có thể tạo report riêng. Thiếu một report có thể khiến:

- Coverage của module đó thành No Data.
- Coverage tổng thể bị thiếu một phần.
- Scanner chỉ hiển thị số liệu từ module còn lại.
- Gate được đánh giá trên scope không đầy đủ.

Cần lập manifest report mong đợi:

| Module | Report expected | Artifact received | Imported | Source files mapped |
|---|---|---|---|---:|
| order-domain | Có | Có | Có | 42 |
| order-api | Có | Có | Có | 18 |
| order-worker | Có | Không | Không | 0 |
| shared-model | Có | Có | Có | 11 |

Trong ví dụ, report của order-worker bị thiếu. Không nên lấy coverage của ba module còn lại và gọi đó là coverage đầy đủ của toàn project.

### Không lấy trung bình phần trăm một cách tùy tiện

Giả sử:

- Module A: 90/100 dòng coverable.
- Module B: 10/100 dòng coverable.

Coverage tổng hợp theo dòng là:

`(90 + 10) / (100 + 100) × 100% = 50%`

Trung bình đơn giản của hai tỷ lệ cũng là 50% vì hai mẫu số bằng nhau. Nhưng nếu module A có 900/1.000 và module B có 10/100:

`(900 + 10) / (1.000 + 100) × 100% ≈ 82,7%`

Trung bình đơn giản của 90% và 10% là 50%, không phản ánh coverage tổng hợp theo dòng. Hãy dùng cách aggregation của công cụ và giữ tử số/mẫu số hoặc dữ liệu gốc để xác minh.

## 16. Quy tắc xử lý Quality Gate khi thiếu report

Một policy rõ ràng cần xác định report coverage có bắt buộc hay không và trạng thái nào được dùng khi report thiếu.

Gợi ý:

| Điều kiện | Hành vi an toàn |
|---|---|
| Report bắt buộc, bị thiếu | Analysis Incomplete/Error; không publish Passed |
| Report có nhưng invalid | Analysis Error; yêu cầu sửa format hoặc generation |
| Report stale/sai commit | Không dùng cho commit hiện hành; tạo lại |
| Report hợp lệ, coverage thấp | Đánh giá threshold và trả Gate Failed nếu không đạt |
| Report hợp lệ, coverage đạt | Đánh giá gate theo policy |
| Coverage không áp dụng cho loại project | Not Applicable theo cấu hình được phê duyệt |
| Report một phần trong multi-module project | Partial/Incomplete cho tới khi đủ scope |

Nếu nền tảng không hỗ trợ trạng thái riêng cho missing report, pipeline cần có bước validation trước khi gate evaluation. Không nên để missing report âm thầm bị hiểu thành điều kiện không áp dụng hoặc Passed.

Cũng không nên mặc định missing report là 0% nếu mục đích là đo chất lượng test. 0% có thể là một kết quả hợp lệ trong một số trường hợp, nhưng chỉ khi report đủ dữ liệu chứng minh không có executable line nào được cover.

## 17. Khắc phục theo nguyên nhân

| Nguyên nhân | Biện pháp khắc phục | Bằng chứng sau sửa |
|---|---|---|
| Coverage instrumentation không bật | Bật agent/plugin và task tương ứng | Log generation và report mới |
| Report output path sai | Đồng bộ output path với artifact upload | File tồn tại ở đúng path |
| Upload step bị bỏ qua | Sửa dependency/condition của job | Artifact xuất hiện ở run |
| Artifact name mismatch | Chuẩn hóa artifact name và run ID | Download đúng artifact |
| Download path sai | Sửa destination và scanner path | Scanner tìm thấy file |
| Artifact hết hạn | Điều chỉnh retention phù hợp chu kỳ CI | Artifact còn trong thời gian analysis |
| Report format không hỗ trợ | Chọn format được scanner hỗ trợ | Import log thành công |
| Source mapping sai | Sửa source root/module mapping | Số file mapped hợp lý |
| Report stale | Tạo report từ đúng commit/run | Metadata khớp SHA/run |
| Một module thiếu report | Thu thập và merge report theo module | Manifest đủ report |
| Scanner chạy trước artifact download | Sửa job dependency/order | Import chạy sau download |
| Coverage thật thấp | Bổ sung test cho behavior/branch quan trọng | Report hợp lệ và coverage cải thiện |

Không sửa source code để xử lý lỗi artifact transfer. Không sửa pipeline để che coverage thấp thật. Hành động phải theo nguyên nhân đã được xác minh.

## 18. Thực hành khôi phục và xác minh sau sửa

Sau khi tìm ra nguyên nhân ở Run B:

1. Khôi phục bước upload/download hoặc sửa đường dẫn.
2. Giữ nguyên source commit và test command.
3. Chạy lại pipeline.
4. Xác minh report được tạo và không rỗng.
5. Kiểm tra artifact gắn đúng run và commit.
6. Xác minh scanner import và source mapping.
7. Ghi covered lines, coverable lines và coverage.
8. Xem Quality Gate trên đúng scope.
9. So sánh với Run A.
10. Xác minh không có kết quả stale từ Run B ghi đè trạng thái mới.

Kết quả mong đợi khi phục hồi đúng:

- Test Passed.
- Report được tạo.
- Artifact được chuyển.
- Scanner import thành công.
- Source files được ánh xạ.
- Coverage gần với Run A nếu test selection và điều kiện tương đương.
- Analysis result gắn đúng commit.
- Quality Gate phản ánh đúng threshold.

Nếu coverage vẫn khác Run A, điều tra test selection, runtime data, parallel shards, source mapping và scope. Không giả định khôi phục artifact flow tự động khôi phục mọi metric.

## 19. Bài thực hành tổng hợp: ba lần chạy trên cùng commit

### Bối cảnh

Bạn được giao điều tra vì dashboard hiển thị coverage không có dữ liệu ở một pull request. Test job báo Passed. Nhóm phát triển nghi ngờ coverage thực sự thấp.

### Nhiệm vụ

**Phần A — Xác lập baseline**

- Chọn một commit cố định.
- Chạy toàn bộ unit test với coverage.
- Lưu report và artifact.
- Xác minh scanner import thành công.
- Ghi coverage và Quality Gate.

**Phần B — Tái hiện thiếu report**

- Giữ nguyên commit và test command.
- Trong pipeline thử nghiệm, bỏ bước upload artifact.
- Chạy analysis job.
- Thu thập log và trạng thái import.
- Ghi rõ vì sao không thể kết luận coverage bằng 0%.

**Phần C — Tái hiện coverage thấp**

- Giữ nguyên commit.
- Chạy một test subset có chủ đích trong fixture.
- Tạo và chuyển report hợp lệ.
- Xác minh scanner import và source mapping.
- Ghi coverage thấp cùng covered/coverable counts.

**Phần D — Khôi phục**

- Khôi phục artifact transfer.
- Chạy lại với full test suite.
- So sánh kết quả với baseline.
- Xác minh commit, report và policy metadata.
- Viết kết luận có bằng chứng và hành động tiếp theo.

### Bảng ghi kết quả

| Trường | Run A | Run B | Run C | Run D |
|---|---|---|---|---|
| Mục đích | Baseline | Missing report | Low coverage | Recovery |
| Commit SHA | | | | |
| Test command | | | | |
| Test status | | | | |
| Report generated | | | | |
| Report size | | | | |
| Artifact uploaded | | | | |
| Artifact downloaded | | | | |
| Scanner import | | | | |
| Source files mapped | | | | |
| Covered/coverable | | | | |
| Coverage | | | | |
| Gate status | | | | |
| Kết luận | | | | |

Không điền số liệu giả định vào báo cáo thực. Mỗi giá trị cần lấy từ log, report hoặc artifact của đúng run.

## 20. Câu hỏi review để xác định kết luận

Khi hoàn tất bài thực hành, reviewer nên hỏi:

1. Run thiếu report có cùng commit và test command với baseline không?
2. Test có thực sự chạy hay chỉ job được đánh dấu Passed?
3. Report được tạo ở đâu và có tồn tại trong test workspace không?
4. Artifact upload/download có thành công không?
5. Scanner có đọc đúng report path và format không?
6. Report có thuộc đúng commit/run không?
7. Có source file nào được ánh xạ không?
8. Nếu report hợp lệ, covered và coverable counts là bao nhiêu?
9. Metric là New Code hay Overall coverage?
10. Gate thất bại do coverage thấp hay analysis incomplete?
11. Hành động sửa đã tác động đúng tầng nguyên nhân chưa?
12. Kết quả sau sửa có thể tái hiện và truy nguyên không?

Một kết luận tốt nên nêu: trạng thái dữ liệu, nguyên nhân đã xác minh, phạm vi bị ảnh hưởng, bằng chứng, hành động sửa và kết quả chạy lại.

## 21. Các lỗi chẩn đoán thường gặp

| Kết luận vội | Vì sao sai | Cách kiểm tra |
|---|---|---|
| Test Passed nên report chắc chắn có | Test và coverage generation là hai bước khác nhau | Kiểm tra file sau test |
| Không thấy coverage nghĩa là 0% | Không có dữ liệu không chứng minh không có dòng được cover | Xem report/import status |
| File report tồn tại nên hợp lệ | File có thể rỗng, sai format hoặc stale | Parse, inspect records và metadata |
| Scanner chạy thành công nên đã import coverage | Scanner có thể bỏ qua report không tìm thấy | Kiểm tra import log và mapped files |
| Coverage giảm nên cần viết thêm test | Có thể do scope, report hoặc source mapping | So sánh commit, mẫu số và report |
| Coverage tăng là cải thiện | Có thể do exclusion hoặc thiếu module trong mẫu số | Kiểm tra scope và file counts |
| Một module có report đại diện toàn project | Các module khác có thể thiếu dữ liệu | Dùng manifest report theo module |
| Retry pipeline sẽ tự sửa | Lỗi path/config hoặc artifact condition có thể lặp lại | Tái hiện và sửa nguyên nhân |
| Gate Passed nghĩa dữ liệu đầy đủ | Missing report có thể bị bỏ qua tùy cấu hình | Kiểm tra completeness và required report policy |
| Sửa source code để xử lý missing report | Sai tầng nguyên nhân | Sửa artifact/report pipeline |

## 22. Checklist hoàn thành bài thực hành

- [ ] Đã chọn môi trường thử nghiệm, không tác động nhánh phát hành thật.
- [ ] Đã cố định repository, module, commit và test selection.
- [ ] Đã ghi scanner, coverage tool, runtime và build versions.
- [ ] Đã tạo Run A có report hợp lệ và import thành công.
- [ ] Đã xác minh report path, size, format và metadata.
- [ ] Đã tái hiện Run B thiếu artifact mà không đổi source/test.
- [ ] Đã chứng minh Test Passed không đồng nghĩa Coverage Report Imported.
- [ ] Đã tái hiện Run C có report hợp lệ nhưng coverage thấp.
- [ ] Đã phân biệt Missing, Empty, Invalid, Stale, Unmapped và Valid but Low.
- [ ] Đã kiểm tra upload/download, artifact name, retention và job dependency.
- [ ] Đã kiểm tra scanner import path, format và source mapping.
- [ ] Đã xác minh New Code/Overall scope và covered/coverable counts.
- [ ] Đã khôi phục artifact flow và chạy lại Run D.
- [ ] Kết quả mới gắn đúng commit và không bị stale run ghi đè.
- [ ] Gate không báo Passed khi report bắt buộc bị thiếu.
- [ ] Có bảng kết quả, log, report và kết luận có thể truy nguyên.

## Kết luận

Để phân biệt thiếu coverage report với coverage thấp thật, phải kiểm tra chuỗi dữ liệu từ test execution tới scanner import và source mapping. Test Passed không chứng minh report tồn tại; file report tồn tại không chứng minh nội dung hợp lệ; scanner chạy xong không chứng minh coverage đã được nhập. Chỉ khi report đúng commit, parse thành công, ánh xạ được source và có covered/coverable counts thì mới có cơ sở kết luận tỷ lệ coverage trong scope đó.

Bài thực hành dùng cùng một commit để tạo ba trạng thái: report hợp lệ làm baseline, cố ý làm mất artifact để tái hiện No Data và report hợp lệ từ test subset để tái hiện coverage thấp. Sau đó khôi phục artifact flow và xác minh kết quả. Cách làm này giúp nhóm sửa đúng tầng nguyên nhân, tránh thay đổi mã không cần thiết và bảo đảm Quality Gate phản ánh dữ liệu kiểm thử đáng tin cậy.

