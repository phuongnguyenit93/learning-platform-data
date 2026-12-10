# Phát hiện bất thường theo nhóm đối tượng tương đồng

Một cửa hàng có **tỷ lệ hoàn tiền 5%**. Có phải đây là dữ liệu bất thường? Nếu so với mọi cửa hàng trên nền tảng, câu trả lời có thể là “có”; nhưng nếu cửa hàng bán mặt hàng có tỷ lệ hoàn trả tự nhiên cao, mức 5% lại rất bình thường. Ngược lại, 5% có thể đáng lo khi những cửa hàng **cùng ngành hàng, khu vực, quy mô và thời điểm** thường chỉ có tỷ lệ quanh 2%.

Bài toán này được gọi là **phát hiện bất thường theo nhóm đối tượng tương đồng** (*peer-group anomaly detection* hoặc *contextual anomaly detection*). Thay vì so một đối tượng với toàn bộ dữ liệu, ta so nó với **những đối tượng đủ tương đồng về các yếu tố ảnh hưởng đến chỉ số**. Tuy nhiên, nhóm quá nhỏ, nhóm được chọn sau khi nhìn kết quả, dữ liệu chưa chốt hoặc một biến phân nhóm không có trước thời điểm đánh giá đều có thể tạo kết luận sai.

Bài thuộc chương **Dữ liệu bất thường** của mô-đun **DATA_QUALITY**. Mục tiêu của mô-đun là đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, thay vì chỉ kiểm tra định dạng. Người học thực hành data profiling, thiết lập quy tắc/chỉ số, phát hiện bất thường, cách ly bản ghi lỗi và giám sát pipeline bằng SQL/Java. Bài học này tập trung vào cách **định nghĩa peer group, xây baseline, tính điểm bất thường, phân loại mức độ tin cậy và kiểm tra tác động trước khi xử lý**.

> **Nguyên tắc:** Một điểm nằm xa các đối tượng tương đồng là **tín hiệu cần điều tra**, không tự chứng minh nguồn dữ liệu sai, đối tượng có gian lận hay phải bị xóa. Kết luận phụ thuộc định nghĩa nhóm, chất lượng dữ liệu, kích thước mẫu, thời gian và mục đích sử dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bất thường toàn cục**, **bất thường theo ngữ cảnh/nhóm ngang hàng** và **bất thường theo thời gian**.
2. Chọn **mức hạt, chỉ số, cửa sổ thời gian và thuộc tính phân nhóm** dựa trên nguyên nhân nghiệp vụ.
3. Tránh các lỗi **nhóm quá nhỏ, leakage từ kết quả, nhóm không đồng nhất, trộn ngày thường với ngày lễ**.
4. Tính trung vị, MAD, robust z-score và giải thích tại sao kết quả có thể không xác định.
5. Thiết kế baseline **chỉ từ dữ liệu lịch sử đủ điều kiện**, có số đối tượng độc lập tối thiểu và metadata tái lập.
6. Viết SQL PostgreSQL để profiling, xây peer baseline lịch sử và tạo danh sách bản ghi cần xét duyệt.
7. Dùng Java 17+ để tính điểm robust, xử lý mẫu số thấp, baseline thiếu và MAD bằng 0.
8. Kết hợp phát hiện theo nhóm với **hard data-quality rules**, manifest, đối soát và xử lý sự cố.
9. Đo **alert rate, precision sau xét duyệt, coverage và drift** theo nhóm thay vì coi mọi outlier là lỗi.
10. Giải bài tập với ví dụ cửa hàng và kết quả tính toán có giải thích.

## 2. Ba kiểu bất thường không được đánh đồng

| Kiểu | Câu hỏi | Ví dụ |
|---|---|---|
| **Toàn cục (global)** | Giá trị này có khác biệt so với toàn bộ tập không? | Doanh thu ngày 10 tỷ cao hơn phần lớn cửa hàng. |
| **Theo nhóm tương đồng (contextual/peer)** | Giá trị này có khác biệt so với những đối tượng **đáng so sánh** không? | Tỷ lệ hoàn tiền 5% cao bất thường so với cửa hàng cùng ngành, khu vực và quy mô. |
| **Theo chuỗi thời gian (temporal)** | Đối tượng có thay đổi bất thường so với **lịch sử của chính nó** không? | Cửa hàng thường hoàn tiền 1%, hôm nay tăng lên 4%. |

Ba góc nhìn bổ sung nhau. Một cửa hàng có 5% hoàn tiền có thể không bất thường trong ngành hàng A nhưng **bất thường so với quá khứ của chính nó**. Một cửa hàng có doanh thu 10 tỷ có thể là bình thường trong nhóm quy mô lớn nhưng nổi bật trong nhóm quy mô nhỏ.

Ví dụ phản chứng:

- Cửa hàng thời trang và cửa hàng tiện lợi có mức hoàn trả cơ bản khác nhau. Trộn cả hai có thể khiến **nhóm thời trang bị gắn cờ quá mức**.
- Cửa hàng tại thành phố lớn và cửa hàng mới mở ở huyện nhỏ có lượng giao dịch khác nhau; so **doanh thu tuyệt đối** có thể không công bằng.
- Một dịp khuyến mãi toàn hệ thống khiến phần lớn cửa hàng cùng tăng doanh thu: **bất thường theo thời gian** nhưng có thể **không bất thường theo peer** nếu mọi peer cùng tăng.
- Một lỗi pipeline làm mọi cửa hàng của một nguồn bị thiếu giao dịch: so nội bộ những cửa hàng cùng bị lỗi có thể **không thấy outlier**. Cần thêm đối soát nguồn–đích và giám sát mức nhóm.

**Peer-group detection không thay thế hard rules.** Nếu `orders_refunded > orders_completed`, số liệu đã vi phạm tính hợp lệ dù mọi đối tượng trong nhóm đều có lỗi giống nhau. Nếu đơn hàng bị nạp hai lần, đó là lỗi uniqueness và reconciliation, không nên “hợp thức hóa” vì giá trị còn trong khoảng peer.

## 3. Bắt đầu từ mức hạt và đại lượng cần so sánh

Giả sử mỗi dòng là **một cửa hàng trong một ngày nghiệp vụ**:

```text
grain = (business_date, tenant_id, merchant_id)

orders_completed = số đơn đã hoàn tất trong ngày
orders_refunded  = số đơn trong tập completed được ghi nhận hoàn
refund_rate_pct  = 100 × orders_refunded / orders_completed
```

Chỉ số `refund_rate_pct` chỉ có nghĩa khi hợp đồng làm rõ:

- **Tập mẫu số:** các đơn hoàn tất của ngày D, không phải toàn bộ đơn đặt.
- **Tập tử số:** số đơn thuộc tập mẫu số được hoàn, theo chính sách cut-off; không trộn hoàn tiền của đơn cũ vào tử số hôm nay nếu không có quy tắc tương ứng.
- **Thời điểm chốt:** tỷ lệ của ngày D chỉ ổn định khi nguồn xác nhận đã nhận đủ đơn/hoàn tiền của kỳ, hoặc có watermark/cửa sổ allowed lateness.
- **Định danh:** cùng một đơn không được đếm hai lần do retry.
- **Đơn vị:** giá trị 5 nghĩa là **5%**, không phải 0,05 hay 5 điểm của một thang khác.

Nếu hai nguồn dùng tử số/mẫu số khác nhau, một bảng peer trông có cùng tên cột cũng **không đủ điều kiện so sánh**.

### 3.1. So tỷ lệ thay vì số lượng tuyệt đối khi cần

Cửa hàng X có 10 đơn hoàn trong 1.000 đơn hoàn tất (**1%**). Cửa hàng Y có 5 đơn hoàn trong 50 đơn (**10%**). X có nhiều ca hoàn tiền hơn về **số tuyệt đối**, nhưng Y có tỷ lệ cao hơn.

Với mục đích phát hiện khác nhau:

| Mục đích | Metric thích hợp | Điều kiện bổ sung |
|---|---|---|
| Phát hiện tỷ lệ hoàn bất thường | `refund_rate_pct` | Mẫu số đủ lớn, định nghĩa tử/mẫu nhất quán |
| Xác định số lượng giao dịch bị ảnh hưởng | `orders_refunded` | Xét quy mô đơn hàng và mức độ ảnh hưởng |
| Kiểm soát doanh thu | `gross_sales_vnd` hoặc doanh thu chuẩn | Đơn vị tiền, tỷ giá, quy tắc hạch toán |
| Phát hiện doanh thu tăng/giảm đột ngột | % thay đổi theo lịch sử hoặc model mùa vụ | Cần lịch sử đối tượng và yếu tố khuyến mãi |
| Đo dữ liệu mất do pipeline | Chênh lệch source–target keys/counts | Không suy ra từ peer outlier đơn thuần |

**Không chỉ tối ưu một điểm số.** Một tỷ lệ bất thường trên 2 đơn và một tỷ lệ như vậy trên 20.000 đơn mang độ bất định và tác động kinh doanh rất khác.

### 3.2. Dữ liệu thiếu không phải giá trị 0

- `orders_completed = NULL` → **chưa biết mẫu số**, không tự quy thành 0.
- `orders_completed = 0` → tỷ lệ `0/0` **không xác định**, không phải 0%.
- `orders_refunded = NULL` → có thể dữ liệu chưa nạp, không tự coi là không hoàn tiền.
- `orders_refunded > orders_completed` → **không hợp lệ** trong hợp đồng ví dụ.
- `is_final = FALSE` → có thể là ngày đang nạp dở, chưa được đưa vào baseline chính thức.

Dòng không hợp lệ phải đi qua cổng **completeness/validity** trước khi điểm bất thường có ý nghĩa.

## 4. Định nghĩa “tương đồng” bằng các thuộc tính có căn cứ

Trong ví dụ, có thể chọn:

```text
peer_group =
    (tenant_id, category_code, region_code,
     size_band, day_of_week)
```

Trong đó:

- `category_code`: ngành hàng có hành vi đổi/trả tương tự.
- `region_code`: khu vực có tập quán vận chuyển, dịch vụ hoặc mùa vụ tương tự.
- `size_band`: dải quy mô **đã được xác định từ lịch sử trước kỳ đánh giá**.
- `day_of_week`: ngày thứ Hai–Chủ nhật, vì mức giao dịch có thể theo chu kỳ tuần.
- `tenant_id`: phạm vi được phép so và chia sẻ dữ liệu; mặc định không dùng dữ liệu tenant khác làm peer khi chưa được phê duyệt.

Các thuộc tính phải **được xác định trước khi nhìn metric mục tiêu**, có thời điểm hiệu lực và không chứa dữ liệu bị rò rỉ từ tương lai.

### 4.1. Tiêu chí chọn thuộc tính phân nhóm

Một thuộc tính phù hợp khi:

1. Có quan hệ nghiệp vụ đáng tin tới phân bố metric cần đo.
2. Có sẵn tại thời điểm đánh giá và ổn định trong kỳ; không tính lại từ kết quả hiện tại.
3. Được định nghĩa nhất quán và có thể so sánh giữa nguồn.
4. Không làm nhóm nhỏ tới mức không ước lượng được baseline.
5. Không vi phạm phân quyền, mục đích sử dụng hoặc làm lộ dữ liệu nhạy cảm.
6. Có thể giải thích được lý do một đối tượng thuộc nhóm và **lịch sử chuyển nhóm**.

**Ví dụ leakage:** phân nhóm `size_band` từ **doanh thu của chính ngày đang kiểm tra**, rồi phát hiện bất thường trên doanh thu ngày đó. Khi doanh thu tăng đột ngột, cửa hàng tự chuyển sang nhóm “lớn” và biến mất khỏi nhóm tham chiếu cũ. Hãy xác định size band từ doanh thu hoặc quy mô **giai đoạn trước**, lưu hiệu lực để audit.

### 4.2. Các vấn đề của việc phân nhóm quá chi tiết

Phân nhóm theo `category × region × size_band × weekday × channel × device × campaign` có thể sinh hàng nghìn nhóm chỉ có 1–3 quan sát. Khi đó:

- Trung vị và độ lệch không ổn định.
- Một điểm khác thường có thể quyết định chính trung vị của nhóm.
- MAD có thể bằng 0 khi dữ liệu bị làm tròn hoặc chỉ có vài giá trị.
- Số lượng cảnh báo thay đổi mạnh vì một đối tượng chuyển nhóm.
- Bản thân quy tắc phân nhóm có thể tạo khác biệt giả.

Giải pháp không phải âm thầm bỏ các thuộc tính. Cần một **hệ phân cấp nhóm** và cơ chế giảm mức đặc thù có kiểm soát.

| Mức nhóm | Điều kiện | Hành động minh họa |
|---|---|---|
| L1: ngành × vùng × quy mô × thứ | Đủ ≥20 cửa hàng và lịch sử ổn định | Dùng baseline của nhóm chi tiết |
| L2: ngành × vùng × quy mô | L1 thiếu mẫu, đã kiểm tra khác biệt theo thứ không quá lớn | Dùng baseline L2 có ghi `fallback_level=L2` |
| L3: ngành × quy mô | L2 thiếu mẫu, đã chứng minh phù hợp mục đích so sánh | Dùng baseline L3 hoặc cảnh báo độ tin cậy thấp |
| Không có nhóm đủ điều kiện | Không chứng minh được tính tương đồng | `INSUFFICIENT_PEERS`, không tự tính là “bình thường” |

**Không tự mở rộng qua tenant**, trộn ngày khuyến mãi/ngày thường hoặc bỏ yếu tố ảnh hưởng mạnh chỉ để đủ `N`. Nếu dùng phân cấp, phải đo thay đổi phân bố và quản lý `group_definition_version`; bản SQL thực hành bên dưới **không tự fallback**, cố ý giữ trạng thái thiếu baseline.

## 5. Ví dụ trực quan: cùng 5%, hai kết luận khác nhau

Giả sử cửa hàng M có **5 đơn hoàn trong 100 đơn hoàn tất**, tỷ lệ = **5%**.

| Peer cohort | Trung vị tỷ lệ hoàn | MAD | Mức 5% so với nhóm |
|---|---:|---:|---|
| Cửa hàng cùng ngành A, vùng X, quy mô vừa, cùng thứ | 2,0 điểm % | 0,4 điểm % | Cao xa so với trung tâm |
| Cửa hàng ngành B, vùng X, quy mô vừa, cùng thứ | 6,0 điểm % | 1,0 điểm % | Gần mức bình thường của nhóm |

Nếu sử dụng robust z-score ở mục sau:

```text
Ngành A: robust_z = 0.67448975 × (5.0 - 2.0) / 0.4
                 ≈ +5.06 → cần xem xét

Ngành B: robust_z = 0.67448975 × (5.0 - 6.0) / 1.0
                 ≈ -0.67 → không vượt ngưỡng minh họa
```

**Cùng một giá trị số, kết luận theo peer khác nhau** vì phân bố cơ sở khác nhau. Tuy nhiên, ví dụ **không có nghĩa** cửa hàng M được quyền chọn ngành B để né cảnh báo; phân nhóm phải dựa trên ngành thực tế và hợp đồng đã chốt.

### 5.1. Hiệu ứng trộn nhóm (Simpson's paradox và mix shift)

Giả sử tỷ lệ hoàn của từng ngành không đổi, nhưng tỷ trọng đơn hàng của ngành có tỷ lệ hoàn cao tăng mạnh. **Tỷ lệ hoàn toàn nền tảng có thể tăng** dù không ngành nào xuống cấp. Nếu chỉ so số tổng, dễ báo sai nguyên nhân.

Ngược lại, một nguồn dữ liệu của toàn ngành bị thiếu 20% đơn hoàn tất ở mẫu số sẽ làm **tỷ lệ hoàn tăng đồng loạt trong ngành**; so với peer cùng bị ảnh hưởng có thể không thấy outlier. Do đó cần vừa kiểm tra **theo nhóm**, vừa có **đối soát bao phủ nguồn** và giám sát phân bố metric **của cả nhóm qua thời gian**.

## 6. Xây baseline không dùng dữ liệu tương lai hoặc target chưa chốt

### 6.1. Chọn cửa sổ quan sát

Hợp đồng minh họa cho đánh giá ngày D:

- Chỉ sử dụng **8 tuần trước ngày D**: `[D-56 ngày, D)`.
- Chỉ dùng **cùng thứ trong tuần** như ngày D.
- Chỉ lấy merchant-day có `is_final = TRUE`, metadata nhóm đúng hiệu lực, count hợp lệ và tối thiểu **30 đơn hoàn tất**.
- Mỗi cửa hàng phải có ít nhất **4 ngày lịch sử hợp lệ** trong 8 kỳ cùng thứ.
- Tính **trung vị tỷ lệ hoàn lịch sử của mỗi cửa hàng**.
- Từ những trung vị theo cửa hàng, xây **trung vị và MAD giữa các peer merchants** của từng nhóm.
- Yêu cầu tối thiểu **20 cửa hàng peer** để phát hành điểm robust theo chính sách minh họa.
- Đánh giá ngày D tại một `as_of` xác định, không đưa **ngày D** vào baseline.

Lý do lấy **mỗi merchant một giá trị lịch sử**: một cửa hàng có 8 ngày dữ liệu không được có trọng số gấp đôi cửa hàng chỉ có 4 ngày hợp lệ trong baseline giữa các cửa hàng. Cách này là một thiết kế minh họa; nếu mục tiêu là **sự phân bố của mọi merchant-day**, có thể dùng trực tiếp quan sát theo ngày nhưng cần mô tả rõ sự phụ thuộc lặp lại trong cùng một merchant.

### 6.2. Bảo vệ tính độc lập về thời gian

Nếu so ngày D với lịch sử **đã được sửa đè sau `as_of`**, việc tái lập một cảnh báo cũ có thể cho kết quả khác. Hệ thống production cần **bảng bất biến theo phiên bản, snapshot ID, CDC history hoặc time travel** để dựng lại đúng baseline đã quan sát tại thời điểm chạy.

Lọc `refreshed_at <= as_of` **không tự làm dữ liệu bất biến**: nếu giá trị cũ bị thay trực tiếp, bản ghi hiện tại không chứa lịch sử giá trị trước đó. Phải giữ `baseline_snapshot_id` và đầu vào có thể tái lập.

### 6.3. Ngày lễ, chương trình khuyến mãi và mùa vụ

Cùng thứ là một bước kiểm soát chu kỳ đơn giản nhưng không đủ khi có:

- Ngày lễ, ngày trả lương, cuối năm.
- Chiến dịch bán hàng, flash sale, mùa du lịch.
- Thay đổi chính sách hoàn tiền, chính sách vận chuyển.
- Đứt nguồn hoặc nghỉ hoạt động của một nhóm merchant.
- Sự kiện bất thường mang tính hệ thống.

Có thể xây nhóm riêng theo `holiday_type` hoặc thêm covariate trong mô hình, nhưng phải **định nghĩa trước và có dữ liệu so sánh đủ**. Một chiến dịch chưa từng xảy ra không thể mặc định nằm trong baseline 8 tuần giống ngày thường.

## 7. Thống kê robust: trung vị, MAD và robust z-score

Với `n` giá trị baseline của các đối tượng ngang hàng:

\[
x_1, x_2, \ldots, x_n
\]

Trung vị:

\[
m=\operatorname{median}(x_1,\ldots,x_n)
\]

**Median Absolute Deviation (MAD)**:

\[
MAD=\operatorname{median}(|x_1-m|,\ldots,|x_n-m|)
\]

Điểm chuẩn hóa robust được dùng phổ biến:

\[
z_{\text{robust}}=\frac{0.67448975\,(x-m)}{MAD}
\]

Hằng số xấp xỉ **0,67449** giúp thang điểm tương đương z-score thông thường nếu phân bố nền gần chuẩn. Không được suy rằng mọi biến tỷ lệ hoàn **phân bố chuẩn**, hoặc ngưỡng `3,5` tương đương một xác suất p-value chính xác.

Ví dụ minh họa dùng **ngưỡng `|z_robust| ≥ 3,5`** để **đưa vào xét duyệt**, không dùng để tự kết luận dữ liệu sai/gian lận.

### 7.1. Một baseline tính được hoàn chỉnh

Có **21 cửa hàng peer**, mỗi cửa hàng đóng góp trung vị tỷ lệ hoàn từ lịch sử:

```text
0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1 (%)
```

Có 21 giá trị đã sắp thứ tự, giá trị thứ 11 là **2,0%**, nên `median = 2,0 điểm phần trăm`. Lấy độ lệch tuyệt đối tới 2,0 rồi sắp tăng dần, giá trị thứ 11 là **0,4 điểm phần trăm**, nên `MAD = 0,4 điểm phần trăm`.

Với cửa hàng mục tiêu `x=5,0%`:

\[
z_{\text{robust}}
=0.67448975\times\frac{5.0-2.0}{0.4}
\approx 5.06
\]

Vì `5,06 ≥ 3,5`, kết quả là **`REVIEW_HIGH`**. Đây là một outlier theo nhóm và chính sách đã định nghĩa, **không phải bằng chứng chắc chắn của một lỗi nhập liệu**.

### 7.2. Tại sao không chỉ dùng trung bình và độ lệch chuẩn?

Một số điểm rất cao có thể kéo **mean và standard deviation** lên, khiến chính chúng che bớt tín hiệu. Trung vị/MAD chịu ảnh hưởng ít hơn của các outlier riêng lẻ, nên hữu ích trong profiling ban đầu.

Nhưng MAD cũng có giới hạn:

- **MAD = 0:** nhiều giá trị giống nhau hoặc dữ liệu rời rạc/làm tròn; công thức chia cho 0 **không xác định**.
- **Nhóm quá nhỏ:** trung vị/MAD thiếu ổn định; không tự gán độ tin cậy cao.
- **Hai phân bố con:** nhóm chứa hai loại cửa hàng chưa tương đồng; một median che sự khác biệt.
- **Hệ thống cùng bị lỗi:** nếu tất cả peer đều sai giống nhau, điểm của một cửa hàng có thể vẫn nhỏ.
- **Tỷ lệ hiếm:** nhiều peer hoàn 0 đơn nên MAD=0, nhưng một lần hoàn trên 1.000 đơn không nhất thiết nguy hiểm.

Khi MAD=0, có thể thử **IQR, quantile envelope, ngưỡng nghiệp vụ độc lập hoặc mô hình count/rate phù hợp**, **nếu đã được phê duyệt và kiểm chứng trước**. Nếu chưa có fallback đáng tin, trả **`DEGENERATE_BASELINE`** và yêu cầu review, **không chia cho epsilon tùy tiện rồi sinh điểm khổng lồ**.

### 7.3. Số đơn trong mẫu số tạo độ bất định

Ví dụ:

| Cửa hàng | Hoàn / hoàn tất | Tỷ lệ |
|---|---|---:|
| A | 1 / 2 | 50% |
| B | 5 / 100 | 5% |
| C | 50 / 1.000 | 5% |

B và C cùng tỷ lệ, nhưng C có nhiều bằng chứng hơn về tỷ lệ nền thực. A có tỷ lệ cao nhất, nhưng **mẫu số chỉ 2**. Chính sách bài học đưa A vào **`LOW_EXPOSURE`** thay vì tự chấm robust z và coi đây là lỗi. Vẫn có thể mở kiểm tra nghiệp vụ khác nếu giá trị tuyệt đối hoặc tính hợp lệ đáng lo.

Đối với count/rate, phương pháp nâng cao có thể dùng **binomial/Beta-binomial**, ước lượng khoảng tin cậy, mô hình phân cấp hoặc kiểm định khác phù hợp. Khi dùng mô hình xác suất, cần xét **overdispersion, phụ thuộc giữa giao dịch, rủi ro lấy mẫu và biến động giữa merchant**. Ngưỡng `orders_completed ≥ 30` chỉ là **ngưỡng minh họa**, không chứng minh mọi tỷ lệ có cùng độ chính xác.

## 8. PostgreSQL: mô hình dữ liệu và rào chắn đầu vào

Ví dụ dùng **PostgreSQL 15+**, dữ liệu đã được chuẩn hóa và phân loại mức hạt đúng. Chúng ta lưu **tỷ lệ hoàn dưới dạng hai bộ đếm**, tránh làm tròn tỷ lệ quá sớm.

```sql
CREATE TABLE merchant_day_quality (
    business_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    category_code TEXT NOT NULL,
    region_code TEXT NOT NULL,
    size_band TEXT NOT NULL,
    orders_completed INTEGER NOT NULL,
    orders_refunded INTEGER NOT NULL,
    gross_sales_vnd NUMERIC(20,2) NOT NULL,
    is_final BOOLEAN NOT NULL,
    refreshed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (business_date, tenant_id, merchant_id),
    CHECK (orders_completed >= 0),
    CHECK (orders_refunded >= 0
           AND orders_refunded <= orders_completed),
    CHECK (gross_sales_vnd >= 0),
    CHECK (BTRIM(tenant_id) <> ''),
    CHECK (BTRIM(merchant_id) <> ''),
    CHECK (BTRIM(category_code) <> ''),
    CHECK (BTRIM(region_code) <> ''),
    CHECK (BTRIM(size_band) <> '')
);
```

**Giả định hợp đồng:**

1. Một dòng là tổng hợp của **một merchant trong một ngày**, không phải một đơn hàng.
2. `orders_refunded` đếm **các đơn hoàn thuộc tập `orders_completed`** của cùng ngày. Nếu nguồn hoàn tiền theo ngày hạch toán cho những đơn cũ, phải thay đổi thiết kế metric; ràng buộc trên sẽ không còn hợp lý.
3. `category_code`, `region_code`, `size_band` được xác định **theo thông tin có hiệu lực trước ngày D**; thay đổi nhóm phải có lịch sử/SCD.
4. `is_final` chỉ bật khi cửa sổ dữ liệu đã chốt; cần manifest/checkpoint có bằng chứng, không chỉ dựa vào thời điểm job kết thúc.
5. Bảng này đại diện **tầng dữ liệu đã qua kiểm tra**; dữ liệu nguồn thiếu/sai định dạng phải được ghi vào raw/quarantine riêng, không mất đi vì DDL từ chối.

Ràng buộc `PRIMARY KEY` chỉ ngăn lặp merchant-day ở tầng đã chấp nhận. Nó **không bảo đảm** mọi đơn nguồn đã được đếm đủ, không có retry nhân số đơn, hoặc metadata nhóm không sai. Phải tiếp tục kiểm tra toàn vẹn và đối soát.

## 9. SQL profiling: kiểm tra cohort và mẫu số trước khi chấm điểm

### 9.1. Thống kê hiện trạng ngày mục tiêu

`$1` là ngày cần kiểm tra, `$2` là `as_of TIMESTAMPTZ` cố định của kỳ đánh giá.

```sql
WITH scoped AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        merchant_id,
        orders_completed,
        orders_refunded,
        is_final,
        refreshed_at,
        CASE
            WHEN orders_completed > 0
            THEN 100.0 * orders_refunded / orders_completed
            ELSE NULL
        END AS refund_rate_pct
    FROM merchant_day_quality
    WHERE business_date = $1::DATE
      AND refreshed_at <= $2::TIMESTAMPTZ
)
SELECT
    tenant_id,
    category_code,
    region_code,
    size_band,
    COUNT(*) AS observed_merchants,
    COUNT(*) FILTER (
        WHERE is_final IS FALSE
    ) AS unfinished_merchants,
    COUNT(*) FILTER (
        WHERE orders_completed < 30
    ) AS low_exposure_merchants,
    COUNT(*) FILTER (
        WHERE is_final
          AND orders_completed >= 30
    ) AS score_eligible_merchants,
    SUM(orders_completed) AS total_completed_orders,
    SUM(orders_refunded) AS total_refunded_orders,
    ROUND(
        100.0 * SUM(orders_refunded)
        / NULLIF(SUM(orders_completed), 0), 4
    ) AS pooled_refund_rate_pct
FROM scoped
GROUP BY tenant_id, category_code, region_code, size_band
ORDER BY tenant_id, category_code, region_code, size_band;
```

**Hai kiểu tổng hợp không giống nhau:**

- `AVG(merchant_refund_rate_pct)` cho **mỗi merchant trọng số bằng nhau**.
- `100 × SUM(orders_refunded) / SUM(orders_completed)` là **tỷ lệ gộp có trọng số theo số đơn**.

Một merchant lớn có thể quyết định tỷ lệ gộp, còn median theo merchant mô tả **merchant điển hình**. Bài này chọn **peer median trên các merchant**, vì câu hỏi là “merchant M có bất thường so với các merchant tương đồng không?”. Nếu dùng tỷ lệ gộp để đánh giá **rủi ro của toàn ngành**, đó là metric khác và cần khai báo rõ.

### 9.2. Dataset không có dòng là một trạng thái cần kiểm tra

Truy vấn trên **không tạo ra hàng** cho nhóm/ngày mà không có merchant. Cần đối chiếu với:

- Danh sách merchant **đang hoạt động và được kỳ vọng có snapshot**.
- Manifest đã chốt, số giao dịch/kỳ được nguồn xác nhận.
- Trạng thái `is_final`, pipeline lag, watermark và quarantine.
- Số merchant chuyển ngành, đổi khu vực hoặc đổi band.

Nếu một phân vùng mất hẳn do pipeline, không thể suy “0 outliers” từ việc kết quả SQL rỗng. Khi thiếu tập đầu vào kỳ vọng, trạng thái phải là **`DATA_UNAVAILABLE` hoặc `UNKNOWN`**, không phải `PASS`.

## 10. SQL PostgreSQL: baseline robust theo peer lịch sử

Truy vấn dưới đây là ví dụ khép kín cho **một ngày mục tiêu** và một mốc `as_of`. Những giá trị như **8 tuần, ≥4 kỳ lịch sử, ≥20 peer merchants, ≥30 đơn hiện hành, |z| ≥3,5** đều là **tham số chính sách minh họa**; cần quản lý version trong hệ thống thật.

### 10.1. Xây trung vị mỗi merchant, rồi trung vị của nhóm

```sql
-- $1: target business_date
-- $2: as_of cho lần đánh giá (cùng một mốc toàn pipeline)
WITH historical_rows AS (
    SELECT
        tenant_id,
        merchant_id,
        category_code,
        region_code,
        size_band,
        business_date,
        (
            100.0 * orders_refunded
            / NULLIF(orders_completed, 0)
        )::DOUBLE PRECISION AS refund_rate_pct
    FROM merchant_day_quality
    WHERE business_date >= ($1::DATE - 56)
      AND business_date < $1::DATE
      AND EXTRACT(ISODOW FROM business_date)
          = EXTRACT(ISODOW FROM $1::DATE)
      AND is_final IS TRUE
      AND refreshed_at <= $2::TIMESTAMPTZ
      AND orders_completed >= 30
),
peer_history AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        merchant_id,
        COUNT(*) AS eligible_history_days,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY refund_rate_pct
        ) AS merchant_history_median_pct
    FROM historical_rows
    GROUP BY
        tenant_id, category_code, region_code,
        size_band, merchant_id
    HAVING COUNT(*) >= 4
),
centers AS (
    SELECT
        tenant_id,
        category_code,
        region_code,
        size_band,
        COUNT(*) AS peer_merchants,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY merchant_history_median_pct
        ) AS peer_median_pct
    FROM peer_history
    GROUP BY
        tenant_id, category_code, region_code, size_band
),
scales AS (
    SELECT
        c.tenant_id, c.category_code,
        c.region_code, c.size_band,
        c.peer_merchants,
        c.peer_median_pct,
        PERCENTILE_CONT(0.5) WITHIN GROUP (
            ORDER BY ABS(
                h.merchant_history_median_pct - c.peer_median_pct
            )
        ) AS peer_mad_pct
    FROM centers AS c
    JOIN peer_history AS h
      ON h.tenant_id = c.tenant_id
     AND h.category_code = c.category_code
     AND h.region_code = c.region_code
     AND h.size_band = c.size_band
    GROUP BY
        c.tenant_id, c.category_code,
        c.region_code, c.size_band,
        c.peer_merchants, c.peer_median_pct
),
target_rows AS (
    SELECT
        business_date,
        tenant_id,
        merchant_id,
        category_code,
        region_code,
        size_band,
        orders_completed,
        orders_refunded,
        is_final,
        (
            100.0 * orders_refunded
            / NULLIF(orders_completed, 0)
        )::DOUBLE PRECISION AS current_refund_pct
    FROM merchant_day_quality
    WHERE business_date = $1::DATE
      AND refreshed_at <= $2::TIMESTAMPTZ
),
scored AS (
    SELECT
        t.*,
        s.peer_merchants,
        s.peer_median_pct,
        s.peer_mad_pct,
        CASE
            WHEN t.is_final
             AND t.orders_completed >= 30
             AND s.peer_merchants >= 20
             AND s.peer_mad_pct > 0
            THEN
                0.67448975
                * (t.current_refund_pct - s.peer_median_pct)
                / s.peer_mad_pct
            ELSE NULL
        END AS robust_z
    FROM target_rows AS t
    LEFT JOIN scales AS s
      ON s.tenant_id = t.tenant_id
     AND s.category_code = t.category_code
     AND s.region_code = t.region_code
     AND s.size_band = t.size_band
)
SELECT
    business_date, tenant_id, merchant_id,
    category_code, region_code, size_band,
    orders_completed, orders_refunded,
    ROUND(current_refund_pct::NUMERIC, 4)
        AS current_refund_pct,
    peer_merchants,
    ROUND(peer_median_pct::NUMERIC, 4)
        AS peer_median_pct,
    ROUND(peer_mad_pct::NUMERIC, 4)
        AS peer_mad_pct,
    ROUND(robust_z::NUMERIC, 3) AS robust_z,
    CASE
        WHEN is_final IS FALSE
            THEN 'NOT_FINAL'
        WHEN orders_completed < 30
            THEN 'LOW_EXPOSURE'
        WHEN peer_merchants IS NULL OR peer_merchants < 20
            THEN 'INSUFFICIENT_PEERS'
        WHEN peer_mad_pct IS NULL OR peer_mad_pct = 0
            THEN 'DEGENERATE_BASELINE'
        WHEN robust_z >= 3.5
            THEN 'REVIEW_HIGH'
        WHEN robust_z <= -3.5
            THEN 'REVIEW_LOW'
        ELSE 'WITHIN_PEER_RANGE'
    END AS anomaly_status
FROM scored
ORDER BY
    tenant_id, category_code, region_code,
    size_band, merchant_id;
```

**Ý nghĩa của từng tầng CTE:**

1. `historical_rows` chỉ nhận **các ngày trước D**, cùng thứ trong tuần, snapshot đã chốt, đủ số đơn và đã tồn tại tại `as_of`.
2. `peer_history` lấy **một trung vị lịch sử cho mỗi merchant**; loại merchant không đủ ít nhất 4 kỳ quan sát.
3. `centers` tính trung vị của các giá trị đã đại diện cho từng merchant, cùng với **số merchant độc lập**.
4. `scales` tính MAD của các trung vị merchant xung quanh trung vị nhóm.
5. `target_rows` giữ cả merchant chưa chốt hoặc ít giao dịch để **báo trạng thái**, không lén loại khỏi báo cáo.
6. `scored` chỉ tính z khi các cổng dữ liệu đạt; các trường hợp khác `robust_z = NULL` có lý do rõ.
7. Bước cuối phân loại **để review**, không xóa bản ghi.

### 10.2. Những giả định cần ghi ở báo cáo

- `size_band` và các thuộc tính nhóm phải là **giá trị có hiệu lực trước thời điểm dự đoán**, không phải phân khúc được tính từ ngày D. Với bảng lịch sử có thay đổi metadata, cần **join dimension theo ngày hiệu lực** hoặc dùng snapshot version.
- Mỗi merchant có ít nhất bốn ngày lịch sử hợp lệ; nhưng số ngày có thể khác nhau. Trung vị từng merchant giúp hạn chế **thiên lệch do merchant có nhiều bản ghi hơn**, không giải quyết mọi phụ thuộc trong dữ liệu.
- `PERCENTILE_CONT` cho phép trung vị nội suy khi số phần tử chẵn, trả về `DOUBLE PRECISION`; điểm robust dùng số thực cho **phân tích thống kê**, không dùng để tính tiền.
- Nhóm có `peer_mad_pct = 0` trả trạng thái riêng. **Không thay 0 bằng 0,0001** nếu chưa có policy rõ ràng.
- Bảng lịch sử phải có **phiên bản tái lập được**. Chỉ lọc `refreshed_at <= as_of` không cứu được lịch sử bị cập nhật đè.
- Cửa sổ 8 tuần không tự xử lý lễ, sự kiện đặc biệt, drift hoặc quy mô merchant thay đổi. Khi dữ liệu không còn so sánh được, chuyển `REVIEW_BASELINE` theo chính sách thay vì dùng một z có vẻ chính xác.
- Truy vấn không phát hiện merchant **đáng lẽ có dòng nhưng bị mất hoàn toàn**; cần danh sách active merchant và manifest để đo data coverage.

### 10.3. Giới hạn khi baseline không loại merchant mục tiêu khỏi peer

Ví dụ không dùng **giá trị ngày D** của merchant mục tiêu nên tránh leakage trực tiếp. Nhưng **lịch sử trước D của merchant M** vẫn có thể tham gia tập peer và ảnh hưởng nhẹ tới median/MAD của nhóm. Khi nhóm có ít peer hoặc cần so đúng **“M so với những merchant khác”**, nên tạo baseline **leave-one-merchant-out** theo từng target:

```text
peers_for_M =
    tất cả merchant hợp lệ trong cohort, trừ merchant_id = M
```

Khi đó số peer cần được tính lại sau khi loại M, và z cũng có thể thay đổi. Không trừ 1 vào `peer_merchants` mà giữ nguyên median/MAD cũ rồi gọi đó là leave-one-out: phải **tính lại phân bố**. Với nhóm đủ lớn, có thể chấp nhận baseline chung đã được định nghĩa, nhưng phải ghi rõ lựa chọn trong `rule_version`.

## 11. Tính toán thống kê phải gắn với bằng chứng và quy tắc

### 11.1. Không biến outlier thành dữ liệu lỗi một cách tự động

Một cửa hàng có tỷ lệ hoàn tiền cao có thể do:

- Sự cố giao hàng có thật.
- Sản phẩm bị lỗi thực tế.
- Chính sách trả hàng mới.
- Sai mẫu số hoặc thiếu đơn hoàn tất trong pipeline.
- Bị nạp trùng các sự kiện hoàn tiền.
- Trùng khóa cửa hàng hoặc mapping merchant sai.
- Fraud, nhưng chỉ có thể kết luận từ kiểm tra nghiệp vụ và bằng chứng khác.

Vì vậy, trạng thái `REVIEW_HIGH` nói **“tỷ lệ cao khác nhóm”**, không phải `INVALID_DATA` hay `FRAUD_CONFIRMED`. Để chặn giao dịch hoặc xử lý tài khoản, cần policy độc lập và bước điều tra tương xứng với hậu quả.

### 11.2. Nhóm giả định giống nhau nhưng thật ra có nhiều chế độ

Nếu ngành hàng có hai loại dịch vụ khác nhau (giao tức thời và giao theo đặt trước), tỷ lệ hoàn có thể có **hai đỉnh phân bố**. Một trung vị/MAD chung không mô tả tốt cả hai.

Các dấu hiệu cần kiểm tra:

- Histogram/quantiles theo nhóm.
- Phân bố theo kênh bán, loại dịch vụ và thời gian.
- Tỷ lệ metric bị dồn ở 0 hoặc 100%.
- Các cluster tự nhiên nhưng thiếu giải thích nghiệp vụ.
- Merchant chuyển nhóm hoặc thiếu metadata.

Có thể xem xét thêm segmentation hoặc mô hình phân cấp, nhưng phải đo **tăng ích so với nhóm cũ** và tránh tạo cohort quá nhỏ, quá khớp.

### 11.3. Nhiều lượt kiểm tra sinh nhiều cảnh báo

Nếu mỗi ngày kiểm tra **10.000 merchant × 5 metric**, có **50.000 lượt so sánh**. Ngay cả khi một ngưỡng có tỷ lệ false alert nhỏ, tổng số cảnh báo có thể lớn. Ngoài robust z-score, cần:

- Giảm cảnh báo trùng lặp cho cùng merchant và nguyên nhân.
- Severity dựa trên mức lệch, exposure, giá trị kinh doanh và tính lặp theo thời gian.
- Theo dõi **precision sau review** và công suất đội xử lý.
- Khi dùng **p-value** từ mô hình xác suất, cân nhắc kiểm soát false discovery rate bằng cách phù hợp; **robust z-score không tự là p-value**.
- Giới hạn hoặc xếp hạng cảnh báo nếu số lượng vượt năng lực, nhưng không được âm thầm bỏ alert có hard rule nghiêm trọng.

**Không đặt một ngưỡng 3,5 cho mọi metric và mọi cohort mà không có validation.** Nó là điểm khởi đầu minh họa, không phải một SLA chất lượng phổ quát.

## 12. Java 17+: tính baseline robust và phân loại trạng thái

Đoạn Java dưới đây nhận **tập trung vị lịch sử của từng peer merchant** đã được xác minh thuộc cùng cohort, phiên bản và thời điểm. Logic không tự tải lịch sử hoặc phân quyền dữ liệu; các điều kiện đó được kiểm tra ở lớp ingestion/feature preparation.

Tỷ lệ ở đây là **điểm phần trăm dạng `double`** dùng cho thống kê (ví dụ `5.0` nghĩa là 5%), không phải kiểu để lưu tiền. Khi tính tiền giao dịch, vẫn dùng `BigDecimal` hoặc kiểu decimal chính xác.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class PeerGroupAnomalyCheck {
    public enum State {
        INVALID_INPUT, NOT_FINAL, LOW_EXPOSURE,
        INSUFFICIENT_PEERS, INVALID_BASELINE,
        DEGENERATE_BASELINE,
        REVIEW_HIGH, REVIEW_LOW, WITHIN_PEER_RANGE
    }

    public record PeerHistory(
        String merchantId,
        double historicalMedianRefundPct,
        int validHistoricalDays
    ) {}

    public record Evaluation(
        State state,
        int peerCount,
        Double medianPct,
        Double madPct,
        Double robustZ
    ) {}

    private static double median(List<Double> values) {
        if (values.isEmpty())
            throw new IllegalArgumentException("Empty sample");
        double[] x = values.stream()
            .mapToDouble(Double::doubleValue)
            .sorted()
            .toArray();
        int n = x.length;
        return (n % 2 == 1)
            ? x[n / 2]
            : (x[n / 2 - 1] + x[n / 2]) / 2.0;
    }

    public static Evaluation evaluate(
            int completedOrders,
            int refundedOrders,
            boolean isFinal,
            List<PeerHistory> peerHistory) {

        if (completedOrders < 0 || refundedOrders < 0
                || refundedOrders > completedOrders
                || peerHistory == null) {
            return new Evaluation(
                State.INVALID_INPUT, 0, null, null, null
            );
        }
        if (!isFinal) {
            return new Evaluation(
                State.NOT_FINAL, 0, null, null, null
            );
        }
        if (completedOrders < 30) {
            return new Evaluation(
                State.LOW_EXPOSURE, 0, null, null, null
            );
        }

        Set<String> seen = new HashSet<>();
        List<Double> values = new ArrayList<>();

        for (PeerHistory peer : peerHistory) {
            if (peer == null || peer.merchantId() == null
                    || peer.merchantId().isBlank()) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }
            // Mỗi merchant phải được đại diện đúng một lần.
            if (!seen.add(peer.merchantId())) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }

            if (peer.validHistoricalDays() < 4)
                continue; // Thiếu lịch sử: không vào baseline.

            double rate = peer.historicalMedianRefundPct();
            if (!Double.isFinite(rate) || rate < 0 || rate > 100) {
                return new Evaluation(
                    State.INVALID_BASELINE, 0, null, null, null
                );
            }
            values.add(rate);
        }

        if (values.size() < 20) {
            return new Evaluation(
                State.INSUFFICIENT_PEERS,
                values.size(), null, null, null
            );
        }

        double center = median(values);
        List<Double> deviations = new ArrayList<>();
        for (double v : values) {
            deviations.add(Math.abs(v - center));
        }
        double mad = median(deviations);

        // Tolerance theo đơn vị điểm phần trăm của ví dụ.
        if (mad <= 1e-9) {
            return new Evaluation(
                State.DEGENERATE_BASELINE,
                values.size(), center, mad, null
            );
        }

        double currentPct =
            100.0 * refundedOrders / completedOrders;
        double z = 0.67448975 * (currentPct - center) / mad;

        State state = z >= 3.5
            ? State.REVIEW_HIGH
            : z <= -3.5
              ? State.REVIEW_LOW
              : State.WITHIN_PEER_RANGE;

        return new Evaluation(
            state, values.size(), center, mad, z
        );
    }

    public static void main(String[] args) {
        // 21 trung vị lịch sử theo merchant trong cùng cohort.
        double[] rates = {
            0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
            1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
            2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1
        };

        List<PeerHistory> peers = new ArrayList<>();
        for (int i = 0; i < rates.length; i++) {
            peers.add(new PeerHistory(
                "M-" + (i + 1), rates[i], 5
            ));
        }

        Evaluation outcome = evaluate(
            100, 5, true, peers
        );

        System.out.println(outcome.state());
        // REVIEW_HIGH
        System.out.println(outcome.medianPct());
        // 2.0
        System.out.println(outcome.madPct());
        // Xấp xỉ 0.4 (điểm phần trăm; double có sai số biểu diễn)
        System.out.printf("%.2f%n", outcome.robustZ());
        // Khoảng 5.06
    }
}
```

**Lưu ý triển khai:**

- `peerHistory` đã được tạo **từ lịch sử trước ngày D, cùng cohort, cùng lịch và snapshot version**. Code không tự ngăn một peer khác nhóm bị truyền vào; cần kiểm tra ở lớp dữ liệu.
- `validHistoricalDays ≥4` bảo đảm mỗi peer có một lượng lịch sử tối thiểu; code đếm **merchant IDs độc lập**, không đếm số dòng lặp.
- Nếu hồ sơ merchant có hai record cùng ID, code trả `INVALID_BASELINE`; không tự lấy bản tùy ý vì có thể do retry hoặc sai khóa.
- `LOW_EXPOSURE` và `INSUFFICIENT_PEERS` là **không đủ điều kiện thống kê**, không có nghĩa merchant “bình thường”.
- Khi `MAD≈0`, trả `DEGENERATE_BASELINE`; không tự chia cho epsilon nhỏ rồi phát cảnh báo không đáng tin.
- Ngưỡng `3,5` và mức tối thiểu `20/30/4` là chính sách ví dụ; trong production cần đọc từ **rule_version** đã duyệt.
- Kết quả Java chỉ đưa ra **tín hiệu review**, không xóa, đình chỉ hay tự điều chỉnh doanh thu.

## 13. Lưu kết quả, metric và quality gate

Một bảng audit kết quả nên có các trường:

```text
run_id
business_date, as_of
tenant_id, merchant_id
category_code, region_code, size_band
peer_group_key, group_definition_version
baseline_snapshot_id, baseline_window_start/end
metric_id, metric_definition_version
orders_completed, orders_refunded, current_refund_pct
peer_merchant_count, peer_median_pct, peer_mad_pct
robust_z, threshold_version, anomaly_status
reason_codes, evidence_ref, reviewer_id
review_status, confirmed_issue_type, resolved_at
pipeline_version, source_manifest_id
```

Không đưa raw PII hoặc khóa giao dịch có cardinality cao vào **nhãn metric giám sát**; lưu bằng chứng trong bảng có phân quyền, dashboard chỉ tổng hợp theo nhóm phù hợp.

### 13.1. Metric cần phân biệt rõ

| Metric | Định nghĩa | Diễn giải |
|---|---|---|
| `expected_merchants` | Số merchant cần có dữ liệu theo manifest/đăng ký | Phát hiện merchant mất dòng |
| `observed_merchants` | Số merchant thực có dòng tại `as_of` | Độ bao phủ ingestion |
| `finalized_merchants` | Số merchant đã chốt dữ liệu ngày | Điều kiện scoring |
| `low_exposure_count` | Merchant chưa đủ đơn cho phép chấm điểm | Tránh gán normal giả |
| `insufficient_peer_count` | Merchant thuộc nhóm không đủ baseline | Tín hiệu vấn đề phân nhóm |
| `degenerate_baseline_count` | Nhóm MAD bằng 0/không xác định | Hạn chế thống kê |
| `scored_merchants` | Merchant có robust z hợp lệ | Mẫu số của tỷ lệ outlier |
| `review_high/low_count` | Điểm vượt ngưỡng, theo hướng | Tải điều tra |
| `peer_outlier_rate` | Số outlier / số scored merchants | Không phải tỷ lệ dữ liệu sai |
| `confirmed_dq_issue_count` | Outlier được phân xử có lỗi dữ liệu | Đo precision của alert sau review |
| `confirmed_business_anomaly_count` | Outlier phản ánh sự kiện kinh doanh thật | Không nên loại bỏ dữ liệu |
| `false_alert_count` | Cảnh báo đã được kiểm chứng là không có vấn đề cần xử lý | Hiệu quả threshold |
| `median_review_age` | Thời gian chờ phân xử | Chất lượng vận hành |
| `source_to_fact_key_mismatch` | Bất biến khóa/số dòng bị vi phạm | Ngăn outlier do lỗi pipeline |

**Điều kiện:** chỉ tính `peer_outlier_rate` trên `scored_merchants`, không cộng các merchant thiếu baseline vào mẫu số rồi làm giảm giả tỷ lệ outlier. Với tập không có merchant được chấm, tỷ lệ là **`NOT_MEASURED`**, không phải 0%.

### 13.2. SQL tổng hợp kết quả đã materialize

Giả sử đã lưu kết quả truy vấn ở mục 10 vào bảng `dq_peer_anomaly_result` với khóa `(run_id,business_date,tenant_id,merchant_id)`, gồm `anomaly_status` và metadata. Truy vấn báo cáo:

```sql
SELECT
    tenant_id,
    category_code,
    region_code,
    size_band,
    COUNT(*) AS evaluated_merchants,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'NOT_FINAL'
    ) AS not_final_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'LOW_EXPOSURE'
    ) AS low_exposure_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'INSUFFICIENT_PEERS'
    ) AS insufficient_peer_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status = 'DEGENERATE_BASELINE'
    ) AS degenerate_rows,
    COUNT(*) FILTER (
        WHERE anomaly_status IN (
            'REVIEW_HIGH', 'REVIEW_LOW', 'WITHIN_PEER_RANGE'
        )
    ) AS scored_merchants,
    COUNT(*) FILTER (
        WHERE anomaly_status IN ('REVIEW_HIGH', 'REVIEW_LOW')
    ) AS peer_outliers
FROM dq_peer_anomaly_result
WHERE run_id = $1
GROUP BY tenant_id, category_code, region_code, size_band
ORDER BY tenant_id, category_code, region_code, size_band;
```

Tính tỷ lệ `peer_outliers/scored_merchants` sau khi kiểm tra mẫu số khác 0. Cần lưu thêm **số cohort**, distribution shift và số merchant đổi nhóm; một giảm alert rate có thể do baseline trở nên quá rộng hoặc do nhiều merchant không được chấm.

### 13.3. Quyết định PASS, WARN, BLOCK, UNKNOWN

| Tình huống | Quyết định minh họa | Giải thích |
|---|---|---|
| Giá trị valid, final, đủ peers, trong khoảng | `PASS_PEER_CHECK` | Không phải “mọi chiều chất lượng đều đạt”. |
| `|z|≥3,5`, đủ chứng cứ đo | `WARN/REVIEW` | Chỉ là khác biệt với peer; cần xác minh. |
| Vi phạm `orders_refunded>orders_completed` | **BLOCK** do hard validity | Không chờ điểm outlier. |
| Snapshot chưa chốt, thiếu manifest | **UNKNOWN/NOT_FINAL** | Không tính điểm như dữ liệu đầy đủ. |
| Chỉ có 7 peer merchants | **INSUFFICIENT_PEERS** | Không hạ ngưỡng kích thước để “được tính” âm thầm. |
| MAD = 0 | **DEGENERATE_BASELINE** | Cần fallback đã duyệt hoặc phương pháp khác. |
| Đối soát thiếu đơn hoặc nhân đôi giao dịch | **BLOCK** consumer bị ảnh hưởng theo policy | Không để z bình thường che lỗi nguồn/đích. |
| Outlier đã xác nhận do doanh nghiệp thật | `CONFIRMED_BUSINESS_ANOMALY` | Giữ dữ liệu, xử lý nghiệp vụ nếu cần, không xóa số. |

**Không dùng một quality score chung để bù lỗi cứng.** Peer score tốt không thể chứng minh rằng dữ liệu đầy đủ, đúng hay kịp thời.

## 14. Runbook điều tra outlier theo nhóm

1. **Xác nhận phạm vi:** tenant, cohort, ngày, merchant, metric, baseline version, threshold và `as_of`.
2. **Kiểm tra data quality đầu vào:** null, khóa trùng, refund không thuộc tập orders, dữ liệu thiếu do late ingestion, quy đổi tiền/đơn vị, sai ngày/múi giờ.
3. **Đối soát nguồn–đích:** cùng tập order IDs, hoàn tiền, totals; kiểm tra cửa sổ chốt, manifest và trạng thái quarantine.
4. **Kiểm tra nhóm peer:** merchant có đúng category/region/band tại ngày D không? Có đổi ngành, đổi quy mô hoặc metadata sai?
5. **Kiểm tra chất lượng baseline:** số merchant, số ngày lịch sử, MAD, ngày lễ, sự kiện lớn, một nguồn bị lỗi hàng loạt, dữ liệu đã sửa sau `as_of`.
6. **Phân tích tính bất thường:** chênh lệch tuyệt đối theo điểm %, robust z, exposure, số giao dịch và thời gian tồn tại cảnh báo.
7. **Xác minh bằng chứng nghiệp vụ:** thay đổi chính sách hoàn, sản phẩm lỗi, logistics, chiến dịch hoặc gian lận chỉ khi có chứng cứ.
8. **Phân loại kết quả:** `CONFIRMED_DQ_ERROR`, `CONFIRMED_BUSINESS_EVENT`, `FALSE_ALERT` hoặc `UNRESOLVED`.
9. **Khắc phục có kiểm toán:** sửa nguồn/schema/logic, replay idempotent, bảo toàn raw, tính lại baseline đúng snapshot và đối soát consumer.
10. **Theo dõi hồi phục:** cảnh báo có hết không, số merchant bị ảnh hưởng, chất lượng data sau sửa và độ ổn định của nhóm/threshold.

**Không tự ghi đè outlier bằng median của peer.** Nếu lỗi dữ liệu được xác minh, cần giá trị đúng từ nguồn có thẩm quyền hoặc quy trình hiệu chỉnh có version; thay bằng median sẽ làm đẹp biểu đồ nhưng phá tính chính xác và nguồn gốc.

### 14.1. Cần đo cả bất thường ở cấp nhóm

Một lỗi thu thập khiến mọi merchant trong category A thiếu 30% đơn hoàn tất có thể khiến `refund_rate_pct` tăng đồng loạt. Nếu baseline cập nhật bằng chính dữ liệu sai và nhóm toàn bộ cùng sai, ít merchant bị gắn outlier. Bổ sung:

- `group_total_completed_orders` so với manifest/source.
- `group_refund_rate_change` so với lịch sử nhóm đã chốt.
- `group_active_merchant_coverage`.
- `group_latency/freshness` và lỗi theo connector.
- `peer_baseline_drift`/shift theo tuần và chính sách/chu kỳ.

Bất thường **chung của cả nhóm** cần kiểm tra **theo thời gian hoặc nguồn có thẩm quyền**, không thể suy từ điểm peer của từng merchant.

## 15. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| So mọi cửa hàng với một trung bình toàn nền tảng | Cảnh báo thiên lệch theo ngành/quy mô | Dùng peer nhóm phù hợp và kiểm tra đồng nhất |
| Phân nhóm từ doanh thu hiện tại khi đo bất thường doanh thu | Leakage, đối tượng bất thường tự chuyển nhóm | Band tính từ kỳ trước, lưu hiệu lực |
| Nhóm chỉ có 2–5 peer vẫn dùng z | Trung tâm/độ lệch cực kỳ không ổn định | Min peer count, fallback có version hoặc `UNKNOWN` |
| Coi `MAD=0` là score bằng 0 | Bỏ qua tình huống không thể ước lượng | `DEGENERATE_BASELINE` và phương pháp bổ sung |
| Dùng hiện tại trong baseline của chính hiện tại | Outlier làm dịch trung tâm/scale | Baseline lịch sử đóng băng, leave-one-out khi cần |
| So tỷ lệ trên 2 đơn với tỷ lệ trên 2.000 đơn như nhau | Độ bất định và hậu quả khác nhau | Min exposure; mô hình rate có mẫu số |
| Dùng merchant-day chưa chốt | Pipeline đến muộn tạo giả bất thường | Manifest/watermark/finalization gate |
| Gộp mọi thứ trong tuần và ngày lễ | Nhầm seasonality thành lỗi | Nhóm theo thời gian, holiday/event policy |
| Dùng raw null như 0 | Tạo điểm tỷ lệ giả | Completeness gate, status riêng |
| Coi outlier = dữ liệu sai/gian lận | Xóa hoặc chặn nhầm dữ liệu hợp lệ | Human review, evidence, severity policy |
| Tính 50.000 điểm nhưng không kiểm soát số alert | Ngập cảnh báo và bỏ sót case quan trọng | Prioritization, dedup, PPV review, FDR khi phù hợp |
| Đổi ngưỡng không lưu version | Không thể tái lập quyết định | Baseline/rule/policy version và audit |

## 16. Bài thực hành có đáp án

### 16.1. Bài tập A — Tính robust z trong một cohort

Có **21 cửa hàng peer** với trung vị hoàn tiền theo lịch sử (%):

```text
0.9, 1.1, 1.2, 1.4, 1.5, 1.6, 1.7,
1.8, 1.9, 1.9, 2.0, 2.1, 2.2, 2.3,
2.4, 2.4, 2.5, 2.6, 2.8, 2.9, 3.1
```

Một cửa hàng M có **100 đơn hoàn tất** và **5 đơn hoàn** trong ngày đã chốt; cùng ngành, khu vực, size band và weekday, không có missing key.

**Yêu cầu:**

1. Tính `refund_rate_pct` của M.
2. Tính median và MAD của 21 peer.
3. Tính `z_robust` dùng hệ số 0,67448975.
4. Với ngưỡng `|z| ≥3,5`, trạng thái peer anomaly là gì?
5. Có được xóa dòng M hoặc kết luận M gian lận không?
6. Nếu M chỉ có **2 đơn hoàn tất**, **1 đơn hoàn**, cần áp dụng trạng thái nào khi chính sách yêu cầu tối thiểu 30 đơn?

**Đáp án A:**

1. `100 × 5/100 = 5%`.
2. Median = **2,0 điểm %**, MAD = **0,4 điểm %**.
3. `0,67448975 × (5 - 2) / 0,4 ≈ 5,06`.
4. **`REVIEW_HIGH`**, có tín hiệu cao bất thường theo peer.
5. **Không.** Cần kiểm tra nguồn–đích, đổi chính sách/chiến dịch, điều kiện nhóm, chênh lệch mẫu số và bằng chứng nghiệp vụ.
6. Với `2<30`, trả **`LOW_EXPOSURE`** cho phép đo peer robust; có thể mở rule khác nếu cần, nhưng không tự gọi là bình thường hoặc gian lận.

### 16.2. Bài tập B — Cùng tỷ lệ, hai nhóm

M vẫn có tỷ lệ **5%**. Nhưng giả sử một merchant khác thuộc đúng ngành B có baseline:

```text
median = 6,0%
MAD    = 1,0 điểm phần trăm
```

**Yêu cầu:**

1. Tính robust z của mức 5% trong ngành B.
2. So với z của ngành A ở bài A, kết luận khác thế nào?
3. Có nên đổi ngành của M từ A sang B để tránh bị cảnh báo không?
4. Nếu ngành A có 8 peer đủ lịch sử nhưng B có 30 peer, có nên dùng baseline ngành B cho M chỉ vì đủ N không?

**Đáp án B:**

1. `0,67448975 × (5 - 6) / 1 ≈ -0,6745`.
2. Trong ngành B, không vượt ngưỡng minh họa; trong ngành A, M cao bất thường. **Context quyết định cách diễn giải**.
3. **Không.** Cohort phải được xác định từ metadata nghiệp vụ có hiệu lực, không chọn sau khi thấy score.
4. **Không.** Phải trả `INSUFFICIENT_PEERS` cho nhóm A hoặc dùng fallback **đã được phê duyệt và chứng minh tương đồng**. Không gán M sang ngành sai.

### 16.3. Bài tập C — Median/MAD không sử dụng được

Một nhóm có 25 peer merchants, tất cả đều có median refund rate **0%** trong lịch sử. Ngày D, cửa hàng N có **1 đơn hoàn trong 1.000 đơn hoàn tất** (=0,1%).

**Câu hỏi:**

1. Median và MAD của nhóm là bao nhiêu?
2. Có thể chia `0,67448975 × (0,1 - 0) / MAD` không?
3. Nên hành động thế nào?
4. Nếu 30% merchant trong nhóm cùng đột ngột có tỷ lệ hoàn cao, peer detection có thể bỏ sót nguyên nhân gì?

**Đáp án C:**

1. Median = **0**, MAD = **0**.
2. **Không.** Phép chia không xác định; dùng `DEGENERATE_BASELINE`.
3. Kiểm tra dữ liệu, số đơn và định nghĩa hoàn; cân nhắc mô hình phù hợp cho sự kiện hiếm, ngưỡng nghiệp vụ, khoảng tin cậy hoặc quantile với version, không dùng epsilon tùy tiện. Một trường hợp hoàn trên 1.000 đơn chưa tự chứng minh sai.
4. Có thể là **biến cố chung** hoặc lỗi toàn nguồn, cần so **nhóm theo thời gian**, manifest và đối soát source–target, không chỉ điểm ngang hàng.

### 16.4. Bài tập D — Thiết kế pipeline và quyết định gate

Giả sử batch ngày D kỳ vọng có **500 merchant**, nhưng bảng `merchant_day_quality` chỉ có **480 merchant** lúc 08:00. Trong 480 merchant, **30 chưa final**, **20 chỉ có dưới 30 đơn** và **40 thuộc nhóm dưới 20 peers**. Giả sử ba nhóm trạng thái này **không giao nhau**; 390 merchant còn đủ điều kiện để tính z và trong số đó có **12 cảnh báo `REVIEW_HIGH`**.

**Yêu cầu:**

1. Tính merchant coverage theo manifest.
2. Tính số merchant có thể chấm điểm và tỷ lệ outlier trong tập được chấm.
3. Có thể nói “chỉ 12/500 merchant bất thường” hay “488 merchant bình thường” không?
4. Đề xuất các cổng kiểm tra trước khi công bố bảng fact và một cách xử lý 12 alert.

**Đáp án D:**

1. `480/500 = 96%` merchant coverage; **20 merchant còn thiếu**.
2. `480 - 30 - 20 - 40 = 390` merchant có thể chấm; `12/390 ≈ 3,08%` peer outlier rate của tập được chấm.
3. **Không.** Có 20 merchant mất, 30 chưa chốt, 20 low-exposure và 40 insufficient-peers. Không thể xem chúng là bình thường hoặc tính vào tỷ lệ lỗi peer.
4. Kiểm tra manifest/cutoff, uniqueness `(D,tenant,merchant)`, tính hợp lệ `refund≤completed`, đối soát nguồn–fact, trạng thái dữ liệu missing/final. Đưa 12 alert vào **REVIEW**, phân loại lỗi dữ liệu so với biến cố kinh doanh thật, lưu run/baseline/rule version, không tự xóa dòng hoặc thay bằng median.

## 17. Ghi nhớ

**Phát hiện bất thường theo nhóm đối tượng tương đồng** bắt đầu bằng **mức hạt và metric nhất quán**, rồi xây **cohort có căn cứ, baseline lịch sử không leakage, kích thước mẫu đủ và robust score có thể giải thích**. Một điểm lệch xa median của peer chỉ là **tín hiệu review**, không phải chứng cứ dữ liệu sai. Khi thiếu mẫu số, chưa chốt snapshot, ít peers hoặc MAD bằng 0, phải trả trạng thái **không đủ điều kiện** thay vì giả lập điểm hợp lệ. Cuối cùng, đối chiếu **peer anomaly với quy tắc cứng, dữ liệu nguồn–đích, mùa vụ, biến cố chung và bằng chứng nghiệp vụ**, lưu version và audit để ngăn cảnh báo giả cũng như tránh bỏ sót lỗi ảnh hưởng cả nhóm. Mục tiêu là **phát hiện đúng sai lệch có ý nghĩa trong bối cảnh phù hợp**, không phải tạo nhiều outlier nhất.
