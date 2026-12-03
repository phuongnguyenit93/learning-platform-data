# Cận thời gian–không gian và các dạng đánh đổi

Một thuật toán có thể giảm thời gian chạy bằng cách dùng thêm bộ nhớ để lưu kết quả trung gian, bảng tra cứu hoặc chỉ mục. Ngược lại, khi giới hạn bộ nhớ, thuật toán có thể phải tính lại dữ liệu, đọc lại đầu vào hoặc thực hiện nhiều thao tác hơn. Quan hệ này được gọi là **đánh đổi thời gian–không gian** (time–space tradeoff).

Khi nghiên cứu cận dưới, câu hỏi quan trọng là: với một mô hình tính toán và một giới hạn bộ nhớ đã xác định, thuật toán buộc phải tốn ít nhất bao nhiêu thời gian? Hoặc nếu muốn hoàn thành trong một khoảng thời gian nhất định, cần tối thiểu bao nhiêu bộ nhớ? Không có một công thức tích \(T\cdot S\) áp dụng cho mọi bài toán. Quan hệ cụ thể phụ thuộc vào đầu vào, mô hình máy, cách tính bộ nhớ, yêu cầu đầu ra và cấu trúc của phép tính.

Bài học này xây dựng cách mô tả cận thời gian–không gian, trình bày các phương pháp chứng minh phổ biến và phân tích những đánh đổi thường gặp như lưu trữ với tính lại, tiền xử lý với truy vấn, bảng tra cứu với bộ nhớ, và bảng quy hoạch động đầy đủ với bộ nhớ cuộn.

## 1. Hai đại lượng cần phân tích

Gọi \(n\) là kích thước đầu vào. Với một thuật toán \(A\), ta thường xét:

- \(T_A(n)\): thời gian chạy, đo bằng số phép toán trong mô hình đã chọn.
- \(S_A(n)\): bộ nhớ phụ, đo bằng số bit, số từ máy hoặc số ô nhớ mà thuật toán cần ngoài đầu vào và đầu ra.

Ví dụ, nếu thuật toán dùng một mảng phụ có \(n\) số nguyên và một số biến điều khiển, ta có thể ghi \(S_A(n)=O(n)\) từ theo mô hình word-RAM, giả sử mỗi số nguyên chiếm một từ máy. Nếu đo chính xác theo bit và mỗi phần tử cần \(\Theta(\log U)\) bit, bộ nhớ có thể là \(\Theta(n\log U)\) bit.

Phải nêu rõ cách đếm:

- **Bộ nhớ đầu vào:** có được tính hay không?
- **Bộ nhớ đầu ra:** có được tính hay không?
- **Bộ nhớ phụ:** mảng tạm, stack đệ quy, bảng băm, chỉ mục và dữ liệu trung gian.
- **Đơn vị:** bit, byte, từ máy, số trang hoặc dung lượng I/O.
- **Mô hình thời gian:** phép toán số học, so sánh, truy cập bộ nhớ hay thao tác I/O.

Hai phân tích chỉ có thể so sánh trực tiếp khi các giả định và đơn vị tương thích.

## 2. Đánh đổi thời gian–không gian là gì?

Một thuật toán có thể dùng thêm bộ nhớ để giảm thời gian bằng cách:

- Lưu kết quả đã tính để tránh tính lại.
- Tạo bảng tra cứu hoặc chỉ mục để tìm dữ liệu nhanh.
- Lưu nhiều trạng thái trung gian để tiếp tục tính toán.
- Giữ bản sao dữ liệu để truy cập thuận tiện hơn.

Nếu bộ nhớ bị giới hạn, thuật toán có thể phải:

- Tính lại giá trị đã bỏ khỏi bộ nhớ.
- Quét lại đầu vào thay vì tra bảng.
- Chia dữ liệu thành khối nhỏ và xử lý nhiều lượt.
- Dùng cấu trúc dữ liệu nén, khiến truy cập hoặc giải mã tốn thêm thời gian.

Ta có thể biểu diễn các phương án bằng cặp:

\[
(T(n),S(n))
\]

Một phương án \(A\) **trội hơn** phương án \(B\) nếu \(A\) không dùng nhiều thời gian hơn và không dùng nhiều bộ nhớ hơn, đồng thời tốt hơn nghiêm ngặt ở ít nhất một đại lượng. Những phương án không bị phương án khác trội thường tạo thành biên Pareto của bài toán.

Không phải mọi thuật toán đều có một đường cong đánh đổi đơn giản. Có bài toán cho phép giảm bộ nhớ mà không làm thay đổi bậc thời gian; có bài toán cần tăng thời gian đáng kể khi bộ nhớ giảm; cũng có bài toán bị cận dưới thời gian chi phối dù cấp thêm bộ nhớ.

## 3. Cận dưới phụ thuộc mô hình tính toán

Một phát biểu cận dưới phải nêu mô hình mà nó áp dụng. Chẳng hạn:

- **Mô hình so sánh:** thuật toán chỉ học quan hệ thứ tự giữa các khóa thông qua phép so sánh.
- **Word-RAM:** từ máy có \(w\) bit và một số phép toán trên từ được xem là chi phí hằng số.
- **Mô hình streaming:** đầu vào đi qua theo luồng; thuật toán có ít bộ nhớ làm việc và thường không thể quay lại phần đã đọc.
- **Mô hình I/O ngoài bộ nhớ:** chi phí chủ yếu là số lần truyền khối dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ.
- **Mô hình mạch hoặc branching program:** phép tính được biểu diễn thành cấu trúc trạng thái, nút hoặc phép chuyển.

Một cận dưới trong mô hình so sánh không tự động áp dụng cho word-RAM. Ví dụ, sắp xếp bằng so sánh có cận \(\Omega(n\log n)\), nhưng Counting Sort có thể chạy \(O(n+k)\) khi khóa là số nguyên trong miền nhỏ kích thước \(k\), vì thuật toán khai thác trực tiếp giá trị khóa thay vì chỉ so sánh thứ tự.

## 4. Không có định luật tích thời gian–không gian chung

Ta thường gặp các biểu thức như:

\[
T(n)S(n)=\Omega(f(n))
\]

hoặc:

\[
T(n)\geq f(n,S(n))
\]

Đây là dạng phát biểu có thể xuất hiện trong một số bài toán và mô hình cụ thể. Tuy nhiên, không thể mặc định mọi thuật toán đều thỏa một cận tích như \(T(n)S(n)=\Omega(n^2)\).

Lý do là hai bài toán có thể có cấu trúc thông tin rất khác nhau. Một thuật toán có thể giữ kết quả trung gian trong bộ nhớ; thuật toán khác có thể tính từng phần độc lập; một bài toán có thể có bảng tra cứu ngắn, trong khi bài toán khác cần phân biệt rất nhiều đầu vào. Vì vậy, phải chứng minh quan hệ thời gian–không gian cho đúng bài toán và mô hình.

Khi đọc một định lý time–space tradeoff, cần kiểm tra:

1. Đầu vào có được đọc lại không?
2. Đầu vào và đầu ra có được tính vào không gian không?
3. Thuật toán là tất định hay ngẫu nhiên?
4. Cận áp dụng cho worst-case, average-case hay xác suất thành công?
5. Một từ nhớ chứa bao nhiêu bit?
6. Phép toán nào được tính là một bước?

Nếu thiếu các giả định này, một công thức cận dưới có thể bị áp dụng sai ngữ cảnh.

## 5. Chứng minh cận không gian bằng đếm trạng thái

Một phương pháp cơ bản là đếm số trường hợp mà thuật toán phải phân biệt.

Giả sử một cấu trúc dữ liệu phải biểu diễn chính xác một tập con gồm \(n\) khóa phân biệt lấy từ vũ trụ có \(U\) khóa. Số tập con có thể có là:

\[
\binom Un
\]

Nếu cấu trúc dữ liệu dùng \(S\) bit, nó có nhiều nhất \(2^S\) trạng thái khác nhau. Để phân biệt chính xác mọi tập con, số trạng thái phải ít nhất bằng số tập con:

\[
2^S\geq\binom Un
\]

Lấy logarit cơ số 2:

\[
\boxed{S\geq\log_2\binom Un}
\]

Đây là cận dưới thông tin cho cấu trúc dữ liệu tất định, chính xác, trong mô hình mà truy vấn chỉ có thể dựa vào trạng thái đã lưu và không còn truy cập biểu diễn đầu vào ban đầu. Nếu cho phép sai số xác suất hoặc có thêm nguồn thông tin khác, cần phân tích mô hình tương ứng.

Khi \(n\) nhỏ hơn đáng kể so với \(U\), cận này có bậc xấp xỉ:

\[
S=\Omega\left(n\log\frac Un\right)\text{ bit}
\]

Ý nghĩa: nếu hệ thống phải hỗ trợ membership chính xác cho mọi tập con có \(n\) khóa, nó cần đủ số trạng thái để mã hóa được tập đã lưu. Không thể dùng ít bit hơn cận thông tin này mà vẫn phân biệt chính xác mọi trường hợp.

Đây là cận về không gian biểu diễn. Nó chưa tự động cho biết thời gian truy vấn tối thiểu; muốn có cận thời gian cần phân tích thêm số bước hoặc số lần truy cập trạng thái.

## 6. Ví dụ đánh đổi trong bài toán membership

Cho vũ trụ khóa \(\{0,1,\ldots,U-1\}\) và tập \(S\) có \(n\) khóa. Truy vấn membership hỏi một khóa \(x\) có thuộc \(S\) hay không.

Có một số cách biểu diễn:

| Cách biểu diễn | Không gian điển hình | Thời gian truy vấn điển hình |
|---|---:|---:|
| Bit vector trực tiếp | \(U\) bit | \(O(1)\) |
| Mảng đã sắp xếp | \(O(n\log U)\) bit | \(O(\log n)\) phép so sánh |
| Bảng băm | \(O(n)\) từ, tùy cách lưu và hệ số tải | Kỳ vọng \(O(1)\) với giả định băm phù hợp |

Bit vector dùng một bit cho mỗi khóa trong vũ trụ. Khi chèn khóa \(x\), đặt bit thứ \(x\) thành 1; truy vấn chỉ đọc bit đó. Cách này nhanh nhưng tốn không gian tỷ lệ với \(U\), kể cả khi tập chỉ chứa ít khóa.

Mảng đã sắp xếp chỉ lưu các khóa thực sự có trong tập. Truy vấn dùng tìm kiếm nhị phân, giảm số phép so sánh xuống \(O(\log n)\), nhưng cần duy trì thứ tự khi cập nhật.

Bảng băm thường dùng bộ nhớ tỷ lệ với số khóa và hỗ trợ truy vấn kỳ vọng hằng số dưới giả định về hàm băm, tải và mô hình truy vấn. Cận kỳ vọng không phải bảo đảm worst-case cho mọi cấu hình hoặc mọi đầu vào đối kháng.

Ví dụ này cho thấy bộ nhớ lớn có thể mua thời gian truy vấn nhỏ hơn. Tuy nhiên, cách lựa chọn phù hợp phụ thuộc tỷ lệ \(U/n\), tần suất truy vấn, chi phí cập nhật và giới hạn bộ nhớ.

## 7. Tiền xử lý nhiều để truy vấn nhanh

Một dạng đánh đổi phổ biến là dùng thời gian tiền xử lý và bộ nhớ để giảm chi phí của mỗi truy vấn.

Giả sử một tập dữ liệu cố định có \(n\) phần tử và hệ thống nhận \(q\) truy vấn:

- Quét tuyến tính cho mỗi truy vấn tốn \(O(n)\), tổng \(O(qn)\), bộ nhớ phụ có thể \(O(1)\).
- Sắp xếp hoặc lập chỉ mục một lần tốn \(O(n\log n)\) thời gian và \(O(n)\) không gian; mỗi truy vấn nhị phân tốn \(O(\log n)\), tổng \(O(n\log n+q\log n)\).
- Bảng băm có thể được dựng trong thời gian kỳ vọng \(O(n)\), dùng \(O(n)\) không gian và hỗ trợ truy vấn kỳ vọng \(O(1)\) theo các giả định phù hợp.

Khi \(q\) lớn, chi phí tiền xử lý được chia cho nhiều truy vấn và có thể đáng giá. Khi chỉ có một vài truy vấn hoặc dữ liệu thay đổi liên tục, chi phí xây và cập nhật chỉ mục có thể lớn hơn lợi ích.

Để so sánh công bằng, phải tính cả vòng đời dữ liệu:

\[
T_{\mathrm{total}}
=T_{\mathrm{build}}+q\cdot T_{\mathrm{query}}
+T_{\mathrm{update}}
\]

Không nên chỉ so sánh thời gian của một truy vấn đã có sẵn chỉ mục với một truy vấn quét dữ liệu chưa tiền xử lý.

## 8. Lưu kết quả hay tính lại: memoization và recomputation

Khi nhiều phần của thuật toán cần cùng một giá trị trung gian, có hai lựa chọn:

- **Lưu kết quả:** tính một lần, giữ lại trong bộ nhớ và tái sử dụng.
- **Tính lại:** bỏ kết quả để giảm bộ nhớ, sau đó thực hiện lại phép tính khi cần.

Memoization là ví dụ điển hình. Với Fibonacci:

\[
F(0)=0,\quad F(1)=1,\quad F(n)=F(n-1)+F(n-2)
\]

Đệ quy trực tiếp tính lặp lại nhiều giá trị và có thời gian tăng theo hàm mũ, trong khi memoization lưu các kết quả đã tính để giảm thời gian xuống \(O(n)\), dùng \(O(n)\) bộ nhớ cho bảng và stack.

Có thể tính Fibonacci bằng vòng lặp chỉ giữ hai giá trị gần nhất:

    function fibonacci(n):
        if n == 0:
            return 0

        previous = 0
        current = 1

        for i = 2 to n:
            next_value = previous + current
            previous = current
            current = next_value

        return current

Phiên bản vòng lặp vẫn dùng \(O(n)\) phép cộng nhưng chỉ cần \(O(1)\) số nguyên phụ trợ, tức \(O(1)\) từ trong mô hình word-RAM. Nếu đo bộ nhớ theo bit với số nguyên độ chính xác tùy ý, \(F(n)\) có \(\Theta(n)\) bit và phép cộng cũng không còn là thao tác chi phí hằng số. Ví dụ này cho thấy kết luận về thời gian và không gian phải gắn với đơn vị đo đã chọn.

Trong những bài toán có nhiều phụ thuộc chéo hoặc cần dùng lại một trạng thái ở nhiều nơi, giảm bộ nhớ có thể buộc thuật toán tính lại. Khi đó cần định lượng số lần tính lại thay vì giả định bộ nhớ có thể giảm miễn phí.

## 9. Bảng quy hoạch động đầy đủ và bộ nhớ cuộn

Xét bài toán tính khoảng cách chỉnh sửa (edit distance) giữa hai chuỗi độ dài \(m\) và \(n\). Quy hoạch động thường dùng bảng:

\[
D[i][j]=\text{chi phí biến đổi tiền tố độ dài }i
\text{ thành tiền tố độ dài }j
\]

Mỗi ô phụ thuộc vào các ô phía trên, bên trái và chéo trên trái. Bảng đầy đủ có:

\[
T(m,n)=O(mn),\qquad S(m,n)=O(mn)
\]

Nếu chỉ cần giá trị khoảng cách cuối cùng, mỗi hàng mới chỉ phụ thuộc hàng trước và ô bên trái vừa tính. Đặt chuỗi ngắn hơn theo chiều cột để số phần tử trong mỗi hàng là \(\min(m,n)+1\). Ta có thể giữ hai hàng:

\[
T(m,n)=O(mn),\qquad S(m,n)=O(\min(m,n))
\]

Mã giả phác thảo:

    previous = initialize_first_row(n)

    for i = 1 to m:
        current[0] = i

        for j = 1 to n:
            current[j] = min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + substitution_cost
            )

        swap(previous, current)

    return previous[n]

Ta vẫn tính cùng số ô theo bậc \(O(mn)\), nhưng không giữ toàn bộ lịch sử. Nếu cần khôi phục chuỗi thao tác chỉnh sửa, việc chỉ lưu hai hàng không đủ để lần ngược trực tiếp toàn bộ đường đi. Có thể lưu thêm quyết định, chia để trị hoặc tính lại một số phần; các lựa chọn này tạo ra những điểm khác nhau trên biên thời gian–không gian.

## 10. Lưu trạng thái trung gian hay tính lại trong đồ thị phụ thuộc

Một phép tính có thể được mô tả bằng đồ thị có hướng không chu trình (DAG). Mỗi đỉnh biểu diễn một giá trị trung gian; cạnh \(u\rightarrow v\) nghĩa là cần giá trị \(u\) để tính \(v\).

Trong mô hình trò chơi sỏi (pebble game), đặt một viên sỏi lên đỉnh tương ứng với việc giữ giá trị đó trong bộ nhớ. Muốn tính một đỉnh, các giá trị tiền nhiệm cần thiết phải có sỏi. Có thể bỏ sỏi để giải phóng bộ nhớ, nhưng nếu giá trị đó cần dùng lại thì có thể phải tính lại các tiền nhiệm.

Mô hình này diễn tả trực giác của đánh đổi:

- Nhiều viên sỏi hơn tương ứng với khả năng giữ nhiều kết quả trung gian hơn.
- Ít viên sỏi hơn buộc phải giải phóng trạng thái và có thể tính lại.
- Cấu trúc DAG quyết định số lần tính lại cần thiết.

Một cận thời gian–không gian có thể được chứng minh bằng cách chỉ ra rằng với tối đa \(S\) trạng thái được giữ cùng lúc, mọi lịch tính hợp lệ phải thực hiện ít nhất \(T\) bước. Kết quả cụ thể phụ thuộc DAG và quy tắc tính, không có một cận chung chỉ từ số đỉnh.

## 11. Checkpointing: giảm bộ nhớ bằng cách tính lại từng đoạn

Checkpointing lưu một số trạng thái tại các mốc thay vì lưu toàn bộ trạng thái trung gian. Khi cần một trạng thái đã bỏ, thuật toán chạy lại từ checkpoint gần nhất.

Ví dụ, trong một phép tính nhiều bước:

- Lưu mọi trạng thái có thể làm thời gian tính lại thấp, nhưng cần nhiều bộ nhớ.
- Chỉ lưu một vài checkpoint làm giảm bộ nhớ, nhưng có thể phải chạy lại nhiều bước.
- Chọn vị trí checkpoint là bài toán tối ưu giữa dung lượng lưu và số bước tính lại.

Kỹ thuật này xuất hiện trong mô phỏng, tính gradient ngược qua chuỗi phép toán và xử lý các luồng tính toán dài. Khi báo cáo, cần nêu số checkpoint, dung lượng mỗi checkpoint và số phép tính bổ sung; chỉ ghi “ít bộ nhớ hơn” chưa đủ để đánh giá.

## 12. Sắp xếp: cùng cận thời gian, khác bộ nhớ phụ

Trong mô hình so sánh, sắp xếp \(n\) khóa phân biệt cần ít nhất:

\[
\Omega(\log_2(n!))=\Omega(n\log n)
\]

phép so sánh trong worst-case. Cận này đến từ việc có \(n!\) thứ tự đầu vào cần phân biệt trong cây quyết định so sánh.

Hai thuật toán có thể đạt cùng bậc thời gian nhưng dùng bộ nhớ phụ khác nhau:

| Thuật toán | Worst-case time | Bộ nhớ phụ điển hình | Tính chất |
|---|---:|---:|---|
| Merge Sort | \(O(n\log n)\) | \(O(n)\) | Ổn định trong cách cài đặt chuẩn |
| Heap Sort | \(O(n\log n)\) | \(O(1)\) với sift-down lặp | Tại chỗ, không ổn định |

Ví dụ này cho thấy cận dưới thời gian không bắt buộc thuật toán phải dùng nhiều bộ nhớ. Có thể đạt thời gian tối ưu tiệm cận với bộ nhớ phụ hằng số nếu cấu trúc thuật toán phù hợp.

Counting Sort là trường hợp khác: với khóa nguyên thuộc miền \([0,k-1]\), thuật toán có thể chạy \(O(n+k)\) thời gian và dùng \(O(n+k)\) bộ nhớ. Nó không mâu thuẫn với cận \(\Omega(n\log n)\) của sắp xếp so sánh vì Counting Sort khai thác trực tiếp miền giá trị hữu hạn, không chỉ dùng phép so sánh.

## 13. Đọc cận dưới cùng với thuật toán đạt cận

Một cận dưới cho biết không thuật toán nào trong mô hình đã nêu có thể làm tốt hơn một ngưỡng nhất định. Một thuật toán cụ thể cho cận trên.

Nếu cận dưới và cận trên khớp nhau về bậc:

\[
T(n)=\Omega(f(n))
\quad\text{và}\quad
T(n)=O(f(n))
\]

thì:

\[
T(n)=\Theta(f(n))
\]

Đối với đánh đổi thời gian–không gian, cần xem cặp đại lượng:

\[
(T(n),S(n))
\]

Một cận không gian \(\Omega(g(n))\) không tự động suy ra cận thời gian. Một cận thời gian \(\Omega(f(n))\) cũng không tự động nói rằng cần \(\Omega(g(n))\) bộ nhớ. Muốn có quan hệ chung, chứng minh phải ràng buộc đồng thời hai đại lượng hoặc chứng minh thời gian tối thiểu phụ thuộc vào giới hạn không gian.

## 14. Các dạng đánh đổi thường gặp

| Dạng đánh đổi | Dùng thêm tài nguyên nào? | Mục tiêu |
|---|---|---|
| Tiền xử lý – truy vấn | Thời gian xây dựng và bộ nhớ chỉ mục | Giảm thời gian mỗi truy vấn |
| Memoization – tính lại | Bộ nhớ lưu trạng thái | Tránh tính lặp |
| Bảng đầy đủ – bộ nhớ cuộn | Bộ nhớ lưu lịch sử | Chỉ giữ trạng thái còn cần |
| Checkpointing – recomputation | Bộ nhớ checkpoint | Giảm dung lượng bằng cách chạy lại |
| Bit vector – danh sách thưa | Bộ nhớ theo vũ trụ hoặc theo số phần tử | Đổi thời gian membership |
| Sắp xếp tại chỗ – dùng mảng phụ | Bộ nhớ tạm | Đơn giản hóa thao tác hoặc cải thiện tính ổn định |
| Bộ nhớ trong – I/O theo khối | RAM và số lần truyền khối | Giảm truy cập thiết bị chậm |

Các dạng này không có cùng một công thức. Chúng là các cơ chế thiết kế khác nhau; cận dưới cần được chứng minh riêng theo bài toán và mô hình.

## 15. Đánh đổi trong mô hình I/O

Khi dữ liệu lớn hơn RAM, thời gian CPU có thể không còn là chi phí chính. Mô hình I/O thường xét:

- \(N\): số phần tử dữ liệu.
- \(M\): số phần tử có thể chứa trong bộ nhớ trong.
- \(B\): số phần tử truyền trong một khối I/O.

Chi phí được đo bằng số lần đọc hoặc ghi khối giữa bộ nhớ trong và thiết bị ngoài. Một thuật toán có thể dùng thêm RAM để gom dữ liệu, sắp xếp theo khối hoặc tạo chỉ mục, qua đó giảm số lượt I/O. Ngược lại, giới hạn RAM có thể khiến thuật toán phải quét hoặc hợp nhất dữ liệu qua nhiều lượt.

Khi so sánh hai thuật toán ngoài bộ nhớ, chỉ nêu \(O(n\log n)\) phép toán CPU là chưa đủ. Cần báo riêng số lần I/O, dung lượng RAM và kích thước khối. Một thuật toán ít phép toán hơn vẫn có thể chậm hơn nếu tạo nhiều truy cập đĩa ngẫu nhiên.

## 16. Cách chứng minh cận thời gian–không gian

Một số kỹ thuật thường dùng:

### Đếm trạng thái

Chứng minh thuật toán cần phân biệt ít nhất \(M\) trường hợp. Nếu mỗi trạng thái dùng \(S\) bit, số trạng thái không vượt \(2^S\), nên:

\[
S\geq\log_2 M
\]

Phương pháp này thường cho cận thông tin về bộ nhớ.

### Lập luận đối thủ

Đối thủ chọn đầu vào hoặc câu trả lời cho các truy vấn sao cho thuật toán chưa thể phân biệt những trường hợp khác nhau. Nếu thuật toán chưa đọc hoặc chưa lưu đủ thông tin, nó phải tiếp tục truy cập dữ liệu hoặc có nguy cơ trả lời sai.

### Đồ thị phụ thuộc và pebble game

Mô hình hóa các giá trị trung gian thành DAG, rồi chứng minh rằng giới hạn số trạng thái giữ được buộc phải tính lại một số phần. Đây là cách liên hệ trực tiếp bộ nhớ với tổng số bước tính.

### Giảm từ bài toán khác

Biến một bài toán đã có cận dưới thành bài toán đang xét. Nếu giải bài toán mới nhanh hoặc ít bộ nhớ hơn mức cho phép thì có thể dùng nó để giải bài toán gốc, dẫn đến mâu thuẫn với cận đã biết.

### Cây quyết định

Trong mô hình so sánh, đếm số kết quả mà thuật toán phải phân biệt và suy ra độ sâu tối thiểu của cây. Đây là kỹ thuật chứng minh cận dưới thời gian; nếu muốn ràng buộc thêm bộ nhớ, phải mở rộng mô hình trạng thái tương ứng.

## 17. Ví dụ định lượng lựa chọn theo số truy vấn

Giả sử có \(n=100.000\) khóa và \(q\) truy vấn membership. So sánh hai cách đơn giản:

- Quét tuyến tính: mỗi truy vấn tối đa \(n\) phép kiểm tra, tổng worst-case \(O(qn)\), bộ nhớ phụ \(O(1)\) nếu dữ liệu đầu vào có sẵn.
- Sắp xếp trước: tiền xử lý \(O(n\log n)\), sau đó mỗi truy vấn \(O(\log n)\), dùng \(O(n)\) bộ nhớ cho bản sao hoặc vùng làm việc tùy cách sắp xếp.

Mô hình chi phí thô:

\[
T_{\mathrm{scan}}\approx qn
\]

\[
T_{\mathrm{index}}\approx c_1n\log_2n+c_2q\log_2n
\]

Trong đó \(c_1,c_2\) đại diện chi phí thực tế của các phép toán. Điểm hòa vốn phụ thuộc hằng số, dữ liệu đã sắp xếp hay chưa, chi phí cập nhật và bộ nhớ sẵn có. Không thể chỉ so sánh số mũ Big-O để xác định chính xác \(q\) nào làm tiền xử lý có lợi.

Nếu truy vấn rất ít, quét có thể đơn giản và ít bộ nhớ hơn. Nếu truy vấn lặp lại nhiều, chỉ mục có thể giảm tổng thời gian đáng kể.

## 18. Những lỗi thường gặp

**Cho rằng luôn có \(T(n)S(n)=\Omega(n^2)\).** Không có định luật tích chung cho mọi bài toán; phải nêu và chứng minh mô hình cụ thể.

**Không nói rõ bộ nhớ phụ có tính đầu vào hay không.** Hai báo cáo có thể khác nhau chỉ vì quy ước đếm.

**Nhầm bit với từ máy.** \(O(n)\) từ có thể tương đương \(O(n\log U)\) bit nếu mỗi từ lưu một khóa trong miền \(U\).

**So sánh thuật toán khác mô hình.** Cận sắp xếp so sánh không áp dụng trực tiếp cho Counting Sort trên miền khóa nhỏ.

**Bỏ qua chi phí tiền xử lý.** Chỉ mục có thể làm truy vấn nhanh hơn nhưng cần thời gian xây dựng và cập nhật.

**Cho rằng ít bộ nhớ luôn làm thuật toán chậm hơn.** Có thuật toán nén trạng thái hoặc loại bỏ dữ liệu không còn cần mà vẫn giữ nguyên bậc thời gian.

**Cho rằng bộ nhớ cuộn luôn hỗ trợ khôi phục lời giải.** Hai hàng DP đủ để lấy giá trị cuối nhưng thường không đủ để lần ngược đường đi.

**Dùng kỳ vọng thay cho worst-case.** Hashing hoặc thuật toán ngẫu nhiên cần nêu rõ mô hình xác suất và loại bảo đảm.

**Bỏ qua I/O.** Khi dữ liệu không vừa RAM, số lần truyền khối có thể chi phối thời gian thực tế.

**Nêu cận mà không nêu giả định.** Cần ghi mô hình máy, cách đo thời gian, đơn vị bộ nhớ và yêu cầu chính xác của thuật toán.

## 19. Quy trình phân tích một bài toán thời gian–không gian

1. **Xác định bài toán và kích thước đầu vào:** nêu rõ \(n\), miền giá trị, số truy vấn và yêu cầu đầu ra.
2. **Chọn mô hình tính toán:** comparison, word-RAM, streaming, I/O hoặc mô hình khác.
3. **Định nghĩa thời gian:** số phép so sánh, phép toán, truy cập bộ nhớ, I/O hay thời gian thực nghiệm.
4. **Định nghĩa không gian:** bit, từ máy, bộ nhớ phụ, stack, bảng chỉ mục và quy ước tính đầu vào/đầu ra.
5. **Liệt kê các phương án:** lưu nhiều, tính lại, tiền xử lý, nén, chia khối hoặc dùng bảng tra cứu.
6. **Phân tích cặp \((T,S)\):** tính cả chi phí xây dựng, truy vấn, cập nhật và khôi phục kết quả.
7. **Tìm cận dưới phù hợp:** đếm trạng thái, lập luận đối thủ, pebble game, cây quyết định hoặc giảm bài toán.
8. **Kiểm tra giả định:** tất định hay ngẫu nhiên, worst-case hay kỳ vọng, đầu vào cố định hay đối kháng.
9. **So sánh trên biên Pareto:** loại phương án bị trội và giữ các lựa chọn phù hợp giới hạn thực tế.
10. **Nêu giới hạn kết luận:** phân biệt cận dưới đã chứng minh với quan sát thực nghiệm và cận trên của một cách cài đặt.

## 20. Bài tập tự kiểm tra

**Bài 1.** Một cấu trúc dữ liệu biểu diễn chính xác mọi tập con gồm \(n\) phần tử của vũ trụ \(U\) khóa. Vì sao cần ít nhất \(\log_2\binom Un\) bit trạng thái?

Đáp án: Có \(\binom Un\) tập con khác nhau cần phân biệt. Với \(S\) bit chỉ có \(2^S\) trạng thái; do đó \(2^S\geq\binom Un\), suy ra \(S\geq\log_2\binom Un\).

**Bài 2.** Vì sao không thể áp dụng cận \(\Omega(n\log n)\) của comparison sorting trực tiếp cho Counting Sort?

Đáp án: Counting Sort khai thác khóa nguyên trong miền hữu hạn bằng cách đếm trực tiếp, không thuộc mô hình chỉ so sánh hai khóa.

**Bài 3.** Một bảng quy hoạch động có \(m\times n\) ô. Nếu mỗi hàng chỉ phụ thuộc hàng trước và ô bên trái vừa tính, có thể giảm bộ nhớ xuống bao nhiêu mà không đổi bậc thời gian?

Đáp án: Giữ hai hàng, dùng \(O(\min(m,n))\) ô nhớ và vẫn tính \(O(mn)\) thời gian.

**Bài 4.** Khi nào tiền xử lý chỉ mục có thể đáng giá hơn quét tuyến tính?

Đáp án: Khi dữ liệu được truy vấn nhiều lần, chi phí xây chỉ mục được phân bổ qua nhiều truy vấn và dữ liệu không thay đổi quá thường xuyên.

**Bài 5.** Pebble game diễn tả đánh đổi nào?

Đáp án: Giữ nhiều giá trị trung gian cần thêm bộ nhớ nhưng giảm tính lại; giới hạn số giá trị được giữ có thể buộc thuật toán tính lại các phần phụ thuộc.

**Bài 6.** Một định lý nói \(T(n)S(n)=\Omega(n^2)\). Cần kiểm tra gì trước khi áp dụng?

Đáp án: Bài toán, mô hình tính toán, cách đo thời gian và không gian, cách tính đầu vào/đầu ra, loại thuật toán tất định hay ngẫu nhiên và phạm vi worst-case hay average-case.

## 21. Kết luận

Cận thời gian–không gian mô tả giới hạn mà thuật toán phải đối mặt khi đồng thời xét số bước tính và lượng bộ nhớ. Đánh đổi thường xuất hiện khi lưu kết quả để tránh tính lại, tiền xử lý để truy vấn nhanh, giữ bảng quy hoạch động đầy đủ, dùng checkpoint hoặc chuyển dữ liệu theo khối.

Các ví dụ cho thấy không có một quan hệ tích thời gian–không gian chung cho mọi bài toán. Cận dưới phải gắn với mô hình tính toán và quy ước đo cụ thể. Đếm trạng thái có thể chứng minh cận không gian; cây quyết định có thể chứng minh cận thời gian trong mô hình so sánh; pebble game và lập luận phụ thuộc có thể liên hệ bộ nhớ với số lần tính lại. Khi đánh giá một phương án, hãy phân tích cả cặp \((T(n),S(n))\), tính đủ tiền xử lý và truy vấn, rồi chọn điểm phù hợp trên biên Pareto của các lựa chọn khả thi.
