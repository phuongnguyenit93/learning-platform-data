# Chặn chiều cao của cấu trúc ngẫu nhiên ở mức định hướng

Chiều cao là một đại lượng quan trọng khi đánh giá cấu trúc dữ liệu dạng cây hoặc nhiều tầng. Chiều cao lớn có thể làm tăng số bước đi theo nhánh, số mức cần duyệt và độ sâu đệ quy. Với cấu trúc ngẫu nhiên, chiều cao là biến ngẫu nhiên: nó phụ thuộc vào các lần tung đồng xu, chọn mức hoặc gán ưu tiên trong quá trình xây dựng.

Phân tích chỉ ra chiều cao kỳ vọng là `O(log n)` chưa đủ để kết luận cấu trúc có chiều cao `O(log n)` với xác suất rất cao. Muốn có cận xác suất cao, ta cần kiểm soát xác suất xuất hiện một cấu trúc quá cao. Một kỹ thuật định hướng thường dùng là tìm xác suất một thành phần đạt mức `h`, sau đó dùng union bound để chặn xác suất ít nhất một trong `n` thành phần vượt ngưỡng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, cận xác suất giúp đánh giá hiệu năng của thuật toán ngẫu nhiên ngoài giá trị trung bình. Bài này dùng Skip List làm ví dụ chính: chiều cao của mỗi tháp có đuôi hình học, nên có thể chặn chiều cao cực đại bằng union bound, suy ra cận `O(log(n/δ))` với xác suất ít nhất `1-δ`, và phân biệt kết quả này với cận kỳ vọng.

## 1. Chiều cao là biến ngẫu nhiên

Với cây, chiều cao thường là số cạnh lớn nhất trên một đường từ gốc đến lá. Với Skip List, chiều cao là số tầng được tạo ra. Cần định nghĩa rõ có tính tầng đáy hay không; khác biệt một đơn vị không làm thay đổi bậc tiệm cận nhưng ảnh hưởng công thức chính xác.

Gọi `H` là chiều cao của cấu trúc được xây dựng từ `n` phần tử. Vì cấu trúc được tạo bằng các lựa chọn ngẫu nhiên, `H` thay đổi theo kết quả ngẫu nhiên. Ta quan tâm đến ít nhất ba câu hỏi:

- `E[H]` là chiều cao trung bình.
- `Pr(H ≥ h)` là xác suất chiều cao đạt hoặc vượt một ngưỡng `h`.
- Tìm `h(n,δ)` sao cho `Pr(H ≤ h(n,δ)) ≥ 1-δ`.

Phát biểu cuối là một cận xác suất cao. Nó cho biết với xác suất ít nhất `1-δ`, chiều cao không vượt ngưỡng đã nêu.

## 2. Mô hình Skip List

Skip List lưu các khóa có thứ tự ở tầng đáy. Mỗi phần tử được thăng lên tầng tiếp theo với xác suất `p`, trong đó `0 < p < 1`. Các lần thăng tầng của một phần tử được thực hiện độc lập cho đến khi phần tử không được thăng tiếp.

Đặt `X_i` là số lần phần tử `i` được thăng tầng phía trên tầng đáy. Khi đó:

`Pr(X_i ≥ h) = p^h` với `h ≥ 0`.

Đây là đuôi hình học. Một phần tử phải thắng liên tiếp `h` lần tung đồng xu để đạt ít nhất `h` tầng bổ sung.

Gọi `M_n = max(X_1, X_2, ..., X_n)` là số lần thăng tầng lớn nhất trong `n` phần tử. Nếu tính cả tầng đáy, chiều cao là:

`H = 1 + M_n`.

Phân tích dưới đây giả định mỗi phần tử có đuôi hình học như trên. Để dùng union bound, không cần các chiều cao `X_i` độc lập với nhau; chỉ cần xác suất biên `Pr(X_i ≥ h)=p^h` đúng cho từng phần tử. Mô hình Skip List thông thường có các lần tung đồng xu độc lập, nên giả định này được thỏa mãn.

## 3. Chặn xác suất chiều cao vượt ngưỡng

Sự kiện cấu trúc có chiều cao vượt ngưỡng xuất hiện khi ít nhất một phần tử được thăng lên quá cao. Ta có:

`{M_n ≥ h} = {X_1 ≥ h hoặc X_2 ≥ h hoặc ... hoặc X_n ≥ h}`.

Theo union bound:

`Pr(M_n ≥ h) ≤ Σ(i=1..n) Pr(X_i ≥ h)`.

Vì mỗi phần tử có xác suất đạt ít nhất `h` lần thăng tầng là `p^h`, suy ra:

\[
\Pr(M_n\ge h)\le np^h.
\]

Do `H=1+M_n`, với mọi `h≥1` ta cũng có:

\[
\Pr(H>h)=\Pr(M_n\ge h)\le np^h.
\]

Đây là cận đuôi cho chiều cao cực đại. Nó không yêu cầu tính chính xác xác suất các phần tử cùng đạt tầng cao; chỉ cần cộng các xác suất riêng lẻ, nên thường dễ áp dụng.

## 4. Chọn ngưỡng để đạt xác suất ít nhất `1-δ`

Ta muốn xác suất cấu trúc cao hơn `h` không vượt quá `δ`, với `0<δ<1`. Từ bất đẳng thức:

\[
np^h\le\delta,
\]

ta chọn:

\[
h\ge\log_{1/p}\left(\frac{n}{\delta}\right).
\]

Do `h` là số nguyên, đặt:

\[
h=\left\lceil\log_{1/p}\left(\frac{n}{\delta}\right)\right\rceil.
\]

Khi đó `np^h≤δ`, và do đó:

\[
\Pr(H\le h)\ge 1-\delta.
\]

Với `p` là hằng số cố định, ta có:

\[
h=O\left(\log n+\log\frac{1}{\delta}\right).
\]

Nếu chọn `δ=n^{-c}` với hằng số `c>0`, thì:

\[
h=O(\log n),
\]

và xác suất thất bại không quá `n^{-c}`. Đây là phát biểu chiều cao `O(log n)` với xác suất cao theo kích thước đầu vào.

## 5. Ví dụ số với xác suất thất bại rất nhỏ

Giả sử Skip List có `n=1.000.000` phần tử và xác suất thăng tầng `p=1/2`. Muốn xác suất chiều cao vượt ngưỡng không quá `δ=10^{-6}`, ta chọn:

\[
h=\left\lceil\log_2\left(\frac{10^6}{10^{-6}}\right)\right\rceil
=\lceil\log_2(10^{12})\rceil=40.
\]

Do đó:

\[
\Pr(H>40)\le 10^6\cdot 2^{-40}<10^{-6}.
\]

Nói cách khác, theo mô hình này, chiều cao không quá 40 tầng với xác suất ít nhất `0,999999`. Đây là cận trên xác suất, không phải khẳng định chiều cao thực tế luôn bằng 40 hoặc luôn đạt gần 40.

## 6. Suy ra chiều cao kỳ vọng

Cận xác suất cao cũng cho phép suy ra một cận kỳ vọng. Với biến nguyên không âm `M_n`, ta có công thức đuôi:

\[
\mathbb{E}[M_n]=\sum_{h=1}^{\infty}\Pr(M_n\ge h).
\]

Đặt `h_0 = ceil(log_{1/p} n)`. Với `h≤h_0`, chặn xác suất đơn giản bằng 1. Với `h>h_0`, dùng union bound:

\[
\mathbb{E}[M_n]
\le h_0+\sum_{h=h_0+1}^{\infty}np^h.
\]

Tổng phía sau là cấp số nhân:

\[
\sum_{h=h_0+1}^{\infty}np^h
=\frac{np^{h_0+1}}{1-p}
\le\frac{p}{1-p},
\]

vì `np^{h_0}≤1`. Do đó:

\[
\mathbb{E}[H]=1+\mathbb{E}[M_n]
\le 1+h_0+\frac{p}{1-p}
=O(\log n),
\]

khi `p` là hằng số cố định. Như vậy, cùng một mô hình đuôi hình học cho cả cận kỳ vọng và cận xác suất cao.

## 7. Vì sao chỉ biết kỳ vọng chưa đủ?

Giả sử ta chỉ biết `E[H]≤C log n`. Bất đẳng thức Markov cho:

\[
\Pr(H\ge a\log n)
\le\frac{\mathbb{E}[H]}{a\log n}
\le\frac{C}{a}.
\]

Cận này giảm theo `a`, nhưng không tự động giảm theo `n` nếu `a` là hằng số. Vì vậy, chỉ từ kỳ vọng `O(log n)` ta chưa suy ra được xác suất chiều cao vượt `c log n` là `n^{-c'}`.

Trong Skip List, ta có thêm thông tin về đuôi hình học của từng tháp. Union bound dùng trực tiếp thông tin đó để thu được:

\[
\Pr(H>c\log n)\le np^{c\log n},
\]

với hằng số `c` đủ lớn để vế phải giảm theo một lũy thừa của `n`. Cận xác suất cao mạnh hơn kết luận chỉ dựa trên kỳ vọng.

## 8. Vai trò của tham số thăng tầng `p`

Tham số `p` ảnh hưởng đến chiều cao và số nút xuất hiện ở các tầng trên:

- `p` nhỏ làm xác suất một phần tử được thăng nhiều tầng giảm nhanh; cấu trúc thường thấp hơn nhưng các tầng trên thưa hơn.
- `p` lớn làm nhiều phần tử được thăng tầng; chiều cao có thể tăng và số liên kết ở tầng trên cũng tăng.
- `p` cố định trong `(0,1)` cho cận chiều cao `O(log n)`; hằng số ẩn phụ thuộc `1/log(1/p)`.

Ta có thể viết:

\[
\log_{1/p}n=\frac{\ln n}{\ln(1/p)}.
\]

Khi `p` tiến gần 1, mẫu số `ln(1/p)` nhỏ, nên hệ số của `ln n` tăng. Nếu `p` thay đổi theo `n`, không được coi hệ số này là hằng số; cần giữ công thức phụ thuộc `p`.

## 9. Chiều cao không đồng nghĩa với toàn bộ thời gian tìm kiếm

Chiều cao chặn số tầng mà thuật toán có thể đi qua theo chiều dọc. Nhưng thời gian tìm kiếm trong Skip List còn phụ thuộc số bước đi ngang ở mỗi tầng. Một cận chiều cao `O(log n)` tự nó chưa chứng minh toàn bộ thao tác tìm kiếm tốn `O(log n)`.

Để phân tích tìm kiếm, cần thêm một lập luận về khoảng cách giữa các nút được thăng tầng hoặc số bước đi ngang trên mỗi tầng. Có thể dùng đuôi hình học và các cận xác suất để chặn số nút cần đi qua ở từng tầng, rồi kết hợp với cận số tầng.

Tách hai đại lượng giúp tránh kết luận quá mức: kết quả của bài này là cận cho chiều cao; cận thời gian tìm kiếm cần một phân tích bổ sung về đường đi ngang.

## 10. Khái quát phương pháp cho cấu trúc ngẫu nhiên khác

Ý tưởng union bound có thể dùng cho nhiều cấu trúc khác nếu xác định được các sự kiện thành phần:

1. Chọn một tập hữu hạn các thành phần có thể gây ra chiều cao lớn, chẳng hạn các nút hoặc tháp.
2. Với mỗi thành phần `i`, chặn xác suất `Pr(E_i)` rằng nó đạt mức bất lợi.
3. Viết sự kiện cấu trúc xấu là hợp của các sự kiện thành phần.
4. Dùng `Pr(∪E_i)≤ΣPr(E_i)` để chặn xác suất toàn cục.
5. Chọn ngưỡng sao cho tổng xác suất không vượt `δ`.

Trong cây tìm kiếm nhị phân ngẫu nhiên hoặc treap, một chứng minh chiều cao thường cần một bổ đề đuôi cho độ sâu hoặc xác suất tồn tại đường đi dài. Không thể lấy công thức của Skip List áp dụng trực tiếp cho cây nhị phân nếu cơ chế ngẫu nhiên khác nhau. Tuy nhiên, khuôn mẫu chung vẫn là xây dựng cận đuôi cho sự kiện xấu rồi tổng hợp trên các thành phần.

## 11. Những lỗi thường gặp

**Đồng nhất chiều cao kỳ vọng với chiều cao luôn nhỏ.** `E[H]=O(log n)` không nói mọi lần chạy đều có chiều cao `O(log n)`.

**Dùng union bound mà không xác định sự kiện thành phần.** Cần chỉ rõ sự kiện `X_i≥h` và vì sao chiều cao lớn buộc ít nhất một sự kiện như vậy xảy ra.

**Quên nhân với số thành phần.** Cận cho một tháp là `p^h`; cận cho toàn bộ `n` tháp cần thêm hệ số `n`.

**Giả định độc lập khi union bound không cần.** Union bound đúng ngay cả khi các sự kiện phụ thuộc; điều cần là xác suất biên được chặn.

**Chọn ngưỡng sai chiều.** Muốn `np^h≤δ`, cần `h≥log_{1/p}(n/δ)` vì `0<p<1`.

**Coi cận xác suất là bảo đảm tuyệt đối.** Cận `1-δ` vẫn cho phép xác suất nhỏ xảy ra cấu trúc cao hơn ngưỡng.

**Suy ra thời gian tìm kiếm chỉ từ chiều cao.** Cần chặn cả số bước đi ngang ở mỗi tầng.

**Bỏ qua tham số `p`.** Cận `O(log n)` giả định `p` cố định; nếu `p` thay đổi theo `n`, hằng số có thể không còn cố định.

## 12. Quy trình xây dựng cận chiều cao xác suất cao

Khi phân tích chiều cao của một cấu trúc ngẫu nhiên, hãy thực hiện:

1. **Định nghĩa chiều cao:** xác định số cạnh, số tầng hoặc số mức được tính.
2. **Mô hình hóa thành phần:** xác định biến ngẫu nhiên cho chiều cao của từng nút hoặc tháp.
3. **Tìm cận đuôi:** suy ra `Pr(X_i≥h)` từ cơ chế ngẫu nhiên.
4. **Liên hệ với sự kiện toàn cục:** chứng minh cấu trúc cao hơn `h` buộc ít nhất một thành phần vượt `h`.
5. **Dùng union bound:** cộng xác suất của các sự kiện thành phần.
6. **Chọn ngưỡng theo `δ`:** giải bất đẳng thức tổng xác suất `≤δ`.
7. **Phát biểu rõ bảo đảm:** ghi `Pr(H≤h)≥1-δ` và nêu miền tham số.
8. **Tính kỳ vọng nếu cần:** dùng công thức tổng đuôi, không thay thế cận xác suất cao.
9. **Tách các chi phí khác:** nếu phân tích thao tác tìm kiếm, chặn thêm số bước ngang hoặc công việc trên mỗi tầng.

Với Skip List có xác suất thăng tầng cố định `p`, chiều cao của một tháp có đuôi `p^h`. Union bound trên `n` phần tử cho `Pr(H>h)≤np^h`; chọn `h=ceil(log_{1/p}(n/δ))` thu được chiều cao `O(log(n/δ))` với xác suất ít nhất `1-δ`. Kết quả này cho thấy cách chuyển một cận đuôi cục bộ thành cận xác suất cao cho toàn bộ cấu trúc, đồng thời nhấn mạnh rằng cận kỳ vọng và cận xác suất cao là hai phát biểu khác nhau.
