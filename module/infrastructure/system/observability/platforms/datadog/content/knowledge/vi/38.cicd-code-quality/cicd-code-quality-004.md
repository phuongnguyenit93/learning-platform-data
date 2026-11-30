# Phân tích thời gian chờ, thời gian chạy và pipeline thất bại

Một pipeline mất 30 phút không có nghĩa các lệnh đã chạy trong 30 phút. Nó có thể chờ runner, chờ một dependency trong đồ thị job, dừng ở bước phê duyệt hoặc chạy lại sau failure. Nếu gộp các khoảng này thành một con số, nhóm dễ tăng tài nguyên ở sai chỗ hoặc tối ưu một job không ảnh hưởng thời gian phản hồi.

Bài học thuộc chương **CI/CD và chất lượng mã**, hướng dẫn dùng dữ liệu Datadog CI Visibility trong trải nghiệm CI/CD Optimization để phân tích thời gian và pipeline thất bại. Metrics, logs, pipeline traces cùng ngữ cảnh runner giúp nối số tổng với nguyên nhân cần điều tra. Tên repository, job, số liệu và thời điểm dưới đây đều tự dựng cho lab. Bài viết không sửa workflow, chạy pipeline, gửi telemetry hay tạo monitor thật.

## 1. Chọn câu hỏi trước khi chọn chỉ số duration

Các câu hỏi sau cần những phép đo khác nhau:

| Câu hỏi | Đại lượng cần xem |
|---|---|
| Người phát triển chờ bao lâu để có kết quả cần dùng? | Khoảng từ mốc gửi/kích hoạt đã chọn tới kết quả |
| Vì sao job chưa bắt đầu? | Readiness, queue, điều kiện lịch hoặc phê duyệt |
| Lệnh nào chạy chậm? | Thời gian thực thi và breakdown bên trong job |
| Tổng công việc runner tăng bao nhiêu? | Thời gian/tài nguyên của các job và attempt |
| Vì sao pipeline đỏ? | Job gây failure, lỗi và đường phụ thuộc |
| Retry có giúp hay chỉ che vấn đề? | Kết quả đầu, kết quả cuối, các attempt và chi phí bổ sung |

Đừng dùng từ “duration” mà bỏ qua đối tượng, mốc bắt đầu/kết thúc và đơn vị. Duration của pipeline, job và command có thể bao phủ các khoảng khác nhau.

Tài liệu Datadog phân biệt execution time, queue time và approval wait time; khả năng thu thập thay đổi theo CI provider. Cần đối chiếu integration đang dùng trước khi coi mọi thành phần đều có dữ liệu. [Tài liệu duration breakdown](https://docs.datadoghq.com/continuous_integration/#duration-breakdown)

Trong bài học, **thời gian phản hồi** là phép đo do nhóm định nghĩa từ một mốc đầu tới kết quả cần dùng. Đây không phải lời khẳng định mọi màn hình Datadog có sẵn một field mang đúng định nghĩa đó.

## 2. Phân biệt các loại chờ

| Loại thời gian | Ví dụ lab | Câu hỏi điều tra |
|---|---|---|
| Chờ dependency | Job test chưa đủ điều kiện vì build chưa xong | Đồ thị phụ thuộc có cần thiết không? |
| Chờ runner | Job đã sẵn sàng nhưng chưa có tài nguyên phù hợp | Queue, label, capacity hoặc giới hạn đồng thời? |
| Chờ phê duyệt | Job/pipeline dừng ở điểm cần người chấp thuận | Chủ ý quy trình hay đầu mối chưa rõ? |
| Chuẩn bị job | Tải image, dependency, khởi tạo môi trường sau khi bắt đầu theo nguồn | Thuộc phần nào trong cách đo của provider? |
| Thực thi công việc | Compile, test, package hoặc lệnh cụ thể | CPU, I/O, dữ liệu, cache hay hành vi mã? |
| Chờ giữa các attempt | Failure kết thúc rồi một lúc sau mới retry | Quyết định hoặc cơ chế retry hoạt động thế nào? |

Không phải mọi khoảng chưa chạy lệnh đều là queue. Một job chưa đủ dependency không nhất thiết đã nằm trong hàng chờ runner. Một khoảng approval có chủ ý cũng không phải bằng chứng thiếu máy.

Các nhãn trong UI cần đọc theo tài liệu của field. Ví dụ Wait time trong explorer có thể nói tới manual approval; không tự coi nó là tất cả loại chờ trong sơ đồ hệ thống. [Tài liệu các facet thời gian của CI Explorer](https://docs.datadoghq.com/continuous_integration/explorer/#default-ci-facets)

Nếu chưa biết một khoảng thuộc loại nào, ghi “chưa phân loại được” và tìm bằng chứng. Không tự lấy duration tổng trừ thời gian command rồi gọi phần còn lại là thời gian thiếu runner.

## 3. Xác minh dữ liệu trước khi giải thích một pipeline

Một phép phân tích cần đúng execution, đúng attempt và đúng tập dữ liệu.

Mẫu phạm vi lab:

```text
Repository: checkout-lab
Pipeline: checkout-pr
Branch / loại trigger: nhánh feature, PR pipeline
Execution / attempt: RUN-LAB-201, attempt đầu
Commit: COMMIT-LAB-X
Cửa sổ: 2026-11-29 09:00–10:00 +07:00
Runner: pool linux-lab, cấu hình được ghi trong hồ sơ
Nguồn: CI provider integration đã chọn
```

Đây là mẫu mô tả, không phải schema API hoặc giá trị có thật.

Đọc một execution đã biết để kiểm tra:

- Commit và loại trigger khớp với câu hỏi.
- Các job kỳ vọng có hiện diện.
- Start/end có thứ tự hợp lý và múi giờ rõ.
- Field queue/run/approval được provider hỗ trợ và thực sự có giá trị.
- Execution là chạy gốc, full retry hay partial retry.
- Log và thông tin runner có được thu thập, có quyền xem và còn dữ liệu.

Dữ liệu thiếu không phải số 0. Một job không có queue field không chứng minh nó được cấp runner ngay. Không thấy log cũng chưa chứng minh job không sinh lỗi.

Với custom pipeline qua public API, Datadog yêu cầu ID riêng cho execution và mô hình parent/child nhất quán; việc tái dùng ID có thể làm UI hiển thị dữ liệu sai execution. Hướng dẫn này dành cho đường API, các integration provider có thể khác. [Tài liệu Pipeline Data Model and Execution Types](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/)

Không sửa payload hay ID chỉ để làm biểu đồ đẹp trong một bài đọc. Trước tiên ghi lại dấu hiệu dữ liệu chưa đáng tin và giao đầu mối thu thập xác minh.

## 4. Đi từ tổng quan tới execution cụ thể trong Datadog

CI/CD Optimization hợp nhất trải nghiệm pipeline và test. Với câu hỏi thời gian pipeline, bắt đầu ở pipeline executions; khi cần đi sâu lỗi kiểm thử, bổ sung dữ liệu test tương ứng. [Tài liệu CI/CD Optimization](https://docs.datadoghq.com/cicd/)

Một trình tự điều tra:

1. Chọn repository, pipeline, branch và khoảng thời gian.
2. Tách loại trigger hoặc runner nếu chúng có hành vi khác nhau.
3. Xem xu hướng và phân bố trước khi mở một mẫu execution.
4. Mở execution chậm hoặc lỗi, kiểm tra flame graph/span list và thuộc tính.
5. Chuyển mức pipeline sang job/step/command theo câu hỏi.
6. Mở logs hoặc nguồn provider khi dữ liệu đã được liên kết.
7. So sánh với execution phù hợp, ghi bằng chứng và giới hạn.

Danh sách Pipelines được tài liệu mô tả theo thống kê default branch trong khoảng chọn; vì vậy không tự coi số tổng ở đó là tất cả PR execution. Kiểm tra branch và phạm vi thực tế của view. [Tài liệu Search and Manage CI Pipelines](https://docs.datadoghq.com/continuous_integration/search/)

Ví dụ query lab ở explorer, khi các field tương ứng tồn tại:

```text
ci_level:pipeline @ci.pipeline.name:"checkout-pr" @git.branch:main
```

Muốn tập trung vào failure:

```text
ci_level:pipeline @ci.pipeline.name:"checkout-pr" @git.branch:main @ci.status:error
```

Tên pipeline là dữ liệu tự dựng. Query minh họa cần được kiểm tra trên một event đã biết; không có kết quả có thể do tên/field, scope, quyền hoặc thời gian không đúng.

Cú pháp attribute dùng tiền tố `@`; các Boolean operators và tìm attribute có quy tắc phân biệt hoa thường. Dùng facet panel rồi đọc lại query là cách tránh đoán tên field. [Tài liệu CI Visibility Search Syntax](https://docs.datadoghq.com/continuous_integration/explorer/search_syntax/)

Không dùng cùng một truy vấn trộn mọi mức pipeline và job để đếm “số pipeline”. Mỗi mức trả lời một câu hỏi khác.

## 5. Dựng timeline cho một execution trước khi cộng thời gian

Dữ liệu tự dựng sau giả sử chỉ có các khoảng được mô tả, không retry:

| Mốc +07:00 | Diễn biến |
|---|---|
| 09:00 | Yêu cầu pipeline được gửi |
| 09:04 | Build bắt đầu sau khoảng chờ tài nguyên ban đầu |
| 09:10 | Build kết thúc, hai job test đủ dependency |
| 09:10–09:18 | Test A chạy 8 phút |
| 09:10–09:12 | Test B chờ runner phù hợp |
| 09:12–09:17 | Test B chạy 5 phút |
| 09:18–09:25 | Điểm phê duyệt giữ luồng trước package |
| 09:25–09:28 | Package chạy 3 phút, có kết quả cuối |

Theo mô hình này:

```text
Thời gian từ yêu cầu tới kết quả = 28 phút
Chờ tài nguyên ban đầu = 4 phút
Build = 6 phút
Đoạn hai nhánh test = max(8, 2 + 5) = 8 phút
Phê duyệt = 7 phút
Package = 3 phút

4 + 6 + 8 + 7 + 3 = 28 phút
```

Tổng thời gian chạy của job là 6 + 8 + 5 + 3 = 22 job-phút. Đây không phải 22 phút trôi qua nối tiếp vì hai job test chồng nhau.

Queue của B là 2 phút nhưng không kéo dài thời điểm package trong mô hình: B vẫn kết thúc trước A. Tối ưu queue B có thể có ích cho mục tiêu khác, nhưng không tự làm kết quả cuối tới sớm hơn.

Bảng là cách tính cho tình huống lab với mốc đã biết, không quy định rằng mọi field duration Datadog luôn thỏa một phép cộng giống vậy. Đối chiếu semantics, overlap và phạm vi trước khi lập công thức với dữ liệu thật.

## 6. Critical path chỉ ra nơi quyết định thời điểm hoàn tất

Critical path là đường phụ thuộc dài nhất quyết định thời gian của execution trong mô hình. Datadog có thể làm nổi bật đường này và cung cấp `@ci.on_critical_path`, `@ci.critical_path.exclusive_time` ở mức job. [Tài liệu Identify CI Jobs on the Critical Path](https://docs.datadoghq.com/continuous_integration/guides/identify_highest_impact_jobs_with_critical_path/)

Với ví dụ ở trên:

```mermaid
flowchart LR
    Q["Chờ đầu: 4 phút"] --> B["Build: 6 phút"]
    B --> A["Test A: 8 phút"]
    B --> QB["Queue B: 2 phút"]
    QB --> T["Test B: 5 phút"]
    A --> W["Phê duyệt: 7 phút"]
    T --> W
    W --> P["Package: 3 phút"]
```

Đây là sơ đồ mô tả thời gian lab, không phải hình graph native xuất từ Datadog.

Nếu A giảm từ 8 xuống 4 phút, đoạn test còn max(4, 2 + 5) = 7 phút. Pipeline chỉ giảm 1 phút, từ 28 xuống 27, vì đường B trở thành ràng buộc.

Nếu B hết queue nhưng A giữ 8 phút, đoạn test vẫn 8 phút. Nếu giảm thời gian phê duyệt 3 phút trong điều kiện được phép, pipeline giảm 3 phút theo mô hình.

Cần đọc critical path cùng điều kiện vận hành. Một approval có chủ ý không được tự xóa chỉ để giảm số; queue cũng cần xem theo runner class và mục tiêu coverage. Sau một cải thiện, đường quyết định có thể thay đổi.

Không hiểu exclusive time như lời hứa cứ giảm một job bao nhiêu thì pipeline giảm bấy nhiêu. Đồ thị, overlap và nhánh cạnh tranh đặt giới hạn cho hiệu quả.

## 7. Xem phân bố và tập execution có thể so sánh

Một execution giúp hiểu cơ chế; một tập đủ phù hợp giúp biết vấn đề có lặp lại và đáng ưu tiên không.

Baseline tự dựng:

```text
Cùng pipeline, branch/trigger và loại runner.
Cùng cách đếm attempt và trạng thái.
Cửa sổ so sánh được ghi rõ.
Xem median cùng p90/p95 khi có đủ mẫu.
Đọc số mẫu, số thiếu dữ liệu và tập execution bị loại.
```

Không cộng p95 queue với p95 runtime rồi gọi đó là p95 thời gian hoàn tất. Hai percentile có thể đến từ những execution khác nhau. Nếu cần phân bố tổng, tính trên các khoảng tổng của từng execution đúng định nghĩa.

Cũng không lấy trung bình duration mọi execution mà bỏ qua status. Failure sớm có thể làm mean giảm, dù người phát triển cần nhiều lần chạy hơn để có một kết quả dùng được.

Một pipeline release có approval không so trực tiếp với PR pipeline không approval. Cache lạnh, thay đổi lớn, matrix khác hoặc runner khác đều có thể làm cơ cấu thời gian đổi.

Ghi thay đổi chính sách trong kỳ: fail-fast, cancel run cũ, thêm job, đổi retry hoặc đổi phạm vi test. Một đường duration đẹp hơn sau khi giảm việc phải làm chưa tự chứng minh cùng mức kiểm tra đã được thực hiện nhanh hơn.
## 8. Điều tra queue theo readiness, runner và giới hạn đồng thời

Một khoảng queue cao là dấu hiệu cần giải thích, chưa phải kết luận “mua thêm runner”.

Dùng một job có queue đã xác nhận và đặt các câu hỏi:

| Giả thuyết | Bằng chứng nên tìm |
|---|---|
| Thiếu capacity cho lớp runner này | Số job đủ điều kiện chờ cùng lúc, runner khả dụng, giới hạn được áp dụng |
| Label hoặc điều kiện runner không khớp | Yêu cầu của job và tập runner thực sự đủ điều kiện |
| Autoscaling khởi tạo chậm | Mốc cấp tài nguyên, đăng ký runner, sẵn sàng và bắt đầu job |
| Giới hạn concurrency chủ ý | Cấu hình khóa/concurrency, job đang giữ quyền chạy |
| Dependency hoặc approval chưa xong | Mốc đủ điều kiện và đồ thị thực thi |
| Provider hoặc integration báo mốc khác kỳ vọng | Timestamp ở nguồn, định nghĩa field và dữ liệu thiếu |

Đây là bảng giả thuyết điều tra, không khẳng định Datadog tự thu thập đủ mọi cột với mọi provider.

Nếu có metric hạ tầng được liên kết cho integration đang dùng, xem CPU, memory hoặc sức khỏe runner theo đúng host và cửa sổ. Nếu chưa có correlation, đối chiếu nguồn khác được phép xem; đừng dùng biểu đồ toàn bộ runner để kết luận về một pool cụ thể.

Runner rảnh không nhất thiết đủ điều kiện cho job: khác hệ điều hành, kiến trúc, label hoặc quyền có thể khiến nó không dùng được. Ngược lại, runner bận không tự chứng minh thiếu capacity nếu chính sách chỉ cho một job của nhóm chạy mỗi lần.

Một queue tăng vào giờ cao điểm nên được so với số job đến và thời gian phục vụ. Tuy nhiên, tránh lấy các giá trị trung bình ở hai cửa sổ khác nhau để suy ra chính xác cần thêm bao nhiêu runner.

Biện pháp có thể là sửa label, điều chỉnh lịch workload, giảm công việc lặp, thay giới hạn đã lỗi thời hoặc bổ sung capacity. Chọn theo bằng chứng và ràng buộc tổ chức; không tăng mức song song trước khi biết downstream có chịu được tải hay không.

## 9. Tách thời gian chạy thành chuẩn bị, lệnh và thu dọn

Một job tên `tests` có thể làm nhiều việc trước khi test runner bắt đầu.

Ví dụ lab:

| Phần nối tiếp trong job | Thời gian |
|---|---:|
| Lấy dependency và chuẩn bị môi trường | 5 phút |
| Khởi động dịch vụ phục vụ test | 2 phút |
| Chạy test | 4 phút |
| Thu thập và upload report | 1 phút |
| Tổng | 12 phút |

Nếu test được tối ưu 25%, phần chạy test giảm 1 phút và job còn 11 phút. Không tự báo job nhanh hơn 25%.

Datadog có custom commands để đo phần lệnh riêng trong pipeline trace, giúp phân biệt với setup/teardown của job. Khả năng này có điều kiện hỗ trợ và cấu hình theo provider. [Tài liệu Adding Custom Commands to Pipeline Traces](https://docs.datadoghq.com/continuous_integration/pipelines/custom_commands/)

Cú pháp tham chiếu:

```text
datadog-ci trace --name "<TEN_DOAN_CONG_VIEC>" -- <LENH_CAN_DO>
```

Đây là ví dụ để đọc. Wrapper thực thi lệnh bên trong và có thể gửi dữ liệu khi được cấu hình; không cần chạy nó để hoàn thành bài học.

Phân tích có thể đi theo từng phần:

- Chuẩn bị chậm: kiểm tra cache hit/miss, kích thước dependency hoặc image, phiên bản và nguồn tải.
- Test chậm: xem dữ liệu Test Optimization nếu đã thiết lập, configuration, suite/test cụ thể.
- Upload chậm: kiểm tra kích thước artifact, kết nối và cách lưu, thay vì quy toàn bộ cho test.
- Lệnh dùng tài nguyên cao: đối chiếu CPU/I/O/memory và workload với điều kiện quan sát được.

Cache cần kiểm tra đúng nội dung và khóa, không chỉ tỷ lệ hit. Một cache cho kết quả sai hoặc che thiếu dependency có thể làm job nhanh hơn nhưng giảm tính đúng của kiểm thử.

Nếu giai đoạn chưa được đo, ghi giới hạn và đề xuất một đoạn đo có mục tiêu. Không tạo quá nhiều span/tag động không phục vụ câu hỏi chỉ để trace trông chi tiết.

## 10. Tìm failure có tác dụng quyết định

Một pipeline đỏ thường có nhiều job không success, nhưng không phải mỗi hàng đều là một nguyên nhân độc lập.

Ví dụ tự dựng:

```text
build: error — compilation không hoàn tất
unit-tests: skipped — dependency build không đáp ứng
integration-tests: canceled — chính sách fail-fast trong tình huống lab
package: skipped — đầu vào cần thiết không có
```

Bắt đầu từ failure của build và log phù hợp. Không báo bốn lỗi độc lập hoặc kết luận cả unit và integration tests đều có assertion fail.

Những câu hỏi cần trả lời:

1. Job nào thực sự đã chạy và thất bại?
2. Job nào bị bỏ qua, hủy hoặc block vì điều kiện khác?
3. Failure nào làm luồng không thể hoàn thành theo quy tắc đã đặt?
4. Có nhiều failure độc lập cần điều tra song song không?
5. Dòng lỗi cuối là nguyên nhân hay chỉ thông báo wrapper trả exit code khác 0?

“Job kết thúc đầu tiên” không luôn là nguyên nhân đầu tiên. Thứ tự ingestion và đồng hồ cũng có thể khác thứ tự thực; cần xem log nguồn, mốc và cơ chế.

Phân loại công việc theo bằng chứng:

| Dấu hiệu lab | Hướng điều tra ban đầu |
|---|---|
| Compile error lặp ở cùng vị trí | Mã, dependency, toolchain hoặc cấu hình build |
| Test assertion không đạt | Test, code và dữ liệu/configuration tương ứng |
| Không lấy được image hoặc dependency | Truy cập, credentials, registry, mạng và môi trường |
| Runner mất kết nối | Hạ tầng, provider hoặc vòng đời runner |
| Script không tìm thấy file | Working directory, artifact, điều kiện và script |
| Timeout toàn job | Phần thực thi, thời gian chờ bên trong và giới hạn đã đặt |

Bảng là hướng điều tra, không tự kết luận ownership hoặc nguyên nhân chỉ từ một câu error.

Nếu failure ở đường deploy hoặc thao tác có side effect, xem trạng thái hệ thống và idempotency trước khi đề xuất chạy lại. Không coi một lần retry là phép đọc vô hại.

## 11. Dùng Logs Analysis để phân nhóm, rồi đọc bằng chứng

Datadog Logs Analysis dùng log liên quan để tạo thông điệp và phân loại domain/subdomain. Các domain được mô tả gồm `code`, `platform`, `unknown`; facet như `@error.message`, `@error.domain`, `@error.subdomain` được dùng ở mức job. [Tài liệu CI Jobs Failure Analysis](https://docs.datadoghq.com/continuous_integration/guides/use_ci_jobs_failure_analysis/)

Query lab để xem nhóm job lỗi, khi nguồn có các field đó:

```text
ci_level:job @ci.pipeline.name:"checkout-pr" @ci.status:error
```

Sau đó có thể group theo error domain/subdomain trong view hỗ trợ. Đừng lấy domain suy đoán rồi sửa mọi lỗi theo cùng một cách.

Phân loại hỗ trợ ưu tiên triage, nhưng chưa chứng minh đầy đủ cơ chế. Một timeout có thể liên quan mạng, tải, deadline hoặc dependency; một lỗi credentials có thể là secret thiếu, sai scope, hết hạn hoặc sai môi trường.

Nếu nguồn có thông tin provider riêng, giữ phân biệt giữa nhãn provider và nhãn tăng cường. Ví dụ tài liệu GitLab lưu `error.provider_message`, `error.provider_domain` cho lỗi do GitLab cung cấp; các nhãn này không mặc định dùng cùng taxonomy với Logs Analysis. [Tài liệu lỗi GitLab](https://docs.datadoghq.com/continuous_integration/pipelines/gitlab/#view-error-messages-for-pipeline-failures)

Tài liệu Logs Analysis mô tả “relevant” dựa trên so sánh với log của các execution thành công trước. Vì vậy relevant không có nghĩa dòng đó chắc là nguyên nhân; vẫn cần đọc chuỗi sự kiện. [Tài liệu cách xác định relevant logs](https://docs.datadoghq.com/continuous_integration/guides/use_ci_jobs_failure_analysis/#how-does-ci-visibility-identify-the-relevant-logs-of-a-ci-job)

Một failure được gắn `unknown` nên giữ như chưa phân loại, không tự chuyển thành lỗi ứng dụng để mọi hàng đều có owner code.

Log có thể chứa đường dẫn, đầu ra công cụ hoặc dữ liệu nhạy cảm. Chỉ liên kết/trích phần cần thiết theo quyền và chính sách tổ chức; đừng chép token vào hồ sơ điều tra.

## 12. Retry thay đổi cả thời gian lẫn cách đếm

Một retry có thể là full pipeline, một phần job hoặc một stage theo provider và cơ chế. Cùng commit không có nghĩa cùng execution.

Mô hình public API của Datadog dùng ID khác cho full/partial retry và có `previous_attempt` để liên kết. Partial retry có phạm vi thời gian riêng, không gộp lại cả attempt trước; integration provider có thể có cách biểu diễn tương ứng khác. [Tài liệu retry execution types](https://docs.datadoghq.com/continuous_integration/guides/pipeline_data_model/#full-retries)

Ví dụ thời gian tự dựng:

```text
Attempt 1: 10:00–10:08, failure
Chờ quyết định/chạy lại: 10:08–10:15
Attempt 2: 10:15–10:20, success

Thời gian attempt: 8 phút và 5 phút
Thời gian từ đầu tới kết quả đạt: 20 phút
Khoảng giữa attempts: 7 phút
```

Không dùng duration 5 phút của attempt cuối để báo người phát triển chỉ chờ 5 phút. Cũng không coi 20 phút là tổng công việc runner nếu có job song song hoặc chỉ retry một phần.

Datadog Automatic Job Retries dùng classifier để yêu cầu retry qua CI provider và cần bật với các điều kiện tương ứng. Có thể nhận diện các job thuộc cơ chế này bằng `@ci.job.retry_reason:auto_retry`. [Tài liệu Automatic Job Retries](https://docs.datadoghq.com/continuous_integration/pipelines/automatic_retries/)

Query tham chiếu:

```text
ci_level:job @ci.job.retry_reason:auto_retry
```

Hành vi phụ thuộc provider. Tài liệu GitHub Actions nêu retry chờ workflow kết thúc và có thể rerun toàn bộ failed jobs cùng nhau, kể cả job không được phân loại retriable, do giới hạn API provider. Không mô tả cơ chế như thể luôn chỉ chạy đúng một job lỗi tạm thời. [Tài liệu GitHub Actions automatic retries](https://docs.datadoghq.com/continuous_integration/pipelines/automatic_retries/#github-actions-automatic-job-retries)

Retry thành công không tự chứng minh failure trước là flaky test hoặc không có defect. So sánh điều kiện giữa attempts: runner, dependency, cache, môi trường ngoài và artifact có thực sự giữ nguyên không?

Trước bật retry, xác định giới hạn, side effect, quyền cần thiết và cách xem failure đầu. Tăng tỷ lệ xanh cuối cùng có thể đi cùng tăng tải queue hoặc trì hoãn phát hiện một vấn đề lặp lại.

## 13. Tỷ lệ thất bại cần mẫu số và trạng thái rõ

Một tỷ lệ pipeline error cần định nghĩa tập đếm. Có ít nhất ba câu hỏi:

- Bao nhiêu lượt yêu cầu gốc không đạt ngay lần đầu?
- Bao nhiêu lượt vẫn không đạt sau chính sách retry?
- Bao nhiêu execution/attempt được thu thập có trạng thái error?

Ví dụ tự dựng với 100 yêu cầu gốc, tất cả đã hoàn tất, không có canceled/skipped trong tập này:

```text
Lần đầu:
80 success, 20 error.

Sau đó:
15 trong 20 yêu cầu được retry một lần và success.
5 yêu cầu còn error cuối cùng.
```

Cách đếm:

| Đại lượng | Cách tính trong ví dụ |
|---|---|
| Failure lần đầu theo yêu cầu gốc | 20/100 = 20% |
| Failure cuối theo yêu cầu gốc | 5/100 = 5% |
| Error trên mọi attempt đã nêu | 20/115 ≈ 17,39% |
| Số execution/attempt | 100 + 15 = 115 |

Cả ba tỷ lệ khác nhau mà không mâu thuẫn. Chúng nói về đơn vị và chính sách khác nhau.

Khi có canceled, running, blocked hoặc skipped, quyết định cách trình bày từng trạng thái. Một run bị hủy vì commit mới có thể không là defect; một run bị hủy do chờ quá lâu có thể phản ánh trải nghiệm tệ. Không lặng lẽ gộp cả hai thành success hoặc error.

Nếu tính failure trên success + error đã hoàn tất, đồng thời báo số canceled/blocked/running ngoài mẫu số để người đọc biết phần bị loại. Không coi công thức đó luôn là cách mặc định của mọi view Datadog; cần đối chiếu số đếm và định nghĩa.

Một failure rate giảm cùng duration giảm có thể do fail-fast hoặc cancel run cũ làm tập quan sát đổi. Kiểm tra workload, chính sách và số kết quả dùng được trước khi gọi đó là cải thiện reliability.
## 14. So sánh execution chậm hoặc lỗi với một mẫu phù hợp

Một phép so sánh hữu ích cần giữ đủ điều kiện để giải thích khác biệt. “Cùng tên pipeline” chưa bảo đảm cùng workload.

Hồ sơ so sánh lab:

| Điều kiện | Execution A | Execution B |
|---|---|---|
| Loại trigger | PR | PR |
| Runner class | Linux lab cùng lớp | Linux lab cùng lớp |
| Cấu hình workflow | Phiên bản được ghi | Có thay đổi nào không? |
| Phạm vi công việc | Build và cùng tập test dự kiến | Có job mới hoặc job bị bỏ không? |
| Cache | Trạng thái cần ghi | Có khác A không? |
| Retry | Attempt đầu | Attempt đầu hay partial retry? |
| Thời điểm | Ngoài giờ tải cao | Trong giờ tải cao? |
| Kết quả | Success | Success/error theo nguồn |

Bảng không yêu cầu hai execution phải hoàn toàn giống nhau. Nó giúp người đọc biết khác biệt nào cần xét trước khi quy mọi biến động cho commit.

Giả sử B chậm hơn A 8 phút, phần lệnh test không đổi nhưng queue trên đúng runner pool tăng 8 phút. Có thể ưu tiên điều tra queue. Chưa được kết luận code B làm test chậm chỉ vì nó là commit mới hơn.

Nếu runtime tăng cùng lúc dependency image đổi, cache lạnh và runner đổi lớp, cần tách các giả thuyết. Một lần rollback đồng thời đảo cả ba không tự chứng minh yếu tố nào quyết định.

Bằng chứng nên gồm query/filter, cửa sổ, execution/attempt, mốc và nguồn log quan trọng. Dùng giả thuyết có điều kiện:

```text
Quan sát:
Queue của lớp runner lab tăng, thời gian command trong tập so sánh chưa đổi rõ.

Giả thuyết:
Capacity hoặc giới hạn concurrency của lớp runner là yếu tố cần kiểm tra.

Việc xác minh:
Đối chiếu job đủ điều kiện chờ, runner phù hợp và chính sách concurrency
trong cùng cửa sổ; kiểm tra metadata và mốc của nguồn.

Chưa kết luận:
Cần thêm bao nhiêu runner, hay mọi pipeline đều chịu cùng tác động.
```

Không ghép log của attempt cuối với span của attempt đầu rồi coi đó là một chuỗi liên tục. Commit là ngữ cảnh quan trọng; execution và attempt vẫn phải được giữ rõ.

## 15. Ưu tiên cải thiện theo tác động lên mục tiêu

Một bảng ưu tiên nên phân biệt vấn đề và biện pháp:

| Phát hiện được hỗ trợ | Hướng cải thiện cần đánh giá | Bằng chứng xác minh |
|---|---|---|
| Queue cao do runner label không khớp | Sửa yêu cầu hoặc tập runner đúng trách nhiệm | Job vào đúng pool, chờ giảm mà không sai môi trường |
| Queue cao ở giờ cao điểm | Lập lịch, concurrency hoặc capacity phù hợp | Phân bố queue và tài nguyên trong cùng workload |
| Dependency download nằm trên đường hoàn tất | Cache hoặc cách chuẩn bị có kiểm soát | Thời gian phần đó giảm, dependency đúng và failure không tăng |
| Job chậm trên critical path | Tối ưu lệnh, dữ liệu hoặc chia việc phù hợp | Wall time thực giảm, critical path mới được hiểu |
| Assertion lỗi ổn định | Sửa mã/test theo contract | Trường hợp lỗi đã biết được kiểm chứng, không chỉ rerun tới pass |
| Môi trường lỗi lặp lại | Sửa image, quyền, dependency hoặc hạ tầng theo nguyên nhân | Failure cùng loại giảm và có bằng chứng nguồn |
| Approval chờ do thiếu đầu mối | Làm rõ phân công và giờ phản hồi | Thời gian chờ giảm trong khi điều kiện phê duyệt vẫn được giữ |

Đây là các khả năng để thảo luận khi có bằng chứng, không phải danh sách thay đổi tự động phải áp dụng.

Một việc tiết kiệm nhiều job-phút nhưng ít wall time có thể vẫn đáng làm để giảm tài nguyên. Một việc giảm thời gian phản hồi có thể tăng nhu cầu đồng thời. Nêu cả mục tiêu và trade-off thay vì gọi chung “nhanh hơn”.

Để đánh giá ưu tiên, ghi tần suất, số execution chịu tác động, mức ảnh hưởng, công sức và ràng buộc. Không lấy một execution cực chậm làm ước tính trực tiếp cho mọi pipeline trong tháng.

Chọn một thay đổi pilot để dễ đánh giá. Nếu buộc phải đổi nhiều yếu tố cùng lúc nhằm giảm gián đoạn, ghi rõ giới hạn tách hiệu quả; vẫn giữ baseline và bằng chứng sau thay đổi.

Điều kiện dừng hoặc điều chỉnh cũng cần rõ. Ví dụ cache làm tăng lỗi không tái lập hoặc tăng song song gây downstream quá tải là lý do xem lại phương án, dù median duration đang giảm.

## 16. Xây view và monitor có thể dẫn tới hành động

Một view phục vụ đội CI nên kết nối số tổng với các execution phía sau:

| Thành phần dự kiến | Mục đích |
|---|---|
| Số execution theo status | Biết tập dữ liệu và phần chưa có kết quả |
| Phân bố thời gian đã định nghĩa | Phát hiện xu hướng và đuôi chậm |
| Queue theo runner class/pipeline | Tách vấn đề tài nguyên và routing |
| Approval wait riêng | Hiểu phần thuộc quy trình |
| Job trên critical path | Chọn nơi tác động tới thời gian hoàn tất |
| Failure theo nhóm đã xác minh | Tập trung vấn đề lặp lại |
| Retry và first-attempt result | Không để final success che bất ổn |
| Link execution/provider/log | Cho phép đọc lại bằng chứng |

Đây là thiết kế báo cáo tự dựng; chỉ dùng field và phép tổng hợp thực sự có trong nguồn. Không vẽ một cột thiếu dữ liệu thành 0.

Datadog CI Pipeline monitors cho phép chọn mức event và đánh giá count, facet hoặc measure. Có thể dùng formulas để tính error rate từ số failed events và tổng events trong cùng scope. [Tài liệu CI/CD & Test Monitor](https://docs.datadoghq.com/monitors/types/ci/)

Khi tạo một monitor thật theo quy trình tổ chức, xác định rõ:

```text
Scope:
Repository / pipeline / branch / trigger / event level.

Điều kiện:
Ngưỡng gắn với hành động cần có; cửa sổ và số mẫu phù hợp.

Người nhận:
Đầu mối có khả năng đọc dữ liệu và xử lý.

Bằng chứng:
Execution link, query và runbook cần dùng.

Ngoại lệ:
Canceled, partial retry, lịch approval, thiếu dữ liệu.
```

Bài này chỉ thiết kế, không tạo monitor hoặc gửi notification.

Một count failure tuyệt đối có thể tăng khi số run tăng dù tỷ lệ không đổi. Một tỷ lệ trên quá ít run có thể dao động lớn. Cần xem cả tần suất, mẫu số và hậu quả trước khi chọn điều kiện cảnh báo.

Không page người trực production cho mọi lỗi feature branch nếu tổ chức chưa xác định hành động khẩn cấp tương ứng. Người nhận cần biết đây là vấn đề CI, code hay luồng phát hành, cùng bước điều tra đầu.

Với default branch không có run mới, không kết luận pipeline khỏe chỉ vì không có error event. Có thể không có công việc, lịch thay đổi hoặc ingestion gặp vấn đề; chọn cách theo dõi phù hợp với kỳ vọng hoạt động.

## 17. Bài thực hành: một pipeline chậm, một failure và một retry

Bài thực hành có thể làm bằng bảng và bản nháp. Không cần chạy workflow hoặc gửi dữ liệu tới Datadog.

### 17.1. Phân tích thời gian của execution thành công

Dùng timeline:

```text
11:00 — Gửi yêu cầu.
11:03 — Build bắt đầu.
11:09 — Build hoàn tất.
11:09–11:18 — Test A chạy.
11:09–11:13 — Test B chờ runner.
11:13–11:19 — Test B chạy.
11:19–11:24 — Chờ phê duyệt.
11:24–11:27 — Package chạy.
```

Theo các giả định lab, không có khoảng khác hoặc retry:

```text
Thời gian từ yêu cầu tới kết quả = 27 phút.
Đoạn test = max(9, 4 + 6) = 10 phút.
Tổng job-time = 6 + 9 + 6 + 3 = 24 job-phút.
```

Đường B kéo dài thời điểm bắt đầu approval. Tuy vậy, nếu giảm queue B từ 4 xuống 0 mà A giữ 9, đoạn test thành 9 phút và chỉ tiết kiệm 1 phút cho kết quả cuối.

Người học cần giải thích vì sao tiết kiệm 4 phút queue của một job không đồng nghĩa tiết kiệm 4 phút pipeline trong mô hình này.

### 17.2. Đưa ra giả thuyết queue

Dữ kiện bổ sung:

```text
Test B yêu cầu một lớp runner riêng.
Trong cùng cửa sổ có nhiều job khác chờ lớp đó.
Một pool runner khác đang rảnh nhưng chưa biết có đủ điều kiện cho Test B.
```

Đề xuất dữ liệu cần kiểm tra: labels, yêu cầu hệ điều hành/tài nguyên, concurrency, runner sẵn sàng và thời điểm đủ dependency.

Không tự kết luận pool rảnh có thể dùng ngay hoặc một con số cụ thể về capacity phải mua. Viết điều kiện cần đáp ứng trước khi thay đổi.

### 17.3. Phân tích execution thất bại riêng

Một execution khác cùng pipeline có dữ liệu lab:

```text
12:00 — Yêu cầu run.
12:02–12:05 — Build chạy và failure do không lấy được dependency.
Test A / B — Không chạy vì điều kiện phía trước chưa đạt.
Package — Không chạy.
```

Thời gian tới failure là 5 phút. Nó ngắn hơn execution thành công 27 phút nhưng không có kết quả kiểm thử cần dùng.

Hồ sơ điều tra cần gồm:

- Message và log liên quan tới dependency.
- Mã/phiên bản, nguồn tải và tình trạng quyền/kết nối.
- Job chưa chạy và lý do, thay vì gán assertion failure cho chúng.
- Điều đã xác nhận và giả thuyết cần kiểm tra.

Nếu classifier gợi ý lỗi platform/dependencies, dùng nó làm hướng triage và đối chiếu nguồn; không bỏ qua cấu hình dependency hoặc thay đổi mã chỉ vì nhãn đó.

### 17.4. Theo dõi retry

Giả sử sau xử lý điều kiện lab, một full retry được gửi lúc 12:15 và có kết quả đạt lúc 12:40.

```text
Attempt đầu: từ 12:00 tới 12:05 = 5 phút tới failure.
Khoảng chờ retry: 12:05–12:15 = 10 phút.
Attempt sau: từ 12:15 tới 12:40 = 25 phút tới success.
Từ yêu cầu đầu tới kết quả đạt: 40 phút.
```

Người học cần giữ cả failure đầu và success sau. Không chỉ báo “pipeline đạt trong 25 phút” nếu câu hỏi là người phát triển đã chờ bao lâu từ yêu cầu đầu.

Nếu retry chỉ một phần, không dùng mô hình full retry trên để tính mà không xem phạm vi job. Đọc lại ID/attempt và cách nguồn báo thời gian.

### 17.5. Viết bản đề xuất ngắn

Một sản phẩm bài tập phù hợp:

```text
Phát hiện:
Có queue ở lớp runner riêng; phần queue B chỉ tác động một phần wall time
do nhánh A chạy song song. Failure khác xảy ra khi lấy dependency.

Đề xuất 1:
Xác minh routing/capacity/concurrency của lớp runner B.
Đánh giá bằng queue cùng scope và thời gian hoàn tất, giữ cấu hình kiểm thử.

Đề xuất 2:
Điều tra dependency failure theo log và điều kiện môi trường.
Giữ kết quả đầu, retry và thời gian tới kết quả đạt trong báo cáo.

Chưa đủ bằng chứng:
Tăng capacity mọi pool; bỏ job test; gọi mọi failure là defect của commit mới.
```

Đây là đề xuất từ dữ liệu tự dựng, chưa phải thay đổi đã kiểm chứng. Người đọc cần thấy rõ bằng chứng nào tiếp theo sẽ quyết định phương án.

## 18. Những lỗi phân tích thường gặp

| Nhầm lẫn | Cách xử lý phù hợp |
|---|---|
| Mọi khoảng chưa chạy lệnh đều là queue | Phân biệt dependency, runner, approval và chuẩn bị theo nguồn |
| Tổng job duration bằng pipeline wall time | Dựng đồ thị và tính overlap |
| Giảm job dài nhất bao nhiêu thì pipeline giảm bấy nhiêu | Xem critical path và nhánh cạnh tranh |
| p95 tổng bằng tổng các p95 thành phần | Tính tổng ở từng execution rồi mới lấy phân bố |
| Mean duration giảm là pipeline tốt hơn | Kiểm tra status, fail-fast, retry, workload và kết quả dùng được |
| Không có queue field nghĩa là queue bằng 0 | Xác minh hỗ trợ provider và coverage |
| Exit code khác 0 là root cause đầy đủ | Truy ngược lỗi thực và các điều kiện liên quan |
| Job skipped/canceled đều là lỗi độc lập | Đọc dependency và chính sách hủy/bỏ qua |
| Nhãn classifier chứng minh ai phải chịu lỗi | Đối chiếu log, cấu hình và cơ chế trước khi giao việc |
| Retry pass chứng minh failure đầu không đáng sửa | Theo dõi điều kiện, công việc thêm và mức lặp lại |
| Cùng commit là cùng execution | Giữ run ID, attempt, trigger và scope |
| Error rate chỉ có một mẫu số đúng cho mọi mục tiêu | Ghi rõ yêu cầu gốc, final result hay mọi attempt |
| Thêm runner luôn sửa được thời gian chờ | Kiểm tra label, concurrency, dependency và approval |
| Cache hit cao chứng minh pipeline đúng và nhanh | Kiểm tra dữ liệu cache, key và kết quả thực thi |

Khi không giải thích được một số liệu, quay lại đối tượng và định nghĩa trước khi chỉnh dashboard. Một phép tổng hợp đúng cú pháp vẫn có thể trả lời sai câu hỏi.

## 19. Mẫu bàn giao và tiêu chí hoàn thành

Mẫu tự dựng để đọc và điền:

```text
Repository / pipeline / branch / trigger:
Provider / runner class:
Cửa sổ, ngày và timezone:
Execution / attempt / commit:
Coverage và phần dữ liệu thiếu:

Mục tiêu:
Mốc đầu và mốc kết thúc:
Định nghĩa thời gian phản hồi:
Queue / execution / approval / khoảng khác theo nguồn:
Đồ thị job và critical path:
Tổng job-time / thời gian trôi qua:
Giới hạn overlap hoặc chưa phân loại:

Status và failure có tác dụng quyết định:
Job bị skipped / canceled / blocked và lý do:
Error message / provider info / classifier:
Log và bằng chứng liên quan:
Retry: cơ chế, phạm vi, kết quả và thời gian chờ:
Mẫu số cho từng tỷ lệ:

So sánh baseline:
Giả thuyết và bằng chứng cần kiểm tra:
Thay đổi pilot:
Owner / mốc xem lại:
Điều kiện chấp nhận và điều kiện dừng:
Wall time, reliability, tài nguyên cần đọc lại:
```

Người học hoàn thành bài khi có thể dựng timeline từ mốc thực, phân biệt các loại chờ và chọn đúng nơi cải thiện thời gian hoàn tất. Với failure, cần truy được job liên quan, giữ khác biệt giữa lỗi, hủy và bỏ qua, rồi giải thích retry ảnh hưởng thế nào tới thời gian và mẫu số.

Datadog giúp nối xu hướng với execution, job, log và nguồn quan sát liên quan. Giá trị của phân tích nằm ở việc biến dữ liệu đó thành giả thuyết rõ, cải thiện có mục tiêu và bằng chứng đủ để biết pipeline đã tốt hơn ở khía cạnh nào.
