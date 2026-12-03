# Giới hạn của bảo đảm xấu nhất khi dự đoán tải thực tế

Phân tích worst-case cho biết thuật toán có thể tốn tối đa bao nhiêu tài nguyên trên mọi đầu vào hoặc mọi chuỗi yêu cầu hợp lệ. Đây là một bảo đảm quan trọng khi cần hệ thống không sụp đổ trước trường hợp bất lợi. Tuy nhiên, một cận worst-case không nhất thiết dự đoán chính xác thời gian chạy trên workload thực tế.

Các hệ thống trực tuyến (*online systems*) nhận yêu cầu theo thời gian và phải quyết định khi chưa biết tương lai. Một thuật toán có thể có competitive ratio tốt trong mọi chuỗi yêu cầu nhưng vẫn chưa phải lựa chọn nhanh nhất cho workload có tính cục bộ cao. Ngược lại, một chính sách được tối ưu theo tải dự đoán có thể rất nhanh khi dự đoán đúng nhưng suy giảm mạnh nếu tải thay đổi.

Bài học này phân biệt worst-case, average-case, expected và amortized analysis; giới thiệu competitive analysis; rồi dùng cache/paging và ski rental để cho thấy khoảng cách giữa bảo đảm lý thuyết và tải thực tế. Cuối cùng, ta xem cách dùng dự đoán mà vẫn giữ khả năng chống chịu khi dự đoán sai.

## 1. Thuật toán trực tuyến và chuỗi yêu cầu

Một thuật toán trực tuyến nhận dữ liệu hoặc yêu cầu theo từng bước. Tại thời điểm xử lý yêu cầu thứ \(i\), thuật toán chỉ biết:

\[
\sigma_1,\sigma_2,\ldots,\sigma_i
\]

và không biết các yêu cầu tương lai:

\[
\sigma_{i+1},\ldots,\sigma_n
\]

Trong đó \(\sigma=(\sigma_1,\ldots,\sigma_n)\) là toàn bộ chuỗi yêu cầu.

Ví dụ về bài toán trực tuyến:

- Cache phải quyết định trang nào cần giữ hoặc loại khi có truy cập mới.
- Bộ lập lịch phải chọn công việc tiếp theo khi các công việc đến dần.
- Hệ thống mạng phải định tuyến gói tin khi lưu lượng thay đổi.
- Dịch vụ lưu trữ phải phân bổ tài nguyên khi chưa biết tổng số yêu cầu trong tương lai.
- Thuật toán thuê hoặc mua tài nguyên phải quyết định khi chưa biết thời gian sử dụng cuối cùng.

Một thuật toán offline được phép biết toàn bộ chuỗi \(\sigma\) trước khi ra quyết định. Thuật toán offline tối ưu thường được dùng làm mốc so sánh, dù nó có thể không triển khai được trong hệ thống thực.

## 2. Bốn cách nhìn về chi phí

Cùng một thuật toán có thể được đánh giá bằng nhiều loại bảo đảm khác nhau.

| Cách phân tích | Câu hỏi chính | Cần giả định gì? |
|---|---|---|
| Worst-case | Trường hợp bất lợi nhất tốn bao nhiêu? | Tập đầu vào hoặc chuỗi yêu cầu hợp lệ |
| Average-case | Chi phí trung bình theo phân phối đầu vào là bao nhiêu? | Phân phối xác suất cụ thể |
| Expected | Kỳ vọng theo ngẫu nhiên của thuật toán hoặc đầu vào là bao nhiêu? | Nguồn ngẫu nhiên và phân phối tương ứng |
| Amortized | Tổng chi phí của mọi chuỗi thao tác có thể bị chặn thế nào? | Một chuỗi thao tác hợp lệ, không cần phân phối xác suất |

Các khái niệm này không thay thế lẫn nhau.

- Worst-case có thể rất lớn dù hầu hết workload thực tế chạy nhanh.
- Average-case phụ thuộc vào phân phối; nếu phân phối sai, dự đoán có thể sai.
- Expected-time của thuật toán ngẫu nhiên phụ thuộc các lựa chọn ngẫu nhiên.
- Amortized analysis cho cận trên tổng chi phí của chuỗi thao tác, ngay cả khi không có giả định ngẫu nhiên.

Với hệ thống trực tuyến, competitive analysis bổ sung một góc nhìn: so sánh chi phí của thuật toán online với thuật toán offline tối ưu trên cùng chuỗi yêu cầu.

## 3. Competitive analysis

Gọi:

- \(A\): thuật toán trực tuyến.
- \(OPT\): thuật toán offline tối ưu, biết toàn bộ chuỗi yêu cầu.
- \(\sigma\): một chuỗi yêu cầu hợp lệ.
- \(cost_A(\sigma)\): chi phí của \(A\) trên chuỗi đó.
- \(cost_{OPT}(\sigma)\): chi phí tối ưu offline.

Với bài toán tối thiểu hóa chi phí, ta nói \(A\) có competitive ratio \(c\) nếu tồn tại hằng số cộng \(\beta\) sao cho với mọi chuỗi \(\sigma\):

\[
\boxed{
cost_A(\sigma)
\leq c\cdot cost_{OPT}(\sigma)+\beta
}
\]

Hằng số \(\beta\) xử lý chi phí khởi tạo hoặc các chuỗi ngắn mà chi phí tối ưu có thể bằng 0. Competitive ratio worst-case là hằng số nhỏ nhất \(c\) thỏa điều kiện đó trong mô hình đã định nghĩa.

Nếu \(c=1\) và không có chi phí cộng đáng kể, thuật toán online luôn đạt chi phí tối ưu offline. Điều này hiếm với bài toán mà quyết định hiện tại phụ thuộc tương lai chưa biết.

### Ý nghĩa

Competitive ratio không nói thuật toán chạy nhanh tuyệt đối. Nó nói rằng trên mọi chuỗi yêu cầu, chi phí của thuật toán không vượt quá một hệ số cố định so với mốc offline tối ưu.

Ví dụ, một thuật toán có ratio \(k\) có thể tốn gấp \(k\) lần OPT trong trường hợp xấu nhất. Trên workload thông thường, tỷ lệ thực tế có thể gần 1; nhưng bảo đảm lý thuyết chỉ cho phép kết luận hệ số \(k\).

## 4. Ví dụ: thay trang trong cache

Giả sử cache có thể giữ \(k\) trang. Khi một yêu cầu truy cập trang:

- Nếu trang đã nằm trong cache, xảy ra cache hit.
- Nếu trang chưa có, xảy ra cache miss; hệ thống phải nạp trang và có thể phải loại một trang khác.

Thuật toán online không biết trang nào sẽ được yêu cầu tiếp theo.

### LRU

LRU (*Least Recently Used*) loại trang ít được truy cập gần đây nhất khi cần chỗ trống. Chính sách dựa trên lịch sử đã quan sát, không cần biết tương lai.

Trong mô hình paging chuẩn, LRU có competitive ratio \(k\) (với quy ước chi phí khởi tạo phù hợp):

\[
cost_{LRU}(\sigma)
\leq k\cdot cost_{OPT}(\sigma)+O(k)
\]

OPT có thể nhìn toàn bộ chuỗi yêu cầu và loại trang có lần sử dụng tiếp theo xa nhất. Đây là chính sách offline tối ưu trong mô hình paging chuẩn.

### Bảo đảm worst-case không dự đoán trực tiếp workload

Một chuỗi yêu cầu có tính cục bộ thời gian mạnh có thể liên tục dùng một tập trang nhỏ hơn hoặc bằng \(k\). Sau khi cache được làm nóng, LRU có thể đạt tỷ lệ hit cao.

Ngược lại, một chuỗi bất lợi có thể khiến các trang bị thay thế trước khi được dùng lại. Khi đó số cache miss của LRU tăng mạnh so với OPT.

Competitive ratio \(k\) bảo đảm LRU không quá tệ theo hệ số đó trên mọi chuỗi hợp lệ. Nó không cho biết tỷ lệ hit thực tế trên một dịch vụ cụ thể sẽ là bao nhiêu.

### Điều gì cần đo?

Với workload thực, cần xem:

- Working set có vừa cache không?
- Tần suất truy cập trang có ổn định không?
- Có giai đoạn tải tăng đột biến không?
- Có nhiều luồng tranh chấp cùng cache không?
- Tỷ lệ hit, miss và page fault thay đổi theo thời gian thế nào?

Một chính sách có bảo đảm worst-case tốt vẫn cần được đánh giá trên trace đại diện để hiểu hiệu năng thực tế.

## 5. Ví dụ: bài toán thuê hay mua (ski rental)

Một người cần dùng một thiết bị trong \(D\) ngày, nhưng không biết trước \(D\).

- Thuê tốn 1 đơn vị mỗi ngày.
- Mua thiết bị tốn \(B\) đơn vị và dùng được cho mọi ngày sau đó.

Nếu biết trước \(D\), thuật toán offline chọn phương án rẻ hơn:

\[
OPT(D)=\min(D,B)
\]

Thuật toán online không biết khi nào sẽ ngừng dùng thiết bị.

### Chiến lược thuê B ngày rồi mua

Thuê trong \(B\) ngày. Nếu vẫn cần thiết bị sau thời điểm đó, mua với giá \(B\).

- Nếu \(D\leq B\), tổng chi phí là \(D\), bằng OPT.
- Nếu \(D>B\), chi phí là \(B+B=2B\), trong khi OPT là \(B\).

Vì vậy:

\[
cost_A(D)\leq2OPT(D)
\]

Chiến lược này là 2-competitive.

### Liên hệ với dự đoán

Nếu có dự đoán \(\widehat D\) về số ngày sử dụng, hệ thống có thể điều chỉnh thời điểm mua:

- Nếu dự đoán chính xác, có thể chọn gần phương án offline tối ưu.
- Nếu dự đoán sai và mua quá sớm, chi phí mua có thể bị lãng phí.
- Nếu dự đoán sai và thuê quá lâu, tổng tiền thuê có thể vượt phương án mua.

Một chiến lược tốt cần cân bằng hiệu năng khi dự đoán đúng và bảo đảm khi dự đoán sai.

## 6. Vì sao worst-case có thể xa workload thực tế?

Cận worst-case được xây dựng bằng cách xét mọi đầu vào hoặc chuỗi yêu cầu hợp lệ. Chuỗi tạo ra chi phí lớn nhất có thể không xuất hiện thường xuyên trong vận hành thực tế.

Một số đặc điểm workload thường gặp:

- **Tính cục bộ:** yêu cầu gần đây có khả năng được lặp lại.
- **Tính mùa vụ:** tải tăng theo giờ, ngày hoặc sự kiện.
- **Tính lệch:** một số khóa hoặc trang được truy cập nhiều hơn phần còn lại.
- **Burstiness:** yêu cầu đến theo cụm, không đều theo thời gian.
- **Phase change:** mẫu truy cập thay đổi khi người dùng hoặc ứng dụng chuyển giai đoạn.
- **Tương quan:** yêu cầu tiếp theo phụ thuộc các yêu cầu trước.

Một mô hình worst-case không giả định những đặc điểm này. Nó phải bảo đảm ngay cả khi chuỗi yêu cầu bất lợi.

Vì vậy, worst-case thường hữu ích để kiểm tra độ bền của thiết kế, còn trace và phân phối workload giúp dự đoán hiệu năng thường gặp.

## 7. Dự đoán tải và thuật toán có lời khuyên

Một hệ thống có thể sử dụng thông tin dự đoán như:

- Thời điểm một công việc có khả năng hoàn tất.
- Trang nào có khả năng được truy cập tiếp.
- Kích thước batch sắp đến.
- Tải CPU hoặc lưu lượng mạng trong vài phút tới.
- Working set dự kiến.

Dự đoán có thể cải thiện quyết định online, nhưng không nên xem nó là sự thật chắc chắn.

Một cách thiết kế thường dùng là xét hai tiêu chí:

- **Consistency:** nếu dự đoán đúng hoặc đủ chính xác, thuật toán có hiệu năng gần tối ưu.
- **Robustness:** nếu dự đoán sai, thuật toán vẫn có một bảo đảm worst-case chấp nhận được.

Có thể biểu diễn mục tiêu bằng hai cận:

\[
cost_A(\sigma,\widehat\sigma)
\leq c_{\text{good}}OPT(\sigma)
\]

khi dự đoán \(\widehat\sigma\) tốt, và:

\[
cost_A(\sigma,\widehat\sigma)
\leq c_{\text{robust}}OPT(\sigma)+\beta
\]

cho mọi dự đoán, kể cả dự đoán xấu.

Thông thường \(c_{\text{good}}\) nhỏ hơn \(c_{\text{robust}}\). Mục tiêu là tận dụng dự đoán khi đáng tin nhưng vẫn có đường lui khi dự đoán sai.

## 8. Adversary và giới hạn của bảo đảm

Trong phân tích online, chuỗi yêu cầu bất lợi có thể được xem như do một đối thủ (*adversary*) lựa chọn.

Có nhiều cách mô hình hóa đối thủ:

- **Oblivious adversary:** chọn chuỗi trước khi biết các bit ngẫu nhiên của thuật toán.
- **Adaptive adversary:** có thể chọn yêu cầu tiếp theo dựa trên trạng thái hoặc quyết định đã quan sát. Với thuật toán ngẫu nhiên, cần nói rõ đối thủ có biết các lựa chọn ngẫu nhiên đã lộ hay không.

Đối với thuật toán online ngẫu nhiên, competitive ratio kỳ vọng có thể khác nhau tùy loại đối thủ. Vì vậy, một kết quả như “competitive ratio \(c\)” cần nêu rõ:

1. Thuật toán tất định hay ngẫu nhiên?
2. Chi phí được lấy worst-case hay kỳ vọng?
3. Đối thủ được phép biết những gì?
4. Chuỗi yêu cầu có bị giới hạn bởi điều kiện nào không?

Không nên so sánh hai competitive ratio nếu chúng được chứng minh trong các mô hình đối thủ khác nhau.

## 9. Amortized analysis không phải average-case

Một thao tác riêng lẻ có thể rất đắt nhưng chuỗi thao tác vẫn có chi phí trung bình khấu hao nhỏ.

Ví dụ, mảng động đôi khi phải cấp phát vùng nhớ mới và sao chép toàn bộ phần tử. Một lần append có thể tốn \(O(n)\), nhưng nếu tăng dung lượng theo hệ số hằng, tổng chi phí của \(m\) lần append là \(O(m)\), tức \(O(1)\) khấu hao mỗi lần.

Kết quả này không dựa trên xác suất của workload. Nó áp dụng cho mọi chuỗi append hợp lệ.

Ngược lại:

- Average-case cần phân phối đầu vào.
- Expected analysis cần nguồn ngẫu nhiên.
- Competitive analysis so sánh online với offline trên cùng chuỗi.
- Amortized analysis chặn tổng chi phí của một chuỗi thao tác.

Trong hệ thống trực tuyến, các bảo đảm này có thể được dùng đồng thời. Ví dụ, một thao tác cập nhật cache có thể có chi phí khấu hao nhỏ, trong khi chính sách thay trang được đánh giá bằng competitive ratio.

## 10. Từ competitive ratio đến dự đoán hiệu năng

Competitive ratio là tỷ lệ chi phí so với OPT. Nhưng khi vận hành hệ thống, ta còn cần các đại lượng khác:

- Throughput: số yêu cầu xử lý mỗi giây.
- Mean latency: độ trễ trung bình.
- p95/p99 latency: độ trễ ở các phân vị cao.
- Queue length: số yêu cầu đang chờ.
- Cache hit ratio: tỷ lệ truy cập cache thành công.
- Resource utilization: mức sử dụng CPU, RAM, I/O và mạng.

Một thuật toán có competitive ratio tốt về tổng số cache miss chưa chắc có p99 latency tốt nếu một số yêu cầu phải chờ I/O rất lâu.

Tương tự, tổng chi phí tốt trên cả chuỗi không có nghĩa mọi thời điểm đều đáp ứng SLA. Cần phân tích cả tổng chi phí và phân bố độ trễ theo thời gian.

## 11. Đánh giá bằng trace thực tế

Để hiểu thuật toán có phù hợp workload hay không, nên thu thập và phát lại trace yêu cầu.

Một quy trình cơ bản:

1. Thu thập chuỗi yêu cầu đại diện cho các giai đoạn tải khác nhau.
2. Loại bỏ thông tin nhạy cảm nhưng giữ đặc điểm thời gian và tần suất cần cho phân tích.
3. Tách workload theo nhóm: ổn định, bursty, lệch, ngẫu nhiên và có phase change.
4. Chạy các chính sách online trên cùng trace.
5. So sánh với một baseline đơn giản và, nếu có thể, offline OPT trên trace nhỏ.
6. Đo throughput, mean latency, p95/p99, cache miss và chi phí tài nguyên.
7. Thử tải ngoài phân phối đã quan sát để kiểm tra độ bền.
8. Lặp lại với nhiều seed hoặc nhiều trace độc lập.

Trace thực tế giúp đánh giá hiệu năng theo phân phối đã quan sát. Nó không chứng minh competitive ratio hoặc worst-case bound cho mọi chuỗi.

## 12. Ví dụ: dự đoán working set của cache

Giả sử cache có \(k\) trang và một ứng dụng thường xuyên truy cập một tập \(W\) trang.

- Nếu \(W\leq k\), sau khi nạp đủ các trang, cache có thể đạt hit ratio cao.
- Nếu \(W>k\), chính sách thay trang phải chọn trang để loại.
- Nếu working set thay đổi đột ngột, trang từng nóng có thể trở nên ít hữu ích.
- Nếu dự đoán working set quá nhỏ, cache có thể loại sớm các trang sắp cần.
- Nếu dự đoán quá lớn, cache có thể giữ nhiều trang ít được dùng và tăng áp lực bộ nhớ.

Một hệ thống có thể dự đoán working set và ưu tiên giữ trang nóng. Tuy nhiên, cần giới hạn ảnh hưởng của dự đoán sai, chẳng hạn bằng cách giữ một phần dung lượng cho chính sách LRU hoặc dùng ngưỡng tin cậy trước khi thay đổi mạnh.

Điều này tạo ra sự cân bằng giữa khai thác mẫu workload và duy trì khả năng chống chịu.

## 13. Cách trình bày một bảo đảm trực tuyến

Khi báo cáo thuật toán online, nên ghi rõ:

1. Mô hình yêu cầu và tập chuỗi hợp lệ.
2. Thuật toán có biết tương lai hay chỉ biết tiền tố đã nhận.
3. Hàm chi phí: cache miss, thời gian, số lần I/O, tiền thuê hay tài nguyên khác.
4. Định nghĩa thuật toán offline tối ưu \(OPT\).
5. Competitive ratio và hằng số cộng nếu có.
6. Thuật toán tất định hay ngẫu nhiên.
7. Loại đối thủ được giả định.
8. Phân phối workload nếu có báo cáo average/expected.
9. Độ chính xác của dự đoán và cách xử lý khi dự đoán sai.
10. Các chỉ số thực nghiệm trên trace đại diện và tải ngoài phân phối.

Một kết luận tốt có thể nêu đồng thời:

- Bảo đảm worst-case hoặc competitive ratio.
- Hiệu năng đo trên workload đại diện.
- Điều kiện khiến hai kết quả khác nhau.
- Cách hệ thống suy giảm an toàn khi dự đoán sai.

## 14. Những lỗi thường gặp

**Dùng worst-case để dự đoán thời gian trung bình.** Cận worst-case không mô tả tần suất của các chuỗi yêu cầu trong thực tế.

**Dùng average-case mà không nêu phân phối.** Trung bình chỉ có ý nghĩa khi biết các đầu vào hoặc workload được lấy từ đâu.

**Nhầm competitive ratio với thời gian chạy tuyệt đối.** Ratio so sánh với OPT trên cùng chuỗi; nó không trực tiếp cho biết số mili giây.

**So sánh hai ratio trong hai mô hình đối thủ khác nhau.** Kết quả có thể không tương đương.

**Giả định dự đoán luôn đúng.** Dự đoán cần có đánh giá sai số và cơ chế dự phòng.

**Đánh đồng amortized với average-case.** Amortized analysis không cần phân phối xác suất.

**Chỉ đo throughput.** Hệ thống có thể đạt throughput cao nhưng p99 latency vượt SLA.

**Chỉ phát lại một trace.** Một trace không đại diện cho mọi giai đoạn tải hoặc phase change.

**Dùng offline OPT như một chính sách triển khai.** OPT thường biết tương lai và chỉ là mốc so sánh.

**Bỏ qua chi phí khởi tạo và trạng thái ban đầu.** Competitive ratio trên chuỗi ngắn có thể bị ảnh hưởng bởi cache hoặc trạng thái khởi động.

## 15. Tự kiểm tra

**Câu 1.** Thuật toán online khác offline ở điểm nào?

**Gợi ý:** Online chỉ biết yêu cầu hiện tại và quá khứ; offline được biết toàn bộ chuỗi yêu cầu trước khi quyết định.

**Câu 2.** Competitive ratio \(c\) biểu diễn điều gì?

**Gợi ý:** Chi phí online bị chặn bởi \(c\) lần chi phí OPT cộng một hằng số, trên mọi chuỗi hợp lệ trong mô hình.

**Câu 3.** Vì sao competitive ratio tốt không tự động cho biết p99 latency?

**Gợi ý:** Ratio thường xét tổng chi phí trên cả chuỗi, không mô tả phân bố độ trễ của từng yêu cầu.

**Câu 4.** LRU có thể hoạt động tốt trên workload nào?

**Gợi ý:** Workload có locality thời gian và working set vừa cache thường cho tỷ lệ hit cao sau giai đoạn làm nóng.

**Câu 5.** Trong bài toán ski rental, vì sao chiến lược thuê B ngày rồi mua là 2-competitive?

**Gợi ý:** Nếu dùng không quá B ngày, chi phí bằng OPT; nếu dùng lâu hơn, chi phí là 2B trong khi OPT là B.

**Câu 6.** Amortized analysis có cần giả định xác suất của chuỗi thao tác không?

**Gợi ý:** Không. Nó chặn tổng chi phí trên mọi chuỗi thao tác hợp lệ.

**Câu 7.** Consistency và robustness của thuật toán có dự đoán khác nhau thế nào?

**Gợi ý:** Consistency đo hiệu năng khi dự đoán đúng; robustness đo bảo đảm khi dự đoán sai.

**Câu 8.** Vì sao cần phát lại nhiều trace và thử tải ngoài phân phối?

**Gợi ý:** Một trace không bao phủ mọi mẫu tải; thử ngoài phân phối giúp kiểm tra khả năng chịu phase change và dự đoán sai.

