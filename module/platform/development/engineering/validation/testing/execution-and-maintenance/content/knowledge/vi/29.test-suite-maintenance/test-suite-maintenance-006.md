# Ưu tiên sửa test tạo nhiều nhiễu hoặc chặn công việc thường xuyên

Một test suite có thể chứa hàng nghìn kiểm thử nhưng không phải test nào cũng tạo ra giá trị như nhau trong luồng phát triển. Có test thường xuyên báo lỗi dù sản phẩm không có regression; có test làm pipeline chặn merge nhiều lần vì timeout, phụ thuộc môi trường hoặc dữ liệu dùng chung; cũng có test chạy lâu nhưng ít ảnh hưởng đến quyết định phát hành. Nếu xử lý theo thứ tự test được báo trước hoặc chỉ chọn test có thời lượng dài nhất, nhóm có thể dành công sức cho vấn đề ít tác động trong khi các nguồn gây nhiễu lớn vẫn tiếp tục làm gián đoạn công việc.

Bảo trì test suite cần ưu tiên theo dữ liệu vận hành. Hãy đo tần suất test tạo cảnh báo sai, số lần chặn pipeline, thời gian người phát triển phải điều tra hoặc chạy lại, phạm vi công việc bị ảnh hưởng và giá trị bảo vệ của test. Từ đó, nhóm có thể chọn đúng hành động: sửa test, cải thiện fixture và dữ liệu, xử lý môi trường, tối ưu thời gian, điều chỉnh cách đặt gate hoặc tạm cách ly có kiểm soát.

## 1. Phân biệt nhiễu với tín hiệu kiểm thử có giá trị

Không phải mọi lần test thất bại đều là nhiễu. Test phát hiện regression thật đang làm đúng nhiệm vụ, kể cả khi nó thường xuyên chặn merge. Nhiễu xuất hiện khi kết quả không phản ánh đáng tin cậy trạng thái sản phẩm hoặc khi cách triển khai test tạo ra chi phí lớn hơn giá trị thông tin.

| Hiện tượng | Dấu hiệu | Cách đánh giá ban đầu |
|---|---|---|
| Flaky test | Cùng commit và điều kiện tương đương nhưng kết quả lúc đạt, lúc thất bại | So sánh các attempt, seed, thứ tự, worker và môi trường |
| False positive của test | Assertion báo lỗi nhưng hành vi thực tế phù hợp yêu cầu | Kiểm tra expected result, test data và hợp đồng được kiểm thử |
| Lỗi hạ tầng bị quy cho test | Runner, database, network hoặc service phụ trợ không sẵn sàng | Đối chiếu log hạ tầng và các test khác chạy cùng môi trường |
| Test chậm | Test hoặc setup chiếm thời gian lớn, kéo dài đường găng pipeline | Đo thời lượng test, fixture, setup và thời gian chờ |
| Test gây tranh chấp | Thất bại khi chạy song song hoặc khi suite dùng chung tài nguyên | Kiểm tra dữ liệu, tệp, cổng, queue, cache và transaction |
| Test chặn quá rộng | Một test ít liên quan thay đổi vẫn chặn mọi PR hoặc mọi nhánh | Xem lại phạm vi gate và quan hệ giữa thay đổi với kiểm tra |
| Regression thật | Lỗi tái hiện ổn định và sản phẩm vi phạm yêu cầu | Giữ test làm tín hiệu bảo vệ, xử lý defect sản phẩm |

Không xóa hoặc hạ mức một test chỉ vì nó thường xuyên thất bại. Trước tiên cần xác định test đang báo sai, sản phẩm đang lỗi thật hay môi trường thực thi có vấn đề. Nếu test phát hiện regression thường xuyên vì khu vực sản phẩm không ổn định, việc sửa test để pipeline xanh sẽ che mất vấn đề cần giải quyết.

## 2. Xác định thế nào là “nhiễu nhiều” hoặc “chặn thường xuyên”

Một test có thể tạo nhiễu theo nhiều cách: thất bại không ổn định, timeout, yêu cầu retry, sinh cảnh báo không có hành động, tạo báo cáo trùng hoặc làm pipeline chờ lâu. Một test chặn công việc khi kết quả của nó ngăn merge, phát hành, triển khai hoặc buộc người phát triển phải dừng để điều tra.

Các câu hỏi giúp định nghĩa vấn đề:

- Test thất bại bao nhiêu lần trên tổng số lần thực thi?
- Bao nhiêu lần thất bại được xác định là flaky, lỗi hạ tầng hoặc false positive?
- Bao nhiêu PR, commit hoặc release bị chặn bởi test này?
- Người phát triển mất bao nhiêu thời gian để xác nhận và chạy lại?
- Test nằm ở gate nào: PR bắt buộc, nhánh chính, nightly regression hay job thông tin?
- Test có bao phủ luồng nghiệp vụ quan trọng hoặc rủi ro cao không?
- Khi test bị bỏ qua, kiểm tra nào khác vẫn bảo vệ cùng chức năng?

Nên phân biệt **failure event** (một lần thất bại), **blocked run** (một lần chạy làm luồng công việc bị chặn) và **incident/defect** (vấn đề gốc cần xử lý). Một test có thể tạo nhiều failure event trong một issue; không nên đếm mỗi dòng log thành một vấn đề độc lập.

## 3. Thu thập dữ liệu trước khi xếp hạng

Để so sánh công bằng, thu thập dữ liệu theo test ID ổn định và một cửa sổ thời gian xác định. Mỗi sự kiện cần liên kết với lần chạy và bối cảnh thực thi.

Các trường dữ liệu hữu ích:

| Nhóm | Trường cần lưu | Mục đích |
|---|---|---|
| Nhận diện | Test ID, suite, component, owner | Xác định test và nhóm chịu trách nhiệm |
| Lần chạy | Run ID, commit SHA, branch, trigger, attempt | Liên kết tới pipeline và thay đổi |
| Môi trường | Runner, OS, runtime, service, dataset, shard, worker | Phát hiện lỗi phụ thuộc môi trường |
| Kết quả | Pass/fail/skip, failure signature, phân loại nguyên nhân | Phân biệt regression với nhiễu |
| Tần suất | Số lần chạy, số lần fail, số lần pass sau retry | Tính failure rate và flaky rate |
| Tác động | PR bị chặn, thời gian chờ, số người bị ảnh hưởng | Ước lượng gián đoạn công việc |
| Chi phí | Thời gian rerun, điều tra, runner, setup và thời gian suite | Ước lượng effort lãng phí |
| Chất lượng | Defect thật được phát hiện, mức độ rủi ro được bao phủ | Giữ lại giá trị bảo vệ của test |

Một record sự kiện tham khảo:

```json
{
  "test_id": "tests/test_checkout.py::test_payment_confirmation",
  "run_id": "ci-8421",
  "commit_sha": "4f2a9c1",
  "trigger": "pull_request",
  "attempt": 1,
  "result": "failed",
  "failure_class": "flaky_candidate",
  "shard_id": "shard-2",
  "worker_id": "gw1",
  "duration_seconds": 18.4,
  "pipeline_blocked": true,
  "artifact_ref": "test-evidence-ci-8421"
}
```

Đây là dữ liệu minh họa. Trong hệ thống thực, failure class cần được xác nhận hoặc ghi rõ là candidate; không tự động coi mọi lỗi sau retry thành flaky. Log và artifact cần được làm sạch secret, token và dữ liệu cá nhân trước khi lưu hoặc chia sẻ.

## 4. Dùng mẫu số đúng khi tính tần suất

Tỷ lệ thất bại đơn giản có thể tính như sau:

\[
Failure\ rate = \frac{Số\ lần\ thực\ thi\ thất\ bại}{Tổng\ số\ lần\ thực\ thi} \times 100\%
\]

Tuy nhiên, không nên gộp mọi loại thất bại thành một tỷ lệ. Có thể theo dõi riêng:

- **Initial failure rate:** tỷ lệ thất bại ở lần chạy đầu, trước retry.
- **Flaky confirmation rate:** tỷ lệ các lần thất bại được xác nhận là không ổn định theo tiêu chí của nhóm.
- **Infrastructure failure rate:** tỷ lệ lần chạy thất bại do runner hoặc dịch vụ phụ trợ.
- **Retry recovery rate:** tỷ lệ lần thất bại đầu tiên chuyển sang đạt sau retry.
- **Blocking rate:** tỷ lệ lần chạy hoặc PR mà test thực sự làm chặn luồng công việc.

Ví dụ, test chạy 200 lần, thất bại lần đầu 12 lần; trong số đó 9 lần đạt sau retry, 2 lần là regression thật và 1 lần do database test bị ngắt. Không thể gọi cả 12 lần là flaky. Cần phân loại 9 lần không ổn định, 2 lần regression và 1 lần hạ tầng theo bằng chứng.

Luôn ghi sample size. Tỷ lệ 20% từ 5 lần chạy không đáng tin cậy bằng 20% từ 500 lần chạy. Với test chỉ chạy trong nightly job, cửa sổ 30 ngày có thể có ít mẫu; hãy trình bày cả số lần và tỷ lệ thay vì xếp hạng chỉ theo phần trăm.

## 5. Đo tác động thực tế lên công việc

Tần suất thất bại không phản ánh đầy đủ tác động. Một test ít thất bại nhưng chặn release có thể quan trọng hơn test hay fail trong job không chặn.

Các thành phần tác động nên xem xét:

1. **Blocking impact:** test có chặn PR, nhánh chính, release hoặc triển khai không?
2. **Frequency:** test tạo sự cố bao nhiêu lần trong cửa sổ đo?
3. **Time lost:** tổng thời gian chờ, rerun và điều tra do test gây ra.
4. **Breadth:** bao nhiêu developer, PR, component hoặc nhóm bị ảnh hưởng?
5. **Risk coverage:** test bảo vệ chức năng quan trọng đến mức nào?
6. **Confidence:** mức chắc chắn rằng nguyên nhân là test/harness thay vì regression thật.

Có thể đo thời gian gián đoạn bằng tổng thời gian từ lúc pipeline bị chặn đến khi có kết quả đáng tin cậy. Nếu nhiều người cùng chờ một run, cần cẩn thận khi tính person-hours: thời gian lịch của pipeline và tổng thời gian của những người bị ảnh hưởng là hai chỉ số khác nhau.

Ví dụ, một test flaky làm 15 PR bị chặn trong tháng. Mỗi lần, trung bình mất 8 phút để nhận thông báo, kiểm tra log và rerun; tổng thời gian pipeline chờ là 120 phút. Nếu mỗi PR có hai người cùng phải dừng công việc trong 8 phút, chi phí nhân lực có thể cao hơn thời gian runner. Ghi rõ cách tính để tránh cộng trùng thời gian của các bên.

## 6. Xếp hạng ưu tiên có cân nhắc giá trị kiểm thử

Một mô hình chấm điểm đơn giản có thể giúp sắp xếp backlog. Đây là công cụ hỗ trợ thảo luận, không phải quy tắc tự động quyết định mọi trường hợp.

| Yếu tố | Điểm thấp | Điểm cao |
|---|---|---|
| Tần suất nhiễu | Hiếm, có ít mẫu | Lặp lại thường xuyên với đủ mẫu |
| Tác động chặn | Không chặn công việc | Chặn PR/release hoặc nhiều nhóm |
| Chi phí thời gian | Ít thời gian rerun/điều tra | Tốn nhiều giờ runner hoặc person-hours |
| Phạm vi ảnh hưởng | Một nhóm nhỏ, có workaround | Nhiều nhóm hoặc luồng quan trọng |
| Rủi ro do thiếu kiểm tra | Có kiểm tra thay thế tốt | Không có kiểm tra thay thế cho chức năng trọng yếu |
| Độ tin cậy chẩn đoán | Nguyên nhân chưa rõ | Có bằng chứng mạnh về nguồn nhiễu và cách sửa |

Nhóm có thể gán trọng số cho từng yếu tố, chẳng hạn ưu tiên blocking impact và risk coverage cao hơn thời lượng chạy. Nếu dùng thang 1–5, một điểm số minh họa là:

\[
Priority\ score = 0.25F + 0.25B + 0.20C + 0.20R + 0.10E
\]

Trong đó `F` là tần suất nhiễu, `B` là tác động chặn, `C` là chi phí thời gian, `R` là rủi ro nếu gate mất kiểm tra và `E` là độ chắc chắn của bằng chứng/nguyên nhân. Trọng số cần được nhóm thống nhất và hiệu chỉnh theo mục tiêu. Không đưa score thành SLA cứng nếu dữ liệu chưa đủ hoặc yếu tố rủi ro có tính bắt buộc.

Điểm số cao không đồng nghĩa phải xóa test. Nó có nghĩa vấn đề cần được ưu tiên điều tra và chọn biện pháp thích hợp. Một test có giá trị bảo vệ cao thường cần sửa sớm, đồng thời có thể cần mitigation tạm thời được duyệt nếu nó đang chặn luồng công việc.

## 7. Ví dụ so sánh ba test trong backlog

Giả sử nhóm có dữ liệu một tháng như sau:

| Test | Số lần chạy | Lần fail ban đầu | PR/run bị chặn | Thời gian rerun + điều tra | Giá trị bảo vệ |
|---|---:|---:|---:|---:|---|
| A: payment confirmation | 180 | 9 | 8 | 160 phút | Cao, luồng thanh toán |
| B: layout snapshot | 90 | 18 | 0 | 45 phút | Thấp đến trung bình |
| C: database migration | 40 | 2 | 2 | 70 phút | Cao, tính toàn vẹn dữ liệu |

Test B có tỷ lệ fail ban đầu cao nhất (20%), nhưng không chặn công việc và thời gian xử lý thấp hơn. Test A có tỷ lệ 5%, nhưng chặn 8 lần và tạo nhiều thời gian gián đoạn ở luồng thanh toán. Test C ít thất bại nhưng có giá trị bảo vệ cao; cần xác định hai lần fail là regression thật hay nhiễu trước khi thay đổi gate.

Một thứ tự xử lý hợp lý có thể là:

1. Điều tra và sửa test A trước vì nó gây gián đoạn lớn ở luồng quan trọng.
2. Phân tích test C ngay để xác nhận lỗi có phải regression thật; không quarantine nếu chưa rõ.
3. Lập công việc bảo trì test B, cân nhắc cập nhật snapshot hoặc assertion nếu có false positive, nhưng không cần đặt nó cao hơn test A chỉ vì tỷ lệ fail lớn.

Thứ tự có thể thay đổi nếu hai lần fail của C cho thấy migration làm mất dữ liệu. Mức rủi ro và bằng chứng cần được xem trước khi dựa vào bảng xếp hạng.

## 8. Chọn hành động theo nguyên nhân

Sau khi ưu tiên, chọn hành động xử lý dựa trên nguyên nhân đã xác nhận hoặc giả thuyết có bằng chứng.

| Nguyên nhân | Hành động ưu tiên | Cần xác minh |
|---|---|---|
| Test phụ thuộc thứ tự | Làm test tự thiết lập trạng thái và cleanup đầy đủ | Chạy riêng, chạy theo thứ tự khác và toàn suite |
| Dữ liệu dùng chung | Tạo dữ liệu/namespace riêng theo test hoặc worker | Chạy song song và kiểm tra không trùng/xóa chéo |
| Timing/race condition | Chờ theo điều kiện có thể quan sát, đồng bộ tài nguyên đúng cách | Chạy lặp ở mức concurrency mục tiêu |
| Test chậm do fixture | Tối ưu phạm vi fixture, giảm setup lặp nhưng giữ tính độc lập | Đo setup, teardown và test duration trước/sau |
| Test assertion không ổn định | Sửa expected result, loại bỏ phụ thuộc thứ tự không xác định | Kiểm tra hợp đồng và các trường hợp biên |
| Môi trường không ổn định | Sửa runner/service, health check, timeout và quản lý tài nguyên | Đối chiếu log hạ tầng và tỷ lệ lỗi môi trường |
| False positive của scanner | Thu hẹp suppression theo finding, ghi lý do và thời hạn | Xác nhận finding mới vẫn được phát hiện |
| Gate đặt sai phạm vi | Chọn test theo rủi ro/thay đổi và giữ regression gate phù hợp | Kiểm tra coverage của các đường thay thế |

Không tăng timeout hoặc retry như giải pháp đầu tiên. Tăng timeout có thể phù hợp nếu ngưỡng cũ thấp hơn thời gian hợp lệ của hệ thống; nhưng nếu nguyên nhân là deadlock, rò rỉ tài nguyên hoặc chờ vô hạn, timeout lớn hơn chỉ kéo dài thời gian chặn.

## 9. Mitigation tạm thời mà không mất tín hiệu

Khi test gây chặn thường xuyên và chưa thể sửa ngay, nhóm có thể giảm tác động bằng biện pháp tạm thời. Mọi mitigation cần có phạm vi, owner, rủi ro, thời hạn và điều kiện khôi phục.

Các lựa chọn:

- Chạy test ở job non-blocking để tiếp tục thu thập kết quả trong lúc điều tra.
- Quarantine đúng test ID thay vì tắt toàn bộ suite hoặc rule.
- Chạy test trên runner/môi trường riêng nếu đã xác nhận nguyên nhân là tranh chấp tài nguyên dùng chung.
- Chuyển test dài sang pipeline phù hợp hơn nếu không cần phản hồi ở mỗi PR, đồng thời giữ gate thay thế cho rủi ro trọng yếu.
- Tách smoke test nhanh khỏi regression suite rộng, với quy tắc rõ ràng về thời điểm chạy suite đầy đủ.

Không xóa test, âm thầm đánh dấu skip hoặc bỏ qua job mà không lưu lý do. Nếu test bị quarantine, cần theo dõi tuổi quarantine, failure rate trong job riêng và kế hoạch đưa test trở lại. Mitigation không được biến thành cách che regression thật.

## 10. Ưu tiên theo đường găng và thời gian pipeline

Test có thời lượng dài chưa chắc là nguồn chậm lớn nhất nếu nó chạy song song với các job khác. Ngược lại, một test ngắn nằm trong chuỗi tuần tự hoặc làm nhiều retry có thể kéo dài thời gian hoàn tất.

Với các shard chạy song song, thời gian suite gần đúng bằng thời gian shard chậm nhất cộng các bước tuần tự trước và sau:

\[
T_{suite} \approx T_{setup} + \max(T_1, T_2, \ldots, T_n) + T_{report}
\]

Khi chọn test để tối ưu, hãy xem:

- Test có nằm trên critical path của PR hoặc release không?
- Test có làm shard mất cân bằng không?
- Test có gây retry khiến runner và slot bị giữ lâu không?
- Setup/fixture của test có chạy lặp ở nhiều job không?
- Tăng worker có làm dịch vụ phụ trợ quá tải và tạo thêm flaky failure không?

Nếu test chậm nhưng có giá trị cao và chạy ở nightly suite, tối ưu có thể ít khẩn cấp hơn một test 10 giây nhưng chặn mọi PR nhiều lần trong ngày. Đặt mục tiêu tối ưu theo elapsed time và chi phí gián đoạn, không chỉ tổng CPU time.

## 11. Xây dựng backlog bảo trì và kế hoạch xử lý

Mỗi mục backlog nên mô tả vấn đề vận hành và kết quả mong muốn, không chỉ ghi “fix flaky test”. Một work item tốt gồm:

- Test ID và các failure event/CI run liên quan.
- Phân loại nguyên nhân hiện tại: đã xác nhận, giả thuyết hay chưa rõ.
- Số lần chạy, failure rate, blocking count và sample size.
- Thời gian rerun/điều tra và gate bị ảnh hưởng.
- Giá trị bảo vệ của test và rủi ro nếu tạm bỏ khỏi gate.
- Owner, người review và các nhóm phụ thuộc.
- Hành động cụ thể, tiêu chí hoàn thành và ngày xem lại.
- Kế hoạch xác minh sau sửa và điều kiện xóa quarantine/exception.

Nhóm có thể tổ chức backlog theo mức ưu tiên: P0 cho test/gate có rủi ro nghiêm trọng hoặc gây chặn phát hành; P1 cho nguồn nhiễu thường xuyên ở PR/main; P2 cho test tạo chi phí đáng kể nhưng có đường thay thế; P3 cho tối ưu nhỏ. Đây chỉ là ví dụ, phải khớp quy ước ưu tiên của tổ chức.

Đặt giới hạn WIP để nhóm hoàn tất sửa chữa thay vì mở quá nhiều issue cùng lúc. Với mỗi chu kỳ bảo trì, chọn một số vấn đề có thể giải quyết, dành thời gian cho điều tra nguyên nhân gốc và theo dõi kết quả sau khi sửa.

## 12. Xác minh tác động sau khi sửa

Không đóng work item chỉ vì test đạt một lần hoặc pipeline xanh sau retry. Trước khi sửa, xác định baseline; sau khi sửa, đo lại trong điều kiện tương đương.

Các tiêu chí xác minh có thể gồm:

1. Chạy test riêng và trong nhóm từng gây lỗi.
2. Chạy suite tuần tự và song song theo cấu hình CI mục tiêu.
3. Lặp đủ số lần và qua cửa sổ thời gian phù hợp với tần suất lỗi trước đây.
4. Xác nhận không tăng retry, skip hoặc quarantine để làm đẹp tỷ lệ đạt.
5. Đo blocking count, failure rate, rerun time và pipeline elapsed time trước/sau.
6. Xác nhận regression test liên quan vẫn phát hiện được lỗi thật.
7. Gỡ mitigation/exception và chứng minh quality gate lại thực thi kiểm tra.

Nếu lỗi quay lại, mở lại issue hoặc tạo defect liên quan với bằng chứng mới. Giữ lịch sử trước/sau để đánh giá bản sửa có giảm nhiễu bền vững hay chỉ làm lỗi ít xuất hiện trong một khoảng ngắn.

## 13. Dashboard và nhịp rà soát

Dashboard cần cho biết test nào gây tác động lớn, lý do và tình trạng xử lý. Các chỉ số nên được nhóm theo suite, component, trigger, branch và owner.

| Chỉ số | Ý nghĩa | Câu hỏi quản lý |
|---|---|---|
| Initial failure rate | Tỷ lệ fail ở lần đầu | Test nào thường xuyên tạo cảnh báo? |
| Confirmed flaky rate | Tỷ lệ failure được xác nhận là flaky | Nguồn nhiễu nào cần sửa? |
| Blocking count | Số PR/run bị test chặn | Test nào làm gián đoạn công việc nhiều nhất? |
| Rerun recovery rate | Tỷ lệ fail ban đầu nhưng đạt khi chạy lại | Có bao nhiêu kết quả cần người xác minh? |
| Wasted time | Thời gian rerun và điều tra do nhiễu | Chi phí vận hành đang tập trung ở đâu? |
| Critical-path contribution | Phần thời gian test đóng góp vào đường găng | Test nào kéo dài thời gian phản hồi? |
| Quarantine age | Thời gian test bị cách ly | Mitigation nào đang bị kéo dài? |
| Reopen/regression rate | Tỷ lệ vấn đề quay lại sau sửa | Bản sửa có bền vững không? |

Rà soát hằng tuần có thể tập trung vào test mới gây chặn, issue vượt SLA và ngoại lệ sắp hết hạn. Rà soát hằng tháng xem xu hướng, top nguồn nhiễu, chi phí pipeline và hiệu quả các bản sửa. Nếu một test không chạy đủ thường xuyên để có mẫu tin cậy, ghi rõ điều đó và tránh kết luận mạnh từ dữ liệu ít.

## 14. Tránh tối ưu sai và làm giảm độ bao phủ

Một số hành động làm dashboard trông tốt hơn nhưng giảm chất lượng kiểm thử:

- Tăng retry cho đến khi test cuối cùng đạt rồi báo pass.
- Tắt cả suite vì một test flaky.
- Bỏ test có giá trị cao khỏi gate mà không có kiểm tra thay thế.
- Chuyển mọi test chậm sang nightly khiến regression quan trọng không được kiểm tra trước merge.
- Nới timeout mà không điều tra nguyên nhân chờ lâu.
- Đánh dấu lỗi sản phẩm là lỗi môi trường để tránh chặn release.
- Chỉ đo thời gian test, bỏ qua queue, rerun và thời gian người phát triển điều tra.
- Xếp hạng theo failure rate mà không xét sample size và tác động.

Mỗi quyết định giảm mức chặn cần được đánh giá cùng rủi ro, scope, owner, ngày hết hạn và điều kiện khôi phục. Nếu test bảo vệ chức năng quan trọng, cần giữ một đường kiểm tra thay thế hoặc chuyển gate phù hợp có chủ đích.

## 15. Ví dụ kế hoạch bảo trì một test gây nhiễu

Giả sử `test_payment_confirmation` có 180 lần chạy trong 30 ngày, 9 lần fail ban đầu, 7 lần đạt sau retry và 2 lần xác nhận regression. Test đã làm 8 PR chờ kết quả bổ sung, với 160 phút rerun/điều tra. Test nằm trong required PR gate và bảo vệ luồng thanh toán.

Kế hoạch có thể là:

1. Giữ hai lần regression như defect sản phẩm riêng; không tính chúng là flaky.
2. Điều tra bảy lần fail không ổn định theo worker, transaction và dữ liệu.
3. Chỉ định QA Automation owner; Payment Service owner hỗ trợ xác minh transaction behavior.
4. Tạm chạy test ở job non-blocking có thời hạn nếu đã có kiểm tra thanh toán thay thế được chấp thuận.
5. Sửa fixture để tạo dữ liệu riêng theo worker và cleanup trong teardown.
6. Chạy riêng, chạy cặp test, suite song song và cửa sổ lặp theo cấu hình CI.
7. So sánh blocking count, failure rate và thời gian rerun sau sửa.
8. Gỡ quarantine, bật lại required gate và lưu bằng chứng xác minh.

Kết quả mong đợi không chỉ là pipeline xanh. Nhóm cần chứng minh test vẫn phát hiện regression thanh toán, không còn thất bại do dữ liệu dùng chung và chi phí gián đoạn đã giảm.

## 16. Checklist ưu tiên sửa test gây nhiễu

- [ ] Đã phân biệt regression thật với flaky, false positive và lỗi hạ tầng.
- [ ] Có test ID ổn định và failure event liên kết với CI run.
- [ ] Failure rate có mẫu số và sample size rõ ràng.
- [ ] Đã đo số PR/run bị chặn và thời gian rerun/điều tra.
- [ ] Đã đánh giá giá trị bảo vệ và rủi ro nếu test bị bỏ khỏi gate.
- [ ] Đã xem xét tác động lên critical path và shard chậm nhất.
- [ ] Ưu tiên được giải thích bằng dữ liệu, không chỉ dựa trên số lần fail.
- [ ] Có owner, hành động cụ thể, tiêu chí hoàn thành và ngày xem lại.
- [ ] Mitigation/quarantine có scope, thời hạn và biện pháp thay thế.
- [ ] Bản sửa được xác minh ở điều kiện từng gây lỗi.
- [ ] Đã đo lại blocking count, failure rate, wasted time và pipeline duration.
- [ ] Test đã được đưa lại vào gate và giá trị bảo vệ vẫn được duy trì.

## Kết luận

Ưu tiên sửa test tạo nhiều nhiễu hoặc thường xuyên chặn công việc cần dựa trên tần suất đã phân loại, tác động pipeline, thời gian bị lãng phí, phạm vi người bị ảnh hưởng và giá trị bảo vệ của test. Nhóm cần dùng mẫu số rõ ràng, giữ bằng chứng, phân biệt regression thật với flaky failure và chọn hành động theo nguyên nhân. Mitigation chỉ là tạm thời; bản sửa phải được xác minh trong điều kiện thực tế, đo lại chi phí gián đoạn và khôi phục đầy đủ quality gate. Cách làm này giúp giảm nhiễu mà vẫn giữ được tín hiệu quan trọng của test suite.
