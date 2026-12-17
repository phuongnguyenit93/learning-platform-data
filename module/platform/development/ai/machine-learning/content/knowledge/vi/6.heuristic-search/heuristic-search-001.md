# Thiết kế heuristic từ hiểu biết bài toán và bài toán được nới lỏng

## Vì sao cần thiết kế heuristic?

Trong module **AI_MACHINE_LEARNING**, một phần quan trọng của việc chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy là xác định **thông tin nào giúp hệ thống ra quyết định tốt hơn**. Với các bài toán tìm đường, lập lịch, giải đố hoặc lập kế hoạch, ta có thể biết chính xác các hành động và chi phí nhưng không đủ tài nguyên để mở rộng mọi trạng thái. **Heuristic** giúp hướng quá trình tìm kiếm về những trạng thái hứa hẹn.

Ví dụ: robot cần đi qua một nhà kho có kệ chắn đường. Thuật toán uniform-cost search (UCS) mở rộng trạng thái theo tổng chi phí **đã đi**. Nếu biết vị trí robot và đích, ta còn có thể ước lượng khoảng cách **chưa đi**. Ước lượng đó có thể giúp A* giảm số trạng thái phải khảo sát mà vẫn tìm được đường tối ưu, miễn là heuristic đáp ứng các điều kiện thích hợp.

Bài học tập trung vào câu hỏi: **làm sao xây dựng một heuristic có cơ sở, thay vì đoán một công thức có vẻ hợp lý?** Hai nguồn quan trọng là:

1. **Hiểu biết về cấu trúc bài toán:** tọa độ, hình học, ràng buộc chuyển trạng thái, giới hạn tốc độ, quy tắc di chuyển, tài nguyên và mục tiêu.
2. **Bài toán được nới lỏng** (*relaxed problem*): cố ý bỏ bớt ràng buộc để tính chi phí tối ưu của một bài toán dễ hơn; chi phí này có thể trở thành **cận dưới** của chi phí cần tìm trong bài toán gốc.

Sau bài này, bạn có thể định nghĩa heuristic, phân biệt tính **chấp nhận được** (*admissible*) và **nhất quán** (*consistent*), thiết kế heuristic từ một bài toán nới lỏng, cài đặt A* trên lưới, kiểm tra giả định và giải thích khi nào một heuristic mạnh hơn lại đáng chi phí tính toán.

## 1. Heuristic ước lượng điều gì?

Xét bài toán tìm kiếm với trạng thái đầu `s_0`, tập trạng thái đích `G`, các hành động hợp lệ và chi phí bước `c(s,s')\ge 0`. Với một trạng thái `s`:

- `g(s)`: chi phí **đã tích lũy** từ `s_0` đến `s` trên đường đang xét.
- `h^*(s)`: **chi phí tối ưu thực sự còn lại** từ `s` đến một đích; đặt `h^*(s)=+\infty` nếu không có đường đến đích.
- `h(s)`: heuristic — giá trị **ước lượng** chi phí còn lại mà thuật toán có thể tính tương đối nhanh.
- `f(s)=g(s)+h(s)`: giá trị ưu tiên trong A*.

\[
h^*(s)=\min_{\pi:s\leadsto G}\sum_{e\in\pi}c(e),
\qquad f(s)=g(s)+h(s).
\]

Ta thường yêu cầu `h(s)\ge 0` và `h(t)=0` với mọi đích `t\in G`. Nếu `h(s)=0` với mọi trạng thái, A* trở thành UCS theo tiêu chí ưu tiên `g(s)`.

| Thuật toán | Ưu tiên trạng thái nào? | Ý nghĩa |
|---|---|---|
| UCS | `g(s)` nhỏ nhất | Chỉ xét chi phí đã đi |
| Greedy best-first search | `h(s)` nhỏ nhất | Chỉ xét chi phí còn lại ước lượng; dễ chọn đường đắt |
| A* | `f(s)=g(s)+h(s)` nhỏ nhất | Kết hợp chi phí đã đi và cận ước lượng phần còn lại |

**Heuristic không phải chi phí cạnh.** Chi phí cạnh thuộc mô hình bài toán, còn heuristic là nhận định về **chi phí đi từ trạng thái hiện tại tới đích**. Không được cộng `h` như thể đó là một chi phí thực sự đã phát sinh hoặc thay thế `g` bằng `h`.

Một heuristic tốt thường đáp ứng ba yêu cầu: **tính nhanh**, **có cơ sở để không đánh giá quá cao chi phí tối ưu** khi cần A* tối ưu, và **phân biệt được** những trạng thái ở xa/gần đích thay vì trả cùng một giá trị.

## 2. Hai thuộc tính phải kiểm soát: admissible và consistent

### 2.1. Tính chấp nhận được (*admissibility*)

Với bài toán tối thiểu hóa chi phí, heuristic **chấp nhận được** nếu:

\[
\boxed{0\le h(s)\le h^*(s)\quad\text{với mọi trạng thái }s}
\]

Tức là `h` **không đánh giá quá cao** chi phí tối ưu còn lại. Đây là cận dưới, không nhất thiết là dự đoán trung bình chính xác nhất.

Ví dụ: khoảng cách ngắn nhất còn lại của robot là 8 bước. Heuristic bằng 4 là admissible; heuristic bằng 8 là admissible và chính xác tại trạng thái ấy; heuristic bằng 10 **không** admissible tại trạng thái đó.

Không thể suy ra heuristic admissible chỉ vì nó thường có sai số nhỏ trên tập kiểm thử. Chỉ một trạng thái mà `h(s)>h^*(s)` cũng đủ làm mất tính chất này trên toàn miền.

### 2.2. Tính nhất quán (*consistency*, hay *monotonicity*)

Heuristic **nhất quán** nếu `h(t)=0` ở mọi trạng thái đích và với **mỗi cạnh hợp lệ** `s\to s'`:

\[
\boxed{h(s)\le c(s,s')+h(s')}.
\]

Đây là bất đẳng thức tam giác theo chi phí: ước lượng từ `s` đến đích không được lớn hơn chi phí đi một bước sang `s'` cộng với ước lượng từ `s'` đến đích.

Vì `g(s')=g(s)+c(s,s')` khi ta đi theo cạnh đó, tính nhất quán dẫn tới:

\[
f(s')=g(s')+h(s')
\ge g(s)+h(s)=f(s).
\]

Vì vậy, trên một đường đi được mở rộng, giá trị `f` không giảm. Với **A* tìm kiếm trên đồ thị, cạnh không âm và heuristic nhất quán**, khi một trạng thái được lấy ra hợp lệ khỏi hàng đợi ưu tiên để chốt, ta không cần mở lại trạng thái đó để tìm đường rẻ hơn.

**Quan hệ giữa hai tính chất:** nếu `h` nhất quán và bằng 0 tại đích, cộng các bất đẳng thức dọc theo một đường tới đích cho thấy `h(s)\le` chi phí đường đó; lấy đường tốt nhất suy ra admissibility. Chiều ngược lại **không đúng nói chung**: heuristic có thể admissible nhưng không consistent.

Ví dụ đồ thị có hai cạnh `S\xrightarrow{1}A\xrightarrow{2}G`. Đặt `h(S)=3`, `h(A)=0`, `h(G)=0`. Các giá trị đều không vượt chi phí thật còn lại `h^*(S)=3`, `h^*(A)=2`, `h^*(G)=0`, nhưng trên cạnh `S\to A` có `3\nleq1+0`. Heuristic này admissible **nhưng không nhất quán**.

**Hệ quả khi triển khai:** A* với heuristic admissible nhưng không consistent có thể cần **mở lại trạng thái** (*reopen*) nếu phát hiện đường tốt hơn tới một trạng thái đã chốt. Phiên bản A* dùng tập `closed` không bao giờ mở lại chỉ có bảo đảm tối ưu thông thường khi heuristic nhất quán (và các điều kiện thuật toán khác được thỏa mãn).

## 3. Thiết kế từ hình học và quy tắc hành động

### 3.1. Lưới đi bốn hướng: Manhattan distance

Giả sử robot đi trên lưới theo bốn hướng **lên, xuống, trái, phải**, mỗi bước có chi phí 1, không đi ra ngoài biên và không được đi vào ô vật cản. Trạng thái là tọa độ `s=(r,c)`; đích là `t=(r_g,c_g)`.

Heuristic Manhattan:

\[
h_{\mathrm{Manhattan}}(s)
=|r-r_g|+|c-c_g|.
\]

**Suy ra từ hành động:** mỗi bước chỉ thay đổi một tọa độ một đơn vị. Để giảm sai khác hàng `|r-r_g|` cần ít nhất bấy nhiêu dịch chuyển theo chiều dọc; tương tự cho cột. Nếu **bỏ mọi vật cản**, số bước ít nhất đúng bằng tổng hai sai khác này. Vật cản chỉ có thể giữ nguyên hoặc làm tăng số bước cần đi. Vậy:

\[
h_{\mathrm{Manhattan}}(s)
=h^*_{\mathrm{không\ vật\ cản}}(s)
\le h^*_{\mathrm{có\ vật\ cản}}(s).
\]

Manhattan cũng **nhất quán**, vì mỗi bước hợp lệ thay đổi tổng khoảng cách Manhattan tới đích nhiều nhất 1:

\[
h_{\mathrm{Manhattan}}(s)
\le 1+h_{\mathrm{Manhattan}}(s').
\]

Heuristic này có giá trị mà không cần biết chính xác robot phải vòng qua kệ nào; nó phản ánh một phần **hiểu biết có thể chứng minh** về bài toán.

**Khi chi phí mỗi bước không đều:** nếu mọi bước bốn hướng có chi phí **ít nhất `c_{\min}\ge0`**, dùng `h(s)=c_{\min}\bigl(|r-r_g|+|c-c_g|\bigr)` vẫn là cận dưới. Nếu chọn chi phí trung bình hoặc tối đa để nhân, heuristic có thể đánh giá quá cao. Nếu chi phí nhỏ nhất bằng 0, công thức cận dưới này có thể không cung cấp nhiều thông tin.

### 3.2. Lưới tám hướng: thay đổi heuristic theo hành động

Giả sử cho phép đi **thêm bốn hướng chéo**, mỗi bước chi phí 1. Từ `(0,0)` đến `(1,1)` chỉ cần **một** bước chéo, nhưng Manhattan trả về 2: **đánh giá quá cao**, nên không còn admissible.

Nếu cả tám hướng cùng có giá 1, một cận dưới tự nhiên là **Chebyshev distance**:

\[
h_{\mathrm{Chebyshev}}(s)=
\max\bigl(|r-r_g|,\ |c-c_g|\bigr).
\]

Nếu bước thẳng có chi phí 1 và bước chéo có chi phí `\sqrt2`, khoảng cách **octile** của lưới không có vật cản là:

\[
\begin{aligned}
\Delta r&=|r-r_g|,\quad \Delta c=|c-c_g|,\\
h_{\mathrm{octile}}(s)
&=\max(\Delta r,\Delta c)
+(\sqrt2-1)\min(\Delta r,\Delta c).
\end{aligned}
\]

Ta đi `\min(\Delta r,\Delta c)` bước chéo và `|\Delta r-\Delta c|` bước thẳng. Khi có vật cản hoặc quy tắc cấm cắt góc, việc bỏ chúng để tạo heuristic không làm đường tối ưu **đắt hơn** bài toán gốc. Cần bảo đảm quy tắc chuyển trạng thái của bài toán nới lỏng vẫn đúng với công thức và đơn vị chi phí.

| Hành động hợp lệ | Chi phí | Heuristic có cơ sở từ lưới không vật cản |
|---|---|---|
| Bốn hướng | 1 mỗi bước | Manhattan |
| Tám hướng | 1 cho cả bước thẳng và chéo | Chebyshev |
| Tám hướng | 1 thẳng, `\sqrt2` chéo | Octile |

**Cảnh báo về ngoại lệ:** nếu lưới còn có cổng dịch chuyển tức thời, băng chuyền hoặc cạnh tắt chi phí thấp, các khoảng cách hình học trên **không còn tự động là cận dưới**. Phải đưa hành động đặc biệt vào mô hình trước khi khẳng định admissibility.

## 4. Thiết kế heuristic bằng bài toán được nới lỏng

### 4.1. Ý tưởng cốt lõi: bỏ ràng buộc để tạo cận dưới

Một **bài toán được nới lỏng** là phiên bản **dễ hơn** của bài toán gốc, thường được tạo bằng cách bỏ một số hạn chế về hành động, va chạm, tài nguyên, thứ tự thực hiện hoặc cho phép một số hành động có chi phí không lớn hơn trước.

Ký hiệu `P` là bài toán gốc, `P_R` là bài toán nới lỏng. Nếu **mọi đường hợp lệ của `P` đều có một đường tương ứng trong `P_R` với chi phí không lớn hơn**, thì:

\[
\boxed{h_R(s):=h^*_{P_R}(s)\le h^*_{P}(s)}.
\]

Lý do: bài toán nới lỏng chọn tối ưu từ **nhiều lựa chọn hơn hoặc lựa chọn rẻ hơn**; nó không thể có chi phí tối ưu lớn hơn lựa chọn tốt nhất trong bài toán gốc. Vì vậy, **chi phí tối ưu chính xác của bài toán nới lỏng** là heuristic admissible cho bài toán gốc.

Phát biểu này cần đủ chặt: nếu ta vô tình **thêm** một ràng buộc mới, tăng chi phí, thay đổi đích hoặc loại mất đường hợp lệ gốc, không thể dùng cùng lập luận.

### 4.2. Từ bài toán gốc đến công thức có thể tính

Một quy trình thiết kế có thể tái sử dụng:

1. **Chốt trạng thái, đích, hành động, chi phí thật.** Ví dụ: robot di chuyển bốn hướng, mỗi bước giá 1, không được xuyên kệ.
2. **Nhận diện ràng buộc gây khó.** Vật cản khiến đường thẳng đến đích không đi được.
3. **Bỏ đúng ràng buộc ấy.** Giữ hình học bốn hướng và chi phí 1, nhưng giả sử mọi ô trong lưới đều đi được.
4. **Giải bài toán nới lỏng.** Khoảng cách ngắn nhất của lưới không vật cản là Manhattan.
5. **Chứng minh cận dưới.** Mọi đường đi thực tế cũng đi được trong lưới đã bỏ vật cản và giữ nguyên chi phí, nên đường nới lỏng không thể đắt hơn đường thật.
6. **Kiểm tra tính nhất quán.** So sánh `h(s)`, `c(s,s')`, `h(s')` cho từng dạng cạnh hợp lệ; hoặc chứng minh bằng tính chất đường ngắn nhất của bài toán nới lỏng.
7. **Đo chi phí tính toán heuristic so với số nút tiết kiệm.** Heuristic phức tạp chỉ có ích khi lợi ích tìm kiếm bù được công sức tính nó.

**Vì sao heuristic từ lời giải tối ưu của bài toán nới lỏng thường nhất quán?** Nếu mọi cạnh gốc `s\to s'` cũng là bước hợp lệ của bài toán nới lỏng với chi phí `c_R(s,s')\le c(s,s')`, thì từ `s` có thể **đi qua `s'`** rồi tiếp tục theo đường nới lỏng tốt nhất. Vì `h_R` chính là chi phí tối ưu nới lỏng:

\[
h_R(s)\le c_R(s,s')+h_R(s')
\le c(s,s')+h_R(s').
\]

Với đích nới lỏng tương ứng có chi phí còn lại bằng 0, đây là tính nhất quán. Lập luận cũng áp dụng với **ánh xạ trạng thái trừu tượng** nếu ảnh của mọi bước gốc là bước hợp lệ có chi phí không lớn hơn trong bài toán trừu tượng. Một heuristic tùy ý “ước tính gần đúng” lời giải nới lỏng **không tự động** có các bảo đảm này.

### 4.3. Ví dụ lưới có bức tường: heuristic thấp hơn chi phí thật

Lưới 5×5 được đánh chỉ số hàng/cột từ 0 đến 4; ô `#` không thể đi, `S=(2,0)`, `G=(2,4)`, mỗi bước bốn hướng giá 1:

```text
       c0  c1  c2  c3  c4
r0      .   .   .   .   .
r1      .   .   #   .   .
r2      S   .   #   .   G
r3      .   .   #   .   .
r4      .   .   .   .   .
```

Nếu **bỏ ba ô tường** ở cột 2, đường đi ngắn nhất từ S đến G có 4 bước: `h(S)=|2-2|+|0-4|=4`. Trong bản đồ thật, robot phải vòng qua hàng 0 hoặc hàng 4 để băng qua tường:

```text
S=(2,0) -> (1,0) -> (0,0) -> (0,1) -> (0,2)
         -> (0,3) -> (0,4) -> (1,4) -> G=(2,4)
```

Chi phí đường này bằng 8. Bất kỳ đường hợp lệ nào cũng phải cắt cột 2 tại hàng 0 hoặc hàng 4, nên cũng cần **ít nhất 8 bước** từ S đến G. Do đó `h^*(S)=8`, còn `h(S)=4` là một **cận dưới hợp lệ nhưng chưa chính xác**.

| Trạng thái `s` | Manhattan `h(s)` | Chi phí tối ưu thật `h^*(s)` |
|---|---:|---:|
| S = (2,0) | 4 | 8 |
| (2,1) | 3 | 7 |
| (0,2) | 4 | 4 |
| G = (2,4) | 0 | 0 |

Việc `h(S)=4` thấp hơn thực tế 8 **không phải lỗi** khi ta yêu cầu admissibility. Điều quan trọng là heuristic không cao hơn chi phí tối ưu thật. Một giá trị thấp quá có thể khiến tìm kiếm phải mở rộng nhiều trạng thái, nhưng vẫn an toàn về tính tối ưu nếu thuật toán xử lý đúng.

## 5. Ví dụ kinh điển: bài toán 8-puzzle

### 5.1. Trạng thái và hành động

8-puzzle gồm bảng 3×3 chứa các ô số 1–8 và một ô trống `_`. Mỗi bước hợp lệ đổi chỗ ô trống với **một ô số kề theo chiều ngang hoặc dọc**; chi phí mỗi bước bằng 1. Mục tiêu mẫu:

```text
1 2 3
4 5 6
7 8 _
```

Tìm một chuỗi bước hợp lệ đưa bảng hiện tại về trạng thái đích với số bước ít nhất. Không gian trạng thái có nhiều cấu hình; chỉ biết “còn bao nhiêu ô sai chỗ” đã có thể tạo heuristic.

### 5.2. Heuristic số ô sai vị trí

Định nghĩa:

\[
h_{\mathrm{misplaced}}(s)
=\#\{\text{ô số 1–8 không ở vị trí đích}\}.
\]

**Không tính ô trống.** Mỗi bước di chuyển đúng một ô số. Nếu có `k` ô số đang sai vị trí, để tất cả về đúng chỗ phải có ít nhất `k` lần di chuyển ô số (một bước không thể đồng thời sửa vị trí của hai ô số khác nhau). Vậy `h_{\mathrm{misplaced}}\le h^*`.

Mỗi bước chỉ thay đổi trạng thái đúng/sai của một ô số, nên chênh lệch `h_{\mathrm{misplaced}}` giữa hai trạng thái kề nhau không vượt 1; với cạnh giá 1, heuristic này cũng **consistent**.

### 5.3. Heuristic tổng khoảng cách Manhattan của từng ô

Với mỗi ô số `i`, đặt `(r_i,c_i)` là vị trí hiện tại và `(r_i^*,c_i^*)` là vị trí đích. Định nghĩa:

\[
h_{\mathrm{tiles}}(s)
=\sum_{i=1}^{8}
\left(|r_i-r_i^*|+|c_i-c_i^*|\right).
\]

Đây là lời giải của **bài toán nới lỏng** khi ta cho phép từng ô số đi ngang/dọc tới vị trí đích **mà không bị các ô khác ngăn trở**. Một bước trong 8-puzzle thật chỉ dịch một ô số đúng một ô lưới, nên tổng khoảng cách Manhattan có thể giảm **nhiều nhất 1** mỗi bước. Do đó, muốn giảm tổng xuống 0 cần ít nhất `h_{\mathrm{tiles}}(s)` bước; heuristic admissible và consistent.

So với đếm ô sai vị trí, mỗi ô sai đóng góp ít nhất 1 vào Manhattan, nên:

\[
h_{\mathrm{tiles}}(s)\ge h_{\mathrm{misplaced}}(s)
\qquad\text{với mọi trạng thái.}
\]

Ta nói `h_{\mathrm{tiles}}` **thống trị** (*dominates*) `h_{\mathrm{misplaced}}` về giá trị cận dưới, vì cả hai đều admissible nhưng Manhattan ít nhất cũng lớn bằng số ô sai. Đối với các trạng thái có ô số lệch từ hai hàng/cột trở lên, bất đẳng thức thường là nghiêm ngặt. Điều này có thể giúp A* mở rộng ít trạng thái hơn, dù số lần mở rộng thực tế còn phụ thuộc quy tắc phá hòa và cách triển khai.

**Không nhầm lẫn:** nếu thay luật chơi thành “một hành động có thể di chuyển cả hàng” với chi phí 1, cách chứng minh Manhattan ở trên có thể không còn đúng. Heuristic phải được thiết kế từ **hành động thật**, không chỉ từ hình thức của bàn cờ.

## 6. Những kiểu nới lỏng và trừu tượng hóa khác

| Bài toán thực tế | Nới lỏng dùng để tính cận dưới | Cách tạo heuristic |
|---|---|---|
| Định tuyến qua đường phố có vòng tránh, đường cấm | Cho phép di chuyển thẳng theo khoảng cách hình học | Khoảng cách đường chim bay nếu chi phí là khoảng cách thực tế |
| Định tuyến tối thiểu thời gian, tốc độ luôn không vượt `v_{\max}` | Đi thẳng tới đích với tốc độ tối đa `v_{\max}` | `h(s)=d_{\mathrm{thẳng}}(s,G)/v_{\max}`, đơn vị là thời gian |
| Robot trên lưới có vật cản | Bỏ vật cản, giữ các bước và chi phí | Manhattan, Chebyshev hoặc octile tùy tập hành động |
| 8-puzzle | Cho ô số di chuyển độc lập, bỏ cản trở bởi ô khác | Tổng Manhattan của các ô số |
| Lập lịch với ràng buộc tài nguyên, thứ tự công việc | Bỏ ràng buộc tranh chấp tài nguyên hoặc một số quan hệ trước–sau | Cận dưới theo đường găng hoặc tổng thời lượng chia năng lực xử lý |
| Trò chơi giải đố có nhiều chi tiết trạng thái | Gộp nhiều trạng thái gốc thành một trạng thái trừu tượng | Tính khoảng cách tối ưu trên đồ thị trừu tượng, lưu bảng tra cứu |

### 6.1. Cận dưới thời gian từ tốc độ tối đa

Cho một phương tiện đi qua mạng đường, chi phí cạnh là **phút**. Giả sử mọi phương thức di chuyển hợp lệ có tốc độ tối đa tuyệt đối là `v_{\max}`, và khoảng cách hình học từ vị trí hiện tại đến đích là `d(s,G)`. Bất kỳ hành trình thật nào cũng phải đi một quãng đường ít nhất bằng `d(s,G)` và không thể duy trì tốc độ vượt `v_{\max}`:

\[
h_{\mathrm{time}}(s)=\frac{d(s,G)}{v_{\max}}
\le \text{thời gian tối ưu còn lại}.
\]

Cần dùng cùng đơn vị (ví dụ km chia km/giờ để được giờ). Nếu mỗi cạnh mất ít nhất `d(s,s')/v_{\max}`, bất đẳng thức tam giác của khoảng cách hình học cho `h(s)\le c(s,s')+h(s')`, nên heuristic cũng nhất quán.

**Sai lầm dễ gặp:** thay `v_{\max}` bằng “tốc độ trung bình dự kiến” thường làm thời gian ước lượng **lớn hơn** một lộ trình rất nhanh thực sự có thể đạt; khi đó không còn chứng minh được cận dưới.

### 6.2. Trừu tượng hóa trạng thái và pattern database

Không phải heuristic nào cũng có công thức đóng như Manhattan. Ta có thể xây một **mô hình trừu tượng** (*abstract state space*): bỏ một phần thông tin chi tiết nhưng giữ các chuyển trạng thái tương ứng với chi phí không lớn hơn bài toán thật. Ví dụ, trong câu đố xếp ô lớn hơn, chỉ theo dõi vị trí một nhóm ô số và bỏ qua nhận dạng của những ô còn lại.

Nếu đồ thị trừu tượng hữu hạn và nhỏ hơn nhiều, ta có thể tính trước chi phí ngắn nhất từ mỗi trạng thái trừu tượng tới đích rồi lưu trong **pattern database (PDB)**. Khi tìm kiếm trên bài toán gốc, ánh xạ trạng thái sang dạng trừu tượng và tra giá trị trong PDB. Đây là một heuristic dựa trên chi phí tối ưu của bài toán đã đơn giản hóa.

**Điều kiện kỹ thuật:** ánh xạ và chi phí cạnh trừu tượng phải bảo toàn tính cận dưới; nếu không, PDB có thể đánh giá quá cao. Việc tạo bảng có thể tốn thời gian và bộ nhớ, nhưng đáng giá khi phải giải nhiều bài toán có cùng cấu trúc.

### 6.3. Kết hợp nhiều heuristic

Nếu `h_1` và `h_2` đều admissible cho **cùng** bài toán, ta có thể lấy:

\[
h_{\max}(s)=\max\{h_1(s),h_2(s)\}.
\]

Vì cả hai đều không vượt `h^*(s)`, giá trị lớn nhất của chúng vẫn không vượt `h^*(s)`. Nếu từng heuristic cũng nhất quán, phép lấy **max** vẫn nhất quán.

Ngược lại, **tổng** `h_1+h_2` không mặc nhiên admissible: hai heuristic có thể đang “đếm hai lần” cùng một phần chi phí. Với hai PDB trên các nhóm ô khác nhau, chỉ cộng an toàn khi chứng minh được cơ chế **phân chia chi phí** (*cost partitioning*) hoặc các điều kiện cộng tính tương ứng.

Ví dụ ngắn: nếu chi phí tối ưu còn lại `h^*(s)=5`, hai cận dưới hợp lệ `h_1(s)=4` và `h_2(s)=3` thì `\max(4,3)=4` vẫn hợp lệ, nhưng `4+3=7` đã vượt chi phí thật.

### 6.4. Heuristic mạnh hơn có phải luôn tốt hơn?

Giữa hai heuristic admissible `h_1(s)\le h_2(s)` cho mọi trạng thái, `h_2` cung cấp cận dưới **chặt hơn**. Trong nhiều trường hợp A*, điều này giảm số nút có vẻ hứa hẹn nhưng thực ra không dẫn đến lời giải tốt. Tuy nhiên, không nên đánh giá chỉ bằng **số nút mở rộng**:

- Tính `h_2` có thể đắt hơn rất nhiều so với `h_1`.
- Các trường hợp `f=C^*` và cách phá hòa có thể ảnh hưởng số nút được mở rộng.
- Bộ nhớ của bảng tiền tính và chi phí chuẩn bị heuristic cũng quan trọng.
- Heuristic học từ dữ liệu có thể hữu ích về tốc độ nhưng nếu không có bảo đảm cận dưới thì không được mặc nhiên tuyên bố A* tối ưu.

Một hệ thống hợp lý nên so sánh **độ đúng của lời giải, số trạng thái mở rộng, thời gian thực thi, bộ nhớ, thời gian tiền xử lý** và hành vi trên nhiều loại đầu vào.

## 7. Cài đặt A* trên lưới và so sánh với UCS

Ví dụ Python sau giải đúng bản đồ 5×5 ở mục 4.3. Mỗi hành động là một bước lên/xuống/trái/phải, chi phí **nguyên bằng 1**, nên Manhattan admissible và consistent. Hàm trả về `(cost, path, expanded)`, trong đó `expanded` đếm số trạng thái được mở rộng để sinh hàng xóm, **không tính đích** vừa được lấy ra để dừng.

Chỉ số `use_heuristic=False` đặt `h=0` để chạy UCS theo cùng cách tổ chức hàng đợi, thuận tiện so sánh.

```python
from heapq import heappop, heappush
from itertools import count
from math import inf


def astar_grid(rows, cols, blocked, start, goal, use_heuristic=True):
    """A* tìm đường trên lưới 4 hướng, mỗi bước chi phí 1.

    Trả (total_cost, path, expanded) hoặc None nếu không tìm thấy đường.
    """
    blocked = set(blocked)

    def traversable(cell):
        r, c = cell
        return (
            0 <= r < rows
            and 0 <= c < cols
            and cell not in blocked
        )

    if rows <= 0 or cols <= 0 or not traversable(start) or not traversable(goal):
        raise ValueError("Kích thước, điểm đầu hoặc đích không hợp lệ")

    def heuristic(cell):
        if not use_heuristic:
            return 0
        return abs(cell[0] - goal[0]) + abs(cell[1] - goal[1])

    order = count()
    # Heap: (f = g + h, -g, tie_break, state)
    # Khi f bằng nhau, ưu tiên g lớn hơn; mục tie_break tránh so sánh state.
    frontier = [(heuristic(start), 0, next(order), start)]
    best_g = {start: 0}
    parent = {start: None}
    closed = set()
    expanded = 0

    while frontier:
        _, neg_g, _, state = heappop(frontier)
        g = -neg_g

        # Bỏ mục cũ do đã tìm thấy đường tốt hơn.
        if state in closed or g != best_g[state]:
            continue

        # Với Manhattan nhất quán: được dừng khi pop đích hợp lệ.
        if state == goal:
            path = []
            node = goal
            while node is not None:
                path.append(node)
                node = parent[node]
            path.reverse()
            return g, path, expanded

        closed.add(state)
        expanded += 1

        r, c = state
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            neighbor = (r + dr, c + dc)
            if not traversable(neighbor):
                continue

            new_g = g + 1
            if new_g < best_g.get(neighbor, inf):
                best_g[neighbor] = new_g
                parent[neighbor] = state
                heappush(
                    frontier,
                    (
                        new_g + heuristic(neighbor),
                        -new_g,
                        next(order),
                        neighbor,
                    ),
                )

    return None


blocked = {(1, 2), (2, 2), (3, 2)}
start, goal = (2, 0), (2, 4)

ucs = astar_grid(5, 5, blocked, start, goal, use_heuristic=False)
astar = astar_grid(5, 5, blocked, start, goal, use_heuristic=True)

assert ucs is not None and astar is not None
assert ucs[0] == astar[0] == 8
assert ucs[1][0] == astar[1][0] == start
assert ucs[1][-1] == astar[1][-1] == goal

print("UCS:", ucs)
print("A* :", astar)
# Cả hai có tổng chi phí tối ưu bằng 8; đường có thể vòng qua r0 hoặc r4.
# Số trạng thái mở rộng phụ thuộc heuristic và quy tắc phá hòa.
```

### 7.1. Đọc hoạt động của A* trong vài bước đầu

Từ `S=(2,0)`, ta có `g(S)=0`, `h(S)=4`, `f(S)=4`. Khi mở rộng S:

- `(2,1)`: `g=1`, `h=3`, `f=4`.
- `(1,0)`: `g=1`, `h=5`, `f=6`.
- `(3,0)`: `g=1`, `h=5`, `f=6`.

A* sẽ ưu tiên `(2,1)` vì `f=4` nhỏ hơn 6. Tại `(2,1)`, hướng đi thẳng sang cột 2 bị chặn, nên thuật toán vẫn phải khảo sát đường vòng. Chính vì Manhattan **bỏ qua vật cản** nên heuristic không dự đoán chính xác độ dài vòng tránh, nhưng vẫn đóng vai trò là cận dưới an toàn.

Tập `closed` trong đoạn mã phù hợp vì heuristic Manhattan ở đây consistent. Nếu chuyển sang heuristic chỉ admissible nhưng không consistent, cần triển khai logic mở lại trạng thái khi phát hiện `best_g` tốt hơn; không thể sao chép máy móc mọi giả định của đoạn mã.

### 7.2. Kiểm tra chất lượng heuristic theo từng cấp

Với một bản đồ nhỏ, có thể lấy kết quả UCS làm **mốc tham chiếu**:

1. Chạy UCS từ nhiều trạng thái hợp lệ đến cùng đích để lấy `h^*(s)` trên các trạng thái đó.
2. Kiểm tra `0\le h(s)\le h^*(s)` trên những trạng thái quan sát được. Với đích, kiểm tra `h(G)=0`.
3. Kiểm tra `h(s)\le c(s,s')+h(s')` trên từng cạnh hợp lệ đã liệt kê.
4. So sánh chi phí lời giải A* và UCS, rồi ghi số trạng thái mở rộng, thời gian chạy, bộ nhớ.
5. Lặp với bản đồ có nhiều vật cản, hành lang hẹp, nhiều đích, đường tắt, chi phí không đều để kiểm tra giả định.

**Giới hạn quan trọng:** thử nghiệm hữu hạn giúp **phát hiện lỗi** khi có phản ví dụ; việc không tìm thấy lỗi trên vài bản đồ **không thay cho chứng minh toán học** trên toàn miền trạng thái.

## 8. Các sai lầm thường gặp khi tự thiết kế heuristic

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| Chọn heuristic bằng cảm giác “gần đúng” | Ước lượng có thể vượt `h^*` ở trạng thái quan trọng | Xuất phát từ cận dưới có chứng minh hoặc bài toán nới lỏng |
| Dùng Manhattan trên lưới đi chéo giá 1 | Đi một bước chéo có thể rẻ hơn hai bước Manhattan | Dùng Chebyshev hoặc heuristic suy ra từ tập hành động thực |
| Nhân khoảng cách với chi phí trung bình mỗi bước | Có thể tồn tại đường dùng các cạnh rẻ hơn trung bình | Dùng cận dưới chi phí mỗi bước, hoặc cận chặt hơn có chứng minh |
| Cộng hai cận dưới tùy ý | Có thể tính trùng cùng một phần chi phí | Dùng `max` hoặc chứng minh cộng tính bằng phân chia chi phí |
| Chạy A* dạng `closed` không mở lại với heuristic inconsistent | Trạng thái đã chốt có thể tìm được đường tốt hơn về sau | Dùng heuristic consistent hoặc triển khai reopen |
| Kiểm tra đích khi vừa đưa vào heap | Có thể dừng trước khi phát hiện đường tổng chi phí nhỏ hơn | Dừng khi lấy đích ra hợp lệ theo điều kiện thuật toán |
| Đo heuristic chỉ trên mẫu dễ | Tưởng rằng nó luôn admissible, nhanh hoặc hữu ích | Kết hợp chứng minh, kiểm tra trạng thái biên và thực nghiệm đa dạng |
| Ước lượng chi phí bằng mô hình học máy rồi coi là cận dưới | Dự đoán có thể cao hơn chi phí thật | Dùng cận dưới đã được chứng minh nếu cần bảo đảm tối ưu; nếu chấp nhận xấp xỉ, công bố giới hạn |

Heuristic lớn hơn thường “tham vọng” hơn nhưng chỉ có ý nghĩa với **bài toán tối thiểu hóa** khi không vượt chi phí tối ưu thật. Nếu mục tiêu thay đổi thành tối đa hóa phần thưởng hoặc có chi phí âm, không được áp dụng trực tiếp các giả định và chứng minh ở đây.

## 9. Bài tập vận dụng

**Bài 1 — Nhận biết cận dưới.** Robot di chuyển trên lưới 4 hướng, mọi cạnh giá ít nhất 3, có vật cản và không có dịch chuyển tức thời. Từ `s=(1,2)` đến `G=(4,6)`, hãy đề xuất heuristic từ khoảng cách Manhattan. Giá trị tại `s` là bao nhiêu? Vì sao admissible?

**Bài 2 — Phản ví dụ đi chéo.** Lưới cho phép 8 hướng, mỗi bước giá 1. Từ `(0,0)` đến `(2,2)`, Manhattan cho giá trị bao nhiêu? Chi phí tối ưu trong lưới không vật cản là bao nhiêu? Đề xuất heuristic admissible thay thế.

**Bài 3 — Kiểm tra tính nhất quán.** Cho cạnh `A\to B` có chi phí 2, `B\to G` có chi phí 3, `A\to G` có chi phí 8. Heuristic có `h(A)=5`, `h(B)=3`, `h(G)=0` có admissible và consistent không? Nếu đổi `h(B)=0` mà giữ các giá trị khác, tính chất nào còn đúng?

**Bài 4 — Tạo bài toán nới lỏng.** Robot giao hàng cần đến điểm nhận hàng nhưng bị giới hạn năng lượng; không được đi xuyên tường, mỗi hành động tiêu hao ít nhất 1 đơn vị năng lượng. Hãy chỉ ra một ràng buộc có thể bỏ để tạo cận dưới cho **năng lượng di chuyển**, rồi giải thích ràng buộc nào không được âm thầm thay đổi khi dùng cận dưới đó.

**Bài 5 — Phân biệt cận dưới và dự đoán.** Mô hình hồi quy ước tính thời gian còn lại là 8 phút, nhưng trên một số tuyến xe chỉ mất 6 phút. Heuristic 8 phút có admissible không? Nếu biết không phương tiện nào chạy nhanh hơn 60 km/h và đích cách 3 km đường chim bay, hãy đề xuất cận dưới thời gian.

**Bài 6 — Kết hợp heuristic.** Tại một trạng thái có chi phí còn lại tối ưu là 12, ba heuristic admissible cho giá trị lần lượt 6, 9 và 10. Lấy `max` được bao nhiêu? Có thể kết luận tổng ba giá trị là admissible không? Điều kiện nào giúp cộng các heuristic mà vẫn an toàn?

**Bài 7 — Tư duy kiểm chứng.** Với bản đồ ở mục 4.3, chứng minh mọi đường từ S đến G phải dài ít nhất 8 bước, rồi giải thích vì sao `h(S)=4` vẫn là heuristic hợp lệ dù không bằng lời giải tối ưu.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `|1-4|+|2-6|=3+4=7` bước; mỗi bước giá ít nhất 3, nên `h(s)=3\times7=21` đơn vị chi phí. Mọi đường thật cần ít nhất 7 bước, không có cạnh rẻ hơn 3, nên 21 là cận dưới.
2. Manhattan bằng `|0-2|+|0-2|=4`; đi chéo hai lần chỉ mất 2. Heuristic phù hợp là Chebyshev `h(s)=\max(2,2)=2`.
3. Với các cạnh đã nêu, `h^*(B)=3` và `h^*(A)=\min(2+3,8)=5`. Bộ `(5,3,0)` vừa admissible vừa consistent: trên `A\to B`, `5\le2+3`; trên `B\to G`, `3\le3+0`; trên `A\to G`, `5\le8+0`. Đổi `h(B)=0` vẫn admissible nhưng **không consistent** trên `A\to B` vì `5\nleq2+0`.
4. Có thể bỏ tường, cho phép đi qua ô từng bị chặn mà vẫn giữ **bốn hướng, mức tiêu hao ít nhất 1/bước và đích không đổi**. Khi đó số bước tối thiểu theo Manhattan là cận dưới cho năng lượng. Không được tự thêm cổng dịch chuyển giá 0 vào **bài toán thật** mà vẫn áp dụng công thức cũ; cũng không được coi mọi bước thật đều tốn ít nhất 1 nếu dữ liệu cho thấy có cạnh rẻ hơn.
5. Không: ở tuyến có chi phí tối ưu 6 phút, dự đoán 8 phút đã đánh giá quá cao. Với khoảng cách thẳng 3 km và tốc độ tối đa 60 km/h, `h=3/60=0{,}05` giờ = **3 phút** là cận dưới (giả sử không có cách dịch chuyển vượt giới hạn tốc độ đã nêu).
6. `\max(6,9,10)=10`, vẫn là cận dưới vì mỗi giá trị ≤ 12. Tổng bằng 25 > 12 nên không admissible tại trạng thái đó. Chỉ cộng được nếu có chứng minh các phần chi phí được phân bổ không trùng, ví dụ cost partitioning hợp lệ.
7. Để từ cột 0 sang cột 4, đường bắt buộc đi qua cột 2; tại cột 2 chỉ hàng 0 hoặc 4 khả dụng. Từ S=(2,0) tới một ô (0,2) hoặc (4,2) cần ít nhất `2+2=4` bước, rồi từ ô đó tới G=(2,4) cần ít nhất `2+2=4` bước: tổng ít nhất 8. Đã có đường 8 bước nên `h^*(S)=8`. Manhattan bằng 4 là chi phí tối ưu sau khi bỏ vật cản, đúng vai trò cận dưới.

</details>

## 10. Tổng kết và định hướng áp dụng

Heuristic là **thông tin định hướng** được đưa vào tìm kiếm dưới dạng ước lượng chi phí còn lại. Khi cần A* trả lời tối ưu, hãy thiết kế heuristic từ **hiểu biết về hành động, chi phí, trạng thái và mục tiêu** rồi chứng minh nó không đánh giá quá cao. Cách làm đáng tin cậy là xây dựng **bài toán được nới lỏng**, tính chi phí tối ưu của bài toán đó và dùng làm cận dưới cho bài toán gốc.

Manhattan, Chebyshev, octile, tổng khoảng cách của ô số trong 8-puzzle, cận từ tốc độ tối đa và pattern database đều minh họa cùng một nguyên tắc: **giảm bớt ràng buộc có kiểm soát để có lời giải dễ tính nhưng không đắt hơn lời giải thực sự**. Từ đó, ta có thể kiểm tra admissibility, consistency, lựa chọn cách kết hợp heuristic và đánh giá hiệu quả tìm kiếm trên dữ liệu thực tế.

Trong quy trình AI lớn hơn, mô hình học máy có thể giúp **ước lượng đầu vào** như thời gian đi lại hoặc mức tiêu hao năng lượng; thuật toán tìm kiếm dùng các chi phí đó để lập kế hoạch. Cần phân biệt rõ **dự đoán có sai số** với **cận dưới được chứng minh**, vì chỉ cận dưới hợp lệ mới duy trì những bảo đảm tối ưu đang dựa vào nó.
