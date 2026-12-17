# Giới hạn của mô hình khi thông tin không đầy đủ

Trong **tìm kiếm đối kháng (adversarial search)**, hệ thống cần chọn hành động khi các tác nhân khác cũng ra quyết định và có thể theo đuổi mục tiêu xung đột. Ví dụ điển hình là cờ vua, cờ ca-rô, poker hay trò chơi đoán vị trí đối thủ. Những kỹ thuật như **minimax** và **alpha-beta pruning** rất hữu ích khi mô hình trò chơi có trạng thái, lượt đi và lợi ích được xác định rõ.

Tuy nhiên, trong nhiều trò chơi và bài toán thực tế, người chơi **không biết toàn bộ trạng thái**: bài riêng của đối thủ, vị trí ẩn, chiến lược bí mật hoặc kết quả một biến cố chưa xảy ra. Nếu bỏ qua giới hạn này, thuật toán có thể tìm ra một “chiến lược tối ưu” mà người chơi **không thể thực hiện**, vì chiến lược vô tình sử dụng thông tin họ chưa được quan sát.

Trong chương **Tìm kiếm đối kháng**, bài học này giúp nhận diện các giới hạn của mô hình, biểu diễn thông tin hợp lệ và chọn cách xử lý khi bất định xuất hiện. Đây là một khâu quan trọng trong module AI và học máy (Machine Learning — ML): **chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy**, đồng thời đánh giá đúng sai số và khả năng khái quát hóa của giải pháp.

Sau bài học, người học có thể:

1. Phân biệt bất định do **trạng thái ẩn**, **ngẫu nhiên**, **hành động đồng thời** và **mô hình đối thủ chưa biết**.
2. Giải thích vì sao minimax/alpha-beta ở dạng cơ bản có giới hạn trong trò chơi có thông tin ẩn.
3. Biểu diễn **information set** và **belief state**, đồng thời tránh dùng thông tin mà tác nhân không được phép biết.
4. Ra quyết định theo lợi ích kỳ vọng hoặc tình huống xấu nhất trên ví dụ có dữ kiện đầy đủ.
5. Cập nhật niềm tin sau quan sát theo Bayes khi giả định xác suất phù hợp.
6. Nhận diện lỗi **strategy fusion**, rò rỉ thông tin, mô hình đối thủ sai và đánh giá không công bằng.

## 1. Minimax thông thường cần những giả định nào?

Xét trò chơi hai người, tổng bằng không (*zero-sum*), lần lượt hành động, luật chuyển trạng thái xác định và trạng thái được quan sát đầy đủ. Minimax có thể định nghĩa giá trị tại trạng thái như sau:

\[
V(s)=
\begin{cases}
U(s), & \text{nếu } s \text{ là trạng thái kết thúc},\\
\max_{a\in A(s)} V(T(s,a)), & \text{nếu tới lượt MAX},\\
\min_{a\in A(s)} V(T(s,a)), & \text{nếu tới lượt MIN}.
\end{cases}
\]

| Thành phần | Ý nghĩa |
| --- | --- |
| \(s\) | Trạng thái trò chơi tại nút đang xét |
| \(A(s)\) | Các hành động hợp lệ từ trạng thái đó |
| \(T(s,a)\) | Trạng thái tiếp theo khi chọn hành động \(a\) |
| \(U(s)\) | Lợi ích cuối cùng đối với MAX ở trạng thái kết thúc |
| \(V(s)\) | Giá trị khi hai người chơi tối ưu theo mô hình |

**Alpha-beta pruning** loại các nhánh không thể thay đổi lựa chọn minimax nhờ cận trên và cận dưới đã biết. Nó có thể giúp tìm kiếm nhanh hơn, nhưng **không tự bổ sung thông tin còn thiếu** và không sửa một mô hình đã cho người chơi quyền truy cập trạng thái bí mật.

Trong cờ vua thông thường, người chơi thấy mọi quân cờ và các nước đi hợp lệ. Trong poker, người chơi **không thấy bài riêng của đối thủ**. Nếu ta đưa lá bài bí mật vào đầu vào của hàm chọn hành động của người chơi, thuật toán đã có lợi thế không được phép trong trò chơi thực.

> Giới hạn cốt lõi: Một chiến lược chỉ có ý nghĩa nếu mọi hành động của nó có thể được chọn **từ những quan sát mà tác nhân thực sự nhận được tại thời điểm ra quyết định**.

## 2. Cần phân biệt những loại bất định khác nhau

“Không đầy đủ thông tin” đôi khi được dùng như tên chung cho nhiều vấn đề, nhưng mỗi vấn đề đòi hỏi mô hình khác nhau.

| Nguồn bất định | Ví dụ | Điều cần mô hình hóa |
| --- | --- | --- |
| **Trạng thái ẩn** | Không biết bài đối thủ hoặc vị trí tàu | Những trạng thái/lịch sử mà người chơi không phân biệt được |
| **Quan sát nhiễu** | Cảm biến cho tín hiệu vị trí không chính xác | Mô hình quan sát và cập nhật niềm tin |
| **Ngẫu nhiên khách quan** | Tung xúc xắc hoặc rút bài theo luật | Nút chance với phân phối xác suất đã biết hoặc được ước lượng |
| **Hành động đồng thời** | Hai bên chọn mà chưa thấy lựa chọn của nhau | Chiến lược hỗn hợp và bài toán trò chơi đồng thời |
| **Đối thủ chưa biết** | Không biết đối thủ thường đánh lừa hay chơi thận trọng | Giả thuyết về chiến lược, mục tiêu và hành vi đối thủ |
| **Mô hình thế giới chưa biết** | Quy tắc chuyển trạng thái hoặc payoff còn thiếu | Học hoặc suy luận mô hình trước/khi tìm kiếm |

### 2.1. Perfect information khác complete information

- **Perfect information (thông tin hoàn hảo):** người chơi ra quyết định không bị che giấu lịch sử các bước đi có liên quan; cờ vua thường là ví dụ. Đây là tính chất về **khả năng quan sát trong quá trình chơi**.
- **Imperfect information (thông tin không hoàn hảo):** một người chơi không phân biệt được một số lịch sử dẫn tới quyết định hiện tại; poker có bài riêng là ví dụ.
- **Complete information (thông tin đầy đủ trong lý thuyết trò chơi):** cấu trúc trò chơi và thông tin liên quan đến kiểu người chơi, hành động và hàm lợi ích được biết chung. Điều này **không đồng nghĩa** mọi lá bài hay nước đi đều công khai.
- **Stochastic (ngẫu nhiên):** một phần diễn biến do cơ chế xác suất quyết định; điều này có thể tồn tại đồng thời với thông tin hoàn hảo hoặc không hoàn hảo.

Một trò chơi có **luật chia bài công khai** nhưng giữ **bài người chơi bí mật** vẫn có thông tin không hoàn hảo. Ngược lại, một trò chơi có xúc xắc mà kết quả được công bố trước khi người chơi quyết định vẫn có thể có thông tin hoàn hảo tại các nút quyết định.

**Không nên mô hình hóa hành động của đối thủ như một sự kiện ngẫu nhiên đều** chỉ vì ta không biết họ sẽ chọn gì. Đối thủ có thể chọn có chủ đích để làm giảm lợi ích của ta.

## 3. Information set: hai trạng thái thật có thể tương ứng một quyết định

Xét trò chơi một lượt:

1. Một cơ chế chia bí mật cho đối thủ loại bài **Mạnh** hoặc **Yếu**.
2. Người chơi của ta không thấy loại bài.
3. Người chơi chỉ được chọn **Tấn công** hoặc **Phòng thủ**.

Máy mô phỏng biết rõ hai trạng thái thật \((\text{Mạnh},\text{tới lượt ta})\) và \((\text{Yếu},\text{tới lượt ta})\). Nhưng người chơi không thấy bài, nên khi mọi quan sát khác giống nhau, họ **không phân biệt được** hai lịch sử đó.

Một **tập thông tin (information set)** \(I\) nhóm những lịch sử trò chơi mà người chơi không thể phân biệt ở thời điểm chọn hành động:

\[
I=\{h_{\mathrm{Mạnh}},h_{\mathrm{Yếu}}\}.
\]

Ở đây \(h\) là **lịch sử quan sát và diễn biến** dẫn đến quyết định. Việc dùng lịch sử quan trọng vì người chơi có thể nhớ các tín hiệu đã quan sát, ngay cả khi trạng thái vật lý hiện tại trông giống nhau.

```mermaid
flowchart TD
    N["Tự nhiên chia bài bí mật"] --> H["Bài Mạnh"]
    N --> L["Bài Yếu"]
    H --> DH["Tới lượt ta"]
    L --> DL["Tới lượt ta"]
    DH -. "Cùng information set I" .- DL
    DH --> AH["Tấn công hoặc Phòng thủ"]
    DL --> AL["Tấn công hoặc Phòng thủ"]
```

**Ràng buộc chính:** chiến lược của người chơi phải chọn **cùng một hành động hoặc cùng phân phối xác suất chọn hành động** tại mọi lịch sử thuộc cùng information set. Nếu không thể nhìn thấy loại bài, người chơi không được lập chính sách “thấy bài Mạnh thì Phòng thủ; thấy bài Yếu thì Tấn công”.

Minimax chạy riêng trên hai trạng thái thật có thể đề xuất các hành động khác nhau, nhưng chiến lược ghép từ hai đáp án ấy có thể **không khả thi** trong trò chơi thực.

### Rò rỉ thông tin trong mã nguồn

Đoạn mã sau chỉ hợp lệ nếu luật thực sự cho thấy bài đối thủ:

```python
if opponent_card == "Mạnh":
    action = "Phòng thủ"
else:
    action = "Tấn công"
```

Nếu biến `opponent_card` là bí mật, việc truyền nó vào hàm quyết định là **information leakage**. Môi trường mô phỏng có thể giữ biến này để tính kết quả sau hành động, nhưng giao diện quan sát của tác nhân **không được chứa nó** trước khi hành động.

## 4. Belief state: biểu diễn điều người chơi chưa biết

Khi không biết trạng thái thật, ta có thể giữ một **niềm tin (belief)** — phân phối xác suất cho các khả năng. Với hai loại bài:

\[
b(\mathrm{Mạnh})=p,\qquad b(\mathrm{Yếu})=1-p,\qquad 0\leq p\leq1.
\]

Belief không phải đáp án chắc chắn; nó phụ thuộc prior, quan sát và mô hình giả định. Hai tác nhân có cùng information set nhưng prior hoặc mô hình đối thủ khác nhau có thể đưa ra quyết định khác nhau.

| Khái niệm | Câu hỏi được trả lời |
| --- | --- |
| **Trạng thái thật** | Điều gì thực sự xảy ra, kể cả bí mật? |
| **Quan sát** | Người chơi được phép thấy điều gì? |
| **Information set** | Những lịch sử nào hiện không thể phân biệt? |
| **Belief state** | Người chơi gán bao nhiêu xác suất cho từng khả năng? |
| **Chính sách** | Với thông tin hiện có, nên chọn hành động nào hoặc phân phối nào? |

Nếu tồn tại quan sát mới \(o\) và biết \(P(o\mid s)\), có thể cập nhật belief bằng Bayes:

\[
b(s\mid o)=\frac{P(o\mid s)b(s)}
{\sum_{s'}P(o\mid s')b(s')},
\]

miễn là mẫu số lớn hơn 0. Trong bài toán nhiều bước, trạng thái còn có thể biến đổi giữa các lần quan sát:

\[
\bar b(s')=\sum_s T(s'\mid s,a)b(s),\qquad
b'(s')\propto O(o\mid s',a)\bar b(s').
\]

Đây là cách mô tả **dự đoán rồi cập nhật quan sát** cho hệ động lực xác suất được mô hình hóa. Trong trò chơi đối kháng, chuyển trạng thái còn phụ thuộc hành động do đối thủ **chọn có chủ đích**, nên không tự coi mọi bước chuyển là ngẫu nhiên với phân phối cố định.

## 5. Ví dụ tính toán: kỳ vọng và tình huống xấu nhất

Dùng trò chơi một lượt ở mục 3. Bảng sau là **giả định minh họa**, lợi ích càng cao càng tốt:

| Hành động | Đối thủ bài Mạnh | Đối thủ bài Yếu |
| --- | ---: | ---: |
| **Tấn công** | -8 | +4 |
| **Phòng thủ** | -1 | +1 |

Giả sử prior đã có cơ sở \(P(\mathrm{Mạnh})=0{,}25\) và \(P(\mathrm{Yếu})=0{,}75\).

**Lợi ích kỳ vọng của Tấn công:**

\[
E_T=-8(0{,}25)+4(0{,}75)=-2+3=1.
\]

**Lợi ích kỳ vọng của Phòng thủ:**

\[
E_P=-1(0{,}25)+1(0{,}75)=-0{,}25+0{,}75=0{,}5.
\]

Nếu mục tiêu là **tối đa hóa lợi ích kỳ vọng** theo prior này, chọn **Tấn công**, đạt kỳ vọng 1 so với 0,5.

### 5.1. Ngưỡng đổi hành động khi prior thay đổi

Đặt \(p=P(\mathrm{Mạnh})\). Khi đó:

\[
E_T(p)=4-12p,\qquad E_P(p)=1-2p.
\]

Tấn công tốt hơn khi:

\[
4-12p>1-2p\iff p<0{,}3.
\]

| Xác suất bài Mạnh | Kỳ vọng Tấn công | Kỳ vọng Phòng thủ | Lựa chọn kỳ vọng |
| --- | ---: | ---: | --- |
| 0,10 | 2,8 | 0,8 | Tấn công |
| 0,25 | 1,0 | 0,5 | Tấn công |
| 0,30 | 0,4 | 0,4 | Hòa |
| 0,50 | -2,0 | 0,0 | Phòng thủ |

Quyết định **nhạy với belief**. Không có một hành động luôn tối ưu với mọi prior.

### 5.2. Quyết định theo tình huống xấu nhất (maximin)

Nếu không có prior đáng tin cậy và muốn tối đa hóa **kết quả xấu nhất** trong bảng này:

\[
\min U(\mathrm{Tấn\ công},s)=-8,\qquad
\min U(\mathrm{Phòng\ thủ},s)=-1.
\]

Maximin chọn **Phòng thủ** vì \(-1>-8\). Đây là một mục tiêu quyết định khác với **tối đa kỳ vọng**. Nó có thể thận trọng hơn và không phải lời giải mặc định cho mọi trò chơi thiếu thông tin.

### 5.3. Oracle nhìn được bài tạo ra một cận tham khảo

Nếu một **oracle** được phép nhìn loại bài trước khi quyết định, oracle sẽ Phòng thủ khi đối thủ Mạnh (lợi ích -1) và Tấn công khi đối thủ Yếu (lợi ích +4):

\[
E_{\mathrm{oracle}}=0{,}25(-1)+0{,}75(4)=2{,}75.
\]

Người chơi **không thấy bài** chỉ có kỳ vọng tối ưu 1 theo prior đã cho. Chênh lệch \(2{,}75-1=1{,}75\) minh họa **giá trị tiềm năng của thông tin hoàn hảo** trong ví dụ nếu việc biết bài là miễn phí và không thay đổi trò chơi.

**Không được đánh giá một tác nhân thực tế bằng cách cho nó quyền thấy bài rồi báo kết quả 2,75 như thành tích có thể triển khai.** Đó là trường hợp có quyền truy cập thông tin khác.

## 6. Có quan sát mới: cập nhật niềm tin trước khi quyết định

Giả sử người chơi nhận được tín hiệu công khai **“đối thủ đặt cược mạnh”**. Để minh họa Bayes, giả định mô hình tín hiệu là:

- \(P(o\mid\mathrm{Mạnh})=0{,}8\).
- \(P(o\mid\mathrm{Yếu})=0{,}2\).
- Prior \(P(\mathrm{Mạnh})=0{,}25\).

Xác suất nhận tín hiệu:

\[
P(o)=0{,}8(0{,}25)+0{,}2(0{,}75)=0{,}35.
\]

Posterior:

\[
P(\mathrm{Mạnh}\mid o)=
\frac{0{,}8(0{,}25)}{0{,}35}
=\frac47\approx0{,}5714.
\]

Thế vào hai hàm kỳ vọng:

\[
E_T=4-12\left(\frac47\right)=-\frac{20}{7}\approx-2{,}857,
\qquad
E_P=1-2\left(\frac47\right)=-\frac17\approx-0{,}143.
\]

Vì vậy, **sau khi nhận tín hiệu**, lựa chọn tối ưu theo kỳ vọng của mô hình là **Phòng thủ**.

Nếu **không** xuất hiện tín hiệu này, ta có:

\[
P(\mathrm{Mạnh}\mid\neg o)=
\frac{0{,}2(0{,}25)}
{0{,}2(0{,}25)+0{,}8(0{,}75)}
=\frac1{13}\approx0{,}0769,
\]

nên lựa chọn theo kỳ vọng là **Tấn công**.

Hai lịch sử “có tín hiệu” và “không có tín hiệu” thuộc **hai tập thông tin khác nhau** vì người chơi thật sự quan sát được tín hiệu. Người chơi được đổi hành động theo tín hiệu nhưng **vẫn không thể biết chắc** bài Mạnh hay Yếu.

> Nếu tín hiệu do đối thủ **chủ động tạo để đánh lừa**, hai xác suất \(0,8\) và \(0,2\) có thể thay đổi theo chiến lược đối thủ. Công thức Bayes chỉ đáng tin khi mô hình likelihood và prior mô tả đúng tình huống đang quyết định.

## 7. Vì sao minimax/alpha-beta thông thường không giải quyết trọn vấn đề?

### 7.1. “Strategy fusion”: ghép những quyết định không thể thực hiện

Một cách làm tưởng như hợp lý là:

1. Liệt kê các trạng thái bí mật có thể xảy ra.
2. Chạy minimax riêng cho từng trạng thái như thể người chơi biết chính xác trạng thái ấy.
3. Ghép các hành động tốt nhất theo từng trạng thái thành một chiến lược.

Nếu các trạng thái thuộc **cùng information set** mà đề xuất các hành động khác nhau, chiến lược ghép lại **không thể thực thi**. Đây là lỗi **strategy fusion**: chính sách muốn ra quyết định bằng thông tin người chơi không có.

Trong ví dụ trên, chính sách “Phòng thủ khi Mạnh, Tấn công khi Yếu” chỉ hợp lệ cho oracle, không hợp lệ cho người chơi đang thiếu thông tin.

### 7.2. Chance node không thay thế việc mô hình hóa thông tin

Với biến cố ngẫu nhiên có các kết quả \(i\) và xác suất \(p_i\), **expectiminimax** có thể bổ sung nút chance:

\[
V_{\mathrm{chance}}(s)=\sum_i p_i V(s_i),\qquad\sum_i p_i=1.
\]

Điều này phù hợp khi có xúc xắc hoặc cơ chế chia bài theo xác suất. Tuy nhiên, nếu người chơi **chọn trước khi thấy** kết quả của biến cố, các quyết định ở nhánh không phân biệt được vẫn phải chia sẻ chiến lược phù hợp. Thêm một nút chance không tự ngăn minimax chọn hành động dựa trên bí mật tương lai.

### 7.3. Đối thủ không phải một biến cố ngẫu nhiên cố định

Đối thủ có thể chủ động **đánh lừa**, thay đổi cách ra nước và khai thác quy tắc của tác nhân. Phân phối hành động ước lượng từ lịch sử có thể lỗi thời khi đối thủ học cách phản ứng với tác nhân.

Với trò chơi hai người tổng bằng không, có thể cần phân tích **chiến lược hỗn hợp**, **cân bằng** hoặc phương pháp tính chiến lược tại từng information set. Trong trò chơi nhiều người hoặc không tổng bằng không, mục tiêu và khái niệm giải pháp có thể khác.

### 7.4. Alpha-beta chỉ tăng tốc trên mô hình đã chọn

Alpha-beta sử dụng các cận giá trị của cây minimax để cắt nhánh. Khi các nút khác nhau thuộc cùng information set phải dùng **một chính sách chung**, việc tối ưu từng nút độc lập rồi cắt nhánh bằng các cận minimax thông thường có thể không còn hợp lệ.

Vì vậy, trước khi hỏi “cắt nhánh được bao nhiêu”, cần hỏi “**cây quyết định này có mô tả đúng thông tin và quyền hành động của người chơi không?**”.

### 7.5. Hàm đánh giá ở độ sâu giới hạn cũng có thể sai

Trong trò chơi lớn, tìm kiếm thường dừng sớm và dùng **hàm đánh giá** cho nút lá. Nếu hàm đánh giá giả định biết lá bài hoặc hành động tương lai chưa quan sát, điểm số có thể lệch dù phần mở rộng cây đúng. Khi có nhiều trạng thái ẩn, giá trị của một hành động có thể cần đánh giá **trên phân phối khả năng** thay vì một trạng thái bí mật được chọn tùy ý.

## 8. Những cách tiếp cận phù hợp với từng loại thông tin thiếu

| Ý tưởng / thuật toán | Khi có ích | Giới hạn cần nhớ |
| --- | --- | --- |
| **Expectiminimax** | Có biến cố ngẫu nhiên với xác suất đã biết, kết hợp max/min và kỳ vọng | Không tự giải quyết information set hoặc rò rỉ bài ẩn |
| **Belief-state search** | Quyết định dựa trên phân phối trạng thái khả dĩ, cập nhật theo quan sát | Không gian belief rất lớn; cần xét hành động đối thủ |
| **Determinization / sampling** | Lấy mẫu trạng thái ẩn để mô phỏng và xấp xỉ giá trị | Dễ mắc **strategy fusion** nếu coi từng mẫu như đã quan sát hoàn toàn |
| **Information Set MCTS (IS-MCTS)** | Mở rộng Monte Carlo Tree Search để xét quyết định theo thông tin người chơi | Vẫn là xấp xỉ; phụ thuộc cách lấy mẫu, luật, chất lượng mô phỏng và quản lý thông tin |
| **Counterfactual Regret Minimization (CFR)** | Xấp xỉ chiến lược tại các information set, phổ biến trong trò chơi extensive-form hai người tổng bằng không | Cần biểu diễn trò chơi thích hợp; thời gian/bộ nhớ có thể lớn |
| **Chiến lược hỗn hợp và phân tích cân bằng** | Người chơi phải ngẫu nhiên hóa hoặc chọn đồng thời | Đòi hỏi xác định đúng payoff, tập chiến lược và khái niệm cân bằng |
| **Học mô hình đối thủ bằng ML** | Ước lượng kiểu đối thủ, xác suất hành động hoặc trạng thái ẩn | Có sai số, lệch phân phối, đối thủ thích nghi và nguy cơ rò rỉ dữ liệu |
| **Quyết định robust** | Prior không đáng tin hoặc hậu quả của tình huống xấu rất lớn | Có thể quá thận trọng và mất lợi ích kỳ vọng |

### 8.1. Lấy mẫu đúng cách vẫn phải tôn trọng giới hạn thông tin

Giả sử ta lấy mẫu 100 vị trí đối thủ phù hợp với lịch sử quan sát. Có thể **đánh giá cùng một hành động hợp lệ** trên các mẫu đó rồi tổng hợp kết quả. Nhưng nếu tác nhân chọn hành động **A** ở mẫu đối thủ tại X và hành động **B** ở mẫu đối thủ tại Y, sau đó định áp dụng hai lựa chọn ấy trong cùng một information set, chính sách đang sử dụng thông tin mà người chơi chưa có.

Trong tìm kiếm nhiều bước, cần cấp **quan sát đúng sau mỗi hành động**; không được để tác nhân quan sát trực tiếp toàn bộ trạng thái mô phỏng chỉ vì chương trình đã sinh ra trạng thái ấy.

### 8.2. Chiến lược hỗn hợp khác với ngẫu nhiên của môi trường

**Chiến lược hỗn hợp** là người chơi chủ động phân phối xác suất trên các hành động hợp lệ tại information set; có thể giúp tránh bị khai thác khi luôn chơi một nước cố định. **Chance node** biểu diễn một cơ chế ngẫu nhiên của môi trường, không phải quyết định chiến lược của người chơi.

Trong một số trò chơi hai người tổng bằng không, mục tiêu có thể là chính sách ít bị khai thác hoặc xấp xỉ cân bằng. Điều này khác việc tối đa lợi ích trung bình trước **một đối thủ cụ thể** đã quan sát trong dữ liệu huấn luyện.

## 9. Ví dụ Python: chọn hành động theo niềm tin

Đoạn mã sau chỉ dùng thư viện chuẩn Python 3 để minh họa **quyết định một bước** dựa trên belief. Đây **không phải** bộ giải tổng quát cho trò chơi nhiều lượt.

```python
payoffs = {
    "Tấn công": {"Mạnh": -8, "Yếu": 4},
    "Phòng thủ": {"Mạnh": -1, "Yếu": 1},
}
prior = {"Mạnh": 0.25, "Yếu": 0.75}


def expected_payoff(action, belief):
    return sum(
        belief[hidden_type] * payoffs[action][hidden_type]
        for hidden_type in belief
    )


def choose_action(belief):
    scores = {
        action: expected_payoff(action, belief)
        for action in payoffs
    }
    return max(scores, key=scores.get), scores


def update_belief(belief, likelihood):
    # likelihood[type] = P(tín hiệu đã quan sát | type)
    weights = {
        hidden_type: belief[hidden_type] * likelihood[hidden_type]
        for hidden_type in belief
    }
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("Tín hiệu không thể xảy ra theo mô hình")
    return {
        hidden_type: weight / total
        for hidden_type, weight in weights.items()
    }


initial_action, initial_scores = choose_action(prior)
print("Trước quan sát:", initial_action, initial_scores)

signal_likelihood = {"Mạnh": 0.8, "Yếu": 0.2}
posterior = update_belief(prior, signal_likelihood)
updated_action, updated_scores = choose_action(posterior)

print("Posterior Mạnh:", round(posterior["Mạnh"], 4))
print("Sau quan sát:", updated_action)
print("Kỳ vọng sau quan sát:", {
    action: round(score, 3)
    for action, score in updated_scores.items()
})

worst_case = {
    action: min(outcomes.values())
    for action, outcomes in payoffs.items()
}
print("Maximin:", max(worst_case, key=worst_case.get))
```

Kết quả kỳ vọng:

```text
Trước quan sát: Tấn công {'Tấn công': 1.0, 'Phòng thủ': 0.5}
Posterior Mạnh: 0.5714
Sau quan sát: Phòng thủ
Kỳ vọng sau quan sát: {'Tấn công': -2.857, 'Phòng thủ': -0.143}
Maximin: Phòng thủ
```

**Hàm `choose_action` chỉ nhận `belief`**, không nhận loại bài thật của đối thủ. Đây là điều quan trọng: mô phỏng có thể dùng bài thật để tính lợi ích sau nước đi, nhưng không được cấp bài thật cho chính sách trước khi hành động.

Trong trò chơi nhiều lượt, hệ thống còn phải lưu lịch sử quan sát, hành động đối thủ, mô hình chuyển trạng thái và cập nhật belief. Kết quả của ví dụ một bước không tự trở thành chính sách tối ưu của trò chơi nhiều lượt.

## 10. Liên hệ với dự án AI và ML thực tế

Tìm kiếm đối kháng có thông tin ẩn xuất hiện khi đối thủ có **thông tin riêng** hoặc có thể chủ động phản ứng với hệ thống:

- **Trò chơi chiến thuật:** máy chủ biết toàn bộ vị trí quân nhưng mỗi người chơi chỉ thấy một phần bản đồ. Tác nhân phải chọn nước từ bảng được phép quan sát, không dùng vị trí ẩn.
- **Giả lập đàm phán:** các bên có mục tiêu, mức chấp nhận và thông tin riêng khác nhau; không thể giả định đối phương tối ưu theo đúng hàm lợi ích do ta tự đặt.
- **Phát hiện hành vi đối kháng trong nền tảng học tập:** hệ thống có thể ước lượng rủi ro từ dấu hiệu quan sát được, nhưng không được coi mọi dấu hiệu bất thường là bằng chứng chắc chắn về ý định của người dùng; quyết định gây hậu quả cần cơ chế xác minh phù hợp.
- **Phối hợp ML với tìm kiếm:** mô hình ML có thể ước lượng xác suất vị trí ẩn hoặc xu hướng hành động; thuật toán tìm kiếm sử dụng những ước lượng đó để chọn nước. Cần đánh giá **cả sai số dự đoán lẫn chất lượng chiến lược cuối cùng**.

Với dữ liệu huấn luyện, phải phân biệt thông tin **đã có tại thời điểm quyết định** với kết quả chỉ biết **sau lượt chơi**. Dùng thông tin tương lai hoặc trạng thái bí mật làm đặc trưng của tác nhân sẽ gây rò rỉ, khiến kết quả đánh giá quá lạc quan và không khái quát được khi vận hành.

## 11. Đánh giá mô hình trong điều kiện thiếu thông tin

| Nhóm tiêu chí | Cần đo hoặc kiểm tra | Ví dụ |
| --- | --- | --- |
| **Quyền quan sát hợp lệ** | Chính sách không nhận dữ liệu bí mật hoặc tương lai | Tách API quan sát của tác nhân khỏi trạng thái máy chủ |
| **Lợi ích của chiến lược** | Kỳ vọng và phân phối kết quả, không chỉ một ván | Lợi ích trung bình, tỷ lệ thắng, mức thiệt hại lớn |
| **Độ vững trước đối thủ** | Đối thủ thay đổi chiến thuật có khai thác được chính sách? | Thử nhiều kiểu đối thủ, kiểm tra kịch bản đối kháng |
| **Hiệu chuẩn xác suất** | Belief dự đoán có phù hợp tần suất thực tế? | Brier score, log loss, kiểm tra hiệu chuẩn |
| **Hiệu suất tính toán** | Có kịp chọn nước trong giới hạn thời gian? | Số lần mô phỏng, thời gian/nước, bộ nhớ |
| **Khả năng khái quát hóa** | Hiệu quả có giữ được ngoài dữ liệu phát triển? | Chia theo ván, thời gian, loại đối thủ; thử phân phối mới |
| **Độ nhạy giả định** | Kết quả đổi ra sao khi prior hoặc likelihood lệch? | Stress test xác suất ẩn và chiến lược đối thủ |

### 11.1. Một baseline công bằng có cùng quyền thông tin

So sánh một tác nhân dùng belief với **chính sách ngẫu nhiên hợp lệ**, **chính sách theo quy tắc** hoặc mô hình đơn giản có **cùng quyền quan sát**. Oracle nhìn được lá bài ẩn chỉ nên là cận tham khảo có ghi rõ lợi thế thông tin, không phải đối thủ để suy kết luận công bằng về chất lượng thuật toán.

### 11.2. Đánh giá độc lập sau huấn luyện

Nếu dùng ML để đoán loại đối thủ:

1. Chỉ sử dụng đặc trưng xuất hiện **trước hoặc tại thời điểm ra quyết định**.
2. Chia train/validation/test phù hợp theo **trận đấu, thời gian hoặc đối thủ**; không để các lượt gần như trùng nhau của một trận rò rỉ sang tập kiểm tra.
3. Đo chất lượng **dự đoán** riêng (ví dụ log loss) và hiệu quả **chọn hành động** riêng (ví dụ lợi ích khi chơi).
4. Thử tình huống hiếm, prior khác và đối thủ đổi cách chơi.
5. Theo dõi lỗi sau triển khai vì đối thủ có thể thích nghi với chính sách hiện tại.

Mô hình dự đoán đúng trung bình chưa chắc tạo ra chiến lược tốt: sai ở một trạng thái hiếm nhưng có hậu quả lớn có thể đáng lo hơn nhiều sai số nhỏ ở các trạng thái thông thường.

## 12. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Coi trạng thái thật của mô phỏng là quan sát của tác nhân | Tác nhân “nhìn xuyên” thông tin bí mật | Tách trạng thái thật, quan sát và information set |
| Áp dụng minimax hoàn hảo cho từng khả năng bí mật rồi ghép đáp án | **Strategy fusion**, chính sách không thể thực thi | Chọn một chiến lược hợp lệ trên từng information set |
| Coi mọi hành động đối thủ là ngẫu nhiên đều | Bỏ qua động cơ và đối thủ thích nghi | Mô hình hóa mục tiêu đối thủ và kiểm tra các giả định |
| Cho rằng có chance node là đã xử lý được bài ẩn | Quyết định ở những nhánh không quan sát vẫn có thể rò rỉ | Ràng buộc chính sách theo thông tin người chơi nhận được |
| Tin alpha-beta tự khắc phục trạng thái ẩn | Tăng tốc tính toán một mô hình sai | Sửa mô hình rồi mới tối ưu hiệu năng |
| Tin prior hoặc likelihood cũ luôn đúng | Quyết định theo phân phối đã thay đổi | Đánh giá hiệu chuẩn, độ nhạy và đối thủ mới |
| Dùng độ chính xác ML làm thước đo duy nhất | Bỏ qua hậu quả hành động và mức độ khai thác | Đo payoff, rủi ro và chất lượng chiến lược |
| So sánh tác nhân thiếu thông tin với oracle rồi không nói rõ điều kiện | Đánh giá bất công, kỳ vọng phi thực tế | Công bố chính xác quyền quan sát của từng baseline |

## 13. Quy trình mô hình hóa khi có thông tin ẩn

```mermaid
flowchart TD
    A["Định nghĩa người chơi, lợi ích và hành động"] --> B{"Có thông tin ẩn hoặc hành động đồng thời?"}
    B -- "Không" --> C["Xem xét minimax / alpha-beta; chance nếu có ngẫu nhiên"]
    B -- "Có" --> D["Tách trạng thái thật khỏi quan sát hợp lệ"]
    D --> E["Xác định information set và lịch sử quan sát"]
    E --> F{"Có prior và mô hình tín hiệu đáng tin?"}
    F -- "Có" --> G["Ước lượng/cập nhật belief, mô hình đối thủ"]
    F -- "Chưa" --> H["Phân tích robust, thu thập dữ liệu, nêu bất định"]
    G --> I["Thiết kế chính sách hợp lệ tại information set"]
    H --> I
    I --> J["Đánh giá trên nhiều trạng thái ẩn và đối thủ"]
    J --> K{"Đạt tiêu chí chất lượng, rủi ro và hiệu năng?"}
    K -- "Chưa" --> E
    K -- "Đạt" --> L["Triển khai trong phạm vi đã kiểm chứng và theo dõi"]
```

Trước khi chọn thuật toán, phải ghi rõ:

1. **Ai biết gì, tại thời điểm nào?** Có phân biệt được quan sát công khai, dữ liệu riêng và trạng thái máy chủ không?
2. **Điều gì là ngẫu nhiên, điều gì do đối thủ quyết định?** Mô hình xác suất nào có căn cứ?
3. **Những lịch sử nào không phân biệt được?** Chính sách có tôn trọng ràng buộc chung của information set không?
4. **Tối ưu điều gì?** Lợi ích kỳ vọng, kết quả xấu nhất, cân bằng hay mức độ khó bị khai thác?
5. **Niềm tin được cập nhật ra sao?** Có kiểm tra prior, likelihood và sự thay đổi của đối thủ không?
6. **Đánh giá có công bằng không?** Các baseline có quyền quan sát giống nhau và được thử trong nhiều điều kiện không?

## 14. Bài tập tự đánh giá và gợi ý đối chiếu

### Bài tập 1 — Phân loại thông tin

Trong một trò chơi, A biết màu lá bài riêng; B chỉ thấy một thông báo cược của A và phải chọn **Theo** hoặc **Bỏ**.

1. Chỉ ra trạng thái thật và quan sát hợp lệ của B.
2. Hai lịch sử khác màu bài riêng của A nhưng cùng quan sát của B có thể ở cùng information set không?
3. Nếu hàm quyết định của B đọc trực tiếp màu bài A từ máy chủ, lỗi mô hình là gì?
4. Vì sao không nên tự giả định thông báo cược luôn là tín hiệu khách quan?

### Bài tập 2 — Lựa chọn với prior khác

Dùng bảng lợi ích ở mục 5:

1. Tính kỳ vọng của hai hành động khi \(P(\mathrm{Mạnh})=0{,}4\).
2. Tìm \(p\) khiến hai hành động có cùng kỳ vọng.
3. So sánh lựa chọn theo kỳ vọng với maximin khi \(p=0{,}25\).
4. Giải thích vì sao oracle nhìn bài có thể đạt lợi ích kỳ vọng cao hơn nhưng không phải chính sách hợp lệ cho người chơi không nhìn bài.

### Bài tập 3 — Cập nhật Bayes

Prior \(P(\mathrm{Mạnh})=0{,}25\). Tín hiệu \(o\) có \(P(o\mid\mathrm{Mạnh})=0{,}8\) và \(P(o\mid\mathrm{Yếu})=0{,}2\).

1. Tính \(P(o)\) và \(P(\mathrm{Mạnh}\mid o)\).
2. Với quy tắc ở mục 5, chọn hành động sau khi thấy \(o\).
3. Nêu một lý do khiến likelihood có thể thay đổi khi đối thủ biết chiến lược của ta.

### Bài tập 4 — Thiết kế tác nhân thực hành

Một nền tảng học tập mô phỏng trò chơi chiến thuật có vị trí ẩn. Máy chủ giữ toàn bộ vị trí quân; người chơi chỉ nhận hình ảnh bàn cờ công khai và lịch sử quan sát hợp lệ. Nhóm phát triển muốn học mô hình ML dự đoán vị trí đối thủ từ các lượt trước, rồi dùng tìm kiếm để chọn nước.

Hãy đề xuất một **giao diện quan sát không rò rỉ**, cách lưu **belief** trên vị trí khả dĩ, một **baseline** có cùng quyền quan sát và hai phép đánh giá trên **đối thủ mới**.

### Gợi ý tự đối chiếu

**Bài 1:** Máy chủ có trạng thái thật gồm bài riêng và diễn biến; B chỉ được biết thông tin công khai và thông tin riêng của chính B. Nếu mọi quan sát và khả năng ghi nhớ của B như nhau, hai lịch sử khác duy nhất bài A có thể cùng information set. Đọc bài bí mật gây **information leakage**. Tín hiệu cược là **hành động có chiến lược**, vì vậy xác suất phát tín hiệu có thể thay đổi khi A đánh lừa.

**Bài 2:** Với \(p=0{,}4\), Tấn công có \(4-12(0{,}4)=-0{,}8\), Phòng thủ có \(1-2(0{,}4)=0{,}2\), nên chọn **Phòng thủ**. Hai lựa chọn hòa tại \(p=0{,}3\). Với \(p=0{,}25\), tối ưu kỳ vọng là **Tấn công**, còn maximin là **Phòng thủ**. Oracle dùng thông tin bài thật chưa được quan sát nên không phải chiến lược khả thi cho B.

**Bài 3:** \(P(o)=0{,}35\) và \(P(\mathrm{Mạnh}\mid o)=4/7\approx0{,}5714\), lớn hơn ngưỡng \(0{,}3\), nên chọn **Phòng thủ**. Đối thủ có thể thay đổi cách gửi tín hiệu để đánh lừa; mô hình likelihood cần được kiểm tra lại.

**Bài 4:** API tác nhân chỉ trả quan sát hợp lệ và lịch sử đã được thấy, không đưa trạng thái ẩn vào đầu vào. Belief có thể là xác suất trên các ô còn khả dĩ, được cập nhật theo quan sát. Baseline có thể chọn nước hợp lệ ngẫu nhiên hoặc theo quy tắc đơn giản trên cùng quan sát. Đánh giá gồm hiệu chuẩn vị trí dự đoán trên dữ liệu mới và lợi ích/tỷ lệ thắng, tổn thất xấu nhất khi gặp nhiều chiến thuật đối thủ khác nhau.

## 15. Ghi nhớ

Giới hạn lớn nhất khi áp dụng tìm kiếm đối kháng trong điều kiện **thông tin không đầy đủ** là tác nhân **không thể ra quyết định dựa trên trạng thái mà nó chưa quan sát được**. Minimax và alpha-beta vẫn hữu ích với trò chơi có cấu trúc thích hợp, nhưng không thể sửa một mô hình đã để lộ bí mật của đối thủ.

Giải pháp cần bắt đầu từ **information set**, quan sát hợp lệ, niềm tin có căn cứ và mục tiêu quyết định rõ ràng. Cần phân biệt **chance** với hành động của đối thủ, kiểm tra chất lượng dự đoán ML nếu dùng để ước lượng trạng thái ẩn, rồi đánh giá chất lượng chiến lược trên nhiều tình huống và đối thủ.

Một hệ thống AI đáng tin phải giải **bài toán mà tác nhân có thể thực sự quan sát và hành động**, thay vì tối ưu một trò chơi giả định nơi mọi bí mật đã được biết trước.
