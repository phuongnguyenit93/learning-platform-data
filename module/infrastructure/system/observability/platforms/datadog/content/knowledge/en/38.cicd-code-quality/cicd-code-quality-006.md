# Phát hiện flaky tests và kiểm thử làm chậm pipeline

Một pipeline thất bại rồi thành công sau khi chạy lại có thể làm đội mất niềm tin vào kiểm thử. Một bộ test luôn thành công nhưng kéo dài thời gian phản hồi cũng làm chậm phát triển. Hai vấn đề này liên quan nhưng cần được đo và xử lý theo cách khác nhau.

Flaky test trong Datadog là test có cả kết quả pass và fail qua nhiều lần chạy trên cùng commit. Đây là dấu hiệu kết quả kiểm thử không ổn định, chưa tự xác định lỗi nằm ở test, ứng dụng hay môi trường. [Working with Flaky Tests](https://docs.datadoghq.com/tests/flaky_tests/).

Bài học này hướng dẫn dùng dữ liệu test và pipeline để tìm test không ổn định, xác định test chậm có tác động thực tế, rồi kiểm chứng cách xử lý. Các bảng số liệu và tên test đều là ví dụ giả định phục vụ học tập.

## 1. Phân biệt ba loại vấn đề trước khi điều tra

| Vấn đề | Biểu hiện | Câu hỏi cần trả lời |
| --- | --- | --- |
| Lỗi ổn định | Cùng điều kiện, test lặp lại đều fail | Có regression hoặc kỳ vọng sai nào? |
| Flaky test | Cùng commit có pass và fail | Điều kiện nào làm kết quả thay đổi? |
| Test chậm | Thời gian cao hoặc tăng so với baseline | Phần nào mất thời gian và có làm chậm pipeline không? |

Một test có thể vừa chậm vừa flaky. Ví dụ, test chờ một tác vụ bất đồng bộ có lúc hoàn tất trong hai giây, có lúc timeout sau ba mươi giây. Retry khiến nó thường kết thúc bằng pass nhưng pipeline vẫn tốn nhiều thời gian.

Ngược lại, một test luôn mất hai phút có thể đang kiểm tra một hành trình cần thiết. Chậm không mặc nhiên là sai; cần so với mục đích và ngân sách thời gian của luồng CI.

Bắt đầu bằng phát biểu có phạm vi:

> Test xác nhận hoàn tất đơn hàng có pass và fail ở cùng commit trong cấu hình Linux/JDK đã chọn. Các lần fail chủ yếu timeout khi chờ sự kiện. Cần tìm điều kiện gây bất ổn và đo phần thời gian retry tạo thêm.

Phát biểu này có thể kiểm tra. “Test suite không đáng tin” quá rộng để chọn bước xử lý.

## 2. Xác nhận đã có dữ liệu ở mức test

Pipeline Visibility cho biết workflow hoặc job đã diễn ra thế nào. Để nhận diện test case cụ thể, cần dữ liệu kiểm thử phù hợp với ngôn ngữ, framework và môi trường.

Với Java, Datadog có hướng dẫn tương thích và setup theo framework/build system. Auto-instrumentation trên CI executor không tự áp dụng cho tests trong một container riêng. [Java Tests](https://docs.datadoghq.com/tests/setup/java/).

Trước khi đọc danh sách flaky tests, xác nhận:

- Test service và repository đúng.
- Có test runs của commit cần điều tra.
- Có tên suite và test phù hợp nguồn.
- Có trạng thái và duration ở mức cần phân tích.
- Metadata branch, commit và cấu hình đủ để so sánh.
- Biết retries do framework, công cụ Datadog hay job rerun tạo ra.

Nếu chỉ thấy job `integration-tests` thất bại mà không có test case, chưa đủ dữ liệu để nói test nào flaky. Có thể bắt đầu từ báo cáo test hoặc log của job, nhưng cần ghi rõ giới hạn này.

Không bật thêm toàn bộ logs hoặc tăng sampling của mọi nguồn chỉ vì chưa thấy một test. Trước hết kiểm tra tiến trình test nào được instrument, chạy ở đâu và dữ liệu có đến đúng tổ chức/site không.

## 3. Giữ danh tính test nhất quán

Hai lần chạy có cùng tên ngắn chưa chắc là cùng test. Một test tham số hóa có thể chạy với nhiều bộ dữ liệu hoặc cấu hình.

Một định danh điều tra nên có:

```text
Repository
Test service
Module
Suite
Tên test đầy đủ
Tham số/cấu hình có liên quan
Commit
Branch
Runtime và nền tảng cần so sánh
```

Ví dụ:

```text
Repository: checkout-service
Suite: OrderCompletionTest
Test: completes_order_after_inventory_event
Cấu hình: Linux / JDK đã chọn / database thử nghiệm
Tham số: phương thức thanh toán được xác định
Commit: SHA cụ thể
```

Các tên và cấu hình trên do bài học giả định. Trong dữ liệu thật, dùng những thuộc tính đã có và có ý nghĩa.

Đừng gộp một test pass trên Linux với test fail trên một hệ điều hành khác rồi bỏ qua chiều môi trường. Quan sát đó có thể chỉ ra vấn đề phụ thuộc nền tảng. Nó vẫn quan trọng nhưng cần được mô tả đúng.

Tương tự, nếu cùng tên test nhưng dữ liệu đầu vào thay đổi mỗi lần, ghi lại seed hoặc định danh bộ dữ liệu thích hợp để biết các lần chạy có thực sự so được không.

## 4. Tìm test runs trong Datadog

Mở Software Delivery → Test Optimization → Test Runs. Explorer hỗ trợ các mức Session, Module, Suite và Test, cùng facets như trạng thái, duration, test service và test full name. [Test Optimization Explorer](https://docs.datadoghq.com/tests/explorer/).

Một trình tự thực hành:

1. Chọn cửa sổ thời gian chứa những lần chạy cần điều tra.
2. Lọc đúng repository và test service.
3. Chọn mức Test khi cần tìm test case.
4. Thu hẹp theo commit hoặc branch đã xác nhận.
5. Xem cả pass và fail của cùng test.
6. Mở các lần chạy đại diện và liên kết về CI nguồn.

Đừng chỉ xem lần fail mới nhất. Flakiness nằm ở mối quan hệ giữa các kết quả. Cần biết lần pass diễn ra với điều kiện nào và có thay đổi gì giữa hai lần.

Cũng không dùng dữ liệu toàn lịch sử của mọi branch để kết luận một commit mới gây flaky. Tách rõ “đã biết có bất ổn trước đó” với “lần đầu được phát hiện trong phạm vi hiện tại”.

## 5. Từ tín hiệu flaky đến hồ sơ điều tra

Datadog phân biệt các nhãn Flaky, New Flaky và Known Flaky. Danh sách flaky có thông tin như first/last flaked, commits flaked, failure rate và duration để hỗ trợ ưu tiên. [Flaky test tags và thông tin ưu tiên](https://docs.datadoghq.com/tests/flaky_tests/).

Nhãn là điểm bắt đầu điều tra, không phải lời giải thích nguyên nhân. Đặc biệt:

- “New” là mới được phát hiện theo phạm vi và lịch sử có sẵn.
- “Known flaky” không chứng minh mọi failure tiếp theo đều vô hại.
- Test từng flaky vẫn có thể bắt một regression thật.
- Không có nhãn flaky không chứng minh test ổn định nếu chưa có đủ lần chạy.

Tạo hồ sơ ngắn:

```text
Test:
Commit và phạm vi:
Kết quả pass:
Kết quả fail:
Các lần retry hoặc rerun:
Loại lỗi:
Thời gian:
Khác biệt môi trường đã biết:
Giả thuyết:
Bước kiểm tra tiếp:
```

Nếu dữ liệu thiếu một chiều quan trọng, ghi “chưa xác nhận”. Không điền một cấu hình chung theo trí nhớ rồi coi mọi lần chạy đều dùng cấu hình đó.

## 6. Đọc chuỗi attempts thay vì chỉ kết quả cuối

Giả sử có 100 lần chạy logic của một test trên cùng commit và cùng cấu hình được chọn:

| Kết quả | Số lần |
| --- | ---: |
| Pass ngay lần đầu | 82 |
| Fail lần đầu | 18 |
| Trong 18 lần fail: retry một lần rồi pass | 15 |
| Trong 18 lần fail: retry một lần vẫn fail | 3 |

Đây là tập dữ liệu minh họa. Mỗi lần fail đầu được retry đúng một lần.

Có nhiều cách đếm, trả lời các câu hỏi khác nhau:

```text
Tỷ lệ fail lần đầu = 18 / 100 = 18%

Tỷ lệ thất bại cuối sau retry = 3 / 100 = 3%

Số attempts tổng cộng = 100 + 18 = 118

Số attempts fail = 18 + 3 = 21
Tỷ lệ fail theo attempts = 21 / 118 ≈ 17,8%
```

Nếu chỉ báo 3%, đội có thể bỏ qua 15 lần phải chạy thêm mới xanh. Nếu báo 17,8% mà không nói mẫu số là attempts, người đọc có thể tưởng gần 18% pipeline cuối cùng thất bại.

Với 15 chuỗi fail→pass, có bằng chứng kết quả thay đổi trong phạm vi đã chọn. Ba chuỗi fail→fail chưa đủ để kết luận test luôn fail; chúng chỉ chưa pass trong những attempts đó.

Một dashboard nên phân biệt ít nhất:

| Chỉ số | Mục đích |
| --- | --- |
| First-attempt failure rate | Độ ổn định của lần chạy đầu |
| Final failure rate | Kết quả sau chính sách retry |
| Số retry | Công việc bổ sung |
| Thời gian retry | Chi phí và độ trễ phát sinh |
| Test/commit có cả pass và fail | Bằng chứng bất ổn |

Tên chỉ số ở đây là quy ước phân tích của bài. Đối chiếu dữ liệu và metrics thực tế trước khi tạo dashboard.

## 7. Cùng commit chưa có nghĩa mọi điều kiện đều giống nhau

Commit giữ nguyên mã trong repository, nhưng hệ thống test còn phụ thuộc nhiều yếu tố:

| Yếu tố | Ví dụ cần kiểm tra |
| --- | --- |
| Dependency | Phiên bản hoặc dịch vụ bên ngoài thay đổi |
| Dữ liệu | Fixture dùng chung, dữ liệu tồn từ lần trước |
| Thứ tự | Test trước đó làm thay đổi state |
| Song song | Nhiều test tranh tài nguyên |
| Thời gian | Múi giờ, thời điểm sát nửa đêm, timeout |
| Randomness | Seed hoặc dữ liệu ngẫu nhiên |
| Runner | CPU, memory, IO, loại máy |
| Network | Độ trễ, lỗi kết nối, giới hạn phía dịch vụ |
| Cache | Trạng thái nóng/lạnh |
| Cấu hình | Flag, biến môi trường, locale |

Vì vậy, phát hiện flakiness là tìm tính không ổn định của kết quả; tìm nguyên nhân cần đối chiếu những điều kiện trên.

Không gán toàn bộ vấn đề cho “test code kém”. Một race condition trong ứng dụng có thể là lỗi thật được test bộc lộ. Một dependency dùng chung thiếu ổn định cũng có thể ảnh hưởng nhiều test cùng lúc.

Cách phân loại hữu ích:

```text
Test hoặc assertion chưa đúng.
Ứng dụng có hành vi không xác định.
Môi trường hoặc dependency không ổn định.
Cấu hình/metadata làm hai nhóm khác nhau bị gộp.
Chưa đủ bằng chứng để phân loại.
```

Phân loại giúp chọn chủ sở hữu, nhưng có thể cập nhật khi bằng chứng thay đổi.

## 8. Đặt hai lần pass và fail cạnh nhau

Chọn một cặp cùng test/commit/cấu hình quan trọng. So sánh:

| Dữ liệu | Lần pass | Lần fail | Câu hỏi |
| --- | --- | --- | --- |
| Assertion | Kỳ vọng đạt | Kỳ vọng nào không đạt? | Sai dữ liệu hay chưa có kết quả? |
| Duration | Theo nguồn | Theo nguồn | Fail có chạm timeout không? |
| Log | Mốc hoàn tất | Mốc lỗi cuối | Có thiếu sự kiện trung gian không? |
| Dependency | Phản hồi bình thường | Chậm/lỗi nếu có | Có cùng nguyên nhân ngoài test không? |
| Runner | Loại và tải | Loại và tải | Có khác biệt tài nguyên? |
| Thứ tự/parallelism | Theo run | Theo run | Có state dùng chung? |
| Dữ liệu/seed | Theo ghi nhận | Theo ghi nhận | Có tái hiện được trường hợp? |
| Retry | Không/có | Không/có | Mỗi attempt có dọn state không? |

Một mẫu log hoặc trace chỉ đại diện cho lần chạy cụ thể. Sau khi có giả thuyết, xem nó lặp lại trên nhiều lần fail và có vắng mặt phù hợp ở nhóm pass không.

Nếu test có kết nối đến service được instrument, trace có thể giúp phân biệt thời gian xử lý với chờ dependency. Nếu không có trace, dùng log mốc thời gian hoặc thông tin framework đã thu được. Không tự dựng đường thực thi chỉ từ tên test.

## 9. Tình huống: chờ bất đồng bộ bằng thời gian cố định

Giả sử test gửi yêu cầu tạo đơn rồi chờ 500 ms trước khi kiểm tra trạng thái:

```text
Tạo dữ liệu riêng cho test.
Gửi tác vụ.
Ngủ 500 ms.
Khẳng định tác vụ đã hoàn tất.
```

Trong môi trường ít tải, xử lý mất 200 ms. Khi runner hoặc dependency chậm, xử lý mất 800 ms. Test fail dù kết quả cuối có thể đúng.

Đổi thành ngủ năm giây có thể giảm fail nhưng tăng thời gian mọi lần chạy và vẫn không giải quyết được điều kiện hoàn tất.

Thiết kế thường phù hợp hơn:

```text
Tạo dữ liệu riêng cho test.
Gửi tác vụ và giữ định danh cần thiết.

Đến khi hết deadline:
    Đọc trạng thái liên quan đúng tác vụ.
    Nếu đạt trạng thái hoàn tất mong đợi:
        Kết thúc bước chờ.
    Nếu đạt trạng thái lỗi cuối:
        Fail với nguyên nhân và trạng thái.
    Chờ theo nhịp polling phù hợp.

Nếu hết deadline:
    Fail với trạng thái cuối quan sát được và bằng chứng cần thiết.
```

Đây là pseudocode về ý tưởng, không phải API của Datadog hoặc một test framework.

Deadline vẫn phải phản ánh yêu cầu cần kiểm tra. Nếu yêu cầu sản phẩm là hoàn tất dưới một giây, tăng deadline lên một phút chỉ để test pass có thể làm mất khả năng phát hiện lỗi hiệu năng.

Nếu cần kiểm thử tính đúng đắn và hiệu năng theo hai mục tiêu khác nhau, thiết kế tiêu chí riêng cho từng loại. Đừng âm thầm nới một assertion đang bảo vệ yêu cầu người dùng.

## 10. Tình huống: state dùng chung và thứ tự test

Hai test cùng dùng một tài khoản thử nghiệm hoặc một bản ghi database:

```text
Test A: thay đổi cấu hình tài khoản.
Test B: giả định tài khoản vẫn có cấu hình ban đầu.
```

B chạy riêng thì pass; chạy sau A thì fail. Retry B có thể pass nếu môi trường đã được reset hoặc thứ tự thay đổi.

Hướng kiểm tra:

1. Xác nhận dữ liệu được tạo và dọn ở mức nào.
2. Chạy trong cùng môi trường với thứ tự được ghi lại.
3. So run đơn lẻ và run cả suite.
4. Kiểm tra mức song song và namespace của dữ liệu.
5. Tìm thao tác chưa hoàn tất trước teardown.
6. Kiểm tra resource leak hoặc transaction chưa được xử lý đúng.

Hướng sửa phụ thuộc hệ thống, có thể gồm fixture riêng, state reset xác định hoặc tách tài nguyên theo test. Không mặc định chạy toàn bộ suite tuần tự là cách sửa cuối cùng: nó có thể giảm biểu hiện nhưng làm pipeline chậm đáng kể.

Nếu serialize là biện pháp tạm thời cần thiết, ghi rõ phạm vi, chủ sở hữu và chi phí thời gian để có kế hoạch xử lý nguyên nhân.

## 11. Tìm kiểm thử chậm theo nhiều thước đo

Test có duration cao nhất chưa chắc là ưu tiên cao nhất.

| Thước đo | Câu hỏi |
| --- | --- |
| Median duration | Một lần điển hình mất bao lâu? |
| Tail duration | Những lần chậm có vượt xa thông thường không? |
| Tổng thời gian test | Test tiêu tốn bao nhiêu công việc cộng dồn? |
| Tần suất chạy | Test xuất hiện trong bao nhiêu pipeline? |
| Retry time | Bất ổn tạo thêm công việc bao nhiêu? |
| Thời gian setup/teardown | Thời gian nằm ngoài thân test ở đâu? |
| Critical path | Test/job có kéo dài thời gian hoàn tất pipeline không? |
| Lượng tài nguyên | Thời gian máy và concurrency phải trả giá thế nào? |

Một test 40 giây chạy 1.000 lần có thể tiêu thụ nhiều hơn test 5 phút chạy vài lần. Nhưng test 5 phút có thể đang chặn mọi PR quan trọng. Cần phân biệt mục tiêu giảm chi phí máy với mục tiêu giảm thời gian phản hồi.

Trong Explorer, sử dụng duration và các góc nhìn tổng hợp phù hợp để tìm ứng viên, rồi mở test runs và pipeline nguồn. Không suy ra tổng thời gian pipeline bằng cách cộng tất cả test durations khi chúng chạy song song.

## 12. Tạo baseline có điều kiện tương đồng

Một baseline nên giữ những yếu tố có thể làm duration thay đổi:

```text
Test identity và tham số.
Runtime/OS.
Loại runner.
Số worker và mức song song.
Cấu hình dependency.
Trạng thái cache nếu có ý nghĩa.
Kiểu pipeline: PR, nightly hoặc release.
Đơn vị đếm: attempt đầu hay gồm retry.
```

Ví dụ giả định:

| Nhóm | Median | p95 | Số lần chạy | Diễn giải |
| --- | ---: | ---: | ---: | --- |
| Baseline cùng cấu hình | 1,8 s | 3,0 s | 500 | Mẫu tham chiếu |
| Sau thay đổi, cùng cấu hình | 4,5 s | 11,0 s | 480 | Có dấu hiệu regression |
| Nightly khác dữ liệu | 9,0 s | 18,0 s | 30 | Không so trực tiếp với PR |

Các phân vị phải được tính từ nguồn phân bố của nhóm đang xét. Không lấy trung bình các p95 của nhiều nhóm rồi gọi đó là p95 tổng.

Nếu một khoảng chỉ có vài test runs, ghi lượng mẫu. Nếu trước/sau thay đổi cả loại runner và mã test, không quy toàn bộ khác biệt cho commit mà chưa phân tách các yếu tố.

## 13. Đặt test chậm trong critical path của pipeline

Critical path là chuỗi jobs dài nhất quyết định thời gian thực thi pipeline. Datadog hỗ trợ các facets `@ci.on_critical_path` và `@ci.critical_path.exclusive_time` ở mức `ci_level:job` cho dữ liệu có hỗ trợ. [Identify CI Jobs on the Critical Path](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/).

Ví dụ pipeline giả định, bỏ qua thời gian xếp hàng và overhead để dễ tính:

```mermaid
flowchart LR
    B[Build: 2 phút] --> U[Unit tests: 6 phút]
    B --> I[Integration tests: 10 phút]
    B --> L[Lint: 3 phút]
    U --> P[Package: 1 phút]
    I --> P
    L --> P
```

Ba nhánh sau Build chạy song song. Package cần cả ba hoàn tất.

```text
Thời gian pipeline
= 2 + max(6, 10, 3) + 1
= 13 phút
```

Nếu giảm Unit tests từ sáu xuống ba phút, thời gian pipeline trong mô hình vẫn là 13 phút vì Integration tests còn mười phút.

Nếu giảm Integration tests từ mười xuống bảy phút:

```text
2 + max(6, 7, 3) + 1 = 10 phút
```

Đây là mức cải thiện ba phút trong mô hình. Tổng thời gian máy có thể thay đổi theo cách khác.

Khi một nhánh đã được rút ngắn, nhánh khác có thể trở thành critical path. Vì vậy, ưu tiên cần được cập nhật sau mỗi thay đổi thay vì cố tối ưu mãi một job ban đầu.

Datadog cũng mô tả exclusive time để thể hiện phần thời gian của job trên critical path không bị chồng bởi jobs chạy song song. Duration của job không đồng nghĩa toàn bộ phần đó đều chuyển thành mức giảm pipeline. [Critical path và exclusive time](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/).

## 14. Từ job chậm tìm về test và setup

Giả sử Integration tests trên critical path mất mười phút. Cần phân rã:

| Phần | Ví dụ câu hỏi |
| --- | --- |
| Chuẩn bị runner/container | Image pull hoặc khởi động có chậm không? |
| Dependency setup | Database hoặc broker thử nghiệm sẵn sàng khi nào? |
| Test discovery | Framework mất bao lâu tìm test? |
| Fixture | Dữ liệu được tạo lại ở mức test hay suite? |
| Test body | Test nào thực sự lâu? |
| Chờ bất đồng bộ | Đang chờ điều kiện nào? |
| Retry | Bao nhiêu lần test được chạy thêm? |
| Teardown/report | Dọn tài nguyên hoặc upload report có kéo dài job không? |

Nếu tổng test durations chỉ giải thích một phần nhỏ job, không tiếp tục sửa assertion như thể đó là toàn bộ vấn đề.

Một ví dụ:

```text
Job mất 10 phút.
Các tests chạy trong khoảng 4 phút wall-clock.
Dependency setup mất 4 phút.
Report và teardown mất 2 phút.
```

Trong trường hợp này, giảm một test từ 10 xuống 5 giây có thể không tạo ra cải thiện đáng kể. Hướng ưu tiên có thể là setup hoặc cách dùng fixture, nhưng vẫn cần xác nhận chúng có cần thiết và có thể thay đổi an toàn.

Nếu dùng shard, tìm shard chậm nhất và phân bố test trên từng shard. Một test dài có thể làm một shard trở thành đuôi cuối trong khi các runner khác đã rảnh.

Không tăng số shard chỉ từ tổng duration. Cần tính overhead khởi động, cạnh tranh dependency, queue time và chi phí concurrency.

## 15. Ưu tiên theo tác động thay vì chỉ theo nhãn

Một danh sách ứng viên giả định:

| Test hoặc nhóm | Dấu hiệu | Tác động nổi bật | Hướng ưu tiên |
| --- | --- | --- | --- |
| Order completion | Fail→pass và timeout | Retry làm chậm job trên critical path | Điều tra sớm cả ổn định và thời gian |
| Report export | Chạy lâu nhưng ổn định | Tốn tài nguyên, chạy ít | Đánh giá mục tiêu chi phí |
| Price rounding | Fail không thường xuyên | Bảo vệ tính đúng đắn quan trọng | Không hạ ưu tiên chỉ vì chạy nhanh |
| Image snapshot | Nhiều lỗi theo OS | Nhiễu khi trộn môi trường | Tách cấu hình và xem kỳ vọng |
| Fixture initialization | Setup dài cho nhiều test | Ảnh hưởng toàn suite | Tìm cơ hội giảm lặp nhưng giữ isolation |

Các chiều cần cân nhắc:

- Tần suất first-attempt failure.
- Số pipeline hoặc developer bị ảnh hưởng.
- Thời gian retry và thời gian phản hồi.
- Tầm quan trọng của hành vi đang được kiểm thử.
- Độ mới của vấn đề.
- Khả năng tái hiện và sửa.
- Chủ sở hữu rõ ràng.
- Giới hạn dữ liệu hiện có.

Không biến một công thức chấm điểm thành sự thật tuyệt đối. Có thể dùng thứ tự ưu tiên có giải thích: “Test này ảnh hưởng nhiều PR, nằm trong job chặn release và có bằng chứng timeout rõ nên được xử lý trước”.

Một test có tần suất flaky thấp nhưng bảo vệ thanh toán hoặc phân quyền vẫn cần được đánh giá theo ảnh hưởng chức năng.

## 16. Tính công việc phát sinh do retry

Trong ví dụ 100 lần chạy logic, có 18 attempts bổ sung. Nếu mỗi attempt đều mất ba giây, chưa tính setup và teardown:

```text
Công việc gốc = 100 × 3 = 300 giây
Công việc retry = 18 × 3 = 54 giây
Tổng công việc = 354 giây
```

Phần tăng là 18% theo thời gian thực thi test trong giả định đơn giản này.

Thực tế, fail có thể chạm timeout lâu hơn pass; retry cả job có thể chạy lại nhiều test đã thành công. Vì vậy, chi phí thực tế có thể khác đáng kể.

Phân biệt:

| Retry ở đâu | Có thể chạy lại |
| --- | --- |
| Test framework | Test hoặc cấu trúc do framework quy định |
| Công cụ test optimization | Test case theo khả năng hỗ trợ |
| CI job rerun | Các bước và tests thuộc job được chạy lại |
| Pipeline rerun | Nhiều jobs và setup liên quan |
| Lệnh thủ công | Phụ thuộc thao tác của người vận hành |

Nếu nhiều tầng retry cùng bật, tổng công việc có thể tăng theo cách khó thấy. Ghi cấu hình từng tầng trước khi phân tích “số lần test chạy”.

Chỉ số final pass tăng sau khi thêm retry không tự chứng minh chất lượng test tăng. Đối chiếu first-attempt failure, số attempts, thời gian và hành vi được kiểm thử.

## 17. Dùng Early Flake Detection để phát hiện sớm

Early Flake Detection chạy lại tests mới nhằm phát hiện bất ổn trước khi chúng vào default branch. Tính năng cần Test Optimization và cấu hình phù hợp ngôn ngữ/thư viện; có thể cấu hình ở phạm vi organization, repository hoặc test service theo hỗ trợ. [Early Flake Detection](https://docs.datadoghq.com/tests/flaky_tests/early_flake_detection/).

Khi dùng, xác định:

- Thế nào là “test mới” theo nhận diện thực tế.
- Test name và tham số có ổn định không.
- Mức hỗ trợ của framework.
- Những attempts nào do cơ chế phát hiện tạo ra.
- Ảnh hưởng tới thời gian job.
- Cách xử lý khi test bị phát hiện bất ổn.

Đổi tên một test có thể ảnh hưởng cách nối lịch sử. Khi refactor tên hoặc tham số hóa, giữ ghi chú về thay đổi định danh để người điều tra hiểu vì sao có một nhóm mới.

Nếu một test không bộc lộ lỗi trong các lần chạy phát hiện sớm, không suy ra test tuyệt đối ổn định. Một số vấn đề chỉ xuất hiện theo tải, thứ tự hoặc dependency hiếm gặp.

Tính năng phát hiện sớm giúp tăng cơ hội tìm lỗi; quy trình sửa vẫn cần bằng chứng về cơ chế và xác nhận sau sửa.

## 18. Dùng Auto Test Retries như biện pháp có mục tiêu

Auto Test Retries của Datadog chạy lại test fail tới giới hạn hoặc tới khi pass, nhằm giảm build thất bại do flaky tests. Setup và cấu hình phụ thuộc ngôn ngữ, phiên bản và framework. [Auto Test Retries](https://docs.datadoghq.com/tests/flaky_tests/auto_test_retries/).

Trước khi bật hoặc đổi chính sách:

1. Chọn phạm vi test service/repository.
2. Hiểu retry hiện có trong framework và CI.
3. Xác định giới hạn attempts.
4. Theo dõi first-attempt failure riêng.
5. Kiểm tra test có side effect cần isolation không.
6. Xác định ai chịu trách nhiệm sửa test.
7. Đo thời gian và công việc tăng thêm.

Không coi retry là một bản sửa. Nếu race condition hoặc dữ liệu dùng chung vẫn còn, test có thể tiếp tục bất ổn và làm mất khả năng phát hiện regression.

Nếu test kiểm tra giao dịch có tác dụng phụ, mỗi attempt cần có ngữ cảnh dữ liệu phù hợp. Việc retry mà không hiểu state có thể tạo ra kết quả khó diễn giải hoặc làm lần chạy sau phụ thuộc lần trước.

Một chính sách có thể nói:

> Retry có giới hạn để giảm tác động tạm thời; mọi test đã xác định bất ổn vẫn có owner và việc sửa. Dashboard giữ riêng lỗi lần đầu và kết quả cuối.

Đó là quy ước của đội, không phải một mặc định tự được áp dụng khi bật tính năng.

## 19. Phân biệt quarantine, disable và fixed

Flaky Management của Datadog có các trạng thái Active, Quarantined, Disabled và Fixed. Quarantined giữ test chạy nhưng failure không làm hỏng trạng thái CI; Disabled bỏ qua test. Các thao tác trạng thái có yêu cầu tương thích thư viện theo ngôn ngữ. [Flaky Management](https://docs.datadoghq.com/tests/flaky_management/).

Ba quyết định có ý nghĩa khác nhau:

| Quyết định | Mục đích | Điều cần theo dõi |
| --- | --- | --- |
| Quarantine | Giảm việc test không ổn định chặn pipeline | Test vẫn còn chạy, lỗi và độ bao phủ còn giá trị gì? |
| Disable | Tạm hoặc lâu dài không thực thi test | Khoảng trống kiểm thử được bù thế nào? |
| Fixed | Ghi nhận vấn đề đã được xử lý theo tiêu chí | Có bằng chứng trước/sau và tái diễn không? |

Nếu đội quyết định quarantine, ghi rõ:

```text
Test và cấu hình:
Bằng chứng bất ổn:
Hành vi được bảo vệ:
Lý do giảm tác động:
Owner:
Việc sửa:
Thời điểm xem lại:
Điều kiện đưa trở lại vai trò chặn CI:
```

Quarantine không nên khiến test biến mất khỏi mọi báo cáo. Nếu không còn ai xem lỗi của nó, cơ chế này dễ trở thành bỏ kiểm thử ngầm.

Disable cũng không tạo bằng chứng đã sửa. Một test không chạy sẽ không cung cấp quan sát pass/fail mới. Không dùng “không còn fail sau disable” làm tiêu chí thành công.

## 20. Sửa nguyên nhân với tiêu chí giữ nguyên ý nghĩa kiểm thử

Một số hướng sửa thường gặp:

| Bằng chứng nguyên nhân | Hướng sửa có thể phù hợp |
| --- | --- |
| Chờ thời gian cố định | Chờ điều kiện đúng với deadline có ý nghĩa |
| Dữ liệu dùng chung | Fixture riêng và reset xác định |
| Thứ tự collection không được bảo đảm | Assertion phản ánh đúng quy ước thứ tự hoặc tập giá trị |
| Thời gian/múi giờ | Clock được kiểm soát và kỳ vọng rõ |
| Random input không tái hiện | Ghi seed và bảo đảm dữ liệu hợp lệ theo test |
| Dependency ngoài không ổn định | Chọn lớp test và dependency strategy phù hợp |
| Rò rỉ resource | Dọn tài nguyên và xác nhận vòng đời |
| Race condition thực trong ứng dụng | Sửa đồng bộ hoặc mô hình state của ứng dụng |

Bảng là hướng phân tích, không phải quy tắc sửa tự động. Một assertion so thứ tự có thể hoàn toàn đúng nếu sản phẩm cam kết thứ tự đó. Sửa thành so tập hợp trong trường hợp này sẽ làm mất kiểm tra cần thiết.

Tương tự, thay một dependency thật bằng mock có thể phù hợp unit test nhưng làm mất giá trị của integration test nếu mục tiêu vốn là kiểm tra giao tiếp thật.

Trước khi sửa, viết:

```text
Hành vi mà test cần bảo vệ:
Điều kiện làm test fail hiện tại:
Phần nào là sai giả định:
Thay đổi dự kiến:
Điều gì vẫn phải fail nếu ứng dụng có regression:
```

Câu cuối giúp tránh cách “sửa” bằng xóa assertion, bỏ test hoặc tăng timeout vô hạn.

## 21. Giảm thời gian mà không che vấn đề ổn định

Các hướng tối ưu cần được kiểm chứng:

- Giảm setup lặp lại khi vẫn giữ isolation.
- Phân bố shard theo workload thực thay vì chỉ số test.
- Loại bỏ chờ cố định không có ý nghĩa.
- Tạo dữ liệu thử nhỏ nhưng vẫn bao phủ điều kiện cần kiểm tra.
- Kiểm tra cache đúng mục tiêu.
- Tách loại test để phản hồi phù hợp quy trình.
- Xử lý dependency hoặc runner bottleneck đã xác nhận.

Không tăng parallelism vô hạn. Nếu nhiều test dùng chung database, thêm worker có thể tăng lock contention, timeout và flakiness.

Không giảm thời gian bằng cách bỏ các trường hợp biên quan trọng mà không có quyết định rõ về độ bao phủ. Mục tiêu là phản hồi nhanh hơn với khả năng phát hiện lỗi vẫn phù hợp.

Khi đổi fixture dùng chung để tiết kiệm setup, kiểm tra nguy cơ order dependency mới. Một tối ưu thời gian có thể tạo ra loại flaky test mà trước đó chưa có.

Đo cả hai trục sau thay đổi:

```text
Độ tin cậy:
first-attempt failure, lỗi theo cấu hình, kết quả tái hiện.

Hiệu năng:
test duration, job wall-clock, critical path và tổng công việc.
```

## 22. Xác minh bản sửa với bằng chứng trước và sau

Một kế hoạch xác minh nên giữ:

1. Commit trước và sau.
2. Test identity/cấu hình tương ứng.
3. Mẫu pass/fail trước sửa.
4. Cơ chế đã được tái hiện hoặc bằng chứng mạnh nhất.
5. Số lần chạy sau sửa và điều kiện chạy.
6. Trạng thái retry và quarantine.
7. Duration và tác động pipeline.
8. Kiểm tra hành vi được bảo vệ vẫn có ý nghĩa.

Ví dụ:

```text
Trước:
Test fail khi hoàn tất tác vụ vượt 500 ms.
Có fail→pass trên cùng commit.
Một số attempts fail do kiểm tra trước khi trạng thái hoàn tất.

Thay đổi:
Chờ đúng điều kiện với deadline theo yêu cầu kiểm thử.
Dữ liệu mỗi test được tách riêng.
Giữ assertion về kết quả cuối.

Sau:
Ghi số lần chạy ở cấu hình đã chọn.
Ghi first-attempt failures, attempts bổ sung và duration.
Kiểm tra lại trong toàn suite và mức parallelism có liên quan.
```

Không chỉ chạy riêng một test rồi kết luận đã sửa order dependency. Nếu nguyên nhân xuất hiện khi chạy cùng suite, xác minh trong bối cảnh đó.

Cũng không chỉ xem final pass khi retry vẫn bật. Cần biết lần đầu có còn fail và kết quả được cứu nhờ retry hay không.

## 23. Diễn giải “không còn lỗi” theo lượng dữ liệu

Không có số lần chạy hữu hạn nào chứng minh test tuyệt đối không bao giờ flaky. Mục tiêu là có bằng chứng phù hợp cơ chế và mức rủi ro.

Minh họa toán học: nếu giả định mỗi lần chạy độc lập có xác suất fail 5%, xác suất không thấy fail trong 30 lần là:

```text
(1 − 0,05)^30 ≈ 21,5%
```

Đây là ví dụ về giới hạn mẫu, không phải ước lượng xác suất lỗi thật của một test.

Nếu 30 lần sau sửa đều pass, có thể ghi:

> Chưa thấy failure trong 30 lần chạy ở cấu hình được nêu. Giả thuyết chờ bất đồng bộ đã được xử lý và đã kiểm tra lại trong suite; tiếp tục theo dõi các điều kiện chưa bao phủ.

Câu này mạnh hơn một lời hứa tuyệt đối vì nó cho biết điều đã kiểm tra.

Giá trị của bản sửa còn đến từ việc cơ chế đã được hiểu và assertion vẫn bảo vệ đúng hành vi. Nhiều lần chạy may mắn không thay thế cho một giải thích nguyên nhân có thể kiểm chứng.

## 24. Theo dõi xu hướng để giữ niềm tin vào CI

Một bộ báo cáo của đội có thể gồm:

| Nhóm | Chỉ số gợi ý |
| --- | --- |
| Độ ổn định | First-attempt failure, test có pass/fail cùng commit |
| Kết quả cuối | Final failure theo chính sách retry |
| Công việc bổ sung | Attempts và thời gian retry |
| Hiệu năng | Median/tail duration, job trên critical path |
| Quản lý | Test có owner, trạng thái và thời điểm xem lại |
| Khắc phục | Thời gian từ phát hiện đến sửa được xác nhận |
| Độ bao phủ | Test bị quarantine/disable và hành vi liên quan |

Các chỉ số là đề xuất phân tích; sử dụng trường và dữ liệu thực tế để triển khai.

Chọn tag có mục đích như repository, test service, cấu hình hoặc team. Không thêm log lỗi đầy đủ hay dữ liệu khách hàng vào tag để tìm kiếm cho tiện.

Nếu chỉ số flaky giảm vì tests bị disable hoặc dữ liệu ngừng gửi, đó không phải cải thiện độ tin cậy đã xác minh. Cần xem số tests được chạy, dữ liệu mới và thay đổi chính sách cùng lúc.

Nếu thời gian pipeline giảm nhờ bỏ retry trong khi final failure tăng, đội cần đánh giá tradeoff dựa trên hành vi thực tế, không chỉ một biểu đồ duration.

## 25. Tình huống tổng hợp: test vừa flaky vừa kéo dài PR

Một đội có pipeline theo sơ đồ ở trên. Integration tests mất mười phút và nằm trên critical path. Test `completes_order_after_inventory_event` có nhiều attempts fail→pass.

Hồ sơ điều tra giả định:

| Quan sát | Cách diễn giải ban đầu |
| --- | --- |
| Lỗi thường chạm deadline chờ ngắn | Có thể kiểm tra trạng thái quá sớm |
| Run riêng ít lỗi hơn run cả suite | Cần xem tải và state dùng chung |
| Retry làm final failure thấp | Chưa giải quyết lỗi lần đầu |
| Fixture cùng một tài khoản | Có khả năng giao thoa giữa tests |
| Job chặn Package | Cải thiện ở đây có thể giảm thời gian phản hồi |

Đội kiểm tra thêm và xác nhận test vừa dùng delay cố định vừa chia sẻ dữ liệu. Thay đổi được chọn là tách dữ liệu và chờ đúng điều kiện với deadline có ý nghĩa.

Kết quả cần đo sau sửa:

- Lỗi lần đầu có giảm không?
- Có còn fail theo thứ tự hoặc parallelism không?
- Số attempts bổ sung có giảm không?
- Duration của test và job có thay đổi thế nào?
- Critical path mới thuộc job nào?
- Assertion có còn bắt được trường hợp tác vụ không hoàn tất không?

Không ghi “đã sửa flaky” chỉ vì pipeline đầu tiên sau thay đổi xanh. Ghi kết quả thực tế cùng phạm vi đã kiểm tra.

Nếu job giảm còn bảy phút, pipeline trong mô hình giảm từ 13 xuống mười phút. Nếu queue time ở CI vẫn tăng, thời gian phản hồi người dùng có thể cải thiện ít hơn ba phút; cần đối chiếu thời gian đầu-cuối ngoài mô hình thực thi.

## 26. Bài thực hành trên dữ liệu có sẵn

Không cần tạo sự cố sản xuất hoặc làm test ngẫu nhiên chỉ để có nhãn flaky. Có thể dùng dữ liệu lịch sử hoặc repository học tập được phép sử dụng.

### Bước 1: Chọn phạm vi

Ghi repository, test service, commit/branch và cấu hình cần phân tích. Xác nhận có test-level data.

### Bước 2: Chọn hai ứng viên

Một test nghi flaky và một test hoặc nhóm chậm. Chúng có thể là cùng một đối tượng.

### Bước 3: Lập chuỗi attempts

Liệt kê kết quả đầu, retry và kết quả cuối. Ghi rõ đơn vị đếm và nguồn tạo retry.

### Bước 4: So cặp pass/fail

Chọn cùng commit và cấu hình phù hợp. Đối chiếu assertion, duration, log, dependency, runner và dữ liệu.

### Bước 5: Tìm tác động thời gian

Tìm job chứa test và quan hệ phụ thuộc. Xác định critical path nếu dữ liệu hỗ trợ hoặc vẽ đồ thị đơn giản từ pipeline nguồn.

### Bước 6: Đặt giả thuyết và bước phân biệt

Ví dụ: delay cố định, order dependency, tài nguyên hoặc regression thật. Với mỗi giả thuyết, nêu quan sát có thể làm nó mạnh lên hoặc yếu đi.

### Bước 7: Đề xuất xử lý

Tách biện pháp tạm thời như retry/quarantine với bản sửa nguyên nhân. Ghi tác động tới độ bao phủ và thời gian.

### Bước 8: Viết kế hoạch xác minh

Nêu số liệu cần so, cấu hình phải giữ, ngữ cảnh suite và tiêu chí assertion còn hiệu lực. Nếu chưa sửa mã, kết quả bài thực hành vẫn có thể là hồ sơ đủ rõ để chủ sở hữu tiếp tục.

Sản phẩm gồm bảng attempts, cặp bằng chứng pass/fail, sơ đồ pipeline, thứ tự ưu tiên và kế hoạch xác minh.

## 27. Các bẫy cần tránh khi kết luận

| Cách kết luận | Điều cần sửa |
| --- | --- |
| “Chạy lại pass nên lỗi không quan trọng” | Có bất ổn cần tìm cơ chế; có thể là lỗi ứng dụng thật |
| “Known flaky thì mọi fail đều bỏ qua được” | Test vẫn có thể bắt regression mới |
| “Cùng tên là cùng test” | Kiểm tra suite, tham số và cấu hình |
| “Flaky nghĩa là code test sai” | Xem cả ứng dụng, dependency và môi trường |
| “Test lâu nhất phải sửa đầu tiên” | Xem tần suất, critical path và mục tiêu tối ưu |
| “Cộng mọi test duration là thời gian pipeline” | Xét parallelism, setup, queue và phụ thuộc |
| “Retry giảm failure rate nên test tốt hơn” | Giữ chỉ số lỗi lần đầu và công việc bổ sung |
| “Quarantine là đã sửa” | Đây là thay đổi vai trò chặn CI, cần owner và việc sửa |
| “Disable xong không còn lỗi” | Test không chạy thì thiếu bằng chứng mới |
| “Tăng sleep/timeout là đủ” | Giữ yêu cầu hiệu năng và điều kiện hoàn tất có ý nghĩa |
| “Một lần chạy riêng đủ xác nhận” | Kiểm tra bối cảnh gây lỗi như suite và song song |
| “Không thấy flaky mới là CI đáng tin” | Xác nhận độ bao phủ và dữ liệu vẫn được thu |

Một quy trình tốt giúp đội đọc đúng kết quả kiểm thử: biết thất bại nào ổn định, bất ổn nào còn tồn tại và phần thời gian nào thực sự chặn phản hồi. Datadog cung cấp dữ liệu để tìm và theo dõi vấn đề; việc xác nhận nguyên nhân, giữ ý nghĩa kiểm thử và đo tác động sau sửa làm cho dữ liệu đó trở thành quyết định có căn cứ.
