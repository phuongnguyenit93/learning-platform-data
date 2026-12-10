# Chuẩn hóa đơn vị đo, tiền tệ và quy tắc chuyển đổi

> **Chương:** Chuẩn hóa dữ liệu  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế việc chuẩn hóa và chuyển đổi đơn vị đo, tiền tệ có **đúng ngữ nghĩa, chính sách phiên bản, thời điểm hiệu lực, độ chính xác số học và khả năng truy vết**. Người học thực hành data profiling, đặc tả rule, kiểm tính đầy đủ/hợp lệ/chính xác/nhất quán, xử lý bản ghi chưa thể chuyển đổi, xây SQL PostgreSQL và Java 17, giám sát pipeline.

## 1. Vì sao “đổi về cùng một đơn vị” chưa đủ?

Một hệ thống bán hàng và vận chuyển nhận dữ liệu từ nhiều nguồn:

| Nguồn | Trường gốc | Giá trị | Mong muốn của báo cáo |
| --- | --- | --- | --- |
| Kho A | `weight_value`, `weight_unit` | `1250`, `G` | Trọng lượng tính bằng kg. |
| Kho B | `weight_value`, `weight_unit` | `1.25`, `KG` | Trọng lượng tính bằng kg. |
| Nhà vận chuyển | `length_value`, `length_unit` | `120`, `CM` | Chiều dài tính bằng m. |
| Cảm biến | `temperature_value`, `temperature_unit` | `98.6`, `DEG_F` | Nhiệt độ tính bằng độ C. |
| Cửa hàng quốc tế | `amount`, `currency` | `49.99`, `USD` | Giá trị báo cáo bằng VND. |

Nếu chỉ đổi tên cột thành `standard_value`, dữ liệu có thể trông đồng nhất nhưng trở nên sai:

- `1250 G` và `1.25 KG` phải được hiểu **cùng khối lượng**, không phải hai số khác nhau.
- `120 CM` đổi thành **1,2 m**, không phải 120 m. Nhưng `120 CM2` (diện tích) **không** thể áp cùng hệ số với cm (chiều dài).
- `98.6 DEG_F` tương ứng **37 DEG_C**, phải có **độ lệch gốc** trong công thức; chỉ nhân một tỷ lệ sẽ sai.
- `49.99 USD` có thể đổi ra VND theo **một tỷ giá minh họa**, nhưng kết quả chỉ có ý nghĩa khi biết **nguồn tỷ giá, thời điểm áp dụng, loại tỷ giá và chính sách làm tròn**.
- Giá trị tiền có cùng mã VND vẫn có thể khác ngữ nghĩa: **giá trước thuế, giá sau thuế, số tiền phải thu, số tiền thực thu** không phải lúc nào cũng so trực tiếp được.

**Chuẩn hóa không phải chỉ sửa định dạng.** Mục đích là biến dữ liệu đa nguồn về một cách biểu diễn có thể so sánh **mà không đánh mất nghĩa của đại lượng, sự kiện và bằng chứng**.

## 2. Phân biệt chuẩn hóa, chuyển đổi, kiểm hợp lệ và đối soát

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Chuẩn hóa biểu diễn (*normalization*)** | Cùng một khái niệm nên có mã/kiểu dữ liệu thống nhất thế nào? | Quy ước `"kg"`, `"KG"` → `KG` theo bảng alias được duyệt. |
| **Chuyển đổi đơn vị (*unit conversion*)** | Đổi lượng từ đơn vị nguồn sang đơn vị đích bằng công thức nào? | `1250 G → 1.250 KG`. |
| **Chuyển đổi tiền tệ (*FX conversion*)** | Giá trị của một đồng tiền quy ra đồng khác theo tỷ giá nào? | `49.99 USD × 25,000 VND/USD = 1,249,750 VND` **theo tỷ giá giả định**. |
| **Validity** | Giá trị, mã đơn vị hoặc mã tiền có được phép không? | `WEIGHT_UNIT = FURLONG` không nằm trong code set trọng lượng của hệ thống. |
| **Accuracy** | Giá trị sau chuyển đổi có phản ánh đúng giá trị gốc/theo chứng từ không? | Chuyển `1250 G` thành `12.5 KG` là tính sai. |
| **Consistency** | Các hệ thống có dùng cùng cách biểu diễn/quy tắc và có đối soát được không? | Báo cáo A dùng tỷ giá ngày giao dịch, B dùng ngày chốt và không ghi rõ khác biệt. |
| **Timeliness** | Tỷ giá, bảng mã và kết quả chuẩn hóa có kịp thời cho kỳ cần dùng không? | Rate fixing ngày D chưa được công bố nhưng job báo đã hoàn tất. |

Chuẩn hóa **không được tự động “sửa cho hợp lệ”** một giá trị chưa xác định. Nếu nguồn gửi `unit = "LB?"` mà chưa rõ là pound khối lượng hay nhãn nội bộ, phải hỏi hợp đồng hoặc owner; không đoán rồi nhân hệ số.

### 2.1. Bảo toàn bản gốc để giải thích kết quả

Một bản ghi được chuẩn hóa cần lưu ít nhất:

- **Giá trị và mã gốc:** `raw_value`, `raw_unit` hoặc `raw_amount`, `raw_currency`.
- **Ngữ nghĩa đại lượng:** khối lượng, chiều dài, diện tích, thể tích, nhiệt độ tuyệt đối, chênh lệch nhiệt độ, tiền trước/sau thuế...
- **Giá trị và đơn vị đích:** `normalized_value`, `canonical_unit` hoặc `converted_amount`, `target_currency`.
- **Quy tắc áp dụng:** `rule_id`, `policy_version`, `unit_catalog_version` hoặc `rate_set_version`.
- **Thời điểm dùng để chọn quy tắc:** `event_at`, `fx_fixing_date`, `effective_at`.
- **Phép tính:** hệ số, độ lệch, tỷ giá, chiều quy đổi, precision, scale, rounding mode.
- **Chứng cứ:** nguồn bảng mã/tỷ giá, bản ghi tham chiếu, readiness/watermark, `run_id`.
- **Kết quả:** `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE` và `reason_code`.

Không cần lưu mọi thông tin nhạy cảm vào log; có thể giữ mã tham chiếu tới kho bằng chứng có kiểm soát quyền truy cập.

## 3. Đơn vị đo: kiểm đúng *dimension* trước khi tính

**Dimension** là bản chất đại lượng: khối lượng (*mass*), chiều dài (*length*), diện tích (*area*), thể tích (*volume*), thời gian, nhiệt độ, năng lượng... Hai đơn vị chỉ chuyển đổi trực tiếp được khi biểu diễn **cùng đại lượng** và hợp đồng ngữ nghĩa tương thích.

| Giá trị nguồn | Đơn vị đích | Chuyển đổi | Lý do |
| --- | --- | --- | --- |
| `1250 G` | `KG` | `1250 / 1000 = 1.25 KG` | Cùng khối lượng. |
| `12 CM` | `M` | `12 / 100 = 0.12 M` | Cùng chiều dài. |
| `2500 CM2` | `M2` | `2500 / 10000 = 0.25 M2` | Diện tích đổi theo **bình phương** hệ số chiều dài. |
| `2500000 MM3` | `M3` | `2500000 / 1000000000 = 0.0025 M3` | Thể tích đổi theo **lập phương** hệ số chiều dài. |
| `98.6 DEG_F` | `DEG_C` | `(98.6 - 32) × 5 / 9 = 37 DEG_C` | Nhiệt độ tuyệt đối cần offset. |
| `10 KG` | `M` | **Không được đổi trực tiếp** | Khối lượng và chiều dài khác dimension. |
| `5 L` | `KG` | **Không đủ dữ kiện** | Cần mật độ và điều kiện đo của chất; không phải đổi đơn vị thuần túy. |

Ví dụ `2500000 MM3` là 2,5 triệu milimét khối, bằng 0,0025 mét khối; tránh nhầm `MM` (milimét) với cách viết số hoặc mã sản phẩm.

### 3.1. Định danh đơn vị cần có danh mục chính thức

Mỗi đơn vị trong danh mục nên có:

| Thuộc tính | Ví dụ | Mục đích |
| --- | --- | --- |
| `unit_code` | `G`, `KG`, `CM`, `M`, `DEG_F`, `DEG_C` | Mã ổn định trong hệ thống. |
| `dimension` | `MASS`, `LENGTH`, `TEMPERATURE_ABSOLUTE` | Chặn chuyển nhầm loại đại lượng. |
| `canonical_unit_code` | `KG`, `M`, `DEG_C` | Đích chuẩn theo chính sách và metric. |
| `formula_kind` | `MULTIPLICATIVE`, `AFFINE` | Công thức có offset hay không. |
| `factor` và `offset` | `1/1000`, `-160/9` trong phép đổi phù hợp | Cho phép tính tái lập. |
| `valid_from`, `valid_to` | Khoảng hiệu lực phiên bản | Hỗ trợ thay đổi quy ước và nguồn. |
| `catalog_version`, `status` | `units-v3`, `APPROVED` | Quản trị và audit. |

Các mã trên là **mã minh họa của hệ thống học tập**; quy ước thực tế có thể dùng bộ mã khác. Không được coi alias chưa duyệt (ví dụ `"T"`, `"oz"`) là một đơn vị chắc chắn khi chúng có thể mang nhiều nghĩa.

### 3.2. Công thức nhân và công thức affine

Với chiều dài/khối lượng trong cùng dimension, thường:

```text
canonical_value = raw_value * conversion_factor

1250 G * (1 KG / 1000 G) = 1.25 KG
12 CM * (1 M / 100 CM) = 0.12 M
```

Với nhiệt độ tuyệt đối:

```text
DEG_C = (DEG_F - 32) * 5 / 9
      = (DEG_F * 5 - 160) / 9

98.6 DEG_F -> (98.6 * 5 - 160) / 9 = 37 DEG_C
```

Một cách lưu không làm mất độ chính xác của tỷ lệ hữu tỉ là:

```text
canonical_value =
    (raw_value * factor_numerator + offset_numerator)
    / factor_denominator
```

Với `G -> KG`: `numerator=1`, `denominator=1000`, `offset=0`. Với `DEG_F -> DEG_C`: `numerator=5`, `denominator=9`, `offset_numerator=-160`.

**Không dùng công thức affine của nhiệt độ tuyệt đối để đổi độ chênh nhiệt độ.** Một chênh lệch `9 DEG_F` tương đương chênh lệch `5 DEG_C` (nhân `5/9`, **không trừ 32**). Vì vậy nên tách `TEMPERATURE_ABSOLUTE` và `TEMPERATURE_DIFFERENCE` trong loại đại lượng/rule.

### 3.3. Không phải mọi phép chuẩn hóa đều là toán học tuyến tính

- **Đơn vị đóng gói:** `1 BOX = 12 PCS` chỉ đúng khi biết phiên bản cấu hình SKU và số lượng trong hộp; không suy theo chữ `BOX` chung.
- **Thể tích sang khối lượng:** cần mật độ, chất liệu, nhiệt độ/điều kiện; thiếu dữ kiện phải đánh dấu chưa đủ.
- **Múi giờ:** chuyển `local datetime` sang UTC cần offset/zone và quy tắc xử lý thời điểm mơ hồ do chuyển giờ mùa hè; không tự trừ cùng một số giờ cho tất cả bản ghi.
- **Đơn vị phụ thuộc ngữ cảnh:** công suất và năng lượng, thời gian và số lượng giao dịch không chuyển được chỉ bằng hệ số cố định.
- **Định danh:** `"000123"` là mã, không phải đại lượng đo; chuyển sang integer có thể làm mất nghĩa.

Khi conversion phụ thuộc dữ liệu tham chiếu theo từng SKU, địa điểm hoặc thời điểm, phải quản trị **context key** và khoảng hiệu lực như với tỷ giá tiền tệ.

## 4. Tiền tệ: không chỉ đổi ký hiệu `USD` thành `VND`

Để chuyển tiền, cần phân biệt:

1. **Mã tiền gốc (*base/source currency*)** và **mã tiền đích (*quote/target currency*)**.
2. **Giá trị tiền** và định nghĩa nghiệp vụ của giá trị đó: doanh thu gộp, doanh thu ròng, số phải thu, tiền thực thu, hoàn tiền...
3. **Chiều tỷ giá**: `1 USD = 25,000 VND` khác `1 VND = 25,000 USD`.
4. **Nguồn và loại tỷ giá**: giá niêm yết, thực hiện giao dịch, tỷ giá báo cáo, tỷ giá kế toán, mua/bán; phải được tổ chức duyệt.
5. **Ngày/giờ có hiệu lực**: thời điểm đơn, thời điểm ghi sổ, lúc settlement hay kỳ báo cáo? Không thể tự chọn `CURRENT_DATE`.
6. **Quy định precision/rounding**: làm tròn theo dòng hay tổng, theo số chữ số thập phân của tiền đích, `HALF_UP` hay chính sách khác.

### 4.1. Cách đọc tỷ giá và tính ví dụ

Trong bài học này, quy ước:

```text
base_currency = USD
quote_currency = VND
rate = 25000 VND / 1 USD      # tỷ giá GIẢ ĐỊNH, không phải tỷ giá thực tế

amount_in_VND = amount_in_USD * rate
49.99 USD * 25000 = 1,249,750 VND
```

Ví dụ trên chỉ minh họa phép toán. Muốn áp dụng vận hành phải dùng **tỷ giá có nguồn, ngày hiệu lực, loại giá và phiên bản đã được phê duyệt**. Không biến 25.000 thành tỷ giá mặc định, không tự tra tỷ giá hiện tại khi đang tái xử lý một giao dịch lịch sử.

### 4.2. Mã tiền và chữ số thập phân

Một mã tiền tệ như `USD` hay `VND` cần được tra trong **danh mục tiền tệ có hiệu lực** (ví dụ danh mục dựa trên ISO 4217, có quản trị phiên bản). Số chữ số phần thập phân của tiền và chính sách ghi sổ phải theo **thông số được phê duyệt**; không mặc định mọi loại tiền có hai chữ số sau dấu thập phân.

Trong một hợp đồng minh họa:

- USD được nhận theo đơn vị chính với **2** chữ số thập phân.
- VND trong báo cáo được ghi thành số nguyên đồng (**scale = 0**).
- `49.99 USD` hợp lệ theo hợp đồng đó; `49.999 USD` cần bị **báo vượt độ chính xác nguồn**, không âm thầm làm tròn để khỏi lỗi.
- Tỷ giá có thể chứa nhiều chữ số thập phân dù tiền đích chỉ có scale 0; **không làm tròn tỷ giá trước khi nhân** nếu chính sách không cho phép.

Mức scale và cách làm tròn trong ví dụ là **quy tắc học tập**, không phải quy định thay cho chính sách tài chính/thuế của một tổ chức hoặc quốc gia.

### 4.3. Không tự dùng tỷ giá nghịch đảo

Nếu hệ thống có cặp `USD -> VND`, không mặc nhiên tạo cặp `VND -> USD` bằng `1/rate` rồi coi kết quả là giá mua/bán chính thức. Bid/ask spread, phí, nguồn fixing và làm tròn có thể khiến hai chiều khác nhau.

Tương tự, tính chéo `EUR -> USD -> VND` chỉ hợp lệ nếu **chính sách cho phép**, cùng nguồn/kỳ và có cách xử lý sai số được xác nhận. **Thiếu cặp tỷ giá đã duyệt** phải tạo trạng thái chờ hoặc lỗi tham chiếu; không tự chọn tỷ giá phổ biến gần nhất để cho pipeline chạy qua.

### 4.4. Dùng đúng mốc thời gian cho từng mục đích

| Mục đích | Mốc tỷ giá có thể được quy định | Điều phải xác nhận |
| --- | --- | --- |
| Bảng giá báo cáo ngày D | Tỷ giá báo cáo ngày D | Ngày D tính theo timezone nào, nguồn fixing nào? |
| Giao dịch ghi sổ | Ngày giao dịch hoặc ngày hạch toán | Chính sách tổ chức và phiên bản, trạng thái chốt sổ. |
| Settlement | Thời điểm thanh toán thực tế | Rate của bộ xử lý thanh toán/đối soát, phí và giá mua/bán. |
| Dashboard tạm thời | Rate gần nhất **được chính sách cho phép** | Được gắn nhãn provisional hay có thể publish chính thức? |
| Backfill lịch sử | Rate của **kỳ lịch sử tương ứng** | Không ghi đè bằng rate hiện tại, lưu source/version. |

Một record có thể có **nhiều giá trị quy đổi hợp lệ cho các mục đích khác nhau**. Chúng phải được đặt tên khác (ví dụ `reporting_amount_vnd`, `settlement_amount_vnd`) và ghi policy; không gọi chung `converted_amount` rồi so sai nghĩa.

## 5. Quy tắc làm tròn và số học chính xác

### 5.1. Vì sao không dùng `float`/`double` cho tiền?

Số nhị phân dấu phẩy động không biểu diễn chính xác tất cả phân số thập phân. Vì vậy `0.1 + 0.2` có thể không bằng chính xác `0.3` ở mức biểu diễn nhị phân. Trong báo cáo tài chính, sai số nhỏ lặp qua nhiều dòng có thể tạo chênh lệch hoặc khiến kết quả không tái lập giữa hệ thống.

**Lựa chọn phù hợp:**

- PostgreSQL `NUMERIC(p,s)` hoặc `NUMERIC` với chính sách độ chính xác.
- Java `BigDecimal` được tạo từ **chuỗi thập phân**, không dùng `new BigDecimal(double)` tùy tiện.
- Giá trị theo đơn vị nhỏ nhất bằng integer (`long`/`bigint`) nếu hợp đồng nêu rõ exponent, miền giá trị và không vượt kiểu.

Để tránh overflow trong chuyển đổi lượng lớn, dùng `NUMERIC`/ `BigDecimal` cho phép tính trung gian và kiểm giới hạn trước khi ghi vào cột kiểu đích.

### 5.2. Điểm làm tròn quan trọng như rounding mode

Giả sử có ba dòng, mỗi dòng **1,01 USD** và tỷ giá **25.050 VND/USD** (chỉ minh họa). Chính sách làm tròn VND về số nguyên bằng `HALF_UP`.

```text
Cách A — đổi và làm tròn từng dòng:
1.01 * 25050 = 25300.50 -> 25301 VND
3 dòng -> 25301 * 3 = 75903 VND

Cách B — cộng USD rồi đổi/làm tròn một lần:
1.01 * 3 = 3.03 USD
3.03 * 25050 = 75901.50 -> 75902 VND

Chênh lệch: 1 VND.
```

Cả hai kết quả có thể tuân thủ **hai chính sách khác nhau**. Không được gọi ngay một phía là lỗi. Hợp đồng phải quy định **làm tròn tại line, invoice hay tổng báo cáo**, đồng thời lưu cách phân bổ phần dư nếu cần đối soát tổng.

### 5.3. Rounding, scale và tolerances

- `scale`: số chữ số sau dấu thập phân cần giữ ở kết quả.
- `rounding_mode`: ví dụ `HALF_UP`, `HALF_EVEN`, `DOWN`. Chọn theo policy chứ không dựa sở thích cá nhân.
- `rounding_stage`: lúc nhân tỷ giá, sau khi cộng dòng, hoặc khi ghi báo cáo.
- `precision`: tổng số chữ số được biểu diễn; cần kiểm trước khi lưu.
- `tolerance`: sai số cho phép khi đối chiếu, chỉ dùng nếu có căn cứ nghiệp vụ/đo lường.

Trong PostgreSQL, `ROUND(numeric, scale)` có quy tắc làm tròn của kiểu `numeric`; trong Java cần chỉ định `RoundingMode`. **Đừng giả định mọi công cụ, hệ điều hành hoặc kiểu số đều mặc định cùng cách làm tròn**. Viết ca kiểm thử chung cho giá trị tại đúng điểm giữa (tie), số âm, số rất lớn và tỷ giá nhiều chữ số.

**Không làm tròn để che lỗi accuracy.** Nếu hợp đồng đòi `49.99 USD` nhưng nguồn gửi `49.999 USD`, nên có rule precision độc lập `FAIL` hoặc yêu cầu làm rõ; không tự đổi thành `50.00` và báo đạt.

## 6. Quản trị danh mục và hiệu lực chuyển đổi

Một bảng chuyển đổi “`g = kg/1000`” có vẻ không đổi theo thời gian, nhưng vẫn nên lưu version và nguồn quy tắc. Những chuyển đổi **phụ thuộc chính sách** (BOX/PCS, tỷ giá, quy cách đóng gói, tỷ lệ thuế, mapping mã) bắt buộc có hiệu lực.

### 6.1. Danh mục đơn vị

Một thiết kế bảng tham chiếu:

```text
ref_unit_transforms(
    unit_catalog_version,
    unit_code,
    dimension_code,
    canonical_unit_code,
    factor_numerator,
    factor_denominator,
    offset_numerator,
    valid_from,
    valid_to,
    approval_status
)
```

Quy ước phép đổi:

```text
canonical_value =
    (raw_value * factor_numerator + offset_numerator)
    / factor_denominator
```

Các ràng buộc quan trọng:

- `factor_denominator > 0`; `factor_numerator` phải có giá trị và phù hợp về dấu/monotonicity với đại lượng đo.
- Không có **hai quy tắc chồng hiệu lực** cho cùng `unit_catalog_version + unit_code + dimension + target` khi hệ thống chỉ cho phép một công thức.
- `valid_to` dùng cận **mở** `[valid_from,valid_to)` để tránh chồng đúng tại thời điểm chuyển phiên bản.
- Chỉ được dùng quy tắc `APPROVED`; bộ mã alias chưa duyệt phải được phân loại riêng.
- Nếu có nhiều target unit theo mục đích, **target phải thuộc khóa chính sách**; không chọn ngẫu nhiên một bản ghi.

### 6.2. Danh mục tỷ giá

```text
ref_fx_rates(
    rate_set_version,
    base_currency,
    quote_currency,
    fixing_date,
    rate_type,
    rate,
    source_provider,
    approval_status,
    published_at
)
```

Hợp đồng danh mục phải xác định một hoặc nhiều bản ghi theo cặp/loại/kỳ nhưng **chỉ đúng một bản ghi được phép sử dụng** sau khi chốt version. Cần có:

- Tỷ giá `> 0`, không `NULL`, hướng quote rõ.
- Danh mục mã tiền hợp lệ theo thời điểm.
- Rate `APPROVED` và provenance đáng tin; không chọn rate nháp.
- `fixing_date` được tính theo **lịch nghiệp vụ và timezone quy định**; không mặc nhiên bằng `DATE(ingested_at)`.
- Cơ chế khóa kỳ hoặc version khi tài chính đã chốt; sửa rate lịch sử phải có phiên bản và quy trình restatement.
- Metadata **reference readiness**/manifest: bảng có vài dòng không chứng minh cặp tỷ giá cần dùng đã đầy đủ.

### 6.3. Sơ đồ hai tuyến chuyển đổi

```mermaid
flowchart TD
    A["Raw value + raw unit/currency + context"] --> B{"Parse số, trường và scope đủ?"}
    B -->|Không| C["Rule parse/completeness FAIL; conversion U"]
    B -->|Có| D{"Loại dữ liệu là đo lường hay tiền?"}
    D -->|Đơn vị đo| E["Tra metric policy + dimension + version"]
    D -->|Tiền tệ| F["Tra currency code + FX policy + fixing date"]
    E --> G{"Catalog sẵn sàng và công thức duy nhất?"}
    F --> H{"Rate set đúng pair/date/type đã sẵn sàng?"}
    G -->|Không| I["INSUFFICIENT_DATA + recheck"]
    H -->|Không| I
    G -->|Có, unit bị cấm/sai dimension| J["FAIL validity rule"]
    H -->|Có, currency không được phép| J
    G -->|Có, hợp lệ| K["Decimal/rational conversion"]
    H -->|Có, hợp lệ| L["BigDecimal FX * rate"]
    K --> M["Round theo policy + kiểm precision"]
    L --> M
    M --> N["Lưu raw + normalized + lineage"]
    N --> O["Reconcile, metrics, monitoring, publish"]
```

**Một lưu ý quan trọng:** khi rate set đã sẵn sàng nhưng **thiếu rate của cặp bắt buộc**, đó có thể là `FAIL` của **rule coverage danh mục tỷ giá**, trong khi bản ghi cần chuyển đổi có thể nhận `INSUFFICIENT_DATA` của **rule conversion**. Phân tách hai rule để không quy trách nhiệm nhầm cho bản ghi nguồn.

## 7. Các trạng thái kết quả và lý do lỗi

Để phân loại rõ, dùng kết quả **theo từng rule**:

| Rule hoặc tình huống | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `MEASUREMENT_UNIT_ALLOWED` | Unit có trong code set và đúng dimension. | Unit bị cấm hoặc dimension sai **khi catalog đã đủ**. | Catalog chưa được xác minh/thiếu ngữ cảnh để chọn dimension. | Metric không có đơn vị theo chính sách. |
| `MEASUREMENT_CONVERSION` | Công thức phù hợp được áp, output tính và làm tròn đúng. | Giá trị có chứng cứ cho thấy công thức sai/precision không đáp ứng rule. | Raw không parse, thiếu unit, thiếu catalog/transform, hệ thống chưa chạy được. | Không cần chuyển đổi nếu rule xác định ngoài phạm vi. |
| `CURRENCY_CODE_ALLOWED` | Mã tiền được phép cho nguồn/loại giao dịch. | Mã ngoài tập **đã duyệt**. | Catalog chưa sẵn sàng hoặc currency gốc không biết. | Trường này không phải tiền tệ. |
| `FX_RATE_COVERAGE` | Rate bắt buộc có, đúng cặp/ngày/loại, approved. | Sau deadline và manifest đầy đủ vẫn thiếu rate bắt buộc hoặc rate không hợp lệ. | Chưa đến hạn, chưa đủ tham chiếu. | Đơn gốc đã cùng tiền đích nếu chính sách không cần rate. |
| `FX_CONVERSION` | Giá trị quy đổi theo rate và rounding policy đã xác minh. | Kết quả tính sai sau khi có đủ inputs/rule. | Thiếu rate hoặc đầu vào cần thiết. | Loại bản ghi miễn quy đổi theo hợp đồng. |

**Đừng gán `PASS` conversion chỉ vì code không throw exception**. Kết quả có thể đã bị nhân nhầm chiều tỷ giá, dùng rate sai ngày, sai scale hoặc ghi sai target. Ngược lại, **job timeout** là `execution_status = FAILED`, không phải bản ghi nguồn `FAIL` chắc chắn.

### 7.1. Các lý do chẩn đoán hữu ích

- `RAW_NUMBER_PARSE_ERROR`: kiểu số không parse được theo schema.
- `RAW_UNIT_MISSING`: không có unit khi metric đòi unit.
- `UNKNOWN_UNIT_CODE`: mã không thuộc catalog đã xác minh.
- `DIMENSION_MISMATCH`: dùng `G` cho metric chiều dài.
- `AMBIGUOUS_UNIT_ALIAS`: alias có nhiều nghĩa hoặc chưa được duyệt.
- `UNIT_TRANSFORM_NOT_READY`: chưa có công thức tham chiếu đủ tin cậy.
- `RAW_CURRENCY_MISSING`, `UNAPPROVED_CURRENCY`.
- `FX_PAIR_OR_FIXING_DATE_MISSING`: chưa biết cặp/kỳ cần tra.
- `FX_REFERENCE_NOT_READY`, `FX_RATE_MISSING`, `FX_RATE_NOT_APPROVED`.
- `INPUT_PRECISION_EXCEEDED`, `ROUNDING_POLICY_MISSING`.
- `NORMALIZED_VALUE_MISMATCH`: kết quả tái tính khác output đã lưu.

Các reason code có thể đi cùng `source_system`, `policy_version`, `run_id`, `raw_row_id`, thời điểm và owner để tìm đúng nguyên nhân upstream.

### 7.2. Không biến thiếu tham chiếu thành giá trị giả

Khi chưa biết tỷ giá hợp lệ, **không**:

- Tự đặt `rate = 1` cho USD → VND.
- Dùng tỷ giá mới nhất bất kể giao dịch lịch sử.
- Giữ nguyên số `49.99` rồi đổi nhãn đơn vị thành VND.
- Ghi kết quả `0` VND vì rate `NULL`.
- Loại bản ghi khỏi dashboard mà không để lại số lượng bị loại.

Thay vào đó: giữ raw, tạo kết quả `INSUFFICIENT_DATA` cho conversion, quản lý mức độ chờ và chỉ xuất bản số tiền có bằng chứng theo policy. Nếu báo cáo chấp nhận kết quả tạm thời thì phải gắn nhãn **provisional**, không trình bày như số đã chốt.

## 8. Data profiling trước và sau chuẩn hóa

Profiling giúp biết liệu dữ liệu có thể chuyển đổi, nhóm nào có tỷ lệ lỗi cao và có thay đổi bất thường sau một phiên bản policy.

| Đối tượng đo | Metric quan trọng | Vì sao cần |
| --- | --- | --- |
| **Raw input** | Received rows, number parse failures, missing unit/currency, unknown code. | Không mất mẫu số đầu vào vì loại lỗi parse. |
| **Phân phối unit** | `COUNT` theo nguồn, metric, raw unit, dimension. | Phát hiện nguồn đổi `KG` sang `G`, alias lạ hoặc trộn dimension. |
| **Giá trị nguồn** | Min/max, quantiles theo unit và dimension, các giá trị âm/0. | Khác đơn vị có thể làm giá trị trông cực đoan; cần biết rule ngữ nghĩa. |
| **Converted values** | Min/max/quantiles sau đổi, giá trị outlier theo canonical unit. | Nhận diện lỗi nhân hệ số 1.000 hoặc 100. |
| **FX** | Pair/date/type/rate version, rate missing, rate stale, rate change. | Phát hiện dùng nhầm kỳ hoặc tỷ giá không chốt. |
| **Lineage** | Tỷ lệ output có raw + transform version + applied rate. | Bảo đảm tái lập và audit. |
| **Reconciliation** | Chênh lệch khi tính lại, tỷ lệ vượt tolerance. | Đo tính chính xác của kết quả chuyển đổi. |
| **Coverage** | `PASS/FAIL/U/N/A` trên tập cần chuyển đổi. | Không coi chờ rate hoặc lỗi chuyển kiểu là đạt. |

### 8.1. Hai ví dụ anomaly có thể đánh lừa

Nếu phần lớn kho gửi trọng lượng bằng `KG` còn một kho đổi sang `G`, giá trị raw của kho đó đột ngột lớn gấp 1.000. Đây **không nhất thiết là lỗi thực tế**; trước khi phát hiện anomaly về trọng lượng, nên chuẩn hóa đúng unit.

Ngược lại, nếu producer ghi `1250` nhưng nhãn là `KG` thay vì `G`, phép đổi kỹ thuật `KG -> KG` vẫn chạy thành công, trong khi trọng lượng có thể sai 1.000 lần. Cần kiểm quy cách sản phẩm, cân thực tế hoặc nguồn chuẩn để xác nhận **accuracy**; không thể chữa bằng bảng đổi đơn vị.

### 8.2. Kiểm số lượng nguồn kỳ vọng

Giả sử manifest nguồn báo có 10.000 sản phẩm cần có trọng lượng, pipeline chỉ nhận được 9.500. Trong 9.500 dòng nhận:

- `PASS = 8.700` chuyển đổi.
- `FAIL = 250` vi phạm unit/dimension/precision đã xác nhận.
- `INSUFFICIENT_DATA = 450` chưa đủ tham chiếu hoặc parse.
- `NOT_APPLICABLE = 100` sản phẩm không cần trọng lượng theo policy.

```text
arrival_coverage = 9,500 / 10,000 = 95.00%
conversion_candidates = 8,700 + 250 + 450 = 9,400
decided = 8,700 + 250 = 8,950
decision_coverage = 8,950 / 9,400 ≈ 95.21%
pass_share_among_decided = 8,700 / 8,950 ≈ 97.21%
confirmed_failure_share_candidates = 250 / 9,400 ≈ 2.66%
```

Không được tuyên bố “97,21% dữ liệu toàn nguồn đã chuẩn hóa thành công”: 500 dòng chưa tới, 450 chưa đủ cơ sở và 100 ngoài phạm vi rule. Nếu manifest không có, chỉ báo số đã nhận và nêu rõ **không biết coverage nguồn**.

## 9. PostgreSQL: chuyển đổi đơn vị đo có kiểm dimension

Thiết kế giả định dùng **typed staging**: quá trình parse đã lưu `raw_numeric` dạng `NUMERIC` nếu đọc được, đồng thời giữ chuỗi gốc tại raw landing. Những dòng không parse được **vẫn có bản ghi staging**, với `parse_status = PARSE_ERROR`; không được xóa trước khi tính KPI.

```text
stg_measurements(
    run_id text,
    raw_row_id text,
    source_system text,
    metric_code text,
    raw_numeric numeric,
    raw_unit_code text,
    observed_at timestamptz,
    parse_status text
)

dq_metric_policies(
    policy_version text,
    metric_code text,
    expected_dimension text,
    canonical_unit_code text,
    is_unit_required boolean
)

ref_unit_transforms(
    catalog_version text,
    unit_code text,
    dimension_code text,
    canonical_unit_code text,
    factor_numerator numeric,
    factor_denominator numeric,
    offset_numerator numeric,
    valid_from timestamptz,
    valid_to timestamptz,
    approval_status text
)

dq_unit_catalog_readiness(
    run_id text,
    catalog_version text,
    reference_complete boolean
)
```

**Bắt buộc:** policy một dòng cho mỗi `(policy_version,metric_code)`; catalog chỉ có **một phép đổi approved** cho từng `catalog_version + unit_code + canonical_unit_code + thời điểm`, không chồng hiệu lực; readiness một dòng cho `(run_id,catalog_version)`. Nếu nhiều dòng tham chiếu trùng, `JOIN` có thể nhân số dòng và làm sai KPI.

### 9.1. Profiling raw unit theo metric

```sql
SELECT
    source_system,
    metric_code,
    raw_unit_code,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (WHERE parse_status = 'PARSE_ERROR')
        AS parse_error_rows,
    COUNT(*) FILTER (
        WHERE raw_numeric IS NULL
    ) AS missing_or_unparsed_numeric_rows,
    MIN(raw_numeric) AS min_known_numeric,
    MAX(raw_numeric) AS max_known_numeric
FROM stg_measurements
WHERE run_id = :run_id
GROUP BY source_system, metric_code, raw_unit_code
ORDER BY source_system, metric_code, raw_unit_code;
```

`MIN/MAX` của raw value **chỉ nên so trong cùng unit và metric**. Không lấy trung bình 1.250 `G` và 1,25 `KG` rồi nói một kiện nặng 625,625 “đơn vị”.

### 9.2. Kiểm catalog có dữ liệu mẫu

Các phép đổi minh họa:

| Metric | Unit nguồn | Dimension | Unit chuẩn | Numerator | Denominator | Offset numerator |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `PACKAGE_WEIGHT` | `G` | `MASS` | `KG` | 1 | 1000 | 0 |
| `PACKAGE_WEIGHT` | `KG` | `MASS` | `KG` | 1 | 1 | 0 |
| `PARCEL_LENGTH` | `CM` | `LENGTH` | `M` | 1 | 100 | 0 |
| `PARCEL_LENGTH` | `M` | `LENGTH` | `M` | 1 | 1 | 0 |
| `STORAGE_TEMPERATURE` | `DEG_F` | `TEMPERATURE_ABSOLUTE` | `DEG_C` | 5 | 9 | -160 |
| `STORAGE_TEMPERATURE` | `DEG_C` | `TEMPERATURE_ABSOLUTE` | `DEG_C` | 1 | 1 | 0 |

**Lưu ý:** bảng tham chiếu `ref_unit_transforms` không nhất thiết chứa `metric_code`, vì công thức thuộc về unit và dimension; `dq_metric_policies` quyết định **metric được phép dùng dimension và canonical unit nào**. Bảng trong tài liệu chỉ minh họa cách các metric sẽ áp dụng phép đổi.

### 9.3. Phân loại và tính giá trị chuẩn

```sql
WITH assessed AS (
    SELECT
        m.run_id,
        m.raw_row_id,
        m.source_system,
        m.metric_code,
        m.raw_numeric,
        m.raw_unit_code,
        m.observed_at,
        p.expected_dimension,
        p.canonical_unit_code,
        u.dimension_code AS observed_unit_dimension,
        u.factor_numerator,
        u.factor_denominator,
        u.offset_numerator,
        CASE
            WHEN m.parse_status IS DISTINCT FROM 'PARSED'
              OR m.raw_numeric IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN p.metric_code IS NULL
              OR m.observed_at IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN p.is_unit_required IS FALSE
             AND (
                 m.raw_unit_code IS NULL
                 OR BTRIM(m.raw_unit_code) = ''
             ) THEN 'NOT_APPLICABLE'
            WHEN m.raw_unit_code IS NULL
              OR BTRIM(m.raw_unit_code) = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN u.unit_code IS NULL
                THEN 'FAIL'
            WHEN u.dimension_code <> p.expected_dimension
                THEN 'FAIL'
            WHEN u.factor_denominator IS NULL
              OR u.factor_denominator <= 0
              OR u.factor_numerator IS NULL
              OR u.offset_numerator IS NULL
              OR u.canonical_unit_code <> p.canonical_unit_code
                THEN 'INSUFFICIENT_DATA'
            ELSE 'PASS'
        END AS unit_conversion_outcome
    FROM stg_measurements AS m
    LEFT JOIN dq_metric_policies AS p
      ON p.policy_version = :policy_version
     AND p.metric_code = m.metric_code
    LEFT JOIN dq_unit_catalog_readiness AS r
      ON r.run_id = m.run_id
     AND r.catalog_version = :catalog_version
    LEFT JOIN ref_unit_transforms AS u
      ON u.catalog_version = :catalog_version
     AND u.unit_code = m.raw_unit_code
     AND u.canonical_unit_code = p.canonical_unit_code
     AND m.observed_at >= u.valid_from
     AND (u.valid_to IS NULL OR m.observed_at < u.valid_to)
     AND u.approval_status = 'APPROVED'
    WHERE m.run_id = :run_id
)
SELECT
    run_id,
    raw_row_id,
    source_system,
    metric_code,
    raw_numeric,
    raw_unit_code,
    canonical_unit_code,
    unit_conversion_outcome,
    CASE
        WHEN unit_conversion_outcome = 'PASS'
            THEN (
                raw_numeric * factor_numerator + offset_numerator
            ) / factor_denominator
        ELSE NULL
    END AS canonical_numeric_unrounded
FROM assessed
ORDER BY source_system, raw_row_id;
```

**Đọc kết quả đúng:**

- `PASS` chỉ khi phép đổi nằm trong catalog đã duyệt và dimension/đích phù hợp; **không** chứng minh raw quantity chính xác thực tế.
- Khi `raw_unit_code` không có trong catalog **đã xác minh đầy đủ** cho policy hiện hành, ví dụ phân loại `FAIL` unit-validity. Nếu catalog chưa sẵn sàng, trả `INSUFFICIENT_DATA`.
- Khi unit có code nhưng sai dimension (ví dụ `KG` cho `PARCEL_LENGTH`), trả `FAIL` nếu có thể tra được unit và dimension.
- Với metric tuyên bố unit không bắt buộc và raw unit rỗng, ví dụ gắn `NOT_APPLICABLE` cho conversion; **nếu raw unit có mặt**, vẫn kiểm nó theo rule.
- `raw_numeric IS NULL` có thể đồng thời khiến **rule completeness/parse FAIL**, trong khi rule conversion này `INSUFFICIENT_DATA`.
- Query không tự làm tròn output; bước sau phải áp policy `scale`, `rounding_mode`, kiểm giới hạn kiểu đích. Không được mặc định mọi metric cùng scale.

**Giới hạn mô hình tham chiếu:** do phép JOIN tìm `u` theo **đơn vị đích**, một unit có công thức nhưng **chỉ tới đích khác** cũng sẽ không join được, dẫn đến `FAIL` “unit không được phép” trong ví dụ. Production nên tra mã unit và dimension **độc lập** với bảng biến đổi cặp unit để phân biệt `UNKNOWN_UNIT_CODE` với `TRANSFORM_TO_TARGET_NOT_READY`; đây là hai nguyên nhân và hai rule khác nhau. Cần có constraint chống duplicate/overlap và không dùng bảng code set đang nạp dở làm bằng chứng loại mã.

### 9.4. Đối chiếu kết quả đã lưu với phép tính tái lập

Giả sử bảng `normalized_measurements` lưu `canonical_numeric`, `policy_version`, `catalog_version`, `raw_row_id` và `run_id`. Sau khi tái tính phép đổi bằng chính sách đúng phiên bản, so:

```sql
-- "recalculated" là CTE/kết quả đã xác minh từ mục 9.3,
-- chỉ chứa các row có conversion outcome PASS.
SELECT
    n.run_id,
    n.raw_row_id,
    n.canonical_numeric,
    c.canonical_numeric_unrounded
FROM normalized_measurements AS n
JOIN recalculated AS c
  ON c.run_id = n.run_id
 AND c.raw_row_id = n.raw_row_id
WHERE n.policy_version = :policy_version
  AND n.catalog_version = :catalog_version
  AND ABS(
      n.canonical_numeric - c.canonical_numeric_unrounded
  ) > :approved_tolerance;
```

Đây là **khung SQL minh họa**, không phải truy vấn tự chạy độc lập vì `recalculated` phải được định nghĩa từ kết quả đánh giá cùng version và quy tắc làm tròn. Nếu output đã làm tròn, phải làm tròn `c.canonical_numeric_unrounded` ở **đúng giai đoạn và scale** trước khi so; `:approved_tolerance` phải không âm và do owner chấp thuận. Không tự đặt tolerance lớn để che lỗi.

## 10. PostgreSQL: chuyển tiền tệ với cặp tỷ giá và ngày fixing

Giả sử dữ liệu đã parse thành số thập phân:

```text
stg_amounts(
    run_id text,
    raw_row_id text,
    source_system text,
    raw_amount numeric,
    source_currency text,
    fx_fixing_date date,
    parse_status text,
    amount_kind text
)

ref_fx_rates(
    rate_set_version text,
    base_currency text,
    quote_currency text,
    fixing_date date,
    rate_type text,
    rate numeric,
    approval_status text
)

dq_fx_pair_readiness(
    run_id text,
    rate_set_version text,
    base_currency text,
    quote_currency text,
    fixing_date date,
    rate_type text,
    reference_complete boolean
)
```

**Hợp đồng ví dụ:** chỉ nhận `USD` hoặc `VND` cho tập dữ liệu đang xét; đích báo cáo là `VND`, `rate_type = REPORTING`, `rate_set_version` đã phê duyệt, fixing date đã được nguồn policy xác định. Quy tắc ví dụ: `USD` tối đa 2 chữ số thập phân và `VND` là số nguyên đồng; số tiền có dấu chỉ được chấp nhận theo **`amount_kind`** (ví dụ refund) trong rule riêng.

**Bảng mã tiền đầy đủ** phải được quản trị riêng: điều kiện `source_currency IN ('USD','VND')` chỉ là tập mã cho phép của bài tập, không phải danh sách mọi đồng tiền.

### 10.1. Kiểm tiền tệ, rate readiness và tính tiền VND

```sql
WITH assessed AS (
    SELECT
        a.run_id,
        a.raw_row_id,
        a.source_system,
        a.raw_amount,
        a.source_currency,
        a.fx_fixing_date,
        a.amount_kind,
        f.rate,
        f.approval_status,
        CASE
            WHEN a.parse_status IS DISTINCT FROM 'PARSED'
              OR a.raw_amount IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN a.source_currency IS NULL
              OR a.source_currency = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN a.source_currency NOT IN ('USD', 'VND')
                THEN 'FAIL'
            WHEN a.source_currency = 'USD'
             AND a.raw_amount <> ROUND(a.raw_amount, 2)
                THEN 'FAIL'
            WHEN a.source_currency = 'VND'
             AND a.raw_amount <> ROUND(a.raw_amount, 0)
                THEN 'FAIL'
            WHEN a.source_currency = 'VND'
                THEN 'PASS'
            WHEN a.fx_fixing_date IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN f.rate IS NULL
              OR f.approval_status IS DISTINCT FROM 'APPROVED'
                THEN 'INSUFFICIENT_DATA'
            WHEN f.rate <= 0
                THEN 'INSUFFICIENT_DATA'
            ELSE 'PASS'
        END AS fx_conversion_outcome
    FROM stg_amounts AS a
    LEFT JOIN dq_fx_pair_readiness AS r
      ON r.run_id = a.run_id
     AND r.rate_set_version = :rate_set_version
     AND r.base_currency = a.source_currency
     AND r.quote_currency = 'VND'
     AND r.fixing_date = a.fx_fixing_date
     AND r.rate_type = 'REPORTING'
    LEFT JOIN ref_fx_rates AS f
      ON f.rate_set_version = :rate_set_version
     AND f.base_currency = a.source_currency
     AND f.quote_currency = 'VND'
     AND f.fixing_date = a.fx_fixing_date
     AND f.rate_type = 'REPORTING'
    WHERE a.run_id = :run_id
)
SELECT
    run_id,
    raw_row_id,
    source_system,
    source_currency,
    fx_fixing_date,
    raw_amount,
    rate,
    fx_conversion_outcome,
    CASE
        WHEN fx_conversion_outcome <> 'PASS' THEN NULL
        WHEN source_currency = 'VND' THEN raw_amount
        ELSE ROUND(raw_amount * rate, 0)
    END AS reporting_amount_vnd
FROM assessed
ORDER BY source_system, raw_row_id;
```

**Điều cần hiểu:**

1. `ROUND(numeric, 0)` là quy tắc minh họa quy đổi ra **đồng VND nguyên** ở cấp **từng bản ghi**. Nếu policy chọn làm tròn tổng invoice, query phải thay đổi giai đoạn làm tròn và đối soát kết quả.
2. Cột `fx_fixing_date` **phải được xác định trước** bằng ngày nghiệp vụ/timezone và lịch fixing; không dùng `CURRENT_DATE` lúc backfill.
3. Nếu `VND -> VND`, ví dụ cho phép giữ nguyên amount, không cần rate FX. Tuy vậy vẫn kiểm mã tiền và precision của bản gốc.
4. Nếu rate set đã chứng thực đầy đủ nhưng thiếu cặp bắt buộc, phép chuyển đổi gắn `INSUFFICIENT_DATA`; một rule **`FX_RATE_COVERAGE` riêng** phải `FAIL` khi manifest/rate deadline xác nhận thiếu.
5. Nếu rate `<=0`, đó là lỗi **validity của bảng tỷ giá**; rule conversion giữ `INSUFFICIENT_DATA` để không tạo giá trị giả. Phải giám sát nguồn tham chiếu như giám sát dữ liệu chính.
6. Đơn có số tiền âm có thể là refund hợp lệ hoặc tổng đơn không hợp lệ; query **không kiểm sign theo `amount_kind`**. Cần rule bổ sung để tránh gán `PASS` nghiệp vụ cho số tiền sai.
7. Tỷ giá `APPROVED` có thể bị sửa giữa lần chạy nếu rate set không khóa phiên bản; dùng immutable/versioned reference snapshot, hoặc cơ chế snapshot isolation phù hợp.
8. `LEFT JOIN` giả định **một rate** trên `(rate_set_version,base_currency,quote_currency,fixing_date,rate_type)` và một readiness cùng key. Nếu trùng, kết quả bị nhân; phải enforce uniqueness và báo lỗi catalog.

**Không sử dụng trực tiếp query cho ghi sổ tài chính nếu chưa có chính sách và kiểm thử được phê duyệt.** Nó minh họa cấu trúc DQ và phép tính decimal, không quyết định tỷ giá phải dùng trong một giao dịch thật.

### 10.2. Đối chiếu chính sách tỷ giá và rounding

Giả sử kết quả đã lưu trong `normalized_amounts` với `rate_set_version`, `fx_fixing_date`, `source_currency`, `target_currency`, `rate`, `raw_amount`, `reporting_amount_vnd`, `rounding_mode`.

Những lỗi cần phát hiện bằng rule riêng:

- `target_currency <> 'VND'` dù field gọi `reporting_amount_vnd`.
- `fx_fixing_date` của output khác ngày fixing của policy nguồn.
- `rate_set_version` thiếu hoặc không bằng version đã chốt.
- `rate` không khớp bản tham chiếu `APPROVED` của **cùng pair/date/type**.
- `reporting_amount_vnd` khác kết quả tái tính **theo cùng rounding stage**.
- Một bản ghi được **chuyển đổi lần hai** vì pipeline dùng output VND làm input USD.
- Một rate `VND/USD` bị dùng như `USD/VND`, khiến số liệu lệch nhiều bậc.

Các kiểm tra này đo **accuracy/consistency** của phép chuyển đổi, không thay thế kiểm completeness nguồn hay xác minh chứng từ gốc.

## 11. Java 17: chuẩn hóa lượng đo bằng `BigDecimal`

Ví dụ Java 17 sử dụng hệ số hữu tỉ/affine, kiểm dimension và readiness. Chính sách đầu ra giữ 3 chữ số thập phân để minh họa; thực tế phải thay bằng scale theo metric.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.Objects;

public final class MeasurementStandardizer {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Input(
        String metricCode,
        BigDecimal rawValue,
        String rawUnit
    ) {}

    public record Policy(
        String metricCode,
        String expectedDimension,
        String canonicalUnit,
        boolean unitRequired,
        int outputScale
    ) {}

    public record Transform(
        String unitCode,
        String dimension,
        String canonicalUnit,
        BigDecimal numerator,
        BigDecimal denominator,
        BigDecimal offsetNumerator,
        boolean approved
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        BigDecimal canonicalValue,
        String canonicalUnit
    ) {}

    public static Result convert(
        Input input,
        Policy policy,
        Transform transform,
        boolean catalogReady
    ) {
        Objects.requireNonNull(input, "input");
        if (input.rawValue() == null) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "RAW_VALUE_MISSING_OR_UNPARSED", null, null
            );
        }
        if (policy == null
                || !Objects.equals(input.metricCode(),
                                   policy.metricCode())
                || policy.outputScale() < 0) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "METRIC_POLICY_NOT_READY", null, null
            );
        }
        if (blank(input.rawUnit()) && !policy.unitRequired()) {
            return result(
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_UNIT_ABSENT", null, null
            );
        }
        if (blank(input.rawUnit())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "REQUIRED_UNIT_MISSING", null, null
            );
        }
        if (!catalogReady) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "UNIT_CATALOG_NOT_READY", null, null
            );
        }
        if (transform == null) {
            return result(
                Outcome.FAIL,
                "UNKNOWN_OR_UNAPPROVED_UNIT_FOR_POLICY", null, null
            );
        }
        if (!transform.approved()) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "UNIT_TRANSFORM_NOT_APPROVED", null, null
            );
        }
        if (!Objects.equals(input.rawUnit(), transform.unitCode())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "TRANSFORM_SOURCE_MISMATCH", null, null
            );
        }
        if (!Objects.equals(policy.expectedDimension(),
                            transform.dimension())) {
            return result(
                Outcome.FAIL,
                "DIMENSION_MISMATCH", null, null
            );
        }
        if (!Objects.equals(policy.canonicalUnit(),
                            transform.canonicalUnit())
                || transform.numerator() == null
                || transform.denominator() == null
                || transform.offsetNumerator() == null
                || transform.denominator().signum() <= 0) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "TRANSFORM_NOT_USABLE", null, null
            );
        }

        BigDecimal transformed = input.rawValue()
            .multiply(transform.numerator())
            .add(transform.offsetNumerator())
            .divide(transform.denominator(), MathContext.DECIMAL128);

        BigDecimal rounded = transformed.setScale(
            policy.outputScale(), RoundingMode.HALF_UP
        );
        return result(
            Outcome.PASS,
            "CONVERTED_WITH_APPROVED_TRANSFORM",
            rounded,
            policy.canonicalUnit()
        );
    }

    private static Result result(
        Outcome outcome, String reason,
        BigDecimal value, String unit
    ) {
        return new Result(outcome, reason, value, unit);
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 11.1. Thử đầu vào và công thức

| Input | Policy/transform | Kết quả |
| --- | --- | --- |
| `1250 G` | MASS → KG, `(1250*1+0)/1000` | `1.250 KG`. |
| `1.25 KG` | MASS → KG, `(1.25*1+0)/1` | `1.250 KG`. |
| `98.6 DEG_F` | TEMPERATURE_ABSOLUTE → DEG_C, `(98.6*5-160)/9` | `37.000 DEG_C`. |
| `12 CM` | LENGTH → M, `12/100` | `0.120 M`. |
| `1250 G` cho metric `PARCEL_LENGTH` | Dimension mismatch | `FAIL` của unit-dimension. |
| `LB?` chưa được duyệt, catalog chưa ready | Thiếu tham chiếu | `INSUFFICIENT_DATA`. |
| Raw unit `NULL`, metric bắt buộc có unit | Thiếu khóa đơn vị | `INSUFFICIENT_DATA` conversion; completeness riêng `FAIL`. |

**Giới hạn:** phiên bản, thời điểm hiệu lực, scope nguồn và alias chưa nằm trong record của ví dụ; caller phải chọn đúng `Policy`/`Transform` từ catalog version đã xác minh. `MathContext.DECIMAL128` là chính sách tính trung gian minh họa, không thay thế yêu cầu precision chính thức của bài toán. Tính tiền không dùng phép đổi nhiệt độ.

### 11.2. Test tự động cần có

- Phân biệt `DEG_F` của **nhiệt độ tuyệt đối** và **temperature difference**; kiểm 32°F = 0°C, 212°F = 100°C.
- Phát hiện `KG -> M` không có chuyển đổi trực tiếp.
- Kiểm `g -> kg` với 0, số âm nếu metric cho phép, số rất lớn và rất nhỏ.
- Kiểm `transform.denominator=0` không được phép.
- Kiểm hai transform chồng hiệu lực/không duy nhất phải bị chặn ở tầng catalog.
- Kiểm kết quả cùng phiên bản được tái lập khi chạy lại; không vô tình dùng catalog mới hơn.
- Đối chiếu phép đổi vòng `G -> KG -> G` trong tolerance có lý do, nhưng không dùng round-trip làm bằng chứng tuyệt đối vì rounding có thể mất thông tin.

## 12. Java 17: chuyển đổi FX theo ngày và quy tắc làm tròn

Đoạn Java sau kiểm trường đầu vào đã parse bằng `BigDecimal`. Tham số `FxRate` phải là **cặp trực tiếp** đã được chọn đúng fixing date, rate type và version; `referenceReady` phải có chứng cứ độc lập.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.Objects;

public final class ReportingCurrencyConverter {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record MoneyInput(
        String rawRowId,
        BigDecimal amount,
        String sourceCurrency,
        LocalDate fixingDate
    ) {}

    public record FxRate(
        String baseCurrency,
        String quoteCurrency,
        LocalDate fixingDate,
        String rateType,
        BigDecimal quotePerOneBase,
        boolean approved
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        BigDecimal amountVnd,
        BigDecimal appliedRate
    ) {}

    public static Result convertToVnd(
        MoneyInput money,
        FxRate rate,
        boolean referenceReady
    ) {
        Objects.requireNonNull(money, "money");
        if (money.amount() == null
                || money.sourceCurrency() == null) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "AMOUNT_OR_CURRENCY_MISSING", null, null
            );
        }

        // Bài tập minh họa chỉ cho phép USD/VND.
        if (!"USD".equals(money.sourceCurrency())
                && !"VND".equals(money.sourceCurrency())) {
            return new Result(
                Outcome.FAIL, "CURRENCY_NOT_PERMITTED", null, null
            );
        }
        int inputScale =
            "USD".equals(money.sourceCurrency()) ? 2 : 0;
        try {
            money.amount().setScale(
                inputScale, RoundingMode.UNNECESSARY
            );
        } catch (ArithmeticException ex) {
            return new Result(
                Outcome.FAIL, "INPUT_PRECISION_EXCEEDED", null, null
            );
        }

        if ("VND".equals(money.sourceCurrency())) {
            return new Result(
                Outcome.PASS, "ALREADY_TARGET_CURRENCY",
                money.amount().setScale(0), BigDecimal.ONE
            );
        }

        if (money.fixingDate() == null
                || !referenceReady
                || rate == null
                || !rate.approved()
                || rate.quotePerOneBase() == null) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "FX_REFERENCE_NOT_READY", null, null
            );
        }
        if (!"USD".equals(rate.baseCurrency())
                || !"VND".equals(rate.quoteCurrency())
                || !"REPORTING".equals(rate.rateType())
                || !Objects.equals(money.fixingDate(),
                                   rate.fixingDate())
                || rate.quotePerOneBase().signum() <= 0) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "FX_RATE_SCOPE_OR_VALIDITY_MISMATCH", null, null
            );
        }

        BigDecimal converted = money.amount()
            .multiply(rate.quotePerOneBase())
            .setScale(0, RoundingMode.HALF_UP);
        return new Result(
            Outcome.PASS, "CONVERTED_WITH_APPROVED_RATE",
            converted, rate.quotePerOneBase()
        );
    }
}
```

**Test ví dụ:** `49.99 USD` với rate `25000` VND/USD (rate giả định, fixing date khớp) trả `1,249,750 VND`. `49.999 USD` trả `FAIL` precision, không tự làm tròn thành 50.00. Nếu rate reference chưa ready, kết quả là `INSUFFICIENT_DATA`, không được xuất giá trị 0 VND.

**Giới hạn Java:**

- Lớp chưa quản trị `rate_set_version`, provider, timestamp/chứng cứ nguồn; tầng lựa chọn rate bắt buộc phải quản lý và xác thực trước khi gọi.
- `sourceCurrency` là mã đã chuẩn hóa; alias/locale/format parse từ raw nằm ở rule khác.
- Với `VND -> VND`, nhánh `BigDecimal.ONE` là **hệ số định danh**, không phải rate thị trường.
- `HALF_UP` và scale 0 là **chính sách minh họa**; thực tế có thể cần cách làm tròn khác hoặc làm tròn tại cấp invoice.
- Dấu âm cần rule nghiệp vụ theo `amount_kind`; phương thức không tự nhận định refund hợp lệ.
- Không được tin `referenceReady=true` nếu chưa có manifest, fixing date và rate source/version đáng tin; khi không thể xác minh, giữ `INSUFFICIENT_DATA`.
- Không dùng `Double.parseDouble`, không đổi `BigDecimal` sang `double` trước khi nhân rate, không lấy tỷ giá từ thời điểm hiện tại cho dữ liệu lịch sử.

## 13. Phát hiện lỗi chuyển đổi và đối soát theo nhiều chiều chất lượng

### 13.1. Phát hiện hệ số sai, sai chiều và chuyển đổi hai lần

| Hiện tượng | Ví dụ | Biện pháp |
| --- | --- | --- |
| **Sai hệ số 1.000** | `1250 G` thành `1250 KG`. | Tái tính theo catalog; quy tắc phạm vi bất thường theo metric. |
| **Sai dimension** | `250 CM2` đổi thành `2.5 M2` bằng hệ số chiều dài. | Unit dictionary và dimension check. |
| **Quên offset** | `98.6 DEG_F` × `5/9` → khoảng 54,78°C. | Test điểm chuẩn 32°F/212°F, công thức affine. |
| **Đổi nhầm chiều FX** | Dùng `25000 USD/VND` như `25000 VND/USD`. | Bắt buộc cặp `base/quote` và đơn vị rate. |
| **Dùng rate sai ngày** | Giao dịch tháng trước dùng rate hôm nay. | Fixing date, rate set version, policy-as-of. |
| **Double conversion** | Số đã là VND bị nhân lại rate USD→VND. | Cột target currency rõ ràng, idempotent transform và lineage. |
| **Rounding khác hệ thống** | Tổng theo line khác tổng sau khi gộp invoice. | Quy định rounding stage, reconciliation và phân bổ chênh lệch. |
| **Thiếu rate nhưng kết quả bằng 0** | Dùng `COALESCE(rate,0)` để nhân. | U + alert coverage danh mục, không tạo số giả. |
| **Source unit mislabeled** | Trọng lượng thực tế là g nhưng nhãn `KG`. | Đối soát SKU/cân thực tế, anomaly sau chuẩn hóa. |

**Không có phép tính số học nào xác nhận được raw data là sự thật** khi nhãn nguồn sai. Conversion formula kiểm **đúng phép biến đổi**, accuracy nghiệp vụ cần chứng từ độc lập.

### 13.2. Cận kết quả khi còn dữ liệu chưa xác định

Với `P` bản ghi PASS, `F` FAIL đã xác nhận, `U` chưa đủ bằng chứng và `A` ngoài phạm vi:

```text
candidates = P + F + U
decided = P + F
decision_coverage = decided / candidates
pass_share_decided = P / decided
confirmed_failure_lower_bound = F / candidates
possible_failure_upper_bound = (F + U) / candidates
```

Các tỷ lệ chỉ có nghĩa khi mẫu số dương; dùng `NULLIF(...,0)` trong SQL. Hai cận chỉ là **kịch bản bảo thủ trên tập ứng viên**, không phải khoảng tin cậy thống kê hay con số lỗi toàn bộ nguồn. Nếu một `U` hóa ra `NOT_APPLICABLE`, mẫu số phải được tính lại.

### 13.3. Chỉ số chất lượng danh mục tham chiếu

Catalog cũng là dữ liệu cần đánh giá:

- Số mã unit/currency không được duyệt mà vẫn được sử dụng.
- Số phép đổi có denominator bằng 0, thiếu factor hoặc sai dimension.
- Số công thức **chồng thời gian hiệu lực** hoặc không có công thức cho unit hợp lệ.
- Số cặp tỷ giá thiếu theo fixing calendar, source và rate type.
- Tỷ lệ rate nháp, rate không có provider, rate bị sửa sau kỳ chốt.
- Số bảng/nhóm đang dùng version policy cũ ngoài phạm vi được phép.
- Độ trễ công bố catalog/rate và số record phải chờ reprocess.

Không thể gọi `FAIL` dữ liệu nguồn nếu chính hệ thống danh mục tham chiếu chưa đủ bằng chứng; nên có rule **quality of reference data** riêng và cảnh báo owner tương ứng.

## 14. Pipeline chuẩn hóa an toàn, có thể chạy lại

```mermaid
flowchart LR
    A["Raw ingest + manifest"] --> B["Parse & profile số/mã gốc"]
    B --> C["Data contract: metric, dimension, currency, kind"]
    C --> D["Catalog units / FX rates + version/readiness"]
    D --> E["Apply Decimal conversion & rounding policy"]
    E --> F{"PASS / FAIL / U / N/A"}
    F -->|PASS| G["Canonical & reporting layer"]
    F -->|FAIL| H["Quarantine + ticket nguồn/chính sách"]
    F -->|INSUFFICIENT| I["Chờ rate/catalog + recheck_at"]
    F -->|N/A| J["Giữ raw + lý do miễn quy đổi"]
    G --> K["Reconciliation, invariants, freshness, metrics"]
    H --> L["Sửa nguyên nhân + replay idempotent"]
    I --> L
    L --> D
    J --> K
```

### 14.1. Ràng buộc để chạy lại (*reproducibility*)

Một phép chuyển đổi có thể tái lập khi **cùng dữ liệu gốc + cùng policy + cùng tham chiếu/version + cùng rounding rule** cho **cùng kết quả**. Để hỗ trợ:

1. Giữ raw value, raw code và mốc nghiệp vụ.
2. Gắn `policy_version`, `unit_catalog_version`/`rate_set_version`, `reference_snapshot`.
3. Ghi `target_unit`/`target_currency`, `scale`, `rounding_mode`, `rounding_stage`.
4. Không sửa rate lịch sử trực tiếp mà không tăng version/ghi nhận restatement.
5. Cập nhật bảng canonical bằng **key idempotent** `run_id + raw_row_id + transformation_version` hoặc khóa nghiệp vụ phù hợp, không chèn trùng mỗi lần retry.
6. Kiểm cả số dòng đầu vào, bị loại, chờ, thành công và số dòng đích; không để “tỷ lệ thành công trên phần còn lại” che mất dữ liệu.

### 14.2. Chênh lệch giữa nguồn và đích cần được xử lý có chủ đích

Nếu có chênh tổng tiền sau làm tròn 1 VND, cần:

- Xác định cách làm tròn đã được phê duyệt ở line/invoice/total.
- Đối chiếu rate/scale/amount_kind trên từng giao dịch.
- Ghi riêng phần **rounding adjustment** theo quy tắc nếu được phép, không âm thầm cộng vào một dòng ngẫu nhiên.
- Khóa kỳ và công bố restatement khi chỉnh báo cáo đã chốt.

Với khối lượng, kiểm có phù hợp với cách thiết bị đo ghi độ phân giải/uncertainty hay không. Nếu cân chỉ chính xác đến 0,1 kg, ghi `1.234567 KG` sau chuẩn hóa không làm độ chính xác thực tế tăng lên; phải phân biệt **precision biểu diễn** với **accuracy đo lường**.

### 14.3. Nhật ký minh họa

```yaml
run_id: "dq-20261210-1600"
raw_row_id: "shipment-00125"
source_system: "WH_A"
metric_code: "PACKAGE_WEIGHT"
raw_value: "1250"
raw_unit_code: "G"
canonical_value: "1.250"
canonical_unit_code: "KG"
rule_id: "PACKAGE_WEIGHT_STANDARDIZATION"
rule_version: "2.0"
unit_catalog_version: "units-v3"
transform: "(raw * 1 + 0) / 1000"
scale: 3
rounding_mode: "HALF_UP"
outcome: "PASS"
reason_code: "CONVERTED_WITH_APPROVED_TRANSFORM"
evaluated_at: "2026-12-10T16:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "warehouse-data"
```

Đây là mẫu **không chứa dữ liệu nhạy cảm**, chỉ để học cách truy vết. Với tỷ giá, bổ sung `base_currency`, `quote_currency`, `fx_fixing_date`, `rate_type`, `applied_rate`, `rate_provider`, `rate_set_version` và `rounding_stage`.

## 15. Các bài thực hành có lời giải

### Bài 1 — Chuyển đơn vị và nhận biết dimension

Giả sử chính sách cần kg, m và °C cho các metric tương ứng. Hãy phân loại:

| Input | Yêu cầu | Đáp án |
| --- | --- | --- |
| `750 G` | KG | `0.750 KG`. |
| `2.5 KG` | KG | `2.500 KG`. |
| `350 CM` | M | `3.500 M`. |
| `2500 CM2` | M2 | `0.2500 M2`, dùng chia 10.000. |
| `32 DEG_F` | DEG_C (nhiệt độ tuyệt đối) | `0 DEG_C`. |
| `9 DEG_F` là **chênh lệch nhiệt độ** | DEG_C difference | `5 DEG_C` difference, **không trừ 32**. |
| `10 KG` | M | **FAIL dimension**. |
| `5 L` | KG, không biết chất/density | **INSUFFICIENT_DATA**; không thể đổi trực tiếp. |

**Giải thích:** phép đổi đúng đòi cả hệ số và loại đại lượng. Nhiệt độ tuyệt đối và độ chênh nhiệt độ cùng ký hiệu gần giống nhưng không dùng cùng offset.

### Bài 2 — Tiền tệ và chiều tỷ giá

Giả sử (chỉ để học) `1 USD = 25,000 VND` và chính sách làm tròn VND về số nguyên đồng:

1. `12.50 USD` → `312,500 VND`.
2. `49.99 USD` → `1,249,750 VND`.
3. `10.015 USD` theo input scale 2 → **FAIL precision**, không tự làm tròn rồi đổi.
4. `20,000 VND` → `20,000 VND` theo phép đồng nhất, không cần rate USD.
5. `12.50 EUR` nhưng rate set chỉ có USD/VND → chưa có cặp được phê duyệt; với catalog currency chưa sẵn sàng thì `INSUFFICIENT_DATA`; nếu policy nguồn chỉ cho USD/VND đã xác minh, **FAIL allowed currency**.

**Câu hỏi:** Có thể dùng `1/25000` làm tỷ giá **mua vào** VND/USD chính thức? **Không tự động.** Phải xem chiều, nguồn, bid/ask, rate type, fixing date và policy.

### Bài 3 — Quy tắc làm tròn theo line hay invoice

Ba dòng mỗi dòng `1.01 USD`, tỷ giá minh họa `25050 VND/USD`, `HALF_UP` về số nguyên VND.

**Đáp án:**

```text
line rounding: 25301 + 25301 + 25301 = 75903 VND
invoice rounding: 3.03 * 25050 = 75901.50 -> 75902 VND
difference = 1 VND
```

Nếu báo cáo A dùng line rounding và B dùng invoice rounding, phải xác minh **hai chính sách** trước khi gọi đây là lỗi. Khi hợp đồng đã chọn một chính sách, chênh lệch do dùng chính sách khác là `FAIL` của rule consistency/accuracy chuyển đổi.

### Bài 4 — Tỷ giá theo thời gian

Giả sử có hai tỷ giá **giả định** của cặp `USD -> VND`:

| Fixing date | Rate | Status |
| --- | ---: | --- |
| 2026-12-09 | 25.000 | APPROVED |
| 2026-12-10 | 25.050 | APPROVED |

Một đơn phát sinh ngày 09/12 nhưng được ingest ngày 10/12. Policy báo cáo dùng **fixing date là ngày giao dịch**.

**Đáp án:** dùng 25.000 của **09/12**, không tự chọn 25.050 chỉ vì ingest ngày 10/12. Nếu rate ngày 09/12 chưa được chốt, giữ `INSUFFICIENT_DATA` conversion và theo dõi readiness; không dùng rate ngày 10/12 để che lỗ hổng.

### Bài 5 — Phân loại P/F/U/N/A

Một batch có 2.000 dòng đã nhận, trong đó `P=1,700`, `F=100`, `U=150`, `A=50`. Manifest nói nguồn cần có 2.100 dòng.

```text
arrival_coverage = 2000 / 2100 ≈ 95.24%
conversion_candidates = 1700 + 100 + 150 = 1950
decided = 1700 + 100 = 1800
decision_coverage = 1800 / 1950 ≈ 92.31%
pass_share_decided = 1700 / 1800 ≈ 94.44%
confirmed_failure_lower_bound = 100 / 1950 ≈ 5.13%
possible_failure_upper_bound = (100 + 150) / 1950 ≈ 12.82%
```

Không được báo 94,44% **toàn nguồn** chuẩn hóa thành công: còn 100 dòng chưa tới và 150 dòng chưa thể kết luận. Hai cận là kịch bản trên tập ứng viên, không phải khoảng tin cậy thống kê.

### Bài 6 — SQL profiling và phát hiện nhân dòng do catalog

Yêu cầu:

1. Nhóm `stg_measurements` theo `source_system,metric_code,raw_unit_code`; thống kê `NULL`, parse error và các unit mới.
2. Tìm các cặp `unit_code,canonical_unit_code` trong một `catalog_version` có **hai khoảng hiệu lực chồng lấn**. Không dùng `SELECT DISTINCT` để làm chúng biến mất.
3. Phát hiện khi `LEFT JOIN ref_fx_rates` tạo nhiều dòng cho cùng `raw_row_id`; giải thích vì sao tỷ lệ PASS theo `COUNT(*)` có thể tăng giả.
4. Kiểm một batch không có record dù manifest kỳ vọng có 500; giải thích vì sao không có lỗi conversion trong bảng kết quả **không** chứng minh chất lượng đạt.

**Gợi ý:** đối soát khóa catalog, dùng constraint unique và kiểm range overlap. Với dữ liệu lịch sử, so `[valid_from,valid_to)` theo khóa và version. Bảng rỗng cần kết luận qua manifest, không thể suy từ số lỗi bằng 0.

### Bài 7 — Java 17 và kiểm tái lập

Hãy bổ sung vào ví dụ Java:

1. Metadata `policy_version`, `catalog_version`, `effective_at` và `source_system` khi chọn transform.
2. Test `32 DEG_F -> 0 DEG_C`, `212 DEG_F -> 100 DEG_C`, `1250 G -> 1.250 KG`.
3. Test một currency không được phép và một rate `referenceReady=false`.
4. Dữ liệu tiền `49.99 USD` với rate minh họa `25000` phải ra `1249750 VND`, không đi qua `double`.
5. Sau khi nâng version tỷ giá, **replay cùng version cũ** phải cho cùng kết quả cũ; **restatement** chỉ xảy ra qua version/chính sách được phê duyệt.
6. Kiểm `U` không trở thành `PASS` chỉ vì code bỏ qua lỗi lookup.

### Bài 8 — Phát biểu đúng hay sai?

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “`1250 G` và `1.25 KG` có cùng khối lượng.” | **Đúng** | Sau phép đổi được duyệt đều bằng 1,25 kg. |
| “Nhân `5/9` đủ để chuyển nhiệt độ tuyệt đối °F sang °C.” | **Sai** | Cần offset trừ 32. |
| “Có thể chuyển kg sang lít bằng hệ số chung cho mọi sản phẩm.” | **Sai** | Khác dimension, cần mật độ/ngữ cảnh. |
| “Các đơn có cùng `currency_code` luôn cùng ý nghĩa số tiền.” | **Sai** | Gross/net, tax, settlement, refund có thể khác. |
| “Dùng cùng một rate pair/date/type/version giúp phép chuyển đổi tái lập.” | **Đúng**, với input/rounding cố định | Phải còn cùng policy, precision và nguồn chứng cứ. |
| “Tỷ giá hiện tại có thể dùng cho mọi giao dịch lịch sử.” | **Sai** | Phải theo fixing date và mục đích đã quy định. |
| “Một `NULL` rate nên được thay bằng 0 để không chặn pipeline.” | **Sai** | Tạo số tiền giả; cần U và remediation. |
| “Khác biệt 1 VND giữa tổng line và tổng invoice có thể do rounding stage.” | **Đúng** | Phải xác minh chính sách trước khi gắn lỗi. |
| “Một giá trị normalize được chứng minh số đo gốc chính xác ngoài thực tế.” | **Sai** | Conversion đúng không xác thực nhãn/đại lượng nguồn. |
| “Tỷ lệ PASS của dữ liệu đã nhận chứng minh không mất batch nguồn.” | **Sai** | Cần manifest và arrival coverage. |

## 16. Ghi nhớ

- **Chuẩn hóa dữ liệu phải giữ nghĩa**, không chỉ giữ số: định nghĩa đúng **đại lượng/dimension, đơn vị nguồn–đích, tiền gốc–đích, loại giá trị và thời điểm**.
- Đơn vị đo có thể dùng **hệ số hoặc công thức affine**; diện tích/thể tích đổi theo lũy thừa, nhiệt độ tuyệt đối khác chênh lệch nhiệt độ, và các đại lượng khác dimension không được đổi trực tiếp khi thiếu ngữ cảnh.
- FX phải có **cặp đúng chiều, rate type, fixing date, nguồn, phiên bản, readiness** và chính sách **scale/rounding stage** rõ. Không dùng tỷ giá hiện tại cho lịch sử, không dùng `float/double` hoặc rate giả khi thiếu tham chiếu.
- Giữ **raw, canonical, conversion policy, applied transform/rate, reference version, outcome, reason code và mốc đánh giá** để đối soát và replay. Một phép đổi kỹ thuật chạy được không chứng minh đầu vào chính xác.
- Dùng **profiling, SQL PostgreSQL, Java `BigDecimal`, metrics P/F/U/N/A, coverage nguồn, kiểm anomaly và giám sát pipeline** để quản trị cả sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**.
