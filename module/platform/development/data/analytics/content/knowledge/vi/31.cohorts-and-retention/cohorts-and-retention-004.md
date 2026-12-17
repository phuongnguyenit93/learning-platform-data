# Phân biệt classic retention, rolling retention và kỳ sử dụng liên tiếp

Một dashboard báo rằng **retention tuần thứ ba đạt 75%**, trong khi một báo cáo khác nói **50%** và báo cáo thứ ba chỉ có **25%**. Ba con số có thể cùng đúng trên một bộ dữ liệu. Vấn đề không nhất thiết là lỗi truy vấn: chúng có thể lần lượt đo **người có quay lại ở tuần thứ ba hoặc một tuần muộn hơn**, **người thực sự hoạt động trong tuần thứ ba**, và **người hoạt động liên tục ở cả ba tuần đầu sau khi bắt đầu sử dụng**.

Nếu nhóm sản phẩm không phân biệt ba định nghĩa này, một chiến dịch nhắc người dùng quay lại sau nhiều tuần có thể làm **rolling retention** trông tốt hơn trong khi thói quen sử dụng liên tục không cải thiện. Ngược lại, một tính năng được dùng theo chu kỳ hàng tháng có thể có **classic weekly retention** thấp nhưng vẫn đem lại giá trị lớn cho khách hàng.

Bài thuộc chương **Cohort và giữ chân** của module **DATA_ANALYTICS**. Người học sẽ chuyển câu hỏi kinh doanh thành định nghĩa đo lường có tử số, mẫu số, tuần cohort, cửa sổ quan sát và sự kiện hoạt động có ý nghĩa; từ đó tính **classic retention**, **rolling retention** và **kỳ sử dụng liên tiếp (*consecutive usage / streak*)** bằng Python/pandas, hiểu giới hạn suy luận và đề xuất bước điều tra hoặc thí nghiệm có căn cứ.

> **Phạm vi dữ liệu:** toàn bộ 12 người dùng, ngày tháng, bảng hoạt động và ví dụ so sánh hai cohort trong bài đều là **giả định phục vụ học tập**, không phải dữ liệu thực của doanh nghiệp. Không ghép các tình huống độc lập vào cohort 12 người trừ khi đề bài ghi rõ. Các quy ước “classic”, “rolling” và “streak” được định nghĩa **tường minh trong bài**, vì một số nền tảng analytics có cách đặt tên hoặc cấu hình cửa sổ khác nhau.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **cohort theo thời điểm đăng ký** với **cohort theo lần đầu có hành động giá trị**, và biết chọn đúng đối tượng.
2. Định nghĩa “active” bằng **hành vi cốt lõi có ý nghĩa**, không mặc định đăng nhập hoặc mở ứng dụng là giá trị kinh doanh.
3. Tính **classic retention tại một kỳ chính xác**: có hoạt động trong tuần \(W_k\), dù các tuần trước có bị ngắt quãng.
4. Tính **rolling retention với horizon cố định**: có ít nhất một hoạt động từ \(W_k\) đến \(W_H\).
5. Tính **strict consecutive retention từ cohort**: có hoạt động ở **tất cả các tuần** \(W_1,\ldots,W_k\).
6. Phân biệt **initial streak, current streak, longest streak** và hoạt động trở lại sau một tuần nghỉ.
7. Chứng minh và kiểm tra quan hệ **consecutive ≤ classic ≤ rolling** tại cùng \(k\), cùng cohort và horizon.
8. Giải thích vì sao **rolling retention không phải tỷ lệ hoạt động đúng tuần**, và không phải xác suất sống sót theo nghĩa thống kê nếu churn có thể đảo ngược.
9. Xử lý **cohort chưa đủ kỳ theo dõi**, dữ liệu thiếu, event đến muộn, thay đổi timezone và cửa sổ **calendar week so với anniversary window**.
10. Dùng **pandas/SQL** xây một ma trận user × period, kiểm tra event trùng, tính các chỉ số và báo cáo đúng giới hạn.

## 2. Bắt đầu bằng câu hỏi kinh doanh, không bằng tên metric

Giả sử một sản phẩm quản lý công việc muốn biết người dùng có hình thành thói quen tạo và hoàn tất công việc hay không. Những câu hỏi sau cần các chỉ số khác nhau:

| Câu hỏi | Thước đo phù hợp | Điều không thể suy ra ngay |
| --- | --- | --- |
| Trong cohort ban đầu, bao nhiêu người **có hành động giá trị ở tuần 3**? | **Classic W3** | Không cho biết họ có hoạt động liên tục W1–W3. |
| Đến sau ngưỡng tuần 3, có bao nhiêu người **còn xuất hiện ít nhất một lần** trong cửa sổ theo dõi? | **Rolling W3 đến H** | Không có nghĩa họ dùng sản phẩm **trong chính tuần 3**. |
| Bao nhiêu người dùng **mọi tuần từ W1 đến W3**, không bỏ sót tuần nào? | **Initial consecutive W3** | Không bao gồm người đã rời một tuần rồi quay lại. |
| Bao nhiêu người **vừa quay lại sau một tuần không hoạt động**? | **Reactivation from previous week** | Không đồng nghĩa có thói quen sử dụng đều. |
| Bao nhiêu người có **ít nhất ba tuần dùng liên tục ở bất kỳ thời điểm nào**? | **Longest streak ≥ 3** | Không bắt buộc ba tuần đó bắt đầu ngay sau cohort. |
| Người dùng có hoạt động trong **hai tuần cuối vừa qua** không? | **Current streak ≥ 2 tại mốc cuối** | Không phản ánh toàn bộ lịch sử trước đó. |

Các câu hỏi liên quan nhưng **không đồng nhất**. Hãy chọn metric từ hành vi và quyết định cần hỗ trợ, rồi mới đặt tiêu đề biểu đồ.

## 3. Chọn cohort, đơn vị và hành vi hoạt động

Trong ví dụ chính:

- **Đơn vị phân tích:** `user_id` duy nhất; một người có nhiều thiết bị hoặc nhiều event trong tuần vẫn chỉ tính **một người active**.
- **Cohort:** 12 người thực hiện **hành động giá trị đầu tiên** trong tuần bắt đầu **07/09/2026 (UTC)**.
- **Hoạt động có ý nghĩa:** ít nhất một event backend `core_action_completed` hợp lệ trong một tuần. Đây là event được giả định phản ánh công việc thực sự hoàn tất.
- **W0:** tuần **07/09–13/09/2026**; tất cả 12 người active vì cohort được tạo từ **lần đầu có hành động giá trị**.
- **W1…W6:** sáu tuần lịch tiếp theo, từ **14/09 đến hết 25/10/2026**.
- **Thời điểm chốt:** **26/10/2026 00:00 UTC** sau khi toàn bộ W6 kết thúc, giả định event ingestion/backfill theo SLA đã hoàn tất.
- **Horizon rolling:** cố định ở **H = 6**. Mọi công thức rolling trong bài chỉ xét \(W_k,\ldots,W_6\), không tính hoạt động sau W6.

> Nếu định nghĩa cohort bằng **ngày đăng ký** thay vì lần đầu có hành động giá trị, W0 **không đương nhiên có 100% active**. Đặt W0=100% trong biểu đồ signup cohort mà sự kiện hoạt động khác signup sẽ che mất giai đoạn activation.

### 3.1. Vì sao cần một hành vi hoạt động có ý nghĩa?

Đăng nhập chỉ chứng tỏ người dùng mở sản phẩm. Nếu hành động quan trọng là hoàn thành công việc, việc dùng `app_opened` có thể tạo retention cao dù không có công việc nào được hoàn tất. Một số sản phẩm có chu kỳ sử dụng theo tháng hoặc quý; ép họ phải active **mỗi tuần** có thể không phù hợp với giá trị sản phẩm.

Nên thống nhất **event, đơn vị, điều kiện thành công và thời gian** với product/backend:

| Thành phần | Quy ước trong bài |
| --- | --- |
| Event có ý nghĩa | `core_action_completed` do backend xác nhận. |
| Đơn vị | Người dùng duy nhất `user_id`. |
| Đếm hoạt động | `1` nếu có **ít nhất một** event hợp lệ trong tuần. |
| Mốc cohort | Tuần của **event giá trị đầu tiên**, không dùng ngày xem trang. |
| Timezone | UTC cho tuần bắt đầu thứ Hai, kết thúc trước thứ Hai kế tiếp. |
| Điều kiện đủ | User không phải tài khoản thử nghiệm/bot, xác định trước khi nhìn kết quả. |
| Trạng thái dữ liệu | Có dữ liệu đến hết W6, không có khoảng missing không được xử lý. |

## 4. Bộ dữ liệu 12 người × 7 tuần

Mỗi ô `1` nghĩa là người đó có ít nhất một `core_action_completed` hợp lệ trong tuần; `0` là **không có hoạt động** sau khi dữ liệu của tuần đã được đối soát đầy đủ. Các số 0 **không phải null do pipeline thiếu**.

| User | W0 | W1 | W2 | W3 | W4 | W5 | W6 |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **U01** | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| **U02** | 1 | 1 | 1 | 1 | 1 | 0 | 0 |
| **U03** | 1 | 1 | 0 | 1 | 0 | 1 | 0 |
| **U04** | 1 | 0 | 1 | 0 | 1 | 0 | 1 |
| **U05** | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| **U06** | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| **U07** | 1 | 0 | 0 | 0 | 1 | 1 | 0 |
| **U08** | 1 | 1 | 0 | 0 | 0 | 0 | 0 |
| **U09** | 1 | 0 | 1 | 1 | 1 | 0 | 0 |
| **U10** | 1 | 1 | 1 | 1 | 0 | 0 | 1 |
| **U11** | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| **U12** | 1 | 0 | 0 | 0 | 0 | 1 | 1 |
| **Tổng active từng tuần** | **12** | **6** | **6** | **6** | **5** | **4** | **4** |

Chính sự khác biệt giữa **U01 dùng đều**, **U03/U04/U05 rời rồi trở lại**, **U11 chỉ có W0** và **U12 quay lại rất muộn** làm nổi bật sự khác nhau giữa các metric.

### 4.1. Cohort có N = 12 ở mọi mẫu số

Trong phần tính chính, mẫu số **luôn là 12 người ban đầu**:

\[
N_0=12.
\]

Không lấy số người active ở W2 làm mẫu số retention W3 nếu đang báo **cohort retention**. Phép chia **6/6** có thể là một **chuyển tiếp có điều kiện** trên tập người W2, nhưng nó không phải tỷ lệ cohort W3; hơn nữa không phải tất cả người W2 đều giống người W3.

## 5. Classic retention: có hoạt động đúng kỳ Wk

Đặt biến:

\[
A_{i,k}=
\begin{cases}
1, & \text{nếu người }i\text{ có hoạt động ở tuần }W_k,\\
0, & \text{nếu không, khi tuần đã chốt dữ liệu}.
\end{cases}
\]

**Classic retention** tại Wk:

\[
\boxed{
R_{\mathrm{classic}}(k)
=\frac{\sum_{i=1}^{N_0}A_{i,k}}{N_0}.
}
\]

Đây là **retention theo kỳ chính xác (*period-specific retention*)**. Chỉ quan tâm **có active ở tuần Wk không**, không yêu cầu tuần trước cũng active.

Từ bảng:

| Kỳ | Active users | Classic retention |
| --- | ---: | ---: |
| W0 | 12 | **100,00%** |
| W1 | 6 | **50,00%** |
| W2 | 6 | **50,00%** |
| W3 | 6 | **50,00%** |
| W4 | 5 | **41,67%** |
| W5 | 4 | **33,33%** |
| W6 | 4 | **33,33%** |

### 5.1. Tại W3, ai được tính?

Người active W3 là:

**U01, U02, U03, U05, U09, U10**.

\[
R_{\mathrm{classic}}(3)
=\frac{6}{12}
=\boxed{50{,}00\%}.
\]

U03 đã **vắng W2** nhưng trở lại W3; U05 vắng **W1, W2** và trở lại W3; U09 vắng W1 rồi dùng W2, W3. Cả ba **được tính** vào classic W3.

### 5.2. Classic retention có thể tăng ở kỳ sau

Khi người dùng có thể ngừng rồi quay lại, classic W4 không nhất thiết ≤ classic W5, hoặc classic W2 không nhất thiết ≤ classic W3. Những tập active của hai kỳ **không lồng nhau**. Một chiến dịch reactivation có thể làm **classic W5 cao hơn W4** dù initial streak đã bị đứt từ lâu.

Trong chính bảng học tập, classic W1–W3 đều bằng **50%**, nhưng **không phải cùng sáu người**. Chỉ nhìn đường tỷ lệ phẳng sẽ bỏ qua việc người rời đi và người quay lại **thay thế nhau**.

## 6. Rolling retention: có hoạt động tại hoặc sau ngưỡng Wk

Với **horizon H = 6 cố định**, một người đạt rolling Wk nếu họ có ít nhất một hoạt động trong **Wk, W(k+1), …, W6**:

\[
\boxed{
R_{\mathrm{rolling}}(k;H)
=\frac{1}{N_0}
\sum_{i=1}^{N_0}
\mathbf{1}\left(
\sum_{j=k}^{H}A_{i,j}>0
\right),\quad H=6.
}
\]

Nói cách khác, rolling W3 trả lời:

> Trong số 12 người thuộc cohort ban đầu, bao nhiêu người **còn có ít nhất một hoạt động từ W3 tới hết W6**?

**Không phải:** “Bao nhiêu người đã dùng sản phẩm trong tất cả các tuần từ W3 đến W6?”; cũng **không phải:** “Bao nhiêu người dùng trong chính W3?”.

### 6.1. Đếm rolling bằng tuần hoạt động cuối cùng

Nếu \(L_i\) là **tuần active cuối cùng được quan sát trong W0–W6** của người i, thì:

\[
R_{\mathrm{rolling}}(k;6)
=\frac{\#\{i:L_i\ge k\}}{12}.
\]

Ví dụ:

- U01 có hoạt động cuối ở **W6** ⇒ thuộc rolling W1 đến W6.
- U02 hoạt động cuối ở **W4** ⇒ thuộc rolling W1 đến W4, **không** thuộc rolling W5.
- U05 hoạt động cuối ở **W3** ⇒ thuộc rolling W1, W2 và W3 dù **không active W1/W2**.
- U11 hoạt động cuối ở **W0** ⇒ không thuộc rolling W1 trở đi.

Đây là lý do rolling retention có thể **cao hơn nhiều** classic tại cùng ngưỡng kỳ.

### 6.2. Kết quả rolling trên cả sáu tuần

| Ngưỡng | Có ít nhất một hoạt động từ ngưỡng đến W6 | Rolling retention |
| --- | ---: | ---: |
| W0 | 12 | **100,00%** |
| W1 | 11 | **91,67%** |
| W2 | 10 | **83,33%** |
| W3 | 9 | **75,00%** |
| W4 | 8 | **66,67%** |
| W5 | 6 | **50,00%** |
| W6 | 4 | **33,33%** |

Tại W3, **9** người có ít nhất một activity trong W3–W6: U01, U02, U03, U04, U05, U07, U09, U10, U12.

\[
R_{\mathrm{rolling}}(3;6)
=\frac{9}{12}
=\boxed{75{,}00\%}.
\]

Trong đó **U04, U07, U12** không active ở chính W3 nhưng vẫn thuộc rolling W3 do có activity về sau.

### 6.3. Vì sao rolling không tăng theo k khi H cố định?

Khi tăng ngưỡng từ W3 sang W4, tập tuần được phép hoạt động giảm từ **W3–W6** xuống **W4–W6**. Bởi vậy tập người rolling W4 là **tập con** rolling W3:

\[
R_{\mathrm{rolling}}(k+1;H)
\le R_{\mathrm{rolling}}(k;H).
\]

Một đồ thị rolling được tính **cùng horizon, cùng cohort, cùng định nghĩa** mà **tăng** từ W3 sang W4 là dấu hiệu cần kiểm tra lại phép tính hoặc cohort. Tuy nhiên khi chạy dashboard vào những ngày khác nhau, dữ liệu đến muộn/cửa sổ tương lai chưa chốt có thể làm **giá trị đã công bố trước đó được cập nhật**.

### 6.4. Khác biệt với “sống sót” hoặc “không churn”

Một người hoạt động W6 nhưng vắng W1–W5 vẫn được tính rolling W1…W6. Họ không nhất thiết duy trì trạng thái active liên tục. Vì churn hoặc ngừng dùng có thể **đảo ngược**, rolling retention **không tự là survival probability của một quá trình rời bỏ vĩnh viễn**.

Không diễn giải 91,67% rolling W1 là “91,67% người dùng vẫn sử dụng ở W1”. **Classic W1 chỉ là 50%**.

## 7. Kỳ sử dụng liên tiếp từ cohort: không bỏ tuần nào

Với người dùng i đã có hoạt động ở W0 theo định nghĩa cohort, **initial consecutive retention** tại Wk yêu cầu họ active ở **mọi W1, W2, …, Wk**:

\[
\boxed{
R_{\mathrm{consecutive}}(k)
=\frac{1}{N_0}
\sum_{i=1}^{N_0}
\prod_{j=1}^{k}A_{i,j}.
}
\]

Với \(k=0\), tích rỗng được xem là 1, nên chỉ số bằng 100% trên cohort đã có hoạt động W0. **Nếu vắng bất kỳ tuần nào trước Wk, người đó không trở lại initial streak**, dù họ có dùng nhiều tuần về sau.

Kết quả:

| Kỳ | Active liên tiếp từ W1 đến Wk | Consecutive retention |
| --- | ---: | ---: |
| W0 | 12 | **100,00%** |
| W1 | 6 | **50,00%** |
| W2 | 4 | **33,33%** |
| W3 | 3 | **25,00%** |
| W4 | 2 | **16,67%** |
| W5 | 1 | **8,33%** |
| W6 | 1 | **8,33%** |

### 7.1. Ai thuộc consecutive W3?

Chỉ **U01, U02 và U10** có đủ:

\[
A_{i,1}=A_{i,2}=A_{i,3}=1.
\]

\[
R_{\mathrm{consecutive}}(3)
=\frac{3}{12}
=\boxed{25{,}00\%}.
\]

U03, U05, U09 active W3 nhưng đã **bỏ ít nhất một tuần trước đó**, nên **không thuộc initial consecutive W3**.

### 7.2. Consecutive giảm hoặc bằng khi k tăng

Một người đủ W1–W4 chưa chắc đủ W5, nhưng người đủ W1–W5 chắc chắn đã đủ W1–W4. Vì thế:

\[
R_{\mathrm{consecutive}}(k+1)
\le R_{\mathrm{consecutive}}(k).
\]

Nếu muốn đo **sự hình thành thói quen hằng tuần** ngay sau lần đầu dùng, đây là metric có ý nghĩa hơn rolling. Nhưng với sản phẩm có nhu cầu sử dụng **theo tháng, theo mùa hoặc theo sự kiện**, yêu cầu mỗi tuần đều active có thể quá nghiêm ngặt.

## 8. So ba định nghĩa ngay tại W3

| Metric tại W3 | Điều kiện của một người trong cohort | Người thỏa | Tỷ lệ |
| --- | --- | ---: | ---: |
| **Classic W3** | Active **trong đúng W3** | **6/12** | **50,00%** |
| **Rolling W3 (H=6)** | Active **ít nhất một lần ở W3–W6** | **9/12** | **75,00%** |
| **Consecutive W3** | Active **đủ cả W1, W2, W3** | **3/12** | **25,00%** |

Các tập người lần lượt:

- Classic W3: **U01, U02, U03, U05, U09, U10**.
- Rolling W3: **U01, U02, U03, U04, U05, U07, U09, U10, U12**.
- Consecutive W3: **U01, U02, U10**.

Chênh lệch không đến từ phép làm tròn. **Cùng mẫu số 12, nhưng tử số là ba sự kiện logic khác nhau.**

### 8.1. Quan hệ bao hàm quan trọng

Với cùng cohort, cùng kỳ k và rolling horizon \(H\ge k\):

~~~text
Đủ mọi tuần W1..Wk  ──────→  Active trong Wk
    Consecutive                 Classic
                                      │
                                      ▼
                          Active ít nhất một tuần Wk..WH
                                      Rolling
~~~

Suy ra:

\[
\boxed{
0\le R_{\mathrm{consecutive}}(k)
\le R_{\mathrm{classic}}(k)
\le R_{\mathrm{rolling}}(k;H)
\le1.
}
\]

**Điều kiện:** dùng **cùng cohort**, **cùng event “active”**, cùng grain và tất cả những tuần cần thiết đều có dữ liệu hợp lệ. Quan hệ này **không thể dùng làm kiểm tra** nếu classic tính người đăng ký còn rolling tính account hoặc hai báo cáo dùng cohort khác nhau.

### 8.2. Hai biên đặc biệt

Ở **W1**:

\[
R_{\mathrm{consecutive}}(1)
=R_{\mathrm{classic}}(1)
=50\%.
\]

Ở **W6 = H**:

\[
R_{\mathrm{classic}}(6)
=R_{\mathrm{rolling}}(6;6)
=4/12=33{,}33\%.
\]

Vì rolling W6 chỉ còn **một tuần** để tìm activity. Consecutive W6 vẫn chỉ **1/12 = 8,33%**.

## 9. Bảng tổng hợp để kiểm tra bằng mắt

| Kỳ | Classic n / % | Rolling đến W6 n / % | Initial consecutive n / % |
| --- | --- | --- | --- |
| W0 | 12 / **100,00%** | 12 / **100,00%** | 12 / **100,00%** |
| W1 | 6 / **50,00%** | 11 / **91,67%** | 6 / **50,00%** |
| W2 | 6 / **50,00%** | 10 / **83,33%** | 4 / **33,33%** |
| W3 | 6 / **50,00%** | 9 / **75,00%** | 3 / **25,00%** |
| W4 | 5 / **41,67%** | 8 / **66,67%** | 2 / **16,67%** |
| W5 | 4 / **33,33%** | 6 / **50,00%** | 1 / **8,33%** |
| W6 | 4 / **33,33%** | 4 / **33,33%** | 1 / **8,33%** |

Khi vẽ ba đường, phải ghi **tên đầy đủ và rolling horizon H=6**. Không đặt cả ba chỉ là “retention %” rồi khẳng định một đường cho thấy sản phẩm tốt hơn đường khác; chúng đo **các hành vi khác nhau**.

## 10. “Kỳ sử dụng liên tiếp” còn có nhiều định nghĩa khác

Trong thực tế, từ *streak* có thể ám chỉ:

1. **Initial streak:** số tuần liên tiếp kể từ **W1** sau cohort mà không có tuần trống.
2. **Current streak:** số tuần active **liền nhau tính ngược từ kỳ cuối được đo**; nếu kỳ cuối không active, streak hiện tại bằng 0.
3. **Longest streak:** chuỗi tuần active liên tiếp **dài nhất ở bất kỳ vị trí nào** trong cửa sổ.
4. **Consecutive threshold:** có **ít nhất m tuần liên tục ở bất kỳ đâu**, chẳng hạn “đạt ba tuần dùng liên tiếp trong W1–W6”.

Bốn loại không tương đương. Cần nói rõ **có tính W0 không**, dùng khung **calendar weeks hay cửa sổ rolling 7 ngày**, và có yêu cầu các tuần nằm liền ngay sau cohort hay không.

### 10.1. Ví dụ U12

U12 có mẫu:

~~~text
W0 W1 W2 W3 W4 W5 W6
 1  0  0  0  0  1  1
~~~

- **Initial streak sau W0:** 0 tuần, vì W1 không active.
- **Current streak tại W6:** 2 tuần, vì W5 và W6 đều active.
- **Longest streak trong W1–W6:** 2 tuần.
- **Classic W6:** có; **rolling W3–W6:** có; **consecutive W3:** không.

Gọi U12 “không duy trì thói quen từ ngày đầu” có thể đúng theo initial streak; gọi U12 “đã quay lại và hoạt động hai tuần cuối” cũng đúng.

### 10.2. Ví dụ U09

U09 không active W1, nhưng active **W2–W4** liên tiếp:

- Initial streak = **0**.
- Longest streak trong W1–W6 = **3**.
- Có ít nhất ba tuần liên tiếp **ở bất kỳ vị trí nào**: **có**.
- Đạt consecutive W3 theo định nghĩa **từ W1**: **không**.

### 10.3. Tổng hợp hai cách đo khác từ cùng bảng

Trong 12 người:

- Có **4/12 = 33,33%** người đạt **ít nhất ba tuần active liên tiếp ở bất kỳ vị trí nào trong W1–W6**: U01, U02, U09 và U10.
- Có **3/12 = 25,00%** đạt **đủ W1, W2, W3**: U01, U02 và U10.
- Có **2/12 = 16,67%** có **current streak ≥2 tuần tại W6**: U01 và U12.

Nếu báo cáo chỉ viết “3-week streak retention = 33,33%”, người xem có thể tưởng đó là **initial consecutive W3** dù thực tế chỉ là “any 3-week run”. Cần thêm **quy tắc neo streak** vào nhãn.

## 11. Return, revival và resurrection: không trộn vào retention đều đặn

Một **người quay lại** là người có activity sau một khoảng không hoạt động. Cần chốt cụ thể thế nào là “không hoạt động”:

- **Returned after previous-week inactivity tại Wk:** \(A_{i,k-1}=0,\ A_{i,k}=1\).
- **Resurrected after ≥2 inactive weeks:** đã có ít nhất hai tuần liền không active trước khi active lại.
- **Reactivated after campaign:** có activity sau một can thiệp; để gắn **tác động của chiến dịch** phải có đối chứng hoặc thiết kế suy luận phù hợp.

Ví dụ **W3**:

- **U03** không active W2, active W3.
- **U05** không active W2, active W3.
- **U09** không active W1 nhưng đã active W2 và W3; không phải “vừa quay lại từ W2” ở W3.

Vì vậy số người **vừa trở lại sau một tuần vắng** ở W3 là **2 người**, còn số active W3 nhưng **đã từng bỏ ít nhất một tuần trong W1–W3** là **3 người**. Hai định nghĩa “reactivated” này khác nhau.

### 11.1. Churn không nhất thiết là trạng thái vĩnh viễn

Nếu gọi “inactive hai tuần liên tục” là *operational churn*, một người có thể được coi là churn ở W3 rồi quay lại W5. Đừng dùng **cohort đã từng churn** như một tập chắc chắn không thể trở lại. Khi phân tích churn/return nên phân biệt:

- **At risk / active gần đây**.
- **Lapsed trong một cửa sổ định nghĩa trước**.
- **Returned / resurrected**.
- **Permanent churn** chỉ khi có điều kiện nghiệp vụ thật sự không thể hồi phục hoặc một mô hình phù hợp.

Rolling retention đo “có ít nhất một hoạt động trong phần hậu kỳ được quan sát”, **không tự xác nhận người chưa từng churn**.

## 12. Phân biệt rolling retention với “ever returned by Wk”

Hai công thức rất dễ nhầm:

**Rolling từ Wk đến H**:

\[
R_{\mathrm{rolling}}(k;H)
=P(\text{active ít nhất một lần ở }W_k,\ldots,W_H).
\]

**Cumulative return by Wk**:

\[
R_{\mathrm{return\ by}}(k)
=P(\text{active ít nhất một lần ở }W_1,\ldots,W_k).
\]

Rolling xem **phần tương lai tính từ ngưỡng**, nên **không tăng theo k** với H cố định. Cumulative return xem **phần quá khứ mở rộng dần**, nên **không giảm theo k**.

Với dữ liệu chính:

| Mốc | Return **ít nhất một lần trong W1…Wk** | Rolling **ít nhất một lần trong Wk…W6** |
| --- | ---: | ---: |
| W1 | **6/12 = 50,00%** | **11/12 = 91,67%** |
| W2 | **8/12 = 66,67%** | **10/12 = 83,33%** |
| W3 | **9/12 = 75,00%** | **9/12 = 75,00%** |
| W4 | **10/12 = 83,33%** | **8/12 = 66,67%** |
| W5 | **11/12 = 91,67%** | **6/12 = 50,00%** |
| W6 | **11/12 = 91,67%** | **4/12 = 33,33%** |

Hai chỉ số **trùng tình cờ ở W3** nhưng thành phần người được tính và hướng thời gian **khác nhau**. Đừng gọi tất cả các metric chứa chữ “ever” là rolling retention.

## 13. Calendar week khác với cửa sổ tròn 7 ngày từ người dùng

**Calendar-week retention** ở bài:

- Cohort W0 là tuần UTC từ thứ Hai 07/09 đến trước thứ Hai 14/09.
- W1 là tuần **14/09–20/09**, W2 là **21/09–27/09**, và cứ thế.
- Hai người có event đầu thứ Hai và Chủ nhật cùng thuộc một cohort tuần, nhưng khoảng thời gian từ event đầu tới ngày đầu W1 **khác nhau**.

Một định nghĩa khác là **anniversary window** tính từ timestamp lần đầu:

\[
\mathrm{Day7\ window}_i
=[t_{0,i}+7\text{ ngày},\ t_{0,i}+14\text{ ngày}).
\]

Các cửa sổ này **neo vào từng người**, không cố định thứ Hai đến Chủ nhật. Kết quả có thể khác:

| Cách tạo kỳ | Ưu điểm | Cần nói rõ |
| --- | --- | --- |
| **Calendar week** | Thuận tiện vận hành tuần, báo cáo theo lịch. | Người mới đến cuối tuần có thời gian lệch so với người đầu tuần. |
| **Anniversary 7-day windows** | Mỗi người có cùng khoảng kể từ hành động gốc. | Cần timestamp chính xác và cửa sổ riêng theo user. |
| **Exact D7** | Đo quay lại đúng ngày thứ 7 theo định nghĩa sản phẩm. | Khác “bất kỳ ngày nào từ D7 tới D13” và khác rolling D7+. |
| **Monthly activity** | Hợp với sản phẩm có tần suất tháng. | Không dùng trực tiếp để kết luận thói quen hằng tuần. |

Trước khi so hai dashboard, hãy kiểm tra **đơn vị lịch, múi giờ, mốc neo và cửa sổ**. “Retention W1” trong hai nền tảng có thể dùng hai quy ước khác nhau.

## 14. Right censoring: đừng so cohort chưa đủ hậu kỳ

Rolling retention cần quan sát **tất cả các tuần Wk…WH**. Nếu horizon đặt H=6, muốn báo rolling W1–W6 một cách hoàn chỉnh thì cohort cần qua **hết W6**.

Giả sử tại thời điểm chốt **26/10/2026 00:00 UTC**:

- **Cohort A** bắt đầu W0 ngày **07/09/2026**: đã chốt tới W6 **25/10** ⇒ đủ dữ liệu để tính cả ba chỉ số tới W6.
- **Cohort B** bắt đầu W0 ngày **12/10/2026**: mới chốt **W1 (19–25/10)**; W2 bắt đầu 26/10 chưa diễn ra đủ ⇒ chỉ có thể báo **classic/consecutive W1** khi những điều kiện khác đáp ứng. Không được báo “rolling W1 đến W6” như kết quả đã chốt.

### 14.1. Vì sao rolling dễ bị thiên lệch theo tuổi cohort?

Nếu dashboard định nghĩa rolling W3 là **“có bất kỳ hoạt động từ W3 đến ngày truy vấn”**:

- Cohort cũ có thể có **nhiều tháng để quay lại**.
- Cohort mới chỉ có **vài tuần để quay lại**.

Hai giá trị không so được như cùng một metric. Cách xử lý:

1. Dùng **horizon cố định**, ví dụ H=6 cho mọi cohort.
2. Chỉ báo **cohort đã trưởng thành tới H**, hoặc
3. Dùng mô hình xử lý censored thích hợp khi mục tiêu cho phép và nói rõ giả định, không tự tính missing tương lai thành 0.

Với **lifetime rolling không giới hạn tương lai**, một cohort không bao giờ thực sự “hoàn chỉnh” khi người dùng còn có thể trở lại. Nên đặt horizon có ý nghĩa nghiệp vụ và lưu version.

### 14.2. Classic W3 cũng cần đủ W3

Classic W3 không cần biết W4–W6, nhưng phải quan sát **hết W3** và qua watermark ingestion. Initial consecutive W3 cũng cần đủ **W1–W3**. **Rolling W3 H6 cần thêm cả W4–W6**. Maturity của ba thước đo tại cùng k **khác nhau**.

### 14.3. Không biến pending thành inactive

Nếu W6 chưa chốt, các ô W6 phải là **pending/NA**, không phải 0. Tính suffix maximum cho rolling bằng `fillna(0)` sẽ coi người chưa đủ dữ liệu là không quay lại, gây sai lệch có hệ thống.

## 15. Một bài toán trọng số: so hai cohort khác cỡ mẫu

Ví dụ **độc lập để minh họa phép gộp**, không cộng thêm 240 người vào bảng 12 người ở mục 4:

| Cohort đã đủ W3 | Số người gốc | Classic W3 active | Tỷ lệ |
| --- | ---: | ---: | ---: |
| A (tương tự cohort chính) | **12** | **6** | **50,00%** |
| B (giả định độc lập) | **240** | **72** | **30,00%** |

Trung bình **hai tỷ lệ không trọng số**:

\[
\frac{50\%+30\%}{2}=\boxed{40{,}00\%}.
\]

Nhưng nếu câu hỏi là “Một người bất kỳ từ **hai cohort gộp lại** có hoạt động ở W3 với tỷ lệ bao nhiêu?”, cần:

\[
\frac{6+72}{12+240}
=\frac{78}{252}
\approx\boxed{30{,}95\%}.
\]

**30,95% và 40,00% cùng đúng cho hai đại lượng khác nhau**. Với retention theo người, cách gộp thông thường là **tổng người retained / tổng người thuộc cohort đã đủ điều kiện**, không phải trung bình các phần trăm cohort bất kể kích cỡ.

### 15.1. Cơ cấu cohort cũng ảnh hưởng xu hướng

Một báo cáo retention gộp có thể thay đổi vì tỷ trọng **nguồn khách, thiết bị, gói, vùng hoặc loại người dùng** thay đổi, dù retention trong từng nhóm không đổi. Khi quyết định sản phẩm, nên kiểm tra **phân rã nhóm**, nhưng không loại nhóm sau khi nhìn outcome để làm tỷ lệ đẹp hơn.

## 16. Python: dựng ma trận hoạt động từ 12 người

Các khối mã dưới đây sử dụng **pandas và NumPy**, chạy **tuần tự trong cùng một phiên Python**. Mã tạo dữ liệu học tập ngay trong bộ nhớ, không cần đọc file ngoài. Không coi fixture này là dữ liệu sản phẩm đã được đối soát thực tế.

### 16.1. Tạo user × W0…W6

~~~python
import numpy as np
import pandas as pd

patterns = {
    "U01": "1111111",
    "U02": "1111100",
    "U03": "1101010",
    "U04": "1010101",
    "U05": "1001000",
    "U06": "1110000",
    "U07": "1000110",
    "U08": "1100000",
    "U09": "1011100",
    "U10": "1111001",
    "U11": "1000000",
    "U12": "1000011",
}

cols = [f"W{k}" for k in range(7)]
active = pd.DataFrame(
    {user: list(map(int, bits)) for user, bits in patterns.items()},
    index=cols,
).T
active.index.name = "user_id"
active = active[cols].astype(int)

assert active.shape == (12, 7)
assert active.index.is_unique
assert active.isin([0, 1]).all().all()
assert active["W0"].eq(1).all()

np.testing.assert_array_equal(
    active.sum(axis=0).to_numpy(),
    [12, 6, 6, 6, 5, 4, 4],
)
print(active)
~~~

**Lưu ý:** bảng `active` đã là **binary user×period đã đối soát**. Trong thực tế phải tạo bảng này từ events, loại trùng theo định nghĩa event logic và xử lý missing/pending trước khi thay bằng 0.

## 17. Python: tính classic, rolling và initial consecutive

### 17.1. Ba phép tổng hợp vector hóa

~~~python
n_cohort = len(active)

# Classic: active ngay tại Wk.
classic_n = active.sum(axis=0).astype(int)

# Rolling: active ít nhất một lần tại hoặc sau Wk, tới W6.
# Đảo thứ tự cột -> cummax -> đảo lại.
rolling_flags = (
    active.iloc[:, ::-1]
          .cummax(axis=1)
          .iloc[:, ::-1]
)
rolling_n = rolling_flags.sum(axis=0).astype(int)

# Initial consecutive: tất cả W0..Wk đều active.
# W0 luôn = 1 theo định nghĩa cohort.
consecutive_flags = active.cummin(axis=1)
consecutive_n = consecutive_flags.sum(axis=0).astype(int)

summary = pd.DataFrame({
    "classic_n": classic_n,
    "rolling_n": rolling_n,
    "consecutive_n": consecutive_n,
})
for measure in ["classic", "rolling", "consecutive"]:
    summary[measure + "_rate"] = (
        summary[measure + "_n"] / n_cohort
    )

np.testing.assert_array_equal(
    summary["classic_n"].to_numpy(),
    [12, 6, 6, 6, 5, 4, 4],
)
np.testing.assert_array_equal(
    summary["rolling_n"].to_numpy(),
    [12, 11, 10, 9, 8, 6, 4],
)
np.testing.assert_array_equal(
    summary["consecutive_n"].to_numpy(),
    [12, 6, 4, 3, 2, 1, 1],
)
assert (
    (summary["consecutive_n"] <= summary["classic_n"])
    & (summary["classic_n"] <= summary["rolling_n"])
).all()
assert (summary["rolling_n"].diff().iloc[1:] <= 0).all()
assert (
    summary["consecutive_n"].diff().iloc[1:] <= 0
).all()
assert np.isclose(summary.loc["W3", "classic_rate"], 0.50)
assert np.isclose(summary.loc["W3", "rolling_rate"], 0.75)
assert np.isclose(summary.loc["W3", "consecutive_rate"], 0.25)

print(summary.round(4))
~~~

`cummax(axis=1)` ở chuỗi đảo ngược trả lời “**có ít nhất một 1 từ hiện tại tới W6 không?**”. `cummin(axis=1)` trả lời “**các kỳ từ W0 đến kỳ hiện tại đều 1 không?**”. Đây là hai phép tổng hợp đơn giản nhưng ngữ nghĩa khác hẳn.

### 17.2. Kiểm tra trường hợp biên

~~~python
assert summary.loc["W0", "classic_n"] == n_cohort
assert summary.loc["W1", "classic_n"] == (
    summary.loc["W1", "consecutive_n"]
)
assert summary.loc["W6", "classic_n"] == (
    summary.loc["W6", "rolling_n"]
)
assert summary.loc["W6", "consecutive_n"] == 1

print("W3 classic/rolling/consecutive:",
      summary.loc["W3", [
          "classic_rate", "rolling_rate", "consecutive_rate"
      ]].to_dict())
~~~

Nếu các `assert` về tính bao hàm/biên thất bại, trước tiên kiểm tra **thứ tự cột W0…W6**, missing values, sự không nhất quán giữa định nghĩa active và thời hạn quan sát, thay vì sửa tỷ lệ bằng phép làm tròn.

## 18. Python: initial, current và longest streak

### 18.1. Hàm độ dài streak trên W1–W6

~~~python
def initial_run(values):
    count = 0
    for value in values:
        if value == 0:
            break
        count += 1
    return count

def current_run(values):
    return initial_run(list(reversed(values)))

def longest_run(values):
    best = 0
    now = 0
    for value in values:
        now = now + 1 if value == 1 else 0
        best = max(best, now)
    return best

user_streaks = pd.DataFrame(index=active.index)
user_streaks["initial_after_W0"] = active[
    cols[1:]
].apply(lambda row: initial_run(row.tolist()), axis=1)
user_streaks["current_at_W6"] = active[
    cols[1:]
].apply(lambda row: current_run(row.tolist()), axis=1)
user_streaks["longest_W1_to_W6"] = active[
    cols[1:]
].apply(lambda row: longest_run(row.tolist()), axis=1)

assert user_streaks.loc["U12", "initial_after_W0"] == 0
assert user_streaks.loc["U12", "current_at_W6"] == 2
assert user_streaks.loc["U09", "longest_W1_to_W6"] == 3
assert (
    user_streaks["initial_after_W0"].ge(3).sum() == 3
)
assert (
    user_streaks["longest_W1_to_W6"].ge(3).sum() == 4
)
assert (
    user_streaks["current_at_W6"].ge(2).sum() == 2
)
print(user_streaks)
~~~

Không định nghĩa `current_run` bằng `longest_run`; một người có chuỗi ba tuần ở quá khứ nhưng **không hoạt động tại W6** sẽ có current streak = 0.

### 18.2. Đếm người quay lại sau tuần trước không hoạt động

~~~python
returned_after_prev_inactive = {}
for k in range(2, 7):
    prev_col = f"W{k-1}"
    now_col = f"W{k}"
    returned_after_prev_inactive[now_col] = int(
        ((active[prev_col] == 0) & (active[now_col] == 1)).sum()
    )

assert returned_after_prev_inactive["W3"] == 2
print(returned_after_prev_inactive)

# Tỷ lệ ít nhất một lần quay lại trong W1..Wk:
return_by_n = active[cols[1:]].cummax(axis=1).sum(axis=0)
np.testing.assert_array_equal(
    return_by_n.to_numpy(), [6, 8, 9, 10, 11, 11]
)
~~~

`return_by_n` tăng hoặc bằng theo k, còn `rolling_n` giảm hoặc bằng theo k. So hai đường này là một phép kiểm tra tốt xem người làm dashboard có hiểu **hướng cửa sổ thời gian** hay không.

## 19. Python: từ event log đến ma trận user × tuần

Trong thực tế, dữ liệu bắt đầu là các event có thời gian, không phải ma trận 0/1. Để minh họa bước chuẩn hóa, sinh lại events từ fixture; mỗi ô active có **một event backend** vào **thứ Ba** của tuần đó.

### 19.1. Sinh event log có timestamp UTC

~~~python
cohort_week = pd.Timestamp("2026-09-07T00:00:00Z")
event_rows = []

for user_id, row in active.iterrows():
    for k in range(7):
        if row[f"W{k}"] == 1:
            t = (
                cohort_week
                + pd.Timedelta(weeks=k)
                + pd.Timedelta(days=1, hours=9)
            )
            event_rows.append({
                "event_id": f"{user_id}:W{k}:first",
                "user_id": user_id,
                "event_name": "core_action_completed",
                "event_time": t,
                "received_at": t + pd.Timedelta(minutes=2),
                "source_system": "product_backend",
                "environment": "prod",
                "schema_version": 1,
            })

events = pd.DataFrame(event_rows)
assert len(events) == 43  # Tổng active user-weeks trong bảng.
assert events["event_id"].is_unique
assert events["event_time"].dt.tz is not None
assert events["user_id"].isin(active.index).all()
~~~

### 19.2. Retry không làm tăng retained users

Thêm một retry **cùng event_id** và một event kinh doanh thứ hai **khác event_id trong cùng tuần**:

~~~python
retry = events.head(1).copy()
retry["received_at"] += pd.Timedelta(minutes=5)

additional_action = (
    events.loc[
        (events["user_id"] == "U01")
        & (events["event_id"] == "U01:W1:first")
    ].copy()
)
additional_action["event_id"] = "U01:W1:second"
additional_action["event_time"] += pd.Timedelta(hours=2)
additional_action["received_at"] += pd.Timedelta(hours=2)

raw = pd.concat(
    [events, retry, additional_action],
    ignore_index=True,
)
assert len(raw) == 45
assert raw["event_id"].duplicated().sum() == 1

# Production: phải phát hiện payload mâu thuẫn ở cùng event_id.
canonical = (
    raw.sort_values(["received_at", "event_id"])
       .drop_duplicates("event_id", keep="first")
       .reset_index(drop=True)
)
assert len(canonical) == 44
assert canonical["event_id"].is_unique
~~~

Một sự kiện bị nhận hai lần chỉ có **một bản logic**; hai hành động hoàn tất thật trong cùng tuần là **hai event logic**, nhưng vẫn chỉ tạo **một ô active=1** cho người đó.

### 19.3. Tạo period từ thời gian sự kiện

~~~python
canonical["week_start"] = (
    canonical["event_time"]
    - pd.to_timedelta(canonical["event_time"].dt.weekday, unit="D")
).dt.normalize()
canonical["week_index"] = (
    (canonical["week_start"] - cohort_week).dt.days // 7
).astype(int)

assert canonical["week_index"].between(0, 6).all()

# Đếm event rồi đổi thành sự hiện diện nhị phân theo user-week.
presence = (
    pd.crosstab(canonical["user_id"], canonical["week_index"])
      .reindex(index=active.index, columns=range(7), fill_value=0)
      .gt(0).astype(int)
)
presence.columns = cols
presence.index.name = "user_id"

pd.testing.assert_frame_equal(
    presence, active, check_names=True
)
print("Event-to-week binary matrix: PASS")
~~~

**Trong sản xuất** cần join bảng cohort để lấy **`cohort_week` riêng từng user**, tránh áp một mốc 07/09 cho tất cả người dùng thuộc nhiều cohort. Bước `dt.weekday`/`normalize` ở đây dùng UTC; nếu business chọn múi giờ khác, cần quy đổi **trước khi gắn calendar week**.

## 20. Python: kết quả theo cohort đã trưởng thành và kiểm tra missing

### 20.1. Kiểm tra thời hạn chốt

~~~python
as_of = pd.Timestamp("2026-10-26T00:00:00Z")
horizon_end = cohort_week + pd.Timedelta(weeks=7)

# W6 là tuần [19/10, 26/10), nên chốt tại 26/10 UTC.
assert as_of >= horizon_end
assert (canonical["received_at"] < as_of).all()

print("Horizon W0..W6 fully observed: PASS")
~~~

Trong dự án thật, cần xác nhận thêm **SLA ingestion, watermark và backfill**; một mốc `as_of` sau kết thúc W6 **không bảo đảm** mọi event đã về đủ.

### 20.2. Cảnh báo khi dùng nhiều cohort

~~~python
cohort_a_week = pd.Timestamp("2026-09-07T00:00:00Z")
cohort_b_week = pd.Timestamp("2026-10-12T00:00:00Z")

def mature_through_week(cohort_start, last_week, as_of):
    # W_last_week kết thúc đầu tuần W_(last_week + 1).
    return (
        as_of >= cohort_start + pd.Timedelta(weeks=last_week + 1)
    )

assert mature_through_week(cohort_a_week, 6, as_of)
assert mature_through_week(cohort_b_week, 1, as_of)
assert not mature_through_week(cohort_b_week, 2, as_of)
assert not mature_through_week(cohort_b_week, 6, as_of)

# Không dùng rolling H6 của cohort B tại as_of này.
~~~

**Không dùng `fillna(0)` để lấp W2–W6 của cohort B**, vì các ô đó chưa được quan sát hết. Với classic có thể báo từng tuần **đã chốt**; với rolling horizon H6, phải chờ đủ W6 hoặc định nghĩa một chỉ số khác.

## 21. SQL minh họa: classic retention có cohort đúng grain

Ví dụ dưới dùng khung SQL gần cú pháp PostgreSQL. Giả định:

- Bảng `canonical_product_events` đã dedup `event_id` và chỉ chứa event hợp lệ đã qua schema QA.
- `core_action_completed` là sự kiện backend có ý nghĩa.
- `event_time` là `timestamptz` UTC đáng tin; `user_id` không null.
- Bảng nhóm chính chỉ gồm người có **lần đầu hoàn thành core action trong tuần 07/09–13/09**.

~~~sql
-- PSEUDOCODE PostgreSQL gần thực tế: classic retention W0..W6.
WITH meaningful_events AS (
    SELECT
        user_id,
        event_time AT TIME ZONE 'UTC' AS event_utc
    FROM canonical_product_events
    WHERE environment = 'prod'
      AND event_name = 'core_action_completed'
      AND user_id IS NOT NULL
),
first_activity AS (
    SELECT
        user_id,
        MIN(event_utc) AS first_at
    FROM meaningful_events
    GROUP BY user_id
),
cohort AS (
    SELECT
        user_id,
        DATE_TRUNC('week', first_at) AS cohort_week
    FROM first_activity
    WHERE first_at >= TIMESTAMP '2026-09-07 00:00:00'
      AND first_at <  TIMESTAMP '2026-09-14 00:00:00'
),
user_week AS (
    SELECT DISTINCT
        c.user_id,
        FLOOR(
            EXTRACT(EPOCH FROM (
                DATE_TRUNC('week', e.event_utc) - c.cohort_week
            )) / 604800
        )::int AS week_index
    FROM cohort c
    JOIN meaningful_events e
      ON e.user_id = c.user_id
     AND e.event_utc >= c.cohort_week
     AND e.event_utc < c.cohort_week + INTERVAL '7 weeks'
),
cohort_size AS (
    SELECT COUNT(*) AS n0 FROM cohort
)
SELECT
    week_index,
    COUNT(DISTINCT user_id) AS classic_retained,
    COUNT(DISTINCT user_id)::numeric / NULLIF(MAX(n0), 0)
        AS classic_retention_rate
FROM user_week
CROSS JOIN cohort_size
GROUP BY week_index
ORDER BY week_index;
~~~

**Quan trọng:** truy vấn trên trả những kỳ **có người active**, không tự thêm các kỳ không có activity. Để tạo heatmap luôn đủ W0…W6, hãy **tạo calendar spine** rồi LEFT JOIN, đồng thời **không biến kỳ chưa trưởng thành thành 0**. Nếu mỗi cohort có nhiều người và nhiều tuần, thiết kế bảng `user × week` nhị phân trước khi tính rolling/consecutive giúp dễ kiểm soát hơn JOIN sự kiện thô.

## 22. SQL minh họa: rolling và initial consecutive từ user-week

Giả định có bảng `cohort_users` một dòng/user và `user_week_flags` một dòng/(user, week_index), trong đó:

- `active_flag` là **0 hoặc 1 đã đối soát**.
- Có đủ các tuần **0…6** cho mỗi user của cohort, không có pending.
- `cohort_users` chứa đúng 12 người của ví dụ.

Ta dùng hàm cửa sổ để tính:

~~~sql
-- PSEUDOCODE: input đã có FULL GRID user × W0..W6.
WITH per_user_week AS (
    SELECT
        user_id,
        week_index,
        active_flag,
        MAX(active_flag) OVER (
            PARTITION BY user_id
            ORDER BY week_index
            ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
        ) AS rolling_flag,
        MIN(active_flag) OVER (
            PARTITION BY user_id
            ORDER BY week_index
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS consecutive_flag
    FROM user_week_flags
    WHERE week_index BETWEEN 0 AND 6
),
stage_summary AS (
    SELECT
        week_index,
        COUNT(*) AS n0,
        SUM(active_flag) AS classic_n,
        SUM(rolling_flag) AS rolling_n,
        SUM(consecutive_flag) AS consecutive_n
    FROM per_user_week
    GROUP BY week_index
)
SELECT
    week_index,
    classic_n, rolling_n, consecutive_n,
    classic_n::numeric / NULLIF(n0, 0) AS classic_rate,
    rolling_n::numeric / NULLIF(n0, 0) AS rolling_rate,
    consecutive_n::numeric / NULLIF(n0, 0) AS consecutive_rate
FROM stage_summary
ORDER BY week_index;
~~~

`MAX ... CURRENT ROW AND UNBOUNDED FOLLOWING` trả rolling **có active ở tuần hiện tại hoặc bất kỳ tuần sau nào trong H**. `MIN ... UNBOUNDED PRECEDING AND CURRENT ROW` trả điều kiện **mọi tuần từ W0 đến hiện tại đều active**.

**Đừng chạy trên bảng chỉ chứa các tuần có sự kiện**: nếu người dùng không active W2 mà không có dòng W2, `MIN` sẽ không thấy số 0 và **tính streak sai**. Cần tạo **full grid**, chốt kỳ, và bảo đảm `active_flag` không có missing chưa giải thích.

## 23. Độ bất định: cohort 12 người không đủ để khẳng định xu hướng lớn

Tại W3, classic là **6/12 = 50%**. Vì chỉ có 12 người, tỷ lệ sẽ thay đổi mạnh nếu chỉ một người thêm hoặc bớt:

\[
\frac{1}{12}\approx8{,}33\text{ điểm phần trăm}.
\]

Nếu coi 12 người là các đơn vị Bernoulli độc lập từ quần thể mục tiêu, khoảng tin cậy **Wilson xấp xỉ 95%** cho 6/12 là khoảng:

\[
\boxed{[25{,}38\%;74{,}62\%]}.
\]

Khoảng này minh họa **bất định chọn mẫu**, không sửa được tracking bias, sai định nghĩa cohort, hiệu ứng mùa vụ hoặc sự phụ thuộc giữa thành viên của cùng tổ chức. Với dữ liệu quan sát cụ thể 12 người, cũng cần phân biệt **mô tả đúng toàn bộ cohort đã quan sát** với **suy diễn sang người dùng tương lai**.

### 23.1. Sử dụng interval thích hợp

- Với tỷ lệ và mẫu nhỏ, Wilson/Jeffreys thường ổn định hơn Wald đối xứng cơ bản.
- Khi so retention giữa cohort, có thể cần điều chỉnh **cơ cấu người dùng**, clustering theo tổ chức và kiểm định giả thuyết đã đặt trước.
- Khi đo **hàng chục tuần/hàng trăm phân khúc**, phải lưu ý multiple comparisons và chọn phân khúc theo kết quả.
- **Không kết luận nhân quả** từ việc W3 của cohort B cao hơn A; hai cohort có thể khác nguồn acquisition, mùa vụ, chiến dịch hoặc sản phẩm.

## 24. Thiết kế dashboard: ghi đầy đủ mẫu số và cửa sổ

Một dashboard retention đáng tin nên có:

1. **Cohort**: “Người lần đầu hoàn tất core action trong tuần 07–13/09/2026 UTC”.
2. **Unit**: người dùng duy nhất, không phải event.
3. **Active definition**: event backend `core_action_completed`, ít nhất một lần trong tuần.
4. **Classic heatmap**: dòng cohort, cột W1…W6, giá trị `retained_n / cohort_n` trong đúng kỳ.
5. **Rolling curve**: ghi rõ `active in any week Wk…W6`, **H=6**, chỉ tính cohort đủ H.
6. **Initial consecutive curve**: ghi rõ `active every week W1…Wk`.
7. **Streak panel**: initial/current/longest có nhãn riêng, không thay thế đường classic.
8. **Maturity flag**: `mature`, `pending`, `incomplete ingestion`, `not applicable`.
9. **Volume**: hiển thị cả `n` và tỷ lệ %, đặc biệt cho cohort nhỏ.
10. **Quality notes**: timezone, schema version, tracking coverage và thời điểm snapshot.

### 24.1. Heatmap không được tô thiếu dữ liệu như 0%

Với cohort B mới quan sát tới W1, W2…W6 là **không đủ dữ liệu**, không được để 0% trong heatmap. Dùng `NA` hoặc vùng chưa trưởng thành, ghi chú rõ. Giá trị 0% chỉ phù hợp khi kỳ đã chốt và **thật sự không có ai active**.

### 24.2. Không dùng một màu để gợi kết luận tốt/xấu

Rolling 75% và consecutive 25% không nói metric nào “xấu” hơn theo nghĩa chung. Nếu sản phẩm giải quyết nhu cầu theo tuần, initial streak có thể quan trọng; nếu nhu cầu theo sự kiện, rolling hoặc return frequency có thể hợp lý hơn. Đánh giá theo **mục tiêu kinh doanh và chu kỳ sử dụng**.

## 25. Nên chọn metric nào cho mục tiêu nào?

| Mục tiêu | Metric ưu tiên | Metric bổ sung | Cảnh báo |
| --- | --- | --- | --- |
| Khách còn quay lại **ở W4**? | Classic W4 | Return after lapse, activity volume | Có thể không liên tục. |
| Khách còn xuất hiện **từ W4 đến W6**? | Rolling W4 (H6) | Thời điểm active cuối, số tuần active | Cohort phải đủ H6. |
| Có hình thành thói quen dùng **mỗi tuần đầu tiên**? | Initial consecutive W3/W4 | Classic, tasks completed | Phạt mạnh người dùng tuần nào không có nhu cầu. |
| Có streak dài ở bất kỳ giai đoạn nào? | Longest streak threshold | Current streak, usage quality | Không nhất thiết xảy ra ngay sau cohort. |
| Chiến dịch kéo người cũ quay lại? | Return/resurrection theo định nghĩa lapsed | Incremental lift qua holdout, guardrail | Rolling tăng không chứng minh chiến dịch gây ra. |
| Bảo đảm doanh thu đăng ký? | Renewal/paid retention trên account/subscription | Usage retention, MRR/GRR/NRR | User usage ≠ revenue retention. |

**Không đánh tráo:** một khách hàng trả phí gia hạn mà không thực hiện core action có thể thuộc **paid retention** nhưng không thuộc **activity retention**. Ngược lại, người dùng miễn phí hoạt động đều có thể có activity retention cao mà chưa đóng góp doanh thu.

## 26. Từ chẩn đoán đến khuyến nghị có căn cứ

Ví dụ các phát hiện mô tả chính:

- **Classic W3 = 50%**: 6/12 người active đúng W3.
- **Rolling W3 H6 = 75%**: thêm 3 người không active W3 nhưng có activity ở W4–W6.
- **Initial consecutive W3 = 25%**: chỉ 3/12 người dùng đều cả W1, W2, W3.
- **Current streak ≥2 tại W6 = 16,67%**: 2/12 người active liền W5 và W6.

### 26.1. Các giả thuyết cần điều tra

1. **Nhu cầu sử dụng không hằng tuần:** người dùng trở lại theo chu kỳ công việc thực tế.
2. **Ma sát sau tuần đầu:** khó tìm tác vụ tiếp theo, hướng dẫn chưa rõ hoặc notification kém phù hợp.
3. **Tracking thiếu trên một nền tảng:** vắng event do lỗi SDK chứ không phải vắng hành vi.
4. **Chuyển công việc ra kênh ngoài sản phẩm:** giá trị thực có thể diễn ra nhưng không được đo trong ứng dụng.
5. **Chiến dịch tái kích hoạt:** làm tăng lần quay lại sau khi streak đã bị đứt.

Không thể kết luận giả thuyết nào đúng từ ba đường retention. Cần xem **phân bố số tuần hoạt động**, tuần cuối có activity, hoạt động theo phân khúc, nguyên nhân lỗi, khảo sát có kiểm soát và hành vi sản phẩm thật.

### 26.2. Cách kiểm chứng một thay đổi

Giả sử đề xuất gửi một hướng dẫn cho người mới sau lần hoàn thành công việc đầu tiên:

- **Randomize** ở user/account phù hợp với mức tương tác, giữ assignment ổn định.
- **Primary** chọn trước theo mục tiêu: ví dụ classic W3 hoặc initial consecutive W3 trên **tất cả người được gán đủ điều kiện**.
- **Secondary**: rolling W3 H6, số core actions, time-to-next-value, reactivation.
- **Guardrail**: opt-out notification, spam complaints, churn trả phí, lỗi và chất lượng hành động.
- **Maturity**: chỉ tính cohort đủ W3 cho classic/consecutive; đủ W6 cho rolling H6.
- **Analysis**: intention-to-treat, ước lượng chênh giữa nhóm cùng khoảng bất định, kiểm tra sample ratio mismatch và tracking coverage.

**Không chỉ phân tích những người đã mở thông báo sau randomization** nếu mục tiêu là tác động của việc gán chiến dịch lên toàn quần thể; lọc theo engagement sau gán có thể tạo selection bias.

### 26.3. Đừng tối ưu streak bằng hành động bề mặt

Một ứng dụng có thể tăng chuỗi ngày đăng nhập nhờ notification nhưng làm người dùng khó chịu và không tăng số công việc thực sự hoàn tất. Khi định nghĩa giữ chân, nên kiểm tra **retention của hành vi giá trị** kèm chất lượng, không chọn event dễ kích thích nhất chỉ để tăng dashboard.

## 27. Checklist QA trước khi công bố

| Câu hỏi | Điều cần xác minh |
| --- | --- |
| Cohort neo vào đâu? | Ngày signup, first core action, first paid hay first activation? |
| Unit là gì? | User/account/subscription; có join nhiều–một gây nhân bản không? |
| Event active đáng tin chưa? | Backend confirmation, schema version, quy tắc dedup và consent. |
| Cửa sổ calendar hay anniversary? | UTC hay múi giờ kinh doanh, tuần bắt đầu ngày nào? |
| W0 nghĩa gì? | Đã active do định nghĩa cohort hay chỉ mới đăng ký? |
| Classic Wk dùng chính xác kỳ nào? | Active **trong Wk**, không phải on/after Wk. |
| Rolling dùng horizon nào? | Wk…W6, lifetime hay `as_of` biến đổi? |
| Consecutive neo từ đâu? | Đủ W1…Wk, current hay longest streak? |
| Cohort đủ trưởng thành chưa? | Classic/consecutive cần qua Wk; rolling H6 cần qua W6. |
| Có ngày/tuần missing không? | `NA` không được tự đổi thành inactive=0. |
| Event trùng, đến muộn? | Event ID, received time, watermark, backfill. |
| Tập người active có giao nhau thế nào? | Consecutive ≤ classic ≤ rolling. |
| Tỷ lệ có đủ mẫu số? | Luôn báo retained n và cohort n, nhất là mẫu nhỏ. |
| Các cohort có so được? | Quy tắc KPI, source mix, horizon và thời gian chốt giống nhau. |
| Có suy nhân quả từ dữ liệu quan sát không? | Không; yêu cầu thiết kế thực nghiệm hoặc phương pháp phù hợp. |
| Có bảo vệ dữ liệu cá nhân? | ID giả, phân quyền, ngưỡng nhóm nhỏ, không ghi PII thô. |

## 28. Những sai lầm thường gặp

1. **Gọi rolling W3 = 75% là “75% active đúng W3”** dù classic W3 chỉ 50%.
2. **Gọi classic W3 là streak W1–W3**, bỏ qua người quay lại sau tuần vắng.
3. **Dùng `rolling` mà không nói H**, khiến cohort cũ có nhiều cơ hội quay lại hơn.
4. **Dùng cohort signup nhưng gán W0 = 100% core-active** mặc dù chưa kiểm tra hành vi.
5. **Đổi grain user sang session** làm activity tăng khi một người dùng mở nhiều phiên.
6. **Chỉ đếm event không dedup**, làm người dùng năng động đóng góp nhiều lần vào cùng mẫu số.
7. **Dùng dữ liệu chưa chốt như 0** và kết luận cohort mới có retention kém.
8. **Nhầm `ever active by Wk` với rolling `active on/after Wk`**, dù hướng cửa sổ ngược nhau.
9. **Giả định classic retention phải giảm đơn điệu**; người dùng có thể trở lại sau tuần nghỉ.
10. **Giả định rolling là không bao giờ churn**; lapsed có thể hồi phục.
11. **Lấy longest streak làm initial streak**, khiến người quay lại sau nhiều tuần được coi là dùng đều từ đầu.
12. **Dùng W1 và D7 như cùng một thước đo** dù calendar và anniversary windows khác.
13. **Bỏ qua timezone ở thời điểm sát nửa đêm**, làm lệch week cohort hoặc active period.
14. **Tính rolling trên event-only rows mà không có full user-week grid**, bỏ qua các tuần không active.
15. **Lấy trung bình retention nhiều cohort không trọng số** khi mục tiêu là tỷ lệ người gộp.
16. **So retention của hai cohort có cấu trúc khách khác nhau rồi gắn nguyên nhân cho một thay đổi sản phẩm**.
17. **Báo 50% trên 12 người như con số chính xác cho toàn bộ khách hàng tương lai**, không đề cập bất định.
18. **Thấy streak tăng nhưng không xem hành vi giá trị**, có nguy cơ tối ưu login thay vì công việc thật.
19. **Lọc sau randomization chỉ người mở notification**, làm mất tính so sánh ITT.
20. **Không lưu metric definition/version**, làm các thay đổi tracking trông như xu hướng sử dụng.

## 29. Bài tập vận dụng

**Bài 1–16** dùng đúng **cohort 12 người, W0…W6** ở mục 4 và rolling horizon H=6. **Bài 17–20** dùng các tình huống độc lập được mô tả ngay trong đề; không tự cộng số vào bảng chính.

1. Cohort chính bắt đầu ở W0 theo sự kiện nào? Vì sao W0 = 100% active không áp dụng tự động cho signup cohort?
2. Tính **classic retention W1, W2, W3, W4, W5, W6**.
3. Liệt kê người active **đúng W3** và tính classic W3.
4. Liệt kê người có activity **ít nhất một lần từ W3 đến W6** và tính rolling W3.
5. Tính rolling retention tại W1, W2, W4, W5 và W6.
6. Tính initial consecutive retention tại W1, W2, W3, W4, W5, W6.
7. Những người nào đạt initial consecutive W3? Vì sao U03 và U09 không đạt?
8. Chứng minh bằng tập hợp rằng **consecutive ≤ classic ≤ rolling** tại cùng Wk. Nêu hai mốc mà có cặp giá trị bằng nhau trong bộ số liệu.
9. Người U12 có initial streak, current streak tại W6 và longest streak W1–W6 là bao nhiêu?
10. Bao nhiêu người có **ít nhất ba tuần liên tiếp ở bất kỳ vị trí nào trong W1–W6**? So với số người đủ liên tiếp W1–W3.
11. Tại W3, bao nhiêu người **vừa hoạt động lại sau W2 không active**? Có bao nhiêu người active W3 nhưng **đã từng thiếu tuần** trong W1–W3?
12. Tính tỷ lệ “**đã trở lại ít nhất một lần từ W1 đến W2**” và so với rolling W2 H6.
13. Vì sao một người active W6 có thể nằm trong rolling W1 dù **không active W1**?
14. Với cùng cohort, classic W4 có thể **cao hơn classic W3** không? Rolling W4 H6 có thể **cao hơn rolling W3 H6** không nếu dữ liệu hoàn chỉnh?
15. Nếu báo cáo chạy ngày 26/10/2026, cohort B bắt đầu 12/10/2026 đã đủ W1 chưa? Có được báo rolling W1 H6 hoàn chỉnh không?
16. Vì sao `fillna(0)` cho một tuần **chưa kết thúc** có thể làm retention bị đánh giá sai? Nêu cách biểu diễn trên heatmap.
17. **Tình huống độc lập:** cohort A có 6/12 active W3, cohort B có 72/240 active W3. Tính retention gộp đúng theo người và trung bình không trọng số hai tỷ lệ.
18. **Tình huống độc lập:** một người có 8 `core_action_completed` ở W2 nhưng không event ở W3; họ đóng góp bao nhiêu vào classic W2, W3 và rolling W2 nếu có hoạt động W5?
19. **Tình huống độc lập:** cùng một business event bị nhận ba lần với một `event_id`, và người đó có hai business actions thật trong cùng tuần. Sau dedup và nhị phân hóa, có bao nhiêu event logic và bao nhiêu active user-week?
20. Viết đoạn báo cáo bốn đến sáu câu nêu **classic W3, rolling W3, initial consecutive W3**, giới hạn của cohort nhỏ và kế hoạch điều tra hoặc A/B phù hợp.

### Tự đối chiếu

1. Cohort theo **lần đầu thực hiện `core_action_completed`**, không phải ngày tạo tài khoản. Vì vậy cả 12 người có activity W0. Với signup cohort, cần kiểm tra ai thực sự dùng sản phẩm.
2. Classic W1…W6 lần lượt **6/12 = 50,00%**, **6/12 = 50,00%**, **6/12 = 50,00%**, **5/12 = 41,67%**, **4/12 = 33,33%**, **4/12 = 33,33%**.
3. W3 active: **U01, U02, U03, U05, U09, U10** ⇒ **6/12 = 50,00%**.
4. Rolling W3–W6: **U01, U02, U03, U04, U05, U07, U09, U10, U12** ⇒ **9/12 = 75,00%**.
5. Rolling W1 = **11/12 = 91,67%**; W2 = **10/12 = 83,33%**; W4 = **8/12 = 66,67%**; W5 = **6/12 = 50,00%**; W6 = **4/12 = 33,33%**.
6. Initial consecutive W1…W6 là **6/12 = 50,00%**, **4/12 = 33,33%**, **3/12 = 25,00%**, **2/12 = 16,67%**, **1/12 = 8,33%**, **1/12 = 8,33%**.
7. **U01, U02, U10**. U03 không active W2; U09 không active W1. Có active W3 nhưng không đủ W1–W3.
8. Đủ mọi W1–Wk ⇒ chắc chắn active Wk ⇒ chắc chắn có ít nhất một activity Wk–W6. Ở **W1**, consecutive = classic **50%**; ở **W6**, classic = rolling **33,33%**.
9. U12 không active W1 ⇒ initial streak **0**. U12 active W5, W6 ⇒ current streak W6 **2**, longest streak trong W1–W6 **2**.
10. Có **4/12 = 33,33%** đạt ít nhất ba tuần liên tiếp ở bất kỳ vị trí nào: **U01, U02, U09, U10**. Đủ đúng W1–W3 có **3/12 = 25%**: U01, U02, U10.
11. Vừa trở lại sau W2 inactive tại W3 có **2 người: U03 và U05**. Active W3 nhưng đã từng vắng ít nhất một tuần W1–W3 có **3 người: U03, U05, U09**.
12. Có hoạt động ít nhất một lần ở **W1 hoặc W2**: **8/12 = 66,67%**. Rolling W2 H6: **10/12 = 83,33%**. Hướng cửa sổ khác nhau.
13. Vì rolling W1 chỉ đòi hỏi activity **bất kỳ tuần nào từ W1 đến W6**. Người chỉ trở lại W6 vẫn thỏa; classic W1 thì không.
14. **Có**, classic W4 có thể tăng so W3 vì user đã lapsed quay lại; dữ liệu ví dụ thì W4 **41,67%** thấp hơn W3 **50%**. Rolling W4 H6 **không thể tăng** so rolling W3 H6 trên cùng cohort/horizon đã chốt.
15. Cohort B (12/10) đã hết W1 vào **26/10 00:00 UTC** và có thể báo classic/consecutive W1 sau khi kiểm tra ingestion. **Chưa** đủ W6 để báo rolling W1 H6 hoàn chỉnh.
16. Tuần chưa kết thúc là **pending**, không phải 0 active. `fillna(0)` khiến retention giảm giả. Heatmap cần `NA`/màu chưa trưởng thành và chú thích rõ.
17. Gộp theo người: \((6+72)/(12+240)=78/252\approx\boxed{30,95\%}\); trung bình không trọng số \((50\%+30\%)/2=\boxed{40,00\%}\). Khác estimand.
18. Classic W2 có **1 người retained** (không phải 8), classic W3 **0**. Nếu có hoạt động W5 và horizon H≥5, rolling W2 tính **1 người** vì đã active ở W2 hoặc sau đó.
19. Ba bản nhận của cùng event là **1 event logic**; cộng **2 actions thật** (theo giả định là hai sự kiện logic khác) ⇒ **3 event logic**. Tất cả trong cùng user-week ⇒ chỉ **1 active user-week**.
20. Ví dụ: “Trong cohort giả định **12 người bắt đầu có hành động giá trị ở W0**, **6/12 (50%)** active đúng W3; **9/12 (75%)** có ít nhất một hoạt động từ W3 đến W6; nhưng chỉ **3/12 (25%)** active **liên tục ở cả W1–W3**. Các số này khác nhau do **định nghĩa**, không phải do dữ liệu mâu thuẫn; rolling H6 phải chỉ tính cohort đủ H6. Cohort nhỏ nên tỷ lệ biến động mạnh và chưa đủ để kết luận can thiệp nào gây ra thay đổi. Cần kiểm tra event coverage và chu kỳ nhu cầu, sau đó thử hướng dẫn sau lần sử dụng đầu bằng A/B có primary retention định trước và guardrail về chất lượng hành động.”

## Ghi nhớ

**Classic retention** đo **có hoạt động trong đúng kỳ Wk**; **rolling retention** đo **có hoạt động ở Wk hoặc một kỳ sau đến horizon H**; **kỳ sử dụng liên tiếp từ cohort** đo **không bỏ kỳ nào từ W1 đến Wk**. Trên cùng cohort hoàn chỉnh, **consecutive ≤ classic ≤ rolling**. Với 12 người và W3: **25% ≤ 50% ≤ 75%** — ba kết quả đều đúng nhưng trả lời **ba câu hỏi khác nhau**. Khi phân tích cohort, luôn khóa **event có ý nghĩa, grain, tuần cohort, calendar/anniversary windows, horizon và trạng thái trưởng thành**; không biến pending thành inactive, không nhầm **return sau vắng** với **duy trì liên tục** và không lấy retention quan sát làm bằng chứng nhân quả. Hãy dùng cả số người, tỷ lệ, độ bất định và kế hoạch kiểm chứng để đề xuất thay đổi có căn cứ.
