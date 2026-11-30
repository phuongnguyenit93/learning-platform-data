# Khả năng tính toán, tính quyết định được và bài toán không quyết định được

> **Chương:** Mô hình tính toán  
> **Phạm vi:** Phân biệt vấn đề có thể tính toán bằng thuật toán, bài toán quyết định được, bài toán chỉ có thể nhận biết một phía và bài toán không quyết định được. Tìm hiểu chứng minh bài toán dừng, phép quy giảm và giới hạn thực tế của kiểm thử, phân tích chương trình.

Giả sử bạn xây dựng một công cụ kiểm tra mã nguồn. Người dùng hỏi:

> “Với **bất kỳ chương trình** và **bất kỳ đầu vào** nào, công cụ có thể luôn đưa ra câu trả lời đúng rằng chương trình đó có kết thúc hay sẽ chạy mãi không?”

Ta có thể thử chạy chương trình, theo dõi CPU, đặt giới hạn thời gian hoặc đọc mã nguồn. Những cách này hữu ích trong thực tế, nhưng liệu có một **thuật toán tổng quát** luôn kết thúc và luôn trả lời chính xác cho mọi chương trình?

**Không có.** Khoa học máy tính đã chứng minh giới hạn này qua **bài toán dừng** (*halting problem*). Đây không phải hạn chế của một trình biên dịch hay một máy tính cụ thể: giới hạn nằm ngay trong khả năng của mô hình tính toán tổng quát.

Từ câu hỏi đó, ta cần phân biệt ba mức độ:

1. **Có giải được bằng thuật toán hay không?** Đây là câu hỏi về *khả năng tính toán*.
2. **Có thuật toán luôn đưa ra câu trả lời đúng và kết thúc không?** Đây là câu hỏi về *tính quyết định được* đối với bài toán có đáp án đúng/sai.
3. **Nếu có thuật toán, tài nguyên cần có là bao nhiêu?** Đây là câu hỏi về *độ phức tạp* và *tính khả thi*.

Không thể kết luận một bài toán “không tính được” chỉ vì chương trình hiện tại quá chậm; cũng không thể kết luận mọi bài toán đều giải được chỉ vì máy tính ngày càng mạnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phát biểu bài toán quyết định dưới dạng đầu vào và câu trả lời **Có/Không**.
- Giải thích sự khác nhau giữa **bộ quyết định** (*decider*) và **bộ nhận biết** (*recognizer*).
- Phân biệt bài toán **quyết định được**, **nhận biết được nhưng không quyết định được**, và **không nhận biết được** theo mô hình đã định.
- Trình bày chứng minh phản chứng của bài toán dừng bằng kỹ thuật tự tham chiếu/đường chéo.
- Giải thích chiều suy luận đúng của phép **quy giảm** (*reduction*) khi chứng minh một bài toán mới là không quyết định được.
- Phân biệt “không quyết định được” với “quá tốn thời gian”, “chưa tìm ra thuật toán” và “không xử lý được một vài dữ liệu lỗi”.
- Ứng dụng những giới hạn lý thuyết vào thiết kế trình phân tích tĩnh, kiểm thử, xác minh phần mềm và các hệ thống có trạng thái hữu hạn.

## 2. Trước hết, phải phát biểu bài toán một cách chính xác

Câu “máy tính có giải được vấn đề này không?” quá rộng nếu không xác định:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đầu vào** | Máy nhận được dữ liệu gì, dưới dạng mã hóa nào? | Mô tả một đồ thị hữu hạn cùng hai đỉnh `s` và `t`. |
| **Đầu ra** | Cần trả giá trị, đối tượng hay câu trả lời nào? | “Có đường đi từ `s` tới `t` hay không?”. |
| **Miền đầu vào hợp lệ** | Những trường hợp nào phải xử lý? | Tất cả đồ thị hữu hạn được mã hóa đúng định dạng. |
| **Điều kiện đúng** | Khi nào kết quả được coi là chính xác? | Trả “Có” đúng khi tồn tại đường đi. |
| **Yêu cầu kết thúc** | Có phải luôn trả lời sau hữu hạn bước không? | Bộ quyết định phải kết thúc với mọi đầu vào hợp lệ. |
| **Mô hình tính toán** | Ta cho phép những thao tác và tài nguyên gì? | Máy Turing, thuật toán thông thường hoặc một mô hình hữu hạn có giới hạn. |

**Bài toán quyết định** (*decision problem*) là bài toán yêu cầu một trong hai câu trả lời: **Có** hoặc **Không**. Ví dụ:

- “Số nguyên \(n\) có phải số nguyên tố không?”
- “Đồ thị \(G\) có đường đi từ \(s\) đến \(t\) không?”
- “Một chương trình \(P\), khi chạy trên đầu vào \(x\), có dừng không?”

Một bài toán tìm kiếm như “hãy tìm một đường đi” có thể liên quan đến bài toán quyết định “có tồn tại đường đi không”, nhưng hai đặc tả không hoàn toàn giống nhau. Khi chứng minh tính quyết định được, trước tiên nên diễn đạt chính xác **câu hỏi Có/Không**.

### 2.1. Mã hóa đầu vào thành chuỗi hữu hạn

Để nghiên cứu thuật toán, ta giả định dữ liệu đầu vào như số, đồ thị hoặc chương trình được mã hóa bằng một **chuỗi hữu hạn** trên bảng ký hiệu hữu hạn, chẳng hạn chuỗi bit.

Ký hiệu \(\Sigma^*\) là tập tất cả chuỗi hữu hạn trên bảng ký hiệu \(\Sigma\). Một bài toán quyết định có thể được xem là một tập:

\[
L \subseteq \Sigma^*.
\]

Ta gọi \(L\) là một **ngôn ngữ hình thức**: chuỗi \(x\) thuộc \(L\) nghĩa là câu trả lời đúng cho trường hợp \(x\) là **Có**; \(x\notin L\) nghĩa là **Không**.

Ví dụ, nếu \(L_{\mathrm{prime}}\) là tập mã hóa các số nguyên tố:

\[
\text{“17”}\in L_{\mathrm{prime}},\qquad
\text{“18”}\notin L_{\mathrm{prime}}.
\]

Phải thống nhất cách mã hóa và cách xử lý đầu vào sai định dạng. Trong nghiên cứu lý thuyết, có thể quy định đầu vào không hợp lệ thuộc phía “Không” hoặc phát biểu bài toán trên miền đầu vào hợp lệ. Không được âm thầm thay đổi miền khi so sánh hai kết quả.

### 2.2. Bài toán và một chương trình cụ thể là hai thứ khác nhau

Một chương trình tìm đường đi có thể chứa lỗi hoặc rơi vào vòng lặp vô hạn. Điều đó **không chứng minh** bài toán tìm đường đi là không quyết định được: hoàn toàn có thể có một chương trình khác luôn kết thúc và đúng.

Ngược lại, một chương trình phân tích có thể trả lời chính xác cho hàng triệu trường hợp đã thử. Điều đó **không chứng minh** tồn tại thuật toán luôn đúng cho *mọi* đầu vào có thể có. Phát biểu về khả năng tính toán xét **sự tồn tại của thuật toán cho cả lớp trường hợp**, không chỉ chất lượng của một sản phẩm phần mềm hiện tại.

## 3. Mô hình tính toán: vì sao cần một “máy” toán học?

Để chứng minh điều gì **có thể** hoặc **không thể** tính được, ta cần mô hình đủ chính xác để định nghĩa thuật toán là gì.

| Mô hình | Ý tưởng cơ bản | Ví dụ khả năng / mục đích |
| --- | --- | --- |
| **Máy trạng thái hữu hạn** (*finite automaton*) | Có hữu hạn trạng thái và chuyển trạng thái theo ký hiệu đầu vào. | Nhận biết các ngôn ngữ chính quy, ví dụ chuỗi kết thúc bằng `01`. |
| **Máy tự động ngăn xếp** (*pushdown automaton*) | Có điều khiển hữu hạn cùng ngăn xếp. | Nhận biết những cấu trúc lồng nhau thuộc lớp ngôn ngữ phi ngữ cảnh. |
| **Máy Turing** (*Turing machine*) | Điều khiển hữu hạn, đầu đọc/ghi và băng nhớ có thể mở rộng vô hạn trong mô hình lý tưởng. | Mô tả tính toán tổng quát và nghiên cứu giới hạn thuật toán. |
| **Mô hình RAM / chương trình trừu tượng** | Mô tả các lệnh, biến, phép toán và truy cập bộ nhớ. | Phân tích thuật toán và độ phức tạp trong điều kiện được xác định. |

Máy Turing là một mô hình trung tâm vì định nghĩa của nó đủ đơn giản để chứng minh, đồng thời đủ biểu đạt để mô phỏng các quy trình tính toán thông thường trong điều kiện lý tưởng.

### 3.1. Máy Turing làm việc như thế nào?

Một mô hình máy Turing đơn giản gồm:

- **Băng** chia thành các ô lưu ký hiệu.
- **Đầu đọc/ghi** đang đứng trên một ô, có thể đọc, ghi và di chuyển.
- **Tập trạng thái điều khiển hữu hạn**.
- **Quy tắc chuyển** xác định thao tác tiếp theo theo trạng thái và ký hiệu đang đọc.
- **Trạng thái dừng** (chẳng hạn chấp nhận hoặc từ chối).

Máy bắt đầu từ một cấu hình mã hóa đầu vào. Nó thực hiện từng quy tắc chuyển; quá trình có thể **kết thúc** hoặc **tiếp tục mãi**.

```mermaid
flowchart LR
    I["Đầu vào hữu hạn"] --> M["Máy tính toán"]
    M --> A["Dừng: chấp nhận"]
    M --> R["Dừng: từ chối"]
    M --> L["Không dừng"]
```

Sơ đồ phân biệt ba **khả năng hành vi**. “Không dừng” không phải một kết quả mà chương trình quan sát được bằng cách chờ đủ lâu; đó là thuộc tính toán học của một quá trình vô hạn.

### 3.2. Bộ nhớ vô hạn là giả định của mô hình

Máy tính vật lý có RAM hữu hạn và thời gian hoạt động hữu hạn. Máy Turing cho phép băng mở rộng khi cần để nghiên cứu **mọi kích thước đầu vào** và giới hạn của thuật toán nói chung.

Kết luận “không có thuật toán tổng quát cho bài toán dừng” nói về **mô hình tính toán tổng quát với đầu vào và tài nguyên không bị ấn định một giới hạn hữu hạn cố định**. Nếu cố định tất cả trạng thái, kích thước bộ nhớ, đầu vào và tài nguyên, ta có một bài toán **hữu hạn khác** có thể phân tích bằng duyệt trạng thái, dù chi phí vẫn có thể khổng lồ.

Không nên dùng khác biệt này để suy ra máy vật lý có thể giải bài toán dừng tổng quát: một máy hữu hạn không thể lưu hoặc xử lý mọi chương trình có kích thước tùy ý trong cùng một thời điểm.

### 3.3. Luận đề Church–Turing

**Luận đề Church–Turing** cho rằng những hàm có thể tính bằng một quy trình cơ học, hữu hạn về mô tả, theo trực giác thông thường có thể được tính bằng máy Turing.

Đây là **luận đề về mối liên hệ giữa khái niệm trực giác và mô hình hình thức**, không phải định lý thuần toán chứng minh từ một định nghĩa hình thức duy nhất của “mọi cách tính có thể tưởng tượng”. Nhiều mô hình tính toán cổ điển tổng quát — như lambda calculus và các hàm đệ quy phù hợp — có cùng sức biểu đạt về *khả năng tính toán*.

“Cùng khả năng biểu đạt” không có nghĩa chúng dùng cùng số bước hay cùng lượng bộ nhớ. Hai chương trình có thể tính cùng hàm nhưng khác rất lớn về hiệu năng.

## 4. Thuật toán dừng, thuật toán nhận biết và sự khác biệt quan trọng

Ta xét một bài toán quyết định \(L\subseteq\Sigma^*\).

### 4.1. Bộ quyết định (*decider*)

Một **bộ quyết định** cho \(L\) là thuật toán:

1. Nhận mọi đầu vào \(x\) trong miền đã định.
2. **Luôn kết thúc** sau hữu hạn bước.
3. Trả **Có** đúng khi \(x\in L\), và **Không** đúng khi \(x\notin L\).

Nếu có một bộ quyết định như vậy, \(L\) được gọi là **quyết định được** (*decidable*, còn gọi là *recursive* trong một số tài liệu).

### 4.2. Bộ nhận biết (*recognizer*)

Một **bộ nhận biết** cho \(L\) chỉ cần:

1. Nếu \(x\in L\), cuối cùng **dừng và chấp nhận**.
2. Nếu \(x\notin L\), có thể **dừng và từ chối**, hoặc **chạy mãi không dừng**.

Nếu có bộ nhận biết như vậy, \(L\) được gọi là **nhận biết được** (*recognizable*, *Turing-recognizable*, *recursively enumerable* hoặc *semi-decidable*).

| Tình huống | Bộ quyết định | Bộ nhận biết |
| --- | --- | --- |
| Đầu vào thuộc \(L\) | Dừng và trả **Có**. | Dừng và chấp nhận. |
| Đầu vào không thuộc \(L\) | Dừng và trả **Không**. | Có thể từ chối hoặc không dừng. |
| Bảo đảm trả lời cho **mọi** đầu vào | **Có**. | **Không nhất thiết**. |

**Mọi bài toán quyết định được đều nhận biết được**, vì thuật toán luôn quyết định cũng tự động nhận biết các trường hợp “Có”. Chiều ngược lại không đúng.

### 4.3. “Không thấy kết quả” không bằng “Không”

Giả sử một công cụ mô phỏng chương trình \(P(x)\):

- Nếu thấy nó **dừng**, công cụ có bằng chứng câu trả lời “Có”.
- Nếu đã mô phỏng 10 triệu bước mà chưa dừng, ta chỉ biết **chưa dừng trong 10 triệu bước**.
- Không thể từ đó kết luận chắc chắn nó **sẽ không bao giờ dừng**.

Đây là ranh giới giữa **nhận biết một phía** và **quyết định cả hai phía**. Tăng ngưỡng thời gian mô phỏng không biến một bộ nhận biết thành bộ quyết định tổng quát.

## 5. Những ví dụ bài toán quyết định được

Trước khi gặp bài toán không quyết định được, ta xem các bài toán có thể xây thuật toán luôn kết thúc.

### 5.1. Kiểm tra số nguyên tố

Với một số nguyên \(n\), cần trả lời \(n\) có phải số nguyên tố không. Một cách đơn giản:

1. Nếu \(n<2\), trả “Không”.
2. Thử các ước nguyên \(d\) từ 2 tới \(\lfloor\sqrt n\rfloor\).
3. Nếu có ước chia hết, trả “Không”; nếu không, trả “Có”.

Vòng lặp thử ước có số bước hữu hạn đối với mọi số nguyên đầu vào và cho kết quả đúng; vì vậy bài toán quyết định được. Thuật toán này chưa phải cách nhanh nhất cho các số nguyên rất lớn, nhưng tính **quyết định được** không yêu cầu đó phải là thuật toán tối ưu.

### 5.2. Tìm đường đi trong đồ thị hữu hạn

Đầu vào là một đồ thị hữu hạn \(G=(V,E)\) cùng hai đỉnh \(s,t\). Câu hỏi: có đường đi từ \(s\) tới \(t\) không?

Ta có thể dùng **duyệt theo chiều rộng** (*breadth-first search — BFS*) hoặc **duyệt theo chiều sâu** (*depth-first search — DFS*). Mỗi đỉnh được đánh dấu đã thăm, nên thuật toán không lặp vô hạn trên chu trình của đồ thị.

```python
from collections import deque


def co_duong_di(do_thi: dict[str, list[str]],
                bat_dau: str, dich: str) -> bool:
    """Quyết định có đường đi trong đồ thị hữu hạn hay không."""
    hang_doi = deque([bat_dau])
    da_tham = {bat_dau}

    while hang_doi:
        dinh = hang_doi.popleft()
        if dinh == dich:
            return True

        for ke in do_thi.get(dinh, []):
            if ke not in da_tham:
                da_tham.add(ke)
                hang_doi.append(ke)

    return False


do_thi = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": ["A"],  # Có chu trình C -> A.
    "D": [],
}

assert co_duong_di(do_thi, "A", "D") is True
assert co_duong_di(do_thi, "D", "A") is False
```

Nếu đầu vào chứa hữu hạn đỉnh, mỗi đỉnh chỉ được đưa vào hàng đợi lần đầu khi chưa thăm. Vì vậy số lần xử lý hữu hạn và chương trình luôn kết thúc. Bất biến chính: mọi đỉnh trong `da_tham` đều có đường đi từ `bat_dau` theo những cạnh đã xét; nếu `dich` được tìm thấy thì câu trả lời “Có” đúng.

Mô tả dùng `dict` và danh sách kề; trong một hệ thống thực, cần quy định đầu vào hợp lệ và có cho phép đỉnh đích hoặc đỉnh kề không được khai báo khóa riêng hay không. Những quy định ấy không thay đổi nguyên lý về tính kết thúc trên đồ thị hữu hạn.

### 5.3. Các ví dụ khác

| Bài toán | Vì sao có bộ quyết định? |
| --- | --- |
| Một chuỗi có được máy hữu hạn xác định (*DFA*) chấp nhận không? | Mô phỏng trạng thái qua từng ký hiệu; đầu vào hữu hạn nên luôn kết thúc. |
| Hai số nguyên có bằng nhau không? | So sánh hữu hạn theo biểu diễn đầu vào. |
| Mảng hữu hạn có được sắp xếp không giảm không? | Kiểm tra từng cặp kề nhau, nhiều nhất \(n-1\) cặp. |
| Đồ thị hữu hạn có đường đi từ \(s\) tới \(t\) không? | BFS/DFS có đánh dấu đã thăm. |
| Một biểu thức logic mệnh đề hữu hạn có thỏa được không (*SAT*)? | Có thể thử hữu hạn \(2^n\) phép gán; chi phí có thể cao nhưng thuật toán dừng. |

**Điểm chung:** ta biết một quy trình xử lý **mọi** đầu vào hợp lệ, dừng và trả kết quả đúng. Một thuật toán chậm vẫn đủ chứng minh tính quyết định được.

## 6. Bài toán dừng: phát biểu chính xác

Cho:

- \(P\) là mã nguồn hoặc mô tả của một chương trình trong mô hình tính toán tổng quát.
- \(x\) là một đầu vào hợp lệ của chương trình.

Hỏi: **Khi chạy \(P\) trên \(x\), \(P\) có kết thúc sau hữu hạn bước không?**

Ký hiệu:

\[
\mathrm{HALT}=\{\langle P,x\rangle\mid P
\text{ dừng khi chạy với đầu vào }x\}.
\]

Ký hiệu \(\langle P,x\rangle\) là một cách **mã hóa cặp** chương trình và đầu vào thành chuỗi hữu hạn. Điều này khả thi vì mã nguồn chương trình và đầu vào đều được biểu diễn bằng các dãy ký hiệu hữu hạn.

Phân biệt ba trường hợp khi chạy:

1. \(P(x)\) **dừng và trả kết quả thành công**.
2. \(P(x)\) **dừng và báo thất bại/lỗi**.
3. \(P(x)\) **không dừng**.

Bài toán dừng hỏi **có dừng hay không**, vì vậy cả trường hợp 1 lẫn 2 đều thuộc phía **Có**. Việc chấp nhận, từ chối, ném lỗi kết thúc hay in ra giá trị nào không làm thay đổi câu hỏi cốt lõi.

### 6.1. HALT là nhận biết được

Một bộ nhận biết cho HALT rất đơn giản về mặt ý tưởng:

```text
NHAN_BIET_DUNG(P, x):
    mô phỏng P chạy trên x từng bước
    nếu mô phỏng thấy P dừng:
        trả về CÓ
    nếu P không bao giờ dừng:
        mô phỏng tiếp mãi
```

Nếu \(P(x)\) dừng, mô phỏng cuối cùng tới bước dừng và trả “Có”. Nếu \(P(x)\) không dừng, bộ nhận biết cũng có thể chạy mãi. Điều này đáp ứng định nghĩa **nhận biết được**, không đáp ứng yêu cầu của **bộ quyết định**.

Một bộ đếm thời gian không thể thay cho bước “trả Không”: chương trình dừng ở bước \(10^{100}\) vẫn là chương trình có dừng, dù một công cụ kiểm tra chỉ chạy được vài giây.

## 7. Chứng minh HALT không quyết định được bằng phản chứng

Ta sẽ chứng minh không tồn tại thuật toán nào luôn kết thúc và trả lời chính xác việc **mọi chương trình** có dừng trên **mọi đầu vào** hay không.

### Bước 1 — Giả sử tồn tại bộ quyết định hoàn hảo

Giả sử có chương trình `H(P, x)` đáp ứng cả ba điều kiện:

1. Nhận mô tả **bất kỳ** chương trình `P` và đầu vào `x` thuộc miền xét.
2. **Luôn dừng**.
3. Trả `True` khi `P(x)` dừng; trả `False` khi `P(x)` không dừng.

Đây là giả định để phản chứng, **không phải mã nguồn của một công cụ có thật**.

### Bước 2 — Xây chương trình cố tình làm ngược dự đoán

Ta tạo một chương trình `D` nhận mã chương trình `p` làm đầu vào:

```text
D(p):
    nếu H(p, p) trả True:  # p sẽ dừng khi chạy trên chính p
        lặp vô hạn
    ngược lại:             # H(p, p) trả False
        dừng ngay
```

Vì theo giả định `H` luôn kết thúc, `D` có thể nhận kết quả của `H` rồi làm điều **ngược** với dự đoán:

- Nếu `H` nói “sẽ dừng”, `D` lại chạy mãi.
- Nếu `H` nói “không dừng”, `D` lại dừng.

### Bước 3 — Cho D nhận chính mã của D

Mã chương trình là dữ liệu hữu hạn nên có thể truyền mô tả của `D` vào `D` như một đầu vào:

```text
D(D)
```

Điều này tạo ra hai trường hợp:

| Dự đoán của `H(D, D)` | Hành động của `D(D)` | Kết luận |
| --- | --- | --- |
| `True`: dự đoán D dừng | Theo định nghĩa, D **lặp vô hạn**. | Dự đoán **sai**. |
| `False`: dự đoán D không dừng | Theo định nghĩa, D **dừng ngay**. | Dự đoán **sai**. |

Cả hai trường hợp đều mâu thuẫn với giả định rằng `H` luôn trả lời đúng. Vì vậy không thể tồn tại bộ quyết định `H` như đã giả định.

\[
\boxed{\mathrm{HALT}\text{ là bài toán không quyết định được.}}
\]

### 7.1. Vì sao đây không phải lỗi kỹ thuật của H?

Phép chứng minh **không phụ thuộc** vào cấu trúc bên trong, tốc độ hay chất lượng mã của `H`. Ta giả sử `H` hoàn hảo theo định nghĩa rồi suy ra mâu thuẫn logic. Bất kỳ ứng viên `H` nào tuyên bố quyết định đúng mọi trường hợp đều không thể thỏa tất cả ba yêu cầu.

Đây là một ví dụ của lập luận **đường chéo** (*diagonalization*) và **tự tham chiếu**: dùng mô tả thuật toán làm dữ liệu đầu vào, rồi xây một trường hợp cố tình khác với dự đoán về chính nó.

### 7.2. Phạm vi kết luận

Chứng minh nói rằng **không có một bộ quyết định tổng quát cho tất cả chương trình và đầu vào** trong mô hình đủ sức biểu đạt tính toán tổng quát.

Nó **không** nói rằng:

- Không thể biết **bất kỳ** chương trình cụ thể nào có dừng.
- Không thể chứng minh vòng lặp đơn giản sẽ kết thúc.
- Trình kiểm tra tĩnh và chứng minh chương trình đều vô ích.
- Mọi chương trình dài hoặc phức tạp đều không thể phân tích.

Rất nhiều lớp chương trình đặc biệt có thể phân tích chính xác. Ví dụ, một vòng lặp có biến đếm nguyên không âm giảm 1 sau mỗi vòng sẽ kết thúc nếu không có thao tác khác làm thay đổi quy luật ấy; với một máy trạng thái hữu hạn đã biết toàn bộ trạng thái, ta có thể kiểm tra chu trình và khả năng đạt tới.

Giới hạn xuất hiện ở yêu cầu **bao phủ tất cả chương trình tổng quát**, bất kể chúng phức tạp thế nào.

## 8. Nhận biết được nhưng không quyết định được

Ta đã có hai kết quả:

1. \(\mathrm{HALT}\) **nhận biết được** bằng mô phỏng: nếu chương trình dừng, cuối cùng ta phát hiện được.
2. \(\mathrm{HALT}\) **không quyết định được**: không có thuật toán luôn dừng và trả “Có/Không” chính xác cho mọi trường hợp.

Vậy HALT là ví dụ tiêu biểu của bài toán:

\[
\boxed{\text{Nhận biết được nhưng không quyết định được.}}
\]

Để hiểu sâu hơn, xét **phần bù** của HALT:

\[
\overline{\mathrm{HALT}}
=\{\langle P,x\rangle\mid P(x)\text{ không dừng}\}.
\]

Phần bù hỏi những trường hợp **không dừng**. Không có bộ nhận biết nào bảo đảm dừng/chấp nhận với **mọi** trường hợp không dừng và không bao giờ chấp nhận sai một trường hợp có dừng.

### 8.1. Vì sao phần bù của HALT không nhận biết được?

Một định lý quan trọng:

> Một ngôn ngữ \(L\) là **quyết định được khi và chỉ khi** cả \(L\) và phần bù \(\overline L\) đều **nhận biết được**.

**Chiều thuận:** nếu đã có bộ quyết định cho \(L\), dùng kết quả “Có/Không” để tạo bộ nhận biết cho cả \(L\) và phần bù.

**Chiều ngược:** giả sử có bộ nhận biết \(R_L\) cho \(L\) và \(R_{\overline L}\) cho phần bù. Khi nhận \(x\), ta **mô phỏng xen kẽ** mỗi bộ một bước:

```text
QUYET_DINH(x):
    tạo hai mô phỏng R_L(x) và R_notL(x)
    lặp:
        thực hiện một bước của R_L
        nếu R_L chấp nhận: trả CÓ
        thực hiện một bước của R_notL
        nếu R_notL chấp nhận: trả KHÔNG
```

Mỗi đầu vào thuộc **đúng một** trong hai tập. Bộ nhận biết tương ứng cuối cùng sẽ chấp nhận, nên quy trình xen kẽ **luôn dừng**. Điều đó cho một bộ quyết định.

Nếu phần bù của HALT cũng nhận biết được, định lý trên sẽ khiến HALT quyết định được — mâu thuẫn với chứng minh ở mục 7. Vậy phần bù của HALT **không nhận biết được**.

### 8.2. Ba trường hợp không nên gộp làm một

| Nhóm bài toán | Có bộ quyết định luôn dừng? | Có bộ nhận biết phía “Có”? | Ví dụ |
| --- | :---: | :---: | --- |
| **Quyết định được** | Có | Có | Kiểm tra đường đi trong đồ thị hữu hạn. |
| **Nhận biết được, không quyết định được** | Không | Có | Bài toán HALT. |
| **Không nhận biết được** | Không | Không | Phần bù của HALT. |

“Không nhận biết được” không có nghĩa không thể nhận biết *một vài* trường hợp riêng lẻ. Nó có nghĩa **không tồn tại một bộ nhận biết đúng cho toàn bộ tập các trường hợp “Có”**.

## 9. Phép quy giảm: chuyển một bài toán sang bài toán khác

Làm sao biết một bài toán mới không quyết định được khi không thể chứng minh lại từ đầu? Một công cụ trọng tâm là **quy giảm** (*reduction*).

Ý tưởng: nếu biết bài toán \(A\) khó theo nghĩa **không quyết định được**, và có thể giải \(A\) nhờ một thuật toán giải \(B\), thì sự tồn tại của bộ quyết định cho \(B\) sẽ kéo theo bộ quyết định cho \(A\). Điều này mâu thuẫn với kết quả đã biết.

### 9.1. Quy giảm ánh xạ tính được

Với bài toán quyết định \(A\) và \(B\), ta viết:

\[
A\le_m B
\]

nếu tồn tại một hàm **tính được và luôn kết thúc** \(f\) sao cho với mọi \(x\):

\[
\boxed{x\in A\iff f(x)\in B.}
\]

Nói cách khác, hàm \(f\) chuyển một đầu vào của \(A\) thành đầu vào của \(B\) **mà giữ nguyên đáp án Có/Không**.

```mermaid
flowchart LR
    X["Đầu vào x của A"] --> F["Chuyển đổi tính được f"]
    F --> Y["Đầu vào f(x) của B"]
    Y --> H["Giả sử có bộ quyết định B"]
    H --> K["Đáp án cho A"]
```

Nếu bộ quyết định cho \(B\) tồn tại, ta chỉ cần tính \(f(x)\) rồi hỏi bộ quyết định ấy, như vậy đã xây được bộ quyết định cho \(A\).

Vì thế:

\[
\boxed{A\text{ không quyết định được và }A\le_m B
\ \Longrightarrow\ B\text{ không quyết định được}.}
\]

**Chiều quy giảm rất quan trọng.** Muốn chứng minh \(B\) không quyết định được từ một bài toán khó đã biết \(A\), phải xây phép quy giảm **từ \(A\) sang \(B\)**. Nếu chỉ xây \(B\le_m A\), ta chưa có kết luận mong muốn.

### 9.2. Ví dụ: một chương trình có bao giờ chấp nhận đầu vào?

Xét bài toán:

\[
\mathrm{ACCEPT}=
\{\langle P,x\rangle\mid P\text{ chấp nhận }x\}.
\]

Ta muốn chứng minh ACCEPT không quyết định được. Dùng bài toán HALT đã biết.

Với mỗi cặp \(\langle P,x\rangle\) của HALT, tạo chương trình mới \(Q\):

```text
Q(y):
    bỏ qua y
    mô phỏng P(x)
    nếu P(x) dừng vì bất kỳ lý do gì:
        CHẤP NHẬN
    nếu P(x) không dừng:
        tiếp tục mô phỏng mãi
```

Việc **tạo mô tả chương trình Q** từ mã \(P,x\) là một phép biến đổi cú pháp hữu hạn, luôn kết thúc; ta không cần chạy \(P(x)\) trong lúc tạo `Q`.

Chọn một đầu vào cố định \(y_0\), chẳng hạn chuỗi rỗng. Khi đó:

\[
\langle P,x\rangle\in\mathrm{HALT}
\iff
\langle Q,y_0\rangle\in\mathrm{ACCEPT}.
\]

Nếu `P(x)` dừng, `Q(y_0)` cuối cùng chấp nhận; nếu `P(x)` không dừng, `Q(y_0)` không chấp nhận. Vì vậy ta có:

\[
\mathrm{HALT}\le_m\mathrm{ACCEPT}.
\]

Nếu có bộ quyết định cho ACCEPT, kết hợp phép biến đổi này sẽ tạo được bộ quyết định cho HALT. Điều đó không thể xảy ra, nên **ACCEPT cũng không quyết định được**.

### 9.3. Những bước phải đủ khi viết chứng minh quy giảm

1. **Chọn bài toán nguồn** đã biết không quyết định được.
2. **Xây hàm chuyển đổi** từ đầu vào nguồn sang đầu vào đích, mô tả sao cho hàm này luôn kết thúc.
3. **Chứng minh cả hai chiều**: đầu vào nguồn là “Có” khi và chỉ khi đầu vào đích là “Có”.
4. **Giả sử có bộ quyết định đích** rồi ghép với phép chuyển đổi để thu được bộ quyết định nguồn.
5. **Kết luận mâu thuẫn** với tính không quyết định được của bài toán nguồn.

Một ý tưởng chuyển đổi mơ hồ, hoặc chỉ đúng cho vài ví dụ, chưa đủ là phép quy giảm toán học.

## 10. Định lý Rice: giới hạn khi hỏi về hành vi của chương trình

Một kết quả quan trọng khác là **định lý Rice**. Nói đơn giản:

> Trong mô hình chương trình Turing tổng quát, mọi thuộc tính **ngữ nghĩa không tầm thường** của hàm tính được bộ phận do chương trình biểu diễn đều không quyết định được.

Cần hiểu chính xác hai điều kiện:

- **Ngữ nghĩa:** thuộc tính phụ thuộc hành vi mà chương trình tính ra, không chỉ kiểu chữ hay hình thức mã nguồn.
- **Không tầm thường:** có ít nhất một chương trình có thuộc tính ấy và ít nhất một chương trình không có; thuộc tính không luôn đúng hoặc luôn sai với mọi chương trình.

Các câu hỏi thuộc tinh thần định lý Rice có thể là:

- “Chương trình này có chấp nhận **ít nhất một** đầu vào hay không?”
- “Hàm bộ phận được tính có bao giờ trả về giá trị 1 không?”
- “Chương trình có tính ra **cùng một hàm bộ phận** với một chương trình mẫu cho trước không?”

Với lớp chương trình tổng quát và đặc tả ngữ nghĩa phù hợp, không có bộ quyết định đúng cho mọi chương trình đối với các thuộc tính không tầm thường ấy.

**Không áp dụng máy móc Rice cho mọi câu hỏi về mã nguồn.** Ví dụ:

- “Mã nguồn có chứa chuỗi ký tự `while` không?” là thuộc tính **cú pháp** và có thể kiểm tra trên văn bản hữu hạn.
- “Chương trình có đúng 120 dòng mã không?” là câu hỏi cú pháp có thể quyết định.
- “Một chương trình chỉ sử dụng số bước hữu hạn được cho trước có chạm tới trạng thái lỗi không?” có thể kiểm tra bằng mô phỏng hữu hạn.

Định lý Rice không tuyên bố mọi phép phân tích chương trình đều bất khả thi; nó chỉ ra giới hạn của các thuật toán **vừa chính xác hoàn toàn, vừa tổng quát, vừa luôn kết thúc** đối với thuộc tính ngữ nghĩa đã nêu.

## 11. Không quyết định được khác với khó tính toán

Một trong những nhầm lẫn lớn nhất là coi “không giải được trong thời gian thực tế” đồng nghĩa “không quyết định được”.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Quyết định được** | Tồn tại thuật toán luôn trả Có/Không đúng sau hữu hạn bước. | Kiểm tra tính nguyên tố của số nguyên. |
| **Khó về tài nguyên** | Có thuật toán giải nhưng có thể cần thời gian/bộ nhớ lớn. | Thử mọi phép gán của SAT khi có nhiều biến. |
| **Không quyết định được** | Không tồn tại thuật toán luôn dừng và đúng cho mọi đầu vào của bài toán. | HALT tổng quát. |
| **Chưa biết độ phức tạp tối ưu** | Khoa học chưa xác định được giới hạn hoặc thuật toán tối ưu trong mô hình xét. | Một số câu hỏi mở về lớp độ phức tạp. |
| **Không xác định hoặc thiếu đặc tả** | Chưa có đủ quy tắc để xác định một đáp án duy nhất. | “Hệ thống có đủ thông minh không?” khi chưa có tiêu chí. |

### 11.1. SAT quyết định được dù thuật toán vét cạn tốn kém

**SAT** hỏi có phép gán đúng/sai nào làm một công thức logic mệnh đề hữu hạn thành đúng không. Nếu có \(n\) biến, một thuật toán đơn giản có thể thử cả \(2^n\) phép gán, kiểm tra từng phép gán rồi trả “Có/Không”.

Do số phép gán hữu hạn, thuật toán **luôn dừng**, nên SAT **quyết định được**. Với \(n\) lớn, \(2^n\) có thể quá lớn cho cách thử này. Đây là vấn đề về **độ phức tạp**, không phải tính quyết định được.

SAT còn là bài toán **NP-đầy đủ** (*NP-complete*), một khái niệm liên quan đến mức độ khó trong tính toán theo thời gian đa thức, **khác** với “không quyết định được”. Câu hỏi nổi tiếng \(P\stackrel{?}=NP\) vẫn là câu hỏi mở trong lý thuyết độ phức tạp; không nên tuyên bố đã chứng minh rằng mọi bài toán NP-đầy đủ nhất thiết phải mất thời gian hàm mũ trong trường hợp xấu nhất.

### 11.2. Một thuật toán có thể đúng nhưng không thực tế

Giả sử một bài toán có thuật toán chạy \(O(2^n)\), và \(n=100\). Số trường hợp có thể lớn đến \(2^{100}\), quá sức xử lý thực tế của nhiều hệ thống. Điều đó không làm mất khả năng **quyết định** về mặt toán học, vì với mỗi đầu vào hữu hạn vẫn có số trường hợp hữu hạn.

Ngược lại, không thể giải HALT tổng quát bằng cách mua CPU nhanh hơn hoặc thêm RAM: vấn đề không phải ngưỡng tốc độ, mà là **không có bộ quyết định tổng quát**.

## 12. Khi giới hạn lý thuyết gặp hệ thống thực

Phát hiện một bài toán không quyết định được không có nghĩa bỏ cuộc. Thay vào đó, người thiết kế phải xác định **bảo đảm thực tế nào có thể đưa ra**.

### 12.1. Giới hạn số bước và ba loại kết quả

Một công cụ kiểm tra chương trình có thể chạy mô phỏng tối đa \(K\) bước:

```text
KIEM_TRA_CO_GIOI_HAN(P, x, K):
    chạy mô phỏng P(x) tối đa K bước
    nếu P dừng trong khoảng đó:
        trả DA_DUNG
    nếu đến K bước vẫn chưa dừng:
        trả CHUA_BIET
```

Với \(K\) hữu hạn và mỗi bước mô phỏng được thực hiện, thủ tục này **luôn kết thúc**. Nhưng nó không quyết định HALT: kết quả `CHUA_BIET` chỉ có nghĩa “chưa thấy dừng trong ngân sách đã xét”.

| Kết quả | Điều có thể khẳng định | Điều không được khẳng định |
| --- | --- | --- |
| `DA_DUNG` | Đã quan sát được một bước kết thúc hợp lệ trong mô phỏng. | Không tự bảo đảm chương trình đúng nghiệp vụ. |
| `CHUA_BIET` | Chưa quan sát kết thúc trong \(K\) bước. | Không thể suy ra chắc chắn chương trình không bao giờ dừng. |

Một hệ thống còn có thể trả `LOI_MO_PHONG` nếu đầu vào không hợp lệ hoặc bộ mô phỏng gặp lỗi; loại lỗi này phải phân biệt với thuộc tính có dừng của chương trình được phân tích.

### 12.2. Phân tích tĩnh: chính xác, bảo thủ và các cảnh báo

**Phân tích tĩnh** (*static analysis*) tìm hiểu chương trình mà không cần chạy chương trình thật trên tất cả đầu vào. Công cụ có thể phát hiện:

- Biến có thể được dùng trước khi khởi tạo.
- Đường đi có nguy cơ truy cập mảng ngoài biên.
- Lỗi kiểu dữ liệu.
- Một số chu trình không kết thúc hoặc điểm không thể tới.
- Một số rủi ro bảo mật theo quy tắc đã định.

Với thuộc tính ngữ nghĩa tổng quát không quyết định được, công cụ thường phải đánh đổi: **giới hạn loại chương trình**, **báo kết quả chưa biết**, hoặc **chấp nhận cảnh báo sai** dưới chính sách phân tích bảo thủ.

Ví dụ, để tránh bỏ lọt lỗi truy cập ngoài biên, một bộ phân tích có thể cảnh báo ở nơi **có khả năng** lỗi xảy ra, kể cả khi mọi lần chạy thực tế đều an toàn. Cảnh báo như vậy không nhất thiết chứng minh có lỗi; nó chỉ thể hiện công cụ **chưa đủ bằng chứng để loại trừ** khả năng.

Những thuật ngữ cần phân biệt:

- **False positive (báo động giả):** công cụ báo nguy cơ nhưng không có lỗi trong phạm vi đối chiếu.
- **False negative (bỏ sót):** công cụ không cảnh báo dù thực sự tồn tại lỗi trong phạm vi đối chiếu.
- **Unknown (chưa biết):** công cụ từ chối đưa ra kết luận chắc chắn do thiếu thông tin hoặc vượt giới hạn phân tích.

Tùy mục tiêu, công cụ có thể ưu tiên tránh bỏ sót lỗi hoặc giảm cảnh báo giả. Một công cụ công bố “an toàn” phải cho biết **nó chứng minh an toàn theo mô hình và giả định nào**.

### 12.3. Chứng minh kết thúc cho lớp vòng lặp có cấu trúc

Với một vòng lặp:

```python
def dem_nguoc(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    while n > 0:
        n -= 1

    return n
```

Ta có thể dùng **hàm xếp hạng** (*ranking function*) \(r(n)=n\):

1. Khi vào vòng lặp, \(r(n)\) là số nguyên **không âm**.
2. Sau mỗi vòng, \(r(n)\) **giảm ít nhất 1**.
3. Không có chuỗi vô hạn các số nguyên không âm giảm nghiêm ngặt từng bước.

Do đó vòng lặp kết thúc. Đây là một **chứng minh cho một lớp chương trình cụ thể**, không mâu thuẫn với việc HALT tổng quát không quyết định được.

### 12.4. Hệ thống dịch vụ chạy liên tục

Một máy chủ HTTP hoạt động nhiều ngày có thể được thiết kế để **chờ và xử lý yêu cầu liên tục**. Việc tiến trình không tự kết thúc không nhất thiết là lỗi.

Thay vì hỏi “toàn bộ máy chủ có dừng không?”, có thể đưa ra tiêu chí hữu ích hơn:

- Mỗi yêu cầu hợp lệ có được phản hồi trong giới hạn thời gian đã đặt không?
- Nếu cơ sở dữ liệu không đáp ứng, lời gọi có timeout, hủy hoặc trả lỗi rõ nghĩa không?
- Nếu một tác vụ chờ vô hạn, có giám sát và khả năng hủy không?
- Nếu nhận sự kiện lặp, dữ liệu nghiệp vụ có được bảo vệ không?

Đặc tả đúng câu hỏi quyết định **phương pháp kiểm chứng phù hợp**. Một hệ thống chủ động chạy liên tục có thể hoàn toàn đúng với yêu cầu của nó.

## 13. Khi giới hạn miền, bài toán có thể trở nên quyết định được

Nhiều bài toán tổng quát không quyết định được nhưng **phiên bản bị giới hạn** có thể quyết định được.

### 13.1. Hệ chuyển trạng thái hữu hạn

Giả sử một giao thức có:

- \(N\) trạng thái tổng cộng, được liệt kê đầy đủ.
- Quan hệ chuyển giữa các trạng thái được mô tả tường minh.
- Một tập trạng thái bắt đầu và một tập trạng thái lỗi.

Ta hỏi: **Có thể đi từ trạng thái đầu tới trạng thái lỗi hay không?**

Đây là **bài toán đạt tới** (*reachability*) trên đồ thị hữu hạn. BFS/DFS có đánh dấu đã thăm sẽ giải và luôn kết thúc.

```mermaid
flowchart LR
    S["Bắt đầu"] --> A["Đang chờ"]
    A --> B["Đã xác thực"]
    A --> E["Lỗi"]
    B --> C["Hoàn tất"]
    B --> A
```

Sơ đồ hữu hạn có chu trình `B → A → B`, nhưng BFS vẫn dừng vì không thăm lại vô hạn một trạng thái đã xử lý.

### 13.2. Tại sao kiểm chứng mô hình có thể rất khó?

Giả sử một hệ thống có \(n\) cờ Boolean độc lập. Có tối đa:

\[
2^n
\]

tổ hợp giá trị cờ. Với \(n=50\), số tổ hợp đã vượt một triệu tỷ. Không gian trạng thái tuy **hữu hạn**, nhưng có thể không thể duyệt toàn bộ bằng tài nguyên thực tế.

Đây gọi là **bùng nổ không gian trạng thái** (*state-space explosion*). Các kỹ thuật như trừu tượng hóa, giảm thứ tự xen kẽ, kiểm chứng ký hiệu và chia mô hình giúp giảm chi phí, nhưng mỗi kỹ thuật đều cần giải thích mức bảo đảm và giả định.

**Tính quyết định được** chỉ đảm bảo tồn tại một thuật toán luôn kết thúc về mặt toán học. Nó **không đảm bảo** thuật toán đó chạy trong giới hạn thời gian và bộ nhớ của hệ thống thực.

### 13.3. Kiểm tra đến một độ sâu cố định

Nếu chỉ duyệt các dãy chuyển dài tối đa \(K\), ta có một bài toán hữu hạn khác. Kết quả:

- **Có đường đi lỗi trong \(K\) bước:** đã tìm được phản ví dụ cụ thể.
- **Không có đường đi lỗi trong \(K\) bước:** chưa tìm ra lỗi trong phạm vi đã duyệt; không được tự động suy ra mô hình an toàn cho mọi độ dài.

Muốn chứng minh an toàn toàn cục có thể cần bất biến, lập luận quy nạp, hoặc duyệt đầy đủ không gian trạng thái hữu hạn. Đó là khác biệt giữa **bounded model checking** và kết luận tổng quát về mọi hành vi.

## 14. Hàm tính được và bài toán quyết định được

Bài toán quyết định chỉ có hai kết quả Có/Không. Tuy nhiên, trong lập trình ta còn muốn tính một giá trị, chẳng hạn tổng, đường đi ngắn nhất hoặc bản ghi phù hợp.

### 14.1. Hàm tính được

Một hàm \(f\) được coi là **tính được** trong mô hình đang xét nếu có một thuật toán, với đầu vào \(x\) thuộc miền xác định, kết thúc và xuất ra đúng \(f(x)\). Với **hàm toàn phần**, miền xác định là toàn bộ tập đầu vào đã quy định; với **hàm bộ phận**, có thể tồn tại đầu vào không có giá trị đầu ra được định nghĩa.

Ví dụ:

\[
f(n)=n^2
\]

là hàm tính được trên số nguyên: chương trình nhân \(n\) với chính nó rồi trả kết quả.

Trong một số mô hình, một chương trình biểu diễn hàm bộ phận bằng cách **không dừng** ở những đầu vào ngoài miền xác định. Cần phân biệt **hàm không được định nghĩa** với chương trình gặp lỗi do triển khai; đó là lựa chọn mô hình hóa, không phải hai khái niệm luôn đồng nhất trong mọi ngôn ngữ.

### 14.2. Liên hệ với bài toán quyết định

Nếu có bộ quyết định \(D(x)\) cho tập \(L\), ta có thể tính **hàm đặc trưng**:

\[
\chi_L(x)=
\begin{cases}
1 & \text{nếu }x\in L,\\
0 & \text{nếu }x\notin L.
\end{cases}
\]

Vì \(D\) luôn dừng và trả lời đúng, hàm \(\chi_L\) là hàm toàn phần tính được. Ngược lại, nếu \(\chi_L\) tính được bởi thuật toán luôn dừng thì ta có bộ quyết định cho \(L\).

Do đó:

\[
\boxed{L\text{ quyết định được}\iff\chi_L\text{ tính được và toàn phần}.}
\]

Đây là cầu nối giữa **nghiên cứu bài toán Có/Không** và **khả năng tính toán hàm**.

## 15. Một số giới hạn và ngộ nhận cần tránh

| Nhận định dễ nhầm | Diễn giải chính xác |
| --- | --- |
| “Máy mạnh hơn sẽ giải được HALT tổng quát.” | Chứng minh không quyết định được không phụ thuộc vào tốc độ của một máy cụ thể. |
| “Không dừng trong 1 giờ tức là không bao giờ dừng.” | Chỉ kết luận **chưa dừng trong thời gian đã quan sát**. |
| “Chương trình của tôi bị vòng lặp vô hạn, vậy bài toán không quyết định được.” | Lỗi của một thuật toán không chứng minh không tồn tại thuật toán đúng khác. |
| “Nhận biết được nghĩa là luôn trả Có/Không.” | Bộ nhận biết có thể không dừng khi câu trả lời là Không. |
| “Nếu có bộ nhận biết cho HALT thì có thể kết luận mọi trường hợp không dừng.” | Bộ nhận biết chỉ bảo đảm xác nhận các trường hợp **có dừng**. |
| “Không quyết định được nghĩa là không thể giải bất kỳ trường hợp nào.” | Nhiều trường hợp hoặc lớp chương trình giới hạn vẫn phân tích chính xác được. |
| “SAT khó nên cũng không quyết định được.” | SAT quyết định được; độ phức tạp là vấn đề khác. |
| “Chứng minh quy giảm từ B sang HALT là đủ để B không quyết định được.” | Muốn dùng HALT làm nguồn, cần chứng minh **HALT giảm về B**. |
| “Kiểm tra mọi trường hợp hữu hạn đồng nghĩa làm được với mọi chương trình.” | Một giới hạn cố định chỉ mô tả một miền hẹp; bài toán tổng quát cho phép kích thước đầu vào tùy ý. |
| “Định lý Rice cấm mọi công cụ kiểm tra mã.” | Rice áp dụng cho thuộc tính **ngữ nghĩa không tầm thường** của lớp chương trình tổng quát; thuộc tính cú pháp hoặc miền giới hạn có thể quyết định được. |
| “Chưa tìm ra thuật toán nên chắc chắn không có thuật toán.” | Muốn khẳng định không quyết định được cần **chứng minh** theo mô hình và đặc tả. |

## 16. Bài tập vận dụng có hướng giải

### Bài 1 — Phân loại bài toán

Phân loại những câu hỏi sau là **quyết định được**, **không quyết định được tổng quát** hoặc **chưa đủ thông tin để phân loại**:

1. Một số nguyên \(n\) có phải số nguyên tố không?
2. Một đồ thị hữu hạn có đường đi giữa hai đỉnh hay không?
3. Một chương trình tùy ý có dừng trên một đầu vào tùy ý hay không?
4. Một bộ kiểm thử có “đủ tốt” hay không?
5. Một công thức logic mệnh đề với 40 biến có thỏa được hay không?

**Gợi ý đáp án:**

1. Quyết định được: thử ước tới \(\sqrt n\) là một thuật toán dừng, dù chưa tối ưu.
2. Quyết định được: BFS/DFS trên đồ thị hữu hạn.
3. Không quyết định được **trong trường hợp tổng quát**: chính là HALT.
4. Chưa đủ thông tin: phải định nghĩa cụ thể “đủ tốt” thành tiêu chí kiểm tra.
5. Quyết định được: có thể thử \(2^{40}\) phép gán; bài toán có thể tốn tài nguyên nhưng hữu hạn.

### Bài 2 — Nhận biết một phía

Một chương trình lần lượt thử mọi số nguyên dương \(k\) để tìm \(k\) thỏa một tính chất \(P(k)\). Nếu thấy thì nó dừng và in ra \(k\); nếu không thấy thì chạy mãi.

Hỏi chương trình đã là bộ quyết định cho phát biểu “tồn tại số \(k\) thỏa \(P(k)\)” chưa?

**Gợi ý đáp án:** Chưa. Nếu tính chất \(P(k)\) kiểm tra được cho mỗi \(k\) và có nghiệm, việc duyệt lần lượt cuối cùng tìm được nghiệm, nên thuật toán **nhận biết phía Có**. Nếu không có nghiệm, nó có thể không dừng. Không thể tự kết luận phát biểu tổng quát là không quyết định được từ cách cài đặt này; có thể tồn tại một thuật toán khác quyết định được tùy \(P\).

### Bài 3 — Tìm lỗi suy luận với timeout

Công cụ A mô phỏng chương trình 100.000 bước; nếu chưa dừng, trả `"NEVER_HALTS"`. Công cụ này có thể dùng làm bộ quyết định chính xác cho HALT không?

**Gợi ý đáp án:** Không. Một chương trình có thể dừng ở bước 100.001 hoặc muộn hơn. Trạng thái phù hợp khi hết ngân sách là `"UNKNOWN"` hoặc “chưa quan sát dừng trong 100.000 bước”.

### Bài 4 — Chứng minh phần bù HALT không nhận biết được

Giả sử tồn tại bộ nhận biết cho \(\overline{\mathrm{HALT}}\). Hãy chỉ ra cách kết hợp với bộ nhận biết cho HALT để quyết định HALT.

**Gợi ý đáp án:** Mô phỏng **xen kẽ** từng bước của hai bộ nhận biết trên cùng đầu vào. Nếu bộ nhận biết HALT chấp nhận, trả Có; nếu bộ nhận biết phần bù chấp nhận, trả Không. Một trong hai bộ chắc chắn chấp nhận sau hữu hạn bước vì đầu vào thuộc đúng một tập. Vậy có bộ quyết định HALT, mâu thuẫn với định lý đã chứng minh.

### Bài 5 — Chiều của quy giảm

Bạn đã biết bài toán \(A\) không quyết định được và muốn chứng minh \(B\) không quyết định được. Cần xây \(A\le_m B\) hay \(B\le_m A\)?

**Đáp án:** Cần xây \(A\le_m B\): nếu có bộ quyết định cho \(B\), ta có thể **chuyển đầu vào A sang B** và dùng nó để quyết định \(A\), dẫn đến mâu thuẫn. Quy giảm theo chiều ngược không đủ cho kết luận.

### Bài 6 — Trình phân tích mã có đáng dùng không?

Một công cụ cảnh báo “vòng lặp này **có thể** không kết thúc”. Một số vòng lặp bị cảnh báo nhưng thực tế có thể chứng minh là kết thúc. Công cụ có vô ích không?

**Gợi ý đáp án:** Không. Công cụ có thể dùng chiến lược **bảo thủ** nhằm tránh bỏ sót nguy cơ, đồng thời chấp nhận cảnh báo giả. Cần đánh giá tính đúng của mức bảo đảm mà công cụ công bố: “có thể”, “chắc chắn”, “chưa biết” và “an toàn trong mô hình nào” có ý nghĩa khác nhau.

### Bài 7 — Miền hữu hạn và tính quyết định được

Một mô hình giao thức có 120 trạng thái rõ ràng, các phép chuyển hữu hạn và hai trạng thái đánh dấu lỗi. Hỏi có thể quyết định trạng thái lỗi có đạt tới không?

**Gợi ý đáp án:** Có. Dùng BFS/DFS từ trạng thái đầu, đánh dấu tối đa 120 trạng thái, rồi kiểm tra có gặp một trạng thái lỗi không. Nếu mô hình thật có thêm các biến vô hạn hoặc hành vi bên ngoài chưa mô tả, kết luận này chỉ áp dụng cho **mô hình hữu hạn đã cho**.

### Bài 8 — Phân biệt tính đúng và tính kết thúc

Một thuật toán chỉ trả lời `"YES"` sau khi tìm thấy đường đi từ \(s\) đến \(t\), nhưng nếu không có đường đi thì cứ thử ngẫu nhiên các hành trình mãi mãi. Nó có phải bộ quyết định của bài toán đường đi không?

**Gợi ý đáp án:** Không, vì nó không bảo đảm kết thúc trên đầu vào Không. Tuy nhiên bài toán đường đi trên đồ thị hữu hạn **vẫn quyết định được** bằng BFS/DFS. Đây là ví dụ cho thấy tính quyết định được thuộc **bài toán**, không đồng nhất với hành vi của một cài đặt cụ thể.

## 17. Bảng kiểm trước khi kết luận một bài toán có giải được không

Khi gặp một bài toán mới, hãy thử lần lượt:

1. **Đặc tả rõ đầu vào và đầu ra.** Là câu hỏi Có/Không, tìm kiếm một nhân chứng, hay tính giá trị?
2. **Chọn mô hình tính toán.** Đang xét chương trình tổng quát hay một lớp hữu hạn bị giới hạn?
3. **Xác định yêu cầu kết thúc.** Có cần kết quả đúng sau hữu hạn bước cho **mọi** đầu vào hợp lệ không?
4. **Tìm một bộ quyết định nếu có thể.** Chỉ ra tính đúng và lý do dừng của thuật toán.
5. **Nếu chỉ biết cách xác nhận phía Có,** kiểm tra đó có phải một bộ nhận biết thay vì bộ quyết định.
6. **Nếu nghi ngờ không quyết định được,** xem có thể chứng minh bằng phản chứng, đường chéo hoặc quy giảm từ bài toán đã biết không.
7. **Kiểm tra chiều quy giảm và tính tính được của phép chuyển đổi.** Mỗi phép chuyển đổi đầu vào phải kết thúc và giữ nguyên đáp án.
8. **Tách câu hỏi lý thuyết khỏi chi phí thực thi.** Một bài toán quyết định được có thể vẫn quá tốn tài nguyên.
9. **Khi xây công cụ thực tế,** công bố rõ kết quả Có/Không/Chưa biết, giới hạn thời gian và các giả định.
10. **Đánh giá lại phạm vi.** Một phiên bản giới hạn, như đồ thị trạng thái hữu hạn, có thể quyết định được dù phiên bản tổng quát không có bộ quyết định.

## 18. Tổng kết

Khả năng tính toán nghiên cứu điều gì một thuật toán có thể thực hiện trong một mô hình chính xác. Với bài toán quyết định, ba ý tưởng cần nhớ:

- **Quyết định được:** có thuật toán **luôn dừng** và trả đúng Có/Không cho mọi đầu vào hợp lệ.
- **Nhận biết được:** có thuật toán cuối cùng xác nhận đúng các trường hợp Có, nhưng có thể **không dừng** với trường hợp Không.
- **Không quyết định được:** không tồn tại bộ quyết định tổng quát, bất kể máy tính nhanh hay có nhiều bộ nhớ đến đâu trong mô hình lý tưởng đang xét.

Bài toán dừng \(\mathrm{HALT}\) **nhận biết được nhưng không quyết định được**. Chứng minh dùng một bộ dự đoán dừng giả định và chương trình tự tham chiếu cố ý hành động ngược dự đoán. Phép **quy giảm** cho phép chuyển tính không quyết định được từ bài toán đã biết sang bài toán khác. Định lý Rice chỉ ra giới hạn rộng hơn của việc quyết định các thuộc tính ngữ nghĩa không tầm thường của chương trình tổng quát.

Trong thực tế, kỹ sư vẫn có thể xây công cụ hữu ích bằng cách **giới hạn lớp chương trình**, **chứng minh các trường hợp cụ thể**, **đặt ngân sách phân tích**, **dùng kết quả “chưa biết” khi thích hợp**, và **kiểm chứng đầy đủ các mô hình hữu hạn**. Khi gặp tuyên bố một chương trình “luôn đúng”, “luôn dừng” hoặc “không thể làm được”, hãy hỏi: **“Cho toàn bộ lớp đầu vào nào? Theo mô hình nào? Có chứng minh hay chỉ có thử nghiệm? Và tính khả thi được đánh giá riêng ra sao?”**
