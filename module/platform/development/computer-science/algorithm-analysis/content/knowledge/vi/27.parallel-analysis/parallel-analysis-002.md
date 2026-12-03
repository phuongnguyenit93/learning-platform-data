# Đồ thị tác vụ và các phụ thuộc giới hạn thực hiện đồng thời

## Vì sao cần mô hình hóa tác vụ?

Một thuật toán có thể chứa hàng nghìn phép tính, nhưng số phép tính lớn không tự động tạo ra khả năng chạy song song. Nếu phép tính sau cần kết quả của phép tính trước, chúng phải tuân theo thứ tự đó dù máy có nhiều lõi đến đâu. Ngược lại, những công việc độc lập có thể được thực hiện cùng lúc nếu có đủ bộ xử lý và tài nguyên.

Đồ thị tác vụ giúp biểu diễn rõ công việc nào cần hoàn thành trước công việc nào. Từ đồ thị, ta xác định được tập tác vụ có thể sẵn sàng đồng thời, đường găng quyết định thời gian tối thiểu và mức song song tối đa mà cấu trúc thuật toán có thể khai thác. Đây là cơ sở để phân tích thời gian chạy, lựa chọn cách chia việc và đánh giá lợi ích của việc tăng số bộ xử lý.

Trong phân tích thuật toán, cần nối mô hình này với chi phí thực hiện: mỗi tác vụ có thể mang trọng số là số phép toán hoặc thời gian ước lượng; mỗi phụ thuộc thể hiện ràng buộc thứ tự. Mô hình cơ bản giả định việc chuyển kết quả giữa các tác vụ không tốn thời gian. Khi chi phí truyền dữ liệu, đồng bộ hoặc truy cập bộ nhớ đáng kể, ta phải đưa các chi phí đó vào mô hình để dự đoán sát thực tế hơn.

## 1. Đồ thị tác vụ có hướng không chu trình

Đồ thị tác vụ thường được biểu diễn bằng đồ thị có hướng không chu trình (directed acyclic graph, DAG), ký hiệu `G = (V, E)`:

- Mỗi đỉnh `v ∈ V` là một tác vụ có thể được thực thi như một đơn vị công việc.
- Cạnh có hướng `(u, v) ∈ E` cho biết tác vụ `v` chỉ được bắt đầu sau khi tác vụ `u` hoàn thành.
- Trọng số `w(v) ≥ 0` biểu diễn chi phí của tác vụ, chẳng hạn thời gian chạy hoặc số phép toán trong mô hình đã chọn.

Ví dụ, một chương trình đọc dữ liệu rồi chia thành hai phần để xử lý độc lập trước khi ghép kết quả:

```mermaid
flowchart TD
    A[Đọc và chuẩn bị dữ liệu] --> B[Xử lý phần trái]
    A --> C[Xử lý phần phải]
    B --> D[Ghép kết quả]
    C --> D
```

Tác vụ đọc dữ liệu phải xong trước khi hai phần xử lý bắt đầu. Hai tác vụ xử lý phần trái và phần phải không phụ thuộc lẫn nhau, nên có thể chạy đồng thời. Tác vụ ghép kết quả phải chờ cả hai phần hoàn tất.

Một DAG không có chu trình. Nếu tồn tại chu trình `A → B → C → A`, mỗi tác vụ lại phải chờ một tác vụ khác trong chu trình hoàn thành; không có thứ tự bắt đầu hợp lệ cho chu trình đó. Trong thực tế, chu trình thường cho thấy ta đã mô hình hóa sai ranh giới tác vụ, nhầm lẫn giữa các vòng lặp, hoặc bỏ sót một cơ chế đồng bộ. Với thuật toán lặp, có thể mô hình hóa từng vòng lặp thành một bản sao tác vụ và nối phụ thuộc giữa các vòng; đồ thị sau khi khai triển một số vòng vẫn có thể là DAG.

Một thứ tự thực hiện hợp lệ là thứ tự topo: với mọi cạnh `u → v`, `u` phải xuất hiện trước `v`. DAG luôn có ít nhất một thứ tự topo. Có thể tìm thứ tự này trong thời gian `O(|V| + |E|)` bằng thuật toán Kahn hoặc DFS. Thứ tự topo xác định những thứ tự tuần tự hợp lệ, nhưng chưa quyết định lịch chạy tối ưu trên một số lượng bộ xử lý cụ thể.

## 2. Các loại phụ thuộc

Một cạnh trong đồ thị phải đại diện cho một ràng buộc thực sự. Xác định đúng phụ thuộc giúp tránh chạy sai; loại bỏ phụ thuộc thừa giúp tăng cơ hội chạy song song.

### Phụ thuộc dữ liệu

Phụ thuộc dữ liệu xuất hiện khi các tác vụ đọc và ghi cùng dữ liệu:

| Loại | Ý nghĩa | Thứ tự cần giữ |
|---|---|---|
| RAW (read after write), phụ thuộc thật | Tác vụ sau đọc giá trị do tác vụ trước tạo ra | Ghi trước, đọc sau |
| WAR (write after read), phụ thuộc chống | Tác vụ sau ghi đè vị trí mà tác vụ trước còn cần đọc | Đọc trước, ghi sau |
| WAW (write after write), phụ thuộc đầu ra | Hai tác vụ ghi cùng vị trí và thứ tự ghi ảnh hưởng kết quả cuối | Giữ thứ tự ghi theo ngữ nghĩa |

RAW thường là ràng buộc dữ liệu cốt lõi. Ví dụ, nếu `b = f(a)` rồi `c = g(b)`, tác vụ tính `c` phải đợi tác vụ tạo `b`. WAR và WAW đôi khi có thể được loại bỏ bằng cách cấp vị trí lưu trữ riêng, đổi tên biến hoặc dùng biểu diễn kiểu SSA (Static Single Assignment), trong đó mỗi giá trị được gán đúng một lần. Việc loại bỏ chỉ hợp lệ khi không làm thay đổi hành vi quan sát được của chương trình.

### Phụ thuộc điều khiển

Một tác vụ có thể chỉ được thực hiện khi biết kết quả của điều kiện. Chẳng hạn, nhánh `if` cần chờ tác vụ kiểm tra điều kiện. Nếu hai nhánh có thể được tính suy đoán hoặc chuẩn bị trước, đó là một kỹ thuật tối ưu riêng; kết quả cuối vẫn phải tuân theo ngữ nghĩa của nhánh được chọn.

### Phụ thuộc đồng bộ và hiệu ứng phụ

Rào chắn (barrier), khóa, tín hiệu, thông điệp hoặc thao tác nguyên tử có thể tạo ra thứ tự bắt buộc. Ví dụ, giai đoạn tổng hợp chỉ được chạy sau khi mọi tác vụ ở giai đoạn tính toán đã đến rào chắn. Các thao tác ghi tệp, cập nhật cơ sở dữ liệu hoặc gửi yêu cầu ra ngoài cũng có thể cần thứ tự để bảo toàn hiệu ứng phụ.

Không phải mọi giới hạn tài nguyên đều là phụ thuộc dữ liệu. Hai tác vụ độc lập về mặt logic vẫn có thể tranh chấp một khóa, dùng chung một thiết bị không hỗ trợ truy cập đồng thời, hoặc làm nghẽn băng thông bộ nhớ. Có thể biểu diễn một ràng buộc loại trừ lẫn nhau bằng cạnh thứ tự nếu thứ tự đó được cố định trong mô hình, nhưng khi lập lịch tổng quát, nên phân biệt ràng buộc phụ thuộc với giới hạn dung lượng tài nguyên.

### Phụ thuộc trực tiếp và gián tiếp

Nếu `A → B` và `B → C`, thì `A` cũng đứng trước `C` theo quan hệ phụ thuộc gián tiếp. Đồ thị có thể chứa cạnh `A → C` để diễn đạt rõ một ràng buộc, nhưng cạnh đó không làm thay đổi khả năng thực hiện nếu đường đi qua `B` đã bảo đảm cùng thứ tự. Khi tính toán, điều quan trọng là quan hệ đi trước giữa các đỉnh, không phải số lượng cạnh được vẽ.

## 3. Tác vụ sẵn sàng và mức đồng thời

Một tác vụ là **sẵn sàng** (ready) khi tất cả tác vụ tiền nhiệm trực tiếp của nó đã hoàn thành. Tác vụ sẵn sàng có thể được đưa vào bộ lập lịch. Tập tất cả tác vụ sẵn sàng tại một thời điểm tạo thành một mặt trước (frontier) của đồ thị.

Trong DAG ví dụ ở trên, ban đầu chỉ có tác vụ đọc dữ liệu sẵn sàng. Khi nó hoàn tất, cả hai tác vụ xử lý phần trái và phần phải trở nên sẵn sàng. Khi một trong hai phần hoàn tất, tác vụ ghép vẫn chưa sẵn sàng vì nó còn phải đợi phần kia. Chỉ sau khi cả hai hoàn tất, tác vụ ghép mới được chạy.

Nếu hai đỉnh không có đường đi phụ thuộc từ đỉnh này đến đỉnh kia, đồ thị không áp đặt thứ tự giữa chúng. Chúng có thể chạy đồng thời trong mô hình phụ thuộc, nhưng vẫn cần đủ bộ xử lý, bộ nhớ và tài nguyên dùng chung. Vì vậy, “không phụ thuộc” là điều kiện để có thể song song hóa, không phải lời bảo đảm rằng phần cứng sẽ thực sự chạy chúng cùng lúc.

Số tác vụ sẵn sàng tại một thời điểm cho biết mức đồng thời có thể khai thác ngay lúc đó. Tuy nhiên, chỉ nhìn vào số tác vụ sẵn sàng lớn nhất có thể gây hiểu lầm: một đỉnh có thể mở ra hàng nghìn tác vụ rất ngắn, trong khi một tác vụ tuần tự dài ở cuối vẫn quyết định thời gian hoàn thành. Phân tích cần xét cả tổng công việc và chuỗi phụ thuộc dài nhất.

## 4. Work, span và đường găng

Hai đại lượng nền tảng của phân tích DAG là **work** và **span**:

- **Work** (`W`) là tổng chi phí của tất cả tác vụ: `W = Σ_{v∈V} w(v)`. Trong mô hình đơn giản, đây là thời gian cần nếu thực hiện mọi tác vụ tuần tự trên một bộ xử lý.
- **Span** (`S`), còn gọi là critical-path length, là tổng trọng số lớn nhất trên một đường đi có hướng trong DAG. Nó biểu diễn chuỗi công việc phụ thuộc dài nhất.

Đường đi đạt span được gọi là đường găng. Các tác vụ trên đường găng bị ràng buộc theo thứ tự, nên không thể rút ngắn thời gian của đường đó chỉ bằng cách bổ sung thêm bộ xử lý. Muốn giảm span, thường phải thay đổi thuật toán hoặc cấu trúc phụ thuộc.

Gọi `T_P` là thời gian hoàn thành khi có `P` bộ xử lý giống nhau. Trong mô hình lý tưởng, bỏ qua chi phí lập lịch, đồng bộ và truyền dữ liệu:

\[
T_P\ge \max\left(\frac{W}{P},S\right).
\]

Hai thành phần của cận dưới có ý nghĩa khác nhau:

1. `W/P` là giới hạn do năng lực xử lý tổng cộng. `P` bộ xử lý không thể hoàn thành ít hơn tổng work chia cho `P`.
2. `S` là giới hạn do phụ thuộc. Ngay cả với vô hạn bộ xử lý, các tác vụ trên đường găng vẫn phải chạy theo thứ tự.

Với một bộ xử lý, `T_1 = W` trong mô hình lý tưởng. Tỷ số

\[
\mathcal{P}=\frac{W}{S}
\]

được gọi là mức song song trung bình (average parallelism). Nó cho biết lượng công việc trung bình có thể phân bố trên bao nhiêu bộ xử lý trong suốt quá trình. Từ cận dưới, tốc độ tăng tốc `T_1/T_P` không thể vượt quá `min(P, W/S)`. Do đó, thêm bộ xử lý sau khi `P` đã lớn hơn đáng kể `W/S` thường đem lại lợi ích nhỏ trong mô hình này.

Một kết quả lập lịch kinh điển, thường được trình bày dưới dạng định lý Brent, cho biết một lịch tham lam (greedy) trên `P` bộ xử lý có thể đạt cận dạng

\[
T_P\le \frac{W}{P}+S
\]

trong mô hình DAG lý tưởng với các giả định lập lịch tương ứng. Kết quả này cho thấy thời gian thực hiện bị chi phối bởi cả phần work chia cho số bộ xử lý và span. Trong hệ thống thực, chi phí tạo tác vụ, chuyển ngữ cảnh, đồng bộ và di chuyển dữ liệu có thể khiến thời gian lớn hơn đáng kể.

## 5. Ví dụ tính work, span và thời gian chạy

Xét đồ thị có bốn tác vụ:

| Tác vụ | Công việc | Chi phí `w(v)` | Tiền nhiệm |
|---|---|---:|---|
| A: đọc và chuẩn bị dữ liệu | Đọc đầu vào, kiểm tra định dạng | 2 | Không |
| B: xử lý phần trái | Tính trên nửa đầu dữ liệu | 3 | A |
| C: xử lý phần phải | Tính trên nửa sau dữ liệu | 4 | A |
| D: ghép kết quả | Kết hợp hai kết quả con | 2 | B, C |

Đồ thị có dạng:

```mermaid
flowchart TD
    A[A: 2] --> B[B: 3]
    A --> C[C: 4]
    B --> D[D: 2]
    C --> D
```

Tổng work là

\[
W=2+3+4+2=11.
\]

Có hai đường đi chính từ đầu đến cuối:

- `A → B → D`, có độ dài `2 + 3 + 2 = 7`.
- `A → C → D`, có độ dài `2 + 4 + 2 = 8`.

Vì vậy, span là `S = 8`, và đường `A → C → D` là đường găng. Mức song song trung bình:

\[
\mathcal{P}=\frac{11}{8}=1.375.
\]

Với hai bộ xử lý, một lịch hợp lệ là:

| Khoảng thời gian | Bộ xử lý 1 | Bộ xử lý 2 |
|---|---|---|
| 0 đến 2 | A | Nhàn rỗi |
| 2 đến 5 | B | C (đang chạy) |
| 5 đến 6 | Nhàn rỗi | C (tiếp tục) |
| 6 đến 8 | D | Nhàn rỗi |

Tác vụ C kết thúc ở thời điểm 6; D bắt đầu sau khi cả B và C hoàn tất, nên toàn bộ công việc kết thúc ở thời điểm 8. Cận dưới cũng cho:

\[
T_2\ge \max(11/2,8)=8.
\]

Lịch trên đạt cận dưới, do đó `T_2 = 8` trong mô hình lý tưởng. Tốc độ tăng tốc là `11/8 = 1.375`, hiệu suất trên hai bộ xử lý là `1.375/2 = 0.6875`, tức 68.75%. Bộ xử lý thứ hai không thể làm giảm thời gian dưới 8 vì đường găng đã dài 8 đơn vị. Nếu có thêm nhiều bộ xử lý, kết quả vẫn không thể nhanh hơn span.

Ví dụ này cho thấy tổng work lớn hơn span, nhưng chênh lệch không quá lớn. Thuật toán chỉ có mức song song trung bình 1.375; vì vậy việc cấp nhiều bộ xử lý sẽ không giúp ích nhiều nếu không thay đổi cấu trúc phụ thuộc.

## 6. Tính span bằng quy hoạch động trên DAG

Có thể tính span bằng cách duyệt các đỉnh theo thứ tự topo. Gọi `L(v)` là độ dài đường đi dài nhất kết thúc tại đỉnh `v`. Khi đó:

\[
L(v)=w(v)+\max_{u\in pred(v)}L(u),
\]

trong đó `pred(v)` là tập tiền nhiệm trực tiếp của `v`; nếu `v` không có tiền nhiệm thì giá trị lớn nhất được xem là 0. Span của toàn đồ thị là:

\[
S=\max_{v\in V}L(v).
\]

Pseudocode:

```text
function compute_work_and_span(DAG):
    order = topological_sort(DAG)
    work = 0
    for v in DAG.vertices:
        work += weight(v)
        longest[v] = 0

    for v in order:
        longest[v] += weight(v)
        for each edge (v, u):
            longest[u] = max(longest[u], longest[v])

    span = max(longest[v] for v in DAG.vertices)
    return work, span
```

Với danh sách kề, sắp xếp topo và phép tính trên đều có thể thực hiện trong `O(|V| + |E|)` thời gian. Bộ nhớ phụ để lưu thứ tự topo, bậc vào và giá trị đường đi dài nhất là `O(|V|)`, ngoài phần lưu đồ thị. Nếu mỗi cạnh có thêm chi phí truyền dữ liệu, công thức cập nhật phải cộng chi phí cạnh vào đường đi tương ứng.

Sau khi tính `W` và `S`, ta có thể dùng cận dưới để đánh giá một mục tiêu thời gian chạy. Nếu muốn hoàn thành trong `D` đơn vị thời gian, cần ít nhất

\[
P\ge \left\lceil\frac{W}{D}\right\rceil
\]

bộ xử lý theo giới hạn work, đồng thời phải có `S ≤ D`. Nếu `S > D`, không số lượng bộ xử lý nào đủ để đạt mục tiêu trong mô hình hiện tại; cần rút ngắn đường găng hoặc thay đổi thuật toán.

## 7. Cách xây dựng đồ thị từ chương trình

Khi chuyển một thuật toán hoặc chương trình thành DAG, cần xác định ranh giới tác vụ đủ rõ để biết đầu vào, đầu ra và hiệu ứng của từng tác vụ.

1. **Chọn đơn vị công việc.** Có thể là một phép tính lớn, một khối dữ liệu, một phần tử độc lập hoặc một giai đoạn của pipeline. Đơn vị quá nhỏ làm tăng chi phí quản lý; đơn vị quá lớn che khuất cơ hội song song.
2. **Ghi rõ dữ liệu và hiệu ứng.** Với mỗi tác vụ, liệt kê dữ liệu đọc, dữ liệu tạo ra, vị trí ghi và hiệu ứng bên ngoài như cập nhật tệp hay gửi thông điệp.
3. **Thêm cạnh cần thiết.** Nối tác vụ tạo dữ liệu với tác vụ tiêu thụ dữ liệu; biểu diễn thứ tự bắt buộc do điều kiện, đồng bộ hoặc hiệu ứng phụ.
4. **Kiểm tra chu trình.** Nếu đồ thị có chu trình, xem lại quan hệ phụ thuộc, ranh giới giữa các vòng lặp hoặc cách mô hình hóa trạng thái.
5. **Tìm tập sẵn sàng và đường găng.** Duyệt topo để xác định tác vụ có thể bắt đầu; tính work và span để đánh giá giới hạn song song.
6. **Bổ sung chi phí thực tế.** Ước lượng thời gian tạo tác vụ, truyền dữ liệu, đồng bộ, truy cập bộ nhớ và tranh chấp tài nguyên nếu chúng đáng kể.

Khi lập lịch, một bộ lập lịch đơn giản có thể duy trì hàng đợi các tác vụ sẵn sàng. Khi một tác vụ hoàn tất, bộ lập lịch giảm số tiền nhiệm chưa hoàn tất của các tác vụ kế tiếp; tác vụ nào có số tiền nhiệm còn lại bằng 0 được đưa vào hàng đợi. Mỗi bộ xử lý rảnh lấy một tác vụ từ hàng đợi. Cách làm này bảo đảm thứ tự phụ thuộc, nhưng chất lượng lịch còn phụ thuộc vào chính sách chọn tác vụ, cân bằng tải và chi phí điều phối.

## 8. Granularity và phụ thuộc thừa

**Granularity** là kích thước công việc của mỗi tác vụ. Chia nhỏ thường làm tăng số cơ hội chạy đồng thời, nhưng mỗi tác vụ có thể phát sinh chi phí tạo, đưa vào hàng đợi, đồng bộ và trao đổi dữ liệu. Nếu chi phí điều phối gần bằng hoặc lớn hơn chi phí tính toán, việc chia nhỏ có thể làm chương trình chậm hơn.

Ngược lại, tác vụ quá lớn có thể giữ nhiều công việc độc lập trong cùng một đơn vị tuần tự. Khi đó, số tác vụ sẵn sàng ít, một số bộ xử lý phải nhàn rỗi và span có thể cao hơn mức cần thiết. Một thiết kế tốt chọn kích thước tác vụ đủ lớn để bù chi phí điều phối, đồng thời đủ nhỏ để phân phối tải tương đối đều.

Phụ thuộc thừa cũng làm giảm khả năng đồng thời. Ví dụ, hai tác vụ xử lý hai vùng dữ liệu khác nhau nhưng dùng chung một biến tạm có thể bị buộc chạy tuần tự. Nếu có thể cấp biến tạm riêng cho từng tác vụ hoặc dùng dữ liệu bất biến, ta có thể loại bỏ cạnh không cần thiết. Tuy nhiên, không được xóa cạnh chỉ vì muốn tăng song song: nếu cạnh bảo vệ giá trị dữ liệu hoặc hiệu ứng phụ, xóa nó có thể tạo ra race condition và kết quả không xác định.

Phép rút gọn theo cây minh họa cách thay đổi cấu trúc đồ thị. Giả sử cần cộng `n` số:

- Cộng tuần tự tạo một chuỗi phụ thuộc dài, có span `O(n)`.
- Chia dữ liệu thành các nhóm, tính tổng từng nhóm đồng thời rồi ghép theo cây cân bằng có thể giảm span của bước ghép xuống `O(log n)`, nếu phép toán kết hợp được và có đủ tài nguyên.

Với số thực dấu phẩy động, phép cộng không hoàn toàn kết hợp do sai số làm tròn. Thay đổi thứ tự cộng có thể làm kết quả khác đôi chút. Vì vậy, việc tái cấu trúc DAG cần xét cả yêu cầu về độ chính xác và tính xác định của kết quả.

## 9. Những yếu tố nằm ngoài đồ thị phụ thuộc cơ bản

DAG cơ bản mô tả thứ tự logic. Nó chưa tự động phản ánh đầy đủ hiệu năng của một máy thật:

- **Giới hạn bộ xử lý:** số tác vụ sẵn sàng có thể lớn hơn số bộ xử lý, nên chúng phải chờ được lập lịch.
- **Cân bằng tải:** các tác vụ có thời gian rất khác nhau có thể khiến một bộ xử lý còn việc trong khi bộ khác đã rảnh.
- **Chi phí truyền dữ liệu:** tác vụ trên các lõi hoặc nút khác nhau có thể phải gửi dữ liệu qua bộ nhớ chung hay mạng. Nếu chi phí này lớn, cần gắn trọng số cho cạnh hoặc mô hình hóa thao tác truyền thành tác vụ.
- **Bộ nhớ và I/O:** nhiều tác vụ cùng truy cập bộ nhớ có thể tranh chấp băng thông, gây cache miss hoặc tăng số lần đọc ghi.
- **Đồng bộ và khóa:** chờ khóa, barrier và thao tác nguyên tử có thể tạo thời gian chờ không thể hiện trong trọng số tính toán ban đầu.
- **Tạo và hủy tác vụ:** một đồ thị có quá nhiều đỉnh nhỏ có thể tốn nhiều thời gian quản lý hơn thời gian tính toán.

Vì vậy, `W` và `S` nên được xem là công cụ phân tích cấu trúc và cận lý tưởng. Khi đo trên hệ thống thật, cần so sánh thời gian chạy với cận dự đoán, ghi nhận mức sử dụng CPU, băng thông bộ nhớ, thời gian chờ đồng bộ và chi phí truyền dữ liệu để tìm nút thắt thực tế.

## 10. Lỗi thường gặp khi đọc và phân tích DAG

- **Coi mọi tác vụ khác nhau là độc lập.** Hai tác vụ có thể cùng đọc hoặc ghi trạng thái dùng chung. Cần kiểm tra dữ liệu và hiệu ứng phụ trước khi cho chạy đồng thời.
- **Bỏ qua phụ thuộc gián tiếp.** Nếu `A → B → C`, thì `C` vẫn phụ thuộc vào việc hoàn tất `A`, dù không có cạnh trực tiếp.
- **Nhầm số tác vụ sẵn sàng với mức song song tổng thể.** Mức đồng thời tại một thời điểm không thay thế cho phân tích đường găng.
- **Chỉ tối ưu tổng work.** Giảm `W` có thể không giảm thời gian nếu span `S` vẫn là nút thắt; ngược lại, giảm span bằng cách tạo quá nhiều tác vụ có thể làm `W` tăng do chi phí điều phối.
- **Giả định thêm bộ xử lý luôn tăng tốc tuyến tính.** Khi `P` vượt mức song song hữu ích hoặc tài nguyên dùng chung bị bão hòa, hiệu suất tăng thêm sẽ giảm.
- **Bỏ qua chi phí giao tiếp.** Hai tác vụ độc lập nhưng trao đổi lượng dữ liệu lớn có thể không đáng chạy trên các nút khác nhau.
- **Xóa cạnh để “tăng song song” mà không chứng minh tính đúng đắn.** Mọi cạnh bị loại bỏ phải được chứng minh là không cần thiết đối với dữ liệu, điều khiển và hiệu ứng quan sát được.

## 11. Quy trình đánh giá một thiết kế song song

Khi xem xét một thuật toán, có thể dùng quy trình sau:

1. Vẽ DAG từ các bước tính toán và ràng buộc dữ liệu.
2. Kiểm tra đồ thị không có chu trình và mọi cạnh đều có lý do rõ ràng.
3. Gán chi phí cho tác vụ; tính `W`, `S` và `W/S`.
4. So sánh số bộ xử lý dự kiến với mức song song trung bình; kiểm tra cận dưới `max(W/P, S)`.
5. Xem xét liệu có thể giảm đường găng bằng cách chia việc, cân bằng cây ghép hoặc thay đổi thứ tự tính toán.
6. Ước lượng chi phí tạo tác vụ, truyền dữ liệu và đồng bộ.
7. Đo thực nghiệm trên nhiều kích thước đầu vào và số bộ xử lý; đối chiếu với dự đoán để tìm nguyên nhân chênh lệch.

Kết quả phân tích cần nêu rõ giả định. Chẳng hạn, “span bằng 8” chỉ có ý nghĩa khi trọng số tác vụ được đo theo cùng một đơn vị và chưa tính chi phí truyền dữ liệu. Khi báo cáo, nên ghi cả mô hình chi phí, số bộ xử lý, work, span, mức song song trung bình và các chi phí bị bỏ qua.

## 12. Tự kiểm tra

**Câu 1.** Trong DAG, cạnh `u → v` có ý nghĩa gì?

**Đáp án:** Tác vụ `v` phải chờ tác vụ `u` hoàn thành. Cạnh thể hiện ràng buộc thứ tự, thường do phụ thuộc dữ liệu, điều khiển hoặc đồng bộ.

**Câu 2.** Một đồ thị có work `W = 120` và span `S = 15`. Với 4 bộ xử lý, cận dưới thời gian chạy là bao nhiêu?

**Đáp án:** `T_4 ≥ max(120/4, 15) = 30`. Dù đường găng chỉ dài 15, năng lực tổng cộng của 4 bộ xử lý yêu cầu ít nhất 30 đơn vị thời gian.

**Câu 3.** Nếu tăng số bộ xử lý từ 8 lên 32 nhưng mức song song trung bình `W/S = 6`, có thể kỳ vọng tăng tốc tuyến tính không?

**Đáp án:** Không. Mức song song trung bình chỉ là 6, nên cận trên tốc độ tăng tốc do cấu trúc DAG là `W/S = 6`. Tăng số bộ xử lý vượt mức này không loại bỏ được giới hạn đường găng.

**Câu 4.** Hai tác vụ không có đường đi phụ thuộc giữa chúng. Có thể kết luận chúng chắc chắn chạy đồng thời không?

**Đáp án:** Không. Chúng không bị ràng buộc thứ tự trong DAG, nhưng vẫn cần bộ xử lý rảnh và tài nguyên phù hợp. Khóa dùng chung, băng thông bộ nhớ hoặc giới hạn thiết bị có thể khiến chúng phải chờ.

**Câu 5.** Vì sao cần thận trọng khi chia một phép cộng tuần tự thành cây giảm song song?

**Đáp án:** Cây giảm có thể rút ngắn span, nhưng làm thay đổi thứ tự phép cộng. Với số thực dấu phẩy động, sai số làm tròn có thể khiến kết quả khác; ngoài ra, tạo tác vụ và ghép kết quả cũng có chi phí.

## Kết luận

Đồ thị tác vụ biểu diễn các ràng buộc thứ tự quyết định phần nào của thuật toán có thể thực hiện đồng thời. Phân tích work cho biết tổng lượng công việc, span cho biết đường găng và tỷ số `W/S` ước lượng mức song song trung bình mà cấu trúc thuật toán cung cấp. Khi kết hợp các đại lượng này với chi phí chia việc, đồng bộ, truyền dữ liệu và giới hạn tài nguyên, ta có cơ sở để thiết kế, so sánh và giải thích hiệu năng của thuật toán song song.
