# Phát hiện bất thường bằng giới hạn nghiệp vụ

## Mục tiêu bài học

Trong module **DATA_QUALITY**, dữ liệu bất thường (*anomalous data*) là dữ liệu **đáng chú ý, cần được kiểm tra theo ngữ cảnh**, không mặc nhiên là dữ liệu sai. Một đơn hàng 25 triệu đồng có thể bất thường với khách mua lẻ nhưng hoàn toàn bình thường đối với đơn bán sỉ. Ngược lại, số lượng bằng 0 trong một đơn đã thanh toán có thể vi phạm quy tắc nghiệp vụ ngay cả khi thống kê lịch sử chứa nhiều bản ghi như vậy.

Bài học thuộc chương **Dữ liệu bất thường**, chủ đề **“Phát hiện bất thường bằng giới hạn nghiệp vụ”**, tập trung vào những **ngưỡng, miền giá trị và quan hệ được doanh nghiệp phê duyệt**. Khác với cách chỉ tìm giá trị lệch phân bố bằng z-score hay IQR, phương pháp này trả lời: **giá trị có vượt điều kiện cho phép của đúng loại giao dịch, thời điểm, nguồn và tiền tệ hay không?**

Bài kết nối **data profiling**, thiết kế **quy tắc và metric**, xử lý bản ghi lỗi, **quality gate**, giám sát pipeline và thực hành **PostgreSQL/Java 17+**. Những luật này cần phối hợp cùng các chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**; một ngưỡng đơn lẻ không thay thế kiểm soát chất lượng tổng thể.

Sau khi học, người học có thể:

1. Phân biệt **giá trị hiếm theo thống kê**, **cảnh báo mềm**, **vi phạm ngưỡng cứng** và **dữ liệu chưa đủ bằng chứng**.
2. Xác định ngưỡng theo **đơn vị, tenant, kênh nghiệp vụ, trạng thái, thời gian hiệu lực và phiên bản chính sách**.
3. Chọn đúng **ngưỡng đang có hiệu lực tại thời điểm giao dịch**, kể cả khi sự kiện đến pipeline muộn.
4. Viết SQL PostgreSQL phân loại bản ghi, phát hiện **thiếu hoặc chồng lấn chính sách**, tính metric đúng mẫu số.
5. Xây bộ đánh giá Java 17 sử dụng `BigDecimal` và quyết định gate `PASS/WARN/HOLD/BLOCK`.
6. Quản trị ngoại lệ hợp lệ, giảm cảnh báo giả và giữ bằng chứng để điều tra, replay và kiểm toán.

## 1. Giới hạn nghiệp vụ là gì?

**Giới hạn nghiệp vụ** (*business limit* hoặc *domain bound*) là ràng buộc về giá trị hoặc mối quan hệ mà người có thẩm quyền nghiệp vụ xác nhận áp dụng cho một **phạm vi nhất định**.

Ví dụ:

| Loại giới hạn | Quy tắc minh họa | Ý nghĩa |
| --- | --- | --- |
| Miền giá trị bắt buộc | Đơn đã thanh toán phải có `quantity > 0`. | Giá trị bằng 0/âm có thể là lỗi **validity**. |
| Ngưỡng cứng | Bán lẻ tenant A tối đa 10 sản phẩm/đơn trong phiên bản chính sách cũ. | Vượt hạn phải điều tra hoặc **BLOCK** theo contract. |
| Ngưỡng mềm | Đơn bán lẻ lớn hơn 2.000.000 VND cần kiểm tra thêm. | Có thể hợp lệ; tạo **WARN/REVIEW**. |
| Quan hệ giữa trường | `total_amount = quantity × unit_price` theo quy tắc làm tròn. | Tổng tiền không khớp là lỗi **consistency/accuracy**, không phải chỉ “đơn lớn”. |
| Tình huống ngoại lệ | Đơn bán sỉ có ngưỡng khác bán lẻ. | Không áp dụng một ngưỡng cho mọi phân khúc. |
| Ngưỡng theo thời gian | Từ mốc phê duyệt, số lượng tối đa tăng từ 10 lên 12. | Phải đối chiếu theo **effective time**. |
| Ngưỡng về kịp thời | Manifest nguồn phải có trước hạn chốt. | Một bất thường về **timeliness** của pipeline. |
| Ngưỡng theo tập dữ liệu | Tỷ lệ đơn vượt soft limit không quá X% trên một phân vùng đã chốt. | **Gate theo tập**, khác giới hạn cho từng bản ghi. |

Những con số ở bài này chỉ là **chính sách giả định để thực hành**. Không suy chúng thành hạn mức thực tế của ngành, ngân hàng hay hệ thống thương mại nào.

### 1.1. Bất thường khác dữ liệu sai

| Tình huống | Có thể kết luận? | Cần làm gì? |
| --- | --- | --- |
| Doanh thu một đơn lớn hơn mức thường gặp | **Ứng viên bất thường**, chưa chắc sai | Kiểm tra kênh, khách, khuyến mại, hạn mức và chứng từ. |
| Số lượng bán vượt hard limit của đúng contract | **Vi phạm luật**, nếu bằng chứng chính sách đáng tin | BLOCK/ngoại lệ có phê duyệt, điều tra nguyên nhân. |
| Số tiền lớn hơn soft threshold nhưng chưa vượt hard max | **Cảnh báo**, không đồng nghĩa giao dịch sai | Review theo rủi ro, giữ giao dịch nguyên gốc. |
| Không có mã tiền tệ hoặc không có chính sách áp dụng | **Chưa thể đánh giá giới hạn** | HOLD, bổ sung context/reference; không tự PASS. |
| Số tiền âm trong giao dịch `PAID` mà contract cấm | **Sai miền giá trị** | BLOCK bằng luật validity riêng. |
| Giá trị rất hiếm nhưng có chính sách ngoại lệ được duyệt | Có thể **hợp lệ**, không mặc nhiên là lỗi | Ghi exception ID, hiệu lực, phạm vi và audit. |

**Điểm mấu chốt:** một giá trị *unusual* không phải luôn *invalid*, và một giá trị *normal* về thống kê không tự chứng minh **đúng nghiệp vụ**.

### 1.2. Hard limit, soft limit và giới hạn động

- **Hard limit:** ngưỡng mà việc vượt quá là vi phạm chính sách đang có hiệu lực, trừ khi có quy trình ngoại lệ chính thức. Ví dụ `amount > 5.000.000 VND` cho một phân khúc được định nghĩa.
- **Soft limit:** ngưỡng để tăng mức giám sát. Ví dụ `amount > 2.000.000 VND` là `SOFT_LIMIT_ALERT` nhưng chưa phải `HARD_LIMIT_BREACH`.
- **Giới hạn động/ngữ cảnh:** thay đổi theo trạng thái, phân khúc, thị trường, kênh, mùa vụ hoặc phiên bản rule. Không đồng nghĩa “tự tăng ngưỡng mỗi khi có lỗi”.
- **Miền không thể chấp nhận:** `quantity <= 0` ở đơn `PAID` trong contract ví dụ. Đây là kiểm tra **validity trước khi xét hạn mức**.

Nếu điều kiện là “**không vượt quá 5 triệu**”, giá trị **đúng bằng 5 triệu được phép**; SQL phải dùng `>`, không phải `>=`. Mọi phép so sánh cần quy định rõ dấu bằng và cách làm tròn.

## 2. Định nghĩa đúng ngữ cảnh trước khi đặt giới hạn

Một giới hạn hữu ích phải trả lời được ít nhất những câu hỏi sau:

| Thuộc tính | Ví dụ | Vì sao quan trọng? |
| --- | --- | --- |
| `measure_name` | `order_total`, `quantity` | Đang so tiền, số lượng hay thời gian? |
| `unit / currency` | `VND`, `USD`, item, phút | Không so 5.000.000 VND với 5.000.000 USD. |
| `tenant / source` | A, B, CRM, POS | Các bên có hợp đồng khác nhau; namespace quan trọng. |
| `business_channel` | `RETAIL`, `WHOLESALE` | Số lượng/giá trị bình thường khác nhau. |
| `business_status` | `PAID`, `PENDING`, `CANCELLED` | Chỉ một số trạng thái nằm trong phạm vi luật. |
| `valid_from / valid_to` | Khoảng chính sách có hiệu lực | Giao dịch cũ không bị đánh giá theo quy tắc mới. |
| `effective_time_field` | `ordered_at` hoặc `posted_at` | Phải chọn đúng thời gian nghiệp vụ. |
| `boundary_semantics` | `amount > soft_max`, `amount > hard_max` | Tránh lỗi tại đúng ngưỡng. |
| `owner / approval` | Chủ nghiệp vụ phê duyệt | Không tùy ý sửa ngưỡng theo tỷ lệ lỗi hiện tại. |
| `policy_version / evidence_ref` | `retail-a-v1` | Tái lập kết quả và kiểm toán. |
| `severity / action` | WARN, HOLD, BLOCK | Kết quả phải có cách xử lý rõ. |

**Đặc biệt về đơn vị:** nếu nguồn gửi tiền ở **đồng** và nguồn khác gửi **nghìn đồng**, cả hai cùng ghi `currency='VND'` vẫn chưa đủ để so sánh. Nên định nghĩa `amount_unit` hoặc thỏa thuận giá trị đã quy về đơn vị nhỏ nhất/đơn vị báo cáo trước khi áp ngưỡng.

### 2.1. Giới hạn phải gắn thời gian hiệu lực

Giả sử tenant A / RETAIL / VN / VND thay chính sách lúc **2026-12-10 00:00 UTC**:

| Khoảng hiệu lực UTC | Số lượng tối đa | Soft amount | Hard amount |
| --- | ---: | ---: | ---: |
| Từ 01/11 đến **trước 10/12 00:00** | 10 | 2.000.000 VND | 5.000.000 VND |
| Từ **10/12 00:00** trở đi | 12 | 2.500.000 VND | 6.000.000 VND |

Dùng khoảng **nửa mở** `[valid_from, valid_to)`:

\[
\operatorname{applies}(p,t)
\iff p.valid\_from \le t
\land (p.valid\_to=\mathrm{NULL}\ \lor\ t<p.valid\_to).
\]

Một giao dịch ngày **09/12**, nhưng đến pipeline vào **11/12**, vẫn phải dùng **chính sách cũ** nếu contract dựa vào `ordered_at`. Chọn theo `ingested_at` sẽ tạo kết luận sai và làm mất tính tái lập.

### 2.2. Không tự tạo giới hạn từ dữ liệu lỗi

Cần phân biệt:

- **Business limit:** do chính sách/contract có thẩm quyền xác định.
- **Statistical threshold:** do phân bố dữ liệu gợi ý (phân vị, z-score, IQR, MAD), dùng để phát hiện ứng viên bất thường.
- **Adaptive threshold:** mô hình điều chỉnh theo thời gian và ngữ cảnh, phải được giám sát và kiểm định.

Nếu nguồn liên tục gửi sai khiến tổng tiền tăng gấp 100 lần, một thuật toán tự cập nhật phân vị từ chính dữ liệu lỗi có thể **tăng ngưỡng và không còn phát cảnh báo**. Với các giới hạn hard như không âm, tối đa được phê duyệt hoặc điều kiện pháp lý, không cho tự điều chỉnh mà thiếu thay đổi chính sách.

## 3. Tách các loại phát hiện và mức độ chắc chắn

Một hệ thống chất lượng nên trả **trạng thái + lý do + bằng chứng** chứ không chỉ `is_anomaly=true/false`.

| Trạng thái | Điều kiện minh họa | Hành động |
| --- | --- | --- |
| **WITHIN_LIMIT** | Đầu vào hợp lệ, khớp phép tính và không vượt soft/hard limit. | PASS luật giới hạn. |
| **SOFT_LIMIT_ALERT** | Vượt soft nhưng không vượt hard và các điều kiện khác đạt. | WARN/REVIEW. |
| **HARD_LIMIT_BREACH** | Vượt max quantity hoặc hard amount trong đúng policy. | BLOCK theo hợp đồng. |
| **INVALID_DOMAIN** | Số lượng/giá trị không thuộc miền bắt buộc của đơn PAID. | BLOCK kiểm tra validity. |
| **TOTAL_MISMATCH** | Tổng tiền không bằng phép tính đã chuẩn hóa. | BLOCK hoặc đối soát, không dùng số tiền lỗi để đánh giá thêm. |
| **MISSING_EVIDENCE** | Thiếu quantity, unit price hoặc amount bắt buộc. | HOLD/quarantine theo SLA, không tự kết luận bình thường. |
| **NO_ACTIVE_POLICY** | Không tìm thấy chính sách cho source/tenant/channel/currency và thời điểm đó. | HOLD; bổ sung/đối soát catalog, không áp đại ngưỡng khác. |
| **AMBIGUOUS_POLICY** | Có hơn một chính sách cùng scope và thời điểm. | BLOCK cấu hình chính sách hoặc HOLD tùy policy; không chọn tùy tiện. |
| **PENDING_FINALIZATION** | Giao dịch chưa chốt, không thuộc tập PAID hiện hành. | Theo dõi timeliness; đánh giá lại khi trạng thái thay đổi. |
| **NOT_APPLICABLE** | Giao dịch CANCELLED được loại khỏi luật PAID. | Loại khỏi mẫu số, lưu lý do. |

**Hai tình huống không được nhầm:** `SOFT_LIMIT_ALERT` có đủ dữ liệu nhưng cần xét nghiệp vụ; `MISSING_EVIDENCE` chưa đủ dữ liệu để đánh giá. Không coi bản ghi thiếu giá trị là “không vượt ngưỡng” chỉ vì phép so sánh SQL với NULL không trả TRUE.

### 3.1. Thứ tự kiểm tra tránh kết luận giả

Một trình tự hợp lý cho luật giới hạn:

1. Kiểm tra nguồn và snapshot có đáng tin không.
2. Phân loại trạng thái nghiệp vụ `PAID / PENDING / CANCELLED`.
3. Kiểm tra các trường bắt buộc và miền giá trị; không lấy NULL bằng 0.
4. Chọn đúng một policy theo scope + `ordered_at`.
5. Đối soát `total_amount` và `quantity × unit_price` theo contract.
6. Kiểm tra hard quantity/hard amount trước.
7. Kiểm tra soft threshold.
8. Ghi trạng thái và đầy đủ lý do/metric.

Một bản ghi có thể **vi phạm nhiều luật đồng thời**. Trạng thái chính là cách trình bày ưu tiên cho quality gate; các *rule findings* độc lập phải được lưu để không mất bằng chứng. Ví dụ đơn có quantity 13 và amount vượt max phải có **hai findings**, nhưng khi đếm số đơn bị BLOCK vẫn chỉ tính **một order_id**.

## 4. Vì sao một ngưỡng cố định toàn hệ thống dễ sai?

### 4.1. Ngưỡng cần theo loại giao dịch

Ví dụ cùng số tiền 25.000.000 VND:

- Với **tenant A / RETAIL**, vượt hard amount cả hai phiên bản trong bài.
- Với **tenant A / WHOLESALE**, chỉ vượt soft threshold 20 triệu, chưa vượt hard threshold 50 triệu.
- Với **tenant C**, nếu chưa có chính sách, không thể tự lấy hạn mức tenant A rồi kết luận.
- Với giao dịch có `currency=USD`, không thể so với ngưỡng ghi bằng VND khi chưa quy đổi đúng thời điểm và nguồn tỷ giá có thẩm quyền.

**Dùng cùng số tiền và cùng ngưỡng không đồng nghĩa cùng ý nghĩa nghiệp vụ.** Nếu phân khúc hoặc currency vắng mặt, cần trạng thái **UNKNOWN/HOLD**, không tự đoán từ giá trị lớn nhỏ.

### 4.2. Giới hạn phụ thuộc trạng thái

Một đơn `CANCELLED` có `total_amount=0` có thể hợp lệ nếu hợp đồng định nghĩa đó là trạng thái đã hủy. Nhưng `total_amount=0` trong đơn `PAID` có thể là lỗi validity. Một giao dịch `PENDING` chưa hoàn thành có thể chỉ có số tiền tạm tính; đánh giá hard limit theo tổng tiền cuối trước khi chốt sẽ gây cảnh báo giả.

Tuy nhiên, **NOT_APPLICABLE/PENDING không có nghĩa bỏ qua mọi kiểm tra**. Các trạng thái này vẫn có thể cần kiểm tra ID, timestamp, uniqueness hoặc tính kịp thời của việc hoàn tất giao dịch. Chỉ không áp **luật giới hạn của đơn PAID** ở giai đoạn chưa phù hợp.

### 4.3. Ngoại lệ có thẩm quyền khác tự nâng ngưỡng

Đơn bán sỉ đặc biệt có thể được người có thẩm quyền cho phép cao hơn ngưỡng chung. Khi đó phải có:

- `exception_id`/`approval_ref`, chủ thể và lý do.
- `order_id` hoặc phạm vi đơn được hưởng ngoại lệ.
- Ngưỡng cho phép đặc biệt, tiền tệ, đơn vị và giới hạn thời gian.
- Người phê duyệt, thời hạn, dữ liệu đối chiếu và audit.
- Quy tắc ưu tiên giữa chính sách chung và ngoại lệ.
- Cơ chế kiểm tra hết hạn và chống áp ngoại lệ cho đơn khác.

**Không sửa policy chung chỉ để một bản ghi vượt giới hạn trở thành PASS.** Nếu ngoại lệ hợp lệ, trạng thái có thể là `APPROVED_EXCEPTION` riêng; vẫn theo dõi số lượng và tổng giá trị ngoại lệ.

## 5. Ví dụ PostgreSQL: ngưỡng theo tenant, kênh và thời gian

Bài thực hành dùng **PostgreSQL**, chạy các đoạn SQL tuần tự trong **cùng một session** vì tạo bảng tạm/view. Toàn bộ dữ liệu và ngưỡng là **giả định**; không nên dùng làm hạn mức thật.

Kịch bản: pipeline bán hàng tiếp nhận các đơn từ tenant A, B, C. Có hai kênh `RETAIL` (bán lẻ) và `WHOLESALE` (bán sỉ). Chỉ các đơn `PAID` mới thuộc tập đánh giá hạn mức hoàn tất. Dữ liệu tiền là số nguyên theo **đơn vị tiền tệ được ghi trong `currency`**: VND hoặc USD, không tự quy đổi tiền tệ.

### 5.1. Tạo danh mục giới hạn có hiệu lực

~~~sql
CREATE TEMP TABLE business_limit_policies (
    policy_id       text PRIMARY KEY,
    tenant_id       text NOT NULL,
    channel         text NOT NULL,
    country_code    text NOT NULL,
    currency        text NOT NULL,
    valid_from      timestamptz NOT NULL,
    valid_to        timestamptz,
    min_quantity    bigint NOT NULL CHECK (min_quantity > 0),
    max_quantity    bigint NOT NULL,
    soft_max_amount numeric(18, 0) NOT NULL,
    hard_max_amount numeric(18, 0) NOT NULL,
    CHECK (max_quantity >= min_quantity),
    CHECK (soft_max_amount >= 0),
    CHECK (hard_max_amount >= soft_max_amount),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);

INSERT INTO business_limit_policies (
    policy_id, tenant_id, channel, country_code, currency,
    valid_from, valid_to, min_quantity, max_quantity,
    soft_max_amount, hard_max_amount
) VALUES
    ('A-RETAIL-v1', 'A','RETAIL','VN','VND',
     '2026-11-01 00:00+00','2026-12-10 00:00+00',
     1,10,2000000,5000000),
    ('A-RETAIL-v2', 'A','RETAIL','VN','VND',
     '2026-12-10 00:00+00',NULL,
     1,12,2500000,6000000),
    ('A-WHOLESALE-v1','A','WHOLESALE','VN','VND',
     '2026-11-01 00:00+00',NULL,
     1,100,20000000,50000000),
    ('B-RETAIL-v1','B','RETAIL','VN','VND',
     '2026-11-01 00:00+00',NULL,
     1,8,1000000,3000000);
~~~

Bảng có **4 policy**, không có policy cho tenant C hoặc cho đơn currency USD. Hai policy `A-RETAIL-v1` và `A-RETAIL-v2` **tiếp giáp nhau** tại 10/12 00:00 UTC, không chồng lấn vì khoảng hiệu lực nửa mở.

### 5.2. Dữ liệu 22 đơn tổng hợp

~~~sql
CREATE TEMP TABLE sales_orders (
    order_id       text PRIMARY KEY,
    tenant_id      text NOT NULL,
    channel        text NOT NULL,
    country_code   text NOT NULL,
    currency       text NOT NULL,
    order_status   text NOT NULL
                   CHECK (order_status IN ('PAID','PENDING','CANCELLED')),
    quantity       bigint,
    unit_price     numeric(18, 0),
    total_amount   numeric(18, 0),
    ordered_at     timestamptz NOT NULL,
    ingested_at    timestamptz NOT NULL
);

INSERT INTO sales_orders (
    order_id, tenant_id, channel, country_code, currency,
    order_status, quantity, unit_price, total_amount,
    ordered_at, ingested_at
) VALUES
    ('O001','A','RETAIL','VN','VND','PAID',
     2,100000,200000,
     '2026-12-09 09:00+00','2026-12-09 09:02+00'),
    ('O002','A','RETAIL','VN','VND','PAID',
     5,500000,2500000,
     '2026-12-09 10:00+00','2026-12-09 10:02+00'),
    ('O003','A','RETAIL','VN','VND','PAID',
     10,500000,5000000,
     '2026-12-09 11:00+00','2026-12-09 11:02+00'),
    ('O004','A','RETAIL','VN','VND','PAID',
     11,100000,1100000,
     '2026-12-09 12:00+00','2026-12-09 12:02+00'),
    ('O005','A','RETAIL','VN','VND','PAID',
     2,3000000,6000000,
     '2026-12-09 13:00+00','2026-12-09 13:02+00'),
    ('O006','A','RETAIL','VN','VND','PAID',
     2,150000,310000,
     '2026-12-09 14:00+00','2026-12-09 14:02+00'),
    ('O007','A','RETAIL','VN','VND','PAID',
     NULL,200000,200000,
     '2026-12-09 15:00+00','2026-12-09 15:02+00'),
    ('O008','A','RETAIL','VN','VND','PAID',
     11,200000,2200000,
     '2026-12-10 01:00+00','2026-12-10 01:02+00'),
    ('O009','A','RETAIL','VN','VND','PAID',
     12,250000,3000000,
     '2026-12-10 02:00+00','2026-12-10 02:02+00'),
    ('O010','A','RETAIL','VN','VND','PAID',
     13,100000,1300000,
     '2026-12-10 03:00+00','2026-12-10 03:02+00'),
    ('O011','A','WHOLESALE','VN','VND','PAID',
     60,200000,12000000,
     '2026-12-09 09:00+00','2026-12-09 09:03+00'),
    ('O012','A','WHOLESALE','VN','VND','PAID',
     50,500000,25000000,
     '2026-12-09 10:00+00','2026-12-09 10:03+00'),
    ('O013','A','WHOLESALE','VN','VND','PAID',
     101,100000,10100000,
     '2026-12-09 11:00+00','2026-12-09 11:03+00'),
    ('O014','B','RETAIL','VN','VND','PAID',
     5,200000,1000000,
     '2026-12-09 09:00+00','2026-12-09 09:04+00'),
    ('O015','B','RETAIL','VN','VND','PAID',
     6,250000,1500000,
     '2026-12-09 10:00+00','2026-12-09 10:04+00'),
    ('O016','C','RETAIL','VN','VND','PAID',
     2,150000,300000,
     '2026-12-09 11:00+00','2026-12-09 11:05+00'),
    ('O017','A','RETAIL','VN','VND','CANCELLED',
     3,50000,150000,
     '2026-12-09 16:00+00','2026-12-09 16:02+00'),
    ('O018','A','RETAIL','VN','VND','PENDING',
     3,50000,150000,
     '2026-12-09 17:00+00','2026-12-09 17:02+00'),
    ('O019','A','RETAIL','VN','VND','PAID',
     0,100000,0,
     '2026-12-09 18:00+00','2026-12-09 18:02+00'),
    ('O020','A','RETAIL','VN','VND','PAID',
     1,-100000,-100000,
     '2026-12-09 19:00+00','2026-12-09 19:02+00'),
    ('O021','A','RETAIL','VN','USD','PAID',
     4,100000,400000,
     '2026-12-09 20:00+00','2026-12-09 20:02+00'),
    ('O022','A','RETAIL','VN','VND','PAID',
     4,100000,400000,
     '2026-12-09 21:00+00','2026-12-11 09:00+00');
~~~

Các tình huống đã cố ý đưa vào:

- **O002, O003:** vượt soft amount nhưng không vượt hard max của A/RETAIL v1.
- **O004:** vượt giới hạn số lượng v1; **O005:** vượt giới hạn hard amount v1.
- **O006:** `2 × 150.000 = 300.000`, nhưng báo tổng **310.000**.
- **O007:** thiếu quantity; không coi `NULL` là 0 hay tự cho PASS.
- **O008:** quantity 11 sẽ vượt **v1** nhưng **hợp lệ theo v2** đang có hiệu lực.
- **O009:** vượt soft amount v2; **O010:** vượt max quantity v2.
- **O011–O013:** kênh bán sỉ có ngưỡng riêng; O013 vượt số lượng tối đa 100.
- **O014:** bằng đúng soft amount của tenant B, **không** bị soft alert; **O015** vượt.
- **O016, O021:** thiếu policy phù hợp tenant/tiền tệ.
- **O017/O018:** CANCELLED và PENDING không thuộc luật PAID ở thời điểm đang xét.
- **O019/O020:** số lượng bằng 0 và giá trị âm vi phạm miền giá trị.
- **O022:** sự kiện ngày 09/12 đến pipeline ngày 11/12; vẫn phải chọn **policy v1**.

Trong dữ liệu thật, doanh thu có thể có chiết khấu, thuế, phí và làm tròn. Bài này **giả định** `total_amount=quantity×unit_price`, không có chiết khấu/thuế/phí; nếu có, hãy dùng **công thức nghiệp vụ đã phê duyệt** thay vì quy tắc đơn giản này.

### 5.3. Chọn một mốc đánh giá cố định

Để kết quả có thể tái lập, bài đánh giá tại `2026-12-12 00:00 UTC`, thời điểm **cả 22 bản ghi đã được ingest**. Không dùng `NOW()` vì chạy lại hôm sau có thể lấy thêm dữ liệu, khiến mẫu số khác.

~~~sql
SELECT
    COUNT(*) AS visible_orders,
    COUNT(*) FILTER (WHERE order_status = 'PAID') AS paid_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'CANCELLED'
    ) AS cancelled_orders,
    COUNT(*) FILTER (
        WHERE order_status = 'PENDING'
    ) AS pending_orders
FROM sales_orders
WHERE ingested_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
  AND ordered_at <= TIMESTAMPTZ '2026-12-12 00:00+00';
~~~

Kết quả: **22 đơn**, gồm **20 PAID**, **1 CANCELLED**, **1 PENDING**. **20 PAID** là mẫu số chính của luật hạn mức hoàn tất; không lấy 22 rồi gọi hai giao dịch ngoài phạm vi là lỗi.

### 5.4. Kiểm tra tính hợp lệ của bảng chính sách

Trước khi JOIN dữ liệu, cần xác nhận mỗi tổ hợp `(tenant, channel, country, currency, event time)` có **không quá một policy**. Tìm các cặp policy chồng khoảng hiệu lực:

~~~sql
SELECT
    a.policy_id AS first_policy,
    b.policy_id AS second_policy,
    a.tenant_id, a.channel, a.country_code, a.currency
FROM business_limit_policies a
JOIN business_limit_policies b
  ON a.policy_id < b.policy_id
 AND a.tenant_id = b.tenant_id
 AND a.channel = b.channel
 AND a.country_code = b.country_code
 AND a.currency = b.currency
 AND a.valid_from <
        COALESCE(b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from <
        COALESCE(a.valid_to, 'infinity'::timestamptz);
~~~

Với fixture, truy vấn **trả 0 dòng**. Nếu có overlap, đó là vấn đề **chất lượng reference/policy**, không được chọn một policy bằng `ORDER BY updated_at DESC LIMIT 1` mà không có quy tắc precedence được phê duyệt.

Cần kiểm tra thêm **khoảng trống** giữa các policy nếu contract yêu cầu liên tục. Một khoảng không có policy có thể hợp lệ khi doanh nghiệp **ngừng giao dịch**, nhưng nếu phát sinh giao dịch PAID trong khoảng đó thì phải trả `NO_ACTIVE_POLICY` và điều tra.

### 5.5. Đối chiếu as-of theo business time, không nhân dòng

~~~sql
CREATE TEMP VIEW order_limit_evaluations AS
WITH visible_orders AS (
    SELECT o.*
    FROM sales_orders o
    WHERE o.ingested_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
      AND o.ordered_at <= TIMESTAMPTZ '2026-12-12 00:00+00'
),
matched AS (
    SELECT
        o.*,
        p.active_policies,
        p.policy_id,
        p.min_quantity,
        p.max_quantity,
        p.soft_max_amount,
        p.hard_max_amount
    FROM visible_orders o
    CROSS JOIN LATERAL (
        SELECT
            COUNT(*)::int AS active_policies,
            MIN(b.policy_id) AS policy_id,
            MIN(b.min_quantity) AS min_quantity,
            MIN(b.max_quantity) AS max_quantity,
            MIN(b.soft_max_amount) AS soft_max_amount,
            MIN(b.hard_max_amount) AS hard_max_amount
        FROM business_limit_policies b
        WHERE b.tenant_id = o.tenant_id
          AND b.channel = o.channel
          AND b.country_code = o.country_code
          AND b.currency = o.currency
          AND o.ordered_at >= b.valid_from
          AND (b.valid_to IS NULL OR o.ordered_at < b.valid_to)
    ) p
)
SELECT
    m.*,
    CASE
        WHEN m.order_status = 'CANCELLED'
            THEN 'NOT_APPLICABLE'
        WHEN m.order_status = 'PENDING'
            THEN 'PENDING_FINALIZATION'
        WHEN m.quantity IS NULL
          OR m.unit_price IS NULL
          OR m.total_amount IS NULL
            THEN 'MISSING_EVIDENCE'
        WHEN m.quantity <= 0
          OR m.unit_price <= 0
          OR m.total_amount <= 0
            THEN 'INVALID_DOMAIN'
        WHEN m.active_policies = 0
            THEN 'NO_ACTIVE_POLICY'
        WHEN m.active_policies > 1
            THEN 'AMBIGUOUS_POLICY'
        WHEN m.total_amount <> m.quantity * m.unit_price
            THEN 'TOTAL_MISMATCH'
        WHEN m.quantity < m.min_quantity
          OR m.quantity > m.max_quantity
          OR m.total_amount > m.hard_max_amount
            THEN 'HARD_LIMIT_BREACH'
        WHEN m.total_amount > m.soft_max_amount
            THEN 'SOFT_LIMIT_ALERT'
        ELSE 'WITHIN_LIMIT'
    END AS rule_status
FROM matched m;
~~~

Phép `CROSS JOIN LATERAL` ở đây luôn cho **một dòng tổng hợp** cho mỗi order vì truy vấn con dùng `COUNT(*)`, `MIN(...)` mà không có `GROUP BY`. Do đó tránh được tình trạng một đơn bị nhân dòng khi policy trùng. **`MIN(policy_id)` và `MIN(threshold)` chỉ dùng để lưu giá trị đại diện khi `active_policies=1`; nếu >1, kết quả phải là `AMBIGUOUS_POLICY`, không được dùng giá trị MIN để áp ngưỡng.**

**Đừng thay thứ tự `CASE` tùy tiện.** `MISSING_EVIDENCE` khác `NO_ACTIVE_POLICY`; `TOTAL_MISMATCH` không thể được “hợp thức hóa” bằng cách coi tổng tiền lỗi là nhỏ hơn hard max.

### 5.6. Xem trạng thái từng đơn

~~~sql
SELECT
    order_id,
    tenant_id, channel, currency, order_status,
    quantity, total_amount,
    active_policies, policy_id,
    max_quantity, soft_max_amount, hard_max_amount,
    rule_status
FROM order_limit_evaluations
ORDER BY order_id;
~~~

Kết quả kỳ vọng:

| Đơn | Trạng thái | Giải thích ngắn |
| --- | --- | --- |
| O001 | WITHIN_LIMIT | A/RETAIL v1, các giá trị trong ngưỡng. |
| O002 | SOFT_LIMIT_ALERT | 2,5 triệu > soft 2 triệu. |
| O003 | SOFT_LIMIT_ALERT | 5 triệu bằng hard, vẫn không vượt hard. |
| O004 | HARD_LIMIT_BREACH | Quantity 11 > max 10 của v1. |
| O005 | HARD_LIMIT_BREACH | 6 triệu > hard 5 triệu của v1. |
| O006 | TOTAL_MISMATCH | Tổng 310.000 khác 2 × 150.000. |
| O007 | MISSING_EVIDENCE | Quantity NULL, chưa thể đánh giá. |
| O008 | WITHIN_LIMIT | Quantity 11 <= max 12 của v2. |
| O009 | SOFT_LIMIT_ALERT | 3 triệu > soft 2,5 triệu của v2. |
| O010 | HARD_LIMIT_BREACH | Quantity 13 > max 12 của v2. |
| O011 | WITHIN_LIMIT | WHOLESALE 12 triệu <= soft 20 triệu. |
| O012 | SOFT_LIMIT_ALERT | WHOLESALE 25 triệu > soft 20 triệu. |
| O013 | HARD_LIMIT_BREACH | WHOLESALE quantity 101 > max 100. |
| O014 | WITHIN_LIMIT | Tenant B 1 triệu bằng soft, không vượt. |
| O015 | SOFT_LIMIT_ALERT | Tenant B 1,5 triệu > soft 1 triệu. |
| O016 | NO_ACTIVE_POLICY | Tenant C chưa có giới hạn. |
| O017 | NOT_APPLICABLE | CANCELLED, ngoài luật PAID. |
| O018 | PENDING_FINALIZATION | PENDING, chưa chốt đơn. |
| O019 | INVALID_DOMAIN | Quantity 0 và tổng tiền 0 ở PAID. |
| O020 | INVALID_DOMAIN | Đơn giá/tổng tiền âm ở PAID. |
| O021 | NO_ACTIVE_POLICY | Đơn USD không có policy USD. |
| O022 | WITHIN_LIMIT | Đến muộn nhưng ordered_at 09/12 dùng v1. |

**Không diễn giải `WITHIN_LIMIT` thành “đơn hàng chính xác tuyệt đối”.** Nó chỉ nói đơn đủ điều kiện và không vi phạm **những giới hạn cụ thể** của ví dụ. Một đơn vẫn có thể tham chiếu khách hàng không tồn tại, bị lặp event hoặc là giao dịch giả mạo.

### 5.7. Profiling nhóm tình trạng và tỷ lệ

~~~sql
SELECT
    rule_status,
    COUNT(*) AS orders
FROM order_limit_evaluations
GROUP BY rule_status
ORDER BY rule_status;

WITH counts AS (
    SELECT
        COUNT(*) AS visible_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'PAID'
        ) AS eligible_paid_orders,
        COUNT(*) FILTER (
            WHERE order_status = 'PAID' AND active_policies = 1
        ) AS paid_with_unique_policy,
        COUNT(*) FILTER (
            WHERE rule_status = 'WITHIN_LIMIT'
        ) AS within_limit,
        COUNT(*) FILTER (
            WHERE rule_status = 'SOFT_LIMIT_ALERT'
        ) AS soft_alerts,
        COUNT(*) FILTER (
            WHERE rule_status = 'HARD_LIMIT_BREACH'
        ) AS hard_limit_breaches,
        COUNT(*) FILTER (
            WHERE rule_status IN ('INVALID_DOMAIN','TOTAL_MISMATCH')
        ) AS known_data_errors,
        COUNT(*) FILTER (
            WHERE rule_status IN (
                'MISSING_EVIDENCE','NO_ACTIVE_POLICY','AMBIGUOUS_POLICY'
            )
        ) AS unresolved_or_unknown,
        COUNT(*) FILTER (
            WHERE rule_status IN ('NOT_APPLICABLE','PENDING_FINALIZATION')
        ) AS out_of_current_limit_scope
    FROM order_limit_evaluations
)
SELECT
    *,
    within_limit + soft_alerts + hard_limit_breaches
        AS limit_evaluable_orders,
    ROUND(
        100.0 * paid_with_unique_policy
              / NULLIF(eligible_paid_orders,0), 2
    ) AS unique_policy_coverage_pct,
    ROUND(
        100.0 * (soft_alerts + hard_limit_breaches)
              / NULLIF(
                  within_limit + soft_alerts + hard_limit_breaches, 0
              ), 2
    ) AS limit_alert_pct_on_evaluable,
    ROUND(
        100.0 * hard_limit_breaches
              / NULLIF(
                  within_limit + soft_alerts + hard_limit_breaches, 0
              ), 2
    ) AS hard_breach_pct_on_evaluable
FROM counts;
~~~

Kết quả:

| Metric | Giá trị | Diễn giải |
| --- | ---: | --- |
| `visible_orders` | **22** | Tất cả các lần ghi nhận hiện có trong fixture. |
| `eligible_paid_orders` | **20** | Mẫu số nghiệp vụ của luật PAID. |
| `paid_with_unique_policy` | **18** | 20 PAID trừ 2 đơn không có policy. |
| `WITHIN_LIMIT` | **5** | Có bằng chứng đạt giới hạn. |
| `SOFT_LIMIT_ALERT` | **5** | Có thể hợp lệ, cần xem xét. |
| `HARD_LIMIT_BREACH` | **4** | Vượt quantity/hard amount. |
| `known_data_errors` | **3** | 2 INVALID_DOMAIN + 1 TOTAL_MISMATCH. |
| `unresolved_or_unknown` | **3** | 1 thiếu bằng chứng + 2 không có policy. |
| `out_of_current_limit_scope` | **2** | 1 CANCELLED + 1 PENDING. |
| `limit_evaluable_orders` | **14** | 5 within + 5 soft + 4 hard. |
| `unique_policy_coverage_pct` | **18/20 = 90%** | Có một policy hiệu lực, **chưa** bảo đảm đủ dữ liệu. |
| `limit_alert_pct_on_evaluable` | **9/14 ≈ 64,29%** | 5 soft + 4 hard trong tập đánh giá được. |
| `hard_breach_pct_on_evaluable` | **4/14 ≈ 28,57%** | Tỷ lệ vượt hard trong tập đánh giá được. |

**Tại sao không gọi 9/20 là tỷ lệ bất thường theo cùng ý nghĩa 9/14?** Mẫu số 20 chứa 6 đơn chưa đánh giá được giới hạn (3 lỗi dữ liệu, 3 thiếu chính sách/bằng chứng). `9/20 = 45%` là tỷ trọng **đã phát hiện vượt ngưỡng** trên tất cả PAID, nhưng **không phải** tỷ lệ vi phạm giới hạn trên những đơn **đủ điều kiện đối chiếu**.

Hai tỷ lệ trả lời **hai câu hỏi khác nhau**; ghi rõ tên và mẫu số. Nếu mẫu số bằng 0, dùng `NULLIF` và biểu diễn **N/A** hoặc **NO_DATA**, không tự coi 100%.

### 5.8. Đo nhiều rule findings nhưng đếm order duy nhất

Trong một hệ thống chất lượng thực, một đơn có thể vi phạm đồng thời quantity và amount. Vì vậy nên lưu thêm bảng findings độc lập:

~~~sql
CREATE TEMP VIEW business_limit_findings AS
SELECT
    order_id, 'INVALID_QUANTITY'::text AS rule_code
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND quantity IS NOT NULL
  AND quantity <= 0

UNION ALL

SELECT
    order_id, 'INVALID_PRICE_OR_AMOUNT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND unit_price IS NOT NULL
  AND total_amount IS NOT NULL
  AND (unit_price <= 0 OR total_amount <= 0)

UNION ALL

SELECT
    order_id, 'TOTAL_MISMATCH'
FROM order_limit_evaluations
WHERE rule_status = 'TOTAL_MISMATCH'

UNION ALL

SELECT
    order_id, 'QUANTITY_HARD_LIMIT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND active_policies = 1
  AND quantity IS NOT NULL
  AND quantity > max_quantity

UNION ALL

SELECT
    order_id, 'AMOUNT_HARD_LIMIT'
FROM order_limit_evaluations
WHERE order_status = 'PAID'
  AND active_policies = 1
  AND total_amount IS NOT NULL
  AND total_amount > hard_max_amount;
~~~

~~~sql
SELECT rule_code, COUNT(*) AS finding_occurrences
FROM business_limit_findings
GROUP BY rule_code
ORDER BY rule_code;

SELECT
    COUNT(*) AS finding_occurrences,
    COUNT(DISTINCT order_id) AS affected_orders
FROM business_limit_findings;
~~~

Trong **fixture hiện tại**, có **3** lượt `QUANTITY_HARD_LIMIT` (O004, O010, O013), **1** lượt `AMOUNT_HARD_LIMIT` (O005), **1** lượt `TOTAL_MISMATCH` (O006), **1** lượt `INVALID_QUANTITY` (O019) và **1** lượt `INVALID_PRICE_OR_AMOUNT` (O020): **7 findings trên 7 orders**. Nhưng nếu một order vừa vượt quantity vừa vượt amount, `finding_occurrences` có thể **lớn hơn** `affected_orders`. Không cộng các lượt findings rồi gọi là số dòng lỗi.

Bảng findings là **bằng chứng chi tiết**, còn `rule_status` là **trạng thái chính** để điều khiển gate. Nếu có rule mới, có thể thêm findings mà không làm mất kết quả phân loại cũ đã lưu theo version.

## 6. Các vấn đề quan trọng khi diễn giải giới hạn

### 6.1. Giới hạn theo tiền tệ: không quy đổi bừa

Ví dụ hard max của A/RETAIL được khai báo bằng **VND**. Một đơn mang `currency=USD` không thể đối chiếu trực tiếp với con số 5.000.000 VND. Để hỗ trợ nhiều tiền tệ:

1. Có policy riêng cho từng currency; **hoặc**
2. Quy đổi qua bảng tỷ giá có **nguồn, loại tỷ giá, ngày hiệu lực và version** được hợp đồng phê duyệt.
3. Xác định rõ quy tắc làm tròn tiền theo currency và phương pháp tính tổng.
4. Nếu thiếu tỷ giá/currency, trả **UNKNOWN/HOLD**, không tự đặt bằng 0.
5. Không so tiền đã quy đổi của giao dịch cũ với tỷ giá hiện tại nếu contract cần tỷ giá tại `ordered_at`.

Vì thế, O021 là **NO_ACTIVE_POLICY** chứ không bị kết luận “vượt 5 triệu VND” hoặc được ngầm hiểu là 400.000 VND.

### 6.2. Sự kiện đến muộn và policy as-of

O022 có:

~~~text
ordered_at  = 2026-12-09T21:00:00Z
ingested_at = 2026-12-11T09:00:00Z
quantity    = 4
total       = 400000 VND
~~~

Tại thời điểm phát sinh, `A-RETAIL-v1` đang có hiệu lực, dù đến khi ingest thì `v2` đã bắt đầu. Hệ thống phải đánh giá **theo event/business time** đúng contract.

Nếu muốn hỏi “đến 10/12 lúc 12:00 UTC pipeline đã biết bao nhiêu đơn?”, hãy lọc **`ingested_at <= as_of`**. Khi đó O022 **chưa có mặt** và không được tính vào mẫu số thời điểm ấy; đánh giá hiện tại dùng 12/12 để O022 đã xuất hiện. Hai quy tắc thời gian cần đi cùng nhau:

- **Effective time** chọn policy.
- **Ingestion/processing time** xác định một snapshot lịch sử biết được gì.

Không sửa lại đánh giá lịch sử trước khi O022 đến; tạo **run/snapshot mới** để giữ dấu vết late arrival và chênh lệch completeness.

### 6.3. Chính sách chồng lấn hoặc thiếu mốc hiệu lực

Nếu hai policy cùng áp dụng cho A/RETAIL/VN/VND tại một thời điểm, việc JOIN trực tiếp có thể **nhân một đơn thành hai** và làm metric sai. Truy vấn dùng `COUNT(*)` để phát hiện `AMBIGUOUS_POLICY` trước khi áp số.

Trong production có thể đặt constraint không chồng khoảng, ví dụ dùng `tstzrange` kết hợp GiST exclusion với các cột scope (có thể cần `btree_gist`). Nếu chưa hỗ trợ, phải có kiểm tra tại lúc publish policy và transaction đồng thời.

Không đặt `valid_to` đóng ở cả hai đầu: cùng thời điểm chuyển đổi có thể bị hai policy cùng tính hiệu lực. **Khoảng nửa mở** giúp chính sách cũ kết thúc và mới bắt đầu chính xác.

### 6.4. Policy thiếu không phải giá trị bình thường

Bản ghi O016 của tenant C có số lượng/tiền dương, phép nhân khớp. Tuy nhiên nó **không có policy** được duyệt. Nếu mã đánh giá viết `COALESCE(hard_max_amount, 999999999)`, hệ thống sẽ biến **thiếu kiểm soát** thành PASS giả.

Thay vào đó, báo `NO_ACTIVE_POLICY`, lưu scope đã tra cứu và chuyển owner bổ sung reference. Nếu doanh nghiệp **chủ đích không áp giới hạn** cho tenant C, phải có **policy explicit no-limit** kèm điều kiện, owner và version; không suy từ sự vắng mặt của dòng policy.

### 6.5. Hard breach có thể do chính sách sai

Một giao dịch bị `HARD_LIMIT_BREACH` không đủ để khẳng định nhân viên cố ý sai hoặc giao dịch gian lận. Có thể:

- Chính sách đã đổi nhưng catalog cập nhật trễ.
- Channel bị gán sai, ví dụ WHOLESALE thành RETAIL.
- `currency` hoặc đơn vị tiền bị nhầm.
- Quantity gộp theo package thay vì item.
- Tổng tiền gồm phí/thuế nhưng rule giả định chưa bao gồm.
- Đơn có ngoại lệ được phê duyệt nhưng chưa được nạp.
- Sự kiện duplicate khiến số lượng/tổng bị cộng hai lần.

**Kết luận chất lượng:** đã có vi phạm theo **quy tắc được cung cấp**; nguyên nhân gốc cần điều tra theo bằng chứng, không suy đoán trách nhiệm.

## 7. Java 17+: bộ đánh giá theo chính sách hiệu lực

Ví dụ Java 17+ dưới đây dùng `BigDecimal` để tránh sai số số thực nhị phân khi so tiền. Nó xử lý **một order**, tách trạng thái nghiệp vụ khỏi các loại thiếu bằng chứng, và chọn **đúng một policy** có hiệu lực theo `orderedAt`.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class BusinessLimitAnomalyGate {
    enum OrderStatus { PAID, PENDING, CANCELLED }

    enum Finding {
        WITHIN_LIMIT,
        SOFT_LIMIT_ALERT,
        HARD_LIMIT_BREACH,
        INVALID_DOMAIN,
        TOTAL_MISMATCH,
        MISSING_EVIDENCE,
        NO_ACTIVE_POLICY,
        AMBIGUOUS_POLICY,
        PENDING_FINALIZATION,
        NOT_APPLICABLE,
        INVALID_CONTEXT,
        NOT_VISIBLE_AS_OF
    }

    enum Gate { PASS, WARN, HOLD, BLOCK }

    record LimitPolicy(
        String id,
        String tenant,
        String channel,
        String country,
        String currency,
        Instant validFrom,
        Instant validTo,
        long minQuantity,
        long maxQuantity,
        BigDecimal softMaxAmount,
        BigDecimal hardMaxAmount
    ) {}

    record Order(
        String id,
        String tenant,
        String channel,
        String country,
        String currency,
        OrderStatus status,
        Long quantity,
        BigDecimal unitPrice,
        BigDecimal totalAmount,
        Instant orderedAt,
        Instant ingestedAt
    ) {}

    record Evaluation(
        Finding finding,
        Gate gate,
        String policyId,
        String reason
    ) {}

    static Evaluation result(
        Finding finding, Gate gate, String policyId, String reason
    ) {
        return new Evaluation(finding, gate, policyId, reason);
    }

    static boolean inRange(Instant t, Instant from, Instant to) {
        return from != null && !t.isBefore(from)
            && (to == null || t.isBefore(to));
    }

    static Evaluation evaluate(
        Order o, List<LimitPolicy> catalog, Instant asOf
    ) {
        if (o == null || catalog == null || asOf == null
                || o.id() == null || o.id().isBlank()
                || o.tenant() == null || o.channel() == null
                || o.country() == null || o.currency() == null
                || o.status() == null || o.orderedAt() == null
                || o.ingestedAt() == null) {
            return result(
                Finding.INVALID_CONTEXT, Gate.HOLD, null,
                "MISSING_CONTEXT_OR_TIME"
            );
        }

        if (o.orderedAt().isAfter(asOf())
                || o.ingestedAt().isAfter(asOf())) {
            return result(
                Finding.NOT_VISIBLE_AS_OF, Gate.HOLD, null,
                "EVENT_NOT_YET_OBSERVABLE_AT_ASOF"
            );
        }
        if (o.status() == OrderStatus.CANCELLED) {
            return result(
                Finding.NOT_APPLICABLE, Gate.PASS, null,
                "PAID_LIMIT_RULE_EXCLUDED"
            );
        }
        if (o.status() == OrderStatus.PENDING) {
            return result(
                Finding.PENDING_FINALIZATION, Gate.HOLD, null,
                "WAIT_FOR_FINAL_STATE"
            );
        }
        if (o.quantity() == null || o.unitPrice() == null
                || o.totalAmount() == null) {
            return result(
                Finding.MISSING_EVIDENCE, Gate.HOLD, null,
                "REQUIRED_AMOUNT_OR_QUANTITY_MISSING"
            );
        }
        if (o.quantity() <= 0
                || o.unitPrice().signum() <= 0
                || o.totalAmount().signum() <= 0) {
            return result(
                Finding.INVALID_DOMAIN, Gate.BLOCK, null,
                "PAID_ORDER_NONPOSITIVE_VALUE"
            );
        }

        List<LimitPolicy> active = new ArrayList<>();
        for (LimitPolicy p : catalog) {
            if (p == null || p.validFrom() == null
                    || p.softMaxAmount() == null
                    || p.hardMaxAmount() == null) {
                return result(
                    Finding.INVALID_CONTEXT, Gate.HOLD, null,
                    "POLICY_CATALOG_INVALID"
                );
            }
            if (Objects.equals(o.tenant(), p.tenant())
                    && Objects.equals(o.channel(), p.channel())
                    && Objects.equals(o.country(), p.country())
                    && Objects.equals(o.currency(), p.currency())
                    && inRange(o.orderedAt(), p.validFrom(), p.validTo())) {
                active.add(p);
            }
        }

        if (active.isEmpty()) {
            return result(
                Finding.NO_ACTIVE_POLICY, Gate.HOLD, null,
                "NO_POLICY_FOR_SCOPE_AND_BUSINESS_TIME"
            );
        }
        if (active.size() > 1) {
            return result(
                Finding.AMBIGUOUS_POLICY, Gate.BLOCK, null,
                "OVERLAPPING_POLICIES"
            );
        }

        LimitPolicy p = active.get(0);
        // Bài giả định total = quantity * unitPrice, chưa có thuế/phí.
        BigDecimal computed = o.unitPrice().multiply(
            BigDecimal.valueOf(o.quantity())
        );
        if (o.totalAmount().compareTo(computed) != 0) {
            return result(
                Finding.TOTAL_MISMATCH, Gate.BLOCK, p.id(),
                "AMOUNT_NOT_EQUAL_QUANTITY_TIMES_PRICE"
            );
        }
        if (o.quantity() < p.minQuantity()
                || o.quantity() > p.maxQuantity()
                || o.totalAmount().compareTo(p.hardMaxAmount()) > 0) {
            return result(
                Finding.HARD_LIMIT_BREACH, Gate.BLOCK, p.id(),
                "BUSINESS_HARD_BOUND_EXCEEDED"
            );
        }
        if (o.totalAmount().compareTo(p.softMaxAmount()) > 0) {
            return result(
                Finding.SOFT_LIMIT_ALERT, Gate.WARN, p.id(),
                "SOFT_THRESHOLD_EXCEEDED"
            );
        }
        return result(
            Finding.WITHIN_LIMIT, Gate.PASS, p.id(),
            "PASSED_CURRENT_BUSINESS_LIMITS"
        );
    }

    public static void main(String[] args) {
        List<LimitPolicy> policies = List.of(
            new LimitPolicy(
                "A-RETAIL-v1","A","RETAIL","VN","VND",
                Instant.parse("2026-11-01T00:00:00Z"),
                Instant.parse("2026-12-10T00:00:00Z"),
                1,10,
                new BigDecimal("2000000"),
                new BigDecimal("5000000")
            ),
            new LimitPolicy(
                "A-RETAIL-v2","A","RETAIL","VN","VND",
                Instant.parse("2026-12-10T00:00:00Z"),
                null,1,12,
                new BigDecimal("2500000"),
                new BigDecimal("6000000")
            )
        );

        Instant asOf = Instant.parse("2026-12-12T00:00:00Z");
        Order oldLimitBreach = new Order(
            "O004","A","RETAIL","VN","VND",OrderStatus.PAID,
            11L,new BigDecimal("100000"),new BigDecimal("1100000"),
            Instant.parse("2026-12-09T12:00:00Z"),
            Instant.parse("2026-12-09T12:02:00Z")
        );
        Order newLimitValid = new Order(
            "O008","A","RETAIL","VN","VND",OrderStatus.PAID,
            11L,new BigDecimal("200000"),new BigDecimal("2200000"),
            Instant.parse("2026-12-10T01:00:00Z"),
            Instant.parse("2026-12-10T01:02:00Z")
        );
        Order badTotal = new Order(
            "O006","A","RETAIL","VN","VND",OrderStatus.PAID,
            2L,new BigDecimal("150000"),new BigDecimal("310000"),
            Instant.parse("2026-12-09T14:00:00Z"),
            Instant.parse("2026-12-09T14:02:00Z")
        );

        System.out.println(evaluate(oldLimitBreach, policies, asOf));
        // HARD_LIMIT_BREACH / BLOCK / A-RETAIL-v1
        System.out.println(evaluate(newLimitValid, policies, asOf));
        // WITHIN_LIMIT / PASS / A-RETAIL-v2
        System.out.println(evaluate(badTotal, policies, asOf));
        // TOTAL_MISMATCH / BLOCK / A-RETAIL-v1
    }
}
~~~

### 7.1. Vì sao Java không dùng kiểu `double` cho tiền?

`double` dùng biểu diễn nhị phân có thể làm phát sinh sai số ở phép tính số thập phân. Với tiền và threshold, `BigDecimal` cho phép so `compareTo` với số thập phân đã được biểu diễn rõ. Trong hệ thống thật còn cần:

- Rounding mode theo currency và quy tắc thuế/chiết khấu.
- Số chữ số thập phân hợp lệ của từng đơn vị tiền.
- Phân biệt giá trị gốc và giá trị đã chuẩn hóa.
- Đồng bộ công thức SQL/Java trên cùng bộ fixture.
- Phiên bản policy và snapshot catalogue.
- Kiểm tra bằng chứng đầy đủ trước khi cho batch PASS.

Trong ví dụ chỉ dùng VND khi tra hai policy Java; đơn USD không thể mượn giới hạn VND để xét. Java trả `NO_ACTIVE_POLICY` khi catalogue không có ngưỡng theo scope, không áp ngưỡng mặc định vô hạn.

### 7.2. Trường hợp Java còn phải xử lý trong sản xuất

Đoạn mã là **mô hình minh họa**. Với hệ thống thật cần bổ sung:

1. Tính duy nhất, hiệu lực và quyền phê duyệt của bản chính sách.
2. Ràng buộc policy version và rule set đã nạp đầy đủ; không tin một danh sách cache thiếu phân vùng.
3. Quy tắc đồng hồ lệch, timezone và timestamp tương lai.
4. Các trường optional/nullable theo trạng thái nghiệp vụ.
5. Kiểm tra discount, tax, shipping fee, refund và unit conversions.
6. Nhiều rule findings trên cùng một bản ghi.
7. Kiểm tra duplicate event/replay idempotent và manifest coverage.
8. Đo trạng thái từ góc nhìn consumer, không chỉ gọi hàm thành công.
9. Mức chi phí cảnh báo giả, escalation và exception workflow.
10. Test ở ranh giới **bằng ngưỡng**, ngay trước/sau thời gian hiệu lực và khi thiếu policy.

## 8. Thiết kế quality gate ở mức record và batch

### 8.1. Quyết định trên từng bản ghi

| Trạng thái | Gate minh họa | Việc cần làm |
| --- | --- | --- |
| `WITHIN_LIMIT` | PASS | Có thể đi tiếp các rule còn lại. |
| `SOFT_LIMIT_ALERT` | WARN hoặc REVIEW | Không tự xóa; kiểm tra chứng từ/nhóm nghiệp vụ. |
| `HARD_LIMIT_BREACH` | BLOCK | Cách ly/chặn công bố trong phạm vi cần thiết. |
| `INVALID_DOMAIN` | BLOCK | Điều tra producer/schema, không sửa mù thành số dương. |
| `TOTAL_MISMATCH` | BLOCK | Đối soát các thành phần tiền, thuế/chiết khấu và version. |
| `MISSING_EVIDENCE` | HOLD, quá SLA xử lý BLOCK | Thu thập hoặc sửa dữ liệu thiếu. |
| `NO_ACTIVE_POLICY` | HOLD | Bổ sung reference contract có thẩm quyền. |
| `AMBIGUOUS_POLICY` | BLOCK cấu hình | Không chọn một limit tùy tiện. |
| `PENDING_FINALIZATION` | Theo dõi timeliness | Chưa đưa vào tỷ lệ đánh giá đơn PAID. |
| `NOT_APPLICABLE` | N/A cho rule này | Không tính là PASS giả của tập PAID. |

**Một record có thể PASS luật giới hạn nhưng BLOCK ở luật khác** (FK tham chiếu sai, tổng thu lệch ledger, duplicate order). Quyết định tổng phải lấy kết quả của **toàn bộ bộ luật bắt buộc**, không chỉ một phân loại ở bài này.

### 8.2. Batch gate: có hard failure thì không được “trung bình hóa”

Với 22 dòng fixture:

- **5 WITHIN_LIMIT**
- **5 SOFT_LIMIT_ALERT**
- **4 HARD_LIMIT_BREACH**
- **1 TOTAL_MISMATCH**
- **2 INVALID_DOMAIN**
- **1 MISSING_EVIDENCE**
- **2 NO_ACTIVE_POLICY**
- **1 PENDING_FINALIZATION**
- **1 NOT_APPLICABLE**

Nếu contract yêu cầu **mọi đơn PAID phải đạt** thì batch có **7 đơn bị BLOCK rõ ràng** (4 hard-limit + 1 total mismatch + 2 invalid-domain) và **3 đơn HOLD** (1 thiếu bằng chứng + 2 thiếu policy). Gate toàn batch **BLOCK**, không thể gọi PASS chỉ vì số lượng pass/warn nhiều hơn.

Một công ty có thể cho phép **partial publish** sau khi quarantine những đơn lỗi, nhưng phải giữ:

- `expected_paid_orders` từ nguồn/manifest.
- Số `accepted`, `warned`, `blocked`, `held` và số bị loại khỏi scope.
- Tổng tiền và số dòng của từng nhóm **theo cùng currency**, không cộng VND và USD.
- Danh sách policy/rule versions và snapshot tham chiếu.
- Phê duyệt của consumer cho việc dùng tập chưa đủ.
- Cách replay các đơn bị giữ và cơ chế điều chỉnh báo cáo downstream.

**Không đổi `HARD_LIMIT_BREACH` thành `WITHIN_LIMIT` chỉ bằng cách loại bản ghi vượt ngưỡng khỏi mẫu số.** Nếu hợp đồng không cho phép công bố thiếu, phải chặn sản phẩm.

### 8.3. Cửa kiểm soát chính sách cũng cần gate

Cần bảo vệ việc phát hành **policy catalogue**:

~~~mermaid
flowchart TD
    A["Nghiệp vụ đề xuất soft/hard limits"] --> B["Duyệt scope, currency, interval, owner"]
    B --> C["Kiểm tra overlap/gap/priority"]
    C --> D{"Policy gate"}
    D -->|PASS| E["Publish versioned policy snapshot"]
    D -->|BLOCK| F["Quarantine cấu hình / sửa contract"]
    E --> G["Chọn policy as-of cho từng event"]
    G --> H["Kiểm tra giá trị / tính tiền"]
    H --> I{"Data quality gate"}
    I -->|PASS| J["Publish trusted snapshot"]
    I -->|WARN| K["Review / accepted exception"]
    I -->|HOLD/BLOCK| L["Quarantine / incident / replay"]
    G --> M["Metrics + audit + lineage"]
    L --> G
~~~

Không cho một catalogue có policy chồng lấn hoặc thiếu scope không được phê duyệt trở thành nguồn tham chiếu “đáng tin” cho tất cả downstream.

## 9. Đo bất thường theo phân vùng, nhóm và thời gian

Một tỷ lệ cảnh báo cao ở fixture có thể là do ta cố ý tạo nhiều dòng lỗi. Trong hệ thống thật, giám sát cần có **baseline theo ngữ cảnh**, ngưỡng tăng đột biến và khả năng giải thích.

| Metric | Tử số/mẫu số hoặc grain | Ý nghĩa |
| --- | --- | --- |
| `eligible_paid_orders` | Số PAID đã quan sát trong partition | Mẫu số nghiệp vụ rõ. |
| `limit_evaluable_orders` | Có một policy, số hợp lệ, tổng khớp | Biết số dòng thực sự có thể đánh giá ngưỡng. |
| `soft_limit_alerts` | Số đơn vượt soft, không vượt hard | Theo dõi volume cần review. |
| `hard_limit_breaches` | Số đơn vượt quantity/hard amount | Phát hiện vi phạm đáng chặn. |
| `invalid_domain_orders` | Số đơn PAID có giá trị ngoài miền | Tách lỗi validity khỏi outlier. |
| `missing_evidence_orders` | Số đơn thiếu thành phần cần tính | Đo completeness gap. |
| `no_active_policy_orders` | Số đơn không có policy hiệu lực | Đo reference coverage. |
| `ambiguous_policy_orders` | Số đơn có nhiều policy cùng hiệu lực | Phát hiện cấu hình chồng lấn. |
| `policy_coverage_pct` | PAID có đúng một policy / PAID | Không đồng nghĩa limit evaluable. |
| `limit_alert_pct` | Soft + hard / limit evaluable | Phân tích vượt ngưỡng trong tập đủ so sánh. |
| `unresolved_pct` | HOLD/UNKNOWN / PAID | Phát hiện không thể kết luận. |
| `exception_count` | Số ngoại lệ được phê duyệt và còn hiệu lực | Giám sát việc dùng ngoại lệ quá mức. |
| `late_event_count` | Event đến muộn theo SLA/partition | Giám sát timeliness khác với magnitude anomaly. |
| `rule_policy_version` | Version theo run/partition | Tái lập và so sánh lịch sử. |

### 9.1. Cộng tử số và mẫu số đúng cách

Không lấy trung bình `limit_alert_pct` của tenant A có 10.000 đơn và tenant B có 10 đơn. Tỷ lệ tổng là:

\[
\frac{\text{tổng soft + hard của các nhóm không chồng lấn}}
{\text{tổng limit-evaluable của các nhóm đó}}.
\]

Nếu các nhóm dùng currency khác nhau, có thể cộng **số đơn** khi cùng định nghĩa ngưỡng và trạng thái; **không được cộng trực tiếp số tiền VND và USD** khi chưa có quy tắc quy đổi.

Nếu không có bản ghi đánh giá được (mẫu số 0), metric tỷ lệ phải là **NULL/N/A**, không tự báo 0% hay 100% để che vấn đề thiếu dữ liệu.

### 9.2. Phân biệt anomaly rate và data-quality failure rate

- **Business-limit alert rate:** tỷ lệ đơn vượt soft hoặc hard trong tập limit-evaluable.
- **Hard data-quality failure rate:** tỷ lệ bị BLOCK do bất kỳ hard rule được duyệt, bao gồm invalid-domain và total-mismatch.
- **Reference gap rate:** tỷ lệ thiếu policy/ngữ cảnh.
- **Completeness:** số đơn thực nhận so với manifest.
- **Timeliness:** số đơn/snapshot sẵn sàng đúng hạn.
- **Accuracy:** giá trị giao dịch có khớp chứng từ nguồn có thẩm quyền hay không.

Một hệ thống có 0% hard-limit breaches vẫn có thể bị **mất 40% đơn nguồn**; nếu chỉ theo dõi tỷ lệ anomaly, dữ liệu mất sẽ làm metric trông “tốt hơn”. Vì vậy, bất kỳ dashboard anomaly nào cũng cần chỉ số **coverage và pipeline health**.

### 9.3. Các dạng phát hiện đột biến cần điều tra

- Tỷ lệ vượt soft ở một tenant tăng đột biến sau chiến dịch hợp lệ.
- Số đơn vượt hard cùng một giờ tăng bất thường sau thay đổi ETL.
- `INVALID_DOMAIN` tăng khi producer đổi quy ước refund nhưng downstream vẫn áp luật PAID.
- `NO_ACTIVE_POLICY` tăng sau khi mở thêm country hoặc currency mới.
- `AMBIGUOUS_POLICY` xuất hiện sau deploy catalogue mà không kiểm tra overlap.
- `TOTAL_MISMATCH` tăng khi mô hình giá mới tính thêm thuế, phí.
- Số đơn bị REVIEW tăng nhanh, nhưng nhân viên không đủ năng lực xử lý trong SLA.
- Tỷ lệ pass tăng cùng lúc manifest coverage giảm: có thể thiếu dữ liệu chứ không phải chất lượng cải thiện.

Đừng chẩn đoán chỉ từ metric đột biến: cần kiểm tra **nguồn, policy version, thời gian hiệu lực, triển khai gần đây và những thay đổi nghiệp vụ có phê duyệt**.

## 10. Điều tra và khắc phục bản ghi vượt giới hạn

Một quy trình xử lý bền vững:

1. **Khoanh vùng:** tìm `order_id`, tenant, channel, currency, business date, nguồn và rule code.
2. **Giữ nguyên raw:** bảo toàn quantity, đơn giá, số tiền, thời gian, source event ID và thời điểm nhận.
3. **Xác minh policy:** đúng owner, scope, currency, phiên bản, khoảng hiệu lực và trạng thái business.
4. **Phân biệt lỗi nguồn với ngoại lệ hợp lệ:** kiểm tra đơn hàng, hợp đồng khuyến mại, chứng từ và bằng chứng phê duyệt.
5. **Không tự sửa để qua ngưỡng:** không đổi số tiền, chia nhỏ đơn, đổi channel hoặc thêm `approved=true` khi chưa có chứng cứ.
6. **Khắc phục ở nguồn có thẩm quyền:** sửa mapping/contract/policy hoặc bổ sung dữ liệu còn thiếu.
7. **Replay có version:** dùng event ID và idempotency key; đánh giá lại đúng source snapshot/policy.
8. **Đối soát:** số PAID, accepted, quarantined, totals theo currency và các hard rule khác trước/sau.
9. **Ghi lịch sử:** trạng thái lúc phát hiện, người xử lý, bằng chứng, phiên bản và kết quả hậu kiểm.
10. **Giám sát sau sửa:** xác nhận bất thường không tái phát do thay đổi mới.

Với **O003** (5 triệu = hard limit), tuyệt đối không nâng nó thành `HARD_LIMIT_BREACH` chỉ vì `>=` được dùng sai. Với **O008** (11 sản phẩm sau khi v2 có hiệu lực), không kết luận vi phạm theo v1 vì chọn sai timestamp.

### 10.1. Phân tích nguyên nhân và hướng xử lý

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Vượt hard quantity hàng loạt | SKU đóng gói thay đổi, unit conversion lỗi | Contract đơn vị, UOM, số gói/đơn vị. |
| Tổng tiền không khớp | Thuế/chiết khấu chưa tính hoặc ETL lỗi | Reconciliation theo công thức nguồn đã duyệt. |
| Hard amount vượt chỉ ở tenant mới | Thiếu policy đúng scope hoặc gán sai tenant | Catalog coverage, namespace, owner. |
| Currency USD bị áp hạn mức VND | JOIN thiếu currency | Scope keys, test mixed-currency. |
| Cảnh báo ở đúng giờ chuyển policy | Khoảng hiệu lực chồng/gãy | Half-open intervals, timezone, effective timestamp. |
| Tỷ lệ bất thường tăng sau release | Producer đổi format hoặc logic giá | Schema version, deployment timeline, raw diff. |
| Nhiều giao dịch cùng số tiền tối đa | Có thể giá giới hạn hợp lệ hoặc dữ liệu bị cắt ngưỡng (*capping*) | Phân bố quanh ranh giới, xác minh nguồn, log ứng dụng. |
| Đơn vượt giới hạn nhưng được duyệt | Ngoại lệ có thẩm quyền | Exception ID, amount, thời điểm và approver. |

### 10.2. “Quarantine” phải giữ bằng chứng và phạm vi ảnh hưởng

Một bản ghi bị giữ cần có:

| Field | Ví dụ | Mục đích |
| --- | --- | --- |
| `record_ref` | O005 | Khóa nghiệp vụ có thể tra trong kho sự cố. |
| `rule_code` | `AMOUNT_HARD_LIMIT` | Phát hiện cụ thể. |
| `rule_version / policy_id` | `A-RETAIL-v1` | Tái lập số ngưỡng. |
| `observed_value / allowed_value` | 6.000.000 / 5.000.000 VND | Bằng chứng so sánh có đơn vị. |
| `ordered_at / ingested_at` | Hai timestamp UTC | Xác minh policy as-of và độ trễ. |
| `source_snapshot / evaluation_run` | Phiên bản input/check | Chống dùng bằng chứng đã lỗi thời. |
| `quality_status` | BLOCK | Điều khiển publish. |
| `owner / recheck_due_at` | Đơn vị xử lý và hạn | Không để quarantine tồn đọng vô hạn. |
| `exception_ref` | Khi có | Phân biệt ngoại lệ được duyệt với policy gap. |

Nếu record chứa dữ liệu cá nhân, không đưa ID nhạy cảm, tên hoặc chi tiết giao dịch lên nhãn metric phổ biến; kho quarantine phải có phân quyền và chính sách lưu trữ.

## 11. Các trường hợp nâng cao

### 11.1. Luật theo mùa vụ, ngày làm việc và chiến dịch

Một cửa hàng có thể nâng hạn mức tạm thời trong thời gian hội chợ. Cách an toàn là tạo **policy mới có `valid_from/valid_to` và điều kiện rõ**, không áp vĩnh viễn.

Nếu policy ưu tiên theo `campaign_id`, cần:

- Campaign ID được nguồn xác minh và có hiệu lực tại event time.
- Scope rõ: tenant, country, channel, SKU/campaign group.
- Quy tắc ưu tiên cụ thể nếu đồng thời có policy chung và đặc biệt.
- Kiểm tra policy **đúng một effective match** sau khi áp precedence.
- Audit khi campaign kết thúc.

Không dùng giá trị đơn vượt ngưỡng làm lý do tự gán campaign.

### 11.2. Ngưỡng theo từng khách nhưng không dùng thuộc tính suy đoán

Một tenant có thể có hạn mức theo **hợp đồng khách hàng**. Khi đó phải dùng thông tin phân khúc/contract **có thẩm quyền và đã được cấp quyền dùng**, không suy đoán thu nhập, độ tuổi hay thuộc tính nhạy cảm từ địa chỉ/số điện thoại để đặt giới hạn.

Nếu phân khúc chưa xác minh, trả `UNKNOWN_SEGMENT` hoặc dùng chính sách fallback **được phê duyệt rõ**, thay vì chọn mức có lợi để tăng tỷ lệ PASS.

### 11.3. Phân vị thống kê hỗ trợ phát hiện nhưng không thay hard bound

Một quy trình có thể dùng thêm phân vị `p99` theo tenant/kênh để phát hiện phân bố đổi. Tuy nhiên:

- p99 chỉ nói về **phân bố quan sát được**, không tự là mức được phép.
- Với mẫu ít dòng hoặc nhiều tiền tệ, p99 dễ thiếu ý nghĩa.
- Dataset đã mất phần dữ liệu cao có thể làm p99 giảm bất thường.
- Nếu dữ liệu lịch sử chứa sai sót, percentile sẽ học lại sai sót đó.
- Chỉ thay policy hard sau phê duyệt và đánh giá ảnh hưởng.

Do đó, **business bounds** và **statistical anomaly detectors** nên tạo ra **hai bộ findings có nguồn gốc khác nhau**; có thể kết hợp trong bảng điều tra, nhưng không gộp thành một số điểm không giải thích được.

### 11.4. Quan hệ tổng, tỷ lệ và giới hạn liên trường

Một số kiểm tra theo contract:

- `net_amount <= gross_amount` nếu không có các ngoại lệ được định nghĩa.
- `discount_pct BETWEEN 0 AND 100` khi đơn vị là phần trăm; nếu nguồn dùng fraction 0–1 thì phải quy đổi đúng.
- `shipped_quantity <= ordered_quantity` ở hệ thống không cho phép giao thừa.
- `paid_at >= created_at` khi timezone/độ lệch đồng hồ đã được xử lý.
- `inventory_after = inventory_before + receipts - issues` khi ledger đã chốt.

Một trường riêng lẻ có thể nằm trong ngưỡng nhưng **quan hệ giữa các trường vẫn mâu thuẫn**. Đây là lý do bài kết hợp kiểm tra `TOTAL_MISMATCH` trước khi áp giới hạn tổng tiền.

### 11.5. Giới hạn tính trên tập thay vì từng dòng

Ví dụ “mỗi khách chỉ được có tối đa 3 đơn hoàn tất trong một ngày” cần aggregation theo `(customer_identity, business_date)`, không chỉ kiểm tra từng order. Khi đó:

1. Bắt đầu từ tập đơn **đủ completeness**, không lọc bỏ đơn khó xử lý.
2. Dedupe event/order ID theo grain.
3. Xác định business date/timezone và tập trạng thái tính vào quota.
4. Nhóm theo identity đã xác minh, tránh gộp nhầm khách do phone/email.
5. So tổng đếm với ngưỡng theo contract có hiệu lực.
6. Báo rõ affected customers và affected orders – hai grain khác nhau.

Không áp `COUNT(*)` trên raw CDC mà bỏ qua retry, vì một đơn có thể tạo nhiều sự kiện kỹ thuật.

## 12. Bài tập thực hành

Dùng `business_limit_policies`, `sales_orders`, view `order_limit_evaluations` và `business_limit_findings`:

1. **Khái niệm:** nêu khác biệt giữa outlier thống kê, soft alert, hard breach và invalid-domain. Một đơn rất lớn có chắc là dữ liệu sai không?
2. **Policy scope:** vì sao cùng 25.000.000 VND có ý nghĩa khác nhau giữa RETAIL và WHOLESALE?
3. **Ranh giới:** O003 bằng hard amount, O014 bằng soft amount. Vì sao lần lượt không phải hard breach và soft alert?
4. **Effective date:** O004 và O008 đều có quantity 11, nhưng ra hai trạng thái khác nhau. Chính sách nào có hiệu lực?
5. **Sự kiện muộn:** O022 đến 11/12 nhưng thuộc nghiệp vụ 09/12. Chọn policy theo `ordered_at` hay `ingested_at`? Vì sao?
6. **Mẫu số:** xác nhận 22 visible, 20 PAID, 14 limit-evaluable. Tại sao 20 và 14 không dùng thay nhau?
7. **Thiếu bằng chứng:** O007 thiếu quantity. Vì sao `NULL` không được hiểu là 0 hay “không vượt hạn”?
8. **Không có policy:** O016 và O021 phải trả trạng thái gì? Nếu tự dùng policy A/VND cho USD sẽ sai ở điểm nào?
9. **Đối soát số tiền:** O006 có `total_amount=310000` và `quantity×unit_price=300000`. Vì sao phải chặn trước khi xét amount limit?
10. **Rule findings:** chạy truy vấn `business_limit_findings`; kiểm tra tổng lượt findings và số order bị ảnh hưởng. Tạo thêm một đơn vừa vượt quantity vừa vượt hard amount và giải thích sự khác biệt hai số đếm.
11. **Quản trị catalogue:** viết SQL hoặc pseudo-SQL phát hiện policy overlap. Tại sao các khoảng nửa mở giúp tránh lỗi ở thời điểm chuyển?
12. **Java:** chạy `BusinessLimitAnomalyGate` với O004/O008/O006. Thêm test O005, O007, O021 và một policy chồng khoảng.
13. **Ngưỡng mềm:** nếu soft max v1 tăng 2 lên 3 triệu nhưng hard giữ 5 triệu, những trạng thái nào trong nhóm A/RETAIL v1 có thể thay đổi? Có được chỉnh ngược lịch sử kết quả cũ không?
14. **Partial publish:** giả sử consumer chỉ chấp nhận báo cáo đầy đủ. Có được publish 5 WITHIN_LIMIT và 5 SOFT_LIMIT_ALERT mà bỏ các bản ghi khác không?
15. **Giới hạn theo tập:** thiết kế rule cho tổng số đơn mỗi khách/ngày, giải thích cách tránh đếm retry.
16. **Tỷ giá:** nếu nguồn gửi một đơn USD, cần dữ liệu tham chiếu nào để so với limit VND? Vì sao không dùng tỷ giá hiện tại tùy tiện?
17. **Giám sát:** khi hard breach tăng sau triển khai, nêu ít nhất năm giả thuyết và bộ metric cần xem.
18. **Đánh giá end-to-end:** đề xuất quality gate kết hợp business limits với completeness, validity, accuracy, consistency, uniqueness, timeliness.

### Đáp án kiểm tra nhanh

- **22 dòng** trong snapshot 12/12, gồm **20 PAID**, **1 CANCELLED**, **1 PENDING**.
- **5 WITHIN_LIMIT:** O001, O008, O011, O014, O022.
- **5 SOFT_LIMIT_ALERT:** O002, O003, O009, O012, O015.
- **4 HARD_LIMIT_BREACH:** O004, O005, O010, O013.
- **1 TOTAL_MISMATCH:** O006; **2 INVALID_DOMAIN:** O019, O020.
- **1 MISSING_EVIDENCE:** O007; **2 NO_ACTIVE_POLICY:** O016, O021.
- **14 đơn limit-evaluable = 5+5+4**; tỷ lệ soft + hard trên tập này **9/14 ≈ 64,29%**, hard riêng **4/14 ≈ 28,57%**.
- **18/20 = 90%** PAID có đúng một policy hiệu lực, nhưng trong số đó vẫn có bản ghi thiếu/không hợp lệ.
- **7 đơn BLOCK đã xác minh** nếu tính 4 hard breaches + 1 total mismatch + 2 invalid-domain; **3 đơn HOLD** chưa đủ căn cứ; gate toàn batch theo hợp đồng nghiêm ngặt là **BLOCK**.
- **O004** dùng v1 (max quantity 10), **O008** dùng v2 (max 12), **O022** dùng v1 dù ingest muộn.
- `MAX` hay `COALESCE(policy_limit, very_large_number)` không phải cách xử lý thiếu policy; bản ghi cần được giữ ở trạng thái chưa xác minh.

## Ghi nhớ

**Phát hiện bất thường bằng giới hạn nghiệp vụ phải dựa trên đúng ngữ cảnh và chính sách có hiệu lực, không chỉ nhìn giá trị lớn hay nhỏ.** Phân biệt **soft alert, hard breach, invalid-domain, thiếu bằng chứng và thiếu/chồng lấn policy**; kiểm tra đơn vị/tiền tệ, status và công thức tính trước khi so ngưỡng; đối chiếu theo **business time**, không theo thời gian ingest muộn. Giữ **raw + findings + policy/rule version + snapshot**, đo đúng mẫu số và kết hợp quality gate, PostgreSQL, Java 17, quarantine và replay có kiểm toán để phát hiện bất thường mà không tự xóa dữ liệu hợp lệ hoặc bỏ lọt lỗi thật.
