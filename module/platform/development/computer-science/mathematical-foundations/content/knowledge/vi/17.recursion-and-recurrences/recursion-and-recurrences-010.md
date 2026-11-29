# Truy hồi chia để trị và ý nghĩa của các số hạng

Một thuật toán chia để trị giải bài toán bằng cách chia đầu vào thành những bài toán nhỏ hơn, giải các bài toán con rồi kết hợp kết quả. Để phân tích chi phí, ta cần chuyển cấu trúc đó thành một quan hệ truy hồi.

Mỗi số hạng trong truy hồi phải tương ứng với một phần công việc cụ thể. Việc hiểu ý nghĩa này quan trọng hơn việc nhận dạng một mẫu công thức: nếu đếm sai số lời gọi, chọn sai kích thước bài toán con hoặc bỏ sót chi phí sao chép dữ liệu, một phương pháp giải truy hồi đúng vẫn dẫn đến kết luận sai về thuật toán.

## 1. Ba giai đoạn của chia để trị

Một thủ tục chia để trị thường có dạng:

```text
solve(input):
    if input is small enough:
        solve directly
        return result

    divide input into subproblems
    solve the required subproblems recursively
    combine their results
    return combined result
```

Các giai đoạn tạo ra những loại chi phí:

| Giai đoạn | Ví dụ công việc |
|---|---|
| Kiểm tra và xử lý cơ sở | So sánh kích thước, trả về một phần tử |
| Chia | Tính điểm giữa, phân hoạch, tạo các mảng con |
| Giải đệ quy | Gọi thuật toán trên các bài toán con |
| Kết hợp | Trộn hai dãy, cộng kết quả, dựng cấu trúc đầu ra |

Nếu đo thời gian chạy tuần tự, tổng chi phí của một lời gọi bằng chi phí các lời gọi con thực sự thực hiện, cộng phần công việc làm ngay trong lời gọi hiện tại.

## 2. Dạng truy hồi quen thuộc

Với `a` bài toán con bằng nhau, mỗi bài toán có kích thước khoảng `n/b`, ta thường gặp:

\[
\boxed{T(n)=aT(n/b)+f(n)}.
\]

Công thức cần đi kèm điều kiện cơ sở, chẳng hạn:

\[
T(n)=\Theta(1)\qquad(0\le n\le n_0),
\]

với \(n_0\) là hằng số cố định.

Ý nghĩa các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| \(n\) | Kích thước đầu vào theo cách đo đã chọn |
| \(T(n)\) | Chi phí của bài toán kích thước `n` |
| \(a\) | Số bài toán con cần giải đệ quy tại một lời gọi |
| \(n/b\) | Kích thước mỗi bài toán con trong mô hình chia đều |
| \(f(n)\) | Tổng chi phí không nằm trong các lời gọi đệ quy |
| Điều kiện cơ sở | Chi phí khi không chia tiếp |

Thông thường `a` là số nguyên dương và \(b>1\). Khi xét công thức chính xác trên chỉ số nguyên, phải xử lý phép lấy phần nguyên hoặc giới hạn `n` vào những kích thước chia hết phù hợp.

### a và b trả lời hai câu hỏi khác nhau

- `a`: có bao nhiêu lời gọi đệ quy được thực hiện?
- `b`: mỗi lời gọi nhận kích thước nhỏ đi theo hệ số nào?

Không có yêu cầu \(a=b\). Thuật toán có thể chỉ giải một nửa đầu vào, giải hai nửa, hoặc giải ba bài toán khác nhau cùng có kích thước một nửa.

## 3. Số phần chia ra khác số phần thực sự giải

Xét tìm kiếm nhị phân trên một mảng đã sắp xếp. Mỗi bước xác định điểm giữa rồi chọn một trong hai phía để tiếp tục.

Dù có hai phía tiềm năng, một lần chạy chỉ gọi đệ quy vào **một phía**. Trong trường hợp xấu nhất, mô hình có dạng:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1),
\]

với điều kiện cơ sở phù hợp. Tùy cách chọn điểm giữa và biểu diễn khoảng, kích thước nhánh có thể chênh lệch một đơn vị; điều này cần được phản ánh nếu đếm chính xác.

Không được viết \(2T(n/2)\) chỉ vì đầu vào được hình dung thành hai nửa.

Ngược lại, nếu thuật toán thực sự giải cả hai nửa rồi dùng cả hai kết quả, chi phí tuần tự phải cộng chi phí của hai lời gọi.

### Nhánh if khác hai câu lệnh liên tiếp

```text
if condition:
    solve(left)
else:
    solve(right)
```

Một trong hai lời gọi chạy. Để phân tích trường hợp xấu nhất, cần xét nhánh có chi phí lớn hơn.

```text
solve(left)
solve(right)
```

Cả hai lời gọi chạy. Chi phí tuần tự là tổng của chúng.

Cấu trúc điều khiển quyết định phép cộng hay phép chọn trong mô hình, không phải số lượng nhánh được viết trên giấy.

## 4. f(n) là toàn bộ công việc ngoài đệ quy

Trong:

\[
T(n)=aT(n/b)+f(n),
\]

`f(n)` không chỉ là bước kết hợp. Nó bao gồm mọi công việc của lời gọi hiện tại ngoài thời gian chạy bên trong các lời gọi con:

\[
f(n)=\text{kiểm tra}+\text{chia}+\text{kết hợp}+\text{chi phí phụ khác}.
\]

Ví dụ:

- Tính chỉ số giữa và truyền hai chỉ số biên có thể chỉ cần \(\Theta(1)\).
- Sao chép hai nửa của một mảng có tổng `n` phần tử cần \(\Theta(n)\) thao tác sao chép.
- Trộn hai dãy có tổng `n` phần tử cần công việc bậc tuyến tính trong mô hình so sánh và ghi phần tử có chi phí hằng.
- Tạo đầu ra có `n` phần tử cũng phải được tính, dù phần tính toán chính nhìn có vẻ ngắn.

### Cách biểu diễn đầu vào ảnh hưởng truy hồi

Một thủ tục tìm kiếm nhị phân dùng chỉ số biên có phần việc ngoài đệ quy \(\Theta(1)\) ở mỗi mức. Nếu mỗi bước lại sao chép toàn bộ nửa được chọn trước khi gọi tiếp, phần việc đó có thể là \(\Theta(n)\).

Khi ấy mô hình thay từ:

\[
T(n)=T(n/2)+\Theta(1)
\]

sang:

\[
T(n)=T(n/2)+\Theta(n).
\]

Hai phiên bản có cùng ý tưởng tìm kiếm nhưng chi phí khác nhau. Trong mô hình chia đều, truy hồi thứ nhất cho thời gian \(\Theta(\log n)\), truy hồi thứ hai cho \(\Theta(n)\).

## 5. Ví dụ: sắp xếp trộn

Một phiên bản sắp xếp trộn thực hiện:

1. Chia mảng thành hai phần gần bằng nhau.
2. Sắp xếp đệ quy cả hai phần.
3. Trộn hai phần đã sắp xếp thành kết quả.

Với `n` chẵn và mô hình chia đều:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ý nghĩa:

- Hệ số `2`: cả hai phần đều được sắp xếp.
- Đối số `n/2`: mỗi phần có một nửa số phần tử.
- Hạng \(\Theta(n)\): công việc chia, trộn và ghi dữ liệu ngoài đệ quy có tổng bậc tuyến tính trong cách cài đặt đang xét.
- Cơ sở: mảng có không quá một phần tử không cần chia tiếp.

Với `n` bất kỳ, dạng phản ánh kích thước chính xác hơn là:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+\Theta(n),
\qquad n\ge2.
\]

Viết hạng \(\Theta(n)\) có nghĩa phần việc ngoài đệ quy được chặn trên và chặn dưới bởi các bội dương của `n` khi kích thước đủ lớn. Nó không nói số phép toán chính xác bằng `n`.

Trên cây đệ quy, tổng kích thước các bài toán ở mỗi mức xấp xỉ `n`, nên mỗi mức có công việc bậc tuyến tính. Có bậc \(\log n\) mức, dẫn đến thời gian \(\Theta(n\log n)\).

## 6. Từ truy hồi đến cây đệ quy

Xét mô hình chia đều:

\[
T(n)=aT(n/b)+f(n),
\]

và giả sử \(n=b^h\), với `b` là số nguyên lớn hơn `1`, để các kích thước đều là số nguyên cho tới cơ sở `1`.

Ở mức `i`:

- Có \(a^i\) bài toán con.
- Mỗi bài toán có kích thước \(n/b^i\).
- Tổng công việc ngoài đệ quy của mức là:

\[
W_i=a^if(n/b^i).
\]

Độ sâu đến cơ sở `1` thỏa mãn:

\[
\frac{n}{b^h}=1
\Rightarrow h=\log_b n.
\]

Số lá là:

\[
a^h=a^{\log_b n}=n^{\log_b a}.
\]

Nếu mỗi lá có chi phí cố định `d`, khai triển cho:

\[
T(n)=d\,a^h+\sum_{i=0}^{h-1}a^if(n/b^i).
\]

Hai phần có ý nghĩa riêng:

- \(d a^h\): tổng chi phí ở các trường hợp cơ sở.
- Tổng theo `i`: công việc ngoài đệ quy ở các nút chưa phải lá.

Công thức này giải thích vì sao chỉ nhìn `f(n)` ở gốc là chưa đủ: còn phải cộng công việc qua mọi nút và mọi mức.

## 7. Tổng công việc mỗi mức có thể tăng, giảm hoặc giữ nguyên

Giả sử cụ thể:

\[
f(n)=cn^k,
\qquad c>0,\ k\ge0.
\]

Ở mức `i`:

\[
W_i=a^ic(n/b^i)^k
=cn^k\left(\frac{a}{b^k}\right)^i.
\]

Tỉ số:

\[
q=\frac{a}{b^k}
\]

cho biết mức sau có tổng công việc lớn hơn hay nhỏ hơn mức trước.

| Quan hệ | Hình dạng tổng công việc | Ý nghĩa trực quan |
|---|---|---|
| \(q<1\) | Giảm theo mức | Công việc gần gốc chiếm ưu thế |
| \(q=1\) | Bằng nhau ở các mức | Cần nhân công việc mỗi mức với số mức |
| \(q>1\) | Tăng theo mức | Công việc gần lá chiếm ưu thế |

Trong mô hình này, với cơ sở có chi phí hằng số dương:

\[
T(n)=
\begin{cases}
\Theta(n^k),&a<b^k,\\
\Theta(n^k\log n),&a=b^k,\\
\Theta(n^{\log_b a}),&a>b^k.
\end{cases}
\]

Đây là kết quả rút ra từ tổng cấp số nhân cho trường hợp `f` là một đơn thức. Không nên áp dụng máy móc bảng này cho mọi hàm `f(n)` mà không kiểm tra điều kiện.

### Ba ví dụ cùng kích thước giảm một nửa

| Truy hồi chia đều | Công việc ở mức `i` | Bậc tổng chi phí |
|---|---|---|
| \(T(n)=T(n/2)+n\) | \(n/2^i\) | \(\Theta(n)\) |
| \(T(n)=2T(n/2)+n\) | \(n\) | \(\Theta(n\log n)\) |
| \(T(n)=4T(n/2)+n\) | \(n2^i\) | \(\Theta(n^2)\) |

Hạng ngoài đệ quy đều là `n`, nhưng số bài toán con khác nhau làm thay đổi toàn bộ tổng công việc.

## 8. Truy hồi chia không đều

Không phải thuật toán nào cũng tạo các bài toán cùng kích thước. Một mô hình có thể là:

\[
T(n)=T(\lfloor n/3\rfloor)
+T(\lfloor2n/3\rfloor)+\Theta(n),
\qquad n\ge2,
\]

với cơ sở cho `0` và `1`.

Hai lời gọi có kích thước khác nhau, nên không được thay trực tiếp bằng \(2T(n/2)\) như một đẳng thức. Cần giữ kích thước thật hoặc chứng minh một phép chặn phù hợp.

### Mức cân bằng có thể phụ thuộc đầu vào

Trong một thuật toán phân hoạch rồi giải hai phía, kích thước có thể là `k` và `n - 1 - k`:

\[
T(n)=T(k)+T(n-1-k)+\text{chi phí phân hoạch}.
\]

- Nếu `k` luôn gần một nửa, cây đệ quy tương đối cân bằng.
- Nếu một phía gần như rỗng và phía còn lại có `n - 1` phần tử, cây có thể sâu tuyến tính.

Với chi phí phân hoạch \(\Theta(n)\), trường hợp cân bằng dẫn tới bậc \(n\log n\), còn trường hợp lệch cực đoan cho mô hình:

\[
T(n)=T(n-1)+\Theta(n)=\Theta(n^2).
\]

Không nên dùng truy hồi cân bằng để tuyên bố thời gian xấu nhất nếu thuật toán không bảo đảm sự cân bằng đó.

## 9. Phân biệt mô hình chính xác, cận trên và trường hợp xấu nhất

Với một đầu vào cụ thể `x`, thời gian tuần tự có thể được viết:

\[
\operatorname{time}(x)
=\sum_i\operatorname{time}(x_i)+\operatorname{local}(x),
\]

trong đó \(x_i\) là các đầu vào con thật sự được tạo ra.

Nếu đặt \(T(n)\) là thời gian **xấu nhất** trên mọi đầu vào kích thước `n`, ta luôn có thể chặn thời gian các lời gọi con bằng thời gian xấu nhất ở kích thước tương ứng. Nhưng để viết một đẳng thức truy hồi cho trường hợp xấu nhất, còn phải kiểm tra các tình huống xấu nhất của các phần có thể đồng thời xuất hiện hay không.

Vì vậy, trong một số phân tích, điều được chứng minh ban đầu là:

\[
T(n)\le\sum_iT(n_i)+g(n),
\]

chứ chưa phải đẳng thức. Để có cận chặt, cần thêm lập luận cận dưới hoặc một họ đầu vào làm phát sinh đủ công việc.

### Dấu Θ trong truy hồi là mô tả một hạng chi phí

Viết:

\[
T(n)=2T(n/2)+\Theta(n)
\]

có thể hiểu là tồn tại một hàm chi phí địa phương \(g(n)=\Theta(n)\) sao cho:

\[
T(n)=2T(n/2)+g(n).
\]

Không nên xem \(\Theta(n)\) như một số cố định để cộng trừ chính xác. Khi cần chứng minh bằng bất đẳng thức, hãy dùng các cận cụ thể như:

\[
c_1n\le g(n)\le c_2n
\]

sau một ngưỡng phù hợp.

## 10. Thời gian, bộ nhớ và chạy song song có truy hồi khác nhau

### Tổng thời gian tuần tự

Nếu phải chạy cả `a` lời gọi con, chi phí thời gian cộng lại:

\[
T(n)=\sum_iT(n_i)+f(n).
\]

### Bộ nhớ đang tồn tại cùng lúc

Nếu các lời gọi con chạy lần lượt và vùng nhớ của lời gọi trước đã được giải phóng trước lời gọi sau, bộ nhớ cực đại có thể liên quan đến **nhánh dùng nhiều bộ nhớ nhất**, cộng vùng nhớ hiện tại, thay vì tổng bộ nhớ của tất cả nhánh.

Nếu phải giữ đồng thời các mảng con hoặc các kết quả lớn, mô hình lại khác. Cần theo dõi thời điểm cấp phát và giải phóng thực tế.

### Công việc và độ dài đường phụ thuộc song song

Khi các bài toán con có thể chạy đồng thời:

- Tổng công việc vẫn cộng công việc của các nhánh.
- Độ dài đường phụ thuộc quan trọng có thể lấy nhánh dài nhất rồi cộng phần chia và kết hợp phải thực hiện theo thứ tự.

Trong một mô hình lý tưởng phù hợp, đại lượng thứ hai có dạng:

\[
S(n)=\max_iS(n_i)+s(n).
\]

Đây không phải cùng hàm với thời gian tuần tự. Không được thay tổng bằng `max` chỉ vì một thuật toán có thể được song song hóa; cần xác định rõ đang đo đại lượng nào và giả định về tài nguyên thực thi.

## 11. Khi các bài toán con trùng nhau

Cây lời gọi ghi mỗi lần thực hiện lời gọi, kể cả khi nhiều lời gọi có cùng đầu vào. Nếu thuật toán tính lại kết quả, các lần ấy đều phải được tính vào thời gian.

Ví dụ, một thủ tục luôn gọi hai lần cùng một bài toán kích thước một nửa, không lưu kết quả, có thể có truy hồi:

\[
T(n)=2T(n/2)+\Theta(1).
\]

Trên các kích thước là lũy thừa của `2`, cây có bậc `n` lá nên thời gian là \(\Theta(n)\).

Nếu kết quả của mỗi kích thước được ghi nhớ và dùng lại, với giả định bài toán con thật sự giống nhau và tra cứu có chi phí hằng, chỉ có bậc \(\log n\) kích thước khác nhau. Tổng công việc có thể giảm xuống \(\Theta(\log n)\).

Không được tiếp tục dùng truy hồi tính lại hai nhánh như cũ sau khi thay đổi cơ chế ghi nhớ. Khi có chia sẻ kết quả, cần phân biệt số lời gọi, số lần tra cứu và số bài toán con thực sự phải tính mới.

## 12. Quy trình lập truy hồi từ thuật toán

1. **Chọn đại lượng:** thời gian tuần tự, số so sánh, bộ nhớ hay đại lượng khác.
2. **Chọn kích thước:** số phần tử, số nút, số bit hoặc các tham số độc lập.
3. **Xác định cơ sở:** kích thước nào dừng chia và chi phí xử lý trực tiếp.
4. **Đếm lời gọi thực sự chạy:** một nhánh lựa chọn, nhiều nhánh liên tiếp hay các bài toán được ghi nhớ.
5. **Ghi kích thước từng lời gọi:** giữ phép sàn, trần hoặc các tỷ lệ khác nhau khi cần.
6. **Tính công việc địa phương:** chia, sao chép, cấp phát, kết hợp và tạo đầu ra.
7. **Chọn quan hệ thích hợp:** đẳng thức chi phí, cận trên hay mô hình theo bậc tăng trưởng.
8. **Kiểm tra tiến triển:** các bài toán con phải nhỏ hơn theo một độ đo dẫn tới cơ sở.
9. **Giải và xác minh:** xem kết quả có phù hợp với số mức, số lá và các đầu vào biên không.

Việc giải truy hồi chỉ có ý nghĩa sau khi mô hình đã phản ánh đúng công việc mà thuật toán thực hiện.

## 13. Bài tập tự luyện

### Bài 1: chọn hệ số a

Một thuật toán chia mảng thành hai nửa, so sánh một phần tử rồi chỉ gọi tiếp trên một nửa. Hệ số trước `T(n/2)` là bao nhiêu? Điều gì thay đổi nếu thuật toán luôn giải cả hai nửa?

### Bài 2: tìm phần việc ngoài đệ quy

Một thuật toán giải hai bài toán con kích thước `n/2`. Trước khi gọi, nó sao chép toàn bộ đầu vào vào các mảng con; sau khi gọi, nó kết hợp kết quả bằng một lần quét. Nếu mỗi thao tác phần tử có chi phí hằng, `f(n)` thuộc bậc nào?

### Bài 3: đọc cây đệ quy

Với:

\[
T(n)=3T(n/2)+n,
\]

trên miền \(n=2^h\), hãy tính số nút, kích thước mỗi nút và tổng công việc ngoài đệ quy ở mức `i`. Tổng công việc tăng hay giảm theo mức?

### Bài 4: kiểm tra điều kiện cơ sở

Một bạn viết:

\[
T(n)=2T(\lceil n/2\rceil)+n\quad(n\ge1).
\]

Tại `n = 1`, đối số có giảm không? Hãy bổ sung điều kiện cơ sở và sửa phạm vi áp dụng của bước đệ quy.

### Bài 5: cận trên hay đẳng thức?

Một thuật toán có hai bài toán con cùng kích thước, nhưng dữ liệu làm nhánh thứ nhất tốn nhiều nhất luôn khiến nhánh thứ hai dễ xử lý. Vì sao tổng hai thời gian xấu nhất riêng lẻ có thể chỉ là một cận trên cho tổng thời gian ở một đầu vào thực tế?

## 14. Điều cần nắm vững

Trong truy hồi chia để trị, hệ số trước `T` đếm số bài toán con được giải, đối số của `T` mô tả kích thước của chúng, còn hạng ngoài đệ quy gom toàn bộ công việc địa phương. Điều kiện cơ sở xác định nơi cây lời gọi dừng lại.

Một mô hình đáng tin cậy phải thống nhất với cấu trúc điều khiển, cách biểu diễn dữ liệu và đại lượng đang đo. Sau đó, cây đệ quy cho thấy chi phí phân bố giữa gốc, các mức và lá như thế nào, tạo nền tảng để chứng minh tốc độ tăng trưởng của thuật toán.