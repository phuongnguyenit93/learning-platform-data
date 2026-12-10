# Các chiều chất lượng và mối quan hệ giữa chúng

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt sáu chiều chất lượng dữ liệu: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
2. Chọn đúng phạm vi, quy tắc, mẫu số và nguồn đối chiếu để đo từng chiều; tránh đánh đồng dữ liệu đúng định dạng với dữ liệu đáng tin cậy.
3. Giải thích vì sao cải thiện một chiều đôi khi làm suy giảm chiều khác và chọn cách xử lý phù hợp với mục đích sử dụng dữ liệu.
4. Viết truy vấn SQL để profiling, phát hiện bản ghi lỗi và tính các chỉ số chất lượng; hiện thực một số quy tắc ở tầng ứng dụng bằng Java.
5. Thiết kế kiểm soát chất lượng tại các điểm nhận dữ liệu, biến đổi và cung cấp dữ liệu của pipeline.

## 1. Chất lượng dữ liệu là gì?

**Chất lượng dữ liệu (data quality)** là mức độ dữ liệu phù hợp để thực hiện một mục đích cụ thể (*fitness for use*). Một bảng dữ liệu có kiểu cột hợp lệ vẫn có thể dẫn đến báo cáo sai, giao hàng nhầm hoặc quyết định kinh doanh chậm.

Ví dụ, hệ thống bán hàng nhận một đơn có mã hợp lệ, số tiền là số dương và trạng thái là **PAID**. Dù vượt qua các kiểm tra định dạng, bản ghi vẫn có thể có vấn đề nếu:

- Mã khách hàng bị thiếu (**đầy đủ**).
- Số tiền 300.000 VND trong đơn khác với 350.000 VND đã thanh toán thực tế (**chính xác**).
- Trạng thái **PAID** nhưng không có thời điểm thanh toán (**nhất quán**).
- Cùng một đơn xuất hiện hai lần trong bảng trạng thái hiện tại (**duy nhất**).
- Sự kiện chỉ xuất hiện trong báo cáo sau 70 phút trong khi SLA yêu cầu 15 phút (**kịp thời**).

Vì vậy, kiểm tra cú pháp, kiểu dữ liệu hoặc schema là cần thiết nhưng không đủ. Khi thiết kế quy tắc chất lượng, luôn xác định **người dùng dữ liệu, quyết định cần hỗ trợ, phạm vi quan sát và ngưỡng chấp nhận**.

Trong module **DATA_QUALITY**, sáu chiều dưới đây là nền tảng cho việc profiling, thiết lập quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline và kiểm soát bằng SQL/Java.

## 2. Sáu chiều chất lượng cốt lõi

| Chiều chất lượng | Câu hỏi cần trả lời | Ví dụ trên dữ liệu đơn hàng | Chỉ số thường dùng |
|---|---|---|---|
| **Đầy đủ (Completeness)** | Những giá trị hoặc bản ghi **đáng lẽ phải có** đã có đủ chưa? | Đơn hàng thiếu mã khách hàng; nguồn phát 1.000 sự kiện nhưng kho chỉ nhận 980. | Tỷ lệ có giá trị bắt buộc; tỷ lệ nhận đủ sự kiện. |
| **Hợp lệ (Validity)** | Giá trị có tuân thủ kiểu, miền giá trị và quy tắc nghiệp vụ đã định nghĩa? | Số tiền âm trong bảng đơn hàng bán thông thường; trạng thái ngoài tập cho phép. | Tỷ lệ giá trị/bản ghi vượt qua quy tắc. |
| **Chính xác (Accuracy)** | Dữ liệu có phản ánh đúng sự thật hoặc nguồn đối chiếu đáng tin? | Số tiền trong đơn là 300.000 VND nhưng số đã thanh toán đúng là 350.000 VND. | Tỷ lệ khớp nguồn chuẩn; tỷ lệ lỗi trên mẫu kiểm chứng. |
| **Nhất quán (Consistency)** | Các giá trị, bảng và hệ thống có tuân thủ cùng các ràng buộc có liên quan? | Trạng thái PAID nhưng thiếu thời điểm thanh toán; số dư chi tiết không khớp tổng hợp. | Tỷ lệ thỏa ràng buộc liên trường/liên bảng/liên hệ thống. |
| **Duy nhất (Uniqueness)** | Một thực thể logic có bị biểu diễn nhiều lần ngoài dự kiến? | Hai hàng có cùng mã đơn trong bảng chỉ lưu trạng thái hiện tại. | Tỷ lệ khóa không trùng; số khóa trùng/số bản ghi dư. |
| **Kịp thời (Timeliness)** | Dữ liệu có sẵn và được cập nhật đủ sớm cho mục đích sử dụng? | Đơn phát sinh lúc 09:00 nhưng đến 10:10 mới vào kho dữ liệu. | Độ trễ tiếp nhận, độ mới của dữ liệu, tỷ lệ đạt SLA. |

### 2.1. Đầy đủ: không chỉ là kiểm tra NULL

Có ít nhất ba phạm vi đầy đủ cần phân biệt:

- **Đầy đủ ở mức trường:** mã khách hàng bắt buộc có giá trị đối với đơn đã xác nhận.
- **Đầy đủ có điều kiện:** thời điểm thanh toán bắt buộc có khi đơn ở trạng thái PAID, nhưng có thể vắng ở đơn PENDING.
- **Đầy đủ ở mức tập dữ liệu:** mọi sự kiện được kỳ vọng từ nguồn trong một khoảng thời gian phải xuất hiện ở đích; chỉ đếm cột không NULL sẽ không phát hiện được sự kiện mất hoàn toàn.

Công thức với một trường bắt buộc:

> Tỷ lệ đầy đủ = số bản ghi có giá trị đáp ứng yêu cầu / tổng số bản ghi thuộc phạm vi áp dụng × 100%.

Nếu một trường là tùy chọn, thiếu giá trị không mặc nhiên là lỗi. Một chuỗi rỗng, khoảng trắng hoặc mã thay thế như UNKNOWN cũng có thể cần xem là thiếu, tùy hợp đồng dữ liệu. Để đo sự kiện thất lạc, phải có **số lượng kỳ vọng hoặc danh sách định danh từ nguồn**, không thể chỉ nhìn bảng đích.

### 2.2. Hợp lệ: đúng quy tắc chưa có nghĩa là đúng thực tế

Quy tắc hợp lệ có nhiều lớp:

- **Kỹ thuật:** chuyển được sang kiểu số, ngày giờ có định dạng được hỗ trợ.
- **Miền giá trị:** trạng thái thuộc tập PENDING, PAID, SHIPPED, CANCELLED.
- **Nghiệp vụ:** số tiền đơn bán thông thường không âm; ngày giao không được đi trước ngày tạo nếu quy trình không cho phép.

Một số tiền **300.000 VND** là hợp lệ nếu quy tắc yêu cầu không âm, nhưng vẫn không chính xác khi số tiền thực phải là **350.000 VND**. Ngược lại, số âm trong **bảng hoàn tiền** có thể hợp lệ: quy tắc phải gắn với ý nghĩa của bảng, thay vì áp dụng cứng nhắc cho mọi nơi.

Công thức:

> Tỷ lệ hợp lệ = số giá trị vượt qua quy tắc / số giá trị thuộc phạm vi áp dụng × 100%.

Cần công bố rõ mẫu số: khi đo quy tắc **amount_vnd >= 0**, có thể tách giá trị NULL sang chiều đầy đủ và chỉ xét những giá trị không NULL. Nếu mục tiêu là tỷ lệ **bản ghi đạt tất cả kiểm tra bắt buộc**, lại phải bao gồm lỗi NULL.

### 2.3. Chính xác: cần bằng chứng về sự thật

Độ chính xác thường khó xác định nhất vì một phép kiểm tra nội bộ không đủ để biết giá trị nào mới là thật. Cách kiểm chứng thường là:

- Đối soát với **nguồn có thẩm quyền**: sổ cái thanh toán, hệ thống giao hàng, hồ sơ gốc.
- So sánh với kết quả đo độc lập hoặc dữ liệu đã xác minh thủ công.
- Lấy mẫu có thiết kế để ước lượng tỷ lệ sai khi không thể xác thực toàn bộ.

Ví dụ, số tiền đơn và tổng thanh toán chỉ nên so sánh khi đã thống nhất **đơn vị tiền, phí, chiết khấu, hoàn tiền, thanh toán từng phần và mốc thời gian**. Nếu nguồn đối chiếu cũng sai, kết quả so sánh không chứng minh được dữ liệu chính xác.

> Tỷ lệ chính xác được kiểm chứng = số bản ghi khớp sự thật/nguồn chuẩn / số bản ghi đã xác minh.

Luôn ghi rõ số lượng được xác minh, cách chọn mẫu và độ tin cậy của nguồn đối chiếu. Không gọi một quy tắc kiểm tra định dạng là phép đo độ chính xác.

### 2.4. Nhất quán: các phần có cùng kể một câu chuyện không?

Có thể kiểm tra nhất quán ở ba mức:

- **Trong một bản ghi:** trạng thái PAID đi cùng thời điểm thanh toán.
- **Giữa các bản ghi/bảng:** mã khách hàng trên đơn phải tồn tại trong danh mục khách hàng tại thời điểm có hiệu lực; tổng dòng hàng khớp tổng đơn theo quy tắc làm tròn.
- **Giữa các hệ thống:** số lượng đơn hoàn tất của hệ thống vận hành khớp với báo cáo theo cùng cửa sổ thời gian và cùng định nghĩa nghiệp vụ.

Hai hệ thống có thể **nhất quán nhưng cùng sai** vì đều sao chép một giá trị không đúng từ nguồn. Chúng cũng có thể tạm thời khác nhau vì chậm đồng bộ; khi đó cần phân biệt vi phạm thật với **cửa sổ hội tụ được chấp nhận**.

### 2.5. Duy nhất: xác định đúng thực thể và hạt dữ liệu

Trước khi đếm trùng, phải định nghĩa **hạt dữ liệu (grain)**:

- Bảng **orders_current**: mỗi **order_id** chỉ có một hàng đại diện trạng thái hiện tại.
- Bảng **order_events**: một **order_id** có nhiều sự kiện hợp lệ; khóa phân biệt có thể là **event_id** hoặc cặp **order_id + event_version**.
- Bảng **payments**: một đơn có thể có nhiều lần thanh toán; dùng **order_id** làm khóa duy nhất sẽ xóa nhầm dữ liệu hợp lệ.

Trong bảng trạng thái hiện tại, một cách đo đơn giản với khóa không NULL:

> Tỷ lệ duy nhất = số khóa phân biệt / số bản ghi có khóa × 100%.

Số bản ghi dư do trùng = số bản ghi có khóa − số khóa phân biệt. Cần đo khóa NULL riêng ở chiều đầy đủ/hợp lệ, vì việc bỏ qua NULL sẽ che mất một nhóm lỗi.

### 2.6. Kịp thời: phân biệt độ trễ và độ mới

Hai chỉ số thường bị nhầm lẫn:

- **Độ trễ đến đích (latency):** thời điểm dữ liệu được tiếp nhận ở đích trừ thời điểm sự kiện xảy ra ở nguồn. Ví dụ: 09:07 − 09:00 = 7 phút.
- **Độ mới (freshness):** thời điểm quan sát hiện tại trừ thời điểm dữ liệu mới nhất khả dụng hoặc watermark được công bố.

Nếu không có giao dịch mới trong một giờ, thời điểm ghi nhận cuối đã cũ **chưa chắc** là pipeline lỗi; có thể nguồn không phát sự kiện. Ngược lại, pipeline báo “healthy” vẫn có thể chỉ xử lý lại dữ liệu cũ. Nên theo dõi **heartbeat của nguồn, watermark sự kiện, thời điểm nhận, thời điểm hoàn thành xử lý và lịch cập nhật dự kiến**.

Khi so sánh timestamp, chuẩn hóa múi giờ, đồng hồ máy và ngữ nghĩa **event time** so với **processing time**. Trường hợp thời điểm tiếp nhận sớm hơn thời điểm phát sinh có thể là lệch đồng hồ hoặc dữ liệu tương lai và cần được gắn cờ.

## 3. Các chiều liên hệ với nhau như thế nào?

Sáu chiều không độc lập tuyệt đối: một nguyên nhân có thể tạo ra nhiều triệu chứng, còn biện pháp sửa một chiều có thể thay đổi chiều khác.

| Tình huống | Tác động giữa các chiều | Hướng xử lý |
|---|---|---|
| Thay mọi giá trị thiếu bằng 0 để đạt “đủ 100%” | Chỉ số đầy đủ tăng bề ngoài; chính xác và hợp lệ nghiệp vụ có thể giảm. | Phân biệt **không có, chưa biết, không áp dụng và bằng 0 thật**; dùng NULL và cờ chất lượng khi phù hợp. |
| Loại toàn bộ sự kiện đến muộn | Dữ liệu đang hiển thị có vẻ kịp thời; tính đầy đủ lịch sử và chính xác tổng hợp có thể giảm. | Nhận sự kiện đến muộn trong cửa sổ cho phép, hỗ trợ cập nhật lại kết quả và ghi nhận độ trễ. |
| Xóa các hàng có cùng order_id mà không hiểu grain | Duy nhất tăng; có thể xóa các lần cập nhật hoặc thanh toán hợp lệ, làm giảm đầy đủ/chính xác. | Xác định khóa nghiệp vụ, phiên bản và quy tắc chọn bản ghi trước khi khử trùng. |
| Cập nhật trạng thái đơn trước khi nhận giao dịch thanh toán | Nhất quán tạm thời giảm dù mỗi thông điệp riêng lẻ hợp lệ. | Cho phép khoảng trễ hội tụ có giới hạn, dùng watermark và kiểm tra lại sau khi đủ sự kiện. |
| Quy tắc chặn nghiêm ngặt một trạng thái mới chưa đăng ký | Hợp lệ của dữ liệu đã nhận có thể tăng; đầy đủ và kịp thời ở đích giảm. | Quản lý phiên bản schema, cảnh báo giá trị lạ, cách ly và cho phép cập nhật hợp đồng dữ liệu có kiểm soát. |
| Hai báo cáo lấy từ cùng nguồn lỗi | Chúng có thể nhất quán với nhau nhưng đều không chính xác. | Kiểm chứng độc lập bằng nguồn chuẩn hoặc mẫu đã xác minh. |

Có thể hình dung mối quan hệ trong một pipeline:

~~~mermaid
flowchart LR
    A["Nguồn sự kiện"] --> B["Tiếp nhận / kiểm tra schema"]
    B --> C["Lưu dữ liệu thô"]
    C --> D["Làm sạch / kiểm tra nghiệp vụ"]
    D --> E["Bảng phục vụ phân tích"]
    E --> F["Báo cáo / quyết định"]

    B -. "Đầy đủ, hợp lệ, kịp thời" .-> Q1["Chỉ số tiếp nhận"]
    D -. "Hợp lệ, nhất quán, duy nhất" .-> Q2["Chỉ số bản ghi"]
    E -. "Chính xác, nhất quán, đầy đủ" .-> Q3["Đối soát & giám sát"]
~~~

Biểu đồ cho thấy **điểm kiểm tra** khác nhau chứ không ấn định rằng một chiều chỉ được đo ở một tầng. Ví dụ, tính kịp thời cần được theo dõi từ lúc nguồn phát sự kiện đến khi báo cáo thực sự sẵn sàng.

### Hai cách hiểu dễ nhầm

**Hợp lệ khác chính xác.** Một mã bưu chính có đúng 5 chữ số vẫn có thể không thuộc địa chỉ khách hàng. Kiểm tra miền giá trị xác nhận **hợp lệ**; so sánh với địa chỉ đã kiểm chứng mới hỗ trợ kết luận **chính xác**.

**Nhất quán khác duy nhất.** Hai hàng trùng hệt nhau có thể không vi phạm ràng buộc liên trường nào, nhưng vẫn vi phạm **duy nhất**. Hai hàng không trùng nhưng có số liệu tổng và chi tiết lệch nhau lại vi phạm **nhất quán**.

## 4. Ví dụ số: cùng một tập dữ liệu, nhiều thước đo

Giả sử bảng **orders_current** lưu một hàng cho mỗi đơn. Để minh họa lỗi, tập nhận có 6 hàng sau; cột **phút trễ** là thời gian từ khi đơn phát sinh đến khi được nạp, còn **đối soát** là giá trị từ sổ cái được coi là đáng tin trong bài tập.

| Hàng | order_id | customer_id | amount_vnd | status | Tiền đối soát (VND) | Phút trễ |
|---|---|---|---:|---|---:|---:|
| 1 | O-001 | C-01 | 100.000 | PAID | 100.000 | 2 |
| 2 | O-002 | *NULL* | 200.000 | PAID | 200.000 | 4 |
| 3 | O-003 | C-03 | -50.000 | PENDING | — | 3 |
| 4 | O-004 | C-04 | 300.000 | PAID | 350.000 | 8 |
| 5 | O-004 | C-04 | 300.000 | PAID | 350.000 | 8 |
| 6 | O-005 | C-05 | 90.000 | PENDING | — | 70 |

Giả sử **customer_id** bắt buộc, **amount_vnd** không được âm trong bảng này, khóa duy nhất là **order_id**, SLA nạp dữ liệu là tối đa 15 phút và chỉ đối soát tiền của đơn PAID. Khi đó:

| Phép đo | Kết quả | Cách tính |
|---|---:|---|
| Đầy đủ customer_id | **83,33%** | 5/6 hàng có mã khách hàng. |
| Hợp lệ amount_vnd | **83,33%** | 5/6 giá trị không âm. |
| Duy nhất order_id | **83,33%** | 5 khóa khác nhau trên 6 hàng có khóa. |
| Kịp thời theo SLA 15 phút | **83,33%** | 5/6 hàng được nhận đúng hạn. |
| Chính xác số tiền của đơn PAID đã xác minh | **66,67%** | Sau khi xử lý trùng đúng cách, 2/3 **đơn PAID phân biệt** khớp sổ cái. |

Các kết quả có cùng 83,33% **không có nghĩa là cùng một lỗi**: lần lượt là một mã khách hàng thiếu, một số tiền âm, một hàng dư và một sự kiện đến muộn. Với độ chính xác, phải **xác định đơn phân biệt trước khi đối soát**; đếm hai lần O-004 sẽ khiến ước lượng bị lệch. Chưa thể tính tỷ lệ nhất quán theo quy tắc PAID ⇒ có thời điểm thanh toán vì tập minh họa không cung cấp cột **paid_at**.

Đây cũng là lý do không nên nén mọi chiều thành một điểm số chung mà không nêu cách chọn mẫu, mẫu số, trọng số và mục đích sử dụng.

## 5. Data profiling và thiết lập quy tắc bằng SQL

Ví dụ tiếp theo dùng cú pháp **PostgreSQL**. Giả sử:

- **orders** có các cột **order_id, customer_id, amount_vnd, status, ordered_at, ingested_at, paid_at, shipment_id**.
- **payments** có **order_id, paid_amount_vnd, transaction_status**; mỗi đơn có thể có nhiều giao dịch.
- **ordered_at, ingested_at, paid_at** là timestamp có múi giờ; các giá trị tiền đều theo VND và cùng định nghĩa số tiền cần đối soát.

### 5.1. Profiling trong một cửa sổ sự kiện

Trước khi đặt ngưỡng, hãy đo phân bố ban đầu: tổng số hàng, số NULL, giá trị nhỏ nhất/lớn nhất, tỷ lệ trạng thái lạ, số khóa phân biệt và phân bố độ trễ. Ví dụ sau tạo các chỉ số riêng, với mẫu số rõ ràng:

~~~sql
WITH scoped AS (
    SELECT *
    FROM orders
    WHERE ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07'
),
stats AS (
    SELECT
        COUNT(*) AS rows_total,
        COUNT(*) FILTER (
            WHERE customer_id IS NOT NULL AND BTRIM(customer_id) <> ''
        ) AS customer_present,
        COUNT(*) FILTER (WHERE amount_vnd IS NOT NULL) AS amount_present,
        COUNT(*) FILTER (WHERE amount_vnd >= 0) AS amount_nonnegative,
        COUNT(*) FILTER (WHERE status IS NOT NULL) AS status_present,
        COUNT(*) FILTER (
            WHERE status IN ('PENDING', 'PAID', 'SHIPPED', 'CANCELLED')
        ) AS status_allowed,
        COUNT(*) FILTER (WHERE order_id IS NOT NULL) AS order_keys_present,
        COUNT(DISTINCT order_id) AS distinct_order_keys,
        COUNT(*) FILTER (
            WHERE ordered_at IS NOT NULL AND ingested_at IS NOT NULL
        ) AS timestamps_present,
        COUNT(*) FILTER (
            WHERE ingested_at >= ordered_at
              AND ingested_at <= ordered_at + INTERVAL '15 minutes'
        ) AS on_time
    FROM scoped
)
SELECT
    rows_total,
    ROUND(100.0 * customer_present / NULLIF(rows_total, 0), 2)
        AS customer_complete_pct,
    ROUND(100.0 * amount_nonnegative / NULLIF(amount_present, 0), 2)
        AS amount_valid_pct,
    ROUND(100.0 * status_allowed / NULLIF(status_present, 0), 2)
        AS status_valid_pct,
    ROUND(100.0 * distinct_order_keys / NULLIF(order_keys_present, 0), 2)
        AS order_key_unique_pct,
    ROUND(100.0 * on_time / NULLIF(timestamps_present, 0), 2)
        AS on_time_pct
FROM stats;
~~~

**Giải thích mẫu số:**

- Đầy đủ khách hàng: **mọi hàng trong phạm vi**.
- Hợp lệ số tiền/trạng thái: **giá trị có mặt**; NULL phải được báo cáo riêng.
- Duy nhất khóa: **hàng có order_id**; khóa NULL cần được kiểm tra riêng.
- Đúng hạn: **hàng có đủ hai timestamp**; thiếu timestamp là lỗi đầy đủ, còn độ trễ âm không được coi là đúng hạn.
- **NULLIF(..., 0)** tránh chia cho 0; kết quả NULL khi không có quan sát đủ điều kiện nghĩa là **chưa có cơ sở tính**, không có nghĩa chất lượng 0% hoặc 100%.

Bản thân lọc theo **ordered_at** sẽ không phát hiện các sự kiện hoàn toàn không đến đích. Muốn đo **coverage từ nguồn sang đích**, hãy đối soát danh sách event_id hoặc số lượng kỳ vọng theo partition/cửa sổ của hệ thống nguồn.

### 5.2. Tìm đơn trùng và vi phạm nhất quán

~~~sql
-- Bảng trạng thái hiện tại: order_id phải duy nhất.
SELECT order_id, COUNT(*) AS row_count
FROM orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC, order_id;

-- Kiểm tra quy tắc liên trường của quy trình đã thống nhất.
SELECT order_id, status, paid_at, shipment_id
FROM orders
WHERE (status = 'PAID' AND paid_at IS NULL)
   OR (status = 'SHIPPED'
       AND (shipment_id IS NULL OR BTRIM(shipment_id) = ''));
~~~

Các điều kiện trên là **ví dụ quy tắc nghiệp vụ**: nếu quy trình cho phép trạng thái PAID xuất hiện trước khi cập nhật **paid_at** trong 5 phút, chỉ đánh dấu vi phạm sau khoảng trễ đó. Đồng thời, không coi nhiều sự kiện có cùng **order_id** trong bảng lịch sử là trùng nếu chúng đại diện các phiên bản hợp lệ.

### 5.3. Kiểm chứng chính xác bằng đối soát

~~~sql
WITH paid_total AS (
    SELECT
        order_id,
        SUM(paid_amount_vnd) AS confirmed_paid_vnd
    FROM payments
    WHERE transaction_status = 'SUCCEEDED'
    GROUP BY order_id
)
SELECT o.order_id, o.amount_vnd, p.confirmed_paid_vnd
FROM orders AS o
JOIN paid_total AS p ON p.order_id = o.order_id
WHERE o.status = 'PAID'
  AND o.amount_vnd IS NOT NULL
  AND o.amount_vnd <> p.confirmed_paid_vnd;
~~~

Trước khi sử dụng, phải đảm bảo **orders** đã có một bản ghi hiện hành cho mỗi đơn và tiền thanh toán thành công có cùng ngữ nghĩa với **amount_vnd**. Nếu có thanh toán từng phần, hoàn tiền, phí hoặc sự kiện đang chờ đồng bộ, cần điều chỉnh công thức và cửa sổ đối soát. Nếu không có nguồn chuẩn đủ tin cậy, chỉ nên ghi là **chênh lệch cần điều tra**, chưa kết luận bản ghi nào sai.

### 5.4. Giám sát độ mới của dữ liệu

~~~sql
SELECT
    MAX(ingested_at) AS last_ingested_at,
    NOW() - MAX(ingested_at) AS freshness_lag
FROM orders;
~~~

Đây là phép đo **độ mới theo timestamp tiếp nhận** của tập dữ liệu. Để phát hiện pipeline dừng xử lý một cách tin cậy, cần bổ sung **watermark nguồn, heartbeat, lịch phát sinh dự kiến, thời gian hoàn tất từng batch và các phân vị độ trễ (p50/p95/p99)**; một giá trị MAX không cho biết có bao nhiêu bản ghi đến muộn.

## 6. Kiểm tra bản ghi bằng Java

Trong dịch vụ tiếp nhận, Java có thể đánh giá các quy tắc một bản ghi và trả về **danh sách lỗi có thể quan sát**, thay vì làm hỏng hoặc tự sửa âm thầm dữ liệu. Ví dụ dưới đây dùng Java 17:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class OrderQualityRules {
    private static final Set<String> VALID_STATUSES =
            Set.of("PENDING", "PAID", "SHIPPED", "CANCELLED");

    public record Order(
            String orderId,
            String customerId,
            BigDecimal amountVnd,
            String status,
            Instant orderedAt,
            Instant ingestedAt,
            Instant paidAt,
            String shipmentId
    ) {}

    public static List<String> validate(Order order) {
        List<String> issues = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            issues.add("COMPLETENESS: missing order_id");
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            issues.add("COMPLETENESS: missing customer_id");
        }
        if (order.amountVnd() == null) {
            issues.add("COMPLETENESS: missing amount_vnd");
        } else if (order.amountVnd().signum() < 0) {
            issues.add("VALIDITY: negative amount_vnd");
        }
        if (order.status() == null || !VALID_STATUSES.contains(order.status())) {
            issues.add("VALIDITY: unknown status");
        }
        if ("PAID".equals(order.status()) && order.paidAt() == null) {
            issues.add("CONSISTENCY: PAID without paid_at");
        }
        if ("SHIPPED".equals(order.status()) &&
                (order.shipmentId() == null || order.shipmentId().isBlank())) {
            issues.add("CONSISTENCY: SHIPPED without shipment_id");
        }
        if (order.orderedAt() == null || order.ingestedAt() == null) {
            issues.add("COMPLETENESS: missing event/ingest timestamp");
        } else {
            Duration delay = Duration.between(order.orderedAt(), order.ingestedAt());
            if (delay.isNegative() || delay.compareTo(Duration.ofMinutes(15)) > 0) {
                issues.add("TIMELINESS: ingest delay outside SLA");
            }
        }
        return List.copyOf(issues);
    }
}
~~~

Mỗi lỗi chứa **tên chiều và nguyên nhân** để dễ thống kê theo loại. Trong hệ thống thật, nên trả về một cấu trúc như **rule_id, dimension, field, severity, observed_value, event_id, event_time** thay vì chỉ dùng chuỗi. Với dữ liệu nhạy cảm, hạn chế ghi giá trị gốc vào log.

Đoạn Java chỉ kiểm tra được thuộc tính **trong một bản ghi**. Kiểm tra **duy nhất** cần trạng thái hoặc khóa đã biết trong kho dữ liệu; kiểm tra **chính xác** cần nguồn xác minh; tính **đầy đủ cấp tập dữ liệu** và **độ mới toàn pipeline** cần theo dõi ngoài phạm vi một sự kiện.

## 7. Đưa các chiều chất lượng vào vận hành pipeline

Một kiểm soát chất lượng có thể kiểm chứng nên gồm:

| Thành phần | Câu hỏi cấu hình | Ví dụ |
|---|---|---|
| **Quy tắc và chiều** | Điều kiện nào, thuộc chiều nào? | DQ-ORD-01: order_id phải có mặt và duy nhất ở orders_current. |
| **Phạm vi (scope/grain)** | Áp dụng cho bảng, đối tượng và thời điểm nào? | Phiên bản hiện hành theo order_id, theo batch 15 phút. |
| **Mẫu số/đơn vị đo** | Tính trên hàng, khóa, sự kiện hay đơn đã xác minh? | Số khóa trùng trên tổng khóa không NULL. |
| **Ngưỡng và mức độ** | Lỗi nào dừng dữ liệu, lỗi nào chỉ cảnh báo? | Trùng khóa đơn hiện hành: không chấp nhận ở bảng phục vụ thanh toán. |
| **Chủ sở hữu và hành động** | Ai phản hồi, xử lý dữ liệu ở đâu? | Data owner xử lý nguyên nhân; pipeline cách ly hàng vi phạm. |
| **Giám sát và bằng chứng** | Có biết mức độ, xu hướng và tác động không? | Dashboard theo batch, rule_id, số bản ghi lỗi, watermark, SLA. |

### 7.1. Quy trình khuyến nghị

1. **Định nghĩa nhu cầu tiêu thụ:** báo cáo tài chính cần số tiền và trạng thái đã đối soát; dashboard vận hành có thể ưu tiên độ trễ thấp và chấp nhận dữ liệu tạm thời.
2. **Profiling dữ liệu thô:** quan sát tỷ lệ NULL, phân bố miền giá trị, số khóa trùng, bất thường số lượng và độ trễ trước khi đặt ngưỡng.
3. **Đăng ký các quy tắc có phiên bản:** xác định chiều, owner, grain, nguồn chuẩn, cửa sổ, mẫu số, mức nghiêm trọng và cách sửa.
4. **Kiểm tra tại nhiều chặng:** lúc ingest kiểm tra schema và nguồn; lúc chuyển đổi kiểm tra nghiệp vụ, trùng và quan hệ; trước khi công bố kiểm tra đối soát, SLA và độ đầy đủ của batch.
5. **Phân luồng kết quả:** giữ dữ liệu gốc có truy vết; hàng lỗi nghiêm trọng vào vùng cách ly, lỗi chấp nhận tạm thời được gắn cờ; không tự tạo giá trị “đúng” khi thiếu chứng cứ.
6. **Theo dõi và sửa nguyên nhân:** biểu đồ xu hướng theo rule_id, độ trễ p95, số lượng lỗi, độ lệch giữa nguồn/đích; định tuyến cảnh báo cho owner, sửa dữ liệu và có thể nạp lại/idempotent.
7. **Kiểm tra sau sửa:** xác nhận lỗi giảm mà không làm hỏng các chiều khác hoặc thay đổi ngoài ý muốn của báo cáo đã công bố.

### 7.2. Ưu tiên theo rủi ro sử dụng dữ liệu

Không có một ngưỡng chung đúng cho mọi dữ liệu. Ví dụ:

- **Thanh toán và sổ cái:** ưu tiên độ chính xác, khả năng đối soát và tính duy nhất của giao dịch; số liệu chưa xác minh có thể không được công bố là số cuối cùng.
- **Dashboard hoạt động theo phút:** ưu tiên kịp thời nhưng hiển thị watermark và cờ **preliminary**, sau đó cập nhật khi sự kiện đến muộn.
- **Quản lý khách hàng:** ưu tiên đầy đủ trường liên hệ bắt buộc, hợp lệ định dạng, khử trùng theo định danh đã thống nhất; tránh ghép nhầm hai người chỉ vì cùng số điện thoại.

Với mỗi trường hợp, giữ **các chỉ số theo chiều** và một chỉ số tổng nếu thực sự cần, có giải thích trọng số. Một điểm chất lượng tổng cao không nên che đi lỗi nghiêm trọng ở trường trọng yếu.

## 8. Bài tập tự kiểm tra

**Tình huống.** Một pipeline có 10.000 đơn theo sự kiện nguồn. Hệ thống đích nhận 9.800 đơn; trong 9.800 đơn có 196 đơn không có **customer_id**, 98 hàng có số tiền âm, 49 hàng dư vì trùng **order_id**. Có 490 hàng nhận sau SLA 15 phút. Tạm giả định các nhóm lỗi không chồng lấn, **amount_vnd** và hai timestamp đều có mặt, và mọi hàng đến đích đều thuộc cùng phạm vi ngày.

1. Tỷ lệ **nhận đủ sự kiện** theo nguồn là bao nhiêu? Khác gì tỷ lệ đầy đủ **customer_id** tại đích?
2. Tỷ lệ **hợp lệ số tiền** trong các bản ghi đã nhận là bao nhiêu?
3. Tỷ lệ **duy nhất order_id** trên các hàng có khóa (giả sử tất cả có khóa) là bao nhiêu?
4. Tỷ lệ **đúng hạn** trong các hàng đã nhận là bao nhiêu? Con số này có khẳng định pipeline đáp ứng mọi nhu cầu báo cáo không?
5. Chỉ từ các số liệu trên, có thể kết luận tỷ lệ **chính xác** và **nhất quán** không?

<details>
<summary>Gợi ý và đáp án</summary>

1. Tỷ lệ nhận đủ sự kiện = 9.800 / 10.000 = **98%**. Tỷ lệ có customer_id tại đích = (9.800 − 196) / 9.800 = **98%**. Hai phép đo cùng 98% nhưng khác **phạm vi và mẫu số**; sự kiện không đến không thể kiểm tra trường customer_id của nó tại đích.
2. Hợp lệ số tiền = (9.800 − 98) / 9.800 = **99%**, với quy tắc không âm trong phạm vi bài tập.
3. Duy nhất khóa = (9.800 − 49) / 9.800 = **99,5%**, nếu đúng 49 là số hàng dư sau khi nhóm theo khóa.
4. Đúng hạn trên dữ liệu nhận được = (9.800 − 490) / 9.800 = **95%**. Còn 200 sự kiện chưa được tiếp nhận và không có bằng chứng độ mới của báo cáo, vì vậy không thể chỉ từ tỷ lệ này mà kết luận đáp ứng SLA đầu-cuối.
5. **Chưa thể kết luận.** Chính xác cần nguồn sự thật hoặc xác minh độc lập; nhất quán cần tập ràng buộc liên trường, liên bảng và liên hệ thống.

</details>

## Ghi nhớ

- **Đầy đủ** hỏi dữ liệu cần có đã có đủ; **hợp lệ** hỏi có theo quy tắc; **chính xác** hỏi có đúng sự thật.
- **Nhất quán** hỏi các phần có phù hợp với nhau; **duy nhất** hỏi một thực thể có bị đếm lặp; **kịp thời** hỏi có sẵn đúng lúc.
- Chất lượng phải được đo theo **mục đích sử dụng, grain, phạm vi thời gian, mẫu số và ngưỡng** rõ ràng.
- Dữ liệu có thể đạt một chiều nhưng trượt chiều khác. Khi sửa lỗi, phải xem tác động qua lại và giữ bằng chứng để đối soát.
- SQL hỗ trợ profiling và kiểm tra tập dữ liệu; Java hỗ trợ kiểm soát tại điểm xử lý bản ghi; độ chính xác và các SLA đầu-cuối thường đòi hỏi thêm nguồn đối chiếu và giám sát pipeline.
