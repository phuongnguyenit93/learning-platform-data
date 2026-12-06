# Phương pháp đối thủ cho thuật toán trực tuyến xác định

*Chương: Phân tích trực tuyến*

Thuật toán trực tuyến (online algorithm) phải đưa ra quyết định khi dữ liệu đến từng phần, trong lúc chưa biết toàn bộ yêu cầu tương lai. Một thuật toán ngoại tuyến (offline algorithm) có thể biết trước toàn bộ chuỗi yêu cầu và chọn cách xử lý tốt nhất cho cả chuỗi. Vì vậy, để đánh giá thuật toán trực tuyến, ta thường so sánh chi phí của nó với chi phí tối ưu ngoại tuyến trên cùng một chuỗi đầu vào.

**Phương pháp đối thủ** (adversary method) xây dựng chuỗi yêu cầu bất lợi để chứng minh rằng thuật toán trực tuyến phải trả một chi phí nhất định. Với thuật toán xác định, đối thủ có thể quan sát trạng thái và quyết định hiện tại, rồi chọn yêu cầu tiếp theo nhằm làm thuật toán khó xử lý. Vì thuật toán không có ngẫu nhiên, quá trình này tạo ra một chuỗi cụ thể có thể được cố định trước sau khi mô phỏng thuật toán.

Một ví dụ kinh điển là bài toán thuê hay mua (ski rental). Thuê có chi phí theo ngày, mua có chi phí cố định, nhưng thuật toán không biết trước khi nào nhu cầu sẽ kết thúc. Chiến lược thuê đến khi tổng tiền thuê bằng giá mua rồi mới mua đạt competitive ratio 2; đối thủ cũng chứng minh không thuật toán xác định nào có thể có hệ số nhỏ hơn 2 trong mô hình chuẩn.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Phân tích đối thủ bổ sung một cách chứng minh cận dưới cho thuật toán trực tuyến khi phải ra quyết định trong điều kiện thiếu thông tin tương lai.

## 1. Thuật toán trực tuyến và ngoại tuyến

Một chuỗi yêu cầu được ký hiệu:

\[
\sigma=(r_1,r_2,\ldots,r_m).
\]

Thuật toán trực tuyến nhận các yêu cầu theo thứ tự. Khi xử lý \(r_i\), nó chỉ được dùng:

- Các yêu cầu \(r_1,\ldots,r_i\) đã xuất hiện.
- Trạng thái nội bộ được tạo từ những quyết định trước.
- Thông tin cố định của bài toán, chẳng hạn dung lượng bộ nhớ hoặc giá mua.

Nó không được dùng \(r_{i+1},\ldots,r_m\) nếu những yêu cầu đó chưa đến.

Thuật toán ngoại tuyến biết toàn bộ \(\sigma\) trước khi quyết định. Ký hiệu:

\[
\operatorname{OPT}(\sigma)
\]

là chi phí nhỏ nhất của một thuật toán ngoại tuyến hợp lệ trên chính chuỗi đó.

Khi so sánh online với OPT, hai thuật toán phải tuân theo cùng quy tắc khả thi, cùng trạng thái ban đầu và cùng mô hình chi phí. Khác biệt chính là OPT được biết trước tương lai.

## 2. Chi phí và competitive ratio

Với bài toán tối thiểu hóa, gọi:

- \(C_A(\sigma)\): chi phí thuật toán trực tuyến \(A\) trên chuỗi \(\sigma\).
- \(\operatorname{OPT}(\sigma)\): chi phí tối ưu ngoại tuyến trên cùng chuỗi.

Thuật toán \(A\) là \(\rho\)-competitive nếu tồn tại hằng số \(\beta\ge0\), không phụ thuộc chuỗi yêu cầu, sao cho:

\[
\boxed{
C_A(\sigma)\le
\rho\,\operatorname{OPT}(\sigma)+\beta
}
\]

với mọi chuỗi \(\sigma\) hợp lệ.

Trong đó:

- \(\rho\) là competitive ratio.
- \(\beta\) là hằng số cộng để xử lý chi phí khởi tạo hoặc các trường hợp nhỏ.
- Mục tiêu là tìm \(\rho\) càng nhỏ càng tốt.

Nếu \(\beta=0\), ta có một bảo đảm tỷ lệ nghiêm ngặt. Trong phân tích tiệm cận, hằng số cộng thường được chấp nhận vì nó không tăng theo độ dài chuỗi.

Với bài toán tối đa hóa, hướng bất đẳng thức được điều chỉnh. Một cách viết tương đương là yêu cầu giá trị của thuật toán online không thấp hơn \(1/\rho\) lần giá trị tối ưu, có thể kèm hằng số cộng/trừ phù hợp.

Competitive ratio là bảo đảm worst-case trên mọi chuỗi, không phải tỷ số trung bình trên một bộ dữ liệu thực nghiệm.

## 3. Đối thủ làm gì?

Đối thủ (adversary) là cách mô hình hóa việc chọn chuỗi yêu cầu bất lợi. Đối thủ không nhất thiết là một chương trình riêng; nó là công cụ trong chứng minh.

Một đối thủ thường:

1. Theo dõi trạng thái hiện tại của thuật toán online.
2. Xem các lựa chọn mà thuật toán đã thực hiện.
3. Chọn yêu cầu tiếp theo làm lộ ra điểm yếu của trạng thái đó.
4. Lặp lại cho đến khi thu được chuỗi có chi phí online lớn.
5. Phân tích một chiến lược offline biết trước toàn bộ chuỗi để chặn OPT từ trên.
6. So sánh chi phí online với OPT để suy ra cận dưới.

Đối thủ cần chọn yêu cầu hợp lệ theo bài toán. Không được dùng yêu cầu ngoài miền đầu vào hoặc thay đổi quá khứ sau khi thuật toán đã xử lý.

Để chứng minh lower bound, ta muốn tạo một chuỗi mà online buộc phải trả nhiều, trong khi OPT có một cách xử lý rẻ hơn đáng kể.

## 4. Vì sao đối thủ có thể thích nghi với thuật toán xác định?

Một đối thủ thích nghi (adaptive adversary) có thể chọn yêu cầu kế tiếp dựa trên trạng thái hiện tại hoặc quyết định vừa quan sát.

Ví dụ, đối thủ có thể:

- Yêu cầu một trang chưa nằm trong cache.
- Kéo dài nhu cầu thuê đúng lúc thuật toán quyết định mua.
- Gửi công việc tiếp theo vào máy đang có ít tài nguyên trống.

Với thuật toán xác định, nếu biết mã hoặc quy tắc quyết định của thuật toán, đối thủ có thể mô phỏng nó. Mỗi trạng thái đã xác định sẽ dẫn đến một yêu cầu kế tiếp đã xác định. Toàn bộ quá trình vì vậy tạo ra một chuỗi cụ thể:

\[
\sigma_A=(r_1,r_2,\ldots,r_m).
\]

Sau khi mô phỏng xong, chuỗi này có thể được xem như một đầu vào cố định để chứng minh rằng thuật toán \(A\) có chi phí cao trên ít nhất một chuỗi hợp lệ.

Điểm này đặc biệt hữu ích cho lower bound đối với mọi thuật toán xác định: ta không cần một chuỗi duy nhất đánh bại tất cả thuật toán; chỉ cần chỉ ra rằng với mỗi thuật toán xác định \(A\), tồn tại một chuỗi \(\sigma_A\) làm nó có tỷ lệ chi phí lớn.

## 5. Đối thủ thích nghi và đối thủ cố định

Hai cách mô tả thường gặp:

| Loại đối thủ | Cách chọn chuỗi |
|---|---|
| Adaptive adversary | Chọn yêu cầu tiếp theo dựa trên hành vi đã quan sát |
| Oblivious adversary | Cố định toàn bộ chuỗi trước khi thuật toán chạy |

Đối với thuật toán xác định, một chuỗi được tạo bằng đối thủ thích nghi có thể được mô phỏng trước vì mọi phản ứng của thuật toán đã xác định. Do đó, việc dùng đối thủ thích nghi trong chứng minh lower bound cho thuật toán xác định thường vẫn tạo ra một chuỗi cố định hợp lệ.

Đối với thuật toán ngẫu nhiên, khác biệt này quan trọng hơn: một đối thủ cố định không biết kết quả ngẫu nhiên trong lần chạy, trong khi đối thủ thích nghi có thể quan sát hành vi phát sinh. Hai mô hình có thể cho các competitive ratio khác nhau. Bài học này tập trung vào thuật toán xác định, nên không chuyển kết quả giữa hai mô hình mà không chứng minh.

## 6. Khuôn mẫu chứng minh bằng đối thủ

Một chứng minh lower bound thường có cấu trúc:

**Bước 1 — Cố định thuật toán.** Xét một thuật toán trực tuyến xác định \(A\) bất kỳ.

**Bước 2 — Mô tả đối thủ.** Quy định cách chọn yêu cầu tiếp theo từ trạng thái của \(A\).

**Bước 3 — Chứng minh tính hợp lệ.** Mọi yêu cầu được tạo ra đều thuộc miền đầu vào của bài toán.

**Bước 4 — Chặn chi phí online.** Chứng minh \(C_A(\sigma_A)\) ít nhất là một đại lượng \(L\).

**Bước 5 — Chặn OPT.** Đưa ra một chiến lược ngoại tuyến khả thi có chi phí không quá \(U\), từ đó:

\[
\operatorname{OPT}(\sigma_A)\le U.
\]

**Bước 6 — So sánh.** Suy ra:

\[
\frac{C_A(\sigma_A)}
{\operatorname{OPT}(\sigma_A)}
\ge\frac LU
\]

khi OPT dương.

**Bước 7 — Kết luận.** Vì \(A\) tùy ý, mọi thuật toán xác định đều có worst-case ratio ít nhất \(L/U\) trong mô hình đang xét.

Khi có hằng số cộng \(\beta\), cần chứng minh bất đẳng thức cho chuỗi đủ lớn hoặc lặp cấu trúc đối thủ để phần \(\beta\) không che mất hệ số tỷ lệ.

## 7. Ví dụ chính: bài toán thuê hay mua

Một người cần sử dụng một thiết bị trong một khoảng thời gian chưa biết trước. Có hai lựa chọn:

- Thuê với chi phí 1 cho mỗi đơn vị thời gian.
- Mua thiết bị với chi phí cố định \(B>0\), sau đó sử dụng miễn phí.

Gọi \(T\) là tổng thời gian nhu cầu tồn tại. \(T\) chỉ được biết khi nhu cầu kết thúc.

Thuật toán online phải quyết định khi nào mua. Nếu mua quá sớm, có thể đã trả tiền mua dù nhu cầu kết thúc ngay sau đó. Nếu mua quá muộn, có thể tốn nhiều tiền thuê.

Chi phí tối ưu ngoại tuyến biết trước \(T\):

\[
\boxed{\operatorname{OPT}(T)=\min\{T,B\}.}
\]

Nếu \(T\le B\), thuê toàn bộ rẻ hơn hoặc bằng mua. Nếu \(T>B\), mua ngay từ đầu tốn \(B\), rẻ hơn thuê toàn bộ.

## 8. Thuật toán xác định đạt competitive ratio 2

Xét chiến lược ngưỡng:

1. Thuê trong \(B\) đơn vị thời gian đầu.
2. Nếu nhu cầu kết thúc trước hoặc đúng thời điểm \(B\), không mua.
3. Nếu nhu cầu còn tiếp tục sau thời điểm \(B\), mua thiết bị.

Mã giả:

~~~text
ski_rental(B, demand):
    rented = 0
    while demand continues and rented < B:
        rent for one time unit
        rented = rented + 1

    if demand continues:
        buy the equipment
~~~

Phân tích theo hai trường hợp.

**Trường hợp 1: \(T\le B\).**

Thuật toán chỉ thuê:

\[
C_A(T)=T.
\]

OPT cũng thuê:

\[
\operatorname{OPT}(T)=T.
\]

Tỷ số bằng 1.

**Trường hợp 2: \(T>B\).**

Thuật toán trả \(B\) tiền thuê rồi \(B\) tiền mua:

\[
C_A(T)=B+B=2B.
\]

OPT mua ngay:

\[
\operatorname{OPT}(T)=B.
\]

Tỷ số:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac{2B}{B}=2.
\]

Do đó:

\[
\boxed{C_A(T)\le2\,\operatorname{OPT}(T)}
\]

cho mọi \(T\). Thuật toán là 2-competitive.

## 9. Đối thủ chứng minh cận dưới 2

Ta chứng minh không thuật toán xác định nào có thể đạt competitive ratio nhỏ hơn 2 trong mô hình ski rental liên tục chuẩn.

Xét một thuật toán xác định bất kỳ. Vì thuật toán không quan sát được thời điểm kết thúc trước khi nó xảy ra, quyết định mua của nó tương ứng với một ngưỡng thời gian \(\tau\): nếu nhu cầu vẫn còn tại thời điểm \(\tau\), nó mua. Nếu nó không bao giờ mua, ta xét riêng.

Đối thủ chọn nhu cầu kết thúc ngay sau thời điểm \(\tau\), tức:

\[
T=\tau+\varepsilon
\]

với \(\varepsilon>0\) rất nhỏ. Online đã thuê trong \(\tau\) đơn vị thời gian và trả thêm \(B\) để mua:

\[
C_A(T)=\tau+B.
\]

Xét hai trường hợp.

**Nếu \(\tau\le B\).**

Khi \(\varepsilon\) đủ nhỏ và \(\tau<B\), OPT vẫn chỉ thuê:

\[
\operatorname{OPT}(T)=\tau+\varepsilon.
\]

Tỷ số tiến đến:

\[
\lim_{\varepsilon\to0^+}
\frac{B+\tau}{\tau+\varepsilon}
=1+\frac B\tau
\ge2.
\]

Nếu \(\tau=B\), OPT mua với chi phí \(B\), còn online đã thuê \(B\) rồi mua thêm \(B\), nên tỷ số bằng 2.

**Nếu \(\tau>B\).**

OPT mua ngay với chi phí \(B\). Online đã thuê \(\tau\) rồi mua:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac{B+\tau}{B}
=1+\frac{\tau}{B}
>2.
\]

**Nếu thuật toán không bao giờ mua.**

Đối thủ chọn \(T>2B\). Online trả \(T\) tiền thuê, còn OPT mua với giá \(B\), nên:

\[
\frac{C_A(T)}{\operatorname{OPT}(T)}
=\frac TB>2.
\]

Trong mọi trường hợp, tồn tại một thời lượng nhu cầu khiến tỷ lệ chi phí của thuật toán ít nhất 2 (hoặc tiến tùy ý gần 2 trong trường hợp dùng \(\varepsilon\)). Vì thuật toán xác định được chọn tùy ý, ta có lower bound:

\[
\boxed{\rho_{\mathrm{det}}\ge2.}
\]

Kết hợp với thuật toán ngưỡng ở phần trước:

\[
\boxed{\rho_{\mathrm{det}}^*=2.}
\]

Đây là ví dụ trong đó thuật toán đạt cận dưới do đối thủ chứng minh, nên competitive ratio tối ưu của lớp thuật toán xác định được xác định chính xác.

## 10. Trực giác của đối thủ trong ski rental

Đối thủ khai thác sự thiếu thông tin về thời điểm kết thúc:

- Nếu thuật toán mua sớm, đối thủ kết thúc nhu cầu ngay sau khi mua. Thuê sẽ rẻ hơn cho chuỗi ngắn đó.
- Nếu thuật toán chờ lâu, đối thủ kéo dài nhu cầu. OPT đã biết trước sẽ mua từ đầu, còn online đã mất nhiều tiền thuê.

Không có một thời điểm mua xác định nào tránh được cả hai loại tình huống. Ngưỡng \(B\) cân bằng hai rủi ro và đạt tỷ lệ 2.

Đây là mẫu tư duy quan trọng của adversary method: tạo hai loại tương lai không thể phân biệt tại thời điểm quyết định, rồi chọn tương lai làm chi phí của quyết định hiện tại trở nên bất lợi.

## 11. Đối thủ và lower bound cho paging

Trong bài toán paging, cache chứa tối đa \(k\) trang. Một yêu cầu trang không có trong cache gây page fault và cần nạp trang vào.

Thuật toán online không biết trang nào sẽ được yêu cầu tiếp theo. Đối thủ có thể chọn trang chưa nằm trong cache để buộc thuật toán bị fault. Khi phân tích theo pha, đối thủ cố gắng tạo các nhóm yêu cầu khiến thuật toán online phải thay trang thường xuyên.

Với mô hình paging chuẩn, cache có \(k\) trang, thuật toán paging xác định có competitive ratio ít nhất \(k\) trong trường hợp tổng quát; các thuật toán marking đạt cận \(k\)-competitive. Kết quả này cần một chứng minh pha đầy đủ và các giả định chuẩn về cache, trang và chi phí fault.

Ví dụ paging cho thấy đối thủ có thể khai thác trạng thái lưu trữ của thuật toán. Ski rental khai thác thời điểm mua; paging khai thác nội dung cache. Cả hai đều dựa trên việc thuật toán phải quyết định trước khi biết yêu cầu tiếp theo.

## 12. Đối thủ không cần biết OPT thực hiện gì

Trong lower bound, đối thủ thường chỉ cần:

1. Tạo chuỗi khiến online trả chi phí lớn.
2. Chỉ ra một chiến lược offline khả thi có chi phí nhỏ.

Ta không nhất thiết phải mô tả đầy đủ lịch tối ưu của OPT. Nếu tìm được một chiến lược offline có chi phí \(U\), thì:

\[
\operatorname{OPT}(\sigma)\le U.
\]

Khi online có chi phí ít nhất \(L\), ta suy ra:

\[
\frac{C_A(\sigma)}{\operatorname{OPT}(\sigma)}
\ge\frac LU.
\]

Điều này rất hữu ích vì việc tính chính xác OPT thường khó. Một cận trên cho OPT là đủ để chứng minh tỷ lệ online không nhỏ hơn một giá trị.

## 13. Phương pháp đối thủ cho cận trên

Đối thủ thường được giới thiệu để chứng minh lower bound, nhưng phân tích competitive ratio của một thuật toán cụ thể còn cần cận trên:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta.
\]

Ta phải chứng minh bất đẳng thức này với mọi chuỗi hợp lệ, không chỉ chuỗi do một đối thủ cụ thể tạo ra.

Một số kỹ thuật thường dùng:

- **Potential method:** định nghĩa thế năng \(\Phi\) để phân bổ chi phí hiện tại và chi phí tương lai.
- **Charging argument:** gán chi phí của online cho một số thao tác hoặc đơn vị chi phí của OPT.
- **Phân tích theo pha:** chia chuỗi thành các đoạn có cấu trúc và so sánh số lần online/OPT trả phí trong mỗi đoạn.
- **Invariant:** duy trì một quan hệ giữa trạng thái online và trạng thái tham chiếu.

Trong ski rental, có thể chứng minh trực tiếp bằng cách chia \(T\le B\) và \(T>B\). Với bài toán phức tạp hơn, potential hoặc charging thường cho cận trên gọn hơn.

## 14. Additive constant và chuỗi ngắn

Định nghĩa competitive ratio thường cho phép:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta.
\]

Hằng số \(\beta\) có thể hấp thụ:

- Chi phí khởi tạo cache.
- Một số page fault ban đầu.
- Chi phí thiết lập cấu trúc dữ liệu.
- Sai lệch cố định ở các chuỗi rất ngắn.

Không được để \(\beta\) phụ thuộc độ dài chuỗi hoặc giá trị đầu vào không bị chặn; nếu vậy nó không còn là hằng số cộng theo định nghĩa.

Khi chứng minh lower bound tiệm cận, có thể lặp cấu trúc đối thủ nhiều lần để chi phí tỷ lệ tăng theo số lần lặp, trong khi một hằng số cộng cố định trở nên không đáng kể.

## 15. Tính đúng đắn của chuỗi đối thủ

Một chứng minh đối thủ phải kiểm tra:

1. Mỗi yêu cầu được tạo ra có hợp lệ không?
2. Thuật toán online có thật sự chưa biết yêu cầu tương lai tại thời điểm quyết định không?
3. Đối thủ có dùng thông tin mà mô hình không cho phép quan sát không?
4. Chuỗi cuối cùng có được xác định hoàn toàn không?
5. Chi phí online được đếm đúng theo quy tắc bài toán không?
6. Chiến lược offline so sánh có khả thi trên đúng chuỗi đó không?
7. Hằng số cộng có được xử lý đúng không?

Nếu đối thủ chọn một yêu cầu dựa trên trạng thái online, cần giải thích vì sao điều đó hợp lệ với loại đối thủ đã tuyên bố. Với thuật toán xác định, ta có thể mô phỏng để thu được chuỗi cố định; với thuật toán ngẫu nhiên, lập luận này cần xem xét lại.

## 16. Đối thủ mạnh đến đâu?

Một lower bound phụ thuộc mô hình đối thủ:

- Đối thủ chỉ biết trạng thái ban đầu có thể yếu hơn đối thủ được quan sát mọi quyết định.
- Đối thủ biết toàn bộ trạng thái nội bộ có thể mạnh hơn đối thủ chỉ nhìn hành động bên ngoài.
- Đối thủ được phép dừng chuỗi ở bất kỳ thời điểm nào có thể khai thác quyết định mua hoặc thay trang.
- Đối thủ bị giới hạn độ dài chuỗi hoặc phân phối yêu cầu có thể không đạt cùng cận.

Khi nêu kết quả, phải nói rõ đối thủ được quan sát thông tin nào và được chọn yêu cầu theo quy tắc nào. Một cận dưới trong mô hình đối thủ mạnh không tự động áp dụng cho một môi trường có giả định yếu hơn hoặc phân phối đầu vào cố định.

## 17. Online xác định và online ngẫu nhiên

Thuật toán xác định luôn đưa ra cùng quyết định khi nhận cùng lịch sử yêu cầu. Thuật toán ngẫu nhiên còn dùng các lựa chọn ngẫu nhiên.

Đối với thuật toán xác định:

- Đối thủ có thể mô phỏng hành vi và xây chuỗi bất lợi cụ thể.
- Competitive ratio thường là worst-case trên chuỗi.

Đối với thuật toán ngẫu nhiên, cần nêu:

- Chi phí kỳ vọng hay bảo đảm xác suất cao.
- Đối thủ oblivious hay adaptive.
- Đối thủ có quan sát kết quả ngẫu nhiên hay không.

Không thể áp dụng trực tiếp một lower bound cho thuật toán xác định lên thuật toán ngẫu nhiên mà không kiểm tra mô hình. Một thuật toán ngẫu nhiên có thể tránh được chuỗi bất lợi được chọn thích nghi với một quyết định xác định, tùy bài toán và mô hình đối thủ.

## 18. Khi nào phương pháp đối thủ hữu ích?

Phương pháp này đặc biệt hữu ích khi:

- Đầu vào đến theo thời gian và quyết định không thể hoàn tác.
- Thuật toán phải chọn tài nguyên trước khi biết nhu cầu tiếp theo.
- Cache hoặc bộ nhớ có dung lượng giới hạn.
- Công việc phải được gán máy trước khi biết toàn bộ tải.
- Chi phí mua/thuê hoặc bật/tắt tài nguyên có đánh đổi theo thời gian.
- Muốn chứng minh không có thuật toán xác định nào đạt competitive ratio tốt hơn.

Các bài toán thường gặp gồm ski rental, paging/caching, online scheduling, online matching, list update và các hệ thống phục vụ yêu cầu tuần tự.

## 19. Giới hạn của phương pháp

Adversary method không tự động cho ta thuật toán tốt. Nó thường chứng minh một giới hạn mà mọi thuật toán trong một lớp phải chịu.

Một lower bound có thể chưa chặt:

- Đối thủ có thể chưa khai thác hết thông tin.
- Cận trên cho OPT có thể quá lỏng.
- Chuỗi đối thủ có thể chỉ chứng minh một hệ số nhỏ hơn giá trị tối ưu thực.
- Mô hình có thể bỏ qua phân phối đầu vào hoặc thông tin dự báo có sẵn.

Nếu upper bound của một thuật toán là \(\rho\) và lower bound cho mọi thuật toán là \(\lambda\), ta chỉ biết:

\[
\lambda\le\rho_{\mathrm{opt}}\le\rho.
\]

Chỉ khi hai cận trùng nhau mới xác định được competitive ratio tối ưu trong mô hình đó.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| So sánh online với một chiến lược offline tùy ý rồi gọi nó là OPT | Chiến lược đó có thể không tối ưu | Dùng \(\operatorname{OPT}\) hoặc chứng minh cận trên hợp lệ cho OPT |
| Cho đối thủ sửa yêu cầu đã xử lý | Vi phạm mô hình chuỗi trực tuyến | Chỉ chọn yêu cầu tương lai |
| Không nêu loại đối thủ | Cận có thể phụ thuộc adaptive/oblivious | Công bố quyền quan sát và thời điểm chọn |
| Chỉ làm online tốn kém mà không chặn OPT | Chưa có tỷ lệ cạnh tranh | Xây dựng chiến lược offline khả thi làm mốc |
| Dùng một chuỗi cho một thuật toán để kết luận cho mọi thuật toán | Chuỗi đó có thể không đánh bại thuật toán khác | Cố định thuật toán bất kỳ rồi xây chuỗi tương ứng |
| Bỏ hằng số cộng | Chuỗi ngắn có thể làm bất đẳng thức sai | Dùng \(\beta\) hoặc xử lý riêng trường hợp nhỏ |
| Coi lower bound là upper bound | Chứng minh không thể tốt hơn không chỉ ra thuật toán đạt cận | Cần thêm thuật toán và phân tích cận trên |
| Áp dụng lập luận xác định cho thuật toán ngẫu nhiên | Hành vi ngẫu nhiên thay đổi chuỗi đối thủ hợp lệ | Nêu mô hình đối thủ và loại bảo đảm |
| Nhầm chi phí tổng với chi phí trên mỗi yêu cầu | Có thể làm sai competitive ratio | Định nghĩa rõ cost function và phạm vi chuỗi |
| Bỏ trạng thái ban đầu | Online và OPT có thể chịu chi phí khởi tạo khác nhau | Dùng cùng trạng thái ban đầu hoặc tính phí riêng |

## 21. Quy trình chứng minh bằng phương pháp đối thủ

Khi cần chứng minh lower bound cho một thuật toán trực tuyến xác định:

1. **Mô tả bài toán.** Xác định chuỗi yêu cầu, quyết định online và hàm chi phí.
2. **Định nghĩa OPT.** Nêu chính xác quyền biết trước tương lai và các ràng buộc giống online.
3. **Cố định thuật toán xác định \(A\).** Không giả định một chiến lược riêng nếu mục tiêu là lower bound cho mọi thuật toán.
4. **Chọn mô hình đối thủ.** Nêu đối thủ được quan sát trạng thái hay quyết định nào.
5. **Xây quy tắc phát yêu cầu.** Dùng invariant hoặc lựa chọn làm online tốn chi phí.
6. **Chứng minh chuỗi hợp lệ.** Không sửa quá khứ hoặc dùng thông tin ngoài mô hình.
7. **Chặn chi phí online từ dưới.** Tìm \(L\) sao cho \(C_A(\sigma)\ge L\).
8. **Chặn OPT từ trên.** Chỉ ra chiến lược offline có chi phí \(U\).
9. **So sánh.** Suy ra tỷ lệ ít nhất \(L/U\), có xử lý hằng số cộng nếu cần.
10. **Khái quát.** Vì \(A\) tùy ý, kết luận cho toàn bộ lớp thuật toán xác định.
11. **Tìm thuật toán đạt cận.** Nếu muốn chứng minh tối ưu, xây thuật toán có competitive ratio không lớn hơn lower bound.
12. **Công bố giả định.** Nêu rõ miền đầu vào, trạng thái ban đầu, loại đối thủ và mô hình chi phí.

## 22. Bài tập tự kiểm tra

### Bài 1

Một thuật toán online xử lý yêu cầu theo thứ tự nhưng không biết các yêu cầu tương lai. OPT khác nó ở điểm nào?

**Đáp án:** OPT biết trước toàn bộ chuỗi yêu cầu nhưng vẫn phải tuân theo cùng ràng buộc khả thi và trạng thái ban đầu.

### Bài 2

Với bài toán tối thiểu hóa, định nghĩa \(\rho\)-competitive có dạng nào?

**Đáp án:**

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta
\]

cho mọi chuỗi hợp lệ, với \(\beta\) là hằng số không phụ thuộc chuỗi.

### Bài 3

Trong ski rental, thuật toán thuê \(B\) đơn vị thời gian rồi mua nếu nhu cầu còn tiếp tục. Competitive ratio là bao nhiêu?

**Đáp án:** 2. Nếu \(T\le B\), online bằng OPT; nếu \(T>B\), online trả \(2B\), OPT trả \(B\).

### Bài 4

Vì sao đối thủ chọn thời lượng kết thúc ngay sau ngưỡng mua của thuật toán ski rental?

**Đáp án:** Nếu thuật toán mua sớm, nhu cầu ngắn khiến tiền mua bị lãng phí; nếu mua muộn, nhu cầu kéo dài khiến tiền thuê đã trả cộng với tiền mua vượt đáng kể OPT.

### Bài 5

Với thuật toán xác định, vì sao một chuỗi được tạo thích nghi vẫn có thể dùng làm đầu vào cố định trong lower bound?

**Đáp án:** Mô phỏng thuật toán xác định làm mọi phản ứng và yêu cầu đối thủ chọn trở nên xác định. Sau mô phỏng, ta thu được một chuỗi cụ thể.

### Bài 6

Chứng minh online tốn ít nhất \(L\) và chỉ ra một chiến lược offline tốn không quá \(U\). Suy ra cận tỷ lệ nào?

**Đáp án:** Vì \(\operatorname{OPT}\le U\), nên \(C_A/\operatorname{OPT}\ge L/U\) khi các chi phí dương.

### Bài 7

Nếu tìm được thuật toán \(\rho\)-competitive và lower bound \(\lambda\) cho mọi thuật toán xác định, khi nào biết được tỷ lệ tối ưu?

**Đáp án:** Khi \(\lambda=\rho\), hai cận khớp nhau và xác định competitive ratio tối ưu trong mô hình đã nêu.

## 23. Kết luận

Phương pháp đối thủ chứng minh giới hạn của thuật toán trực tuyến bằng cách xây dựng chuỗi yêu cầu bất lợi. Với bài toán tối thiểu hóa, ta so sánh chi phí online với OPT trên cùng chuỗi và thường chứng minh:

\[
C_A(\sigma)\le\rho\,\operatorname{OPT}(\sigma)+\beta
\]

cho cận trên, hoặc tạo một chuỗi khiến tỷ lệ chi phí ít nhất đạt một giá trị xác định cho cận dưới. Với thuật toán xác định, đối thủ có thể mô phỏng các quyết định để tạo chuỗi cụ thể; khi đó lower bound áp dụng cho từng thuật toán được cố định.

Ski rental minh họa đầy đủ cách cân bằng hai tương lai bất lợi: mua sau \(B\) đơn vị thuê đạt tỷ lệ 2, còn đối thủ dừng nhu cầu ngay sau ngưỡng mua để chứng minh không thuật toán xác định nào tốt hơn trong mô hình chuẩn. Một chứng minh đúng phải nêu rõ quyền của đối thủ, tính hợp lệ của chuỗi, chi phí online, chiến lược offline dùng để chặn OPT và cách xử lý hằng số cộng. Khi upper bound của thuật toán khớp lower bound của đối thủ, ta có competitive ratio tối ưu cho lớp thuật toán và mô hình đang xét.
