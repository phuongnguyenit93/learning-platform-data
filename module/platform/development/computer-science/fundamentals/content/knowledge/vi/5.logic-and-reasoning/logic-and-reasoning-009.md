# Phản ví dụ và cách bác bỏ một khẳng định tổng quát

Giả sử một bạn lập trình viên phát biểu: “Thuật toán tìm kiếm này luôn trả về kết quả đúng”. Chạy thử với 10, 100 hay 10.000 đầu vào và đều nhận kết quả đúng có thể làm ta tin tưởng hơn, nhưng **chưa chứng minh được từ “luôn”**. Chỉ cần tìm một đầu vào nằm trong phạm vi bài toán mà thuật toán cho kết quả sai là đủ bác bỏ phát biểu đó.

Đầu vào như vậy được gọi là **phản ví dụ (counterexample)**. Phản ví dụ là công cụ rất mạnh trong *logic và suy luận*: thay vì phải khảo sát vô số trường hợp để bác bỏ một khẳng định có dạng “mọi”, đôi khi ta chỉ cần một trường hợp được xác định rõ, kiểm tra được và thực sự làm phát biểu sai.

Trong nền tảng khoa học máy tính, cách suy luận bằng phản ví dụ xuất hiện khi đánh giá thuật toán, tìm lỗi chương trình, kiểm tra đặc tả, phát hiện vấn đề với cấu trúc dữ liệu, truy vấn cơ sở dữ liệu hoặc hành vi khi có nhiều yêu cầu mạng xảy ra cùng lúc. Bài học này đi từ ngôn ngữ tự nhiên đến ký hiệu logic, rồi thực hành xây dựng, kiểm chứng và thu nhỏ phản ví dụ.

## 1. Phân biệt khẳng định tổng quát với một ví dụ riêng

Xét các phát biểu:

1. “Mọi số nguyên chẵn đều chia hết cho 2.”
2. “Mọi số nguyên tố đều là số lẻ.”
3. “Có một số nguyên tố là số chẵn.”
4. “Thuật toán sắp xếp này hoạt động đúng với mọi mảng số nguyên.”

Phát biểu 1 đúng theo định nghĩa số chẵn. Phát biểu 2 **sai**, vì số 2 là số nguyên tố chẵn. Phát biểu 3 **đúng**, cũng với nhân chứng là số 2. Phát biểu 4 là một tuyên bố rộng: nếu muốn kết luận đúng, phải làm rõ “hoạt động đúng” và dùng lập luận phù hợp, không thể dựa vào vài ca chạy thành công.

Ta cần phân biệt hai kiểu khẳng định:

| Kiểu phát biểu | Dạng logic | Điều cần làm để chứng minh | Điều đủ để bác bỏ |
| --- | --- | --- | --- |
| **Toàn thể**: “mọi”, “luôn”, “bất kỳ” | `\forall x\in D,\ P(x)` | Chứng minh `P(x)` cho một `x` bất kỳ trong miền `D` | Tìm một `a\in D` sao cho `P(a)` sai |
| **Tồn tại**: “có ít nhất một”, “đôi khi” | `\exists x\in D,\ P(x)` | Chỉ ra một `a\in D` sao cho `P(a)` đúng | Chứng minh `P(x)` sai với mọi `x\in D` |

**Miền xét (domain) `D` quyết định phản ví dụ có hợp lệ không.** Nếu phát biểu là “mọi số nguyên tố lớn hơn 2 đều lẻ”, số 2 **không** phải phản ví dụ vì không thuộc miền “nguyên tố lớn hơn 2”.

Khi đọc một câu có vẻ hiển nhiên, hãy hỏi: “Cụm từ **mọi**, **luôn**, **không bao giờ**, **tồn tại**, **ít nhất một** đang ẩn ở đâu? Miền các đối tượng được nói đến là gì?”.

## 2. Quy tắc logic: phủ định một khẳng định tổng quát

Phản ví dụ không phải một mẹo đoán mò; nó xuất phát từ quy tắc phủ định lượng từ:

\[
\neg(\forall x\in D,\ P(x))
\quad\Longleftrightarrow\quad
\exists x\in D,\ \neg P(x).
\]

Đọc bằng lời: “Không phải tất cả các `x` đều có tính chất `P`” tương đương “Tồn tại ít nhất một `x` không có tính chất `P`”.

Với lượng từ tồn tại:

\[
\neg(\exists x\in D,\ P(x))
\quad\Longleftrightarrow\quad
\forall x\in D,\ \neg P(x).
\]

Đọc bằng lời: “Không tồn tại một `x` nào có tính chất `P`” tương đương “Mọi `x` đều không có tính chất `P`”.

### Ví dụ toán học

**Khẳng định:** “Mọi số nguyên `n` đều có `n^2>n`.”

**Phủ định đúng:** “Tồn tại một số nguyên `n` sao cho `n^2\le n`.”

**Phản ví dụ:** `n=0`, vì `0^2=0` và `0\not>0`. `n=1` cũng là một phản ví dụ: `1^2=1`.

Chỉ một trong hai số là đủ để bác bỏ. Liệt kê thêm phản ví dụ có thể giúp hiểu mẫu sai, nhưng không phải điều kiện logic bắt buộc.

### Đừng phủ định sai

Một lỗi phổ biến:

- Khẳng định: “Mọi sinh viên đều đã nộp bài”.
- Phủ định **sai**: “Không sinh viên nào đã nộp bài”.
- Phủ định **đúng**: “Có ít nhất một sinh viên chưa nộp bài”.

Hai câu “có người chưa nộp” và “không ai nộp” khác nhau rất lớn. Phản ví dụ nhằm chứng minh **có một trường hợp sai**, không nhằm khẳng định toàn bộ các trường hợp còn lại cũng sai.

## 3. Phản ví dụ phải thỏa những yêu cầu nào?

Một phản ví dụ thuyết phục thường có đủ bốn phần:

1. **Khẳng định đích:** ghi chính xác phát biểu đang xét, bao gồm phạm vi và các giả định.
2. **Đối tượng cụ thể:** cung cấp số, cấu trúc, đầu vào hoặc chuỗi sự kiện cụ thể.
3. **Kiểm tra tính hợp lệ:** chứng minh đối tượng nằm trong miền xét và thỏa các tiền điều kiện của phát biểu.
4. **Chứng minh vi phạm:** tính toán, thực thi hoặc lập luận để chỉ ra kết luận bắt buộc **không đúng**.

Ví dụ:

> **Khẳng định:** Với mọi số tự nhiên `n`, nếu `n` chia hết cho 4 thì `n` là số lẻ.
>
> **Phản ví dụ:** Chọn `n=4`. Đây là số tự nhiên và chia hết cho 4 (điều kiện đúng), nhưng 4 là số chẵn (kết luận sai). Do đó khẳng định sai.

Đặc biệt, một phản ví dụ không hợp lệ nếu nó **vi phạm chính giả định của phát biểu**. Chẳng hạn, không thể dùng danh sách chưa sắp xếp để bác bỏ tính đúng của tìm kiếm nhị phân khi thuật toán chỉ cam kết đúng trên danh sách đã sắp.

### Bộ kiểm tra ba câu

Khi bạn có một ứng viên phản ví dụ, hãy kiểm tra:

- **Nằm trong miền không?** Kiểu dữ liệu, độ dài, giới hạn, định dạng và hoàn cảnh đã đúng chưa?
- **Tiền đề đúng không?** Nếu phát biểu dạng “nếu `A` thì `B`”, ví dụ phải làm `A` đúng.
- **Kết luận sai không?** Phải chỉ ra chỗ sai bằng phép tính, kết quả quan sát hoặc suy luận đủ cụ thể.

Nếu một trong ba câu chưa được xác nhận, ta có thể chỉ mới có **nghi ngờ** hoặc **trường hợp ngoài đặc tả**, chưa có phản ví dụ hợp lệ.

## 4. Khẳng định điều kiện “nếu A thì B” bị bác bỏ thế nào?

Rất nhiều quy tắc trong phần mềm có dạng mệnh đề kéo theo:

\[
A\Rightarrow B.
\]

Theo logic mệnh đề, nó chỉ sai khi **`A` đúng nhưng `B` sai**.

| `A` | `B` | `A\Rightarrow B` | Có thể bác bỏ phát biểu không? |
| --- | --- | --- | --- |
| Đúng | Đúng | Đúng | Không |
| Đúng | Sai | **Sai** | **Có** |
| Sai | Đúng | Đúng | Không |
| Sai | Sai | Đúng | Không |

Phủ định của một kéo theo:

\[
\neg(A\Rightarrow B)\quad\Longleftrightarrow\quad A\land\neg B.
\]

**Ví dụ:** “Nếu một số nguyên chia hết cho 6 thì nó chia hết cho 3.”

Phát biểu này đúng. Dùng số 4, vốn không chia hết cho 6, không thể làm phản ví dụ dù 4 cũng không chia hết cho 3. Vì **tiền đề sai**, trường hợp đó không bác bỏ được quy tắc.

**Ví dụ khác:** “Nếu mảng có ít nhất hai phần tử, phần tử đầu chắc chắn nhỏ hơn phần tử cuối.” Chọn `a=[5,1]`. Mảng có hai phần tử nên tiền đề đúng; `5<1` sai. Đây là phản ví dụ hợp lệ.

Trong đặc tả phần mềm, quy tắc thường được viết dưới dạng:

\[
\forall x\in D,\quad
\mathrm{Pre}(x)\Rightarrow\mathrm{Post}(x,\mathrm{result}(x)).
\]

Ta phải tìm `x\in D` sao cho `\mathrm{Pre}(x)` đúng và `\mathrm{Post}` sai. Thử dữ liệu ngoài tiền điều kiện có thể hữu ích để đánh giá **xử lý lỗi**, nhưng không tự bác bỏ cam kết đã được giới hạn rõ ràng.

## 5. Một phản ví dụ không phải là chứng minh tổng quát

Có một sự bất đối xứng cơ bản:

- Một trường hợp hợp lệ **sai** có thể bác bỏ khẳng định “mọi trường hợp đều đúng”.
- Rất nhiều trường hợp **đúng** vẫn chưa chứng minh khẳng định “mọi trường hợp đều đúng”, nếu miền quá lớn hoặc vô hạn.

Ví dụ, xét phỏng đoán:

\[
\forall n\in\mathbb N,\quad n^2+n+41\ \text{là số nguyên tố}.
\]

Khi thử các giá trị nhỏ `n=0,1,2,\ldots`, biểu thức sinh ra nhiều số nguyên tố. Tuy nhiên, với `n=41`:

\[
41^2+41+41
=41(41+1+1)
=41\times43,
\]

đây là **hợp số**. Chỉ một giá trị `n=41` đủ bác bỏ phỏng đoán.

Điều đáng học không chỉ là tìm được giá trị 41, mà là nhận ra rằng **quy luật đúng trên nhiều ví dụ đầu tiên không nhất thiết đúng trên toàn miền**.

### Bảng so sánh bằng chứng

| Loại bằng chứng | Kết luận có thể rút ra |
| --- | --- |
| Một ví dụ thỏa phát biểu tổng quát | Phát biểu đúng **ở ví dụ đó** |
| Nhiều nghìn ví dụ thỏa phát biểu | Tăng độ tin cậy thực nghiệm, **chưa** là chứng minh cho toàn miền |
| Một phản ví dụ hợp lệ | Phát biểu tổng quát **sai** |
| Chứng minh toán học hợp lệ | Phát biểu **đúng trong phạm vi giả định được chứng minh** |
| Kết quả kiểm thử lỗi chương trình | Chứng minh chương trình **sai trên đầu vào cụ thể** theo tiêu chí đã kiểm tra |

Với miền hữu hạn, có thể **kiểm tra vét cạn** tất cả phần tử nếu đủ tài nguyên, từ đó kết luận cho miền đó. Với miền rất lớn hoặc vô hạn, thường cần lập luận cấu trúc như quy nạp, bất biến, phản chứng hoặc suy diễn từ tiền điều kiện và định nghĩa.

## 6. Chiến lược tìm phản ví dụ có hệ thống

Thay vì thử ngẫu nhiên vô hạn, có thể tìm bằng những hướng sau:

### 6.1. Thử trường hợp biên

Các mệnh đề về số, tập hợp và thuật toán thường sai ở **ranh giới**:

- `0`, `1`, `-1` và các giá trị cực đại/cực tiểu theo kiểu dữ liệu.
- Danh sách rỗng, một phần tử, hai phần tử.
- Giá trị bằng đúng ngưỡng so sánh `<`, `<=` hoặc `==`.
- Giá trị có độ lớn gần giới hạn lưu trữ; ví dụ `2^{31}-1` với số nguyên 32 bit có dấu.
- Dữ liệu chỉ gồm phần tử trùng nhau.

Nếu người viết code có giả định ngầm “ít nhất một phần tử” hoặc “luôn có giá trị khác nhau”, các trường hợp này dễ làm lộ sai sót.

### 6.2. Thử trường hợp đơn giản nhất có cấu trúc gây lỗi

Để bác bỏ phát biểu “một thao tác luôn giữ nguyên thứ tự”, đôi khi chỉ cần hai phần tử. Để bác bỏ “không có chu trình”, có thể chỉ cần hai hoặc ba đỉnh với các cạnh thích hợp. **Phản ví dụ nhỏ** thường dễ kiểm tra và giải thích hơn phản ví dụ có hàng nghìn bản ghi.

### 6.3. Thay đổi một giả định tưởng như hiển nhiên

Ví dụ, một thuật toán tìm đường hoạt động tốt trên đồ thị không trọng số nhưng cho kết quả sai khi trọng số khác nhau. Khi nghi ngờ, hỏi:

> Có tính chất nào người lập trình đang *mặc định* là đúng, nhưng đặc tả không hề yêu cầu?

Những tính chất hay bị ngầm coi là đúng gồm: dữ liệu đã sắp, các phần tử phân biệt, phép cộng không tràn, có kết nối mạng, phản hồi đến đúng thứ tự hoặc các thao tác không chạy đồng thời.

### 6.4. Dùng kết quả đối nghịch với điều muốn chứng minh

Nếu khẳng định “mọi thuật toán tham lam đều cho lời giải tối ưu” thì thử tạo trường hợp mà **lựa chọn tốt nhất trước mắt** chặn một phương án tốt hơn về tổng thể. Nếu khẳng định “mọi chuỗi có cùng số ký tự đều có cùng entropy”, thử hai chuỗi có mức lặp rất khác nhau.

### 6.5. Thu hẹp miền và thử các tổ hợp nhỏ

Trong một hệ thống, ta có thể sinh tất cả mảng độ dài tối đa 3 với phần tử thuộc `\{-1,0,1\}` rồi so kết quả với cách giải tham chiếu. Nếu phát hiện sai, ta giữ lại đúng đầu vào làm sai và phân tích nguyên nhân.

Đây là **tìm kiếm phản ví dụ trên một miền nhỏ**. Nếu không tìm thấy trường hợp sai, ta mới biết phát biểu đúng trên miền đã thử; muốn suy ra phạm vi rộng hơn vẫn cần chứng minh hoặc lý lẽ bổ sung.

## 7. Ví dụ thuật toán: vì sao “cứ chọn đồng lớn nhất” có thể sai?

Xét bài toán đổi một số tiền thành **ít đồng xu nhất**. Có một cách giải tham lam (greedy): ở mỗi bước chọn đồng lớn nhất không vượt quá số tiền còn lại.

Khẳng định tổng quát:

> “Với mọi hệ mệnh giá tiền xu dương và mọi số tiền có thể đổi được, việc luôn chọn đồng xu lớn nhất có thể dùng sẽ cho **ít đồng nhất**.”

Khẳng định này **sai**.

### Phản ví dụ

Cho hệ mệnh giá `\{1,3,4\}` và cần đổi `6`.

**Thuật toán tham lam:**

1. Chọn đồng 4, còn 2.
2. Chọn đồng 1, còn 1.
3. Chọn đồng 1, còn 0.

Kết quả tham lam: **3 đồng** `(4+1+1)`.

**Lời giải tốt hơn:** Chọn `3+3=6`, chỉ **2 đồng**.

Ta đã kiểm tra được:

- Dữ liệu `\{1,3,4\}` và số tiền 6 thuộc miền các mệnh giá dương, đổi được nhờ có mệnh giá 1.
- Tham lam trả 3 đồng.
- Tồn tại lời giải hợp lệ với 2 đồng.
- Vì có lời giải **ít hơn 3 đồng**, kết quả tham lam **không tối ưu**; không nhất thiết phải chứng minh 2 là tối ưu mới đủ bác bỏ tính tối ưu của kết quả 3 (dù ở đây rõ ràng không thể dùng một đồng để tạo 6).

Đây là một phản ví dụ **nhỏ, tự chứa**. Nó bác bỏ lời khẳng định cho *mọi hệ mệnh giá*. Nó **không** chứng minh thuật toán tham lam sai với mọi hệ mệnh giá hoặc mọi số tiền.

### Bài học về điều kiện áp dụng thuật toán

Trong một số hệ mệnh giá, tham lam có thể đúng cho mọi số tiền phù hợp. Vì thế một hướng sửa phát biểu là **giới hạn điều kiện**: “Trong hệ mệnh giá có tính chất X đã được chứng minh, thuật toán tham lam luôn tối ưu”. Muốn khẳng định như vậy, ta phải xác định tính chất X và chứng minh, chứ không chỉ nêu vài ví dụ thành công.

Nếu cần lời giải chính xác cho hệ mệnh giá bất kỳ có đồng 1, có thể dùng quy hoạch động:

\[
dp[0]=0,\qquad
dp[a]=1+\min_{\substack{c\in C\\c\le a}}dp[a-c].
\]

Với `C=\{1,3,4\}`, công thức cho `dp[6]=2`. Trong các bài toán giới hạn bộ nhớ hoặc số tiền rất lớn, việc chọn thuật toán còn phải cân nhắc độ phức tạp và miền dữ liệu.

## 8. Ví dụ thuật toán khác: tìm đường ngắn nhất

Giả sử đồ thị có các cạnh có hướng và trọng số không âm:

| Cạnh | Trọng số |
| --- | ---: |
| A → C | 10 |
| A → B | 2 |
| B → C | 2 |

Khẳng định: “BFS luôn tìm được đường có **tổng trọng số nhỏ nhất** giữa hai đỉnh”.

BFS (tìm kiếm theo chiều rộng) trên đồ thị thông thường tối ưu **số cạnh** khi xem mỗi cạnh có cùng chi phí; nó không tự tối ưu tổng trọng số bất kỳ.

Với ví dụ này:

- Đường `A\to C` có **1 cạnh**, tổng trọng số **10**.
- Đường `A\to B\to C` có **2 cạnh**, tổng trọng số **4**.

BFS tìm đường ít cạnh nhất có thể chọn `A\to C`, nhưng đường này đắt hơn đường qua B. Vì vậy khẳng định tổng quát sai. Phản ví dụ cho thấy **phải nêu rõ tiêu chí “ngắn nhất”**: ít cạnh, ít thời gian hay ít chi phí?

Đối với cạnh trọng số không âm, thuật toán Dijkstra có thể giải bài toán đường đi ngắn nhất theo **tổng trọng số**, trong các giả định tiêu chuẩn. Nếu cạnh âm xuất hiện, một số tính chất mà Dijkstra dựa vào không còn đúng; muốn kiểm tra bất kỳ thuật toán nào, cần nhìn lại **tiền điều kiện của chính thuật toán đó**.

## 9. Phản ví dụ trong logic vị từ và thứ tự lượng từ

Một trong những lỗi suy luận tinh vi nhất là **đổi thứ tự lượng từ**.

So sánh:

\[
\forall x\in D,\ \exists y\in E:\ R(x,y)
\]

và

\[
\exists y\in E,\ \forall x\in D:\ R(x,y).
\]

Câu thứ nhất có nghĩa: **với mỗi `x`, có thể chọn một `y` phù hợp**, và `y` có thể khác nhau theo `x`. Câu thứ hai mạnh hơn: **có một `y` duy nhất phù hợp cho mọi `x`**.

Ví dụ đặt `D=E=\mathbb Z` và `R(x,y)` là `y>x`:

- `\forall x\in\mathbb Z,\ \exists y\in\mathbb Z:\ y>x` là **đúng**, vì có thể chọn `y=x+1`.
- `\exists y\in\mathbb Z,\ \forall x\in\mathbb Z:\ y>x` là **sai**, vì với bất kỳ `y` được chọn, lấy `x=y+1` thì `y>x` không còn đúng.

Đây là một **cách xây dựng phản ví dụ phụ thuộc vào ứng viên**: người kia chọn `y` nào, ta cũng chỉ ra `x=y+1` làm hỏng phát biểu.

### Phủ định câu có nhiều lượng từ

Ví dụ:

\[
\neg\left(\forall x\ \exists y:\ R(x,y)\right)
\quad\Longleftrightarrow\quad
\exists x\ \forall y:\ \neg R(x,y).
\]

Nói bằng lời: để bác bỏ “mọi người dùng đều có ít nhất một quyền hợp lệ”, cần tìm **một người dùng** mà **không quyền nào** là hợp lệ; chỉ tìm một quyền không hợp lệ của người dùng bất kỳ là chưa đủ.

Khi đọc yêu cầu phần mềm chứa các cụm “mỗi”, “có ít nhất một”, “tất cả”, “cho cùng một”, hãy viết lượng từ ra để tránh lẫn lộn.

## 10. Phản ví dụ trong kiểm thử chương trình

Trong phát triển phần mềm, một khẳng định tổng quát thường được chuyển thành **thuộc tính (property)**:

> “Với mọi đầu vào hợp lệ, chương trình phải bảo toàn một quan hệ hoặc bất biến cụ thể.”

Thay vì chỉ kiểm tra các giá trị mẫu, ta kiểm tra **quan hệ chung**. Ví dụ, hàm sắp xếp đúng cần:

1. Kết quả có thứ tự không giảm.
2. Kết quả chứa **đúng số lần xuất hiện của từng phần tử** như đầu vào (không mất, thêm hoặc nhân bản phần tử).

Chỉ kiểm tra `result == sorted(result)` hoặc mỗi cặp liền kề có thứ tự là **chưa đủ**: hàm luôn trả mảng rỗng cũng có kết quả “đã sắp”, nhưng làm mất toàn bộ dữ liệu.

### Ví dụ mã Python: bắt lỗi mất phần tử trùng

Xét một hàm sắp xếp sai:

```python
def bad_sort(values: list[int]) -> list[int]:
    return sorted(set(values))  # Làm mất phần tử trùng nhau


assert bad_sort([3, 1, 2]) == [1, 2, 3]       # Ví dụ này đi qua

# Phản ví dụ: [2, 1, 2] phải giữ cả hai số 2.
assert bad_sort([2, 1, 2]) == [1, 2, 2]       # AssertionError
```

Phản ví dụ `[2,1,2]` đủ bác bỏ câu “hàm này là một thuật toán sắp xếp đúng cho mọi danh sách số nguyên” theo hợp đồng bảo toàn số lần xuất hiện.

Đoạn test trên **cố ý thất bại** để minh họa một phản ví dụ. Khi xây bộ kiểm thử tự động, ta sẽ ghi test này như một ca hồi quy (regression test), rồi sửa `bad_sort` và bảo đảm nó vượt qua test.

### Kiểm thử dựa trên thuộc tính

Ta có thể tạo nhiều danh sách nhỏ bằng phương pháp vét cạn để tìm phản ví dụ cho một khẳng định:

```python
from collections import Counter
from itertools import product


def satisfies_sort_contract(original: list[int], result: list[int]) -> bool:
    ordered = all(result[i] <= result[i + 1] for i in range(len(result) - 1))
    same_elements = Counter(original) == Counter(result)
    return ordered and same_elements


alphabet = [-1, 0, 1]

for size in range(5):  # Các danh sách dài từ 0 tới 4
    for values in product(alphabet, repeat=size):
        data = list(values)
        output = bad_sort(data)
        if not satisfies_sort_contract(data, output):
            print("Phản ví dụ:", data, "->", output)
            raise SystemExit
```

Đoạn mã này duyệt một miền **hữu hạn nhỏ**. Nó sẽ tìm được phản ví dụ khi có phần tử trùng. Nhưng nếu không tìm thấy, không được tuyên bố một chương trình khác đúng trên **mọi** số nguyên và mọi độ dài mảng chỉ vì bộ thử hữu hạn đã chạy hết.

Trong công cụ **property-based testing** chuyên dụng, người viết đặc tả thuộc tính, còn công cụ sinh nhiều đầu vào, tìm ca thất bại và thường cố **thu nhỏ (shrink)** đầu vào để dễ hiểu. Ta vẫn phải đánh giá liệu thuộc tính được viết có đúng ý nghĩa nghiệp vụ không.

## 11. Thu nhỏ phản ví dụ: từ lỗi phức tạp về nguyên nhân cốt lõi

Đôi khi kiểm thử ngẫu nhiên tìm được một mảng dài hàng nghìn phần tử làm chương trình sai. Một ví dụ như thế khó dùng để suy luận vì có quá nhiều yếu tố. Khi đó, **thu nhỏ phản ví dụ (counterexample minimization/shrinking)** giúp tìm trường hợp đơn giản hơn mà vẫn tái tạo lỗi.

Một quy trình thực tế:

1. **Giữ lại ca lỗi ban đầu** để có thể tái hiện.
2. **Giảm kích thước**: thử xóa bớt phần tử, rút ngắn chuỗi, bớt đỉnh/cạnh hoặc giản lược chuỗi sự kiện.
3. **Giảm độ lớn giá trị**: đưa các số về 0, 1, -1 hoặc về những ngưỡng quan trọng.
4. **Thử lại điều kiện lỗi** sau mỗi lần giảm.
5. **Giữ lại phiên bản nhỏ hơn** nếu nó vẫn hợp lệ và còn làm sai khẳng định.

Ví dụ, một ca sắp xếp sai:

```text
Đầu vào lớn:
[12, 7, 12, -3, 0, 7, 4, 12]

Rút gọn:
[7, 7]

bad_sort([7, 7]) -> [7]
Đúng phải bảo toàn hai phần tử: [7, 7].
```

Phản ví dụ nhỏ nhất trong kiểu lỗi này cần tối thiểu **hai phần tử bằng nhau**. Điều đó cho thấy vấn đề là **dùng tập hợp làm mất số lần xuất hiện**, chứ không phải do độ dài mảng, dấu của số hay một cách sắp xếp phức tạp.

Lưu ý: quá trình thu nhỏ phải **giữ tiền điều kiện**. Nếu ta thu nhỏ một bài toán đồ thị có yêu cầu “đồ thị liên thông” thành đồ thị không liên thông, ca lỗi mới có thể mất giá trị chứng minh.

## 12. Phản ví dụ từ cơ sở dữ liệu: dữ liệu trùng và giá trị thiếu

### 12.1. “Đếm số dòng luôn bằng số người dùng”

Giả sử một bảng `logins` ghi **mỗi lần đăng nhập**:

| row_id | user_id |
| ---: | --- |
| 1 | U1 |
| 2 | U1 |
| 3 | U2 |

Khẳng định: “`COUNT(*)` trên bảng đăng nhập cho số người dùng đã đăng nhập”.

Truy vấn `SELECT COUNT(*) FROM logins` trả **3**, nhưng chỉ có **2** người dùng phân biệt (`U1` và `U2`). Phản ví dụ này chỉ cần ba dòng. Nếu mục tiêu là số người dùng có ít nhất một lượt đăng nhập, cần tính số `user_id` phân biệt, ví dụ `COUNT(DISTINCT user_id)` với quy tắc xử lý `NULL` rõ ràng.

Điểm quan trọng: **đếm dòng sự kiện** và **đếm thực thể phân biệt** là hai câu hỏi khác nhau. Phản ví dụ làm lộ sự nhầm lẫn về **đơn vị được đếm**.

### 12.2. “So sánh bằng SQL luôn trả đúng hoặc sai”

Trong SQL thông dụng, giá trị `NULL` biểu diễn thông tin không có/không xác định, và các phép so sánh như `NULL = 5` thường cho kết quả **UNKNOWN** trong logic ba giá trị, không phải `FALSE` như logic Boolean hai giá trị thông thường.

Vì vậy, phát biểu “biểu thức `column = 5` luôn là TRUE hoặc FALSE với mọi dòng” là sai nếu cột có thể `NULL`. Một dòng có `column = NULL` là ứng viên phản ví dụ. Nếu yêu cầu là lấy dòng có giá trị chưa được cung cấp, cần dùng `IS NULL` theo ngữ nghĩa SQL phù hợp.

Trước khi chọn phản ví dụ trong cơ sở dữ liệu, hãy kiểm tra **schema**, ràng buộc `NOT NULL`, khóa duy nhất, kiểu dữ liệu và ngữ nghĩa của hệ quản trị. Một dòng vi phạm ràng buộc thật sự của bảng sẽ không phải phản ví dụ hợp lệ cho phát biểu đã giới hạn bởi schema đó.

## 13. Phản ví dụ trong hệ thống đồng thời và mạng

Không phải phản ví dụ nào cũng là một số hoặc danh sách. Trong hệ điều hành và hệ thống phân tán, phản ví dụ có thể là **một lịch xen kẽ thao tác (interleaving)** hoặc **chuỗi sự kiện theo thời gian**.

### 13.1. Hai tiến trình cập nhật cùng một bộ đếm

Khẳng định: “Nếu hai tiến trình cùng thực hiện `counter = counter + 1`, bộ đếm cuối cùng luôn tăng 2”.

Giả sử `counter` ban đầu bằng 0 và phép tăng được cài đặt dưới dạng **đọc giá trị → cộng 1 → ghi giá trị**, không có đồng bộ bảo vệ. Có thể xảy ra lịch:

| Thứ tự | Tiến trình A | Tiến trình B | Giá trị lưu |
| ---: | --- | --- | ---: |
| 0 | — | — | 0 |
| 1 | Đọc `counter=0` | — | 0 |
| 2 | — | Đọc `counter=0` | 0 |
| 3 | Tính `0+1=1` | — | 0 |
| 4 | — | Tính `0+1=1` | 0 |
| 5 | Ghi `1` | — | 1 |
| 6 | — | Ghi `1` | **1** |

Kết quả chỉ tăng **1**, trong khi khẳng định “luôn tăng 2” yêu cầu kết quả **2**. Đây là phản ví dụ về **lost update (mất cập nhật)**.

Phản ví dụ có giá trị khi ngữ cảnh cho phép các bước đọc–ghi **xen kẽ** và phép tăng **không nguyên tử**. Nếu `counter` là biến nguyên tử với thao tác tăng thích hợp, lịch xen kẽ trên không còn mô tả cùng cơ chế. Do đó **môi trường thực thi là một phần của miền xét**.

### 13.2. Gửi yêu cầu một lần không đồng nghĩa hiệu ứng chỉ xảy ra một lần

Khẳng định: “Nếu người dùng bấm nút thanh toán một lần, máy chủ không bao giờ tạo hai đơn hàng”.

Giả sử:

1. Ứng dụng gửi yêu cầu tạo đơn.
2. Máy chủ tạo đơn thành công nhưng phản hồi bị mất.
3. Ứng dụng tự thử lại cùng nội dung vì không nhận được xác nhận.
4. Máy chủ xem lần thử lại là yêu cầu mới và tạo thêm một đơn.

Nếu hệ thống không có cơ chế chống lặp, chuỗi sự kiện này làm phát biểu “không bao giờ tạo hai đơn” sai. Để khắc phục, có thể cần **khóa idempotency**, ràng buộc duy nhất hoặc cách truy vấn trạng thái thao tác. Chỉ giải thích “mạng đôi khi lỗi” chưa đủ; phản ví dụ phải chỉ rõ **diễn biến hợp lệ dẫn tới hai hiệu ứng**.

Những phản ví dụ dạng lịch sự kiện thường được dùng trong **kiểm thử đồng thời, mô hình hóa giao thức và kiểm chứng hệ thống**. Ta có thể mô hình hóa số trạng thái nhỏ rồi duyệt các thứ tự khả thi nhằm tìm một đường thực thi vi phạm bất biến, như “không được trừ tiền hai lần cho cùng một định danh yêu cầu”.

## 14. Phản ví dụ, phản chứng và chứng minh bằng phản chứng

Ba khái niệm dễ bị nhầm lẫn:

| Thuật ngữ | Mục tiêu | Cách làm |
| --- | --- | --- |
| **Phản ví dụ** | Bác bỏ một phát biểu tổng quát | Chỉ ra một đối tượng hợp lệ làm phát biểu sai |
| **Chứng minh bằng phản chứng (proof by contradiction)** | Chứng minh một phát biểu đúng | Giả sử phủ định của điều cần chứng minh đúng; suy ra mâu thuẫn |
| **Chứng minh phản đảo (contrapositive)** | Chứng minh `A\Rightarrow B` | Chứng minh mệnh đề tương đương `\neg B\Rightarrow\neg A` |

Ví dụ, để chứng minh “nếu `n^2` chẵn thì `n` chẵn”, có thể chứng minh phản đảo: “nếu `n` lẻ thì `n^2` lẻ”. Nếu `n=2k+1`, ta có `n^2=4k^2+4k+1` là số lẻ. Vậy mệnh đề ban đầu đúng.

Trong lập luận đó, số `n` lẻ **không phải phản ví dụ** cho mệnh đề ban đầu; nó là trường hợp được dùng để chứng minh phản đảo.

Một khẳng định đã bị phản ví dụ bác bỏ thì không thể “cứu” bằng cách đưa ra một chứng minh mâu thuẫn với tính toán chính xác của phản ví dụ. Khi thấy điều đó, phải kiểm tra lại **các tiền đề, miền xét hoặc bước suy luận** trong bài chứng minh.

## 15. Khi không tìm ra phản ví dụ, ta biết được gì?

Việc chưa tìm thấy phản ví dụ có thể có nhiều nguyên nhân:

- Khẳng định thực sự đúng, nhưng ta chưa chứng minh được.
- Khẳng định sai, nhưng phản ví dụ nằm ngoài tập giá trị đã thử.
- Bộ sinh dữ liệu bỏ qua trường hợp biên quan trọng.
- Bộ kiểm thử đang dùng một **bộ kiểm tra kết quả (oracle)** sai hoặc quá yếu.
- Lỗi chỉ xuất hiện khi có điều kiện thời gian, bộ nhớ, cạnh tranh hoặc môi trường đặc biệt.

Vì vậy, với một chương trình chưa tìm ra lỗi, kết luận nên là: “Chưa thấy phản ví dụ trên **những trường hợp đã kiểm tra**”, kèm phạm vi kiểm thử, thay vì “đã chứng minh đúng”.

### Khi nào nên chứng minh thay vì tiếp tục thử?

Nếu phát biểu liên quan đến một thuật toán xác định, có thể cần:

1. Xác định **tiền điều kiện** và **hậu điều kiện** rõ ràng.
2. Tìm **bất biến vòng lặp**: tính chất đúng trước/sau mỗi vòng lặp.
3. Chứng minh bất biến đúng lúc khởi tạo, được duy trì và suy ra hậu điều kiện khi dừng.
4. Nếu yêu cầu tính đúng hoàn toàn, chứng minh thuật toán **kết thúc**.
5. Với hệ thống có trạng thái, kiểm tra việc ghép các thao tác và các trường hợp lỗi/đồng thời.

Phản ví dụ vẫn hữu ích trong quá trình xây chứng minh. Khi một bất biến được đề xuất nhưng không duy trì qua một bước, ta có thể tìm một **trạng thái phản ví dụ** để biết bất biến quá mạnh, quá yếu hoặc sai.

### Ranh giới giữa thử nghiệm và kiểm chứng hình thức

Trong **model checking**, một mô hình hữu hạn của hệ thống được duyệt theo các trạng thái hoặc lộ trình thực thi theo những giả định đã xác định. Nếu công cụ tìm được một lộ trình vi phạm thuộc tính, lộ trình đó là phản ví dụ **trong mô hình**. Nếu không tìm thấy, kết quả có thể chứng minh thuộc tính đúng trong phạm vi mô hình đã kiểm tra, nhưng không tự bảo đảm mô hình bao phủ mọi tình huống của triển khai thực tế.

Trong **phân tích tĩnh**, công cụ có thể suy ra lỗi tiềm năng hoặc không chứng minh được một thuộc tính. Một cảnh báo “có thể có lỗi” chưa chắc là phản ví dụ thực thi được; cần xác minh giả định của công cụ và khả năng xảy ra thực tế.

## 16. Quy trình thực hành bác bỏ một khẳng định

Có thể dùng quy trình sau cho bài toán toán học hoặc lập trình:

```mermaid
flowchart TD
    A["Phát biểu khẳng định cần kiểm tra"] --> B["Xác định miền, tiền điều kiện và kết luận"]
    B --> C["Viết phủ định bằng logic"]
    C --> D["Tìm ứng viên: biên, đơn giản, trùng, bất thường"]
    D --> E{"Ứng viên có hợp lệ và làm kết luận sai?"}
    E -- Không --> F["Điều chỉnh hoặc tìm ứng viên khác"]
    F --> D
    E -- Có --> G["Thu nhỏ phản ví dụ nếu cần"]
    G --> H["Kiểm chứng lại và ghi rõ phép tính/diễn biến"]
    H --> I["Bác bỏ khẳng định trong phạm vi đã nêu"]
```

Khuôn mẫu trình bày:

```text
Khẳng định:
    Với mọi x thuộc D, nếu Pre(x) thì Q(x).

Phủ định cần chứng minh:
    Tồn tại x thuộc D sao cho Pre(x) đúng và Q(x) sai.

Chọn phản ví dụ:
    x = ...

Kiểm tra miền và tiền điều kiện:
    x thuộc D vì ...
    Pre(x) đúng vì ...

Kiểm tra kết luận:
    Q(x) sai vì ...

Kết luận:
    Khẳng định tổng quát là sai.
```

Khuôn mẫu khiến người viết **không bỏ qua tiền điều kiện**, đặc biệt khi bài toán có dữ liệu đầu vào hợp lệ, ngữ nghĩa API hoặc tình huống chạy đồng thời.

## 17. Bài tập tự đánh giá

Hãy cố tìm phản ví dụ **nhỏ nhất hoặc đơn giản nhất** và ghi đủ miền, tiền đề, phép tính hoặc diễn biến.

**Bài 1 — Phủ định logic.** Viết phủ định của “Mọi số nguyên dương đều lớn hơn bình phương của chính nó”. Tìm phản ví dụ.

**Bài 2 — Số học.** Bác bỏ: “Nếu số nguyên `n` chia hết cho 4 thì `n` chia hết cho 8”.

**Bài 3 — Danh sách.** Bác bỏ: “Với mọi mảng có ít nhất hai phần tử, phần tử đầu tiên luôn là phần tử nhỏ nhất”.

**Bài 4 — Tập hợp.** Bác bỏ: “Nếu `A\subseteq B` thì `A=B`”. Nêu rõ hai tập `A` và `B`. (Ở đây `\subseteq` cho phép bằng nhau.)

**Bài 5 — Thuật toán.** Với mệnh giá `\{1,3,4\}`, tìm số tiền nhỏ nhất dương mà chiến lược đổi tiền tham lam “luôn chọn đồng lớn nhất có thể” không cho ít đồng nhất. Giải thích kết quả.

**Bài 6 — Lượng từ.** Phát biểu “Với mọi người dùng, tồn tại ít nhất một bài học mà người đó hoàn thành” có tương đương với “Tồn tại một bài học mà mọi người dùng đều hoàn thành” không? Hãy xây mô hình có hai người dùng và hai bài học để minh họa.

**Bài 7 — Kiểm thử dữ liệu.** Có người tuyên bố: “Truy vấn `COUNT(*)` trên bảng đơn hàng cho số khách hàng duy nhất đã đặt hàng”. Hãy tạo bảng tối thiểu để bác bỏ và viết truy vấn phù hợp với mục tiêu.

**Bài 8 — Lỗi đồng thời.** Bộ đếm dùng thao tác đọc–cộng–ghi không nguyên tử. Nêu lịch xen kẽ nhỏ nhất (hai luồng, một lần tăng mỗi luồng) cho thấy kết quả không tăng 2.

**Bài 9 — Phạm vi giả định.** Một hàm tìm kiếm nhị phân nhận danh sách **đã sắp không giảm**. Bạn đưa `[8,1,3]` vào hàm và thu kết quả sai. Trường hợp này đã bác bỏ hợp đồng chưa? Nếu không, hãy nói rõ cần tìm loại phản ví dụ nào.

### Đáp án và gợi ý

**Bài 1.** Phủ định là “Có ít nhất một số nguyên dương `n` sao cho `n\le n^2`”. Chọn `n=1`: `1\le1`, nên phát biểu ban đầu sai. Thực tế `n^2\ge n` với mọi số nguyên dương.

**Bài 2.** Chọn `n=4`. Số 4 chia hết cho 4, nhưng không chia hết cho 8. Tiền đề đúng, kết luận sai.

**Bài 3.** Mảng `[2,1]` có hai phần tử, nhưng `2` không nhỏ nhất vì `1<2`.

**Bài 4.** Chọn `A=\{1\}` và `B=\{1,2\}`. Có `A\subseteq B` nhưng `A\ne B`.

**Bài 5.** Số tiền **6**: tham lam `4+1+1` cần 3 đồng, trong khi `3+3` chỉ 2 đồng. Với các số tiền dương nhỏ hơn 6, chiến lược tham lam đều có thể cho số đồng ít nhất trong hệ mệnh giá này.

**Bài 6.** Không tương đương. Người dùng U1 hoàn thành bài L1, U2 hoàn thành bài L2, và không ai hoàn thành bài của người kia. Mỗi người có một bài đã hoàn thành, nhưng **không có cùng một bài** mà cả hai đều hoàn thành.

**Bài 7.** Hai dòng đơn hàng cùng `customer_id=U1` đủ làm `COUNT(*)=2` trong khi có 1 khách hàng. Nếu `customer_id` không `NULL`, có thể dùng `COUNT(DISTINCT customer_id)` để đếm khách hàng phân biệt.

**Bài 8.** Cả A và B cùng đọc giá trị ban đầu 0; A ghi 1 rồi B ghi 1; cuối cùng bộ đếm là 1 thay vì 2. Ví dụ chỉ áp dụng khi phép tăng không được thực thi nguyên tử/không có đồng bộ thích hợp.

**Bài 9.** Chưa. `[8,1,3]` không sắp, nên nằm **ngoài tiền điều kiện**. Cần tìm một danh sách đã sắp (có thể rỗng, trùng hoặc chứa số âm nếu hợp đồng cho phép) mà hàm trả về kết quả vi phạm hậu điều kiện.

## 18. Câu hỏi tự kiểm trước khi chấp nhận một phản ví dụ

1. Tôi đã viết đúng khẳng định có lượng từ và phạm vi rõ ràng chưa?
2. Tôi đã phủ định đúng: “mọi” thành “tồn tại ít nhất một” chưa?
3. Ứng viên phản ví dụ có thật sự thuộc miền được nhắc đến không?
4. Với phát biểu “nếu A thì B”, tôi có **A đúng và B sai** không?
5. Tôi có đang nhầm một ví dụ thành công với chứng minh tổng quát không?
6. Có thể thu nhỏ đầu vào hoặc chuỗi sự kiện để thấy nguyên nhân rõ hơn không?
7. Tiêu chí đánh giá kết quả có đủ mạnh, gồm cả bảo toàn dữ liệu và các trường hợp biên không?
8. Kết luận của tôi chỉ bác bỏ khẳng định hiện tại hay còn đang suy rộng sai sang những phát biểu khác?
9. Nếu không tìm thấy phản ví dụ, tôi có nêu đúng giới hạn của miền đã kiểm tra không?

Phản ví dụ là **một trường hợp hợp lệ làm sai một khẳng định tổng quát**. Sức mạnh của nó đến từ cấu trúc logic: chỉ cần một nhân chứng cho phủ định của “mọi”, còn chứng minh “mọi” đòi hỏi bao quát toàn bộ miền theo giả định được nêu. Khi biết viết đúng lượng từ, kiểm tra tiền điều kiện, chọn ca biên và thu nhỏ tình huống thất bại, ta có thể phát hiện những lỗi quan trọng trong suy luận, thuật toán và hệ thống phần mềm mà hàng nghìn ví dụ chạy thành công vẫn có thể bỏ sót.
