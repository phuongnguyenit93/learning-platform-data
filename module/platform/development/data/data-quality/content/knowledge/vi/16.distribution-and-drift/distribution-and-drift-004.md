# Phát hiện giá trị mới, giá trị biến mất và thay đổi độ đa dạng

Một nguồn đơn hàng tuần trước có các trạng thái giao hàng `STANDARD`, `EXPRESS` và `PICKUP`. Tuần này `PICKUP` không còn xuất hiện, nhưng hệ thống lại ghi nhận `LOCKER`. Đây có thể là **tính năng giao hàng mới**, một **thay đổi tên mã**, hoặc lỗi pipeline làm mất nhóm dữ liệu. Nếu chỉ kiểm tra số lượng mã phân biệt, ta vẫn thấy **ba mã ở mỗi tuần** và bỏ sót sự thay đổi. Nếu tự coi mọi mã mới là sai, ta có thể chặn một thay đổi nghiệp vụ hoàn toàn hợp lệ.

Bài học thuộc chương **Phân bố và biến động** của mô-đun **DATA_QUALITY**. Mô-đun hướng tới đánh giá chất lượng theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời** thay vì chỉ kiểm tra kiểu dữ liệu. Người học thực hành data profiling, quy tắc và chỉ số, phát hiện bất thường, xử lý bản ghi lỗi, giám sát pipeline, kiểm soát chất lượng bằng **SQL/PostgreSQL và Java**. Nội dung dưới đây tập trung vào ba phép đo thường bị đánh đồng: **giá trị mới**, **giá trị biến mất** và **độ đa dạng của phân bố**.

> **Ý chính:** Một giá trị “mới” chỉ có nghĩa **chưa xuất hiện trong tập tham chiếu đã định nghĩa**; một giá trị “biến mất” chỉ có nghĩa **không quan sát được trong kỳ hiện tại**. Cả hai chưa tự chứng minh dữ liệu sai. Độ đa dạng còn phụ thuộc **tỷ trọng của các giá trị**, không chỉ số loại giá trị.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt thay đổi **tập giá trị xuất hiện** (*support change*), thay đổi **tần suất phân bố** và thay đổi **số lượng/độ đa dạng các loại giá trị**.
2. Xác định mức hạt, phạm vi nguồn, nhóm phân tích, cửa sổ thời gian và phiên bản chuẩn hóa trước khi so sánh hai phân bố.
3. Tính **new-value share**, **disappeared-value share**, **Jaccard similarity**, **Shannon entropy**, **effective number of categories**, **HHI/Simpson** và **total variation distance**.
4. Giải thích tại sao **distinct count không đổi** vẫn có thể che dịch chuyển lớn, và tại sao distinct tăng có thể đơn thuần do quy mô mẫu lớn hơn.
5. Phân biệt **giá trị không được phép theo danh mục đóng** với **giá trị mới hợp lệ**, dữ liệu trống, lỗi mapping và **giá trị hiếm chưa được quan sát**.
6. Thiết kế baseline và quality gate có xét **manifest, watermark, NULL, sample size, mùa vụ và taxonomy version**.
7. Viết PostgreSQL để kiểm tra tính sẵn sàng, tìm loại xuất hiện/biến mất, tính tỷ trọng và độ đa dạng.
8. Dùng Java 17+ tính các metric từ bảng tần suất, không biến dữ liệu thiếu thành phân bố hợp lệ.
9. Thiết kế metric, cảnh báo, quy trình điều tra và bài tập có lời giải, đồng thời không phá hủy dữ liệu nguồn.

## 2. Ba hiện tượng khác nhau

Giả sử tập giá trị đã chuẩn hóa của một cột `delivery_method` ở kỳ cơ sở và kỳ hiện tại là:

\[
V_B=\{A,B,C\},\qquad V_C=\{A,B,D\}
\]

Khi đó:

| Hiện tượng | Định nghĩa theo ví dụ | Kết quả |
|---|---|---|
| **Giá trị mới so với baseline** | `V_C \ V_B` | `{D}` |
| **Giá trị không còn quan sát được** | `V_B \ V_C` | `{C}` |
| **Giá trị duy trì** | `V_B ∩ V_C` | `{A,B}` |
| **Số giá trị phân biệt** | `|V_B|`, `|V_C|` | Cả hai đều bằng **3** |
| **Thay đổi tần suất** | `p_C(v) − p_B(v)` trên hợp tất cả giá trị | Cần xem số dòng của từng giá trị |

Một phép `COUNT(DISTINCT delivery_method)` chỉ thấy **3 → 3**, hoàn toàn không phát hiện `C` biến mất và `D` xuất hiện.

### 2.1. “Mới” là khái niệm tương đối

Một nhãn có thể:

- **Mới trong kỳ hiện tại** nhưng đã từng xuất hiện sáu tháng trước.
- Mới ở tenant A nhưng quen thuộc ở tenant B.
- Mới đối với nguồn `WEB` nhưng đã được phép ở nguồn `PARTNER`.
- Mới về **chuỗi ký tự** nhưng không mới về **nghĩa**, do `PICK_UP` đổi thành `PICKUP`.
- Mới trong tập giá trị **đã quan sát**, nhưng có sẵn từ lâu trong danh mục mã **được cho phép**.

Vì vậy, mỗi metric cần công bố: `baseline_start/end`, `current_start/end`, `tenant_id`, `source_system`, `column_name`, `normalizer_version` và chính sách danh mục.

### 2.2. “Biến mất” không đồng nghĩa “bị xóa”

Giá trị `C` không xuất hiện trong 100 dòng hiện tại có thể do:

1. Dịch vụ C đã được ngừng theo kế hoạch.
2. Nguồn C không phát sinh giao dịch trong kỳ.
3. Tần suất C quá thấp nên tình cờ không được lấy mẫu.
4. File/partition của C chưa tới hoặc bị mất.
5. Có lỗi chuyển đổi C thành D.
6. Phạm vi hiện tại khác baseline, ví dụ chỉ còn một khu vực.

**Không đánh dấu `INVALID` hoặc xóa mã C chỉ vì current count = 0.** Cần kiểm tra baseline support, tính đầy đủ của snapshot, lượng dữ liệu và chứng cứ nguồn.

### 2.3. Độ đa dạng có nhiều cách đo

- **Richness/distinct count:** có bao nhiêu giá trị khác nhau?
- **Evenness:** tỷ trọng có cân bằng giữa các giá trị không?
- **Entropy/effective diversity:** một thước đo kết hợp số loại và độ cân bằng.
- **Concentration:** phân bố có tập trung vào một vài loại không?
- **Support overlap:** tập giá trị của hai kỳ còn bao nhiêu phần chung?

Các câu hỏi khác nhau yêu cầu **metric khác nhau**. Không đặt tên tất cả là `diversity_score` mà không định nghĩa công thức.

## 3. Ví dụ tính toán: cùng ba loại nhưng phân bố đổi rõ

Hai kỳ đều có **100 dòng đã chốt** và cùng một định nghĩa cột:

| Giá trị | Baseline: số dòng | Baseline: tỷ trọng | Hiện tại: số dòng | Hiện tại: tỷ trọng |
|---|---:|---:|---:|---:|
| `A` | 60 | 60% | 40 | 40% |
| `B` | 30 | 30% | 40 | 40% |
| `C` | 10 | 10% | 0 | 0% |
| `D` | 0 | 0% | 20 | 20% |
| **Tổng** | **100** | **100%** | **100** | **100%** |

Nhận xét đầu tiên:

- Giá trị mới: **D**, chiếm **20% dòng hiện tại**.
- Giá trị không thấy lại: **C**, từng chiếm **10% dòng baseline**.
- Giá trị còn chung: **A, B**.
- Distinct count: **3 → 3**, không đổi.
- Tỷ trọng của A: **60% → 40%**, giảm **20 điểm phần trăm**.
- Tỷ trọng của B: **30% → 40%**, tăng **10 điểm phần trăm**.

Những thay đổi này không được thấy đầy đủ bằng `COUNT(DISTINCT)` hay một phép kiểm tra danh mục mã đơn giản.

### 3.1. Tỷ lệ giá trị mới và giá trị biến mất

\[
\text{new-row-share}
=\frac{\sum_{v\in V_C\setminus V_B} n_C(v)}
       {\sum_{v\in V_C}n_C(v)}
\]

\[
\text{disappeared-prior-share}
=\frac{\sum_{v\in V_B\setminus V_C}n_B(v)}
       {\sum_{v\in V_B}n_B(v)}
\]

Với ví dụ:

```text
new-row-share           = 20 / 100 = 20%
disappeared-prior-share = 10 / 100 = 10%
```

**Không dùng cùng mẫu số cho hai metric một cách tùy tiện:** new share dựa vào **tập hiện tại**; disappeared prior share phản ánh **mức hiện diện trước đây** của những giá trị giờ không thấy. Đối với cột có NULL, quy định rõ hai metric trên dùng **tổng dòng có giá trị đã phân loại hợp lệ**, và đo NULL riêng.

### 3.2. Jaccard similarity của tập giá trị

\[
J(V_B,V_C)=\frac{|V_B\cap V_C|}{|V_B\cup V_C|}
\]

Ở đây `|giao|=2`, `|hợp|=4`:

\[
J=\frac24=0.5
\]

Jaccard **không dùng tần suất**: nếu D có một dòng hay một triệu dòng thì Jaccard vẫn bằng 0,5, miễn tập giá trị xuất hiện giữ nguyên. Đây là điểm mạnh khi quan tâm **đổi nhãn**, nhưng là giới hạn khi quan tâm **dịch chuyển lưu lượng**.

### 3.3. Total variation distance (TVD)

Trên **hợp của các giá trị** của hai kỳ, đặt `p_B(v)` và `p_C(v)` là tỷ trọng:

\[
TV=\frac12\sum_{v\in V_B\cup V_C}|p_B(v)-p_C(v)|
\]

Với A, B, C, D:

```text
A: |0.60 - 0.40| = 0.20
B: |0.30 - 0.40| = 0.10
C: |0.10 - 0.00| = 0.10
D: |0.00 - 0.20| = 0.20

TVD = (0.20 + 0.10 + 0.10 + 0.20)/2 = 0.30
```

TVD nằm trong `[0,1]` với hai phân bố xác suất trên cùng miền. Nó đo **độ dịch chuyển của toàn bộ tỷ trọng**, kể cả sự thay đổi bên trong các giá trị vẫn tồn tại. `TV=0,30` không tự mang nghĩa “30% bản ghi sai” hoặc “30% khách hàng đổi loại”: đây là khoảng cách giữa **hai phân bố tổng hợp**.

## 4. Độ đa dạng: entropy, hiệu dụng và mức tập trung

### 4.1. Shannon entropy

Với `k` loại có tỷ trọng dương `p_1,...,p_k`:

\[
H=-\sum_{i=1}^{k} p_i\ln(p_i)
\]

Dùng log tự nhiên, đơn vị entropy là **nats**. Quy ước `0\ln 0=0` theo giới hạn, nên loại có tỷ trọng 0 **không góp vào tổng**, không thực hiện `LN(0)` trực tiếp.

Với ví dụ:

```text
Baseline:
  H_B = -(0.6 ln 0.6 + 0.3 ln 0.3 + 0.1 ln 0.1)
      ≈ 0.897946 nats

Hiện tại:
  H_C = -(0.4 ln 0.4 + 0.4 ln 0.4 + 0.2 ln 0.2)
      ≈ 1.054920 nats

Thay đổi: ΔH = H_C - H_B ≈ +0.156974 nats.
```

Dù số loại vẫn là **3**, entropy **tăng** vì tỷ trọng hiện tại cân bằng hơn. Một cảnh báo `ΔH` cần ngưỡng theo **chính sách và kích thước mẫu**, không lấy độ tăng dương làm bằng chứng lỗi.

### 4.2. Effective number of categories

Định nghĩa:

\[
N_{\mathrm{eff}}=e^H
\]

Kết quả xấp xỉ:

- Baseline: `e^0.897946 ≈ 2,455` loại hiệu dụng.
- Hiện tại: `e^1.054920 ≈ 2,872` loại hiệu dụng.

Con số này giúp hiểu entropy trên thang **số loại tương đương nếu đều nhau**. Nó **không phải số loại thực tế**: distinct count ở cả hai kỳ vẫn bằng 3.

### 4.3. Herfindahl–Hirschman Index (HHI) và Simpson diversity

\[
HHI=\sum_{i=1}^k p_i^2
\qquad\text{và}\qquad
D_{\mathrm{Simpson}}=1-HHI
\]

Trong ví dụ:

```text
HHI_B = 0.60² + 0.30² + 0.10² = 0.46
HHI_C = 0.40² + 0.40² + 0.20² = 0.36

Simpson_B = 1 - 0.46 = 0.54
Simpson_C = 1 - 0.36 = 0.64
```

HHI giảm nghĩa là **mức tập trung giảm**; Simpson tăng nghĩa là **độ đa dạng tăng** theo định nghĩa này. Chúng cung cấp góc nhìn khác với richness và Jaccard.

### 4.4. Khi nào dùng metric nào?

| Metric | Tốt cho câu hỏi | Giới hạn |
|---|---|---|
| Distinct count | Có bao nhiêu giá trị khác nhau? | Không xét phân bố; nhạy với quy mô mẫu |
| New-value count/share | Những loại nào mới so với baseline? Chúng ảnh hưởng bao nhiêu dòng? | Không cho biết liệu loại mới hợp lệ |
| Disappeared count/prior share | Loại nào không thấy lại? Trước đó quan trọng tới mức nào? | Không xuất hiện có thể chỉ do lấy mẫu |
| Jaccard | Tập giá trị đã đổi nhiều không? | Bỏ qua tỷ trọng |
| TVD | Toàn bộ phân bố tần suất đã dịch chuyển bao xa? | Không giải thích nguyên nhân và mức độ tin cậy |
| Entropy / effective categories | Phân bố đều hay dồn vào vài loại? | Có thể thay đổi vì cỡ mẫu và cấu trúc tập loại |
| HHI / Simpson | Mức tập trung hoặc độ đa dạng? | Không định danh loại nào xuất hiện/biến mất |

**Không thay một metric bằng một metric khác chỉ vì cả hai cùng có tên “drift”.** Chúng trả lời những câu hỏi khác nhau.

## 5. Quy mô mẫu và giá trị hiếm: “biến mất” có thể là ngẫu nhiên

Giả sử loại `RARE` có xác suất xuất hiện thật là `p=1%`, mỗi sự kiện được lấy mẫu độc lập từ phân bố ổn định. Xác suất **không thấy một lần nào** trong `n` quan sát là:

\[
P(\text{không thấy RARE})=(1-p)^n
\]

- Với `n=50`: `(0,99)^50 ≈ 0,605`, tức khoảng **60,5%**.
- Với `n=500`: `(0,99)^500 ≈ 0,00657`, tức khoảng **0,66%**.

Cùng một giá trị biến mất nhưng **n=50** và **n=500** cho bằng chứng khác nhau về sự thay đổi. Công thức chỉ là ví dụ dưới **giả định các quan sát độc lập và xác suất không đổi**. Dữ liệu thực tế có cụm theo khách hàng, mùa vụ, thiếu bản ghi, hoặc baseline `p` chỉ là ước lượng—không tự dùng những số trên làm p-value chính thức.

### 5.1. Thiết lập điều kiện theo độ phổ biến

Có thể chia:

- **Giá trị được yêu cầu theo hợp đồng/danh mục đóng:** nếu kỳ đã chốt bắt buộc chứa một loại, sự vắng mặt là **vi phạm điều kiện nghiệp vụ**, không phụ thuộc việc nó hiếm.
- **Loại có hỗ trợ lớn ở baseline:** biến mất toàn bộ có thể được ưu tiên điều tra.
- **Loại hiếm:** không thấy trong một kỳ có thể cần nhiều kỳ xác nhận, hoặc cảnh báo mức thấp.
- **Loại hợp lệ chỉ hoạt động theo mùa:** phải so với lịch phù hợp, không so bừa hai kỳ khác mùa.

Ví dụ ngưỡng **min_baseline_count=20**, **min_baseline_share=2%** và phải vắng mặt **hai kỳ đầy đủ liên tiếp** có thể được cấu hình cho một nguồn; đây **không phải ngưỡng chung cho mọi dataset**. Nếu mã được hợp đồng yêu cầu xuất hiện trong mỗi kỳ, áp rule hard khác.

### 5.2. Distinct count phụ thuộc số dòng

Với dữ liệu có nhiều giá trị hiếm, khi số dòng tăng từ 1.000 lên 100.000, khả năng phát hiện nhiều nhãn hiếm tăng lên **dù phân bố gốc không đổi**. Một metric `distinct_count` tăng không tự chứng minh taxonomy mở rộng.

Cần báo cùng lúc:

- `non_null_rows` và tổng raw rows.
- Distinct count trên **toàn bộ tập** hoặc trên **mẫu có thiết kế cố định**.
- Tỷ trọng top-k, tail mass, tỷ lệ singleton (loại xuất hiện đúng một lần).
- Entropy/HHI và khoảng bất định khi có phép ước lượng.
- Phiên bản thuật toán đếm: **exact count** hay phương pháp xấp xỉ (ví dụ HyperLogLog) và sai số của nó.

Với bài toán cần khẳng định **một mã cấm mới xuất hiện**, phải dùng kiểm tra chính xác theo danh mục; **không dùng ước lượng distinct** để quyết định quyền phát hành dữ liệu.

## 6. Mức hạt, phạm vi và chuẩn hóa: điều kiện so sánh công bằng

Chọn một mức hạt ví dụ:

```text
Một dòng = một event đã được chấp nhận tại nguồn.
Key        = (snapshot_id, tenant_id, source_system, event_id)
Category   = delivery_method_canonical
Comparison = baseline snapshot B vs current snapshot C
Scope      = cùng tenant, nguồn, loại event, cohort và luật chốt dữ liệu
```

Một event bị retry hai lần phải được xử lý **unique/idempotent** trước khi đếm. Nếu baseline đếm **đơn hàng** nhưng kỳ hiện tại đếm **dòng hàng** hoặc **sự kiện trạng thái**, phân bố có thể khác dù nghiệp vụ không đổi.

### 6.1. Quy tắc chuẩn hóa phải có version

Ví dụ nguồn thay chuỗi:

```text
PICK_UP    → PICKUP
EXP_SHIP   → EXPRESS
NULL       → vẫn là NULL/UNCLASSIFIED
```

Nếu baseline dùng `PICK_UP` còn current dùng `PICKUP`, truy vấn so chuỗi gốc sẽ báo **một loại biến mất và một loại mới** dù hai chuỗi có cùng nghĩa. Ngược lại, gộp hai mã thật sự khác nhau vào một mã chung có thể **che mất thay đổi chất lượng**.

Cần quản lý:

1. `source_code` và `canonical_code`.
2. `mapping_version` và khoảng hiệu lực `valid_from/valid_to`.
3. Chủ sở hữu danh mục, bằng chứng/đơn vị phê duyệt.
4. Quy tắc mã rỗng, khoảng trắng, chữ hoa/thường, Unicode.
5. Danh mục **mở** (cho phép mã mới) hoặc **đóng** (ngoài danh mục là lỗi).
6. Khả năng **chuẩn hóa cả B và C theo cùng một phiên bản so sánh**.

Không sửa giá trị raw để làm mất dấu thay đổi nguồn. Dữ liệu cần giữ **raw → canonical → metric** kèm lineage.

### 6.2. Không đồng nhất NULL, trống và mã UNKNOWN

| Giá trị | Trường hợp có thể gặp | Cách đo |
|---|---|---|
| `NULL` | Thiếu thông tin hoặc cột chưa được nạp | Metric completeness/unknown riêng |
| Chuỗi rỗng `''` | Lỗi format hoặc giá trị thiếu sau chuẩn hóa | Phân loại trước khi phân bố |
| `UNKNOWN` là mã nghiệp vụ có định nghĩa | Hệ thống nguồn xác nhận có trạng thái “chưa xác định” | Có thể là một category có nghĩa, nếu hợp đồng cho phép |
| `OTHER` | Danh mục tự gom tail | Cần biết logic gom và tỷ lệ tail |
| Giá trị không thuộc danh mục đóng | Lỗi validity/danh mục | Hard rule, không chỉ novelty alert |

Nếu pipeline tự thay mọi `NULL` bằng chuỗi `UNKNOWN`, distinct count và entropy có thể thay đổi trong khi **độ đầy đủ thật lại giảm**. Hãy lưu `null_rate` riêng và chỉ đưa `UNKNOWN` vào phân bố khi nó là **giá trị có nghĩa được hợp đồng công nhận**.

## 7. Baseline theo thời gian: không so hai tập dữ liệu tùy tiện

Một baseline có thể là:

- **Kỳ trước:** tuần D−1 so tuần D, phù hợp nguồn có nhịp đều.
- **Rolling window:** gộp bốn hoặc tám tuần đã chốt trước hiện tại.
- **Cùng mùa vụ:** so cùng thứ trong tuần, cùng mùa, cùng kỳ khuyến mãi.
- **Reference population đã chốt:** tập mã/nguồn chuẩn do domain owner duyệt.
- **Per-segment baseline:** mỗi tenant, source, channel, product category có riêng một phân bố nếu có đủ dữ liệu.

**Không đưa các bản ghi hiện tại đang được kiểm tra vào baseline** rồi gọi đó là sự ổn định. Với rolling baseline, dùng cửa sổ `[start,end)` kết thúc **trước** cửa sổ current; lưu `baseline_snapshot_id` và phiên bản cutoff.

### 7.1. Những thay đổi không phải lỗi dữ liệu

- Launch mã giao hàng mới được phê duyệt.
- Ngừng một kênh bán hoặc sản phẩm.
- Khuyến mãi làm tăng tỷ trọng một nhóm.
- Cơ cấu khách hàng chuyển từ web sang app.
- Ngày lễ hoặc thay đổi địa lý của nhóm giao dịch.
- Phạm vi dữ liệu được chủ sở hữu cố ý thu hẹp.

Những thay đổi này vẫn có thể là **drift đáng ghi nhận**, nhưng phân loại là **BUSINESS_CHANGE** chứ không tự gọi `DATA_ERROR`.

### 7.2. Những thay đổi có thể do pipeline

- Bỏ sót partition hoặc một source connector.
- Mapping mới đổi nhầm `PICKUP` thành `LOCKER`.
- Không phân biệt hoa/thường làm sinh mã mới giả.
- Retry/CDC làm nhân bản một số event, tăng tỷ trọng mã của chúng.
- Trường mới có tỉ lệ `NULL` tăng, nhưng chỉ nhìn non-null distribution thì vẫn bình thường.
- Thay đổi định nghĩa mẫu số/đơn vị từ event sang order.
- Dữ liệu hiện tại chưa chốt nhưng baseline đã chốt, làm các loại ít hoạt động xuất hiện muộn.

Vì vậy, trước anomaly score phải có **gate dữ liệu đủ, đúng và cùng phạm vi**. Nếu gate không đạt, trả `NOT_COMPARABLE` hoặc `UNKNOWN` thay vì đưa một khoảng cách phân bố thiếu bằng chứng vào quyết định.

## 8. Data contract cho giám sát giá trị và phân bố

Ví dụ cho cột `delivery_method_canonical`:

| Trường hợp đồng | Giá trị minh họa |
|---|---|
| `metric_id` | `orders.delivery_method_distribution` |
| `grain` | Một event được chấp nhận, unique theo `(snapshot,tenant,source,event_id)` |
| `scope` | `tenant=T1, source=WEB, event_type=ORDER_CREATED` |
| `baseline` | Snapshot tuần trước đã chốt |
| `current` | Snapshot tuần này đã chốt |
| `category_mapping_version` | `delivery-codes-v3`, áp cho cả hai |
| `denominator` | Event có category canonical hợp lệ, không bao gồm NULL |
| `null_policy` | Đo riêng missing category và mức tăng |
| `manifest_policy` | Số dòng và watermark khớp nguồn |
| `allowlist` | Danh mục hiệu lực theo business date, có version |
| `new_value_policy` | Mã hợp lệ mới: WARN/REVIEW; mã cấm: BLOCK |
| `disappearance_policy` | Xét baseline support, tính bắt buộc và kỳ liên tiếp |
| `diversity_metrics` | Distinct, H, exp(H), HHI, TVD, Jaccard |
| `rule_version` | `dist-v1.0` |
| `as_of` | Mốc đánh giá cố định lưu cùng run |
| `owner` | Data steward của nguồn và consumer |

**Không dùng các con số ngưỡng minh họa như chuẩn ngành.** Tỷ lệ 10% mã mới có thể bình thường trong dữ liệu tags mở, nhưng nghiêm trọng trong cột quốc gia của một thị trường chỉ kinh doanh nội địa.

## 9. PostgreSQL: lưu snapshot và manifest

Các ví dụ dùng **PostgreSQL 15+**. Giả định dữ liệu sự kiện đã qua phân loại và xử lý retry đúng mức hạt; bảng sau lưu cả category raw lẫn canonical.

```sql
CREATE TABLE dq_category_snapshot_manifest (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_rows BIGINT NOT NULL,
    is_closed BOOLEAN NOT NULL,
    closed_at TIMESTAMPTZ,
    category_mapping_version TEXT NOT NULL,
    source_contract_version TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, source_system),
    CHECK (window_end > window_start),
    CHECK (expected_rows >= 0),
    CHECK (NOT is_closed OR closed_at IS NOT NULL)
);

CREATE TABLE dq_category_observation (
    snapshot_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    category_raw TEXT,
    category_norm TEXT,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id, source_system, event_id
    ),
    FOREIGN KEY (snapshot_id, tenant_id, source_system)
        REFERENCES dq_category_snapshot_manifest(
            snapshot_id, tenant_id, source_system
        )
);
```

Ở đây `expected_rows` là số event **được kỳ vọng trong phạm vi sau các rule loại trừ đã ghi trong source contract**, bao gồm cả event có category `NULL`. Nếu con số trên manifest đếm raw records nhưng bảng chỉ chứa accepted events, hai phía không cùng mẫu số và truy vấn đối soát sẽ báo sai.

Các điều kiện khác của production:

- Snapshot phải được **chốt bất biến**, hoặc có version/time travel đầy đủ.
- `event_id` unique theo hợp đồng nguồn; nếu nguồn không bảo đảm ID duy nhất phải có định danh thay thế **có căn cứ**, không dựa vào row number mỗi retry.
- `category_norm` được tạo bởi normalizer có version và được kiểm tra phù hợp danh mục; không tự suy từ `BTRIM(category_raw)` trong lúc phân tích.
- Mọi cửa sổ `[window_start,window_end)` phải được ghi cùng timezone/instant rõ ràng, tránh so tuần có số ngày khác.
- `is_closed=TRUE` chỉ là tín hiệu vận hành; vẫn phải đối soát **số dòng nguồn, trạng thái nguồn, watermark và tính đầy đủ**, không chỉ tin một cờ.

### 9.1. Một điểm quan trọng về phạm vi

Hai snapshot chỉ nên so khi:

```text
tenant_id, source_system, event_type tương thích
business scope / population definition tương thích
canonical category mapping cùng version hoặc được quy đổi
hai manifest đã đóng và xác minh
window length/cadence và mùa vụ có thể so
không mất event do pipeline
```

Nếu source A có 100 dòng ở baseline nhưng source B có 100 dòng ở current, hai số bằng nhau **không tạo thành cơ sở so sánh**. Phạm vi phải đồng nhất theo hợp đồng.

## 10. PostgreSQL: preflight trước khi đo drift

Ví dụ `$1` = baseline snapshot ID, `$2` = current snapshot ID, `$3` = tenant, `$4` = source. Truy vấn dưới đây kiểm tra mức hạt và một số tín hiệu đủ điều kiện:

```sql
SELECT
    m.snapshot_id,
    m.tenant_id,
    m.source_system,
    m.window_start,
    m.window_end,
    m.category_mapping_version,
    m.source_contract_version,
    m.is_closed,
    m.expected_rows,
    COUNT(o.event_id) AS observed_rows,
    COUNT(o.event_id) FILTER (
        WHERE o.category_norm IS NULL
           OR BTRIM(o.category_norm) = ''
    ) AS null_or_blank_category_rows,
    COUNT(DISTINCT NULLIF(BTRIM(o.category_norm), ''))
        AS nonblank_distinct_categories,
    CASE
        WHEN m.is_closed IS FALSE
            THEN 'NOT_FINAL'
        WHEN COUNT(o.event_id) <> m.expected_rows
            THEN 'ROW_COUNT_MISMATCH'
        WHEN COUNT(o.event_id) = 0
            THEN 'EMPTY_SNAPSHOT'
        ELSE 'CANDIDATE_READY'
    END AS snapshot_readiness
FROM dq_category_snapshot_manifest AS m
LEFT JOIN dq_category_observation AS o
  ON o.snapshot_id = m.snapshot_id
 AND o.tenant_id = m.tenant_id
 AND o.source_system = m.source_system
WHERE m.snapshot_id IN ($1, $2)
  AND m.tenant_id = $3
  AND m.source_system = $4
GROUP BY
    m.snapshot_id, m.tenant_id, m.source_system,
    m.window_start, m.window_end,
    m.category_mapping_version,
    m.source_contract_version,
    m.is_closed, m.expected_rows
ORDER BY m.snapshot_id;
```

**Đừng bỏ qua các bước ngoài SQL này:**

1. Phải có **đúng hai manifest** cho baseline/current (và hai ID khác nhau); nếu chỉ có một hàng, phép so sánh chưa được phép.
2. Hai phiên bản `category_mapping_version` và định nghĩa quần thể phải tương thích; nếu khác, tái chuẩn hóa về **một mapping version được duyệt** hoặc trả `MAPPING_MISMATCH`.
3. Tập event phải được chốt và có **bằng chứng từ nguồn**, không chỉ `observed_rows = expected_rows` trên một manifest cũng bị sai.
4. `null_or_blank_category_rows` cần được giám sát; hai snapshot có tỷ lệ NULL khác nhau có thể gây drift giả trong phần non-null.
5. Vì bảng đã có unique key, `COUNT(o.event_id)` không nhân đôi event cùng khóa; nhưng **không chứng minh** dữ liệu nguồn không mất event trước khi nạp.
6. `CANDIDATE_READY` chỉ là kiểm tra **một phần**, chưa phải `PASS` của toàn bộ data quality gate.

Một snapshot có 100 event nhưng 80 event thiếu category có thể vẫn qua kiểm tra số dòng; phân bố trên 20 giá trị còn lại **không đại diện** cho toàn bộ nguồn. Phải báo rõ `valid_category_rows` và `null_rate`.

## 11. SQL: phát hiện giá trị mới và biến mất

Chạy truy vấn khi **preflight PASS** và hai snapshot đã được xác nhận cùng mapping/phạm vi. Bản dưới đây so các `category_norm` có giá trị, không tự coi `NULL` là một category.

```sql
-- $1 = baseline snapshot; $2 = current snapshot
-- $3 = tenant_id;        $4 = source_system
WITH baseline_counts AS (
    SELECT
        category_norm AS category,
        COUNT(*)::BIGINT AS n
    FROM dq_category_observation
    WHERE snapshot_id = $1
      AND tenant_id = $3
      AND source_system = $4
      AND category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY category_norm
),
current_counts AS (
    SELECT
        category_norm AS category,
        COUNT(*)::BIGINT AS n
    FROM dq_category_observation
    WHERE snapshot_id = $2
      AND tenant_id = $3
      AND source_system = $4
      AND category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY category_norm
),
totals AS (
    SELECT
        COALESCE(
            (SELECT SUM(n) FROM baseline_counts), 0
        ) AS baseline_nonnull_rows,
        COALESCE(
            (SELECT SUM(n) FROM current_counts), 0
        ) AS current_nonnull_rows
),
compared AS (
    SELECT
        COALESCE(b.category, c.category) AS category,
        COALESCE(b.n, 0) AS baseline_rows,
        COALESCE(c.n, 0) AS current_rows,
        CASE
            WHEN b.category IS NULL THEN 'NEW'
            WHEN c.category IS NULL THEN 'DISAPPEARED'
            ELSE 'PERSISTING'
        END AS category_state
    FROM baseline_counts AS b
    FULL OUTER JOIN current_counts AS c
      ON c.category = b.category
)
SELECT
    x.category,
    x.category_state,
    x.baseline_rows,
    x.current_rows,
    ROUND(
        100.0 * x.baseline_rows
        / NULLIF(t.baseline_nonnull_rows, 0), 4
    ) AS baseline_share_pct,
    ROUND(
        100.0 * x.current_rows
        / NULLIF(t.current_nonnull_rows, 0), 4
    ) AS current_share_pct,
    ROUND(
        100.0 * x.current_rows
        / NULLIF(t.current_nonnull_rows, 0)
        - 100.0 * x.baseline_rows
        / NULLIF(t.baseline_nonnull_rows, 0),
        4
    ) AS share_change_percentage_points
FROM compared AS x
CROSS JOIN totals AS t
ORDER BY
    CASE x.category_state
        WHEN 'NEW' THEN 1
        WHEN 'DISAPPEARED' THEN 2
        ELSE 3
    END,
    x.category;
```

Truy vấn trả **một hàng trên một loại thuộc hợp của hai tập**, gồm tần suất, tỷ trọng và trạng thái.

- `NEW`: loại có ít nhất một dòng trong current, không có dòng ở baseline.
- `DISAPPEARED`: có baseline nhưng không có dòng ở current.
- `PERSISTING`: có dòng ở cả hai, nhưng tỷ trọng vẫn có thể thay đổi lớn.
- `share_change_percentage_points` là **điểm phần trăm**, không phải phần trăm thay đổi tương đối. Ví dụ 60% → 40% là **−20 điểm %**, tương ứng **−33,33% tương đối**.

Nếu một trong hai snapshot không có giá trị non-null, mẫu số bằng 0 và các tỷ trọng trở thành `NULL`: **phải chặn so sánh ở preflight**, không diễn giải mọi giá trị của kỳ còn lại là “mới” hoặc “biến mất”.

### 11.1. Tính tỷ lệ mới và tỷ lệ biến mất sau khi lưu bảng so sánh

Giả sử query trên được materialize vào `dq_category_change_result` với `run_id`, `category_state`, `baseline_rows`, `current_rows` và tính chất unique theo `(run_id,category)`:

```sql
SELECT
    run_id,
    SUM(current_rows) FILTER (
        WHERE category_state = 'NEW'
    ) AS new_value_rows,
    SUM(baseline_rows) FILTER (
        WHERE category_state = 'DISAPPEARED'
    ) AS disappeared_prior_rows,
    COUNT(*) FILTER (
        WHERE category_state = 'NEW'
    ) AS new_distinct_values,
    COUNT(*) FILTER (
        WHERE category_state = 'DISAPPEARED'
    ) AS disappeared_distinct_values,
    COUNT(*) FILTER (
        WHERE category_state = 'PERSISTING'
    ) AS retained_distinct_values,
    ROUND(
        100.0 * COALESCE(SUM(current_rows) FILTER (
            WHERE category_state = 'NEW'
        ),0) / NULLIF(SUM(current_rows),0), 2
    ) AS new_row_share_pct,
    ROUND(
        100.0 * COALESCE(SUM(baseline_rows) FILTER (
            WHERE category_state = 'DISAPPEARED'
        ),0) / NULLIF(SUM(baseline_rows),0), 2
    ) AS disappeared_prior_share_pct
FROM dq_category_change_result
WHERE run_id = $1
GROUP BY run_id;
```

`dq_category_change_result` ở đây là **bảng kết quả đã lưu từ mục 11**, không phải bảng đã được tạo bởi DDL mục 9. Để thực thi đoạn tổng hợp, ETL phải tạo bảng/schema kết quả và ghi đúng một dòng trên một loại cho mỗi `run_id`; không tự giả định bảng tồn tại sẵn.

Cả **new value count** và **new row share** đều cần báo: một loại mới chiếm 0,01% dòng và một loại mới chiếm 40% dòng không có mức độ tác động như nhau.

## 12. SQL: đo entropy, effective diversity và HHI

Truy vấn độc lập dưới đây tính các chỉ số cho từng snapshot, dùng `NUMERIC`/`LN` trong PostgreSQL. Các category `NULL` hoặc trắng bị loại theo đúng hợp đồng, và phải báo missing rate bên cạnh.

```sql
WITH periods AS (
    SELECT
        'baseline'::TEXT AS period,
        category_norm
    FROM dq_category_observation
    WHERE snapshot_id = $1
      AND tenant_id = $3
      AND source_system = $4

    UNION ALL

    SELECT
        'current'::TEXT AS period,
        category_norm
    FROM dq_category_observation
    WHERE snapshot_id = $2
      AND tenant_id = $3
      AND source_system = $4
),
counts AS (
    SELECT
        period,
        category_norm,
        COUNT(*)::NUMERIC AS n
    FROM periods
    WHERE category_norm IS NOT NULL
      AND BTRIM(category_norm) <> ''
    GROUP BY period, category_norm
),
shares AS (
    SELECT
        period,
        category_norm,
        n,
        n / NULLIF(
            SUM(n) OVER (PARTITION BY period), 0
        ) AS p
    FROM counts
)
SELECT
    period,
    SUM(n) AS nonnull_rows,
    COUNT(*) AS distinct_categories,
    ROUND(-SUM(p * LN(p)), 6) AS shannon_entropy_nats,
    ROUND(EXP(-SUM(p * LN(p))), 4)
        AS effective_categories,
    ROUND(SUM(p * p), 6) AS hhi,
    ROUND(1 - SUM(p * p), 6) AS simpson_diversity
FROM shares
GROUP BY period
ORDER BY period;
```

Chỉ có `n>0` mới vào `shares`, nên không tính `LN(0)`. Nếu một snapshot không có dòng hợp lệ, truy vấn **không tạo hàng** cho kỳ đó; preflight phải đánh dấu `NOT_MEASURED` thay vì nhận thiếu kết quả là entropy bằng 0.

**Lưu ý thống kê:** `PERCENTILE_CONT` không xuất hiện ở đây vì đang đo tần suất các loại, không phải median của một biến số liên tục. Các chỉ số này là **thống kê mô tả trên tập quan sát**, chưa có kiểm định hay khoảng tin cậy. Nếu quy mô mẫu hoặc cơ cấu nguồn thay đổi, cần giải thích trước khi so ngưỡng.

### 12.1. Total variation distance trong SQL

Sau khi có **bảng kết quả category-level** từ mục 11 với tỷ trọng trên cùng tập giá trị, có thể tính TVD. Giả định có `dq_category_change_result(run_id, baseline_rows, current_rows)`:

```sql
WITH totals AS (
    SELECT
        run_id,
        SUM(baseline_rows)::NUMERIC AS b_total,
        SUM(current_rows)::NUMERIC AS c_total
    FROM dq_category_change_result
    WHERE run_id = $1
    GROUP BY run_id
)
SELECT
    t.run_id,
    CASE
        WHEN t.b_total > 0 AND t.c_total > 0
        THEN
            SUM(ABS(
                r.baseline_rows::NUMERIC / t.b_total
                - r.current_rows::NUMERIC / t.c_total
            )) / 2
        ELSE NULL
    END AS total_variation_distance
FROM totals AS t
JOIN dq_category_change_result AS r
  ON r.run_id = t.run_id
GROUP BY t.run_id, t.b_total, t.c_total;
```

TVD đo khoảng cách trên **hợp tập giá trị**. Với ví dụ ở mục 3, TVD = **0,30**. Nó sẽ bằng 0 khi hai phân bố có cùng tỷ trọng sau khi chuẩn hóa, bất kể tổng số dòng là 100 hay 10.000; vì vậy cần theo dõi **volume drift** riêng.

### 12.2. Jaccard từ bảng thay đổi category

```sql
SELECT
    run_id,
    COUNT(*) FILTER (
        WHERE category_state = 'PERSISTING'
    )::NUMERIC
    / NULLIF(COUNT(*),0) AS category_jaccard
FROM dq_category_change_result
WHERE run_id = $1
GROUP BY run_id;
```

Bảng so sánh chỉ có **một dòng cho mỗi category trong hợp hai tập**, nên mẫu số `COUNT(*)` chính là `|V_B ∪ V_C|`. Nếu cả hai tập rỗng thì metric không xác định theo hợp đồng này; **không tự gán Jaccard=1** rồi kết luận hai kỳ có chất lượng tốt.

## 13. Java 17+: tính metric từ bảng tần suất

Ví dụ nhận **`Map<category,count>` đã được chuẩn hóa, cùng scope, cùng mapping version và đã chốt**. Nó chỉ dùng các category hợp lệ, không gồm `NULL`. Để tránh kết luận sai trên dữ liệu chưa chốt, hàm yêu cầu hai cờ `baselineClosed` và `currentClosed`, đồng thời từ chối phân bố rỗng hoặc count không hợp lệ.

```java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public final class CategoryDriftMetrics {
    public enum State { READY, NOT_FINAL, NO_CATEGORIZED_DATA }

    public record Diversity(
        long rows,
        int distinctCategories,
        double entropyNats,
        double effectiveCategories,
        double hhi
    ) {}

    public record Comparison(
        Set<String> newValues,
        Set<String> disappearedValues,
        Set<String> retainedValues,
        long newValueRows,
        long disappearedPriorRows,
        double newRowShare,
        double disappearedPriorShare,
        double jaccard,
        double totalVariation,
        Diversity baseline,
        Diversity current
    ) {}

    public record Result(State state, Comparison comparison) {}

    private static long checkedTotal(Map<String, Long> counts) {
        if (counts == null)
            throw new IllegalArgumentException("Missing counts");

        long total = 0;
        for (Map.Entry<String, Long> entry : counts.entrySet()) {
            String category = entry.getKey();
            Long n = entry.getValue();
            if (category == null || category.isBlank()
                    || n == null || n <= 0) {
                throw new IllegalArgumentException(
                    "Invalid category/count"
                );
            }
            total = Math.addExact(total, n);
        }
        return total;
    }

    private static Diversity diversity(
            Map<String, Long> counts, long total) {
        double entropy = 0;
        double hhi = 0;
        for (long n : counts.values()) {
            double p = n / (double) total;
            entropy -= p * Math.log(p);
            hhi += p * p;
        }
        return new Diversity(
            total, counts.size(), entropy, Math.exp(entropy), hhi
        );
    }

    public static Result compare(
            Map<String, Long> baseline,
            Map<String, Long> current,
            boolean baselineClosed,
            boolean currentClosed) {

        // Snapshot chưa chốt: không được đánh giá drift.
        if (!baselineClosed || !currentClosed)
            return new Result(State.NOT_FINAL, null);

        long bTotal = checkedTotal(baseline);
        long cTotal = checkedTotal(current);
        if (bTotal == 0 || cTotal == 0)
            return new Result(State.NO_CATEGORIZED_DATA, null);

        Set<String> union = new TreeSet<>(baseline.keySet());
        union.addAll(current.keySet());

        Set<String> retained = new TreeSet<>(baseline.keySet());
        retained.retainAll(current.keySet());

        Set<String> appeared = new TreeSet<>(current.keySet());
        appeared.removeAll(baseline.keySet());

        Set<String> disappeared =
            new TreeSet<>(baseline.keySet());
        disappeared.removeAll(current.keySet());

        long newRows = 0;
        for (String category : appeared) {
            newRows = Math.addExact(
                newRows, current.get(category)
            );
        }

        long vanishedPriorRows = 0;
        for (String category : disappeared) {
            vanishedPriorRows = Math.addExact(
                vanishedPriorRows, baseline.get(category)
            );
        }

        double distance = 0;
        for (String category : union) {
            double pB = baseline.getOrDefault(category, 0L)
                / (double) bTotal;
            double pC = current.getOrDefault(category, 0L)
                / (double) cTotal;
            distance += Math.abs(pB - pC);
        }

        Comparison metrics = new Comparison(
            Set.copyOf(appeared),
            Set.copyOf(disappeared),
            Set.copyOf(retained),
            newRows,
            vanishedPriorRows,
            newRows / (double) cTotal,
            vanishedPriorRows / (double) bTotal,
            retained.size() / (double) union.size(),
            distance / 2,
            diversity(baseline, bTotal),
            diversity(current, cTotal)
        );
        return new Result(State.READY, metrics);
    }

    public static void main(String[] args) {
        Map<String, Long> baseline = Map.of(
            "A", 60L, "B", 30L, "C", 10L
        );
        Map<String, Long> current = Map.of(
            "A", 40L, "B", 40L, "D", 20L
        );

        Result result = compare(
            baseline, current, true, true
        );
        Comparison x = result.comparison();
        System.out.println(result.state());              // READY
        System.out.println(x.newValues());               // [D]
        System.out.println(x.disappearedValues());       // [C]
        System.out.println(x.newRowShare());             // 0.2
        System.out.println(x.disappearedPriorShare());   // 0.1
        System.out.println(x.jaccard());                 // 0.5
        System.out.println(x.totalVariation());          // ~0.3
        System.out.printf("%.6f%n",
            x.baseline().entropyNats());                 // ~0.897946
        System.out.printf("%.6f%n",
            x.current().entropyNats());                  // ~1.054920
    }
}
```

**Những điều đoạn code không tự làm:**

- Không tải/sinh manifest và không chứng minh snapshot thật sự đầy đủ; hai cờ `...Closed` chỉ là điều kiện đầu vào, chưa thay thế **reconciliation**.
- Không chuyển `category_raw` sang canonical. Normalizer phải chạy trước, cùng version cho hai kỳ.
- Không xác minh một mã mới có nằm trong **allowlist theo ngày hiệu lực**.
- Không xác định hai cửa sổ có cùng quần thể, cùng độ dài và thời điểm chốt.
- Không xử lý missing/null category vì `Map` cố ý chỉ chứa giá trị đã phân loại; phải giám sát missing rate riêng.
- Không áp ngưỡng anomaly để tự xóa/đổi dữ liệu.
- Không ước lượng độ bất định thống kê; các chỉ số mô tả từ hai mẫu có thể thay đổi vì mẫu hữu hạn.

Java dùng `double` cho tỷ trọng, log và entropy vì đây là **chỉ số phân tích**; nếu đang tính tiền hoặc giá trị đòi hỏi decimal chính xác, phải dùng `BigDecimal`. Với bộ dữ liệu cực lớn, cần kiểm soát overflow khi cộng count; `Math.addExact` trả lỗi rõ thay vì âm thầm tràn `long`.

## 14. Tách signal khỏi kết luận: quality gate nhiều lớp

Một thiết kế rõ ràng dùng **ít nhất ba nhóm kiểm tra**.

### 14.1. Hard rules về độ hợp lệ và bảo toàn

| Rule | Khi vi phạm | Lý do |
|---|---|---|
| Category ngoài **danh mục đóng có hiệu lực** | `BLOCK/INVALID_CATEGORY` theo policy | Giá trị không được phép, độc lập với tần suất |
| Thiếu event nguồn so với manifest | `BLOCK/UNKNOWN` | Phân bố không đáng tin |
| Khóa event trùng làm nhân số dòng | `BLOCK hoặc quarantine` | Phân bố có thể lệch do retry |
| Category bắt buộc mà `NULL` | `INVALID/MISSING` | Không được giấu trong entropy |
| Hai kỳ dùng mapping version không tương thích | `NOT_COMPARABLE` | NEW/DISAPPEARED có thể giả |
| Snapshot chưa chốt hoặc quá cửa sổ allowed lateness | `NOT_FINAL` | Không kết luận vắng mặt của loại đến muộn |

### 14.2. Soft statistical signals

- `new-row-share` vượt ngưỡng theo nguồn.
- Một loại từng có hỗ trợ lớn biến mất trong **nhiều kỳ**.
- `|Δentropy|` hoặc `|Δeffective_categories|` lớn bất thường so với lịch sử.
- `TVD` cao, `Jaccard` thấp.
- HHI tăng rõ, cho thấy dữ liệu tập trung vào một vài nhóm.
- Tỷ lệ NULL, nhóm `OTHER` hoặc số nhãn hiếm tăng.
- Biến động của chính **top categories**, kể cả khi không có loại nào mới/mất.

Các ngưỡng cần được **hiệu chỉnh trên baseline và validation**, tách theo tenant/source/mùa vụ. Với mã danh mục đóng, không đợi TVD vượt ngưỡng mới chặn. Với nhãn sản phẩm mở, số loại mới tăng có thể là sự kiện bình thường.

### 14.3. Các trạng thái gợi ý

| Trạng thái | Ý nghĩa |
|---|---|
| `PASS` | Bằng chứng đủ, không vượt soft threshold và hard rules đạt |
| `WARN_DISTRIBUTION_SHIFT` | Có dịch chuyển đủ lớn để điều tra, chưa khẳng định lỗi |
| `REVIEW_NEW_VALUES` | Có loại mới cần xác minh ý nghĩa/danh mục |
| `REVIEW_DISAPPEARANCE` | Loại có ý nghĩa/hỗ trợ đáng kể không còn xuất hiện |
| `NOT_FINAL` | Một kỳ chưa chốt, chưa thể so chính thức |
| `NOT_COMPARABLE` | Scope hoặc mapping khác nhau |
| `NO_CATEGORIZED_DATA` | Một kỳ không có category hợp lệ để tính phân bố |
| `BLOCK_INVALID_VALUE` | Vi phạm danh mục/validity cứng |
| `BLOCK_RECONCILIATION` | Thiếu, thừa hoặc nhân bản event; không được dùng phân bố làm gate |

**Không ép mọi giá trị mới thành lỗi.** Dữ liệu có thể phát sinh một loại mới hợp lệ và được phê duyệt; khi đó trạng thái phù hợp là `EXPECTED_CHANGE` hoặc `REVIEW_COMPLETED_BUSINESS_CHANGE`, cùng bằng chứng và ngày hiệu lực.

## 15. Theo dõi theo thời gian và quản lý thay đổi

### 15.1. Baseline drift khác biến động nhất thời

Một tuần có giá trị mới nhưng tuần sau biến mất có thể là **lỗi nạp tạm thời**, mã thử nghiệm hoặc hành vi bình thường của mẫu hiếm. Một giá trị tăng dần trong tám tuần có thể phản ánh **xu hướng có thật**.

Một dashboard theo thời gian nên lưu:

- `baseline_version`, `current_snapshot_id`, `as_of`.
- `new_distinct_values`, `new_row_share_pct`, `disappeared_distinct_values`, `disappeared_prior_share_pct`.
- `distinct_count`, `entropy`, `effective_categories`, `HHI`, `TVD`, `Jaccard`.
- `null_rate`, `OTHER_share`, `top_k_share`, `singleton_category_count`.
- `raw_rows`, `nonnull_rows`, `manifest_coverage`, `late_event_rows`.
- `source_contract_version`, `normalizer_version`, `mapping_version`.
- `alert_count`, `confirmed_dq_error_count`, `confirmed_business_change_count`, `false_alert_count`.
- `review_age_p95`, người xử lý, tài liệu phê duyệt, lịch sử backfill/replay.

Nếu báo cáo cho người dùng doanh nghiệp, nên hiển thị **các giá trị cụ thể đã mới/biến mất** và mức đóng góp, thay vì chỉ một điểm drift tổng hợp.

### 15.2. Tại sao không làm mới baseline tùy tiện?

Nếu pipeline đổi mapping rồi dùng chính dữ liệu mới để cập nhật baseline ngay, sự thay đổi từ `PICKUP` sang `LOCKER` có thể biến mất khỏi cảnh báo. Cần:

1. Đóng băng baseline trước deploy.
2. Chạy **shadow comparison** giữa mapping/rule cũ và mới trên cùng dữ liệu.
3. Lưu số dòng bị đổi nhãn, các giá trị xuất hiện/mất đi do **mapping**.
4. Chủ dữ liệu phê duyệt taxonomy version mới.
5. Tạo baseline mới có version, theo dõi thời điểm chuyển tiếp.
6. Vẫn giữ metric/cảnh báo của baseline cũ để điều tra lịch sử.

Không tự hồi tố thay tên mã cũ mà không giữ evidence, nhất là khi consumer cần tái lập báo cáo đã công bố.

### 15.3. Cohort drift và dữ liệu nhạy cảm

Nếu thành phần nguồn thay đổi (ví dụ 80% dòng từ web → 80% dòng từ app), phân bố category tổng có thể đổi ngay cả khi phân bố **bên trong từng kênh** không đổi. Đó là **mix shift**, khác với thay đổi hành vi thật trong mỗi kênh.

Khi cần, tính metric theo **nguồn/kênh/khu vực/loại sản phẩm**, rồi giải thích đóng góp của thay đổi trọng số các nhóm. Không tự đưa thuộc tính nhạy cảm vào nhóm phân tích nếu không có căn cứ, quyền xử lý và kiểm soát riêng tư. Dashboard chỉ nên dùng nhóm đủ lớn và tổng hợp phù hợp.

## 16. Runbook điều tra giá trị mới hoặc biến mất

1. **Xác nhận phép so:** hai kỳ nào, `as_of`, nguồn/tenant nào, mức hạt nào và phiên bản mapping gì?
2. **Kiểm tra readiness:** manifest, watermark, số event kỳ vọng, độ đầy đủ, duplicate key và tình trạng partition chưa chốt.
3. **So raw với canonical:** mã nguồn có thay đổi thật hay mapping/version đã đổi?
4. **Phân loại giá trị mới:** thuộc danh mục mở/đóng? Có được phép từ ngày hiệu lực nào? Có mã thay thế/alias hợp lệ không?
5. **Điều tra giá trị biến mất:** có bị ngừng kinh doanh, hiếm ngẫu nhiên, thiếu source, sai filter hoặc mapping lại không? Trước đó có bao nhiêu dòng?
6. **Đo mức tác động:** new share, vanished prior share, top-k shift, TVD, entropy, NULL rate, affected consumers.
7. **Kiểm tra thời gian/mùa vụ:** cửa sổ có cùng weekday/campaign/season, có run mode `BACKFILL` hoặc `REPLAY` làm lệch phân bố không?
8. **Đối chiếu chứng cứ nguồn:** báo cáo hệ thống phát sinh sự kiện, release notes, danh mục hiệu lực, dữ liệu đã xác minh.
9. **Ra quyết định:** `CONFIRMED_DATA_ISSUE`, `EXPECTED_BUSINESS_CHANGE`, `SAMPLING_VARIATION` hoặc `UNRESOLVED`.
10. **Khắc phục và kiểm toán:** sửa mapping/source, replay idempotent, tái đối soát tập khóa và cập nhật báo cáo có version; không xóa audit cũ.

**Không tự thay nhãn mới bằng nhãn phổ biến nhất hoặc xóa các dòng có mã ít gặp** chỉ để entropy về lại bình thường. Nếu giá trị mới là hợp lệ, phải cập nhật danh mục với quyết định của chủ dữ liệu; nếu là lỗi, sửa bằng chứng nguồn và quy tắc mapping đúng.

## 17. Những lỗi phổ biến khi triển khai

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ theo dõi distinct count | Bỏ sót A/B/C → A/B/D, hoặc tỷ trọng đổi | Theo dõi support sets, tỷ trọng và TVD/entropy |
| Đồng nhất NEW với INVALID | Chặn nhầm launch mã mới hợp lệ | Dùng allowlist có hiệu lực và quy trình phê duyệt |
| Đồng nhất DISAPPEARED với DELETE | Báo lỗi giả khi mã hiếm không xuất hiện | Xét support, sample size và kỳ liên tiếp |
| So hai kỳ khác scope/ngành/tenant | Drift do khác quần thể | Cố định cohort và source contract |
| Mapping baseline khác current | New/missing giả vì đổi tên mã | Cùng canonical mapping version, audit migration |
| Đổi NULL thành `UNKNOWN` tùy tiện | Che completeness, thay đổi entropy giả | Metric NULL riêng, UNKNOWN chỉ khi có nghĩa nghiệp vụ |
| Lấy mẫu số 100 ở baseline, 1 triệu ở current rồi so số loại | Distinct tăng vì mẫu lớn | Báo sample size, dùng metric tỷ trọng/ước lượng có chính sách |
| Tính entropy trước khi kiểm tra dữ liệu đủ | Phân bố có vẻ bình thường dù thiếu partition | Manifest + key reconciliation + finalization gate |
| Đưa dữ liệu hiện tại vào baseline | Leak, drift tự bị hấp thụ | Snapshot baseline lịch sử bất biến |
| Tính `LN(0)`/PSI không smoothing | Số vô cực hoặc lỗi số học | Chỉ tính trên p>0, smoothing có version nếu cần |
| Một ngưỡng drift cho mọi loại dữ liệu | Ngập alert hoặc bỏ sót rủi ro | Ngưỡng theo nguồn/loại/cadence và validation |
| Chỉ nhìn per-category drift | Bỏ sót sự cố đồng loạt hoặc volume giảm | Theo dõi group totals, null rate, coverage, source-to-target |

## 18. Bài thực hành có đáp án

### 18.1. Bài tập A — Giá trị mới, biến mất và độ đa dạng

Một trường `delivery_method` có hai kỳ đã chốt:

| Mã | Baseline | Current |
|---|---:|---:|
| A | 60 | 40 |
| B | 30 | 40 |
| C | 10 | 0 |
| D | 0 | 20 |
| **Tổng** | **100** | **100** |

**Yêu cầu:**

1. Tìm tập mã xuất hiện mới, biến mất và còn chung.
2. Tính distinct count của mỗi kỳ; chỉ nhìn distinct có nhận biết thay đổi không?
3. Tính new-row-share, disappeared-prior-share, Jaccard.
4. Tính TVD.
5. Tính Shannon entropy, effective categories, HHI và Simpson diversity của mỗi kỳ.
6. Có thể kết luận C bị nguồn xóa và D là giá trị sai không?

**Đáp án A:**

1. `NEW={D}`, `DISAPPEARED={C}`, `PERSISTING={A,B}`.
2. Distinct count **3 → 3**; chỉ số này **không** phát hiện sự thay mã.
3. New share `20/100=20%`, disappeared prior share `10/100=10%`, Jaccard `2/4=0,5`.
4. TVD `=1/2×(0,2+0,1+0,1+0,2)=0,30`.
5. `H_B≈0,897946`, `H_C≈1,054920`; `exp(H_B)≈2,455`, `exp(H_C)≈2,872`; HHI **0,46 → 0,36**, Simpson **0,54 → 0,64**.
6. **Không.** C có thể tạm không phát sinh hoặc được ngừng hợp lệ; D có thể là mã mới hợp lệ hoặc lỗi mapping. Cần kiểm tra danh mục nguồn, release notes, manifest và phiên bản chuẩn hóa.

### 18.2. Bài tập B — Một loại hiếm không xuất hiện

Loại `RARE` có tỷ lệ nền giả định **1%**, nguồn phát sinh các bản ghi độc lập trong cùng điều kiện. Kỳ này chỉ có **50** bản ghi, không thấy `RARE`.

**Câu hỏi:**

1. Xác suất không thấy loại này nếu phân bố thật không đổi là bao nhiêu?
2. Có nên lập tức xóa loại `RARE` khỏi danh mục?
3. Nếu tăng số bản ghi lên **500** vẫn không thấy, nhận định thay đổi thế nào?
4. Điều gì làm phép tính xác suất không áp dụng trực tiếp trong thực tế?

**Đáp án B:**

1. `(1−0,01)^50≈0,605`, tức khoảng **60,5%**.
2. **Không.** Vắng mặt một kỳ với mẫu nhỏ là điều có thể xảy ra.
3. `(0,99)^500≈0,00657`, khoảng **0,66%** dưới giả định; tín hiệu đáng xem xét hơn, nhưng chưa tự chứng minh mã bị xóa.
4. Dữ liệu không độc lập, mùa vụ, thay đổi quần thể, `p` chỉ ước lượng từ baseline, lỗi nạp và độ trễ có thể làm suy luận khác đi.

### 18.3. Bài tập C — NULL tăng nhưng tỷ trọng non-null trông ổn

Baseline có **1.000 dòng**, trong đó **10 NULL** ở cột category. Current có **1.000 dòng**, nhưng **200 NULL**. Trong phần non-null, tỷ trọng A/B/C gần như không đổi.

**Yêu cầu:**

1. Tính null rate của hai kỳ.
2. Chỉ nhìn Jaccard hoặc TVD trên non-null có thể bỏ sót vấn đề gì?
3. Đề xuất cổng kiểm tra trước khi công bố phân bố current.
4. Có nên đổi 200 NULL thành `OTHER` để đồ thị trông đủ 100%?

**Đáp án C:**

1. Baseline `10/1000=1%`, current `200/1000=20%`: tăng **19 điểm phần trăm**.
2. Bỏ sót **completeness giảm mạnh**; 800 bản ghi còn category có thể không đại diện toàn bộ nguồn.
3. Đối soát schema, mapping version, manifest, sự kiện nguồn, chất lượng raw và lỗi parser; phát cảnh báo/chặn theo ngưỡng completeness đã duyệt trước khi dùng score phân bố.
4. **Không.** Chỉ dùng `OTHER` khi hợp đồng có nghĩa nghiệp vụ rõ và giữ evidence. Việc thay NULL tùy tiện che lỗi nguồn.

### 18.4. Bài tập D — Mapping đổi tên mã

Nguồn có ba mã `STANDARD, EXPRESS, PICK_UP`. Sau một lần deploy, giá trị `PICK_UP` trở thành `PICKUP` trong raw, và tên nghiệp vụ không đổi.

**Câu hỏi:**

1. Nếu so chuỗi raw trực tiếp, thuật toán báo gì?
2. Để tránh false novelty cần làm gì?
3. Vì sao không chỉ update mọi bản ghi lịch sử thành `PICKUP` rồi bỏ raw?
4. Nếu `PICKUP` thực sự là loại giao mới chứ không phải alias, cần xử lý khác như thế nào?

**Đáp án D:**

1. Báo `NEW={PICKUP}`, `DISAPPEARED={PICK_UP}`.
2. Xác minh định nghĩa từ chủ nguồn và chuẩn hóa cả hai kỳ sang **cùng mapping version**; giữ mapping lineage, hiệu lực và version.
3. Làm vậy mất khả năng tái lập dữ liệu/điều tra thay đổi nguồn, và có thể sửa nhầm các bản ghi có ý nghĩa khác.
4. Giữ hai category khác nhau và đánh dấu giá trị mới có **chứng cứ launch/allowlist**. Drift có thể là một thay đổi kinh doanh hợp lệ chứ không phải lỗi dữ liệu.

### 18.5. Bài tập E — Chọn gate cho dữ liệu chưa hoàn chỉnh

Nguồn `WEB` có 10.000 event theo manifest. Bảng accepted nhận 9.700 event, trong đó 700 event không có category. Một dashboard đo được `distinct_count=15` và `entropy=2,1` trên 9.000 dòng non-null.

**Yêu cầu:**

1. Tính tỷ lệ bao phủ event nguồn và null rate trên accepted.
2. Có thể dùng entropy=2,1 để kết luận dataset đạt chất lượng không?
3. Nên báo những trạng thái nào?
4. Nếu ngày sau nhận đủ 300 event và sửa 700 category NULL, báo cáo cũ nên xử lý thế nào?

**Đáp án E:**

1. Coverage `9700/10000=97%`; null rate trong accepted `700/9700≈7,22%`. Phần có category là 9.000 dòng, bằng **90%** số event kỳ vọng của nguồn.
2. **Không.** Entropy chỉ mô tả 9.000 dòng có category; chưa chứng minh 300 event thiếu và 700 category NULL không làm lệch phân bố.
3. `ROW_COUNT_MISMATCH/BLOCK_RECONCILIATION` và cảnh báo `MISSING_CATEGORY`; kết quả entropy nên gắn `NOT_COMPARABLE/PROVISIONAL` nếu policy không chấp nhận.
4. Chạy lại trên snapshot/run có version mới, đối soát key và mapping, tính lại các metric, giữ audit của thời điểm cũ và thời điểm phục hồi. Không sửa đè bằng chứng cho thấy dữ liệu đã từng thiếu.

## 19. Ghi nhớ

**Phát hiện giá trị mới, giá trị biến mất và thay đổi độ đa dạng** cần ít nhất ba lớp đo: **tập giá trị xuất hiện**, **tần suất của từng giá trị** và **mức cân bằng/tập trung của phân bố**. `COUNT(DISTINCT)` không đủ; hãy dùng **new/disappeared shares, Jaccard, TVD, Shannon entropy, effective categories và HHI** với mẫu số, cửa sổ và quy tắc chuẩn hóa rõ ràng. Trước khi phát cảnh báo, phải kiểm tra **snapshot đã chốt, đủ event nguồn, null rate, độ dài kỳ, danh mục mã và mapping version**. Một giá trị mới có thể hợp lệ, một giá trị biến mất có thể do mẫu hiếm, và drift lớn có thể là thay đổi kinh doanh thực. Hãy giữ **raw, baseline, rule/version, tỷ lệ và bằng chứng đối soát** để phân biệt lỗi dữ liệu với thay đổi thật, quản lý chất lượng mà không âm thầm sửa hoặc làm mất thông tin.
