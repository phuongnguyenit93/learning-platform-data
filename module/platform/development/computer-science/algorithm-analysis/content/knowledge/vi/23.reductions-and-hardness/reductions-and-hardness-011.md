# Quy dẫn và độ khó

## Bài toán không quyết định được nằm ngoài câu hỏi chỉ tối ưu thời gian

Khi phân tích thuật toán, ta thường hỏi một chương trình có giải được bài toán trong thời gian \(O(n^2)\), \(O(n\log n)\) hay một giới hạn tài nguyên nào đó hay không. Nhưng trước khi hỏi thời gian chạy, cần trả lời một câu hỏi nền tảng hơn: **có tồn tại thuật toán luôn đưa ra câu trả lời đúng và kết thúc trên mọi đầu vào hợp lệ hay không?**

Một bài toán quyết định được (decidable) là bài toán có một thuật toán luôn dừng và trả lời đúng cho mọi đầu vào. Nếu không tồn tại thuật toán như vậy, bài toán là không quyết định được (undecidable). Trong trường hợp đó, không thể giải quyết vấn đề bằng cách tìm một thuật toán nhanh hơn: ngay cả khi cho phép thời gian chạy không giới hạn nhưng vẫn yêu cầu thuật toán phải kết thúc trên mọi đầu vào, thuật toán tổng quát vẫn không tồn tại.

Bài toán dừng (Halting Problem) là ví dụ kinh điển. Nó hỏi liệu một chương trình có kết thúc khi chạy trên một đầu vào đã cho hay không. Không có thuật toán tổng quát nào trả lời chính xác câu hỏi này cho mọi chương trình và mọi đầu vào. Kết quả này không chỉ là một cận dưới thời gian; nó là giới hạn về khả năng tính toán.

Bài học thuộc chương **Quy dẫn và độ khó** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Phân biệt tính quyết định được với độ phức tạp giúp xác định đúng câu hỏi cần giải: có thuật toán tổng quát hay không, nếu có thì cần bao nhiêu tài nguyên, và nếu không thì có thể giới hạn phạm vi hoặc dùng bảo đảm gần đúng nào.

Sau bài học, người học có thể:

- Mô hình hóa một bài toán quyết định bằng ngôn ngữ hình thức.
- Phân biệt thuật toán quyết định (decider) với bộ nhận biết (recognizer).
- Giải thích thế nào là quyết định được và không quyết định được.
- Phát biểu bài toán dừng và hiểu vì sao nó không quyết định được.
- Theo dõi chứng minh đường chéo bằng cách giả sử có bộ quyết định rồi xây dựng chương trình mâu thuẫn.
- Phân biệt không quyết định được với bài toán có thời gian chạy rất lớn.
- Hiểu khái niệm nhận biết được, đồng nhận biết được và bán quyết định được.
- Dùng quy dẫn many-one để chứng minh tính không quyết định được.
- Đặt đúng chiều quy dẫn khi chuyển tính không quyết định được từ bài toán này sang bài toán khác.
- Phát biểu ý nghĩa của định lý Rice và phân biệt tính chất ngữ nghĩa với tính chất cú pháp.
- Nhận diện những phiên bản giới hạn có thể quyết định được.
- Giải thích cách giới hạn miền đầu vào hoặc dùng phân tích tĩnh để xử lý bài toán thực tế.
- Trình bày kết luận về tính quyết định được trước khi bàn về độ phức tạp thời gian.

## 1. Bài toán quyết định và ngôn ngữ hình thức

Một bài toán quyết định chỉ yêu cầu câu trả lời thuộc một trong hai khả năng, thường được gọi là YES và NO. Để mô tả chính xác, ta mã hóa mỗi đầu vào thành một chuỗi hữu hạn trên bảng chữ cái hữu hạn \(\Sigma\).

Tập các chuỗi có câu trả lời YES được gọi là ngôn ngữ của bài toán:

\[
L\subseteq\Sigma^*
\]

Với một đầu vào \(x\), câu hỏi là:

\[
x\in L\;?
\]

Nếu \(x\in L\), câu trả lời là YES. Nếu \(x\notin L\), câu trả lời là NO.

### 1.1. Ví dụ bài toán quyết định

Một số ví dụ:

- **Đường đi:** trong đồ thị G và hai đỉnh s, t, có đường đi từ s đến t không?
- **Tính chẵn:** số nguyên n có phải số chẵn không?
- **SAT:** công thức Boolean có phép gán làm nó đúng không?
- **Vertex Cover:** đồ thị G có vertex cover kích thước không quá k không?
- **Bài toán dừng:** chương trình P có kết thúc trên đầu vào w không?

Bài toán tối ưu thường có thể chuyển thành một họ bài toán quyết định. Ví dụ, thay vì hỏi vertex cover nhỏ nhất có kích thước bao nhiêu, ta hỏi có vertex cover kích thước không quá k hay không.

### 1.2. Tại sao dùng ngôn ngữ?

Ngôn ngữ cho phép phát biểu tính quyết định được mà không phụ thuộc cách giao diện hiển thị câu trả lời. Một thuật toán giải bài toán quyết định tương ứng với một thủ tục phân loại chuỗi:

- Chấp nhận nếu chuỗi thuộc L.
- Từ chối nếu chuỗi không thuộc L.

Ta có thể dùng máy Turing làm mô hình toán học chuẩn để định nghĩa thuật toán tổng quát. Các mô hình tính toán thông dụng như máy tính có bộ nhớ hữu hạn trên mỗi thời điểm, chương trình thông thường hoặc máy trừu tượng tương đương về khả năng tính toán khi chúng có thể mô phỏng lẫn nhau trong các điều kiện thích hợp.

### 1.3. Mã hóa đầu vào phải hữu hạn và có thể xử lý

Một chương trình, máy Turing hoặc đồ thị phải có cách mã hóa thành chuỗi hữu hạn. Ký hiệu \(\langle M,w\rangle\) thường biểu diễn mã hóa của máy M cùng đầu vào w.

Một định nghĩa bài toán cần làm rõ:

- Cách biểu diễn đầu vào.
- Chuỗi nào được xem là mã hóa hợp lệ.
- Điều kiện để câu trả lời là YES.
- Hành vi mong đợi trên đầu vào không hợp lệ.

Trong các chứng minh về bài toán dừng, ta xét những mã hóa hợp lệ của máy và đầu vào. Có thể quy ước mọi chuỗi không hợp lệ được từ chối; điều này không làm thay đổi kết quả không quyết định được của bài toán trên các mã hóa hợp lệ.

## 2. Thuật toán quyết định được là gì?

Một thuật toán quyết định (decider) cho ngôn ngữ L là một chương trình hoặc máy tính toán thỏa cả ba điều kiện:

1. Nhận một chuỗi đầu vào hữu hạn x.
2. Kết thúc sau hữu hạn bước trên mọi đầu vào hợp lệ.
3. Trả lời YES khi và chỉ khi \(x\in L\), và NO khi và chỉ khi \(x\notin L\).

Nếu tồn tại decider như vậy, L là ngôn ngữ quyết định được. Nếu không tồn tại, L là không quyết định được.

### 2.1. Hai yêu cầu độc lập: đúng và luôn dừng

Một chương trình có thể cho câu trả lời đúng trên mọi lần nó kết thúc nhưng vẫn không phải decider nếu có đầu vào khiến nó chạy mãi.

Ví dụ, thuật toán sau nhận một chương trình P và đầu vào w:

    simulate(P, w)
    if P halts:
        return YES

Nếu P kết thúc, thuật toán trả YES. Nếu P không kết thúc, chương trình mô phỏng cũng chạy mãi. Nó không trả NO trong trường hợp đó. Vì vậy đây chưa phải thuật toán quyết định bài toán dừng.

Một decider phải có cách kết thúc cả khi câu trả lời là NO. Đó chính là điểm khó của bài toán dừng.

### 2.2. Định nghĩa bằng máy Turing

Một máy Turing quyết định L nếu:

- Trên mọi \(x\in L\), máy dừng ở trạng thái chấp nhận.
- Trên mọi \(x\notin L\), máy dừng ở trạng thái từ chối.

Máy không được chạy vô hạn trên bất kỳ đầu vào nào.

Có thể mô tả bằng hàm kết quả:

\[
D(x)=
\begin{cases}
1,&x\in L\\
0,&x\notin L
\end{cases}
\]

Điều quan trọng là D phải tính được hàm này và dừng trên mọi x.

### 2.3. Ví dụ quyết định được

Bài toán kiểm tra một số nguyên không âm có chia hết cho 3 hay không là quyết định được. Ta đọc biểu diễn số, tính phần dư khi chia cho 3 và trả YES hoặc NO. Số bước hữu hạn vì đầu vào có độ dài hữu hạn.

Bài toán kiểm tra đồ thị hữu hạn có đường đi từ s đến t cũng quyết định được. Duyệt đồ thị bằng BFS hoặc DFS, sau khi mỗi đỉnh được thăm nhiều nhất một lần, thuật toán kết thúc và trả lời chính xác.

Hai ví dụ này không chỉ có thuật toán đúng; chúng còn có một cận thời gian hữu hạn theo kích thước đầu vào.

## 3. Bộ nhận biết và bán quyết định

Không phải mọi chương trình có ích đều phải trả lời YES và NO bằng cách kết thúc. Trong lý thuyết tính toán, bộ nhận biết (recognizer) cho L có hành vi:

- Nếu \(x\in L\), nó phải kết thúc và chấp nhận.
- Nếu \(x\notin L\), nó có thể từ chối hoặc chạy mãi.

Một ngôn ngữ có recognizer được gọi là nhận biết được (recognizable), đệ quy liệt kê được (recursively enumerable, RE) hoặc bán quyết định được.

### 3.1. Vì sao gọi là bán quyết định?

Với đầu vào thuộc L, recognizer xác nhận YES sau hữu hạn bước. Với đầu vào không thuộc L, nó có thể không bao giờ đưa ra câu trả lời.

Do đó, recognizer có thể xác nhận thành viên của ngôn ngữ, nhưng không nhất thiết xác nhận được trường hợp không thuộc ngôn ngữ.

### 3.2. Ví dụ với bài toán dừng

Ta có thể nhận biết ngôn ngữ:

\[
HALT_{TM}=
\{\langle M,w\rangle\mid
M\text{ dừng trên }w\}
\]

bằng cách mô phỏng M trên w:

    RECOGNIZE-HALT(M, w):
        simulate M on w
        if simulation halts:
            accept

Nếu M dừng, bộ nhận biết sẽ thấy sự kiện đó và chấp nhận. Nếu M chạy mãi, bộ nhận biết cũng chạy mãi.

Vì vậy HALT_TM nhận biết được, mặc dù không quyết định được.

### 3.3. Đồng nhận biết được

Ngôn ngữ L được gọi là đồng nhận biết được (co-recognizable) nếu phần bù của nó:

\[
\overline{L}=\Sigma^*\setminus L
\]

là nhận biết được.

Một recognizer cho phần bù có thể xác nhận rằng x không thuộc L. Nếu cả L và phần bù của L đều nhận biết được, ta có thể chạy hai recognizer xen kẽ:

- Chạy một bước của recognizer L.
- Chạy một bước của recognizer phần bù.
- Tiếp tục luân phiên.

Vì mỗi x thuộc đúng một trong hai tập, một trong hai recognizer cuối cùng sẽ chấp nhận. Ta dừng và trả lời tương ứng. Do đó:

\[
\boxed{
L\text{ quyết định được}
\iff
L\text{ và }\overline L
\text{ đều nhận biết được}
}
\]

Đây là một đặc trưng quan trọng của các ngôn ngữ quyết định được.

### 3.4. Phân biệt ba loại

| Loại ngôn ngữ | Nếu x thuộc L | Nếu x không thuộc L |
|---|---|---|
| Quyết định được | Dừng và chấp nhận | Dừng và từ chối |
| Nhận biết được | Dừng và chấp nhận | Có thể từ chối hoặc chạy mãi |
| Đồng nhận biết được | Có thể từ chối hoặc chạy mãi | Dừng và xác nhận không thuộc L |

Một ngôn ngữ vừa nhận biết được vừa đồng nhận biết được thì quyết định được.

## 4. Bài toán dừng

Bài toán dừng hỏi: cho một chương trình hoặc máy Turing M và một đầu vào w, liệu M có dừng khi chạy trên w hay không?

Ngôn ngữ tương ứng:

\[
HALT_{TM}=
\{\langle M,w\rangle:
M\text{ dừng trên }w\}
\]

Câu hỏi này có vẻ tự nhiên và cụ thể. Ta có thể mô phỏng M trên w để quan sát nó. Nhưng nếu M không dừng, mô phỏng có thể chạy mãi. Không có giới hạn thời gian chung nào đủ để kết luận rằng M sẽ không bao giờ dừng.

### 4.1. Một số trường hợp có thể trả lời

Có thể trả lời YES cho nhiều đầu vào bằng mô phỏng: nếu chương trình kết thúc sau 100 bước, ta biết nó dừng.

Có thể trả lời NO cho các trường hợp mà ta chứng minh được chương trình lặp vô hạn, chẳng hạn một vòng lặp với điều kiện luôn đúng và không có lệnh thoát.

Nhưng không có một thủ tục tổng quát luôn tìm ra câu trả lời đúng cho mọi chương trình tùy ý và mọi đầu vào.

### 4.2. Không quyết định được không có nghĩa là không thể giải bất kỳ trường hợp nào

Nhiều chương trình cụ thể có thể được phân tích và xác định có dừng hay không. Kết quả không quyết định được nói rằng không tồn tại một thuật toán duy nhất giải chính xác mọi trường hợp trong mô hình tổng quát.

Một số lớp chương trình bị giới hạn có thể có bài toán dừng quyết định được. Ví dụ, nếu chương trình là một máy trạng thái hữu hạn xác định với số trạng thái hữu hạn và không có bộ nhớ không giới hạn, ta có thể phát hiện việc lặp trạng thái và xác định nó có dừng hay không.

## 5. Chứng minh bài toán dừng không quyết định được

Ta chứng minh bằng phản chứng và lập luận đường chéo. Ý tưởng là giả sử tồn tại một chương trình H có thể quyết định việc dừng của mọi chương trình, rồi xây dựng một chương trình D cố tình hành xử ngược với câu trả lời mà H đưa ra khi được hỏi về chính nó.

### 5.1. Giả sử có bộ quyết định H

Giả sử tồn tại một thuật toán H nhận mã hóa của chương trình M và đầu vào w:

\[
H(\langle M,w\rangle)=
\begin{cases}
YES,&M\text{ dừng trên }w\\
NO,&M\text{ không dừng trên }w
\end{cases}
\]

Vì H được giả định là decider, nó phải:

- Trả lời đúng.
- Kết thúc trên mọi cặp mã hóa hợp lệ \(\langle M,w\rangle\).

Ta sẽ dùng H để xây dựng chương trình D.

### 5.2. Xây dựng chương trình D

D nhận mã hóa của một chương trình M làm đầu vào. Nó gọi H để hỏi M có dừng khi chạy trên chính mã hóa M hay không.

    D(M):
        answer = H(M, M)

        if answer == YES:
            loop forever
        else:
            halt

Nghĩa là:

- Nếu H nói M dừng trên M, D chạy vô hạn.
- Nếu H nói M không dừng trên M, D kết thúc.

D là chương trình hợp lệ nếu H tồn tại, vì D chỉ gọi H rồi thực hiện một trong hai hành động đơn giản.

### 5.3. Chạy D trên chính mã hóa của D

Xét đầu vào \(\langle D\rangle\). Có hai khả năng.

**Trường hợp 1: H trả lời YES.**

H nói rằng D dừng khi chạy trên \(\langle D\rangle\). Nhưng theo định nghĩa của D, khi H trả lời YES, D chạy vô hạn.

Vậy H trả lời sai.

**Trường hợp 2: H trả lời NO.**

H nói rằng D không dừng khi chạy trên \(\langle D\rangle\). Nhưng theo định nghĩa của D, khi H trả lời NO, D kết thúc.

Vậy H cũng trả lời sai.

Trong cả hai trường hợp, H không thể đúng.

### 5.4. Kết luận

Giả định tồn tại H dẫn đến mâu thuẫn. Do đó không có decider tổng quát cho bài toán dừng:

\[
\boxed{HALT_{TM}\text{ không quyết định được}}
\]

Lập luận không phụ thuộc vào việc H chạy nhanh hay chậm. Nó bác bỏ sự tồn tại của bất kỳ thuật toán luôn dừng và luôn đúng nào cho toàn bộ bài toán.

### 5.5. Trực giác đường chéo

D được tạo ra để làm ngược lại dự đoán của H trên đầu vào tự tham chiếu. Nếu H dự đoán D dừng, D không dừng; nếu H dự đoán D không dừng, D lại dừng.

Đây là dạng lập luận đường chéo: xây dựng một đối tượng nằm ngoài khả năng phân loại nhất quán của bộ phân loại giả định.

Sự tự tham chiếu được thực hiện thông qua mã hóa chương trình thành dữ liệu. Máy tính có thể nhận mã nguồn hoặc mô tả của một chương trình làm đầu vào, nên việc một chương trình xử lý mô tả của chính nó là hợp lệ trong mô hình tính toán.

## 6. Vì sao tăng thời gian chạy không giải quyết được bài toán dừng?

Với bài toán quyết định được, ta có thể nghiên cứu hàm thời gian \(T(n)\), cận trên, cận dưới và các lớp như P hay EXPTIME. Nhưng với bài toán không quyết định được, vấn đề xuất hiện trước khi có thể đặt một cận thời gian hữu hạn cho một decider tổng quát.

### 6.1. Thời gian rất lớn vẫn khác không quyết định được

Một thuật toán có thể chạy:

\[
2^n,\quad 2^{2^n},\quad n!
\]

bước và vẫn là thuật toán quyết định được, miễn là nó kết thúc trên mọi đầu vào với cận hữu hạn theo từng đầu vào.

Ngược lại, thuật toán có thể chạy vô hạn trên một số đầu vào. Nếu không có cách tổng quát để xác định khi nào nó sẽ kết thúc và khi nào không, bài toán có thể không quyết định được.

Không nên dùng cụm “quá chậm” để mô tả bài toán không quyết định được. Chậm là vấn đề tài nguyên; không quyết định được là không tồn tại thuật toán tổng quát đáp ứng yêu cầu.

### 6.2. Cận thời gian hữu hạn giả định có thuật toán kết thúc

Một tuyên bố như “bài toán có thuật toán chạy trong \(O(2^n)\)” đã bao hàm việc thuật toán kết thúc trên mọi đầu vào có kích thước n.

Nếu bài toán không quyết định được, không thể có một thuật toán tổng quát với cận thời gian như vậy, dù cận có lớn đến đâu.

### 6.3. Không thể giải bằng phần cứng nhanh hơn

Tăng tốc CPU, thêm bộ nhớ, chạy song song hoặc dùng GPU có thể làm một thuật toán hiện có chạy nhanh hơn. Những cải tiến này không tạo ra decider cho bài toán vốn không quyết định được.

Giới hạn này áp dụng cho mọi mô hình tính toán tương đương Turing theo giả định chuẩn, chứ không chỉ là hạn chế của một ngôn ngữ lập trình hay một loại máy cụ thể.

## 7. Quy dẫn để chứng minh tính không quyết định được

Một chứng minh không quyết định được thường bắt đầu từ một bài toán đã biết là không quyết định được, rồi biến đổi đầu vào của nó thành đầu vào của bài toán cần xét.

Quy dẫn many-one (many-one reduction) từ ngôn ngữ A sang ngôn ngữ B là một hàm tính được \(f\) sao cho:

\[
\boxed{
x\in A\iff f(x)\in B
}
\]

Hàm f phải được tính bằng thuật toán luôn kết thúc. Nó biến mỗi đầu vào của A thành một đầu vào của B và bảo toàn câu trả lời YES/NO.

Ký hiệu:

\[
A\le_m B
\]

### 7.1. Hệ quả quan trọng

Nếu \(A\le_m B\) và B quyết định được, thì A cũng quyết định được:

1. Nhận đầu vào x của A.
2. Tính y=f(x).
3. Chạy decider của B trên y.
4. Trả lại câu trả lời đó.

Do đó, lấy phản đảo:

\[
\boxed{
A\le_m B
\text{ và A không quyết định được}
\implies
B\text{ không quyết định được}
}
\]

Đây là hướng quy dẫn cần nhớ khi chứng minh bài toán đích B không quyết định được.

### 7.2. Chiều quy dẫn rất quan trọng

Muốn chứng minh B khó hoặc không quyết định được, ta thường quy dẫn một bài toán A đã biết khó sang B:

\[
A\longrightarrow B
\]

Nếu quy dẫn ngược:

\[
B\longrightarrow A
\]

thì việc A không quyết định được không tự động cho biết B không quyết định được. B có thể dễ hơn A.

Quy tắc: **bài toán đã biết khó phải quy dẫn vào bài toán cần chứng minh khó**.

### 7.3. Quy dẫn không phải chỉ là ví dụ tương tự

Một phép quy dẫn cần chỉ rõ:

- Đầu vào x của A được biến thành f(x) như thế nào.
- f có tính được và luôn kết thúc không.
- Vì sao x là YES khi và chỉ khi f(x) là YES.
- Nếu B có decider, cách dùng nó để quyết định A.

Chỉ nói hai bài toán “có vẻ tương tự” hoặc “cùng khó” không phải là chứng minh quy dẫn.

## 8. Ví dụ quy dẫn từ bài toán dừng

Xét bài toán:

\[
ACCEPT_{TM}=
\{\langle M,w\rangle:
M\text{ chấp nhận }w\}
\]

Ta muốn chứng minh ACCEPT_TM không quyết định được. Có thể quy dẫn từ HALT_TM.

### 8.1. Xây dựng máy mới

Với một cặp \(\langle M,w\rangle\), tạo máy \(M'\) hoạt động trên đầu vào bất kỳ z như sau:

    M'(z):
        simulate M on w

        if M halts:
            accept

Nếu M dừng trên w, M' sẽ chấp nhận z. Nếu M không dừng trên w, M' chạy mãi và không chấp nhận z.

Chọn một chuỗi cố định z0. Khi đó:

\[
\langle M,w\rangle\in HALT_{TM}
\iff
\langle M',z_0\rangle\in ACCEPT_{TM}
\]

Việc tạo mô tả M' từ M và w là một phép biến đổi hữu hạn, có thể tính được.

### 8.2. Kết luận từ quy dẫn

Nếu ACCEPT_TM quyết định được, ta có thể:

1. Nhận \(\langle M,w\rangle\).
2. Tạo \(\langle M',z_0\rangle\).
3. Chạy decider của ACCEPT_TM.
4. Dùng câu trả lời để quyết định HALT_TM.

Điều này mâu thuẫn với việc HALT_TM không quyết định được. Vì vậy ACCEPT_TM không quyết định được.

### 8.3. Ý nghĩa

Ta không cần chứng minh lại đường chéo cho mọi bài toán mới. Một khi có một bài toán gốc không quyết định được, quy dẫn đúng chiều cho phép truyền tính không quyết định được sang các bài toán khác.

## 9. Định lý Rice: nhiều tính chất ngữ nghĩa của chương trình là không quyết định được

Định lý Rice là một kết quả mạnh về giới hạn của việc phân tích chương trình.

Phát biểu trực giác: mọi tính chất không tầm thường chỉ phụ thuộc vào hàm mà chương trình tính được, chứ không phụ thuộc cách chương trình được viết, đều không quyết định được đối với chương trình tổng quát.

### 9.1. Tính chất ngữ nghĩa

Tính chất ngữ nghĩa (semantic property) nói về hành vi hoặc ý nghĩa tính toán của chương trình, ví dụ:

- Chương trình có kết thúc trên mọi đầu vào không?
- Chương trình có trả về 0 trên ít nhất một đầu vào không?
- Ngôn ngữ mà máy nhận biết có rỗng không?
- Hai chương trình có tính cùng một hàm không?
- Chương trình có chấp nhận một chuỗi nào đó không?

Hai chương trình có thể có mã nguồn rất khác nhau nhưng tính cùng một hàm. Tính chất ngữ nghĩa không thay đổi nếu thay một chương trình bằng chương trình khác tính cùng hàm.

### 9.2. Tính chất không tầm thường

Một tính chất là không tầm thường nếu:

- Có ít nhất một chương trình có tính chất đó.
- Có ít nhất một chương trình không có tính chất đó.

Ví dụ, “chương trình tính hàm hằng 0” là không tầm thường: có chương trình thỏa và có chương trình không thỏa.

Tính chất “mọi chương trình đều có mã hóa hữu hạn” không phải tính chất không tầm thường trong lớp chương trình đang xét, vì mọi chương trình hợp lệ đều có mô tả hữu hạn.

### 9.3. Phát biểu định lý Rice

Cho P là một tập các hàm tính được từng phần. Nếu P không rỗng và không chứa tất cả các hàm tính được từng phần, thì bài toán quyết định liệu một máy Turing tùy ý có tính một hàm thuộc P hay không là không quyết định được.

Một cách diễn đạt khác: mọi tính chất ngữ nghĩa không tầm thường của các hàm tính được bởi chương trình tổng quát đều không quyết định được.

Định lý không nói mọi câu hỏi về mã nguồn đều không quyết định được. Nó nói về các tính chất ngữ nghĩa không tầm thường của hàm được tính.

### 9.4. Ví dụ áp dụng

| Câu hỏi về chương trình | Loại câu hỏi | Kết quả tổng quát |
|---|---|---|
| Chương trình có tính hàm hằng 0 không? | Ngữ nghĩa, không tầm thường | Không quyết định được |
| Chương trình có tính cùng hàm với chương trình Q không? | Ngữ nghĩa | Không quyết định được nói chung |
| Ngôn ngữ chương trình nhận biết có rỗng không? | Ngữ nghĩa | Không quyết định được |
| Chương trình có đúng 12 trạng thái không? | Cú pháp/cấu trúc | Quyết định được bằng cách đọc mã hóa |
| Mã nguồn có chứa chuỗi while không? | Cú pháp | Quyết định được bằng tìm kiếm chuỗi |

### 9.5. Vì sao Rice không áp dụng cho mọi thuộc tính cú pháp?

Một thuộc tính cú pháp có thể được xác định chỉ bằng cách nhìn vào cách mã hóa chương trình, không cần chạy chương trình.

Ví dụ, đếm số trạng thái trong mô tả máy Turing là một phép tính hữu hạn. Tìm xem mã nguồn có chứa tên hàm cụ thể cũng là thao tác trên chuỗi.

Ngược lại, hỏi chương trình có bao giờ gọi một hàm trong lúc chạy hay không có thể là câu hỏi ngữ nghĩa, tùy định nghĩa. Không thể phân loại chỉ dựa vào tên của thuộc tính; phải xác định nó phụ thuộc vào cú pháp hay vào hành vi tính toán.

## 10. Những bài toán chương trình thường không quyết định được

Nhiều câu hỏi quen thuộc trong phát triển phần mềm có phiên bản tổng quát không quyết định được.

### 10.1. Kiểm tra chương trình có dừng trên mọi đầu vào

Câu hỏi:

> Cho chương trình P, liệu P có kết thúc với mọi đầu vào hợp lệ không?

Đây là một tính chất ngữ nghĩa không tầm thường của chương trình. Theo định lý Rice, không có bộ quyết định tổng quát.

### 10.2. Kiểm tra chương trình có bao giờ xuất ra một giá trị nhất định

Ví dụ:

> Cho P, liệu có đầu vào nào khiến P in ra chuỗi SUCCESS không?

Đây là một câu hỏi về hành vi thực thi. Trong mô hình tổng quát, nó có thể mã hóa bài toán chấp nhận hoặc bài toán dừng và không quyết định được.

### 10.3. Tương đương chương trình

Câu hỏi:

> Hai chương trình P và Q có tạo cùng hành vi trên mọi đầu vào không?

Với các chương trình tổng quát, bài toán tương đương ngữ nghĩa không quyết định được. Một chương trình có thể mô phỏng chương trình kia, và việc xác định mọi hành vi của chúng giống nhau có thể mã hóa bài toán dừng.

### 10.4. Phân tích lỗi và xác minh chương trình

Các câu hỏi như “chương trình có bao giờ truy cập ngoài mảng không?”, “có thể xảy ra deadlock không?” hoặc “mọi đường chạy có giữ bất biến không?” có thể không quyết định được nếu ngôn ngữ và mô hình thực thi đủ tổng quát.

Điều này không có nghĩa mọi trường hợp cụ thể đều không thể kiểm tra. Một số lớp chương trình, mô hình hữu hạn hoặc thuộc tính bị giới hạn có thể phân tích chính xác.

## 11. Giới hạn của phân tích tĩnh và các phương pháp thực tế

Nếu một tính chất tổng quát không quyết định được, công cụ phân tích không thể vừa luôn kết thúc, vừa luôn chính xác, vừa giải được mọi chương trình trong lớp đó. Các công cụ thực tế phải chọn một điểm đánh đổi.

### 11.1. Phân tích tĩnh bảo thủ

Một công cụ có thể báo “có thể xảy ra lỗi” ngay cả khi chương trình thực tế không thể đi vào trạng thái lỗi. Đây là dương tính giả (false positive).

Hoặc công cụ có thể chỉ báo lỗi khi tìm được một đường thực thi cụ thể, nhưng bỏ sót một số lỗi. Đây là âm tính giả (false negative).

Muốn bảo đảm không bỏ sót lỗi, công cụ có thể chấp nhận báo thêm một số cảnh báo không thực sự xảy ra. Muốn bảo đảm mọi cảnh báo đều là lỗi thật, công cụ có thể bỏ sót một số trường hợp.

### 11.2. Giới hạn ngôn ngữ hoặc mô hình

Có thể làm bài toán quyết định được bằng cách giới hạn:

- Ngôn ngữ lập trình không có vòng lặp tùy ý hoặc đệ quy không giới hạn.
- Miền giá trị của biến có kích thước hữu hạn.
- Số trạng thái của hệ thống bị chặn.
- Độ sâu gọi hàm bị giới hạn.
- Độ dài đầu vào bị chặn.
- Số bước mô phỏng bị giới hạn.

Khi miền trạng thái hữu hạn, có thể duyệt mọi trạng thái hoặc phát hiện chu trình. Đổi lại, mô hình có thể không mô tả đầy đủ chương trình thực tế.

### 11.3. Bounded model checking

Một phương pháp thực tế là chỉ tìm lỗi trong các đường chạy có độ dài không vượt quá B bước. Bài toán hữu hạn này thường quyết định được bằng cách mã hóa các bước chuyển thành công thức SAT/SMT hoặc duyệt trạng thái.

Nếu không tìm thấy lỗi trong B bước, ta chỉ kết luận rằng không có lỗi trong phạm vi đã kiểm tra. Không thể suy ra chương trình không có lỗi ở mọi độ dài nếu chưa có chứng minh bổ sung.

### 11.4. Kiểm thử

Kiểm thử chạy chương trình trên một tập đầu vào. Nó có thể tìm ra phản ví dụ, nhưng không chứng minh được tính đúng đắn trên mọi đầu vào nếu miền đầu vào vô hạn và không có cấu trúc đặc biệt.

Kiểm thử là phương pháp thực nghiệm hữu ích; nó không thay thế một decider tổng quát cho thuộc tính không quyết định được.

### 11.5. Chứng minh hình thức

Một chứng minh hình thức có thể xác nhận một chương trình cụ thể thỏa đặc tả nếu ta xây dựng được chứng minh và hệ thống suy luận phù hợp. Kết quả không mâu thuẫn với định lý không quyết định được: định lý nói không có thuật toán tự động tổng quát giải mọi trường hợp, chứ không cấm con người hoặc công cụ xác minh các trường hợp cụ thể có chứng minh.

## 12. Các phiên bản giới hạn có thể quyết định được

Một bài toán tổng quát không quyết định được vẫn có thể có phiên bản giới hạn quyết định được.

### 12.1. Bài toán dừng có giới hạn số bước

Cho M, w và số nguyên B, hỏi M có dừng trong không quá B bước trên w không?

Ta mô phỏng M tối đa B bước:

- Nếu M dừng trong khoảng đó, trả YES.
- Nếu không, trả NO cho câu hỏi “dừng trong B bước”.

Thuật toán luôn kết thúc vì B hữu hạn.

Lưu ý: NO ở đây chỉ có nghĩa là không dừng trong B bước. Nó không có nghĩa M sẽ không bao giờ dừng.

### 12.2. Máy trạng thái hữu hạn

Với máy có hữu hạn trạng thái và cấu hình, ta có thể mô phỏng từng bước và ghi lại cấu hình đã thấy. Nếu máy dừng thì nhận biết được; nếu một cấu hình lặp lại trong hệ thống xác định, từ đó máy sẽ lặp vô hạn và không dừng.

Vì số cấu hình hữu hạn, thuật toán kiểm tra luôn kết thúc. Kết quả này không áp dụng trực tiếp cho máy Turing có băng nhớ không giới hạn.

### 12.3. Miền đầu vào hữu hạn

Nếu chỉ cần quyết định hành vi của chương trình trên một tập hữu hạn đầu vào đã liệt kê, có thể kiểm tra từng đầu vào. Nhưng kết luận chỉ áp dụng cho tập hữu hạn đó.

### 12.4. Độ sâu hoặc tài nguyên bị chặn

Nếu chương trình bị giới hạn số bước, bộ nhớ hoặc độ sâu đệ quy, trạng thái có thể trở thành hữu hạn và bài toán kiểm tra có thể quyết định được. Cần phân biệt giới hạn được mã hóa bằng số nguyên nhỏ với một giới hạn không có cận tổng quát.

## 13. Tính quyết định được và các lớp độ phức tạp

Các lớp độ phức tạp thường phân loại bài toán quyết định được theo lượng tài nguyên cần thiết. Chúng không bao gồm mọi bài toán có thể mô tả.

### 13.1. P và NP nằm trong các bài toán quyết định được

P gồm các ngôn ngữ quyết định được bằng máy Turing tất định trong thời gian đa thức theo độ dài đầu vào.

NP gồm các ngôn ngữ mà câu trả lời YES có chứng cứ kiểm tra được trong thời gian đa thức, tương đương với máy Turing không tất định chạy trong thời gian đa thức.

Mỗi ngôn ngữ trong P hoặc NP đều quyết định được. Bài toán không quyết định được không thể thuộc P hoặc NP theo các định nghĩa chuẩn này.

### 13.2. Có thể quyết định được nhưng không nằm trong P

Một bài toán có thể quyết định được nhưng cần thời gian lớn hơn đa thức, chẳng hạn một thuật toán vét cạn hữu hạn với thời gian mũ. Nó vẫn là bài toán có thuật toán tổng quát.

Vì vậy, ba khái niệm cần phân biệt:

- **Không quyết định được:** không tồn tại decider tổng quát.
- **Quyết định được nhưng khó:** có decider, nhưng tài nguyên có thể tăng rất nhanh.
- **Quyết định được hiệu quả:** có decider với giới hạn tài nguyên được xem là khả thi, chẳng hạn thời gian đa thức.

### 13.3. Không phải mọi ngôn ngữ đều quyết định được

Có vô hạn ngôn ngữ trên một bảng chữ cái hữu hạn, nhưng chỉ có đếm được các chương trình hữu hạn. Vì vậy có nhiều ngôn ngữ không thể được quyết định bởi bất kỳ chương trình nào.

Lập luận đếm này cho thấy sự tồn tại của ngôn ngữ không quyết định được. Bài toán dừng cho một ví dụ cụ thể, có cấu trúc và có chứng minh đường chéo rõ ràng.

## 14. Không quyết định được khác với không thể dự đoán chính xác trong thực tế

Kết quả lý thuyết cần được diễn giải cẩn thận.

- Một bài toán không quyết định được có thể có nhiều trường hợp dễ.
- Một công cụ thực tế có thể giải được nhiều trường hợp nhờ cấu trúc đầu vào.
- Một thuật toán heuristic có thể đưa ra dự đoán hữu ích mà không có bảo đảm đúng tuyệt đối.
- Một bộ kiểm tra giới hạn có thể tìm lỗi trong phạm vi hữu hạn.
- Một bộ phân tích có thể đưa ra câu trả lời “không biết” hoặc cảnh báo bảo thủ.

Điều bị loại trừ là một thuật toán duy nhất luôn kết thúc và trả lời chính xác mọi trường hợp của bài toán tổng quát.

### 14.1. Kết quả “không biết” là hợp lệ trong công cụ thực tế

Một công cụ phân tích có thể trả về ba trạng thái:

- Đã chứng minh an toàn.
- Đã tìm thấy lỗi.
- Chưa đủ thông tin để kết luận.

Cách thiết kế này không phải decider cho thuộc tính gốc nếu trạng thái thứ ba xuất hiện, nhưng có thể rất hữu ích trong quy trình phát triển.

### 14.2. Tối ưu hóa trong miền giới hạn

Nếu hệ thống chỉ chạy những chương trình thuộc một miền được xác định rõ, ta có thể tận dụng giới hạn đó để xây dựng phân tích chính xác. Ví dụ, chương trình xử lý dữ liệu có kích thước tối đa cố định có thể được kiểm tra bằng cách liệt kê các trạng thái, dù cách làm đó có thể tốn nhiều tài nguyên.

Cần nêu rõ miền giới hạn và không mở rộng kết luận ra ngoài miền đó.

## 15. Quy trình nhận diện và chứng minh một bài toán không quyết định được

Khi gặp một câu hỏi mới về khả năng tính toán, có thể làm theo quy trình:

1. **Định nghĩa bài toán.** Xác định đầu vào, đầu ra YES/NO và cách mã hóa.
2. **Xác định yêu cầu kết thúc.** Bài toán có yêu cầu câu trả lời cho mọi đầu vào không?
3. **Tìm bài toán chuẩn.** Kiểm tra xem có thể bắt đầu từ HALT_TM, ACCEPT_TM hoặc một bài toán không quyết định được đã biết hay không.
4. **Chọn phép quy dẫn.** Thường dùng many-one reduction có hàm biến đổi tính được.
5. **Chọn chiều đúng.** Quy dẫn bài toán đã biết không quyết định được vào bài toán cần chứng minh.
6. **Xây dựng phép biến đổi.** Từ đầu vào x của A, tạo f(x) của B.
7. **Chứng minh hai chiều.** Chứng minh \(x\in A\iff f(x)\in B\).
8. **Giả sử bài toán đích quyết định được.** Kết hợp bộ quyết định với f để xây dựng decider cho A.
9. **Dẫn đến mâu thuẫn.** Vì A không quyết định được, giả định về decider của B sai.
10. **Nêu chính xác phạm vi.** Kết quả áp dụng cho mô hình và lớp đầu vào đã mô tả.
11. **Tìm phiên bản giới hạn.** Nếu ứng dụng cần công cụ, xem xét giới hạn số bước, miền trạng thái hoặc cấu trúc đầu vào.
12. **Chỉ sau đó phân tích tài nguyên.** Nếu phiên bản đang xét quyết định được, mới hỏi thời gian và bộ nhớ cần thiết.

### 15.1. Khung chứng minh quy dẫn

Một chứng minh có thể trình bày theo mẫu:

> Ta biết bài toán A không quyết định được. Giả sử B quyết định được. Với mỗi đầu vào x của A, xây dựng bằng một phép biến đổi tính được f(x) sao cho:
>
> \[
> x\in A\iff f(x)\in B.
> \]
>
> Khi đó, thuật toán quyết định B kết hợp với phép tính f sẽ quyết định A: trên đầu vào x, tính f(x), chạy decider của B và trả lời tương ứng. Điều này mâu thuẫn với việc A không quyết định được. Vậy B không quyết định được.

Điểm cần chứng minh kỹ nhất thường là f tính được và quan hệ tương đương hai chiều.

## 16. Bài tập tự kiểm tra

### Bài 1: Định nghĩa decider

Một chương trình trả lời đúng trên mọi đầu vào mà nó kết thúc, nhưng có thể chạy mãi trên một số đầu vào. Nó có phải decider không?

**Đáp án:**

Không. Decider phải kết thúc trên mọi đầu vào hợp lệ và trả lời đúng cả YES lẫn NO.

### Bài 2: Recognizer

Recognizer của L phải làm gì khi đầu vào thuộc L?

**Đáp án:**

Nó phải kết thúc và chấp nhận. Với đầu vào không thuộc L, nó có thể từ chối hoặc chạy mãi.

### Bài 3: Phần bù

Nếu L và phần bù của L đều nhận biết được, ta có thể kết luận gì?

**Đáp án:**

L quyết định được. Chạy xen kẽ hai recognizer; một trong hai sẽ chấp nhận trên mọi đầu vào.

### Bài 4: Bài toán dừng

Bài toán dừng hỏi điều gì?

**Đáp án:**

Cho chương trình M và đầu vào w, xác định M có kết thúc khi chạy trên w hay không.

### Bài 5: Chứng minh đường chéo

Trong chứng minh bài toán dừng, chương trình D làm gì khi H nói D sẽ dừng trên chính nó?

**Đáp án:**

D chạy vô hạn, tức làm ngược lại dự đoán của H.

### Bài 6: Trường hợp còn lại

Nếu H nói D không dừng trên chính nó thì D làm gì?

**Đáp án:**

D kết thúc. H lại dự đoán sai.

### Bài 7: Tính không quyết định được

Tại sao bài toán dừng không thể được giải bằng cách cho máy tính thêm thời gian?

**Đáp án:**

Vì không tồn tại decider tổng quát luôn kết thúc và đúng trên mọi đầu vào. Tăng tài nguyên không tạo ra thuật toán như vậy.

### Bài 8: Chiều quy dẫn

Muốn chứng minh B không quyết định được từ bài toán A đã biết không quyết định được, nên chứng minh chiều nào?

**Đáp án:**

Chứng minh \(A\le_m B\), tức quy dẫn A vào B.

### Bài 9: Hệ quả của quy dẫn

Nếu \(A\le_m B\) và B quyết định được, điều gì xảy ra?

**Đáp án:**

Ta có thể tính phép biến đổi rồi dùng decider của B để quyết định A. Vì vậy A cũng quyết định được.

### Bài 10: Rice

Định lý Rice áp dụng cho loại tính chất nào?

**Đáp án:**

Các tính chất ngữ nghĩa không tầm thường của hàm tính được từng phần do chương trình tổng quát tính ra.

### Bài 11: Tính chất cú pháp

Câu hỏi “mã nguồn có chứa từ khóa while không?” có bị định lý Rice loại trừ không?

**Đáp án:**

Không. Đây là tính chất cú pháp, có thể quyết định bằng cách đọc và tìm chuỗi trong mã nguồn.

### Bài 12: Giới hạn số bước

Câu hỏi “M có dừng trong B bước không?” có quyết định được không?

**Đáp án:**

Có. Mô phỏng tối đa B bước rồi trả lời. NO chỉ có nghĩa không dừng trong B bước, không có nghĩa không bao giờ dừng.

### Bài 13: Máy hữu hạn

Vì sao bài toán dừng của một hệ thống có số cấu hình hữu hạn có thể quyết định được?

**Đáp án:**

Ta mô phỏng và ghi nhớ cấu hình. Nếu máy dừng thì phát hiện được; nếu một cấu hình lặp lại trong hệ thống xác định thì máy sẽ lặp vô hạn. Vì số cấu hình hữu hạn, quá trình kiểm tra kết thúc.

### Bài 14: Phân biệt độ khó

Một bài toán có thuật toán chạy \(O(2^n)\) có phải không quyết định được không?

**Đáp án:**

Không. Nếu thuật toán kết thúc trên mọi đầu vào với cận đó, bài toán vẫn quyết định được, dù có thể rất tốn thời gian.

### Bài 15: Phân tích tĩnh

Một công cụ báo “có thể có lỗi” dù đường chạy đó không thực sự xảy ra được gọi là gì?

**Đáp án:**

Đó là dương tính giả (false positive). Công cụ có thể dùng phân tích bảo thủ để tránh bỏ sót lỗi.

### Bài 16: Kết luận đúng phạm vi

Nếu công cụ kiểm tra mọi đầu vào có độ dài không quá 20 và không tìm thấy lỗi, ta có thể kết luận chương trình an toàn với mọi đầu vào không?

**Đáp án:**

Không. Kết luận chỉ áp dụng cho miền đã kiểm tra, trừ khi có thêm một chứng minh cho mọi độ dài.

## 17. Kết luận về bài toán không quyết định được

Tính quyết định được là câu hỏi về sự tồn tại của một thuật toán luôn kết thúc và trả lời đúng trên mọi đầu vào hợp lệ. Đây là điều kiện nền tảng trước khi phân tích thời gian hoặc bộ nhớ. Một thuật toán chạy rất chậm nhưng luôn kết thúc vẫn giải một bài toán quyết định được; một bài toán không quyết định được thì không có decider tổng quát, bất kể ta cho phép thời gian dài đến đâu.

Bài toán dừng chứng minh giới hạn này bằng lập luận đường chéo: giả sử có bộ quyết định H, xây dựng chương trình D làm ngược lại dự đoán của H khi D nhận chính mã hóa của mình. Mâu thuẫn cho thấy H không thể tồn tại. Bài toán dừng vẫn nhận biết được vì ta có thể mô phỏng và chấp nhận khi chương trình kết thúc, nhưng không thể luôn xác nhận trường hợp không kết thúc.

Quy dẫn many-one truyền tính không quyết định được từ bài toán đã biết sang bài toán đích khi phép biến đổi tính được và bảo toàn câu trả lời. Định lý Rice cho thấy nhiều câu hỏi ngữ nghĩa không tầm thường về chương trình tổng quát cũng không quyết định được. Trong thực tế, ta có thể giới hạn miền đầu vào, giới hạn số bước, dùng phân tích bảo thủ, kiểm thử hoặc chứng minh cho từng chương trình cụ thể. Những cách này hữu ích nhưng không biến bài toán tổng quát thành quyết định được.

Trước khi tối ưu một thuật toán, hãy xác định liệu bài toán tổng quát có thể được quyết định hay không. Nếu có, tiếp tục phân tích độ phức tạp và tài nguyên. Nếu không, hãy nêu rõ giới hạn, chọn một phiên bản hữu hạn hoặc một mức bảo đảm phù hợp với yêu cầu ứng dụng.
