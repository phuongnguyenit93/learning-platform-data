# Ghi nhớ kết quả và bảo đảm mỗi trạng thái chỉ được tính hữu ích một lần

Trong một thuật toán đệ quy, nhiều lời gọi có thể yêu cầu giải cùng một bài toán con. Nếu mỗi lần đều tính lại từ đầu, chương trình lặp lại công việc dù kết quả trước đó đã có. **Ghi nhớ kết quả** (*memoization*) giải quyết vấn đề này bằng cách lưu kết quả theo trạng thái của bài toán; khi trạng thái xuất hiện lần nữa, thuật toán tra cứu và dùng lại kết quả đã lưu.

Câu “mỗi trạng thái chỉ được tính một lần” cần được hiểu chính xác. Với một khóa trạng thái được định nghĩa đúng, một bộ nhớ đệm không bị xóa kết quả và một quá trình thực thi tuần tự trên đồ thị phụ thuộc không chu trình, mỗi trạng thái được mở rộng để tính kết quả tối đa một lần. Hàm vẫn có thể được gọi nhiều lần cho cùng trạng thái, nhưng các lần sau là cache hit và trả kết quả đã lưu. Các trạng thái không thể đi tới từ lời gọi ban đầu thậm chí không cần được tính.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học này thuộc chương **Quy hoạch động** và tập trung vào cách nhận diện trạng thái trùng lặp, thiết kế khóa ghi nhớ, chứng minh kết quả được tính hữu ích một lần và đánh giá số trạng thái thực sự cần xử lý.

Sau bài học, bạn có thể:

- Giải thích trạng thái là gì và vì sao nhiều lời gọi có thể biểu diễn cùng một bài toán con.
- Thiết kế khóa trạng thái chứa đủ thông tin để xác định duy nhất kết quả.
- Viết thuật toán đệ quy có ghi nhớ bằng các thao tác cache miss và cache hit.
- Chứng minh mỗi trạng thái được mở rộng tối đa một lần trong những điều kiện phù hợp.
- Phân biệt số trạng thái, số lần vào hàm, số cache hit, số cạnh phụ thuộc và số phép toán.
- Phân tích thời gian theo số trạng thái và số quan hệ phụ thuộc.
- Phân biệt memoization từ trên xuống với lập bảng từ dưới lên.
- Nhận biết khi nào chu trình, xóa cache, dữ liệu thay đổi hoặc thực thi song song làm mất bảo đảm tính một lần.
- Đánh giá trường hợp số trạng thái lớn và chi phí lưu kết quả.

## 1. Trạng thái và bài toán con trùng lặp

Một thuật toán quy hoạch động thường giải một bài toán lớn bằng cách giải các bài toán con. **Trạng thái** (*state*) là cách biểu diễn đầy đủ thông tin cần thiết để xác định một bài toán con và kết quả của nó.

Ví dụ, trong bài toán đường đi trên lưới, trạng thái có thể là tọa độ ô \((r,c)\). Nếu lưới cố định, số đường đi đến ô đó chỉ phụ thuộc vào vị trí ô và cấu hình vật cản của lưới. Mỗi lần thuật toán cần số đường đi đến cùng một ô, nó đang yêu cầu cùng một bài toán con.

Trong bài toán ba lô, trạng thái thường cần cả chỉ số vật phẩm và sức chứa còn lại, chẳng hạn \((i,w)\). Chỉ dùng \(w\) là chưa đủ vì hai lời gọi có cùng sức chứa nhưng tập vật phẩm còn được chọn có thể khác nhau.

Một trạng thái tốt cần đáp ứng hai yêu cầu:

1. **Đủ thông tin:** mọi yếu tố ảnh hưởng đến kết quả của bài toán con phải được thể hiện trong trạng thái hoặc được cố định trong ngữ cảnh tính toán.
2. **Nhận diện nhất quán:** hai lời gọi biểu diễn cùng một bài toán con phải tạo ra cùng một khóa; các bài toán con khác nhau về kết quả không được gộp nhầm.

Nếu trạng thái thiếu thông tin, cache có thể trả về kết quả của bài toán khác. Nếu trạng thái chứa quá nhiều thông tin không cần thiết, cùng một bài toán có thể bị lưu dưới nhiều khóa khác nhau và mất cơ hội tái sử dụng.

### 1.1. Lời gọi khác nhau nhưng trạng thái giống nhau

Xét dãy truy hồi:

\[
F(n)=F(n-1)+F(n-2)
\]

Lời gọi tính \(F(6)\) yêu cầu \(F(5)\) và \(F(4)\). Lời gọi tính \(F(5)\) lại yêu cầu \(F(4)\) và \(F(3)\). Vì vậy, \(F(4)\) xuất hiện ở nhiều nhánh.

Nếu không ghi nhớ, chương trình tính \(F(4)\) nhiều lần. Nếu có cache, lần đầu tính \(F(4)\) sẽ lưu kết quả; những lần sau tra cứu kết quả đó.

Ở đây, khóa trạng thái chỉ cần là số nguyên n vì giá trị Fibonacci được xác định hoàn toàn bởi n theo một định nghĩa cố định. Với một bài toán khác, khóa có thể là bộ nhiều tham số, một mặt nạ bit hoặc một cấu trúc chuẩn hóa.

### 1.2. Đồ thị phụ thuộc trạng thái

Có thể xem mỗi trạng thái là một đỉnh của đồ thị. Nếu để tính trạng thái s cần kết quả của trạng thái t, ta tạo cạnh phụ thuộc từ s đến t.

Ví dụ với Fibonacci:

- Đỉnh n có cạnh đến n-1 và n-2.
- Các đỉnh 0 và 1 là trạng thái cơ sở.
- Từ n, mọi đường phụ thuộc đều giảm chỉ số.

Đồ thị này không có chu trình vì chỉ số giảm nghiêm ngặt. Nó là một đồ thị có hướng không chu trình (*DAG*). Tính chất này cho phép tính các trạng thái phụ thuộc trước rồi dùng kết quả để hoàn tất trạng thái hiện tại.

Memoization là cách thực hiện theo nhu cầu: chỉ mở rộng những trạng thái có thể đi tới từ trạng thái ban đầu. Lập bảng từ dưới lên là cách thực hiện theo thứ tự: tính các trạng thái theo một thứ tự phù hợp với quan hệ phụ thuộc.

## 2. Memoization hoạt động như thế nào?

Một hàm có ghi nhớ thường thực hiện các bước:

1. Tạo khóa từ trạng thái đầu vào.
2. Kiểm tra cache có kết quả cho khóa đó chưa.
3. Nếu có, trả về ngay kết quả đã lưu.
4. Nếu chưa có, giải bài toán con bằng cách tính các trạng thái phụ thuộc.
5. Kết hợp kết quả các bài toán con.
6. Lưu kết quả hoàn chỉnh vào cache.
7. Trả kết quả cho nơi gọi.

Hai tình huống quan trọng là:

- **Cache hit:** khóa đã tồn tại, nên không cần mở rộng lại trạng thái.
- **Cache miss:** khóa chưa tồn tại, nên phải tính trạng thái và lưu kết quả.

Một trạng thái chỉ được tính hữu ích một lần khi sau lần cache miss đầu tiên, kết quả được lưu và vẫn còn trong cache cho những lần yêu cầu tiếp theo.

### 2.1. Mã giả tổng quát

    function solve(state):
        key = make_key(state)

        if cache.contains(key):
            return cache[key]

        value = compute_from_dependencies(state)
        cache[key] = value
        return value

Hàm **compute_from_dependencies** có thể gọi lại **solve** cho các trạng thái nhỏ hơn. Khi một trạng thái phụ thuộc được yêu cầu lần đầu, nó cũng đi qua quy trình trên và lưu kết quả của chính nó.

Để mã giả đúng, **make_key** phải tạo khóa ổn định và **cache** phải tồn tại trong suốt thời gian cần tái sử dụng kết quả.

### 2.2. Không dùng giá trị hợp lệ làm dấu chưa tính

Một lỗi phổ biến là kiểm tra:

    if cache[key] != 0:
        return cache[key]

Cách này sai nếu kết quả hợp lệ của trạng thái có thể bằng 0. Tương tự, false, chuỗi rỗng, danh sách rỗng hoặc null có thể là kết quả hợp lệ trong một số bài toán.

Cần phân biệt trạng thái chưa tính với mọi kết quả hợp lệ. Có thể dùng:

- Một giá trị đánh dấu riêng như **UNSEEN**.
- Một bảng boolean **computed** song song với bảng kết quả.
- Một kiểu dữ liệu tùy chọn phân biệt giá trị rỗng với giá trị kết quả.
- Phương thức **contains(key)** hoặc **has(key)** của cấu trúc cache.

Ví dụ:

    if memo[key] is not UNSEEN:
        return memo[key]

    memo[key] = compute(key)
    return memo[key]

Dấu **UNSEEN** phải khác mọi giá trị mà bài toán có thể trả về.

## 3. Điều kiện để một trạng thái chỉ được tính một lần

Memoization không tự động bảo đảm tính đúng hoặc số lần tính. Bảo đảm này dựa trên một số điều kiện.

### 3.1. Khóa trạng thái phải đầy đủ

Mọi thông tin ảnh hưởng đến kết quả phải nằm trong khóa hoặc được cố định trong môi trường tính.

Ví dụ, với bài toán ba lô, đặt:

\[
DP(i,w)=\text{giá trị lớn nhất dùng các vật phẩm từ i trở đi với sức chứa w}
\]

Nếu chỉ lưu theo w, hai lời gọi có cùng sức chứa nhưng khác i có thể bị gộp nhầm. Khóa đúng cần chứa cả i và w.

Nếu bài toán phụ thuộc vào phiên bản dữ liệu, người dùng, chế độ tính hoặc tham số cấu hình, những yếu tố đó cũng cần được đưa vào khóa hoặc làm cache riêng cho từng ngữ cảnh.

### 3.2. Kết quả phải ổn định trong phạm vi cache

Với cùng một trạng thái, phép tính phải trả về cùng kết quả trong suốt thời gian cache được sử dụng. Điều này thường đúng với hàm thuần (*pure function*) có đầu vào xác định và không phụ thuộc trạng thái bên ngoài thay đổi.

Nếu hàm đọc đồng hồ, số ngẫu nhiên, tệp đang thay đổi, biến toàn cục hoặc dữ liệu có thể bị sửa, cùng một khóa có thể cho kết quả khác nhau ở các thời điểm khác nhau. Cache cũ khi đó không còn hợp lệ.

Có thể khắc phục bằng cách:

- Đưa tham số ảnh hưởng vào khóa.
- Dùng một cache mới cho mỗi bộ dữ liệu hoặc phiên bản dữ liệu.
- Xóa cache khi dữ liệu thay đổi.
- Tách phần tính toán thuần khỏi phần có tác dụng phụ.

### 3.3. Kết quả cần được giữ lại

Nếu cache xóa một kết quả trước khi trạng thái đó được yêu cầu lại, trạng thái có thể phải tính lại. Vì vậy, bảo đảm “tính một lần” đòi hỏi cache giữ kết quả đủ lâu, không bị xóa hoặc thay thế trong thời gian phân tích.

Cache có giới hạn dung lượng và chính sách loại bỏ như LRU có thể tiết kiệm bộ nhớ, nhưng không bảo đảm mỗi trạng thái chỉ được tính một lần trong toàn bộ lần chạy. Một trạng thái bị loại bỏ rồi được yêu cầu lại sẽ tạo cache miss mới.

### 3.4. Đồ thị phụ thuộc phải có thứ tự tính hợp lệ

Với memoization đệ quy thông thường, các lời gọi phải tiến tới trạng thái cơ sở theo một đại lượng giảm nghiêm ngặt, hoặc đồ thị phụ thuộc phải không chu trình.

Ví dụ Fibonacci dùng chỉ số n làm đại lượng giảm: mỗi cạnh đi từ n đến n-1 hoặc n-2. Cuối cùng, mọi nhánh đạt 0 hoặc 1.

Nếu một trạng thái phụ thuộc trực tiếp hoặc gián tiếp vào chính nó mà không có cơ chế giải chu trình, lời gọi đệ quy có thể lặp vô hạn trước khi kịp lưu kết quả.

### 3.5. Các phép tính không được chạy trùng đồng thời

Trong chương trình tuần tự, lần gọi đầu tiên có thể hoàn tất và lưu kết quả trước khi lần gọi tiếp theo yêu cầu cùng trạng thái.

Trong chương trình song song, hai tác vụ có thể cùng kiểm tra một khóa, cùng thấy cache miss và đồng thời tính trạng thái đó. Nếu muốn bảo đảm một lần tính trên mỗi khóa, cần cơ chế đồng bộ như khóa theo khóa, future/promise dùng chung hoặc thao tác **compute-if-absent** có ngữ nghĩa chỉ một tác vụ thực hiện phép tính.

Điều kiện này đặc biệt quan trọng khi áp dụng memoization trong thuật toán song song hoặc dịch vụ có nhiều yêu cầu đồng thời.

## 4. Ví dụ chính: đếm đường đi trên lưới có vật cản

Cho một lưới có R hàng và C cột. Ta bắt đầu ở ô \((0,0)\), cần đi đến ô \((R-1,C-1)\). Mỗi bước chỉ được đi xuống hoặc sang phải. Một số ô có vật cản và không được đi qua.

Ta cần đếm số đường đi hợp lệ. Gọi:

\[
W(r,c)=\text{số đường đi từ }(0,0)\text{ đến }(r,c)
\]

Nếu ô nằm ngoài lưới hoặc có vật cản, số đường đi bằng 0. Nếu ô là điểm bắt đầu và không bị chặn, có đúng một đường đi rỗng đến chính nó. Với ô còn lại, đường đi cuối cùng phải đến từ ô phía trên hoặc ô bên trái:

\[
W(r,c)=W(r-1,c)+W(r,c-1)
\]

Đây là trạng thái có hai phụ thuộc. Nhiều đường gọi có thể cùng yêu cầu một ô, nên memoization có thể tránh tính lại.

### 4.1. Mã giả đệ quy có ghi nhớ

Giả sử **blocked[r][c]** cho biết ô có vật cản hay không. Mảng **memo** được khởi tạo với dấu **UNSEEN** ở mọi ô.

    function ways(r, c):
        if r < 0 or c < 0:
            return 0

        if memo[r][c] is not UNSEEN:
            return memo[r][c]

        if blocked[r][c]:
            memo[r][c] = 0
            return 0

        if r == 0 and c == 0:
            memo[r][c] = 1
            return 1

        memo[r][c] = ways(r - 1, c) + ways(r, c - 1)
        return memo[r][c]

Lời gọi gốc là:

    answer = ways(R - 1, C - 1)

Điều kiện biên ngoài lưới trả về 0. Các trạng thái trong lưới được tra cứu trước khi tính; cả ô bị chặn và ô bắt đầu đều được lưu vào memo để không phải xử lý lại.

### 4.2. Theo dõi một lưới nhỏ

Xét lưới 3 hàng, 3 cột; ký hiệu thăng là ô bị chặn:

    S  .  .
    .  #  .
    .  .  T

Trong đó S là điểm bắt đầu và T là đích. Bảng số đường đi đến từng ô là:

|  | c = 0 | c = 1 | c = 2 |
|---|---:|---:|---:|
| r = 0 | 1 | 1 | 1 |
| r = 1 | 1 | 0 | 1 |
| r = 2 | 1 | 1 | 2 |

Từ điểm bắt đầu, chỉ có một cách đi đến mỗi ô ở hàng đầu và cột đầu. Ô giữa bị chặn nên có giá trị 0. Ô đích nhận một đường từ phía trên và một đường từ bên trái, tổng cộng 2 đường.

### 4.3. Vì sao có cache hit?

Khi tính **ways(2,2)**, thuật toán cần **ways(1,2)** và **ways(2,1)**. Hai nhánh này có thể cùng cần **ways(1,1)** hoặc các trạng thái chung khác tùy thứ tự mở rộng.

Lần đầu một trạng thái như **ways(1,1)** được yêu cầu, hàm xác định ô bị chặn, lưu 0 rồi trả về. Khi một nhánh khác yêu cầu cùng tọa độ, hàm tìm thấy giá trị 0 trong memo và trả về ngay.

Điểm đáng chú ý là kết quả 0 vẫn phải được xem là một kết quả đã tính. Nếu dùng 0 làm dấu chưa tính, thuật toán sẽ liên tục tính lại các ô bị chặn và mất bảo đảm mong muốn.

### 4.4. Chứng minh mỗi ô được tính tối đa một lần

Ta dùng hai lập luận:

1. Khóa của trạng thái là cặp \((r,c)\). Với lưới cố định, cặp tọa độ xác định duy nhất ô và số đường đi đến ô đó.
2. Trước khi mở rộng một trạng thái, hàm kiểm tra memo. Sau khi tính xong, hàm lưu kết quả vào memo. Các lần yêu cầu tiếp theo thấy khóa đã có và không mở rộng lại trạng thái.

Mỗi trạng thái trong lưới có tối đa hai phụ thuộc. Do đó, số lần mở rộng trạng thái không vượt quá số ô \(RC\), còn số lần gọi để tra cứu phụ thuộc tỷ lệ với số cạnh được duyệt.

## 5. Đếm trạng thái, lời gọi và phép chuyển

Để phân tích đúng, cần tách ba số lượng:

- **Số trạng thái được tính:** số cache miss dẫn đến việc mở rộng và lưu kết quả.
- **Số lần gọi hàm:** gồm cả lần gọi tạo cache miss và những lần gọi tạo cache hit.
- **Số phép chuyển:** số quan hệ phụ thuộc được xét khi một trạng thái được mở rộng.

Gọi S là số trạng thái phân biệt có thể đạt tới từ lời gọi ban đầu, E là số cạnh phụ thuộc được duyệt và D là độ sâu đệ quy lớn nhất.

Nếu mỗi trạng thái chỉ mở rộng một lần và mỗi cạnh được duyệt một lần khi mở rộng đỉnh nguồn, thì:

\[
\text{Số lần mở rộng}=O(S)
\]

và:

\[
\text{Số phép chuyển}=O(E)
\]

Số lần vào hàm có thể lớn hơn S vì nhiều cạnh có thể cùng dẫn đến một trạng thái. Tuy nhiên, với mỗi cạnh chỉ tạo một lời gọi phụ thuộc, tổng số lần gọi thường được chặn bởi:

\[
O(S+E)
\]

nếu tính cả lời gọi gốc và các lời gọi tạo cache hit. Cache hit vẫn có chi phí tra cứu, nhưng không tính lại toàn bộ bài toán con.

### 5.1. Công thức thời gian tổng quát

Giả sử mỗi lần tra cứu cache có chi phí kỳ vọng O(1), và \(g(s)\) là công việc cục bộ ngoài việc giải các trạng thái phụ thuộc của trạng thái s. Khi mỗi trạng thái được mở rộng một lần:

\[
T=O\left(
S+E+\sum_{s\in V_{\text{reach}}}g(s)
\right)
\]

Trong đó \(V_{\text{reach}}\) là tập trạng thái có thể đi tới từ trạng thái gốc. Nếu thao tác cache không có chi phí hằng số, cần thay phần tra cứu bằng chi phí thực tế của cấu trúc dữ liệu.

Với bảng lưới:

- \(S\leq RC\).
- Mỗi trạng thái có tối đa hai cạnh phụ thuộc.
- \(E=O(RC)\).
- Công việc cục bộ mỗi trạng thái là hằng số trong mô hình phép cộng đơn vị.

Do đó:

\[
T(R,C)=O(RC)
\]

Bộ nhớ cache cần tối đa \(O(RC)\) mục. Độ sâu đệ quy có thể lên đến \(O(R+C)\), vì mỗi lời gọi giảm r hoặc c cho đến biên.

### 5.2. Số lần tính không đồng nghĩa với số lần truy cập

Ngay cả khi mỗi trạng thái được mở rộng đúng một lần, một trạng thái có thể được yêu cầu từ nhiều trạng thái cha. Mỗi yêu cầu tạo một lần tra cứu cache.

Vì vậy, câu “mỗi trạng thái chỉ được tính một lần” không có nghĩa “mỗi trạng thái chỉ được truy cập một lần” hoặc “hàm chỉ được gọi một lần với mỗi trạng thái”. Cách diễn đạt chính xác là: mỗi khóa trạng thái có tối đa một lần cache miss được mở rộng thành phép tính hoàn chỉnh trong một lượt chạy không mất cache.

## 6. Thiết kế khóa trạng thái

Chất lượng của memoization phụ thuộc mạnh vào cách định nghĩa khóa.

### 6.1. Đưa đủ tham số vào khóa

Xét bài toán ba lô 0/1 với n vật phẩm. Gọi \(V(i,w)\) là giá trị tối đa có thể đạt được khi chỉ xét các vật phẩm từ i trở đi và sức chứa còn lại là w.

Trạng thái cần có cả i và w:

\[
(i,w)
\]

Nếu chỉ dùng w, hai bài toán có cùng sức chứa nhưng bắt đầu xét từ các vật phẩm khác nhau có thể cho kết quả khác nhau. Khóa cần cả i và w.

### 6.2. Không đưa tham số không ảnh hưởng vào khóa

Nếu một tham số không ảnh hưởng đến kết quả của bài toán con, đưa nó vào khóa có thể tạo nhiều bản sao cho cùng một bài toán.

Ví dụ, nếu kết quả chỉ phụ thuộc vào tọa độ \((r,c)\) trên một lưới cố định, không cần đưa đường đi đã dùng để đến ô đó vào khóa. Hai đường đi khác nhau đến cùng ô có thể dùng chung kết quả số đường đi tiếp theo, vì phần tương lai chỉ phụ thuộc vị trí hiện tại và cấu hình lưới.

Đây là nguyên tắc tối giản trạng thái: giữ đủ thông tin để xác định bài toán con, nhưng tránh giữ lịch sử không cần thiết.

### 6.3. Chuẩn hóa khóa

Các trạng thái có thể được biểu diễn theo nhiều cách nhưng mang cùng ý nghĩa. Nếu không chuẩn hóa, cache có thể lưu nhiều bản sao.

Ví dụ, một tập hợp phần tử có thể được đưa vào theo thứ tự khác nhau. Nếu thứ tự không ảnh hưởng đến bài toán, khóa nên biểu diễn tập theo một thứ tự chuẩn hoặc bằng mặt nạ bit.

Việc chuẩn hóa phải bảo toàn ngữ nghĩa. Không được sắp xếp hoặc loại bỏ thông tin nếu thứ tự hay số lần xuất hiện có ảnh hưởng đến kết quả.

### 6.4. Chi phí tạo và so sánh khóa

Khóa không phải lúc nào cũng là một số nguyên đơn giản. Nó có thể là chuỗi, tuple, danh sách hoặc cấu trúc lớn.

Nếu tạo khóa tốn O(k) và so sánh khóa cũng tốn O(k), chi phí cache có thể không còn hằng số. Phân tích cần tính:

- Chi phí tạo khóa.
- Chi phí băm hoặc so sánh.
- Chi phí lưu khóa.
- Chi phí lưu kết quả.

Một cấu trúc hash thường có thời gian tra cứu kỳ vọng O(1) khi hàm băm phân bố tốt; trường hợp xấu nhất có thể lớn hơn. Cây tìm kiếm cân bằng thường cho thời gian O(log S) cho mỗi thao tác.

## 7. Memoization và lập bảng từ dưới lên

Hai kỹ thuật thường được dùng trong quy hoạch động là memoization và tabulation.

**Memoization** bắt đầu từ lời gọi cần giải, rồi đệ quy đến các trạng thái phụ thuộc. Kết quả được lưu khi tính xong. Nó là cách tiếp cận từ trên xuống (*top-down*).

**Tabulation** xác định thứ tự tính các trạng thái sao cho mọi trạng thái phụ thuộc đã có kết quả trước khi trạng thái hiện tại được xử lý. Nó là cách tiếp cận từ dưới lên (*bottom-up*).

### 7.1. Bảng so sánh

| Tiêu chí | Memoization | Tabulation |
|---|---|---|
| Cách bắt đầu | Từ trạng thái gốc cần trả lời | Từ các trạng thái cơ sở |
| Thứ tự tính | Theo nhu cầu qua lời gọi | Theo thứ tự được thiết kế |
| Trạng thái không cần đến | Thường không tính | Có thể vẫn tính nếu duyệt toàn bảng |
| Cơ chế tái sử dụng | Cache theo khóa | Bảng kết quả |
| Ngăn xếp đệ quy | Có thể cần | Thường không cần |
| Thứ tự phụ thuộc | Được thực hiện qua lời gọi | Phải được sắp xếp rõ |
| Nguy cơ tràn ngăn xếp | Có nếu độ sâu lớn | Không do đệ quy |

Cả hai đều có thể bảo đảm mỗi trạng thái trong miền được tính một lần nếu thiết kế và thứ tự đúng.

### 7.2. Phiên bản lặp cho bài toán lưới

Với cùng bài toán đếm đường đi, ta có thể điền bảng theo hàng từ trên xuống và cột từ trái sang phải:

    for r = 0 to R - 1:
        for c = 0 to C - 1:
            if blocked[r][c]:
                dp[r][c] = 0
            else if r == 0 and c == 0:
                dp[r][c] = 1
            else:
                from_top = dp[r - 1][c] if r > 0 else 0
                from_left = dp[r][c - 1] if c > 0 else 0
                dp[r][c] = from_top + from_left

Khi tính ô \((r,c)\), ô phía trên và ô bên trái đã được xử lý. Vì vậy, thứ tự duyệt tuân theo đồ thị phụ thuộc.

Tabulation này điền cả bảng, kể cả ô có thể không cần đến từ trạng thái đích. Memoization top-down chỉ mở rộng các trạng thái thực sự được yêu cầu. Nếu gần như mọi ô đều cần thiết, hai cách có cùng bậc thời gian \(O(RC)\). Nếu chỉ một phần nhỏ trạng thái có thể đạt tới, memoization có thể tránh tính những ô còn lại.

### 7.3. Nén bộ nhớ khi chỉ cần một số lớp

Một bảng quy hoạch động không phải lúc nào cũng cần giữ toàn bộ trạng thái cũ. Nếu trạng thái hiện tại chỉ phụ thuộc vào hàng trước và ô bên trái trong hàng hiện tại, có thể dùng hai hàng hoặc một hàng cập nhật tại chỗ.

Với bài toán lưới, một mảng một chiều **dp[c]** có thể giữ số đường đi của hàng đang xử lý. Trước khi cập nhật c, **dp[c]** là giá trị từ phía trên; **dp[c-1]** là giá trị bên trái đã cập nhật trong hàng hiện tại.

Khi đó:

- Thời gian vẫn \(O(RC)\).
- Bộ nhớ phụ có thể giảm từ \(O(RC)\) xuống \(O(C)\) số nguyên.

Nén bộ nhớ không làm thay đổi số trạng thái về mặt toán học; nó chỉ thay đổi cách lưu các kết quả cần thiết.

## 8. Khi nào memoization không giải quyết được chu trình?

Memoization đệ quy thông thường lưu kết quả sau khi tính xong trạng thái. Nếu trạng thái phụ thuộc lại chính nó trước khi kết quả được lưu, chương trình có thể gọi lặp vô hạn.

Ví dụ:

    function solve(x):
        if cache contains x:
            return cache[x]
        return solve(x)

Không có trường hợp cơ sở và không có kết quả nào được lưu trước khi gọi lại x. Mỗi lần vào hàm đều thấy cache miss.

### 8.1. Đánh dấu trạng thái đang xử lý

Có thể dùng ba trạng thái cho mỗi khóa:

- **UNSEEN:** chưa bắt đầu tính.
- **IN_PROGRESS:** đang tính, chưa có kết quả hoàn chỉnh.
- **DONE:** đã có kết quả.

Mã giả:

    function solve(state):
        if status[state] == DONE:
            return memo[state]

        if status[state] == IN_PROGRESS:
            report_cycle_or_handle_cycle(state)

        status[state] = IN_PROGRESS
        value = compute_from_dependencies(state)
        memo[state] = value
        status[state] = DONE
        return value

Nếu gặp **IN_PROGRESS**, ta đã phát hiện một chu trình trên đường phụ thuộc hiện tại. Việc phát hiện chu trình không tự giải được bài toán; thuật toán cần có cách xử lý phù hợp với ý nghĩa của bài toán.

### 8.2. Không phải mọi bài toán có chu trình đều vô nghiệm

Một số bài toán trên đồ thị có chu trình vẫn giải được, nhưng cần phương pháp phù hợp:

- Đường đi ngắn nhất với cạnh không âm có thể dùng Dijkstra.
- Đường đi ngắn nhất tổng quát có thể cần Bellman–Ford và xử lý chu trình âm.
- Một số hệ phương trình trạng thái cần thuật toán lặp điểm bất động.
- Các bài toán trên đồ thị có thể cần SCC hoặc thứ tự xử lý theo thành phần liên thông mạnh.

Không thể áp dụng memoization đệ quy đơn giản như thể đồ thị là DAG nếu trạng thái có thể quay lại chính nó. Cần chứng minh có đại lượng giảm nghiêm ngặt hoặc dùng thuật toán xử lý chu trình.

## 9. Số trạng thái có thể lớn dù mỗi trạng thái chỉ tính một lần

Memoization loại bỏ việc tính lặp lại, nhưng không bảo đảm số trạng thái là nhỏ.

Nếu một bài toán có \(2^n\) trạng thái khác nhau và tất cả đều có thể đạt tới, tính mỗi trạng thái một lần vẫn cần thời gian ít nhất tỷ lệ với số trạng thái:

\[
T(n)=\Omega(2^n)
\]

Ví dụ, quy hoạch động dùng mặt nạ bit cho mọi tập con có thể có \(2^n\) trạng thái. Memoization tránh tính lại cùng một tập con, nhưng số tập con khác nhau vẫn tăng theo hàm mũ.

Vì vậy, cần phân tích hai câu hỏi riêng:

1. Có bao nhiêu trạng thái phân biệt?
2. Có bao nhiêu lần mỗi trạng thái bị tính lặp nếu không ghi nhớ?

Memoization giải quyết câu hỏi thứ hai. Muốn cải thiện câu hỏi thứ nhất, có thể cần tìm cách rút gọn trạng thái, loại bỏ trạng thái không thể đạt tới, dùng cận để cắt nhánh hoặc thay đổi thuật toán.

### 9.1. Trạng thái có thể đạt tới và trạng thái của toàn miền

Gọi \(S_{\text{all}}\) là tổng số trạng thái có thể biểu diễn theo định nghĩa và \(S_{\text{reach}}\) là số trạng thái thực sự có thể đạt tới từ lời gọi ban đầu.

Memoization top-down thường chỉ tính:

\[
S_{\text{reach}}\leq S_{\text{all}}
\]

Tabulation có thể tính toàn bộ \(S_{\text{all}}\) nếu duyệt hết bảng.

Khi chỉ một phần nhỏ miền trạng thái có thể đạt tới, chênh lệch này có thể đáng kể. Tuy nhiên, nếu trạng thái gốc dẫn đến hầu hết miền, lợi thế về số trạng thái không còn.

### 9.2. Tối ưu hóa trạng thái

Một số cách giảm số trạng thái:

- Loại bỏ tham số không ảnh hưởng kết quả.
- Chuẩn hóa các trạng thái tương đương.
- Chỉ sinh các trạng thái hợp lệ.
- Dùng quan hệ trội để loại trạng thái không thể tốt hơn trạng thái khác.
- Giới hạn miền theo cận bài toán.
- Dùng cấu trúc dữ liệu chuyên biệt để gộp các trạng thái tương đương.

Mọi phép gộp phải có chứng minh rằng các trạng thái bị gộp thực sự có cùng kết quả hoặc một quan hệ đủ mạnh để bảo toàn đáp án tối ưu.

## 10. Phân tích độ phức tạp theo trạng thái

Giả sử:

- S là số trạng thái phân biệt được tính.
- E là tổng số cạnh phụ thuộc được duyệt.
- \(g(s)\) là công việc cục bộ tại trạng thái s.
- \(h\) là chi phí một lần tra cứu hoặc ghi cache.

Nếu mỗi trạng thái được mở rộng một lần, thời gian có thể được mô tả bởi:

\[
T=O\left(
\sum_{s}g(s)+E\cdot h
\right)
\]

Nếu cache dùng hash table với chi phí kỳ vọng O(1), ta có:

\[
T=O\left(\sum_s g(s)+E\right)
\]

Nếu mỗi trạng thái có tối đa k phụ thuộc và k là hằng số, thì \(E=O(S)\). Khi công việc cục bộ cũng hằng số:

\[
T=O(S)
\]

Đây là lý do nhiều bài quy hoạch động được mô tả có thời gian tuyến tính theo số trạng thái.

### 10.1. Nếu số phụ thuộc không cố định

Trong một trạng thái, thuật toán có thể phải xét nhiều lựa chọn. Ví dụ, bài toán đổi tiền với m loại mệnh giá và số tiền đích A có thể có khoảng \(A+1\) trạng thái theo số tiền còn lại, nhưng mỗi trạng thái thử tối đa m loại tiền.

Khi đó:

\[
S=O(A),\qquad E=O(Am)
\]

và thời gian thường là:

\[
T=O(Am)
\]

trong mô hình phép toán đơn vị.

Không nên chỉ đếm số trạng thái rồi bỏ qua số lựa chọn được xét trong mỗi trạng thái.

### 10.2. Chi phí cache không phải lúc nào cũng hằng số

Nếu khóa là tuple dài k và mỗi lần so sánh cần O(k), chi phí tra cứu có thể phụ thuộc k. Nếu hash table gặp va chạm nhiều, thời gian xấu nhất cũng có thể lớn hơn kỳ vọng.

Khi cần cận chặt hoặc bảo đảm xấu nhất, phải nêu rõ cấu trúc dữ liệu dùng cho cache và giả định về thao tác của nó.

## 11. Phân tích bộ nhớ

Memoization lưu kết quả của các trạng thái đã tính. Nếu có S trạng thái và mỗi kết quả chiếm một ô nhớ cố định, bảng cache cần:

\[
M_{\text{cache}}=O(S)
\]

Nếu mỗi trạng thái có kích thước kết quả \(b_s\) byte hoặc bit, tổng bộ nhớ kết quả cần được tính theo:

\[
M_{\text{values}}=\sum_s b_s
\]

Ngoài cache, đệ quy top-down còn dùng ngăn xếp. Nếu độ sâu tối đa là D và mỗi khung có kích thước hằng số:

\[
M_{\text{stack}}=O(D)
\]

Tổng bộ nhớ phụ có thể viết:

\[
M=O(S+D)
\]

trong mô hình mỗi trạng thái và mỗi khung là một đơn vị. Nếu kết quả hoặc khóa có kích thước thay đổi, phải tính thêm kích thước biểu diễn của chúng.

### 11.1. Cache có thể lớn hơn ngăn xếp

Trong bài toán lưới, số trạng thái được lưu có thể là \(O(RC)\), còn độ sâu đệ quy là \(O(R+C)\). Bảng memo thường chiếm phần lớn bộ nhớ.

Trong một bài toán khác, số trạng thái có thể ít nhưng chuỗi phụ thuộc sâu, khiến ngăn xếp trở thành phần đáng kể.

Do đó, không nên xem memoization là cách giảm bộ nhớ trong mọi trường hợp. Nó thường đổi thời gian tính lặp lấy bộ nhớ lưu kết quả.

### 11.2. Lưu mọi trạng thái hay chỉ giữ trạng thái cần thiết?

Nếu một trạng thái đã được dùng xong và không thể được yêu cầu lại theo thứ tự xử lý, có thể giải phóng kết quả. Một thuật toán tabulation có thể chỉ giữ vài lớp trạng thái trước đó.

Tuy nhiên, nếu dùng memoization top-down và muốn bảo đảm không tính lại trạng thái khi nó xuất hiện ở nhánh khác, phải giữ kết quả đến khi không còn lời gọi nào cần nó. Xóa cache quá sớm có thể khiến trạng thái bị tính lại.

## 12. Tính đúng đắn của memoization

Một cache đúng phải bảo toàn kết quả mà thuật toán không ghi nhớ sẽ trả về.

Có thể chứng minh bằng quy nạp theo thứ tự phụ thuộc nếu đồ thị trạng thái là DAG.

Giả sử với mọi trạng thái phụ thuộc t của s, giá trị được cache hoặc tính ra đều đúng. Thuật toán kết hợp các giá trị phụ thuộc theo đúng công thức chuyển trạng thái của bài toán. Khi đó, kết quả của s cũng đúng.

Với trạng thái cơ sở, kết quả được gán trực tiếp theo định nghĩa bài toán. Vì vậy, theo quy nạp ngược trên thứ tự topo, mọi trạng thái được tính đều có kết quả đúng.

### 12.1. Bất biến của cache

Một bất biến hữu ích là:

> Với mọi khóa ở trạng thái **DONE**, giá trị lưu trong cache chính là kết quả của bài toán con được khóa đó biểu diễn.

Ta duy trì bất biến bằng ba bước:

1. Chỉ trả cache hit khi khóa đã có kết quả hoàn chỉnh.
2. Chỉ ghi **DONE** sau khi đã tính xong và kết hợp đúng mọi phụ thuộc.
3. Không dùng lại cache nếu dữ liệu hoặc tham số ngữ cảnh làm thay đổi ý nghĩa của khóa.

Nếu một phép tính thất bại giữa chừng, không được để lại kết quả một phần như thể đó là kết quả hoàn chỉnh.

### 12.2. Lỗi khi lưu trước khi tính xong

Nếu lưu một giá trị mặc định vào cache trước khi tính các phụ thuộc, lời gọi đệ quy quay lại cùng trạng thái có thể nhận giá trị chưa hoàn chỉnh. Điều này chỉ đúng khi thuật toán có thiết kế đặc biệt cho phép dùng giá trị tạm thời.

Trong thuật toán DAG thông thường, hãy phân biệt rõ **IN_PROGRESS** với **DONE**. Dấu đang tính dùng để phát hiện chu trình; nó không phải kết quả hợp lệ để trả về.

## 13. Cache, dữ liệu thay đổi và vòng đời kết quả

Memoization chỉ đúng nếu kết quả vẫn hợp lệ trong suốt thời gian sử dụng.

### 13.1. Dữ liệu đầu vào bất biến

Nếu bài toán được tính trên một lưới hoặc mảng cố định, cache theo tọa độ hoặc chỉ số có thể được dùng an toàn trong một lần chạy.

Nếu một ô trên lưới thay đổi từ trống thành vật cản, kết quả của các ô phụ thuộc có thể thay đổi. Cache cũ cần được xóa hoặc cập nhật theo quan hệ phụ thuộc.

### 13.2. Cache theo phiên bản dữ liệu

Với dịch vụ tính toán trên dữ liệu có thể cập nhật, có thể đưa phiên bản dữ liệu vào khóa:

\[
key=(state,\ version)
\]

Khi dữ liệu thay đổi, phiên bản tăng. Các kết quả của phiên bản cũ không bị nhầm với kết quả mới.

Cách này giúp phân tách kết quả theo ngữ cảnh, nhưng cache vẫn có thể cần chính sách thu hồi để tránh tăng bộ nhớ không giới hạn.

### 13.3. Lưu kết quả lỗi hoặc ngoại lệ

Nếu phép tính có thể thất bại, cần quyết định lỗi có được cache hay không.

- Lỗi tạm thời do tài nguyên hoặc I/O có thể cần thử lại.
- Lỗi xác định do đầu vào không hợp lệ có thể được lưu nếu ngữ nghĩa cho phép.
- Kết quả dở dang không được đánh dấu là hoàn tất.

Quyết định này là một phần của hợp đồng cache, không nên để phụ thuộc vào tình cờ của cách cài đặt.

## 14. Memoization trong môi trường song song

Trong thực thi tuần tự, thứ tự kiểm tra cache và ghi kết quả tạo ra một lần tính hoàn chỉnh cho mỗi trạng thái. Trong môi trường song song, cần xét tranh chấp.

Giả sử hai worker cùng yêu cầu trạng thái s:

1. Worker A kiểm tra cache và thấy chưa có.
2. Worker B cũng kiểm tra cache trước khi A ghi kết quả và thấy chưa có.
3. Cả hai cùng tính s.
4. Cả hai ghi kết quả.

Kết quả cuối có thể giống nhau nếu phép tính thuần, nhưng công việc đã bị lặp. Như vậy, cache thông thường chưa bảo đảm “mỗi trạng thái chỉ tính một lần” khi có truy cập đồng thời.

### 14.1. Cơ chế tính một lần theo khóa

Một cách tiếp cận là lưu một promise hoặc future cho mỗi khóa ngay khi worker đầu tiên bắt đầu tính. Các worker khác thấy khóa đang được xử lý sẽ chờ cùng kết quả.

Mã giả khái niệm:

    function get_or_compute(key):
        entry = cache.get_or_create_atomic(key)

        if entry.is_completed:
            return entry.value

        if entry.has_owner:
            return wait_for(entry.promise)

        claim_ownership(entry)
        value = compute(key)
        complete(entry.promise, value)
        return value

Chi tiết triển khai cần bảo đảm chỉ một worker nhận quyền tính, các worker khác chờ, và lỗi được truyền cho mọi bên đang chờ.

### 14.2. Đồng bộ có chi phí

Khóa, promise và đồng bộ có chi phí thời gian và bộ nhớ. Nếu trạng thái rất nhỏ, chi phí đồng bộ có thể lớn hơn lợi ích tránh tính lặp.

Vì vậy, trong thuật toán song song, mục tiêu có thể là cân bằng giữa:

- Số lần tính trùng.
- Chi phí đồng bộ.
- Khả năng phân chia công việc.
- Mức tranh chấp trên các khóa phổ biến.
- Bộ nhớ cho kết quả và đối tượng chờ.

Không nên mặc định rằng thêm cache vào chương trình song song sẽ tự động giảm tổng thời gian.

## 15. Đo thực nghiệm và kiểm chứng bảo đảm

Phân tích lý thuyết cho biết số trạng thái, số cạnh và số phép toán theo mô hình. Đo thực nghiệm có thể giúp kiểm tra cài đặt có thật sự tận dụng cache hay không.

Một cách đo hữu ích là đếm riêng:

- Tổng số lần vào hàm.
- Số cache hit.
- Số cache miss.
- Số trạng thái được mở rộng.
- Số phép chuyển trạng thái.
- Số byte hoặc mục đang được cache giữ.
- Thời gian tính và thời gian tra cứu.

Với bài toán lưới, nếu mỗi trạng thái trong lưới được mở rộng tối đa một lần, bộ đếm cache miss không vượt quá \(RC\). Số lần gọi có thể lớn hơn do các phụ thuộc cùng yêu cầu một trạng thái, nhưng tổng số lời gọi vẫn bị chặn theo số cạnh được xét.

### 15.1. Cẩn thận với kết quả đo

Thời gian chạy có thể bị ảnh hưởng bởi:

- Kích thước đầu vào.
- Cache nóng hay lạnh.
- Cấp phát bộ nhớ.
- Bộ gom rác.
- Tranh chấp giữa các luồng.
- Tối ưu hóa của trình biên dịch.
- Chi phí I/O nếu trạng thái hoặc kết quả được lưu ngoài bộ nhớ.

Để so sánh công bằng, cần dùng cùng đầu vào, cùng cấu hình, cùng quy ước đo và lặp lại phép đo. Bộ đếm trạng thái giúp giải thích vì sao thời gian thay đổi, thay vì chỉ quan sát một con số thời gian.

### 15.2. Bộ nhớ đệm ngoài RAM

Nếu số trạng thái lớn hơn khả năng giữ trong RAM, có thể lưu kết quả trong cơ sở dữ liệu hoặc tệp. Khi đó, chi phí I/O có thể chi phối thời gian.

Mô hình chỉ đếm phép cộng và phép tra cứu trong bộ nhớ sẽ không đủ. Cần tính số lần đọc/ghi, kích thước bản ghi, cách tổ chức chỉ mục và chi phí truy cập ngẫu nhiên.

Memoization vẫn có ý nghĩa về mặt logic, nhưng bảo đảm thời gian phải xét cả chi phí lưu trữ thực tế.

## 16. Những lỗi thường gặp

**Nhầm một lần tính với một lần gọi hàm.** Cache hit vẫn là một lần vào hàm và một lần tra cứu, chỉ không mở rộng lại trạng thái.

**Dùng khóa thiếu tham số.** Hai bài toán con khác nhau bị gộp vào cùng một kết quả, gây sai đáp án.

**Dùng kết quả hợp lệ làm dấu chưa tính.** Trạng thái có kết quả 0 hoặc false liên tục bị tính lại.

**Quên lưu trạng thái cơ sở.** Nếu trạng thái cơ sở được yêu cầu nhiều lần nhưng không được cache, số lần xử lý cơ sở có thể tăng. Điều này có thể vẫn nằm trong O(E), nhưng không còn đúng phát biểu mọi trạng thái được xử lý một lần.

**Lưu kết quả trước khi hoàn tất.** Trạng thái khác có thể đọc giá trị chưa hoàn chỉnh.

**Không phát hiện chu trình.** Lời gọi có thể quay lại trạng thái đang tính và lặp vô hạn.

**Cho rằng memoization luôn làm thuật toán đa thức.** Nếu có \(2^n\) trạng thái phân biệt, tính mỗi trạng thái một lần vẫn có thể tốn thời gian hàm mũ.

**Bỏ qua chi phí cache.** Tạo khóa, băm, so sánh, cấp phát và lưu kết quả đều có chi phí.

**Dùng cache sau khi dữ liệu thay đổi.** Kết quả cũ có thể không còn đúng với đầu vào mới.

**Giả định truy cập song song tự động chỉ tính một lần.** Hai worker có thể cùng cache miss nếu không có đồng bộ theo khóa.

**Đồng nhất bộ nhớ cache với tổng bộ nhớ.** Cần cộng thêm ngăn xếp, khóa, kết quả lớn và cấu trúc phụ.

## 17. Quy trình thiết kế và chứng minh memoization

Khi áp dụng ghi nhớ kết quả, có thể dùng quy trình sau:

1. **Xác định bài toán con.** Viết rõ đầu ra cần tính cho một trạng thái.
2. **Chọn trạng thái.** Liệt kê tất cả tham số ảnh hưởng đến kết quả.
3. **Xác định khóa.** Bảo đảm các trạng thái tương đương có cùng khóa và các trạng thái khác nhau không bị gộp nhầm.
4. **Viết trường hợp cơ sở.** Nêu rõ giá trị trả về và quyết định có lưu vào cache hay không.
5. **Viết quan hệ phụ thuộc.** Liệt kê các trạng thái cần để tính trạng thái hiện tại.
6. **Chứng minh kết thúc.** Chỉ ra đại lượng giảm hoặc thứ tự topo của đồ thị phụ thuộc.
7. **Phân biệt cache hit và miss.** Dùng dấu chưa tính riêng biệt với mọi kết quả hợp lệ.
8. **Lưu kết quả hoàn chỉnh.** Chỉ đánh dấu trạng thái hoàn tất sau khi tính xong.
9. **Xét vòng đời cache.** Quyết định khi nào cache được dùng lại, xóa hoặc thay thế.
10. **Phân tích số trạng thái và cạnh.** Đếm S, E, chi phí mỗi trạng thái và chi phí tra cứu.
11. **Phân tích bộ nhớ.** Tính cache, độ sâu ngăn xếp và kích thước kết quả.
12. **Xử lý thực thi song song nếu có.** Dùng đồng bộ theo khóa nếu cần bảo đảm chỉ một worker tính trạng thái.
13. **Kiểm chứng cài đặt.** Dùng bộ đếm cache hit/miss và so sánh kết quả với cách giải độc lập trên đầu vào nhỏ.

Một chứng minh đầy đủ cần nêu rõ điều kiện mà dưới đó mỗi trạng thái được tính tối đa một lần. Không nên biến nhận xét đúng trong một cài đặt cụ thể thành một bảo đảm vô điều kiện cho mọi cache.

## 18. Bài tập tự kiểm tra

### Bài 1: Nhận diện trạng thái

Trong bài toán đếm đường đi trên lưới cố định, trạng thái \((r,c)\) biểu diễn điều gì? Vì sao không cần lưu toàn bộ đường đi đã dùng để đến ô đó?

**Đáp án tham khảo:** Trạng thái biểu diễn số đường đi từ điểm bắt đầu đến ô \((r,c)\), hoặc bài toán con cần giải tại ô đó. Với luật đi chỉ xuống và sang phải trên lưới cố định, kết quả tiếp tục chỉ phụ thuộc tọa độ và lưới, không phụ thuộc đường đã đi để đến ô.

### Bài 2: Khóa thiếu thông tin

Trong bài toán ba lô, trạng thái đúng là \(DP(i,w)\). Vì sao chỉ lưu theo w có thể sai?

**Đáp án tham khảo:** Cùng sức chứa w nhưng chỉ số i khác nhau nghĩa là tập vật phẩm còn được xét khác nhau. Kết quả tối ưu có thể khác. Khóa cần cả i và w.

### Bài 3: Kết quả bằng 0

Một trạng thái có kết quả hợp lệ bằng 0. Vì sao không thể dùng 0 làm dấu chưa tính?

**Đáp án tham khảo:** Mỗi lần tra cache, thuật toán sẽ nhầm kết quả 0 với trạng thái chưa tính và tính lại. Cần dùng sentinel riêng như UNSEEN hoặc một cờ computed.

### Bài 4: Số trạng thái và số lời gọi

Một trạng thái s được yêu cầu từ 5 trạng thái cha khác nhau. Nếu s đã được tính và lưu ở lần đầu, các lần yêu cầu tiếp theo làm gì?

**Đáp án tham khảo:** Mỗi lần vẫn có thể vào hàm hoặc thực hiện thao tác tra cứu, nhưng đều là cache hit và trả kết quả đã lưu. s chỉ có một lần mở rộng thành phép tính hoàn chỉnh trong lần chạy không mất cache.

### Bài 5: Phân tích lưới

Một lưới có R hàng, C cột; mỗi ô có tối đa hai phụ thuộc. Nếu mỗi ô được mở rộng tối đa một lần, hãy nêu cận thời gian và bộ nhớ bảng trong mô hình phép toán đơn vị.

**Đáp án tham khảo:** Có tối đa \(RC\) trạng thái và \(2RC\) cạnh phụ thuộc. Thời gian là \(O(RC)\), bộ nhớ bảng là \(O(RC)\) mục. Đệ quy top-down còn có ngăn xếp độ sâu tối đa \(O(R+C)\).

### Bài 6: Chu trình

Một trạng thái gọi lại chính nó trước khi lưu kết quả. Vì sao memoization thông thường không chặn được vòng lặp này?

**Đáp án tham khảo:** Kết quả chưa được lưu nên lần gọi quay lại vẫn thấy cache miss. Cần chứng minh đồ thị phụ thuộc không chu trình, hoặc đánh dấu IN_PROGRESS và dùng thuật toán riêng để xử lý chu trình.

### Bài 7: Số trạng thái hàm mũ

Một thuật toán có \(2^n\) trạng thái phân biệt và mỗi trạng thái được tính đúng một lần. Có thể kết luận thuật toán chạy đa thức không?

**Đáp án tham khảo:** Không. Số trạng thái đã là hàm mũ, nên riêng việc xử lý từng trạng thái cũng có thể cần \(\Omega(2^n)\) thời gian.

### Bài 8: Cache bị loại bỏ

Một cache dùng chính sách LRU có thể xóa trạng thái đã tính. Khi trạng thái đó được yêu cầu lại, điều gì xảy ra?

**Đáp án tham khảo:** Trạng thái trở thành cache miss và có thể phải tính lại. Vì vậy, cache có loại bỏ không bảo đảm mỗi trạng thái chỉ được tính một lần trong toàn bộ lần chạy.

### Bài 9: Thực thi song song

Hai worker đồng thời yêu cầu cùng khóa chưa có trong cache. Làm sao tránh cả hai cùng tính trạng thái?

**Đáp án tham khảo:** Dùng thao tác tạo hoặc nhận quyền tính nguyên tử theo khóa, hoặc lưu promise/future để worker đầu tiên tính còn worker sau chờ cùng kết quả. Cần đồng bộ để không có hai cache miss cùng được mở rộng.

### Bài 10: Phân biệt memoization và tabulation

Một bài toán có 100 trạng thái nhưng từ trạng thái gốc chỉ đạt tới 12 trạng thái. Memoization top-down và tabulation điền toàn bộ bảng có thể khác nhau thế nào?

**Đáp án tham khảo:** Memoization thường chỉ tính 12 trạng thái đạt tới; tabulation có thể tính cả 100 trạng thái nếu duyệt toàn bộ bảng. Tabulation có thứ tự rõ và không cần ngăn xếp đệ quy; memoization tránh các trạng thái không cần đến.

## 19. Ghi nhớ

Memoization lưu kết quả theo khóa trạng thái để các lần yêu cầu sau dùng lại. Trong một lần chạy tuần tự, nếu khóa xác định đúng bài toán con, kết quả ổn định, cache giữ kết quả, trạng thái được tính hoàn chỉnh trước khi đánh dấu xong và đồ thị phụ thuộc không chu trình, mỗi trạng thái được mở rộng tối đa một lần.

Điều đó không có nghĩa hàm chỉ được gọi một lần cho mỗi trạng thái. Những lần gọi tiếp theo vẫn có thể tạo cache hit; số lần gọi và số phép tra cứu thường phụ thuộc số cạnh phụ thuộc E, trong khi số lần mở rộng phụ thuộc số trạng thái S. Thời gian cần được phân tích theo S, E, công việc tại mỗi trạng thái và chi phí cấu trúc cache.

Memoization giảm việc tính lặp nhưng không tự làm nhỏ không gian trạng thái, không xử lý chu trình nếu thiếu thuật toán phù hợp và không bảo đảm tính một lần khi cache bị xóa hoặc nhiều worker cùng tính một khóa. Hãy thiết kế trạng thái đầy đủ, dùng dấu chưa tính riêng, chứng minh thứ tự phụ thuộc, tính riêng thời gian và bộ nhớ, rồi kiểm chứng số cache hit và cache miss trong cài đặt.
