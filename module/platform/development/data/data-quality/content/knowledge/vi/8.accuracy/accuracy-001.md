# Xác định sự thật tham chiếu và giới hạn của việc xác minh

Trong **DATA_QUALITY**, một giá trị có đúng kiểu, đúng định dạng và nằm trong miền cho phép vẫn có thể **sai so với sự việc đã xảy ra**. Số tiền `200000` là một số nguyên không âm hợp lệ, nhưng nếu chứng từ giao dịch độc lập xác nhận khách hàng thực trả `180000` VND, việc lưu `200000` là một sai lệch về **tính chính xác (accuracy)**. Ngược lại, nếu chưa có chứng từ đáng tin cậy, không thể kết luận số tiền ấy đúng chỉ vì nó đã qua regex, schema hay quy tắc không âm.

Bài thuộc chương **Tính chính xác** hướng dẫn xác định **sự thật tham chiếu (reference truth/ground truth)** phù hợp mục tiêu, đánh giá độ tin cậy của bằng chứng, đặt giới hạn cho phép xác minh, và chấm **PASS / FAIL / UNKNOWN**. Người học thực hành kiểm soát bằng **SQL/Java**, đo cả tỷ lệ khớp lẫn độ phủ xác minh, quản lý dữ liệu tham chiếu theo thời gian và xử lý các trường hợp nguồn chứng cứ thiếu, mâu thuẫn hoặc không độc lập.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tính chính xác**, **tính hợp lệ**, **tính đầy đủ** và **tính nhất quán** thông qua các ví dụ có nguồn tham chiếu.
2. Chọn nguồn tham chiếu dựa trên **thẩm quyền, độ độc lập, độ phủ, thời gian hiệu lực, lịch sử chỉnh sửa và khả năng truy vết**.
3. Viết một **hợp đồng xác minh (verification contract)** nêu rõ đối tượng, giá trị cần đối chiếu, khóa liên kết, nguồn chứng cứ, phép so sánh và cách xử lý bất định.
4. Phân loại kết quả **PASS / FAIL / UNKNOWN / NOT_APPLICABLE**; không đánh đồng thiếu bằng chứng với sai dữ liệu.
5. Tính **accuracy trên nhóm có thể xác minh** và **verification coverage**, giải thích những giới hạn suy luận của hai chỉ số.
6. Triển khai truy vấn PostgreSQL và chương trình Java 17 có thể tái lập việc đối chiếu theo snapshot và phiên bản quy tắc.
7. Nhận diện sai lệch do **khác mốc thời gian, nhầm thực thể, sai đơn vị, nguồn vòng lặp hoặc mẫu xác minh thiên lệch**.

## 2. Tính chính xác thực chất đo điều gì?

**Tính chính xác của dữ liệu** là mức độ dữ liệu phản ánh **đúng một thực thể, trạng thái, sự kiện hoặc đại lượng trong thế giới được mô tả**, xét theo ngữ cảnh nghiệp vụ và phương pháp đo đã định. Tuy nhiên, hệ thống đo thường **không quan sát trực tiếp toàn bộ sự thật**: nó chỉ có chứng từ, thiết bị đo, xác nhận từ người có thẩm quyền hoặc một nguồn dữ liệu khác làm căn cứ.

| Chiều DATA_QUALITY | Câu hỏi | Ví dụ với số tiền 200.000 VND |
|---|---|---|
| **Đầy đủ (completeness)** | Có số tiền không? | Có `amount_vnd`, không NULL |
| **Hợp lệ (validity)** | Có đúng miền/định dạng không? | Số nguyên không âm, đúng đơn vị VND |
| **Chính xác (accuracy)** | Có phản ánh số tiền thực tế cần ghi không? | Chứng từ độc lập đã xác minh cho biết 180.000 → không khớp |
| **Nhất quán (consistency)** | Hai biểu diễn/hệ thống có thống nhất theo quy tắc không? | Báo cáo và bảng đơn hàng đều ghi 200.000; chúng nhất quán nhưng có thể cùng sai |
| **Duy nhất (uniqueness)** | Có một giao dịch bị biểu diễn nhiều lần không? | Hai bản ghi cùng khóa giao dịch |
| **Kịp thời (timeliness)** | Dữ liệu có đến đúng hạn và còn phù hợp thời gian sử dụng không? | Chứng từ đến sau hạn chốt đối soát |

**Hai hệ thống cùng ghi một giá trị không chứng minh giá trị đó chính xác.** Chúng có thể cùng sao chép từ một nguồn sai. Do đó, kiểm tra consistency liên hệ thống không tự động thay thế kiểm tra accuracy.

Một kiểm tra accuracy phải trả lời tối thiểu:

- **Cái gì** là đối tượng thực tế cần phản ánh?
- **Giá trị thật** được xác nhận bằng chứng nào, trong phạm vi và độ tin cậy ra sao?
- **Khi nào** giá trị ấy đúng?
- **Đo và so sánh** theo đơn vị, dung sai và quy tắc nào?
- **Nếu không có chứng cứ**, hệ thống trả kết quả gì?

## 3. “Sự thật tham chiếu” không phải nhãn tuyệt đối

Trong thực tế, *ground truth* thường là **nguồn bằng chứng tốt nhất có thể sử dụng theo một hợp đồng xác minh cụ thể**, không nhất thiết là sự thật tuyệt đối không thể sai. Bằng chứng có thể bị ghi nhầm, cập nhật chậm, thiếu chữ ký, hết hiệu lực hoặc chỉ bao phủ một nhóm giao dịch.

Ví dụ, muốn kiểm tra số tiền **đã quyết toán** của một giao dịch, có thể sử dụng bản ghi quyết toán độc lập đã được đối soát với đơn vị thanh toán. Nhưng bản ghi **giỏ hàng dự kiến** không phải bằng chứng thay thế cho số tiền thực thu: hai đại lượng khác nhau do giảm giá, phí, hoàn tiền và thời điểm xử lý.

### 3.1. Các loại nguồn tham chiếu

| Nguồn chứng cứ | Có thể dùng cho | Điều phải kiểm chứng |
|---|---|---|
| **Chứng từ hoặc giao dịch đã xác nhận** | Số tiền quyết toán, ngày nhận hàng, mã giao dịch | Tính xác thực, trạng thái phê duyệt, thời điểm hiệu lực và khả năng đối chiếu khóa |
| **Hệ thống nguồn có thẩm quyền** (*system of record*) | Trạng thái hiện hành hoặc thuộc tính do đơn vị đó quản lý | Quyền sở hữu, độ trễ đồng bộ, lịch sử chỉnh sửa và sự khác biệt giữa trạng thái hiện hành/lịch sử |
| **Thiết bị đo đã hiệu chuẩn** | Cân nặng, nhiệt độ, khoảng cách, thời gian đo | Độ chính xác thiết bị, điều kiện đo, hiệu chuẩn, sai số và đơn vị |
| **Xác minh thủ công có quy trình** | Thông tin trên giấy tờ, ảnh hoặc trường hợp ngoại lệ | Người xác minh, bằng chứng gốc, phê duyệt, chất lượng nhãn và việc kiểm tra chéo |
| **Đối chiếu nhiều nguồn độc lập** | Tình huống không có một hệ thống duy nhất | Nguồn có thật sự độc lập, cùng thời điểm và cùng định nghĩa đối tượng không? |
| **Dữ liệu tổng hợp hoặc mô phỏng** | Kiểm thử parser/rule và phát hiện lỗi có chủ đích | Không đại diện cho ground truth của dữ liệu sản xuất nếu không có thiết kế xác nhận |

**Mức tin cậy không chỉ phụ thuộc “nguồn nào lớn hơn”.** Một hệ thống được coi là có thẩm quyền cho **địa chỉ giao hàng** chưa chắc có thẩm quyền cho **số tiền ngân hàng đã quyết toán**. Mỗi thuộc tính và thời điểm có thể có một nguồn tham chiếu khác nhau.

### 3.2. Độc lập là điều kiện quan trọng

Giả sử bảng `order_report` được sao chép từ `orders`. Đối chiếu `orders.amount_vnd` với `order_report.amount_vnd` và nhận kết quả 100% khớp chỉ cho thấy **bước sao chép nhất quán**, không chứng minh số tiền thật.

Một nguồn tham chiếu tốt cần có **chuỗi nguồn gốc (provenance)** được ghi lại. “Độc lập” ở đây có nghĩa là bằng chứng **không chỉ được dẫn xuất từ đúng giá trị đang bị kiểm tra**. Nguồn khác vẫn có thể chia sẻ cùng lỗi upstream; vì vậy cần xem cả quan hệ phụ thuộc dữ liệu.

## 4. Cấu trúc một bằng chứng có thể kiểm chứng

Một bản ghi tham chiếu nên có nhiều hơn một giá trị:

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `reference_id` | Định danh chứng cứ | SETTLEMENT-20261209-101 |
| `subject_key` | Khóa thực thể/giao dịch được xác minh | order_id O101 |
| `attribute_name` | Thuộc tính được chứng cứ mô tả | settled_amount_vnd |
| `reference_value` | Giá trị tham chiếu | 100000 |
| `unit` | Đơn vị hoặc tiền tệ | VND |
| `evidence_status` | DRAFT/PENDING/APPROVED/REVOKED | APPROVED |
| `source_system / issuer` | Nguồn và bên phát hành | Payment settlement |
| `provenance / independent` | Dòng dõi và sự độc lập với dữ liệu kiểm tra | Nguồn xác thực độc lập |
| `valid_from / valid_to` | Khoảng giá trị có hiệu lực đối với nghiệp vụ | Hiệu lực tại thời điểm giao dịch |
| `recorded_at / available_at` | Mốc chứng cứ được ghi/nhìn thấy trong hệ thống | 10/12/2026 01:00 +07 |
| `reference_version` | Phiên bản tham chiếu | v2 |
| `verification_method / approver` | Quy trình hoặc người xác nhận | Đối soát quyết toán |
| `trust_assessment` | Kết luận đủ tin cậy cho phép đo hay không | Được chấp nhận theo policy |

Đối với tài liệu nhạy cảm, có thể lưu **tham chiếu có kiểm soát, hash và metadata**, không ghi toàn bộ chứng từ hoặc thông tin khách hàng vào log kiểm tra chất lượng.

**Một nguồn chưa phê duyệt hoặc không truy vết được không phải chứng cứ chắc chắn để kết luận FAIL.** Nếu nó mâu thuẫn với dữ liệu đích, nên báo **UNKNOWN/NEEDS_REVIEW** hoặc một kết quả kiểm tra riêng về tính nhất quán, tùy policy.

## 5. Phải đối chiếu đúng thời điểm và đúng thực thể

### 5.1. Thời gian hiệu lực khác thời gian dữ liệu xuất hiện

Một hệ thống có thể lưu:

- `event_at`: lúc sự kiện nghiệp vụ xảy ra.
- `reference_valid_from/to`: lúc giá trị tham chiếu có hiệu lực.
- `reference_available_at`: lúc chứng cứ được hệ thống kiểm tra nhìn thấy.
- `evaluated_at`: lúc kết quả accuracy được chốt theo ảnh dữ liệu.
- `corrected_at`: lúc chứng cứ hoặc bản ghi được sửa sau này.

**Ví dụ:** giá sản phẩm là 100.000 VND lúc 23:30 ngày 09/12 và đổi thành 120.000 VND từ 00:00 ngày 10/12. Đơn đặt lúc 23:30 phải được đối chiếu với **bảng giá có hiệu lực tại 23:30**, không mặc nhiên lấy giá mới nhất khi chạy kiểm tra ngày 10/12.

Đây là một vấn đề **hai trục thời gian**: *khi giá trị đúng trong nghiệp vụ* (**valid time**) và *khi hệ thống biết về giá trị đó* (**record/transaction time**). Nếu cần tái lập kết quả trong quá khứ, dữ liệu tham chiếu phải giữ lịch sử hoặc snapshot phù hợp, không chỉ cột giá trị hiện hành.

### 5.2. Ghép đúng người, đơn hàng hoặc giao dịch

Đối chiếu sai thực thể có thể tạo FAIL giả hoặc PASS giả. Một khách hàng có nhiều đơn; một đơn có nhiều lần thanh toán; một khoản hoàn tiền có thể tham chiếu giao dịch ban đầu.

Nên dùng **khóa nghiệp vụ được xác thực**, ví dụ `transaction_id` đi kèm `source_system`, và xác minh tính một-một/quan hệ một-nhiều theo hợp đồng. Nếu có **hai chứng từ được phê duyệt nhưng khác nhau** cho cùng khóa và cùng mốc, **không chọn ngẫu nhiên một dòng khi JOIN**. Ghi `REFERENCE_CONFLICT` để điều tra nguồn và quy trình phiên bản.

Đối với phép ghép gần đúng (*fuzzy matching*) theo tên/địa chỉ, phải có **mức tin cậy của match và kiểm tra thủ công hoặc bằng chứng bổ sung** trước khi dùng để kết luận độ chính xác.

## 6. Hợp đồng xác minh trước khi tính chỉ số

Giả sử mục tiêu là đánh giá **số tiền quyết toán của đơn PAID trong ngày nghiệp vụ 09/12/2026**. Một hợp đồng mẫu:

| Thành phần | Quy định minh họa |
|---|---|
| **Metric ID** | `dq.paid_order.settled_amount_accuracy.v1` |
| **Đơn vị quan sát** | Một dòng đơn PAID đã chuẩn hóa và có khóa order_id đáng tin |
| **Tập áp dụng** | Đơn PAID, `event_at` trong [09/12 00:00, 10/12 00:00) tại `Asia/Ho_Chi_Minh` |
| **Snapshot** | Quan sát dữ liệu/chứng cứ đến `2026-12-10 02:00+07` |
| **Giá trị kiểm tra** | `amount_vnd` được công bố là **số tiền đã quyết toán**, không phải giá dự kiến |
| **Nguồn tham chiếu** | Bản đối soát quyết toán **đã phê duyệt, độc lập, đúng giao dịch và ngày nghiệp vụ** |
| **So sánh** | So giá trị số nguyên **VND**, chính xác tuyệt đối: `amount_vnd = verified_amount_vnd` |
| **PASS** | Đủ chứng cứ và hai số tiền bằng nhau |
| **FAIL** | Đủ chứng cứ và hai số tiền không bằng nhau |
| **UNKNOWN** | Thiếu chứng cứ, chưa phê duyệt, nguồn chỉ sao chép, sai thời điểm hoặc thiếu giá trị |
| **NOT_APPLICABLE** | Đơn không thuộc tập PAID hay nằm ngoài cửa sổ |
| **Output** | Số PASS/FAIL/UNKNOWN, accuracy đã xác minh, độ phủ, mã lý do và phiên bản |
| **Owner** | Đội tài chính/đối soát phê duyệt ý nghĩa chứng cứ và quy tắc |

Với một bài đo cân nặng, nhiệt độ hoặc vị trí GPS, **so sánh tuyệt đối bằng nhau có thể không phù hợp** vì thiết bị đo có sai số. Khi đó cần thống nhất **dung sai, đơn vị, độ phân giải và phương pháp đo**. Không tự thêm dung sai cho dữ liệu tài chính chỉ vì muốn tỷ lệ khớp cao hơn.

## 7. Bốn trạng thái kết quả và cách xử lý bất định

| Outcome | Điều kiện | Ví dụ |
|---|---|---|
| **PASS** | Đủ chứng cứ được chấp nhận và giá trị đáp ứng phép so sánh | 100.000 VND ghi nhận khớp quyết toán 100.000 |
| **FAIL** | Đủ chứng cứ được chấp nhận và giá trị không đáp ứng phép so sánh | 200.000 VND ghi nhận khác quyết toán 180.000 |
| **UNKNOWN** | Thiếu/không đáng tin/mâu thuẫn chứng cứ hoặc chưa đủ điều kiện chấm | Không có chứng từ, chứng từ PENDING, hoặc nguồn copy |
| **NOT_APPLICABLE** | Quy tắc không áp dụng cho đối tượng | Đơn CANCELLED nằm ngoài chỉ số của đơn PAID |

**UNKNOWN khác FAIL.** Nếu chứng cứ chưa có, có thể ghi một cảnh báo về **độ phủ tham chiếu** hoặc **timeliness của quá trình xác minh**, nhưng không được kết luận bản ghi sai.

**UNKNOWN cũng khác PASS.** Một pipeline không phát hiện sai lệch ở 90% dòng vì không có nguồn chứng cứ không thể công bố 90% đó là chính xác.

Có thể lưu thêm `reason_code`: `NO_REFERENCE`, `REFERENCE_PENDING`, `REFERENCE_NOT_INDEPENDENT`, `REFERENCE_TIME_MISMATCH`, `REFERENCE_CONFLICT`, `SOURCE_VALUE_MISSING`, `VALUE_MISMATCH`. Mã lý do cho phép điều phối đúng nhóm sửa và đánh giá tiến độ xác minh.

## 8. Ví dụ: tám đơn hàng, chỉ năm đơn có thể xác minh

Tất cả tám dòng dưới đây là đơn **PAID của ngày 09/12/2026**, đều đã qua kiểm tra kiểu số và miền không âm. Giả định mỗi chứng từ được đánh dấu **APPROVED + độc lập** đều đã được kiểm tra là **đúng khóa, đúng ngày, cùng đơn vị VND, nhìn thấy trước as-of**.

| Dòng | order_id | amount_vnd trong dữ liệu | Số tiền tham chiếu | Tình trạng chứng cứ | Kết luận accuracy |
|---|---|---:|---:|---|---|
| R1 | O101 | 100.000 | 100.000 | APPROVED, độc lập | **PASS** |
| R2 | O102 | 200.000 | 180.000 | APPROVED, độc lập | **FAIL** |
| R3 | O103 | 50.000 | — | Không có tham chiếu | **UNKNOWN** |
| R4 | O104 | 0 | 0 | APPROVED, độc lập | **PASS** |
| R5 | O105 | 120.000 | 120.000 | Chỉ có PENDING | **UNKNOWN** |
| R6 | O106 | 75.000 | 75.000 | Số liệu copy từ chính dữ liệu đang kiểm tra | **UNKNOWN** |
| R7 | O107 | 99.000 | 99.000 | APPROVED, độc lập | **PASS** |
| R8 | O108 | 90.000 | 95.000 | APPROVED, độc lập | **FAIL** |

**Tử số/mẫu số phải tách rõ:**

- **Tổng tập áp dụng:** 8 đơn.
- **PASS:** 3 (R1, R4, R7).
- **FAIL:** 2 (R2, R8).
- **UNKNOWN:** 3 (R3, R5, R6).
- **Có thể xác minh:** 3 + 2 = **5**.
- **Accuracy trên nhóm có thể xác minh:** 3/5 = **60%**.
- **Verification coverage:** 5/8 = **62,5%**.
- **Tỷ lệ FAIL đã xác nhận trên toàn bộ tập:** 2/8 = **25%**, không được gọi là tỷ lệ sai của toàn bộ sự thật.
- **Tỷ lệ chưa thể xác minh:** 3/8 = **37,5%**.

**Không được báo “60% tất cả đơn hàng đều chính xác”.** Con số 60% chỉ áp dụng cho **năm đơn có chứng cứ chấp nhận được**. Nếu ba đơn UNKNOWN đều đúng, tỷ lệ chính xác thực của cả tám theo những bằng chứng đã giả định sẽ là 6/8 = **75%**. Nếu cả ba sai, tỷ lệ là 3/8 = **37,5%**. Khoảng 37,5–75% là **hai kịch bản biên logic**, không phải khoảng tin cậy thống kê và chỉ có ý nghĩa khi năm kết quả đã xác minh đáng tin cậy.

### 8.1. Vì sao R5 và R6 không thể PASS?

- **R5:** hai số tình cờ bằng nhau nhưng chứng từ còn ở trạng thái PENDING; giá trị có thể được chỉnh sửa khi quyết toán. Chưa đủ căn cứ kết luận.
- **R6:** hai số bằng nhau vì cùng một nguồn; phép so sánh chỉ chứng minh **copy nhất quán**. Không có bằng chứng độc lập về số tiền đã thực trả.

Bộ quy tắc độ dài, định dạng, miền và dữ liệu trùng không thể tự khắc phục thiếu bằng chứng này.

## 9. Thực hành PostgreSQL: chấm PASS/FAIL/UNKNOWN theo as-of

Truy vấn PostgreSQL dưới đây dựng dữ liệu mẫu. Mỗi `order_id` có nhiều nhất **một chứng từ ứng viên** theo giả định của bài; số tiền là kiểu `numeric`. Tài liệu giả định bộ đối soát đã thẩm định cờ `independent_source`, `evidence_status` và ngày nghiệp vụ của chứng từ.

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-12-10 02:00:00+07' AS evaluated_at,
        TIMESTAMPTZ '2026-12-09 00:00:00+07' AS start_at,
        TIMESTAMPTZ '2026-12-10 00:00:00+07' AS end_at
),
source_orders (row_id, order_id, event_at, amount_vnd, status) AS (
    VALUES
        ('R1', 'O101', TIMESTAMPTZ '2026-12-09 09:00+07', 100000::numeric, 'PAID'),
        ('R2', 'O102', TIMESTAMPTZ '2026-12-09 09:10+07', 200000::numeric, 'PAID'),
        ('R3', 'O103', TIMESTAMPTZ '2026-12-09 09:20+07',  50000::numeric, 'PAID'),
        ('R4', 'O104', TIMESTAMPTZ '2026-12-09 09:30+07',      0::numeric, 'PAID'),
        ('R5', 'O105', TIMESTAMPTZ '2026-12-09 09:40+07', 120000::numeric, 'PAID'),
        ('R6', 'O106', TIMESTAMPTZ '2026-12-09 09:50+07',  75000::numeric, 'PAID'),
        ('R7', 'O107', TIMESTAMPTZ '2026-12-09 10:00+07',  99000::numeric, 'PAID'),
        ('R8', 'O108', TIMESTAMPTZ '2026-12-09 10:10+07',  90000::numeric, 'PAID')
),
reference_evidence (
    order_id, verified_amount_vnd, reference_day,
    evidence_status, independent_source, available_at
) AS (
    VALUES
        ('O101', 100000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O102', 180000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O104',      0::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O105', 120000::numeric, DATE '2026-12-09',
         'PENDING',  TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O106',  75000::numeric, DATE '2026-12-09',
         'APPROVED', FALSE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O107',  99000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07'),
        ('O108',  95000::numeric, DATE '2026-12-09',
         'APPROVED', TRUE, TIMESTAMPTZ '2026-12-10 01:00+07')
),
eligible AS (
    SELECT o.*
    FROM source_orders AS o
    CROSS JOIN params AS p
    WHERE o.status = 'PAID'
      AND o.event_at >= p.start_at
      AND o.event_at < p.end_at
),
classified AS (
    SELECT
        o.row_id, o.order_id, o.amount_vnd,
        r.verified_amount_vnd,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN r.order_id IS NULL THEN 'UNKNOWN'
            WHEN r.evidence_status IS DISTINCT FROM 'APPROVED'
                 THEN 'UNKNOWN'
            WHEN r.independent_source IS NOT TRUE THEN 'UNKNOWN'
            WHEN r.reference_day IS DISTINCT FROM
                 (o.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                 THEN 'UNKNOWN'
            WHEN r.available_at IS NULL
                 OR r.available_at > p.evaluated_at THEN 'UNKNOWN'
            WHEN r.verified_amount_vnd IS NULL THEN 'UNKNOWN'
            WHEN o.amount_vnd = r.verified_amount_vnd THEN 'PASS'
            ELSE 'FAIL'
        END AS outcome,
        CASE
            WHEN o.amount_vnd IS NULL THEN 'SOURCE_VALUE_MISSING'
            WHEN r.order_id IS NULL THEN 'NO_REFERENCE'
            WHEN r.evidence_status IS DISTINCT FROM 'APPROVED'
                 THEN 'REFERENCE_PENDING'
            WHEN r.independent_source IS NOT TRUE THEN 'NOT_INDEPENDENT'
            WHEN r.reference_day IS DISTINCT FROM
                 (o.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                 THEN 'REFERENCE_TIME_MISMATCH'
            WHEN r.available_at IS NULL
                 OR r.available_at > p.evaluated_at
                 THEN 'REFERENCE_NOT_YET_VISIBLE'
            WHEN r.verified_amount_vnd IS NULL THEN 'REFERENCE_VALUE_MISSING'
            WHEN o.amount_vnd = r.verified_amount_vnd THEN 'MATCH'
            ELSE 'VALUE_MISMATCH'
        END AS reason_code
    FROM eligible AS o
    LEFT JOIN reference_evidence AS r ON r.order_id = o.order_id
    CROSS JOIN params AS p
)
SELECT row_id, order_id, amount_vnd, verified_amount_vnd,
       outcome, reason_code
FROM classified
ORDER BY row_id;
~~~

Kết quả mong đợi:

| row_id | outcome | reason_code |
|---|---|---|
| R1 | PASS | MATCH |
| R2 | FAIL | VALUE_MISMATCH |
| R3 | UNKNOWN | NO_REFERENCE |
| R4 | PASS | MATCH |
| R5 | UNKNOWN | REFERENCE_PENDING |
| R6 | UNKNOWN | NOT_INDEPENDENT |
| R7 | PASS | MATCH |
| R8 | FAIL | VALUE_MISMATCH |

**Lưu ý:** bảng tham chiếu ví dụ có **một dòng trên một order_id**. Trong dữ liệu thật, nếu có nhiều chứng từ, không nối thẳng để làm tăng số dòng và mẫu số. Phải định nghĩa chính sách chọn chứng từ **đã phê duyệt và có hiệu lực**, kiểm tra xung đột, hoặc tạo trạng thái `REFERENCE_CONFLICT` trước khi chấm. Mốc `reference_day` trong ví dụ chỉ đại diện cho quy tắc cùng ngày được chấp nhận; những đại lượng thay đổi trong ngày cần ghép **theo effective timestamp**, không chỉ theo ngày.

### 9.1. Tính accuracy và độ phủ mà không che UNKNOWN

Giữ nguyên các CTE đến `classified` ở trên rồi thay câu SELECT cuối bằng:

~~~sql
SELECT
    COUNT(*) AS applicable_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE outcome = 'UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE outcome IN ('PASS', 'FAIL')
    ) AS verifiable,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE outcome = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE outcome IN ('PASS', 'FAIL')), 0
        ), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS verification_coverage_pct
FROM classified;
~~~

Kết quả mong đợi:

| applicable_rows | passed | failed | unknown | verifiable | verified_accuracy_pct | verification_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 8 | 3 | 2 | 3 | 5 | 60.00 | 62.50 |

Khi không có dòng đủ điều kiện, `verified_accuracy_pct` là **NULL/N/A**, không phải 100%. Nếu tất cả dòng là UNKNOWN, accuracy cũng là N/A và coverage = 0%. Muốn đánh giá mức tin cậy của kết quả, báo thêm số mẫu, thời gian, nhóm nguồn và phương pháp chọn chứng cứ.

## 10. Thực hành Java 17: chấm ba trạng thái và báo độ phủ

Java nên dùng trạng thái rõ ràng, `BigDecimal` cho VND dạng số nguyên/thập phân chính xác và `Instant` để xét chứng cứ đã nhìn thấy trước **as-of**. Dữ liệu ví dụ cùng ngày nghiệp vụ nên `LocalDate` đủ để minh họa phép ghép; trong sản xuất phải dùng thời gian hiệu lực đúng theo hợp đồng.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class AccuracyVerificationExample {
    enum ReviewState { APPROVED, PENDING }
    enum Outcome { PASS, FAIL, UNKNOWN }

    record Order(
        String rowId, String orderId,
        BigDecimal amountVnd, LocalDate businessDate
    ) {}

    record Evidence(
        String orderId, BigDecimal verifiedAmountVnd,
        LocalDate referenceDate, ReviewState state,
        boolean independent, Instant availableAt
    ) {}

    record Result(Outcome outcome, String reason) {}

    static Result verify(
            Order order, Evidence evidence, Instant evaluatedAt) {
        if (order.amountVnd() == null) {
            return new Result(Outcome.UNKNOWN, "SOURCE_VALUE_MISSING");
        }
        if (evidence == null) {
            return new Result(Outcome.UNKNOWN, "NO_REFERENCE");
        }
        if (evidence.state() != ReviewState.APPROVED) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_PENDING");
        }
        if (!evidence.independent()) {
            return new Result(Outcome.UNKNOWN, "NOT_INDEPENDENT");
        }
        if (!order.businessDate().equals(evidence.referenceDate())) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_TIME_MISMATCH");
        }
        if (evidence.availableAt() == null
                || evidence.availableAt().isAfter(evaluatedAt)
                || evidence.verifiedAmountVnd() == null) {
            return new Result(Outcome.UNKNOWN, "REFERENCE_UNAVAILABLE");
        }
        return order.amountVnd().compareTo(
            evidence.verifiedAmountVnd()) == 0
            ? new Result(Outcome.PASS, "MATCH")
            : new Result(Outcome.FAIL, "VALUE_MISMATCH");
    }

    static BigDecimal money(String value) {
        return new BigDecimal(value);
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 12, 9);
        // 2026-12-10 02:00 +07
        Instant asOf = Instant.parse("2026-12-09T19:00:00Z");
        // 2026-12-10 01:00 +07
        Instant knownAt = Instant.parse("2026-12-09T18:00:00Z");

        List<Order> orders = List.of(
            new Order("R1", "O101", money("100000"), day),
            new Order("R2", "O102", money("200000"), day),
            new Order("R3", "O103", money("50000"), day),
            new Order("R4", "O104", money("0"), day),
            new Order("R5", "O105", money("120000"), day),
            new Order("R6", "O106", money("75000"), day),
            new Order("R7", "O107", money("99000"), day),
            new Order("R8", "O108", money("90000"), day)
        );
        Map<String, Evidence> references = Map.of(
            "O101", new Evidence("O101", money("100000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O102", new Evidence("O102", money("180000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O104", new Evidence("O104", money("0"), day,
                ReviewState.APPROVED, true, knownAt),
            "O105", new Evidence("O105", money("120000"), day,
                ReviewState.PENDING, true, knownAt),
            "O106", new Evidence("O106", money("75000"), day,
                ReviewState.APPROVED, false, knownAt),
            "O107", new Evidence("O107", money("99000"), day,
                ReviewState.APPROVED, true, knownAt),
            "O108", new Evidence("O108", money("95000"), day,
                ReviewState.APPROVED, true, knownAt)
        );

        long passed = 0;
        long failed = 0;
        long unknown = 0;

        for (Order order : orders) {
            Result result = verify(
                order, references.get(order.orderId()), asOf);
            System.out.printf(
                "%s %s %s%n",
                order.rowId(), result.outcome(), result.reason());
            switch (result.outcome()) {
                case PASS -> passed++;
                case FAIL -> failed++;
                case UNKNOWN -> unknown++;
            }
        }

        long verifiable = passed + failed;
        String accuracy = verifiable == 0
            ? "N/A"
            : String.format(Locale.ROOT,
                "%.2f%%", 100.0 * passed / verifiable);
        String coverage = orders.isEmpty()
            ? "N/A"
            : String.format(Locale.ROOT,
                "%.2f%%", 100.0 * verifiable / orders.size());

        System.out.printf(Locale.ROOT,
            "passed=%d failed=%d unknown=%d " +
            "verified_accuracy=%s coverage=%s%n",
            passed, failed, unknown, accuracy, coverage);
    }
}
~~~

Đầu ra tổng hợp mong đợi:

~~~text
passed=3 failed=2 unknown=3 verified_accuracy=60.00% coverage=62.50%
~~~

Chương trình này dùng **một Evidence ứng viên cho mỗi khóa**. Nếu nguồn trả nhiều bằng chứng, tuyệt đối không dùng `Map` ghi đè tùy ý để chọn dòng cuối: cần bước kiểm tra lịch sử hiệu lực, phiên bản và bất đồng nguồn trước khi gọi `verify`. Cũng không nên tin một cờ `independent` do nguồn tự khai nếu chưa có quy trình kiểm chứng provenance.

## 11. Phép so sánh phải phù hợp loại đại lượng

“Khớp” không luôn có nghĩa là **hai chuỗi byte giống nhau**:

| Loại dữ liệu | Cách so sánh có thể phù hợp | Cảnh báo |
|---|---|---|
| **Số tiền quyết toán VND** | So giá trị số chính xác sau chuẩn hóa đơn vị theo hợp đồng | Không tự cho phép sai khác vài nghìn đồng |
| **Cân nặng đo bằng cân** | `abs(measured - reference) <= tolerance` với dung sai có căn cứ | Phải ghi độ phân giải, hiệu chuẩn và sai số của cả hai thiết bị |
| **Thời điểm giao hàng** | So thời điểm tuyệt đối và mức sai số timestamp được thỏa thuận | Khác múi giờ/độ chính xác giây có thể tạo FAIL giả |
| **Mã định danh** | So mã chuẩn hóa theo contract và entity resolution đáng tin | Không thay mã bằng so khớp gần đúng nếu có thể nhầm người |
| **Địa chỉ** | Phân tách thành thành phần, kiểm tra nguồn có thẩm quyền và ngữ nghĩa địa chỉ | Cách viết khác nhau không nhất thiết là sai; geocoding cũng có sai số |
| **Phân loại thủ công** | So với nhãn đã thẩm định, có thể dùng nhiều người gán nhãn | Bất đồng người đánh giá, định nghĩa nhãn và độ phủ cần được công bố |

Với phép đo có dung sai, cần nêu rõ công thức. Ví dụ:

\[
\Delta = |x_{\text{observed}}-x_{\text{reference}}|,\quad
\text{PASS nếu } \Delta \le \epsilon
\]

Trong đó \(\epsilon\) là **dung sai được chủ nghiệp vụ phê duyệt**, có đơn vị cùng với x. Đối với số gần 0, tỷ lệ sai số tương đối \(\Delta/|x_{\text{reference}}|\) có thể không xác định hoặc tăng quá lớn; cần quy định cách xử lý x_ref = 0, không dùng phép chia mù.

**Quan trọng:** trước khi tính chênh lệch, các đại lượng phải cùng **định nghĩa nghiệp vụ, đơn vị, tỷ giá nếu có, thời điểm hiệu lực và trạng thái giao dịch**. So số tiền đặt hàng với số tiền quyết toán sau phí/hoàn tiền mà không quy đổi sẽ tạo nhiều lỗi giả.

## 12. Độ phủ, thiên lệch mẫu và giới hạn suy luận

Ngay cả khi nguồn tham chiếu có chất lượng cao, **không phải mọi bản ghi đều có thể xác minh**. Có thể có nguồn không cung cấp chứng từ, người dùng không đồng ý xác minh, giao dịch chưa hoàn tất hoặc bằng chứng đến quá muộn.

### 12.1. Báo tỷ lệ accuracy cùng độ phủ

Với ba outcome PASS/FAIL/UNKNOWN:

\[
\text{Verified accuracy} =
\frac{N_{\text{PASS}}}{N_{\text{PASS}} + N_{\text{FAIL}}}
\quad \text{nếu mẫu số > 0}
\]

\[
\text{Verification coverage} =
\frac{N_{\text{PASS}}+N_{\text{FAIL}}}
{N_{\text{PASS}}+N_{\text{FAIL}}+N_{\text{UNKNOWN}}}
\quad \text{nếu mẫu số > 0}
\]

NOT_APPLICABLE không nằm trong mẫu số nào. Nếu nguồn tham chiếu bị thiếu trên phần lớn bản ghi, **accuracy được chấm có thể cao nhưng coverage thấp**. Dashboard nên hiển thị **đồng thời hai tỷ lệ, số lượng tuyệt đối, phạm vi và thời gian đánh giá**.

### 12.2. Mẫu xác minh không ngẫu nhiên

Giả sử 100 giao dịch được chọn để đối soát vì đã có khiếu nại, trong khi 10.000 giao dịch không khiếu nại chưa được xác minh. Nếu 40/100 dòng khớp, ta biết **accuracy của tập được kiểm tra = 40%**, nhưng không có quyền suy rằng **40% của toàn bộ 10.100 giao dịch** là đúng.

Lý do: cách chọn mẫu đã ưu tiên những giao dịch có dấu hiệu bất thường. Trong các bài kiểm định tổng thể, phải nêu **thiết kế lấy mẫu**, phân tầng nguồn/nhóm rủi ro, kích thước mẫu và phương pháp suy rộng (nếu có). Một khoảng tin cậy thống kê không tự giải quyết thiên lệch chọn mẫu có hệ thống.

### 12.3. Bản thân ground truth có sai số

Khi nhãn do con người xác nhận, hai người có thể không đồng ý. Khi thiết bị đo là tham chiếu, nó cũng có dung sai và cần hiệu chuẩn. Khi kiểm tra ảnh vệ tinh hoặc vị trí địa lý, thời điểm chụp có thể không phù hợp với thời điểm cần đánh giá.

Do đó có thể lưu **reference_quality_score**, `method`, `confidence` hoặc cấp xác minh đã qua phê duyệt, nhưng không coi các điểm này là xác suất chính xác thật nếu chưa có cơ sở hiệu chuẩn. Có thể phân chia:

- **CONFIRMED**: đạt tiêu chuẩn bằng chứng đã thỏa thuận.
- **PROVISIONAL**: bằng chứng tạm, không đủ cho metric chính thức.
- **DISPUTED**: nhiều bằng chứng có mâu thuẫn cần điều tra.
- **UNVERIFIABLE**: không thể thu thập chứng cứ với nguồn hiện tại.

Các trạng thái này là **metadata của bằng chứng**; trong phép chấm accuracy chính thức, ba trạng thái cuối thường dẫn tới UNKNOWN hoặc hàng chờ review theo policy.

## 13. Lý do một phép đối chiếu có thể cho kết luận sai

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng dữ liệu được copy từ chính nguồn cần kiểm tra | Khớp giả tạo, tự xác minh vòng lặp | Kiểm tra lineage và sự độc lập của tham chiếu |
| Lấy giá trị tham chiếu mới nhất cho sự kiện lịch sử | Đánh dấu sai khi thuộc tính đã thay đổi hợp lệ | Đối chiếu theo valid time và snapshot as-of |
| Ghép theo tên gần giống khi có nhiều người trùng tên | FAIL giả hoặc PASS sai thực thể | Khóa chuẩn, xác minh thực thể hoặc kiểm duyệt match |
| Kết luận FAIL khi không có chứng từ | Nhầm thiếu bằng chứng với sai dữ liệu | Kết quả UNKNOWN, theo dõi coverage |
| Cho PENDING cùng giá trị thành PASS | Chứng cứ chưa chốt có thể thay đổi | Chỉ dùng bằng chứng đạt trạng thái đã phê duyệt |
| Tin hai hệ thống khớp là accuracy cao | Cùng một upstream có thể sai | Phân biệt consistency và accuracy |
| So giá trị không cùng đơn vị/trạng thái | Ví dụ giá trước giảm so với tiền thực thu | Chuẩn hóa và căn chỉnh theo nghĩa nghiệp vụ |
| JOIN nhiều chứng từ vào một đơn rồi COUNT dòng | Nhân mẫu số, làm lệch tỷ lệ | Định danh một chứng cứ hợp lệ hoặc gắn REFERENCE_CONFLICT |
| Bỏ UNKNOWN khi công bố tỷ lệ tổng | Người dùng hiểu nhầm accuracy trên toàn bộ dữ liệu | Báo coverage, PASS/FAIL/UNKNOWN và mẫu số |
| Ngầm chọn dung sai để đạt KPI | Che khuất sai lệch thực | Quy định sai số trước khi xem kết quả |
| Không lưu phiên bản tham chiếu | Không tái lập được kết luận khi nguồn bị sửa | Snapshot, valid time, evidence version và result version |
| Tự sửa dữ liệu theo nguồn tham chiếu chưa xác minh | Có thể đưa sai lệch vào dữ liệu gốc | Điều tra, phê duyệt và giữ bản trước/sau |

## 14. Đưa xác minh accuracy vào pipeline

Một pipeline kiểm soát có thể gồm:

~~~mermaid
flowchart TD
    A["Dữ liệu đích + snapshot và thời gian nghiệp vụ"] --> B["Kiểm tra cấu trúc, biểu diễn, khóa và tính đầy đủ"]
    C["Nguồn tham chiếu + provenance + phiên bản"] --> D["Đánh giá độ tin cậy, phê duyệt và thời gian hiệu lực"]
    B --> E{"Ghép đúng thực thể và thời điểm?"}
    D --> E
    E -- "Không đủ hoặc xung đột" --> U["UNKNOWN / NEEDS_REVIEW"]
    E -- "Có" --> F{"Đủ chuẩn bằng chứng độc lập?"}
    F -- "Không" --> U
    F -- "Có" --> G["So sánh theo đơn vị/dung sai đã thỏa thuận"]
    G --> H["PASS hoặc FAIL + sai lệch + chứng cứ"]
    U --> I["Lưu reason_code, owner và độ phủ"]
    H --> I
    I --> J["Tổng hợp metric theo kỳ / nhóm / rule_version"]
    J --> K["Điều tra, khắc phục, backfill và báo cáo phiên bản"]
~~~

Các bước áp dụng thực tế:

1. **Xác định mục tiêu:** thuộc tính cần phản ánh điều gì? “Giá trị đúng” ở giai đoạn đặt, thanh toán hay quyết toán?
2. **Đánh giá nguồn chứng cứ:** nguồn có thẩm quyền đúng thuộc tính, độc lập, đúng phạm vi và phiên bản không?
3. **Khóa tập được kiểm tra:** ghi `event_at`, cửa sổ nghiệp vụ, `evaluated_at` và snapshot của dữ liệu đích.
4. **Ghép và xác minh:** kiểm tra đúng khóa giao dịch, thời gian hiệu lực và tình trạng phê duyệt.
5. **Chấm outcome:** PASS/FAIL/UNKNOWN; giữ reason_code và đo sự khác biệt có đơn vị.
6. **Phân loại khắc phục:** sửa mapping/đơn vị, yêu cầu chứng từ, điều tra trường hợp tranh chấp, hoặc sửa dữ liệu khi có phê duyệt.
7. **Tính lại theo phiên bản:** lưu dấu vết kết quả cũ, bằng chứng mới và lý do phát hành lại.

Một số lỗi accuracy có thể cần **quarantine** để tránh đưa số liệu sai vào báo cáo tài chính. Nhưng một dòng UNKNOWN không nhất thiết bị xóa hoặc coi là sai: chính sách chặn/phát cảnh báo phải dựa trên rủi ro nghiệp vụ và hạn xác minh. Dù vậy, đối với nghiệp vụ nhạy cảm, UNKNOWN có thể phải **giữ lại chưa xử lý** cho đến khi có bằng chứng đủ tin cậy.

### 14.1. Metadata nên giữ

Một kết quả `dq_accuracy_check` có thể lưu:

| Nhóm | Trường minh họa |
|---|---|
| Bản ghi | `run_id`, `record_id`, `subject_key`, `source_system` |
| Thời gian | `event_at`, `evaluated_at`, `reference_valid_from/to`, `reference_available_at` |
| Bằng chứng | `reference_id`, `reference_version`, `reference_source`, `evidence_status`, `provenance_ref` |
| Quy tắc | `rule_id/version`, `unit`, `comparison_method`, `tolerance` |
| Kết quả | `outcome`, `reason_code`, `difference`, `verification_scope` |
| Quản trị | `owner`, `remediation_status`, `result_version` |

Tránh ghi giá trị cá nhân hoặc tài chính nguyên văn vào các log không được bảo vệ. Mã định danh và tham chiếu chứng cứ đủ để người có quyền truy vết tới hệ thống được kiểm soát truy cập.

## 15. Bài tập ứng dụng

Một hệ thống theo dõi cân nặng bưu kiện có `warehouse_weight_kg` và `carrier_weight_kg`. Chủ dữ liệu đã phê duyệt **dung sai tuyệt đối 0,05 kg**, chỉ chấp nhận kết quả cân của nhà vận chuyển khi thiết bị đã hiệu chuẩn và bản ghi có cùng `shipment_id` và thời điểm bàn giao.

| Bưu kiện | Cân kho (kg) | Cân đối chiếu (kg) | Trạng thái chứng cứ | Cùng phiên bàn giao? |
|---|---:|---:|---|---|
| S1 | 1,20 | 1,22 | APPROVED, hiệu chuẩn | Có |
| S2 | 2,00 | 2,10 | APPROVED, hiệu chuẩn | Có |
| S3 | 3,50 | — | Chưa có chứng cứ | — |
| S4 | 0,80 | 0,79 | PENDING | Có |
| S5 | 5,00 | 5,00 | Sao chép từ bảng kho | Có |
| S6 | 1,00 | 1,04 | APPROVED, hiệu chuẩn | **Không** |

**Yêu cầu**

1. Với từng bưu kiện, chấm **PASS / FAIL / UNKNOWN**, ghi reason_code và số chênh lệch nếu đủ chứng cứ.
2. Tính **verified accuracy** và **verification coverage** trong toàn bộ sáu bưu kiện.
3. Nếu một người nói “tất cả số cân đều dương nên accuracy = 100%”, hãy chỉ ra nhầm lẫn về chiều chất lượng.
4. Nếu có hai biên bản APPROVED cho S2 ở cùng thời điểm nhưng một bản ghi 2,10 và một bản ghi 2,00, có nên chọn giá trị gần với cân kho hơn để PASS không?
5. Nếu chứng từ của S3 chỉ xuất hiện sau khi dashboard đã chốt, cần làm gì để không mất khả năng tái lập báo cáo cũ?
6. Nêu ít nhất **sáu thuộc tính** để một chứng cứ cân nặng được coi là có thể dùng làm tham chiếu.

### Đáp án gợi ý

1. **S1 PASS** vì \(|1,20 - 1,22| = 0,02 \le 0,05\); **S2 FAIL** vì \(|2,00 - 2,10| = 0,10 > 0,05\); **S3 UNKNOWN** (NO_REFERENCE); **S4 UNKNOWN** (PENDING); **S5 UNKNOWN** (NOT_INDEPENDENT); **S6 UNKNOWN** (REFERENCE_TIME_MISMATCH hoặc WRONG_SESSION), dù chênh lệch 0,04.
2. Có **2** bưu kiện đủ chứng cứ: S1 PASS, S2 FAIL. **Verified accuracy = 1/2 = 50%**; **coverage = 2/6 ≈ 33,33%**. Không suy 50% của cả sáu là chính xác.
3. Cân nặng dương chỉ cho biết **validity theo miền**; không chứng minh khớp số đo thực tế.
4. **Không.** Nguồn tham chiếu đang xung đột; đánh dấu `REFERENCE_CONFLICT` và yêu cầu giải quyết bằng provenance/phiên bản/thiết bị đáng tin, không chọn để làm đẹp KPI.
5. Lưu `evaluated_at`, snapshot/version của chứng cứ và kết quả cũ; khi xác minh được có thể **phát hành RESTATED** với phiên bản mới và lý do, không âm thầm sửa lịch sử.
6. Ví dụ: `reference_id`, `shipment_id`, `weight_kg`, đơn vị/độ phân giải, trạng thái phê duyệt, mã thiết bị, hồ sơ hiệu chuẩn, thời điểm cân/hiệu lực, thời điểm chứng cứ xuất hiện, nguồn phát hành, provenance, phiên bản và người phê duyệt.

## 16. Ghi nhớ

- **Accuracy** là mối quan hệ giữa dữ liệu và sự việc được mô tả, **không chỉ là đúng định dạng hoặc khớp một bản copy**.
- **Ground truth** cần được xác định theo **đối tượng, thuộc tính, thời gian hiệu lực, nguồn chứng cứ và mức tin cậy**; bản thân nó cũng có giới hạn.
- Chỉ kết luận **PASS/FAIL** khi có chứng cứ đủ điều kiện. Trường hợp thiếu, PENDING, không độc lập hoặc xung đột phải được xử lý rõ ràng dưới dạng **UNKNOWN/REVIEW**.
- Báo đồng thời **verified accuracy**, **verification coverage**, số **PASS/FAIL/UNKNOWN** và cỡ mẫu; không suy rộng tùy tiện từ phần đã xác minh sang toàn bộ dữ liệu.
- Trước khi sửa dữ liệu, đối chiếu đúng **khóa thực thể, đơn vị, thời gian hiệu lực, phiên bản và phương pháp so sánh**.
- SQL/Java giúp thực hiện và truy vết phép kiểm tra, nhưng không thay thế việc **đánh giá độ tin cậy của bằng chứng và phê duyệt của chủ nghiệp vụ**.

Trong **DATA_QUALITY**, một phép kiểm tra tính chính xác tốt không chỉ hỏi “hai giá trị có bằng nhau không?”, mà còn hỏi **“giá trị tham chiếu đến từ đâu, vì sao đáng tin, áp dụng cho sự kiện nào, tại thời điểm nào, và điều gì vẫn chưa biết?”**. Sự minh bạch về bằng chứng và giới hạn xác minh giúp tránh khẳng định sai, bảo vệ các quyết định sử dụng dữ liệu và xây dựng pipeline chất lượng có thể giải thích, cải thiện và tái lập.
