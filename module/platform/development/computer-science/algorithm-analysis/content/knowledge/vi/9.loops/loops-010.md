# Con trỏ không quay lại và cách đếm tổng số lần tiến

*Chương: Vòng lặp*

Một đoạn chương trình có thể chứa vòng lặp lồng nhau nhưng không nhất thiết chạy trong thời gian bậc hai. Điều quyết định là tổng số lần thân vòng lặp bên trong thực sự được thực hiện. Nếu một con trỏ chỉ tiến về phía trước và không bao giờ quay lại, tổng số lần nó tiến trong toàn bộ chương trình bị chặn bởi chiều dài dữ liệu. Nhờ vậy, nhiều thuật toán hai con trỏ hoặc cửa sổ trượt chỉ cần thời gian tuyến tính dù có một vòng while nằm bên trong vòng for.

Kỹ thuật này thường được gọi là **đếm tổng số lần tiến** hoặc **lập luận con trỏ đơn điệu**. Thay vì nhân số vòng lặp ngoài với số bước tối đa của vòng lặp trong, ta đếm số lần một vị trí có thể được đi qua trên toàn bộ quá trình.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Lập luận con trỏ đơn điệu là một cách đếm thao tác quan trọng khi phân tích các vòng lặp phụ thuộc nhau.

## 1. Ý tưởng: một vị trí chỉ được đi qua hữu hạn lần

Giả sử mảng có \(n\) phần tử và con trỏ \(j\) bắt đầu ở vị trí 0. Trong quá trình xử lý, \(j\) chỉ được tăng:

\[
0\le j_0\le j_1\le\cdots\le j_t\le n.
\]

Vì \(j\) không giảm và không vượt quá \(n\), tổng số lần tăng của nó không thể vượt quá \(n-j_0\), do đó không vượt quá \(n\).

Điều này vẫn đúng nếu mỗi lần tăng xảy ra trong một vòng while được gọi từ nhiều vòng lặp ngoài. Mỗi lần vào vòng lặp ngoài, con trỏ có thể tiếp tục từ vị trí cũ, nhưng không bắt đầu lại từ đầu. Toàn bộ chương trình chỉ có tối đa \(n\) lần tăng con trỏ.

Ví dụ:

~~~python
j = 0
for i in range(n):
    while j < n and dieu_kien(i, j):
        j += 1
~~~

Vòng for chạy \(n\) lần. Nhìn riêng một lần chạy của while, nó có thể tăng \(j\) đến \(n\), tức tối đa \(O(n)\) lần. Nhưng không thể xảy ra \(n\) lần chạy ngoài mà mỗi lần while lại tăng \(j\) thêm \(n\) lần, vì \(j\) không được đặt lại về 0. Tổng số lần thực hiện thân while trên toàn bộ chương trình là tối đa \(n\).

Nếu mỗi lần kiểm tra điều kiện và mỗi lần xử lý có chi phí \(O(1)\), tổng thời gian là \(O(n)\), không phải \(O(n^2)\).

## 2. Mô hình hóa con trỏ đơn điệu

Một con trỏ đơn điệu là chỉ số hoặc vị trí thỏa mãn:

- Nó bắt đầu tại một vị trí đã xác định.
- Mỗi lần cập nhật, nó chỉ di chuyển theo một hướng.
- Nó không quay về vị trí cũ.
- Phạm vi di chuyển bị chặn bởi kích thước dữ liệu hoặc một giới hạn khác.

Với con trỏ tăng, ta thường có:

\[
j_{\mathrm{đầu}}\le j_{\mathrm{cuối}}\le n.
\]

Với con trỏ giảm từ cuối mảng, ta thường có:

\[
0\le j_{\mathrm{cuối}}\le j_{\mathrm{đầu}}.
\]

Nếu một con trỏ chỉ tăng từ 0 đến \(n\), số lần tăng tối đa là \(n\). Nếu nó chỉ giảm từ \(n-1\) xuống \(-1\), số lần giảm cũng tối đa là \(n\).

Không nhất thiết mỗi bước phải di chuyển đúng một ô. Nếu con trỏ nhảy về phía trước, số lần cập nhật còn có thể ít hơn. Điều quan trọng là tổng quãng đường theo hướng di chuyển bị chặn, hoặc số lần cập nhật được chặn trực tiếp.

### 2.1. Đếm số lần cập nhật và số lần kiểm tra

Một vòng while thường kiểm tra điều kiện thêm một lần cuối cùng khi điều kiện sai:

~~~python
while j < n and dieu_kien(j):
    j += 1
~~~

Nếu thân vòng lặp chạy \(r\) lần, điều kiện thường được đánh giá \(r+1\) lần, trừ khi quá trình kết thúc do đoản mạch ở một thành phần điều kiện. Vì \(r\le n\), số lần kiểm tra cũng là \(O(n)\).

Nếu vòng while được đặt trong vòng for chạy \(n\) lần, có tối đa \(n\) lần kiểm tra thất bại cuối mỗi lần vào vòng ngoài, cộng tối đa \(n\) lần kiểm tra thành công tương ứng với các lần tăng con trỏ. Tổng số kiểm tra là \(O(n)\).

Vì vậy, khi đếm chi phí, không chỉ đếm số lần thân vòng lặp chạy; hãy tính cả số lần kiểm tra điều kiện, khởi tạo và cập nhật. Các thành phần này vẫn có cùng bậc tuyến tính.

## 3. Chứng minh cận tuyến tính bằng phương pháp tổng

Xét đoạn mã:

~~~python
j = 0
for i in range(n):
    while j < n and a[j] < nguong(i):
        j += 1
    xu_ly(i, j)
~~~

Giả sử:

- nguong(i) được tính trong \(O(1)\).
- Mỗi lần kiểm tra a[j] < nguong(i) tốn \(O(1)\).
- xu_ly(i, j) tốn \(O(1)\).
- Con trỏ j không bị gán lại trong vòng for, chỉ được tăng.

Đặt \(r_i\) là số lần thân while chạy khi xử lý giá trị \(i\). Tổng số lần tăng con trỏ là:

\[
R=\sum_{i=0}^{n-1}r_i.
\]

Mỗi lần tăng làm \(j\) tăng thêm 1. Ban đầu \(j=0\), và trong suốt quá trình \(j\le n\). Do đó:

\[
\sum_{i=0}^{n-1}r_i=j_{\mathrm{cuối}}-j_{\mathrm{đầu}}\le n.
\]

Vòng for có \(n\) lần lặp. Mỗi lần có chi phí cố định ngoài vòng while; số lần kiểm tra điều kiện while không vượt quá số lần tăng cộng số lần vào vòng ngoài. Vì thế:

\[
T(n)=O(n)+O(R)=O(n).
\]

Đây là một chứng minh cận trên tổng thể. Nó không yêu cầu mỗi \(r_i\) phải nhỏ; một lần lặp ngoài có thể làm con trỏ tiến rất nhiều, miễn là những lần lặp sau không bắt nó quay lại.

## 4. Ví dụ 1: trộn hai mảng đã sắp xếp

Cho hai mảng tăng dần \(A\) và \(B\), có độ dài lần lượt là \(n\) và \(m\). Ta muốn tạo mảng \(C\) chứa tất cả phần tử của hai mảng theo thứ tự tăng dần.

~~~python
def tron(A, B):
    i = 0
    j = 0
    C = []

    while i < len(A) and j < len(B):
        if A[i] <= B[j]:
            C.append(A[i])
            i += 1
        else:
            C.append(B[j])
            j += 1

    while i < len(A):
        C.append(A[i])
        i += 1

    while j < len(B):
        C.append(B[j])
        j += 1

    return C
~~~

### 4.1. Đếm số lần tiến

Con trỏ \(i\) chỉ tăng và không vượt quá \(n\), nên nó tăng tối đa \(n\) lần. Con trỏ \(j\) chỉ tăng và không vượt quá \(m\), nên nó tăng tối đa \(m\) lần.

Mỗi vòng lặp chính thực hiện đúng một trong hai việc: tăng \(i\) hoặc tăng \(j\). Khi vòng lặp chính dừng, ít nhất một mảng đã hết. Hai vòng lặp cuối chỉ đưa phần còn lại của mảng chưa hết vào kết quả.

Tổng số lần tăng hai con trỏ là:

\[
R_i+R_j\le n+m.
\]

Mỗi phần tử được thêm vào \(C\) đúng một lần, nên có đúng \(n+m\) lần thêm phần tử. Tổng thời gian:

\[
T(n,m)=O(n+m).
\]

### 4.2. Vì sao không phải O(nm)?

Không có thao tác nào quay lại so sánh một phần tử đã được lấy khỏi đầu mảng. Mỗi vòng lặp chính tiêu thụ một phần tử từ \(A\) hoặc \(B\). Dù có hai con trỏ và một vòng lặp, tổng số lần tiến bị chặn bởi tổng số phần tử.

Nếu \(n=m\), thời gian là \(O(n)\). Nếu hai độ dài độc lập, cách viết chính xác hơn là \(O(n+m)\).

## 5. Ví dụ 2: tìm hai số có tổng bằng mục tiêu

Cho mảng đã sắp xếp tăng dần \(a\) có \(n\) phần tử. Ta cần tìm hai vị trí khác nhau \(i,j\) sao cho:

\[
a[i]+a[j]=x.
\]

Có thể dùng hai con trỏ ở hai đầu:

~~~python
def tim_cap(a, x):
    trai = 0
    phai = len(a) - 1

    while trai < phai:
        tong = a[trai] + a[phai]
        if tong == x:
            return trai, phai
        if tong < x:
            trai += 1
        else:
            phai -= 1

    return None
~~~

### 5.1. Lập luận tính đúng

Vì mảng tăng dần:

- Nếu \(a[trai]+a[phai]<x\), thì với vị trí phải hiện tại, mọi cặp dùng \(a[trai]\) và một phần tử ở bên phải đều có tổng không vượt quá tổng vừa xét. Do tổng hiện tại đã nhỏ hơn \(x\), có thể loại bỏ vị trí trai.
- Nếu \(a[trai]+a[phai]>x\), thì với vị trí trái hiện tại, mọi cặp dùng \(a[phai]\) và một phần tử ở bên trái đều có tổng ít nhất bằng tổng vừa xét. Do tổng hiện tại đã lớn hơn \(x\), có thể loại bỏ vị trí phai.
- Nếu tổng bằng \(x\), ta đã tìm được một cặp hợp lệ.

Mỗi bước loại bỏ ít nhất một vị trí mà không loại bỏ một lời giải cần thiết. Khi hai con trỏ gặp nhau, không còn cặp gồm hai vị trí khác nhau trong đoạn đang xét.

### 5.2. Đếm thời gian

Con trỏ trai chỉ tăng, tối đa \(n-1\) lần. Con trỏ phai chỉ giảm, tối đa \(n-1\) lần. Mỗi vòng while làm ít nhất một trong hai con trỏ di chuyển, nên số vòng lặp không vượt quá tổng số lần di chuyển cộng một hằng số.

Do đó:

\[
T(n)=O(n).
\]

Bộ nhớ phụ trợ là \(O(1)\), nếu bỏ qua vùng lưu mảng đầu vào.

Thuật toán cần giả thiết mảng đã được sắp xếp. Nếu phải sắp xếp mảng trước, tổng thời gian còn có chi phí sắp xếp, thường là \(O(n\log n)\).

## 6. Ví dụ 3: cửa sổ trượt trên dãy không âm

Cho mảng \(a\) gồm các số không âm và một ngưỡng \(K\ge0\). Ta muốn tìm đoạn con liên tiếp dài nhất có tổng không vượt quá \(K\).

~~~python
def doan_dai_nhat(a, K):
    trai = 0
    tong = 0
    tot_nhat = 0

    for phai in range(len(a)):
        tong += a[phai]

        while trai <= phai and tong > K:
            tong -= a[trai]
            trai += 1

        if tong <= K:
            tot_nhat = max(tot_nhat, phai - trai + 1)

    return tot_nhat
~~~

### 6.1. Vai trò của hai đầu cửa sổ

Con trỏ phai đi từ trái sang phải qua mảng. Mỗi phần tử được đưa vào cửa sổ đúng một lần.

Khi tổng cửa sổ vượt \(K\), ta tăng trai để loại bỏ các phần tử ở đầu cửa sổ cho đến khi tổng không vượt \(K\), hoặc cửa sổ trở thành rỗng.

Vì mọi phần tử không âm, khi tăng trai, tổng cửa sổ không tăng. Do đó nếu một cửa sổ bắt đầu tại vị trí trai đã có tổng lớn hơn \(K\), mở rộng đầu phải thêm không thể làm tổng nhỏ đi. Ta có thể loại bỏ các vị trí đầu trái đó vĩnh viễn.

### 6.2. Đếm tổng số lần tiến

Con trỏ phai tăng đúng \(n\) lần qua vòng for. Con trỏ trai bắt đầu ở 0, chỉ tăng và không vượt quá \(n\), nên tổng số lần chạy thân while không vượt quá \(n\).

Vì vậy tổng số lần cập nhật cửa sổ là \(O(n)\). Mỗi cập nhật và mỗi phép kiểm tra có chi phí hằng số, nên:

\[
T(n)=O(n).
\]

### 6.3. Vì sao điều kiện không âm quan trọng?

Nếu mảng có số âm, mở rộng cửa sổ sang phải có thể làm tổng giảm. Khi đó, một cửa sổ hiện tại có tổng lớn hơn \(K\) chưa chắc có nghĩa là mọi cửa sổ mở rộng từ nó đều không hợp lệ. Việc loại bỏ vĩnh viễn đầu trái có thể bỏ sót lời giải.

Con trỏ vẫn có thể di chuyển đơn điệu và thời gian vẫn tuyến tính, nhưng tính đúng của thuật toán không còn được bảo đảm. Đây là điểm cần phân biệt: **đếm con trỏ chứng minh cận thời gian; tính chất dữ liệu và bất biến mới chứng minh thuật toán trả kết quả đúng**.

## 7. Bất biến giúp giải thích vì sao con trỏ không quay lại

Một bất biến là mệnh đề phải đúng ở các thời điểm được xác định trong quá trình chạy. Với thuật toán hai con trỏ, bất biến thường mô tả:

- Phần dữ liệu đã đi qua được xử lý xong.
- Mọi phần tử bị loại bỏ không thể tạo ra lời giải còn thiếu.
- Đoạn giữa hai con trỏ chứa toàn bộ ứng viên chưa bị loại.
- Trạng thái tổng hoặc bộ đếm tương ứng với đúng cửa sổ hiện tại.

Ví dụ trong tìm cặp có tổng bằng \(x\), sau mỗi lần tăng trai hoặc giảm phai, các vị trí bị bỏ đã được chứng minh không thể tham gia vào một lời giải còn khả thi với phần chưa xét.

Trong cửa sổ trượt với phần tử không âm, sau khi vòng while kết thúc, cửa sổ rỗng hoặc có tổng không vượt \(K\). Vì các phần tử không âm, mọi vị trí bắt đầu nhỏ hơn trai đã không thể tạo ra một cửa sổ hợp lệ dài hơn với đầu phải hiện tại hoặc các đầu phải sau đó.

Bất biến giải thích lý do thuật toán được phép bỏ qua phần đã đi qua. Tính đơn điệu của con trỏ giải thích vì sao số bước di chuyển có giới hạn.

## 8. Phân tích vòng lặp lồng nhau theo tổng số lần lặp

Một khuôn mẫu phổ biến là:

~~~python
j = 0
for i in range(n):
    while j < m and dieu_kien(i, j):
        j += 1
~~~

Giả sử:

- Vòng ngoài chạy \(n\) lần.
- j bắt đầu từ 0.
- j chỉ tăng, không giảm hoặc đặt lại.
- j không vượt quá \(m\).
- Mỗi lần kiểm tra và cập nhật có chi phí \(O(1)\).

Gọi \(r_i\) là số lần vòng while chạy ở lượt ngoài thứ \(i\). Khi đó:

\[
\sum_{i=0}^{n-1}r_i\le m.
\]

Ngoài ra, mỗi lượt vòng ngoài có tối đa một lần kiểm tra while thất bại cuối cùng. Do đó tổng số lần đánh giá điều kiện là tối đa \(m+n\), cộng một số thao tác khởi tạo hằng số.

\[
T(n,m)=O(n+m).
\]

Kết luận này đúng cả khi một lượt ngoài làm j tăng nhiều lần và nhiều lượt ngoài tiếp theo không làm j tăng lần nào.

### 8.1. Một ví dụ đếm cụ thể

Giả sử \(n=5\), \(m=7\). Số lần tiến của j theo từng lượt ngoài có thể là:

| Lượt i | Số lần j tiến trong lượt | Giá trị j sau lượt |
|---:|---:|---:|
| 0 | 2 | 2 |
| 1 | 0 | 2 |
| 2 | 3 | 5 |
| 3 | 1 | 6 |
| 4 | 1 | 7 |
| **Tổng** | **7** | |

Các lượt ngoài không nhất thiết đóng góp số lần tiến bằng nhau. Nhưng tổng không vượt quá 7 vì j chỉ đi từ 0 đến 7.

## 9. Tổng quát hóa: mỗi phần tử được thêm và loại bỏ tối đa một lần

Lập luận con trỏ đơn điệu là một trường hợp của phương pháp đếm tổng số sự kiện. Một đối tượng có thể được xử lý nhiều lần ở các thao tác khác nhau, nhưng nếu mỗi đối tượng chỉ được đưa vào và loại khỏi cấu trúc một số lần hằng số, tổng số thao tác có thể tuyến tính.

Ví dụ, trong thuật toán cửa sổ trượt:

- Mỗi phần tử được thêm vào cửa sổ một lần khi phai đi qua nó.
- Mỗi phần tử được loại khỏi cửa sổ tối đa một lần khi trai đi qua nó.

Vì vậy tổng số thao tác thêm và loại là tối đa \(2n\), không phải \(n\) lần quét toàn bộ cửa sổ.

Đây là một dạng lập luận tổng hợp (aggregate analysis): cộng chi phí của mọi thao tác trong toàn bộ quá trình rồi chia hoặc chặn bằng số sự kiện tối đa. Không cần mỗi thao tác riêng lẻ đều rẻ; điều cần chứng minh là tổng số thao tác đắt bị giới hạn.

## 10. Ví dụ 4: ngăn xếp đơn điệu

Một ngăn xếp đơn điệu duy trì các phần tử theo thứ tự tăng hoặc giảm. Khi thêm một phần tử mới, ta có thể loại bỏ nhiều phần tử ở đỉnh ngăn xếp cho đến khi bất biến thứ tự được khôi phục.

Ví dụ, tìm phần tử lớn hơn gần nhất ở bên phải:

~~~python
def lon_hon_gan_nhat_ben_phai(a):
    n = len(a)
    ket_qua = [-1] * n
    ngan_xep = []

    for i in range(n):
        while ngan_xep and a[ngan_xep[-1]] < a[i]:
            j = ngan_xep.pop()
            ket_qua[j] = a[i]
        ngan_xep.append(i)

    return ket_qua
~~~

Ngăn xếp lưu chỉ số chưa tìm thấy phần tử lớn hơn ở bên phải. Khi phần tử mới \(a[i]\) lớn hơn phần tử ở đỉnh, ta biết \(a[i]\) là phần tử lớn hơn gần nhất bên phải của chỉ số ở đỉnh, vì mọi vị trí nằm giữa chỉ số đó và \(i\) đã được xử lý và không loại nó trước đó.

### 10.1. Đếm thao tác

- Mỗi chỉ số được đẩy vào ngăn xếp đúng một lần.
- Mỗi chỉ số bị lấy ra khỏi ngăn xếp tối đa một lần.
- Mỗi lần lặp while đều lấy ra một chỉ số.

Do đó tổng số lần push là \(n\), tổng số lần pop không vượt \(n\), và số lần kiểm tra đỉnh ngăn xếp cũng là \(O(n)\). Thời gian toàn bộ là \(O(n)\), dù một lần lặp for riêng lẻ có thể làm nhiều lần pop.

Ngăn xếp có thể chứa tối đa \(n\) chỉ số, nên bộ nhớ phụ trợ là \(O(n)\); mảng kết quả cũng cần \(O(n)\) ô đầu ra.

Đây là cùng nguyên tắc đếm tổng số lần tiến: mỗi phần tử chỉ trải qua một số sự kiện bị chặn. Không nhất thiết có một con trỏ mảng duy nhất; đối tượng được đẩy rồi loại khỏi cấu trúc cũng có vòng đời hữu hạn.

## 11. Nhiều con trỏ và nhiều giới hạn

Nếu thuật toán có \(p\) con trỏ, mỗi con trỏ \(q\) chỉ di chuyển đơn điệu trong miền có độ dài tối đa \(n_q\), thì tổng số lần cập nhật con trỏ bị chặn bởi:

\[
R\le\sum_{q=1}^{p}n_q.
\]

Nếu số con trỏ \(p\) là hằng số và mỗi miền có độ dài \(O(n)\), tổng số lần cập nhật là \(O(n)\).

Nếu \(p\) cũng là tham số đầu vào, cần giữ \(p\) trong biểu thức. Ví dụ, nếu có \(p\) con trỏ, mỗi con trỏ đi qua tối đa \(n\) vị trí, cận đơn giản là \(O(pn)\), không phải tự động \(O(n)\).

Nếu một con trỏ có tối đa \(c\) lần được đặt lùi về một vị trí trước đó, mỗi lần đặt lùi có thể khiến nó phải đi lại tối đa \(n\) vị trí. Khi đó có thể chặn tổng số lần tiến và lùi bởi \(O((c+1)n)\), nếu mỗi lượt quét bị giới hạn trong miền dài \(n\). Nếu \(c\) là hằng số độc lập với \(n\), cận này vẫn là \(O(n)\); nếu \(c\) tăng theo \(n\), phải giữ \(c\) trong biểu thức. Nếu số lần quay lại không bị chặn, lập luận đơn điệu đơn giản không còn áp dụng.

## 12. Khi nào lập luận con trỏ đơn điệu không hợp lệ?

Chỉ nhìn thấy một biến chỉ số trong vòng while chưa đủ để kết luận tổng số lần lặp là tuyến tính. Cần kiểm tra cách cập nhật và giới hạn của nó.

### 12.1. Con trỏ bị đặt lại trong vòng ngoài

~~~python
for i in range(n):
    j = 0
    while j < n:
        xu_ly(i, j)
        j += 1
~~~

Ở đây j được đặt lại về 0 sau mỗi lượt ngoài. Mỗi lượt chạy \(n\) lần, tổng số lần là \(n^2\). Con trỏ đơn điệu trong từng lượt riêng lẻ, nhưng không đơn điệu trên toàn bộ lần chạy thuật toán.

### 12.2. Con trỏ quay lại

~~~python
j = n - 1
for i in range(n):
    while j > 0 and dieu_kien(i, j):
        j -= 1
    j = n - 1
~~~

Mỗi lượt ngoài có thể làm j giảm gần \(n\) lần, rồi đặt lại về cuối. Tổng số lần giảm có thể là \(\Theta(n^2)\).

### 12.3. Vòng lặp trong không làm tiến con trỏ bị chặn

~~~python
for i in range(n):
    while dieu_kien(i):
        xu_ly(i)
~~~

Nếu điều kiện không thay đổi hoặc không có trạng thái nào bảo đảm vòng lặp kết thúc, thuật toán có thể lặp vô hạn. Muốn dùng lập luận tổng số lần tiến, phải chỉ ra biến trạng thái nào thay đổi, hướng thay đổi và giới hạn của nó.

### 12.4. Một bước có thể làm công việc lớn

Ngay cả khi con trỏ chỉ tiến \(O(n)\) lần, mỗi lần gọi một thủ tục \(O(n)\), tổng thời gian vẫn có thể là \(O(n^2)\). Đếm số lần tiến chỉ chặn số lần gọi; cần nhân với chi phí mỗi lần gọi nếu chi phí đó không phải \(O(1)\).

### 12.5. Có nhiều vòng lặp lồng nhau khác

Một con trỏ đơn điệu không làm mọi phần còn lại của chương trình trở thành tuyến tính. Nếu trong mỗi lần tiến con trỏ còn duyệt một mảng khác dài \(n\), chi phí đó có thể vẫn là \(O(n^2)\). Hãy kiểm kê từng thao tác và cấu trúc lặp riêng.

## 13. Độ phức tạp thời gian và bộ nhớ là hai câu hỏi khác nhau

Lập luận con trỏ đơn điệu chủ yếu chứng minh số lần cập nhật và thời gian chạy. Bộ nhớ cần được phân tích riêng.

Ví dụ:

- Hai con trỏ trên mảng đã cho thường chỉ cần \(O(1)\) biến phụ trợ.
- Thuật toán trộn hai mảng tạo mảng kết quả kích thước \(n+m\), nên cần \(O(n+m)\) bộ nhớ đầu ra.
- Cửa sổ trượt chỉ giữ hai chỉ số và tổng hiện tại, nên bộ nhớ phụ trợ là \(O(1)\).
- Ngăn xếp đơn điệu có thể chứa đến \(n\) chỉ số, nên bộ nhớ phụ trợ là \(O(n)\).

Một thuật toán có thời gian \(O(n)\) không nhất thiết có bộ nhớ \(O(1)\). Ngược lại, dùng ít bộ nhớ cũng không bảo đảm thời gian tuyến tính.

## 14. Cách chứng minh một vòng lặp hai con trỏ là O(n)

Khi viết lời giải hoặc phân tích, có thể dùng khuôn mẫu:

**Bước 1 — Xác định miền của từng con trỏ.** Ví dụ \(0\le i\le n\), \(0\le j\le m\).

**Bước 2 — Ghi hướng di chuyển.** Nêu rõ con trỏ nào chỉ tăng, con trỏ nào chỉ giảm.

**Bước 3 — Chứng minh không quay lại.** Kiểm tra toàn bộ mã, kể cả phép gán trong vòng ngoài, nhánh điều kiện và lời gọi hàm phụ.

**Bước 4 — Đếm tổng số lần cập nhật.** Nếu \(i\) tăng tối đa \(n\) lần và \(j\) tăng tối đa \(m\) lần, tổng cập nhật là \(O(n+m)\).

**Bước 5 — Đếm số lần kiểm tra điều kiện.** Mỗi vòng while kết thúc bằng tối đa một lần kiểm tra thất bại cho mỗi lượt vào; cộng với số lần cập nhật, tổng thường có cùng bậc.

**Bước 6 — Tính chi phí mỗi thao tác.** Nếu thao tác trong thân là \(O(1)\), tổng thời gian có bậc như số lần cập nhật. Nếu thao tác có chi phí khác, phải nhân hoặc cộng chi phí tương ứng.

**Bước 7 — Phân tích bộ nhớ riêng.** Đếm số biến, vùng kết quả, cấu trúc phụ và ngăn xếp.

**Bước 8 — Chứng minh tính đúng riêng.** Viết bất biến hoặc lập luận loại bỏ phần tử để giải thích vì sao không cần quay lại.

Một chứng minh gọn nhưng đầy đủ có thể viết: “Con trỏ \(j\) bắt đầu ở 0, chỉ tăng và không vượt quá \(m\), nên toàn bộ vòng while thực hiện thân tối đa \(m\) lần. Vòng ngoài chạy \(n\) lần, mỗi lượt có thêm \(O(1)\) công việc và tối đa một lần kiểm tra kết thúc. Do đó tổng thời gian là \(O(n+m)\).”

## 15. Liên hệ với phân tích khấu hao

Lập luận con trỏ đơn điệu gần với phương pháp phân tích khấu hao ở chỗ cả hai đều xét tổng chi phí của một chuỗi thao tác thay vì chỉ nhìn một thao tác riêng lẻ.

Trong phân tích khấu hao, một thao tác có thể đắt, nhưng các thao tác đắt xảy ra đủ thưa để chi phí trung bình trên chuỗi bị chặn. Với con trỏ đơn điệu, một lượt vòng ngoài có thể khiến con trỏ tiến nhiều lần, nhưng tổng số lần tiến trên toàn bộ chuỗi bị chặn bởi chiều dài dữ liệu.

Ví dụ, trong ngăn xếp đơn điệu, một lần thêm phần tử có thể làm nhiều phần tử bị pop. Nhưng mỗi phần tử chỉ được pop một lần trong toàn bộ thuật toán. Vì vậy tổng số lần pop là \(O(n)\), dù một lần thêm riêng lẻ có thể gây nhiều thao tác.

Đây là một lập luận tổng hợp đơn giản: cộng tất cả chi phí thực tế rồi dùng số lần mỗi phần tử có thể tham gia để chặn tổng. Không cần gán chi phí trung bình theo xác suất; cận tổng được chứng minh trực tiếp.

## 16. Bài tập tự kiểm tra

### Bài 1

Một vòng for chạy \(n\) lần. Bên trong có một while tăng con trỏ j từ 0 đến tối đa m, và j không bao giờ được đặt lại. Mỗi lần kiểm tra và tăng đều có chi phí hằng số. Cận thời gian là gì?

**Đáp án:** \(O(n+m)\). Vòng ngoài đóng góp \(O(n)\); tổng số lần tăng j trên toàn bộ thuật toán không vượt m.

### Bài 2

Vì sao đoạn mã đặt j = 0 ở đầu mỗi lượt vòng for không có cận \(O(n+m)\) theo lập luận con trỏ đơn điệu?

**Đáp án:** Vì con trỏ được đặt lại, nên nó không đơn điệu trên toàn bộ lần chạy. Mỗi lượt ngoài có thể quét lại m vị trí, tạo tổng \(O(nm)\).

### Bài 3

Trong thuật toán trộn hai mảng dài \(n\) và \(m\), mỗi vòng lặp chính tăng một trong hai con trỏ. Tổng số lần tăng hai con trỏ tối đa là bao nhiêu?

**Đáp án:** Không vượt \(n+m\), vì con trỏ thứ nhất chỉ đi qua tối đa \(n\) phần tử và con trỏ thứ hai tối đa \(m\) phần tử.

### Bài 4

Trong cửa sổ trượt tìm đoạn có tổng không vượt \(K\), vì sao điều kiện các phần tử không âm quan trọng?

**Đáp án:** Vì khi mở rộng đầu phải, tổng không giảm; khi tăng đầu trái, tổng không tăng. Do đó các vị trí đầu trái đã bị loại không thể trở thành lựa chọn tốt hơn về sau. Với số âm, tính đơn điệu của tổng mất đi và lập luận loại bỏ không còn đúng.

### Bài 5

Một thuật toán có một con trỏ tăng tối đa \(n\) lần, nhưng mỗi lần tăng gọi hàm xử lý \(O(\log n)\). Cận thời gian của phần xử lý đó là gì?

**Đáp án:** \(O(n\log n)\), vì có tối đa \(n\) lần gọi và mỗi lần tốn \(O(\log n)\).

### Bài 6

Trong ngăn xếp đơn điệu, mỗi phần tử được push một lần và pop tối đa một lần. Vì sao tổng số lần pop là \(O(n)\)?

**Đáp án:** Chỉ số đã bị pop sẽ không còn trong ngăn xếp và không được push lại. Có \(n\) phần tử, nên tổng số lần pop không vượt \(n\).

## 17. Kết luận

Khi một con trỏ chỉ di chuyển theo một hướng và bị chặn bởi kích thước dữ liệu, tổng số lần nó tiến trong toàn bộ thuật toán bị chặn, dù các bước tiến được phân bố không đều qua nhiều lượt vòng ngoài. Bởi vậy, một vòng while lồng trong for có thể chỉ đóng góp \(O(n)\) hoặc \(O(n+m)\) thay vì \(O(n^2)\) hay \(O(nm)\).

Để dùng lập luận này chính xác, hãy kiểm tra con trỏ có thật sự không bị đặt lại hoặc quay lui, đếm cả số lần kiểm tra điều kiện, và tính chi phí của thao tác bên trong. Đồng thời, cần chứng minh bất biến và điều kiện dữ liệu để giải thích vì sao việc bỏ qua phần đã đi qua vẫn bảo toàn tính đúng. Đếm tổng số lần tiến là công cụ phân tích thời gian; nó phối hợp với chứng minh tính đúng và phân tích bộ nhớ để tạo nên đánh giá đầy đủ về thuật toán.
