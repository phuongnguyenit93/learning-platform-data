# Phân tích phân bố số, phân bố phân loại và độ lệch phân bố

## 1. Hai snapshot cùng số bản ghi nhưng có thể rất khác nhau

Một pipeline thuộc module **DATA_QUALITY** ghi nhận doanh số mỗi ngày. Hôm qua có 12 giao dịch, hôm nay cũng có 12 giao dịch. Kiểm tra `COUNT(*)` cho thấy số lượng **không đổi**; các cột `amount`, `channel` đều không null, đúng kiểu và qua được các quy tắc định dạng. Liệu chất lượng dữ liệu có chắc chắn không đổi?

Không. Có thể xảy ra đồng thời:

- Hôm qua có **6/12** giao dịch dưới 100 đơn vị tiền, hôm nay chỉ còn **2/12**.
- Hôm qua có **2/12** giao dịch từ 200 trở lên, hôm nay tăng thành **6/12**.
- Tỷ trọng nguồn `WEB` từ **50%** giảm xuống **25%**.
- Một kênh mới `PARTNER` xuất hiện với **2/12** giao dịch, trong khi snapshot tham chiếu không có kênh ấy.

Những biến đổi đó được gọi chung là **dịch chuyển phân bố (distribution drift)** khi phân bố được quan sát trong giai đoạn cần kiểm tra khác với phân bố tham chiếu theo một thước đo đã chọn. Drift có thể là **thay đổi nghiệp vụ hợp lệ**, **tác động của mùa vụ/campaign** hoặc **dấu hiệu pipeline có lỗi**, ví dụ lọc thiếu đơn hàng WEB, nhân bản giao dịch PARTNER, thay đổi đơn vị tiền hoặc ánh xạ kênh sai.

**Drift là tín hiệu cần điều tra, không tự động là một bản ghi sai.** Một lô dữ liệu có thể không thiếu bản ghi nhưng giá trị bị đổi đơn vị; ngược lại, phân bố có thể thay đổi hợp lệ khi cơ cấu khách hàng thực sự biến động. Muốn kết luận cần kiểm tra grain, completeness, validity, uniqueness, consistency, accuracy và timeliness cùng bằng chứng nguồn.

Trong chương **Phân bố và biến động**, bài này hướng dẫn phân tích hai loại dữ liệu khác nhau:

1. **Biến số (numerical):** số tiền, thời lượng, số lượng, điểm đánh giá, thời gian phản hồi.
2. **Biến phân loại (categorical):** nguồn, kênh, mã trạng thái, nhóm sản phẩm, phương thức thanh toán.

Sau đó ta so sánh hai phân bố bằng bảng đếm, tỷ trọng, các phân vị, **Total Variation Distance (TVD)** và **Population Stability Index (PSI)**, đồng thời nhận diện các giới hạn của phép so sánh.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Chốt **population, grain, segment, snapshot/cutoff và baseline version** trước khi so sánh phân bố.
2. Phân tích phân bố số bằng histogram, min/max, mean/median, phân vị và mức thiếu dữ liệu.
3. Phân tích phân bố phân loại bằng tần suất, tỷ trọng, hạng mục mới/mất, missing và cardinality.
4. Tính TVD, PSI; biết cách xử lý bin/categorical có xác suất bằng 0 mà không che dữ liệu.
5. Phân biệt **dịch chuyển cơ cấu nhóm** với **dịch chuyển trong từng nhóm**, drift thật với lỗi dữ liệu và sai khác do ngẫu nhiên mẫu nhỏ.
6. Thực hiện trên **PostgreSQL** và **Java 17**, sau đó xây metric, cảnh báo, quality gate và quy trình review/replay có thể kiểm toán.

## 2. Preflight: phải so hai tập dữ liệu thực sự tương thích

Trước khi đo drift, xác định **đơn vị quan sát**. Một receipt vào message broker không nhất thiết bằng một giao dịch logic; một giao dịch được cập nhật ba lần có thể cho ba event raw. Nếu baseline đã dedupe nhưng current chưa dedupe, histogram current bị méo do retry chứ không phải do kinh doanh.

Hợp đồng minh họa:

| Yếu tố | Baseline | Current | Điều kiện đối chiếu |
|---|---|---|---|
| Grain | Một giao dịch `SALE` logic. | Một giao dịch `SALE` logic. | Cùng ý nghĩa ID, đã xử lý retry và revision. |
| Nguồn | Feed POS đã chốt. | Cùng loại feed POS đã chốt. | Không trộn feed khác contract. |
| Loại tiền | `VND`, đơn vị minh họa thống nhất. | `VND`, cùng đơn vị. | Không so trực tiếp các tiền tệ/đơn vị khác. |
| Trường số | `amount` đã parse kiểu số. | Cùng định nghĩa `amount`. | Không đổi gross thành net hoặc đồng thành nghìn đồng. |
| Trường phân loại | `channel` theo taxonomy v1. | Taxonomy v1 hoặc có mapping v2 được duyệt. | Không so raw label khác định nghĩa. |
| Thời gian | Kỳ tham chiếu đã đóng. | Kỳ quan sát đã đóng. | Có `as_of`, business calendar, watermark và cutoff. |
| Chính sách | `distribution_rule_version` cố định. | Cùng chính sách đánh giá. | Binning, xử lý missing và category mapping cùng version. |

### 2.1. Ba tập phải tách rõ

- **Expected population:** toàn bộ giao dịch/partition được kỳ vọng theo manifest, lịch và hợp đồng nguồn.
- **Observed population:** những dòng/sự kiện đã nhận và parse được.
- **Eligible population:** những sự kiện đã qua preflight và **đủ điều kiện** vào phép đo cụ thể.

Ví dụ một batch kỳ vọng 1.000 giao dịch nhưng chỉ nhận 800, trong đó 50 amount null. Histogram số tiền chỉ có tối đa **750 giá trị hợp lệ**; nếu báo drift từ 750 điểm mà không có **presence 800/1000** và **amount coverage 750/1000**, có thể bỏ qua một lỗi thiếu dữ liệu hệ thống.

Các rule liên quan:

| Rule | Việc kiểm tra | Vì sao phải làm trước drift? |
|---|---|---|
| `DQ-KEY` | `event_id`, `source` và grain đầy đủ/duy nhất. | Tránh retry nhân bản một phần phân bố. |
| `DQ-VALUE` | `amount` đúng kiểu, đơn vị, miền nghiệp vụ. | Tránh lỗi parse hoặc số sentinel làm lệch histogram. |
| `DQ-CATEGORY` | `channel` theo taxonomy, có mapping/version. | Tránh biến rename thành “kênh mới” giả. |
| `DQ-PRESENCE` | Manifest/partition/expected event count. | Phát hiện phần dữ liệu vắng hoàn toàn. |
| `DQ-TIMELINESS` | Source snapshot đủ và đã qua cutoff. | Không lấy current mới nhận một nửa ngày so cả ngày baseline. |
| `DQ-DRIFT` | Chỉ tính khi hai tập có cơ sở so sánh. | Phân biệt `PASS/FLAGGED` với `NOT_EVALUATED`. |

**Không tự loại giá trị cực đoan khỏi current để drift trông nhỏ hơn.** Bản ghi vi phạm contract cần lưu ở nhóm **input FAIL**, có lineage riêng; bản ghi cao nhưng hợp lệ vẫn phải được phản ánh trong phân bố và có thể điều tra theo rule outlier độc lập.

### 2.2. Chọn baseline có phiên bản

Baseline có thể là:

- Một ngày/tuần cùng lịch nghiệp vụ, đã được phê duyệt.
- Trung bình phân bố theo các ngày tương đương (ví dụ cùng thứ trong tuần), có kiểm soát nguồn.
- Một phiên bản phân bố reference do data owner chốt trước khi chạy current.
- Một chuỗi rolling windows có quy tắc cập nhật đủ chậm và không dùng dữ liệu đang bị điều tra để “chữa” ngưỡng.

Không lấy chính toàn bộ current để tạo lại baseline rồi tuyên bố không có drift (**data leakage/baseline contamination**). Để tái hiện một lần đánh giá, lưu `baseline_version`, `training_start/end`, `training_cutoff`, `segment_key`, `bin_spec_version` và `evaluated_at`.

## 3. Bộ dữ liệu đào tạo: 12 giao dịch tham chiếu và 12 giao dịch hiện tại

Hai kỳ đều thuộc cùng một tenant, nguồn POS, event type `SALE`, đơn vị tiền VND và snapshot đã chốt. Các ID là **logical transaction IDs** duy nhất trong từng kỳ, không phải 24 receipt retry.

| Baseline ID | amount | channel | Current ID | amount | channel |
|---|---:|---|---|---:|---|
| `B01` | 50 | WEB | `C01` | 50 | WEB |
| `B02` | 60 | WEB | `C02` | 60 | WEB |
| `B03` | 70 | WEB | `C03` | 100 | WEB |
| `B04` | 80 | WEB | `C04` | 105 | APP |
| `B05` | 90 | WEB | `C05` | 110 | APP |
| `B06` | 95 | WEB | `C06` | 130 | APP |
| `B07` | 100 | APP | `C07` | 205 | STORE |
| `B08` | 110 | APP | `C08` | 220 | STORE |
| `B09` | 120 | APP | `C09` | 240 | STORE |
| `B10` | 130 | APP | `C10` | 260 | STORE |
| `B11` | 210 | STORE | `C11` | 300 | PARTNER |
| `B12` | 220 | STORE | `C12` | 350 | PARTNER |

**Quan sát ban đầu:** số lượng giao dịch cả hai kỳ đều 12; `amount` và `channel` đều có mặt, không âm, mã kênh là nhãn hợp lệ trong bộ dữ liệu giả định. Dù vậy, cấu trúc giá trị đã đổi. Việc current có `PARTNER` chỉ được coi là **category mới trong reference**, chưa đủ bằng chứng là sai taxonomy.

### 3.1. Đừng biến dataset 24 dòng thành định luật thống kê

Mỗi kỳ chỉ có 12 giao dịch. Số lượng này đủ để **học cách tính**, nhưng nhỏ để kết luận khác biệt có ý nghĩa vận hành trên một hệ thống thật. Một vài dòng thêm/bớt có thể làm tỷ trọng đổi mạnh. Trong production, cần ngưỡng số mẫu, đánh giá độ nhạy và ít nhất một cách đối chiếu uncertainty với cùng loại thời kỳ.

## 4. Phân tích phân bố số: hình dạng quan trọng hơn số trung bình

### 4.1. Thống kê mô tả

Khi giá trị đã parse đúng kiểu và cùng đơn vị:

| Statistic | Baseline | Current | Cách hiểu |
|---|---:|---:|---|
| Số giá trị hợp lệ | 12 | 12 | Đều đầy đủ trong ví dụ. |
| Min | 50 | 50 | Biên dưới không đổi. |
| Max | 220 | 350 | Biên trên tăng. |
| Mean | **111,25** | **177,50** | Mức trung bình tăng **66,25**. |
| Median (P50) | **97,50** | **167,50** | Trung vị tăng **70**. |
| P90 (nội suy liên tục) | **202** | **296** | Đuôi trên tăng đáng kể. |

Mean tính bằng tổng giá trị chia số giá trị hợp lệ. Median chia dãy đã sắp thành hai nửa; với 12 số, là trung bình vị trí 6 và 7. P90 trong ví dụ dùng **`percentile_cont(0.9)`** với nội suy vị trí 0-based `(n−1)×0,9 = 9,9`:

- Baseline: giữa giá trị thứ 10 (`130`) và 11 (`210`): `202`.
- Current: giữa giá trị thứ 10 (`260`) và 11 (`300`): `296`.

**Không chỉ nhìn mean.** Mean có thể tăng vì một số ít giao dịch rất lớn; median, phân vị, histogram, độ lệch chuẩn và số điểm cực đoan giúp nhận biết liệu cả phân bố di chuyển hay chỉ đuôi thay đổi.

### 4.2. Histogram với bin cố định

Chọn ba khoảng **cố định từ hợp đồng phân tích**, cùng dùng cho cả hai kỳ:

- `LOW`: `[0,100)`, bao gồm 0 đến dưới 100.
- `MID`: `[100,200)`, bao gồm 100 đến dưới 200.
- `HIGH`: `[200,+∞)`, từ 200 trở lên.

Vì đây là dữ liệu `SALE` đã qua rule không âm, các số âm thuộc **input FAIL**, không được xếp nhầm vào LOW.

| Bin amount | Baseline count | Baseline share | Current count | Current share |
|---|---:|---:|---:|---:|
| `LOW [0,100)` | 6 | 50,00% | 2 | 16,67% |
| `MID [100,200)` | 4 | 33,33% | 4 | 33,33% |
| `HIGH >=200` | 2 | 16,67% | 6 | 50,00% |
| **Tổng** | **12** | **100%** | **12** | **100%** |

```mermaid
flowchart LR
    A["Baseline: 6 LOW / 4 MID / 2 HIGH"] --> B["Cùng 3 khoảng cố định"]
    C["Current: 2 LOW / 4 MID / 6 HIGH"] --> B
    B --> D["So tỷ trọng từng khoảng, không chỉ count"]
    D --> E["TVD, PSI, cảnh báo và điều tra"]
```

**Vì sao cố định bin?** Nếu mỗi kỳ tự lấy ba khoảng bằng các phân vị **riêng của chính kỳ đó**, mỗi histogram có thể luôn có khoảng 1/3 số giao dịch ở mỗi nhóm, từ đó che mất dịch chuyển giá trị thực. Bin phải được định nghĩa trước hoặc theo **baseline version**, rồi tái sử dụng cho current.

**Hai ranh giới dễ sai:** amount `100` thuộc MID, không thuộc LOW; amount `200` thuộc HIGH, không thuộc MID. Dùng khoảng nửa mở như `[100,200)` và test các giá trị đúng ranh giới. Ghi rõ bin vô hạn, out-of-domain và số hàng chưa có amount.

### 4.3. Chọn bin như thế nào?

| Chiến lược | Điểm mạnh | Rủi ro |
|---|---|---|
| Ngưỡng nghiệp vụ cố định, ví dụ 100/200. | Giải thích dễ, tái hiện đơn giản. | Có thể quá thô, bỏ qua thay đổi nhỏ trong bin. |
| Equal-width từ một miền cố định. | So đều trên trục số. | Phân bố lệch mạnh tạo nhiều bin rỗng. |
| Quantile bins **tính một lần trên baseline**. | Cân bằng số mẫu baseline nếu đủ dữ liệu. | Nhiều giá trị bằng nhau có thể tạo biên trùng; phải xử lý. |
| Bins theo log scale cho giá trị dương. | Hữu ích với phân bố đuôi dài. | Không trực tiếp áp cho 0/âm; cần policy đặc biệt. |
| Nhiều bins với min-sample policy. | Nhìn chi tiết hơn. | PSI trở nên nhạy với mẫu nhỏ và xác suất bằng 0. |

Đối với một mô hình giữ số thập phân tiền, không thay `amount` thật bằng trung điểm bin khi publish. Histogram là **bản tóm tắt dẫn xuất**, không phải thao tác sửa giá trị nguồn.

## 5. Phân bố phân loại: nhãn mới cũng là một tín hiệu

Với biến `channel`, điều quan trọng không phải trung bình mà là **frequency, share, tập giá trị hợp lệ, nhãn mới, nhãn biến mất và missing rate**.

| Channel | Baseline count | Baseline share | Current count | Current share | Thay đổi tỷ trọng |
|---|---:|---:|---:|---:|---:|
| WEB | 6 | 50,00% | 3 | 25,00% | −25,00 điểm % |
| APP | 4 | 33,33% | 3 | 25,00% | −8,33 điểm % |
| STORE | 2 | 16,67% | 4 | 33,33% | +16,67 điểm % |
| PARTNER | 0 | 0,00% | 2 | 16,67% | +16,67 điểm % |
| **Tổng** | **12** | **100%** | **12** | **100%** | **0** |

Những điều cần điều tra:

- **PARTNER mới:** có phải kênh mới được doanh nghiệp mở, hay producer bắt đầu gửi mã sai?
- **WEB giảm:** nhu cầu dịch sang APP/STORE hay pipeline WEB bị mất dữ liệu?
- **STORE tăng:** xu hướng nghiệp vụ thật hay duplicate/retry chỉ xảy ra ở STORE?
- **APP giữ số lượng gần bằng:** tỷ trọng giảm vì tổng cơ cấu thay đổi; cần nhìn cả số lượng và tỷ trọng.

### 5.1. Categorical domain và giá trị chưa từng thấy

Phân biệt:

1. **Known category**: có trong danh mục hợp lệ, dù baseline trước đó chưa có quan sát.
2. **Newly observed category**: mới xuất hiện trong current so với baseline.
3. **Unknown/invalid category**: không thuộc taxonomy contract của phiên bản đang áp dụng.
4. **Missing category**: `NULL` hoặc empty value, tùy policy.
5. **Retired category**: từng có ở baseline nhưng current không có; có thể do thay tên/migration hoặc vắng dữ liệu.

Một `PARTNER` mới là **unseen-in-reference**, nhưng **không tự là invalid**. Nếu taxonomy v2 bổ sung PARTNER, cần kiểm tra mapping v1→v2 và có thể so ở **common taxonomy** hoặc phân chia giai đoạn trước–sau version change.

### 5.2. Missing là một nhóm phân tích, không phải khóa định danh

Để profiling, có thể đếm một bucket **`MISSING_CHANNEL`** cho những dòng thiếu channel; tuy nhiên không được coi hai bản ghi thiếu channel là cùng thực thể hoặc cùng khóa nghiệp vụ.

Trong SQL, `GROUP BY channel` có thể gom các `NULL` thành một nhóm thống kê; khi JOIN các bảng đếm hãy dùng `IS NOT DISTINCT FROM` cho **tập bucket thống kê**. Không dùng `COALESCE(channel,'UNKNOWN')` làm khóa khi `UNKNOWN` có thể là một nhãn thật; tạo bucket typed/flag missing riêng nếu có nguy cơ collision.

### 5.3. Cardinality và nhóm hiếm

Một cột `product_id` có hàng triệu giá trị phân loại khác nhau không thích hợp để tạo mỗi ID thành một bucket PSI đơn giản. Có thể dùng:

- Tập category được taxonomy phê duyệt.
- `TOP-K` theo **baseline cố định** cùng một bucket `OTHER` cho phần còn lại.
- Các nhóm phân cấp có ý nghĩa nghiệp vụ, ví dụ ngành hàng hoặc vùng.
- Tỷ lệ **unseen category**, cardinality và entropy như KPI bổ sung.

Nếu lấy TOP-K riêng trong từng kỳ, tên các bucket thay đổi và phép so có thể sai. `OTHER` cũng cần định nghĩa cố định để không che một category mới quan trọng.

## 6. Đo độ lệch phân bố: TVD, PSI và những giới hạn

Ký hiệu `p_i` là tỷ trọng **baseline**, `q_i` là tỷ trọng **current** trên **cùng tập bucket**; tổng mỗi bộ tỷ trọng bằng 1. Phải thống nhất cách xử lý missing/invalid và đủ dân số quan sát.

### 6.1. Total Variation Distance — TVD

\[
\mathrm{TVD}(P,Q)
=\frac{1}{2}\sum_{i=1}^{K}|p_i-q_i|
\]

TVD nằm trong khoảng `[0,1]`; bằng 0 khi các tỷ trọng bucket giống hệt nhau. Không âm, đối xứng, **không gặp lỗi log(0)** nên phù hợp khi phân bố categorical có category mới. TVD là sự khác biệt trên các **bucket đã chọn**, không cho biết nguyên nhân.

Từ histogram số tiền:

\[
\mathrm{TVD}_{\mathrm{amount}}
=\tfrac12\left(
|\tfrac12-\tfrac16|+
|\tfrac13-\tfrac13|+
|\tfrac16-\tfrac12|
\right)=\tfrac13\approx0{,}3333
\]

Từ phân bố channel:

\[
\mathrm{TVD}_{\mathrm{channel}}
=\tfrac12\left(
|\tfrac12-\tfrac14|+
|\tfrac13-\tfrac14|+
|\tfrac16-\tfrac13|+
|0-\tfrac16|
\right)=\tfrac13\approx0{,}3333
\]

Hai TVD tình cờ bằng nhau trong ví dụ nhưng **không có nghĩa hai dạng dịch chuyển giống nhau**: một biến là số tiền rời rạc hóa theo ba khoảng, một biến là kênh bốn nhãn.

### 6.2. Population Stability Index — PSI

Một định nghĩa phổ biến:

\[
\mathrm{PSI}(P,Q)
=\sum_{i=1}^{K}(q_i-p_i)
\ln\left(\frac{q_i}{p_i}\right)
\]

Khi `p_i>0` và `q_i>0` cho mọi bucket, mỗi thành phần không âm và PSI bằng 0 khi hai phân bố bucket bằng nhau. Dùng **log tự nhiên** và cùng quy ước `q_i-p_i`/`q_i/p_i`.

Với histogram ba bin:

\[
\mathrm{PSI}_{\mathrm{amount}}
=\tfrac13\ln(3)+\tfrac13\ln(3)
=\tfrac23\ln(3)\approx0{,}7324
\]

Đây là một **kết quả mô tả trên 12+12 dòng**, không chứng minh có lỗi chất lượng hoặc độ tin cậy thống kê cao. Những quy tắc truyền miệng như “PSI vượt 0,1 cần xem xét, vượt 0,25 là nghiêm trọng” chỉ là **heuristic theo ngành/ứng dụng**, không phải ngưỡng phổ quát. Threshold phải được hiệu chuẩn trên lịch sử, khối lượng mẫu và mức rủi ro consumer.

**Vấn đề xác suất 0:** kênh PARTNER có `p=0`, `q=1/6`. Khi đó `ln(q/p)` không xác định hữu hạn; **PSI thô không có giá trị hữu hạn**. Không được tính bỏ qua bucket PARTNER rồi coi phần còn lại là PSI đầy đủ.

Các lựa chọn có giải trình:

1. Dùng **TVD** cho categorical và báo `NEW_CATEGORY_RATE = 2/12` độc lập; để `PSI_RAW = N/A_ZERO_REFERENCE_SHARE`.
2. Nếu hợp đồng yêu cầu PSI hữu hạn, dùng **smoothing có version** trên **hợp của các bucket**: `p_i'=(n_{B,i}+\alpha)/(N_B+\alpha K)`, `q_i'=(n_{C,i}+\alpha)/(N_C+\alpha K)`, với `α>0`, `K` cố định. Phải lưu `α`, taxonomy và bin spec; smoothing **làm thay đổi số đo**, không phải “sửa lỗi chia cho 0” vô hại.
3. Dùng một thước đo hữu hạn khi có 0, như **Jensen–Shannon divergence**, nếu có giải thích/triển khai đúng.

**Không** cộng epsilon vào từng tỷ trọng mà không chuẩn hóa tổng về 1 rồi so các lần chạy có số bucket khác nhau; điều đó khiến PSI khó diễn giải.

### 6.3. Jensen–Shannon divergence, KS và Wasserstein

Đối với các nhóm xác suất rời rạc, Jensen–Shannon divergence là:

\[
\mathrm{JSD}(P,Q)=\tfrac12D_{\mathrm{KL}}(P\|M)
+\tfrac12D_{\mathrm{KL}}(Q\|M),
\quad M=\tfrac12(P+Q)
\]

Quy ước thành phần `0\ln(0/m)=0`. Với log tự nhiên, JSD nằm trong `[0,\ln2]`; nó xử lý bucket xuất hiện mới mà không cần đặt một PSI thô vô hạn. JSD không chứng minh lỗi dữ liệu, chỉ là một cách so tỷ trọng.

Với **biến số có thứ tự**, có thể xem thêm:

- **KS statistic:** khoảng cách lớn nhất giữa hai empirical CDF; nhạy với khác biệt bất kỳ trên trục số. Nếu dùng p-value phải xét các giả định, ties, cỡ mẫu và nhiều lần kiểm định.
- **Wasserstein distance (earth mover):** phản ánh khoảng cách di chuyển của khối xác suất trên **trục số và đơn vị đo**. TVD trên bins không phân biệt hai mức amount trong cùng bin, Wasserstein có thể phản ánh độ lớn dịch chuyển.
- **Quantile shift:** so P50/P90/P99 theo cùng định nghĩa nội suy; dễ giải thích với SLA, latency và tiền.

Không dùng KS cho một mã phân loại không có thứ tự tự nhiên như `WEB/APP/STORE` bằng cách gán số 1/2/3 ngẫu nhiên. Không so khoảng cách Wasserstein giữa hai loại tiền tệ/đơn vị khác nhau nếu chưa chuyển đổi có kiểm soát.

### 6.4. Cách diễn giải drift

Một công thức đúng không làm biến mất ba nguồn không chắc chắn:

- **Sampling variability:** 12 giao dịch mỗi kỳ có thể cho tỷ trọng chênh lệch lớn chỉ do số mẫu ít.
- **Population shift:** cơ cấu nguồn, khách hàng, ngày trong tuần hoặc chiến dịch khác nhau thực sự.
- **Data defect:** thiếu partition, parse sai tiền, duplicate, đổi taxonomy hoặc thời gian đến muộn.

Một **quality gate** nên xét đồng thời `sample_count`, `coverage`, `effect_size`, `baseline_version`, `data_contract_outcome` và `business_evidence`. Không cho một con số PSI/TVD đơn lẻ quyết định “sửa dữ liệu”.

## 7. PostgreSQL: tính TVD cho cả số tiền và kênh trong một truy vấn

Truy vấn sau chứa đủ **24 dòng giả định**; không yêu cầu bảng có sẵn, dùng `VALUES` và thống nhất ba bin số tiền ở cả hai kỳ. Kết quả gồm bảy bucket: ba bucket amount và bốn channel (kể cả PARTNER chỉ xuất hiện trong current).

**Tiền đề:** hai kỳ đã được chốt, mỗi `(period,event_id)` duy nhất, amount không null/không âm, channel có mặt và giá trị hợp lệ. Mục 8 trình bày cách kiểm tra tiền đề trên dữ liệu thực. Truy vấn minh họa không chứng minh tiền đề chỉ vì sample chạy thành công.

### 7.1. Truy vấn tự chứa

```sql
WITH
sample(period, event_id, amount, channel) AS (
    VALUES
        ('BASE','B01', 50::numeric,'WEB'::text),
        ('BASE','B02', 60::numeric,'WEB'),
        ('BASE','B03', 70::numeric,'WEB'),
        ('BASE','B04', 80::numeric,'WEB'),
        ('BASE','B05', 90::numeric,'WEB'),
        ('BASE','B06', 95::numeric,'WEB'),
        ('BASE','B07',100::numeric,'APP'),
        ('BASE','B08',110::numeric,'APP'),
        ('BASE','B09',120::numeric,'APP'),
        ('BASE','B10',130::numeric,'APP'),
        ('BASE','B11',210::numeric,'STORE'),
        ('BASE','B12',220::numeric,'STORE'),
        ('CURRENT','C01', 50::numeric,'WEB'),
        ('CURRENT','C02', 60::numeric,'WEB'),
        ('CURRENT','C03',100::numeric,'WEB'),
        ('CURRENT','C04',105::numeric,'APP'),
        ('CURRENT','C05',110::numeric,'APP'),
        ('CURRENT','C06',130::numeric,'APP'),
        ('CURRENT','C07',205::numeric,'STORE'),
        ('CURRENT','C08',220::numeric,'STORE'),
        ('CURRENT','C09',240::numeric,'STORE'),
        ('CURRENT','C10',260::numeric,'STORE'),
        ('CURRENT','C11',300::numeric,'PARTNER'),
        ('CURRENT','C12',350::numeric,'PARTNER')
),
numeric_bins(bucket, position) AS (
    VALUES
        ('LOW_0_100', 1),
        ('MID_100_200', 2),
        ('HIGH_200_PLUS', 3)
),
keys AS (
    -- Ba bin được khai báo cố định, ngay cả khi trống.
    SELECT 'AMOUNT_BIN'::text AS dimension, bucket
    FROM numeric_bins

    UNION ALL

    -- Hợp của nhãn categorical quan sát ở hai kỳ.
    SELECT DISTINCT 'CHANNEL'::text, channel
    FROM sample
),
observations AS (
    SELECT
        'AMOUNT_BIN'::text AS dimension,
        period,
        CASE
            WHEN amount < 100 THEN 'LOW_0_100'
            WHEN amount < 200 THEN 'MID_100_200'
            ELSE 'HIGH_200_PLUS'
        END AS bucket,
        COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period,
        CASE
            WHEN amount < 100 THEN 'LOW_0_100'
            WHEN amount < 200 THEN 'MID_100_200'
            ELSE 'HIGH_200_PLUS'
        END

    UNION ALL

    SELECT 'CHANNEL'::text, period,
           channel AS bucket, COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period, channel
),
totals AS (
    SELECT period, COUNT(*)::bigint AS n
    FROM sample
    GROUP BY period
),
paired AS (
    SELECT
        k.dimension, k.bucket,
        COALESCE(b.n, 0) AS base_count,
        COALESCE(c.n, 0) AS current_count,
        bt.n AS base_total,
        ct.n AS current_total
    FROM keys AS k
    LEFT JOIN observations AS b
      ON b.dimension = k.dimension
     AND b.bucket IS NOT DISTINCT FROM k.bucket
     AND b.period = 'BASE'
    LEFT JOIN observations AS c
      ON c.dimension = k.dimension
     AND c.bucket IS NOT DISTINCT FROM k.bucket
     AND c.period = 'CURRENT'
    JOIN totals AS bt ON bt.period = 'BASE'
    JOIN totals AS ct ON ct.period = 'CURRENT'
),
probabilities AS (
    SELECT
        dimension, bucket, base_count, current_count,
        base_count::numeric / NULLIF(base_total, 0) AS p,
        current_count::numeric / NULLIF(current_total, 0) AS q
    FROM paired
),
metrics AS (
    SELECT dimension,
        SUM(ABS(q - p)) / 2 AS tvd,
        CASE
            WHEN BOOL_OR(
                (p = 0 AND q > 0) OR (q = 0 AND p > 0)
            ) THEN NULL::numeric
            ELSE SUM(
                (q - p) * LN(NULLIF(q, 0) / NULLIF(p, 0))
            )
        END AS raw_psi
    FROM probabilities
    GROUP BY dimension
)
SELECT
    p.dimension,
    p.bucket,
    p.base_count,
    p.current_count,
    ROUND(p.p, 4) AS base_share,
    ROUND(p.q, 4) AS current_share,
    ROUND(m.tvd, 4) AS tvd_total,
    ROUND(m.raw_psi, 4) AS psi_raw_total,
    CASE
        WHEN m.raw_psi IS NULL
            THEN 'PSI_UNDEFINED_ZERO_SHARE'
        ELSE 'OK'
    END AS psi_status,
    (p.base_count = 0 AND p.current_count > 0)
        AS newly_observed_bucket
FROM probabilities AS p
JOIN metrics AS m USING (dimension)
ORDER BY
    p.dimension, p.bucket;
```

### 7.2. Kết quả cần đối chiếu

| Dimension | Bucket | Baseline | Current | Drift summary |
|---|---|---:|---:|---|
| AMOUNT_BIN | HIGH_200_PLUS | 2 | 6 | `TVD=0,3333`; `PSI≈0,7324`. |
| AMOUNT_BIN | LOW_0_100 | 6 | 2 | Cùng TVD/PSI của biến amount. |
| AMOUNT_BIN | MID_100_200 | 4 | 4 | Tỷ trọng không đổi. |
| CHANNEL | APP | 4 | 3 | `TVD=0,3333`; PSI thô không hữu hạn. |
| CHANNEL | PARTNER | 0 | 2 | `newly_observed_bucket=true`. |
| CHANNEL | STORE | 2 | 4 | Tỷ trọng tăng. |
| CHANNEL | WEB | 6 | 3 | Tỷ trọng giảm. |

**Giải thích truy vấn:**

1. `keys` chứa **hợp các category**, không chỉ các nhãn có ở baseline. Nếu chỉ `INNER JOIN` hai bảng count theo category, `PARTNER` sẽ biến mất và TVD bị tính thiếu.
2. `LEFT JOIN` + `COALESCE(count,0)` chỉ biến **số đếm của bucket vắng** thành 0; không dùng `COALESCE` để biến một transaction thiếu channel thành một identity hợp lệ.
3. `NULLIF(p,0)` bảo vệ biểu thức log. Khi có zero share, `raw_psi` của **toàn biến** trả `NULL`, không lấy tổng một phần rồi coi như PSI đầy đủ.
4. TVD được tính trên tỷ trọng **chính xác trước khi ROUND**; không tính từ các số phần trăm đã làm tròn trên dashboard vì có thể không cộng đúng 100%.
5. `sample` không có `amount < 0`, null hay input invalid. Với dữ liệu thực phải tiền xử lý và giám sát **excluded_count**, không đổ các dòng lỗi vào bin LOW một cách vô thức.
6. `base_total`/`current_total` là số dòng trong **population đã chốt**, không phải số expected từ manifest; đánh giá coverage cần truy vấn riêng.

### 7.3. SQL cho mean, median và phân vị số

Khi sample đã được nạp vào bảng `dq_validated_sales_events` có `period_label`, `amount`, `channel` và một sự kiện logic mỗi dòng, dùng:

```sql
SELECT
    period_label,
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE amount IS NULL
    ) AS missing_amount,
    COUNT(amount) AS numeric_evaluated,
    MIN(amount) AS min_amount,
    MAX(amount) AS max_amount,
    ROUND(AVG(amount), 2) AS mean_amount,
    PERCENTILE_CONT(0.5) WITHIN GROUP (
        ORDER BY amount::double precision
    ) AS median_amount,
    PERCENTILE_CONT(0.9) WITHIN GROUP (
        ORDER BY amount::double precision
    ) AS p90_amount
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND period_label IN ('BASE', 'CURRENT')
GROUP BY period_label
ORDER BY period_label;
```

**Giới hạn:** `percentile_cont` dùng nội suy trên giá trị `double precision`; kết quả là mô tả thống kê, không phải cách làm tròn tiền cho sổ cái. Nếu `amount` null, `COUNT(amount)` và các hàm aggregate bỏ qua null; vì vậy phải giữ đồng thời `missing_amount` và `expected_population`. Nếu baseline chưa đủ số lượng, không báo drift **PASS** chỉ vì median/PSI tính được từ vài dòng.

## 8. PostgreSQL: chuẩn bị dữ liệu thực và kiểm tra population

Giả sử pipeline có:

```text
dq_expected_sales_events(
  comparison_run_id, period_label, source_system,
  tenant_id, expected_event_id, expected_batch_id
)

dq_validated_sales_events(
  comparison_run_id, period_label, source_system,
  tenant_id, event_id, event_type, channel,
  amount, currency, event_at, source_version
)

dq_drift_baselines(
  baseline_version, source_system, tenant_id, event_type,
  currency, measure_name, taxonomy_version,
  bin_spec_version, training_cutoff, approved_state
)
```

### 8.1. Khóa và tính đầy đủ trước phân bố

Hai bảng expected/actual phải được giới hạn theo đúng `comparison_run_id` và `period_label`; `event_id` trong actual là **logical event ID sau khi phân giải retry**. Kiểm tra uniqueness:

```sql
SELECT
    period_label, source_system, tenant_id, event_id,
    COUNT(*) AS logical_rows
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
GROUP BY period_label, source_system, tenant_id, event_id
HAVING COUNT(*) > 1
    OR event_id IS NULL;
```

Với production, nên **tách kiểm tra null event ID cấp dòng** khỏi `GROUP BY` để lấy đúng receipt bị thiếu:

```sql
SELECT *
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND (
      event_id IS NULL
      OR BTRIM(event_id) = ''
  );
```

Không tự xóa duplicate bằng `DISTINCT` khi chưa biết hai dòng cùng ID có phải retry, revision hay payload mâu thuẫn. Nếu raw có cùng ID nhưng payload khác, gắn `CONFLICTING_EVENT_PAYLOAD`; phân bố downstream `NOT_EVALUATED` cho phần ảnh hưởng cho tới khi giải quyết.

### 8.2. Số dòng kỳ vọng và số dòng đã chấm

```sql
WITH expected AS (
    SELECT
        period_label, source_system, tenant_id,
        expected_event_id
    FROM dq_expected_sales_events
    WHERE comparison_run_id = :run_id
),
actual AS (
    SELECT
        period_label, source_system, tenant_id,
        event_id, amount, channel, currency, event_type
    FROM dq_validated_sales_events
    WHERE comparison_run_id = :run_id
),
joined AS (
    SELECT
        e.period_label, e.source_system, e.tenant_id,
        a.event_id,
        a.amount, a.channel, a.currency, a.event_type
    FROM expected AS e
    LEFT JOIN actual AS a
      ON a.period_label = e.period_label
     AND a.source_system = e.source_system
     AND a.tenant_id = e.tenant_id
     AND a.event_id = e.expected_event_id
)
SELECT
    period_label, source_system, tenant_id,
    COUNT(*) AS expected_events,
    COUNT(event_id) AS observed_events,
    COUNT(*) FILTER (
        WHERE event_id IS NOT NULL
          AND currency = 'VND'
          AND event_type = 'SALE'
          AND amount IS NOT NULL
          AND amount >= 0
    ) AS eligible_amount_events,
    COUNT(*) FILTER (
        WHERE event_id IS NOT NULL
          AND channel IS NOT NULL
          AND BTRIM(channel) <> ''
    ) AS eligible_channel_events,
    ROUND(
        100.0 * COUNT(event_id) /
        NULLIF(COUNT(*), 0), 2
    ) AS presence_coverage_pct
FROM joined
GROUP BY period_label, source_system, tenant_id
ORDER BY period_label, source_system, tenant_id;
```

**Điều kiện tiên quyết:** `expected` và `actual` phải duy nhất theo khóa join đã nêu, nếu không `LEFT JOIN` nhân mẫu số. Đối với kết quả ngoài manifest, chạy anti-join `actual LEFT JOIN expected WHERE expected_event_id IS NULL`, không âm thầm loại khỏi thống kê nguồn. Nếu expected-event IDs không tồn tại sẵn, có thể đối soát **expected batch/partition** và công bố giới hạn coverage; không bịa ID để tạo mẫu số.

**Không dùng `observed_events = expected_events` làm đủ bằng chứng hoàn chỉnh** nếu các event IDs khác nhau. Hai sự kiện bị thiếu và hai sự kiện ngoài manifest có thể làm tổng count vẫn bằng nhau. Phải đối soát theo ID/partition/sequence và trạng thái snapshot.

### 8.3. Kiểm tra tỷ trọng missing và invalid category

```sql
SELECT
    period_label,
    COUNT(*) AS logical_events,
    COUNT(*) FILTER (
        WHERE channel IS NULL OR BTRIM(channel) = ''
    ) AS missing_channel,
    COUNT(*) FILTER (
        WHERE channel IS NOT NULL
          AND BTRIM(channel) <> ''
          AND channel NOT IN ('WEB','APP','STORE','PARTNER')
    ) AS unknown_channel,
    COUNT(*) FILTER (
        WHERE amount IS NULL
    ) AS missing_amount,
    COUNT(*) FILTER (
        WHERE amount < 0
    ) AS negative_amount
FROM dq_validated_sales_events
WHERE comparison_run_id = :run_id
  AND event_type = 'SALE'
GROUP BY period_label
ORDER BY period_label;
```

Tập allowlist trong `NOT IN (...)` là **minh họa**. Trong sản xuất phải JOIN taxonomy có `taxonomy_version` và thời gian hiệu lực; một channel mới đã được business phê duyệt không nên bị kết luận invalid do code hardcode cũ.

**Cách xử lý missing:** để tính tỷ trọng phân bố channel trên toàn bộ received population, có thể giữ `NULL` thành một bucket thống kê riêng. Với phân bố amount, missing không có vị trí trên trục số nên phải báo **missing rate** bên cạnh histogram eligible, tránh drop âm thầm.

### 8.4. Lưu bins, taxonomy và baseline cùng run

Một cách tổ chức kết quả đủ để kiểm toán:

```text
dq_distribution_comparisons(
  run_id, segment_id, measure_name,
  reference_snapshot_id, current_snapshot_id,
  baseline_version, bin_spec_version, taxonomy_version,
  metric_version, evaluated_at, knowledge_cutoff,
  reference_expected_n, reference_evaluated_n,
  current_expected_n, current_evaluated_n,
  tvd_value, psi_value, psi_status,
  drift_outcome, reason_code, owner
)

dq_distribution_buckets(
  run_id, segment_id, measure_name, bucket_id,
  reference_count, current_count,
  reference_share, current_share
)
```

**Uniqueness:** mỗi `(run_id,segment_id,measure_name)` có một kết quả cuối; mỗi bucket có một dòng đúng version. Phải cấm lặp `bucket_id`/bản ghi cuối do retry. Giữ attempts ở bảng khác.

PSI trên dữ liệu có zero-share phải lưu `psi_status=UNDEFINED_ZERO_SHARE` hoặc `smoothing_version` nếu được tính bằng smoothing; không để metric `NULL` bị dashboard tự hiển thị là số **0**.

## 9. Đào sâu: dịch chuyển cơ cấu khác dịch chuyển trong từng nhóm

Trong ví dụ, PARTNER xuất hiện với amount 300 và 350, còn STORE tăng từ 2 lên 4 giao dịch. Vì vậy mean amount tăng có thể chịu ảnh hưởng của **channel mix shift**. Nhưng dữ liệu còn cho thấy **within-channel changes**:

| Channel | Baseline amount | Current amount | Điều có thể nói |
|---|---|---|---|
| WEB | 50, 60, 70, 80, 90, 95 | 50, 60, 100 | Tập WEB thay đổi và còn ít mẫu hơn. |
| APP | 100, 110, 120, 130 | 105, 110, 130 | Giá trị APP thay đổi nhẹ; số mẫu ít. |
| STORE | 210, 220 | 205, 220, 240, 260 | STORE vừa tăng tỷ trọng, vừa mở rộng phạm vi giá trị. |
| PARTNER | Không có | 300, 350 | Không có baseline trong channel để so within-group. |

Không được tự kết luận **toàn bộ** drift amount là do PARTNER. Chỉ số toàn hệ thống có thể thay đổi vì:

1. **Composition shift:** tỷ trọng kênh/sản phẩm/địa lý thay đổi.
2. **Within-segment drift:** phân bố amount bên trong WEB/APP/STORE thật sự thay đổi.
3. **Interaction:** cả hai thay đổi cùng lúc.
4. **Data defect:** nguồn WEB bị mất, STORE bị trùng, PARTNER mapping sai, hoặc đơn vị amount sai.

Phân đoạn giúp tìm nguyên nhân nhưng không tự chứng minh. Với `PARTNER` mới, thay vì ép một baseline STORE vào rồi công bố PASS, hãy báo **NEW_SEGMENT_NO_BASELINE**, yêu cầu baseline policy hoặc so với nhóm cha đã được phê duyệt.

### 9.1. Coi chừng Simpson’s paradox

Một KPI trung bình toàn hệ thống có thể tăng dù mức trung bình trong từng kênh không tăng, chỉ vì tỷ trọng dịch về kênh có giá trị cao. Chiều ngược lại cũng có thể xảy ra. Vì vậy báo cáo nên có **metric tổng thể** và **metric phân đoạn** với số quan sát/coverage, không chỉ một con số PSI toàn bộ.

### 9.2. Covariate drift, label drift và concept drift

Các thuật ngữ xuất hiện nhiều trong machine learning:

- **Covariate/data drift:** phân bố đầu vào `P(X)` thay đổi, ví dụ tỷ trọng kênh hoặc khoảng tiền.
- **Label/prior shift:** tỷ lệ nhãn đích `P(Y)` thay đổi (theo giả định riêng của bài toán).
- **Concept drift:** quan hệ `P(Y|X)` thay đổi, ví dụ cùng tín hiệu đơn hàng nhưng khả năng gian lận/thất bại đổi theo thời gian.

Chỉ nhìn phân bố `amount` hoặc `channel` **không chứng minh concept drift** vì cần nhãn/kết quả và quan hệ điều kiện. Trong DATA_QUALITY, bài này chủ yếu đo **distribution/data drift** ở bảng/nguồn; không tự suy hiệu năng model giảm hay sai lệch công bằng nếu không có thêm dữ liệu/đánh giá thích hợp.

### 9.3. Xác định nguyên nhân trước khi thay baseline

| Quan sát | Giải thích khả dĩ | Bằng chứng cần |
|---|---|---|
| Nhiều kênh thay đổi cùng lúc. | Thay đổi nghiệp vụ hoặc taxonomy. | Changelog, taxonomy mapping, source release. |
| WEB giảm đột ngột, freshness xấu. | Có thể ingestion mất một phần. | Manifest, queue lag, expected IDs, watermark. |
| Tất cả amount tăng đúng 1.000 lần. | Có thể đổi đơn vị tiền/mapping. | Contract nguồn, schema, đối soát hóa đơn. |
| PARTNER mới nhưng registry đã duyệt. | Kênh mới hợp lệ. | Effective-from và approval của taxonomy. |
| P90 tăng sau mở bán sản phẩm cao cấp. | Phân bố nghiệp vụ thật thay đổi. | Product mix, đơn hàng, doanh số và bằng chứng launch. |
| Current có nhiều retry cùng amount. | Histogram lệch do duplicate. | Distinct event IDs, event versions, receipt count. |
| Số mẫu thấp, TVD cao. | Ngẫu nhiên mẫu nhỏ hoặc dữ liệu đến thiếu. | Count, confidence/sampling diagnostics, completeness. |

**Không tự tái huấn luyện baseline chỉ để xóa cảnh báo.** Khi dữ liệu được chứng minh đã thay đổi hợp lệ, tạo version baseline mới, lưu thời điểm phê duyệt, so sánh shadow-run, áp dụng theo kỳ hiệu lực và giữ kết quả drift cũ để kiểm toán.

## 10. Java 17: tính histogram, category shares, TVD và PSI

Trong ứng dụng Java, có thể lưu baseline ở bảng kết quả có version hoặc đọc hai snapshot đã được xác minh. Ví dụ dưới đây chỉ xử lý **dữ liệu đã qua preflight**: một sự kiện logic mỗi `(period,eventId)`, `amount` non-null và không âm, `channel` có mặt, cùng tiền tệ, segment và taxonomy. Với dữ liệu thiếu hoặc ID trùng, hàm từ chối chấm drift; **orchestration phải ghi lý do `NOT_EVALUATED`/input rule riêng**, không coi exception Java là một kết quả PASS.

### 10.1. Bộ phân tích tái hiện được từ input

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;

public final class DistributionDriftAnalyzer {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal HALF = new BigDecimal("0.5");

    public record Observation(
        String period, String eventId,
        BigDecimal amount, String channel
    ) {}

    private record ObservationKey(String period, String eventId) {}

    public record BucketResult(
        String bucket, long referenceCount, long currentCount,
        BigDecimal referenceShare, BigDecimal currentShare,
        boolean newlyObserved
    ) {}

    public record DimensionResult(
        String dimension, List<BucketResult> buckets,
        BigDecimal tvd, Double rawPsi, String psiStatus
    ) {}

    public record Report(
        int referenceCount, int currentCount,
        BigDecimal referenceMean, BigDecimal currentMean,
        BigDecimal referenceMedian, BigDecimal currentMedian,
        BigDecimal referenceP90, BigDecimal currentP90,
        DimensionResult amount, DimensionResult channel
    ) {}

    private static final List<String> AMOUNT_BINS = List.of(
        "LOW_0_100", "MID_100_200", "HIGH_200_PLUS");

    private static String amountBin(BigDecimal value) {
        if (value.compareTo(new BigDecimal("100")) < 0)
            return "LOW_0_100";
        if (value.compareTo(new BigDecimal("200")) < 0)
            return "MID_100_200";
        return "HIGH_200_PLUS";
    }

    private static Map<String, Long> amountCounts(
        List<Observation> events
    ) {
        Map<String, Long> result = new HashMap<>();
        for (Observation event : events) {
            result.merge(amountBin(event.amount()), 1L, Long::sum);
        }
        return result;
    }

    private static Map<String, Long> channelCounts(
        List<Observation> events
    ) {
        Map<String, Long> result = new HashMap<>();
        for (Observation event : events) {
            result.merge(event.channel(), 1L, Long::sum);
        }
        return result;
    }

    private static BigDecimal share(long n, long total) {
        return BigDecimal.valueOf(n)
            .divide(BigDecimal.valueOf(total), MC);
    }

    private static DimensionResult compareCounts(
        String dimension, List<String> buckets,
        Map<String, Long> ref, Map<String, Long> cur,
        long refTotal, long curTotal
    ) {
        List<BucketResult> rows = new ArrayList<>();
        BigDecimal sumAbsoluteDifference = BigDecimal.ZERO;
        double psi = 0.0;
        boolean oneSidedZero = false;

        for (String bucket : buckets) {
            long rn = ref.getOrDefault(bucket, 0L);
            long cn = cur.getOrDefault(bucket, 0L);
            BigDecimal p = share(rn, refTotal);
            BigDecimal q = share(cn, curTotal);

            sumAbsoluteDifference = sumAbsoluteDifference
                .add(q.subtract(p).abs());
            if (rn == 0 && cn == 0) {
                // Bucket không có ở cả hai kỳ: thành phần PSI = 0.
            } else if (rn == 0 || cn == 0) {
                oneSidedZero = true;
            } else {
                double pd = p.doubleValue();
                double qd = q.doubleValue();
                psi += (qd - pd) * Math.log(qd / pd);
            }
            rows.add(new BucketResult(
                bucket, rn, cn, p, q, rn == 0 && cn > 0));
        }
        return new DimensionResult(
            dimension, List.copyOf(rows),
            sumAbsoluteDifference.multiply(HALF),
            oneSidedZero ? null : psi,
            oneSidedZero ? "PSI_UNDEFINED_ZERO_SHARE" : "OK");
    }

    private static BigDecimal mean(List<Observation> events) {
        BigDecimal sum = BigDecimal.ZERO;
        for (Observation e : events) sum = sum.add(e.amount());
        return sum.divide(BigDecimal.valueOf(events.size()), MC);
    }

    // Cùng cách nội suy percentile_cont:
    // vị trí zero-based = p * (n - 1).
    private static BigDecimal percentile(
        List<Observation> events, BigDecimal p
    ) {
        List<BigDecimal> values = events.stream()
            .map(Observation::amount)
            .sorted()
            .toList();
        BigDecimal position = BigDecimal
            .valueOf(values.size() - 1).multiply(p);
        int low = position.setScale(
            0, RoundingMode.FLOOR).intValueExact();
        int high = position.setScale(
            0, RoundingMode.CEILING).intValueExact();
        BigDecimal fraction = position.subtract(
            BigDecimal.valueOf(low));
        return values.get(low).add(
            values.get(high).subtract(values.get(low))
                .multiply(fraction));
    }

    public static Report analyze(
        List<Observation> observations, int minRowsPerPeriod
    ) {
        Objects.requireNonNull(observations);
        if (minRowsPerPeriod < 1) {
            throw new IllegalArgumentException(
                "Minimum sample count must be positive");
        }

        Set<ObservationKey> seen = new HashSet<>();
        List<Observation> reference = new ArrayList<>();
        List<Observation> current = new ArrayList<>();

        for (Observation e : observations) {
            Objects.requireNonNull(e);
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.amount() == null
                    || e.amount().signum() < 0
                    || e.channel() == null || e.channel().isBlank()) {
                throw new IllegalArgumentException(
                    "Input validity/coverage not confirmed");
            }
            if (!seen.add(new ObservationKey(
                    e.period(), e.eventId()))) {
                throw new IllegalArgumentException(
                    "Duplicate logical event key");
            }
            if ("BASE".equals(e.period())) {
                reference.add(e);
            } else if ("CURRENT".equals(e.period())) {
                current.add(e);
            } else {
                throw new IllegalArgumentException(
                    "Unknown comparison period: " + e.period());
            }
        }

        if (reference.size() < minRowsPerPeriod
                || current.size() < minRowsPerPeriod) {
            throw new IllegalStateException(
                "NOT_EVALUATED_INSUFFICIENT_SAMPLE");
        }

        Map<String, Long> baseAmount = amountCounts(reference);
        Map<String, Long> currAmount = amountCounts(current);
        Map<String, Long> baseChannels = channelCounts(reference);
        Map<String, Long> currChannels = channelCounts(current);

        Set<String> unionChannels = new TreeSet<>();
        unionChannels.addAll(baseChannels.keySet());
        unionChannels.addAll(currChannels.keySet());

        DimensionResult amountResult = compareCounts(
            "AMOUNT_BIN", AMOUNT_BINS, baseAmount, currAmount,
            reference.size(), current.size());
        DimensionResult channelResult = compareCounts(
            "CHANNEL", new ArrayList<>(unionChannels),
            baseChannels, currChannels,
            reference.size(), current.size());

        return new Report(
            reference.size(), current.size(),
            mean(reference), mean(current),
            percentile(reference, HALF),
            percentile(current, HALF),
            percentile(reference, new BigDecimal("0.9")),
            percentile(current, new BigDecimal("0.9")),
            amountResult, channelResult);
    }
}
```

### 10.2. Chạy golden dataset trong Java

```java
import java.math.BigDecimal;
import java.util.List;

class DistributionDriftDemo {
    static DistributionDriftAnalyzer.Observation row(
        String period, String eventId,
        String amount, String channel
    ) {
        return new DistributionDriftAnalyzer.Observation(
            period, eventId, new BigDecimal(amount), channel);
    }

    public static void main(String[] args) {
        var data = List.of(
            row("BASE","B01","50","WEB"),
            row("BASE","B02","60","WEB"),
            row("BASE","B03","70","WEB"),
            row("BASE","B04","80","WEB"),
            row("BASE","B05","90","WEB"),
            row("BASE","B06","95","WEB"),
            row("BASE","B07","100","APP"),
            row("BASE","B08","110","APP"),
            row("BASE","B09","120","APP"),
            row("BASE","B10","130","APP"),
            row("BASE","B11","210","STORE"),
            row("BASE","B12","220","STORE"),
            row("CURRENT","C01","50","WEB"),
            row("CURRENT","C02","60","WEB"),
            row("CURRENT","C03","100","WEB"),
            row("CURRENT","C04","105","APP"),
            row("CURRENT","C05","110","APP"),
            row("CURRENT","C06","130","APP"),
            row("CURRENT","C07","205","STORE"),
            row("CURRENT","C08","220","STORE"),
            row("CURRENT","C09","240","STORE"),
            row("CURRENT","C10","260","STORE"),
            row("CURRENT","C11","300","PARTNER"),
            row("CURRENT","C12","350","PARTNER")
        );
        var report = DistributionDriftAnalyzer.analyze(data, 12);

        System.out.println(report.referenceMean());
        // 111.25
        System.out.println(report.currentMean());
        // 177.5
        System.out.println(report.referenceMedian());
        // 97.5
        System.out.println(report.currentMedian());
        // 167.5
        System.out.println(report.referenceP90());
        // 202
        System.out.println(report.currentP90());
        // 296

        System.out.println(report.amount().tvd());
        // xấp xỉ 0.333333...
        System.out.println(report.amount().rawPsi());
        // xấp xỉ 0.732408...
        System.out.println(report.channel().tvd());
        // xấp xỉ 0.333333...
        System.out.println(report.channel().psiStatus());
        // PSI_UNDEFINED_ZERO_SHARE
        report.channel().buckets().forEach(System.out::println);
        // PARTNER: referenceCount=0, currentCount=2,
        // newlyObserved=true.
    }
}
```

### 10.3. Giải thích phạm vi và giới hạn của ví dụ Java

1. **Khóa thuộc phạm vi kỳ:** `ObservationKey(period,eventId)` tránh coi `B01` của kỳ trước là cùng receipt với `C01` kỳ sau. Trong hệ thống thực cần thêm source, tenant và event type khi ID chỉ duy nhất trong các phạm vi ấy.
2. **BigDecimal cho giá trị tiền:** amount giữ chính xác theo decimal; không ép toàn bộ tiền thành `double` khi nhóm bin hoặc tính mean/percentile. PSI dùng `Math.log` và `double` cho **chỉ số thống kê**, không dùng nó để sửa amount.
3. **Cùng bin ở hai kỳ:** `AMOUNT_BINS` được cố định trong code ví dụ. Production nên đọc từ `bin_spec_version` thay vì hardcode nhiều nơi.
4. **Category mới:** `TreeSet` lấy hợp các nhãn hai kỳ; `PARTNER` có 0 count ở baseline, vẫn được tính TVD và được ghi newly observed.
5. **Tổng mẫu bằng 0/ít mẫu:** code từ chối chấm. Production nên ghi `NOT_EVALUATED / INSUFFICIENT_SAMPLE` và coverage, không để job exception biến thành “không có drift”.
6. **Kết quả PSI:** nếu một bucket chỉ có ở một phía, để `rawPsi=null` và `psiStatus=PSI_UNDEFINED_ZERO_SHARE`. Nếu cả hai phía đều bằng 0, thành phần đó được xem là 0; nó không tự tạo ra PSI vô hạn.
7. **Tương đương SQL/Java:** golden tests phải so bin boundary 100/200, các tỷ trọng, TVD và PSI với dung sai phù hợp do SQL `numeric` và Java `BigDecimal`/`double` khác cách biểu diễn. Không so chuỗi số đã format rồi gọi là kiểm thử toán học.
8. **Không có missing trong demo:** hàm từ chối null; production phải đo tỷ lệ missing/invalid song song trên expected population trước khi chạy bộ phân tích eligible.
9. **Không tự kết luận correctness:** `tvd=0,3333` hay `psi≈0,7324` chỉ là kết quả định lượng; cần dữ liệu nguồn/manifest/business evidence mới quyết định có bug hay đổi baseline.

### 10.4. Những test bắt buộc để tránh false drift

| Test | Kỳ vọng |
|---|---|
| Shuffle thứ tự 24 dòng. | Kết quả mean, bins, TVD, PSI không đổi. |
| Đổi amount `C03` từ 100 thành 99. | C03 từ MID sang LOW; boundary được kiểm soát. |
| Đổi amount `C07` từ 205 thành 200. | Vẫn thuộc HIGH vì lower bound inclusive. |
| Thêm receipt retry C11 nhưng giữ cùng event ID. | Preflight duplicate; không tăng PARTNER share trước khi dedupe. |
| Current thiếu amount ở C11. | Input/coverage FAIL hoặc NOT_EVALUATED theo contract; không lặng lẽ đếm vào bucket 0. |
| Current xuất hiện category `NEW_PARTNER`. | Thêm bucket mới vào union, raw PSI không hữu hạn, không drop category. |
| Không có event ở baseline hoặc current. | `NOT_EVALUATED_INSUFFICIENT_SAMPLE`, không trả TVD=0. |
| Thay taxonomy nhưng không version mapping. | Không chứng nhận drift; yêu cầu chốt taxonomy version. |
| Hai kỳ có cùng phân bố bucket nhưng amount bên trong bins dịch nhiều. | TVD histogram có thể bằng 0; so median/quantile/KS/Wasserstein để nhận diện thêm. |

## 11. KPI và đánh giá drift cần đúng mẫu số

Một bộ dashboard phân bố tốt cần tách **chất lượng input**, **độ bao phủ**, **dịch chuyển thống kê** và **kết quả điều tra nghiệp vụ**.

| KPI | Tử số hoặc công thức | Mẫu số / tập đo | Câu hỏi |
|---|---|---|---|
| **Event presence** | Số expected events đã có logical record | Event ID dự kiến từ manifest | Đã nhận đủ dữ liệu? |
| **Numeric evaluation coverage** | Expected events có amount hợp lệ và được đưa vào histogram | Expected events thuộc rule | Có đánh giá được phần số tiền không? |
| **Categorical evaluation coverage** | Expected events có category hợp lệ hoặc missing bucket theo policy | Expected events thuộc rule | Các channel có được đo đủ? |
| **Mean/median/P90 shift** | Mean, median, P90 current trừ reference | Sự kiện eligible ở mỗi kỳ | Giá trị biến số dịch chuyển bao nhiêu? |
| **Numeric TVD** | `½ Σ ABS(p_i − q_i)` trên bins số | Cùng bins, các tỷ trọng đã chốt | Histogram dịch chuyển nhiều hay ít? |
| **Categorical TVD** | `½ Σ ABS(p_i − q_i)` trên union category | Cùng taxonomy, các tỷ trọng đã chốt | Cơ cấu nhãn thay đổi ra sao? |
| **Raw/smoothed PSI** | Công thức PSI và chính sách zero/smoothing | Cùng bins/category policy và version | Drift theo chỉ số PSI có đánh giá được không? |
| **New-category share** | Current events ở category vắng trong baseline | Current categorical eligible events | Có nhiều nhãn mới không? |
| **Unknown-category rate** | Category vi phạm taxonomy hiệu lực | Những dòng phải kiểm tra channel | Có lỗi giá trị phân loại không? |
| **Drift review backlog** | Comparison flagged chưa được owner kết luận | Flagged comparisons cần review | Tốc độ điều tra và SLA? |
| **Baseline readiness** | Segment có baseline approved và đủ dữ liệu | Segment kỳ vọng phải được giám sát | Detector có thể hoạt động ở bao nhiêu segment? |

### 11.1. Ba mẫu số không thay thế nhau

Giả sử trong một ngày:

```text
Manifest kỳ vọng:        1.000 logical events
Đã nhận:                    900 logical events
Input amount hợp lệ:        850 logical events
Input channel hợp lệ:       880 logical events
```

Khi đó:

- Event presence `= 900/1000 = 90%`.
- Numeric eligibility trong observed `= 850/900 ≈ 94,44%`.
- Numeric evaluation coverage trên expected `= 850/1000 = 85%`, **nếu** toàn bộ 850 đã thực sự được chấm.
- Categorical evaluation coverage trên expected `= 880/1000 = 88%`, **nếu** toàn bộ 880 đã thực sự được chấm.

Hai số TVD của tập 850/880 eligible **không cho biết 100/1000 event còn thiếu có phân bố như thế nào**. Nếu dữ liệu mất tập trung ở một kênh, observed drift có thể do **selection bias**. Vì vậy phải đặt các chỉ số coverage ngay cạnh drift metric.

### 11.2. Chỉ số descriptive khác quality rule PASS/FAIL

| Thành phần | Trạng thái gợi ý | Ý nghĩa |
|---|---|---|
| Input quality | `PASS / FAIL / NOT_EVALUATED` | Vi phạm hợp đồng số, loại tiền, taxonomy hoặc khóa. |
| Comparison eligibility | `ELIGIBLE / NOT_EVALUATED` | Hai snapshot/baseline đủ điều kiện để so? |
| Drift signal | `NOT_FLAGGED / DRIFT_FLAGGED / NOT_EVALUATED` | Chỉ số có vượt policy threshold không? |
| Business disposition | `VERIFIED_SHIFT / PIPELINE_DEFECT / REVIEW_PENDING / INCONCLUSIVE` | Kết luận điều tra về nguyên nhân. |
| Publish gate | `ALLOW / PROVISIONAL / HOLD / BLOCK` | Quyết định có thể phát hành kết quả hay không. |

**Đừng tự chuyển `DRIFT_FLAGGED` thành “data error”** khi còn thiếu bằng chứng. Ngược lại, một `DRIFT_NOT_FLAGGED` cũng không bảo đảm accuracy: nếu mọi giá trị bị mapping sai nhưng vẫn nằm trong cùng bins, histogram có thể không thay đổi.

### 11.3. Calibration: chọn ngưỡng sau khi hiểu độ nhiễu

Không có một bộ ngưỡng PSI/TVD áp dụng đúng cho mọi hệ thống. Một pipeline bán hàng có 12 giao dịch khác hệ thống thanh toán có hàng triệu giao dịch/ngày. Nên:

1. Kiểm thử trên **nhiều cặp kỳ lịch sử tương đương** đã biết nguyên nhân thay đổi.
2. Đo phân bố của TVD/PSI khi dữ liệu được đánh giá là ổn định; xem tỷ lệ cảnh báo giả.
3. Đặt `min_sample_count` và `min_reference_count` theo từng phân đoạn và mức tác động.
4. Chỉ so theo cùng seasonality/calendar, loại nguồn và taxonomy/binning version.
5. Phân biệt **drift effect size** với **statistical significance**. Cỡ mẫu lớn có thể làm một sai khác rất nhỏ trở nên có ý nghĩa thống kê nhưng không có ý nghĩa vận hành; cỡ mẫu nhỏ có thể cho sai khác lớn nhưng kết luận không vững.
6. Khi giám sát hàng trăm segment liên tục, quan tâm **multiple testing** và chính sách điều chỉnh/ngăn cảnh báo quá mức.
7. Ghi rõ `metric_version`, `threshold_version` và thời kỳ hiệu lực; không thay ngưỡng trong nửa batch rồi so kết quả không đồng nhất.

Trong bộ 12+12 ví dụ, `TVD=0,3333` và `PSI≈0,7324` đủ để **thấy thay đổi trong bảng đếm**; chúng chưa đủ để kết luận có lỗi dữ liệu, thay đổi lâu dài hoặc quan hệ nhân quả.

## 12. Quality gate, điều tra nguyên nhân và vận hành

```mermaid
flowchart TD
    A["Hai snapshot + manifest + baseline registry"] --> B["Preflight: keys, version, schema, coverage"]
    B --> C{"Snapshot hợp lệ và đủ?"}
    C -->|Không| D["NOT_EVALUATED + kiểm tra nguồn/watermark"]
    C -->|Có| E["Freeze bins, taxonomy và baseline version"]
    E --> F["Numeric/categorical profiles + TVD/PSI"]
    F --> G{"Có drift flag?"}
    G -->|Không| H["Ghi metric + tiếp tục rule DQ khác"]
    G -->|Có| I["Review segment/mix/schema/campaign"]
    I --> J{"Có bằng chứng nguyên nhân?"}
    J -->|Lỗi nguồn/pipeline| K["BLOCK/QUARANTINE + fix + replay"]
    J -->|Dịch chuyển hợp lệ| L["VERIFIED_SHIFT + giữ lịch sử"]
    J -->|Chưa rõ| M["REVIEW_PENDING hoặc PROVISIONAL"]
    D --> N["Metrics + alerts + owner"]
    H --> N
    K --> N
    L --> N
    M --> N
```

### 12.1. Các tình huống cụ thể

| Tín hiệu | Điều không nên làm | Bằng chứng/hành động đúng |
|---|---|---|
| Số event không giảm nhưng WEB share giảm. | Kết luận không mất dữ liệu vì total vẫn bằng nhau. | So expected IDs/partitions theo channel; đối chiếu queue lag, schema và duplicate. |
| PARTNER xuất hiện mới. | Tự gắn INVALID_CHANNEL hoặc tự cho PASS tuyệt đối. | Kiểm tra taxonomy effective date, nguồn mới và quyền đưa channel vào sản xuất. |
| Amount histogram dịch lên nhiều. | Cắt mọi amount lớn về 200 để giống baseline. | Kiểm tra currency/unit, campaign, product mix, chứng từ và source release. |
| PSI thô không tính được do p=0. | Ép PSI=0 hoặc bỏ category mới. | Báo `PSI_UNDEFINED_ZERO_SHARE`; dùng TVD hoặc smoothing có version. |
| PSI tăng nhưng current chỉ 10 dòng. | Chặn mọi dòng vì vượt một ngưỡng cứng. | Đánh `NOT_EVALUATED_INSUFFICIENT_SAMPLE` hoặc review với độ tin cậy hạn chế. |
| TVD giảm sau khi bật filter dữ liệu. | Tuyên bố pipeline đã sửa chất lượng. | Kiểm tra filter có loại nhầm event hay giảm coverage không. |
| Histogram giống nhau nhưng mean khác. | Báo không có biến động vì TVD=0. | So phân vị/mean, histogram chi tiết hơn hoặc Wasserstein. |
| Drift flag tăng sau thay mã kênh. | Huấn luyện lại baseline ngay. | So old/new taxonomy mapping, normalizer version và source schema. |

### 12.2. Khi nào nên chặn publish?

Phụ thuộc vào **mức quan trọng dữ liệu và quy tắc nghiệp vụ**:

- **BLOCK** nếu schema bị lệch, đơn vị tiền sai, khóa bị nhân bản chưa xử lý, snapshot thiếu nghiêm trọng hoặc có bằng chứng rõ về input contract FAIL tác động tới dữ liệu tài chính.
- **HOLD/QUARANTINE** những partition/segment có lỗi đã xác định, giữ raw, lineage và ảnh hưởng downstream.
- **PROVISIONAL** cho so sánh drift có tín hiệu mạnh nhưng cần điều tra, nếu consumer chấp nhận dữ liệu sơ bộ và hiểu nhãn độ tin cậy.
- **ALLOW + WATCH** khi có bằng chứng business shift hợp lệ và các chiều chất lượng bắt buộc vẫn đạt.

Không lấy threshold PSI làm thay thế mọi điều kiện. Một current dataset **không đủ coverage** nên được đánh `NOT_EVALUATED` cho drift, và source-presence rule có thể `FAIL` sau hạn nhận. Một shift đã được xác minh hợp lệ vẫn cần giữ flag, để người dùng hiểu tại sao KPI đổi.

### 12.3. Định hướng triage theo ba câu hỏi

**Câu 1 — Dữ liệu có đủ và đúng đầu vào không?**

Kiểm tra manifest, event IDs, số batch, freshness/watermark, timestamp, duplicate, mapping unit và taxonomy. Nếu dữ liệu chưa đủ, không phân tích drift như thể hai tập hoàn chỉnh.

**Câu 2 — Drift xuất hiện ở đâu?**

So histogram số tiền, category shares, mean/median/P90, channel-specific metrics, nhóm mới và tỷ lệ missing. Bóc tách mix shift với within-segment changes.

**Câu 3 — Drift có ý nghĩa gì đối với consumer?**

Đối chiếu sản phẩm mới, chiến dịch, chính sách giá, thay đổi nguồn hoặc dữ liệu kế toán. Nếu lỗi, xác định nơi sửa; nếu shift hợp lệ, phê duyệt baseline version mới khi cần. Ghi rõ phạm vi và quyết định publish.

## 13. Audit, replay và theo dõi xu hướng

### 13.1. Metadata tối thiểu cho một comparison

```text
run_id / comparison_id / source_system / tenant_id
reference_snapshot_id / current_snapshot_id
reference_start_at / reference_end_at / current_start_at / current_end_at
as_of / knowledge_cutoff / evaluated_at
event_type / currency / amount_unit / channel_taxonomy_version
baseline_version / bin_spec_version / metric_version / rule_version
expected_reference_n / observed_reference_n / eligible_reference_n
expected_current_n / observed_current_n / eligible_current_n
numeric_bin_edges / category_mapping_version
reference_buckets / current_buckets / missing_bucket_policy
mean / median / quantiles / tvd / psi / psi_status
min_sample_count / threshold_version / drift_flag / reason_code
business_disposition / evidence_reference / reviewer / reviewed_at
data_lineage_reference / raw_snapshot_reference / replay_parent_run
```

Với dữ liệu nhạy cảm, lưu **tổng hợp an toàn** và tham chiếu có phân quyền; không xuất danh sách khách hàng, số điện thoại hay chứng từ thô trên dashboard công cộng. Quản lý quyền truy cập và thời gian lưu theo chính sách dữ liệu.

### 13.2. Hai kiểu chạy lại

- **Reproduce:** dùng cùng raw snapshot, expected manifest, `knowledge_cutoff`, baseline/version, bin edges, taxonomy, sample eligibility và policy ngưỡng để tạo lại số đo đã được công bố.
- **Re-evaluate:** dữ liệu đến muộn, schema được sửa, taxonomy hoặc baseline được phê duyệt lại, hoặc correction hợp lệ xuất hiện; tạo **comparison run/version mới**, lưu diff kết quả và ảnh hưởng tới consumer.

Ví dụ khi kỳ CURRENT thiếu một partition WEB lúc 10:00 nhưng nhận đủ lúc 11:00, kết quả drift lúc 10:00 là một **ảnh chụp của nguồn chưa đầy đủ**. Sau khi nhận đủ dữ liệu có thể re-evaluate với cutoff mới; không âm thầm ghi đè dữ liệu kiểm toán cũ rồi kết luận cảnh báo ban đầu “chưa từng tồn tại”.

### 13.3. Các biểu đồ nên có trên dashboard

| Biểu đồ | Trục/chiều phân tích | Kèm metadata bắt buộc |
|---|---|---|
| Numeric distribution over time | Histogram tỷ trọng các bins cố định. | Bin spec/version, eligible count, missing rate. |
| Mean/median/P90 trends | Các kỳ cùng business calendar. | Cỡ mẫu, currency, cutoff và segment. |
| Channel share evolution | WEB/APP/STORE/PARTNER theo snapshot. | Taxonomy version, unknown/missing share. |
| Numeric & categorical TVD | Hai đường riêng theo thời gian. | Reference version, minimum sample, status. |
| PSI và PSI status | Giá trị hữu hạn hoặc rõ `N/A`. | Quy ước zero/smoothing, bin count, ngưỡng theo version. |
| Coverage & freshness | Expected/observed/eligible theo nguồn. | Manifest, watermark, batch age, SLA. |
| Review backlog and outcomes | Số flag, xác minh hợp lệ, pipeline defects. | Owner, impact, approval, SLA và tuổi sự cố. |

TVD của biến số ở histogram ba bins và TVD của biến phân loại channel không nên gộp thành một điểm “health” theo trọng số tùy ý mà không được stakeholder phê duyệt; hai thước đo cùng tên nhưng đối tượng khác nhau.

## 14. Bài thực hành

Toàn bộ bài tập dùng hai kỳ 12 giao dịch ở mục 3, đơn vị tiền thống nhất và ba bin cố định: `[0,100)`, `[100,200)`, `[200,+∞)`. Không có null, duplicate hoặc data error trong bộ dữ liệu đào tạo trừ khi bài tập **nêu rõ thay đổi**.

### Bài 1 — Mô tả và so sánh phân bố số

1. Tính `COUNT`, `MIN`, `MAX`, `AVG`, `MEDIAN` và `P90` cho từng kỳ. P90 dùng quy tắc nội suy tuyến tính giống PostgreSQL `percentile_cont`.
2. Xếp từng amount vào đúng ba bin và tính count/share trên hai kỳ.
3. Tính `TVD(amount)`. Nó nằm trong khoảng nào, và có tự chứng minh dữ liệu lỗi hay không?
4. Tính `PSI(amount)` bằng log tự nhiên. Có bucket nào có xác suất 0 trong dataset này không?
5. Nếu amount là **100**, nó thuộc LOW hay MID? Amount **200** thuộc MID hay HIGH?
6. Nếu chỉ nhìn mean mà không xem histogram và median, có thể bỏ sót kiểu biến động nào?
7. Đổi `C03` từ 100 thành 99. Bin LOW/MID đổi như thế nào, và phải tính lại những chỉ số nào?

### Bài 2 — Phân bố phân loại và category mới

1. Đếm WEB/APP/STORE/PARTNER ở hai kỳ và tính tỷ trọng.
2. Tính `TVD(channel)` trên **hợp tất cả nhãn**. Nếu chỉ INNER JOIN các nhãn có mặt ở cả hai kỳ, kết quả sẽ sai ở đâu?
3. Vì sao `PSI_RAW(channel)` không có giá trị hữu hạn theo công thức log?
4. Tính **newly observed category share** của PARTNER trong current.
5. Với smoothing `α=0,5` và `K=4` nhãn, viết công thức và xác suất mới của PARTNER ở baseline/current. Có được tiếp tục gọi đó là “PSI thô” không?
6. Nếu current xuất hiện `WEB2` nhưng taxonomy phiên bản mới tuyên bố `WEB2` là đổi tên `WEB`, phải làm gì trước khi coi là drift?
7. Nếu có ba dòng `channel IS NULL` mới trong current, chúng nên vào bucket nào và metric completeness nào phải đi cùng?

### Bài 3 — SQL và Java 17

1. Chạy truy vấn `WITH sample(period, event_id, amount, channel) AS (...)` ở mục 7 và xác nhận **bảy dòng bucket**.
2. So sánh `tvd_total` giữa `AMOUNT_BIN` và `CHANNEL`; chúng bằng nhau trong ví dụ, vậy có thể suy hai biến dịch chuyển cùng nguyên nhân không?
3. Chạy `DistributionDriftAnalyzer.analyze(data,12)` và đối chiếu mean, median, P90, TVD, PSI với PostgreSQL.
4. Trộn thứ tự `List<Observation>`, chạy lại. Kết quả histogram và metric có thay đổi không?
5. Thêm một dòng có cùng `(period,eventId)` như C11 nhưng amount 900. Hệ thống có được tự `DISTINCT` trước khi tính không?
6. Đưa amount `NULL` vào một dòng của current; code Java phản ứng ra sao, và một pipeline production phải ghi những kết quả DQ nào?
7. Giả sử current chỉ còn 8 logical events và `minRowsPerPeriod=12`, vì sao không được trả `TVD=0`?

### Bài 4 — Mẫu số và điều kiện đánh giá

Một luồng khác có dữ liệu:

```text
Expected current logical events: 20
Observed logical events:         16
Eligible amount events:          14
Eligible channel events:         15
```

1. Tính event presence, numeric eligibility trên observed, numeric evaluation coverage trên expected, categorical evaluation coverage trên expected.
2. Có thể dùng một mình histogram của 14 amount để kết luận **toàn bộ 20 expected events không drift** không?
3. Nếu số lượng observed tăng từ 16 lên 20 nhờ nhận dữ liệu trễ, vì sao phải chốt `knowledge_cutoff` và lưu comparison run mới?
4. Nếu 16 observed chứa hai bản trùng event ID chưa được phân giải, có thực sự 16 logical events không?
5. Nêu tác động khi thiếu cả một partition WEB trong current; liệu `COUNT(*)` tổng vẫn bằng 12 có đủ để bác bỏ mất dữ liệu không?

### Bài 5 — Điều tra biến động phân bố

Nhóm kinh doanh mở kênh PARTNER, đồng thời đội ingestion phát hiện một số message WEB bị retry không thành công. Biểu đồ amount cho thấy mean tăng từ 111,25 lên 177,50 và P90 tăng từ 202 lên 296.

1. Nêu **hai giả thuyết nghiệp vụ hợp lệ** và **hai giả thuyết lỗi dữ liệu** có thể giải thích số đo.
2. Những bằng chứng nào cần đối chiếu trước khi quyết định đổi baseline?
3. Vì sao nên xem số tiền theo từng channel thay vì chỉ phân bố toàn hệ thống?
4. Nếu PARTNER là nguồn mới hợp lệ nhưng chỉ có hai dòng, có nên tạo ngay baseline riêng rồi coi `TVD(PARTNER)=0` là chứng nhận ổn định không?
5. Nếu số tiền tăng **đồng loạt 1.000 lần** trong một kỳ, vì sao phải kiểm tra đơn vị tiền trước khi huấn luyện lại baseline?
6. Phân biệt dữ liệu thay đổi `P(X)` với concept drift `P(Y|X)`. Cần thêm loại bằng chứng nào để kết luận concept drift?

### Bài 6 — KPI, quality gate và kiểm toán

Thiết kế một rule catalog với:

- `rule_id` và `rule_version` cho mỗi dimension;
- `baseline_version`, `bin_spec_version`, `taxonomy_version`;
- `min_reference_count`, `min_current_count`;
- `metric_name`, `threshold_version`, `warning_threshold`;
- `missing_policy`, `zero_share_psi_policy`, `owner`;
- `snapshot_cutoff`, `knowledge_cutoff`, `review_status`.

Trả lời:

1. Trường hợp nào trả `NOT_EVALUATED` thay vì `DRIFT_NOT_FLAGGED`?
2. Có nên chặn publish chỉ vì PSI vượt một ngưỡng truyền miệng như 0,25 không?
3. Khi kênh mới đã được phê duyệt, làm sao vẫn lưu bằng chứng drift và lý do không coi nó là data defect?
4. Khi retry hoặc taxonomy mapping bị sửa, làm sao tái chạy mà không mất lịch sử so sánh?
5. Đề xuất ba cảnh báo dashboard tách **coverage**, **drift signal** và **review backlog**.

## 15. Đáp án và lời giải

### 15.1. Bài 1 — Số tiền

| Thống kê | Baseline | Current |
|---|---:|---:|
| Count | 12 | 12 |
| Min/Max | 50 / 220 | 50 / 350 |
| Mean | 111,25 | 177,50 |
| Median | 97,50 | 167,50 |
| P90 | 202 | 296 |

Histogram:

| Khoảng | Baseline count/share | Current count/share |
|---|---|---|
| `[0,100)` | `6/12 = 50%` | `2/12 ≈ 16,67%` |
| `[100,200)` | `4/12 ≈ 33,33%` | `4/12 ≈ 33,33%` |
| `[200,+∞)` | `2/12 ≈ 16,67%` | `6/12 = 50%` |

\[
\mathrm{TVD}=0{,}5
\left(\tfrac13+0+\tfrac13\right)
=\tfrac13\approx0{,}3333
\]

\[
\mathrm{PSI}
=\left(-\tfrac13\right)\ln(\tfrac13)
+\left(\tfrac13\right)\ln(3)
=\tfrac23\ln3\approx0{,}7324
\]

Cả ba bin đều có tỷ trọng dương ở hai kỳ nên PSI raw có giá trị hữu hạn. `100` vào MID, `200` vào HIGH. Nếu C03 đổi từ 100 thành 99, current trở thành LOW 3, MID 3, HIGH 6; mọi metric phụ thuộc current values/bins cần được tính lại (mean, median/quantile nếu bị ảnh hưởng, TVD, PSI, v.v.). Kết quả không tự chứng minh lỗi dữ liệu.

### 15.2. Bài 2 — Kênh và zero share

| Channel | Reference share | Current share |
|---|---:|---:|
| WEB | 6/12 = 50% | 3/12 = 25% |
| APP | 4/12 ≈ 33,33% | 3/12 = 25% |
| STORE | 2/12 ≈ 16,67% | 4/12 ≈ 33,33% |
| PARTNER | 0 | 2/12 ≈ 16,67% |

\[
\mathrm{TVD}
=\tfrac12\left(\tfrac14+\tfrac1{12}
+\tfrac16+\tfrac16\right)
=\tfrac13\approx0{,}3333
\]

Nếu chỉ INNER JOIN những category có ở cả hai kỳ, **PARTNER bị loại khỏi tập bucket** và tổng tỷ trọng một phía không còn biểu diễn đầy đủ population; kết quả TVD/PSI sẽ sai hoặc thiếu. Với `p_{\text{PARTNER}}=0` nhưng `q_{\text{PARTNER}}>0`, `\ln(q/p)` không hữu hạn. Cần `PSI_RAW=N/A`, không bỏ bucket.

Newly observed share của PARTNER trong current là **`2/12 ≈ 16,67%`**. Với `α=0,5` và `K=4`:

\[
p'_{\mathrm{PARTNER}}
=\frac{0+0{,}5}{12+0{,}5(4)}
=\frac{0{,}5}{14}\approx0{,}03571
\]

\[
q'_{\mathrm{PARTNER}}
=\frac{2+0{,}5}{12+0{,}5(4)}
=\frac{2{,}5}{14}\approx0{,}17857
\]

Đây là **tỷ trọng đã làm mượt**, nên kết quả PSI phải gọi là `PSI_SMOOTHED` với `α, K, taxonomy` và version, không phải PSI thô của dữ liệu. `WEB2` nếu là tên mới có mapping được phê duyệt sang WEB thì cần so trên taxonomy chung trước khi gắn cờ nhãn mới. Ba dòng null thuộc bucket **missing thống kê** nếu policy cho phép; đồng thời completeness rate phải báo số thiếu. Không tự gán các dòng đó cho channel `UNKNOWN` thật.

### 15.3. Bài 3 — Đối chiếu SQL và Java

SQL có **7 bucket**: 3 amount, 4 channel. TVD hai dimension đều ≈0,3333 **do các tỷ trọng tình cờ cho cùng tổng chênh lệch**, không chứng minh cùng nguyên nhân. Mean/median/P90 của SQL và Java khớp trong độ chính xác đã duyệt; `PSI(amount) ≈0,7324`, còn `PSI(channel)` không hữu hạn khi không smoothing.

Shuffle input không thay đổi kết quả vì các phép đếm sử dụng khóa period và bucket. Thêm C11 cùng event ID nhưng amount 900 tạo **duplicate logical key**: không được `DISTINCT` rồi tiếp tục, phải xác minh liệu đó là retry, bản revision hay conflict; nếu dữ liệu mâu thuẫn thì `NOT_EVALUATED` phần ảnh hưởng và quarantine. Amount null cần rule completeness và numeric eligibility/coverage; Java ví dụ ném lỗi preflight, orchestration ghi kết quả DQ. Khi current chỉ có 8 sự kiện so với `min=12`, không có cơ sở báo `TVD=0`; phải ghi `NOT_EVALUATED_INSUFFICIENT_SAMPLE`.

### 15.4. Bài 4 — Mẫu số và thời gian

Với expected 20, observed 16, numeric eligible 14, categorical eligible 15:

| KPI | Phép tính | Kết quả |
|---|---|---:|
| Event presence | `16/20` | **80%** |
| Numeric eligibility trên observed | `14/16` | **87,50%** |
| Numeric coverage trên expected | `14/20` | **70%** |
| Categorical coverage trên expected | `15/20` | **75%** |

Histogram 14 điểm chỉ mô tả phần eligible; **không thể chứng nhận 20 điểm expected không drift**. Khi có data arrival muộn, chốt `knowledge_cutoff` của lần chạy đầu và tạo run mới; không viết đè kết quả cũ. Nếu 16 dòng observed có hai record cùng event ID chưa phân giải, phải kiểm tra thực tế có bao nhiêu logical events hợp lệ, không mặc định 16. Tổng count bằng nhau không bác bỏ sai lệch khi hai nhóm sự kiện mất/thêm bù nhau.

### 15.5. Bài 5 — Tìm nguyên nhân

Hai giả thuyết nghiệp vụ hợp lệ: **mở kênh PARTNER** và **thay đổi cơ cấu sản phẩm/chiến dịch khiến giao dịch lớn hơn**. Hai giả thuyết lỗi: **mất một phần đơn WEB** hoặc **nhân bản/cắt sai dữ liệu STORE/PARTNER** (cũng cần kiểm tra lỗi đơn vị tiền). Bằng chứng gồm manifest, expected IDs, queue lag, source release, taxonomy effective date, chiến dịch, đơn hàng/ledger và phân bố từng kênh.

Vì PARTNER chỉ có hai dòng và không có baseline cùng loại, kết luận phù hợp là `NEW_SEGMENT_NO_BASELINE`/review, không tự cho TVD bằng 0 hay chứng nhận ổn định. Mọi amount tăng đồng loạt 1.000 lần có thể là lỗi scale/unit; cần kiểm tra schema và reconciliation **trước khi** thay baseline. Phân bố `P(X)` thay đổi không tự nói quan hệ dự đoán `P(Y|X)` đổi; muốn kết luận concept drift phải có nhãn/kết quả và phân tích quan hệ có kiểm soát.

### 15.6. Bài 6 — Quality gate và run version

Trả `NOT_EVALUATED` khi snapshot chưa chốt, thiếu manifest, baseline không approved, sample thấp, bin/taxonomy không tương thích, input duplicate chưa giải quyết hoặc đơn vị bị nghi sai. **Không** tự chặn publish chỉ do PSI vượt ngưỡng heuristic; cần calibration và xác định tác động. Nếu category mới hợp lệ, giữ `DRIFT_FLAGGED` và `VERIFIED_BUSINESS_SHIFT` như **hai sự kiện khác chiều**: có dịch chuyển nhưng không có lỗi dữ liệu đã xác định.

Tái chạy với snapshot/cutoff mới hoặc taxonomy sửa phải ghi `comparison_run_id`, `baseline_version`, `metric_version`, `taxonomy_version`, `reason_code` và liên kết tới run cũ. Ba cảnh báo tiêu biểu: (1) **presence/eligibility coverage** giảm; (2) numeric/categorical **TVD hoặc PSI** tăng theo phân đoạn với đủ mẫu; (3) **REVIEW_PENDING** quá SLA hoặc backlog tăng.

## 16. Checklist phân tích phân bố và drift trong DATA_QUALITY

1. **Chọn đúng population:** expected, observed, eligible được xác định riêng bằng manifest và snapshot.
2. **Khóa grain:** một logical event mỗi khóa trong run, phân giải retry/CDC và không nhân bản dữ liệu.
3. **Cố định phạm vi:** source, tenant, business calendar, event type, currency, amount unit, segment và knowledge cutoff.
4. **Preflight dữ liệu:** completeness, validity, uniqueness, accuracy/consistency cần thiết và timeliness trước khi chấm drift.
5. **Baseline có thẩm quyền:** approved, đủ mẫu, đã chốt time window và không chứa data error/leakage.
6. **Phân bố số đa góc nhìn:** min/max, mean, median, quantiles, histogram, missing và out-of-domain.
7. **Bin cố định:** dùng chung ranh giới đã version hóa cho reference và current, quy định nửa mở rõ.
8. **Phân bố phân loại đầy đủ:** frequency, share, new/retired category, missing, unknown và taxonomy version.
9. **Tính TVD đúng công thức:** dùng union bucket và tỷ trọng chưa làm tròn, không bỏ category chỉ có một phía.
10. **PSI có zero policy:** PSI thô N/A nếu bucket chỉ có ở một phía; smoothing có `α/K/version` nếu được phê duyệt.
11. **Không thần thánh hóa ngưỡng:** cảnh báo phụ thuộc cỡ mẫu, mùa vụ, effect size, uncertainty và business impact.
12. **Phân tách nguồn biến đổi:** mix shift, within-segment shift, nguồn mới, mapping lỗi hoặc dữ liệu đến muộn.
13. **Không suy data defect từ drift:** cần chứng từ, taxonomy registry, source reconciliation và owner review.
14. **Đo đúng coverage và KPI:** mẫu số expected với chất lượng đầu vào; metric drift dùng đúng eligible population.
15. **Quality gate có ngữ cảnh:** BLOCK lỗi đầu vào nghiêm trọng, review drift chưa rõ, cho phép verified shift theo policy.
16. **Audit và replay:** lưu raw reference, bins, baseline, metric/rule version, cutoff, evidence và kết quả trước–sau.

**Ghi nhớ:** **Phân bố số** cho biết hình dạng và mức độ giá trị; **phân bố phân loại** cho biết cơ cấu nhãn; **độ lệch phân bố** định lượng mức khác nhau giữa kỳ tham chiếu và kỳ hiện tại. Một TVD hay PSI lớn là **dấu hiệu cần điều tra**, không tự chứng minh dữ liệu sai. Chỉ khi kiểm tra đủ tập kỳ vọng, dùng bins/taxonomy/baseline cố định, phân biệt thay đổi nghiệp vụ với lỗi pipeline và giữ kết quả có version, hệ thống **DATA_QUALITY** mới giám sát biến động bằng SQL/Java một cách có thể tin cậy và giải thích.
