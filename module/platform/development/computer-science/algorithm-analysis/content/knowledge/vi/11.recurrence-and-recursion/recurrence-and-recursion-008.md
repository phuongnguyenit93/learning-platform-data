# Xử lý n lẻ, hàm sàn và hàm trần

Khi chia một bài toán có \(n\) phần tử thành các bài toán con, kích thước \(n\) không phải lúc nào cũng chia hết cho số nhánh. Nếu \(n\) lẻ, hai phần thường có kích thước khác nhau một đơn vị. Trong mã nguồn, sự khác biệt này được thể hiện bằng phép chia nguyên, hàm sàn \(\lfloor x\rfloor\) và hàm trần \(\lceil x\rceil\).

Việc làm tròn có vẻ nhỏ, nhưng ảnh hưởng đến cách viết hệ thức truy hồi, xác định trường hợp cơ sở, chứng minh thuật toán không bỏ sót dữ liệu và tính độ sâu đệ quy. Khi phân tích đúng, ta phải mô tả chính xác kích thước từng bài toán con, sau đó mới rút gọn về bậc tiệm cận. Không nên bỏ qua phần tử dư hoặc mặc định mọi nhánh có kích thước bằng nhau nếu thuật toán thực tế chia không đều.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung vào cách mô tả và giải các truy hồi có hàm sàn, hàm trần khi kích thước đầu vào là số nguyên.

## 1. Hàm sàn và hàm trần

Với một số thực \(x\):

- \(\lfloor x\rfloor\) là số nguyên lớn nhất không vượt quá \(x\).
- \(\lceil x\rceil\) là số nguyên nhỏ nhất không nhỏ hơn \(x\).

Ví dụ:

\[
\lfloor 4.2\rfloor=4,\qquad
\lceil 4.2\rceil=5.
\]

Nếu \(x\) là số nguyên thì:

\[
\lfloor x\rfloor=\lceil x\rceil=x.
\]

Với kích thước đầu vào \(n\) là số nguyên không âm:

\[
\left\lfloor\frac n2\right\rfloor
\]

là kích thước nửa nhỏ, còn:

\[
\left\lceil\frac n2\right\rceil
\]

là kích thước nửa lớn khi chia \(n\) phần tử thành hai phần có kích thước chênh nhau nhiều nhất một.

### 1.1. Công thức theo tính chẵn lẻ

Nếu \(n=2k\) là số chẵn:

\[
\left\lfloor\frac n2\right\rfloor
=
\left\lceil\frac n2\right\rceil
=k.
\]

Nếu \(n=2k+1\) là số lẻ:

\[
\left\lfloor\frac n2\right\rfloor=k,
\qquad
\left\lceil\frac n2\right\rceil=k+1.
\]

Do đó, với mọi số nguyên không âm \(n\):

\[
\left\lfloor\frac n2\right\rfloor+
\left\lceil\frac n2\right\rceil=n
\]

và:

\[
0\le
\left\lceil\frac n2\right\rceil-
\left\lfloor\frac n2\right\rfloor
\le1.
\]

Hai công thức này là nền tảng khi chia một mảng thành hai đoạn không giao nhau và không bỏ phần tử nào.

### 1.2. Ví dụ với kích thước lẻ

Cho \(n=9\):

\[
\left\lfloor\frac92\right\rfloor=4,
\qquad
\left\lceil\frac92\right\rceil=5.
\]

Hai bài toán con có 4 và 5 phần tử. Tổng kích thước vẫn là 9, và hai phần chỉ chênh nhau một phần tử.

Nếu chia thành hai phần đều có 4 phần tử, ta mới xử lý 8 phần tử. Phần tử thứ chín phải được xử lý riêng hoặc được đưa vào một trong hai phần. Nếu không, thuật toán có thể bỏ sót dữ liệu.

## 2. Chia một mảng thành hai bài toán con

Giả sử mảng có \(n\) phần tử, dùng đoạn nửa mở \([l,r)\), trong đó:

\[
n=r-l.
\]

Chọn điểm giữa:

\[
m=l+\left\lfloor\frac{r-l}{2}\right\rfloor.
\]

Chia mảng thành hai đoạn:

- Nửa trái: \([l,m)\), có \(m-l=\lfloor n/2\rfloor\) phần tử.
- Nửa phải: \([m,r)\), có \(r-m=\lceil n/2\rceil\) phần tử.

Hai đoạn không giao nhau, ghép lại đúng bằng đoạn ban đầu:

\[
[l,m)\cup[m,r)=[l,r).
\]

Đặc biệt, nếu \(n\) lẻ thì nửa phải có nhiều hơn nửa trái một phần tử.

### 2.1. Mã giả chia đoạn

~~~text
DIVIDE(A, left, right):
    n = right - left

    if n <= 1:
        solve directly
        return

    mid = left + floor(n / 2)

    DIVIDE(A, left, mid)
    DIVIDE(A, mid, right)

    COMBINE(A, left, mid, right)
~~~

Cách viết dùng đoạn nửa mở giúp xử lý nhất quán cả mảng rỗng, mảng một phần tử và mảng có số phần tử lẻ.

Ví dụ, với đoạn \([0,9)\):

\[
m=0+\lfloor9/2\rfloor=4.
\]

Hai lời gọi xử lý \([0,4)\) và \([4,9)\), lần lượt có 4 và 5 phần tử.

### 2.2. Chứng minh không mất hoặc lặp phần tử

Trước khi chia, đoạn hiện tại chứa mọi phần tử có chỉ số từ \(l\) đến \(r-1\).

Sau khi chia:

- Nửa trái chứa các chỉ số \(l,\ldots,m-1\).
- Nửa phải chứa các chỉ số \(m,\ldots,r-1\).

Mọi chỉ số trong đoạn ban đầu thuộc đúng một trong hai khoảng. Vì hai khoảng không giao nhau và hợp của chúng là toàn bộ đoạn ban đầu, mỗi phần tử được đưa vào đúng một bài toán con.

Đây là một phần của chứng minh tính đúng đắn, không chỉ là chi tiết triển khai. Nếu kích thước truy hồi không phản ánh đúng cách phân hoạch, phép phân tích thời gian có thể đang mô tả một thuật toán khác với mã nguồn.

## 3. Vì sao kích thước bài toán con có floor và ceil?

Khi kích thước \(n\) lẻ, không thể chia một tập gồm \(n\) phần tử thành hai tập rời nhau có cùng số phần tử. Ít nhất một nhánh phải có thêm một phần tử.

Với phép chia cân bằng, kích thước hai nhánh là:

\[
n_1=\left\lfloor\frac n2\right\rfloor,
\qquad
n_2=\left\lceil\frac n2\right\rceil.
\]

Một hệ thức truy hồi tổng quát có thể là:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+
T\left(\left\lceil\frac n2\right\rceil\right)
+g(n),
\]

trong đó \(g(n)\) là chi phí chia, kết hợp hoặc xử lý tại nút hiện tại.

Công thức này phù hợp khi thuật toán thực sự tạo hai bài toán con có kích thước cộng lại bằng \(n\), rồi thực hiện thêm chi phí \(g(n)\).

Không phải mọi thuật toán đều có hai nhánh. Nếu chỉ tiếp tục trên một nửa có kích thước lớn hơn, truy hồi có thể là:

\[
T(n)=T\left(\left\lceil\frac n2\right\rceil\right)+g(n).
\]

Nếu chọn nhánh nhỏ hơn, có thể là:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+g(n).
\]

Hãy suy ra truy hồi từ các lời gọi đệ quy thực tế, thay vì chọn floor hoặc ceil theo thói quen.

## 4. Ví dụ: Merge Sort với n lẻ

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai kết quả đã sắp xếp.

Với mảng có \(n\) phần tử, kích thước hai nửa là:

\[
\left\lfloor\frac n2\right\rfloor
\quad\text{và}\quad
\left\lceil\frac n2\right\rceil.
\]

Bước trộn cần thời gian tuyến tính theo tổng số phần tử. Vì vậy:

\[
T(n)=
T\left(\left\lfloor\frac n2\right\rfloor\right)
+
T\left(\left\lceil\frac n2\right\rceil\right)
+\Theta(n),
\]

với \(T(0),T(1)=\Theta(1)\) theo quy ước cài đặt.

### 4.1. Ví dụ n = 9

Lần chia đầu tạo hai mảng con có kích thước 4 và 5:

\[
T(9)=T(4)+T(5)+\Theta(9).
\]

Tiếp tục:

- Mảng 4 phần tử chia thành 2 và 2.
- Mảng 5 phần tử chia thành 2 và 3.
- Mảng 3 phần tử chia thành 1 và 2.

Các nhánh có thể dừng ở độ sâu khác nhau một mức, nhưng mọi nhánh đều giảm kích thước và cuối cùng đạt trường hợp cơ sở.

### 4.2. Độ sâu cây đệ quy

Ở mỗi lần chia cân bằng, kích thước lớn nhất của một bài toán con là:

\[
\left\lceil\frac n2\right\rceil.
\]

Sau \(h\) mức, kích thước lớn nhất không vượt quá:

\[
\left\lceil\frac{n}{2^h}\right\rceil.
\]

Chọn \(h\) xấp xỉ \(\log_2 n\), kích thước lớn nhất giảm về 1. Vì vậy, độ sâu cây đệ quy là:

\[
\Theta(\log n).
\]

Dùng ceil làm cho nhánh lớn nhất có thể giữ thêm một phần tử khi \(n\) lẻ, nhưng không làm thay đổi bậc độ sâu.

### 4.3. Chi phí mỗi mức

Ở một mức của cây, các bài toán con là những đoạn rời nhau và tổng kích thước của chúng không vượt quá \(n\). Vì chi phí trộn tại một nút có kích thước \(s\) là \(\Theta(s)\), tổng chi phí trộn ở một mức không vượt quá \(O(n)\).

Trong các mức trước khi các đoạn trở thành kích thước 1, tổng kích thước các đoạn đang được trộn là \(n\), nên chi phí mỗi mức là \(\Theta(n)\). Có \(\Theta(\log n)\) mức như vậy.

Suy ra:

\[
T(n)=\Theta(n\log n).
\]

Việc một số nhánh có kích thước nhỏ hơn một đơn vị không làm thay đổi kết quả tiệm cận.

## 5. Ví dụ: tìm kiếm nhị phân và nhánh lớn nhất

Tìm kiếm nhị phân kiểm tra phần tử giữa rồi tiếp tục trong tối đa một nửa còn lại.

Nếu đoạn tìm kiếm có \(n\) phần tử và chọn phần tử giữa, sau khi loại bỏ phần tử giữa, hai đoạn còn lại có kích thước:

\[
\left\lfloor\frac{n-1}{2}\right\rfloor
\quad\text{và}\quad
\left\lceil\frac{n-1}{2}\right\rceil.
\]

Thuật toán chỉ tiếp tục trên một đoạn, vì vậy kích thước bài toán con trong trường hợp xấu nhất là:

\[
\left\lceil\frac{n-1}{2}\right\rceil
=\left\lfloor\frac n2\right\rfloor.
\]

Do đó, truy hồi trường hợp xấu nhất có thể viết:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+\Theta(1),
\]

với trường hợp cơ sở \(T(0),T(1)=\Theta(1)\).

Mỗi bước giảm kích thước ít nhất khoảng một nửa. Sau \(O(\log n)\) bước, đoạn tìm kiếm rỗng hoặc còn một phần tử. Vì mỗi bước có chi phí hằng số:

\[
T(n)=\Theta(\log n).
\]

Lưu ý rằng truy hồi dùng kích thước nhánh lớn nhất vì ta đang xét trường hợp xấu nhất. Nếu phân tích số bước trung bình theo phân phối vị trí khóa, cần một mô hình khác.

## 6. Giải truy hồi có floor và ceil bằng chặn

Nhiều truy hồi có thể được giải bằng cách so sánh kích thước bài toán con với một nửa \(n\), sau đó dùng quy nạp hoặc cây đệ quy.

Với \(n\) nguyên không âm:

\[
\frac n2-\frac12
<
\left\lfloor\frac n2\right\rfloor
\le
\frac n2
\]

và:

\[
\frac n2
\le
\left\lceil\frac n2\right\rceil
<
\frac n2+\frac12.
\]

Vì vậy, cả floor và ceil đều xấp xỉ \(n/2\) với sai khác không quá một nửa.

Trong nhiều phân tích tiệm cận, sai khác hằng số này không làm thay đổi bậc tăng trưởng. Tuy nhiên, cần chứng minh điều đó trong truy hồi cụ thể, nhất là khi có nhiều nhánh hoặc hàm chi phí nhạy với kích thước.

### 6.1. Chặn trên và chặn dưới cho truy hồi một nhánh

Xét:

\[
T(n)=T(\lceil n/2\rceil)+\Theta(1),
\qquad T(1)=\Theta(1).
\]

Vì:

\[
\lceil n/2\rceil\le(n+1)/2,
\]

kích thước giảm gần một nửa. Sau \(O(\log n)\) bước, truy hồi đạt cơ sở. Mỗi bước tốn \(\Theta(1)\), nên \(T(n)=O(\log n)\).

Mặt khác, với \(n\ge2\), kích thước sau mỗi bước không thể giảm nhanh hơn một hệ số xấp xỉ 2. Cần \(\Omega(\log n)\) lần chia để từ \(n\) giảm về một hằng số. Mỗi bước có chi phí hằng số dương, nên \(T(n)=\Omega(\log n)\).

Kết hợp hai phía:

\[
T(n)=\Theta(\log n).
\]

Lập luận tương tự áp dụng cho truy hồi dùng \(\lfloor n/2\rfloor\), với điều kiện trường hợp cơ sở và miền \(n\) được xác định phù hợp.

### 6.2. Chặn truy hồi hai nhánh

Xét:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+\Theta(n).
\]

Ở mỗi mức, tổng kích thước các đoạn con đang được xử lý không vượt \(n\). Do đó chi phí cộng dồn tại một mức là \(O(n)\). Độ sâu cây là \(O(\log n)\), nên:

\[
T(n)=O(n\log n).
\]

Để có cận dưới, với phép chia cân bằng và chi phí kết hợp tuyến tính trên các nút có kích thước ít nhất 2, có \(\Theta(\log n)\) mức mà tổng kích thước các nút ở mức đó là \(\Theta(n)\). Mỗi mức tốn \(\Theta(n)\), suy ra:

\[
T(n)=\Omega(n\log n).
\]

Vậy:

\[
T(n)=\Theta(n\log n).
\]

Đây là cách giải thích bằng cây đệ quy. Nếu chi phí \(g(n)\) khác tuyến tính, cần tính lại tổng chi phí từng mức.

## 7. Không được tự ý thay hai nhánh bằng hai lần floor

Một lỗi thường gặp là viết:

\[
T(n)=2T(\lfloor n/2\rfloor)+g(n)
\]

cho mọi \(n\), dù thuật toán đang chia toàn bộ \(n\) phần tử thành hai đoạn rời nhau.

Nếu \(n=2k+1\), hai nhánh có kích thước \(k\) và \(k+1\), không phải \(k\) và \(k\). Viết hai lần floor sẽ mô tả tổng cộng \(2k=n-1\) phần tử, làm mất một phần tử nếu không có bước xử lý riêng.

Có ba tình huống cần phân biệt:

1. **Phân hoạch chính xác:** dùng floor và ceil để tổng kích thước hai nhánh bằng \(n\).
2. **Có phần dư xử lý riêng:** hai nhánh có thể cùng floor, nhưng chi phí xử lý phần tử dư phải xuất hiện trong \(g(n)\) hoặc một lời gọi khác.
3. **Bài toán con chồng lấn hoặc có phần tử được sao chép:** tổng kích thước bài toán con có thể lớn hơn \(n\); truy hồi phải phản ánh công việc lặp lại đó.

Chỉ được dùng \(2T(\lfloor n/2\rfloor)\) nếu mã nguồn và đặc tả thực sự tạo ra hai bài toán con như vậy, hoặc nếu đang dùng một cận trên đã được chứng minh.

## 8. Khi nào floor và ceil không thể bị bỏ qua?

Trong một số truy hồi, sai khác một đơn vị có thể ảnh hưởng đến tính đúng đắn, trường hợp cơ sở hoặc giá trị chính xác, dù không ảnh hưởng đến bậc tiệm cận.

### 8.1. Kích thước bằng 0 hoặc 1

Với \(n=0\), cả floor và ceil của \(n/2\) đều bằng 0. Nếu truy hồi gọi lại chính nó với kích thước 0 mà không có trường hợp cơ sở, thuật toán có thể không kết thúc.

Với \(n=1\):

\[
\lfloor1/2\rfloor=0,\qquad
\lceil1/2\rceil=1.
\]

Một truy hồi dùng ceil có thể gọi lại bài toán cùng kích thước 1. Vì vậy, điều kiện dừng thường phải là \(n\le1\), hoặc phải có một cách chia khác bảo đảm kích thước giảm nghiêm ngặt.

### 8.2. Truy hồi chỉ giảm một đơn vị

Xét:

\[
T(n)=T(\lceil n/2\rceil)+1.
\]

Kích thước giảm theo cấp số nhân nên có \(\Theta(\log n)\) mức.

Nhưng nếu truy hồi là:

\[
T(n)=T(\lfloor n/2\rfloor)+n,
\]

thì chi phí mỗi mức giảm theo kích thước hiện tại:

\[
n+\frac n2+\frac n4+\cdots=\Theta(n).
\]

Không thể kết luận chỉ bằng số mức; phải cộng chi phí ở từng mức.

### 8.3. Hàm chi phí có ngưỡng hoặc gián đoạn

Nếu \(g(n)\) thay đổi mạnh tại một số kích thước đặc biệt, thay floor/ceil bằng \(n/2\) có thể làm sai phân tích chi tiết. Ví dụ, một thuật toán có chi phí khác nhau khi kích thước là lũy thừa của 2, hoặc cần cấp phát khối có dung lượng làm tròn lên.

Khi đó, nên giữ nguyên floor/ceil trong truy hồi cho đến khi có một phép chặn hợp lệ.

## 9. Xử lý nhiều nhánh và phân hoạch không đều

Không phải thuật toán nào cũng chia thành hai nửa. Có thể chia một bài toán thành \(a\) phần với kích thước chênh lệch tối đa một đơn vị.

Đặt:

\[
q=\left\lfloor\frac na\right\rfloor,
\qquad
r=n\bmod a.
\]

Khi đó:

- Có \(r\) phần kích thước \(q+1\).
- Có \(a-r\) phần kích thước \(q\).

Tổng kích thước:

\[
r(q+1)+(a-r)q=aq+r=n.
\]

Đây là cách phân phối phần dư đều giữa các nhánh.

Ví dụ, chia 11 phần tử thành 3 nhóm:

\[
q=\lfloor11/3\rfloor=3,\qquad r=2.
\]

Có hai nhóm 4 phần tử và một nhóm 3 phần tử. Tổng vẫn là 11.

Một truy hồi có thể viết:

\[
T(n)=
rT(q+1)+(a-r)T(q)+g(n),
\]

nếu các nhánh cùng loại và chi phí của chúng có thể cộng như vậy. Nếu số nhánh hoặc kích thước phụ thuộc dữ liệu, cần mô tả đầy đủ hơn.

## 10. Chuyển đổi floor/ceil trong mã nguồn an toàn

Với \(n\ge0\) là số nguyên, phép chia nguyên trong nhiều ngôn ngữ lập trình làm tròn xuống:

\[
n//2=\lfloor n/2\rfloor.
\]

Để tính ceil của \(n/2\), một biểu thức thường gặp là:

\[
(n+1)//2.
\]

Tuy nhiên, nếu \(n\) gần giá trị lớn nhất của kiểu số nguyên, phép cộng \(n+1\) có thể tràn. Với số nguyên không âm và phép chia nguyên làm tròn xuống, có thể dùng:

\[
n//2+n\bmod2.
\]

Mã giả:

~~~text
floor_half = n / 2
ceil_half = n / 2 + n % 2
~~~

Cách viết này giả định phép chia trên số nguyên không âm trả phần nguyên và phép modulo trả 0 hoặc 1.

### 10.1. Tính điểm giữa không gây tràn

Với đoạn chỉ số \([left,right)\), không nên luôn tính:

~~~text
mid = (left + right) / 2
~~~

nếu **left + right** có thể vượt miền biểu diễn của kiểu số nguyên.

Cách an toàn hơn là:

~~~text
mid = left + (right - left) / 2
~~~

Vì \(right\ge left\), hiệu **right-left** không âm và thường nhỏ hơn hoặc bằng kích thước vùng chỉ số hợp lệ.

### 10.2. Ngữ nghĩa phép chia với số âm

Hàm sàn toán học và phép chia nguyên của ngôn ngữ lập trình có thể khác nhau với số âm. Một số ngôn ngữ cắt phần thập phân về 0, không làm tròn xuống âm vô cùng.

Ví dụ:

\[
\lfloor-3/2\rfloor=-2,
\]

nhưng phép chia nguyên cắt về 0 có thể trả về \(-1\).

Trong phân tích kích thước bài toán, \(n\) thường không âm nên khác biệt này không xuất hiện. Nhưng nếu công thức dùng số có dấu hoặc tọa độ âm, cần kiểm tra đúng ngữ nghĩa của ngôn ngữ.

## 11. Chứng minh truy hồi bằng quy nạp

Xét truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)+cn,
\]

với \(T(1)=d\), \(c,d>0\), và xử lý riêng \(n=0\) nếu miền đầu vào cho phép. Ta sẽ chứng minh \(T(n)=O(n\log n)\) bằng quy nạp mạnh.

Đặt:

\[
a=\lfloor n/2\rfloor,\qquad
b=\lceil n/2\rceil.
\]

Với \(n\ge3\), hai số \(a,b\) đều nằm trong khoảng từ 1 đến \(n-1\), đồng thời \(a+b=n\). Vì cả hai không vượt quá \(\lceil n/2\rceil\), ta có:

\[
\begin{aligned}
a\log_2 a+b\log_2 b
&\le n\log_2((n+1)/2)\\
&=n\log_2 n-n+n\log_2(1+1/n)\\
&\le n\log_2 n-n+\frac{1}{\ln 2}.
\end{aligned}
\]

Bất đẳng thức cuối dùng \(\ln(1+x)\le x\) với \(x\ge0\).

Chọn các hằng số \(A,B>0\) sao cho \(A\ge2c\), và \(B\) đủ lớn để cận cần chứng minh đúng tại các trường hợp cơ sở \(n=1,2\). Giả sử theo quy nạp mạnh rằng với mọi \(1\le k<n\):

\[
T(k)\le A k\log_2 k+B k.
\]

Khi đó:

\[
\begin{aligned}
T(n)
&=T(a)+T(b)+cn\\
&\le A(a\log_2 a+b\log_2 b)+Bn+cn\\
&\le A n\log_2 n+Bn-(A-c)n+\frac{A}{\ln 2}.
\end{aligned}
\]

Do \(A\ge2c\), ta có \(A-c\ge A/2\). Với \(n\ge3\), \((A-c)n\ge3A/2>A/\ln2\), nên số hạng cuối cùng không làm vượt cận \(A n\log_2 n+Bn\). Bước quy nạp được chứng minh. Kết hợp các trường hợp cơ sở, suy ra:

\[
T(n)=O(n\log n).
\]

Cận dưới \(\Omega(n\log n)\) có thể lấy từ cây đệ quy ở mục 6.2 khi chi phí kết hợp là tuyến tính trên mọi nút không phải lá. Vì vậy, trong mô hình đó \(T(n)=\Theta(n\log n)\). Chứng minh này cho thấy cần khai thác cả quan hệ \(a+b=n\) lẫn độ lệch tối đa một phần tử giữa hai nhánh; chỉ thay mỗi nhánh bằng \(n/2\) mà không lập luận sẽ bỏ mất bước kiểm soát số hạng tuyến tính.

## 12. Bảng tổng hợp các truy hồi thường gặp

Giả sử \(T(0)\) và \(T(1)\) được xác định để thuật toán dừng; các kết quả dưới đây áp dụng cho \(n\) đủ lớn.

| Truy hồi | Diễn giải | Bậc thường gặp |
|---|---|---|
| \(T(n)=T(\lfloor n/2\rfloor)+\Theta(1)\) | Một nhánh giảm gần một nửa | \(\Theta(\log n)\) |
| \(T(n)=T(\lceil n/2\rceil)+\Theta(1)\) | Một nhánh lớn nhất giảm gần một nửa | \(\Theta(\log n)\), nếu có cơ sở dừng đúng |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(1)\) | Hai phần phân hoạch, công việc mỗi nút hằng số | \(\Theta(n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)\) | Hai phần phân hoạch, kết hợp tuyến tính | \(\Theta(n\log n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+\Theta(n)\) | Một nhánh, xử lý tuyến tính mỗi mức | \(\Theta(n)\) |
| \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n^2)\) | Hai phần, xử lý bậc hai mỗi nút | \(\Theta(n^2)\) |

Bảng này không thay thế việc xác định điều kiện cơ sở và cách thuật toán tạo bài toán con. Nếu một nhánh không giảm kích thước, có phần tử dư được xử lý riêng hoặc các bài toán con chồng lấn, cần phân tích lại từ mã nguồn.

## 13. Những lỗi thường gặp

- **Chia \(n\) lẻ thành hai lần floor.** Nếu không xử lý phần dư, một phần tử có thể bị bỏ sót.
- **Dùng hai lần ceil cho một phân hoạch rời nhau.** Tổng kích thước có thể vượt \(n\), dẫn đến lặp dữ liệu hoặc mô tả sai thuật toán.
- **Không xác định đoạn chỉ số là đóng hay nửa mở.** Điều này dễ gây lỗi một phần tử ở biên.
- **Bỏ qua trường hợp cơ sở.** Với ceil, \(n=1\) có thể không giảm nếu không dừng đúng lúc.
- **Áp dụng Master theorem máy móc.** Dạng chuẩn \(aT(n/b)+f(n)\) không thể thay trực tiếp mọi truy hồi nhiều nhánh có kích thước khác nhau mà không chứng minh điều kiện.
- **Chỉ xét độ sâu mà quên chi phí mỗi mức.** Một cây có \(O(\log n)\) mức chưa đủ để kết luận tổng thời gian là \(O(\log n)\).
- **Nhầm cận trên với cận chặt.** Chứng minh \(O(n\log n)\) chưa tự động cho \(\Theta(n\log n)\).
- **Dùng phép cộng có thể tràn.** Công thức \((n+1)/2\) có thể tràn ở giới hạn kiểu số nguyên.
- **Nhầm phép chia nguyên với hàm sàn trên số âm.** Ngữ nghĩa phụ thuộc ngôn ngữ.
- **Không tính phần dư trong thuật toán nhiều nhánh.** Khi chia \(n\) phần tử thành \(a\) nhóm, phải phân phối đủ \(r=n\bmod a\) phần tử dư.

## 14. Quy trình phân tích truy hồi có floor và ceil

Khi gặp một thuật toán đệ quy chia bài toán theo kích thước nguyên, hãy làm theo các bước:

1. **Xác định tham số \(n\).** Nêu rõ đó là số phần tử, số ký tự, số bit hay một đại lượng khác.
2. **Ghi trường hợp cơ sở.** Xác định rõ \(n=0\), \(n=1\) hoặc các kích thước nhỏ khác.
3. **Mô tả cách phân hoạch.** Dùng đoạn chỉ số hoặc tập phần tử để xác định kích thước từng nhánh.
4. **Kiểm tra tổng kích thước.** Với phân hoạch rời nhau, tổng kích thước các nhánh phải bằng \(n\).
5. **Viết truy hồi đúng.** Giữ floor/ceil và cộng chi phí ngoài đệ quy.
6. **Kiểm tra tiến triển.** Mọi lời gọi đệ quy phải giảm theo một đại lượng phù hợp để cuối cùng đạt cơ sở.
7. **Chặn kích thước nhánh.** Dùng các bất đẳng thức floor/ceil để xác định độ sâu và tổng công việc.
8. **Cộng chi phí từng mức.** Không chỉ đếm số mức; phải tính tổng công việc của các nút ở mỗi mức.
9. **Chứng minh cận cần thiết.** Dùng quy nạp hoặc cây đệ quy để có cận trên và cận dưới nếu muốn kết luận \(\Theta\).
10. **Đối chiếu với mã nguồn.** Bảo đảm phần dư, chỉ số biên và phép chia nguyên được xử lý đúng.

## 15. Bài tập tự kiểm tra

1. Tính \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\) khi \(n=13\). Tổng hai kích thước bằng bao nhiêu?
2. Vì sao khi chia một mảng có 9 phần tử thành hai đoạn rời nhau cân bằng, kích thước phải là 4 và 5?
3. Với đoạn nửa mở \([l,r)\), nếu \(n=r-l\), điểm giữa \(m=l+\lfloor n/2\rfloor\) tạo ra hai đoạn có kích thước nào?
4. Viết truy hồi của Merge Sort khi \(n\) có thể lẻ.
5. Vì sao truy hồi của tìm kiếm nhị phân chỉ có một lời gọi đệ quy?
6. Giải thích vì sao \(T(n)=T(\lceil n/2\rceil)+\Theta(1)\) có bậc \(\Theta(\log n)\) nếu có trường hợp cơ sở phù hợp.
7. Một thuật toán chia \(n\) phần tử thành 3 nhóm gần bằng nhau. Nếu \(n=14\), kích thước các nhóm là bao nhiêu?
8. Vì sao không thể luôn thay \(T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)\) bằng \(2T(n/2)\) trong một chứng minh chính xác?
9. Nếu cây đệ quy có \(\Theta(\log n)\) mức và mỗi mức tốn \(\Theta(n)\), tổng thời gian là bao nhiêu?
10. Vì sao \((n+1)/2\) có thể không an toàn với số nguyên rất lớn?

**Đáp án gợi ý**

1. \(\lfloor13/2\rfloor=6\), \(\lceil13/2\rceil=7\); tổng bằng 13.
2. Vì hai đoạn phải rời nhau, bao phủ đủ 9 phần tử và chênh lệch kích thước không quá một.
3. Nửa trái có \(\lfloor n/2\rfloor\) phần tử; nửa phải có \(\lceil n/2\rceil\) phần tử.
4. \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)\), với cơ sở \(T(0),T(1)=\Theta(1)\).
5. Sau khi kiểm tra phần tử giữa, chỉ một trong hai nửa còn có thể chứa khóa; thuật toán chỉ tiếp tục trên nửa đó.
6. Mỗi bước giảm kích thước gần một nửa nên cần \(\Theta(\log n)\) bước để về cơ sở; mỗi bước tốn hằng số.
7. \(q=\lfloor14/3\rfloor=4\), \(r=14\bmod3=2\); hai nhóm có 5 phần tử và một nhóm có 4 phần tử.
8. Vì hai nhánh có thể khác kích thước một đơn vị; thay bằng \(n/2\) chỉ là xấp xỉ cần được chứng minh là không đổi bậc trong truy hồi đang xét.
9. \(\Theta(n\log n)\), vì có \(\Theta(\log n)\) mức và mỗi mức có tổng chi phí \(\Theta(n)\).
10. Vì phép cộng \(n+1\) có thể vượt giá trị lớn nhất của kiểu số nguyên trước khi phép chia được thực hiện.

## 16. Ghi nhớ

Khi \(n\) lẻ, chia cân bằng thành hai phần rời nhau cần một nhánh có \(\lfloor n/2\rfloor\) phần tử và nhánh còn lại có \(\lceil n/2\rceil\) phần tử. Tổng hai kích thước bằng \(n\), chênh nhau không quá một. Các hàm sàn và trần mô tả chính xác việc làm tròn trên miền số nguyên, giúp viết truy hồi đúng với cách thuật toán thực sự phân hoạch dữ liệu.

Trong phân tích tiệm cận, sai khác một đơn vị thường không đổi bậc tăng trưởng, nhưng không được bỏ qua khi chứng minh tính đúng đắn, xác định cơ sở hoặc kiểm tra thuật toán có tiến triển. Hãy giữ floor/ceil trong truy hồi ban đầu, xác định kích thước từng nhánh và chi phí mỗi mức, rồi mới rút gọn bằng chặn hoặc cây đệ quy.
