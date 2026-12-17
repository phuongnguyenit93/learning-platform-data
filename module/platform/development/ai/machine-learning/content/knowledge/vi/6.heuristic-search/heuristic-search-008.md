# Simulated annealing và lựa chọn lịch giảm nhiệt

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **simulated annealing (SA, mô phỏng ủ nhiệt)** là phương pháp tìm kiếm cục bộ ngẫu nhiên để tối ưu một hàm mục tiêu, không phải thuật toán huấn luyện mô hình học máy.
2. Xây dựng **trạng thái**, **hàm chi phí**, **phép tạo láng giềng** và cách bảo đảm ràng buộc cho một bài toán thực tế.
3. Tính xác suất chấp nhận bước đi có chi phí tăng bằng quy tắc Metropolis, giải thích vai trò của **nhiệt độ** \(T\).
4. So sánh lịch giảm nhiệt tuyến tính, hình học, logarit và các cách thích ứng; chọn nhiệt độ đầu, tốc độ giảm, số lần thử mỗi mức nhiệt và điều kiện dừng theo **ngân sách tính toán**.
5. Cài đặt một phiên bản SA bằng Python có hạt giống ngẫu nhiên, lưu nghiệm tốt nhất từng gặp và đo lịch sử tìm kiếm.
6. Đánh giá SA so với baseline và các cấu hình lịch nhiệt bằng nhiều lần chạy, phân tích sai số, độ ổn định và giới hạn của kết quả.

Bài thuộc chương **Tìm kiếm heuristic** trong module **AI_MACHINE_LEARNING**. Theo định hướng module, một bài toán thực tế có thể cần **tìm kiếm, suy luận hoặc học máy**; người phát triển cần mô hình hóa đúng bài toán rồi mới chọn công cụ. SA là một lựa chọn khi không gian nghiệm lớn, khó duyệt hết và ta có thể đánh giá chi phí một nghiệm. Kết quả của SA vẫn cần được so sánh với phương pháp đơn giản, kiểm tra trên nhiều trường hợp và báo cáo độ biến động do ngẫu nhiên, tương tự tinh thần thực nghiệm khi so sánh các mô hình ML cổ điển.

## 1. Khi nào tìm kiếm cục bộ có ích?

Trong nhiều bài toán tối ưu, một **nghiệm** là một cấu hình hoàn chỉnh: thứ tự thực hiện công việc, lịch phân ca, cách gán tài nguyên hoặc tập đặc trưng đã chọn. Số cấu hình có thể tăng rất nhanh:

- Sắp xếp \(n\) công việc không có ràng buộc có tối đa \(n!\) thứ tự.
- Chọn hoặc không chọn \(d\) đặc trưng có \(2^d\) tập con.
- Xếp lịch có điều kiện tiên quyết, năng lực nhân sự và hạn chót dẫn đến không gian trạng thái rời rạc phức tạp.

Một cách giải tham lam (*greedy*) hoặc tìm kiếm leo đồi (*hill climbing*) thường chỉ chuyển sang nghiệm láng giềng **tốt hơn**. Vì vậy nó có thể dừng ở **cực tiểu cục bộ**: không có bước cải thiện gần đó, dù ở xa còn nghiệm tốt hơn.

SA khắc phục một phần bằng cách **thỉnh thoảng chấp nhận bước đi xấu hơn**. Khi nhiệt độ cao, thuật toán khám phá linh hoạt; khi nhiệt độ giảm, thuật toán ngày càng ưu tiên các bước cải thiện.

~~~mermaid
flowchart TD
    A["Khởi tạo nghiệm hợp lệ x, nhiệt độ T"] --> B["Sinh nghiệm láng giềng x'"]
    B --> C["Tính Δ = f(x') − f(x)"]
    C --> D{"Δ ≤ 0?"}
    D -- "Có" --> E["Chấp nhận x'"]
    D -- "Không" --> F{"u < exp(−Δ/T)?"}
    F -- "Có" --> E
    F -- "Không" --> G["Giữ nguyên x"]
    E --> H["Cập nhật nghiệm tốt nhất nếu cần"]
    G --> I["Kiểm tra ngân sách và lịch giảm nhiệt"]
    H --> I
    I -- "Tiếp tục" --> B
    I -- "Dừng" --> J["Trả nghiệm tốt nhất từng gặp"]
~~~

SA lấy cảm hứng từ quá trình ủ nhiệt trong vật lý, nhưng **nhiệt độ trong thuật toán là tham số điều khiển xác suất chấp nhận**, không nhất thiết mang đơn vị độ C hay Kelvin. Đơn vị của \(T\) tương ứng với đơn vị chênh lệch hàm mục tiêu.

## 2. Mô hình bài toán: trạng thái, chi phí và láng giềng

Với bài toán tối thiểu hóa, đặt:

\[
\min_{x\in\mathcal F} f(x),
\]

trong đó:

- \(x\): một nghiệm/cấu hình.
- \(\mathcal F\): tập nghiệm **hợp lệ** theo các ràng buộc.
- \(f(x)\): giá trị chi phí, càng nhỏ càng tốt.
- \(N(x)\): tập các nghiệm láng giềng có thể tạo từ \(x\).

Chọn \(f\) và \(N\) là bước quyết định chất lượng hơn việc chỉ sao chép một đoạn mã SA. Nếu hàm chi phí không phản ánh mục tiêu nghiệp vụ, thuật toán có thể tối ưu rất tốt **một mục tiêu sai**. Nếu phép tạo láng giềng chỉ đi được trong một phần nhỏ của \(\mathcal F\), mọi lịch giảm nhiệt đều bị giới hạn bởi khả năng khám phá ấy.

### 2.1. Hai cách xử lý ràng buộc

**Cách A — Chỉ tạo láng giềng hợp lệ:** mọi nghiệm ứng viên đều thỏa điều kiện bắt buộc. Cách này thích hợp khi có thể kiểm tra tính hợp lệ nhanh và việc tạo nghiệm hợp lệ không quá khó.

**Cách B — Cho phép nghiệm vi phạm và thêm phạt:** ví dụ

\[
f_{\text{penalty}}(x)=f_{\text{business}}(x)
+\lambda \cdot V(x),
\]

với \(V(x)\) đo mức vi phạm và \(\lambda>0\) là trọng số phạt. Cách này làm không gian láng giềng linh hoạt nhưng có nguy cơ trả nghiệm **không hợp lệ** nếu trọng số phạt quá nhỏ. Trong ứng dụng có ràng buộc cứng như quyền truy cập hoặc điều kiện tiên quyết, phải **kiểm tra hợp lệ trước khi dùng nghiệm cuối**, dù có dùng penalty trong lúc tìm kiếm.

Không có hệ số phạt “đúng cho mọi bài toán”; cách xử lý ràng buộc phải được xem là một phần của đặc tả và phép đánh giá.

### 2.2. Chọn phép biến đổi láng giềng

| Kiểu nghiệm | Phép tạo láng giềng | Rủi ro/cần kiểm tra |
|---|---|---|
Thứ tự công việc | Đổi chỗ hai công việc, hoặc đổi chỗ hai vị trí liền kề | Có thể vi phạm quan hệ phụ thuộc |
Lịch phân công | Chuyển một người từ ca A sang ca B | Vượt năng lực hoặc thiếu người |
Tuyến đường | Đảo ngược một đoạn đường (*2-opt*) | Ràng buộc chiều đường, thời gian, phương tiện |
Vector tham số liên tục | Cộng một nhiễu nhỏ vào một hay nhiều tọa độ | Vượt miền giá trị cho phép |
Tập đặc trưng | Bật/tắt một đặc trưng | Số lượng đặc trưng, các nhóm phụ thuộc nhau |

Láng giềng quá nhỏ thường khiến tìm kiếm chậm vượt rào cản; láng giềng quá lớn có thể làm phần lớn đề xuất kém chất lượng. Có thể thử nhiều phép biến đổi và so sánh bằng cùng ngân sách **số lần đánh giá hàm mục tiêu**.

## 3. Quy tắc chấp nhận Metropolis

Xét nghiệm hiện tại \(x\) và nghiệm mới \(x'\). Định nghĩa:

\[
\Delta=f(x')-f(x).
\]

Với bài toán **tối thiểu hóa**:

\[
P(\text{chấp nhận }x')=
\begin{cases}
1, & \Delta \le 0,\\
\exp(-\Delta/T), & \Delta > 0,\ T>0.
\end{cases}
\]

Khi \(\Delta>0\), lấy một số ngẫu nhiên \(u\) phân bố đều trên \([0,1)\); chấp nhận nếu \(u<e^{-\Delta/T}\).

Ba tình huống:

- **Tốt hơn:** \(\Delta<0\), luôn chấp nhận.
- **Bằng nhau:** \(\Delta=0\), thường luôn chấp nhận trong quy tắc này.
- **Xấu hơn:** \(\Delta>0\), có xác suất chấp nhận phụ thuộc cả **mức xấu đi** và **nhiệt độ**.

### 3.1. Tính thử xác suất

Giả sử nghiệm hiện tại có chi phí \(f(x)=100\) và nghiệm đề xuất có chi phí \(f(x')=104\), tức \(\Delta=4\).

| Nhiệt độ \(T\) | Xác suất chấp nhận \(e^{-4/T}\) | Ý nghĩa |
|---:|---:|---|
| 20 | \(\approx 0{,}8187\) | Dễ chấp nhận để khám phá |
| 4 | \(\approx 0{,}3679\) | Thận trọng hơn |
| 2 | \(\approx 0{,}1353\) | Hiếm hơn |
| 0,5 | \(\approx 0{,}000335\) | Gần như chỉ nhận bước không xấu đi |

Nếu tại \(T=2\) rút được \(u=0{,}10\), chấp nhận vì \(0{,}10<0{,}1353\). Nếu \(u=0{,}40\), từ chối. Hai lần chạy trên cùng dữ liệu có thể đi những quỹ đạo khác nhau vì có yếu tố ngẫu nhiên.

**Không nhầm dấu:** công thức trên áp dụng cho **tối thiểu hóa**. Nếu tối đa hóa điểm thưởng \(r(x)\), có thể dùng \(f(x)=-r(x)\) trước khi áp dụng cùng mã, hoặc đổi quy ước chênh lệch một cách nhất quán.

### 3.2. Nhiệt độ không phải xác suất

\(T\) có thể bằng 10, 100 hoặc 0,02, tùy **thang giá trị của hàm chi phí**. Vì vậy không có khuyến nghị “nhiệt độ đầu 100” áp dụng cho mọi bài toán. Nếu nhân toàn bộ chi phí với 1.000 mà giữ nguyên lịch nhiệt, xác suất chấp nhận thay đổi đáng kể.

Ở \(T>0\), xác suất luôn nằm trong \((0,1)\) khi \(\Delta>0\). Để tránh chia cho 0, thuật toán nên **dừng trước khi \(T\le0\)**, hoặc định nghĩa rõ chuyển sang giai đoạn chỉ nhận bước không làm tăng chi phí.

### 3.3. Vì sao vẫn cần lưu nghiệm tốt nhất?

Vì SA đôi khi chấp nhận bước xấu hơn, **nghiệm hiện tại cuối cùng** có thể kém nghiệm tốt nhất từng tìm thấy. Do đó phải theo dõi:

\[
x_{\text{best}}=\arg\min_{x\text{ đã thăm}} f(x).
\]

Khi kết thúc, báo cáo \(x_{\text{best}}\) cùng \(f(x_{\text{best}})\), ngân sách đã dùng và cấu hình chạy. Một chuỗi SA tiêu chuẩn không bảo đảm trả tối ưu toàn cục sau một số bước hữu hạn.

## 4. Lịch giảm nhiệt quyết định cách khám phá

**Lịch giảm nhiệt (*cooling schedule*)** là quy tắc xác định nhiệt độ theo thời gian. Gọi \(T_k\) là nhiệt độ tại mức \(k=0,1,\dots\). Ở mỗi mức, có thể thử \(L_k\) bước tạo láng giềng trước khi chuyển sang \(T_{k+1}\).

Lịch ảnh hưởng trực tiếp đến:

1. Số bước xấu hơn được chấp nhận lúc đầu.
2. Thời gian thuật toán khám phá các vùng nghiệm khác nhau.
3. Tốc độ chuyển sang khai thác cục bộ.
4. Tổng thời gian chạy và độ biến động giữa các seed.

### 4.1. Lịch hình học (*geometric cooling*)

\[
T_{k+1}=\alpha T_k,\qquad 0<\alpha<1.
\]

Đây là lựa chọn thực hành phổ biến vì dễ hiểu, luôn dương nếu \(T_0>0\), dễ điều chỉnh ngân sách và số mức nhiệt.

Ví dụ \(T_0=20\) và \(\alpha=0{,}9\):

| Mức \(k\) | \(T_k=20\cdot0{,}9^k\) |
|---:|---:|
| 0 | 20,000 |
| 1 | 18,000 |
| 2 | 16,200 |
| 5 | \(\approx 11{,}810\) |
| 10 | \(\approx 6{,}974\) |

\(\alpha\) **nhỏ hơn** làm nhiệt độ giảm nhanh; \(\alpha\) **gần 1** làm giảm chậm hơn và thường tốn thêm lượt đánh giá nếu cùng điều kiện dừng nhiệt độ.

Khi cần đạt từ \(T_0\) đến \(T_{\text{end}}\) sau \(K\) lần nhân, chọn:

\[
\alpha=\left(\frac{T_{\text{end}}}{T_0}\right)^{1/K}.
\]

Ví dụ \(T_0=20\), \(T_{\text{end}}=0{,}2\) và \(K=100\), ta có \(\alpha=0{,}01^{1/100}\approx0{,}9550\). Nếu thử 20 láng giềng tại **mỗi mức** \(k=0,\ldots,100\), ngân sách dự kiến là \(101\times20=2.020\) lần đề xuất. Cần thống nhất việc mức cuối có được chạy hay chỉ dùng làm điều kiện dừng để tránh lệch một mức.

### 4.2. Lịch tuyến tính (*linear cooling*)

\[
T_k=\max(T_{\min},T_0-k\delta),\qquad\delta>0.
\]

Ưu điểm: dễ tính toán và kiểm soát số mức. Nhược điểm: số tuyệt đối \(\delta\) phụ thuộc vào thang chi phí; gần cuối, tỉ lệ giảm tương đối có thể lớn làm mất khả năng khám phá nhanh. Nếu cần dừng ở \(T_{\min}\), không nên tiếp tục vô hạn sau khi chạm ngưỡng chỉ vì hàm `max` giữ nhiệt độ không đổi.

### 4.3. Lịch logarit (*logarithmic cooling*)

Một dạng là:

\[
T_k=\frac{c}{\ln(k+k_0)},\qquad k\ge0,\ k_0>1,\ c>0.
\]

Nhiệt độ giảm rất chậm. Trong **những điều kiện toán học cụ thể** như không gian trạng thái hữu hạn, cơ chế tạo láng giềng có thể khám phá các trạng thái cần thiết, giả định phù hợp về quá trình chuyển và một hằng số \(c\) đủ lớn so với các rào cản năng lượng, lịch logarit liên quan đến các kết quả **hội tụ tiệm cận** tới nghiệm tối ưu toàn cục.

Điều này **không bảo đảm** rằng SA chạy trong thời gian hữu hạn sẽ tìm đúng tối ưu toàn cục, cũng không chứng minh mọi dạng lịch logarit đều hội tụ trên mọi bài toán. Với ngân sách tính toán thực tế, lịch chậm như vậy có thể không phù hợp.

### 4.4. Lịch thích ứng (*adaptive cooling*) và tăng nhiệt lại (*reheating*)

Có thể quan sát hành vi của quá trình tìm kiếm:

- Nếu tỷ lệ chấp nhận bước đi **xấu hơn** giảm quá sớm, làm chậm tốc độ giảm hoặc tăng nhiệt trong phạm vi cho phép.
- Nếu quá nhiều bước xấu hơn vẫn được chấp nhận ở giai đoạn cuối, có thể tăng tốc làm lạnh.
- Nếu không cải thiện sau nhiều lượt, thử khởi động lại từ nghiệm mới hoặc tăng nhiệt có kiểm soát để thoát vùng hiện tại.

Các lựa chọn này cần có quy tắc rõ, tránh “chỉnh nhiệt tùy cảm giác” ngay trên tập đánh giá cuối. Một lịch thích ứng hay reheating **không mặc nhiên kế thừa** bảo đảm hội tụ của một lịch lý thuyết khác.

### 4.5. So sánh lịch theo nhu cầu

| Lịch | Điều khiển chính | Ưu điểm | Giới hạn |
|---|---|---|---|
| Hình học | \(T_0,\alpha,T_{\min}\) | Đơn giản, dễ tái lập, tiện gắn ngân sách | Dễ làm lạnh quá nhanh hoặc quá chậm nếu \(\alpha\) không phù hợp |
| Tuyến tính | \(T_0,\delta,T_{\min}\) | Dễ đặt số mức chính xác | Nhạy với thang chi phí và tốc độ giảm ở cuối |
| Logarit | \(c,k_0\) | Có ý nghĩa trong một số chứng minh hội tụ tiệm cận | Rất chậm; không hứa hẹn hiệu quả tốt trong ngân sách nhỏ |
| Thích ứng/reheating | Ngưỡng chấp nhận, độ ì, quy tắc điều chỉnh | Phản ứng với diễn biến thực tế | Nhiều siêu tham số, khó so sánh và phân tích lý thuyết hơn |

Không có lịch giảm nhiệt luôn tốt nhất. Mục tiêu là **chọn cấu hình phù hợp độ gồ ghề của hàm chi phí, kích thước không gian nghiệm và ngân sách tính toán**, rồi kiểm chứng bằng nhiều lần chạy.

## 5. Chọn nhiệt độ đầu từ độ tăng chi phí

Chọn nhiệt độ đầu có thể dựa trên **các bước chuyển xấu hơn điển hình** thay vì một con số tùy ý.

Nếu muốn chấp nhận một bước xấu hơn với độ tăng \(\Delta_{\text{ref}}>0\) bằng xác suất \(p_0\in(0,1)\), từ công thức Metropolis:

\[
p_0=e^{-\Delta_{\text{ref}}/T_0}
\quad\Rightarrow\quad
T_0=-\frac{\Delta_{\text{ref}}}{\ln(p_0)}.
\]

Ví dụ \(\Delta_{\text{ref}}=17\) đơn vị chi phí, mong muốn xác suất chấp nhận ban đầu \(p_0=0{,}5\):

\[
T_0=-\frac{17}{\ln 0{,}5}\approx24{,}52.
\]

Đây là cách **hiệu chỉnh tương đối với thang chi phí**, không phải bảo đảm thuật toán sẽ chấp nhận 50% *mọi* đề xuất. Những bước tăng chi phí nhỏ hơn 17 có xác suất cao hơn 0,5; bước tăng lớn hơn có xác suất thấp hơn. Tỷ lệ chấp nhận quan sát được còn phụ thuộc vào **phân phối \(\Delta\)** do bộ sinh láng giềng tạo ra.

Quy trình thực hành có thể là:

1. Tạo một hoặc vài nghiệm khởi đầu hợp lệ.
2. Lấy một số mẫu láng giềng, tính các \(\Delta>0\) mà không dùng dữ liệu đánh giá cuối để tối ưu cấu hình.
3. Chọn một thống kê đại diện cho mức tăng chi phí, ví dụ trung vị \(\Delta_{\text{ref}}\), rồi chọn xác suất mục tiêu \(p_0\).
4. Suy ra \(T_0\), theo dõi tỷ lệ chấp nhận thực tế và điều chỉnh trên **tập bài toán dùng để phát triển**.
5. Ghi rõ cách lấy mẫu, seed và thống kê được dùng.

Nếu không có bước chuyển xấu hơn trong những mẫu thử, công thức này chưa xác định được mức tham chiếu; cần xem lại bộ sinh láng giềng hoặc dùng chiến lược hiệu chỉnh khác. Không tự suy ra \(T_0=0\).

## 6. Một ví dụ thực tế: xếp thứ tự công việc trong dự án ML

Giả sử nhóm thực hiện một dự án học máy cổ điển. Một người phụ trách triển khai các công việc theo **thứ tự nối tiếp**, mỗi công việc có thời lượng ước tính và hệ số ưu tiên \(w_i\). Có các quan hệ phụ thuộc: muốn kiểm thử mô hình phải hoàn thành baseline và kiểm tra chất lượng dữ liệu; muốn báo cáo phải có kết quả kiểm thử và tài liệu.

| Công việc | Mã | Thời lượng (giờ) | Trọng số ưu tiên \(w_i\) | Phụ thuộc |
|---|---|---:|---:|---|
| Thu thập dữ liệu | A | 3 | 2 | Không |
| Kiểm tra chất lượng | B | 1 | 5 | A |
| Làm sạch dữ liệu | C | 4 | 3 | A |
| Thiết kế đặc trưng | D | 2 | 6 | C |
| Huấn luyện baseline | E | 2 | 4 | D |
| Kiểm thử mô hình | F | 2 | 9 | B và E |
| Viết tài liệu | G | 1 | 7 | A |
| Báo cáo kết quả | H | 1 | 8 | F và G |

Giả định thời lượng và ưu tiên ở đây **chỉ để minh họa thuật toán**, không phải ước lượng từ một dự án thật.

### 6.1. Biểu diễn trạng thái và tính hợp lệ

Một nghiệm là hoán vị các mã `A,B,C,D,E,F,G,H`. Nghiệm hợp lệ khi **mọi công việc phụ thuộc xuất hiện trước công việc cần nó**. Ví dụ:

`A → B → C → D → E → F → G → H` là hợp lệ.

Ngược lại, `A → C → D → E → F → B → G → H` **không hợp lệ** vì F cần B hoàn thành trước.

Có thể tạo láng giềng bằng cách **hoán đổi hai công việc liền kề** và chỉ nhận hoán đổi nếu vẫn thỏa ràng buộc. Với các quan hệ phụ thuộc tạo thành một đồ thị có hướng không chu trình, các thứ tự topo hợp lệ có thể được nối với nhau bằng chuỗi hoán đổi liền kề những phần tử không bị ràng buộc thứ tự trực tiếp hoặc gián tiếp; đây là lý do phép đổi chỗ liền kề là điểm bắt đầu hợp lý.

### 6.2. Hàm chi phí: tổng thời gian hoàn thành có trọng số

Với một thứ tự công việc \(x=(x_1,\dots,x_n)\), đặt:

\[
C_{x_k}=\sum_{j=1}^{k}p_{x_j},
\qquad
f(x)=\sum_{k=1}^{n} w_{x_k}C_{x_k}.
\]

Trong đó \(p_i\) là số giờ làm công việc \(i\), \(C_i\) là thời điểm hoàn thành công việc kể từ khi bắt đầu, và \(w_i\) là trọng số ưu tiên. \(f\) có đơn vị “giờ nhân trọng số” và càng nhỏ càng tốt. Hàm này ưu tiên hoàn thành các công việc có trọng số lớn sớm hơn, nhưng vẫn phải tôn trọng điều kiện tiên quyết.

**Cần phân biệt:** tổng thời gian thực hiện tất cả công việc luôn bằng \(3+1+4+2+2+2+1+1=16\) giờ trong giả định làm nối tiếp, bất kể thứ tự. SA ở đây không thể giảm tổng 16 giờ, mà cố gắng giảm **tổng thời điểm hoàn thành có trọng số**. Nếu mục tiêu nghiệp vụ thực sự là giảm thời gian kết thúc toàn dự án (makespan), đây **không phải** hàm mục tiêu thích hợp cho giả định chỉ có một người làm nối tiếp.

Với thứ tự ban đầu `A,B,C,D,E,F,G,H`:

| Mã | Thời điểm hoàn thành \(C_i\) | \(w_iC_i\) |
|---|---:|---:|
| A | 3 | 6 |
| B | 4 | 20 |
| C | 8 | 24 |
| D | 10 | 60 |
| E | 12 | 48 |
| F | 14 | 126 |
| G | 15 | 105 |
| H | 16 | 128 |
| **Tổng** |  | **517** |

Thử đổi hai công việc B và C để được `A,C,B,D,E,F,G,H`, thứ tự vẫn hợp lệ nhưng chi phí tăng lên **534**, tức \(\Delta=+17\). Đây là bước **xấu hơn** có thể được SA chấp nhận ở nhiệt độ đủ cao.

Thử đổi F và G để được `A,B,C,D,E,G,F,H`, vẫn hợp lệ và chi phí giảm xuống **512**, tức \(\Delta=-5\): SA **luôn chấp nhận** nếu đề xuất bước này.

Từ ví dụ này, có thể hiệu chỉnh \(T_0\) theo \(\Delta_{\text{ref}}=17\) hoặc dùng nhiều bước thử để chọn một giá trị đại diện đáng tin cậy hơn.

## 7. Cài đặt SA bằng Python có thể chạy độc lập

Đoạn mã dưới đây chỉ dùng thư viện chuẩn Python. Nó mô hình hóa **cùng một bài toán lập lịch** đã định nghĩa và có kiểm tra tính hợp lệ của láng giềng. Thuật toán trả về **nghiệm tốt nhất từng gặp**, lịch sử theo mức nhiệt và số lượt đánh giá láng giềng.

~~~python
import math
import random

TASKS = {
    "A": {"duration": 3, "weight": 2, "requires": ()},
    "B": {"duration": 1, "weight": 5, "requires": ("A",)},
    "C": {"duration": 4, "weight": 3, "requires": ("A",)},
    "D": {"duration": 2, "weight": 6, "requires": ("C",)},
    "E": {"duration": 2, "weight": 4, "requires": ("D",)},
    "F": {"duration": 2, "weight": 9, "requires": ("B", "E")},
    "G": {"duration": 1, "weight": 7, "requires": ("A",)},
    "H": {"duration": 1, "weight": 8, "requires": ("F", "G")},
}

INITIAL = ("A", "B", "C", "D", "E", "F", "G", "H")


def is_valid(order):
    if len(order) != len(TASKS) or set(order) != set(TASKS):
        return False
    pos = {task: i for i, task in enumerate(order)}
    return all(
        pos[parent] < pos[task]
        for task, spec in TASKS.items()
        for parent in spec["requires"]
    )


def objective(order):
    """Tổng thời điểm hoàn thành có trọng số, cần order hợp lệ."""
    if not is_valid(order):
        raise ValueError("Lịch không hợp lệ")
    time_elapsed = 0
    cost = 0
    for task in order:
        time_elapsed += TASKS[task]["duration"]
        cost += TASKS[task]["weight"] * time_elapsed
    return cost


def random_valid_neighbor(order, rng):
    """Chọn ngẫu nhiên một hoán đổi kề nhau giữ lịch hợp lệ."""
    candidates = []
    for i in range(len(order) - 1):
        proposed = list(order)
        proposed[i], proposed[i + 1] = proposed[i + 1], proposed[i]
        proposed = tuple(proposed)
        if is_valid(proposed):
            candidates.append(proposed)
    return rng.choice(candidates) if candidates else None


def simulated_annealing(
    initial=INITIAL,
    *,
    initial_temp=25.0,
    cooling_rate=0.95,
    min_temp=0.2,
    trials_per_temp=30,
    max_levels=120,
    seed=42,
):
    if not is_valid(initial):
        raise ValueError("Nghiệm ban đầu phải hợp lệ")
    if not (0.0 < min_temp < initial_temp):
        raise ValueError("Yêu cầu 0 < min_temp < initial_temp")
    if not (0.0 < cooling_rate < 1.0):
        raise ValueError("Yêu cầu 0 < cooling_rate < 1")
    if trials_per_temp <= 0 or max_levels <= 0:
        raise ValueError("Ngân sách phải là số nguyên dương")

    rng = random.Random(seed)
    current = tuple(initial)
    current_cost = objective(current)
    best = current
    best_cost = current_cost
    temperature = initial_temp
    history = []
    total_proposals = 0

    for level in range(max_levels):
        if temperature < min_temp:
            break
        accepted = 0
        accepted_worse = 0
        proposals_this_level = 0
        no_neighbor = False

        for _ in range(trials_per_temp):
            candidate = random_valid_neighbor(current, rng)
            if candidate is None:
                no_neighbor = True
                break

            proposals_this_level += 1
            total_proposals += 1
            candidate_cost = objective(candidate)
            delta = candidate_cost - current_cost

            # Không gọi exp khi delta <= 0; tránh overflow vô ích.
            should_accept = (
                delta <= 0 or rng.random() < math.exp(-delta / temperature)
            )
            if should_accept:
                current = candidate
                current_cost = candidate_cost
                accepted += 1
                if delta > 0:
                    accepted_worse += 1

                if current_cost < best_cost:
                    best = current
                    best_cost = current_cost

        history.append({
            "level": level,
            "temperature": temperature,
            "current_cost": current_cost,
            "best_cost": best_cost,
            "proposals": proposals_this_level,
            "accepted": accepted,
            "accepted_worse": accepted_worse,
        })
        if no_neighbor:
            break
        temperature *= cooling_rate

    return {
        "best_order": best,
        "best_cost": best_cost,
        "current_cost": current_cost,
        "proposals": total_proposals,
        "history": history,
    }


assert is_valid(INITIAL)
assert objective(INITIAL) == 517
assert objective(("A", "C", "B", "D", "E", "F", "G", "H")) == 534
assert objective(("A", "B", "C", "D", "E", "G", "F", "H")) == 512

result = simulated_annealing()
assert is_valid(result["best_order"])
assert result["best_cost"] <= objective(INITIAL)

print("Thứ tự tốt nhất:", result["best_order"])
print("Chi phí tốt nhất:", result["best_cost"])
print("Số lượt đề xuất:", result["proposals"])
~~~

### 7.1. Đọc cài đặt cho đúng

- `random.Random(seed)` tạo bộ sinh ngẫu nhiên độc lập giúp các lần chạy với **cùng mã, dữ liệu và cấu hình** tái lập. Không nên dùng một seed duy nhất để tuyên bố thuật toán luôn tốt.
- `random_valid_neighbor` xét các cặp liền kề và chọn ngẫu nhiên **trong số những cặp hợp lệ**. Với bài toán 8 công việc, cách này rõ ràng; khi có hàng nghìn công việc, cần tối ưu cách tạo hoặc kiểm tra láng giềng.
- `current_cost` là chi phí nghiệm đang đi trên quỹ đạo tìm kiếm. `best_cost` là chi phí nhỏ nhất từng gặp, chỉ giảm hoặc giữ nguyên.
- `accepted_worse` đếm số bước **xấu hơn được nhận**; nó không bằng toàn bộ số bước xấu hơn đã được đề xuất. Nếu muốn đo tỷ lệ chấp nhận riêng cho bước xấu, cần bổ sung bộ đếm `proposed_worse`.
- `max_levels` và `trials_per_temp` đặt **ngân sách tối đa** cho số đề xuất, còn `min_temp` có thể khiến thuật toán dừng sớm hơn.
- Nếu không có hoán đổi hợp lệ, thuật toán dừng. Trong ví dụ lập lịch, mọi nghiệm hợp lệ vẫn là kết quả dùng được; tìm thêm lời giải khác có thể cần thay đổi phép sinh láng giềng.

Mã minh họa SA tổng quát trên bài toán lập lịch có ràng buộc; nó **không** huấn luyện mô hình ML và **không** tính chất lượng dự đoán của một mô hình. Giá trị mục tiêu có đơn vị “giờ nhân trọng số”, không phải accuracy hay xác suất.

### 7.2. Không nên tin một lần chạy đơn lẻ

Nếu muốn so sánh với lịch nhiệt khác, hãy giữ cố định dữ liệu công việc, hàm mục tiêu, bộ sinh láng giềng, chính sách đánh giá và ngân sách:

~~~python
seeds = [11, 22, 33, 44, 55]

results = [
    simulated_annealing(seed=s)["best_cost"]
    for s in seeds
]
print("Chi phí tốt nhất từng seed:", results)
print("Trung bình:", sum(results) / len(results))
print("Tốt nhất trong các lần chạy:", min(results))
~~~

Danh sách trên chỉ tạo **khuôn phép thử**; giá trị cụ thể phụ thuộc quá trình chạy. Khi báo cáo nghiêm túc, nên bổ sung trung vị, độ lệch chuẩn hoặc phân vị, số lần đạt một ngưỡng chi phí mục tiêu và **phân bố chi phí**, không chỉ kết quả tốt nhất tình cờ của một seed.

## 8. Lựa chọn lịch giảm nhiệt với ngân sách hữu hạn

Để đưa một cấu hình SA vào thí nghiệm, chốt đồng thời:

1. **Nhiệt độ đầu \(T_0\):** dựa trên chênh lệch chi phí của các bước xấu hơn và xác suất chấp nhận mong muốn.
2. **Tốc độ giảm:** ví dụ lịch hình học với \(\alpha\) trong \((0,1)\).
3. **Số bước tại mỗi nhiệt độ:** quá ít có thể chưa khám phá đủ, quá nhiều khiến tốn thời gian ở mức nhiệt không còn hữu ích.
4. **Điểm dừng:** \(T_{\min}\), số đề xuất, thời gian hoặc không cải thiện sau nhiều bước. Nếu đặt nhiều điều kiện, ghi rõ điều kiện nào được kích hoạt.
5. **Số khởi động độc lập:** một lần chạy có thể rơi vào vùng nghiệm kém; nhiều seed giúp đánh giá độ biến động và tăng cơ hội có nghiệm tốt trong cùng ngân sách tổng.

### 8.1. Hai lịch có chi phí tính toán khác nhau

Giả sử \(T_0=20\), \(T_{\min}=0{,}2\), thử 20 láng giềng mỗi mức:

| Lịch hình học | Số lần nhân để \(T_k\) xuống gần 0,2 | Nhận xét |
|---|---:|---|
| \(\alpha=0{,}80\) | Khoảng 21 lần | Làm lạnh nhanh, ít thời gian khám phá |
| \(\alpha=0{,}95\) | Khoảng 90 lần | Nhiều mức nhiệt hơn, tốn thêm đề xuất |
| \(\alpha=0{,}99\) | Khoảng 459 lần | Rất chậm với cùng số lần thử mỗi mức |

Các con số là ước lượng từ \(\ln(T_{\min}/T_0)/\ln\alpha\). **Chú ý phép so sánh công bằng:** nếu so ba lịch trên theo cùng \(T_{\min}\) và cùng 20 đề xuất mỗi mức, chúng tiêu thụ **ngân sách khác nhau**. Để biết lịch nào **hiệu quả hơn**, hãy so sánh ở cùng một số lần đánh giá mục tiêu, hoặc cùng thời gian máy trong điều kiện tương tự.

Ví dụ, trong giới hạn tổng **2.000 lần đề xuất**, cấu hình \(\alpha=0{,}95\) có thể phân bổ khoảng 20–25 đề xuất mỗi mức; \(\alpha=0{,}80\) có thể phân bổ nhiều đề xuất hơn mỗi mức hoặc khởi động lại nhiều lần. Cần báo cáo cách phân bổ, không chỉ mỗi \(\alpha\).

### 8.2. Theo dõi thông tin gì trong lịch sử?

Ở từng mức nhiệt, nên ghi:

| Trường theo dõi | Công dụng |
|---|---|
| \(T_k\) | Xác định giai đoạn nóng/lạnh |
| Số láng giềng đề xuất | Xác định ngân sách thực tế |
| Số đề xuất làm tăng chi phí | Đánh giá độ khó bộ sinh láng giềng |
| Số bước xấu hơn được chấp nhận | Quan sát mức độ khám phá |
| Tỷ lệ chấp nhận tổng và tỷ lệ chấp nhận bước xấu | Phát hiện nóng/lạnh không phù hợp |
| Chi phí nghiệm hiện tại | Xem quỹ đạo có dao động hay không |
| Chi phí nghiệm tốt nhất từ đầu | Quan sát tiến độ cải thiện bền vững |
| Thời gian, bộ nhớ | Đánh giá khả năng triển khai |

Không nên diễn giải đường `current_cost` thỉnh thoảng tăng là lỗi: đây chính là hành vi SA được thiết kế để có thể thoát cực tiểu cục bộ. Đường `best_cost` thì **không được tăng** nếu phần cập nhật nghiệm tốt nhất được viết đúng.

## 9. So sánh với baseline và kiểm tra tính đúng

Trong dự án thuộc **AI_MACHINE_LEARNING**, SA phải được so sánh với một phương pháp đơn giản trước khi kết luận nó hữu ích.

Đối với bài toán thứ tự công việc:

- **Baseline 1 — Giữ lịch hợp lệ ban đầu:** `A,B,C,D,E,F,G,H` có chi phí **517**.
- **Baseline 2 — Local search chỉ nhận cải thiện:** thử đổi các cặp liền kề hợp lệ; nếu có láng giềng rẻ hơn, chuyển sang đó, lặp lại cho tới khi không còn cải thiện.
- **Baseline 3 — Thứ tự ưu tiên tham lam:** mỗi lần chọn trong các công việc **đã đủ điều kiện** theo một điểm cố định, ví dụ tỷ lệ \(w_i/p_i\); đây là heuristic, không có bảo đảm tối ưu khi có quan hệ phụ thuộc.
- **Đối chiếu bằng vét cạn ở bài toán nhỏ:** với 8 công việc, có thể liệt kê tất cả thứ tự hợp lệ để biết nghiệm tối ưu thật của ví dụ; dùng làm phép kiểm tra thuật toán, **không** coi vét cạn là giải pháp phù hợp cho mọi bài toán lớn.

### 9.1. Kiểm tra bài toán và phép tính trước khi tối ưu

Một số kiểm tra độc lập có ích:

~~~python
assert is_valid(INITIAL)
assert not is_valid(("A", "C", "D", "E", "F", "B", "G", "H"))
assert objective(INITIAL) == 517

# Hoán đổi hai công việc độc lập, vẫn giữ ràng buộc.
candidate = ("A", "B", "C", "D", "E", "G", "F", "H")
assert is_valid(candidate)
assert objective(candidate) == 512
~~~

Các kiểm tra này dùng dữ kiện đã biết để phát hiện lỗi ở hàm mục tiêu và hàm kiểm tra ràng buộc. Chúng **không chứng minh** thuật toán luôn tìm tối ưu; để đánh giá chất lượng thuật toán cần các thí nghiệm độc lập trên nhiều đầu vào.

### 9.2. Báo cáo thí nghiệm cần gì?

| Nội dung | Cần ghi rõ |
|---|---|
| Bài toán | Tập công việc, phụ thuộc, thời lượng, trọng số, đơn vị và tiêu chí tối ưu |
| Baseline | Lịch ban đầu, greedy hoặc local search; cách tạo và chi phí |
| Biến thể SA | Bộ sinh láng giềng, xử lý ràng buộc, lịch nhiệt, \(T_0\), \(\alpha\), \(T_{\min}\) |
| Ngân sách | Số lần đánh giá hàm mục tiêu, số lần khởi động, giới hạn thời gian |
| Ngẫu nhiên | Danh sách seed, phiên bản mã, môi trường chạy |
| Chất lượng | Trung bình/trung vị/độ phân tán chi phí tốt nhất, chênh lệch so với baseline |
| Tính hợp lệ | Tỷ lệ nghiệm trả về thỏa điều kiện tiên quyết |
| Rủi ro triển khai | Chi phí tính toán, khả năng tái lập, thời gian thực thi, sai lệch do dữ liệu đầu vào |

**Không so sánh** lịch A có 50.000 đánh giá với lịch B có 2.000 đánh giá rồi quy chênh lệch chất lượng hoàn toàn cho công thức giảm nhiệt. Nếu chi phí tính một láng giềng khác nhau giữa các phương án, cần ghi thêm **thời gian thực tế**.

### 9.3. Độ tối ưu và “khả năng khái quát hóa”

Với bài toán tối ưu xác định, SA không “học một mô hình” theo nghĩa ML. Do đó không thể dùng bộ khái niệm train/validation/test của ML một cách máy móc trên **một lần tìm kiếm**.

Tuy nhiên, nếu muốn khẳng định **một cấu hình SA** hoạt động tốt trên nhiều bài toán, nên:

1. Dùng một tập **bài toán phát triển** để lựa chọn lịch nhiệt, láng giềng và ngân sách.
2. Đánh giá trên **những bài toán mới** chưa dùng để tinh chỉnh, có quy mô và mức ràng buộc đại diện.
3. Báo cáo phân phối kết quả qua nhiều seed cho từng bài toán mới.

Đây là cách kiểm tra cấu hình có **khái quát hóa qua các instance**, tương tự tinh thần tránh đánh giá thiên lệch trong ML, nhưng không biến SA thành một mô hình dự đoán được huấn luyện.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
Đổi dấu \(\Delta\) khi tối thiểu hóa | Thường ưu tiên bước xấu và từ chối bước tốt | Đặt \(\Delta=f(x')-f(x)\), kiểm tra bằng ví dụ cụ thể |
Cho \(T=0\) rồi tính `exp(-delta/T)` | Chia cho 0 | Dừng ở \(T_{\min}>0\) hoặc chuyển chế độ rõ ràng |
Chỉ trả nghiệm cuối | Có thể trả nghiệm kém hơn nghiệm đã từng tìm thấy | Luôn lưu `best` và `best_cost` |
Hàm chi phí sai mục tiêu | Tối ưu một đại lượng không giúp nghiệp vụ | Kiểm tra đơn vị, mục tiêu và ví dụ tính tay |
Sinh láng giềng vi phạm ràng buộc | Có thể tạo lịch bất khả thi | Chỉ tạo láng giềng hợp lệ hoặc dùng penalty kèm kiểm tra cuối |
Giảm nhiệt quá nhanh | Dễ kẹt ở vùng nghiệm kém | Hiệu chỉnh \(T_0\), \(\alpha\), số lượt thử |
Giảm nhiệt quá chậm trong ngân sách nhỏ | Tốn thời gian khám phá mà chưa khai thác | Cố định ngân sách và thử lịch phù hợp |
Không khớp thang chi phí với \(T_0\) | Xác suất chấp nhận khác hoàn toàn dự kiến | Lấy mẫu chênh lệch \(\Delta\) và hiệu chỉnh |
Chỉ chạy một seed | Đánh giá kết quả do ngẫu nhiên thành chất lượng ổn định | Báo cáo nhiều seed, thống kê độ phân tán |
Chỉ báo chi phí tốt nhất trong hàng trăm thử nghiệm | Chọn kết quả may mắn, khó tái lập | Chốt quy trình thử và báo cáo cả phân phối |
So sánh lịch với số lượt đánh giá khác nhau | Không xác định cải thiện do lịch hay ngân sách | So sánh trên cùng ngân sách |
Khẳng định có bảo đảm tối ưu hữu hạn | Đánh giá quá mức khả năng SA | Tách kết quả thực nghiệm và định lý hội tụ tiệm cận có điều kiện |
Mô hình hóa thiếu phụ thuộc | Thuật toán trả lịch trông tốt nhưng không thực thi được | Xác thực trạng thái, điều kiện tiên quyết và nghiệm cuối |

## 11. Bài tập tự luyện

### Bài 1 — Tính xác suất chấp nhận

Bài toán đang **tối thiểu hóa**. Nghiệm hiện tại có chi phí 120, láng giềng có chi phí 126.

1. Tính \(\Delta\).
2. Với \(T=3\), tính xác suất chấp nhận láng giềng.
3. Thuật toán có nhận láng giềng nếu \(u=0{,}10\)? Nếu \(u=0{,}20\)?
4. Khi \(T=12\), xác suất thay đổi ra sao?

### Bài 2 — Tìm lỗi hàm mục tiêu

Một nhóm có 5 công việc làm **nối tiếp**, tổng thời lượng 20 giờ và không thay đổi theo thứ tự. Họ dùng SA để đổi thứ tự với mục tiêu **giảm tổng thời gian hoàn thành tất cả công việc**, nhưng định nghĩa chi phí là **tổng các thời lượng công việc**.

1. SA có thể cải thiện chi phí này bằng đổi thứ tự hay không?
2. Nếu nghiệp vụ thật sự muốn công việc quan trọng được hoàn thành sớm, gợi ý một hàm mục tiêu phù hợp hơn.
3. Nếu có hai người làm việc song song với điều kiện trước–sau, cần bổ sung gì vào biểu diễn trạng thái và phép đánh giá?

### Bài 3 — Lịch giảm nhiệt và ngân sách

Chọn lịch hình học \(T_0=100\), \(\alpha=0{,}8\).

1. Tính \(T_1,T_2,T_3\).
2. Nêu cách tìm mức \(k\) đầu tiên để \(T_k<10\).
3. Nếu thử 15 láng giềng mỗi mức, làm sao tính **số đề xuất** khi chạy từ \(k=0\) đến hết mức \(k=3\)?
4. Tại sao không thể kết luận lịch \(\alpha=0{,}99\) luôn tốt hơn chỉ vì có nhiều mức nhiệt hơn?

### Bài 4 — Tìm láng giềng hợp lệ

Xét các công việc A, B, C, D với điều kiện **A trước C** và **B trước D**. Thứ tự hiện tại là `A,B,C,D`.

1. Hoán đổi cặp liền kề nào giữ thứ tự hợp lệ?
2. Hoán đổi cặp nào vi phạm ràng buộc?
3. Nếu bộ sinh láng giềng chỉ được phép tạo đổi chỗ hợp lệ, một thay đổi làm giảm chi phí có xác suất được chấp nhận bằng bao nhiêu?

### Bài 5 — Thiết kế thí nghiệm so sánh

Hai lịch hình học chạy trên cùng bài toán:

- Cấu hình A: \(\alpha=0{,}85\), 10 đề xuất mỗi mức, 10 seed.
- Cấu hình B: \(\alpha=0{,}98\), 40 đề xuất mỗi mức, 10 seed.

Cả hai đều dừng tại một ngưỡng nhiệt độ như nhau.

1. Có thể so sánh chất lượng của hai cấu hình và kết luận khác biệt chỉ do \(\alpha\) không? Vì sao?
2. Đề xuất quy trình so sánh công bằng hơn.
3. Ngoài chi phí tốt nhất, cần ghi ít nhất bốn chỉ số hoặc thông tin nào?

## 12. Gợi ý tự đối chiếu

### Đáp án Bài 1

\(\Delta=126-120=6\). Ở \(T=3\),

\[
p=e^{-6/3}=e^{-2}\approx0{,}1353.
\]

Do đó \(u=0{,}10\) dẫn đến **chấp nhận**, \(u=0{,}20\) dẫn đến **từ chối**. Ở \(T=12\), \(p=e^{-0{,}5}\approx0{,}6065\), cao hơn nhiều. Nhiệt độ lớn giúp chấp nhận bước xấu hơn thường xuyên hơn.

### Đáp án Bài 2

Nếu tất cả công việc đều làm nối tiếp, tổng thời lượng 20 giờ không phụ thuộc thứ tự, nên **mọi nghiệm có cùng chi phí** khi tối ưu tổng thời lượng. SA không thể cải thiện mục tiêu ấy bằng đổi thứ tự. Nếu cần làm sớm việc quan trọng, có thể tối thiểu hóa \(\sum_i w_i C_i\) như ví dụ ở mục 6. Khi có nhiều người làm song song, phải mô hình hóa **phân công người, thời điểm bắt đầu/kết thúc, năng lực mỗi người, phụ thuộc** và một mục tiêu như makespan hoặc trễ hạn.

### Đáp án Bài 3

- \(T_1=80,\;T_2=64,\;T_3=51{,}2\).
- Giải bất đẳng thức \(100\cdot0{,}8^k<10\), tương đương \(k>\ln(0{,}1)/\ln(0{,}8)\approx10{,}32\), nên **mức nguyên đầu tiên là 11**.
- Chạy các mức \(k=0,1,2,3\) gồm 4 mức; nếu mỗi mức đề xuất đúng 15 lần thì có **60 đề xuất**.
- Lịch \(\alpha=0{,}99\) thường tốn nhiều lượt hơn để xuống cùng ngưỡng; không thể so độ tốt mà thiếu kiểm soát ngân sách, phân phối kết quả và chất lượng nghiệm.

### Đáp án Bài 4

Với thứ tự `A,B,C,D`:

- Đổi A/B tạo `B,A,C,D` — **hợp lệ** vì A vẫn trước C và B vẫn trước D.
- Đổi B/C tạo `A,C,B,D` — **hợp lệ** vì cả hai ràng buộc vẫn giữ.
- Đổi C/D tạo `A,B,D,C` — **hợp lệ** vì A vẫn trước C và B vẫn trước D.

Trong ví dụ này **cả ba cặp kề đều hoán đổi hợp lệ**; không có cặp kề vi phạm ràng buộc. Chẳng hạn đổi **A/C** trực tiếp (không liền kề) thành `C,B,A,D` sẽ **vi phạm** yêu cầu A trước C. Một bước giảm chi phí có \(\Delta<0\) và được **chấp nhận với xác suất 1** theo quy tắc Metropolis. Câu hỏi nhằm nhắc rằng phải kiểm tra ràng buộc thay vì mặc định một cặp đổi chỗ luôn vi phạm.

### Đáp án Bài 5

Chưa thể kết luận khác biệt chất lượng **chỉ do \(\alpha\)**, vì số lượt thử mỗi mức và tổng số mức trước khi hạ nhiệt cũng khác. Có thể giữ **cùng số lần đánh giá hàm mục tiêu hoặc cùng thời gian chạy**, sử dụng cùng bộ dữ liệu, cùng phép sinh láng giềng và danh sách seed; sau đó so sánh nhiều cấu hình. Cần ghi chi phí tốt nhất từng seed, trung vị hoặc trung bình, độ phân tán, số lượt đề xuất, thời gian chạy, số nghiệm hợp lệ và tỷ lệ bước xấu hơn được chấp nhận.

## 13. Checklist áp dụng SA trong dự án

1. **Đúng bài toán:** xác định rõ tối thiểu/tối đa, đơn vị, ràng buộc và điều kiện đạt mục tiêu.
2. **Trạng thái hợp lệ:** thiết kế phép chuyển láng giềng có khả năng khám phá các vùng nghiệm cần thiết.
3. **Hàm mục tiêu kiểm chứng được:** tính tay vài nghiệm để xác nhận kết quả của mã.
4. **Nhiệt độ theo thang chi phí:** lấy mẫu chênh lệch \(\Delta\), chọn \(T_0\) theo xác suất mục tiêu hợp lý.
5. **Lịch và ngân sách rõ ràng:** ghi \(\alpha\) hoặc công thức giảm khác, số đề xuất mỗi mức, ngưỡng dừng, số lần chạy lại.
6. **Lưu nghiệm tốt nhất:** tránh trả nghiệm cuối kém hơn.
7. **Tái lập được:** lưu seed, mã và phiên bản cấu hình.
8. **So sánh baseline:** cùng mục tiêu, điều kiện dữ liệu, tài nguyên và thước đo.
9. **Đánh giá nhiều lần:** báo cáo phân phối kết quả, không chỉ một lần may mắn.
10. **Thừa nhận giới hạn:** không có bảo đảm tối ưu toàn cục sau ngân sách hữu hạn; kiểm tra điều kiện lý thuyết trước khi khẳng định tính hội tụ.

**Simulated annealing** là cách tìm kiếm cục bộ có chủ đích: chấp nhận bước tốt, đôi lúc cho phép bước xấu để vượt rào cản, rồi giảm dần mức độ khám phá theo nhiệt độ. Hiệu quả thực tế phụ thuộc vào **bài toán được mô hình hóa đúng, phép tạo láng giềng, lịch giảm nhiệt và phép đánh giá công bằng**. Chọn lịch nhiệt có cơ sở và đo kết quả trên nhiều lần chạy là cách biết thuật toán có đem lại lợi ích thực sự so với baseline hay không.
