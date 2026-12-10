# Đánh giá độ tin cậy, độ bao phủ và chi phí của phép đo

> **Chương:** Mô hình đo lường  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Biết cách đánh giá **một phép đo chất lượng dữ liệu có đáng tin hay không**, **đã quan sát đủ phạm vi cần kiểm chưa** và **chi phí thực thi, duy trì, sai sót là bao nhiêu**. Người học thực hành xây dựng chỉ số, khảo sát dữ liệu, xác định ngưỡng, theo dõi pipeline và kiểm soát bằng SQL/Java.

## 1. Một phép kiểm báo “99% đạt” có đủ để tin?

Giả sử dashboard thông báo: “99% đơn hàng vượt qua kiểm tra số tiền”. Trước khi chấp nhận kết quả, cần biết:

1. **Độ tin cậy:** Quy tắc kiểm có đúng ngữ nghĩa không? Máy kiểm tra có chạy thành công không? Dữ liệu tham chiếu có cập nhật đến cùng thời điểm không? Nếu chạy lại trên cùng snapshot và phiên bản quy tắc, có nhận được cùng kết quả không?
2. **Độ bao phủ:** “99%” tính trên toàn bộ đơn phải nhận, trên những đơn đã ingest, trên một mẫu, hay chỉ trên những đơn có số tiền không rỗng? Có bỏ qua cả một nguồn dữ liệu hoặc một giờ cao điểm không?
3. **Chi phí:** Để có kết quả đó, hệ thống phải quét bao nhiêu dữ liệu, mất bao lâu, tốn bao nhiêu lượt gọi hệ thống đối soát, bao nhiêu công sức phân tích cảnh báo sai, và có làm chậm pipeline không?

Một phép kiểm có thể **đúng trên phần đã xem nhưng bao phủ thấp**; có thể **bao phủ 100% nhưng sai định nghĩa**; hoặc **đáng tin, bao phủ đủ nhưng quá đắt để chạy sau mỗi sự kiện**. Ba trục này phải được báo cáo riêng.

Trong module DATA_QUALITY, mục tiêu cuối cùng là đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Độ tin cậy, độ bao phủ và chi phí là **thuộc tính của hoạt động đo lường các chiều đó**, không thay thế sáu chiều chất lượng.

## 2. Ba trục đánh giá phép đo

| Trục | Câu hỏi | Bằng chứng nên có | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Độ tin cậy** (*measurement reliability / trustworthiness*) | Kết quả có được tạo ra bằng định nghĩa đúng, bằng chứng đủ và quy trình tái lập được không? | Phiên bản rule, nguồn chuẩn, thời điểm dữ liệu, test với ca đã biết, lịch sử thực thi, sai lệch khi chạy lại. | “SQL chạy không lỗi” được coi là “dữ liệu chắc chắn đúng”. |
| **Độ bao phủ** (*coverage*) | Đã đánh giá được bao nhiêu phần của **đối tượng cần đánh giá**? | Tổng kỳ vọng từ nguồn, số đã nhận, số trong phạm vi, số có thể kết luận, phần thiếu, nguồn/partition chưa đến. | Lấy số bản ghi đã kiểm làm mẫu số và quên các bản ghi chưa tới. |
| **Chi phí** (*cost*) | Cần bao nhiêu tài nguyên và công sức để duy trì kết quả đo ở nhịp yêu cầu? | Dữ liệu đọc, thời gian chạy, CPU/bộ nhớ, truy vấn/lượt gọi, lưu trữ, công vận hành, giá phải trả nếu bỏ sót lỗi. | Chỉ tính tiền compute, bỏ qua độ trễ, false alarm và hậu quả lỗi lọt. |

**Không có một điểm số tổng hợp duy nhất** phản ánh trung thực cả ba trục trong mọi tình huống. Nếu cần bảng điểm, phải công khai trọng số, ràng buộc tối thiểu và chính sách quyết định. Đặc biệt, đừng để chi phí thấp bù điểm cho một phép đo sai ngữ nghĩa hoặc chưa kiểm được dòng dữ liệu trọng yếu.

## 3. Mô hình hóa một kết quả đo trước khi đánh giá nó

Mỗi phép đo nên có tối thiểu:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `rule_id`, `rule_version` | Quy tắc nào, định nghĩa nào? | `ORDER_AMOUNT_NON_NEGATIVE_V2` |
| `dataset`, `batch_id`, `source_system` | Dữ liệu và phạm vi kiểm | `orders_snapshot`, batch 2026-12-10-10h |
| `grain`, `scope` | Đơn vị đếm và điều kiện áp dụng | Một dòng/trạng thái mới nhất của đơn; chỉ đơn thuộc hệ thống A |
| `evaluated_at`, `data_as_of` | Lúc kiểm và mốc dữ liệu được kiểm | 10:15, snapshot đến 10:00 |
| `expected_count` | Số đơn/bản ghi kỳ vọng từ bằng chứng độc lập | Manifest nguồn hoặc watermark đã xác nhận |
| `observed_count` | Số thực nhận, bao gồm cả dòng có lỗi | 9.800 |
| `pass/fail/insufficient/not_applicable` | Phân loại của **một rule** | 9.000 / 100 / 500 / 200 |
| `execution_status` | Kỹ thuật thực thi phép đo | `SUCCEEDED`, `TIMED_OUT`, `SKIPPED` |
| `evidence_version`, `reason_code` | Căn cứ xác nhận/thiếu căn cứ | Manifest v3, `REFERENCE_NOT_READY` |
| `runtime_ms`, `bytes_scanned`, `api_calls` | Chi phí vận hành | Giá trị đo thực tế theo từng run |

Ở cấp bản ghi, một phép kiểm có thể cho `PASS`, `FAIL` hoặc `INSUFFICIENT_DATA`. Nên tách thêm `NOT_APPLICABLE` cho bản ghi ngoài phạm vi, và lưu `execution_status` riêng để không gọi lỗi timeout là lỗi dữ liệu. Nếu một dòng vi phạm nhiều rule, phải lưu **nhiều kết quả theo rule**, không ép vào một nhãn duy nhất làm mất thông tin.

### 3.1. Xác nhận đối tượng cần đo

Ví dụ cột `total_amount_minor` trong bảng snapshot đơn hàng phải không âm. Một rule `amount >= 0` có thể phân loại:

- `PASS`: số tiền đã biết, đơn vị được xác nhận, giá trị không âm.
- `FAIL`: số tiền đã biết và âm trong phạm vi mà nghiệp vụ cấm âm.
- `INSUFFICIENT_DATA`: số tiền rỗng đối với **riêng phép so sánh không âm**.
- `NOT_APPLICABLE`: chỉ khi rule có **điều kiện loại trừ rõ ràng**; không tự đưa đơn 0 đồng hoặc đơn hoàn tiền vào nhóm này.

Một rule **đầy đủ** độc lập sẽ đánh `FAIL` nếu số tiền bắt buộc nhưng rỗng. Chính xác của số tiền vẫn phải **đối soát với nguồn đáng tin**, vì giá trị dương có thể sai chiết khấu. Phân biệt rule là điều kiện đầu tiên để đánh giá độ tin cậy.

## 4. Độ tin cậy: kết quả có thể được tin đến mức nào?

Độ tin cậy không chỉ là **tỷ lệ test chạy thành công**. Cần xem ít nhất bốn mặt:

1. **Tính đúng ngữ nghĩa:** rule có phản ánh quy định nghiệp vụ, grain, kiểu dữ liệu, đơn vị, phiên bản và ngoại lệ hợp lệ không?
2. **Tính đúng của triển khai:** biểu thức SQL/Java, xử lý `NULL`, điều kiện lọc, tính toán tỷ lệ và ngưỡng có chính xác không?
3. **Độ tin cậy của bằng chứng:** dữ liệu nguồn/đối soát có đầy đủ, đồng nhất mốc thời gian, có quyền truy cập và có được xác nhận là nguồn chuẩn không?
4. **Khả năng tái lập và ổn định:** cùng đầu vào, rule version và thời điểm đánh giá có cho cùng kết quả? Những thay đổi theo thời gian có được giải thích từ thay đổi dữ liệu hoặc chính sách không?

### 4.1. Tính đúng của rule và độ ổn định không giống nhau

Một quy tắc `COUNT(*) WHERE email LIKE '%@%'` có thể luôn cho cùng một tỷ lệ khi chạy lại, nhưng kiểm tra đó **không chứng minh email thực sự có thể nhận thư**. Nó ổn định về mặt tính toán, nhưng yếu về tính hợp lệ thực tế.

Tương tự, kiểm `order_id` bằng `COUNT(DISTINCT order_id)` có thể bỏ qua `NULL`, làm tỷ lệ trùng nhìn đẹp hơn. Muốn tin được kết quả, cần báo riêng dòng thiếu khóa, số nhóm trùng và phạm vi kiểm đầy đủ.

### 4.2. Kiểm bằng dữ liệu đã gán nhãn (*ground truth*)

Khi có một tập bản ghi được nghiệp vụ xác minh độc lập, có thể đo độ chính xác của **bộ phát hiện lỗi**:

| | Thực tế có lỗi | Thực tế không lỗi |
| --- | ---: | ---: |
| Bộ kiểm **báo lỗi** | True Positive (`TP`) | False Positive (`FP`) |
| Bộ kiểm **không báo lỗi** | False Negative (`FN`) | True Negative (`TN`) |

Các chỉ số thường dùng:

```text
precision = TP / (TP + FP)        # Trong cảnh báo, bao nhiêu cảnh báo là đúng?
recall    = TP / (TP + FN)        # Trong lỗi thật, phát hiện được bao nhiêu?
specificity = TN / (TN + FP)      # Trong dữ liệu đúng, bao nhiêu được bỏ qua đúng?
```

**Ví dụ:** tập đối chứng gồm 1.000 bản ghi, trong đó nghiệp vụ xác nhận 100 bản ghi lỗi và 900 bản ghi đúng. Bộ kiểm báo lỗi 120 bản ghi: `TP=90`, `FP=30`, `FN=10`, `TN=870`.

| Chỉ số | Giá trị | Ý nghĩa |
| --- | ---: | --- |
| Precision | `90 / 120 = 75%` | Cứ bốn cảnh báo thì trung bình ba cảnh báo đúng trong tập đối chứng này. |
| Recall | `90 / 100 = 90%` | Còn 10 lỗi thật bị bỏ sót. |
| Specificity | `870 / 900 ≈ 96,67%` | Phần lớn dữ liệu đúng không bị báo lỗi. |

Các tỷ lệ trên chỉ phản ánh **tập đã gán nhãn**. Nếu chỉ gán nhãn những dòng bị cảnh báo, không thể tính recall thật vì chưa biết có bao nhiêu lỗi trong phần không bị cảnh báo. Nếu tập đối chứng không đại diện cho các nguồn/tenant/ngày cao điểm, không được suy rộng máy móc đến toàn hệ thống.

**Quan trọng:** `precision` và `recall` đo năng lực phát hiện so với nhãn tham chiếu; chúng **không** phải “tỷ lệ dữ liệu có chất lượng”. Một bộ kiểm có precision cao vẫn có thể bỏ lọt nhiều lỗi (recall thấp).

### 4.3. Kiểm tính tái lập

Một phép đo đáng tin nên cố định:

- **Snapshot hoặc phiên bản dữ liệu:** tránh so hai lần chạy khi bảng nguồn đã thay đổi.
- **`rule_version` và cấu hình ngưỡng:** không so trực tiếp kết quả của hai quy tắc khác nhau.
- **Thời điểm đánh giá và watermark:** thay `NOW()` không kiểm soát bằng một tham số `evaluation_time` được lưu cùng `run_id` khi cần tính timeliness.
- **Logic làm tròn và chuyển đơn vị:** tiền tệ, múi giờ và tỷ lệ phần trăm phải có định nghĩa thống nhất.
- **Trạng thái nguồn đối soát:** nếu dữ liệu tham chiếu chưa đủ mới, giữ `INSUFFICIENT_DATA` và ghi nguyên nhân.

Cùng một snapshot và điều kiện đầu vào mà kết quả khác nhau có thể chỉ ra non-determinism, nguồn tham chiếu thay đổi, cập nhật không được cố định hoặc lỗi triển khai. Ngược lại, kết quả **có thể tái lập** vẫn chưa đủ để xác nhận ngữ nghĩa đúng.

### 4.4. Độ tin cậy ở cấp thực thi

Có thể đo:

```text
execution_success_rate =
    successful_rule_runs / scheduled_rule_runs
```

Ví dụ 990/1.000 lượt chạy thành công = 99% **độ sẵn sàng của kiểm tra** trong kỳ đo. Nó không chứng minh 99% dữ liệu đúng. Phải theo dõi riêng `TIMED_OUT`, `SKIPPED`, số lần retry và thời gian nguồn tham chiếu sẵn sàng. Một rule chạy thành công mà áp sai ngữ nghĩa vẫn cho kết quả không đáng tin.

## 5. Độ bao phủ: đã đo được bao nhiêu so với điều cần đo?

**Bao phủ** phải có **mẫu số từ mục tiêu kiểm**, không chỉ mẫu số là những gì tình cờ có sẵn. Nên tách các lớp:

| Lớp bao phủ | Mẫu số hợp lý | Tử số | Câu hỏi |
| --- | --- | --- | --- |
| **Bao phủ tiếp nhận** (*arrival/ingestion*) | Số bản ghi hoặc khóa dự kiến từ manifest nguồn đáng tin | Số thực nhận đúng phạm vi, sau đối chiếu khóa | Dữ liệu đã đến đủ chưa? |
| **Bao phủ phạm vi rule** (*applicability*) | Số bản ghi đã nhận | Số bản ghi thuộc/đang chờ quyết định phạm vi | Rule áp dụng cho phần nào? |
| **Bao phủ kết luận** (*decision coverage*) | Số bản ghi ứng viên `PASS + FAIL + INSUFFICIENT_DATA` | Số đã kết luận `PASS + FAIL` | Bao nhiêu trường hợp áp dụng tiềm năng đã có đủ bằng chứng? |
| **Bao phủ nguồn/thời gian** | Số nguồn, tenant, partition, giờ/đợt được kỳ vọng | Số nguồn/partition/đợt có dữ liệu và đã kiểm | Có khoảng trống nguyên một vùng dữ liệu không? |
| **Bao phủ rule quan trọng** | Danh sách quy tắc bắt buộc của hợp đồng | Quy tắc đã chạy và đủ bằng chứng | Có bỏ quên uniqueness, accuracy hoặc freshness không? |

Đơn vị tử số và mẫu số phải tương thích. Không chia “số dòng đã nhận” cho “số đơn kỳ vọng” nếu một đơn có nhiều dòng hàng. Cũng cần tránh tính dòng trùng là “đã nhận đủ” khi thực tế bị thiếu các khóa khác; đối soát theo **khóa nguồn duy nhất** hoặc danh sách ID khi có thể.

### 5.1. Mô hình P/F/U/A

Xét kết quả của **một rule trên một tập bản ghi đã nhận**, đặt:

- `P`: số `PASS`; `F`: số `FAIL`.
- `U`: số `INSUFFICIENT_DATA`.
- `A`: số `NOT_APPLICABLE`, đã chắc chắn nằm ngoài phạm vi.
- `T = P + F + U + A`: tổng số bản ghi đã đưa vào phân loại.
- `N = P + F + U`: nhóm **ứng viên** của rule.
- `D = P + F`: nhóm đã có kết luận đạt/không đạt.

Khi `N > 0`:

```text
decision_coverage = D / N
unresolved_rate   = U / N
confirmed_fail_rate_on_candidates = F / N
fail_rate_among_decided            = F / D   # Chỉ khi D > 0
```

**Không tự cộng `U` vào `PASS`, cũng không cộng `A` vào mẫu số của `N`.** Trường hợp `N = 0` cần một trạng thái riêng: tất cả bản ghi không áp dụng, hoặc không có bản ghi để kiểm. Nếu toàn bộ dữ liệu đầu vào rỗng, phải kiểm thêm manifest và kỳ vọng nguồn; tỷ lệ không thể mặc định bằng 0% hay 100%.

### 5.2. Ví dụ tính toán đầy đủ

Giả sử upstream công bố 10.000 đơn trong một batch. Pipeline nhận được 9.800 đơn và kiểm **một rule có điều kiện**:

| Khoản đo | Số lượng |
| --- | ---: |
| Đơn kỳ vọng từ manifest nguồn | 10.000 |
| Đơn nhận được, giả định không trùng khóa | 9.800 |
| `NOT_APPLICABLE` | 200 |
| `PASS` | 9.000 |
| `FAIL` | 100 |
| `INSUFFICIENT_DATA` | 500 |

Từ đó:

```text
arrival_coverage  = 9,800 / 10,000 = 98.00%
candidate_rows    = 9,000 + 100 + 500 = 9,600
decided_rows      = 9,000 + 100 = 9,100
decision_coverage = 9,100 / 9,600 ≈ 94.79%
confirmed_fail_rate_on_candidates = 100 / 9,600 ≈ 1.04%
fail_rate_among_decided = 100 / 9,100 ≈ 1.10%
```

Mọi con số vừa tính **chỉ nói về 9.800 đơn đã nhận**. 200 đơn chưa đến **chưa được đánh giá**, nên không được dùng số lỗi trong 9.800 đơn để khẳng định chất lượng của toàn bộ 10.000 đơn. Chênh lệch giữa số lượng dự kiến và số nhận còn có thể đến từ gửi thiếu, trùng khóa, thay đổi phạm vi hoặc sai manifest; phải đối soát.

Nếu toàn bộ `U` cuối cùng được phân loại thành `PASS` thì tỷ lệ lỗi của nhóm ứng viên là `F/N`. Nếu tất cả `U` thành `FAIL`, tỷ lệ lỗi tối đa theo mẫu số đang xét là `(F+U)/N`. Với ví dụ:

```text
lower_failure_bound = 100 / 9,600 = 1.04%
upper_failure_bound = 600 / 9,600 = 6.25%
```

Đây là **biên kịch bản bảo thủ**, không phải khoảng tin cậy thống kê. Nếu có trường hợp sau này được chứng minh `NOT_APPLICABLE`, phải cập nhật mẫu số và công bố kết quả mới. Cả hai biên đều **chưa tính 200 đơn chưa đến**, nên không thể gán chúng là `PASS`.

### 5.3. Phạm vi rộng nhưng độ bao phủ hữu ích vẫn thấp

Một bộ kiểm chạy trên toàn bộ bảng 100 triệu dòng có **độ bao phủ kỹ thuật cao**, nhưng nếu chỉ kiểm kiểu và `NOT NULL`, nó chưa bao phủ các rủi ro sai **ngữ nghĩa, accuracy, consistency**. Cần lập **ma trận coverage theo chiều chất lượng và mức độ ưu tiên**:

| Chiều chất lượng | Ví dụ rule | Bằng chứng cần có | Lỗ hổng khi chỉ kiểm định dạng |
| --- | --- | --- | --- |
| Đầy đủ | Khóa, số lượng đơn kỳ vọng | Manifest, chính sách trường bắt buộc | Không phát hiện cả batch chưa đến. |
| Hợp lệ | Miền trạng thái, số tiền không âm | Định nghĩa miền giá trị | Giá trị đúng định dạng vẫn có thể sai. |
| Chính xác | Đối soát tiền/khối lượng với nguồn chuẩn | Chứng từ, cùng đơn vị và kỳ kế toán | Không có bằng chứng giá trị phản ánh thực tế. |
| Nhất quán | Trạng thái đơn so với thanh toán | Watermark và ánh xạ nghiệp vụ | Dễ đối soát sai khi nguồn đến muộn. |
| Duy nhất | Khóa nghiệp vụ theo grain | Phạm vi khóa, toàn snapshot | Mã kỹ thuật mới không loại được bản ghi nghiệp vụ trùng. |
| Kịp thời | Độ trễ cập nhật và độ mới batch | Lịch nguồn, SLA, timestamp | Dữ liệu cũ vẫn có kiểu hợp lệ. |

## 6. Chi phí đo lường: tính cả chi phí chạy và chi phí sai

Nên phân biệt chi phí **trực tiếp** và **gián tiếp**:

| Nhóm | Thành phần | Cách ước lượng |
| --- | --- | --- |
| **Compute và I/O** | CPU, RAM, byte quét, shuffle, sort, network | Log job, query profile, telemetry theo run |
| **Độ trễ** | Thời gian kiểm, chờ nguồn đối soát, thời gian chặn xuất bản | P50/P95/P99 thời gian kiểm, tác động đến SLA pipeline |
| **Lưu trữ và truyền dữ liệu** | Kết quả theo rule, bản ghi lỗi, snapshot, log, di chuyển dữ liệu | GB-ngày, số bản ghi lưu, chính sách retention |
| **Nguồn tham chiếu** | Gọi API, quét ledger, truy vấn liên hệ thống | Lượt gọi, quota, tốc độ, chi phí tích hợp |
| **Nhân lực** | Thiết kế rule, gán nhãn đối chứng, triage và sửa lỗi | Giờ phát triển/vận hành/kiểm toán theo kỳ |
| **Sai báo động** (*false positive*) | Khóa/cách ly bản ghi đúng, xử lý ticket không cần thiết | Số cảnh báo sai × chi phí xử lý hoặc cơ hội mất |
| **Bỏ lọt** (*false negative*) | Lỗi ảnh hưởng báo cáo, thanh toán hoặc quyết định | Xác suất, phạm vi thiệt hại, chi phí hồi phục |

Một mô hình kế hoạch cho một kỳ:

```text
total_measurement_cost =
    compute + storage + network + reference_access
    + engineering + operations
    + expected_false_alarm_cost
    + expected_missed_defect_cost
```

Đây là **khung ra quyết định**, không phải công thức hạch toán chuẩn. Hai phần “expected” là ước lượng rủi ro nên cần ghi giả định, phạm vi và độ bất định; không thể gán tùy tiện một giá tiền chính xác cho hậu quả chưa có dữ liệu. Một số hệ thống còn chịu tác động bảo mật, tuân thủ và rủi ro kinh doanh mà tiền trực tiếp không mô tả hết.

### 6.1. Tần suất chạy làm chi phí thay đổi

Giả sử một lượt kiểm đầy đủ quét `200 GB` dữ liệu theo kế hoạch và được chạy:

| Tần suất | Số lượt/ngày | Tổng dung lượng quét dự tính/ngày |
| --- | ---: | ---: |
| Mỗi ngày một lần | 1 | 200 GB |
| Mỗi giờ | 24 | 4.800 GB |
| Mỗi 15 phút | 96 | 19.200 GB |

Các con số giả định mỗi lần quét lại **toàn bộ 200 GB**; dung lượng quét không đồng nghĩa chi phí tiền trên mọi nền tảng. Partition pruning, incremental processing, chỉ mục và cache có thể giảm khối lượng thực tế đáng kể. Nhưng nếu lịch chạy quá dày, chi phí và khả năng chậm pipeline vẫn cần được đo thay vì mặc định quét toàn bảng mỗi lần.

### 6.2. Các chiến lược tiết kiệm và giới hạn

| Chiến lược | Phù hợp cho | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Kiểm tại ingest** với Java/schema | Ràng buộc từng dòng: kiểu, miền giá trị, trường bắt buộc | Không phát hiện tổng bản ghi thiếu, trùng xuyên batch, đối soát toàn tập |
| **Kiểm incremental** theo partition, watermark | Dòng mới và thay đổi gần đây | Phải có chính sách late arrivals, backfill, cập nhật bản ghi cũ |
| **Unique constraint / upsert theo business key** | Chống trùng ở điểm ghi dữ liệu đích | Tốn chi phí ghi/index; khóa sai hoặc grain sai vẫn gây lỗi |
| **Tổng hợp chỉ số theo batch** | Completeness, tỷ lệ lỗi, phân phối, freshness | Phải lưu mẫu số và phần chưa đánh giá; tổng hợp sai sẽ che các nhóm rủi ro |
| **Lấy mẫu phân tầng** | Phân tích accuracy tốn công gán nhãn, profiling phát hiện drift | Không thể chứng minh mọi khóa đều duy nhất hoặc không có vi phạm hiếm |
| **Kiểm toàn phần theo lịch** | Khóa trọng yếu, kết toán cuối kỳ, xác nhận hồi quy | Tốn tài nguyên; cần thiết kế lịch tránh xung đột pipeline |
| **Kiểm ưu tiên theo rủi ro** | Những trường ảnh hưởng tiền, tuân thủ, báo cáo điều hành | Phải công bố phạm vi không được kiểm; tránh bỏ quên nhóm nhỏ rủi ro cao |

Không nên giảm chi phí bằng cách xóa dữ liệu lỗi, bỏ các nguồn khó truy cập hoặc tính bản ghi chưa đánh giá thành đạt. Phương án tốt phải chỉ rõ **đổi gì lấy gì**: giảm thời gian, tăng rủi ro bỏ sót, giảm coverage hay thay đổi độ trễ phát hiện.

## 7. Kết hợp ba trục để chọn chiến lược đo

Giả sử nhóm cần kiểm ba yêu cầu:

| Yêu cầu | Rủi ro nếu sai | Phương án hợp lý | Đánh đổi |
| --- | --- | --- | --- |
| Khóa đơn không trùng | Nhân đôi doanh thu hoặc ghi đè nhầm | Kiểm toàn phần ở đích/unique index, kiểm cả replay và backfill | Tăng chi phí trạng thái/index nhưng giảm nguy cơ bỏ lọt lỗi trọng yếu |
| Giá trị đơn so với chứng từ | Chênh lệch doanh thu | Đối soát chính xác ở tập ảnh hưởng cao; lấy mẫu có thiết kế cho phần còn lại, mở rộng khi có dấu hiệu | Đối soát toàn bộ có thể tốn tài nguyên; mẫu không chứng minh độ chính xác của từng dòng |
| Phân phối `quantity` bất thường | Có thể do đợt khuyến mại hoặc lỗi ingest | Profiling theo batch, so baseline có xét mùa vụ, điều tra cảnh báo | Rẻ và sớm hơn đối soát thủ công, nhưng có false positive |

Một lựa chọn **đủ tốt** tùy mục đích dùng cần vượt qua các **ràng buộc bắt buộc** trước, ví dụ:

- Quy tắc khóa chính phải áp dụng lên toàn bộ snapshot xuất bản.
- Báo cáo tài chính phải có đối soát theo nguồn và kỳ kế toán đã thống nhất.
- Pipeline phải hoàn tất kiểm tra trong thời gian phát hành cho phép.
- Chỉ số `INSUFFICIENT_DATA` không vượt ngưỡng đã thỏa thuận cho bộ rule quan trọng.

Sau đó mới tối ưu chi phí trong phạm vi các phương án đáp ứng ràng buộc. Không cần nhồi ba trục vào một “quality score” thiếu giải thích.

### 7.1. Ví dụ quyết định khi ngưỡng chưa thể kết luận

Giả sử SLA chất lượng yêu cầu **tỷ lệ lỗi cuối cùng của nhóm ứng viên không quá 2%** và **độ bao phủ quyết định tối thiểu 98%**. Một batch có `P=970`, `F=8`, `U=22`.

```text
N = 970 + 8 + 22 = 1000
decision_coverage = (970 + 8) / 1000 = 97.8%
lower_failure_bound = 8 / 1000 = 0.8%
upper_failure_bound = (8 + 22) / 1000 = 3.0%
```

**Kết luận: `INSUFFICIENT_DATA` cho mục tiêu tỷ lệ.** Cận dưới chưa chứng minh vượt ngưỡng, cận trên chưa chứng minh đạt, và coverage còn thấp hơn 98%. Hành động đúng là thu thêm bằng chứng cho 22 trường hợp, kiểm nhóm nguồn chưa đến và đánh giá lại trước hạn phát hành.

Nếu `F=25`, với cùng `N=1000`, chỉ cận dưới `2,5%` đã vượt ngưỡng: có thể kết luận `FAIL` mà không cần chờ phân loại hết phần chưa xác định. Nếu cận trên đã không quá 2% **và** coverage đạt 98% theo chính sách, mục tiêu tỷ lệ có thể là `PASS` dù vẫn còn vài bản ghi `INSUFFICIENT_DATA`; chúng phải tiếp tục được báo cáo, và các rule yêu cầu 100% kết luận vẫn được xét riêng.

## 8. SQL PostgreSQL: tính coverage mà không che dữ liệu thiếu

Ví dụ dùng hai bảng minh họa:

- `stg_orders(batch_id, order_id, is_guest, customer_id, total_amount_minor, ingested_at)`: dữ liệu nhận được, một dòng cho mỗi đơn trong batch theo hợp đồng.
- `dq_batch_manifest(batch_id, expected_rows)`: thông tin số đơn kỳ vọng do nguồn cung cấp độc lập; mỗi batch có tối đa một manifest. Trong hệ thống thật cần kiểm manifest có đáng tin và cùng grain/phạm vi hay không.

### 8.1. Tính kết quả cho rule có điều kiện

Rule `REGISTERED_CUSTOMER_ID`: đơn đã đăng ký phải có mã khách. Đơn vãng lai không áp dụng; chưa có `is_guest` thì chưa xác định phạm vi.

```sql
WITH evaluated AS (
    SELECT
        batch_id,
        order_id,
        CASE
            WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
            WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
            WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
            ELSE 'PASS'
        END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
)
SELECT
    order_id, outcome
FROM evaluated
ORDER BY order_id NULLS FIRST;
```

Trong một công cụ truy vấn có bind parameter, `:batch_id` là tham số do ứng dụng truyền vào. Với PostgreSQL thuần, dùng biến được bind theo thư viện hoặc thay bằng giá trị phù hợp; đây **không** phải một biến SQL tự sinh.

**Chú ý:** `order_id` trống là `FAIL` của rule **khóa bắt buộc độc lập**. Nếu bản ghi có `is_guest = true`, trạng thái `NOT_APPLICABLE` ở rule mã khách không khiến nó được miễn quy tắc khác.

### 8.2. Đếm bốn trạng thái, ghép manifest và trả mẫu số

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS outcome
    FROM stg_orders
    WHERE batch_id = :batch_id
),
counts AS (
    SELECT
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
),
manifest AS (
    SELECT expected_rows
    FROM dq_batch_manifest
    WHERE batch_id = :batch_id
)
SELECT
    c.observed_rows,
    m.expected_rows,
    c.pass_rows, c.fail_rows, c.insufficient_rows,
    c.not_applicable_rows,
    c.pass_rows + c.fail_rows + c.insufficient_rows
        AS candidate_rows,
    ROUND(
        c.observed_rows::numeric / NULLIF(m.expected_rows, 0), 4
    ) AS raw_arrival_ratio,
    ROUND(
        (c.pass_rows + c.fail_rows)::numeric
        / NULLIF(
            c.pass_rows + c.fail_rows + c.insufficient_rows, 0
        ), 4
    ) AS decision_coverage,
    ROUND(
        c.fail_rows::numeric
        / NULLIF(
            c.pass_rows + c.fail_rows + c.insufficient_rows, 0
        ), 4
    ) AS confirmed_fail_rate_on_candidates,
    CASE
        WHEN m.expected_rows IS NULL THEN 'UNKNOWN_EXPECTED_VOLUME'
        WHEN m.expected_rows = 0 AND c.observed_rows = 0
            THEN 'EXPECTED_EMPTY_BATCH'
        WHEN m.expected_rows = 0 THEN 'UNEXPECTED_ROWS'
        WHEN c.observed_rows > m.expected_rows
            THEN 'MORE_ROWS_THAN_EXPECTED'
        WHEN c.observed_rows < m.expected_rows
            THEN 'MISSING_ROWS_TO_INVESTIGATE'
        ELSE 'COUNT_MATCHES_MANIFEST'
    END AS arrival_status
FROM counts AS c
LEFT JOIN manifest AS m ON TRUE;
```

Truy vấn dùng tổng hợp nên **vẫn trả một dòng số liệu khi bảng staging rỗng**; nhưng nếu manifest không có, `expected_rows` là `NULL` và không thể kết luận đã nhận đủ. Nếu có nhiều manifest trùng `batch_id`, phép `JOIN` có thể nhân số dòng kết quả: cần ràng buộc unique hoặc kiểm tra nguồn manifest trước khi dựa vào phép đo.

`raw_arrival_ratio > 1` **không** có nghĩa coverage hơn 100%; đó là tín hiệu số nhận vượt kỳ vọng, có thể do bản ghi trùng hoặc manifest sai. Cần so tập khóa nguồn. `COUNT(*)` không chứng minh đầy đủ khi cùng một khóa đến hai lần và một khóa khác vắng mặt.

### 8.3. Kiểm khóa và phần dữ liệu không đủ bằng chứng

```sql
SELECT
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_order_id_rows,
    COUNT(DISTINCT NULLIF(BTRIM(order_id), ''))
        AS known_distinct_orders,
    COUNT(*) FILTER (WHERE is_guest IS NULL)
        AS unknown_guest_classification_rows,
    COUNT(*) FILTER (WHERE total_amount_minor IS NULL)
        AS missing_amount_rows
FROM stg_orders
WHERE batch_id = :batch_id;
```

`COUNT(DISTINCT ...)` bỏ qua `NULL`; vì vậy hai phép đếm **khóa khác nhau** và **khóa thiếu** phải đi cùng nhau. Để tìm bản ghi trùng thật, dùng `GROUP BY` theo khóa trong **grain đã xác nhận**. Nếu `stg_orders` là event log chứa nhiều lần thay đổi một đơn, không thể áp quy tắc khóa của snapshot vào đó.

### 8.4. Đo chi phí thực thi

Với PostgreSQL, có thể **ước lượng kế hoạch** mà chưa chạy câu truy vấn:

```sql
EXPLAIN
SELECT order_id, COUNT(*)
FROM stg_orders
WHERE batch_id = :batch_id
GROUP BY order_id
HAVING COUNT(*) > 1;
```

`EXPLAIN (ANALYZE, BUFFERS)` thực sự **chạy** câu truy vấn và thu thập thời gian/buffer; chỉ dùng khi môi trường và tải cho phép. Có thể ghi thời gian ứng dụng, số dòng quét, bytes từ hệ thống kho và telemetry riêng để so chi phí theo batch. Kế hoạch ước lượng không thay cho số đo runtime; so sánh phải cố định phạm vi dữ liệu, chỉ mục, cấu hình và mức tải.

## 9. Java 17: mô hình hóa phép đo và mẫu số

Đoạn mã dưới đây tổng hợp kết quả **của một rule trên một batch**. Không được trộn nhiều rule vào cùng danh sách rồi coi mỗi mục là một bản ghi khác nhau.

```java
import java.util.List;
import java.util.Objects;

public final class MeasurementSummary {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Summary(
        long observedRows,
        Long expectedRows,
        long passRows,
        long failRows,
        long insufficientRows,
        long notApplicableRows,
        Double arrivalRatio,
        Double decisionCoverage,
        Double failLowerBound,
        Double failUpperBound
    ) {}

    public static Summary summarize(
        List<Outcome> outcomes, Long expectedRows
    ) {
        Objects.requireNonNull(outcomes, "outcomes");
        if (expectedRows != null && expectedRows < 0) {
            throw new IllegalArgumentException(
                "expectedRows must not be negative"
            );
        }

        long pass = 0, fail = 0, unknown = 0, excluded = 0;
        for (Outcome outcome : outcomes) {
            Objects.requireNonNull(outcome, "outcome");
            switch (outcome) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case INSUFFICIENT_DATA -> unknown++;
                case NOT_APPLICABLE -> excluded++;
            }
        }
        long observed = outcomes.size();
        long candidates = pass + fail + unknown;
        long decided = pass + fail;

        Double arrival = ratio(observed, expectedRows);
        Double coverage = ratio(decided, candidates);
        Double lowerBound = ratio(fail, candidates);
        Double upperBound = ratio(fail + unknown, candidates);
        return new Summary(
            observed, expectedRows, pass, fail, unknown, excluded,
            arrival, coverage, lowerBound, upperBound
        );
    }

    private static Double ratio(long numerator, Long denominator) {
        if (denominator == null || denominator == 0L) return null;
        return (double) numerator / denominator;
    }
}
```

Trong ứng dụng thật cần lưu `batch_id`, `rule_version`, `execution_status`, thời điểm và nguồn chứng cứ ở **metadata của run**. Java trả `null` cho một tỷ lệ **không xác định**; không biến thành `0.0` để tránh hiểu nhầm. Nếu `arrivalRatio > 1`, phải kiểm số lượng và khóa trùng thay vì tự cắt tỷ lệ còn 100%.

Ví dụ Java này **không tự đo reliability** của bộ kiểm, không phát hiện thiếu dữ liệu ngoài batch và không tính chi phí hạ tầng. Nó biểu diễn đúng mẫu số ở cấp rule; các trục khác cần kết nối telemetry, manifest nguồn, nhãn đối chứng và chính sách vận hành.

## 10. Lấy mẫu: biết mức không chắc chắn trước khi giảm chi phí

Lấy mẫu giúp giảm chi phí **đối soát accuracy tốn kém** hoặc khám phá phân phối, nhưng phải phân biệt:

- **Khảo sát 100%:** có thể xác định chính xác số lỗi theo rule được chạy trên **toàn bộ tập đã chốt**; vẫn có thể sai ngữ nghĩa hoặc thiếu cả nguồn ngoài tập quan sát.
- **Khảo sát mẫu xác suất:** ước lượng tỷ lệ lỗi của một quần thể xác định, với sai số lấy mẫu; cần thiết kế chọn mẫu và tỷ lệ bao phủ nguồn phù hợp.
- **Khảo sát mẫu tiện lợi:** có ích để phát hiện vấn đề nhưng **không** đủ cơ sở dùng khoảng tin cậy chuẩn để suy rộng đại diện.

Ví dụ lấy ngẫu nhiên độc lập 400 đơn từ một quần thể rõ ràng và xác minh 8 đơn lỗi. Tỷ lệ lỗi quan sát là `8 / 400 = 2%`. Nếu các giả định của mô hình nhị thức gần đúng phù hợp, **khoảng Wilson hai phía 95%** xấp xỉ **1,0% đến 3,9%**, rộng hơn một con số 2% đơn lẻ. Khoảng này diễn tả **độ bất định do lấy mẫu**, không phải bảo đảm xác suất 95% rằng mọi bản ghi đều được kiểm đúng. Nếu lấy mẫu không ngẫu nhiên, dữ liệu có cụm tương quan mạnh hoặc nhãn đối chứng sai, cách diễn giải đó không còn đáng tin.

Không dùng mẫu nhỏ để “chứng minh”:

- Không có khóa trùng nào trong toàn bộ dữ liệu.
- Không có một bản ghi sai số tiền nghiêm trọng.
- Tất cả nguồn/tenant/giờ cao điểm đều đã được kiểm.

Để kiểm độ bao phủ của mẫu, nên báo **phần trăm tổng thể được chọn**, tỷ lệ theo nguồn, trạng thái, khoảng thời gian và nhóm rủi ro. Có thể lấy mẫu phân tầng để quan sát nhóm hiếm; khi ước lượng tỷ lệ toàn quần thể, phải áp trọng số thiết kế thích hợp.

## 11. Tích hợp vào pipeline và giám sát

```mermaid
flowchart TD
    A["Manifest / kỳ vọng từ nguồn"] --> B["Ingest và xác nhận watermark"]
    B --> C["Profiling: dòng, null, khóa trùng, phân phối"]
    C --> D["Chạy rule SQL / Java với version cố định"]
    D --> E["Lưu PASS / FAIL / INSUFFICIENT / N/A"]
    E --> F["Đo arrival, decision, rule coverage"]
    F --> G["Kiểm reliability: nguồn chuẩn, nhãn, tái lập"]
    G --> H["Đo runtime, bytes, API, triage cost"]
    H --> I{"Đáp ứng ngưỡng và ngân sách?"}
    I -->|Có| J["Phát hành / giám sát theo chính sách"]
    I -->|Không hoặc chưa đủ| K["Điều tra, chờ dữ liệu, tối ưu hoặc cách ly"]
    K --> D
```

Lưu một bản đo theo mỗi `run_id + dataset_version + rule_id + rule_version` (và `scope` khi cần). Ví dụ kết quả tổng hợp minh họa:

```yaml
run_id: "dq-20261210-1015"
dataset: "sales.orders_snapshot"
batch_id: "20261210-10"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
evaluation_time: "2026-12-10T10:15:00+07:00"
execution_status: "SUCCEEDED"
expected_rows: 10000
observed_rows: 9800
pass_rows: 9000
fail_rows: 100
insufficient_rows: 500
not_applicable_rows: 200
decision_coverage: 0.9479167
arrival_coverage: 0.98
reason_code: "REFERENCE_CLASSIFICATION_PENDING"
reference_watermark: "2026-12-10T10:00:00+07:00"
measurement:
  runtime_ms: null       # Chưa có số đo, bổ sung từ telemetry thực tế
  bytes_scanned: null    # Chưa có số đo, tuyệt đối không tự điền 0
  api_calls: null
owner: "data-quality-platform"
```

**Lưu ý:** đây là schema ví dụ, không phải chuẩn trao đổi bắt buộc. Các trường telemetry chưa có số đo được ghi `null` hoặc để trống, thay vì dùng 0 khiến người đọc tưởng phép đo không tốn tài nguyên. Nên lưu loại đơn vị và nguồn telemetry cho mọi chỉ số chi phí.

### 11.1. Dashboard nên hiển thị gì?

| Mảng | Chỉ số chính | Ngưỡng/cảnh báo ví dụ |
| --- | --- | --- |
| **Tin cậy** | Phiên bản rule/nguồn chuẩn, precision/recall trên tập gán nhãn, lần đối soát thành công, số lỗi job, tỷ lệ tái lập | Cảnh báo khi đổi nghĩa mà chưa thay rule, watermark nguồn đối soát chậm |
| **Bao phủ** | Expected vs observed, đủ dòng/khóa, `PASS/FAIL/U/N/A`, coverage theo nguồn và thời gian | Cảnh báo khi thiếu batch, coverage dưới mức quy định hoặc nhóm chưa xác định tăng |
| **Chi phí** | P95 runtime, bytes scanned, API calls, lưu trữ, giờ triage và độ trễ phát hành | Cảnh báo khi chi phí/lượt hoặc thời gian kiểm vượt ngân sách |
| **Tác động** | Lỗi đã xác nhận theo sáu chiều chất lượng, số đơn/tiền ảnh hưởng, tuổi lỗi, khả năng backfill | Phân cấp chặn/cảnh báo dựa trên rủi ro, có chủ sở hữu xử lý |

Ngưỡng cần tùy theo mức trọng yếu. Rule kiểm tổng tiền phục vụ báo cáo tài chính có thể yêu cầu mức reliability/coverage khác rule kiểm phân phối số lượng phục vụ cảnh báo sớm. Ghi rõ **ngưỡng theo phiên bản hợp đồng**, không đưa ngưỡng ví dụ vào mọi pipeline.

### 11.2. Khi phép đo không đạt ba trục

- **Độ tin cậy thấp:** kiểm lại định nghĩa nghiệp vụ, test trên tình huống biên, so nguồn chuẩn, sửa mapping hoặc thuật toán; không “sửa” dữ liệu chỉ để test đúng.
- **Độ bao phủ thấp:** truy tìm batch/partition thiếu, watermark lùi, lỗi quyền truy cập và điều kiện lọc; đánh giá lại khi nguồn đủ, không tự coi phần chưa đến là đạt.
- **Chi phí quá cao:** tối ưu partition, incremental state, giữ chỉ số tổng hợp, giảm gọi tham chiếu trùng, thay tần suất với rule ít rủi ro hơn; đo lại recall/coverage trước khi chấp nhận đánh đổi.
- **Thiếu chứng cứ hoặc job lỗi:** ghi `INSUFFICIENT_DATA` ở phép kiểm bị ảnh hưởng cùng `execution_status`/lý do; giao người chịu trách nhiệm và thời điểm đánh giá lại.

Trong mọi trường hợp, giữ **dấu vết bản ghi lỗi, mẫu số và lịch sử đánh giá**. Việc chỉ giữ tỷ lệ đẹp nhất của ngày rồi xóa lỗi cũ sẽ khiến điều tra và đối soát gần như không thể tái lập.

## 12. Bài thực hành

### Bài 1 — Tính coverage và xác định điều chưa biết

Một đợt dữ liệu có manifest kỳ vọng 20.000 đơn, nhưng mới nhận 19.000. Rule có `PASS = 17.500`, `FAIL = 200`, `INSUFFICIENT_DATA = 900`, `NOT_APPLICABLE = 400`.

**Yêu cầu:** Tính arrival coverage, candidate rows, decision coverage, tỷ lệ lỗi đã xác nhận và cận trên lỗi của nhóm ứng viên. Có thể tuyên bố “99% dữ liệu toàn nguồn đạt” không?

**Đáp án:**

```text
arrival_coverage  = 19,000 / 20,000 = 95%
candidate_rows    = 17,500 + 200 + 900 = 18,600
decided_rows      = 17,500 + 200 = 17,700
decision_coverage = 17,700 / 18,600 ≈ 95.16%
confirmed_fail_rate_on_candidates = 200 / 18,600 ≈ 1.08%
upper_failure_bound = 1,100 / 18,600 ≈ 5.91%
```

Không thể kết luận về toàn bộ 20.000 đơn: **1.000 đơn chưa tới**, 900 đơn đã nhận **chưa có đủ bằng chứng**, và 400 đơn **không thuộc phạm vi rule**. Phải công bố các nhóm riêng và kiểm manifest/khóa để chắc chắn việc đếm 19.000 không gồm bản ghi trùng.

### Bài 2 — Đánh giá reliability của bộ phát hiện

Bộ kiểm có `TP=45`, `FP=15`, `FN=5`, `TN=435` trên tập đã gán nhãn.

**Yêu cầu:** Tính precision, recall, specificity. Có thể dùng các chỉ số này để kết luận rằng 90% dữ liệu toàn doanh nghiệp có chất lượng không?

**Đáp án:** Precision `45/60=75%`; recall `45/50=90%`; specificity `435/450≈96,67%`. Không thể suy ra tỷ lệ chất lượng toàn doanh nghiệp từ ba chỉ số này: chúng đo chất lượng của **bộ phát hiện** trên tập đối chứng, còn muốn ước lượng tỷ lệ lỗi trong quần thể phải có thiết kế chọn mẫu/nhãn phù hợp và phạm vi nguồn đầy đủ.

### Bài 3 — So sánh chi phí hai phương án

Phương án A quét toàn bảng `150 GB` mỗi giờ. Phương án B kiểm incremental `10 GB` mỗi giờ và quét toàn bộ `150 GB` một lần mỗi ngày.

**Yêu cầu:** Tính tổng dung lượng quét dự kiến trong 24 giờ, nếu mỗi lần quét có khối lượng như nêu. Nêu hai kiểm soát cần có trước khi chuyển sang B.

**Đáp án:** A: `150 × 24 = 3.600 GB/ngày`. B: `10 × 24 + 150 = 390 GB/ngày`. B giảm `3.210 GB` khối lượng quét dự kiến, nhưng phải quản lý **late-arriving records/replay/backfill** và chứng minh tính **đầy đủ/duy nhất xuyên batch** bằng kiểm toàn phần hoặc state/unique constraint đúng phạm vi. Chi phí thực tế còn phụ thuộc hệ thống lưu trữ và workload.

### Bài 4 — Viết rule chất lượng có thể đánh giá

Thiết kế kiểm tra `PAID` của đơn hàng phải khớp trạng thái `CAPTURED` ở hệ thống thanh toán:

1. Xác định grain của đơn và bản ghi thanh toán; xử lý những đơn không đi qua cổng thanh toán này.
2. Chốt mốc thời gian `as_of`, watermark nguồn và thời gian chờ trước đối soát.
3. Viết phân loại `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` có mã lý do.
4. Chỉ ra cách đo precision/recall từ tập sự kiện đã xác minh mà không chỉ chọn những dòng bị cảnh báo.
5. Đề xuất frequency, coverage tối thiểu, cách giảm chi phí API và thời điểm chạy full reconciliation.

**Hướng chấm:** Một trạng thái `PAID` chưa thấy `CAPTURED` **không tự động là `FAIL`** nếu watermark chưa đủ hoặc thanh toán thuộc luồng hợp lệ khác. Khi cùng ngữ nghĩa, cùng kỳ đối soát, nguồn đã đầy đủ và loại trừ đúng ngoại lệ, sai khác được xác nhận có thể là `FAIL`. Kết quả phải lưu điều kiện và bằng chứng đi kèm.

### Bài 5 — Chọn kết luận đúng

| Nhận định | Đúng/Sai | Lý do |
| --- | --- | --- |
| “Một phép đo chạy 100% dòng thì chắc chắn đáng tin.” | **Sai** | Coverage kỹ thuật không bảo đảm đúng ngữ nghĩa hay nguồn chuẩn. |
| “Bộ kiểm có precision 99% nghĩa là 99% dữ liệu không lỗi.” | **Sai** | Precision đo tỷ lệ cảnh báo đúng, không phải tỷ lệ dữ liệu đạt. |
| “Không có manifest hoặc số lượng nguồn kỳ vọng thì vẫn báo arrival coverage = 100% được.” | **Sai** | Thiếu mẫu số độc lập; chưa đủ dữ liệu đánh giá độ bao phủ tiếp nhận. |
| “Có thể dùng lấy mẫu để ưu tiên phân tích lỗi tốn kém.” | **Đúng** | Cần mô tả phương pháp mẫu, sai số, phạm vi và giới hạn suy rộng. |
| “Tỷ lệ kiểm chạy thành công là một chỉ số reliability vận hành.” | **Đúng** | Nhưng phải tách khỏi chất lượng dữ liệu và độ đúng rule. |
| “Cần tính công xử lý cảnh báo sai và hậu quả lỗi lọt vào chi phí đo.” | **Đúng** | Đây là chi phí quyết định quan trọng, thường lớn hơn compute. |

## 13. Ghi nhớ

- **Độ tin cậy** hỏi phép đo có **đúng ngữ nghĩa, đúng triển khai, đủ bằng chứng và có thể tái lập** không. Precision/recall khi có tập gán nhãn giúp đánh giá bộ phát hiện, không thay cho tỷ lệ dữ liệu đúng.
- **Độ bao phủ** hỏi đã quan sát và kết luận được **bao nhiêu trên đúng tập cần kiểm**. Báo riêng dữ liệu kỳ vọng, đã nhận, ngoài phạm vi, chưa đủ bằng chứng, đã kết luận và các lỗ hổng theo nguồn/thời gian.
- **Chi phí** gồm tài nguyên, độ trễ, đối soát, vận hành, cảnh báo sai và lỗi bị bỏ lọt. Tối ưu phải gắn với yêu cầu nghiệp vụ và rủi ro.
- Một phép đo phục vụ DATA_QUALITY phải kết hợp **profiling, rule SQL/Java, nguồn chuẩn, mẫu số, ngưỡng, xử lý bản ghi lỗi và giám sát pipeline**. Khi chưa đủ chứng cứ, báo rõ `INSUFFICIENT_DATA` và lên lịch đánh giá lại.
