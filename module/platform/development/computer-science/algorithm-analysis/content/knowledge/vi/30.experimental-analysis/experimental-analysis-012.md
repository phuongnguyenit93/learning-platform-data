# Đo bộ nhớ cực đại khác với tổng số byte được cấp phát

Một chương trình có thể cấp phát rất nhiều bộ nhớ trong suốt thời gian chạy nhưng tại mỗi thời điểm chỉ giữ một lượng nhỏ dữ liệu đang sống. Ngược lại, chương trình có thể cấp phát ít lần nhưng giữ các đối tượng đó đến cuối chương trình, khiến bộ nhớ đồng thời tăng cao.

Vì vậy, **tổng số byte được cấp phát** (*total allocated bytes*) và **bộ nhớ cực đại đang được sử dụng đồng thời** (*peak live memory*) là hai đại lượng khác nhau. Đại lượng thứ nhất đo lượng cấp phát tích lũy qua thời gian; đại lượng thứ hai đo mức bộ nhớ cần có tại thời điểm cao nhất. Khi phân tích độ phức tạp không gian hoặc đo mức tiêu thụ RAM, cần chọn đúng đại lượng theo câu hỏi cần trả lời.

## 1. Hai câu hỏi khác nhau về bộ nhớ

Xét một chương trình thực hiện nhiều thao tác cấp phát và giải phóng:

- Tổng cộng chương trình đã yêu cầu cấp phát bao nhiêu byte trong toàn bộ vòng đời?
- Tại thời điểm bộ nhớ đang sống đạt mức cao nhất, có bao nhiêu byte cùng tồn tại?

Hai câu hỏi này tương ứng với:

1. **Lượng cấp phát tích lũy**: cộng kích thước của các lần cấp phát theo thời gian.
2. **Bộ nhớ cực đại đồng thời**: lấy giá trị lớn nhất của lượng bộ nhớ đang được giữ tại một thời điểm.

Ví dụ, chương trình cấp phát một bộ đệm 64 MiB, xử lý xong rồi giải phóng; sau đó lặp lại thao tác này 100 lần. Tổng lượng cấp phát là 6.400 MiB, nhưng nếu mỗi lần chỉ giữ một bộ đệm thì bộ nhớ dữ liệu đang sống cực đại chỉ khoảng 64 MiB.

Nếu chương trình giữ lại cả 100 bộ đệm, tổng lượng cấp phát vẫn là 6.400 MiB nhưng bộ nhớ dữ liệu đang sống cực đại có thể đạt 6.400 MiB.

## 2. Định nghĩa lượng cấp phát tích lũy

Gọi các sự kiện cấp phát trong một lần chạy là \(e_1,e_2,\ldots,e_m\). Kích thước yêu cầu của sự kiện \(e_i\) là \(s_i\) byte.

Tổng số byte được cấp phát trong lần chạy:

\[
\boxed{
A_{\mathrm{total}}=\sum_{i=1}^{m}s_i.
}
\]

Đây là lượng cấp phát tích lũy (*cumulative allocation volume*). Nếu một vùng nhớ được cấp phát rồi giải phóng, sau đó một vùng khác được cấp phát, cả hai lần đều được tính vào tổng.

Khi đầu vào có kích thước \(n\), có thể viết:

\[
A(n)=\sum_{i=1}^{m(n)}s_i.
\]

Trong đó \(m(n)\) là số sự kiện cấp phát và kích thước từng lần cấp phát có thể phụ thuộc \(n\).

Lượng cấp phát tích lũy không giảm khi bộ nhớ được giải phóng. Nó đo tổng khối lượng cấp phát mà allocator hoặc runtime đã xử lý, không phải số byte còn đang chiếm dụng ở cuối chương trình.

### Phân biệt số lần cấp phát và số byte cấp phát

Hai chỉ số sau cũng khác nhau:

- Số lần cấp phát: \(m\).
- Tổng số byte cấp phát: \(A_{\mathrm{total}}\).

Một chương trình có thể tạo hàng triệu đối tượng nhỏ hoặc một vài vùng nhớ rất lớn. Số lần cấp phát phản ánh tần suất gọi allocator; tổng byte phản ánh khối lượng yêu cầu cấp phát.

## 3. Định nghĩa bộ nhớ cực đại đang sống

Gọi \(M_{\mathrm{live}}(t)\) là tổng kích thước các đối tượng hoặc vùng nhớ còn đang được chương trình giữ tại thời điểm \(t\), theo quy ước đo đã chọn.

Bộ nhớ sống cực đại:

\[
\boxed{
M_{\mathrm{peak-live}}
=\max_{t\in[0,T]}M_{\mathrm{live}}(t).
}
\]

Đây là lượng bộ nhớ lớn nhất cùng tồn tại trong một thời điểm. Trong phân tích thuật toán, đại lượng tương tự thường được dùng để mô tả không gian phụ cực đại (*peak auxiliary space*).

Nếu không tính dữ liệu đầu vào, ta có thể định nghĩa:

\[
S_{\mathrm{aux}}(n)
=\max_t M_{\mathrm{aux}}(t).
\]

Nếu tính cả đầu vào, kết quả là tổng không gian cần thiết trong quá trình chạy. Phải nêu rõ quy ước có tính đầu vào, vùng nhớ của runtime và bộ nhớ dùng chung hay không.

### Bộ nhớ cuối chương trình không phải bộ nhớ cực đại

Nếu đo bộ nhớ chỉ sau khi chương trình kết thúc, nhiều đối tượng tạm có thể đã được giải phóng. Khi đó:

\[
M_{\mathrm{end}}\le M_{\mathrm{peak-live}}
\]

và chênh lệch có thể rất lớn. Muốn đo peak memory, cần lấy mẫu trong suốt quá trình chạy hoặc dùng bộ đếm high-water mark được hệ thống hỗ trợ.

## 4. Ví dụ: cấp phát rồi giải phóng nhiều lần

Giả sử một chương trình lặp 100 lần:

~~~text
repeat 100 times:
    buffer = allocate(64 MiB)
    process(buffer)
    release(buffer)
~~~

Mỗi vòng cấp phát 64 MiB. Nếu bộ đệm cũ đã được giải phóng trước khi cấp phát bộ đệm kế tiếp:

\[
A_{\mathrm{total}}=100\cdot64=6.400\text{ MiB}.
\]

Nhưng tại một thời điểm, chỉ có một bộ đệm đang sống:

\[
M_{\mathrm{peak-live}}\approx64\text{ MiB}.
\]

Các con số trên chưa tính bộ nhớ của tiến trình, metadata allocator, stack, runtime hoặc dữ liệu phụ của hàm xử lý.

### Nếu giữ lại tất cả bộ đệm

Thay đổi chương trình thành:

~~~text
buffers = []
repeat 100 times:
    buffer = allocate(64 MiB)
    process(buffer)
    buffers.append(buffer)
~~~

Tổng lượng cấp phát vẫn là:

\[
A_{\mathrm{total}}=6.400\text{ MiB}.
\]

Nhưng vì mọi bộ đệm vẫn được giữ:

\[
M_{\mathrm{peak-live}}\approx6.400\text{ MiB}.
\]

Chỉ thay đổi thời điểm giải phóng đã làm peak memory tăng 100 lần, trong khi tổng byte cấp phát không đổi.

## 5. Ví dụ: tái sử dụng một vùng nhớ

Một cách khác là cấp phát một bộ đệm duy nhất rồi dùng lại trong mọi vòng:

~~~text
buffer = allocate(64 MiB)
repeat 100 times:
    reset(buffer)
    process(buffer)
release(buffer)
~~~

Nếu không có cấp phát phụ đáng kể:

\[
A_{\mathrm{total}}\approx64\text{ MiB},
\qquad
M_{\mathrm{peak-live}}\approx64\text{ MiB}.
\]

So sánh ba cách:

| Cách thực hiện | Tổng byte cấp phát | Bộ nhớ dữ liệu sống cực đại |
|---|---:|---:|
| Cấp phát rồi giải phóng từng vòng | 6.400 MiB | Khoảng 64 MiB |
| Giữ lại mọi bộ đệm | 6.400 MiB | Khoảng 6.400 MiB |
| Tái sử dụng một bộ đệm | Khoảng 64 MiB | Khoảng 64 MiB |

Ví dụ cho thấy giảm lượng cấp phát tích lũy và giảm peak memory là hai mục tiêu liên quan nhưng không đồng nhất.

## 6. Liên hệ với độ phức tạp không gian

Khi nói thuật toán có độ phức tạp không gian \(O(n)\), thông thường ta quan tâm lượng bộ nhớ cần thiết đồng thời trong quá trình thực thi, chứ không cộng tất cả byte đã từng cấp phát qua mọi thời điểm.

Gọi:

- \(S(n)\): peak memory phụ thuộc kích thước đầu vào.
- \(A(n)\): tổng byte cấp phát trong suốt lần chạy.

Hai hàm có thể có bậc khác nhau:

\[
S(n)=O(n),\qquad A(n)=O(n\log n).
\]

Ví dụ, một thuật toán có thể tạo nhiều vùng nhớ tạm kích thước tăng theo từng giai đoạn, giải phóng chúng trước khi tạo vùng tiếp theo. Tổng byte cấp phát có thể tích lũy qua nhiều giai đoạn, trong khi chỉ một lượng tuyến tính còn sống tại cùng một thời điểm.

### Bộ nhớ phụ và bộ nhớ toàn phần

Khi phân tích không gian, cần xác định:

- Có tính mảng hoặc cấu trúc dữ liệu đầu vào không?
- Có tính kết quả đầu ra không?
- Có tính stack đệ quy không?
- Có tính buffer tạm và cấu trúc phụ không?
- Có tính bộ nhớ do runtime hoặc thư viện cấp phát không?

Ví dụ, Merge Sort có thể cần \(O(n)\) bộ nhớ phụ cho vùng trộn và \(O(\log n)\) stack đệ quy. Nếu chỉ nói “không gian \(O(n)\)” mà không nêu quy ước, người đọc có thể không biết đầu vào đã được tính hay chưa.

## 7. Garbage collection và bộ nhớ được giữ lại

Trong runtime có garbage collection, cần phân biệt ít nhất ba trạng thái:

1. **Đã cấp phát:** tổng byte mà chương trình đã yêu cầu từ allocator hoặc runtime.
2. **Đang sống:** đối tượng còn được tham chiếu và chưa thể thu hồi.
3. **Đã thu hồi về heap hoặc allocator:** đối tượng không còn sống nhưng vùng nhớ có thể vẫn được giữ để tái sử dụng.

Khi garbage collector thu hồi một đối tượng, bộ nhớ đó không nhất thiết được trả ngay cho hệ điều hành. Runtime có thể giữ vùng heap đã commit để phục vụ lần cấp phát sau.

Vì vậy:

\[
M_{\mathrm{live}}
\le M_{\mathrm{heap-used}}
\le M_{\mathrm{heap-committed}}
\]

trong một mô hình heap đơn giản, nhưng các chỉ số cụ thể phụ thuộc runtime và cách đo. Bộ nhớ committed hoặc RSS có thể vẫn cao sau khi nhiều đối tượng đã chết.

### Allocation rate

Nếu chương trình cấp phát \(A_{\mathrm{total}}\) byte trong thời gian \(T\), tốc độ cấp phát trung bình là:

\[
\boxed{
R_{\mathrm{alloc}}=\frac{A_{\mathrm{total}}}{T}.
}
\]

Allocation rate cao có thể làm tăng công việc của garbage collector, chi phí allocator và áp lực băng thông bộ nhớ, ngay cả khi peak live memory thấp.

Do đó, một chương trình có peak memory nhỏ vẫn có thể chậm do tạo và hủy quá nhiều đối tượng tạm.

## 8. RSS, heap và peak memory của tiến trình

Peak live memory không đồng nghĩa với bộ nhớ thường trú của tiến trình (*resident set size*, RSS).

RSS thường phản ánh các trang bộ nhớ của tiến trình hiện đang nằm trong RAM, có thể bao gồm:

- Heap và đối tượng đang sống.
- Stack của các luồng.
- Mã máy và thư viện được ánh xạ.
- Vùng nhớ native hoặc memory-mapped.
- Vùng heap đã được allocator giữ lại dù đối tượng bên trong đã chết.
- Các cấu trúc runtime và dữ liệu phụ khác.

Có thể định nghĩa:

\[
M_{\mathrm{peak-RSS}}=\max_t RSS(t).
\]

Đây là high-water mark của RSS trong lần chạy. Nó gần với câu hỏi “tiến trình đã chiếm bao nhiêu RAM ở mức cao nhất?” hơn là câu hỏi “thuật toán cần bao nhiêu byte dữ liệu đang sống?”.

### Vì sao giải phóng bộ nhớ nhưng RSS không giảm?

Allocator có thể giữ các trang đã nhận từ hệ điều hành để tái sử dụng. Ngoài ra, phân mảnh bộ nhớ (*fragmentation*) có thể khiến các vùng trống không tạo thành trang liên tục đủ điều kiện trả lại hệ điều hành.

Do đó, sau khi giải phóng đối tượng:

- Tổng byte cấp phát tích lũy không thay đổi.
- Bộ nhớ live có thể giảm.
- Heap committed có thể không giảm.
- RSS có thể giữ nguyên hoặc giảm chậm.

Đây không nhất thiết là rò rỉ bộ nhớ. Rò rỉ thực sự cần được xác định bằng việc các vùng nhớ không còn cần thiết nhưng vẫn bị giữ tham chiếu hoặc không được giải phóng.

## 9. Đo các đại lượng này như thế nào?

Không có một bộ đếm duy nhất trả lời mọi câu hỏi. Nên kết hợp các nguồn đo:

| Câu hỏi | Chỉ số phù hợp | Cách quan sát |
|---|---|---|
| Đã cấp phát tổng cộng bao nhiêu byte? | Cumulative allocated bytes | Bộ đếm allocation của runtime, allocator hoặc profiler |
| Có bao nhiêu byte còn sống? | Live heap / retained bytes | Heap profiler hoặc snapshot đối tượng |
| Bộ nhớ phụ cực đại là bao nhiêu? | Peak auxiliary/live memory | Theo dõi đỉnh các vùng dữ liệu phụ theo thời gian |
| Tiến trình chiếm RAM cao nhất bao nhiêu? | Peak RSS / high-water mark | Bộ đo tiến trình của hệ điều hành |
| Cấp phát nhanh đến mức nào? | Allocation rate | Tổng byte cấp phát chia thời gian |
| Có bao nhiêu đối tượng được tạo? | Allocation count | Bộ đếm số sự kiện cấp phát |

Khi dùng profiler, cần đọc đúng định nghĩa của chỉ số. Một công cụ có thể báo “allocated” theo byte yêu cầu của ứng dụng, byte thực tế allocator cấp, hoặc số byte đã được runtime quản lý. Các cách đếm này không nhất thiết bằng nhau.

## 10. Quy trình đo peak memory và total allocated

Một phép đo có thể tái lập nên thực hiện:

1. Xác định câu hỏi: cần đo không gian thuật toán, áp lực allocator hay RAM tiến trình?
2. Chọn đúng chỉ số: peak live, peak RSS, total allocated hoặc allocation count.
3. Xác định ranh giới lần chạy và trạng thái ban đầu.
4. Chạy workload đại diện với kích thước đầu vào đã ghi rõ.
5. Thu thập số liệu trong suốt lần chạy, không chỉ ở thời điểm kết thúc.
6. Ghi nhận các đợt garbage collection và thời điểm giải phóng nếu có.
7. Lặp lại với cùng cấu hình để quan sát độ ổn định.
8. Báo cáo riêng từng đại lượng, không thay thế đại lượng này bằng đại lượng khác.

### Đo theo thời gian

Nếu lấy mẫu bộ nhớ tại các thời điểm \(t_1,t_2,\ldots,t_k\), giá trị lớn nhất quan sát được là:

\[
\widehat M_{\mathrm{peak}}
=\max_{1\le i\le k}M(t_i).
\]

Đây là ước lượng từ các mẫu. Một đỉnh ngắn xảy ra giữa hai lần lấy mẫu có thể bị bỏ sót. Bộ đếm high-water mark do hệ điều hành hoặc allocator duy trì có thể hữu ích hơn khi cần ghi nhận đỉnh chính xác theo định nghĩa của công cụ.

## 11. So sánh hai thuật toán

Giả sử muốn so sánh hai thuật toán \(A\) và \(B\) trên cùng đầu vào:

- \(A\) tạo nhiều đối tượng nhỏ rồi giải phóng sớm.
- \(B\) tạo ít đối tượng hơn nhưng giữ một số vùng nhớ lớn đến cuối.

Có thể quan sát:

| Chỉ số | Thuật toán A | Thuật toán B |
|---|---|---|
| Số lần cấp phát | Cao | Thấp |
| Tổng byte cấp phát | Cao | Thấp hơn |
| Peak live memory | Thấp | Cao |
| Allocation rate | Có thể cao | Có thể thấp |
| Peak RSS | Phụ thuộc allocator và runtime | Phụ thuộc allocator và runtime |

Không thể kết luận thuật toán nào “dùng ít bộ nhớ hơn” chỉ từ một cột. Nếu câu hỏi là có thể chạy với giới hạn RAM bao nhiêu, peak memory hoặc peak RSS quan trọng. Nếu câu hỏi là áp lực garbage collection hoặc chi phí allocator, tổng byte cấp phát và allocation rate cũng quan trọng.

## 12. Những lỗi thường gặp

- **Đồng nhất tổng byte cấp phát với peak memory:** cấp phát rồi giải phóng nhiều lần làm tổng tăng nhưng không nhất thiết làm đỉnh tăng.
- **Chỉ đo bộ nhớ cuối chương trình:** các đối tượng tạm có thể đã được giải phóng trước thời điểm đo.
- **Dùng RSS để thay cho không gian phụ của thuật toán:** RSS còn bao gồm mã, stack, thư viện và vùng nhớ runtime.
- **Cho rằng GC chạy thì RSS phải giảm:** runtime có thể giữ heap để tái sử dụng.
- **Coi mọi byte cấp phát là byte mới lấy từ hệ điều hành:** allocator có thể tái sử dụng vùng nhớ đã giữ.
- **Bỏ qua allocation count:** nhiều đối tượng nhỏ có thể gây chi phí đáng kể dù tổng byte không lớn.
- **Không nêu quy ước tính đầu vào và đầu ra:** làm kết quả space complexity khó so sánh.
- **Lấy mẫu quá thưa:** có thể bỏ lỡ đỉnh bộ nhớ ngắn.
- **Kết luận có memory leak chỉ vì RSS không giảm:** cần kiểm tra đối tượng còn được giữ tham chiếu và khả năng tái sử dụng của allocator.
- **Chỉ báo cáo peak mà bỏ allocation rate:** chương trình có thể dùng ít RAM đồng thời nhưng tạo lượng rác rất lớn.

Tổng số byte được cấp phát đo khối lượng cấp phát tích lũy trong cả lần chạy; bộ nhớ cực đại đo lượng dữ liệu cùng tồn tại tại thời điểm cao nhất. Độ phức tạp không gian thường quan tâm đến peak memory, còn allocation volume và allocation rate giúp giải thích chi phí allocator, garbage collection và hiệu năng. Khi đo thực nghiệm, cần tách peak live memory, peak RSS, heap committed và tổng byte cấp phát, đồng thời nêu rõ công cụ và quy ước đo để tránh so sánh sai.
