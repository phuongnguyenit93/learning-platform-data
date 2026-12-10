# Lập báo cáo khám phá và ưu tiên vấn đề cần xác minh

**Chương:** Khảo sát dữ liệu  
**Module:** DATA_QUALITY

Data profiling giúp phát hiện những điều đáng chú ý trong dữ liệu: cột thường xuyên rỗng, phân bố đột ngột thay đổi, mã định danh xuất hiện nhiều lần, thời gian xử lý kéo dài hoặc số tiền nằm ngoài khoảng thông thường. Tuy nhiên, **một dấu hiệu bất thường chưa đồng nghĩa với một lỗi chất lượng dữ liệu đã được xác nhận**. Báo cáo khám phá tốt phải giúp người đọc hiểu **đã quan sát gì, quan sát trên tập nào, bằng chứng mạnh đến đâu, tác động có thể là gì và nên xác minh điều gì trước**.

Bài học này hướng dẫn lập báo cáo khám phá từ kết quả data profiling và chuyển các phát hiện thành **danh sách vấn đề có thứ tự ưu tiên xác minh**. Ví dụ xuyên suốt dùng sự kiện đơn hàng, SQL và Java, đồng thời liên hệ sáu chiều chất lượng dữ liệu: **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Tổ chức kết quả profiling thành **báo cáo khám phá** có phạm vi, dữ liệu đầu vào, phương pháp, mẫu số và giới hạn đo lường.
2. Trình bày chỉ số về cấu trúc, giá trị thiếu, phân bố, ngoại lệ, khóa, thời gian và biến động theo từng nhóm mà không suy diễn quá mức.
3. Phân biệt **quan sát**, **giả thuyết nguyên nhân**, **vấn đề đã xác nhận** và **hành động đề xuất**.
4. Xếp ưu tiên xác minh theo tác động nghiệp vụ, mức độ phơi nhiễm, tính cấp thiết và độ tin cậy của bằng chứng.
5. Dùng SQL/Java tạo bằng chứng có thể tái lập, xác định người phụ trách và lập kế hoạch kiểm chứng bước tiếp theo.

## 1. Báo cáo khám phá khác gì kết quả truy vấn profiling?

Một bảng kết quả SQL chỉ cho biết các phép đếm, tỷ lệ hoặc phân bố. **Báo cáo khám phá** bổ sung bối cảnh để người ra quyết định biết những con số đó có ý nghĩa gì và nên hành động ra sao.

| Thành phần | Một kết quả profiling riêng lẻ | Báo cáo khám phá có thể sử dụng |
| --- | --- | --- |
| Số liệu | “Có 55 dòng trùng ID”. | “Trong 10.000 lần tiếp nhận, có 55 dòng dư theo khóa sự kiện hợp lệ; cần đối chiếu payload để phân biệt gửi lại với xung đột ID”. |
| Phạm vi | Tên bảng. | Nguồn, thời điểm, loại bản ghi, grain, khóa, bộ lọc, thời điểm chốt và phần không quan sát được. |
| Diễn giải | “4,2% đến trễ”. | “420/9.960 bản ghi có timestamp dùng được đến sau 5 phút; ngưỡng 5 phút hiện mới là đề xuất, cần nghiệp vụ phê duyệt”. |
| Bằng chứng | Một ảnh chụp kết quả. | Câu lệnh, phiên bản quy tắc, run ID, mẫu dữ liệu đã che thông tin nhạy cảm, thời điểm chạy. |
| Quyết định | Chưa có. | Danh sách vấn đề cần xác minh, độ ưu tiên, người chịu trách nhiệm, điều kiện xác nhận và thời hạn. |

Một báo cáo cần trả lời ngắn gọn bốn câu hỏi:

- **Ta đã xem gì?** Tập dữ liệu, phạm vi và mục đích sử dụng.
- **Ta đã thấy gì?** Các chỉ số và dấu hiệu, kèm mẫu số và cách tính.
- **Ta chưa biết gì?** Ngoại lệ nghiệp vụ, chất lượng nguồn tham chiếu, phạm vi thiếu quan sát, nguyên nhân khả dĩ.
- **Ta cần kiểm chứng gì trước?** Vấn đề có rủi ro lớn và hành động kiểm chứng cụ thể.

### Báo cáo khám phá không phải chứng nhận dữ liệu đạt chất lượng

Một cột có 100% giá trị khác rỗng vẫn có thể chứa mã khách hàng sai; một dòng tuân thủ schema vẫn có thể ghi sai số tiền; một bảng không có khóa trùng vẫn có thể thiếu hàng nghìn sự kiện chưa được gửi đến. Vì vậy **không kết luận đạt cả sáu chiều chất lượng** từ một vài phép kiểm tra định dạng hay thống kê.

## 2. Chốt phạm vi và định nghĩa phép đo trước khi viết báo cáo

Giả sử nền tảng thương mại điện tử lưu các sự kiện đơn hàng vào bảng **raw_order_events**. Một sự kiện có thể được hệ thống nguồn gửi lại khi retry; vì thế **mỗi dòng của bảng thô là một lần tiếp nhận vật lý**, còn một sự kiện logic được định danh bởi **(tenant_id, source_system, event_id)** theo hợp đồng nguồn.

Các cột ví dụ:

| Trường | Ý nghĩa |
| --- | --- |
| **tenant_id**, **source_system** | Không gian định danh; cùng event ID ở tenant hoặc nguồn khác có thể là sự kiện khác. |
| **event_id** | ID do nguồn cấp để nhận diện một sự kiện logic; ID rỗng chưa thể dùng để khử lặp. |
| **order_id**, **customer_id** | Đối tượng liên quan; tính bắt buộc phụ thuộc loại sự kiện và quy tắc khách vãng lai. |
| **event_type**, **status** | Loại nghiệp vụ và trạng thái; dùng để phân nhóm, xét ngoại lệ. |
| **total_amount**, **currency** | Số tiền và loại tiền; cách biểu diễn hoàn tiền cần được xác nhận. |
| **event_at** | Thời điểm sự kiện phát sinh do nguồn công bố. |
| **ingested_at** | Thời điểm hệ thống tiếp nhận gắn dấu thời gian. |

Trong ví dụ, **ingested_at không NULL theo hợp đồng của tầng tiếp nhận**. Nếu hợp đồng này không được đảm bảo trên thực tế, cần kiểm tra bằng log hoặc bảng nhập thô trước bước lọc; các dòng thiếu thời điểm nạp có thể không xuất hiện trong truy vấn theo thời gian.

**Phạm vi minh họa:** tất cả lần tiếp nhận có **ingested_at từ 00:00 ngày 01/11/2026 (UTC+07), bao gồm, đến trước 00:00 ngày 02/11/2026 (UTC+07)**. Phạm vi này đo *lưu lượng nhận được trong ngày*, không đồng nghĩa toàn bộ sự kiện nghiệp vụ *phát sinh trong ngày*. Sự kiện đến muộn từ ngày trước vẫn thuộc tập đang khảo sát.

**Khóa logic:** (tenant_id, source_system, event_id). **Mục đích sử dụng:** phát hiện bất thường giao dịch gần thời gian thực và hỗ trợ dữ liệu đơn hàng. Mức trễ 5 phút, danh mục currency VND/USD và các ngưỡng trong bài **chỉ là giả định học tập**, cần chủ sở hữu nghiệp vụ xác nhận trước khi dùng làm điều kiện đạt/không đạt.

### Những thông tin phải xuất hiện ở đầu báo cáo

| Trường metadata | Giá trị minh họa |
| --- | --- |
| Dataset và lớp dữ liệu | raw_order_events, lớp tiếp nhận thô |
| Grain | Một dòng cho một lần hệ thống nhận sự kiện |
| Khóa logic cần xác minh | tenant_id + source_system + event_id |
| Kỳ quan sát | [01/11/2026 00:00, 02/11/2026 00:00), UTC+07, theo ingested_at |
| Kỳ chốt/phiên bản nguồn | Snapshot tại thời điểm chạy; ghi run ID và phiên bản truy vấn |
| Đối tượng sử dụng | Nhóm chống gian lận, vận hành dữ liệu, phân tích nghiệp vụ |
| Ngoại lệ được biết | Sự kiện hoàn tiền và khách vãng lai có thể có quy tắc riêng |
| Chưa bao phủ | Sự kiện chưa bao giờ đến nguồn tiếp nhận; tính đúng đắn của số tiền so với sổ cái |

Nếu so sánh hai kỳ, phải giữ hoặc công bố thay đổi của **đơn vị đếm, bộ lọc, thời điểm chốt, khóa và phiên bản quy tắc**. Chỉ số “tốt lên” sau khi bỏ một nguồn lỗi ra khỏi mẫu số không chứng minh pipeline đã được cải thiện.

## 3. Những nhóm quan sát nên có trong báo cáo khám phá

Báo cáo nên được tổ chức theo câu hỏi chất lượng dữ liệu; một chỉ số có thể hỗ trợ nhiều chiều nhưng không thay thế các kiểm chứng chuyên sâu.

| Nhóm khảo sát | Phép đo hoặc dấu hiệu | Chiều chất lượng liên quan | Giới hạn cần nêu |
| --- | --- | --- | --- |
| **Cấu trúc và độ phủ trường** | Số cột, kiểu dữ liệu, thay đổi schema, tỷ lệ NULL/rỗng. | Đầy đủ, hợp lệ. | Giá trị có mặt chưa chắc đúng. |
| **Miền giá trị và phân bố** | Giá trị phổ biến, giá trị ngoài danh mục, min/max, phân vị, số 0/số âm. | Hợp lệ; gợi ý chính xác. | Ngoại lệ kinh doanh có thể hợp lệ; không tự coi outlier là sai. |
| **Khóa và lặp** | Thiếu thành phần khóa; số lần nhận dư theo khóa sự kiện; ID va chạm payload. | Đầy đủ, duy nhất, nhất quán. | Gửi lặp hợp lệ và xung đột ID phải được phân biệt. |
| **Quan hệ giữa cột/bảng** | Trạng thái không phù hợp loại sự kiện; thiếu tham chiếu đến đơn gốc. | Nhất quán. | Phải xác định quy tắc chuyển trạng thái, độ trễ đồng bộ. |
| **Đối soát với nguồn** | Sai khác tiền, trạng thái, số sự kiện hoặc số lượng đơn. | Chính xác, đầy đủ bản ghi. | Cần nguồn có thẩm quyền, cùng phạm vi/as-of. |
| **Thời gian và vận hành** | Timestamp thiếu/đảo chiều; độ trễ, p95/p99, số lượt nhận theo giờ. | Kịp thời. | Độ trễ tiếp nhận có thể khác độ trễ sẵn sàng cho người dùng. |
| **Biến động theo phân đoạn** | Lỗi theo tenant, nguồn, loại sự kiện, khu vực, khung giờ. | Tất cả. | Một thay đổi nghiệp vụ bình thường có thể làm phân bố đổi khác. |

### 3.1. Phân biệt giá trị thiếu, giá trị không hợp lệ và giá trị không áp dụng

Không nên gộp tất cả **NULL**, chuỗi rỗng, chuỗi toàn khoảng trắng, mã **UNKNOWN** và giá trị không áp dụng thành một loại mà không nêu quy tắc.

Ví dụ, **customer_id** có thể phải có đối với đơn của khách đã đăng nhập, nhưng được phép thiếu với đơn khách vãng lai. Tỷ lệ thiếu trên *mọi sự kiện* hữu ích cho khám phá; tỷ lệ **vi phạm quy tắc đầy đủ** chỉ được tính sau khi lọc đúng nhóm bắt buộc.

Tương tự, **total_amount < 0** là dấu hiệu cần phân nhóm theo **event_type**. Nếu nguồn mô hình hóa hoàn tiền bằng số âm, phép đếm này không đủ để khẳng định có lỗi hợp lệ.

### 3.2. Phân biệt phân bố lệch và dữ liệu sai

Nếu p99 của số tiền tăng gấp ba hoặc lượng sự kiện nguồn POS giảm mạnh so với những ngày trước, đây là **tín hiệu cần điều tra**. Có thể do lỗi mapping, mất dữ liệu, chương trình khuyến mại hoặc thay đổi mùa vụ.

Để đưa nhận định vào báo cáo, tối thiểu cần nêu:

1. Phân bố hoặc baseline dùng để so sánh: cùng giờ, cùng ngày trong tuần, cùng phân đoạn, cùng cách tính.
2. Quy mô mẫu số, sự kiện ngoại lệ, các thay đổi nguồn/schema và chất lượng timestamp.
3. Một hoặc nhiều giả thuyết và **phép kiểm tra phân biệt** chúng.

Các phân vị như p95/p99 bổ sung cho trung bình khi khảo sát độ trễ; **không suy ra SLA chỉ từ p95**. Chẳng hạn yêu cầu “99% sự kiện đến trong 5 phút” phải đo tỷ lệ thực tế trong giới hạn 5 phút, trên tập sự kiện đủ điều kiện được xác định rõ.

## 4. Ví dụ một báo cáo khám phá có số liệu

Giả sử sau khi đối chiếu tính đúng của truy vấn, nhóm thu được **10.000 lần tiếp nhận** trong kỳ khảo sát. Các số dưới đây là **dữ liệu minh họa độc lập**: một dòng có thể góp mặt trong nhiều chỉ số, nên không được cộng các số vi phạm để suy ra tổng số dòng lỗi phân biệt.

| Quan sát | Số lượng | Tỷ lệ và mẫu số | Diễn giải ban đầu |
| --- | ---: | --- | --- |
| Thiếu ít nhất một thành phần khóa sự kiện | 20 | 20/10.000 = **0,20%** | Không thể nhận diện tin cậy sự kiện logic; cần xem thành phần thiếu. |
| Thiếu customer_id | 160 | 160/10.000 = **1,60%** | Tín hiệu về completeness; chưa loại trừ trường hợp khách vãng lai hợp lệ. |
| Currency ngoài danh mục VND/USD hoặc NULL | 70 | 70/10.000 = **0,70%** | Nghi vấn validity; danh mục nguồn cần được kiểm chứng. |
| Dòng nhận dư theo khóa sự kiện hợp lệ | 55 | 55/10.000 = **0,55%** | Có thể do retry; chưa biết các dòng có payload giống nhau không. |
| Timestamp thiếu hoặc thứ tự thời gian bất thường | 40 | 40/10.000 = **0,40%** | Không thể đánh giá độ trễ tin cậy cho 40 dòng này. |
| Đến sau 5 phút trên tập timestamp hợp lệ | 420 | 420/9.960 ≈ **4,22%** | Cần xác nhận SLA thực tế và điểm kết thúc đo trễ. |
| Total amount âm | 35 | 35/10.000 = **0,35%** | Cần xác minh có phải là hoàn tiền hoặc điều chỉnh. |

Các giả định giúp giải thích bảng: **9.960** dòng có **event_at** và **ingested_at** theo thứ tự hợp lệ; 40 dòng còn lại không đủ điều kiện tính độ trễ. **55 dòng nhận dư** được đếm sau khi bỏ các dòng thiếu thành phần khóa ra khỏi phép nhóm; chúng không phải 55 đơn hàng trùng. Những số liệu này chưa đối soát hệ thống nguồn, chưa xác nhận nguyên nhân và chưa thể hiện số sự kiện đáng lẽ phải đến.

### 4.1. Tóm tắt điều hành mẫu

> Trong 10.000 lần tiếp nhận sự kiện, dấu hiệu đáng ưu tiên nhất là **420/9.960 sự kiện đến sau mốc 5 phút giả định**, vì có thể ảnh hưởng quyết định chống gian lận tại thời điểm giao dịch. Tiếp theo là **55 lần tiếp nhận dư theo khóa sự kiện**, vì pipeline có thể xử lý lặp nếu không có cơ chế idempotency. Các phép đo vẫn là quan sát sơ bộ: phải xác nhận SLA, phân tích log retry, đối chiếu payload và kiểm tra nguồn công bố số sự kiện trước khi quyết định mức độ lỗi thực tế.

Một tóm tắt điều hành tốt tập trung vào **ý nghĩa và hành động có thể kiểm chứng**, trong khi phần chi tiết lưu mẫu số, truy vấn, phân bố và giới hạn của kết luận.

## 5. Thực hành SQL tạo bằng chứng có thể tái lập

Giả sử PostgreSQL có bảng **raw_order_events** với các cột:

~~~text
tenant_id       TEXT
source_system   TEXT
event_id        TEXT
order_id        TEXT
customer_id     TEXT
event_type      TEXT
status          TEXT
total_amount    NUMERIC(14,2)
currency        TEXT
event_at        TIMESTAMPTZ
ingested_at     TIMESTAMPTZ NOT NULL
~~~

### 5.1. Đo trên toàn bộ lần tiếp nhận trong cửa sổ nạp

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
), profile AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (
            WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''
               OR source_system IS NULL OR BTRIM(source_system) = ''
               OR event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_key_rows,
        COUNT(*) FILTER (
            WHERE customer_id IS NULL OR BTRIM(customer_id) = ''
        ) AS missing_customer_rows,
        COUNT(*) FILTER (
            WHERE currency IS NULL
               OR currency NOT IN ('VND', 'USD')
        ) AS unexpected_currency_rows,
        COUNT(*) FILTER (WHERE total_amount < 0)
            AS negative_amount_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NULL OR ingested_at < event_at
        ) AS invalid_clock_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NOT NULL AND ingested_at >= event_at
        ) AS valid_clock_rows,
        COUNT(*) FILTER (
            WHERE event_at IS NOT NULL
              AND ingested_at >= event_at
              AND ingested_at > event_at + INTERVAL '5 minutes'
        ) AS late_5min_rows
    FROM scoped
), repeats AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_event_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
          AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
          AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) repeated_keys
)
SELECT
    p.received_rows,
    p.missing_event_key_rows,
    p.missing_customer_rows,
    p.unexpected_currency_rows,
    p.negative_amount_rows,
    p.invalid_clock_rows,
    p.valid_clock_rows,
    p.late_5min_rows,
    r.extra_event_copies,
    ROUND(100.0 * p.late_5min_rows
          / NULLIF(p.valid_clock_rows, 0), 2) AS late_5min_pct,
    ROUND(100.0 * r.extra_event_copies
          / NULLIF(p.received_rows, 0), 2) AS extra_event_copies_pct
FROM profile p
CROSS JOIN repeats r;
~~~

**Cách diễn giải:**

- **received_rows** là số lần tiếp nhận vật lý, bao gồm những sự kiện gửi lại. Mẫu số này có thể khác số **sự kiện logic** sau khi kiểm chứng khóa và khử lặp.
- **missing_event_key_rows** tính thiếu bất kỳ thành phần nào của khóa ba cột; phần trăm cần dùng mẫu số received_rows và không gọi đó là tỷ lệ “sự kiện bị mất”.
- **extra_event_copies** là số lần nhận dư sau khi giữ một lần cho mỗi khóa sự kiện hợp lệ. Đây chỉ là **ứng viên gửi lặp**, vì ID giống nhau nhưng payload khác nhau có thể là xung đột cần điều tra.
- **invalid_clock_rows** đo thiếu event_at hoặc event_at xảy ra sau ingested_at; cần đối chiếu đồng hồ, thời gian nguồn và lỗi dữ liệu. **valid_clock_rows** là mẫu số của phép đo trễ, không bao gồm 40 dòng timestamp lỗi trong ví dụ.
- **late_5min_pct** là tỷ lệ **đến sau mốc 5 phút giả định** trong nhóm đo được; dấu bằng 5 phút được coi là đạt. Nó chưa chứng minh vi phạm SLA thực tế khi chưa chốt điều kiện phục vụ chống gian lận.
- Khi không có dòng đủ điều kiện, NULL từ **NULLIF** là kết quả **chưa tính được**; không được thay bằng 0% hoặc 100% mà không ghi chú.
- Phép đo trên một bảng này chưa đánh giá **accuracy** của số tiền hoặc **completeness** của sự kiện chưa từng tới bảng đích; phải đối soát với nguồn có thẩm quyền và manifest giao nhận.

### 5.2. Phân đoạn để biết lỗi tập trung ở đâu

Tỷ lệ toàn hệ thống có thể che khuất một nguồn hoặc một khoảng giờ gặp sự cố. Tạo báo cáo theo nguồn, tenant, loại sự kiện hoặc giờ tiếp nhận để xác định **mức độ lan rộng** và thời điểm bất thường bắt đầu.

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
)
SELECT
    source_system,
    DATE_TRUNC('hour',
        ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS ingest_hour_vn,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at < event_at
    ) AS invalid_clock_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at >= event_at
    ) AS valid_clock_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL AND ingested_at >= event_at
          AND ingested_at > event_at + INTERVAL '5 minutes'
    ) AS late_5min_rows,
    ROUND(
        (
            PERCENTILE_CONT(0.95) WITHIN GROUP (
                ORDER BY EXTRACT(EPOCH FROM (
                    ingested_at - event_at
                ))::double precision
            ) FILTER (
                WHERE event_at IS NOT NULL AND ingested_at >= event_at
            )
        )::numeric, 1
    ) AS lag_p95_seconds
FROM scoped
GROUP BY source_system,
         DATE_TRUNC('hour',
             ingested_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
         )
ORDER BY ingest_hour_vn, source_system;
~~~

**Lưu ý khi đọc:** một nguồn có rất ít bản ghi có thể xuất hiện tỷ lệ lỗi lớn do mẫu nhỏ. Cần xem cả **số dòng** và **tỷ lệ**, không chỉ phần trăm. Đo p95 trên các dòng timestamp hợp lệ; 95% nằm ở hoặc dưới giá trị phân vị theo cách tính mẫu được chọn. Với các cửa sổ giờ rất ít sự kiện, p95 không đủ ổn định để tự động kết luận chất lượng suy giảm.

Nếu phát hiện đỉnh trễ tập trung trong giờ 09:00–10:00 ở nguồn POS, ghi điều đó thành một **quan sát có phạm vi** rồi kiểm tra lịch batch, lag queue, retry, sự cố mạng hoặc thay đổi ứng dụng trong cùng giờ. Không suy ra nguyên nhân từ đồ thị một mình.

### 5.3. Phát hiện ID giống nhau nhưng nội dung mâu thuẫn

Để phân biệt retry giống hệt với nguy cơ tái sử dụng ID, có thể xác minh số **biến thể payload nghiệp vụ** trong mỗi nhóm khóa sự kiện:

~~~sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
)
SELECT
    tenant_id, source_system, event_id,
    COUNT(*) AS received_copies,
    COUNT(DISTINCT (
        order_id, customer_id, event_type,
        status, total_amount, currency, event_at
    )) AS payload_variants
FROM scoped
WHERE tenant_id IS NOT NULL AND BTRIM(tenant_id) <> ''
  AND source_system IS NOT NULL AND BTRIM(source_system) <> ''
  AND event_id IS NOT NULL AND BTRIM(event_id) <> ''
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1
ORDER BY payload_variants DESC, received_copies DESC;
~~~

Nhóm có **payload_variants = 1** có thể là retry cùng nội dung; nhóm có **payload_variants > 1** là dấu hiệu xung đột cần đối soát nguồn. Truy vấn dùng tập trường minh họa; nếu payload thật chứa thêm thuộc tính quan trọng, phải bổ sung trước khi kết luận hai thông điệp giống nhau. **Không tự động xóa các nhóm mâu thuẫn chỉ để làm giảm tỷ lệ trùng**.

### 5.4. Bổ sung kiểm chứng bằng Java ở bước tiếp nhận

SQL giúp khảo sát cả tập dữ liệu; Java có thể gắn **mã tín hiệu** cho từng sự kiện để nhóm vận hành thu thập bằng chứng liên tục. Đoạn mã Java 17+ sau minh họa việc tách dấu hiệu và quy tắc đã xác nhận:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

record ReceivedEvent(
        String eventId, String currency, BigDecimal totalAmount,
        Instant eventAt, Instant ingestedAt) {}

record Finding(String ruleId, String kind) {}

class ProfilingSignals {
    static List<Finding> inspect(ReceivedEvent e) {
        List<Finding> findings = new ArrayList<>();

        if (e.eventId() == null || e.eventId().isBlank()) {
            findings.add(new Finding(
                    "COM-EVENT-KEY-01", "MISSING_EVENT_ID"));
        }
        if (e.currency() == null
                || !Set.of("VND", "USD").contains(e.currency())) {
            findings.add(new Finding(
                    "PROFILE-CURRENCY-01", "UNEXPECTED_CURRENCY"));
        }
        if (e.totalAmount() != null
                && e.totalAmount().signum() < 0) {
            findings.add(new Finding(
                    "PROFILE-AMOUNT-01", "NEGATIVE_AMOUNT_CANDIDATE"));
        }
        if (e.eventAt() == null || e.ingestedAt() == null) {
            findings.add(new Finding(
                    "PROFILE-CLOCK-01", "MISSING_TIMESTAMP"));
        } else {
            Duration lag = Duration.between(e.eventAt(), e.ingestedAt());
            if (lag.isNegative()) {
                findings.add(new Finding(
                        "PROFILE-CLOCK-01", "REVERSED_TIMESTAMP"));
            } else if (lag.compareTo(Duration.ofMinutes(5)) > 0) {
                findings.add(new Finding(
                        "PROFILE-LAG-01", "LAG_OVER_PROPOSED_LIMIT"));
            }
        }
        return findings;
    }
}
~~~

Đây là **tín hiệu để tổng hợp và xác minh**, chưa phải bộ kiểm soát đầy đủ: hàm không phát hiện duplicate giữa nhiều dòng, không kiểm tra đủ các thành phần khóa tenant/nguồn, và không biết số tiền thực sự chính xác hay không. Trong triển khai thật nên bổ sung phân loại theo event_type, hợp đồng schema, ngưỡng đã duyệt, phiên bản quy tắc, cùng cơ chế lưu mã lỗi, nguồn và tham chiếu bản ghi an toàn.

## 6. Phân loại kết quả trước khi đưa vào danh sách ưu tiên

Một nguyên tắc cốt lõi: **không viết suy đoán vào cột kết quả thực đo**.

| Loại thông tin | Ví dụ cách ghi chính xác | Tránh ghi |
| --- | --- | --- |
| **Sự kiện quan sát được (fact)** | “Trong kỳ đo, có 55 lần nhận dư theo khóa sự kiện hợp lệ”. | “55 giao dịch bị nhân đôi doanh thu”. |
| **Giả thuyết (hypothesis)** | “Có thể nguồn đang retry sau timeout”. | “Timeout chính là nguyên nhân”. |
| **Giới hạn bằng chứng (limitation)** | “Chưa so payload, chưa đối soát số sự kiện nguồn công bố”. | “Mọi sự kiện trùng đều giống nhau”. |
| **Đề xuất kiểm tra (next check)** | “So payload cùng event ID và đối chiếu log retry theo nguồn/giờ”. | “Xóa mọi event ID trùng”. |
| **Lỗi đã xác nhận (confirmed issue)** | “Đã đối soát với nguồn, hai payload khác nhau cùng event ID và vi phạm hợp đồng ID”. | “Trùng ID là lỗi” khi chưa có hợp đồng định danh. |

Một **finding** trong báo cáo nên có tối thiểu: mã vấn đề, mô tả, dataset, kỳ đo, grain, khóa, quy tắc hoặc truy vấn, số lượng, mẫu số, độ tin cậy của bằng chứng, tác động tiềm tàng, liên kết mẫu/trace, câu hỏi còn mở và người phụ trách xác minh.

Đặc biệt với ba chiều sau, phải cẩn trọng:

- **Chính xác:** phân bố tiền bất thường không chứng minh số tiền sai; phải đối soát hệ thống thanh toán/sổ cái theo cùng giao dịch, trạng thái hoàn tiền và thời điểm chốt.
- **Nhất quán:** trạng thái đơn hàng khác trạng thái thanh toán có thể do thời gian đồng bộ được phép; chỉ xác nhận lỗi khi đã xét quy tắc chuyển trạng thái và độ trễ hợp đồng.
- **Đầy đủ bản ghi:** không thể xác định sự kiện bị thiếu chỉ bằng cách đếm những bản ghi đã nhận. Cần manifest nguồn, dải sequence được cam kết hoặc danh sách sự kiện nguồn dự kiến.

## 7. Ưu tiên vấn đề cần xác minh theo rủi ro

Không nên ưu tiên chỉ theo **số dòng bất thường**. Vấn đề hiếm gặp nhưng có thể kích hoạt thu tiền hai lần có thể đáng điều tra trước cột tùy chọn thiếu ở hàng nghìn bản ghi. Tuy nhiên, các mức xếp hạng cần **được giải thích**; điểm số chỉ hỗ trợ thống nhất thứ tự làm việc.

### 7.1. Một khung chấm điểm minh họa

Đặt ba tiêu chí trên thang **1–5**:

| Tiêu chí | Mức 1 | Mức 3 | Mức 5 |
| --- | --- | --- | --- |
| **Tác động nghiệp vụ (I)** | Chủ yếu ảnh hưởng báo cáo phụ. | Gây gián đoạn thao tác hoặc sai báo cáo được sử dụng thường xuyên. | Có thể gây quyết định giao dịch sai, mất tiền hoặc sự cố trọng yếu. |
| **Phơi nhiễm (E)** | Rất ít đối tượng hoặc luồng ít người sử dụng. | Nhiều giao dịch trong một nguồn/nhóm quan trọng. | Phổ biến hoặc ảnh hưởng quy trình trọng yếu quy mô lớn. |
| **Tính cấp thiết (U)** | Có thể kiểm tra trong chu kỳ kế hoạch. | Cần xác minh trong vài ngày để tránh ảnh hưởng lan rộng. | Cần xác minh ngay trước quyết định hoặc hành động sắp diễn ra. |

Điểm tham khảo: **Priority Score = I × E × U**. Ví dụ quy ước nội bộ: **P1 nếu từ 60 điểm**, **P2 từ 30–59 điểm**, **P3 dưới 30 điểm**. Khi có rủi ro an toàn, gian lận, tài chính nghiêm trọng hoặc yêu cầu bắt buộc, chủ sở hữu có thể **nâng P0** bất kể điểm. Đây là **cách tổ chức bài tập**, không phải tiêu chuẩn quốc tế hay bằng chứng định lượng xác suất lỗi.

**Độ tin cậy của bằng chứng (confidence) phải được ghi riêng**, chẳng hạn thấp/trung bình/cao. Một giả thuyết chưa xác nhận nhưng có tác động cực lớn vẫn đáng được kiểm tra nhanh; điểm confidence thấp không đồng nghĩa ưu tiên thấp.

### 7.2. Bảng xếp ưu tiên từ ví dụ

| Thứ tự | Phát hiện cần xác minh | I × E × U | Điểm/ưu tiên | Mức bằng chứng | Phép kiểm chứng tiếp theo |
| --- | --- | --- | --- | --- | --- |
| 1 | **420 sự kiện đến sau 5 phút** trong 9.960 dòng đo được. | 5 × 4 × 4 | **80 / P1** | Cao về số liệu; chưa duyệt SLA. | Chốt thời điểm cần dữ liệu, SLA, phân tích lag theo nguồn/giờ, log queue. |
| 2 | **55 lần tiếp nhận dư** theo khóa sự kiện. | 5 × 3 × 5 | **75 / P1** | Cao về số đếm; thấp về nguyên nhân. | So payload, kiểm tra log retry và tác động idempotency tại downstream. |
| 3 | **20 dòng thiếu khóa sự kiện**. | 5 × 2 × 4 | **40 / P2** | Cao về phát hiện. | Xác định thành phần thiếu, nguồn phát sinh, khả năng đối soát và cách ly. |
| 4 | **70 dòng currency ngoài danh mục giả định**. | 4 × 3 × 3 | **36 / P2** | Trung bình; chưa chốt domain. | Xác minh danh mục loại tiền theo từng nguồn và loại nghiệp vụ. |
| 5 | **35 dòng số tiền âm**. | 4 × 2 × 3 | **24 / P3** | Cao về dấu hiệu; thấp về lỗi thực sự. | Nhóm theo hoàn tiền/điều chỉnh, đối soát hợp đồng amount. |
| 6 | **160 dòng thiếu customer_id**. | 3 × 3 × 2 | **18 / P3** | Cao về giá trị thiếu; chưa rõ ngoại lệ. | Xác định nhóm bắt buộc có khách hàng, phân đoạn theo event_type. |

Điểm **I, E, U** ở đây là giả định để học cách ra quyết định, **không được suy ra tự động từ tỷ lệ phần trăm**. Phơi nhiễm còn phụ thuộc nhóm sử dụng và khả năng lan truyền của một lỗi. Khi nghiệp vụ xác nhận 55 lần retry đều được xử lý idempotent và không ảnh hưởng dữ liệu cuối, điểm tác động phải được đánh giá lại.

### 7.3. Từ mức ưu tiên đến câu hỏi kiểm chứng rõ ràng

Mỗi vấn đề ưu tiên cần **điều kiện kết luận** và **bước tiếp theo**, tránh một dòng chung chung “điều tra nguyên nhân”.

| ID | Cần chứng minh | Bằng chứng cần thu thập | Người phối hợp | Kết luận/đầu ra mong đợi |
| --- | --- | --- | --- | --- |
| DQ-PRF-001 | Trễ trên 5 phút có vi phạm mục đích chống gian lận không? | SLA đã duyệt, event_at, thời điểm sẵn sàng cho engine, log queue và nguồn. | Fraud Owner + Data Engineer | Xác nhận số sự kiện vi phạm **đúng điểm đo**; có phương án cảnh báo/tối ưu. |
| DQ-PRF-002 | Trùng khóa là retry an toàn hay xung đột? | Payload từng event ID, lịch retry, nhật ký downstream và hiệu lực khóa idempotency. | Data Engineer + đội nguồn | Phân loại replay/xung đột; số tác động, nơi cần chặn/cách ly. |
| DQ-PRF-003 | Thiếu event ID gây mất khả năng nhận diện như thế nào? | Bản ghi mẫu đã che dữ liệu, mapping schema, luồng sinh ID, log thất bại. | Data Owner + Ingestion Engineer | Định nghĩa quy tắc bắt buộc và cách sửa tại nguồn. |
| DQ-PRF-004 | Currency nào thật sự được hỗ trợ? | Danh mục nguồn, từng event_type, quy tắc chuyển đổi và phiên bản schema. | Finance Owner + Data Analyst | Danh sách giá trị hợp lệ đã duyệt, tỷ lệ lỗi xác nhận. |

Với những vấn đề xác nhận, mở công việc sửa lỗi và quy định **ngưỡng cảnh báo sau khắc phục**. Với những vấn đề bác bỏ, ghi lý do, bằng chứng và cập nhật quy tắc profiling để giảm cảnh báo giả; không lặng lẽ xóa khỏi lịch sử.

## 8. Cấu trúc báo cáo nên bàn giao

Một báo cáo dễ đọc có thể gồm bảy phần theo thứ tự:

1. **Tóm tắt điều hành:** phát hiện chính, rủi ro, quyết định đang chờ và hành động cần ưu tiên.
2. **Phạm vi và mục đích sử dụng:** dataset, nguồn, grain, khóa, kỳ đo, thời điểm chốt, bộ lọc, phần loại trừ.
3. **Phương pháp và độ bao phủ:** phiên bản SQL/Java, profiling toàn tập hay lấy mẫu, số dòng, các quy tắc có và chưa có nguồn xác minh.
4. **Bảng chỉ số và phân đoạn:** count, numerator/denominator, tỷ lệ, phân vị, baseline, nhóm nổi bật, biểu đồ xu hướng khi hữu ích.
5. **Danh mục phát hiện:** bằng chứng, giả thuyết, giới hạn, tác động và trạng thái xác minh của từng issue.
6. **Ưu tiên và kế hoạch kiểm chứng:** điểm hoặc quy tắc xếp ưu tiên, người phụ trách, dữ liệu cần lấy, hạn và điều kiện kết luận.
7. **Phụ lục tái lập:** run ID, định nghĩa quy tắc, truy vấn, hash/phiên bản tài liệu, mẫu đã ẩn dữ liệu nhạy cảm, nguồn đối chiếu.

### Mẫu một dòng “finding” có thể sử dụng lại

~~~text
Issue ID:       DQ-PRF-002
Dataset:        raw_order_events
Grain:          Một lần tiếp nhận vật lý
Scope:          ingested_at trong [2026-11-01, 2026-11-02), UTC+07
Business key:   (tenant_id, source_system, event_id)
Rule/SQL:       PROFILE-EVENT-REPEAT-01 / truy vấn phiên bản 1
Observation:    55 dòng nhận dư / 10.000 lần tiếp nhận = 0,55%
Status:         NEEDS_VALIDATION
Hypothesis:     Retry sau timeout; chưa kiểm tra payload
Business risk:  Có thể xử lý nhiều lần nếu downstream không idempotent
Evidence:       run_id, nhóm khóa, log retry, mẫu ẩn thông tin
Priority:       P1 (ví dụ), confidence: medium
Owner:          Data Engineering
Next action:    So payload, kiểm tra idempotency và xác minh tác động
Exit criteria:  Phân loại được nhóm replay/xung đột; có kết luận và xử lý
~~~

Nếu báo cáo được chạy định kỳ, lưu cả **chỉ số về lượng dữ liệu được đánh giá**. Ví dụ tỷ lệ lỗi giảm từ 3% xuống 0,1% nhưng lưu lượng giảm 90% có thể do dữ liệu bị lọc/mất, không phải do chất lượng thực sự cải thiện.

### Cách trình bày trực quan

Đối với dữ liệu nhiều chiều, một báo cáo có thể sử dụng bảng tỷ lệ theo nguồn, biểu đồ tuyến thời gian và phân phối độ trễ. Luôn hiển thị **kỳ đo và mẫu số** gần hình; ghi rõ liệu nhóm không đủ timestamp có bị loại khỏi phân vị không.

~~~mermaid
flowchart TD
    A[Chốt mục đích, phạm vi và grain] --> B[Profiling và phân đoạn]
    B --> C[Tổng hợp quan sát + mẫu số + bằng chứng]
    C --> D[Phân biệt dấu hiệu và vấn đề đã xác nhận]
    D --> E[Đánh giá tác động, phơi nhiễm, cấp thiết]
    E --> F[Danh sách ưu tiên xác minh]
    F --> G[Đối soát nguồn, log và quy tắc nghiệp vụ]
    G --> H{Đã đủ bằng chứng?}
    H -->|Có lỗi| I[Sửa nguồn / cách ly / cảnh báo / theo dõi]
    H -->|Ngoại lệ hợp lệ| J[Cập nhật quy tắc và ghi quyết định]
    H -->|Chưa rõ| G
    I --> K[Đo lại theo định nghĩa ổn định]
    J --> K
~~~

## 9. Sai lầm thường gặp khi khám phá và ưu tiên

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Cộng mọi số dòng vi phạm thành “tổng lỗi”. | Một dòng có thể vi phạm nhiều quy tắc; khóa logic và grain khác nhau. | Báo tỷ lệ từng quy tắc và tính số dòng lỗi phân biệt riêng nếu cần. |
| Dùng số dòng đã nhận làm mẫu số cho “đủ bản ghi”. | Không phát hiện dữ liệu không bao giờ được gửi. | Đối soát manifest, ID/sequence hoặc số lượng nguồn công bố. |
| Gọi mọi giá trị âm hoặc outlier là sai. | Hoàn tiền và thay đổi kinh doanh có thể hợp lệ. | Phân nhóm theo loại nghiệp vụ; kiểm chứng với Data Owner. |
| Dùng khóa order_id để kiểm tra trùng mọi bảng. | Một đơn có nhiều dòng hàng/sự kiện/phiên bản hợp lệ. | Chốt grain và khóa riêng cho snapshot, sự kiện, lịch sử. |
| Đếm tỷ lệ trễ trên tất cả dòng khi timestamp thiếu. | Phép đo bị sai hoặc dòng lỗi bị che khuất. | Báo riêng số timestamp không hợp lệ; tỷ lệ trễ trên tập đo được. |
| Chỉ hiển thị một chỉ số trung bình toàn hệ thống. | Nguồn nhỏ nhưng rủi ro cao có thể bị che khuất. | Phân đoạn theo tenant, nguồn, giờ và tác vụ sử dụng. |
| Đánh đồng mức độ tự tin với mức độ rủi ro. | Vấn đề rủi ro lớn nhưng ít bằng chứng bị đẩy xuống cuối. | Ghi confidence riêng; ưu tiên kiểm chứng theo tác động/khẩn cấp. |
| Dùng ngưỡng minh họa như chuẩn đã phê duyệt. | Báo cáo nhầm lỗi, phát cảnh báo giả. | Ghi trạng thái PROPOSED/APPROVED và người phê duyệt. |
| Tự động xóa bản ghi “trùng” trước kiểm tra payload. | Có thể mất sự kiện xung đột hoặc làm mất bằng chứng. | Giữ raw, phân loại replay/xung đột, cách ly khi chưa rõ. |
| Báo cáo không có người xử lý và điều kiện kết luận. | Phát hiện bị tồn đọng, không biết khi nào đóng vấn đề. | Gắn owner, bước xác minh, hạn và exit criteria. |

## 10. Bài tập thực hành

Một luồng khác có **5.000 lần tiếp nhận** trong kỳ. Kết quả profiling giả định:

- **12 dòng** thiếu ít nhất một thành phần khóa sự kiện.
- **45 dòng nhận dư** theo khóa sự kiện hợp lệ.
- **50 dòng** có timestamp thiếu hoặc thứ tự thời gian bất thường.
- Trong **4.950 dòng có timestamp hợp lệ**, có **200 dòng** đến sau mốc 5 phút đề xuất.
- **25 dòng** có số tiền âm; tất cả đều mang **event_type = REFUND**, nhưng hợp đồng biểu diễn amount chưa được xác minh.
- Một nhóm người dùng báo cáo rằng đơn hàng xuất hiện trên màn hình chậm; chưa biết UI có dùng chính luồng dữ liệu đang khảo sát hay không.

**Yêu cầu:**

1. Tính tỷ lệ thiếu khóa sự kiện, tỷ lệ dòng nhận dư và tỷ lệ đến sau mốc 5 phút theo **mẫu số phù hợp**.
2. Viết hai câu **quan sát khách quan** và hai câu **giả thuyết cần kiểm chứng**, không trộn chúng.
3. Nêu vì sao chưa thể kết luận rằng 25 dòng số tiền âm là lỗi và rằng chính luồng này làm màn hình cập nhật chậm.
4. Chọn hai phát hiện cần xác minh trước nếu luồng phục vụ cảnh báo chống gian lận, nêu tác động, bằng chứng cần lấy, owner và điều kiện kết luận. Có thể dùng khung I × E × U, nhưng phải giải thích điểm.
5. Liệt kê ba thông tin cần bổ sung để đưa báo cáo từ “sơ bộ” thành kết luận chất lượng có thể chấp nhận.

### Gợi ý đáp án

1. Thiếu khóa = **12/5.000 = 0,24%**; dòng nhận dư = **45/5.000 = 0,90%**; đến sau mốc 5 phút trên timestamp hợp lệ = **200/4.950 ≈ 4,04%**. Đồng thời báo **50/5.000 = 1,00%** timestamp không dùng được, tránh ẩn ngoại lệ.
2. Quan sát: “Có 45 dòng nhận dư theo khóa sự kiện hợp lệ”, “Có 200/4.950 dòng đến sau 5 phút trên tập đo được”. Giả thuyết: “Nguồn có thể gửi lại sau timeout”, “Queue xử lý có thể gây tăng độ trễ”. Cần kiểm chứng nguyên nhân bằng log và đối soát.
3. Số âm có thể là cách biểu diễn hoàn tiền hợp lệ; cần xem hợp đồng nguồn và đối soát. UI có thể đọc từ dịch vụ, cache hoặc pipeline khác; phải xác định **đường đi dữ liệu** và các mốc timestamp trước khi quy lỗi cho luồng đang đo.
4. Có thể ưu tiên **độ trễ** và **lặp sự kiện** nếu chống gian lận phụ thuộc tính tức thời và xử lý đúng một lần logic; owner phù hợp là Data Engineer/Fraud Owner. Điều kiện kết luận: xác nhận SLA/điểm đo; chứng minh replay giống nhau hay xung đột; xác minh hệ thống nhận quyết định đã xử lý ra sao.
5. Ví dụ: (i) SLA và điều kiện nghiệp vụ đã phê duyệt; (ii) hợp đồng ID, quy tắc hoàn tiền và nguồn đối chiếu; (iii) mẫu số theo manifest nguồn, as-of, log pipeline, truy vấn/phiên bản có thể tái lập. Không có đủ bằng chứng thì giữ trạng thái **NEEDS_VALIDATION**.

## Ghi nhớ

- Báo cáo khám phá phải biến profiling thành **bằng chứng có ngữ cảnh, giới hạn và hành động cụ thể**, không chỉ liệt kê số liệu.
- Công bố **phạm vi, grain, khóa, tử số, mẫu số, kỳ đo, phương pháp và phần chưa quan sát được** cho mỗi chỉ số.
- Tách rõ **quan sát**, **giả thuyết**, **vấn đề xác nhận** và **quyết định**; dấu hiệu bất thường không tự chứng minh dữ liệu sai.
- Ưu tiên xác minh theo **tác động nghiệp vụ, phơi nhiễm và tính cấp thiết**; độ tin cậy bằng chứng được ghi riêng.
- SQL cung cấp số liệu theo tập và phân đoạn; Java giúp gắn tín hiệu ở tầng tiếp nhận; accuracy, completeness bản ghi và consistency thường cần **nguồn đối chiếu hoặc hợp đồng nghiệp vụ**.
- Danh mục có owner, bằng chứng, quy tắc, trạng thái, ngưỡng và cách đo lại sẽ giúp giám sát pipeline, xử lý bản ghi lỗi và cải thiện chất lượng dữ liệu theo đúng mục đích sử dụng.
