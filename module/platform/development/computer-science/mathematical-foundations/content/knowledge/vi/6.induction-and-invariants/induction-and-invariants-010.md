# Hàm biến thiên và lập luận về sự kết thúc

Một chương trình có thể cho kết quả đúng mỗi khi nó kết thúc nhưng vẫn không đáp ứng yêu cầu nếu có đầu vào khiến nó chạy mãi. Vì vậy, chứng minh tính đúng đắn cần xem xét cả kết quả lẫn khả năng kết thúc. **Hàm biến thiên** (variant function), còn gọi là hàm xếp hạng (ranking function), cung cấp một cách lập luận có hệ thống: mỗi bước lặp làm giảm một đại lượng nằm trong một miền không có chuỗi giảm vô hạn.

Trong nền tảng toán học cho khoa học máy tính, kỹ thuật này kết nối quy nạp, bất biến và tính đúng đắn của thuật toán. Bài học trình bày cách chọn hàm biến thiên, chứng minh nó giảm, áp dụng cho vòng lặp và đệ quy, cũng như xử lý thuật toán có nhiều vòng lặp lồng nhau.

## 1. Tính đúng đắn và sự kết thúc

Khi phân tích một chương trình, cần phân biệt hai câu hỏi:

- **Tính đúng từng phần (partial correctness):** nếu chương trình bắt đầu trong trạng thái thỏa tiền điều kiện và kết thúc, thì trạng thái cuối thỏa hậu điều kiện.
- **Tính kết thúc (termination):** chương trình thực sự kết thúc sau hữu hạn bước với mọi trạng thái đầu vào thuộc miền được yêu cầu.

Khi có cả hai thuộc tính, ta có thể kết luận chương trình **đúng hoàn toàn (total correctness)** đối với đặc tả đã cho.

Ví dụ, vòng lặp sau có thể không bao giờ kết thúc nếu \(n\) là số nguyên âm:

~~~text
i = n
while i != 0:
    i = i - 1
~~~

Nếu \(n\ge 0\), vòng lặp kết thúc sau \(n\) lần lặp. Nếu \(n<0\), giá trị \(i\) tiếp tục giảm và không bao giờ bằng 0. Do đó, muốn chứng minh kết thúc, phải nêu rõ miền đầu vào hoặc tiền điều kiện phù hợp.

Một chứng minh rằng “nếu vòng lặp kết thúc thì kết quả đúng” chưa trả lời được câu hỏi vòng lặp có kết thúc hay không.

## 2. Hàm biến thiên là gì?

**Hàm biến thiên** gán cho mỗi trạng thái đang thực thi một giá trị đo mức tiến triển về phía kết thúc. Ta thường ký hiệu:

\[
V:S\rightarrow\mathbb{N}
\]

Trong đó \(S\) là tập trạng thái có thể xuất hiện khi thực thi và \(\mathbb{N}\) là tập số tự nhiên, ở đây lấy \(\mathbb{N}=\{0,1,2,\ldots\}\).

Để dùng \(V\) chứng minh một vòng lặp kết thúc, cần chứng minh:

1. **Được xác định:** \(V\) có giá trị tại mọi trạng thái mà vòng lặp có thể tiếp tục.
2. **Không âm:** \(V(s)\in\mathbb{N}\) tại các trạng thái đó.
3. **Giảm nghiêm ngặt:** sau mỗi lần lặp, nếu vòng lặp tiếp tục thì \(V(s')<V(s)\).

Ba điều kiện này bảo đảm không thể có vô hạn lần lặp. Mỗi bước làm giảm một số tự nhiên ít nhất 1 đơn vị; không có dãy số tự nhiên giảm nghiêm ngặt vô hạn.

Ví dụ, dãy:

\[
7,6,5,4,3,2,1,0
\]

có thể giảm nghiêm ngặt nhưng chỉ chứa hữu hạn phần tử. Không thể tiếp tục chọn số tự nhiên nhỏ hơn mãi sau khi đã đến 0.

### Vì sao phải chọn miền có tính thứ tự tốt?

Chỉ biết một đại lượng giảm là chưa đủ. Nếu đại lượng có thể nhận mọi số nguyên, dãy:

\[
3,2,1,0,-1,-2,-3,\ldots
\]

giảm mãi mà không kết thúc.

Ngay cả một đại lượng luôn dương nhưng là số thực cũng chưa đủ. Dãy:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

giảm nghiêm ngặt và luôn dương nhưng có vô hạn phần tử. Vì vậy, miền giá trị của hàm biến thiên phải có tính **well-founded**: không tồn tại chuỗi giảm nghiêm ngặt vô hạn. Số tự nhiên với thứ tự thông thường là miền thường dùng nhất.

Trong các chứng minh phức tạp hơn, có thể dùng một tập có quan hệ thứ tự well-founded khác. Với nhiều vòng lặp lồng nhau, bộ các số tự nhiên có thứ tự từ điển cũng là một lựa chọn hữu ích.

## 3. Quy trình chứng minh vòng lặp kết thúc

Với vòng lặp dạng:

~~~text
while B:
    C
~~~

có thể thực hiện theo trình tự:

1. Xác định tiền điều kiện và các trạng thái mà vòng lặp có thể đi qua.
2. Chọn một đại lượng \(V\) phụ thuộc vào trạng thái.
3. Chứng minh khi điều kiện \(B\) đúng thì \(V\) được xác định và thuộc miền well-founded.
4. Chứng minh sau khi thực hiện thân vòng lặp \(C\), nếu vòng lặp tiếp tục thì giá trị mới của \(V\) nhỏ hơn giá trị cũ.
5. Kết luận vòng lặp chỉ có thể thực hiện hữu hạn lần, nên cuối cùng điều kiện \(B\) sai.

Lập luận này giả sử mỗi lần thực hiện thân vòng lặp cũng kết thúc. Nếu thân vòng lặp có lời gọi hàm hoặc vòng lặp khác, cần chứng minh riêng rằng phần đó kết thúc.

Nếu cần chứng minh cả kết quả, hãy kết hợp hàm biến thiên với bất biến vòng lặp. Bất biến giúp xác lập các điều kiện đúng trong suốt quá trình; hàm biến thiên giúp chứng minh quá trình không thể tiếp diễn vô hạn.

## 4. Ví dụ: vòng lặp đếm ngược

Xét chương trình:

~~~text
countdown(n):
    i = n
    while i > 0:
        process(i)
        i = i - 1
~~~

Giả sử đầu vào \(n\in\mathbb{N}\).

**Chọn hàm biến thiên:**

\[
V(i)=i
\]

Khi vòng lặp chạy, điều kiện \(i>0\) bảo đảm \(V(i)\) là số tự nhiên dương.

**Chứng minh giảm:**

Sau một lần lặp:

\[
i'=i-1
\]

Vì \(i>0\), ta có:

\[
V(i')=i-1<i=V(i)
\]

**Kết luận:** \(V\) là số tự nhiên không âm và giảm nghiêm ngặt sau mỗi lần lặp. Vì không có dãy số tự nhiên giảm nghiêm ngặt vô hạn, vòng lặp phải kết thúc. Khi thoát vòng lặp, điều kiện \(i>0\) sai, tức \(i\le 0\). Kết hợp với bất biến \(i\ge 0\), ta có \(i=0\).

Trong ví dụ này, \(i\) vừa là biến điều khiển vừa là hàm biến thiên. Trong chương trình khác, đại lượng đo tiến triển có thể là một biểu thức phức tạp hơn và không nhất thiết xuất hiện trực tiếp trong mã nguồn.

## 5. Ví dụ: thuật toán Euclid tìm ước chung lớn nhất

Thuật toán Euclid lặp để tìm ước chung lớn nhất của hai số nguyên không âm \(a,b\), với \(b>0\):

~~~text
gcd(a, b):
    while b != 0:
        r = a % b
        a = b
        b = r
    return a
~~~

Trong mỗi lần lặp, số dư \(r\) thỏa:

\[
0\le r<b
\]

Chọn hàm biến thiên:

\[
V(a,b)=b
\]

Ban đầu \(a,b\ge0\). Sau cập nhật, \(a'=b\ge0\) và \(b'=r\ge0\), nên \(a,b\) tiếp tục không âm. Đây là bất biến của thuật toán. Khi điều kiện vòng lặp đúng, \(b\ne0\); kết hợp với \(b\ge0\), ta có \(b>0\), nên \(V\) là số tự nhiên dương.

Sau một lần lặp, giá trị mới của biến \(b\) là \(r=a\bmod b\). Từ tính chất phép chia có dư:

\[
0\le V(a',b')=b'=r<b=V(a,b)
\]

Do đó \(V\) giảm nghiêm ngặt trong mỗi lần lặp. Vòng lặp kết thúc sau hữu hạn bước khi \(b=0\).

Lập luận này chứng minh sự kết thúc. Để chứng minh kết quả trả về là ước chung lớn nhất, cần thêm một lập luận về tính bảo toàn:

\[
gcd(a,b)=gcd(b,a\bmod b)
\]

Đẳng thức này cho biết mỗi bước cập nhật giữ nguyên ước chung lớn nhất. Khi vòng lặp kết thúc, \(b=0\), nên \(a\) chính là ước chung lớn nhất ban đầu. Như vậy, hàm biến thiên chứng minh kết thúc, còn bất biến toán học chứng minh kết quả.

## 6. Hàm biến thiên trong đệ quy

Một hàm đệ quy kết thúc khi các lời gọi con tiến dần đến trường hợp cơ sở và không thể tạo ra chuỗi lời gọi sâu vô hạn.

Ví dụ, hàm tính giai thừa:

~~~text
factorial(n):
    if n == 0:
        return 1
    return n * factorial(n - 1)
~~~

Với tiền điều kiện \(n\in\mathbb{N}\), chọn:

\[
V(n)=n
\]

Nếu \(n=0\), hàm đi vào trường hợp cơ sở và không gọi đệ quy nữa. Nếu \(n>0\), lời gọi tiếp theo nhận \(n-1\), thỏa:

\[
0\le n-1<n
\]

Do đó, đối số của mỗi lời gọi đệ quy giảm nghiêm ngặt trong tập số tự nhiên. Sau hữu hạn lần giảm, nó đạt 0 và kết thúc.

Với đệ quy có nhiều lời gọi con, cần bảo đảm mỗi nhánh gọi đệ quy đều có độ đo giảm. Nếu mỗi lần gọi chỉ sinh hữu hạn lời gọi con và không có nhánh đệ quy vô hạn, cây lời gọi sẽ hữu hạn. Điều kiện giảm trên mọi lời gọi con là phần cốt lõi của lập luận này.

## 7. Vòng lặp lồng nhau và thứ tự từ điển

Với vòng lặp lồng nhau, một biến có thể tăng hoặc được đặt lại khi vòng ngoài tiến lên. Vì vậy, không phải lúc nào cũng có một biến đơn lẻ giảm trong mọi bước.

Xét cấu trúc:

~~~text
i = 0
while i < n:
    j = 0
    while j < m:
        process(i, j)
        j = j + 1
    i = i + 1
~~~

Giả sử \(n,m\in\mathbb{N}\). Để theo dõi tiến triển của cả hai vòng lặp, xét cặp:

\[
V(i,j)=(n-i,\ m-j)
\]

và dùng thứ tự từ điển trên các cặp số tự nhiên. Theo thứ tự này, \((u_1,u_2)\) lớn hơn \((v_1,v_2)\) nếu:

- \(u_1>v_1\); hoặc
- \(u_1=v_1\) và \(u_2>v_2\).

Trong một lượt của vòng trong, \(i\) giữ nguyên còn \(j\) tăng 1, nên thành phần thứ nhất không đổi và thành phần thứ hai \(m-j\) giảm 1.

Có thể xem trạng thái tại đầu mỗi lượt vòng ngoài (sau khi đặt \(j=0\)) là một mốc so sánh. Trong cùng một lượt vòng ngoài, mỗi bước của vòng trong làm thành phần thứ hai giảm 1. Khi vòng trong kết thúc, vòng ngoài tăng \(i\) và lượt kế tiếp đặt \(j\) về 0; tại mốc đầu lượt mới, thành phần thứ nhất \(n-i\) đã giảm 1. Thành phần thứ hai được đặt lại về \(m\), nhưng không ảnh hưởng thứ tự từ điển vì thành phần thứ nhất đã giảm.

Các cặp số tự nhiên với thứ tự từ điển là well-founded, do đó không có chuỗi giảm từ điển vô hạn. Vòng lặp lồng nhau kết thúc.

Có thể đọc lập luận này theo hai mức: với mỗi giá trị cố định của \(i\), vòng trong kết thúc vì \(m-j\) giảm; sau đó mỗi lượt vòng ngoài làm \(n-i\) giảm và chỉ có hữu hạn lượt như vậy.

Khi \(m=0\), vòng trong không thực hiện lần nào; vòng ngoài vẫn tăng \(i\) cho đến \(n\). Khi \(n=0\), cả cấu trúc không thực hiện lần lặp nào. Các trường hợp biên này cũng kết thúc.

Với nhiều tầng lồng nhau, có thể dùng bộ \(k\) số tự nhiên và thứ tự từ điển tương ứng, miễn là chứng minh được mỗi bước làm giảm thành phần ưu tiên đầu tiên có thay đổi.

## 8. Vai trò của bất biến và hàm biến thiên

Bất biến và hàm biến thiên trả lời hai câu hỏi khác nhau:

| Công cụ | Câu hỏi | Điều cần chứng minh |
|---|---|---|
| Bất biến vòng lặp | Điều gì luôn đúng trong lúc chạy? | Đúng trước vòng lặp, được bảo toàn sau mỗi lần lặp |
| Hàm biến thiên | Vì sao vòng lặp không thể chạy mãi? | Thuộc miền well-founded và giảm nghiêm ngặt mỗi bước |

Ví dụ với vòng lặp đếm ngược:

- Bất biến: \(0\le i\le n\).
- Hàm biến thiên: \(V(i)=i\).

Bất biến xác nhận \(i\) luôn nằm trong miền hợp lệ và hỗ trợ kết luận khi vòng lặp thoát. Hàm biến thiên chứng minh số lần lặp hữu hạn.

Một đại lượng giảm không thay thế được bất biến cần thiết để chứng minh kết quả. Tương tự, một bất biến được bảo toàn không tự chứng minh vòng lặp kết thúc. Một chương trình có thể giữ nguyên một thuộc tính trong khi lặp vô hạn.

## 9. Những lỗi thường gặp khi chứng minh kết thúc

- **Chỉ nói biến giảm:** phải chỉ rõ biến hoặc biểu thức nào giảm sau mỗi bước và giảm trong miền nào.
- **Không chứng minh không âm:** một số nguyên có thể giảm vô hạn về phía âm.
- **Dùng số thực dương làm độ đo:** một dãy thực dương có thể giảm mãi mà không đạt 0.
- **Chỉ kiểm tra một số lần lặp:** các bước đầu giảm không chứng minh mọi bước về sau cũng giảm.
- **Bỏ qua điều kiện vòng lặp:** cần dùng điều kiện tiếp tục để chứng minh độ đo hợp lệ và giảm.
- **Chỉ xét một nhánh:** mọi đường thực thi có thể tiếp tục đều phải làm giảm độ đo.
- **Nhầm bất biến với hàm biến thiên:** bất biến được giữ nguyên về tính đúng; hàm biến thiên phải giảm theo thứ tự đã chọn.
- **Quên miền đầu vào:** thuật toán Euclid và giai thừa cần tiền điều kiện phù hợp để lập luận giảm có hiệu lực.
- **Bỏ qua cập nhật đặt lại trong vòng lặp lồng nhau:** cần xét toàn bộ trạng thái điều khiển, có thể dùng bộ độ đo từ điển.

## 10. Quy trình xây dựng chứng minh kết thúc

Khi phân tích một vòng lặp hoặc hàm đệ quy, hãy làm theo các bước:

1. **Xác định miền đầu vào:** ghi rõ các biến thuộc số tự nhiên, số nguyên hay một tập có thứ tự well-founded khác.
2. **Xác định trạng thái tiếp tục:** tìm điều kiện khiến vòng lặp chạy tiếp hoặc khiến hàm gọi đệ quy.
3. **Chọn độ đo:** tìm biểu thức phản ánh lượng công việc còn lại, số phần tử chưa xử lý, kích thước bài toán hoặc số dư.
4. **Chứng minh độ đo hợp lệ:** tại mọi trạng thái tiếp tục, độ đo phải được xác định và thuộc miền well-founded.
5. **Chứng minh giảm:** xét từng nhánh hoặc từng loại chuyển trạng thái để xác nhận độ đo giảm nghiêm ngặt.
6. **Kết luận hữu hạn bước:** dùng tính well-founded để loại trừ chuỗi thực thi vô hạn.
7. **Kết hợp bất biến:** nếu cần chứng minh cả kết quả, xác nhận bất biến và dùng điều kiện thoát để suy ra hậu điều kiện.

Một lựa chọn độ đo tốt thường gắn với mục tiêu còn lại của thuật toán. Nếu vòng lặp xử lý dãy, số phần tử chưa xử lý là một ứng viên tự nhiên; nếu thuật toán chia nhỏ bài toán, kích thước bài toán con thường là ứng viên; nếu vòng lặp Euclid tính số dư, số dư hiện tại là ứng viên.

## 11. Tự kiểm tra

**Bài 1.** Vì sao không thể dùng \(V(x)=x\) trên toàn bộ tập số nguyên để chứng minh vòng lặp luôn kết thúc khi mỗi bước giảm \(x\) đi 1?

Vì số nguyên không có cận dưới. Dãy \(3,2,1,0,-1,-2,-3,\ldots\) giảm nghiêm ngặt vô hạn. Cần thêm điều kiện miền, chẳng hạn \(x\in\mathbb{N}\), và bảo đảm vòng lặp không tiếp tục khi \(x=0\).

**Bài 2.** Với vòng lặp có điều kiện \(n>0\) và mỗi bước cập nhật \(n:=n-2\), tiền điều kiện nào đủ để dùng \(V(n)=n\) làm hàm biến thiên không âm?

Tiền điều kiện \(n\) là số chẵn không âm là đủ. Khi vòng lặp chạy, \(n>0\) và \(n\) chẵn nên \(n\ge2\). Sau cập nhật, \(n'=n-2\ge0\) và \(n'<n\). Nếu cho phép \(n\) là số lẻ, trường hợp \(n=1\) sẽ cập nhật thành \(-1\), khiến độ đo không còn thuộc \(\mathbb{N}\).

**Bài 3.** Trong thuật toán Euclid, vì sao có thể chọn số thứ hai \(b\) làm hàm biến thiên?

Khi vòng lặp tiếp tục, \(b>0\). Sau cập nhật, \(b'=a\bmod b\), và số dư thỏa \(0\le b'<b\). Vì vậy \(b\) là số tự nhiên giảm nghiêm ngặt.

**Bài 4.** Bất biến \(0\le i\le n\) có tự chứng minh vòng lặp với điều kiện \(i<n\) nhưng không thay đổi \(i\) kết thúc không?

Không. Bất biến được giữ nguyên nhưng không có tiến triển. Khi \(i<n\), vòng lặp có thể lặp vô hạn. Cần một hàm biến thiên giảm nghiêm ngặt.

**Bài 5.** Vì sao vòng lặp lồng nhau có thể cần độ đo từ điển?

Vì biến điều khiển vòng trong tăng rồi được đặt lại khi vòng ngoài tiến lên. Một thành phần của bộ độ đo có thể tăng trong lúc thành phần ưu tiên cao hơn giảm. Thứ tự từ điển cho phép biểu diễn sự tiến triển đó mà vẫn bảo đảm không có chuỗi giảm vô hạn.

Hàm biến thiên biến trực giác “mỗi bước tiến gần hơn đến kết thúc” thành một lập luận toán học có thể kiểm tra. Khi độ đo thuộc một miền well-founded và giảm nghiêm ngặt ở mọi bước tiếp tục, chương trình không thể thực thi vô hạn; kết hợp với bất biến, ta có cơ sở chứng minh cả sự kết thúc lẫn tính đúng đắn của thuật toán.
