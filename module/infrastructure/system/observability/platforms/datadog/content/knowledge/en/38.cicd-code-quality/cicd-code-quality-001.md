# CI/CD Optimization và quan hệ với CI Visibility, Test Optimization

Một pipeline chậm có thể do thiếu runner, tải dependency, một job trên critical path hoặc vài test lặp lại nhiều lần. Một pipeline đỏ cũng có thể do checkout mã, lỗi môi trường, build thất bại hoặc lỗi kiểm thử. Cần nhìn đúng lớp dữ liệu trước khi chọn cách tối ưu.

Bài học thuộc chương **CI/CD và chất lượng mã**, giải thích vị trí của Datadog CI/CD Optimization, quan hệ với CI Visibility và Test Optimization, cùng cách nối dữ liệu để điều tra. Các pipeline, repository, thời lượng và test bên dưới đều tự dựng cho lab. Bài viết không kết nối tài khoản, chỉnh workflow, chạy test hoặc bật cơ chế bỏ qua test thật.

## 1. CI/CD Optimization là trải nghiệm hợp nhất

Theo tài liệu hiện hành, CI/CD Optimization hợp nhất trải nghiệm CI Visibility và Test Optimization trong một giao diện, từ pipeline execution tới từng test run. Các khả năng cốt lõi của hai phần vẫn được giữ trong trải nghiệm chung. [Tài liệu CI/CD Optimization](https://docs.datadoghq.com/cicd/)

Có thể hiểu mối quan hệ theo câu hỏi:

| Phần | Góc nhìn chính | Câu hỏi tiêu biểu |
|---|---|---|
| CI/CD Optimization | Kết nối việc quan sát và cải thiện CI/CD | Vấn đề phản hồi nằm ở pipeline, job hay test? |
| CI Visibility | Execution của pipeline và các thành phần | Job nào lỗi, chờ hoặc kéo dài đường hoàn tất? |
| Test Optimization | Kết quả và hành vi kiểm thử | Test nào lỗi, chậm, flaky hoặc cần được chọn chạy? |

Bảng là cách tổ chức tư duy của bài học. Giao diện chung không làm mọi dữ liệu tự xuất hiện và không biến các khả năng thành một công tắc duy nhất.

Trong tài liệu hoặc giao diện cũ, người học có thể vẫn gặp tên CI Visibility, CI Pipeline Visibility hoặc Test Optimization. Cần đối chiếu với khả năng đang cấu hình thay vì mặc định đó là ba hệ thống không liên quan.

Tên “Optimization” cũng không có nghĩa Datadog tự viết lại toàn bộ pipeline. Nhiều cải thiện bắt đầu từ bằng chứng, sau đó nhóm thay cách tổ chức job, runner, cache, test hoặc quy trình theo chính sách của mình.

## 2. CI Visibility quan sát cách pipeline thực thi

CI Visibility đưa kết quả, hiệu năng, xu hướng và độ tin cậy của pipeline về một nơi. Dữ liệu có thể được dùng trong explorer, dashboard, notebook và monitor để điều tra CI. [Tài liệu Continuous Integration Visibility](https://docs.datadoghq.com/continuous_integration/)

Ví dụ câu hỏi ở lớp pipeline:

- Pipeline nào hay thất bại trên nhánh chính?
- Phần thời gian chờ runner có tăng không?
- Build, kiểm thử hay đóng gói đang kéo dài thời gian phản hồi?
- Một job thất bại vì lệnh ứng dụng hay vì môi trường chạy?
- Tập execution sau thay đổi có cùng cấu hình với trước không?

Một pipeline execution có thể được biểu diễn như trace với stage/job tương ứng. Không nên nhầm trace CI với trace một request người dùng trong production; chúng mô tả hai quá trình thực thi khác nhau. [Tài liệu pipeline executions và traces](https://docs.datadoghq.com/continuous_integration/explorer/#pipeline-executions-details-and-traces)

Ví dụ tự dựng:

```text
Pipeline: checkout-pr
Execution: RUN-LAB-104
Commit: COMMIT-LAB-A
  ├─ checkout
  ├─ build
  ├─ unit-tests
  ├─ integration-tests
  └─ package
```

Tên và mã ở đây không phải resource thật. Một job `integration-tests` đỏ mới cho biết tầng job thất bại; để biết test case, assertion và lịch sử lỗi, cần dữ liệu ở lớp test hoặc nguồn bằng chứng tương ứng.

Không phải mọi provider đều báo cùng mức chi tiết. Cần xem ma trận hỗ trợ cho log, queue time, approval wait, step hoặc correlation hạ tầng trước khi kỳ vọng mọi cột giống nhau. [Tài liệu các khả năng theo CI provider](https://docs.datadoghq.com/continuous_integration/#supported-features)

## 3. Test Optimization quan sát nội dung của giai đoạn kiểm thử

Test Optimization cung cấp góc nhìn theo test: kết quả, thời lượng, lỗi, flakiness và ngữ cảnh mã. Nhóm có thể đi từ một pipeline thất bại tới các test liên quan, thay vì chỉ thấy một khối job đỏ. [Tài liệu Getting Started with Test Optimization](https://docs.datadoghq.com/getting_started/test_optimization/)

Ví dụ câu hỏi:

- Test nào thất bại trong commit đang kiểm tra?
- Nó chỉ lỗi trên một runtime hoặc hệ điều hành nào?
- Thời lượng tăng do một test hay cả suite?
- Lần chạy lại có che một kết quả không ổn định không?
- Có thể chọn test theo tác động thay đổi trong điều kiện được hỗ trợ không?

Test Optimization không thay framework kiểm thử của dự án bằng một framework mới chỉ vì đã bật quan sát. Cần thiết lập cách báo dữ liệu phù hợp với ngôn ngữ, framework và môi trường.

Tài liệu có hướng thiết lập theo ngôn ngữ, JUnit XML và Bazel ở các trường hợp hỗ trợ. Không mặc định các cách báo này có cùng khả năng tự động hóa. [Tài liệu Language Setup](https://docs.datadoghq.com/tests/setup/)

Một report tổng “120 passed, 2 failed” hữu ích cho tổng quan nhưng có thể chưa đủ để liên kết từng test, configuration hoặc lần retry. Chọn cách thu thập theo câu hỏi cần trả lời, rồi kiểm chứng dữ liệu nhận được.

## 4. Hai hệ phân cấp bổ sung cho nhau

Trong explorer hợp nhất, Datadog cho phép chuyển giữa dữ liệu pipelines và tests. Các mức pipeline có Pipeline, Stage, Job, Step, Command; các mức test có Session, Module, Suite, Test. [Tài liệu Unified explorer](https://docs.datadoghq.com/cicd/#unified-explorer)

Sơ đồ khái niệm:

```mermaid
flowchart LR
    R["Repository + commit"] --> P["Pipeline execution"]
    P --> J["Job kiểm thử"]
    J --> S["Test session"]
    S --> M["Module"]
    M --> U["Suite"]
    U --> T["Test run / configuration"]
    J --> L["Job logs / runner context"]
    T --> E["Assertion / error / test history"]
```

Sơ đồ minh họa điều muốn liên kết khi có đủ dữ liệu. Nó không quy định mọi framework có module/suite giống nhau hoặc mọi job luôn tương ứng đúng một session.

Một pipeline có thể chạy nhiều test session qua matrix, shard hoặc job khác nhau. Một commit cũng có thể kích hoạt nhiều pipeline và nhiều lần retry. Vì vậy commit SHA là ngữ cảnh quan trọng nhưng không phải định danh duy nhất cho mọi execution.

Cần giữ cả mức tổng và chi tiết:

| Mức xem | Phù hợp để hỏi | Cần tránh |
|---|---|---|
| Pipeline | Thời gian hoàn tất, status và xu hướng | Gọi mọi failure là test failure |
| Job | Đoạn nào trong luồng bị chậm hoặc lỗi | Cộng thời gian job song song thành thời gian chờ thực |
| Session/suite | Giai đoạn kiểm thử và phân bố thời lượng | Suy ra mọi test đều đã chạy |
| Test run | Kết quả từng lần, configuration và lỗi | Gộp retry hoặc các runtime thành một kết quả đơn giản |

Chọn đúng mức trước khi đếm hoặc so sánh. Một biểu đồ trộn pipeline-level và job-level có thể tăng số execution mà không có thêm pipeline nào.

## 5. Metadata là điều kiện để nối hai góc nhìn

Để một điều tra đi từ pipeline tới test, các nguồn cần mang ngữ cảnh nhất quán. Không nên chỉ dựa vào tên hiển thị giống nhau.

Một contract dữ liệu lab:

```text
Repository: checkout-lab
Commit: COMMIT-LAB-A
Branch: feature/example
CI provider: nhà cung cấp đã chọn trong môi trường lab
Pipeline execution: RUN-LAB-104
Job: integration-tests / shard-2
Test service hoặc tập test: checkout-integration
Configuration: runtime, OS và các chiều cần phân biệt
Kết quả và thời điểm: theo đúng lần thực thi
```

Đây là mẫu mô tả, không phải schema API hoặc tên tag bắt buộc. Dùng field thực tế do integration và instrumentation hỗ trợ.

Các tình huống dễ liên kết nhầm:

- Report chứa SHA khác với checkout thực sự được kiểm tra.
- Một lần rerun giữ commit nhưng đổi run ID hoặc cấu hình.
- Nhiều repository cùng có job tên `test`.
- Matrix chạy cùng test trên nhiều runtime.
- Shard hoặc test service đặt tên thay đổi giữa các lần chạy.
- Dữ liệu test được upload trễ hoặc thiếu một phần.

Trong Test Optimization, các configuration khác nhau được theo dõi riêng; một test trên nhiều runtime không nên bị hiểu như một lần chạy duy nhất. [Tài liệu test configurations](https://docs.datadoghq.com/tests/#default-configurations)

Đọc lại một execution đã biết và một test đã biết trước khi tin vào biểu đồ toàn repository. Nếu dữ liệu không nối đúng ở mẫu nhỏ, tổng quan lớn có thể đưa nhóm tới quyết định sai.

## 6. Thiết lập pipeline và test là hai phần cần xác minh

Luồng setup hợp nhất dẫn từ kết nối CI provider tới thiết lập test suite, nhưng mỗi phần vẫn cần cấu hình phù hợp. [Tài liệu Continuous setup flow](https://docs.datadoghq.com/cicd/#continuous-setup-flow)

Ví dụ lộ trình đọc và chuẩn bị:

1. Chọn repository và pipeline pilot có người phụ trách.
2. Xác định CI provider, runner và ngôn ngữ/framework kiểm thử.
3. Chọn integration pipeline tương ứng.
4. Chọn cách báo test theo khả năng hỗ trợ.
5. Xác minh metadata và liên kết giữa một execution với test.
6. Sau khi baseline đáng tin cậy, mới đánh giá các tính năng thay đổi cách chạy.

Không cần bắt đầu bằng mọi repository hoặc bật mọi automation. Một pilot rõ phạm vi giúp phát hiện dữ liệu thiếu và đánh giá tác động trước khi mở rộng.

Test Optimization có thể làm việc với CI provider ngoài danh sách integration pipeline của CI Visibility; hỗ trợ test không bị giới hạn hoàn toàn bởi cùng một danh sách provider. [Tài liệu thiết lập Test Optimization](https://docs.datadoghq.com/getting_started/test_optimization/#set-up-a-test-service)

Cũng không mặc định phải cài Agent trong mọi tình huống hoặc chỉ có đường agentless. Cách báo dữ liệu và mức hỗ trợ phụ thuộc ngôn ngữ, integration và môi trường; kiểm tra tài liệu tương ứng. [Tài liệu khả năng báo dữ liệu của Test Optimization](https://docs.datadoghq.com/tests/#supported-features)

Bài học này tập trung vào quan hệ sản phẩm và cách đọc dữ liệu. Việc thiết lập thật cần dùng hướng dẫn hiện hành của provider/framework và quyền truy cập phù hợp, không chép một lệnh chung cho mọi CI.
## 7. Tối ưu pipeline cần xem critical path

Giảm thời lượng một job không phải lúc nào cũng giảm cùng lượng thời gian hoàn tất pipeline. Các job có thể chạy song song và phụ thuộc nhau.

Datadog có khả năng xác định critical path và exclusive time của job để hỗ trợ chọn nơi cải thiện. Các facet liên quan dùng ở mức job, gồm `@ci.on_critical_path` và `@ci.critical_path.exclusive_time`. [Tài liệu Identify CI Jobs on the Critical Path](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/)

Ví dụ tự dựng, giả sử không có queue, retry hoặc approval:

```mermaid
flowchart LR
    C["Checkout: 4 phút"] --> A["Tests A: 10 phút"]
    C --> B["Tests B: 7 phút"]
    A --> P["Package: 3 phút"]
    B --> P
```

Thời gian hoàn tất là:

```text
4 + max(10, 7) + 3 = 17 phút
```

Tổng thời gian các job là 4 + 10 + 7 + 3 = 24 job-phút. Hai con số trả lời hai câu hỏi khác nhau.

Nếu giảm Tests A từ 10 xuống 6 phút, pipeline thành:

```text
4 + max(6, 7) + 3 = 14 phút
```

Job A giảm 4 phút nhưng pipeline chỉ giảm 3 phút vì B trở thành nhánh dài hơn. Nếu chỉ giảm B từ 7 xuống 3 trong cấu hình ban đầu, pipeline vẫn 17 phút.

Thêm 5 phút chờ trước khi job đầu chạy sẽ làm thời gian phản hồi của ví dụ dài thêm, dù các lệnh không đổi. Vì vậy cần phân biệt thời gian chờ tài nguyên, thời gian thực thi và thời gian chờ phê duyệt khi có dữ liệu.

Không coi 24 job-phút là 24 CPU-phút hoặc số tiền hóa đơn. Nhiều job có loại runner, tài nguyên và quy tắc tính phí khác nhau.

## 8. Job chạy test chậm chưa nói test case chậm

Một job kiểm thử có thể bao gồm chuẩn bị môi trường, tải dependency, compile, khởi động dịch vụ, chạy test và upload kết quả. Chỉ nhìn duration của job chưa tách được các phần này.

Ví dụ lab:

| Thành phần | Thời gian tự dựng |
|---|---:|
| Chuẩn bị môi trường | 3 phút |
| Tải dependency | 4 phút |
| Thực thi các test | 5 phút |
| Thu thập/upload report | 1 phút |
| Tổng job nối tiếp | 13 phút |

Nếu giảm execution của test 20%, phần thực thi giảm 1 phút. Toàn job trong ví dụ thành 12 phút, không phải giảm 20% của 13 phút.

CI Visibility giúp định vị job và đoạn pipeline; Test Optimization giúp đi sâu vào các lần test. Cần nguồn phù hợp để biết phần 7 phút chuẩn bị/tải dependency có thể cải thiện bằng cache hoặc môi trường hay không.

Một test rất chậm cũng có thể chạy ở nhánh không quyết định thời gian phản hồi. Ngược lại, vài test vừa phải nhưng chạy lặp nhiều lần trên critical path có thể là nơi đáng ưu tiên.

Ghi rõ mục tiêu: giảm wall time, giảm tổng công việc, giảm chờ runner hay giảm thời gian điều tra failure. Cùng một thay đổi không nhất thiết cải thiện cả bốn.

## 9. Phân biệt failure, flakiness và kết quả sau retry

Một test lỗi trong một lần chạy chưa đủ để gọi nó flaky. Cần xem lịch sử và điều kiện chạy để biết có kết quả không ổn định hay không.

Trong bài học:

- **Failure quan sát:** lần chạy cụ thể không đạt.
- **Flakiness cần điều tra:** kết quả pass/fail không ổn định khi code và điều kiện kiểm thử được coi là tương đương.
- **Retry:** chạy lại; nó tạo thêm bằng chứng nhưng không tự sửa nguyên nhân.
- **Final pass:** kết quả cuối theo cách tổng hợp, chưa thể hiện đầy đủ các attempt trước.

Các định nghĩa trên hỗ trợ phân tích, không thay thuật toán phân loại của từng tính năng Datadog hoặc framework.

Ví dụ 100 execution gốc tự dựng:

```text
90 execution đạt ngay lần đầu.
10 execution cần xử lý sau failure đầu.
7 trong số 10 đạt sau retry.
3 vẫn thất bại.

Tỷ lệ đạt ngay lần đầu: 90/100 = 90%.
Tỷ lệ kết thúc đạt: 97/100 = 97%.
```

Nếu chỉ báo 97%, nhóm có thể bỏ qua thời gian và công việc do bảy lần retry. Nếu chỉ báo failure đầu mà không phân tích, cũng có thể bỏ lỡ khác biệt giữa lỗi sản phẩm và lỗi môi trường kiểm thử.

Datadog có Flaky Management để theo dõi và xử lý các test không ổn định. Quarantine giữ test chạy nhưng failure không làm hỏng trạng thái CI; Disabled bỏ chạy test. Hai trạng thái có ảnh hưởng khác tới bằng chứng được thu thập. [Tài liệu Flaky Management](https://docs.datadoghq.com/tests/flaky_management/)

Quarantine hoặc disable có thể giảm việc pipeline bị chặn, nhưng không chứng minh code đã đúng. Cần owner, lý do và điều kiện xem lại; tránh để một workaround trở thành mất kiểm tra lâu dài.

Các khả năng như Early Flake Detection, Auto Test Retries hoặc Failed Test Replay phụ thuộc hỗ trợ và cấu hình. Không suy ra mọi cách upload report đều có cùng tính năng. [Tài liệu ma trận tính năng Test Optimization](https://docs.datadoghq.com/tests/#supported-features)

## 10. Test Impact Analysis là khả năng lựa chọn test

Test Impact Analysis dùng thông tin coverage và thay đổi mã để chọn test liên quan, bỏ qua phần được đánh giá không bị tác động. Tên cũ là Intelligent Test Runner, nên một số tag hoặc tài liệu còn có `itr`. [Tài liệu Test Impact Analysis](https://docs.datadoghq.com/tests/test_impact_analysis/)

Đây là khả năng thuộc lớp tối ưu kiểm thử, không phải việc bật giao diện CI/CD Optimization sẽ tự bỏ test. Cần thiết lập và đánh giá tương thích theo dự án.

Phân biệt ba việc:

| Việc | Ý nghĩa |
|---|---|
| Thu thập kết quả test | Biết điều đã chạy và kết quả |
| Chọn test theo tác động | Thay đổi tập test sẽ thực thi |
| Sửa test hoặc code lỗi | Thay đổi nguyên nhân thất bại |

Một test bị skip không phải một test đã pass. Trong báo cáo, giữ rõ số đã chạy, đã bỏ qua theo cơ chế nào và phần không có dữ liệu.

Tài liệu nêu các giới hạn mặc định với thay đổi dependency, compiler options, external services và data files. Có cơ chế tracked files, unskippable tests hoặc chạy đầy đủ trong các trường hợp phù hợp; cần thiết kế theo dự án. [Tài liệu giới hạn cấu hình mặc định](https://docs.datadoghq.com/tests/test_impact_analysis/#out-of-the-box-configuration-limitations)

Ví dụ lab: một test phụ thuộc file dữ liệu hoặc dịch vụ bên ngoài có thể cần quy tắc luôn chạy hay theo dõi thay đổi liên quan. Không lấy tỷ lệ skip cao nhất làm mục tiêu duy nhất nếu việc đó làm mất tín hiệu quan trọng.

Một pilot nên so sánh cả thời gian, số test thực thi, lỗi được phát hiện, phạm vi thay đổi và cơ chế chạy đầy đủ theo chính sách. Không kết luận “không có bug lọt” chỉ từ vài execution nhanh hơn.

## 11. Điều tra trong explorer: đi từ tổng tới đúng execution

Datadog CI/CD Overview cung cấp tổng quan, còn explorer hỗ trợ đi sâu vào pipeline và test. Có thể chuyển lớp dữ liệu rồi lọc theo phạm vi điều tra. [Tài liệu CI/CD Optimization](https://docs.datadoghq.com/cicd/)

Trình tự đề xuất cho lab:

1. Chọn repository, branch, khoảng thời gian và pipeline đang có vấn đề.
2. Xem một execution đã biết, xác minh commit và loại trigger.
3. Định vị queue, job lỗi hoặc nhánh kéo dài đường hoàn tất.
4. Nếu nằm ở job test, tìm dữ liệu session/suite/test liên quan.
5. So sánh lỗi, thời lượng, configuration và các attempt.
6. Quay về pipeline để xem phát hiện ở test giải thích bao nhiêu thời gian hoặc failure.
7. Ghi điều đã xác nhận, giả thuyết và hành động cần kiểm tra.

Đừng bắt đầu bằng cách gộp mọi repository và mọi branch. Release pipeline có approval khác PR pipeline; scheduled run có tải khác một commit nhỏ; Windows runner có thể khác Linux runner.

CI Visibility Explorer có các facet về status, provider, pipeline, queue time, partial retry và nhiều thuộc tính execution. Chọn field hiện có để scope điều tra; đừng tự gán một schema chung cho tất cả nguồn. [Tài liệu CI Visibility Explorer](https://docs.datadoghq.com/continuous_integration/explorer/)

Không thấy test liên quan có thể do thiếu instrumentation, report chưa tới, metadata không khớp, filter sai hoặc quyền xem. Nó chưa chứng minh job không chạy test.

## 12. Đặt baseline theo câu hỏi và mẫu số

Để biết tối ưu có hiệu quả, nhóm cần một baseline đủ rõ. Một execution nhanh hơn có thể chỉ là commit nhỏ hơn, cache ấm hoặc runner khác.

Mẫu baseline lab:

| Nhóm chỉ số | Câu hỏi |
|---|---|
| Thời gian phản hồi | Một thay đổi mất bao lâu để có kết quả CI cần dùng? |
| Duration phân bố | Median và đuôi chậm thay đổi thế nào trong cùng loại execution? |
| Reliability | Bao nhiêu execution hoàn tất đạt, thất bại hoặc bị hủy theo định nghĩa? |
| Retry | Bao nhiêu lần cần chạy lại và mất thêm công việc nào? |
| Test health | Test nào chậm, lỗi hoặc không ổn định trong configuration nào? |
| Coverage dữ liệu | Bao nhiêu execution/test kỳ vọng có dữ liệu liên quan? |
| Tài nguyên | Tổng công việc runner và nhu cầu đồng thời thay đổi ra sao? |

Bảng là cách thiết kế phép đo, không phải khẳng định mọi chỉ số có sẵn với cùng tên trong sản phẩm.

Ghi rõ:

```text
Đối tượng: PR pipeline của checkout-lab
Khoảng so sánh: hai cửa sổ đủ mẫu theo kế hoạch lab
Loại trigger / branch / runner: giữ tương đương hoặc phân nhóm rõ
Đơn vị đếm: pipeline execution gốc, attempt, job hay test run
Cách xử lý retry/canceled/skipped: nêu rõ
Cơ cấu thay đổi và điều kiện cache: ghi nhận
Automation mới bật: có/không, phạm vi và thời điểm
```

Một mean giảm có thể che đuôi chậm tăng hoặc tập dữ liệu bị mất các execution lỗi. Xem phân bố cùng số mẫu và phần thiếu dữ liệu.

Nếu sau tối ưu pipeline xanh hơn do quarantine, nêu rõ thay đổi chính sách. Không so sánh như thể cùng điều kiện pass/fail vẫn được giữ nguyên.

## 13. Chi phí CI và chi phí Datadog cần đọc riêng

Thời gian chờ của người phát triển, tổng thời gian runner, dung lượng telemetry và hóa đơn sản phẩm là các đại lượng khác nhau. Một thay đổi có thể giảm wall time bằng cách tăng mức song song, trong khi tổng tài nguyên tăng.

Ví dụ: chia một job 12 phút thành ba shard không tự bảo đảm wall time còn 4 phút. Có thể phát sinh chuẩn bị lặp, shard mất cân bằng hoặc chờ runner. Cần đo thay vì suy từ số shard.

Tài liệu billing CI/CD Optimization có cách tính committer và test spans. Các retry do một số tính năng Test Optimization sinh ra được xử lý khác với retry do framework; test skip cũng có quy tắc riêng theo nguồn. Không suy hóa đơn chỉ từ một con số “số test”. [Tài liệu CI/CD Optimization Billing](https://docs.datadoghq.com/account_management/billing/ci_visibility/)

Khi đánh giá, giữ riêng:

- Thời gian phản hồi và công việc bị trì hoãn.
- Tài nguyên runner và giới hạn đồng thời của CI provider.
- Dữ liệu pipeline, test và logs được thu thập.
- Usage và điều khoản thực tế của sản phẩm đang dùng.

Không lấy một tỷ lệ tiết kiệm thời gian từ ví dụ làm cam kết giảm tiền tương ứng. Kiểm tra usage của tổ chức, quyền xem billing và điều khoản áp dụng trước khi kết luận tác động tài chính.

Thu thập có mục tiêu giúp cân bằng khả năng điều tra với chi phí và thông tin nhạy cảm. Chọn repository pilot, trường dữ liệu và log cần thiết; tránh upload secret hoặc dữ liệu người dùng từ test fixture vào log CI.
## 14. Phân biệt các khả năng liên quan trong Software Delivery

CI/CD Optimization nằm trong bối cảnh giao phần mềm rộng hơn. Để chọn đúng dữ liệu và cách thiết lập, cần phân biệt các mục tiêu sau:

| Khả năng | Mục tiêu chính trong tình huống này |
|---|---|
| CI Visibility | Quan sát pipeline execution và các đoạn thực thi |
| Test Optimization | Quan sát và cải thiện quá trình kiểm thử mã |
| Continuous Testing | Chạy các Datadog Synthetic tests trong luồng CI/CD phù hợp |
| CD Visibility | Quan sát deployment |
| Code Security | Phân tích vấn đề bảo mật/chất lượng ở code, dependency hoặc cấu hình theo khả năng được thiết lập |
| APM/Logs/Infrastructure | Quan sát ứng dụng và hạ tầng khi chạy trong môi trường tương ứng |

Continuous Testing có thể tái sử dụng Synthetic tests và chạy theo yêu cầu trong pipeline. Câu hỏi này khác với việc đưa telemetry của pipeline và test framework đang có về Datadog. [Tài liệu Continuous Testing and CI/CD](https://docs.datadoghq.com/continuous_testing/cicd_integrations/)

CD Visibility tập trung vào deployment và cần cấu hình tương ứng; tài liệu hiện hành ghi sản phẩm ở Preview với truy cập giới hạn cho tổ chức đã tham gia. Không suy ra mọi organization có CI/CD Optimization đều có dữ liệu deployment đầy đủ. [Tài liệu Continuous Delivery Visibility](https://docs.datadoghq.com/continuous_delivery/)

Code Security gồm các khả năng như Static Code Analysis và Software Composition Analysis. Pipeline chạy nhanh hoặc unit test pass chưa chứng minh mã không có vấn đề bảo mật/chất lượng mà các phép kiểm tra khác nhắm tới. [Tài liệu Code Security](https://docs.datadoghq.com/security/code_security/)

Đừng dùng tên “CI/CD” để suy ra tự động có mọi loại gate, scan, deployment correlation hoặc rollback. Xác định câu hỏi, khả năng liên quan, dữ liệu cần thu thập và hành vi đã cấu hình.

Một luồng release có thể dùng nhiều khả năng cùng lúc. Điều quan trọng là biết kết quả nào đến từ đâu và quyết định phát hành do quy tắc nào của tổ chức kiểm soát.

## 15. Lộ trình pilot: quan sát trước, thay đổi có mục tiêu

Một pilot tự dựng cho repository `checkout-lab` có thể chia thành bốn bước.

### 15.1. Xác định câu hỏi và phạm vi

```text
Mục tiêu:
Giảm thời gian nhận kết quả PR mà vẫn giữ tín hiệu kiểm thử cần thiết.

Phạm vi:
Một repository, một loại PR pipeline, các runtime đã chọn.

Câu hỏi đầu:
Thời gian mất ở queue, chuẩn bị job, thực thi test hay retry?

Người phụ trách:
Đầu mối platform cho pipeline; owner code/test cho hành vi kiểm thử.
```

Mục tiêu giúp tránh bắt đầu bằng một giải pháp sẵn như “bật thêm shard” hoặc “skip nhiều test hơn” khi chưa biết bottleneck.

### 15.2. Xác minh dữ liệu

Chọn execution thành công, execution thất bại và trường hợp retry đã biết. Kiểm tra pipeline tree, metadata, test data, status và thời gian.

Nếu một nguồn thiếu dữ liệu, ghi phần chưa quan sát được trước khi phân tích xu hướng. Đừng điền 0 duration hoặc 0 failures thay cho việc chưa ingest thành công.

### 15.3. Chọn một cải thiện có giả thuyết

Ví dụ:

```text
Quan sát:
Job Tests A thường nằm trên đường hoàn tất; phần chuẩn bị chiếm nhiều thời gian.

Giả thuyết:
Cải thiện cache của phần chuẩn bị có thể giảm thời gian phản hồi.

Thay đổi dự kiến:
Thử trong phạm vi pilot và giữ các điều kiện so sánh đã định nghĩa.

Bằng chứng cần đọc:
Thời gian chuẩn bị, pipeline wall time, cache behavior, failure và tổng công việc.
```

Nếu bottleneck nằm ở queue, một tính năng lựa chọn test có thể chỉ tác động một phần nhỏ của mục tiêu. Nếu bottleneck nằm ở test không ổn định, cần đánh giá cơ chế gây lỗi cùng chính sách retry/quarantine.

### 15.4. Đánh giá và quyết định mở rộng

So sánh theo baseline và mức rủi ro được nhóm chấp nhận. Ghi cả kết quả cải thiện lẫn mặt không đổi hoặc xấu đi.

Quyết định có thể là mở rộng, điều chỉnh hoặc dừng thay đổi. Không cần chứng minh mọi tính năng đều phù hợp với repository để pilot được coi là có giá trị.

Một báo cáo pilot nên chỉ ra dữ liệu đã bao phủ tới đâu, các yếu tố khác đã thay đổi cùng lúc và điều gì còn chưa thể kết luận.

## 16. Tình huống tổng hợp: pipeline chậm và test bị đổ lỗi

Dữ liệu lab dùng lại mô hình pipeline ở phần critical path:

```text
Queue trước thực thi: 5 phút
Checkout: 4 phút
Tests A: 10 phút
Tests B: 7 phút, song song với Tests A
Package: 3 phút, chờ cả hai nhánh

Thời gian thực thi mô hình: 17 phút
Thời gian từ lúc chờ tới kết quả trong mô hình: 22 phút
```

Không coi các mốc mô hình là định nghĩa mặc định của mọi field duration Datadog; khi đọc sản phẩm, đối chiếu cách đo thực tế.

### 16.1. Quan sát ở pipeline

CI Visibility cho thấy nhánh Tests A đang quyết định thời điểm Package bắt đầu. Cần xem bên trong job A thay vì chỉ kết luận “thêm runner cho mọi job”.

Giả sử nguồn lab cho biết:

| Phần của Tests A | Thời gian |
|---|---:|
| Chuẩn bị và dependency | 6 phút |
| Chạy test | 4 phút |
| Tổng nối tiếp | 10 phút |

### 16.2. Quan sát ở test

Test Optimization cho thấy một test `payment_timeout_test` có các attempt không ổn định, nhưng tổng thời gian test hiện chỉ là 4 phút của job. Cần giữ hai vấn đề:

- Test không ổn định làm mất độ tin cậy và tăng công việc điều tra.
- Phần chuẩn bị 6 phút có thể là ứng viên riêng cho mục tiêu giảm thời gian.

Không nên quy toàn bộ 10 phút của job cho test flaky. Cũng không bỏ qua test đó chỉ vì nó không phải phần dài nhất.

### 16.3. Đánh giá lựa chọn cải thiện

Giả sử một thay đổi cache được phép có thể giảm phần chuẩn bị từ 6 xuống 2 phút, còn các phần khác giữ nguyên. Khi đó A thành 6 phút và nhánh B 7 phút quyết định thời gian:

```text
4 + max(6, 7) + 3 = 14 phút thực thi
5 + 14 = 19 phút từ lúc chờ tới kết quả trong mô hình
```

Đây là ước tính của mô hình, chưa phải kết quả thực tế. Cần đo trong pilot, vì cache, tải và độ đồng thời có thể thay đổi.

Mặt khác, sửa flaky test có thể giảm rerun và tăng độ tin cậy dù một execution không có retry chỉ nhanh hơn ít. Hai giá trị cải thiện cần được báo riêng.

### 16.4. Đưa ra quyết định có thể kiểm tra

Bản ghi đề xuất:

```text
Việc 1:
Pilot cải thiện chuẩn bị job A.
Theo dõi: thời gian phần chuẩn bị, wall time, failure và tổng tài nguyên.

Việc 2:
Điều tra payment_timeout_test theo configuration và lịch sử attempt.
Theo dõi: lỗi lần đầu, nguyên nhân môi trường/sản phẩm, thời gian retry.

Việc chưa đủ cơ sở:
Bật lựa chọn test trên mọi repository hoặc quarantine rộng để làm pipeline xanh.
```

Kết luận nên dựa trên bằng chứng của hai lớp. Giao diện hợp nhất giúp chuyển góc nhìn thuận tiện; trách nhiệm giải thích dữ liệu vẫn thuộc nhóm.

## 17. Monitor, quyền truy cập và trách nhiệm vận hành

Khi dữ liệu đã đáng tin cậy, monitor có thể giúp phát hiện xu hướng hoặc failure cần người xử lý. Datadog phân biệt CI Pipeline monitor dùng CI Visibility và CI Test monitor dùng Test Optimization. [Tài liệu CI/CD & Test Monitor](https://docs.datadoghq.com/monitors/types/ci/)

Chọn cảnh báo theo hành động cần có. Một failure ở feature branch có thể phù hợp với owner PR; failure kéo dài của default-branch pipeline có thể cần đầu mối platform. Không phải mọi test fail đều cần gọi người trực production.

Với một monitor dự kiến, ghi:

- Đối tượng và bộ lọc.
- Điều kiện dữ liệu đủ để đánh giá.
- Người nhận và hành động mong muốn.
- Cách xử lý canceled, retry hoặc thiếu dữ liệu theo mục tiêu.
- Khi nào xem lại độ hữu ích.

Bảng hoặc query cần được kiểm chứng với dữ liệu đã biết trước khi tạo thông báo rộng. Bài học chỉ mô tả thiết kế, không tạo monitor hay gửi test notification.

Test data có thể chứa tên test, source path, lỗi hoặc dữ liệu fixture. Tài liệu Test Optimization hỗ trợ Data Access Control theo repository bằng Restricted Dataset trong Software Delivery. Cần kiểm tra quyền phù hợp khi triển khai. [Tài liệu Data Access Control](https://docs.datadoghq.com/tests/setup/#data-access-control)

Metadata ownership không tự chứng minh mọi người có quyền xem dữ liệu hoặc sửa thiết lập. Xác định rõ owner pipeline, owner test và người quản lý cấu hình sản phẩm.

Khi một test service được đặt tên giống service production, tên giống nhau chưa chứng minh mọi correlation đã hoạt động. Giữ ngữ cảnh repository, commit, test run, environment và version đủ rõ cho câu hỏi điều tra.

## 18. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu phù hợp |
|---|---|
| CI/CD Optimization thay toàn bộ CI provider | Nó kết nối trải nghiệm quan sát/cải thiện; provider vẫn thực thi workflow theo cấu hình |
| CI Visibility và Test Optimization là hai bộ dữ liệu tự giống nhau | Pipeline và test có góc nhìn, cách thu thập và mức chi tiết khác nhau |
| Thấy job test là đã có từng test case | Xác minh instrumentation/report và metadata test |
| Bật giao diện mới là bật mọi automation | Kiểm tra thiết lập, tương thích và phạm vi tính năng |
| Mọi framework có cùng khả năng | Đọc ma trận hỗ trợ và phương thức reporting |
| Job dài nhất luôn là nơi giảm pipeline nhiều nhất | Xem critical path, song song, dependency và exclusive time |
| Tổng job duration bằng thời gian chờ của người phát triển | Phân biệt song song, queue và thời điểm bắt đầu/kết thúc |
| Pipeline xanh chứng minh test ổn định | Xem attempt, retry và chính sách ảnh hưởng trạng thái |
| Skip tương đương pass | Ghi rõ phần đã chạy và cơ chế bỏ qua |
| Quarantine là sửa lỗi | Theo dõi nguyên nhân, owner và điều kiện quay lại |
| TIA mặc định nhận biết mọi thay đổi bên ngoài mã | Xem giới hạn và cơ chế xử lý phù hợp |
| Giảm wall time cùng tỷ lệ với giảm hóa đơn | Đọc riêng usage runner, telemetry và quy tắc billing |
| Test pass chứng minh không có vấn đề chất lượng/bảo mật nào | Mỗi loại kiểm tra có phạm vi và giới hạn riêng |
| Không có test event là không chạy test | Kiểm tra ingestion, filter, metadata và quyền xem |

Khi một số liệu khó giải thích, quay lại đối tượng, đơn vị đếm, scope và nguồn. Không dùng một phần trăm tổng để thay cho việc hiểu đường thực thi.

## 19. Bài thực hành và mẫu bàn giao

### 19.1. Xác định đúng lớp quan sát

Với mỗi tình huống, chọn điểm bắt đầu và dữ liệu cần thêm:

1. Pipeline không bắt đầu trong 10 phút nhưng các test khi chạy đều nhanh.
2. Job build thất bại trước khi test runner khởi động.
3. Một test lỗi trên một runtime nhưng pass trên runtime khác.
4. Final pipeline pass sau nhiều lần retry.
5. Pipeline vẫn chậm sau khi đã giảm thời gian một nhánh test song song.
6. Test bị bỏ qua sau một thay đổi liên quan dependency.

Câu trả lời cần giải thích vì sao chọn pipeline hoặc test view, giả thuyết nào cần kiểm tra và điều gì chưa biết. Không chỉ ghi tên một sản phẩm.

### 19.2. Thiết kế pilot trên giấy

Dùng repository tự dựng và viết:

```text
Repository / pipeline / loại trigger:
Người phụ trách pipeline và test:
CI provider / runner:
Ngôn ngữ và framework:
Cách thu thập pipeline:
Cách báo test và các giới hạn tính năng:
Metadata để liên kết:
Một execution và một test dùng kiểm tra dữ liệu:

Mục tiêu cải thiện:
Baseline, đơn vị và mẫu số:
Bottleneck hoặc failure đã quan sát:
Thay đổi đề xuất:
Phạm vi và điều kiện đánh giá:
Chỉ số chất lượng cần giữ:
Usage/tài nguyên cần đọc:
Kết quả có thể khiến dừng hoặc điều chỉnh:
```

Đây là mẫu mô tả, không phải file cấu hình để đưa vào CI.

### 19.3. Giải thích quan hệ sản phẩm

Người học cần mô tả bằng lời: CI/CD Optimization hợp nhất trải nghiệm; CI Visibility giải thích đường thực thi pipeline; Test Optimization giải thích quá trình kiểm thử và các khả năng tối ưu phù hợp. Hai nguồn cần metadata nhất quán để hỗ trợ cùng một điều tra.

Với tình huống Tests A và Tests B, cần tính đúng thời gian hoàn tất và phân biệt nó với tổng job-phút. Với tình huống retry/skip, cần nêu vì sao kết quả cuối chưa đủ để đánh giá chất lượng tín hiệu.

### 19.4. Tiêu chí hoàn thành

Một bản bàn giao tốt cho người khác biết đang quan sát lớp nào, dữ liệu bao phủ tới đâu, cần cải thiện điều gì và cách xác minh kết quả. Nó cũng chỉ ra khả năng liên quan nào cần thiết lập riêng thay vì suy từ tên giao diện.

CI/CD Optimization có giá trị khi giúp nhóm nối từ một pipeline chậm hoặc lỗi tới đúng nguyên nhân cần điều tra và một cải thiện đo được. Giữ rõ quan hệ giữa pipeline, test, tài nguyên và chính sách chất lượng để tối ưu tốc độ mà vẫn hiểu được mức tin cậy của kết quả.
