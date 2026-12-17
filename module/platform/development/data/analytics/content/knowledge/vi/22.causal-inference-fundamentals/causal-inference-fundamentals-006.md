# Nhận diện collider, mediator và nguy cơ điều chỉnh sai

> **Điểm cốt lõi:** Trong suy luận nhân quả, **điều chỉnh nhiều biến hơn không mặc nhiên tốt hơn**. Một **confounder** thường là nguyên nhân chung của treatment và outcome, cần được xử lý để chặn đường gây nhiễu phù hợp. Một **mediator** nằm trên đường tác động từ treatment đến outcome; điều chỉnh nó có thể loại mất phần tác động mà ta muốn đo. Một **collider** là biến nhận mũi tên từ hai nguyên nhân; điều kiện hóa theo nó, hoặc theo hậu duệ của nó, có thể **tạo ra liên hệ giả** giữa các nguyên nhân vốn độc lập. Vai trò phải được xác định từ **câu hỏi nhân quả và sơ đồ quan hệ**, không từ tương quan hay p-value.

Bài thuộc chương **Cơ sở suy luận nhân quả** của module **DATA_ANALYTICS**. Công việc phân tích dữ liệu chuyển câu hỏi kinh doanh thành kế hoạch dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Khi muốn nói một tính năng **gây ra** thay đổi chuyển đổi, doanh thu hoặc trải nghiệm, ta cần tư duy khác với hồi quy dự báo: **biến nào được phép đưa vào mô hình, biến nào không, và vì sao?**

**Sau bài học, bạn có thể:**

1. Đọc các đường đi cơ bản trong **đồ thị nhân quả có hướng và không chu trình** (*directed acyclic graph — DAG*).
2. Phân biệt **confounder**, **mediator** và **collider**, gồm trường hợp một biến có nhiều vai trò theo các đường đi khác nhau.
3. Giải thích điều chỉnh confounder để chặn **backdoor path**, điều chỉnh mediator có thể thay đổi **estimand**, và điều chỉnh collider có thể **mở đường sai lệch**.
4. Đối soát ba ví dụ số độc lập: **Simpson's paradox do confounding**, **tác động tổng so với tác động trực tiếp qua mediator**, và **selection bias do collider**.
5. Thực hành bằng Python/pandas và R, không lẫn số liệu giữa các ví dụ.
6. Xây một bộ biến điều chỉnh theo giả thuyết nhân quả, thời điểm đo và giả định nhận diện, thay vì chọn biến chỉ theo mức tương quan.

## 1. Một câu hỏi “nên điều chỉnh biến nào?” thực ra có nhiều câu trả lời

Giả sử đội sản phẩm muốn ước lượng tác động của một **thông báo hỗ trợ đặt chỗ mới** đến khả năng người dùng hoàn tất đặt chỗ trong bảy ngày.

- `T=1`: được **gán** thông báo mới; `T=0`: nhóm đối chứng.
- `Y=1`: hoàn tất ít nhất một đặt chỗ hợp lệ trong cửa sổ theo dõi; `Y=0`: không.
- `W`: **thị trường/nhóm người dùng trước gán**.
- `M`: số lần tương tác với hướng dẫn **sau khi gán**.
- `S`: có truy cập một trang trợ giúp **sau khi gán** hay không.
- `U`: mức khẩn cấp muốn đặt chỗ, có thể chưa đo được.

Đội phân tích có thể định chạy:

```text
converted ~ treatment + market + interactions + visited_help
```

Đây **không tự là một mô hình nhân quả tốt**. Một số biến trên có thể là confounder, mediator hoặc collider. Việc thêm chúng làm thay đổi **đường đi nhân quả được giữ hay bị chặn**, hoặc tạo ra một liên hệ vốn không tồn tại.

### 1.1. Chốt estimand trước khi chọn covariate

Đối với **tổng tác động** của việc gán thông báo:

\[
ATE=E[Y(1)-Y(0)].
\]

Trong đó `Y(1)` và `Y(0)` là hai **kết quả tiềm năng** của cùng một đơn vị dưới hai điều kiện gán. Ta chỉ quan sát một trong hai kết quả ở mỗi người; đây là **vấn đề cơ bản của suy luận nhân quả**.

Nếu thử nghiệm thực sự ngẫu nhiên hóa **người dùng**, được theo dõi đầy đủ, không có can thiệp lẫn nhau và thực hiện đúng điều kiện nhận diện, chênh lệch tỷ lệ theo nhóm gán có thể ước lượng **tác động của việc được gán** (intention-to-treat — ITT). Khi đó không cần “sửa” sự ngẫu nhiên hóa bằng cách kiểm soát các biến hậu can thiệp chỉ vì chúng dự đoán chuyển đổi tốt.

Nếu câu hỏi là **tác động trực tiếp không đi qua tương tác**, đó là **estimand khác**, cần giả định và phương pháp phân tích trung gian riêng.

## 2. DAG là công cụ đặt giả thuyết, không phải bằng chứng tự sinh ra từ dữ liệu

Một DAG gồm các **nút** biểu diễn biến và **mũi tên** biểu diễn quan hệ nhân quả được giả thuyết theo thứ tự logic/thời gian.

Ví dụ:

```mermaid
flowchart LR
    W["Thị trường W (trước treatment)"] --> T["Treatment T"]
    W --> Y["Chuyển đổi Y"]
    T --> Y
```

DAG nói rằng `W` ảnh hưởng cả việc nhận treatment và kết quả. Đây là sơ đồ **giả thuyết cho dữ liệu quan sát**, **không** phải kết luận đã được mô hình học máy chứng minh.

### 2.1. Ba cấu trúc đường đi cơ bản

### Chuỗi (*chain*)

```mermaid
flowchart LR
    T["Treatment T"] --> M["Mediator M"] --> Y["Outcome Y"]
```

Trên đường `T\to M\to Y`, `M` là **non-collider** và có thể truyền một phần tác động. Điều kiện hóa theo `M` thường **chặn đường này** theo quy tắc d-separation; với mục tiêu **tổng tác động**, đó có thể là **điều chỉnh thừa** (*overadjustment*).

### Nguyên nhân chung (*fork*)

```mermaid
flowchart LR
    T["Treatment T"] <-- W["Confounder W"] --> Y["Outcome Y"]
```

Đường `T\leftarrow W\to Y` là một **backdoor path** nếu `W` là nguyên nhân của cả T và Y. Điều kiện hóa theo `W` có thể **chặn đường liên hệ không nhân quả** này, nếu cách đo và giả định đúng.

### Nguyên nhân hội tụ (*collider*)

```mermaid
flowchart LR
    T["Treatment T"] --> S["Collider S"] <-- U["Khẩn cấp U"]
    U --> Y["Outcome Y"]
```

`S` là **collider** vì hai mũi tên cùng **chĩa vào S**: `T\to S\leftarrow U`. Trên đường `T\to S\leftarrow U\to Y`, collider **đóng đường** khi không bị điều kiện hóa, nhưng có thể **mở đường** khi điều kiện hóa theo `S` hoặc hậu duệ của `S`.

### 2.2. Bảng quy tắc d-separation thường dùng

| Dạng ba nút trên một đường | Vai trò của nút giữa | Không điều chỉnh nút giữa | Điều chỉnh nút giữa |
|---|---|---|---|
| `A\to B\to C` | **Chain**, B là non-collider | Đường có thể **mở** | Đường bị **chặn** qua B |
| `A\leftarrow B\to C` | **Fork**, B là non-collider | Đường có thể **mở** | Đường bị **chặn** qua B |
| `A\to B\leftarrow C` | **Collider**, B | Đường **bị chặn** tại B (nếu không điều kiện hóa theo B/hậu duệ) | Đường có thể **mở** qua B |

**Lưu ý:** Đây là quy tắc **đường đi** của DAG, không phải lời bảo đảm mọi đường bị chặn đều loại hết thiên lệch trong dữ liệu thật. Muốn xác định một tập biến điều chỉnh hợp lệ phải xem **toàn bộ DAG, mọi backdoor path, giả định nhận diện, đo lường và thiết kế chọn mẫu**. Điều chỉnh hậu duệ của collider cũng có thể mở đường; điều chỉnh hậu duệ khác của treatment có thể làm thay đổi estimand.

## 3. Confounder, mediator, collider: nhận diện bằng vị trí mũi tên

| Loại vai trò | Sơ đồ cơ bản | Câu hỏi nhận diện | Hệ quả điều chỉnh điển hình |
|---|---|---|---|
| **Confounder** | `T\leftarrow W\to Y` | Biến có là **nguyên nhân chung** của việc nhận T và Y, thường xuất hiện trước T, không do T gây ra? | Điều chỉnh `W` có thể chặn đường gây nhiễu `T\leftarrow W\to Y`. |
| **Mediator** | `T\to M\to Y` | T có làm thay đổi M, rồi M có thể ảnh hưởng Y không? | Điều chỉnh `M` có thể loại phần **tác động gián tiếp**, thay đổi mục tiêu từ total effect sang liên hệ trực tiếp có điều kiện. |
| **Collider** | `T\to S\leftarrow U\to Y` | S có phải **kết quả chung** của T và nguyên nhân khác của Y không? | Điều chỉnh/chọn mẫu theo `S` có thể tạo liên hệ giả giữa T và U, kéo theo thiên lệch trong T–Y. |

**Không phân loại bằng tên cột:** `clicked_help`, `market`, `price` hay `order_completed` không tự mang nhãn “mediator” hoặc “collider”. Chúng có thể đóng vai trò khác nhau giữa các nghiên cứu. Vai trò phải dựa trên **cấu trúc nguyên nhân, thời điểm và estimand**.

**Không phân loại chỉ bằng trước/sau:** Biến **sau treatment** thường không phải confounder tiền can thiệp của tác động tổng, nhưng nó có thể là mediator, collider hoặc biến đo hậu quả. **Biến trước treatment** cũng có thể là collider của những nguyên nhân trước đó; “đo trước” không tự bảo đảm an toàn khi điều chỉnh.

## 4. Ví dụ 1 — Confounder: thị trường làm chênh lệch quan sát trông lớn

Ví dụ này là **dữ liệu quan sát giả định**, nơi treatment **không được ngẫu nhiên hóa**: thị trường nhu cầu cao có nhiều người nhận thông báo mới hơn. Trong từng thị trường, tỷ lệ chuyển đổi treatment và control được dựng **bằng nhau**.

| Thị trường `W` | Nhóm `T` | Người dùng | Chuyển đổi | Tỷ lệ |
|---|---|---:|---:|---:|
| **Cao** | Control (0) | 20 | 16 | **80%** |
| **Cao** | Treatment (1) | 80 | 64 | **80%** |
| **Thấp** | Control (0) | 80 | 16 | **20%** |
| **Thấp** | Treatment (1) | 20 | 4 | **20%** |
| **Tổng** | | **200** | **100** | **50%** |

### 4.1. Nếu bỏ qua thị trường

Cộng tất cả người treatment:

\[
\hat p_{T}=\frac{64+4}{80+20}
=\frac{68}{100}=\boxed{68\%}.
\]

Cộng tất cả người control:

\[
\hat p_C=\frac{16+16}{20+80}
=\frac{32}{100}=\boxed{32\%}.
\]

Chênh lệch thô:

\[
\widehat{\Delta}_{raw}=68\%-32\%
=\boxed{+36\ \text{điểm phần trăm}}.
\]

Một báo cáo hấp tấp có thể nói “thông báo mới giúp tăng chuyển đổi 36 điểm phần trăm”. **Không được:** ở đây nhóm treatment tập trung hơn trong thị trường có tỷ lệ chuyển đổi nền cao.

### 4.2. Sau khi so sánh trong từng thị trường

| Thị trường | Treatment | Control | Chênh lệch trong thị trường |
|---|---:|---:|---:|
| Cao | 64/80 = **80%** | 16/20 = **80%** | **0 điểm phần trăm** |
| Thấp | 4/20 = **20%** | 16/80 = **20%** | **0 điểm phần trăm** |

Giả sử quần thể mục tiêu gồm **50% người ở thị trường cao và 50% ở thị trường thấp**, phép chuẩn hóa trực tiếp theo cùng trọng số:

\[
\widehat{\Delta}_{std}
=0{,}5(0{,}80-0{,}80)+0{,}5(0{,}20-0{,}20)
=\boxed{0}.
\]

**Bài học:** Hiệu ứng thô **+36 điểm phần trăm** và so sánh đã chuẩn hóa **0 điểm phần trăm** khác nhau vì **cơ cấu thị trường**. Đây là một minh họa dạng **Simpson's paradox**.

DAG giả định:

```mermaid
flowchart LR
    W["Nhu cầu thị trường W"] --> T["Nhận thông báo T"]
    W --> Y["Chuyển đổi Y"]
    T -. "hiệu ứng cần tìm" .-> Y
```

Điều chỉnh `W` **có cơ sở** vì `W` là nguyên nhân chung tiền can thiệp theo DAG. Tuy nhiên, bảng đếm **không tự chứng minh** sau khi điều chỉnh đã tìm được hiệu ứng nhân quả bằng 0. Để diễn giải nhân quả cần kiểm tra thêm: không có confounder quan trọng chưa đo, tính nhất quán, **positivity/overlap** trong từng thị trường, đúng quần thể đích và đúng mô hình/tập biến điều chỉnh.

### 4.3. Vì sao chọn đúng trọng số quần thể?

Nếu thị trường cao chiếm **80%** người trong quần thể mục tiêu khác, một giá trị **tỷ lệ chuẩn hóa** sẽ thay đổi. Trong ví dụ này hiệu số trong mỗi thị trường vẫn 0, nên chênh lệch chuẩn hóa vẫn 0 cho mọi bộ trọng số chung hợp lệ. Nhưng ở nghiên cứu thật, **hiệu ứng có thể khác nhau theo thị trường**, khi đó trọng số xác định **estimand tổng hợp**.

Không chuẩn hóa theo cơ cấu của treatment cho một nhóm và theo cơ cấu control cho nhóm kia rồi gọi hiệu số đó là một tác động chuẩn hóa duy nhất. Hai nhóm phải được so sánh ở **cùng phân bố biến nền** khi mục tiêu là hiệu ứng chuẩn hóa.

## 5. Ví dụ 2 — Mediator: “điều chỉnh đúng mô hình” có thể trả lời sai câu hỏi

Ví dụ này **độc lập** với ví dụ thị trường ở mục 4. Giả sử một nhóm thử nghiệm gán ngẫu nhiên giao diện trợ giúp mới cho **8 người**:

- `T`: giao diện mới, 0 hoặc 1;
- `M`: số lượt xem hướng dẫn đặt chỗ trong bảy ngày, **xảy ra sau khi gán**;
- `Y`: giá trị đóng góp giả định, đơn vị **nghìn VND trên người** trong cùng kỳ.

Ta dựng số liệu sao cho:

\[
M= \text{mức nền theo người}+2T,
\]

\[
Y=10+5T+3M.
\]

Bảng dữ liệu minh họa:

| user_id | T | M (lượt xem) | Y (nghìn VND) |
|---|---:|---:|---:|
| P01 | 0 | 1 | 13 |
| P02 | 0 | 2 | 16 |
| P03 | 0 | 3 | 19 |
| P04 | 0 | 4 | 22 |
| P05 | 1 | 3 | 24 |
| P06 | 1 | 4 | 27 |
| P07 | 1 | 5 | 30 |
| P08 | 1 | 6 | 33 |

Bộ số được dựng **chính xác** theo phương trình trên để minh họa, **không phải ước lượng từ mẫu thực tế**. Các phương trình cấu trúc là **giả định mô hình học tập**, không thể được xác nhận chỉ bằng cách fit hồi quy.

### 5.1. Nếu quan tâm tổng tác động

Trung bình nhóm control:

\[
\bar Y_C=\frac{13+16+19+22}{4}
=\frac{70}{4}=17{,}5.
\]

Trung bình nhóm treatment:

\[
\bar Y_T=\frac{24+27+30+33}{4}
=\frac{114}{4}=28{,}5.
\]

Chênh lệch tổng quan sát:

\[
\widehat{\Delta}_{total}
=28{,}5-17{,}5
=\boxed{+11\ \text{nghìn VND/người}}.
\]

Trong cấu trúc nhân quả **được giả định**:

\[
T\to M\to Y,\qquad T\to Y.
\]

Giao diện mới làm số lượt xem hướng dẫn tăng **2 lượt** trong ví dụ, mỗi lượt tương ứng **+3 nghìn VND** theo phương trình; ngoài ra có một đường trực tiếp **+5 nghìn VND**.

\[
\text{Đường qua M}=2\times3=\boxed{6},
\quad
\text{đường trực tiếp}=\boxed{5},
\quad
\text{tổng}=5+6=\boxed{11}.
\]

### 5.2. Nếu đưa mediator vào hồi quy

Hai phương trình hồi quy trên chính bảng dựng:

```text
Không điều chỉnh M:  Y ~ 1 + T        => hệ số T = 11
Có điều chỉnh M:     Y ~ 1 + T + M    => hệ số T = 5
```

Vì `Y=10+5T+3M` đúng theo cách dựng, hồi quy thứ hai trả đúng hệ số `T=5` và `M=3` về mặt số học. Nhưng **đưa M vào mô hình đã đổi câu hỏi**:

- `11` mô tả chênh lệch tổng của hai nhóm trong dữ liệu mẫu, bao gồm đường qua M.
- `5` là hệ số **có điều kiện theo M** trong mô hình giả định; nếu giả định nhân quả đầy đủ đúng, nó có thể tương ứng **controlled direct effect** khi giữ M ở một mức cố định.
- Nếu mục tiêu quyết định là **tổng hiệu ứng triển khai giao diện**, việc điều chỉnh `M` và chỉ báo `5` đã **loại mất phần đường qua tương tác**.

**Đặc biệt:** Không được nói “điều chỉnh M loại thiên lệch tốt hơn” chỉ vì mô hình có thêm predictor và `R^2` cao hơn. Nếu `M` là hệ quả của T, nó không phải confounder nền của tổng tác động T→Y.

### 5.3. Điều chỉnh mediator có thể còn mở collider

Giả sử tồn tại `U` — **động lực đặt chỗ** chưa đo được — vừa ảnh hưởng số lượt xem hướng dẫn `M` vừa ảnh hưởng kết quả `Y`:

```mermaid
flowchart LR
    T["Giao diện mới T"] --> M["Tương tác M"] --> Y["Kết quả Y"]
    T --> Y
    U["Động lực U (chưa đo)"] --> M
    U --> Y
```

Có hai vấn đề **cùng lúc**:

1. `M` là **mediator** trên đường `T\to M\to Y`. Điều chỉnh M chặn đường này nếu đang muốn tổng tác động.
2. Trên đường `T\to M\leftarrow U\to Y`, `M` còn là **collider** giữa `T` và `U`. Điều kiện hóa theo M có thể mở đường T–U–Y và tạo thiên lệch cho hệ số T, **ngay cả khi T được ngẫu nhiên hóa**.

Vì vậy **hệ số T sau điều chỉnh M không tự là “tác động trực tiếp nhân quả”**. Muốn phân tích direct/indirect effects cần giả định riêng về **confounding của mediator–outcome**, thời điểm đo, khả năng can thiệp vào mediator và cách xác định direct effect. Khi có confounder mediator–outcome bị ảnh hưởng bởi treatment, các phương pháp đơn giản còn có thể thất bại theo những cách khác.

### 5.4. Phân biệt các loại hiệu ứng

- **Total effect:** `E[Y(1)-Y(0)]` — tất cả đường tác động của treatment.
- **Controlled direct effect** tại mức `m`: `E[Y(1,m)-Y(0,m)]` — so can thiệp T trong khi **đặt mediator về cùng mức m** theo giả định can thiệp có nghĩa.
- **Natural direct/indirect effects:** liên quan những kết quả tiềm năng lồng nhau như `Y(1,M(0))`; nhận diện đòi các giả định **mạnh hơn** (thường được gọi là giả định *cross-world* trong khung truyền thống) và không tự có chỉ nhờ ngẫu nhiên hóa T.
- **Interventional (in)direct effects:** có thể là lựa chọn khác cho một số bài toán, nhưng vẫn cần một định nghĩa can thiệp/phân phối mediator và điều kiện nhận diện rõ.

Một biến vừa có thể là **mediator trên đường này** vừa là **collider trên đường khác**. Câu trả lời không nằm ở việc đặt một nhãn duy nhất cho cột `M`, mà nằm ở **những đường nào đang mở/bị chặn khi ta điều chỉnh**.

## 6. Ví dụ 3 — Collider: chọn những người truy cập trợ giúp tạo ra hiệu ứng giả

Ví dụ này **hoàn toàn độc lập** với hai bộ dữ liệu trước. Giả sử có **400 người dùng**, với:

- `T`: gán ngẫu nhiên thông báo mới, 0/1;
- `U`: nhu cầu đặt chỗ khẩn cấp, 0/1, **độc lập với T trong thiết kế giả định**;
- `S`: có truy cập trang trợ giúp sau khi gán, 0/1;
- `Y`: có chuyển đổi, 0/1.

**Quy tắc minh họa**: Người dùng truy cập trang trợ giúp (`S=1`) nếu **được gán T=1 hoặc có nhu cầu khẩn cấp U=1**. Kết quả chuyển đổi chỉ phụ thuộc nhu cầu khẩn cấp: ở mỗi tổ hợp T×U, người U=1 chuyển đổi **80%**, U=0 chuyển đổi **20%**. Ta cố ý dựng mô hình **T không có tác động nào lên Y**.

| T | U | Người dùng | Truy cập trợ giúp S | Chuyển đổi | Tỷ lệ chuyển đổi |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 100 | **0** | 20 | 20% |
| 0 | 1 | 100 | **1** | 80 | 80% |
| 1 | 0 | 100 | **1** | 20 | 20% |
| 1 | 1 | 100 | **1** | 80 | 80% |
| **Tổng** | | **400** | | **200** | **50%** |

**Lưu ý:** Mỗi hàng là một nhóm tổng hợp **100 người**, không phải 1 người hoặc một bản ghi giao dịch. Tỷ lệ phải tính bằng **tổng converted / tổng users**, không lấy trung bình không trọng số trên các hàng nếu cỡ nhóm khác nhau.

DAG giả định:

```mermaid
flowchart LR
    T["Gán mới T"] --> S["Truy cập trợ giúp S"]
    U["Khẩn cấp U"] --> S
    U --> Y["Chuyển đổi Y"]
```

Không có mũi tên `T\to Y`: theo **quy tắc dựng dữ liệu này**, treatment không ảnh hưởng chuyển đổi. `T` và `U` độc lập trước khi chọn mẫu.

### 6.1. Phân tích toàn bộ người được gán

Trong toàn bộ 400 người:

\[
P(Y=1\mid T=0)=\frac{20+80}{100+100}
=\boxed{50\%},
\]

\[
P(Y=1\mid T=1)=\frac{20+80}{100+100}
=\boxed{50\%}.
\]

Chênh lệch theo treatment:

\[
\widehat{\Delta}_{all}=50\%-50\%
=\boxed{0\ \text{điểm phần trăm}}.
\]

Kết quả phù hợp với quy tắc tạo dữ liệu **không có tác động của T lên Y**.

### 6.2. Chỉ phân tích người đã truy cập trang trợ giúp

Nếu truy vấn lọc `WHERE visited_help=1`, ta giữ:

- Nhóm control `T=0`: **chỉ** người khẩn cấp U=1, có **80/100 = 80%** chuyển đổi.
- Nhóm treatment `T=1`: cả người U=0 và U=1, có **(20+80)/(100+100)=50%** chuyển đổi.

Kết quả trong mẫu **đã chọn**:

\[
\widehat{\Delta}_{S=1}
=50\%-80\%
=\boxed{-30\ \text{điểm phần trăm}}.
\]

Từ hiệu ứng **0** trên toàn bộ người được gán, phép lọc theo `S` tạo ra **liên hệ quan sát −30 điểm phần trăm**. Số âm này **không phải tác động có hại của thông báo**; nó được sinh ra do **selection on a collider**.

### 6.3. Tại sao conditioning S tạo liên hệ T–U?

Trước lọc, do phân bổ giả định:

\[
P(U=1\mid T=0)=P(U=1\mid T=1)=0{,}5.
\]

Sau khi chỉ giữ `S=1`:

\[
P(U=1\mid T=0,S=1)=\frac{100}{100}=\boxed{1},
\]

\[
P(U=1\mid T=1,S=1)=\frac{100}{200}=\boxed{0{,}5}.
\]

Những người **control nhưng vẫn vào trợ giúp** buộc phải khẩn cấp; còn ở treatment, **chỉ cần có thông báo cũng có thể vào trợ giúp**, kể cả khi không khẩn cấp. Nhóm control được chọn có nhu cầu cao hơn, nên chuyển đổi cao hơn.

Đây là cơ chế **explaining away**: khi đã biết sự kiện `S=1` xảy ra, biết một nguyên nhân `T=1` làm ta bớt cần nguyên nhân còn lại `U=1` để giải thích `S`. Sự phụ thuộc giữa T và U sau điều kiện hóa tạo đường sai:

\[
T\to S\leftarrow U\to Y
\quad \text{(mở khi điều kiện hóa theo }S\text{)}.
\]

### 6.4. Những điều kiện hóa tương đương cần cảnh giác

Không chỉ `filter(S==1)` mới gây vấn đề. Các hành vi sau có thể điều kiện hóa theo S hoặc hậu quả của S:

- Chỉ lấy **người đã mở ứng dụng** sau khi nhận thông báo.
- Chỉ phân tích **người có sự kiện logging đầy đủ** nếu logging phụ thuộc cả treatment và xu hướng chuyển đổi.
- Chỉ tính “hiệu quả với người đã click” khi **click bị treatment tác động** và nhu cầu nền cũng tác động click.
- Đưa `visited_help` làm predictor vào hồi quy để “kiểm soát hành vi” khi nó là collider hậu can thiệp.
- Ghép/đối sánh hai nhóm theo **hành vi sau khi được gán**.
- Chỉ đưa vào báo cáo những đơn **đã hoàn tất** nếu xác suất hoàn tất vừa chịu treatment vừa chịu yếu tố nền liên quan outcome mục tiêu.

**Không phải mọi tập con hậu can thiệp đều có collider bias**, nhưng phải kiểm tra DAG và **cơ chế chọn mẫu** trước khi tuyên bố so sánh trong tập con có ý nghĩa nhân quả.

### 6.5. Positivity có thể bị phá sau khi lọc

Trong ví dụ, nếu `S=0` thì tất cả người còn lại đều có `T=0,U=0`. Không có người treatment nào trong tầng `S=0`, nên **không thể trực tiếp so cùng tầng bằng dữ liệu đã quan sát**. Đây là một hình thức thiếu overlap do cách chọn mẫu.

**Không sửa bằng cách nhân thêm bản ghi** hoặc chạy mô hình phức tạp hơn rồi bỏ qua cấu trúc chọn mẫu. Tối thiểu cần quay lại **toàn bộ dân số được gán**, xác định chính xác estimand và cách xử lý người không có outcome.

## 7. Vì sao cùng một biến có thể vừa là mediator, vừa là collider?

Xét lại sơ đồ:

```mermaid
flowchart LR
    T["Treatment T"] --> M["Tương tác M"]
    M --> Y["Outcome Y"]
    U["Động lực U"] --> M
    U --> Y
    T --> Y
```

Nếu quan tâm **tổng tác động T lên Y**:

- `M` thuộc đường **tác động nhân quả** `T\to M\to Y` ⇒ điều chỉnh M có thể làm **mất phần indirect effect**.
- `M` đồng thời là collider trên đường **không nhân quả** `T\to M\leftarrow U\to Y` ⇒ điều chỉnh M có thể **mở đường T–U–Y**.
- Một hồi quy có `M` không chỉ “cắt tác động qua M”, mà có thể cho hệ số T bị lệch do `U`.

**Đây là lý do không thể quyết định bộ biến điều chỉnh bằng mẹo “mọi biến trung gian đều nên điều chỉnh” hoặc “mọi mediator đều tuyệt đối không được dùng”.** Nếu mục tiêu là total effect, ưu tiên không điều kiện hóa mediator. Nếu mục tiêu là direct effect hoặc mediation analysis, phải xác định estimand và các giả định nhận diện mạnh hơn; đôi khi cần g-formula, inverse probability weighting, phương pháp mediation chuyên biệt hoặc thiết kế mới.

## 8. Không phải biến đo trước treatment nào cũng là “biến điều chỉnh an toàn”

Giả sử có một biến `C` đo **trước treatment**, chẳng hạn “được nhân viên đề xuất đưa vào chương trình”:

```mermaid
flowchart LR
    A["Xu hướng tham gia A"] --> T["Nhận treatment T"]
    A --> C["Được đề xuất C"]
    B["Nhu cầu nền B"] --> C
    B --> Y["Outcome Y"]
```

`C` nhận hai mũi tên `A\to C\leftarrow B`, là collider trên đường:

\[
T\leftarrow A\to C\leftarrow B\to Y.
\]

Khi không điều chỉnh C, đường bị chặn tại collider. Khi chỉ phân tích người **được đề xuất**, hoặc thêm C vào một mô hình điều chỉnh, đường có thể mở, làm T và B liên quan sau điều kiện hóa.

**Kết luận:** Thời điểm đo **là thông tin quan trọng nhưng không đủ**. Phải kiểm tra **vì sao biến tồn tại**, biến nào tạo ra nó và đường đi nào được mở/chặn khi điều chỉnh.

Ví dụ còn cho thấy một **collider có thể là biến tiền can thiệp** và việc sàng lọc theo quy tắc ghi danh có thể tạo bias ngay trước khi treatment được triển khai.

## 9. Tiêu chí chọn biến điều chỉnh theo câu hỏi nhân quả

Với mục tiêu **tổng tác động T→Y**, quy trình chọn biến nên đi theo thứ tự:

1. **Chốt câu hỏi:** tác động của *assignment* hay treatment thực nhận? ATE trên nhóm người nào? Kỳ đo bao lâu?
2. **Đặt thời gian đúng:** `W` đo trước T, `M/S` sau T, `Y` cuối kỳ; biến nào có thể ảnh hưởng lẫn nhau?
3. **Vẽ DAG giả định:** hướng mũi tên dựa trên nghiệp vụ, quá trình gán và kiến thức lĩnh vực; không suy DAG chỉ từ tương quan.
4. **Liệt kê mọi backdoor path từ T đến Y**: đường bắt đầu bằng mũi tên **vào T** (ví dụ `T\leftarrow W\to Y`).
5. **Chọn tập biến chặn các backdoor path cần chặn** mà **không điều kiện hóa collider hoặc hậu duệ của collider** trên những đường liên quan.
6. **Không điều chỉnh hậu duệ của T chỉ để tăng `R^2`** nếu cần total effect; đối với direct effect phải dùng quy trình phù hợp.
7. **Kiểm tra overlap/positivity** của T trong các tổ hợp covariate; không có nhóm so sánh phù hợp thì mô hình đang ngoại suy.
8. **Xem confounder chưa đo, lỗi đo và selection**; điều chỉnh những biến quan sát được không chứng minh đã loại hết bias.
9. **Xác định cách ước lượng**: chuẩn hóa/g-computation, propensity score weighting/matching, regression adjustment hoặc phương pháp phù hợp, với uncertainty theo thiết kế.
10. **Thử độ nhạy của giả định** và trình bày giới hạn, không chỉ p-value hay hệ số.

### 9.1. Tập điều chỉnh tối thiểu không phải “mọi biến dự đoán Y”

Trong một DAG đơn giản `T\leftarrow W\to Y`, điều chỉnh `W` có thể là đủ để chặn backdoor đó. Thêm `S` là collider không liên quan có thể **gây hại**, chứ không “an toàn hơn”.

Trong thực tế, bộ biến điều chỉnh hợp lệ có thể **không duy nhất**, hoặc **không tồn tại** nếu có confounder quan trọng chưa đo. Khi đó cần thiết kế khác hoặc nói rõ không đủ cơ sở nhận diện ATE.

### 9.2. Khác nhau giữa mô hình dự báo và mô hình nhân quả

| Mục tiêu dự báo | Mục tiêu suy luận nhân quả |
|---|---|
| Chọn feature có sẵn tại thời điểm dự báo giúp giảm sai số ngoài mẫu. | Chọn covariate theo **DAG, estimand và giả định nhận diện**. |
| Biến hậu can thiệp có thể hữu ích nếu **dự báo sau khi biến ấy đã xuất hiện** và không gây leakage. | Biến hậu can thiệp có thể là mediator/collider, thay đổi hoặc làm lệch total effect. |
| Quan trọng: cross-validation, calibration, drift, khả năng triển khai. | Quan trọng: exchangeability, positivity, consistency, interference, confounding/selection. |
| Feature importance không phải tác động của việc can thiệp vào feature. | Hệ số mô hình không tự là causal effect nếu thiết kế chưa nhận diện. |

**Một mô hình dự báo rất chính xác vẫn có thể là mô hình nhân quả sai.** Một biến collider có khả năng dự báo Y cao trong dữ liệu đã chọn không làm nó trở thành biến điều chỉnh hợp lệ cho causal ATE.

## 10. Python: tái hiện ba tình huống bằng dữ liệu tự chứa

Đoạn mã dùng Python với `pandas`, `NumPy` và `statsmodels`. Ba tập dữ liệu **hoàn toàn độc lập** và có grain khác nhau; phần đầu gồm **bảng số đếm tổng hợp**, phần mediator gồm **8 người dùng riêng biệt**. Không cộng các bộ dữ liệu này vào nhau.

### 10.1. Confounder: so sánh thô và chuẩn hóa theo thị trường

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm

market = pd.DataFrame({
    "market": ["high", "high", "low", "low"],
    "treated": [0, 1, 0, 1],
    "users": [20, 80, 80, 20],
    "converted": [16, 64, 16, 4],
})

assert market["users"].sum() == 200
assert market["converted"].sum() == 100
assert (market["converted"] <= market["users"]).all()

# Đúng vì mỗi dòng là một nhóm số đếm:
# Tỷ lệ = tổng thành công / tổng đủ điều kiện.
raw = market.groupby("treated")[["users", "converted"]].sum()
raw["rate"] = raw["converted"] / raw["users"]

raw_delta = raw.loc[1, "rate"] - raw.loc[0, "rate"]
assert np.isclose(raw.loc[1, "rate"], 0.68)
assert np.isclose(raw.loc[0, "rate"], 0.32)
assert np.isclose(raw_delta, 0.36)

# Điều chỉnh bằng chuẩn hóa trực tiếp tại phân bố market chung.
market["rate"] = market["converted"] / market["users"]
rates = market.pivot(
    index="market", columns="treated", values="rate"
)

market_weight = (
    market.groupby("market")["users"].sum()
    / market["users"].sum()
)

standardized_delta = (
    (rates[1] - rates[0]) * market_weight
).sum()

assert np.isclose(market_weight.loc["high"], 0.5)
assert np.isclose(market_weight.loc["low"], 0.5)
assert np.isclose(rates.loc["high", 1], 0.8)
assert np.isclose(rates.loc["low", 0], 0.2)
assert np.isclose(standardized_delta, 0.0)

print("Chênh lệch thô:", raw_delta)
print("Chênh lệch chuẩn hóa theo market:", standardized_delta)
```

`raw_delta` là **chênh lệch tổng hợp bị ảnh hưởng cơ cấu thị trường**. `standardized_delta` là phép chuẩn hóa theo phân bố market đã chọn; **không tự bảo đảm nhân quả** nếu còn confounding ngoài market hoặc có vấn đề overlap/selection.

### 10.2. Mediator: total association và hệ số có điều kiện

```python
med = pd.DataFrame({
    "user_id": [f"P{i:02d}" for i in range(1, 9)],
    "treated": [0, 0, 0, 0, 1, 1, 1, 1],
    "clicks": [1, 2, 3, 4, 3, 4, 5, 6],
})

# Quy tắc cấu trúc minh họa, không phải công thức được học từ dữ liệu.
med["margin_kvnd"] = (
    10 + 5 * med["treated"] + 3 * med["clicks"]
)
assert med["user_id"].is_unique

group_means = med.groupby("treated")["margin_kvnd"].mean()
unadjusted_difference = group_means.loc[1] - group_means.loc[0]

# Không điều chỉnh mediator.
fit_total = sm.OLS(
    med["margin_kvnd"],
    sm.add_constant(med[["treated"]])
).fit()

# Điều chỉnh hậu can thiệp M.
fit_conditional = sm.OLS(
    med["margin_kvnd"],
    sm.add_constant(med[["treated", "clicks"]])
).fit()

assert np.isclose(group_means.loc[0], 17.5)
assert np.isclose(group_means.loc[1], 28.5)
assert np.isclose(unadjusted_difference, 11.0)
assert np.isclose(fit_total.params["treated"], 11.0)
assert np.isclose(fit_conditional.params["treated"], 5.0)
assert np.isclose(fit_conditional.params["clicks"], 3.0)

print("Chênh lệch tổng quan sát:", unadjusted_difference)
print("Hệ số treatment sau điều chỉnh M:",
      fit_conditional.params["treated"])
```

Dữ liệu này **khớp tuyệt đối** với phương trình `Y=10+5T+3M` do được tạo nhân tạo. **Không dùng p-value, SE hay CI danh nghĩa từ OLS này như bằng chứng thực tế**: không có nhiễu mẫu thực nghiệm; những hệ số 11, 5 và 3 chỉ minh họa **hai câu hỏi khác nhau**.

### 10.3. Collider: đủ mẫu và mẫu chỉ có visited_help = 1

```python
collider = pd.DataFrame({
    "treated": [0, 0, 1, 1],
    "urgent": [0, 1, 0, 1],
    "visited_help": [0, 1, 1, 1],
    "users": [100, 100, 100, 100],
    "converted": [20, 80, 20, 80],
})

assert collider["users"].sum() == 400
assert collider["converted"].sum() == 200

all_groups = collider.groupby("treated")[
    ["users", "converted"]
].sum()
all_groups["rate"] = (
    all_groups["converted"] / all_groups["users"]
)

selected = collider.loc[
    collider["visited_help"] == 1
]
selected_groups = selected.groupby("treated")[
    ["users", "converted"]
].sum()
selected_groups["rate"] = (
    selected_groups["converted"] / selected_groups["users"]
)

delta_all = (
    all_groups.loc[1, "rate"] - all_groups.loc[0, "rate"]
)
delta_selected = (
    selected_groups.loc[1, "rate"]
    - selected_groups.loc[0, "rate"]
)

assert np.isclose(all_groups.loc[0, "rate"], 0.5)
assert np.isclose(all_groups.loc[1, "rate"], 0.5)
assert np.isclose(delta_all, 0.0)
assert np.isclose(selected_groups.loc[0, "rate"], 0.8)
assert np.isclose(selected_groups.loc[1, "rate"], 0.5)
assert np.isclose(delta_selected, -0.3)

print("Chênh lệch toàn mẫu:", delta_all)
print("Chênh lệch khi chọn visited_help=1:", delta_selected)
```

Chính thao tác **chọn người đã tương tác** tạo ra chênh lệch giả **−30 điểm phần trăm**. Tính đúng công thức không giúp loại được thiên lệch nếu đầu vào đã chọn theo một collider.

## 11. R: tái hiện số học bằng các bảng riêng biệt

Tương tự Python, mã R chỉ dùng dữ liệu tự dựng. Bảng market và collider là **bảng nhóm số đếm**, còn bộ mediator là **bảng người dùng**.

```r
# A. Confounder: thị trường cao/thấp.
market <- data.frame(
  market = c("high", "high", "low", "low"),
  treated = c(0L, 1L, 0L, 1L),
  users = c(20L, 80L, 80L, 20L),
  converted = c(16L, 64L, 16L, 4L)
)

raw <- aggregate(
  cbind(users, converted) ~ treated,
  data = market,
  FUN = sum
)
raw$rate <- raw$converted / raw$users
raw_delta <- raw$rate[raw$treated == 1] -
  raw$rate[raw$treated == 0]

market$rate <- market$converted / market$users
by_market <- split(market, market$market)
weights <- vapply(
  by_market,
  function(z) sum(z$users) / sum(market$users),
  numeric(1)
)
stratum_differences <- vapply(
  by_market,
  function(z) {
    z$rate[z$treated == 1] - z$rate[z$treated == 0]
  },
  numeric(1)
)
standardized_delta <- sum(weights * stratum_differences)

stopifnot(
  isTRUE(all.equal(as.numeric(raw_delta), 0.36)),
  isTRUE(all.equal(standardized_delta, 0))
)
print(c(raw = raw_delta, standardized = standardized_delta))

# B. Mediator: 8 người, Y = 10 + 5T + 3M.
med <- data.frame(
  user_id = sprintf("P%02d", 1:8),
  treated = rep(0:1, each = 4),
  clicks = c(1:4, 3:6)
)
med$margin_kvnd <- 10 + 5 * med$treated + 3 * med$clicks

fit_total <- lm(margin_kvnd ~ treated, data = med)
fit_conditional <- lm(margin_kvnd ~ treated + clicks, data = med)

stopifnot(
  isTRUE(all.equal(unname(coef(fit_total)[["treated"]]), 11)),
  isTRUE(all.equal(unname(coef(fit_conditional)[["treated"]]), 5)),
  isTRUE(all.equal(unname(coef(fit_conditional)[["clicks"]]), 3))
)

print(coef(fit_total))
print(coef(fit_conditional))

# C. Collider: 400 người tổng hợp thành 4 tổ hợp T x U.
collider <- data.frame(
  treated = c(0L, 0L, 1L, 1L),
  urgent = c(0L, 1L, 0L, 1L),
  visited_help = c(0L, 1L, 1L, 1L),
  users = rep(100L, 4),
  converted = c(20L, 80L, 20L, 80L)
)

all_rates <- aggregate(
  cbind(users, converted) ~ treated,
  data = collider,
  FUN = sum
)
all_rates$rate <- all_rates$converted / all_rates$users

engaged_rates <- aggregate(
  cbind(users, converted) ~ treated,
  data = subset(collider, visited_help == 1),
  FUN = sum
)
engaged_rates$rate <- (
  engaged_rates$converted / engaged_rates$users
)

delta_all <- all_rates$rate[all_rates$treated == 1] -
  all_rates$rate[all_rates$treated == 0]
delta_engaged <- engaged_rates$rate[engaged_rates$treated == 1] -
  engaged_rates$rate[engaged_rates$treated == 0]

stopifnot(
  isTRUE(all.equal(as.numeric(delta_all), 0)),
  isTRUE(all.equal(as.numeric(delta_engaged), -0.30))
)
print(c(full_sample = delta_all, selected_on_collider = delta_engaged))
```

**Khi Python và R cho kết quả khác**, cần kiểm tra: đơn vị quan sát, mẫu số và tử số của từng nhóm, cách lọc `S`, kiểu dữ liệu, quy tắc xử lý `NA` và thứ tự control/treatment. Các `assert`/`stopifnot` kiểm tra **số học minh họa**, không xác minh các DAG là quan hệ nhân quả có thật.

## 12. Tiềm năng kết quả, nhận diện và giới hạn của “điều chỉnh hồi quy”

### 12.1. Từ liên hệ đến tác động nhân quả

Với treatment nhị phân:

\[
ATE=E[Y(1)-Y(0)].
\]

Từ dữ liệu quan sát, ta không thể đồng thời nhìn `Y(1)` và `Y(0)` ở cùng người. Một hướng nhận diện thông dụng là **conditional exchangeability** theo một tập biến tiền can thiệp `W`:

\[
\{Y(1),Y(0)\}\perp T\mid W.
\]

Kết hợp với:

- **Consistency:** kết quả quan sát tương ứng với treatment/phiên bản được định nghĩa rõ, thực sự nhận theo cách đo.
- **Positivity:** trong các tầng `W` của quần thể đích, xác suất nhận mỗi nhóm cần có khả năng lớn hơn 0 và nhỏ hơn 1 để so sánh.
- **Không interference** theo giả định/định nghĩa potential outcomes đơn giản (hoặc mô hình hóa interference riêng).
- **Đo đúng và đủ:** không chọn lọc outcome phụ thuộc T/Y theo cách chưa được xử lý.

Khi các điều kiện nhận diện thích hợp, công thức chuẩn hóa dạng:

\[
ATE=
E_W\left[
E(Y\mid T=1,W)-E(Y\mid T=0,W)
\right]
\]

có thể dùng để xây ước lượng. Nhưng `W` phải là **tập điều chỉnh hợp lệ theo DAG**. Chỉ đưa tất cả cột quan sát được vào hồi quy **không chứng minh** conditional exchangeability.

### 12.2. Chọn mẫu sau can thiệp có thể phá ngẫu nhiên hóa ban đầu

Ngay cả khi `T` được randomize, so sánh trên tập `S=1` sẽ không còn được bảo vệ bởi ngẫu nhiên hóa nếu `S` chịu ảnh hưởng của T **và** của yếu tố nền liên quan Y.

Khi một báo cáo ghi “randomized A/B test” nhưng sau đó lọc “only active users”, cần hỏi:

> “Active được xác định **trước hay sau gán**? Có chịu ảnh hưởng của treatment không? Có nguyên nhân chung với outcome không?”

Nếu có, mẫu đã chọn có thể gặp **collider/selection bias**. Giữ nhóm theo **assignment ban đầu** và đo outcome theo cửa sổ đã đăng ký thường là điểm khởi đầu phù hợp cho ITT; với thiếu outcome do logging/attrition, vẫn cần phương pháp missing data và kiểm tra độ nhạy.

### 12.3. Sai sót thường gặp khi điều chỉnh bằng hồi quy

Giả sử mô hình quan sát:

```text
converted ~ treatment + market + clicks + visited_help
```

- Điều chỉnh `market` có thể hữu ích nếu nó là confounder **tiền can thiệp** trong nghiên cứu quan sát và cần thiết để chặn backdoor.
- Điều chỉnh `clicks` hậu treatment có thể chặn một đường mediated, hoặc mở đường qua collider nếu nhu cầu nền tác động cả clicks và chuyển đổi.
- Điều chỉnh `visited_help` cũng có thể mở collider, như ví dụ 400 người.
- Nếu mục tiêu chỉ là dự báo conversion sau khi người dùng đã click, mô hình có thể dùng `clicks` theo **một mục đích khác** — nhưng hệ số treatment khi đó **không tự là total causal effect**.

**Tăng `R^2`, AUC hoặc giảm loss không làm một tập điều chỉnh nhân quả sai trở thành đúng.**

## 13. Khi nào có thể và không thể phân tích mediator?

Việc phân tích trung gian có thể hữu ích nếu câu hỏi kinh doanh là:

> “Thông báo mới ảnh hưởng chuyển đổi **thông qua việc tăng tương tác hướng dẫn** bao nhiêu, và còn phần nào không qua kênh đó?”

Nhưng không đủ nếu chỉ chạy:

```text
M ~ treatment
Y ~ treatment + M
```

rồi gọi hệ số treatment trong phương trình thứ hai là **tác động trực tiếp đã được nhận diện**.

### 13.1. Những điều phải xác minh

- `M` được đo **sau T nhưng trước Y**, với định nghĩa và cửa sổ không chồng lấn gây đảo ngược thời gian.
- Có **confounder M–Y chưa đo** không (ví dụ động lực mua, khả năng thanh toán, người hỗ trợ)? Randomize T **không randomize M**.
- Có confounder M–Y **do chính T gây ra** không? Nếu có, phương pháp natural effect tiêu chuẩn có thể không còn nhận diện được bằng các giả định đơn giản.
- Có treatment–mediator interaction không? Nếu có, một hệ số cố định cho direct effect có thể sai hoặc phụ thuộc mức `m`.
- Có vấn đề đo lường/selection của M không (chỉ ghi log người đã tương tác)?
- “Đặt mediator về m lượt click” có phải một **can thiệp có ý nghĩa và khả thi** trong sản phẩm thật không?

Nếu điều kiện không đủ, nên báo **total effect** có độ tin cậy theo thiết kế thử nghiệm và coi các phân tích kênh trung gian là **khám phá**, hoặc thiết kế nghiên cứu mới.

### 13.2. Mediator không phải lý do loại mọi biến hậu can thiệp khỏi mọi phân tích

Từ quan điểm **total effect**, nhiều biến sau T là bad controls. Nhưng một số estimand đặc biệt — direct effect, hiệu ứng qua kênh, hiệu ứng can thiệp lên mediator — **đòi nghiên cứu cấu trúc hậu can thiệp**. Điều quan trọng là **không lén đổi estimand** và không dùng một hồi quy naïve như thể ngẫu nhiên hóa T đã nhận diện mọi hiệu ứng trung gian.

## 14. Collider bias trong dữ liệu ứng dụng cho thuê

Một số ví dụ nghiệp vụ thường gặp:

| Biến bị dùng để lọc/điều chỉnh | Hai hoặc nhiều nguyên nhân tiềm năng | Nguy cơ |
|---|---|---|
| **Chỉ đơn đã hoàn tất** | Thiết kế mới tác động hoàn tất; nhu cầu nền cũng tác động hoàn tất | So thời gian/doanh thu trên đơn hoàn tất có thể tạo selection bias khi suy cho toàn bộ yêu cầu. |
| **Người có tương tác trợ giúp** | Treatment làm tăng click; người khẩn cấp cũng click | Tạo liên hệ giữa treatment và mức khẩn cấp sau chọn, như ví dụ mục 6. |
| **Người được nhân viên hỗ trợ** | Sản phẩm gây nhu cầu hỗ trợ; trường hợp khó cũng cần hỗ trợ | So chỉ khách được hỗ trợ có thể sai về tác động tổng. |
| **Người có đánh giá sau giao dịch** | Trải nghiệm và động lực viết review cùng ảnh hưởng việc có review | Chỉ phân tích review có thể lệch phân bố trải nghiệm. |
| **Được duyệt vào chương trình** | Nhu cầu/khả năng chi trả và tiêu chí ưu tiên của nhân viên | Điều kiện hóa theo chấp thuận có thể tạo liên hệ giữa các nguyên nhân. |
| **Có đầy đủ tracking** | Tính năng ảnh hưởng logging; mức hoạt động người dùng ảnh hưởng logging | Complete-case analysis có thể chọn một quần thể khác và thiên lệch hiệu ứng. |

Không khẳng định một biến “chắc chắn là collider” chỉ vì nó liên quan nhiều yếu tố: phải có **hướng mũi tên nhân quả phù hợp** và đường từ T đến Y bị mở khi điều kiện hóa. Dùng DAG để phân tích, rồi kiểm tra thực nghiệm quy trình gán, logging và selection.

## 15. Các lỗi diễn giải phổ biến

| Phát biểu sai hoặc quá mức | Vì sao không đúng? | Cách sửa |
|---|---|---|
| “Thêm càng nhiều biến thì ước lượng nhân quả càng chính xác.” | Có thể điều chỉnh mediator/collider, tăng bias hoặc đổi estimand. | Chọn tập điều chỉnh theo DAG và mục tiêu nhân quả. |
| “Biến nào liên quan cả T và Y cũng là confounder.” | Có thể liên quan vì hậu quả của T, lựa chọn mẫu hoặc một collider. | Xác định **hướng nhân quả**, không chỉ tương quan. |
| “Nếu T được randomized, chỉnh mọi thứ sau T cũng an toàn.” | Điều kiện hóa hậu treatment có thể phá tính độc lập sau ngẫu nhiên hóa. | Ưu tiên ITT trên toàn bộ đơn vị gán; phân tích hậu treatment riêng. |
| “Clicks là mediator nên hệ số T sau chỉnh clicks chắc chắn là direct effect.” | Mediator–outcome confounding, collider và tương tác có thể làm hệ số sai. | Xác định CDE/NDE/interventional estimand và giả định nhận diện. |
| “Biến đo trước treatment luôn điều chỉnh được.” | Một biến tiền treatment cũng có thể là collider. | Vẽ DAG gồm nguyên nhân của biến đó. |
| “Lọc người đã hoàn tất giúp hai nhóm so sánh công bằng.” | Hoàn tất có thể do T và mức khẩn cấp cùng ảnh hưởng. | So theo assignment, kiểm tra missingness/selection và estimand. |
| “Sau điều chỉnh hệ số nhỏ hơn, chứng tỏ mô hình bớt bias.” | Có thể vừa chặn mediated effect vừa mở collider path. | So estimand trước và sau, kiểm tra DAG. |
| “P-value nhỏ chứng minh tác động là nhân quả.” | P-value không xử lý confounding, collider, mô hình sai. | Thiết kế nhận diện + CI + độ nhạy. |
| “Propensity score cứ đưa mọi cột vào là ổn.” | Propensity model chứa hậu can thiệp/collider có thể gây bias. | Ưu tiên các biến nền phù hợp DAG và định nghĩa treatment. |
| “Match theo hành vi sau gán giúp cân bằng tốt hơn.” | Cân bằng trên mediator/collider có thể làm mất hiệu ứng hoặc tạo bias. | Match trên covariate nền hợp lệ; không cân bằng vì điểm số đẹp. |
| “VIF thấp, AUC cao nên causal estimate đáng tin.” | Chẩn đoán dự báo/đa cộng tuyến khác tính nhận diện nhân quả. | Kiểm tra confounding, overlap, chọn mẫu và cấu trúc nhân quả. |
| “Chỉ cần so chênh lệch trong từng nhóm S là hết selection bias.” | S có thể là collider, thậm chí tạo tầng không overlap. | Không điều kiện hóa S tùy tiện; xem thiết kế và quần thể gốc. |
| “Mediation luôn phân rã thành hệ số trực tiếp + gián tiếp.” | Chỉ đúng trong các mô hình/định nghĩa và giả định cụ thể. | Chọn estimand, phương pháp, kiểm tra tương tác và confounding. |
| “Có 100.000 đơn sẽ tự chữa mọi bias.” | Nhiều dữ liệu chọn lọc có thể cho **CI hẹp quanh một estimand sai**. | Cải thiện thiết kế và độ đầy đủ; báo giới hạn. |

## 16. Quy trình thực hành từ DAG tới khuyến nghị

```mermaid
flowchart TD
    A["Quyết định kinh doanh"] --> B["Chốt treatment, outcome, quần thể và ATE/ITT/direct effect"]
    B --> C["Sơ đồ thời gian và DAG giả định"]
    C --> D["Tìm backdoor path, mediator, collider và selection"]
    D --> E{"Mục tiêu là tổng tác động?"}
    E -->|Có| F["Chọn biến nền chặn confounder, tránh mediator/collider"]
    E -->|Không: direct/mediated| G["Định nghĩa estimand và giả định mediation riêng"]
    F --> H["Kiểm tra data grain, assignment, overlap, missingness"]
    G --> H
    H --> I["Ước lượng, CI, độ nhạy, diagnostics"]
    I --> J["Kiểm tra ngưỡng kinh tế, guardrail, giới hạn nhân quả"]
    J --> K["Khuyến nghị và phương án thu thêm bằng chứng"]
```

### Checklist giao báo cáo

1. **Nêu rõ treatment:** *được gán*, *đã nhận* hay *đã tương tác*? Có đổi từ assignment sang hành vi hậu can thiệp mà không nói không?
2. **Nêu estimand:** total effect, ITT, ATT, CDE hay tác động theo kênh nào?
3. **Grain và thời gian:** một người, một đặt chỗ hay nhiều log? W trước T, M/S sau T, Y sau kỳ theo dõi?
4. **DAG:** đã liệt kê biến nền, đường backdoor, mediator, collider, hậu duệ collider và chọn mẫu chưa?
5. **Bộ điều chỉnh:** mỗi biến được đưa vào để **chặn đường nào**, và có nguy cơ **mở đường nào**?
6. **Nguồn dữ liệu:** tracking, tỷ lệ thiếu, đơn chưa hoàn tất, số người loại khỏi mỗi nhóm?
7. **Độc lập/thiết kế:** T có được randomize thực sự không? Có spillover, cụm, thiếu overlap hay sai nhóm gán không?
8. **Đối soát số học:** có phân biệt số dòng với số người? Các tỷ lệ đã cân đúng mẫu số chưa?
9. **Ước lượng:** kích thước hiệu ứng theo **điểm phần trăm/nghìn VND**, CI và mô hình bất định có đúng thiết kế?
10. **Độ nhạy:** confounder chưa đo, sai DAG, định nghĩa outcome, các cách xử lý selection khác nhau ảnh hưởng ra sao?
11. **Quyết định:** hiệu ứng có vượt ngưỡng kinh tế và không vi phạm guardrail không?
12. **Minh bạch:** bài toán nào **chưa được nhận diện**, cần thu thêm biến nền, cải thiện logging hay thiết kế thử nghiệm mới?

### Mẫu báo cáo ngắn về collider

> “Trong bộ số giả định 400 người được gán ngẫu nhiên, tỷ lệ chuyển đổi ở treatment và control **đều 50%**, nên chênh lệch toàn mẫu là **0 điểm phần trăm**. Khi chỉ phân tích người **đã truy cập trợ giúp sau khi gán**, control có **80%** chuyển đổi còn treatment **50%**, cho chênh lệch **−30 điểm phần trăm**. Việc truy cập trợ giúp có thể chịu ảnh hưởng của cả treatment và mức khẩn cấp mua hàng, nên đây là **selection on a collider**, không được diễn giải là tác động có hại của thông báo. Để đánh giá total ITT, cần quay lại tập **mọi người đã được gán**, xác minh logging và cửa sổ theo dõi, rồi phân tích theo thiết kế.”

### Mẫu báo cáo ngắn về mediator

> “Trong ví dụ cấu trúc tám người, chênh lệch tổng quan sát giữa treatment và control là **+11 nghìn VND/người**. Khi điều chỉnh biến **lượt xem hướng dẫn sau can thiệp**, hệ số treatment còn **+5**, nhưng con số đó **không còn đại diện cho toàn bộ đường tác động**; +6 được mô hình giả định đi qua lượt xem. Với dữ liệu thật, không được tự gọi +5 là direct causal effect nếu chưa kiểm tra confounding của mediator–outcome và các giả định nhận diện.”

## 17. Bài tập tự kiểm tra

**Ba bộ dữ liệu số trong bài (thị trường, mediator, collider) độc lập.** Không cộng số người giữa chúng, không giả định một thống kê là bằng chứng từ doanh nghiệp thật. Hãy tự giải trước khi mở đáp án.

**Bài 1 — Nhận diện đường đi.** Với `T\leftarrow W\to Y`, `T\to M\to Y` và `T\to S\leftarrow U\to Y`, cho biết W, M, S lần lượt là gì trên đường tương ứng. Điều kiện hóa biến nào có thể chặn một backdoor path? Biến nào có thể mở đường sai?

**Bài 2 — Simpson's paradox.** Trong ví dụ thị trường cao/thấp, tính tỷ lệ chuyển đổi thô của treatment và control; chênh lệch tuyệt đối bằng bao nhiêu điểm phần trăm?

**Bài 3 — Chuẩn hóa.** Vì sao trong ví dụ thị trường, chênh lệch **trong từng thị trường** bằng 0 nhưng chênh lệch thô là +36 điểm phần trăm? Chuẩn hóa 50/50 cho kết quả bao nhiêu?

**Bài 4 — Bộ biến điều chỉnh.** Nếu W là nguyên nhân chung tiền can thiệp của T và Y, đưa W vào có thể giúp gì? Việc có W trong dữ liệu đã đủ bảo đảm không còn confounding chưa đo hay chưa?

**Bài 5 — Mediator.** Với bảng tám người, tính trung bình Y ở treatment/control và chênh lệch tổng. Nếu M tăng hai lượt do treatment và một lượt M có hệ số +3 trong phương trình cấu trúc, đường gián tiếp bằng bao nhiêu?

**Bài 6 — Đổi estimand.** Trong ví dụ tám người, tại sao hồi quy `Y~T` có hệ số T=11, còn `Y~T+M` có hệ số T=5? Nếu mục tiêu là total effect, có nên báo 5 thay 11 không?

**Bài 7 — Mediator kiêm collider.** Thêm `U\to M` và `U\to Y` vào `T\to M\to Y`. Khi điều chỉnh M, hai vấn đề nhân quả khác nhau có thể xuất hiện là gì?

**Bài 8 — Collider toàn mẫu.** Với 400 người ở mục 6, tính conversion rate khi T=0 và T=1 nếu **không lọc** S. Chênh lệch bằng bao nhiêu?

**Bài 9 — Selection bias.** Nếu chỉ giữ `S=1`, tỷ lệ chuyển đổi của hai nhóm và chênh lệch là bao nhiêu? Vì sao nó **không** chứng minh treatment giảm chuyển đổi?

**Bài 10 — Explaining away.** Sau điều kiện hóa `S=1`, tính `P(U=1\mid T=0,S=1)` và `P(U=1\mid T=1,S=1)` trong bảng minh họa. Tại sao hai giá trị khác nhau?

**Bài 11 — Positivity.** Trong tầng `S=0`, có người treatment nào không? Việc không có người treatment gây khó khăn gì nếu muốn so sánh trong tầng này?

**Bài 12 — Biến trước T.** Một biến được đo trước T nhưng là collider `A\to C\leftarrow B` trên đường `T\leftarrow A\to C\leftarrow B\to Y`. Có nên điều chỉnh C chỉ vì C đo trước T không?

**Bài 13 — A/B thực tế.** Một thử nghiệm randomize theo user, sau đó nhóm phân tích chỉ lấy những người có ít nhất một click sau gán. Hãy nêu **hai câu hỏi** cần kiểm tra trước khi diễn giải chênh lệch chuyển đổi trong tập có click.

**Bài 14 — Phân tích trung gian.** Vì sao randomize T **không đủ** để suy rằng hồi quy `Y~T+M` nhận diện được controlled/natural direct effect? Nêu hai giả định hoặc nguồn nguy cơ.

**Bài 15 — Dự báo và nhân quả.** Một mô hình dự báo chuyển đổi đạt AUC cao khi đưa `visited_help` vào. Tại sao điều đó không làm `visited_help` trở thành biến điều chỉnh an toàn cho ATE của thông báo?

**Bài 16 — Khuyến nghị.** Viết một đoạn ba câu cho người quản lý dùng dữ liệu collider 400 người: kết quả toàn mẫu, kết quả sau lọc và phương án phân tích tiếp.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `W` là **confounder** trên `T\leftarrow W\to Y`; `M` là **mediator** trên `T\to M\to Y`; `S` là **collider** trên `T\to S\leftarrow U\to Y`. Điều chỉnh W có thể chặn backdoor, còn điều chỉnh S có thể mở đường sai.
- **Bài 2:** Treatment `(64+4)/(80+20)=68\%`; control `(16+16)/(20+80)=32\%`; chênh lệch **+36 điểm phần trăm**.
- **Bài 3:** Treatment tập trung vào thị trường nhu cầu cao. Trong từng thị trường tỷ lệ hai nhóm bằng nhau; chuẩn hóa theo trọng số thị trường chung 50/50 cho **0 điểm phần trăm**.
- **Bài 4:** W có thể chặn đường `T\leftarrow W\to Y` nếu DAG và dữ liệu đúng; **không** chứng minh hết confounding chưa đo, selection hoặc sai mô hình.
- **Bài 5:** Control mean `17,5`; treatment mean `28,5`; total difference **11 nghìn VND/người**. Đường qua M trong mô hình giả định `2\times3=6`.
- **Bài 6:** Điều chỉnh M hậu treatment chặn đường T→M→Y và thay đổi mục tiêu; hệ số T=5 là **hệ số có điều kiện** theo M trong ví dụ, không thay tổng chênh lệch 11 khi cần total effect.
- **Bài 7:** (1) **Overadjustment**, loại phần mediated effect; (2) M là collider `T\to M\leftarrow U`, điều chỉnh có thể mở đường `T\leftrightarrow U\to Y`, gây bias ngay cả với T random.
- **Bài 8:** T=0: `(20+80)/(100+100)=50\%`; T=1 cũng **50%**; chênh lệch **0**.
- **Bài 9:** S=1, control **80/100=80%**, treatment **100/200=50%**, chênh lệch **−30 điểm phần trăm**; đây là bias do chọn collider, không phải effect gây hại.
- **Bài 10:** `P(U=1\mid T=0,S=1)=1`; `P(U=1\mid T=1,S=1)=0,5`. Với control, phải khẩn cấp mới vào trợ giúp; với treatment, có thông báo cũng đủ tạo truy cập.
- **Bài 11:** **Không.** S=0 chỉ có T=0, U=0; không có overlap để so outcome giữa hai nhóm trong tầng ấy.
- **Bài 12:** **Không tự động.** C là collider trước treatment; điều chỉnh có thể mở đường liên hệ không nhân quả giữa T và Y.
- **Bài 13:** Click có bị treatment làm thay đổi không? Có nguyên nhân nền của click cũng ảnh hưởng conversion không? Có thiếu outcome/logging theo nhóm không? Chọn tập có click có thể là selection on collider.
- **Bài 14:** Randomize T không randomize M. Cần xem mediator–outcome confounding chưa đo, confounder M–Y do T gây ra, interaction, timing và giả định can thiệp vào M.
- **Bài 15:** AUC cao đo **dự báo**, không phải causal identification; visited_help có thể là collider hậu treatment và làm sai ước lượng ATE khi điều chỉnh.
- **Bài 16:** Ví dụ: “Trên toàn bộ 400 người, treatment và control cùng chuyển đổi **50%**, chênh lệch **0 điểm phần trăm**. Sau khi lọc người truy cập trợ giúp, chênh lệch thành **−30 điểm phần trăm** do lựa chọn theo biến chịu cả treatment và nhu cầu nền tác động. Nên báo ITT theo toàn bộ nhóm được gán, kiểm tra logging/outcome, DAG và độ nhạy thay vì suy treatment gây hại từ tập con.”

</details>

## Ghi nhớ

- **Confounder** là nguyên nhân chung trên backdoor path cần chặn phù hợp; **mediator** là biến trên đường tác động; **collider** có hai mũi tên cùng chĩa vào và có thể **mở đường sai khi bị điều kiện hóa**.
- Biến có thể vừa là **mediator trên một đường** vừa là **collider trên đường khác**. Đừng quyết định “điều chỉnh hay không” chỉ từ tên biến, tương quan, thời điểm đo hoặc p-value.
- Trong ví dụ thị trường, chênh lệch thô **+36 điểm phần trăm** biến thành **0** sau chuẩn hóa theo confounder giả định. Trong ví dụ mediator, điều chỉnh M đổi hệ số treatment từ **11** thành **5** vì đã đổi estimand. Trong ví dụ collider, lọc theo S tạo chênh lệch giả **−30 điểm phần trăm** dù toàn mẫu bằng **0**.
- **Randomize T không bảo vệ suy luận sau khi chọn mẫu theo biến hậu can thiệp**. ITT nên xuất phát từ toàn bộ đơn vị đã gán, với xử lý thiếu outcome minh bạch.
- Để suy luận nhân quả, hãy **chốt estimand, vẽ DAG, xác định tập điều chỉnh hợp lệ, kiểm tra exchangeability/positivity/consistency và selection**, rồi mới tính ước lượng và CI.
- **Mô hình dự báo tốt không tự là mô hình nhân quả tốt**; kết luận và khuyến nghị cần nêu giới hạn, độ bất định, ngưỡng kinh doanh và bước bổ sung bằng chứng.

