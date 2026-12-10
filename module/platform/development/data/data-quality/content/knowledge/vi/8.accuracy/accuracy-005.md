# Kiểm tra độ chính xác qua mẫu được xác minh thủ công

Một bảng đơn hàng có thể đạt **100% giá trị không rỗng**, đúng kiểu dữ liệu, đúng miền tiền và không có khóa trùng, nhưng vẫn ghi **sai người nhận hàng**, **sai số tiền đã thanh toán** hoặc **sai địa chỉ giao hàng**. Những lỗi này thường không thể chứng minh chỉ bằng kiểm tra cú pháp hay quy tắc SQL nội bộ: ta cần so sánh dữ liệu với **bằng chứng phản ánh thực tế**.

Trong chương **Tính chính xác** của mô-đun **DATA_QUALITY**, bài học này trình bày cách **đánh giá độ chính xác bằng mẫu bản ghi được con người xác minh có quy trình**. Phương pháp kết hợp data profiling, chọn mẫu có kiểm soát, bằng chứng nguồn, gán nhãn, đo chỉ số, ước lượng độ không chắc chắn, kiểm soát chất lượng bằng SQL/Java và xử lý các bản ghi sai. Đây là một phép đánh giá bổ sung cho năm chiều còn lại: **đầy đủ, hợp lệ, nhất quán, duy nhất và kịp thời**.

> **Nguyên tắc:** “Giá trị hợp lệ” không có nghĩa “giá trị đúng thực tế”; “mẫu không thấy lỗi” cũng không chứng minh rằng toàn bộ dữ liệu không có lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **accuracy** với **validity**, **completeness** và **consistency**; xác định bằng chứng đủ tin cậy để gọi là giá trị đúng.
2. Lập hợp đồng kiểm chứng gồm trường, mức hạt, mốc thời gian, nguồn tham chiếu, tiêu chí đúng/sai và mức độ nghiêm trọng.
3. Thiết kế **khung chọn mẫu**, chọn mẫu ngẫu nhiên và mẫu phân tầng; tránh suy rộng sai từ các mẫu chỉ chọn vì rủi ro.
4. Tổ chức quy trình xác minh thủ công: hướng dẫn chấm nhãn, người đánh giá, xử lý bất đồng, bằng chứng và trạng thái chưa thể kiểm chứng.
5. Dùng PostgreSQL tạo mẫu có thể tái lập, lưu kết quả xác minh và tính số lỗi theo nhóm.
6. Tính **tỷ lệ lỗi ước lượng có trọng số** khi tỷ lệ lấy mẫu khác nhau giữa các nhóm; trình bày giới hạn của suy luận thống kê.
7. Dùng Java 17+ tổng hợp kết quả và triển khai hành động điều tra, cách ly, sửa dữ liệu, đo lại và giám sát.

## 2. Chính xác khác gì với hợp lệ và nhất quán?

**Độ chính xác (accuracy)** là mức độ một giá trị hoặc biểu diễn dữ liệu phản ánh đúng đối tượng, sự kiện hay giá trị thực tế **theo định nghĩa đã thống nhất và tại thời điểm thích hợp**.

| Dữ liệu | Kiểm tra khác có thể đạt | Vấn đề về độ chính xác |
|---|---|---|
| `customer_id = C-102` | Khác rỗng, tham chiếu tới khách hàng tồn tại | Đơn thực ra thuộc **C-201** do ghép nhầm tài khoản. |
| `amount_vnd = 500000` | Số nguyên dương, trong miền cho phép | Chứng từ thanh toán có thẩm quyền cho biết **450000 VND**. |
| `delivery_city = 'Đà Nẵng'` | Thành phố hợp lệ trong danh mục | Địa chỉ giao thực tế của đơn là **Huế**. |
| `status = 'DELIVERED'` | Thuộc tập trạng thái cho phép | Sự kiện giao hàng đáng tin cậy ghi **chưa giao** tại thời điểm đối chiếu. |

- **Completeness:** có đủ trường hoặc bản ghi cần thiết không?
- **Validity:** giá trị có tuân thủ kiểu, định dạng, miền và quy tắc nghiệp vụ không?
- **Consistency:** dữ liệu có khớp giữa hệ thống hoặc bảng theo cùng định nghĩa không?
- **Uniqueness:** có vô tình nhân đôi thực thể/sự kiện không?
- **Timeliness:** dữ liệu có đủ mới để được sử dụng không?
- **Accuracy:** giá trị **có đúng thực tế cần phản ánh** không?

Nếu `raw_orders` và `fact_orders` cùng ghi sai số tiền 500.000 VND, đối soát giữa hai bảng có thể **khớp hoàn toàn**; đó là bằng chứng nhất quán nội bộ, **không** phải bằng chứng số tiền chính xác. Ngược lại, bản ghi ghi đúng giá tiền đã thanh toán nhưng được tải sau hạn báo cáo vẫn có thể **chính xác nhưng không kịp thời**.

**Mục đích sử dụng quyết định phạm vi độ chính xác cần kiểm tra.** Đơn hàng phải dùng để thanh toán đối tác có thể yêu cầu số tiền và định danh giao dịch chính xác đến từng dòng; dashboard xu hướng có thể ưu tiên tính đúng tổng tiền và quy mô sai lệch theo nhóm. Không thay một quy tắc trọng yếu bằng điểm chất lượng trung bình.

## 3. Khi nào cần xác minh thủ công?

Có thể kiểm tra tự động khi có nguồn tham chiếu đáng tin và ánh xạ rõ ràng. Nhưng xác minh thủ công hữu ích khi:

1. Sự thật cần đối chiếu nằm trong **chứng từ**, hóa đơn, bằng chứng giao nhận, hợp đồng, ghi âm được phép sử dụng hoặc tài liệu phi cấu trúc.
2. Có nhiều hệ thống báo giá trị khác nhau, cần người có chuyên môn xác định nguồn nào có thẩm quyền **ở thời điểm đó**.
3. Giá trị phải qua diễn giải nghiệp vụ, ví dụ phân loại một sự kiện, xác nhận địa chỉ, đối chiếu khoản tiền có điều chỉnh.
4. Muốn **đánh giá độc lập** độ chính xác của một quy tắc tự động hoặc mô hình gán nhãn hiện có.
5. Muốn biết lỗi thật đang lọt qua các kiểm tra syntax/validity và các bước biến đổi hay không.

**Xác minh thủ công không tự động là “ground truth”.** Hai người có thể hiểu chứng từ khác nhau; chính chứng từ cũng có thể không đầy đủ hoặc sai. Cần công bố **nguồn có thẩm quyền, mức tin cậy, thời điểm hiệu lực và cách giải quyết tranh chấp**. Khi không có bằng chứng đáng tin, trả về **UNVERIFIABLE**, không ép người kiểm tra đoán đúng/sai.

### 3.1. Khái niệm “đúng” phải được định nghĩa ở mức hạt

Giả sử kiểm tra bảng `fact_orders`, một dòng đại diện cho một đơn. Có ít nhất ba lựa chọn:

- **Field accuracy:** `amount_vnd` có đúng số tiền được định nghĩa trong hợp đồng không?
- **Record accuracy:** tất cả **các trường trọng yếu** của một đơn đều chính xác không?
- **Event accuracy:** trạng thái giao hàng có đúng ở **thời điểm phát sinh sự kiện** không?

Một bản ghi có thể đúng trường `amount_vnd` nhưng sai `customer_id`. Vì vậy, **không được gọi “tỷ lệ chính xác của bản ghi” khi chỉ kiểm tra một trường tiền**. Nếu muốn chỉ số “bản ghi hoàn toàn chính xác”, phải quy định tập trường bắt buộc và cách kết hợp kết quả ở mức dòng.

### 3.2. Bằng chứng đúng phải phù hợp thời gian

Một địa chỉ thay đổi sau ngày đặt hàng. Địa chỉ hiện tại trong bảng khách hàng **không tự chứng minh** địa chỉ tại thời điểm tạo đơn bị sai. Tương tự, việc sổ cái được sửa ngày hôm sau không có nghĩa phiên bản dữ liệu hôm qua sai theo cùng định nghĩa.

Mỗi phiếu kiểm chứng nên có **event_time**, **snapshot_as_of**, **evidence_as_of** và thời điểm kiểm chứng. Phải xác định đang so **sự thật tại thời điểm giao dịch**, **trạng thái hiện tại** hay **giá trị được hiệu chỉnh sau này**. Nếu hai bên khác thời điểm, đánh dấu cần điều tra thay vì vội kết luận lỗi.

## 4. Thiết kế hợp đồng kiểm chứng thủ công

Trước khi rút mẫu, hãy thống nhất một **accuracy verification contract** có phiên bản:

| Thành phần | Ví dụ |
|---|---|
| `check_id` | `PAID_ORDER_AMOUNT_ACCURACY` |
| `check_version` | `1.0.0` |
| Dataset và snapshot | `fact_orders`, `snapshot_id = S-2026-12-10` |
| Mức hạt | Một `(source_system, source_row_id)` đại diện cho một đơn đã thanh toán |
| Phạm vi | Chỉ `status = 'PAID'`, batch đã chốt; loại trừ trường hợp chưa đủ thời điểm quyết toán |
| Giá trị được kiểm | `amount_vnd` trong bảng đích |
| “Đúng” nghĩa là gì? | Khớp `settled_vnd` trên chứng từ cuối cùng sau khi xác minh phí/chiết khấu/hoàn tiền |
| Nguồn chứng cứ | Chứng từ thanh toán được phê duyệt, có ID và bản chụp/phiên bản |
| Đơn vị và dung sai | VND, theo công thức làm tròn đã phê duyệt; ví dụ chênh **0 VND** |
| Kết quả kiểm chứng | `CORRECT`, `WRONG`, `UNVERIFIABLE`; chưa hoàn tất là `PENDING` |
| Hành động lỗi trọng yếu | Báo sự cố và chặn tập dữ liệu có liên quan theo chính sách |
| Chủ sở hữu | Nhóm nghiệp vụ thanh toán và nhóm dữ liệu |
| Truy vết | `sample_id`, `reviewer_id`, `evidence_ref`, `adjudication_version`, thời gian |

Những tên bảng, nguồn chứng cứ và ngưỡng trên là **giả định để học**, không phải chính sách chung cho mọi hệ thống. Nếu đơn hàng có nhiều lần thu hoặc hoàn tiền, phải xác định **tổng chứng từ phù hợp**, không coi bất kỳ dòng sổ cái đơn lẻ nào là giá trị đúng mặc định.

### 4.1. Phân loại lỗi để có thể hành động

Bên cạnh nhãn đúng/sai, nên dùng mã nguyên nhân như:

| `reason_code` | Ý nghĩa | Hành động điều tra |
|---|---|---|
| `WRONG_CUSTOMER_MAPPING` | Ghép nhầm khách hàng | Kiểm tra khóa JOIN và lịch sử gộp tài khoản |
| `WRONG_AMOUNT` | Số tiền lệch chứng từ có thẩm quyền | Truy công thức, hoàn trả, tỷ giá, phí và làm tròn |
| `STALE_SOURCE_VALUE` | Giá trị phản ánh phiên bản cũ thay vì mốc cần dùng | Kiểm tra CDC, thời gian hiệu lực và watermark |
| `WRONG_EVENT_STATUS` | Trạng thái không phản ánh sự kiện thật | So nhật ký sự kiện độc lập và thứ tự cập nhật |
| `INSUFFICIENT_EVIDENCE` | Không thể xác định đúng/sai | Thu thập thêm chứng cứ, không đoán nhãn |

Mã lỗi giúp phân tích xu hướng, nhưng **đừng đồng nhất nguyên nhân giả định với nguyên nhân gốc đã chứng minh**. Sau điều tra mới gắn nguyên nhân đã xác minh.

## 5. Chọn mẫu đại diện: khảo sát ai và bao nhiêu dòng?

Dữ liệu lớn có thể chứa hàng triệu bản ghi, không thể xác minh thủ công tất cả. Vì vậy cần xác định **khung chọn mẫu (sampling frame)**: tập chính xác các bản ghi *có cơ hội được chọn*, theo snapshot và phạm vi đã đóng băng.

### 5.1. Quy trình dựng khung chọn mẫu

1. **Đóng snapshot:** chọn `snapshot_id`, thời điểm chốt, schema, rule version và các nguồn tham chiếu. Không trộn bản ghi nạp lại sau đó vào khung gốc.
2. **Kiểm tra mức hạt:** một `source_row_id` không được đại diện cho hai đơn khác nhau trong cùng nguồn và snapshot. Khắc phục khóa trùng trước khi rút mẫu.
3. **Xác định tập đủ điều kiện:** ví dụ đơn `PAID` đã hoàn tất đối soát; ghi số dòng bị loại theo từng điều kiện.
4. **Dựng nhóm cần bảo đảm quan sát:** nguồn, khu vực, sản phẩm, kênh ứng dụng, thời gian, giá trị giao dịch hoặc nhóm rủi ro.
5. **Chọn phương pháp và kích thước:** chọn mẫu ngẫu nhiên đơn giản hoặc phân tầng; dùng mẫu rủi ro bổ sung để tìm lỗi nguy hiểm.
6. **Lưu danh sách đã chọn:** giữ `sample_id`, danh sách khóa, seed, thuật toán chọn, dân số mỗi nhóm và bằng chứng về phiên bản dữ liệu.

Nếu nguồn chưa nạp đủ, việc lấy mẫu từ `fact_orders` sẽ **không thể kiểm tra các đơn chưa bao giờ xuất hiện**. Do đó phải có kiểm tra completeness độc lập bằng manifest hoặc hệ thống có thẩm quyền. Một mẫu đại diện của **dữ liệu đã nhận** không đương nhiên đại diện cho **mọi sự kiện đã xảy ra**.

### 5.2. Các cách lấy mẫu và giới hạn

| Phương pháp | Điểm mạnh | Rủi ro/cách sử dụng |
|---|---|---|
| Ngẫu nhiên đơn giản từ tập đã chốt | Dễ giải thích và ước lượng tỷ lệ chung nếu mọi dòng có xác suất chọn bằng nhau | Nhóm nhỏ nhưng rủi ro cao có thể không xuất hiện trong mẫu |
| **Phân tầng ngẫu nhiên** theo nguồn/khu vực | Bảo đảm mỗi tầng đủ quan sát; có thể tính ước lượng chung có trọng số | Phải biết dân số từng tầng và dùng **trọng số đúng** khi gộp |
| Lấy mẫu theo rủi ro (tiền lớn, thay đổi bất thường, nghi ngờ gian lận) | Hiệu quả để phát hiện lỗi nghiêm trọng | **Không được suy rộng tỷ lệ lỗi của mẫu này thành tỷ lệ toàn dân số** nếu không biết xác suất chọn |
| Lấy mẫu thuận tiện hoặc do người đánh giá tự chọn | Nhanh cho điều tra một trường hợp | Có thiên lệch chọn mẫu; không đại diện |
| Chọn mẫu định kỳ theo thời gian | Dễ quan sát các đợt khác nhau | Có thể bỏ sót chu kỳ hoặc trùng nhịp dữ liệu; cần kiểm tra mùa vụ |

Có thể vận hành **hai luồng song song**: mẫu xác suất để ước lượng độ chính xác tổng thể, và mẫu có chủ đích để tìm lỗi rủi ro cao. Báo cáo phải **tách kết quả của hai luồng**, không cộng chung số đếm rồi tạo tỷ lệ “chính xác của hệ thống”.

### 5.3. Kích thước mẫu và độ không chắc chắn

Với **mẫu ngẫu nhiên đơn giản**, dân số đủ lớn, mỗi lần kiểm chứng là nhị phân đúng/sai và giả định xấp xỉ độc lập, công thức lập kế hoạch thường gặp:

\[
n_0 \approx \frac{z^2 p(1-p)}{e^2}
\]

Trong đó `z` là giá trị chuẩn ứng với mức tin cậy (xấp xỉ **1,96** ở 95%), `p` là tỷ lệ lỗi dự kiến và `e` là biên sai số tuyệt đối mong muốn. Khi chưa biết `p`, lấy `p=0,5` cho thiết kế bảo thủ nhất: với `e=0,05`, `n_0 ≈ 385`.

**Con số 385 không phải bảo đảm “chất lượng 95%”.** Đây chỉ là xấp xỉ cho sai số lấy mẫu của một **tỷ lệ** dưới điều kiện thiết kế. Khi dân số nhỏ, có thể xét hiệu chỉnh dân số hữu hạn; khi phân tầng, lấy mẫu cụm, tỷ lệ lỗi rất thấp, dữ liệu có sự phụ thuộc hoặc có nhiều mẫu không xác minh được, cần điều chỉnh theo thiết kế thực tế.

Một kết quả **0 lỗi trong 50 mẫu** không có nghĩa dữ liệu chính xác 100%. Đối với lỗi hiếm nhưng hậu quả lớn, việc chỉ tăng mẫu kiểm tra không thay thế được quy tắc ngăn lỗi ở mức toàn bộ dữ liệu. Khi cần công bố độ tin cậy của ước lượng, hãy tính **khoảng tin cậy phù hợp thiết kế** (chẳng hạn Wilson cho tỷ lệ của mẫu ngẫu nhiên đơn giản, hoặc ước lượng có trọng số và phương sai phân tầng), thay vì chỉ hiển thị một tỷ lệ làm tròn.

## 6. Quy trình xác minh thủ công có kiểm soát

Một quy trình đánh giá độc lập gồm các bước:

1. **Khóa mẫu và hướng dẫn chấm:** xác định snapshot, khóa bản ghi, định nghĩa `CORRECT/WRONG/UNVERIFIABLE`, các tình huống biên và thẩm quyền của chứng cứ.
2. **Chuẩn bị phiếu kiểm chứng:** chỉ hiển thị những trường và bằng chứng cần thiết; phân quyền, che thông tin cá nhân và ghi thời điểm hiệu lực. Tránh đưa sẵn kết luận của thuật toán cho người kiểm tra nếu có thể tạo thiên lệch xác nhận.
3. **Người đánh giá số một:** tra chứng từ và gắn nhãn từng trường được giao, kèm `reason_code` và `evidence_ref`. Nếu chứng cứ không đủ, gắn `UNVERIFIABLE`.
4. **Kiểm tra độc lập:** một số hoặc toàn bộ mẫu quan trọng được người thứ hai đánh giá độc lập theo cùng hướng dẫn. Đo tỷ lệ đồng thuận và phân tích bất đồng; tỷ lệ đồng thuận cao chưa chắc là đúng nếu cả hai dùng cùng chứng cứ sai.
5. **Phân xử (adjudication):** người có thẩm quyền giải quyết bất đồng, quyết định nhãn cuối cùng hoặc `UNVERIFIABLE` và lưu lý do, phiên bản cùng dấu vết hai nhận định ban đầu.
6. **Chốt nhãn và tính chỉ số:** chỉ dùng **một nhãn cuối cùng cho mỗi (sample, record, field)**. Phân biệt `PENDING` (chưa xong) với `UNVERIFIABLE` (đã kiểm nhưng không có đủ bằng chứng).
7. **Phát hành kết luận:** báo tỷ lệ lỗi, dân số, cỡ mẫu, độ bao phủ kiểm chứng, số không xác minh được, độ không chắc chắn và danh sách lỗi trọng yếu.
8. **Xử lý lỗi và hiệu chỉnh:** ghi incident, đối chiếu raw/staging/fact, sửa ở nguồn có thẩm quyền, chạy lại idempotent, đo lại và theo dõi lỗi tái diễn.

**Không sửa dữ liệu đang được đánh giá trước khi chụp lại bằng chứng gốc.** Nếu sửa ngay giá trị sai trong bảng mẫu, ta có thể làm mất khả năng giải thích vì sao lần đánh giá trước đã báo lỗi. Cần giữ bản gốc, bản sửa, người phê duyệt và thời điểm thay đổi theo chính sách lưu trữ.

### 6.1. Kiểm soát chất lượng người đánh giá

Mỗi người đánh giá cần được huấn luyện bằng **bộ ví dụ đã thống nhất**, gồm trường hợp đúng, sai rõ ràng, sai có tranh chấp và không đủ bằng chứng. Định kỳ đưa lại một số mẫu đã biết kết quả để kiểm tra độ ổn định; nếu xuất hiện khác biệt lớn theo reviewer hoặc giai đoạn, cần hiệu chỉnh hướng dẫn.

Nếu tính **Cohen's kappa** hoặc các thống kê đồng thuận, phải nhớ chúng đo **mức đồng thuận giữa người đánh giá**, không trực tiếp là độ chính xác so với thực tế. Không dùng một điểm đồng thuận để thay thế phân xử khi chứng cứ còn mâu thuẫn.

## 7. Thực hành PostgreSQL: rút mẫu có thể tái lập

Giả sử bảng `raw_orders` có các cột:

```text
raw_orders(
    snapshot_id TEXT,
    source_system TEXT,   -- WEB hoặc PARTNER
    source_row_id TEXT,
    status TEXT,          -- PAID...
    amount_vnd NUMERIC(18,2),
    event_ts TIMESTAMPTZ
)
```

Mỗi cặp `(snapshot_id, source_system, source_row_id)` phải duy nhất; `source_system` và `source_row_id` không rỗng. Trước khi lấy mẫu, kiểm tra cả tính duy nhất, phạm vi `PAID`, sự hoàn tất của snapshot và sự ổn định của các tham chiếu.

### 7.1. Đếm số dòng trong từng nhóm

```sql
-- PostgreSQL 15+. $1 là snapshot_id đã chốt.
SELECT
    source_system,
    COUNT(*) AS population_rows
FROM raw_orders
WHERE snapshot_id = $1
  AND status = 'PAID'
GROUP BY source_system
ORDER BY source_system NULLS FIRST;
```

Nếu một nguồn dự kiến nhưng **không xuất hiện**, kết quả `GROUP BY` không tạo ra nhóm đó. Phải đối chiếu với danh mục nguồn/manifest; không xem nguồn vắng mặt là nhóm có 0 lỗi.

### 7.2. Chọn 50 dòng mỗi nguồn bằng thứ tự băm ổn định

Một mẫu phân tầng có thể dùng thuật toán sắp xếp theo hash với seed đã lưu. `$2` là số dòng cần lấy trong **mỗi nguồn**; `$3` là chuỗi seed của lần lấy mẫu:

```sql
WITH ranked AS (
    SELECT
        snapshot_id,
        source_system,
        source_row_id,
        amount_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY source_system
            ORDER BY MD5(
                $3::text || '|' || snapshot_id || '|' ||
                source_system || '|' || source_row_id
            ), source_row_id
        ) AS sample_rank,
        COUNT(*) OVER (
            PARTITION BY source_system
        ) AS population_in_source
    FROM raw_orders
    WHERE snapshot_id = $1
      AND status = 'PAID'
)
SELECT
    snapshot_id, source_system, source_row_id,
    amount_vnd, sample_rank, population_in_source
FROM ranked
WHERE sample_rank <= $2
ORDER BY source_system, sample_rank;
```

**Điều kiện để diễn giải mẫu đúng:**

- Giữ **snapshot bất biến**, seed, mã hash, bộ lọc, thuật toán và khóa duy nhất; cùng đầu vào và seed phải tạo lại đúng danh sách. Đây là cách chọn *giả ngẫu nhiên có thể tái lập*, không mặc nhiên là phương án thích hợp cho yêu cầu ngẫu nhiên có kiểm toán pháp lý hoặc an ninh.
- Kiểm tra tất cả tầng cần lấy đều có dân số dương; nếu tầng có ít hơn 50 dòng, sẽ lấy toàn bộ tầng đó, và phải ghi xác suất chọn tương ứng.
- Nếu chọn 50 dòng ở WEB và 50 ở PARTNER dù WEB có dân số lớn hơn nhiều, đó là **lấy mẫu không cân đối**. Không coi 100 dòng được rút là mẫu ngẫu nhiên đơn giản của toàn dân số.
- Không thực hiện `JOIN` một-nhiều trước bước `ROW_NUMBER`; điều này có thể khiến một đơn có nhiều cơ hội được chọn.
- Lưu danh sách khóa mẫu vào kho có phiên bản; không rút mẫu mới sau khi đã thấy tỷ lệ lỗi chỉ để đạt con số đẹp.

Với bảng lớn, sắp xếp hash trên toàn bộ tập có thể tốn chi phí. Hệ thống sản xuất có thể dùng reservoir sampling theo tầng hoặc thuật toán rút mẫu phân tán có khả năng tái lập, nhưng phải **chứng minh xác suất chọn và truy vết cùng snapshot**.

## 8. Lưu nhãn xác minh và đo kết quả bằng SQL

Thiết kế minh họa tách **danh sách bản ghi đã chọn** và **nhãn cuối cùng đã phân xử**. Không cần lưu nội dung chứng từ nhạy cảm trong bảng metric.

```sql
CREATE TABLE dq_accuracy_sample (
    sample_id TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    sample_rank BIGINT NOT NULL,
    PRIMARY KEY (sample_id, source_system, source_row_id),
    UNIQUE (sample_id, source_system, sample_rank)
);

CREATE TABLE dq_accuracy_adjudication (
    sample_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    field_name TEXT NOT NULL,
    verdict TEXT NOT NULL
        CHECK (verdict IN ('CORRECT', 'WRONG', 'UNVERIFIABLE')),
    reason_code TEXT,
    evidence_ref TEXT,
    adjudication_version TEXT NOT NULL,
    adjudicated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        sample_id, source_system, source_row_id, field_name
    ),
    FOREIGN KEY (sample_id, source_system, source_row_id)
        REFERENCES dq_accuracy_sample (
            sample_id, source_system, source_row_id
        )
);
```

Một dòng `dq_accuracy_sample` chỉ đại diện cho **một sự kiện được chọn**; một trường có đúng **một nhãn phân xử hiện hành**. Nếu cần lưu cả hai vòng review và các lần phân xử, phải có bảng lịch sử **append-only** riêng; bản minh họa trên chỉ giữ trạng thái cuối cùng. Không dùng bảng kết quả cuối để xóa bằng chứng về các ý kiến bất đồng.

### 8.1. Tính số đúng/sai/chưa thể xác minh theo nguồn

Giả sử mẫu được định danh bằng `$1` và đang kiểm tra trường `amount_vnd`. Dòng chưa có nhãn cuối cùng được xem là **PENDING**, không phải **UNVERIFIABLE**:

```sql
WITH labels AS (
    SELECT
        s.source_system,
        s.source_row_id,
        COALESCE(a.verdict, 'PENDING') AS verdict
    FROM dq_accuracy_sample AS s
    LEFT JOIN dq_accuracy_adjudication AS a
      ON a.sample_id = s.sample_id
     AND a.source_system = s.source_system
     AND a.source_row_id = s.source_row_id
     AND a.field_name = 'amount_vnd'
    WHERE s.sample_id = $1
)
SELECT
    source_system,
    COUNT(*) AS sampled_rows,
    COUNT(*) FILTER (WHERE verdict = 'CORRECT')
        AS verified_correct,
    COUNT(*) FILTER (WHERE verdict = 'WRONG')
        AS verified_wrong,
    COUNT(*) FILTER (WHERE verdict = 'UNVERIFIABLE')
        AS unverifiable,
    COUNT(*) FILTER (WHERE verdict = 'PENDING')
        AS pending,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE verdict = 'WRONG')
        / NULLIF(
            COUNT(*) FILTER (
                WHERE verdict IN ('CORRECT', 'WRONG')
            ), 0
        ),
        2
    ) AS wrong_pct_among_verifiable
FROM labels
GROUP BY source_system
ORDER BY source_system;
```

**Chú ý mẫu số:** `wrong_pct_among_verifiable` chỉ tính các dòng có kết luận `CORRECT/WRONG`; nó không phải tỷ lệ sai chắc chắn của **toàn bộ mẫu**, đặc biệt khi các dòng không thể xác minh có cơ chế thiếu bằng chứng liên quan đến sai dữ liệu. Phải công bố **`unverifiable` và `pending` riêng**.

Với việc kiểm chứng đã hoàn tất, một cách công bố thận trọng là nêu **khoảng giới hạn thuần túy do nhãn chưa xác định** (chưa phải khoảng tin cậy lấy mẫu):

```text
error_lower_bound = verified_wrong / sampled_rows
error_upper_bound = (verified_wrong + unverifiable) / sampled_rows
```

Nếu vẫn có `PENDING`, chưa được công bố kết quả đánh giá cuối cùng; có thể ghi rõ tiến độ thay vì coi những dòng chưa làm là đúng. Khoảng giới hạn trên giả định mỗi mẫu đã được xét và những dòng `UNVERIFIABLE` có thể đúng hoặc sai; nó **không phản ánh sai số chọn mẫu**.

### 8.2. Xác minh tỷ lệ đại diện của các nhóm

Trước khi gộp toàn bộ mẫu, phải lưu dân số từng nguồn của đúng snapshot. Đối với trường `amount_vnd`, một báo cáo có ích gồm:

| Nguồn | Dân số `N_h` | Mẫu `n_h` | Sai `e_h` | Tỷ lệ sai mẫu |
|---|---:|---:|---:|---:|
| WEB | 8.000 | 50 | 2 | 4% |
| PARTNER | 2.000 | 50 | 10 | 20% |
| **Tổng mẫu** | **10.000** | **100** | **12** | **12% chưa trọng số** |

Nếu **mỗi tầng được lấy ngẫu nhiên đồng xác suất**, mọi dòng đều được kiểm chứng xong và không có `UNVERIFIABLE`, ước lượng tỷ lệ sai của dân số là:

\[
\hat p_{\mathrm{error}}
  = \sum_h \frac{N_h}{N} \cdot \frac{e_h}{n_h}
\]

Ví dụ:

```text
Trọng số WEB     = 8.000 / 10.000 = 0,80
Trọng số PARTNER = 2.000 / 10.000 = 0,20

Ước lượng lỗi chung:
  0,80 × (2 / 50) + 0,20 × (10 / 50)
= 0,80 × 4%       + 0,20 × 20%
= 7,20%

Ước lượng độ chính xác của trường amount_vnd:
  100% - 7,20% = 92,80%
```

**12%** là tỷ lệ sai trong **mẫu được chọn cân bằng giữa hai nguồn**, còn **7,20%** mới là ước lượng tỷ lệ sai **của dân số 10.000 dòng** theo thiết kế phân tầng đã nêu. Không nhân 7,20% thành “chắc chắn có đúng 720 dòng sai”: đó chỉ là giá trị ước lượng, có bất định lấy mẫu. Khi có các tầng không được kiểm, mẫu theo rủi ro hoặc không đủ bằng chứng xác minh, **không áp công thức này như thể mọi điều kiện đã thỏa**.

### 8.3. Lấy kết quả dân số và mẫu từ SQL

Giả sử `$1` là `sample_id` và `$2` là `snapshot_id`. Trước khi dùng truy vấn, bảo đảm mọi dòng thuộc `sample_id` có **đúng `snapshot_id = $2`** và không có mẫu trùng; đây là yêu cầu kiểm tra tính nhất quán của mẫu:

```sql
WITH population AS (
    SELECT source_system, COUNT(*) AS population_rows
    FROM raw_orders
    WHERE snapshot_id = $2
      AND status = 'PAID'
    GROUP BY source_system
),
sample_counts AS (
    SELECT
        s.source_system,
        COUNT(*) AS sampled_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'WRONG'
        ) AS wrong_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'CORRECT'
        ) AS correct_rows,
        COUNT(*) FILTER (
            WHERE a.verdict = 'UNVERIFIABLE'
        ) AS unverifiable_rows,
        COUNT(*) FILTER (
            WHERE a.verdict IS NULL
        ) AS pending_rows
    FROM dq_accuracy_sample AS s
    LEFT JOIN dq_accuracy_adjudication AS a
      ON a.sample_id = s.sample_id
     AND a.source_system = s.source_system
     AND a.source_row_id = s.source_row_id
     AND a.field_name = 'amount_vnd'
    WHERE s.sample_id = $1
      AND s.snapshot_id = $2
    GROUP BY s.source_system
)
SELECT
    p.source_system,
    p.population_rows,
    COALESCE(sc.sampled_rows, 0) AS sampled_rows,
    COALESCE(sc.wrong_rows, 0) AS wrong_rows,
    COALESCE(sc.correct_rows, 0) AS correct_rows,
    COALESCE(sc.unverifiable_rows, 0) AS unverifiable_rows,
    COALESCE(sc.pending_rows, 0) AS pending_rows,
    ROUND(
        100.0 * p.population_rows
        / NULLIF(SUM(p.population_rows) OVER (), 0),
        2
    ) AS population_weight_pct
FROM population AS p
LEFT JOIN sample_counts AS sc USING (source_system)
ORDER BY p.source_system;
```

Truy vấn trên **không cố tạo ước lượng tổng khi thiếu một tầng**. Người vận hành chỉ tính kết quả có trọng số sau khi xác nhận: mẫu trùng khóa = 0; mọi nguồn trong khung đều có dòng được chọn; mọi dòng đã phân xử; không có hoặc đã xử lý rõ các dòng không thể xác minh; xác suất lấy mẫu trong từng nhóm phù hợp giả định. `population_weight_pct` là trọng số của **dân số**, không phải tỷ trọng mẫu.

## 9. Java 17+: tổng hợp ước lượng theo nhóm

Đoạn Java sau nhận kết quả đã được kiểm chứng hoàn tất từ các tầng của cùng một snapshot. Để minh họa cách tính, hàm **từ chối ước lượng tổng** nếu còn nhóm không có mẫu hoặc có dòng chưa xác minh được. Trong ứng dụng thật, có thể phát hành thêm các giới hạn dưới/trên, khoảng tin cậy hoặc trạng thái `UNKNOWN` tùy chính sách.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public final class ManualAccuracyEstimate {
    public record Stratum(
        String source,
        long population,
        long sampled,
        long wrong,
        long unverifiable,
        long pending
    ) {}

    public static BigDecimal weightedErrorPercent(
            List<Stratum> strata) {
        if (strata == null || strata.isEmpty())
            throw new IllegalArgumentException("No strata");

        long populationTotal = 0;
        for (Stratum s : strata) {
            if (s == null || s.source() == null
                    || s.population() <= 0
                    || s.sampled() <= 0
                    || s.sampled() > s.population()
                    || s.wrong() < 0
                    || s.unverifiable() < 0
                    || s.pending() < 0
                    || s.wrong() + s.unverifiable()
                       + s.pending() > s.sampled()) {
                throw new IllegalArgumentException(
                    "Invalid stratum counts"
                );
            }
            if (s.unverifiable() > 0 || s.pending() > 0)
                throw new IllegalArgumentException(
                    "Accuracy not fully verifiable"
                );
            populationTotal = Math.addExact(
                populationTotal, s.population()
            );
        }

        BigDecimal total = BigDecimal.valueOf(populationTotal);
        BigDecimal estimatedError = BigDecimal.ZERO;

        for (Stratum s : strata) {
            BigDecimal weight = BigDecimal.valueOf(s.population())
                .divide(total, 12, RoundingMode.HALF_EVEN);
            BigDecimal errorInStratum = BigDecimal.valueOf(s.wrong())
                .divide(BigDecimal.valueOf(s.sampled()), 12,
                        RoundingMode.HALF_EVEN);
            estimatedError = estimatedError.add(
                weight.multiply(errorInStratum)
            );
        }

        return estimatedError.multiply(BigDecimal.valueOf(100))
            .setScale(2, RoundingMode.HALF_UP);
    }

    public static void main(String[] args) {
        List<Stratum> bySource = List.of(
            new Stratum("WEB",     8000, 50,  2, 0, 0),
            new Stratum("PARTNER", 2000, 50, 10, 0, 0)
        );
        System.out.println(weightedErrorPercent(bySource));
        // 7.20
    }
}
```

Hàm minh họa tính **ước lượng điểm**, không tính khoảng tin cậy, không thay cho việc chứng minh mẫu được lấy ngẫu nhiên và không biết nhãn đúng/sai của các dòng không thể xác minh. Số lượng trong ví dụ nhỏ nên ước lượng vẫn có độ bất định đáng kể. Khi so hai kỳ, phải so cùng mức hạt, cùng rule/evidence version và dùng phương pháp khoảng tin cậy hoặc thiết kế kiểm định phù hợp; không kết luận chất lượng cải thiện chỉ từ biến động vài điểm phần trăm.

## 10. Từ kết quả xác minh đến quyết định chất lượng

Một bộ chỉ số thực tế nên giữ **nhiều số đo độc lập**:

| Chỉ số | Mẫu số/phạm vi | Ý nghĩa |
|---|---|---|
| `verified_wrong_count` | Số dòng đã phân xử `CORRECT/WRONG` | Số lỗi **đã xác minh** trong mẫu |
| `wrong_pct_among_verifiable` | `WRONG / (CORRECT + WRONG)` | Tỷ lệ sai trong phần **đủ chứng cứ**, không tự đại diện dân số |
| `unverifiable_pct` | `UNVERIFIABLE / sampled_rows` | Độ thiếu chứng cứ để kết luận |
| `review_completion_pct` | `(CORRECT + WRONG + UNVERIFIABLE) / sampled_rows` | Tiến độ chốt mẫu, phân biệt với accuracy |
| `weighted_error_estimate` | Trọng số dân số của từng tầng | Ước lượng dân số **nếu thiết kế cho phép** |
| `critical_verified_errors` | Các lỗi được xác minh có hậu quả nghiêm trọng | Cổng chặn độc lập với tỷ lệ mẫu |
| `reviewer_disagreement_pct` | Các phiếu được hai người đánh giá | Chất lượng/quy trình kiểm chứng, **không** thay cho accuracy |

Ví dụ một lỗi ghép sai khách hàng dù chỉ gặp trong 1/100 mẫu có thể yêu cầu **BLOCK** đối với quy trình ra quyết định cá nhân hoặc thanh toán. Không lấy một tỷ lệ chính xác tổng hợp cao để bù lỗi nghiêm trọng. **Ngưỡng hành động phải do chủ dữ liệu và người sử dụng phê duyệt**, có phiên bản, quy định rõ khi nào dừng, phát hành có giới hạn hoặc điều tra thêm.

### 10.1. Những trường hợp không được tự đánh dấu PASS

- Mẫu còn **PENDING** hoặc có quá nhiều `UNVERIFIABLE` nên không đủ cơ sở ước lượng.
- Khung chọn mẫu không bao gồm một nguồn quan trọng hoặc snapshot chưa đóng.
- Mẫu được lấy toàn từ những bản ghi “nghi ngờ lỗi” nhưng lại đem suy rộng kết quả cho mọi bản ghi.
- Chứng cứ không độc lập hoặc đã đổi sau khi đánh giá mà không có dấu vết phiên bản.
- Quy tắc nghiệp vụ bắt buộc đã có lỗi trọng yếu được xác minh.
- Một bảng có vẻ đúng sau biến đổi nhưng đối chiếu chứng từ cho thấy hệ thống nguồn và bảng đích cùng sai.

Khi không thể ước lượng đáng tin cậy, trả về **INSUFFICIENT_EVIDENCE/UNKNOWN**, nêu rõ thiếu gì và hành động tiếp theo. Không biến “chưa thấy lỗi” thành “đã chứng minh chính xác”.

## 11. Điều tra, cách ly và giám sát sau kiểm chứng

Sau khi có nhãn `WRONG`, người vận hành cần phân biệt **phát hiện** và **nguyên nhân**:

1. **Khoanh tác động:** xác định trường, đơn, khách hàng, nhóm nguồn, thời gian, giá trị tiền và consumer đang phụ thuộc. Tìm bản ghi tương tự ngoài mẫu bằng rule tự động nếu có.
2. **Truy vết:** so payload/chứng từ có thẩm quyền với raw → staging → fact. Xác định lỗi đã có từ nguồn, xuất hiện khi mapping/JOIN hay do dữ liệu tham chiếu cũ.
3. **Cách ly có kiểm soát:** đưa bản ghi rủi ro vào quarantine hoặc chặn những báo cáo bị ảnh hưởng; không tự sửa tiền hoặc ghép lại khách hàng khi chưa xác minh.
4. **Sửa tại nguồn đúng:** người có thẩm quyền chốt giá trị mới, giữ phiên bản trước và sau, lý do, thời điểm, bằng chứng và cách khôi phục.
5. **Chạy lại idempotent:** kiểm tra số dòng, tập khóa, kết quả đối soát và tính kịp thời. Một lần replay không được nhân đôi giao dịch.
6. **Mở rộng kiểm chứng:** nếu lỗi tập trung ở PARTNER hoặc một phiên bản ứng dụng, lấy mẫu bổ sung để **khoanh vùng sự cố**, nhưng tách mẫu điều tra khỏi mẫu dùng ước lượng tỷ lệ chung.
7. **Ngăn tái diễn:** bổ sung quy tắc SQL/Java phù hợp, kiểm tra mẫu định kỳ, theo dõi reviewer disagreement và đánh giá lại chính sách ngưỡng.

Để theo dõi theo thời gian, nên lưu `dataset`, `snapshot_id`, `sample_id`, `rule_version`, `evidence_version`, `population_N`, `sample_n`, số nhãn đúng/sai/không thể xác minh, nhóm nguồn, ước lượng, độ không chắc chắn, người phê duyệt và quyết định gate. Không lưu ảnh chứng từ nhạy cảm trong metric dashboard; thay bằng `evidence_ref` đến kho có phân quyền, mã hóa và thời hạn lưu giữ phù hợp.

### 11.1. Một lỗi “chính xác” có thể bị che bởi các kiểm tra khác

| Tình huống | Chỉ số có thể vẫn tốt | Cần kiểm tra thêm |
|---|---|---|
| Cả raw và fact cùng ghi sai giá tiền | Validity, consistency nội bộ | Đối chiếu chứng từ độc lập |
| Bảng khách hàng có khóa tham chiếu hợp lệ nhưng ghép sai người | Completeness, referential integrity | Kiểm tra danh tính theo sự kiện và bằng chứng |
| Trạng thái giao hàng hợp lệ nhưng không đúng lúc chốt | Validity | Kiểm tra mốc sự kiện, nhật ký giao vận |
| Đơn lỗi bị loại khỏi bảng đích trước khi lấy mẫu | Accuracy của phần còn lại có vẻ cao | Báo tỷ lệ quarantine và kiểm tra completeness toàn pipeline |
| Chỉ chọn đơn có chứng từ dễ tìm | Tỷ lệ sai trên mẫu có vẻ thấp | Báo `UNVERIFIABLE` và sai lệch chọn mẫu |

Bởi vậy, đánh giá độ chính xác cần phối hợp với **profiling nguồn**, **quy tắc bắt buộc**, **đối soát đầu-cuối**, **theo dõi bất thường** và kiểm chứng thủ công có thể kiểm toán.

## 12. Bài thực hành: mẫu phân tầng của đơn đã thanh toán

Một snapshot `S-01` có đúng **10.000 đơn PAID**, gồm:

| Nguồn | Dân số | Số dòng được chọn ngẫu nhiên trong tầng | Kết quả xác minh tiền |
|---|---:|---:|---|
| WEB | 8.000 | 50 | 48 CORRECT, 2 WRONG |
| PARTNER | 2.000 | 50 | 40 CORRECT, 10 WRONG |

Mẫu đã được chốt, không có `UNVERIFIABLE/PENDING`; mỗi nhóm được lấy đồng xác suất trong nhóm. Một trong hai dòng sai tiền của WEB là lỗi có thể dẫn đến hoàn tiền nhầm cho khách hàng. Một mẫu điều tra riêng lấy thêm 20 đơn PARTNER nghi ngờ bất thường và thấy 8 đơn sai.

**Yêu cầu:**

1. Tính tỷ lệ sai **trong mẫu của từng nguồn**, tỷ lệ sai chưa trọng số trên 100 mẫu và tỷ lệ sai ước lượng cho 10.000 đơn.
2. Tính tỷ lệ chính xác ước lượng của **trường tiền** và giải thích vì sao không thể kết luận chính xác tuyệt đối 92,80%.
3. Có được cộng 8 lỗi từ 20 đơn điều tra bổ sung vào 12 lỗi của mẫu xác suất rồi chia 120 để báo tỷ lệ sai toàn dân số không?
4. Nếu 5 mẫu PARTNER chuyển thành `UNVERIFIABLE` sau phân xử, tại sao không được đơn giản loại 5 dòng khỏi mẫu rồi coi tỷ lệ còn lại là đại diện?
5. Với dữ liệu dùng để quyết định hoàn tiền, nhóm vận hành cần làm gì với lỗi trọng yếu đã xác minh?
6. Liệt kê ít nhất sáu trường cần lưu để một người khác có thể tái lập phép đánh giá.

### Đáp án tham khảo

1. WEB: `2/50 = 4%`; PARTNER: `10/50 = 20%`. Tỷ lệ sai trên **mẫu 100 dòng** là `12/100 = 12%`, nhưng **không đại diện trực tiếp cho tỷ lệ của dân số** vì chọn cùng 50 mẫu từ hai nguồn khác kích thước. Trọng số là 0,8 và 0,2, nên tỷ lệ sai ước lượng = `0,8×4% + 0,2×20% = 7,20%`.
2. Độ chính xác ước lượng của **amount_vnd** = `100% - 7,20% = 92,80%`. Đây là ước lượng dựa trên mẫu, không phải số bản ghi chính xác đã biết. Cần báo cỡ mẫu, thiết kế phân tầng và độ bất định lấy mẫu.
3. **Không.** 20 dòng thêm được chọn theo nghi ngờ lỗi, không phải cùng thiết kế xác suất với mẫu ban đầu; gộp vào sẽ làm tỷ lệ báo cáo bị thiên lệch. Dùng chúng để điều tra, mở rộng quy tắc tìm lỗi hoặc tạo báo cáo riêng.
4. Các dòng thiếu chứng cứ có thể khó xác minh **vì một nguyên nhân liên quan đến việc dữ liệu sai**. Bỏ chúng làm mẫu số thay đổi và có thể gây sai lệch; cần báo `UNVERIFIABLE` và ảnh hưởng đến kết luận, có thể tìm chứng cứ bổ sung hoặc công bố giới hạn dưới/trên có nêu giả định.
5. Ghi incident, xác minh phạm vi ảnh hưởng, chặn hoặc cách ly theo chính sách thanh toán, sửa ở nguồn có thẩm quyền, kiểm tra các đơn liên quan, chạy lại và đối soát. Không chờ tỷ lệ lỗi mẫu cao mới xử lý lỗi trọng yếu.
6. Ví dụ: `snapshot_id`, hash/manifest, `sample_id`, seed và thuật toán lấy mẫu, danh sách khóa được chọn, `source_system`, dân số `N_h` và mẫu `n_h`, `rule_id/version`, `evidence_ref/as_of`, `reviewer_id`, `adjudication_version`, nhãn cuối, thời gian, các chỉ số và quyết định gate.

## 13. Ghi nhớ

**Kiểm tra độ chính xác qua mẫu được xác minh thủ công** là quy trình có thể lặp lại: **định nghĩa sự thật cần kiểm → đóng băng dữ liệu và khung mẫu → rút mẫu có xác suất rõ → xác minh dựa trên chứng cứ → phân xử và lưu nhãn → tính tỷ lệ theo thiết kế mẫu → công bố bất định → xử lý lỗi và giám sát tái diễn**. Hãy phân biệt **kết quả kiểm tra ở mẫu** với **ước lượng cho dân số**, **mẫu xác suất** với **mẫu điều tra theo rủi ro**, và **không có lỗi được tìm thấy** với **không có lỗi trong thực tế**. Độ chính xác cao chỉ có ý nghĩa khi biết điều gì đã được xác minh, bằng chứng nào được sử dụng và giới hạn nào vẫn còn.
