# Phân biệt tỷ lệ, xác suất quan sát và tần suất

## Mục tiêu học tập

Trong **thống kê mô tả cơ bản**, ba cách diễn đạt sau rất dễ bị dùng thay thế nhau:

- “**33,3%** phiên truy cập có đặt thuê.”
- “Xác suất quan sát được một phiên có đặt thuê là **0,333**.”
- “Tần suất đặt thuê là **4 lần trong 3 ngày**.”

Hai câu đầu có thể cùng xuất phát từ phép chia `4/12`, nhưng **cách diễn giải phụ thuộc vào đơn vị quan sát và phép lấy mẫu**. Câu thứ ba lại liên quan đến **số sự kiện trong một khoảng thời gian**, không có cùng mẫu số. Hơn nữa, trong tiếng Việt, từ **tần suất** còn được dùng với nghĩa **tần suất tương đối**, gần hoặc trùng về công thức với tỷ lệ. Vì vậy không thể phân biệt các thuật ngữ chỉ bằng ký hiệu `%`.

Sau bài học, bạn có thể:

1. Phân biệt **tần số tuyệt đối**, **tần suất tương đối**, **tỷ lệ**, **xác suất thực nghiệm/quan sát** và **suất xảy ra theo thời gian hoặc mức tiếp xúc**.
2. Nêu chính xác **tử số, mẫu số, đơn vị quan sát, kỳ thời gian và quần thể được mô tả** trước khi tính một chỉ số.
3. Hiểu vì sao cùng một phân số có thể là **tỷ lệ mô tả** hoặc **ước lượng xác suất** tùy câu hỏi, và vì sao tỷ lệ trong mẫu không tự động là xác suất trong tương lai.
4. Phân biệt **số sự kiện**, **số phiên có ít nhất một sự kiện** và **số người có ít nhất một sự kiện**, tránh đếm trùng và đổi mẫu số.
5. Tính và đối soát các chỉ số từ dữ liệu giả định bằng **Python/pandas** hoặc **R**.
6. Nhận diện sai số khi dùng sai cửa sổ thời gian, lấy trung bình tỷ lệ không trọng số, gộp nhóm khác nhau hoặc coi dữ liệu thiếu là giá trị 0.

Bài học thuộc **DATA_ANALYTICS**, nơi các câu hỏi kinh doanh được chuyển thành kế hoạch phân tích bằng Python hoặc R, kết hợp khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo. Xác định đúng kiểu chỉ số là điều kiện cần trước khi đưa một con số vào dashboard hay dùng nó làm cơ sở cho khuyến nghị.

## 1. Năm khái niệm cần tách bạch

### 1.1. Tần số tuyệt đối — có bao nhiêu quan sát?

**Tần số tuyệt đối (absolute frequency)** là số lần một giá trị, nhóm hoặc loại xuất hiện trong tập quan sát.

Ví dụ, trong 12 phiên hợp lệ, có 5 phiên thuộc kênh `organic`:

\[
n_{\text{organic}}=5\text{ phiên}.
\]

Kết quả là **số lượng**, có đơn vị “phiên”. Tần số tuyệt đối không cần chia cho mẫu số.

Nếu một câu hỏi là “có bao nhiêu lần nhấp nút?”, tần số tuyệt đối của sự kiện nhấp có thể lớn hơn số phiên vì một phiên nhấp nhiều lần. Khi ấy phải ghi rõ đang đếm **sự kiện**, không phải **phiên**.

### 1.2. Tần suất tương đối — chiếm bao nhiêu trong tập quan sát?

**Tần suất tương đối (relative frequency)** của một nhóm là tần số của nhóm đó chia cho tổng số quan sát đủ điều kiện:

\[
f_A=\frac{n_A}{n},\qquad n>0.
\]

Ví dụ, 5/12 phiên thuộc kênh `organic`:

\[
f_{\text{organic}}=\frac{5}{12}\approx0{,}4167
=41{,}67\%.
\]

Đây là **phần của tập 12 phiên** có nhãn `organic`. Với các nhóm loại trừ nhau và bao phủ hết dữ liệu, các tần suất tương đối cộng lại bằng **1 (100%)**, trừ sai số do làm tròn.

Trong giáo trình tiếng Việt, cụm “**tần suất**” thường được dùng ngắn gọn cho chính **tần suất tương đối** này. Khi viết báo cáo, nên gọi đủ tên để tránh nhầm với tần suất sự kiện tính theo ngày/giờ.

### 1.3. Tỷ lệ — một phần của tổng thể được xác định

**Tỷ lệ (proportion)** dùng trong bài này là số đối tượng thỏa điều kiện chia cho tổng đối tượng **cùng loại và đủ điều kiện**:

\[
p_{\text{mô tả}}=
\frac{\text{số đơn vị thỏa điều kiện}}
{\text{tổng đơn vị đủ điều kiện}}.
\]

Ví dụ, 4 trong 12 phiên có ít nhất một đặt thuê hợp lệ:

\[
\text{Tỷ lệ phiên có đặt thuê}=\frac{4}{12}
=\frac13\approx33{,}33\%.
\]

Tỷ lệ này là **thống kê mô tả của tập phiên đã quan sát**. Tử số phải là **tập con của mẫu số**: 4 phiên được lấy từ chính 12 phiên hợp lệ. Do đó tỷ lệ này nằm từ 0 đến 1, hay 0% đến 100%.

**Quan trọng:** Trong thực hành kinh doanh, từ “tỷ lệ” đôi khi còn được dùng rộng cho **tỷ số giữa hai đại lượng**, ví dụ doanh thu trên nhân viên, hoặc “tỷ lệ lỗi trên 1.000 lượt gọi API”. Các chỉ số này không nhất thiết là tỷ lệ tập con của tổng thể. Vì vậy hãy luôn ghi **công thức và đơn vị**, thay vì đoán chỉ số qua tên.

### 1.4. Xác suất quan sát — một xác suất dựa trên số liệu đã thấy

Nếu chọn ngẫu nhiên **một phiên trong đúng 12 phiên** và mỗi phiên có cơ hội được chọn như nhau, xác suất phiên được chọn có đặt thuê là:

\[
\widehat P(\text{booked}=1)
=\frac{\#\{\text{phiên có booked}=1\}}
{\#\{\text{phiên hợp lệ}\}}
=\frac4{12}\approx0{,}3333.
\]

Đây là **xác suất thực nghiệm/xác suất quan sát** (*empirical or observed probability*) khi dùng phân phối thực nghiệm của tập phiên. Công thức **trùng** với tỷ lệ quan sát, nhưng cách diễn đạt thay đổi:

- **Tỷ lệ quan sát:** “Trong 12 phiên đã ghi nhận, 33,33% có đặt thuê.”
- **Xác suất thực nghiệm:** “Nếu lấy đều một phiên từ 12 phiên đó, xác suất chọn được phiên có đặt thuê là 1/3.”
- **Xác suất trong quần thể hoặc tương lai:** “Một phiên mới có xác suất đặt thuê 1/3” — đây là một **khẳng định suy luận/dự báo**, cần giả định về cách lấy mẫu, tính đại diện, thời gian và sự ổn định; không suy ra chắc chắn chỉ từ 12 phiên.

Ký hiệu `\widehat P` cho biết đây là **ước lượng/thống kê thực nghiệm**, không phải xác suất lý thuyết đã được chứng minh. Nếu các phiên không đại diện cho quần thể mục tiêu, có thiên lệch chọn mẫu hoặc hệ thống thay đổi, `\widehat P` có thể khác xa xác suất muốn dự đoán.

### 1.5. Tần suất sự kiện theo thời gian — bao nhiêu lần trên một đơn vị phơi nhiễm?

Trong một số ngữ cảnh vận hành, “**tần suất**” còn có nghĩa là **suất xảy ra** (*event rate, event intensity*), ví dụ số lượt nhấp mỗi ngày, số lỗi mỗi 1.000 request hoặc số lần liên hệ mỗi khách hàng-tháng:

\[
\text{Suất xảy ra}
=\frac{\text{tổng số sự kiện được đếm}}
{\text{tổng thời gian hoặc lượng tiếp xúc có thể phát sinh sự kiện}}.
\]

Nếu có 14 lượt nhấp trong **3 ngày quan sát đầy đủ**:

\[
\text{Suất nhấp}=\frac{14}{3}
\approx4{,}67\text{ lượt nhấp/ngày}.
\]

Một phiên có thể có nhiều lần nhấp, nên `14/12\approx1{,}17` **lượt nhấp/phiên** cũng là một **suất trung bình trên mỗi phiên**, không phải xác suất. Nó có thể lớn hơn 1 và không được gọi là “117% xác suất nhấp”.

Khi người khác nói “tần suất”, cần hỏi: **“Tần suất tương đối trong bao nhiêu quan sát, hay số sự kiện trong bao nhiêu đơn vị thời gian/tiếp xúc?”**

### 1.6. Bảng phân biệt nhanh

| Đại lượng | Tử số | Mẫu số | Dạng đơn vị | Ví dụ |
|---|---|---|---|---|
| **Tần số tuyệt đối** | Số dòng/đối tượng/sự kiện thuộc nhóm | Không chia | Phiên, người, sự kiện | 5 phiên `organic` |
| **Tần suất tương đối** | Số quan sát thuộc một nhóm | Tổng quan sát đủ điều kiện | Phần hoặc % | 5/12 = 41,67% |
| **Tỷ lệ tập con/tổng thể** | Số đơn vị thỏa điều kiện | Tổng đơn vị đủ điều kiện cùng loại | Phần hoặc % | 4/12 = 33,33% phiên có đặt thuê |
| **Xác suất quan sát** | Số đơn vị có biến cố | Tổng đơn vị trong phân phối thực nghiệm | Số từ 0 đến 1 | `\widehat P(\text{booked})=1/3` |
| **Suất sự kiện** | Tổng số lần phát sinh, có thể lặp | Thời gian hoặc lượng tiếp xúc | Lần/ngày, lỗi/1.000 request, lần/phiên | 14/3 = 4,67 lần nhấp/ngày |

**Không có ranh giới số học cứng giữa tần suất tương đối, tỷ lệ và xác suất thực nghiệm.** Nhiều khi cả ba đều là `k/n`. Điểm phân biệt là **cách xác định biến cố, đơn vị quan sát và câu hỏi diễn giải**. Ngược lại, suất sự kiện có thể có mẫu số là **ngày hoặc thời gian phơi nhiễm** và không nhất thiết nhỏ hơn 1.

## 2. Dữ liệu thực hành: 12 phiên, 8 người dùng, 3 ngày

Giả sử một nền tảng cho thuê theo dõi phiên truy cập trong ba ngày **02–04/11/2026**, theo lịch và múi giờ `Asia/Ho_Chi_Minh`. **Toàn bộ bảng là dữ liệu giả định để học tập**, không phải dữ liệu của Rental App hay bất kỳ doanh nghiệp thực tế nào.

Mỗi dòng đại diện cho **một phiên truy cập hợp lệ có `session_id` duy nhất**. Một người dùng có thể có nhiều phiên:

| Phiên | Người dùng | Ngày Việt Nam | Kênh | Có đặt thuê trong phiên (`booked`) | Số lượt nhấp nút (`click_count`) |
|---|---|---|---|---:|---:|
| S01 | U01 | 02/11 | organic | 1 | 2 |
| S02 | U02 | 02/11 | paid | 0 | 1 |
| S03 | U01 | 02/11 | organic | 0 | 0 |
| S04 | U03 | 02/11 | paid | 1 | 3 |
| S05 | U04 | 03/11 | referral | 0 | 1 |
| S06 | U05 | 03/11 | organic | 1 | 2 |
| S07 | U02 | 03/11 | paid | 0 | 0 |
| S08 | U06 | 03/11 | organic | 0 | 1 |
| S09 | U07 | 04/11 | paid | 1 | 1 |
| S10 | U03 | 04/11 | referral | 0 | 0 |
| S11 | U08 | 04/11 | organic | 0 | 2 |
| S12 | U04 | 04/11 | paid | 0 | 1 |

**Quy tắc đếm trong bài:**

- `booked` là cờ **0/1**, bằng 1 nếu phiên có ít nhất một đặt thuê hợp lệ, không phải **số đặt thuê**.
- `click_count` là số **lượt nhấp** được ghi nhận, có thể là 0, 1, 2, 3... trong cùng một phiên.
- Người dùng `U01` có hai phiên, nhưng chỉ là **một người**; tương tự các người dùng quay lại.
- Ba ngày đã **đủ dữ liệu** và không có sự kiện trùng trong ví dụ. Nếu ngoài thực tế còn dữ liệu đến muộn, phải đánh giá lại độ hoàn thiện trước khi kết luận.
- Chỉ dùng dữ liệu phiên trong đúng phạm vi đã chốt; chưa áp dụng phân loại người dùng mới/cũ, bot, hủy giao dịch hay hoàn tiền.

### 2.1. Các mốc số liệu để đối soát

| Đại lượng | Kết quả |
|---|---:|
| Số phiên | **12** |
| Số người dùng phân biệt | **8** |
| Phiên có đặt thuê | **4** |
| Người dùng có ít nhất một phiên đặt thuê | **4** |
| Tổng lượt nhấp nút | **14** |
| Phiên có ít nhất một lượt nhấp | **9** |
| Phiên không có lượt nhấp | **3** |
| Số ngày quan sát đầy đủ | **3** |

Những con số này là **kiểm tra nhất quán** cho các phép tính phía sau. Không được cộng số người dùng phân biệt theo ngày để thay cho số người dùng phân biệt của cả ba ngày, vì người dùng có thể xuất hiện ở nhiều ngày.

## 3. Tần số và tần suất tương đối theo nhóm

### 3.1. Theo kênh truy cập

| Kênh | Tần số: số phiên | Tần suất tương đối: số phiên / 12 | Phiên có đặt thuê | Tỷ lệ đặt thuê trong kênh |
|---|---:|---:|---:|---:|
| organic | 5 | 41,67% | 2 | 2/5 = **40%** |
| paid | 5 | 41,67% | 2 | 2/5 = **40%** |
| referral | 2 | 16,67% | 0 | 0/2 = **0%** |
| **Tổng** | **12** | **100%** | **4** | 4/12 = **33,33%** |

Ở cột “tần suất tương đối”, mẫu số là **12 phiên trên tất cả các kênh**. Ở cột “tỷ lệ đặt thuê trong kênh”, mẫu số là **số phiên của riêng kênh đó**. Hai cột đều hiển thị phần trăm nhưng đo **hai câu hỏi khác nhau**:

- `5/12`: “Bao nhiêu phần của toàn bộ phiên thuộc kênh `paid`?”
- `2/5`: “Trong các phiên `paid`, bao nhiêu phần có đặt thuê?”

**Chú ý cộng tỷ lệ:** Không tính tỷ lệ đặt thuê toàn bộ bằng `(40% + 40% + 0%)/3 = 26,67%`, vì các kênh có số phiên không bằng nhau. Giá trị đúng là:

\[
\frac{2+2+0}{5+5+2}=\frac4{12}=33{,}33\%.
\]

Giá trị này cũng bằng **trung bình có trọng số** của tỷ lệ các kênh với trọng số theo số phiên: `(5/12)\times40\%+(5/12)\times40\%+(2/12)\times0\%`.

### 3.2. Phân phối tần số số lượt nhấp trên mỗi phiên

Vì `click_count` có thể lớn hơn 1, hãy lập bảng **phân phối theo số lượt nhấp của từng phiên**:

| Số lượt nhấp trong phiên | Tần số: số phiên | Tần suất tương đối | Tần suất lũy tích |
|---|---:|---:|---:|
| 0 | 3 | 25,00% | 25,00% |
| 1 | 5 | 41,67% | 66,67% |
| 2 | 3 | 25,00% | 91,67% |
| 3 | 1 | 8,33% | 100,00% |
| **Tổng** | **12** | **100,00%** | — |

**Tần số 3 ở hàng `click_count = 0` nghĩa là có ba phiên không nhấp**, không phải “ba lượt nhấp bằng 0”. Tổng các lần nhấp là:

\[
0\times3+1\times5+2\times3+3\times1=14.
\]

**Tần suất lũy tích** ở hàng “1 lượt nhấp” bằng `(3+5)/12=66{,}67\%`: có 8 phiên nhấp **không quá 1 lần**. Đây là cách dùng tần suất lũy tích có ý nghĩa vì số nhấp là biến có thứ tự. Ngược lại, **không nên lũy tích tùy tiện các kênh `organic`, `paid`, `referral`** nếu bản thân thứ tự kênh không mang ý nghĩa.

## 4. Tỷ lệ thay đổi ra sao khi đổi đơn vị quan sát?

Cùng một bảng nguồn có thể tạo những tỷ lệ khác nhau:

### 4.1. Tỷ lệ phiên có đặt thuê

\[
\text{Session CVR}
=\frac{\text{4 phiên có booked}=1}{\text{12 phiên}}
=33{,}33\%.
\]

**Diễn giải đúng:** Trong **12 phiên hợp lệ** đã quan sát, 33,33% có ít nhất một đặt thuê hợp lệ.

### 4.2. Tỷ lệ người dùng có ít nhất một phiên đặt thuê

Bốn người dùng có đặt thuê trong ít nhất một phiên là **U01, U03, U05, U07**:

\[
\text{User conversion share}
=\frac{\text{4 người dùng có đặt thuê}}
{\text{8 người dùng phân biệt}}
=50\%.
\]

**Diễn giải đúng:** Trong **8 người dùng phân biệt** của giai đoạn, 50% có ít nhất một phiên đặt thuê.

Hai chỉ số **33,33% và 50% đều có thể đúng**, bởi một chỉ số cân mỗi **phiên**, chỉ số kia cân mỗi **người dùng**. Người dùng U01 có hai phiên và chỉ một phiên đặt thuê; họ xuất hiện hai lần trong mẫu số phiên nhưng một lần trong mẫu số người.

### 4.3. Số lượt đặt thuê trên người dùng không nhất thiết là một tỷ lệ

Trong dữ liệu này có đúng **4 phiên có đặt thuê** và **8 người dùng**, nên:

\[
\frac{\text{4 phiên có đặt thuê}}{\text{8 người dùng}}
=0{,}5\text{ phiên có đặt thuê/người dùng}.
\]

Số `0,5` **tình cờ** bằng 50% người dùng có đặt thuê của ví dụ. Nhưng đây là **một tỷ số cường độ trung bình**, không đương nhiên là tỷ lệ người dùng chuyển đổi. Nếu một người có hai phiên đặt thuê, số phiên có đặt thuê/người dùng sẽ tăng, còn **người dùng có đặt thuê vẫn chỉ được đếm một lần**.

**Nguyên tắc:** Tử số và mẫu số phải cùng loại đối tượng nếu muốn diễn giải theo tỷ lệ tập con/tổng thể. Nếu tử số là **sự kiện** và mẫu số là **người**, kết quả là **sự kiện/người** hoặc một tỷ số tương đương, không nên tự chuyển thành phần trăm người dùng.

### 4.4. Vì sao cộng số người dùng theo từng ngày lại sai?

| Ngày | Số phiên | Người dùng phân biệt trong ngày | Phiên có đặt thuê |
|---|---:|---:|---:|
| 02/11 | 4 | 3 | 2 |
| 03/11 | 4 | 4 | 1 |
| 04/11 | 4 | 4 | 1 |
| **Cộng các ngày** | **12** | **11 lượt người dùng-ngày** | **4** |
| **Phân biệt trong cả 3 ngày** | — | **8 người dùng** | — |

`3+4+4=11` không phải số người duy nhất của cả giai đoạn. Người dùng `U02`, `U03`, `U04` xuất hiện ở nhiều ngày, nên khi cộng số distinct theo ngày sẽ có hiện tượng đếm lại.

Nếu KPI cần **daily active users (DAU)**, mỗi hàng ngày có số distinct riêng là đúng. Nếu KPI cần **unique active users của ba ngày**, phải tính distinct trên **toàn bộ cửa sổ**, không cộng DAU.

## 5. Xác suất quan sát: xác suất của biến cố nào và trên tập nào?

### 5.1. Xác suất thực nghiệm không tự nói về tương lai

Hãy định nghĩa phép thử: **Chọn ngẫu nhiên đều một phiên trong đúng 12 phiên đã ghi nhận**.

Gọi `B` là biến cố “phiên được chọn có đặt thuê”:

\[
\widehat P(B)=\frac4{12}=\frac13.
\]

Với phép chọn **đều trên tập hữu hạn đã quan sát**, `1/3` là xác suất **chính xác của phép chọn đó**. Nếu dùng nó để dự báo một phiên mới ngoài tập, `1/3` chỉ là **ước lượng thực nghiệm**, và chất lượng của ước lượng phụ thuộc vào dữ liệu có đại diện cho các phiên tương lai hay không.

Các yếu tố có thể khiến ước lượng kém đại diện:

- Dữ liệu chỉ gồm **ba ngày**, có thể không bao phủ biến động ngày trong tuần hoặc mùa vụ.
- Phiên từ cùng một người dùng có thể **phụ thuộc nhau**, không phải mọi dòng đều là quan sát độc lập trong suy luận thống kê.
- Phiên có thể được thu thập theo một kênh hoặc một phiên bản sản phẩm đặc biệt.
- Một số sự kiện có thể **đến muộn**, bị mất tracking hoặc bị ghi trùng.
- Sản phẩm, giá, nguồn cung hay phân bổ kênh có thể thay đổi sau ba ngày.

Không đọc `33,33%` thành “một người dùng mới có xác suất đặt thuê 33,33%” khi đơn vị phân tích ban đầu là **phiên**.

### 5.2. Xác suất thực nghiệm có điều kiện

Gọi `C` là biến cố “phiên có ít nhất một lượt nhấp”. Trong dữ liệu:

- Có **9 phiên** thuộc `C`.
- Trong 9 phiên đó, có **4 phiên có đặt thuê**.
- Có **4 phiên có đặt thuê**, và **cả 4 phiên đều nhấp ít nhất một lần**.

Khi đó:

\[
\widehat P(B\mid C)=\frac4{9}
\approx44{,}44\%,
\]

\[
\widehat P(C\mid B)=\frac4{4}=100\%.
\]

Đây là **hai xác suất khác nhau**:

- `\widehat P(B\mid C)`: Trong các phiên đã nhấp, bao nhiêu phiên có đặt thuê?
- `\widehat P(C\mid B)`: Trong các phiên đã đặt thuê, bao nhiêu phiên từng nhấp?

**Không hoán đổi điều kiện.** Sự kiện điều kiện ở mẫu số quyết định tập đối tượng được xét. Ngoài ra, kết quả `100%` trong chỉ bốn phiên có đặt thuê **không chứng minh nhấp là điều kiện bắt buộc cho mọi phiên tương lai**, và càng không chứng minh thao tác nhấp **gây ra** đặt thuê.

### 5.3. Xác suất bằng 0 trong mẫu không có nghĩa biến cố bất khả thi

Trong hai phiên `referral`, không phiên nào đặt thuê:

\[
\widehat P(B\mid\text{referral})=0/2=0.
\]

**Đúng:** “Tỷ lệ đặt thuê quan sát của `referral` trong hai phiên mẫu là 0%.”

**Sai:** “Kênh `referral` không bao giờ có đặt thuê.” Với mẫu số chỉ bằng 2, dữ liệu quá ít để kết luận xác suất trong quần thể bằng 0.

Trong dự báo hoặc kiểm định, cần xem **quy mô mẫu, thời gian quan sát, mức biến động và phương pháp ước lượng độ bất định**. Khi nhiều phiên thuộc cùng người dùng, việc giả định 12 quan sát độc lập cũng có thể khiến ước lượng độ bất định quá lạc quan.

## 6. Tần suất theo thời gian và theo mức tiếp xúc

### 6.1. Lượt nhấp mỗi ngày

Theo bảng ví dụ:

| Ngày | Phiên | Phiên có đặt thuê | Tổng lượt nhấp | Lượt nhấp/ngày |
|---|---:|---:|---:|---:|
| 02/11 | 4 | 2 | 6 | 6 |
| 03/11 | 4 | 1 | 4 | 4 |
| 04/11 | 4 | 1 | 4 | 4 |
| **Tổng** | **12** | **4** | **14** | — |

Trung bình cả ba ngày:

\[
\text{Lượt nhấp/ngày}=\frac{14}{3}
\approx4{,}67.
\]

Đây là **mức trung bình quan sát được theo ngày**. Với ví dụ, cả ba ngày đều được quan sát đầy đủ. Nếu một ngày chỉ có dữ liệu nửa buổi, không nên coi nó là một ngày phơi nhiễm đầy đủ mà không điều chỉnh hoặc gắn nhãn chưa hoàn thiện.

### 6.2. Lượt nhấp trên phiên và tỷ lệ phiên có nhấp

\[
\text{Lượt nhấp/phiên}=\frac{14}{12}
\approx1{,}17\text{ lượt/phiên}.
\]

Trong khi đó:

\[
\text{Tỷ lệ phiên có nhấp}=\frac9{12}=75\%.
\]

Hai số trả lời hai câu hỏi:

1. “Một phiên tạo ra bao nhiêu lượt nhấp **trung bình**?” → **1,17 lượt/phiên**.
2. “Bao nhiêu phần trăm phiên **có ít nhất một lượt nhấp**?” → **75%**.

Số lượt/phiên có thể lớn hơn 1 vì một phiên có thể phát sinh nhiều nhấp; còn tỷ lệ phiên có nhấp **không vượt 100%**.

### 6.3. Vì sao suất xảy ra không phải xác suất?

Nếu một website có 130 lượt nhấp trong 100 phiên, kết quả **1,3 lượt/phiên** hoàn toàn hợp lệ. Nhưng không thể gọi đó là “xác suất nhấp 130%”.

Để tính **xác suất thực nghiệm một phiên có ít nhất một nhấp**, phải đổi tử số thành **số phiên thỏa biến cố** và mẫu số thành **số phiên đủ điều kiện**, ví dụ 75/100 phiên có nhấp → 75%.

Tương tự, số lỗi trên 1.000 yêu cầu API là **suất lỗi theo số lần phát sinh** nếu một yêu cầu có thể tạo nhiều lỗi; chỉ khi đếm **số yêu cầu có lỗi** mới là tỷ lệ yêu cầu gặp lỗi.

### 6.4. Chọn mẫu số phơi nhiễm phù hợp

| Câu hỏi | Tử số | Mẫu số | Đơn vị báo cáo |
|---|---|---|---|
| Một ngày có bao nhiêu lượt nhấp trung bình? | Tổng click event | Số ngày dữ liệu đầy đủ | Lượt/ngày |
| Một phiên tạo ra bao nhiêu click? | Tổng click event | Tổng phiên đủ điều kiện | Lượt/phiên |
| Một người dùng có bao nhiêu phiên? | Tổng phiên | Người dùng phân biệt | Phiên/người |
| Tỷ lệ phiên có ít nhất một click? | Phiên có click ≥ 1 | Tổng phiên đủ điều kiện | % phiên |
| Xác suất thực nghiệm một phiên có booking? | Phiên có booking | Tổng phiên đủ điều kiện | 0–1 hoặc % |
| Số sự cố trong 1.000 giờ máy chủ? | Tổng sự cố | Tổng giờ hệ thống được quan sát | Sự cố/1.000 giờ |

Khi đo mức độ hoạt động thay đổi theo thời gian, **đơn vị phơi nhiễm** rất quan trọng. Ví dụ 100 lượt nhấp trong một ngày có 1.000 phiên và 100 lượt nhấp trong một ngày có 100 phiên là cùng **lượt/ngày**, nhưng rất khác **lượt/phiên**.

## 7. Code Python/pandas tự chứa và kết quả kiểm tra

Đoạn mã dưới đây dựng chính bộ 12 phiên trong bài. Các câu `assert` kiểm tra ý nghĩa dữ liệu và những tổng số quan trọng trước khi dùng kết quả cho EDA.

### 7.1. Chuẩn bị dữ liệu

```python
import pandas as pd

rows = [
    ("S01", "U01", "2026-11-02", "organic",  1, 2),
    ("S02", "U02", "2026-11-02", "paid",     0, 1),
    ("S03", "U01", "2026-11-02", "organic",  0, 0),
    ("S04", "U03", "2026-11-02", "paid",     1, 3),
    ("S05", "U04", "2026-11-03", "referral", 0, 1),
    ("S06", "U05", "2026-11-03", "organic",  1, 2),
    ("S07", "U02", "2026-11-03", "paid",     0, 0),
    ("S08", "U06", "2026-11-03", "organic",  0, 1),
    ("S09", "U07", "2026-11-04", "paid",     1, 1),
    ("S10", "U03", "2026-11-04", "referral", 0, 0),
    ("S11", "U08", "2026-11-04", "organic",  0, 2),
    ("S12", "U04", "2026-11-04", "paid",     0, 1),
]

df = pd.DataFrame(
    rows,
    columns=[
        "session_id", "user_id", "date_local",
        "channel", "booked", "click_count"
    ]
)
df["date_local"] = pd.to_datetime(df["date_local"])
df["clicked"] = df["click_count"].gt(0)

# Grain và miền giá trị.
assert len(df) == 12
assert df["session_id"].is_unique
assert df["booked"].isin([0, 1]).all()
assert df["click_count"].ge(0).all()

# Đối soát kết quả nêu trong bài.
assert df["user_id"].nunique() == 8
assert df["booked"].sum() == 4
assert df["click_count"].sum() == 14
assert df["clicked"].sum() == 9
assert df["date_local"].nunique() == 3
```

Trong dữ liệu sản phẩm thực, `session_id` trùng có thể xuất phát từ nhiều event thuộc một phiên. **Không xóa trùng mù quáng**: cần tạo bảng ở grain phiên, xác định cờ booking theo phiên và tổng số click hợp lệ trước khi tính tỷ lệ.

### 7.2. Tần số và tần suất tương đối theo kênh

```python
by_channel = (
    df.groupby("channel", as_index=False)
      .agg(
          sessions=("session_id", "size"),
          booked_sessions=("booked", "sum"),
          clicks=("click_count", "sum")
      )
      .sort_values("channel")
      .reset_index(drop=True)
)

by_channel["relative_frequency_pct"] = (
    100 * by_channel["sessions"] / len(df)
)
by_channel["session_cvr_pct"] = (
    100 * by_channel["booked_sessions"]
    / by_channel["sessions"]
)

print(by_channel)

assert dict(
    zip(by_channel["channel"], by_channel["sessions"])
) == {"organic": 5, "paid": 5, "referral": 2}
assert dict(
    zip(by_channel["channel"], by_channel["booked_sessions"])
) == {"organic": 2, "paid": 2, "referral": 0}
assert dict(
    zip(by_channel["channel"], by_channel["clicks"])
) == {"organic": 7, "paid": 6, "referral": 1}

assert by_channel["sessions"].sum() == 12
assert by_channel["booked_sessions"].sum() == 4
```

### 7.3. Tần số và tần suất tương đối của `click_count`

```python
distribution = (
    df["click_count"].value_counts()
      .sort_index()
      .rename_axis("click_count")
      .reset_index(name="session_frequency")
)

distribution["relative_frequency"] = (
    distribution["session_frequency"] / len(df)
)
distribution["cumulative_frequency"] = (
    distribution["relative_frequency"].cumsum()
)

print(distribution)

assert dict(
    zip(distribution["click_count"],
        distribution["session_frequency"])
) == {0: 3, 1: 5, 2: 3, 3: 1}
assert distribution["session_frequency"].sum() == 12
```

**Đọc cột đúng cách:** `session_frequency` đếm **phiên nằm ở mỗi mức số nhấp**. Nó **không** phải số lần nhấp. Để lấy tổng lượt nhấp, phải dùng `SUM(click_count)` hoặc tích mức số nhấp với tần số như mục 3.

### 7.4. Xác suất quan sát và các biến cố có điều kiện

```python
# Mọi phiên có trọng số bằng nhau trong tập thực nghiệm.
p_booked = df["booked"].mean()
p_clicked = df["clicked"].mean()

# P(booked | clicked) = 4/9.
p_booked_given_clicked = (
    df.loc[df["clicked"], "booked"].mean()
)

# P(clicked | booked) = 4/4.
p_clicked_given_booked = (
    df.loc[df["booked"].eq(1), "clicked"].mean()
)

# Tỷ lệ người dùng có ít nhất một phiên đặt thuê.
users_who_booked = df.loc[
    df["booked"].eq(1), "user_id"
].nunique()
user_conversion_share = users_who_booked / df["user_id"].nunique()

assert abs(p_booked - 4/12) < 1e-12
assert abs(p_clicked - 9/12) < 1e-12
assert abs(p_booked_given_clicked - 4/9) < 1e-12
assert p_clicked_given_booked == 1
assert users_who_booked == 4
assert user_conversion_share == 0.5

print({
    "session_conversion_rate": round(p_booked * 100, 2),
    "session_click_rate": round(p_clicked * 100, 2),
    "p_booked_given_clicked": round(
        p_booked_given_clicked * 100, 2
    ),
    "unique_user_conversion_rate": round(
        user_conversion_share * 100, 2
    )
})
```

Kỳ vọng: **33,33%**, **75%**, **44,44%** và **50%** theo thứ tự trong phần in. Mỗi phần trăm cần đi cùng **định nghĩa biến cố và mẫu số**.

### 7.5. Tần suất theo thời gian và kiểm tra trùng người dùng

```python
by_day = (
    df.groupby("date_local", as_index=False)
      .agg(
          sessions=("session_id", "size"),
          unique_users=("user_id", "nunique"),
          booked_sessions=("booked", "sum"),
          clicks=("click_count", "sum")
      )
)

by_day["session_cvr_pct"] = (
    100 * by_day["booked_sessions"] / by_day["sessions"]
)
print(by_day)

clicks_per_day = (
    df["click_count"].sum() / df["date_local"].nunique()
)
clicks_per_session = df["click_count"].mean()
sessions_with_click_pct = 100 * df["clicked"].mean()

assert by_day["sessions"].tolist() == [4, 4, 4]
assert by_day["unique_users"].tolist() == [3, 4, 4]
assert by_day["booked_sessions"].tolist() == [2, 1, 1]
assert by_day["clicks"].tolist() == [6, 4, 4]
assert by_day["unique_users"].sum() == 11
assert df["user_id"].nunique() == 8
assert abs(clicks_per_day - 14/3) < 1e-12
assert abs(clicks_per_session - 14/12) < 1e-12
assert sessions_with_click_pct == 75
```

Đoạn code chỉ gọi `nunique()` theo ngày trên một bảng đã đúng grain phiên. Trong dữ liệu thật cần xác nhận **ngày địa phương**, loại trừ sự kiện bot nếu có chính sách và kiểm tra `click_count` có đang đếm trùng sự kiện gửi lại hay không.

## 8. Ví dụ tương đương bằng R

Đoạn mã dùng **base R**, không cần package bổ sung. Nó tạo lại cùng 12 phiên để kiểm tra cả tần số, tỷ lệ, xác suất thực nghiệm và suất sự kiện.

### 8.1. Khởi tạo và đối soát

```r
d <- data.frame(
  session_id = sprintf("S%02d", 1:12),
  user_id = c(
    "U01", "U02", "U01", "U03",
    "U04", "U05", "U02", "U06",
    "U07", "U03", "U08", "U04"
  ),
  date_local = as.Date(c(
    rep("2026-11-02", 4),
    rep("2026-11-03", 4),
    rep("2026-11-04", 4)
  )),
  channel = c(
    "organic", "paid", "organic", "paid",
    "referral", "organic", "paid", "organic",
    "paid", "referral", "organic", "paid"
  ),
  booked = c(1L, 0L, 0L, 1L, 0L, 1L,
             0L, 0L, 1L, 0L, 0L, 0L),
  click_count = c(2L, 1L, 0L, 3L, 1L, 2L,
                  0L, 1L, 1L, 0L, 2L, 1L),
  stringsAsFactors = FALSE
)

d$clicked <- d$click_count > 0L

stopifnot(
  nrow(d) == 12L,
  !anyDuplicated(d$session_id),
  length(unique(d$user_id)) == 8L,
  sum(d$booked) == 4L,
  sum(d$click_count) == 14L,
  sum(d$clicked) == 9L
)
```

### 8.2. Tần số, tần suất tương đối, tỷ lệ

```r
# Tần số theo kênh và tần suất tương đối.
counts <- table(d$channel)
rel_freq <- prop.table(counts)

print(counts)
print(round(100 * rel_freq, digits = 2))

# Tổng hợp về grain một dòng/kênh.
d$one_session <- 1L
by_channel <- aggregate(
  cbind(one_session, booked, click_count) ~ channel,
  data = d,
  FUN = sum
)
names(by_channel)[
  names(by_channel) == "one_session"
] <- "sessions"

by_channel$session_cvr <- (
  by_channel$booked / by_channel$sessions
)

print(by_channel)
stopifnot(
  sum(by_channel$sessions) == 12L,
  sum(by_channel$booked) == 4L
)

# Phân phối số lượt nhấp trên một phiên.
click_distribution <- table(
  factor(d$click_count, levels = 0:3)
)
print(click_distribution)
print(prop.table(click_distribution))
```

`table(d$channel)` trả tần số tuyệt đối, còn `prop.table(table(...))` trả tần suất tương đối theo tổng số quan sát. Việc in phần trăm là `100 * prop.table(...)`, không thay đổi bản chất chỉ số.

### 8.3. Xác suất quan sát và suất sự kiện

```r
# Với biến 0/1, mean bằng tỷ lệ 1 trong mẫu.
p_booked <- mean(d$booked)
p_clicked <- mean(d$clicked)

p_booked_given_clicked <- mean(
  d$booked[d$clicked]
)
p_clicked_given_booked <- mean(
  d$clicked[d$booked == 1L]
)

users_who_booked <- length(
  unique(d$user_id[d$booked == 1L])
)
unique_user_conversion <- (
  users_who_booked / length(unique(d$user_id))
)

clicks_per_day <- (
  sum(d$click_count) / length(unique(d$date_local))
)
clicks_per_session <- mean(d$click_count)

stopifnot(
  isTRUE(all.equal(p_booked, 4/12)),
  isTRUE(all.equal(p_clicked, 9/12)),
  isTRUE(all.equal(p_booked_given_clicked, 4/9)),
  p_clicked_given_booked == 1,
  unique_user_conversion == 0.5,
  isTRUE(all.equal(clicks_per_day, 14/3)),
  isTRUE(all.equal(clicks_per_session, 14/12))
)

print(list(
  session_cvr = p_booked,
  user_conversion = unique_user_conversion,
  p_booked_given_clicked = p_booked_given_clicked,
  clicks_per_day = clicks_per_day,
  clicks_per_session = clicks_per_session
))
```

**Ghi nhớ khi dùng R:** `mean(x)` với `x` là vector 0/1 hoặc logic (TRUE/FALSE) tạo tỷ lệ của giá trị 1/TRUE **trong các phần tử đang được xét**. Khi có giá trị `NA`, phải chốt chính sách loại/giữ dữ liệu thiếu. `mean(x, na.rm=TRUE)` đổi **mẫu số** thành số quan sát không thiếu; nó không thể tự chứng minh những giá trị thiếu giống các giá trị quan sát.

## 9. Những sai lầm hay gặp khi báo cáo thống kê mô tả

### 9.1. Không ghi mẫu số, chỉ ghi phần trăm

“Chuyển đổi 50%” có thể là:

- 1/2 phiên có đặt thuê.
- 50/100 phiên có đặt thuê.
- 4/8 người dùng có ít nhất một phiên đặt thuê.

Ba trường hợp có cùng **50%** nhưng **độ ổn định và ý nghĩa nghiệp vụ khác nhau**. Một dashboard nên đi kèm tối thiểu `n/N`, đơn vị và kỳ, không chỉ một phần trăm làm tròn.

### 9.2. Lấy số sự kiện chia số phiên rồi gọi là xác suất

Lấy 14 lượt nhấp chia 12 phiên cho **1,17 lượt/phiên**. Không có cơ sở gọi đây là “117% phiên có nhấp”. Muốn tỷ lệ phiên có nhấp, phải đếm **9 phiên có `click_count >= 1`**.

### 9.3. Đổi đối tượng giữa tử và mẫu

Nếu tử số là **4 người dùng có đặt thuê**, mẫu số là **12 phiên**, phép chia `4/12` cho một tỷ số hỗn hợp **người dùng/phiên**, không phải session CVR cũng không phải user CVR. Trong ví dụ tình cờ cùng số 4 phiên có đặt thuê nên dễ không phát hiện lỗi; ở dữ liệu khác hai số có thể chênh lệch lớn.

### 9.4. Tính trung bình phần trăm nhóm mà không xét trọng số

Hai ngày giả định độc lập với bảng 12 phiên:

| Ngày | Phiên có đặt thuê | Tổng phiên | CVR |
|---|---:|---:|---:|
| A | 1 | 2 | 50% |
| B | 9 | 90 | 10% |

Trung bình không trọng số theo ngày là `(50%+10%)/2=30%`. Nhưng CVR chung của **92 phiên**:

\[
\frac{1+9}{2+90}=\frac{10}{92}
\approx10{,}87\%.
\]

Cả **30%** và **10,87%** có thể hợp lệ nếu đặt **hai câu hỏi khác nhau**: trung bình tỷ lệ của hai ngày và tỷ lệ trên tất cả phiên. Với câu hỏi kinh doanh “bao nhiêu phần trăm phiên chuyển đổi trong cả kỳ?”, phải dùng **10/92**.

### 9.5. Coi giá trị thiếu là thất bại hoặc không phát sinh

Giả sử chỉ có 10 phiên biết chắc `booked`, trong đó 4 phiên có đặt thuê, còn 2 phiên mất dữ liệu kết quả. **Không được tự ghi tỷ lệ là 4/12 = 33,33%** như thể hai phiên thiếu đều không đặt thuê. Nếu chỉ mô tả các phiên có kết quả đã xác minh, tỷ lệ của tập quan sát là **4/10 = 40%**, kèm **độ bao phủ 10/12 = 83,33%** và cảnh báo thiên lệch do thiếu dữ liệu.

Nếu thiếu dữ liệu liên quan đến nhóm người dùng, kênh hoặc trạng thái booking, tỷ lệ 40% trên các phiên đủ dữ liệu cũng **có thể thiên lệch** đối với toàn bộ 12 phiên. Xử lý thiếu phải dựa vào quy tắc nguồn và câu hỏi, không chỉ thêm `dropna()`.

### 9.6. Mẫu số bằng 0

Nếu một kênh có **0 phiên** trong ngày, phép tính `0/0` không xác định. Không hiển thị tỷ lệ chuyển đổi `0%` nếu **không có phiên đủ điều kiện**: 0% nghĩa là **có mẫu nhưng không có chuyển đổi**, còn `0/0` nghĩa là **không có cơ sở tính tỷ lệ**.

Trong pandas, R hoặc SQL, hãy có nhánh xử lý mẫu số bằng 0 (ví dụ `NaN`/`NA`/`NULL`) và tách nhãn “không có dữ liệu để tính”. Một `0` ở tử số vẫn có thể hoàn toàn hợp lệ khi **mẫu số dương**.

### 9.7. Bỏ qua thay đổi theo thời gian và tính đại diện

Tỷ lệ phiên có đặt thuê quan sát trong ba ngày có thể bị ảnh hưởng bởi:

- Ngày trong tuần, chiến dịch, mùa vụ.
- Thay đổi phiên bản tracking, định nghĩa `booked`.
- Số người dùng quay lại so với người mới.
- Event đến kho trễ hoặc kết quả đặt thuê chưa đủ cửa sổ theo dõi.

Nếu muốn ước lượng **xác suất trong tương lai**, cần thêm dữ liệu đại diện, kiểm tra sự ổn định của phân phối, báo độ bất định và xác định cách lấy mẫu/phương pháp ước lượng. Không suy ra một xác suất dự báo chuẩn từ tỷ lệ ngắn hạn mà không nêu giả định.

### 9.8. So nhóm rồi suy luận nhân quả

Trong ví dụ, hai kênh `organic` và `paid` cùng có CVR 40%, còn `referral` là 0%. Những con số này chỉ là **mô tả quan sát trên nhóm tự chọn hoặc do hệ thống phân luồng**. Chúng không chứng minh việc chuyển một phiên từ kênh này sang kênh khác sẽ làm xác suất đặt thuê thay đổi tương ứng.

Muốn kiểm định giả thuyết hoặc đánh giá tác động của một chiến dịch, cần thiết kế phân tích phù hợp, kiểm tra yếu tố gây nhiễu, độ độc lập hoặc phụ thuộc của quan sát và mức độ bất định.

## 10. Từ số mô tả sang chỉ số phục vụ quyết định kinh doanh

### 10.1. Mẫu ghi đặc tả chỉ số

Trước khi tạo dashboard hoặc feature cho mô hình dự báo, có thể ghi:

| Trường đặc tả | Ví dụ |
|---|---|
| `metric_name` | `session_booking_conversion_rate` |
| **Đơn vị quan sát** | Một phiên `session_id` hợp lệ. |
| **Tử số** | Số phiên có `booked=1`. |
| **Mẫu số** | Tổng phiên hợp lệ, đủ quan sát kết quả. |
| **Kỳ và timezone** | 02–04/11/2026, `Asia/Ho_Chi_Minh`. |
| **Cách tính** | `COUNT(DISTINCT session_id WHERE booked=1) / COUNT(DISTINCT session_id)` trên bảng đúng grain. |
| **Kết quả minh họa** | `4/12 = 33,33%`. |
| **Quy tắc dữ liệu thiếu** | Không coi thiếu `booked` là 0; báo độ bao phủ và chính sách xử lý. |
| **Snapshot** | Dữ liệu đã chốt theo mốc và thời gian nhập kho được xác nhận. |
| **Giới hạn** | Không đại diện cho xác suất người dùng mới hoặc tác động của kênh. |

Trong SQL, cách viết thực tế phụ thuộc engine và grain; **không** nên bê nguyên biểu thức mô tả `COUNT(DISTINCT session_id WHERE...)` vào SQL vì đó là **ký hiệu nghiệp vụ**, không phải cú pháp SQL chuẩn. Ví dụ cú pháp PostgreSQL minh họa:

```sql
-- session_facts đã có đúng một dòng / session_id hợp lệ,
-- booked chỉ gồm 0/1 và không có NULL trong phạm vi ví dụ.
SELECT
    COUNT(*) AS sessions,
    COUNT(*) FILTER (WHERE booked = 1) AS booked_sessions,
    COUNT(*) FILTER (WHERE booked = 1)::numeric
        / NULLIF(COUNT(*), 0) AS session_cvr
FROM session_facts
WHERE local_date >= DATE '2026-11-02'
  AND local_date <  DATE '2026-11-05';
```

**Điều kiện bắt buộc:** Tập `session_facts` phải được xác minh **đúng grain và đủ kết quả**. Nếu một phiên có nhiều event thô, `COUNT(*)` trên event table sẽ đếm sự kiện, không phải phiên. Tùy kiến trúc có thể cần khử trùng và tổng hợp theo `session_id` trước khi tính.

### 10.2. Dạng chỉ số quyết định bước phân tích tiếp theo

| Mục tiêu tiếp theo | Chỉ số phù hợp | Lưu ý |
|---|---|---|
| Theo dõi khối lượng | Số phiên, số lượt nhấp | Các số tuyệt đối phụ thuộc quy mô/độ dài kỳ. |
| So hành vi theo kênh | Tỷ lệ phiên có booking trong kênh | Mỗi kênh có mẫu số riêng, cần kiểm tra cơ cấu người dùng. |
| Khảo sát phân phối | Tần số và tần suất tương đối của `click_count` | Không nhầm mức click/phiên với số click event. |
| Ước lượng biến cố ở tập quan sát | Xác suất thực nghiệm `\widehat P(B)` | Không tự động suy ra dự báo tương lai. |
| Đo cường độ sử dụng | Click/ngày, click/phiên, phiên/người | Có đơn vị rõ; không nhất thiết bị chặn ở 100%. |
| Lập kế hoạch thí nghiệm | Tỷ lệ chuyển đổi nền, quy mô mẫu và đơn vị phân ngẫu nhiên | Phải nêu người dùng/phiên là đơn vị thử nghiệm và phụ thuộc giữa phiên. |
| Dự báo | Số lượng hoặc tỷ lệ theo thời gian | Dữ liệu phải đủ kỳ, định nghĩa ổn định, không rò rỉ tương lai. |

**Thông điệp cho người ra quyết định:** Một con số phần trăm đẹp nhưng thiếu mẫu số, định nghĩa và mốc thời gian có thể ít hữu ích hơn một bảng đơn giản nêu **số quan sát, số trường hợp và điều kiện đo**.

## 11. Bài tập tự luyện

### Bài 1 — Phân loại các con số

Với bộ 12 phiên ở mục 2, hãy cho biết mỗi phát biểu sau là tần số tuyệt đối, tần suất tương đối/tỷ lệ, xác suất thực nghiệm hay suất theo mức phơi nhiễm:

1. Có `5` phiên thuộc kênh `paid`.
2. `5/12` phiên thuộc kênh `paid`.
3. Nếu chọn đều một phiên trong tập dữ liệu, xác suất chọn được phiên `paid` là `5/12`.
4. Trung bình có `14/3` lượt nhấp mỗi ngày.

### Bài 2 — Số nhấp và số phiên có nhấp

Tính tổng số lượt nhấp, số phiên có ít nhất một nhấp, tỷ lệ phiên có nhấp, và lượt nhấp trung bình trên một phiên. Vì sao không nên gọi `14/12` là xác suất nhấp?

### Bài 3 — Cùng là “tỷ lệ chuyển đổi”, khác mẫu số

Tính tỷ lệ **phiên** có booking và tỷ lệ **người dùng phân biệt** có ít nhất một phiên booking. Chỉ ra danh sách người dùng được đếm ở tử số tỷ lệ người dùng. Giải thích lý do hai kết quả khác nhau.

### Bài 4 — Xác suất có điều kiện

Gọi `B` là phiên có booking và `C` là phiên có click. Tính `\widehat P(B\mid C)` và `\widehat P(C\mid B)`. Vì sao hai đại lượng không bằng nhau và vì sao giá trị 100% trong bộ mẫu không chứng minh quy luật cho mọi phiên tương lai?

### Bài 5 — Không trọng số hay có trọng số?

Kênh `organic` có `2/5` phiên đặt thuê, `paid` có `2/5`, `referral` có `0/2`. Tính tỷ lệ trung bình **không trọng số theo ba kênh** và tỷ lệ chuyển đổi **chung của 12 phiên**. Hai chỉ số đo cùng một câu hỏi không?

### Bài 6 — Thiếu dữ liệu và mẫu số

Một tập có 12 phiên: `booked` của 10 phiên đã được xác nhận, trong đó 4 phiên có booking; hai phiên còn lại thiếu dữ liệu kết quả. Hãy tính tỷ lệ trong **các phiên đã có kết quả**, độ bao phủ của dữ liệu và giải thích vì sao không được mặc nhiên coi tỷ lệ của cả 12 phiên là `4/12`.

### Bài 7 — Khác biệt giữa 0 và không có mẫu

Trong ngày A có 2 phiên và 0 phiên booking; ngày B không có phiên nào. Tỷ lệ phiên booking của ngày A và ngày B là bao nhiêu? Nếu ngày B thực chất bị mất tracking thì cần hiển thị thế nào?

### Bài 8 — Bài toán phân bố theo ngày

Từ 12 phiên, số người dùng phân biệt các ngày lần lượt là `3, 4, 4`. Tổng người dùng phân biệt toàn kỳ là bao nhiêu? Vì sao không lấy `3+4+4` làm số người dùng ba ngày?

### Bài 9 — Thiết kế chỉ số sự cố

Một dịch vụ ghi nhận **130 thông báo lỗi** trong **100 request**. Một request có thể tạo nhiều thông báo lỗi, và kiểm tra thấy **20 request có ít nhất một lỗi**. Hãy tính:

1. Thông báo lỗi/request.
2. Tỷ lệ request có lỗi.
3. Trong hai đại lượng, đại lượng nào có thể vượt 100% nếu thay đổi dữ liệu?

### Bài 10 — Diễn giải có căn cứ

Một đồng nghiệp viết: “Kênh `referral` có xác suất chuyển đổi bằng 0 nên nên dừng kênh này.” Chỉ ra ít nhất ba vấn đề về thống kê hoặc logic ra quyết định và viết lại thành một kết luận mô tả thận trọng hơn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** (1) **Tần số tuyệt đối**: 5 phiên. (2) **Tần suất tương đối hoặc tỷ lệ nhóm phiên**: `5/12≈41,67%`. (3) **Xác suất thực nghiệm** với phép chọn đều trên 12 phiên: `5/12`. (4) **Suất sự kiện**: `14/3≈4,67 lượt/ngày`.

**Bài 2.** Tổng **14 lượt nhấp**; có **9 phiên nhấp**, tỷ lệ `9/12=75%`; trung bình `14/12≈1,17 lượt/phiên`. Một phiên có thể nhấp nhiều lần, nên `14/12` không phải xác suất và có thể vượt 1.

**Bài 3.** Session CVR: `4/12=33,33%`. User conversion share: `4/8=50%`. Người dùng ở tử số là **U01, U03, U05, U07**. Số phiên/người không đều; tỷ lệ phiên và tỷ lệ người dùng có đơn vị quan sát khác nhau.

**Bài 4.** Có 9 phiên nhấp, 4 phiên vừa nhấp vừa booking: `\widehat P(B\mid C)=4/9≈44,44%`. Có 4 phiên booking và tất cả đều nhấp: `\widehat P(C\mid B)=4/4=100%`. Đổi điều kiện là đổi mẫu số; kết quả mẫu nhỏ không chứng minh xác suất tương lai bằng 100% hay quan hệ nhân quả.

**Bài 5.** Trung bình ba tỷ lệ kênh không trọng số `(40%+40%+0%)/3≈26,67%`. Tỷ lệ trên toàn bộ phiên `(2+2+0)/(5+5+2)=4/12≈33,33%`. Hai kết quả trả hai câu hỏi: trung bình tỷ lệ của một kênh được chọn đều và tỷ lệ của một phiên được chọn đều.

**Bài 6.** Trong 10 phiên đã xác minh: `4/10=40%`. Độ bao phủ: `10/12≈83,33%`. Hai phiên thiếu chưa biết có booking hay không; gán chúng bằng 0 làm thay đổi giả định và có thể gây thiên lệch.

**Bài 7.** Ngày A: `0/2=0%`. Ngày B: `0/0` **không xác định**, hiển thị **N/A/NULL** chứ không phải 0%. Nếu ngày B bị mất tracking thì còn phải gắn **cờ chưa đủ dữ liệu**, không coi số phiên bằng 0 thật.

**Bài 8.** Có **8 người dùng phân biệt** trong ba ngày. Tổng `3+4+4=11` là **lượt người dùng-ngày** vì có người xuất hiện nhiều ngày.

**Bài 9.** (1) `130/100=1,3` **thông báo lỗi/request**. (2) `20/100=20%` **request có lỗi**. (3) Suất số thông báo lỗi/request có thể lớn hơn 1 (đôi khi bị viết nhầm thành trên 100%); tỷ lệ request có ít nhất một lỗi không vượt 100% nếu tử số được tính đúng là tập con mẫu số.

**Bài 10.** Cần xem **mẫu số chỉ có 2 phiên**, thời gian quan sát ngắn, thiếu bằng chứng đại diện cho các kỳ tương lai, không có đối chứng/kiểm soát cơ cấu người dùng và hiệu quả kinh doanh ngoài CVR. Có thể viết: “Trong **2 phiên `referral` quan sát được** của ví dụ, chưa có phiên đặt thuê (0/2 = 0%). Cần thêm dữ liệu đủ kỳ, kiểm tra chất lượng theo dõi và các mục tiêu chi phí/giá trị trước khi đánh giá kênh.”

</details>

## Checklist trước khi công bố chỉ số

- [ ] Đã nêu rõ **đơn vị quan sát**: phiên, người dùng, đơn, event, ngày hay giờ.
- [ ] **Tử số và mẫu số** mô tả đúng cùng tập đủ điều kiện; tỷ lệ tập con/tổng thể không bị trộn loại đối tượng.
- [ ] “**Tần suất**” được ghi rõ là **tương đối** hay **số lần trên đơn vị thời gian/tiếp xúc**.
- [ ] Đếm sự kiện lặp **khác** đếm phiên/người có ít nhất một sự kiện.
- [ ] Có `n/N` hoặc số đếm gốc bên cạnh phần trăm; không chỉ có số đã làm tròn.
- [ ] Cửa sổ thời gian, **múi giờ nghiệp vụ** và mốc chốt dữ liệu nhất quán.
- [ ] Giá trị **0 thật** được phân biệt với **mất dữ liệu** và mẫu số bằng 0.
- [ ] Không cộng distinct users của các ngày để gọi là unique users của toàn kỳ.
- [ ] Tỷ lệ tổng hợp được tính từ **tổng tử số/tổng mẫu số**, không lấy trung bình nhóm tùy tiện.
- [ ] Xác suất thực nghiệm được mô tả như **quan sát/ước lượng**, không biến thành kết luận chắc chắn về tương lai hoặc nhân quả.

## Ghi nhớ

**Tần số** trả lời “bao nhiêu?”, **tần suất tương đối** trả lời “chiếm bao nhiêu trong mẫu?”, **tỷ lệ** trả lời “bao nhiêu phần của nhóm đủ điều kiện thỏa tiêu chí?”, **xác suất quan sát** diễn giải tỷ lệ thực nghiệm cho một biến cố trên phân phối quan sát, còn **suất sự kiện** trả lời “bao nhiêu lần trên mỗi đơn vị thời gian hoặc tiếp xúc?”. Nhiều tỷ lệ, tần suất tương đối và xác suất thực nghiệm có **cùng phép chia `k/n`**, nhưng chỉ đúng khi **đơn vị quan sát, mẫu số, biến cố và cách chọn đối tượng** đã được định nghĩa chính xác. Trên dữ liệu giả định, **4/12 = 33,33% phiên có đặt thuê**, **4/8 = 50% người dùng có đặt thuê**, **9/12 = 75% phiên có nhấp**, trong khi **14/12 ≈ 1,17 lượt nhấp/phiên** là một suất, **không phải xác suất**. Hiểu đúng các khác biệt này giúp phân tích, kiểm định và dự báo trong DATA_ANALYTICS có căn cứ.
