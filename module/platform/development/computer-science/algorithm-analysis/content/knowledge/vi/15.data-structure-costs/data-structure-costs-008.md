# Heap: thêm, lấy cực trị, đổi ưu tiên và xây từ dưới lên

Heap là cấu trúc dữ liệu thường dùng để triển khai hàng đợi ưu tiên. Nó cho phép truy cập phần tử có độ ưu tiên cao nhất hoặc thấp nhất ngay tại đỉnh, đồng thời hỗ trợ thêm phần tử và lấy phần tử cực trị trong thời gian \(O(\log n)\). Điểm quan trọng là heap không duy trì thứ tự đầy đủ như cây tìm kiếm nhị phân; nó chỉ duy trì quan hệ thứ tự giữa cha và các con. Nhờ yêu cầu yếu hơn này, heap có thể được lưu gọn trong một mảng.

Bài học tập trung vào heap nhị phân, bao gồm thêm phần tử, lấy cực trị, đổi ưu tiên của một phần tử đã biết vị trí và xây heap từ một mảng chưa có thứ tự. Ta cũng phân tích vì sao các thao tác cập nhật có thời gian \(O(\log n)\), trong khi thuật toán xây heap từ dưới lên chỉ cần \(O(n)\), không phải \(O(n\log n)\).

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tính chất hình dạng và tính chất thứ tự của heap.
- Mô tả min-heap, max-heap và cách biểu diễn heap nhị phân bằng mảng.
- Tính chỉ số cha, con trái và con phải trong mảng đánh chỉ số từ 0.
- Thực hiện thao tác xem cực trị, thêm phần tử và lấy cực trị.
- Giải thích cách đổi ưu tiên và chọn hướng điều chỉnh lên hoặc xuống.
- Phân biệt cập nhật một phần tử đã biết chỉ số với tìm phần tử theo giá trị.
- Xây heap từ dưới lên bằng thao tác sift-down.
- Chứng minh thời gian xây heap là \(O(n)\) bằng cách đếm số nút theo chiều cao.
- Chọn cách xây heap phù hợp với đầu vào và yêu cầu sử dụng.
- Nhận biết các lỗi thường gặp về chỉ số, thứ tự ưu tiên, phần tử trùng và cập nhật vị trí.

## 2. Heap là gì?

Heap nhị phân là một cây nhị phân gần hoàn chỉnh thỏa mãn tính chất heap-order.

Một cây nhị phân gần hoàn chỉnh có các tầng, trong đó mọi tầng trừ tầng cuối đều được lấp đầy; các nút ở tầng cuối được xếp liên tiếp từ trái sang phải. Hình dạng này giúp lưu cây trong một mảng mà không cần con trỏ cho từng nút.

Tính chất heap-order quy định quan hệ giữa một nút và các con của nó:

- **Min-heap:** khóa của nút cha nhỏ hơn hoặc bằng khóa của mỗi nút con.
- **Max-heap:** khóa của nút cha lớn hơn hoặc bằng khóa của mỗi nút con.

Với min-heap, phần tử nhỏ nhất luôn nằm ở gốc. Với max-heap, phần tử lớn nhất luôn nằm ở gốc.

### 2.1. Heap không phải cây tìm kiếm nhị phân

Trong cây tìm kiếm nhị phân, các khóa ở cây con trái và phải phải thỏa một quy tắc so sánh với nút cha. Quy tắc đó hỗ trợ tìm kiếm một khóa cụ thể.

Trong heap, ta chỉ biết cha có độ ưu tiên không thấp hơn các con theo quy ước của heap. Không có đảm bảo rằng mọi phần tử ở cây con trái nhỏ hơn mọi phần tử ở cây con phải, hoặc ngược lại.

Ví dụ, mảng sau là một min-heap hợp lệ:

\[
[2,5,3,9,8,7,4].
\]

Ta có thể kiểm tra từng cặp cha-con:

- \(2\le 5\) và \(2\le 3\).
- \(5\le 9\) và \(5\le 8\).
- \(3\le 7\) và \(3\le 4\).

Tuy nhiên, mảng không được sắp xếp tăng dần. Heap chỉ bảo đảm phần tử cực trị nằm ở gốc, không bảo đảm thứ tự toàn phần.

### 2.2. Hai tính chất phải được duy trì

Mỗi thao tác cập nhật heap phải bảo toàn cả hai tính chất:

1. **Tính chất hình dạng:** cây vẫn gần hoàn chỉnh.
2. **Tính chất thứ tự:** mọi nút cha vẫn thỏa quan hệ heap-order với các con.

Thêm phần tử phải đặt nó vào vị trí trống tiếp theo ở tầng cuối để giữ hình dạng. Lấy phần tử gốc phải thay bằng nút cuối cùng rồi điều chỉnh thứ tự. Đổi ưu tiên không làm thay đổi hình dạng, nhưng có thể phá vỡ thứ tự ở phía cha hoặc phía con.

## 3. Biểu diễn heap bằng mảng

Vì cây gần hoàn chỉnh, ta lưu các nút theo thứ tự từng tầng, từ trái sang phải, trong một mảng \(A\).

Với chỉ số bắt đầu từ 0, nút ở vị trí \(i\) có:

\[
\operatorname{parent}(i)=\left\lfloor\frac{i-1}{2}\right\rfloor
\quad (i>0),
\]

\[
\operatorname{left}(i)=2i+1,
\qquad
\operatorname{right}(i)=2i+2.
\]

Nếu chỉ số con không nhỏ hơn kích thước mảng, nút con tương ứng không tồn tại.

Ví dụ với mảng:

\[
A=[2,5,3,9,8,7,4],
\]

ta có:

| Chỉ số | Giá trị | Cha | Con trái | Con phải |
|---:|---:|---:|---:|---:|
| 0 | 2 | Không có | 1 (5) | 2 (3) |
| 1 | 5 | 0 (2) | 3 (9) | 4 (8) |
| 2 | 3 | 0 (2) | 5 (7) | 6 (4) |
| 3 | 9 | 1 (5) | Không có | Không có |

Với \(n\) phần tử, các nút không có con là các vị trí từ \(\lfloor n/2\rfloor\) đến \(n-1\). Do đó, nút trong cùng cuối cùng có thể bắt đầu xử lý từ:

\[
\left\lfloor\frac n2\right\rfloor-1.
\]

Đây là điểm bắt đầu của thuật toán xây heap từ dưới lên.

### 3.1. Chiều cao heap

Một heap có \(n\) nút có chiều cao:

\[
h=\lfloor\log_2 n\rfloor.
\]

Vì mỗi tầng tăng gấp đôi số nút tối đa, chiều cao tăng theo logarit của số phần tử.

Một đường đi từ gốc đến lá có độ dài tối đa \(O(\log n)\). Các thao tác sift-up và sift-down chỉ đi dọc theo một đường như vậy, nên có thể hoàn thành trong \(O(\log n)\).

## 4. Xem phần tử cực trị

Trong min-heap, phần tử nhỏ nhất ở vị trí 0:

\[
\operatorname{min}(A)=A[0].
\]

Trong max-heap, phần tử lớn nhất ở vị trí 0:

\[
\operatorname{max}(A)=A[0].
\]

Vì vậy, thao tác xem cực trị không cần duyệt cây và có thời gian:

\[
T_{\text{peek}}(n)=\Theta(1).
\]

Thao tác này không xóa phần tử khỏi heap và không làm thay đổi cấu trúc.

Nếu heap rỗng, không tồn tại phần tử cực trị. Cài đặt phải xác định hành vi rõ ràng, chẳng hạn trả về trạng thái rỗng, giá trị tùy chọn hoặc phát sinh lỗi phù hợp với ngôn ngữ lập trình.

## 5. Thêm phần tử: sift-up

Để thêm một khóa \(x\) vào heap:

1. Đặt \(x\) vào cuối mảng, tức vị trí trống tiếp theo theo thứ tự tầng.
2. So sánh nó với nút cha.
3. Nếu quan hệ heap-order bị vi phạm, đổi chỗ hai nút.
4. Tiếp tục kiểm tra ở vị trí mới cho đến khi không còn vi phạm hoặc đã tới gốc.

Quá trình di chuyển một nút lên phía gốc được gọi là **sift-up** hoặc **bubble-up**.

### 5.1. Sift-up trong min-heap

Với min-heap, nếu khóa ở vị trí \(i\) nhỏ hơn khóa cha, ta đổi chỗ chúng. Dừng khi:

- \(i=0\), tức nút đã lên gốc; hoặc
- \(A[\operatorname{parent}(i)]\le A[i]\).

Mã giả:

~~~text
sift_up(A, i):
    while i > 0:
        p = (i - 1) // 2
        if A[p] <= A[i]:
            break
        swap(A[p], A[i])
        i = p
~~~

Thao tác thêm:

~~~text
insert_min_heap(A, x):
    append x to A
    sift_up(A, length(A) - 1)
~~~

Với max-heap, điều kiện so sánh đảo lại: đổi chỗ khi khóa con lớn hơn khóa cha.

### 5.2. Ví dụ thêm phần tử

Bắt đầu với min-heap:

\[
[2,5,3,9,8,7,4].
\]

Thêm khóa \(1\). Đầu tiên đặt \(1\) vào cuối:

\[
[2,5,3,9,8,7,4,1].
\]

Vị trí 7 có cha ở vị trí:

\[
\left\lfloor\frac{7-1}{2}\right\rfloor=3.
\]

Cha có giá trị 9. Vì \(1<9\), đổi chỗ:

\[
[2,5,3,1,8,7,4,9].
\]

Nút \(1\) hiện ở vị trí 3; cha của nó ở vị trí 1 có giá trị 5. Vì \(1<5\), tiếp tục đổi:

\[
[2,1,3,5,8,7,4,9].
\]

Cha tiếp theo là gốc có giá trị 2. Vì \(1<2\), đổi lần nữa:

\[
[1,2,3,5,8,7,4,9].
\]

Nút mới đã đến gốc. Cả hình dạng gần hoàn chỉnh và tính chất min-heap đều được bảo toàn.

### 5.3. Phân tích thời gian thêm

Việc thêm phần tử vào cuối mảng có thời gian \(O(1)\) khấu hao trong mô hình mảng động. Sift-up đi lên tối đa bằng chiều cao heap:

\[
h=O(\log n).
\]

Vì vậy:

\[
T_{\text{insert}}(n)=O(\log n).
\]

Trong trường hợp xấu, khóa mới có thể phải đi từ lá lên gốc, nên cận trên là chặt:

\[
T_{\text{insert}}(n)=\Theta(\log n).
\]

Nếu mảng động phải cấp phát lại, một lần thêm riêng lẻ có thể tốn \(O(n)\) do sao chép mảng; nhưng chi phí đó được phân tích khấu hao trên chuỗi thao tác thêm. Chi phí điều chỉnh heap vẫn là \(O(\log n)\).

## 6. Lấy phần tử cực trị: sift-down

Với min-heap, thao tác lấy cực trị loại bỏ phần tử nhỏ nhất ở gốc. Không thể chỉ xóa vị trí 0 trong mảng vì các phần tử phía sau sẽ phải dịch chuyển và hình dạng cây bị phá vỡ.

Cách thực hiện:

1. Lưu giá trị ở gốc để trả về.
2. Lấy phần tử cuối mảng và đặt nó vào gốc.
3. Xóa vị trí cuối, vì phần tử đó đã được chuyển lên gốc.
4. So sánh nút ở gốc với các con.
5. Nếu một con nhỏ hơn nút cha, đổi chỗ với **con nhỏ hơn**.
6. Tiếp tục ở vị trí mới cho đến khi tính chất min-heap được khôi phục.

Quá trình di chuyển một nút xuống dưới được gọi là **sift-down** hoặc **heapify-down**.

### 6.1. Vì sao phải đổi với con nhỏ hơn?

Trong min-heap, nút cha phải không lớn hơn cả hai con. Giả sử nút hiện tại có giá trị 8, con trái là 3 và con phải là 5.

Nếu đổi 8 với con trái 3, nút 3 lên cha và thỏa thứ tự với cả hai con. Nút 8 đi xuống vị trí con trái; ta tiếp tục kiểm tra các con của nó.

Nếu thay vào đó đổi 8 với con phải 5, nút 5 lên cha nhưng con trái vẫn là 3. Khi ấy cha có giá trị 5 lớn hơn con trái 3, nên vi phạm vẫn còn.

Vì vậy, với min-heap phải chọn con có khóa nhỏ nhất trong các con tồn tại. Với max-heap phải chọn con có khóa lớn nhất.

### 6.2. Mã giả sift-down cho min-heap

~~~text
sift_down(A, i):
    n = length(A)

    while true:
        left = 2 * i + 1
        right = 2 * i + 2
        smallest = i

        if left < n and A[left] < A[smallest]:
            smallest = left

        if right < n and A[right] < A[smallest]:
            smallest = right

        if smallest == i:
            break

        swap(A[i], A[smallest])
        i = smallest
~~~

Thao tác lấy phần tử nhỏ nhất:

~~~text
extract_min(A):
    if length(A) == 0:
        report empty heap

    answer = A[0]
    last = remove_last(A)

    if length(A) > 0:
        A[0] = last
        sift_down(A, 0)

    return answer
~~~

Trường hợp heap chỉ có một phần tử cần được xử lý: lấy phần tử cuối làm rỗng mảng, không thực hiện truy cập lại vị trí 0.

### 6.3. Ví dụ lấy phần tử nhỏ nhất

Xét min-heap:

\[
[1,2,3,5,8,7,4,9].
\]

Phần tử trả về là \(1\). Lấy phần tử cuối \(9\) lên gốc và xóa vị trí cuối:

\[
[9,2,3,5,8,7,4].
\]

Hai con của gốc là 2 và 3. Chọn con nhỏ hơn là 2, đổi chỗ:

\[
[2,9,3,5,8,7,4].
\]

Tại vị trí mới của 9, hai con là 5 và 8. Chọn 5 và đổi:

\[
[2,5,3,9,8,7,4].
\]

Nút 9 hiện không có con nhỏ hơn nó, nên dừng. Mảng trở lại là một min-heap hợp lệ.

### 6.4. Phân tích thời gian lấy cực trị

Đọc gốc và lấy phần tử cuối tốn \(O(1)\). Sift-down chỉ đi xuống một đường từ gốc tới lá, có độ dài tối đa \(O(\log n)\).

Do đó:

\[
T_{\text{extract}}(n)=O(\log n).
\]

Trong trường hợp xấu, phần tử cuối có thể đi xuống gần tầng lá:

\[
T_{\text{extract}}(n)=\Theta(\log n).
\]

Thao tác xem cực trị chỉ đọc gốc nên \(O(1)\), còn lấy cực trị phải khôi phục heap nên \(O(\log n)\).

## 7. Đổi ưu tiên của một phần tử

Trong hàng đợi ưu tiên, một phần tử có thể thay đổi mức ưu tiên khi trạng thái của hệ thống thay đổi. Ví dụ:

- Một tác vụ cần được xử lý sớm hơn sau khi phát hiện nó quan trọng hơn.
- Một đường đi tạm thời trong thuật toán tìm đường được cải thiện.
- Một sự kiện được dời sang thời điểm sớm hơn hoặc muộn hơn.
- Một công việc được tăng hoặc giảm trọng số ưu tiên.

Nếu phần tử đã biết vị trí \(i\) trong heap, ta có thể cập nhật khóa và khôi phục heap bằng sift-up hoặc sift-down.

### 7.1. Đổi ưu tiên trong min-heap

Trong min-heap, khóa nhỏ hơn có nghĩa là ưu tiên cao hơn.

- Nếu khóa mới nhỏ hơn khóa cũ, phần tử có thể cần đi lên: dùng sift-up.
- Nếu khóa mới lớn hơn khóa cũ, phần tử có thể cần đi xuống: dùng sift-down.
- Nếu khóa không đổi, không cần điều chỉnh.

Mã giả:

~~~text
change_key_min(A, i, new_key):
    old_key = A[i]
    A[i] = new_key

    if new_key < old_key:
        sift_up(A, i)
    else if new_key > old_key:
        sift_down(A, i)
~~~

Với max-heap, chiều điều chỉnh đảo lại theo định nghĩa ưu tiên. Nếu khóa tăng trong max-heap, nút có thể đi lên; nếu khóa giảm, nút có thể đi xuống.

### 7.2. Ví dụ giảm khóa

Xét min-heap:

\[
[2,5,3,9,8,7,4].
\]

Giả sử phần tử ở vị trí 4 có khóa 8 được giảm thành 1:

\[
[2,5,3,9,1,7,4].
\]

Cha của vị trí 4 là vị trí 1, khóa 5. Vì \(1<5\), đổi chỗ:

\[
[2,1,3,9,5,7,4].
\]

Cha tiếp theo là gốc có khóa 2. Vì \(1<2\), tiếp tục đổi:

\[
[1,2,3,9,5,7,4].
\]

Heap đã hợp lệ.

### 7.3. Ví dụ tăng khóa

Vẫn với min-heap:

\[
[1,2,3,5,8,7,4].
\]

Giả sử khóa ở gốc tăng từ 1 lên 10:

\[
[10,2,3,5,8,7,4].
\]

Hai con có khóa 2 và 3. Chọn 2, đổi chỗ:

\[
[2,10,3,5,8,7,4].
\]

Hai con của nút 10 hiện là 5 và 8. Chọn 5:

\[
[2,5,3,10,8,7,4].
\]

Nút 10 không còn con nhỏ hơn nó, nên dừng.

### 7.4. Phân tích thời gian và điều kiện quan trọng

Nếu đã biết chỉ số của phần tử, đổi khóa chỉ cần một đường sift-up hoặc sift-down:

\[
T_{\text{change-key}}(n)=O(\log n).
\]

Nhưng heap không hỗ trợ tìm kiếm tùy ý theo giá trị trong \(O(\log n)\). Nếu chỉ biết khóa hoặc mã phần tử mà không biết vị trí, ta có thể phải quét mảng:

\[
T_{\text{find}}(n)=O(n).
\]

Sau đó mới điều chỉnh heap trong \(O(\log n)\). Tổng thời gian vẫn là:

\[
O(n)+O(\log n)=O(n).
\]

Đây là lý do một hàng đợi ưu tiên cần cập nhật thường xuyên thường đi kèm **heap có chỉ mục** hoặc bảng ánh xạ từ mã phần tử sang vị trí trong mảng.

### 7.5. Heap có chỉ mục

Một indexed heap duy trì thêm ánh xạ:

\[
\operatorname{pos}[id]=\text{vị trí hiện tại của phần tử }id.
\]

Mỗi lần đổi chỗ hai phần tử trong mảng, phải cập nhật cả hai vị trí trong bảng ánh xạ. Khi đó:

- Tìm vị trí phần tử theo mã: \(O(1)\) kỳ vọng với bảng băm hoặc \(O(1)\) nếu mã dùng trực tiếp làm chỉ số trong miền phù hợp.
- Đổi ưu tiên sau khi biết vị trí: \(O(\log n)\).
- Thêm và xóa cũng phải cập nhật ánh xạ để không giữ vị trí lỗi thời.

Nếu quên cập nhật bảng ánh xạ khi sift-up hoặc sift-down đổi chỗ, lần cập nhật sau có thể tác động nhầm phần tử.

### 7.6. Chiến lược thêm bản ghi mới thay vì cập nhật tại chỗ

Một số cài đặt không hỗ trợ giảm khóa trực tiếp. Khi ưu tiên thay đổi, chúng thêm một bản ghi mới chứa khóa mới và đánh dấu bản ghi cũ là lỗi thời. Khi lấy phần tử cực trị, chương trình bỏ qua bản ghi lỗi thời.

Chiến lược này dễ triển khai, nhưng heap có thể chứa nhiều bản ghi cho cùng một phần tử. Vì thế:

- Số phần tử trong heap có thể lớn hơn số tác vụ đang hoạt động.
- Thời gian và bộ nhớ phụ thuộc tổng số lần cập nhật, không chỉ số tác vụ hiện hành.
- Cần một cách xác định bản ghi nào còn hiệu lực.

Nếu cần giới hạn kích thước heap và có cập nhật thường xuyên, indexed heap thường kiểm soát tốt hơn.

## 8. Xây heap từ dưới lên

Giả sử ta có một mảng \(n\) phần tử chưa được sắp xếp và muốn biến nó thành min-heap hoặc max-heap.

Có hai cách đơn giản:

1. Bắt đầu với heap rỗng rồi thêm lần lượt \(n\) phần tử.
2. Xem mảng đầu vào như cây nhị phân gần hoàn chỉnh, sau đó điều chỉnh các nút từ dưới lên.

Cách thứ hai gọi là **bottom-up heap construction** hoặc **build-heap**. Nó có thời gian \(O(n)\), tốt hơn cận \(O(n\log n)\) của cách thêm từng phần tử trong trường hợp xấu.

### 8.1. Ý tưởng xây từ dưới lên

Các lá không có con nên tự động thỏa tính chất heap-order. Ta chỉ cần điều chỉnh các nút trong.

Duyệt các nút trong theo thứ tự chỉ số giảm dần, bắt đầu từ:

\[
i=\left\lfloor\frac n2\right\rfloor-1
\]

và kết thúc ở gốc \(0\).

Tại mỗi nút \(i\), gọi sift-down. Vì các nút con có chỉ số lớn hơn \(i\), chúng đã được xử lý trước đó. Do đó, hai cây con của nút \(i\) đã là heap khi ta điều chỉnh nút cha.

Mã giả xây min-heap:

~~~text
build_min_heap(A):
    n = length(A)

    for i = n // 2 - 1 down to 0:
        sift_down(A, i)
~~~

Để xây max-heap, thay phép so sánh trong sift-down theo hướng ngược lại.

### 8.2. Ví dụ xây min-heap

Cho mảng ban đầu:

\[
A=[9,4,7,1,3,6,2].
\]

Có \(n=7\), nên nút trong cuối cùng có chỉ số:

\[
\left\lfloor\frac72\right\rfloor-1=2.
\]

Xử lý theo thứ tự \(2,1,0\).

**Bước 1 — nút 2:** giá trị 7, các con là 6 và 2. Chọn 2, đổi chỗ:

\[
[9,4,2,1,3,6,7].
\]

**Bước 2 — nút 1:** giá trị 4, các con là 1 và 3. Chọn 1, đổi chỗ:

\[
[9,1,2,4,3,6,7].
\]

**Bước 3 — nút 0:** giá trị 9, các con là 1 và 2. Chọn 1, đổi chỗ:

\[
[1,9,2,4,3,6,7].
\]

Tiếp tục sift-down ở vị trí 1. Hai con là 4 và 3; chọn 3:

\[
[1,3,2,4,9,6,7].
\]

Kết quả là min-heap hợp lệ:

\[
[1,3,2,4,9,6,7].
\]

Mảng không được sắp xếp hoàn toàn; nó chỉ thỏa điều kiện cha không lớn hơn các con.

## 9. Vì sao build-heap là \(O(n)\)?

Một phân tích đơn giản có thể nói có \(O(n)\) nút và mỗi sift-down tốn \(O(\log n)\), từ đó kết luận \(O(n\log n)\). Đây là cận trên đúng nhưng không chặt, vì phần lớn nút nằm gần lá và chỉ có thể di chuyển xuống rất ít tầng.

Để có cận chặt hơn, ta đếm số nút theo chiều cao.

Gọi chiều cao của một nút là số cạnh tối đa từ nút đó xuống một lá trong cây con của nó. Nút lá có chiều cao 0. Một nút có chiều cao \(h\) cần nhiều nhất \(O(h)\) bước sift-down.

Trong cây nhị phân gần hoàn chỉnh:

- Số nút có chiều cao 0 xấp xỉ \(n/2\).
- Số nút có chiều cao 1 không quá \(\lceil n/4\rceil\).
- Số nút có chiều cao 2 không quá \(\lceil n/8\rceil\).
- Tổng quát, số nút có chiều cao \(h\) không quá \(\left\lceil n/2^{h+1}\right\rceil\).

Tổng công việc sift-down được chặn bởi:

\[
T(n)
\le
\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\left\lceil\frac{n}{2^{h+1}}\right\rceil O(h).
\]

Đưa \(n\) ra ngoài:

\[
T(n)=
O\left(
n\sum_{h=0}^{\lfloor\log_2 n\rfloor}
\frac{h}{2^{h+1}}
+
\sum_{h=0}^{\lfloor\log_2 n\rfloor}h
\right).
\]

Chuỗi:

\[
\sum_{h=0}^{\infty}\frac{h}{2^{h+1}}
\]

hội tụ đến một hằng số hữu hạn. Số hạng làm tròn còn lại có tổng \(O((\log n)^2)\), cũng bị chặn bởi \(O(n)\). Vì vậy:

\[
\boxed{T_{\text{build-heap}}(n)=O(n)}.
\]

Thuật toán phải đọc hoặc xử lý mảng đầu vào có \(n\) phần tử, nên thời gian xây heap trong mô hình thông thường có cận dưới \(\Omega(n)\). Kết hợp hai phía:

\[
\boxed{T_{\text{build-heap}}(n)=\Theta(n)}.
\]

Đây là khác biệt quan trọng giữa xây heap từ dưới lên và thêm từng phần tử.

### 9.1. So sánh hai cách xây heap

| Cách xây | Công việc | Thời gian |
|---|---|---:|
| Thêm lần lượt \(n\) phần tử | Mỗi lần thêm có thể sift-up \(O(\log n)\) | \(O(n\log n)\) |
| Xây từ dưới lên | Sift-down các nút trong theo thứ tự ngược | \(\Theta(n)\) |

Cách thêm lần lượt có thể thuận tiện khi dữ liệu đến theo luồng và cần duy trì heap sau từng phần tử. Cách bottom-up phù hợp khi đã có toàn bộ mảng đầu vào và muốn tạo heap ngay từ đầu.

## 10. Bảng độ phức tạp các thao tác

Với heap nhị phân lưu trong mảng, các chi phí điển hình là:

| Thao tác | Điều kiện | Thời gian |
|---|---|---:|
| Xem cực trị | Heap không rỗng | \(\Theta(1)\) |
| Thêm phần tử | Mảng có chỗ hoặc chi phí cấp phát được tính khấu hao | \(O(\log n)\) |
| Lấy cực trị | Heap không rỗng | \(O(\log n)\) |
| Đổi khóa | Đã biết chỉ số phần tử | \(O(\log n)\) |
| Tìm phần tử theo giá trị | Không có bảng chỉ mục bổ sung | \(O(n)\) |
| Xây heap bottom-up | Đã có mảng \(n\) phần tử | \(\Theta(n)\) |
| Duyệt mọi phần tử | Cần thăm toàn bộ mảng | \(\Theta(n)\) |

Bảng này giả định phép so sánh khóa có chi phí \(O(1)\). Nếu khóa là chuỗi dài hoặc cấu trúc dữ liệu phức tạp, cần nhân số phép so sánh với chi phí so sánh tương ứng.

## 11. Bất biến và lập luận đúng đắn

Một cách kiểm tra thuật toán heap là xác định phần nào của cấu trúc đã hợp lệ trước và sau mỗi thao tác.

### 11.1. Đúng đắn của sift-up

Giả sử trước khi thêm phần tử, heap đã hợp lệ. Khi thêm nút mới vào cuối:

- Hình dạng gần hoàn chỉnh vẫn đúng vì nút mới chiếm vị trí trống tiếp theo.
- Chỉ quan hệ giữa nút mới và cha của nó có thể vi phạm.
- Sift-up chỉ đổi nút mới với cha khi quan hệ heap-order bị vi phạm.
- Sau mỗi lần đổi, các cây con bên dưới vẫn giữ tính chất heap; vị trí mới của nút cần kiểm tra chỉ còn quan hệ với cha mới.

Khi thuật toán dừng, nút mới không còn nhỏ hơn cha trong min-heap hoặc đã ở gốc. Mọi quan hệ khác không bị phá vỡ. Vì vậy heap hợp lệ.

### 11.2. Đúng đắn của sift-down

Giả sử hai cây con của nút \(i\) đều đã là min-heap. Khi nút \(i\) vi phạm thứ tự, chọn con nhỏ nhất và đổi với cha:

- Nút nhỏ nhất trong ba giá trị cha, con trái, con phải được đưa lên vị trí cha.
- Quan hệ của nút mới ở cha với hai con được thỏa mãn.
- Nút bị đẩy xuống chỉ có thể vi phạm với các con ở vị trí mới.
- Vì vậy chỉ cần tiếp tục sift-down trên nhánh vừa chọn.

Khi dừng, không còn vi phạm ở đường đi đó. Các nhánh khác không bị thay đổi, nên cây con tại \(i\) trở thành heap.

### 11.3. Đúng đắn của build-heap

Duyệt nút trong từ chỉ số lớn về nhỏ. Khi đến nút \(i\), mọi nút con của nó có chỉ số lớn hơn \(i\) và đã được xử lý. Do đó hai cây con đã là heap.

Áp dụng sift-down tại \(i\) biến cây con gốc \(i\) thành heap. Theo quy nạp ngược trên chỉ số, sau khi xử lý nút 0, toàn bộ cây là heap.

## 12. Phần tử trùng và tiêu chí ưu tiên

Heap cho phép nhiều phần tử có cùng khóa. Với min-heap, nếu hai nút bằng nhau thì quan hệ cha nhỏ hơn hoặc bằng con vẫn được thỏa mãn. Thuật toán có thể dừng khi hai khóa bằng nhau và không cần đổi chỗ.

Nếu ứng dụng cần thứ tự ổn định giữa các phần tử có cùng mức ưu tiên, chỉ lưu khóa ưu tiên là chưa đủ. Có thể so sánh theo cặp:

\[
(\text{priority},\text{sequence}).
\]

Trong min-heap, phần tử có priority nhỏ hơn được lấy trước; nếu priority bằng nhau, sequence nhỏ hơn được lấy trước. Bộ đếm sequence tăng theo thời điểm thêm phần tử giúp phân biệt thứ tự đến.

Cần bảo đảm hàm so sánh tạo ra một thứ tự nhất quán. Nếu quy tắc so sánh không bắc cầu hoặc thay đổi trong lúc phần tử đang ở heap, tính chất heap-order có thể không còn đáng tin cậy.

## 13. Bộ nhớ và các biến thể

Heap nhị phân lưu trong mảng cần:

- \(O(n)\) ô để lưu \(n\) phần tử.
- \(O(1)\) bộ nhớ phụ cho sift-up và sift-down dạng lặp.
- \(O(\log n)\) ngăn xếp nếu cài đặt sift-down đệ quy.
- Thêm \(O(n)\) bộ nhớ nếu dùng bảng vị trí cho indexed heap.

Mảng động có thể dành dung lượng lớn hơn số phần tử hiện tại để giảm số lần cấp phát lại. Phần dung lượng dư không làm thay đổi bậc bộ nhớ \(O(n)\).

Một số biến thể:

- **Heap nhị phân:** mỗi nút có tối đa hai con; đơn giản và phổ biến.
- **Heap d-ary:** mỗi nút có tối đa \(d\) con; chiều cao giảm còn \(O(\log_d n)\), nhưng sift-down phải xét tối đa \(d\) con tại mỗi tầng.
- **Heap có chỉ mục:** bổ sung ánh xạ vị trí để hỗ trợ cập nhật phần tử theo mã.
- **Heap ổn định:** thêm thành phần phụ trong khóa để giải quyết trường hợp ưu tiên bằng nhau.

Không có một biến thể tốt nhất cho mọi bài toán. Cần xem xét tần suất thêm, lấy cực trị, cập nhật khóa, yêu cầu bộ nhớ và chi phí so sánh.

## 14. Những lỗi thường gặp

- **Nhầm heap với mảng đã sắp xếp.** Heap chỉ bảo đảm quan hệ cha-con.
- **Quên tính chất hình dạng.** Khi thêm, phải đặt phần tử vào cuối mảng; khi lấy gốc, phải đưa phần tử cuối lên thay.
- **Sift-down với con không phù hợp.** Min-heap phải chọn con nhỏ nhất; max-heap phải chọn con lớn nhất.
- **Không kiểm tra chỉ số con.** Nút cuối có thể chỉ có con trái hoặc không có con nào.
- **Dùng sai công thức chỉ số.** Với mảng bắt đầu từ 0, cha là \(\lfloor(i-1)/2\rfloor\), con trái là \(2i+1\), con phải là \(2i+2\).
- **Cho rằng cập nhật khóa luôn sift-up.** Tăng khóa trong min-heap có thể cần sift-down.
- **Tìm phần tử bất kỳ trong heap với giả định \(O(\log n)\).** Nếu không có bảng chỉ mục, tìm kiếm tổng quát có thể tốn \(O(n)\).
- **Quên cập nhật bảng vị trí khi đổi chỗ.** Indexed heap sẽ trả về vị trí sai nếu ánh xạ không được đồng bộ.
- **Kết luận build-heap là \(O(n\log n)\).** Cần tính theo chiều cao của các nút; đa số nút ở gần lá.
- **Dùng build-heap bottom-up khi dữ liệu đến từng phần tử mà vẫn cần kết quả sau mỗi lần thêm.** Trong trường hợp luồng, thao tác insert có thể phù hợp hơn.
- **Bỏ qua trường hợp heap rỗng hoặc chỉ có một phần tử.** Đây là các trường hợp dễ gây truy cập ngoài phạm vi.
- **Không định nghĩa cách xử lý khóa bằng nhau.** Nếu cần ổn định, phải đưa tiêu chí phụ vào phép so sánh.

## 15. Bài tập tự kiểm tra

### Bài 1: Kiểm tra min-heap

Mảng sau có phải min-heap không?

\[
[3,5,4,9,8,7,6].
\]

**Lời giải.** Có. Gốc 3 không lớn hơn 5 và 4; nút 5 không lớn hơn 9 và 8; nút 4 không lớn hơn 7 và 6. Mọi quan hệ cha-con đều hợp lệ.

### Bài 2: Tính chỉ số cha và con

Trong mảng đánh chỉ số từ 0, nút ở vị trí 10 có cha và con trái, con phải ở vị trí nào?

**Lời giải.**

\[
parent(10)=\left\lfloor\frac{9}{2}\right\rfloor=4,
\]

\[
left(10)=21,\qquad right(10)=22.
\]

Con chỉ tồn tại nếu chỉ số đó nhỏ hơn kích thước mảng.

### Bài 3: Thêm vào min-heap

Thêm khóa 2 vào min-heap:

\[
[3,5,4,9,8,7,6].
\]

**Lời giải.** Đặt 2 vào cuối:

\[
[3,5,4,9,8,7,6,2].
\]

Đổi với cha 9:

\[
[3,5,4,2,8,7,6,9].
\]

Đổi tiếp với cha 5:

\[
[3,2,4,5,8,7,6,9].
\]

Đổi tiếp với gốc 3:

\[
[2,3,4,5,8,7,6,9].
\]

### Bài 4: Chọn hướng đổi khóa

Trong min-heap, một khóa ở nút trong tăng từ 4 lên 12. Nên sift-up hay sift-down?

**Lời giải.** Sift-down. Khóa tăng có thể lớn hơn một hoặc cả hai khóa con, nhưng không tạo vi phạm với cha theo hướng cần xử lý.

### Bài 5: Độ phức tạp build-heap

Vì sao không thể lấy số nút \(n\) nhân với chi phí \(O(\log n)\) của sift-down để kết luận cận chặt \(O(n\log n)\)?

**Lời giải.** Vì không phải mọi nút đều có chiều cao \(\log n\). Số nút có chiều cao \(h\) giảm theo cấp số nhân, không quá \(\lceil n/2^{h+1}\rceil\). Tổng công việc:

\[
O\left(n\sum_{h\ge0}\frac{h}{2^{h+1}}+(\log n)^2\right)=O(n).
\]

### Bài 6: Tìm phần tử theo khóa

Một min-heap không có bảng chỉ mục chứa \(n\) phần tử. Chỉ biết mã của phần tử cần cập nhật, không biết vị trí. Có thể đổi khóa trong \(O(\log n)\) không?

**Lời giải.** Không thể bảo đảm. Cần tìm phần tử trước, có thể tốn \(O(n)\). Sau khi tìm được vị trí, sift-up hoặc sift-down tốn \(O(\log n)\), nên tổng vẫn là \(O(n)\). Indexed heap có thể hỗ trợ tìm vị trí nhanh hơn.

### Bài 7: Chọn cách xây heap

Bạn đã có sẵn một mảng gồm một triệu khóa và muốn tạo min-heap trước khi xử lý. Nên thêm từng phần tử hay dùng build-heap bottom-up?

**Lời giải.** Build-heap bottom-up có thời gian \(\Theta(n)\), trong khi thêm từng phần tử có cận trên \(O(n\log n)\). Khi toàn bộ dữ liệu đã có sẵn, bottom-up thường là lựa chọn hiệu quả hơn.

## 16. Kết luận

Heap nhị phân duy trì hai tính chất: cây gần hoàn chỉnh và thứ tự heap giữa cha với các con. Nhờ lưu theo mảng, heap không cần con trỏ cho từng nút và có thể thực hiện các thao tác ưu tiên hiệu quả.

Trong min-heap, phần tử nhỏ nhất ở gốc; trong max-heap, phần tử lớn nhất ở gốc. Thêm phần tử đặt nó ở cuối rồi sift-up. Lấy cực trị thay gốc bằng phần tử cuối rồi sift-down. Đổi khóa cần biết vị trí phần tử và chọn hướng điều chỉnh dựa trên việc khóa tăng hay giảm. Các thao tác đi theo một đường của cây nên có thời gian \(O(\log n)\), trong khi xem cực trị là \(O(1)\).

Khi đã có toàn bộ mảng đầu vào, xây heap từ dưới lên bằng cách sift-down các nút trong theo thứ tự ngược đạt \(\Theta(n)\). Lý do là phần lớn nút nằm gần lá và chỉ cần rất ít bước điều chỉnh. Phân biệt rõ chi phí từng thao tác, cách tìm phần tử và cách xây ban đầu giúp chọn đúng cấu trúc hàng đợi ưu tiên cho bài toán thực tế.
