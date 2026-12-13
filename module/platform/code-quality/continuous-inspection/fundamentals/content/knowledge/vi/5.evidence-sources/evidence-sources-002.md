# Báo cáo kiểm thử và thông tin ca kiểm thử thất bại

Continuous Inspection cần bằng chứng để đánh giá một thay đổi có đáp ứng tiêu chuẩn chất lượng hay không. Báo cáo kiểm thử cho biết những ca nào đã chạy, ca nào thành công, thất bại hoặc bị bỏ qua. Khi một ca thất bại, thông tin chi tiết giúp lập trình viên xác định điều kiện gây lỗi, tái hiện vấn đề và xác minh bản sửa.

Một dòng thông báo như “tests failed” chỉ cho biết pipeline có vấn đề. Để hành động được, nhóm cần truy nguyên kết quả về đúng commit và lần chạy, biết ca kiểm thử nào thất bại, hiểu kỳ vọng và kết quả thực tế, đồng thời có log hoặc dấu vết đủ để điều tra.

## 1. Báo cáo kiểm thử cung cấp bằng chứng gì?

Báo cáo kiểm thử là bản ghi có cấu trúc về một lần thực thi bộ kiểm thử. Báo cáo thường chứa thông tin ở hai mức:

- **Tổng quan lần chạy:** số lượng test, số ca thành công, thất bại, bị bỏ qua hoặc gặp lỗi thực thi; tổng thời gian; trạng thái chung.
- **Chi tiết từng ca:** tên test, suite hoặc lớp chứa test, thời lượng, trạng thái, thông báo lỗi và dữ liệu bổ trợ khi thất bại.

Một báo cáo hữu ích cần trả lời:

1. Bộ kiểm thử nào đã chạy và chạy trên phiên bản mã nào?
2. Có bao nhiêu ca được thực thi, thành công, thất bại hoặc bị bỏ qua?
3. Ca thất bại cụ thể là ca nào và thất bại ở bước nào?
4. Kết quả thực tế khác kỳ vọng ra sao?
5. Có thể xem log, stack trace hoặc artifact nào để tái hiện và điều tra?
6. Kết quả thuộc môi trường và cấu hình nào?

Báo cáo nên được tạo tự động từ test runner hoặc framework kiểm thử. Việc tổng hợp thủ công dễ bỏ sót ca lỗi, sai số liệu hoặc làm mất liên kết với commit đã kiểm tra.

## 2. Phân biệt trạng thái của một ca kiểm thử

Các công cụ có thể dùng tên trạng thái hơi khác nhau, nhưng thường gặp các nhóm sau:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Passed | Ca kiểm thử hoàn thành và các điều kiện xác minh đều đạt | Giữ kết quả làm bằng chứng cho lần chạy |
| Failed | Ca chạy được nhưng kết quả không khớp kỳ vọng hoặc assertion thất bại | Đọc thông tin lỗi, tái hiện và sửa nguyên nhân |
| Error | Ca không hoàn tất đúng quy trình do exception, lỗi setup/teardown hoặc lỗi thực thi khác | Kiểm tra stack trace và giai đoạn phát sinh lỗi |
| Skipped / Ignored | Ca không được thực thi do điều kiện hoặc cấu hình bỏ qua | Kiểm tra lý do và bảo đảm không bỏ qua nhầm test quan trọng |
| Aborted / Canceled | Lần chạy bị dừng trước khi ca hoàn tất | Xác định ai hoặc điều gì dừng job |
| Timed out | Ca vượt quá giới hạn thời gian | Kiểm tra deadlock, chờ tài nguyên, dịch vụ phụ thuộc hoặc ngưỡng timeout |

Một số định dạng gộp trạng thái Error vào Failed. Vì vậy, khi tích hợp báo cáo, cần hiểu cách test runner định nghĩa từng trạng thái thay vì chỉ dựa vào tên trường.

Cũng cần phân biệt **test thất bại** với **job không thể thực thi test**. Ví dụ, runner không tải được dependency hoặc mất kết nối với dịch vụ kiểm thử là lỗi hạ tầng. Không nên diễn giải trường hợp đó thành bằng chứng rằng chức năng của ứng dụng sai.

## 3. Thông tin cần lưu cho ca kiểm thử thất bại

Một ca thất bại nên có đủ dữ liệu để người khác có thể hiểu và tái hiện mà không cần hỏi lại tác giả về những chi tiết cơ bản.

| Nhóm thông tin | Dữ liệu nên ghi | Mục đích |
|---|---|---|
| Định danh | Tên test, test ID ổn định, test suite, class/method hoặc file nguồn | Xác định chính xác ca thất bại |
| Liên kết mã nguồn | Repository, branch, commit SHA, pull request, build/run ID | Biết mã nào đã được kiểm tra |
| Kết quả | Trạng thái, assertion message, expected, actual | Hiểu điều kiện không đạt |
| Vị trí lỗi | File, dòng, stack trace, tên exception | Khoanh vùng nơi lỗi phát sinh |
| Thời gian | Thời điểm chạy, thời lượng, thời gian chờ hoặc timeout | Phân tích lỗi phụ thuộc thời gian và hiệu năng |
| Môi trường | OS, runtime, phiên bản compiler, dependency, cấu hình test | Tái tạo điều kiện thực thi |
| Dấu vết thực thi | Log, stdout/stderr, request/response đã làm sạch, correlation ID | Theo dõi luồng xử lý và tương quan sự kiện |
| Artifact bổ trợ | Screenshot, video, trace, file dữ liệu hoặc dump khi phù hợp | Bổ sung bằng chứng cho test UI, tích hợp hoặc lỗi khó tái hiện |

Không phải mọi ca đều cần tất cả các loại dữ liệu. Unit test đơn giản thường chỉ cần test ID, assertion message và stack trace. Test giao diện hoặc end-to-end có thể cần screenshot, browser trace và log của dịch vụ phụ thuộc.

### Expected và actual cần đủ cụ thể

Thông báo “expected true but was false” đôi khi chưa đủ để hiểu lỗi. Nếu có thể, test nên thể hiện giá trị hoặc ngữ cảnh nghiệp vụ:

- Expected: đơn hàng đủ điều kiện được áp dụng mã giảm giá.
- Actual: hệ thống từ chối mã giảm giá.
- Context: mã còn hiệu lực, giá trị đơn hàng đạt mức tối thiểu và khách hàng thuộc nhóm được áp dụng.

Dữ liệu kiểm thử nên được làm sạch trước khi đưa vào báo cáo. Không đưa token, mật khẩu, thông tin cá nhân hoặc dữ liệu khách hàng thật vào assertion message và log.

## 4. Ví dụ về một báo cáo kiểm thử có cấu trúc

Nhiều test runner hỗ trợ xuất kết quả ở định dạng máy có thể đọc. JUnit XML là một định dạng thường gặp; các hệ sinh thái khác có thể dùng TRX hoặc định dạng riêng. CI có thể lưu báo cáo gốc hoặc chuyển đổi về định dạng mà hệ thống quản lý kết quả hỗ trợ.

Ví dụ minh họa một báo cáo JUnit XML rút gọn:

```xml
<testsuite name="DiscountServiceTests"
           tests="3"
           failures="1"
           errors="0"
           skipped="1"
           time="0.842">
  <testcase classname="DiscountServiceTests"
            name="AppliesDiscountForEligibleOrder"
            time="0.120" />

  <testcase classname="DiscountServiceTests"
            name="RejectsExpiredCoupon"
            time="0.315">
    <failure type="AssertionError"
             message="Expected rejection for expired coupon">
      Expected: REJECTED
      Actual:   APPLIED
      at DiscountServiceTests.RejectsExpiredCoupon
    </failure>
  </testcase>

  <testcase classname="DiscountServiceTests"
            name="HandlesLegacyCoupon"
            time="0.000">
    <skipped message="Legacy scenario disabled" />
  </testcase>
</testsuite>
```

Trong ví dụ:

- Suite có ba ca kiểm thử.
- Một ca thành công, một ca thất bại và một ca bị bỏ qua.
- Ca thất bại có tên, loại lỗi, thông báo, kết quả kỳ vọng và kết quả thực tế.
- Báo cáo có thể được hệ thống CI đọc để tổng hợp trạng thái và hiển thị liên kết tới chi tiết.

Đây là ví dụ giản lược để giải thích cấu trúc. Định dạng thực tế có thể thêm thuộc tính, phần tử, stack trace và metadata tùy test runner.

## 5. Tạo báo cáo trong pipeline CI

Báo cáo chỉ có ích khi được tạo từ đúng phiên bản mã và được lưu lại ngay cả khi test thất bại. Một pipeline có thể tổ chức như sau:

1. Checkout commit cần kiểm tra và ghi nhận SHA.
2. Khôi phục dependency, chuẩn bị runtime và cấu hình test.
3. Chạy test runner với tùy chọn xuất báo cáo có cấu trúc.
4. Thu thập báo cáo tổng quan và chi tiết từng ca.
5. Lưu log, stack trace và artifact liên quan.
6. Đưa trạng thái test về pull request hoặc hệ thống CI.
7. Chạy các bước phân tích chất lượng cần thiết và đánh giá Quality Gate.
8. Lưu artifact theo chính sách lưu trữ của dự án.

Ví dụ lệnh minh họa:

```bash
# Chạy test và xuất báo cáo JUnit XML
./scripts/run-tests.sh --report junit --output reports/junit.xml

# Xuất thêm log chi tiết khi dự án hỗ trợ
./scripts/collect-test-logs.sh --output reports/test-logs/
```

Tên script và tham số trên chỉ minh họa. Hãy thay bằng lệnh của framework và build tool thực tế. Cần kiểm tra mã thoát của test runner, xác nhận báo cáo tồn tại và bảo đảm bước publish vẫn chạy khi test thất bại.

### Vì sao phải lưu báo cáo kể cả khi job thất bại?

Nếu bước tải artifact chỉ chạy khi toàn bộ job thành công, báo cáo quan trọng nhất có thể biến mất đúng lúc cần điều tra. Pipeline nên có bước thu thập kết quả chạy theo điều kiện luôn thực hiện hoặc cơ chế tương đương của hệ thống CI.

Tuy nhiên, bước publish báo cáo không được làm che khuất kết quả test. Nếu test thất bại, trạng thái job hoặc check tương ứng vẫn phải phản ánh thất bại theo chính sách của dự án. Việc upload artifact thành công chỉ xác nhận bằng chứng đã được lưu.

### Liên kết báo cáo với commit và pull request

Mỗi báo cáo cần gắn với ít nhất:

- Repository và nhánh.
- Commit SHA được kiểm tra.
- Pull request hoặc merge request liên quan.
- Pipeline run ID và job ID.
- Thời điểm chạy và phiên bản cấu hình.

Nếu pull request có nhiều commit hoặc pipeline chạy lại, người xem cần phân biệt kết quả của từng lần. Không hiển thị báo cáo cũ như kết quả mới nhất nếu commit đã thay đổi.

## 6. Đọc và điều tra một ca thất bại

Khi nhận thông báo test thất bại, nên đi từ thông tin có thể truy nguyên tới nguyên nhân cụ thể:

### Bước 1: Xác nhận đúng lần chạy

Kiểm tra repository, commit SHA, branch, pull request, pipeline run ID và môi trường. Điều này ngăn việc điều tra nhầm kết quả của một commit cũ.

### Bước 2: Xác định ca và loại thất bại

Đọc tên test, suite, trạng thái, thời lượng và assertion message. Phân biệt assertion failure với exception, timeout, lỗi setup/teardown hoặc lỗi hạ tầng.

### Bước 3: Đọc expected, actual và stack trace

Xác định điều kiện kiểm thử muốn xác minh, kết quả thực tế và vị trí phát sinh lỗi. Stack trace thường chỉ ra nơi exception được ném ra, nhưng nguyên nhân có thể nằm ở dữ liệu đầu vào hoặc một thành phần được gọi trước đó.

### Bước 4: Đối chiếu log và artifact

Tìm log tại cùng khoảng thời gian, correlation ID, request ID hoặc trace liên quan. Với test UI, xem screenshot và browser trace. Với test tích hợp, kiểm tra trạng thái dịch vụ phụ thuộc và dữ liệu test.

### Bước 5: Tái hiện trong điều kiện tương đương

Chạy lại đúng test trên cùng commit, runtime, dependency và cấu hình. Nếu test phụ thuộc vào thứ tự hoặc dữ liệu ngẫu nhiên, ghi lại seed, dữ liệu đầu vào và thứ tự chạy khi công cụ hỗ trợ.

### Bước 6: Xác minh bản sửa

Sau khi sửa, chạy lại ca thất bại, nhóm test liên quan và bộ kiểm thử cần thiết. Sau đó chạy lại inspection trên commit mới để bảo đảm báo cáo, coverage và Quality Gate phản ánh cùng phiên bản mã.

## 7. Phân biệt lỗi sản phẩm, lỗi kiểm thử và lỗi môi trường

Không phải mọi ca thất bại đều chứng minh ứng dụng có bug. Cần phân loại nguyên nhân trước khi giao việc hoặc thay đổi Quality Gate.

| Loại vấn đề | Dấu hiệu thường gặp | Hướng điều tra |
|---|---|---|
| Lỗi sản phẩm | Kết quả thực tế vi phạm yêu cầu hoặc hợp đồng chức năng | Tái hiện, xác định nguyên nhân trong mã và bổ sung test hồi quy |
| Lỗi trong test | Assertion sai, fixture không phù hợp, dữ liệu chuẩn bị sai hoặc test giả định sai | Review mục đích test, setup và dữ liệu; sửa test khi bằng chứng cho thấy test sai |
| Test không ổn định (flaky) | Cùng commit và điều kiện tương tự nhưng kết quả lúc đạt lúc thất bại | Kiểm tra race condition, phụ thuộc thời gian, thứ tự chạy, tài nguyên dùng chung và dữ liệu ngoài |
| Lỗi môi trường/hạ tầng | Không kết nối được service, runner thiếu tài nguyên, dependency không tải được | Kiểm tra runner, mạng, service, registry và cấu hình CI |
| Timeout hoặc hiệu năng | Ca chạy vượt giới hạn hoặc tăng thời gian bất thường | Xem trace, thời gian chờ, lock, truy vấn và tải hệ thống |

### Xử lý flaky test

Flaky test làm giảm niềm tin vào pipeline vì cùng một thay đổi có thể cho kết quả khác nhau. Khi gặp hiện tượng này:

- Lưu cả kết quả lần chạy đầu và các lần retry.
- Ghi nhận commit, môi trường, seed, thời gian và thứ tự thực thi.
- Tìm nguyên nhân như phụ thuộc thời gian, race condition, chia sẻ trạng thái hoặc gọi dịch vụ bên ngoài không ổn định.
- Tạo công việc sửa test và giao người chịu trách nhiệm.
- Nếu cần tạm thời quarantine, ghi lý do, phạm vi, người phụ trách và thời hạn xem xét.

Retry có thể giúp xác định tính không ổn định, nhưng không nên xóa dấu vết lần thất bại đầu tiên hoặc coi lần retry thành công là bằng chứng rằng vấn đề đã được giải quyết. Chính sách merge cần nêu rõ cách xử lý test flaky và các ca bị quarantine.

## 8. Quan hệ giữa test report, coverage report và báo cáo phân tích mã

Các báo cáo này cung cấp những loại bằng chứng khác nhau:

| Nguồn bằng chứng | Trả lời câu hỏi | Không tự chứng minh được |
|---|---|---|
| Test report | Ca nào đã chạy và kết quả ra sao? | Toàn bộ yêu cầu nghiệp vụ đã được kiểm thử |
| Failure details và logs | Ca nào thất bại, thất bại ở đâu và có dấu vết gì? | Nguyên nhân gốc luôn nằm tại dòng được nêu trong stack trace |
| Coverage report | Phần mã nào đã được thực thi bởi test? | Assertion đúng hoặc mọi trường hợp quan trọng đã được xác minh |
| Static analysis report | Có mẫu mã hoặc vấn đề nào vi phạm rule? | Chức năng chạy đúng trong mọi tình huống |
| Quality Gate | Các điều kiện chất lượng được cấu hình có đạt không? | Phần mềm không còn lỗi hoặc không có rủi ro vận hành |

Trong Continuous Inspection, các nguồn này bổ sung cho nhau. Test report cho biết tính đúng đắn theo các kịch bản đã chạy; coverage chỉ ra phần mã chưa được thực thi; static analysis phát hiện các mẫu mã có rủi ro; Quality Gate tổng hợp một số điều kiện thành quyết định chấp nhận.

Một pull request có thể có coverage đạt nhưng test thất bại. Nó cũng có thể có toàn bộ test đạt nhưng Quality Gate thất bại do code smell hoặc duplication. Nhóm cần xem tất cả kết quả liên quan trước khi quyết định merge.

## 9. Lưu trữ và chia sẻ bằng chứng an toàn

Báo cáo kiểm thử có thể chứa đường dẫn nội bộ, dữ liệu đầu vào, payload, log ứng dụng hoặc thông tin nhận diện người dùng. Cần xác định ai được xem, artifact được giữ bao lâu và cách xóa dữ liệu hết hạn.

Các nguyên tắc nên áp dụng:

- Lưu báo cáo theo repository, commit SHA và pipeline run ID.
- Giữ báo cáo máy đọc được cùng với giao diện tóm tắt cho người review.
- Đặt thời hạn lưu trữ phù hợp với vòng đời điều tra và chính sách tổ chức.
- Hạn chế quyền truy cập log, screenshot, trace và dump có thể chứa dữ liệu nhạy cảm.
- Che hoặc loại bỏ token, mật khẩu, cookie, thông tin cá nhân và dữ liệu khách hàng.
- Không lưu toàn bộ environment variables hoặc request payload nếu không cần thiết.
- Kiểm tra dung lượng artifact; tránh đính kèm file dump lớn không có giá trị điều tra.
- Giữ liên kết từ pull request tới báo cáo gốc để người review có thể truy xuất bằng chứng.

Nếu cần lưu dữ liệu kiểm thử có thể nhận diện người thật, hãy dùng dữ liệu giả lập hoặc dữ liệu đã được khử định danh theo chính sách. Việc đính kèm screenshot hoặc log phải tuân theo cùng yêu cầu bảo vệ dữ liệu như mã nguồn và artifact của dự án.

## 10. Theo dõi chất lượng của bộ kiểm thử

Ngoài số lượng test pass/fail, nhóm có thể theo dõi một số chỉ số để cải thiện độ tin cậy:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Failure rate | Tỷ lệ ca thất bại trong các lần chạy | Nhận diện xu hướng lỗi, nhưng cần tách lỗi sản phẩm và lỗi hạ tầng |
| Flaky rate | Tỷ lệ ca có kết quả không nhất quán giữa các lần chạy tương đương | Xác định bộ test cần điều tra và ổn định |
| Test duration | Thời gian thực thi từng ca hoặc suite | Tìm test chậm, timeout và điểm nghẽn |
| Time to diagnose | Thời gian từ khi có thất bại tới khi xác định nguyên nhân | Đánh giá chất lượng log, báo cáo và khả năng truy nguyên |
| Retry rate | Tần suất phải chạy lại test | Nhận diện sự bất ổn; không dùng retry để che lỗi |
| Skipped test count | Số ca bị bỏ qua | Kiểm tra các vùng chức năng đang thiếu xác minh |

Không nên dùng một tỷ lệ pass duy nhất để kết luận bộ kiểm thử tốt. Tỷ lệ có thể cao vì test quan trọng bị bỏ qua hoặc suite không bao phủ các tình huống rủi ro. Hãy xem xu hướng cùng phạm vi test, độ ổn định, thời gian thực thi và chất lượng assertion.

## 11. Checklist cho báo cáo kiểm thử có thể hành động

- [ ] Báo cáo được tạo tự động từ test runner.
- [ ] Kết quả có trạng thái tổng quan và chi tiết từng ca.
- [ ] Ca thất bại có test ID, thông báo, expected/actual và stack trace phù hợp.
- [ ] Báo cáo được liên kết với repository, commit SHA, pull request và run ID.
- [ ] Môi trường, phiên bản công cụ và cấu hình cần thiết có thể truy nguyên.
- [ ] Log và artifact được thu thập kể cả khi test thất bại.
- [ ] Lỗi test được phân biệt với lỗi runner, dependency hoặc môi trường.
- [ ] Retry và flaky test giữ lại lịch sử lần chạy đầu.
- [ ] Báo cáo và log được làm sạch dữ liệu nhạy cảm, có quyền truy cập và thời hạn lưu trữ phù hợp.
- [ ] Sau khi sửa, test được chạy lại và kết quả được xác nhận trên commit mới.

## Kết luận

Báo cáo kiểm thử là bằng chứng về những gì đã được thực thi và kết quả của từng ca. Khi một ca thất bại, test ID, expected/actual, stack trace, log, môi trường và liên kết commit giúp nhóm tái hiện và xác định nguyên nhân. CI cần lưu báo cáo ngay cả khi job thất bại, gắn kết quả với đúng phiên bản mã và bảo vệ dữ liệu trong artifact.

Kết hợp test report với coverage, static analysis và Quality Gate giúp Continuous Inspection đưa ra đánh giá có căn cứ. Nhóm có thể xác định lỗi sản phẩm, sửa test không chính xác, ổn định các ca flaky và cải thiện chất lượng mã dựa trên bằng chứng có thể truy nguyên.

