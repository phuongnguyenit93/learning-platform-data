# Dữ liệu đến dần và quyết định trước khi biết toàn bộ đầu vào

Trong nhiều bài toán, thuật toán không nhận toàn bộ dữ liệu ngay từ đầu. Yêu cầu đến theo thời gian, công việc mới xuất hiện khi hệ thống đang chạy, hoặc một luồng dữ liệu chỉ có thể được đọc một lần. Thuật toán phải quyết định dựa trên những gì đã quan sát, trong khi phần tương lai vẫn chưa biết. Đây là bối cảnh của **phân tích trực tuyến** (online analysis) và **thuật toán trực tuyến** (online algorithm).

Khác với thuật toán ngoại tuyến (offline), thuật toán trực tuyến không thể dùng thông tin tương lai để chọn hành động hiện tại. Một quyết định có thể không hoàn tác được: gán công việc cho máy, đưa trang vào cache, thuê hay mua thiết bị, ghép cặp hai đỉnh hoặc chấp nhận một yêu cầu. Vì thế, chỉ chứng minh thuật toán luôn tạo ra hành động hợp lệ là chưa đủ. Ta còn cần đánh giá chất lượng quyết định so với phương án tối ưu biết trước toàn bộ chuỗi dữ liệu.

Công cụ quan trọng là **phân tích cạnh tranh** (competitive analysis): so sánh chi phí của thuật toán trực tuyến với chi phí tối ưu ngoại tuyến trên cùng một chuỗi đầu vào. Bài học này xây dựng mô hình online/offline, định nghĩa tỷ số cạnh tranh, phân tích đối thủ và ngẫu nhiên, rồi áp dụng vào bài toán thuê hay mua, quản lý cache, ghép cặp trực tuyến và lập lịch. Ta cũng phân biệt phân tích cạnh tranh với phân tích khấu hao và chỉ ra giới hạn khi mô hình không phản ánh đúng nguồn dữ liệu thực tế.

## 1. Bài toán trực tuyến là gì?

Một bài toán trực tuyến nhận đầu vào thành một chuỗi:

\[
\sigma=(x_1,x_2,\ldots,x_n).
\]

Ở thời điểm \(t\), thuật toán nhìn thấy tiền tố:

\[
\sigma_t=(x_1,x_2,\ldots,x_t)
\]

và phải chọn hành động \(a_t\) mà không biết \(x_{t+1},\ldots,x_n\).

Trạng thái nội bộ sau bước \(t\) phụ thuộc vào những đầu vào đã đến và các quyết định trước:

\[
s_t=F(s_{t-1},x_t,a_t).
\]

Hành động được chọn theo:

\[
a_t=A(s_{t-1},x_t),
\]

hoặc còn phụ thuộc vào các bit ngẫu nhiên nếu thuật toán có ngẫu nhiên.

Một thuật toán trực tuyến hợp lệ phải đưa ra quyết định chỉ dựa trên thông tin hiện có. Nếu nó sử dụng thông tin tương lai chưa được tiết lộ, thuật toán đó không còn trực tuyến theo mô hình đang xét.

### 1.1. Ví dụ về quyết định trực tuyến

- Dịch vụ đám mây nhận yêu cầu và phải chọn máy chủ xử lý ngay.
- Bộ nhớ đệm nhận yêu cầu trang và phải quyết định trang nào bị loại.
- Một hệ thống vận tải nhận đơn hàng theo thời gian và phải phân xe.
- Một trung tâm dữ liệu nhận công việc và phải gán cho máy đang có.
- Một người dùng phải quyết định thuê thiết bị hay mua thiết bị khi chưa biết thời gian sử dụng.
- Bộ lọc luồng dữ liệu phải cập nhật thống kê mà không lưu toàn bộ lịch sử.

Điểm chung là dữ liệu đến dần và quyết định hiện tại có thể ảnh hưởng đến các lựa chọn còn lại.

## 2. Thuật toán ngoại tuyến và phương án tối ưu ngoại tuyến

Thuật toán ngoại tuyến được giả định biết toàn bộ chuỗi \(\sigma\) trước khi đưa ra kế hoạch. Nó có thể sắp xếp lại thứ tự xử lý, chọn thời điểm hành động hoặc lập lịch dựa trên tương lai, miễn là vẫn tuân theo các ràng buộc của bài toán.

Gọi:

- \(A(\sigma)\): chi phí thuật toán trực tuyến \(A\) trên chuỗi \(\sigma\).
- \(OPT(\sigma)\): chi phí nhỏ nhất của một thuật toán ngoại tuyến biết toàn bộ \(\sigma\).

Hai thuật toán phải được so sánh trên cùng một chuỗi và cùng mô hình tài nguyên. Nếu thuật toán ngoại tuyến được phép dùng nhiều máy hơn, biết thông tin khác hoặc bỏ qua một ràng buộc, phép so sánh sẽ không công bằng trừ khi khác biệt đó được mô tả rõ.

### 2.1. Vì sao cần một chuẩn so sánh?

Trong môi trường trực tuyến, không phải lúc nào cũng tồn tại một hành động tốt nhất ở thời điểm hiện tại. Thuê hôm nay có thể tiết kiệm nếu nhu cầu kết thúc sớm, nhưng mua ngay có thể rẻ hơn nếu nhu cầu kéo dài. Giữ một trang trong cache có thể hữu ích trong tương lai, nhưng ta chưa biết trang nào sẽ được gọi tiếp.

So sánh với \(OPT\) giúp định lượng phần chi phí phải trả do thiếu thông tin tương lai. Đây là một chuẩn lý thuyết, không có nghĩa hệ thống thực tế có thể chạy \(OPT\).

## 3. Tỷ số cạnh tranh

Với bài toán tối thiểu hóa chi phí, thuật toán \(A\) là \(c\)-competitive nếu tồn tại hằng số cộng \(\beta\ge0\), độc lập với chuỗi đầu vào, sao cho:

\[
\boxed{
A(\sigma)\le c\cdot OPT(\sigma)+\beta
}
\]

với mọi chuỗi hợp lệ \(\sigma\).

Hằng số \(c\) gọi là tỷ số cạnh tranh (competitive ratio). Hằng số cộng \(\beta\) thường cần thiết để xử lý chi phí khởi động hoặc những trường hợp nhỏ.

Nếu bỏ qua hằng số cộng trong cách diễn đạt tiệm cận, ta thường viết:

\[
\sup_{\sigma:OPT(\sigma)>0}
\frac{A(\sigma)}{OPT(\sigma)}\le c.
\]

Với bài toán tối đa hóa lợi ích, hướng bất đẳng thức được đảo lại. Một thuật toán có tỷ lệ cạnh tranh \(c\) theo quy ước tối đa hóa thường thỏa:

\[
A(\sigma)\ge c\cdot OPT(\sigma),
\]

trong đó \(0\le c\le1\).

Phải nêu rõ đang tối thiểu hóa chi phí hay tối đa hóa lợi ích để tránh nhầm chiều của tỷ số.

### 3.1. Ví dụ đơn giản

Giả sử một thuật toán trực tuyến tốn tối đa \(2OPT(\sigma)+5\) trên mọi chuỗi. Khi đó nó là 2-competitive với hằng số cộng 5.

Nếu trên một chuỗi cụ thể thuật toán tốn 20 còn tối ưu ngoại tuyến tốn 10, tỷ số trên chuỗi đó bằng 2. Nhưng một ví dụ riêng lẻ không chứng minh tỷ số cạnh tranh toàn cục; cần chứng minh bất đẳng thức cho mọi chuỗi hợp lệ.

### 3.2. Competitive ratio không phải thời gian chạy theo \(n\)

Tỷ số cạnh tranh đo chất lượng quyết định so với \(OPT\), không trực tiếp cho biết thuật toán chạy trong bao nhiêu phép toán. Một thuật toán có thể:

- Có thời gian xử lý mỗi yêu cầu \(O(1)\), nhưng tỷ số cạnh tranh rất lớn.
- Có tỷ số cạnh tranh tốt, nhưng cần cấu trúc dữ liệu phức tạp và nhiều thời gian CPU.
- Có cả thời gian xử lý tốt lẫn tỷ số cạnh tranh tốt.

Phân tích đầy đủ cần tách chi phí tính toán khỏi chất lượng quyết định.

## 4. Đối thủ tạo chuỗi đầu vào

Để chứng minh một thuật toán trực tuyến có tỷ số cạnh tranh \(c\), ta phải xét chuỗi đầu vào khó nhất trong mô hình. Một cách lập luận phổ biến là xây dựng **đối thủ** (adversary) chọn đầu vào khiến quyết định của thuật toán trở nên bất lợi.

Đối thủ không nhất thiết là một người dùng độc hại. Nó là công cụ toán học để thể hiện rằng thuật toán không thể biết trước tương lai.

### 4.1. Chuỗi cố định và đối thủ thích nghi

Có hai mô hình quan trọng:

**Đối thủ không thích nghi (oblivious adversary):** chọn toàn bộ chuỗi đầu vào trước khi thuật toán tung đồng xu hoặc thực hiện các quyết định ngẫu nhiên. Đối thủ biết thuật toán và phân phối ngẫu nhiên của nó, nhưng không quan sát kết quả ngẫu nhiên cụ thể để sửa chuỗi.

**Đối thủ thích nghi (adaptive adversary):** có thể chọn yêu cầu tiếp theo dựa trên các hành động đã quan sát của thuật toán. Mô hình này mạnh hơn, vì đối thủ có thể phản ứng với trạng thái hoặc kết quả ngẫu nhiên đã lộ ra.

Một bảo đảm ngẫu nhiên dưới đối thủ không thích nghi không tự động đúng dưới đối thủ thích nghi. Khi công bố tỷ số cạnh tranh của thuật toán ngẫu nhiên, cần ghi rõ mô hình đối thủ.

### 4.2. Tiền tố không phân biệt được

Một kỹ thuật cận dưới là tạo nhiều chuỗi có cùng tiền tố nhưng có phần tiếp theo khác nhau. Tại thời điểm chung, thuật toán phải chọn cùng một hành động vì chưa thể phân biệt các tương lai.

Sau đó, đối thủ chọn phần tiếp theo khiến hành động đã chọn tốn kém. Nếu mọi lựa chọn hiện tại đều dẫn đến một chuỗi bất lợi nào đó, ta thu được cận dưới cho mọi thuật toán trực tuyến trong mô hình.

## 5. Bài toán thuê hay mua (Ski Rental)

Đây là ví dụ kinh điển về quyết định trước khi biết thời gian sử dụng.

Một người cần dùng thiết bị trong một khoảng thời gian liên tục:

- Thuê với tốc độ 1 đơn vị chi phí cho mỗi ngày sử dụng.
- Mua thiết bị tốn \(B\) đơn vị.
- Khi đã mua, thời gian sử dụng còn lại không phải trả tiền thuê.
- Tổng thời gian sử dụng \(T\) chưa biết trước và có thể là số thực.

Thuật toán ngoại tuyến biết \(T\). Nó chọn cách rẻ hơn:

\[
OPT(T)=\min(T,B).
\]

Nếu \(T\le B\), thuê toàn bộ thời gian tốn \(T\). Nếu \(T>B\), mua ngay tốn \(B\).

### 5.1. Chiến lược trực tuyến đơn giản

Chiến lược là thuê trong \(B\) đơn vị thời gian đầu. Nếu vẫn cần thiết bị sau thời điểm đó, mua thiết bị.

Chi phí:

\[
A(T)=
\begin{cases}
T,&T\le B,\\
2B,&T>B.
\end{cases}
\]

Nếu \(T\le B\), thuật toán trả đúng chi phí tối ưu. Nếu \(T>B\), thuật toán trả \(2B\), còn \(OPT(T)=B\). Do đó:

\[
\boxed{A(T)\le2OPT(T).}
\]

Chiến lược này là 2-competitive.

### 5.2. Vì sao phải cân bằng giữa thuê và mua?

Mua quá sớm có thể lãng phí nếu nhu cầu kết thúc ngay sau đó. Thuê quá lâu có thể trả tiền thuê vượt quá giá mua. Thuật toán phải chọn một ngưỡng cân bằng hai rủi ro.

Nếu ngưỡng thuê là \(t\), có hai tình huống:

- Nhu cầu kết thúc trước hoặc tại \(t\): thuê có thể là lựa chọn tốt.
- Nhu cầu kéo dài qua ngưỡng: chi phí thuê đã trả cộng với giá mua có thể lớn hơn \(B\).

Không có cách xác định thời gian kết thúc chính xác chỉ từ tiền tố đã quan sát.

### 5.3. Cận dưới trực giác cho thuật toán xác định

Trong mô hình ski rental chuẩn, không thuật toán xác định nào bảo đảm tỷ số nhỏ hơn 2 trên mọi thời gian sử dụng.

Nếu thuật toán mua trước thời điểm \(B\), một chuỗi kết thúc ngay sau quyết định mua làm nó phải trả tiền mua trong khi thuê toàn bộ thời gian vẫn rẻ hơn. Nếu thuật toán trì hoãn mua qua thời điểm \(B\), một chuỗi kéo dài khiến chi phí thuê đã trả cộng với giá mua vượt quá \(2B\).

Đối thủ có thể chọn thời điểm kết thúc để khai thác ngưỡng mà thuật toán đã chọn. Nếu thuật toán mua đúng tại \(B\), một chuỗi tiếp tục ngay sau thời điểm đó làm chi phí gần \(2B\), trong khi \(OPT=B\). Phân tích chính xác dựa trên việc so sánh chi phí tại thời điểm mua với chi phí tối ưu biết trước \(T\).

Kết quả cho thấy 2 không chỉ là tỷ số của một chiến lược đơn giản; đó còn là giới hạn của mọi thuật toán xác định trong mô hình chuẩn.

### 5.4. Ngẫu nhiên có thể cải thiện tỷ số

Thuật toán ngẫu nhiên có thể chọn thời điểm mua theo một phân phối thay vì một ngưỡng cố định. Trong mô hình ski rental thời gian liên tục chuẩn với đối thủ không thích nghi, tỷ số cạnh tranh kỳ vọng tối ưu là:

\[
\frac{e}{e-1}\approx1.582.
\]

Giá trị cụ thể phụ thuộc quy ước thời gian, thời điểm được phép mua và mô hình đối thủ. Ý nghĩa chính là ngẫu nhiên hóa có thể giảm chi phí kỳ vọng xấu nhất, dù không loại bỏ hoàn toàn sự thiếu thông tin tương lai.

## 6. Quản lý cache trực tuyến (Paging)

Một hệ thống có cache chứa tối đa \(k\) trang. Khi chương trình yêu cầu một trang:

- Nếu trang đã có trong cache, xảy ra **hit**, chi phí tải trang bằng 0 trong mô hình đơn giản.
- Nếu trang chưa có, xảy ra **fault**, hệ thống phải nạp trang.
- Nếu cache đầy, phải chọn một trang để loại bỏ.

Thuật toán trực tuyến phải chọn trang bị loại mà không biết yêu cầu tiếp theo.

Thuật toán ngoại tuyến biết toàn bộ chuỗi yêu cầu và có thể loại trang có lần sử dụng tiếp theo xa nhất trong tương lai (quy tắc Belady), đạt số page fault tối ưu trong mô hình paging chuẩn.

### 6.1. LRU

LRU (Least Recently Used) loại trang lâu nhất chưa được sử dụng. Trực giác là trang vừa được dùng có khả năng được dùng lại sớm.

~~~text
ON-REQUEST(page):
    if page is in cache:
        mark page as most recently used
    else:
        if cache is full:
            evict least recently used page
        load page
        mark page as most recently used
~~~

Với cache có \(k\) khung trang, LRU là \(k\)-competitive trong mô hình paging chuẩn, có thể kèm hằng số cộng tùy cách phát biểu.

### 6.2. Vì sao LRU có cận theo \(k\)?

Ta chia chuỗi yêu cầu thành các pha (phase), mỗi pha là đoạn dài tối đa chứa không quá \(k\) trang phân biệt. Trong một pha, LRU có thể fault tối đa \(k\) lần vì pha chỉ có tối đa \(k\) trang khác nhau.

Một phân tích pha cho thấy thuật toán ngoại tuyến cũng phải chịu một số fault tỷ lệ với số pha, vì các pha liên tiếp buộc tập trang cần giữ thay đổi. So sánh số fault của LRU với số fault của \(OPT\) dẫn đến cận tỷ số \(k\), cùng một hạng cộng ban đầu.

Điểm quan trọng là LRU có bảo đảm worst-case theo tỷ số, dù không biết yêu cầu tương lai.

### 6.3. Cận dưới cho paging

Trong mô hình paging chuẩn với cache kích thước \(k\), mọi thuật toán trực tuyến xác định có tỷ số cạnh tranh ít nhất \(k\) trước đối thủ thích nghi thích hợp. Vì vậy, cận \(k\) của LRU là tối ưu trong lớp thuật toán xác định theo mô hình đó.

Với thuật toán ngẫu nhiên và đối thủ không thích nghi, tỷ số tốt hơn có thể đạt được. Các thuật toán paging ngẫu nhiên tối ưu có tỷ số kỳ vọng theo số điều hòa:

\[
H_k=1+\frac12+\frac13+\cdots+\frac1k
=\Theta(\log k).
\]

Không được áp dụng cận này nếu mô hình đối thủ hoặc định nghĩa paging khác với giả định của kết quả.

## 7. Ghép cặp trực tuyến (Online Matching)

Xét đồ thị hai phía \(G=(L,R,E)\). Ta biết trước tập đỉnh \(L\), còn các đỉnh phía \(R\) đến lần lượt. Khi một đỉnh \(v\in R\) xuất hiện, các cạnh nối \(v\) với các đỉnh trong \(L\) được tiết lộ.

Thuật toán phải ghép \(v\) với một đỉnh \(u\in L\) chưa được ghép, hoặc bỏ qua \(v\). Quyết định ghép thường không thể hoàn tác.

Mục tiêu là tối đa hóa số cặp ghép. \(OPT\) biết toàn bộ các đỉnh phía \(R\) và các cạnh của chúng trước khi ghép.

### 7.1. Greedy đơn giản

Thuật toán greedy ghép đỉnh mới với một hàng xóm còn trống nếu có. Nếu không có hàng xóm trống, nó bỏ qua.

Thuật toán luôn tạo một matching hợp lệ, nhưng có thể chọn một đỉnh phía trái quan trọng cho yêu cầu hiện tại rồi làm mất cơ hội ghép một yêu cầu đến sau.

Một thuật toán greedy cơ bản có thể chỉ bảo đảm đạt ít nhất một nửa kích thước matching tối ưu:

\[
|M_{\mathrm{greedy}}|\ge\frac12|M^*|.
\]

Đây là tỷ lệ cạnh tranh \(1/2\) cho bài toán tối đa hóa.

### 7.2. Thuật toán Ranking

Ranking cải thiện kết quả bằng cách gán một thứ tự ngẫu nhiên cho các đỉnh ở phía \(L\) trước khi xử lý yêu cầu. Khi một đỉnh \(v\) đến, thuật toán ghép nó với hàng xóm còn trống có thứ hạng cao nhất theo thứ tự đã chọn.

Trong mô hình online bipartite matching chuẩn với đối thủ không thích nghi, Ranking đạt bảo đảm kỳ vọng:

\[
\mathbb{E}[|M_{\mathrm{Ranking}}|]
\ge(1-1/e)|M^*|.
\]

Tỷ lệ \(1-1/e\) xấp xỉ 0,632, tốt hơn bảo đảm \(1/2\) của greedy. Kết quả dựa vào ngẫu nhiên hóa thứ tự và mô hình đối thủ đã nêu.

## 8. Lập lịch công việc trực tuyến

Có \(m\) máy giống nhau. Các công việc đến lần lượt; công việc \(j\) có thời gian xử lý \(p_j\) được biết khi nó đến. Thuật toán phải gán công việc ngay cho một máy và không chuyển nó sang máy khác.

Mục tiêu là tối thiểu hóa makespan:

\[
C_{\max}=\max_{i=1,\ldots,m}L_i,
\]

trong đó \(L_i\) là tổng thời gian xử lý được gán cho máy \(i\).

Thuật toán ngoại tuyến biết mọi \(p_j\), nên có thể lập kế hoạch phân công toàn cục.

### 8.1. List Scheduling

List Scheduling gán mỗi công việc mới cho máy hiện có tải nhỏ nhất:

~~~text
LIST-SCHEDULING(jobs, m):
    load[1..m] = 0

    for each arriving job j:
        i = an index with minimum load[i]
        assign j to machine i
        load[i] = load[i] + p[j]

    return max(load)
~~~

### 8.2. Chứng minh cận cạnh tranh

Gọi \(j\) là công việc hoàn thành cuối cùng trên máy tạo ra makespan \(C_{\max}\). Trước khi gán \(j\), tải của máy được chọn là nhỏ nhất, không vượt quá tải trung bình:

\[
L_i^{\mathrm{before}}
\le\frac{\sum_{\ell\ne j}p_\ell}{m}.
\]

Tổng thời gian xử lý của tất cả công việc không vượt quá \(mOPT\), vì lịch tối ưu có \(m\) máy và makespan \(OPT\). Do đó:

\[
L_i^{\mathrm{before}}
\le\frac{mOPT-p_j}{m}.
\]

Sau khi gán công việc \(j\):

\[
C_{\max}
\le\frac{mOPT-p_j}{m}+p_j
=OPT+\left(1-\frac1m\right)p_j.
\]

Vì một công việc riêng lẻ không thể dài hơn makespan tối ưu:

\[
p_j\le OPT.
\]

Suy ra:

\[
\boxed{
C_{\max}\le\left(2-\frac1m\right)OPT.
}
\]

List Scheduling là \((2-1/m)\)-competitive trong mô hình máy giống nhau, thời gian xử lý được biết khi công việc đến và không có di chuyển công việc.

### 8.3. Khi thông tin công việc chưa đầy đủ

Nếu thời gian xử lý chưa biết khi công việc đến, thuật toán phải dựa vào ước lượng, học từ lịch sử hoặc dùng chính sách khác. Bảo đảm trên không còn áp dụng trực tiếp vì nó giả định \(p_j\) đã được tiết lộ.

Khi xây dựng mô hình, phải nói rõ thuật toán biết gì tại thời điểm gán: thời gian xử lý, deadline, mức ưu tiên, yêu cầu tài nguyên hay chỉ biết một phần.

## 9. Tại sao thuật toán trực tuyến không thể luôn tối ưu?

Thiếu thông tin tương lai tạo ra giới hạn cơ bản. Giả sử hai chuỗi đầu vào có cùng tiền tố:

\[
(x_1,\ldots,x_t).
\]

Ở thời điểm \(t\), thuật toán trực tuyến có cùng trạng thái quan sát được trong cả hai trường hợp. Nhưng phần tiếp theo có thể khác:

\[
\sigma=(x_1,\ldots,x_t,y_1,\ldots)
\]

hoặc:

\[
\sigma'=(x_1,\ldots,x_t,z_1,\ldots).
\]

Nếu hành động tốt nhất cho \(\sigma\) khác hành động tốt nhất cho \(\sigma'\), thuật toán phải chọn trước khi biết mình đang ở trường hợp nào. Ít nhất một tương lai có thể khiến lựa chọn hiện tại kém hơn tối ưu ngoại tuyến.

Đây là trực giác của cận dưới cạnh tranh. Nó không nói mọi thuật toán trực tuyến đều tệ; nó nói một mức mất mát nhất định có thể không tránh được trong mô hình thông tin đã chọn.

## 10. Phân tích cạnh tranh với thuật toán ngẫu nhiên

Thuật toán ngẫu nhiên sử dụng các bit ngẫu nhiên để chọn hành động. Với một chuỗi đầu vào cố định \(\sigma\), chi phí trở thành biến ngẫu nhiên \(A(\sigma,R)\), trong đó \(R\) biểu diễn các lựa chọn ngẫu nhiên.

Dưới đối thủ không thích nghi, một bảo đảm kỳ vọng có dạng:

\[
\boxed{
\mathbb{E}_{R}[A(\sigma,R)]
\le c\cdot OPT(\sigma)+\beta
}
\]

cho mọi chuỗi cố định \(\sigma\).

Kỳ vọng chỉ lấy theo ngẫu nhiên của thuật toán; chuỗi đầu vào đã được cố định trước khi biết kết quả ngẫu nhiên.

### 10.1. Không nhầm kỳ vọng với bảo đảm từng lần chạy

Một thuật toán có chi phí kỳ vọng tốt vẫn có thể có một số lần chạy rất tốn kém. Nếu hệ thống cần giới hạn độ trễ từng yêu cầu, cần thêm bảo đảm xác suất cao hoặc cận worst-case.

Ví dụ, phát biểu:

\[
\mathbb{E}[A(\sigma,R)]\le2OPT(\sigma)
\]

không có nghĩa:

\[
A(\sigma,R)\le2OPT(\sigma)
\]

cho mọi kết quả ngẫu nhiên \(R\).

### 10.2. Đối thủ thích nghi và thứ tự ngẫu nhiên

Nếu đối thủ có thể quan sát quyết định ngẫu nhiên rồi chọn yêu cầu tiếp theo, phân phối đầu vào sẽ phụ thuộc vào hành động của thuật toán. Khi đó, kỳ vọng phải được định nghĩa theo trò chơi tương tác này.

Một thuật toán chứng minh được \(c\)-competitive trước đối thủ không thích nghi có thể không đạt cùng tỷ số trước đối thủ thích nghi. Mô hình đối thủ là một phần của định lý, không phải chi tiết phụ.

## 11. Nguyên lý Yao và cận dưới cho thuật toán ngẫu nhiên

Nguyên lý Yao (Yao's principle) là công cụ để chứng minh cận dưới cho thuật toán ngẫu nhiên bằng cách xét thuật toán xác định trên một phân phối đầu vào.

Ý tưởng ở dạng trực giác:

1. Chọn một phân phối \(D\) trên các chuỗi đầu vào hợp lệ.
2. Xét mọi thuật toán xác định.
3. Chứng minh rằng dưới \(D\), mỗi thuật toán xác định có chi phí kỳ vọng ít nhất một mức nào đó so với \(OPT\).
4. Suy ra mọi thuật toán ngẫu nhiên cũng có một chuỗi đầu vào mà chi phí kỳ vọng không thể thấp hơn mức cận tương ứng, trong mô hình đối thủ không thích nghi và các điều kiện của định lý.

Lý do là một thuật toán ngẫu nhiên có thể được xem như chọn một thuật toán xác định từ một phân phối các thuật toán xác định. Nếu mọi thuật toán xác định đều có chi phí kỳ vọng lớn dưới \(D\), việc trộn chúng ngẫu nhiên không thể làm chi phí kỳ vọng thấp hơn cận đó.

Yao không nói rằng chỉ cần chọn một bộ dữ liệu ngẫu nhiên bất kỳ là đã có cận dưới. Phân phối phải được xây dựng và chứng minh phù hợp với mô hình.

## 12. Phân tích khấu hao và phân tích cạnh tranh

Hai kỹ thuật đều xét một chuỗi thao tác, nhưng trả lời câu hỏi khác nhau.

**Phân tích khấu hao (amortized analysis)** phân bổ chi phí của các thao tác đắt tiền lên nhiều thao tác trong cùng một chuỗi. Nó thường dùng để chứng minh tổng chi phí của một cấu trúc dữ liệu hoặc thuật toán sau \(n\) thao tác.

**Phân tích cạnh tranh** so sánh tổng chi phí của thuật toán trực tuyến với chi phí của phương án tối ưu ngoại tuyến trên cùng chuỗi đầu vào.

Ví dụ, một thao tác mở rộng mảng động có thể tốn \(O(n)\), nhưng nếu tăng gấp đôi dung lượng, chi phí khấu hao mỗi lần thêm phần tử là \(O(1)\). Đây là phân tích khấu hao của thao tác thêm.

Nếu cấu trúc đó được dùng trong một thuật toán trực tuyến, ta vẫn cần so sánh quyết định của thuật toán với \(OPT\) để có tỷ số cạnh tranh. Chi phí khấu hao nhỏ không tự chứng minh tỷ số cạnh tranh tốt.

### 12.1. Dùng hàm thế năng để so sánh với OPT

Có thể kết hợp hai ý tưởng bằng hàm thế năng \(\Phi_t\) mô tả trạng thái tương đối giữa thuật toán trực tuyến và \(OPT\).

Giả sử chi phí thực của thuật toán ở bước \(t\) là \(c_t\). Định nghĩa chi phí khấu hao:

\[
\widehat c_t=c_t+\Phi_t-\Phi_{t-1}.
\]

Cộng trên \(n\) bước:

\[
\sum_{t=1}^{n}c_t
=\sum_{t=1}^{n}\widehat c_t+\Phi_0-\Phi_n.
\]

Nếu \(\Phi_n\ge0\), ta có:

\[
\sum_{t=1}^{n}c_t
\le\sum_{t=1}^{n}\widehat c_t+\Phi_0.
\]

Trong phân tích cạnh tranh, ta cố gắng chứng minh ở mỗi bước:

\[
\widehat c_t
\le c\cdot c_t^{OPT},
\]

với \(c_t^{OPT}\) là chi phí của đối thủ tối ưu ở bước tương ứng. Khi cộng lại:

\[
\boxed{
A(\sigma)\le c\cdot OPT(\sigma)+\Phi_0.
}
\]

Đây là cách dùng thế năng để chứng minh tỷ số cạnh tranh. Việc chọn \(\Phi\) phù hợp thường là phần khó nhất.

## 13. Bảo đảm theo chuỗi đầu vào và phân phối đầu vào

Một thuật toán có thể được đánh giá theo nhiều mô hình:

- **Worst-case competitive:** bất đẳng thức đúng cho mọi chuỗi hợp lệ.
- **Expected competitive:** kỳ vọng theo ngẫu nhiên của thuật toán trên mỗi chuỗi cố định.
- **Average-case:** kỳ vọng theo một phân phối đầu vào được chỉ định.
- **High-probability:** xác suất chi phí vượt ngưỡng bị chặn.

Không được thay thế các mô hình này cho nhau. Một thuật toán có tỷ số cạnh tranh worst-case tốt không cần giả định phân phối. Một thuật toán average-case có thể hoạt động tốt trên dữ liệu thường gặp nhưng kém trước chuỗi đối kháng.

Nếu nguồn dữ liệu đến từ người dùng có thể điều khiển, phân tích worst-case hoặc đối thủ thích nghi thường quan trọng. Nếu dữ liệu được sinh bởi một quy trình thống kê ổn định và mô hình có thể biện minh, average-case có thể cung cấp dự báo thực tế hơn.

## 14. Giới hạn khi quyết định có thể hoàn tác

Nhiều định nghĩa online cổ điển giả định hành động là không thể hoàn tác. Nhưng một số hệ thống cho phép điều chỉnh:

- Di chuyển công việc sang máy khác.
- Thay đổi trang trong cache.
- Hủy đặt chỗ và đặt lại.
- Chuyển yêu cầu sang dịch vụ khác.
- Gỡ ghép một cặp và ghép lại.

Khả năng sửa quyết định được gọi là recourse. Recourse có thể cải thiện chất lượng lời giải nhưng phải tính chi phí thay đổi:

- Thời gian di chuyển hoặc sao chép dữ liệu.
- Gián đoạn dịch vụ.
- Chi phí hủy và đặt lại.
- Rủi ro mất tính nhất quán.
- Số lần thay đổi tối đa.

Một mô hình cho phép recourse không thể so sánh trực tiếp với mô hình không cho phép nếu không tính các chi phí này.

## 15. Resource augmentation

Trong một số phân tích, thuật toán trực tuyến được cấp thêm tài nguyên so với \(OPT\), chẳng hạn:

- Cache lớn hơn.
- Máy xử lý nhanh hơn.
- Nhiều máy hơn.
- Băng thông cao hơn.
- Thời gian xử lý hoặc dung lượng bộ nhớ bổ sung.

Đây là **resource augmentation**. Mục tiêu là xem cần thêm bao nhiêu tài nguyên để thuật toán trực tuyến đạt chất lượng gần tối ưu.

Ví dụ, một thuật toán lập lịch có thể đạt makespan cạnh tranh tốt hơn nếu được cấp máy nhanh hơn một hệ số nhỏ. Một thuật toán cache có thể giảm fault đáng kể nếu có thêm vài khung trang.

Khi báo cáo kết quả, phải ghi rõ tài nguyên của thuật toán và \(OPT\) khác nhau ở điểm nào. Tỷ số cạnh tranh có ý nghĩa khi chuẩn so sánh được định nghĩa nhất quán.

## 16. Online algorithm và streaming algorithm

Thuật toán trực tuyến và thuật toán luồng dữ liệu (streaming algorithm) có liên quan nhưng không đồng nhất.

**Online algorithm** tập trung vào quyết định được đưa ra khi đầu vào đến dần. Hành động có thể không thể hoàn tác và chất lượng thường được đo bằng competitive ratio.

**Streaming algorithm** tập trung vào xử lý luồng lớn với bộ nhớ nhỏ, thường chỉ được phép đọc một hoặc vài lượt. Nó duy trì một tóm tắt hoặc trạng thái nhỏ để trả lời truy vấn về toàn bộ luồng.

Ví dụ:

- Bộ lập lịch gán mỗi công việc đến máy nào là bài toán online.
- Thuật toán ước lượng số phần tử phân biệt bằng sketch là bài toán streaming.
- Một hệ thống có thể vừa streaming vừa online nếu nó chỉ đọc một lượt và phải quyết định hành động khi từng bản ghi đến.

Đánh giá streaming thường tập trung vào bộ nhớ, số lượt đọc và sai số xấp xỉ. Đánh giá online thường tập trung vào chất lượng quyết định so với \(OPT\). Một thuật toán có thể cần cả hai loại phân tích.

## 17. Đúng đắn trong môi trường trực tuyến

Thuật toán trực tuyến vẫn phải thỏa mãn đặc tả chức năng. Mỗi quyết định phải duy trì các bất biến của hệ thống.

Ví dụ:

- Thuật toán matching không được ghép một đỉnh với hai đỉnh khác.
- Bộ quản lý cache không được vượt quá \(k\) khung trang.
- Bộ lập lịch không được gán một công việc cho hai máy nếu mô hình yêu cầu một bản thực thi.
- Thuật toán đặt chỗ không được cấp cùng một tài nguyên độc quyền cho hai khách hàng.

Phân tích cạnh tranh chỉ có ý nghĩa nếu thuật toán luôn tạo lời giải khả thi. Một thuật toán có tỷ số chi phí tốt nhưng vi phạm ràng buộc không phải là lời giải hợp lệ.

## 18. Khi nào online analysis hữu ích?

Phân tích trực tuyến phù hợp khi:

- Không thể lưu toàn bộ đầu vào trước khi quyết định.
- Dữ liệu đến liên tục hoặc có độ trễ thời gian thực.
- Quyết định hiện tại làm thay đổi tài nguyên còn lại.
- Thông tin tương lai không thể dự đoán đáng tin cậy.
- Muốn định lượng mức mất mát do thiếu thông tin tương lai.
- Cần chứng minh giới hạn mà mọi thuật toán trực tuyến đều phải chịu.

Một số lĩnh vực ứng dụng:

| Lĩnh vực | Quyết định trực tuyến | Chi phí cần đánh giá |
|---|---|---|
| Cloud scheduling | Gán công việc cho máy | Makespan, độ trễ, năng lượng |
| Cache | Chọn trang bị loại | Page fault, I/O |
| Vận tải | Ghép đơn với xe | Quãng đường, thời gian giao |
| Matching | Ghép đỉnh mới đến | Số cặp ghép |
| Quản lý năng lực | Thuê hay mua tài nguyên | Tổng chi phí |
| Streaming | Cập nhật tóm tắt luồng | Bộ nhớ và sai số |

## 19. Giới hạn của competitive ratio

Competitive ratio là công cụ mạnh nhưng có một số giới hạn:

1. **Đối thủ có thể quá mạnh so với thực tế.** Chuỗi worst-case có thể rất hiếm hoặc không xuất hiện trong môi trường vận hành.
2. **OPT có thể là chuẩn không thực hiện được.** Nó biết tương lai và đôi khi có thể dùng thông tin mà hệ thống thực không có.
3. **Tỷ số bỏ qua quy mô tuyệt đối.** Tỷ số 2 giữa hai chi phí rất nhỏ có thể ít quan trọng hơn một tỷ số 1,1 giữa các chi phí khổng lồ.
4. **Hằng số cộng có thể quan trọng.** Với chuỗi ngắn, chi phí khởi động có thể chi phối.
5. **Mô hình chi phí có thể thiếu thực tế.** Băng thông, độ trễ, di chuyển dữ liệu và lỗi có thể bị bỏ qua.
6. **Đối thủ thích nghi và không thích nghi cho kết quả khác nhau.** Không thể so sánh tỷ số nếu mô hình đối thủ khác.
7. **Một tỷ số tốt không đảm bảo công bằng giữa người dùng.** Thuật toán có thể tối ưu tổng chi phí nhưng gây độ trễ lớn cho một nhóm yêu cầu.

Do đó, nên kết hợp competitive analysis với đo thực nghiệm, mô hình phân phối dữ liệu và các mục tiêu vận hành.

## 20. Kết hợp chứng minh với thực nghiệm

Để đánh giá một thuật toán trực tuyến trong hệ thống thật, nên thực hiện:

1. Định nghĩa rõ thông tin thuật toán được thấy tại mỗi thời điểm.
2. Xác định quyết định nào có thể hoàn tác và chi phí recourse.
3. Chọn mô hình chi phí: tổng chi phí, makespan, page fault, độ trễ hay lợi ích.
4. Định nghĩa \(OPT\) với cùng ràng buộc và tài nguyên.
5. Chứng minh cận cạnh tranh hoặc cận dưới trong mô hình lý thuyết.
6. Tạo chuỗi thử nghiệm đại diện và chuỗi đối kháng có chủ đích.
7. Đo chất lượng quyết định, thời gian CPU, bộ nhớ và độ trễ.
8. Kiểm tra độ nhạy với thay đổi phân phối, tải và hành vi người dùng.
9. Nếu có ngẫu nhiên, ghi seed, số lần lặp và phân phối kết quả.
10. Nêu rõ giới hạn của mô hình khi chuyển kết luận sang triển khai.

Nên báo cáo cả tỷ số so với một baseline thực tế, chẳng hạn chính sách hiện tại, bên cạnh \(OPT\) lý thuyết. Điều đó giúp hiểu cả giới hạn lý thuyết lẫn mức cải thiện có thể đạt được trong thực tế.

## 21. Ví dụ tổng hợp: chọn chính sách cho cache dịch vụ

Một dịch vụ có cache \(k\) trang. Các yêu cầu đến liên tục từ nhiều người dùng. Ta đang cân nhắc LRU và một chính sách dựa trên tần suất truy cập.

**LRU** cập nhật thứ tự gần đây ở mỗi yêu cầu và loại trang ít được dùng gần nhất. Nó có bảo đảm \(k\)-competitive trong mô hình paging chuẩn.

**Chính sách tần suất** giữ các trang được yêu cầu nhiều trong một cửa sổ lịch sử. Nó có thể phù hợp với phân phối ổn định, nhưng dễ phản ứng chậm khi workload đổi đột ngột.

Quy trình đánh giá:

- Xác định một yêu cầu trang là đơn vị đầu vào.
- Xác định chi phí một cache miss.
- Định nghĩa \(OPT\) là chính sách biết toàn bộ chuỗi nhưng có cùng kích thước cache.
- So sánh số fault trên chuỗi thực, chuỗi có pha và chuỗi đối kháng.
- Đo độ trễ tải trang và ảnh hưởng của I/O ngoài cache.
- Kiểm tra việc một người dùng tạo nhiều yêu cầu có thể làm lệch chính sách tần suất hay không.

LRU có bảo đảm lý thuyết rõ ràng; chính sách tần suất có thể tốt trên một phân phối cụ thể. Lựa chọn cuối cùng phụ thuộc vào yêu cầu worst-case, độ ổn định của workload và chi phí triển khai.

## 22. Các lỗi thường gặp

- **Dùng thông tin tương lai khi mô tả thuật toán online.** Quyết định phải dựa trên tiền tố đã thấy.
- **So sánh với một \(OPT\) không cùng ràng buộc.** Chuẩn ngoại tuyến phải có cùng tài nguyên và điều kiện bài toán, trừ khi resource augmentation được nêu rõ.
- **Nhầm competitive ratio với Big-O thời gian chạy.** Một đại lượng đo chất lượng quyết định, đại lượng kia đo tăng trưởng chi phí tính toán.
- **Không ghi rõ bài toán tối thiểu hóa hay tối đa hóa.** Chiều của bất đẳng thức khác nhau.
- **Bỏ qua hằng số cộng.** Chi phí khởi động có thể chi phối chuỗi ngắn.
- **Dùng cận của đối thủ không thích nghi cho đối thủ thích nghi.** Mô hình đối thủ là một phần của kết quả.
- **Diễn giải kỳ vọng thành bảo đảm mọi lần chạy.** Thuật toán ngẫu nhiên có thể có đuôi phân phối chi phí lớn.
- **Cho rằng ngẫu nhiên luôn cải thiện mọi mô hình.** Cần nêu phân phối đầu vào và đối thủ.
- **Nhầm phân tích khấu hao với phân tích cạnh tranh.** Tổng chi phí khấu hao của cấu trúc dữ liệu chưa so sánh với \(OPT\).
- **Quên kiểm tra tính khả thi.** Tỷ số tốt không cứu được thuật toán vi phạm ràng buộc.
- **Không tính chi phí thay đổi quyết định.** Recourse có thể làm hệ thống tốn thời gian và tài nguyên.
- **Chỉ thử dữ liệu trung bình.** Cần thử cả chuỗi khó, thay đổi pha và tình huống tải cực trị.
- **Coi \(OPT\) là chính sách có thể triển khai.** Nó thường chỉ là chuẩn lý thuyết biết trước tương lai.
- **Bỏ qua thời gian xử lý thuật toán.** Quyết định tốt nhưng tính quá chậm vẫn không đáp ứng yêu cầu trực tuyến.

## 23. Quy trình phân tích một thuật toán trực tuyến

Khi phân tích một thuật toán online, hãy đi theo các bước:

1. Định nghĩa chuỗi đầu vào và thời điểm từng phần tử được tiết lộ.
2. Liệt kê thông tin thuật toán biết ở mỗi thời điểm.
3. Xác định trạng thái, hành động và quyết định không thể hoàn tác.
4. Xác định ràng buộc khả thi phải được duy trì sau mỗi bước.
5. Định nghĩa hàm chi phí và phương án tối ưu ngoại tuyến \(OPT\).
6. Chọn mô hình đối thủ: cố định, thích nghi hoặc phân phối.
7. Tìm chiến lược và chứng minh cận cạnh tranh.
8. Tìm chuỗi đối kháng để kiểm tra cận dưới hoặc giới hạn.
9. Nếu ngẫu nhiên, xác định biến ngẫu nhiên và phép lấy kỳ vọng.
10. Tách chi phí tính toán khỏi chất lượng quyết định.
11. Đánh giá recourse, resource augmentation và các ràng buộc thực tế.
12. Thử nghiệm trên dữ liệu đại diện, dữ liệu chuyển pha và dữ liệu đối kháng.

## 24. Bài tập tự kiểm tra

**Câu 1.** Điều gì làm một thuật toán trở thành online?

**Đáp án:** Nó nhận đầu vào theo từng phần và phải quyết định dựa trên thông tin đã đến, không biết phần tương lai.

**Câu 2.** Với bài toán tối thiểu hóa, điều kiện \(c\)-competitive có dạng nào?

**Đáp án:** \(A(\sigma)\le c\cdot OPT(\sigma)+\beta\) với mọi chuỗi hợp lệ và một hằng số cộng \(\beta\).

**Câu 3.** Chiến lược thuê tối đa \(B\) đơn vị thời gian rồi mua trong ski rental có tỷ số nào?

**Đáp án:** Tối đa 2 so với phương án ngoại tuyến biết trước thời gian sử dụng.

**Câu 4.** LRU loại trang nào?

**Đáp án:** Trang lâu nhất chưa được sử dụng.

**Câu 5.** Vì sao Ranking tốt hơn greedy trong online bipartite matching chuẩn?

**Đáp án:** Nó dùng thứ tự ngẫu nhiên của các đỉnh phía đã biết để giảm nguy cơ tiêu thụ sớm những đỉnh cần cho yêu cầu đến sau; bảo đảm kỳ vọng là \(1-1/e\) trước đối thủ không thích nghi.

**Câu 6.** List Scheduling gán công việc mới cho máy nào?

**Đáp án:** Máy có tổng tải hiện tại nhỏ nhất; trong mô hình chuẩn, makespan không quá \((2-1/m)OPT\).

**Câu 7.** Expected competitive ratio có bảo đảm từng lần chạy không?

**Đáp án:** Không. Nó giới hạn kỳ vọng theo ngẫu nhiên, không giới hạn mọi kết quả ngẫu nhiên.

**Câu 8.** Phân tích khấu hao khác phân tích cạnh tranh ở điểm nào?

**Đáp án:** Khấu hao giới hạn tổng chi phí của một chuỗi thao tác; cạnh tranh so sánh chi phí thuật toán online với \(OPT\) biết trước toàn bộ chuỗi.

---

Thuật toán trực tuyến phải hành động khi chỉ biết tiền tố của đầu vào, nên thường không thể đạt nghiệm tối ưu ngoại tuyến trên mọi chuỗi. Competitive analysis định lượng sự khác biệt bằng bất đẳng thức \(A(\sigma)\le c\,OPT(\sigma)+\beta\) cho bài toán tối thiểu hóa, đồng thời cần xác định mô hình đối thủ và nguồn ngẫu nhiên. Ski rental minh họa tỷ số 2 của chiến lược thuê rồi mua; paging cho thấy LRU là \(k\)-competitive; online matching và scheduling minh họa các bảo đảm khác nhau theo mô hình. Phân tích khấu hao có thể hỗ trợ chứng minh nhưng không thay thế phép so sánh với \(OPT\). Khi áp dụng, cần kết hợp chứng minh worst-case với dữ liệu thực nghiệm, chi phí tính toán, khả năng hoàn tác và giới hạn tài nguyên của hệ thống.
