# Ước lượng cho dữ liệu ghép cặp và dữ liệu có cấu trúc nhóm

> **Chương:** Ước lượng và khoảng tin cậy  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** xác định đúng đơn vị độc lập khi dữ liệu có cặp hoặc nằm trong các cụm; ước lượng chênh lệch trung bình cho dữ liệu trước–sau bằng sai khác **trong cặp**; minh họa khoảng tin cậy theo **cụm** thay vì giả định mọi dòng độc lập; phân biệt mục tiêu ước lượng theo cá thể và theo cụm; ghi rõ giả định, độ bất định và giới hạn suy luận.

## 1. Vì sao phải hiểu cấu trúc dữ liệu trước khi tính khoảng tin cậy?

Nhóm vận hành muốn biết một thay đổi quy trình có đi cùng **mức tăng doanh thu trung bình mỗi cửa hàng** hay không. Họ đo cùng sáu cửa hàng **trước** và **sau** thay đổi. Hai phép đo tại một cửa hàng liên quan với nhau: doanh thu cửa hàng vốn lớn thường cao ở cả hai kỳ. Nếu coi 12 phép đo là 12 quan sát độc lập, sai số chuẩn có thể không phản ánh đúng thông tin thực sự có.

Một nhóm khác muốn ước lượng **thời gian giao hàng trung bình** từ nhiều đơn thuộc cùng khu vực. Ba đơn trong một khu vực có thể cùng chịu ảnh hưởng của đường sá, thời tiết và cách vận hành; vì thế chúng cũng **không độc lập hoàn toàn**.

Hai thiết kế đặt ra hai thao tác quan trọng nhưng khác nhau:

1. **Dữ liệu ghép cặp (*paired data*):** ghép đúng các phép đo của **cùng một đơn vị** hoặc hai đơn vị được đối sánh có căn cứ, sau đó xem **sai khác trong từng cặp**.
2. **Dữ liệu có cấu trúc nhóm/cụm (*clustered or grouped data*):** nhận diện những quan sát **cùng một cụm** có thể tương quan; khi tính độ bất định, không được giả vờ số dòng chính là số đơn vị độc lập.

**Thông điệp chính:** ước lượng điểm có thể giống nhau nhưng **khoảng tin cậy có thể khác rất nhiều** nếu thay đổi giả định về độc lập. Trước khi chọn hàm thống kê, hãy hỏi: **“Đơn vị nào thực sự được lấy mẫu/phân bổ và có thể coi độc lập với đơn vị khác?”**

## 2. Phân biệt bốn kiểu tổ chức dữ liệu thường gặp

| Cấu trúc | Ví dụ | Điều cần giữ khi phân tích |
|:--|:--|:--|
| **Hai mẫu độc lập** | Khách được chọn vào hai nhóm A/B độc lập, mỗi khách chỉ xuất hiện một lần. | Sự độc lập **giữa các khách** nếu thiết kế bảo đảm; không tự ghép người tùy tiện. |
| **Ghép cặp theo cùng đơn vị** | Doanh thu cùng cửa hàng trước/sau, hoặc điểm cùng khách ở hai thời điểm. | Khóa `store_id`/`customer_id` và **sai khác trong cặp**. |
| **Cặp đối sánh khác đơn vị** | Ghép một cửa hàng thử nghiệm với một cửa hàng so sánh tương tự trước can thiệp. | Quy tắc matching, mã `pair_id` và việc mỗi cặp được hình thành độc lập đến mức nào. Matching không tự loại hết nhiễu. |
| **Dữ liệu lồng cụm** | Nhiều đơn trong khu vực, nhiều học sinh trong lớp, nhiều phiên của cùng khách. | Khóa `cluster_id`, số quan sát mỗi cụm và tương quan nội cụm. |

Hai cấu trúc có thể **đồng thời xuất hiện**: một cửa hàng được đo trước/sau, và nhiều cửa hàng cùng thuộc một vùng vận hành. Khi đó mỗi cửa hàng tạo **một cặp**, nhưng các sai khác của cửa hàng cùng vùng vẫn có thể tương quan. Chỉ làm paired t-test trên tất cả cửa hàng chưa chắc đã đủ để ước lượng độ bất định cho nhiều vùng độc lập.

```mermaid
flowchart TD
    A["Mỗi dòng dữ liệu gắn với đơn vị nào?"] --> B{"Có phép đo/cặp đối sánh cùng đối tượng?"}
    B -->|"Có"| C["Tạo sai khác trong từng cặp; giữ pair_id"]
    B -->|"Không"| D["Xác định nhóm so sánh và đơn vị lấy mẫu"]
    C --> E{"Các cặp còn lồng trong cụm?"}
    D --> F{"Nhiều dòng có chung cụm?"}
    E -->|"Có"| G["Ước lượng sai khác + độ bất định theo cụm"]
    E -->|"Không"| H["Cân nhắc khoảng t trên sai khác độc lập"]
    F -->|"Có"| I["Khoảng theo cụm / mô hình đa mức / thiết kế mẫu"]
    F -->|"Không"| J["Phương pháp cho mẫu độc lập nếu phù hợp"]
```

## 3. Dữ liệu ghép cặp: bài toán trước–sau ở sáu cửa hàng

**Tình huống giả định để học tập:** sáu cửa hàng được chọn theo một quy trình cần được xác minh khi suy rộng. Mỗi cửa hàng có số liệu doanh thu của **một tuần trước** và **một tuần sau** một thay đổi quy trình. Đơn vị là **triệu VND trên mỗi cửa hàng trong một tuần**. Cả hai tuần đều đã chốt sổ, cách ghi doanh thu nhất quán, không có thiếu hoặc trùng `store_id`. Bảng này chỉ dùng để học cách **ước lượng chênh lệch**, không được xem như thử nghiệm nhân quả.

| store_id | Trước (triệu VND) | Sau (triệu VND) | Chênh sau − trước (triệu VND) |
|:--|--:|--:|--:|
| C01 | **100** | **102** | **+2** |
| C02 | **120** | **124** | **+4** |
| C03 | **90** | **96** | **+6** |
| C04 | **110** | **114** | **+4** |
| C05 | **80** | **88** | **+8** |
| C06 | **100** | **106** | **+6** |
| **Tổng** | **600** | **630** | **+30** |
| **Trung bình** | **100** | **105** | **+5** |

Đơn vị độc lập giả định là **cửa hàng** (sáu cặp), **không phải** 12 dòng doanh thu. Đặt:

\[
d_i=Y_{i,\text{sau}}-Y_{i,\text{trước}},\quad i=1,\ldots,n.
\]

Tập sai khác là:

```text
d = [2, 4, 6, 4, 8, 6] (triệu VND/cửa hàng/tuần).
n = 6 cửa hàng độc lập theo giả định minh họa.
```

### 3.1. Ước lượng điểm cho thay đổi trung bình

\[
\bar d=\frac{1}{n}\sum_{i=1}^n d_i.
\]

Trong ví dụ:

```text
Tổng sai khác = 2 + 4 + 6 + 4 + 8 + 6 = 30.
Sai khác trung bình = 30/6 = +5 triệu VND/cửa hàng/tuần.
```

Đồng nhất thức `mean(sau) − mean(trước) = mean(sau − trước)` đúng khi **cùng một tập cặp đầy đủ và trọng số nhất quán**, như trong bảng. Nhưng **sai số chuẩn** phải tính từ các `d_i`, vì độ biến động của sai khác mới liên quan trực tiếp đến mức thay đổi.

### 3.2. Sai số chuẩn và khoảng tin cậy 95% dạng paired t

Ước lượng phương sai mẫu của các sai khác:

\[
s_d^2=\frac{\sum_{i=1}^n(d_i-\bar d)^2}{n-1},
\qquad
SE(\bar d)=\frac{s_d}{\sqrt n}.
\]

Với `\bar d = 5`:

```text
Sai khác so với trung bình = [-3, -1, +1, -1, +3, +1].
Bình phương sai khác       = [9, 1, 1, 1, 9, 1].
Tổng bình phương           = 22.

Phương sai mẫu s_d² = 22/(6-1) = 4,4.
Độ lệch chuẩn s_d   = sqrt(4,4) ≈ 2,0976 triệu VND.
SE của trung bình   = sqrt(4,4/6) ≈ 0,85635 triệu VND.
```

Nếu giả định các **sai khác giữa cửa hàng độc lập và cùng cơ chế lấy mẫu**, có phân bố gần chuẩn đủ hợp lý cho `n=6`, khoảng t hai phía:

\[
\bar d\ \pm\ t_{0.975,\ n-1}\,
\frac{s_d}{\sqrt n}.
\]

Với `df=5`, `t_{0.975,5}≈2,57058`:

```text
95% CI ≈ 5 ± (2,57058 × 0,85635)
       ≈ 5 ± 2,2013
       ≈ [2,80; 7,20] triệu VND/cửa hàng/tuần.
```

**Diễn giải đúng:** dữ liệu mẫu ước lượng thay đổi trung bình **+5 triệu VND/cửa hàng/tuần**; theo **thiết kế và giả định đã nêu**, khoảng tin cậy t 95% cho trung bình sai khác tổng thể tương ứng là khoảng **[2,80; 7,20]**. Không tuyên bố “95% xác suất tham số thật nằm trong khoảng đã quan sát” theo cách hiểu xác suất tần suất học thông thường. Thay vào đó, quy trình dựng khoảng như vậy, trong các lần lấy mẫu lặp lại phù hợp, có **mức bao phủ mục tiêu 95%** nếu giả định đúng.

**Không được kết luận thay đổi quy trình gây ra tăng 5 triệu** chỉ từ so trước–sau. Mùa vụ, khuyến mãi, giá và lượng khách có thể đồng thời thay đổi. Muốn ước lượng tác động cần nhóm đối chứng, thiết kế thử nghiệm hoặc phương pháp nhận diện nhân quả phù hợp.

### 3.3. Tại sao không coi “trước” và “sau” là hai mẫu độc lập?

Trong ví dụ, doanh thu nền giữa các cửa hàng chênh đáng kể (80–120 triệu), nhưng sai khác trong cặp chỉ từ 2 đến 8 triệu. Ghép đúng giúp **loại phần biến động do mức nền riêng của cửa hàng** khỏi biến ước lượng.

Nếu không giữ `store_id` và tính độ bất định như hai mẫu độc lập, sẽ **đánh mất thông tin hiệp phương sai trước–sau**. Với hai phép đo `X` và `Y` trong cùng cặp:

\[
\mathrm{Var}(Y-X)=
\mathrm{Var}(Y)+\mathrm{Var}(X)-2\mathrm{Cov}(X,Y).
\]

Khi doanh thu trước/sau của cùng cửa hàng tương quan dương, công thức cho thấy **biến động sai khác có thể nhỏ hơn** so với việc bỏ qua tương quan. Tuy nhiên, không nên khẳng định paired luôn cho SE nhỏ hơn: nếu hiệp phương sai âm thì kết quả có thể khác. Chọn phương pháp từ **thiết kế dữ liệu**, không chọn vì nó cho khoảng hẹp.

## 4. Điều kiện sử dụng khoảng tin cậy ghép cặp

Một bảng có hai cột `before` và `after` chưa đủ để bảo đảm đây là phân tích ghép cặp hợp lệ.

| Kiểm tra | Câu hỏi thực tế | Rủi ro nếu bỏ qua |
|:--|:--|:--|
| **Đúng khóa cặp** | Cùng `store_id`, cùng thực thể, không ghép theo thứ tự dòng? | Ghép sai làm sai `d_i` và mọi ước lượng. |
| **Một giá trị mỗi thời điểm/cặp** | Có nhiều giao dịch trên mỗi cửa hàng? Đã tổng hợp ở cùng grain chưa? | Nhiều–nhiều join gây nhân dòng. |
| **Thời gian, đơn vị, chỉ tiêu giống nhau** | Cả hai cùng là doanh thu một tuần đã chốt, cùng cách ghi nhận? | Chênh lệch không có nghĩa nghiệp vụ. |
| **Cặp thiếu** | Cửa hàng chỉ có dữ liệu trước hoặc chỉ sau? Vì sao? | Lọc complete-case có thể làm mẫu thay đổi có chọn lọc. |
| **Độc lập giữa các cặp** | Cửa hàng có dùng chung nhân sự, cùng khu vực, cùng sự kiện địa phương? | Khoảng t trên `n` sai khác có thể quá hẹp. |
| **Phân bố sai khác** | Có ngoại lệ mạnh, lệch nặng hoặc `n` rất nhỏ? | Xấp xỉ t có thể không đáng tin; cần chẩn đoán và cách phân tích phù hợp. |
| **Tổng thể suy rộng** | Sáu cửa hàng là mẫu xác suất hay toàn bộ sáu cửa hàng quản lý? | Khoảng tin cậy không tự tạo khả năng suy rộng ngoài thiết kế. |

Khi **một số cặp thiếu sau can thiệp**, không đơn giản gán `0` cho sai khác hoặc chỉ giữ cặp đầy đủ mà không báo tỷ lệ mất theo nhóm. Nếu một cửa hàng dừng hoạt động, việc thiếu dữ liệu sau can thiệp có thể **liên quan chính kết quả muốn đo**; cần xác định chiến lược ước lượng và phân tích độ nhạy.

### Các phương pháp khác cho dữ liệu ghép cặp

- **Khoảng t cho trung bình sai khác:** phù hợp khi câu hỏi là trung bình `E(d)` và các giả định thích hợp.
- **Bootstrap theo cặp:** lấy lại mẫu **toàn bộ cặp** hoặc **sai khác cặp**, không lấy trước và sau riêng rẽ; cần đủ cặp độc lập và phải xét giới hạn với `n` rất nhỏ.
- **Biến kết quả nhị phân trước–sau:** cần xét các cặp chuyển trạng thái `0→1` và `1→0`; kiểm định McNemar hoặc phương pháp cho sai khác tỷ lệ ghép cặp có thể phù hợp. **Không** áp dụng công thức tỷ lệ hai mẫu độc lập một cách máy móc.
- **Nhiều hơn hai thời điểm:** lặp đo theo thời gian cần mô hình hỗn hợp, GEE hoặc phương pháp xử lý tương quan lặp lại; ghép một cặp trước–sau duy nhất có thể bỏ lỡ diễn biến theo thời gian.
- **Đối sánh hai thực thể khác nhau:** khoảng trên sai khác trong cặp vẫn có thể dùng theo thiết kế phù hợp; nhưng matching dựa trên biến quan sát **không chứng minh** các nhóm không khác nhau ở yếu tố không đo được.

## 5. Cấu trúc cụm: nhiều đơn hàng trong cùng khu vực

**Ví dụ độc lập** với sáu cửa hàng ở mục 3, không cộng dữ liệu hai ví dụ. Giả sử chọn **bốn khu vực** độc lập theo một quy trình lấy mẫu đã định. Trong mỗi khu vực quan sát **ba đơn giao hàng**. `delivery_minutes` là thời gian từ nhận đơn đến giao xong, tính bằng **phút**.

Để thấy rõ tương quan nội cụm, ví dụ cố ý đặt thời gian **giống hệt nhau trong mỗi khu vực**:

| zone_id (cụm) | Đơn 1 | Đơn 2 | Đơn 3 | Trung bình khu vực |
|:--|--:|--:|--:|--:|
| K01 | 10 | 10 | 10 | **10 phút** |
| K02 | 10 | 10 | 10 | **10 phút** |
| K03 | 20 | 20 | 20 | **20 phút** |
| K04 | 20 | 20 | 20 | **20 phút** |
| **Tổng** | **60** | **60** | **60** | **12 đơn, trung bình 15 phút** |

**Phân biệt hai cỡ mẫu:**

- **Số dòng dữ liệu:** 12 đơn.
- **Số đơn vị được lấy mẫu độc lập theo giả định:** chỉ **4 khu vực**.

Ba đơn trong cùng khu vực có thời gian y hệt nhau, nên chúng **không bổ sung ba nguồn thông tin độc lập** về khác biệt giữa khu vực. Đây là cấu trúc cố ý cực đoan cho minh họa; trong dữ liệu thực, mức tương quan nội cụm thường không bằng 1.

### 5.1. Ước lượng điểm có thể giống nhau

Trung bình trên **12 đơn**:

\[
\bar Y_{\text{đơn}}=\frac{\sum_{g=1}^G\sum_{j=1}^{m_g}Y_{gj}}
{\sum_{g=1}^G m_g}.
\]

Ở đây:

```text
Tổng thời gian = 6 × 10 + 6 × 20 = 180 phút.
Trung bình theo đơn = 180 / 12 = 15 phút.
```

Trung bình của **bốn trung bình khu vực**:

```text
(10 + 10 + 20 + 20) / 4 = 15 phút.
```

Hai cách trùng nhau **vì mỗi khu vực đều có 3 đơn**. Nếu số đơn mỗi khu vực khác nhau, trung bình theo đơn (mỗi đơn một trọng số) và trung bình các khu vực (mỗi khu vực một trọng số) **không nhất thiết bằng nhau**. Phải chốt rõ mục tiêu là thời gian giao hàng **trung bình theo đơn** hay thời gian giao hàng **trung bình của một khu vực điển hình**.

### 5.2. Sai số chuẩn giả định độc lập từng đơn có thể quá nhỏ

Nếu **sai cách** coi cả 12 đơn độc lập, mẫu gồm sáu số 10 và sáu số 20:

```text
Trung bình 12 đơn = 15.
Tổng bình phương độ lệch = 12 × (5²) = 300.
Phương sai mẫu trên 12 dòng = 300/(12−1) = 300/11.
SE naive = sqrt((300/11)/12) = sqrt(25/11) ≈ 1,508 phút.

CI t naive (df=11) ≈ 15 ± 2,201 × 1,508
                   ≈ [11,68; 18,32] phút.
```

Khoảng này được ghi **chỉ để thấy hậu quả của việc bỏ qua cụm**, **không được xem là CI 95% hợp lệ theo thiết kế cụm của ví dụ**.

### 5.3. Tính khoảng từ các trung bình cụm

Vì bốn cụm độc lập được giả định **có cùng số đơn** và mục tiêu ở đây được định nghĩa là **trung bình của các khu vực**, có thể minh họa khoảng t từ bốn trung bình cụm:

```text
Trung bình cụm = [10, 10, 20, 20] phút.
Trung bình toàn cụm = 15 phút.
Tổng bình phương sai khác so với 15 = 4 × 25 = 100.

Phương sai mẫu của 4 trung bình cụm = 100/(4−1) = 100/3.
SE theo cụm = sqrt((100/3)/4) = sqrt(25/3) ≈ 2,887 phút.
t_0.975,3 ≈ 3,18245.

CI theo trung bình cụm ≈ 15 ± (3,18245 × 2,887)
                      ≈ [5,81; 24,19] phút.
```

| Cách tính | Quan sát dùng để tính độ bất định | SE (phút) | Khoảng minh họa |
|:--|:--|--:|:--|
| **Naive, bỏ qua cụm** | 12 dòng, giả định độc lập sai | ≈ **1,508** | **[11,68; 18,32]** — không hợp lệ theo thiết kế |
| **Trung bình cụm** | 4 trung bình khu vực, giả định độc lập giữa cụm | ≈ **2,887** | **[5,81; 24,19]** — minh họa rất ít cụm |

**Giới hạn quan trọng:** chỉ có **4 cụm** nên khoảng t theo cụm rất nhạy với giả định rằng các trung bình cụm là mẫu độc lập từ một phân bố gần chuẩn. Nó **không phải bảo đảm** mức bao phủ 95% trong mọi phân bố. Trong nghiên cứu thực tế, ưu tiên có **nhiều cụm độc lập hơn** và suy luận phù hợp với thiết kế; không được tạo hàng nghìn “quan sát độc lập” bằng cách lấy thêm nhiều đơn trong cùng bốn khu vực rồi kỳ vọng CI chính xác như có hàng nghìn khu vực.

## 6. Tương quan nội cụm, design effect và cỡ mẫu hiệu dụng

**Intra-class correlation (ICC)** mô tả mức độ các kết quả **trong cùng một cụm giống nhau** trong một mô hình phù hợp. Với cụm cỡ gần bằng nhau và giả định đơn giản về tương quan nội cụm `\rho`, một công thức xấp xỉ thường gặp:

\[
\mathrm{DEFF}\approx1+(m-1)\rho,
\qquad
n_{\mathrm{eff}}\approx\frac{n}{\mathrm{DEFF}}.
\]

Trong đó:

- `m` là số quan sát mỗi cụm;
- `\rho` là ICC (dưới giả định mô hình tương quan phù hợp);
- `n` là tổng số dòng;
- `DEFF` là **design effect** xấp xỉ, mô tả phương sai có thể bị nhân lên so với mô hình độc lập đơn giản;
- `n_eff` là **cỡ mẫu hiệu dụng xấp xỉ**, không phải số bản ghi thật.

Trong bộ dữ liệu cố ý có **ba giá trị giống hệt nhau trong mỗi cụm**, xem tình huống tương quan nội cụm lý tưởng `\rho = 1`:

```text
m = 3 đơn/cụm.
DEFF ≈ 1 + (3−1) × 1 = 3.
n_eff ≈ 12/3 = 4.
```

Vì thế 12 dòng chỉ cung cấp thông tin như khoảng **4 quan sát độc lập** dưới giả định lý tưởng này. Nhưng **không dùng** `sqrt(DEFF)` để đòi hỏi hai khoảng CI minh họa ở mục 5 có tỷ lệ độ rộng đúng bằng `sqrt(3)`: ở mẫu rất nhỏ, chúng còn sử dụng **phương sai mẫu và bậc tự do khác nhau**. Công thức DEFF ở đây **để giải thích**, không thay một phương pháp ước lượng phương sai thiết kế phù hợp.

**Khi số dòng mỗi cụm không bằng nhau**, một công thức DEFF dùng một `m` chung có thể không còn chính xác. Thiết kế chọn cụm, trọng số, phân bố cỡ cụm, ICC và mục tiêu ước lượng cần được xét riêng.

## 7. Hai mục tiêu ước lượng khác nhau khi cụm không đều cỡ

Giả sử một ví dụ độc lập khác có:

- Khu vực A: **2 đơn**, mỗi đơn mất **10 phút** → trung bình cụm 10.
- Khu vực B: **8 đơn**, mỗi đơn mất **20 phút** → trung bình cụm 20.

**Trung bình theo đơn**, nếu mục tiêu mô tả đúng mười đơn đã quan sát:

```text
(2×10 + 8×20)/(2+8) = 180/10 = 18 phút.
```

**Trung bình theo khu vực**, cho mỗi khu vực trọng số như nhau:

```text
(10+20)/2 = 15 phút.
```

Không có giá trị nào tự động “sai”; chúng trả lời **hai câu hỏi khác nhau**. Muốn suy rộng ra toàn bộ đơn hoặc toàn bộ khu vực, còn phải biết **cơ chế chọn cụm và chọn đơn**. Nếu lấy mẫu khu vực với xác suất không đều, hoặc chọn cố định 2 đơn ở nơi nhiều đơn và 8 đơn ở nơi ít đơn, một trung bình gộp ngây thơ cũng có thể không đại diện.

**Checklist để chốt estimand:**

1. Một khách/đơn/cửa hàng hay một khu vực là **đơn vị mục tiêu**?
2. Có muốn **mỗi đơn** tác động như nhau, hay **mỗi cụm** tác động như nhau?
3. Các cụm được chọn với xác suất nào? Người/đơn bên trong cụm được lấy thế nào?
4. Có cụm rất lớn, rất nhỏ, thiếu dữ liệu hoặc chỉ xuất hiện trong một nhóm điều trị không?
5. Khoảng tin cậy dự định dùng **thiết kế chọn mẫu** hay **mô hình về cụm** nào?

Trong trường hợp nhiều mức phân nhóm (đơn hàng trong cửa hàng, cửa hàng trong khu vực, khu vực trong tỉnh), cần xác định **tầng độc lập cao nhất liên quan câu hỏi** và tránh một công thức duy nhất cho mọi cấu trúc.

## 8. Python: đối chiếu paired t và cluster-level t

Đoạn dưới sử dụng `numpy`, `pandas` và `scipy`; tạo đầy đủ dữ liệu ngay trong bộ nhớ. Đây là **mã thực hành cho người học**, chưa được thực thi khi biên soạn bài. Các kiểm tra làm rõ **đơn vị đưa vào sai số chuẩn**; không chạy thêm mô hình thay thế trên dữ liệu thật khi chưa kiểm tra giả định.

```python
import numpy as np
import pandas as pd
from scipy import stats
from math import isclose, sqrt

# PHẦN A — Một dòng cho một CỬA HÀNG, có hai phép đo ghép cặp.
stores = pd.DataFrame(
    [
        ("C01", 100, 102),
        ("C02", 120, 124),
        ("C03", 90, 96),
        ("C04", 110, 114),
        ("C05", 80, 88),
        ("C06", 100, 106),
    ],
    columns=["store_id", "before_m", "after_m"],
)
assert stores["store_id"].is_unique
assert len(stores) == 6
assert stores[["before_m", "after_m"]].notna().all().all()

stores["difference_m"] = stores["after_m"] - stores["before_m"]
d = stores["difference_m"].to_numpy(dtype=float)
mean_d = float(d.mean())
sd_d = float(d.std(ddof=1))
se_d = sd_d / sqrt(len(d))
ci_paired = stats.t.interval(
    confidence=0.95,
    df=len(d) - 1,
    loc=mean_d,
    scale=se_d,
)
assert isclose(mean_d, 5.0)
assert isclose(sd_d ** 2, 4.4)
assert isclose(se_d, sqrt(4.4/6))
assert 2.79 < ci_paired[0] < 2.81
assert 7.19 < ci_paired[1] < 7.21

# Đối chiếu với kiểm định paired t (cùng cấu trúc cặp).
paired_test = stats.ttest_rel(
    stores["after_m"], stores["before_m"]
)
assert isclose(float(paired_test.statistic), mean_d / se_d)
print("Paired mean difference:", mean_d)
print("Paired 95% CI:", ci_paired)

# PHẦN B — 12 ĐƠN nằm trong 4 KHU VỰC.
orders = pd.DataFrame(
    [
        ("K01", "O01", 10), ("K01", "O02", 10), ("K01", "O03", 10),
        ("K02", "O04", 10), ("K02", "O05", 10), ("K02", "O06", 10),
        ("K03", "O07", 20), ("K03", "O08", 20), ("K03", "O09", 20),
        ("K04", "O10", 20), ("K04", "O11", 20), ("K04", "O12", 20),
    ],
    columns=["zone_id", "order_id", "minutes"],
)
assert orders["order_id"].is_unique
assert len(orders) == 12
assert orders["zone_id"].nunique() == 4
assert orders.groupby("zone_id").size().eq(3).all()

# Tính sai (naive) chỉ để so mức độ lạc quan:
naive_mean = float(orders["minutes"].mean())
naive_se = float(orders["minutes"].std(ddof=1) / sqrt(12))
naive_ci = stats.t.interval(
    confidence=0.95, df=11, loc=naive_mean, scale=naive_se
)

# Minh họa khoảng từ 4 TRUNG BÌNH CỤM, không phải 12 đơn độc lập.
zone_means = orders.groupby("zone_id")["minutes"].mean()
cluster_mean = float(zone_means.mean())
cluster_se = float(zone_means.std(ddof=1) / sqrt(len(zone_means)))
cluster_ci = stats.t.interval(
    confidence=0.95, df=len(zone_means)-1,
    loc=cluster_mean, scale=cluster_se
)
assert isclose(naive_mean, cluster_mean)
assert isclose(cluster_mean, 15.0)
assert isclose(naive_se, sqrt(25/11))
assert isclose(cluster_se, sqrt(25/3))
assert 11.67 < naive_ci[0] < 11.70
assert 18.30 < naive_ci[1] < 18.33
assert 5.80 < cluster_ci[0] < 5.83
assert 24.17 < cluster_ci[1] < 24.20

print("Naive CI (không phù hợp thiết kế):", naive_ci)
print("Cluster-mean CI (minh họa ít cụm):", cluster_ci)
```

**Giải thích:** `ttest_rel` dùng các cặp đúng thứ tự tương ứng; với dữ liệu từ hai bảng khác nhau phải **join theo `store_id` trước**, không ghép theo vị trí dòng. `stats.t.interval` thể hiện khoảng t có điều kiện trên giả định; việc chương trình trả một khoảng **không xác nhận** dữ liệu đáp ứng giả định ấy.

## 9. R: hai phép ước lượng tương đương

Đoạn R sử dụng **base R**, không cần gói thêm. Nó thực hiện cùng logic minh họa:

```r
# PHẦN A — Cửa hàng ghép cặp
stores <- data.frame(
  store_id = c("C01", "C02", "C03", "C04", "C05", "C06"),
  before_m = c(100, 120, 90, 110, 80, 100),
  after_m = c(102, 124, 96, 114, 88, 106)
)
stopifnot(anyDuplicated(stores$store_id) == 0L)
d <- stores$after_m - stores$before_m
stopifnot(
  length(d) == 6L,
  sum(d) == 30,
  mean(d) == 5,
  abs(var(d) - 4.4) < 1e-12
)
paired_ci <- t.test(stores$after_m, stores$before_m,
                    paired = TRUE, conf.level = 0.95)
stopifnot(
  abs(unname(paired_ci$estimate) - 5) < 1e-12,
  paired_ci$conf.int[1] > 2.79,
  paired_ci$conf.int[1] < 2.81,
  paired_ci$conf.int[2] > 7.19,
  paired_ci$conf.int[2] < 7.21
)
print(paired_ci$conf.int)

# PHẦN B — Đơn hàng trong 4 khu vực
orders <- data.frame(
  zone_id = rep(c("K01", "K02", "K03", "K04"), each = 3),
  minutes = c(rep(10, 6), rep(20, 6))
)
zone_means <- aggregate(
  minutes ~ zone_id, data = orders, FUN = mean
)
cluster_ci <- t.test(zone_means$minutes, conf.level = 0.95)
stopifnot(
  nrow(orders) == 12L,
  nrow(zone_means) == 4L,
  mean(zone_means$minutes) == 15,
  abs(sd(zone_means$minutes)/sqrt(4) - sqrt(25/3)) < 1e-12,
  cluster_ci$conf.int[1] > 5.80,
  cluster_ci$conf.int[1] < 5.83,
  cluster_ci$conf.int[2] > 24.17,
  cluster_ci$conf.int[2] < 24.20
)
print(cluster_ci$conf.int)
```

Các khoảng của Python và R ở bài này được tính từ **cùng dữ liệu giả định và cùng cách ước lượng**. Chúng không phải hai nguồn kiểm chứng độc lập cho **chất lượng dữ liệu đầu vào**. Khi hai ngôn ngữ cho ra kết quả khác nhau, trước tiên cần so khóa cặp, định nghĩa mẫu số, kiểu dữ liệu, cách xử lý thiếu và tham số khoảng tin cậy.

## 10. Khi dữ liệu vừa ghép cặp vừa nằm trong cụm

Giả sử người dùng muốn đo thời gian xử lý trước/sau ở **20 cửa hàng**, nhưng các cửa hàng cùng thuộc **5 vùng vận hành**. Mỗi cửa hàng có một sai khác `d_i`, nhưng cùng vùng có thể chịu thay đổi nhân sự hoặc chiến dịch chung.

**Quy trình lựa chọn phương pháp:**

1. **Tạo sai khác trong cặp theo `store_id`.** Đừng bỏ sự phụ thuộc trước–sau.
2. **Gắn `region_id` cho mỗi sai khác.** Kiểm tra số vùng, số cửa hàng mỗi vùng và phân bố `d_i` trong từng vùng.
3. **Chốt estimand:** thay đổi trung bình trên **mỗi cửa hàng** hay trên **mỗi vùng**? Nếu vùng không đều số cửa hàng, hai mục tiêu khác nhau.
4. **Ước lượng độ bất định theo cấp phụ thuộc còn lại:** có thể dùng mô hình hỗn hợp/multilevel, GEE, sai số chuẩn vững theo cụm (*cluster-robust SE*), hoặc bootstrap **theo cụm** nếu thiết kế, số cụm và điều kiện thích hợp.
5. **Giới hạn suy luận:** chỉ có năm vùng độc lập có thể khiến các xấp xỉ dựa trên nhiều cụm kém tin cậy; cần cảnh báo thay vì báo một CI hẹp mang vẻ chắc chắn.

### Bảng chọn công cụ theo câu hỏi

| Bài toán | Đơn vị cần tôn trọng | Lựa chọn thường gặp | Điều cần tránh |
|:--|:--|:--|:--|
| Sáu cửa hàng trước/sau, các cửa hàng có thể coi độc lập | `store_id` = cặp | Paired t CI trên `d_i`; kiểm tra phân bố sai khác. | Independent-samples CI, ghép theo thứ tự. |
| 12 đơn từ bốn khu vực, cùng cỡ cụm | `zone_id` | CI từ trung bình cụm để minh họa; nhiều cụm hơn cho nghiên cứu thực. | Coi 12 đơn độc lập. |
| Cụm không đều cỡ, mục tiêu trung bình **theo đơn** | Cụm + trọng số theo cơ chế lấy mẫu | Phương pháp thiết kế mẫu, cluster-robust/multilevel phù hợp. | Lấy trung bình các cụm không trọng số rồi gọi là mean theo đơn. |
| Trước/sau của cửa hàng trong vùng | Cặp cửa hàng **và** vùng | Tạo `d_i`; ước lượng SE theo vùng/mô hình đa mức nếu hợp lý. | Chỉ xử lý ghép cặp mà quên tương quan trong vùng. |
| Thử nghiệm phân bổ theo vùng | `region_id` là đơn vị phân bổ | Phân tích theo cụm phân bổ, kế hoạch đo được chốt trước thử nghiệm. | Báo số khách/đơn như số đơn vị được phân ngẫu nhiên độc lập. |

### Vài lưu ý về các phương pháp nâng cao

- **Cluster-robust SE** không tự sửa thiên lệch chọn mẫu, sai đặc tả estimand hoặc lỗi đo lường. Nhiều công thức xấp xỉ cần **đủ số cụm**, điều chỉnh mẫu nhỏ và cách chọn bậc tự do.
- **Bootstrap theo cụm** thường lấy mẫu lại **toàn bộ cụm** và giữ các dòng liên quan bên trong; không bootstrap từng dòng độc lập khi phụ thuộc theo cụm. Với rất ít cụm, kết quả bootstrap có thể bất ổn.
- **Mô hình hỗn hợp (*mixed-effects*)** có thể biểu diễn intercept/slope ngẫu nhiên, nhưng phụ thuộc giả định phân bố và cấu trúc tương quan; không phải cách chữa tự động cho dữ liệu cụm.
- **GEE** nhắm đến hệ số trung bình quần thể theo một cấu trúc tương quan làm việc; phương sai sandwich vẫn cần suy luận cẩn trọng với số cụm nhỏ.
- Với **phân tầng (*stratification*) theo thiết kế chọn mẫu**, sự khác nhau giữa các tầng và xác suất chọn cũng cần phản ánh vào trọng số và phương sai. *Tầng* không luôn đồng nghĩa với *cụm*: người trong cùng tầng có thể được chọn độc lập, còn đơn vị trong một cụm thường được chọn/ảnh hưởng chung.

## 11. Những bẫy thường gặp khi báo khoảng tin cậy

| Sai lầm | Hậu quả | Cách sửa |
|:--|:--|:--|
| Đếm hai lần đo trước/sau thành hai người/cửa hàng độc lập | Độ bất định sai vì bỏ tương quan trong cặp. | Dùng `pair_id`/`store_id` và tính `d_i`. |
| Ghép trước/sau theo **thứ tự dòng** | Một cửa hàng bị trừ với cửa hàng khác. | Join theo khóa, xác minh một bản ghi trên cặp × thời điểm. |
| Chỉ giữ cặp đủ dữ liệu nhưng không báo mất cặp | Có thể tạo thiên lệch nếu mất mẫu liên quan kết quả. | Báo số cặp mất, lý do và phân tích độ nhạy. |
| Coi nhiều đơn trong cùng khu vực là độc lập | SE có thể bị đánh giá quá nhỏ; giả độ chính xác. | Chẩn đoán cụm và suy luận theo đơn vị độc lập. |
| Coi `n=12` thay cho **4 cụm** trong ví dụ | Tưởng có nhiều thông tin hơn thực tế. | Báo cả số dòng và số cụm, cỡ cụm/ICC nếu có. |
| Lấy trung bình cụm không trọng số để nói về đơn hàng | Sai estimand khi cụm có cỡ khác nhau. | Chốt mục tiêu và trọng số theo thiết kế. |
| Coi mọi CI 95% là “95% khả năng tham số nằm trong khoảng” | Diễn giải không đúng theo tần suất học. | Diễn giải quy trình bao phủ 95% nếu giả định đúng. |
| Coi CI hẹp là bằng chứng thiết kế nghiên cứu tốt | Có thể thiếu người bị bỏ sót, sai định nghĩa hoặc bias hệ thống. | Kiểm tra khung mẫu, thiếu dữ liệu, nhiễu và thiết kế. |
| Điều chỉnh theo cụm rồi tuyên bố hiệu quả nhân quả | Chỉ số sai số chuẩn không giải quyết nhiễu/selection bias. | Cần thiết kế thử nghiệm hoặc phương pháp nhận diện phù hợp. |
| Dùng t CI theo vài cụm rất nhỏ mà không nêu cảnh báo | Mức bao phủ có thể khác xa danh nghĩa 95%. | Báo hạn chế, ưu tiên thêm cụm và phương pháp mẫu nhỏ phù hợp. |

**Điểm bổ sung về khoảng tin cậy:** một CI cho trung bình **không phải** khoảng chứa 95% các giá trị đơn lẻ. Khoảng dự đoán cho quan sát mới và khoảng tin cậy cho tham số là hai đối tượng khác nhau. Ngoài ra, trong một **tổng kiểm kê đầy đủ, không có cơ chế ngẫu nhiên mục tiêu** thì bản thân CI lấy mẫu có thể không cần thiết; phải giải thích nguồn bất định nào đang được lượng hóa.

## 12. Bài tập tự kiểm tra

**Tình huống A — Dữ liệu ghép cặp (độc lập với ví dụ trước):** năm điểm bán hàng được đo doanh thu **trước và sau**, cùng đơn vị **triệu VND/tuần**, mỗi điểm là một cặp. Giả định các sai khác giữa năm điểm độc lập và đủ phù hợp cho một khoảng t minh họa.

| Điểm bán | Trước | Sau |
|:--|--:|--:|
| B01 | 30 | 32 |
| B02 | 40 | 40 |
| B03 | 35 | 39 |
| B04 | 45 | 51 |
| B05 | 50 | 53 |

**Yêu cầu A:** (1) tính năm sai khác và trung bình; (2) tính phương sai mẫu, SE; (3) dựng CI t 95% cho thay đổi trung bình, dùng `t_{0.975,4}≈2,776`; (4) nêu vì sao không phân tích như hai mẫu độc lập và vì sao chưa thể kết luận tăng do chương trình.

**Tình huống B — Dữ liệu cụm (tách biệt hoàn toàn với A):** có năm khu vực, mỗi khu vực đo đúng **hai đơn**; thời gian giao hàng tính bằng phút:

| Khu vực | Đơn 1 | Đơn 2 |
|:--|--:|--:|
| G01 | 10 | 10 |
| G02 | 20 | 20 |
| G03 | 20 | 20 |
| G04 | 20 | 20 |
| G05 | 30 | 30 |

**Yêu cầu B:** (1) nêu số dòng và số cụm; (2) tính trung bình theo đơn và theo cụm; (3) ước lượng SE của trung bình cụm và CI t 95%, dùng `t_{0.975,4}≈2,776`; (4) nếu lý tưởng hóa `ICC=1`, tính DEFF và cỡ mẫu hiệu dụng xấp xỉ; (5) giải thích một lý do phải thận trọng với khoảng này.

### Đáp án tự đối chiếu — A

**Sai khác:** `d=[2,0,4,6,3]`, tổng `15`, trung bình **3 triệu VND/điểm bán/tuần**.

```text
Sai khác với mean 3 = [-1, -3, +1, +3, 0].
Tổng bình phương = 1 + 9 + 1 + 9 + 0 = 20.
s_d² = 20/(5−1) = 5.
s_d = sqrt(5) ≈ 2,236.
SE = sqrt(5/5) = 1.
95% CI ≈ 3 ± 2,776 × 1 = [0,22; 5,78] triệu VND.
```

Chỉ có **5 cặp**, không phải 10 đơn vị độc lập. Sai khác phản ánh biến động trong từng điểm bán. Kể cả CI theo giả định nằm trên 0, dữ liệu trước–sau này **chưa loại trừ các thay đổi khác theo thời gian**, nên không tự chứng minh nguyên nhân.

### Đáp án tự đối chiếu — B

Có **10 dòng đơn** trong **5 cụm khu vực**. Trung bình đơn và trung bình cụm đều bằng:

```text
(10 + 20 + 20 + 20 + 30)/5 = 20 phút.
```

Vì mỗi cụm có đúng hai đơn, trung bình theo đơn cũng bằng 20. Tính từ **năm trung bình cụm** `[10,20,20,20,30]`:

```text
Sai khác với mean 20 = [-10,0,0,0,+10].
Tổng bình phương = 100+0+0+0+100 = 200.
Phương sai cụm mẫu = 200/(5−1) = 50.
SE của trung bình cụm = sqrt(50/5) = sqrt(10) ≈ 3,162.
95% CI ≈ 20 ± 2,776 × 3,162 ≈ [11,22; 28,78] phút.
```

Với `ICC=1`, `m=2`:

```text
DEFF ≈ 1+(2−1)×1 = 2.
n_eff ≈ 10/2 = 5.
```

Cần **thận trọng** vì chỉ có 5 cụm, các giá trị trong cụm hoàn toàn giống nhau là một tình huống lý tưởng hóa, và giả định để dùng khoảng t từ trung bình cụm không được tự chứng minh. Nếu muốn suy rộng ra tổng đơn của một hệ thống khu vực có xác suất lấy mẫu khác nhau, cần xét thiết kế chọn mẫu và trọng số.

## 13. Checklist trước khi báo cáo ước lượng

- [ ] Đã xác định **đơn vị quan sát, đơn vị độc lập, đơn vị lấy mẫu/phân bổ**, grain và mục tiêu ước lượng.
- [ ] Dữ liệu trước–sau đã **ghép đúng khóa**, không trùng một cặp × thời điểm và không âm thầm bỏ cặp thiếu.
- [ ] Nếu dùng paired t, đã tính **sai khác trong cặp**, kiểm tra mức độc lập giữa cặp và phân bố sai khác phù hợp.
- [ ] Nếu có cụm, đã ghi **số cụm, cỡ cụm và mức tương quan có thể có**; không lấy số dòng thay số cụm.
- [ ] Đã chốt rõ mục tiêu là **trung bình theo cá thể/đơn** hay **trung bình theo cụm**, đặc biệt khi cỡ cụm không đều.
- [ ] Đã dùng phương pháp SE/CI phù hợp với thiết kế; nếu ít cụm, đã **cảnh báo giới hạn và cân nhắc phương pháp mẫu nhỏ**.
- [ ] Đã báo **ước lượng điểm, SE hoặc độ bất định, mức CI, mẫu số/bậc tự do và giả định** thay vì chỉ một con số.
- [ ] Đã kiểm tra cặp/cụm thiếu, cơ chế lấy mẫu, giá trị ngoại lệ và tính hoàn tất của dữ liệu.
- [ ] Đã **phân biệt kết luận mô tả/ước lượng với kết luận nhân quả**; không xem việc CI không chứa 0 là bằng chứng tự động về tác động của chương trình.
- [ ] Đã lưu nguồn, thời gian, phiên bản dữ liệu, khóa và quy tắc phân tích để **tái chạy được**.

**Ghi nhớ:** Ghép cặp giúp tính **sai khác ngay trong một đối tượng/cặp đối sánh**, trong khi phân cụm nhắc rằng **nhiều dòng có thể chỉ phản ánh ít đơn vị độc lập**. Chọn đúng đơn vị và estimand là điều kiện để ước lượng điểm và khoảng tin cậy có ý nghĩa. Trong DATA_ANALYTICS, các kết quả này mới trở thành căn cứ cho quyết định khi định nghĩa KPI, thiết kế lấy mẫu, giả định và giới hạn suy luận được trình bày minh bạch trước khi kiểm định, phân khúc, phân tích thử nghiệm hoặc dự báo bằng Python/R.
