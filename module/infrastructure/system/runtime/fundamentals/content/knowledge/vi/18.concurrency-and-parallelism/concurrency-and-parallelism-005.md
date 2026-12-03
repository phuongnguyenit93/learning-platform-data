# Phụ thuộc dữ liệu và giới hạn khả năng chạy song song

## 1. Vì sao không phải công việc nào cũng chạy song song được?

Một chương trình có thể có nhiều thao tác, nhiều luồng hoặc nhiều tác vụ, nhưng số lượng đơn vị thực thi không tự quyết định mức song song thực tế. Một thao tác có thể phải chờ kết quả của thao tác khác; một vòng lặp có thể cần giá trị do lần lặp trước tạo ra; nhiều tác vụ có thể cùng cập nhật một trạng thái cần được bảo vệ. Những quan hệ đó giới hạn phần công việc có thể chạy đồng thời.

**Phụ thuộc dữ liệu (data dependency)** xuất hiện khi một thao tác cần giá trị hoặc trạng thái được tạo hay thay đổi bởi thao tác khác. **Khả năng chạy song song (parallelism)** là mức công việc có thể thực sự tiến triển đồng thời trên nhiều đơn vị xử lý mà vẫn giữ đúng kết quả theo yêu cầu.

Bài thuộc chương **Đồng thời và song song** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Các nguyên tắc áp dụng cho CPU đa lõi, GPU, hệ thống phân tán, worker pool, pipeline, firmware và những môi trường thực thi khác.

Sau bài này, người học có thể:

- Phân biệt concurrency, parallelism và khả năng sẵn sàng chạy.
- Nhận diện các loại phụ thuộc RAW, WAR và WAW.
- Biểu diễn quan hệ phụ thuộc bằng đồ thị tác vụ.
- Phát hiện phụ thuộc vòng lặp và giới hạn song song trong vòng lặp.
- Hiểu work, span, critical path và mức song song lý thuyết.
- Giải thích giới hạn speedup bằng Amdahl và Gustafson.
- Chọn cách phân chia dữ liệu/tác vụ, reduction và pipeline phù hợp.
- Nhận diện overhead, mất cân bằng tải, giới hạn bộ nhớ và đồng bộ.

## 2. Concurrency, parallelism và dependency

Ba khái niệm cần tách biệt:

- **Concurrency (đồng thời):** nhiều công việc có tiến trình thực thi xen kẽ hoặc chồng lấn về thời gian; chúng có thể thay phiên nhau trên một CPU.
- **Parallelism (song song):** nhiều công việc thực sự được thực thi cùng lúc trên các đơn vị xử lý khác nhau.
- **Dependency (phụ thuộc):** quan hệ khiến một công việc cần kết quả, trạng thái hoặc tài nguyên từ công việc khác trước khi có thể tiếp tục đúng cách.

Một chương trình có thể concurrent nhưng không parallel: một lõi CPU luân phiên phục vụ nhiều tác vụ. Ngược lại, một ứng dụng có nhiều lõi vẫn có thể chỉ chạy được một phần nhỏ song song nếu các thao tác phụ thuộc nối tiếp nhau.

~~~mermaid
flowchart TD
    A["Nhiều công việc được tạo"]
    B["Phân tích dependency"]
    C["Công việc đã đủ điều kiện"]
    D["Scheduler phân phối"]
    E["Một CPU: xen kẽ"]
    F["Nhiều CPU: chạy song song"]
    A --> B --> C --> D
    D --> E
    D --> F
~~~

Scheduler chỉ có thể chọn những công việc đã sẵn sàng. Nếu tác vụ B cần kết quả của A, B chưa thể bắt đầu phần phụ thuộc đó trước khi A hoàn tất, dù CPU còn rảnh.

## 3. Phụ thuộc dữ liệu là gì?

Hai thao tác có phụ thuộc dữ liệu khi thứ tự hoặc kết quả của một thao tác ảnh hưởng đến thao tác kia thông qua dữ liệu được đọc/ghi. Ví dụ:

~~~text
result = read_input()
output = transform(result)
~~~

Thao tác transform cần giá trị result do thao tác trước tạo ra. Hai thao tác không thể được thực hiện độc lập theo thứ tự tùy ý nếu vẫn muốn giữ đúng ý nghĩa chương trình.

Ngược lại, nếu hai thao tác đọc hai vùng dữ liệu độc lập và ghi vào hai vùng kết quả riêng, chúng có thể chạy đồng thời mà không cần chờ nhau, miễn là không có phụ thuộc ẩn hoặc tài nguyên dùng chung khác.

### 3.1. Đọc và ghi là cơ sở để phân tích

Để phân tích phụ thuộc, hãy xác định:

- Thao tác nào **đọc (read)** một vị trí hoặc đối tượng dữ liệu?
- Thao tác nào **ghi (write)** hoặc thay đổi vị trí đó?
- Hai thao tác có thể truy cập cùng một vị trí thực tế không?
- Giá trị ghi có ảnh hưởng đến kết quả đọc sau đó không?
- Có quy tắc thứ tự nào phải được giữ để bảo toàn kết quả không?

Tên biến khác nhau không chứng minh vùng nhớ độc lập. Hai con trỏ hoặc hai view có thể trỏ tới cùng một vùng; hai hàm khác nhau có thể đọc/ghi cùng trạng thái toàn cục hoặc cùng bản ghi bên ngoài.

## 4. Ba loại phụ thuộc dữ liệu cơ bản

Trong phân tích lệnh và chương trình, ba loại phụ thuộc thường được phân biệt bằng thứ tự đọc/ghi trên cùng một vị trí logic:

| Loại | Tên thường dùng | Quan hệ | Ý nghĩa |
| --- | --- | --- | --- |
| **RAW** | Read after Write, true dependence | A ghi, B đọc giá trị do A tạo. | B cần kết quả của A. |
| **WAR** | Write after Read, anti-dependence | A đọc, B ghi vào vị trí đó sau A. | Phải bảo đảm A đọc giá trị cũ trước khi B ghi đè. |
| **WAW** | Write after Write, output dependence | A ghi, B ghi cùng vị trí sau A. | Thứ tự ghi quyết định giá trị cuối. |

### 4.1. RAW — phụ thuộc thật

~~~text
A: total = price * quantity
B: tax = total * tax_rate
~~~

B đọc total do A ghi. B phải chờ A tạo giá trị total trước khi tính tax. Đây là phụ thuộc dữ liệu thật (true/flow dependence).

### 4.2. WAR — phụ thuộc chống

~~~text
A: old_value = buffer[index]
B: buffer[index] = new_value
~~~

A cần đọc giá trị cũ trước khi B ghi đè vị trí đó. Nếu B ghi trước A, kết quả đọc của A thay đổi. WAR thường là ràng buộc do tái sử dụng cùng vị trí lưu trữ; trong một số trường hợp có thể loại bỏ bằng cách dùng vị trí/phiên bản lưu trữ riêng, nhưng không thể bỏ qua nếu cả hai thao tác thật sự dùng chung vùng nhớ.

### 4.3. WAW — phụ thuộc ghi ra

~~~text
A: status = "processing"
B: status = "completed"
~~~

Nếu hai thao tác ghi cùng một vị trí và chương trình yêu cầu trạng thái cuối là completed, thứ tự ghi phải được bảo toàn. Nếu chạy đồng thời không có quy tắc phối hợp, giá trị cuối có thể phụ thuộc thao tác nào ghi sau.

### 4.4. Phụ thuộc dữ liệu và data race không đồng nghĩa

Dependency mô tả quan hệ cần thiết giữa thao tác để bảo toàn kết quả. Data race là vấn đề truy cập bộ nhớ xung đột không có đồng bộ phù hợp theo memory model. Một dependency có thể được thực thi an toàn bằng đồng bộ; ngược lại, một data race có thể là lỗi dù chương trình không chủ ý tạo dependency.

## 5. Phụ thuộc điều khiển và phụ thuộc tài nguyên

Không phải mọi ràng buộc thực thi đều là phụ thuộc dữ liệu:

- **Control dependency:** thao tác chỉ được thực hiện nếu điều kiện hoặc nhánh trước đó cho phép.
- **Resource dependency:** tác vụ cần một tài nguyên hữu hạn như mutex, slot pool, kết nối hoặc thiết bị.
- **I/O dependency:** tác vụ cần dữ liệu từ tệp, mạng, thiết bị hoặc dịch vụ bên ngoài.
- **Ordering dependency:** thao tác phải giữ thứ tự vì giao thức hoặc yêu cầu quan sát được, dù giá trị dữ liệu không trực tiếp được truyền.

Ví dụ, một thao tác ghi log có thể không phụ thuộc giá trị tính toán của tác vụ khác, nhưng vẫn cần chờ một mutex bảo vệ file writer. Một bước gửi phản hồi cần chờ bước xác thực hoàn tất vì control dependency, rồi mới có thể sử dụng kết quả xác thực.

Khi phân tích khả năng song song, cần xét tất cả các ràng buộc này. Chỉ nhìn dữ liệu đầu vào/đầu ra có thể bỏ sót phụ thuộc qua lock, queue, thiết bị hoặc trạng thái bên ngoài.

## 6. Đồ thị phụ thuộc và DAG

Có thể biểu diễn mỗi thao tác hoặc task như một **nút (node)**; cạnh có hướng A → B nghĩa là B cần A hoàn tất hoặc đạt một trạng thái xác định trước khi thực hiện phần phụ thuộc.

Một đồ thị phụ thuộc không có chu trình được gọi là **DAG (directed acyclic graph)**. DAG giúp xác định:

- Những task nào có thể bắt đầu ngay.
- Task nào phải chờ một hoặc nhiều predecessor.
- Những task nào có thể chạy song song.
- Chuỗi phụ thuộc dài nhất giới hạn thời gian hoàn thành.

~~~mermaid
flowchart TD
    A["A: đọc dữ liệu"]
    B["B: giải mã"]
    C["C: kiểm tra metadata"]
    D["D: biến đổi dữ liệu"]
    E["E: ghi kết quả"]
    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
~~~

Trong sơ đồ, B và C cùng phụ thuộc A nhưng không phụ thuộc lẫn nhau, nên có thể chạy song song sau A. D phải chờ cả B và C. E chỉ bắt đầu sau D.

### 6.1. Tập task sẵn sàng

Một task được xem là ready khi tất cả predecessor bắt buộc của nó đã hoàn tất và các điều kiện tài nguyên cần thiết được đáp ứng. Khi một task hoàn tất, runtime có thể giảm số dependency chưa thỏa của các task kế tiếp; task nào về 0 dependency có thể được đưa vào ready queue.

~~~text
pending_count[task] = số predecessor chưa hoàn tất

khi predecessor hoàn tất:
    pending_count[successor] -= 1
    nếu pending_count[successor] == 0:
        đưa successor vào ready queue
~~~

Đây là mã giả mô tả một cách điều phối DAG. Runtime thực tế có thể dùng counter atomic, queue cục bộ, work stealing hoặc cơ chế khác.

### 6.2. Chu trình phụ thuộc

Nếu A chờ B và B lại chờ A, không có task nào có thể bắt đầu để phá vòng chờ. Trong đồ thị dependency, chu trình thường biểu thị một thiết kế không thể tiến triển nếu không có điều kiện khởi tạo, timeout, hủy hoặc quy tắc giải quyết đặc biệt.

Không phải mọi đồ thị chương trình đều là DAG toàn cục: vòng lặp và hệ thống phản ứng lâu dài có thể có chu trình. Khi lập lịch từng đợt hoặc từng iteration, cần xác định điểm trạng thái nào mở đầu chu kỳ và cạnh nào nối giữa các vòng.

## 7. Phụ thuộc trong vòng lặp

Vòng lặp thường là nơi có nhiều cơ hội song song vì mỗi lần lặp có thể thực hiện cùng một phép tính trên phần tử khác nhau. Tuy nhiên, cần kiểm tra xem iteration sau có đọc dữ liệu mà iteration trước ghi hay không.

~~~text
for i = 0 .. N-1:
    output[i] = input[i] * scale
~~~

Nếu mỗi iteration chỉ đọc input[i] và ghi output[i], các iteration có thể độc lập nếu vùng input/output không alias và không có trạng thái dùng chung khác. Chúng có thể được phân chia cho nhiều worker.

Ngược lại:

~~~text
for i = 1 .. N-1:
    values[i] = values[i] + values[i-1]
~~~

Iteration i đọc values[i-1], có thể là giá trị được iteration i-1 vừa cập nhật. Đây là phụ thuộc vòng lặp (loop-carried dependency), khiến việc chạy tất cả iteration đồng thời theo cách trực tiếp làm thay đổi kết quả.

## 8. Loop-carried dependency và khoảng cách phụ thuộc

**Loop-carried dependency** là phụ thuộc nối các iteration khác nhau của cùng một vòng lặp. Có thể mô tả phụ thuộc từ iteration i tới iteration i+d, với d là khoảng cách phụ thuộc (dependence distance) theo quy ước phân tích.

Ví dụ recurrence:

~~~text
for i = 1 .. N-1:
    x[i] = x[i-1] + input[i]
~~~

Iteration i cần x[i-1], do iteration trước tạo ra. Với recurrence này, có chuỗi phụ thuộc nối tiếp qua các iteration; chỉ tăng số worker không loại bỏ được chuỗi đó.

Một ví dụ khác:

~~~text
for i = 0 .. N-1:
    output[i] = input[i] + 1
~~~

Không có loop-carried dependency nếu mỗi iteration dùng phần tử riêng. Tuy nhiên, nếu input và output có thể trỏ vào vùng chồng lấn, hoặc có callback cập nhật trạng thái chung, phụ thuộc có thể xuất hiện dù chỉ số trông độc lập.

### 8.1. Phụ thuộc khoảng cách lớn hơn một

~~~text
for i = 2 .. N-1:
    x[i] = x[i-2] + input[i]
~~~

Iteration i phụ thuộc iteration i-2. Các iteration chẵn tạo một chuỗi và các iteration lẻ tạo một chuỗi khác. Có thể tồn tại song song giữa hai chuỗi, nhưng không thể chạy tùy ý mọi iteration cùng lúc nếu cần giữ quan hệ recurrence.

Việc phân tích khoảng cách giúp nhận diện số chuỗi phụ thuộc độc lập và các biến đổi thuật toán có thể khai thác song song.

## 9. Reduction: biến nhiều kết quả thành một kết quả

Một vòng lặp cộng dồn thường trông như có phụ thuộc:

~~~text
sum = 0
for i = 0 .. N-1:
    sum = sum + values[i]
~~~

Mỗi iteration đọc và ghi cùng biến sum, nên thực hiện trực tiếp đồng thời sẽ gây xung đột. Tuy nhiên, phép cộng có thể được tổ chức lại thành **reduction**: mỗi worker tính tổng cục bộ trên một phần dữ liệu, sau đó kết hợp các tổng cục bộ.

~~~mermaid
flowchart TD
    A["Dãy dữ liệu"]
    B["Phần 1"]
    C["Phần 2"]
    D["Phần 3"]
    E["Tổng cục bộ 1"]
    F["Tổng cục bộ 2"]
    G["Tổng cục bộ 3"]
    H["Kết hợp các tổng"]
    I["Kết quả cuối"]
    A --> B
    A --> C
    A --> D
    B --> E
    C --> F
    D --> G
    E --> H
    F --> H
    G --> H
    H --> I
~~~

### 9.1. Điều kiện để reduction có thể đổi thứ tự

Reduction song song thường dựa vào phép kết hợp có tính kết hợp (associative) và thường cần cả tính giao hoán (commutative) nếu thứ tự nhóm có thể thay đổi. Với phép cộng số nguyên trong miền không overflow, có thể nhóm các phần tử theo cây. Nhưng nếu số học có overflow hoặc semantics đặc biệt, cần kiểm tra quy tắc cụ thể.

Với số dấu phẩy động, phép cộng thường không có tính kết hợp chính xác do làm tròn:

\[
(a+b)+c \ne a+(b+c)
\]

Vì vậy, reduction song song có thể cho kết quả hơi khác reduction tuần tự dù cùng dữ liệu. Nếu cần kết quả tái lập hoặc chính xác theo thứ tự xác định, phải chọn thuật toán và quy tắc kết hợp phù hợp.

### 9.2. Reduction khác atomic increment

Có thể dùng atomic increment cho mỗi phần tử, nhưng mọi worker sẽ cạnh tranh cùng một biến. Với lượng dữ liệu lớn, contention có thể làm giảm hiệu năng. Local reduction giảm số lần đồng bộ: mỗi worker cập nhật biến riêng rồi chỉ cần kết hợp một số ít kết quả.

## 10. Prefix sum, scan và các recurrence có thể biến đổi

**Prefix sum (scan)** tạo ra tổng tích lũy tại từng vị trí:

~~~text
input:  [2, 3, 1, 4]
output: [2, 5, 6, 10]
~~~

Scan có phụ thuộc giữa các prefix nếu tính tuần tự. Nhưng với phép toán kết hợp phù hợp, có thể dùng thuật toán song song dạng tree scan để giảm độ sâu phụ thuộc, thường cần thêm bước và bộ nhớ trung gian.

Điểm quan trọng là một dependency trong cách viết tuần tự không phải lúc nào cũng là giới hạn tối thiểu của mọi thuật toán. Có thể biến đổi thuật toán để giảm critical path, nhưng phải giữ semantics và tính đúng đắn.

Các kỹ thuật khác có thể gồm:

- Tính trước (precomputation) những giá trị độc lập.
- Chia bài toán thành khối và kết hợp kết quả.
- Dùng tree reduction thay cho chuỗi tích lũy.
- Tạo bản sao trạng thái cục bộ để giảm chia sẻ.
- Thay đổi biểu diễn dữ liệu để loại bỏ phụ thuộc giả.

Không phải recurrence nào cũng có phép biến đổi hiệu quả; một số bài toán có chuỗi phụ thuộc thật không thể loại bỏ nếu yêu cầu đúng kết quả tuần tự.

## 11. Work, span và critical path

Để ước lượng khả năng song song, có thể dùng hai đại lượng:

- **Work (W):** tổng lượng công việc cần thực hiện, tương đương tổng chi phí các task nếu chạy tuần tự theo mô hình đo.
- **Span (S):** độ dài đường phụ thuộc dài nhất, tức thời gian tối thiểu của chuỗi task phụ thuộc nếu có đủ bộ xử lý và bỏ qua overhead.

Đường có tổng chi phí lớn nhất trong DAG là **critical path**. Span là độ dài critical path theo mô hình đang dùng.

~~~mermaid
flowchart LR
    A["A: 2 đơn vị"]
    B["B: 3 đơn vị"]
    C["C: 2 đơn vị"]
    D["D: 4 đơn vị"]
    E["E: 1 đơn vị"]
    A --> B --> D --> E
    A --> C --> D
~~~

Trong ví dụ, sau A, B và C có thể chạy song song; D chờ cả hai. Đường A → B → D → E có độ dài 2 + 3 + 4 + 1 = 10; đường A → C → D → E có độ dài 9. Vì vậy span là 10 đơn vị, còn work là 2 + 3 + 2 + 4 + 1 = 12 đơn vị.

### 11.1. Mức song song trung bình

Một đại lượng lý thuyết hữu ích là:

\[
Parallelism = \frac{W}{S}
\]

Trong ví dụ, mức song song trung bình là 12/10 = 1,2. Điều này cho thấy dù có nhiều task, dependency graph không có nhiều công việc độc lập cùng lúc trong toàn bộ tiến trình.

Mức song song W/S là giới hạn lý thuyết trung bình theo mô hình work-span; nó không bảo đảm runtime thực tế đạt được con số đó vì còn overhead, phân phối task, bộ nhớ và tài nguyên khác.

### 11.2. Cận dưới thời gian chạy

Với P bộ xử lý đồng nhất, bỏ qua overhead và giả định lịch hợp lệ:

\[
T_P \ge \max\left(\frac{W}{P}, S\right)
\]

W/P là cận do tổng công việc; S là cận do đường phụ thuộc dài nhất. Dù có vô hạn CPU, thời gian vẫn không thể nhỏ hơn span. Dù dependency rất ít, thời gian vẫn không thể nhỏ hơn tổng work chia cho năng lực xử lý.

## 12. Giới hạn speedup: Amdahl's Law

**Amdahl's Law** mô tả giới hạn speedup khi một phần chương trình không thể song song hóa. Gọi:

- s là tỷ lệ phần việc tuần tự.
- 1 − s là tỷ lệ có thể song song.
- P là số bộ xử lý.

Trong mô hình lý tưởng:

\[
Speedup(P) \le \frac{1}{s + \frac{1-s}{P}}
\]

Khi P tiến tới vô hạn:

\[
Speedup_{max} \le \frac{1}{s}
\]

Ví dụ, nếu 10% công việc bắt buộc tuần tự, speedup lý tưởng tối đa không vượt quá 10 lần, ngay cả khi có rất nhiều CPU.

### 12.1. Vì sao phần tuần tự quan trọng?

Phần tuần tự có thể là:

- Khởi tạo và đọc cấu hình.
- Một bước tổng hợp kết quả chỉ có một trạng thái ghi.
- Critical section được bảo vệ bởi mutex.
- Giai đoạn chuẩn bị dữ liệu.
- Một recurrence không thể biến đổi.
- Một dịch vụ hoặc thiết bị chỉ xử lý được một yêu cầu tại một thời điểm.

Tối ưu hóa phần tuần tự hoặc thay đổi thuật toán để giảm dependency có thể hữu ích hơn việc tăng số worker.

## 13. Gustafson's Law và bài toán tăng quy mô

Amdahl thường xét cùng một lượng công việc và tăng số bộ xử lý. **Gustafson's Law** xem xét tình huống số bộ xử lý tăng thì kích thước bài toán cũng được mở rộng để tận dụng năng lực mới.

Với s là phần tuần tự trong thời gian đo trên hệ P bộ xử lý, mô hình scaled speedup thường được viết:

\[
Speedup_{scaled}(P) = P - s(P-1)
\]

Ý tưởng là phần song song có thể xử lý thêm nhiều dữ liệu khi có thêm CPU, trong khi phần tuần tự tăng ít hơn hoặc không tăng theo cùng tỷ lệ.

Gustafson không phủ nhận dependency hay overhead. Nó trả lời một câu hỏi khác: với hệ thống lớn hơn, ta có thể giải quyết bài toán lớn hơn trong thời gian tương đương hay không? Kết quả vẫn phụ thuộc phần tuần tự, khả năng mở rộng dữ liệu, bộ nhớ và chi phí giao tiếp.

| Định luật | Câu hỏi chính | Giả định nổi bật |
| --- | --- | --- |
| Amdahl | Cùng một bài toán, tăng CPU cải thiện tốc độ tối đa bao nhiêu? | Kích thước công việc cố định, có phần tuần tự. |
| Gustafson | Tăng CPU có thể xử lý bài toán lớn hơn trong thời gian tương đương không? | Quy mô phần song song tăng theo năng lực hệ thống. |

## 14. Data parallelism, task parallelism và pipeline

Có nhiều cách tổ chức công việc song song:

### 14.1. Data parallelism

Chia dữ liệu thành các phần, áp dụng cùng phép xử lý độc lập trên mỗi phần. Ví dụ, xử lý từng pixel, bản ghi hoặc phần tử mảng. Cách này thuận lợi khi các phần dữ liệu không có phụ thuộc chéo hoặc phụ thuộc có thể xử lý bằng halo/biên.

### 14.2. Task parallelism

Chia công việc thành các tác vụ có chức năng khác nhau. Ví dụ, một task đọc dữ liệu, một task giải mã, một task phân tích metadata và một task lưu kết quả. Các task có thể chạy song song nếu dependency cho phép.

### 14.3. Pipeline parallelism

Chia xử lý thành các stage nối tiếp theo luồng dữ liệu. Trong khi một phần tử ở stage sau, phần tử khác có thể được xử lý ở stage trước. Pipeline tăng throughput khi các stage có thể hoạt động chồng lấn, nhưng latency của một phần tử vẫn phụ thuộc đường đi qua các stage.

~~~mermaid
flowchart LR
    A["Stage 1<br/>Đọc"]
    B["Stage 2<br/>Giải mã"]
    C["Stage 3<br/>Phân tích"]
    D["Stage 4<br/>Lưu"]
    A --> B --> C --> D
~~~

Pipeline có thể bị giới hạn bởi stage chậm nhất, queue giữa các stage, backpressure hoặc dependency giữa các bản ghi. Thêm worker cho stage nhanh hơn không nhất thiết tăng throughput nếu stage chậm vẫn là bottleneck.

## 15. Chia dữ liệu và xử lý vùng biên

Khi chia một mảng hoặc miền dữ liệu cho nhiều worker, cần xác định mỗi worker đọc và ghi vùng nào. Phân vùng đơn giản:

~~~text
Dữ liệu gồm N phần tử, P worker:

worker 0: [0,          N/P)
worker 1: [N/P,      2N/P)
...
worker P-1: [...]
~~~

Trong thực tế, cần xử lý N không chia hết cho P, kích thước phần tử, alignment và phân phối tải.

### 15.1. Halo/ghost cells

Một số thuật toán xử lý lưới hoặc ảnh cần đọc lân cận qua ranh giới phân vùng. Khi đó, mỗi vùng có thể cần một dải dữ liệu biên (halo/ghost cells) được sao chép hoặc trao đổi từ vùng kế bên.

~~~text
Worker A: [ dữ liệu A ][ halo từ B ]
Worker B: [ halo từ A ][ dữ liệu B ]
~~~

Halo cho phép worker tính trên phần dữ liệu cục bộ mà vẫn có đủ giá trị lân cận. Nhưng trước khi dùng halo, cần bảo đảm dữ liệu biên đã được cập nhật; bước trao đổi halo tạo ra dependency và có thể nằm trên critical path.

### 15.2. Cân bằng tải

Chia số phần tử bằng nhau không đảm bảo thời gian xử lý bằng nhau. Một số phần tử có thể cần nhiều công việc hơn; dữ liệu phân bố lệch có thể khiến một worker làm lâu hơn các worker khác. Khi đó, các worker hoàn tất sớm phải chờ phần còn lại.

Có thể dùng static partition khi chi phí mỗi phần tử gần giống nhau; dùng dynamic queue hoặc work stealing khi chi phí biến động, đổi lại có overhead điều phối.

## 16. Granularity: kích thước mỗi task

**Granularity** mô tả mức độ lớn/nhỏ của các đơn vị công việc được chia ra.

- Task quá nhỏ: thời gian lập lịch, queue, đồng bộ và truyền dữ liệu có thể lớn hơn thời gian xử lý.
- Task quá lớn: số task ít, tải khó cân bằng, worker có thể nhàn rỗi trong khi một task dài vẫn chạy.
- Granularity phù hợp: đủ lớn để amortize overhead nhưng đủ nhỏ để phân phối tải và giữ nhiều task sẵn sàng.

Ví dụ, xử lý một triệu phần tử bằng một triệu task riêng có thể tạo overhead rất lớn. Chia thành vài trăm chunk, mỗi chunk xử lý nhiều phần tử liên tiếp, thường giảm chi phí lập lịch và tận dụng locality tốt hơn.

Không có kích thước chunk tối ưu cố định. Nó phụ thuộc thời gian xử lý mỗi phần tử, số CPU, chi phí queue, kích thước cache, memory bandwidth và độ biến động của dữ liệu.

## 17. Synchronization và vùng trạng thái dùng chung

Ngay cả khi công việc tính toán độc lập, việc cập nhật kết quả hoặc trạng thái dùng chung có thể tạo dependency:

- Mutex/lock tuần tự hóa phần cập nhật.
- Atomic operation bảo đảm một thao tác trên biến nhưng có thể gây contention.
- Barrier buộc các worker chờ nhau ở điểm đồng bộ.
- Queue có giới hạn có thể làm producer chờ consumer.
- Một biến tổng hợp toàn cục có thể trở thành điểm nghẽn.

Một chiến lược thường hiệu quả là giảm chia sẻ trong phần tính toán:

1. Mỗi worker dùng vùng dữ liệu hoặc kết quả cục bộ.
2. Worker hoàn thành phần độc lập.
3. Chỉ đồng bộ khi cần kết hợp kết quả.
4. Dùng reduction/tree aggregation thay vì khóa một biến cho từng phần tử.

Tuy nhiên, việc tạo bản sao cục bộ cũng tiêu tốn bộ nhớ và cần bước hợp nhất. Cần cân bằng chi phí tính toán, sao chép và đồng bộ.

## 18. Giới hạn thực tế ngoài dependency

Ngay cả khi DAG có nhiều task sẵn sàng, speedup vẫn có thể bị giới hạn bởi:

| Giới hạn | Tác động |
| --- | --- |
| **Số CPU/compute units** | Không thể chạy đồng thời nhiều task CPU-bound hơn năng lực phần cứng trong cùng thời điểm. |
| **Memory bandwidth** | Nhiều worker cùng đọc/ghi có thể bão hòa băng thông RAM. |
| **Cache locality** | Dữ liệu phân tán hoặc chia sẻ có thể gây cache miss/coherence traffic. |
| **NUMA** | Truy cập bộ nhớ ở node xa có thể chậm hơn và tăng biến động. |
| **Synchronization** | Lock, barrier và atomic contention tạo vùng tuần tự. |
| **I/O throughput** | Thiết bị hoặc dịch vụ phụ thuộc có thể là bottleneck. |
| **Thermal/power limits** | Tần số CPU có thể giảm khi nhiều lõi hoạt động. |
| **Quota/affinity** | Tiến trình có thể chỉ được dùng một phần CPU khả dụng. |
| **Allocation/GC overhead** | Nhiều worker tạo dữ liệu trung gian có thể tăng áp lực bộ nhớ và thu gom. |

Nếu workload bị giới hạn bởi memory bandwidth, tăng số worker có thể không tăng throughput. Nếu tác vụ chờ một dịch vụ từ xa, chạy thêm CPU không làm dịch vụ đó phản hồi nhanh hơn.

## 19. Work stealing và scheduler không phá được dependency

Runtime task-based có thể dùng **work stealing**: worker rảnh lấy task từ queue của worker bận để cân bằng tải. Cách này hữu ích khi task có thời lượng khác nhau hoặc cây công việc sinh ra động.

Tuy nhiên, work stealing chỉ di chuyển task đã sẵn sàng. Nó không cho phép chạy task B trước khi dependency của B được thỏa mãn. Nếu critical path dài, nhiều worker có thể vẫn rảnh trong khi chờ một task trên đường đó.

~~~mermaid
flowchart TD
    A["Task A hoàn tất"]
    B["Task B sẵn sàng"]
    C["Task C sẵn sàng"]
    D["Worker 1 queue"]
    E["Worker 2 rảnh"]
    F["Worker 2 steal task C"]
    G["Task D chờ B và C"]
    A --> B
    A --> C
    B --> D
    C --> D
    E --> F
    F --> G
    B --> G
~~~

Work stealing giúp tận dụng worker nhưng có chi phí queue, đồng bộ và di chuyển dữ liệu. Nếu task quá nhỏ, overhead stealing có thể lớn; nếu task quá lớn, cân bằng tải có thể kém.

## 20. Ví dụ xuyên suốt: xử lý một tập bản ghi

Giả sử một dịch vụ nhận N bản ghi, kiểm tra từng bản ghi, tính điểm và tạo báo cáo tổng:

1. Đọc và xác thực header chung.
2. Chia bản ghi thành các chunk.
3. Các worker kiểm tra và tính điểm từng bản ghi độc lập.
4. Mỗi worker tạo thống kê cục bộ.
5. Kết hợp các thống kê bằng reduction.
6. Tạo báo cáo cuối sau khi mọi chunk hoàn tất.

~~~mermaid
flowchart TD
    A["Đọc header / xác thực"]
    B["Chia dữ liệu thành chunks"]
    C["Worker 1: xử lý chunk 1"]
    D["Worker 2: xử lý chunk 2"]
    E["Worker N: xử lý chunk N"]
    F["Kết quả cục bộ"]
    G["Reduction / tổng hợp"]
    H["Tạo báo cáo"]
    A --> B
    B --> C
    B --> D
    B --> E
    C --> F
    D --> F
    E --> F
    F --> G --> H
~~~

Phần xử lý từng bản ghi có thể song song nếu các worker không ghi đè cùng dữ liệu và không có phụ thuộc chéo. Header chung và bước tạo báo cáo là các phần tuần tự hoặc điểm đồng bộ. Nếu một chunk có bản ghi phức tạp hơn nhiều, cần cân bằng tải động. Nếu thống kê dùng phép cộng dấu phẩy động, thứ tự reduction có thể làm kết quả thay đổi nhẹ.

## 21. Phân tích giới hạn song song trong một workload

Khi hiệu năng không tăng theo số worker, hãy phân tích theo thứ tự:

1. **Xây dựng dependency graph:** xác định RAW/WAR/WAW, loop-carried dependency, control dependency và resource dependency.
2. **Tìm critical path:** xác định chuỗi thao tác không thể chồng lấn theo thuật toán hiện tại.
3. **Ước lượng work và span:** xem mức song song lý thuyết có đủ lớn so với số CPU không.
4. **Kiểm tra phần tuần tự:** áp dụng tư duy Amdahl để tìm bước giới hạn.
5. **Kiểm tra granularity:** task có quá nhỏ hoặc quá lớn không?
6. **Đo cân bằng tải:** worker nào hoàn tất sớm, worker nào kéo dài?
7. **Đo synchronization:** thời gian chờ lock, barrier, atomic và queue.
8. **Đo tài nguyên:** CPU, memory bandwidth, cache, NUMA, I/O, quota và allocation.
9. **Thử biến đổi thuật toán:** reduction, partitioning, pipeline hoặc precomputation.
10. **Đo lại trên cùng workload:** so sánh throughput, latency và hiệu quả sử dụng CPU.

### 21.1. Chỉ số nên theo dõi

| Chỉ số | Câu hỏi được trả lời |
| --- | --- |
| Speedup | Thời gian so với phiên bản tuần tự thay đổi thế nào? |
| Parallel efficiency | Mức sử dụng hiệu quả của P worker so với speedup lý tưởng P ra sao? |
| CPU utilization | CPU có bận hay phần lớn thời gian chờ? |
| Worker idle time | Bao nhiêu thời gian worker rảnh vì thiếu task sẵn sàng? |
| Critical path duration | Chuỗi phụ thuộc dài nhất chiếm bao lâu? |
| Queue wait | Task chờ được worker nhận trong bao lâu? |
| Lock/barrier wait | Bao nhiêu thời gian mất vì đồng bộ? |
| Memory bandwidth/cache miss | Workload có bị giới hạn bởi hệ thống bộ nhớ không? |
| Tail latency | Một số công việc chậm nhất có bị kéo dài khi tăng song song không? |

Speedup được tính:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Parallel efficiency thường được tính:

\[
Efficiency(P)=\frac{Speedup(P)}{P}
\]

Các phép đo cần dùng cùng định nghĩa workload, dữ liệu, cấu hình và điều kiện tải. Nếu phiên bản song song làm thêm việc, bỏ qua bước hoặc thay đổi chất lượng kết quả, so sánh thời gian đơn thuần sẽ không công bằng.

## 22. Những nhầm lẫn thường gặp

**“Tạo nhiều thread sẽ làm chương trình song song hơn.”** Không. Thread có thể cùng chờ một dependency, lock hoặc tài nguyên; số thread không làm biến mất critical path.

**“Hai dòng lệnh khác nhau luôn độc lập.”** Không. Chúng có thể đọc/ghi cùng vùng nhớ qua alias, global state, callback hoặc tài nguyên ngoài.

**“RAW, WAR và WAW đều là phụ thuộc thật như nhau.”** Không. RAW truyền giá trị cần thiết; WAR và WAW thường là ràng buộc thứ tự do tái sử dụng cùng vị trí ghi/đọc.

**“Vòng lặp luôn có thể chia cho nhiều worker.”** Không. Loop-carried dependency có thể buộc iteration sau chờ iteration trước.

**“Atomic increment luôn nhanh hơn reduction.”** Không. Nhiều worker có thể tranh chấp cùng atomic location; local reduction thường giảm contention khi dữ liệu lớn.

**“Có N CPU thì speedup luôn là N.”** Không. Phần tuần tự, critical path, memory bandwidth, I/O và overhead giới hạn speedup.

**“Work stealing có thể chạy mọi task bất kỳ.”** Không. Nó chỉ lấy task sẵn sàng; dependency chưa hoàn tất vẫn phải chờ.

**“Fair scheduling giải quyết phụ thuộc dữ liệu.”** Không. Scheduler chia cơ hội chạy; nó không thay đổi quan hệ dữ liệu của thuật toán.

**“Chia dữ liệu thành phần bằng nhau luôn cân bằng tải.”** Không. Chi phí xử lý từng phần có thể khác nhau, và vùng biên/trao đổi dữ liệu có thể tạo thêm công việc.

**“Concurrent I/O đồng nghĩa xử lý CPU song song.”** Không. Nhiều yêu cầu có thể đang chờ I/O đồng thời nhưng phần tính toán vẫn chạy tuần tự trên một worker.

## 23. Tình huống tự kiểm tra

**Tình huống A — RAW.** A ghi kết quả total, B đọc total để tính thuế. Đây là loại dependency nào? **RAW**, vì B cần giá trị do A ghi.

**Tình huống B — WAR.** A đọc một ô buffer, B ghi đè ô đó. Vì sao thứ tự cần được giữ? **A phải đọc giá trị cũ trước khi B ghi**, nếu không kết quả đọc thay đổi.

**Tình huống C — WAW.** Hai task cùng ghi trạng thái vào một vị trí. Vì sao có thể cần ordering? **Vì thứ tự ghi quyết định giá trị cuối và trạng thái quan sát được.**

**Tình huống D — Loop-carried dependency.** Công thức x[i] = x[i-1] + input[i]. Có thể chạy mọi iteration đồng thời trực tiếp không? **Không**, vì iteration i cần kết quả của i-1.

**Tình huống E — Reduction.** Một triệu phần tử cần tính tổng. Vì sao tổng cục bộ rồi kết hợp có thể nhanh hơn atomic increment cho từng phần tử? **Giảm số lần tranh chấp trên một biến dùng chung; mỗi worker tính phần riêng rồi chỉ hợp nhất một số kết quả.**

**Tình huống F — Critical path.** Một DAG có work 100 đơn vị và span 40 đơn vị. Với rất nhiều CPU, thời gian lý tưởng vẫn không thể thấp hơn bao nhiêu? **40 đơn vị**, vì dependency trên critical path phải được thực hiện theo thứ tự.

**Tình huống G — Amdahl.** 20% workload bắt buộc tuần tự. Speedup lý tưởng tối đa khi số CPU tiến tới vô hạn là bao nhiêu? **5 lần**, vì giới hạn là 1/0,2.

**Tình huống H — Pipeline.** Một pipeline có bốn stage nhưng stage 3 chậm nhất. Thêm worker cho stage 1 có chắc tăng throughput không? **Không.** Stage 3 vẫn là bottleneck nếu không tăng năng lực hoặc giảm công việc ở đó.

**Tình huống I — Work stealing.** Worker rảnh lấy task D, nhưng D vẫn còn predecessor chưa hoàn tất. Runtime có được chạy D ngay không? **Không.** D chưa ready theo dependency graph.

**Tình huống J — Memory bandwidth.** Tăng worker làm CPU utilization tăng nhưng throughput gần như không đổi, đồng thời băng thông RAM đã bão hòa. Giới hạn có thể là gì? **Memory bandwidth**, không phải thiếu thread.

## 24. Ghi nhớ

Khả năng song song bị giới hạn bởi các quan hệ dữ liệu và điều kiện thực thi. **RAW** là phụ thuộc giá trị thật; **WAR** và **WAW** ràng buộc thứ tự truy cập cùng vị trí. Đồ thị dependency cho biết task nào sẵn sàng, task nào phải chờ và critical path dài bao nhiêu. Work đo tổng công việc; span đo đường phụ thuộc dài nhất; tỷ lệ W/S mô tả mức song song trung bình theo mô hình lý tưởng.

Muốn tăng speedup, trước tiên hãy tìm dependency và phần tuần tự, rồi cân nhắc biến đổi thuật toán như partitioning, reduction, scan hoặc pipeline. Sau đó chọn granularity, cân bằng tải và giảm synchronization. Số CPU, memory bandwidth, I/O, cache, NUMA, quota và overhead đều có thể giới hạn hiệu năng. Những nguyên tắc này áp dụng cho runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
