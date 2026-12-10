# Phân biệt ngoại lệ thống kê, ngoại lệ nghiệp vụ và lỗi dữ liệu

## 1. Một giá trị khác thường chưa chắc là dữ liệu sai

Một pipeline thanh toán ghi nhận phần lớn giao dịch của một kênh bán lẻ ở mức 90–130 đơn vị tiền. Đột nhiên xuất hiện giao dịch **1.000**. Có ít nhất ba cách giải thích:

1. **Ngoại lệ thống kê (statistical outlier):** giao dịch 1.000 khác biệt rõ với phân bố tham chiếu. Đây là **tín hiệu** cần xem xét, chưa xác định đúng/sai.
2. **Ngoại lệ nghiệp vụ hợp lệ (legitimate business exception):** khách thực sự mua số lượng lớn, có mã chiến dịch hoặc chứng từ đã xác minh. Giao dịch vẫn khác biệt về mặt thống kê, nhưng **không phải lỗi dữ liệu**.
3. **Lỗi dữ liệu (data defect):** nguồn ghi 1.000 thay vì 100 do sai đơn vị, nhân thêm chữ số, trùng bản ghi, mapping sai hoặc vi phạm hợp đồng. Trường hợp này cần **bằng chứng** từ contract, logic nghiệp vụ hoặc nguồn có thẩm quyền.

Một giao dịch **160** có thể là outlier nhưng chưa có chứng từ xác minh: kết luận đúng là **cần điều tra**, không tự gắn `FAIL` và không tự làm tròn thành giá trị trung bình. Một giao dịch `NULL` hoặc số âm của loại `SALE` có thể **vi phạm quy tắc dữ liệu rõ ràng**, dù không thể đưa vào phép tính phân vị thông thường.

Vì vậy, trong module **DATA_QUALITY**, cần tách **phát hiện dấu hiệu** (*detection*) khỏi **xác minh nguyên nhân** (*investigation*) và **ra quyết định xử lý** (*disposition*). Các bước này tương tác với đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời, chứ không thay thế các chiều chất lượng ấy.

**Một câu cần nhớ:** *outlier không đồng nghĩa lỗi; ngoại lệ được xác minh không đồng nghĩa được bỏ mọi kiểm tra; dữ liệu sai có thể trông rất bình thường về thống kê*.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **sự hiếm gặp thống kê**, **sự kiện nghiệp vụ hiếm nhưng đúng**, **vi phạm hợp đồng dữ liệu** và **trường hợp chưa đủ bằng chứng**.
2. Chọn đúng population, grain, phân đoạn, kỳ tham chiếu, phương pháp phát hiện và ngưỡng, tránh dùng một ngưỡng cho dữ liệu hỗn hợp.
3. Tính IQR và giải thích được giới hạn của IQR, z-score, robust z-score, phân vị và các rule dựa trên thời gian.
4. Kiểm tra completeness, validity, uniqueness và quan hệ dữ liệu **trước** khi chấm điểm anomaly; không để một bản ghi lỗi làm lệch baseline.
5. Phân loại có khả năng truy vết bằng PostgreSQL và Java 17; tách **cờ thống kê**, **outcome DQ** và **quyết định nghiệp vụ**.
6. Tính metric với mẫu số đúng, quản lý backlog review, quality gate, quarantine, giám sát drift và replay có version.

## 2. Bốn trạng thái không nên gộp thành một nhãn “bất thường”

| Khái niệm | Điều kiện xác nhận | Ví dụ | Có được gọi là dữ liệu sai ngay? |
|---|---|---|---|
| **Ngoại lệ thống kê** | Giá trị vượt ngưỡng của mô hình/baseline đã chọn. | Đơn hàng 160 khi IQR upper fence khoảng 133. | **Không**; chỉ là tín hiệu. |
| **Ngoại lệ nghiệp vụ hợp lệ** | Một sự kiện hiếm/đặc biệt **có bằng chứng và policy phù hợp**. | Đơn sỉ 1.000 có chứng từ, campaign code hợp lệ. | **Không**, nếu vẫn đạt các ràng buộc bắt buộc. |
| **Lỗi dữ liệu xác định được** | Vi phạm contract, kiểm tra chéo hoặc nguồn đã xác nhận thông tin sai. | `amount IS NULL` khi bắt buộc; `SALE` âm khi contract cấm. | **Có** với rule chứng minh vi phạm. |
| **Nghi vấn chưa kết luận** | Giá trị khác thường, nhưng chưa có đủ bằng chứng đúng/sai. | Giao dịch 160 chưa có chứng từ kiểm tra. | **Chưa**; `REVIEW/NOT_EVALUATED` của kết luận chính xác. |

Điều quan trọng là các nhóm **không loại trừ nhau trên cùng một trục**. Một giao dịch 1.000 có thể đồng thời:

- `statistical_flag = OUTLIER_HIGH`;
- `contract_validity = PASS`;
- `business_disposition = VERIFIED_EXCEPTION`;
- `accuracy_outcome = PASS` **nếu** có đối soát chứng từ đủ tin cậy.

Một giao dịch 10.000 có thể đồng thời vượt IQR và vi phạm trần hợp đồng 5.000, nhưng pipeline nên **ưu tiên ghi `OUT_OF_CONTRACT_RANGE` như lỗi đầu vào**, không lấy việc vượt IQR làm bằng chứng duy nhất. Một giao dịch 110 có thể nằm trong vùng bình thường mà vẫn sai tài khoản nhận hoặc trùng event ID; các rule correctness/uniqueness cần bắt lỗi ấy.

### 2.1. Hai từ “exception” khác nghĩa trong vận hành

**Business exception** là sự kiện nghiệp vụ thực sự hiếm/đặc thù; nó có thể **được phép hoàn toàn** theo contract, ví dụ chiến dịch ưu đãi.

**Rule exception/waiver** là **quyết định cho phép vượt một rule** theo quy trình: người phê duyệt, phạm vi nguồn/khách hàng, lý do, thời gian hiệu lực, bằng chứng và thời điểm hết hạn. Không phải business exception nào cũng cần waiver, và một waiver **không biến dữ liệu sai thành đúng**.

Ví dụ: hệ thống cho phép đơn sỉ 1.000 theo trần 5.000 nhưng số này ít gặp — **verified business exception**, không có rule validity bị vượt. Trái lại, một đơn 6.000 khi trần bắt buộc là 5.000 **vi phạm rule**; nếu có chính sách ngoại lệ phê duyệt đặc biệt thì phải ghi **violation + approved waiver** theo contract, không xóa dấu vết `FAIL` gốc một cách im lặng.

### 2.2. Không dùng “outlier” như một phán quyết pháp lý hay kinh doanh

Anomaly detection có thể hỗ trợ data profiling, phát hiện pipeline lỗi hoặc gửi cảnh báo cần điều tra. Nó không tự chứng minh gian lận, vi phạm của cá nhân, giao dịch bất hợp pháp hay sai phạm kinh doanh. Những nhận định này cần dữ liệu độc lập, quy trình phê duyệt và quyền giải trình.

## 3. Định nghĩa grain, population và baseline trước khi tính ngưỡng

Giả sử bộ dữ liệu gồm các **event doanh số**, có các trường:

```text
raw_sales(
    run_id, ingest_row_id, source_event_id, order_id,
    event_type, channel, currency, event_at, ingested_at,
    amount, exception_code, evidence_status,
    source_system, source_version
)
```

Quy ước ví dụ:

- Grain raw: **một lần tiếp nhận thông điệp** `ingest_row_id`.
- Grain chất lượng số tiền: **một sự kiện logic** `(source_system, source_event_id)` sau dedupe retry đã chứng minh.
- `event_type = SALE`; hợp đồng quy định `amount IS NOT NULL` và `0 <= amount <= 5.000`. Số `0` được phép, nên **không coi 0 là missing**.
- Chỉ so các sự kiện `channel = RETAIL`, `currency = VND`, cùng loại event, mốc dữ liệu tương thích.
- Một `BULK_ORDER` hoặc `CAMPAIGN` có thể là ngoại lệ nghiệp vụ được chứng minh, nhưng vẫn phải nằm trong miền hợp lệ và có evidence đã kiểm tra.
- Baseline IQR đào tạo gồm **tám giao dịch ordinary đã được xác minh**, không phải mọi receipt mới của ngày hôm nay.

### 3.1. Vì sao phải phân đoạn?

| Nhóm dữ liệu | Đặc điểm | Nếu so cùng một baseline? |
|---|---|---|
| Đơn lẻ bán lẻ | Giá trị nhỏ, tần suất cao. | Hợp lý để phát hiện tăng bất thường trong nhóm này. |
| Đơn sỉ | Giá trị lớn hơn và phân bố khác. | Đơn hàng sỉ hợp lệ có thể bị gắn cờ hàng loạt. |
| Hoàn tiền | Có thể âm hoặc dùng dấu/ký hiệu riêng. | Áp rule `SALE >= 0` lên refund sẽ tạo lỗi giả. |
| Giao dịch ngoại tệ | Đơn vị tiền và tỷ giá khác nhau. | Giá trị 100 USD không thể so trực tiếp 100 VND. |
| Hàng bán theo mùa/khuyến mại | Trung bình và độ biến động đổi theo kỳ. | Baseline cũ có thể sinh nhiều cảnh báo giả. |

Trước khi chọn mô hình, hãy chốt **business calendar, timezone, currency, channel, event_type, đơn vị đo, phân đoạn khách/sản phẩm, window và freshness**. Một giá trị chỉ “cao bất thường” so với **một quần thể tham chiếu cụ thể**.

### 3.2. Baseline không được đào tạo bằng dữ liệu lỗi chưa giải quyết

Nếu đưa một giá trị do mapping sai `10.000` và ba retry cùng một sự kiện vào tập tham chiếu, các phân vị và số lượng quan sát có thể bị méo. Nên dùng:

1. Dữ liệu đủ coverage và có kết luận chất lượng tại mức cần thiết.
2. Giá trị theo đúng grain sau dedupe retry/điều chỉnh version.
3. Phân đoạn ổn định về cấu trúc và đơn vị.
4. Một khoảng thời gian tham chiếu có version; loại dữ liệu tương lai đối với run lịch sử.
5. Cơ chế loại/đánh dấu sự kiện business exception hợp lệ nếu mục đích baseline là **hoạt động thông thường**, thay vì âm thầm bỏ tất cả giá trị lớn.

**Data leakage:** nếu ngưỡng của ngày cần kiểm tra được tính bằng chính các sự kiện của ngày đó, một đợt lỗi hàng loạt có thể kéo ngưỡng theo lỗi và khiến bất thường bị che. Hãy tách **baseline đã phê duyệt** khỏi **tập cần chấm điểm** hoặc nêu rõ phương pháp rolling window có kiểm soát.

## 4. Các phương pháp phát hiện ngoại lệ thống kê

### 4.1. IQR (khoảng tứ phân vị) và Tukey fences

Với bộ số có phân bố phù hợp, tính:

\[
\mathrm{IQR} = Q_3-Q_1
\]

\[
\mathrm{LowerFence} = Q_1-k\,\mathrm{IQR}
\qquad
\mathrm{UpperFence} = Q_3+k\,\mathrm{IQR}
\]

Thường chọn `k = 1,5` như một **heuristic tham khảo**, không phải chuẩn luật hay bằng chứng lỗi. Dòng thấp hơn lower hoặc cao hơn upper có **statistical flag**.

Baseline tám số tiền đào tạo (đã sort):

```text
90, 95, 100, 100, 105, 110, 120, 130
```

Trong PostgreSQL `percentile_cont` sử dụng nội suy liên tục. Với `n = 8`, vị trí một-based là `1 + (n-1)*p`:

- `Q1 = 98,75`: nội suy giữa vị trí 2 (`95`) và 3 (`100`).
- `Q3 = 112,50`: nội suy giữa vị trí 6 (`110`) và 7 (`120`).
- `IQR = 13,75`.
- `Lower = 98,75 - 1,5 × 13,75 = 78,125`.
- `Upper = 112,50 + 1,5 × 13,75 = 133,125`.

Vì thế:

- `105`, `98` và `130` **không vượt ngưỡng**.
- `160`, `400` và `1.000` **vượt upper fence**.
- `10.000` cũng vượt upper nếu chỉ nhìn con số, nhưng đã **FAIL contract range** và cần xử lý như lỗi đầu vào trước khi đưa vào tập thống kê hợp lệ.
- `NULL` không có giá trị số để tính z-score/IQR; nó cần rule **completeness** riêng.

**Cảnh báo:** chỉ tám điểm baseline là quá ít để coi ngưỡng `133,125` có độ tin cậy production. Nó chỉ minh họa cách tính và tính khác biệt giữa **tín hiệu thống kê** với **vi phạm dữ liệu**. Trong hệ thống thực phải có `min_baseline_count`, đánh giá sự ổn định phân bố và độ nhạy ngưỡng theo phân đoạn; nếu không đủ mẫu, trả `NOT_EVALUATED_BASELINE_INSUFFICIENT` thay vì coi mọi giao dịch hợp lệ là không bất thường.

### 4.2. Z-score cổ điển

\[
z=\frac{x-\mu}{\sigma}
\]

Trong đó `μ` là trung bình, `σ` là độ lệch chuẩn của baseline. Một quy tắc như `|z| > 3` chỉ là **ngưỡng thiết kế**, phù hợp khi mô hình/phân bố cho phép.

**Nhược điểm:** mean và standard deviation nhạy với giá trị cực đoan. Nếu trộn data error hoặc nhiều giá trị 10.000 vào baseline, cả `μ` và `σ` đều thay đổi; điều đó có thể làm giảm khả năng phát hiện lỗi.

### 4.3. Median và MAD (robust z-score)

`MAD = median(|x_i - median(x)|)` ít bị tác động bởi giá trị cực đoan hơn độ lệch chuẩn thông thường. Một công thức thường dùng là:

\[
z_{\mathrm{robust}}
=\frac{0,6745\,(x-\mathrm{median})}{\mathrm{MAD}}
\]

Chỉ dùng khi `MAD > 0`, đã chốt cách định nghĩa/ngưỡng và giải thích được phân bố. Nếu hầu hết giá trị giống nhau khiến `MAD = 0`, **không được chia cho 0 hoặc gắn mọi giá trị khác là lỗi**; dùng phương pháp thay thế hoặc trả `NOT_EVALUATED`.

### 4.4. Phân vị, rule theo thời gian và rule nghiệp vụ

| Kỹ thuật | Có ích khi | Cẩn trọng |
|---|---|---|
| IQR | Phát hiện hai phía trong phân bố không cần giả định chuẩn chặt. | Phân bố lệch mạnh, n nhỏ và nhóm đa đỉnh. |
| Z-score | Có baseline đủ ổn định, độ lệch chuẩn có ý nghĩa. | Nhạy outlier, không tự phù hợp với dữ liệu lệch. |
| Median/MAD | Muốn robust trước một số điểm cực đoan. | MAD bằng 0, nhiều giá trị rời rạc/điểm bằng nhau. |
| Phân vị P95/P99 | Theo dõi đuôi trên theo khối lượng. | Không coi mọi giá trị trên P99 là lỗi; ngưỡng thay theo tập huấn luyện. |
| Rolling trend/change point | Quan sát thay đổi theo ngày/giờ/ca. | Mùa vụ, holiday, nguồn/segment đổi, dữ liệu đến muộn. |
| Rule nghiệp vụ | Có miền hợp lệ hoặc quan hệ kiểm tra rõ. | Phải version contract, không dùng thống kê để tự đặt luật. |
| Đối soát độc lập | Có hóa đơn, kho, ledger hoặc API uy tín. | Dữ liệu tham chiếu có thể stale/khác thời gian hiệu lực. |

Một ngưỡng thống kê là **công cụ phát hiện**. Rule `SALE amount <= 5.000` trong bài là **hợp đồng giả định**; nếu dòng vượt trần, đó là **FAIL validity theo contract**, không cần chờ IQR.

## 5. Bộ dữ liệu 17 receipts: bốn kết cục khác nhau

Tất cả dòng thuộc nguồn `POS`, `channel=RETAIL`, `currency=VND`, `event_type=SALE`, cùng snapshot đánh giá. Mỗi `source_event_id` tương ứng một `order_id`, **trừ r13 là receipt lặp đã được chứng minh của r05**. Tám dòng đầu đã được duyệt làm baseline ordinary. Các con số minh họa không đại diện mức giao dịch trong một ngành hàng thật.

| Receipt | Event ID | Order | Amount | Ngoại lệ / chứng cứ | Phân loại sơ bộ |
|---|---|---|---:|---|---|
| `r01` | `e01` | O001 | 90 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r02` | `e02` | O002 | 95 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r03` | `e03` | O003 | 100 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r04` | `e04` | O004 | 100 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r05` | `e05` | O005 | 105 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r06` | `e06` | O006 | 110 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r07` | `e07` | O007 | 120 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r08` | `e08` | O008 | 130 | Ordinary, approved baseline. | Hợp lệ, không outlier. |
| `r09` | `e09` | O009 | 1.000 | `BULK_ORDER`, evidence VERIFIED. | **Statistical outlier + verified business exception**. |
| `r10` | `e10` | O010 | 10.000 | Không có exception được phép. | **FAIL** trần hợp đồng 5.000; nguyên nhân chờ xác minh. |
| `r11` | `e11` | O011 | −20 | `SALE` âm; nếu là refund phải có loại khác. | **FAIL** quy tắc SALE không âm. |
| `r12` | `e12` | O012 | `NULL` | Không có amount. | **FAIL** completeness, không tính IQR. |
| `r13` | `e05` | O005 | 105 | Cùng event ID và payload logic với `r05`. | **Retry vật lý**, không phải một đơn mới. |
| `r14` | `e14` | O014 | 105 | Ordinary, không thuộc baseline. | Hợp lệ, không outlier. |
| `r15` | `e15` | O015 | 400 | `CAMPAIGN`, evidence VERIFIED. | **Statistical outlier + verified business exception**. |
| `r16` | `e16` | O016 | 98 | Ordinary, không thuộc baseline. | Hợp lệ, không outlier. |
| `r17` | `e17` | O017 | 160 | Chưa có bằng chứng ngoại lệ. | **Statistical outlier + REVIEW**, chưa kết luận lỗi. |

**Tất cả `r01–r08` là dữ liệu huấn luyện được xác nhận ordinary; `r09–r17` là những sự kiện cần chấm điểm hiện tại.** Việc dùng tám baseline cùng trong bảng ví dụ chỉ giúp truy vấn thực hành tự chạy; trong production, baseline và candidate cần được cố định theo thời gian/run khác nhau để tránh leakage.

### 5.1. Phân loại sau preflight và IQR

| Nhóm cuối ở cấp **logical event** | Event IDs | Số lượng |
|---|---|---:|
| Hợp lệ, không bị gắn cờ thống kê | `e01–e08, e14, e16` | **10** |
| Hợp lệ, ngoại lệ nghiệp vụ được xác minh, vẫn là outlier | `e09, e15` | **2** |
| Hợp lệ về miền số, outlier cần điều tra | `e17` | **1** |
| Lỗi input/contract đã xác định | `e10, e11, e12` | **3** |
| **Tổng logical events** | | **16** |

Thêm **một receipt retry dư** `r13` ⇒ tổng **17 physical receipts**. Một trong 16 logical events là `e05` có hai lần nhận; chỉ một lần được dùng để kiểm tra amount, nhưng `retry_count` vẫn phải được đo.

### 5.2. Tính đúng các chỉ số

Trong **16 logical events**:

- **3 event FAIL hợp đồng đầu vào:** `3/16 = 18,75%`.
- **13 event có amount hợp lệ** để chấm điểm thống kê.
- **3 statistical outliers** (`e09, e15, e17`) trên 13 event hợp lệ: `3/13 ≈ 23,08%`.
- Trong ba outlier, **2 verified business exceptions**, **1 pending review**. Không gọi `2/3` là “tỷ lệ đúng của detector” vì chưa có nhãn đúng/sai của `e17` và không có ground truth toàn bộ.
- **10 event ordinary/không vượt fence**, **2 verified outliers**, **1 review**, **3 input FAIL** ⇒ tổng **16 logical events**.
- **1 receipt retry** trên **17 physical receipts**, khoảng **5,88%** số receipt dư do retry trong ví dụ.

**Không cộng tỷ lệ 18,75% và 23,08% thành “41,83% lỗi”**: hai tỷ lệ dùng **mẫu số khác nhau** và nhóm outlier không đồng nghĩa lỗi. Để trình bày một chỉ số cấp logical event có các lớp loại trừ nhau, dùng nhóm 10/2/1/3 trong bảng, có thể cộng về 16.

## 6. Quy trình xử lý: kiểm tra rule trước, thống kê sau, bằng chứng cuối

```mermaid
flowchart TD
    A["Raw receipts + expected manifest"] --> B["Chốt grain, source snapshot, cutoff"]
    B --> C["Kiểm tra ID, dedupe retry có bằng chứng"]
    C --> D{"Input đầy đủ, đúng kiểu/miền?"}
    D -->|Không| E["INPUT_FAIL + reason + quarantine"]
    D -->|Có| F["Chọn baseline phù hợp / version"]
    F --> G{"Baseline đủ tin cậy?"}
    G -->|Không| H["STAT_NOT_EVALUATED / review policy"]
    G -->|Có| I["Tính IQR hoặc model score"]
    I --> J{"Vượt ngưỡng thống kê?"}
    J -->|Không| K["NOT_FLAGGED (không đồng nghĩa accurate)"]
    J -->|Có| L{"Có chứng cứ business exception hợp lệ?"}
    L -->|Có| M["VERIFIED_EXCEPTION + giữ outlier flag"]
    L -->|Chưa| N["REVIEW_PENDING + giữ raw"]
    L -->|Vi phạm| O["CONFIRMED_DATA_ERROR + evidence"]
    E --> P["DQ metrics + provenance + quality gate"]
    H --> P
    K --> P
    M --> P
    N --> P
    O --> P
```

### 6.1. Phân biệt ba trục dữ liệu trong bảng kết quả

| Trục | Các giá trị ví dụ | Vai trò |
|---|---|---|
| **Data contract outcome** | `PASS`, `FAIL`, `NOT_EVALUATED` | Kết luận về completeness/validity/uniqueness theo rule đã định. |
| **Statistical flag** | `NOT_FLAGGED`, `OUTLIER_LOW`, `OUTLIER_HIGH`, `NOT_EVALUATED` | Mức khác biệt so với phân bố tham chiếu. |
| **Business disposition** | `ORDINARY`, `VERIFIED_EXCEPTION`, `REVIEW_PENDING`, `CONFIRMED_ERROR` | Quyết định dựa trên bằng chứng và owner, có thể cập nhật theo thời gian. |

Một nhóm có `contract = FAIL` có thể không có `statistical flag` vì thiếu giá trị hoặc không đủ điều kiện. Một nhóm `contract = PASS` và `statistical flag = NOT_FLAGGED` **chưa chắc đạt accuracy**; một số lỗi mapping có thể giữ giá trị trong vùng “bình thường”.

**Không dùng `PASS` của rule validity làm bằng chứng tự động rằng business exception là đúng**, và không dùng `VERIFIED_EXCEPTION` làm lý do xóa mọi cờ giám sát trong các kỳ tiếp theo.

### 6.2. Bằng chứng ngoại lệ nghiệp vụ cần có gì?

Đối với `BULK_ORDER` hay `CAMPAIGN`:

1. `exception_code` thuộc danh mục cho phép và đúng loại giao dịch.
2. Có `evidence_reference` hoặc transaction/contract/invoice liên quan.
3. Chứng cứ đã được kiểm tra, có `approval_state` và người/quy trình có thẩm quyền.
4. Chứng cứ **áp dụng đúng event ID, tenant, kênh và thời gian hiệu lực**.
5. Không mâu thuẫn với ràng buộc cứng như kiểu dữ liệu, tiền tệ, số âm bị cấm hoặc trần đã quy định.
6. Quyết định có version, timestamp và khả năng thu hồi/re-review.

Chỉ có chuỗi `exception_code = 'VIP'` trong bản ghi nguồn **không** đủ để chứng nhận một outlier hợp lệ; nếu nguồn tự đặt mã “VIP” cho mọi giá trị lớn, detector sẽ bị vô hiệu hóa. Trong ví dụ, `evidence_status = VERIFIED` là **kết quả đã đối soát bên ngoài**, không phải một lá cờ tự khai chưa được xác minh.

### 6.3. Tín hiệu nghi vấn cần phân cấp thay vì chỉ một ngưỡng

- **Độ lớn:** vượt fence bao xa, độ biến đổi so với median hoặc cùng kỳ.
- **Tính lan rộng:** một event đơn lẻ, cả nguồn hoặc nhiều partition cùng thay đổi?
- **Mức tin cậy của nguồn:** có event ID/mapping và chứng cứ đầy đủ không?
- **Tác động:** báo cáo thống kê ít trọng yếu, thanh toán thực tế, cấp quyền hoặc hạch toán tài chính?
- **Khả năng được giải thích:** chiến dịch, mùa vụ, giá mới, chính sách nguồn thay đổi?
- **SLA:** cần tạm giữ để xác minh hay được publish bản provisional có cảnh báo?

Quyết định quarantine/publish cần dựa vào **mức tác động và hợp đồng**, không chỉ dựa vào khoảng cách với upper fence.

## 7. PostgreSQL: phân loại 17 receipts theo ba trục

Đoạn SQL độc lập dưới đây chạy được trên PostgreSQL, gồm dữ liệu `VALUES`, dedupe receipt `r13`, tính ngưỡng IQR từ **tám sự kiện baseline được phê duyệt**, kiểm tra hợp đồng `SALE` và phân loại từng **logical event**.

**Giả định để đơn giản hóa:** tất cả sự kiện có một nguồn `POS`, cùng channel/đơn vị/tenant/snapshot; `source_event_id` không null; `ingest_row_id` duy nhất; không có event ID mâu thuẫn payload; `evidence_status = VERIFIED` đã được **kiểm chứng bên ngoài**. Trong production phải chạy preflight `source_event_id` và metadata trước; nếu cùng event ID chứa hai payload khác nhau, **không dùng MIN(row_id) để lựa chọn một cách tùy tiện**.

### 7.1. Một câu SQL tái lập ví dụ

```sql
WITH
raw(
    ingest_row_id, source_event_id, order_id, amount,
    exception_code, evidence_status, approved_baseline
) AS (
    VALUES
        ('r01','e01','O001',  90::numeric,NULL::text,'NONE',    TRUE),
        ('r02','e02','O002',  95::numeric,NULL::text,'NONE',    TRUE),
        ('r03','e03','O003', 100::numeric,NULL::text,'NONE',    TRUE),
        ('r04','e04','O004', 100::numeric,NULL::text,'NONE',    TRUE),
        ('r05','e05','O005', 105::numeric,NULL::text,'NONE',    TRUE),
        ('r06','e06','O006', 110::numeric,NULL::text,'NONE',    TRUE),
        ('r07','e07','O007', 120::numeric,NULL::text,'NONE',    TRUE),
        ('r08','e08','O008', 130::numeric,NULL::text,'NONE',    TRUE),
        ('r09','e09','O009',1000::numeric,'BULK_ORDER','VERIFIED',FALSE),
        ('r10','e10','O010',10000::numeric,NULL::text,'NONE',   FALSE),
        ('r11','e11','O011', -20::numeric,NULL::text,'NONE',    FALSE),
        ('r12','e12','O012',NULL::numeric,NULL::text,'NONE',   FALSE),
        ('r13','e05','O005', 105::numeric,NULL::text,'NONE',    TRUE),
        ('r14','e14','O014', 105::numeric,NULL::text,'NONE',    FALSE),
        ('r15','e15','O015', 400::numeric,'CAMPAIGN','VERIFIED', FALSE),
        ('r16','e16','O016',  98::numeric,NULL::text,'NONE',    FALSE),
        ('r17','e17','O017', 160::numeric,NULL::text,'NONE',    FALSE)
),
event_profile AS (
    SELECT
        source_event_id,
        COUNT(*) AS raw_receipts,
        COUNT(DISTINCT (
            order_id, amount, exception_code,
            evidence_status, approved_baseline
        )) AS logical_payload_variants,
        MIN(ingest_row_id) AS representative_row_id
    FROM raw
    GROUP BY source_event_id
),
logical_events AS (
    -- Chọn một receipt CHỈ khi đã xác minh cùng event ID có một payload.
    SELECT
        r.ingest_row_id, r.source_event_id, r.order_id,
        r.amount, r.exception_code, r.evidence_status,
        r.approved_baseline, p.raw_receipts
    FROM raw AS r
    JOIN event_profile AS p
      ON p.source_event_id = r.source_event_id
     AND p.representative_row_id = r.ingest_row_id
    WHERE p.logical_payload_variants = 1
),
baseline AS (
    SELECT amount
    FROM logical_events
    WHERE approved_baseline
      AND amount IS NOT NULL
      AND amount BETWEEN 0 AND 5000
      AND exception_code IS NULL
),
quartiles AS (
    SELECT
        COUNT(*) AS baseline_count,
        PERCENTILE_CONT(0.25) WITHIN GROUP (
            ORDER BY amount::double precision
        ) AS q1,
        PERCENTILE_CONT(0.75) WITHIN GROUP (
            ORDER BY amount::double precision
        ) AS q3
    FROM baseline
),
thresholds AS (
    SELECT
        baseline_count, q1, q3,
        (q1 - 1.5 * (q3 - q1)) AS lower_fence,
        (q3 + 1.5 * (q3 - q1)) AS upper_fence
    FROM quartiles
),
contract_checked AS (
    SELECT e.*, t.baseline_count, t.q1, t.q3,
        t.lower_fence, t.upper_fence,
        CASE
            WHEN e.amount IS NULL THEN 'MISSING_AMOUNT'
            WHEN e.amount < 0 THEN 'NEGATIVE_SALE_AMOUNT'
            WHEN e.amount > 5000 THEN 'AMOUNT_ABOVE_CONTRACT_LIMIT'
            ELSE 'OK'
        END AS input_reason
    FROM logical_events AS e
    CROSS JOIN thresholds AS t
),
scored AS (
    SELECT c.*,
        CASE
            WHEN input_reason <> 'OK'
                THEN 'NOT_EVALUATED_INPUT'
            WHEN baseline_count < 8
                OR q1 IS NULL OR q3 IS NULL
                THEN 'NOT_EVALUATED_BASELINE'
            WHEN amount::double precision < lower_fence
                THEN 'OUTLIER_LOW'
            WHEN amount::double precision > upper_fence
                THEN 'OUTLIER_HIGH'
            ELSE 'NOT_FLAGGED'
        END AS statistical_flag
    FROM contract_checked AS c
)
SELECT
    source_event_id, ingest_row_id AS representative_row_id,
    raw_receipts, amount, input_reason, statistical_flag,
    CASE
        WHEN input_reason <> 'OK' THEN 'INPUT_DATA_ERROR'
        WHEN statistical_flag LIKE 'NOT_EVALUATED%'
            THEN 'NOT_EVALUATED'
        WHEN statistical_flag IN ('OUTLIER_LOW','OUTLIER_HIGH')
         AND exception_code IN ('BULK_ORDER','CAMPAIGN')
         AND evidence_status = 'VERIFIED'
            THEN 'VERIFIED_BUSINESS_EXCEPTION'
        WHEN statistical_flag IN ('OUTLIER_LOW','OUTLIER_HIGH')
            THEN 'REVIEW_PENDING'
        ELSE 'ORDINARY_NOT_FLAGGED'
    END AS disposition,
    ROUND(q1::numeric, 3) AS baseline_q1,
    ROUND(q3::numeric, 3) AS baseline_q3,
    ROUND(lower_fence::numeric, 3) AS lower_fence,
    ROUND(upper_fence::numeric, 3) AS upper_fence
FROM scored
ORDER BY source_event_id;
```

### 7.2. Đọc kết quả mà không lẫn tín hiệu và lỗi

| Sự kiện | Input reason | Statistical flag | Business disposition |
|---|---|---|---|
| `e01–e08, e14, e16` | `OK` | `NOT_FLAGGED` | `ORDINARY_NOT_FLAGGED` |
| `e09` (1.000) | `OK` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e10` (10.000) | `AMOUNT_ABOVE_CONTRACT_LIMIT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e11` (−20) | `NEGATIVE_SALE_AMOUNT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e12` (null) | `MISSING_AMOUNT` | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e15` (400) | `OK` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e17` (160) | `OK` | `OUTLIER_HIGH` | `REVIEW_PENDING` |

Các cột `baseline_q1 = 98.750`, `baseline_q3 = 112.500`, `lower_fence = 78.125`, `upper_fence = 133.125` là hằng số trong run ví dụ. `r13` không sinh sự kiện thứ 17; nó làm `raw_receipts = 2` cho `e05`.

**Ba lưu ý triển khai:**

1. `PERCENTILE_CONT` dùng kiểu `double precision`, đủ cho minh họa; nếu cần ngưỡng tiền tệ chính xác ở biên hoặc quy định làm tròn theo pháp lý, hãy chốt numeric/rounding policy rõ ràng. Không lấy chênh lệch dấu chấm động cực nhỏ để tự động chặn giao dịch tài chính.
2. `baseline_count >= 8` là điều kiện tối thiểu **của ví dụ đào tạo**, không phải khuyến nghị sản xuất. Production cần số mẫu đủ theo kiểm thử, phân đoạn và mức tin cậy; nếu không đủ, trả `NOT_EVALUATED_BASELINE`.
3. `evidence_status = VERIFIED` phải đến từ **kết quả đối soát có thẩm quyền** và gắn với đúng event/time. Nếu đây chỉ là nhãn tự khai trong raw, không được kết luận `VERIFIED_BUSINESS_EXCEPTION`.

### 7.3. Vấn đề một event ID có payload khác nhau

Nếu thay bản `r13` thành amount 106 nhưng vẫn giữ `source_event_id = e05`, `COUNT(DISTINCT (...))` của `e05` sẽ thành 2. Truy vấn mẫu loại sự kiện ấy khỏi `logical_events`, tức chưa đủ điều kiện chấm điểm. **Trong pipeline thật phải ghi hẳn `CONFLICTING_EVENT_PAYLOAD` và `NOT_EVALUATED`**, không chỉ làm sự kiện biến mất khỏi kết quả.

Trước khi chạy truy vấn phân tích, dùng preflight:

```sql
-- Preflight 1: thiếu event ID, cần giữ danh sách receipt để cách ly.
SELECT ingest_row_id, source_system, order_id
FROM raw_sales
WHERE run_id = :run_id
  AND (
      source_event_id IS NULL
      OR BTRIM(source_event_id) = ''
  );

-- Preflight 2: cùng event ID nhưng payload logic khác nhau.
-- Partition theo source/tenant đúng hợp đồng nguồn.
SELECT
    source_system, source_event_id,
    COUNT(*) AS receipt_count,
    COUNT(DISTINCT (
        order_id, event_type, channel, currency,
        amount, exception_code, source_version
    )) AS payload_variants
FROM raw_sales
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
  AND BTRIM(source_event_id) <> ''
GROUP BY source_system, source_event_id
HAVING COUNT(DISTINCT (
    order_id, event_type, channel, currency,
    amount, exception_code, source_version
)) > 1;
```

Hai truy vấn trên cố ý tách việc **thiếu event ID cấp receipt** khỏi **nhiều payload cho cùng ID cấp logical event**. Không gom mọi dòng `source_event_id IS NULL` vào một sự kiện giả, không tự chọn một payload khi event ID conflict. Nếu event ID chỉ duy nhất trong phạm vi tenant hoặc batch, thêm đúng các trường phạm vi ấy vào `GROUP BY` và khóa đối sánh theo contract nguồn.

Truy vấn mẫu preflight này cũng **chưa xác minh** `exception_code` hay `evidence_status` bằng registry; đó là một bước riêng có owner. Khi event ID conflict, **giữ mọi raw row**, không chọn `MAX(amount)` hoặc `MAX(ingested_at)` để che mâu thuẫn.

## 8. PostgreSQL production: baseline có version và ngưỡng theo phân đoạn

Trong pipeline nhiều nguồn, không tính một `q1, q3` toàn cục rồi áp cho tất cả dữ liệu. Cần mô hình quản trị:

```text
dq_anomaly_baseline(
    baseline_version, metric_name, event_type,
    source_system, channel, currency,
    valid_from, valid_to,
    population_count, q1, q3,
    lower_fence, upper_fence,
    training_cutoff, approval_state
)

dq_anomaly_results(
    run_id, source_event_id, rule_id, rule_version,
    baseline_version, input_outcome, statistical_flag,
    business_disposition, reason_code, evidence_reference,
    checked_at, owner
)
```

### 8.1. Kiểm tra baseline tương thích với tập đang chấm

Giả sử `validated_sales_events` đã được chuẩn kiểu, phân giải retry và có một logical event mỗi key. Ghép theo `metric_name`, `event_type`, `source_system`, `channel` và `currency`; chỉ dùng baseline **APPROVED** còn hiệu lực:

```sql
SELECT
    e.run_id, e.source_event_id,
    e.event_type, e.channel, e.currency,
    e.amount,
    b.baseline_version,
    b.population_count,
    CASE
        WHEN e.amount IS NULL THEN 'INPUT_MISSING'
        WHEN e.event_type = 'SALE'
         AND (e.amount < 0 OR e.amount > 5000)
            THEN 'INPUT_CONTRACT_FAIL'
        WHEN b.baseline_version IS NULL
            THEN 'NOT_EVALUATED_NO_BASELINE'
        WHEN b.population_count < :min_baseline_count
            THEN 'NOT_EVALUATED_SMALL_BASELINE'
        WHEN e.amount < b.lower_fence THEN 'OUTLIER_LOW'
        WHEN e.amount > b.upper_fence THEN 'OUTLIER_HIGH'
        ELSE 'NOT_FLAGGED'
    END AS anomaly_flag
FROM validated_sales_events AS e
LEFT JOIN dq_anomaly_baseline AS b
  ON b.metric_name = 'SALE_AMOUNT'
 AND b.event_type = e.event_type
 AND b.source_system = e.source_system
 AND b.channel = e.channel
 AND b.currency = e.currency
 AND b.approval_state = 'APPROVED'
 AND b.valid_from <= e.event_at
 AND (b.valid_to IS NULL OR e.event_at < b.valid_to)
 AND b.training_cutoff <= :knowledge_cutoff
WHERE e.run_id = :run_id;
```

**Điều kiện để JOIN đúng:** với mỗi tổ hợp metric/source/channel/currency và `event_at`, phải có **một baseline version hiệu lực được run chọn**. Nếu hai phiên bản overlap, `LEFT JOIN` nhân bản các event; phải kiểm tra cấu hình chồng hiệu lực và chặn run hoặc chọn version chính xác bằng policy có thẩm quyền, **không dùng `DISTINCT` để che lỗi cấu hình**.

Hợp đồng `SALE <= 5000` vẫn là ví dụ đào tạo; trong sản xuất phải dùng bảng rule theo event type/source/effective period và phiên bản quy tắc. Cũng cần kiểm soát dữ liệu ở loại `REFUND` riêng; không áp miền giá trị SALE cho hoàn tiền.

### 8.2. Kiểm tra hai lỗi ngoài phạm vi thống kê

**Lỗi nhân bản sự kiện** cần rule uniqueness riêng:

```sql
SELECT source_system, source_event_id, COUNT(*) AS raw_receipts
FROM raw_sales
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
GROUP BY source_system, source_event_id
HAVING COUNT(*) > 1;
```

Truy vấn này chỉ phát hiện **nhiều receipt**, chưa chứng minh duplicate sai; phải so payload/revision để tách retry hợp lệ với conflict. Một nguồn gửi lại một event y hệt có thể là transport retry cần dedupe idempotent chứ không tạo hai lần doanh thu.

**Lỗi thiếu dữ liệu cả batch** không thể thấy chỉ bằng `WHERE amount IS NULL` trên bảng đã nhận. Đối soát expected manifest:

```sql
SELECT
    expected.source_system,
    expected.batch_id
FROM dq_expected_batches AS expected
LEFT JOIN dq_received_batches AS actual
  ON actual.source_system = expected.source_system
 AND actual.batch_id = expected.batch_id
 AND actual.run_id = :run_id
WHERE expected.run_id = :run_id
  AND actual.batch_id IS NULL;
```

Một batch rỗng hoặc missing không được báo “0 outliers, 100% chất lượng”. Cần kiểm tra completeness và timeliness của population trước khi diễn giải tỷ lệ anomaly.

## 9. Kiểm tra thống kê trong bối cảnh thay đổi phân bố

### 9.1. Khi ngưỡng cũ không còn đại diện

Giả sử một kênh bán lẻ chuyển sang bán sản phẩm cao cấp. Từ tháng sau, giá trị 200–400 là bình thường. Nếu vẫn dùng baseline 90–130, hàng loạt giao dịch hợp lệ bị gắn cờ.

Đây có thể là **concept/data drift** của phân bố hoặc thay đổi cơ cấu sản phẩm, không phải mặc định lỗi. Cần:

- So số quan sát, median, IQR, phân vị và tỷ lệ anomaly theo **nguồn, tenant, channel, ngày/tuần, phiên bản pipeline**.
- Xem các chiến dịch, ngày lễ, thay đổi giá, đơn vị hoặc schema mới.
- So nhóm **có cùng đặc tính**, không trộn một dòng sản phẩm mới vào baseline cũ không tương thích.
- Phê duyệt baseline version mới sau khi phân tích dữ liệu **đã xác minh**, không tự cập nhật để xóa cảnh báo.
- Giữ kết quả cũ và ghi mốc chuyển baseline/đổi chính sách để đối soát trước–sau.

Nếu source chuyển từ đồng sang nghìn đồng, nhiều giá trị có thể đồng loạt tăng 1.000 lần. Về mặt thống kê sẽ có một thay đổi lớn, nhưng nguyên nhân là **lỗi đơn vị/mapping**, không phải chiến dịch thật. Cần kiểm tra contract và reconciliation trước khi gọi đó là business drift hợp lệ.

### 9.2. Một số phép kiểm tra hữu ích ngoài IQR

- **Row-level validity:** `amount IS NULL`, âm trong SALE, vượt trần contract, sai currency.
- **Cross-field consistency:** `quantity × unit_price` phải bằng `amount` trong sai số được duyệt.
- **Time-series anomaly:** tổng giao dịch theo giờ giảm đột ngột trong giờ cao điểm; cần kiểm tra batch presence và sự kiện đến muộn.
- **Cross-source reconciliation:** POS sale bằng ledger/đơn giao sau khi điều chỉnh refund/tax/timing.
- **Duplicate spike:** receipt count tăng nhưng distinct event IDs không tăng tương ứng, có thể queue retry.
- **Composition shift:** một channel tăng tỷ trọng trong tổng số làm thay đổi phân bố toàn dataset.

Một sự kiện không vượt ngưỡng IQR vẫn có thể sai nếu `quantity × price` không bằng amount. Một sự kiện có số tiền cao có thể hoàn toàn đúng nếu tài liệu chứng minh được. Vì vậy pipeline không chỉ có một detector.

## 10. Java 17: bộ phân loại tách rule, điểm số và quyết định

Một service Java có thể chạy trước publish hoặc trong data quality orchestration. Ví dụ dưới đây nhận các **receipt** đã parse đúng kiểu và đã giới hạn vào **một nguồn, channel, currency, event type, tenant và snapshot**. Nó:

1. Kiểm tra metadata `receiptId`, `eventId`, `orderId` có mặt.
2. So payload logic của các receipt cùng `eventId`, **chỉ dedupe khi giống nhau**.
3. Xác minh rằng những event được gắn `approvedBaseline = true` đạt contract số tiền.
4. Tính phân vị `Q1`, `Q3` và hàng rào Tukey bằng `BigDecimal`, tránh sai số do giá trị tiền là `double`.
5. Đánh `inputOutcome` trước, `statisticalFlag` sau.
6. Giữ `VERIFIED_BUSINESS_EXCEPTION` riêng với `REVIEW_PENDING` và `INPUT_DATA_ERROR`.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class SalesAnomalyClassifier {
    public enum InputOutcome { PASS, FAIL }
    public enum StatFlag {
        NOT_FLAGGED, OUTLIER_LOW, OUTLIER_HIGH,
        NOT_EVALUATED_INPUT, NOT_EVALUATED_BASELINE
    }
    public enum Disposition {
        ORDINARY_NOT_FLAGGED,
        VERIFIED_BUSINESS_EXCEPTION,
        REVIEW_PENDING,
        INPUT_DATA_ERROR,
        NOT_EVALUATED
    }

    public record Event(
        String receiptId,
        String eventId,
        String orderId,
        BigDecimal amount,
        String exceptionCode,
        boolean evidenceVerified,
        boolean approvedBaseline
    ) {}

    private record LogicalEvent(
        Event event, String representativeReceiptId, int receiptCount
    ) {}

    public record Result(
        String eventId,
        String representativeReceiptId,
        int receiptCount,
        BigDecimal amount,
        InputOutcome inputOutcome,
        String inputReason,
        StatFlag statisticalFlag,
        Disposition disposition,
        BigDecimal lowerFence,
        BigDecimal upperFence
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    // Numeric equality: 100.0 và 100.00 cùng là một amount
    // theo hợp đồng ví dụ; scale/format kiểm tra bằng rule khác.
    private static boolean sameAmount(
        BigDecimal left, BigDecimal right
    ) {
        if (left == null || right == null) return left == right;
        return left.compareTo(right) == 0;
    }

    private static boolean sameLogicalPayload(Event left, Event right) {
        return Objects.equals(left.orderId(), right.orderId())
            && sameAmount(left.amount(), right.amount())
            && Objects.equals(
                left.exceptionCode(), right.exceptionCode())
            && left.evidenceVerified() == right.evidenceVerified()
            && left.approvedBaseline() == right.approvedBaseline();
    }

    private static String inputReason(BigDecimal amount) {
        if (amount == null) return "MISSING_AMOUNT";
        if (amount.signum() < 0) return "NEGATIVE_SALE_AMOUNT";
        if (amount.compareTo(new BigDecimal("5000")) > 0)
            return "AMOUNT_ABOVE_CONTRACT_LIMIT";
        return "OK";
    }

    // Tương ứng percentile_cont: nội suy tuyến tính trên thứ tự đã sort.
    // p trong [0, 1], sorted không rỗng.
    private static BigDecimal percentileCont(
        List<BigDecimal> sorted, BigDecimal p
    ) {
        BigDecimal index = BigDecimal
            .valueOf(sorted.size() - 1).multiply(p);
        int low = index.setScale(
            0, RoundingMode.FLOOR).intValueExact();
        int high = index.setScale(
            0, RoundingMode.CEILING).intValueExact();
        BigDecimal frac = index.subtract(
            BigDecimal.valueOf(low));
        return sorted.get(low).add(
            sorted.get(high).subtract(sorted.get(low))
                .multiply(frac));
    }

    public static List<Result> classify(
        List<Event> rawReceipts, int minBaselineCount
    ) {
        Objects.requireNonNull(rawReceipts);
        if (minBaselineCount < 1)
            throw new IllegalArgumentException("Invalid baseline minimum");

        Map<String, List<Event>> receiptsByEventId = new HashMap<>();
        Map<String, Boolean> seenReceipt = new HashMap<>();

        for (Event event : rawReceipts) {
            Objects.requireNonNull(event);
            if (!present(event.receiptId())
                    || !present(event.eventId())
                    || !present(event.orderId())) {
                throw new IllegalArgumentException(
                    "Missing stable receipt/event/order ID");
            }
            if (seenReceipt.putIfAbsent(
                    event.receiptId(), Boolean.TRUE) != null) {
                throw new IllegalArgumentException(
                    "Duplicate technical receipt ID: " + event.receiptId());
            }
            receiptsByEventId
                .computeIfAbsent(
                    event.eventId(), id -> new ArrayList<>())
                .add(event);
        }

        List<LogicalEvent> logicalEvents = new ArrayList<>();
        for (var entry : receiptsByEventId.entrySet()) {
            List<Event> sameId = entry.getValue();
            Event first = sameId.get(0);
            for (Event receipt : sameId) {
                if (!sameLogicalPayload(first, receipt)) {
                    throw new IllegalArgumentException(
                        "CONFLICTING_EVENT_PAYLOAD: " + entry.getKey());
                }
            }
            Event representative = sameId.stream()
                .min(Comparator.comparing(Event::receiptId))
                .orElseThrow();
            logicalEvents.add(new LogicalEvent(
                representative, representative.receiptId(),
                sameId.size()));
        }

        List<BigDecimal> baseline = new ArrayList<>();
        for (LogicalEvent logical : logicalEvents) {
            Event e = logical.event();
            if (e.approvedBaseline()) {
                if (!"OK".equals(inputReason(e.amount()))
                        || e.exceptionCode() != null) {
                    throw new IllegalArgumentException(
                        "Invalid approved baseline event: " + e.eventId());
                }
                baseline.add(e.amount());
            }
        }
        baseline.sort(Comparator.naturalOrder());

        BigDecimal lowerFence = null;
        BigDecimal upperFence = null;
        if (baseline.size() >= minBaselineCount) {
            BigDecimal q1 = percentileCont(
                baseline, new BigDecimal("0.25"));
            BigDecimal q3 = percentileCont(
                baseline, new BigDecimal("0.75"));
            BigDecimal iqr = q3.subtract(q1);
            BigDecimal multiplier = new BigDecimal("1.5");
            lowerFence = q1.subtract(iqr.multiply(multiplier));
            upperFence = q3.add(iqr.multiply(multiplier));
        }

        List<Result> results = new ArrayList<>();
        for (LogicalEvent logical : logicalEvents) {
            Event e = logical.event();
            String reason = inputReason(e.amount());
            InputOutcome inputStatus = "OK".equals(reason)
                ? InputOutcome.PASS : InputOutcome.FAIL;

            StatFlag flag;
            if (inputStatus == InputOutcome.FAIL) {
                flag = StatFlag.NOT_EVALUATED_INPUT;
            } else if (lowerFence == null || upperFence == null) {
                flag = StatFlag.NOT_EVALUATED_BASELINE;
            } else if (e.amount().compareTo(lowerFence) < 0) {
                flag = StatFlag.OUTLIER_LOW;
            } else if (e.amount().compareTo(upperFence) > 0) {
                flag = StatFlag.OUTLIER_HIGH;
            } else {
                flag = StatFlag.NOT_FLAGGED;
            }

            Disposition disposition;
            if (inputStatus == InputOutcome.FAIL) {
                disposition = Disposition.INPUT_DATA_ERROR;
            } else if (flag == StatFlag.NOT_EVALUATED_BASELINE) {
                disposition = Disposition.NOT_EVALUATED;
            } else if (flag == StatFlag.OUTLIER_HIGH
                    || flag == StatFlag.OUTLIER_LOW) {
                boolean approvedException =
                    ("BULK_ORDER".equals(e.exceptionCode())
                     || "CAMPAIGN".equals(e.exceptionCode()))
                    && e.evidenceVerified();
                disposition = approvedException
                    ? Disposition.VERIFIED_BUSINESS_EXCEPTION
                    : Disposition.REVIEW_PENDING;
            } else {
                disposition = Disposition.ORDINARY_NOT_FLAGGED;
            }

            results.add(new Result(
                e.eventId(), logical.representativeReceiptId(),
                logical.receiptCount(), e.amount(),
                inputStatus, reason, flag, disposition,
                lowerFence, upperFence));
        }
        results.sort(Comparator.comparing(Result::eventId));
        return List.copyOf(results);
    }
}
```

### 10.1. Chạy lại bộ 17 receipt

Ví dụ tạo cùng dữ liệu như truy vấn SQL. Không dùng `double` cho giá trị tiền; định dạng `String` được parse bằng `BigDecimal`.

```java
import java.math.BigDecimal;
import java.util.List;

class SalesAnomalyDemo {
    static SalesAnomalyClassifier.Event receipt(
        String row, String event, String order, String amount,
        String exceptionCode, boolean verified, boolean baseline
    ) {
        return new SalesAnomalyClassifier.Event(
            row, event, order,
            amount == null ? null : new BigDecimal(amount),
            exceptionCode, verified, baseline);
    }

    public static void main(String[] args) {
        var inputs = List.of(
            receipt("r01","e01","O001","90", null,false,true),
            receipt("r02","e02","O002","95", null,false,true),
            receipt("r03","e03","O003","100",null,false,true),
            receipt("r04","e04","O004","100",null,false,true),
            receipt("r05","e05","O005","105",null,false,true),
            receipt("r06","e06","O006","110",null,false,true),
            receipt("r07","e07","O007","120",null,false,true),
            receipt("r08","e08","O008","130",null,false,true),
            receipt("r09","e09","O009","1000",
                "BULK_ORDER",true,false),
            receipt("r10","e10","O010","10000",null,false,false),
            receipt("r11","e11","O011","-20",null,false,false),
            receipt("r12","e12","O012",null,null,false,false),
            receipt("r13","e05","O005","105",null,false,true),
            receipt("r14","e14","O014","105",null,false,false),
            receipt("r15","e15","O015","400",
                "CAMPAIGN",true,false),
            receipt("r16","e16","O016","98",null,false,false),
            receipt("r17","e17","O017","160",null,false,false)
        );
        var results = SalesAnomalyClassifier.classify(inputs, 8);
        results.forEach(System.out::println);
        // Có 16 logical events, không phải 17.
        // e05: receiptCount = 2.
        // lower = 78.125, upper = 133.125.
        // e09/e15: VERIFIED_BUSINESS_EXCEPTION.
        // e17: REVIEW_PENDING.
        // e10/e11/e12: INPUT_DATA_ERROR.
    }
}
```

### 10.2. Điều cần lưu ý khi triển khai Java

1. `HashMap` không bảo đảm thứ tự duyệt, nên kết quả được sort theo `eventId`; cùng input logic và policy phải cho kết quả như nhau khi input được shuffle.
2. `sameLogicalPayload` so số tiền bằng `BigDecimal.compareTo`; `100.0` và `100.00` là cùng giá trị số theo contract này. Nếu số chữ số thập phân là thông tin cần kiểm tra, tạo rule format/scale riêng.
3. Sự kiện có cùng event ID nhưng khác payload làm code **ném lỗi preflight**. Production nên ghi kết quả `NOT_EVALUATED/CONFLICTING_EVENT_PAYLOAD` theo từng event và không chứng nhận toàn bộ batch, thay vì chỉ làm job crash không có audit.
4. `approvedBaseline` trong ví dụ chỉ đại diện **tập train có nguồn gốc đã xác minh**. Thực tế baseline thường là bảng riêng, không được tự gắn cờ train cho event tương lai hoặc event đang review.
5. `evidenceVerified` chỉ là output đã được đối soát với hệ thống phê duyệt; không nhận boolean tự khai của upstream như bằng chứng mặc định.
6. Nếu baseline không đủ `minBaselineCount`, mọi event hợp lệ trả `NOT_EVALUATED_BASELINE`; **không coi đó là `NOT_FLAGGED` hoặc `PASS accuracy`**.
7. Quét các sự kiện `SALE` từ nhiều kênh/tiền tệ cùng một list sẽ gây sai; trước khi gọi code phải partition theo policy key và chốt cutoff/snapshot. Có thể mở rộng `Event` thêm `sourceSystem`, `channel`, `currency` và ánh xạ baseline version.
8. `BigDecimal` và percentile interpolation trong Java có thể cho kết quả ranh giới hơi khác PostgreSQL `double precision`. Đối với production cần golden tests và quy tắc rounding/so fence nhất quán; không coi sự khác biệt cực nhỏ là nguồn sự thật duy nhất.

### 10.3. Golden tests quan trọng

| Test | Kỳ vọng |
|---|---|
| Đảo thứ tự receipts. | Cùng 16 logical outcomes; cùng ID đại diện. |
| Thêm `r13` cùng `e05`, payload giống r05. | Vẫn một logical event e05, receipt count tăng. |
| Thay amount r13 thành 106. | Preflight conflict, không chọn e05 ngẫu nhiên. |
| Thay amount e09 từ 1.000 thành 10.000 dù có chứng cứ bulk. | Input `FAIL`, không được business exception che trần. |
| Gỡ xác minh chứng cứ của e15. | Vẫn `OUTLIER_HIGH` nhưng `REVIEW_PENDING`. |
| Thêm event amount 110 nhưng sai order ID mapping. | Có thể không bị IQR gắn cờ; rule consistency/accuracy riêng phải phát hiện. |
| Giảm baseline xuống bảy sự kiện với min count 8. | `NOT_EVALUATED_BASELINE` cho input hợp lệ. |
| Thêm amount null. | Completeness `FAIL`, không gọi percentile trên null. |
| Chạy lại với baseline đã phê duyệt cùng version. | Kết quả xác định, có thể tái hiện. |

## 11. Metrics: đo “bất thường” khác đo “dữ liệu lỗi”

Các chỉ số cần có **đơn vị phân tích, tập kỳ vọng và trạng thái chưa đánh giá**. Không đặt tên `anomaly_rate` cho mọi lỗi và không tính trên raw receipts khi mục tiêu là các logical events.

| Metric | Tử số | Mẫu số | Ý nghĩa |
|---|---|---|---|
| **Raw receipt count** | Số lần tiếp nhận trong batch | Số đếm tuyệt đối | Thể hiện tải ingestion, chưa phải logical events. |
| **Verified retry receipt rate** | Số receipt dư do cùng event ID và payload giống nhau | Tổng raw receipts đã kiểm tra identity | Đo retry; cần tách event ID conflict. |
| **Input contract failure rate** | Event có rule completeness/validity `FAIL` | Logical events có kết luận input `PASS/FAIL` | Bao nhiêu dữ liệu đầu vào vi phạm hợp đồng? |
| **Statistical flag rate** | Event hợp lệ có `OUTLIER_LOW/HIGH` | Event input hợp lệ được chấm thống kê thành công | Tín hiệu khác biệt, **không phải tỷ lệ lỗi**. |
| **Verified business exception rate** | Event đã xác minh có disposition ngoại lệ nghiệp vụ | Event hợp lệ cùng population/policy | Tỷ lệ sự kiện đặc thù đúng được ghi nhận. |
| **Review pending rate** | Event hợp lệ còn `REVIEW_PENDING` | Event hợp lệ cùng population/policy | Backlog chưa có kết luận; đo cùng tuổi xử lý. |
| **Statistical evaluation coverage** | Event hợp lệ có flag/`NOT_FLAGGED` | Event hợp lệ **cần được chấm điểm** theo policy | Mức đủ baseline và điều kiện để đánh giá. |
| **Input evaluation coverage** | Expected events có `PASS/FAIL` đầu vào | Expected logical events trong manifest | Tránh 0 lỗi giả trên phần dữ liệu thiếu. |
| **Baseline readiness** | Phân đoạn có baseline APPROVED, đủ mẫu, đúng version | Phân đoạn bắt buộc phải có baseline | Độ sẵn sàng detector. |
| **Confirmed-error precision của alert** | Alert đã xác minh thực sự là data defect | Alert có nhãn ground truth đã xác minh | Chỉ dùng khi bài toán mục tiêu là **phát hiện data defects**. |

### 11.1. Các mẫu số của bộ 17 receipts

```text
17 raw receipts
 └─ 1 receipt retry dư (r13)
16 logical events
 ├─ 3 input contract FAIL (e10, e11, e12)
 └─ 13 input PASS, đủ điều kiện chấm điểm IQR
     ├─ 10 NOT_FLAGGED
     └─ 3 OUTLIER_HIGH
         ├─ 2 VERIFIED_BUSINESS_EXCEPTION
         └─ 1 REVIEW_PENDING
```

Các tỷ lệ chính:

\[
\mathrm{InputFailureRate}=\frac{3}{16}=18{,}75\%
\]

\[
\mathrm{StatisticalFlagRate}
=\frac{3}{13}\approx23{,}08\%
\]

\[
\mathrm{ReviewPendingRate}
=\frac{1}{13}\approx7{,}69\%
\]

\[
\mathrm{VerifiedBusinessExceptionRate}
=\frac{2}{13}\approx15{,}38\%
\]

Trong ví dụ, tất cả 13 event input PASS đều được chấm IQR nên **statistical evaluation coverage trên 13 event hợp lệ** bằng `13/13 = 100%`. Nhưng đây không đồng nghĩa **đủ dữ liệu nguồn**: nếu manifest kỳ vọng 20 logical events thì 16 event quan sát là **16/20 = 80% event presence**; kết quả đầu vào đã đánh giá cũng chỉ tối đa **16/20 = 80%** trong snapshot ấy.

**Ghi nhớ mẫu số:** 17 là receipts, 16 là events, 13 là valid events. Không lấy `3/17` rồi gọi là “tỷ lệ lỗi input” ở cấp logical event; cũng không lấy `3/16` rồi gọi là “tỷ lệ outlier trong các sự kiện đủ điều kiện”.

### 11.2. SQL báo cáo từ manifest và bảng kết quả

Giả sử:

- `dq_expected_sales_events(run_id, source_system, source_event_id)` có **một dòng cho mỗi logical event kỳ vọng**, không gồm ID receipt lặp.
- `dq_anomaly_event_results(run_id, source_system, source_event_id, rule_version, input_outcome, statistical_flag, business_disposition)` có **một kết quả cuối** trên mỗi event/rule version.
- Input outcome gồm `PASS`, `FAIL`, `NOT_EVALUATED`; statistical flags gồm `OUTLIER_LOW`, `OUTLIER_HIGH`, `NOT_FLAGGED` và các lý do `NOT_EVALUATED_*`.

```sql
WITH expected AS (
    SELECT source_system, source_event_id
    FROM dq_expected_sales_events
    WHERE run_id = :run_id
),
actual AS (
    SELECT
        source_system, source_event_id,
        input_outcome, statistical_flag,
        business_disposition
    FROM dq_anomaly_event_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.source_system, e.source_event_id,
        a.input_outcome, a.statistical_flag,
        a.business_disposition
    FROM expected AS e
    LEFT JOIN actual AS a
      ON a.source_system = e.source_system
     AND a.source_event_id = e.source_event_id
)
SELECT
    COUNT(*) AS expected_events,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
    ) AS contract_pass_events,
    COUNT(*) FILTER (
        WHERE input_outcome = 'FAIL'
    ) AS contract_fail_events,
    COUNT(*) FILTER (
        WHERE input_outcome IS NULL
           OR input_outcome = 'NOT_EVALUATED'
    ) AS contract_missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
          AND statistical_flag IN (
              'OUTLIER_LOW', 'OUTLIER_HIGH'
          )
    ) AS statistical_outliers,
    COUNT(*) FILTER (
        WHERE input_outcome = 'PASS'
          AND statistical_flag IN (
              'OUTLIER_LOW', 'OUTLIER_HIGH', 'NOT_FLAGGED'
          )
    ) AS statistically_evaluated,
    COUNT(*) FILTER (
        WHERE business_disposition =
              'VERIFIED_BUSINESS_EXCEPTION'
    ) AS verified_business_exceptions,
    COUNT(*) FILTER (
        WHERE business_disposition = 'REVIEW_PENDING'
    ) AS pending_reviews,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome = 'FAIL'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE input_outcome IN ('PASS','FAIL')
            ), 0
        ), 2
    ) AS input_failure_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome = 'PASS'
              AND statistical_flag IN (
                  'OUTLIER_LOW','OUTLIER_HIGH'
              )
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE input_outcome = 'PASS'
                  AND statistical_flag IN (
                      'OUTLIER_LOW','OUTLIER_HIGH','NOT_FLAGGED'
                  )
            ), 0
        ), 2
    ) AS statistical_flag_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE input_outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS input_evaluation_coverage_pct
FROM joined;
```

**Ràng buộc bắt buộc:** bảng `expected` phải duy nhất theo `(run_id,source_system,source_event_id)` và bảng `actual` phải duy nhất theo `(run_id,source_system,source_event_id,rule_version)`. Nếu ghi nhiều attempts vào cùng bảng kết quả, JOIN sẽ nhân mẫu số; lưu attempt history tách khỏi final results. Cần thêm **anti-join** từ actual về expected để phát hiện kết quả ngoài manifest.

Khi `expected_events = 0`, không tự kết luận “0 lỗi/100% đạt”; phép chia trả `NULL` nhờ `NULLIF`, cần xác minh batch presence và tính kịp thời. Nếu không có manifest đến cấp event, có thể báo rate **trên observed population**, nhưng phải gắn nhãn giới hạn và đo batch/partition presence độc lập.

### 11.3. Đừng gọi detector precision nếu chưa có ground truth

Giả sử KPI mục tiêu là **phát hiện data defects**, muốn đo:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Phải có tập được gán nhãn đáng tin:

- `TP` là alert đúng về lỗi dữ liệu theo định nghĩa.
- `FP` là alert nhưng dữ liệu không lỗi.
- `FN` là dữ liệu có lỗi mà detector bỏ lỡ.

Trong bộ ví dụ, `e09` và `e15` là **outlier hợp lệ**; việc detector gắn cờ cho chúng hoàn toàn đúng mục tiêu **tìm sự kiện hiếm**, nhưng sẽ là alert không xác nhận lỗi nếu mục tiêu là **tìm data defects**. Không thể lấy `2/3` hay `1/3` rồi tuyên bố precision/recall của một detector chưa có tập nhãn đầy đủ, nhất là khi `e17` đang review và `e10/e11/e12` được phát hiện bởi rule contract độc lập.

## 12. Quy trình điều tra và chất lượng bằng chứng

Một workflow tốt để xử lý `REVIEW_PENDING`:

1. **Chốt bằng chứng:** event ID, raw payload, source release, timestamps, baseline/version và ngưỡng tại lần flag.
2. **Xác minh dữ liệu đầu vào:** kiểu, đơn vị, tiền tệ, trạng thái event, mapping và số 0/decimal.
3. **Đối soát hệ thống độc lập:** hóa đơn, ledger, kho, thanh toán, hợp đồng chiến dịch hoặc registry ngoại lệ.
4. **Kiểm tra trùng lặp và thời gian:** cùng event ID nhiều receipt, CDC revision, correction/tombstone, late arrival.
5. **Kiểm tra ngữ cảnh:** nguồn/channel, mùa vụ, khuyến mại, thay đổi giá hoặc business process.
6. **Phân loại với reason:** `VERIFIED_BUSINESS_EXCEPTION`, `CONFIRMED_DATA_ERROR`, `NEEDS_MORE_EVIDENCE` hoặc `NOT_APPLICABLE` nếu rule vốn không áp dụng.
7. **Ghi owner/decision/evidence:** kết luận được phê duyệt, thời gian hiệu lực và mốc xử lý.
8. **Sửa và replay có kiểm soát:** cập nhật upstream/canonical record hoặc policy, tạo kết quả version mới, giữ lịch sử quyết định trước.

### 12.1. Phân biệt “đã sửa” và “đã hợp lệ”

Khi `e10 = 10.000` vượt trần, không tự thay bằng 1.000 hay 100 chỉ vì đó là giá trị gần ngưỡng hơn. Cần biết:

- `quantity`, `unit_price`, `tax` và `currency` có cho biết cách tính đúng không?
- Có một chứng từ nguồn độc lập nào xác nhận amount?
- Hệ thống nguồn có version correction được duyệt không?
- Thay đổi là **sửa raw mapping**, tạo correction event hay thêm waiver nghiệp vụ?
- Có pipeline downstream đã tiêu thụ số sai cần backfill/reconcile không?

Nếu nguyên nhân chưa rõ, dòng vẫn là `FAIL/OUT_OF_CONTRACT_RANGE`; **không “chữa” bằng winsorization hoặc clipping `min(amount,5000)`** trong dữ liệu tài chính. Clipping có thể hợp lệ trong một **phân tích thống kê dẫn xuất** được ghi nhãn và phê duyệt, nhưng không phải sửa số tiền giao dịch nguồn.

### 12.2. Lỗi dữ liệu bình thường về thống kê

Giả sử `e06` có amount 110 và nằm trong IQR nhưng `quantity=2`, `unit_price=100` mà tổng amount theo contract phải là 200 (chưa tính chiết khấu/tax). Có thể có lỗi dữ liệu rõ ràng dù cờ thống kê vẫn `NOT_FLAGGED`.

Đừng chỉ đào bới các giá trị cực đoan. Kết hợp kiểm tra:

- Cross-field arithmetic với chính sách thuế/chiết khấu đã duyệt.
- Referential integrity với order/customer/product đúng snapshot.
- Uniqueness của source event ID và khóa giao dịch.
- So sánh với hệ thống hạch toán hoặc giao nhận độc lập.
- Rule completeness cho các dòng không được đưa vào điểm thống kê.

### 12.3. Cảnh báo và xử lý tác động

| Nhãn | Có thể publish? | Mức kiểm soát đề xuất |
|---|---|---|
| `ORDINARY_NOT_FLAGGED` | Có nếu các rule bắt buộc khác đạt. | Không coi không bị flag là bảo đảm accuracy. |
| `VERIFIED_BUSINESS_EXCEPTION` | Có theo policy, giữ nhãn. | Lưu evidence, phạm vi và validity; đo outlier riêng. |
| `REVIEW_PENDING` | Phụ thuộc mức tác động/consumer. | Với tài chính cần hold/quarantine; với dashboard quan sát có thể provisional có cảnh báo. |
| `INPUT_DATA_ERROR` | Thông thường chặn bản ghi ảnh hưởng. | Quarantine, sửa nguồn, replay; không tự clamp số. |
| `NOT_EVALUATED_BASELINE` | Không chứng nhận thống kê. | Điều tra baseline/segment; quyết định publish theo rule khác và policy rõ. |
| `SNAPSHOT_INCOMPLETE` | Không chứng nhận coverage toàn tập. | Kiểm tra manifest, watermark, SLA, nguồn đến muộn. |

**Không có một chính sách publish chung cho mọi dataset.** Những bảng dùng ra quyết định tài chính/phân quyền cần gate chặt; dữ liệu ít trọng yếu có thể dùng bản provisional. Nhưng ở mọi trường hợp, trạng thái chưa kết luận **không được trình bày thành `PASS`**.

## 13. Audit, rule version và giám sát theo thời gian

### 13.1. Bằng chứng nên lưu với mỗi sự kiện

```text
run_id / snapshot_id / source_system / tenant_id
source_event_id / representative_ingest_row_id / receipt_count
event_type / channel / currency / source_version
event_at / ingested_at / knowledge_cutoff / evaluated_at
raw_payload_reference / input_value / parsed_value / unit
input_rule_id / input_rule_version / input_outcome / input_reason
anomaly_rule_id / anomaly_rule_version / baseline_version
baseline_population / q1 / q3 / fence_low / fence_high
statistical_flag / observed_score / applicable_segment
exception_code / approval_id / evidence_reference / expiry
business_disposition / reviewer / reviewed_at / owner
publish_status / quarantine_reference / replay_parent_run
```

Không gửi raw payload có thông tin cá nhân hoặc dữ liệu tài chính nhạy cảm vào kênh cảnh báo không phân quyền. Dùng ID và đường dẫn đã được kiểm soát; chỉ giữ nội dung theo retention policy.

### 13.2. Alert đáng theo dõi

| Dấu hiệu | Cách diễn giải có thể | Xử lý |
|---|---|---|
| Outlier rate tăng ngay sau thay parser. | Sai parse đơn vị/decimal hoặc schema. | Kiểm tra nguồn và contract trước khi cho là tăng doanh số thật. |
| Outlier rate tăng cùng chiến dịch đã biết. | Business behavior mới. | Đối chiếu chứng từ, segment/baseline và campaign evidence. |
| Contract FAIL tăng nhưng outlier rate giảm. | Nhiều event không còn được chấm thống kê vì bị loại đầu vào. | Xem input failure và evaluation coverage. |
| Retry tăng đột biến, distinct events không tăng. | Producer/consumer retry hoặc ACK vấn đề. | Kiểm tra idempotency, queue lag và uniqueness. |
| Review backlog tăng, tuổi review vượt SLA. | Thiếu owner/bằng chứng, detector quá nhạy. | Ưu tiên theo tác động, calibrate detector có kiểm soát. |
| Baseline readiness giảm theo phân đoạn. | Nguồn mới, segment mới, dữ liệu train ít. | Không gắn `NOT_FLAGGED` giả; xây baseline được phê duyệt. |
| Một nguồn đột nhiên có 0 event. | Batch/partition thiếu hoặc pipeline lỗi. | Kiểm tra manifest/freshness trước khi công bố 0 outliers. |
| Những giá trị cao nhất bị tự động gán verified. | Evidence validation/approval bị bỏ qua. | Audit approval và ngăn self-approval tự động. |

### 13.3. Reproduce so với re-evaluate

**Reproduce:** dùng cùng tập raw, event ID dedupe policy, source snapshot, input contract, tập baseline, rule/version, cutoff và evidence state **đã biết tại thời điểm run**. Kết quả phải được tái tạo trong giới hạn số học đã công bố.

**Re-evaluate:** khi có chứng từ mới xác minh `e17`, source correction cho `e10` hoặc baseline version mới, tạo **run/version mới** để lưu:

- Quyết định trước và sau;
- Bằng chứng/owner và ngày phê duyệt;
- Những báo cáo downstream cần backfill;
- Số lượng event thay đổi trạng thái.

Không âm thầm viết đè quyết định cũ khiến lịch sử trông như chưa từng có cảnh báo hay dữ liệu sai. Một sự kiện từng **REVIEW_PENDING** có thể trở thành **VERIFIED_BUSINESS_EXCEPTION** mà `statistical_flag = OUTLIER_HIGH` vẫn được giữ nguyên khi baseline không đổi.

## 14. Bài thực hành: tìm dấu hiệu, xác minh nguyên nhân, tránh kết luận vội

Sử dụng bộ **17 receipt / 16 logical events** và baseline tám giao dịch đã xác minh ở mục 5. Tất cả giá trị tiền, mã event và quy tắc đều là dữ liệu đào tạo giả định, không áp trực tiếp cho dữ liệu sản xuất.

### Bài 1 — Phân biệt ba khái niệm

1. Giải thích điểm khác nhau giữa **ngoại lệ thống kê**, **ngoại lệ nghiệp vụ hợp lệ** và **lỗi dữ liệu**. Cho một ví dụ mỗi loại.
2. Với `e09` amount 1.000 có bằng chứng `BULK_ORDER`, các trạng thái input validity, statistical flag và business disposition là gì?
3. Với `e10` amount 10.000 vượt trần 5.000, có được đổi `amount` về 5.000 để record qua quality gate không? Vì sao?
4. Với `e17` amount 160, vượt upper fence nhưng không có chứng từ, có thể kết luận `CONFIRMED_DATA_ERROR` ngay không?
5. Giả sử một record amount 110 sai `customer_id` và ghi nhận nhầm người mua. Nó sẽ bị phát hiện bởi IQR trên amount không? Cần rule nào khác?
6. Vì sao `r13` không được tính là một logical SALE mới dù có một dòng raw riêng?

### Bài 2 — Tính IQR và phân loại số tiền

Baseline có tám số:

```text
90, 95, 100, 100, 105, 110, 120, 130
```

1. Tính `Q1` và `Q3` bằng quy tắc **percentile_cont nội suy**.
2. Tính IQR, lower fence và upper fence với `k=1,5`.
3. Phân loại `75`, `98`, `133,125`, `160`, `400` và `1000` nếu chỉ xét thống kê trên các giá trị hợp lệ.
4. Nếu thêm một `SALE` amount `0` (hợp lệ theo contract), nó có thể là statistical outlier không? Điều đó chứng minh lỗi hay không?
5. Với `amount=NULL` hoặc `amount=10.000`, tại sao phải kiểm tra contract trước rồi mới chấm IQR?
6. Nếu chỉ có bảy baseline samples nhưng cấu hình `minBaselineCount=8`, statistical flag đúng là gì?

### Bài 3 — Đối chiếu SQL và Java

1. Chạy SQL `WITH raw(...)` mục 7 và Java `SalesAnomalyClassifier` mục 10. Hai bên phải cho bao nhiêu **logical events**? Số receipt của `e05`?
2. Kiểm tra các event nào là `OUTLIER_HIGH`, event nào `INPUT_DATA_ERROR`, event nào `REVIEW_PENDING`.
3. Thay amount `r13` từ `105` thành `106` nhưng giữ event ID `e05`. SQL preflight và Java phải phản ứng ra sao?
4. Đảo thứ tự danh sách Java. Kết quả có thay đổi không nếu đầu vào logic vẫn như cũ?
5. Thử `e15` amount 400 nhưng gỡ `evidenceVerified`; cờ thống kê có đổi không? Business disposition thay đổi thế nào?
6. Thử `e09` amount 6.000 với evidence vẫn verified. Có được dùng `BULK_ORDER` để làm contract PASS không?
7. So sánh ngưỡng tính bằng `percentile_cont(... double precision)` và `BigDecimal`; cần policy gì với giá trị đúng trên ranh giới?

### Bài 4 — Đọc KPI đúng mẫu số

1. Cho biết raw receipt count, distinct logical events và raw retry surplus.
2. Tính input contract failure rate **trên logical events**.
3. Tính statistical flag rate **trên input-valid logical events**.
4. Tính verified business exception rate và pending-review rate **trên input-valid logical events**.
5. Nếu manifest cho biết phải có **20 logical events** mà hiện chỉ có 16 event được nhận/kiểm tra như ví dụ, tính input evaluation coverage trên expected population.
6. Giải thích vì sao không cộng 18,75% input failures với 23,08% outliers và gọi là “tổng tỷ lệ lỗi”.
7. Có thể tính precision/recall của detector tìm **data defects** từ những tỷ lệ này không? Dữ liệu còn thiếu là gì?

### Bài 5 — Nghiệp vụ, drift và quality gate

Một đối tác mới đổi đơn vị tiền từ đồng sang nghìn đồng nhưng chưa cập nhật mapping ở pipeline. Hầu hết amount tăng gấp 1.000. Cùng lúc có chiến dịch khuyến mại hợp lệ, khiến một số đơn tăng từ 100 lên 400.

1. Cả hai sự kiện có thể tạo spike ở outlier rate. Cần bằng chứng nào để phân biệt **sai đơn vị dữ liệu** với **dịch chuyển nghiệp vụ hợp lệ**?
2. Nếu tự huấn luyện lại baseline bằng toàn bộ batch đang sai đơn vị, điều gì có thể xảy ra?
3. Đề xuất bộ rule không lệ thuộc detector: schema/unit validity, quantity × price, ledger reconciliation, source version, duplicate check và batch presence.
4. Trong một luồng dữ liệu tài chính, xử lý `REVIEW_PENDING` và `INPUT_DATA_ERROR` khác nhau thế nào?
5. Nếu một reviewer phê duyệt ngoại lệ chỉ cho chiến dịch ngày 10/12, liệu quyết định ấy có tự áp cho tất cả giao dịch trong tháng sau không? Cần metadata nào?
6. Sau khi nguồn sửa lỗi đơn vị, vì sao cần tạo run/version mới và không nên xóa kết quả cảnh báo cũ?

### Bài 6 — Thiết kế bảng kết quả

Hãy thiết kế bảng `dq_anomaly_event_results` với khóa cuối duy nhất theo `(run_id, source_system, source_event_id, rule_version)`; giữ riêng bảng `dq_anomaly_attempts`. Đề xuất các trường:

- `input_outcome`, `input_reason`, `statistical_flag` và `business_disposition`;
- `baseline_version`, `q1`, `q3`, `lower_fence`, `upper_fence`, `baseline_count`;
- `evidence_reference`, `reviewer`, `reviewed_at`, `approval_expiry`;
- `representative_ingest_row_id`, `raw_receipt_count` và `raw_payload_reference`;
- `as_of`, `knowledge_cutoff`, `checked_at` và `source_release`.

Từ thiết kế đó, nêu ít nhất ba **database constraints/quality gates** để không ghi hai kết quả cuối cho cùng event, không tự công bố review chưa xong và không dùng baseline chưa phê duyệt.

## 15. Đáp án và lời giải

### 15.1. Bài 1 — Không gộp cờ thống kê với kết luận lỗi

| Sự kiện | Contract outcome | Statistical flag | Disposition |
|---|---|---|---|
| `e09` amount 1.000 | `PASS` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e10` amount 10.000 | `FAIL` trần 5.000 | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e11` amount −20 | `FAIL` vì SALE âm | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e12` amount null | `FAIL` completeness | `NOT_EVALUATED_INPUT` | `INPUT_DATA_ERROR` |
| `e15` amount 400 | `PASS` | `OUTLIER_HIGH` | `VERIFIED_BUSINESS_EXCEPTION` |
| `e17` amount 160 | `PASS` | `OUTLIER_HIGH` | `REVIEW_PENDING` |

`e10` **không được tự clip thành 5.000**. Không có nguồn xác minh số tiền thật, và clip sẽ làm mất bằng chứng sai. `e17` chỉ có cờ cần điều tra; chưa đủ lý do `CONFIRMED_DATA_ERROR`. Một amount 110 vẫn có thể sai customer ID hoặc trùng event, nên cần rule referential integrity, consistency, accuracy và uniqueness riêng. `r13` là receipt retry đã chứng minh của `e05`, không thêm đơn mới.

### 15.2. Bài 2 — IQR theo nội suy

\[
Q_1=98{,}75,\quad
Q_3=112{,}50,\quad
\mathrm{IQR}=13{,}75
\]

\[
\mathrm{LowerFence}=78{,}125,
\qquad
\mathrm{UpperFence}=133{,}125
\]

| Amount | Thống kê nếu input hợp lệ | Giải thích |
|---:|---|---|
| 75 | `OUTLIER_LOW` | Thấp hơn 78,125. |
| 98 | `NOT_FLAGGED` | Bên trong khoảng. |
| 133,125 | `NOT_FLAGGED` | Bằng ngưỡng, rule dùng `<` / `>` nghiêm ngặt. |
| 160 | `OUTLIER_HIGH` | Vượt 133,125. |
| 400 | `OUTLIER_HIGH` | Vượt 133,125; có thể hợp lệ với campaign. |
| 1.000 | `OUTLIER_HIGH` | Vượt 133,125; có thể hợp lệ với bulk order. |

`SALE amount=0` hợp lệ theo contract `0..5.000` nhưng dưới lower fence, nên **`OUTLIER_LOW`**, chưa chứng minh sai. `NULL` không có giá trị để tính IQR; `10.000` bị loại vì vi phạm trần trước. Nếu baseline còn bảy điểm mà min count là 8, `statistical_flag = NOT_EVALUATED_BASELINE` cho giá trị input PASS, không tự lấy `NOT_FLAGGED`.

### 15.3. Bài 3 — Kết quả SQL và Java

- Có **16** kết quả logical event từ **17** receipt; `e05` có `raw_receipts/receiptCount = 2` và đại diện kỹ thuật `r05`.
- `OUTLIER_HIGH` gồm `e09`, `e15`, `e17`.
- `INPUT_DATA_ERROR` gồm `e10`, `e11`, `e12`.
- `REVIEW_PENDING` gồm `e17`.
- Nếu amount r13 là 106, event e05 có **cùng ID nhưng payload conflict**. Java ném lỗi preflight `CONFLICTING_EVENT_PAYLOAD`; SQL preflight phát hiện `payload_variants > 1`. Pipeline production ghi `NOT_EVALUATED` và cách ly evidence, không được âm thầm loại nhóm khỏi mẫu số coverage.
- Đảo thứ tự input không đổi kết quả theo event ID. Nếu gỡ bằng chứng của e15, statistical flag vẫn `OUTLIER_HIGH` nhưng disposition chuyển sang `REVIEW_PENDING`.
- `BULK_ORDER` không có quyền vô hiệu hóa trần 5.000 trong contract của bài; amount 6.000 vẫn là input `FAIL`.
- Khi so SQL và Java phải dùng cùng cutoff, baseline, quy tắc nội suy, mức làm tròn và toán tử `>`/`<` tại ranh giới. Nếu số học `double precision` làm khác cực nhỏ, quy tắc quyết định nên được thiết kế thống nhất và kiểm thử golden values.

### 15.4. Bài 4 — Đúng population

| KPI | Phép tính | Kết quả |
|---|---|---:|
| Physical receipt count | `17` | **17** |
| Logical event count | `17 - 1 retry` | **16** |
| Verified retry surplus | `1/17` | **≈ 5,88% receipts** |
| Input failure rate | `3/16` | **18,75%** |
| Statistical flag rate | `3/13` | **≈ 23,08%** |
| Verified business exception rate | `2/13` | **≈ 15,38%** |
| Pending review rate | `1/13` | **≈ 7,69%** |
| Input evaluation coverage nếu expected=20 | `16/20` | **80%** |

Các tỷ lệ này không được cộng trực tiếp vì khác mẫu số. Tập 13 input PASS đã được chấm IQR hoàn toàn nên **statistical coverage trên các event hợp lệ đã nhận = 100%**; nhưng khi manifest expected=20, **event presence** chỉ 80%. Precision/recall yêu cầu ground truth: biết những alert nào thật sự là dữ liệu sai và những dữ liệu sai nào detector bỏ lỡ. Nhãn `VERIFIED_BUSINESS_EXCEPTION` không phải một điểm `FAIL` accuracy.

### 15.5. Bài 5 — Điều tra nguyên nhân và quản lý phiên bản

Việc đơn vị tiền đổi mà mapping chưa cập nhật gây **lỗi contract/schema hoặc unit conversion**, không phải sự thay đổi doanh số hợp lệ. Đối chiếu dữ liệu nguồn, `quantity × price`, đơn vị, currency, ledger, source release và các bản ghi theo thời gian. Chiến dịch hợp lệ cần approval/evidence áp dụng đúng event ID, thời hạn, sản phẩm/khách và giá trị, dù nó vẫn gây anomaly flag.

Nếu tự huấn luyện baseline trên cả batch đang lỗi, IQR/mean có thể thay đổi theo lỗi, làm giảm độ nhạy phát hiện những event tiếp theo (**baseline contamination**). Với luồng tài chính, input `FAIL` thường phải quarantine/chặn publish và sửa upstream; `REVIEW_PENDING` cần quy trình hold hoặc publish provisional **chỉ khi business policy cho phép**. Phê duyệt chiến dịch ngày 10/12 không tự áp sang tháng sau; lưu hiệu lực, owner, scope, `approval_id` và policy version.

Sau sửa lỗi, tạo **re-evaluate run** để ghi kết quả mới, giữ run cũ cho audit và lập kế hoạch backfill/reconciliation với các consumer đã nhìn thấy giá trị sai.

### 15.6. Bài 6 — Ràng buộc dữ liệu và gate

Các quy tắc khả thi:

1. `UNIQUE(run_id, source_system, source_event_id, rule_version)` trên bảng kết quả cuối, không để attempts nhân bản mẫu số.
2. `CHECK` hoặc enum cho `input_outcome`, `statistical_flag`, `business_disposition`; có logic kiểm tra cặp trạng thái hợp lệ, ví dụ `INPUT_DATA_ERROR` phải có input `FAIL` và reason rõ.
3. Trước khi publish `VERIFIED_BUSINESS_EXCEPTION`, kiểm tra `evidence_reference`, `approval_state`, scope, hiệu lực và quyền reviewer từ registry.
4. Với `REVIEW_PENDING` hoặc `NOT_EVALUATED_BASELINE`, không tự ghi final `PASS accuracy`; ghi quyết định publish/quarantine riêng.
5. `baseline_version` phải là **một version APPROVED phù hợp source/segment/time**; chồng hiệu lực hoặc thiếu baseline làm run chưa được chứng nhận.
6. Dùng `run_id`, `source_release`, `knowledge_cutoff` và `rule_version` làm bằng chứng reproduce; chặn tự overwrite kết quả cũ.

## 16. Checklist triển khai phát hiện bất thường vào DATA_QUALITY

1. **Chốt định nghĩa:** statistical outlier, business exception, input data defect và review chưa kết luận là các khái niệm khác nhau.
2. **Đúng grain:** đo logical events, không đếm các receipt retry như những giao dịch mới.
3. **Đúng population:** nguồn, tenant, channel, event type, tiền tệ, đơn vị, thời gian và mục đích consumer.
4. **Kiểm tra đầu vào trước thống kê:** key, completeness, validity, uniqueness, referential integrity và sự thống nhất đơn vị.
5. **Giữ baseline đã phê duyệt:** version, phân đoạn, cutoff, cỡ mẫu, cách chọn thời kỳ và phạm vi.
6. **Không để dữ liệu lỗi huấn luyện detector:** tránh contamination, circular evaluation và leakage từ tương lai.
7. **Công bố phương pháp:** IQR/z-score/MAD/percentiles, nội suy, `k` hoặc threshold, đơn vị và ý nghĩa thống kê.
8. **Có xử lý baseline không đủ:** `NOT_EVALUATED` và giảm coverage, không “mặc định bình thường”.
9. **Gắn nhãn outlier là tín hiệu:** không tự suy gian lận, lỗi dữ liệu hay vi phạm hợp đồng từ cờ thống kê.
10. **Xác minh ngoại lệ nghiệp vụ:** lý do, evidence, owner, phạm vi và hiệu lực; không cho label upstream tự bypass rule.
11. **Không chữa bằng cách clip số:** giữ raw, điều tra mapping/đơn vị và tạo correction có provenance.
12. **Giữ nhiều trục kết quả:** contract outcome, statistical flag và business disposition cần độc lập.
13. **Đo đúng mẫu số:** raw receipts, logical events, contract-valid events, expected population và số chưa đánh giá.
14. **Theo dõi drift:** nguồn mới, chính sách giá, chiến dịch, thay đơn vị, holiday, lỗi batch hoặc schema.
15. **Hậu kiểm với chứng cứ độc lập:** số tiền, thuế, số lượng, ledger, customer/product references và dữ liệu lịch sử.
16. **Vận hành được:** quality gate, review SLA, quarantine, lineage, audit, alerts, owner và versioned replay.

**Ghi nhớ:** **Ngoại lệ thống kê** chỉ nói rằng một giá trị **khác biệt so với baseline**; **ngoại lệ nghiệp vụ** là một sự kiện hiếm có **ngữ cảnh và chứng cứ hợp lệ**; **lỗi dữ liệu** cần được kết luận từ **hợp đồng, kiểm tra chéo hoặc nguồn xác minh**. Ba khái niệm không thay thế nhau. Khi tách preflight, điểm bất thường và quyết định review, rồi đo đúng mẫu số trong SQL/Java, hệ thống **DATA_QUALITY** sẽ phát hiện tín hiệu quan trọng mà không vô tình xóa dữ liệu đúng hoặc hợp thức hóa dữ liệu sai.
