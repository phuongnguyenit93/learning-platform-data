# Điều kiện cân bằng và giới hạn của việc chỉ kiểm tra cân bằng

## 1. Cân bằng token là điều kiện nền tảng, chưa phải bằng chứng hệ thống chạy được

Trong **Synchronous Dataflow (SDF)**, mỗi actor có số token tiêu thụ và sản xuất cố định trên từng cổng trong mỗi lần kích hoạt (*firing*). Nhờ các tốc độ này, ta có thể lập phương trình cân bằng cho từng cạnh và tìm **repetition vector**: số lần mỗi actor cần chạy trong một chu kỳ xử lý để lượng token trên mọi cạnh trở về mức ban đầu.

Điều kiện cân bằng rất quan trọng. Nếu tổng số token được tạo ra khác tổng số token bị lấy đi trên một cạnh sau chu kỳ, hàng đợi trên cạnh đó sẽ tăng hoặc giảm qua mỗi vòng. Khi chạy lâu dài, hệ thống có thể tích lũy dữ liệu không giới hạn hoặc cạn dữ liệu để tiếp tục hoạt động.

Tuy nhiên, một đồ thị có nghiệm cân bằng **chưa chắc có lịch firing hợp lệ**. Các phương trình chỉ đếm tổng số token theo cả chu kỳ; chúng không cho biết actor nào có đủ đầu vào ở từng thời điểm, có deadlock hay không, buffer có đủ chỗ hay không, hoặc thời gian thực thi có đáp ứng deadline hay không.

Bài này đi từ phương trình cân bằng tới việc kiểm tra một lịch cụ thể. Ta sẽ phân biệt:

- **Consistency (tính nhất quán về rate):** tồn tại repetition vector nguyên dương thỏa mọi phương trình cân bằng.
- **Schedule feasibility (tính khả thi của lịch):** có thứ tự firing mà tại mỗi bước actor có đủ token đầu vào và không vi phạm giới hạn buffer.
- **Liveness (khả năng tiếp tục tiến triển):** từ marking đang xét còn có firing hợp lệ; kiểm tra deadlock-free cần xem hệ có thể đi vào marking không còn firing hợp lệ trước khi hoàn tất chu kỳ hay không.
- **Boundedness (tính hữu hạn của buffer):** lượng token tồn đọng có thể được giữ trong giới hạn tài nguyên đã chọn.
- **Performance/schedulability:** lịch có đáp ứng thông lượng, độ trễ và deadline trong môi trường chạy thật hay không.

Đây là các câu hỏi khác nhau. Một kiểm tra cân bằng chỉ trả lời câu hỏi đầu tiên.

## 2. Mô hình toán học của một cạnh SDF

Xét cạnh có hướng `e = (u, v)` từ actor `u` sang actor `v`:

- `p_e`: số token mà `u` tạo ra trên cạnh `e` trong mỗi lần fire.
- `c_e`: số token mà `v` lấy từ cạnh `e` trong mỗi lần fire.
- `d_e`: số token ban đầu có sẵn trên cạnh trước khi lịch bắt đầu (*initial tokens* hoặc *delay*).
- `m_e(t)`: số token đang có trên cạnh tại thời điểm sau `t` lần firing.

Trong SDF cổ điển, `p_e` và `c_e` là các số nguyên không âm được khai báo trước và không thay đổi theo giá trị token. Với cạnh dữ liệu thông thường, production/consumption rate thường là số nguyên dương.

Khi actor `u` fire, số token trên cạnh tăng `p_e`. Khi actor `v` fire, số token giảm `c_e`. Nếu trong một lịch, actor `u` đã chạy `n_u` lần và actor `v` đã chạy `n_v` lần, marking của cạnh là:

\[
m_e = d_e + p_e n_u - c_e n_v.
\]

Nếu một chu kỳ có repetition vector `q`, ta muốn sau chu kỳ mọi cạnh trở lại đúng số token ban đầu:

\[
d_e + p_e q_u - c_e q_v = d_e.
\]

Khử `d_e` ở hai vế, ta thu được **phương trình cân bằng**:

\[
\boxed{p_e q_u = c_e q_v.}
\]

Điều này giải thích vì sao initial tokens ảnh hưởng khả năng bắt đầu chạy nhưng **không thay đổi tỉ lệ cân bằng dài hạn**. Chúng quyết định marking ban đầu, còn phương trình cân bằng quyết định tổng sản xuất và tiêu thụ trong một chu kỳ.

## 3. Repetition vector và topology matrix

Với mỗi actor `i`, `q_i` là số lần actor đó fire trong một lần lặp đồ thị. Một repetition vector hợp lệ phải có:

\[
q_i \in \mathbb{Z}_{>0}
\]

cho mọi actor thuộc đồ thị cần thực thi. Ta lập một phương trình cho từng cạnh:

\[
p_e q_{\operatorname{src}(e)}
-c_e q_{\operatorname{dst}(e)}=0.
\]

Gộp các phương trình thành hệ ma trận:

\[
\boxed{\Gamma q = 0}
\]

Trong đó `\Gamma` là **topology matrix**: mỗi hàng ứng với một cạnh; cột actor nguồn mang hệ số `+p_e`, cột actor đích mang hệ số `-c_e`, các cột khác bằng 0. `q` là vector số lần firing.

### Ví dụ: một pipeline ba actor

Giả sử:

- Source `S` tạo 2 token sang Transform `T`.
- Transform `T` lấy 3 token từ S và tạo 1 token sang Sink `K`.
- Sink `K` lấy 2 token từ T.

```mermaid
flowchart LR
    S["Source<br/>produce 2"] -->|"consume 3"| T["Transform<br/>produce 1"]
    T -->|"consume 2"| K["Sink"]
```

Hai phương trình:

\[
\begin{aligned}
2q_S &= 3q_T,\\
q_T &= 2q_K.
\end{aligned}
\]

Từ phương trình thứ hai, `q_T=2q_K`. Thay vào phương trình thứ nhất:

\[
2q_S=6q_K
\quad\Rightarrow\quad
q_S=3q_K.
\]

Nghiệm nguyên dương nhỏ nhất là:

\[
\boxed{q=(q_S,q_T,q_K)=(3,2,1).}
\]

Trong một chu kỳ, Source fire 3 lần, Transform fire 2 lần và Sink fire 1 lần. Tổng token trên cạnh S→T là `3 × 2 = 6` được tạo ra và `2 × 3 = 6` được tiêu thụ. Trên cạnh T→K, `2 × 1 = 2` token được tạo và `1 × 2 = 2` token được lấy đi.

Topology matrix của ví dụ:

\[
\Gamma =
\begin{bmatrix}
2 & -3 & 0\\
0 & 1 & -2
\end{bmatrix},
\qquad
\Gamma
\begin{bmatrix}
3\\2\\1
\end{bmatrix}
=
\begin{bmatrix}
0\\0
\end{bmatrix}.
\]

### 3.1. Vì sao chọn nghiệm nguyên dương nhỏ nhất?

Nếu `q=(3,2,1)` là repetition vector, thì `(6,4,2)` hoặc `(9,6,3)` cũng cân bằng. Chúng chỉ mô tả hai hoặc ba chu kỳ cơ bản ghép lại. Thông thường ta chia các thành phần cho ước chung lớn nhất để có vector nguyên dương nhỏ nhất, giúp lịch tuần hoàn gọn và dễ kiểm tra.

Nếu hệ phương trình chỉ có nghiệm với một thành phần bằng 0 hoặc âm, nghiệm đó không mô tả một chu kỳ trong đó mọi actor đều fire số lần dương. Ta cần một **positive integer solution**.

### 3.2. Đồ thị không liên thông có thể có nhiều tỉ lệ repetition vector

Nếu đồ thị gồm nhiều thành phần liên thông độc lập, phương trình của thành phần này không ràng buộc tỉ lệ firing của thành phần kia. Mỗi thành phần có thể được nhân với một hệ số riêng; do đó vector toàn cục không được xác định duy nhất tới một hệ số nhân chung. Ta có thể chọn vector tối thiểu cho từng thành phần rồi ghép lại, hoặc quy định thêm tỉ lệ giữa các chu kỳ nếu ứng dụng cần đồng bộ chúng.

Với một thành phần liên thông có các rate dương và các phương trình nhất quán, tỉ lệ firing giữa các actor thường được xác định tới một hệ số nhân chung. Việc chọn hệ số nguyên tối thiểu là bước chuẩn hóa, không phải thông tin về thời điểm hoặc tốc độ theo giây.

## 4. Kiểm tra consistency: có tồn tại nghiệm dương hay không?

Một đồ thị SDF **consistent về rate** nếu hệ `\Gamma q=0` có nghiệm nguyên dương cho các actor cần tham gia chu kỳ. Nếu không tồn tại nghiệm dương, không có repetition vector để đưa mọi cạnh về đúng lượng token ban đầu sau một chu kỳ gồm các actor đó.

### 4.1. Ví dụ hệ phương trình không nhất quán

Xét vòng hai actor:

```text
A -- produce 2 / consume 3 --> B
B -- produce 2 / consume 1 --> A
```

Phương trình cân bằng:

\[
\begin{aligned}
2q_A &= 3q_B,\\
2q_B &= q_A.
\end{aligned}
\]

Phương trình thứ hai cho `q_A=2q_B`. Thay vào phương trình thứ nhất:

\[
2(2q_B)=3q_B
\quad\Rightarrow\quad
4q_B=3q_B
\quad\Rightarrow\quad
q_B=0.
\]

Nghiệm duy nhất là nghiệm không, không có nghiệm dương. Do đó đồ thị **inconsistent**. Thêm initial tokens có thể giúp một actor bắt đầu chạy, nhưng không sửa được tỉ lệ sản xuất/tiêu thụ mâu thuẫn sau mỗi chu kỳ.

### 4.2. Kiểm tra theo chu trình

Trong một chu trình actor, tỉ lệ firing suy ra khi đi theo các cạnh phải quay lại đúng tỉ lệ ban đầu. Nếu nhân các tỉ lệ `q_v/q_u = p_e/c_e` quanh một chu trình mà kết quả khác 1, hệ không thể có nghiệm dương.

Ví dụ ở trên:

\[
\frac{q_B}{q_A}=\frac{2}{3},
\qquad
\frac{q_A}{q_B}=\frac{2}{1}.
\]

Tích hai tỉ lệ là `4/3`, không phải 1. Đó là dấu hiệu rate không nhất quán.

Đối với đồ thị lớn, giải hệ tuyến tính hoặc lan truyền các tỉ lệ qua graph giúp tìm mâu thuẫn. Sau khi tìm được nghiệm hữu tỉ, cần quy đồng và chuẩn hóa thành vector nguyên dương, đồng thời kiểm tra lại từng phương trình bằng số nguyên để tránh sai số dấu phẩy động.

## 5. Có repetition vector vẫn có thể deadlock

Phương trình cân bằng chỉ đếm token **sau cả chu kỳ**. Một lịch thực thi còn phải bảo đảm actor có đủ token **trước mỗi firing**.

Xét vòng hai actor:

```mermaid
flowchart LR
    A["Actor A<br/>consume 1, produce 1"] -->|"1 token/firing"| B["Actor B<br/>consume 1, produce 1"]
    B -->|"1 token/firing<br/>initial = 0"| A
```

Trên mỗi cạnh, production rate và consumption rate đều bằng 1. Vì vậy:

\[
q_A=q_B
\quad\Rightarrow\quad
\boxed{q=(1,1)}
\]

là repetition vector nguyên dương nhỏ nhất.

Nhưng giả sử **cả hai cạnh ban đầu đều không có token**:

- A cần một token từ B để fire, nhưng cạnh B→A đang rỗng.
- B cần một token từ A để fire, nhưng cạnh A→B đang rỗng.
- Không actor nào đủ điều kiện bắt đầu.

Đồ thị cân bằng nhưng **deadlock ngay từ marking ban đầu**.

### 5.1. Initial token có thể mở đường cho chu kỳ

Nếu đặt một initial token trên cạnh B→A, A có thể fire trước:

1. A lấy token ban đầu từ B→A và tạo một token trên A→B.
2. B lấy token từ A→B và tạo một token mới trên B→A.
3. Marking quay về trạng thái có một token trên B→A; lịch `A, B` có thể lặp lại.

Initial token trong vòng phản hồi thường được gọi là **delay**. Nó có thể biểu diễn giá trị trạng thái ban đầu hoặc dữ liệu từ chu kỳ trước. Vị trí và số lượng delay ảnh hưởng khả năng khởi động cũng như độ trễ của graph.

**Kết luận:** balance equations không chứng minh đồ thị live. Muốn kiểm tra deadlock, phải xét marking ban đầu và một chuỗi firing khả thi.

## 6. Lịch firing phải thỏa điều kiện ở mọi tiền tố

Với cạnh `e=(u,v)`, sau một tiền tố của lịch, nếu `n_u` và `n_v` là số lần hai actor đã fire thì:

\[
m_e=d_e+p_e n_u-c_e n_v.
\]

Để actor đích `v` fire tiếp, cần:

\[
m_e \ge c_e
\]

trên **mọi input edge** của actor đó. Nếu actor có nhiều cổng đầu vào, tất cả cổng phải đủ token trong cùng thời điểm.

Một lịch tuần hoàn phải thỏa hai điều kiện:

1. **Điều kiện cuối chu kỳ:** số lần firing bằng repetition vector, làm mọi cạnh trở về marking ban đầu.
2. **Điều kiện từng bước:** trước mỗi firing, mọi input đủ token; sau firing, không vi phạm các giới hạn buffer và ràng buộc runtime.

### Ví dụ lịch cho pipeline S→T→K

Với `q=(3,2,1)`, một lịch hợp lệ khi buffer không giới hạn là:

```text
S -> S -> T -> S -> T -> K
```

Bảng token:

| Bước | Actor vừa fire | FIFO S→T | FIFO T→K | Diễn giải |
| ---: | --- | ---: | ---: | --- |
| 0 | Chưa chạy | 0 | 0 | Marking ban đầu. |
| 1 | S | 2 | 0 | S tạo 2 token. |
| 2 | S | 4 | 0 | S tạo thêm 2; T đã có đủ 3. |
| 3 | T | 1 | 1 | T lấy 3, tạo 1. |
| 4 | S | 3 | 1 | S tạo thêm 2. |
| 5 | T | 0 | 2 | T lấy 3, tạo thêm 1. |
| 6 | K | 0 | 0 | K lấy 2; chu kỳ kết thúc. |

Mọi actor đều chạy đủ số lần trong vector `(3,2,1)` và hai FIFO kết thúc với 0 token như lúc đầu. Lịch này chứng minh **tồn tại một thứ tự firing hợp lệ** cho marking rỗng và buffer đủ lớn.

Một thứ tự khác như `T, S, S, ...` không hợp lệ ở bước đầu vì T cần 3 token trong khi FIFO S→T đang rỗng. Có repetition vector không có nghĩa mọi hoán vị của nó đều chạy được.

## 7. Buffer capacity là ràng buộc bổ sung

Giả sử cạnh `e` có sức chứa tối đa `B_e` token. Khi actor fire, cần xét cả lượng token sau khi tiêu thụ input và sản xuất output. Với cạnh từ actor `u` đến actor `v`, marking sau một firing liên quan là:

\[
m'_e=m_e+p_e-c_e
\]

nếu cùng một firing vừa tiêu thụ vừa sản xuất trên chính cạnh đó; với actor không liên quan đến cạnh, lượng token giữ nguyên. Đối với một firing cụ thể, phải kiểm tra marking mới không âm và không vượt sức chứa.

Trong ví dụ S→T→K:

- S tạo 2 token mỗi lần fire.
- T chỉ chạy khi có ít nhất 3 token.
- Lịch cần tích lũy 4 token ở FIFO S→T trước lần fire thứ hai của S.

Nếu FIFO S→T chỉ có sức chứa 3 token, sau lần fire đầu nó chứa 2. T chưa thể chạy vì cần 3; S cũng không thể fire lần nữa vì sẽ tạo tổng 4, vượt capacity. Hệ thống rơi vào **deadlock do giới hạn buffer**, dù repetition vector và lịch với buffer không giới hạn đều tồn tại.

Với lịch `S S T S T K`, đỉnh occupancy là:

- FIFO S→T: **4 token**.
- FIFO T→K: **2 token**.

Do đó, lịch này cần capacity ít nhất 4 và 2 tương ứng. Nếu thay đổi thứ tự firing hoặc cách triển khai, peak occupancy có thể khác; phải tính theo lịch thực tế được chọn.

### 7.1. Cách tính peak buffer từ một lịch

Với mỗi cạnh:

1. Khởi tạo bộ đếm bằng `d_e`.
2. Duyệt từng firing trong lịch.
3. Trước khi actor chạy, kiểm tra số token trên tất cả input của nó đủ để tiêu thụ.
4. Cập nhật bộ đếm cho các cạnh vào và ra.
5. Ghi nhận giá trị lớn nhất của từng cạnh.
6. Kiểm tra mọi bộ đếm không âm và không vượt capacity; cuối chu kỳ phải trở lại `d_e`.

Giá trị lớn nhất thu được là **peak occupancy của lịch đó**. Đây là cận dung lượng cho lịch đã kiểm tra, không nhất thiết là cận tối ưu của mọi lịch có thể có.

### 7.2. Số token không tự cho biết số byte

Một buffer chứa 4 token có thể rất nhỏ nếu mỗi token là số nguyên, nhưng có thể chiếm nhiều GiB nếu mỗi token là một frame lớn. Nếu kích thước token thay đổi, capacity tính theo **số token** chưa đủ để cam kết giới hạn bộ nhớ theo byte. Cần đo hoặc đặt giới hạn kích thước payload và tính thêm overhead của runtime.

## 8. Ví dụ Java 17: kiểm tra một lịch SDF bằng token accounting

Ví dụ sau mô phỏng pipeline:

```mermaid
flowchart LR
    S["S: produce 2"] -->|"T consumes 3"| T["T: produce 1"]
    T -->|"K consumes 2"| K["K"]
```

Chương trình kiểm tra:

- Repetition vector dự kiến là `(3,2,1)`.
- Lịch `SSTSTK` có đủ token ở mỗi firing.
- Hai FIFO quay lại 0 sau chu kỳ.
- Peak occupancy được tính và đối chiếu với capacity.

Mã **Java 17+**, lưu thành `SdfBalanceScheduleCheck.java`:

```java
public final class SdfBalanceScheduleCheck {
    private static final int CAPACITY_ST = 4;
    private static final int CAPACITY_TK = 2;

    public static void main(String[] args) {
        int st = 0; // FIFO Source -> Transform
        int tk = 0; // FIFO Transform -> Sink

        int countS = 0;
        int countT = 0;
        int countK = 0;
        int peakST = 0;
        int peakTK = 0;

        // Một lịch tĩnh hợp lệ cho q = (3, 2, 1).
        String schedule = "SSTSTK";

        for (char actor : schedule.toCharArray()) {
            switch (actor) {
                case 'S' -> {
                    if (st + 2 > CAPACITY_ST) {
                        throw new IllegalStateException(
                                "S->T buffer capacity exceeded");
                    }
                    st += 2;
                    countS++;
                }
                case 'T' -> {
                    if (st < 3) {
                        throw new IllegalStateException(
                                "Transform lacks input tokens");
                    }
                    if (tk + 1 > CAPACITY_TK) {
                        throw new IllegalStateException(
                                "T->K buffer capacity exceeded");
                    }
                    st -= 3;
                    tk += 1;
                    countT++;
                }
                case 'K' -> {
                    if (tk < 2) {
                        throw new IllegalStateException(
                                "Sink lacks input tokens");
                    }
                    tk -= 2;
                    countK++;
                }
                default -> throw new IllegalArgumentException(
                        "Unknown actor: " + actor);
            }

            peakST = Math.max(peakST, st);
            peakTK = Math.max(peakTK, tk);
            System.out.printf(
                    "%c: S->T=%d, T->K=%d%n", actor, st, tk);
        }

        if (countS != 3 || countT != 2 || countK != 1) {
            throw new IllegalStateException(
                    "Firing counts do not match repetition vector");
        }
        if (st != 0 || tk != 0) {
            throw new IllegalStateException(
                    "Cycle did not return to initial marking");
        }

        System.out.println("repetition=(3,2,1)");
        System.out.println("peak S->T=" + peakST);
        System.out.println("peak T->K=" + peakTK);
        System.out.println("schedule=FEASIBLE");
    }
}
```

Kết quả chính:

```text
repetition=(3,2,1)
peak S->T=4
peak T->K=2
schedule=FEASIBLE
```

Nếu đổi `CAPACITY_ST` từ 4 xuống 3, lần fire thứ hai của S sẽ bị chặn: T chỉ có 2 token nên chưa đủ điều kiện chạy, trong khi S không thể tạo thêm 2 token vì vượt capacity. Đây là minh họa cho việc **buffer capacity có thể làm một lịch mất tính khả thi** dù balance equations không đổi.

Ví dụ chỉ mô phỏng số lượng token và một lịch đã biết. Nó không phải bộ giải lịch tổng quát, không tìm kiếm mọi thứ tự firing, không mô hình hóa giá trị token, thời gian actor hay nhiều thread.

## 9. Các thuộc tính mà phương trình cân bằng không kiểm tra

| Thuộc tính | Balance equations trả lời được? | Kiểm tra bổ sung |
| --- | --- | --- |
| Tỉ lệ số lần firing giữa các actor | **Có** | Giải `\Gamma q=0` và tìm nghiệm nguyên dương. |
| Tổng sản xuất bằng tổng tiêu thụ sau chu kỳ | **Có** | Thay repetition vector vào từng cạnh. |
| Actor nào có thể fire đầu tiên | **Không** | Xét initial marking và điều kiện đủ input. |
| Có deadlock trong quá trình lập lịch | **Không** | Tìm/kiểm chứng firing sequence và marking ở từng bước. |
| Buffer hữu hạn có đủ chỗ không | **Không** | Mô phỏng occupancy và kiểm tra capacity. |
| Có đạt throughput/deadline không | **Không** | Phân tích thời gian thực thi, tài nguyên, communication và scheduler. |
| Token có giá trị hợp lệ không | **Không** | Kiểm tra logic actor, schema và invariant dữ liệu. |
| Chạy lại sau lỗi có tạo side effect trùng không | **Không** | Thiết kế retry, checkpoint, transaction và idempotency. |
| Bộ nhớ theo byte có giới hạn không | **Không** | Xét kích thước token, buffer overhead và dữ liệu trung gian. |

### 9.1. Rate cố định không có nghĩa thời gian thực thi cố định

Một actor có thể luôn tiêu thụ 3 token và tạo 2 token nhưng thời gian chạy phụ thuộc dữ liệu, cache miss, I/O hoặc tranh chấp CPU. Repetition vector chỉ cho biết số lần actor fire trong một chu kỳ, không cho biết một chu kỳ kéo dài bao nhiêu mili giây.

Nếu cần deadline, phải biết hoặc ước lượng thời gian thực thi từng actor, chi phí truyền dữ liệu, độ trễ đồng bộ và tài nguyên khả dụng. Với thời gian thực cứng, thường phải xét worst-case execution time (WCET), jitter, ưu tiên và lịch trên từng lõi.

### 9.2. SDF không tự kiểm tra giá trị và invariant nghiệp vụ

Rate có thể cân bằng trong khi actor vẫn tạo dữ liệu sai. Ví dụ, mỗi lần Transform lấy 3 token và tạo 1 token, nhưng tổng đầu vào có thể chứa đơn hàng của hai khách hàng khác nhau. Phương trình cân bằng không biết liệu các token có cùng key, đúng thứ tự hay cùng phiên giao dịch không.

Nếu logic yêu cầu ghép theo khóa, cửa sổ thời gian hoặc thứ tự nghiệp vụ, các điều kiện đó phải được mô hình hóa bằng cấu trúc dữ liệu/state và được kiểm thử riêng. **Cân bằng số lượng không đồng nghĩa tương thích ngữ nghĩa của dữ liệu.**

### 9.3. Nhánh phụ thuộc dữ liệu có thể phá giả định SDF

Nếu actor đôi khi phát 0 token, đôi khi phát 5 token tùy giá trị đầu vào, production rate không còn cố định trong mỗi firing. Khi đó hệ không phải SDF cổ điển theo hợp đồng đã khai báo. Có thể dùng CSDF nếu rate thay đổi theo chu kỳ pha đã biết, hoặc mô hình dynamic dataflow nếu rate thực sự phụ thuộc dữ liệu.

Một cách khác là giữ số token cố định bằng cách đóng gói trạng thái “không có kết quả” vào một token kiểu `Optional<T>`. Cách này giữ rate token, nhưng kích thước payload, thời gian xử lý và ý nghĩa của absence vẫn phải được quản lý.

## 10. Quy trình kiểm chứng một đồ thị SDF

### Bước 1 — Xác định actor, cạnh và rate

Liệt kê mọi actor, input/output port và số token sản xuất/tiêu thụ trong **mỗi firing**. Đừng suy rate từ throughput trung bình quan sát được. Kiểm tra xem có nhánh nào thay đổi cardinality theo giá trị token hay không.

### Bước 2 — Lập hệ phương trình cân bằng

Với mỗi cạnh, viết `p_e q_u = c_e q_v`. Có thể dựng topology matrix `\Gamma` và giải `\Gamma q=0`. Kiểm tra nghiệm có tồn tại, có dương và có thể quy đổi thành vector nguyên dương không.

### Bước 3 — Chuẩn hóa repetition vector

Chia các thành phần cho ước chung lớn nhất để có vector tối thiểu trong từng thành phần liên thông. Nếu graph không liên thông, xác định có cần đồng bộ chu kỳ giữa các thành phần hay không.

### Bước 4 — Khai báo initial tokens

Với từng cạnh, ghi số token ban đầu và ý nghĩa của chúng. Đối với chu trình feedback, kiểm tra delay có đủ để mở đầu lịch và có biểu diễn đúng trạng thái khởi tạo hay không.

### Bước 5 — Tìm lịch firing khả thi

Chọn actor chỉ khi tất cả input đủ token. Fire theo lịch cho đến khi mỗi actor đạt số lần trong repetition vector. Nếu không còn actor nào có thể fire mà vector chưa hoàn thành, lịch hiện tại bị kẹt; cần phân tích marking, initial tokens và lựa chọn thứ tự khác.

### Bước 6 — Kiểm tra capacity

Đặt capacity cho từng FIFO, mô phỏng occupancy ở mọi bước và ghi peak. Nếu một bước vượt giới hạn, điều chỉnh lịch hoặc thiết kế buffer/graph; không kết luận đồ thị deadlock-free chỉ từ phương trình cân bằng.

### Bước 7 — Kiểm tra thời gian và ngữ nghĩa dữ liệu

Đo hoặc phân tích execution time, communication, throughput, latency, giá trị token, ordering, state, lỗi và retry. Chạy thử với tải và dữ liệu biên gần với môi trường triển khai.

### Bước 8 — Kiểm tra khi cấu hình thay đổi

Nếu thay rate, số partition, buffer capacity hoặc initial tokens, repetition vector và lịch có thể thay đổi. Cần chạy lại phân tích thay vì tái sử dụng kết luận cũ.

## 11. Những hiểu nhầm thường gặp

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| Có repetition vector thì chắc chắn chạy được. | Có thể không actor nào đủ input ở marking ban đầu. | Còn phải tìm lịch khả thi và kiểm tra deadlock. |
| Tổng token cuối chu kỳ bằng đầu chu kỳ thì mọi bước đều hợp lệ. | Một tiền tố có thể tiêu thụ token chưa tồn tại. | Mỗi firing phải kiểm tra input trước khi chạy. |
| Thêm initial token sửa được mọi lỗi cân bằng. | Initial token không đổi tổng production/consumption của chu kỳ. | Nó ảnh hưởng marking và khả năng khởi động, không sửa rate mâu thuẫn. |
| Buffer càng lớn càng chứng minh hệ đúng. | Buffer lớn không sửa sai ngữ nghĩa, rate không nhất quán hay lỗi dữ liệu. | Capacity là ràng buộc tài nguyên riêng. |
| Một lịch hợp lệ chứng minh mọi lịch đều hợp lệ. | Thứ tự firing khác nhau có thể cần peak buffer khác nhau hoặc bị chặn. | Kiểm tra chính lịch triển khai. |
| Rate cố định nghĩa là latency cố định. | Thời gian actor và truyền dữ liệu vẫn biến động. | Phân tích thời gian và tài nguyên riêng. |
| Cân bằng token chứng minh các giá trị ghép đúng. | Phương trình không xét key, timestamp hay nội dung token. | Kiểm tra invariant dữ liệu ở cấp ứng dụng. |

## 12. Bài tập tự đánh giá

**Bài A — Tìm repetition vector.** Một actor A tạo 4 token sang B; B lấy 6 token và tạo 3 token sang C; C lấy 2 token. Hãy tìm vector nguyên dương nhỏ nhất.

**Gợi ý:** `4q_A=6q_B` và `3q_B=2q_C`. Từ đó suy ra `q_A:q_B:q_C=3:2:3`.

**Bài B — Balance hay deadlock?** Hai actor A và B đều lấy 1 token từ actor trước và tạo 1 token sang actor sau theo một vòng. Cả hai cạnh ban đầu rỗng. Hệ có repetition vector không? Có actor nào fire được không?

**Gợi ý:** Có `q=(1,1)`, nhưng cả hai actor đều thiếu input nên deadlock. Đặt một initial token trên một cạnh có thể cho phép bắt đầu lịch `A,B`.

**Bài C — Capacity.** Source tạo 2 token mỗi firing; Transform lấy 3 token; repetition vector yêu cầu Source fire 3 lần và Transform fire 2 lần. Buffer ban đầu rỗng. Capacity 3 có đủ cho lịch tuần hoàn không?

**Gợi ý:** Sau lần Source fire đầu, buffer có 2; Transform chưa thể chạy. Lần Source fire thứ hai cần thêm 2, tạo tổng 4. Capacity 3 chặn Source, trong khi Transform vẫn thiếu token. Lịch cần capacity ít nhất 4 cho cạnh này.

**Bài D — Rate không cố định.** Actor Filter nhận 1 token và phát 0 hoặc 1 token tùy điều kiện. Có thể dùng phương trình SDF cố định như thể Filter luôn phát 1 token không?

**Gợi ý:** Không nếu output là một token riêng cho mỗi phần tử được giữ. Cần mô hình dynamic dataflow hoặc đóng gói kết quả/absence trong một token có rate cố định và khai báo rõ ngữ nghĩa.

**Bài E — Deadline.** Mọi phương trình cân bằng đều đúng và lịch firing hợp lệ, nhưng actor xử lý ảnh đôi khi mất 80 ms thay vì 10 ms. Điều gì còn phải kiểm tra?

**Gợi ý:** Throughput, latency, WCET nếu cần deadline cứng, scheduling, CPU/GPU contention, communication và buffer khi tốc độ xử lý giảm.

## 13. Ghi nhớ

**Phương trình cân bằng chứng minh sự tương thích về số lượng token trong một chu kỳ**, và repetition vector cho biết số lần mỗi actor phải fire. Đó là bước đầu để phân tích SDF, nhưng không chứng minh rằng có thể bắt đầu, có lịch hợp lệ, không deadlock hoặc chạy trong buffer capacity đã chọn.

Muốn đánh giá một đồ thị SDF đầy đủ, hãy lần lượt kiểm tra **consistency → initial marking → firing schedule → buffer occupancy → timing và semantics**. Cần giữ riêng các kết luận này: một graph có thể cân bằng nhưng deadlock; có lịch với buffer không giới hạn nhưng không chạy được với capacity nhỏ; hoặc chạy đúng về token nhưng vẫn trễ deadline hay xử lý sai giá trị nghiệp vụ.
