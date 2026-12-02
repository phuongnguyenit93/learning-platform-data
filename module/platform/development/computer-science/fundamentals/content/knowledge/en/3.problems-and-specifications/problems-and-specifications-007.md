# Lời giải chính xác, lời giải gần đúng và kết quả có tính xác suất

> **Chương:** Bài toán và đặc tả  
> **Phạm vi:** COMPUTER_SCIENCE_FUNDAMENTALS — nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Một lời giải “cho ra kết quả” chưa đủ để kết luận nó **đúng**. Khi tìm đường đi, kết quả có thể là một đường hợp lệ nhưng chưa ngắn nhất. Khi tính một đại lượng liên tục, máy tính có thể trả số gần đúng do giới hạn biểu diễn. Khi lấy mẫu dữ liệu, kết luận có thể đúng với xác suất cao nhưng không chắc chắn trong mọi lần chạy. Ba tình huống ấy có những **loại cam kết chất lượng** khác nhau.

Bài học này phân biệt **lời giải chính xác**, **lời giải gần đúng** và **kết quả có tính xác suất**; đưa ra cách mô tả bảo đảm bằng logic và toán học, rồi áp dụng vào thuật toán, cấu trúc dữ liệu, thống kê và hệ thống thực tế. Một nhận thức quan trọng: **“chính xác/gần đúng”** nói về mức chất lượng kết quả, còn **“xác suất”** thường nói về cách tạo kết quả hoặc mức tin cậy của bảo đảm. Các thuộc tính đó có thể đồng thời xuất hiện trong cùng một thuật toán.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đặc tả bài toán bằng đầu vào, đầu ra, tiền điều kiện, ràng buộc khả thi và tiêu chí chất lượng; phân biệt **hợp lệ** với **tối ưu**.
2. Phát biểu bảo đảm đúng tuyệt đối, bảo đảm sai số cộng/tương đối, tỷ lệ xấp xỉ và xác suất thất bại.
3. Giải thích vì sao một thuật toán chính xác vẫn có thể không thực dụng khi dữ liệu lớn; khi nào nên cân nhắc gần đúng.
4. Phân biệt thuật toán ngẫu nhiên **Las Vegas** và **Monte Carlo**, lỗi một phía và lỗi hai phía.
5. Đọc và vận dụng phát biểu như “xác suất ít nhất 95% để sai số không vượt quá 0,1”, cùng các giả định cần thiết.
6. Thiết kế thử nghiệm và kiểm tra giúp đánh giá lời giải mà không nhầm kết quả thực nghiệm với chứng minh.

## 2. Đặc tả bài toán trước khi chọn loại lời giải

### 2.1. Đầu vào, đầu ra và điều kiện đúng

Xét một bài toán tối ưu hóa: đầu vào là đối tượng x thuộc miền hợp lệ D; mỗi x xác định tập lời giải khả thi S(x) và hàm chi phí c(x, s). Với bài toán **cực tiểu hóa**, giá trị tối ưu là:

\[
\operatorname{OPT}(x)=\min_{s\in S(x)} c(x,s).
\]

Lời giải có thể được đánh giá ở ít nhất hai mức:

- **Khả thi (feasible):** s thuộc S(x), nghĩa là thỏa các ràng buộc bắt buộc.
- **Tối ưu (optimal):** s khả thi và c(x, s) = OPT(x).

Ví dụ, ở bài toán tìm đường ngắn nhất, một dãy cạnh nối từ A đến B có thể là đường đi **hợp lệ**, nhưng chưa chắc là đường đi **ngắn nhất**. Việc thuật toán luôn trả một đường hợp lệ là một cam kết khác với việc luôn trả đường tối ưu.

Không phải bài toán nào cũng là tối ưu hóa: bài toán quyết định có thể chỉ yêu cầu **có/không**, bài toán liệt kê yêu cầu tìm các đối tượng, còn bài toán ước lượng cần dự đoán một giá trị chưa biết. Khi không có hàm mục tiêu, phải định nghĩa tiêu chí đúng theo dạng bài toán tương ứng.

### 2.2. Bản đặc tả tối thiểu

Trước khi viết thuật toán, hãy trả lời:

| Thành phần | Câu hỏi | Ví dụ: chọn điểm đặt bộ cảm biến |
| --- | --- | --- |
| Miền đầu vào | Dữ liệu nào được chấp nhận? | Tập vị trí có thể đặt và tập khu vực cần theo dõi |
| Đầu ra | Thuật toán phải trả gì? | Tập vị trí được chọn |
| Ràng buộc cứng | Điều gì không được vi phạm? | Mọi khu vực đều được phủ |
| Mục tiêu | “Tốt hơn” nghĩa là gì? | Càng ít thiết bị càng tốt |
| Tài nguyên | Có bao nhiêu thời gian, bộ nhớ? | Phản hồi trong một giây |
| Chất lượng | Cần tối ưu hay chấp nhận mức sai lệch? | Chi phí không quá hai lần tối ưu |
| Rủi ro | Nếu kết quả không đạt thì sao? | Sai có thể bỏ sót khu vực quan trọng |
| Xác suất | Có chấp nhận rủi ro ngẫu nhiên không? | Xác suất vượt sai số dưới 1% |

Nếu không tách **điều kiện cứng** khỏi **mục tiêu có thể đánh đổi**, một thuật toán gần đúng dễ bị hiểu nhầm là được phép trả lời không hợp lệ. Trong nhiều bài toán xấp xỉ tổ hợp, kết quả **vẫn phải khả thi tuyệt đối**; chỉ chất lượng so với tối ưu được phép lệch.

### 2.3. Phát biểu bằng lượng từ

Giả sử A là thuật toán xác định, F là tập đầu ra đúng cho một đầu vào:

- **Đúng tuyệt đối:** với mọi đầu vào hợp lệ x, A(x) thuộc F(x).
- **Tối ưu tuyệt đối:** với mọi x, A(x) khả thi và c(x, A(x)) = OPT(x).
- **Gần đúng có bảo đảm:** với mọi x, A(x) khả thi và thỏa một bất đẳng thức chất lượng đã định nghĩa.
- **Có bảo đảm xác suất:** với mọi x hợp lệ, xác suất theo sự ngẫu nhiên của thuật toán để kết quả thỏa tiêu chí là ít nhất 1 − δ.

Từ “**mọi**” rất quan trọng: một thuật toán chỉ chạy tốt trên vài ví dụ chưa có bảo đảm cho mọi trường hợp hợp lệ. Ngược lại, phát biểu xác suất luôn cần xác định **xác suất theo nguồn ngẫu nhiên nào**, được áp dụng cho đầu vào nào và đang đo lỗi gì.

## 3. Ba kiểu cam kết: quan hệ và khác biệt

| Loại kết quả | Cam kết thường thấy | Có dùng ngẫu nhiên không? | Ví dụ |
| --- | --- | --- | --- |
| Chính xác, xác định | Mỗi đầu vào hợp lệ luôn nhận kết quả đúng/tối ưu | Không bắt buộc | Thuật toán duyệt hết phương án; Dijkstra với trọng số không âm |
| Gần đúng, xác định | Luôn khả thi và sai lệch nằm trong giới hạn được chứng minh | Không bắt buộc | Thuật toán phủ đỉnh đạt hệ số 2 |
| Chính xác, ngẫu nhiên | Đáp án luôn đúng nhưng thời gian/số bước có thể ngẫu nhiên | Có | Quicksort chọn chốt ngẫu nhiên, sắp xếp đúng ở mọi lần chạy |
| Kết quả xác suất | Có thể sai nhưng xác suất sai được giới hạn dưới giả định rõ ràng | Thường có | Kiểm tra tính nguyên tố kiểu Monte Carlo |
| Ước lượng bằng mẫu | Giá trị gần đúng với độ tin cậy xác định | Có hoặc phụ thuộc dữ liệu ngẫu nhiên | Ước lượng số π bằng lấy mẫu |

Hai trục cần phân biệt:

1. **Mức chính xác:** trả kết quả đúng tuyệt đối, lời giải khả thi không tối ưu, hay giá trị ước lượng với sai số.
2. **Cơ chế và độ tin cậy:** thuật toán xác định hay có dùng ngẫu nhiên; bảo đảm đúng cho mọi lần chạy hay chỉ với xác suất được định lượng.

Một thuật toán có thể **vừa gần đúng vừa ngẫu nhiên**. Chẳng hạn, mỗi lần lấy mẫu trả một ước lượng khác nhau và ta chứng minh rằng với xác suất ít nhất 99%, sai số tuyệt đối dưới một ngưỡng. Tương tự, thuật toán ngẫu nhiên có thể cho **đáp án chính xác trong mọi lần chạy**, chỉ thời gian chạy khác nhau.

**Đừng trộn lẫn các nguồn bất định:** dữ liệu đo có nhiễu, hệ thống mạng có thể gặp lỗi, và thuật toán tự rút số ngẫu nhiên là ba hiện tượng khác nhau. Chúng có thể tác động đến cùng một kết quả nhưng cần được đặc tả và kiểm chứng riêng.

## 4. Lời giải chính xác: bảo đảm và chi phí

### 4.1. Đúng hoàn toàn có nghĩa là gì?

Với bài toán quyết định, thuật toán chính xác trả câu trả lời đúng cho mọi đầu vào trong miền xác định. Với bài toán tối ưu hóa, thuật toán chính xác phải tìm được nghiệm tối ưu nếu bài toán có nghiệm, hoặc thông báo đúng khi không có nghiệm. Độ chính xác luôn gắn với **đặc tả**: không thể kết luận “đúng” khi chưa nêu đầu vào, quy tắc hợp lệ, tiêu chí tối ưu và trường hợp không có lời giải.

Thuật toán chính xác có thể rất hiệu quả. Ví dụ, **BFS** tìm đường đi ít cạnh nhất trong đồ thị không trọng số; **Dijkstra** tìm đường ngắn nhất khi các trọng số cạnh không âm, nếu được cài đặt đúng. Tuy nhiên, với một số bài toán tối ưu tổ hợp, phương pháp chính xác tổng quát đã biết có thể tốn thời gian tăng rất nhanh.

### 4.2. Ví dụ xuyên suốt: phủ đỉnh nhỏ nhất

Cho một **đồ thị vô hướng đơn**, gồm n đỉnh đánh số 0 đến n−1 và danh sách cạnh E. Một tập đỉnh C gọi là **phủ đỉnh (vertex cover)** nếu với mọi cạnh (u, v), ít nhất một trong u hoặc v thuộc C. Mục tiêu là chọn C có số đỉnh nhỏ nhất.

Ứng dụng mô hình: nếu mỗi cạnh biểu diễn một quan hệ cần được giám sát tại ít nhất một đầu mối, cần chọn số đầu mối ít nhất để giám sát toàn bộ các quan hệ.

Đây là bài toán tối ưu hóa, tách bạch rõ hai yêu cầu:

- **Khả thi:** mỗi cạnh được phủ bởi ít nhất một đỉnh đã chọn.
- **Tối ưu:** tổng số đỉnh đã chọn nhỏ nhất trong mọi tập khả thi.

Một lời giải chính xác đơn giản là liệt kê toàn bộ các tập con đỉnh và giữ tập khả thi nhỏ nhất. Mã Python 3.10+ minh họa:

~~~python
def minimum_vertex_cover(
    n: int, edges: list[tuple[int, int]]
) -> set[int]:
    # Giả định: n >= 0; đồ thị vô hướng đơn;
    # các đầu mút là số nguyên trong [0, n).
    best = set(range(n))  # Chọn mọi đỉnh luôn là một phủ đỉnh.

    for mask in range(1 << n):
        if mask.bit_count() >= len(best):
            continue

        feasible = all(
            ((mask >> u) & 1) or ((mask >> v) & 1)
            for u, v in edges
        )
        if feasible:
            best = {v for v in range(n) if (mask >> v) & 1}

    return best


edges = [(0, 1), (1, 2), (2, 3)]
assert len(minimum_vertex_cover(4, edges)) == 2
~~~

**Chứng minh ngắn:** mọi tập đỉnh là một cấu hình bit trong khoảng từ 0 đến 2^n−1, do đó vòng lặp xét được tất cả ứng viên. Ta chỉ bỏ ứng viên có kích thước không nhỏ hơn phương án tốt nhất đã biết, nên không bỏ lỡ nghiệm *tốt hơn*. Khi tìm được phủ đỉnh nhỏ hơn, thuật toán cập nhật best. Kết thúc, best là một tập phủ có kích thước tối thiểu.

**Độ phức tạp:** có 2^n ứng viên; với mã minh họa, mỗi ứng viên có thể phải đếm bit, kiểm tra m cạnh và tạo tập tối đa n đỉnh. Cận thời gian đơn giản là **O(2^n(n + m))**, bộ nhớ phụ **O(n)** ngoài danh sách cạnh, không tính chi phí biểu diễn số nguyên mask. Với n lớn, 2^n tăng quá nhanh; tính đúng và tính thực dụng là hai vấn đề khác nhau.

Đây là ví dụ có chủ đích về cách **giải chính xác bằng vét cạn**, không khẳng định mọi bài toán đều phải vét cạn hoặc không có phương pháp chính xác tốt hơn. Có thể cải thiện bằng nhánh-cận, cắt tỉa, quy hoạch động trên cấu trúc đặc biệt hoặc tận dụng ràng buộc miền đầu vào.

### 4.3. Chính xác trong mô hình toán và chính xác trên máy

Một thuật toán được chứng minh đúng trong mô hình toán học vẫn có thể hiện thực sai do **tràn số, làm tròn dấu phẩy động, lỗi chỉ số, dữ liệu đầu vào không hợp lệ hoặc lỗi đồng thời**. Ví dụ, so sánh hai tổng số thực rất gần nhau bằng float có thể cho kết quả khác tính toán số học chính xác.

Vì vậy, bảo đảm phải ghi cả **giả định về kiểu dữ liệu và phép toán**. Nếu bài toán yêu cầu kết quả đúng tuyệt đối trên số nguyên, nên dùng kiểu đủ miền giá trị hoặc cơ chế số nguyên chính xác; nếu cần tính toán số thực được kiểm soát, phải mô tả và giới hạn sai số số học.

## 5. Lời giải gần đúng: trả lời đủ tốt với giới hạn định lượng

### 5.1. Phân biệt thuật toán xấp xỉ và heuristic

**Thuật toán xấp xỉ có bảo đảm (approximation algorithm)** thường trả một nghiệm khả thi và kèm chứng minh chất lượng so với tối ưu. Với bài toán cực tiểu có chi phí không âm và hệ số α ≥ 1:

\[
c(x,A(x)) \le \alpha\,\operatorname{OPT}(x)
\quad\text{với mọi đầu vào hợp lệ }x.
\]

Với bài toán cực đại có giá trị tối ưu không âm, một cách biểu diễn tương ứng là:

\[
c(x,A(x)) \ge \frac{\operatorname{OPT}(x)}{\alpha}.
\]

Khi OPT = 0, tỷ số chia trực tiếp cho OPT có thể không xác định; phát biểu bằng **bất đẳng thức** giúp tránh nhầm lẫn. Các công thức trên phù hợp với bối cảnh mục tiêu không âm và phải được điều chỉnh cho bài toán có giá trị âm hoặc tiêu chí khác.

**Heuristic** cũng tìm phương án được kỳ vọng là tốt, thường rất hữu dụng thực tế, nhưng **không tự có bảo đảm tỷ lệ** nếu chưa được chứng minh. “Chạy ra kết quả đẹp trong 100 bộ dữ liệu thử” là bằng chứng thực nghiệm, không phải chứng minh cho mọi đầu vào.

### 5.2. Ví dụ thuật toán phủ đỉnh xấp xỉ hệ số 2

Với đồ thị vô hướng đơn không có khuyên (self-loop), duyệt từng cạnh. Nếu cả hai đầu mút của cạnh đều chưa nằm trong tập phủ, thêm **cả hai đỉnh** vào tập phủ:

~~~python
def vertex_cover_two_approx(
    n: int, edges: list[tuple[int, int]]
) -> set[int]:
    # Giả định đầu mút hợp lệ, đồ thị đơn, không có khuyên.
    cover: set[int] = set()

    for u, v in edges:
        if u not in cover and v not in cover:
            cover.add(u)
            cover.add(v)
    return cover


edges = [(0, 1), (1, 2), (2, 3)]
approx = vertex_cover_two_approx(4, edges)
assert approx == {0, 1, 2, 3}
assert len(approx) <= 2 * len(minimum_vertex_cover(4, edges))
~~~

**Vì sao khả thi?** Khi xét một cạnh, hoặc nó đã có ít nhất một đầu mút trong cover, hoặc cả hai đầu mút được thêm. Khi duyệt hết, mọi cạnh đều được phủ.

**Vì sao không quá hai lần tối ưu?** Gọi k là số cạnh khiến thuật toán thêm hai đỉnh. Các cạnh ấy đôi một không chung đỉnh: sau khi chọn một cạnh, mọi cạnh chạm một đỉnh đã chọn sẽ không được chọn thêm. Chúng tạo thành một **matching** gồm k cạnh. Bất kỳ phủ đỉnh nào cũng phải chứa ít nhất một đầu mút của **mỗi cạnh trong matching**, vì các cạnh này rời nhau nên nghiệm tối ưu có ít nhất k đỉnh. Thuật toán lấy đúng 2k đỉnh, do đó:

\[
|\text{cover}|=2k\le 2|\text{cover tối ưu}|.
\]

Với đồ thị không có cạnh, cả hai phía đều bằng 0 và bất đẳng thức vẫn đúng. Thứ tự duyệt cạnh có thể ảnh hưởng kết quả, nhưng **bảo đảm hệ số 2 không phụ thuộc thứ tự**. Trên đường đi 0–1–2–3 trong ví dụ, thuật toán chọn cả bốn đỉnh trong khi tối ưu chỉ cần hai, cho thấy chênh lệch hai lần có thể thực sự xảy ra.

Với giả định tra cứu và thêm vào Python set có chi phí trung bình O(1), thuật toán duyệt m cạnh tốn **O(m) thời gian trung bình**, **O(n) bộ nhớ phụ**. Ví dụ này áp dụng cho **phủ đỉnh không trọng số**; không được áp dụng nguyên bảo đảm ấy cho phiên bản mỗi đỉnh có chi phí khác nhau.

### 5.3. Các thước đo sai lệch

Không phải mọi bài toán gần đúng đều dùng tỷ lệ xấp xỉ. Những dạng phổ biến:

| Thước đo | Công thức minh họa | Phù hợp khi |
| --- | --- | --- |
| Sai số tuyệt đối | \(|\widehat v-v|\le\varepsilon\) | Đại lượng có đơn vị và ngưỡng chấp nhận rõ |
| Sai số tương đối | \(|\widehat v-v|\le\varepsilon |v|\) | Muốn sai số tỷ lệ với độ lớn, v khác 0 |
| Hệ số xấp xỉ | \(c(A(x))\le\alpha\operatorname{OPT}(x)\) | Bài toán tối ưu tổ hợp cực tiểu không âm |
| Sai lệch theo chuẩn | \(\|\widehat{\mathbf v}-\mathbf v\|\le\varepsilon\) | Đầu ra dạng vector, ma trận, tín hiệu |
| Thỏa ràng buộc mềm | Mức phạt vi phạm không quá ngưỡng | Bài toán cho phép đánh đổi ràng buộc |

Sai số tương đối không phù hợp khi giá trị thật bằng 0 hoặc rất gần 0; khi đó nên nêu thêm sai số tuyệt đối hoặc mẫu số chuẩn hóa được định nghĩa rõ. Sai lệch trong **giá trị mục tiêu** cũng khác với khoảng cách giữa hai **phương án**: hai nghiệm rất khác nhau vẫn có thể có chi phí ngang nhau.

### 5.4. Khi nào gần đúng có ích?

Gần đúng thường đáng cân nhắc khi:

- Bài toán tối ưu tổng quát có chi phí chính xác quá cao với kích thước thực tế.
- Có hạn chót phản hồi nghiêm ngặt, như lập lịch, đề xuất phương án hoặc xử lý trực tuyến.
- Bản chất dữ liệu đã có sai số đo đạc nên chi phí tìm tối ưu tuyệt đối không đem lại lợi ích tương xứng.
- Có định nghĩa chất lượng và ngưỡng sai lệch phù hợp yêu cầu nghiệp vụ.

Nhưng kết quả gần đúng **không mặc nhiên hợp lệ**: trước hết phải kiểm tra những ràng buộc cứng. Trong hệ thống điều khiển hoặc quyết định có tác động lớn, “gần đúng” chỉ chấp nhận được khi phạm vi sai lệch đã được phân tích cho từng rủi ro cụ thể.

## 6. Kết quả có tính xác suất: điều gì là ngẫu nhiên?

### 6.1. Thuật toán ngẫu nhiên và phép thử nội bộ

Một **thuật toán ngẫu nhiên (randomized algorithm)** dùng các lựa chọn ngẫu nhiên trong lúc xử lý. Với cùng đầu vào x, hai lần chạy có thể chọn các bước khác nhau, có thời gian khác nhau hoặc trả kết quả khác nhau.

Gọi R là chuỗi lựa chọn ngẫu nhiên nội bộ. Thay vì chỉ viết A(x), ta xem kết quả là **A(x, R)**. Một bảo đảm điển hình:

\[
\forall x\in D:\quad
\Pr_R\!\left[A(x,R)\text{ thỏa tiêu chí yêu cầu}\right]
\ge 1-\delta.
\]

Điều này nói rằng **với từng đầu vào hợp lệ đã cố định**, lấy ngẫu nhiên theo đúng mô hình R thì xác suất đáp ứng tiêu chí ít nhất 1−δ. Đây không phải khẳng định chỉ đúng “trung bình trên dữ liệu đầu vào”; nếu bảo đảm chỉ xét đầu vào được lấy từ một phân phối nào đó thì phải nói rõ phân phối ấy.

Thực tế, phần mềm thường dùng **bộ sinh số giả ngẫu nhiên (PRNG)**: một seed cố định cho chuỗi giá trị có thể tái lập. Điều này rất hữu ích cho kiểm thử. Tuy nhiên, chứng minh xác suất thường giả định các lựa chọn đủ độc lập và đồng đều; không được tự động coi mọi PRNG hay mọi cách chọn seed đều thỏa chính xác giả định toán học. Với mục tiêu an toàn mật mã cần nguồn số ngẫu nhiên thích hợp cho mật mã, không dùng PRNG thông thường của bài mô phỏng.

### 6.2. Las Vegas: kết quả luôn đúng, thời gian có thể biến đổi

Thuật toán kiểu **Las Vegas** không cố ý trả kết quả sai: với mỗi lần hoàn tất hợp lệ, kết quả đạt đặc tả. Ngẫu nhiên chỉ tác động đến đường thực thi hoặc chi phí tài nguyên.

Ví dụ: **quicksort chọn chốt ngẫu nhiên**, được cài đặt đúng, luôn sắp xếp chính xác theo quan hệ so sánh cho trước. Sự khác biệt nằm ở các phép chia mảng: số bước so sánh có **kỳ vọng O(n log n)** với lựa chọn chốt ngẫu nhiên đồng đều, nhưng có những chuỗi lựa chọn cho thời gian **O(n²)** trong trường hợp xấu nhất. Bảo đảm về kết quả và bảo đảm về chi phí là hai phát biểu riêng.

Một số thuật toán Las Vegas sử dụng cơ chế thử lại đến khi thành công; khi đó cần phân biệt **xác suất kết thúc**, **kỳ vọng thời gian** và **giới hạn thời gian tối đa**. Kỳ vọng hữu hạn không có nghĩa từng lần chạy đều hoàn tất trước một mốc cố định.

### 6.3. Monte Carlo: giới hạn rủi ro sai kết quả

Thuật toán kiểu **Monte Carlo** thường chạy với ngân sách thời gian/số bước có thể kiểm soát nhưng **có thể trả kết quả sai**, với xác suất sai bị giới hạn theo mô hình.

Chẳng hạn trong kiểm tra tính nguyên tố kiểu **Miller–Rabin** trên số nguyên dương lẻ lớn:

- Nếu một lần kiểm tra tìm được **chứng cứ hợp số** hợp lệ, số đó chắc chắn là hợp số.
- Nếu qua các lượt kiểm tra mà không thấy chứng cứ, kết luận phù hợp là **“có khả năng nguyên tố”**, chưa phải chứng minh nguyên tố tuyệt đối nếu chỉ dựa trên các cơ sở ngẫu nhiên.
- Với số lẻ hợp số và các cơ sở thử độc lập, đồng đều theo giả định chuẩn, xác suất vượt qua k lượt kiểm tra có cận trên **4^(−k)**. Giới hạn phụ thuộc cách chọn cơ sở và điều kiện của thuật toán; không thể áp dụng nếu lấy cơ sở tùy ý hay lặp lại cùng một cơ sở.

Đây là ví dụ của **lỗi một phía (one-sided error)**: “hợp số” là khẳng định chắc chắn nếu đúng phép kiểm tra; “có khả năng nguyên tố” có thể là dương tính giả. Một thuật toán khác có **lỗi hai phía**, nghĩa là cả hai loại câu trả lời đều có thể sai.

### 6.4. So sánh đúng đối tượng

| Cơ chế | Kết quả | Điều có thể biến thiên | Bảo đảm cần ghi |
| --- | --- | --- | --- |
| Xác định chính xác | Luôn đúng theo đặc tả | Thời gian phụ thuộc đầu vào | Điều kiện trước, độ phức tạp |
| Las Vegas | Luôn đúng khi hoàn tất | Thời gian/số bước, thứ tự xử lý | Xác suất kết thúc, kỳ vọng hoặc cận thời gian |
| Monte Carlo | Có thể sai | Kết quả, phép thử nội bộ | Xác suất lỗi và giả định về R |
| Xấp xỉ xác định | Khả thi, không nhất thiết tối ưu | Chất lượng theo đầu vào | Cận sai lệch cho mọi đầu vào |
| Xấp xỉ ngẫu nhiên | Có thể lệch và có biến thiên | Chất lượng theo cả đầu vào và R | Xác suất đạt ngưỡng sai lệch |

Thuật ngữ “Monte Carlo” đôi khi được dùng rộng cho **phương pháp mô phỏng/lấy mẫu để ước lượng**, không nhất thiết chỉ bài toán quyết định đúng/sai. Vì vậy khi đọc tài liệu, hãy nhìn vào phát biểu bảo đảm cụ thể hơn là chỉ tên gọi.

## 7. Ví dụ tính toán xác suất: ước lượng π bằng lấy mẫu

### 7.1. Tạo ước lượng từ thí nghiệm

Chọn ngẫu nhiên độc lập các điểm (X, Y) **đồng đều** trên hình vuông đơn vị [0, 1] × [0, 1]. Xác suất điểm nằm trong một phần tư hình tròn đơn vị là:

\[
p=\Pr(X^2+Y^2\le1)=\frac{\pi}{4}.
\]

Với N điểm, gọi I_i = 1 nếu điểm thứ i nằm trong phần tư hình tròn, ngược lại I_i = 0. Khi ấy:

\[
\widehat{\pi}=\frac4N\sum_{i=1}^{N} I_i.
\]

Đây là một **ước lượng**, không phải biểu diễn chính xác của π. Dưới giả định các điểm thực sự độc lập và đồng đều, **kỳ vọng** của nó bằng π, nghĩa là không chệch:

\[
\mathbb{E}[\widehat{\pi}]
=\frac4N\sum_{i=1}^{N}\mathbb{E}[I_i]
=4p=\pi.
\]

Nhưng **không chệch không có nghĩa mỗi lần chạy đều gần đúng**: một lần thử ít điểm có thể cho kết quả cách xa π. Muốn biết khi nào đủ chính xác, cần định lượng xác suất sai số vượt ngưỡng.

### 7.2. Hiện thực Python đơn giản

~~~python
from random import Random


def estimate_pi(samples: int, seed: int = 0) -> float:
    if samples <= 0:
        raise ValueError("samples must be positive")

    rng = Random(seed)  # PRNG để tái lập thí nghiệm.
    hits = 0
    for _ in range(samples):
        x, y = rng.random(), rng.random()
        if x * x + y * y <= 1.0:
            hits += 1
    return 4.0 * hits / samples


estimate = estimate_pi(10_000, seed=42)
print(estimate)  # Một giá trị gần π; không nhất thiết đúng 3.14159...
~~~

Seed làm kết quả có thể lặp lại khi dùng cùng cách sinh số và môi trường thích hợp, giúp tái hiện lỗi và so sánh phiên bản. Việc seed cố định không biến ước lượng thành đáp án đúng tuyệt đối; chứng minh bên dưới dùng mô hình **các mẫu độc lập, đồng đều lý tưởng**, chứ không khẳng định bộ sinh giả ngẫu nhiên trên máy thỏa đúng mọi giả định thống kê.

### 7.3. Cận sai số theo xác suất

Vì các I_i độc lập, nằm trong [0, 1], bất đẳng thức Hoeffding cho:

\[
\Pr\!\left(
\left|\frac1N\sum_{i=1}^{N}I_i-p\right|
\ge t\right)
\le 2\exp(-2Nt^2).
\]

Thay \(t=\varepsilon/4\), ta có:

\[
\Pr\left(\left|\widehat{\pi}-\pi\right|\ge\varepsilon\right)
\le 2\exp\!\left(-\frac{N\varepsilon^2}{8}\right).
\]

Để bảo đảm xác suất sai số tuyệt đối từ ε trở lên **không vượt δ**, đủ chọn:

\[
N\ge\frac{8}{\varepsilon^2}
\ln\!\left(\frac2\delta\right).
\]

Ví dụ muốn **sai số tuyệt đối dưới 0,1 với xác suất ít nhất 95%**, chọn ε = 0,1 và δ = 0,05. Công thức cho N ≥ 800 ln(40) ≈ 2951,1, nên chọn **ít nhất 2.952 điểm** theo cận này. Đây là **cận đủ mang tính bảo thủ**, không phải số mẫu tối thiểu thực sự và không bảo đảm từng lần thử đều đạt ngưỡng.

Các điều kiện không thể bỏ qua:

- Từng điểm được mô hình hóa là độc lập, đồng đều trên hình vuông.
- Các biến I_i được tính đúng theo sự kiện đã định nghĩa.
- N được chọn theo quy tắc phù hợp trước khi đánh giá xác suất; nếu quan sát kết quả rồi tùy ý dừng/chọn thử nghiệm, cần phân tích cách lấy mẫu thích ứng.
- Sai số được đo theo **giá trị π cố định** và **phân phối của ước lượng ngẫu nhiên**. Nói “95% tin cậy” theo nghĩa tần suất không có nghĩa bản thân π thay đổi ngẫu nhiên giữa các lần thử.

### 7.4. Sai số giảm khi tăng số mẫu

Vì \(\widehat\pi=4\overline I\), với mẫu độc lập:

\[
\operatorname{Var}(\widehat\pi)
=\frac{16p(1-p)}{N}.
\]

Độ lệch chuẩn do lấy mẫu do đó giảm tỷ lệ với **1/√N**. Để cải thiện sai số ngẫu nhiên điển hình khoảng **10 lần**, có thể phải tăng số mẫu khoảng **100 lần** nếu giữ phương pháp. Đây là động lực nghiên cứu kỹ thuật giảm phương sai, lấy mẫu tốt hơn hoặc thuật toán số khác; đơn thuần tăng số mẫu có thể rất tốn chi phí.

## 8. Sai số số học và sai số xấp xỉ không nhất thiết có xác suất

### 8.1. Gần đúng xác định trong tính toán số

Không phải cứ ra số gần đúng là thuật toán dùng ngẫu nhiên. Ví dụ, để tính \(\sqrt2\) bằng **chia đôi (bisection)**, ta biết \(\sqrt2\in[1,2]\). Mỗi bước lấy trung điểm và giữ nửa khoảng chứa nghiệm. Trong số học thực lý tưởng, sau k bước chiều rộng khoảng là \(1/2^k\), nên trung điểm có sai số tuyệt đối **không quá \(1/2^{k+1}\)**.

Với k = 10, sai số theo cận đó không quá 1/2048 ≈ 0,0004883. Đây là **bảo đảm xác định**, không phải “xác suất 99%”. Nhưng khi thực thi bằng float, phép nhân, lấy trung điểm và so sánh cũng chịu làm tròn; cần xem mô hình số học và kiểm soát sai số máy nếu muốn giữ bảo đảm nghiêm ngặt.

### 8.2. Ba nguồn sai số cần ghi riêng

| Nguồn sai số | Vì sao xảy ra? | Cách kiểm soát điển hình |
| --- | --- | --- |
| Xấp xỉ thuật toán | Chủ động chọn nghiệm không tối ưu để tiết kiệm tài nguyên | Chứng minh hệ số/cận sai số |
| Sai số số học | Giới hạn biểu diễn, làm tròn, mất chữ số có nghĩa | Phân tích sai số, chọn kiểu số, số học khoảng |
| Sai số thống kê | Dùng mẫu hữu hạn hoặc dữ liệu có nhiễu | Mô hình lấy mẫu, khoảng tin cậy, phân tích phương sai |

Ví dụ một phép đo nhiệt độ có nhiễu, sau đó được làm tròn và đưa vào thuật toán dự báo gần đúng. Sai số đo, sai số số học và sai số mô hình cùng tồn tại; không thể dùng một cận của thuật toán để bảo đảm thay cho tất cả. Khi kết hợp nhiều nguồn sai số, cần biết chúng **phụ thuộc nhau hay độc lập** và cách chúng lan truyền qua phép tính.

### 8.3. Ngưỡng dừng và tính ổn định

Một thuật toán số có thể dừng khi chênh lệch hai lần lặp dưới ngưỡng, nhưng **hai lần lặp gần nhau không tự chứng minh đáp án gần giá trị thật**: có thể bị kẹt, hội tụ sai hoặc mất chính xác do làm tròn. Cần chứng minh hoặc kiểm chứng điều kiện dừng gắn với sai số cần đo. Khi tính các phép trừ hai số gần nhau, **mất mát chữ số có nghĩa** cũng có thể làm kết quả kém tin cậy dù mỗi toán tử đều được thực hiện đúng theo chuẩn máy.

## 9. Viết hợp đồng xác suất đủ chính xác

### 9.1. Sai số ε và mức thất bại δ

Một phát biểu chuẩn với thuật toán ước lượng:

\[
\forall x\in D,\quad
\Pr_R\!\left(
|\widehat f(x,R)-f(x)|\le\varepsilon
\right)\ge1-\delta.
\]

Ở đây:

- **ε (epsilon)**: dung sai cho phép; cần đơn vị hoặc công thức cụ thể (tuyệt đối, tương đối, theo chuẩn...).
- **δ (delta)**: giới hạn xác suất **không đạt tiêu chí**, theo đúng mô hình xác suất.
- **D**: miền đầu vào bảo đảm được áp dụng.
- **R**: nguồn ngẫu nhiên được giả định, bao gồm điều kiện độc lập và phân phối nếu có.
- **f(x)**: mục tiêu cần ước lượng; định nghĩa nó rõ ràng trước khi đo sai số.

Nếu δ = 0,01, phát biểu là **xác suất không đáp ứng tiêu chí không quá 1% trên mỗi lần thực hiện được mô hình hóa**. Nó không tự nói rằng “cứ 100 lần sẽ đúng chính xác 99 lần”, cũng không tự bảo đảm rủi ro của 100 lần chạy cộng lại vẫn là 1%.

### 9.2. Xác suất lỗi một phía, hai phía và trường hợp không có lỗi

Giả sử một bộ lọc trả lời “có trong tập” hoặc “không trong tập”:

- **Dương tính giả:** báo “có” nhưng phần tử không thuộc tập.
- **Âm tính giả:** báo “không” nhưng phần tử thực sự thuộc tập.

Một **Bloom filter** chuẩn chỉ thêm và tra cứu, với cách băm và cài đặt nhất quán, có tính chất **không âm tính giả đối với phần tử đã thêm**; nhưng có thể dương tính giả khi một phần tử chưa thêm tình cờ trùng các bit đã bật. Tỷ lệ dương tính giả phụ thuộc kích thước bộ lọc, số phần tử và các hàm băm; tỷ lệ thường được phân tích theo giả định phân bố băm. Nếu xóa trực tiếp bit khỏi Bloom filter chuẩn, tính chất không âm tính giả có thể bị phá vỡ.

Vì vậy Bloom filter thường dùng để **loại nhanh các trường hợp chắc chắn không có**, rồi tra cứu dữ liệu gốc khi nó báo “có thể có”. Đưa kết quả “có thể có” thành quyết định cấp quyền truy cập sẽ là lỗi thiết kế nghiêm trọng.

### 9.3. Gộp rủi ro và lặp phép thử

Giả sử mỗi lần của một phép kiểm tra có xác suất lỗi không quá δ. Với k phép kiểm tra, **bất đẳng thức hợp (union bound)** cho xác suất ít nhất một lần lỗi **không quá kδ**, kể cả khi các lỗi có phụ thuộc. Đây là cận trên, không phải khẳng định tỷ lệ lỗi thực bằng kδ.

Nếu thiết kế cách kết hợp nhiều lần chạy độc lập, có thể giảm rủi ro theo quy tắc đã chứng minh. Ví dụ với kiểm tra một phía cho phép nhận diện chứng cứ chắc chắn, nhiều lượt chọn ngẫu nhiên độc lập có thể giảm xác suất bỏ sót. Nhưng **chỉ lặp lại cùng seed/cùng dữ liệu hoặc gộp tùy tiện** không tự cải thiện bảo đảm.

Khi chạy nhiều kiểm định thống kê hoặc đưa ra nhiều quyết định từ cùng dữ liệu, còn phải xem **phụ thuộc giữa phép thử, nhiều phép so sánh và cách chọn ngưỡng**. Một cận xác suất đúng cho một câu hỏi không mặc nhiên áp dụng cho mọi câu hỏi thay đổi sau khi xem kết quả.

## 10. Chọn loại lời giải theo đặc tả và nguồn lực

Từ góc nhìn kỹ thuật, lựa chọn phương pháp phải bắt đầu bằng **điều kiện nghiệp vụ không được vi phạm**, rồi mới xem mức tối ưu, thời gian, bộ nhớ và rủi ro chấp nhận được. Thuật toán ngẫu nhiên có thể được dùng cho cả phương án chính xác và gần đúng, vì vậy lựa chọn ngẫu nhiên là một quyết định bổ sung chứ không phải một nhánh đối lập.

~~~mermaid
flowchart TD
    A["Xác định đầu vào, ràng buộc và mục tiêu"] --> B["Ràng buộc cứng phải giữ trong mọi kết quả"]
    B --> C{"Có cách chính xác đáp ứng ngân sách?"}
    C -->|"Có"| D["Ưu tiên giải chính xác, kiểm chứng đầu ra"]
    C -->|"Không"| E{"Chấp nhận lệch khỏi tối ưu?"}
    E -->|"Có"| F["Chọn xấp xỉ có cận hoặc heuristic được đánh giá"]
    E -->|"Không"| G["Thu hẹp quy mô, tăng tài nguyên hoặc thay yêu cầu"]
    D --> H["Xác định nhu cầu ngẫu nhiên và cận rủi ro"]
    F --> H
    H --> I["Đặc tả ε, δ, thời gian, bộ nhớ và phép kiểm tra"]
~~~

Không nên hiểu sơ đồ là phải ưu tiên một phương pháp cụ thể trong mọi trường hợp. Ví dụ, một thuật toán chính xác có thể yêu cầu hàng năm tính toán với dữ liệu lớn, còn nghiệm gần đúng khả thi dùng được trong vài mili giây; trong tình huống khác, phương án chính xác đã chạy rất nhanh nên không có lý do đánh đổi chất lượng.

### 10.1. Bảng lựa chọn theo tình huống

| Bối cảnh | Loại lời giải phù hợp | Điều cần kiểm tra trước khi áp dụng |
| --- | --- | --- |
| Tìm đường ngắn nhất trên đồ thị có trọng số không âm, quy mô vừa | Chính xác, ví dụ Dijkstra | Trọng số, độ lớn đồ thị, dữ liệu cập nhật, cách thực thi |
| Tìm số điểm giám sát ít nhất trên đồ thị lớn | Xấp xỉ có cận cho phủ đỉnh, hoặc tối ưu chính xác có giới hạn thời gian | Ràng buộc phủ đủ cạnh, chất lượng và thời hạn |
| Tính tổng tiền giao dịch | Số học với quy tắc chính xác được xác định | Đơn vị nhỏ nhất, làm tròn, tràn số, quy tắc thuế |
| Ước lượng tỷ lệ người dùng có hành vi nào đó | Thống kê từ mẫu | Khung lấy mẫu, thiên lệch, cỡ mẫu, khoảng tin cậy |
| Lọc nhanh khóa chắc chắn không tồn tại trong kho dữ liệu | Bloom filter trước bước tra cứu thật | Không âm tính giả trong điều kiện vận hành; xử lý dương tính giả |
| Chọn thứ tự xử lý việc dưới giới hạn thời gian | Heuristic, xấp xỉ hoặc thuật toán chính xác tùy kích thước | Phải tôn trọng hạn chót, ưu tiên, phụ thuộc công việc |
| Đánh giá tính nguyên tố số rất lớn | Kiểm tra xác suất có cận lỗi hoặc phương pháp chứng minh tính nguyên tố | Mức rủi ro được chấp nhận, cơ sở ngẫu nhiên, khả năng xác minh chứng cứ |

### 10.2. Dự toán đánh đổi bằng những câu hỏi cụ thể

1. **Sai một lần có hậu quả gì?** Nhầm gợi ý sản phẩm khác với sai số dư tài khoản hoặc điều kiện cấp quyền.
2. **Sai theo nghĩa nào?** Không khả thi, xa tối ưu, chênh giá trị dự báo hay sai câu trả lời có/không?
3. **Ngân sách tính toán là gì?** Thời gian phản hồi, CPU, RAM, điện năng, số truy vấn I/O, chi phí mạng.
4. **Bảo đảm được áp dụng trên dữ liệu nào?** Mọi đầu vào hợp lệ, một lớp đồ thị, dữ liệu độc lập hay một phân phối xác định?
5. **Có cách kiểm chứng đầu ra rẻ hơn cách tìm đầu ra không?** Ví dụ kiểm tra một tập phủ đỉnh có hợp lệ là duyệt tất cả cạnh; dễ hơn nhiều so với chứng minh nó nhỏ nhất.
6. **Nếu không đạt ngưỡng, hệ thống làm gì?** Tính lại, yêu cầu thêm dữ liệu, trả kết quả có cảnh báo, hay không tự động thực hiện thao tác?

Một bộ kiểm tra rẻ cho **tính khả thi** không nhất thiết kiểm tra được **tính tối ưu**. Tương tự, kiểm tra kết quả của một phép dự báo có thể không khả thi ngay khi dự báo được tạo ra, vì sự kiện tương lai chưa xảy ra. Thiết kế hệ thống phải phản ánh khác biệt ấy.

## 11. Kiểm chứng: chứng minh, kiểm thử và đo lường

### 11.1. Chứng minh đúng cho từng kiểu cam kết

| Loại bảo đảm | Cách lập luận phù hợp |
| --- | --- |
| Chính xác | Bất biến vòng lặp, quy nạp, tính đầy đủ của tìm kiếm, điều kiện dừng |
| Xấp xỉ có cận | Chứng minh nghiệm khả thi, so với một cận dưới/trên của OPT |
| Las Vegas | Chứng minh kết quả luôn đúng; phân tích phân phối thời gian hoặc kỳ vọng |
| Monte Carlo | Định nghĩa sự kiện lỗi, mô hình ngẫu nhiên, suy ra giới hạn xác suất |
| Ước lượng thống kê | Giả định lấy mẫu, tính chệch, phương sai, khoảng tin cậy hoặc cận tập trung |
| Số học gần đúng | Sai số làm tròn, sai số lan truyền, ổn định số, quy tắc dừng |

Với thuật toán phủ đỉnh hệ số 2, việc “nghiệm tốt” chưa đủ; chứng minh cần **hai phần độc lập**: (i) mọi cạnh được phủ và (ii) số đỉnh không vượt quá hai lần tối ưu. Với Monte Carlo π, lập luận về kỳ vọng chưa đủ; để nói “sai số dưới ε với xác suất 1−δ” cần thêm cận phân phối, chẳng hạn Hoeffding theo giả định độc lập.

### 11.2. Kiểm thử đúng cách cho các thuật toán mẫu

Với lời giải phủ đỉnh, có thể tạo bộ thử nhỏ để so:

| Đồ thị | Đáp án tối ưu | Điều kiểm tra ở thuật toán hệ số 2 |
| --- | --- | --- |
| Không có cạnh | Tập rỗng, số đỉnh 0 | Trả tập rỗng và hợp lệ |
| Một cạnh (0,1) | Chỉ cần một đầu mút | Trả hai đầu mút, vẫn không quá 2 × OPT |
| Tam giác (0,1),(1,2),(2,0) | Cần hai đỉnh | Trả một tập hai đỉnh, phủ đủ |
| Đường đi 0–1–2–3 | Cần hai đỉnh | Với thứ tự cạnh như ví dụ, trả bốn đỉnh |
| Hình sao, một tâm nối nhiều lá | Chọn tâm, số đỉnh 1 | Trả tối đa hai đỉnh theo thứ tự duyệt thông thường |

Với đồ thị nhỏ, thuật toán vét cạn có thể đóng vai trò **oracle kiểm thử**: so chất lượng của lời giải gần đúng với OPT tính chính xác. Đây là cách phát hiện lỗi triển khai, nhưng ngay cả khi hàng nghìn đồ thị thử đều đạt hệ số 2, **chứng minh** mới bảo đảm cho mọi đồ thị thuộc miền đã nêu.

Với một thuật toán xác suất, có thể thử nhiều seed hoặc nhiều lần lấy mẫu, rồi ghi phân phối giá trị và tỷ lệ thất bại thực nghiệm. Cần phân biệt:

- **Tỷ lệ lỗi đo được** là thống kê từ số lần thử hữu hạn.
- **Cận lỗi đã chứng minh** áp dụng theo mô hình và giả định của phân tích.
- **Sai số hệ thống** do dữ liệu lệch mẫu, lỗi hiện thực hoặc PRNG có vấn đề có thể không được phản ánh trong cận lý thuyết.

Nếu chạy 100 lần và không thấy lần sai, không thể kết luận xác suất sai bằng 0. Có thể đã thử quá ít hoặc gặp những đầu vào ít gây khó khăn. Nên dùng nhiều kích thước, các trường hợp biên và đầu vào đối kháng phù hợp.

### 11.3. Quy trình đánh giá có thể tái lập

1. **Khóa đặc tả:** xác định đầu vào, ràng buộc, thước đo chất lượng và tiêu chí chấp nhận.
2. **Chọn chuẩn tham chiếu:** có thể là nghiệm chính xác cho dữ liệu nhỏ, nguồn dữ liệu tin cậy hoặc công thức toán.
3. **Công bố cấu hình:** phiên bản mã, seed, kích thước mẫu, giới hạn thời gian, máy và thư viện.
4. **Kiểm thử tính khả thi:** đầu ra có luôn thỏa điều kiện cứng hay không?
5. **Đo chất lượng và chi phí:** sai số/tỷ lệ xấp xỉ, thời gian, bộ nhớ, độ biến động.
6. **Kiểm tra miền áp dụng:** thử đầu vào biên, thay đổi phân phối, dữ liệu bất thường và quy mô tăng.
7. **Ghi hạn chế:** điều gì đã được chứng minh, điều gì chỉ được quan sát và điều gì chưa biết.

Trong hệ thống thực tế, thời gian chạy còn chịu ảnh hưởng của scheduling, cache, bộ nhớ, đĩa và mạng. Một so sánh thời gian tốt cần cùng điều kiện đo, nhiều lần chạy, ghi nhận phân phối và tránh kết luận từ một con số riêng lẻ.

## 12. Ví dụ kết nối với hệ điều hành, mạng và cơ sở dữ liệu

### 12.1. Cơ sở dữ liệu: ước lượng để chọn cách thực thi, kết quả vẫn đúng

Hệ quản trị cơ sở dữ liệu thường dùng **thống kê gần đúng về số hàng** để quyết định kế hoạch thực thi truy vấn, chẳng hạn có dùng chỉ mục hay không hoặc thứ tự kết nối bảng. Ước lượng số hàng sai có thể khiến truy vấn chậm, nhưng một **truy vấn được thực thi đúng** vẫn phải trả các hàng đáp ứng ngữ nghĩa SQL và trạng thái giao dịch thích hợp.

Ở đây có hai lớp cam kết:

- **Bộ tối ưu truy vấn:** chọn kế hoạch dựa vào thống kê có thể không chính xác, có thể không chọn kế hoạch nhanh nhất.
- **Bộ thực thi truy vấn:** cần trả kết quả theo đặc tả truy vấn, tính cả quy tắc NULL, giao dịch và mức cô lập tương ứng.

Đây là ví dụ quan trọng: một hệ thống có thể dùng **ước lượng bên trong** để tăng tốc nhưng vẫn phải giữ **tính đúng của đầu ra**. Không nên suy diễn “bộ tối ưu dùng thống kê” thành “SQL trả kết quả xác suất”.

### 12.2. Mạng: phần trăm yêu cầu hoàn tất đúng hạn

Giả sử một dịch vụ đặt mục tiêu **99% yêu cầu phản hồi trong 200 ms** trên một cửa sổ và tập yêu cầu được định nghĩa rõ. Đây là **mục tiêu thống kê về độ trễ**, không có nghĩa từng yêu cầu đều hoàn tất trong 200 ms. Thời gian phản hồi phụ thuộc CPU, hàng đợi, I/O, mạng, cache và tải đồng thời; cần xác định cách đo, phân vị và cửa sổ quan sát.

Khi yêu cầu thất bại, thử lại (retry) có thể làm tăng tải hoặc thực hiện lại tác vụ. Nếu nghiệp vụ không cho phép tạo giao dịch trùng, cần **idempotency key, điều kiện cập nhật hoặc ràng buộc giao dịch** phù hợp. Một cận thống kê về thời gian phản hồi không bảo đảm tính đúng của thao tác mượn sách hay chuyển tiền.

### 12.3. Dữ liệu lớn: bộ lọc gần đúng để tránh truy vấn tốn kém

Một hệ thống truy vấn khóa có thể đặt Bloom filter trong bộ nhớ:

~~~mermaid
flowchart LR
    A["Khóa cần tìm"] --> B{"Bloom filter"}
    B -->|"Chắc chắn chưa có"| C["Bỏ qua truy vấn lưu trữ"]
    B -->|"Có thể có"| D["Tra cứu kho dữ liệu thật"]
    D --> E["Kết quả xác thực"]
~~~

Nếu cấu hình đúng và không có thao tác phá giả định, kết quả “chắc chắn chưa có” không bỏ sót khóa đã đưa vào bộ lọc; kết quả “có thể có” được **xác minh bằng lưu trữ thật**. Bộ lọc dùng ít bộ nhớ hơn việc lưu đủ toàn bộ khóa và thường giảm số lần truy cập đĩa/mạng, nhưng có dương tính giả. Đây là cách kết hợp **cấu trúc dữ liệu xác suất** với bước xác thực chính xác.

### 12.4. Tài chính và dự báo: hai loại kết quả cạnh nhau

Tổng tiền một hóa đơn phải tuân thủ quy tắc tính và làm tròn đã công bố; vì vậy nên dùng **số học phù hợp và kiểm thử tính chính xác**. Ngược lại, dự báo nhu cầu mua hàng trong tháng tới là **ước lượng về tương lai**, không thể bảo đảm đúng tuyệt đối bằng cách chỉ thay kiểu dữ liệu. Nó cần mô hình hóa bất định, đánh giá trên dữ liệu chưa sử dụng khi huấn luyện và hiệu chuẩn xác suất nếu đầu ra được diễn giải như xác suất.

Một mô hình nói “xác suất khách hàng mua là 80%” không tự động có nghĩa nó **đúng 80% lần**: để diễn giải như xác suất thực nghiệm cần nghiên cứu **calibration** và khả năng thay đổi phân phối dữ liệu. Số liệu thống kê về mô hình và bảo đảm thuật toán phải được ghi rõ cách đánh giá, tập dữ liệu và thời điểm.

## 13. Bài tập thực hành theo từng kiểu cam kết

### Bài 1. So sánh chính xác và gần đúng trên đồ thị

Dùng đồ thị có n từ 4 đến 12 và danh sách cạnh hợp lệ. Chạy hai hàm **minimum_vertex_cover** và **vertex_cover_two_approx** ở các phần trước.

1. Kiểm tra mọi cạnh có ít nhất một đầu mút trong mỗi kết quả.
2. Đếm số đỉnh của nghiệm tối ưu và nghiệm gần đúng; kiểm tra bất đẳng thức \(|C_{\mathrm{approx}}|\le2|C_{\mathrm{opt}}|\).
3. Thay thứ tự cạnh và quan sát nghiệm gần đúng có đổi hay không.
4. Tăng n và ghi nhận chi phí vét cạn, đồng thời giải thích vì sao kết quả này không phải thước đo duy nhất cho mọi thuật toán chính xác.

**Kết quả cần nhận ra:** nghiệm gần đúng không nhất thiết là nghiệm nhỏ nhất; nhưng một chứng minh cho mọi đầu vào hợp lệ mạnh hơn việc đạt tỷ lệ tốt trong các lần thử.

### Bài 2. Ước lượng π và kiểm tra sai số theo mẫu

Chạy **estimate_pi** với N bằng 100, 1.000, 10.000 và 100.000; sử dụng nhiều seed khác nhau để quan sát biến động.

1. Tính sai số tuyệt đối so với một giá trị tham chiếu π đủ chính xác.
2. Ghi độ phân tán các ước lượng khi N tăng.
3. Chọn ε và δ, dùng cận Hoeffding để tính cỡ mẫu đủ theo công thức ở mục 7.
4. Giải thích vì sao ngay cả N rất lớn vẫn **không bảo đảm đúng trong mọi lần chạy** và vì sao kết quả thử nghiệm không thay thế chứng minh xác suất.

**Kết quả cần nhận ra:** tăng N thường giảm biến động, nhưng rủi ro và sai số phải được viết bằng đại lượng, giả định và phép đo cụ thể.

### Bài 3. Viết đặc tả cho thuật toán tìm đường

Cho đồ thị đường đi có trọng số không âm và hai đỉnh s, t. Viết:

- Miền đầu vào và quy tắc khi không có đường.
- Điều kiện khiến đầu ra được xem là một đường **khả thi**.
- Điều kiện khiến đường ấy **ngắn nhất**.
- Thuật toán chính xác phù hợp và cách kiểm thử.
- Một bối cảnh ứng dụng chấp nhận ước lượng thời gian đi lại, giải thích **sai số dự báo** khác với **tính đúng của thuật toán tìm đường** thế nào.

**Gợi ý:** có thể biết chính xác tuyến đường tối ưu theo **trọng số đầu vào**, nhưng nếu trọng số là thời gian di chuyển dự báo và thực tế thay đổi, thời gian thực tế vẫn khác dự báo. Không nên đổ lỗi cho thuật toán tìm đường khi mô hình đầu vào đã không phản ánh thế giới thực.

### Bài 4. Lựa chọn cấu trúc dữ liệu có xác suất

Một hệ thống lưu 10 triệu mã, nhiều lần kiểm tra một mã có tồn tại không; kiểm tra lưu trữ thật rất tốn I/O. Đề xuất cách dùng Bloom filter.

1. Chỉ rõ câu trả lời nào mang tính chắc chắn và câu nào cần xác minh.
2. Nêu vì sao số bit và số hàm băm ảnh hưởng tỷ lệ dương tính giả.
3. Mô tả trường hợp không nên dùng câu trả lời “có thể có” làm quyết định cuối cùng.
4. Nêu giả định nào bị phá nếu xóa bit tùy tiện.

**Kết quả cần nhận ra:** bộ lọc xác suất có thể giúp hệ thống nhanh hơn, miễn ranh giới giữa **gợi ý** và **kết quả xác minh** được giữ rõ.

### Bài 5. Phân biệt ba câu có vẻ giống nhau

Giải thích ý nghĩa và sự khác biệt của:

1. “Thuật toán luôn tìm được nghiệm có chi phí không quá 1,5 lần tối ưu.”
2. “Thuật toán trả giá trị có sai số tối đa 0,1 với xác suất ít nhất 95%.”
3. “Trên 100 dữ liệu thử, sai số trung bình của thuật toán là 0,1.”

**Đáp án định hướng:** (1) là cận xấp xỉ phổ quát nếu giả định và chứng minh đúng; (2) là bảo đảm xác suất theo mô hình xác định; (3) là thống kê thực nghiệm trên bộ thử, không tự bảo đảm cho đầu vào mới hay từng lần chạy.

## 14. Những nhầm lẫn cần tránh

| Nhầm lẫn | Điều nên nhớ |
| --- | --- |
| “Gần đúng nghĩa là được phép vi phạm mọi ràng buộc.” | Nhiều thuật toán xấp xỉ bắt buộc trả nghiệm khả thi; chỉ mục tiêu được phép lệch. |
| “Ngẫu nhiên nghĩa là kết quả luôn không chính xác.” | Las Vegas có thể luôn trả đáp án đúng; ngẫu nhiên ảnh hưởng chi phí. |
| “Một ước lượng không chệch sẽ gần giá trị thật ở mọi lần chạy.” | Kỳ vọng đúng không tạo ra cận sai số cho từng lần; cần phân tích phương sai/xác suất. |
| “95% tin cậy nghĩa là 95 trong đúng 100 lần sẽ đạt.” | Đó là bảo đảm xác suất của quá trình ngẫu nhiên theo giả định, không phải số lượng đúng bắt buộc trong 100 lần. |
| “Thử nhiều seed và không thấy lỗi là chứng minh xác suất lỗi bằng 0.” | Các lần thử hữu hạn không thay được chứng minh và không bao phủ mọi trường hợp. |
| “Cứ chạy lại với cùng seed là rủi ro giảm.” | Cùng seed thường tạo cùng chuỗi ngẫu nhiên; các lượt lặp không độc lập. |
| “Thuật toán tìm lời giải nhanh hơn chắc chắn cho chất lượng kém hơn.” | Có thuật toán chính xác hiệu quả; cần xét cấu trúc và đặc tả từng bài toán. |
| “Số gần đúng đồng nghĩa với kết quả xác suất.” | Chia đôi căn bậc hai là xấp xỉ xác định có cận sai số, không cần ngẫu nhiên. |
| “Dữ liệu có xác suất thì đầu ra mô hình là xác suất đã được hiệu chuẩn.” | Cần đánh giá mô hình, chất lượng dữ liệu và calibration trước khi diễn giải. |
| “Dùng phép tính float cho bài toán chính xác vẫn luôn đúng.” | Tràn số, làm tròn và mất chính xác có thể phá giả định của chứng minh toán học. |

## 15. Tóm lược theo ba câu hỏi quyết định

**Thứ nhất, thế nào là đúng?** Định nghĩa miền đầu vào, tập nghiệm khả thi, điều kiện cứng và tiêu chí tối ưu. Lời giải chính xác đạt yêu cầu theo **mọi đầu vào hợp lệ** trong những giả định đã công bố.

**Thứ hai, được phép lệch bao nhiêu?** Lời giải gần đúng cần một thước đo như sai số tuyệt đối, sai số tương đối hoặc tỷ lệ xấp xỉ. Nếu có thể, nên chứng minh cận chất lượng; heuristic không có bảo đảm phải được đánh giá bằng dữ liệu và nêu giới hạn rõ ràng.

**Thứ ba, rủi ro sai do ngẫu nhiên là bao nhiêu?** Kết quả có tính xác suất cần mô hình ngẫu nhiên, ngưỡng ε, xác suất thất bại δ, điều kiện độc lập và miền áp dụng. Luôn phân biệt cận xác suất đã chứng minh với tỷ lệ quan sát trên bộ thử.

Khi ba câu hỏi này được trả lời rõ, người xây phần mềm có thể chọn thuật toán, cấu trúc dữ liệu và kiến trúc hệ thống theo yêu cầu thực tế: tìm kết quả chính xác khi cần, dùng gần đúng khi có đánh đổi hợp lý, và dùng ước lượng xác suất khi bất định là một phần không thể loại bỏ của bài toán.
