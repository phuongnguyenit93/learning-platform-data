# Đối chiếu coverage với khả năng phát hiện lỗi thực tế

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, coverage cho biết phạm vi nào đã được kiểm tra hoặc thực thi, còn khả năng phát hiện lỗi cho biết bộ kiểm thử có nhận ra những hành vi sai có ý nghĩa hay không. Hai khái niệm liên quan nhưng không đồng nghĩa. Một test suite có thể đạt line coverage rất cao mà vẫn bỏ sót lỗi nghiệp vụ vì assertion quá yếu; ngược lại, một tập test nhỏ có thể phát hiện hiệu quả các lỗi quan trọng nếu tập trung đúng rủi ro và kiểm tra đúng kết quả.

Vì vậy, đánh giá chất lượng kiểm thử cần đặt coverage cạnh dữ liệu defect đã xác nhận, lỗi lọt qua các giai đoạn, defect replay, mutation testing và kết quả theo mức độ nghiêm trọng. Mục tiêu không phải tạo một điểm số duy nhất, mà xác định phần nào đã được bao phủ, phần nào thực sự phát hiện lỗi, loại lỗi nào vẫn lọt qua và nên cải thiện test ở đâu.

## 1. Coverage trả lời câu hỏi gì?

Coverage là một nhóm chỉ số, không phải một con số duy nhất. Mỗi loại coverage mô tả một chiều khác nhau của phạm vi kiểm thử.

| Loại coverage | Câu hỏi được trả lời | Điều không thể tự chứng minh |
|---|---|---|
| Line coverage | Bao nhiêu dòng mã thực thi được chạy? | Dòng đó có được kiểm tra kết quả đúng/sai không? |
| Branch coverage | Bao nhiêu nhánh điều khiển đã được đi qua? | Các điều kiện kết hợp có được kiểm tra đủ không? |
| Condition/decision coverage | Các điều kiện logic có nhận cả giá trị true và false theo tiêu chí đo không? | Mọi tổ hợp đầu vào và mọi lỗi nghiệp vụ đã được kiểm tra chưa? |
| Requirement coverage | Bao nhiêu yêu cầu trong phạm vi có test case liên kết hợp lệ? | Test đã chạy và pass trên build cần phát hành chưa? |
| Risk coverage | Bao nhiêu rủi ro quan trọng có biện pháp kiểm tra? | Test có đủ nhạy để phát hiện biến thể lỗi thực tế không? |
| API/contract coverage | Bao nhiêu endpoint, operation hoặc contract có kiểm thử? | Các giá trị, lỗi, quyền và tương tác consumer có được xác minh đầy đủ không? |
| Environment coverage | Bao nhiêu tổ hợp môi trường bắt buộc đã được kiểm tra? | Mọi khác biệt nền tảng hoặc cấu hình có thể gây lỗi đã được khám phá chưa? |

Coverage cần có mẫu số và phạm vi rõ ràng. Ví dụ, 90% branch coverage của module Payments không có cùng ý nghĩa với 90% requirement coverage của toàn sản phẩm. Không gộp hai tỷ lệ này thành một con số nếu không có mô hình và trọng số được định nghĩa trước.

## 2. Khả năng phát hiện lỗi trả lời câu hỏi gì?

Khả năng phát hiện lỗi (defect detection effectiveness) thể hiện mức độ test nhận ra hành vi sai trong phạm vi có thể quan sát và đánh giá. Một test chỉ phát hiện được lỗi khi:

1. Điều kiện gây lỗi được đưa vào lần chạy.
2. Test đi qua đường thực thi hoặc tương tác có chứa lỗi.
3. Test quan sát được kết quả bị ảnh hưởng.
4. Oracle/assertion phân biệt được kết quả đúng và sai.
5. Failure được ghi nhận, phân loại và truy vết đủ rõ để điều tra.

Thiếu bất kỳ mắt xích nào, lỗi có thể lọt qua dù coverage vẫn tăng. Ví dụ, test chạy qua nhánh hoàn tiền nhưng chỉ xác nhận HTTP status là `200`; nếu hệ thống tạo hai giao dịch hoàn tiền, test có thể vẫn pass vì không kiểm tra side effect trong database.

Khả năng phát hiện nên được đánh giá bằng nhiều nguồn dữ liệu:

- Defect thực tế được test phát hiện trước khi phát hành.
- Defect đã lọt qua test và được phát hiện ở giai đoạn sau.
- Test hồi quy có tái hiện được defect lịch sử hay không.
- Mutation có ý nghĩa có bị test phát hiện hay không.
- Fault injection có làm lộ lỗi xử lý dependency hoặc phục hồi hay không.
- Tỷ lệ false alarm, retry và thời gian từ lúc lỗi xuất hiện đến khi được phát hiện.

Không nguồn nào đại diện đầy đủ cho tất cả lỗi có thể xảy ra. Dữ liệu defect thực tế phản ánh vấn đề từng gặp; mutation và fault injection mở rộng tập tình huống có kiểm soát; coverage cho biết phạm vi thực thi hoặc mapping.

## 3. Vì sao coverage cao vẫn có thể bỏ sót lỗi?

Một số tình huống thường gặp:

- **Assertion yếu:** test thực thi code nhưng chỉ kiểm tra response tồn tại, không kiểm tra giá trị nghiệp vụ.
- **Thiếu trường hợp biên:** test có dữ liệu bình thường nhưng không kiểm tra giá trị 0, null, giới hạn, tràn số hoặc trạng thái chuyển tiếp.
- **Thiếu kiểm tra side effect:** response đúng nhưng dữ liệu, event, audit hoặc giao dịch được ghi sai.
- **Mock không phản ánh contract:** test thay dependency thật bằng mock quá rộng nên không phát hiện sai lệch tích hợp.
- **Thiếu kiểm tra negative path:** chỉ xác minh hành vi được phép, không kiểm tra hành vi bị cấm như truy cập trái quyền.
- **Dữ liệu không đại diện:** fixture không chứa trạng thái, kích thước hoặc cấu trúc từng gây lỗi.
- **Môi trường không phù hợp:** test chỉ chạy trên một runtime hoặc cấu hình trong khi lỗi chỉ xuất hiện ở môi trường khác.
- **Concurrency bị bỏ qua:** test chạy tuần tự nên không phát hiện race condition hoặc tranh chấp tài nguyên.
- **Test bị quarantine/skip:** code có thể vẫn được tính coverage từ các lần chạy khác, nhưng một kiểm tra quan trọng không còn nằm trong gate hiện tại.
- **Kết quả bị che bởi retry:** lần đầu fail nhưng retry pass; báo cáo chỉ hiển thị kết quả cuối làm suite trông ổn định hơn.

Coverage là tín hiệu về phạm vi, không phải bằng chứng về chất lượng oracle. Khi coverage tăng nhưng defect vẫn lọt qua, cần tìm mắt xích thiếu trong chuỗi phát hiện thay vì chỉ bổ sung test để tăng tỷ lệ.

## 4. Xây dựng tập defect để đối chiếu

Muốn đánh giá khả năng phát hiện, cần một tập defect có định nghĩa nhất quán. Không thể chỉ lấy mọi ticket được tạo trong một khoảng thời gian vì ticket có thể trùng, không phải defect, hoặc không thuộc phạm vi test đang đánh giá.

Mỗi defect nên có các trường:

| Trường | Ý nghĩa |
|---|---|
| `defect_id` | Định danh duy nhất |
| `module/component` | Thành phần bị ảnh hưởng |
| `defect_type` | Logic, dữ liệu, contract, bảo mật, hiệu năng, concurrency, môi trường... |
| `severity` | Mức độ tác động theo taxonomy của tổ chức |
| `introduced_in` | Phiên bản/commit đầu tiên được xác định có defect nếu biết |
| `detected_in_phase` | Unit, integration, system, UAT, staging hoặc production |
| `detected_by` | Test ID, monitoring, người dùng hoặc cơ chế khác |
| `escape_status` | Có lọt qua gate trước đó hay không |
| `reproduction` | Điều kiện, dữ liệu, seed, môi trường và bước tái hiện |
| `regression_test` | Test hồi quy được liên kết để ngăn tái diễn |
| `root_cause_status` | Đã xác minh, giả thuyết hoặc chưa xác định |

Nên phân biệt defect được xác nhận với incident, support ticket, duplicate, change request và false alarm. Khi một ticket chứa nhiều lỗi độc lập, tách hoặc liên kết chúng theo quy tắc quản lý defect để mẫu số không bị sai.

## 5. Chọn cohort và cửa sổ quan sát phù hợp

Một cohort là tập defect hoặc lần phát hành được so sánh theo cùng quy tắc. Ví dụ, đánh giá khả năng phát hiện của test suite Payments trong sáu release gần nhất, với defect thuộc module Payments và được xác nhận trong vòng 30 ngày sau mỗi release.

Khi xây dựng cohort, cần chốt:

- Module hoặc sản phẩm nằm trong phạm vi.
- Khoảng thời gian hoặc tập release được chọn.
- Phiên bản/build được test.
- Severity được tính, ví dụ tất cả defect hoặc chỉ defect High/Critical.
- Cách xử lý duplicate và defect mở lại.
- Thời gian quan sát sau phát hành để phát hiện escaped defect.
- Các nguồn phát hiện được tính: automated test, manual test, monitoring, khách hàng hay audit.

Không so sánh release mới vừa triển khai với release cũ đã có nhiều tháng để defect bộc lộ. Release mới có thể chưa đủ thời gian quan sát. Có thể dùng cửa sổ cố định, chẳng hạn 30 ngày sau phát hành, hoặc báo rõ tuổi quan sát và chuẩn hóa theo phương pháp của tổ chức.

## 6. Liên kết defect với coverage và test

Để biết coverage nào có ý nghĩa, nối defect với đường đi và test liên quan. Một bản đồ hữu ích có thể gồm:

1. Defect ảnh hưởng requirement, API, component, dữ liệu hoặc luồng nghiệp vụ nào?
2. Code path/branch nào bị ảnh hưởng?
3. Test case nào được thiết kế để kiểm tra hành vi đó?
4. Test nào đã chạy trên build trước khi defect được phát hiện?
5. Test có pass, fail, skip, blocked hay không được chọn?
6. Nếu test pass, assertion nào đã quan sát kết quả sai hoặc vì sao không quan sát được?
7. Sau khi sửa, regression test nào được thêm hoặc cập nhật?

Không nên gán một defect cho test chỉ vì test nằm cùng thư mục hoặc cùng module. Quan hệ cần dựa trên hành vi, dependency, requirement và bằng chứng. Một defect có thể liên quan nhiều test; một test có thể phát hiện nhiều loại defect.

## 7. Các chỉ số đối chiếu quan trọng

### 7.1. Requirement traceability coverage

Đo tỷ lệ requirement trong baseline có ít nhất một mapping hợp lệ tới test case:

\[
\text{Traceability coverage} =
\frac{\text{Requirement có mapping test hợp lệ}}{\text{Requirement áp dụng trong baseline}} \times 100\%
\]

Chỉ số này cho biết yêu cầu đã được liên kết với test hay chưa. Nó không chứng minh test đã chạy hoặc có thể phát hiện defect.

### 7.2. Execution coverage

Đo tỷ lệ test execution slot bắt buộc đã có kết quả hợp lệ theo kế hoạch:

\[
\text{Execution coverage} =
\frac{\text{Execution slot bắt buộc có kết quả hợp lệ}}{\text{Execution slot bắt buộc theo test plan}} \times 100\%
\]

Test bị skip, not run hoặc infra error không nên tự động tính là đã hoàn tất. Nếu test chỉ áp dụng cho một số môi trường, mẫu số phải phản ánh phạm vi áp dụng.

### 7.3. Defect Detection Effectiveness theo giai đoạn

Một cách đo hiệu quả phát hiện theo giai đoạn (có nơi gọi là phase containment effectiveness) là:

\[
\text{DDE}_{phase} =
\frac{D_{phase}}{D_{phase} + D_{later}} \times 100\%
\]

Trong đó:

- `D_phase`: số defect thuộc cohort được phát hiện ở giai đoạn đang đánh giá.
- `D_later`: số defect cùng cohort chỉ được phát hiện ở các giai đoạn sau.

Ví dụ, trong cohort 40 defect được xác nhận, 28 được phát hiện trước release trong giai đoạn test và 12 chỉ được phát hiện sau release. DDE của giai đoạn test là `28 / (28 + 12) = 70%`.

Chỉ số này đánh giá khả năng giữ defect ở lại giai đoạn sớm hơn, nhưng không phải xác suất test suite phát hiện mọi defect. Cần định nghĩa rõ giai đoạn, cohort, cửa sổ quan sát và cách xử lý defect phát hiện bởi nhiều kênh.

### 7.4. Escaped defect rate

\[
\text{Escaped defect rate} =
\frac{D_{escaped}}{D_{confirmed}} \times 100\%
\]

`D_escaped` là số defect đã lọt qua quality gate được đánh giá và chỉ được phát hiện ở giai đoạn sau; `D_confirmed` là tổng defect đã xác nhận trong cùng cohort và cửa sổ quan sát. Cần báo số lượng tuyệt đối cùng tỷ lệ, phân tách theo severity và module. Không tính incident không liên quan hoặc ticket chưa được xác nhận vào mẫu số.

### 7.5. Historical defect replay rate

\[
\text{Replay detection rate} =
\frac{\text{Defect đại diện được test phát hiện lại}}{\text{Defect đại diện có thể tái hiện và được chọn}} \times 100\%
\]

Chỉ số này đo tập regression đại diện đã chọn. Nó không đại diện cho tất cả defect thực tế; chất lượng lựa chọn defect, khả năng tái dựng môi trường và điều kiện dữ liệu ảnh hưởng trực tiếp đến kết quả.

### 7.6. Mutation score

\[
\text{Mutation score} =
\frac{\text{Mutant hợp lệ bị test phát hiện}}{\text{Mutant hợp lệ được đánh giá}} \times 100\%
\]

Mutant invalid, equivalent đã được review và lần chạy inconclusive cần được phân loại riêng. Mutation score phản ánh khả năng phát hiện một tập biến thể nhân tạo theo operator đã chọn; không được diễn giải như tỷ lệ phát hiện defect thật.

### 7.7. First-pass và retry-pass rate

Theo dõi tỷ lệ pass lần đầu và số test chỉ pass sau retry. Retry-pass có thể là dấu hiệu flaky behavior hoặc dependency không ổn định; không nên gộp nó vào pass sạch. Ghi rõ mẫu số là execution slot hay attempts để tránh đếm retry thành test mới.

### 7.8. Time to detect

Đo thời gian từ lúc defect được đưa vào hoặc từ lần build đầu tiên chứa defect đến lúc được phát hiện. Chỉ số này cần mốc `introduced_at` đáng tin cậy; nếu không biết chính xác, ghi khoảng ước lượng hoặc dùng thời điểm phát hành làm mốc thay thế có nêu rõ.

## 8. Ví dụ: coverage cao nhưng lỗi vẫn lọt qua

Giả sử module Orders có kết quả như sau trong một release:

| Chỉ số | Kết quả |
|---|---:|
| Line coverage | 94% |
| Branch coverage | 88% |
| Requirement traceability coverage | 96% |
| Execution coverage của test bắt buộc | 100% |
| Defect được phát hiện trước release | 18 |
| Defect cùng cohort chỉ phát hiện sau release | 7 |
| Defect High/Critical lọt qua | 2 |
| Mutation score ở module thanh toán đơn hàng | 52% |

Các số liệu này cho thấy phạm vi thực thi và mapping tương đối cao, nhưng có bảy defect lọt qua; hai defect có mức độ nghiêm trọng cao. Mutation score thấp ở vùng quan trọng gợi ý test có thể thiếu assertion hoặc trường hợp biên. Không thể kết luận mutation score thấp là nguyên nhân trực tiếp của bảy defect; cần truy vết từng defect để xác định test đã chạy và vì sao không phát hiện.

Một defect ví dụ: hệ thống nhận hai webhook đồng thời và tạo hai lần cập nhật trạng thái. Coverage vẫn cao vì cả hai nhánh xử lý webhook đã được thực thi trong test tuần tự. Test chưa mô phỏng concurrency và không kiểm tra tính duy nhất của side effect. Hướng cải thiện là thêm test đồng thời có đồng bộ hóa xác định, xác minh số giao dịch trong database và phát lại defect trên phiên bản có lỗi.

## 9. Ví dụ: coverage thấp nhưng phát hiện lỗi quan trọng

Một thư viện tính phí có 55% line coverage. Tuy nhiên, test hiện có tập trung vào quy tắc tính tiền, kiểm tra biên tiền tệ, miễn giảm, làm tròn và các trường hợp refund đã từng gây defect. Trong cohort gần nhất, các defect nghiêm trọng thuộc logic tính phí đều được phát hiện trước release.

Điều này không có nghĩa 55% coverage là đủ. Có thể còn code chưa được kiểm tra ở nhánh lỗi, validation hoặc logging. Nhưng ví dụ cho thấy coverage thấp không tự động đồng nghĩa khả năng phát hiện thấp; cần xem phần chưa được bao phủ có chứa rủi ro quan trọng hay không và dữ liệu defect thực tế nói gì.

Không dùng ví dụ này để biện minh cho việc bỏ qua coverage. Hãy dùng defect mapping và risk analysis để quyết định phần nào cần bổ sung test trước.

## 10. So sánh coverage và defect detection theo module

Một bảng theo module giúp phát hiện khu vực có coverage cao nhưng hiệu quả phát hiện thấp:

| Module | Branch coverage | Requirement coverage | Defect được phát hiện trước release | Escaped defects | Mutation score | Nhận định ban đầu |
|---|---:|---:|---:|---:|---:|---|
| Accounts | 91% | 98% | 14 | 1 | 82% | Tín hiệu tương đối tốt; xem lại defect đã lọt |
| Orders | 88% | 95% | 18 | 7 | 52% | Cần điều tra assertion, concurrency và side effect |
| Payments | 93% | 99% | 22 | 2 | 79% | Coverage và mutation khá; ưu tiên defect nghiêm trọng còn lọt |
| Reporting | 76% | 84% | 5 | 4 | 48% | Có thể thiếu mapping, dữ liệu biên và kiểm tra kết quả tổng hợp |

Đây là dữ liệu giả định để minh họa cách đọc, không phải benchmark phổ quát. Không xếp hạng module chỉ bằng cách cộng hoặc lấy trung bình các cột. Cần xem số lượng defect, severity, độ tuổi cohort, quy mô module, mức thay đổi và loại rủi ro.

## 11. Heatmap đối chiếu coverage với lỗi thực tế

Có thể phân nhóm module theo coverage và defect detection để định hướng điều tra:

| Coverage | Defect detection | Cách diễn giải | Hành động gợi ý |
|---|---|---|---|
| Cao | Cao | Phạm vi kiểm tra rộng và có bằng chứng phát hiện tốt trong cohort | Duy trì, kiểm tra lỗi nghiêm trọng lọt qua và độ ổn định |
| Cao | Thấp | Code/test được thực thi nhưng oracle hoặc dữ liệu có thể yếu | Review assertion, side effect, test data, contract và mutation survivors |
| Thấp | Cao | Test tập trung có thể đang phát hiện tốt các lỗi quan trọng đã biết | Giữ test giá trị cao; phân tích vùng chưa coverage theo rủi ro |
| Thấp | Thấp | Có thể vừa thiếu phạm vi vừa thiếu khả năng phát hiện | Ưu tiên mapping rủi ro, bổ sung test và cải thiện dữ liệu/automation |

“Cao” và “thấp” cần được xác định theo baseline của sản phẩm, yêu cầu kiểm soát và xu hướng lịch sử, không dùng một ngưỡng chung cho mọi module. Heatmap là công cụ sàng lọc; kết luận cần quay lại defect cụ thể và bằng chứng của lần chạy.

## 12. Phân tích defect lọt qua theo nguyên nhân

Khi defect được phát hiện sau release hoặc ở giai đoạn muộn hơn, không chỉ ghi nhận số lượng. Hãy phân loại vì sao test không phát hiện:

| Nguyên nhân lọt qua | Dấu hiệu | Cải thiện có thể áp dụng |
|---|---|---|
| Requirement chưa được chuyển thành test | Không có mapping hoặc criterion bị bỏ sót | Làm rõ requirement và thêm test ở tầng phù hợp |
| Test không chạy trên build phát hành | Kết quả thuộc build/commit khác | Gắn run với artifact digest và kiểm tra đúng release baseline |
| Code path chưa được thực thi | Coverage thiếu ở vùng defect | Bổ sung đầu vào/điều kiện để đi qua nhánh |
| Assertion không phân biệt đúng/sai | Test pass cả khi behavior sai | Viết oracle kiểm tra kết quả và side effect |
| Dữ liệu không đại diện | Không có trạng thái hoặc giá trị gây lỗi | Thêm fixture, boundary value hoặc dữ liệu tổng hợp đại diện |
| Thiếu môi trường | Lỗi chỉ xảy ra trên OS/runtime/browser khác | Bổ sung execution matrix hoặc test tương thích |
| Thiếu concurrency/fault scenario | Test tuần tự hoặc dependency luôn khỏe | Thêm test đồng thời, fault injection hoặc resilience test |
| Test bị skip/quarantine | Không có gate thực thi tương ứng | Khôi phục test hoặc áp dụng mitigation có phê duyệt |
| Kết quả bị retry che | Lần đầu fail nhưng báo cáo chỉ giữ pass cuối | Giữ attempt history và theo dõi retry-pass |
| Defect nằm ngoài phạm vi kiểm thử | Lỗi thuộc thành phần/luồng chưa nằm trong cohort | Cập nhật risk model và phạm vi đánh giá |

Một defect có thể có nhiều nguyên nhân góp phần. Ghi nguyên nhân đã xác minh tách khỏi giả thuyết; không quy mọi escaped defect thành “thiếu coverage”.

## 13. Dùng defect replay để kiểm tra năng lực phát hiện

Defect replay dùng một lỗi đã biết để xác minh test suite có thể phát hiện lại lỗi đó. Đây là cầu nối giữa lịch sử defect và bộ test hiện tại.

Quy trình:

1. Chọn defect đã xác nhận, có mức độ và điều kiện tái hiện rõ.
2. Xác định commit/build có defect và build đã sửa.
3. Khôi phục dữ liệu, cấu hình, dependency và môi trường phù hợp.
4. Chạy regression test trên build có defect; kỳ vọng test fail vì hành vi liên quan.
5. Chạy cùng test trên build đã sửa; kỳ vọng pass.
6. Lưu report, log, seed, artifact và mapping tới requirement.
7. Nếu test không phát hiện, phân tích thiếu coverage, oracle, data hoặc môi trường.

Nếu không thể dựng lại phiên bản cũ an toàn, tạo harness hoặc fixture mô phỏng điều kiện defect. Ghi rõ phần nào được mô phỏng và phần nào không được kiểm chứng. Không sửa test để phù hợp với bản lỗi.

Tập replay nên có đại diện theo module, severity, loại defect và tầng test. Nếu chỉ chọn những defect dễ tái hiện hoặc đã có test tốt, replay rate sẽ thiên lệch tích cực.

## 14. Dùng mutation testing đúng cách

Mutation testing tạo các biến thể nhỏ có chủ đích như đổi toán tử so sánh, thay điều kiện, bỏ lời gọi hoặc thay giá trị trả về. Nếu test vẫn pass, mutant sống sót có thể chỉ ra test thiếu khả năng phân biệt.

Khi đối chiếu với defect thực tế:

- Chọn operator có liên quan đến loại lỗi từng gặp.
- Ưu tiên vùng code thay đổi, điều kiện biên và logic có rủi ro cao.
- Giữ danh sách mutant killed, survived, no coverage, invalid, equivalent và inconclusive.
- Không tính build failure hoặc lỗi hạ tầng là mutant bị phát hiện.
- Review mutant tương đương trước khi loại khỏi mẫu số.
- Với mutant sống sót, xác định requirement/invariant bị vi phạm rồi thêm test có oracle phù hợp.

Mutation score là proxy cho độ nhạy của test đối với tập biến thể được tạo. Một mutant killed không nhất thiết đại diện cho defect thật; một mutant survived không phải lúc nào cũng là lỗi nghiêm trọng. Cần đối chiếu mutant với lịch sử defect và rủi ro sản phẩm.

## 15. Đánh giá theo severity và loại defect

Đếm mọi defect như nhau có thể làm sai lệch ưu tiên. Một lỗi giao diện ít ảnh hưởng không tương đương lỗi mất dữ liệu hoặc bỏ qua kiểm soát quyền.

Nên phân tích ít nhất theo:

- Severity/impact: Critical, High, Medium, Low theo quy ước tổ chức.
- Defect class: logic, data integrity, security, contract, performance, concurrency, compatibility, resilience.
- Discovery phase: unit, integration, system, UAT, staging, production.
- Module/component và luồng nghiệp vụ.
- Environment, release, build và loại thay đổi.
- Test layer đã phát hiện hoặc đáng lẽ có thể phát hiện.

Có thể báo tỷ lệ escaped defect theo severity riêng. Nếu dùng điểm trọng số để tổng hợp, công bố trọng số và luôn giữ số lượng tuyệt đối. Điểm tổng hợp không được che khuất một defect Critical bị lọt qua.

## 16. Tránh kết luận nhân quả từ tương quan

Một module có coverage tăng đồng thời escaped defect giảm không chứng minh coverage tăng đã trực tiếp gây ra mức giảm đó. Có thể module ít thay đổi hơn, ít người dùng hơn, defect ít xuất hiện hơn hoặc quy trình review khác đi.

Khi đánh giá hiệu quả của một thay đổi test suite:

1. Xác định baseline và khoảng thời gian trước/sau.
2. So sánh các cohort có quy mô và độ tuổi tương đương.
3. Xem thay đổi sản phẩm, tần suất release, lưu lượng và quy trình phát hiện.
4. Tách severity, loại defect và module.
5. Kiểm tra test mới có phát hiện một lỗi được tái hiện hoặc biến thể có chủ đích không.
6. Ghi các yếu tố gây nhiễu và giới hạn dữ liệu.

Nếu có thể, dùng nhóm module hoặc luồng tương đồng làm đối chiếu, nhưng cần đảm bảo chúng có mức rủi ro và thay đổi gần tương đương. Không tuyên bố quan hệ nhân quả chỉ từ một biểu đồ trước/sau.

## 17. Các thiên lệch thường gặp trong dữ liệu defect

Đánh giá detection có thể sai nếu dữ liệu đầu vào thiên lệch:

- **Reporting bias:** người dùng chỉ báo một phần lỗi; lỗi ít thấy hoặc khó báo cáo có thể không xuất hiện trong dữ liệu.
- **Detection bias:** hệ thống monitoring mới làm tăng số defect được ghi nhận dù chất lượng sản phẩm không giảm.
- **Age bias:** release cũ có thời gian phát hiện defect dài hơn release mới.
- **Selection bias:** tập defect replay chỉ gồm lỗi đã có test.
- **Severity bias:** ticket severity được phân loại không nhất quán giữa các nhóm.
- **Duplicate bias:** cùng một root cause tạo nhiều ticket hoặc một ticket gộp nhiều defect.
- **Scope bias:** so sánh module có quy mô, mức thay đổi và lượng sử dụng rất khác nhau.
- **Survivorship bias:** chỉ xem test đang tồn tại, bỏ qua test từng bị xóa/quarantine và các khoảng trống do quyết định trước đây.

Giảm thiên lệch bằng cách chuẩn hóa taxonomy, lưu cohort và cửa sổ quan sát, review duplicate, giữ lịch sử test bị retire và ghi rõ nguồn phát hiện defect.

## 18. Quy trình đối chiếu coverage với defect thực tế

Một vòng đánh giá có thể thực hiện như sau:

1. **Chốt phạm vi:** module, release/build, loại coverage, severity và thời gian quan sát.
2. **Thu thập coverage:** line/branch, requirement, risk, environment và execution coverage với mẫu số rõ ràng.
3. **Chuẩn hóa defect:** loại duplicate, xác nhận defect, phân loại severity/type và discovery phase.
4. **Nối dữ liệu:** liên kết defect với requirement, component, test case, run và build.
5. **Tính detection metrics:** phase DDE, escaped rate, replay rate, mutation score và retry-pass.
6. **Phân tầng kết quả:** module, severity, defect type, môi trường và test layer.
7. **Điều tra khoảng lệch:** coverage cao nhưng detection thấp, hoặc coverage thấp nhưng defect được phát hiện tốt.
8. **Chọn hành động:** bổ sung assertion, test biên, contract, concurrency, môi trường hoặc cải thiện test selection.
9. **Xác minh:** chạy defect replay, targeted mutation và regression sau thay đổi.
10. **Theo dõi:** so sánh cohort kế tiếp và cập nhật risk/test map.

```mermaid
flowchart TD
    A[Chốt release, module và cohort] --> B[Thu thập các loại coverage]
    A --> C[Chuẩn hóa defect đã xác nhận]
    B --> D[Liên kết coverage với requirement/test]
    C --> E[Liên kết defect với component/test/run]
    D --> F[Đối chiếu detection metrics]
    E --> F
    F --> G{Có khoảng lệch hoặc escaped defect?}
    G -->|Có| H[Phân tích nguyên nhân và rủi ro]
    H --> I[Bổ sung test/oracle/fixture/environment]
    I --> J[Defect replay và mutation/fault test]
    J --> K[Regression và quality gate]
    G -->|Không| L[Theo dõi cohort tiếp theo]
    K --> L
```

## 19. Dashboard nên hiển thị những gì?

Một dashboard hữu ích nên cho phép chuyển từ chỉ số tổng quan đến bằng chứng cụ thể.

**Tổng quan release:**

- Release/build/commit và cửa sổ quan sát.
- Line/branch coverage và requirement/risk coverage.
- Execution coverage của test bắt buộc.
- Defect phát hiện trước release và escaped defect.
- Defect High/Critical lọt qua.
- DDE theo giai đoạn, mutation score và replay rate.
- Retry-pass, flaky và test quarantine.

**Drill-down theo module:**

- Coverage theo loại và xu hướng.
- Defect theo severity/type/discovery phase.
- Test case liên quan và trạng thái thực thi.
- Mutant sống sót và test không có coverage.
- Defect chưa có regression test.

**Drill-down theo defect:**

- Requirement và acceptance criterion bị ảnh hưởng.
- Build/commit đưa defect vào và build phát hiện.
- Test đã chạy trước khi defect lọt qua.
- Log, trace, dữ liệu, môi trường và bằng chứng.
- Test hồi quy được thêm và kết quả replay.

Mỗi tỷ lệ cần hiển thị tử số, mẫu số, thời gian quan sát và phạm vi. Không chỉ dùng màu xanh/đỏ hoặc một điểm tổng hợp mà không cho phép truy vết.

## 20. Ví dụ báo cáo đối chiếu

```text
Module: Orders
Release cohort: 3 releases, each observed for 30 days
Build scope: production release artifacts and pre-release CI runs

Coverage
- Line coverage: 92%
- Branch coverage: 86%
- Requirement traceability: 97% (65/67)
- Required execution coverage: 100% (120/120 slots)

Defect outcomes
- Confirmed defects: 25
- Detected before release: 18
- Escaped after release: 7
- High/Critical escaped: 2
- Phase DDE: 72% (18 / 25)

Effectiveness signals
- Historical defect replay: 14/16 detected (87.5%)
- Targeted mutation score: 61% (scope: order state transitions)
- Retry-pass slots: 3
- Quarantined critical tests: 0

Actions
- Add concurrent webhook regression for duplicate state update
- Strengthen assertion on persisted order state and emitted event
- Add test for partial cancellation and delayed payment callback
- Review the two escaped High/Critical defects in the next release cohort
```

Đây là báo cáo giả định. Các số liệu phải được tính từ cùng một cohort và có liên kết tới nguồn dữ liệu. Phase DDE trong ví dụ dùng 18 defect phát hiện trước release và 7 defect chỉ phát hiện sau release; nếu có defect phát hiện qua nhiều kênh hoặc nhiều giai đoạn, cần quy tắc gán giai đoạn duy nhất để không đếm trùng.

## 21. Chuyển kết quả đánh giá thành cải tiến test suite

Sau khi tìm được khoảng lệch, chọn hành động theo nguyên nhân:

| Phát hiện | Hành động ưu tiên | Bằng chứng xác minh sau cải tiến |
|---|---|---|
| Branch có coverage nhưng assertion yếu | Kiểm tra expected value và side effect | Mutant sai bị killed; test gốc pass |
| Requirement chưa có test | Bổ sung test case và mapping | Requirement có test hợp lệ và execution trong baseline |
| Defect chỉ xảy ra trên môi trường khác | Bổ sung environment matrix | Test chạy trên môi trường từng phát hiện defect |
| Defect concurrency lọt qua | Thêm test đồng thời có đồng bộ hóa xác định | Replay defect và test lặp trong cấu hình concurrency |
| Mock che contract sai | Thêm contract/integration test ở ranh giới | Consumer/producer contract được xác minh |
| Defect dữ liệu không được phát hiện | Bổ sung fixture lịch sử, migration và invariant | Dữ liệu trước/sau và rollback được kiểm tra |
| Retry che lỗi | Giữ attempt history, sửa nguyên nhân flaky | First-pass rate và retry-pass được theo dõi |
| Test quarantine kéo dài | Gắn owner, deadline, mitigation và exit criteria | Test được khôi phục hoặc rủi ro được phê duyệt rõ |

Không thêm test chỉ để tăng coverage hoặc mutation score. Mỗi test mới cần gắn với requirement, risk hoặc defect có ý nghĩa; có expected result rõ; và tạo tín hiệu đáng tin cậy trong môi trường dự kiến.

## 22. Những sai lầm khi đánh giá coverage và detection

- Coi line coverage cao là bằng chứng chất lượng kiểm thử cao.
- Gộp requirement coverage, branch coverage và environment coverage thành một tỷ lệ.
- Tính test có mapping là test đã chạy.
- Tính retry-pass như pass lần đầu.
- Không phân biệt defect được xác nhận với ticket hoặc incident chưa phân loại.
- So sánh cohort có thời gian quan sát khác nhau.
- Đếm duplicate hoặc nhiều ticket của cùng root cause thành nhiều defect độc lập.
- Dùng mutation score như xác suất phát hiện lỗi thật.
- Bỏ qua severity và cho rằng mọi defect có trọng số ngang nhau.
- Kết luận coverage tăng gây ra escaped defect giảm chỉ từ tương quan.
- Chỉ chọn defect replay mà test hiện tại đã biết cách phát hiện.
- Không giữ liên kết từ defect tới build, test, run và bằng chứng.

## 23. Checklist đối chiếu coverage với khả năng phát hiện lỗi

- [ ] Đã định nghĩa rõ từng loại coverage, mẫu số và phạm vi.
- [ ] Đã xác định cohort, release/build và cửa sổ quan sát defect.
- [ ] Defect được xác nhận, loại duplicate và phân loại severity/type.
- [ ] Defect được liên kết với requirement, component, test case và execution liên quan.
- [ ] Đã phân biệt defect phát hiện trước release với defect lọt qua gate.
- [ ] DDE, escaped rate và replay rate có định nghĩa cùng mẫu số rõ ràng.
- [ ] Mutation score tách mutant invalid, equivalent và inconclusive.
- [ ] Retry-pass, skip, quarantine và infra error được báo riêng.
- [ ] Kết quả được phân tích theo module, severity, defect type và môi trường.
- [ ] Đã điều tra module có coverage cao nhưng detection thấp.
- [ ] Đã xem xét vùng coverage thấp theo mức rủi ro và defect history.
- [ ] Không suy ra quan hệ nhân quả chỉ từ xu hướng hoặc tương quan.
- [ ] Hành động cải tiến gắn với nguyên nhân cụ thể và có test xác minh.
- [ ] Report giữ số tuyệt đối, tỷ lệ, cohort, thời gian và liên kết bằng chứng.
- [ ] Kết quả được so sánh lại trên cohort tiếp theo để đánh giá hiệu quả.

Đối chiếu coverage với khả năng phát hiện lỗi thực tế giúp nhóm nhìn thấy cả phạm vi đã kiểm tra lẫn chất lượng tín hiệu mà test tạo ra. Coverage cho biết test đã chạm tới đâu; defect replay, escaped defect, mutation và fault testing cho biết test phân biệt hành vi đúng/sai tốt đến mức nào trong những tình huống đã đánh giá. Khi dữ liệu được chuẩn hóa theo cohort, severity, module và phiên bản, nhóm có thể cải thiện đúng assertion, dữ liệu, môi trường và test selection thay vì chỉ tối ưu một tỷ lệ coverage.
