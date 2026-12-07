# Khả năng thực thi, bế tắc và kiểm tra trạng thái ban đầu

## 1. Vì sao một đồ thị SDF có thể vẫn không chạy được?

Trong **Synchronous Dataflow (SDF)**, chương trình được mô tả bằng các actor (nút xử lý), các FIFO channel (kênh dữ liệu) và số lượng token mà mỗi lần kích hoạt tiêu thụ hoặc tạo ra. Điểm đặc biệt của SDF là tốc độ sản xuất và tiêu thụ trên mỗi cạnh được khai báo trước bằng các số nguyên cố định. Nhờ vậy, ta có thể phân tích đồ thị, tính số lần mỗi actor cần chạy trong một chu kỳ và lập lịch tĩnh trước khi thực thi.

Tuy nhiên, **tìm được số lần lặp của mỗi actor chưa chứng minh đồ thị chạy được**. Một đồ thị có thể cân bằng về tổng lượng token nhưng vẫn bế tắc ngay từ trạng thái ban đầu vì không actor nào có đủ token ở tất cả đầu vào. Tương tự, một lịch có thể đúng về số lần kích hoạt nhưng vượt dung lượng buffer ở một thời điểm trung gian.

Bài này thuộc chương **Luồng đồng bộ** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích ba câu hỏi gắn bó với nhau:

1. **Consistency:** Rates có cho phép các actor chạy theo một tỷ lệ lặp cân bằng không?
2. **Executability và deadlock:** Từ trạng thái token ban đầu, có thể thực hiện một lịch đáp ứng đủ số lần kích hoạt mà không bị kẹt không?
3. **Initial-state và buffer validation:** Số token, giá trị token, trạng thái actor và dung lượng kênh ban đầu có đủ để lịch chạy đúng và có giới hạn bộ nhớ không?

Sau bài học, bạn có thể lập phương trình cân bằng, tìm repetition vector, mô phỏng một lịch ứng viên, phát hiện deadlock do thiếu token ban đầu, tính dung lượng buffer theo lịch và thiết kế quy trình kiểm tra trước khi triển khai.

## 2. Mô hình đồ thị SDF và quy tắc kích hoạt

Một đồ thị SDF có thể viết:

\[
G=(V,E)
\]

Trong đó:

- \(V\) là tập actor (nút tính toán).
- \(E\) là tập cạnh có hướng, mỗi cạnh thường biểu diễn một FIFO channel.
- Mỗi actor có một lần kích hoạt (firing) với số lượng token tiêu thụ ở từng input port và số lượng token tạo ra ở từng output port.
- Mỗi cạnh có một số token ban đầu, gọi là **initial marking** hoặc initial tokens.

Với cạnh \(e=(u,v)\), định nghĩa:

- \(p_e\): số token actor nguồn \(u\) sản xuất trên cạnh \(e\) trong một firing.
- \(c_e\): số token actor đích \(v\) tiêu thụ trên cạnh \(e\) trong một firing.
- \(d_e\): số token ban đầu trên cạnh \(e\).
- \(b_e(t)\): số token hiện có trên cạnh \(e\) ở trạng thái \(t\).
- \(B_e\): dung lượng tối đa của buffer, nếu hệ thống triển khai buffer hữu hạn.

**Actor \(v\) đủ điều kiện kích hoạt về dữ liệu** khi mọi input channel có đủ token:

\[
\forall e\in In(v): b_e \geq c_e
\]

Đây là điều kiện *enabled* trong mô hình FIFO token. Nếu một actor có ba đầu vào, chỉ cần một đầu vào thiếu token thì actor chưa thể firing, dù hai đầu vào còn lại đã đủ.

Khi actor firing, mô hình token cập nhật:

\[
b'_e=b_e-c_e(v)+p_e(v)
\]

Trong đó \(c_e(v)\) hoặc \(p_e(v)\) bằng 0 nếu actor không tiêu thụ hoặc không sản xuất trên cạnh đó. Với một cạnh nối hai actor khác nhau, thường chỉ có một phía tiêu thụ và một phía sản xuất.

Nếu buffer hữu hạn, ngoài điều kiện đủ input còn phải bảo đảm không vượt capacity:

\[
b'_e \leq B_e
\]

Runtime có thể kiểm tra chỗ trống output buffer trước khi bắt đầu firing, hoặc dùng một cơ chế thực thi tương đương. Mô hình trừ input rồi cộng output là cách tính marking sau một firing; với cạnh feedback nối vào và ra cùng actor, token mới tạo ra không được dùng lại trong chính firing đó.

### 2.1. Firing là một lần thực thi có lượng token cố định

Ví dụ actor `A` có một input và một output:

```text
Input:  consumes 2 tokens
Output: produces 3 tokens
```

Nếu channel đầu vào có 1 token, `A` chưa enabled. Khi có ít nhất 2 token, `A` có thể firing và tiêu thụ 2 token, tạo 3 token ở output. Trong SDF cổ điển, lượng token của mỗi firing là cố định; actor có thể chạy nhiều lần nhưng không tự đổi rate tùy theo giá trị token.

Đặc tính này khác với một luồng event thông thường, nơi mỗi callback có thể phát số phần tử thay đổi tùy payload. Nếu rate phụ thuộc dữ liệu, cần một mô hình mở rộng như Cyclo-Static Dataflow (CSDF), Boolean Dataflow hoặc Dynamic Dataflow, thay vì áp dụng phân tích SDF cố định một cách máy móc.

### 2.2. Token ban đầu biểu diễn delay trong đồ thị

Initial token không chỉ là một con số để scheduler bắt đầu. Token đó có **giá trị dữ liệu thực** và có thể biểu diễn trạng thái được chuyển từ chu kỳ trước, ví dụ:

- Giá trị khởi tạo trong một vòng phản hồi.
- Mẫu dữ liệu trước đó của bộ lọc số.
- Trạng thái ban đầu của pipeline điều khiển.
- Kết quả đã có sẵn để một actor bắt đầu xử lý.

Trong một vòng kín mà mọi actor đều chờ token từ actor đứng trước, initial token có thể là điều kiện cần để khởi động. Nhưng số token và giá trị token phải phù hợp với logic actor; chỉ thêm token giả để hết deadlock có thể khiến kết quả tính toán sai.

## 3. Consistency và phương trình cân bằng token

Một đồ thị SDF **consistent** nếu tồn tại một vector số lần firing nguyên dương sao cho tổng số token mỗi actor sản xuất trên một cạnh bằng tổng số token actor kế tiếp tiêu thụ trên cạnh đó trong một chu kỳ.

Gọi \(q_v\) là số firing của actor \(v\) trong một chu kỳ. Với cạnh \(e=(u,v)\):

\[
q_u p_e=q_v c_e
\]

Đây là **balance equation** (phương trình cân bằng). Nó bảo đảm sau khi mọi actor thực hiện đủ số lần trong repetition vector, tổng số token sản xuất và tiêu thụ trên từng cạnh bằng nhau. Với đồ thị đóng, marking cuối chu kỳ có thể trở lại marking ban đầu.

### 3.1. Ví dụ tìm repetition vector

Xét ba actor `A`, `B`, `C` nối thành vòng:

- `A` tiêu thụ 1 token từ `C` và sản xuất 2 token cho `B`.
- `B` tiêu thụ 3 token từ `A` và sản xuất 3 token cho `C`.
- `C` tiêu thụ 2 token từ `B` và sản xuất 1 token cho `A`.

Đồ thị:

```mermaid
flowchart LR
    C["C<br/>consume 2, produce 1"] -->|"1 token / firing"| A["A<br/>consume 1, produce 2"]
    A -->|"2 tokens / firing"| B["B<br/>consume 3, produce 3"]
    B -->|"3 tokens / firing"| C
```

Phương trình trên ba cạnh:

\[
2q_A=3q_B
\]

\[
3q_B=2q_C
\]

\[
q_C=q_A
\]

Một nghiệm nguyên dương tối giản là:

\[
(q_A,q_B,q_C)=(3,2,3)
\]

Kiểm tra:

| Cạnh | Tổng sản xuất trong chu kỳ | Tổng tiêu thụ trong chu kỳ |
|---|---:|---:|
| A → B | \(3 \times 2=6\) | \(2 \times 3=6\) |
| B → C | \(2 \times 3=6\) | \(3 \times 2=6\) |
| C → A | \(3 \times 1=3\) | \(3 \times 1=3\) |

Vì vậy, một chu kỳ cần 3 firing của `A`, 2 firing của `B` và 3 firing của `C`.

**Điều chưa được chứng minh:** Các phương trình chỉ chứng minh lượng token cân bằng sau một chu kỳ. Chúng chưa cho biết firing nào có thể chạy đầu tiên, initial marking có đủ token không hoặc buffer cần bao nhiêu chỗ.

### 3.2. Inconsistent graph

Nếu hệ phương trình không có nghiệm nguyên dương phù hợp, đồ thị không consistent theo rates đã khai báo. Ví dụ, giữa `A` và `B` có hai cạnh độc lập: cạnh thứ nhất yêu cầu `A` sản xuất 2 token còn `B` tiêu thụ 3 token, nên `2q_A=3q_B`; cạnh thứ hai yêu cầu `A` sản xuất 1 token còn `B` tiêu thụ 1 token, nên `q_A=q_B`. Hai phương trình chỉ có nghiệm không là `q_A=q_B=0`, vì vậy không có repetition vector nguyên dương.

Trong thực tế, giải balance equations bằng cách lan truyền tỷ lệ giữa các actor, rồi kiểm tra các ràng buộc khi gặp lại một actor đã có giá trị. Nếu hai đường suy ra tỷ lệ khác nhau, đồ thị inconsistent. Với đồ thị gồm nhiều thành phần liên thông độc lập, mỗi thành phần có thể có repetition vector riêng; cần chọn tỷ lệ chung phù hợp nếu muốn lập một lịch tổng thể.

### 3.3. Repetition vector không phải lịch thực thi

Repetition vector chỉ cho biết **bao nhiêu lần** mỗi actor phải firing trong chu kỳ. Lịch (*schedule*) còn quyết định **theo thứ tự nào** các firing được thực hiện.

Các chuỗi sau đều có cùng số lần firing `(q_A,q_B,q_C)=(3,2,3)`, nhưng không phải chuỗi nào cũng executable từ marking `(0,0,3)`:

```text
A A A B B C C C    # executable
A A B A B C C C    # executable
A B A C A B C C    # not executable: B needs 3 AB tokens, but A has produced only 2
```

Không phải chuỗi nào cũng executable từ cùng initial marking. Một lịch hợp lệ phải kiểm tra điều kiện enabled ở **từng bước**, chứ không chỉ đếm đủ số lần ở cuối.

## 4. Consistency, executability, liveness và deadlock khác nhau thế nào?

| Thuật ngữ | Ý nghĩa | Câu hỏi kiểm tra |
|---|---|---|
| Consistency | Rates có repetition vector cân bằng | Có tỷ lệ firing nguyên dương không? |
| Executability | Có lịch firing hợp lệ từ initial marking | Có thể thực hiện lần lượt các firing dự kiến không? |
| Boundedness | Buffer không vượt giới hạn đã chọn trong lịch | Có marking trung gian nào vượt capacity không? |
| Liveness | Hệ thống có thể tiếp tục tiến triển theo mô hình và không bị mắc kẹt vĩnh viễn | Có chuỗi thực thi tiếp tục được không? |
| Deadlock | Còn công việc cần thực hiện nhưng không actor nào enabled (hoặc không thể được cấp tài nguyên) | Vì sao mọi actor đều không thể tiến hành? |
| Termination/quiescence | Công việc dự kiến đã hoàn thành hoặc nguồn đã kết thúc bình thường | Không còn firing cần thực hiện phải không? |

Cần phân biệt **deadlock** với **kết thúc bình thường**. Một đồ thị hữu hạn đã thực hiện đủ số firing yêu cầu và không còn công việc thì việc không actor nào enabled là trạng thái kết thúc, không phải lỗi. Ngược lại, nếu lịch còn actor cần chạy nhưng tất cả đều thiếu input token hoặc output capacity thì hệ thống bị kẹt.

Trong môi trường có nguồn dữ liệu bên ngoài, không có token mới trong một khoảng thời gian chưa chắc là deadlock: nguồn có thể tạm thời im lặng. Phân tích SDF cổ điển giả định cấu trúc và lượng token theo mô hình đã biết; khi đưa nguồn động vào, cần mô hình hóa rõ sự kiện đóng nguồn, dữ liệu đến muộn và điều kiện chờ.

## 5. Initial marking quyết định khả năng khởi chạy

Initial marking là vector số token ban đầu trên tất cả các cạnh:

\[
M_0=(d_{e_1},d_{e_2},\ldots,d_{e_m})
\]

Với đồ thị ba actor ở trên, ký hiệu marking:

\[
M=(b_{AB},b_{BC},b_{CA})
\]

Giả sử ban đầu:

\[
M_0=(0,0,1)
\]

Chỉ actor `A` có thể firing vì `A` cần 1 token trên `C \rightarrow A`. Sau khi `A` chạy:

\[
M_1=(2,0,0)
\]

Lúc này:

- `A` cần 1 token trên `C \rightarrow A`, nhưng channel có 0.
- `B` cần 3 token trên `A \rightarrow B`, nhưng channel chỉ có 2.
- `C` cần 2 token trên `B \rightarrow C`, nhưng channel có 0.

Không actor nào enabled. Đồ thị đã deadlock sau một firing, dù balance equations có nghiệm repetition vector `(3,2,3)`.

```mermaid
flowchart TD
    S["Initial marking: AB=0, BC=0, CA=1"] --> A["A fires once"]
    A --> T["Marking: AB=2, BC=0, CA=0"]
    T --> D["A needs 1; B needs 3; C needs 2"]
    D --> X["No actor enabled: DEADLOCK"]
```

Đây là ví dụ quan trọng: **consistent không đồng nghĩa executable**. Initial token phải đủ để khởi động một chuỗi firing hoàn chỉnh.

### 5.1. Sửa initial marking để lịch chạy được

Nếu thay initial marking thành:

\[
M_0=(0,0,3)
\]

Ta có thể thực hiện lịch:

\[
\sigma=A\,A\,A\,B\,B\,C\,C\,C
\]

Mô phỏng từng firing:

| Bước | Actor firing | AB trước → sau | BC trước → sau | CA trước → sau | Giải thích |
|---:|---|---:|---:|---:|---|
| 0 | — | 0 | 0 | 3 | Initial marking |
| 1 | A | 0 → 2 | 0 | 3 → 2 | A tiêu thụ 1 CA, tạo 2 AB |
| 2 | A | 2 → 4 | 0 | 2 → 1 | A tiếp tục firing |
| 3 | A | 4 → 6 | 0 | 1 → 0 | Đủ 6 token cho hai firing B |
| 4 | B | 6 → 3 | 0 → 3 | 0 | B tiêu thụ 3 AB, tạo 3 BC |
| 5 | B | 3 → 0 | 3 → 6 | 0 | B hoàn tất hai firing |
| 6 | C | 0 | 6 → 4 | 0 → 1 | C tiêu thụ 2 BC, tạo 1 CA |
| 7 | C | 0 | 4 → 2 | 1 → 2 | C tiếp tục |
| 8 | C | 0 | 2 → 0 | 2 → 3 | C hoàn tất chu kỳ |

Marking cuối trở về:

\[
M_8=(0,0,3)=M_0
\]

Lịch đã thực hiện đủ repetition vector và trở lại trạng thái token ban đầu. Đây là một **periodic admissible schedule** cho đồ thị đóng trong ví dụ.

Lịch trên chứng minh có ít nhất một cách thực thi hợp lệ. Nó chưa chứng minh đây là lịch tối ưu về dung lượng buffer hoặc thời gian chạy; một thứ tự khác có thể có peak occupancy khác.

### 5.2. Initial token cần đúng cả số lượng lẫn giá trị

Trong ví dụ trên, ta mới kiểm tra số lượng token. Nếu token trên `C → A` là một giá trị trạng thái sai (ví dụ bộ lọc cần lịch sử mẫu trước đó nhưng token chứa dữ liệu không đúng schema), lịch vẫn có thể enabled về mặt số lượng nhưng kết quả nghiệp vụ sai.

Do đó, kiểm tra ban đầu cần hai lớp:

- **Structural marking:** có đủ số token ở mỗi cạnh không?
- **Data validity:** token có đúng kiểu, version, miền giá trị và ý nghĩa trạng thái không?

Nếu actor giữ state nội bộ, cần kiểm tra thêm state ban đầu của actor và mối quan hệ giữa state đó với initial tokens.

## 6. Cách kiểm tra một lịch có executable không

Cho một lịch ứng viên:

\[
\sigma=(v_1,v_2,\ldots,v_k)
\]

Ta mô phỏng từ \(M_0\). Ở bước \(i\), actor \(v_i\) chỉ được phép firing nếu:

1. Tất cả input edge có đủ số token tiêu thụ.
2. Các output edge còn đủ dung lượng sau khi cập nhật (nếu buffer hữu hạn).
3. Điều kiện trạng thái actor và tài nguyên runtime được đáp ứng theo mô hình.

Sau khi firing, cập nhật marking và tiếp tục bước kế tiếp. Nếu bất kỳ bước nào không enabled, lịch không executable từ marking hiện tại.

### 6.1. Thuật toán mô phỏng marking

```text
marking = initialTokenCounts

for actor in candidateSchedule:
    if any input[e] has fewer than consumeRate(actor, e):
        return NOT_EXECUTABLE with blocked actor and marking

    next = marking - consumedTokens + producedTokens

    if any bounded edge exceeds capacity:
        return BUFFER_OVERFLOW with edge and next occupancy

    marking = next

if firingCounts(candidateSchedule) != repetitionVector:
    return INCOMPLETE_SCHEDULE

if graph is closed and marking != initialMarking:
    return INVALID_PERIODIC_SCHEDULE

return EXECUTABLE
```

Thuật toán này mô tả kiểm tra một lịch **đã có**. Để tìm lịch, scheduler có thể thử chọn actor enabled theo chiến lược khác nhau (ưu tiên actor, round-robin, tìm kiếm có backtracking). Một lựa chọn greedy có thể đi vào dead end dù một lịch khác vẫn tồn tại; với đồ thị phức tạp, cần thuật toán tìm lịch phù hợp hoặc công cụ phân tích chuyên dụng.

### 6.2. Bảng trạng thái giúp tìm đúng điểm bế tắc

Khi mô phỏng, đừng chỉ ghi “actor A blocked”. Hãy ghi đủ:

| Thông tin | Nội dung cần lưu |
|---|---|
| Bước lịch | Firing thứ bao nhiêu |
| Actor đang xét | Tên actor và số firing đã chạy |
| Input channels | Occupancy hiện tại / consumption rate |
| Output channels | Occupancy hiện tại / capacity |
| Marking | Token count trên mọi cạnh liên quan |
| Initial tokens | Giá trị ban đầu và nguồn tạo |
| Lý do blocked | Thiếu input, thiếu output space, state invalid hay resource unavailable |

Bảng này phân biệt được deadlock do thiếu token với tắc nghẽn do buffer đầy hoặc do tài nguyên thực thi.

## 7. Dung lượng buffer và lịch tĩnh

Trong SDF, khi đã có một lịch firing hợp lệ, ta có thể tính occupancy tối đa trên từng cạnh để cấp phát buffer tĩnh.

Với mỗi cạnh `e`, gọi `b_e(i)` là số token sau bước firing thứ `i`. Dung lượng tối thiểu cho **lịch cụ thể đó** là:

\[
B_e^{min}=\max_{0\leq i\leq k} b_e(i)
\]

Trong lịch `A A A B B C C C` và initial marking `(0,0,3)`:

| Cạnh | Occupancy lớn nhất | Capacity tối thiểu cho lịch này |
|---|---:|---:|
| A → B | 6 | 6 |
| B → C | 6 | 6 |
| C → A | 3 | 3 |

Nếu triển khai buffer `A → B` chỉ có capacity 5 nhưng lịch cố định chạy cả ba firing A trước B, firing A thứ ba không thể phát đủ 2 token. Lịch này không executable với capacity đó, dù điều kiện input của A vẫn thỏa.

**Lưu ý:** Capacity tối thiểu phụ thuộc lịch. Có thể tồn tại một lịch khác có peak occupancy thấp hơn. Vì vậy, tối ưu buffer là bài toán kết hợp giữa lựa chọn schedule và kiểm tra capacity, không phải chỉ lấy số token tổng cuối chu kỳ.

### 7.1. Input token và output space là hai điều kiện khác nhau

Một actor có thể đủ token input nhưng vẫn chưa thể firing vì output buffer đầy. Ngược lại, buffer output còn chỗ nhưng actor chưa đủ token input. Khi chẩn đoán hệ thống, phải tách:

- **Input starvation:** không đủ token để chạy.
- **Output blocking:** không đủ chỗ phát kết quả.
- **Resource blocking:** worker/executor hoặc thiết bị không sẵn sàng.
- **State/guard blocking:** điều kiện nghiệp vụ hoặc trạng thái actor không cho phép chạy.

SDF lý tưởng tập trung vào token và rates. Runtime thực tế còn có thread, DMA, thiết bị, network buffer và giới hạn queue. Những yếu tố này cần được đưa vào mô hình capacity hoặc scheduler khi có ảnh hưởng đến khả năng tiến triển.

## 8. Deadlock: nguyên nhân, dấu hiệu và cách phân tích

**Deadlock** xảy ra khi còn firing cần thực hiện nhưng không actor nào có thể tiến hành theo các điều kiện hiện tại. Trong SDF, nguyên nhân thường gặp gồm:

1. **Thiếu initial tokens trong vòng feedback:** mọi actor trong vòng đều chờ dữ liệu từ actor khác.
2. **Initial marking không đủ cho rate:** có token khởi động nhưng số lượng không đủ để một chuỗi firing tiếp tục tới actor tạo token cần thiết.
3. **Lịch firing chọn sai:** một lựa chọn trước đó làm mất cơ hội tiến triển của lịch đang thử, dù có lịch khác khả thi.
4. **Output buffer đầy:** actor đã đủ input nhưng không thể phát output; downstream lại chờ dữ liệu khác.
5. **Rate hoặc topology khai báo sai:** production/consumption không phản ánh đúng hợp đồng thực.
6. **State/guard phụ thuộc điều kiện không bao giờ thỏa:** phần này thuộc mở rộng runtime hoặc logic actor, không chỉ token balance.

### 8.1. Deadlock trong vòng feedback không có token

```mermaid
flowchart LR
    A["Actor A<br/>needs 1"] --> B["Actor B<br/>needs 1"]
    B --> A
    N["Initial tokens = 0"] -.-> A
```

Nếu `A` chỉ chạy khi nhận token từ `B`, còn `B` chỉ chạy khi nhận token từ `A`, trạng thái ban đầu không có token sẽ không cho phép actor nào firing. Thêm một token delay vào một cạnh có thể khởi động chuỗi, nhưng phải bảo đảm token đó là giá trị khởi tạo đúng nghiệp vụ.

### 8.2. Deadlock khác starvation và backpressure

| Hiện tượng | Đặc điểm | Ví dụ |
|---|---|---|
| Deadlock | Không actor nào có thể tiến triển do phụ thuộc chờ lẫn nhau | Vòng feedback không có token |
| Starvation | Một actor liên tục không được scheduler chọn dù có thể chạy | Scheduler ưu tiên mãi một nhánh |
| Backpressure | Downstream báo thiếu demand/capacity, làm upstream giảm tốc | Subscriber chỉ yêu cầu một item mỗi lần |
| Temporary waiting | Chờ sự kiện ngoài có thể đến sau | Source chưa phát token tiếp theo |
| Normal completion | Đã xử lý đủ firing và kết thúc hợp lệ | Đồ thị hữu hạn đã xong chu kỳ |

Một hệ thống có thể không có deadlock nhưng vẫn chậm vì starvation hoặc bottleneck. Cũng có thể không actor nào đang chạy vì scheduler tạm thời không có task, trong khi nguồn bên ngoài sắp gửi token. Cần biết ranh giới hệ thống và điều kiện kết thúc trước khi kết luận.

### 8.3. Có token trên mọi vòng là đủ chưa?

Với nhiều đồ thị đơn giản, initial token trên vòng feedback là điều kiện cần để phá bế tắc khởi động. Nhưng **không thể kết luận chỉ cần mỗi vòng có một token là mọi đồ thị SDF đều executable**. Rates có thể yêu cầu nhiều token trên một cạnh; các vòng có thể giao nhau và chia sẻ buffer; schedule có thể làm một cạnh cạn trước khi actor khác tạo đủ token.

Phải mô phỏng toàn bộ điều kiện tiêu thụ/sản xuất và kiểm tra marking. Nếu có buffer capacity, còn phải kiểm tra output space trên từng bước.

## 9. Kiểm tra trạng thái ban đầu trước khi chạy

Initial state không chỉ là số token. Một bản kiểm tra triển khai nên bao gồm:

| Hạng mục | Kiểm tra | Lỗi có thể gặp |
|---|---|---|
| Topology | Actor, port, edge kết nối đúng | Cạnh nối sai cổng |
| Rates | Production/consumption là hằng số hợp lệ | Rate âm hoặc không khớp hợp đồng |
| Balance equations | Có repetition vector nguyên dương | Đồ thị inconsistent |
| Initial marking | Token count không âm, đúng cạnh | Vòng feedback không thể khởi chạy |
| Initial token values | Đúng schema, version, miền giá trị | Actor nhận token nhưng tính sai |
| Actor state | State ban đầu thỏa invariant | Bộ lọc/máy trạng thái khởi tạo sai |
| Buffer capacity | Có đủ chỗ cho schedule dự kiến | Output blocking |
| Schedule | Từng firing enabled, đủ repetition vector | Lịch đi vào dead end |
| Periodic return | Marking cuối phù hợp marking đầu với graph đóng | Chu kỳ không khép kín |
| Runtime resources | Executor/device/queue được cấp đúng | Thiếu worker hoặc tài nguyên |

### 9.1. Kiểm tra số lượng token ban đầu

Với mỗi cạnh `e`, cần xác minh:

\[
d_e \geq 0
\]

Nếu buffer có capacity:

\[
0\leq d_e\leq B_e
\]

Ngoài số lượng, phải kiểm tra kiểu dữ liệu của token, thứ tự FIFO và giá trị khởi tạo. Nếu một actor cần 3 token cùng loại nhưng channel chỉ có 2, actor không enabled dù buffer không rỗng.

### 9.2. Kiểm tra trạng thái actor

Một actor có thể có state nội bộ ngoài token channel, ví dụ:

- Bộ lọc FIR giữ các mẫu đầu vào trước đó.
- Bộ tích lũy có seed ban đầu.
- Bộ giải mã giữ trạng thái máy trạng thái.
- Actor điều khiển có mode hoặc phase khởi tạo.

Kiểm tra state bao gồm giá trị seed, version, invariant và khả năng khôi phục. Nếu token ban đầu đại diện cho các mẫu lịch sử, chúng phải nhất quán với state nội bộ; không được nạp cùng một thông tin hai lần nếu actor sẽ vừa đọc state vừa tiêu thụ token delay.

### 9.3. Kiểm tra khởi động và thứ tự triển khai

Trong hệ thống triển khai nhiều worker, kiểm tra dữ liệu ban đầu còn phải xác định:

1. Buffer/channel nào đã được tạo và sẵn sàng?
2. Initial token được nạp đúng một lần hay có nguy cơ nạp trùng khi restart?
3. Actor có được phép bắt đầu trước khi state store/checkpoint phục hồi xong không?
4. Nếu một actor khởi động chậm, actor upstream có bị block đúng cách không?
5. Khi restart một phần đồ thị, marking và state được phục hồi theo cùng một checkpoint hay không?

Đây là phần vận hành mở rộng của mô hình SDF; không nên nhầm một worker chưa sẵn sàng tạm thời với deadlock toán học của graph.

## 10. Quy trình phân tích một đồ thị SDF

Một quy trình thực tế có thể thực hiện theo thứ tự:

### Bước 1 — Khai báo graph và rates

Liệt kê mỗi actor, input/output port, production rate, consumption rate và FIFO channel. Đảm bảo rates được biết trước và giữ nguyên cho mỗi firing theo mô hình SDF đang dùng.

### Bước 2 — Giải balance equations

Viết \(q_u p_e=q_v c_e\) cho mọi cạnh. Tìm repetition vector nguyên dương tối giản. Nếu không có nghiệm nhất quán, dừng và sửa topology/rates hoặc chọn mô hình dataflow khác.

### Bước 3 — Xác định initial marking

Ghi số lượng và giá trị token ban đầu trên từng cạnh. Với vòng feedback, xác định token nào biểu diễn delay hoặc trạng thái trước đó. Không thêm token giả chỉ để scheduler chạy được.

### Bước 4 — Tạo schedule ứng viên

Chọn thứ tự firing sao cho đủ số lần theo repetition vector. Với đồ thị nhỏ, có thể thử bằng tay hoặc tìm kiếm; với đồ thị lớn, dùng công cụ phân tích/lập lịch tĩnh.

### Bước 5 — Mô phỏng từng firing

Ở mỗi bước, kiểm tra đủ input tokens, cập nhật marking, kiểm tra output capacity và ghi lại actor nào blocked. Nếu không actor nào enabled trong khi còn firing cần làm, đánh dấu deadlock tại marking đó.

### Bước 6 — Tính peak buffer occupancy

Từ marking sau mỗi bước, tính occupancy lớn nhất trên từng cạnh. Chọn capacity đủ cho lịch; nếu cần giảm bộ nhớ, thử schedule khác rồi tính lại.

### Bước 7 — Kiểm tra trạng thái cuối chu kỳ

Với graph đóng, sau khi mỗi actor firing đúng repetition count, kiểm tra marking có trở lại initial marking không. Kiểm tra thêm state nội bộ nếu chu kỳ yêu cầu state lặp lại.

### Bước 8 — Kiểm thử runtime và recovery

Chạy thử với token thật, theo dõi actor firing, queue, blocked reason, buffer occupancy và checkpoint. Thử restart ở các điểm giữa chu kỳ để xác nhận initial state sau phục hồi nhất quán.

## 11. Java 17: mô phỏng enabled actor và phát hiện deadlock

Đoạn mã sau hiện thực đúng đồ thị `A → B → C → A` đã phân tích. Nó kiểm tra khả năng firing dựa trên marking và chạy một lịch tĩnh khi có đủ initial tokens.

```java
import java.util.ArrayList;
import java.util.List;

public class SdfInitialStateDemo {
    enum Actor { A, B, C }

    // Marking indexes: 0 = A->B, 1 = B->C, 2 = C->A.
    static boolean enabled(Actor actor, int[] m) {
        return switch (actor) {
            case A -> m[2] >= 1; // A consumes 1 from C->A
            case B -> m[0] >= 3; // B consumes 3 from A->B
            case C -> m[1] >= 2; // C consumes 2 from B->C
        };
    }

    static int[] fire(Actor actor, int[] marking) {
        if (!enabled(actor, marking)) {
            throw new IllegalStateException(
                actor + " is not enabled at " + show(marking));
        }

        int[] next = marking.clone();

        switch (actor) {
            case A -> {
                next[2] -= 1;
                next[0] += 2;
            }
            case B -> {
                next[0] -= 3;
                next[1] += 3;
            }
            case C -> {
                next[1] -= 2;
                next[2] += 1;
            }
        }
        return next;
    }

    static List<Actor> enabledActors(int[] marking) {
        List<Actor> result = new ArrayList<>();
        for (Actor actor : Actor.values()) {
            if (enabled(actor, marking)) {
                result.add(actor);
            }
        }
        return result;
    }

    static String show(int[] m) {
        return "AB=" + m[0] + ", BC=" + m[1] + ", CA=" + m[2];
    }

    public static void main(String[] args) {
        // Initial marking with only one token on C->A.
        int[] tooFew = {0, 0, 1};
        System.out.println("Start with too few tokens: " + show(tooFew));

        tooFew = fire(Actor.A, tooFew);
        System.out.println("After A: " + show(tooFew));
        System.out.println("Enabled: " + enabledActors(tooFew));
        // AB=2, BC=0, CA=0
        // Enabled: [] -> deadlock before completing the repetition vector.

        // Three initial tokens make the following static schedule executable.
        int[] enough = {0, 0, 3};
        List<Actor> schedule = List.of(
            Actor.A, Actor.A, Actor.A,
            Actor.B, Actor.B,
            Actor.C, Actor.C, Actor.C
        );

        System.out.println("Start periodic schedule: " + show(enough));
        for (Actor actor : schedule) {
            enough = fire(actor, enough);
            System.out.println(actor + " -> " + show(enough));
        }

        System.out.println("Final marking: " + show(enough));
        // Final marking: AB=0, BC=0, CA=3 (same as initial).
    }
}
```

Lưu file `SdfInitialStateDemo.java`, biên dịch `javac SdfInitialStateDemo.java` và chạy `java SdfInitialStateDemo` bằng JDK 17 trở lên.

### 11.1. Đọc kết quả mô phỏng

Với initial marking `(0,0,1)`, chỉ A enabled. Sau một firing A, marking là `(2,0,0)`; không actor nào có đủ token để chạy tiếp. Đây là deadlock do trạng thái ban đầu không đủ cho rate của chu kỳ.

Với initial marking `(0,0,3)`, lịch `A,A,A,B,B,C,C,C` chạy được và kết thúc ở `(0,0,3)`. Mã chỉ mô phỏng **token count** và không có capacity giới hạn, payload thực hay state nội bộ. Phần capacity được tính riêng theo occupancy ở mục 7.

### 11.2. Mở rộng mô phỏng để kiểm tra capacity

Có thể mở rộng `fire` để nhận `int[] capacities`. Sau khi tính marking kế tiếp, kiểm tra mọi cạnh:

```java
if (next[e] > capacities[e]) {
    throw new IllegalStateException("Buffer overflow on edge " + e);
}
```

Trong triển khai tổng quát, nên kiểm tra tất cả input đủ token trước, sau đó tính marking kế tiếp theo quy tắc consume/produce, rồi kiểm tra capacity và chỉ commit marking nếu firing được chấp nhận. Không cập nhật dở dang một số cạnh trước khi phát hiện cạnh khác bị overflow.

## 12. Tìm schedule: từ greedy đến phân tích có hệ thống

Với một marking hiện tại, tập actor enabled là:

\[
Enabled(M)=\{v\in V \mid \forall e\in In(v),\ b_e\geq c_e(v)\}
\]

Một scheduler có thể chọn bất kỳ actor nào trong tập này nếu không có ràng buộc ưu tiên khác. Nhưng lựa chọn actor ở bước hiện tại ảnh hưởng marking của bước sau.

### 12.1. Greedy scheduler

Một chiến lược đơn giản là chọn actor enabled đầu tiên theo thứ tự cố định. Ưu điểm là dễ triển khai; nhược điểm là có thể chọn một nhánh làm buffer tăng cao hoặc đi vào trạng thái không thể hoàn thành lịch dự kiến.

Nếu greedy bị kẹt, không nên kết luận ngay graph không có schedule. Có thể lựa chọn trước đó không tốt. Với graph nhỏ, dùng backtracking để thử các actor enabled khác; với graph lớn, áp dụng thuật toán scheduling SDF hoặc phân tích reachability phù hợp.

### 12.2. Backtracking trên marking

Ý tưởng tìm kiếm:

```text
search(marking, remainingFirings):
    if remainingFirings is empty:
        return marking satisfies final condition

    candidates = enabled actors with remaining count > 0

    for actor in candidates:
        next = simulate(actor, marking)
        if next respects capacities:
            if search(next, remainingFirings - actor) succeeds:
                return schedule with actor prepended

    return NO_SCHEDULE_FROM_THIS_MARKING
```

Trong thực tế cần memoization theo cặp `(marking, remainingFirings)` để tránh khám phá lại cùng trạng thái. Số marking có thể tăng nhanh, nên tìm kiếm toàn bộ không luôn phù hợp cho graph lớn. Balance equations, cấu trúc strongly connected components và các heuristic có thể thu hẹp không gian tìm kiếm.

### 12.3. Lịch tuần hoàn và lịch không tuần hoàn

Một lịch tuần hoàn thực hiện repetition vector rồi đưa graph đóng về marking ban đầu; có thể lặp lại cùng lịch. Lịch không tuần hoàn có thể phù hợp cho graph có source/sink hoặc tác vụ hữu hạn không cần lặp mãi. Khi có source/sink, cần mô hình hóa lượng input được cung cấp và output được tiêu thụ ở ranh giới hệ thống; không yêu cầu marking mọi cạnh phải trở lại như graph đóng nếu hợp đồng không quy định.

## 13. Trạng thái ban đầu và deadlock khi triển khai thực tế

Phân tích token marking là nền tảng, nhưng runtime còn có tài nguyên và trạng thái ngoài graph.

### 13.1. Initial tokens phải được nạp đúng một lần

Nếu actor khởi động lại và adapter nạp lại initial tokens trong khi channel đã phục hồi token từ checkpoint, hệ thống có thể có token trùng. Ngược lại, nếu checkpoint chứa marking nhưng code lại bỏ qua initial state, actor có thể chờ vô hạn.

Hãy chọn một nguồn có thẩm quyền cho startup state:

- **Cold start:** khởi tạo marking từ cấu hình/seed đã version hóa.
- **Recovery:** phục hồi marking và actor state từ cùng checkpoint nhất quán.
- **Replay:** dựng lại marking bằng cách đọc input từ một offset/checkpoint đã xác định, không đồng thời nạp lại token đã được tính trong replay.

Không trộn lẫn cold-start seed và recovery snapshot.

### 13.2. Actor state và token marking phải nhất quán

Một actor lọc tín hiệu có thể cần hai mẫu lịch sử. Nếu initial marking có hai token lịch sử nhưng actor state cũng đã chứa chính hai mẫu đó, logic có thể tính lặp. Ngược lại, nếu actor state trống nhưng marking không chứa token khởi tạo, lần firing đầu có thể thiếu ngữ cảnh.

Tài liệu khởi tạo nên ghi:

| Thành phần | Giá trị ban đầu | Nguồn | Version |
|---|---|---|---|
| Edge `history → filter` | 2 sample | Snapshot `filter-seed-4` | v4 |
| Actor state `filter` | Coefficients + mode | Config store | v4 |
| Output buffer | Empty | Runtime allocation | graph-v4 |
| Scheduler counters | 0 firings | Runtime | run-id |

### 13.3. Khởi động một phần graph

Trong triển khai phân tán, không phải tất cả actor cùng khởi động một lúc. Nếu upstream bắt đầu phát khi downstream chưa sẵn sàng, buffer có thể đầy. Nếu downstream bắt đầu chờ input trong khi nguồn chưa được mở, đó có thể là trạng thái chờ bình thường.

Một startup protocol nên có trạng thái rõ như `INITIALIZING`, `READY`, `RUNNING`, `DRAINING`, `STOPPED`, `FAILED`. Chỉ chuyển sang `RUNNING` khi topology, rates, marking, state store, channel và capacity đã được xác minh. Trạng thái `READY` không nhất thiết nghĩa là đã có token để firing; nó có nghĩa điều kiện khởi tạo và runtime đã đạt.

## 14. Kiểm thử khả năng thực thi và deadlock

| Test | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Balance equations | Rates trên tất cả cạnh | Có repetition vector nguyên dương |
| Inconsistent graph | Hai đường tỷ lệ mâu thuẫn | Solver phát hiện không có nghiệm |
| No initial token cycle | Vòng kín không token | Không actor enabled; báo deadlock |
| Insufficient initial marking | Ví dụ `(0,0,1)` | Chạy A một lần rồi deadlock |
| Executable marking | Ví dụ `(0,0,3)` | Schedule hoàn tất repetition vector |
| Periodic return | Graph đóng | Marking cuối bằng marking đầu |
| Buffer capacity | Capacity nhỏ hơn peak | Lịch bị chặn/overflow tại đúng cạnh |
| Alternative schedule | Thử thứ tự firing khác | Peak occupancy và executability được so sánh |
| Invalid initial payload | Token sai schema/version | Startup validation từ chối |
| Actor state mismatch | Seed/state không nhất quán | Không chuyển sang RUNNING |
| Restart/recovery | Phục hồi giữa chu kỳ | Không mất hoặc nạp trùng token |
| Scheduler starvation | Nhiều actor enabled | Actor đủ điều kiện không bị bỏ đói vô hạn |

### 14.1. Những bất biến cần assert

- Không marking nào có token count âm.
- Không buffer nào vượt capacity.
- Actor chỉ firing khi mọi input đủ token.
- Mỗi firing tiêu thụ và sản xuất đúng rates đã khai báo.
- Schedule hoàn chỉnh thực hiện đúng repetition vector.
- Graph đóng trở lại initial marking sau một chu kỳ nếu lịch được thiết kế periodic.
- State actor và initial token values đáp ứng schema/invariant.
- Khi không còn actor enabled, hệ thống phân biệt rõ completion với deadlock.

## 15. Các lỗi phân tích thường gặp

**Thấy repetition vector rồi kết luận graph chạy được.** Vector chỉ cân bằng tổng rates; phải kiểm tra khả năng firing từ initial marking.

**Thêm một token bất kỳ để phá deadlock.** Token có giá trị và ý nghĩa dữ liệu; seed sai có thể làm kết quả nghiệp vụ sai.

**Chỉ kiểm tra marking cuối.** Một schedule có thể đạt đúng token count cuối nhưng bị kẹt hoặc vượt capacity ở giữa.

**Bỏ qua dung lượng buffer.** Actor đủ input vẫn có thể không phát output vì channel đầy.

**Đồng nhất deadlock với không có actor đang chạy.** Source có thể tạm thời chưa phát dữ liệu; graph có thể đang chờ input hợp lệ.

**Dùng lịch greedy và kết luận không tồn tại schedule.** Lựa chọn firing có thể làm bế tắc lịch đang thử; cần thử lựa chọn khác hoặc dùng phân tích tìm kiếm.

**Không version hóa initial state.** Restart với seed/config khác có thể tạo trạng thái không thể tái lập.

**Trộn checkpoint và cold-start token.** Nạp lại token đã nằm trong checkpoint có thể tạo duplicate và sai state.

**Bỏ qua rate thay đổi theo dữ liệu.** Nếu actor thực tế phát số token động, mô hình SDF cố định không còn mô tả đúng; cần mô hình phù hợp hơn.

## 16. Bài thực hành tổng hợp

### Bài 1 — Tính repetition vector

Một đồ thị có ba actor `P`, `Q`, `R`:

- `P` sản xuất 4 token cho `Q` mỗi firing.
- `Q` tiêu thụ 2 token từ `P` và sản xuất 3 token cho `R`.
- `R` tiêu thụ 2 token từ `Q` và sản xuất 1 token cho `P`.

Hãy lập balance equations và tìm repetition vector tối giản.

**Đáp án định hướng:**

\[
4q_P=2q_Q,\quad 3q_Q=2q_R,\quad q_R=q_P
\]

Từ phương trình đầu \(q_Q=2q_P\); phương trình thứ hai cho \(6q_P=2q_R\), nên \(q_R=3q_P\). Kết hợp \(q_R=q_P\) tạo mâu thuẫn nếu \(q_P>0\). Đồ thị inconsistent theo rates đã cho; không có repetition vector nguyên dương. Hãy kiểm tra lại một trong các production/consumption rate hoặc topology.

### Bài 2 — Kiểm tra initial marking

Dùng graph `A → B → C → A` ở mục 5. Với marking `(0,0,2)`, hãy xác định actor nào enabled và mô phỏng tới khi deadlock hoặc hoàn thành.

**Đáp án định hướng:** A có thể firing hai lần liên tiếp. Sau lần A thứ hai, marking là `(4,0,0)`: B cần 3 nên có thể firing một lần, tạo 3 token cho C; C cần 2 nên firing được, tạo 1 token cho A. Tiếp tục mô phỏng để xem có hoàn thành đủ repetition vector hay không. Bài tập yêu cầu ghi marking sau từng bước; không suy kết quả chỉ từ tổng token.

### Bài 3 — Tính capacity

Với initial marking `(0,0,3)` và lịch `A,A,A,B,B,C,C,C`, hãy tìm occupancy lớn nhất trên từng cạnh và đề xuất capacity tối thiểu cho lịch này.

**Đáp án định hướng:** A→B đạt 6; B→C đạt 6; C→A không vượt 3. Capacity tương ứng là `(6,6,3)` cho đúng lịch đã chọn.

### Bài 4 — Phân biệt deadlock và chờ nguồn

Một actor source không có input, nhưng chỉ phát token khi nhận sự kiện từ hệ thống bên ngoài. Tại thời điểm kiểm tra, source chưa phát dữ liệu; các actor downstream đều chưa enabled. Đây có phải deadlock không?

**Đáp án định hướng:** Chưa đủ thông tin. Nếu source được mô hình hóa như actor có thể kích hoạt khi có sự kiện ngoài và sự kiện có thể tới sau, đây là trạng thái chờ. Nếu nguồn đã đóng hoặc mô hình không cho phép token mới đến, trong khi còn firing bắt buộc cần hoàn tất, cần phân tích là deadlock/không thể hoàn tất theo hợp đồng.

### Bài 5 — Recovery từ checkpoint

Worker đã tiêu thụ token và cập nhật actor state nhưng chưa commit checkpoint. Khi restart, hệ thống nạp snapshot cũ và replay input. Hãy mô tả cách tránh áp dụng một firing hai lần.

**Đáp án định hướng:** State và vị trí input phải được checkpoint nhất quán; hoặc replay phải bắt đầu từ offset tương ứng với snapshot cũ, bảo đảm các side effect idempotent/transactional. Không được kết hợp state mới với offset cũ hoặc state cũ với offset mới một cách tùy tiện.

## 17. Checklist trước khi triển khai một graph SDF

1. **Rates:** mọi actor có production/consumption rate cố định và đúng hợp đồng chưa?
2. **Consistency:** balance equations có nghiệm nguyên dương; repetition vector đã tối giản chưa?
3. **Initial marking:** mỗi edge có đúng số token ban đầu và giá trị token hợp lệ chưa?
4. **Actor state:** seed, state nội bộ, schema và version có nhất quán với initial tokens không?
5. **Schedule:** lịch ứng viên có thực hiện đủ repetition vector và từng firing đều enabled không?
6. **Deadlock:** có marking trung gian nào không actor nào enabled trong khi còn firing cần làm không?
7. **Buffer:** capacity của từng edge có đủ peak occupancy theo lịch đã chọn không?
8. **Periodicity:** graph đóng có trở lại marking ban đầu sau một chu kỳ không?
9. **Runtime:** worker, queue, device và channel đã sẵn sàng trước khi chuyển sang RUNNING chưa?
10. **Recovery:** cold start, checkpoint, replay và initial token có nguồn thẩm quyền rõ ràng không?
11. **Observability:** có log marking, actor firing count, blocked reason, queue occupancy và scheduler decision không?
12. **Model fit:** nếu rates thay đổi theo payload, có cần CSDF hoặc dynamic dataflow thay cho SDF không?

Khả năng thực thi của một đồ thị SDF là kết quả của **rates cân bằng, initial marking hợp lệ và một lịch firing có thể tiến triển qua mọi bước**. Deadlock thường được phát hiện khi kiểm tra điều kiện enabled tại từng marking; buffer overflow được phát hiện khi kiểm tra occupancy sau từng firing. Khi xác minh thêm giá trị token, state actor và quy trình checkpoint/recovery, ta có cơ sở tin cậy để triển khai lịch tĩnh với bộ nhớ dự đoán được và hành vi khởi động có thể tái lập.
