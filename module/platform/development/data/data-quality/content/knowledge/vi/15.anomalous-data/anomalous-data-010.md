# Quyết định cảnh báo, cách ly hay giữ lại dữ liệu bất thường

> **Chương:** Dữ liệu bất thường  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Phân biệt *tín hiệu bất thường* với *bằng chứng dữ liệu sai*, thiết kế chính sách chọn **giữ lại (KEEP)**, **cảnh báo (ALERT)** hoặc **cách ly (QUARANTINE)** theo bối cảnh và tác động, bảo toàn dữ liệu gốc, theo dõi các quyết định bằng SQL PostgreSQL/Java 17, đánh giá báo sai–bỏ sót và kiểm soát pipeline có thể phát lại.

## 1. Một bản ghi bất thường có nên bị chặn không?

Lúc 10:00, hệ thống bán hàng nhận sáu đơn:

| Đơn | Giá trị | Tín hiệu detector | Bằng chứng khác | Tình huống |
| --- | ---: | --- | --- | --- |
| `O101` | 800.000 VND | Bình thường | Các quy tắc bắt buộc đạt. | Giao dịch thông thường. |
| `O102` | 480.000.000 VND | Rất bất thường | Khách doanh nghiệp đã xác minh đặt hàng số lượng lớn. | Giá trị rất lớn nhưng có thể đúng. |
| `O103` | -50.000 VND | Detector không cảnh báo | Quy tắc `amount >= 0` bắt buộc bị vi phạm đối với loại đơn này. | Sai rõ theo hợp đồng, dù không bị detector phát hiện. |
| `O104` | 72.000.000 VND | Cao hơn chuẩn cùng nhóm | Chưa có chứng từ đối soát; báo cáo vận hành chưa chốt. | Cần kiểm thêm, chưa chứng minh sai. |
| `O105` | 18.000.000 VND | Rất bất thường | Thuộc luồng tính hoa hồng nhạy cảm, chưa xác minh nguồn. | Có thể phải tạm cách ly để tránh tác động sai. |
| `O106` | 1.100.000 VND | Chưa tính được điểm | Bảng baseline nguồn đang nạp dở. | Thiếu bằng chứng, không phải tự động `PASS`. |

**Nếu cách xử lý là “mọi điểm cao đều loại bỏ”, `O102` bị mất dù có thể hoàn toàn chính xác. Nếu cách xử lý là “chỉ chặn điểm cao”, `O103` sai hợp đồng lại lọt qua.** Vấn đề không nằm ở việc tìm một ngưỡng điểm số duy nhất, mà ở chính sách kết hợp **quy tắc nghiệp vụ, bằng chứng nguồn, rủi ro và mức sẵn sàng của pipeline**.

Ba hành động có ý nghĩa khác nhau:

- **KEEP:** cho đi tiếp theo chính sách; có thể lưu tín hiệu giám sát mà không phát cảnh báo vận hành.
- **ALERT:** cho đi tiếp **có gắn nhãn và cảnh báo**, theo dõi/điều tra nhưng chưa ngăn xuất bản theo chính sách. Không có nghĩa dữ liệu đã được chứng minh chính xác.
- **QUARANTINE:** giữ dữ liệu trong vùng kiểm soát, **không xuất bản vào các đích bị chặn**, điều tra và kiểm tra lại trước khi giải phóng. Đây không phải là xóa dữ liệu hoặc mặc nhiên xác nhận bản ghi sai.

**Nguyên tắc:** hành động xử lý là quyết định **quản trị rủi ro**, còn nhãn chất lượng là kết quả **đánh giá có bằng chứng**. Hai thứ phải được lưu riêng.

## 2. Bất thường, lỗi dữ liệu và ngoại lệ nghiệp vụ

### 2.1. Dữ liệu bất thường là một tín hiệu

*Anomaly* có thể là một điểm dữ liệu khác xa các quan sát cùng ngữ cảnh, một chuỗi sự kiện đổi hành vi đột ngột, một mẫu hiếm, hoặc một tổ hợp trường bất thường. Nó có thể xuất phát từ:

1. **Sự kiện thật hiếm:** đơn doanh nghiệp giá trị lớn, đợt bán hàng cao điểm, lưu lượng tăng do chiến dịch.
2. **Thay đổi nghiệp vụ hợp lệ:** thay bảng giá, mở chi nhánh, sản phẩm mới, thay lịch batch.
3. **Lỗi kỹ thuật:** nhân nhầm đơn vị `G` thành `KG`, timezone sai, replay nhiều lần, mất bản ghi, schema đổi.
4. **Sai thực tế:** số tiền giao dịch không khớp chứng từ, ghi sai khách/đơn, số lượng không đúng nguồn chuẩn.
5. **Thiếu dữ liệu ngữ cảnh:** baseline chỉ gồm khách bán lẻ, nhưng đem dùng cho khách doanh nghiệp.

Một detector **không có quyền tự suy từ “hiếm” thành “sai”**. Ngay cả detector có precision cao cũng có báo sai và bỏ sót.

### 2.2. Những phép kiểm độc lập

| Phép kiểm | Câu hỏi | Kết quả không được suy diễn |
| --- | --- | --- |
| **Validity** | Giá trị có nằm trong miền/định dạng/phạm vi cho phép? | Hợp lệ về domain chưa chắc đúng thực tế. |
| **Completeness** | Các trường, record/partition kỳ vọng có đủ? | Những dòng đã nhận đủ trường chưa chứng minh không mất batch. |
| **Accuracy** | Có khớp thực tế/nguồn đối chứng đã xác minh? | Tín hiệu thống kê không thay thế ground truth. |
| **Consistency** | Các biểu diễn/hệ thống có mâu thuẫn không? | Mâu thuẫn có thể do snapshot, timezone hoặc ngữ nghĩa khác. |
| **Uniqueness** | Có lặp theo khóa/grain cho phép không? | Nhiều delivery của một event không nhất thiết là nhiều giao dịch thật. |
| **Timeliness** | Có đến và publish đúng thời hạn không? | `MAX(ingested_at)` mới chưa chắc mọi nhóm đã đến đủ. |
| **Anomaly detection** | Dòng/nhóm khác thường so với baseline như thế nào? | Không phải bằng chứng cuối cùng về lỗi. |

Một dòng có thể `PASS` validity nhưng `SUSPECT` theo anomaly detector; một dòng có `FAIL` validity dù điểm anomaly thấp. Nên ghi **các rule IDs riêng**, không tạo một nhãn duy nhất “bad data” rồi làm mất nguyên nhân.

### 2.3. Ngoại lệ nghiệp vụ hợp lệ

Đơn 480 triệu VND có thể là giao dịch hiếm nhưng đúng chính sách B2B. Sau khi có hợp đồng/chứng từ đã xác minh, tình huống có thể được ghi `VERIFIED_LEGITIMATE_OUTLIER`. Hành động có thể là **KEEP**, đồng thời vẫn giữ tín hiệu phục vụ giám sát detector và cập nhật baseline **sau khi owner duyệt**.

Không tự tăng ngưỡng vì gặp một outlier: điều đó có thể che những lỗi thật trong tương lai.

## 3. Xác định đối tượng và thời điểm quyết định

**Một quyết định áp dụng cho đối tượng nào?**

- **Record/event:** một đơn, một lần đo nhiệt độ, một giao dịch.
- **Nhóm nghiệp vụ:** nguồn thanh toán, khách hàng doanh nghiệp, tenant, loại thiết bị.
- **Batch/partition:** toàn bộ kỳ ngày, giờ, tập dữ liệu đã chốt.
- **Bảng/snapshot:** phiên bản dữ liệu sắp phát hành.

Không tự coi một row bất thường là lý do cách ly cả bảng; cũng không cho cả batch qua chỉ vì phần lớn dòng bình thường.

### 3.1. Những mốc thời gian cần giữ

| Trường | Ý nghĩa |
| --- | --- |
| `event_at` | Sự kiện nghiệp vụ thực sự xảy ra khi nào. |
| `ingested_at` | Pipeline nhận bản ghi khi nào. |
| `scored_at` | Detector tính điểm khi nào, dựa trên baseline nào. |
| `evaluated_at` | Mốc đánh giá DQ cố định của lần chạy. |
| `reference_watermark` | Nguồn/bảng đối chứng đã bao phủ tới mốc nào. |
| `decision_at` | Chính sách quyết định KEEP/ALERT/QUARANTINE khi nào. |
| `review_due_at` | Hạn người/nguồn xử lý trường hợp chờ. |
| `released_at` | Bản ghi cách ly được phép đi tiếp khi nào, theo quyết định nào. |

Một điểm tính bằng baseline tuần trước có thể không còn phù hợp khi nguồn đổi mô hình bán hàng. Một đối soát lúc 09:00 có thể chưa thấy chứng từ mà 09:05 đã tới. Khi đánh giá lại, giữ **bản kết luận cũ**, ghi phiên bản và chứng cứ mới thay vì xóa lịch sử.

### 3.2. Quyết định trước hay sau khi publish?

- **Pre-ingest/staging:** chưa cho bản ghi vào tầng curated nếu vi phạm hard rule hoặc rủi ro không thể chấp nhận.
- **Pre-publish:** giữ raw, tính điểm và gate từng nhóm/partition theo policy.
- **Post-publish:** anomaly được phát hiện sau khi người tiêu dùng đã xem dữ liệu; cần cảnh báo, đánh giá tác động, sửa/restate output.
- **Online low-latency:** có hạn thời gian rất ngắn; không thể chờ review thủ công vô hạn. Cần quy định fallback khi thiếu mô hình/nguồn tham chiếu.

Hành động phụ thuộc **thời điểm thực thi**. “QUARANTINE” trước publish khác với việc **thu hồi/cải chính** dữ liệu đã phát ra.

## 4. Thiết kế ba hành động với hậu quả rõ ràng

| Hành động | Dữ liệu gốc | Tầng curated/consumer | Điều tra và dấu vết |
| --- | --- | --- | --- |
| **KEEP** | Giữ nguyên raw và lineage. | Được đưa qua theo hợp đồng, chưa có lý do bắt buộc chặn. | Lưu detector/model/policy version, chứng cứ và lý do giữ nếu là outlier. |
| **ALERT** | Giữ nguyên raw. | Có thể tiếp tục, nhưng phải **gắn trạng thái/cảnh báo** hoặc caveat nếu output chưa được xác minh. | Tạo signal/ticket theo ngưỡng, owner, hạn kiểm; có thể mở đường sửa sau publish. |
| **QUARANTINE** | Giữ nguyên raw, không xóa payload. | Không đi vào đích **được policy quy định phải chặn**; các consumer khác phải biết trạng thái. | Lưu cause, snapshot, phiên bản, review/appeal, TTL, recheck và quyết định giải phóng/hủy. |

**ALERT không có nghĩa “mọi consumer cứ dùng mà không biết”.** Nếu một dashboard có dữ liệu cảnh báo, cần phân biệt `PROVISIONAL`, `VERIFIED` hoặc lớp dữ liệu liên quan. Với báo cáo tài chính, quyết định cho phép dùng tạm phải được owner phê duyệt rõ; không lấy mức xử lý thấp của một luồng thử nghiệm làm mặc định cho luồng nhạy cảm.

### 4.1. KEEP không phải “không kiểm”

KEEP phù hợp khi:

- Bản ghi đã được xác minh đúng, dù score bất thường cao.
- Tín hiệu yếu, các hard rules đạt, nguồn/score đã đủ và rủi ro được chính sách chấp nhận.
- Không có anomaly đáng kể, chứng cứ yêu cầu đã đủ và không có rule khác buộc chặn.
- Một rule anomaly không áp dụng cho nhóm được miễn rõ ràng; các rule chất lượng khác vẫn được kiểm.

Một bản ghi có thể được `KEEP` nhưng vẫn lưu `anomaly_score` để phục vụ thống kê FP và giám sát phân phối.

### 4.2. ALERT là con đường có điều kiện

ALERT phù hợp khi:

- Điểm bất thường vượt ngưỡng cảnh báo nhưng **chưa có bằng chứng sai** và tác động cho phép xử lý sau.
- Phân phối có drift; cần điều tra quy tắc/baseline thay vì chặn mọi dòng.
- Chưa đủ bằng chứng để kết luận một rule, nhưng policy cho phép phát hành tạm **có nhãn** và theo dõi.
- Một nhóm ghi nhận nhiều tín hiệu bất thường nhưng chưa đủ mức rủi ro để chặn toàn bộ.

ALERT nên tạo **alert có thể hành động**: dataset, nhóm, rule/model version, score, mốc thời gian, owner, severity, sample/evidence ref và deadline. Tránh gửi thông báo rời rạc cho mỗi delivery retry nếu cùng một sự cố.

### 4.3. QUARANTINE là vùng kiểm soát, không phải thùng rác

QUARANTINE phù hợp khi:

- Có **hard rule FAIL được xác minh** và output không được phép chứa dữ liệu vi phạm.
- Có bằng chứng đối soát độc lập cho thấy dữ liệu sai thực tế hoặc liên kết sai.
- Một tín hiệu bất thường mạnh trên luồng rủi ro cao được **chính sách chặn tạm đã phê duyệt** cho phép.
- Dữ liệu/bằng chứng cần thiết không sẵn sàng trước publish trên luồng bắt buộc phải fail-closed.

Cách ly phải có **thời hạn, owner và đường phục hồi**. Không âm thầm để bản ghi ở quarantine mãi mãi, cũng không tự giải phóng khi timeout nếu chưa đạt điều kiện.

### 4.4. Một quyết định còn có **phạm vi hành động**

Nếu `O105` bị cách ly vì dùng cho tính hoa hồng, chính sách có thể chặn **commission mart** nhưng cho phép giữ record trong raw để điều tra. Đừng hiểu `QUARANTINE` là xóa khỏi **mọi** tầng dữ liệu. Ghi rõ:

```text
action = QUARANTINE
blocked_destinations = ["commission_mart", "finance_close"]
allowed_destinations = ["raw_audit", "dq_investigation"]
```

Các destination trên chỉ là ví dụ. Ở hệ thống thực, danh sách này phải được owner phê duyệt và kiểm quyền truy cập.

## 5. Tách kết luận chất lượng khỏi hành động vận hành

### 5.1. Hai trục độc lập

**Trục đánh giá chất lượng theo từng rule:**

- `PASS`: rule đã kiểm đủ điều kiện và đạt.
- `FAIL`: đã có bằng chứng vi phạm rule.
- `INSUFFICIENT_DATA`: chưa có đầu vào/đối chứng/ngữ cảnh đủ để kết luận.
- `NOT_APPLICABLE`: rule được miễn theo điều kiện áp dụng đã chứng minh.

**Trục tín hiệu detector:**

- `FLAGGED`: điểm/điều kiện phát hiện bất thường.
- `NOT_FLAGGED`: đã chấm điểm nhưng không vượt ngưỡng.
- `NOT_SCORED`: chưa có kết quả có thể dùng; tách lỗi kỹ thuật và không có dữ liệu.

**Trục hành động:**

- `KEEP`, `ALERT`, `QUARANTINE`.

Ví dụ `FLAGGED` + `PASS` accuracy (đã xác minh đúng) có thể `KEEP`. Ngược lại, `NOT_FLAGGED` + `FAIL` validity bắt buộc có thể `QUARANTINE`. `INSUFFICIENT_DATA` cần policy riêng theo rủi ro, không tự biến thành `PASS`.

### 5.2. Ma trận quyết định minh họa

| Hard rules | Accuracy evidence | Detector | Nguy cơ/Policy | Hành động gợi ý |
| --- | --- | --- | --- | --- |
| `PASS` | Đã xác minh đúng | Score cao | Bất kỳ, không có rule chặn khác | **KEEP**, ghi `VERIFIED_LEGITIMATE_OUTLIER`. |
| `FAIL` bắt buộc | Bất kỳ | Score thấp/cao | Đích không chấp nhận lỗi | **QUARANTINE**. |
| `PASS` | Đã xác minh sai | Bất kỳ | Lỗi accuracy có chứng cứ | **QUARANTINE**. |
| `PASS` | Chưa xác minh | Score vừa/cao | Luồng vận hành cho phép phát tạm | **ALERT** kèm caveat. |
| `PASS` | Chưa xác minh | Score rất cao | Luồng tài chính có policy chặn đã duyệt, reference/score sẵn sàng | **QUARANTINE tạm**, *không gán FAIL accuracy*. |
| `INSUFFICIENT_DATA` | Chưa rõ | Score bất kỳ hoặc không có | High risk, fail-closed | **QUARANTINE** chờ bằng chứng. |
| `INSUFFICIENT_DATA` | Chưa rõ | Không scored | Luồng ít rủi ro, có nhãn tạm | **ALERT** và recheck. |
| `PASS` | Chưa xác minh sai | Không flagged | Đủ evidence/policy, rủi ro chấp nhận được | **KEEP**. |

Ma trận chỉ là **chính sách ví dụ**, không phải tiêu chuẩn bắt buộc cho mọi ngành. Đặt ngưỡng và trách nhiệm từ risk assessment, chi phí báo sai/bỏ sót và hợp đồng tiêu thụ. Một hệ thống có thể thêm `MANUAL_HOLD` như trạng thái quy trình, nhưng ở bài này nó được mô hình hóa bằng `QUARANTINE` + `review_status`.

### 5.3. Khi nào chưa đủ bằng chứng?

- Baseline thiếu dữ liệu hoặc bị lệch nhóm; chưa biết score có hợp lệ.
- Dữ liệu tham chiếu/manifest chưa chốt; chưa thể xác nhận giao dịch có thật.
- Số tiền có thể đã chuyển đổi sai đơn vị; chưa biết `VND` hay `USD`.
- Event time hoặc timezone thiếu; không chọn được cửa sổ so sánh.
- Detector chưa chạy do lỗi kỹ thuật; **execution status** phải ghi riêng.
- Reviewer chưa xác minh chứng từ dù mô hình cho điểm cao.

Trong các trường hợp này, **quyết định tạm thời** vẫn có thể cần thực hiện theo SLA, nhưng **quality outcome** phải giữ đúng là `INSUFFICIENT_DATA`. Không gọi dữ liệu sai chỉ vì hệ thống không kiểm được.

## 6. Bước bắt buộc: profiling và baseline đúng ngữ cảnh

### 6.1. So sánh trong nhóm phù hợp

Giá trị đơn hàng B2B vốn cao hơn bán lẻ. Một ngưỡng toàn bảng có thể báo sai hàng loạt trên B2B và bỏ sót đơn lạ ở một nhóm nhỏ.

Đặc tả baseline nên có:

| Thành phần | Ví dụ |
| --- | --- |
| **Grain** | Một đơn được xác nhận, không phải mỗi lần delivery retry. |
| **Các chiều nhóm** | `source_system, customer_segment, currency_code, region`. |
| **Thời gian** | 28 ngày cùng ngày trong tuần hoặc cửa sổ đã duyệt. |
| **Loại số liệu** | `amount_minor` đã chuẩn hóa tiền tệ, thuế/discount cùng nghĩa. |
| **Bộ mẫu** | Sự kiện đã được xác minh/có chất lượng đủ để đưa vào baseline. |
| **Ngưỡng tối thiểu** | Số mẫu, độ phân tán, độ bao phủ, tỷ lệ record chưa đánh giá. |
| **Phiên bản** | `baseline_version`, `model_version`, `policy_version`. |
| **Hạn sử dụng** | Mốc `baseline_valid_until`, drift/retraining policy. |

**Đừng dùng dữ liệu trong chính batch đang nghi ngờ để điều chỉnh baseline rồi tuyên bố batch không còn bất thường.** Đối với hệ thống online, cần cửa sổ huấn luyện và thời điểm chốt mô hình tách với tập cần đánh giá.

### 6.2. Ví dụ IQR để tạo tín hiệu

Với một nhóm có các giá trị lịch sử đã xác minh, tính:

```text
IQR = Q3 - Q1
lower_fence = Q1 - 1.5 * IQR
upper_fence = Q3 + 1.5 * IQR

Nếu value > upper_fence: FLAGGED_HIGH
Nếu value < lower_fence: FLAGGED_LOW
```

Đây là **quy tắc thống kê phát hiện ứng viên**, không phải quy tắc “giá trị vượt là sai”. Nếu `IQR=0`, số mẫu ít, nhiều giá trị trùng hoặc phân phối đa đỉnh, ngưỡng có thể không ổn định. Ghi `NOT_SCORED` khi không đủ điều kiện thay vì tùy tiện đặt fence bằng một giá trị gây báo sai.

### 6.3. Các kiểu anomaly khác

- **Point anomaly:** giá trị tiền/khối lượng của một record khác thường.
- **Contextual anomaly:** cùng giá trị nhưng bất thường theo giờ, phân khúc hoặc loại thiết bị.
- **Collective anomaly:** một chuỗi tín hiệu bình thường riêng lẻ nhưng tổng thể khác thường (hàng trăm giao dịch nhỏ trong một phút).
- **Change point/drift:** phân phối thay đổi sau release hoặc chuyển cấu hình.
- **Missingness anomaly:** nhóm/partition không xuất hiện; không thể phát hiện chỉ bằng row-level scorer.

Không thể dùng mỗi score cấp record để đánh giá **bảng hoàn toàn không đến**, **missing partition** hay **trì hoãn pipeline**. Cần manifest/expected groups, watermark và kiểm tính kịp thời riêng.

## 7. Đánh giá hậu quả để đặt ngưỡng hành động

Một quyết định không nên chỉ dựa vào `score >= 0.90`. Hãy phân tích:

1. **Khả năng bất thường là lỗi thật:** có bằng chứng/nhãn truth đã kiểm hay chỉ là heuristic?
2. **Tác động khi cho lọt (*miss cost*):** báo cáo tài chính sai, tính thưởng sai, vận hành bị ảnh hưởng.
3. **Tác động khi chặn nhầm (*false quarantine cost*):** mất doanh thu, chậm thanh toán, trì hoãn dịch vụ.
4. **Khả năng phục hồi:** có thể sửa và replay an toàn không, hay đã tạo hiệu ứng bên ngoài không thể tự đảo?
5. **Thời hạn nghiệp vụ:** còn thời gian đợi chứng từ/nguồn không?
6. **Mức tin cậy của detector:** model có được duyệt, phù hợp nhóm, không stale/drift?
7. **Độ lớn blast radius:** một record, nhóm doanh thu, một tenant hay toàn batch?
8. **Ngân sách quarantine/review:** số lượng và tốc độ xử lý có khả thi không?

### 7.1. Chi phí kỳ vọng của cảnh báo và cách ly

Với một trường hợp chưa xác minh, giả sử:

- `p_error`: xác suất đã **được hiệu chuẩn** rằng dữ liệu sai (không phải score tương đồng tùy ý).
- `C_allow_error`: chi phí cho lọt một lỗi.
- `C_block_correct`: chi phí chặn nhầm dữ liệu đúng.

Một mô hình đơn giản:

```text
expected_loss_allow = p_error * C_allow_error
expected_loss_block = (1 - p_error) * C_block_correct
                      + C_review_and_delay
```

Hành động cách ly có thể được cân nhắc nếu expected loss của chặn thấp hơn cho lọt, **nhưng** còn phải thỏa hard safety constraints, quyền hạn và fairness/điều kiện vận hành. **Nếu detector chưa hiệu chuẩn, `anomaly_score=0.95` không thể điền trực tiếp thành `p_error=0.95`.**

### 7.2. Thử ba ngưỡng mà không “đánh đồng xác suất”

Một chính sách giả định có thể đặt:

```text
alert_threshold      = 0.70
quarantine_threshold = 0.95
high_risk            = finance_close / commission
normal_risk          = operational_dashboard
```

- Điểm 0,80 của nhóm thường → **ALERT**, không block.
- Điểm 0,97 của nhóm high risk, model/baseline đã duyệt → **QUARANTINE** tạm.
- Điểm 0,97 nhưng đã có chứng từ xác minh giao dịch đúng → **KEEP**, gắn legitimate outlier.
- Điểm 0,10 nhưng hard rule sai rõ → **QUARANTINE**.
- Detector không scored ở nhóm high risk bắt buộc có score → **QUARANTINE** chờ recheck; ở nhóm ít rủi ro → **ALERT**.

Ngưỡng 0,70/0,95 **chỉ là ví dụ học thuật**. Cần chọn bằng dữ liệu nhãn, chi phí và kiểm hậu quả theo từng nhóm. Không áp threshold từ một model sang model khác khi scale/semantics không giống nhau.

### 7.3. Mức rủi ro phải được phê duyệt trước

Không cho một worker tự suy `risk_tier=LOW` vì muốn giảm số cách ly. Risk tier và quyền phát hành phải lấy từ chính sách đã duyệt, có owner và phiên bản. Nếu chính sách không sẵn sàng, luồng quan trọng có thể **fail-closed**, nhưng phải có giám sát để tránh nghẽn vô hạn; luồng khác có thể alert theo phương án dự phòng đã chấp thuận.

## 8. Quy trình quyết định theo thứ tự ưu tiên

```mermaid
flowchart TD
    A["Raw record + source policy + evidence"] --> B{"Policy/scope/mandatory inputs hợp lệ?"}
    B -->|Không| C["HOLD theo fallback: high risk quarantine, còn lại alert"]
    B -->|Có| D{"Hard rule FAIL hoặc verified incorrect?"}
    D -->|Có| E["QUARANTINE: confirmed rule breach"]
    D -->|Không| F{"Hard rule chưa kết luận?"}
    F -->|Có| C
    F -->|Không| G{"Verified correct có chứng cứ?"}
    G -->|Có| H["KEEP + monitor legitimate outlier"]
    G -->|Không| I{"Model/baseline/score ready, đúng version?"}
    I -->|Không| C
    I -->|Có| J{"Score >= quarantine threshold, high risk?"}
    J -->|Có| K["QUARANTINE tạm, chờ review"]
    J -->|Không| L{"Score >= alert threshold?"}
    L -->|Có| M["ALERT + label provisional"]
    L -->|Không| N["KEEP"]
    E --> O["Decision ledger + outbox + review"]
    K --> O
    C --> O
    M --> O
    H --> O
    N --> O
```

**Thứ tự đặc biệt quan trọng:** một hard rule `FAIL` không được bị bỏ qua chỉ vì điểm anomaly thấp; một outlier có bằng chứng đúng không bị chặn chỉ vì score cao, trừ khi có **rule bắt buộc khác** độc lập.

### 8.1. Hard rule là gì?

Ví dụ: với `SALE` thông thường, số tiền phải không âm, currency nằm trong tập cho phép, khóa đơn bắt buộc. Nếu đối tượng là `REFUND`, số tiền âm có thể hợp lệ; rule cần **điều kiện áp dụng** thay vì cấm âm trên mọi dòng.

Phải tách:

- `hard_rule_outcome = FAIL`: đã chứng minh vi phạm theo policy có hiệu lực.
- `hard_rule_outcome = INSUFFICIENT_DATA`: thiếu currency, order type hoặc catalog để xét.
- `hard_rule_outcome = NOT_APPLICABLE`: dòng có bằng chứng ngoài phạm vi rule.

Không đổi `INSUFFICIENT_DATA` thành `FAIL` chỉ để chọn quarantine; hành động có thể quarantine **do policy fail-closed** trong khi bằng chứng quality vẫn chưa đủ.

### 8.2. Khi nào quarantine theo score là tạm thời?

Nếu score cực cao nhưng chưa có ground truth, ghi:

```text
action           = QUARANTINE
action_reason    = HIGH_RISK_ANOMALY_PENDING_VERIFICATION
accuracy_outcome = INSUFFICIENT_DATA
anomaly_state    = FLAGGED
review_status    = PENDING
```

Không ghi `accuracy_outcome=FAIL` chỉ vì cách ly. Khi có chứng từ, kết quả có thể chuyển thành `PASS` accuracy và phát hành; đồng thời giữ lịch sử quarantine để đánh giá false positive.

### 8.3. Quyết định theo batch: đừng chỉ nhìn số lượng

Nếu một batch 10.000 dòng có 100 dòng score cao, có thể cách ly 100 dòng và publish 9.900 khi hợp đồng cho phép **partial publish**. Nhưng nếu 100 dòng liên quan tới một snapshot aggregate phải bảo đảm tính đầy đủ, publish phần còn lại có thể tạo số liệu sai. Khi đó:

- Gate **cả partition** hoặc gắn `PARTIAL/PROVISIONAL`.
- Ghi `expected_records`, `released_records`, `quarantined_records`, `unresolved_records`.
- Không ghi báo cáo như thể dữ liệu đã đủ 100%.
- Quy định cách chạy lại aggregate khi record được giải phóng.

Hành động phải có **grain và destination scope**, không chỉ một flag trên row.

## 9. PostgreSQL: profiling tín hiệu bất thường theo nhóm

Giả sử pipeline minh họa có bảng:

```text
raw_order_events(
    run_id text,
    raw_row_id text,
    tenant_id text,
    source_system text,
    customer_segment text,
    order_id text,
    event_at timestamptz,
    ingested_at timestamptz,
    amount_minor bigint,
    currency_code text,
    event_type text
)
```

**Một dòng** biểu diễn một sự kiện đầu vào được nhận. Nếu cùng `order_id` gửi lại nhiều lần, phải có `event_id` hoặc idempotency key đủ để phân biệt retry với sự kiện khác. Không dùng `COUNT(*)` để đếm số **đơn thực** trước khi xác định grain và uniqueness.

### 9.1. Profiling cơ bản trước khi chấm điểm

```sql
SELECT
    source_system,
    customer_segment,
    currency_code,
    event_type,
    COUNT(*) AS delivery_rows,
    COUNT(*) FILTER (
        WHERE amount_minor IS NULL
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE amount_minor < 0
    ) AS negative_amount_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time_rows,
    MIN(amount_minor) AS min_known_amount_minor,
    MAX(amount_minor) AS max_known_amount_minor,
    AVG(amount_minor::numeric) AS mean_known_amount_minor
FROM raw_order_events
WHERE run_id = :run_id
GROUP BY source_system, customer_segment, currency_code, event_type
ORDER BY source_system, customer_segment, currency_code, event_type;
```

`AVG` theo nhóm chỉ có nghĩa khi các dòng cùng đơn vị tiền/loại giao dịch và không trộn retry; không được lấy trung bình `VND` với `USD`. `MIN/MAX/AVG` bỏ qua `NULL`, nên phải đếm missing riêng. Giá trị âm có thể là refund hợp lệ; `negative_amount_rows` chỉ là profiling, **chưa là số lỗi**.

### 9.2. IQR trên baseline đã chốt

Giả sử `dq_baseline_orders` chứa các sự kiện đã được xác minh đủ chất lượng, có `baseline_version`, `source_system`, `customer_segment`, `currency_code`, `amount_minor`. Dưới đây là bước **tính thống kê**, không phải policy quyết định quarantine:

```sql
WITH baseline_stats AS (
    SELECT
        source_system,
        customer_segment,
        currency_code,
        COUNT(*) AS sample_count,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount_minor
        ) AS q3
    FROM dq_baseline_orders
    WHERE baseline_version = :baseline_version
      AND amount_minor IS NOT NULL
    GROUP BY source_system, customer_segment, currency_code
),
scored_candidates AS (
    SELECT
        r.run_id,
        r.raw_row_id,
        r.source_system,
        r.customer_segment,
        r.currency_code,
        r.amount_minor,
        b.sample_count,
        b.q1,
        b.q3,
        CASE
            WHEN b.sample_count < 30
              OR b.sample_count IS NULL
              OR b.q1 IS NULL
              OR b.q3 IS NULL
              OR b.q3 <= b.q1
              OR r.amount_minor IS NULL
                THEN 'NOT_SCORED'
            WHEN r.amount_minor < b.q1 - 1.5 * (b.q3 - b.q1)
              OR r.amount_minor > b.q3 + 1.5 * (b.q3 - b.q1)
                THEN 'FLAGGED'
            ELSE 'NOT_FLAGGED'
        END AS anomaly_state
    FROM raw_order_events AS r
    LEFT JOIN baseline_stats AS b
      ON b.source_system = r.source_system
     AND b.customer_segment = r.customer_segment
     AND b.currency_code = r.currency_code
    WHERE r.run_id = :run_id
)
SELECT *
FROM scored_candidates
ORDER BY source_system, customer_segment, raw_row_id;
```

**Điều kiện `sample_count >= 30` chỉ là ngưỡng minh họa**, không bảo đảm thống kê đủ tin cậy. Cần kiểm mùa vụ, drift, source readiness, độ đại diện của dữ liệu baseline và chọn metric theo phân phối. `NOT_SCORED` không phải `NOT_FLAGGED`; phải đo tỷ lệ không thể chấm riêng.

### 9.3. Vì sao baseline IQR chưa đủ để chặn?

IQR có thể bắt những đơn B2B thật, không nhận diện được đơn sai vừa đủ phổ biến và không biết tính hợp lệ của chứng từ. Điểm hoặc `FLAGGED` từ mục 9.2 chỉ là **một đầu vào** của decision engine. Chọn quarantine theo policy yêu cầu thêm mức rủi ro, trạng thái rule bắt buộc và chứng cứ.

## 10. PostgreSQL: ra quyết định KEEP/ALERT/QUARANTINE

Giả sử đã có các bảng metadata **do hệ thống kiểm soát và có unique constraints**:

```text
dq_run_context(
    run_id text PRIMARY KEY,
    evaluated_at timestamptz NOT NULL
)

dq_order_signals(
    run_id text,
    raw_row_id text,
    anomaly_score numeric,
    scored_at timestamptz,
    model_version text,
    score_status text
)

dq_order_evidence(
    run_id text,
    raw_row_id text,
    hard_rule_outcome text,
    accuracy_evidence text,
    evidence_ref text,
    evidence_verified boolean
)

dq_action_policy(
    policy_version text,
    source_system text,
    customer_segment text,
    risk_tier text,
    alert_threshold numeric,
    quarantine_threshold numeric,
    max_score_age_seconds integer,
    model_version text,
    approved boolean
)
```

**Hợp đồng trước khi chạy:**

1. `raw_order_events` có một dòng theo `(run_id,raw_row_id)`, `dq_order_signals` và `dq_order_evidence` tối đa một dòng theo khóa đó; `dq_action_policy` đúng **một dòng** trên `policy_version + source_system + customer_segment`.
2. `risk_tier` chỉ là `HIGH` hoặc `STANDARD` trong ví dụ; `STANDARD` cho phép phát tạm khi thiếu score, `HIGH` yêu cầu kiểm trước publish.
3. `hard_rule_outcome` là `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`, do rule theo **đúng event_type/currency** tạo; không phải do detector tự đặt.
4. `accuracy_evidence` là `VERIFIED_CORRECT`, `VERIFIED_INCORRECT` hoặc `UNRESOLVED`, chỉ dùng nhãn verified khi có bằng chứng độc lập cho **đúng dòng/phiên bản**.
5. `score_status = 'SCORED'`, `model_version` đúng policy, `scored_at` hợp lệ và score nằm trong `[0,1]`; nếu model dùng scale khác thì **phải thiết kế lại** chứ không lấy ngưỡng này áp thẳng.
6. Thời điểm `evaluated_at` cố định cho cả run. `max_score_age_seconds` thuộc policy, không lấy `NOW()` cho từng row.
7. Missing/invalid policy được **QUARANTINE tạm theo fallback bảo thủ của ví dụ**, kèm alert owner. Chính sách thực có thể có fallback khác do owner phê duyệt trước.

### 10.1. Quyết định có ưu tiên bằng chứng

```sql
WITH inputs AS (
    SELECT
        r.run_id,
        r.raw_row_id,
        r.tenant_id,
        r.source_system,
        r.customer_segment,
        c.evaluated_at,
        p.policy_version,
        p.risk_tier,
        p.alert_threshold,
        p.quarantine_threshold,
        p.max_score_age_seconds,
        p.model_version AS approved_model_version,
        p.approved AS policy_approved,
        s.score_status,
        s.anomaly_score,
        s.scored_at,
        s.model_version AS scored_model_version,
        COALESCE(e.hard_rule_outcome, 'INSUFFICIENT_DATA')
            AS hard_rule_outcome,
        COALESCE(e.accuracy_evidence, 'UNRESOLVED')
            AS accuracy_evidence,
        e.evidence_verified
    FROM raw_order_events AS r
    JOIN dq_run_context AS c ON c.run_id = r.run_id
    LEFT JOIN dq_order_signals AS s
      ON s.run_id = r.run_id
     AND s.raw_row_id = r.raw_row_id
    LEFT JOIN dq_order_evidence AS e
      ON e.run_id = r.run_id
     AND e.raw_row_id = r.raw_row_id
    LEFT JOIN dq_action_policy AS p
      ON p.policy_version = :policy_version
     AND p.source_system = r.source_system
     AND p.customer_segment = r.customer_segment
    WHERE r.run_id = :run_id
),
validated AS (
    SELECT
        i.*,
        (
            i.policy_version IS NOT NULL
            AND i.policy_approved IS TRUE
            AND i.risk_tier IN ('HIGH','STANDARD')
            AND i.alert_threshold BETWEEN 0 AND 1
            AND i.quarantine_threshold BETWEEN 0 AND 1
            AND i.quarantine_threshold >= i.alert_threshold
            AND i.max_score_age_seconds >= 0
            AND i.approved_model_version IS NOT NULL
        ) AS policy_ready,
        (
            i.score_status = 'SCORED'
            AND i.anomaly_score BETWEEN 0 AND 1
            AND i.scored_at IS NOT NULL
            AND i.scored_at <= i.evaluated_at
            AND EXTRACT(EPOCH FROM (
                i.evaluated_at - i.scored_at
            )) <= i.max_score_age_seconds
            AND i.scored_model_version = i.approved_model_version
        ) AS score_usable
    FROM inputs AS i
),
decisions AS (
    SELECT
        v.*,
        CASE
            WHEN v.policy_ready IS DISTINCT FROM TRUE
                THEN 'QUARANTINE'
            WHEN v.hard_rule_outcome = 'FAIL'
                THEN 'QUARANTINE'
            WHEN v.accuracy_evidence = 'VERIFIED_INCORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'QUARANTINE'
            WHEN v.hard_rule_outcome NOT IN ('PASS','NOT_APPLICABLE')
                THEN CASE
                    WHEN v.risk_tier = 'HIGH'
                        THEN 'QUARANTINE'
                    ELSE 'ALERT'
                END
            WHEN v.accuracy_evidence = 'VERIFIED_CORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'KEEP'
            WHEN v.score_usable IS DISTINCT FROM TRUE
                THEN CASE
                    WHEN v.risk_tier = 'HIGH'
                        THEN 'QUARANTINE'
                    ELSE 'ALERT'
                END
            WHEN v.risk_tier = 'HIGH'
             AND v.anomaly_score >= v.quarantine_threshold
                THEN 'QUARANTINE'
            WHEN v.anomaly_score >= v.alert_threshold
                THEN 'ALERT'
            ELSE 'KEEP'
        END AS action,
        CASE
            WHEN v.policy_ready IS DISTINCT FROM TRUE
                THEN 'POLICY_UNAVAILABLE'
            WHEN v.hard_rule_outcome = 'FAIL'
                THEN 'MANDATORY_RULE_FAILED'
            WHEN v.accuracy_evidence = 'VERIFIED_INCORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'VERIFIED_INACCURATE'
            WHEN v.hard_rule_outcome NOT IN ('PASS','NOT_APPLICABLE')
                THEN 'MANDATORY_RULE_UNRESOLVED'
            WHEN v.accuracy_evidence = 'VERIFIED_CORRECT'
             AND v.evidence_verified IS TRUE
                THEN 'VERIFIED_LEGITIMATE_EVENT'
            WHEN v.score_usable IS DISTINCT FROM TRUE
                THEN 'SCORE_NOT_TRUSTWORTHY'
            WHEN v.risk_tier = 'HIGH'
             AND v.anomaly_score >= v.quarantine_threshold
                THEN 'HIGH_RISK_ANOMALY_PENDING_VERIFICATION'
            WHEN v.anomaly_score >= v.alert_threshold
                THEN 'ANOMALY_ALERT_THRESHOLD'
            ELSE 'NO_BLOCKING_SIGNAL'
        END AS action_reason
    FROM validated AS v
)
SELECT
    run_id, raw_row_id, tenant_id,
    source_system, customer_segment, evaluated_at,
    hard_rule_outcome, accuracy_evidence,
    anomaly_score, score_usable,
    action, action_reason,
    policy_version, approved_model_version
FROM decisions
ORDER BY source_system, customer_segment, raw_row_id;
```

### 10.2. Giải thích những điểm quan trọng

- **Hard rule FAIL được ưu tiên:** điểm anomaly thấp không làm một vi phạm đã xác minh trở thành `KEEP`.
- **Verified incorrect cần `evidence_verified=true`:** không coi lời nhận định chưa xác thực là ground truth.
- **Verified correct có thể KEEP khi hard rule đã kết luận:** không cho một chứng từ xác minh *số tiền* vô tình bỏ qua một hard rule khác chưa đánh giá.
- **Model/version/time phải phù hợp:** thiếu model, score sai scale, timestamp trong tương lai hoặc quá cũ → không dùng điểm đó để quyết định giữ.
- **Thiếu policy → QUARANTINE theo fallback minh họa:** đây là lựa chọn bảo thủ; production phải phê duyệt vì có thể tạo chặn hàng loạt.
- **Standard risk, điểm cao cũng chỉ ALERT** trong policy ví dụ; không có đủ quyền để score đơn độc tự chặn.
- **High risk, score ≥ quarantine threshold** → QUARANTINE *tạm*; điều đó **không tự biến accuracy outcome thành FAIL**.
- **Reference/evidence readiness** phải do hệ thống nguồn xác minh. Query kiểm `evidence_verified` khi đọc nhãn accuracy, nhưng chưa kiểm chứng mọi thuộc tính của reference snapshot; production cần `evidence_scope, reference_version, readiness, event_time` và uniqueness constraints đầy đủ.
- Nếu hard rule có giá trị ngoài tập `P/F/U/N/A`, truy vấn trên rơi vào nhánh chưa kết luận thay vì `KEEP`. Production nên **từ chối metadata sai schema** và ghi sự cố policy.
- `score_usable` là phép kiểm ngữ nghĩa kỹ thuật; **model chưa được calibrate** có thể vẫn có score hợp lệ nhưng không phù hợp với ngưỡng. Cần kiểm calibration và group coverage trước khi phê duyệt policy.

### 10.3. Không tính trạng thái DQ từ action

**Sai:**

```sql
-- KHÔNG áp dụng:
-- CASE WHEN action = 'QUARANTINE' THEN 'FAIL' ELSE 'PASS' END
```

**Đúng về ý tưởng:** lưu `hard_rule_outcome`, `accuracy_outcome` và `anomaly_state` riêng; `action` và `action_reason` là quyết định vận hành theo policy. `QUARANTINE` có thể do `INSUFFICIENT_DATA` + high-risk; `ALERT` cũng có thể do dữ liệu chưa kiểm được.

## 11. PostgreSQL: lưu quyết định và cách ly có thể phát lại

### 11.1. Decision ledger và quarantine cases

Một thiết kế giản lược:

```sql
CREATE SCHEMA IF NOT EXISTS dq_ops;

CREATE TABLE dq_ops.decision_ledger (
    decision_id uuid PRIMARY KEY,
    run_id text NOT NULL,
    raw_row_id text NOT NULL,
    decision_version integer NOT NULL CHECK (decision_version > 0),
    policy_version text NOT NULL,
    action text NOT NULL CHECK (
        action IN ('KEEP','ALERT','QUARANTINE')
    ),
    action_reason text NOT NULL,
    hard_rule_outcome text,
    accuracy_outcome text,
    anomaly_score numeric,
    model_version text,
    evidence_ref text,
    evaluated_at timestamptz NOT NULL,
    decided_at timestamptz NOT NULL,
    actor_ref text NOT NULL,
    supersedes_decision_id uuid NULL,
    decision_payload jsonb NOT NULL,
    UNIQUE (run_id, raw_row_id, decision_version)
);

CREATE TABLE dq_ops.quarantine_cases (
    case_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL UNIQUE
        REFERENCES dq_ops.decision_ledger(decision_id),
    run_id text NOT NULL,
    raw_row_id text NOT NULL,
    status text NOT NULL CHECK (
        status IN ('OPEN','UNDER_REVIEW','RELEASED',
                   'REJECTED','REMEDIATION_REQUIRED')
    ),
    owner text NOT NULL,
    review_due_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL,
    resolved_at timestamptz,
    resolution_decision_id uuid
);

CREATE TABLE dq_ops.outbox (
    event_id uuid PRIMARY KEY,
    decision_id uuid NOT NULL
        REFERENCES dq_ops.decision_ledger(decision_id),
    destination text NOT NULL,
    event_type text NOT NULL,
    event_payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    delivered_at timestamptz,
    UNIQUE (decision_id, destination, event_type)
);
```

**Giới hạn:** `decision_ledger` phải được bảo vệ bằng quyền/trigger hoặc cơ chế append-only thích hợp; DDL trên tự nó chưa cấm `UPDATE/DELETE`. Bản ghi `raw_order_events` cần được giữ ở raw/safe storage có chính sách quyền truy cập, mã hóa và retention. Không dùng `decision_payload` để sao chép dữ liệu cá nhân tràn lan.

### 11.2. Quy tắc transaction

Trong cùng PostgreSQL transaction:

1. Ghi quyết định có `run_id,raw_row_id,decision_version` và policy/evidence snapshot.
2. Nếu action `QUARANTINE`, mở `quarantine_case` với cùng `decision_id`, owner và deadline.
3. Ghi **outbox** cho các destination chịu ảnh hưởng.
4. Commit, sau đó consumer đọc outbox và áp idempotently.

Ví dụ **khung thao tác** (ID/phiên bản đã được ứng dụng kiểm và cấp):

```sql
BEGIN;

INSERT INTO dq_ops.decision_ledger (
    decision_id, run_id, raw_row_id,
    decision_version, policy_version,
    action, action_reason, hard_rule_outcome,
    accuracy_outcome, anomaly_score, model_version,
    evidence_ref, evaluated_at, decided_at,
    actor_ref, supersedes_decision_id, decision_payload
) VALUES (
    :decision_id, :run_id, :raw_row_id,
    :decision_version, :policy_version,
    :action, :action_reason, :hard_rule_outcome,
    :accuracy_outcome, :anomaly_score, :model_version,
    :evidence_ref, :evaluated_at, :decided_at,
    :actor_ref, :supersedes_decision_id, :payload::jsonb
);

-- Chỉ INSERT khi :action = 'QUARANTINE'.
-- Ứng dụng/stored procedure phải thực thi điều kiện này.
-- INSERT INTO dq_ops.quarantine_cases (...);

INSERT INTO dq_ops.outbox (
    event_id, decision_id, destination, event_type, event_payload
) VALUES (
    :event_id, :decision_id, :destination,
    :event_type, :event_payload::jsonb
);

COMMIT;
```

**Không được chạy nguyên xi với các placeholder không khai báo**: chúng là bind parameters trong application/driver; đoạn này là khung, chưa bao gồm kiểm duplicate/idempotency hay conditional insert đầy đủ. Trong production nên có stored procedure hoặc transaction coordinator kiểm từng precondition, và **rollback** nếu thiếu case/quarantine/outbox bắt buộc.

### 11.3. Giải phóng sau review là một quyết định mới

Giả sử `O105` đã được quarantine theo score; sau đó reviewer có chứng từ xác minh là giao dịch đúng:

```text
Decision v1:
  action = QUARANTINE
  reason = HIGH_RISK_ANOMALY_PENDING_VERIFICATION

Decision v2:
  action = KEEP
  reason = VERIFIED_LEGITIMATE_OUTLIER
  supersedes_decision_id = decision v1
  evidence_ref = approved-verification-...
```

Đóng `quarantine_case` là một phép cập nhật **trạng thái vận hành**; không xóa quyết định v1. Consumer cần nhận event phát hành của v2 qua outbox. Khi replay, dùng `decision_version` và idempotency key để tránh publish hai lần. Nếu chứng từ cho thấy sai, trạng thái có thể là `REMEDIATION_REQUIRED` hoặc `REJECTED` theo policy; **không xóa raw** để che sự cố.

### 11.4. Cách ly có TTL và điều kiện đóng

Mỗi case nên có:

- `case_id`, source record key, object/partition, lý do, mức độ.
- `first_seen_at`, `review_due_at`, owner, escalation.
- `model_version`, `policy_version`, `baseline_version`, reference snapshot.
- Bằng chứng hiện có, những điều kiện chưa được kiểm và cách bổ sung.
- Số lần recheck, `last_reviewed_at`, quyết định mới.
- `blocked_destinations`, impact và trạng thái consumer.

**TTL không được đồng nghĩa tự phát hành khi hết hạn.** Tới hạn phải escalated hoặc chuyển sang xử lý theo policy. Riêng dữ liệu có quyền riêng tư/retention, phải thực hiện xóa/lưu trữ theo lịch và quy định đã duyệt, không giữ vô hạn nhân danh “điều tra”.

## 12. Java 17: decision engine tách tín hiệu và hành động

Đoạn mã sau minh họa cùng **thứ tự ưu tiên** với SQL mục 10 cho một dòng. Nó không gọi database hay tự publish. Các giá trị `RuleOutcome` và `Truth` đến từ những phép kiểm có version, không được model tự tạo.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class AnomalyDispositionDecider {
    public enum Action {
        KEEP, ALERT, QUARANTINE
    }

    public enum RuleOutcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public enum Truth {
        VERIFIED_CORRECT, VERIFIED_INCORRECT, UNRESOLVED
    }

    public enum RiskTier {
        HIGH, STANDARD
    }

    public record Policy(
        String policyVersion,
        String modelVersion,
        RiskTier riskTier,
        double alertThreshold,
        double quarantineThreshold,
        Duration maxScoreAge,
        boolean approved
    ) {}

    public record Evidence(
        RuleOutcome hardRule,
        Truth truth,
        boolean truthVerified,
        String evidenceRef
    ) {}

    public record Score(
        Double value,
        String modelVersion,
        Instant scoredAt,
        boolean scored
    ) {}

    public record Disposition(
        Action action,
        String reasonCode,
        RuleOutcome hardRule,
        Truth truth,
        boolean scoreUsable
    ) {}

    public static Disposition decide(
        Policy policy,
        Evidence evidence,
        Score score,
        Instant evaluatedAt
    ) {
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        RuleOutcome hard = evidence == null || evidence.hardRule() == null
            ? RuleOutcome.INSUFFICIENT_DATA : evidence.hardRule();
        Truth truth = evidence == null || evidence.truth() == null
            ? Truth.UNRESOLVED : evidence.truth();
        boolean truthVerified = evidence != null
            && evidence.truthVerified()
            && evidence.evidenceRef() != null
            && !evidence.evidenceRef().isBlank();

        if (!validPolicy(policy)) {
            return result(
                Action.QUARANTINE, "POLICY_UNAVAILABLE",
                hard, truth, false);
        }
        if (hard == RuleOutcome.FAIL) {
            return result(
                Action.QUARANTINE, "MANDATORY_RULE_FAILED",
                hard, truth, false);
        }
        if (truth == Truth.VERIFIED_INCORRECT && truthVerified) {
            return result(
                Action.QUARANTINE, "VERIFIED_INACCURATE",
                hard, truth, false);
        }
        if (hard != RuleOutcome.PASS
                && hard != RuleOutcome.NOT_APPLICABLE) {
            return fallback(
                policy.riskTier(), "MANDATORY_RULE_UNRESOLVED",
                hard, truth);
        }
        if (truth == Truth.VERIFIED_CORRECT && truthVerified) {
            return result(
                Action.KEEP, "VERIFIED_LEGITIMATE_EVENT",
                hard, truth, false);
        }

        boolean usable = validScore(score, policy, evaluatedAt);
        if (!usable) {
            return fallback(
                policy.riskTier(), "SCORE_NOT_TRUSTWORTHY",
                hard, truth);
        }
        if (policy.riskTier() == RiskTier.HIGH
                && score.value() >= policy.quarantineThreshold()) {
            return result(
                Action.QUARANTINE,
                "HIGH_RISK_ANOMALY_PENDING_VERIFICATION",
                hard, truth, true);
        }
        if (score.value() >= policy.alertThreshold()) {
            return result(
                Action.ALERT, "ANOMALY_ALERT_THRESHOLD",
                hard, truth, true);
        }
        return result(
            Action.KEEP, "NO_BLOCKING_SIGNAL",
            hard, truth, true);
    }

    private static boolean validPolicy(Policy p) {
        return p != null
            && p.approved()
            && p.policyVersion() != null
            && p.modelVersion() != null
            && p.riskTier() != null
            && Double.isFinite(p.alertThreshold())
            && Double.isFinite(p.quarantineThreshold())
            && p.alertThreshold() >= 0.0
            && p.quarantineThreshold() <= 1.0
            && p.quarantineThreshold() >= p.alertThreshold()
            && p.maxScoreAge() != null
            && !p.maxScoreAge().isNegative();
    }

    private static boolean validScore(
        Score s, Policy p, Instant now
    ) {
        return s != null
            && s.scored()
            && s.value() != null
            && Double.isFinite(s.value())
            && s.value() >= 0.0
            && s.value() <= 1.0
            && Objects.equals(
                s.modelVersion(), p.modelVersion()
            )
            && s.scoredAt() != null
            && !s.scoredAt().isAfter(now)
            && Duration.between(
                s.scoredAt(), now
            ).compareTo(p.maxScoreAge()) <= 0;
    }

    private static Disposition fallback(
        RiskTier risk, String reason,
        RuleOutcome hard, Truth truth
    ) {
        Action action = risk == RiskTier.HIGH
            ? Action.QUARANTINE : Action.ALERT;
        return result(action, reason, hard, truth, false);
    }

    private static Disposition result(
        Action action, String reason,
        RuleOutcome hard, Truth truth, boolean usable
    ) {
        return new Disposition(
            action, reason, hard, truth, usable
        );
    }
}
```

### 12.1. Những tiền đề của Java

- `Policy` đã được chọn theo **source/group/event type** và phiên bản đúng, trước khi gọi `decide`. Code này **không tự kiểm scope policy**.
- `Evidence` có `truthVerified=true` chỉ khi chứng từ độc lập đã được phê duyệt, đúng record/period; `evidenceRef` không tự chứng minh nguồn đáng tin.
- `Score` có scale `[0,1]` theo policy đã định; score không tự là xác suất lỗi.
- `RuleOutcome.NOT_APPLICABLE` nghĩa **một hard rule cụ thể không áp dụng**, không miễn toàn bộ các rule khác. Executor cần tổng hợp các hard rules bắt buộc theo chính sách, không lấy một N/A để bỏ qua những FAIL khác.
- `Action.QUARANTINE` không tự tạo case hoặc chặn consumer; cần transaction/outbox/gating ở pipeline.
- Code minh họa chấm theo score thuộc phạm vi thời gian hợp lệ, nhưng chưa kiểm `baseline_version`, model calibration hoặc coverage. Production phải kiểm thêm trước khi đặt `scored=true`.
- `truthVerified` chỉ phản ánh fact/accuracy; nếu hard rule khác không được kiểm thì vẫn không được tự `KEEP`.

### 12.2. Một bộ test quyết định

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| Hard `FAIL`, score 0,02 | `QUARANTINE` – mandatory rule failed. |
| Hard `PASS`, truth `VERIFIED_INCORRECT` có evidence | `QUARANTINE` – verified inaccurate. |
| Hard `PASS`, truth `VERIFIED_CORRECT`, score 0,99 | `KEEP` – legitimate unusual event. |
| Hard `PASS`, HIGH risk, score 0,98, threshold 0,95 | `QUARANTINE` tạm, chưa coi accuracy FAIL. |
| Hard `PASS`, STANDARD risk, score 0,98 | `ALERT`, không tự chặn trong policy ví dụ. |
| Hard `PASS`, STANDARD, score 0,45 và threshold alert 0,70 | `KEEP`. |
| Hard `INSUFFICIENT_DATA`, HIGH risk | `QUARANTINE`, vẫn giữ U ở rule. |
| Hard `INSUFFICIENT_DATA`, STANDARD | `ALERT`, gắn nhãn tạm. |
| Score bị thiếu/stale, HIGH risk, hard PASS | `QUARANTINE` theo fallback. |
| Score bị thiếu/stale, STANDARD, hard PASS | `ALERT`. |
| Policy chưa được duyệt | `QUARANTINE` theo ví dụ; mở alert policy owner. |

### 12.3. Bản ghi thay đổi không được ghi đè

Ví dụ lần 1: `QUARANTINE` vì high-risk anomaly; lần 2: `KEEP` sau khi xác minh chính xác. Ứng dụng phải ghi **hai quyết định có version**, không update quyết định cũ thành KEEP rồi mất khả năng đo báo sai.

## 13. Đánh giá chính sách qua báo sai, bỏ sót và chi phí

### 13.1. Confusion matrix theo dữ liệu đã có nhãn

Cho một detector với **positive = dự đoán dữ liệu cần điều tra vì bất thường**, và truth = **thật sự có lỗi dữ liệu cần xử lý** do nguồn độc lập xác minh:

| | Thật sự lỗi | Thật sự đúng |
| --- | ---: | ---: |
| Detector flagged | `TP` | `FP` |
| Detector không flagged | `FN` | `TN` |

Ví dụ trên 1.000 record đã gán nhãn độc lập:

```text
TP = 50
FP = 150
FN = 25
TN = 775

precision = 50 / (50 + 150) = 25%
recall = 50 / (50 + 25) ≈ 66.67%
false_positive_rate = 150 / (150 + 775) ≈ 16.22%
false_negative_rate = 25 / (25 + 50) ≈ 33.33%
```

Đây là **thống kê của detector** theo định nghĩa label đã cho, **không phải tỷ lệ quarantine sai** nếu action engine còn dùng hard rules, risk tier và verified evidence. Cần đo hiệu quả **detector** và hiệu quả **decision policy** riêng.

### 13.2. Chi phí báo sai có thể rất lớn

Một đơn B2B lớn nhưng hợp lệ bị cách ly 12 giờ có thể làm chậm giao hàng. Ngược lại, cho lọt một record số tiền sai vào tính hoa hồng có thể làm lệch thanh toán. Do đó:

- `false_alert_rate`: báo cảnh báo cho dữ liệu thật ra đúng.
- `false_quarantine_rate`: cách ly một bản ghi đã được xác minh đúng (theo đúng cohort).
- `missed_error_rate`: dữ liệu sai thực tế đi qua không bị cảnh báo/chặn.
- `time_to_release_legitimate`: từ lúc cách ly đến lúc bản ghi đúng được giải phóng.
- `time_to_detect_error`: từ khi xuất hiện lỗi đến khi có cảnh báo/chứng cứ.

Không được suy false-positive từ `review_result=LEGITIMATE` trong những case được review nếu phần không review có phân phối khác. Đo coverage và sampling bias.

### 13.3. Nhãn truth phải độc lập

Một cách đánh giá sai:

```text
if action == QUARANTINE:
    label = ERROR
else:
    label = CORRECT
```

Đây là **circular labeling**: mọi quarantine trở thành TP theo định nghĩa, mọi KEEP thành TN. Truth phải lấy từ chứng từ, nguồn đối chứng, kiểm toán hoặc review độc lập có policy xác minh, không từ hành động của chính hệ thống.

### 13.4. Precision/recall theo nhóm

Nếu detector hoạt động tốt trên bán lẻ nhưng thường cảnh báo sai nhóm doanh nghiệp, accuracy/precision tổng có thể che sự bất công trong tác động. Cần đánh giá theo **nguồn, tenant, phân khúc, loại giao dịch, vùng, loại thiết bị** khi có đủ mẫu và được phép xử lý dữ liệu. Không dùng thuộc tính nhạy cảm để tạo chính sách gây hại; kiểm tác động của thay đổi và giữ tài liệu biện minh.

### 13.5. A/B và shadow mode trước khi chặn thật

Để thay đổi threshold:

1. Chạy **shadow mode**: tính action dự kiến nhưng không chặn thật.
2. Đo số record sẽ quarantine, ảnh hưởng đến SLA, false-positive và review capacity.
3. So với nhãn truth có độ bao phủ và các nhóm rủi ro.
4. Phê duyệt policy/threshold version.
5. Triển khai canary theo nguồn/nhóm nhỏ, có rollback.
6. Giám sát tỷ lệ quarantine tăng đột biến sau deploy.

Không dùng một ngày có quá ít sự kiện làm bằng chứng rằng threshold mới tốt hơn.

## 14. Đo độ bao phủ và tỷ lệ hành động đúng mẫu số

### 14.1. Số lượng khác nhau phải đếm riêng

Một run có thể thống kê:

| Chỉ số | Mẫu số/ý nghĩa |
| --- | --- |
| `expected_event_ids` | Số event kỳ vọng từ manifest độc lập. |
| `received_distinct_event_ids` | Event thực nhận sau dedup, theo grain hợp đồng. |
| `scored_event_ids` | Event có score hợp lệ từ model/version sẵn sàng. |
| `not_scored_event_ids` | Event không có score có thể dùng. |
| `flagged_event_ids` | Event vượt ngưỡng detector trong tập đã scored. |
| `kept/alerted/quarantined` | Các **action** được ghi trên cùng cohort/decision version. |
| `quality_pass/fail/u/na` | Kết quả từng rule, **không phải** action. |
| `reviewed_cases` | Trường hợp đã có nhãn truth sau review. |
| `released_cases` | Case đã qua điều kiện phát hành và consumer đối soát. |

### 14.2. Ví dụ tính coverage

Manifest độc lập kỳ vọng 10.000 event. Kho đã nhận 9.700 event ID duy nhất. Trong 9.700:

- 9.200 event có score hợp lệ.
- 500 event `NOT_SCORED`.
- Theo decision engine: 8.700 `KEEP`, 800 `ALERT`, 200 `QUARANTINE`.
- Trong 200 case cách ly, mới 120 được review xong, 80 đang chờ.

```text
arrival_coverage = 9700 / 10000 = 97.00%
scoring_coverage = 9200 / 9700 ≈ 94.85%
quarantine_share_received = 200 / 9700 ≈ 2.06%
alert_share_received = 800 / 9700 ≈ 8.25%
quarantine_review_coverage = 120 / 200 = 60.00%
```

Không được nói “98% dữ liệu đã đạt chất lượng” vì phần không quarantine vẫn có `ALERT` hoặc rule khác `U/FAIL`, và 300 event kỳ vọng chưa tới. Tỷ lệ giữ lại **không phải** tỷ lệ chính xác.

### 14.3. Các mẫu số theo rule P/F/U/N/A

Giả sử một hard rule trên 9.700 event được đánh giá:

```text
PASS = 9200
FAIL = 100
INSUFFICIENT_DATA = 300
NOT_APPLICABLE = 100

applicable_candidates = 9200 + 100 + 300 = 9600
decided = 9200 + 100 = 9300
decision_coverage = 9300 / 9600 ≈ 96.88%
pass_share_decided = 9200 / 9300 ≈ 98.92%
```

`98,92%` chỉ là tỷ lệ PASS trong **phần đã quyết định của rule cụ thể**. Một `FAIL` ở rule đó có thể trùng với một case quarantine, nhưng **không được cộng hai nhóm** nếu không xác định giao/cùng khóa.

### 14.4. KPI kiểm tính bền vững

- Quarantine backlog, tuổi case lớn nhất, P50/P95 thời gian review.
- Dòng raw đã nhận nhưng không có decision record; decision execution error.
- Số event/case bị retry và được dedup bằng khóa ổn định.
- Tỷ lệ case hợp lệ được release sau review và thời gian bị chặn nhầm.
- Tỷ lệ replay lỗi, consumer checkpoint lag, record thiếu sau publish.
- Drift detector/baseline theo source/segment; change in anomaly count sau release.
- Tỷ lệ alert không có owner hoặc hết hạn mà chưa xử lý.

**0 bản ghi bị quarantine** có thể là tín hiệu tốt hoặc là pipeline scorer đã ngừng chạy; phải đặt cạnh scoring coverage và health status.

## 15. Quarantine đúng cách: bảo toàn, phân quyền, recheck và replay

### 15.1. Cấu trúc logical storage

```text
raw_immutable/
  dataset=sales.orders/run=.../event-key=...      (nguồn và lineage)

dq_decisions/
  run=.../decision-version=...                    (audit)

quarantine/
  case-id=.../record-ref=...                       (chỉ trỏ tới raw)

curated/
  dataset=sales.orders/version=...                (phần được cho phép)
```

Đây là sơ đồ **logic**, không phải chỉ dẫn tạo thư mục vật lý. Nếu raw chứa thông tin nhạy cảm, cần mã hóa, phân quyền và retention đúng chính sách. Không sao chép payload riêng tư sang ticket/alert chỉ để tiện debug.

### 15.2. Một case quarantine cần gì?

| Thuộc tính | Mục đích |
| --- | --- |
| `case_id, run_id, raw_row_id, event_id` | Định danh ổn định, tránh trùng do retry. |
| `action_reason, rule_id, policy_version` | Biết vì sao bị chặn. |
| `anomaly_score, model_version, baseline_version` | Tái lập detection và quyết định. |
| `evidence_status, evidence_ref` | Phân biệt lỗi đã chứng minh với nghi ngờ. |
| `risk_tier, blocked_destinations` | Biết phạm vi chặn và mức nghiêm trọng. |
| `review_owner, review_due_at, escalation` | Không để case bị bỏ quên. |
| `resolution, resolution_decision_id` | Lưu kết quả cuối và quyết định mới. |
| `replay_attempts, downstream_checkpoint` | Kiểm idempotency và việc đã publish đúng. |

### 15.3. Điều kiện giải phóng (*release criteria*)

Một bản ghi có thể được phát hành khi:

1. Không còn **hard rule FAIL** chưa xử lý trên destination bị gate.
2. Các rule cần chứng cứ đã có kết luận hoặc policy cho phép phát tạm với caveat phù hợp.
3. Reviewer/source đối chứng xác nhận sự kiện hợp lệ, **hoặc** dữ liệu được sửa bằng bản ghi/phiên bản mới được phê duyệt.
4. Có `release_decision_id` với owner và reason.
5. Consumer có idempotency key và nhận version mới mà không đếm đôi record.
6. Nếu dữ liệu đã đi vào aggregate, đã có kế hoạch rebuild/restate.

**Không tự đổi raw `event_time` thành hiện tại để che trễ**, không sửa số tiền gốc cho khớp detector mà không có bằng chứng. Correction là một event/record mới hoặc một version được quản trị.

### 15.4. Nếu phát hiện sai sau khi đã publish

Quarantine không thể tự thu hồi bản sao đã xuất bản. Cần:

- Xác định consumers và `data_version` họ đã dùng.
- Đánh giá tác động báo cáo, giao dịch và quyền truy cập.
- Phát correction/retraction event theo contract.
- Recompute aggregates ở partition/kỳ liên quan.
- Lưu restatement/audit; không xóa lịch sử kết luận ban đầu.
- Theo dõi `applied_correction_version` và đối soát consumer.

Không dùng xóa hàng loạt không truy vết như biện pháp xử lý mặc định.

### 15.5. Đừng để quarantine làm tắc pipeline

Một detector lỗi có thể đánh cờ 90% batch, đẩy backlog vượt khả năng review. Cần:

- Giới hạn **tỷ lệ bất thường đột biến** như một cảnh báo model/policy, không tự tăng threshold.
- Capacity planning cho storage, đội review và retention.
- Batch-level circuit breaker được owner duyệt: tạm dừng publish nhạy cảm, không tự phát hành cả batch.
- Điều tra model drift, thay đổi source/schema, mất baseline.
- Cơ chế canary, rollback **policy version** sau review.
- Ưu tiên case theo impact, không luôn FIFO theo giờ nhận.

## 16. Bài thực hành

### Bài 1 — Chọn KEEP, ALERT hoặc QUARANTINE

Giả sử policy minh họa:

```text
alert_threshold = 0.70
quarantine_threshold = 0.95
HIGH risk -> quarantine khi score >= 0.95
STANDARD -> alert khi score >= 0.70
hard FAIL -> quarantine bất kể score
verified correct + hard rules quyết định đạt -> keep
```

| Record | Hard outcome | Accuracy evidence | Score | Risk | Đáp án |
| --- | --- | --- | ---: | --- | --- |
| A | PASS | VERIFIED_CORRECT | 0,98 | HIGH | **KEEP**, legitimate outlier. |
| B | FAIL | UNRESOLVED | 0,03 | STANDARD | **QUARANTINE**, hard fail. |
| C | PASS | UNRESOLVED | 0,98 | HIGH | **QUARANTINE tạm**, chưa kết luận accuracy sai. |
| D | PASS | UNRESOLVED | 0,82 | STANDARD | **ALERT**, không tự chặn. |
| E | PASS | UNRESOLVED | 0,12 | STANDARD | **KEEP**. |
| F | INSUFFICIENT_DATA | UNRESOLVED | 0,30 | HIGH | **QUARANTINE** theo fallback. |
| G | PASS | UNRESOLVED | Không scored | STANDARD | **ALERT**, chờ scorer/evidence. |

**Câu hỏi:** Với C, có được lưu `accuracy_outcome=FAIL` không? **Không**, vì chưa có nguồn truth; lý do cách ly là risk policy.

### Bài 2 — Điểm anomaly không phải xác suất lỗi

Một model trả `anomaly_score = 0.99` cho đơn B2B. Không có chứng từ đối chiếu, mô hình chưa được hiệu chuẩn xác suất.

**Đáp án:** Không thể nói “99% đơn sai”. Điểm chỉ cho biết vị trí theo quy tắc/model, cần calibration và truth labels nếu muốn diễn giải xác suất. Có thể ALERT/QUARANTINE tùy risk policy được duyệt; không tự gán FAIL accuracy.

### Bài 3 — Trường hợp số tiền âm

Nguồn có hai loại sự kiện: `SALE` và `REFUND`. Record `SALE` có `amount_minor = -5000`; record `REFUND` có `amount_minor = -5000`.

**Đáp án:** Nếu contract yêu cầu `SALE >= 0`, record SALE `FAIL` validity/hard rule và có thể QUARANTINE. Record REFUND âm có thể hợp lệ, cần quy tắc khác và đối soát giao dịch; không dùng một rule âm chung cho mọi loại event.

### Bài 4 — IQR và hành động

Nhóm bán lẻ có `Q1=100.000`, `Q3=300.000` VND:

```text
IQR = 200000
upper_fence = 300000 + 1.5*200000 = 600000 VND
lower_fence = 100000 - 1.5*200000 = -200000 VND
```

Đơn 850.000 VND bị `FLAGGED` so với baseline này. **Điều gì tiếp theo?** Kiểm event type, ngữ cảnh nhóm, policy rủi ro, hard rules và chứng từ. Không được tự suy `850.000` là sai. Nếu baseline trộn cả B2B/bán lẻ, phải sửa cách chia nhóm trước khi đặt threshold.

### Bài 5 — Tính coverage và hành động

Nguồn kỳ vọng 10.000 event, nhận 9.700; 9.200 có score hợp lệ. Trong 9.700 event đã nhận, 8.700 KEEP, 800 ALERT, 200 QUARANTINE. Trong 200 case quarantine, 120 đã review.

**Đáp án:**

```text
arrival_coverage = 9700/10000 = 97%
scoring_coverage = 9200/9700 ≈ 94.85%
quarantine_share_received = 200/9700 ≈ 2.06%
review_coverage_quarantine = 120/200 = 60%
```

**Không** tính `(8700+800)/9700` thành “quality pass rate”: KEEP/ALERT là action, không phải nhãn đúng/sai.

### Bài 6 — Đối soát PostgreSQL

Yêu cầu:

1. Viết truy vấn tìm các row **được dự kiến có** nhưng không xuất hiện trong `raw_order_events`, xuất phát từ manifest expected event IDs.
2. Tính `COUNT(DISTINCT event_id)` thay cho `COUNT(*)` khi nguồn có replay, nhưng kiểm khóa thiếu riêng.
3. Dùng `dq_order_signals` để tìm score stale `scored_at` trước quá hạn hoặc trong tương lai so với `evaluated_at`.
4. Tạo hard rule có điều kiện theo `event_type` và `currency_code`.
5. Tính số record không có decision ledger ở cùng run và policy version.
6. Giả lập policy threshold hỏng (`alert_threshold > quarantine_threshold`) và đảm bảo không tự cho record `KEEP`.

**Gợi ý:** mọi JOIN vào bảng policy/score/evidence phải có đúng key và unique constraints. Nếu join nhân dòng, KPI và số lần quarantine có thể sai.

### Bài 7 — Java và thứ tự ưu tiên

Với `AnomalyDispositionDecider`, thử:

- Hard FAIL và truth VERIFIED_CORRECT: hard FAIL vẫn cần được xử lý, không bị score/accuracy evidence che.
- `Double.NaN`, `Double.POSITIVE_INFINITY`, score âm và score trên 1: score không usable.
- Score được tính sau `evaluatedAt`: không dùng kết quả “tương lai” của lần kiểm.
- Model version khác policy: giữ fallback.
- `INSUFFICIENT_DATA` và risk HIGH → QUARANTINE nhưng vẫn ghi U.
- Retry cùng `decision_id`: không được tạo hai quarantine cases.

**Giải thích:** quyết định có thứ tự ưu tiên ổn định để không vô tình biến một rule sai chắc chắn thành `KEEP`.

### Bài 8 — Quy trình release

Một giao dịch bị quarantine theo score, reviewer xác nhận chứng từ hợp lệ sau 20 phút.

**Yêu cầu:** thiết kế dữ liệu cần ghi:

```text
decision v1 = QUARANTINE + pending verification
decision v2 = KEEP + verified evidence + reference version
case status = RELEASED
consumer replay = idempotent under new decision_version
```

**Đáp án:** giữ cả v1/v2, review evidence và timestamp, không xóa raw hoặc kết quả kiểm cũ. Outbox phát quyết định release; consumer chỉ áp một lần, có checkpoint. Đưa case vào tập kiểm **false quarantine** khi truth độc lập xác minh đúng.

### Bài 9 — Tác động của publish một phần

Một bảng chi tiêu có 20.000 đơn kỳ vọng, 100 đơn bị quarantine. Dashboard báo tổng tiền dựa trên 19.900 đơn và không ghi caveat.

**Đáp án:** Không được coi tổng đó là kết quả cuối kỳ đầy đủ. Nếu contract bắt buộc đầy đủ, chặn publish kỳ hoặc gắn `PRELIMINARY` và giải thích 100 đơn chưa quyết định. Khi release, cần recompute aggregate/restate và giữ phiên bản kết quả cũ.

### Bài 10 — Đánh giá đúng/sai

| Nhận định | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Score cao luôn chứng minh dữ liệu sai.” | **Sai** | Có outlier hợp lệ, cần bằng chứng truth. |
| “Có hard rule FAIL dù score thấp vẫn có thể cần cách ly.” | **Đúng** | Hard rule theo contract được ưu tiên. |
| “QUARANTINE có nghĩa xóa raw record.” | **Sai** | Cần bảo toàn nguồn, lineage và khả năng sửa/replay. |
| “ALERT luôn đồng nghĩa dữ liệu đã được xác minh đúng.” | **Sai** | Có thể chỉ được phép phát tạm với caveat. |
| “INSUFFICIENT_DATA và QUARANTINE có thể đồng thời đúng.” | **Đúng** | Một bên là outcome, một bên là policy action. |
| “0 quarantine là bằng chứng detector tốt.” | **Sai** | Có thể detector không chạy hoặc thiếu nguồn. |
| “False-positive của detector và false-quarantine rate luôn bằng nhau.” | **Sai** | Decision engine còn risk, hard rules và evidence. |
| “Giải phóng quarantine nên có decision version mới.” | **Đúng** | Giữ audit và bảo đảm idempotency. |
| “Threshold từ model A có thể dùng nguyên cho model B.” | **Sai** | Điểm/scale/calibration khác nhau. |
| “Cần manifest để phát hiện nhóm không có record đến.” | **Đúng** | Không có row thì row-level scorer không thấy. |

## 17. Ghi nhớ

- **Bất thường không đồng nghĩa sai.** Một outlier hiếm có thể đúng; một dữ liệu sai rõ có thể hoàn toàn không nổi bật về thống kê. Kết hợp detector với **hard rules, nguồn đối chứng, thời điểm, ngữ nghĩa và độ đầy đủ**.
- **KEEP / ALERT / QUARANTINE** là **hành động vận hành**, tách khỏi `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` và `FLAGGED/NOT_FLAGGED/NOT_SCORED`. Quarantine do rủi ro không tự tạo nhãn accuracy FAIL.
- **Không xóa raw khi cách ly.** Lưu record gốc, model/baseline/policy version, bằng chứng, owner, deadline, quyết định mới và trạng thái consumer; hỗ trợ replay idempotent và đối soát sau release.
- **Đừng chỉ tối ưu số alert.** Đo false positive/negative, false quarantine, missed errors, thời gian review, arrival/scoring coverage, backlog và tác động theo từng nhóm/destination.
- Trong DATA_QUALITY, dùng **data profiling, SQL PostgreSQL, Java 17, manifest, rule versioning, giám sát pipeline và xử lý ngoại lệ có chứng cứ** để bảo vệ các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**, thay vì chỉ kiểm định dạng hay gắn nhãn sai cho mọi bất thường.
