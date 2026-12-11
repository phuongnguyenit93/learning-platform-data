# Theo dõi thời gian xử lý cùng người chịu trách nhiệm

Flaky test là test có thể cho kết quả khác nhau giữa các lần chạy dù mã nguồn, dữ liệu và điều kiện được cho là tương đương. Một test thất thường không chỉ làm pipeline thiếu tin cậy mà còn tạo ra công việc vận hành kéo dài: nhóm phải xác nhận lỗi, thu thập bằng chứng, phân loại nguyên nhân, chọn người xử lý, áp dụng biện pháp tạm thời, sửa và chứng minh test đã ổn định.

Muốn giảm thời gian test ở trạng thái thất thường, cần theo dõi toàn bộ vòng đời xử lý cùng một người chịu trách nhiệm cho từng bước. Chỉ ghi ngày phát hiện và ngày đóng là chưa đủ. Nhóm cần biết thời gian chờ triage, thời gian chờ owner, thời gian điều tra, thời gian chờ thay đổi, thời gian xác minh và thời gian bị tạm cách ly. Các mốc này giúp tìm đúng điểm nghẽn và ngăn flaky test bị bỏ quên trong backlog.

## 1. Xác định đối tượng cần theo dõi

Đối tượng theo dõi nên là một flaky-test issue đại diện cho test hoặc nhóm test có cùng biểu hiện và nguyên nhân đang được điều tra. Một lần thất bại riêng lẻ là một sự kiện thực thi; nó có thể tạo mới hoặc cập nhật một issue hiện có.

Cần phân biệt:

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Test case | Một kiểm thử có định danh ổn định | `tests/test_checkout.py::test_payment_confirmation` |
| Failure event | Một lần test thất bại trong một lần chạy | Test thất bại ở CI run 8421, worker 2 |
| Flaky-test issue | Hồ sơ theo dõi tính không ổn định của test | Test trên thất bại 3/40 lần trong một tuần |
| Root-cause defect | Lỗi sản phẩm, hạ tầng hoặc test harness gây ra sự thất thường | Database fixture dùng chung giữa worker |
| Remediation task | Công việc cụ thể để loại bỏ nguyên nhân | Tạo schema riêng theo worker và bổ sung cleanup |

Không tạo một issue mới cho mọi lần thất bại nếu các lần đó đã được xác nhận thuộc cùng một vấn đề. Đồng thời, không gộp các test khác nhau chỉ vì cùng báo timeout. Duy trì liên kết giữa flaky-test issue, failure event và defect gốc để có thể xem cả xu hướng lẫn bằng chứng từng lần.

Một hồ sơ theo dõi tối thiểu cần có test ID, suite/component, thời điểm phát hiện đầu tiên, lần cuối quan sát thấy lỗi, tỷ lệ thất bại, commit/build, môi trường, seed, shard/worker, bằng chứng, owner và trạng thái hiện tại.

## 2. Định nghĩa các mốc thời gian trong vòng đời

Thống nhất điểm bắt đầu và kết thúc của từng chỉ số trước khi lập dashboard. Nếu mỗi nhóm tính thời gian theo cách khác nhau, số liệu không thể so sánh.

| Chỉ số | Bắt đầu | Kết thúc | Câu hỏi được trả lời |
|---|---|---|---|
| Time to acknowledge | Issue được tạo hoặc cảnh báo được phát | Owner xác nhận đã nhận | Bao lâu thì có người tiếp nhận? |
| Time to triage | Issue được tạo | Có phân loại và mức ưu tiên ban đầu | Bao lâu thì hiểu loại vấn đề và tác động? |
| Time to assign | Issue được tạo hoặc triage hoàn tất theo quy ước | Owner chịu trách nhiệm được chỉ định | Bao lâu thì có người chịu trách nhiệm? |
| Investigation time | Bắt đầu điều tra | Có giả thuyết nguyên nhân được hỗ trợ bằng bằng chứng | Mất bao lâu để khoanh vùng? |
| Time to mitigation | Issue được tạo | Biện pháp tạm thời được áp dụng và xác minh | Bao lâu thì giảm tác động tới pipeline? |
| Time to fix | Issue được tạo | Thay đổi sửa nguyên nhân được hợp nhất hoặc triển khai | Bao lâu để có bản sửa? |
| Verification time | Bản sửa sẵn sàng kiểm tra | Đạt tiêu chí ổn định đã thống nhất | Bao lâu để chứng minh lỗi đã hết? |
| Total resolution time | Issue được tạo | Issue đủ điều kiện đóng | Tổng thời gian xử lý là bao lâu? |

Một số tổ chức cần đo cả thời gian làm việc chủ động và thời gian lịch thực tế (elapsed time). Ví dụ, kỹ sư chỉ dành 3 giờ điều tra trong khi issue mở 5 ngày do chờ môi trường. Cả hai đều có ý nghĩa: active work time phản ánh effort; elapsed time phản ánh thời gian vấn đề tồn tại.

Không trừ thời gian chờ một cách tùy tiện để làm đẹp số liệu. Nếu có trạng thái Blocked hoặc Waiting, hãy ghi rõ thời điểm bắt đầu, lý do, bên đang chờ và thời điểm tiếp tục. Báo cáo nên hiển thị elapsed time cùng phần thời gian bị chặn để người đọc hiểu bối cảnh.

## 3. Thiết lập timeline có thể truy vết

Mỗi chuyển trạng thái cần tạo một sự kiện có timestamp và người thực hiện. Tối thiểu lưu các mốc:

- `detected_at`: failure event đầu tiên được xác định là flaky candidate.
- `issue_created_at`: hồ sơ theo dõi được tạo.
- `acknowledged_at`: owner xác nhận tiếp nhận.
- `triaged_at`: loại vấn đề, severity/priority và phạm vi được ghi nhận.
- `assigned_at`: owner thực hiện được chỉ định.
- `investigation_started_at` và `root_cause_confirmed_at`: bắt đầu điều tra và xác nhận nguyên nhân.
- `mitigated_at`: biện pháp giảm tác động được xác minh.
- `fix_merged_at` hoặc `fix_deployed_at`: bản sửa có mặt trong nhánh/build mục tiêu.
- `verification_started_at` và `verification_passed_at`: giai đoạn xác minh.
- `closed_at`: hồ sơ đáp ứng tiêu chí đóng.

Ghi thời gian theo UTC hoặc timestamp có timezone. Trong cùng một tiến trình, dùng monotonic clock để đo khoảng thời gian; với sự kiện phân tán giữa CI, issue tracker và dịch vụ, lưu timestamp UTC có nguồn phát sinh rõ ràng. Không tính duration bằng cách trừ timestamp từ hai máy nếu đồng hồ chưa được đồng bộ.

Mỗi sự kiện nên mang run ID, test ID, commit SHA, worker/shard ID và actor. Nếu owner được thay đổi, lưu cả owner cũ, owner mới, thời điểm và lý do bàn giao; không ghi đè lịch sử phân công.

## 4. Gán trách nhiệm rõ ràng

Một flaky test có thể đi qua nhiều nhóm. Điều đó không có nghĩa trách nhiệm được chia đều hoặc không ai sở hữu kết quả cuối cùng. Cần phân biệt owner điều phối issue với người thực hiện từng hạng mục.

| Vai trò | Trách nhiệm | Kết quả cần tạo |
|---|---|---|
| Triage owner | Tiếp nhận, phân loại, đánh giá ưu tiên và giữ issue đi đúng luồng | Phân loại, severity/priority, owner tiếp theo |
| Flaky-test owner | Chịu trách nhiệm chính về việc đưa test về trạng thái ổn định | Kế hoạch xử lý, cập nhật tiến độ, bằng chứng đóng |
| Test/component owner | Kiểm tra test code, fixture, assertion và test harness | Phân tích test, thay đổi test hoặc fixture |
| Product/service owner | Điều tra lỗi trong ứng dụng hoặc hợp đồng dịch vụ | Root-cause defect và bản sửa sản phẩm |
| CI/operations owner | Kiểm tra runner, tài nguyên, network, database và cấu hình pipeline | Bằng chứng môi trường, khắc phục hạ tầng |
| Reviewer/QA verifier | Đánh giá bản sửa và xác nhận tiêu chí ổn định | Kết quả review và báo cáo xác minh |

Mỗi issue cần một accountable owner duy nhất tại một thời điểm. Có thể có nhiều người cộng tác, nhưng phải rõ ai chịu trách nhiệm cập nhật trạng thái, nhắc các bên phụ thuộc và đưa issue tới điều kiện đóng.

Nếu chưa biết nhóm nào sở hữu, chỉ định một triage owner tạm thời. Người này chịu trách nhiệm thu thập bằng chứng và điều phối chuyển giao, không để issue ở trạng thái Unassigned vô thời hạn.

## 5. Quy trình xử lý và trạng thái

Một workflow thực tế có thể gồm:

```text
Detected
  -> Acknowledged
  -> Triaged
      -> Assigned
      -> Investigating
          -> Blocked / Waiting
          -> Mitigated
          -> Fix in progress
          -> Ready for verification
              -> Verification failed -> Investigating
              -> Verification passed -> Closed
```

Ý nghĩa và điều kiện chuyển trạng thái:

| Trạng thái | Điều kiện vào | Thông tin cần có |
|---|---|---|
| Detected | Hệ thống phát hiện failure pattern hoặc người dùng báo | Test ID, run ID, kết quả, thời điểm |
| Acknowledged | Có người xác nhận tiếp nhận | Owner, thời điểm phản hồi |
| Triaged | Đã xác định flaky candidate, mức tác động và hướng điều tra | Tần suất, môi trường, ưu tiên, bằng chứng |
| Assigned | Có người chịu trách nhiệm thực hiện | Owner, next action, due/update date |
| Investigating | Đang thu thập bằng chứng và kiểm tra giả thuyết | Giả thuyết, thí nghiệm, kết quả |
| Blocked / Waiting | Công việc phụ thuộc tài nguyên hoặc quyết định bên ngoài | Lý do, bên cần phản hồi, ngày xem lại |
| Mitigated | Biện pháp tạm thời đã giảm tác động | Cách giảm tác động, giới hạn và rủi ro còn lại |
| Fix in progress | Đang triển khai thay đổi loại bỏ nguyên nhân | PR/commit, reviewer, kế hoạch test |
| Ready for verification | Bản sửa có trong build kiểm tra | Build, test plan, môi trường và tiêu chí |
| Closed | Đạt tiêu chí ổn định và bằng chứng đã lưu | Kết quả qua cửa sổ xác minh, liên kết defect và người xác nhận |

Quarantine hoặc tạm bỏ test khỏi status check là một biện pháp giảm tác động, không phải trạng thái đã sửa. Issue vẫn phải mở, có owner, hạn xem xét và kế hoạch đưa test trở lại. Không xóa test hoặc bỏ qua thất bại mà không lưu lý do và bằng chứng.

## 6. Đặt mục tiêu thời gian theo mức ảnh hưởng

Không nên áp dụng một SLA giống nhau cho mọi flaky test. Một test không ổn định chặn phát hành cần phản hồi nhanh hơn một test trong suite ít chạy và không ảnh hưởng quyết định phát hành.

Ví dụ về mục tiêu nội bộ để nhóm điều chỉnh:

| Mức ảnh hưởng | Ví dụ | Acknowledge | Triage/owner | Kế hoạch xử lý |
|---|---|---:|---:|---|
| Critical | Flaky test ở gate phát hành, làm mất độ tin cậy của kết quả release | Trong 1 giờ làm việc | Trong 4 giờ làm việc | Mitigation ngay; cập nhật hằng ngày đến khi kiểm soát |
| High | Test quan trọng ở PR hoặc nhánh chính thường xuyên chặn merge | Trong 4 giờ làm việc | Trong 1 ngày làm việc | Có owner và kế hoạch trong 1 ngày |
| Medium | Test không ổn định trong regression định kỳ nhưng có đường kiểm tra thay thế | Trong 1 ngày làm việc | Trong 2 ngày làm việc | Đưa vào sprint/backlog có ngày xem lại |
| Low | Test ít chạy, tác động nhỏ và có workaround được chấp thuận | Trong 2 ngày làm việc | Trong 5 ngày làm việc | Theo dõi theo chu kỳ bảo trì |

Đây là ví dụ, không phải chuẩn chung. Nhóm cần điều chỉnh theo giờ làm việc, múi giờ, quy mô đội, mức độ quan trọng của pipeline và thỏa thuận vận hành. SLA phải xác định rõ thời gian lịch hay giờ làm việc, thời điểm bắt đầu tính và trường hợp tạm dừng.

Nếu issue vượt SLA, hệ thống nên cảnh báo owner và triage lead. Escalation cần tập trung vào việc tháo gỡ trở ngại, không dùng để quy lỗi cá nhân. Một issue bị Blocked lâu cần có người chịu trách nhiệm xử lý phụ thuộc hoặc quyết định biện pháp tạm thời.

## 7. Ưu tiên dựa trên tác động và dữ liệu

Tần suất thất bại là một tín hiệu quan trọng nhưng không đủ để quyết định ưu tiên. Một test chỉ thất bại 1/100 lần nhưng nằm ở gate phát hành có thể gây thiệt hại lớn hơn test thất bại 5/20 lần trong một suite thử nghiệm không chặn công việc.

Đánh giá cùng các yếu tố:

- **Tần suất:** số lần thất bại trên tổng số lần chạy, theo cửa sổ thời gian và môi trường.
- **Tác động pipeline:** có chặn merge, release, nightly regression hoặc báo cáo chất lượng không?
- **Phạm vi:** một test, một nhóm test, một shard hay toàn bộ suite?
- **Chi phí vận hành:** số lần retry, thời gian điều tra, thời gian runner và công sức người xử lý.
- **Rủi ro bị bỏ sót:** test bị quarantine có bao phủ chức năng quan trọng không?
- **Khả năng tái hiện:** có seed, thứ tự, worker hoặc điều kiện cụ thể giúp khoanh vùng không?
- **Xu hướng:** tỷ lệ thất bại và thời gian xử lý đang tăng hay giảm?

Nên lưu cả failure rate và số lượng mẫu. Tỷ lệ 50% từ 2 lần chạy không có cùng độ tin cậy với 50% từ 2.000 lần chạy. Với test ít chạy, ghi rõ sample size và không xếp hạng chỉ theo phần trăm.

## 8. Theo dõi aging và các điểm nghẽn

Aging là thời gian một issue tồn tại kể từ khi được tạo hoặc từ khi vào một trạng thái cụ thể. Theo dõi tổng tuổi issue cùng tuổi ở từng trạng thái giúp biết công việc đang chậm ở đâu.

| Dấu hiệu | Điểm nghẽn có thể có | Hành động |
|---|---|---|
| Chưa được acknowledge | Không có người trực hoặc cảnh báo không tới đúng kênh | Thiết lập rotation, thông báo và fallback owner |
| Chờ triage lâu | Thiếu bằng chứng hoặc không có người quyết định mức ưu tiên | Chuẩn hóa intake, tổ chức triage theo lịch |
| Assigned nhưng chưa điều tra | Owner có quá nhiều việc hoặc phạm vi chưa rõ | Chia nhỏ action, xác định next step và thời điểm cập nhật |
| Blocked kéo dài | Chờ môi trường, nhà cung cấp hoặc quyết định khác | Chỉ định owner xử lý phụ thuộc, đặt ngày xem lại |
| Fix xong nhưng chưa xác minh | Thiếu môi trường, dữ liệu hoặc người kiểm tra độc lập | Đặt trước cửa sổ verification và người xác nhận |
| Quarantine lâu | Biện pháp tạm thời trở thành trạng thái mặc định | Escalate theo tuổi quarantine và đặt hạn đưa test trở lại |

Báo cáo aging nên phân nhóm theo severity, component, owner, trạng thái và suite. Dùng median và p90/p95 để thấy cả trường hợp thông thường lẫn issue tồn đọng lâu. Một số issue cần thời gian điều tra dài do nguyên nhân khó tái hiện; quan trọng là có cập nhật, giả thuyết và bằng chứng tiến triển, không chỉ là số ngày mở.

## 9. Ví dụ tính thời gian xử lý

Giả sử một test thanh toán được phát hiện thất bại không ổn định:

| Sự kiện | Thời điểm |
|---|---|
| Failure đầu tiên được phát hiện | Thứ Hai 09:00 |
| Issue được tạo | Thứ Hai 09:10 |
| Owner xác nhận | Thứ Hai 10:00 |
| Triage và phân công | Thứ Hai 11:00 |
| Điều tra xác nhận dùng chung dữ liệu giữa worker | Thứ Ba 15:00 |
| Mitigation cô lập test khỏi shard song song | Thứ Ba 16:00 |
| Bản sửa fixture được merge | Thứ Tư 14:00 |
| Bắt đầu cửa sổ xác minh | Thứ Tư 15:00 |
| Xác minh đạt tiêu chí | Thứ Sáu 15:00 |
| Issue đóng | Thứ Sáu 16:00 |

Từ timeline này có thể tính:

- Time to acknowledge: 50 phút kể từ lúc issue được tạo.
- Time to triage/assign: 1 giờ 50 phút kể từ lúc issue được tạo.
- Investigation time: 1 ngày 4 giờ kể từ lúc bắt đầu điều tra theo mốc phân công đã ghi.
- Time to mitigation: 1 ngày 6 giờ 50 phút kể từ lúc issue được tạo.
- Time to fix: 2 ngày 4 giờ 50 phút kể từ lúc issue được tạo.
- Verification window: 2 ngày.
- Total resolution time: 4 ngày 6 giờ 50 phút kể từ lúc issue được tạo đến khi đóng.

Ví dụ này dùng thời gian lịch và bỏ qua khác biệt ngày nghỉ. Báo cáo thực tế nên lưu thêm active work time, blocked time và thời gian ngoài giờ làm việc nếu SLA được tính theo giờ làm việc. Không trừ thời gian quarantine khỏi total resolution time; quarantine là một phần của vòng đời và cần được nhìn thấy riêng.

## 10. Xác minh ổn định trước khi đóng

Một bản sửa đã merge không đồng nghĩa flaky test đã hết. Cần đặt tiêu chí xác minh trước khi chạy, tránh quyết định đóng dựa trên một lần đạt.

Tiêu chí có thể bao gồm:

- Chạy đủ số lần tối thiểu đã định trong cùng cấu hình mục tiêu.
- Chạy trên các worker/shard và môi trường từng gây lỗi.
- Kiểm tra cả chế độ tuần tự và song song nếu lỗi có liên quan concurrency.
- Giữ nguyên hoặc ghi rõ seed, dữ liệu, phiên bản và cấu hình.
- Không có failure event mới thuộc cùng signature trong cửa sổ theo dõi.
- Không tăng retry hoặc quarantine để làm tỷ lệ đạt trông tốt hơn.
- Regression test liên quan vẫn đạt và không làm giảm độ bao phủ cần thiết.

Số lần chạy cần dựa trên tần suất thực tế và mức tin cậy mong muốn. Nếu test trước đây chỉ chạy vài lần mỗi ngày, không thể kết luận ổn định sau 20 lần chạy nhanh trong một giờ nếu lỗi phụ thuộc thời gian hoặc dữ liệu tích lũy. Hãy ghi rõ sample size, thời lượng cửa sổ và điều kiện xác minh.

Khi xác minh thất bại, chuyển issue lại Investigating, lưu attempt mới và cập nhật giả thuyết. Không tạo issue mới nếu đây là cùng nguyên nhân chưa được giải quyết; nếu xuất hiện nguyên nhân khác, tạo defect liên quan và giữ quan hệ với hồ sơ flaky ban đầu.

## 11. Dashboard và báo cáo quản lý

Dashboard nên hỗ trợ cả điều phối hàng ngày lẫn cải thiện hệ thống. Các nhóm chỉ số nên gồm:

| Nhóm | Chỉ số |
|---|---|
| Khối lượng | Số flaky issue mới, đang mở, đã quarantine, đã đóng |
| Tốc độ phản hồi | Median/p90 time to acknowledge, time to triage, time to assign |
| Tốc độ xử lý | Median/p90 time to mitigation, time to fix, total resolution time |
| Tồn đọng | Aging theo severity, owner, component và trạng thái |
| Ổn định | Failure rate, số lần retry, số test tái phát sau khi đóng |
| Biện pháp tạm thời | Số test quarantine, tuổi quarantine, test chưa được đưa trở lại |
| Chất lượng | Tỷ lệ reopen, tỷ lệ xác minh đạt, số issue thiếu bằng chứng |

Một bảng điều phối hằng ngày có thể hiển thị:

| Issue | Test/component | Severity | Owner | State | Age | Next action |
|---|---|---|---|---|---:|---|
| FLK-104 | payment confirmation | High | QA Automation | Investigating | 2 ngày | Kiểm tra transaction isolation |
| FLK-117 | catalog search | Medium | Search team | Blocked | 5 ngày | Chờ môi trường dữ liệu |
| FLK-121 | report export | Low | Reporting team | Ready for verification | 1 ngày | Chạy 100 lượt trên runner mục tiêu |

Tên issue và số liệu trong bảng chỉ là ví dụ. Dashboard thực tế cần lấy dữ liệu từ issue tracker và CI event, không nhập tay nếu có thể tự động hóa. Nếu cập nhật thủ công, cần owner và lịch cập nhật để dữ liệu không bị cũ.

## 12. Tích hợp theo dõi vào CI và issue tracker

CI có thể tạo hoặc cập nhật failure event tự động khi test thất bại. Tuy nhiên, tự động phát hiện không đồng nghĩa tự động kết luận flaky. Hệ thống nên phân biệt lần thất bại đơn lẻ, failure lặp lại và kết quả đạt sau retry.

Một record sự kiện tham khảo:

~~~json
{
  "event": "test.failure",
  "test_id": "tests/test_checkout.py::test_payment_confirmation",
  "run_id": "ci-8421",
  "attempt": 1,
  "commit_sha": "4f2a9c1",
  "environment": "linux-ci",
  "shard_id": "shard-2",
  "worker_id": "gw1",
  "seed": 18421,
  "timestamp": "2026-12-11T09:12:30Z",
  "failure_signature": "GatewayTimeout",
  "artifact_ref": "test-evidence-ci-8421"
}
~~~

Từ các sự kiện, hệ thống có thể:

1. Nhóm theo test ID và failure signature để tìm ứng viên.
2. So sánh tỷ lệ thất bại với số lần chạy trong một cửa sổ.
3. Tạo hoặc cập nhật flaky-test issue khi đạt điều kiện phát hiện đã định.
4. Gán triage owner theo component hoặc suite.
5. Phát cảnh báo khi issue chưa được acknowledge hoặc vượt SLA.
6. Đồng bộ trạng thái, owner và mốc thời gian từ issue tracker.
7. Đính kèm log, JUnit report và artifact của từng attempt.

Cần tránh tự động đóng issue chỉ vì các lần chạy gần đây đều đạt. Việc đóng cần xác nhận tiêu chí ổn định và người có trách nhiệm. Cũng không tự động retry vô hạn; giới hạn retry, lưu kết quả từng attempt và giữ nguyên trạng thái thất bại ban đầu.

## 13. Quản lý bàn giao và thay đổi owner

Owner có thể thay đổi do luân phiên trực, thay đổi nhóm hoặc phát hiện nguyên nhân thuộc thành phần khác. Bàn giao cần giữ tính liên tục.

Mỗi lần chuyển owner nên ghi:

- Owner cũ và owner mới.
- Thời điểm chuyển và lý do.
- Tóm tắt điều đã xác minh.
- Giả thuyết đang kiểm tra và giả thuyết đã loại trừ.
- Liên kết log, run, trace, PR và defect liên quan.
- Hành động tiếp theo cùng thời hạn cập nhật.
- Trạng thái blocked và bên cần phối hợp nếu có.

Không reset thời điểm phát hiện hoặc tạo issue mới chỉ vì đổi owner. Total resolution time phải tiếp tục tính từ issue ban đầu; có thể đo riêng thời gian mỗi owner phụ trách để hiểu luồng bàn giao nhưng không dùng nó thay cho tuổi thực của defect.

Nếu owner rời nhóm hoặc không thể tiếp tục, triage lead phải chỉ định người thay thế. Không để trách nhiệm tồn tại dưới dạng một tên nhóm chung mà không có cá nhân hoặc vai trò điều phối.

## 14. Tránh biến chỉ số thời gian thành áp lực sai lệch

SLA và dashboard là công cụ cải thiện luồng công việc, không phải thước đo để đổ lỗi cá nhân. Nếu chỉ đánh giá owner theo số ngày đóng issue, có thể xuất hiện hành vi đóng sớm, gắn nhãn sai, retry để đạt hoặc quarantine test kéo dài.

Để tránh điều đó:

- Đánh giá cùng chất lượng nguyên nhân gốc, tỷ lệ tái phát và kết quả xác minh.
- Phân biệt thời gian owner kiểm soát với thời gian chờ phụ thuộc bên ngoài.
- Không phạt owner vì ghi nhận Blocked trung thực; yêu cầu có kế hoạch tháo gỡ.
- Không xem quarantine là hoàn tất.
- Không dùng số lượng issue đóng làm chỉ số năng suất duy nhất.
- Xem xét độ khó, mức độ ảnh hưởng và chất lượng bằng chứng.
- Cho phép cập nhật SLA khi phạm vi điều tra thay đổi, nhưng lưu lý do và người phê duyệt.

Mục tiêu là giảm thời gian test không ổn định tồn tại trong hệ thống và giảm công sức lặp lại của cả nhóm, đồng thời bảo đảm test quan trọng vẫn được thực thi và có bằng chứng đáng tin cậy.

## 15. Checklist theo dõi flaky test đến khi đóng

- [ ] Có hồ sơ flaky-test issue với test ID và failure event liên quan.
- [ ] Ghi thời điểm phát hiện, acknowledge, triage, assign và các mốc xử lý.
- [ ] Có một accountable owner tại mỗi thời điểm.
- [ ] Severity/priority dựa trên tác động pipeline, phạm vi và tần suất có sample size.
- [ ] Có next action, thời hạn cập nhật và lý do nếu đang Blocked.
- [ ] Mitigation/quarantine được ghi rõ rủi ro, owner và hạn xem xét.
- [ ] Các lần retry và failure ban đầu được giữ lại làm bằng chứng.
- [ ] Bản sửa liên kết tới commit/PR và root-cause defect.
- [ ] Tiêu chí xác minh được thống nhất trước khi chạy.
- [ ] Cửa sổ xác minh bao gồm môi trường, worker hoặc điều kiện từng gây lỗi.
- [ ] Dashboard theo dõi aging, SLA, time to fix, reopen và quarantine age.
- [ ] Bàn giao owner giữ nguyên timeline và lịch sử quyết định.
- [ ] Issue chỉ đóng khi đạt tiêu chí ổn định và có người xác nhận.

## Kết luận

Theo dõi thời gian xử lý flaky test cần bao phủ từ phát hiện đến xác minh và đóng, với các mốc acknowledge, triage, assign, investigation, mitigation, fix và verification được định nghĩa nhất quán. Mỗi issue cần một accountable owner, hành động tiếp theo và thời điểm cập nhật; khi có nhiều nhóm tham gia, lịch sử bàn giao phải được giữ lại. Kết hợp SLA theo mức ảnh hưởng, báo cáo aging, dữ liệu CI và tiêu chí xác minh ổn định giúp nhóm phát hiện điểm nghẽn, kiểm soát quarantine và giảm thời gian test thất thường tồn tại mà vẫn bảo đảm kết quả kiểm thử có thể tin cậy và truy vết.