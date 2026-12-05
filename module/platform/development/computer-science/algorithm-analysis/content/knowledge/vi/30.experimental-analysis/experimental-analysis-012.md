# Đo bộ nhớ cực đại khác với tổng số byte được cấp phát

Khi đánh giá bộ nhớ của một thuật toán, hai câu hỏi thường bị nhầm lẫn: trong suốt lần chạy, chương trình đã cấp phát tổng cộng bao nhiêu byte và tại một thời điểm nó cần giữ đồng thời tối đa bao nhiêu byte? Hai đại lượng này có thể chênh lệch rất lớn. Một vòng lặp có thể tạo rồi giải phóng cùng một vùng đệm hàng nghìn lần, khiến tổng lượng cấp phát lớn nhưng bộ nhớ sống đồng thời vẫn nhỏ. Ngược lại, một cấu trúc dữ liệu lớn được giữ đến cuối chương trình có thể làm bộ nhớ cực đại cao dù chỉ có một vài sự kiện cấp phát.

Tổng số byte được cấp phát phản ánh lưu lượng cấp phát (allocation volume): lượng công việc mà bộ cấp phát phải xử lý trong suốt lần chạy. Bộ nhớ sống cực đại (peak live memory) phản ánh lượng dữ liệu còn tồn tại đồng thời tại thời điểm cao nhất. Bộ nhớ heap được giữ lại, bộ nhớ đã commit và bộ nhớ thường trú của tiến trình (RSS) lại là các chỉ số khác, chịu ảnh hưởng của bộ cấp phát, runtime và hệ điều hành. Muốn kết luận đúng về độ phức tạp không gian, cần chọn đúng đại lượng cho câu hỏi và ghi rõ cách đo.

Bài học thuộc chương **Phân tích thực nghiệm** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Phân biệt tổng lượng cấp phát với bộ nhớ sống cực đại.
- Mô hình hóa thời điểm cấp phát, giải phóng và tập đối tượng còn sống.
- Phân biệt live memory, heap reserved/committed và RSS.
- Giải thích ảnh hưởng của garbage collection, allocator, fragmentation và object pooling.
- Chọn công cụ đo phù hợp với câu hỏi về bộ nhớ.
- Thiết kế benchmark để so sánh allocation volume và peak memory.
- Liên hệ các đại lượng thực nghiệm với độ phức tạp không gian và bộ nhớ phụ.

## 1. Hai câu hỏi, hai đại lượng

Giả sử một chương trình cấp phát nhiều vùng nhớ trong quá trình chạy. Có hai cách cộng:

1. Cộng kích thước của mọi lần cấp phát thành công trong toàn bộ lần chạy.
2. Tại mỗi thời điểm, cộng kích thước các vùng nhớ vẫn còn sống; sau đó lấy giá trị lớn nhất theo thời gian.

Đại lượng thứ nhất là tổng lượng cấp phát. Đại lượng thứ hai là bộ nhớ sống cực đại theo mô hình cấp phát và giải phóng đã chọn.

Ký hiệu:

- \(A\): tổng số byte được cấp phát trong một lần chạy.
- \(L(t)\): số byte của các vùng cấp phát còn sống tại thời điểm \(t\).
- \(L_{\max}\): giá trị lớn nhất của \(L(t)\) trong lần chạy.

Khi đo theo kích thước đầu vào \(n\), ta có thể viết:

\[
A(n)=\text{tổng byte cấp phát trong lần chạy với đầu vào }n
\]

\[
L_{\max}(n)=\max_t L(t)
\]

Hai đại lượng có đơn vị byte, nhưng mô tả những khía cạnh khác nhau của hành vi bộ nhớ.

## 2. Định nghĩa tổng lượng cấp phát

Giả sử lần chạy có \(q\) sự kiện cấp phát thành công. Sự kiện thứ \(i\) yêu cầu bộ cấp phát cung cấp \(s_i\) byte payload. Nếu chỉ tính kích thước payload mà chương trình yêu cầu, tổng lượng cấp phát là:

\[
\boxed{A=\sum_{i=1}^{q}s_i}
\]

Đây là tổng theo thời gian, không phải lượng bộ nhớ cần giữ cùng lúc. Một byte được cấp phát, giải phóng rồi được cấp phát lại vẫn được tính ở mỗi sự kiện cấp phát.

### 2.1. Ví dụ cấp phát lặp

~~~text
for i = 1 to 1000:
    buffer = allocate(1 MiB)
    process(buffer)
    free(buffer)
~~~

Nếu mọi lần cấp phát đều thành công và mỗi buffer có kích thước 1 MiB:

\[
A=1000\cdot1\text{ MiB}=1000\text{ MiB}
\]

Tổng lượng cấp phát xấp xỉ 1.000 MiB, dù chương trình chỉ cần giữ một buffer của vòng lặp tại một thời điểm, nếu bộ nhớ được giải phóng trước lần cấp phát tiếp theo.

### 2.2. Quy ước phải nêu rõ

Số byte được cấp phát có thể được báo cáo theo nhiều quy ước:

- **Requested bytes:** kích thước payload mà chương trình yêu cầu.
- **Usable hoặc rounded bytes:** kích thước thực tế mà allocator dành cho khối sau khi làm tròn theo size class.
- **Allocator overhead:** metadata, header, alignment và cấu trúc quản lý.
- **Runtime object bytes:** kích thước đối tượng theo bộ đếm của runtime, có thể bao gồm header riêng.

Không nên cộng các số liệu khác quy ước vào cùng một tổng. Khi so sánh hai chương trình, phải dùng cùng cách tính hoặc ghi rõ vì sao hai công cụ báo cáo khác nhau.

Với thao tác realloc, công cụ có thể tính kích thước mới như một sự kiện cấp phát mới, chỉ tính phần tăng thêm, hoặc theo quy tắc riêng của allocator. Cần ghi rõ quy ước để tránh diễn giải sai tổng lượng cấp phát.

## 3. Định nghĩa bộ nhớ sống theo thời gian

Xét vùng cấp phát thứ \(i\):

- \(s_i\) là kích thước vùng nhớ.
- \(a_i\) là thời điểm vùng nhớ được cấp phát.
- \(f_i\) là thời điểm vùng nhớ được giải phóng.

Trong mô hình quản lý tường minh, vùng nhớ được xem là còn sống tại thời điểm \(t\) nếu:

\[
a_i\leq t<f_i
\]

Tập các vùng nhớ còn sống tại \(t\):

\[
\mathcal L(t)=\{i\mid a_i\leq t<f_i\}
\]

Tổng byte sống tại thời điểm đó:

\[
\boxed{
L(t)=\sum_{i\in\mathcal L(t)}s_i
}
\]

Bộ nhớ sống cực đại:

\[
\boxed{
L_{\max}=\max_t\sum_{i\in\mathcal L(t)}s_i
}
\]

Đại lượng này phụ thuộc vào sự chồng lấp thời gian sống của các vùng nhớ, không chỉ phụ thuộc tổng kích thước của chúng.

Trong hệ thống có garbage collection, thời điểm đối tượng không còn được chương trình tham chiếu và thời điểm bộ thu gom thực sự thu hồi nó có thể khác nhau. Vì vậy cần phân biệt live object theo khả năng truy cập, heap occupancy tại một thời điểm và bộ nhớ mà allocator hoặc hệ điều hành vẫn giữ.

## 4. Hai chương trình có cùng tổng cấp phát nhưng peak khác nhau

Giả sử cả hai chương trình đều cấp phát tổng cộng 1.000 MiB.

### Chương trình A: tái sử dụng theo lượt

~~~text
for i = 1 to 1000:
    x = allocate(1 MiB)
    use(x)
    free(x)
~~~

Nếu mỗi vùng được giải phóng trước khi vùng tiếp theo được cấp phát, bộ nhớ sống cực đại xấp xỉ:

\[
L_{\max,A}\approx1\text{ MiB}
\]

Tổng lượng cấp phát:

\[
A_A=1000\text{ MiB}
\]

### Chương trình B: giữ tất cả đến cuối

~~~text
items = []
for i = 1 to 1000:
    items.append(allocate(1 MiB))
use_all(items)
~~~

Nếu mọi vùng nhớ vẫn được giữ đến sau vòng lặp:

\[
L_{\max,B}\approx1000\text{ MiB}
\]

Tổng lượng cấp phát:

\[
A_B=1000\text{ MiB}
\]

Hai chương trình có cùng allocation volume nhưng peak live memory khác nhau khoảng một nghìn lần trong mô hình đơn giản.

| Đại lượng | Chương trình A | Chương trình B |
|---|---:|---:|
| Số lần cấp phát | 1.000 | 1.000 |
| Tổng lượng cấp phát | 1.000 MiB | 1.000 MiB |
| Peak live payload | Xấp xỉ 1 MiB | Xấp xỉ 1.000 MiB |
| Thời gian sống của mỗi vùng | Ngắn, không chồng lấp | Chồng lấp gần như toàn bộ |

Ví dụ cho thấy chỉ báo cáo tổng byte cấp phát không đủ để kết luận chương trình cần bao nhiêu bộ nhớ đồng thời.

## 5. Peak live memory khác với heap occupancy

Peak live memory là tổng kích thước các đối tượng hoặc vùng nhớ còn sống theo định nghĩa của công cụ. Heap occupancy thường mô tả lượng không gian heap đang được sử dụng hoặc đã được allocator/runtime đánh dấu là đang chiếm chỗ tại một thời điểm.

Hai giá trị có thể khác nhau:

- Heap có thể còn chứa các khối đã giải phóng nhưng chưa trả về hệ điều hành.
- Allocator có thể giữ các arena hoặc pool để phục vụ cấp phát tiếp theo.
- Fragmentation có thể làm vùng heap cần dành lớn hơn tổng payload còn sống.
- Runtime có thể trì hoãn thu hồi đối tượng không còn được tham chiếu.

Vì vậy, peak live payload thường hữu ích khi phân tích vòng đời dữ liệu; heap occupancy hoặc heap committed hữu ích khi tìm hiểu áp lực lên heap của runtime.

## 6. Heap reserved, committed và RSS

Các công cụ hệ thống có thể cung cấp những chỉ số khác nhau:

### 6.1. Reserved memory

Không gian địa chỉ ảo được dành trước cho heap hoặc vùng nhớ. Reserved memory không nhất thiết đã có trang vật lý tương ứng hoặc đã được sử dụng.

### 6.2. Committed memory

Không gian bộ nhớ mà hệ thống hoặc runtime đã cam kết cung cấp theo cơ chế quản lý bộ nhớ của nền tảng. Cách định nghĩa cụ thể phụ thuộc hệ điều hành và runtime; committed không đồng nghĩa với tổng payload đối tượng còn sống.

### 6.3. Resident Set Size (RSS)

RSS ước lượng số trang của tiến trình hiện đang thường trú trong RAM. RSS có thể gồm:

- Các trang heap.
- Stack của các luồng.
- Mã chương trình và thư viện đã nạp.
- Các vùng ánh xạ bộ nhớ khác.

RSS không phải phép đo trực tiếp peak live payload. Nó cũng có thể tính các trang dùng chung theo quy tắc của hệ điều hành, nên không phải lúc nào cũng thể hiện phần RAM vật lý độc quyền của tiến trình.

### 6.4. High-water mark

High-water mark là mức sử dụng lớn nhất được hệ thống ghi nhận trong một khoảng theo dõi, chẳng hạn RSS cực đại của tiến trình. Chỉ số này phụ thuộc loại tài nguyên và cách hệ điều hành cập nhật. Cần ghi rõ high-water mark đang nói đến RSS, heap committed hay một đại lượng khác.

| Chỉ số | Câu hỏi chính |
|---|---|
| Tổng byte cấp phát | Trong cả lần chạy đã phát sinh bao nhiêu lưu lượng cấp phát? |
| Peak live memory | Tại thời điểm cao nhất, bao nhiêu payload còn sống đồng thời? |
| Heap occupancy | Heap đang giữ bao nhiêu không gian ở thời điểm đo? |
| Heap reserved/committed | Runtime hoặc hệ thống đã dành/cam kết bao nhiêu không gian cho heap? |
| Peak RSS | Tiến trình từng có bao nhiêu trang thường trú theo chỉ số RSS? |

Không nên thay thế một chỉ số bằng chỉ số khác mà không giải thích.

## 7. Tác động của garbage collection

Trong ngôn ngữ có garbage collection (GC), chương trình thường không giải phóng đối tượng trực tiếp. Đối tượng trở thành rác khi không còn đường tham chiếu từ các gốc được GC xem xét, nhưng bộ nhớ của nó chỉ được thu hồi ở một chu kỳ thu gom thích hợp.

Do đó có ít nhất ba khái niệm:

1. **Reachable/live objects:** các đối tượng còn có thể được truy cập từ gốc.
2. **Garbage awaiting collection:** đối tượng không còn reachable nhưng chưa được thu hồi.
3. **Heap occupancy:** không gian heap đang bị chiếm theo bộ đếm runtime, có thể gồm cả vùng chưa được thu gom.

Một chương trình có thể có live set nhỏ nhưng heap occupancy lớn nếu GC chưa chạy hoặc chưa thu hồi đủ. Ngược lại, sau một chu kỳ GC, occupancy có thể giảm mà RSS chưa giảm vì runtime giữ các trang để tái sử dụng.

### 7.1. Allocation rate

Nếu tổng lượng cấp phát trong khoảng thời gian \(\Delta t\) là \(A_{\Delta t}\), allocation rate có thể định nghĩa:

\[
\boxed{
R_A=\frac{A_{\Delta t}}{\Delta t}
}
\]

Đơn vị thường là byte/giây hoặc MiB/giây.

Allocation rate cao có thể làm GC chạy thường xuyên hơn, đặc biệt khi nhiều đối tượng ngắn hạn được tạo ra. Tuy nhiên, allocation rate cao không tự động đồng nghĩa peak live memory cao: đối tượng ngắn hạn có thể được thu hồi nhanh.

### 7.2. Đo live set trong môi trường GC

Profiler có thể ước lượng live set tại thời điểm snapshot hoặc sau khi GC hoàn tất. Một snapshot trước GC có thể bao gồm nhiều đối tượng rác chưa được thu hồi; snapshot sau GC thường gần với tập đối tượng còn reachable hơn, nhưng cách đo còn phụ thuộc loại GC, finalizer, weak reference và runtime.

Ép GC trước mỗi lần đo có thể làm thay đổi hành vi chương trình, gây thêm chi phí và tạo trạng thái không đại diện cho vận hành bình thường. Chỉ dùng thao tác ép GC khi mục tiêu đo yêu cầu rõ ràng và báo cáo riêng điều kiện đó.

## 8. Tác động của allocator và fragmentation

Trong quản lý bộ nhớ thủ công, gọi free không đảm bảo bộ nhớ lập tức được trả về hệ điều hành. Allocator có thể giữ khối trống trong arena hoặc cache nội bộ để phục vụ lần cấp phát tiếp theo.

Fragmentation xảy ra khi không gian trống bị chia thành các mảnh không thuận tiện cho yêu cầu mới. Có thể phân biệt:

- **Internal fragmentation:** khối được cấp phát lớn hơn payload do làm tròn kích thước, alignment hoặc size class.
- **External fragmentation:** tổng không gian trống có thể đủ nhưng không tạo được vùng liên tục phù hợp cho một yêu cầu lớn.

Vì vậy:

\[
\text{payload live}
\leq
\text{không gian allocator đang giữ}
\]

trong nhiều trường hợp, nhưng quan hệ chính xác phụ thuộc allocator và cách công cụ đếm. Tổng byte cấp phát cũng không bằng lượng heap mà allocator phải giữ vì cùng một vùng có thể được tái sử dụng.

Một vòng lặp tạo rồi giải phóng buffer liên tục có thể có peak live payload thấp nhưng RSS giữ ở mức cao sau lần cấp phát lớn đầu tiên. Đây không nhất thiết là rò rỉ bộ nhớ; có thể allocator giữ trang để tái sử dụng.

## 9. Object pooling và tái sử dụng vùng nhớ

Object pool cấp phát trước một nhóm đối tượng hoặc buffer rồi tái sử dụng chúng. Cách này có thể giảm số sự kiện cấp phát và allocation volume quan sát ở tầng allocator.

~~~text
pool = create_pool(100 buffers)
for request in requests:
    buffer = pool.acquire()
    process(request, buffer)
    pool.release(buffer)
~~~

Lợi ích:

- Giảm số lần gọi allocator.
- Giảm chi phí khởi tạo và quản lý đối tượng.
- Có thể giảm áp lực GC do ít đối tượng ngắn hạn được tạo mới.
- Có thể cải thiện locality nếu các buffer nằm gần nhau.

Đánh đổi:

- Pool giữ trước một lượng bộ nhớ, làm peak reserved hoặc RSS cao hơn nhu cầu live của một yêu cầu đơn lẻ.
- Pool quá lớn giữ bộ nhớ nhàn rỗi.
- Pool cần đồng bộ nếu nhiều luồng cùng truy cập.
- Phải quản lý vòng đời và tránh dùng lại buffer khi tác vụ cũ chưa hoàn tất.

Pool có thể làm allocation volume giảm trong khi peak retained memory tăng. Vì vậy cần đo cả hai đại lượng trước và sau khi tối ưu.

## 10. Liên hệ với độ phức tạp không gian

Phân tích không gian của thuật toán thường quan tâm lượng bộ nhớ cần đồng thời để hoàn thành một bài toán. Một đại lượng điển hình là peak auxiliary space:

\[
S_{\mathrm{aux}}(n)=
\max_t\{\text{byte phụ trợ còn cần tại thời điểm }t\}
\]

Đây là đại lượng gần với peak live auxiliary memory, nếu đã định nghĩa rõ phần bộ nhớ nào được xem là phụ trợ.

Allocation volume:

\[
A(n)=\text{tổng byte cấp phát trong lần chạy}
\]

đo lượng cấp phát tích lũy. Nó có thể tăng nhanh hơn peak space nếu thuật toán tạo nhiều vùng tạm rồi giải phóng.

Ví dụ, một thuật toán xử lý \(n\) phần tử qua \(n\) lượt, mỗi lượt tạo một buffer kích thước \(\Theta(n)\), dùng xong rồi giải phóng trước lượt tiếp theo:

\[
A(n)=\Theta(n^2)
\]

nhưng nếu chỉ một buffer tồn tại tại một thời điểm:

\[
S_{\mathrm{aux}}(n)=\Theta(n)
\]

Đây là khác biệt giữa tổng lưu lượng cấp phát và bộ nhớ đồng thời.

## 11. Đầu vào, đầu ra và bộ nhớ phụ

Khi báo cáo độ phức tạp không gian, cần nói rõ có tính:

- Bộ nhớ đầu vào đã tồn tại trước khi thuật toán chạy.
- Bộ nhớ đầu ra cần tạo.
- Bộ nhớ phụ do thuật toán cấp phát.
- Stack của lời gọi đệ quy.
- Buffer của runtime, thư viện hoặc hệ điều hành.

Ví dụ, một thuật toán sắp xếp tại chỗ có thể dùng \(O(1)\) hoặc \(O(\log n)\) bộ nhớ phụ tùy cách cài đặt, nhưng chương trình vẫn có thể chiếm \(O(n)\) bộ nhớ cho mảng đầu vào. Nếu đo RSS của cả tiến trình, cả hai phần đều có thể xuất hiện.

Một báo cáo tốt ghi riêng:

\[
M_{\mathrm{total}}
=M_{\mathrm{input}}+M_{\mathrm{output}}+M_{\mathrm{aux}}+M_{\mathrm{runtime}}
\]

Đây là phân loại khái niệm; các thành phần có thể chia sẻ trang hoặc được cấp phát trong cùng arena nên phép đo hệ thống không phải lúc nào cũng tách chính xác được.

## 12. Ví dụ: tổng cấp phát bậc hai nhưng peak tuyến tính

Giả sử thuật toán có \(n\) vòng lặp. Mỗi vòng cấp phát một mảng tạm \(n\) phần tử, xử lý xong rồi giải phóng.

~~~text
for i = 1 to n:
    temp = allocate_array(n)
    process_row(i, temp)
    free(temp)
~~~

Giả sử mỗi phần tử chiếm \(w\) byte và không có vùng tạm nào chồng lấp giữa hai vòng.

Mỗi vòng cấp phát:

\[
wn\text{ byte}
\]

Tổng lượng cấp phát:

\[
\boxed{A(n)=n\cdot wn=\Theta(n^2)}
\]

Peak live payload:

\[
\boxed{L_{\max}(n)=wn=\Theta(n)}
\]

Nếu thay đổi thứ tự để giữ tất cả các mảng tạm trong một danh sách đến cuối:

\[
L_{\max}(n)=wn^2=\Theta(n^2)
\]

trong khi tổng lượng cấp phát vẫn \(\Theta(n^2)\). Vòng đời và mức chồng lấp quyết định peak.

## 13. Ví dụ: allocation volume thấp nhưng peak cao

Giả sử chương trình chỉ cấp phát một vùng nhớ lớn \(n^2\) byte và giữ nó trong suốt quá trình xử lý:

~~~text
matrix = allocate(n * n bytes)
process(matrix)
free(matrix)
~~~

Tổng lượng cấp phát:

\[
A(n)=\Theta(n^2)
\]

Peak live payload:

\[
L_{\max}(n)=\Theta(n^2)
\]

Số sự kiện cấp phát chỉ là một. Nếu chỉ đếm số lần cấp phát hoặc số byte cấp phát trung bình mỗi sự kiện, ta có thể bỏ sót áp lực bộ nhớ đồng thời rất lớn.

## 14. Bộ nhớ đỉnh theo thời gian và concurrency

Trong chương trình đa luồng, nhiều vùng nhớ tạm có thể được tạo đồng thời. Nếu mỗi luồng giữ một buffer kích thước \(b\) và có \(P\) luồng hoạt động:

\[
L_{\mathrm{buffers}}\approx Pb
\]

Nếu tăng số luồng từ \(P\) lên \(2P\), phần buffer có thể tăng gấp đôi dù tổng work không đổi.

Đối với pipeline, các giai đoạn có thể giữ dữ liệu của nhiều phần tử đang xử lý cùng lúc. Số phần tử in-flight là một biến quan trọng:

\[
M_{\mathrm{pipeline}}\approx q\cdot s
\]

với \(q\) là số đơn vị dữ liệu đang tồn tại đồng thời và \(s\) là kích thước trung bình mỗi đơn vị.

Vì vậy, benchmark song song cần ghi số luồng, độ sâu hàng đợi, kích thước batch và số tác vụ đang hoạt động, không chỉ ghi \(n\).

## 15. Công cụ đo phù hợp với từng đại lượng

Không có một công cụ duy nhất đo chính xác mọi loại bộ nhớ. Chọn công cụ theo câu hỏi:

| Câu hỏi | Chỉ số/công cụ phù hợp |
|---|---|
| Đã cấp phát tổng cộng bao nhiêu byte? | Allocation profiler hoặc bộ đếm của allocator/runtime |
| Có bao nhiêu byte đang sống? | Heap profiler, live-object snapshot |
| Peak live memory là bao nhiêu? | Profiler theo dõi live bytes theo thời gian hoặc high-water mark live heap |
| Heap giữ lại bao nhiêu không gian? | Runtime heap statistics, allocator statistics |
| Tiến trình từng thường trú bao nhiêu RAM? | Peak RSS hoặc process memory counters |
| Vùng nào tạo nhiều đối tượng? | Allocation sampling và call stack profiling |

Allocation sampling có thể lấy mẫu thay vì ghi mọi sự kiện. Nó giảm overhead nhưng kết quả là ước lượng, cần đọc tài liệu công cụ để biết cách trọng số hóa mẫu.

Heap snapshot thường là ảnh chụp tại một thời điểm. Một snapshot đơn lẻ không nhất thiết cho biết peak đã xảy ra trước đó. Muốn tìm peak, cần theo dõi theo thời gian hoặc dùng bộ đếm high-water mark thích hợp.

## 16. Thiết kế benchmark cho tổng cấp phát

Nếu giả thuyết liên quan allocation volume:

1. Định nghĩa byte đang đếm: requested, usable hay runtime object bytes.
2. Xác định phạm vi đo: một hàm, một yêu cầu hay toàn bộ tiến trình.
3. Reset bộ đếm hoặc khởi chạy tiến trình mới theo cùng quy tắc.
4. Warm-up nếu runtime có JIT hoặc khởi tạo lazy; ghi rõ warm-up có nằm trong phạm vi đo không.
5. Chạy cùng kích thước và phân bố đầu vào.
6. Ghi tổng byte, số sự kiện cấp phát và allocation rate.
7. Lặp lại trên nhiều đầu vào hoặc nhiều lần chạy độc lập.
8. Báo cáo trung vị, độ phân tán và cách xử lý mẫu lỗi.

Nếu một allocator phục vụ từ pool đã cấp phát trước, bộ đếm ở tầng hệ điều hành có thể không thấy các lần suballocation. Khi cần đo allocation traffic của ứng dụng, phải dùng bộ đếm ở đúng tầng runtime hoặc pool.

## 17. Thiết kế benchmark cho peak memory

Nếu câu hỏi liên quan bộ nhớ đồng thời:

1. Xác định peak cần đo là live payload, heap occupancy, committed heap hay RSS.
2. Xác định thời điểm bắt đầu và kết thúc vùng đo.
3. Ghi rõ trạng thái đầu vào và dữ liệu còn được giữ bởi caller.
4. Theo dõi bộ nhớ theo thời gian hoặc dùng high-water mark đúng loại.
5. Đo riêng tiến trình hoặc môi trường để tránh lẫn với tiến trình khác.
6. Kiểm soát số luồng, độ sâu pipeline và kích thước batch.
7. Nếu có GC, xác định snapshot trước hay sau GC và có ép GC hay không.
8. Lặp lại với các kích thước và phân bố đầu vào.
9. Báo cáo peak cùng allocation volume để giải thích vòng đời.
10. Ghi rõ RSS có thể không giảm ngay sau khi đối tượng được giải phóng.

Không nên dùng free hoặc kết thúc scope như bằng chứng rằng RSS của tiến trình đã giảm. Allocator có thể giữ vùng nhớ để tái sử dụng.

## 18. Tránh làm sai lệch phép đo

Instrumenting (gắn bộ đếm hoặc profiler) có thể làm thay đổi hành vi chương trình:

- Hook mỗi lần cấp phát có thể thêm chi phí đáng kể.
- Heap snapshot có thể tạm dừng luồng hoặc cần bộ nhớ để ghi dữ liệu.
- Sampling có thể bỏ qua các allocation nhỏ hoặc ngắn hạn.
- Ép GC làm thay đổi thời điểm thu hồi.
- Chạy profiler cùng nhiều tiến trình khác làm tăng RSS và tải CPU.

Nên:

- Dùng cùng cấu hình profiler khi so sánh các phiên bản.
- Chạy benchmark đối chứng không bật profiler để ước lượng overhead đo.
- Ghi phiên bản runtime, allocator và công cụ.
- Không trộn số liệu đo bằng các quy ước khác nhau.
- Kiểm tra kết quả bằng ít nhất một cách đo độc lập nếu quyết định phụ thuộc mạnh vào bộ nhớ.

## 19. Diễn giải kết quả theo độ phức tạp

Giả sử đo trên nhiều kích thước \(n\), ta thu được:

- \(A(n)\): tổng byte cấp phát.
- \(L_{\max}(n)\): peak live bytes.
- \(R_{\max}(n)\): peak RSS.

Ba đường này có thể có dạng tăng khác nhau.

Ví dụ:

\[
A(n)=\Theta(n^2),\qquad
L_{\max}(n)=\Theta(n),\qquad
R_{\max}(n)=\Theta(n)
\]

Điều này có thể xảy ra khi thuật toán tạo nhiều buffer tuyến tính theo từng vòng nhưng tái sử dụng hoặc giải phóng trước vòng kế tiếp.

Ngược lại, nếu:

\[
A(n)=\Theta(n),\qquad
L_{\max}(n)=\Theta(n)
\]

thì chương trình có thể cấp phát một cấu trúc tuyến tính và giữ nó đến cuối.

Thực nghiệm hữu ích để phát hiện mô hình vòng đời và hằng số trong miền đo. Để kết luận độ phức tạp tiệm cận, vẫn cần phân tích thuật toán và các quy tắc cấp phát/giải phóng.

## 20. Quy trình phân tích và báo cáo

Khi đánh giá bộ nhớ một thuật toán:

1. Xác định câu hỏi là về allocation traffic, live set, heap hay RSS.
2. Định nghĩa rõ đơn vị byte và quy tắc tính allocation/reallocation.
3. Xác định vùng đo và trạng thái đầu vào được giữ lại.
4. Phân tích thời điểm tạo, giải phóng và mức chồng lấp của vùng nhớ.
5. Tính hoặc ước lượng \(A(n)\) và \(L_{\max}(n)\) riêng.
6. Xem xét GC, allocator, fragmentation và object pooling.
7. Xác định số luồng và số tác vụ có thể giữ buffer đồng thời.
8. Chọn profiler hoặc bộ đếm đúng tầng.
9. Thiết kế lặp, warm-up và điều kiện chạy có thể tái lập.
10. Đo peak theo thời gian, không suy ra từ snapshot tùy tiện.
11. So sánh xu hướng theo \(n\) và phân bố đầu vào.
12. Báo cáo các chỉ số riêng biệt, cùng sai số và giới hạn của công cụ.

Một bảng kết quả nên giữ các cột tách biệt:

| Kích thước \(n\) | Tổng cấp phát \(A(n)\) | Peak live \(L_{\max}(n)\) | Peak heap | Peak RSS |
|---:|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... | ... |
| \(n_2\) | ... | ... | ... | ... |
| \(n_3\) | ... | ... | ... | ... |

Không điền một chỉ số thay cho chỉ số khác chỉ vì công cụ hiện tại không đo được. Nếu không có số liệu peak live, hãy ghi rõ và báo cáo chỉ số gần nhất như peak heap hoặc RSS.

## 21. Những lỗi thường gặp

- **Đồng nhất tổng byte cấp phát với bộ nhớ cực đại.** Tổng cấp phát cộng qua thời gian; peak xét phần còn sống đồng thời.
- **Đồng nhất peak live với RSS.** RSS còn chứa stack, mã, thư viện và các vùng ánh xạ khác.
- **Cho rằng free làm RSS giảm ngay.** Allocator có thể giữ trang để tái sử dụng.
- **Coi đối tượng không còn tham chiếu là đã được GC thu hồi.** Thời điểm unreachable và thời điểm reclaim có thể khác nhau.
- **Chỉ đo một heap snapshot.** Snapshot có thể bỏ lỡ peak xảy ra trước đó.
- **Không ghi quy ước kích thước.** Requested bytes và allocator usable bytes có thể khác nhau.
- **Bỏ qua realloc và pool.** Hai cơ chế này có thể khiến bộ đếm ở các tầng khác nhau báo kết quả khác.
- **Đánh giá rò rỉ chỉ từ allocation volume cao.** Cấp phát lặp rồi giải phóng vẫn tạo volume lớn nhưng không nhất thiết rò rỉ.
- **Đánh giá an toàn bộ nhớ chỉ từ peak thấp.** Một lần chạy có peak thấp không chứng minh mọi đầu vào đều có peak thấp.
- **Không kiểm soát số luồng.** Nhiều buffer tạm có thể tồn tại đồng thời khi tăng concurrency.
- **So sánh hai công cụ khác quy ước.** Khác biệt có thể đến từ cách đếm thay vì thuật toán.
- **Bỏ qua overhead profiler.** Công cụ đo có thể làm thay đổi thời gian và bộ nhớ.
- **Kết luận Big-O chỉ từ vài điểm đo.** Cần kết hợp benchmark với phân tích vòng đời và chứng minh tiệm cận.

## 22. Bài tập tự luyện

**Bài 1.** Một chương trình cấp phát buffer 2 MiB, xử lý rồi giải phóng trước vòng tiếp theo. Vòng lặp chạy 500 lần. Tính tổng lượng cấp phát và peak live payload theo mô hình không có vùng nhớ khác.

**Gợi ý đáp án:**

\[
A=500\cdot2=1000\text{ MiB}
\]

Vì các buffer không chồng lấp:

\[
L_{\max}=2\text{ MiB}
\]

**Bài 2.** Một thuật toán có \(n\) vòng lặp. Mỗi vòng cấp phát buffer \(n\) phần tử, mỗi phần tử 8 byte, rồi giải phóng trước vòng tiếp theo. Xác định bậc của tổng cấp phát và peak live payload.

**Gợi ý đáp án:** Mỗi vòng cấp phát \(8n\) byte, có \(n\) vòng nên \(A(n)=8n^2=\Theta(n^2)\). Nếu chỉ một buffer sống tại một thời điểm thì \(L_{\max}(n)=8n=\Theta(n)\).

**Bài 3.** Một profiler báo tổng allocation là 4 GiB, còn peak live payload là 64 MiB. Hai số liệu này có mâu thuẫn không? Nêu một hành vi chương trình có thể tạo ra kết quả đó.

**Gợi ý đáp án:** Không mâu thuẫn. Chương trình có thể tạo và giải phóng nhiều buffer ngắn hạn. Tổng các sự kiện cấp phát cộng dồn thành 4 GiB, nhưng tại mỗi thời điểm chỉ giữ tối đa khoảng 64 MiB payload.

**Bài 4.** Sau khi giải phóng một cấu trúc lớn, peak live bytes giảm trong snapshot tiếp theo nhưng RSS không giảm. Nêu hai lý do có thể giải thích.

**Gợi ý đáp án:** Allocator có thể giữ các trang trong arena để tái sử dụng; ngoài ra RSS còn bao gồm stack, thư viện, mã và các vùng ánh xạ khác. GC hoặc runtime cũng có thể giữ heap đã commit dù đối tượng không còn sống.

## Kết luận

Tổng lượng cấp phát \(A\) là tổng kích thước của các sự kiện cấp phát trong cả lần chạy, còn peak live memory \(L_{\max}\) là số byte của các vùng nhớ còn sống đồng thời tại thời điểm cao nhất. Một thuật toán có thể có allocation volume bậc hai nhưng chỉ cần bộ nhớ sống tuyến tính nếu các vùng tạm được giải phóng trước khi tạo vùng tiếp theo. Heap occupancy, reserved/committed memory và peak RSS là những chỉ số khác, chịu ảnh hưởng của GC, allocator, fragmentation, stack và hệ điều hành. Khi đo, cần định nghĩa rõ chỉ số, theo dõi vòng đời theo thời gian, kiểm soát concurrency và báo cáo riêng từng đại lượng. Benchmark giúp kiểm tra hành vi trên miền đầu vào cụ thể; phân tích vòng đời và chứng minh mới xác lập độ phức tạp không gian tiệm cận.
