# Phân biệt bài toán không thể giải tổng quát với bài toán quá tốn tài nguyên

## 1. Hai giới hạn rất khác nhau của tính toán

Hãy tưởng tượng hai yêu cầu:

1. “Cho một tập hàng nghìn điểm giao hàng, tìm hành trình ngắn nhất ghé qua tất cả các điểm rồi quay về nơi xuất phát.”
2. “Cho mã nguồn của một chương trình bất kỳ và dữ liệu đầu vào bất kỳ, hãy luôn trả lời đúng chương trình đó có dừng hay sẽ chạy mãi.”

Cả hai đều có thể khiến người lập trình cảm thấy “máy tính không giải nổi”. Nhưng nguyên nhân khác nhau về bản chất.

Với bài toán hành trình trên một tập điểm hữu hạn và các chi phí đã được xác định rõ, có thể **liệt kê mọi hành trình hợp lệ**, tính chi phí và chọn hành trình ngắn nhất. Thuật toán vét cạn có thể cần thời gian cực lớn, nhưng **về mặt lý thuyết nó kết thúc** và cho kết quả chính xác.

Ngược lại, **bài toán dừng (Halting Problem)** ở yêu cầu thứ hai không có thuật toán tổng quát nào có thể luôn trả lời đúng “dừng/không dừng” và tự kết thúc trên **mọi** chương trình cùng **mọi** đầu vào, trong mô hình tính toán thông thường như máy Turing. Đây là một **giới hạn về khả năng tính toán**, không chỉ là thiếu phần cứng mạnh hoặc thuật toán tốt.

Hai câu hỏi nền tảng cần được tách riêng:

- **Tính tính được và tính quyết định được (computability/decidability):** có tồn tại một thuật toán tổng quát giải đúng bài toán cho mọi đầu vào hợp lệ và kết thúc trong thời gian hữu hạn hay không?
- **Độ phức tạp và tính khả thi (complexity/tractability):** nếu có thuật toán, lượng thời gian và bộ nhớ cần dùng tăng nhanh đến mức nào theo kích thước đầu vào?

Bài học thuộc chương **Mô hình tính toán** của nền tảng khoa học máy tính. Nó kết nối logic, thuật toán, cấu trúc dữ liệu, độ phức tạp với cách phần mềm chạy trên CPU, hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu là hiểu đúng **ranh giới của giải thuật** trước khi lựa chọn cách triển khai.

## 2. Để so sánh, cần phát biểu bài toán thật chính xác

Một **bài toán tính toán (computational problem)** là một yêu cầu xác định đầu ra cần tính từ những đầu vào hợp lệ. Ta phải nêu rõ **miền đầu vào**, **kiểu đầu ra** và **điều kiện để kết quả được coi là đúng**.

Ví dụ:

| Yêu cầu | Miền đầu vào | Kết quả mong muốn |
| --- | --- | --- |
| Tìm số lớn nhất | Dãy hữu hạn không rỗng các số nguyên có biểu diễn xác định | Một phần tử lớn nhất |
| Kiểm tra đường đi | Đồ thị hữu hạn, hai đỉnh `s`, `t` | Có/không có đường từ `s` đến `t` |
| Quyết định SAT | Công thức Boolean hữu hạn | Có/không có phép gán làm công thức đúng |
| Tìm chu trình du lịch ngắn nhất | Đồ thị hữu hạn với trọng số nguyên xác định | Một hành trình hợp lệ có tổng trọng số nhỏ nhất |
| Bài toán dừng tổng quát | Mã chương trình bất kỳ và đầu vào của nó | Chương trình có dừng hay không |

Nếu không nói rõ miền đầu vào, hai người có thể dùng cùng tên một bài toán nhưng thực ra giải **hai bài toán khác nhau**.

Ví dụ, “chương trình có dừng không?” có thể chỉ hỏi các chương trình **không có vòng lặp và không có đệ quy**, hoặc hỏi **mọi chương trình trong một ngôn ngữ đủ sức mô phỏng máy Turing**. Trường hợp đầu có thể phân tích được trong một mô hình hữu hạn phù hợp; trường hợp tổng quát là không quyết định được.

### 2.1. Bài toán quyết định và bài toán tìm kiếm

**Bài toán quyết định (decision problem)** yêu cầu kết quả dạng **Có/Không**. Ví dụ: “Có một chu trình đi qua mọi thành phố với tổng chi phí không vượt `B` không?”

**Bài toán tìm kiếm (search problem)** yêu cầu tìm một đối tượng đáp ứng điều kiện. Ví dụ: “Hãy đưa ra một chu trình có chi phí không vượt `B`, nếu có.”

**Bài toán tối ưu (optimization problem)** yêu cầu tìm phương án tốt nhất, ví dụ “chu trình có chi phí thấp nhất”.

Phân biệt này hữu ích vì các lớp độ phức tạp **P, NP, NP-complete** được định nghĩa chuẩn cho **bài toán quyết định**. Để phân tích bài toán tối ưu, người ta thường xét phiên bản quyết định tương ứng hoặc dùng các khái niệm độ phức tạp dành cho bài toán tìm kiếm/tối ưu.

### 2.2. Mã hóa đầu vào thành chuỗi hữu hạn

Trong lý thuyết tính toán cổ điển, đầu vào thường được mã hóa thành **chuỗi hữu hạn trên một bảng chữ cái hữu hạn**, chẳng hạn dãy bit. Số `n` trong phân tích độ phức tạp thường là **độ dài bản mã đầu vào**, không mặc nhiên bằng giá trị số học lớn nhất xuất hiện trong dữ liệu.

Ví dụ, số nguyên `N` trong hệ nhị phân cần khoảng \(\lfloor\log_2 N\rfloor+1\) bit khi `N>0`. Vì vậy thuật toán chạy `O(N)` bước có thể thực chất là **thời gian hàm mũ theo số bit của N**.

Một đầu vào hữu hạn không nhất thiết làm việc tìm lời giải trở nên dễ: số đầu vào có thể dài tùy ý và chương trình có thể chạy với lượng thời gian không bị chặn trước.

## 3. Thuật toán tổng quát có nghĩa là gì?

Một **thuật toán** theo nghĩa lý thuyết là một phương pháp tính toán có các bước xác định, có thể thực thi trong một mô hình tính toán đã chỉ rõ.

Đối với **thuật toán quyết định**, yêu cầu mạnh nhất thường là:

1. Nhận mọi đầu vào thuộc miền được định nghĩa.
2. **Luôn kết thúc** sau hữu hạn bước với mọi đầu vào đó.
3. Trả lời **đúng** Có hoặc Không theo đặc tả.

Một thuật toán đáp ứng cả ba điều kiện được gọi là một **bộ quyết định (decider)** cho bài toán.

Có những chương trình **đúng mỗi khi chúng trả lời** nhưng có thể không bao giờ kết thúc trên một số đầu vào. Những chương trình ấy không phải bộ quyết định cho bài toán tổng quát.

### 3.1. “Chưa tìm thấy lời giải” không có nghĩa “không có lời giải”

Xét chương trình thử lần lượt các số tự nhiên để tìm `x` thỏa một vị từ `P(x)`:

~~~text
x := 0
lặp:
    nếu P(x) đúng:
        trả về x
    x := x + 1
~~~

Nếu tồn tại nhân chứng và mỗi phép kiểm tra `P(x)` kết thúc, chương trình cuối cùng có thể tìm thấy. Nhưng nếu **không có nhân chứng**, vòng lặp có thể chạy mãi. Việc đã thử một tỷ giá trị mà chưa thấy nhân chứng không chứng minh rằng **không có** nhân chứng.

Trong các bài toán tổng quát, sự khác nhau giữa:

- **Có cách xác nhận một trường hợp Có khi tìm thấy chứng cứ**, và
- **Có cách luôn phân xử Có hoặc Không trong thời gian hữu hạn**

là một ranh giới quan trọng.

### 3.2. Không nên đồng nhất “vô hạn thời gian” với “không quyết định được”

Một chương trình có thể chạy quá lâu, một phép tìm kiếm có thể duyệt số lượng trường hợp lớn hơn số hạt trong vũ trụ, nhưng nếu tồn tại một thuật toán dừng đúng trên mọi đầu vào thì bài toán ấy vẫn **quyết định được** về mặt lý thuyết.

Ngược lại, nếu một bài toán **không quyết định được**, tăng ngân sách thời gian hoặc bộ nhớ mà vẫn yêu cầu một thuật toán tổng quát luôn đúng và luôn dừng sẽ **không** giải quyết được rào cản logic.

## 4. Mô hình tính toán và luận đề Church–Turing

Để nói điều gì “tính được”, phải có mô hình chính thức cho khái niệm **phương pháp tính toán**.

Một mô hình cổ điển là **máy Turing**: một bộ điều khiển hữu hạn trạng thái có thể đọc, ghi và di chuyển trên một băng ký hiệu trừu tượng. Máy này lý tưởng hóa việc tính toán thành các bước rời rạc với bộ nhớ có thể mở rộng khi cần.

Các mô hình khác như **hàm đệ quy**, **lambda calculus** và nhiều hệ lập trình tổng quát có thể biểu diễn cùng lớp các hàm tính được trong cách hiểu chuẩn. **Luận đề Church–Turing** phát biểu rằng các hàm có thể tính bằng một phương pháp hiệu quả theo nghĩa trực giác đều thuộc lớp hàm tính được bởi máy Turing.

Hai lưu ý:

- Đây là **luận đề liên hệ một khái niệm trực giác với mô hình hình thức**, không phải một định lý có thể chứng minh chỉ từ định nghĩa máy Turing.
- Các kết quả “không quyết định được” được chứng minh **trong một mô hình**; chúng được áp dụng rộng rãi vì các mô hình tính toán thông dụng có năng lực tương đương đối với tính tính được, trong những giả định thích hợp.

Máy Turing không mô tả chính xác cache CPU, thời gian mạng hoặc hiệu năng ổ cứng. Nó là **mô hình để nghiên cứu khả năng tính toán và các giới hạn căn bản**, còn khi phân tích chi phí thực tế cần tính đến kiến trúc và môi trường chạy.

### 4.1. Hệ thống hữu hạn khác với máy có đầu vào dài tùy ý

Máy tính vật lý có RAM và thời gian hữu hạn. Lý thuyết xét các thuật toán có thể xử lý đầu vào **dài tùy ý**, dù mỗi đầu vào cụ thể là hữu hạn.

Nếu ta cố định một tập **hữu hạn** những đầu vào và mỗi đầu vào đã có một đáp án Có/Không xác định, về mặt toán học có thể mã hóa tất cả đáp án trong một bảng tra hữu hạn. Nhưng bảng ấy có thể không xây dựng được trên thực tế và không đem lại một thuật toán cho **mọi kích thước đầu vào**. Giới hạn lý thuyết xuất hiện khi yêu cầu một phương pháp **đồng nhất, tổng quát** cho cả họ đầu vào không bị chặn kích thước.

## 5. “Quyết định được”, “nhận biết được”, “không quyết định được”

Trong các bài toán quyết định trên chuỗi hữu hạn, ta thường xem những đầu vào có đáp án Có như một **ngôn ngữ hình thức** `L`.

### 5.1. Bài toán quyết định được

Bài toán **quyết định được (decidable)** nếu có thuật toán kết thúc và trả lời đúng Có/Không với **mọi** đầu vào.

Ví dụ, cho đồ thị hữu hạn và hai đỉnh, thuật toán BFS có thể quyết định có đường đi giữa chúng hay không. Với `V` đỉnh và `E` cạnh, BFS có thời gian `O(V+E)` theo cách biểu diễn danh sách kề thông dụng, bỏ qua chi phí mã hóa chi tiết.

### 5.2. Bài toán nhận biết được

Một ngôn ngữ `L` được gọi là **nhận biết được bởi máy Turing** (*Turing-recognizable*, còn gọi là **semi-decidable**, hoặc **đệ quy liệt kê được** trong thuật ngữ truyền thống) nếu có chương trình:

- Trên đầu vào thuộc `L`: **chắc chắn dừng và chấp nhận**.
- Trên đầu vào không thuộc `L`: có thể dừng và từ chối, **hoặc chạy mãi**.

Điều kiện này yếu hơn quyết định được. Một chương trình chạy mô phỏng cho đến khi thấy dấu hiệu “Có” có thể nhận biết các trường hợp Có nhưng không thể kết luận Không sau một thời hạn bất kỳ.

Mọi bài toán quyết định được đều nhận biết được, nhưng **không phải** bài toán nhận biết được nào cũng quyết định được.

### 5.3. Khi cả Có lẫn Không đều có cách nhận biết

Một kết quả căn bản là:

> Một ngôn ngữ `L` quyết định được **khi và chỉ khi** cả `L` lẫn phần bù của `L` đều nhận biết được.

Chiều quan trọng: nếu có một chương trình nhận biết Có và một chương trình khác nhận biết Không, ta có thể **mô phỏng xen kẽ từng bước** của hai chương trình. Vì đầu vào thuộc chính xác một trong hai tập, cuối cùng sẽ có một bộ nhận biết chấp nhận; khi ấy ta trả lời tương ứng.

Không được chạy bộ thứ nhất đến khi nó dừng rồi mới thử bộ thứ hai, vì bộ thứ nhất có thể chạy mãi. Chính kỹ thuật **xen kẽ (dovetailing)** bảo đảm tiến triển ở cả hai nhánh.

### 5.4. Bảng so sánh năng lực

| Kiểu bài toán | Với đầu vào Có | Với đầu vào Không | Bảo đảm thuật toán quyết định tổng quát? |
| --- | --- | --- | --- |
| Quyết định được | Dừng, trả lời Có | Dừng, trả lời Không | **Có** |
| Nhận biết được nhưng không quyết định được | Có cách nhận biết dừng khi Có | Bộ nhận biết có thể chạy mãi khi Không | **Không** |
| Không nhận biết được | Không tồn tại bộ nhận biết thỏa yêu cầu cho mọi trường hợp Có | Không có bảo đảm nhận biết tổng quát | **Không** |

“Không quyết định được” **không có nghĩa không có ví dụ nào giải được**; có những đầu vào cụ thể vẫn có thể xác định kết quả bằng lập luận hoặc chạy chương trình.

## 6. Bài toán dừng: ví dụ kinh điển của điều không thể quyết định tổng quát

**Bài toán dừng (Halting Problem)** hỏi:

> Cho mô tả một chương trình `P` đủ tổng quát và một đầu vào `x`, chương trình `P(x)` có cuối cùng kết thúc hay không?

Ta biểu diễn tập các cặp dừng là:

\[
HALT=\{\langle P,x\rangle\mid P\text{ dừng trên đầu vào }x\}.
\]

Ký hiệu \(\langle P,x\rangle\) là một cách mã hóa cặp **chương trình và dữ liệu đầu vào** thành chuỗi hữu hạn để máy có thể xử lý.

### 6.1. Vì sao chỉ chạy thử không quyết định được?

Có thể mô phỏng `P(x)`:

- Nếu nó dừng, ta quan sát được và kết luận **Có**.
- Nếu chưa dừng sau 1 giây, 1 giờ hoặc 1 triệu tỷ bước, ta vẫn chưa biết liệu nó **sắp dừng** hay **không bao giờ dừng**.

Do đó cách mô phỏng đơn thuần **nhận biết** được các cặp thuộc `HALT`, nhưng không trả lời Không một cách tổng quát.

### 6.2. Chứng minh không quyết định được bằng đường chéo

Giả sử để phản chứng rằng tồn tại thuật toán hoàn hảo `H(program, input)`:

- `H` **luôn dừng**.
- `H` trả về `True` khi chương trình `program` dừng trên `input`.
- `H` trả về `False` khi chương trình ấy chạy mãi.

Dùng chính `H` để xây một chương trình `D` có hành vi “đi ngược lại dự đoán”:

~~~python
# MÃ GIẢ: H được giả định tồn tại, không phải hàm Python có thật.
def D(program_code):
    if H(program_code, program_code):
        while True:
            pass
    else:
        return "da dung"
~~~

Trong mô hình lý thuyết, `D` là một chương trình hợp lệ và có một mã mô tả hữu hạn, gọi là `d`. Hãy xét **chính chương trình D trên đầu vào d**, tức `D(d)`.

- **Trường hợp 1:** `H(d,d) = True`. `H` dự đoán `D(d)` dừng. Nhưng theo định nghĩa `D`, nó vào vòng lặp vô hạn, **không dừng**. Dự đoán sai.
- **Trường hợp 2:** `H(d,d) = False`. `H` dự đoán `D(d)` không dừng. Nhưng `D` đi vào nhánh `else` và **dừng**. Dự đoán cũng sai.

Cả hai khả năng đều mâu thuẫn với giả thiết `H` luôn đúng. Vậy **không tồn tại bộ quyết định tổng quát** như `H` cho mọi chương trình và mọi đầu vào.

Điều quan trọng của chứng minh là **tự tham chiếu thông qua mã chương trình** và mâu thuẫn với yêu cầu “luôn đúng, luôn dừng”. Nó không phụ thuộc vào CPU chậm hay tập dữ liệu quá lớn.

### 6.3. Các giới hạn của kết luận

Định lý **không** nói rằng:

- Không thể biết một chương trình cụ thể có dừng.
- Không thể chứng minh mọi vòng lặp đều dừng trong bất kỳ ngôn ngữ nào.
- Không thể thiết kế công cụ phát hiện một số lỗi vòng lặp.
- Mọi bài toán phân tích mã đều không giải được.

Ví dụ, có thể xác định một vòng `for i in range(10)` thông thường kết thúc nếu thân vòng không có thao tác gây không kết thúc; hoặc chứng minh hàm đệ quy giảm trên một đại lượng không âm. Chỉ có yêu cầu **một bộ phân tích đúng và đầy đủ cho mọi chương trình tổng quát** mới bị định lý cấm.

## 7. Chạy trong giới hạn T bước là bài toán khác

Thay vì hỏi “chương trình **có bao giờ** dừng không?”, hãy hỏi:

> “Chương trình `P(x)` có dừng trong **không quá T bước mô phỏng** hay không?”

Gọi đây là bài toán `HALT_WITHIN(P,x,T)`. Khi `T` là số nguyên không âm hữu hạn và mô hình mô phỏng có thể thực hiện từng bước, ta có thuật toán:

~~~text
sim = trạng_thái_ban_đầu(P, x)
nếu sim đã ở trạng_thái_dừng:
    trả về Có

lặp T lần:
    sim = thực_hiện_một_bước(sim)
    nếu sim ở trạng_thái_dừng:
        trả về Có

trả về Không
~~~

Thuật toán này **luôn kết thúc**, nên bài toán có giới hạn bước **quyết định được**.

Điều gì thay đổi?

- Đầu ra Không chỉ có nghĩa **“chưa dừng trong T bước”**, không phải **“không bao giờ dừng”**.
- Nếu `T` rất lớn, việc mô phỏng `T` bước vẫn có thể cực kỳ tốn tài nguyên.
- Khi `T` được nhập bằng hệ nhị phân, giá trị `T` có thể lớn theo hàm mũ so với số bit dùng để viết nó.

Bài toán dừng bị cấm tổng quát **không có nghĩa** mọi biến thể hữu hạn có giới hạn thời gian đều không thể giải.

## 8. Quy giảm: chuyển một bài toán sang một bài toán khác

**Quy giảm (reduction)** là kỹ thuật biến đầu vào của bài toán `A` thành đầu vào của bài toán `B` sao cho giải được `B` sẽ giúp giải được `A`.

Hình dung:

~~~text
Đầu vào A
   |
   v
Biến đổi theo một quy tắc tính được f
   |
   v
Đầu vào B ----> Bộ giải B ----> Câu trả lời B
                                     |
                                     v
                           Suy ra câu trả lời A
~~~

### 8.1. Quy giảm dùng để chứng minh không quyết định được

Đối với bài toán quyết định, một **quy giảm many-one tính được** từ `A` sang `B` có dạng:

\[
x\in A \iff f(x)\in B,
\]

trong đó `f` có thể tính được và luôn kết thúc.

Viết `A \(\le_m\) B`. Nếu đã biết `A` **không quyết định được** mà `A≤ₘB`, thì `B` cũng **không quyết định được**: nếu có bộ quyết định cho `B`, ta tính `f(x)` rồi gọi bộ quyết định ấy để quyết định `A`, mâu thuẫn.

**Hướng suy luận rất quan trọng:** muốn chứng minh `B` không quyết định được, phải biến một bài toán **đã biết khó/không quyết định được** thành `B`, chứ không phải chỉ chứng minh `B` biến thành một bài toán không quyết định được khác.

### 8.2. Ví dụ quy giảm từ bài toán dừng

Xét bài toán:

> Cho chương trình `P` và đầu vào `x`, có phải chương trình cuối cùng **in ra chuỗi “OK”** hay không?

Gọi bài toán ấy là `PRINT_OK`. Giả sử có bộ quyết định tổng quát cho `PRINT_OK`. Với bất kỳ `P,x`, hãy tạo chương trình `Q`:

~~~text
Q():
    chạy mô phỏng P(x)
    nếu P(x) dừng:
        in "OK"
        dừng
~~~

Nếu `P(x)` dừng, `Q` in “OK”. Nếu `P(x)` không dừng, `Q` không bao giờ in “OK”. Do đó:

\[
\langle P,x\rangle\in HALT
\iff
Q\in PRINT\_OK.
\]

Có bộ quyết định cho `PRINT_OK` sẽ quyết định được `HALT`, điều bất khả. Vậy `PRINT_OK` cũng không quyết định được trong mô hình chương trình tổng quát ấy.

Phép biến đổi từ mô tả `P,x` sang mã `Q` là một bước xây dựng hữu hạn và có thể tính được. Chứng minh không cần thực thi `P(x)` để tạo `Q`.

### 8.3. Định lý Rice ở mức định hướng

Một kết quả sâu hơn, thường gọi là **định lý Rice**, nói rằng các **tính chất ngữ nghĩa không tầm thường** của hàm từng phần mà một chương trình tính được đều không quyết định được khi xét trên các mô tả chương trình tổng quát.

“Tính chất ngữ nghĩa” nói về **hành vi/hàm được tính**, thay vì chỉ hình thức cú pháp. “Không tầm thường” nghĩa là có ít nhất một chương trình thỏa và ít nhất một chương trình không thỏa. Chẳng hạn, các yêu cầu tổng quát về việc chương trình có tạo một đầu ra nào đó có thể thuộc dạng này; còn kiểm tra “mã nguồn có chứa ký tự `while` hay không” là câu hỏi **cú pháp**, có thể quyết định bằng quét văn bản hữu hạn.

Không nên dùng định lý Rice để khẳng định mọi câu hỏi về chương trình đều bất khả, hoặc áp dụng máy móc cho ngôn ngữ hạn chế không có cùng năng lực tính toán.

## 9. Bài toán quá tốn tài nguyên: vẫn có thuật toán dừng

Chuyển sang ví dụ **có thể giải tổng quát**, nhưng chi phí lớn.

Cho một dãy hữu hạn các số nguyên không âm và mục tiêu `T`, bài toán **Subset Sum** phiên bản quyết định hỏi:

> Có thể chọn một **tập con các vị trí** sao cho tổng những số được chọn đúng bằng `T` hay không?

Với `n` phần tử, mỗi phần tử có hai lựa chọn: chọn hoặc không. Có:

\[
2^n
\]

tập con theo **vị trí**.

Một thuật toán vét cạn có thể duyệt mọi tập con, tính tổng và so với `T`. Bởi số tập con hữu hạn, thuật toán **luôn kết thúc** và quyết định đúng, dù `2^n` tăng rất nhanh.

### 9.1. Mã Python minh họa vét cạn

~~~python
from itertools import combinations

def subset_sum_bruteforce(nums: list[int], target: int) -> bool:
    n = len(nums)
    for k in range(n + 1):
        for idxs in combinations(range(n), k):
            if sum(nums[i] for i in idxs) == target:
                return True
    return False

print(subset_sum_bruteforce([3, 7, 11], 10))  # True
print(subset_sum_bruteforce([3, 7, 11], 12))  # False
~~~

Chương trình xét mọi kích thước tập con, và mỗi tập con được biểu diễn bằng tập chỉ số duy nhất. Đúng đắn vì nếu có một tập con có tổng bằng mục tiêu, nó nằm trong quá trình duyệt; nếu đã duyệt hết mà không gặp, không có tập con nào.

Trong trường hợp xấu nhất, phép tính tổng từ đầu trên mỗi tập con cần tới `O(n2^n)` phép toán số học cơ bản. Có thể dùng cập nhật tổng tăng dần hoặc kỹ thuật khác để giảm chi phí trên từng tập con, nhưng số lượng tập con vẫn là `2^n`.

### 9.2. Sự bùng nổ khi tăng n

| n | Số tập con `2^n` |
| ---: | ---: |
| 10 | 1.024 |
| 20 | 1.048.576 |
| 30 | 1.073.741.824 |
| 40 | 1.099.511.627.776 |
| 50 | 1.125.899.906.842.624 |
| 60 | 1.152.921.504.606.846.976 |

Ngay cả nếu một hệ thống lý tưởng kiểm tra được `10^8` trường hợp mỗi giây, riêng việc duyệt `2^{60}` trường hợp cũng cần khoảng **365 năm**. Đây chỉ là minh họa lấy số phép kiểm tra chia tốc độ cố định, chưa tính chi phí thực tế mỗi phép kiểm tra, truyền dữ liệu hoặc lưu trữ.

**Ý nghĩa:** một thuật toán quyết định được vẫn có thể **không khả thi trong thời gian và tài nguyên hiện có**.

## 10. Độ phức tạp: thời gian, bộ nhớ và kích thước đầu vào

**Độ phức tạp thời gian** mô tả lượng bước tính toán cần thiết khi kích thước đầu vào tăng; **độ phức tạp không gian** mô tả lượng bộ nhớ bổ sung cần thiết.

Ký hiệu Big-O cung cấp **cận trên tiệm cận**:

\[
T(n)=O(f(n))
\]

nghĩa là tồn tại các hằng số dương `c` và `n₀` sao cho `T(n) ≤ c f(n)` với mọi `n≥n₀` trong mô hình đã chọn.

Big-O **không đo trực tiếp số giây**, và không cho biết hằng số cụ thể, cấu trúc dữ liệu, độ trễ I/O, khả năng song song hay đặc tính đầu vào. Một thuật toán `O(n\log n)` có thể chậm hơn thuật toán `O(n^2)` trên một dải `n` nhỏ nhất định do hằng số và môi trường chạy.

| Tăng trưởng | Ví dụ minh họa | Diễn giải sơ bộ |
| --- | --- | --- |
| `O(1)` | Truy cập một ô mảng theo chỉ số | Chi phí hằng số trong mô hình phù hợp |
| `O(\log n)` | Tìm kiếm nhị phân trên mảng đã sắp xếp | Số bước tăng chậm |
| `O(n)` | Duyệt mảng một lượt | Tăng tuyến tính |
| `O(n\log n)` | Sắp xếp bằng mergesort | Thường khả thi trên dữ liệu lớn |
| `O(n^2)` | So sánh từng cặp phần tử | Tăng nhanh hơn tuyến tính |
| `O(2^n)` | Duyệt mọi tập con | Bùng nổ theo n |
| `O(n!)` | Liệt kê mọi hoán vị | Bùng nổ mạnh hơn hàm mũ với n lớn |

Một số điểm cần phân biệt:

- **Quyết định được** là chuyện có thuật toán dừng cho mọi đầu vào; không đòi thuật toán có Big-O nhỏ.
- **Có thuật toán hàm mũ** không chứng minh bài toán **không thể** có thuật toán đa thức tốt hơn.
- **Độ phức tạp trường hợp xấu nhất** có thể khác trung bình hoặc thực nghiệm trên một kiểu dữ liệu.
- **Cận trên `O(f(n))`** cho một thuật toán không phải bằng chứng rằng mọi thuật toán đều cần ít nhất `f(n)` bước.

### 10.1. Kích thước đầu vào phải tính theo cách mã hóa

Xét thuật toán dùng `O(T)` bước với `T` là một số nguyên nhập bằng hệ nhị phân. Nếu `T=2^{100}` thì độ dài biểu diễn của `T` chỉ khoảng 101 bit, nhưng thực hiện `T` bước là cực kỳ lớn.

Vì vậy các thuật toán có thời gian đa thức theo **giá trị số học** của một tham số chưa chắc đa thức theo **độ dài bit của dữ liệu đầu vào**. Đây là nguồn gốc của thuật ngữ **giả đa thức (pseudo-polynomial)**.

### 10.2. Tính được và tính khả thi có liên hệ nhưng không đồng nhất

Đối với bài toán quyết định được nhưng có thuật toán rất chậm, ta có thể tìm:

- Thuật toán tốt hơn cho **mọi đầu vào**.
- Thuật toán hiệu quả cho **trường hợp đặc biệt**.
- Kết quả **xấp xỉ** hoặc **heuristic** nếu bài toán cho phép.
- Cách xử lý song song và phân bổ tài nguyên.
- Cách thay đổi mô hình dữ liệu, ràng buộc hoặc yêu cầu đầu ra.

Nhưng không cách nào trong số đó biến một bài toán **đã chứng minh không quyết định được** thành bài toán quyết định được **cho mọi đầu vào trong cùng mô hình**, nếu vẫn giữ nguyên đặc tả.

## 11. Lớp P: bài toán quyết định có thuật toán đa thức

**P** là lớp các bài toán quyết định có thể giải bằng máy Turing xác định trong **thời gian đa thức** theo độ dài đầu vào.

Một bài toán thuộc P nếu tồn tại thuật toán với thời gian bị chặn bởi một đa thức như `O(n)`, `O(n^2)` hoặc `O(n^5)` trong mô hình chuẩn. “Đa thức” là phân loại **tiệm cận**: thuật toán `O(n^{100})` vẫn thuộc loại đa thức nhưng rất có thể không dùng được trên dữ liệu thực.

Ví dụ các bài toán quyết định thuộc P:

- **Kiểm tra tính liên thông/khả đạt** giữa hai đỉnh trong đồ thị hữu hạn.
- **Kiểm tra có chu trình** trong đồ thị hữu hạn bằng những thuật toán phù hợp.
- **Có đường từ s đến t với tổng trọng số không quá B?** Khi trọng số phù hợp với một bài toán đường đi ngắn nhất có thuật toán đa thức và không gặp vấn đề như chu trình âm gây vô hạn hóa chi phí, có thể dùng các thuật toán đường đi ngắn nhất thích hợp.
- **Kiểm tra một chuỗi có khớp một biểu thức chính quy theo ngữ nghĩa automaton hữu hạn** bằng phương pháp mô phỏng automaton; điều này không đồng nhất với mọi tính năng mở rộng của mọi bộ máy regex trong thực tế.

Với các bài toán này, thuật toán có thể đi qua số lượng lớn trạng thái nhưng có thể khai thác cấu trúc để **không phải liệt kê tất cả đáp án ứng viên**.

### 11.1. Tính P không có nghĩa rẻ trong mọi tình huống

Một bài toán thuộc P vẫn có thể gặp giới hạn thực tế:

- Dữ liệu lớn đến mức không nằm vừa RAM.
- Dữ liệu nằm trên đĩa hoặc máy chủ khác, chậm vì I/O hay mạng.
- Hằng số ẩn sau thuật toán lớn.
- Triển khai dùng kiểu số nguyên tùy ý hoặc xử lý chuỗi dài.
- Thuật toán tuy đa thức nhưng bậc cao.

**P thường là chuẩn lý thuyết cho “khả thi”**, không phải lời hứa về hiệu năng của một chương trình cụ thể.

## 12. Lớp NP: nghiệm Có có thể kiểm tra nhanh

**NP** là lớp các bài toán quyết định mà với mỗi đầu vào có đáp án **Có**, tồn tại một **chứng nhận/nhân chứng (certificate/witness)** có độ dài đa thức và có thể **kiểm tra tính hợp lệ trong thời gian đa thức**.

Cách định nghĩa tương đương chuẩn là có máy Turing **không xác định** giải bài toán trong thời gian đa thức. Với người mới học, cách nhìn qua **kiểm tra chứng nhận** thường dễ hiểu hơn.

Ví dụ:

> Cho một đồ thị và số `B`, có tồn tại chu trình đi qua mỗi đỉnh đúng một lần, quay về đỉnh đầu và có tổng chi phí không vượt `B`?

Một **chứng nhận** là danh sách các đỉnh theo thứ tự của một chu trình. Ta kiểm tra:

1. Mỗi đỉnh xuất hiện đúng số lần yêu cầu.
2. Các cạnh liên tiếp và cạnh quay về tồn tại.
3. Tổng chi phí không vượt `B`.

Các bước kiểm tra có thể thực hiện trong thời gian đa thức theo kích thước đầu vào trong mô hình mã hóa trọng số hữu hạn phù hợp. Vì vậy bài toán quyết định này thuộc NP.

Nhưng có thể vẫn rất khó để **tìm** ra một chứng nhận hợp lệ cho những đầu vào lớn.

### 12.1. NP không có nghĩa “không đa thức”

Tên **NP** là viết tắt của **Nondeterministic Polynomial time**, không phải “Non-Polynomial”.

Mọi bài toán trong P cũng thuộc NP:

\[
P\subseteq NP.
\]

Câu hỏi **P có bằng NP không?** vẫn là bài toán mở nổi tiếng. Ta **chưa có chứng minh** rằng tất cả bài toán NP đều có thuật toán đa thức, và cũng **chưa có chứng minh** rằng có ít nhất một bài toán thuộc NP nằm ngoài P.

### 12.2. Vì sao phân loại NP không đồng nghĩa đã giải nhanh?

Kiểm tra một phương án đã được đưa ra có thể nhanh, trong khi không biết cách **tìm** phương án đó nhanh trong trường hợp tổng quát.

Ví dụ, với bài toán xếp lịch có nhiều điều kiện, một lịch cụ thể có thể được kiểm tra nhanh: mỗi ca có đủ người, không trùng thời gian, đáp ứng giới hạn giờ làm. Nhưng việc **tìm một lịch hợp lệ** có thể đòi thử nhiều cấu hình và có cấu trúc phức tạp.

Cần tránh suy diễn rằng bất kỳ vấn đề “có thể kiểm tra nhanh” theo nghĩa đời thường đều thuộc NP. Điều kiện chính xác bao gồm **chứng nhận có độ dài đa thức**, **thuật toán xác minh đa thức** và **đặc tả bài toán quyết định**.

## 13. SAT: quyết định được nhưng khó trong trường hợp tổng quát

**SAT (Boolean Satisfiability Problem)** hỏi:

> Cho một công thức logic mệnh đề hữu hạn, liệu có cách gán các biến giá trị Đúng/Sai để toàn bộ công thức đúng không?

Ví dụ:

\[
F=(a\lor b)\land(\neg a\lor c)\land(\neg b\lor\neg c).
\]

Với ba biến Boolean `a,b,c`, có `2^3=8` phép gán. Ta có thể thử cả 8 trường hợp, tính giá trị của `F`, vì thế SAT **quyết định được**. Cụ thể, `a=True`, `b=False`, `c=True` làm cả ba mệnh đề thành phần đúng; `F` thỏa được. Trong khi đó `a∧¬a` không thể đúng với bất kỳ phép gán nào.

### 13.1. Vét cạn là một bộ quyết định đúng

~~~python
from itertools import product

def sat_bruteforce(variable_count: int, evaluate_formula) -> bool:
    """evaluate_formula nhận tuple Boolean và trả True/False."""
    for bits in product([False, True], repeat=variable_count):
        if evaluate_formula(bits):
            return True
    return False

def example(bits):
    a, b, c = bits
    return (a or b) and ((not a) or c) and ((not b) or (not c))

print(sat_bruteforce(3, example))  # True
~~~

Với `n` biến, có `2^n` phép gán. Thuật toán luôn trả lời chính xác sau hữu hạn bước nếu công thức là hữu hạn và hàm đánh giá hoàn tất với mỗi phép gán. Do đó không thể gọi SAT là bài toán **không quyết định được**.

SAT là bài toán **NP-complete**: vừa thuộc NP, vừa khó ít nhất như mọi bài toán trong NP theo quy giảm đa thức. Nếu SAT có thuật toán đa thức cho tất cả đầu vào thì `P=NP`. Hiện chưa biết điều đó có đúng hay không.

**Không nên suy ra “SAT chắc chắn cần thời gian hàm mũ” chỉ từ sự tồn tại của thuật toán vét cạn hàm mũ.** Để khẳng định không có thuật toán đa thức cần một kết quả sâu hơn, hiện chưa được chứng minh.

### 13.2. Trường hợp đặc biệt: 2-SAT và 3-SAT

Nếu công thức ở dạng chuẩn hội (CNF) và mỗi mệnh đề có **nhiều nhất hai literal**, ta được **2-SAT**, có thuật toán thời gian đa thức, chẳng hạn dùng đồ thị kéo theo và thành phần liên thông mạnh.

Bài toán **3-SAT** với tối đa ba literal mỗi mệnh đề là **NP-complete**. Khác biệt chỉ nằm ở ràng buộc cấu trúc nhưng có thể thay đổi đáng kể độ khó lý thuyết.

Đây là nguyên tắc quan trọng: **thay đổi miền đầu vào được phép** có thể tạo ra một bài toán mới dễ hơn, ngay cả khi câu hỏi đầu ra vẫn là Có/Không.

## 14. NP-hard và NP-complete: hai khái niệm không đồng nghĩa bất khả

### 14.1. NP-hard

Một bài toán `B` là **NP-hard** khi mọi bài toán trong NP có thể quy giảm về `B` bằng quy giảm đa thức phù hợp. Nói cách khác, nếu giải `B` trong thời gian đa thức thì có thể giải đa thức mọi bài toán trong NP.

**NP-hard không đòi `B` thuộc NP**. Các bài toán tối ưu, các nhiệm vụ tìm kiếm không có dạng quyết định, hay bài toán nằm ngoài NP có thể được phân tích theo ý niệm độ khó này với cách quy giảm được xác định rõ.

### 14.2. NP-complete

Một bài toán quyết định `B` là **NP-complete** khi:

1. `B∈NP`: một chứng nhận cho câu trả lời Có có thể kiểm tra trong thời gian đa thức.
2. `B` là NP-hard.

Ví dụ kinh điển: SAT, 3-SAT, CLIQUE (có tập `k` đỉnh mà mọi cặp đều nối nhau?), VERTEX COVER (có tập không quá `k` đỉnh phủ mọi cạnh?) và những phiên bản quyết định của nhiều bài toán tổ hợp.

**Mỗi bài toán NP-complete đều quyết định được:** có thể duyệt hết các chứng nhận có kích thước giới hạn bởi một đa thức và kiểm tra từng chứng nhận. Cách giải có thể chậm nhưng luôn kết thúc.

### 14.3. Hướng quy giảm khi chứng minh độ khó

Để chứng minh một bài toán mới `B` NP-hard, ta thường chọn bài toán `A` đã biết NP-hard và xây:

\[
A\le_p B,
\]

nghĩa là chuyển **đầu vào A thành đầu vào B** trong thời gian đa thức, đồng thời bảo toàn câu trả lời Có/Không.

**Ví dụ:** `CLIQUE(G,k)` hỏi có `k` đỉnh tạo thành clique trong đồ thị đơn vô hướng `G` không. `INDEPENDENT\_SET(G,k)` hỏi có `k` đỉnh mà không cặp nào nối nhau không.

Lấy đồ thị bù \(\overline G\): các cặp đỉnh phân biệt có cạnh trong \(\overline G\) khi và chỉ khi chúng không có cạnh trong `G`. Khi đó:

\[
CLIQUE(G,k)\iff INDEPENDENT\_SET(\overline G,k).
\]

Dựng đồ thị bù thực hiện trong thời gian đa thức. Vì vậy có thể dùng bộ giải Independent Set để giải Clique sau một phép chuyển đổi.

**Hướng suy luận:** muốn chứng minh `B` ít nhất khó bằng `A`, phải đưa `A` **về `B`**, không phải chỉ chứng minh có thể đưa `B` về `A`.

### 14.4. P và NP-complete có tách nhau không?

Ta biết chắc:

\[
P\subseteq NP.
\]

Câu hỏi `P=NP` hay `P≠NP` vẫn chưa được giải. Nếu `P=NP`, mọi bài toán NP-complete cũng thuộc P; nếu `P≠NP`, không bài toán NP-complete nào thuộc P.

“NP-complete” không có nghĩa đã **chứng minh** bài toán nằm ngoài P. Tên gọi thể hiện vị trí **khó nhất trong NP dưới quy giảm đa thức**, cùng sự phụ thuộc vào câu hỏi mở `P\stackrel{?}{=}NP`.

## 15. Các lớp phức tạp lớn hơn và kết quả đã được chứng minh

Ngoài P và NP, còn có:

- **PSPACE:** lớp bài toán quyết định được giải bằng máy Turing xác định với **không gian đa thức** theo độ dài đầu vào.
- **EXPTIME:** lớp bài toán quyết định được giải bằng máy Turing xác định trong **thời gian `2^{p(n)}`** với một đa thức `p`.

Quan hệ chuẩn:

\[
P\subseteq NP\subseteq PSPACE\subseteq EXPTIME.
\]

Không phải mọi bao hàm trên đều đã được chứng minh là chặt. Tuy nhiên, **định lý phân cấp thời gian** cho biết:

\[
P\subsetneq EXPTIME.
\]

Do đó, khác với câu hỏi P so với NP, ta **đã biết tồn tại** bài toán quyết định được nhưng **không nằm trong P**. Đây là một ví dụ chắc chắn của giới hạn hiệu năng trong mô hình lý thuyết, trong khi bản thân bài toán vẫn **có thuật toán kết thúc**.

### 15.1. TQBF: công thức Boolean có lượng từ

Bài toán **TQBF** hỏi một công thức Boolean có lượng từ kiểu “với mọi” và “tồn tại” có đúng hay không.

Ví dụ:

\[
\forall x\ \exists y:\ (x\lor y)\land(\neg x\lor\neg y).
\]

Với mỗi `x`, chọn `y=¬x` thì công thức đúng.

Một công thức hữu hạn có hữu hạn biến Boolean, nên về nguyên tắc có thể thử các giá trị theo thứ tự lượng từ và quyết định câu trả lời. TQBF tổng quát là **PSPACE-complete**, tức một ví dụ quyết định được nhưng có cấu trúc phức tạp hơn SAT.

### 15.2. Phân biệt điều đã chứng minh và điều còn mở

| Phát biểu | Trạng thái tri thức |
| --- | --- |
| Bài toán dừng tổng quát không quyết định được | Đã chứng minh |
| SAT quyết định được | Đã chứng minh |
| SAT là NP-complete | Đã chứng minh |
| P nằm trong NP | Đã chứng minh |
| P khác NP | Chưa được chứng minh |
| P khác EXPTIME | Đã chứng minh |
| Tất cả bài toán NP-complete đều không có thuật toán đa thức | Chưa được chứng minh, tương đương giả thuyết `P≠NP` |

Câu “không biết thuật toán nhanh” và câu “đã chứng minh không có thuật toán nhanh” không thể dùng thay thế nhau.

## 16. Quy hoạch động: một ví dụ về thuật toán giả đa thức

Xét **Subset Sum** với dãy số nguyên **không âm** và mục tiêu `T≥0`. Thay vì thử `2^n` tập con, có thể dùng **quy hoạch động** theo giá trị tổng.

Đặt `dp[s]` là “có tập con trong các phần tử đã xử lý có tổng bằng `s` hay không?”, với `0≤s≤T`. Ban đầu `dp[0]=True` vì tập rỗng có tổng 0. Với mỗi phần tử `x`, cập nhật chỉ số từ cao về thấp để không dùng lại chính phần tử đó:

~~~python
def subset_sum_nonnegative(nums: list[int], target: int) -> bool:
    if target < 0 or any(x < 0 for x in nums):
        raise ValueError("Can nums khong am va target khong am")

    dp = [False] * (target + 1)
    dp[0] = True

    for x in nums:
        for s in range(target, x - 1, -1):
            dp[s] = dp[s] or dp[s - x]

    return dp[target]

print(subset_sum_nonnegative([3, 7, 11], 10))  # True
print(subset_sum_nonnegative([3, 7, 11], 12))  # False
~~~

Độ phức tạp về số thao tác Boolean gần `O(nT)` và không gian `O(T)`. Nếu `T` nhỏ, thuật toán rất hữu ích. Nhưng khi `T` được ghi bằng hệ nhị phân, độ dài biểu diễn chỉ xấp xỉ `log₂T` bit: `O(nT)` **không phải đa thức theo kích thước bit của đầu vào**.

Thuật toán này gọi là **giả đa thức (pseudo-polynomial)**. Nó cho thấy một bài toán NP-complete vẫn có thể có thuật toán hiệu quả trên những miền dữ liệu có ràng buộc số học cụ thể.

Nếu `T=0`, hàm trên trả `True` nhờ tập con rỗng. Nếu yêu cầu chọn **ít nhất một phần tử**, phải thay đổi đặc tả hoặc bổ sung trạng thái.

## 17. Tối ưu trong thực tế: chính xác, xấp xỉ, heuristic

Nếu mục tiêu là tìm hành trình ngắn nhất qua 100 điểm, việc yêu cầu **tối ưu tuyệt đối** có thể rất tốn tài nguyên. Đổi yêu cầu sang “tìm hành trình đủ tốt trong thời hạn” tạo ra một vấn đề thực tiễn khác.

| Hướng giải | Bảo đảm cần hiểu |
| --- | --- |
| Thuật toán chính xác | Trả đáp án tối ưu nếu hoàn tất; có thể đòi nhiều thời gian |
| Thuật toán xấp xỉ | Có cận chất lượng trong những giả định bài toán cụ thể |
| Heuristic | Tìm lời giải có vẻ tốt nhưng thường không có bảo đảm tối ưu tổng quát |
| Tìm kiếm có cắt nhánh | Loại vùng không thể cải thiện kết quả dựa trên cận |
| Quy hoạch động theo tham số | Hữu ích khi một tham số cấu trúc nhỏ |
| SAT/SMT/ILP solver | Biểu diễn ràng buộc và khai thác nhiều kỹ thuật giải |

Với **metric TSP**, trong đó khoảng cách thỏa bất đẳng thức tam giác, có thuật toán xấp xỉ với bảo đảm chất lượng nhất định. Không được gán bảo đảm đó cho **mọi phiên bản TSP** có trọng số tùy ý.

### 17.1. Thời hạn không quyết định được vô nghiệm

Cho bộ giải chạy trong 30 giây:

- **Tìm thấy một đáp án hợp lệ:** đã chứng minh **có nghiệm**.
- **Tìm thấy phương án tối ưu kèm chứng nhận thích hợp:** có thể kết luận **tối ưu**.
- **Chưa tìm thấy gì khi hết giờ:** thường chỉ được kết luận **chưa xác định**, trừ khi có chứng minh **vô nghiệm** độc lập.
- **Có nghiệm tốt nhưng chưa chứng minh tối ưu:** nên báo **nghiệm hiện tại** và khoảng cách tối ưu nếu có cận đáng tin cậy.

Cùng một giới hạn thời gian, việc **không tìm thấy phương án** khác hoàn toàn với **chứng minh không tồn tại phương án**.

## 18. Công cụ phân tích mã: vì sao vẫn hữu ích dù có định lý bất khả

Những công cụ như trình kiểm tra kiểu, static analyzer, model checker, công cụ kiểm thử, trình chứng minh và bộ dò lỗi có thể đưa ra nhiều kết luận chính xác. Giới hạn của bài toán dừng không phủ nhận lợi ích này.

Công cụ có thể:

1. **Giới hạn lớp chương trình** đang kiểm tra, ví dụ hệ thống trạng thái hữu hạn.
2. **Giới hạn số bước** hoặc số trạng thái được duyệt.
3. **Dùng một trừu tượng an toàn** để phân tích tập hành vi lớn bằng mô hình đơn giản.
4. **Đòi hỏi bất biến, điều kiện trước/sau và chứng minh phụ trợ** do người lập trình cung cấp.
5. **Chấp nhận báo không chắc chắn** khi chưa đủ bằng chứng.
6. **Dùng kiểm thử động** trên những dữ liệu có thể chạy thực tế.

### 18.1. Bộ phân tích sound nhưng có cảnh báo nhầm

Nếu một bộ phân tích đặt mục tiêu “chỉ báo an toàn khi đã bảo đảm không xảy ra lỗi X trong mô hình”, nó có thể phải trả về “có thể có lỗi” với cả những chương trình thực tế an toàn, vì không đủ thông tin để chứng minh.

Đó là đánh đổi giữa **tính đúng của kết luận được bảo đảm**, **khả năng kết luận đầy đủ** và **khả năng luôn hoàn thành phân tích**. Với tính chất tổng quát không quyết định được, không thể đòi một bộ quyết định vừa đúng, vừa luôn dừng và vừa cho câu trả lời Có/Không trọn vẹn trên tất cả chương trình.

### 18.2. Hệ trạng thái hữu hạn

Trong một hệ thống chuyển trạng thái **hữu hạn**, có thể duyệt các trạng thái có thể đạt để kiểm tra nhiều thuộc tính. Nếu chương trình hoàn toàn **xác định**, không có đầu vào ngoài tiếp tục thay đổi và số trạng thái hữu hạn, việc lặp lại đúng một trạng thái nội bộ có thể cho biết hệ thống sẽ lặp chu kỳ dưới cùng quy tắc chuyển.

Đây là miền **đã giới hạn**, không mâu thuẫn với định lý về bài toán dừng của chương trình tổng quát.

## 19. Hiệu năng ứng dụng: CPU, I/O và mạng là vấn đề khác

Một chương trình có thể không trả kết quả vì nhiều nguyên nhân. Phân tích mô hình tính toán giúp không gắn nhãn “bất khả” khi thật ra chỉ có lỗi triển khai hoặc thiếu tài nguyên.

### 19.1. Truy vấn cơ sở dữ liệu chậm

Một API quét hàng triệu bản ghi có thể chậm do thiết kế chỉ mục, kế hoạch truy vấn, số lần đọc đĩa hoặc tranh chấp khóa. Đây là vấn đề **thuật toán, cấu trúc dữ liệu và hệ thống**, có thể được cải thiện bằng phân tích thực nghiệm.

### 19.2. Bùng nổ cấu hình

Một hệ thống có 30 cờ bật/tắt độc lập có:

\[
2^{30}=1\,073\,741\,824
\]

cấu hình. Có thể kiểm thử hết về mặt lý thuyết, nhưng ngân sách chạy có thể không đủ. Các phương pháp SAT/SMT, kiểm thử theo cặp, khai thác ràng buộc và chọn mẫu có thể hữu ích tùy yêu cầu; chúng không làm biến mất số lượng cấu hình đầy đủ.

### 19.3. Timeout không chứng minh chương trình chạy mãi

Một HTTP request không hoàn thành trong 5 giây có thể do mạng, ổ đĩa, khóa, quá tải CPU, thuật toán chậm hoặc vòng lặp sai. **Timeout chỉ chứng minh chưa kết thúc trong thời hạn**, không trả lời câu hỏi liệu có cuối cùng dừng hay không.

Một công cụ có thể chuyển việc “chương trình có bao giờ dừng?” thành việc “chạy trong 10.000 bước có dừng không?” và luôn trả lời đúng câu hỏi mới. Nhưng đó là **thay đổi đặc tả**, giống bài toán `HALT_WITHIN`, chứ không phải giải được bài toán dừng tổng quát.

## 20. Bảng phân loại nhanh các tình huống

| Tình huống | Có bộ quyết định tổng quát? | Lưu ý |
| --- | --- | --- |
| Đường đi giữa hai đỉnh trong đồ thị hữu hạn | Có | BFS/DFS hiệu quả |
| SAT trên công thức Boolean hữu hạn | Có | NP-complete; không biết có thuật toán đa thức tổng quát hay không |
| TSP trên tập điểm hữu hạn, trọng số xác định | Có | Tối ưu chính xác có thể quá tốn tài nguyên |
| Subset Sum trên các số nguyên hữu hạn | Có | Có vét cạn, các thuật toán đặc biệt và giả đa thức |
| Mô phỏng chương trình tối đa T bước | Có | T có thể rất lớn; Không chỉ nghĩa là chưa dừng trong T bước |
| Bài toán dừng cho mọi chương trình tổng quát | **Không** | Không quyết định được |
| Chương trình bất kỳ có cuối cùng in “OK”? | **Không** | Có thể quy giảm từ bài toán dừng |
| Kiểm tra tính chất an toàn trên một máy trạng thái hữu hạn | Có, với mô hình và tính chất xác định | Có thể bị bùng nổ không gian trạng thái |
| Dịch vụ API bị timeout | Chưa phải bài toán được đặc tả đủ rõ | Cần log, trace, metrics và giả thuyết nguyên nhân |

## 21. Những ngộ nhận thường gặp

**“Chưa có thuật toán nhanh nghĩa là không thể có.”** Sai. Đây là sự khác biệt giữa **chưa biết** và **đã chứng minh không tồn tại**. Với SAT/NP-complete, `P≠NP` vẫn chưa được chứng minh.

**“Chạy quá lâu nghĩa là bài toán không quyết định được.”** Sai. Thuật toán quyết định được vẫn có thể chạy rất lâu; còn timeout chỉ là giới hạn quan sát.

**“Một nghiệm kiểm tra nhanh nên chắc chắn tìm nhanh.”** Không suy ra. Đây là ranh giới trung tâm của NP.

**“NP viết tắt của Non-Polynomial.”** Sai. NP là *Nondeterministic Polynomial time* và bao gồm P.

**“NP-hard nghĩa là không quyết định được.”** Sai. Có nhiều bài toán NP-hard vẫn quyết định được nhờ thuật toán vét cạn hữu hạn.

**“Vét cạn là hàm mũ nên không thuật toán nào đa thức.”** Không có căn cứ: một thuật toán chậm không là cận dưới cho mọi thuật toán.

**“Đã chạy thử hàng nghìn đầu vào là chứng minh tính đúng tổng quát.”** Không đúng. Kiểm thử hữu hạn chỉ kiểm tra những trường hợp đã thử.

**“Không quyết định được nghĩa là không giải được trường hợp riêng nào.”** Sai. Có thể chứng minh dừng cho một chương trình cụ thể hoặc một lớp chương trình hạn chế.

**“Tăng tài nguyên thật nhiều sẽ giải được bài toán dừng.”** Sai đối với yêu cầu bộ quyết định tổng quát luôn đúng và luôn dừng trong mô hình thông thường.

**“Hết thời hạn có thể trả False như kết quả của bộ quyết định.”** Chỉ nếu câu hỏi thực sự là “đã dừng trong T bước chưa?”. Nếu câu hỏi là “có bao giờ dừng không?”, cần trả về trạng thái chưa biết thay vì một kết luận Không thiếu căn cứ.

## 22. Bài tập tình huống: tự phân loại trước khi chọn thuật toán

### Bài 1. Tìm kiếm trong danh sách hữu hạn

**Đề:** Có một danh sách gồm một triệu số nguyên đã sắp xếp tăng dần. Cần trả lời có chứa số `x` hay không. Bài toán thuộc loại nào?

**Phân tích:** Danh sách hữu hạn, đáp án là Có/Không. Có thể duyệt lần lượt hoặc dùng **tìm kiếm nhị phân**. Trong mô hình truy cập phần tử mảng theo chỉ số có chi phí hằng số, tìm kiếm nhị phân có thời gian `O(log n)`, nên bài toán quyết định được và có thuật toán hiệu quả.

**Bài học:** Dữ liệu lớn không đồng nghĩa bất khả; cấu trúc dữ liệu và tính chất sắp xếp quyết định thuật toán.

### Bài 2. 50 công tắc bật/tắt

**Đề:** Một hệ thống có 50 công tắc Boolean, mọi cấu hình đều có thể kiểm tra hợp lệ trong thời gian tuyến tính theo số công tắc. Nếu thử hết các cấu hình, có bao nhiêu trường hợp? Hệ thống có “không quyết định được” không?

**Lời giải:** Có:

\[
2^{50}=1\,125\,899\,906\,842\,624
\]

cấu hình. Vì số cấu hình hữu hạn và phép kiểm tra mỗi cấu hình kết thúc, bài toán quyết định **có tồn tại cấu hình hợp lệ** vẫn quyết định được. Nhưng vét cạn có thể quá tốn tài nguyên.

### Bài 3. Xác định chương trình không bao giờ dừng

**Đề:** Công cụ nhận chương trình tùy ý và phải trả lời “sẽ không bao giờ dừng” hay “cuối cùng dừng”, luôn đúng với mọi đầu vào. Có thể xây dựng không?

**Lời giải:** Không, nếu ngôn ngữ/chương trình tổng quát đủ sức mô phỏng máy Turing. Đây là một cách phát biểu của **bài toán dừng không quyết định được**. Dùng công cụ thử chạy và timeout không đáp ứng yêu cầu “luôn đúng, luôn kết thúc”.

### Bài 4. Kiểm tra trong tối đa một triệu bước

**Đề:** Yêu cầu thay thành “chương trình có dừng trong tối đa một triệu bước mô phỏng không?”. Có thể giải tổng quát không?

**Lời giải:** Có. Mô phỏng tối đa một triệu bước theo mô hình đã xác định rồi trả lời. Chữ “Không” chỉ có nghĩa không dừng **trong ngưỡng này**, không chứng minh chạy mãi.

### Bài 5. SAT có phải bất khả không?

**Đề:** Một công thức Boolean có 100 biến. Việc vét cạn `2^{100}` phép gán có thể không khả thi. Vậy SAT có không quyết định được không?

**Lời giải:** **Không.** SAT **quyết định được** vì mỗi đầu vào có số biến và số phép gán hữu hạn. SAT là **NP-complete**, không phải một bài toán đã chứng minh không quyết định được. Chưa biết có thuật toán đa thức cho SAT tổng quát hay không.

### Bài 6. Chứng nhận nghiệm và NP

**Đề:** Một nhóm lịch làm việc đã được tạo. Kiểm tra rằng nó có đủ người cho mỗi ca, không trùng giờ, không vượt giới hạn làm việc mất thời gian đa thức theo kích thước lịch. Điều đó chứng minh gì?

**Lời giải:** Nếu tất cả điều kiện và chứng nhận được mã hóa với kích thước đa thức theo đầu vào, và có thể kiểm tra trong thời gian đa thức, điều đó hỗ trợ kết luận **phiên bản quyết định có tồn tại lịch thỏa điều kiện** nằm trong NP. Nó **không chứng minh** có thể tìm lịch trong thời gian đa thức, cũng không đủ để kết luận bài toán là NP-complete. Muốn chứng minh NP-complete còn cần chứng minh **NP-hard**.

### Bài 7. Quy giảm theo chiều nào?

**Đề:** Biết bài toán `A` không quyết định được và có quy giảm tính được `A≤ₘB`. Ta kết luận gì về `B`?

**Lời giải:** `B` **không quyết định được**. Nếu `B` có bộ quyết định, tính phép quy giảm rồi gọi bộ đó sẽ quyết định được `A`, mâu thuẫn. Không thể suy ra điều tương tự chỉ từ `B≤ₘA`.

### Bài 8. Bài toán được giải nhanh khi số mục tiêu nhỏ

**Đề:** Một thuật toán giải Subset Sum trong `O(nT)`, với `T` là số mục tiêu. Có thể nói đây là thuật toán đa thức theo kích thước đầu vào không?

**Lời giải:** **Không nhất thiết**. Nếu `T` mã hóa bằng hệ nhị phân thì cần khoảng `log₂T` bit để biểu diễn. Thuật toán `O(nT)` là **giả đa thức**, có thể rất tốt khi `T` nhỏ nhưng không đa thức theo số bit trong trường hợp tổng quát.

### Bài 9. Chứng minh một bài toán không nằm trong P

**Đề:** Một người nói “Tôi chỉ tìm được thuật toán `O(2^n)` cho bài toán X, nên X không thuộc P”. Lập luận hợp lệ không?

**Lời giải:** **Không.** Việc đã biết một thuật toán hàm mũ chỉ chứng minh bài toán có **một cách giải** với cận thời gian ấy. Có thể tồn tại một thuật toán đa thức chưa được tìm ra. Muốn chứng minh ngoài P cần một lập luận **cận dưới/độ phức tạp** phù hợp, không thể dựa vào sự thiếu vắng của giải pháp đã biết.

### Bài 10. Tính chất an toàn trên máy trạng thái hữu hạn

**Đề:** Một máy có đúng 50 trạng thái nội bộ, quy tắc chuyển xác định và không nhận thêm đầu vào sau khi khởi động. Có thể quyết định liệu máy có đến trạng thái lỗi không?

**Lời giải:** Có. Mô phỏng tối đa đến khi gặp trạng thái lỗi, trạng thái dừng hoặc lặp lại trạng thái đã gặp. Nếu lặp trạng thái trong hệ kín và xác định, tương lai sẽ lặp theo cùng chu kỳ. Vì chỉ có 50 trạng thái, quá trình xác định tình trạng đạt được trạng thái lỗi kết thúc sau hữu hạn bước. Với hệ **không xác định**, vẫn có thể duyệt đồ thị trạng thái hữu hạn để quyết định tính khả đạt.

**Bài học:** Giới hạn miền thành hệ thống hữu hạn có thể làm bài toán trở nên quyết định được, nhưng trạng thái có thể bùng nổ khi tăng số thành phần.

### Bài 11. Phát hiện lỗi bằng kiểm thử

**Đề:** Công cụ chạy một hàm trên 10.000 đầu vào, không thấy lỗi. Nó có thể khẳng định hàm đúng với mọi đầu vào không?

**Lời giải:** Không, trừ khi 10.000 đầu vào thật sự bao trùm **toàn bộ miền đầu vào** trong một mô hình hữu hạn và mọi đường chạy liên quan đều được đánh giá đúng. Nếu miền vô hạn hoặc có thể có hành vi chưa thử, kết quả chỉ cho biết các ca đã chạy không phát hiện lỗi.

### Bài 12. Có nghiệm tốt khác với nghiệm tối ưu

**Đề:** Một solver tối ưu tuyến đường tìm được hành trình dài 135 km trong 5 giây rồi hết hạn. Nó có thể tuyên bố đây là hành trình ngắn nhất không?

**Lời giải:** Chưa thể, trừ khi có **chứng minh tối ưu** hoặc cận dưới chính xác trùng chi phí 135 km trong mô hình bài toán. Có phương án hợp lệ chỉ chứng minh tồn tại **ít nhất một** hành trình chi phí 135 km. Bộ giải nên báo trạng thái `FEASIBLE` hoặc tương đương nếu chưa hoàn tất chứng minh.

## 23. Quy trình ra quyết định khi gặp một bài toán mới

Trước khi chọn thuật toán hoặc đầu tư thêm máy chủ, hãy phân tích theo thứ tự:

1. **Đặc tả đầu vào và đầu ra.** Điều gì là kết quả đúng? Đó là bài toán quyết định, tìm kiếm, tối ưu hay mô phỏng?
2. **Xác định mô hình.** Dữ liệu là một chuỗi hữu hạn, đồ thị hữu hạn hay chương trình tùy ý? Ngôn ngữ có đủ năng lực tính toán tổng quát không? Những giá trị số được mã hóa thế nào?
3. **Tách “có tồn tại thuật toán?” khỏi “thuật toán mất bao lâu?”.** Đừng bắt đầu bằng Big-O khi chưa biết yêu cầu tổng quát có thể quyết định được hay không.
4. **Tìm thuật toán kết thúc hoặc lập luận về giới hạn.** Với miền hữu hạn, thử vét cạn có thể chứng minh tính quyết định được. Với yêu cầu về hành vi chương trình tổng quát, xem có liên quan bài toán dừng hay một quy giảm từ bài toán không quyết định được không.
5. **Nếu quyết định được, đánh giá độ phức tạp.** Kích thước `n` được đo bằng gì? Cận trên/cận dưới nào đã biết? Có cấu trúc đặc biệt giảm chi phí không?
6. **Chọn mục tiêu thực tế.** Cần lời giải tối ưu chính xác, nghiệm hợp lệ, cận xấp xỉ, hay câu trả lời trong thời hạn?
7. **Thiết kế kết quả có trạng thái rõ ràng.** Phân biệt `YES`, `NO`, `UNKNOWN`, `TIMEOUT`, `FEASIBLE` và `OPTIMAL` khi phù hợp. Đừng đánh đồng “chưa tìm ra” với “không tồn tại”.
8. **Đo chi phí theo lớp thực thi.** CPU, RAM, I/O, mạng, giao dịch cơ sở dữ liệu và chi phí của thuật toán có thể khác nhau.
9. **Kiểm tra lời giải và giới hạn.** Dùng chứng minh khi cần bảo đảm tổng quát; dùng kiểm thử và benchmark để xác nhận triển khai trên dữ liệu thực.
10. **Ghi lại giả định và phạm vi kết luận.** Công cụ đúng với mọi chương trình, với một ngôn ngữ hạn chế, hay chỉ với dữ liệu đã thử? Kết quả có phụ thuộc tài nguyên hoặc thời gian không?

### Sơ đồ nhận diện nhanh

~~~text
                  Bài toán được đặc tả rõ
                             |
                             v
              Có thuật toán luôn dừng và đúng?
                        /           \
                       /             \
          Đã chứng minh Có       Đã chứng minh Không
                    |                    |
                    v                    v
            Phân tích độ phức tạp     Không quyết định được
                    |                 trong mô hình đã nêu
             +------+------+
             |             |
        Có giải pháp     Giải pháp hiện có
        khả thi          quá tốn tài nguyên
             |             |
             v             v
        Triển khai      Tìm cấu trúc đặc biệt,
        và đo đạc      thuật toán tốt hơn,
                       xấp xỉ hoặc đổi yêu cầu

          Nếu chưa đủ chứng cứ ở một nhánh:
                   KẾT LUẬN CHƯA BIẾT
~~~

Đặc biệt, trường hợp **“chưa biết có thuật toán đa thức không”** không được tùy tiện đặt vào nhánh “đã chứng minh không có”. Sự trung thực về mức độ tri thức là một phần của tư duy khoa học máy tính.

## 24. Thuật ngữ cần ghi nhớ

| Thuật ngữ | Ý nghĩa ngắn gọn |
| --- | --- |
| **Computability** | Nghiên cứu những gì có thể tính được bằng mô hình thuật toán |
| **Decidable** | Có bộ quyết định luôn dừng và trả lời đúng Có/Không trên mọi đầu vào |
| **Undecidable** | Không tồn tại bộ quyết định tổng quát như vậy trong mô hình đã chỉ rõ |
| **Turing-recognizable** | Có thuật toán chấp nhận mọi trường hợp Có; trường hợp Không có thể chạy mãi |
| **Halting Problem** | Hỏi chương trình bất kỳ có dừng trên đầu vào bất kỳ không; tổng quát không quyết định được |
| **Reduction** | Phép biến đổi bài toán để chuyển khả năng giải hoặc độ khó từ bài này sang bài khác |
| **Big-O** | Cận trên tiệm cận của lượng tài nguyên theo kích thước đầu vào |
| **P** | Bài toán quyết định có thuật toán xác định thời gian đa thức |
| **NP** | Bài toán quyết định mà chứng nhận Có có thể kiểm tra trong thời gian đa thức |
| **NP-hard** | Khó ít nhất như mọi bài toán trong NP theo quy giảm đa thức phù hợp |
| **NP-complete** | Vừa thuộc NP vừa NP-hard |
| **PSPACE** | Giải được bằng không gian đa thức |
| **EXPTIME** | Giải được trong thời gian hàm mũ `2^{poly(n)}` |
| **Pseudo-polynomial** | Đa thức theo giá trị số của dữ liệu nhưng có thể không đa thức theo độ dài bit |
| **Exact algorithm** | Thuật toán tìm nghiệm chính xác/tối ưu theo đặc tả khi hoàn tất |
| **Approximation algorithm** | Thuật toán cho nghiệm có bảo đảm chất lượng trong giả định được nêu |
| **Heuristic** | Cách tìm lời giải thực dụng, không mặc nhiên có bảo đảm tối ưu tổng quát |

## 25. Ba kết luận cần nhớ khi học mô hình tính toán

**Thứ nhất, “không thể giải tổng quát” là một mệnh đề toán học mạnh.** Nó cần đặc tả rõ và chứng minh, điển hình là chứng minh đường chéo cho bài toán dừng hoặc quy giảm từ một bài toán đã biết không quyết định được. Thiếu tài nguyên, timeout và chưa tìm ra thuật toán không phải những chứng minh như vậy.

**Thứ hai, “quá tốn tài nguyên” vẫn có thể thuộc miền quyết định được.** SAT, TSP hữu hạn và duyệt mọi tập con có thuật toán chính xác kết thúc; điều khó là tốc độ tăng của số bước, bộ nhớ và số trường hợp phải xét. Các lớp P, NP, NP-complete, PSPACE và EXPTIME giúp đánh giá giới hạn này trong mô hình lý thuyết.

**Thứ ba, giải pháp phần mềm phải gắn với hợp đồng kết quả.** Khi có lời giải chính xác, ta có thể chứng minh và kiểm tra. Khi chỉ có heuristic, timeout hoặc phân tích gần đúng, cần trình bày rõ **đã tìm được gì, chưa biết điều gì và bảo đảm đang áp dụng trong phạm vi nào**. Đó là nền tảng để thiết kế thuật toán, dịch vụ và hệ thống dữ liệu đáng tin cậy.

