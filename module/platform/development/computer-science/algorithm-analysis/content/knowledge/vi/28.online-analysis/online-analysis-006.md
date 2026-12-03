# Bài toán thuê hay mua và đánh đổi chờ đợi với cam kết

Nhiều quyết định trong hệ thống phải được đưa ra trước khi biết nhu cầu sẽ kéo dài bao lâu. Một người có thể thuê thiết bị theo ngày hoặc mua ngay; một dịch vụ có thể trả phí theo lần sử dụng hoặc cam kết mua gói dài hạn; một trung tâm dữ liệu có thể thuê máy chủ theo giờ hoặc đặt trước công suất. Mua sớm giảm chi phí lặp lại nếu nhu cầu kéo dài, nhưng có thể lãng phí nếu nhu cầu kết thúc nhanh. Chờ đợi giữ tính linh hoạt, nhưng có thể khiến tổng tiền thuê vượt chi phí mua.

Đây là bài toán trực tuyến (online problem): thuật toán phải quyết định dựa trên thông tin đã xuất hiện, trong khi độ dài tương lai của chuỗi yêu cầu chưa được biết. Bài toán thuê hay mua (ski rental) là mô hình cơ bản để phân tích sự đánh đổi giữa chờ đợi và cam kết. Nó cho thấy một chiến lược đơn giản có thể bảo đảm chi phí không vượt quá một hệ số cố định so với phương án tối ưu biết trước tương lai.

Sau bài học, người học có thể:

- Phân biệt thuật toán trực tuyến với thuật toán ngoại tuyến biết toàn bộ đầu vào.
- Mô hình hóa chi phí thuê, chi phí mua và thời điểm nhu cầu kết thúc.
- Tính chi phí tối ưu ngoại tuyến cho bài toán thuê hay mua.
- Phân tích chiến lược thuê đến ngưỡng rồi mua bằng tỷ số cạnh tranh.
- Chứng minh cận dưới cho mọi chiến lược xác định trong mô hình ski rental cơ bản.
- Giải thích vì sao quyết định sớm và chờ đợi tạo ra hai loại rủi ro khác nhau.
- Đánh giá ảnh hưởng của chi phí khởi tạo, giá trị còn lại, dự báo và ngẫu nhiên hóa.

## 1. Trực tuyến và ngoại tuyến

Một thuật toán ngoại tuyến (offline) biết toàn bộ chuỗi yêu cầu trước khi quyết định. Nó có thể chọn phương án tốt nhất dựa trên cả quá khứ và tương lai.

Một thuật toán trực tuyến (online) chỉ biết:

- Trạng thái hiện tại.
- Các yêu cầu đã xuất hiện.
- Các quyết định trước đó và chi phí đã phát sinh.

Nó phải đưa ra hành động hiện tại mà không biết chắc còn bao nhiêu yêu cầu trong tương lai. Một quyết định có thể khó đảo ngược: mua thiết bị, ký hợp đồng dài hạn hoặc cấp phát tài nguyên cố định.

Để so sánh thuật toán trực tuyến với phương án biết trước tương lai, ta dùng **tỷ số cạnh tranh** (competitive ratio). Với chuỗi yêu cầu \(\sigma\):

\[
\mathrm{CR}(A)=
\sup_{\sigma}
\frac{\mathrm{cost}_A(\sigma)}
{\mathrm{OPT}(\sigma)},
\]

trong đó \(A\) là thuật toán trực tuyến và \(\mathrm{OPT}\) là chi phí tối ưu ngoại tuyến trên cùng chuỗi. Tỷ số càng nhỏ thì thuật toán trực tuyến càng gần phương án biết trước tương lai.

Một số định nghĩa cho phép thêm hằng số cộng \(\beta\):

\[
\mathrm{cost}_A(\sigma)
\le c\,\mathrm{OPT}(\sigma)+\beta.
\]

Hằng số cộng hữu ích khi có chi phí cố định ban đầu hoặc trường hợp đầu vào rất nhỏ. Trong bài học cơ bản, ta dùng tỷ số cạnh tranh thuần để dễ thấy sự đánh đổi.

## 2. Mô hình ski rental

Giả sử một người cần dùng ván trượt trong \(T\) ngày liên tiếp, nhưng không biết trước mùa trượt sẽ kéo dài bao lâu.

- Thuê ván mỗi ngày tốn 1 đơn vị.
- Mua ván một lần tốn \(B\) đơn vị.
- \(B\) là số nguyên dương, thường giả sử \(B\ge2\).
- Sau khi mua, các ngày tiếp theo không phát sinh tiền thuê.

Ta chuẩn hóa giá thuê mỗi ngày thành 1. Nếu giá thuê là \(r\) và giá mua là \(C\), có thể chia mọi chi phí cho \(r\), khi đó \(B=C/r\) đóng vai trò ngưỡng tương đương.

Thuật toán trực tuyến không biết \(T\). Nó phải quyết định mỗi ngày tiếp tục thuê hay mua. Nếu mua quá sớm, có thể trả \(B\) dù chỉ dùng vài ngày. Nếu thuê quá lâu, tổng tiền thuê có thể lớn hơn giá mua.

## 3. Phương án tối ưu ngoại tuyến

Nếu biết trước \(T\), phương án tối ưu rất đơn giản:

- Nếu \(T<B\), thuê tất cả \(T\) ngày, chi phí \(T\).
- Nếu \(T\ge B\), mua ngay từ đầu, chi phí \(B\).

Vì vậy:

\[
\mathrm{OPT}(T)=\min(T,B).
\]

Đây là chuẩn so sánh cho mọi chiến lược trực tuyến. Một thuật toán trực tuyến không được biết \(T\), nên không thể luôn chọn đúng phương án ngoại tuyến cho mọi mùa trượt.

Ví dụ với \(B=10\):

| Độ dài mùa \(T\) | Thuê toàn bộ | Mua ngay | OPT |
|---:|---:|---:|---:|
| 3 | 3 | 10 | 3 |
| 8 | 8 | 10 | 8 |
| 10 | 10 | 10 | 10 |
| 15 | 15 | 10 | 10 |
| 30 | 30 | 10 | 10 |

Nếu biết \(T\), chỉ cần so sánh \(T\) với \(B\). Thuật toán trực tuyến không có thông tin này nên phải dùng một quy tắc dừng dựa trên số ngày đã quan sát.

## 4. Chiến lược ngưỡng: thuê trước, mua sau

Một chiến lược tự nhiên là thuê trong \(B-1\) ngày đầu. Nếu nhu cầu vẫn còn ở ngày thứ \(B\), mua ván trước khi dùng ngày đó.

Chiến lược:

    rentOrBuy(B):
        for day = 1 to B - 1:
            rent for one day

        if another day of use is requested:
            buy before using day B

        use the purchased item for later days

Nếu mùa trượt kết thúc trước ngày \(B\), thuật toán chỉ trả tiền thuê. Nếu nhu cầu kéo dài đến ngày \(B\), thuật toán đã trả \(B-1\) tiền thuê rồi trả thêm \(B\) để mua.

Chiến lược này thể hiện nguyên tắc: chờ đủ lâu để quan sát nhu cầu, nhưng đặt một ngưỡng trước khi tiền thuê tích lũy vượt đáng kể chi phí mua.

## 5. Phân tích tỷ số cạnh tranh

Xét hai trường hợp.

### Mùa kết thúc trước ngày mua

Nếu \(T<B\), thuật toán thuê \(T\) ngày:

\[
\mathrm{cost}_A(T)=T=\mathrm{OPT}(T).
\]

Tỷ số bằng 1.

### Mùa kéo dài đến ngày mua hoặc lâu hơn

Nếu \(T\ge B\), thuật toán trả:

\[
\mathrm{cost}_A(T)=(B-1)+B=2B-1.
\]

Phương án ngoại tuyến mua ngay, có chi phí:

\[
\mathrm{OPT}(T)=B.
\]

Tỷ số:

\[
\frac{\mathrm{cost}_A(T)}{\mathrm{OPT}(T)}
=\frac{2B-1}{B}
=2-\frac1B.
\]

Do đó:

\[
\boxed{\mathrm{CR}(A)\le 2-\frac1B<2.}
\]

Với \(B\) lớn, tỷ số tiến gần 2. Chiến lược không biết mùa trượt kết thúc khi nào, nhưng bảo đảm chi phí không quá gần gấp đôi phương án tối ưu ngoại tuyến trong mô hình này.

## 6. Vì sao không thể luôn đạt tỷ số 1?

Giả sử một thuật toán trực tuyến muốn luôn có chi phí đúng bằng OPT.

- Nếu nó mua ngay, một mùa chỉ kéo dài 1 ngày sẽ tốn \(B\) thay vì 1.
- Nếu nó tiếp tục thuê, một mùa có thể kéo dài đến \(B\) ngày hoặc hơn, khiến chi phí thuê tích lũy.

Hai chuỗi yêu cầu có cùng tiền tố ban đầu nhưng kết thúc ở các thời điểm khác nhau không thể được phân biệt trước khi thời điểm kết thúc xuất hiện. Thuật toán phải chọn một hành động cho tiền tố chung đó.

Sự thiếu thông tin tương lai tạo ra một khoảng cách không thể loại bỏ hoàn toàn giữa thuật toán trực tuyến và ngoại tuyến. Mục tiêu thực tế là tìm chiến lược có tỷ số cạnh tranh nhỏ nhất có thể, không phải luôn đạt OPT.

## 7. Cận dưới cho chiến lược xác định

Ta có thể chứng minh rằng mọi chiến lược xác định trong mô hình ski rental cơ bản đều có tỷ số cạnh tranh ít nhất:

\[
2-\frac1B.
\]

Giả sử một chiến lược quyết định mua vào ngày \(t\), sau khi đã thuê \(t-1\) ngày. Đối thủ chọn độ dài mùa trượt dựa trên thời điểm mua mà chiến lược đã xác định.

Nếu \(t\le B\), chọn mùa kết thúc đúng ngày \(t\). Thuật toán trả:

\[
(t-1)+B.
\]

OPT thuê toàn bộ \(t\) ngày, nên tỷ số là:

\[
\frac{B+t-1}{t}
=1+\frac{B-1}{t}
\ge 1+\frac{B-1}{B}
=2-\frac1B.
\]

Nếu \(t>B\), chọn mùa kết thúc đúng ngày \(t\). Thuật toán đã thuê \(t-1\) ngày rồi mua, nên trả \(t-1+B\). OPT mua ngay với chi phí \(B\), và:

\[
\frac{t-1+B}{B}
>2-\frac1B.
\]

Vì vậy, với mọi thời điểm mua xác định, tồn tại một độ dài mùa khiến tỷ số ít nhất \(2-1/B\). Kết hợp với chiến lược ngưỡng ở phần trước:

\[
\boxed{\mathrm{CR}_{\mathrm{det}}^*=2-\frac1B.}
\]

Đây là tỷ số cạnh tranh tối ưu cho chiến lược xác định trong mô hình ski rental chuẩn với các giả định đã nêu.

## 8. Đánh đổi giữa chờ đợi và cam kết

Quyết định thuê hay mua có hai loại chi phí:

- **Chi phí chờ đợi:** tiếp tục thuê khiến chi phí tích lũy tăng từng ngày.
- **Chi phí cam kết:** mua sớm trả một khoản lớn ngay cả khi nhu cầu kết thúc sớm.

Ngưỡng \(B-1\) cân bằng hai phía. Trước ngưỡng, tiền thuê vẫn thấp hơn mức có thể chấp nhận so với mua ngay. Khi nhu cầu tiếp tục sau ngưỡng, mua trở thành lựa chọn hợp lý để ngăn chi phí thuê tăng thêm.

Có thể diễn giải bằng trạng thái:

    Chi phí thuê tích lũy < chi phí mua
                 |
                 v
          tiếp tục thuê
                 |
        nhu cầu còn tiếp tục?
             /         \
           không        có
            |           |
         kết thúc     đạt ngưỡng
                        |
                        v
                       mua

Đây là một quy tắc cam kết theo ngưỡng. Nó không dự đoán chính xác tương lai; nó giới hạn mức tổn thất có thể phát sinh trước khi chuyển sang cam kết.

## 9. Tổng quát hóa khi giá thuê và giá mua khác nhau

Giả sử thuê mỗi ngày tốn \(r>0\), mua tốn \(C>0\). Đặt:

\[
B=\frac{C}{r}.
\]

Nếu \(T\) là số ngày sử dụng, chi phí ngoại tuyến là:

\[
\mathrm{OPT}(T)=\min(rT,C).
\]

Chiến lược thuê đến gần ngưỡng \(C/r\), rồi mua nếu nhu cầu tiếp tục, có tỷ số cạnh tranh xấp xỉ 2 trong mô hình liên tục hoặc rời rạc tùy cách quy định thời điểm thanh toán. Với số ngày nguyên, cần dùng ngưỡng làm tròn phù hợp để không thuê vượt chi phí mua quá nhiều.

Ví dụ, nếu thuê 20 đơn vị mỗi ngày và mua giá 200, ngưỡng tương đương là 10 ngày. Nếu nhu cầu chỉ kéo dài 4 ngày, thuê có chi phí 80. Nếu nhu cầu vượt 10 ngày, mua sẽ tránh tiền thuê tiếp tục tăng.

Nếu có phí bảo trì sau khi mua, giá trị bán lại hoặc chi phí hủy hợp đồng, công thức OPT phải được điều chỉnh. Không thể dùng ngưỡng \(C/r\) mà bỏ qua các khoản chi phí này.

## 10. Biến thể có giá trị còn lại và chi phí vận hành

Trong thực tế, mua thiết bị có thể mang lại giá trị còn lại \(V\) sau khi nhu cầu kết thúc. Chi phí mua ròng khi đó có thể là:

\[
C_{\mathrm{net}}=C-V.
\]

Nếu giá trị còn lại phụ thuộc thời gian sử dụng, ta cần mô hình hóa \(V(T)\), và chi phí mua trở thành:

\[
C_{\mathrm{net}}(T)=C-V(T).
\]

Tương tự, thiết bị đã mua có thể phát sinh chi phí vận hành mỗi ngày \(m\). Khi đó chi phí mua trong \(T\) ngày là:

\[
C+mT,
\]

còn thuê là \(rT\). Điểm giao giữa hai phương án không còn đơn giản là \(C/r\); cần giải bất đẳng thức:

\[
C+mT\le rT.
\]

Nếu \(r\le m\), mua có thể không bao giờ rẻ hơn thuê chỉ xét chi phí vận hành và mua ban đầu. Nếu \(r>m\), ngưỡng hòa vốn là:

\[
T\ge\frac{C}{r-m}.
\]

Mô hình này minh họa cách mở rộng bài toán thuê hay mua sang quyết định đầu tư có chi phí vận hành định kỳ.

## 11. Chiến lược ngẫu nhiên

Một thuật toán có thể dùng ngẫu nhiên để chọn thời điểm mua thay vì luôn mua ở cùng một ngưỡng. Đối thủ không biết chính xác thời điểm mua, nên trong một số mô hình, tỷ số cạnh tranh kỳ vọng có thể tốt hơn chiến lược xác định.

Với mô hình ski rental liên tục, giá thuê theo thời gian và chi phí mua được chuẩn hóa, chiến lược ngẫu nhiên tối ưu có tỷ số cạnh tranh kỳ vọng:

\[
\frac{e}{e-1}\approx1{,}582.
\]

Đây là kết quả cho mô hình chuẩn với định nghĩa đối thủ và chi phí cụ thể; không nên áp dụng trực tiếp cho mọi biến thể rời rạc hoặc có giá trị còn lại.

Điểm cần phân biệt:

- Chiến lược xác định có bảo đảm theo từng chuỗi với tỷ số \(2-1/B\) trong mô hình rời rạc đã nêu.
- Chiến lược ngẫu nhiên thường được đánh giá bằng kỳ vọng theo lựa chọn ngẫu nhiên, và tỷ số còn phụ thuộc đối thủ là oblivious hay adaptive.
- Nếu đối thủ quan sát được các lựa chọn ngẫu nhiên trước khi chọn chuỗi, bảo đảm có thể khác.

Ngẫu nhiên hóa có thể giảm tỷ số kỳ vọng, nhưng không làm mất tính cần thiết của mô hình đối thủ.

## 12. Đối thủ oblivious và adaptive

Trong phân tích trực tuyến, đối thủ có thể được mô hình hóa theo hai cách:

- **Oblivious adversary:** chọn toàn bộ chuỗi yêu cầu trước khi biết các lựa chọn ngẫu nhiên của thuật toán.
- **Adaptive adversary:** chọn yêu cầu tiếp theo dựa trên trạng thái hoặc hành động đã quan sát của thuật toán.

Với thuật toán xác định, khác biệt này thường không ảnh hưởng vì hành động được suy ra từ tiền tố đầu vào. Với thuật toán ngẫu nhiên, khác biệt có thể quan trọng.

Một cận cạnh tranh kỳ vọng thường được phát biểu dưới dạng:

\[
\mathbb{E}_R[\mathrm{cost}_A(\sigma)]
\le c\,\mathrm{OPT}(\sigma)+\beta
\]

cho mọi chuỗi \(\sigma\) do đối thủ oblivious chọn trước. Nếu đối thủ adaptive, chuỗi có thể phụ thuộc vào các lựa chọn đã quan sát; cần chứng minh trong mô hình mạnh hơn đó.

Khi đọc một kết quả về thuật toán trực tuyến ngẫu nhiên, luôn kiểm tra đối thủ có được nhìn thấy ngẫu nhiên hay không và kỳ vọng được lấy theo nguồn nào.

## 13. Từ ski rental đến cam kết tài nguyên

Bài toán thuê hay mua xuất hiện trong nhiều hệ thống:

### Thuê máy chủ hay mua phần cứng

Một nhóm dự án có thể thuê máy chủ theo giờ hoặc mua máy chủ vật lý. Nếu dự án ngắn, thuê tiết kiệm chi phí đầu tư. Nếu dự án kéo dài, mua có thể rẻ hơn. Ngưỡng cần tính thêm vận hành, điện, khấu hao và giá trị còn lại.

### Gói dịch vụ theo lần dùng hay thuê bao

Một API có phí theo yêu cầu và một gói thuê bao cố định. Nếu số yêu cầu ít, trả theo lần dùng tốt hơn. Nếu vượt ngưỡng, gói cố định tiết kiệm hơn. Khi nhu cầu tương lai chưa biết, hệ thống có thể theo dõi chi phí tích lũy và chuyển gói khi đạt ngưỡng.

### Dự trữ dung lượng

Một dịch vụ có thể mua trước dung lượng hoặc trả phí on-demand. Cam kết sớm giảm đơn giá nhưng có rủi ro dư công suất. Chờ đợi giữ linh hoạt nhưng có thể phải trả giá cao khi nhu cầu tăng.

Các ví dụ này có thể được mô hình hóa bằng ski rental nếu chi phí và khả năng chuyển đổi phù hợp. Nếu có nhiều mức giá, cam kết từng phần hoặc chi phí hủy hợp đồng, cần một mô hình trực tuyến tổng quát hơn.

## 14. Dự báo tương lai và lời khuyên có điều kiện

Nếu hệ thống có dự báo về thời gian nhu cầu còn lại, có thể dùng dự báo để quyết định mua sớm hoặc tiếp tục thuê. Nhưng dự báo không phải bảo đảm. Sai số dự báo có thể làm thuật toán mua quá sớm hoặc chờ quá lâu.

Một chiến lược dựa trên dự báo nên xác định:

- Dự báo là một giá trị điểm hay một khoảng.
- Mức sai số tối đa hoặc xác suất dự báo sai.
- Hành động khi dự báo thay đổi.
- Chi phí của việc đảo quyết định hoặc hủy cam kết.
- Cận cạnh tranh còn giữ được khi dự báo sai trong giới hạn cho phép.

Nếu không có cận sai số, một đối thủ có thể làm dự báo sai đúng vào thời điểm quyết định. Khi đó, bảo đảm cạnh tranh dựa trên dự báo cần thêm hạng phạt theo sai số hoặc một cơ chế dự phòng.

Một quy tắc thực tế là dùng dự báo để điều chỉnh ngưỡng nhưng vẫn giữ giới hạn chi phí tối đa. Ví dụ, dự báo nhu cầu kéo dài có thể khiến hệ thống mua sớm hơn, nhưng vẫn cần giới hạn khoản cam kết so với chi phí thuê tích lũy.

## 15. Cận cạnh tranh không phải trung bình theo dữ liệu

Tỷ số cạnh tranh xét mọi chuỗi đầu vào hợp lệ theo mô hình đối thủ. Nó khác với thời gian trung bình hoặc chi phí trung bình trên một phân phối dữ liệu thực tế.

Một chiến lược có thể có tỷ số cạnh tranh tốt nhưng không phải rẻ nhất trên dữ liệu thường gặp. Ngược lại, chiến lược được tối ưu theo phân phối nhu cầu lịch sử có thể rất tốt trong vận hành nhưng có trường hợp xấu rất tệ.

| Cách đánh giá | Giả định | Câu hỏi |
|---|---|---|
| Tỷ số cạnh tranh | So sánh với OPT trên từng chuỗi hoặc mọi chuỗi | Tổn thất tương đối trong trường hợp bất lợi là bao nhiêu? |
| Chi phí kỳ vọng theo phân phối | Có phân phối xác suất của thời lượng nhu cầu | Chi phí trung bình trong môi trường dự kiến là bao nhiêu? |
| Trường hợp xấu nhất | Xét chuỗi bất lợi nhất | Chi phí tối đa có thể xảy ra là bao nhiêu? |
| Đánh giá thực nghiệm | Dùng dữ liệu đã quan sát | Hiệu năng thực tế trên tập kiểm thử ra sao? |

Các tiêu chí có thể được dùng đồng thời. Tỷ số cạnh tranh cho bảo đảm trước chuỗi bất lợi, còn phân phối thực nghiệm giúp chọn ngưỡng phù hợp hơn với môi trường thật.

## 16. Quy trình phân tích một bài toán thuê hay mua

Khi mô hình hóa quyết định chờ đợi hay cam kết, hãy thực hiện:

1. **Xác định chuỗi yêu cầu.** Nhu cầu kéo dài theo ngày, giờ, số truy vấn hay số lần sử dụng?
2. **Xác định chi phí thuê.** Chi phí biến đổi theo thời gian hay theo số đơn vị?
3. **Xác định chi phí cam kết.** Có phí mua ban đầu, chi phí vận hành, giá trị còn lại hoặc phí hủy không?
4. **Xác định thông tin trực tuyến.** Thuật toán biết điều gì tại thời điểm quyết định?
5. **Tính OPT ngoại tuyến.** Giải bài toán khi biết trước toàn bộ thời lượng hoặc chuỗi yêu cầu.
6. **Đề xuất ngưỡng.** Chọn thời điểm cam kết dựa trên chi phí đã tích lũy.
7. **Tính tỷ số cạnh tranh.** Chia chi phí thuật toán cho OPT ở các trường hợp kết thúc sớm và kéo dài.
8. **Tìm cận dưới.** Xây dựng các chuỗi có cùng tiền tố nhưng kết thúc ở thời điểm bất lợi cho quyết định.
9. **Xác định mô hình đối thủ.** Đối thủ oblivious hay adaptive; thuật toán xác định hay ngẫu nhiên?
10. **Kiểm tra biến thể thực tế.** Tính chi phí vận hành, giá trị còn lại, dự báo, khả năng hủy và nhiều mức cam kết.

## 17. Những lỗi thường gặp

**So sánh với một phương án ngoại tuyến không tối ưu.** OPT phải là chi phí nhỏ nhất khi biết trước toàn bộ chuỗi, không phải một chiến lược tham khảo tùy ý.

**Quên chi phí thuê trước khi mua.** Nếu mua sau \(t-1\) ngày thuê, tổng chi phí gồm cả tiền thuê đã trả và giá mua.

**Dùng sai thời điểm mua.** Mua đầu ngày \(B\) sau \(B-1\) lần thuê khác với mua sau khi đã trả đủ \(B\) ngày thuê. Sự khác biệt làm thay đổi hằng số trong tỷ số.

**Chỉ xét mùa dài.** Một chiến lược mua ngay có thể tốt khi nhu cầu dài nhưng rất tệ khi nhu cầu kết thúc sớm. Phải xét cả hai phía của ngưỡng.

**Cho rằng tỷ số cạnh tranh 2 nghĩa là chi phí luôn gấp đôi.** Đây là cận trên so với OPT; nhiều chuỗi có tỷ số bằng 1 hoặc thấp hơn cận.

**Nhầm tỷ số cạnh tranh với chi phí trung bình.** Tỷ số cạnh tranh xét chuỗi bất lợi, còn trung bình theo dữ liệu cần một phân phối xác suất.

**Bỏ qua quy ước của mô hình.** Giá thuê theo ngày nguyên, mua trước hay sau ngày sử dụng, giá trị bán lại và chi phí vận hành đều ảnh hưởng ngưỡng.

**Áp dụng kết quả ngẫu nhiên mà không nêu đối thủ.** Tỷ số kỳ vọng phụ thuộc đối thủ oblivious hay adaptive và mô hình thời gian liên tục hay rời rạc.

## 18. Bài tập tự kiểm tra

### Bài 1. Tính tỷ số của chiến lược ngưỡng

Giá mua là \(B=12\), giá thuê mỗi ngày là 1. Chiến lược thuê 11 ngày rồi mua nếu nhu cầu còn tiếp tục. Tính chi phí và tỷ số cạnh tranh khi mùa kéo dài 20 ngày.

**Gợi ý:** Thuật toán trả 11 tiền thuê cộng 12 tiền mua; OPT mua ngay với chi phí 12.

### Bài 2. Mùa ngắn

Với \(B=12\), mùa trượt kéo dài 7 ngày. Chiến lược thuê đến ngưỡng có mua không? So sánh chi phí của nó với OPT.

**Gợi ý:** Vì \(T<B\), thuật toán chỉ thuê và OPT cũng thuê toàn bộ.

### Bài 3. Cận dưới

Một chiến lược xác định quyết định mua vào ngày \(t\le B\). Hãy chọn thời lượng mùa khiến tỷ số của chiến lược ít nhất \(2-1/B\).

**Gợi ý:** Cho mùa kết thúc đúng ngày mua và so sánh với OPT thuê toàn bộ \(t\) ngày.

### Bài 4. Giá thuê và mua tổng quát

Thuê tốn \(r=15\) đơn vị mỗi ngày, mua tốn \(C=180\). Tìm ngưỡng hòa vốn khi bỏ qua chi phí vận hành và giá trị còn lại. Nếu mùa kéo dài 20 ngày, phương án ngoại tuyến nào tốt hơn?

**Gợi ý:** Tính \(C/r\), rồi so sánh \(rT\) với \(C\).

### Bài 5. Cam kết có chi phí vận hành

Mua thiết bị tốn \(C=500\), vận hành 5 đơn vị mỗi ngày; thuê tốn 20 đơn vị mỗi ngày. Hãy lập bất đẳng thức xác định thời lượng từ đó mua rẻ hơn thuê và giải ngưỡng.

**Gợi ý:** So sánh \(C+5T\) với \(20T\).

## 19. Kết luận

Bài toán thuê hay mua mô tả sự đánh đổi cơ bản của quyết định trực tuyến: thuê giữ linh hoạt nhưng tích lũy chi phí; mua tạo cam kết lớn nhưng có lợi nếu nhu cầu kéo dài. Khi không biết trước thời lượng, chiến lược thuê \(B-1\) ngày rồi mua nếu nhu cầu tiếp tục đạt tỷ số cạnh tranh \(2-1/B\), và đây là tỷ số tối ưu trong mô hình xác định chuẩn.

Phân tích cần xác định rõ chi phí, thời điểm quyết định, thông tin tương lai bị thiếu và phương án tối ưu ngoại tuyến. Khi mở rộng sang hệ thống thực, phải tính thêm chi phí vận hành, giá trị còn lại, nhiều mức cam kết, dự báo và mô hình đối thủ. Tỷ số cạnh tranh cho một bảo đảm trước chuỗi bất lợi, còn dữ liệu thực nghiệm và dự báo giúp điều chỉnh chính sách theo môi trường sử dụng.
