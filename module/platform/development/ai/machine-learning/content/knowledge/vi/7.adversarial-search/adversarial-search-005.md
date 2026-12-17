# Giới hạn độ sâu, iterative deepening và phân bổ thời gian suy nghĩ

Trong chương **Tìm kiếm đối kháng** của học phần **AI_MACHINE_LEARNING**, bài toán không chỉ là tìm một đường đi tốt: ta còn phải tính đến hành động đáp trả của đối thủ. Học phần hướng tới việc **chuyển vấn đề thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa**. Tìm kiếm đối kháng minh họa rõ cách thiết kế thuật toán suy luận có giới hạn tài nguyên; hàm đánh giá trạng thái đôi khi còn được xây dựng từ đặc trưng hoặc học từ dữ liệu.

Khi không đủ thời gian duyệt hết cây trò chơi, chương trình cần quyết định **tìm sâu đến đâu**, **có nên tìm lại với độ sâu lớn hơn** và **dành bao nhiêu thời gian cho nước đi hiện tại**. Ba kỹ thuật liên quan trực tiếp là *depth-limited search*, *iterative deepening* và *time management*.

Sau bài học, bạn có thể:

1. Giải thích độ sâu tính theo *ply*, hàm đánh giá tại nút cắt và sự khác biệt giữa giá trị chính xác với giá trị ước lượng.
2. Áp dụng minimax có giới hạn độ sâu và cắt tỉa alpha–beta cho cây trò chơi nhỏ.
3. Mô tả iterative deepening và lý do ưu tiên kết quả của **lần tìm kiếm hoàn tất gần nhất** khi hết giờ.
4. Hiểu cách thứ tự duyệt nước đi, principal variation và bảng chuyển vị hỗ trợ tìm kiếm sâu hơn.
5. Phân biệt ngân sách thời gian mềm, giới hạn cứng và phần thời gian dự phòng.
6. Thiết kế thuật toán tìm kiếm trả về một nước đi hợp lệ dù việc tìm sâu bị gián đoạn.

## 1. Bài toán tìm kiếm đối kháng dưới giới hạn tài nguyên

Xét một trò chơi hai người, đi luân phiên, có thông tin đầy đủ và lợi ích đối lập. Người chơi **MAX** cố gắng tối đa hóa một điểm số; người chơi **MIN** cố gắng tối thiểu hóa cùng điểm số đó. Đây là mô hình **hai người, tổng bằng không** thường dùng để giới thiệu minimax. Các trò chơi có thông tin ẩn, xác suất hoặc nhiều người chơi cần mô hình khác hoặc phần mở rộng phù hợp.

Ta cần xác định:

| Thành phần | Ý nghĩa |
| --- | --- |
| Trạng thái $s$ | Toàn bộ thông tin cần thiết để xác định lượt chơi và các nước hợp lệ. |
| Tập hành động $A(s)$ | Các nước đi hợp lệ ở trạng thái $s$. |
| Hàm chuyển $T(s,a)$ | Trạng thái sau khi thực hiện hành động $a$. |
| Người đến lượt | MAX hay MIN; thường đổi sau mỗi nước trong trò chơi luân phiên. |
| Điều kiện kết thúc | Thắng, thua, hòa hoặc kết quả kết thúc theo luật. |
| Điểm cuối $U(s)$ | Giá trị chính xác cho MAX nếu $s$ là trạng thái kết thúc. |
| Hàm đánh giá $E(s)$ | Ước lượng giá trị trạng thái chưa kết thúc tại điểm dừng tìm kiếm. |

Ví dụ trong một trò chơi trên bàn: MAX có thể chọn một nước tăng điểm ngắn hạn, nhưng MIN có thể đáp trả và khiến MAX mất quân. Chỉ nhìn nước đi đầu tiên có thể dẫn tới quyết định sai.

Nếu có trung bình $b$ nước đi hợp lệ ở mỗi trạng thái, cây với độ sâu $d$ có xấp xỉ $b^d$ lá trong trường hợp phân nhánh gần đều. Khi $b$ lớn, số nút tăng rất nhanh:

| Độ sâu $d$ (*ply*) | Số lá khi $b=20$ (ước lượng) |
| ---: | ---: |
| 1 | 20 |
| 2 | 400 |
| 3 | 8.000 |
| 4 | 160.000 |
| 5 | 3.200.000 |
| 6 | 64.000.000 |

Đây là **ước lượng toán học**, không phải số nút đo được trong một trò chơi thực tế. Các nước đi bất hợp lệ, trạng thái kết thúc sớm, cắt tỉa và các nhánh có độ dài khác nhau sẽ làm số nút thực tế thay đổi. Tuy vậy, bảng cho thấy vì sao không thể tùy tiện tăng độ sâu.

### 1.1. Độ sâu tính bằng *ply*, không phải lượt đầy đủ của cả hai người

Trong tài liệu tìm kiếm đối kháng, **một ply là một nước đi của một người chơi**. Nếu MAX đi rồi MIN đáp trả, ta đã mở rộng **hai ply**. Độ sâu tìm kiếm $d=4$ thường có nghĩa quan sát tối đa bốn hành động liên tiếp tính từ trạng thái gốc, không phải bốn cặp nước đi. Cần thống nhất quy ước đếm để so sánh các thuật toán.

Một trạng thái **kết thúc thật** phải được xử lý bằng điểm kết thúc $U(s)$ ngay cả khi chưa chạm giới hạn độ sâu. Ngược lại, tại trạng thái chưa kết thúc nhưng hết độ sâu, ta phải dùng $E(s)$ để ước lượng.

## 2. Minimax giới hạn độ sâu

Minimax đầy đủ có thể được xác định đệ quy: tại nút MAX lấy giá trị lớn nhất của các con, tại nút MIN lấy giá trị nhỏ nhất của các con. Tuy nhiên, khi không thể đi tới tất cả trạng thái cuối, ta dùng **minimax giới hạn độ sâu** (*depth-limited minimax*).

Gọi $V_d(s)$ là giá trị của trạng thái $s$ khi còn ngân sách tìm kiếm $d$ ply:

$$
V_d(s)=
\begin{cases}
U(s), & \text{nếu }s\text{ kết thúc},\\
E(s), & \text{nếu }d=0\text{ và }s\text{ chưa kết thúc},\\
\max_{a\in A(s)}V_{d-1}(T(s,a)), & \text{nếu MAX đến lượt},\\
\min_{a\in A(s)}V_{d-1}(T(s,a)), & \text{nếu MIN đến lượt}.
\end{cases}
$$

Giả sử trò chơi xác định đúng trạng thái kết thúc và mọi trạng thái chưa kết thúc đều có ít nhất một nước hợp lệ. Nếu một trạng thái không có nước hợp lệ vì thua/hòa theo luật, **phải nhận diện là kết thúc**, không trả về điểm heuristic một cách ngẫu nhiên.

Ở gốc, MAX chọn:

$$
a^*=\arg\max_{a\in A(s_0)}V_{d-1}(T(s_0,a)).
$$

**$U$ và $E$ có ý nghĩa khác nhau:** điểm cuối là giá trị theo luật; điểm heuristic chỉ là dự báo và có thể sai. Minimax giới hạn độ sâu vì thế không tự bảo đảm chọn được nước tối ưu của toàn bộ ván chơi.

### 2.1. Ví dụ: nhìn sâu hơn làm đổi nước đi

Giả sử MAX có hai lựa chọn **A** và **B**. Nếu chỉ nhìn một ply, hàm heuristic chấm:

- Trạng thái sau A có $E=7$.
- Trạng thái sau B có $E=4$.

MAX chọn **A** ở độ sâu 1. Khi xem thêm một ply là lượt đáp trả của MIN, cây cho kết quả giả định:

~~~text
                           MAX
                          /   \
                         A     B
                      E=7     E=4     (uoc luong sau 1 ply)
                       /       \
                     MIN       MIN
                    /   \     /   \
                   3    -2   1     4  (diem cac la o do sau 2)
~~~

Ở độ sâu 2, MIN được chọn đáp trả bất lợi nhất cho MAX:

$$
V_2(A)=\min(3,-2)=-2,\qquad
V_2(B)=\min(1,4)=1.
$$

Do đó MAX chọn **B** vì $1>-2$.

| Lần tìm | Cách nhìn | A | B | Nước MAX chọn |
| --- | --- | ---: | ---: | --- |
| $d=1$ | Heuristic sau nước đầu | 7 | 4 | **A** |
| $d=2$ | Xét lượt đáp trả của MIN | -2 | 1 | **B** |

Các điểm số **chỉ là dữ kiện minh họa**, không phải kết quả thực nghiệm hoặc giá trị luôn đúng của A/B. Ví dụ cho thấy một lựa chọn trông tốt ngay sau nước đi có thể trở nên kém khi đối thủ đáp trả.

### 2.2. Giới hạn độ sâu không giải quyết hết hiệu ứng chân trời

**Hiệu ứng chân trời** (*horizon effect*) xảy ra khi một sự kiện chiến thuật quan trọng nằm ngay sau ranh giới tìm kiếm. Ví dụ, thuật toán dừng trước nước bắt quân hoặc chiếu hết của đối thủ; heuristic ở điểm dừng đánh giá trạng thái là tốt dù thực tế sắp chịu tổn thất.

Cách khắc phục phụ thuộc trò chơi:

- **Tìm sâu thêm** nếu còn tài nguyên, nhưng không thể tăng mãi.
- **Cải thiện hàm đánh giá** để nhận ra nguy cơ ở các trạng thái chưa kết thúc.
- **Quiescence search**: tại điểm cắt, tiếp tục mở rộng một số nước chiến thuật gây biến động lớn cho đến khi đạt trạng thái tương đối ổn định. Trong cờ vua, các nước bắt quân/chiếu có thể là ứng viên, tùy thiết kế; không có một định nghĩa “nước chiến thuật” chung cho mọi trò chơi.
- **Selective extension**: kéo dài tìm kiếm trên nhánh đặc biệt quan trọng theo quy tắc được kiểm nghiệm.

Quiescence cũng có thể rất tốn thời gian hoặc kéo dài ngoài ý muốn; vẫn cần điều kiện dừng và kiểm tra ngân sách. Không thể hiểu rằng mọi vị trí sau quiescence đều hoàn toàn ổn định hoặc lời giải đã trở thành tối ưu.

## 3. Alpha–beta: giảm nhánh phải xét, giữ kết quả minimax cùng độ sâu

**Cắt tỉa alpha–beta** không thay mục tiêu minimax. Với cùng độ sâu cắt, cùng hàm đánh giá và điều kiện cuối, alpha–beta trả lại **giá trị minimax như tìm kiếm không cắt tỉa** (nếu chạy hoàn tất); nó bỏ qua các nhánh được chứng minh là không thể ảnh hưởng quyết định.

Trong một đợt tìm kiếm:

- **$\alpha$** là giới hạn dưới tốt nhất đã biết cho MAX trên đường tìm kiếm.
- **$\beta$** là giới hạn trên tốt nhất đã biết cho MIN trên đường tìm kiếm.
- Khi **$\alpha\ge\beta$**, các con còn lại của nút đang xét có thể bị cắt, vì không còn khả năng thay đổi lựa chọn của nút tổ tiên.

Trong ví dụ ở phần 2.1, nếu duyệt **B trước A** ở độ sâu 2:

1. Đánh giá B: MIN chọn $\min(1,4)=1$, nên MAX tại gốc có lựa chọn điểm $1$, tức $\alpha=1$.
2. Đi tới A: giả sử MIN xét nhánh điểm $-2$ trước. MIN đã có thể đạt $\beta=-2$.
3. Vì $\beta=-2\le\alpha=1$, không cần xét nhánh còn lại của A: MIN ở A đã có đáp trả khiến A không tốt bằng B.

Nếu duyệt nhánh hoặc nước đáp trả theo thứ tự khác, số nhánh được cắt có thể ít hơn.

Độ phức tạp thời gian trong mô hình cây đều:

| Trường hợp | Số nút ở mức tiệm cận |
| --- | --- |
| Minimax độ sâu $d$ | $O(b^d)$ |
| Alpha–beta, thứ tự nước rất xấu | $O(b^d)$ |
| Alpha–beta, thứ tự gần tối ưu trong điều kiện lý tưởng | Có thể gần $O(b^{d/2})$ |

Đó là **giới hạn tiệm cận theo các giả định**, không phải bảo đảm tốc độ thực tế. Khả năng cắt tỉa phụ thuộc mạnh vào thứ tự duyệt các nước, cấu trúc cây và chi phí của hàm đánh giá.

### 3.1. Thứ tự duyệt giúp ích thế nào?

Alpha–beta thường hiệu quả hơn khi ở nút MAX xét các nước có triển vọng cao trước, ở nút MIN xét các đáp trả bất lợi cho MAX trước. Có thể gợi ý thứ tự nhờ:

- Nước tốt nhất của lần tìm sâu trước đó.
- Nước đã xuất hiện trên *principal variation* (PV), tức chuỗi nước theo lựa chọn ưu tiên hiện tại.
- Các quy tắc kinh nghiệm của trò chơi hoặc nước bắt buộc.
- Bảng chuyển vị (*transposition table*) chứa kết quả của trạng thái đã gặp.

Một giá trị lưu trong bảng chuyển vị có thể là **giá trị chính xác**, **giới hạn dưới** hoặc **giới hạn trên** do cắt tỉa. Khi tái sử dụng, phải kiểm tra trạng thái, độ sâu được lưu, kiểu giới hạn và tính hợp lệ theo chính sách tìm kiếm; không coi mọi con số trong bảng là giá trị chính xác.

## 4. Iterative deepening: tìm lần lượt từ nông đến sâu

**Iterative deepening** trong tìm kiếm đối kháng là lặp lại tìm kiếm gốc với giới hạn độ sâu tăng dần:

$$
d=1,\;2,\;3,\;\ldots
$$

Mỗi vòng thực hiện minimax hoặc alpha–beta với độ sâu mới. Khi một vòng **hoàn tất**, thuật toán cập nhật nước tốt nhất cùng độ sâu và giá trị của vòng đó. Nếu hết thời gian **ở giữa vòng kế tiếp**, thuật toán vẫn giữ được kết quả của **vòng hoàn tất gần nhất**.

~~~text
Danh sach nuoc hop le tai goc
             |
       Chon nuoc du phong
             |
       Tim d = 1, hoan tat
             |       -> luu best_move_1
       Tim d = 2, hoan tat
             |       -> luu best_move_2
       Tim d = 3, dang chay
             |
         Het thoi gian
             |
   Tra best_move_2 (vong 2 hoan tat)
~~~

Với cây ví dụ ở phần 2.1:

| Vòng iterative deepening | Kết quả nếu hoàn tất |
| --- | --- |
| Độ sâu 1 | Chọn A, điểm 7 theo heuristic. |
| Độ sâu 2 | Chọn B, điểm 1 sau khi tính đáp trả. |
| Độ sâu 3 đang chạy và hết giờ | Không có kết luận đáng tin cậy từ vòng dang dở; giữ **B** của độ sâu 2. |

Không được nhầm “sâu nhất từng duyệt một số nhánh” với “độ sâu của lần tìm **đã hoàn tất**”. Nếu thay quyết định bằng kết quả một phần mà không có quy tắc ràng buộc rõ, nước được chọn có thể thiên lệch chỉ vì vài nhánh đã được duyệt trước.

### 4.1. Vì sao lặp lại từ đầu vẫn đáng làm?

Iterative deepening có vẻ lãng phí vì những tầng nông được thăm nhiều lần. Nhưng trong cây phân nhánh, tầng sâu nhất chiếm phần lớn số nút; các vòng nông thường rẻ hơn rất nhiều so với vòng cuối.

Với cây đều có hệ số phân nhánh $b>1$, xét riêng chi phí số **lá ở các vòng** độ sâu $1$ đến $d$:

$$
\sum_{i=1}^{d}b^i
=\frac{b^{d+1}-b}{b-1}.
$$

So với $b^d$ lá của riêng vòng cuối, tỷ số tiến tới $\frac{b}{b-1}$ khi $d$ lớn. Ví dụ ở $b=4$, phần công lá của mọi vòng khoảng $\frac43$ lần riêng vòng cuối theo phép tính lý tưởng, chưa tính các nút trong hay chi phí khác.

Hơn nữa, **nước tốt từ vòng trước giúp sắp thứ tự duyệt ở vòng sau**, thường cải thiện cắt tỉa alpha–beta và có thể bù đáng kể chi phí tìm lặp. Nhờ vậy iterative deepening phổ biến trong các chương trình chơi cờ có giới hạn thời gian.

### 4.2. Iterative deepening là chiến lược *anytime* theo nghĩa thực dụng

Một thuật toán *anytime* có thể trả kết quả hữu ích khi bị dừng ở nhiều thời điểm. Ở đây:

- Có **nước dự phòng hợp lệ** trước khi tìm, để ngay cả khi chưa hoàn tất độ sâu 1 vẫn trả được một nước.
- Sau mỗi vòng hoàn tất, ta có một kết quả được xác định nhất quán theo độ sâu đó.
- Khi gần hết giờ, vòng sâu chưa chắc hoàn tất; cần kiểm tra thời gian trước và trong lúc tìm.

**Độ sâu tăng không đồng nghĩa chất lượng thực tế luôn tăng.** Do heuristic, giới hạn chân trời, lỗi mô hình đánh giá hoặc cách chọn tiêu chí, nước đi được đề xuất có thể thay đổi nhiều lần. Khi đánh giá chiến lược cần đo trên nhiều ván/vị trí chưa dùng để điều chỉnh hệ thống.

## 5. Phân bổ thời gian suy nghĩ

Trong trò chơi thời gian thực hoặc có đồng hồ, thuật toán cần quyết định **dùng bao nhiêu thời gian cho nước hiện tại**. Tìm sâu thêm có thể tìm được chiến thuật tốt hơn, nhưng dùng hết đồng hồ vào một nước khiến những nước sau không đủ thời gian hoặc dẫn tới thua do hết giờ.

Hai tình huống thường gặp:

- **Thời hạn riêng cho mỗi nước:** mỗi nước chỉ được suy nghĩ tối đa một khoảng thời gian quy định, ví dụ hai giây. Cần trả kết quả trước khi hết hạn, kể cả khi chưa tìm sâu như mong muốn.
- **Đồng hồ chung cho cả ván hoặc một giai đoạn:** thời gian còn lại phải phân bổ giữa nhiều nước sắp tới; luật có thể cho phép cộng thêm thời gian sau mỗi nước (*increment*) hoặc có mốc cấp thêm thời gian.

Thiết kế thực tế còn phải tính chi phí **tạo nước đi, kiểm tra tính hợp lệ, giao tiếp với hệ thống, tuần tự hóa và độ trễ truyền tin**; đây là phần thời gian không thể tiêu hết vào đệ quy tìm kiếm.

### 5.1. Ngân sách mềm, giới hạn cứng và dự phòng

Phân biệt ba khái niệm:

| Khoản thời gian | Ý nghĩa | Khi chạm mốc |
| --- | --- | --- |
| **Ngân sách mềm (soft budget)** | Khoảng thời gian nên dùng cho việc tìm; thường quyết định có khởi động một vòng sâu nữa hay không. | Dừng bắt đầu vòng sâu mới, có thể trả kết quả hoàn tất gần nhất. |
| **Giới hạn cứng (hard limit)** | Hạn cuối mà bộ tìm kiếm phải cố gắng tôn trọng để còn kịp trả nước đi. | Yêu cầu dừng quá trình tìm; bỏ vòng chưa hoàn tất và dùng kết quả an toàn. |
| **Thời gian dự phòng (reserve/margin)** | Phần để trả kết quả, dự phòng độ trễ, thời gian cho các nước sau. | Không sử dụng hết cho duyệt cây. |

Trong hệ điều hành thông thường, một điều kiện kiểm tra đồng hồ trong mã chỉ bảo đảm **dừng hợp tác ở những điểm kiểm tra**. Nếu một lần đánh giá trạng thái hoặc truy cập hệ thống bị chặn quá lâu, nó có thể vượt hạn. Hệ thống có yêu cầu thời gian cứng phải áp dụng cơ chế hủy, giới hạn thực thi và dự phòng phù hợp ở tầng vận hành; không nên tuyên bố một vòng lặp Python tự bảo đảm deadline tuyệt đối.

### 5.2. Công thức phân bổ đơn giản

Gọi:

- $T$: tổng thời gian còn lại trên đồng hồ cho giai đoạn hiện tại, tính bằng giây.
- $R$: lượng thời gian muốn dự trữ cho phản hồi, biến động và những nước sau.
- $N$: số nước dự kiến còn phải đi trong giai đoạn đó, với $N\ge1$.
- $u$: hệ số ưu tiên của nước hiện tại, có thể lớn hơn 1 khi vị trí nhiều quyết định khó hoặc nhỏ hơn 1 khi vị trí đơn giản.

Một ngân sách cơ sở:

$$
B=\frac{\max(0,T-R)}{N}.
$$

Đề xuất ngân sách mềm ban đầu:

$$
t_{\mathrm{soft}}
=\min(T-R,\;\max(0,uB))
\quad\text{với }T\ge R.
$$

Trong thực hành, có thể áp dụng thêm mức tối thiểu/tối đa theo luật đồng hồ và khả năng hệ thống. Giới hạn cứng nên **lớn hơn hoặc bằng ngân sách mềm nhưng không vượt phần thời gian còn thực sự có thể chi**, ví dụ $t_{\mathrm{hard}}=\min(T-R,\;1{,}4t_{\mathrm{soft}})$ khi phù hợp. Các hệ số 1,4 và $u$ là **tham số điều khiển giả định**, không phải hằng số tối ưu cho mọi ứng dụng.

**Ví dụ tính tay:** còn $T=90$ giây, muốn giữ $R=10$ giây, ước tính còn $N=16$ nước. Khi đó:

$$
B=\frac{90-10}{16}=5\text{ giây}.
$$

Nếu vị trí hiện tại quan trọng hơn trung bình và chọn $u=1{,}2$, ngân sách mềm là $6$ giây. Giới hạn cứng $8$ giây là một chính sách khả thi trong ví dụ (vẫn nhỏ hơn $80$ giây có thể sử dụng) nếu phần dự phòng đã đủ cho chi phí trả nước. Sau nước này, hệ thống **phải tính lại** $T$, $N$ và ngân sách cho nước kế tiếp, chứ không cam kết dùng cùng 8 giây cho mọi nước.

Ước tính $N$ có thể sai; lượng thời gian cộng thêm, giai đoạn ván chơi, độ phức tạp của vị trí và số nước hợp lệ có thể thay đổi. Vì vậy ngân sách cần được **điều chỉnh trong quá trình chơi**, không nên dùng một công thức cố định rồi bỏ qua đồng hồ thực tế.

### 5.3. Khi nào nên dành nhiều hoặc ít thời gian hơn?

Một cơ chế quản lý thời gian có thể xét:

- **Độ phức tạp vị trí:** nhiều nước hợp lệ, nhiều đáp trả nguy hiểm hoặc các nước ứng viên có giá trị sát nhau có thể cần nhiều tìm kiếm hơn.
- **Tính cấp bách chiến thuật:** vị trí có thể dẫn tới kết thúc ván, mất quân lớn hoặc tình huống buộc phải xử lý; cần quy tắc ưu tiên đã được kiểm nghiệm.
- **Độ ổn định của quyết định:** nếu nước tốt nhất đổi qua nhiều vòng sâu, có thể cần thêm thời gian; tuy nhiên đây chỉ là dấu hiệu heuristic.
- **Đồng hồ và thời gian cộng thêm:** khi sắp hết giờ, phải thu hẹp ngân sách ngay; trong một số luật, increment làm thay đổi tốc độ tiêu thời gian bền vững.
- **Khả năng chạy của máy:** số nút/giây ước lượng, độ trễ đánh giá, chi phí truy cập bảng chuyển vị và overhead.

Không thể suy ra rằng nước có nhiều lựa chọn luôn khó nhất. Chẳng hạn một vị trí có nhiều nước nhưng tất cả gần tương đương có thể dễ hơn một vị trí chỉ có hai nước mà chọn sai sẽ thua. Hệ thống phải dựa trên kết quả kiểm chứng thực nghiệm.

### 5.4. Có nên bắt đầu vòng sâu kế tiếp?

Giả sử vòng sâu $d$ vừa hoàn tất trong $t_d$ giây. Ta có thể ước lượng thô chi phí của vòng $d+1$ dựa trên **tỷ lệ tăng số nút/thời gian của các vòng gần đây**. Nếu ước lượng vượt xa ngân sách mềm còn lại, nên dừng thay vì khởi động một vòng gần như chắc chắn không hoàn tất.

Tuy vậy, dự báo thời gian không chính xác: alpha–beta cắt nhánh khác nhau theo thứ tự nước, trạng thái kết thúc, quiescence và bảng chuyển vị. Do đó bộ quản lý thời gian cần kết hợp **ước lượng trước vòng** với **kiểm tra đồng hồ trong lúc đệ quy**, đồng thời giữ nước đi dự phòng.

## 6. Mã Python: alpha–beta có giới hạn, iterative deepening và timeout

Để tập trung vào thuật toán, ví dụ dưới đây dùng cây trạng thái giả định. Điểm đánh giá luôn được hiểu **theo góc nhìn MAX**; MAX muốn điểm lớn, MIN muốn điểm nhỏ. Mỗi nút giữ một điểm heuristic **estimate**, danh sách con và điểm kết thúc **terminal_score** nếu đó là trạng thái cuối.

Ví dụ sử dụng đồng hồ **monotonic** để so thời gian trôi qua, tránh phụ thuộc các điều chỉnh của đồng hồ hệ thống. Kết quả của vòng chưa hoàn tất **không được ghi đè** kết quả ổn định của vòng trước.

~~~python
from dataclasses import dataclass
from math import inf
from time import monotonic


class SearchTimeout(Exception):
    """Ngung vong tim kiem khi vuot deadline."""


@dataclass(frozen=True)
class State:
    name: str
    max_to_move: bool
    estimate: float = 0.0
    terminal_score: float | None = None
    children: tuple["State", ...] = ()


def check_time(hard_deadline: float) -> None:
    if monotonic() >= hard_deadline:
        raise SearchTimeout


def alphabeta(
    state: State,
    depth_left: int,
    alpha: float,
    beta: float,
    hard_deadline: float,
) -> float:
    check_time(hard_deadline)

    # Diem terminal la chinh xac theo quy uoc cua tro choi.
    if state.terminal_score is not None:
        return state.terminal_score

    # Neu chua ket thuc nhung het do sau, dung heuristic.
    if depth_left == 0:
        return state.estimate

    if not state.children:
        raise ValueError("Non-terminal state has no legal moves")

    if state.max_to_move:
        value = -inf
        for child in state.children:
            value = max(
                value,
                alphabeta(child, depth_left - 1, alpha, beta, hard_deadline),
            )
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value

    value = inf
    for child in state.children:
        value = min(
            value,
            alphabeta(child, depth_left - 1, alpha, beta, hard_deadline),
        )
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def search_root(
    root: State,
    depth: int,
    hard_deadline: float,
    preferred_index: int,
) -> tuple[int, float]:
    # O vi du nay, MAX di tai goc.
    order = list(range(len(root.children)))
    order.remove(preferred_index)
    order.insert(0, preferred_index)

    best_index = order[0]
    best_value = -inf
    alpha, beta = -inf, inf
    for index in order:
        check_time(hard_deadline)
        score = alphabeta(
            root.children[index], depth - 1, alpha, beta, hard_deadline
        )
        if score > best_value:
            best_index, best_value = index, score
        alpha = max(alpha, best_value)
    check_time(hard_deadline)
    return best_index, best_value


def iterative_deepening(
    root: State,
    soft_seconds: float,
    hard_seconds: float,
    max_depth: int = 8,
    safety_margin: float = 0.005,
) -> tuple[str | None, int, float | None]:
    if root.terminal_score is not None:
        return None, 0, root.terminal_score
    if not root.max_to_move:
        raise ValueError("Example expects MAX to move at root")
    if not root.children:
        raise ValueError("No legal moves at non-terminal root")

    start = monotonic()
    hard_budget = max(0.0, hard_seconds - safety_margin)
    hard_deadline = start + hard_budget
    soft_deadline = start + max(0.0, min(soft_seconds, hard_budget))

    # Nuoc dau tien luon la phuong an du phong hop le.
    best_index, best_value, completed_depth = 0, None, 0
    for depth in range(1, max_depth + 1):
        # Sau vong 1, chi bat dau vong moi neu con soft budget.
        if depth > 1 and monotonic() >= soft_deadline:
            break
        try:
            candidate, score = search_root(
                root, depth, hard_deadline, best_index
            )
        except SearchTimeout:
            # Khong dung ket qua dang do cua vong nay.
            break
        best_index, best_value, completed_depth = candidate, score, depth

    return root.children[best_index].name, completed_depth, best_value


# Cay du lieu minh hoa da mo ta o phan 2.1.
a = State(
    "A", max_to_move=False, estimate=7,
    children=(
        State("A1", max_to_move=True, terminal_score=3),
        State("A2", max_to_move=True, terminal_score=-2),
    ),
)
b = State(
    "B", max_to_move=False, estimate=4,
    children=(
        State("B1", max_to_move=True, terminal_score=1),
        State("B2", max_to_move=True, terminal_score=4),
    ),
)
root = State("start", max_to_move=True, children=(a, b))

print(iterative_deepening(root, 0.5, 1.0, max_depth=1))
print(iterative_deepening(root, 0.5, 1.0, max_depth=2))
~~~

Với ngân sách đủ cho cây nhỏ trên, kết quả dự kiến:

~~~text
('A', 1, 7)
('B', 2, 1)
~~~

**Lưu ý:** thời gian 0,5 giây mềm và 1 giây cứng chỉ là tham số minh họa. Trên máy cực chậm hoặc khi bị gián đoạn, kết quả về độ sâu có thể khác; bảo đảm thực dụng của thuật toán là giữ kết quả vòng đã hoàn tất hoặc nước dự phòng.

### 6.1. Vì sao đoạn mã giữ được quyết định khi dừng giữa chừng?

Trong hàm **iterative_deepening**, biến **best_index** chỉ được cập nhật **sau khi search_root trả về thành công**. Nếu kiểm tra thời gian ném **SearchTimeout** ở giữa đệ quy, luồng đi thẳng tới nhánh xử lý timeout, bỏ toàn bộ kết quả dở dang của vòng ấy.

Tại gốc, **preferred_index** được duyệt trước bằng kết quả vòng trước, giúp alpha–beta dễ cắt tỉa hơn khi nước đó thực sự tốt. Việc đổi thứ tự không làm thay đổi giá trị minimax của cây đã xét đầy đủ.

Nếu ngay cả vòng độ sâu 1 cũng không xong, **best_index = 0** là hành động dự phòng từ danh sách nước hợp lệ; lúc này **completed_depth = 0** và **best_value = None**, nghĩa là chưa có điểm đã xác minh. Không được trình bày điểm chưa hoàn tất như giá trị tìm kiếm đáng tin cậy.

### 6.2. Giới hạn của mã minh họa

- Các nút và nước đã được xây sẵn, nên không có chi phí sinh nước hợp lệ, kiểm tra luật, xử lý hòa, hoặc đánh giá bằng mô hình thật.
- Một nút không kết thúc phải có ít nhất một con; luật về hết nước, hòa lặp lại, đồng hồ trò chơi phải được hiện thực trong đối tượng trạng thái của trò chơi thực.
- Hàm tìm dùng cùng thang điểm nhìn từ MAX. Nếu trò chơi có điểm thắng/thua tuyệt đối, thang heuristic phải được lựa chọn sao cho không lẫn với điểm kết thúc.
- Vòng tìm sâu hơn độ sâu cần thiết vẫn hợp lệ trong cây minh họa nhưng không đem thêm thông tin khi mọi nhánh đã kết thúc; chương trình thực tế có thể phát hiện và dừng sớm.
- Giới hạn cứng ở đây **chỉ được kiểm tra tại các nút**. Một phép đánh giá kéo dài hoặc một luồng bị treo có thể vượt ngân sách; hệ thống nghiêm ngặt cần cơ chế hủy/hạn chót ở tầng ngoài.
- Ví dụ chưa có bảng chuyển vị, quiescence, nước đi ưu tiên theo PV ở các nút bên trong hoặc dự báo thời gian vòng mới. Đó là các phần mở rộng cần đo lường riêng.

Không nên biến một đoạn mã đồ chơi thành bằng chứng rằng công cụ đã giải quyết tốt trò chơi phức tạp. Với trò chơi thực, cần kiểm tra tính hợp lệ của từng nước đi, đối chiếu thuật toán trên cây nhỏ biết đáp án và đo hiệu năng trên nhiều trạng thái đại diện.

## 7. Thiết kế bộ tìm kiếm cho một trò chơi thực tế

Một chương trình tìm kiếm đối kháng có giới hạn thời gian có thể tổ chức thành các thành phần:

| Thành phần | Đầu vào | Kết quả hoặc trách nhiệm |
| --- | --- | --- |
| **Game state và luật** | Vị trí hiện tại, người đi, lịch sử cần thiết theo luật. | Sinh nước hợp lệ, phát hiện kết thúc, sinh trạng thái con. |
| **Evaluator** | Trạng thái chưa kết thúc tại nút cắt. | Trả điểm heuristic nhất quán theo góc nhìn MAX (hoặc quy ước khác được xử lý đúng). |
| **Search engine** | Trạng thái, độ sâu, alpha–beta, deadline. | Tính giá trị và nước đi tốt nhất khi hoàn tất một vòng. |
| **Move ordering** | Những nước hợp lệ, kết quả vòng trước, thông tin chiến thuật. | Đưa nước có triển vọng lên trước để tăng khả năng cắt tỉa. |
| **Time manager** | Đồng hồ còn lại, reserve, số nước dự kiến, độ phức tạp. | Đưa soft/hard budget, ra quyết định có bắt đầu vòng mới. |
| **Decision output** | Nước đi hoàn tất gần nhất và nước dự phòng. | Trả về nước hợp lệ đúng hạn và metadata giải thích quyết định. |

Trong ứng dụng cần chạy nhiều ván hoặc cùng lúc nhiều người chơi, còn có yêu cầu cô lập bộ nhớ, thống kê CPU, xử lý lỗi và trạng thái hủy tác vụ.

### 7.1. Hàm đánh giá không được dùng thông tin tương lai

Nếu evaluator sử dụng đặc trưng học từ dữ liệu, cần xác định chính xác những thông tin mà một người chơi hoặc hệ thống thật **có thể biết tại trạng thái hiện tại**. Không được dùng nước đi trong tương lai hoặc kết quả cuối của ván đang dự đoán làm feature khi tìm kiếm.

Đối với trò chơi có thông tin hoàn hảo, các đặc trưng như số quân, cấu trúc bàn, khả năng kiểm soát vị trí có thể được tính trực tiếp từ trạng thái. Với trò chơi có thông tin ẩn, không thể giả sử biết lá bài hoặc kế hoạch bí mật của đối thủ; cần mô hình tìm kiếm và niềm tin về trạng thái khác.

Nếu học trọng số của evaluator từ dữ liệu lịch sử, hãy tách dữ liệu phát triển và dữ liệu đánh giá; so sánh bằng những ván/vị trí chưa dùng để chọn trọng số và các tham số tìm kiếm. Hàm heuristic tốt trên tập mẫu quen thuộc chưa chắc khái quát hóa sang đối thủ mới.

### 7.2. Dùng kết quả vòng trước mà không làm sai ranh giới hoàn tất

Một mô hình triển khai có thể lưu:

~~~text
completed_depth
best_move
score_at_completed_depth
principal_variation
nodes_searched
elapsed_time
stop_reason
~~~

Khi một vòng sâu hoàn tất, các trường này được cập nhật cùng nhau. Nếu vòng sau hết giờ, **best_move và score_at_completed_depth của vòng chưa hoàn tất không được thay thế kết quả công bố**.

PV và kết quả bảng chuyển vị có thể hướng dẫn thứ tự duyệt trong vòng mới. Nhưng nếu một lần tìm bị dừng, metadata nên ghi **timeout** và độ sâu hoàn tất thực tế; không ghi rằng toàn bộ độ sâu dự kiến đã hoàn thành chỉ vì một số nhánh đã được duyệt đến mức đó.

### 7.3. Khi nào nên chọn chiến lược đơn giản hơn?

| Điều kiện | Chiến lược phù hợp để bắt đầu | Cần cân nhắc |
| --- | --- | --- |
| Cây rất nhỏ, biết chắc duyệt tới cuối được | Minimax đầy đủ hoặc alpha–beta đến trạng thái cuối. | Không cần heuristic tại nút cắt nếu mọi nhánh đi tới điểm cuối. |
| Thời gian cố định, cần phản hồi nhanh | Alpha–beta có giới hạn độ sâu; dùng một mức độ sâu an toàn. | Có thể hết giờ nếu mức độ sâu được ước lượng quá lạc quan. |
| Thời gian biến động, có thể bị cắt ngang | Iterative deepening với nước dự phòng, soft/hard deadline. | Có chi phí tìm lặp và cần kiểm soát timeout đúng. |
| Thứ tự nước tốt, cây phân nhánh lớn | Iterative deepening + alpha–beta + move ordering. | Cần kiểm tra các mẹo sắp xếp có thật sự hữu ích. |
| Thường gặp bẫy ngay sau nút cắt | Xem xét quiescence hoặc extension có điều kiện. | Có thể làm thời gian tìm tăng đột biến. |
| Nhiều trạng thái lặp lại qua các nước | Bảng chuyển vị với khóa và độ sâu hợp lệ. | Cần xử lý va chạm khóa, giới hạn bộ nhớ và kiểu bound. |

Sử dụng bảng chuyển vị không đồng nghĩa được bỏ qua lịch sử nếu luật hòa, quyền nhập thành hoặc trạng thái phụ thuộc lịch sử. Khóa trạng thái phải chứa đủ thông tin có ảnh hưởng đến các nước hợp lệ và giá trị kết thúc.

## 8. Đánh giá chất lượng và quản lý thời gian bằng thực nghiệm

Một bộ tìm kiếm không thể được đánh giá chỉ bằng “độ sâu tối đa đã chạm tới”. Cần đo cả **độ sâu hoàn tất**, **thời gian quyết định**, **chất lượng nước đi** và **độ ổn định trên vị trí mới**.

### 8.1. Chỉ số đánh giá

| Chỉ số | Ý nghĩa | Cách tránh diễn giải sai |
| --- | --- | --- |
| **Completed depth** | Vòng sâu nhất đã tìm xong. | Phân biệt với độ sâu cao nhất chỉ chạm tới trên một nhánh. |
| **Số nút được mở rộng** | Lượng công việc tìm kiếm. | Nên ghi cả số lần đánh giá và có hay không quiescence. |
| **Tốc độ nút/giây** | Hiệu năng máy và hàm đánh giá. | Phụ thuộc cấu hình phần cứng, luật trò chơi và loại vị trí. |
| **Tỷ lệ cắt tỉa alpha–beta** | Mức giảm việc duyệt nhánh trong điều kiện cụ thể. | Không trực tiếp tương đương chất lượng nước đi. |
| **Thời gian mỗi nước** | Có giữ được ngân sách và phần dự phòng? | Báo cáo phân vị cao, timeout và tổng thời gian cả ván. |
| **Nước hợp lệ khi timeout** | Khả năng phản hồi khi thời gian rất ngắn. | Không được trả nước từ vòng chưa được xác minh hợp lệ. |
| **Chất lượng quyết định** | Kết quả đối đầu, điểm cuối hoặc đánh giá độc lập. | Tránh chỉ dùng chính evaluator đang tối ưu để tự chấm. |
| **Tính ổn định theo vị trí** | Hiệu quả trên thế trận dễ, khó, chiến thuật và cuối ván. | Không chỉ báo cáo trung bình, cần nhìn các trường hợp thất bại. |

Nếu có tập vị trí biết nước tối ưu nhờ lời giải đầy đủ, có thể đo tỷ lệ tìm đúng nước hoặc mức chênh điểm. Với trò chơi quá lớn, có thể tổ chức giải đối đầu giữa các phiên bản dưới cùng điều kiện, đổi bên hoặc vị trí xuất phát để giảm thiên lệch.

### 8.2. Thiết kế so sánh công bằng

Giả sử thử ba cấu hình:

| Cấu hình | Thuật toán | Quản lý độ sâu/thời gian |
| --- | --- | --- |
| **C1** | Minimax độ sâu cố định | Duyệt đủ $d=3$ hoặc dừng khi lỗi deadline. |
| **C2** | Alpha–beta độ sâu cố định | Duyệt $d=3$, cùng evaluator. |
| **C3** | Alpha–beta + iterative deepening | Tăng từ $d=1$, cùng evaluator và hard budget. |

Để hiểu tác động riêng của thuật toán, phải giữ nhất quán **luật chơi, evaluator, máy chạy, vị trí đầu vào và tiêu chí chấm**. C1 và C2 cùng độ sâu thường nên có cùng giá trị minimax khi hoàn tất; nếu khác nhau, kiểm tra lỗi triển khai hoặc quy tắc xử lý hòa/terminal trước khi tuyên bố cải thiện.

Khi so **C2 và C3 dưới cùng ngân sách thời gian**, C3 có thể hoàn tất sâu hơn do thứ tự nước tốt, hoặc sâu tương đương nhưng tốn overhead. Không được mặc định một cấu hình luôn thắng; cần đo số nút, thời gian thực và kết quả đối đầu.

Đối với các tham số như độ sâu tối đa, hệ số ưu tiên thời gian $u$, ngưỡng bắt đầu vòng mới, kích thước bảng chuyển vị và lựa chọn quiescence, nên dùng **tập vị trí phát triển** để tinh chỉnh và **tập vị trí/đối thủ kiểm tra riêng** để đánh giá cuối. Tư duy này tương tự việc tách train/validation/test khi học máy.

### 8.3. Kiểm tra các trường hợp biên

Đặc biệt nên kiểm tra:

1. **Trạng thái kết thúc ngay ở gốc:** không sinh nước; trả kết quả cuối theo luật.
2. **Nút cắt độ sâu 0:** dùng evaluator nếu chưa kết thúc, không tự suy ra kết quả thắng/thua.
3. **Điểm cuối ở trước giới hạn:** dùng utility cuối thay vì ước lượng heuristic.
4. **Độ sâu 1 và 2 trên cây biết đáp án:** ví dụ A ở $d=1$, B ở $d=2$ trong phần 2.1.
5. **Alpha–beta so với minimax đầy đủ cùng độ sâu:** giá trị phải khớp nếu cả hai hoàn tất.
6. **Hết giờ trước vòng đầu:** chọn nước dự phòng hợp lệ và ghi completed depth bằng 0.
7. **Hết giờ giữa vòng sâu:** giữ quyết định của vòng hoàn tất trước.
8. **Đồng hồ giảm sát 0:** có phần dự phòng và không vượt luật thời gian vì chủ động tìm sâu.
9. **Trạng thái lặp hoặc chu kỳ:** game state và luật hòa cần xử lý đầy đủ; tránh đệ quy không có điểm dừng.

## 9. Bài tập thực hành

### Bài 1 — Đọc cây minimax

MAX có hai nước X và Y. Điểm heuristic ngay sau X là 9, sau Y là 5. Sau lượt đáp trả của MIN, các lá của X có điểm $[6,-4]$, của Y có điểm $[2,3]$.

a. Ở độ sâu một ply, MAX chọn nước nào?

b. Ở độ sâu hai ply, MAX chọn nước nào và điểm minimax tương ứng là bao nhiêu?

c. Vì sao kết quả thay đổi? Đây có phải bằng chứng rằng độ sâu 2 luôn đủ để chọn nước tối ưu toàn ván không?

### Bài 2 — Ước lượng cây tìm kiếm

Giả sử hệ số phân nhánh xấp xỉ $b=10$, mọi nhánh có độ dài bằng nhau, chưa cắt tỉa. Tính số lá ở độ sâu 3, 4 và 5; khi tăng từ độ sâu 4 lên 5 thì số lá tăng bao nhiêu lần? Nêu một lý do vì sao số nút thực tế không nhất thiết bằng ước lượng.

### Bài 3 — Iterative deepening khi có timeout

Một hệ thống đã hoàn tất vòng độ sâu 1, 2, 3 với nước tốt nhất tương ứng A, B, B. Đang xét vòng độ sâu 4, nó thấy nhánh đầu tiên dẫn đến C với điểm tốt nhưng sau đó hết giờ trước khi duyệt hết những nước còn lại.

Hệ thống nên trả nước nào? Nếu chưa hoàn tất được cả vòng độ sâu 1, hệ thống cần chuẩn bị gì?

### Bài 4 — Phân bổ thời gian

Giả sử còn $T=65$ giây, muốn giữ $R=5$ giây, dự kiến còn $N=12$ nước, hệ số ưu tiên hiện tại $u=1{,}5$.

a. Tính ngân sách cơ sở $B$ và ngân sách mềm ban đầu theo công thức phần 5.2.

b. Chọn một giới hạn cứng hợp lý và giải thích vì sao cần phần thời gian dự phòng.

c. Nếu đột ngột chỉ còn 3 giây trên đồng hồ, có nên giữ nguyên ngân sách mềm vừa tính không?

### Bài 5 — Thẩm định chiến lược

Hai bộ tìm kiếm dùng cùng evaluator. Bộ A chạy alpha–beta độ sâu cố định 4 ply; bộ B dùng iterative deepening với giới hạn cứng 1 giây. Người thử thấy B thường hoàn thành 5 ply ở một số vị trí.

Để kết luận B thực sự tốt hơn, cần đo và kiểm soát những yếu tố nào? Hãy kể ít nhất bốn yếu tố và giải thích vì sao độ sâu không đủ để kết luận.

### Gợi ý tự đối chiếu

1. Độ sâu 1 chọn **X** vì $9>5$. Độ sâu 2 có $V(X)=\min(6,-4)=-4$ và $V(Y)=\min(2,3)=2$, nên chọn **Y** với giá trị $2$. MIN được xét quyền đáp trả ở độ sâu 2. Không có bảo đảm rằng độ sâu 2 chứa tất cả sự kiện quan trọng của toàn ván.
2. Số lá xấp xỉ $10^3=1.000$, $10^4=10.000$ và $10^5=100.000$; tăng **10 lần**. Trạng thái kết thúc sớm, nước hợp lệ thay đổi và alpha–beta có thể làm số nút thực khác nhiều.
3. Trả **B**, là nước tốt nhất của **vòng hoàn tất độ sâu 3**. Không lấy C chỉ vì nhánh đầu vòng độ sâu 4 có điểm tốt. Nếu chưa xong độ sâu 1, dùng nước dự phòng đã kiểm tra hợp lệ; báo độ sâu hoàn tất là 0.
4. $B=(65-5)/12=5$ giây; soft budget ban đầu $1{,}5\times5=7{,}5$ giây. Một hard budget ví dụ khoảng 10 giây có thể hợp lý nếu reserve và overhead đã được kiểm chứng, nhưng không có đáp án cứng duy nhất. Khi chỉ còn 3 giây, **phải tính lại** ngân sách, bảo đảm thời gian trả nước và tôn trọng luật.
5. Cần giữ giống nhau **vị trí, luật, evaluator, máy chạy, thời hạn, cách tính kết quả**; đo completed depth, số nút, timeout, tỷ lệ nước hợp lệ, thời gian thực, khả năng chọn nước tốt và kết quả trên các ván/vị trí độc lập. Số ply lớn hơn không bảo đảm kết quả tốt hơn nếu heuristic hoặc các nhánh quan trọng bị bỏ sót.

## 10. Các điểm cần ghi nhớ

**Giới hạn độ sâu** giúp khống chế sự bùng nổ của cây tìm kiếm, đổi lại phải dùng **hàm đánh giá ước lượng** tại nút cắt và chấp nhận nguy cơ hiệu ứng chân trời. **Alpha–beta** giữ kết quả minimax ở cùng độ sâu khi tìm hoàn tất, đồng thời có thể giảm số nút nhờ thứ tự duyệt tốt. **Iterative deepening** lặp từ nông đến sâu, tạo kết quả có thể dùng ở mỗi vòng và hỗ trợ sắp thứ tự nước ở vòng kế tiếp.

**Phân bổ thời gian suy nghĩ** gắn cả ba kỹ thuật vào điều kiện vận hành: giữ nước dự phòng hợp lệ, dành thời gian cho nước sau và overhead, theo dõi soft/hard deadline, không đánh đồng vòng dang dở với vòng đã hoàn tất. Cuối cùng, chỉ có **đánh giá trên nhiều vị trí và ván chơi độc lập**, cùng việc phân tích sai số và giới hạn tài nguyên, mới cho biết hệ thống suy luận có thực sự hữu ích trong bài toán cụ thể.
