# Nguyên lý bù trừ cho nhiều tập hợp

Khi một đối tượng có thể thỏa mãn nhiều điều kiện cùng lúc, cộng số đối tượng của từng điều kiện thường làm kết quả bị đếm lặp. **Nguyên lý bù trừ** (*inclusion–exclusion principle*) sửa phần đếm lặp bằng cách cộng và trừ luân phiên các giao của tập hợp.

Trong khoa học máy tính, nguyên lý này xuất hiện khi đếm người dùng thỏa nhiều bộ lọc, số cấu hình tránh các điều kiện cấm, số cách phân công có ràng buộc hoặc số ánh xạ dùng đủ các nhãn. Để áp dụng đúng, cần xác định rõ vũ trụ đang đếm, ý nghĩa của mỗi tập và việc các điều kiện có thể cùng xảy ra.

## 1. Tại sao cộng trực tiếp lại sai?

Với hai tập hữu hạn \(A\) và \(B\), tổng \(|A|+|B|\) đếm mỗi phần tử của \(A\cap B\) hai lần. Vì thế:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Khi có ba tập, chỉ trừ các giao đôi vẫn chưa đủ:

\[
\begin{aligned}
|A\cup B\cup C|
={}&|A|+|B|+|C|\\
&-|A\cap B|-|A\cap C|-|B\cap C|\\
&+|A\cap B\cap C|.
\end{aligned}
\]

Xét một phần tử nằm trong cả ba tập:

- Nó được cộng 3 lần trong tổng kích thước các tập đơn.
- Nó bị trừ 3 lần trong tổng các giao đôi.
- Nó được cộng lại 1 lần ở giao ba.

Số lần xuất hiện cuối cùng là \(3-3+1=1\), đúng với việc phần tử đó chỉ chiếm một vị trí trong hợp.

Các số \(|A\cap B|\), \(|A\cap C|\), \(|B\cap C|\) **bao gồm** cả những phần tử thuộc tập thứ ba. Chúng không có nghĩa là “thuộc đúng hai tập”. Sự khác biệt này quyết định việc có cần cộng lại giao ba hay không.

## 2. Công thức cho nhiều tập hữu hạn

Cho \(A_1,A_2,\ldots,A_m\) là các tập hữu hạn, với \(m\ge1\). Đặt \([m]=\{1,2,\ldots,m\}\). Khi đó:

\[
\boxed{
\left|\bigcup_{i=1}^{m}A_i\right|
=
\sum_{\varnothing\ne S\subseteq[m]}
(-1)^{|S|+1}
\left|\bigcap_{i\in S}A_i\right|
}
\]

Ở đây \(S\) là tập các chỉ số được chọn. Chẳng hạn, \(S=\{1,3,4\}\) tương ứng với giao \(A_1\cap A_3\cap A_4\), mang dấu cộng vì có ba tập tham gia.

Nhóm các hạng theo số tập trong giao, ta có:

\[
\begin{aligned}
\left|\bigcup_{i=1}^{m}A_i\right|
={}&\sum_i|A_i|
-\sum_{i<j}|A_i\cap A_j|\\
&+\sum_{i<j<\ell}|A_i\cap A_j\cap A_\ell|
-\cdots\\
&+(-1)^{m+1}|A_1\cap\cdots\cap A_m|.
\end{aligned}
\]

Quy tắc dấu là:

| Số tập trong giao | Dấu |
|---:|:---:|
| 1 | \(+\) |
| 2 | \(-\) |
| 3 | \(+\) |
| 4 | \(-\) |
| \(j\) | \((-1)^{j+1}\) |

Các điều kiện \(i<j\), \(i<j<\ell\) giúp mỗi nhóm chỉ số xuất hiện đúng một lần. Nếu cộng cả \(A_i\cap A_j\) và \(A_j\cap A_i\), ta lại tạo ra đếm lặp trong chính công thức sửa đếm lặp.

Không cần các tập độc lập, rời nhau hay có kích thước bằng nhau. Công thức vẫn đúng khi có tập rỗng, khi hai tập bằng nhau hoặc khi một tập chứa tập khác. Trong bài học này, các phép cộng trừ kích thước được thực hiện trên những tập hữu hạn.

## 3. Chứng minh bằng số lần một phần tử được đếm

Ta chứng minh rằng mỗi phần tử trong hợp được tính đúng một lần, còn phần tử ngoài hợp không được tính.

Giả sử \(x\) thuộc đúng \(r\) trong số \(m\) tập, với \(r\ge1\).

Ở tầng giao gồm \(j\) tập, \(x\) xuất hiện trong đúng \(\binom{r}{j}\) giao: phải chọn \(j\) tập trong \(r\) tập chứa nó. Những giao có chứa một tập không chứa \(x\) không đóng góp cho phần tử này.

Tổng đóng góp của \(x\) ở vế phải là

\[
\sum_{j=1}^{r}(-1)^{j+1}\binom{r}{j}.
\]

Theo khai triển nhị thức:

\[
(1-1)^r
=\sum_{j=0}^{r}(-1)^j\binom{r}{j}
=0.
\]

Tách hạng \(j=0\), ta thu được

\[
\sum_{j=1}^{r}(-1)^{j+1}\binom{r}{j}=1.
\]

Nếu \(x\) không thuộc tập nào, nó không nằm trong bất kỳ giao không rỗng nào nên đóng góp bằng 0. Như vậy, mỗi phần tử có đóng góp đúng bằng chỉ báo của việc nó thuộc hợp. Cộng các đóng góp trên mọi phần tử hoàn tất chứng minh.

Ví dụ, phần tử thuộc đúng bốn tập có tổng đóng góp:

\[
\binom41-\binom42+\binom43-\binom44
=4-6+4-1=1.
\]

Chứng minh này giải thích vì sao các tầng giao phải tiếp tục đến cùng nếu muốn có công thức chính xác trong trường hợp tổng quát.

## 4. Ví dụ: tổng hợp người dùng của ba tính năng

Một hệ thống có 100 người dùng được định danh duy nhất. Gọi:

- \(A\): người dùng đã bật tính năng A.
- \(B\): người dùng đã bật tính năng B.
- \(C\): người dùng đã bật tính năng C.

Số liệu đã được loại trùng theo mã người dùng trong từng tập:

| Tập hoặc giao | Số người dùng |
|---|---:|
| \(A\) | 45 |
| \(B\) | 38 |
| \(C\) | 30 |
| \(A\cap B\) | 18 |
| \(A\cap C\) | 12 |
| \(B\cap C\) | 10 |
| \(A\cap B\cap C\) | 5 |

Số người dùng bật ít nhất một tính năng là

\[
45+38+30-18-12-10+5=78.
\]

Số người dùng chưa bật tính năng nào trong ba tính năng là

\[
100-78=22.
\]

Số người dùng chỉ bật A là

\[
|A\setminus(B\cup C)|
=45-18-12+5=20.
\]

Số người dùng bật A và B nhưng không bật C là

\[
|(A\cap B)\setminus C|=18-5=13.
\]

Ở đây, 18 là số bật **ít nhất** A và B; 13 mới là số bật **đúng** hai tính năng A, B trong ba tính năng đang xét.

Để công thức phù hợp với dữ liệu thực tế, mỗi phần tử cần có danh tính rõ ràng. Nếu bảng ghi sự kiện có nhiều dòng cho cùng một người, số dòng không thể được dùng trực tiếp thay cho kích thước tập người dùng.

## 5. Đếm các đối tượng không vi phạm điều kiện nào

Một dạng ứng dụng đặc biệt hữu ích là đếm phần bù của hợp.

Gọi \(U\) là tập hữu hạn gồm mọi ứng viên, và \(A_i\subseteq U\) là tập ứng viên vi phạm điều kiện thứ \(i\). Các ứng viên hợp lệ nằm trong

\[
U\setminus\bigcup_{i=1}^{m}A_i.
\]

Do đó:

\[
\boxed{
\left|U\setminus\bigcup_{i=1}^{m}A_i\right|
=|U|-\sum_i|A_i|
+\sum_{i<j}|A_i\cap A_j|
-\cdots
+(-1)^m|A_1\cap\cdots\cap A_m|
}
\]

Dấu đầu tiên của phần vi phạm là dấu trừ vì ta bắt đầu từ toàn bộ \(U\), rồi loại những ứng viên không hợp lệ.

Có thể viết gọn bằng cách đặt \(A_{\varnothing}=U\) và, với \(S\ne\varnothing\), đặt \(A_S=\bigcap_{i\in S}A_i\):

\[
\left|U\setminus\bigcup_{i=1}^{m}A_i\right|
=\sum_{S\subseteq[m]}(-1)^{|S|}|A_S|.
\]

Trong cách viết này, tập chỉ số rỗng có một vai trò rõ ràng: hạng tương ứng chính là \(|U|\), không phải 0.

### Quy trình mô hình hóa

1. Xác định rõ một ứng viên trong \(U\) là gì.
2. Định nghĩa từng điều kiện vi phạm bằng một tập \(A_i\).
3. Đếm ứng viên vi phạm đồng thời các điều kiện trong một nhóm chỉ số \(S\).
4. Áp dụng công thức với dấu theo \(|S|\).
5. Kiểm tra kết quả nằm trong khoảng từ 0 đến \(|U|\).

Việc đặt tên các tập vi phạm thường dễ hơn việc đếm trực tiếp những ứng viên cùng thỏa mọi yêu cầu.

## 6. Ứng dụng: số nguyên chia hết cho ít nhất một số

Đếm các số nguyên từ 1 đến 100 chia hết cho ít nhất một trong ba số 2, 3, 5.

Gọi \(A_d\) là tập các số trong đoạn này chia hết cho \(d\). Ta có:

\[
|A_d|=\left\lfloor\frac{100}{d}\right\rfloor.
\]

Một số thuộc đồng thời \(A_a\) và \(A_b\) khi nó chia hết cho \(\operatorname{lcm}(a,b)\), là bội chung nhỏ nhất của \(a,b\). Trong ví dụ này:

\[
\begin{aligned}
|A_2|&=50,&|A_3|&=33,&|A_5|&=20,\\
|A_2\cap A_3|&=16,&|A_2\cap A_5|&=10,&|A_3\cap A_5|&=6,\\
|A_2\cap A_3\cap A_5|&=3.
\end{aligned}
\]

Vậy số cần tìm là

\[
50+33+20-16-10-6+3=74.
\]

Có \(100-74=26\) số không chia hết cho cả ba số đã cho theo nghĩa: không chia hết cho 2, cũng không chia hết cho 3, và cũng không chia hết cho 5.

Với các số chia bất kỳ, phải dùng bội chung nhỏ nhất cho các giao. Không được luôn thay bằng tích. Chẳng hạn, chia hết cho cả 4 và 6 tương đương với chia hết cho 12, không phải bắt buộc chia hết cho 24.

## 7. Ứng dụng: đếm ánh xạ toàn ánh và phân công dùng đủ nhãn

Có \(n\ge1\) công việc phân biệt và \(m\ge1\) máy chủ phân biệt. Mỗi công việc phải được giao cho đúng một máy chủ. Cần đếm các cách giao sao cho máy chủ nào cũng nhận ít nhất một công việc.

Một cách phân công là một hàm từ tập \(n\) công việc vào tập \(m\) máy chủ. Yêu cầu dùng đủ máy chủ có nghĩa hàm phải **toàn ánh**.

Nếu chưa yêu cầu dùng đủ, mỗi công việc có \(m\) lựa chọn độc lập, nên có

\[
|U|=m^n
\]

cách phân công.

Đặt \(A_i\) là tập cách phân công khiến máy chủ \(i\) không nhận công việc nào. Với một nhóm \(S\) gồm \(j\) máy chủ bị bỏ trống, mọi công việc chỉ được chọn trong \(m-j\) máy chủ còn lại:

\[
\left|\bigcap_{i\in S}A_i\right|=(m-j)^n.
\]

Có \(\binom{m}{j}\) cách chọn nhóm \(S\). Bù trừ cho số phân công hợp lệ:

\[
\boxed{
\sum_{j=0}^{m}(-1)^j\binom{m}{j}(m-j)^n
}
\]

Ví dụ, 4 công việc và 3 máy chủ:

\[
3^4-\binom31 2^4+\binom32 1^4-\binom33 0^4
=81-48+3=36.
\]

Nếu \(n<m\), không thể giao ít nhất một công việc cho mỗi máy chủ, nên kết quả bằng 0; công thức bù trừ cũng cho kết quả đó. Nếu không có công việc, cần xử lý riêng: với \(m\ge1\), không có phân công nào dùng đủ tất cả máy chủ. Việc nêu miền \(n\ge1\) ở trên tránh phải giải thích \(0^0\) trong hạng cuối.

Điểm mấu chốt là giao của các tập \(A_i\) chỉ buộc **ít nhất** các máy chủ trong \(S\) rỗng. Những máy chủ khác vẫn có thể rỗng. Ta không thêm điều kiện rằng mọi máy chủ còn lại phải được dùng, vì điều đó sẽ làm sai ý nghĩa của giao.

## 8. Ứng dụng: hoán vị không có điểm cố định

Một hoán vị \(\pi\) của \(\{1,2,\ldots,n\}\) có điểm cố định tại \(i\) nếu \(\pi(i)=i\). Cần đếm các hoán vị không có điểm cố định nào, thường gọi là **hoán vị mất thứ tự** (*derangement*).

Vũ trụ \(U\) gồm \(n!\) hoán vị. Đặt \(A_i\) là tập hoán vị cố định phần tử \(i\).

Nếu một nhóm \(S\) gồm \(j\) phần tử đều bị cố định, còn \(n-j\) phần tử được hoán vị tự do:

\[
\left|\bigcap_{i\in S}A_i\right|=(n-j)!.
\]

Do đó, số hoán vị không có điểm cố định là

\[
\boxed{
D_n=\sum_{j=0}^{n}(-1)^j\binom{n}{j}(n-j)!
=n!\sum_{j=0}^{n}\frac{(-1)^j}{j!}
}
\]

Ví dụ, với \(n=4\):

\[
D_4=24-4\cdot6+6\cdot2-4\cdot1+1=9.
\]

Tập \(A_i\cap A_j\) cho phép các vị trí khác cũng cố định. Việc cho phép đó là cần thiết; bù trừ sẽ xử lý các giao lớn hơn ở những hạng tiếp theo.

Đây là một ví dụ về lợi ích của tính đối xứng: kích thước giao chỉ phụ thuộc vào số phần tử được chọn, nên có thể gom nhiều giao thành một hạng \(\binom{n}{j}(n-j)!\).

## 9. “Ít nhất một” khác với “đúng một”

Công thức hợp đếm các phần tử thuộc ít nhất một tập. Nếu đề bài hỏi thuộc đúng một, đúng hai hoặc đúng \(r\) tập, cần thay đổi cách kết hợp các giao.

Đặt

\[
S_j=
\sum_{\substack{T\subseteq[m]\\|T|=j}}
\left|\bigcap_{i\in T}A_i\right|,
\qquad 1\le j\le m.
\]

Đây là tổng kích thước các giao \(j\) tập, chưa phải số phần tử thuộc đúng \(j\) tập. Một phần tử thuộc đúng \(t\) tập đóng góp \(\binom{t}{j}\) lần vào \(S_j\).

Với ba tập, gọi \(N_r\) là số phần tử thuộc đúng \(r\) tập. Ta có:

\[
\begin{aligned}
N_3&=S_3,\\
N_2&=S_2-3S_3,\\
N_1&=S_1-2S_2+3S_3.
\end{aligned}
\]

Trong ví dụ người dùng:

\[
S_1=113,\qquad S_2=40,\qquad S_3=5.
\]

Suy ra:

\[
N_3=5,\qquad N_2=40-15=25,\qquad N_1=113-80+15=48.
\]

Tổng \(48+25+5=78\) khớp với số người bật ít nhất một tính năng.

Trong trường hợp tổng quát, với \(1\le r\le m\), số phần tử thuộc đúng \(r\) tập là

\[
N_r=\sum_{j=r}^{m}(-1)^{j-r}\binom{j}{r}S_j.
\]

Một cách hiểu công thức này là: chọn \(r\) điều kiện phải đúng, rồi dùng bù trừ để buộc mọi điều kiện còn lại sai. Mỗi phần tử thuộc đúng \(r\) tập chỉ ứng với một lựa chọn đầy đủ các tập chứa nó; những phần tử thuộc nhiều hơn \(r\) tập bị triệt tiêu.

## 10. Khi chưa biết đủ các giao

Với \(S_j\) như trên, công thức đầy đủ là

\[
\left|\bigcup_i A_i\right|=S_1-S_2+S_3-\cdots.
\]

Nếu chỉ biết một số tầng giao đầu tiên, thường không thể kết luận chính xác kích thước hợp. Tuy nhiên, các tổng cắt ngắn tạo ra cận, được gọi là các bất đẳng thức Bonferroni:

- Dừng sau tầng lẻ cho một cận trên.
- Dừng sau tầng chẵn cho một cận dưới.

Đặc biệt:

\[
S_1-S_2\le\left|\bigcup_iA_i\right|\le S_1.
\]

Lý do có thể thấy trên từng phần tử. Một phần tử thuộc \(t\ge1\) tập được cộng \(t\) lần trong \(S_1\), nên tổng này ít nhất bằng 1 đối với phần tử đó. Trong \(S_1-S_2\), đóng góp là \(t-\binom{t}{2}\), luôn không vượt quá 1. Cộng theo phần tử cho hai bất đẳng thức trên.

Với số liệu ba tính năng, nếu chưa biết giao ba nhưng đã biết các tập đơn và giao đôi, ta có cận dưới \(113-40=73\). Nếu biết vũ trụ có 100 người dùng, có thể kết hợp cận trên hiển nhiên để được

\[
73\le|A\cup B\cup C|\le100.
\]

Đây là các cận hợp lệ; chúng không nhất thiết là những cận chặt nhất có thể suy ra từ toàn bộ dữ liệu. Không được tự coi giao ba bằng 0 chỉ vì bảng chưa ghi nhận con số đó.

## 11. Cài đặt bù trừ bằng mặt nạ bit trong Java

Với \(m\) tập, mỗi tập con chỉ số có thể biểu diễn bằng một mặt nạ bit. Bit thứ \(i\) bằng 1 khi chọn tập \(A_{i+1}\). Có \(2^m-1\) mặt nạ khác 0.

Giả sử đã có mảng `intersectionCounts`:

- `intersectionCounts[mask]` là kích thước giao của các tập được chọn trong `mask`.
- Ô 0 có thể lưu kích thước vũ trụ; hàm đếm hợp dưới đây không sử dụng ô đó.
- Các số liệu phải là kích thước giao thực sự, bao gồm cả phần tử có thể thuộc thêm những tập khác.

Ví dụ với ba tập, mặt nạ `011` chọn A và B, còn `101` chọn A và C.

```java
import java.math.BigInteger;

public class InclusionExclusion {
    public static BigInteger countUnion(long[] intersectionCounts) {
        int length = intersectionCounts.length;
        if (length < 2 || (length & (length - 1)) != 0) {
            throw new IllegalArgumentException("Array length must be 2^m, m >= 1");
        }

        BigInteger total = BigInteger.ZERO;
        for (int mask = 1; mask < length; mask++) {
            if (intersectionCounts[mask] < 0) {
                throw new IllegalArgumentException("Counts must be nonnegative");
            }

            BigInteger term = BigInteger.valueOf(intersectionCounts[mask]);
            int selectedSets = Integer.bitCount(mask);
            if ((selectedSets & 1) == 1) {
                total = total.add(term);
            } else {
                total = total.subtract(term);
            }
        }
        return total;
    }

    public static void main(String[] args) {
        // Thứ tự: U, A, B, AB, C, AC, BC, ABC.
        long[] counts = {100, 45, 38, 18, 30, 12, 10, 5};

        BigInteger union = countUnion(counts);
        BigInteger none = BigInteger.valueOf(counts[0]).subtract(union);
        System.out.println(union); // 78
        System.out.println(none);  // 22
    }
}
```

`BigInteger` giúp tránh tràn khi cộng trừ nhiều hạng trung gian. Các giá trị đầu vào trong ví dụ được giới hạn bởi kiểu `long`; nếu bản thân từng kích thước giao vượt giới hạn đó, cần đổi luôn kiểu dữ liệu đầu vào.

Hàm kiểm tra kích thước mảng và dấu của các số đếm, nhưng không chứng minh rằng mọi số liệu trong mảng có thể đồng thời đến từ một hệ tập hợp hợp lệ. Tính nhất quán của dữ liệu là điều kiện đầu vào.

### Chi phí tính toán

Vòng lặp dùng \(O(2^m)\) phép cộng trừ số nguyên lớn; chi phí theo bit còn phụ thuộc kích thước các số. Mảng đầu vào cần \(O(2^m)\) ô. Chi phí tạo ra từng kích thước giao chưa được tính trong các con số này.

Vì vậy, công thức tổng quát phù hợp khi số điều kiện vừa phải hoặc khi các giao có cấu trúc đặc biệt. Nếu kích thước giao chỉ phụ thuộc vào số tập tham gia, có thể gom các giao theo kích thước nhóm như ở bài toán toàn ánh và hoán vị mất thứ tự.

Nếu đã có danh sách phần tử và chỉ cần hợp các tập, dùng một cấu trúc tập hợp để loại trùng có thể trực tiếp hơn. Bù trừ đặc biệt hữu ích khi các kích thước giao có công thức dễ tính nhưng không tiện liệt kê mọi phần tử.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Cộng kích thước các tập đơn rồi dừng | Phần tử thỏa nhiều điều kiện bị đếm lặp |
| Chỉ trừ giao đôi khi vẫn có giao ba | Phần tử thuộc ba tập bị trừ quá mức |
| Dùng số “thuộc đúng hai tập” thay cho kích thước giao đôi | Công thức tổng quát không còn đúng với dữ liệu đã thay nghĩa |
| Coi điều kiện độc lập dù chưa được cho | Tự suy kích thước giao bằng phép nhân không có cơ sở |
| Đếm mỗi nhóm chỉ số theo nhiều thứ tự | Cùng một giao bị đưa vào công thức nhiều lần |
| Nhầm dấu của công thức hợp và công thức phần bù | Phải xác định bắt đầu từ 0 hay từ \(\lvert U\rvert\) |
| Bỏ qua giao chưa biết | Thiếu dữ kiện không có nghĩa giao rỗng |
| Dùng tích thay cho bội chung nhỏ nhất trong bài chia hết | Loại mất các bội chung hợp lệ |
| Trộn số dòng dữ liệu với số đối tượng phân biệt | Kích thước các tập không còn đếm cùng loại đối tượng |
| Tính bằng kiểu số nhỏ | Tổng trung gian hoặc kết quả có thể tràn số |

Một kiểm tra đơn giản là kết quả hợp phải ít nhất bằng kích thước tập lớn nhất và không vượt quá tổng kích thước các tập đơn. Nếu có vũ trụ \(U\), hợp cũng không được vượt \(|U|\). Các kiểm tra này giúp phát hiện sai sót, nhưng vượt qua chúng chưa bảo đảm toàn bộ dữ liệu là đúng.

## 13. Bài tập tự luyện có lời giải

### Bài 1. Ba điều kiện chồng lấn

Cho \(|A|=30\), \(|B|=25\), \(|C|=20\), các giao đôi lần lượt là 10, 8, 6 và giao ba bằng 3. Tính kích thước hợp.

**Lời giải:**

\[
|A\cup B\cup C|=30+25+20-10-8-6+3=54.
\]

### Bài 2. Phần tử thuộc cả bốn tập

Trong công thức bù trừ của bốn tập, một phần tử thuộc cả bốn tập được tính bao nhiêu lần?

**Lời giải:** nó nằm trong 4 tập đơn, 6 giao đôi, 4 giao ba và 1 giao bốn. Tổng đóng góp là

\[
4-6+4-1=1.
\]

### Bài 3. Các điều kiện chia hết có liên hệ

Trong các số từ 1 đến 60, có bao nhiêu số chia hết cho 4 hoặc 6?

**Lời giải:** giao tương ứng với chia hết cho \(\operatorname{lcm}(4,6)=12\). Do đó:

\[
\left\lfloor\frac{60}{4}\right\rfloor
+\left\lfloor\frac{60}{6}\right\rfloor
-\left\lfloor\frac{60}{12}\right\rfloor
=15+10-5=20.
\]

### Bài 4. Dùng đủ máy chủ

Có 3 công việc phân biệt và 2 máy chủ phân biệt. Có bao nhiêu cách phân công sao cho cả hai máy chủ đều được dùng?

**Lời giải:** có \(2^3=8\) cách tổng cộng. Có một cách dồn tất cả vào máy thứ nhất và một cách dồn tất cả vào máy thứ hai. Kết quả là

\[
2^3-\binom21 1^3+\binom22 0^3=8-2=6.
\]

### Bài 5. Vì sao cần giao ba?

Biết kích thước ba tập đơn và ba giao đôi có luôn đủ để tính chính xác kích thước hợp không?

**Lời giải:** không. Xét hai hệ tập hợp:

- Hệ thứ nhất: \(A=\{a,b\}\), \(B=\{a,c\}\), \(C=\{b,c\}\). Mỗi tập có 2 phần tử, mỗi giao đôi có 1 phần tử, giao ba rỗng và hợp có 3 phần tử.
- Hệ thứ hai: \(A=\{t,a\}\), \(B=\{t,b\}\), \(C=\{t,c\}\). Mỗi tập vẫn có 2 phần tử, mỗi giao đôi vẫn có 1 phần tử, nhưng giao ba có 1 phần tử và hợp có 4 phần tử.

Như vậy, cùng số liệu tập đơn và giao đôi vẫn có thể cho hai kích thước hợp khác nhau. Nếu chưa xác định được giao ba từ thông tin khác thì vẫn thiếu một hạng của công thức.

Khi áp dụng bù trừ, hãy gắn mỗi hạng với một tập ứng viên cụ thể và kiểm tra số lần một phần tử được đếm. Cách lập luận này giúp sử dụng công thức đúng trong những mô hình mới, từ truy vấn dữ liệu đến đếm cấu hình và phân tích các điều kiện ràng buộc.
