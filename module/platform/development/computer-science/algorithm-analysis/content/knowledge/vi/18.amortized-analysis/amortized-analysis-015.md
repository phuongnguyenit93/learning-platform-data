# Bảo đảm khấu hao không giới hạn độ trễ của từng thao tác

*Chương: Phân tích khấu hao*

Phân tích khấu hao (amortized analysis) cho biết tổng chi phí của một chuỗi thao tác bị chặn như thế nào khi chuỗi ngày càng dài. Nếu mọi chuỗi gồm \(m\) thao tác đều có tổng chi phí \(O(m)\), ta có thể kết luận chi phí khấu hao mỗi thao tác là \(O(1)\). Tuy nhiên, kết luận này **không** bảo đảm mỗi thao tác riêng lẻ đều hoàn thành trong thời gian hằng số.

Một thao tác Append trên mảng động có thể phải cấp phát vùng nhớ mới và sao chép hàng triệu phần tử. Một thao tác MultiPop có thể lấy ra cả ngăn xếp. Một lần tăng bộ đếm nhị phân có thể lật nhiều bit cùng lúc. Các thao tác đó vẫn có thể xuất hiện trong một cấu trúc dữ liệu có chi phí khấu hao \(O(1)\), bởi tổng công việc của cả chuỗi được giới hạn.

Sự khác biệt này quan trọng khi thiết kế hệ thống tương tác, dịch vụ trực tuyến và hệ thống thời gian thực. Thông lượng trung bình tốt không đồng nghĩa mọi yêu cầu đều có độ trễ nhỏ. Nếu một thao tác phải đáp ứng deadline riêng, cần phân tích chi phí xấu nhất của thao tác hoặc dùng kỹ thuật khử khấu hao (deamortization) để phân tán công việc đắt.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Chủ đề này kết nối phân tích khấu hao với phân tích worst-case và độ trễ quan sát được của từng thao tác.

## 1. Bốn đại lượng không được đánh đồng

Giả sử một cấu trúc dữ liệu nhận chuỗi:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Tổng chi phí:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Khi phân tích, cần tách bốn khái niệm:

| Đại lượng | Câu hỏi được trả lời |
|---|---|
| Chi phí thực tế \(c_i\) | Lần gọi cụ thể thứ \(i\) đã làm bao nhiêu công việc? |
| Chi phí worst-case của một thao tác | Một lần gọi có thể đắt nhất đến mức nào với trạng thái đầu vào hợp lệ? |
| Chi phí khấu hao | Tổng chi phí của mọi chuỗi \(m\) thao tác bị chặn thế nào khi chia cho \(m\)? |
| Chi phí kỳ vọng | Chi phí trung bình theo một phân phối xác suất cụ thể là bao nhiêu? |

Nếu chứng minh được:

\[
C(\sigma)\le am+b
\]

cho mọi chuỗi hợp lệ dài \(m\), thì:

\[
\frac{C(\sigma)}m\le a+\frac bm=O(1).
\]

Đó là bảo đảm khấu hao \(O(1)\). Nó không suy ra:

\[
c_i=O(1)\quad\text{cho mọi }i.
\]

Một số \(c_i\) vẫn có thể tăng theo kích thước cấu trúc dữ liệu.

## 2. Vì sao trung bình tuyến tính không giới hạn đỉnh chi phí?

Xét chuỗi có \(m\) thao tác, trong đó \(m-1\) thao tác đầu tốn 1 đơn vị và thao tác cuối tốn \(m\) đơn vị:

\[
c_1=c_2=\cdots=c_{m-1}=1,\qquad c_m=m.
\]

Tổng chi phí:

\[
C(m)=(m-1)+m=2m-1=O(m).
\]

Chi phí trung bình trên chuỗi nhỏ hơn 2:

\[
\frac{C(m)}m<2.
\]

Nhưng thao tác cuối vẫn tốn:

\[
c_m=\Theta(m).
\]

Vì thế, một cận tuyến tính cho tổng chi phí chỉ kiểm soát tổng công việc. Nó không kiểm soát giá trị lớn nhất của từng \(c_i\).

Ngay cả khi cận tổng đúng cho mọi tiền tố:

\[
C(t)\le at+b\quad\text{với mọi }t,
\]

thì một thao tác ở thời điểm \(t\) vẫn có thể tốn \(\Theta(t)\). Cận tiền tố giới hạn tổng đã tích lũy đến thời điểm đó, nhưng không ngăn một phần lớn ngân sách tổng bị tiêu thụ trong một lần gọi.

## 3. Ví dụ: Append trên mảng động

Mảng động thường tăng dung lượng theo cấp số nhân. Khi còn chỗ, Append chỉ ghi phần tử mới. Khi mảng đầy, nó cấp phát vùng nhớ lớn hơn, sao chép các phần tử cũ rồi thêm phần tử mới.

Giả sử dung lượng lần lượt là:

\[
1,2,4,8,16,\ldots
\]

Nếu thực hiện \(m\) lần Append từ mảng rỗng, tổng số phần tử phải sao chép qua tất cả lần mở rộng là:

\[
1+2+4+\cdots+2^q<2m.
\]

Mỗi lần Append còn ghi phần tử mới một lần, nên tổng chi phí là \(O(m)\). Chi phí khấu hao mỗi Append là \(O(1)\).

Tuy nhiên, ngay trước khi mở rộng từ dung lượng \(2^q\) lên \(2^{q+1}\), mảng có thể chứa \(2^q\) phần tử. Lần Append kích hoạt mở rộng phải sao chép toàn bộ chúng:

\[
c_i=\Theta(2^q)=\Theta(n),
\]

với \(n\) là số phần tử hiện có.

| Loại Append | Công việc | Chi phí riêng lẻ |
|---|---|---:|
| Mảng còn chỗ | Ghi phần tử mới | \(O(1)\) |
| Mảng đầy | Cấp phát, sao chép \(n\) phần tử, ghi phần tử mới | \(O(n)\) |

Do đó:

- Tổng chi phí của \(m\) lần Append: \(O(m)\).
- Chi phí khấu hao mỗi Append: \(O(1)\).
- Worst-case của một lần Append: \(O(n)\).

Ba phát biểu này cùng đúng. Không có mâu thuẫn vì chúng đo những đại lượng khác nhau.

## 4. Ví dụ: MultiPop trên ngăn xếp

Một ngăn xếp hỗ trợ Push, Pop và MultiPop. MultiPop(k) lấy tối đa \(k\) phần tử khỏi đỉnh.

Nếu ngăn xếp có \(n\) phần tử và gọi MultiPop(n), thao tác đó có chi phí:

\[
c_i=\Theta(n).
\]

Nhưng nếu ngăn xếp ban đầu rỗng, mỗi phần tử được Push chỉ có thể bị lấy ra một lần. Trong chuỗi \(m\) thao tác, tổng số lần lấy phần tử không vượt tổng số lần Push, và số lần Push không vượt \(m\).

Vì vậy tổng chi phí của cả chuỗi là \(O(m)\), nên chi phí khấu hao của Push, Pop và MultiPop là \(O(1)\).

Một ứng dụng có thể vẫn cảm nhận được độ trễ lớn ở lần MultiPop lấy hàng triệu phần tử. Bảo đảm khấu hao không làm thao tác đó chia nhỏ thành nhiều lời gọi; nó chỉ chứng minh tổng số phần tử được lấy trong cả chuỗi bị chặn.

## 5. Ví dụ: bộ đếm nhị phân

Một lần Increment bộ đếm nhị phân có thể lật nhiều bit. Khi giá trị có dạng:

\[
01111111_2,
\]

lần tăng tiếp theo tạo:

\[
10000000_2.
\]

Với bộ đếm \(b\) bit, lần tăng này lật \(b\) bit, nên chi phí riêng lẻ là \(\Theta(b)\).

Tuy nhiên, trong \(m\) lần tăng bắt đầu từ 0, bit thứ \(j\) chỉ lật mỗi \(2^j\) lần tăng. Tổng số lần lật bị chặn bởi:

\[
\sum_{j\ge0}\left\lfloor\frac{m}{2^j}\right\rfloor<2m.
\]

Do đó tổng chi phí là \(O(m)\) và chi phí khấu hao mỗi Increment là \(O(1)\), trong khi một Increment riêng lẻ vẫn có thể tốn \(O(b)\).

## 6. Điều gì được bảo đảm bởi cận khấu hao?

Giả sử mỗi thao tác có chi phí không âm và mọi chuỗi dài \(m\) thỏa:

\[
C(m)\le am+b.
\]

Ta có thể rút ra một số hệ quả về **tổng**:

- Tổng chi phí không vượt quá tuyến tính theo số thao tác.
- Chi phí trung bình trên toàn chuỗi bị chặn bởi \(a+b/m\).
- Nếu nhiều thao tác rất đắt, tổng chi phí của chúng vẫn phải nằm trong ngân sách tuyến tính.

Nhưng không thể rút ra:

- Mỗi thao tác đều có worst-case \(O(1)\).
- Mọi thao tác đều có thời gian thực thi gần bằng nhau.
- Không có độ trễ đột biến.
- Phân vị 95 hoặc 99 của độ trễ bị chặn bởi hằng số.
- Hệ thống luôn đáp ứng một deadline riêng cho từng yêu cầu.

Đây là giới hạn cốt lõi của bảo đảm khấu hao.

## 7. Có thể giới hạn số lần xuất hiện thao tác đắt không?

Có thể suy ra một cận về **số lượng** thao tác đắt, nếu định nghĩa rõ mức đắt.

Giả sử tổng chi phí của \(m\) thao tác không vượt \(am+b\). Gọi \(q\) là số thao tác có chi phí ít nhất \(L>0\). Vì chi phí không âm:

\[
qL\le C(m)\le am+b.
\]

Do đó:

\[
\boxed{q\le\frac{am+b}{L}.}
\]

Ví dụ, nếu tổng chi phí không vượt \(3m+10\), số thao tác tốn ít nhất 100 đơn vị không vượt:

\[
\frac{3m+10}{100}.
\]

Kết quả này cho biết số thao tác rất đắt bị giới hạn so với độ dài chuỗi. Nhưng nó vẫn cho phép một thao tác đắt xuất hiện đúng vào thời điểm quan trọng. Nếu deadline của từng yêu cầu là nghiêm ngặt, chỉ biết số lần vi phạm có thể ít là chưa đủ.

## 8. Chi phí khấu hao và độ trễ tail

Trong hệ thống trực tuyến, người dùng thường quan tâm thời gian của từng yêu cầu. Các chỉ số như p50, p95 và p99 mô tả phân vị độ trễ:

- p50: một nửa yêu cầu có độ trễ không vượt giá trị này.
- p95: 95% yêu cầu có độ trễ không vượt giá trị này.
- p99: 99% yêu cầu có độ trễ không vượt giá trị này.

Một cấu trúc dữ liệu có chi phí khấu hao \(O(1)\) có thể tạo ra phân phối độ trễ với phần lớn thao tác rất nhanh và một số thao tác chậm rõ rệt. Nếu số lần mở rộng mảng hoặc tái băm bảng băm ít nhưng mỗi lần kéo dài, p99 vẫn có thể bị ảnh hưởng tùy tần suất và kích thước dữ liệu.

Phân tích khấu hao không trực tiếp cho ta p99. Muốn dự đoán phân vị độ trễ, cần mô hình thời điểm xuất hiện thao tác đắt, kích thước cấu trúc tại thời điểm đó, chi phí phần cứng và phân phối tải. Đo thực nghiệm dưới tải đại diện có thể bổ sung thông tin, nhưng không thay thế chứng minh worst-case khi có deadline cứng.

## 9. Phân biệt amortized, average-case và worst-case

| Cách phân tích | Bảo đảm chính | Có cần phân phối xác suất? |
|---|---|---|
| Worst-case từng thao tác | Chặn chi phí lớn nhất của một lần gọi | Không |
| Amortized | Chặn tổng chi phí của mọi chuỗi thao tác hợp lệ rồi chia cho số thao tác | Không, nếu cấu trúc và thuật toán xác định |
| Average-case | Chi phí trung bình theo phân phối đầu vào | Có |
| Expected amortized | Kỳ vọng của tổng chi phí hoặc chi phí khấu hao khi thuật toán có ngẫu nhiên | Có, đối với lựa chọn ngẫu nhiên |

Ví dụ mảng động nhân đôi có thể có chi phí khấu hao \(O(1)\) cho mọi chuỗi Append, không cần giả định các phần tử được thêm ngẫu nhiên. Nhưng điều đó không biến worst-case của một lần Append thành \(O(1)\).

Một thuật toán ngẫu nhiên có thể đồng thời có bảo đảm khấu hao theo chuỗi và bảo đảm kỳ vọng theo lựa chọn ngẫu nhiên. Khi đó phải nêu rõ thứ tự lượng hóa: cận đúng với mọi chuỗi đầu vào hay chỉ đúng sau khi lấy kỳ vọng trên ngẫu nhiên nội bộ.

## 10. Vì sao hệ thống thời gian thực cần bảo đảm khác?

Hệ thống thời gian thực (real-time system) thường phải đáp ứng một deadline cho từng công việc. Một thao tác chậm có thể làm lỡ deadline, kéo theo:

- Khung hình bị trễ trong xử lý âm thanh/hình ảnh.
- Yêu cầu mạng vượt giới hạn phản hồi.
- Chu kỳ điều khiển công nghiệp không hoàn thành đúng hạn.
- Một tác vụ ưu tiên cao bị chặn bởi cấp phát bộ nhớ hoặc khóa.

Nếu chỉ biết tổng chi phí khấu hao là \(O(m)\), ta chưa biết một lần gọi cụ thể có hoàn thành trước deadline hay không.

Đối với deadline cứng, cần xem xét worst-case execution time (WCET) của từng thao tác, bao gồm cả chi phí bộ nhớ, đồng bộ, hệ điều hành và I/O nếu chúng nằm trong đường thực thi. Một cận thuật toán theo số phép toán là cơ sở, nhưng chưa tự động là cận thời gian thực trên phần cứng.

## 11. Khử khấu hao (deamortization) là gì?

**Khử khấu hao** là kỹ thuật biến một bảo đảm tổng/khấu hao thành một giới hạn công việc cho từng thao tác bằng cách phân tán phần việc đắt qua nhiều thao tác.

Thay vì chờ đến khi cấu trúc đầy rồi sao chép toàn bộ trong một lần, ta bắt đầu chuyển dữ liệu sớm hơn và mỗi thao tác chỉ chuyển một lượng giới hạn. Ý tưởng thường gồm:

1. Nhận diện sự kiện gây chi phí đột biến.
2. Bắt đầu chuẩn bị trước khi sự kiện buộc phải hoàn thành ngay.
3. Chia công việc lớn thành các bước nhỏ.
4. Thực hiện một số bước cố định trong mỗi thao tác thông thường.
5. Duy trì một biểu diễn trung gian để truy vấn và cập nhật vẫn đúng trong lúc chuyển đổi.
6. Chứng minh công việc chuyển đổi hoàn tất trước khi cấu trúc cũ không còn đủ khả năng phục vụ thao tác mới.

Không phải mọi cấu trúc dữ liệu đều dễ khử khấu hao. Việc phân tán sao chép có thể làm tăng chi phí đọc, ghi, bộ nhớ và độ phức tạp của cài đặt.

## 12. Minh họa khử khấu hao việc mở rộng mảng

Với mảng động nhân đôi, một hướng thiết kế là chuyển dữ liệu dần từ vùng cũ sang vùng mới:

- Khi bắt đầu mở rộng, cấp vùng mới có dung lượng lớn hơn.
- Giữ vùng cũ trong thời gian chuyển tiếp.
- Duy trì một con trỏ chỉ vị trí tiếp theo cần di chuyển.
- Mỗi thao tác Append chuyển một số phần tử cũ cố định sang vùng mới.
- Phần tử mới được ghi vào vùng mới.
- Khi đọc một chỉ số, kiểm tra chỉ số đó đã được di chuyển chưa để chọn vùng chứa dữ liệu đúng.
- Khi mọi phần tử cũ đã được di chuyển, giải phóng vùng cũ.

Nếu số phần tử cần chuyển là \(n\) và còn ít nhất \(n\) thao tác trước khi vùng mới đầy, chuyển một phần tử cũ trong mỗi thao tác có thể hoàn thành đúng hạn. Trong một thiết kế cụ thể, có thể cần chuyển nhiều hơn một phần tử mỗi lần để tính cả công việc phát sinh mới.

Đây chỉ là phác thảo ý tưởng. Một cài đặt đúng còn phải xử lý:

- Append trong lúc chuyển tiếp.
- Đọc và ghi vào phần tử chưa được di chuyển.
- Bảo toàn thứ tự phần tử.
- Nhiều lần mở rộng liên tiếp.
- Trạng thái khi chuyển đổi bị gián đoạn.
- Chi phí cấp phát vùng mới.

Nếu bộ cấp phát phải khởi tạo toàn bộ vùng nhớ trong một bước có chi phí tuyến tính, riêng việc cấp phát vẫn có thể tạo đỉnh độ trễ. Muốn bảo đảm thời gian chặt, cần tính cả mô hình cấp phát hoặc dùng biểu diễn phân đoạn tránh một lần cấp phát lớn.

## 13. Các cách khác để tránh thao tác đột biến

Tùy cấu trúc dữ liệu, có thể chọn:

- **Preallocation:** cấp phát dung lượng dự kiến trước khi vào đường xử lý yêu cầu nhạy deadline. Việc cấp phát vẫn có chi phí, nhưng được chuyển sang giai đoạn chuẩn bị.
- **Chunked storage:** lưu phần tử trong các khối nhỏ, tránh sao chép toàn bộ mảng khi tăng dung lượng. Đổi lại, truy cập theo chỉ số có thể cần thêm một bước ánh xạ.
- **Incremental rehashing:** chuyển từng phần bucket từ bảng băm cũ sang bảng mới qua nhiều thao tác.
- **Background maintenance:** dùng luồng nền để thực hiện một phần công việc bảo trì, nếu đồng bộ và tài nguyên được kiểm soát.
- **Bounded batches:** giới hạn số phần tử được xử lý trong một lần gọi và trả phần còn lại cho lần tiếp theo.
- **Immutable hoặc persistent structures:** tạo phiên bản mới theo cấu trúc chia sẻ để tránh sao chép toàn bộ, đổi lại có chi phí cấp phát nút và truy cập khác.

Mỗi cách có trade-off riêng. Không nên chỉ nhìn vào việc giảm worst-case của một thao tác mà bỏ qua chi phí đọc, bộ nhớ, đồng bộ hoặc tổng công việc.

## 14. Khử khấu hao cần chứng minh những gì?

Một thiết kế deamortized phải chứng minh ít nhất bốn điều:

1. **Giới hạn bước công việc:** mỗi thao tác thực hiện không quá \(K\) đơn vị bảo trì, với \(K\) là hằng số hoặc cận được yêu cầu.
2. **Tiến độ:** sau mỗi thao tác, lượng công việc còn lại giảm đủ nhanh.
3. **Hoàn tất đúng hạn:** trước khi cấu trúc cũ hết dung lượng hoặc không còn dùng được, quá trình chuyển đổi đã hoàn tất.
4. **Tính đúng đắn trong trạng thái trung gian:** mọi truy vấn và cập nhật trả về kết quả đúng dù dữ liệu đang nằm ở một hay hai vùng.

Nếu chỉ chứng minh mỗi thao tác sao chép một phần tử mà không chứng minh tiến độ, quá trình chuyển đổi có thể không bao giờ bắt kịp tốc độ phát sinh dữ liệu.

Ngoài ra, cận \(K\) cần tính tất cả công việc đồng bộ liên quan đến bước bảo trì, không chỉ phép sao chép chính.

## 15. Khi nào nên giữ bảo đảm khấu hao?

Khử khấu hao làm cài đặt phức tạp hơn. Nếu ứng dụng quan tâm thông lượng tổng thể và chấp nhận một số thao tác chậm, cấu trúc có bảo đảm khấu hao thường là lựa chọn hợp lý:

- Xử lý dữ liệu theo lô.
- Công việc nền không có deadline cho từng phần tử.
- Tác vụ tương tác có thể chấp nhận một số đỉnh độ trễ.
- Hệ thống đo được và có cơ chế điều tiết khi xảy ra thao tác đắt.

Nếu từng thao tác phải có giới hạn độ trễ rõ ràng, chẳng hạn trong vòng điều khiển hoặc đường xử lý yêu cầu có deadline cứng, cần cân nhắc:

- Cấu trúc có worst-case cho từng thao tác tốt hơn.
- Khử khấu hao với chứng minh tiến độ và cận từng bước.
- Cấp phát và chuẩn bị trước.
- Giới hạn kích thước đầu vào để tạo cận WCET hữu ích.

Không có một lựa chọn tốt cho mọi ứng dụng. Quyết định phụ thuộc vào yêu cầu độ trễ, thông lượng, bộ nhớ và chi phí triển khai.

## 16. Đo thực nghiệm và giới hạn của số trung bình

Khi đo một cấu trúc dữ liệu, chỉ ghi thời gian trung bình của toàn bộ benchmark có thể che khuất thao tác đắt. Nên thu thập thêm:

- Thời gian từng thao tác hoặc từng nhóm thao tác.
- Số lần cấp phát, sao chép và tái cấu trúc.
- p50, p95, p99 và giá trị lớn nhất quan sát được.
- Kích thước cấu trúc tại thời điểm thao tác đắt xảy ra.
- Số lần xảy ra sự kiện mở rộng hoặc tái băm.
- Chi phí GC, khóa, bộ cấp phát và I/O nếu có.

Đo p99 không chứng minh được worst-case tuyệt đối. Một sự kiện rất hiếm có thể không xuất hiện trong benchmark. Ngược lại, phân tích khấu hao cũng không dự đoán chính xác độ trễ quan sát, vì nó thường đếm số phép toán trong mô hình trừu tượng.

Một đánh giá tốt kết hợp:

1. Chứng minh tổng chi phí hoặc chi phí khấu hao.
2. Phân tích worst-case của thao tác riêng lẻ.
3. Đo phân phối độ trễ trên tải đại diện.
4. Kiểm tra các nguồn chi phí hệ thống nằm ngoài mô hình thuật toán.

## 17. Bảng quyết định theo yêu cầu

| Yêu cầu chính | Điều cần phân tích | Hướng thiết kế |
|---|---|---|
| Thông lượng tổng thể | Tổng chi phí của chuỗi | Có thể chấp nhận amortized bound |
| Độ trễ trung bình | Phân phối tải và chi phí trung bình | Đo average và mô hình tải |
| p99 thấp | Tần suất và kích thước thao tác đắt | Đo tail latency, giảm hoặc phân tán spike |
| Deadline mềm | Worst-case thực tế và khả năng phục hồi | Có thể chấp nhận một số spike có kiểm soát |
| Deadline cứng | WCET từng thao tác và mọi chi phí phụ thuộc | Cần cận worst-case hoặc deamortization được chứng minh |

## 18. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Thấy amortized \(O(1)\) rồi kết luận mỗi thao tác \(O(1)\) | Cận khấu hao áp dụng cho tổng chuỗi | Tính worst-case riêng của từng thao tác |
| Dùng chi phí trung bình để cam kết deadline | Trung bình không giới hạn đỉnh | Phân tích WCET hoặc khử khấu hao |
| Cho rằng một thao tác đắt làm sai chứng minh khấu hao | Tổng chi phí vẫn có thể tuyến tính | Kiểm tra tổng của mọi chuỗi |
| Dùng p99 làm bảo đảm tuyệt đối | Sự kiện hiếm có thể chưa xuất hiện trong mẫu đo | Kết hợp phân tích và đo thực nghiệm |
| Khử khấu hao nhưng không giữ biểu diễn trung gian đúng | Truy vấn có thể đọc dữ liệu cũ hoặc mới không nhất quán | Chứng minh bất biến trong suốt chuyển đổi |
| Chỉ đếm số phần tử được sao chép | Bỏ qua cấp phát, khóa và cập nhật chỉ mục | Định nghĩa mô hình chi phí đầy đủ |
| Chia nhỏ công việc nhưng không chứng minh tiến độ | Bảo trì có thể không bắt kịp dữ liệu mới | Chặn lượng công việc còn lại sau mỗi thao tác |
| Nghĩ mọi cấu trúc khấu hao đều cần deamortization | Tăng độ phức tạp không cần thiết | Chọn theo yêu cầu độ trễ thực tế |

## 19. Quy trình đánh giá một bảo đảm khấu hao

Khi đọc hoặc thiết kế cấu trúc dữ liệu, hãy lần lượt hỏi:

1. **Cận đang nói về đại lượng nào?** Tổng chi phí, chi phí khấu hao, expected cost hay worst-case từng thao tác?
2. **Lượng hóa trên chuỗi nào?** Mọi chuỗi hợp lệ hay chỉ chuỗi theo phân phối xác suất?
3. **Có thao tác đắt nào không?** Xác định chính xác điều kiện kích hoạt và chi phí riêng lẻ.
4. **Chi phí đắt xuất hiện bao lâu một lần?** Dùng bất biến hoặc quan hệ tích lũy để chặn tổng.
5. **Ứng dụng có deadline từng thao tác không?** Nếu có, amortized bound chưa đủ.
6. **Có cần khử khấu hao không?** Xác định công việc nào có thể phân tán.
7. **Cận từng bước sau khử khấu hao là gì?** Đếm mọi phép tính, ghi, cấp phát và đồng bộ.
8. **Trạng thái trung gian có đúng không?** Kiểm tra truy vấn và cập nhật trong thời gian chuyển đổi.
9. **Mô hình có tính chi phí hệ thống không?** Bộ cấp phát, GC, I/O, khóa và cache có thể ảnh hưởng độ trễ.
10. **Đo thực nghiệm có phản ánh tail không?** Ghi phân vị và giá trị lớn nhất, không chỉ trung bình.

## 20. Bài tập tự kiểm tra

### Bài 1

Một cấu trúc dữ liệu có tổng chi phí không vượt \(4m+7\) cho mọi chuỗi \(m\) thao tác. Có thể kết luận worst-case của từng thao tác là \(O(1)\) không?

**Đáp án:** Không. Chỉ có thể kết luận chi phí khấu hao mỗi thao tác không vượt \(4+7/m=O(1)\). Một thao tác riêng lẻ vẫn có thể tốn \(\Theta(m)\).

### Bài 2

Mảng động nhân đôi có chi phí khấu hao Append \(O(1)\). Một lần Append kích hoạt mở rộng khi mảng có \(n\) phần tử có thể tốn bao nhiêu?

**Đáp án:** \(\Theta(n)\), vì phải sao chép \(n\) phần tử cũ, ngoài công việc cấp phát và ghi phần tử mới.

### Bài 3

Một lần MultiPop lấy ra \(n\) phần tử. Vì sao điều đó không mâu thuẫn với chi phí khấu hao \(O(1)\) của Stack?

**Đáp án:** Mỗi phần tử được Push chỉ bị lấy tối đa một lần. Tổng số phần tử bị lấy trong chuỗi không vượt số lần Push, nên tổng chi phí của cả chuỗi là tuyến tính.

### Bài 4

Nếu tổng chi phí của \(m\) thao tác không vượt \(3m\), số thao tác có chi phí ít nhất 100 không vượt bao nhiêu?

**Đáp án:** Gọi số thao tác đó là \(q\). Khi đó \(100q\le3m\), nên \(q\le3m/100\).

### Bài 5

Một hệ thống cần mọi thao tác hoàn thành trong 2 ms. Chứng minh chi phí khấu hao \(O(1)\) có đủ để đáp ứng yêu cầu này không?

**Đáp án:** Không. Cần cận worst-case từng thao tác theo mô hình thời gian phù hợp, kể cả cấp phát, đồng bộ và I/O nếu có. Cận khấu hao chỉ giới hạn tổng chi phí.

### Bài 6

Khử khấu hao việc mở rộng mảng bằng chuyển dữ liệu từng phần cần chứng minh điều gì ngoài số phần tử chuyển mỗi lần?

**Đáp án:** Cần chứng minh quá trình chuyển hoàn tất trước khi vùng mới đầy, mọi truy vấn và cập nhật đúng trong trạng thái chuyển tiếp, và chi phí cấp phát/đồng bộ cũng nằm trong cận từng thao tác.

### Bài 7

p99 của độ trễ thấp có chứng minh không có thao tác worst-case rất chậm không?

**Đáp án:** Không. p99 là thống kê trên mẫu hoặc phân phối đo được; một sự kiện hiếm có thể chưa xuất hiện. Muốn bảo đảm tuyệt đối cần phân tích worst-case hoặc cơ chế giới hạn từng thao tác.

## 21. Kết luận

Bảo đảm khấu hao giới hạn tổng chi phí của một chuỗi thao tác và chi phí trung bình được phân bổ cho mỗi thao tác. Nó không giới hạn worst-case của từng lần gọi, không loại bỏ độ trễ đột biến và không tự bảo đảm p99 hay deadline thời gian thực.

Mảng động có thể sao chép toàn bộ phần tử trong một lần Append; MultiPop có thể lấy cả ngăn xếp; bộ đếm nhị phân có thể lật nhiều bit trong một lần Increment. Những thao tác này vẫn tương thích với chi phí khấu hao \(O(1)\) vì tổng công việc của chuỗi được chặn tuyến tính. Khi ứng dụng cần giới hạn độ trễ từng thao tác, phải phân tích worst-case riêng hoặc dùng khử khấu hao để phân tán công việc, đồng thời chứng minh tiến độ và tính đúng đắn trong mọi trạng thái trung gian.
