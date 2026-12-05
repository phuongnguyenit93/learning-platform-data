# Bất biến vòng lặp và chứng minh tính đúng

Trong module **Computer Science Mathematical Foundations**, bất biến vòng lặp là công cụ dùng để chứng minh một thuật toán lặp duy trì được những tính chất cần thiết trong suốt quá trình chạy. Thay vì chỉ thử một số đầu vào, ta mô tả một mệnh đề luôn đúng ở mỗi lần kiểm tra điều kiện vòng lặp, rồi chứng minh mệnh đề đó được thiết lập ban đầu, được bảo toàn sau mỗi lần lặp và đủ để suy ra kết quả khi vòng lặp kết thúc.

## 1. Bất biến vòng lặp là gì?

**Bất biến vòng lặp** (loop invariant) là một mệnh đề về trạng thái chương trình, được yêu cầu đúng tại một vị trí xác định trong vòng lặp, thường là ngay trước khi kiểm tra điều kiện hoặc ngay đầu thân vòng lặp.

Một bất biến tốt phải diễn đạt được mối quan hệ giữa:

- Dữ liệu đã được xử lý.
- Dữ liệu còn chưa được xử lý.
- Các biến trạng thái mà vòng lặp cập nhật.
- Kết quả cuối cùng mà thuật toán cần đạt.

Bất biến không có nghĩa mọi biến đều giữ nguyên giá trị. Các biến có thể thay đổi qua từng lần lặp; điều được giữ nguyên là **mệnh đề mô tả mối quan hệ giữa chúng**.

Ví dụ, khi tính tổng các số từ `1` đến `n`, biến `i` tăng dần và biến `sum` cũng thay đổi. Mệnh đề `sum = i(i + 1)/2` vẫn đúng ở đầu mỗi vòng lặp nếu ta cập nhật hai biến đúng cách.

## 2. Ba nghĩa vụ khi chứng minh bất biến

Với vòng lặp `while (B) { C }`, trong đó `B` là điều kiện lặp, `C` là thân vòng lặp và `I` là bất biến, ta thường chứng minh ba điều:

1. **Khởi tạo (initialization):** bất biến đúng trước lần kiểm tra đầu tiên.
2. **Duy trì (maintenance):** nếu bất biến đúng và điều kiện lặp đúng, sau khi thực hiện thân vòng lặp thì bất biến vẫn đúng.
3. **Suy ra hậu điều kiện khi thoát (exit condition):** khi vòng lặp dừng, bất biến kết hợp với điều kiện dừng đủ để suy ra hậu điều kiện mong muốn.

Có thể biểu diễn hai nghĩa vụ đầu bằng:

```text
P ⇒ I
(I ∧ B) ⇒ I_sau
```

Ở đây `P` là tiền điều kiện ban đầu và `I_sau` là cùng mệnh đề bất biến được đánh giá trên trạng thái sau khi chạy thân vòng lặp. Nghĩa vụ cuối là:

```text
I ∧ ¬B ⇒ Q
```

Trong đó `Q` là hậu điều kiện cần chứng minh. Ba phần này trả lời ba câu hỏi khác nhau: bất biến bắt đầu đúng chưa, có tiếp tục đúng không, và khi dừng thì nó cho ta kết luận gì.

### 2.1. Khởi tạo

Ta kiểm tra trạng thái ngay trước lần lặp đầu tiên. Nếu bất biến không đúng ở đó, nó không thể dùng làm cơ sở cho lập luận về các vòng tiếp theo.

Ví dụ, nếu khởi tạo `i = 0` và `sum = 0`, bất biến `sum = i(i + 1)/2` đúng vì cả hai vế đều bằng `0`.

### 2.2. Duy trì

Ta giả sử bất biến đúng ở đầu một vòng lặp và giả sử điều kiện `B` cho phép thân vòng lặp chạy. Từ các cập nhật trong thân vòng lặp, ta phải suy ra bất biến đúng ở đầu lần kiểm tra tiếp theo.

Đây là bước quan trọng nhất để phát hiện cập nhật sai. Nếu một nhánh của thân vòng lặp có thể phá vỡ bất biến, chứng minh duy trì chưa hoàn tất.

### 2.3. Suy ra hậu điều kiện khi thoát

Khi vòng lặp kết thúc bình thường, điều kiện lặp `B` sai. Ta kết hợp `I` với `¬B` để suy ra `Q`. Bất biến quá yếu có thể không đủ để chứng minh hậu điều kiện, dù nó được duy trì đúng.

Ví dụ, chỉ biết `0 ≤ i ≤ n` và vòng lặp kết thúc với `i = n` chưa đủ để kết luận tổng được tính đúng. Ta cần thêm phần quan hệ `sum = i(i + 1)/2` trong bất biến.

## 3. Liên hệ với bộ ba Hoare

Trong logic chương trình, một đoạn lệnh thường được mô tả bằng **bộ ba Hoare**:

```text
{P} C {Q}
```

Ý nghĩa: nếu tiền điều kiện `P` đúng trước khi chạy đoạn lệnh `C`, và `C` kết thúc, thì hậu điều kiện `Q` đúng sau khi chạy.

Với vòng lặp, quy tắc bất biến có thể viết ở dạng:

```text
{I ∧ B} C {I}
-------------------------
{I} while B do C {I ∧ ¬B}
```

Đường kẻ biểu thị suy luận từ nghĩa vụ duy trì ở phía trên. Quy tắc này chứng minh tính đúng từng phần (partial correctness): nếu vòng lặp kết thúc thì hậu điều kiện được bảo đảm. Để chứng minh chương trình đúng hoàn toàn, ta còn phải chứng minh vòng lặp chắc chắn kết thúc.

Nếu chương trình có tiền điều kiện `P` thay vì bắt đầu trực tiếp với `I`, ta cần chứng minh `P ⇒ I` trước khi áp dụng quy tắc vòng lặp.

## 4. Ví dụ đầy đủ: tính tổng từ 1 đến n

Xét thuật toán tính:

```text
sum = 1 + 2 + ... + n
```

Giả sử `n` là số nguyên và `n ≥ 0`. Ta dùng vòng lặp:

```text
i = 0
sum = 0

while i < n:
    i = i + 1
    sum = sum + i
```

Ta muốn chứng minh sau khi vòng lặp kết thúc:

```text
sum = n(n + 1) / 2
```

### Chọn bất biến

Ở đầu mỗi lần kiểm tra điều kiện, chọn bất biến:

```text
I: 0 ≤ i ≤ n  và  sum = i(i + 1) / 2
```

Ý nghĩa: `sum` chính là tổng các số từ `1` đến `i`; các số từ `i + 1` đến `n` vẫn chưa được cộng.

### Khởi tạo

Ban đầu `i = 0` và `sum = 0`. Vì `n ≥ 0`, ta có `0 ≤ i ≤ n`. Đồng thời:

```text
i(i + 1) / 2 = 0(0 + 1) / 2 = 0 = sum
```

Vậy bất biến đúng trước lần lặp đầu tiên.

### Duy trì

Giả sử bất biến đúng ở đầu một lần lặp và điều kiện `i < n` đúng. Sau hai lệnh trong thân vòng lặp, đặt trạng thái mới là `i'` và `sum'`:

```text
i' = i + 1
sum' = sum + i'
```

Theo giả thiết bất biến:

```text
sum' = i(i + 1) / 2 + (i + 1)
     = (i + 1)(i + 2) / 2
     = i'(i' + 1) / 2
```

Do `i < n`, nên `i' = i + 1 ≤ n`; đồng thời `i' ≥ 0`. Vì vậy `0 ≤ i' ≤ n` và quan hệ về `sum'` vẫn đúng. Bất biến được duy trì.

### Kết thúc và suy ra kết quả

Khi vòng lặp kết thúc, điều kiện `i < n` sai, nên `i ≥ n`. Bất biến cho ta `i ≤ n`. Kết hợp hai điều kiện:

```text
i = n
```

Thay vào phần còn lại của bất biến:

```text
sum = i(i + 1) / 2
    = n(n + 1) / 2
```

Đây chính là hậu điều kiện cần chứng minh.

### Chứng minh vòng lặp kết thúc

Đặt biến giảm (loop variant):

```text
V = n - i
```

Khi vòng lặp còn chạy, `i < n` nên `V` là số nguyên không âm. Mỗi lần lặp, `i` tăng thêm `1`, vì vậy `V` giảm đi đúng `1`. Không thể giảm một số nguyên không âm mãi mãi; do đó vòng lặp phải kết thúc.

Ta đã chứng minh cả tính đúng từng phần lẫn việc kết thúc, nên thuật toán tính tổng đúng với mọi số nguyên `n ≥ 0` trong mô hình số học không tràn.

## 5. Ví dụ tìm kiếm nhị phân

Tìm kiếm nhị phân dùng trên mảng đã được sắp xếp tăng không giảm. Thuật toán duy trì một đoạn nửa mở `[low, high)` có thể chứa giá trị cần tìm `x`.

```text
binarySearch(A, x):
    low = 0
    high = length(A)

    while low < high:
        mid = low + (high - low) // 2

        if A[mid] < x:
            low = mid + 1
        else if A[mid] > x:
            high = mid
        else:
            return mid

    return -1
```

Giả sử `A` được sắp xếp tăng không giảm. Bất biến tại đầu mỗi lần kiểm tra là:

```text
0 ≤ low ≤ high ≤ length(A)
Nếu x xuất hiện trong A tại chỉ số j, thì low ≤ j < high.
```

**Khởi tạo:** `low = 0` và `high = length(A)`, nên đoạn `[low, high)` chứa mọi chỉ số hợp lệ. Bất biến đúng.

**Duy trì:** đặt `mid` nằm trong đoạn đang xét.

- Nếu `A[mid] < x`, do mảng đã sắp xếp, mọi phần tử tại chỉ số `j ≤ mid` đều nhỏ hơn `x`. Nếu có vị trí chứa `x`, vị trí đó phải lớn hơn `mid`; cập nhật `low = mid + 1` vẫn giữ vị trí đó trong đoạn mới.
- Nếu `A[mid] > x`, mọi phần tử tại chỉ số `j ≥ mid` đều lớn hơn `x`. Nếu có vị trí chứa `x`, vị trí đó phải nhỏ hơn `mid`; cập nhật `high = mid` vẫn giữ vị trí đó trong đoạn mới.
- Nếu `A[mid] = x`, thuật toán trả về `mid`, đây là một chỉ số chứa giá trị cần tìm.

Vì vậy, mỗi nhánh không trả về đều duy trì bất biến.

**Kết thúc:** vòng lặp dừng khi `low < high` sai, tức `low = high`. Đoạn `[low, high)` rỗng. Theo bất biến, nếu `x` xuất hiện thì phải có một chỉ số nằm trong đoạn rỗng này, điều không thể xảy ra. Do đó `x` không có trong mảng và trả về `-1` là đúng.

**Biến giảm:** chọn `V = high - low`. Khi vòng lặp chạy, `V` là số nguyên dương. Nếu nhánh thứ nhất chạy, `low` tăng; nếu nhánh thứ hai chạy, `high` giảm. Trong cả hai trường hợp, độ dài đoạn giảm nghiêm ngặt và vẫn không âm. Vì vậy vòng lặp kết thúc.

Ví dụ này cho thấy bất biến không nhất thiết là một công thức số học. Nó có thể mô tả một vùng tìm kiếm còn chứa mọi ứng viên có thể là đáp án.

## 6. Thiết kế một bất biến tốt

Chọn bất biến thường là phần khó nhất. Một cách tiếp cận thực tế là nhìn vào hậu điều kiện và hỏi: “Sau `k` lần lặp, thông tin nào cần đúng để khi xử lý xong phần còn lại, ta có thể suy ra kết quả?”

Một bất biến hữu ích thường có các đặc điểm:

- **Đúng từ đầu:** phù hợp với cách khởi tạo biến.
- **Đủ mạnh:** kết hợp với điều kiện dừng suy ra được hậu điều kiện.
- **Được duy trì:** mọi nhánh cập nhật đều giữ được mệnh đề.
- **Đủ tổng quát:** đúng ở mọi lần kiểm tra, không chỉ ở trạng thái cuối.
- **Có thể diễn đạt rõ:** dùng các biến trạng thái và dữ liệu đầu vào đã xác định.

Ví dụ, với vòng lặp tính tổng, chỉ dùng `0 ≤ i ≤ n` là chưa đủ mạnh để chứng minh giá trị `sum`. Thêm quan hệ `sum = i(i + 1)/2` làm bất biến đủ để suy ra kết quả.

Với thuật toán xử lý mảng, một khuôn mẫu thường gặp là chia mảng thành phần đã xử lý và phần chưa xử lý. Bất biến mô tả tính chất của phần đã xử lý, chẳng hạn “mọi phần tử bên trái chỉ số `i` đã được duyệt và `maxSoFar` là giá trị lớn nhất trong phần đó”.

## 7. Tính đúng từng phần và tính đúng hoàn toàn

Cần phân biệt hai khái niệm:

| Khái niệm | Điều được bảo đảm |
|---|---|
| Đúng từng phần (partial correctness) | Nếu chương trình kết thúc thì kết quả thỏa hậu điều kiện |
| Đúng hoàn toàn (total correctness) | Chương trình kết thúc và kết quả thỏa hậu điều kiện |

Bất biến vòng lặp cùng ba nghĩa vụ khởi tạo, duy trì và suy ra hậu điều kiện khi thoát chứng minh tính đúng từng phần. Chúng không tự chứng minh vòng lặp sẽ dừng.

Để chứng minh kết thúc, thường dùng **biến giảm** (variant): một đại lượng thỏa mãn:

1. Có giá trị trong một tập có thứ tự tốt, thường là số nguyên không âm.
2. Mỗi lần lặp đều giảm nghiêm ngặt.
3. Không thể giảm vô hạn trong tập đó.

Ví dụ ở vòng lặp tính tổng, `n - i` là biến giảm. Ở tìm kiếm nhị phân, `high - low` là biến giảm. Nếu không chứng minh được đại lượng giảm và bị chặn dưới, ta chưa chứng minh được vòng lặp kết thúc.

## 8. Những lỗi thường gặp

1. **Nhầm bất biến với biến không đổi:** biến có thể thay đổi; quan hệ được mô tả mới là thứ phải giữ đúng.
2. **Chỉ kiểm tra trạng thái cuối:** bất biến cần đúng ở đầu mọi lần lặp, không chỉ ngay trước khi thoát.
3. **Bỏ qua khởi tạo:** nếu bất biến sai trước lần lặp đầu, lập luận duy trì không thể bắt đầu.
4. **Chứng minh duy trì thiếu một nhánh:** mọi nhánh có thể thực thi của thân vòng lặp đều phải giữ bất biến.
5. **Bất biến quá yếu:** nó được duy trì nhưng không kết hợp với điều kiện dừng để suy ra hậu điều kiện.
6. **Bất biến quá mạnh:** mệnh đề không đúng ngay từ trạng thái ban đầu hoặc bị phá vỡ bởi cập nhật hợp lệ.
7. **Cho rằng vòng lặp chắc chắn dừng:** đúng từng phần không đồng nghĩa đúng hoàn toàn; cần biến giảm hoặc lập luận kết thúc riêng.
8. **Dùng điều kiện dừng một mình:** phải kết hợp `¬B` với bất biến để suy ra kết quả.
9. **Bỏ qua giả thiết đầu vào:** ví dụ tìm kiếm nhị phân cần mảng đã sắp xếp; nếu thiếu giả thiết đó, bước loại bỏ nửa đoạn không hợp lệ.

## 9. Quy trình chứng minh một vòng lặp

Với một vòng lặp cụ thể, có thể dùng trình tự sau:

1. Viết tiền điều kiện `P` và hậu điều kiện `Q`.
2. Xác định vị trí bất biến được đánh giá, thường là đầu mỗi lần kiểm tra điều kiện.
3. Đề xuất mệnh đề `I` mô tả phần đã xử lý và phần chưa xử lý.
4. Chứng minh `P ⇒ I` để xác nhận khởi tạo.
5. Giả sử `I ∧ B`, phân tích từng nhánh của thân vòng lặp và chứng minh `I` vẫn đúng sau cập nhật.
6. Chứng minh `I ∧ ¬B ⇒ Q`.
7. Nếu cần tính đúng hoàn toàn, chọn biến giảm và chứng minh nó giảm nghiêm ngặt, luôn nằm trong miền không thể giảm vô hạn.

Trong bài làm, nên ghi rõ trạng thái trước vòng lặp, trạng thái sau một lần lặp và cách mỗi biến thay đổi. Điều này giúp tránh nhầm lẫn giữa giá trị cũ và giá trị mới.

## 10. Tự kiểm tra

1. Bất biến vòng lặp cần đúng tại thời điểm nào? Đáp án: tại vị trí đã chọn, thường là đầu mỗi lần kiểm tra điều kiện vòng lặp.
2. Ba nghĩa vụ cơ bản khi chứng minh bất biến là gì? Đáp án: khởi tạo, duy trì và dùng bất biến cùng điều kiện dừng để suy ra hậu điều kiện.
3. Vì sao bất biến `0 ≤ i ≤ n` chưa đủ để chứng minh vòng lặp tính tổng đúng? Vì nó không mô tả quan hệ giữa `sum` và các số đã cộng.
4. Trong vòng lặp tính tổng ở trên, bất biến nào mô tả kết quả tạm thời? Đáp án: `sum = i(i + 1)/2` cùng điều kiện `0 ≤ i ≤ n`.
5. Tính đúng từng phần khác tính đúng hoàn toàn ở điểm nào? Tính đúng hoàn toàn còn yêu cầu chứng minh chương trình kết thúc.
6. Với tìm kiếm nhị phân, vì sao cần giả thiết mảng đã sắp xếp? Vì chỉ nhờ thứ tự đó ta mới loại bỏ được một nửa đoạn mà vẫn giữ mọi vị trí có thể chứa `x`.
7. Biến giảm `high - low` cho biết điều gì? Đáp án: độ dài đoạn tìm kiếm giảm nghiêm ngặt sau mỗi vòng lặp chưa trả về.

Bất biến vòng lặp giúp biến trực giác “thuật toán vẫn đang làm đúng” thành một mệnh đề có thể chứng minh. Khi chọn được bất biến phù hợp và hoàn thành các nghĩa vụ khởi tạo, duy trì, suy ra hậu điều kiện khi thoát, cùng lập luận dừng khi cần, ta có cơ sở chặt chẽ để xác nhận tính đúng của vòng lặp.
