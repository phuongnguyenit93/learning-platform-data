# Đo thời gian phản hồi của bộ test từ commit đến kết quả

Thời gian phản hồi của bộ test cho biết một thay đổi cần chờ bao lâu kể từ khi CI tiếp nhận commit đến khi nhóm nhận được kết quả kiểm thử có thể hành động. Đây là chỉ số vận hành quan trọng của CI/CD: phản hồi quá chậm kéo dài vòng lặp sửa lỗi, trì hoãn review và làm chậm quyết định merge.

Thời gian này không chỉ gồm lúc test chạy. Queue chờ runner, checkout, tải dependency, dựng môi trường, chuẩn bị dữ liệu, thu thập artifact và công bố report đều ảnh hưởng đến thời điểm developer nhận được kết quả. Đo riêng từng giai đoạn giúp xác định đúng bottleneck và cải thiện feedback loop mà vẫn giữ độ tin cậy của kiểm thử.

## 1. Khái niệm thời gian phản hồi từ commit đến kết quả

Thời gian phản hồi từ commit đến kết quả là khoảng thời gian từ lúc CI tiếp nhận commit đến lúc kết quả kiểm thử được công bố.

Một pipeline có thể chạy test trong vài phút nhưng mất thêm nhiều phút để chờ runner, tải dependency, dựng môi trường hoặc công bố report. Vì vậy, test execution time và commit-to-result time cần được theo dõi riêng.

~~~text
Commit-to-result time =
    Result published timestamp - Commit accepted timestamp
~~~

Trong đó:

- Commit accepted timestamp: thời điểm CI hoặc hệ thống điều phối nhận sự kiện commit/push và chấp nhận tạo run.
- Result published timestamp: thời điểm kết quả có thể được tiêu thụ, ví dụ status check được cập nhật trên pull request hoặc report cuối được công bố.

Không nên dùng commit author date hoặc committer date làm mốc bắt đầu mặc định. Các timestamp này có thể cũ, thay đổi khi rebase hoặc phụ thuộc đồng hồ máy phát triển. Đối với chỉ số vận hành CI, mốc webhook/event được CI tiếp nhận thường nhất quán hơn. Nếu tổ chức muốn đo từ lúc người dùng nhấn push, cần có timestamp từ nguồn sự kiện đáng tin cậy và định nghĩa rõ cách xử lý độ trễ truyền sự kiện.

Mốc kết thúc cũng cần được thống nhất. Nếu mục tiêu là tốc độ phản hồi cho developer, đo khi kết quả đầu tiên đủ tin cậy được công bố. Nếu mục tiêu là thời gian để merge, đo khi toàn bộ gate bắt buộc đã hoàn tất. Hai chỉ số này khác nhau và nên được theo dõi riêng.

## 2. Phân biệt các chỉ số thời gian liên quan

Không gộp mọi thời gian của pipeline thành một chỉ số duy nhất. Mỗi chỉ số trả lời một câu hỏi vận hành khác nhau.

| Chỉ số | Mốc bắt đầu | Mốc kết thúc | Ý nghĩa |
| --- | --- | --- | --- |
| Commit-to-first-feedback | CI nhận commit | Kết quả đầu tiên có thể hành động được công bố | Developer chờ bao lâu để nhận tín hiệu đầu tiên |
| Commit-to-final-result | CI nhận commit | Tất cả check bắt buộc có kết quả cuối | Bao lâu mới có quyết định hoàn tất |
| Queue wait time | Job được xếp hàng | Runner bắt đầu nhận job | Năng lực runner có đáp ứng nhu cầu không |
| Environment setup time | Runner bắt đầu setup | Môi trường sẵn sàng | Dựng dependency/service có chậm không |
| Test execution time | Test bắt đầu | Test kết thúc | Bộ test mất bao lâu để thực thi |
| Report processing time | Test kết thúc | Report được tổng hợp và công bố | Thu thập artifact và cập nhật status có chậm không |
| Pipeline duration | Pipeline bắt đầu | Pipeline kết thúc | Tổng thời gian workflow theo định nghĩa CI |

Ví dụ, test execution time có thể chỉ là 8 phút nhưng commit-to-final-result là 22 phút do queue chờ 7 phút, setup 4 phút và report processing 3 phút. Nếu chỉ tối ưu code test, nhóm có thể không xử lý đúng bottleneck lớn nhất.

## 3. Chọn mốc bắt đầu và kết thúc

Trước khi thu thập số liệu, viết định nghĩa metric để mọi dashboard và báo cáo dùng cùng cách tính.

### Mốc bắt đầu

Có thể chọn webhook received, run accepted hoặc job queued. Khuyến nghị dùng thời điểm CI nhận sự kiện hoặc run accepted cho commit-to-result. Queue wait là một phần của trải nghiệm phản hồi, vì developer vẫn đang chờ trong khoảng thời gian đó. Nếu bắt đầu từ lúc runner chạy, metric sẽ bỏ mất thời gian chờ tài nguyên.

### Mốc kết thúc

Có thể chọn first actionable result, required checks completed hoặc final report published. Một job lint hoặc unit test có thể công bố kết quả sớm trong khi integration test vẫn chạy. Khi đó cần ghi rõ đó là kết quả của stage nào. Không được gọi một kết quả sơ bộ là final gate.

~~~text
T0 = CI accepted the commit event
T1 = first actionable test result published
T2 = all required checks completed and final status published

Time to first feedback = T1 - T0
Commit to final result = T2 - T0
~~~

## 4. Các giai đoạn tạo nên commit-to-result time

Một lần chạy kiểm thử thường đi qua các giai đoạn:

1. Tiếp nhận commit và tạo pipeline run.
2. Phân tích thay đổi, chọn test suite và tạo job.
3. Xếp hàng chờ runner hoặc tài nguyên.
4. Checkout source và tải dependency/cache.
5. Khởi tạo container, database, browser hoặc service phụ thuộc.
6. Chuẩn bị fixture và test data.
7. Thực thi test theo suite/shard.
8. Thu thập log, report và artifact.
9. Tổng hợp kết quả, retry hoặc xử lý test chưa hoàn tất.
10. Công bố status check và report cho người dùng.

Có thể mô hình hóa tổng thời gian theo các giai đoạn nối tiếp:

~~~text
Commit-to-result =
    Event handling
  + Queue wait
  + Checkout and dependency setup
  + Environment provisioning
  + Test data preparation
  + Test execution
  + Artifact collection
  + Result aggregation and publication
~~~

Trong thực tế, một số stage chạy song song. Khi đó không được cộng thời lượng của mọi job như thể chúng nối tiếp. End-to-end duration được tính từ mốc bắt đầu đến mốc kết thúc thực tế; stage duration dùng để phân tích riêng. Nếu các job chạy song song, pipeline thường bị chi phối bởi nhánh hoàn tất cuối cùng và dependency giữa các stage.

## 5. Thu thập timestamp cho từng stage

Để phân tích bottleneck, lưu timestamp ở các sự kiện có ý nghĩa. Tối thiểu nên có:

| Event | Trường thời gian | Mục đích |
| --- | --- | --- |
| Commit event received | event_received_at | Mốc bắt đầu metric |
| Run created | run_created_at | Đo độ trễ điều phối |
| Job queued | queued_at | Bắt đầu đo queue wait |
| Runner assigned | runner_assigned_at | Kết thúc queue wait |
| Checkout completed | checkout_completed_at | Đo checkout |
| Dependencies ready | dependencies_ready_at | Đo tải/cài dependency |
| Environment ready | environment_ready_at | Đo provision/setup |
| Test started | tests_started_at | Bắt đầu execution |
| Test completed | tests_completed_at | Kết thúc execution |
| Artifacts uploaded | artifacts_uploaded_at | Đo upload/collection |
| Report aggregated | report_aggregated_at | Đo tổng hợp |
| Status published | result_published_at | Mốc kết thúc feedback |

Không phải hệ thống nào cũng có sẵn tất cả event. Có thể bổ sung instrumentation trong pipeline hoặc wrapper script. Mỗi event cần gắn run ID, job ID, commit SHA và attempt ID để ghép đúng.

Dùng timestamp UTC theo định dạng chuẩn, ví dụ ISO 8601. Với thời lượng đo trong cùng một process, dùng monotonic clock để tránh sai số khi đồng hồ hệ thống được đồng bộ lại. Khi so sánh timestamp giữa nhiều máy, cần đồng bộ clock và lưu nguồn timestamp. Không trừ trực tiếp hai timestamp từ runner lệch giờ mà không xem xét clock skew.

## 6. Gắn kết quả với đúng commit

Một pipeline run có thể kiểm tra một commit, nhiều commit được gộp trong batch hoặc một pull request có nhiều lần cập nhật. Nếu không xác định rõ quan hệ này, số liệu commit-to-result sẽ sai.

Mỗi report nên lưu repository, branch, commit SHA thực tế được checkout, pull request/change request ID, event ID, run ID, test suite, test selection, job/shard/attempt ID và parent run hoặc rerun reference.

Nếu một run kiểm tra nhiều commit cùng lúc, ghi rõ commit set và chính sách quy kết thời gian. Không gán kết quả của batch cho từng commit như thể mỗi commit có một lần chạy riêng. Có thể báo thời gian từ commit mới nhất trong batch được kiểm tra, đồng thời ghi số commit trong batch.

Với pull request, nên phân biệt commit-to-result của từng head SHA và PR feedback time. Một PR có thể nhận nhiều lần push; mỗi head revision cần được liên kết với report tương ứng. Nếu run cũ hoàn tất sau khi head SHA đã thay đổi, kết quả cũ không nên được hiển thị như gate của revision mới.

## 7. Kết quả đầu tiên có thể hành động được

Không phải mọi log hoặc thông báo đều là feedback hữu ích. Kết quả đầu tiên có thể hành động được cần đáp ứng tối thiểu:

- Xác định được commit và test stage đã chạy.
- Cho biết pass, fail, error hoặc incomplete.
- Có test ID hoặc job để tìm lỗi.
- Có thông báo failure và artifact tối thiểu nếu test fail.
- Được công bố tới nơi developer hoặc hệ thống điều phối có thể nhận.

Một dòng “pipeline started” không phải test feedback. Một lỗi setup trước khi test bắt đầu có thể là feedback về hạ tầng, nhưng không phải kết quả assertion của suite. Nên tách first infrastructure feedback và first test outcome nếu hai loại này có ý nghĩa khác nhau.

Nếu pipeline chạy unit test trước rồi integration test sau, có thể công bố kết quả unit test ngay khi hoàn tất. Khi đó cần theo dõi cả first-feedback latency và final-result latency. Việc công bố sớm giúp developer sửa lỗi nhanh hơn, miễn là UI/status thể hiện rõ những check còn đang chạy.

## 8. Công thức tính và ví dụ

Giả sử CI nhận commit lúc 09:00 và công bố kết quả cuối lúc 09:18.

| Giai đoạn | Bắt đầu | Kết thúc | Thời lượng |
| --- | --- | --- | ---: |
| Event handling và tạo run | 09:00 | 09:01 | 1 phút |
| Queue wait | 09:01 | 09:04 | 3 phút |
| Checkout và dependency | 09:04 | 09:07 | 3 phút |
| Environment/data setup | 09:07 | 09:09 | 2 phút |
| Test execution | 09:09 | 09:16 | 7 phút |
| Artifact và report publication | 09:16 | 09:18 | 2 phút |
| **Tổng** | **09:00** | **09:18** | **18 phút** |

Tính:

~~~text
Commit-to-final-result = 09:18 - 09:00 = 18 minutes
Queue wait = 09:04 - 09:01 = 3 minutes
Test execution = 09:16 - 09:09 = 7 minutes
~~~

Nếu unit test stage công bố kết quả đầu tiên lúc 09:11:

~~~text
Commit-to-first-feedback = 09:11 - 09:00 = 11 minutes
Commit-to-final-result = 18 minutes
~~~

Nhóm có thể thấy developer nhận được tín hiệu đầu tiên sau 11 phút, nhưng vẫn cần 7 phút nữa để có kết quả cuối. Hai chỉ số phục vụ hai quyết định khác nhau.

## 9. Chọn đơn vị đo và tập dữ liệu

Đơn vị phổ biến là giây hoặc phút. Nên lưu thời lượng gốc theo millisecond/second để phân tích và hiển thị phút ở dashboard. Không làm tròn trước khi tổng hợp vì có thể gây sai lệch percentile.

Khi tính metric, cần định nghĩa population:

- Chỉ các run của pull request hay gồm cả nightly run?
- Chỉ required checks hay mọi test job?
- Có tính rerun do developer yêu cầu không?
- Có tính run bị cancel, timeout hoặc infrastructure failure không?
- Có loại các run thử nghiệm hoặc pipeline không chạy test không?
- Một run có nhiều suite thì đo từng suite, toàn pipeline hay cả hai?

Nên có metric theo từng cấp:

- Pipeline-level: từ commit event đến final status.
- Suite-level: từ suite job được queue đến suite report.
- Stage-level: queue, setup, execution và publication.
- Test-level: thời gian từng test case hoặc attempt.

Không trộn nightly full regression với pull request smoke suite trong cùng một phân phối nếu mục tiêu và phạm vi của chúng khác nhau.

## 10. Dùng percentile thay vì chỉ nhìn trung bình

Thời gian CI thường có phân phối lệch: phần lớn run nhanh nhưng một số run rất chậm do queue, cache miss, runner shortage hoặc dependency timeout. Trung bình có thể che đi trải nghiệm của phần lớn developer hoặc các trường hợp chậm nhất.

Các thống kê nên theo dõi:

- P50: một nửa số run hoàn tất trong thời gian bằng hoặc thấp hơn mức này.
- P75: 75% số run không vượt mức này.
- P90: 90% số run không vượt mức này.
- P95: 95% số run không vượt mức này.
- Maximum: hữu ích để điều tra sự cố, nhưng nhạy với outlier.
- Count/sample size: số run được dùng để tính thống kê.

Ví dụ dashboard có thể cho thấy P50 là 8 phút nhưng P95 là 31 phút. Điều đó cho thấy trải nghiệm thường ngày có vẻ ổn, nhưng một nhóm run vẫn phải chờ rất lâu. Cần phân tích nhóm P90/P95 để tìm bottleneck và không chỉ tối ưu trường hợp trung vị.

Luôn hiển thị khoảng thời gian dữ liệu, số mẫu và bộ lọc. Percentile từ vài run không đủ đại diện cho một SLO dài hạn.

## 11. Đo theo suite, branch và loại thay đổi

Một chỉ số tổng có thể che đi sự khác biệt lớn giữa các nhóm:

- Unit test có thể chạy nhanh và thường xuyên.
- Integration test cần dựng database hoặc service.
- UI/E2E test cần browser grid và thường tốn thời gian setup.
- Full regression có phạm vi lớn và thường chạy theo lịch.
- Release qualification có nhiều gate và artifact hơn pull request check.

Nên phân nhóm theo suite, test layer, repository, branch, trigger type, runner pool và loại thay đổi. Cần cẩn trọng khi so sánh hai branch có test selection khác nhau hoặc số lượng job khác nhau.

Có thể bổ sung metric time-to-first-failure: thời gian từ commit đến khi test đầu tiên phát hiện lỗi được công bố. Chỉ số này hữu ích để đánh giá fail-fast, nhưng không thay thế commit-to-final-result và không nên khuyến khích bỏ qua test quan trọng để có failure sớm.

## 12. Đo thời gian test execution riêng

Test execution time giúp tìm test chậm và suite mất cân đối. Cần lưu:

- Suite start/end.
- Shard start/end.
- Test case start/end.
- Attempt start/end.
- Retry count và lý do retry.
- Worker/runner ID.
- Resource metrics nếu có: CPU, memory, I/O hoặc browser startup.

Nếu test chạy song song, tổng thời lượng suite không bằng tổng thời gian của tất cả test. Ví dụ 10 test mỗi test chạy 1 phút trên 5 worker có thể hoàn tất gần 2 phút cộng overhead, nhưng tổng CPU time của test là 10 phút. Báo cáo nên phân biệt wall-clock duration và accumulated execution time.

## 13. Queue wait và năng lực runner

Queue wait là thời gian job đã sẵn sàng nhưng chưa có runner phù hợp. Queue cao thường xuất hiện khi:

- Nhiều pull request và nightly job chạy cùng thời điểm.
- Runner pool thiếu CPU/memory hoặc số worker.
- Job yêu cầu label, architecture hoặc browser đặc biệt.
- Runner khởi động từ cold state hoặc cần scale up.
- Job dài chiếm runner và giảm khả năng xử lý job ngắn.
- Quota hoặc giới hạn concurrency của nền tảng CI bị chạm.

Phân tích queue theo runner pool, label, giờ trong ngày, loại job và concurrency. Nếu queue là bottleneck, tăng worker có thể giúp nhưng cần xem chi phí, giới hạn quota và mức sử dụng thực tế.

Các biện pháp:

- Tách pool cho job ngắn và job dài nếu có lý do vận hành.
- Scale runner theo tải và theo nhu cầu job.
- Dùng warm runner hoặc image đã chuẩn bị nếu phù hợp.
- Giới hạn concurrency cho job không cần phản hồi nhanh.
- Ưu tiên required PR checks theo policy minh bạch.
- Tránh chạy trùng pipeline không cần thiết khi có cơ chế cancel superseded runs an toàn.

Không tăng concurrency vô hạn. Quá nhiều job đồng thời có thể làm dependency, database test và service dùng chung quá tải, khiến tổng thời gian tăng hoặc kết quả flaky.

## 14. Setup, dependency và cache

Thời gian setup bao gồm checkout, tải dependency, build test harness, pull container image, cài browser và khởi tạo service. Để giảm thời gian:

- Dùng dependency cache có key gắn với lockfile/toolchain.
- Dùng container image đã chứa runtime và công cụ ổn định.
- Tránh cài lại dependency không đổi ở mọi job.
- Tải song song các thành phần độc lập nếu không gây tranh chấp tài nguyên.
- Dùng shallow checkout khi lịch sử Git đầy đủ không cần thiết.
- Khởi tạo service test theo nhu cầu suite thay vì mọi job.
- Theo dõi cache hit/miss và thời gian restore/save.
- Định kỳ kiểm tra cache invalidation và tính đúng đắn của key.

Cache chỉ là tối ưu hiệu năng. Không dùng cache để che lỗi dependency resolution hoặc bỏ qua bước xác minh. Cache key phải phản ánh lockfile, runtime và cấu hình ảnh hưởng đến artifact. Nếu cache cũ không tương thích, pipeline cần fallback an toàn.

## 15. Phân tích thời gian report và artifact

Test có thể hoàn tất nhưng developer vẫn chưa nhận kết quả vì upload artifact hoặc tổng hợp report chậm. Theo dõi riêng:

- Thời gian tạo raw report.
- Thời gian upload log, screenshot, trace và video.
- Thời gian parse/merge report từ shard.
- Thời gian retry hoặc chờ job con.
- Thời gian cập nhật status check.
- Thời gian report xuất hiện trên giao diện hoặc hệ thống tiêu thụ.

Một pipeline không nên chờ video lớn upload xong mới công bố pass/fail nếu artifact đó không phải điều kiện gate. Có thể công bố status trước và tiếp tục upload artifact, miễn là report đánh dấu artifact đang hoàn thiện và policy lưu trữ được đáp ứng. Với lỗi cần bằng chứng, cần bảo đảm artifact tối thiểu được lưu trước khi kết luận điều tra.

## 16. Rerun, retry, cancellation và incomplete run

Các loại run kết thúc khác nhau cần được xử lý nhất quán:

| Trạng thái | Cách tính tham khảo |
| --- | --- |
| Completed | Tính commit-to-result tới thời điểm kết quả cuối được công bố |
| Completed with failures | Vẫn tính; fail là kết quả có giá trị |
| Interrupted/timeout | Ghi riêng là incomplete; đo thời gian tới lúc bị đóng và theo dõi thời gian tới kết quả thay thế nếu có |
| Cancelled bởi commit mới hơn | Ghi lý do cancel; không tính như final successful feedback |
| Infrastructure failure | Phân loại riêng, vẫn phản ánh trải nghiệm chờ của developer |
| Rerun | Liên kết parent run; báo thời gian rerun và tổng thời gian từ commit đến kết quả cuối |
| Retry trong cùng run | Lưu attempt history; không tạo nhiều commit-to-result độc lập cho cùng một kết quả tổng hợp |

Nếu một run bị hủy vì commit mới hơn thay thế, run mới là run cần theo dõi cho head SHA hiện tại. Tuy nhiên, thời gian và lý do cancel của run cũ vẫn hữu ích để đánh giá tải CI. Không loại tất cả run chậm hoặc lỗi khỏi dashboard vì sẽ làm metric đẹp giả tạo.

## 17. Đặt SLI và SLO cho thời gian phản hồi

SLI là cách đo dịch vụ; SLO là mục tiêu nội bộ cho chỉ số đó. Mục tiêu cần phù hợp với loại suite và nhu cầu người dùng.

Ví dụ minh họa:

| SLI | SLO ví dụ | Phạm vi |
| --- | --- | --- |
| PR unit feedback P90 | Dưới 8 phút | Required unit checks |
| PR required checks P90 | Dưới 20 phút | Toàn bộ gate bắt buộc |
| Queue wait P90 | Dưới 3 phút | Runner pool PR |
| Report publication P90 | Dưới 2 phút sau test completion | Report service |

Đây là số liệu ví dụ, không phải chuẩn chung. Nhóm cần đo baseline trong một khoảng thời gian, chọn mục tiêu có thể đạt được và cân nhắc chất lượng test. SLO không nên khiến nhóm bỏ test bảo vệ rủi ro cao hoặc rút ngắn timeout đến mức tạo false failure.

Có thể theo dõi tỷ lệ run đạt mục tiêu:

~~~text
SLO attainment =
    Number of eligible runs within target
    / Number of eligible runs
    * 100
~~~

Định nghĩa rõ eligible runs, cách xử lý canceled/incomplete và cửa sổ thời gian. Nên báo cả SLO attainment và P90/P95 để không che đi outlier.

## 18. Dashboard và cảnh báo

Dashboard vận hành nên giúp trả lời nhanh:

- Commit-to-first-feedback và commit-to-final-result đang là bao nhiêu?
- P50/P90/P95 thay đổi thế nào theo tuần?
- Giai đoạn nào chiếm thời gian lớn nhất?
- Runner pool nào có queue cao?
- Suite nào tăng duration nhanh?
- Cache hit rate có giảm không?
- Report publication có chậm không?
- Tỷ lệ run incomplete, canceled, timeout và infrastructure failure ra sao?
- SLO có đang bị vi phạm liên tục không?

Cảnh báo nên gắn với thay đổi có thể hành động, ví dụ queue P90 vượt ngưỡng trong nhiều cửa sổ liên tiếp, report publication tăng đột biến hoặc một suite tăng duration đáng kể sau một revision. Tránh cảnh báo mỗi lần có một run đơn lẻ chậm nếu không có tác động vận hành rõ.

Khi dashboard hiển thị metric, luôn ghi đơn vị, cửa sổ thời gian, percentile, số mẫu, bộ lọc và trạng thái run được tính.

## 19. Bottleneck analysis và lựa chọn biện pháp

Không tối ưu theo cảm tính. Bắt đầu từ stage chiếm tỷ trọng lớn hoặc có độ biến thiên cao.

| Bottleneck | Dấu hiệu | Biện pháp có thể thử |
| --- | --- | --- |
| Event/dispatch | Commit được nhận nhưng run tạo chậm | Giảm bước điều phối đồng bộ, kiểm tra webhook/retry |
| Queue | Job queued lâu, runner rảnh không đủ | Scale/pool runner, điều chỉnh concurrency |
| Checkout/dependency | Download lớn hoặc cache miss | Lockfile-based cache, mirror nội bộ, image chuẩn |
| Environment setup | Container/service khởi động lâu | Prebuilt image, health check tối ưu, reuse an toàn |
| Test execution | Suite hoặc shard chậm | Profile test, parallelize, giảm setup lặp, tối ưu test có giá trị thấp |
| Test data | Seed/cleanup mất nhiều thời gian | Dataset nhỏ xác định, fixture theo suite, namespace riêng |
| Artifact/report | Upload hoặc merge report chậm | Nén hợp lý, tách status khỏi artifact lớn, tối ưu aggregator |
| Retry/flaky | Run bị kéo dài bởi retry | Sửa nguyên nhân flaky, dependency và isolation |

Mỗi thay đổi tối ưu nên có giả thuyết, metric trước/sau và kiểm tra chất lượng. Ví dụ, tăng parallelism có thể giảm wall-clock duration nhưng làm test tranh chấp database hoặc account dùng chung. Cần theo dõi cả duration, flaky rate và resource saturation.

## 20. Không hy sinh độ tin cậy để đạt tốc độ

Một pipeline nhanh nhưng bỏ qua test quan trọng hoặc công bố kết quả sai sẽ làm tăng chi phí sửa lỗi sau này.

Không nên:

- Bỏ test quan trọng chỉ để giảm duration.
- Giảm assertion hoặc xóa test chậm mà không đánh giá risk.
- Tăng retry để che flaky test.
- Giảm timeout dưới mức hệ thống có thể đáp ứng ổn định.
- Dùng cache không kiểm soát làm test chạy với dependency cũ.
- Cho phép kết quả partial được hiểu như PASS.
- Bỏ upload artifact cần thiết để điều tra defect.
- So sánh hai pipeline có test selection khác nhau mà không ghi chú.

Có thể tách fast feedback suite và full regression suite. Fast suite nên tập trung vào test có khả năng phát hiện lỗi sớm ở phạm vi phù hợp; full regression tiếp tục chạy theo gate hoặc lịch đã xác định. Cần công bố rõ fast suite không thay thế toàn bộ kiểm thử bắt buộc.

## 21. Quy trình triển khai đo lường

Một nhóm có thể triển khai theo các bước:

1. Xác định mục tiêu: feedback đầu tiên, kết quả cuối hay cả hai.
2. Chốt event bắt đầu và kết thúc cùng quy tắc cho canceled/incomplete.
3. Chuẩn hóa run ID, commit SHA, job ID, suite ID và attempt ID.
4. Instrument timestamp ở các stage chính.
5. Thu thập queue, setup, execution, artifact và publication duration.
6. Lưu dữ liệu vào metrics store với nhãn có kiểm soát.
7. Xây dashboard P50/P90/P95, sample count và stage breakdown.
8. Đo baseline qua đủ chu kỳ làm việc.
9. Xác định bottleneck lớn nhất và đặt SLO.
10. Thử một biện pháp tối ưu có thể đo lường.
11. So sánh trước/sau trên cùng loại pipeline và test scope.
12. Theo dõi regression, flaky rate và coverage sau tối ưu.

Không cần instrument mọi function ngay từ đầu. Bắt đầu từ các stage có ảnh hưởng lớn đến end-to-end duration, sau đó tăng độ chi tiết khi dữ liệu cho thấy cần điều tra sâu.

## 22. Ví dụ cấu trúc metric event

Một event có thể được lưu dưới dạng JSON:

~~~json
{
  "event": "test_result_published",
  "event_timestamp": "2026-12-11T09:18:00Z",
  "run_id": "run-0042",
  "commit_sha": "a1b2c3d4",
  "pull_request_id": "pr-218",
  "suite": "required-regression",
  "attempt": 1,
  "run_status": "COMPLETED_WITH_FAILURES",
  "started_at": "2026-12-11T09:00:00Z",
  "result_published_at": "2026-12-11T09:18:00Z",
  "durations_seconds": {
    "queue": 180,
    "checkout_and_dependencies": 180,
    "environment_setup": 120,
    "test_execution": 420,
    "artifact_and_publication": 120,
    "commit_to_result": 1080
  }
}
~~~

Ví dụ chỉ minh họa schema. Event thực tế nên được tạo từ timestamp của pipeline, không nhập thủ công. Các nhãn có cardinality cao như commit SHA và run ID phù hợp với log/event store hoặc trace; không nên dùng tất cả làm label của time-series metric nếu hệ thống metrics không hỗ trợ cardinality lớn.

## 23. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đo test execution time | Bỏ qua queue, setup và report | Đo từ CI nhận commit đến status được công bố |
| Dùng commit author date | Thời gian sai do rebase hoặc clock khác nhau | Dùng event received/accepted timestamp |
| Dùng trung bình duy nhất | Che giấu run rất chậm | Theo dõi P50/P90/P95 và sample count |
| Gộp nightly với PR checks | Metric không phản ánh cùng trải nghiệm | Phân nhóm theo trigger và suite |
| Cộng thời lượng job song song | Tính sai end-to-end duration | Dùng mốc pipeline thực tế, stage duration riêng |
| Bỏ run timeout/cancel | Metric đẹp giả tạo | Phân loại và công bố incomplete/cancelled |
| Gán report cũ cho commit mới | Kết luận sai revision | Liên kết bằng head SHA và run ID |
| Chỉ tối ưu test chậm | Bỏ sót queue hoặc setup là bottleneck | Phân tích stage breakdown |
| Tăng parallelism không kiểm soát | Tạo contention và flaky test | Theo dõi resource và isolation |
| Bỏ artifact để công bố nhanh | Khó điều tra lỗi | Tách status publication và artifact completion có kiểm soát |

## 24. Checklist đo thời gian phản hồi từ commit đến kết quả

- [ ] Định nghĩa rõ commit accepted timestamp.
- [ ] Định nghĩa first actionable result và final result.
- [ ] Mỗi run có run ID, commit SHA, suite ID và attempt ID.
- [ ] Ghi timestamp cho queue, checkout, setup, execution và publication.
- [ ] Timestamp dùng UTC và có xử lý clock skew giữa runner.
- [ ] Phân biệt wall-clock duration với accumulated execution time.
- [ ] Không cộng thời lượng job song song như các stage nối tiếp.
- [ ] Báo P50/P90/P95, sample count và cửa sổ dữ liệu.
- [ ] Phân nhóm PR, nightly, release và từng test layer.
- [ ] Ghi riêng completed, failed, incomplete, canceled và infrastructure failure.
- [ ] Rerun được liên kết với parent run và đúng commit.
- [ ] Dashboard hiển thị queue/setup/execution/report bottleneck.
- [ ] SLO có population, target và quy tắc loại trừ rõ ràng.
- [ ] Tối ưu duration được đánh giá cùng flaky rate, coverage và defect detection.
- [ ] Manifest và report cho phép truy vết revision đã được kiểm tra.

Đo thời gian phản hồi của bộ test từ commit đến kết quả là đo toàn bộ trải nghiệm chờ feedback, từ lúc CI tiếp nhận thay đổi đến lúc kết quả có thể được sử dụng. Khi định nghĩa mốc thời gian rõ, liên kết run với đúng commit, tách queue/setup/execution/publication, theo dõi percentile và phân tích bottleneck theo stage, nhóm có thể rút ngắn vòng lặp phát triển một cách có kiểm soát. Tốc độ cần đi cùng độ tin cậy: test scope, artifact, trạng thái incomplete và lịch sử retry phải được giữ đủ để kết quả nhanh vẫn có ý nghĩa và truy vết được.
