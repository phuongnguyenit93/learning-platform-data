# Hoán vị, chỉnh hợp và tổ hợp

Ba bài toán “sắp xếp mọi phần tử”, “chọn một số phần tử rồi xếp vào các vị trí” và “chọn một nhóm” nhìn khá giống nhau nhưng có số kết quả khác nhau. Khác biệt nằm ở việc có lấy hết phần tử hay không, thứ tự hoặc vai trò có được phân biệt hay không và một phần tử có được dùng lại hay không.

Hoán vị, chỉnh hợp và tổ hợp là ba mô hình cơ bản để đếm những kết quả đó. Trong khoa học máy tính, chúng xuất hiện khi đếm thứ tự thực hiện tác vụ, gán người vào vai trò, chọn bộ dữ liệu kiểm thử và đánh giá quy mô của các thuật toán liệt kê.

## 1. Xác định đối tượng trước khi chọn công thức

Giả sử có `n` phần tử **phân biệt**. Trong các công thức cơ bản của bài, mỗi phần tử được dùng nhiều nhất một lần.

Trước khi tính, trả lời:

1. Có lấy tất cả `n` phần tử hay chỉ lấy `k` phần tử?
2. Đổi chỗ các phần tử có tạo kết quả mới không?
3. Các vị trí hoặc vai trò có được gắn nhãn riêng không?
4. Có cho phép dùng lại cùng một phần tử không?

Câu hỏi về thứ tự là câu hỏi về **ý nghĩa của kết quả**, không chỉ về cách viết nó ra giấy.

Ví dụ, nhóm \(\{\text{An},\text{Bình}\}\) không đổi nếu viết tên Bình trước An. Nhưng cặp “trưởng nhóm là An, người dự phòng là Bình” khác cặp có hai vai trò đảo lại.

## 2. Giai thừa và quy tắc nhân

Với số nguyên \(n\ge1\):

\[
n!=n(n-1)\cdots2\cdot1,
\]

và quy ước:

\[
0!=1.
\]

Khi xếp các phần tử phân biệt vào các vị trí không lặp, số lựa chọn giảm dần:

- Vị trí thứ nhất: `n` lựa chọn.
- Vị trí thứ hai: `n - 1` lựa chọn.
- Vị trí thứ ba: `n - 2` lựa chọn.

Quy tắc nhân cho tổng số kết quả bằng tích số lựa chọn ở từng bước, vì mỗi chuỗi lựa chọn xác định một kết quả và mỗi kết quả có đúng một chuỗi lựa chọn tương ứng.

Đây là cơ sở của công thức hoán vị và chỉnh hợp.

## 3. Hoán vị: xếp toàn bộ n phần tử

Một **hoán vị** của `n` phần tử phân biệt là một cách sắp xếp toàn bộ chúng theo một thứ tự tuyến tính.

Số hoán vị:

\[
\boxed{P_n=n!}.
\]

### Ví dụ

Có `3` tác vụ phân biệt `A`, `B`, `C`. Các thứ tự thực hiện là:

```text
ABC, ACB, BAC, BCA, CAB, CBA
```

Có:

\[
3!=6
\]

hoán vị.

Với `5` tác vụ, số thứ tự là:

\[
5!=120.
\]

### Vì sao 0! = 1 phù hợp với đếm?

Có đúng một cách sắp xếp tập rỗng: không đặt phần tử nào, tức thứ tự rỗng. Vì vậy số hoán vị của `0` phần tử là `1`, không phải `0`.

Quy ước này cũng làm các công thức ở trường hợp biên hoạt động nhất quán.

## 4. Chỉnh hợp: chọn k phần tử và phân biệt thứ tự

Một **chỉnh hợp chập k của n phần tử** là một dãy có thứ tự gồm `k` phần tử khác nhau được lấy từ `n` phần tử phân biệt.

Với \(0\le k\le n\):

\[
\boxed{
A_n^k=n(n-1)\cdots(n-k+1)=\frac{n!}{(n-k)!}
}.
\]

Ký hiệu quốc tế thường gặp là \(P(n,k)\) hoặc \({}_nP_k\). Cần xem quy ước của tài liệu vì ký hiệu `P` có thể được dùng theo những cách khác nhau.

### Ví dụ: gán hai vai trò

Có `5` người, cần chọn một trưởng nhóm và một người dự phòng, hai vai trò do hai người khác nhau đảm nhiệm.

- Trưởng nhóm: `5` lựa chọn.
- Người dự phòng: còn `4` lựa chọn.

Số cách:

\[
A_5^2=5\cdot4=20.
\]

Đổi hai người cho nhau tạo một phân công khác, nên phải phân biệt vai trò. Dù không có yêu cầu “xếp thành hàng”, bài toán vẫn là chọn có thứ tự theo hai vị trí được gắn nhãn.

### Hoán vị là trường hợp riêng

Khi \(k=n\):

\[
A_n^n=\frac{n!}{0!}=n!.
\]

Chọn toàn bộ rồi phân biệt thứ tự chính là hoán vị.

## 5. Tổ hợp: chọn k phần tử, không phân biệt thứ tự

Một **tổ hợp chập k của n phần tử** là một tập con gồm đúng `k` phần tử của tập `n` phần tử phân biệt.

Với \(0\le k\le n\):

\[
\boxed{
C_n^k=\binom nk=\frac{n!}{k!(n-k)!}
}.
\]

Đây là số nhóm khác nhau, không phải số thứ tự viết thành viên của từng nhóm.

### Ví dụ: chọn một nhóm hai người

Từ `5` người, chọn `2` người cùng tham gia một công việc, không phân vai:

\[
\binom52=\frac{5\cdot4}{2}=10.
\]

Nếu chọn An rồi Bình hay Bình rồi An đều tạo cùng một nhóm, không được tính thành hai kết quả.

## 6. Vì sao tổ hợp bằng chỉnh hợp chia k!?

Xét mỗi nhóm `k` phần tử khác nhau. Nhóm đó có đúng:

\[
k!
\]

thứ tự tuyến tính.

Do đó tập các chỉnh hợp có thể được chia thành những lớp: hai chỉnh hợp thuộc cùng lớp nếu chúng chứa cùng một nhóm phần tử. Mỗi lớp có đúng `k!` phần tử.

Vì các lớp rời nhau và bao phủ mọi chỉnh hợp:

\[
A_n^k=k!\binom nk.
\]

Suy ra:

\[
\binom nk=\frac{A_n^k}{k!}.
\]

### Ví dụ với 5 phần tử, chọn 3

Số chỉnh hợp là:

\[
A_5^3=5\cdot4\cdot3=60.
\]

Mỗi nhóm `3` phần tử có:

\[
3!=6
\]

thứ tự, nên số nhóm là:

\[
\binom53=60/6=10.
\]

### Không chia tùy ý khi số lần đếm không đều

Việc chia cho `k!` đúng vì **mỗi** nhóm được đếm đúng cùng một số lần. Nếu quy trình đếm ban đầu tạo số bản biểu diễn khác nhau cho các đối tượng khác nhau, chia cho một hằng số chung có thể sai.

Khi muốn loại đếm trùng bằng phép chia, hãy chỉ rõ:

- Một đối tượng cuối cùng được biểu diễn bằng những kết quả trung gian nào?
- Có đúng cùng một số biểu diễn cho mọi đối tượng không?

## 7. Bảng lựa chọn nhanh

Với `n` phần tử phân biệt, không dùng lại phần tử:

| Yêu cầu | Đối tượng kết quả | Số cách |
|---|---|---|
| Xếp toàn bộ `n` phần tử | Dãy chứa tất cả phần tử | \(n!\) |
| Chọn `k` phần tử vào `k` vị trí phân biệt | Dãy dài `k`, không lặp | \(n!/(n-k)!\) |
| Chọn nhóm `k` phần tử | Tập con kích thước `k` | \(n!/[k!(n-k)!]\) |

Ví dụ, có `8` ứng viên:

| Công việc | Công thức | Kết quả |
|---|---|---:|
| Chọn một nhóm `3` người không phân vai | \(\binom83\) | 56 |
| Chọn trưởng nhóm, phó nhóm và thư ký khác nhau | \(A_8^3\) | 336 |
| Xếp cả `8` người thành hàng | \(8!\) | 40 320 |

Đề bài chỉ thay đổi ý nghĩa của kết quả, nhưng số cách có thể thay đổi rất nhiều.

## 8. Trường hợp biên và miền hợp lệ

### Không chọn phần tử nào

Với \(n\ge0\):

\[
A_n^0=1,
\qquad \binom n0=1.
\]

Có đúng một dãy rỗng và đúng một tập con rỗng.

### Chọn toàn bộ

\[
A_n^n=n!,
\qquad \binom nn=1.
\]

Có nhiều thứ tự của toàn bộ phần tử, nhưng chỉ một nhóm chứa tất cả chúng.

### Chọn nhiều hơn số phần tử sẵn có

Nếu không cho phép lặp và \(k>n\), không có kết quả nào. Trong đếm tổ hợp, thường đặt:

\[
\binom nk=0\qquad(k>n),
\]

với \(n,k\) không âm. Số chỉnh hợp không lặp trong trường hợp đó cũng bằng `0`.

Không được thay trực tiếp \(k>n\) vào công thức giai thừa có \((n-k)!\), vì giai thừa của số nguyên âm không được định nghĩa trong mô hình này.

Chỉ số âm thường là đầu vào không hợp lệ của bài toán đếm đang xét, trừ khi tài liệu đã công bố một quy ước mở rộng riêng.

## 9. Khi có lặp, mô hình thay đổi

Các công thức cơ bản ở trên giả sử không dùng lại phần tử. Cần tách hai kiểu “lặp” khác nhau.

### Chọn có thứ tự, cho phép dùng lại

Nếu mỗi trong `k` vị trí có thể chọn bất kỳ một trong `n` ký hiệu, độc lập với các vị trí trước, số chuỗi là:

\[
n^k
\]

với \(n\ge1\). Ví dụ, mã gồm `4` chữ số, cho phép chữ số đầu là `0` và cho phép lặp, có:

\[
10^4
\]

chuỗi.

Nếu không cho phép lặp chữ số, số chuỗi sẽ là:

\[
A_{10}^4=10\cdot9\cdot8\cdot7.
\]

### Sắp xếp một tập phần tử có các bản sao không phân biệt

Giả sử có `n` ký tự, trong đó các loại ký tự có số lần xuất hiện \(m_1,\ldots,m_s\), với:

\[
m_1+\cdots+m_s=n.
\]

Nếu các bản sao cùng loại không phân biệt, số chuỗi khác nhau là:

\[
\frac{n!}{m_1!\cdots m_s!}.
\]

Ví dụ, sắp xếp các ký tự `A`, `A`, `B` cho đúng ba chuỗi:

```text
AAB, ABA, BAA
```

Số lượng:

\[
\frac{3!}{2!1!}=3.
\]

Không được dùng `3! = 6` vì đổi hai bản sao `A` cho nhau không tạo chuỗi mới.

Đây là bài toán khác với chọn một tập con từ các đối tượng phân biệt. Nếu các phần tử có cùng giá trị hiển thị nhưng có danh tính riêng, cần quyết định mục tiêu đang đếm danh tính hay chuỗi giá trị.

## 10. Một số đẳng thức tổ hợp có ý nghĩa đếm

### Tính đối xứng

\[
\boxed{\binom nk=\binom n{n-k}}.
\]

Mỗi cách chọn `k` phần tử tương ứng duy nhất với tập `n - k` phần tử bị bỏ lại. Chọn nhóm và chọn phần bù là hai cách mô tả cùng một quyết định.

Tính chất này cũng giúp tính nhanh hơn khi `k` gần `n`: thay `k` bằng \(\min(k,n-k)\).

### Công thức Pascal

Với \(1\le k\le n-1\):

\[
\boxed{\binom nk=\binom{n-1}{k-1}+\binom{n-1}{k}}.
\]

Chọn một phần tử đặc biệt `x`. Mọi nhóm `k` phần tử thuộc đúng một trong hai trường hợp:

- Có `x`: chọn thêm `k - 1` phần tử từ `n - 1` phần tử còn lại.
- Không có `x`: chọn đủ `k` phần tử từ `n - 1` phần tử còn lại.

Hai trường hợp rời nhau và bao phủ mọi nhóm nên dùng quy tắc cộng.

### Tổng số tập con

\[
\boxed{\sum_{k=0}^{n}\binom nk=2^n}.
\]

Vế trái chia các tập con theo kích thước. Vế phải quyết định với mỗi phần tử: lấy hoặc không lấy. Hai cách đếm cùng một tập đối tượng.

Các đẳng thức này cho thấy công thức tổ hợp không chỉ là phép biến đổi giai thừa; chúng mô tả những tương ứng và phân chia có ý nghĩa.

## 11. Ứng dụng vào kiểm thử và liệt kê

Giả sử có `12` trường hợp kiểm thử cơ bản và muốn chọn `3` trường hợp khác nhau.

Nếu chỉ cần một bộ gồm `3` trường hợp, không quan tâm thứ tự chạy:

\[
\binom{12}{3}=220.
\]

Nếu cần xét cả thứ tự chạy vì trạng thái của chương trình có thể phụ thuộc lịch sử:

\[
A_{12}^3=12\cdot11\cdot10=1320.
\]

Nếu cần thử mọi thứ tự chạy toàn bộ `12` trường hợp:

\[
12!=479\,001\,600.
\]

Sự khác nhau này ảnh hưởng trực tiếp đến chi phí kiểm thử. Chọn sai mô hình có thể làm ta đánh giá thiếu hàng triệu cấu hình hoặc tạo ra rất nhiều trường hợp không cần thiết.

### Chi phí tạo kết quả còn phụ thuộc kích thước đầu ra

Biết có \(\binom nk\) nhóm chưa đủ để nói một thuật toán liệt kê dùng đúng \(\binom nk\) thao tác. Nếu phải ghi đủ `k` phần tử của từng nhóm, chỉ riêng việc xuất dữ liệu đã cần công việc tỉ lệ với:

\[
k\binom nk.
\]

Tương tự, xuất mọi hoán vị dài `n` có lượng dữ liệu bậc \(n\cdot n!\). Khi phân tích thuật toán, cần phân biệt số kết quả và chi phí tạo hoặc sao chép mỗi kết quả.

## 12. Tính tổ hợp mà không tạo các giai thừa lớn

Công thức:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\]

thuận tiện cho suy luận nhưng có thể tạo số trung gian rất lớn. Dạng tích tương đương là:

\[
\binom nk
=\prod_{i=1}^{k}\frac{n-k+i}{i},
\qquad0\le k\le n.
\]

Có thể thay `k` bằng \(\min(k,n-k)\) trước khi tính.

Một cài đặt Java cho kết quả nguyên chính xác:

```java
import java.math.BigInteger;

public final class CombinationCount {
    static BigInteger choose(int n, int k) {
        if (n < 0 || k < 0 || k > n) {
            throw new IllegalArgumentException("require 0 <= k <= n");
        }

        k = Math.min(k, n - k);
        BigInteger result = BigInteger.ONE;

        for (int i = 1; i <= k; i++) {
            long numerator = n - k + (long) i;
            result = result.multiply(BigInteger.valueOf(numerator))
                           .divide(BigInteger.valueOf(i));
        }
        return result;
    }
}
```

Hàm này chọn cách từ chối đầu vào ngoài miền \(0\le k\le n\), thay vì dùng quy ước trả `0` khi `k > n`. Đây là hợp đồng đầu vào cần nêu rõ.

### Vì sao mỗi phép chia là chính xác?

Sau bước `i`, biến `result` bằng:

\[
\binom{n-k+i}{i}.
\]

Trước bước đó, nó bằng \(\binom{n-k+i-1}{i-1}\). Nhân với \((n-k+i)\) rồi chia cho `i` cho đúng hệ số nhị thức tiếp theo, nên kết quả là số nguyên.

Thứ tự “nhân rồi chia” quan trọng. Chia `result` cho `i` trước có thể gây mất phần lẻ trong số học nguyên, dù toàn bộ biểu thức sau khi nhân có giá trị nguyên.

`BigInteger` tránh tràn số nguyên cố định, nhưng chi phí thao tác tăng theo số bit của các giá trị. Vì vậy không nên coi mỗi phép nhân số lớn là một thao tác có thời gian cố định nếu phân tích chi phí chi tiết.

## 13. Những lỗi thường gặp

| Sai sót | Cách sửa |
|---|---|
| Dùng tổ hợp để phân vai trưởng và phó | Các vai trò phân biệt, cần chỉnh hợp |
| Dùng chỉnh hợp để chọn một nhóm không phân vai | Loại việc phân biệt thứ tự bằng cách chia đúng `k!` |
| Dùng `n!` khi chỉ chọn `k < n` phần tử | Xác định lại đang xếp toàn bộ hay một phần |
| Dùng công thức không lặp cho mã cho phép lặp | Với `k` vị trí độc lập, mỗi vị trí `n` lựa chọn, dùng \(n^k\) |
| Xem các bản sao giống nhau như phần tử phân biệt | Xác định danh tính đối tượng và điều chỉnh số lần đếm trùng |
| Thay `k > n` vào công thức giai thừa | Xử lý trường hợp không có lựa chọn hoặc từ chối đầu vào |
| Cho rằng chọn `0` phần tử có `0` cách | Có đúng một lựa chọn rỗng |
| Chia để loại đếm trùng mà không chứng minh số lần trùng | Kiểm tra mỗi đối tượng có cùng số biểu diễn hay không |

Ngoài ra, “thứ tự không quan trọng” không có nghĩa mọi bài toán đều dùng \(\binom nk\). Còn phải biết các phần tử có phân biệt, có lặp và có ràng buộc bổ sung hay không.

## 14. Quy trình giải một bài đếm lựa chọn

1. Mô tả chính xác một kết quả hợp lệ là gì.
2. Xác định các phần tử có phân biệt hay không.
3. Xác định có dùng lại phần tử không.
4. Kiểm tra vị trí hoặc vai trò có được phân biệt không.
5. Chọn mô hình hoán vị, chỉnh hợp, tổ hợp hoặc một phép chia trường hợp phù hợp.
6. Giải thích công thức bằng quy tắc nhân hoặc số lần biểu diễn của mỗi đối tượng.
7. Kiểm tra các trường hợp `k = 0`, `k = n` và một ví dụ nhỏ có thể liệt kê.
8. Nếu cài đặt, kiểm tra tràn số và chi phí của các giá trị trung gian.

## 15. Bài tập tự luyện

### Bài 1: nhóm hay phân vai?

Từ `7` người, hãy đếm:

- Số nhóm `3` người không phân vai.
- Số cách chọn trưởng nhóm, phó nhóm và thư ký khác nhau.
- Số cách xếp cả `7` người thành hàng.

Hãy giải thích vì sao ba mô hình khác nhau.

### Bài 2: chứng minh bằng đếm trùng

Vì sao số chỉnh hợp chập `k` bằng số tổ hợp chập `k` nhân với `k!`? Hãy chỉ rõ các lớp đối tượng có cùng tập phần tử và kích thước của mỗi lớp.

### Bài 3: lặp hay không lặp?

Đếm các chuỗi gồm `3` chữ số, cho phép chữ số đầu là `0`, trong hai tình huống: được lặp chữ số và không được lặp chữ số.

### Bài 4: phần tử giống nhau

Có bao nhiêu chuỗi khác nhau khi sắp xếp các ký tự `A`, `A`, `B`, `B`? Vì sao không thể dùng trực tiếp `4!`?

### Bài 5: chọn phần bù

Từ `20` mục, chọn `18` mục. Hãy dùng tính đối xứng để chuyển thành một bài toán chọn ít phần tử hơn, rồi tính số cách.

### Bài 6: kiểm tra trường hợp rỗng

Giải thích vì sao \(\binom00=1\), \(A_5^0=1\) và \(\binom55=1\) đều có ý nghĩa đếm rõ ràng.

## 16. Điều cần nắm vững

Hoán vị xếp toàn bộ phần tử, chỉnh hợp chọn rồi phân biệt vị trí, còn tổ hợp chọn một nhóm không phân biệt thứ tự. Với các phần tử phân biệt và không lặp, ba số lượng tương ứng là \(n!\), \(n!/(n-k)!\) và \(n!/[k!(n-k)!]\).

Cách chọn công thức phải xuất phát từ ý nghĩa của kết quả. Khi có vai trò, phần tử lặp, bản sao không phân biệt hoặc yêu cầu xuất toàn bộ kết quả, cần đưa những đặc điểm đó vào mô hình trước khi tính.