# Hàm biến thiên và lập luận về sự kết thúc

Một vòng lặp có thể giữ đúng mọi tính chất đã nêu nhưng vẫn chạy mãi. Chẳng hạn, `while (x > 0) { }` giữ nguyên điều kiện \(x>0\) nếu nó đúng ban đầu, nhưng không có tiến triển đến điểm dừng.

Để chứng minh kết thúc, ta thường gắn mỗi trạng thái với một đại lượng giảm sau mỗi bước tiếp tục. Đại lượng phải nằm trong một miền không cho phép giảm nghiêm ngặt vô hạn, điển hình là số tự nhiên. Hàm tính đại lượng đó được gọi là **hàm biến thiên**, thường gặp với tên tiếng Anh *variant function* hoặc *ranking function*.

Trong chương **Quy nạp và bất biến**, hàm biến thiên bổ sung phần tiến triển cho lập luận về chương trình. Nó giúp phân biệt việc “nếu có kết quả thì kết quả đúng” với việc “chương trình thực sự sẽ trả về kết quả”.

## 1. Hai nghĩa vụ của tính đúng đắn toàn phần

Với tiền điều kiện \(Pre\), chương trình \(C\) và hậu điều kiện \(Post\), cần phân biệt:

- **Tính đúng đắn bộ phận:** nếu bắt đầu từ trạng thái thỏa \(Pre\) và chương trình kết thúc, thì trạng thái cuối thỏa \(Post\).
- **Sự kết thúc:** với mọi đầu vào thuộc phạm vi, chương trình không tiếp tục thực hiện vô hạn.

Kết hợp hai phần cho **tính đúng đắn toàn phần**.

Một bất biến vòng lặp thường hỗ trợ phần thứ nhất: nó mô tả thông tin luôn được giữ ở một vị trí kiểm tra xác định. Hàm biến thiên hỗ trợ phần thứ hai: nó cho thấy quá trình không thể tiếp tục mãi.

| Công cụ | Câu hỏi chính |
|---|---|
| Bất biến \(I\) | Điều gì vẫn đúng qua các lần lặp? |
| Hàm biến thiên \(V\) | Điều gì giảm sau mỗi lần tiếp tục? |
| Điều kiện thoát | Khi không lặp nữa, có thể suy ra điều gì? |

Một chứng minh thường cần cả ba, với phạm vi trạng thái và giả thiết rõ ràng.

## 2. Khuôn chứng minh bằng một giá trị tự nhiên

Xét:

```text
while B:
    C
```

Giả sử \(I\) là bất biến tại đầu mỗi lần kiểm tra điều kiện \(B\). Chọn hàm \(V\) gán cho mỗi trạng thái đang xét một số tự nhiên:

\[
V\in\mathbb N=\{0,1,2,\ldots\}.
\]

Các nghĩa vụ chính là:

1. \(I\) được thiết lập từ tiền điều kiện và được bảo toàn.
2. \(V\) được xác định và không âm ở các trạng thái đầu vòng lặp được xét.
3. Khi \(I\land B\) đúng, thân \(C\) thực sự kết thúc hoặc thoát khỏi vòng lặp theo một đường đã xử lý.
4. Nếu thân lặp hoàn thành và quay lại kiểm tra tiếp, giá trị mới thỏa:
   \[
   V_{\text{mới}}<V_{\text{cũ}}.
   \]

Nếu vòng lặp tiếp tục vô hạn, các giá trị của \(V\) tạo một dãy số tự nhiên giảm nghiêm ngặt vô hạn, điều không thể xảy ra. Vì vậy vòng lặp kết thúc hoặc thoát theo một đường trả về đã được kiểm tra.

Để dùng khuôn này gọn nhất, ta thường chọn \(V\) không âm ở mọi trạng thái đầu vòng lặp đạt tới được, kể cả lần kiểm tra cuối khi điều kiện đã sai.

### Thân lặp cũng cần kết thúc

Nếu \(C\) chứa một vòng lặp con chạy mãi, việc dự định giảm \(V\) sau khi \(C\) hoàn thành không giúp được. Khi đó phải chứng minh vòng lặp con kết thúc, hoặc dùng một lập luận tổng thể xử lý được các bước bên trong.

Tương tự, một thao tác chờ vô hạn không được loại bỏ chỉ bằng phép đo các trạng thái giữa hai lần lặp ngoài.

## 3. Vì sao số tự nhiên không giảm nghiêm ngặt vô hạn?

Theo nguyên lý thứ tự tốt, mọi tập con không rỗng của \(\mathbb N\) có phần tử nhỏ nhất.

Nếu có dãy:

\[
V_0>V_1>V_2>\cdots,
\qquad V_i\in\mathbb N,
\]

tập các giá trị xuất hiện có một phần tử nhỏ nhất \(V_j\). Nhưng \(V_{j+1}<V_j\), mâu thuẫn.

Một cách nhìn khác là mỗi lần giảm nghiêm ngặt trên số nguyên phải giảm ít nhất 1. Sau \(t\) lần giảm:

\[
V_t\le V_0-t.
\]

Không thể có quá \(V_0\) lần giảm mà vẫn giữ mọi giá trị không âm.

Giá trị không cần giảm đều một lượng cố định. Nó có thể giảm 1, 10 hoặc nhiều hơn ở các bước khác nhau; chỉ cần giảm nghiêm ngặt và vẫn thuộc miền được bảo đảm.

## 4. Ví dụ 1: Duyệt một đoạn chỉ số

Xét thuật toán trên số nguyên toán học:

```text
i = 0
while i < n:
    xử lý phần tử ở vị trí i
    i = i + 1
```

Giả sử \(n\in\mathbb N\), \(n\) không đổi, và thao tác xử lý mỗi phần tử kết thúc.

Bất biến về chỉ số là:

\[
0\le i\le n.
\]

Chọn:

\[
V=n-i.
\]

Theo bất biến, \(V\in\mathbb N\). Nếu vòng lặp tiếp tục thì \(i<n\), và sau cập nhật:

\[
V_{\text{mới}}=n-(i+1)=V_{\text{cũ}}-1.
\]

Do đó vòng lặp kết thúc. Ban đầu \(V=n\), nên có nhiều nhất \(n\) lần lặp; trong ví dụ không có thoát sớm này, thực tế có đúng \(n\) lần.

### Không nhất thiết biến trong code phải giảm

Biến \(i\) tăng, nhưng số phần tử còn lại \(n-i\) giảm. Hàm biến thiên đo tiến triển, không bắt buộc phải là một biến có sẵn trong chương trình.

### Không nhất thiết giá trị cuối bằng 0

Khuôn chứng minh chỉ cần loại bỏ khả năng lặp vô hạn. Một vòng lặp có thể trả về sớm khi \(V>0\), hoặc dừng theo một điều kiện khác trước khi \(V\) về 0. Điều kiện thoát và hậu điều kiện mới xác định ý nghĩa của trạng thái cuối.

## 5. Ví dụ 2: Tìm kiếm nhị phân

Xét hàm Java trên một mảng số nguyên đã sắp xếp không giảm, khác `null` và không bị thay đổi trong khi tìm:

```java
static boolean binarySearch(int[] values, int target) {
    int left = 0;
    int right = values.length - 1;

    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (values[mid] == target) {
            return true;
        }
        if (values[mid] < target) {
            left = mid + 1;
        } else {
            right = mid - 1;
        }
    }
    return false;
}
```

Để lập luận kết thúc, đo số chỉ số còn trong khoảng:

\[
V=right-left+1.
\]

Một bất biến về biên phù hợp, với \(n=\text{values.length}\), là:

\[
0\le left\le n,
\qquad -1\le right<n,
\qquad left\le right+1.
\]

Do đó \(V\ge0\). Ban đầu \(V=n\), kể cả mảng rỗng khi `right == -1`.

### 5.1. Khi thân lặp được thực hiện

Điều kiện `left <= right` cho biết \(V\ge1\). Chỉ số giữa thỏa:

\[
left\le mid\le right,
\]

nên truy cập mảng hợp lệ theo các giới hạn trên.

Nếu tìm thấy giá trị, hàm trả về ngay. Nếu không, xét hai nhánh cập nhật.

**Nhánh cập nhật left:**

\[
V_{\text{mới}}=right-(mid+1)+1=right-mid.
\]

Giá trị này không âm vì \(mid\le right\), và nhỏ hơn \(right-left+1\) vì \(mid\ge left\).

**Nhánh cập nhật right:**

\[
V_{\text{mới}}=(mid-1)-left+1=mid-left.
\]

Nó không âm vì \(mid\ge left\), và cũng nhỏ hơn giá trị cũ vì \(mid\le right\).

Vậy mọi lần quay lại vòng lặp đều làm \(V\) giảm nghiêm ngặt trong \(\mathbb N\). Các thao tác trong thân đều kết thúc, nên hàm kết thúc.

Cách tính `mid` trên bảo đảm phép trừ và phép cộng nằm trong giới hạn chỉ số ở lúc thực hiện. Các cập nhật có thể tạo `right == -1` hoặc `left == n`, là các giá trị dùng để biểu đạt khoảng rỗng và không bị dùng để truy cập mảng khi điều kiện lặp sai.

### 5.2. Lỗi cập nhật làm mất tiến triển

Nếu thay `left = mid + 1` bằng `left = mid`, xét mảng `[1, 3]` và `target = 3`:

```text
left = 0, right = 1, mid = 0
values[mid] = 1 < 3
left được gán lại bằng 0
```

Trạng thái không thay đổi, nên lần sau lặp lại y hệt. Hàm biến thiên cũng không giảm. Đây là một cách dùng nghĩa vụ tiến triển để phát hiện lỗi vòng lặp.

### 5.3. Kết thúc và độ phức tạp

Chỉ dùng tính giảm ít nhất 1 cho một chặn nhiều nhất \(n\) lần lặp. Muốn có chặn tốt hơn, dùng vị trí giữa để chứng minh sau mỗi lần chưa trả về:

\[
V_{\text{mới}}\le\left\lfloor\frac{V_{\text{cũ}}}{2}\right\rfloor.
\]

Với \(n\ge1\), từ đó có chặn \(\lfloor\log_2n\rfloor+1\) lần lặp. Mảng rỗng không thực hiện lần lặp nào.

Phân tích tốc độ giảm cung cấp thông tin về chi phí. Chứng minh rằng chỉ số giảm theo một thứ tự thích hợp trước hết bảo đảm sự hữu hạn.

Để chứng minh kết quả tìm kiếm đúng, còn cần một bất biến về việc giá trị cần tìm, nếu tồn tại, vẫn nằm trong khoảng chưa loại bỏ. Phần đó là nghĩa vụ khác với sự kết thúc.

## 6. Ví dụ 3: Phần dư trong thuật toán Euclid

Xét phép cập nhật:

\[
(a,b)\longrightarrow(b,a\bmod b)
\]

khi \(a\ge0,b>0\). Theo phép chia có dư:

\[
0\le a\bmod b<b.
\]

Nếu vòng lặp tiếp tục khi \(b\ne0\), có thể dùng:

\[
V=b.
\]

Giá trị mới của \(b\) là phần dư, vẫn không âm và nhỏ hơn giá trị cũ. Vì vậy vòng lặp không thể tiếp tục vô hạn.

Các điều kiện miền quan trọng: phải có số chia khác 0 và quy tắc số dư cho các giá trị đang dùng. Khi triển khai với kiểu nguyên, cần kiểm tra hành vi của toán tử và tiền điều kiện về dấu.

Tính kết thúc ở đây chưa tự chứng minh rằng kết quả là ước chung lớn nhất. Muốn hoàn tất tính đúng đắn, cần thêm bất biến bảo toàn \(\gcd(a,b)\) và kết luận tại \(b=0\).

## 7. Vì sao một số cách đo không đủ?

### 7.1. Giảm nhưng không bị chặn dưới

Dãy:

\[
0,-1,-2,-3,\ldots
\]

giảm nghiêm ngặt mãi trên \(\mathbb Z\). Vì vậy biết “mỗi bước trừ 1” chưa đủ nếu không có một cận dưới thích hợp.

Nếu đại lượng nguyên \(W\) luôn thỏa \(W\ge L\) với một số nguyên cố định \(L\), có thể chuyển thành:

\[
V=W-L\in\mathbb N.
\]

### 7.2. Không tăng chưa đủ

Điều kiện:

\[
V_{\text{mới}}\le V_{\text{cũ}}
\]

cho phép \(V\) giữ nguyên mãi. Cần giảm nghiêm ngặt mỗi lần quay lại, hoặc một lập luận bổ sung giới hạn số lần không giảm.

### 7.3. Giảm nghiêm ngặt trên số thực dương chưa đủ

Dãy:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

giảm nghiêm ngặt và có cận dưới 0 nhưng vẫn vô hạn. Vì vậy hai tính chất “không âm” và “giảm” chỉ đủ trong khuôn đã nêu khi miền đo là số tự nhiên hoặc một miền có tính chất thứ tự phù hợp.

Với số thực, một mức giảm tối thiểu cố định \(\varepsilon>0\) kết hợp cận dưới có thể tạo một lập luận hữu hạn. Nếu mỗi bước giảm ít nhất \(\varepsilon\), không thể thực hiện tùy ý nhiều bước mà vẫn giữ trên cận dưới. Chỉ có giảm nghiêm ngặt, với mức giảm ngày càng nhỏ, thì chưa đủ.

### 7.4. Một vài bước giảm chưa đủ

Quan sát giá trị giảm trong 100 lần chạy không chứng minh giảm với mọi trạng thái có thể đạt tới. Cần suy ra bất đẳng thức từ bất biến và điều kiện nhánh cho một lần lặp tùy ý.

## 8. Hàm biến thiên có thể là một bộ số

Một tham số có thể giảm trong khi tham số khác được đặt lại về giá trị lớn. Khi đó tổng đơn giản có thể không giảm, nhưng một thứ tự ưu tiên vẫn bảo đảm tiến triển.

Trên \(\mathbb N^2\), định nghĩa thứ tự từ điển:

\[
(a,b)<_{\mathrm{lex}}(m,n)
\quad\Longleftrightarrow\quad
 a<m\ \lor\ (a=m\land b<n).
\]

Nếu thành phần đầu giảm, thành phần sau được phép tăng tùy ý trong \(\mathbb N\). Nếu thành phần đầu không đổi, thành phần sau phải giảm.

Thứ tự này không có dãy giảm nghiêm ngặt vô hạn. Một cách giải thích là mọi tập con không rỗng của \(\mathbb N^2\) có cặp nhỏ nhất: chọn giá trị thành phần đầu nhỏ nhất, rồi chọn thành phần sau nhỏ nhất trong hàng đó.

Hàm biến thiên vì vậy có thể nhận giá trị là một cặp theo thứ tự từ điển, thay vì một số tự nhiên đơn lẻ.

## 9. Ví dụ: Hai bộ đếm và một lần đặt lại

Xét thuật toán trên số nguyên toán học, với \(n,m\in\mathbb N\) cố định:

```text
i = 0
j = 0
while i < n:
    nếu j < m:
        j = j + 1
    ngược lại:
        i = i + 1
        j = 0
```

Một bất biến là:

\[
0\le i\le n,
\qquad 0\le j\le m.
\]

Chọn cặp:

\[
V=(n-i,m-j),
\]

với thứ tự từ điển ưu tiên thành phần đầu.

- Nếu \(j<m\), \(i\) giữ nguyên và \(j\) tăng 1. Thành phần đầu không đổi, thành phần sau giảm 1.
- Nếu \(j\ge m\), kết hợp bất biến suy ra \(j=m\). Khi đó \(i\) tăng 1 nên thành phần đầu giảm 1; \(j\) được đặt lại về 0 nên thành phần sau trở lại \(m\), nhưng việc tăng này được thứ tự từ điển cho phép.

Mỗi vòng lặp làm cặp giảm nghiêm ngặt và cặp luôn thuộc \(\mathbb N^2\). Thân lặp kết thúc, nên vòng lặp kết thúc.

### Có thể dùng một số có trọng số

Vì biết cận \(m\) của thành phần thứ hai, một lựa chọn số tự nhiên là:

\[
W=(n-i)(m+1)+(m-j).
\]

Theo bất biến, \(W\ge0\).

Trong nhánh tăng \(j\), \(W\) giảm 1. Trong nhánh đặt lại, giá trị trước nhánh có \(j=m\), nên:

\[
W_{\text{cũ}}=(n-i)(m+1),
\]

còn:

\[
W_{\text{mới}}=(n-i-1)(m+1)+m=W_{\text{cũ}}-1.
\]

Như vậy \(W\) cũng là hàm biến thiên hợp lệ. Giá trị cuối có thể bằng \(m\), cho thấy không cần buộc hàm biến thiên về 0.

Khi tham số được đặt lại không có một cận đơn giản đã biết, việc tạo trọng số có thể khó hơn. Dạng từ điển cho phép diễn đạt trực tiếp thứ tự ưu tiên của tiến triển.

## 10. Áp dụng cho đệ quy

Với một hàm đệ quy, mỗi lời gọi cần có một độ đo thuộc miền không giảm vô hạn. Mọi lời gọi con được thực hiện phải có độ đo nhỏ hơn lời gọi hiện tại.

Ví dụ, một hàm trên \(n\in\mathbb N\):

```text
f(n):
    nếu n <= 1:
        trả về kết quả cơ sở
    x = f(n - 1)
    y = f(n - 2)
    kết hợp x và y rồi trả về
```

Dùng \(V=n\). Khi có lời gọi đệ quy, \(n\ge2\), nên \(n-1,n-2\in\mathbb N\) và đều nhỏ hơn \(n\).

Theo quy nạp mạnh, giả sử mọi lời gọi có tham số nhỏ hơn đã kết thúc. Cả hai lời gọi con đều kết thúc; nếu bước kết hợp cũng kết thúc thì lời gọi hiện tại kết thúc.

Cần kiểm tra **mọi** lời gọi con, không chỉ lời gọi đầu tiên. Nếu một nhánh gọi lại cùng tham số mà không có một độ đo khác giảm, chứng minh chưa hoàn thành.

### Độ sâu không phải tổng số lời gọi

Việc \(n\) giảm trên mỗi nhánh của cây đệ quy giới hạn độ dài một chuỗi lời gọi lồng nhau. Nó không tự cho tổng số lời gọi nhiều nhất bằng \(n\), vì mỗi nút có thể sinh nhiều lời gọi con.

Chứng minh kết thúc cũng không bảo đảm chương trình thực tế đủ bộ nhớ ngăn xếp hoặc đủ thời gian cho kích thước đầu vào dự định. Các giới hạn tài nguyên cần được phân tích theo mô hình triển khai.

## 11. Một cách tìm hàm biến thiên

Có thể bắt đầu từ câu hỏi “công việc nào còn lại?”:

| Dạng tiến trình | Gợi ý độ đo |
|---|---|
| Duyệt một dãy đến cuối | Số phần tử chưa xử lý |
| Thu hẹp một khoảng | Độ dài khoảng còn lại |
| Loại phần tử khỏi một tập hữu hạn | Số phần tử còn lại |
| Xử lý một cây bằng lời gọi trên cây con | Kích thước hoặc chiều cao phù hợp |
| Tính theo các phần dư | Số chia hiện tại hoặc một thành phần giảm |
| Bộ đếm trong được đặt lại khi bộ đếm ngoài tiến lên | Cặp số theo thứ tự từ điển |

Đây là gợi ý để tìm ứng viên. Mỗi lựa chọn vẫn cần được chứng minh đúng với từng nhánh.

Một quy trình thực hành:

1. Ghi tiền điều kiện, điều kiện lặp và bất biến đủ để kiểm soát miền.
2. Liệt kê mọi cách thân lặp quay về đầu vòng lặp.
3. Chọn một độ đo áp dụng thống nhất cho các đường đó.
4. Tính giá trị trước và sau bằng ký hiệu rõ ràng.
5. Chứng minh giá trị hợp lệ và giảm nghiêm ngặt.
6. Kiểm tra các thao tác con, đường thoát và trường hợp biên.

Nếu một nhánh không giảm, có thể chương trình có lỗi hoặc độ đo chưa phù hợp. Cần phân tích cả hai khả năng; việc một ứng viên thất bại chưa tự chứng minh chương trình không kết thúc.

## 12. Các điều kiện mô hình không được bỏ qua

### Số học máy

Một hàm biến thiên được viết bằng biểu thức toán học có thể vượt miền kiểu số của chương trình. Phần chứng minh có thể dùng độ đo toán học mà không lưu nó trong code, nhưng vẫn phải bảo đảm các phép tính thực tế của chương trình có hành vi đúng như mô hình.

Nếu chương trình dùng phép cộng gây tràn và quay vòng, lập luận “biến tăng dần đến cận” có thể hỏng. Cần chứng minh không tràn hoặc sử dụng ngữ nghĩa số học thích hợp.

### Dữ liệu bị thay đổi

Độ đo \(n-i\) chỉ có diễn biến đã chứng minh nếu \(n\) được giữ cố định hoặc thay đổi theo một quy tắc đã xét. Nếu một tác nhân khác liên tục thêm công việc, số việc còn lại có thể không giảm.

### Kết thúc bình thường và lỗi thực thi

Một truy cập ngoài mảng có thể làm chương trình dừng bằng lỗi, nhưng không hoàn thành đặc tả trả kết quả bình thường. Vì vậy lập luận tính đúng đắn toàn phần thường cần cả an toàn thao tác, kết thúc và hậu điều kiện, thay vì coi mọi cách dừng là thành công.

## 13. Bài tập có lời giải

### Bài 1: Biến tăng

Với \(i=0\), vòng lặp thực hiện `i++` khi \(i<n\), trong đó \(n\ge0\) không đổi. Chọn một hàm biến thiên.

**Lời giải:** \(V=n-i\). Bất biến \(0\le i\le n\) bảo đảm \(V\) không âm; mỗi bước giảm đúng 1.

### Bài 2: Chỉ không tăng

Một vòng lặp giữ \(V=5\) ở mọi lần lặp. Việc \(V\) không tăng có chứng minh kết thúc không?

**Lời giải:** Không. Giá trị có thể giữ nguyên qua vô hạn lần lặp. Cần giảm nghiêm ngặt hoặc một lập luận khác giới hạn số lần không giảm.

### Bài 3: Chia đôi số thực

Trong mô hình số thực chính xác, vòng lặp bắt đầu từ \(x=1\), tiếp tục khi \(x>0\) và cập nhật \(x=x/2\). Có kết thúc không?

**Lời giải:** Không. Sau mọi số hữu hạn bước, \(x=2^{-k}>0\). Hàm \(V=x\) giảm nhưng nhận giá trị thực, nên không đáp ứng khuôn giảm trên số tự nhiên. Hành vi của một kiểu dấu phẩy động cụ thể là một mô hình khác cần phân tích riêng.

### Bài 4: Cặp giảm

Một bước chuyển từ \((a,b)\in\mathbb N^2\) sang \((a-1,b+100)\), với \(a>0\). Có giảm theo thứ tự từ điển ưu tiên \(a\) không?

**Lời giải:** Có. Thành phần đầu giảm, nên thành phần sau được phép tăng. Tuy nhiên vẫn phải kiểm tra mọi nhánh còn lại và việc thân lặp kết thúc để kết luận cho toàn bộ chương trình.

### Bài 5: Bước nhảy có thể vượt cận

Với \(i=0\), cập nhật \(i=i+2\) khi \(i<n\), \(n\in\mathbb N\) cố định, vì sao \(n-i\) có thể không phù hợp với yêu cầu không âm ở mọi đầu vòng lặp?

**Lời giải:** Nếu \(n=3\), các giá trị \(i\) là 0, 2, 4. Tại lần kiểm tra cuối, \(n-i=-1\). Có thể dùng \(V=\max(0,n-i)\) trong mô hình số nguyên toán học. Khi điều kiện lặp đúng, giá trị cũ dương và cập nhật làm giá trị mới nhỏ hơn, đồng thời vẫn không âm.

### Bài 6: Một ứng viên thất bại

Không tìm được cách chứng minh tổng hai tham số giảm trong một thuật toán. Có thể kết luận thuật toán không kết thúc không?

**Lời giải:** Không. Tổng có thể là lựa chọn không phù hợp; một cặp theo từ điển hoặc một độ đo khác có thể giảm. Muốn chứng minh không kết thúc, cần một lập luận riêng về một tiến trình vô hạn hoặc một trạng thái lặp lại phù hợp.

## 14. Ghép tiến triển với lập luận đúng đắn

Một chứng minh hoàn chỉnh cần xác định những gì được giữ lại, những gì tiến triển và điều gì đúng khi quá trình dừng. Bất biến cung cấp thông tin về trạng thái; hàm biến thiên loại bỏ sự tiếp tục vô hạn; điều kiện thoát nối trạng thái cuối với yêu cầu đầu ra.

Khi chọn độ đo, hãy nêu miền nhận giá trị, kiểm tra mọi đường quay lại và chỉ rõ mức giảm. Ba chi tiết đó biến trực giác “mỗi bước đến gần hơn” thành một lập luận kết thúc có thể kiểm tra được.