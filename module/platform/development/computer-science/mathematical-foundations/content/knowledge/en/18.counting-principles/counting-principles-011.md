# Nguyên lý chuồng bồ câu và dạng tổng quát

Nguyên lý chuồng bồ câu diễn tả một giới hạn rất đơn giản: nếu có nhiều đối tượng hơn số nhóm chứa chúng, ít nhất một nhóm phải chứa từ hai đối tượng trở lên. Từ nhận xét này, ta có thể chứng minh sự tồn tại của va chạm băm, hai số có cùng phần dư, một đoạn liên tiếp có tổng chia hết, hoặc một tài nguyên phải chịu tải lớn.

Đây là công cụ của chương **Nguyên lý đếm**, phục vụ việc xây nền tảng toán học cho khoa học máy tính. Trọng tâm của bài là mô hình hóa đúng đối tượng và nhóm, viết lập luận tồn tại chặt chẽ, rồi phân biệt điều đã được bảo đảm với điều vẫn chưa biết về một thuật toán hay hệ thống.

## 1. Mô hình: đối tượng, nhóm và ánh xạ

Giả sử có hai tập hữu hạn:

- \(X\): tập các đối tượng, có \(m\) phần tử.
- \(Y\): tập các nhóm, có \(n\) phần tử, với \(n\ge 1\).

Mỗi đối tượng được gán vào **đúng một** nhóm qua một hàm:

\[
f:X\to Y.
\]

Với mỗi \(y\in Y\), đặt:

\[
c_y=|f^{-1}(\{y\})|.
\]

\(c_y\) là số đối tượng được gán vào nhóm \(y\). Các số này là số nguyên không âm và thỏa mãn:

\[
\sum_{y\in Y}c_y=m.
\]

Trong ngôn ngữ hình ảnh, \(X\) là những con bồ câu, \(Y\) là những chiếc chuồng. Tuy nhiên, khi giải bài, đối tượng có thể là khóa dữ liệu, số nguyên, chuỗi bit, yêu cầu xử lý hoặc trạng thái chương trình; nhóm có thể là giá trị băm, lớp đồng dư hoặc máy chủ.

| Bối cảnh | Đối tượng | Nhóm | Cách gán nhóm |
|---|---|---|---|
| Băm dữ liệu | Các khóa phân biệt | Các giá trị băm có thể có | Hàm băm |
| Chia hết | Các số nguyên đang xét | Các phần dư modulo \(n\) | Lấy phần dư chuẩn |
| Phân tải | Các công việc | Các máy xử lý | Quy tắc phân công |
| Phân loại chuỗi | Các chuỗi đang xét | Các độ dài có thể có | Lấy độ dài chuỗi |

Đếm đúng số nhóm **có thể nhận đối tượng** là phần quan trọng nhất của mô hình. Không cần mọi nhóm đều có đối tượng, nhưng mọi đối tượng phải thuộc một nhóm đã được tính.

## 2. Dạng cơ bản

### 2.1. Phát biểu

Nếu \(m>n\), khi phân \(m\) đối tượng vào \(n\) nhóm, tồn tại một nhóm chứa ít nhất hai đối tượng.

Viết bằng lượng từ:

\[
|X|>|Y|
\quad\Longrightarrow\quad
\exists x_1,x_2\in X:
\bigl(x_1\ne x_2\bigr)\land\bigl(f(x_1)=f(x_2)\bigr).
\]

Nói bằng ngôn ngữ hàm: **không có hàm đơn ánh từ một tập hữu hạn lớn hơn vào một tập hữu hạn nhỏ hơn**.

### 2.2. Chứng minh bằng phản chứng

Giả sử mỗi nhóm có nhiều nhất một đối tượng. Vì chỉ có \(n\) nhóm, tổng số đối tượng không vượt quá \(n\):

\[
m=\sum_{y\in Y}c_y\le \sum_{y\in Y}1=n.
\]

Điều này mâu thuẫn với \(m>n\). Vậy phải có nhóm chứa ít nhất hai đối tượng.

Lập luận không yêu cầu biết nhóm nào có nhiều đối tượng. Nó cũng không yêu cầu các đối tượng được phân ngẫu nhiên hoặc phân đều.

### 2.3. Vì sao phải là dấu lớn hơn nghiêm ngặt?

Với \(n\) đối tượng và \(n\) nhóm, mỗi nhóm có thể nhận đúng một đối tượng. Do đó, điều kiện \(m\ge n\) chưa đủ để bảo đảm hai đối tượng chung nhóm.

Chẳng hạn, 8 khóa có thể được gán vào 8 bucket mà không va chạm. Đến khóa phân biệt thứ 9, nếu bảng vẫn chỉ có 8 bucket, một bucket chắc chắn chứa ít nhất hai khóa.

## 3. Dạng tổng quát

### 3.1. Phát biểu theo trần của trung bình

Nếu phân \(m\) đối tượng vào \(n\ge 1\) nhóm, tồn tại một nhóm chứa ít nhất:

\[
\boxed{\left\lceil\frac{m}{n}\right\rceil}
\]

đối tượng.

Ký hiệu \(\lceil t\rceil\) là **trần** của \(t\): số nguyên nhỏ nhất không nhỏ hơn \(t\). Ví dụ:

\[
\left\lceil\frac{20}{6}\right\rceil=4,
\qquad
\left\lceil\frac{18}{6}\right\rceil=3.
\]

Mức chiếm chỗ lớn nhất không thể thấp hơn trung bình, và vì mức chiếm chỗ là số nguyên, ta làm tròn trung bình lên.

Nếu \(m=0\), kết luận chỉ là có nhóm chứa ít nhất 0 đối tượng, một mệnh đề đúng nhưng không cung cấp thông tin hữu ích. Trong các ứng dụng cần một nhóm không rỗng, ta xét \(m\ge 1\).

### 3.2. Chứng minh

Đặt:

\[
k=\left\lceil\frac{m}{n}\right\rceil.
\]

Giả sử mọi nhóm đều có ít hơn \(k\) đối tượng. Do số đối tượng trong mỗi nhóm là số nguyên, mỗi nhóm có nhiều nhất \(k-1\) đối tượng. Khi đó:

\[
m\le n(k-1).
\]

Nhưng từ định nghĩa của trần:

\[
k-1<\frac{m}{n},
\]

nên:

\[
n(k-1)<m.
\]

Hai bất đẳng thức mâu thuẫn. Do đó tồn tại nhóm chứa ít nhất \(k\) đối tượng.

### 3.3. Phát biểu theo ngưỡng cần bảo đảm

Nếu muốn bảo đảm có nhóm chứa ít nhất \(r\) đối tượng, với \(r\ge 1\), điều kiện tương ứng là:

\[
\boxed{m>n(r-1)}.
\]

Do \(m\) là số nguyên, cũng có thể viết:

\[
\boxed{m\ge n(r-1)+1}.
\]

Lý do: nếu mỗi nhóm chỉ chứa tối đa \(r-1\) đối tượng, toàn bộ \(n\) nhóm chứa được nhiều nhất \(n(r-1)\) đối tượng. Thêm một đối tượng buộc ít nhất một nhóm đạt \(r\).

Hai cách phát biểu tương đương vì:

\[
\left\lceil\frac{m}{n}\right\rceil\ge r
\quad\Longleftrightarrow\quad
m>n(r-1).
\]

**Ví dụ:** có 7 máy xử lý. Muốn bảo đảm ít nhất một máy được giao từ 5 công việc trở lên, cần tối thiểu:

\[
7(5-1)+1=29
\]

công việc, giả sử mỗi công việc được giao cho đúng một máy.

Với 28 công việc, vẫn có thể mỗi máy nhận đúng 4 công việc, nên chưa thể bảo đảm máy nào nhận 5 công việc.

## 4. Cận bảo đảm và phân bố thực tế

Phát biểu “có nhóm chứa ít nhất \(\lceil m/n\rceil\) đối tượng” không có nghĩa nhóm đông nhất luôn chứa **đúng** số đó.

Ví dụ, phân 20 đối tượng vào 6 nhóm:

| Phân bố số đối tượng | Nhóm đông nhất | Phù hợp với kết luận ít nhất 4? |
|---|---:|---|
| \(4,4,3,3,3,3\) | 4 | Có |
| \(8,4,2,2,2,2\) | 8 | Có |
| \(20,0,0,0,0,0\) | 20 | Có |

Nguyên lý cho một **cận dưới được bảo đảm** cho kích thước nhóm đông nhất, bất kể cách phân. Nó không cho cận trên nhỏ hơn tổng số đối tượng nếu không có giả thiết bổ sung.

### 4.1. Vì sao cận này không thể cải thiện nói chung?

Dùng phép chia có dư:

\[
m=qn+s,\qquad 0\le s<n.
\]

Ta có thể phân:

- \(s\) nhóm, mỗi nhóm \(q+1\) đối tượng.
- \(n-s\) nhóm, mỗi nhóm \(q\) đối tượng.

Nếu \(s=0\), mọi nhóm có \(q\) đối tượng và nhóm đông nhất có \(q=\lceil m/n\rceil\).

Nếu \(s>0\), nhóm đông nhất có \(q+1=\lceil m/n\rceil\).

Như vậy, luôn có một cách phân mà nhóm đông nhất chỉ đạt đúng cận đã nêu. Vì thế, không thể tăng cận bảo đảm này nếu chỉ biết \(m\) và \(n\).

### 4.2. Một kết luận đối xứng

Cũng tồn tại nhóm chứa nhiều nhất:

\[
\left\lfloor\frac{m}{n}\right\rfloor
\]

đối tượng, trong đó \(\lfloor t\rfloor\) là số nguyên lớn nhất không vượt quá \(t\).

Nếu mọi nhóm đều lớn hơn trung bình, tổng số đối tượng sẽ lớn hơn \(m\), điều không thể xảy ra. Kết luận này có thể chọn ra một nhóm rỗng; nó không bảo đảm một nhóm **không rỗng** có số lượng nhỏ như vậy.

## 5. Quy trình áp dụng vào bài toán

Một lời giải nên làm rõ năm bước:

1. Xác định những đối tượng đang được đếm.
2. Xây dựng nhóm và quy tắc gán mỗi đối tượng vào đúng một nhóm.
3. Đếm hoặc chặn trên số nhóm có thể có.
4. So sánh số đối tượng với sức chứa của các nhóm nếu kết luận mong muốn chưa xảy ra.
5. Dịch kết luận “chung nhóm” hoặc “có nhiều đối tượng trong một nhóm” về ngôn ngữ bài toán.

Mẫu lập luận tổng quát:

> Có \(m\) đối tượng và nhiều nhất \(n\) nhóm. Nếu mọi nhóm có nhiều nhất \(r-1\) đối tượng thì tổng số đối tượng không vượt quá \(n(r-1)\). Vì \(m>n(r-1)\), phải có một nhóm chứa ít nhất \(r\) đối tượng. Theo cách định nghĩa nhóm, điều đó có nghĩa là …

Có thể dùng một cận trên cho số nhóm nếu chưa biết chính xác. Chẳng hạn, nếu có **nhiều nhất** 10 nhóm và 31 đối tượng thì vẫn bảo đảm một nhóm chứa ít nhất 4 đối tượng.

Sai lầm thường nằm ở bước chọn nhóm. Nhóm phải được định nghĩa sao cho hai đối tượng chung nhóm kéo theo đúng tính chất cần chứng minh.

## 6. Ví dụ: hiệu của hai số chia hết cho n

**Bài toán:** cho \(n+1\) số nguyên, với \(n\ge 1\). Chứng minh rằng có hai số ở hai vị trí khác nhau mà hiệu của chúng chia hết cho \(n\).

Mỗi số nguyên có đúng một phần dư chuẩn trong tập:

\[
\{0,1,\ldots,n-1\}
\]

khi chia cho \(n\). Như vậy:

- Đối tượng: \(n+1\) lần xuất hiện của các số trong danh sách.
- Nhóm: \(n\) lớp phần dư modulo \(n\).
- Quy tắc gán: gán số vào lớp phần dư của nó.

Theo dạng cơ bản, có hai vị trí khác nhau chứa các số \(a\), \(b\) cùng phần dư:

\[
a\equiv b\pmod n.
\]

Suy ra:

\[
a-b\equiv0\pmod n,
\]

tức \(n\mid(a-b)\).

Các số trong danh sách không nhất thiết phân biệt. Nếu hai vị trí cùng chứa một số, hiệu bằng 0 vẫn chia hết cho \(n\). Nếu đề yêu cầu hai **giá trị phân biệt**, cần thêm giả thiết thích hợp, chẳng hạn các số ban đầu đôi một phân biệt.

**Ví dụ:** với \(n=5\), xét \(7,12,18,23,31,44\). Hai số 7 và 12 cùng có phần dư 2, nên hiệu của chúng chia hết cho 5.

Cách lập luận này không khẳng định mọi cặp số đều có hiệu chia hết cho \(n\); nó chỉ khẳng định tồn tại ít nhất một cặp.

## 7. Ví dụ: một đoạn liên tiếp có tổng chia hết cho n

**Bài toán:** với \(n\ge1\), cho một dãy gồm đúng \(n\) số nguyên:

\[
a_1,a_2,\ldots,a_n.
\]

Chứng minh rằng có một đoạn liên tiếp không rỗng có tổng chia hết cho \(n\).

### 7.1. Tạo các đối tượng phụ bằng tổng tiền tố

Định nghĩa:

\[
S_0=0,
\qquad
S_k=\sum_{i=1}^{k}a_i\quad(1\le k\le n).
\]

Có \(n+1\) tổng tiền tố \(S_0,S_1,\ldots,S_n\), nhưng chỉ có \(n\) lớp phần dư modulo \(n\).

Theo nguyên lý chuồng bồ câu, tồn tại hai chỉ số \(0\le i<j\le n\) sao cho:

\[
S_i\equiv S_j\pmod n.
\]

Do đó:

\[
S_j-S_i=a_{i+1}+a_{i+2}+\cdots+a_j\equiv0\pmod n.
\]

Vì \(i<j\), đoạn được chọn không rỗng. Vì đó là hiệu của hai tổng tiền tố, các phần tử của đoạn là liên tiếp.

Đối tượng của lập luận không phải các phần tử ban đầu mà là **các tổng tiền tố**. Đây là một kỹ thuật mô hình hóa quan trọng: tạo các đối tượng phụ sao cho việc hai đối tượng chung nhóm thể hiện cấu trúc đang cần tìm.

### 7.2. Ví dụ cụ thể

Cho dãy \(2,1,4,3,6\), với \(n=5\):

| Chỉ số tiền tố \(k\) | \(S_k\) | Phần dư modulo 5 |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 2 | 2 |
| 2 | 3 | 3 |
| 3 | 7 | 2 |
| 4 | 10 | 0 |
| 5 | 16 | 1 |

Hai tiền tố \(S_1\) và \(S_3\) cùng phần dư 2. Hiệu của chúng là:

\[
S_3-S_1=1+4=5.
\]

Vậy đoạn từ vị trí 2 đến vị trí 3 có tổng chia hết cho 5.

### 7.3. Chuyển chứng minh thành thuật toán Java

Ta chỉ cần lưu vị trí đầu tiên xuất hiện của mỗi phần dư. Khi một phần dư lặp lại, hai vị trí tương ứng xác định đoạn cần tìm.

```java
import java.util.Arrays;

public final class DivisibleSegment {
    // Trả về [left, right], hai đầu đều được tính, theo chỉ số từ 0.
    public static int[] find(int[] values) {
        int n = values.length;
        if (n == 0) {
            throw new IllegalArgumentException("Day phai khong rong");
        }

        int[] firstPrefix = new int[n];
        Arrays.fill(firstPrefix, -1);
        firstPrefix[0] = 0; // S_0 = 0, tiền tố có 0 phần tử.

        int remainder = 0;
        for (int prefixLength = 1; prefixLength <= n; prefixLength++) {
            // Ép sang long trước khi cộng; không cần lưu tổng tiền tố đầy đủ.
            remainder = (int) Math.floorMod(
                (long) remainder + values[prefixLength - 1],
                (long) n
            );

            int previousLength = firstPrefix[remainder];
            if (previousLength != -1) {
                return new int[] { previousLength, prefixLength - 1 };
            }
            firstPrefix[remainder] = prefixLength;
        }

        throw new IllegalStateException("Khong the xay ra theo dinh ly");
    }
}
```

`Math.floorMod` với môđun dương trả về phần dư trong khoảng từ 0 đến \(n-1\), kể cả khi phần tử đầu vào âm. Dùng trực tiếp `%` trong Java có thể cho kết quả âm và không phù hợp làm chỉ số mảng.

Biến `remainder` lưu phần dư của tổng tiền tố hiện tại, thay vì tổng có thể rất lớn. Phép cộng được thực hiện ở kiểu `long`; tổng của một phần dư kiểu `int` và một phần tử kiểu `int` nằm trong miền biểu diễn của `long`.

Thuật toán duyệt tối đa \(n\) phần tử, nên thời gian là \(O(n)\). Mảng vị trí dùng \(O(n)\) bộ nhớ. Bảo đảm tồn tại từ nguyên lý chuồng bồ câu giải thích vì sao, với đầu vào hợp lệ, vòng lặp chắc chắn tìm được một đoạn.

## 8. Ứng dụng trong khoa học máy tính

### 8.1. Va chạm của hàm băm

Giả sử một hàm băm nhận các khóa và trả về đúng \(b\) bit:

\[
h:K\to\{0,1\}^{b}.
\]

Miền đầu ra có \(2^b\) giá trị. Với bất kỳ tập gồm \(2^b+1\) khóa **phân biệt**, ít nhất hai khóa có cùng giá trị băm:

\[
x\ne y,
\qquad h(x)=h(y).
\]

Đây là một va chạm băm. Nếu đã xét \(m\) khóa phân biệt, còn có thể kết luận tồn tại một giá trị băm có ít nhất:

\[
\left\lceil\frac{m}{2^b}\right\rceil
\]

khóa ánh xạ tới nó.

Cần phân biệt hai mệnh đề:

- **Có nhiều khóa hơn số giá trị băm:** va chạm được bảo đảm, không cần giả thiết xác suất.
- **Có ít khóa hơn hoặc bằng số giá trị băm:** va chạm vẫn có thể xảy ra, nhưng nguyên lý này chưa bảo đảm nó.

Nguyên lý không cho biết có dễ tìm được cặp va chạm hay không. Nó cũng không tự cung cấp xác suất va chạm; những phân tích xác suất cần giả thiết về cách chọn khóa hoặc phân bố đầu ra.

### 8.2. Giới hạn của biểu diễn và nén

Một biểu diễn độ dài cố định \(b\) bit chỉ phân biệt được tối đa \(2^b\) trạng thái. Nếu hệ thống cần biểu diễn nhiều hơn \(2^b\) trạng thái mà vẫn phải khôi phục chính xác trạng thái gốc, ít nhất hai trạng thái sẽ có cùng biểu diễn, làm việc khôi phục không còn duy nhất.

Ví dụ, có \(2^{100}\) chuỗi bit độ dài 100, nhưng chỉ có \(2^{99}\) chuỗi bit độ dài 99. Không thể mã hóa mọi chuỗi 100 bit thành đúng 99 bit mà vẫn giải mã chính xác tất cả đầu vào.

Nếu cho phép đầu ra có độ dài bất kỳ nhỏ hơn 100, kể cả chuỗi rỗng, tổng số đầu ra có thể có là:

\[
1+2+2^2+\cdots+2^{99}=2^{100}-1.
\]

Con số này vẫn nhỏ hơn \(2^{100}\). Vì vậy, trong mô hình đầu ra chỉ gồm các bit đã tính và bộ giải mã không có thông tin phụ phân biệt từng đầu vào, không thể làm mọi chuỗi 100 bit đều ngắn đi mà vẫn nén không mất dữ liệu.

Điều này phù hợp với việc thuật toán nén có thể làm nhiều đầu vào ngắn hơn, nhưng không thể bảo đảm mọi đầu vào đều ngắn hơn.

### 8.3. Cận dưới cho tải lớn nhất

Nếu 1.001 công việc được giao cho 8 máy, mỗi công việc thuộc đúng một máy, tồn tại máy nhận ít nhất:

\[
\left\lceil\frac{1001}{8}\right\rceil=126
\]

công việc.

Đây là cận dưới cho số công việc trên máy bận nhất. Nó không bảo đảm mọi máy nhận từ 125 đến 126 công việc; để có một phân bố cân bằng như vậy, cần một cơ chế phân công thích hợp.

Nếu mỗi công việc mất đúng một đơn vị thời gian và mỗi máy thực hiện tuần tự các việc được giao, thời gian hoàn thành toàn bộ không thể nhỏ hơn 126 đơn vị. Nếu thời gian mỗi công việc khác nhau, việc chỉ đếm số lượng chưa đủ để kết luận cùng một cận về thời gian.

## 9. Mở rộng theo sức chứa khác nhau

Dạng quen thuộc giả định mỗi nhóm có cùng mức sức chứa được xét. Ta cũng có thể dùng sức chứa riêng:

\[
b_1,b_2,\ldots,b_n,
\]

trong đó \(b_i\) là số nguyên không âm.

Nếu có nhiều hơn:

\[
\sum_{i=1}^{n}b_i
\]

đối tượng thì tồn tại nhóm \(i\) chứa ít nhất \(b_i+1\) đối tượng.

Chứng minh: nếu nhóm nào cũng không vượt sức chứa riêng của nó thì tổng số đối tượng không vượt quá tổng sức chứa.

**Ví dụ:** ba vùng nhớ chứa được lần lượt 4, 6 và 9 bản ghi. Nếu mỗi bản ghi phải thuộc đúng một vùng, 20 bản ghi không thể đồng thời thỏa cả ba giới hạn sức chứa, vì:

\[
20>4+6+9=19.
\]

Kết luận là ít nhất một vùng vượt giới hạn của **chính vùng đó**. Không thể suy ra vùng nào bị vượt nếu chưa biết cách phân bổ.

Đặt tất cả \(b_i=r-1\) sẽ thu lại điều kiện \(m>n(r-1)\) của dạng tổng quát.

## 10. Những lỗi lập luận thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| Dùng \(m\ge n\) để bảo đảm hai đối tượng chung nhóm | Khi \(m=n\), mỗi nhóm có thể nhận đúng một đối tượng | Kiểm tra điều kiện \(m>n\) |
| Làm tròn xuống \(m/n\) khi tìm số lượng ít nhất trong nhóm đông nhất | Mức chiếm chỗ là số nguyên và ít nhất bằng trung bình | Dùng \(\lceil m/n\rceil\) |
| Kết luận mọi nhóm đều đạt cận | Nguyên lý chỉ bảo đảm tồn tại một nhóm | Giữ đúng lượng từ “có ít nhất một” |
| Kết luận nhóm đông nhất có đúng cận | Có thể có nhóm lớn hơn nhiều | Viết “ít nhất”, không viết “đúng” |
| Gán một đối tượng vào nhiều nhóm rồi dùng tổng sức chứa như cũ | Khi đó các số đếm có thể tính trùng đối tượng | Chọn một quy tắc gán duy nhất hoặc xây dựng lại mô hình |
| Đếm thiếu những nhóm có thể xuất hiện | Một số đối tượng có thể nằm ngoài các nhóm đã đếm | Chứng minh danh sách nhóm bao phủ mọi đối tượng |
| Xem trùng đối tượng đầu vào là va chạm của hai khóa phân biệt | Va chạm băm yêu cầu hai khóa khác nhau | Nêu rõ tập khóa đang xét là tập các giá trị phân biệt |
| Từ bảo đảm tồn tại suy ra thuật toán tìm kiếm nhanh | Chứng minh tồn tại chưa cho chi phí tìm kiếm | Phân tích thuật toán tìm đối tượng riêng |

Một cách tự kiểm tra hữu ích là thử trường hợp ở ngay dưới ngưỡng. Nếu muốn chứng minh cần \(n(r-1)+1\) đối tượng để bảo đảm một nhóm có \(r\) đối tượng, hãy thử phân \(n(r-1)\) đối tượng sao cho mỗi nhóm có đúng \(r-1\). Cấu hình đó giải thích vì sao dấu “+1” là cần thiết.

## 11. Bài tập tự luyện có lời giải

### Bài 1. Tìm cận bảo đảm

Phân 73 yêu cầu vào 9 hàng đợi. Có thể bảo đảm một hàng đợi có ít nhất bao nhiêu yêu cầu? Có thể bảo đảm 10 yêu cầu không?

**Lời giải:**

\[
\left\lceil\frac{73}{9}\right\rceil=9.
\]

Có ít nhất một hàng đợi có từ 9 yêu cầu trở lên. Không thể bảo đảm 10: có thể phân một hàng đợi 9 yêu cầu và tám hàng đợi còn lại mỗi hàng 8 yêu cầu, tổng là 73.

### Bài 2. Tìm số đối tượng tối thiểu

Có 12 loại mã lỗi. Cần thu thập tối thiểu bao nhiêu bản ghi để bảo đảm có ít nhất 6 bản ghi cùng loại, giả sử mỗi bản ghi thuộc đúng một loại?

**Lời giải:**

\[
12(6-1)+1=61.
\]

Với 60 bản ghi, mỗi loại có thể xuất hiện đúng 5 lần. Bản ghi thứ 61 buộc ít nhất một loại xuất hiện từ 6 lần trở lên.

### Bài 3. Tạo nhóm bằng một đặc trưng

Chọn 11 chuỗi nhị phân, mỗi chuỗi dài đúng 10 bit. Chứng minh rằng có hai chuỗi ở hai vị trí khác nhau có cùng số bit 1. Mệnh đề này có luôn đúng không?

**Lời giải:** mệnh đề chưa được bảo đảm. Số bit 1 có thể là một trong 11 giá trị:

\[
0,1,2,\ldots,10.
\]

Có thể chọn 11 chuỗi, mỗi chuỗi có một số lượng bit 1 khác nhau. Chẳng hạn, với mỗi \(k\) từ 0 đến 10, chọn chuỗi gồm \(k\) bit 1 rồi đến \(10-k\) bit 0.

Nếu có 12 chuỗi như vậy thì chắc chắn có hai vị trí có cùng số bit 1. Bài này cho thấy phải đếm cả hai biên 0 và 10 khi xác định số nhóm.

### Bài 4. Sửa một suy luận về băm

Một hàm băm có 256 giá trị đầu ra. Có người nói: “Nếu mới đưa vào 200 khóa phân biệt thì chưa thể có va chạm.” Suy luận đó đúng không?

**Lời giải:** không đúng. Với 200 khóa, nguyên lý chuồng bồ câu chưa bảo đảm va chạm, nhưng va chạm vẫn có thể xảy ra. Ví dụ, hai khóa trong số đó có thể được hàm băm gán cùng một giá trị.

Khi có 257 khóa phân biệt, va chạm mới được bảo đảm chỉ từ số lượng đầu vào và số giá trị đầu ra.

### Bài 5. Đọc đúng kết luận

Có 5 nhóm và 17 đối tượng. Chọn các phát biểu luôn đúng:

1. Có nhóm chứa ít nhất 4 đối tượng.
2. Mọi nhóm chứa ít nhất 3 đối tượng.
3. Có nhóm chứa nhiều nhất 3 đối tượng.
4. Nhóm đông nhất chứa đúng 4 đối tượng.

**Lời giải:** phát biểu 1 và 3 luôn đúng vì:

\[
\left\lceil\frac{17}{5}\right\rceil=4,
\qquad
\left\lfloor\frac{17}{5}\right\rfloor=3.
\]

Phát biểu 2 và 4 sai nói chung. Phân bố \((17,0,0,0,0)\) là phản ví dụ cho cả hai.

## 12. Các ý cần ghi nhớ

- Với \(m>n\), phân \(m\) đối tượng vào \(n\) nhóm sẽ có hai đối tượng chung nhóm.
- Với \(n\ge1\), luôn có nhóm chứa ít nhất \(\lceil m/n\rceil\) đối tượng.
- Muốn bảo đảm một nhóm chứa ít nhất \(r\) đối tượng, ngưỡng tối thiểu là \(n(r-1)+1\).
- Cận này đạt được bởi cách phân đều nhất có thể, nên không thể tăng nếu không có thêm giả thiết.
- Chọn đối tượng và nhóm là bước quyết định: đôi khi cần tạo đối tượng phụ như tổng tiền tố.
- Kết luận về sự tồn tại không tự cho biết vị trí, số nghiệm, xác suất hay chi phí tìm kiếm.