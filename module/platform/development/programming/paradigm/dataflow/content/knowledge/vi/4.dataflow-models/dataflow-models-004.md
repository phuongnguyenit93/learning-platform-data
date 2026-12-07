# Luồng dữ liệu đồng bộ (SDF) và ý nghĩa của tốc độ cố định

## 1. Synchronous Dataflow giải quyết bài toán gì?

**Synchronous Dataflow (SDF)** là mô hình lập trình dataflow mà **số lượng token tiêu thụ và tạo ra trên mỗi cổng của một nút xử lý được biết trước và không đổi trong mỗi lần nút kích hoạt**. Nhờ biết trước các *rate* này, hệ thống có thể tính toán số lần chạy của từng nút, xác định lịch thực thi lặp lại và ước lượng dung lượng bộ đệm giữa các nút ngay từ lúc thiết kế.

SDF đặc biệt phù hợp với những chuỗi tính toán có cấu trúc cố định, như xử lý tín hiệu số, biến đổi khối âm thanh, xử lý hình ảnh dạng tile và một số pipeline xử lý dữ liệu tuần hoàn. Đây là một mô hình cụ thể trong chủ đề **DATAFLOW_PROGRAMMING**: tác vụ được nối bằng đồ thị phụ thuộc dữ liệu, và các giá trị chảy qua đồ thị quyết định bước nào có đủ đầu vào để chạy.

Trong bài này, ta sẽ phân biệt **tốc độ token cố định** với tốc độ thời gian thực, thiết lập phương trình cân bằng, tìm lịch tĩnh, tính nhu cầu bộ đệm, nhận diện deadlock và áp dụng tư duy SDF vào một chương trình Java đơn giản.

> Từ **“đồng bộ”** trong *Synchronous Dataflow* chủ yếu chỉ tính xác định của **số token trên mỗi lần firing**, chứ **không có nghĩa** mọi nút phải chạy trên cùng một thread, tại cùng một thời điểm hoặc đúng một nhịp đồng hồ vật lý. SDF không tự bảo đảm deadline thời gian thực.

## 2. Các thành phần nền tảng của SDF

Một đồ thị SDF gồm:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Actor (nút)** | Phép tính thực hiện khi được kích hoạt (*fire*). | Giải mã mẫu, lọc, tính tổng, ghi đầu ra. |
| **Edge (cạnh)** | Kết nối một output port tới một input port. | Từ bộ đọc mẫu đến bộ lọc. |
| **Token** | Đơn vị dữ liệu lưu trên cạnh. | Một số thực, một frame, một cấu trúc dữ liệu. |
| **FIFO buffer** | Hàng đợi lưu token chưa được actor phía sau nhận. | Hàng đợi giữa A và B. |
| **Consumption rate** | Số token actor lấy từ một input port **trong mỗi lần fire**. | B lấy 2 token từ A. |
| **Production rate** | Số token actor đặt lên một output port **trong mỗi lần fire**. | A xuất 3 token sang B. |
| **Initial tokens / delays** | Token có sẵn từ trước khi lịch thực thi bắt đầu. | Một giá trị trạng thái ban đầu trên cạnh phản hồi. |
| **Firing** | Một lần actor thực hiện phép biến đổi và tiêu thụ/sinh đúng lượng token đã khai báo. | B lấy 2 mẫu và tạo 1 tổng. |

Một actor **được kích hoạt** khi tất cả input port có đủ token yêu cầu. Trong mô hình SDF cổ điển, mỗi lần firing tiêu thụ đúng số token đã quy định và sinh đúng số token đã quy định; phần giá trị bên trong token có thể khác nhau giữa các lần chạy.

Ví dụ:

```mermaid
flowchart LR
    A["Actor A<br/>Tạo 3 token/firing"] -->|"p=3; c=2"| B["Actor B<br/>Lấy 2, tạo 1"]
    B -->|"p=1; c=3"| C["Actor C<br/>Lấy 3, tạo 1"]
```

Trên cạnh `A → B`:

- Mỗi lần **A fire**, A **sản xuất 3 token** lên cạnh này.
- Mỗi lần **B fire**, B **tiêu thụ 2 token** từ cạnh này.

Trên cạnh `B → C`:

- Mỗi lần **B fire**, B **sản xuất 1 token**.
- Mỗi lần **C fire**, C **tiêu thụ 3 token**.

Các con số 3, 2, 1, 3 là **số token cho mỗi firing**; chúng không có đơn vị “token/giây”. Tốc độ xử lý tính theo giây còn phụ thuộc thời gian chạy actor, scheduler, tài nguyên và tốc độ cấp dữ liệu.

### 2.1. Một actor có thể có nhiều cổng

Ví dụ, nút `JoinSamples` có hai cổng đầu vào: mỗi lần chạy cần 2 token bên trái và 1 token bên phải, rồi xuất 1 token kết quả. Nó chỉ được fire khi **cả hai cổng đều đủ token**. Việc một cổng chứa hàng nghìn token không thể bù cho cổng còn lại đang rỗng.

```mermaid
flowchart LR
    L["Nguồn trái"] -->|"c=2"| J["JoinSamples"]
    R["Nguồn phải"] -->|"c=1"| J
    J -->|"p=1"| O["Kết quả"]
```

Với đồ thị lớn, cần xác định rate **cho từng cổng/cạnh**, không gán một tốc độ chung cho cả actor.

### 2.2. Rate cố định không có nghĩa giá trị cố định

Actor nhận 2 mẫu âm thanh và tạo 1 giá trị trung bình vẫn tuân thủ SDF dù giá trị trung bình thay đổi liên tục. Actor nhận 1 sự kiện và **đôi khi xuất 0, đôi khi xuất 1 sự kiện** lại có tốc độ sản xuất phụ thuộc dữ liệu, nên không còn là actor SDF thuần với hợp đồng output đó.

Ta vẫn có thể đóng gói điều kiện vào **một token đầu ra luôn tồn tại**, chẳng hạn `Optional<Event>` hoặc `{valid: boolean, event: ...}`. Như vậy số token giữ cố định, nhưng phía sau phải hiểu rằng một token có thể mang trạng thái “không có giá trị hữu ích”.

## 3. Vì sao phải cân bằng tốc độ sản xuất và tiêu thụ?

Xét lại đồ thị:

```text
A --(produce 3 / consume 2)--> B --(produce 1 / consume 3)--> C
```

Nếu A chạy 1 lần và B chạy 1 lần, trên cạnh A→B còn dư 1 token. Nếu cứ lặp `A, B` mãi, hàng đợi A→B tăng thêm 1 token qua mỗi vòng. Hệ thống có thể vẫn chạy tạm thời, nhưng **không có một lịch tuần hoàn với lượng token tồn đọng ổn định** nếu tiếp tục tỉ lệ số lần chạy như vậy.

Để sau một chu kỳ xử lý, lượng token trên mỗi cạnh **trở về mức ban đầu**, tổng sản xuất phải bằng tổng tiêu thụ trên cạnh đó. Gọi:

- `q_A, q_B, q_C`: số lần các actor A, B, C fire trong một chu kỳ;
- `p_e`: số token tạo ra trên cạnh `e` trong mỗi lần producer fire;
- `c_e`: số token lấy từ cạnh `e` trong mỗi lần consumer fire.

**Phương trình cân bằng của mỗi cạnh** là:

\[
q_{\mathrm{source}(e)}\,p_e
=q_{\mathrm{target}(e)}\,c_e.
\]

Áp dụng cho hai cạnh:

\[
\begin{aligned}
3q_A &= 2q_B,\\
1q_B &= 3q_C.
\end{aligned}
\]

Nghiệm nguyên dương nhỏ nhất là:

\[
\boxed{(q_A,q_B,q_C)=(2,3,1).}
\]

Nghĩa là trong **một chu kỳ cân bằng tối thiểu**:

- A phải fire **2 lần**, tạo tổng cộng `2 \times 3 = 6` token sang B.
- B phải fire **3 lần**, tiêu thụ `3 \times 2 = 6` token từ A và tạo `3` token sang C.
- C phải fire **1 lần**, tiêu thụ `3` token từ B và tạo 1 kết quả.

Vector `q=(2,3,1)` được gọi là **repetition vector**. Có thể nhân mọi thành phần của nó với cùng một số nguyên dương để có một chu kỳ lớn hơn, chẳng hạn `(4,6,2)`; nhưng vector nhỏ nhất thuận tiện hơn để lập lịch một chu kỳ cơ bản.

**Điểm mấu chốt:** repetition vector trả lời “**mỗi actor chạy bao nhiêu lần**”, chưa trả lời “**chạy theo thứ tự nào**”. Muốn xây dựng một lịch hợp lệ, còn phải kiểm tra đủ token ở thời điểm từng actor fire.

## 4. Lập lịch tĩnh và tính dung lượng bộ đệm

Giả sử cả hai FIFO đều bắt đầu rỗng. Một **lịch tĩnh hợp lệ** cho repetition vector `(2,3,1)` là:

```text
A → B → A → B → B → C
```

Tại mỗi bước, actor chỉ được fire khi các cạnh đầu vào đủ token. Dung lượng hai FIFO diễn biến như sau:

| Bước | Actor vừa fire | FIFO A→B còn | FIFO B→C còn | Diễn giải |
| ---: | --- | ---: | ---: | --- |
| 0 | Chưa chạy | 0 | 0 | Hai FIFO ban đầu rỗng. |
| 1 | A | 3 | 0 | A tạo 3 token. |
| 2 | B | 1 | 1 | B lấy 2, tạo 1. |
| 3 | A | 4 | 1 | A tạo thêm 3. |
| 4 | B | 2 | 2 | B lấy 2, tạo 1. |
| 5 | B | 0 | 3 | B lấy 2, tạo 1. |
| 6 | C | 0 | 0 | C lấy 3, tạo 1 kết quả cuối. |

Sau chu kỳ, cả hai FIFO quay về mức ban đầu **0 token**. Khi lặp lại lịch `A B A B B C`, lượng token tồn đọng không tăng dần qua các chu kỳ.

Với **lịch này** và hai FIFO ban đầu rỗng:

- FIFO `A→B` cần sức chứa ít nhất **4 token**.
- FIFO `B→C` cần sức chứa ít nhất **3 token**.
- C tạo ra **1 token kết quả trên mỗi chu kỳ**.

Một lịch khác như `A A B B B C` cũng hợp lệ, nhưng FIFO A→B phải giữ đỉnh **6 token**. Chọn thứ tự firing phù hợp có thể giảm nhu cầu bộ nhớ ngay cả khi không đổi actor hay repetition vector.

### 4.1. Lịch hợp lệ là gì?

Để một firing hợp lệ, trước khi chạy actor, mỗi input FIFO phải có ít nhất số token actor sẽ tiêu thụ. Nếu hệ thống dùng FIFO có sức chứa hữu hạn, các output FIFO cũng phải có đủ chỗ cho số token sắp tạo ra hoặc phải có cơ chế đồng bộ tương đương.

**Không phải** một thứ tự chứa đúng số lần A, B, C nào cũng hợp lệ. Chẳng hạn `B A A B B C` bắt đầu bằng B khi FIFO A→B đang rỗng; nó không thực thi được.

SDF cho phép xác định lịch bằng phân tích tĩnh vì rate đã biết. Tuy nhiên, việc scheduler thực tế chạy tuần tự, chạy nhiều actor song song hay chia actor thành task riêng còn là quyết định triển khai.

### 4.2. Điều kiện buffer hữu hạn và nhịp xử lý

Khi có một lịch tuần hoàn hợp lệ, tổng mức thay đổi token trên mỗi cạnh bằng 0 và mức token trung gian trong một chu kỳ có giới hạn, **ta có thể lặp lịch đó với dung lượng buffer hữu hạn**. Nhưng nếu đầu vào là một thiết bị vật lý phát liên tục nhanh hơn khả năng CPU xử lý, một hàng đợi ở ranh giới bên ngoài SDF vẫn có thể tăng; cần backpressure, điều khiển nguồn hoặc vùng đệm/lưu trữ thích hợp.

Cũng cần phân biệt:

- **Rate cố định:** mỗi firing lấy/tạo bao nhiêu token.
- **Firing frequency:** actor thực sự fire bao nhiêu lần trong một giây.
- **Throughput:** số token/kết quả hoàn tất mỗi giây.
- **Latency:** thời gian một token đi từ đầu vào đến kết quả liên quan.
- **Buffer capacity:** số token có thể lưu ở một cạnh trong một thời điểm.

SDF giúp suy ra các quan hệ **theo số lượng token**; muốn cam kết deadline, ta vẫn phải phân tích thời gian thực thi, khả năng lập lịch, tranh chấp tài nguyên và nguồn phát.

## 5. Từ phương trình cân bằng đến repetition vector

Với một đồ thị gồm nhiều actor và cạnh, có thể biểu diễn các phương trình cân bằng dạng ma trận:

\[
\Gamma q = 0.
\]

Trong đó `q` là vector số firing của các actor; mỗi hàng của ma trận topology `\Gamma` ứng với một cạnh và có hệ số `+p_e` ở cột actor sản xuất, `-c_e` ở cột actor tiêu thụ, các ô còn lại bằng 0. Cần tìm **nghiệm nguyên dương** để mọi actor tham gia một chu kỳ.

Ở ví dụ A→B→C:

\[
\Gamma=
\begin{bmatrix}
3 & -2 & 0\\
0 & 1 & -3
\end{bmatrix},
\qquad
\Gamma
\begin{bmatrix}
2\\3\\1
\end{bmatrix}
=
\begin{bmatrix}
0\\0
\end{bmatrix}.
\]

Các bước thực hành thông thường:

1. Ghi rõ rate sản xuất và tiêu thụ trên **từng cạnh**.
2. Lập phương trình `p_e q_{\mathrm{src}} = c_e q_{\mathrm{dst}}`.
3. Giải hệ để tìm tỉ số firing giữa các actor.
4. Quy đồng mẫu số, lấy vector nguyên dương với ước chung lớn nhất bằng 1.
5. Kiểm tra **có lịch firing thật sự thực thi được** với initial tokens và buffer đã cho hay không.
6. Từ lịch đó, tính đỉnh token trên mỗi cạnh và kiểm tra yêu cầu bộ nhớ.

### 5.1. Nếu không tồn tại repetition vector dương?

Giả sử hai actor tạo thành chu trình:

```text
A --(p=2, c=3)--> B
B --(p=2, c=1)--> A
```

Phương trình yêu cầu:

\[
2q_A=3q_B,\qquad 2q_B=q_A.
\]

Thay `q_A=2q_B` vào phương trình thứ nhất được `4q_B=3q_B`, suy ra chỉ có `q_B=0`. Không tồn tại nghiệm **nguyên dương** cho cả hai actor. Vì vậy **không thể** lặp chu kỳ mà mọi cạnh đều về lượng token ban đầu: tỉ lệ sản xuất/tiêu thụ không tương thích. Thêm initial tokens không sửa được sự bất nhất về tỷ lệ lâu dài này.

Một đồ thị SDF có thể **không nhất quán về rate** (*inconsistent*) dù mọi nút riêng lẻ tuân thủ rate cố định.

### 5.2. Có repetition vector vẫn có thể deadlock

Xét một vòng phụ thuộc:

```mermaid
flowchart LR
    A["A: lấy 1, tạo 1"] -->|"1:1; ban đầu 0 token"| B["B: lấy 1, tạo 1"]
    B -->|"1:1; ban đầu 0 token"| A
```

Hệ phương trình có nghiệm `q=(1,1)`. Nhưng nếu **cả hai cạnh đều rỗng**, A phải đợi B và B phải đợi A. Không actor nào được fire: **deadlock ngay lúc bắt đầu**.

Nếu có **1 initial token** trên cạnh B→A, A được chạy trước, tạo token cho B; B chạy sau và trả lại một token trên B→A. Ta có lịch tuần hoàn `A B`. Initial token đóng vai trò trạng thái hoặc độ trễ trong vòng phản hồi.

**Kết luận về điều kiện:** cân bằng rate là điều kiện quan trọng để xây dựng lịch tuần hoàn có lượng token ổn định, nhưng **chưa đủ** để bảo đảm tính chạy được, không deadlock hay đáp ứng ràng buộc dung lượng buffer. Cần xét cả initial tokens, thứ tự firing và năng lực lưu trữ.

## 6. Ví dụ thực hành Java: mô phỏng lịch SDF

Ví dụ sau hiện thực chính đồ thị A→B→C đã phân tích:

- **A:** tạo đúng **3 token** mỗi firing; token lần lượt là các số nguyên 1, 2, 3, ...
- **B:** lấy đúng **2 token** từ FIFO A→B, cộng hai giá trị và tạo đúng **1 token** sang FIFO B→C.
- **C:** lấy đúng **3 token** từ FIFO B→C, cộng chúng thành **1 kết quả cuối**.

Chương trình dùng `ArrayDeque` để mô phỏng hai FIFO, sau đó thực thi **một chu kỳ tĩnh** `A B A B B C`. Có thể lưu thành `SdfScheduleDemo.java` và chạy với Java 11 trở lên.

```java
import java.util.ArrayDeque;
import java.util.Deque;

public final class SdfScheduleDemo {

    private static int fireA(Deque<Integer> ab, int next) {
        // Production rate trên cạnh A -> B: 3 token/firing.
        for (int i = 0; i < 3; i++) {
            ab.addLast(next++);
        }
        return next;
    }

    private static void fireB(Deque<Integer> ab, Deque<Integer> bc) {
        // Consumption rate từ A: 2; production rate sang C: 1.
        if (ab.size() < 2) {
            throw new IllegalStateException("B thiếu token");
        }
        int first = ab.removeFirst();
        int second = ab.removeFirst();
        bc.addLast(first + second);
    }

    private static int fireC(Deque<Integer> bc) {
        // Consumption rate từ B: 3; production rate đầu ra: 1.
        if (bc.size() < 3) {
            throw new IllegalStateException("C thiếu token");
        }
        return bc.removeFirst() + bc.removeFirst() + bc.removeFirst();
    }

    public static void main(String[] args) {
        Deque<Integer> ab = new ArrayDeque<>();
        Deque<Integer> bc = new ArrayDeque<>();

        int next = 1;
        int result = 0;
        int maxAB = 0;
        int maxBC = 0;

        // Repetition vector (A=2, B=3, C=1).
        // Đây là một lịch hợp lệ với hai FIFO ban đầu rỗng.
        String schedule = "ABABBC";

        for (char actor : schedule.toCharArray()) {
            switch (actor) {
                case 'A':
                    next = fireA(ab, next);
                    break;
                case 'B':
                    fireB(ab, bc);
                    break;
                case 'C':
                    result = fireC(bc);
                    break;
                default:
                    throw new IllegalArgumentException("Actor lạ: " + actor);
            }

            maxAB = Math.max(maxAB, ab.size());
            maxBC = Math.max(maxBC, bc.size());
        }

        if (!ab.isEmpty() || !bc.isEmpty()) {
            throw new IllegalStateException("Chu kỳ chưa cân bằng");
        }

        System.out.println("result=" + result);
        System.out.println("peak A->B=" + maxAB);
        System.out.println("peak B->C=" + maxBC);
    }
}
```

Kết quả dự kiến:

```text
result=21
peak A->B=4
peak B->C=3
```

Diễn giải dữ liệu: A tạo 1,2,3; B cộng 1+2 thành 3; A tạo 4,5,6; B cộng 3+4 thành 7 rồi cộng 5+6 thành 11; C cộng `3 + 7 + 11 = 21`. Hai FIFO kết thúc rỗng và có thể tiếp tục chu kỳ với sáu giá trị tiếp theo.

**Giới hạn cố ý của demo:** `ArrayDeque` là hàng đợi trong bộ nhớ, không có giới hạn sức chứa hay tín hiệu backpressure; chương trình chủ động chọn lịch và chạy **tuần tự**. Nó minh họa token accounting và static scheduling, không phải SDF runtime hoàn chỉnh, cũng không tự cung cấp lập lịch đa luồng, deadline, checkpoint hoặc fault tolerance. Nếu thay bằng hệ thống phân tán, phải thiết kế thêm trạng thái, giao nhận dữ liệu và cơ chế phục hồi.

## 7. Tốc độ cố định mang lại những lợi ích nào?

### 7.1. Có thể tính lịch trước khi chạy

Với rate đã biết, một công cụ phân tích có thể xây dựng **repetition vector**, từ đó tìm lịch hợp lệ trước khi nhận dữ liệu thật. Khi bố trí lịch tuần hoàn, runtime ít phải quyết định lại thứ tự phụ thuộc cho từng token.

Trong hệ thống xử lý tín hiệu, đây là ưu điểm đáng kể: khối lọc, biến đổi phổ, giải mã và bộ tiêu thụ dữ liệu thường có kích thước mẫu/khối được xác định trước. Một lịch tĩnh phù hợp giúp giảm chi phí điều phối không cần thiết.

### 7.2. Dễ dự đoán dung lượng buffer nội bộ

Khi đã có lịch và số initial tokens, ta có thể mô phỏng mức token trên từng FIFO và tính **peak occupancy**. Nếu các token có kích thước tối đa biết trước, ta tiếp tục ước tính giới hạn bộ nhớ.

Lưu ý: một FIFO cần 4 **token** không có nghĩa cần 4 **byte**. Một token có thể là ảnh, frame âm thanh hay object chứa dữ liệu thay đổi kích thước. Muốn bảo đảm dung lượng bộ nhớ, phải biết **kích thước tối đa theo byte** của token và overhead quản lý của runtime.

### 7.3. Phát hiện sai mô hình sớm hơn

Phương trình cân bằng giúp phát hiện các vòng rate không nhất quán trước khi chạy thật. Kiểm tra lịch và initial tokens giúp phát hiện một số deadlock có thể xảy ra. Các phân tích này đặc biệt có ích khi pipeline được sinh tự động hoặc triển khai lên hệ thống nhúng có bộ nhớ hạn chế.

### 7.4. Hỗ trợ tối ưu thứ tự, song song và ánh xạ tài nguyên

Các lịch `A B A B B C` và `A A B B B C` có cùng repetition vector nhưng yêu cầu buffer khác nhau. Với graph lớn, có thể tối ưu đồng thời theo mục tiêu bộ nhớ, số lần context switch, thời gian trễ và throughput, hoặc chia actor lên nhiều lõi.

**Lịch tĩnh không buộc thực thi tuần tự:** nếu hai actor có đủ input và không có xung đột tài nguyên, scheduler có thể chạy chúng đồng thời. Tuy nhiên, lựa chọn lịch song song phải bảo đảm không phá vỡ phụ thuộc dữ liệu và trật tự cần thiết trên FIFO.

## 8. SDF phù hợp và không phù hợp với kiểu dữ liệu nào?

| Loại bài toán | Mức phù hợp với SDF | Lý do |
| --- | --- | --- |
| Lọc âm thanh theo block cố định | **Cao** | Số mẫu vào/ra mỗi lần xử lý biết trước. |
| Chuyển đổi tốc độ mẫu có tỉ số cố định | **Cao** | Rate của các cổng có thể biểu diễn bằng các hằng số nguyên. |
| Chuỗi xử lý ảnh theo tile kích thước cố định | **Cao khi giữ kích thước token ổn định** | Có thể lập lịch và phân bổ FIFO trước; cần xem xét bộ nhớ cho từng tile. |
| Biến đổi hoặc nén tạo số output phụ thuộc nội dung | **Thấp hoặc cần mô hình mở rộng** | Số token tạo ra có thể thay đổi theo dữ liệu. |
| Filter sự kiện với kết quả đầu ra 0 hoặc 1 | **Không phải SDF thuần nếu dùng output biến thiên** | Production rate không còn cố định giữa các firing. |
| Join sự kiện theo khóa với thời gian đến không đoán trước | **Thường thấp** | Số bản ghi khớp và nhu cầu giữ state thay đổi theo dữ liệu. |
| ETL có số dòng sau transform thay đổi lớn | **Cần cân nhắc** | Pipeline vẫn là dataflow nhưng khó gán production rate cố định. |
| Đồ thị có vòng phản hồi và state xác định | **Có điều kiện** | Phải có initial tokens và lịch không deadlock. |
| Nhận sự kiện từ nhiều nguồn có burst thất thường | **Có điều kiện** | Token rate nội bộ có thể cố định nhưng cần giải quyết biến thiên ở ranh giới input. |

### 8.1. Ví dụ audio: chuyển đổi tốc độ mẫu

Giả sử một actor `DecimateBy2` mỗi lần **tiêu thụ 2 mẫu** và **xuất 1 mẫu** đã qua bộ lọc phù hợp. Một actor nguồn `Source` tạo **4 mẫu** mỗi firing, còn actor đích `Sink` lấy **2 mẫu** mỗi firing:

```mermaid
flowchart LR
    S["Source: xuất 4"] -->|"4 : 2"| D["DecimateBy2: lấy 2, xuất 1"]
    D -->|"1 : 2"| K["Sink: lấy 2"]
```

Phương trình:

\[
4q_S = 2q_D,\qquad 1q_D = 2q_K.
\]

Repetition vector nguyên dương nhỏ nhất là `(q_S,q_D,q_K)=(1,2,1)`. Lịch `S, D, D, K` tạo một chu kỳ cân bằng. Nhờ rate xác định, có thể biết bao nhiêu mẫu đến và đi trong một khối xử lý.

Nếu muốn kết luận về **48 kHz → 24 kHz**, phải thêm giả định về thời gian lấy mẫu và tần số firing thực tế. Các số 4, 2, 1 trên đồ thị chỉ phản ánh **số token mỗi lần fire**, chưa đủ để tuyên bố hai tần số vật lý.

### 8.2. Khi sản lượng đầu ra phụ thuộc nội dung

Giả sử một bộ tách câu nhận 1 đoạn văn nhưng có thể tạo ra 0, 1 hay 20 câu tùy nội dung. Bên ngoài, nếu mỗi câu được biểu diễn bằng **một token riêng**, production rate thay đổi, nên không còn thỏa SDF thuần. Có ba hướng:

1. Đóng gói **toàn bộ danh sách câu** trong đúng **một token** kiểu `List<Sentence>`; rate token luôn là 1, nhưng kích thước byte và thời gian xử lý nội bộ có thể biến thiên.
2. Sử dụng mô hình dataflow có rate động hoặc phụ thuộc tham số, nếu engine hỗ trợ.
3. Chia pipeline thành miền SDF cố định và một miền xử lý sự kiện động, ghép lại qua một ranh giới có hợp đồng dữ liệu, buffer và chính sách backpressure rõ.

Lựa chọn phụ thuộc khả năng dự báo kích thước dữ liệu, độ trễ và tính chất của engine. Không nên làm sai ngữ nghĩa bằng cách giả định “đầu ra lúc nào cũng bằng một token” chỉ vì muốn dùng lịch tĩnh.

## 9. Phân biệt SDF với các mô hình và API liên quan

| Mô hình/công cụ | Điều mô hình hóa | Khác biệt chính với SDF |
| --- | --- | --- |
| **SDF** | Đồ thị với rate sản xuất/tiêu thụ **cố định theo mỗi firing**. | Cho phép phân tích repetition vector và lịch tuần hoàn. |
| **CSDF (Cyclo-Static Dataflow)** | Rate có thể thay đổi theo các **pha cố định, lặp theo chu kỳ**. | Tổng thể dự đoán được nhưng rate từng firing có thể phụ thuộc pha. |
| **Dynamic Dataflow** | Rate/nhánh thực thi có thể phụ thuộc token hoặc trạng thái chạy. | Linh hoạt hơn nhưng khó lập lịch và dự báo buffer hoàn toàn tĩnh. |
| **Reactive Streams** | Giao thức publisher/subscriber, nhu cầu `request(n)` và tín hiệu kết thúc/lỗi. | Giải quyết backpressure và trao đổi luồng; không đòi rate cố định mỗi lần xử lý. |
| **CompletableFuture** | Phụ thuộc giữa các phép tính bất đồng bộ có một kết quả hoặc lỗi. | Hữu ích cho DAG tác vụ hữu hạn; không cung cấp riêng phép phân tích SDF hay FIFO streaming. |
| **Pipeline đồng bộ kiểu gọi hàm** | Thứ tự lệnh và kết quả đi qua lời gọi trực tiếp. | Có thể thực thi tuần tự mà không có giao thức token hay rate được khai báo. |

**CSDF** hữu ích khi một actor có các pha định kỳ, chẳng hạn lượt đầu xuất 2 token, lượt thứ hai xuất 3 token rồi lặp lại `2,3,2,3,...`. Đây không phải SDF cổ điển nếu xét riêng từng firing, nhưng tính tuần hoàn giúp phân tích ở cấp chu kỳ. Trái lại, actor xuất `0` hoặc `N` tùy dữ liệu thực tế không có chu kỳ rate cố định chỉ từ mã nguồn, trừ khi ràng buộc thêm.

Với **Reactive Streams**, bên nhận yêu cầu dữ liệu thông qua `request(n)` để bên phát không đưa vượt nhu cầu đã cam kết. SDF là mô hình **rate và lịch tính toán**; nó không tự quy định giao thức demand, cách hủy hay cơ chế quản lý bộ đệm vô hạn giữa các dịch vụ. Hai cách tiếp cận có thể bổ trợ nhau khi hiện thực pipeline streaming.

Trong Java, một actor `B` của bài học có thể dùng `Flow.Processor`/operator của một thư viện Reactive Streams để lấy dữ liệu và phát kết quả, nhưng thư viện **không tự nhận biết** rằng “B luôn lấy 2 và tạo 1” nếu ứng dụng không mô tả hoặc hiện thực quy tắc ấy. Tương tự, ghép `CompletableFuture.thenCombine` có quan hệ phụ thuộc, nhưng chưa đủ để kết luận có SDF và repetition vector.

## 10. Rate cố định có tự giải quyết backpressure hay không?

**Không.** Rate cố định giúp tính số lượng token sau mỗi firing và lượng buffer tối đa **trong một lịch tuần hoàn đã chọn**, nhưng không buộc hệ thống bên ngoài phải cung cấp hoặc nhận dữ liệu đúng tốc độ thực thi.

Giả sử một source phát **1.200 token/giây** từ thiết bị ngoài, còn toàn bộ pipeline xử lý bền vững tối đa **900 token/giây**. Nếu nguồn không thể giảm tốc, lượng dữ liệu tồn đọng bên ngoài hoặc ở ranh giới pipeline tăng xấp xỉ:

\[
\Delta Q(t)\approx (1200-900)t=300t\ \text{token}.
\]

Sau 60 giây, lượng tồn đọng tăng khoảng **18.000 token**, giả sử mức chênh lệch duy trì và chưa có cơ chế drop/chuyển hướng.

Các lựa chọn thực tế là:

- **Backpressure:** giảm tốc nguồn khi giao thức cho phép.
- **Bounded buffer + overflow policy:** xác định rõ chặn, bỏ mẫu, giữ mẫu mới nhất, hay fail khi đầy.
- **Durable queue:** lưu dữ liệu ở broker/đĩa nếu cần chịu các đợt tăng tải, đồng thời kiểm soát tốc độ tiêu thụ.
- **Tăng năng lực xử lý:** tối ưu critical path, batching hoặc parallelism nếu quan hệ phụ thuộc và trạng thái cho phép.
- **Thiết kế theo mục tiêu chất lượng:** với audio/video thời gian thực, đôi khi giảm chất lượng hoặc bỏ frame có kiểm soát tốt hơn kéo dài độ trễ vô hạn.

Một buffer ở giữa các actor SDF có thể được cấp phát trước theo lịch, nhưng **buffer ở biên hệ thống** vẫn cần tính tới tải không đều và các dịch vụ bên ngoài.

## 11. Thiết kế SDF có vòng lặp và yêu cầu thời gian

Một pipeline có phản hồi, chẳng hạn cập nhật trạng thái bộ lọc hoặc thuật toán lặp, có thể có chu trình trong đồ thị. Để mô hình thực thi được, phải xác định:

- **Token khởi tạo** ở cạnh nào, mang giá trị gì và đại diện cho trạng thái nào.
- **Rate** sản xuất và tiêu thụ trên từng cạnh trong cả vòng.
- **Lịch** mà không actor nào chờ token do chính chu trình chưa thể tạo ra.
- **Chính sách xử lý state và lỗi** khi cần khôi phục hoặc chạy lại.

Nếu hệ thống cần deadline cứng, việc có repetition vector và buffer hữu hạn mới giải quyết **phần cấu trúc dữ liệu**. Ta vẫn cần xét worst-case execution time của actor, thời gian giao tiếp, ưu tiên thực thi, tranh chấp CPU, jitter, dữ liệu đến muộn và deadline end-to-end.

Ví dụ, một actor theo hợp đồng `2 token vào, 1 token ra` có thể mất 1 ms với dữ liệu thường nhưng 100 ms ở một nhánh điều kiện phức tạp. Nó **vẫn đúng SDF về rate**, nhưng lịch không đủ để khẳng định hệ thống đạt 1.000 firing/giây.

## 12. Quy trình thiết kế và kiểm chứng một đồ thị SDF

### Bước 1 — Xác định đơn vị token và ranh giới actor

Một token là một mẫu, một khối 256 mẫu hay một frame? Đơn vị này ảnh hưởng trực tiếp đến rate và dung lượng bộ nhớ. Chọn hợp đồng rõ ràng về kiểu dữ liệu và kích thước tối đa của token nếu cần cam kết bộ nhớ.

### Bước 2 — Gán rate cho từng input/output port

Xác định số token actor tiêu thụ/sản xuất **mỗi firing**. Với operator có nhánh điều kiện, xác minh cardinality có thực sự cố định hay cần mô hình khác. Không ước đoán rate từ giá trị trung bình đo được khi thực tế output thay đổi.

### Bước 3 — Tìm repetition vector

Lập `p_e q_{\mathrm{src}}=c_e q_{\mathrm{dst}}` cho mọi cạnh. Tìm nghiệm nguyên dương nhỏ nhất. Nếu các phương trình mâu thuẫn, xem lại thiết kế rate hoặc ranh giới actor; không cố lập lịch cho một đồ thị rate không nhất quán.

### Bước 4 — Xác định initial tokens, lịch và peak buffer

Thử lập lịch chỉ cho actor đủ input và đủ chỗ output. Với đồ thị có vòng, xét token khởi tạo để tránh deadlock. Mô phỏng occupancy trên từng FIFO và kiểm tra nó trở lại mức ban đầu sau mỗi chu kỳ.

### Bước 5 — Đo thời gian và khả năng mở rộng

Đo thời gian mỗi firing, latency của pipeline, throughput thực tế, tranh chấp bộ nhớ và critical path. Xác định việc các actor chạy song song có giúp ích không, hoặc overhead lập lịch/truyền dữ liệu đã vượt lợi ích.

### Bước 6 — Thiết kế phần giao tiếp với thế giới bên ngoài

Xác định nguồn có thể giảm tốc không, sink có thể nhận bao nhiêu, buffer nào được phép đầy, khi lỗi có retry hay mất dữ liệu, và làm sao giám sát backlog. Nếu chạy phân tán, bổ sung vấn đề partition, checkpoint, fault recovery và đảm bảo side effect.

## 13. Bài tập tự kiểm tra

**Bài toán:** có ba actor `Source`, `Transform` và `Sink`:

- `Source` mỗi lần fire tạo **4 token**.
- `Transform` mỗi lần fire lấy **2 token** từ Source và tạo **3 token** cho Sink.
- `Sink` mỗi lần fire lấy **3 token**.
- Ban đầu cả hai FIFO đều rỗng.

Hãy tìm repetition vector nguyên dương nhỏ nhất, một lịch tĩnh hợp lệ, đỉnh số token trên mỗi FIFO trong lịch đó và giải thích tại sao số token sau chu kỳ không tăng.

**Lời giải gợi ý:**

Trên cạnh `Source → Transform`:

\[
4q_S=2q_T \ \Rightarrow\ q_T=2q_S.
\]

Trên cạnh `Transform → Sink`:

\[
3q_T=3q_K \ \Rightarrow\ q_K=q_T.
\]

Vậy **repetition vector nhỏ nhất** là:

\[
\boxed{(q_S,q_T,q_K)=(1,2,2).}
\]

Một lịch hợp lệ: `Source → Transform → Sink → Transform → Sink`. Sau khi Source chạy, FIFO thứ nhất có 4 token; sau Transform thứ nhất còn 2 token ở FIFO thứ nhất và có 3 ở FIFO thứ hai; Sink lấy 3; Transform thứ hai tiêu thụ 2 còn lại và tạo 3; Sink lấy 3. Đỉnh occupancy tương ứng là **4 token và 3 token**. Cả hai FIFO lại rỗng cuối chu kỳ.

**Câu hỏi mở rộng:** nếu `Transform` đôi khi chỉ tạo **1 token** thay vì 3, công thức repetition vector ở trên còn áp dụng như cũ không? Nếu actor có giá trị output thay đổi theo nội dung, hãy cân nhắc mô hình dataflow động hoặc thay đổi hợp đồng token để vẫn giữ số token cố định.

## 14. Ghi nhớ

**SDF dùng tốc độ cố định theo số token trong mỗi lần firing để biến đồ thị dataflow thành một mô hình có thể phân tích trước khi thực thi.** Phương trình cân bằng giúp tìm **repetition vector**; kiểm tra điều kiện token và initial tokens giúp xác lập **lịch hợp lệ**; mô phỏng lịch giúp tính **dung lượng buffer**. Những thuộc tính đó rất hữu ích với pipeline có kích thước dữ liệu đều và quan hệ xử lý xác định.

**Rate cố định không đồng nghĩa tốc độ thời gian thực cố định**, không tự bảo đảm deadlock-free khi có vòng, và không thay thế cơ chế backpressure, fault tolerance hoặc kiểm soát nguồn bên ngoài. Khi output thay đổi theo dữ liệu, nên lựa chọn một mô hình dataflow linh hoạt hơn hoặc thiết kế lại đơn vị token và ranh giới actor để giữ đúng hợp đồng SDF.
