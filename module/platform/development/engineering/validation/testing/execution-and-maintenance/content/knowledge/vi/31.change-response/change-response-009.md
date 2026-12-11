# Xác minh khám phá test, số lượng và kết quả sau nâng cấp

Sau khi nâng cấp test runner, framework, runtime hoặc plugin, pipeline có thể vẫn hiển thị màu xanh dù một phần test không còn được khám phá hoặc không được thực thi. Một thay đổi cấu hình nhỏ có thể làm thư mục test bị bỏ qua, marker không còn được nhận diện, plugin không được nạp hoặc quy tắc đặt tên test thay đổi. Vì vậy, xác minh sau nâng cấp cần kiểm tra cả danh sách test được phát hiện, số lượng được chọn, số lượng thực thi và kết quả cuối cùng.

Không thể kết luận nâng cấp an toàn chỉ từ việc lệnh test trả mã thoát thành công. Cần so sánh với baseline trước nâng cấp, giải thích mọi thay đổi về test ID và phân loại pass, fail, skip, xfail, deselected cùng lỗi collection. Kết quả phải gắn với commit, cấu hình, phiên bản công cụ và artifact để có thể truy vết.

## 1. Mục tiêu xác minh sau nâng cấp

Quy trình xác minh nhằm trả lời các câu hỏi:

- Test nào được khám phá trước và sau nâng cấp? Có test nào biến mất hoặc xuất hiện ngoài dự kiến?
- Số test được chọn để chạy có thay đổi do marker, filter, tag hoặc cấu hình không?
- Số test thực sự được thực thi có phù hợp với kế hoạch không?
- Pass, fail, skip, xfail, xpass, deselected và collection error thay đổi thế nào?
- Test parameterized có thay đổi số case hoặc định danh node ID không?
- Plugin, hook, fixture, reporter và integration với CI có hoạt động như trước không?
- Có khác biệt do thay đổi runtime, hệ điều hành, dependency hoặc môi trường thay vì do nâng cấp runner không?
- Có đủ bằng chứng để chấp thuận nâng cấp, cần điều tra thêm hay phải rollback?

Phạm vi có thể gồm nâng cấp pytest/JUnit/TestNG, test adapter của IDE, plugin, SDK, runtime Python/Java/Node.js, container image, thư viện test hoặc cấu hình CI. Mỗi thay đổi cần xác định phần nào có khả năng tác động tới discovery và execution.

## 2. Phân biệt discovery, selection và execution

Ba giai đoạn này cần được đo riêng. Một test có thể được khám phá nhưng không được chọn; được chọn nhưng không bắt đầu chạy; hoặc bắt đầu chạy rồi bị skip trong setup.

| Giai đoạn | Ý nghĩa | Ví dụ vấn đề |
|---|---|---|
| Discovery/collection | Runner tìm file, module, class, function và tạo danh sách test case | Đổi pattern khiến một thư mục không còn được tìm thấy |
| Selection | Bộ lọc quyết định test nào thuộc lần chạy hiện tại | Marker, tag, expression hoặc path filter loại test ngoài dự kiến |
| Execution | Runner thực hiện setup, test body, teardown và ghi kết quả | Fixture lỗi, timeout, skip runtime hoặc test thất bại |

Ví dụ, trước nâng cấp có 1.200 test được khám phá, 900 test được chọn và 880 test chạy đến kết quả cuối; sau nâng cấp có 1.050 test được khám phá, 900 được chọn và 880 chạy. Số test được chọn và thực thi giống nhau nhưng 150 test đã biến mất khỏi discovery. Nếu chỉ xem kết quả pass/fail của 880 test, nhóm sẽ không phát hiện sự thiếu hụt này.

Ngược lại, số test được khám phá có thể giữ nguyên nhưng số được chọn giảm do marker expression hoặc workflow filter thay đổi. Vì vậy, báo cáo phải hiển thị cả ba giai đoạn thay vì một con số tổng.

## 3. Chuẩn bị baseline trước nâng cấp

Baseline là dữ liệu tham chiếu được thu thập từ phiên bản đang hoạt động. Nếu có thể, tạo baseline ngay trước khi thay đổi và dùng cùng commit mã nguồn, dữ liệu, cấu hình và môi trường cho phép so sánh công bằng.

Lưu các thông tin sau:

- Commit SHA và nhánh của mã nguồn.
- Phiên bản test runner, framework, plugin và runtime.
- Lockfile hoặc danh sách dependency đã resolve.
- Hệ điều hành, container image digest và kiến trúc runner.
- File cấu hình test, marker/tag, test path và command line đầy đủ.
- Biến môi trường liên quan đã được làm sạch secret.
- Danh sách test ID được khám phá và danh sách test được chọn.
- Báo cáo kết quả, log collection, thời lượng và artifact.
- Số lượng pass, fail, skip, xfail, xpass, deselected và error theo cách runner báo cáo.

Không chỉ lưu tổng số test. Danh sách định danh từng test giúp phát hiện test mất, đổi tên, chuyển module hoặc thay đổi parameterization. Nếu runner tạo ID không ổn định, cần xác định cách chuẩn hóa để so sánh.

Baseline nên được lưu như artifact có phiên bản, ví dụ `test-discovery-baseline.json`, cùng manifest môi trường. Không ghi đè baseline đã được dùng để đánh giá một lần nâng cấp; mỗi lần thay đổi lớn nên tạo baseline mới sau khi được chấp thuận.

## 4. Ghi nhận phiên bản và phạm vi nâng cấp

Trước khi chạy so sánh, xác định chính xác thành phần được nâng cấp. Một PR có thể đồng thời đổi pytest, plugin, Python và image CI; nếu kết quả thay đổi, nhóm sẽ khó biết biến nào gây ra khác biệt.

Khuyến nghị:

1. Ghi phiên bản cũ và mới của từng package liên quan.
2. Xác định thay đổi cấu hình, plugin, hook hoặc API đã bị deprecate.
3. Kiểm tra release notes và migration guide của công cụ được nâng cấp.
4. Giữ commit mã nguồn và dữ liệu giống nhau khi so sánh runner cũ/mới.
5. Nếu có thể, nâng cấp từng nhóm dependency riêng để khoanh vùng tác động.
6. Lưu lệnh chạy và môi trường cho từng bên.

Không dùng tag container có thể thay đổi mà không lưu digest. Nếu dùng package range thay vì lockfile, ghi lại phiên bản thực tế đã được resolve. Một lần chạy “cùng cấu hình” nhưng dependency tự cập nhật có thể không tái lập được.

## 5. Xác minh discovery bằng pytest

Với pytest, có thể dùng chế độ collection để xem danh sách test mà không chạy phần thân test:

```bash
# Khám phá test và in node ID
pytest --collect-only -q

# Khám phá trong thư mục test cụ thể
pytest --collect-only -q tests/

# Khám phá với marker expression như pipeline
pytest --collect-only -q -m "not slow"
```

Lưu output trước và sau nâng cấp. Dùng cùng thư mục, cấu hình, marker expression và biến môi trường. Nếu lệnh collection thất bại, không xem đó là “0 test”; đây là collection error cần điều tra.

Các tùy chọn discovery trong `pytest.ini`, `pyproject.toml` hoặc `tox.ini` có thể ảnh hưởng kết quả, bao gồm:

- `testpaths`: thư mục mặc định để tìm test.
- `python_files`: pattern tên file được xem là test module.
- `python_classes`: pattern tên class được khám phá.
- `python_functions`: pattern tên function/method được khám phá.
- `norecursedirs`: thư mục không đi vào khi tìm test.
- `addopts`: các tùy chọn mặc định được áp dụng cho mỗi lần chạy.
- `markers`: marker đã khai báo và mô tả của chúng.

Ví dụ cấu hình:

```ini
# pytest.ini
[pytest]
testpaths = tests
python_files = test_*.py *_test.py
python_classes = Test*
python_functions = test_*
markers =
    slow: tests requiring longer execution time
    integration: tests requiring external services
```

Sau nâng cấp, kiểm tra xem cấu hình có được runner đọc đúng file không. Nhiều file cấu hình trong repository hoặc thay đổi working directory của CI có thể khiến pytest chọn cấu hình khác với máy cá nhân.

## 6. Kiểm tra plugin, hook và fixture

Plugin có thể thay đổi cách test được khám phá, parametrized, đánh dấu, thực thi song song hoặc báo cáo. Sau nâng cấp cần kiểm tra:

- Plugin có được cài và nạp đúng phiên bản không?
- Có plugin nào bị vô hiệu hóa hoặc tự động nạp khác trước không?
- Hook collection có thay đổi node ID hoặc loại test không?
- Fixture có scope, autouse và dependency giống trước không?
- Marker custom có còn được đăng ký và áp dụng đúng không?
- Plugin parallel runner có phân phối test và báo cáo kết quả đầy đủ không?
- Reporter có còn xuất JUnit XML, coverage và artifact đúng vị trí không?

Với pytest, `pytest --trace-config` giúp kiểm tra plugin và cấu hình được nạp. `pytest --fixtures` có thể hỗ trợ xem fixture khả dụng. Dùng các lệnh này khi collection hoặc fixture behavior thay đổi; không cần đưa toàn bộ output vào báo cáo nếu chỉ một phần liên quan.

Một plugin có thể nạp thành công nhưng hook đã thay đổi hành vi. Vì vậy, kiểm tra phiên bản không thay thế cho việc chạy test mẫu bao phủ fixture, marker, parametrization, retry và reporting.

## 7. Đối chiếu test ID trước và sau

Tổng số test bằng nhau không đảm bảo cùng một tập test. Ví dụ, một test bị mất nhưng một test mới được khám phá khiến tổng số không đổi. Cần so sánh định danh.

Phân loại kết quả so sánh:

- **Unchanged:** test ID xuất hiện ở cả hai baseline.
- **Added:** test ID chỉ có sau nâng cấp.
- **Removed:** test ID có trước nhưng không còn sau nâng cấp.
- **Renamed/moved:** test cũ biến mất và test mới có dấu hiệu là cùng trường hợp nhưng ID khác.
- **Parametrization changed:** số hoặc giá trị parameterized case thay đổi.
- **Collection error:** module hoặc test không thể được nạp.

Với pytest, node ID thường chứa đường dẫn, class/function và parameter ID. Khi test được di chuyển hoặc đổi tên, cần xác nhận đó là thay đổi có chủ đích, không phải mất test. Nếu parameter ID chứa giá trị động, hãy ổn định ID hoặc chuẩn hóa trước khi diff.

Ví dụ một diff:

```text
UNCHANGED:
  tests/test_user.py::test_create_user

ADDED:
  tests/test_user.py::test_create_user_with_locale

REMOVED:
  tests/test_user.py::test_create_user_legacy

REVIEW_REQUIRED:
  tests/test_order.py::test_total[case-17]
  -> tests/test_order.py::test_total[case-18]
```

Không tự động coi Added là tốt hoặc Removed là xấu. Mỗi thay đổi cần được liên kết với commit hoặc lý do cập nhật test; Removed phải có giải thích như đổi tên, hợp nhất, xóa test lỗi thời hoặc thay đổi phạm vi đã được duyệt.

## 8. Hiểu đúng các nhóm kết quả

Các runner có tên gọi và cách tính khác nhau. Báo cáo cần định nghĩa từng nhóm theo công cụ đang dùng.

| Nhóm | Ý nghĩa chung | Điều cần kiểm tra |
|---|---|---|
| Passed | Test hoàn tất và đạt assertion | Có thực sự chạy test body không? |
| Failed | Test thực thi nhưng kết quả không đạt | Có regression thật, flaky failure hay lỗi test? |
| Skipped | Test không thực hiện phần kiểm tra do điều kiện hoặc chỉ thị skip | Skip có lý do và còn phù hợp không? |
| Xfailed/expected failure | Test được đánh dấu dự kiến thất bại và thất bại theo dự kiến | Issue liên quan còn mở và marker có thời hạn không? |
| Xpassed | Test được đánh dấu dự kiến thất bại nhưng hiện đã đạt | Có cần bỏ xfail để test trở thành kiểm tra bắt buộc không? |
| Deselected | Test được khám phá nhưng bị loại khỏi lần chạy do filter/selection | Có đúng theo mục tiêu pipeline không? |
| Collection error | Runner không thể import, parse hoặc thu thập test | Cần xử lý như lỗi cấu hình/test discovery |
| Setup/teardown error | Test không hoàn tất bình thường do fixture hoặc cleanup | Không được tính như pass |
| Cancelled/interrupted | Lần chạy bị dừng bởi timeout, runner hoặc thao tác hủy | Ghi rõ phần test chưa được thực thi |

Không cộng các nhóm theo một công thức chung nếu runner có thể đếm setup failure, skipped-at-setup hoặc retry theo quy ước riêng. Hãy giữ raw report và định nghĩa phép tổng hợp. Đặc biệt, test được khám phá nhưng deselected không phải test đã thực thi; test bị collection error không phải test thất bại thông thường.

## 9. So sánh số lượng theo nhiều tầng

Một báo cáo sau nâng cấp nên hiển thị ít nhất:

1. **Discovered count:** số test case được runner khám phá.
2. **Selected count:** số test được chọn sau marker, tag, path và filter.
3. **Started/executed count:** số test bắt đầu thực thi theo định nghĩa của runner.
4. **Outcome count:** pass, fail, skip, xfail, xpass và error.
5. **Deselected count:** số test được khám phá nhưng không được chọn.
6. **Collection error count:** số lỗi xảy ra trước khi test thực thi.

Ví dụ bảng trước/sau:

| Chỉ số | Trước nâng cấp | Sau nâng cấp | Chênh lệch |
|---|---:|---:|---:|
| Discovered | 1.200 | 1.184 | -16 |
| Selected | 900 | 900 | 0 |
| Started/executed | 898 | 898 | 0 |
| Passed | 872 | 865 | -7 |
| Failed | 4 | 7 | +3 |
| Skipped | 18 | 20 | +2 |
| Xfailed | 6 | 5 | -1 |
| Xpassed | 0 | 1 | +1 |
| Deselected | 300 | 284 | -16 |
| Collection errors | 0 | 0 | 0 |

Các số liệu trên chỉ minh họa. Hai test đã được chọn nhưng không bắt đầu thực thi trong cả hai lần chạy, ví dụ do job bị ngắt sau khi selection hoàn tất; báo cáo thực tế cần có nhóm riêng cho trường hợp này nếu runner hỗ trợ. Cần xác định các nhóm có loại trừ nhau theo báo cáo runner hay không trước khi cộng hoặc so sánh. Trong ví dụ, discovered giảm 16 và deselected cũng giảm 16, trong khi selected không đổi; điều này gợi ý một số test trước đây bị filter có thể đã biến mất khỏi discovery. Cần diff test ID để biết chính xác.

Không chỉ báo cáo tổng số của repository. Phân tách theo suite, module, marker, shard, platform và job giúp xác định thay đổi tập trung ở đâu.

## 10. Phân tích nguyên nhân khi số lượng thay đổi

Khi phát hiện test bị thêm, mất hoặc thay đổi kết quả, kiểm tra theo thứ tự:

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Discovered giảm | `testpaths`, pattern, working directory hoặc thư mục bị bỏ qua | So sánh cấu hình, collection output và đường dẫn CI |
| Một module biến mất | Import error, dependency thiếu hoặc package layout đổi | Xem collection error và thử import module trong cùng image |
| Selected giảm | Marker/tag expression hoặc `addopts` thay đổi | So sánh command line, config và deselected report |
| Test ID thay đổi hàng loạt | Framework đổi node ID, class/function rename hoặc parametrization | So sánh mapping test cũ/mới và release notes |
| Skip tăng | Điều kiện môi trường, platform marker hoặc dependency không có | Kiểm tra skip reason và biến môi trường |
| Xfail giảm/xpass tăng | Marker bị mất hoặc lỗi dự kiến đã được sửa | Kiểm tra issue, marker và kết quả test thực tế |
| Fail tăng | Thay đổi runner/runtime làm lộ bug hoặc thay đổi timing | Tái hiện trên cùng commit với phiên bản cũ/mới |
| Duration tăng mạnh | Plugin, fixture, discovery hoặc parallel behavior thay đổi | Đo từng giai đoạn và so sánh worker/shard |
| JUnit report thiếu test | Reporter hoặc bước upload artifact thay đổi | Kiểm tra file report, job condition và path |

Không sửa test để khớp số lượng baseline một cách máy móc. Baseline là điểm tham chiếu để điều tra, không phải mục tiêu bắt buộc giữ nguyên nếu phạm vi test đã thay đổi có chủ đích.

## 11. Lệnh chạy và lưu báo cáo với pytest

Một quy trình tham khảo có thể thu thập discovery và kết quả execution thành artifact riêng:

```bash
# 1. Lưu danh sách test được khám phá
pytest --collect-only -q > reports/collected-tests.txt

# 2. Chạy test theo đúng filter của pipeline và xuất JUnit XML
pytest -q -ra --junitxml=reports/junit.xml

# 3. Khi cần điều tra cấu hình/plugin trong lúc collection
pytest --trace-config --collect-only -q
```

Thư mục `reports` phải được tạo trước hoặc được pipeline chuẩn bị. Lệnh collection và execution phải dùng cùng config, working directory, environment và marker expression nếu mục tiêu là đối chiếu cùng một tập test. Nếu pipeline có `-m`, `-k`, `--ignore`, `--deselect` hoặc `addopts`, phải đưa các lựa chọn đó vào lần collection tương ứng.

Với test song song bằng pytest-xdist, lưu kết quả tổng hợp và bằng chứng theo worker nếu plugin hoặc cấu hình reporter hỗ trợ. Đừng để nhiều worker ghi đè cùng một file log. Khi so sánh số lượng, dùng report đã hợp nhất và kiểm tra số test theo node ID, không cộng các bản sao report riêng lẻ nếu mỗi file chứa cả summary tổng.

## 12. Ví dụ diff danh sách test bằng Python

Nếu đã có hai file văn bản chứa một node ID mỗi dòng, có thể so sánh tập test bằng một script nhỏ:

```python
from pathlib import Path

before = set(Path("reports/before-tests.txt").read_text().splitlines())
after = set(Path("reports/after-tests.txt").read_text().splitlines())

added = sorted(after - before)
removed = sorted(before - after)
unchanged = sorted(before & after)

print(f"Unchanged: {len(unchanged)}")
print(f"Added: {len(added)}")
print(f"Removed: {len(removed)}")

Path("reports/added-tests.txt").write_text("\n".join(added) + "\n")
Path("reports/removed-tests.txt").write_text("\n".join(removed) + "\n")
```

Script giả định mỗi dòng là một test ID ổn định, không chứa dòng summary hoặc output khác. Trước khi chạy, cần tạo danh sách sạch từ collection output. Nếu node ID chứa ký tự không ổn định hoặc test parameter ID thay đổi, tạo mapping thủ công hoặc chuẩn hóa theo quy tắc đã được review; không tự động ghép các test chỉ vì tên gần giống.

## 13. Xác minh thay đổi parameterization

Test parameterized có thể tạo nhiều test case từ một function. Sau nâng cấp, plugin hoặc cách tạo parameter ID có thể làm thay đổi số case và tên case.

Kiểm tra:

- Số bộ tham số được sinh ra trước và sau.
- Có trường hợp biên nào biến mất do dữ liệu parameter bị lọc không?
- Có ID trùng khiến runner bỏ qua hoặc ghi đè kết quả không?
- ID có phụ thuộc thứ tự dictionary, thời gian hoặc random seed không?
- Các case mới có thực sự đại diện cho yêu cầu mới hay chỉ là duplicate?
- Test data factory có thay đổi số lượng bản ghi hoặc tổ hợp đầu vào không?

Nếu parameterization sinh dữ liệu động từ API hoặc database, hãy cố định snapshot/seed trong phép so sánh. Nếu số case thay đổi có chủ đích, ghi rõ lý do và liên kết tới thay đổi test data hoặc yêu cầu.

## 14. Kiểm tra skip, xfail và deselection

Skip, xfail và deselection đều làm giảm số test có kết quả pass/fail thông thường nhưng ý nghĩa khác nhau.

- **Skip:** test không chạy do điều kiện hoặc chỉ thị. Cần xem reason, điều kiện và môi trường gây skip.
- **Xfail:** test được kỳ vọng thất bại vì một vấn đề đã biết. Cần liên kết issue, owner và thời điểm xem lại.
- **Xpass:** test dự kiến thất bại nhưng lại đạt; có thể bug đã được sửa hoặc marker không còn phù hợp.
- **Deselected:** test được tìm thấy nhưng không được chọn theo filter; cần kiểm tra đây có phải chủ đích.

Với pytest, `-ra` hiển thị thêm summary của skip/xfail và các kết quả đáng chú ý. Có thể dùng strict xfail theo chính sách dự án để xpass bất ngờ làm test suite thất bại, giúp phát hiện marker cũ. Không bật strict mode hàng loạt mà chưa rà soát marker hiện có và thống nhất cách xử lý.

Mỗi skip/xfail dài hạn nên có lý do dễ hiểu và tham chiếu issue. Một test bị skip vì dependency không sẵn sàng trên CI có thể chỉ ra lỗi pipeline chứ không phải lý do để duy trì skip vĩnh viễn.

## 15. Kiểm tra kết quả trên các nền tảng và cấu hình CI

Một lần nâng cấp có thể ảnh hưởng khác nhau theo hệ điều hành, runtime hoặc runner. Nếu repository hỗ trợ nhiều platform, xác minh ma trận phù hợp:

| Trục | Cần đối chiếu |
|---|---|
| Hệ điều hành | Linux, Windows, macOS hoặc container image mục tiêu |
| Runtime | Phiên bản Python/JDK/Node.js và kiến trúc |
| Dependency | Lockfile, package manager, plugin version |
| Execution mode | Tuần tự, parallel, shard và retry policy |
| Trigger | Pull request, push, nightly, release |
| Filter | Marker, tag, test path và expression |
| Reporting | JUnit XML, coverage, artifact upload và status check |

Không nhất thiết chạy toàn bộ ma trận cho mọi thay đổi nhỏ. Hãy chọn các cấu hình có nguy cơ chịu tác động từ nâng cấp, đồng thời giữ ít nhất một job đại diện cho gate bắt buộc. Nếu chỉ một platform bị giảm số test, báo cáo phải chỉ rõ platform đó thay vì gộp với kết quả của các platform còn lại.

Kiểm tra workflow có thực sự chạy bước test và upload báo cáo khi test thất bại. Job bị skipped, cancelled hoặc không được trigger không thể được xem là suite đạt.

## 16. Tiêu chí chấp nhận nâng cấp

Trước khi chạy, xác định tiêu chí chấp nhận phù hợp với phạm vi thay đổi. Ví dụ:

- Không có collection error ngoài các trường hợp đã được giải thích và chấp thuận.
- Mọi test bị Removed đều có lý do, owner và liên kết thay đổi.
- Test Added được xác nhận là hợp lệ, không phải khám phá trùng hoặc ngoài scope.
- Thay đổi Selected/Deselected khớp filter đã duyệt.
- Skip/xfail/xpass không tăng ngoài dự kiến; mọi thay đổi đều có reason.
- Không có regression mới chưa được phân loại.
- JUnit XML, log và artifact được tạo và upload đầy đủ.
- Các gate bắt buộc đã thực thi trên platform mục tiêu.
- Thời lượng và tỷ lệ flaky không vượt ngưỡng vận hành đã thống nhất.
- Có rollback path nếu nâng cấp làm mất khả năng chạy hoặc báo cáo test.

Không đặt yêu cầu discovered count phải luôn bằng nhau. Số lượng có thể thay đổi hợp lệ khi test mới được thêm, test cũ được hợp nhất hoặc coverage được điều chỉnh. Điều quan trọng là mọi thay đổi đều có giải thích và không làm mất kiểm soát chất lượng.

## 17. Quy trình điều tra khi nâng cấp làm mất test

Khi số lượng test giảm hoặc test ID biến mất:

1. Giữ lại collection output, log và manifest của lần chạy mới.
2. So sánh test ID trước/sau để lập danh sách Removed.
3. Xác định test biến mất theo file, module, class, marker hay parameter group.
4. Kiểm tra collection error, import error và warning bị bỏ qua.
5. So sánh cấu hình được nạp, working directory, test path và command line.
6. Kiểm tra plugin, hook, fixture và API đã thay đổi/deprecate.
7. Chạy collection với phiên bản runner cũ và mới trên cùng commit/môi trường nếu có thể.
8. Tạo test nhỏ tái hiện vấn đề hoặc kiểm tra release note để khoanh vùng.
9. Sửa cấu hình/test hoặc rollback dependency theo quyết định có căn cứ.
10. Chạy lại discovery và execution, lưu diff cùng báo cáo mới.

Không thêm test path rộng hơn hoặc tắt filter chỉ để số lượng trở lại baseline. Điều đó có thể kéo vào các test không thuộc job hoặc chạy nhầm test cần môi trường khác. Sửa đúng quy tắc discovery/selection đã được xác định.

## 18. Lưu hồ sơ trước/sau và quyết định nâng cấp

Báo cáo cuối nên có:

- Phiên bản cũ/mới và phạm vi thay đổi.
- Commit, môi trường, runner và command line.
- Discovered/selected/executed count.
- Pass/fail/skip/xfail/xpass/deselected/collection error.
- Danh sách test Added, Removed, Renamed và thay đổi parameterization.
- Kết quả theo platform, shard và trigger.
- Thời lượng, flaky failure, retry và artifact.
- Các khác biệt đã được giải thích, issue còn mở và rủi ro còn lại.
- Quyết định accept, accept with follow-up, hold hoặc rollback.
- Người review và thời điểm quyết định.

Ví dụ bảng quyết định:

| Hạng mục | Kết quả | Quyết định |
|---|---|---|
| Discovery | Giảm 12 test; tất cả là test cũ đã đổi tên và có mapping | Chấp nhận sau review mapping |
| Selection | Không thay đổi | Chấp nhận |
| Skip | Tăng 3 do platform marker mới | Điều tra và liên kết issue trước khi chấp nhận |
| Failure | Tăng 2 trên Windows runner | Giữ nâng cấp ở trạng thái hold đến khi phân loại |
| Reporting | JUnit XML thiếu testcase ở một shard | Sửa reporter/merge trước khi chấp nhận |

Đây là ví dụ minh họa. Không chấp thuận nâng cấp chỉ vì phần lớn hạng mục đạt nếu một gate quan trọng chưa thực thi hoặc báo cáo kết quả không đầy đủ.

## 19. Checklist xác minh sau nâng cấp

- [ ] Đã lưu baseline trước nâng cấp gồm test ID, số lượng và kết quả.
- [ ] Đã ghi phiên bản runner, framework, plugin, runtime và dependency.
- [ ] Đã giữ nguyên commit, dữ liệu, config và command line khi so sánh.
- [ ] Đã kiểm tra discovery/collection riêng với selection và execution.
- [ ] Đã diff test ID để phát hiện Added, Removed, Renamed và parameterization change.
- [ ] Đã xem collection/import error và plugin/hook được nạp.
- [ ] Đã so sánh pass, fail, skip, xfail, xpass, deselected và error.
- [ ] Đã giải thích mọi thay đổi số lượng và trạng thái ngoài dự kiến.
- [ ] Đã kiểm tra kết quả theo platform, shard, trigger và filter phù hợp.
- [ ] JUnit XML, log và artifact được tạo, upload và liên kết với run.
- [ ] Không có test bắt buộc bị bỏ qua hoặc mất khỏi gate ngoài chủ đích.
- [ ] Có quyết định accept/hold/rollback và owner cho các vấn đề còn lại.

## Kết luận

Xác minh sau nâng cấp phải kiểm tra toàn bộ đường đi từ discovery đến execution và reporting. Hãy lưu baseline có test ID, phiên bản công cụ, cấu hình và môi trường; so sánh riêng số test được khám phá, được chọn, được thực thi cùng các nhóm kết quả. Mọi test bị thêm, mất, đổi định danh, skip hoặc thay đổi kết quả cần được giải thích bằng bằng chứng. Khi kiểm tra cả plugin, marker, parameterization, CI matrix và artifact, nhóm có thể phát hiện sớm việc nâng cấp làm mất kiểm thử hoặc làm sai báo cáo, từ đó quyết định chấp nhận hay rollback dựa trên dữ liệu đáng tin cậy.
