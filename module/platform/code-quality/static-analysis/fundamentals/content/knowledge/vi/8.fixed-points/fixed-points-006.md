# Cập nhật nút bị ảnh hưởng thay vì tính lại mọi nút

## 1. Vấn đề: một thay đổi nhỏ có cần quét lại toàn bộ đồ thị?

Trong phân tích tĩnh Java, một công cụ thường dựng **đồ thị luồng điều khiển** (*control-flow graph* — CFG), rồi truyền các trạng thái trừu tượng dọc các cạnh. Chẳng hạn công cụ cần biết tại mỗi dòng mã, biến `name` chắc chắn khác `null` hay vẫn có thể `null`. Khi gặp vòng lặp, thông tin có thể quay lại một nút nhiều lần, nên không thể tính mọi kết quả chỉ bằng một lượt đọc từ trên xuống.

Giải pháp quen thuộc là **thuật toán worklist**: duy trì danh sách các nút cần tính hoặc tính lại. Khi kết quả tại một nút thay đổi, đưa các nút **phụ thuộc vào kết quả đó** vào worklist. Khi kết quả không thay đổi, không cần tiếp tục truyền thông tin từ nút ấy. Đây là ý tưởng **“cập nhật nút bị ảnh hưởng thay vì tính lại mọi nút”**.

Ví dụ:

```java
static int price(boolean discount) {
    int amount;
    if (discount) {
        amount = 80;
    } else {
        amount = 100;
    }
    return amount + 5;
}
```

Hai nhánh tạo ra hai thông tin về `amount`. Điểm nối sau `if/else` phải kết hợp chúng. Nếu thông tin của nhánh `discount == true` thay đổi, cần xét lại điểm nối và các nút dùng `amount` sau đó. Nhánh `else` có thể không cần chạy lại nếu dữ liệu và cấu trúc của nó không đổi.

Bài này thuộc chương **Điểm cố định** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung tập trung vào cách tính kết quả phân tích mã nguồn/bytecode Java bằng CFG, luồng dữ liệu và diễn giải trừu tượng; cách hiểu cảnh báo, false positive; và cách dùng cơ chế truyền thông tin hợp lý trong IDE, build, CI. Kiến thức quan trọng nhất là phân biệt hai tình huống:

1. **Trong một lần phân tích trên CFG cố định:** chỉ đưa các nút cần cập nhật vào worklist đến khi đạt điểm cố định.
2. **Sau khi mã nguồn hoặc cấu hình thay đổi giữa hai lần phân tích:** phải xác định phần kết quả cũ nào còn hợp lệ, vô hiệu hóa (*invalidate*) phần phụ thuộc rồi tính lại đúng phạm vi bị ảnh hưởng. Việc này khó hơn vì thông tin cũ có thể cần bị **loại bỏ**, không chỉ được bổ sung.

Sau bài học, bạn có thể vẽ CFG, lập phương trình luồng dữ liệu, mô phỏng worklist, chỉ ra cách dừng khi trạng thái ổn định, xử lý vòng lặp, và giải thích khi nào việc tái sử dụng kết quả là an toàn.

## 2. Ba thành phần cốt lõi: đồ thị, trạng thái và hàm chuyển

Một bài toán phân tích dữ liệu tiến (*forward data-flow analysis*) có thể mô tả bằng:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Nút `n` | Một basic block hoặc điểm chương trình | Block `amount = 80` |
| Cạnh `p → n` | Khả năng luồng điều khiển truyền từ `p` sang `n` | Cạnh true của `if` |
| `IN[n]` | Thông tin trừu tượng trước nút `n` | `amount ∈ [80,100]` |
| `OUT[n]` | Thông tin trừu tượng sau nút `n` | `amount ∈ [85,105]` sau phép cộng, tùy vị trí |
| `F_n` | Hàm chuyển mô tả tác động của nút | `amount = 80` đưa khoảng của `amount` thành `[80,80]` |
| `join` (ký hiệu `⊔`) | Kết hợp thông tin từ những đường có thể tới cùng nút | `[80,80] ⊔ [100,100] = [80,100]` |

**Trạng thái trừu tượng** có thể là miền nullness (`NULL`, `NON_NULL`, `MAYBE_NULL`), miền khoảng số nguyên, miền hằng số, taint, tập tài nguyên chưa đóng hoặc tích của nhiều miền. Một bộ phân tích thực tế có thể theo dõi hàng trăm biến và đối tượng, nhưng công thức vẫn tương tự.

### Phương trình phân tích tiến

Với CFG một entry, có thể viết:

```text
IN[entry] = initialState
IN[n]     = join(OUT[p] với mọi p thuộc Pred(n)), n khác entry
OUT[n]    = F_n(IN[n])
```

`Pred(n)` là tập các nút đi ngay trước `n`; `Succ(n)` là tập các nút ngay sau `n`. Trong trường hợp cần xét riêng nhánh đúng/sai, thay `OUT[p]` bằng trạng thái đi qua **cạnh** `p → n`:

```text
IN[n] = join(EdgeTransfer(p,n,OUT[p]) với mọi p thuộc Pred(n))
```

Ví dụ sau `if (value != null)`, cạnh true có thể thu hẹp `value` từ `MAYBE_NULL` thành `NON_NULL`, còn cạnh false thành `NULL`. Bản thân việc chia cạnh đúng/sai là thông tin không nên làm mất.

**Điểm cố định (fixed point)** đạt được khi tính lại các phương trình không làm thay đổi trạng thái nào nữa (theo quy tắc so sánh của miền):

```text
IN_mới[n]  = IN_cũ[n]
OUT_mới[n] = OUT_cũ[n]
cho tất cả nút đang xét
```

Đây là trạng thái ổn định của *phép phân tích*, không có nghĩa giá trị tại các biến Java không bao giờ thay đổi lúc chương trình thực thi.

## 3. Ví dụ CFG có hai nhánh: nút nào thực sự phụ thuộc nút nào?

Xét phiên bản dễ tính tay của ví dụ ở đầu bài:

```java
static int price(boolean discount) {
    int amount;
    if (discount) {
        amount = 80;
    } else {
        amount = 100;
    }
    int total = amount + 5;
    return total;
}
```

CFG giản lược:

```text
       B0: entry
           |
           v
   B1: if (discount)
       /           \
    true           false
      v              v
 B2: amount=80   B3: amount=100
      \              /
       \            /
           v      v
     B4: total=amount+5
              |
              v
       B5: return total
              |
              v
           B6: exit
```

Trong miền khoảng số nguyên **minh họa** (tạm không xét overflow vì các giá trị ở đây nhỏ):

| Nút | Thông tin sau nút | Vì sao? |
| --- | --- | --- |
| `B2` | `amount = [80,80]` | Phép gán hằng |
| `B3` | `amount = [100,100]` | Phép gán hằng |
| `IN[B4]` | `amount = [80,100]` | Join thông tin của `B2` và `B3` |
| `OUT[B4]` | `total = [85,105]` | Cộng 5 lên khoảng của `amount` |
| `B5` | `total = [85,105]` | Truyền giá trị tới lệnh trả về |

Giá trị thực tế `total` ở lần chạy cụ thể chỉ có thể là 85 hoặc 105. Miền khoảng bảo thủ cho thêm các giá trị từ 86 đến 104 vì nó **không biểu diễn được khoảng trống** giữa hai giá trị rời.

Giả sử thay riêng `amount = 80` ở `B2` thành `amount = 90`:

```text
Trước: B2 [80,80]  -> B4 [80,100] -> total [85,105]
Sau:   B2 [90,90]  -> B4 [90,100] -> total [95,105]
```

`B3` vẫn trả `[100,100]`; hàm chuyển ở `B3` không đổi. Trong mô hình đơn giản này, chỉ cần xét lại `B2`, `B4`, `B5` và nút exit nếu báo cáo còn phụ thuộc kết quả. Không có lý do phân tích lại toàn bộ những block khác chỉ để xác nhận trạng thái của chúng vẫn bằng giá trị cũ — **miễn là** các giả định, tập cạnh và dependency đã được kiểm chứng là không đổi.

Đây chính là ý tưởng trung tâm của **lịch làm việc theo sự thay đổi thông tin**.

## 4. Worklist: hàng đợi những nút cần xử lý

Worklist là một **tập công việc chưa giải quyết**, thường được triển khai bằng queue, deque, priority queue hoặc một cấu trúc tập tránh trùng lặp. Ta không cần phải duyệt mọi nút trong mỗi vòng lặp toàn đồ thị.

Một thuật toán học tập cho phân tích tiến trên đồ thị cố định:

```text
for mỗi nút reachable n:
    IN[n]  = BOTTOM
    OUT[n] = BOTTOM

worklist = [entry]

while worklist không rỗng:
    n = lấy một nút khỏi worklist

    nếu n là entry:
        nextIn = initialState
    ngược lại:
        nextIn = JOIN(EdgeTransfer(p,n,OUT[p])
                      với mọi p thuộc Pred(n))

    nextOut = F_n(nextIn)

    IN[n] = nextIn

    nếu nextOut khác OUT[n]:
        OUT[n] = nextOut
        với mỗi s thuộc Succ(n):
            thêm s vào worklist nếu chưa có
```

**Đọc từng bước:**

1. Khởi tạo trạng thái trừu tượng ở các nút từ phần tử đáy (`BOTTOM`) theo mô hình **may-analysis khởi tạo từ dưới lên** đang dùng. Đây không phải công thức khởi tạo chung cho mọi must-analysis.
2. Chọn một nút đang chờ. Tính lại `IN[n]` từ **toàn bộ predecessor hiện có**, rồi tính `OUT[n]` qua hàm chuyển.
3. Nếu `OUT[n]` không đổi, các successor không cần chạy lại **vì nút này**: họ không nhận thông tin mới từ `n`.
4. Nếu `OUT[n]` đổi, đưa các successor vào hàng đợi. Một successor đã chờ thì chỉ cần giữ một bản trong worklist.
5. Lặp cho tới khi worklist rỗng. Nếu mọi dependency và hàm chuyển được mô hình đúng, không còn phương trình nào cần cập nhật.

Khi có các điều kiện rẽ nhánh, `EdgeTransfer` có thể tạo hai kết quả khác nhau trên hai cạnh xuất phát từ cùng một nút. Nếu chỉ so sánh `OUT[n]`, thuật toán trên giả định `EdgeTransfer` là **hàm xác định của `OUT[n]` và các cấu hình không đổi**; khi CFG, điều kiện cạnh hoặc rule thay đổi, phải đánh dấu nút/cạnh phụ thuộc là dirty và tính lại.

### “Đưa vào queue” không đồng nghĩa “trạng thái đã thay đổi”

Một nút được enqueue vì **có khả năng** kết quả của nó đổi. Khi chạy, phép join có thể cho cùng trạng thái cũ: lúc ấy không truyền tiếp. Ví dụ cả hai nhánh đã tạo `MAYBE_NULL`; thay trạng thái một nhánh từ `NULL` sang `MAYBE_NULL` vẫn có thể giữ kết quả join là `MAYBE_NULL`. Công cụ có thể dừng lan truyền ngay tại điểm join.

Ngược lại, một nút **không được enqueue** cần có lý do: mọi đầu vào mà nó phụ thuộc đều không đổi hoặc dependency đã được cập nhật đúng. Không được bỏ qua nút chỉ vì nó cách xa dòng mã bị sửa.

## 5. Lần theo worklist bằng một vết tính tay

Giả sử mỗi block trong `price` là một nút, worklist dùng FIFO và tránh trùng lặp. Ta bắt đầu với `[B0]`:

| Bước | Lấy khỏi worklist | Trạng thái mới quan trọng | Nút thêm vào queue |
| --- | --- | --- | --- |
| 1 | `B0` | Tạo trạng thái đầu | `B1` |
| 2 | `B1` | Truyền điều kiện theo hai cạnh | `B2, B3` |
| 3 | `B2` | `amount = [80,80]` | `B4` |
| 4 | `B3` | `amount = [100,100]` | `B4` đã chờ, không thêm trùng |
| 5 | `B4` | Join thành `[80,100]`, `total = [85,105]` | `B5` |
| 6 | `B5` | Truyền thông tin return | `B6` |
| 7 | `B6` | Trạng thái exit cập nhật | Không có successor |

Vết này phụ thuộc **thứ tự queue** và cách chia basic block. Nếu dùng stack/LIFO, `B4` có thể được xử lý trước `B3`; lúc đầu `IN[B4]` chỉ nhận dữ liệu từ `B2`, sau đó `B3` cập nhật làm `B4` phải chạy lại. Cả hai lịch xử lý đều hợp lệ nếu cơ chế thông báo thay đổi và điều kiện dừng đúng.

**Điều cần so sánh là điểm cố định cuối**, không phải số lượt xử lý của từng nút trong một lịch cụ thể. Lịch hiệu quả cố gắng giảm số lần xử lý lại do dữ liệu từ nhiều predecessor đến vào những thời điểm khác nhau.

### Tại sao không tính lại tất cả nút mỗi vòng?

Một cách làm đơn giản là:

```text
repeat:
    changed = false
    for n in tất cả nút:
        tính lại IN[n], OUT[n]
        nếu có đổi: changed = true
until not changed
```

Đoạn này đúng về ý tưởng khi áp dụng trong điều kiện thích hợp, nhưng nhiều nút **không liên quan** vẫn bị tính lại mỗi lượt. Worklist chỉ thăm các nút đang chờ và lan truyền kết quả khi có thay đổi. Trong đồ thị nhiều nhánh ít liên hệ nhau, điều này thường tiết kiệm đáng kể phép tính.

Tuy nhiên, worklist **không bảo đảm luôn nhanh hơn**: một đồ thị dày đặc với vòng lặp phụ thuộc mạnh có thể khiến nhiều nút được kích hoạt lặp lại. Chi phí quản lý queue, thứ tự xử lý và kích thước miền trừu tượng cũng quan trọng.

## 6. Vòng lặp: vì sao nút phải quay lại worklist?

Xét Java:

```java
static int countThree() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

CFG rút gọn:

```text
   L0: i = 0
       |
       v
   L1: i < 3 ? <-----------+
      /     \             |
   true    false          |
     |        |           |
     v        v           |
   L2: i++   L3: return i |
     |                    |
     +--------------------+
```

Header `L1` nhận thông tin từ `L0` và từ cạnh quay lại `L2 → L1`. Lần đầu phân tích, nó có thể chỉ biết `i = 0`. Sau khi xử lý thân vòng, `i` còn có thể bằng 1; tiếp theo là 2 và 3. Vì thế **L1 phải được đưa lại vào worklist** mỗi khi giá trị có thể đến từ back edge thay đổi.

Với miền khoảng và phép lọc trên cạnh `true`/`false`, một chuỗi minh họa hợp lý:

| Lần cập nhật header | Khoảng `i` tại `L1` | Giá trị tới thân vòng trên cạnh true | Dữ liệu từ `L2` quay lại |
| --- | --- | --- | --- |
| Ban đầu | `[0,0]` | `[0,0]` | `[1,1]` |
| Lần kế | `[0,1]` | `[0,1]` | `[1,2]` |
| Lần kế | `[0,2]` | `[0,2]` | `[1,3]` |
| Ổn định | `[0,3]` | `[0,2]` | `[1,3]` |

Ở điểm thoát `L3`, cạnh false của `i < 3` còn lại `i = [3,3]`. Kết quả thực tế là 3.

Thứ tự cập nhật có thể khác bảng tùy lịch worklist; điều bất biến cần kiểm tra là trạng thái cuối đủ bao phủ mọi đường đi và không thay đổi khi áp dụng lại các phép chuyển.

### Có phải cứ vòng lặp là cần chạy vô hạn?

Không. Nếu miền trừu tượng có **chiều cao hữu hạn** và các hàm chuyển phù hợp, chuỗi cập nhật tăng theo thứ tự lattice sẽ dừng sau hữu hạn bước. Tuy nhiên, miền khoảng trên số nguyên toán học với cận không giới hạn có thể có chuỗi:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ [0,3] ⊑ ...
```

Để tránh không hội tụ hoặc tốn quá nhiều lượt, công cụ có thể dùng **widening (nới rộng)**:

```text
[0,1] ▽ [0,2] = [0,+∞]   (ví dụ quy tắc widening trên khoảng)
```

Widening có thể làm mất độ chính xác nhưng giúp đạt một trạng thái bảo thủ ổn định. Sau đó có thể dùng *narrowing* hoặc điều kiện vòng để cải thiện xấp xỉ. Một giải thuật có widening thường tìm **xấp xỉ ổn định an toàn (post-fixpoint)**; không nhất thiết tìm được **điểm cố định bé nhất** của hệ phương trình ban đầu.

## 7. Tính đúng: khi nào worklist được phép dừng?

Điều kiện dừng không phải “đã quét qua tất cả các nút đúng một lần”. Nó là **không còn thay đổi cần truyền đến các nút phụ thuộc**.

Giả sử bài toán may-analysis dùng thứ tự `a ⊑ b` theo nghĩa “a chính xác ít nhất bằng b”, với `⊥` là trạng thái chưa có đường thực thi. Các giả định quan trọng:

1. **Hàm chuyển đơn điệu:** nếu `a ⊑ b` thì `F_n(a) ⊑ F_n(b)`. Mất chính xác ở đầu vào không được biến thành sự khẳng định quá mạnh ở đầu ra.
2. **Join hợp lệ:** khi nhiều đường tới cùng điểm, kết quả phải bao phủ các trạng thái từ mọi đường đó.
3. **Lịch công bằng:** nút được kích hoạt phải có cơ hội xử lý; không để một nhóm công việc chờ vô hạn.
4. **Hội tụ:** miền có chiều cao hữu hạn hoặc dùng widening/chiến lược dừng bảo đảm một xấp xỉ ổn định.
5. **Đồ thị và dependency đầy đủ theo mô hình:** mọi cạnh và tác dụng phụ cần xét đều được thể hiện; nếu thiếu cạnh ngoại lệ hoặc luồng dữ liệu qua một alias, hàng đợi đúng vẫn không cứu được mô hình sai.

Với phân tích đơn điệu khởi tạo thích hợp từ `⊥`, join và xử lý công bằng, worklist đi đến **điểm cố định bé nhất** trên miền hữu hạn thích hợp. Với một số **must-analysis**, phương trình dùng phép giao theo cách biểu diễn cụ thể và giá trị khởi tạo/chiều thứ tự có thể đảo lại; không áp dụng máy móc mã khởi tạo `BOTTOM` của ví dụ cho mọi bài toán.

**Soundness** (không bỏ sót hành vi thuộc phạm vi mô hình) là yêu cầu **khác** với việc thuật toán đã hội tụ: một chương trình có thể hội tụ đẹp nhưng vẫn sai nếu `F_n` bỏ qua side effect của lời gọi, alias của heap, tràn số nguyên Java hoặc xử lý ngoại lệ.

### Nhận biết lỗi triển khai worklist

| Hiện tượng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Queue rỗng nhưng trạng thái successor đã lỗi thời | Quên enqueue sau khi OUT predecessor đổi | Kiểm tra invariant trên mọi cạnh |
| Phân tích vòng lặp bị kẹt | Miền có chuỗi tăng dài/vô hạn, thiếu widening | Ghi vết trạng thái header qua các lượt |
| Báo lỗi chỉ xảy ra khi đổi thứ tự duyệt | Transfer/join sai, xử lý queue thiếu nút, giả định không đơn điệu | Chạy các thứ tự khác và đối chiếu phương trình |
| Tài nguyên tăng bất thường | Enqueue trùng lặp, tính lại trạng thái không đổi, miền quá lớn | Đếm số lần pop và số lần OUT thực sự đổi |
| Kết quả không bảo thủ | Thiếu một successor, alias, exception edge hoặc call target | So đồ thị và đường thực thi có thể xảy ra |

Một bước debug hiệu quả là in **nút đang được pop, IN cũ/mới, OUT cũ/mới, các successor được thêm vào** trên một CFG nhỏ. Lệnh debug cần được loại khỏi pipeline thông thường hoặc bật có kiểm soát.

## 8. Tối ưu thứ tự xử lý mà vẫn giữ kết quả

Worklist có nhiều biến thể:

| Chiến lược | Cách hoạt động | Ưu/nhược điểm |
| --- | --- | --- |
| FIFO queue | Xử lý theo thứ tự đến | Dễ hiểu, dễ kiểm chứng; có thể xử lý join sớm |
| LIFO stack | Ưu tiên công việc thêm gần đây | Đơn giản; số lần chạy lại phụ thuộc đồ thị |
| Reverse postorder (RPO) | Ưu tiên nút theo thứ tự gần chiều truyền tiến của CFG | Thường hữu ích cho phân tích tiến, nhất là ngoài vòng lặp |
| Priority theo độ sâu vòng/SCC | Tập trung xử lý các thành phần liên thông mạnh | Hữu ích khi nhiều vòng phụ thuộc nhau |
| Worklist tránh trùng | Một nút chỉ có một mục chờ tại một thời điểm | Giảm số lần pop dư thừa |

**Strongly connected component (SCC)** là tập nút mà mỗi nút có đường tới mọi nút khác trong cùng tập; vòng lặp tạo các SCC không tầm thường. Phân tích từng SCC và truyền kết quả sang phần đồ thị phía sau thường giúp tách vùng cần lặp khỏi những vùng tuyến tính đã ổn định.

**Reverse postorder không phải phép màu.** Với vòng lặp, các nút vẫn có thể cần được thăm lại. Việc chọn chiến lược nên dựa trên hồ sơ thực nghiệm: số lượt chạy transfer, số lần thay đổi trạng thái và thời gian tổng, thay vì chọn theo tên thuật toán.

Nếu công cụ dùng phân tích **lùi (backward analysis)**, hướng ưu tiên cũng cần đổi cho phù hợp với hướng phụ thuộc.

## 9. Phân tích lùi: cập nhật predecessor thay vì successor

Không phải mọi phân tích luồng dữ liệu đều đi từ entry tới exit. Ví dụ **liveness** hỏi biến nào còn có thể được dùng trước khi bị ghi đè, nên thường được giải theo chiều từ nơi dùng về nơi định nghĩa.

Với tập biến:

```text
OUT[n] = union(IN[s] với mọi s thuộc Succ(n))
IN[n]  = USE[n] union (OUT[n] minus DEF[n])
```

Ví dụ:

```java
int count = 1;
int total = count + 5;
System.out.println(total);
```

Tại lệnh `System.out.println(total)`, `total` được **sử dụng**, nên liveness truyền nhu cầu về `total` ngược tới phép gán `total = count + 5`. Phép gán này lại cần `count`, nên nhu cầu đi tiếp về phía lệnh gán `count = 1`.

Vì vậy khi trạng thái `IN[n]` của một nút thay đổi trong phân tích lùi, những **predecessor** phụ thuộc vào nó phải được đưa vào worklist. Quy tắc “luôn enqueue successor” chỉ đúng với hướng tiến của ví dụ trước.

| Hướng phân tích | Trạng thái truyền theo | Khi kết quả nguồn thay đổi, kích hoạt |
| --- | --- | --- |
| Tiến, ví dụ nullness/constant propagation | `OUT[p] → IN[n]` trên cạnh `p → n` | **Successor** |
| Lùi, ví dụ liveness | `IN[s] → OUT[n]` theo chiều ngược cạnh | **Predecessor** |

Khi nói “nút bị ảnh hưởng”, luôn cần hỏi **ai đang đọc kết quả của ai**, chứ không chỉ nhìn cạnh CFG theo một chiều cố định.

## 10. Một lần giải worklist và phân tích tăng dần sau chỉnh sửa là hai bài toán

Thuật toán ở mục 4 giải một **hệ phương trình cố định**, ban đầu các nút chưa có kết quả. Nếu source code đổi, các phương trình, graph, dependency và thậm chí toàn bộ kiểu/symbol có thể đổi. Dùng lại trạng thái cũ mà không kiểm tra có thể cho kết quả sai.

Hãy xét một thay đổi ở nhánh:

```text
Phiên bản cũ:
  B2: amount = 80   -> [80,80]
  B3: amount = 100  -> [100,100]
  B4: join          -> [80,100]

Phiên bản mới:
  B2: amount = 90   -> [90,90]
  B3: amount = 100  -> [100,100]
  B4: join          -> [90,100]
```

Nếu chỉ lấy `IN_cũ[B4] ⊔ OUT_mới[B2]`:

```text
[80,100] ⊔ [90,90] = [80,100]   // Vẫn giữ khả năng 80 lỗi thời
```

Đây là kết quả **bảo thủ nhưng kém chính xác**; ta không loại bỏ được dữ liệu từ phiên bản cũ. Một cách đúng hơn là **tính lại `IN[B4]` từ các đầu vào predecessor đang hợp lệ**:

```text
IN_mới[B4] = OUT_mới[B2] ⊔ OUT_mới[B3]
           = [90,90] ⊔ [100,100]
           = [90,100]
```

Thêm vào đó, nếu một nhánh bị xóa, một kiểm tra trở nên nghiêm ngặt hơn hoặc một đường gọi biến mất, kết quả cũ có thể chứa **những khả năng không còn tồn tại**. Nếu một cảnh báo đã hết hiệu lực nhưng công cụ giữ dữ liệu cũ không loại được, người dùng có thể gặp **false positive do cache lỗi thời**.

### Quy trình tái tính tăng dần có kiểm soát

Một thiết kế tổng quát có thể làm:

1. **Xác định thay đổi:** phương thức, block, cạnh CFG, symbol, kiểu, lời gọi, dependency hoặc rule configuration nào thay đổi.
2. **Ánh xạ lại phần không đổi:** giữ các nút và kết quả cũ chỉ khi danh tính/ngữ nghĩa của chúng vẫn được xác nhận là tương ứng.
3. **Đánh dấu dirty:** nút có hàm chuyển/đầu vào thay đổi và các phần phụ thuộc trực tiếp, kể cả phía caller nếu phân tích liên thủ tục.
4. **Vô hiệu hóa khi cần:** loại bỏ trạng thái không còn hợp lệ, đặc biệt khi xóa một nguồn dữ liệu hoặc cạnh trước đó.
5. **Tính lại từ dữ liệu hiện hành:** áp dụng join cho tất cả predecessor hiện tại và truyền theo chiều phụ thuộc; đối với vòng lặp, tính lại toàn bộ vùng liên quan nếu việc giữ trạng thái cũ không an toàn.
6. **Xác minh điểm dừng:** mọi phương trình chịu ảnh hưởng đã ổn định; báo cáo kết quả gắn với đúng commit và cấu hình.

**Quan trọng:** đây là mô hình thiết kế, không phải cam kết rằng mọi IDE hoặc công cụ phân tích Java đều triển khai incremental analysis theo đúng sáu bước này. Một công cụ có thể chọn phân tích lại trọn vẹn một phương thức, một SCC, một mô-đun hoặc toàn dự án để bảo đảm tính đúng đắn.

### Vì sao chu trình SCC đặc biệt khó khi xóa thông tin?

Trong vòng lặp, trạng thái tại header nhận dữ liệu từ **chính vùng vòng lặp**. Nếu trước đó có một khả năng đi vào vòng và sau chỉnh sửa khả năng ấy biến mất, giá trị lỗi thời có thể tự lan truyền qua cạnh quay lại, khiến thuật toán join thuần túy không loại bỏ được nó. Vì vậy một chiến lược bảo thủ là **reset trạng thái của SCC bị ảnh hưởng và giải lại SCC từ đầu vào bên ngoài hiện hành**, rồi truyền sự thay đổi ra các nút phía sau.

Điểm này khác với worklist ở một lượt phân tích cố định, nơi phép cập nhật thường chỉ **tăng** theo thứ tự lattice từ `⊥`. Trong sửa mã tăng dần, trạng thái đúng mới có thể **hẹp hơn hoặc rộng hơn** kết quả cũ; không được giả định phép cập nhật luôn tăng.

## 11. Phụ thuộc không chỉ là cạnh CFG

Trong một phương thức Java, cạnh CFG chỉ ra đường chuyển điều khiển, nhưng kết quả phân tích còn phụ thuộc:

- **Định nghĩa–sử dụng (def-use):** một phép gán trước đó làm thay đổi dữ liệu được đọc tại nút khác.
- **Alias trên heap:** `a.field = ...` có thể ảnh hưởng phép đọc `b.field` nếu `a` và `b` có thể trỏ cùng đối tượng.
- **Lời gọi hàm:** phương thức được gọi có thể trả giá trị khác, sửa tham số mutable, trường static hoặc ném ngoại lệ.
- **Đa hình và call graph:** thay đổi lớp con, interface hay classpath có thể thêm/bớt phương thức đích của một lời gọi.
- **Generated code, annotation processor và kiểu:** symbol/type resolution thay đổi có thể làm nhiều quy tắc phía sau khác kết quả.
- **Cấu hình phân tích:** version công cụ, bộ rule, mô hình thư viện, mức nhạy đường đi và policy bảo mật.

Ví dụ:

```java
class Counter {
    int value;
}

static void increase(Counter c) {
    c.value++;
}

static int read(Counter a, Counter b) {
    increase(a);
    return b.value;
}
```

Nếu `a` và `b` có thể là **cùng một đối tượng**, thay đổi hiệu ứng của `increase` có thể thay đổi kết quả `b.value` mà không có phép gán trực tiếp vào biến `b`. Một bộ phân tích tăng dần dựa thuần vào “tên biến nào được viết tại dòng vừa sửa” có thể bỏ sót dependency qua alias.

Do vậy, **đúng dependency graph** quan trọng không kém thuật toán queue. Khi chưa đủ thông tin để xác định vùng ảnh hưởng một cách an toàn, phân tích lại phạm vi lớn hơn là lựa chọn hợp lý.

## 12. Ảnh hưởng đến chất lượng cảnh báo

Trong hệ thống phân tích tĩnh, tính nhanh là hữu ích vì IDE cần phản hồi sau khi gõ mã, build cục bộ cần phản hồi sau chỉnh sửa và CI cần kiểm tra pull request. Tuy nhiên, **kết quả được tái sử dụng sai có thể nguy hiểm hơn việc chạy chậm**.

| Tình huống | Ảnh hưởng có thể có | Cách đọc/kiểm chứng |
| --- | --- | --- |
| Một kiểm tra null mới làm đường nguy hiểm bất khả thi | Cảnh báo cũ nên được xem lại | Tính lại CFG và trạng thái đúng trên nhánh |
| Thêm lời gọi sửa trường qua alias | Có thể phát sinh nullness/range mới | Xét side effect, call graph, alias |
| Xóa một nhánh nhưng cache vẫn giữ kết quả từ nhánh ấy | Cảnh báo thừa, false positive do kết quả cũ | Vô hiệu hóa kết quả từ predecessor đã mất |
| Thêm một nhánh tới sink bảo mật | Có thể xuất hiện đường taint mới | Cập nhật CFG, nguồn, phép truyền và sink |
| Đổi phiên bản thư viện/annotation processor | Symbol và call target có thể khác | Kiểm tra classpath/generated code và phạm vi phân tích |
| Khác bộ rule giữa IDE và CI | Cảnh báo có thể không khớp | So version, cấu hình, ngưỡng và baseline |

**False positive** là cảnh báo không phản ánh lỗi có thể xảy ra theo ngữ cảnh đã xác minh; **false negative** là lỗi thực thuộc phạm vi quan tâm nhưng công cụ bỏ sót. Bên cạnh giới hạn vốn có của phép xấp xỉ (ví dụ miền khoảng gom hai nhánh thành `[80,100]`), cơ chế incremental không chính xác có thể tạo thêm cả hai loại sai sót.

Một cảnh báo nên được đánh giá bằng **đường đi, trạng thái tại vị trí nguy hiểm, điều kiện cần để kích hoạt và bằng chứng thực tế**. Không nên suppress chỉ vì “mình đã sửa đoạn mã đó”; cần xác nhận cảnh báo còn thuộc phiên bản mã hiện hành và đã được quét bằng cấu hình phù hợp.

## 13. Tích hợp vào IDE, build, CI: nơi cơ chế worklist tạo giá trị

| Môi trường | Mục tiêu vận hành | Điều cần lưu ý |
| --- | --- | --- |
| **IDE** | Phản hồi sớm sau sửa một vùng mã nhỏ | Có thể phân tích tăng dần, nhưng cache phải được vô hiệu hóa đúng khi dependency đổi |
| **Build cục bộ** | Kết quả có thể tái lập trước khi tạo PR | Dùng cùng JDK, plugin, rule set, classpath; biết lúc nào cần full analysis |
| **CI** | Gắn báo cáo với đúng commit và bảo vệ nhánh chung | Đảm bảo cache theo version/config, lưu kết quả, phân biệt mã mới và baseline |

Các công cụ Java phổ biến có đặc điểm khác nhau: SpotBugs phân tích bytecode sau compile, PMD phân tích mã nguồn/AST theo các quy tắc, Error Prone làm việc trong quá trình biên dịch Java, còn nền tảng như SonarQube có thể tổng hợp cảnh báo và áp dụng quality gate. **Không tự kết luận** rằng một công cụ cụ thể dùng đúng thuật toán worklist mô tả trong bài: cách triển khai nội bộ có thể khác theo phiên bản và quy tắc.

Trong pipeline, thay đổi code có thể kéo theo thay đổi bytecode hoặc call graph; so sánh báo cáo giữa hai lần chạy cần ghi **commit, JDK, phiên bản analyzer, rule set, phạm vi source/test, dependency** và điều kiện cache. Một bản build sạch đầy đủ trên cùng commit/cấu hình có thể được dùng làm **đối chứng** khi nghi ngờ báo cáo tăng dần bị lỗi thời.

**Chặn chỉ cảnh báo mới** là một chính sách quản lý chất lượng mã (baseline/differential analysis); nó không tự động đồng nghĩa với việc chỉ phân tích các block mới. Để biết cảnh báo nào *mới*, nhiều công cụ vẫn cần hiểu mã cũ, những đường gọi liên quan hoặc một baseline đáng tin.

## 14. Thực hành: quan sát và tối ưu một worklist

### Bài A — Tính tay với đồ thị hình thoi

Vẽ lại CFG `B0–B6` ở mục 3, ghi vào bảng:

1. `Pred` và `Succ` của mỗi nút.
2. `OUT[B2]`, `OUT[B3]`, `IN[B4]` và khoảng `total` sau `B4`.
3. Thứ tự enqueue/dequeue theo FIFO với một tập tránh enqueue trùng.
4. Nếu đổi `B2` thành `amount = 90`, hãy liệt kê các nút cần xem lại và các nút có thể giữ kết quả cũ, đồng thời nêu **giả định** cho phép giữ nguyên.

**Đối chiếu:** `IN[B4].amount = [80,100]` ở phiên bản cũ; thành `[90,100]` ở phiên bản mới. `B3` không đổi nếu hàm chuyển, CFG và các phụ thuộc đầu vào của nó đều không đổi.

### Bài B — Hai lịch worklist, một điểm cố định

Với cùng CFG, mô phỏng:

- FIFO: `B2` và `B3` được xử lý trước khi `B4`.
- LIFO hoặc một thứ tự khiến `B4` được xử lý sau `B2` nhưng trước `B3`.

Ghi số lần `B4` phải được xử lý, các lần `OUT[B4]` đổi và kết quả cuối. Giải thích vì sao khác số lần làm việc **không có nghĩa** phép phân tích cuối khác nhau.

### Bài C — Vòng lặp và fixed point

Với `countThree`:

1. Xác định cạnh quay lại và predecessor của header.
2. Ghi một chuỗi cập nhật của khoảng `i` tại header.
3. Giải thích vì sao `L1` phải được enqueue lại khi trạng thái từ `L2` đổi.
4. Kiểm tra trạng thái sau cùng của cạnh false và giải thích kết quả `return i`.
5. Thử thay điều kiện bằng `i < limit` với `limit` là tham số, giải thích vì sao độ dài chuỗi cập nhật hoặc nhu cầu widening có thể khác.

### Bài D — Tái sử dụng kết quả cũ sau sửa mã

Giả sử `B2` đổi từ 80 thành 90 nhưng analyzer còn lưu `IN_cũ[B4] = [80,100]`. Hãy tính hai biểu thức:

```text
Sai về độ chính xác:
old[B4] ⊔ new[B2]

Đúng để tái tính theo đầu vào hiện hành:
new[B2] ⊔ unchanged[B3]
```

Nêu cách xử lý nếu **xóa hẳn** cạnh `B3 → B4`. Sau đó mở rộng câu trả lời cho trường hợp `B4` là header của vòng lặp và trạng thái cũ có thể đi vòng lại.

**Đối chiếu:** không được giữ thông tin từ predecessor đã bị xóa. Với vòng có SCC bị ảnh hưởng, có thể cần reset và giải lại vùng tương ứng.

### Bài E — Phân tích tiến so với phân tích lùi

Với đoạn:

```java
int count = 1;
int total = count + 5;
System.out.println(total);
```

Giải thích tại sao:

- Constant propagation từ `count = 1` đi **về phía lệnh sử dụng**.
- Liveness từ `System.out.println(total)` đi **ngược về các định nghĩa**.
- Một worklist chung không thể cố định quy tắc enqueue successor cho mọi phân tích.

### Bài F — Đọc một cảnh báo và kiểm tra tính tái lập

Chọn một cảnh báo **có thật** xuất hiện trong công cụ phân tích Java của dự án. Ghi mã rule, vị trí, commit và điều kiện kích hoạt; đọc đường đi và trạng thái liên quan. Nếu IDE/CI cho hai kết quả khác nhau, hãy so sánh JDK, classpath, cấu hình, cache và phiên bản công cụ trước khi kết luận.

Nếu không có cảnh báo nào ở ví dụ hiện tại, ghi nhận điều đó; **không dựng dữ liệu giả** để minh họa “công cụ đã báo”. Có thể đối chiếu kết quả phân tích tăng dần với một lần phân tích sạch để kiểm tra tính nhất quán khi công cụ hỗ trợ.

### Phiếu tự đánh giá

| Tiêu chí | Hoàn thành khi |
| --- | --- |
| Xác định vùng ảnh hưởng | Biết predecessor/successor và hướng phụ thuộc của phân tích |
| Tính join | Tái tính đúng `IN[B4]` từ dữ liệu của mọi predecessor còn hiệu lực |
| Worklist | Mô phỏng được enqueue khi kết quả đổi và dừng khi ổn định |
| Vòng lặp | Lý giải được lượt tính lại header và vai trò widening khi cần |
| Incremental update | Phân biệt được thay đổi một lần chạy với thay đổi source giữa hai lần chạy |
| Độ chính xác | Nhận diện nguy cơ kết quả cũ gây cảnh báo thừa hoặc bỏ sót |
| Áp dụng dự án | Gắn được kết quả phân tích với đúng commit, công cụ và cấu hình |

## 15. Các ngộ nhận cần tránh

1. **“Worklist chỉ cần chạy mỗi nút một lần.”** Sai với vòng lặp hoặc predecessor đến sau: một nút có thể phải xử lý nhiều lần.
2. **“Nút được enqueue chắc chắn sẽ đổi kết quả.”** Không: join có thể cho đúng trạng thái cũ.
3. **“Chỉ cần truyền trạng thái mới bằng cách join với cache cũ.”** Không đúng khi thông tin cũ cần **thu hẹp hoặc loại bỏ** sau chỉnh sửa/xóa đường đi.
4. **“Thay một dòng thì chỉ cần phân tích đúng dòng đó.”** Lời gọi, alias, kiểu, CFG và phụ thuộc có thể lan xa.
5. **“Một rule chạy nhanh hơn nghĩa là chính xác hơn.”** Tốc độ và độ chính xác là các tiêu chí khác nhau.
6. **“Worklist rỗng luôn đồng nghĩa phân tích sound.”** Chỉ đúng về ổn định phương trình đã dựng; mô hình có thể thiếu hành vi thực.
7. **“Thứ tự duyệt quyết định kết luận đúng/sai.”** Với giải thuật đơn điệu đúng và đủ điều kiện hội tụ, thứ tự chỉ ảnh hưởng số lần xử lý; chính sách widening có thể ảnh hưởng độ chính xác của xấp xỉ.
8. **“Phân tích lùi cũng chỉ enqueue successor.”** Nó thường truyền thông tin theo cạnh ngược, nên cần xem predecessor.
9. **“Baseline cảnh báo mới có nghĩa chỉ quét dòng mới.”** Baseline là chính sách so sánh kết quả; vùng phân tích có thể rộng hơn nhiều.
10. **“Không có cảnh báo sau một lần quét tăng dần nghĩa là chắc chắn an toàn.”** Kết quả còn phụ thuộc coverage, rule, cấu hình và việc vô hiệu hóa cache.

## 16. Câu hỏi tự kiểm tra cuối bài

1. Trong `IN[n] = ⊔ OUT[p]`, `p` chạy qua tập nào? Vì sao phải lấy tất cả predecessor thay vì chỉ predecessor vừa thay đổi?
2. Một nút có `OUT` không đổi sau khi xử lý, vì sao có thể không enqueue successor của nó?
3. Sự khác nhau giữa **lần xử lý một nút** và **lần thay đổi OUT của nút** là gì?
4. Trên CFG hình thoi, vì sao có thể kết hợp hai nhánh tại `B4` nhưng không cần tính lại `B3` sau khi chỉ sửa `B2`, nếu các giả định khác giữ nguyên?
5. Khi nào cạnh `L2 → L1` làm header `L1` được xử lý lại trong ví dụ vòng lặp?
6. Với miền khoảng có thể tăng mãi, widening giải quyết vấn đề gì và đổi lại mất điều gì?
7. Vì sao kết quả từ một predecessor bị xóa không được tiếp tục tham gia join tại điểm nối?
8. Sau khi sửa mã trong SCC, tại sao một chiến lược chỉ cộng thêm thông tin bằng join có thể giữ khả năng không còn xảy ra?
9. Quy tắc kích hoạt nút trong phân tích liveness khác phân tích nullness tiến như thế nào?
10. Nếu SpotBugs/PMD/Error Prone trong build và cảnh báo IDE không trùng nhau, những khác biệt cấu hình hoặc dependency nào phải xác minh trước?

**Ghi nhớ:** Trong một hệ phương trình luồng dữ liệu, **chỉ những thay đổi có thể tác động đến kết quả của nút phụ thuộc mới cần được lan truyền**. Worklist tận dụng quy tắc này để giải đến điểm cố định mà không quét lại mọi nút sau mỗi cập nhật. Khi **chính chương trình thay đổi**, phải bổ sung cơ chế phát hiện dependency, vô hiệu hóa trạng thái cũ và tái tính vùng chịu ảnh hưởng; làm đúng những bước ấy mới đem lại kết quả phân tích tĩnh Java vừa nhanh vừa đáng tin để sử dụng trong IDE, build và CI.
