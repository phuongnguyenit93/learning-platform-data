# Bài toán dừng và giới hạn của việc tự động phân tích mọi chương trình

Một lập trình viên hỏi: “Có thể viết một công cụ luôn cho biết chương trình bất kỳ sẽ chạy xong hay chạy mãi không?”. Câu hỏi nghe giống một yêu cầu kiểm thử thông thường: đọc mã, phân tích vòng lặp, rồi trả lời **DỪNG** hoặc **KHÔNG DỪNG**. Nhưng trong lý thuyết tính toán, không tồn tại thuật toán tổng quát vừa **luôn kết thúc** vừa **luôn trả lời đúng** câu hỏi ấy cho **mọi chương trình có khả năng tính toán tổng quát và mọi đầu vào**.

Đây là **bài toán dừng** (*halting problem*), một kết quả nền tảng của khoa học máy tính. Nó lý giải vì sao không thể mong đợi công cụ tự động chứng minh tất cả chương trình đều đúng, không có lỗi, không có vòng lặp vô hạn. Tuy vậy, kết quả này **không** có nghĩa việc phân tích chương trình là vô ích: với những chương trình, điều kiện, ngôn ngữ hoặc phạm vi cụ thể, ta vẫn có thể kiểm tra tính dừng, chứng minh thuộc tính, phát hiện lỗi và xây dựng công cụ hữu ích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **bài toán quyết định**, **thuật toán quyết định**, **bài toán có thể quyết định** và **bài toán không thể quyết định**.
2. Phát biểu chính xác bài toán dừng theo **chương trình cùng đầu vào**.
3. Giải thích chứng minh phản chứng bằng chương trình tự tham chiếu hoặc kỹ thuật đường chéo.
4. Phân biệt **không thể quyết định về mặt lý thuyết** với **chạy quá chậm hoặc thiếu tài nguyên**.
5. Nhận biết các giới hạn liên quan khi phân tích hành vi chương trình và hiểu phạm vi áp dụng của định lý Rice.
6. Chọn biện pháp thực tế: timeout, kiểm thử, phân tích tĩnh, chứng minh biến giảm, kiểm chứng mô hình trong miền hữu hạn và kết hợp công cụ với đánh giá con người.

## 1. Tại sao câu hỏi “chương trình có chạy xong không?” quan trọng?

Trong một nền tảng học tập, chương trình có thể chạy vòng lặp để xử lý bài nộp, tìm kiếm tài liệu, phân trang truy vấn hoặc chờ phản hồi từ mạng. Nếu vòng lặp không kết thúc, người dùng có thể thấy giao diện quay mãi, hệ thống giữ CPU, tăng chi phí hoặc không thể giải phóng tài nguyên.

Ta muốn biết trước khi chạy:

- Với một đầu vào cụ thể, hàm có trả về kết quả hoặc kết thúc bằng lỗi trong số hữu hạn bước không?
- Với **mọi** đầu vào hợp lệ, hàm có kết thúc không?
- Với một vòng lặp cụ thể, có thể chứng minh điều kiện dừng luôn đạt được không?
- Có thể xây dựng một công cụ tự động trả lời chính xác mọi câu hỏi trên cho mọi chương trình không?

Câu hỏi cuối cùng có câu trả lời **không** nếu ngôn ngữ có khả năng biểu diễn các tính toán tổng quát và không giới hạn các chương trình/đầu vào theo một miền hữu hạn đã biết. Để hiểu tại sao, trước hết cần định nghĩa “giải được” theo nghĩa hình thức.

## 2. Bài toán quyết định và khái niệm có thể quyết định

Một **bài toán quyết định** yêu cầu câu trả lời thuộc hai giá trị, chẳng hạn **Có/Không** hoặc **Đúng/Sai**. Một thể hiện bài toán là bộ dữ liệu đầu vào cụ thể.

**Thuật toán quyết định** (*decider*) cho một bài toán là thuật toán:

1. Nhận mọi đầu vào hợp lệ thuộc miền bài toán.
2. **Luôn kết thúc** sau hữu hạn bước trên mỗi đầu vào ấy.
3. Trả lời **đúng** Có hoặc Không theo đặc tả.

Nếu tồn tại thuật toán như vậy, bài toán được gọi là **có thể quyết định** (*decidable*). Nếu không thể tồn tại thuật toán nào đáp ứng đồng thời ba điều kiện, đó là bài toán **không thể quyết định** (*undecidable*).

| Tình huống | Có phải lời giải quyết định tổng quát? | Vì sao? |
| --- | :---: | --- |
| Chương trình luôn dừng, luôn trả đúng Có/Không | Có | Đáp ứng cả tính dừng và tính đúng |
| Chương trình luôn dừng, nhưng đôi khi đoán sai | Không | Không đáp ứng tính đúng |
| Chương trình trả đúng khi có câu trả lời, nhưng đôi khi chạy mãi | Không | Không đáp ứng yêu cầu luôn dừng |
| Chương trình chỉ trả đúng cho một số lớp đầu vào | Không, nếu đặc tả yêu cầu mọi đầu vào | Phạm vi bao phủ chưa đầy đủ |
| Chương trình trả “Chưa biết” khi không chứng minh được | Không phải bộ quyết định hai giá trị cho toàn bài toán | Nhưng có thể là công cụ phân tích thực tế hữu ích |

**Khả năng tính toán** khác **hiệu quả tính toán**. Một bài toán có thể quyết định nhưng cần rất nhiều thời gian hoặc bộ nhớ khi dữ liệu lớn. Ngược lại, bài toán không thể quyết định **không thể** được giải đúng cho mọi đầu vào bằng bất kỳ thuật toán nào, dù ta cho thêm thời gian và phần cứng hữu hạn tùy ý.

## 3. Mô hình hóa bài toán dừng

Trong lý thuyết, ta xem chương trình như một mô tả hữu hạn (mã nguồn, mã máy hoặc một chuỗi biểu diễn máy Turing) và đầu vào là một chuỗi hữu hạn.

Ký hiệu:

\[
\operatorname{HALT}(P,x)=
\begin{cases}
\text{Có}, & \text{nếu chương trình }P\text{ dừng trên đầu vào }x,\\
\text{Không}, & \text{nếu }P\text{ chạy vô hạn trên đầu vào }x.
\end{cases}
\]

Ở đây **dừng** nghĩa là phép tính kết thúc trong hữu hạn bước theo mô hình thực thi, chẳng hạn trả kết quả, kết thúc bằng thông báo lỗi hoặc đi tới trạng thái kết thúc. Quy ước cụ thể cần được xác định cho ngôn ngữ/mô hình; bài toán chuẩn không đồng nhất “dừng” với “cho kết quả thành công”.

**Giả sử** tồn tại một chương trình phân tích tổng quát `H(P, x)` với đặc tính:

- Nhận **mã biểu diễn P** và **đầu vào x**.
- Luôn kết thúc để trả một trong hai đáp án `True` / `False`.
- Trả `True` **khi và chỉ khi** P thực sự dừng trên x.
- Đúng cho **mọi** cặp chương trình và đầu vào hợp lệ trong một mô hình tính toán tổng quát.

Nếu H tồn tại, ta có thể dùng nó để biết trước một chương trình bất kỳ có bị mắc vòng lặp vô hạn không. Chứng minh tiếp theo chỉ ra những yêu cầu đó dẫn tới **mâu thuẫn**, nên H không thể tồn tại.

### 3.1. Vì sao đưa cả chương trình vào làm dữ liệu?

Chương trình là một chuỗi ký hiệu hữu hạn; vì vậy một chương trình khác có thể đọc và xử lý mô tả của nó. Đây là ý tưởng quen thuộc với **trình biên dịch**, **trình thông dịch**, **công cụ phân tích mã nguồn** và **trình kiểm tra bảo mật**.

Một chương trình đủ tổng quát còn có thể nhận **mô tả của chính mình** làm dữ liệu. Cơ chế này được dùng trong chứng minh về bài toán dừng; đó không phải sự thần bí hay yêu cầu mọi chương trình phải tự biết danh tính của mình.

## 4. Chứng minh bài toán dừng không thể quyết định

Ta chứng minh bằng **phản chứng**: giả sử tồn tại H luôn dừng và luôn đúng như trên, rồi xây dựng chương trình khiến H buộc phải tự mâu thuẫn.

### Bước 1 — Giả sử có bộ tiên đoán hoàn hảo

~~~text
H(P, x) -> True   nếu P dừng khi nhận x
H(P, x) -> False  nếu P không dừng khi nhận x

H luôn trả lời sau hữu hạn bước, cho mọi P và x.
~~~

### Bước 2 — Xây dựng chương trình đảo ngược tiên đoán

Định nghĩa chương trình `D(s)` nhận một chuỗi biểu diễn chương trình `s`, rồi hỏi H rằng chương trình `s` có dừng khi nhận **chính s** làm đầu vào hay không.

~~~text
CHƯƠNG TRÌNH D(s):
    NẾU H(s, s) == True:
        LẶP VÔ HẠN
    NGƯỢC LẠI:
        DỪNG
~~~

Nói cách khác:

- Nếu H nói `s` dừng trên `s`, D **cố tình chạy mãi**.
- Nếu H nói `s` chạy mãi trên `s`, D **cố tình dừng**.

D là một chương trình có mô tả hữu hạn nếu H tồn tại, vì nó chỉ gọi H, chọn nhánh và thực hiện một hành động đơn giản. Chương trình `D` không cần tự thực thi `s`; nó chỉ dùng dự đoán được giả định của H.

### Bước 3 — Cho D nhận mã của chính D

Gọi \(\langle D\rangle\) là chuỗi mã hóa chương trình D. Ta xét:

\[
D(\langle D\rangle).
\]

Khi chạy, D gọi `H(⟨D⟩, ⟨D⟩)`. Theo giả thiết, H **bắt buộc** trả một trong hai đáp án.

| H dự đoán về D nhận chính mã D | D làm theo định nghĩa | Kết quả đối chiếu |
| --- | --- | --- |
| **True**: D sẽ dừng | D đi vào vòng lặp vô hạn | H **sai** |
| **False**: D không dừng | D kết thúc ngay | H **sai** |

Trong **cả hai trường hợp**, H trả sai trên cặp \((\langle D\rangle,\langle D\rangle)\), mâu thuẫn với giả thiết H đúng trên mọi đầu vào.

**Kết luận:** không tồn tại thuật toán H vừa luôn dừng vừa quyết định chính xác tính dừng của **mọi chương trình** với **mọi đầu vào** trong một mô hình tính toán tổng quát.

~~~mermaid
flowchart TD
    A["Giả sử H luôn dự đoán đúng<br/>và luôn kết thúc"] --> B["D hỏi H: D có dừng<br/>khi nhận chính mã D?"]
    B --> C{"H trả gì?"}
    C -- "Có, sẽ dừng" --> D["D chạy mãi"]
    C -- "Không, sẽ chạy mãi" --> E["D dừng ngay"]
    D --> F["H dự đoán sai"]
    E --> F
    F --> G["Mâu thuẫn: H không thể tồn tại"]
~~~

### 4.1. Tại sao chứng minh không chỉ nói về “vòng lặp khó phát hiện”?

Đây không phải trường hợp một bộ phân tích thiếu thông minh hoặc có lỗi kỹ thuật. Ta đã **giả định** H có thể đọc mọi chương trình, chạy nhanh hay chậm tùy ý, dùng bất kỳ phương pháp tính toán nào và vẫn luôn đúng. Chính giả định quá mạnh tạo ra mâu thuẫn logic.

Kỹ thuật dựng một đối tượng “làm ngược lại dự đoán về chính nó” thường được gọi là **lập luận đường chéo** (*diagonalization*). Nó xuất hiện trong nhiều chứng minh giới hạn của tính toán.

### 4.2. Những điều kiện quan trọng của kết quả

Kết luận phụ thuộc vào việc ta xét **mọi chương trình trong một mô hình có khả năng tính toán tổng quát** (chẳng hạn mô hình Turing) và **mọi đầu vào**. Nó **không** phủ định khả năng:

- Quyết định tính dừng của một **chương trình cụ thể** bằng chứng minh riêng.
- Quyết định tính dừng cho **một lớp chương trình bị giới hạn**.
- Phát hiện nhiều vòng lặp vô hạn phổ biến hoặc chứng minh nhiều vòng lặp chắc chắn dừng.
- Dùng công cụ trả thêm kết quả **KHÔNG BIẾT** thay vì buộc phải đoán Có/Không.

## 5. Bài toán dừng không phải bài toán “chạy đủ lâu là biết”

Giả sử ta chạy một chương trình trong 10 giây, thấy nó chưa dừng. Ta **chưa biết**:

- Nó sẽ dừng sau 11 giây hay sau nhiều năm.
- Nó đang chờ phản hồi từ mạng, truy vấn dữ liệu hay đang tính toán rất lâu.
- Nó thực sự đang đi vào một vòng lặp vô hạn.

Một **timeout** chỉ chứng minh rằng chương trình **chưa hoàn tất trước ngưỡng thời gian đã đặt trong lần chạy quan sát được**. Nó **không** chứng minh không bao giờ dừng trong mô hình lý thuyết.

| Hiện tượng quan sát | Kết luận hợp lệ | Kết luận chưa được phép |
| --- | --- | --- |
| Chương trình dừng sau 2 giây | Nó đã dừng trên đầu vào và điều kiện chạy đó | Nó sẽ dừng trên mọi đầu vào |
| Chương trình chưa dừng sau 10 giây | Chưa quan sát được việc dừng trong 10 giây | Nó chắc chắn chạy vô hạn |
| Chứng minh vòng lặp có biến giảm hữu hạn | Vòng lặp ấy dừng dưới các tiền đề của chứng minh | Mọi lời gọi và thành phần ngoài vòng lặp đều đúng |
| Công cụ phân tích trả “không biết” | Công cụ chưa thiết lập được kết luận | Chương trình có lỗi hoặc không dừng |

### Ví dụ: vòng lặp dài nhưng có điểm dừng

~~~python
def countdown(n: int) -> None:
    if n < 0:
        raise ValueError("n phải không âm")

    while n > 0:
        n -= 1
~~~

Với **n là số nguyên không âm**, có thể chứng minh hàm dừng: mỗi vòng giảm n đi 1 và không cho n thấp hơn 0 trước khi kết thúc. Tuy nhiên nếu n rất lớn, thời gian thực thi vẫn có thể vượt giới hạn thực tế. **Chứng minh dừng** không tương đương **chạy nhanh**.

### Ví dụ: vòng lặp không có đường thoát

~~~python
def spin_forever() -> None:
    while True:
        pass
~~~

Không có nhánh thoát hay tác dụng phụ ảnh hưởng đến điều kiện vòng lặp. Trong ngữ nghĩa trừu tượng của đoạn mã, vòng lặp này không kết thúc. Trong thực tế, hệ điều hành có thể dừng tiến trình vì hết hạn CPU hoặc người dùng hủy chạy; đó là **can thiệp từ môi trường**, không chứng minh chương trình tự đi đến trạng thái kết thúc.

## 6. Tính dừng của một đầu vào và tính dừng của mọi đầu vào

Hai câu hỏi thường bị lẫn:

1. **Tính dừng trên đầu vào cụ thể:** chương trình P có dừng khi nhận x không?
2. **Tính dừng trên mọi đầu vào:** với mọi x hợp lệ, P có dừng không?

Câu hỏi thứ hai có dạng:

\[
\forall x,\ \operatorname{HALT}(P,x)=\text{Có}\;?
\]

Đây là một thuộc tính mạnh hơn yêu cầu dừng trên một đầu vào riêng. Kiểm thử thành công hàng nghìn giá trị **không tự động chứng minh** tính dừng cho vô số đầu vào có thể.

Ví dụ:

~~~python
def countdown_if_positive(n: int) -> None:
    while n != 0:
        n -= 1
~~~

- Với n = 3: vòng lặp chạy 3 bước rồi dừng.
- Với n = 0: dừng ngay.
- Với n = -1: n lần lượt thành -2, -3, -4, ... và **không bao giờ bằng 0** trong mô hình số nguyên không bị chặn.

Một điều kiện trước đơn giản như **n ≥ 0** làm thay đổi phạm vi mà ta có thể chứng minh tính dừng. Khi đọc tài liệu đặc tả, luôn hỏi: **“Cho mọi đầu vào nào?”**

## 7. Tính nhận biết được và tính quyết định được

Mặc dù không thể có bộ quyết định tổng quát cho bài toán dừng, ta có một thủ tục **nhận biết trường hợp dừng**:

~~~text
NHẬN_BIẾT_DỪNG(P, x):
    Mô phỏng P trên x, từng bước một.
    Nếu P kết thúc:
        TRẢ VỀ Có.
    Nếu P chạy vô hạn:
        thủ tục mô phỏng cũng tiếp tục chạy.
~~~

Thủ tục này:

- **Luôn trả đúng Có khi P dừng**, vì sau hữu hạn bước sẽ thấy P kết thúc.
- **Có thể không trả lời** khi P không dừng.

Một bài toán được gọi là **nhận biết được** (*recognizable*, hoặc *recursively enumerable / semidecidable*) khi có một máy kết thúc và chấp nhận chính xác các đầu vào thuộc tập Có, nhưng được phép chạy vô hạn trên một số đầu vào không thuộc tập đó.

**Bài toán dừng là nhận biết được nhưng không quyết định được.**

Điểm phân biệt cốt lõi: một bộ nhận biết có thể **xác nhận trường hợp dừng** bằng cách mô phỏng, nhưng không có nghĩa nó luôn **bác bỏ được trường hợp không dừng**.

### 7.1. Vì sao điều này hữu ích?

Nó giải thích sự khác nhau giữa các công cụ:

- Công cụ **chạy chương trình** có thể chứng kiến việc dừng của một lần chạy cụ thể.
- Công cụ **chứng minh** có thể xác nhận một số chương trình chắc chắn dừng.
- Công cụ **đo thời gian** có thể phát hiện vi phạm ngưỡng vận hành.
- Không công cụ tổng quát nào có thể hoàn thành chính xác **mọi** câu hỏi dừng/không dừng bằng thuật toán luôn kết thúc.

## 8. Từ bài toán dừng tới giới hạn phân tích thuộc tính chương trình

Bài toán dừng là một ví dụ nổi bật, nhưng còn nhiều câu hỏi chung về hành vi chương trình cũng không thể được giải quyết tự động trên **mọi** chương trình.

Ví dụ, ta có thể muốn kiểm tra:

- Chương trình có **bao giờ in ra** chuỗi “SUCCESS” không?
- Chương trình có **trả về 0** cho ít nhất một đầu vào không?
- Hai chương trình có tính **cùng một hàm** trên mọi đầu vào không?
- Chương trình có **không bao giờ** chạm tới một thao tác nguy hiểm không?
- Một nhánh mã có thể được **thực thi** với đầu vào nào đó không?

Độ khó của những câu hỏi này phụ thuộc vào **mô hình**, **ngữ nghĩa**, **miền đầu vào** và **cách định nghĩa thuộc tính**. Trong các ngôn ngữ tổng quát, nhiều thuộc tính ngữ nghĩa không tầm thường là không thể quyết định.

### 8.1. Minh họa quy giảm từ bài toán dừng

Giả sử ta có công cụ `PRINTS_SUCCESS(P, x)` luôn quyết định đúng liệu việc chạy P trên x **cuối cùng có in ra** chuỗi `SUCCESS` hay không.

Với một cặp (P, x) bất kỳ, ta có thể dựng chương trình mới W:

~~~text
CHƯƠNG TRÌNH W:
    Mô phỏng P trên x.
    Nếu P dừng:
        IN "SUCCESS"
        DỪNG
~~~

Khi P chạy mãi, W không bao giờ đến lệnh in. Khi P dừng, W in `SUCCESS`. Vì vậy:

~~~text
W có in "SUCCESS"  ⇔  P dừng trên x.
~~~

Nếu ta quyết định được câu hỏi in `SUCCESS` cho mọi W, ta cũng quyết định được bài toán dừng, mâu thuẫn với kết quả ở phần 4. Do đó **bài toán “có bao giờ in SUCCESS” với chương trình tổng quát cũng không thể quyết định tổng quát**.

Phương pháp biến một bài toán đã biết khó hoặc không thể quyết định thành trường hợp của bài toán khác được gọi là **quy giảm** (*reduction*). Quy giảm là công cụ quan trọng để phân loại giới hạn tính toán.

### 8.2. Phát biểu thận trọng về định lý Rice

**Định lý Rice** nói rằng, với các chương trình biểu diễn các **hàm tính toán từng phần** trong một mô hình tính toán tổng quát, **mọi thuộc tính ngữ nghĩa không tầm thường của hàm được tính** đều không thể quyết định được bằng một thuật toán tổng quát.

Hiểu các điều kiện:

- **Thuộc tính ngữ nghĩa:** phụ thuộc vào **hàm mà chương trình tính**, không phụ thuộc cách viết hay tên biến. Nếu hai chương trình tính đúng cùng một hàm từng phần, chúng phải đồng ý về thuộc tính.
- **Không tầm thường (*nontrivial*):** có ít nhất một hàm tính toán thỏa thuộc tính và ít nhất một hàm không thỏa.
- **Mô hình tổng quát:** chương trình đủ năng lực biểu diễn mọi hàm tính toán từng phần trong lớp đang xét.

Ví dụ thuộc tính “hàm có trả về 0 trên ít nhất một đầu vào không?” là thuộc tính ngữ nghĩa không tầm thường. Nhưng “mã nguồn có chứa từ khóa `while` không?” là thuộc tính **cú pháp**, nên có thể quyết định bằng cách đọc chuỗi ký tự; định lý Rice **không** nói rằng mọi câu hỏi về mã nguồn đều bất khả thi.

**Giới hạn áp dụng:** không được suy từ định lý Rice rằng “không thể phân tích được bất kỳ thuộc tính nào của bất kỳ chương trình nào”. Những lớp chương trình hạn chế hoặc thuộc tính cú pháp vẫn có thể quyết định được.

## 9. Các cấp độ bảo đảm của công cụ phân tích

Khi một công cụ báo **“an toàn”**, **“có lỗi”**, **“sẽ dừng”** hoặc **“không rõ”**, cần hiểu chính xác **loại bảo đảm** mà công cụ đưa ra.

| Cách tiếp cận | Cung cấp điều gì? | Giới hạn cần đọc trong tài liệu |
| --- | --- | --- |
| Chạy kiểm thử | Hành vi thật trên những đầu vào đã chạy | Không chứng minh được mọi đầu vào |
| Timeout, giám sát tài nguyên | Phát hiện vượt ngưỡng thời gian/bộ nhớ | Không chứng minh không dừng trong mô hình lý thuyết |
| Phân tích tĩnh | Suy luận hành vi mà không cần chạy từng đầu vào | Có thể bảo thủ, báo động giả hoặc để lại trạng thái chưa biết tùy thiết kế |
| Kiểm chứng mô hình hữu hạn | Duyệt/khám phá các trạng thái trong mô hình hữu hạn | Chỉ đúng cho mô hình và các giả định đã biểu diễn |
| Chứng minh hình thức | Bảo đảm thuộc tính theo tiên đề, điều kiện trước và ngữ nghĩa mô hình | Có thể cần người hỗ trợ; sai tiền đề/mô hình làm kết luận mất hiệu lực |
| Bộ giải SMT/SAT | Chứng minh một số công thức thỏa/không thỏa | Cần bài toán được mã hóa đúng, lý thuyết và phạm vi được hỗ trợ |

Một công cụ **hữu ích** không nhất thiết giải được toàn bộ bài toán tổng quát. Nó có thể chủ động giới hạn phạm vi, chọn cách xấp xỉ bảo thủ hoặc công bố rõ kết quả chưa biết.

### 9.1. Soundness và completeness: từ này phải gắn với loại kết luận

Trong ngữ cảnh một bộ chứng minh tính dừng:

- **Sound đối với kết luận “DỪNG”**: mỗi khi công cụ khẳng định dừng, chương trình thực sự dừng theo các giả định.
- **Complete đối với trường hợp dừng**: mọi chương trình thực sự dừng trong phạm vi xét cuối cùng đều được công cụ xác nhận.

Với công cụ tìm lỗi, cách gọi **sound/complete** có thể được quy ước theo tập **hành vi lỗi** hoặc **tập kết luận công cụ trả ra**, nên cần đọc định nghĩa của công cụ trước khi diễn giải. Một bộ phân tích bảo thủ có thể cho nhiều **cảnh báo giả** vì nó xem xét cả các hành vi mà chương trình thực tế không thể đi tới, nhưng nhờ vậy không bỏ sót lỗi trong phạm vi mô hình nếu bảo đảm sound đã được thiết lập.

### 9.2. Vì sao thường cần đáp án thứ ba?

Một công cụ phân tích thực tế có thể trả:

~~~text
PROVED_TERMINATES   — Có chứng minh tính dừng theo điều kiện đã nêu.
PROVED_NONTERMINATES — Có chứng minh tính không dừng theo điều kiện đã nêu.
UNKNOWN             — Chưa chứng minh được một trong hai kết luận.
~~~

**UNKNOWN không phải là thất bại logic.** Nó thể hiện đúng giới hạn bằng chứng hiện có. Không được đổi UNKNOWN thành “không dừng” hoặc “an toàn” chỉ vì cần quyết định nhanh.

## 10. Chứng minh tính dừng cho những vòng lặp cụ thể

Một trong những công cụ quan trọng nhất là **biến giảm** (*ranking function*, hoặc biến thể vòng lặp).

Đối với vòng lặp:

1. Xác định một đại lượng nhận giá trị trong một tập **có thứ tự tốt** (*well-founded*), thường là số nguyên không âm.
2. Chứng minh đại lượng ấy **giảm nghiêm ngặt** sau mỗi bước lặp.
3. Chứng minh không thể giảm nghiêm ngặt vô hạn trong tập đó.
4. Kết hợp với tính đúng của điều kiện trước, bất biến và ngữ nghĩa của chương trình.

### 10.1. Vòng lặp giảm số nguyên không âm

~~~python
def steps_until_zero(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")

    steps = 0
    while n > 0:
        n -= 1
        steps += 1
    return steps
~~~

**Biến giảm:** \(\rho=n\). Khi vòng lặp còn chạy, n > 0. Mỗi lượt giảm n đúng 1, và n không âm; vậy vòng lặp có nhiều nhất n lượt ban đầu rồi dừng.

**Bất biến:** \(\text{steps} + n = n_0\), với \(n_0\) là giá trị đầu vào hợp lệ. Khi dừng, n = 0, suy ra \(\text{steps}=n_0\). Như vậy ta không chỉ chứng minh dừng, mà còn chứng minh giá trị kết quả.

### 10.2. Một phép đo không giảm không đủ chứng minh dừng

~~~python
def cycle() -> None:
    x = 0
    while True:
        x = 1 - x
~~~

Giá trị x cứ luân phiên 0 và 1. Nếu thử dùng “x nằm trong một tập hữu hạn” làm chứng minh dừng, ta sẽ thất bại: **trạng thái hữu hạn có thể lặp lại mãi**. Cần có điểm thoát, chứng minh biến giảm hoặc một lý do khác bảo đảm không thể chạy vô hạn.

### 10.3. Vòng lặp lồng nhau và biến giảm theo bộ

Với hai vòng lặp hữu hạn, đôi khi cần biến giảm là **một bộ giá trị** \((a,b)\) theo **thứ tự từ điển** thay vì một số đơn giản. Một bước có thể giảm a, đồng thời đặt lại b lớn hơn; hoặc giữ a và giảm b. Nếu mọi bước giảm nghiêm ngặt trong thứ tự có nền tảng tốt và các thành phần có chặn thích hợp, tính dừng có thể được chứng minh.

**Cẩn trọng:** không phải cứ “một giá trị nào đó giảm” là đủ. Giá trị ấy phải giảm theo một quan hệ không có chuỗi giảm vô hạn và phải tuân thủ mọi nhánh thực thi có thể xảy ra.

## 11. Miền hữu hạn và các bài toán có thể quyết định

Nếu một chương trình được mô hình hóa thành **máy trạng thái hữu hạn** với số trạng thái hữu hạn và quan hệ chuyển trạng thái có thể tính toán, ta có thể kiểm tra một số tính chất bằng cách khám phá đồ thị trạng thái.

Ví dụ, chương trình tất định có trạng thái thuộc tập \(\{0,1,2,3\}\):

~~~text
Trạng thái đầu: 0
0 → 1
1 → 2
2 → 3
3 → DỪNG
~~~

Thuật toán lần theo trạng thái sẽ thấy DỪNG. Nếu thay quy tắc `2 → 3` bằng `2 → 1`, trạng thái 1 xuất hiện lần thứ hai; với một **máy tất định, trạng thái đã bao gồm toàn bộ thông tin cần cho bước kế tiếp**, sự lặp này chứng minh đường chạy sẽ lặp vô hạn nếu chưa đi qua trạng thái dừng.

~~~mermaid
flowchart LR
    A["0"] --> B["1"]
    B --> C["2"]
    C --> D["3"]
    D --> E["DỪNG"]
~~~

### 11.1. Vì sao thuật toán kiểm tra dừng được trong mô hình hữu hạn?

Với N trạng thái, mỗi trạng thái có thể xác định hoàn toàn bước tiếp theo:

- Nếu gặp **trạng thái dừng**, kết luận DỪNG.
- Nếu gặp lại **một trạng thái đã thấy**, kết luận KHÔNG DỪNG cho đường chạy tất định đó.
- Nếu cả hai chưa xảy ra, tiếp tục đến trạng thái mới. Sau nhiều nhất N trạng thái khác nhau, bắt buộc gặp dừng hoặc lặp.

Với hệ **không tất định**, cần xác định câu hỏi là “có tồn tại đường đi tới dừng?”, “mọi đường chạy đều dừng?” hay “mọi đường chạy công bằng đều dừng?”. Các câu hỏi này khác nhau, dù đồ thị hữu hạn vẫn cho phép dùng những thuật toán đồ thị phù hợp để phân tích.

### 11.2. Hệ điều hành thật có bộ nhớ hữu hạn thì sao?

Trong một phần cứng vật lý với **giới hạn tài nguyên cố định**, tập trạng thái vật lý có thể là hữu hạn về nguyên tắc. Tuy nhiên:

- Mô hình chương trình tổng quát thường **không cố định một giới hạn bộ nhớ đủ nhỏ** hoặc một tập trạng thái hữu hạn dùng chung cho mọi đầu vào.
- Kiểm tra theo trạng thái vật lý của một thiết bị cụ thể có thể đòi hỏi số trạng thái khổng lồ và không có giá trị thực dụng.
- Tác động từ môi trường, mạng, thiết bị ngoại vi và cách mô hình hóa thời gian có thể khiến câu hỏi “dừng” khác đi.

Không nên dùng lập luận “máy thật hữu hạn” để phủ nhận kết quả về **mô hình tính toán tổng quát**, cũng không nên áp kết quả lý thuyết mà bỏ qua giới hạn hữu hạn của một hệ thống chuyên biệt.

## 12. Phân tích tĩnh và trừu tượng hóa

**Phân tích tĩnh** (*static analysis*) nghiên cứu chương trình mà không cần chạy mọi trường hợp đầu vào. Một kỹ thuật quan trọng là **trừu tượng hóa**: thay rất nhiều trạng thái cụ thể bằng những trạng thái tổng quát chứa thông tin cần cho thuộc tính muốn kiểm tra.

Ví dụ, thay vì theo dõi một số nguyên có vô hạn giá trị, bộ phân tích có thể dùng ba miền trừu tượng:

~~~text
NEGATIVE  (x < 0)
ZERO      (x = 0)
POSITIVE  (x > 0)
~~~

Với đoạn mã:

~~~python
if x > 0:
    y = x - 1
else:
    y = 0
~~~

Một bộ phân tích miền dấu có thể xác định **y không âm** nếu phân tích phép trừ và điều kiện thích hợp. Nhưng chỉ biết x dương không đủ để kết luận y dương: với x = 1 thì y = 0. Nếu miền trừu tượng quá thô, công cụ có thể phải trả một tập kết quả lớn hơn hành vi thực tế để giữ bảo đảm.

### 12.1. Cảnh báo giả và bỏ sót lỗi

Trong một phân tích **quá xấp xỉ** (*over-approximation*) sound của các trạng thái có thể đạt:

- Công cụ bao phủ mọi trạng thái thực sự có thể đạt theo mô hình.
- Có thể bao gồm thêm **trạng thái giả** không thể đạt.
- Nếu chứng minh được **không trạng thái nào trong tập xấp xỉ vi phạm điều kiện an toàn**, ta có cơ sở xác nhận an toàn trong mô hình.
- Nếu tìm thấy trạng thái vi phạm trong tập xấp xỉ, đó có thể là **cảnh báo thật hoặc cảnh báo giả**; cần kiểm tra tính khả đạt.

Với cách phân tích **thiếu xấp xỉ** (*under-approximation*), công cụ có thể tìm được đường chạy lỗi thật, nhưng thường không bao phủ đủ để kết luận không tồn tại lỗi.

### 12.2. Hợp đồng, tiền điều kiện và bất biến

Khi biết **miền dữ liệu đầu vào**, **kiểu dữ liệu** hoặc **bất biến**, việc phân tích trở nên mạnh hơn. Ví dụ:

~~~text
Tiền điều kiện: n là số nguyên, n >= 0.
Vòng lặp: while n > 0: n -= 1
Bất biến: n >= 0.
Biến giảm: n.
Kết luận: vòng lặp dừng theo tiền điều kiện.
~~~

Vì vậy xác định đặc tả chính xác quan trọng không kém thuật toán phân tích. Một chứng minh là kết luận **theo các giả định**, không phải giấy phép bỏ qua tính hợp lệ của giả định.

## 13. Kiểm thử, model checking và chứng minh hình thức

Ba nhóm kỹ thuật phục vụ các mục đích khác nhau:

### 13.1. Kiểm thử bằng thực thi

**Kiểm thử** chạy chương trình trên các đầu vào cụ thể rồi đối chiếu với kết quả mong đợi. Nó có thể phát hiện lỗi rõ ràng và cung cấp bằng chứng cụ thể.

~~~python
def bounded_sum(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    total = 0
    for k in range(n + 1):
        total += k
    return total

assert bounded_sum(0) == 0
assert bounded_sum(3) == 6
assert bounded_sum(10) == 55
~~~

Các `assert` là **ví dụ kiểm thử để người học chạy thử**, không phải bằng chứng rằng hàm dừng và đúng với **mọi** số nguyên không âm. Muốn chứng minh tổng quát, có thể dùng bất biến hoặc phép quy nạp.

### 13.2. Model checking trên mô hình hữu hạn

**Kiểm chứng mô hình** (*model checking*) biểu diễn hệ thống thành các trạng thái và chuyển trạng thái, rồi khám phá hoặc kiểm tra những thuộc tính như:

- Không có trạng thái “đã thanh toán và chưa ghi nhận” trong phạm vi mô hình.
- Từ trạng thái yêu cầu hợp lệ có đường đi tới trạng thái hoàn thành.
- Không có deadlock trong mô hình đã định nghĩa.
- Một thuộc tính an toàn hoặc sống (*safety/liveness*) có đúng dưới giả định về lập lịch hay không.

**An toàn** thường diễn đạt “điều xấu không xảy ra”; **tính sống** thường diễn đạt “điều tốt cuối cùng xảy ra”. Để kiểm chứng tính sống trong hệ thống có lập lịch không tất định, có thể cần **giả định công bằng** (*fairness*) và định nghĩa rõ đường chạy vô hạn.

### 13.3. Chứng minh hình thức

Với **bộ ba Hoare**:

\[
\{P\}\;C\;\{Q\},
\]

ta muốn lập luận rằng nếu tiền điều kiện P đúng, thì mọi lần chạy C **kết thúc bình thường** đều đạt hậu điều kiện Q. Đây là **tính đúng một phần**. Để chứng minh **tính đúng toàn phần**, cần bổ sung bằng chứng C kết thúc với mọi đầu vào thỏa P.

Không thể có một máy tổng quát tự động chứng minh đầy đủ mọi thuộc tính đúng của mọi chương trình, nhưng có nhiều hệ thống hỗ trợ người dùng viết hợp đồng, bất biến, định lý phụ và kiểm tra bằng chứng.

## 14. Tình huống ứng dụng: nền tảng chấm bài tự động

Hãy tưởng tượng một dịch vụ nhận mã nguồn của học viên, chạy bộ kiểm thử rồi trả điểm. Dịch vụ muốn:

1. Không để bài nộp chạy vô thời hạn.
2. Không để bài nộp dùng quá mức CPU/bộ nhớ.
3. Kiểm tra câu trả lời trên một bộ dữ liệu đại diện.
4. Thông báo lý do thất bại theo khả năng quan sát.

Một **chiến lược thực tế** là dùng tiến trình hoặc container cách ly, hạn mức thời gian/bộ nhớ, kiểm thử, kiểm tra tĩnh khi phù hợp và trạng thái kết quả tường minh.

~~~mermaid
flowchart TD
    A["Nhận bài nộp"] --> B["Kiểm tra định dạng và quyền"]
    B --> C["Chạy trong môi trường cách ly<br/>với giới hạn tài nguyên"]
    C --> D{"Quan sát kết quả"}
    D -- "Hoàn thành" --> E["Đối chiếu bài kiểm thử"]
    D -- "Timeout" --> F["Báo vượt giới hạn thời gian"]
    D -- "Lỗi runtime" --> G["Ghi nhận lỗi thực thi"]
    E --> H["Trả đánh giá có phạm vi rõ ràng"]
    F --> H
    G --> H
~~~

Trong thiết kế ấy:

- **Timeout** là công cụ quản lý tài nguyên và trải nghiệm; **không phải chứng minh không dừng**.
- **Bộ kiểm thử** có thể chứng minh một số kết quả sai bằng phản ví dụ; vượt qua mọi kiểm thử chỉ cho thấy **chưa phát hiện lỗi trong tập đã thử**.
- **Phân tích tĩnh** có thể tìm những mẫu lỗi hoặc khẳng định một số tính chất theo mô hình, nhưng phải công bố phạm vi.
- **Hệ điều hành** chịu trách nhiệm quản lý tiến trình, CPU, bộ nhớ và cơ chế cách ly; **mạng** có thể khiến tác vụ chờ phản hồi; **cơ sở dữ liệu** lưu trạng thái chấm bài và cần xử lý cập nhật nhất quán.

Không nên hiển thị nhãn **“vòng lặp vô hạn”** chỉ vì một bài nộp bị timeout. Thông báo phù hợp hơn là **“vượt giới hạn thời gian thực thi”**; có thể kèm gợi ý kiểm tra thuật toán, vòng lặp và dữ liệu đầu vào.

### 14.1. Phân biệt kết quả hệ thống và thuộc tính lý thuyết

| Trạng thái dịch vụ | Kết luận có thể phát biểu |
| --- | --- |
| Hoàn tất với đầu ra đúng trên bộ kiểm thử | Bài nộp vượt qua các ca thử đã chạy |
| Hoàn tất nhưng đầu ra sai | Có ít nhất một phản ví dụ đối với đặc tả đã kiểm tra |
| Chạm timeout | Không hoàn thành trong giới hạn thực tế |
| Bị dừng do thiếu bộ nhớ | Vượt giới hạn tài nguyên trên môi trường chạy |
| Phân tích tĩnh không chứng minh được | Chưa có kết luận trong phạm vi công cụ |
| Có chứng minh hình thức tính dừng | Dừng cho những đầu vào thỏa tiền điều kiện theo mô hình chứng minh |

Một quy trình đáng tin cậy cần giữ đúng **mức độ bảo đảm** của từng kết quả, đặc biệt nếu dùng chúng để quyết định cấp điểm, chặn phần mềm hoặc báo cáo bảo mật.

## 15. Sai lầm thường gặp khi hiểu bài toán dừng

| Nhận định sai | Vì sao sai? | Cách hiểu chính xác |
| --- | --- | --- |
| “Không ai biết chương trình nào có dừng không” | Nhiều chương trình đơn giản có thể chứng minh dừng | Không tồn tại **thuật toán quyết định đúng và luôn dừng cho mọi chương trình** |
| “Cứ chạy đủ lâu sẽ chứng minh không dừng” | Chưa dừng có thể chỉ là dừng rất muộn | Timeout cho biết vượt ngưỡng quan sát |
| “Bài toán dừng không thể giải vì máy quá yếu” | Chứng minh dùng mâu thuẫn logic, không dựa vào tốc độ | Đây là giới hạn về khả năng quyết định tổng quát |
| “Kiểm thử thành công trên 1.000 ca chứng minh không có vòng lặp vô hạn” | Còn nhiều đầu vào và đường chạy khác | Kiểm thử cung cấp bằng chứng trên các ca đã xét |
| “Công cụ phân tích cảnh báo tức chắc chắn có lỗi” | Phân tích bảo thủ có thể báo động giả | Xem loại bảo đảm và chứng cứ của công cụ |
| “Rice nói không thể kiểm tra bất kỳ điều gì về mã” | Thuộc tính cú pháp và lớp chương trình hạn chế vẫn quyết định được | Rice áp dụng cho thuộc tính ngữ nghĩa không tầm thường của hàm tính toán |
| “Nếu một chương trình chưa trả lời thì chắc chắn không dừng” | Có thể còn đang tính hoặc chờ I/O | Chỉ khẳng định điều được quan sát |
| “Máy trạng thái hữu hạn cũng chịu cùng giới hạn tổng quát” | Một mô hình hữu hạn cố định có thể được khám phá đầy đủ | Phân biệt mô hình hữu hạn với tính toán tổng quát |
| “Không thể phân tích mọi chương trình nên phân tích tĩnh vô ích” | Công cụ có thể đưa ra kết luận đúng trên nhiều trường hợp | Định nghĩa và dùng phạm vi bảo đảm phù hợp |

## 16. Bài tập vận dụng

### Bài 1 — Phân loại câu hỏi

Với mỗi yêu cầu, hãy cho biết đó là bài toán dừng trên một đầu vào, bài toán dừng trên mọi đầu vào hay một thuộc tính hành vi khác:

1. “Hàm xử lý chuỗi có kết thúc khi nhận chuỗi rỗng không?”
2. “Hàm xử lý chuỗi có kết thúc với mọi chuỗi UTF-8 hợp lệ không?”
3. “Chương trình có bao giờ in chuỗi SUCCESS không?”
4. “Hàm có chứa từ khóa while trong mã nguồn không?”

Giải thích yêu cầu nào có thể quyết định đơn giản bằng **phân tích cú pháp**, và vì sao không nên đồng nhất nó với tính dừng.

### Bài 2 — Diễn giải chứng minh phản chứng

Giả sử H luôn trả lời đúng về tính dừng của mọi cặp chương trình và đầu vào. Viết lại hai nhánh của D bằng lời. Tại sao khi chạy `D(⟨D⟩)`, cả dự đoán True và False của H đều dẫn đến mâu thuẫn?

### Bài 3 — Không nhầm timeout với vòng lặp vô hạn

Một học viên nộp thuật toán có vòng lặp chạy \(10^9\) lần rồi kết thúc. Hệ thống chấm giới hạn 2 giây và báo TIMEOUT. Kết luận nào được phép đưa ra? Làm thế nào để cải thiện thông báo mà không suy diễn vượt quá bằng chứng?

### Bài 4 — Biến giảm và bất biến

Cho:

~~~python
def reduce_by_two(n):
    while n > 0:
        n -= 2
    return n
~~~

Giả sử n là số nguyên. Hàm có dừng với mọi n không? Hãy chỉ ra một biến giảm không âm khi vòng lặp còn chạy và giải thích vì sao nó giảm. Đầu ra có nhất thiết bằng 0 không?

*Gợi ý đối chiếu:* Hàm dừng với mọi số nguyên n. Khi n > 0, lấy \(\rho=\lceil n/2\rceil\); sau mỗi lượt \(\rho\) giảm 1. Với n lẻ dương, kết quả cuối có thể là -1, nên “dừng” không đồng nghĩa “trả về 0”.

### Bài 5 — Trường hợp cụ thể và mọi đầu vào

Xét `countdown_if_positive` ở phần 6. Hãy xây dựng ba đầu vào, một đầu vào dừng ngay, một đầu vào dừng sau nhiều bước và một đầu vào không dừng. Nếu thêm tiền điều kiện “n là số nguyên không âm”, ta chứng minh được điều gì?

### Bài 6 — Quy giảm bài toán

Giả sử công cụ X luôn quyết định đúng “chương trình có in SUCCESS không?”. Hãy mô tả cách dùng X để quyết định bài toán dừng bất kỳ. Vì sao điều đó dẫn đến mâu thuẫn?

### Bài 7 — Miền hữu hạn

Cho một máy có các trạng thái A, B, C, D. Mỗi trạng thái có đúng một bước chuyển:

~~~text
A → B
B → C
C → B
D → DỪNG
~~~

Với trạng thái đầu A, máy có dừng không? Với trạng thái đầu D thì sao? Nêu vì sao việc gặp lại một trạng thái chứng minh vòng lặp trong **mô hình tất định với trạng thái đầy đủ**.

### Bài 8 — Phân tích một công cụ tĩnh

Một công cụ báo có khả năng chia cho 0 tại một dòng chương trình nhưng không cung cấp đầu vào tái hiện được. Hãy giải thích thế nào là cảnh báo giả, tại sao phân tích bảo thủ có thể sinh cảnh báo giả và cần kiểm tra gì trước khi khẳng định có lỗi thật.

### Bài 9 — Thiết kế hệ thống chấm bài

Hãy đề xuất các trạng thái thông báo của hệ thống khi bài nộp: hoàn thành đúng, hoàn thành sai, lỗi runtime, quá thời gian, thiếu bộ nhớ. Với mỗi trạng thái, nêu điều đã quan sát được và điều không nên kết luận về tính dừng tổng quát.

### Bài 10 — Phạm vi của định lý Rice

Phân biệt hai câu hỏi:

- “Mã nguồn có chứa từ khóa `return` không?”
- “Hàm do chương trình tính có trả về số 0 cho ít nhất một đầu vào không?”

Vì sao câu hỏi thứ nhất có thể quyết định bằng cách kiểm tra cú pháp, còn câu hỏi thứ hai là thuộc tính ngữ nghĩa không tầm thường trong mô hình tổng quát?

## 17. Checklist khi đánh giá một kết luận về chương trình

1. **Đối tượng kiểm tra là gì?** Một chương trình, một đầu vào hay mọi đầu vào?
2. **Khái niệm dừng được định nghĩa ra sao?** Trả kết quả, kết thúc bằng lỗi, hay có cả tác động môi trường?
3. **Mô hình thực thi nào được giả định?** Số nguyên không bị chặn, máy trạng thái hữu hạn, giới hạn bộ nhớ cố định hay tác vụ có I/O?
4. **Công cụ trả lời nhị phân hay cho phép UNKNOWN?** Có đảm bảo dừng và tính đúng không?
5. **Kết luận được quan sát hay chứng minh?** Một ca kiểm thử khác một chứng minh với mọi đầu vào.
6. **Nếu chứng minh dừng, biến giảm và tiền điều kiện là gì?** Có nhánh nào phá vỡ lập luận không?
7. **Nếu nhận cảnh báo, có phản ví dụ thực hay chỉ một khả năng do xấp xỉ?**
8. **Nếu giới hạn thời gian/tài nguyên, đã báo đúng “quá giới hạn” thay vì “không dừng” chưa?**
9. **Nếu dùng kiểm chứng hình thức, mô hình có phản ánh những hành vi cần quan tâm không?**
10. **Khi đưa vào hệ thống thật, trạng thái của hệ điều hành, mạng và cơ sở dữ liệu ảnh hưởng gì đến kết quả?**

## Ghi nhớ

- **Bài toán dừng** hỏi chương trình P có kết thúc khi nhận đầu vào x hay không. Không tồn tại thuật toán tổng quát **luôn dừng và luôn trả đúng** Có/Không cho mọi cặp \((P,x)\) trong mô hình tính toán tổng quát.
- **Chứng minh phản chứng** giả sử có H hoàn hảo, dựng D **làm ngược dự đoán** của H về chính D, rồi tạo mâu thuẫn ở `D(⟨D⟩)`.
- **Không thể quyết định** khác **khó tính toán** hoặc **vượt thời gian**. Timeout không chứng minh vòng lặp vô hạn.
- Có thể **nhận biết trường hợp dừng** bằng mô phỏng, nhưng thủ tục ấy được phép không kết thúc với trường hợp không dừng.
- **Nhiều thuộc tính ngữ nghĩa không tầm thường** của chương trình tổng quát cũng không thể quyết định, theo tinh thần của quy giảm và định lý Rice; thuộc tính cú pháp hoặc lớp chương trình hạn chế vẫn có thể phân tích được.
- Với chương trình cụ thể, **biến giảm, bất biến, đặc tả, kiểm thử, phân tích tĩnh và kiểm chứng hình thức** tạo ra bằng chứng hữu ích trong phạm vi điều kiện được nêu rõ.
- Trong hệ thống thực tế, cần phân biệt **kết quả tính toán**, **quan sát khi chạy**, **kết luận đã chứng minh** và **trạng thái chưa biết** để xử lý đúng tài nguyên, lỗi mạng và dữ liệu.

**Câu hỏi tự kiểm tra:** Nếu một công cụ khẳng định “mọi chương trình trên mọi đầu vào đều được tôi phân tích và kết luận chính xác là dừng hay chạy mãi”, bạn sẽ dùng ý tưởng nào để bác bỏ tuyên bố đó, và vì sao cùng lúc vẫn có thể tin dùng các công cụ phân tích tĩnh với phạm vi bảo đảm rõ ràng?
