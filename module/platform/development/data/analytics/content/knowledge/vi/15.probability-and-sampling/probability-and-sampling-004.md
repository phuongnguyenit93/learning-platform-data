# Population, sample, parameter và statistic

## Mục tiêu học tập

Một dashboard có thể nói “75% khách hàng đặt thuê thành công”, trong khi khi kiểm tra toàn bộ dữ liệu của đúng kỳ, tỷ lệ chỉ là 50%. Hai số này không nhất thiết do công thức sai: **75% có thể được tính từ một mẫu**, còn **50% là tỷ lệ của toàn bộ tổng thể**. Để biến dữ liệu thành khuyến nghị kinh doanh, cần hiểu ta đang mô tả **ai**, đã quan sát **bao nhiêu**, và kết quả là **đại lượng thật của tổng thể** hay **ước lượng từ mẫu**.

Sau bài học, bạn có thể:

1. Phân biệt **population (tổng thể)**, **sample (mẫu)**, **parameter (tham số tổng thể)** và **statistic (thống kê mẫu)**.
2. Xác định đúng **target population**, **sampling frame**, **đơn vị quan sát**, **đơn vị chọn mẫu**, **thời điểm và điều kiện đủ tiêu chuẩn** cho một câu hỏi kinh doanh.
3. Tính tỷ lệ và trung bình của tổng thể, tỷ lệ và trung bình của mẫu; diễn giải **sampling error** mà không nhầm với lỗi dữ liệu hoặc thiên lệch.
4. Nhận diện vai trò của **lấy mẫu xác suất**, **mẫu thuận tiện**, **phân tầng**, **thiên lệch bao phủ**, **không phản hồi** và **trọng số mẫu**.
5. Hiểu vì sao một statistic thay đổi giữa các lần lấy mẫu, và vì sao **mẫu lớn không tự động sửa được mẫu bị lệch**.
6. Thực hành bằng **Python/pandas** và **R**, kiểm tra giá trị kỳ vọng trên một bộ dữ liệu giả định có thể tự đối soát.

Bài học thuộc chương **Xác suất và lấy mẫu** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó khuyến nghị có căn cứ. Chọn đúng tổng thể và mẫu là nền tảng trước khi dùng bất kỳ phương pháp suy luận thống kê nào.

## 1. Bốn khái niệm cốt lõi

### 1.1. Population — tổng thể cần nghiên cứu

**Population (tổng thể thống kê)** là **toàn bộ các đơn vị thỏa định nghĩa nghiên cứu**. Tổng thể không nhất thiết là mọi người trên thị trường; nó có thể là:

- Tất cả **yêu cầu đặt thuê hợp lệ** được gửi từ 01/11 đến 30/11.
- Tất cả **người dùng mới** tại một thị trường trong quý.
- Tất cả **phiên truy cập** được bắt đầu trong một tuần.
- Tất cả **giao dịch thanh toán thành công** thuộc phạm vi đã chốt.
- Một quần thể rộng hơn, mang tính khái niệm, chẳng hạn **các yêu cầu sẽ xuất hiện trong tương lai** nếu điều kiện sản phẩm không thay đổi.

Một tổng thể phải có **đơn vị** và **ranh giới**. “Khách hàng của ứng dụng” là quá mơ hồ để làm mẫu số nếu không xác định khách hàng là người dùng đăng ký, người có hoạt động, người đặt thuê, hay người đủ điều kiện sử dụng dịch vụ.

**Tổng thể hữu hạn** của một kỳ lịch sử khác với **quần thể suy luận rộng hơn**. Nếu biết đầy đủ mọi yêu cầu hợp lệ của tháng 11, ta có thể tính chính xác tỷ lệ cho **tháng 11 đó**. Nhưng số này chưa phải sự thật bất biến của **mọi yêu cầu trong tương lai**.

### 1.2. Sample — phần được quan sát hoặc chọn từ tổng thể

**Sample (mẫu)** là một tập con đơn vị được chọn để đo hoặc phân tích. Một số lý do dùng mẫu:

- Khảo sát mức hài lòng chỉ với một phần khách hàng.
- Đánh giá thủ công chất lượng một phần giao dịch.
- Kiểm toán một phần bản ghi khi chi phí kiểm tra toàn bộ quá cao.
- Ước lượng một chỉ số của tổng thể rất lớn hoặc chưa thể đo đầy đủ.

Nếu tổng thể có `N` đơn vị và mẫu có `n` đơn vị, thường `0 < n \le N`. **Mẫu tốt không chỉ là mẫu có nhiều dòng**: cách chọn quyết định nhóm nào có cơ hội được đưa vào mẫu.

**Điểm phân biệt:** Trong dữ liệu thực, “tất cả những dòng có sẵn trong warehouse” có thể chỉ là **tập đã quan sát**, không phải tổng thể mục tiêu. Nếu một nguồn không ghi nhận người dùng iOS, hoặc chỉ có phản hồi của người tự nguyện làm khảo sát, dữ liệu có sẵn không tự động là mẫu đại diện.

### 1.3. Parameter — đặc trưng của tổng thể

**Parameter (tham số tổng thể)** là một đại lượng mô tả tổng thể đã xác định, ví dụ:

- `P` hoặc `p`: tỷ lệ toàn bộ đơn vị thỏa một điều kiện.
- `\mu`: trung bình của một biến trên toàn bộ tổng thể.
- `\sigma^2`: phương sai tổng thể.
- Tổng số đơn, tổng giá trị đơn hoặc một phân vị của tổng thể.

Với tổng thể hữu hạn và định nghĩa cố định, parameter là **một giá trị xác định**, dù ta **có thể chưa biết** vì chưa quan sát hết các đơn vị. Khi đang lấy mẫu, giá trị parameter **không thay đổi theo mẫu được rút ra**.

Chú ý: không phải mọi nghiên cứu đều dùng ký hiệu `P` cho tỷ lệ; có thể gặp `\pi`, `p_{\mathrm{pop}}` hoặc `\theta`. Quan trọng là phân biệt **đại lượng đích** và **đại lượng ước lượng**.

### 1.4. Statistic — số tính từ mẫu

**Statistic (thống kê mẫu)** là đại lượng được tính từ các đơn vị trong mẫu mà không cần biết giá trị của các đơn vị ngoài mẫu. Ví dụ:

- `\hat p`: tỷ lệ mẫu, thường dùng để ước lượng tỷ lệ tổng thể `p`.
- `\bar x`: trung bình mẫu, thường dùng để ước lượng trung bình tổng thể `\mu`.
- `s^2`: phương sai mẫu, thường dùng trong ước lượng biến thiên.
- Trung vị mẫu, phân vị mẫu, chênh lệch trung bình giữa hai nhóm được lấy mẫu.

**Trước khi chọn mẫu**, statistic là một biến ngẫu nhiên vì những người/dòng được chọn có thể khác nhau. **Sau khi quan sát một mẫu cụ thể**, statistic là một con số tính được, chẳng hạn `\hat p=0{,}75`. Giá trị này không tự động bằng parameter.

### 1.5. Bảng đối chiếu

| Khái niệm | Câu hỏi thực hành | Ví dụ |
|---|---|---|
| **Population** | Ta muốn kết luận về **toàn bộ ai/cái gì**? | 12 yêu cầu thuê đủ tiêu chuẩn trong kỳ giả định. |
| **Sample** | Những đơn vị **nào được chọn** để phân tích? | 4 yêu cầu trong 12 yêu cầu. |
| **Parameter** | Giá trị thật của **toàn bộ 12 yêu cầu** là gì? | Tỷ lệ đặt thuê `p=6/12=50\%`. |
| **Statistic** | Giá trị tính từ **4 yêu cầu được chọn** là gì? | Tỷ lệ mẫu `\hat p=3/4=75\%`. |

Một số sách dùng từ “thống kê” để chỉ toàn bộ ngành **statistics**; trong cụm **sample statistic**, từ này có nghĩa cụ thể là **một hàm tính từ dữ liệu mẫu**.

## 2. Từ câu hỏi kinh doanh đến tổng thể có thể đo

Giả sử bộ phận phân tích muốn trả lời:

> “Tỷ lệ yêu cầu đặt thuê phát sinh trong một kỳ đã chuyển thành đặt thuê hợp lệ trong vòng 7 ngày là bao nhiêu? Thời gian phản hồi đầu tiên trung bình của những yêu cầu đó là bao nhiêu?”

Đây là **dữ liệu giả định để học tập**, không phải dữ liệu thực của một công ty hay sản phẩm.

### 2.1. Đặc tả trước khi lấy mẫu

| Thành phần | Quy ước minh họa |
|---|---|
| **Đơn vị nghiên cứu** | Một `lead_id` tương ứng một yêu cầu thuê hợp lệ, không phải một người dùng hay một phiên. |
| **Tổng thể đích của ví dụ** | Toàn bộ **12 yêu cầu L01–L12** trong một kỳ lịch sử giả định, đã xác nhận đầy đủ nguồn. |
| **Khung lấy mẫu (sampling frame)** | Danh sách 12 `lead_id` duy nhất có thể được chọn. |
| **Biến nhị phân** | `booked_7d=1` nếu yêu cầu dẫn đến ít nhất một đặt thuê hợp lệ trong 7 ngày; ngược lại là 0. |
| **Biến số** | `first_response_minutes`: thời gian đến phản hồi đầu tiên, tính bằng phút, theo định nghĩa nguồn. |
| **Điều kiện đo** | Cả 12 yêu cầu đã được theo dõi đủ 7 ngày và thời gian dữ liệu đến muộn; không thiếu kết quả. |
| **Múi giờ / thời điểm** | Kỳ lịch và cửa sổ kết quả được xác định nhất quán; ở ví dụ không cần tự suy ra ngày từ timestamp. |
| **Quy tắc trùng** | Một `lead_id` chỉ có một dòng trong bảng phân tích cuối cùng. |

Nếu một người có ba yêu cầu thì người đó có thể xuất hiện **ba lần ở tổng thể cấp yêu cầu**. Nếu câu hỏi đổi thành “tỷ lệ **người dùng** có ít nhất một đặt thuê”, cả tử số, mẫu số và cách lấy mẫu đều phải được xác định lại ở **grain người dùng**.

### 2.2. Khung lấy mẫu không phải lúc nào cũng bằng tổng thể

Hãy phân biệt ba lớp:

1. **Target population:** tập đơn vị mà câu hỏi kinh doanh muốn kết luận về.
2. **Sampling frame:** danh sách hoặc cơ chế giúp tiếp cận các đơn vị để lấy mẫu.
3. **Responding/observed sample:** những đơn vị thực sự có dữ liệu hợp lệ sau khi chọn và thu thập.

Ví dụ, target population gồm mọi yêu cầu đủ tiêu chuẩn, nhưng sampling frame lại chỉ có yêu cầu từ một kênh đang bật tracking. Khi đó, **dù chọn ngẫu nhiên hoàn hảo trong frame**, các yêu cầu ngoài frame vẫn không thể được chọn. Đây là **coverage bias (thiên lệch bao phủ)**.

Một bảng warehouse cũng có thể chứa nhiều bản ghi của cùng một yêu cầu do lịch sử trạng thái. Nếu rút mẫu trên **dòng event** thay vì trên `lead_id`, yêu cầu phát sinh nhiều event có thể có cơ hội vào mẫu lớn hơn. Lấy mẫu phải bắt đầu từ đúng **đơn vị**.

## 3. Bộ dữ liệu tổng thể giả định gồm 12 yêu cầu

Bảng sau được biết đầy đủ trong bài học để người học có thể **đối soát cả tham số tổng thể lẫn thống kê mẫu**. Trong công việc thực tế, ta thường chỉ quan sát được mẫu và **không biết parameter**.

| lead_id | Kênh | booked_7d | first_response_minutes |
|---|---|---:|---:|
| L01 | organic | 1 | 10 |
| L02 | paid | 0 | 20 |
| L03 | organic | 1 | 15 |
| L04 | paid | 0 | 25 |
| L05 | paid | 1 | 12 |
| L06 | paid | 0 | 30 |
| L07 | paid | 1 | 14 |
| L08 | paid | 0 | 18 |
| L09 | organic | 1 | 16 |
| L10 | paid | 0 | 26 |
| L11 | organic | 1 | 13 |
| L12 | paid | 0 | 21 |

Các ràng buộc của bộ dữ liệu:

- `N=12`, `lead_id` duy nhất.
- Có **6 yêu cầu `booked_7d=1`**: L01, L03, L05, L07, L09, L11.
- Có **6 yêu cầu không đặt thuê**.
- Kênh `organic` có **4 yêu cầu**, cả 4 đặt thuê; kênh `paid` có **8 yêu cầu**, trong đó **2 đặt thuê**.
- Tổng thời gian phản hồi đầu tiên trên 12 yêu cầu là **220 phút**; không có giá trị bị thiếu trong bộ minh họa.

Số liệu được chọn để có thể nhìn rõ sai số lấy mẫu và sự khác biệt thành phần mẫu. Kênh `organic` chuyển đổi 100% trong 4 dòng **không có nghĩa một kênh thực tế luôn chuyển đổi 100%**; đây chỉ là cấu trúc của dữ liệu giả định.

### 3.1. Parameter: tỷ lệ đặt thuê thật của tổng thể hữu hạn

Với `y_i\in\{0,1\}` là kết quả của yêu cầu thứ `i`:

\[
p=\frac{1}{N}\sum_{i=1}^{N}y_i
=\frac{6}{12}=0{,}50=50\%.
\]

**Cách diễn giải:** Trong **toàn bộ 12 yêu cầu của tổng thể đã định nghĩa**, 50% dẫn đến ít nhất một đặt thuê hợp lệ trong 7 ngày.

Không cần ước lượng từ mẫu để biết `p` **trong bài thực hành**, vì bảng tổng thể đã được công bố. Ngoài thực tế, nếu chỉ có thể kiểm tra thủ công một phần yêu cầu, `p` có thể là đại lượng cần ước lượng.

### 3.2. Parameter: trung bình phản hồi của tổng thể

Gọi `x_i` là số phút phản hồi đầu tiên của yêu cầu `i`. Trung bình tổng thể:

\[
\mu=\frac{1}{N}\sum_{i=1}^{N}x_i
=\frac{220}{12}
\approx18{,}33\text{ phút}.
\]

**Không nhầm** trung bình phản hồi của **12 yêu cầu** với trung bình chỉ trong các yêu cầu **đã đặt thuê**. Hai tập có mẫu số khác nhau và trả lời câu hỏi khác nhau.

### 3.3. Phương sai tổng thể (mở rộng)

Phương sai tổng thể của `x` khi toàn bộ `N` giá trị đã biết:

\[
\sigma^2
=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2.
\]

Với bảng đã cho, `\sum x_i^2=4456` và `\mu=220/12`:

\[
\sigma^2
=\frac{4456}{12}-\left(\frac{220}{12}\right)^2
=\frac{317}{9}\approx35{,}22\text{ phút}^2.
\]

Phương sai có đơn vị **phút bình phương**; độ lệch chuẩn tổng thể `\sigma=\sqrt{\sigma^2}\approx5{,}93` phút. Công thức chia `N` này **khác** công thức ước lượng phương sai từ mẫu thường chia `n-1`.

## 4. Một mẫu gồm 4 yêu cầu và các statistic tương ứng

Giả sử một cuộc kiểm tra lấy ra **4 yêu cầu L01, L05, L07, L10**. Ta dùng kết quả này như **một mẫu minh họa**; để kết luận thống kê mẫu có thuộc tính của **simple random sample** hay không, phải biết **quy trình chọn thực tế**, không chỉ biết bốn ID cuối cùng.

| lead_id trong mẫu | Kênh | booked_7d | first_response_minutes |
|---|---|---:|---:|
| L01 | organic | 1 | 10 |
| L05 | paid | 1 | 12 |
| L07 | paid | 1 | 14 |
| L10 | paid | 0 | 26 |
| **Mẫu** | **4 yêu cầu** | **3 đặt thuê** | **Tổng 62 phút** |

### 4.1. Statistic: tỷ lệ mẫu

\[
\hat p
=\frac{\text{số yêu cầu đặt thuê trong mẫu}}{n}
=\frac{3}{4}=0{,}75=75\%.
\]

Tỷ lệ mẫu **cao hơn 25 điểm phần trăm** so với tỷ lệ thật của tổng thể:

\[
\hat p-p=0{,}75-0{,}50
=+0{,}25.
\]

Đây là **sai số của lần lấy mẫu cụ thể** (`sampling error`) nếu mẫu thực sự được rút ngẫu nhiên theo một thiết kế hợp lệ. Khi nói “+25 điểm phần trăm”, cần phân biệt với “+25% tương đối”: `75\%` cao hơn `50\%` **50% tương đối** vì `(75-50)/50=50\%`.

**Không có lỗi tính toán:** `3/4=75\%` và `6/12=50\%` đều đúng với các tập đơn vị tương ứng. Sai lầm sẽ xảy ra nếu dùng `75\%` để khẳng định chắc chắn tỷ lệ của **cả 12 yêu cầu**.

### 4.2. Statistic: trung bình mẫu

\[
\bar x=\frac{10+12+14+26}{4}
=\frac{62}{4}=15{,}5\text{ phút}.
\]

So với trung bình tổng thể `\mu\approx18{,}33` phút:

\[
\bar x-\mu
=15{,}5-\frac{220}{12}
\approx-2{,}83\text{ phút}.
\]

Mẫu này có thời gian phản hồi trung bình **thấp hơn** tổng thể. Điều này không chứng minh mọi mẫu bốn yêu cầu đều thấp hơn; một mẫu khác có thể cho `\bar x` cao hơn `\mu`.

### 4.3. Statistic: phương sai mẫu

Khi ước lượng độ phân tán của tổng thể từ một mẫu ngẫu nhiên đơn giản, ta thường dùng phương sai mẫu:

\[
s^2=\frac{\sum_{i\in s}(x_i-\bar x)^2}{n-1}.
\]

Với `x=(10,12,14,26)` và `\bar x=15{,}5`:

\[
\sum(x_i-\bar x)^2
=30{,}25+12{,}25+2{,}25+110{,}25=155,
\]

\[
s^2=\frac{155}{3}
\approx51{,}67\text{ phút}^2.
\]

**Vì sao chia `n-1`?** Khi dữ liệu là mẫu ngẫu nhiên độc lập/thiết kế phù hợp, dùng `n-1` cho ước lượng phương sai là điều chỉnh quen thuộc nhằm tránh thiên lệch theo nghĩa kỳ vọng trong nhiều thiết lập. Không có nghĩa phương sai của mọi mẫu sẽ bằng phương sai tổng thể. Ở ví dụ, `s^2\approx51{,}67` và `\sigma^2\approx35{,}22` khác nhau.

### 4.4. Bảng tổng kết số đích và số ước lượng

| Đại lượng | Tổng thể 12 yêu cầu (parameter) | Mẫu 4 yêu cầu (statistic) | Sai khác của mẫu |
|---|---:|---:|---:|
| Số đơn vị | `N=12` | `n=4` | Không phải đại lượng cùng loại |
| Tỷ lệ đặt thuê 7 ngày | `p=50\%` | `\hat p=75\%` | **+25 điểm phần trăm** |
| Thời gian phản hồi trung bình | `\mu=18{,}33` phút | `\bar x=15{,}5` phút | **−2,83 phút** |
| Phương sai thời gian phản hồi | `\sigma^2\approx35{,}22` phút² | `s^2\approx51{,}67` phút² | Khác nhau; không kết luận mẫu “sai” |

## 5. Statistic có phân phối lấy mẫu, parameter thì không đổi theo lần rút mẫu

Hãy tưởng tượng rút lại **bốn yêu cầu từ cùng 12 yêu cầu**, mỗi lần rút độc lập với lần trước, không lặp ID trong một mẫu. Kết quả thống kê của mỗi lần rút có thể khác nhau:

- Một mẫu có 1 đơn đặt thuê → `\hat p=1/4=25\%`.
- Một mẫu có 2 đơn đặt thuê → `\hat p=2/4=50\%`.
- Mẫu minh họa có 3 đơn đặt thuê → `\hat p=3/4=75\%`.
- Một mẫu có cả 4 đơn đặt thuê → `\hat p=100\%`.

**Parameter `p=50\%` vẫn không đổi**, bởi tổng thể 12 yêu cầu không đổi. Chính **statistic `\hat p` thay đổi** theo cách chọn mẫu.

### 5.1. Lấy mẫu ngẫu nhiên đơn giản không hoàn lại

**Simple random sampling without replacement (SRSWOR)** là thiết kế trong đó mọi tập gồm `n` đơn vị phân biệt từ `N` đơn vị có **xác suất được chọn như nhau**. Trong một lần rút, một `lead_id` không được xuất hiện hai lần.

Với `N=12` và `n=4`, số mẫu có thể rút:

\[
\binom{12}{4}=495.
\]

Vì tổng thể có đúng **6 thành công và 6 thất bại**, số thành công `K` trong mẫu bốn yêu cầu tuân theo **phân phối siêu bội (hypergeometric)**:

\[
P(K=k)
=\frac{\binom{6}{k}\binom{6}{4-k}}
{\binom{12}{4}},
\quad k=0,1,2,3,4.
\]

| Số thành công `k` trong mẫu | Tỷ lệ mẫu `k/4` | Số mẫu có thể tạo ra | Xác suất của mỗi mức |
|---|---:|---:|---:|
| 0 | 0% | 15 | 15/495 = **3,03%** |
| 1 | 25% | 120 | 120/495 = **24,24%** |
| 2 | 50% | 225 | 225/495 = **45,45%** |
| 3 | 75% | 120 | 120/495 = **24,24%** |
| 4 | 100% | 15 | 15/495 = **3,03%** |
| **Tổng** | — | **495** | **100%** |

Mẫu có `\hat p=75\%` như ví dụ **hoàn toàn có thể xuất hiện trong thiết kế lấy mẫu ngẫu nhiên**. Tỷ lệ `75\%` không tự chứng minh mẫu bị chọn sai; nó cũng **không chứng minh mẫu đại diện hoàn hảo**.

### 5.2. Kỳ vọng và độ biến động của statistic

Với SRSWOR, tỷ lệ mẫu là ước lượng **không chệch theo thiết kế** đối với tỷ lệ của tổng thể hữu hạn:

\[
E_{\text{lấy mẫu}}[\hat p]=p=0{,}50.
\]

Điều đó có nghĩa **trung bình qua tất cả các lần rút mẫu giả định** bằng 50%, **không** có nghĩa mỗi mẫu riêng lẻ phải bằng 50%.

Với biến nhị phân và `N=12,n=4,p=0{,}5`, phương sai thực của tỷ lệ mẫu theo thiết kế:

\[
\operatorname{Var}(\hat p)
=\frac{N-n}{N-1}\frac{p(1-p)}{n}
=\frac{8}{11}\cdot\frac{0{,}25}{4}
=\frac{1}{22}\approx0{,}04545.
\]

Độ lệch chuẩn phân phối lấy mẫu `\sqrt{1/22}\approx0{,}2132`, tức khoảng **21,32 điểm phần trăm**. Vì `N` nhỏ và ta biết toàn bộ tổng thể giả định, đây là **giá trị lý thuyết có thể đối soát**, không phải khoảng sai số cố định cho mọi lần rút.

### 5.3. Ước lượng sai số chuẩn khi chỉ có một mẫu

Trong thực tế thường không biết `p`. Với mẫu SRSWOR, có thể dùng:

\[
\widehat{\operatorname{SE}}(\hat p)
=\sqrt{
\left(1-\frac{n}{N}\right)\frac{s_y^2}{n}
},
\]

với `s_y^2` là **phương sai mẫu** của biến 0/1, chia `n-1`. Ở mẫu minh họa `y=(1,1,1,0)`:

\[
s_y^2
=\frac{(1-0{,}75)^2+(1-0{,}75)^2
+(1-0{,}75)^2+(0-0{,}75)^2}{3}
=0{,}25.
\]

Do đó:

\[
\widehat{\operatorname{SE}}(\hat p)
=\sqrt{\left(1-\frac4{12}\right)\frac{0{,}25}{4}}
=\sqrt{\frac{1}{24}}\approx0{,}2041.
\]

Số **20,41 điểm phần trăm** là **ước lượng sai số chuẩn theo giả định thiết kế**, khác với **sai số thực `+25` điểm phần trăm** của lần rút cụ thể. Nó cũng khác với **độ lệch chuẩn lý thuyết `21,32` điểm phần trăm** đã tính khi biết toàn bộ tổng thể.

Với **`n=4` rất nhỏ**, không nên tự lấy `\hat p\pm1{,}96\,\widehat{\operatorname{SE}}` rồi tuyên bố đó là một khoảng tin cậy chuẩn đáng tin. Khi cần khoảng tin cậy cho mẫu nhỏ, phải chọn phương pháp phù hợp với biến nhị phân, thiết kế lấy mẫu và tổng thể hữu hạn; nêu rõ giả định.

## 6. Sampling error khác sampling bias và lỗi đo lường

### 6.1. Sampling error — sai khác do chọn một phần tổng thể

**Sampling error (sai số lấy mẫu)** phát sinh vì mẫu chỉ gồm một phần tổng thể. Ngay cả khi quy trình chọn **ngẫu nhiên và đúng**, `\hat p` có thể khác `p`.

Ở ví dụ, `+25` điểm phần trăm là sai khác của **một mẫu** so với parameter đã biết. Khi rút mẫu khác, sai khác có thể có dấu và độ lớn khác.

### 6.2. Selection/coverage bias — đối tượng được chọn không đúng phạm vi

Giả sử người phân tích **chỉ lấy bốn yêu cầu organic** vì đó là những bản ghi dễ tìm nhất: L01, L03, L09, L11. Cả bốn đều có `booked_7d=1`:

\[
\hat p_{\text{organic-only}}=\frac4{4}=100\%.
\]

Nhưng tổng thể có **8 yêu cầu paid**, trong đó chỉ **2 đặt thuê**, và tỷ lệ toàn tổng thể là 50%. Mẫu **organic-only** không bao phủ kênh paid, nên `100\%` không phải ước lượng phù hợp cho tổng thể nếu không có thiết kế hoặc thông tin bổ sung.

**Đây là ca khác với mẫu bốn ID L01, L05, L07, L10** ở mục 4; không cộng gộp hai tập như một mẫu tám đơn vị. Một mẫu thuận tiện 4/4 organic có thể mô tả đúng **nhóm organic**, nhưng không đại diện cho **mọi kênh**.

Nếu tiếp tục thu thập thêm 1.000 yêu cầu **chỉ từ organic**, việc tăng kích thước mẫu không tự sửa được lỗi **không bao phủ paid**.

### 6.3. Nonresponse bias — không nhận được thông tin từ người đã chọn

Giả sử đã chọn ngẫu nhiên 100 người dùng để khảo sát hài lòng, nhưng chỉ 35 người trả lời. **100 là số được chọn, 35 là số phản hồi**, và nếu người không hài lòng ít trả lời hơn thì tỷ lệ hài lòng trong 35 người có thể bị lệch.

Không được tự động gọi tỷ lệ trên 35 người là tỷ lệ của cả 100 hoặc của tổng thể mục tiêu. Cần xem **tỷ lệ phản hồi, khác biệt giữa người trả lời/không trả lời, điều chỉnh hợp lý và giới hạn suy luận**.

### 6.4. Measurement error — sai số đo/ghi nhận

Một mẫu có thể được rút đúng, nhưng `booked_7d` bị sai do:

- Đơn bị hủy được tính nhầm thành đặt thuê hợp lệ.
- Một yêu cầu có nhiều sự kiện thanh toán và bị đếm thành nhiều yêu cầu.
- Kết quả sau 7 ngày chưa được ghi nhận đủ, nhưng bị gán bằng 0.
- Trùng `lead_id`, đổi trạng thái, hoặc thiếu tracking.

Các vấn đề này là **lỗi đo lường và xử lý dữ liệu**, không biến mất chỉ vì mẫu được chọn ngẫu nhiên. Trước khi nói về sai số thống kê, cần đảm bảo định nghĩa KPI và chất lượng dữ liệu.

### 6.5. Bảng phân loại rủi ro

| Vấn đề | Ví dụ | Biện pháp chính |
|---|---|---|
| Biến động lấy mẫu ngẫu nhiên | Mẫu bốn yêu cầu có tỷ lệ 75% dù tổng thể là 50% | Thiết kế lấy mẫu, tăng độ chính xác, ước lượng độ bất định. |
| Thiên lệch bao phủ | Chỉ có kênh organic trong frame | Xây frame đầy đủ, xem nhóm bị bỏ sót. |
| Thiên lệch chọn mẫu | Chỉ chọn những đơn dễ kiểm tra | Xác suất chọn rõ ràng; hạn chế chọn thuận tiện hoặc điều chỉnh có cơ sở. |
| Không phản hồi | Người bất mãn ít trả lời khảo sát | Theo dõi phản hồi, phân tích nonresponse, áp dụng trọng số khi đủ giả định. |
| Lỗi ghi nhận | `booked_7d` chưa đủ 7 ngày nhưng đánh dấu 0 | Đối soát nguồn và cửa sổ theo dõi. |
| Sai đơn vị phân tích | Lấy mẫu event nhưng kết luận cho người dùng | Chọn đúng grain và khóa trước lấy mẫu. |
| Biến động quần thể theo thời gian | Mẫu trước thay đổi giá dùng dự báo sau thay đổi giá | Phân biệt quần thể kỳ cũ và kỳ mới; đánh giá drift. |

## 7. Những thiết kế lấy mẫu thường gặp

### 7.1. Lấy mẫu ngẫu nhiên đơn giản (SRS)

Từ danh sách `N` đơn vị duy nhất, chọn `n` đơn vị **ngẫu nhiên không hoàn lại** sao cho các tập kích thước `n` có cơ hội được chọn như nhau.

**Ưu điểm:** Cách hiểu và ước lượng khá trực tiếp khi có frame đầy đủ. **Giới hạn:** Cần danh sách đủ và có thể tốn chi phí nếu đơn vị phân tán; mẫu nhỏ có thể vô tình thiếu một nhóm quan trọng.

### 7.2. Lấy mẫu phân tầng (stratified sampling)

Chia tổng thể thành các **tầng loại trừ nhau và bao phủ tổng thể**, ví dụ theo kênh, rồi chọn mẫu ngẫu nhiên **trong từng tầng**. Điều này có thể giúp đảm bảo mỗi tầng có đủ quan sát phục vụ phân tích.

Với dữ liệu bài học: `N_{\text{organic}}=4` và `N_{\text{paid}}=8`. Nếu chọn **2 organic và 2 paid** (lấy mẫu phân tầng với kích thước bằng nhau), mẫu có **50% organic**, trong khi tổng thể chỉ có **1/3 organic**. Do đó khi ước lượng tỷ lệ chung, không thể mặc nhiên lấy trung bình mẫu không trọng số.

Giả sử một mẫu phân tầng **khác mẫu mục 4** gồm:

- Tầng organic: **L01, L03**, cả hai đặt thuê → `\hat p_o=2/2=100\%`.
- Tầng paid: **L02, L05**, một đặt thuê → `\hat p_p=1/2=50\%`.

Tỷ lệ **gộp thẳng 4 dòng** là `3/4=75\%`. Nhưng estimator phân tầng theo tỷ trọng tổng thể:

\[
\hat p_{\text{strat}}
=\frac{N_o}{N}\hat p_o
+\frac{N_p}{N}\hat p_p
=\frac4{12}\times1+\frac8{12}\times0{,}5
=\frac23\approx66{,}67\%.
\]

Con số **66,67% vẫn không bằng parameter thật 50% trong lần rút cụ thể**; lấy trọng số đúng **không bảo đảm từng mẫu sẽ chính xác**, mà sửa việc gộp sai cơ cấu của thiết kế phân tầng. Phải tính độ bất định theo **thiết kế phân tầng**, không tùy tiện dùng công thức sai số chuẩn SRS.

### 7.3. Lấy mẫu cụm (cluster sampling)

Nếu người dùng thuộc cửa hàng, khu vực hoặc nhóm vận hành, có thể chọn ngẫu nhiên **một số cụm** rồi quan sát toàn bộ hoặc một phần đơn vị trong các cụm đó.

**Rủi ro:** Các đơn vị trong cùng cụm thường giống nhau, nên 100 quan sát từ vài cụm có thể cung cấp **ít thông tin độc lập** hơn 100 quan sát trải rộng trên nhiều cụm. Công thức sai số chuẩn SRS có thể đánh giá quá thấp độ bất định nếu bỏ qua cấu trúc cụm.

**Đơn vị được chọn** (cụm) có thể khác **đơn vị được phân tích** (yêu cầu). Khi bàn giao kết quả cần nêu cả hai.

### 7.4. Lấy mẫu hệ thống (systematic sampling)

Ví dụ chọn ngẫu nhiên một điểm bắt đầu trong danh sách rồi lấy mỗi `k`-th đơn vị. Cách này tiện vận hành nếu danh sách đã được sắp theo trật tự phù hợp.

Nhưng nếu dữ liệu được sắp theo chu kỳ có liên hệ với `k` (ví dụ mỗi khối 10 dòng là một kênh), phép chọn mỗi 10 dòng có thể gây lệch nghiêm trọng. Không mặc định systematic sampling tương đương SRS.

### 7.5. Mẫu thuận tiện/tự nguyện (non-probability sampling)

Ví dụ chỉ phỏng vấn người chủ động điền khảo sát hoặc người mà nhóm vận hành có thể liên hệ nhanh. Những người khác có thể **không có xác suất chọn đã biết hoặc có xác suất bằng 0**.

Mẫu kiểu này hữu ích cho **khám phá ý kiến, phát hiện vấn đề, nghiên cứu định tính hoặc tạo giả thuyết**. Nhưng không nên đưa ra một khoảng tin cậy xác suất chuẩn của toàn quần thể như thể nó được rút ngẫu nhiên. Tăng số phản hồi không tự biến mẫu tự nguyện thành mẫu xác suất.

### 7.6. Khi nào cần trọng số?

Nếu các đơn vị có **xác suất được chọn khác nhau** hoặc cơ cấu mẫu được thiết kế khác cơ cấu tổng thể, có thể cần trọng số. Với thiết kế xác suất, trọng số cơ bản thường gắn với nghịch đảo xác suất được chọn `w_i\propto1/\pi_i`. Cần xem thêm điều chỉnh không phản hồi, raking/post-stratification và giả định liên quan.

**Không suy ra trọng số chỉ từ việc một nhóm có CVR cao/thấp**; trọng số dựa trên thiết kế và thông tin tổng thể, không phải chỉnh kết quả cho “đẹp”.

## 8. Phân biệt sai số chuẩn, sai số thực và độ tin cậy

Ba khái niệm dễ bị nhầm:

| Đại lượng | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| **Sai số thực của một mẫu** | Statistic trừ parameter khi biết cả hai | `\hat p-p=+0{,}25` |
| **Sai số chuẩn (standard error)** | Độ lệch chuẩn của statistic qua các lần lấy mẫu giả định; thường phải ước lượng | `\widehat{\mathrm{SE}}(\hat p)\approx0{,}2041` theo SRSWOR |
| **Khoảng tin cậy** | Khoảng được xây theo thủ tục có mức bao phủ lặp lại xác định, dưới giả định thiết kế/mô hình | Không tính máy móc bằng chuẩn với `n=4` |

Sai số chuẩn **không phải** “số phần trăm phép tính sai”. Khoảng tin cậy 95% (nếu phương pháp và giả định đúng) có nghĩa: **qua rất nhiều lần áp dụng thủ tục lấy mẫu và xây khoảng**, khoảng 95% số khoảng tạo ra sẽ chứa parameter cố định. Không có nghĩa parameter ngẫu nhiên thay đổi hoặc “có xác suất 95% nằm trong khoảng vừa tính” theo diễn giải frequentist thông thường.

### 8.1. Phần hiệu chỉnh tổng thể hữu hạn

Khi lấy mẫu ngẫu nhiên **không hoàn lại** từ tổng thể hữu hạn, việc quan sát một phần lớn tổng thể làm giảm độ bất định so với lấy mẫu có hoàn lại. Công thức `(1-n/N)` trong ước lượng phương sai SRSWOR thường gọi là **finite population correction (FPC)** ở dạng phương sai.

Không phải cứ có `n/N` lớn là dùng FPC bất kể thiết kế: cần biết cách chọn, có hoàn lại hay không và đích suy luận. Nếu câu hỏi hướng đến **quần thể tương lai không giới hạn**, FPC cho tổng thể lịch sử cố định có thể không thích hợp.

### 8.2. Cỡ mẫu lớn không thay thế thiết kế tốt

Một mẫu lớn thường làm **giảm biến động ngẫu nhiên** trong điều kiện chọn mẫu và giả định phù hợp. Nhưng:

- Mẫu lớn chỉ từ kênh organic vẫn không bao phủ paid.
- Mẫu có nhiều người nhưng cùng một gia đình/tổ chức có thể mang phụ thuộc cụm.
- Mẫu lớn có tracking sai vẫn có thể cho ước lượng sai rất “ổn định”.
- Mẫu tháng trước có thể không đại diện cho tháng sau nếu sản phẩm hoặc thị trường thay đổi.

Vì vậy, trước khi hỏi “cần bao nhiêu mẫu?”, cần hỏi **“mẫu lấy từ đâu, bằng cơ chế nào, và muốn suy luận về ai?”**.

## 9. Thực hành Python/pandas: tham số, thống kê và lấy mẫu

Đoạn mã dưới đây dùng **duy nhất bộ 12 yêu cầu giả định** của mục 3. Nếu cần đánh giá dữ liệu thật, phải thay toàn bộ cấu trúc mẫu bằng thông tin nguồn và khung lấy mẫu hợp lệ.

### 9.1. Tạo tổng thể và đối soát

```python
import pandas as pd
import numpy as np

population = pd.DataFrame({
    "lead_id": [f"L{i:02d}" for i in range(1, 13)],
    "channel": [
        "organic", "paid", "organic", "paid",
        "paid", "paid", "paid", "paid",
        "organic", "paid", "organic", "paid"
    ],
    "booked_7d": [
        1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0
    ],
    "first_response_minutes": [
        10, 20, 15, 25, 12, 30,
        14, 18, 16, 26, 13, 21
    ],
})

assert len(population) == 12
assert population["lead_id"].is_unique
assert population["booked_7d"].isin([0, 1]).all()
assert population["booked_7d"].sum() == 6
assert population["first_response_minutes"].sum() == 220
assert population["channel"].value_counts().to_dict() == {
    "paid": 8, "organic": 4
}

N = len(population)
p = population["booked_7d"].mean()
mu = population["first_response_minutes"].mean()

# ddof=0: mô tả phương sai của toàn bộ 12 đơn vị.
population_variance = population[
    "first_response_minutes"
].var(ddof=0)

assert p == 0.5
assert np.isclose(mu, 220/12)
assert np.isclose(population_variance, 317/9)
print("Population:", N, p, mu, population_variance)
```

Trong bài thực hành, `population` là bảng **đã biết đầy đủ** và hàm `mean()` của cả bảng tính **parameter của tổng thể hữu hạn**. Trong dự án thực nếu bảng chỉ chứa mẫu, cùng lệnh `mean()` sẽ tính **statistic của mẫu**, không phải tự động biến kết quả thành parameter chỉ vì tên biến `population`.

### 9.2. Tính statistic của mẫu minh họa

```python
sample_ids = ["L01", "L05", "L07", "L10"]

sample_frame = population.loc[
    population["lead_id"].isin(sample_ids)
].copy()

assert set(sample_frame["lead_id"]) == set(sample_ids)
assert len(sample_frame) == 4
assert sample_frame["lead_id"].is_unique

n = len(sample_frame)
p_hat = sample_frame["booked_7d"].mean()
xbar = sample_frame["first_response_minutes"].mean()
s2 = sample_frame["first_response_minutes"].var(ddof=1)

assert p_hat == 0.75
assert xbar == 15.5
assert np.isclose(s2, 155/3)

print({
    "N": N,
    "n": n,
    "population_p": p,
    "sample_p_hat": p_hat,
    "sampling_error_p": p_hat - p,
    "population_mu": mu,
    "sample_xbar": xbar,
    "sampling_error_mean": xbar - mu,
    "sample_variance": s2,
})
```

**Đây là chọn đúng bốn ID có chủ đích để đối soát ví dụ**. Không nên ghi trong báo cáo thực rằng đây là SRS chỉ vì mã sử dụng `isin`. Phần tiếp theo mới mô phỏng một **quy trình rút ngẫu nhiên**.

### 9.3. Rút ngẫu nhiên không hoàn lại

```python
rng = np.random.default_rng(2026)

draw_idx = rng.choice(
    N, size=4, replace=False
)
random_sample = population.iloc[draw_idx].copy()

print(random_sample[[
    "lead_id", "booked_7d", "first_response_minutes"
]])
print("p_hat của lần rút:", random_sample["booked_7d"].mean())

assert len(random_sample) == 4
assert random_sample["lead_id"].is_unique
```

Lệnh `replace=False` không cho một ID được rút hai lần trong cùng mẫu. Bộ sinh `default_rng` với seed giúp tái tạo kết quả trong môi trường thuật toán/phiên bản tương thích. **Không kỳ vọng** lần rút này nhất thiết trúng L01, L05, L07, L10; đó chỉ là **một mẫu minh họa cố định ở mục 4**.

Nếu đã có dữ liệu event nhiều dòng/`lead_id`, **phải tạo danh sách ID duy nhất trước** khi chọn mẫu, thay vì rút ngẫu nhiên từng event rồi coi các yêu cầu có cơ hội chọn ngang nhau.

### 9.4. Ước lượng sai số chuẩn cho tỷ lệ mẫu dưới SRSWOR

```python
# Giả sử sample_frame là một kết quả của quy trình SRSWOR.
# Phương sai mẫu của biến 0/1, chia n-1.
sample_binary_variance = (
    sample_frame["booked_7d"].var(ddof=1)
)

estimated_se = np.sqrt(
    (1 - n/N) * sample_binary_variance / n
)

assert np.isclose(sample_binary_variance, 0.25)
assert np.isclose(estimated_se, np.sqrt(1/24))
print("SE ước lượng theo SRSWOR:", estimated_se)
```

**Giới hạn:** Công thức áp dụng khi có **thiết kế SRSWOR hợp lệ**, mọi đơn vị trong frame được đo đúng và không có nonresponse chưa xử lý. Mẫu cố định ở phần trước là minh họa **giá trị có thể xuất hiện dưới SRS**, không phải bằng chứng đã thực hiện SRS trong một hệ thống thật. `n=4` quá nhỏ để dùng xấp xỉ chuẩn một cách máy móc.

### 9.5. Mẫu phân tầng và cách gộp đúng theo cơ cấu tổng thể

```python
# Mẫu phân tầng khác mẫu minh họa ở mục 4.
strat_sample = population.loc[
    population["lead_id"].isin(
        ["L01", "L03", "L02", "L05"]
    )
].copy()

sample_rates = strat_sample.groupby(
    "channel"
)["booked_7d"].mean()

population_weights = (
    population["channel"].value_counts(normalize=True)
)

# Đối soát đủ tầng và cùng nhãn.
assert sample_rates.index.isin(population_weights.index).all()
assert set(sample_rates.index) == set(population_weights.index)

unweighted_rate = strat_sample["booked_7d"].mean()
weighted_rate = sum(
    population_weights[channel] * sample_rates[channel]
    for channel in population_weights.index
)

assert unweighted_rate == 0.75
assert np.isclose(weighted_rate, 2/3)
print("Gộp thẳng:", unweighted_rate)
print("Gộp theo cơ cấu tổng thể:", weighted_rate)
```

Trọng số ở đây dựa vào **quy mô tầng đã biết trong tổng thể 12 yêu cầu**, không phải dựa trên kết quả booking. Một thiết kế phân tầng thật cần chọn ngẫu nhiên trong mỗi tầng, ghi kích thước các tầng và tính độ bất định đúng thiết kế.

## 10. Thực hành tương đương bằng R

Đoạn mã R dùng **base R** với đúng dữ liệu như mục 9, không cần package ngoài để tính các khái niệm nền tảng.

### 10.1. Dữ liệu và parameter

```r
population <- data.frame(
  lead_id = sprintf("L%02d", 1:12),
  channel = c(
    "organic", "paid", "organic", "paid",
    "paid", "paid", "paid", "paid",
    "organic", "paid", "organic", "paid"
  ),
  booked_7d = c(
    1L, 0L, 1L, 0L, 1L, 0L,
    1L, 0L, 1L, 0L, 1L, 0L
  ),
  first_response_minutes = c(
    10, 20, 15, 25, 12, 30,
    14, 18, 16, 26, 13, 21
  ),
  stringsAsFactors = FALSE
)

N <- nrow(population)
p <- mean(population$booked_7d)
mu <- mean(population$first_response_minutes)

# var() của R chia N-1; phương sai TỔNG THỂ chia N.
population_variance <- mean(
  (population$first_response_minutes - mu)^2
)

stopifnot(
  N == 12L,
  !anyDuplicated(population$lead_id),
  sum(population$booked_7d) == 6L,
  sum(population$first_response_minutes) == 220,
  p == 0.5,
  isTRUE(all.equal(mu, 220/12)),
  isTRUE(all.equal(population_variance, 317/9))
)
```

### 10.2. Statistic của mẫu và sai số

```r
sample_ids <- c("L01", "L05", "L07", "L10")
s <- subset(population, lead_id %in% sample_ids)

n <- nrow(s)
p_hat <- mean(s$booked_7d)
xbar <- mean(s$first_response_minutes)
s2 <- var(s$first_response_minutes)  # Chia n-1

stopifnot(
  n == 4L,
  p_hat == 0.75,
  xbar == 15.5,
  isTRUE(all.equal(s2, 155/3))
)

se_p_hat <- sqrt(
  (1 - n/N) * var(s$booked_7d) / n
)

stopifnot(isTRUE(all.equal(se_p_hat, sqrt(1/24))))

print(list(
  population_p = p,
  sample_p_hat = p_hat,
  sampling_error_p = p_hat - p,
  population_mu = mu,
  sample_xbar = xbar,
  sampling_error_mean = xbar - mu,
  estimated_se_p_hat = se_p_hat
))
```

**Đối chiếu hàm:** `var()` trong R dùng mẫu số `n-1`, còn `mean((x-mean(x))^2)` dùng mẫu số `n` nếu `x` chứa đầy đủ dữ liệu của tổng thể. Trong pandas, `var(ddof=1)` tương ứng mẫu, `var(ddof=0)` tương ứng phương sai mô tả của toàn bộ bảng.

### 10.3. Thực hiện một lần rút ngẫu nhiên và ví dụ phân tầng

```r
# Một SRSWOR mới, không phải bốn ID cố định ở mục 4.
set.seed(2026)
draw_indices <- sample(seq_len(N), size = 4L, replace = FALSE)
random_sample <- population[draw_indices, ]

stopifnot(nrow(random_sample) == 4L)
stopifnot(!anyDuplicated(random_sample$lead_id))
print(random_sample)

# Một tập minh họa phân tầng khác mẫu rút ngẫu nhiên ở trên.
strat_ids <- c("L01", "L03", "L02", "L05")
strat_sample <- subset(
  population, lead_id %in% strat_ids
)

rates <- tapply(
  strat_sample$booked_7d,
  strat_sample$channel,
  mean
)
weights <- prop.table(table(population$channel))

unweighted <- mean(strat_sample$booked_7d)
weighted <- sum(
  rates[names(weights)] * as.numeric(weights)
)

stopifnot(unweighted == 0.75)
stopifnot(isTRUE(all.equal(
  as.numeric(weighted), 2/3
)))
```

Ở hai ngôn ngữ, **seed và thứ tự dữ liệu** cần được giữ ổn định để tái lập lần rút trong cùng môi trường. Không kỳ vọng seed `2026` của R cho cùng các ID như `default_rng(2026)` của NumPy, vì hai bộ sinh số ngẫu nhiên và quy tắc rút có thể khác nhau.

## 11. Vận dụng trong phân tích và thử nghiệm kinh doanh

### 11.1. Khảo sát mức hài lòng

- **Population:** mọi khách hàng đủ tiêu chuẩn nhận khảo sát trong quý.
- **Sampling frame:** danh sách khách có thể liên hệ hợp lệ.
- **Sample:** khách hàng được chọn để gửi khảo sát.
- **Respondents:** khách đã phản hồi và có câu trả lời hợp lệ.
- **Parameter:** mức hài lòng trung bình của toàn bộ population.
- **Statistic:** mức hài lòng trung bình tính từ những người phản hồi, có thể cần điều chỉnh thiết kế và nonresponse.

Không đồng nhất **100 khách được chọn** với **35 người trả lời**; người trả lời có thể khác có hệ thống với người không trả lời.

### 11.2. Kiểm toán thủ công giao dịch

Nếu cần ước lượng tỷ lệ giao dịch có lỗi trong 100.000 giao dịch, có thể chọn ngẫu nhiên một phần giao dịch **từ frame đầy đủ, đã khử trùng**, rồi kiểm tra thủ công. Khi một giao dịch có nhiều lần thử thanh toán hoặc nhiều event, mẫu phải dùng **khóa giao dịch/đơn vị được kiểm toán thật**, không rút từ các dòng event thô.

Nếu nhóm kiểm toán cố ý **lấy nhiều giao dịch giá trị cao để tăng khả năng phát hiện rủi ro**, đó có thể là một **thiết kế phân tầng/oversampling hợp lý**. Nhưng tỷ lệ lỗi gộp thẳng của mẫu **không tự bằng tỷ lệ lỗi chung của tổng thể**; cần điều chỉnh theo xác suất chọn hoặc quy mô tầng khi ước lượng tỷ lệ chung.

### 11.3. Thử nghiệm A/B và quần thể suy luận

Trong một thử nghiệm, cần phân biệt:

1. **Đơn vị được phân ngẫu nhiên:** người dùng, tài khoản, phiên hay một nhóm.
2. **Đơn vị được phân tích:** có thể là người dùng nhưng dữ liệu đầu vào là nhiều phiên/sự kiện.
3. **Population đủ điều kiện tham gia:** nhóm người dùng mà cơ chế phân thí nghiệm áp dụng.
4. **Population mục tiêu để quyết định triển khai:** có thể rộng hơn nhóm người đã vào thử nghiệm.
5. **Statistic:** chênh lệch tỷ lệ hoặc trung bình giữa hai nhóm quan sát.
6. **Parameter/estimand:** tác động trung bình hoặc chỉ số đích muốn biết trong population đã định nghĩa.

Phân ngẫu nhiên **nhóm điều trị** không tự đảm bảo mọi người dùng sản phẩm **đều có cơ hội vào thử nghiệm**. Do đó **internal validity** của hiệu ứng trong nhóm đủ điều kiện và **external validity** khi áp dụng cho quần thể rộng hơn là hai câu hỏi khác nhau.

Thêm nữa, nếu ngẫu nhiên ở cấp người dùng nhưng phân tích mọi phiên như những quan sát độc lập, độ bất định có thể bị đánh giá sai do các phiên của cùng người dùng có tương quan. Cần phương pháp phù hợp với đơn vị phân ngẫu nhiên và cấu trúc cụm.

### 11.4. Phân khúc và dự báo

Trong phân khúc, tỷ lệ của mỗi nhóm có thể khác nhau thật hoặc chỉ do **mẫu nhóm nhỏ**. Khi dự báo, mô hình thường học trên **mẫu lịch sử**, nhưng dự đoán cho **quần thể tương lai**; phân phối dữ liệu có thể thay đổi.

Vì vậy:

- Chọn **mục tiêu suy luận** trước khi rút mẫu.
- Kiểm tra kênh, khu vực, thiết bị, người mới/cũ và các nhóm có bị thiếu hay không.
- Giữ phép chia train/test có ý nghĩa thời gian nếu cần dự báo tương lai.
- Không fit bộ biến đổi trên dữ liệu test hoặc dùng nhãn được biết sau thời điểm dự báo.
- Báo rõ kết quả là **mô tả mẫu, ước lượng tổng thể hay dự báo cho quần thể mới**.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Gọi 4 dòng được chọn thuận tiện là “mẫu ngẫu nhiên” | Diễn giải sai cơ sở xác suất chọn mẫu. | Ghi rõ thuật toán/quy trình rút, frame và xác suất chọn. |
| Gọi tỷ lệ mẫu 75% là tỷ lệ thật 12 yêu cầu | Đồng nhất statistic với parameter. | Dùng `\hat p` cho mẫu, `p` cho tổng thể; nêu sai số/độ bất định. |
| Dùng bảng chỉ có một kênh để kết luận cho mọi kênh | Coverage/selection bias. | Xác định population/frame và nhóm bị bỏ sót. |
| Tăng `n` trong một frame lệch | Con số ổn định hơn nhưng vẫn lệch. | Sửa thiết kế chọn mẫu và đánh giá nhóm không bao phủ. |
| Lấy mẫu event rồi đo tỷ lệ yêu cầu | Yêu cầu nhiều event dễ vào mẫu hơn. | Tạo một dòng/`lead_id` trước khi rút mẫu. |
| Mẫu phân tầng 50/50 nhưng tổng thể 1/3–2/3, lại gộp không trọng số | Ước lượng tỷ lệ chung sai cơ cấu. | Dùng trọng số theo thiết kế và độ bất định tương ứng. |
| Gọi người phản hồi khảo sát là toàn bộ mẫu được chọn | Bỏ qua nonresponse. | Báo số được chọn, số trả lời, tỷ lệ trả lời và sai lệch có thể có. |
| Coi kết quả chưa đủ 7 ngày là `booked_7d=0` | Hạ tỷ lệ giả do chưa quan sát hết cửa sổ. | Chỉ dùng yêu cầu đã đủ trưởng thành hoặc mô hình hóa kiểm duyệt phù hợp. |
| Cộng distinct users của các ngày thành unique users toàn kỳ | Đếm lặp người dùng qua ngày. | Tính distinct ở toàn bộ cửa sổ trên đúng grain. |
| Dùng phương sai tổng thể và phương sai mẫu cùng mẫu số | Sai công thức và diễn giải phương sai. | Phân biệt `\sigma^2` chia `N` với `s^2` chia `n-1`. |
| Xem sai số chuẩn là sai số thực của mẫu | Nhầm độ biến động có thể xảy ra với một sai khác đã quan sát. | Tách `\hat p-p` và `\widehat{\mathrm{SE}}(\hat p)`. |
| Dùng CI chuẩn trên `n=4` mà không kiểm tra điều kiện | Có thể cho kết luận về độ bất định sai. | Dùng phương pháp phù hợp, ghi thiết kế và giả định. |
| Cho rằng rút ngẫu nhiên một đợt làm kết quả đại diện cho mọi tương lai | Không xét đổi sản phẩm, mùa vụ, cohort. | Xác định rõ quần thể suy luận và kiểm tra stability/shift. |
| Coi khác biệt nhóm là tác động nhân quả | Thiếu thiết kế thí nghiệm hoặc giả định nhân quả. | Tách EDA mô tả, suy luận tổng thể và nghiên cứu nhân quả. |

## 13. Bài tập tự luyện

### Bài 1 — Nhận diện bốn khái niệm

Nhóm vận hành có danh sách 12 yêu cầu L01–L12 của bài, chọn L01, L05, L07, L10 để xem kỹ. Hãy chỉ ra:

1. Population trong ví dụ là gì?
2. Sample là gì và `n` bằng bao nhiêu?
3. Parameter tỷ lệ đặt thuê 7 ngày là gì?
4. Statistic tỷ lệ đặt thuê 7 ngày từ mẫu là gì?

### Bài 2 — Tỷ lệ và trung bình: cùng một tập, hai đại lượng

Tính `p`, `\hat p`, `\mu` và `\bar x` từ hai bảng ở mục 3–4. Tính sai khác của mẫu so với parameter theo **điểm phần trăm** hoặc **phút**. Vì sao không nên gọi các sai khác đó là “lỗi nhập liệu”?

### Bài 3 — Phương sai tổng thể và mẫu

Từ 12 thời gian phản hồi `10,20,15,25,12,30,14,18,16,26,13,21`, hãy nêu công thức phương sai tổng thể và giải thích mẫu số. Từ mẫu `10,12,14,26`, tính phương sai mẫu `s^2`. Vì sao hai công thức có mẫu số khác nhau?

### Bài 4 — Xác suất rút mẫu

Trong tổng thể 12 yêu cầu có 6 thành công và 6 thất bại. Nếu rút ngẫu nhiên đơn giản **4 yêu cầu không hoàn lại**, có bao nhiêu mẫu khác nhau? Xác suất mẫu có **đúng ba thành công** bằng bao nhiêu? Kết quả này nói gì về việc quan sát `\hat p=75\%`?

### Bài 5 — Mẫu thuận tiện và bao phủ

Một nhân viên chọn bốn yêu cầu `organic` vì dễ liên hệ. Cả bốn đặt thuê. Tỷ lệ mẫu là bao nhiêu? Có thể dùng tỷ lệ này để tuyên bố tỷ lệ đặt thuê của **mọi yêu cầu** là như vậy không? Việc thu thập thêm dữ liệu chỉ từ organic có đủ sửa vấn đề không?

### Bài 6 — Lấy mẫu phân tầng

Tổng thể gồm `4` organic và `8` paid. Một mẫu phân tầng khác gồm 2 organic với cả 2 đặt thuê, 2 paid với 1 đặt thuê. Hãy tính:

1. Tỷ lệ gộp thẳng của bốn yêu cầu.
2. Tỷ lệ ước lượng **có trọng số theo cơ cấu tổng thể**.
3. Vì sao tỷ lệ có trọng số vẫn có thể khác parameter thật `50\%`?

### Bài 7 — Sai số chuẩn và độ chính xác

Mẫu SRSWOR có `N=12`, `n=4`, `y=(1,1,1,0)`. Hãy tính phương sai mẫu `s_y^2` và `\widehat{\mathrm{SE}}(\hat p)` có FPC. Phân biệt giá trị đó với sai khác thực của mẫu `\hat p-p`.

### Bài 8 — Khung lấy mẫu bị thiếu nhóm

Giả sử target population là mọi yêu cầu trong tuần, nhưng bảng truy xuất chỉ chứa các yêu cầu tạo trên Android. Nhóm phân tích chọn ngẫu nhiên trong bảng rồi báo “tỷ lệ đặt thuê của toàn bộ người dùng”. Vấn đề thiết kế là gì? Cần xác minh thêm những gì?

### Bài 9 — Khảo sát tự nguyện

Có 1.000 người đủ điều kiện, chọn ngẫu nhiên 200 người để gửi khảo sát nhưng chỉ 60 người phản hồi. Hãy phân biệt `N`, số được chọn và số phản hồi. Vì sao 60 phản hồi có thể không còn là một mẫu ngẫu nhiên đúng nghĩa để suy luận nếu không đánh giá nonresponse?

### Bài 10 — Kết quả trong tương lai

Một nhóm đã tính chính xác CVR 7 ngày của **mọi yêu cầu tháng 11**, nên nói “xác suất một yêu cầu tháng 12 đặt thuê là đúng tỷ lệ đó”. Phát biểu này có điểm nào cần sửa? Hãy nêu tối thiểu hai giả định hoặc kiểm tra cần có để dự báo sang kỳ mới.

### Bài 11 — Đơn vị phân ngẫu nhiên của A/B test

Ngẫu nhiên biến thể ở **người dùng**, nhưng phân tích ghi mỗi người dùng thành nhiều **phiên** và dùng phương pháp giả định tất cả phiên độc lập. Có nguy cơ gì? Population để suy luận về kết quả triển khai có mặc nhiên là mọi người dùng trong tương lai không?

### Bài 12 — Viết một đoạn báo cáo

Hãy viết ba câu: (i) kết quả thống kê mẫu 4 yêu cầu; (ii) một lưu ý về sai số/thiết kế lấy mẫu; (iii) một bước kiểm tra trước khi dùng con số để đưa ra chính sách kinh doanh.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Population: **12 yêu cầu L01–L12** thuộc đúng định nghĩa ví dụ, `N=12`. Sample: **L01, L05, L07, L10**, `n=4`. Parameter `p=6/12=50\%`. Statistic `\hat p=3/4=75\%`. Việc biết các ID chưa chứng minh cách rút mẫu là ngẫu nhiên.

**Bài 2.** `p=0{,}50`; `\hat p=0{,}75` → chênh **+25 điểm phần trăm**. `\mu=220/12\approx18{,}33` phút; `\bar x=62/4=15{,}5` phút → chênh khoảng **−2,83 phút**. Sai khác có thể do chọn các đơn vị khác nhau, không nhất thiết có lỗi dữ liệu.

**Bài 3.** `\sigma^2=\sum(x_i-\mu)^2/N=317/9\approx35{,}22` phút² khi biết đủ tổng thể. `s^2=\sum_{i\in s}(x_i-\bar x)^2/(n-1)=155/3\approx51{,}67` phút². `n-1` là điều chỉnh phương sai mẫu quen thuộc cho ước lượng trong các thiết lập thích hợp, không phải lý do khiến mọi mẫu có phương sai bằng population.

**Bài 4.** Có `\binom{12}{4}=495` mẫu. Số mẫu đúng ba thành công: `\binom63\binom61=120`, xác suất `120/495\approx24{,}24\%`. Quan sát `\hat p=75\%` hoàn toàn có thể xảy ra dưới SRSWOR dù `p=50\%`.

**Bài 5.** Tỷ lệ mẫu organic-only là **4/4 = 100%**. Không đại diện cho tổng thể vì **toàn bộ paid bị bỏ ngoài frame**. Tăng `n` chỉ ở organic không giải quyết lỗi bao phủ; cần thiết kế bao gồm các kênh theo target population.

**Bài 6.** Tỷ lệ gộp thẳng: **3/4 = 75%**. Tỷ lệ ước lượng theo cơ cấu tổng thể: `(4/12)\times1+(8/12)\times(1/2)=2/3\approx66{,}67\%`. Lấy trọng số đúng sửa cơ cấu mẫu, nhưng các tỷ lệ trong tầng vẫn có **sai số lấy mẫu**, nên estimator có thể khác parameter thật **50%** trong lần rút đó.

**Bài 7.** `s_y^2=0{,}25`. `\widehat{\mathrm{SE}}(\hat p)=\sqrt{(1-4/12)\times0{,}25/4}=\sqrt{1/24}\approx0{,}2041` (20,41 điểm phần trăm). Sai khác thực `\hat p-p=+0{,}25` (25 điểm phần trăm); hai đại lượng khác nghĩa.

**Bài 8.** Frame thiếu yêu cầu từ thiết bị khác → **coverage bias**. Cần kiểm tra tỉ trọng thiết bị, chất lượng tracking, khả năng đưa các nhóm chưa bao phủ vào frame, chênh lệch chỉ số và phạm vi suy luận. Chọn ngẫu nhiên từ frame thiếu không tự đại diện cho toàn bộ người dùng.

**Bài 9.** Tổng thể đủ điều kiện `N=1000`; **200 người được chọn**; **60 người phản hồi**. Tỷ lệ phản hồi là `60/200=30\%`. Nếu khả năng phản hồi phụ thuộc vào mức hài lòng, người trả lời không đại diện cho người đã chọn; cần đánh giá và xử lý nonresponse trước khi suy luận.

**Bài 10.** Tỷ lệ của toàn bộ tháng 11 là **parameter của tổng thể lịch sử đó**, không tự bằng xác suất đặt thuê của một yêu cầu tháng 12. Cần giả định/kiểm tra độ ổn định của sản phẩm, kênh, mùa vụ, cơ cấu người dùng, cách đo booking và đủ cửa sổ 7 ngày; khi thích hợp dùng dữ liệu lịch sử dài hơn và đánh giá theo thời gian.

**Bài 11.** Các phiên của cùng người dùng có thể tương quan; giả định độc lập theo phiên có thể làm đánh giá độ bất định sai. Cần phân tích/ước lượng phù hợp đơn vị phân ngẫu nhiên hoặc cấu trúc cụm. Population đủ điều kiện trong thí nghiệm không tự động là mọi người dùng tương lai; phải xem tính đại diện và điều kiện triển khai.

**Bài 12.** Ví dụ: “Trong mẫu minh họa 4 yêu cầu, 3 yêu cầu đặt thuê trong 7 ngày (75%). Mẫu nhỏ nên giá trị có thể khác đáng kể so với tỷ lệ tổng thể, và chúng ta phải xác minh quy trình rút mẫu trước khi suy luận. Bước tiếp theo là kiểm tra khung lấy mẫu, độ đầy đủ kết quả sau 7 ngày, phân bố kênh và độ bất định trước khi dùng cho quyết định.”

</details>

## Checklist trước khi công bố một ước lượng

- [ ] Đã xác định rõ **target population**, kỳ, địa lý, điều kiện đủ tiêu chuẩn và grain.
- [ ] Biết **sampling frame** có bỏ sót nhóm nào không và mẫu được chọn bằng cơ chế nào.
- [ ] Có **N, n**, số phản hồi hợp lệ (nếu là khảo sát), và kiểm tra khóa tránh đếm trùng.
- [ ] Phân biệt **parameter** của tổng thể với **statistic** tính từ mẫu bằng ký hiệu và từ ngữ rõ ràng.
- [ ] Tử số, mẫu số và cửa sổ kết quả (ví dụ **đủ 7 ngày**) nhất quán.
- [ ] Nhận diện **sampling error** khác với **coverage/selection/nonresponse/measurement bias**.
- [ ] Nếu dùng mẫu phân tầng hoặc cụm, có **trọng số và ước lượng độ bất định đúng thiết kế**.
- [ ] Không áp dụng công thức chuẩn cho mẫu nhỏ mà chưa kiểm tra điều kiện.
- [ ] Không tự chuyển kết quả từ tổng thể lịch sử sang quần thể tương lai.
- [ ] Không suy diễn **quan hệ nhân quả** chỉ từ sự khác biệt của các statistic mô tả.
- [ ] Khi bàn giao, nêu rõ **giả định, giới hạn, mã tạo mẫu, seed/phiên bản và nguồn dữ liệu**.

## Ghi nhớ

**Population** là toàn bộ đơn vị mà câu hỏi muốn kết luận về; **sample** là phần đơn vị được chọn; **parameter** mô tả tổng thể; còn **statistic** được tính từ mẫu và có thể thay đổi giữa các lần lấy mẫu. Trong ví dụ, tổng thể 12 yêu cầu có **6 đặt thuê (`p=50\%`)**, còn mẫu bốn yêu cầu có **3 đặt thuê (`\hat p=75\%`)**: cả hai phép tính đúng với tập đối tượng của mình, nhưng **75% không tự trở thành tỷ lệ thật của cả tổng thể**. Độ tin cậy không chỉ phụ thuộc `n` mà còn phụ thuộc **khung lấy mẫu, cơ chế chọn, nhóm bị thiếu, chất lượng đo lường và quần thể muốn suy luận**. Hiểu rõ bốn khái niệm này giúp chuyển số liệu quan sát thành ước lượng và khuyến nghị trong DATA_ANALYTICS một cách có căn cứ.
