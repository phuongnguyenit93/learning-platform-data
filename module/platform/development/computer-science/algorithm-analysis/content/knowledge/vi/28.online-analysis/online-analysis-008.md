# Phân tích pha hoặc thế năng trong chứng minh cạnh tranh

Thuật toán trực tuyến phải đưa ra quyết định khi dữ liệu đến từng phần và chưa biết các yêu cầu tương lai. Vì không có toàn bộ đầu vào ngay từ đầu, thuật toán có thể chọn một quyết định hợp lý tại thời điểm hiện tại nhưng phải trả thêm chi phí về sau. Phân tích cạnh tranh đánh giá chất lượng quyết định đó bằng cách so sánh chi phí của thuật toán trực tuyến với chi phí của một thuật toán tối ưu ngoại tuyến biết trước toàn bộ chuỗi yêu cầu.

Hai kỹ thuật chứng minh thường dùng là phân tích pha và phương pháp thế năng. Phân tích pha chia chuỗi yêu cầu thành các đoạn có cấu trúc, rồi so sánh số lỗi hoặc chi phí của thuật toán trực tuyến với cận dưới mà mọi thuật toán ngoại tuyến phải chịu. Phương pháp thế năng gán một giá trị không âm cho trạng thái hệ thống; giá trị này ghi nhận lợi thế hoặc bất lợi tích lũy và cho phép bù chi phí lớn ở một bước bằng phần thế năng đã tích lũy từ các bước trước.

Bài học thuộc chương **Phân tích trực tuyến** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Định nghĩa tỷ số cạnh tranh và hệ số cộng phụ thuộc tham số.
- Phân biệt thuật toán trực tuyến với thuật toán tối ưu ngoại tuyến.
- Chia chuỗi yêu cầu thành các pha theo một quy tắc xác định.
- Chứng minh cận trên và cận dưới bằng cách ghép các pha.
- Xây dựng hàm thế năng để theo dõi lợi thế giữa hai trạng thái.
- Dùng bất đẳng thức chi phí khấu hao và phép cộng triệt tiêu.
- Nhận diện giả định về đối thủ, trạng thái ban đầu và mô hình chi phí.

## 1. Bài toán trực tuyến

Một thuật toán trực tuyến nhận các yêu cầu lần lượt:

\[
\sigma=(r_1,r_2,\ldots,r_n)
\]

Khi xử lý yêu cầu \(r_t\), thuật toán chỉ biết các yêu cầu từ \(r_1\) đến \(r_t\), cùng trạng thái hiện tại của nó. Nó không được xem trước \(r_{t+1},\ldots,r_n\).

Một thuật toán ngoại tuyến (offline algorithm) được biết toàn bộ chuỗi \(\sigma\) trước khi đưa ra quyết định. Vì có thông tin tương lai, thuật toán tối ưu ngoại tuyến có thể chọn chiến lược tốt nhất cho cả chuỗi.

Gọi:

- \(A\) là thuật toán trực tuyến đang được đánh giá.
- \(OPT\) là thuật toán tối ưu ngoại tuyến.
- \(cost_A(\sigma)\) là tổng chi phí của \(A\) trên chuỗi \(\sigma\).
- \(OPT(\sigma)\) là chi phí nhỏ nhất có thể đạt được khi biết toàn bộ chuỗi.

Phân tích cạnh tranh không yêu cầu thuật toán trực tuyến phải biết cách chọn giống OPT. Mục tiêu là chứng minh chi phí của nó luôn nằm trong một hệ số nhân và một hằng số cộng so với OPT.

## 2. Tỷ số cạnh tranh

Một thuật toán \(A\) được gọi là \(c\)-competitive nếu tồn tại hằng số \(\beta\geq0\), không phụ thuộc độ dài chuỗi yêu cầu, sao cho với mọi chuỗi hợp lệ \(\sigma\):

\[
\boxed{
cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
}
\]

Trong đó:

- \(c\) là hệ số cạnh tranh.
- \(\beta\) là hệ số cộng, thường xử lý chi phí khởi tạo hoặc một số trường hợp ngắn.

Nếu \(\beta=0\), ta có bất đẳng thức cạnh tranh thuần:

\[
cost_A(\sigma)\leq c\cdot OPT(\sigma)
\]

Với một chuỗi có \(OPT(\sigma)>0\), tỷ số thực nghiệm là:

\[
\frac{cost_A(\sigma)}{OPT(\sigma)}
\]

Tuy nhiên, chứng minh cạnh tranh phải đúng với mọi chuỗi trong mô hình, không chỉ với một tập benchmark.

### 2.1. Vì sao cần hệ số cộng?

Một thuật toán có thể phải trả chi phí khởi tạo trước khi OPT phải trả chi phí tương ứng. Ví dụ, cache trực tuyến ban đầu rỗng có thể phải nạp một số trang ở những yêu cầu đầu tiên. Nếu chuỗi quá ngắn, tỷ số nhân đơn thuần có thể không mô tả tốt phần chi phí ban đầu.

Hệ số cộng \(\beta\) cho phép ghi nhận phần chênh lệch hữu hạn đó. Nó phải độc lập với độ dài chuỗi; nếu \(\beta\) tăng theo \(n\), nó không còn là hằng số cộng trong định nghĩa chuẩn.

### 2.2. Trường hợp OPT bằng 0

Nếu một chuỗi có chi phí tối ưu bằng 0, bất đẳng thức vẫn cần được kiểm tra:

\[
cost_A(\sigma)\leq\beta
\]

Vì vậy, không nên chỉ dùng tỷ số chia cho OPT khi OPT có thể bằng 0. Dạng bất đẳng thức với hệ số cộng bao quát cả trường hợp này.

## 3. Mô hình đối thủ

Đối thủ (adversary) tạo ra chuỗi yêu cầu để kiểm tra thuật toán trực tuyến. Mô hình đối thủ là một phần của định nghĩa bài toán.

### 3.1. Đối thủ cố định

Đối thủ chọn toàn bộ chuỗi yêu cầu trước khi thuật toán tung đồng xu hoặc đưa ra quyết định ngẫu nhiên. Đây thường được gọi là oblivious adversary.

Với thuật toán ngẫu nhiên, ta có thể chứng minh:

\[
\mathbb E[cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
\]

cho mọi chuỗi cố định \(\sigma\), trong đó kỳ vọng lấy theo ngẫu nhiên nội bộ của thuật toán.

### 3.2. Đối thủ thích nghi

Đối thủ thích nghi (adaptive adversary) có thể chọn yêu cầu tiếp theo dựa trên hành vi hoặc trạng thái mà nó quan sát được của thuật toán. Với thuật toán ngẫu nhiên, đây là mô hình mạnh hơn vì đối thủ có thể phản ứng với các lựa chọn ngẫu nhiên đã lộ ra.

Một bảo đảm đúng trước đối thủ cố định không tự động đúng trước đối thủ thích nghi. Khi nêu tỷ số cạnh tranh, cần nói rõ loại đối thủ và thông tin mà đối thủ quan sát được.

## 4. Ví dụ bài toán paging

Paging là bài toán quản lý cache có sức chứa \(k\) trang. Chuỗi yêu cầu gồm các trang cần được truy cập. Nếu trang được yêu cầu đã nằm trong cache, ta có cache hit với chi phí 0. Nếu trang chưa có, xảy ra cache miss với chi phí 1; thuật toán phải nạp trang và có thể phải đẩy một trang khác ra nếu cache đã đầy. Mô hình chuẩn giả định trang chỉ được nạp khi có yêu cầu, không có thao tác nạp trước miễn phí.

Thuật toán trực tuyến không biết trang nào sẽ được yêu cầu tiếp theo. OPT biết toàn bộ chuỗi và có thể chọn trang cần giữ lại để giảm tổng số cache miss.

Ví dụ với cache có \(k=3\), chuỗi:

\[
A,B,C,A,D,B,C,A
\]

Một thuật toán thay trang phải quyết định trang nào bị đẩy ra khi yêu cầu một trang mới đến trong lúc cache đã đầy. Quyết định đó ảnh hưởng đến các cache miss sau này.

Paging là môi trường phù hợp để minh họa phân tích pha vì chuỗi yêu cầu có thể được chia thành các đoạn dựa trên số trang phân biệt.

## 5. Chia chuỗi thành các pha

Giả sử cache có sức chứa \(k\). Ta chia chuỗi yêu cầu thành các pha cực đại sao cho mỗi pha chứa không quá \(k\) trang phân biệt.

Quy tắc chia:

1. Bắt đầu pha mới tại yêu cầu đầu tiên chưa được gán pha.
2. Tiếp tục thêm yêu cầu vào pha hiện tại khi tổng số trang phân biệt trong pha không vượt \(k\).
3. Nếu yêu cầu tiếp theo là trang phân biệt thứ \(k+1\), kết thúc pha hiện tại ngay trước yêu cầu đó.
4. Yêu cầu gây vượt giới hạn trở thành yêu cầu đầu tiên của pha kế tiếp.

Gọi các pha là:

\[
P_1,P_2,\ldots,P_m
\]

Mọi pha trừ pha cuối đều có đúng \(k\) trang phân biệt. Pha cuối có thể chứa ít hơn \(k\) trang vì chuỗi kết thúc trước khi xuất hiện trang phân biệt tiếp theo.

### 5.1. Ví dụ chia pha

Với \(k=3\), xét chuỗi:

\[
A,B,C,A,\ D,A,B,\ C,D,A
\]

Các pha theo quy tắc trên:

- \(P_1=(A,B,C,A)\), có ba trang phân biệt.
- \(P_2=(D,A,B)\), bắt đầu bằng D, trang không xuất hiện trong \(P_1\).
- \(P_3=(C,D,A)\), bắt đầu bằng C, trang không xuất hiện trong \(P_2\).

Pha cuối không cần kết thúc bằng một yêu cầu làm vượt giới hạn.

## 6. Cận trên của LRU trong một pha

LRU (Least Recently Used) thay trang ít được sử dụng gần đây nhất khi cache đầy.

Trong một pha có không quá \(k\) trang phân biệt, LRU gây nhiều nhất \(k\) cache miss.

Lý do:

- Mỗi trang phân biệt có thể gây một cache miss ở lần xuất hiện đầu tiên trong pha nếu nó chưa có trong cache.
- Sau khi một trang đã được yêu cầu trong pha, nó không thể bị đẩy ra trước khi pha kết thúc: trong pha chỉ có tối đa \(k-1\) trang phân biệt khác có thể được yêu cầu sau lần truy cập gần nhất của nó.
- Do đó, một trang không gây thêm cache miss lần thứ hai trong cùng pha.

Vì có không quá \(k\) trang phân biệt:

\[
\boxed{
faults_{\mathrm{LRU}}(P_i)\leq k
}
\]

Trên \(m\) pha:

\[
\boxed{
cost_{\mathrm{LRU}}(\sigma)\leq km
}
\]

Đây là cận trên cho thuật toán trực tuyến. Để chứng minh cạnh tranh, ta còn cần cận dưới cho OPT theo số pha.

## 7. Cận dưới của OPT bằng cách ghép các pha

Mỗi pha hoàn chỉnh \(P_i\), trừ pha cuối, có đúng \(k\) trang phân biệt. Yêu cầu đầu tiên của pha kế tiếp \(P_{i+1}\) là một trang không xuất hiện trong \(P_i\), vì nếu nó đã xuất hiện thì pha \(P_i\) chưa kết thúc theo quy tắc chia.

Do đó, hợp của hai pha liên tiếp \(P_i\) và \(P_{i+1}\) có ít nhất:

\[
k+1
\]

trang phân biệt.

Một cache chỉ giữ được \(k\) trang. Vì vậy, trong khoảng yêu cầu gồm hai pha đó, bất kỳ thuật toán nào cũng phải chịu ít nhất một cache miss. Nếu không có miss, cache tại đầu khoảng phải chứa sẵn tất cả \(k+1\) trang được yêu cầu, điều này là không thể.

Ta ghép các pha thành những cặp rời nhau:

\[
(P_1,P_2),\quad(P_3,P_4),\quad\ldots
\]

Các cặp này không chia sẻ yêu cầu. Mỗi cặp cần ít nhất một cache miss của OPT. Vì vậy:

\[
\boxed{
OPT(\sigma)\geq\left\lfloor\frac m2\right\rfloor
}
\]

Suy ra:

\[
m\leq2OPT(\sigma)+1
\]

Kết hợp với cận trên của LRU:

\[
cost_{\mathrm{LRU}}(\sigma)
\leq km
\leq2k\cdot OPT(\sigma)+k
\]

Vậy chứng minh pha đơn giản này cho:

\[
\boxed{
cost_{\mathrm{LRU}}(\sigma)
\leq2k\cdot OPT(\sigma)+k
}
\]

LRU là \(2k\)-competitive với hệ số cộng \(k\) theo lập luận ghép cặp pha ở trên. Đây là một cận hợp lệ nhưng chưa tối ưu; các chứng minh tinh hơn có thể đạt hệ số \(k\) cho LRU.

## 8. Ý nghĩa của chứng minh pha

Chứng minh vừa rồi có hai nửa:

**Cận trên cho thuật toán trực tuyến**

\[
cost_A(\sigma)\leq U(m)
\]

Ta phân tích số lỗi hoặc chi phí mà thuật toán có thể chịu trong mỗi pha.

**Cận dưới cho thuật toán tối ưu**

\[
OPT(\sigma)\geq L(m)
\]

Ta chứng minh cấu trúc của các pha buộc mọi thuật toán, kể cả thuật toán biết trước tương lai, phải trả ít nhất một lượng chi phí.

Sau đó loại bỏ biến trung gian \(m\) để thu được bất đẳng thức cạnh tranh:

\[
cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta
\]

Đây là khuôn mẫu chung của phân tích pha. Với bài toán khác paging, pha có thể được định nghĩa bằng số lần đổi hướng, số yêu cầu thuộc một nhóm, số lần một tài nguyên bị dùng hoặc một điều kiện cấu trúc khác. Điều quan trọng là mỗi pha phải giúp thiết lập được cả cận trên lẫn cận dưới.

## 9. Khi nào phân tích pha hữu ích?

Phân tích pha đặc biệt hữu ích khi:

- Chuỗi yêu cầu có thể chia thành các đoạn tự nhiên.
- Chi phí trong mỗi đoạn có thể bị chặn bằng một tham số cố định.
- Hai hoặc nhiều pha liên tiếp chứa đủ cấu trúc để buộc OPT phải trả chi phí.
- Các đoạn được ghép có thể chọn rời nhau để tránh đếm trùng cùng một chi phí OPT.

Một lỗi thường gặp là chứng minh mỗi pha hoặc mỗi cặp pha cần một lỗi OPT nhưng các khoảng yêu cầu được dùng để chứng minh lại chồng lấp. Khi đó một cache miss có thể bị đếm nhiều lần. Cần chỉ ra rõ các đoạn được dùng để tính cận dưới là rời nhau hoặc có quy tắc phân bổ chi phí không trùng.

## 10. Phương pháp thế năng

Phương pháp thế năng là một cách chứng minh cạnh tranh bằng cách gán một giá trị không âm cho trạng thái của hệ thống. Giá trị này được gọi là thế năng:

\[
\Phi_t\geq0
\]

Ở thời điểm \(t\), thế năng có thể đo:

- Mức độ khác nhau giữa trạng thái của thuật toán trực tuyến và OPT.
- Công việc tương lai mà thuật toán đã chuẩn bị trước.
- Số tài nguyên đang ở trạng thái thuận lợi hoặc bất lợi.
- Một khoản tín dụng toán học dùng để bù các bước đắt tiền về sau.

Thế năng không nhất thiết là năng lượng vật lý hay tiền đã được trả. Nó là một đại lượng phân tích được thiết kế để phản ánh trạng thái có liên quan đến chi phí tương lai.

## 11. Chi phí khấu hao trong phân tích cạnh tranh

Gọi:

- \(c_t^A\) là chi phí thực tế của thuật toán trực tuyến ở yêu cầu thứ \(t\).
- \(c_t^{OPT}\) là chi phí của OPT ở yêu cầu tương ứng.
- \(\Phi_{t-1}\) là thế năng trước yêu cầu.
- \(\Phi_t\) là thế năng sau yêu cầu.

Đặt chi phí khấu hao:

\[
\boxed{
\widehat c_t^A
=c_t^A+\Phi_t-\Phi_{t-1}
}
\]

Hay:

\[
\widehat c_t^A=c_t^A+\Delta\Phi_t
\]

Nếu chứng minh được với mọi yêu cầu:

\[
\boxed{
\widehat c_t^A\leq c\cdot c_t^{OPT}
}
\]

thì cộng qua tất cả yêu cầu:

\[
\sum_{t=1}^{n}
\left(c_t^A+\Phi_t-\Phi_{t-1}\right)
\leq
c\sum_{t=1}^{n}c_t^{OPT}
\]

Các số hạng thế năng triệt tiêu theo từng cặp:

\[
\Phi_1-\Phi_0+\Phi_2-\Phi_1+\cdots+\Phi_n-\Phi_{n-1}
=\Phi_n-\Phi_0
\]

Do đó:

\[
cost_A(\sigma)+\Phi_n-\Phi_0
\leq c\cdot OPT(\sigma)
\]

Suy ra:

\[
cost_A(\sigma)
\leq c\cdot OPT(\sigma)+\Phi_0-\Phi_n
\]

Nếu chọn \(\Phi_0=0\) và luôn bảo đảm \(\Phi_n\geq0\), ta thu được:

\[
\boxed{
cost_A(\sigma)\leq c\cdot OPT(\sigma)
}
\]

Nếu thế năng ban đầu bị chặn bởi hằng số \(\Phi_0\leq\beta\), ta có cận với hệ số cộng \(\beta\).

## 12. Trực giác về thế năng tăng và giảm

Khi:

\[
\Delta\Phi_t>0
\]

thế năng tăng. Chi phí khấu hao lớn hơn chi phí thực tế ở bước đó. Ta đang ghi nhận một phần bất lợi hoặc công việc đã tích lũy trong trạng thái.

Khi:

\[
\Delta\Phi_t<0
\]

thế năng giảm. Chi phí khấu hao nhỏ hơn chi phí thực tế. Phần giảm thế năng đóng góp vào việc thanh toán cho một bước có chi phí thực tế cao.

Điểm quan trọng là không cần mỗi bước trực tuyến đều rẻ. Ta chỉ cần tổng chi phí sau khi tính phần thay đổi thế năng được kiểm soát so với OPT.

### 12.1. Ví dụ sổ cái thế năng

Bảng sau minh họa cách cộng khấu hao cho một chuỗi ba yêu cầu. Đây là ví dụ số học về phép cộng triệt tiêu, không phải một thuật toán cụ thể:

| Bước | Chi phí trực tuyến \(c_t^A\) | Chi phí OPT \(c_t^{OPT}\) | \(\Phi_{t-1}\) | \(\Phi_t\) | \(\widehat c_t^A\) |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 0 | 1 | \(1+1=2\) |
| 2 | 3 | 1 | 1 | 0 | \(3-1=2\) |
| 3 | 1 | 1 | 0 | 1 | \(1+1=2\) |

Ở mỗi bước:

\[
\widehat c_t^A\leq2c_t^{OPT}
\]

Tổng chi phí thực tế của thuật toán trực tuyến là:

\[
cost_A=1+3+1=5
\]

Tổng chi phí OPT là:

\[
OPT=1+1+1=3
\]

Thế năng đầu là 0 và thế năng cuối là 1. Tổng chi phí khấu hao:

\[
5+(1-0)=6=2\cdot3
\]

Do đó:

\[
cost_A=5\leq2\cdot OPT=6
\]

Ví dụ cho thấy một bước có chi phí thực tế 3 vẫn có chi phí khấu hao 2 vì thế năng giảm từ 1 xuống 0.

## 13. Chọn hàm thế năng

Một hàm thế năng tốt cần thỏa các điều kiện:

1. **Không âm:** \(\Phi(s)\geq0\) với mọi trạng thái hợp lệ \(s\).
2. **Được xác định từ trạng thái:** có thể tính từ trạng thái thuật toán và các thông tin được phép dùng trong chứng minh.
3. **Phản ánh chi phí tương lai:** trạng thái có thế năng lớn hoặc nhỏ phải có ý nghĩa đối với lượng công việc còn lại hoặc mức chênh lệch với OPT.
4. **Dễ cập nhật:** có thể giới hạn \(\Delta\Phi\) sau mỗi yêu cầu.
5. **Tạo bất đẳng thức hữu ích:** \(c_t^A+\Delta\Phi_t\) cần bị chặn bởi hệ số cạnh tranh nhân với chi phí OPT.

Trong chứng minh cạnh tranh, thế năng thường phụ thuộc đồng thời vào trạng thái của thuật toán trực tuyến và trạng thái của OPT. OPT là đối tượng phân tích; ta có thể giả sử nó chọn một lịch tối ưu cho chuỗi để so sánh.

Không nên chọn thế năng chỉ vì công thức trông đơn giản. Nếu nó không giúp kiểm soát bước có chi phí lớn hoặc không duy trì tính không âm, phép chứng minh sẽ không khép kín.

## 14. Quy trình xây dựng chứng minh bằng thế năng

Một quy trình thực hành:

1. Mô tả trạng thái của thuật toán trực tuyến sau mỗi yêu cầu.
2. Mô tả trạng thái tương ứng của OPT.
3. Xác định nguồn chênh lệch chi phí giữa hai trạng thái.
4. Chọn \(\Phi_t\) để đo chênh lệch hoặc tín dụng liên quan.
5. Kiểm tra \(\Phi_t\geq0\) và xác định \(\Phi_0\).
6. Phân loại các trường hợp của một yêu cầu mới.
7. Tính \(c_t^A\), \(c_t^{OPT}\) và \(\Delta\Phi_t\) trong từng trường hợp.
8. Chứng minh \(\widehat c_t^A\leq c\,c_t^{OPT}\).
9. Cộng các bất đẳng thức và triệt tiêu các số hạng thế năng.
10. Dùng \(\Phi_n\geq0\) để suy ra cận tổng.

Nếu có một trường hợp làm bất đẳng thức không đúng, cần điều chỉnh thế năng hoặc hệ số cạnh tranh; không được bỏ qua trường hợp đó chỉ vì nó hiếm.

## 15. So sánh phân tích pha và phương pháp thế năng

| Tiêu chí | Phân tích pha | Phương pháp thế năng |
|---|---|---|
| Đơn vị phân tích | Một pha hoặc nhóm pha | Một yêu cầu hoặc một bước |
| Công cụ chính | Phân hoạch chuỗi và đếm chi phí | Hàm trạng thái \(\Phi\) |
| Cận trên | Chi phí trực tuyến trong mỗi pha | Chi phí khấu hao mỗi bước |
| Cận dưới OPT | Cấu trúc của các pha buộc OPT trả chi phí | Chi phí OPT xuất hiện trong bất đẳng thức từng bước |
| Điểm mạnh | Trực quan khi chuỗi có các giai đoạn tự nhiên | Linh hoạt khi trạng thái có thể đo bằng một đại lượng |
| Rủi ro | Đếm trùng chi phí giữa các đoạn chồng lấp | Chọn thế năng không bảo đảm không âm hoặc không kiểm soát được biến thiên |

Hai phương pháp không loại trừ nhau. Có thể dùng pha để chia chuỗi, rồi dùng thế năng để phân tích trạng thái bên trong mỗi pha. Ngược lại, một hàm thế năng có thể được thiết kế sao cho nó tăng hoặc giảm tại ranh giới pha.

## 16. Đối thủ và cận dưới cạnh tranh

Muốn chứng minh một tỷ số cạnh tranh là tốt, ngoài cận trên cho thuật toán, ta thường cần một chuỗi yêu cầu bất lợi để chứng minh không thể có hệ số nhỏ hơn trong mô hình.

Một chuỗi như vậy được gọi là chuỗi đối kháng (adversarial sequence). Nó có thể được xây dựng dựa trên quyết định mà thuật toán trực tuyến vừa đưa ra.

Ví dụ trong paging:

- Cache có \(k\) trang.
- Đối thủ yêu cầu một trang chưa có trong cache.
- Sau khi thuật toán nạp trang và đẩy một trang ra, đối thủ có thể chọn trang vừa bị đẩy nếu mô hình cho phép quan sát quyết định đó.

Đối với thuật toán ngẫu nhiên, cách xây dựng đối thủ phải phù hợp với mô hình đã chọn. Nếu đối thủ được phép quan sát ngẫu nhiên, cận dưới có thể mạnh hơn so với đối thủ cố định.

Một chứng minh cạnh tranh hoàn chỉnh nên nêu rõ:

- Chuỗi yêu cầu hợp lệ.
- Trạng thái ban đầu.
- Thông tin đối thủ được phép quan sát.
- Chi phí mà thuật toán trực tuyến phải trả.
- Chi phí mà OPT có thể đạt được.
- Cách suy ra tỷ số hoặc hệ số cộng.

## 17. Thuật toán ngẫu nhiên và kỳ vọng

Với thuật toán ngẫu nhiên, chi phí phụ thuộc cả chuỗi yêu cầu lẫn kết quả ngẫu nhiên nội bộ. Một định nghĩa thường dùng trước đối thủ cố định là:

\[
\boxed{
\mathbb E[cost_A(\sigma)]
\leq c\cdot OPT(\sigma)+\beta
}
\]

Kỳ vọng được lấy theo ngẫu nhiên của thuật toán, còn \(\sigma\) được giữ cố định.

Nếu dùng phương pháp thế năng trong phân tích ngẫu nhiên, có thể chứng minh bất đẳng thức kỳ vọng:

\[
\mathbb E[c_t^A+\Delta\Phi_t]
\leq c\cdot c_t^{OPT}
\]

cho từng yêu cầu hoặc cho tổng chuỗi. Khi cộng, tính tuyến tính của kỳ vọng và phép triệt tiêu thế năng vẫn được áp dụng.

Nếu đối thủ thích nghi, chuỗi yêu cầu có thể phụ thuộc vào kết quả ngẫu nhiên đã quan sát. Khi đó không thể đơn giản xem \(\sigma\) là cố định độc lập với ngẫu nhiên. Cần nêu rõ điều kiện thông tin và chứng minh trong đúng mô hình đó.

## 18. Hệ số cạnh tranh và quy mô tham số

Hệ số cạnh tranh có thể phụ thuộc vào tham số cố định của bài toán, chẳng hạn sức chứa cache \(k\), số máy chủ hoặc số tài nguyên.

Với paging, một kết quả dạng:

\[
cost_A(\sigma)\leq c(k)\,OPT(\sigma)+\beta(k)
\]

được hiểu là cận cạnh tranh theo tham số \(k\). Khi \(k\) thay đổi, hệ số cạnh tranh cũng có thể thay đổi.

Không nên gọi \(c(k)\) là một hằng số tuyệt đối nếu bài toán đang xét cả họ trường hợp với \(k\) tăng. Cần nói rõ đang đo:

- Cạnh tranh với \(k\) cố định.
- Tốc độ tăng của hệ số theo \(k\).
- Khả năng có một hệ số độc lập với \(k\).

Điều này tương tự phân tích độ phức tạp theo nhiều tham số: ký hiệu phải cho biết tham số nào được xem là cố định và tham số nào tăng.

## 19. Giới hạn của phân tích cạnh tranh

Tỷ số cạnh tranh là một tiêu chuẩn mạnh vì xem xét chuỗi bất lợi nhất. Nhưng nó không phải thước đo duy nhất của chất lượng thực tế:

- Chuỗi đối kháng có thể hiếm trong workload thật.
- Hệ số cạnh tranh có thể lớn dù thuật toán hoạt động tốt trên dữ liệu thường gặp.
- Hệ số cộng có thể đáng kể với chuỗi ngắn.
- Mô hình chi phí đơn vị có thể bỏ qua độ trễ, kích thước dữ liệu và I/O.
- OPT có thể là chuẩn so sánh lý thuyết không thể triển khai vì cần biết tương lai.
- Với thuật toán ngẫu nhiên, kết quả kỳ vọng không tự bảo đảm phân vị đuôi thấp.

Do đó, nên kết hợp chứng minh cạnh tranh với đo thực nghiệm trên workload đại diện, đồng thời báo cáo mô hình đối thủ và tham số rõ ràng.

## 20. Quy trình phân tích cạnh tranh

Khi giải một bài toán trực tuyến:

1. Xác định yêu cầu đến theo thứ tự nào và thuật toán được biết thông tin gì.
2. Xác định trạng thái, hành động và chi phí của mỗi hành động.
3. Định nghĩa OPT trên cùng chuỗi yêu cầu và cùng điều kiện ban đầu.
4. Chọn mô hình đối thủ: cố định hay thích nghi.
5. Chọn mục tiêu chứng minh: cận trên, cận dưới hoặc cả hai.
6. Nếu dùng phân tích pha, định nghĩa quy tắc chia pha và kiểm tra các pha ghép có rời nhau không.
7. Tính chi phí tối đa của thuật toán trực tuyến trong một pha.
8. Chứng minh số pha hoặc nhóm pha buộc OPT trả ít nhất một chi phí.
9. Nếu dùng thế năng, định nghĩa \(\Phi\), chứng minh không âm và tính \(\Delta\Phi\) theo từng trường hợp.
10. Cộng các bất đẳng thức, xử lý thế năng đầu và cuối.
11. Tách hệ số nhân và hệ số cộng.
12. Kiểm tra các chuỗi ngắn, trạng thái ban đầu và trường hợp OPT bằng 0.
13. Đối chiếu giả định với ứng dụng thực tế và benchmark.

## 21. Những lỗi thường gặp

- **So sánh với một thuật toán ngoại tuyến bất kỳ.** Cần so với chi phí tối ưu \(OPT\), hoặc chứng minh thuật toán ngoại tuyến đang dùng thực sự tối ưu.
- **Không nêu mô hình đối thủ.** Kết quả cho đối thủ cố định không tự động áp dụng cho đối thủ thích nghi.
- **Bỏ hệ số cộng.** Các yêu cầu đầu tiên và trạng thái khởi tạo có thể tạo chênh lệch hữu hạn.
- **Chia pha không cực đại.** Nếu ranh giới pha không theo quy tắc đã định, tính chất pha trước có đủ \(k\) trang phân biệt có thể sai.
- **Đếm trùng cache miss của OPT.** Các khoảng dùng cho cận dưới phải rời nhau hoặc có quy tắc phân bổ không trùng.
- **Khẳng định LRU chỉ có k-competitive từ chứng minh ghép cặp đơn giản.** Lập luận ghép cặp trong bài này chỉ cho cận \(2k\) với hệ số cộng \(k\); muốn đạt cận chặt hơn cần chứng minh tinh hơn.
- **Chọn thế năng âm.** Điều kiện không âm ở cuối là phần cần thiết để bỏ số hạng thế năng cuối.
- **Quên thế năng ban đầu.** Nếu \(\Phi_0\ne0\), nó xuất hiện như một hệ số cộng trong cận tổng.
- **Cộng chi phí khấu hao nhưng không triệt tiêu đúng.** Phải dùng \(\Phi_t-\Phi_{t-1}\) nhất quán để các số hạng giữa chuỗi triệt tiêu.
- **Dùng một thế năng không phản ánh trạng thái liên quan.** Khi \(\Delta\Phi\) không bù được các bước đắt, bất đẳng thức từng bước không chứng minh được.
- **Đồng nhất kỳ vọng với bảo đảm cho mọi lần chạy.** Cận kỳ vọng không tự động là cận xác suất cao.
- **Bỏ qua tham số.** Hệ số phụ thuộc cache size hoặc số tài nguyên phải được ghi rõ.

## 22. Bài tập tự luyện

**Bài 1.** Một thuật toán trực tuyến có chi phí không vượt quá \(3m\) trên \(m\) pha. OPT được chứng minh có chi phí ít nhất \(\lfloor m/2\rfloor\). Hãy suy ra một cận cạnh tranh có hệ số cộng.

**Gợi ý đáp án:** Từ \(OPT\geq\lfloor m/2\rfloor\), suy ra \(m\leq2OPT+1\). Do đó:

\[
cost_A\leq3m\leq6OPT+3
\]

Thuật toán là 6-competitive với hệ số cộng 3 theo các giả định đã cho.

**Bài 2.** Với paging có cache sức chứa \(k=4\), mỗi pha có tối đa 4 trang phân biệt. Ghép các pha thành cặp rời nhau. Mỗi cặp có ít nhất bao nhiêu trang phân biệt và vì sao OPT phải có ít nhất một cache miss trong cặp đó?

**Gợi ý đáp án:** Mỗi pha không phải pha cuối có đúng 4 trang phân biệt; yêu cầu đầu tiên của pha sau không thuộc tập đó. Hợp của cặp có ít nhất 5 trang phân biệt. Cache chỉ giữ 4 trang, nên không thể phục vụ toàn bộ cặp mà không có miss.

**Bài 3.** Một chứng minh dùng thế năng có chi phí trực tuyến \(c_t^A\), chi phí OPT \(c_t^{OPT}\), và chứng minh:

\[
c_t^A+\Phi_t-\Phi_{t-1}\leq3c_t^{OPT}
\]

với mọi \(t\). Nếu \(\Phi_0=2\) và \(\Phi_n\geq0\), suy ra cận tổng nào?

**Gợi ý đáp án:** Cộng các bất đẳng thức:

\[
cost_A+\Phi_n-\Phi_0\leq3OPT
\]

Do đó:

\[
cost_A\leq3OPT+2-\Phi_n\leq3OPT+2
\]

Thuật toán có hệ số nhân 3 và hệ số cộng 2.

**Bài 4.** Vì sao một chứng minh kỳ vọng trước đối thủ cố định không tự động chứng minh cùng cận trước đối thủ thích nghi?

**Gợi ý đáp án:** Đối thủ thích nghi có thể chọn yêu cầu tiếp theo dựa trên kết quả ngẫu nhiên đã quan sát. Khi đó chuỗi yêu cầu phụ thuộc vào ngẫu nhiên của thuật toán, nên không còn là chuỗi cố định độc lập với phép lấy kỳ vọng. Cần phân tích lại theo mô hình thông tin của đối thủ.

## Kết luận

Phân tích cạnh tranh đánh giá thuật toán trực tuyến bằng bất đẳng thức \(cost_A(\sigma)\leq c\cdot OPT(\sigma)+\beta\) trên mọi chuỗi yêu cầu trong mô hình đã xác định. Phân tích pha chia chuỗi thành các đoạn có cấu trúc, chứng minh cận trên cho thuật toán và cận dưới cho OPT trên các nhóm pha rời nhau. Với paging, lập luận ghép cặp đơn giản cho LRU cận \(2k\cdot OPT+k\). Phương pháp thế năng định nghĩa chi phí khấu hao \(c_t^A+\Phi_t-\Phi_{t-1}\); khi bất đẳng thức từng bước đúng, các số hạng thế năng triệt tiêu và cho cận tổng. Cả hai kỹ thuật đều cần mô tả rõ trạng thái ban đầu, tham số, đối thủ, mô hình chi phí và điều kiện không đếm trùng.
