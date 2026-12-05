## Vòng lặp

# Đếm số lần thực hiện từ phạm vi chỉ số

Khi phân tích thuật toán, ta thường gặp các vòng lặp duyệt một dãy chỉ số: từ 0 đến n - 1, từ L đến R, hoặc cứ tăng chỉ số thêm một bước s. Muốn đánh giá thời gian chạy, trước hết cần xác định chính xác vòng lặp tạo ra những giá trị chỉ số nào và thân vòng lặp được thực hiện bao nhiêu lần.

Bài học này thuộc nội dung phân tích thuật toán: kết hợp lập luận về tính đúng đắn với mô hình chi phí để suy ra số phép thực hiện theo kích thước đầu vào. Trọng tâm là các vòng lặp có chỉ số thay đổi theo một bước cố định, cách xử lý cận mở và cận đóng, bước tăng hoặc giảm, cũng như cách đếm vòng lặp lồng nhau.

Sau bài học, người học có thể:

- Liệt kê dãy giá trị chỉ số mà một vòng lặp thực sự đi qua.
- Tính số lần thực hiện thân vòng lặp từ cận đầu, cận cuối và bước nhảy.
- Phân biệt số lần kiểm tra điều kiện, cập nhật chỉ số và thực hiện thân vòng lặp.
- Đếm chính xác vòng lặp lồng nhau có cận độc lập hoặc phụ thuộc nhau.
- Chuyển số lần lặp thành hàm thời gian và nhận diện các lỗi đếm thường gặp.

## 1. Một vòng lặp thực hiện những gì?

Xét dạng vòng lặp quen thuộc:

    for (i = a; i < b; i = i + d) {
        // thân vòng lặp
    }

Với cách viết này, vòng lặp thường gồm bốn hoạt động:

1. **Khởi tạo:** gán giá trị ban đầu i = a, thực hiện một lần.
2. **Kiểm tra điều kiện:** kiểm tra i < b trước mỗi lần có thể chạy thân vòng lặp.
3. **Thực hiện thân:** chạy các câu lệnh bên trong khi điều kiện đúng.
4. **Cập nhật:** thay đổi chỉ số thành i + d sau mỗi lượt chạy thân.

Cần phân biệt ba đại lượng:

- **Số lượt lặp:** số giá trị chỉ số thỏa điều kiện và vì vậy thân vòng lặp được chạy.
- **Số lần kiểm tra điều kiện:** với vòng for chuẩn kết thúc bình thường, đại lượng này bằng số lượt lặp cộng một. Lần kiểm tra cuối cùng cho kết quả sai và làm vòng lặp dừng.
- **Số lần cập nhật:** trong dạng vòng lặp chuẩn, chỉ số được cập nhật một lần sau mỗi lượt chạy thân, nên bằng số lượt lặp.

Ví dụ:

    for (i = 0; i < 4; i++) {
        process(i);
    }

Các giá trị chỉ số là 0, 1, 2, 3. Thân vòng lặp chạy 4 lần, phép cập nhật chạy 4 lần và điều kiện được kiểm tra 5 lần. Không được lấy 5 lần kiểm tra điều kiện làm số lượt chạy thân.

Quy ước trên áp dụng cho vòng lặp kết thúc bình thường, không có break, return, ngoại lệ hoặc thay đổi chỉ số bất thường trong thân. Khi các cấu trúc này xuất hiện, phải xét luồng điều khiển thực tế.

## 2. Công thức đếm với bước tăng cố định

Giả sử:

- Chỉ số bắt đầu tại số nguyên a.
- Mỗi lượt chỉ số tăng thêm số nguyên dương d.
- Điều kiện là i < b hoặc i <= b.
- Chỉ số không bị thay đổi ở nơi khác trong thân vòng lặp.

Dãy chỉ số có dạng:

\[
a,\ a+d,\ a+2d,\ a+3d,\ \ldots
\]

Ở lượt thứ k, bắt đầu đếm k từ 0, chỉ số là:

\[
i_k = a + kd
\]

Số lượt lặp chính là số giá trị nguyên k >= 0 làm cho i_k thỏa điều kiện dừng.

### 2.1. Cận cuối mở: i < b

Điều kiện để lượt thứ k chạy là:

\[
a + kd < b
\]

Suy ra:

\[
k < \frac{b-a}{d}
\]

Với a < b, số giá trị nguyên không âm thỏa điều kiện là:

\[
\boxed{N = \left\lceil \frac{b-a}{d} \right\rceil}
\]

Nếu a >= b, vòng lặp không chạy lượt nào. Có thể gộp hai trường hợp bằng:

\[
\boxed{N = \max\left(0,\left\lceil \frac{b-a}{d} \right\rceil\right)}
\]

Trong đó ceil(x) là phép làm tròn lên đến số nguyên gần nhất lớn hơn hoặc bằng x.

Ví dụ:

    for (i = 2; i < 11; i += 3) {
        process(i);
    }

Dãy chỉ số là 2, 5, 8. Giá trị tiếp theo là 11, không thỏa điều kiện i < 11. Do đó:

\[
N = \left\lceil \frac{11-2}{3} \right\rceil
  = \lceil 3 \rceil
  = 3
\]

Một ví dụ khác:

    for (i = 2; i < 10; i += 3) {
        process(i);
    }

Dãy vẫn là 2, 5, 8, nên có 3 lượt. Công thức cho kết quả:

\[
N = \left\lceil \frac{10-2}{3} \right\rceil
  = \lceil 2.67 \rceil
  = 3
\]

Ví dụ thứ hai cho thấy không thể chỉ chia khoảng cách cho bước nhảy rồi bỏ phần dư. Nếu còn một phần khoảng cách đủ để chỉ số tiếp tục nhỏ hơn cận, phải tính thêm một lượt.

### 2.2. Cận cuối đóng: i <= b

Lúc này, điều kiện chạy là:

\[
a + kd \le b
\]

Với a <= b, số lượt là:

\[
\boxed{N = \left\lfloor \frac{b-a}{d} \right\rfloor + 1}
\]

Nếu a > b, số lượt bằng 0. Ký hiệu floor(x) là phép làm tròn xuống đến số nguyên gần nhất nhỏ hơn hoặc bằng x.

Ví dụ:

    for (i = 2; i <= 11; i += 3) {
        process(i);
    }

Dãy chỉ số là 2, 5, 8, 11, nên:

\[
N = \left\lfloor \frac{11-2}{3} \right\rfloor + 1
  = 3 + 1
  = 4
\]

So sánh hai điều kiện:

| Vòng lặp | Dãy chỉ số | Số lượt |
|---|---|---:|
| i = 2; i < 11; i += 3 | 2, 5, 8 | 3 |
| i = 2; i <= 11; i += 3 | 2, 5, 8, 11 | 4 |
| i = 2; i < 10; i += 3 | 2, 5, 8 | 3 |
| i = 2; i <= 10; i += 3 | 2, 5, 8 | 3 |

Dấu < hay <= chỉ làm thay đổi số lượt khi cận cuối thực sự là một giá trị mà dãy chỉ số có thể đạt tới.

### 2.3. Công thức tổng quát cho cận và bước tăng

Với d > 0, có thể tra nhanh:

| Điều kiện chạy | Số lượt |
|---|---|
| i < b | Nếu a < b: ceil((b-a)/d), ngược lại 0 |
| i <= b | Nếu a <= b: floor((b-a)/d) + 1, ngược lại 0 |

Các công thức giả định a, b, d là số nguyên và d dương. Nếu bước nhảy là số thực, phép đếm còn phụ thuộc vào quy tắc biểu diễn và làm tròn số của ngôn ngữ; không nên áp dụng máy móc công thức số nguyên.

## 3. Vòng lặp giảm và bước nhảy âm

Không phải vòng lặp nào cũng tăng chỉ số. Với bước giảm, chỉ số có dạng:

\[
a,\ a-q,\ a-2q,\ldots
\]

Trong phần này, gọi q là độ lớn bước giảm, tức q > 0, và mỗi lần cập nhật là i = i - q.

### 3.1. Điều kiện i > b

Với cận cuối mở, các chỉ số phải lớn hơn b. Số lượt là:

\[
\boxed{N = \max\left(0,\left\lceil \frac{a-b}{q} \right\rceil\right)}
\]

Ví dụ:

    for (i = 10; i > 3; i -= 2) {
        process(i);
    }

Dãy chỉ số là 10, 8, 6, 4. Giá trị tiếp theo là 2, không còn lớn hơn 3. Số lượt:

\[
N = \left\lceil \frac{10-3}{2} \right\rceil = 4
\]

### 3.2. Điều kiện i >= b

Với cận cuối đóng:

\[
\boxed{
N =
\begin{cases}
\left\lfloor \frac{a-b}{q} \right\rfloor + 1, & a \ge b\\
0, & a < b
\end{cases}
}
\]

Ví dụ:

    for (i = 10; i >= 3; i -= 2) {
        process(i);
    }

Dãy chỉ số vẫn là 10, 8, 6, 4. Chỉ số tiếp theo là 2, nên cận 3 không được chạm tới. Số lượt vẫn là 4.

Bảng tra nhanh cho bước giảm:

| Điều kiện chạy | Số lượt |
|---|---|
| i > b | max(0, ceil((a-b)/q)) |
| i >= b | Nếu a >= b: floor((a-b)/q) + 1, ngược lại 0 |

Một điểm dễ nhầm là điều kiện có dấu bằng không bảo đảm vòng lặp thực hiện thêm một lượt. Lượt bổ sung chỉ xuất hiện nếu dãy chỉ số thực sự đi qua đúng cận.

### 3.3. Trường hợp bước nhảy bằng 0 hoặc không đi về phía cận

Nếu điều kiện là i < b nhưng chỉ số được cập nhật bằng i = i - 1, một vòng lặp bắt đầu với a < b sẽ không tiến đến trạng thái dừng; chỉ số ngày càng nhỏ. Tương tự, bước nhảy bằng 0 khiến chỉ số không đổi. Những vòng lặp này có thể không kết thúc.

Khi đếm số lượt, hãy kiểm tra hướng cập nhật trước khi áp dụng công thức. Công thức chỉ có ý nghĩa khi dãy chỉ số tiến về phía làm điều kiện dừng trở thành sai.

## 4. Đếm trực tiếp từ phạm vi chỉ số

Trong thuật toán, chỉ số thường được xác định từ kích thước mảng hoặc đoạn dữ liệu.

### 4.1. Duyệt toàn bộ mảng

Mảng có n phần tử và đánh chỉ số từ 0 đến n - 1:

    for (i = 0; i < n; i++) {
        process(array[i]);
    }

Các chỉ số là:

\[
0,1,2,\ldots,n-1
\]

Có đúng n lượt khi n > 0; nếu n = 0, vòng lặp không chạy. Vì vậy, số lượt là n với giả thiết n là kích thước không âm.

Nếu cấu trúc dữ liệu sử dụng chỉ số từ 1 đến n:

    for (i = 1; i <= n; i++) {
        process(array[i]);
    }

Số lượt cũng là n. Hai cách đánh chỉ số khác nhau nhưng cùng duyệt một số phần tử.

### 4.2. Duyệt một đoạn đóng [L, R]

Nếu mỗi số nguyên từ L đến R đều được duyệt đúng một lần, số phần tử là:

\[
\boxed{N = \max(0,R-L+1)}
\]

Ví dụ, đoạn [4, 9] gồm 4, 5, 6, 7, 8, 9, có 6 phần tử. Không được dùng R - L cho đoạn đóng vì cách đó bỏ mất một đầu mút.

Với đoạn nửa mở [L, R), tức lấy L nhưng không lấy R, số phần tử là:

\[
\boxed{N = \max(0,R-L)}
\]

Đoạn nửa mở thường thuận tiện khi biểu diễn một đoạn mảng: độ dài đoạn từ vị trí L đến trước R chính là R - L.

### 4.3. Duyệt đoạn với bước nhảy lớn hơn 1

Xét vòng lặp:

    for (i = L; i <= R; i += s) {
        process(i);
    }

Với s > 0, nếu L <= R, số lượt là:

\[
\boxed{N = \left\lfloor \frac{R-L}{s} \right\rfloor + 1}
\]

Nếu L > R, số lượt bằng 0.

Ví dụ, duyệt các vị trí 3, 6, 9, 12 trong đoạn từ 3 đến 13 với bước 3:

\[
N = \left\lfloor \frac{13-3}{3} \right\rfloor + 1
  = 3 + 1
  = 4
\]

Cận 13 không xuất hiện trong dãy vì không thể đến 13 bằng cách bắt đầu ở 3 và mỗi lần tăng 3.

### 4.4. Hàm range với cận cuối không bao gồm

Một số ngôn ngữ, chẳng hạn Python, cung cấp dãy nửa mở: cận cuối không được đưa vào kết quả.

    for i in range(start, stop, step):
        process(i)

- Nếu step > 0, số phần tử là max(0, ceil((stop - start) / step)).
- Nếu step < 0, số phần tử là max(0, ceil((start - stop) / abs(step))).
- Nếu step = 0, Python báo lỗi vì bước nhảy phải khác 0.

Ví dụ:

    list(range(2, 11, 3))

Dãy tạo ra là 2, 5, 8, gồm 3 phần tử. Cận 11 bị loại khỏi dãy.

Khi đọc mã nguồn, cần xác định quy ước cận của ngôn ngữ hoặc API đang dùng. Không thể lấy công thức của đoạn đóng áp dụng cho một dãy nửa mở mà không điều chỉnh.

## 5. Từ số lượt lặp đến thời gian chạy

Đếm được số lượt chưa có nghĩa là đã phân tích xong thời gian chạy. Cần biết chi phí của thân vòng lặp.

Gọi:

- N là số lượt chạy thân.
- c(i_k) là chi phí của thân ở lượt có chỉ số i_k.
- c_0 là chi phí khởi tạo và các thao tác cố định khác.

Khi đó, có thể mô tả tổng chi phí bằng:

\[
T = c_0 + \sum_{k=0}^{N-1} c(i_k)
\]

Nếu thân vòng lặp thực hiện một lượng công việc bị chặn bởi hằng số, không phụ thuộc vào chỉ số hoặc kích thước đầu vào, thì:

\[
T(N)=\Theta(N)
\]

Ví dụ:

    for (i = 0; i < n; i++) {
        count++;
    }

Mỗi lượt chỉ thực hiện một phép tăng biến, nên thời gian là \Theta(n).

Nhưng nếu thân vòng lặp cũng chứa một phép duyệt dữ liệu, chi phí của từng lượt có thể thay đổi. Khi đó phải cộng chi phí theo từng lượt thay vì chỉ kết luận từ số lượt bên ngoài.

Ví dụ:

    for (i = 1; i <= n; i++) {
        for (j = 1; j <= i; j++) {
            count++;
        }
    }

Vòng ngoài chạy n lượt. Ở lượt có i = 1, vòng trong chạy 1 lượt; ở lượt i = 2, vòng trong chạy 2 lượt; và cứ thế. Tổng số lần thực hiện count++ là:

\[
T(n)=1+2+\cdots+n
\]

Dùng công thức tổng cấp số cộng:

\[
T(n)=\frac{n(n+1)}{2}
\]

Do đó:

\[
T(n)=\Theta(n^2)
\]

Đây là lý do cần xác định cận thực tế của từng vòng lặp, đặc biệt khi các cận phụ thuộc vào chỉ số của vòng ngoài.

## 6. Đếm vòng lặp lồng nhau

### 6.1. Hai phạm vi độc lập

Nếu vòng ngoài chạy N_1 lượt và mỗi lượt của nó làm vòng trong chạy đúng N_2 lượt, tổng số lần chạy thân trong là:

\[
N = N_1 \times N_2
\]

Ví dụ:

    for (i = 0; i < n; i++) {
        for (j = 0; j < m; j++) {
            process(i, j);
        }
    }

Vòng ngoài có n lượt; mỗi lượt, vòng trong có m lượt. Thân trong chạy n * m lần. Nếu m = n, số lượt là n^2, tương ứng thời gian \Theta(n^2) khi thân trong có chi phí hằng số.

Phép nhân chỉ đúng trực tiếp khi số lượt của vòng trong không đổi theo lượt ngoài.

### 6.2. Cận vòng trong phụ thuộc vòng ngoài

Ví dụ:

    for (i = 0; i < n; i++) {
        for (j = 0; j <= i; j++) {
            process(i, j);
        }
    }

Với mỗi giá trị i, vòng trong chạy i + 1 lượt. Tổng số lượt là:

\[
N = \sum_{i=0}^{n-1}(i+1)
  = 1+2+\cdots+n
  = \frac{n(n+1)}{2}
\]

Vì vậy, thời gian là \Theta(n^2) nếu mỗi lần gọi process có chi phí hằng số.

Nếu điều kiện vòng trong là j < i, tổng số lượt sẽ là:

\[
N = \sum_{i=0}^{n-1}i
  = \frac{n(n-1)}{2}
\]

Cả hai đều thuộc \Theta(n^2), nhưng số lượt chính xác khác nhau. Khi cần chứng minh một giới hạn chính xác, khi kiểm tra chỉ số mảng hoặc khi tính số phép toán cụ thể, khác biệt này rất quan trọng.

### 6.3. Nhìn vòng lặp như một miền các cặp chỉ số

Có thể hiểu vòng lặp lồng nhau bằng cách đếm các cặp (i, j) thỏa điều kiện:

- Vòng ngoài xác định các giá trị i.
- Với mỗi i, vòng trong xác định những giá trị j được phép.
- Mỗi cặp hợp lệ tương ứng với một lần chạy thân trong.

Với điều kiện 0 <= j <= i < n, các cặp chỉ số tạo thành một miền tam giác. Với điều kiện 0 <= i < n và 0 <= j < m, miền chỉ số là hình chữ nhật và có n * m cặp.

Cách nhìn này giúp tránh nhầm lẫn khi có nhiều cận phụ thuộc nhau. Hãy viết tổng theo biến ngoài trước, rồi mới rút gọn.

## 7. Các vòng lặp không tăng hoặc giảm theo bước cố định

Công thức cấp số cộng ở các phần trước không áp dụng trực tiếp cho mọi vòng lặp. Nếu chỉ số được nhân, chia hoặc cập nhật theo một quy tắc khác, hãy mô tả dãy giá trị rồi giải bất đẳng thức dừng.

Ví dụ:

    i = 1;
    while (i <= n) {
        process(i);
        i = i * 2;
    }

Dãy chỉ số là:

\[
1,2,4,8,\ldots,2^k
\]

Vòng lặp tiếp tục khi:

\[
2^k \le n
\]

Với n >= 1, giá trị lớn nhất của k là \lfloor \log_2 n \rfloor. Vì k bắt đầu từ 0, số lượt là:

\[
N = \lfloor \log_2 n \rfloor + 1
\]

Do đó thời gian là \Theta(\log n) nếu thân vòng lặp có chi phí hằng số.

Quy trình chung vẫn giống nhau:

1. Viết giá trị chỉ số ở lượt thứ k.
2. Đặt giá trị đó vào điều kiện tiếp tục.
3. Giải bất đẳng thức để tìm các giá trị k hợp lệ.
4. Đếm số giá trị nguyên không âm của k.

Với bước cộng cố định, dãy là cấp số cộng. Với bước nhân cố định, dãy thường là cấp số nhân. Nhận diện đúng dạng dãy là bước quan trọng trước khi chọn công thức.

## 8. Mối liên hệ với tính đúng đắn và kết thúc

Số lượt lặp là một phần của lập luận về hành vi thuật toán. Một vòng lặp đúng cần xử lý đủ các chỉ số dự định và dừng sau một số hữu hạn lượt.

Khi phân tích, hãy kiểm tra ba điểm:

- **Khởi đầu:** giá trị ban đầu có nằm trong phạm vi cần duyệt không? Nếu phạm vi rỗng, vòng lặp có chạy 0 lượt như mong muốn không?
- **Tiến triển:** mỗi lần cập nhật có đưa chỉ số về gần điều kiện dừng không? Bước nhảy có đúng dấu và khác 0 không?
- **Điểm dừng:** giá trị tiếp theo sau lượt cuối có làm điều kiện sai không? Có bỏ sót hoặc xử lý lặp lại một chỉ số không?

Một cách chứng minh kết thúc thường dùng là chọn một đại lượng nguyên không âm, gọi là biến thể kết thúc, sao cho nó giảm sau mỗi lượt và không thể giảm mãi. Với vòng lặp tăng từ a đến b, có thể dùng khoảng cách còn lại đến cận, miễn là bước cập nhật và điều kiện bảo đảm khoảng cách tiến về 0.

Cũng cần chú ý đến kiểu số của ngôn ngữ. Nếu chỉ số dùng số nguyên có giới hạn và phép cộng gây tràn, dãy chỉ số trên lý thuyết có thể khác hành vi thực tế. Trong các thuật toán xử lý dữ liệu lớn, hãy bảo đảm kiểu dữ liệu đủ chứa cận và kết quả cập nhật.

## 9. Những lỗi đếm thường gặp

1. **Nhầm cận mở với cận đóng.** Vòng i < n và i <= n có thể khác nhau một lượt.
2. **Quên cộng 1 ở đoạn đóng.** Đoạn nguyên từ L đến R có R - L + 1 phần tử khi L <= R.
3. **Bỏ qua phần dư.** Với bước nhảy lớn hơn 1, phải dùng ceil hoặc floor đúng theo điều kiện; chia nguyên đơn thuần có thể cho kết quả sai.
4. **Giả định luôn có ít nhất một lượt.** Nếu giá trị ban đầu đã vi phạm điều kiện, vòng lặp chạy 0 lượt.
5. **Nhầm số lần kiểm tra với số lần chạy thân.** Vòng lặp kết thúc bình thường thường kiểm tra điều kiện thêm một lần cuối.
6. **Nhân số lượt của các vòng lồng nhau dù cận phụ thuộc nhau.** Cần lập tổng khi số lượt vòng trong thay đổi theo vòng ngoài.
7. **Bỏ qua hướng cập nhật.** Bước nhảy sai dấu hoặc bằng 0 có thể làm vòng lặp không kết thúc.
8. **Chỉ đếm lượt mà bỏ qua chi phí thân.** Một vòng lặp n lượt với thân có chi phí \Theta(n) có thể tạo ra tổng thời gian \Theta(n^2).

Một thói quen hữu ích là liệt kê vài giá trị chỉ số đầu tiên và giá trị ngay sau lượt cuối. Việc này thường phát hiện lỗi lệch một đơn vị trước khi áp dụng công thức.

## 10. Ví dụ tổng hợp

### Ví dụ 1: Bước tăng không chia hết khoảng cách

    for (i = 3; i < 20; i += 4) {
        process(i);
    }

Dãy chỉ số là 3, 7, 11, 15, 19. Có 5 lượt:

\[
N = \left\lceil \frac{20-3}{4} \right\rceil
  = \lceil 4.25 \rceil
  = 5
\]

Sau lượt cuối, i thành 23 và điều kiện 23 < 20 sai.

### Ví dụ 2: Bước giảm chạm đúng cận

    for (i = 20; i >= 2; i -= 3) {
        process(i);
    }

Dãy chỉ số là 20, 17, 14, 11, 8, 5, 2. Có 7 lượt:

\[
N = \left\lfloor \frac{20-2}{3} \right\rfloor + 1
  = 6 + 1
  = 7
\]

Sau lượt cuối, i thành -1 và điều kiện i >= 2 sai.

### Ví dụ 3: Đếm số cặp chỉ số

    for (i = 1; i <= n; i++) {
        for (j = i; j <= n; j++) {
            process(i, j);
        }
    }

Với mỗi i, vòng trong chạy từ i đến n, có n - i + 1 lượt. Tổng số lượt là:

\[
N = \sum_{i=1}^{n}(n-i+1)
  = n+(n-1)+\cdots+1
  = \frac{n(n+1)}{2}
\]

Do đó, nếu thân trong có chi phí hằng số, thời gian là \Theta(n^2).

### Ví dụ 4: Thân vòng lặp có chi phí phụ thuộc chỉ số

    for (i = 1; i <= n; i++) {
        for (j = 1; j <= i; j++) {
            for (k = 1; k <= 3; k++) {
                process(i, j, k);
            }
        }
    }

Với mỗi i, có i giá trị j; với mỗi cặp (i, j), vòng k chạy đúng 3 lượt. Tổng số lần gọi process là:

\[
N = 3\sum_{i=1}^{n}i
  = 3\cdot\frac{n(n+1)}{2}
\]

Hệ số 3 không ảnh hưởng bậc tăng trưởng, nên thời gian là \Theta(n^2).

## 11. Bài tập tự kiểm tra

### Bài 1

Vòng lặp sau chạy thân bao nhiêu lần?

    for (i = 4; i < 25; i += 5) {
        work();
    }

**Đáp án:** Dãy chỉ số là 4, 9, 14, 19, 24, có 5 lượt. Công thức:

\[
N = \left\lceil \frac{25-4}{5} \right\rceil
  = \lceil 4.2 \rceil
  = 5
\]

### Bài 2

Vòng lặp sau chạy thân bao nhiêu lần?

    for (i = 18; i >= 6; i -= 4) {
        work();
    }

**Đáp án:** Dãy chỉ số là 18, 14, 10, 6, có 4 lượt:

\[
N = \left\lfloor \frac{18-6}{4} \right\rfloor + 1
  = 3 + 1
  = 4
\]

### Bài 3

Xác định số lần chạy thân trong:

    for (i = 0; i < n; i++) {
        for (j = 0; j < 2 * i; j++) {
            work();
        }
    }

**Đáp án:** Với mỗi i, vòng trong chạy 2i lượt. Tổng số lượt là:

\[
N = \sum_{i=0}^{n-1}2i
  = 2\cdot\frac{(n-1)n}{2}
  = n(n-1)
\]

Vì vậy, thời gian là \Theta(n^2) khi work() có chi phí hằng số.

### Bài 4

Một vòng lặp bắt đầu tại i = 1, mỗi lượt nhân i với 2 và tiếp tục khi i < n. Với n > 1, số lượt là bao nhiêu?

**Đáp án:** Các giá trị là 1, 2, 4, ... Lượt có số mũ k chạy khi 2^k < n, tức k < log2(n). Số số nguyên không âm thỏa điều kiện là:

\[
N = \lceil \log_2 n \rceil
\]

Thời gian là \Theta(\log n).

## 12. Quy trình thực hành khi phân tích một vòng lặp

Khi gặp một đoạn mã mới, hãy làm lần lượt:

1. Xác định giá trị khởi tạo của chỉ số.
2. Ghi rõ điều kiện tiếp tục, đặc biệt là dấu <, <=, > hay >=.
3. Xác định phép cập nhật và hướng thay đổi của chỉ số.
4. Viết dãy chỉ số ở lượt thứ k.
5. Giải điều kiện để tìm các giá trị k hợp lệ, đồng thời xét trường hợp phạm vi rỗng.
6. Nếu có nhiều vòng lặp, xác định cận nào độc lập và cận nào phụ thuộc; dùng phép nhân hoặc tổng tương ứng.
7. Tính chi phí thân vòng lặp rồi cộng qua tất cả lượt.
8. Kiểm tra lại bằng cách liệt kê dãy chỉ số cho một đầu vào nhỏ.

Kết quả đếm chính xác giúp xây dựng hàm thời gian. Sau đó, dùng ký pháp tiệm cận để mô tả tốc độ tăng khi kích thước đầu vào lớn. Với thân có chi phí hằng số, số lượt thường quyết định trực tiếp bậc thời gian; với thân có chi phí thay đổi, tổng chi phí theo chỉ số mới là căn cứ kết luận.

