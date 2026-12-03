# Thuật toán ngẫu nhiên với đối thủ không thích nghi hoặc có thích nghi

Thuật toán trực tuyến (online algorithm) phải xử lý yêu cầu theo thứ tự chúng xuất hiện. Khi quyết định cho yêu cầu hiện tại, thuật toán chưa biết toàn bộ các yêu cầu trong tương lai. Một thuật toán có thể dùng ngẫu nhiên để chọn hành động, chẳng hạn chọn trang cần đẩy khỏi bộ nhớ đệm hoặc chọn máy chủ để phục vụ.

Để đánh giá thuật toán trực tuyến ngẫu nhiên, cần xác định **đối thủ (adversary)** được phép biết và làm gì. Hai mô hình cơ bản là:

- **Đối thủ không thích nghi (oblivious adversary):** chọn toàn bộ chuỗi yêu cầu trước khi biết các kết quả ngẫu nhiên cụ thể của thuật toán.
- **Đối thủ có thích nghi (adaptive adversary):** chọn yêu cầu tiếp theo dựa trên lịch sử đã quan sát, bao gồm các yêu cầu trước và hành động mà thuật toán đã công khai.

Khác biệt này quyết định nguồn ngẫu nhiên có thể giúp thuật toán chống lại đối thủ đến mức nào. Với đối thủ không thích nghi, chuỗi đầu vào cố định và ta lấy kỳ vọng theo ngẫu nhiên nội bộ của thuật toán. Với đối thủ có thích nghi, chuỗi đầu vào có thể phụ thuộc vào các hành động ngẫu nhiên đã lộ, nên phải phân tích cả cách đối thủ phản ứng.

## 1. Thuật toán trực tuyến là gì?

Một thuật toán trực tuyến nhận một chuỗi yêu cầu:

\[
\sigma=(r_1,r_2,\ldots,r_m)
\]

theo thời gian. Khi xử lý yêu cầu \(r_t\), thuật toán biết các yêu cầu đã xuất hiện và trạng thái hiện tại, nhưng chưa biết \(r_{t+1},\ldots,r_m\).

Mỗi yêu cầu có thể buộc thuật toán đưa ra một quyết định ngay lập tức. Quyết định có thể không đảo ngược được hoặc việc thay đổi sau đó phải trả thêm chi phí.

Ví dụ:

- Bộ nhớ đệm (cache) phải quyết định trang nào bị đẩy ra khi có yêu cầu mới.
- Bộ lập lịch phải gán công việc đến máy hoặc lõi xử lý.
- Thuê hay mua thiết bị phải quyết định tiếp tục thuê hay mua ngay.
- Bộ định tuyến phải chọn đường đi khi lưu lượng thay đổi.
- Hệ thống phân bổ tài nguyên phải cấp tài nguyên trước khi biết đầy đủ nhu cầu tương lai.

Vì không biết tương lai, thuật toán trực tuyến thường được đánh giá bằng phân tích cạnh tranh thay vì chỉ so sánh với một lời giải tối ưu biết trước đầu vào.

## 2. Phân tích cạnh tranh và đối thủ

Với bài toán tối thiểu hóa chi phí, gọi:

- \(A(\sigma)\) là chi phí thuật toán trực tuyến trên chuỗi yêu cầu \(\sigma\).
- \(\operatorname{OPT}(\sigma)\) là chi phí của lời giải tối ưu ngoại tuyến, biết toàn bộ chuỗi \(\sigma\) trước khi quyết định.

Một thuật toán xác định là \(c\)-competitive nếu tồn tại hằng số cộng \(\alpha\) sao cho với mọi chuỗi hợp lệ:

\[
A(\sigma)\le c\operatorname{OPT}(\sigma)+\alpha.
\]

Hằng số \(c\) là hệ số cạnh tranh; \(\alpha\) xử lý các chi phí khởi tạo hoặc trường hợp nhỏ. Khi độ dài chuỗi tăng, phần \(\alpha\) thường không chi phối bậc tăng trưởng.

Đối thủ tạo ra chuỗi yêu cầu khó cho thuật toán. Mô hình đối thủ phải được nêu rõ vì một đối thủ được phép phản ứng với hành động của thuật toán có thể mạnh hơn đối thủ phải chọn đầu vào từ trước.

## 3. Đối thủ không thích nghi (oblivious adversary)

Đối thủ không thích nghi chọn toàn bộ chuỗi \(\sigma\) trước khi các kết quả ngẫu nhiên của thuật toán được sinh ra. Đối thủ có thể biết:

- Thuật toán và mã nguồn.
- Phân phối ngẫu nhiên mà thuật toán sử dụng.
- Tham số và trạng thái ban đầu công khai.
- Những bảo đảm mà thuật toán tuyên bố.

Nhưng đối thủ không biết kết quả cụ thể của các phép tung đồng xu, seed bí mật hoặc lựa chọn ngẫu nhiên trong lần chạy đang xét khi quyết định chuỗi đầu vào.

Vì chuỗi \(\sigma\) được cố định độc lập với ngẫu nhiên nội bộ \(R\), chi phí \(A(\sigma;R)\) là biến ngẫu nhiên còn \(\operatorname{OPT}(\sigma)\) là một giá trị cố định.

Một bảo đảm cạnh tranh kỳ vọng có dạng:

\[
\boxed{
\mathbb{E}_{R}[A(\sigma;R)]
\le
c\operatorname{OPT}(\sigma)+\alpha
\quad\text{với mọi }\sigma\text{ cố định}.
}
\]

Kỳ vọng ở đây chỉ lấy theo các lựa chọn ngẫu nhiên của thuật toán. Phát biểu phải đúng cho từng chuỗi đầu vào cố định, không chỉ đúng trung bình trên một phân phối đầu vào thuận lợi.

Đối thủ không thích nghi không có nghĩa là đối thủ yếu hoặc không biết thuật toán. Nó có thể chọn chuỗi rất xấu sau khi nghiên cứu thuật toán, miễn là chuỗi đó không phụ thuộc vào kết quả ngẫu nhiên cụ thể của lần chạy.

## 4. Đối thủ có thích nghi (adaptive adversary)

Đối thủ có thích nghi chọn yêu cầu tiếp theo dựa trên lịch sử đã quan sát. Gọi:

\[
H_{t-1}=(r_1,a_1,\ldots,r_{t-1},a_{t-1})
\]

là lịch sử gồm các yêu cầu và hành động đã công khai trước bước \(t\). Đối thủ có thể chọn:

\[
r_t=\mathcal{A}_{adv}(H_{t-1}).
\]

Ở đây, \(\mathcal{A}_{adv}\) là chiến lược của đối thủ. Vì hành động \(a_i\) có thể phụ thuộc vào ngẫu nhiên của thuật toán, chuỗi yêu cầu cuối cùng cũng có thể phụ thuộc gián tiếp vào các kết quả ngẫu nhiên đó.

Đối thủ thích nghi không nhất thiết nhìn thấy seed hoặc trạng thái nội bộ của bộ sinh số ngẫu nhiên. Trong mô hình thường dùng, nó chỉ quan sát những gì thuật toán để lộ qua hành động và trạng thái công khai, rồi chọn yêu cầu tiếp theo.

Một mô hình còn mạnh hơn cho phép đối thủ biết trước cả các bit ngẫu nhiên tương lai của thuật toán. Đây thường được gọi là đối thủ nhìn trước hoặc đối thủ biết trước ngẫu nhiên (clairvoyant adversary). Không nên gộp mô hình này với đối thủ thích nghi chỉ quan sát lịch sử; cần nêu rõ quyền quan sát trong từng bài toán.

## 5. So sánh hai mô hình

| Thuộc tính | Oblivious | Adaptive |
|---|---|---|
| Chọn toàn bộ chuỗi trước khi chạy | Có | Không bắt buộc |
| Phụ thuộc vào hành động đã công khai | Không | Có |
| Biết thuật toán | Có thể biết | Có thể biết |
| Biết phân phối ngẫu nhiên | Có thể biết | Có thể biết |
| Biết kết quả ngẫu nhiên tương lai | Không | Không nhất thiết |
| Chuỗi đầu vào có thể tương quan với hành động ngẫu nhiên đã lộ | Không | Có |
| Phân tích thường dùng | Kỳ vọng trên chuỗi cố định | Kỳ vọng trên cả quá trình tương tác |

Điểm phân biệt chính không phải đối thủ có thông minh hay không. Đó là liệu đối thủ có thể quan sát kết quả ngẫu nhiên đã thể hiện trong hành động của thuật toán rồi dùng thông tin ấy để chọn yêu cầu tiếp theo hay không.

## 6. Ví dụ trực quan: chuẩn bị một trong hai máy chủ

Xét một bài toán trực tuyến đơn giản có hai máy chủ A và B.

Trước khi biết yêu cầu, thuật toán phải chuẩn bị một máy chủ và trả chi phí 1. Sau đó một yêu cầu đến một trong hai máy chủ:

- Nếu yêu cầu đến máy đã chuẩn bị, chi phí phục vụ thêm bằng 0.
- Nếu yêu cầu đến máy còn lại, thuật toán trả thêm chi phí 1.

Lời giải ngoại tuyến biết yêu cầu trước, nên chuẩn bị đúng máy cần dùng và có chi phí 1.

Thuật toán ngẫu nhiên chọn A hoặc B với xác suất bằng nhau.

**Trường hợp đối thủ không thích nghi:** đối thủ chọn trước yêu cầu đến A. Thuật toán chọn đúng máy với xác suất \(1/2\), và chọn sai với xác suất \(1/2\). Chi phí kỳ vọng:

\[
\mathbb{E}[A]
=
\frac12\cdot1+\frac12\cdot2
=
1.5.
\]

Vì \(\operatorname{OPT}=1\), tỷ số chi phí kỳ vọng là 1,5.

**Trường hợp đối thủ có thích nghi:** đối thủ đợi thuật toán công khai máy đã chuẩn bị. Nếu thuật toán chuẩn bị A, đối thủ yêu cầu B; nếu thuật toán chuẩn bị B, đối thủ yêu cầu A. Thuật toán luôn phải trả chi phí 2, trong khi lời giải ngoại tuyến vẫn chỉ tốn 1:

\[
A=2,
\qquad
\operatorname{OPT}=1.
\]

Trong trò chơi minh họa này, ngẫu nhiên giúp giảm chi phí kỳ vọng trước đối thủ không thích nghi, nhưng lợi ích đó biến mất khi đối thủ có thể phản ứng với hành động đã công khai.

Đây là ví dụ mô hình hóa nhỏ để thấy vai trò của thông tin đối thủ. Nó không phải một kết quả cạnh tranh tổng quát cho mọi bài toán trực tuyến.

## 7. Tính kỳ vọng phải gắn với đúng mô hình đối thủ

Với đối thủ không thích nghi, chuỗi \(\sigma\) đã cố định. Ta phân tích:

\[
\mathbb{E}_{R}[A(\sigma;R)].
\]

Với đối thủ thích nghi, chuỗi sinh ra có thể là biến ngẫu nhiên \(\Sigma_R\), vì các yêu cầu sau phụ thuộc vào hành động trước đó. Khi đó chi phí và chuỗi đầu vào có thể tương quan:

\[
A(\Sigma_R;R),
\qquad
\operatorname{OPT}(\Sigma_R).
\]

Một cách phát biểu bảo đảm kỳ vọng là:

\[
\mathbb{E}_{R}[A(\Sigma_R;R)]
\le
c\,\mathbb{E}_{R}[\operatorname{OPT}(\Sigma_R)]
+\alpha.
\]

Một số tài liệu hoặc bài toán sử dụng quy ước khác, chẳng hạn kỳ vọng của tỷ số hoặc benchmark ngoại tuyến có điều kiện. Vì vậy, khi đọc một định lý cho đối thủ thích nghi, cần kiểm tra chính xác kỳ vọng được lấy trên biến nào và benchmark được định nghĩa ra sao.

Điều quan trọng là không thể coi chuỗi thích nghi như một chuỗi cố định độc lập với \(R\) nếu đối thủ đã sử dụng các hành động ngẫu nhiên quan sát được để tạo chuỗi.

## 8. Vì sao chứng minh cho oblivious có thể không dùng được cho adaptive?

Một chứng minh chống đối thủ không thích nghi thường bắt đầu bằng cách cố định chuỗi đầu vào \(\sigma\), sau đó lấy kỳ vọng theo các bit ngẫu nhiên của thuật toán.

Nếu đối thủ thích nghi, chuỗi tiếp theo có thể được chọn sau khi quan sát hành động trước. Khi đó việc cố định trước toàn bộ \(\sigma\) sẽ loại bỏ chính sự phụ thuộc mà đối thủ được phép khai thác.

Ví dụ, giả sử một thuật toán ngẫu nhiên chọn một trang để giữ trong cache. Với chuỗi cố định, phân phối của trang được giữ có thể bảo đảm một xác suất hit nhất định. Nhưng một đối thủ quan sát trang nào vừa bị đẩy ra có thể yêu cầu chính trang đó ở bước kế tiếp. Phân phối yêu cầu lúc này phụ thuộc vào quyết định ngẫu nhiên vừa được công khai.

Để chứng minh bảo đảm trước đối thủ thích nghi, thường cần lập luận có điều kiện theo lịch sử, bất biến trạng thái hoặc một đại lượng thế năng phù hợp. Không thể chỉ lấy chứng minh cho chuỗi cố định rồi bỏ qua việc đối thủ chọn yêu cầu dựa trên hành động.

## 9. Đối thủ thích nghi có thể quan sát những gì?

Một mô hình chính xác cần nêu rõ giao diện quan sát của đối thủ.

Có thể chia thông tin thành ba mức:

1. **Quan sát đầu ra công khai:** đối thủ thấy yêu cầu đã gửi, quyết định đã công khai, trạng thái cache hoặc máy chủ được chọn.
2. **Quan sát trạng thái nội bộ một phần:** đối thủ thấy thêm một số thông tin về trạng thái thuật toán, nhưng không biết toàn bộ seed hay các bit ngẫu nhiên chưa dùng.
3. **Biết trước ngẫu nhiên tương lai:** đối thủ biết các lựa chọn ngẫu nhiên trước khi thuật toán sử dụng chúng.

Mức thứ nhất là mô hình adaptive dựa trên lịch sử thường dùng trong phân tích trực tuyến. Mức thứ ba mạnh hơn đáng kể và có thể làm mất hoàn toàn lợi ích của việc giấu ngẫu nhiên.

Nếu một hệ thống triển khai công khai trạng thái hoặc để lộ quyết định ngẫu nhiên qua API, giả định “đối thủ không biết random bits” cần được xem xét cẩn thận. Phân tích lý thuyết phải khớp với thông tin thực tế mà người dùng hoặc đối thủ có thể quan sát.

## 10. Randomness có thể giúp gì trước oblivious adversary?

Khi đầu vào được cố định độc lập với các lựa chọn ngẫu nhiên, thuật toán có thể dùng ngẫu nhiên để tránh bị mắc kẹt trong một hành vi xấu có cấu trúc cố định.

Một số lợi ích thường gặp:

- Tránh luôn chọn cùng một phần tử hoặc cùng một hướng xử lý.
- Phân tán tải giữa các máy chủ hoặc nhóm tài nguyên.
- Giảm khả năng đầu vào cố định liên tục kích hoạt cùng một nhánh xấu.
- Tạo xác suất thành công cao trong các thuật toán lấy mẫu.
- Cải thiện hệ số cạnh tranh kỳ vọng so với thuật toán xác định trong một số bài toán.

Ngẫu nhiên không tự động tạo ra bảo đảm tốt. Cần chứng minh kỳ vọng hoặc xác suất thành công trên mọi chuỗi cố định mà đối thủ có thể chọn.

Nếu chỉ thử nhiều đầu vào ngẫu nhiên rồi quan sát hiệu năng tốt, đó là đánh giá thực nghiệm theo phân phối thử nghiệm, chưa phải chứng minh chống mọi chuỗi của đối thủ không thích nghi.

## 11. Đối thủ thích nghi làm thay đổi mục tiêu thiết kế

Trước đối thủ thích nghi, thuật toán cần cân nhắc thông tin mà hành động của mình để lộ. Một lựa chọn ngẫu nhiên có thể hữu ích nếu được giữ bí mật đủ lâu; nếu nó được công khai ngay, đối thủ có thể phản ứng.

Một số hướng thiết kế:

- **Ẩn trạng thái ngẫu nhiên:** không công khai seed hoặc trạng thái PRNG.
- **Trì hoãn tiết lộ:** gom nhiều quyết định thành một lô nếu mô hình cho phép.
- **Dùng ngẫu nhiên bí mật:** tránh để đối thủ dự đoán lựa chọn tiếp theo.
- **Phân tích theo lịch sử:** chứng minh cận có điều kiện sau mọi lịch sử có thể xảy ra.
- **Giới hạn ảnh hưởng của một hành động:** tránh để một quyết định bị quan sát có thể làm đối thủ tạo chi phí rất lớn ngay sau đó.
- **Chọn mô hình đối thủ thực tế:** không giả định đối thủ biết hoặc không biết thông tin mà hệ thống thực sự để lộ.

Ẩn seed không đủ nếu hành động của thuật toán tiết lộ hoàn toàn lựa chọn ngẫu nhiên. Cần phân tích kênh quan sát thực tế.

## 12. Nguyên lý Yao và cận dưới cho thuật toán ngẫu nhiên

**Nguyên lý Yao (Yao's minimax principle)** là một công cụ quan trọng để chứng minh cận dưới cho thuật toán ngẫu nhiên trước đối thủ không thích nghi.

Ý tưởng cơ bản:

1. Chọn một phân phối \(D\) trên các chuỗi đầu vào cố định.
2. Xét một thuật toán xác định bất kỳ.
3. Chứng minh dưới phân phối \(D\), chi phí kỳ vọng của thuật toán xác định không thể thấp hơn một ngưỡng so với lời giải tối ưu ngoại tuyến.
4. Suy ra không thuật toán ngẫu nhiên nào có thể có bảo đảm kỳ vọng tốt hơn ngưỡng đó trên mọi đầu vào cố định.

Lý do trực giác là thuật toán ngẫu nhiên có thể xem như một phân phối trên các thuật toán xác định, được chọn theo các bit ngẫu nhiên. Nếu mọi thuật toán xác định đều phải chịu chi phí kỳ vọng lớn dưới cùng một phân phối đầu vào, trộn ngẫu nhiên các thuật toán đó cũng không thể tránh cận dưới.

Trong bài toán tối thiểu hóa, một dạng lập luận thường gặp là: với phân phối \(D\), mọi thuật toán xác định \(A\) đều thỏa:

\[
\mathbb{E}_{\sigma\sim D}[A(\sigma)]
\ge
c\,
\mathbb{E}_{\sigma\sim D}[\operatorname{OPT}(\sigma)].
\]

Khi điều kiện và cách chuẩn hóa benchmark phù hợp, điều này tạo cận dưới cho tỷ số cạnh tranh kỳ vọng của thuật toán ngẫu nhiên chống đối thủ không thích nghi.

Yao không phải phép biến đổi tự động cho mọi định nghĩa tỷ số. Cần kiểm tra mô hình đầu vào, benchmark và thứ tự lấy kỳ vọng. Đặc biệt, không thể áp dụng nguyên xi lập luận trên cho đối thủ thích nghi nếu phân phối chuỗi đầu vào phụ thuộc vào các hành động ngẫu nhiên đã quan sát.

## 13. Expected competitive ratio khác với high-probability guarantee

Một bảo đảm cạnh tranh kỳ vọng có dạng:

\[
\mathbb{E}[A(\sigma;R)]
\le c\operatorname{OPT}(\sigma)+\alpha.
\]

Nó giới hạn chi phí trung bình theo ngẫu nhiên nội bộ. Nó không nói rằng mọi lần chạy đều có chi phí không quá \(c\operatorname{OPT}+\alpha\).

Một bảo đảm xác suất cao mạnh hơn có thể có dạng:

\[
\Pr\left[
A(\sigma;R)>
c\operatorname{OPT}(\sigma)+\alpha
\right]
\le\delta.
\]

Ở đây \(\delta\) là xác suất vượt ngưỡng. Khi chuỗi có nhiều bước, cần tính cả xác suất ít nhất một bước vi phạm. Nếu mỗi bước có xác suất lỗi \(\delta_t\), union bound cho xác suất có bất kỳ vi phạm nào không quá:

\[
\sum_t\delta_t.
\]

Do đó, cần phân biệt:

- Kỳ vọng chi phí trên toàn chuỗi.
- Xác suất chi phí toàn chuỗi vượt ngưỡng.
- Xác suất ít nhất một quyết định riêng lẻ vượt giới hạn.

Ba phát biểu này không thay thế được cho nhau.

## 14. Ví dụ trực tuyến: cache và quyết định đẩy trang

Giả sử cache có dung lượng hữu hạn. Khi yêu cầu một trang chưa có trong cache, thuật toán phải tải trang đó và nếu cache đầy thì chọn một trang để đẩy ra.

Với đối thủ không thích nghi, toàn bộ chuỗi yêu cầu được cố định trước. Thuật toán ngẫu nhiên có thể dùng random bits để chọn trang đẩy ra. Phân tích kỳ vọng xem thuật toán bị lỗi cache bao nhiêu lần trên chuỗi cố định đó.

Với đối thủ thích nghi, đối thủ có thể quan sát trang vừa bị đẩy ra và yêu cầu lại trang đó ở bước sau. Chuỗi yêu cầu tiếp theo phản ứng với quyết định của thuật toán, nên các lần miss có thể tương quan với lựa chọn ngẫu nhiên.

Ví dụ này không tự xác định tỷ số cạnh tranh của một chính sách cache cụ thể. Muốn có con số cần nêu rõ dung lượng cache, quy tắc ngẫu nhiên, quyền quan sát của đối thủ và benchmark ngoại tuyến. Nó cho thấy vì sao mô hình đối thủ phải đi cùng phát biểu bảo đảm.

## 15. Quy trình phân tích một thuật toán ngẫu nhiên trực tuyến

Khi đánh giá một thuật toán trực tuyến ngẫu nhiên, hãy thực hiện theo trình tự:

1. **Mô tả chuỗi yêu cầu:** xác định yêu cầu đến khi nào và quyết định nào phải đưa ra ngay.
2. **Định nghĩa chi phí:** số lần miss, số lần di chuyển, thời gian, năng lượng hoặc tài nguyên khác.
3. **Xác định benchmark:** mô tả chính xác lời giải ngoại tuyến \(\operatorname{OPT}\).
4. **Chọn mô hình đối thủ:** oblivious, adaptive theo lịch sử công khai hay mô hình biết trước random bits.
5. **Xác định thông tin được lộ:** hành động, trạng thái, seed, random bits và thời điểm tiết lộ.
6. **Định nghĩa kỳ vọng:** nói rõ lấy kỳ vọng theo ngẫu nhiên thuật toán, phân phối đầu vào hay cả hai.
7. **Chứng minh bảo đảm:** dùng bất biến, kỳ vọng có điều kiện, thế năng hoặc phân phối đầu vào phù hợp.
8. **Kiểm tra trường hợp xấu:** tìm chiến lược đối thủ có thể làm chi phí tăng.
9. **Tách kỳ vọng và xác suất cao:** nếu cần SLA hoặc tail bound, chứng minh thêm cận xác suất.
10. **Nêu giới hạn mô hình:** chỉ ra kết luận phụ thuộc giả định nào về quyền quan sát và tính độc lập.

Nếu thay đổi đối thủ từ oblivious sang adaptive, phải kiểm tra lại chứng minh. Một kết quả đúng trong mô hình đầu vào cố định không tự động chuyển sang mô hình đầu vào phản ứng theo hành động.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Oblivious adversary không biết thuật toán. | Nó có thể biết thuật toán và phân phối ngẫu nhiên; nó chỉ phải chọn chuỗi độc lập với kết quả ngẫu nhiên cụ thể. |
| Adaptive adversary luôn biết seed bí mật. | Mô hình thông thường cho phép quan sát lịch sử hành động; biết trước random bits tương lai là một mô hình mạnh hơn. |
| Chuỗi đầu vào của adaptive adversary vẫn cố định độc lập với random bits. | Yêu cầu tiếp theo có thể phụ thuộc hành động đã lộ, nên chuỗi thực hiện có thể tương quan với ngẫu nhiên thuật toán. |
| Bảo đảm kỳ vọng nghĩa là mọi lần chạy đều đạt cận. | Kỳ vọng chỉ chặn trung bình; muốn bảo đảm xác suất cao cần tail bound riêng. |
| Chứng minh chống oblivious tự động chống adaptive. | Phải phân tích lại sự phụ thuộc giữa lịch sử, hành động và yêu cầu tiếp theo. |
| Yao chứng minh cận dưới cho mọi mô hình đối thủ. | Nguyên lý thường dùng để chặn thuật toán ngẫu nhiên trước đối thủ không thích nghi với phân phối đầu vào cố định. |
| Đối thủ adaptive được phép sửa quá khứ. | Mô hình trực tuyến thường cho đối thủ chọn yêu cầu tương lai dựa trên lịch sử; các yêu cầu đã phát ra vẫn giữ nguyên. |
| Randomization luôn cải thiện competitive ratio. | Lợi ích phụ thuộc bài toán, mô hình đối thủ, thông tin bị lộ và cách đo chi phí. |
| Seed bí mật đủ để chống mọi đối thủ. | Hành động công khai có thể tiết lộ thông tin về lựa chọn; cần phân tích cả kênh quan sát và trạng thái. |

Đối với thuật toán trực tuyến ngẫu nhiên, đối thủ không thích nghi chọn chuỗi yêu cầu trước khi biết kết quả ngẫu nhiên cụ thể, còn đối thủ có thích nghi có thể chọn yêu cầu tiếp theo dựa trên hành động đã quan sát. Vì thế, bảo đảm kỳ vọng trên một chuỗi cố định không tự động áp dụng cho chuỗi được tạo ra để phản ứng với thuật toán. Một phân tích đầy đủ phải nêu rõ quyền quan sát của đối thủ, benchmark ngoại tuyến và biến ngẫu nhiên được lấy kỳ vọng; sau đó mới kết luận tỷ số cạnh tranh hoặc xác suất chi phí vượt ngưỡng.
