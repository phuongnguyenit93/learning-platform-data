# Nhận diện dấu hiệu bộ test xuống cấp theo thời gian

Một bộ test có thể vẫn chạy xanh nhưng chất lượng bảo vệ sản phẩm đã giảm. Test có thể kiểm tra những hành vi ít còn quan trọng, bỏ sót thay đổi mới, mất độ ổn định, chạy ngày càng lâu hoặc cần nhiều công sức để bảo trì. Nếu chỉ nhìn tỷ lệ pass của lần chạy gần nhất, nhóm khó nhận ra những thay đổi âm thầm này. Vì vậy, cần theo dõi sức khỏe test suite theo thời gian bằng nhiều tín hiệu và đối chiếu chúng với thay đổi của mã nguồn, môi trường và quy trình thực thi.

Trong hoạt động tổ chức và vận hành kiểm thử, bảo trì test suite là công việc liên tục: giữ test đúng mục tiêu, đáng tin cậy, có khả năng phát hiện defect và có chi phí vận hành hợp lý. Bài học này trình bày các dấu hiệu xuống cấp, cách đo và diễn giải xu hướng, cách phân biệt vấn đề của test với vấn đề của sản phẩm hoặc hạ tầng, và cách biến tín hiệu thành kế hoạch cải tiến.

## 1. Test suite xuống cấp biểu hiện như thế nào?

Test suite xuống cấp khi khả năng cung cấp bằng chứng đáng tin cậy về chất lượng sản phẩm suy giảm. Sự xuống cấp có thể xuất hiện dù số lượng test tăng và pipeline vẫn báo thành công.

Các dạng phổ biến:

| Dạng xuống cấp | Biểu hiện | Hệ quả |
| --- | --- | --- |
| Mất độ ổn định | Cùng test lúc pass lúc fail, cần retry thường xuyên | CI nhiễu, nhóm mất niềm tin vào kết quả |
| Thời gian chạy tăng | Thời lượng và thời gian chờ tăng qua các release | Feedback chậm, developer có xu hướng bỏ qua hoặc giảm phạm vi test |
| Bao phủ lỗi giảm | Thay đổi mới không có test phù hợp, defect lọt qua | Suite xanh nhưng không phát hiện lỗi quan trọng |
| Test lỗi thời | Assertion, dữ liệu hoặc kỳ vọng không còn khớp hành vi sản phẩm | Test fail giả hoặc xác nhận hành vi cũ không còn cần thiết |
| Trùng lặp và mất cân đối | Nhiều test kiểm tra cùng một đường đi, trong khi luồng quan trọng thiếu kiểm tra | Chi phí cao nhưng giá trị bảo vệ thấp |
| Chi phí bảo trì tăng | Nhiều sửa chữa nhỏ sau mỗi thay đổi, test phụ thuộc cấu trúc nội bộ | Suite dễ vỡ và khó mở rộng |
| Khó điều tra | Thiếu log, metadata, owner hoặc cách tái hiện | Thời gian phân loại và sửa lỗi kéo dài |
| Nợ vận hành tích tụ | Test bị skip/quarantine lâu, dependency và runner không được cập nhật | Phạm vi bảo vệ thực tế nhỏ hơn phạm vi trên báo cáo |

Không có một chỉ số đơn lẻ chứng minh suite đang tốt hay xấu. Cần nhìn các tín hiệu cùng nhau và xem xu hướng qua nhiều chu kỳ phát hành.

## 2. Theo dõi độ ổn định và mức độ flaky

Độ ổn định cho biết cùng một test trong các điều kiện tương đương có tạo ra kết quả nhất quán hay không. Dấu hiệu xuống cấp thường gặp:

- First-attempt failure rate tăng dù final failure rate vẫn thấp.
- Retry rate tăng hoặc test thường chỉ pass sau khi chạy lại.
- Một test có kết quả khác nhau giữa các runner, shard, browser hoặc thời điểm.
- Số test bị quarantine tăng, tuổi quarantine kéo dài hoặc không có owner.
- Test thường timeout, bị hủy hoặc phụ thuộc vào thứ tự chạy.

Phân biệt execution và attempt khi tính toán. Một execution có thể có nhiều attempt do retry. Nếu gộp attempt thành execution, số liệu sẽ sai mẫu số và che mất hành vi flaky.

Các chỉ số hữu ích:

| Chỉ số | Cách tính | Dấu hiệu cần xem xét |
| --- | --- | --- |
| First-attempt failure rate | Executions có attempt đầu fail / executions có attempt đầu hoàn tất | Tăng kéo dài hoặc tăng mạnh sau một thay đổi |
| Retry rate | Executions cần ít nhất một retry / executions có attempt đầu hoàn tất | Tăng dù trạng thái cuối vẫn pass |
| Final execution failure rate | Executions có trạng thái cuối fail / executions có trạng thái cuối pass hoặc fail | Tăng cho thấy lỗi chưa được retry xử lý |
| Flaky-test count | Số test ID có kết quả không nhất quán theo tiêu chí của nhóm | Tăng hoặc tập trung ở một nhóm test |
| Quarantine age | Thời gian từ khi test được cách ly tới hiện tại | Nhiều mục quá hạn hoặc không có lịch khôi phục |

Ví dụ, một suite có 1.000 executions trong tuần. Có 35 execution fail ở attempt đầu, 28 execution pass sau retry và 7 execution vẫn fail. First-attempt failure rate là 3,5%, retry rate là 2,8% nếu 28 execution trong số 1.000 cần retry, còn final execution failure rate là 0,7%. Nếu dashboard chỉ hiển thị 0,7%, mức độ nhiễu do retry bị che khuất.

Không gắn nhãn flaky chỉ vì một lần fail. Xác định failure signature, số lần chạy, điều kiện tương đương và ngưỡng phân loại. Giữ trạng thái chưa xác định khi chưa đủ bằng chứng.

## 3. Theo dõi thời lượng và khả năng phản hồi của CI

Test suite có thể chậm dần vì số test tăng, fixture nặng, dữ liệu lớn, dependency chậm, retry hoặc phân phối shard kém. Thời gian tổng của pipeline cũng gồm thời gian chờ runner, setup, cài dependency và thu thập artifact. Cần tách các thành phần để biết chính xác phần nào đang tăng.

Theo dõi:

- Tổng thời gian từ lúc commit tới khi có kết quả gate.
- Thời gian queue chờ runner.
- Thời gian setup và teardown của job/shard.
- Thời lượng test, theo test ID và theo nhóm test.
- Phân vị P50, P90 hoặc P95 thay vì chỉ dùng trung bình.
- Tỷ lệ timeout, retry và job bị hủy.
- Mức mất cân bằng giữa shard nhanh nhất và shard chậm nhất.

P50 cho biết thời lượng ở giữa phân bố; P90/P95 giúp thấy nhóm lần chạy chậm. Trung bình có thể bị kéo lệch bởi một vài test rất dài hoặc lần chạy bất thường.

Ví dụ xu hướng theo tuần:

| Tuần | Tổng thời gian suite | P90 test duration | Queue time trung vị | Retry rate |
| --- | ---: | ---: | ---: | ---: |
| W1 | 18 phút | 42 giây | 1 phút | 0,8% |
| W2 | 20 phút | 47 giây | 1 phút | 1,0% |
| W3 | 24 phút | 58 giây | 2 phút | 1,7% |
| W4 | 29 phút | 76 giây | 4 phút | 2,9% |

Trong ví dụ, nhiều chỉ số cùng tăng. Điều đó gợi ý suite có thể đang chịu cả chi phí thực thi tăng lẫn áp lực runner hoặc flaky retry. Không nên vội kết luận nguyên nhân chỉ từ bảng tổng hợp; cần phân đoạn theo test, shard, runner và commit.

### Dấu hiệu cần điều tra

- Một test tăng thời lượng liên tục qua nhiều commit dù dữ liệu và runner tương đương.
- P90 tăng trong khi P50 ổn định: một nhóm test hoặc điều kiện đang trở nên chậm bất thường.
- Queue time tăng nhưng thời lượng test không đổi: có thể thiếu runner hoặc concurrency bị giới hạn.
- Một shard luôn là shard cuối cùng: phân phối tải hoặc một test dài đang tạo nút thắt.
- Thời gian teardown tăng: cleanup, đóng kết nối hoặc giải phóng tài nguyên có vấn đề.

## 4. Đánh giá độ bao phủ và khả năng phát hiện defect

Số lượng test không đồng nghĩa với mức bảo vệ. Một suite có thể tăng từ 500 lên 800 test nhưng vẫn bỏ trống những hành vi mới hoặc chỉ kiểm tra đường đi phổ biến.

Các tín hiệu cần xem:

**Liên kết yêu cầu và rủi ro:** hành vi nghiệp vụ, requirement, API contract và rủi ro quan trọng có test tương ứng hay không. Khi requirement thay đổi, test liên quan có được cập nhật không?

**Coverage theo mã nguồn:** line/branch coverage có thể cho biết mã nào được thực thi, nhưng không chứng minh assertion kiểm tra đúng kết quả. Coverage cao không đồng nghĩa với test hiệu quả.

**Mutation testing:** thay đổi có chủ đích một toán tử hoặc nhánh logic để xem test có phát hiện không. Mutation score thấp hoặc giảm có thể cho thấy assertion yếu, nhưng cần xem mutant tương đương và phạm vi công cụ.

**Defect escape:** defect được phát hiện sau khi phát hành có thuộc hành vi mà suite đáng lẽ phải bảo vệ không? Nếu nhiều defect cùng loại lọt qua, cần xem lại test design và coverage theo rủi ro.

**Change-based test selection:** các file hoặc thành phần thay đổi có được liên kết tới test phù hợp không? Nếu lựa chọn test bỏ sót dependency, CI nhanh hơn nhưng có thể giảm khả năng phát hiện regression.

Không sử dụng coverage line như mục tiêu duy nhất. Một test có thể thực thi dòng code mà không kiểm tra kết quả; một assertion có thể luôn đúng hoặc kiểm tra giá trị không liên quan. Cần review oracle và chất lượng dữ liệu cùng với coverage.

### Các chỉ số hiệu quả

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Requirement/risk coverage | Tỷ lệ hành vi hoặc rủi ro quan trọng có test | Cần phân loại requirement và mức rủi ro nhất quán |
| Line/branch coverage | Phần mã được thực thi | Không đo chất lượng assertion |
| Mutation score | Tỷ lệ mutant bị test phát hiện trong tập mutant hợp lệ | Phụ thuộc công cụ, loại mutant và mutant tương đương |
| Defect escape rate | Defect phát hiện sau release trên tổng defect trong phạm vi đo | Bị ảnh hưởng bởi mức độ báo cáo và cách phân loại |
| Regression detection rate | Tỷ lệ lỗi hồi quy đã biết được test phát hiện | Chỉ có ý nghĩa nếu tập lỗi kiểm chứng đủ đại diện |

## 5. Nhận diện test lỗi thời, trùng lặp và không còn giá trị

Test suite thường tích tụ test khi sản phẩm phát triển. Một số test không còn kiểm tra hành vi cần bảo vệ; một số test khác cùng kiểm tra một đường đi nhưng không bổ sung điều kiện mới.

Dấu hiệu test lỗi thời:

- Test thường xuyên phải sửa chỉ vì đổi tên class, selector, layout hoặc cấu trúc nội bộ không ảnh hưởng contract.
- Assertion mong đợi hành vi đã bị loại bỏ hoặc thay đổi theo requirement mới.
- Fixture tạo dữ liệu hoặc trạng thái không còn tồn tại trong môi trường thực.
- Test luôn bị skip do feature đã ngừng hỗ trợ nhưng chưa được đánh giá loại bỏ.
- Tài liệu và test ID trỏ tới owner hoặc module đã thay đổi.

Dấu hiệu trùng lặp:

- Nhiều test có cùng tiền điều kiện, thao tác và assertion, chỉ khác dữ liệu không tạo thêm giá trị.
- Cùng một lỗi được kiểm tra lặp ở nhiều tầng mà không có lý do về phạm vi.
- Nhiều test UI kiểm tra chi tiết nội bộ giống nhau, khiến một thay đổi giao diện làm vỡ hàng loạt test.
- Suite có số lượng lớn nhưng requirement quan trọng vẫn không có test.

Không xóa test chỉ vì nó chạy giống test khác. Hai test có thể giống thao tác nhưng kiểm tra rủi ro khác nhau, chẳng hạn quyền của hai vai trò hoặc hành vi trên hai loại dữ liệu. Trước khi gộp hoặc loại bỏ, xác định mục tiêu, assertion, phạm vi và bằng chứng mà từng test cung cấp.

Một quy trình review test có thể hỏi:

1. Test đang bảo vệ requirement hoặc rủi ro nào?
2. Điều kiện và assertion có còn đúng với hành vi hiện tại?
3. Có test nào khác đã bảo vệ cùng invariant không?
4. Nếu bỏ test, có khoảng trống kiểm thử nào xuất hiện?
5. Có thể chuyển kiểm tra xuống tầng nhanh và ổn định hơn mà vẫn giữ giá trị không?

## 6. Theo dõi chi phí bảo trì và độ dễ thay đổi

Một suite có giá trị thấp thường đòi hỏi nhiều công sức để giữ cho nó chạy. Đo chi phí bảo trì giúp nhận ra phần nào đang tiêu tốn nguồn lực không tương xứng.

Các tín hiệu:

- Số lần sửa test do thay đổi sản phẩm nhưng không thay đổi hành vi nghiệp vụ.
- Số test bị sửa sau mỗi lần đổi selector, API client, fixture hoặc framework.
- Thời gian trung bình từ failure tới phân loại và xác định owner.
- Thời gian khôi phục test sau khi môi trường hoặc dependency thay đổi.
- Số test không có owner, tài liệu hoặc hướng dẫn tái hiện.
- Số lần phải cập nhật snapshot/baseline thủ công.
- Tỷ lệ thay đổi trong helper dùng chung gây vỡ nhiều test không liên quan.

Có thể đo maintenance effort theo giờ công hoặc số pull request sửa test, nhưng phải phân biệt sửa test để phản ánh thay đổi requirement với sửa chữa do test mong manh. Một số lượng pull request cao không tự động là xấu nếu sản phẩm đang phát triển nhanh và test được cập nhật có chủ đích.

### Test dễ bảo trì thường có đặc điểm gì?

- Kiểm tra hành vi qua contract hoặc giao diện ổn định.
- Có fixture và dữ liệu riêng, vòng đời rõ ràng.
- Assertion tập trung vào kết quả quan trọng thay vì chi tiết triển khai.
- Có ID, owner và tài liệu giúp tìm đúng nguồn khi fail.
- Có thể chạy độc lập và không phụ thuộc thứ tự.
- Log và evidence đủ để phân loại lỗi mà không cần nhiều lần chạy thủ công.

## 7. Đánh giá sức khỏe dữ liệu, môi trường và dependency

Test suite có thể xuống cấp vì môi trường thực thi thay đổi nhanh hơn test code:

- Browser, driver, runtime hoặc framework hết hỗ trợ.
- Dependency scanner, test runner hoặc plugin có phiên bản cũ và lỗi đã biết.
- Fixture dùng schema hoặc seed data không còn đồng bộ với ứng dụng.
- Dữ liệu dùng chung gây va chạm khi chạy song song.
- Container image, chứng thư, secret hoặc cấu hình môi trường hết hạn.
- Service giả lập khác biệt quá nhiều so với dependency thật.
- Runner image thay đổi làm thời gian, locale, font hoặc timezone khác đi.

Theo dõi phiên bản toolchain và môi trường cùng test result. Khi nâng dependency, thực hiện thay đổi có kiểm soát, chạy tập test đại diện và lưu version trước/sau. Không nâng nhiều thành phần không liên quan cùng lúc nếu mục tiêu là xác định nguồn gây regression.

### Dấu hiệu từ dữ liệu và fixture

- Tỷ lệ lỗi tăng sau khi seed hoặc schema được cập nhật.
- Test pass riêng lẻ nhưng fail khi chạy cả suite.
- Lỗi tập trung ở một tenant, tài khoản hoặc namespace.
- Cleanup thất bại hoặc dữ liệu cũ còn lại giữa các run.
- Test cần reset thủ công môi trường mới chạy được.

Các dấu hiệu này thường liên quan tới tính cô lập. Cần đo cleanup success, resource tồn dư, collision rate và tỷ lệ test phụ thuộc thứ tự nếu có dữ liệu.

## 8. Khả năng quan sát và truy nguyên failure

Khi test fail, nhóm cần nhanh chóng biết test nào, ở commit nào, trong môi trường nào và điều kiện gì. Nếu thời gian điều tra tăng, suite có thể đã mất khả năng cung cấp bằng chứng hữu ích.

Theo dõi:

- Evidence completeness: tỷ lệ failure có report, log và bằng chứng tối thiểu.
- Time to triage: thời gian từ khi pipeline báo lỗi tới khi xác định nhóm nguyên nhân.
- Reproduction success: tỷ lệ failure có thể tái hiện trong điều kiện đã ghi.
- Owner coverage: tỷ lệ test có owner hoặc nhóm phụ trách rõ.
- Metadata completeness: tỷ lệ execution có commit, runner, environment, test ID và attempt ID.
- Duplicate/unknown failure rate: tỷ lệ failure chưa phân loại hoặc bị gộp sai.

Một failure report chỉ ghi “assertion failed” có thể không đủ. Với test giao diện, cần screenshot hoặc video ở bước lỗi; với API, cần request ID và status; với test tích hợp, cần log/trace từ các service liên quan. Bằng chứng phải được làm sạch secret và dữ liệu nhạy cảm trước khi chia sẻ.

Nếu evidence completeness giảm hoặc time to triage tăng, hãy kiểm tra cơ chế capture, upload, retention và liên kết report. Thêm log tùy tiện không phải lúc nào cũng cải thiện khả năng điều tra; cần ghi thông tin có cấu trúc và định danh liên kết.

## 9. Phân biệt xu hướng xuống cấp với thay đổi tự nhiên

Không phải mọi biến động đều là dấu hiệu suite xuống cấp. Thời gian chạy có thể tăng vì sản phẩm có thêm luồng; tỷ lệ fail có thể tăng vì test vừa phát hiện defect thật; số test có thể giảm do loại bỏ tính năng.

Trước khi kết luận, chuẩn hóa phép so sánh:

- So sánh cùng loại runner hoặc ghi rõ khác biệt năng lực máy.
- Tách queue time khỏi test execution time.
- Giữ cùng định nghĩa test ID, execution, attempt và failure category.
- Xem thay đổi test inventory, phạm vi và tần suất chạy.
- Ghi commit, artifact, browser/runtime và environment revision.
- Xem số mẫu và khoảng thời gian quan sát.
- Tách thay đổi do tăng phạm vi khỏi thay đổi do regression.

Ví dụ, suite có thời lượng tăng 20% sau khi thêm một nhóm test end-to-end quan trọng. Đây có thể là chi phí hợp lý nếu nhóm test bổ sung bảo vệ rủi ro mới. Ngược lại, nếu thời lượng tăng do cùng một test chờ cố định 30 giây trong mọi lần chạy, đó là tín hiệu cần tối ưu.

### So sánh theo baseline

Chọn baseline đại diện, chẳng hạn trung vị của 4 đến 8 tuần gần nhất trong cùng loại runner và cùng phạm vi suite. Khoảng thời gian chỉ là gợi ý; cần đủ dữ liệu và tính đến chu kỳ release của dự án.

Với mỗi metric, ghi:

- Giá trị hiện tại.
- Baseline và khoảng biến động bình thường.
- Mức thay đổi tuyệt đối và tương đối.
- Số executions hoặc số test được đo.
- Các thay đổi môi trường, code hoặc inventory trong kỳ.

Không đặt ngưỡng cảnh báo duy nhất cho tất cả test. Có thể đặt ngưỡng riêng theo mức quan trọng, thời lượng, lịch sử và chi phí lỗi. Ngưỡng nên được review khi suite hoặc năng lực runner thay đổi.

## 10. Bảng tín hiệu sức khỏe test suite

Một scorecard có thể tổng hợp nhiều nhóm tín hiệu mà vẫn giữ nguyên dữ liệu chi tiết:

| Nhóm | Metric theo dõi | Dấu hiệu suy giảm | Câu hỏi điều tra |
| --- | --- | --- | --- |
| Reliability | First-attempt failure, retry, flaky test | Tăng qua nhiều chu kỳ | Lỗi do test, sản phẩm, dữ liệu hay runner? |
| Performance | P50/P90 duration, queue time, shard spread | P90 hoặc queue tăng kéo dài | Test nào hoặc thành phần nào tạo nút thắt? |
| Effectiveness | Risk coverage, mutation score, escaped defects | Coverage giảm hoặc defect lọt qua tăng | Test có kiểm tra đúng hành vi mới không? |
| Maintainability | Sửa test, thời gian triage, test không owner | Chi phí sửa và điều tra tăng | Test phụ thuộc chi tiết nội bộ hoặc thiếu tài liệu ở đâu? |
| Isolation | Cleanup failure, order dependency, data collision | Test fail khi chạy cùng suite/song song | Tài nguyên nào đang dùng chung? |
| Observability | Evidence completeness, metadata completeness | Failure không đủ bằng chứng | Capture/upload/retention có bị hỏng? |
| Governance | Quarantine age, skipped, overdue review | Test bị cách ly hoặc bỏ qua lâu | Ai sở hữu và điều kiện khôi phục là gì? |

Không nên gộp tất cả thành một điểm sức khỏe duy nhất nếu điểm đó che khuất một rủi ro nghiêm trọng. Có thể dùng màu hoặc trạng thái cho từng nhóm, nhưng dashboard phải cho phép xem metric gốc, mẫu số và xu hướng.

## 11. Quy trình phát hiện và xử lý xuống cấp

Một chu kỳ review định kỳ có thể thực hiện như sau:

1. **Thu thập dữ liệu:** lấy kết quả test, thời lượng, retry, coverage, defect, quarantine và metadata môi trường.
2. **Kiểm tra chất lượng dữ liệu:** loại record trùng, phân loại infra error, xác minh report đầy đủ và giữ mẫu số.
3. **Phát hiện xu hướng:** so sánh baseline theo test, nhóm test, runner, môi trường và release.
4. **Chọn tín hiệu cần điều tra:** ưu tiên thay đổi lớn, kéo dài hoặc ảnh hưởng tới luồng quan trọng.
5. **Tìm nguyên nhân:** xem log, trace, fixture, test code, dependency, CI config và thay đổi sản phẩm.
6. **Lập hành động:** sửa test, cải thiện dữ liệu, tối ưu shard, cập nhật dependency hoặc bổ sung coverage theo nguyên nhân.
7. **Xác minh:** chạy test trong điều kiện đại diện và kiểm tra rằng hành động không làm mất khả năng phát hiện defect.
8. **Theo dõi sau sửa:** so sánh với baseline qua nhiều chu kỳ và cập nhật trạng thái action/quarantine.

Có thể review nhanh hằng tuần cho reliability và CI duration, review sâu theo tháng hoặc theo release cho coverage, duplication và maintainability. Tần suất phải phù hợp với tốc độ phát triển và mức rủi ro của sản phẩm.

## 12. Ví dụ điều tra một suite đang xuống cấp

Giả sử trong sáu tuần, nhóm quan sát:

- Retry rate tăng từ 1% lên 5%.
- P90 duration tăng từ 55 giây lên 95 giây.
- Số test quarantine tăng từ 4 lên 11.
- Evidence completeness giảm từ 96% xuống 78%.
- Defect sau release liên quan tới phân quyền tăng.

Không nên kết luận ngay rằng “test suite yếu”. Hãy tách từng tín hiệu:

1. Phân đoạn retry theo runner và browser để xem có tập trung ở một image mới hay không.
2. Xem P90 theo test ID để xác định nhóm test chậm; tách queue time và thời gian test.
3. Review 11 mục quarantine: tuổi, owner, lịch chạy và lý do chưa khôi phục.
4. Kiểm tra job upload report và evidence capture có thay đổi không.
5. Đối chiếu defect phân quyền với requirement và test coverage theo role/tenant.

Kết quả điều tra có thể cho thấy runner image mới làm timeout tăng; một số test bị quarantine không còn chạy nightly do filter thay đổi; đồng thời test phân quyền chỉ kiểm tra quyền của admin mà chưa kiểm tra truy cập chéo tenant. Khi đó cần ba nhóm hành động riêng: sửa runner/lịch chạy, khôi phục evidence và bổ sung test cho ranh giới phân quyền. Một chỉ số tổng hợp không thể chỉ ra ba vấn đề khác nhau này.

## 13. Chuyển tín hiệu thành backlog bảo trì

Mỗi vấn đề được xác nhận nên tạo action có:

- Metric hoặc test ID liên quan.
- Baseline và bằng chứng cho thấy xu hướng xuống cấp.
- Nguyên nhân hoặc giả thuyết cần xác minh.
- Hành động cụ thể và phạm vi ảnh hưởng.
- Owner, ưu tiên và thời hạn.
- Tiêu chí nghiệm thu và chỉ số đánh giá sau sửa.

Ví dụ:

| Tín hiệu | Hành động | Xác minh |
| --- | --- | --- |
| Retry tập trung ở test checkout do delay cố định | Thay sleep bằng wait theo điều kiện và timeout rõ | So sánh first-attempt failure rate qua nhiều executions |
| P90 tăng do một test tạo dữ liệu lớn | Thu nhỏ fixture hoặc chia dữ liệu theo mục tiêu test | So sánh P50/P90 và giữ assertion quan trọng |
| Mutation score thấp ở logic phân quyền | Bổ sung test cho viewer, editor và tenant khác | Chạy mutation set đại diện và review mutant sống sót |
| Quarantine age tăng | Giao owner, đặt expiry và khôi phục lịch chạy | Kiểm tra execution coverage và số mục quá hạn |
| Evidence completeness giảm | Sửa bước capture/upload trước teardown | Kiểm tra report của các failure tiếp theo |

Không đặt mục tiêu “giảm số test” hoặc “đạt 100% coverage” nếu không gắn với rủi ro và hiệu quả. Mục tiêu bảo trì là tăng giá trị bằng chứng trên mỗi đơn vị chi phí, không phải tối ưu một con số riêng lẻ.

## 14. Những sai lầm thường gặp khi đánh giá sức khỏe suite

| Sai lầm | Hậu quả | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| Chỉ nhìn tỷ lệ pass cuối | Retry che mất flaky test | Báo first-attempt, retry và final result |
| Dùng số lượng test làm đại diện chất lượng | Test trùng lặp có thể tăng mà coverage rủi ro không tăng | Đánh giá mục tiêu, assertion và defect detection |
| Dùng line coverage làm mục tiêu duy nhất | Mã được chạy nhưng không được kiểm tra đúng | Kết hợp risk coverage, mutation và review oracle |
| So sánh thời lượng không cùng runner | Kết luận sai về regression hiệu năng | Chuẩn hóa hoặc phân đoạn runner |
| Bỏ test quarantine khỏi dashboard | Mất dấu nợ kiểm thử | Theo dõi tuổi, owner, execution coverage và expiry |
| Gộp infra failure với test failure | Quy nhầm nguyên nhân cho sản phẩm hoặc test | Phân loại riêng theo bằng chứng |
| Xóa test chậm mà không review | Tạo khoảng trống kiểm thử | Đánh giá rủi ro và thay thế có kiểm chứng |
| Đặt một điểm sức khỏe tổng hợp | Rủi ro nghiêm trọng bị che bởi metric tốt khác | Giữ scorecard theo từng chiều và metric gốc |

## 15. Tiêu chí hoàn thành

Việc theo dõi sức khỏe test suite có thể xem là vận hành được khi:

- Có inventory test với ID, mục tiêu, tầng kiểm thử và owner.
- Reliability được đo bằng first-attempt failure, retry, final result và quarantine.
- Thời lượng được phân tích theo test, P50/P90, queue, setup và shard.
- Coverage được đánh giá theo requirement/risk và chất lượng assertion, không chỉ line coverage.
- Chi phí bảo trì, test trùng lặp, test lỗi thời và nợ quarantine được theo dõi.
- Metadata môi trường, runner, dependency, dữ liệu và bằng chứng đủ để phân đoạn.
- Xu hướng được so sánh với baseline có cùng định nghĩa và điều kiện tương đương.
- Mỗi tín hiệu quan trọng có điều tra, owner, hành động và tiêu chí xác minh sau sửa.

Hãy chọn một nhóm test quan trọng và xem xu hướng của nó qua nhiều release: tỷ lệ fail lần đầu, retry, P90 duration, coverage theo rủi ro, defect lọt qua và thời gian triage. Đối chiếu các thay đổi với runner, dữ liệu, dependency và sản phẩm. Nếu suite chạy xanh nhưng các chỉ số cho thấy độ ổn định, khả năng phát hiện hoặc khả năng điều tra đang giảm, hãy tạo backlog bảo trì trước khi sự suy giảm trở thành vấn đề release. Một test suite khỏe mạnh không chỉ chạy được; nó phải tiếp tục cung cấp bằng chứng đáng tin cậy với chi phí có thể kiểm soát.
