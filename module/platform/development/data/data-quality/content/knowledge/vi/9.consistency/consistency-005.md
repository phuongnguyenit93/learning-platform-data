# Nhất quán về đơn vị đo, tiền tệ và múi giờ

Một đơn hàng có khối lượng `2.5`, giá trị `12.50` và thời gian `2026-12-10 00:30`. Các giá trị đều không rỗng, đúng kiểu dữ liệu và có vẻ hợp lệ. Nhưng đơn hàng đó nặng **2,5 kg hay 2,5 lb**? Giá **12,50 USD hay 12,50 VND**? Thời điểm tạo đơn là **00:30 ở Việt Nam hay 00:30 UTC**? Nếu hai hệ thống hiểu khác nhau, báo cáo cuối cùng sẽ không nhất quán, dù từng hệ thống đều chạy thành công.

Trong chương **Tính nhất quán** của mô-đun **DATA_QUALITY**, bài học này tập trung vào việc **chuẩn hóa, kiểm tra và đối soát dữ liệu có đơn vị đo, tiền tệ và múi giờ** khi dữ liệu đi qua nhiều nguồn và tầng pipeline. Nội dung liên hệ với năm chiều chất lượng còn lại: **đầy đủ, hợp lệ, chính xác, duy nhất và kịp thời**. Người học sẽ dùng data profiling, quy tắc có phiên bản, SQL/PostgreSQL, Java, phát hiện bất thường, xử lý bản ghi lỗi và giám sát chất lượng đầu cuối.

> **Thông điệp:** Tính nhất quán không có nghĩa mọi hệ thống phải lưu cùng một biểu diễn. Điều quan trọng là các hệ thống dùng **cùng định nghĩa và chuyển đổi được kiểm chứng** để biểu diễn cùng một đại lượng hoặc cùng một thời điểm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị**, **đơn vị**, **đồng tiền**, **tỷ giá**, **thời điểm thực** và **ngày nghiệp vụ**.
2. Xây dựng hợp đồng chuẩn hóa có đơn vị đích, công thức chuyển đổi, phiên bản, độ chính xác và quy tắc làm tròn.
3. Phát hiện dữ liệu bị trộn đơn vị, thiếu mã tiền tệ, tỷ giá sai phiên bản và timestamp không có múi giờ.
4. Chuyển đổi đại lượng, tiền và timestamp bằng PostgreSQL mà không làm mất bằng chứng nguồn.
5. Đối soát các tầng raw → staging → fact để xác định lỗi xuất hiện ở đâu, không chỉ so tổng dòng.
6. Dùng Java 17+ với `BigDecimal`, `Instant`, `OffsetDateTime` và `ZoneId` để chuyển đổi có kiểm soát.
7. Xây dựng metric, ngưỡng, cơ chế `PASS/WARN/BLOCK`, quarantine và giám sát phát hiện sai lệch.

## 2. Tính nhất quán là nhất quán về ngữ nghĩa

So hai số `100` và `100` chưa đủ để kết luận chúng bằng nhau về nghiệp vụ. Trước khi so, cần biết **đại lượng đo cái gì**, **đơn vị gì**, **đo vào lúc nào** và **đã qua phép biến đổi nào**.

| Lĩnh vực | Hai giá trị có vẻ khác | Khi nào thực sự nhất quán? |
|---|---|---|
| Khối lượng | `2500 g` và `2.5 kg` | Cùng khối lượng sau chuyển đổi `g → kg` đúng hệ số. |
| Chiều dài | `100 cm` và `1 m` | Cùng đại lượng và cùng mốc đo, chuyển đổi chính xác. |
| Tiền tệ | `12.50 USD` và `312500 VND` | Có tỷ giá **25.000 VND/USD** phù hợp kỳ, nguồn, chiều chuyển đổi và chính sách làm tròn. |
| Thời gian | `2026-12-10T00:30:00+07:00` và `2026-12-09T17:30:00Z` | Cùng **instant** tuyệt đối; ngày lịch có thể khác theo múi giờ. |
| Trạng thái nghiệp vụ | `PAID` và `SETTLED` | Chỉ nhất quán nếu hợp đồng định nghĩa hai trạng thái tương đương trong đúng ngữ cảnh; không được tự đồng nhất. |

**Consistency khác accuracy:** hai bảng có thể nhất quán với nhau nhưng cùng dùng một tỷ giá sai; việc khớp giữa các bảng **không chứng minh chính xác so với nguồn có thẩm quyền**. **Consistency khác validity:** mã đơn vị `kg` là hợp lệ nhưng bản ghi có thể bị ghi nhầm `kg` thay vì `g`. **Consistency khác timeliness:** timestamp được chuẩn hóa đúng nhưng dữ liệu vẫn có thể đến quá muộn.

### 2.1. Các mức kiểm tra nhất quán

- **Trong cùng một dòng:** `weight_value` đi cùng `weight_unit`; `amount_value` đi cùng `currency_code`; `event_at` có thông tin timezone đủ để hiểu đúng instant.
- **Giữa các dòng:** cùng loại sự kiện không bị trộn đơn vị trái hợp đồng; cùng nhóm tiền được so trên cùng đồng tiền; cùng ngày nghiệp vụ được tính theo một múi giờ đã xác nhận.
- **Giữa các bảng/tầng:** giá trị `weight_kg` ở staging và fact bằng kết quả chuyển đổi từ raw; `amount_vnd` khớp tỷ giá/công thức đã chốt; `event_at_utc` đại diện đúng instant của nguồn.
- **Giữa hệ thống:** tỷ giá, bảng đơn vị, lịch ngày kinh doanh và chính sách làm tròn có **phiên bản phù hợp**; không mỗi dịch vụ tự chọn cách hiểu riêng.

## 3. Hợp đồng dữ liệu: cần lưu gì cùng giá trị?

Một **data contract** cho dữ liệu có đơn vị nên có các thông tin sau:

| Thuộc tính | Ví dụ | Vì sao bắt buộc? |
|---|---|---|
| `metric_name` và `meaning` | Trọng lượng đóng gói của đơn, không phải trọng lượng thể tích | Hai đại lượng khác nghĩa không được quy đổi rồi xem là cùng một phép đo. |
| `source_value` và `source_unit` | `2500`, `g` | Giữ chứng cứ gốc và biết hệ số chuyển đổi. |
| `canonical_unit` | `kg` | Quy định đơn vị thống nhất cho tầng đích. |
| `conversion_rule_version` | `mass-conversion-v1` | Biết hệ số, công thức và quy tắc làm tròn đã dùng. |
| `source_currency`, `reporting_currency` | `USD`, `VND` | Không cộng hai đồng tiền trực tiếp. |
| `fx_rate_id` và `effective_at` | Bảng tỷ giá và thời điểm áp dụng | Có thể đối soát đúng kỳ và đúng chiều tỷ giá. |
| `event_instant` | `2026-12-09T17:30:00Z` | Đại diện duy nhất cho thời điểm đã xảy ra. |
| `source_zone` hoặc offset nguồn | `Asia/Ho_Chi_Minh`, `+07:00` | Biết cách diễn giải đồng hồ địa phương; hỗ trợ DST khi cần. |
| `business_zone`, `business_date` | `Asia/Ho_Chi_Minh`, `2026-12-10` | Giữ quy tắc chốt kỳ thống nhất. |
| `precision`, `scale`, `rounding_mode` | 6 chữ số cho kg, 0 chữ số cho VND, `HALF_UP` | Tránh các hệ thống làm tròn ở những thời điểm khác nhau. |
| `batch_id`, `event_id`, `pipeline_version` | `B-001`, `E-001`, `etl-v3` | Truy vết cùng một sự kiện qua các tầng. |

Một hợp đồng còn phải quy định giá trị **`NULL`, không rõ đơn vị, tiền tệ lạ, tỷ giá thiếu, timezone không hợp lệ và dữ liệu nạp bù** được xử lý ra sao. Không nên thay những trạng thái này bằng giá trị mặc định rồi cho pipeline `PASS`.

Mô hình chuẩn hóa:

```text
Raw source                     Validation + conversion                   Canonical layer
───────────────────────────────────────────────────────────────────────────────────────────
2 500 | g            ── unit dictionary + rule version ───────────────► 2.500000 | kg
12.50 | USD          ── approved USD→VND rate + rounding ─────────────► 312500 | VND
00:30 | +07:00       ── parse offset, preserve instant ───────────────► 17:30Z (ngày trước)
                      └─ source/canonical values + evidence ─────────► audit/lineage
                                      │
                        invalid/missing/ambiguous
                                      ▼
                         quarantine / UNKNOWN / gate
```

## 4. Đơn vị đo: cùng đại lượng, đúng phép chuyển đổi

### 4.1. Mỗi số đo phải gắn với đơn vị và thứ nguyên

Với khối lượng, ta có thể chọn `kg` làm đơn vị chuẩn:

| Đơn vị nguồn | Hệ số chuyển sang kg | Ví dụ |
|---|---:|---|
| `kg` | `1` | `2.5 kg = 2.5 kg` |
| `g` | `0.001` | `2500 g = 2.5 kg` |
| `lb` (pound quốc tế) | `0.45359237` | `2 lb = 0.90718474 kg` |

Đây là các hệ số **minh họa được cố định trong hợp đồng** của bài; nếu đơn vị nguồn dùng một định nghĩa khác, phải xác nhận trước khi áp dụng. Không được cộng trực tiếp `5 kg + 250 g` bằng phép tính `5 + 250`. Kết quả phải là **`5.25 kg`** sau chuẩn hóa.

**Thứ nguyên (dimension)** cũng quan trọng: `kg` đo khối lượng, `m` đo chiều dài, `L` đo thể tích. Không thể đổi một đơn vị thể tích thành đơn vị khối lượng nếu thiếu vật chất, mật độ và điều kiện đo. Một số phép chuyển đổi **không chỉ nhân hệ số**: nhiệt độ `°C ↔ °F` có điểm gốc khác nhau, nên cần công thức affine; không mô hình hóa mọi phép chuyển đổi bằng một hệ số chung.

### 4.2. Đừng làm tròn quá sớm

Giả sử nguồn ghi `2 lb`. Theo hệ số trên:

```text
2 × 0.45359237 = 0.90718474 kg
```

Nếu hợp đồng tầng đích lưu **6 chữ số sau dấu thập phân**, kết quả sau làm tròn `HALF_UP` là **`0.907185 kg`**. Đừng làm tròn `0.45359237` thành `0.45` trước khi nhân, vì sẽ tạo **`0.9 kg`**, sai khác đáng kể.

Quy tắc tốt là:
1. Chuyển đổi từ **giá trị gốc với độ chính xác đủ**.
2. Thực hiện tính toán ở mức precision cần thiết.
3. **Chỉ làm tròn tại bước đã quy định**, lưu phiên bản công thức và mức scale.
4. Đối soát chênh lệch theo **độ phân giải đích** hoặc dung sai đã được chủ nghiệp vụ phê duyệt.

Trong ví dụ dùng `NUMERIC` của PostgreSQL và `BigDecimal` của Java để tránh sai số do số chấm động nhị phân khi kiểm tra chính xác thập phân. Với đo lường vật lý, sai số thiết bị và độ bất định phép đo có thể vẫn tồn tại; chuẩn hóa đơn vị **không biến một cảm biến sai thành dữ liệu chính xác**.

### 4.3. Phát hiện đơn vị nhầm lẫn

Có thể phát hiện dấu hiệu trộn đơn vị bằng data profiling:

- Trường `weight_unit` có mã ngoài danh mục `kg/g/lb` hoặc bị `NULL`.
- Cùng một nguồn đột nhiên chuyển từ `g` sang `kg` mà không có phiên bản hợp đồng mới.
- Trung vị khối lượng tăng gấp **1.000** sau một bản phát hành, gợi ý giá trị gram bị gắn nhãn kg.
- Các giá trị khác thường theo nguồn/khu vực/phiên bản ứng dụng.

Đó là **tín hiệu điều tra**, chưa chứng minh chắc chắn một bản ghi bị gắn đơn vị sai. Cần so với payload gốc, chứng từ cân hoặc hợp đồng nguồn có thẩm quyền.

## 5. Tiền tệ: mã tiền, tỷ giá, thời điểm và cách làm tròn

### 5.1. Không cộng các đồng tiền khác nhau

`100 USD + 100 VND` không phải `200` của một đồng tiền có ý nghĩa. Trước khi cộng:

1. Xác nhận mã tiền `currency_code` được biểu diễn thống nhất, ví dụ `USD` hoặc `VND`, không dùng ký hiệu `$` mơ hồ.
2. Chọn **reporting currency**, ví dụ `VND`, theo hợp đồng người sử dụng.
3. Lấy **tỷ giá đúng chiều**, nguồn tỷ giá có thẩm quyền và thời điểm hiệu lực.
4. Chuyển đổi theo `NUMERIC/BigDecimal` và **quy tắc làm tròn của hợp đồng**.
5. Giữ **giá trị và đồng tiền gốc** để có thể đối soát, không ghi đè bằng số tiền đã đổi.

Ví dụ **tỷ giá giả định trong bài học**, không phải tỷ giá thị trường hiện hành:

```text
12.50 USD × 25 000 VND/USD = 312 500 VND
```

Cùng số `12.50` nếu là VND sẽ đại diện một giá trị rất khác. Mã tiền phải được xác thực cùng với trường số, không kiểm tra tiền chỉ bằng `amount > 0`.

### 5.2. Tỷ giá cần có phiên bản và cửa sổ hiệu lực

Một quote thường gồm:

- `from_currency`, `to_currency` và `rate_to_target`; đơn vị tỷ giá là **VND trên 1 USD** trong ví dụ.
- `valid_from`, `valid_to` theo quy ước **[valid_from, valid_to)**.
- `rate_id` hoặc `rate_version`, nguồn công bố, phương pháp tính và trạng thái phê duyệt.
- Chính sách dùng tỷ giá **thời điểm giao dịch**, tỷ giá chốt ngày, tỷ giá kế toán hoặc tỷ giá quyết toán; lựa chọn này là **quy tắc nghiệp vụ**, không suy từ timestamp kỹ thuật.

Không mặc định tỷ giá nghịch đảo là `1/rate` nếu nguồn có **bid/ask**, phí hoặc chính sách dùng giá mua/bán. Không tự chọn “tỷ giá gần nhất” khi thiếu quote có hiệu lực nếu chưa được quy định; quy tắc fallback cần phê duyệt riêng và lưu cờ.

Nếu có **hai quote trùng cửa sổ** cho cùng cặp tiền, kết quả là **AMBIGUOUS_RATE**; chọn `MAX(rate)` hay `LIMIT 1` tùy tiện sẽ che lỗi nguồn tham chiếu. Nếu không có quote, đó là **MISSING_RATE**, không phải tỷ giá bằng 1.

### 5.3. Scale và thời điểm làm tròn tiền

Trong ví dụ, tiền `VND` xuất bản ở số đồng nguyên (scale `0`), nguồn `USD` được giữ chính xác ít nhất đến cent và kết quả chuyển VND được làm tròn **HALF_UP ở cuối phép nhân**. Đây là **chính sách minh họa**; số chữ số thập phân được phép cho từng đồng tiền và chính sách chốt kế toán phải do nghiệp vụ xác nhận và có phiên bản.

Ví dụ làm tròn từng dòng có thể khác làm tròn sau khi gộp đơn:

```text
Dòng 1 trước làm tròn: 10.50 VND
Dòng 2 trước làm tròn: 10.50 VND

Làm tròn từng dòng rồi cộng: 11 + 11 = 22 VND
Cộng trước rồi làm tròn: ROUND(21.00, 0) = 21 VND
```

Đây không chỉ là sai số kỹ thuật: nếu một báo cáo dùng công thức A và sổ thanh toán dùng B, hai giá trị sẽ không khớp. **Một hợp đồng phải định nghĩa rõ điểm làm tròn**, không đơn giản cho phép dung sai 1 đồng để tránh xử lý nguyên nhân.

## 6. Múi giờ: instant, đồng hồ địa phương và ngày nghiệp vụ

### 6.1. Ba khái niệm cần tách

- **Instant:** thời điểm tuyệt đối, độc lập với cách hiển thị. Ví dụ `2026-12-09T17:30:00Z`.
- **Local date-time:** giá trị đồng hồ địa phương, ví dụ `2026-12-10 00:30`, **chưa đủ xác định instant** nếu không có offset hoặc zone hợp lệ.
- **Business date:** ngày dùng để lập báo cáo theo quy định của doanh nghiệp, ví dụ ngày Việt Nam tính theo `Asia/Ho_Chi_Minh`, không nhất thiết bằng ngày UTC.

Ví dụ:

```text
2026-12-10T00:30:00+07:00
  = 2026-12-09T17:30:00Z

Ngày UTC:       2026-12-09
Ngày Việt Nam:  2026-12-10
```

Nếu nhóm báo cáo gom `event_at::date` theo múi giờ UTC trong khi nghiệp vụ yêu cầu ngày Việt Nam, đơn hàng sát nửa đêm sẽ rơi vào **ngày sai**. Cùng một instant vẫn nhất quán; cách tính **ngày nghiệp vụ** phải có quy tắc riêng.

### 6.2. `TIMESTAMPTZ` khác `TIMESTAMP` trong PostgreSQL

Trong PostgreSQL:

- `TIMESTAMPTZ` biểu diễn instant; khi hiển thị, PostgreSQL sử dụng timezone của session. Nó **không lưu nguyên tên múi giờ gốc** như một thuộc tính riêng của cột.
- `TIMESTAMP WITHOUT TIME ZONE` chỉ là ngày-giờ địa phương **không có offset/zone**; không đủ để xác định instant nếu thiếu ngữ cảnh.
- `AT TIME ZONE` có hai hành vi tùy kiểu đầu vào: áp timezone lên `TIMESTAMP` để suy ra `TIMESTAMPTZ`, hoặc hiển thị một `TIMESTAMPTZ` thành `TIMESTAMP` địa phương của zone yêu cầu.

```sql
-- Chuỗi ISO có offset xác định một instant:
SELECT
    '2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'UTC' AS time_utc,
    ('2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn;

-- Diễn giải timestamp địa phương khi zone được quy định rõ:
SELECT
    ('2026-12-10 00:30:00'::TIMESTAMP
        AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AT TIME ZONE 'UTC' AS time_utc;
```

Kết quả dự kiến: `time_utc` tương ứng **17:30 ngày 09/12/2026**, `business_date_vn = 2026-12-10`. Hãy dùng literal có offset khi nhập dữ liệu nếu có thể; giữ cả chuỗi nguồn và metadata zone cho mục đích audit.

**Không chuyển đổi timestamp bằng cách cộng/trừ một số giờ cố định cho mọi khu vực.** Nhiều nơi có quy tắc daylight saving time (DST) thay đổi theo ngày; một số vùng thay đổi luật múi giờ qua thời gian. Dùng **IANA zone** như `Asia/Ho_Chi_Minh`, `America/New_York` thay vì mặc định offset lịch sử bất biến.

### 6.3. Giờ không tồn tại và giờ trùng khi DST

Ở các vùng chuyển đổi giờ mùa hè, `local datetime + tên zone` có thể không xác định duy nhất một instant:

- **Giờ không tồn tại (gap):** tại `America/New_York`, `2026-03-08 02:30` nằm trong khoảng giờ bị bỏ qua khi chuyển sang DST.
- **Giờ lặp (fold):** tại `America/New_York`, `2026-11-01 01:30` xuất hiện hai lần, với hai UTC offset khác nhau.

Nếu nguồn chỉ gửi `2026-11-01 01:30` cùng `America/New_York`, không nên đoán offset. Hãy yêu cầu **offset cụ thể, instant UTC hoặc chính sách giải quyết fold/gap đã được phê duyệt**; lưu dấu hiệu dữ liệu bị mơ hồ. Một thư viện hoặc cơ sở dữ liệu có thể tự chọn một offset, nhưng hành vi mặc định đó **không thay thế hợp đồng nghiệp vụ**.

### 6.4. Độ trễ cần mốc thời gian đúng

`ingested_at - event_at` có thể dùng để đo ingestion latency khi `event_at` là instant sự kiện mới phát sinh và cả hai timestamp đáng tin. Nhưng với một **snapshot dữ liệu lịch sử** hoặc backfill, khoảng cách đó đo *tuổi sự kiện*, không phải độ trễ chuyển giao hiện tại. Cần đo từ `source_updated_at`, `source_published_at` hoặc watermark tương ứng theo hợp đồng.

Dấu hiệu đáng điều tra: nhiều độ trễ âm do coi thời gian địa phương là UTC; độ trễ đồng loạt lệch đúng 7 giờ; hoặc sự kiện nhảy một giờ đúng tại mốc DST. Không âm thầm biến độ trễ âm thành 0 vì nó có thể che lỗi chuyển timezone.

## 7. Dữ liệu minh họa và quy tắc chuẩn hóa xuyên suốt

Giả sử pipeline nhận đơn hàng mới từ `WEB` và `PARTNER`. Schema tối giản:

```text
raw_order_events(
    batch_id TEXT,
    event_id TEXT,
    source_system TEXT,
    weight_value NUMERIC(20,8),
    weight_unit TEXT,        -- kg, g, lb
    amount_value NUMERIC(20,4),
    currency_code TEXT,      -- VND, USD
    event_at TIMESTAMPTZ,   -- đã parse từ timestamp nguồn có offset
    event_at_original TEXT,
    source_zone TEXT,        -- IANA zone nguồn, lưu để đối chiếu
    ingested_at TIMESTAMPTZ
)

fx_rates(
    rate_id TEXT,
    from_currency TEXT,
    to_currency TEXT,
    rate_to_target NUMERIC(20,8),
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    rate_version TEXT
)

normalized_order_events(
    batch_id TEXT,
    event_id TEXT,
    weight_kg NUMERIC(20,6),
    amount_vnd NUMERIC(20,0),
    event_at_utc TIMESTAMPTZ,
    business_date_vn DATE,
    conversion_version TEXT,
    fx_rate_id TEXT
)
```

Hợp đồng minh họa:

1. Khóa `(batch_id, event_id)` duy nhất trong từng bảng; một event nguồn chỉ phát hành **một lần** trong batch. Kiểm tra khóa trước khi JOIN để tránh nhân dòng.
2. Khối lượng bắt buộc **>0**, đơn vị thuộc `kg/g/lb`, quy về kg và **làm tròn đến 6 chữ số thập phân `HALF_UP`** khi ghi đích.
3. `amount_value` là giá trị tiền **>0** của đơn hàng `SALE`; đồng tiền nguồn `VND` hoặc `USD`, tiền báo cáo là `VND`. Các giao dịch hoàn tiền/miễn phí cần rule riêng.
4. VND chuyển VND với hệ số 1; USD sử dụng **đúng một** quote `USD→VND` được phê duyệt, hiệu lực tại thời điểm được nghiệp vụ quy định; trong ví dụ dùng `event_at`. Nếu không có hoặc có nhiều quote trùng, **không phát hành**.
5. `amount_vnd` được làm tròn đến số đồng nguyên theo `HALF_UP` **sau khi nhân tỷ giá**. Giá trị nguồn và tỷ giá luôn được lưu để audit.
6. Thời điểm nguồn phải có offset xác định instant; `event_at` lưu dưới `TIMESTAMPTZ`. Ngày báo cáo là ngày theo `Asia/Ho_Chi_Minh`. Chú ý kiểm tra offset nguồn phù hợp `source_zone` khi có dữ liệu này.
7. Tỷ giá, công thức khối lượng, rounding policy và quy tắc business date đều có phiên bản. Khi đổi quy tắc, chạy song song trên cùng snapshot trước khi phát hành.

Giả định cụ thể này giúp code có nghĩa rõ ràng; **không coi USD/VND 25.000 trong ví dụ là tỷ giá thị trường hiện hành**.

### 7.1. Một đơn hàng đi qua các tầng

| Trường | Giá trị nguồn | Canonical |
|---|---|---|
| `weight_value`, `weight_unit` | `2500 g` | `2.500000 kg` |
| `amount_value`, `currency_code` | `12.50 USD` | `312500 VND` theo quote **25.000 VND/USD** minh họa |
| `event_at_original` | `2026-12-10T00:30:00+07:00` | `2026-12-09T17:30:00Z` |
| `business_date_vn` | Chưa có ở raw | `2026-12-10` |
| Metadata | `source_zone=Asia/Ho_Chi_Minh` | Lưu phiên bản conversion, `rate_id` và khóa sự kiện |

Nếu bảng đích ghi `2500 kg`, số tiền `12.50 VND` hoặc ngày nghiệp vụ `2026-12-09`, đó là dấu hiệu **không nhất quán với hợp đồng**. Cần truy lại tầng và phiên bản đã tạo lỗi.

## 8. SQL: profiling và chuyển đổi có kiểm soát

Các truy vấn dùng **PostgreSQL 15+**. `$1` là tham số `batch_id` được cung cấp bởi ứng dụng. Với tập dữ liệu lớn, nên đo theo batch hoặc phân vùng đã chốt, không đánh giá vô hạn trên toàn bảng sản xuất.

### 8.1. Profiling nhóm đơn vị, đồng tiền và múi giờ

```sql
SELECT
    source_system,
    weight_unit,
    currency_code,
    source_zone,
    COUNT(*) AS rows_in_group,
    COUNT(*) FILTER (
        WHERE weight_value IS NULL OR weight_value <= 0
    ) AS invalid_weight_rows,
    COUNT(*) FILTER (
        WHERE amount_value IS NULL OR amount_value <= 0
    ) AS invalid_amount_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time_rows
FROM raw_order_events
WHERE batch_id = $1
GROUP BY source_system, weight_unit, currency_code, source_zone
ORDER BY rows_in_group DESC;
```

Kết quả trả về cả nhóm có `weight_unit` hoặc `source_zone IS NULL`. Đừng lọc bỏ các nhóm đó khi đang điều tra chất lượng. Sau profiling nên kiểm tra:

- Tỷ trọng `g/kg/lb` theo nguồn có thay đổi lớn so với các batch tương đương không?
- Có giá trị `weight_unit` ngoài danh mục hợp đồng không?
- `currency_code` có ngoài `USD/VND` không?
- `source_zone` có thuộc danh mục zone cho phép và phù hợp offset của sự kiện nguồn không?
- Các giá trị sau chuẩn hóa có khác biệt phân bố bất thường (ví dụ gắn nhầm `kg` thay cho `g`) không?

### 8.2. Tính metric lỗi cơ bản trước khi chuyển đổi

```sql
WITH flags AS (
    SELECT
        batch_id,
        event_id,
        (event_id IS NULL OR BTRIM(event_id) = '')
            AS missing_event_id,
        (weight_unit IS NULL
          OR weight_unit NOT IN ('kg', 'g', 'lb'))
            AS invalid_unit,
        (weight_value IS NULL OR weight_value <= 0)
            AS invalid_weight,
        (currency_code IS NULL
          OR currency_code NOT IN ('VND', 'USD'))
            AS invalid_currency,
        (amount_value IS NULL OR amount_value <= 0)
            AS invalid_amount,
        (event_at IS NULL) AS missing_instant
    FROM raw_order_events
    WHERE batch_id = $1
)
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE invalid_unit) AS invalid_unit_rows,
    COUNT(*) FILTER (WHERE invalid_weight) AS invalid_weight_rows,
    COUNT(*) FILTER (WHERE invalid_currency) AS invalid_currency_rows,
    COUNT(*) FILTER (WHERE invalid_amount) AS invalid_amount_rows,
    COUNT(*) FILTER (WHERE missing_instant) AS missing_instant_rows,
    COUNT(*) FILTER (
        WHERE missing_event_id OR invalid_unit OR invalid_weight
           OR invalid_currency OR invalid_amount OR missing_instant
    ) AS distinct_invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE missing_event_id OR invalid_unit OR invalid_weight
               OR invalid_currency OR invalid_amount OR missing_instant
        ) / NULLIF(COUNT(*), 0), 4
    ) AS invalid_row_pct
FROM flags;
```

Một dòng có thể sai đơn vị **và** thiếu đồng tiền: `distinct_invalid_rows` chỉ đếm **một dòng**, còn tổng số lần vi phạm quy tắc có thể lớn hơn. Khi `checked_rows = 0`, tỷ lệ là `NULL`: phải báo `UNKNOWN/NO_DATA` và đối chiếu manifest, không đánh dấu `PASS`.

### 8.3. Chuyển đổi đơn vị và tiền theo quote có hiệu lực

Truy vấn dưới đây **không chọn đại một tỷ giá** nếu nguồn có nhiều quote hợp lệ cùng thời điểm. `LATERAL` gom các quote theo từng bản ghi để biết `quote_matches`. Khi số quote khác 1, số tiền đích không được tính.

```sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE batch_id = $1
),
prepared AS (
    SELECT
        r.*,
        CASE r.weight_unit
            WHEN 'kg' THEN r.weight_value
            WHEN 'g'  THEN r.weight_value / 1000::NUMERIC
            WHEN 'lb' THEN r.weight_value * 0.45359237::NUMERIC
            ELSE NULL
        END AS weight_kg_unrounded,
        COALESCE(q.quote_matches, 0) AS quote_matches,
        q.rate_to_target,
        q.rate_id,
        q.rate_version
    FROM scoped AS r
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS quote_matches,
            MAX(f.rate_to_target) AS rate_to_target,
            MAX(f.rate_id) AS rate_id,
            MAX(f.rate_version) AS rate_version
        FROM fx_rates AS f
        WHERE f.from_currency = r.currency_code
          AND f.to_currency = 'VND'
          AND r.event_at >= f.valid_from
          AND r.event_at < f.valid_to
    ) AS q ON r.currency_code <> 'VND'
)
SELECT
    batch_id,
    event_id,
    CASE
        WHEN weight_value > 0 AND
             weight_unit IN ('kg', 'g', 'lb')
        THEN ROUND(weight_kg_unrounded, 6)
        ELSE NULL
    END AS weight_kg,
    CASE
        WHEN amount_value <= 0 THEN NULL
        WHEN currency_code = 'VND'
            THEN ROUND(amount_value, 0)
        WHEN currency_code = 'USD'
          AND quote_matches = 1
          AND rate_to_target > 0
            THEN ROUND(amount_value * rate_to_target, 0)
        ELSE NULL
    END AS amount_vnd,
    event_at AS event_at_utc,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn,
    CASE WHEN currency_code = 'VND'
         THEN 'IDENTITY'
         WHEN quote_matches = 1 THEN rate_id
         ELSE NULL END AS applied_rate_id,
    quote_matches
FROM prepared
ORDER BY event_id;
```

**Cần hiểu rõ giới hạn của truy vấn minh họa:**

- `MAX(rate_to_target)` chỉ là cách mang giá trị qua phép tổng hợp **khi `quote_matches = 1`**. Nếu có 2 quote, tuyệt đối không sử dụng `MAX` làm quote được chọn.
- Nếu đồng tiền là `VND`, phép đổi đồng nhất không cần quote; nếu là `USD`, `quote_matches = 0` là **thiếu tỷ giá**, `>1` là **tỷ giá mơ hồ**. Cả hai phải đi vào metric và xử lý riêng.
- `event_at IS NULL` không thể tạo ngày nghiệp vụ hoặc chọn tỷ giá theo thời gian; dòng phải được gắn lỗi. Truy vấn này không xác thực **offset nguồn có khớp IANA zone** hay không; kiểm tra đó thực hiện ở bước tiếp nhận trước khi tin `event_at`.
- Trường `weight_kg/amount_vnd IS NULL` trong kết quả **không có nghĩa được phép phát hành dòng đó**. Bước quality gate/quarantine phải chặn các dòng chưa chuẩn hóa đủ, đồng thời kiểm tra amount sau làm tròn không về 0 nếu hợp đồng yêu cầu tiền dương.
- Để phòng lỗi do nguồn dữ liệu tỷ giá thay đổi, lưu `rate_id`, `rate_version`, phiên bản chuyển đổi và snapshot cùng kết quả; truy vấn lại tỷ giá đang dùng ngày hôm nay có thể cho kết quả khác khi chạy lại dữ liệu lịch sử.

Đối với hệ thống sản xuất, nên áp dụng ràng buộc **không chồng lấn cửa sổ hiệu lực** của quote theo cặp tiền và loại tỷ giá, xác thực trạng thái phê duyệt và tránh các bản nháp. Những ràng buộc đó bổ sung cho kiểm tra `quote_matches`, không thay thế kiểm tra khi chạy.

### 8.4. Tập trung xử lý lỗi tỷ giá

```sql
SELECT
    currency_code,
    COUNT(*) AS rows_in_currency,
    COUNT(*) FILTER (
        WHERE amount_value IS NULL OR amount_value <= 0
    ) AS invalid_amount_rows
FROM raw_order_events
WHERE batch_id = $1
GROUP BY currency_code;
```

Truy vấn trên cho biết cơ cấu đồng tiền nhưng **chưa đo missing/ambiguous FX quote**; cần lưu kết quả `quote_matches` từ mục 8.3 thành metric riêng:

- `missing_fx_rows`: `USD` có `quote_matches = 0`.
- `ambiguous_fx_rows`: `USD` có `quote_matches > 1`.
- `invalid_fx_rate_rows`: có đúng một quote nhưng tỷ giá không dương hoặc chưa được phê duyệt.
- `conversion_mismatch_rows`: giá trị đích khác công thức chuẩn theo quote ID đã lưu.

Không đặt tất cả các tình huống này dưới một nhãn “sai tiền”. Một dòng có thể lỗi nguồn, lỗi bảng tham chiếu hoặc lỗi triển khai chuyển đổi; hành động khắc phục khác nhau.

## 9. SQL: kiểm tra timezone và đối soát giữa các tầng

### 9.1. Kiểm tra ngày nghiệp vụ trong dữ liệu đích

Giả sử `normalized_order_events` đã được tạo theo khóa `(batch_id, event_id)` và mỗi bản ghi có đúng một dòng ở cả hai phía:

```sql
SELECT
    n.event_id,
    n.business_date_vn AS published_business_date,
    (r.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS expected_business_date
FROM normalized_order_events AS n
JOIN raw_order_events AS r
  ON r.batch_id = n.batch_id
 AND r.event_id = n.event_id
WHERE n.batch_id = $1
  AND r.event_at IS NOT NULL
  AND n.business_date_vn IS DISTINCT FROM
      (r.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;
```

`IS DISTINCT FROM` giúp phát hiện cả trường hợp đích `NULL` trong khi kỳ vọng có giá trị. Trước truy vấn này phải kiểm tra **khóa unique và tập khóa của hai bảng**: `INNER JOIN` sẽ không hiển thị đơn hàng bị mất hoàn toàn ở một phía, và JOIN một-nhiều có thể làm sai số dòng đối soát.

Nếu nghiệp vụ dùng kỳ chốt theo giờ khác 00:00, chẳng hạn ngày kinh doanh từ **06:00 sáng hôm nay đến trước 06:00 hôm sau**, công thức `::DATE` chưa đủ. Cần chuẩn hóa về local datetime và áp quy tắc cửa sổ đã phê duyệt, có phiên bản riêng.

### 9.2. Đối soát chuyển đổi khối lượng

```sql
WITH expected AS (
    SELECT
        batch_id,
        event_id,
        CASE weight_unit
            WHEN 'kg' THEN weight_value
            WHEN 'g'  THEN weight_value / 1000::NUMERIC
            WHEN 'lb' THEN weight_value * 0.45359237::NUMERIC
            ELSE NULL
        END AS converted_kg
    FROM raw_order_events
    WHERE batch_id = $1
      AND weight_value > 0
      AND weight_unit IN ('kg', 'g', 'lb')
)
SELECT
    e.event_id,
    ROUND(e.converted_kg, 6) AS expected_weight_kg,
    n.weight_kg AS published_weight_kg
FROM expected AS e
LEFT JOIN normalized_order_events AS n
  ON n.batch_id = e.batch_id
 AND n.event_id = e.event_id
WHERE n.event_id IS NULL
   OR n.weight_kg IS DISTINCT FROM ROUND(e.converted_kg, 6);
```

Truy vấn này kiểm tra **giá trị dự kiến trên tập nguồn hợp lệ** và cả sự thiếu đích cho các dòng đó. Phải bổ sung kiểm tra **dòng đích không có nguồn**, khóa trùng, tình trạng batch và việc cách ly nguồn lỗi. Với tiền, nguyên tắc tương tự nhưng phải dùng **rate ID/phiên bản tỷ giá đã được duyệt**, không lấy một bảng tỷ giá mới để phủ định kết quả lịch sử.

### 9.3. Phát hiện lệch giờ bằng profiling

Một cách nhìn là thống kê độ trễ và phân bố giờ theo nguồn:

```sql
SELECT
    source_system,
    COUNT(*) AS rows_seen,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at < event_at
    ) AS negative_latency_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at - event_at)
        ) / 60.0
    ) FILTER (
        WHERE event_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at >= event_at
    ) AS p95_latency_minutes
FROM raw_order_events
WHERE batch_id = $1
GROUP BY source_system;
```

Đây là tín hiệu để điều tra. Nếu `p95` trở thành `NULL` vì không có cặp thời gian hợp lệ, phải công bố **không đo được**. Các giá trị độ trễ âm và khoảng lệch gần đúng 60/420 phút có thể giúp khoanh vùng lỗi timezone nhưng **không đủ để tự sửa timestamp**. Cần chứng từ, timezone/offset nguồn và phiên bản parser.

## 10. Java 17+: chuẩn hóa nhất quán bằng BigDecimal và java.time

Dưới đây là ví dụ Java tự chứa. Lớp này **chỉ nhận timestamp ISO có offset rõ ràng**, kiểm tra offset đó có hợp lệ với `sourceZone` ở local datetime đã nêu và áp một quote cụ thể đã được chọn, không tự tìm quote gần nhất. Với dữ liệu gặp DST gap/fold, offset nguồn là yếu tố giúp xác định instant.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;

public final class ConsistentOrderNormalization {
    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    private static final BigDecimal LB_TO_KG =
        new BigDecimal("0.45359237");
    private static final BigDecimal THOUSAND =
        new BigDecimal("1000");

    public record Raw(
        String eventId,
        BigDecimal weightValue,
        String weightUnit,
        BigDecimal amountValue,
        String currencyCode,
        String isoTimestampWithOffset,
        String sourceZone
    ) {}

    public record FxQuote(
        String id,
        String fromCurrency,
        String toCurrency,
        BigDecimal vndPerSourceUnit,
        Instant validFrom,
        Instant validTo
    ) {}

    public record Canonical(
        String eventId,
        BigDecimal weightKg,
        BigDecimal amountVnd,
        Instant eventInstant,
        LocalDate businessDateVn,
        String fxRateId
    ) {}

    public static Canonical normalize(Raw r, FxQuote quote) {
        if (r == null || r.eventId() == null
                || r.eventId().isBlank()) {
            throw new IllegalArgumentException("MISSING_EVENT_ID");
        }
        if (r.weightValue() == null
                || r.weightValue().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_WEIGHT");
        }
        if (r.amountValue() == null
                || r.amountValue().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        BigDecimal kg;
        if ("kg".equals(r.weightUnit())) {
            kg = r.weightValue();
        } else if ("g".equals(r.weightUnit())) {
            kg = r.weightValue().divide(THOUSAND);
        } else if ("lb".equals(r.weightUnit())) {
            kg = r.weightValue().multiply(LB_TO_KG);
        } else {
            throw new IllegalArgumentException("UNKNOWN_WEIGHT_UNIT");
        }

        // Timestamp phải có UTC offset. Zone đi kèm là metadata
        // để kiểm tra offset có hợp lệ ở local datetime này không.
        OffsetDateTime source =
            OffsetDateTime.parse(r.isoTimestampWithOffset());
        ZoneId zone = ZoneId.of(r.sourceZone());

        List<java.time.ZoneOffset> allowedOffsets =
            zone.getRules().getValidOffsets(source.toLocalDateTime());
        if (!allowedOffsets.contains(source.getOffset())) {
            throw new IllegalArgumentException(
                "SOURCE_OFFSET_ZONE_MISMATCH_OR_DST_GAP"
            );
        }

        Instant instant = source.toInstant();
        BigDecimal convertedVnd;
        String rateId;

        if ("VND".equals(r.currencyCode())) {
            convertedVnd = r.amountValue();
            rateId = "IDENTITY";
        } else if ("USD".equals(r.currencyCode())) {
            if (quote == null
                    || !"USD".equals(quote.fromCurrency())
                    || !"VND".equals(quote.toCurrency())
                    || quote.vndPerSourceUnit() == null
                    || quote.vndPerSourceUnit().signum() <= 0
                    || quote.validFrom() == null
                    || quote.validTo() == null
                    || instant.isBefore(quote.validFrom())
                    || !instant.isBefore(quote.validTo())) {
                throw new IllegalArgumentException(
                    "MISSING_OR_INVALID_FX_QUOTE"
                );
            }
            convertedVnd = r.amountValue()
                .multiply(quote.vndPerSourceUnit());
            rateId = quote.id();
        } else {
            throw new IllegalArgumentException("UNKNOWN_CURRENCY");
        }

        BigDecimal publishedVnd =
            convertedVnd.setScale(0, RoundingMode.HALF_UP);
        if (publishedVnd.signum() <= 0)
            throw new IllegalArgumentException(
                "NON_POSITIVE_PUBLISHED_AMOUNT"
            );

        return new Canonical(
            r.eventId(),
            kg.setScale(6, RoundingMode.HALF_UP),
            publishedVnd,
            instant,
            instant.atZone(BUSINESS_ZONE).toLocalDate(),
            rateId
        );
    }

    public static void main(String[] args) {
        Raw example = new Raw(
            "E-001",
            new BigDecimal("2500"),
            "g",
            new BigDecimal("12.50"),
            "USD",
            "2026-12-10T00:30:00+07:00",
            "Asia/Ho_Chi_Minh"
        );

        FxQuote fx = new FxQuote(
            "USD-VND-DEMO-001",
            "USD", "VND",
            new BigDecimal("25000"),
            Instant.parse("2026-12-01T00:00:00Z"),
            Instant.parse("2026-12-31T00:00:00Z")
        );
        System.out.println(normalize(example, fx));
        // 2.500000 kg, 312500 VND,
        // event instant 2026-12-09T17:30:00Z,
        // business date 2026-12-10.
    }
}
```

**Điều kiện triển khai thực tế:**

- `FxQuote` phải được **chọn từ tập quote đã được phê duyệt và xác nhận có đúng một quote phù hợp** trước khi truyền vào hàm. Hàm không tự phát hiện nhiều quote trùng cửa sổ từ database.
- Không dùng `new BigDecimal(double)` cho tỷ giá hay tiền; lưu giá trị thập phân từ nguồn đáng tin, xác định scale và rounding policy.
- `OffsetDateTime.parse` yêu cầu chuỗi có offset. Nếu nguồn chỉ có local time và IANA zone, cần bước xác thực và phân xử **gap/fold** riêng thay vì mặc định tự suy đoán.
- Ví dụ không tự lưu quarantine hay đánh dấu `PASS` cho batch. Ứng dụng phải bắt và gắn `reason_code`, `event_id`, `batch_id` vào bản ghi lỗi, rồi kiểm tra cả **completeness, uniqueness, tính đúng của quote, SLA và reconciliation**.
- Phép chuyển đổi VND đồng nhất và quote USD/VND chỉ là một phần của hệ thống tiền tệ; nhiều đồng tiền, phí, tỷ giá bid/ask và hoàn tiền có thể yêu cầu hợp đồng mở rộng.

## 11. Đo lường, ngưỡng và quản trị thay đổi

### 11.1. Bộ metric khuyến nghị

| Metric | Cách tính/phạm vi | Vấn đề phát hiện |
|---|---|---|
| `unknown_unit_rows` | Đếm đơn vị ngoài danh mục hoặc `NULL` | Nguồn gửi mã đo lường lạ/thiếu |
| `invalid_magnitude_rows` | Đếm số đo ngoài miền, ví dụ ≤0 | Giá trị không hợp lệ theo nghiệp vụ |
| `unit_conversion_mismatch_rows` | Đếm dòng canonical khác công thức đã chốt | Lỗi mapping, hệ số hoặc rounding |
| `invalid_currency_rows` | Đếm mã tiền rỗng/không được phép | Trộn hoặc thiếu đồng tiền |
| `missing_fx_rows` / `ambiguous_fx_rows` | Đếm 0 hoặc >1 quote hiệu lực | Thiếu/chồng lấn tham chiếu tỷ giá |
| `amount_reconciliation_difference_vnd` | Tổng chênh với nguồn đã phê duyệt | Sai tiền sau chuyển đổi/đối soát |
| `invalid_timezone_rows` | Timestamp không parse được, offset-zone mâu thuẫn, DST gap | Mất nghĩa instant của sự kiện |
| `business_date_mismatch_rows` | Ngày đích khác ngày theo business zone | Dồn dữ liệu sai kỳ |
| `negative_latency_rows`, `p95_latency_minutes` | Sự kiện theo instant so với lúc nhận | Dấu hiệu lệch thời gian hoặc pipeline chậm |
| `conversion_unknown_rows` | Dòng không thể chuẩn hóa vì thiếu yếu tố bắt buộc | Dữ liệu phải xử lý/quarantine |
| `source_to_target_key_mismatch` | Khóa nguồn hợp lệ không có ở đích hoặc ngược lại | Mất, thừa hoặc nhân bản dòng |

Mọi tỷ lệ nên được lưu với **tử số, mẫu số, nhóm nguồn và phiên bản quy tắc**:

```text
invalid_unit_pct
    = 100 × unknown_unit_rows / checked_rows
```

Nếu `checked_rows=0`, tỷ lệ không xác định; một batch được kỳ vọng có dữ liệu nhưng trả về 0 dòng cần **NO_DATA**, không coi đạt chất lượng. Đối với lỗi trọng yếu, cần lưu cả **số dòng** lẫn **ảnh hưởng giá trị tiền hoặc trọng lượng**; một bản ghi sai đơn vị có thể ảnh hưởng nhiều hơn hàng nghìn bản ghi khác.

### 11.2. Áp dụng quality gate theo rủi ro

| Kiểm tra | Điều kiện minh họa | Hành động |
|---|---|---|
| Đơn vị trọng lượng bắt buộc, biết và chuyển đổi được | `unknown_unit_rows = 0` | **BLOCK** các dòng/tập ảnh hưởng nếu dùng để tính cước |
| Mã tiền và quote hiệu lực duy nhất | `invalid_currency = missing_fx = ambiguous_fx = 0` | **BLOCK** tiền công bố khi không thể xác định VND |
| Đối soát tiền theo hợp đồng | Chênh lệch = 0 VND hoặc dung sai được duyệt | **BLOCK** báo cáo thanh toán khi sai |
| Múi giờ nguồn xác định được instant | `invalid_timezone_rows = 0` | **BLOCK** báo cáo SLA/ngày nếu timestamp mơ hồ |
| Ngày nghiệp vụ | `business_date_mismatch_rows = 0` | **BLOCK** dữ liệu phân kỳ khi vi phạm |
| Phân bố giá trị lệch baseline | Ví dụ trung vị cân nặng tăng bất thường | **WARN và điều tra**; chỉ nâng cấp theo rủi ro đã xác nhận |

Các điều kiện trên là **minh họa**. `PASS/WARN/BLOCK` phải có chính sách, phiên bản và phê duyệt từ chủ dữ liệu/người sử dụng. Không cho metric trung bình tốt “bù” một lỗi tiền tệ hoặc timezone nghiêm trọng.

### 11.3. Quy trình xử lý một sự cố

1. **Phát hiện:** profiling và cổng chất lượng xác định nguồn, `event_id`, batch, metric, ngưỡng và phiên bản.
2. **Khoanh vùng:** so mã đơn vị/tiền/zone theo nguồn, vùng, app version, giờ, batch; kiểm tra có triển khai mới, thay schema hoặc thay FX feed.
3. **Xác minh:** đối chiếu payload, chứng từ cân, sổ tiền, bảng tỷ giá phê duyệt và nhật ký sự kiện thời gian. Không tự đoán từ giá trị có vẻ bất thường.
4. **Cách ly:** giữ bản gốc và `reason_code`; tránh tự điền `kg`, `VND` hay `UTC` mặc định khi thiếu thông tin.
5. **Sửa đúng nơi:** xác định nguồn lỗi là đầu vào, mapping, tỷ giá, parser timezone hoặc phép JOIN; phát hành rule/contract version mới nếu thay đổi định nghĩa.
6. **Replay idempotent:** tải lại đúng batch, kiểm tra khóa, đối soát chuyển đổi, manifest, tiền, ngày nghiệp vụ và SLA.
7. **Giám sát sau sửa:** so metric trước/sau, theo dõi lỗi tái diễn và xác minh tác động consumer; lưu người duyệt, thời gian và bằng chứng.

Khi báo cáo “đã sửa”, cần minh bạch rằng **chuẩn hóa đúng không tự chứng minh nguồn chính xác**. Ví dụ nếu nguồn khai sai `kg` thay vì `g`, hệ thống có thể chuyển đổi đúng theo nhãn sai mà kết quả vẫn lệch thực tế; phải xác minh với chứng cứ cân/nguồn.

## 12. Bài thực hành có đáp án

Giả sử hợp đồng dùng đơn vị chuẩn `kg` (6 chữ số thập phân), đồng tiền báo cáo `VND` (0 chữ số thập phân, `HALF_UP`), ngày nghiệp vụ theo `Asia/Ho_Chi_Minh`. Quote `USD→VND` giả định và đã phê duyệt cho thời điểm các sự kiện là **25.200 VND/USD**.

Các sự kiện:

| Event | Trọng lượng nguồn | Tiền nguồn | Timestamp nguồn |
|---|---|---|---|
| A | `2500 g` | `12.50 USD` | `2026-12-10T00:30:00+07:00` |
| B | `2 lb` | `5.25 USD` | `2026-12-10T08:00:00+07:00` |
| C | `1.5 kg` | `100000 VND` | `2026-12-10T23:30:00+07:00` |
| D | `2000`, không có unit | `8 USD` | `2026-12-10T09:00:00+07:00` |
| E | `1 kg` | `6 USD` | `2026-11-01 01:30` theo `America/New_York`, không có offset |

**Yêu cầu:**

1. Quy đổi trọng lượng A, B, C sang kg. Với B, làm tròn đến 6 chữ số.
2. Quy đổi tiền A, B, C sang VND theo quote đã nêu và chính sách. Tính tổng tiền **chỉ của ba dòng A/B/C**.
3. Xác định UTC instant và ngày Việt Nam của A và C. Vì sao ngày UTC của A khác ngày nghiệp vụ?
4. D và E có được tự động phát hành không? Mỗi dòng thiếu thông tin gì để chuẩn hóa đúng?
5. Nếu có hai FX quote `USD→VND` chồng lấn hiệu lực cho A, có thể chọn quote cao nhất rồi coi là PASS không?
6. Nêu các kiểm tra cần làm trước khi kết luận dữ liệu normalized nhất quán với raw và đúng cho báo cáo cuối ngày.

### Đáp án tham khảo

1. A: `2500 g / 1000 = 2.500000 kg`. B: `2 × 0.45359237 = 0.90718474 kg`, làm tròn thành **`0.907185 kg`**. C: **`1.500000 kg`**.
2. A: `12.50 × 25200 = 315000 VND`. B: `5.25 × 25200 = 132300 VND`. C: **100000 VND**. Tổng A+B+C là **`315000 + 132300 + 100000 = 547300 VND`**. Đây là kết quả theo quote minh họa, không phải tỷ giá thị trường thực tế.
3. A: `2026-12-09T17:30:00Z`, ngày Việt Nam **2026-12-10**. C: `2026-12-10T16:30:00Z`, ngày Việt Nam **2026-12-10**. A xảy ra sau nửa đêm Việt Nam nhưng còn ngày trước theo UTC.
4. D thiếu **`weight_unit`**, không thể biết `2000` là gram, kg hay đơn vị khác; phải cách ly/đòi bằng chứng. E chỉ cho local time `2026-11-01 01:30` tại `America/New_York`, đây là **giờ lặp DST**; cần offset hoặc instant nguồn để xác định đúng một thời điểm. Không phát hành mặc định.
5. **Không.** Hai quote hợp lệ cùng thời điểm là lỗi **AMBIGUOUS_RATE**. Cần xác định rate ID và chính sách chọn quote đã được phê duyệt, hoặc sửa dữ liệu tham chiếu trước khi chạy lại.
6. Kiểm tra raw/normalized **cùng snapshot và khóa duy nhất**, không mất/thừa dòng, mã đơn vị/tiền/zone hợp lệ, quote đúng chiều/hiệu lực/phiên bản, scale và rounding đúng, `event_at_utc` tương đương instant nguồn, `business_date_vn` theo zone nghiệp vụ, và đối soát tiền/trọng lượng với bằng chứng tham chiếu khi cần. Kiểm tra cả các bản ghi quarantine, không chỉ những dòng đã được phát hành.

## 13. Ghi nhớ

Để bảo đảm nhất quán khi nhiều nguồn dùng **đơn vị đo, tiền tệ và múi giờ khác nhau**, phải lưu **giá trị và metadata gốc**, xác định **đơn vị/đồng tiền/zone chuẩn**, dùng **công thức và tỷ giá có phiên bản**, làm tròn ở đúng bước, phân biệt **instant với ngày nghiệp vụ**, rồi đối soát cùng khóa dữ liệu xuyên suốt pipeline. Dữ liệu thiếu đơn vị, tỷ giá hoặc offset không được tự cho qua bằng mặc định. Tính nhất quán được chứng minh qua **hợp đồng, kết quả đo, bằng chứng chuyển đổi và khả năng truy vết** — không phải vì các số cuối cùng trông giống nhau.
