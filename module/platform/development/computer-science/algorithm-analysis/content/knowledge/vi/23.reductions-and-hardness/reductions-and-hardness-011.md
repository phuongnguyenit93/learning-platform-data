# Bài toán không quyết định được nằm ngoài câu hỏi chỉ tối ưu thời gian

Phân tích độ phức tạp thường hỏi một thuật toán cần bao nhiêu thời gian hoặc bộ nhớ khi kích thước đầu vào tăng. Nhưng trước khi tối ưu tài nguyên, ta phải biết liệu có thuật toán giải đúng bài toán cho mọi đầu vào hợp lệ hay không. Một bài toán **không quyết định được** (*undecidable*) là bài toán không có thuật toán luôn dừng và trả lời đúng trên mọi đầu vào. Với loại bài toán này, câu hỏi “làm sao giảm thời gian chạy?” chưa phải câu hỏi thích hợp: không tồn tại thuật toán tổng quát đáp ứng yêu cầu đúng và luôn kết thúc để ta tối ưu.

Bài học này phân biệt khả quyết (*decidability*) với độ phức tạp (*complexity*), định nghĩa bộ giải quyết và bộ nhận diện, chứng minh bài toán dừng (*Halting Problem*) là không quyết định được, rồi giới thiệu quy dẫn để chuyển tính không khả quyết từ bài toán này sang bài toán khác. Ta cũng xem xét bài toán chỉ bán khả quyết, định lý Rice và ý nghĩa thực tế đối với kiểm chứng chương trình.

## 1. Hai câu hỏi khác nhau: có thuật toán hay thuật toán nhanh?

Cho một bài toán quyết định, đầu vào là một chuỗi hữu hạn `x` và câu trả lời thuộc `{YES, NO}`. Có hai tầng câu hỏi:

1. **Khả quyết:** Có một thuật toán luôn dừng và trả lời đúng cho mọi đầu vào hợp lệ không?
2. **Độ phức tạp:** Nếu có thuật toán như vậy, cần bao nhiêu thời gian và bộ nhớ theo kích thước đầu vào?

Nếu bài toán khả quyết, ta có thể so sánh các thuật toán, tìm cận dưới và cận trên, rồi tối ưu thời gian hoặc bộ nhớ. Nếu bài toán không quyết định được, không có thuật toán tổng quát luôn dừng để thực hiện nhiệm vụ. Khi đó, không thể giải quyết vấn đề bằng cách chỉ tìm một thuật toán nhanh hơn.

| Câu hỏi | Kết quả có thể gặp | Ý nghĩa |
|---|---|---|
| Có thuật toán luôn dừng và đúng không? | Có | Bài toán khả quyết; tiếp tục phân tích tài nguyên |
| Có thuật toán luôn dừng và đúng không? | Không | Bài toán không quyết định được; không tồn tại bộ giải quyết tổng quát |
| Có thuật toán nhưng thời gian tăng rất nhanh? | Có thể | Bài toán vẫn khả quyết, nhưng có thể khó tính toán |
| Chưa tìm được thuật toán nhanh? | Chưa đủ kết luận | Có thể là thiếu hiểu biết hiện tại, chưa phải chứng minh bất khả quyết |

Không được nhầm “chưa biết cách giải” với “đã chứng minh không thể có thuật toán”. Khả quyết là một tính chất toán học của bài toán, không phải đánh giá cảm tính về độ khó.

## 2. Mô hình tính toán và bài toán quyết định

Để phát biểu chính xác về khả quyết, ta cần một mô hình tính toán. Mô hình chuẩn là máy Turing (*Turing machine*), có một bộ điều khiển hữu hạn, băng lưu trữ và đầu đọc/ghi di chuyển theo các quy tắc hữu hạn.

Một thuật toán được mô hình hóa bằng máy Turing hoặc một mô hình tương đương về khả năng tính toán như chương trình thông thường trên máy tính lý tưởng với bộ nhớ không giới hạn. Các mô hình này có thể khác nhau về hằng số hoặc chi phí tài nguyên, nhưng có cùng khái niệm tính được (*computability*) trong phạm vi thông dụng.

Một bài toán quyết định có thể được biểu diễn bằng ngôn ngữ `L`, là tập các chuỗi mã hóa những đầu vào có câu trả lời YES:

\[
L\subseteq\Sigma^*.
\]

Với đầu vào `x`:

- Nếu `x∈L`, câu trả lời là YES.
- Nếu `x∉L`, câu trả lời là NO.

Ví dụ, bài toán kiểm tra một số nguyên có chẵn hay không có thể được biểu diễn bằng tập các mã hóa số chẵn. Bài toán này có thuật toán luôn dừng: đọc biểu diễn số và kiểm tra bit cuối trong hệ nhị phân.

## 3. Bộ giải quyết (decider)

Một máy Turing `M` là **bộ giải quyết** (*decider*) cho ngôn ngữ `L` nếu:

- Với mọi `x∈L`, `M` dừng và chấp nhận `x`.
- Với mọi `x∉L`, `M` dừng và từ chối `x`.

Điểm quan trọng là máy phải dừng trên **mọi** đầu vào. Máy không được chạy mãi trên một đầu vào NO.

Nếu tồn tại một bộ giải quyết cho `L`, ta nói `L` là khả quyết (*decidable*, hay recursive). Khi đó bài toán có một thuật toán tổng quát trả lời YES/NO đúng và luôn kết thúc.

Ví dụ: kiểm tra một chuỗi nhị phân có số lượng bit `1` là chẵn hay không. Thuật toán quét chuỗi, duy trì một bit trạng thái chẵn/lẻ, rồi trả lời. Nó luôn đọc hết chuỗi hữu hạn và dừng.

## 4. Bộ nhận diện (recognizer) và bán khả quyết

Một máy Turing `M` là **bộ nhận diện** (*recognizer*) cho `L` nếu:

- Với mọi `x∈L`, `M` dừng và chấp nhận `x`.
- Với `x∉L`, `M` có thể dừng và từ chối, hoặc chạy mãi.

Ngôn ngữ có bộ nhận diện được gọi là bán khả quyết (*semi-decidable*, *recognizable*, hay recursively enumerable).

Sự khác nhau:

| Đầu vào | Decider | Recognizer |
|---|---|---|
| `x∈L` | Dừng, YES | Dừng, YES |
| `x∉L` | Dừng, NO | Có thể dừng NO hoặc chạy mãi |

Vì mọi decider cũng là recognizer, mọi ngôn ngữ khả quyết đều bán khả quyết. Chiều ngược lại không đúng nói chung.

Một cách nhận diện trực giác là: với câu trả lời YES, ta có thể chờ cho đến khi máy chấp nhận. Nhưng nếu câu trả lời đúng là NO, máy có thể không bao giờ cho biết điều đó.

### 4.1. Quan hệ giữa một ngôn ngữ và phần bù

Một kết quả cơ bản:

\[
\boxed{L\text{ khả quyết}\iff L\text{ và }\overline L\text{ đều bán khả quyết}.}
\]

Chiều thuận hiển nhiên: một decider cho `L` cũng có thể đảo hai câu trả lời để nhận diện phần bù. Với chiều ngược lại, chạy song song hai recognizer: một nhận diện `L`, một nhận diện `\overline L`. Với mọi đầu vào, đúng một trong hai ngôn ngữ chứa đầu vào, nên một trong hai máy cuối cùng sẽ chấp nhận. Ta dừng và trả lời theo máy chấp nhận trước.

Kết quả này cho thấy recognizer chỉ giải quyết được phía YES. Nếu cũng nhận diện được phía NO, ta ghép hai phía thành decider.

## 5. Bài toán dừng (Halting Problem)

Bài toán dừng hỏi: cho một chương trình hoặc máy Turing `M` và đầu vào `w`, liệu `M` có dừng khi chạy trên `w` không?

Ngôn ngữ tương ứng:

\[
HALT_{TM}=\{\langle M,w\rangle\mid M\text{ dừng trên }w\}.
\]

Ký hiệu `⟨M,w⟩` là một mã hóa hữu hạn của mô tả máy `M` cùng đầu vào `w`. Câu hỏi là liệu tồn tại một chương trình `H` nhận mọi cặp mã hóa hợp lệ và luôn trả lời chính xác:

```text
HALTS(M, w):
    YES nếu M dừng trên w
    NO  nếu M chạy mãi trên w
```

Turing đã chứng minh không tồn tại bộ giải quyết như vậy. Ta có thể nhận diện trường hợp máy dừng bằng cách mô phỏng máy đó và chấp nhận khi mô phỏng dừng; nhưng nếu máy chạy mãi, mô phỏng cũng có thể chạy mãi. Vì vậy `HALT_TM` bán khả quyết nhưng không khả quyết.

## 6. Chứng minh bài toán dừng không quyết định được

Ta chứng minh bằng phản chứng. Giả sử tồn tại một bộ giải quyết `H(M,w)` luôn dừng và trả lời đúng liệu `M` có dừng trên `w` hay không.

Từ `H`, xây dựng một chương trình `D` nhận mô tả chương trình `P` và làm ngược lại dự đoán của `H` khi chạy `P` trên chính mô tả của nó:

```text
D(P):
    if H(P, encode(P)) == YES:
        loop forever
    else:
        halt
```

Vì `H` được giả định luôn dừng, `D` cũng có thể thực hiện bước gọi `H` rồi chọn một trong hai hành vi. Xét chạy `D` trên chính mã hóa của `D`, tức `D(encode(D))`.

Có hai trường hợp:

**Trường hợp 1: `H(D, encode(D)) = YES`.**

Theo lời `H`, `D` phải dừng trên mã hóa của chính nó. Nhưng định nghĩa của `D` nói rằng nếu `H` trả lời YES thì `D` chạy mãi. Mâu thuẫn.

**Trường hợp 2: `H(D, encode(D)) = NO`.**

Theo lời `H`, `D` không dừng trên mã hóa của chính nó. Nhưng định nghĩa của `D` nói rằng nếu `H` trả lời NO thì `D` dừng. Mâu thuẫn.

Cả hai câu trả lời đều dẫn đến mâu thuẫn. Vậy giả định tồn tại `H` là sai:

\[
\boxed{HALT_{TM}\text{ không khả quyết}.}
\]

Đây là chứng minh không tồn tại bất kỳ thuật toán tổng quát nào thỏa điều kiện, chứ không chỉ là chưa tìm thấy thuật toán đủ nhanh.

## 7. Bài toán dừng bán khả quyết

Mặc dù không thể quyết định bài toán dừng cho mọi cặp `(M,w)`, ta có thể nhận diện các trường hợp YES:

```text
RECOGNIZE-HALT(M, w):
    simulate M on w step by step
    if the simulation halts:
        accept
```

Nếu `M` dừng trên `w`, mô phỏng sẽ đến trạng thái dừng sau hữu hạn bước và recognizer chấp nhận. Nếu `M` không dừng, mô phỏng tiếp tục mãi.

Do đó:

- `HALT_TM` là bán khả quyết.
- Phần bù `\overline{HALT_TM}` không bán khả quyết.
- `HALT_TM` không khả quyết, vì nếu cả ngôn ngữ và phần bù đều bán khả quyết thì nó sẽ khả quyết.

Điều này giúp hiểu vì sao một công cụ có thể tìm được bằng chứng rằng chương trình dừng trong một số trường hợp, nhưng không thể luôn xác nhận rằng một chương trình bất kỳ sẽ không bao giờ dừng.

## 8. Khả quyết khác với khả tính toán trong thời gian thực tế

Một bài toán khả quyết có thể vẫn cần thời gian cực lớn. Ví dụ, một bài toán có thuật toán chạy trong thời gian `2^n` vẫn khả quyết nếu thuật toán dừng trên mọi đầu vào. Nó có thể không khả thi khi `n` tăng, nhưng về mặt lý thuyết vẫn có lời giải tổng quát.

Ngược lại, bài toán không khả quyết không có thuật toán tổng quát luôn dừng, bất kể ta có cho phép thời gian đa thức, mũ hay một hàm tăng rất nhanh nào khác.

| Tính chất | Khả quyết nhưng có thể khó | Không khả quyết |
|---|---|---|
| Có thuật toán luôn dừng? | Có | Không |
| Có thể nói về thời gian chạy của một decider? | Có | Không có decider tổng quát để đo |
| Tối ưu thuật toán có thể giúp gì? | Có thể giảm thời gian/bộ nhớ | Không khắc phục được bất khả quyết tổng quát |
| Ví dụ điển hình | Bài toán có thuật toán vét cạn hữu hạn | Bài toán dừng tổng quát |

Các lớp độ phức tạp như `P` và `NP` mô tả những ngôn ngữ quyết định có bộ giải quyết với giới hạn thời gian thích hợp. Một ngôn ngữ không khả quyết không thuộc `P` hoặc `NP` theo định nghĩa chuẩn, vì các máy trong những lớp đó phải dừng trong thời gian bị chặn trên mọi đầu vào.

## 9. Quy dẫn: chuyển một bài toán sang bài toán khác

Quy dẫn (*reduction*) là công cụ so sánh độ khó hoặc khả quyết giữa hai bài toán. Ý tưởng là biến một đầu vào của bài toán `A` thành một đầu vào của bài toán `B` sao cho lời giải cho `B` có thể dùng để giải `A`.

Với quy dẫn many-one tính được (*computable many-one reduction*), viết:

\[
A\le_m B
\]

nếu tồn tại hàm tính được `f` sao cho với mọi chuỗi `x`:

\[
\boxed{x\in A\iff f(x)\in B.}
\]

Hàm `f` phải được tính bởi một thuật toán luôn dừng. Nó chuyển đầu vào `x` của `A` thành đầu vào `f(x)` của `B` và bảo toàn câu trả lời YES/NO.

### 9.1. Hệ quả về khả quyết

Nếu `A≤m B` và `B` khả quyết thì `A` cũng khả quyết:

1. Nhận đầu vào `x` của `A`.
2. Tính `y=f(x)`; bước này luôn dừng.
3. Chạy decider của `B` trên `y`.
4. Trả lời giống câu trả lời của `B`.

Vì vậy, lấy phản đảo:

\[
\boxed{A\le_m B\text{ và }A\text{ không khả quyết}
\Rightarrow B\text{ không khả quyết}.}
\]

Đây là hướng quy dẫn quan trọng khi chứng minh một bài toán mới không khả quyết: quy dẫn một bài toán đã biết không khả quyết vào bài toán mới.

### 9.2. Cẩn thận với hướng quy dẫn

Nếu `A≤m B`, ta nói `A` quy dẫn được về `B`; `B` ít nhất đủ mạnh để giải `A`. Vì vậy:

- Muốn chứng minh `B` không khả quyết, thường bắt đầu từ `A` đã không khả quyết rồi chứng minh `A≤m B`.
- Không thể chỉ chứng minh `B≤m A` và kết luận `B` không khả quyết từ việc `A` không khả quyết.

Hướng quy dẫn là lỗi rất thường gặp. Hãy kiểm tra lại bằng câu hỏi: “Nếu có bộ giải quyết cho bài toán đích, tôi có thể dùng nó giải bài toán nguồn không?”

## 10. Ví dụ quy dẫn từ bài toán dừng

Xét bài toán `EMPTY_TM`: cho máy Turing `M`, hỏi ngôn ngữ mà `M` chấp nhận có rỗng không?

\[
EMPTY_{TM}=\{\langle M\rangle\mid L(M)=\varnothing\}.
\]

Ta sẽ dùng bài toán dừng để chứng minh `EMPTY_TM` không khả quyết. Với một cặp `(M,w)`, xây dựng máy `M'` như sau:

```text
M'(x):
    ignore x
    simulate M on w
    if M halts on w:
        accept x
```

Nếu `M` dừng trên `w`, `M'` chấp nhận mọi đầu vào, nên `L(M')=Σ*` và không rỗng. Nếu `M` không dừng trên `w`, `M'` không chấp nhận đầu vào nào, nên `L(M')=∅`.

Do đó:

\[
\langle M,w\rangle\in HALT_{TM}
\iff
\langle M'\rangle\notin EMPTY_{TM}.
\]

Để dùng quy dẫn many-one với câu trả lời cùng chiều, ta có thể xét ngôn ngữ `NONEMPTY_TM` gồm các máy chấp nhận ít nhất một chuỗi. Khi đó:

\[
HALT_{TM}\le_m NONEMPTY_{TM}.
\]

Vì `HALT_TM` không khả quyết, `NONEMPTY_TM` cũng không khả quyết. Tương tự, phần bù của một ngôn ngữ khả quyết phải khả quyết; vì vậy `EMPTY_TM` cũng không khả quyết.

Ví dụ này minh họa cách một mô phỏng được đóng gói vào một chương trình mới để chuyển câu hỏi dừng thành câu hỏi về ngôn ngữ mà chương trình chấp nhận.

## 11. Định lý Rice

Định lý Rice là một kết quả mạnh về các thuộc tính ngữ nghĩa của chương trình. Ở dạng thường dùng:

> Mọi thuộc tính không tầm thường về ngôn ngữ được một máy Turing nhận diện đều không quyết định được.

“Thuộc tính ngữ nghĩa” chỉ phụ thuộc vào ngôn ngữ `L(M)` mà máy nhận diện, không phụ thuộc vào cách máy được viết hoặc cấu trúc cú pháp của mã. “Không tầm thường” nghĩa là có ít nhất một máy có thuộc tính và ít nhất một máy không có thuộc tính.

Ví dụ về các câu hỏi ngữ nghĩa không thể có bộ giải quyết tổng quát:

- Máy có chấp nhận ít nhất một chuỗi nào không?
- Máy có chấp nhận mọi chuỗi không?
- Ngôn ngữ máy chấp nhận có hữu hạn không?
- Hai máy có chấp nhận cùng một ngôn ngữ không?

Các ví dụ này là những thuộc tính của hành vi được mô tả bởi máy, không chỉ là kiểm tra một chuỗi cú pháp cụ thể.

### 11.1. Những câu hỏi không thuộc phạm vi định lý Rice

Không phải mọi câu hỏi về chương trình đều là thuộc tính ngữ nghĩa không tầm thường. Ví dụ:

- “Mã nguồn có chứa từ khóa `while` không?” là câu hỏi cú pháp có thể kiểm tra bằng cách quét mã.
- “Tên tệp có kết thúc bằng `.py` không?” không phải thuộc tính ngôn ngữ được máy nhận diện.
- “Chương trình có dừng trên đầu vào cụ thể này trong 100 bước không?” có thể mô phỏng hữu hạn 100 bước để quyết định.

Định lý Rice không nói rằng mọi phân tích chương trình đều bất khả quyết. Nó áp dụng cho các thuộc tính ngữ nghĩa không tầm thường của ngôn ngữ được nhận diện.

## 12. Kiểm chứng chương trình trong thực tế

Bài toán dừng và định lý Rice giải thích một giới hạn cơ bản của công cụ phân tích tĩnh: không có công cụ tổng quát nào có thể trả lời chính xác mọi câu hỏi ngữ nghĩa không tầm thường về mọi chương trình tùy ý.

Điều này không có nghĩa các công cụ phân tích tĩnh vô ích. Chúng có thể:

- Phân tích một lớp chương trình bị giới hạn.
- Dùng quy tắc bảo thủ và trả về “không biết” khi thiếu thông tin.
- Chứng minh một số thuộc tính bằng invariant, kiểu dữ liệu hoặc trừu tượng hóa.
- Tìm lỗi bằng kiểm thử, fuzzing hoặc mô phỏng hữu hạn.
- Phát hiện một số trường hợp không an toàn nhưng không cam kết giải quyết mọi trường hợp.

Ví dụ, một công cụ kiểm tra vòng lặp có thể chứng minh vòng lặp dừng nếu tìm được hàm biến thiên nguyên không âm giảm nghiêm ngặt ở mỗi vòng. Nhưng nếu không tìm được chứng minh, điều đó không có nghĩa chương trình chắc chắn chạy mãi; có thể công cụ chưa đủ mạnh để suy ra tính dừng.

Trong thực tế, ta thường chọn giữa ba kiểu kết quả:

| Kết quả công cụ | Ý nghĩa |
|---|---|
| Đã chứng minh an toàn/đúng | Có chứng minh trong mô hình và giả định đã nêu |
| Đã tìm thấy phản ví dụ | Có đầu vào cụ thể cho thấy thuộc tính sai |
| Không xác định | Công cụ không thể kết luận; không đồng nghĩa đúng hoặc sai |

Giới hạn khả quyết giúp thiết kế giao diện công cụ trung thực: không hứa một câu trả lời chính xác cho mọi chương trình nếu điều đó bất khả thi về mặt lý thuyết.

## 13. Khả quyết của bài toán và tính đúng đắn của một chương trình cụ thể

Cần phân biệt hai phát biểu:

- “Bài toán tổng quát kiểm tra thuộc tính `P` cho mọi chương trình là không khả quyết.”
- “Chương trình cụ thể `Q` có thuộc tính `P` hay không.”

Phát biểu đầu nói về việc không có thuật toán giải mọi trường hợp. Nó không ngăn ta chứng minh một chương trình cụ thể có tính chất đó bằng phân tích thủ công, kiểm thử hữu hạn hoặc một bộ phân tích chuyên biệt.

Ví dụ, dù không thể có bộ giải quyết tổng quát cho mọi chương trình có dừng hay không, ta vẫn có thể chứng minh chương trình:

```text
for i = 1 to n:
    process(i)
```

sẽ kết thúc nếu `n` là số nguyên hữu hạn và vòng lặp tăng `i` đúng theo quy tắc. Ta cũng có thể chứng minh một vòng lặp cụ thể không dừng nếu tìm được trạng thái lặp lại và chứng minh trạng thái đó tiếp diễn mãi.

Không khả quyết của bài toán tổng quát không đồng nghĩa mọi trường hợp riêng lẻ đều không thể giải.

## 14. Vai trò của quy dẫn trong phân tích độ khó

Quy dẫn không chỉ dùng cho tính không khả quyết. Trong lý thuyết độ phức tạp, ta dùng các quy dẫn bảo toàn giới hạn tài nguyên để so sánh bài toán, chẳng hạn quy dẫn đa thức (*polynomial-time reduction*).

Với quy dẫn thời gian đa thức `A≤p B`, phép biến đổi đầu vào phải tính được trong thời gian đa thức và bảo toàn câu trả lời. Nếu `A` khó theo một lớp độ phức tạp và `A≤p B`, kết quả có thể cho thấy `B` cũng khó ít nhất tương ứng trong lớp đó.

Tuy nhiên, quy dẫn khả quyết và quy dẫn độ phức tạp có mục tiêu khác nhau:

| Quy dẫn | Điều kiện chính | Dùng để chứng minh |
|---|---|---|
| Many-one tính được | Hàm chuyển đổi luôn tính được và bảo toàn YES/NO | Khả quyết/không khả quyết |
| Quy dẫn đa thức | Hàm chuyển đổi tính được trong thời gian đa thức | Quan hệ độ khó như NP-hardness |

Một quy dẫn tính được có thể mất thời gian rất lớn nhưng vẫn đủ cho lập luận khả quyết. Khi phân tích độ phức tạp, ta cần kiểm soát thêm chi phí của phép biến đổi.

## 15. Những lỗi thường gặp

- **Nhầm không khả quyết với chạy chậm:** Không khả quyết nghĩa là không có decider tổng quát luôn dừng, không phải chỉ có thời gian chạy lớn.
- **Nhầm chưa biết thuật toán với đã chứng minh không có thuật toán:** Cần một chứng minh bất khả quyết, thường qua quy dẫn hoặc lập luận chéo.
- **Quên yêu cầu decider phải dừng trên mọi đầu vào:** Nếu máy có thể chạy mãi trên trường hợp NO, nó chỉ có thể là recognizer.
- **Cho rằng recognizer trả lời NO khi không chấp nhận:** Nó có thể không bao giờ dừng.
- **Quy dẫn sai chiều:** Để chứng minh `B` không khả quyết, hãy quy dẫn bài toán `A` đã không khả quyết vào `B`.
- **Không bảo toàn câu trả lời trong phép biến đổi:** Cần chứng minh `x∈A` khi và chỉ khi `f(x)∈B`.
- **Dùng một phép biến đổi không tính được:** Hàm quy dẫn phải có thể được tính bởi một thuật toán luôn dừng.
- **Nghĩ định lý Rice áp dụng cho mọi thuộc tính cú pháp:** Rice chỉ áp dụng cho thuộc tính ngữ nghĩa không tầm thường của ngôn ngữ được nhận diện.
- **Suy ra một chương trình cụ thể không thể phân tích:** Bất khả quyết tổng quát không ngăn chứng minh các trường hợp riêng.
- **Dùng cận thời gian để xử lý bài toán không khả quyết:** Cải thiện tốc độ không tạo ra một decider vốn không tồn tại.

## 16. Quy trình phân tích một tuyên bố khả quyết

Khi gặp một bài toán mới, hãy đặt các câu hỏi theo thứ tự:

1. Đầu vào và câu trả lời YES/NO được định nghĩa chính xác thế nào?
2. Mô hình tính toán nào được sử dụng?
3. Có thể mô tả một thuật toán luôn dừng và đúng trên mọi đầu vào không?
4. Nếu chỉ có thể nhận diện trường hợp YES, bài toán có phải bán khả quyết không?
5. Có thể nhận diện cả ngôn ngữ và phần bù để suy ra khả quyết không?
6. Có bài toán không khả quyết đã biết nào quy dẫn được vào bài toán mới không?
7. Phép quy dẫn có tính được và có bảo toàn câu trả lời không?
8. Nếu bài toán khả quyết, mới tiếp tục hỏi về thời gian, bộ nhớ và các cận độ phức tạp.
9. Nếu dùng định lý Rice, xác nhận thuộc tính là ngữ nghĩa và không tầm thường.
10. Phát biểu rõ kết quả nào đã được chứng minh và kết quả nào chỉ là giới hạn của công cụ hiện tại.

## 17. Kết luận

Khả quyết là câu hỏi liệu có thuật toán luôn dừng và trả lời đúng cho mọi đầu vào hay không. Độ phức tạp là câu hỏi về tài nguyên mà một thuật toán cần khi giải bài toán. Bài toán dừng chứng minh rằng có những câu hỏi không thể được giải bằng bất kỳ thuật toán tổng quát nào luôn kết thúc; việc tăng tốc phần cứng hoặc tối ưu mã không thể loại bỏ giới hạn đó.

Bộ nhận diện có thể xác nhận các trường hợp YES nhưng có thể chạy mãi trên trường hợp NO. Một ngôn ngữ khả quyết khi cả nó và phần bù đều bán khả quyết. Quy dẫn many-one tính được cho phép chuyển tính không khả quyết từ một bài toán đã biết sang bài toán mới, còn định lý Rice cho thấy nhiều thuộc tính ngữ nghĩa không tầm thường của chương trình là không khả quyết.

Khi một bài toán đã được chứng minh khả quyết, ta mới đặt câu hỏi tối ưu thời gian và bộ nhớ. Khi bài toán không khả quyết, cần thay đổi phạm vi hoặc giả định, giới hạn lớp chương trình, chấp nhận kết quả không xác định, hoặc tìm một đặc tả yếu hơn có thể giải được.
