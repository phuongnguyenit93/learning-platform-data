# Phân biệt không chạy kiểm thử, không nhập báo cáo và độ bao phủ thấp

Khi dashboard hiển thị coverage bằng 0%, không có dữ liệu coverage hoặc Quality Gate báo thiếu coverage, nhóm cần xác định nguyên nhân trước khi sửa mã. Ba tình huống rất khác nhau thường bị nhầm lẫn: kiểm thử chưa chạy, kiểm thử đã chạy nhưng báo cáo không được tạo hoặc không được nhập, và báo cáo hợp lệ cho thấy độ bao phủ thực sự thấp.

Nếu không phân biệt được, nhóm có thể yêu cầu người viết thêm test trong khi CI chưa chạy test, điều chỉnh ngưỡng gate khi scanner đang đọc sai đường dẫn, hoặc kết luận mã không có test chỉ vì báo cáo không được truyền qua các job. Chẩn đoán đúng cần dựa trên bằng chứng của từng bước: trạng thái test, log tạo báo cáo, artifact, log nhập báo cáo, phạm vi file được đo và mẫu số của metric.

## Ba trạng thái không được đánh đồng

| Tình huống | Điều thực sự xảy ra | Bằng chứng cần tìm | Kết luận ban đầu |
|---|---|---|---|
| **Không chạy kiểm thử** | Test step bị bỏ qua, chưa được lên lịch, không tìm thấy test hoặc dừng trước khi thực thi. | CI job/step status, log test runner, số test được phát hiện và thực thi. | Chưa có bằng chứng về coverage từ lần chạy này. |
| **Không tạo hoặc không nhập báo cáo** | Test có thể đã chạy, nhưng báo cáo coverage không được xuất, không tồn tại ở vị trí mong đợi, không được chuyển tới job phân tích hoặc không đọc được. | File artifact, đường dẫn, định dạng, log export/import và ánh xạ source file. | Chưa thể kết luận coverage cao hay thấp. |
| **Coverage thấp** | Báo cáo hợp lệ, khớp commit và phạm vi; có mã thực thi trong mẫu số nhưng tỷ lệ được chạy thấp hơn mong đợi. | Báo cáo coverage đã nhập, tử số/mẫu số, file và nhánh chưa được chạy. | Có khoảng trống kiểm thử cần phân tích và bổ sung. |

Điểm cốt lõi là **không có dữ liệu không đồng nghĩa với coverage bằng 0%**. Coverage 0% chỉ có ý nghĩa khi công cụ đã xác định được tập mã có thể đo và báo cáo hợp lệ cho biết không có dòng hoặc nhánh nào trong tập đó được chạy. Nếu báo cáo không tồn tại, không đọc được hoặc không ánh xạ được vào mã nguồn, metric đang thiếu dữ liệu.

## Hiểu dữ liệu coverage được tạo ra như thế nào

Coverage thường được tạo qua một chuỗi bước. Test runner thực thi test; công cụ đo coverage được nạp hoặc cấu hình để ghi nhận những dòng và nhánh được chạy; sau đó công cụ xuất báo cáo ở định dạng mà hệ thống phân tích hỗ trợ. Báo cáo được chuyển đến job scanner, scanner nhập dữ liệu và liên kết với các file nguồn của đúng commit.

```text
Checkout đúng commit
        |
        v
Build và chuẩn bị môi trường test
        |
        v
Chạy test với công cụ đo coverage
        |
        v
Tạo coverage report
        |
        v
Lưu / chuyển artifact sang job phân tích
        |
        v
Scanner tìm và nhập báo cáo
        |
        v
Ánh xạ dữ liệu vào file nguồn
        |
        v
Kiểm tra metric và Quality Gate
```

Mỗi bước có thể thất bại độc lập. Test runner có thể hoàn thành nhưng công cụ đo coverage không được kích hoạt. Báo cáo có thể được tạo nhưng job scanner không tải artifact. Scanner có thể tìm thấy báo cáo nhưng không đọc được định dạng hoặc không khớp đường dẫn file. Chỉ khi toàn bộ mắt xích cần thiết hoạt động, metric mới có thể được diễn giải.

Ngoài coverage report, một số hệ thống còn nhập **test execution report** để biết test nào đã chạy, đạt hay thất bại. Hai báo cáo có mục đích khác nhau:

- Test execution report cho biết kết quả thực thi test và trạng thái pass/fail/skip.
- Coverage report cho biết phần mã được chạy trong quá trình test.

Có test execution report không chứng minh coverage report đã được nhập. Ngược lại, coverage report cũng không nhất thiết cung cấp đầy đủ trạng thái pass/fail của từng test. Nếu quy trình cần cả hai, hãy xác minh độc lập.

## Trường hợp 1: kiểm thử chưa thực sự chạy

Đừng dựa vào một dòng tổng kết như “CI failed” để kết luận test đã chạy. Hãy mở đúng job và step kiểm thử, xem log và trạng thái thực thi.

### Dấu hiệu thường gặp

- Step test bị skipped do điều kiện workflow, nhánh hoặc loại thay đổi.
- Build thất bại trước khi đến bước test.
- Lệnh test không được gọi hoặc script kết thúc sớm.
- Test runner báo không tìm thấy test, không phát hiện suite hoặc không có test nào được chọn.
- Job bị hủy, timeout hoặc runner mất kết nối trước khi test hoàn tất.
- Chỉ chạy một nhóm test khác với nhóm được kỳ vọng, ví dụ chỉ chạy unit test mà không chạy integration test.
- Pipeline có trạng thái thành công nhưng test step không nằm trong luồng thực thi của lần chạy đó.

### Bằng chứng cần kiểm tra

1. Trạng thái step: success, failure, skipped, cancelled hay chưa được lên lịch.
2. Lệnh test thực tế và thư mục làm việc tại thời điểm chạy.
3. Số test được phát hiện, bắt đầu, hoàn thành, thất bại và bỏ qua theo log của runner.
4. Điều kiện workflow có loại trừ PR, nhánh hoặc loại file hiện tại không.
5. Build có hoàn tất và tạo đủ binary/artifact cần thiết cho test không.
6. Runner có bị timeout, hết tài nguyên hoặc mất kết nối không.

Nếu test chưa chạy, coverage của lần phân tích đó không thể dùng để đánh giá độ bao phủ. Hãy khôi phục luồng test hoặc xác định rõ test nào được miễn theo chính sách. Không nên tự tạo báo cáo rỗng để làm scanner hết cảnh báo; báo cáo rỗng có thể bị hiểu sai là đã đo nhưng không có dòng nào được chạy.

### Ví dụ: test step bị bỏ qua

Một workflow chỉ chạy test khi biến `RUN_TESTS` được bật. Trong PR hiện tại, biến này không được truyền nên step test có trạng thái `skipped`. Job scanner vẫn chạy và dashboard không có coverage. Cách xử lý là kiểm tra điều kiện workflow và bảo đảm PR thuộc phạm vi cần chạy test được bật đúng biến. Khi pipeline chạy lại, xác nhận log có số test thực thi và coverage report mới.

Nếu test được cố ý bỏ qua cho một loại thay đổi, nhóm cần quy định gate tương ứng. Việc không áp dụng phải được biểu diễn rõ là `not applicable` hoặc trạng thái tương đương, có lý do và phạm vi; không được giả làm coverage đạt.

## Trường hợp 2: test chạy nhưng báo cáo không được tạo

Test có thể đạt nhưng không có coverage report vì công cụ đo không được kích hoạt hoặc cấu hình xuất báo cáo sai.

Các nguyên nhân thường gặp:

- Test chạy mà không nạp agent, plugin hoặc instrumentation của công cụ coverage.
- Build và test dùng cấu hình khác nhau; phần mã được test không được instrument.
- Script chỉ xuất báo cáo test execution, không xuất coverage report.
- Báo cáo được tạo ở thư mục khác với đường dẫn cấu hình.
- Quyền ghi file hoặc dung lượng đĩa khiến quá trình xuất báo cáo thất bại.
- Job kết thúc sớm hoặc bị hủy trước bước export/finalize report.
- Test chạy ở process con hoặc container khác nhưng dữ liệu đo không được thu thập/gộp đúng cách.

Hãy kiểm tra trực tiếp trong workspace của job test xem file báo cáo có tồn tại sau khi test kết thúc hay không. Xem log của công cụ coverage để biết instrumentation đã được bật, có dữ liệu được ghi nhận và bước export hoàn tất chưa. Nếu report được tạo nhưng kích thước bằng không hoặc không có source file, cần điều tra cách công cụ thu thập dữ liệu.

### Ví dụ: có test report nhưng không có coverage report

Một job chạy 420 unit test và xuất `test-results.xml`. Scanner nhập được test execution report nên dashboard hiển thị số test và kết quả pass. Tuy nhiên, pipeline chưa cấu hình xuất `coverage.xml`; coverage không có dữ liệu.

Trong trường hợp này, test đã chạy nhưng không có bằng chứng đo coverage. Nhóm cần cấu hình công cụ coverage, xuất báo cáo đúng định dạng và xác nhận file được tạo. Không thể suy ra coverage là 0% từ việc scanner không nhận được `coverage.xml`.

## Trường hợp 3: báo cáo có nhưng scanner không nhập được

Đây là tình huống phổ biến trong pipeline nhiều job. Job test tạo báo cáo, nhưng job phân tích chạy trong workspace khác hoặc không tải đúng artifact.

### Kiểm tra đường dẫn và artifact

- Đối chiếu đường dẫn thực tế của file với đường dẫn scanner đang tìm.
- Xác minh working directory ở job tạo báo cáo và job scanner. Đường dẫn tương đối được tính từ thư mục hiện hành, không nhất thiết từ gốc repository.
- Nếu dùng nhiều job/container, kiểm tra bước upload và download artifact.
- Kiểm tra tên artifact, phiên bản build, thời điểm tạo và commit liên quan.
- Xác minh artifact chưa bị xóa, hết hạn hoặc ghi đè bởi một lần chạy khác.
- Kiểm tra quyền đọc file của user chạy scanner.

Ví dụ, job test ghi báo cáo vào `artifacts/coverage/coverage.xml`, nhưng job phân tích chỉ tìm `reports/coverage/coverage.xml`. Hai đường dẫn không trùng nhau nên scanner không nhập được file dù test đã chạy và report tồn tại ở job trước.

### Kiểm tra định dạng và phiên bản

Scanner cần nhận định dạng được hỗ trợ. Một file có đuôi `.xml` chưa chắc là định dạng XML coverage mà scanner mong đợi. Có thể đó là test execution report hoặc report của một công cụ khác. Hãy kiểm tra:

- Định dạng và schema của báo cáo có được scanner hỗ trợ không.
- Phiên bản công cụ coverage có tương thích với parser hoặc plugin phân tích không.
- File có hợp lệ, đầy đủ và được đóng/finalize trước khi scanner đọc không.
- Log scanner có báo parse error, thiếu trường, file rỗng hoặc bỏ qua report không.
- Báo cáo có được tạo bởi đúng job và cùng commit đang phân tích không.

Không nên đổi tên file để ép scanner nhận diện nếu nội dung không đúng định dạng. Cần dùng exporter hoặc converter phù hợp, sau đó kiểm tra log nhập report.

### Kiểm tra ánh xạ đường dẫn nguồn

Báo cáo có thể chứa đường dẫn tuyệt đối từ container hoặc máy build, trong khi scanner chạy ở workspace khác. Khi đó, scanner tìm thấy report nhưng không ghép được dữ liệu coverage với file nguồn.

Ví dụ report ghi đường dẫn `/build/agent/work/project/src/OrderService.java`, còn scanner chạy ở `D:/agent/work/project/src/OrderService.java`. Nếu không có cấu hình ánh xạ phù hợp, file trong report có thể không khớp với file scanner đã phân tích.

Hãy kiểm tra log về số file được ánh xạ và số file bị bỏ qua. Xác nhận source root, base directory, đường dẫn tương đối và cách xử lý symbolic link hoặc thư mục generated. Một báo cáo được nhập thành công ở cấp file không có nghĩa mọi file nguồn đều đã được ghép đúng.

## Trường hợp 4: dữ liệu hợp lệ nhưng coverage thực sự thấp

Chỉ kết luận coverage thấp sau khi xác nhận:

1. Test đã chạy trên đúng commit và đúng tập test cần thiết.
2. Công cụ coverage đã được kích hoạt và tạo báo cáo hợp lệ.
3. Scanner đã nhập báo cáo, ánh xạ được các file nguồn và không có lỗi nhập chưa xử lý.
4. Phạm vi file được đo đúng với mục tiêu, không bỏ sót thư mục hoặc ngôn ngữ quan trọng.
5. Mẫu số lớn hơn không và có số dòng/nhánh có thể đo.
6. Tử số và mẫu số phản ánh cùng một snapshot và cùng định nghĩa metric.

Line coverage thường được tính như sau:

\[
Coverage_{line}=\frac{CoveredLines}{ExecutableLines}\times100\%
\]

Branch coverage dùng số nhánh được chạy chia cho tổng số nhánh có thể đo. Hai metric này không thể thay thế nhau. Một hàm có thể đạt line coverage cao nhưng một nhánh lỗi hoặc nhánh từ chối truy cập chưa được kiểm tra.

Khi báo cáo hợp lệ cho thấy tỷ lệ thấp, hãy xem chi tiết theo file, hàm và nhánh để xác định khoảng trống có ý nghĩa. Ưu tiên các luồng nghiệp vụ quan trọng, dữ liệu biên, lỗi và điều kiện bảo mật. Không nên chỉ thêm test để tăng phần trăm; test cần xác nhận kết quả mong đợi bằng assertion rõ ràng.

## Phân biệt các giá trị đặc biệt

Một số kết quả dễ gây nhầm lẫn:

| Hiển thị | Cách hiểu có thể có | Việc cần làm |
|---|---|---|
| `No data`, `N/A`, trống | Không có báo cáo, không có dữ liệu ánh xạ hoặc metric không áp dụng. | Xem log import và phạm vi; không tự diễn giải thành 0%. |
| `0%` | Có mẫu số hợp lệ nhưng không có dòng/nhánh nào được ghi nhận là đã chạy; hoặc công cụ đã chuẩn hóa trường hợp khác theo cách riêng. | Kiểm tra numerator, denominator và quy tắc của công cụ. |
| `100%` | Tất cả đơn vị đo trong phạm vi đã được chạy. | Kiểm tra phạm vi và chất lượng assertion; không suy ra test bao phủ mọi yêu cầu. |
| Mẫu số bằng 0 | Không có dòng/nhánh thực thi được đo trong phạm vi. | Xem là không áp dụng hoặc không xác định theo công cụ, không coi là 0% coverage. |
| Báo cáo có nhưng 0 file được ánh xạ | Report đã được tìm thấy nhưng đường dẫn hoặc source mapping không khớp, hoặc file không thuộc phạm vi scanner. | Kiểm tra source root, base directory và danh sách file. |
| Test pass nhưng coverage trống | Test execution report có, coverage report thiếu hoặc không nhập được. | Kiểm tra instrumentation, export và import coverage riêng. |

Ý nghĩa chính xác của nhãn phụ thuộc công cụ. Hãy dùng tử số, mẫu số, log và tài liệu của scanner để xác nhận thay vì chỉ dựa vào màu sắc hoặc nhãn trên dashboard.

## Quy trình chẩn đoán theo thứ tự

Khi coverage thiếu hoặc thấp bất thường, thực hiện lần lượt:

1. **Xác nhận commit và job:** ghi source SHA, PR, nhánh và ID lần chạy CI. Đảm bảo đang xem kết quả mới nhất.
2. **Kiểm tra test step:** step có chạy không, runner phát hiện bao nhiêu test, bao nhiêu test hoàn tất, thất bại hoặc bị bỏ qua?
3. **Kiểm tra instrumentation:** công cụ coverage có được nạp vào đúng process và cấu hình đúng cho loại test không?
4. **Kiểm tra report tại nguồn:** file được tạo chưa, ở đâu, kích thước bao nhiêu, định dạng gì và có dữ liệu file/line không?
5. **Kiểm tra chuyển artifact:** nếu job tách biệt, report có được upload và tải xuống đúng lần chạy không?
6. **Kiểm tra scanner import:** log có xác nhận tìm thấy và đọc report không? Có parse error hoặc warning về report bị bỏ qua không?
7. **Kiểm tra source mapping:** bao nhiêu file được ánh xạ, file nào bị bỏ qua và đường dẫn trong report có khớp workspace không?
8. **Kiểm tra phạm vi và mẫu số:** đúng source/test file, đúng ngôn ngữ, có dòng thực thi và metric đang đo đúng loại không?
9. **Chỉ sau đó mới đánh giá tỷ lệ:** nếu dữ liệu hợp lệ, xem file và nhánh chưa được chạy, bổ sung test có assertion phù hợp.
10. **Chạy lại và xác nhận:** tạo report mới trên cùng commit hoặc commit sửa mới, xác minh cả log test, report và metric sau nhập.

Không nên thay đổi nhiều cấu hình cùng lúc. Hãy tìm bước đầu tiên bị đứt trong chuỗi dữ liệu, sửa nguyên nhân và chạy lại. Cách này giúp tránh sửa nhầm ngưỡng Quality Gate hoặc thêm test khi lỗi thật sự nằm ở đường dẫn artifact.

## Ví dụ chẩn đoán trong CI nhiều job

Một pipeline có ba job: `build`, `test` và `analyze`. Job `test` chạy thành công 300 test và tạo báo cáo tại `artifacts/coverage/report.xml`. Job `analyze` báo không có coverage và gate thất bại.

Nhóm kiểm tra log và thấy job `analyze` chạy trong container khác, chỉ tải artifact `test-results` mà không tải artifact `coverage`. Scanner không tìm thấy report. Đây là lỗi truyền artifact, không phải coverage thấp.

Sau khi bổ sung bước upload/download coverage artifact, pipeline chạy lại. Log scanner xác nhận report được đọc, nhưng chỉ ánh xạ được 42 trong 50 file nguồn. Nhóm phát hiện report chứa đường dẫn từ workspace của container test, còn scanner dùng source root khác. Sau khi sửa mapping, tất cả file thuộc phạm vi được ghép đúng.

Kết quả cuối cùng cho thấy coverage là 58%. Lúc này mới có thể kết luận dữ liệu hợp lệ và tỷ lệ thực sự thấp. Nhóm xem báo cáo chi tiết, phát hiện nhánh xử lý trạng thái đơn hàng bị từ chối và trường hợp dữ liệu rỗng chưa có test. Người viết bổ sung test với assertion kiểm tra response và trạng thái lưu trữ, sau đó CI tạo báo cáo mới và xác nhận coverage thay đổi.

Ví dụ cho thấy một PR có thể trải qua nhiều trạng thái: test chạy, report bị thiếu ở job phân tích, report được nhập nhưng mapping chưa đầy đủ, và cuối cùng coverage thấp được xác nhận. Chỉ số cuối cùng có giá trị sau khi tất cả vấn đề về dữ liệu đã được giải quyết.

## Làm cho pipeline dễ chẩn đoán

Nhóm có thể thêm các bước kiểm tra nhỏ để báo lỗi ở đúng nơi:

```yaml
# Pseudocode minh họa; thay bằng lệnh của runner và công cụ thực tế.
steps:
  - run: build
  - run: run-tests-with-coverage
  - run: verify-test-count-is-expected
  - run: verify-coverage-report-exists-and-is-nonempty
  - run: upload-coverage-artifact
  - run: download-coverage-artifact-in-analysis-job
  - run: verify-report-path-and-format
  - run: run-code-quality-scanner
  - run: verify-report-import-and-source-mapping
  - run: evaluate-quality-gate
```

Các bước `verify-*` là kiểm tra khái niệm, không phải cú pháp CI dùng trực tiếp. Tùy dự án, số test kỳ vọng có thể thay đổi theo module hoặc loại PR. Tránh đặt điều kiện cứng yêu cầu mọi PR phải có một số lượng test giống nhau; hãy xác minh có test phù hợp với thay đổi và có báo cáo khi metric được yêu cầu.

Thông báo pipeline nên phân biệt các lỗi:

- `TESTS_NOT_EXECUTED`: test step bị skip, không được gọi hoặc không có test được thực thi theo chính sách.
- `COVERAGE_REPORT_NOT_CREATED`: test có thể đã chạy nhưng report không được xuất.
- `COVERAGE_REPORT_NOT_FOUND`: scanner không tìm thấy file tại đường dẫn cấu hình.
- `COVERAGE_REPORT_IMPORT_FAILED`: report có nhưng không đọc được hoặc không tương thích.
- `COVERAGE_SOURCE_MAPPING_INCOMPLETE`: report được nhập nhưng không ghép đủ file nguồn.
- `COVERAGE_BELOW_THRESHOLD`: dữ liệu hợp lệ và metric thấp hơn ngưỡng.

Đây là tên trạng thái minh họa để nhóm thống nhất thông điệp; không phải mã lỗi chuẩn của một công cụ cụ thể. Tách lỗi theo nguyên nhân giúp người viết biết nên liên hệ owner test, owner CI hay sửa mã và bổ sung test.

## Ảnh hưởng đến Quality Gate

Quality Gate không nên coi mọi trạng thái thiếu dữ liệu là đạt. Nếu coverage là điều kiện bắt buộc, nhóm cần định nghĩa rõ cách xử lý khi test chưa chạy hoặc report không hợp lệ. Có thể chặn hợp nhất, giữ trạng thái pending hoặc áp dụng quy trình ngoại lệ có phê duyệt tùy chính sách. Điều quan trọng là báo cáo phải thể hiện **chưa đủ dữ liệu**, thay vì biến nó thành coverage 0% hoặc 100%.

Khi dữ liệu hợp lệ và coverage thấp hơn ngưỡng, gate có thể thất bại với lý do cụ thể, chẳng hạn coverage mã mới 58% trong khi yêu cầu là 80%. Khi dữ liệu thiếu, thông báo nên nói rõ bước test/report/import/mapping nào chưa đạt. Hai tình huống cần hướng xử lý khác nhau.

Không nên hạ ngưỡng chỉ để giải quyết lỗi report. Cũng không nên đánh dấu report thiếu là false positive nếu chưa xác định nguyên nhân. Ngoại lệ cần ghi rõ metric nào chưa có dữ liệu, lý do, người phê duyệt và cách bổ sung bằng chứng.

## Checklist trước khi kết luận coverage thấp

- [ ] Đúng repository, PR, branch và source commit.
- [ ] Test step thực sự chạy và log ghi nhận số test được phát hiện/thực thi.
- [ ] Test runner hoàn tất hoặc trạng thái thất bại được phân loại rõ.
- [ ] Công cụ coverage được kích hoạt trong đúng process.
- [ ] Coverage report được tạo, có nội dung và đúng định dạng.
- [ ] Report được chuyển đến job phân tích của cùng lần chạy.
- [ ] Scanner tìm thấy và nhập report thành công.
- [ ] Source mapping khớp với file nguồn đã phân tích.
- [ ] Phạm vi include/exclude và ngôn ngữ đúng như dự kiến.
- [ ] Tử số, mẫu số và loại coverage được xác nhận.
- [ ] Dữ liệu thiếu, không áp dụng và coverage 0% được phân biệt.
- [ ] Các file/nhánh chưa được chạy đã được xem xét trước khi bổ sung test.

Phân biệt không chạy kiểm thử, không nhập báo cáo và coverage thấp giúp nhóm xử lý đúng nguyên nhân. Hãy xác nhận test đã thực thi, báo cáo được tạo và chuyển đúng, scanner nhập được dữ liệu và ánh xạ đúng file trước khi đánh giá tỷ lệ. Khi dữ liệu hợp lệ cho thấy coverage thấp, hãy bổ sung test có assertion cho các nhánh và hành vi quan trọng. Khi dữ liệu thiếu, sửa pipeline hoặc cấu hình báo cáo trước. Quality Gate chỉ đưa ra quyết định đáng tin khi trạng thái dữ liệu được thể hiện trung thực và mọi kết luận đều dựa trên bằng chứng của đúng commit.
