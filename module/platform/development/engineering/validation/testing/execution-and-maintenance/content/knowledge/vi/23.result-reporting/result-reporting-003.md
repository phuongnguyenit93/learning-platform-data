# Tổng hợp kết quả nhiều module, shard và môi trường

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, một đợt kiểm thử có thể bao gồm nhiều module, nhiều shard và nhiều môi trường. Mỗi job tạo ra report riêng, nhưng quyết định chất lượng thường cần dựa trên toàn bộ phạm vi đã lên kế hoạch. Nếu chỉ xem trạng thái của một job hoặc cộng số lượng pass từ các report mà không hiểu cách phân phối, nhóm có thể bỏ sót test chưa chạy, đếm trùng test hoặc che khuất lỗi chỉ xuất hiện trên một môi trường.

Mục tiêu của tổng hợp kết quả là tạo một bức tranh thống nhất nhưng vẫn giữ được khả năng truy ngược đến từng test, lần thử, module, shard và môi trường. Báo cáo tổng thể cần trả lời được: phạm vi nào đã được kiểm tra, phần nào còn thiếu, kết quả ban đầu ra sao, retry có ảnh hưởng thế nào, môi trường nào có vấn đề và quality gate có đạt hay không.

## 1. Hiểu đúng ba chiều phân phối

Ba chiều phân phối có ý nghĩa khác nhau và cần được giữ riêng trong dữ liệu báo cáo.

**Module** đại diện cho một phần chức năng hoặc thành phần của sản phẩm, ví dụ đơn hàng, thanh toán, tài khoản hoặc báo cáo. Tổng hợp theo module giúp xác định khu vực nào có defect, độ bao phủ thấp hoặc xu hướng thất bại tăng.

**Shard** là một phần của cùng một bộ kiểm thử được chia cho worker để thực thi song song. Các shard trong cùng phạm vi thường phải hợp lại thành đầy đủ suite đã lên kế hoạch. Tổng hợp theo shard giúp phát hiện worker bị lỗi, test bị bỏ sót, test bị phân công trùng và shard có thời lượng bất thường.

**Môi trường** là một tổ hợp cấu hình thực thi, chẳng hạn hệ điều hành, runtime, browser, database hoặc phiên bản dịch vụ. Cùng một test có thể được chạy trên nhiều môi trường để xác minh tương thích. Tổng hợp theo môi trường giúp phát hiện lỗi chỉ xuất hiện trên một nền tảng hoặc cấu hình.

| Chiều | Đơn vị báo cáo | Câu hỏi cần trả lời |
|---|---|---|
| Module | Module, suite hoặc nhóm chức năng | Khu vực chức năng nào đạt, lỗi hoặc còn thiếu kiểm thử? |
| Shard | Worker và tập test được phân công | Các shard có hoàn tất, bao phủ đủ và không đếm trùng không? |
| Môi trường | Một tổ hợp cấu hình | Test có đạt trên tất cả môi trường bắt buộc không? |

Ba chiều có thể kết hợp. Một test thuộc module thanh toán có thể nằm trong shard 2 của môi trường Linux/Runtime 22. Báo cáo cần giữ đủ định danh để tìm đúng kết quả đó thay vì chỉ ghi “thanh toán có 1 test fail”.

## 2. Xác định phạm vi dự kiến trước khi chạy

Không thể đánh giá một báo cáo là đầy đủ nếu không biết trước những gì đáng lẽ phải chạy. Trước khi tạo job, cần chốt một **test plan** hoặc manifest chứa:

- Danh sách module và suite thuộc phạm vi.
- Test ID chuẩn cho từng test case.
- Môi trường bắt buộc và phạm vi test áp dụng cho từng môi trường.
- Quy tắc chia shard và danh sách test được giao cho từng shard, hoặc thông tin đủ để tái tạo phép phân chia.
- Test bắt buộc, test tùy chọn, test được quarantine và lý do.
- Phiên bản test suite, commit, artifact và cấu hình chạy.

Phạm vi của các môi trường không nhất thiết giống hệt nhau. Ví dụ, UI test chỉ áp dụng cho browser; kiểm tra quyền file chỉ áp dụng cho hệ điều hành liên quan; một số integration test chỉ áp dụng cho phiên bản database được hỗ trợ. Vì vậy, mẫu số khi tính độ bao phủ phải dựa trên số test **được yêu cầu chạy trong từng môi trường**, không lấy toàn bộ test của repository nhân máy móc với số môi trường.

Định danh test cần ổn định và duy nhất trong phạm vi sản phẩm. Có thể dùng khóa dạng `module/suite/test_id`; nếu cùng một test ID xuất hiện trong hai module, namespace giúp tránh nhập nhằng. Khi test có tham số hoặc dữ liệu đầu vào tạo ra nhiều trường hợp độc lập, cần quyết định rõ mỗi trường hợp có phải một test execution riêng hay chỉ là một lần lặp của cùng test.

## 3. Mô hình dữ liệu cho kết quả

Một mô hình tổng hợp hữu ích cần phân biệt lần chạy, lần thử và kết quả logic của test.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `run_id` | Định danh duy nhất của đợt kiểm thử | `run-2026-12-11-042` |
| `commit_sha` | Revision được kiểm tra | `a1b2c3d...` |
| `module_id` | Module sở hữu test | `payments` |
| `suite_id` | Bộ test hoặc nhóm test | `payment-regression` |
| `test_id` | Định danh test case ổn định | `refund_rejects_expired_order` |
| `environment_id` | Tổ hợp cấu hình | `linux-node22-postgres16` |
| `shard_id` | Worker hoặc phân vùng thực thi | `shard-2-of-4` |
| `attempt` | Số lần thử của test trong cùng execution slot | `1`, `2` |
| `status` | Trạng thái của lần thử | `passed`, `failed`, `error`, `skipped` |
| `duration_ms` | Thời lượng của lần thử | `1840` |
| `artifact_refs` | Liên kết report, log, trace hoặc screenshot | URL hoặc artifact key nội bộ |

Mỗi lần thử là một bản ghi riêng. Kết quả cuối cùng của một test trên một môi trường được suy ra từ chuỗi lần thử theo chính sách retry. Cấu trúc này giúp báo cáo vừa thể hiện lần chạy đầu tiên, vừa cho biết test có pass sau retry hay không.

Ví dụ bản ghi kết quả dạng JSON:

```json
{
  "run_id": "run-2026-12-11-042",
  "commit_sha": "a1b2c3d",
  "module_id": "payments",
  "suite_id": "payment-regression",
  "test_id": "refund_rejects_expired_order",
  "environment_id": "linux-node22-postgres16",
  "shard_id": "shard-2-of-4",
  "attempt": 1,
  "status": "failed",
  "duration_ms": 1840,
  "artifact_refs": ["reports/payments/shard-2/junit.xml"]
}
```

Ví dụ này mô tả một lần thử thất bại. Nếu test được chạy lại và pass, lần thử thứ hai được ghi thành bản ghi mới với `attempt: 2`; không ghi đè kết quả lần đầu.

## 4. Quy trình tổng hợp từ job đến báo cáo toàn đợt

Nên triển khai tổng hợp theo các bước có thể kiểm tra độc lập:

1. **Đóng băng phạm vi:** lưu test plan, commit, môi trường bắt buộc và quy tắc phân shard của run.
2. **Thu thập artifact:** nhận report từ từng job, bao gồm cả job pass, fail, bị hủy hoặc lỗi hạ tầng.
3. **Chuẩn hóa định dạng:** chuyển report từ các runner/framework về một mô hình chung; giữ lại đường dẫn đến bản gốc.
4. **Xác minh tính đầy đủ:** so sánh test plan với danh sách test thực tế, kiểm tra shard thiếu, test thiếu, test trùng và môi trường chưa có kết quả.
5. **Gộp các lần thử:** tạo kết quả logic cho từng test trong từng môi trường theo chính sách retry.
6. **Tổng hợp theo shard:** xác nhận shard hoàn tất và report hợp lệ.
7. **Tổng hợp theo module và môi trường:** tính số lượng, tỷ lệ, thời lượng và phân loại lỗi.
8. **Tính kết quả toàn đợt:** áp dụng quality gate trên phạm vi bắt buộc và các quy tắc ngoại lệ.
9. **Xuất báo cáo và bằng chứng:** tạo trang tổng quan cùng các liên kết drill-down đến module, môi trường, shard, test và log.

```mermaid
flowchart TD
    A[Test plan và manifest] --> B[Chạy job theo module, môi trường và shard]
    B --> C[Thu thập report và artifact]
    C --> D[Chuẩn hóa bản ghi kết quả]
    D --> E[Kiểm tra thiếu, trùng và sai định danh]
    E --> F[Gộp attempts theo test và môi trường]
    F --> G[Tổng hợp shard]
    G --> H[Tổng hợp module và môi trường]
    H --> I[Áp dụng quality gate]
    I --> J[Báo cáo toàn đợt và drill-down]
```

Không nên bỏ qua bước kiểm tra tính đầy đủ. Một báo cáo có 100% test pass vẫn không đáng tin nếu một shard không gửi report hoặc một module quan trọng chưa được chạy.

## 5. Phân biệt test case, execution slot và attempt

Đây là điểm quan trọng nhất để tránh đếm sai.

- **Test case** là định nghĩa logic của một tình huống kiểm thử, ví dụ `refund_rejects_expired_order`.
- **Execution slot** là việc chạy test case đó trong một run và một môi trường cụ thể. Cùng test case chạy trên Linux và Windows tạo ra hai execution slot khác nhau.
- **Attempt** là một lần thử của cùng execution slot. Retry tạo thêm attempt nhưng không tạo thêm test case hay execution slot.

Ví dụ một test case chạy trên ba môi trường, trong đó môi trường thứ hai retry hai lần:

| Môi trường | Attempt | Kết quả | Ý nghĩa |
|---|---:|---|---|
| Linux | 1 | Passed | Pass ngay lần đầu |
| Windows | 1 | Failed | Lần đầu thất bại |
| Windows | 2 | Passed | Pass sau retry; cần ghi nhận flaky/retry-pass |
| macOS | 1 | Passed | Pass ngay lần đầu |

Kết quả trên tương ứng **1 test case**, **3 execution slot** và **4 attempts**. Nếu cộng số pass theo attempts, nhóm sẽ ghi nhận ba lần pass; nếu chỉ xem kết quả cuối cùng, có thể bỏ qua việc Windows đã fail ở lần đầu. Báo cáo tốt cần thể hiện cả ba cấp độ.

Khi sharding, các shard trong cùng môi trường thường phân chia execution slot thành những tập không giao nhau. Khi chạy ma trận, cùng test case được lặp lại có chủ đích trên các môi trường khác nhau. Do đó, kiểm tra trùng lặp phải xét theo khóa phù hợp: trùng `test_id` giữa các môi trường là bình thường; trùng cùng `test_id + environment_id` trên hai shard có thể là lỗi phân công, trừ khi test được khai báo chạy lặp có chủ đích.

## 6. Chuẩn hóa trạng thái trước khi tính tỷ lệ

Các framework có thể dùng tên trạng thái khác nhau. Ví dụ, `error`, `broken`, `aborted`, `cancelled`, `ignored` hoặc `pending` không phải lúc nào cũng có cùng ý nghĩa. Trước khi tổng hợp, cần ánh xạ chúng vào một bộ trạng thái chuẩn và lưu trạng thái nguồn.

| Trạng thái chuẩn | Ý nghĩa | Cách xử lý trong báo cáo |
|---|---|---|
| `PASSED` | Test đạt ở lần thử đầu tiên | Tính vào pass sạch |
| `FAILED` | Assertion hoặc hành vi sản phẩm không đạt sau chính sách thử | Tính là thất bại; giữ lỗi và bằng chứng |
| `RETRY_PASSED` | Lần đầu thất bại nhưng retry pass | Tính là pass cuối có cảnh báo; vẫn giữ lịch sử lần đầu và retry |
| `SKIPPED` | Test được chủ động bỏ qua theo cấu hình hoặc điều kiện | Ghi lý do và kiểm tra có được phép bỏ qua không |
| `BLOCKED` | Không thể chạy do phụ thuộc hoặc điều kiện tiên quyết chưa đạt | Tính là phạm vi chưa được xác minh |
| `NOT_RUN` | Test thuộc kế hoạch nhưng không có attempt | Tính là thiếu độ bao phủ thực thi |
| `CANCELLED` | Job hoặc test bị hủy trước khi hoàn tất | Báo riêng và xác định có cần chạy lại không |
| `INFRA_ERROR` | Runner, dịch vụ hoặc hạ tầng làm test không thể kết luận | Không coi là pass; điều tra và chạy lại có kiểm soát |

Ngoài trạng thái kết quả cuối, báo cáo nên có các **nhãn chất lượng và chính sách** riêng:

| Nhãn | Ý nghĩa | Cách báo cáo |
|---|---|---|
| `FLAKY` | Test đã có kết quả không nhất quán giữa các lần chạy tương đương | Gắn nhãn cho test và lưu lịch sử; có thể đi cùng `RETRY_PASSED` hoặc `FAILED` |
| `QUARANTINED` | Test đang bị cách ly theo chính sách đã phê duyệt | Hiển thị owner, lý do, phạm vi ảnh hưởng và thời hạn xem xét; không coi đây là kết quả pass |

Một test có thể vừa mang nhãn `FLAKY` vừa có kết quả cuối `PASSED` hoặc `RETRY_PASSED`. Vì vậy, trạng thái kết quả cuối và nhãn chất lượng test phải là hai trường riêng. Không nên ghi đè lịch sử flaky chỉ vì lần cuối pass.

## 7. Tính độ bao phủ và tỷ lệ pass đúng mẫu số

Một báo cáo nên đưa ra nhiều chỉ số với mẫu số rõ ràng thay vì một tỷ lệ duy nhất.

Gọi:

- `P` là số execution slot bắt buộc trong test plan.
- `E` là số execution slot mà runner đã thực sự bắt đầu ít nhất một attempt; attempt bị hạ tầng ngắt giữa chừng vẫn được tính ở đây.
- `C` là số execution slot có kết quả test cuối cùng đủ căn cứ để kết luận: `PASSED`, `RETRY_PASSED` hoặc `FAILED`. Không tính `SKIPPED`, `BLOCKED`, `NOT_RUN`, `CANCELLED` hoặc `INFRA_ERROR` vào C.
- `F` là số execution slot kết thúc ở trạng thái fail.
- `R` là số execution slot pass sau retry.
- `S` là số execution slot pass ngay lần đầu.

Các chỉ số tham khảo:

**Độ bao phủ thực thi** = `E / P × 100%`. Chỉ số này cho biết bao nhiêu execution slot dự kiến đã bắt đầu chạy. Test bị skip hoặc không chạy không được tính là đã thực thi.

**Tỷ lệ hoàn tất có kết quả** = `C / P × 100%`. Chỉ số này cho biết bao nhiêu execution slot đã có kết quả cuối được phân loại. Một slot bị hạ tầng làm gián đoạn có thể đã bắt đầu chạy nhưng chưa có kết luận hợp lệ.

**Tỷ lệ pass sạch** = `S / C × 100%`. Chỉ số này phản ánh tỷ lệ slot có kết luận kiểm thử và pass ngay lần đầu; cần báo riêng số slot bắt đầu nhưng không có kết luận do lỗi hạ tầng.

**Tỷ lệ pass cuối trên slot đã kết luận** = `(S + R) / C × 100%`. Chỉ số này phản ánh trạng thái cuối, nhưng không thể thay thế tỷ lệ pass sạch hoặc số test flaky.

Không tính retry thành test mới trong các mẫu số trên. Nếu tổ chức cần thống kê attempt pass/fail, hãy đặt tên riêng như `attempt_pass_rate` và nêu rõ mẫu số là tổng số attempts.

## 8. Ví dụ tổng hợp nhiều module, shard và môi trường

Giả sử test plan có ba module: `orders`, `payments` và `accounts`. Mỗi module có 40 test áp dụng cho hai môi trường bắt buộc: Linux/Runtime 22 và Windows/Runtime 22. Mỗi môi trường được chia thành hai shard. Như vậy:

- Có 120 test case logic.
- Mỗi test case cần chạy trên hai môi trường, tạo 240 execution slot.
- Mỗi module/môi trường có hai shard; tổng cộng có 12 job shard.
- Retry là attempt bổ sung và không làm tăng số execution slot dự kiến.

Kết quả tổng hợp minh họa:

| Kết quả cuối của execution slot | Linux | Windows | Tổng |
|---|---:|---:|---:|
| Pass ngay lần đầu (`PASSED`) | 115 | 112 | 227 |
| Pass sau retry (`RETRY_PASSED`) | 2 | 3 | 5 |
| Fail (`FAILED`) | 1 | 2 | 3 |
| Skip (`SKIPPED`) | 1 | 2 | 3 |
| Chưa chạy (`NOT_RUN`) | 1 | 1 | 2 |
| **Tổng execution slot theo kế hoạch** | **120** | **120** | **240** |

Trong ví dụ này, có 235 slot đã bắt đầu chạy (227 pass lần đầu + 5 pass sau retry + 3 fail), nên độ bao phủ thực thi là `235 / 240 = 97,9%`. Có 232 slot pass cuối cùng trong 235 slot đã có attempt, tương đương `98,7%` pass cuối trên slot đã thực thi. Tỷ lệ pass sạch là `227 / 235 = 96,6%`. Hai slot chưa chạy và ba slot bị skip vẫn cần được hiển thị; chúng không biến mất chỉ vì tỷ lệ pass cuối cao.

Nếu quality gate yêu cầu mọi slot bắt buộc phải chạy và pass ngay lần đầu, run này không đạt: có retry-pass, fail, skip và slot chưa chạy. Nếu chính sách cho phép retry đối với lỗi hạ tầng, cần phân loại từng retry-pass trước khi quyết định. Ví dụ không đủ dữ liệu để gọi tất cả năm retry-pass là flaky; phải xem nguyên nhân từng lần thử.

Tổng số 240 là số execution slot theo kế hoạch trên hai môi trường, không phải 240 test case logic. Khi báo cáo phạm vi chức năng, vẫn ghi 120 test case; khi báo cáo độ bao phủ môi trường, ghi 240 execution slot dự kiến.

## 9. Tổng hợp theo shard và kiểm tra tính đầy đủ

Mỗi shard nên xuất manifest test được phân công cùng report thực thi. Bộ tổng hợp cần so sánh ba tập:

1. **Tập dự kiến:** test được test plan gán cho shard.
2. **Tập thực tế:** test xuất hiện trong report của shard.
3. **Tập kết quả hợp lệ:** test có attempt và trạng thái có thể phân loại.

Từ đó phát hiện:

- **Missing test:** test nằm trong tập dự kiến nhưng không xuất hiện trong report.
- **Unexpected test:** test xuất hiện nhưng không thuộc phạm vi run hoặc shard.
- **Duplicate assignment:** cùng execution slot được giao cho nhiều shard mà không có khai báo chạy lặp.
- **Missing shard report:** worker không gửi artifact hoặc report không đọc được.
- **Incomplete shard:** report có nhưng job bị hủy, test bị cắt giữa chừng hoặc thiếu trạng thái kết thúc.
- **Duration imbalance:** một shard có thời lượng vượt xa các shard khác và trở thành nút thắt.

Không được xem shard thành công chỉ vì process trả mã thoát 0 nếu report thiếu test bắt buộc. Ngược lại, một job có exit code khác 0 do test fail vẫn có thể có report hợp lệ và cần được tổng hợp như một kết quả thất bại, thay vì loại bỏ artifact.

## 10. Tổng hợp theo module và dependency

Báo cáo module nên thể hiện số test dự kiến, số test đã chạy, trạng thái pass/fail/retry/skip, độ bao phủ, thời lượng và defect liên quan. Nếu module có test thuộc nhiều suite, cần tránh đếm cùng một execution slot hai lần khi hợp nhất report.

Không nên lấy trung bình đơn giản tỷ lệ pass của các module nếu số lượng test khác nhau. Ví dụ, module A có 10 test và pass 100%, module B có 1.000 test và pass 90%. Trung bình hai tỷ lệ là 95%, nhưng tỷ lệ theo số test đã thực thi là `(10 + 900) / 1010 = 90,1%` nếu tất cả test có trọng số như nhau. Hai con số trả lời hai câu hỏi khác nhau; báo cáo cần ghi rõ phương pháp.

Với hệ thống có mức độ rủi ro khác nhau, có thể bổ sung tỷ lệ theo trọng số rủi ro hoặc mức độ quan trọng nghiệp vụ. Tuy nhiên, không để điểm tổng hợp có trọng số che khuất một lỗi nghiêm trọng trong module quan trọng. Các gate bắt buộc của module trọng yếu cần được hiển thị độc lập.

Nếu module A là dependency của module B, lỗi ở A có thể khiến test B bị `BLOCKED`. Báo cáo cần phân biệt test B chưa chạy vì dependency với test B đã chạy và thất bại. Điều này giúp tránh đổ lỗi sai cho module phụ thuộc và giúp xác định thứ tự khắc phục.

## 11. Tổng hợp theo môi trường

Mỗi môi trường phải có một hàng kết quả riêng với các trường như hệ điều hành, runtime, browser, database, phiên bản dịch vụ, số test áp dụng, độ bao phủ, pass sạch, retry-pass, fail, skip, blocked, infra error và số test mang nhãn flaky/quarantined.

Khi so sánh môi trường, chú ý:

- Chỉ so sánh cùng phạm vi test hoặc ghi rõ khác biệt phạm vi.
- Không gộp một test pass trên Linux với một test fail trên Windows thành một trạng thái pass chung.
- Giữ riêng lỗi tương thích chỉ xuất hiện trên một môi trường.
- Ghi rõ môi trường không áp dụng cho test nào, tránh tính chúng thành skip ngoài ý muốn.
- Xác minh image, runtime và dịch vụ thực tế thay vì chỉ dựa vào nhãn môi trường trong cấu hình.

Nếu test suite hỗ trợ nhiều browser hoặc runtime, có thể trình bày dạng ma trận để người đọc thấy ngay các ô có lỗi. Với môi trường có phạm vi test khác nhau, báo cáo cần hiển thị số lượng áp dụng cho từng ô và không tạo mẫu số giả định.

## 12. Quy tắc tính trạng thái tổng thể và quality gate

Trạng thái tổng thể nên phản ánh cả kết quả test và tính đầy đủ của lần chạy. Một quy tắc mẫu:

| Trạng thái run | Điều kiện gợi ý |
|---|---|
| `PASSED` | Tất cả execution slot bắt buộc có kết quả hợp lệ, đạt gate và không có ngoại lệ chưa được phê duyệt |
| `FAILED` | Có test bắt buộc thất bại hoặc vi phạm gate nghiêm trọng |
| `INCOMPLETE` | Có shard/môi trường/module bắt buộc chưa chạy, bị hủy hoặc thiếu report |
| `BLOCKED` | Điều kiện tiên quyết hoặc dependency làm phần lớn phạm vi không thể bắt đầu |
| `WARNING` | Có retry-pass, flaky/quarantined test hoặc cảnh báo không chặn theo chính sách |
| `INFRA_ERROR` | Hạ tầng làm kết quả không thể kết luận; cần chạy lại hoặc điều tra |

Thứ tự ưu tiên khi có nhiều tình trạng cần được định nghĩa rõ. Ví dụ, nếu có test bắt buộc fail và đồng thời một shard bị thiếu, báo cáo có thể hiển thị trạng thái chính `FAILED` cùng cờ `INCOMPLETE`, hoặc trạng thái `INCOMPLETE` cùng cảnh báo fail đã biết. Điều quan trọng là không làm mất bất kỳ thông tin nào. Một trạng thái tổng thể đơn lẻ không thể thay thế các cờ chi tiết.

Quality gate nên kiểm tra ít nhất:

- Tất cả module, môi trường và shard bắt buộc đã có report hợp lệ.
- Không có test bắt buộc ở trạng thái fail hoặc blocked ngoài chính sách.
- Không có test bị skip/quarantine ngoài phạm vi hoặc không có phê duyệt.
- Tỷ lệ pass ngay lần đầu và số retry/flaky nằm trong ngưỡng đã thống nhất.
- Các test quan trọng, security gate và kiểm tra hồi quy bắt buộc đều đạt.
- Artifact và bằng chứng có thể truy vết về commit và run ID.

Không nên quyết định phát hành bằng cách nhìn riêng tỷ lệ pass tổng. Một run có tỷ lệ 99% vẫn có thể không đạt nếu 1% còn lại là test bảo mật, thanh toán hoặc luồng dữ liệu trọng yếu.

## 13. Thiết kế báo cáo nhiều mức

Một báo cáo dễ sử dụng thường có bốn mức drill-down:

1. **Tổng quan run:** trạng thái, commit, thời gian, phạm vi, độ bao phủ, pass sạch, retry, fail, skip, thiếu kết quả và quyết định gate.
2. **Theo module:** trạng thái và xu hướng của từng khu vực chức năng, cùng defect liên quan.
3. **Theo môi trường và shard:** ma trận kết quả, worker chậm, report thiếu, test trùng hoặc test chỉ lỗi ở một cấu hình.
4. **Theo test case và attempt:** expected/actual, thời lượng, lịch sử retry, log, trace, screenshot và dữ liệu tái hiện.

Nên có cả số tuyệt đối và tỷ lệ. Tỷ lệ giúp so sánh quy mô khác nhau; số tuyệt đối cho biết khối lượng lỗi thực tế. Khi hiển thị tỷ lệ, ghi mẫu số ngay cạnh hoặc trong phần mô tả để người đọc hiểu cách tính.

Ví dụ bố cục tổng quan:

```text
Run: run-2026-12-11-042
Commit: a1b2c3d
Scope: 3 modules / 2 environments / 2 shards per module-environment
Planned execution slots: 240
Executed slots: 235 (97.9%)
Passed first attempt: 227
Passed after retry: 5
Failed: 3
Skipped: 3
Not run: 2
Quality gate: FAILED - required slots incomplete and failures present
Details: module -> environment -> shard -> test -> attempts
```

Đây là ví dụ minh họa cách trình bày, không phải dữ liệu của một lần chạy thực tế. Trong hệ thống thật, mỗi dòng cần liên kết đến report và artifact tương ứng.

## 14. Lưu trữ, truy vết và bảo trì dữ liệu báo cáo

Mỗi run nên có một vùng lưu trữ hoặc namespace riêng, tránh ghi đè report từ lần chạy khác. Giữ metadata và artifact theo chính sách lưu trữ của tổ chức. Những dữ liệu quan trọng gồm test plan, manifest shard, environment manifest, raw report, normalized result, summary report và log.

Nên giữ định danh nhất quán xuyên suốt: `run_id`, `commit_sha`, `module_id`, `environment_id`, `shard_id`, `test_id` và `attempt`. Khi tên test hoặc module thay đổi, lưu mapping hoặc lịch sử để có thể so sánh xu hướng qua nhiều phiên bản.

Không đưa secret, token, cookie hoặc dữ liệu nhạy cảm vào report. Che dữ liệu trước khi chia sẻ; giới hạn quyền truy cập artifact; ghi thời hạn lưu và nguồn của report. Nếu report được chuyển đổi, giữ bản gốc theo chính sách và ghi phiên bản của bộ chuyển đổi để có thể giải thích khác biệt.

Khi framework thay đổi cách xuất trạng thái hoặc định dạng report, cập nhật adapter chuẩn hóa và kiểm tra lại trên một tập report mẫu. Một thay đổi nhỏ trong cách ánh xạ `skipped`, `error` hoặc retry có thể làm sai toàn bộ tỷ lệ tổng hợp nếu không được kiểm soát.

## 15. Checklist trước khi công bố báo cáo tổng hợp

- [ ] Test plan và phạm vi bắt buộc đã được đóng băng cho run.
- [ ] Mọi module, suite, môi trường và shard bắt buộc đều được liệt kê.
- [ ] Test ID có namespace ổn định; execution slot và attempt được phân biệt.
- [ ] Report từ tất cả job đã được thu thập và chuẩn hóa; bản gốc vẫn truy cập được.
- [ ] Đã phát hiện test thiếu, test ngoài phạm vi, shard thiếu và phân công trùng.
- [ ] Retry không bị đếm thành test mới; kết quả lần đầu vẫn được giữ.
- [ ] `PASSED`, `RETRY_PASSED`, `FAILED`, `SKIPPED`, `BLOCKED`, `NOT_RUN` và lỗi hạ tầng được phân loại riêng; nhãn `FLAKY`/`QUARANTINED` được lưu tách biệt.
- [ ] Mọi tỷ lệ đều có mẫu số và phạm vi áp dụng rõ ràng.
- [ ] Báo cáo theo module, shard và môi trường không làm mất khác biệt giữa các chiều.
- [ ] Trạng thái tổng thể phản ánh cả test fail lẫn phạm vi chưa hoàn tất.
- [ ] Quality gate được áp dụng theo yêu cầu bắt buộc và ngoại lệ có phê duyệt.
- [ ] Có liên kết từ tổng quan đến test, attempt, log, trace và artifact.
- [ ] Dữ liệu nhạy cảm được che và quyền truy cập report phù hợp.

Tổng hợp nhiều module, shard và môi trường là quá trình hợp nhất có kiểm soát, không chỉ là cộng các con số từ report. Khi test plan xác định rõ phạm vi, dữ liệu phân biệt test case với execution slot và attempt, trạng thái được chuẩn hóa, và quality gate kiểm tra cả kết quả lẫn tính đầy đủ, báo cáo sẽ phản ánh chính xác chất lượng của đợt kiểm thử và hỗ trợ quyết định phát hành có thể truy vết.
