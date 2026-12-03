# Bất biến vòng lặp: khởi tạo, duy trì và kết thúc

Khi đọc một vòng lặp, ta thường có thể mô tả chương trình đang làm gì ở từng lượt. Nhưng để chứng minh thuật toán đúng, cần một lập luận chặt chẽ hơn: điều gì luôn đúng trước mỗi lượt lặp, vì sao điều đó tiếp tục đúng sau khi thực hiện thân vòng lặp, và điều gì suy ra được khi vòng lặp dừng? **Bất biến vòng lặp** là công cụ giúp trả lời ba câu hỏi này.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, tính đúng đắn được nghiên cứu cùng với thời gian, bộ nhớ và khả năng mở rộng của thuật toán. Bất biến vòng lặp kết nối trực tiếp phần chứng minh tính đúng đắn với phân tích chương trình: ta diễn đạt chính xác trạng thái của thuật toán trong một vị từ, rồi dùng vị từ đó để suy ra kết quả sau khi vòng lặp kết thúc.

## 1. Bất biến vòng lặp là gì?

Bất biến vòng lặp là một mệnh đề về trạng thái chương trình luôn đúng tại một điểm xác định trong mỗi lần kiểm tra vòng lặp. Điểm thường chọn là **ngay trước khi kiểm tra điều kiện lặp** hoặc **ngay đầu thân vòng lặp**. Khi chọn điểm này, phải dùng cùng một quy ước trong toàn bộ chứng minh.

Ví dụ, khi tính tổng một mảng, ta có thể phát biểu: “Biến `total` đang chứa tổng của các phần tử đã xử lý”. Mệnh đề này mô tả mối quan hệ giữa trạng thái chương trình (`total`, chỉ số hiện tại) và dữ liệu đầu vào. Nó không phụ thuộc vào một giá trị cụ thể của mảng, mà đúng trong mọi lượt lặp nếu chương trình được thiết kế đúng.

Một bất biến hữu ích cần đủ mạnh để giúp suy ra yêu cầu đầu ra, nhưng cũng cần đủ đơn giản để chứng minh. Chỉ mô tả rằng chỉ số nằm trong giới hạn thường chưa đủ; ta còn cần mô tả dữ liệu đã xử lý có ý nghĩa gì.

## 2. Ba bước chứng minh bất biến

Một chứng minh chuẩn thường gồm ba bước: khởi tạo, duy trì và kết thúc.

### 2.1. Khởi tạo (initialization)

Chứng minh bất biến đúng trước lần lặp đầu tiên. Ta xét trạng thái ngay trước lần kiểm tra điều kiện đầu tiên, sau khi các lệnh khởi tạo đã chạy.

Nếu bất biến không đúng ở thời điểm này, nó không thể là cơ sở để lập luận rằng mọi lượt sau đều đúng. Vì vậy, cần kiểm tra rõ giá trị ban đầu của từng biến và ý nghĩa của vùng dữ liệu đã xử lý (có thể là vùng rỗng).

### 2.2. Duy trì (maintenance)

Giả sử bất biến đúng ở đầu một lượt lặp và điều kiện lặp cho phép thực hiện lượt đó. Chứng minh rằng sau khi chạy thân vòng lặp và cập nhật biến điều khiển, bất biến vẫn đúng ở đầu lượt tiếp theo.

Đây là bước quy nạp: trạng thái hiện tại thỏa mãn mệnh đề, các thao tác trong thân vòng lặp biến đổi trạng thái, và trạng thái mới tiếp tục thỏa mãn cùng mệnh đề. Cần dùng cả điều kiện lặp khi lập luận; không phải mọi trạng thái thỏa bất biến đều có thể đi vào thân vòng lặp.

### 2.3. Kết thúc (termination)

Khi vòng lặp dừng, kết hợp bất biến với việc điều kiện lặp không còn đúng để suy ra hậu điều kiện của bài toán. Đây là bước chuyển từ một mệnh đề về trạng thái trong quá trình chạy sang kết luận về kết quả cuối cùng.

Ba bước này chứng minh tính đúng đắn từng phần: nếu vòng lặp kết thúc, kết quả của nó thỏa mãn yêu cầu. Để chứng minh thuật toán luôn kết thúc, cần thêm một lập luận về tiến triển, thường dùng **biến thể vòng lặp** (loop variant). Bất biến và biến thể có vai trò khác nhau: bất biến nói điều gì luôn đúng; biến thể cho thấy vòng lặp không thể tiếp tục mãi.

## 3. Ví dụ đầy đủ: tính tổng các phần tử của mảng

Cho mảng số nguyên `A` có `n` phần tử. Cần trả về tổng tất cả phần tử, kể cả khi mảng rỗng. Ta dùng chỉ số `i` để xác định số phần tử đã xử lý và biến `total` để lưu tổng hiện tại.

```text
ARRAY-SUM(A)
    n = length(A)
    i = 0
    total = 0

    while i < n
        total = total + A[i]
        i = i + 1

    return total
```

Mã Python tương ứng:

```python
def array_sum(values):
    i = 0
    total = 0
    n = len(values)

    while i < n:
        total += values[i]
        i += 1

    return total
```

### 3.1. Xác định bất biến

Ta chọn điểm quan sát là đầu mỗi lần kiểm tra điều kiện `while`. Đặt `n = len(A)`. Bất biến được phát biểu như sau:

> Ở đầu mỗi lần kiểm tra điều kiện, `0 ≤ i ≤ n` và `total` bằng tổng các phần tử từ `A[0]` đến `A[i-1]`.

Viết bằng ký hiệu toán học:

\[
0 \le i \le n
\qquad\text{và}\qquad
total = \sum_{k=0}^{i-1} A[k].
\]

Khi `i = 0`, đoạn từ `A[0]` đến `A[i-1]` là đoạn rỗng. Theo quy ước tổng của đoạn rỗng bằng 0, biểu thức vẫn có nghĩa. Nhờ đó, bất biến có thể đúng ngay cả trước lượt lặp đầu tiên và khi mảng không có phần tử.

### 3.2. Khởi tạo

Trước lần kiểm tra đầu tiên, chương trình đã gán `i = 0` và `total = 0`. Vì `n` là độ dài mảng nên `n ≥ 0`, do đó `0 ≤ i ≤ n`.

Mặt khác, tổng của đoạn rỗng bằng 0, nên:

\[
total = 0 = \sum_{k=0}^{-1} A[k].
\]

Vậy bất biến đúng trước lần kiểm tra đầu tiên.

### 3.3. Duy trì

Giả sử bất biến đúng ở đầu một lần kiểm tra và điều kiện `i < n` đúng. Khi đó `i` là một chỉ số hợp lệ của mảng, nên `A[i]` tồn tại. Thân vòng lặp thực hiện:

```text
total = total + A[i]
i = i + 1
```

Gọi trạng thái cũ là `i` và `total`, trạng thái mới là `i'` và `total'`. Theo giả thiết quy nạp:

\[
total = \sum_{k=0}^{i-1} A[k].
\]

Sau khi cộng phần tử tại vị trí `i`:

\[
total' = total + A[i]
       = \sum_{k=0}^{i} A[k].
\]

Sau đó chương trình tăng chỉ số:

\[
i' = i + 1.
\]

Suy ra:

\[
total' = \sum_{k=0}^{i'-1} A[k].
\]

Do trước lượt này `i < n`, sau khi tăng ta có `i' ≤ n`; đồng thời `i' ≥ 0`. Cả hai phần của bất biến đều đúng ở đầu lần kiểm tra tiếp theo. Bất biến được duy trì.

### 3.4. Kết thúc

Vòng lặp dừng khi điều kiện `i < n` sai, tức là `i ≥ n`. Theo bất biến, ta cũng có `i ≤ n`. Kết hợp hai điều kiện:

\[
i = n.
\]

Thay `i = n` vào bất biến:

\[
total = \sum_{k=0}^{n-1} A[k].
\]

Đây chính là tổng của mọi phần tử trong mảng. Vì chương trình trả về `total`, kết quả đáp ứng yêu cầu bài toán. Nếu `n = 0`, vòng lặp không chạy; bất biến ban đầu đã cho `i = n = 0` và `total = 0`, nên trường hợp mảng rỗng cũng được xử lý đúng.

### 3.5. Chứng minh vòng lặp kết thúc

Bất biến chứng minh kết quả đúng nếu vòng lặp dừng. Ta còn cần chứng minh nó thực sự dừng. Chọn biến thể:

\[
V = n - i.
\]

Ở đầu mỗi lần kiểm tra, bất biến bảo đảm `i ≤ n`, nên `V ≥ 0`. Nếu thân vòng lặp được thực hiện thì `i < n`, do đó `V > 0`. Mỗi lượt tăng `i` lên 1, vì vậy `V` giảm đúng 1 đơn vị. Biến thể là số nguyên không âm và giảm nghiêm ngặt sau mỗi lượt; nó không thể giảm mãi. Cuối cùng `V = 0`, tương đương `i = n`, và vòng lặp dừng.

Ta đã chứng minh cả hai phần: thuật toán kết thúc và khi kết thúc thì trả về tổng đúng. Đây là chứng minh tính đúng đắn toàn phần.

## 4. Bất biến giúp chứng minh tìm kiếm tuyến tính

Bất biến cũng có thể mô tả những gì ta đã loại trừ trong quá trình tìm kiếm. Xét thuật toán tìm vị trí đầu tiên của `x` trong mảng `A`:

```text
LINEAR-SEARCH(A, x)
    n = length(A)
    i = 0

    while i < n and A[i] != x
        i = i + 1

    if i < n
        return i
    return NOT_FOUND
```

Chọn điểm quan sát ở đầu mỗi lần kiểm tra điều kiện. Một bất biến phù hợp là:

> `0 ≤ i ≤ n` và không có vị trí nào trong đoạn từ `0` đến `i-1` chứa `x`.

**Khởi tạo:** ban đầu `i = 0`; đoạn đã kiểm tra là rỗng nên không có phần tử nào trong đoạn đó bằng `x`. Bất biến đúng.

**Duy trì:** nếu thân vòng lặp chạy, điều kiện cho biết `i < n` và `A[i] != x`. Do bất biến, các vị trí trước `i` cũng không chứa `x`. Khi tăng `i` lên 1, toàn bộ đoạn từ `0` đến `i` cũ đều không chứa `x`; đó chính là đoạn đã kiểm tra ở trạng thái mới. Bất biến tiếp tục đúng.

**Kết thúc:** vòng lặp dừng khi `i < n` sai hoặc `A[i] != x` sai. Nếu `i < n`, phần tử tại `i` bằng `x`; theo bất biến, không có vị trí nào đứng trước nó bằng `x`, nên `i` là vị trí xuất hiện đầu tiên. Nếu `i = n`, bất biến cho biết mọi vị trí từ `0` đến `n-1` đều không chứa `x`, nên trả về `NOT_FOUND` là đúng.

Biến thể `n - i` cũng chứng minh vòng lặp kết thúc: mỗi lượt chỉ xảy ra khi `i < n` và làm `i` tăng 1. Ví dụ này cho thấy một bất biến tốt không chỉ theo dõi giá trị biến mà còn diễn đạt thông tin đã thu được về dữ liệu.

## 5. Cách tìm một bất biến phù hợp

Khi tự xây dựng chứng minh, có thể bắt đầu bằng cách nhìn vào kết quả mong muốn rồi hỏi: nếu vòng lặp đã xử lý một phần đầu vào, trạng thái hiện tại cần biểu diễn điều gì về phần đó?

Một số mẫu thường gặp:

| Dạng thuật toán | Ý tưởng bất biến có thể dùng |
|---|---|
| Tính tổng hoặc đếm | Biến tích lũy bằng tổng hoặc số lượng của phần đã xử lý. |
| Tìm kiếm | Mọi vị trí đã bỏ qua đều không chứa giá trị cần tìm. |
| Tìm giá trị lớn nhất | Biến cực đại hiện tại là giá trị lớn nhất trong phần đã duyệt. |
| Tìm kiếm nhị phân | Nếu giá trị cần tìm tồn tại, nó vẫn nằm trong đoạn tìm kiếm hiện tại. |
| Sắp xếp chèn | Phần tiền tố đã xử lý luôn được sắp xếp và chứa đúng các phần tử tương ứng của đầu vào. |

Sau khi viết một mệnh đề ứng viên, hãy kiểm tra lần lượt ba câu hỏi:

1. Mệnh đề có đúng ngay sau khởi tạo không?
2. Nếu mệnh đề đúng và điều kiện lặp cho phép chạy, thân vòng lặp có bảo toàn mệnh đề không?
3. Khi điều kiện lặp sai, mệnh đề có đủ thông tin để suy ra hậu điều kiện không?

Nếu câu trả lời ở bước cuối là không, bất biến có thể quá yếu. Hãy bổ sung thông tin cần thiết, chẳng hạn quan hệ giữa chỉ số và vùng dữ liệu đã xử lý. Nếu bước duy trì quá khó, có thể mệnh đề đang mô tả trạng thái không phù hợp với cách thân vòng lặp cập nhật dữ liệu.

## 6. Những lỗi thường gặp khi chứng minh

**Chỉ kiểm tra vài lần chạy.** Một số ví dụ đúng không chứng minh được bất biến đúng với mọi đầu vào. Cần lập luận tổng quát cho trạng thái ban đầu và một lượt bất kỳ.

**Nhầm bất biến với điều kiện lặp.** Điều kiện `i < n` quyết định vòng lặp có tiếp tục hay không. Bất biến mô tả quan hệ phải đúng ở mỗi lần kiểm tra. Hai mệnh đề có thể dùng chung biến nhưng có mục đích khác nhau.

**Bỏ qua quy ước về thời điểm quan sát.** Bất biến ở đầu lượt và bất biến ở cuối lượt có thể có dạng chỉ số khác nhau một đơn vị. Cần nêu rõ đang phát biểu trước hay sau thân vòng lặp và giữ nhất quán trong chứng minh.

**Dùng bất biến quá yếu.** Chẳng hạn, với bài toán tính tổng, `0 ≤ i ≤ n` không đủ để chứng minh `total` là tổng của mảng. Mệnh đề cần liên kết chỉ số với giá trị tích lũy.

**Cho rằng bất biến tự chứng minh vòng lặp kết thúc.** Một vòng lặp có thể duy trì bất biến mãi mãi. Muốn chứng minh kết thúc, hãy tìm biến thể có miền giá trị bị chặn dưới (hoặc trên) và thay đổi nghiêm ngặt theo mỗi lượt.

**Bỏ sót lối thoát khác.** Với vòng lặp có `break`, `return`, nhiều điều kiện dừng hoặc ngoại lệ, phải xét mọi đường thoát liên quan đến yêu cầu đúng đắn. Chứng minh chỉ dựa trên điều kiện `while` có thể chưa đủ.

## 7. Liên hệ với phân tích thời gian và bộ nhớ

Bất biến chủ yếu phục vụ chứng minh tính đúng đắn, nhưng cùng cách mô tả trạng thái còn giúp phân tích chi phí. Trong ví dụ tính tổng, chỉ số `i` tăng đúng một đơn vị mỗi lượt và chạy từ `0` đến `n`. Vì vậy có đúng `n` lượt lặp, mỗi lượt thực hiện số thao tác hằng số; thời gian là `Θ(n)`. Thuật toán chỉ dùng một số biến vô hướng ngoài mảng đầu vào, nên bộ nhớ phụ trợ là `Θ(1)`.

Với tìm kiếm tuyến tính, chỉ số cũng tăng tối đa `n` lần. Trường hợp xấu nhất cần kiểm tra đủ `n` phần tử nên thời gian là `Θ(n)`; trường hợp tốt nhất chỉ cần một lần kiểm tra, tương ứng `Θ(1)`. Bất biến giúp chứng minh các phần tử đã xét có tính chất gì, còn phép đếm lượt lặp giúp xác định chi phí.

Khi phân tích thuật toán phức tạp hơn, chẳng hạn sắp xếp chèn hoặc tìm kiếm nhị phân, bất biến có thể mô tả cấu trúc của phần dữ liệu đã hoàn tất hoặc vùng ứng viên còn lại. Từ đó, ta vừa chứng minh mỗi bước giữ được ý nghĩa thuật toán, vừa xác định được đại lượng thay đổi theo từng bước để phân tích thời gian.

## 8. Quy trình áp dụng khi đọc hoặc thiết kế vòng lặp

Khi gặp một vòng lặp cần chứng minh, hãy xác định trước hậu điều kiện mà bài toán yêu cầu. Sau đó chọn một điểm quan sát cố định và mô tả trạng thái tại điểm đó bằng một mệnh đề tổng quát. Kiểm tra khởi tạo bằng các giá trị ban đầu; kiểm tra duy trì bằng cách giả sử mệnh đề đúng ở một lượt bất kỳ rồi theo dõi từng phép cập nhật; cuối cùng kết hợp mệnh đề với điều kiện dừng để suy ra hậu điều kiện.

Nếu yêu cầu là chứng minh thuật toán luôn hoàn tất, hãy bổ sung biến thể và chứng minh nó luôn nằm trong miền có giới hạn, đồng thời giảm nghiêm ngặt sau mỗi lượt. Sau khi có chứng minh đúng đắn, phân tích số lượt lặp và lượng bộ nhớ phụ trợ để đánh giá hiệu quả.

Một chứng minh tốt không cần dùng ký hiệu phức tạp. Điều quan trọng là bất biến mô tả chính xác ý nghĩa của trạng thái, ba bước khởi tạo–duy trì–kết thúc được lập luận đầy đủ, và phần chứng minh kết thúc được xử lý riêng khi cần. Cách làm này biến trực giác “vòng lặp có vẻ đúng” thành một lập luận có thể kiểm tra và áp dụng cho nhiều thuật toán khác nhau.
