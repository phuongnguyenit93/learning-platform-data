# Tổng công việc W và đường phụ thuộc dài nhất S

Khi phân tích thuật toán song song, chỉ đếm tổng số phép toán là chưa đủ. Hai thuật toán có thể thực hiện cùng một lượng công việc nhưng có khả năng chạy đồng thời rất khác nhau. Một thuật toán có thể chia công việc thành nhiều nhánh độc lập; thuật toán kia có thể buộc mọi thao tác chờ thao tác trước hoàn thành. Để mô tả khác biệt này, ta dùng hai đại lượng cơ bản: **tổng công việc** \(W\) và **độ dài đường phụ thuộc dài nhất**, thường gọi là **span** hoặc **đường găng**, ký hiệu \(S\).

\(W\) đo tổng lượng tính toán mà thuật toán phải thực hiện. \(S\) đo chuỗi công việc dài nhất mà các quan hệ phụ thuộc buộc phải thực hiện tuần tự. Vì vậy, \(W\) phản ánh quy mô công việc, còn \(S\) phản ánh giới hạn song song do cấu trúc thuật toán tạo ra.

Trong môn **Computer Science Algorithm Analysis**, ta phân tích tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào. Khi xét thuật toán song song, mô hình đồ thị phụ thuộc giúp nối phân tích thuật toán với số bộ xử lý, khả năng tăng tốc, cân bằng tải và chi phí điều phối. Bài học này tập trung xây dựng và sử dụng \(W\) và \(S\), từ đó suy ra các cận cơ bản cho thời gian chạy trên \(p\) bộ xử lý.

Sau bài học, bạn có thể:

- Biểu diễn một phép tính song song bằng đồ thị có hướng không chu trình (DAG).
- Tính tổng công việc \(W\) bằng cách cộng chi phí của mọi thao tác.
- Tính span \(S\) bằng đường đi có tổng trọng số lớn nhất trong DAG.
- Giải thích vì sao \(W\) và \(S\) là hai đại lượng khác nhau.
- Chứng minh cận dưới \(T_p\ge W/p\) và \(T_p\ge S\).
- Dùng định lý Brent để ước lượng thời gian của lịch chạy tham lam.
- Tính mức song song trung bình \(W/S\), speedup và efficiency.
- Phân tích vòng lặp độc lập, chuỗi phụ thuộc và phép rút gọn dạng cây.
- Lập hệ thức truy hồi cho work và span của thuật toán đệ quy.
- Nhận diện tác động của hạt công việc, mất cân bằng, đồng bộ và chi phí truyền dữ liệu.
- Phân biệt giới hạn lý thuyết với hiệu năng đo trên hệ thống thực.

## 1. Vì sao cần cả W và S?

Giả sử hai thuật toán đều thực hiện 100 phép cộng.

- Thuật toán A có thể thực hiện 100 phép cộng độc lập. Nếu có đủ bộ xử lý, nhiều phép cộng chạy đồng thời.
- Thuật toán B có thể cần kết quả phép cộng thứ nhất trước khi bắt đầu phép thứ hai, tạo thành chuỗi 100 thao tác.

Cả hai có cùng tổng công việc:

\[
W=100.
\]

Nhưng span khác nhau:

\[
S_A=1,\qquad S_B=100
\]

nếu mỗi phép cộng có chi phí đơn vị và các phép cộng của A hoàn toàn độc lập.

Với nhiều bộ xử lý, A có cơ hội tăng tốc mạnh. B gần như không thể tăng tốc vì phụ thuộc tuần tự. Chỉ biết \(W\) không thể phân biệt hai trường hợp này.

### Hai câu hỏi riêng biệt

Khi phân tích một thuật toán song song, hãy tách hai câu hỏi:

1. **Phải làm tổng cộng bao nhiêu việc?** Đây là \(W\).
2. **Chuỗi phụ thuộc bắt buộc dài bao lâu?** Đây là \(S\).

Một thuật toán tốt thường cần cả \(W\) thấp và \(S\) thấp. Tuy nhiên, giảm span đôi khi làm tăng tổng công việc, chẳng hạn tạo thêm thao tác để chia nhỏ nhiệm vụ hoặc kết hợp kết quả.

## 2. Mô hình đồ thị phụ thuộc DAG

Ta biểu diễn phép tính bằng một đồ thị có hướng không chu trình:

\[
G=(V,E).
\]

Trong đó:

- Mỗi đỉnh \(v\in V\) là một thao tác hoặc một tác vụ.
- Cạnh có hướng \(u\to v\) nghĩa là \(v\) chỉ được bắt đầu sau khi \(u\) hoàn thành.
- Đồ thị không có chu trình, vì một phép tính hữu hạn không thể có quan hệ phụ thuộc vòng khiến thao tác phải chờ chính kết quả của nó.

Đồ thị này còn được gọi là *computation DAG* hoặc đồ thị công việc.

### Ví dụ phụ thuộc

Giả sử phép tính gồm:

1. Tính \(a=x_1+x_2\).
2. Tính \(b=x_3+x_4\).
3. Tính \(c=a+b\).

Hai phép cộng đầu độc lập, nhưng phép cộng thứ ba cần kết quả của cả hai phép trước. Có thể hình dung DAG gồm hai đỉnh đầu không phụ thuộc nhau, cùng trỏ đến đỉnh kết hợp cuối. Hai đỉnh đầu có thể chạy đồng thời; đỉnh cuối phải chờ cả hai.

### Chi phí của một đỉnh

Mỗi đỉnh có thể được gán chi phí \(c(v)>0\), biểu thị thời gian thực hiện thao tác đó trên một bộ xử lý trong mô hình đang xét.

- Nếu mọi thao tác có chi phí đơn vị, đặt \(c(v)=1\).
- Nếu các thao tác có chi phí khác nhau, dùng trọng số tương ứng.
- Nếu một tác vụ gồm nhiều phép toán cơ bản, có thể gộp thành một đỉnh có trọng số bằng tổng chi phí của nó, miễn là cách gộp không che giấu khả năng song song bên trong tác vụ.

Cạnh thường được xem là có chi phí bằng không trong mô hình cơ bản. Nếu truyền dữ liệu hoặc đồng bộ có chi phí đáng kể, ta cần đưa chi phí đó vào mô hình dưới dạng thao tác hoặc trọng số riêng.

## 3. Định nghĩa tổng công việc W

**Tổng công việc** \(W\) là tổng chi phí của tất cả đỉnh trong DAG:

\[
\boxed{W=\sum_{v\in V}c(v).}
\]

Nếu mọi đỉnh là một thao tác đơn vị:

\[
\boxed{W=|V|.}
\]

Nói cách khác, \(W\) là lượng tính toán tổng cộng mà thuật toán phải thực hiện, bất kể các thao tác có chạy đồng thời hay không.

### Liên hệ với thời gian chạy tuần tự

Nếu chạy DAG trên một bộ xử lý, không có chi phí lập lịch bổ sung và mỗi thao tác thực hiện đúng theo trọng số đã gán, tổng thời gian tuần tự là:

\[
T_1=W.
\]

Đây là mô hình lý tưởng. Trong chương trình thực tế, thời gian tuần tự đo được có thể còn gồm cấp phát bộ nhớ, kiểm tra điều kiện, truy cập dữ liệu, khởi tạo luồng và các chi phí không được mô hình hóa trong DAG. Khi đó, cần quyết định đưa các chi phí ấy vào \(W\) hay báo cáo riêng.

### W không phụ thuộc số bộ xử lý

Với một thuật toán và một đầu vào cố định, \(W\) là thuộc tính của phép tính. Tăng số bộ xử lý không làm biến mất công việc; nó chỉ cho phép thực hiện một phần công việc đồng thời.

Nếu thuật toán song song dùng thêm thao tác để điều phối, sao chép dữ liệu hoặc kết hợp kết quả, những thao tác đó cũng phải được tính vào \(W\) nếu chúng nằm trong mô hình.

### Ví dụ

Một vòng lặp thực hiện \(n\) phép nhân độc lập, mỗi phép nhân có chi phí đơn vị:

\[
W(n)=n.
\]

Nếu sau đó có thêm một phép cộng để kết hợp hai kết quả, tổng work phải cộng thêm thao tác đó. Không được bỏ qua phần kết hợp chỉ vì nó nhỏ hơn vòng lặp chính.

## 4. Định nghĩa span S và đường găng

**Span** \(S\) là tổng chi phí trên một đường đi phụ thuộc dài nhất trong DAG:

\[
\boxed{
S=\max_{P\text{ là đường đi trong }G}
\sum_{v\in P}c(v).
}
\]

Đường đi đạt giá trị lớn nhất được gọi là **đường găng** (*critical path*). Nếu mọi đỉnh có chi phí đơn vị, span chính là số đỉnh lớn nhất trên một đường đi có hướng.

Có thể hiểu \(S\) là thời gian tối thiểu mà phép tính cần nếu có vô hạn bộ xử lý, trong mô hình bỏ qua chi phí điều phối và truyền dữ liệu trên cạnh.

### Span khác số đỉnh của đồ thị

Một DAG có thể có hàng nghìn đỉnh nhưng mỗi đường phụ thuộc chỉ gồm vài đỉnh. Khi đó, \(W\) lớn nhưng \(S\) nhỏ.

Ngược lại, một DAG có ít đỉnh nhưng tất cả nằm trên một chuỗi dài sẽ có \(W=S\), nên gần như không có khả năng song song.

### Tính span bằng quy hoạch động

Với DAG, có thể tính độ dài đường đi dài nhất bằng cách duyệt các đỉnh theo thứ tự topo.

Đặt \(L(v)\) là độ dài lớn nhất của đường đi kết thúc tại \(v\). Khi đó:

\[
L(v)=c(v)+\max_{u\to v}L(u),
\]

với quy ước \(\max\varnothing=0\) cho đỉnh không có tiền nhiệm.

Sau khi tính xong mọi đỉnh:

\[
S=\max_{v\in V}L(v).
\]

Thuật toán tính span có thể chạy trong \(O(|V|+|E|)\) thời gian sau khi DAG đã được xây dựng, nếu mỗi cạnh và đỉnh được duyệt một số lần hằng số.

### Pseudocode tính W và S

~~~text
WORK-AND-SPAN(G):
    W = 0

    for each vertex v in G:
        W = W + cost(v)

    order = topological_order(G)
    for each vertex v in G:
        L[v] = 0

    for each vertex v in order:
        best = 0
        for each predecessor u of v:
            best = max(best, L[u])
        L[v] = cost(v) + best

    S = 0
    for each vertex v in G:
        S = max(S, L[v])

    return (W, S)
~~~

Nếu đồ thị có trọng số nguyên hoặc thực, phép cộng và so sánh trong thuật toán trên được hiểu theo mô hình chi phí tương ứng. Chi phí xây dựng DAG không tự động được tính vào \(W\) của phép tính được mô hình hóa; nếu chính việc xây dựng DAG là một phần của thuật toán chạy thực tế, hãy tính phần đó riêng hoặc đưa nó vào đồ thị.

## 5. Hai cận dưới cơ bản cho thời gian T_p

Giả sử có \(p\) bộ xử lý giống nhau, mỗi bộ xử lý chỉ thực hiện một thao tác tại một thời điểm. Gọi \(T_p\) là thời gian hoàn thành phép tính trên \(p\) bộ xử lý. Mọi lịch chạy hợp lệ đều phải tôn trọng các cạnh phụ thuộc.

### Cận dưới từ tổng công việc

Trong \(T_p\) đơn vị thời gian, \(p\) bộ xử lý có thể thực hiện tối đa \(pT_p\) đơn vị công việc. Vì tổng công việc là \(W\):

\[
W\le pT_p.
\]

Suy ra:

\[
\boxed{T_p\ge\frac{W}{p}.}
\]

Đây là cận do năng lực xử lý hữu hạn. Dù công việc hoàn toàn độc lập, \(p\) bộ xử lý cũng không thể làm xong \(W\) đơn vị công việc nhanh hơn \(W/p\).

### Cận dưới từ đường găng

Các thao tác trên một đường phụ thuộc phải chạy theo thứ tự. Chúng không thể được thực hiện đồng thời nếu thao tác sau cần kết quả của thao tác trước. Đường dài nhất có tổng chi phí \(S\), do đó:

\[
\boxed{T_p\ge S.}
\]

Cận này đúng với mọi số bộ xử lý, kể cả khi có rất nhiều bộ xử lý.

### Kết hợp hai cận

Một lịch chạy phải thỏa mãn đồng thời cả hai điều kiện:

\[
\boxed{
T_p\ge\max\left(\frac{W}{p},S\right).
}
\]

Nếu thao tác là đơn vị và thời gian chạy được tính theo số bước nguyên, có thể dùng dạng làm tròn phù hợp, chẳng hạn \(T_p\ge\lceil W/p\rceil\), đồng thời vẫn phải thỏa cận span.

Hai cận này cho biết thời gian không thể nhỏ hơn mức công việc trung bình trên mỗi bộ xử lý và cũng không thể ngắn hơn chuỗi phụ thuộc dài nhất.

## 6. Định lý Brent và cận trên của lịch chạy tham lam

Hai cận dưới cho biết giới hạn tốt nhất có thể hy vọng. Để biết có thể lập lịch gần giới hạn đó hay không, ta cần một kết quả về lập lịch.

Trong mô hình DAG với các thao tác đơn vị, một lịch chạy **tham lam** (*greedy schedule*) ở mỗi bước sẽ cấp cho bộ xử lý các thao tác đang sẵn sàng nếu còn thao tác sẵn sàng và còn bộ xử lý trống. Một thao tác sẵn sàng khi mọi tiền nhiệm của nó đã hoàn thành.

Một dạng thường dùng của định lý Brent cho biết thời gian của lịch tham lam bị chặn bởi:

\[
\boxed{T_p=O\left(\frac{W}{p}+S\right).}
\]

Với các giả định chuẩn về DAG và thao tác đơn vị, có thể dùng cận cụ thể dạng:

\[
T_p\le \frac{W}{p}+S
\]

cho một lịch tham lam thích hợp. Các biến thể của định lý có thể cho hệ số span chặt hơn. Khi áp dụng, cần giữ nguyên giả định về chi phí thao tác và cách lập lịch.

### Ý nghĩa

- Thành phần \(W/p\) là phần thời gian cần để phân phối tổng công việc lên \(p\) bộ xử lý.
- Thành phần \(S\) là phần thời gian không thể loại bỏ do phụ thuộc.
- Khi \(W/p\) lớn hơn nhiều so với \(S\), thời gian có thể gần tỷ lệ \(W/p\).
- Khi \(S\) lớn hơn \(W/p\), tăng thêm bộ xử lý ít có ích vì đường găng đã chi phối.

Kết hợp cận dưới và cận trên, trong mô hình lý tưởng với lịch tham lam, thời gian thường được mô tả theo bậc:

\[
T_p=\Theta\left(\frac{W}{p}+S\right)
\]

vì tổng và giá trị lớn nhất của hai số không âm chỉ khác nhau tối đa một hệ số hằng. Đây là mô tả trong mô hình đã nêu; chi phí thực tế có thể làm kết quả kém hơn.

## 7. Mức song song trung bình W/S

Tỷ số:

\[
\boxed{\Pi=\frac{W}{S}}
\]

được gọi là **mức song song trung bình** (*average parallelism*) của phép tính. Nó cho biết công việc tổng cộng lớn gấp bao nhiêu lần đường phụ thuộc dài nhất.

- Nếu \(W/S\) lớn, phép tính có nhiều công việc có thể bố trí ngoài đường găng.
- Nếu \(W/S\) gần \(1\), phần lớn công việc nằm trên một chuỗi phụ thuộc dài.
- Nếu \(W/S=1\), trong mô hình chi phí dương, toàn bộ công việc nằm trên một đường găng và không có hai thao tác độc lập cần thực hiện song song.

### Vì sao gọi là mức song song trung bình?

Nếu có vô hạn bộ xử lý và bỏ qua điều phối, thời gian tối thiểu là \(S\). Trong khoảng thời gian \(S\), tổng công việc là \(W\). Do đó, tỷ số \(W/S\) thể hiện số bộ xử lý trung bình cần hoạt động để duy trì toàn bộ lượng công việc trong khoảng thời gian đó.

Đây là một đại lượng trung bình của toàn bộ phép tính, không có nghĩa tại mọi thời điểm đều có đúng \(W/S\) thao tác sẵn sàng.

### Giới hạn speedup

Trong mô hình lý tưởng, thời gian tuần tự là \(T_1=W\). Speedup trên \(p\) bộ xử lý là:

\[
Speedup(p)=\frac{T_1}{T_p}.
\]

Do \(T_p\ge W/p\) và \(T_p\ge S\):

\[
Speedup(p)\le\min\left(p,\frac{W}{S}\right).
\]

Vì vậy:

\[
\boxed{Speedup(p)\le\min(p,\Pi).}
\]

Số bộ xử lý hữu ích không thể vượt quá mức song song trung bình theo nghĩa đạt tăng tốc tuyến tính. Nếu \(p\) lớn hơn nhiều so với \(W/S\), đường găng giới hạn lợi ích của phần cứng bổ sung.

## 8. Ví dụ 1: tổng song song bằng cây giảm

Cho \(n=8\) giá trị \(x_1,\ldots,x_8\). Ta cần tính:

\[
x_1+x_2+\cdots+x_8.
\]

Nếu cộng tuần tự từ trái sang phải, cần 7 phép cộng và mỗi kết quả phụ thuộc vào kết quả trước. Khi đó:

\[
W_{\mathrm{seq}}=7,\qquad S_{\mathrm{seq}}=7.
\]

Ta có thể tổ chức phép tính thành cây cân bằng.

### Các tầng của cây

- Tầng 1: cộng 4 cặp độc lập.
- Tầng 2: cộng 2 cặp kết quả.
- Tầng 3: cộng 2 kết quả cuối.

Tổng số phép cộng vẫn là:

\[
W=4+2+1=7.
\]

Đường găng đi qua một phép cộng ở mỗi tầng:

\[
S=3.
\]

Vì vậy, cây giảm giữ nguyên work nhưng giảm span từ 7 xuống 3.

### Lịch chạy với p = 2

- Tầng 1 có 4 phép cộng, chạy thành 2 đợt: 2 đơn vị thời gian.
- Tầng 2 có 2 phép cộng, chạy đồng thời: 1 đơn vị.
- Tầng 3 có 1 phép cộng: 1 đơn vị.

Tổng thời gian:

\[
T_2=4.
\]

Cận dưới:

\[
T_2\ge\max(7/2,3)=3.5.
\]

Do thời gian tính theo bước đơn vị, lịch trên hoàn thành trong 4 bước và gần cận dưới.

### Lịch chạy với p = 4

Mỗi tầng có thể hoàn thành trong một bước:

\[
T_4=3.
\]

Cận dưới là:

\[
T_4\ge\max(7/4,3)=3.
\]

Lịch đạt đúng cận span.

### Mức song song

\[
\Pi=\frac{W}{S}=\frac{7}{3}\approx2.33.
\]

Dù có 8 bộ xử lý, phép tính này không thể tăng tốc tuyến tính tới 8 lần vì chỉ có 3 tầng phụ thuộc và tổng work chỉ bằng 7 thao tác.

### Tổng n phần tử

Với cây giảm cân bằng và \(n\) là lũy thừa của 2:

\[
W(n)=n-1,\qquad S(n)=\log_2 n.
\]

Nếu \(n\) bất kỳ, có thể xây cây không hoàn toàn cân bằng để giữ:

\[
W(n)=\Theta(n),\qquad S(n)=\Theta(\log n).
\]

Mức song song trung bình có bậc:

\[
\Pi(n)=\Theta\left(\frac{n}{\log n}\right).
\]

## 9. Ví dụ 2: các tác vụ hoàn toàn độc lập

Giả sử có \(n=12\) tác vụ độc lập, mỗi tác vụ mất \(c=2\) đơn vị thời gian.

Không có phụ thuộc giữa các tác vụ. Vì vậy:

\[
W=12\cdot2=24.
\]

Mỗi đường đi chỉ chứa một tác vụ:

\[
S=2.
\]

Mức song song trung bình:

\[
\Pi=\frac{24}{2}=12.
\]

Với \(p=4\), có thể chia 12 tác vụ thành 3 đợt, mỗi đợt gồm 4 tác vụ:

\[
T_4=3\cdot2=6.
\]

Cận dưới:

\[
T_4\ge\max(24/4,2)=6.
\]

Lịch đạt cận dưới. Với \(p=12\), tất cả tác vụ chạy đồng thời và thời gian bằng 2, tức bằng span.

Ví dụ này cho thấy nếu các tác vụ độc lập và có kích thước đều, lịch tốt có thể đạt hiệu suất cao cho tới khi số bộ xử lý xấp xỉ mức song song trung bình.

## 10. Ví dụ 3: chuỗi phụ thuộc không thể tăng tốc

Xét chuỗi gồm \(n\) thao tác, trong đó thao tác thứ \(i+1\) cần kết quả thao tác thứ \(i\). Nếu mỗi thao tác có chi phí đơn vị:

\[
W=n,\qquad S=n.
\]

Mức song song trung bình:

\[
\Pi=\frac{W}{S}=1.
\]

Với bất kỳ số bộ xử lý \(p\):

\[
T_p\ge\max(n/p,n)=n.
\]

Do các thao tác phụ thuộc hoàn toàn, thêm bộ xử lý không làm giảm thời gian lý tưởng. Muốn tăng tốc, cần thay đổi thuật toán hoặc biểu diễn phép tính để rút ngắn chuỗi phụ thuộc, nếu bài toán cho phép.

## 11. Vòng lặp song song và cách tính W, S

Một vòng lặp có \(n\) lần lặp không tự động có span \(O(1)\). Cần kiểm tra phụ thuộc giữa các lần lặp.

### Trường hợp độc lập

~~~text
parallel for i = 0 to n - 1:
    A[i] = f(i)
~~~

Nếu mỗi lần lặp có chi phí \(c\) và không có phụ thuộc:

\[
W(n)=nc,\qquad S(n)=c.
\]

Nếu mỗi lần lặp có chi phí khác nhau \(c_i\), thì:

\[
W(n)=\sum_{i=0}^{n-1}c_i,\qquad S(n)=\max_i c_i.
\]

### Trường hợp có phụ thuộc tích lũy

~~~text
s = 0
for i = 0 to n - 1:
    s = s + A[i]
~~~

Mỗi lần cập nhật \(s\) cần kết quả lần trước. Với phép cộng đơn vị:

\[
W(n)=n,\qquad S(n)=n.
\]

Dùng cây giảm có thể thay đổi cấu trúc phụ thuộc và đưa span xuống \(O(\log n)\), trong khi work vẫn \(O(n)\).

### Trường hợp phụ thuộc theo nhóm

Giả sử các lần lặp được chia thành \(k\) nhóm độc lập, nhưng trong mỗi nhóm có chuỗi \(r\) bước. Khi đó:

\[
W=kr,\qquad S=r
\]

nếu mỗi bước có chi phí đơn vị và các nhóm không phụ thuộc nhau. Có thể chạy tối đa \(k\) nhánh song song, nhưng không thể song song hóa các bước bên trong một nhóm nếu phụ thuộc vẫn giữ nguyên.

## 12. Hệ thức truy hồi cho work và span

Nhiều thuật toán song song có cấu trúc đệ quy. Ta thường cần lập hai hệ thức riêng:

- \(W(n)\): tổng công việc của bài toán kích thước \(n\).
- \(S(n)\): span của bài toán kích thước \(n\).

Giả sử thuật toán chia bài toán thành \(a\) bài toán con kích thước \(n/b\), rồi thực hiện bước kết hợp.

### Các bài toán con chạy song song

Nếu \(a\) bài toán con độc lập và có cùng kích thước, tổng work là:

\[
W(n)=aW(n/b)+W_{\mathrm{combine}}(n).
\]

Span không cộng span của tất cả bài toán con, vì chúng có thể chạy đồng thời. Nếu bước kết hợp chỉ bắt đầu sau khi mọi bài toán con hoàn thành:

\[
S(n)=S(n/b)+S_{\mathrm{combine}}(n).
\]

Nếu các nhánh có kích thước hoặc thời gian khác nhau:

\[
S(n)=\max_i S_i(n_i)+S_{\mathrm{combine}}(n).
\]

### Các bài toán con chạy tuần tự

Nếu thuật toán bắt buộc thực hiện các bài toán con lần lượt, span phải cộng thời gian của từng nhánh:

\[
S(n)=\sum_{i=1}^{a}S_i(n_i)+S_{\mathrm{combine}}(n).
\]

Trong trường hợp các nhánh giống nhau:

\[
S(n)=aS(n/b)+S_{\mathrm{combine}}(n).
\]

Work vẫn cộng tất cả công việc của các nhánh, bất kể chúng chạy tuần tự hay song song.

### Ví dụ tổng quát

Giả sử hai nửa của một mảng được xử lý độc lập, sau đó ghép kết quả:

\[
W(n)=2W(n/2)+\Theta(n).
\]

Nếu ghép kết quả tuần tự với span \(\Theta(n)\), ta có:

\[
S(n)=S(n/2)+\Theta(n)=\Theta(n).
\]

Nếu có thuật toán ghép song song với work \(\Theta(n)\) và span \(\Theta(\log n)\), khi đó:

\[
S(n)=S(n/2)+\Theta(\log n)=\Theta(\log^2 n).
\]

Hai cách có cùng bậc work nhưng span khác nhau. Điều này cho thấy bước kết hợp có thể quyết định khả năng mở rộng của thuật toán đệ quy.

## 13. Đánh đổi giữa work và span

Giảm span không phải lúc nào cũng miễn phí. Có thể cần:

- Chia một tác vụ lớn thành nhiều tác vụ nhỏ.
- Tạo thêm bước kết hợp hoặc sao chép dữ liệu.
- Dùng cấu trúc dữ liệu phụ để loại bỏ phụ thuộc.
- Tính trước nhiều trường hợp để giảm chuỗi quyết định.
- Đồng bộ ở các ranh giới giữa những pha song song.

Một biến thể có thể có:

\[
W'(n)>W(n),\qquad S'(n)<S(n).
\]

Nếu số bộ xử lý ít, phần work tăng thêm có thể không đáng. Nếu số bộ xử lý lớn và span cũ là nút thắt, đánh đổi này có thể cải thiện thời gian.

### Ví dụ cây giảm và chuỗi cộng

- Cộng tuần tự: \(W=n-1\), \(S=n-1\).
- Cộng bằng cây: \(W=n-1\), \(S=\Theta(\log n)\).

Ở ví dụ này, span giảm mà work không tăng đáng kể. Nhưng không phải thuật toán nào cũng có thể đạt kết quả như vậy; cấu trúc phụ thuộc của bài toán có thể buộc một số công việc phải tuần tự.

## 14. Speedup và hiệu suất

Trong mô hình lý tưởng, thời gian chạy tuần tự của cùng DAG là \(T_1=W\). Speedup trên \(p\) bộ xử lý là:

\[
\boxed{Speedup(p)=\frac{W}{T_p}.}
\]

Hiệu suất sử dụng bộ xử lý:

\[
\boxed{
Efficiency(p)=\frac{Speedup(p)}{p}
=\frac{W}{pT_p}.
}
\]

Nếu \(T_p=W/p\), speedup bằng \(p\) và efficiency bằng 1. Đây là trường hợp lý tưởng không có phần công việc tuần tự hoặc chi phí bổ sung.

### Cận từ span

Vì \(T_p\ge S\):

\[
Speedup(p)\le\frac{W}{S}.
\]

Vì \(T_p\ge W/p\):

\[
Speedup(p)\le p.
\]

Kết hợp:

\[
Speedup(p)\le\min(p,W/S).
\]

### Efficiency khi tăng p

Nếu \(p\) nhỏ hơn nhiều so với \(W/S\), về lý thuyết còn đủ song song để tận dụng thêm bộ xử lý. Nếu \(p\) lớn hơn \(W/S\), efficiency tối đa giảm vì đường găng không biến mất khi tăng phần cứng.

Trong thực tế, efficiency còn giảm do chi phí lập lịch, đồng bộ, giao tiếp, tranh chấp bộ nhớ và mất cân bằng tải.

## 15. Phân biệt W/S với số tác vụ sẵn sàng tại một thời điểm

\(W/S\) là mức song song trung bình trên toàn bộ phép tính. Nó không mô tả chính xác số thao tác sẵn sàng ở từng thời điểm.

Một DAG có thể có rất nhiều tác vụ sẵn sàng ở giai đoạn đầu, một đoạn đường găng ít nhánh ở giữa, rồi một giai đoạn cuối cần kết hợp tuần tự. Do đó, có thể có thời điểm sử dụng hết bộ xử lý và thời điểm chỉ một bộ xử lý hoạt động, dù \(W/S\) lớn.

### Ví dụ

Giả sử có 100 tác vụ độc lập, sau đó tất cả phải đi qua một chuỗi kết hợp 20 bước. Nếu mỗi tác vụ đầu có chi phí 1 và mỗi bước kết hợp có chi phí 1:

\[
W=100+20=120.
\]

Một đường găng đi qua một tác vụ đầu và 20 bước kết hợp:

\[
S=21.
\]

Mức song song trung bình:

\[
W/S\approx5.71.
\]

Tuy nhiên, ở giai đoạn đầu có tới 100 tác vụ độc lập, còn giai đoạn kết hợp chỉ có một chuỗi dài 20 bước. Con số trung bình 5.71 không phản ánh đỉnh song song 100 ở giai đoạn đầu hay mức song song 1 ở giai đoạn cuối.

## 16. Granularity và chi phí điều phối

Mô hình cơ bản coi mỗi thao tác có chi phí đã biết và việc phân công thao tác sẵn sàng là miễn phí. Trên hệ thống thực, một tác vụ quá nhỏ có thể tốn ít thời gian tính toán hơn chi phí tạo, đưa vào hàng đợi và đồng bộ tác vụ.

### Hạt công việc quá nhỏ

Nếu một vòng lặp có hàng triệu thao tác rất nhỏ và mỗi thao tác được giao riêng cho một luồng, chi phí lập lịch có thể áp đảo công việc hữu ích.

### Hạt công việc quá lớn

Nếu gộp quá nhiều thao tác vào một tác vụ lớn, số tác vụ sẵn sàng có thể ít hơn số bộ xử lý. Một số bộ xử lý sẽ nhàn rỗi dù tổng work còn nhiều.

### Cách mô hình hóa

Có thể gộp nhiều thao tác cơ bản thành một tác vụ có chi phí \(c(v)\). Nếu cần đánh giá triển khai, bổ sung chi phí:

- Tạo và kết thúc tác vụ.
- Chuyển dữ liệu giữa các bộ xử lý.
- Đồng bộ và chờ hàng rào.
- Tranh chấp khóa hoặc tài nguyên chung.
- Di chuyển dữ liệu giữa các mức bộ nhớ.

Nếu chi phí này được mô hình hóa thành các đỉnh hoặc cạnh có trọng số, chúng sẽ làm tăng \(W\), \(S\), hoặc cả hai.

## 17. Phụ thuộc dữ liệu và tính đúng đắn

Một DAG chỉ hữu ích khi nó thể hiện đúng mọi quan hệ phụ thuộc cần thiết.

### Bỏ sót cạnh phụ thuộc

Nếu thao tác \(v\) thực sự cần kết quả của \(u\) nhưng DAG không có cạnh \(u\to v\), lịch chạy có thể cho hai thao tác thực hiện đồng thời và tạo ra kết quả sai.

Ví dụ, hai luồng cùng cập nhật một biến dùng chung mà không có đồng bộ có thể gây race condition. Quan hệ truy cập này phải được xử lý trong mô hình.

### Thêm cạnh không cần thiết

Nếu hai thao tác độc lập nhưng ta thêm cạnh phụ thuộc giữa chúng, kết quả vẫn có thể đúng nhưng span tăng và khả năng song song giảm.

### Phân biệt phụ thuộc thật và phụ thuộc do cách viết mã

Một vòng lặp tuần tự có thể chứa các lần lặp độc lập. Cấu trúc mã tuần tự không nhất thiết là bằng chứng rằng bài toán có phụ thuộc dữ liệu. Ngược lại, việc viết một vòng lặp dưới dạng parallel-for không làm các lần lặp trở nên độc lập nếu chúng cùng đọc/ghi trạng thái có quan hệ.

Trước khi tính \(W\) và \(S\), cần xác định tính đúng đắn của đồ thị phụ thuộc.

## 18. W và S không thay thế phân tích bộ nhớ

Work và span mô tả lượng tính toán và giới hạn thời gian do phụ thuộc. Chúng không tự động cho biết lượng bộ nhớ cực đại.

Một thuật toán có thể có \(W\) và \(S\) tốt nhưng tạo nhiều tác vụ đồng thời, mỗi tác vụ giữ một vùng dữ liệu lớn. Bộ nhớ đỉnh có thể tăng khi số bộ xử lý hoặc mức song song tăng.

Khi đánh giá đầy đủ, cần xem riêng:

- Bộ nhớ đầu vào và đầu ra.
- Bộ nhớ phụ của từng tác vụ.
- Số tác vụ sống đồng thời.
- Bộ đệm và dữ liệu trung gian.
- Chi phí sao chép hoặc phân vùng dữ liệu.
- Lưu lượng đọc/ghi và băng thông bộ nhớ.

Nếu cấp phát hoặc sao chép dữ liệu là một phần công việc, nó cũng có thể được tính vào \(W\) và \(S\), nhưng số đo dung lượng bộ nhớ vẫn là một đại lượng riêng.

## 19. Quy trình phân tích W và S cho một thuật toán

Khi gặp một thuật toán song song, có thể thực hiện theo trình tự:

1. **Xác định thao tác cơ bản:** chọn đơn vị công việc và chi phí của từng loại thao tác.
2. **Xác định dữ liệu vào/ra:** ghi rõ đầu vào nào được dùng bởi từng thao tác.
3. **Lập DAG:** tạo đỉnh cho thao tác hoặc tác vụ, thêm cạnh cho mọi quan hệ phụ thuộc.
4. **Tính work:** cộng chi phí của tất cả đỉnh để thu \(W\).
5. **Tính span:** tìm đường đi có tổng trọng số lớn nhất để thu \(S\).
6. **Rút gọn theo kích thước đầu vào:** viết \(W(n)\) và \(S(n)\) dưới dạng tiệm cận.
7. **Tính mức song song:** dùng \(\Pi(n)=W(n)/S(n)\).
8. **Đánh giá với p bộ xử lý:** áp dụng \(T_p\ge\max(W/p,S)\) và cận lập lịch phù hợp.
9. **Xem chi phí thực tế:** bổ sung lập lịch, đồng bộ, giao tiếp, bộ nhớ và mất cân bằng.
10. **Kiểm tra tính đúng đắn:** xác minh DAG không bỏ sót phụ thuộc và lịch chạy bảo toàn kết quả.

### Bảng ghi kết quả

| Đại lượng | Câu hỏi cần trả lời |
|---|---|
| \(W(n)\) | Tổng công việc tăng thế nào theo đầu vào? |
| \(S(n)\) | Đường phụ thuộc dài nhất tăng thế nào? |
| \(W(n)/S(n)\) | Mức song song trung bình là bao nhiêu? |
| \(T_p\) | Cận dưới và cận trên với \(p\) bộ xử lý là gì? |
| Speedup | So với thời gian tuần tự, tăng tốc tối đa bao nhiêu? |
| Efficiency | Có bao nhiêu phần năng lực xử lý được sử dụng hữu ích? |
| Space | Bộ nhớ đỉnh thay đổi ra sao khi tăng mức song song? |

## 20. Những lỗi thường gặp

**Đồng nhất work với span.** Work là tổng chi phí của mọi thao tác; span chỉ tính đường phụ thuộc dài nhất.

**Cộng span của các nhánh chạy song song.** Nếu các nhánh độc lập và cùng được khởi chạy, span của phần nhánh là giá trị lớn nhất trong các span nhánh, không phải tổng.

**Lấy đường đi có nhiều đỉnh nhất khi chi phí khác nhau.** Span là đường có tổng trọng số lớn nhất. Đường có ít đỉnh hơn vẫn có thể dài hơn nếu các đỉnh có chi phí cao.

**Cho rằng nhiều bộ xử lý luôn làm thời gian giảm theo \(1/p\).** Cận \(W/p\) chưa xét span. Thời gian không thể nhỏ hơn \(S\).

**Coi \(W/S\) là số luồng cần tạo chính xác.** Đây là mức song song trung bình, không phải số tác vụ tối ưu cho mọi thời điểm.

**Bỏ qua bước kết hợp.** Các nhánh có thể chạy độc lập nhưng kết quả cuối vẫn cần được ghép. Work và span của bước kết hợp phải được tính.

**Không tính chi phí phụ.** Nếu tạo tác vụ, truyền dữ liệu hoặc đồng bộ tốn thời gian đáng kể, mô hình lý tưởng sẽ đánh giá thấp thời gian thực.

**Nhầm DAG của mã nguồn với DAG của bài toán.** Một cách viết tuần tự có thể che giấu các phép toán độc lập; một cách viết song song có thể che giấu race condition.

**Dùng số thao tác thay cho chi phí có trọng số khi thao tác không đồng nhất.** Nếu phép nhân tốn nhiều hơn phép cộng, cần dùng trọng số hoặc nêu rõ giả định chi phí đơn vị.

**Dùng cận Brent mà không nêu giả định.** Cận lập lịch dựa trên mô hình DAG và giả định về bộ xử lý, thao tác sẵn sàng, cùng chi phí điều phối.

**Bỏ qua bộ nhớ.** \(W\) và \(S\) không đủ để kết luận thuật toán dùng ít bộ nhớ hoặc có băng thông tốt.

## 21. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa work

Một DAG có 20 đỉnh, mỗi đỉnh là một thao tác đơn vị. Tổng work là bao nhiêu?

**Đáp án:** \(W=20\), vì work bằng tổng chi phí của mọi đỉnh.

### Bài 2 — Định nghĩa span

Một DAG có ba nhánh độc lập, mỗi nhánh là chuỗi lần lượt dài 4, 7 và 5 thao tác đơn vị, sau đó không cần kết hợp. Span bằng bao nhiêu?

**Đáp án:** \(S=7\), là độ dài nhánh dài nhất.

### Bài 3 — Cận dưới theo p

Một phép tính có \(W=120\), \(S=15\), chạy trên \(p=8\) bộ xử lý. Cận dưới cho \(T_p\) là bao nhiêu?

**Đáp án:**

\[
T_p\ge\max(120/8,15)=15.
\]

### Bài 4 — Mức song song trung bình

Với \(W=120\), \(S=15\), mức song song trung bình là bao nhiêu?

**Đáp án:**

\[
W/S=120/15=8.
\]

### Bài 5 — Speedup tối đa

Nếu \(W=120\), \(S=15\), số bộ xử lý \(p=32\), speedup lý tưởng bị chặn trên bởi bao nhiêu?

**Đáp án:**

\[
Speedup\le\min(32,120/15)=8.
\]

### Bài 6 — Cây giảm

Tính tổng 16 phần tử bằng cây giảm cân bằng, mỗi phép cộng có chi phí đơn vị. Work và span là bao nhiêu?

**Đáp án:**

\[
W=16-1=15,\qquad S=\log_2 16=4.
\]

### Bài 7 — Chuỗi phụ thuộc

Một chuỗi có 50 thao tác đơn vị, mỗi thao tác cần kết quả thao tác trước. Tính \(W,S\) và mức song song trung bình.

**Đáp án:**

\[
W=50,\quad S=50,\quad W/S=1.
\]

### Bài 8 — Vòng lặp độc lập

Có \(n\) tác vụ độc lập, mỗi tác vụ tốn \(c\). Hãy viết work và span.

**Đáp án:**

\[
W=nc,\qquad S=c.
\]

### Bài 9 — Đệ quy song song

Một thuật toán chia bài toán thành hai nửa độc lập, xử lý song song rồi kết hợp với span \(g(n)\). Hãy viết hệ thức span nếu hai nửa cùng kích thước.

**Đáp án:**

\[
S(n)=S(n/2)+g(n).
\]

### Bài 10 — Đệ quy tuần tự

Nếu hai bài toán con phải chạy tuần tự, hệ thức span thay đổi thế nào?

**Đáp án:**

\[
S(n)=2S(n/2)+g(n).
\]

### Bài 11 — Phụ thuộc bị bỏ sót

Nếu một thao tác đọc dữ liệu do thao tác khác ghi nhưng DAG không có cạnh phụ thuộc, điều gì có thể xảy ra?

**Đáp án:** Lịch có thể chạy hai thao tác đồng thời, gây đọc dữ liệu chưa sẵn sàng hoặc race condition, làm kết quả sai.

### Bài 12 — Diễn giải định lý Brent

Một phép tính có work \(W\), span \(S\), chạy trên \(p\) bộ xử lý trong mô hình lý tưởng. Cận thời gian tham lam thường dùng là gì?

**Đáp án:**

\[
T_p=O(W/p+S).
\]

Cận này cần các giả định của mô hình DAG và không tự động bao gồm chi phí hệ thống thực tế.

## 22. Tiêu chí hoàn thành bài học

Bạn đã nắm được tổng công việc và span khi có thể:

- Lập DAG thể hiện chính xác các phụ thuộc của một phép tính.
- Tính \(W\) bằng cách cộng chi phí mọi thao tác.
- Tính \(S\) bằng đường đi có trọng số lớn nhất.
- Phân biệt số thao tác tổng cộng với chuỗi thao tác bắt buộc tuần tự.
- Chứng minh \(T_p\ge W/p\) và \(T_p\ge S\).
- Áp dụng cận \(T_p=O(W/p+S)\) trong mô hình lập lịch tham lam.
- Tính mức song song trung bình \(W/S\).
- Suy ra giới hạn speedup \(\min(p,W/S)\).
- Lập hệ thức work và span cho vòng lặp, cây giảm và thuật toán đệ quy.
- Nhận diện đánh đổi giữa giảm span và tăng work.
- Giải thích vì sao chi phí lập lịch, giao tiếp, đồng bộ và bộ nhớ làm thay đổi hiệu năng thực tế.

\(W\) cho biết thuật toán phải làm bao nhiêu việc; \(S\) cho biết chuỗi phụ thuộc dài nhất mà mọi lịch chạy đều phải tôn trọng. Phân tích cả hai giúp đánh giá đúng tiềm năng song song, đặt giới hạn thực tế cho speedup và xác định phần cấu trúc thuật toán cần cải thiện trước khi tăng số bộ xử lý.
