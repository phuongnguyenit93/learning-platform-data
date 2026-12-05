# Thay trang, bộ nhớ đệm và phân tích chính sách LRU

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô hình hóa bộ nhớ đệm như một vùng lưu trữ có dung lượng hữu hạn.
- Phân biệt cache hit, cache miss và page fault.
- Giải thích vì sao chính sách thay trang cần quyết định phần tử nào bị loại khi cache đầy.
- So sánh FIFO, OPT, LRU và Clock.
- Mô phỏng LRU trên một chuỗi truy cập và đếm số lần lỗi trang.
- Cài đặt LRU bằng hash map kết hợp danh sách liên kết đôi với chi phí thao tác trung bình \(O(1)\).
- Chứng minh tính chất stack của LRU và giải thích vì sao LRU không gặp Belady anomaly.
- Phân tích LRU bằng competitive analysis khi thuật toán chỉ biết quá khứ.
- Hiểu giới hạn của LRU khi mẫu truy cập không có locality hoặc working set vượt dung lượng cache.
- Đánh giá chính sách thay trang bằng trace, miss ratio, số lần ghi và thời gian truy cập.

## 1. Bộ nhớ đệm và bài toán thay trang

Bộ nhớ đệm (cache) là vùng lưu trữ có dung lượng nhỏ hơn nhưng thường truy cập nhanh hơn tầng lưu trữ phía sau. Cache giữ bản sao của những dữ liệu có khả năng được dùng lại để tránh phải truy cập tầng chậm hơn.

Ví dụ:

- Cache CPU giữ cache line lấy từ RAM.
- Bộ đệm trang của hệ điều hành giữ các page của file hoặc bộ nhớ ảo.
- Cache cơ sở dữ liệu giữ các page dữ liệu và chỉ mục.
- Cache ứng dụng giữ kết quả hoặc đối tượng được truy cập thường xuyên.

Khi một yêu cầu truy cập dữ liệu đến:

- Nếu dữ liệu đã có trong cache, xảy ra **cache hit**.
- Nếu dữ liệu chưa có, xảy ra **cache miss**; hệ thống phải lấy dữ liệu từ tầng phía sau.
- Nếu cache còn chỗ, dữ liệu mới có thể được nạp vào.
- Nếu cache đầy, hệ thống phải chọn một mục hiện có để loại bỏ. Đây là bài toán **thay trang** hoặc thay mục cache.

Trong mô hình paging cổ điển, dữ liệu được chia thành các trang có kích thước bằng nhau. Ta phân tích chuỗi yêu cầu trang và đếm số page fault. Trong cache CPU, đơn vị thay thế thường là cache line; trong hệ điều hành, đơn vị có thể là page. Các chi tiết phần cứng khác nhau, nhưng mô hình chính sách thay thế có nhiều điểm chung.

## 2. Mô hình paging trực tuyến

Giả sử:

- Có một tập trang có thể được yêu cầu.
- Cache chứa tối đa \(k\) trang.
- Chuỗi yêu cầu là \(\sigma=(r_1,r_2,\ldots,r_m)\).
- Cache ban đầu rỗng, trừ khi bài toán quy định trạng thái ban đầu khác.

Khi yêu cầu \(r_t\) xuất hiện:

1. Nếu \(r_t\) đã nằm trong cache, yêu cầu được phục vụ bằng hit.
2. Nếu \(r_t\) chưa nằm trong cache, xảy ra fault.
3. Nếu cache chưa đầy, nạp trang mới.
4. Nếu cache đầy, chính sách thay trang chọn một trang để loại bỏ, rồi nạp trang được yêu cầu.

Một thuật toán paging là **trực tuyến (online)** nếu quyết định ở thời điểm \(t\) chỉ dựa trên trạng thái cache và các yêu cầu đã quan sát đến thời điểm đó. Nó không biết trước các yêu cầu tương lai.

Chi phí paging thường được đo bằng số lần fault:

\[
F_A(\sigma)=\text{số page fault của thuật toán }A
\]

trên chuỗi yêu cầu \(\sigma\).

Nếu mọi page fault đều có chi phí như nhau, đây là mô hình đơn giản và hữu ích. Trong hệ thống thực tế, các page có thể nằm ở các tầng khác nhau và chi phí nạp, ghi bẩn hoặc giải nén có thể khác nhau.

## 3. Cache hit, miss ratio và thời gian trung bình

Gọi:

- \(H\): số cache hit.
- \(F\): số cache miss hoặc page fault.
- \(m\): tổng số yêu cầu.

Ta có:

\[
H+F=m.
\]

Miss ratio là:

\[
\boxed{
MR=\frac Fm.
}
\]

Hit ratio là:

\[
HR=\frac Hm=1-MR.
\]

Miss ratio thấp thường là dấu hiệu cache giữ được dữ liệu hữu ích, nhưng chưa đủ để kết luận thời gian chạy thấp. Một miss có thể rất đắt nếu phải đọc từ SSD hoặc RAM từ xa.

Một mô hình thời gian trung bình đơn giản:

\[
T_{\text{avg}}
=
(1-MR)T_{\text{hit}}
+
MR\,T_{\text{miss}}.
\]

Ví dụ, nếu hit mất 1 ns, miss mất 80 ns và miss ratio là 5%:

\[
T_{\text{avg}}
=
0.95(1)+0.05(80)
=
4.95\text{ ns}.
\]

Dù chỉ 5% yêu cầu miss, thời gian trung bình gần gấp năm lần thời gian hit. Vì vậy, giảm miss ratio có thể tạo tác động lớn.

Trong hệ thống có nhiều tầng cache, cần phân biệt L1 miss, L2 miss, LLC miss và DRAM access. Một miss ở L1 có thể vẫn được phục vụ bởi L2 mà không phải truy cập RAM.

## 4. Chính sách thay trang quyết định điều gì?

Khi cache đầy và yêu cầu một trang chưa có xuất hiện, chính sách thay thế phải chọn một trang nạn nhân.

Một chính sách có thể dựa vào:

- Thứ tự trang được nạp vào.
- Thời điểm trang được truy cập gần nhất.
- Số lần trang được truy cập.
- Dự đoán thời điểm trang được dùng lại.
- Thông tin tham chiếu gần đây hoặc bit truy cập do phần cứng cung cấp.

Một chính sách tốt cố gắng giữ các trang có khả năng được yêu cầu sớm, nhưng thuật toán trực tuyến không biết tương lai chính xác.

Các chính sách tiêu biểu:

- FIFO: loại trang được nạp vào sớm nhất.
- OPT hoặc MIN: loại trang có lần dùng tiếp theo xa nhất trong tương lai.
- LRU: loại trang lâu nhất chưa được truy cập.
- LFU: ưu tiên giữ trang có tần suất truy cập cao.
- Clock hoặc Second Chance: dùng bit tham chiếu để xấp xỉ LRU với chi phí thấp.

Không có một chính sách luôn tốt nhất cho mọi chuỗi yêu cầu. Kết quả phụ thuộc locality, dung lượng cache, chi phí ghi và mẫu truy cập.

## 5. FIFO: loại trang vào trước

FIFO (First In, First Out) quản lý các trang theo thứ tự được nạp vào cache.

Khi cache đầy, FIFO loại trang đã ở trong cache lâu nhất, bất kể trang đó vừa được truy cập hay chưa.

Ví dụ với cache có 3 khung trang:

~~~text
Yêu cầu: 1, 2, 3, 1, 4

Sau 1: [1]
Sau 2: [1, 2]
Sau 3: [1, 2, 3]
Sau 1: [1, 2, 3]  (hit, thứ tự nạp không đổi)
Sau 4: [4, 2, 3]  (loại 1 vì được nạp sớm nhất)
~~~

Ưu điểm:

- Dễ cài đặt bằng hàng đợi.
- Mỗi lần nạp hoặc loại bỏ có thể thực hiện trong \(O(1)\).
- Không cần cập nhật thứ tự khi có hit.

Nhược điểm:

- Một trang được truy cập rất thường xuyên vẫn có thể bị loại nếu đã ở cache lâu.
- Thứ tự nạp không phản ánh mức độ sử dụng gần đây.
- FIFO có thể gặp Belady anomaly: tăng số khung trang đôi khi lại làm số fault tăng.

## 6. OPT: chính sách biết trước tương lai

OPT, còn gọi là MIN hoặc Belady's optimal replacement, loại trang có lần được yêu cầu tiếp theo xa nhất trong tương lai. Nếu một trang không bao giờ được yêu cầu lại, nó được ưu tiên loại.

Với cùng chuỗi yêu cầu và cùng dung lượng cache, OPT tạo số page fault nhỏ nhất trong mô hình paging có chi phí fault đồng nhất.

Lý do trực giác: khi cần giải phóng một khung, giữ các trang sẽ cần sớm hơn và loại trang lâu mới cần lại sẽ trì hoãn fault tiếp theo lâu nhất.

OPT cần biết toàn bộ chuỗi yêu cầu tương lai. Vì vậy, nó không phải chính sách trực tuyến dùng trực tiếp trong hệ thống tổng quát.

OPT vẫn rất hữu ích:

- Làm mốc dưới để đánh giá một chính sách thực tế.
- Tính khoảng cách giữa thuật toán trực tuyến và tối ưu.
- Phân tích lý thuyết và tạo baseline cho mô phỏng trace đã biết.

Khi so sánh, cần giữ cùng trạng thái ban đầu và cùng quy ước tính fault.

## 7. LRU: loại trang ít được dùng gần đây nhất

LRU (Least Recently Used) loại trang có thời điểm truy cập gần nhất xa nhất trong quá khứ.

LRU dựa trên giả định locality theo thời gian:

> Trang vừa được truy cập có khả năng được truy cập lại sớm hơn trang đã lâu không được dùng.

Mỗi lần truy cập trang:

- Nếu trang đã có trong cache, cập nhật nó thành trang vừa được dùng gần đây nhất.
- Nếu trang chưa có, xảy ra fault.
- Nếu cache đầy, loại trang ít được truy cập gần đây nhất.
- Nạp trang mới và đánh dấu nó là vừa được sử dụng.

LRU không cần biết tương lai. Nó chỉ cần duy trì thứ tự truy cập gần đây.

LRU thường phù hợp với workload có locality, chẳng hạn chương trình lặp lại trên một working set tương đối ổn định. Nó có thể kém hiệu quả khi chương trình quét một tập dữ liệu lớn một lần và làm đẩy các trang nóng ra khỏi cache.

## 8. Mô phỏng LRU với 3 khung trang

Xét chuỗi yêu cầu:

\[
1,2,3,1,4,1,2,5,1,2,3,4.
\]

Cache có dung lượng \(k=3\). Ta ghi thứ tự từ MRU đến LRU, tức trang vừa dùng nhất đứng trước.

| Bước | Yêu cầu | Kết quả | Trang bị loại | Cache sau truy cập (MRU → LRU) |
|---:|---:|---|---:|---|
| 1 | 1 | Fault | — | 1 |
| 2 | 2 | Fault | — | 2, 1 |
| 3 | 3 | Fault | — | 3, 2, 1 |
| 4 | 1 | Hit | — | 1, 3, 2 |
| 5 | 4 | Fault | 2 | 4, 1, 3 |
| 6 | 1 | Hit | — | 1, 4, 3 |
| 7 | 2 | Fault | 3 | 2, 1, 4 |
| 8 | 5 | Fault | 4 | 5, 2, 1 |
| 9 | 1 | Hit | — | 1, 5, 2 |
| 10 | 2 | Hit | — | 2, 1, 5 |
| 11 | 3 | Fault | 5 | 3, 2, 1 |
| 12 | 4 | Fault | 1 | 4, 3, 2 |

Tổng cộng:

- 8 fault.
- 4 hit.
- Miss ratio \(=8/12=2/3\).
- Hit ratio \(=4/12=1/3\).

Ví dụ này cho thấy một hit cũng làm thay đổi thứ tự LRU. Ở bước 4, trang 1 được truy cập lại nên trở thành MRU; khi trang 4 được nạp ở bước 5, trang 2 mới là trang LRU và bị loại.

## 9. Cài đặt LRU bằng hash map và danh sách liên kết đôi

Một cách cài đặt phổ biến kết hợp:

1. Hash map ánh xạ khóa trang đến nút tương ứng.
2. Danh sách liên kết đôi giữ thứ tự từ MRU đến LRU.

Cấu trúc:

~~~text
MRU
 |
 v
[page A] <-> [page B] <-> [page C]
                                  |
                                  v
                                 LRU
~~~

Khi truy cập một trang:

- Nếu hash map tìm thấy trang, tháo nút khỏi vị trí hiện tại và đưa lên đầu danh sách.
- Nếu không tìm thấy, tạo nút mới ở đầu.
- Nếu số trang vượt dung lượng, loại nút cuối danh sách và xóa khóa khỏi hash map.

Pseudocode:

~~~text
get(page):
    if page exists in map:
        node = map[page]
        remove node from list
        insert node at MRU front
        return HIT

    node = new Node(page)
    insert node at MRU front
    map[page] = node

    if size(map) > capacity:
        victim = remove LRU tail
        delete map[victim.page]

    return FAULT
~~~

Các thao tác thêm, xóa và di chuyển nút trong danh sách liên kết đôi đều là \(O(1)\). Tra cứu hash map có thời gian kỳ vọng \(O(1)\).

Do đó, mỗi yêu cầu có chi phí trung bình kỳ vọng \(O(1)\), và xử lý \(m\) yêu cầu có thời gian kỳ vọng \(O(m)\).

Trong trường hợp xấu nhất của hash table, tra cứu có thể chậm hơn; cận \(O(1)\) thường được hiểu là trung bình hoặc kỳ vọng dưới giả định hash phù hợp.

## 10. Vì sao danh sách liên kết đôi cần thiết?

Danh sách liên kết đơn có thể thêm nút vào đầu trong \(O(1)\), nhưng để xóa một nút bất kỳ khi biết trực tiếp nút đó, ta vẫn cần tìm nút đứng trước nó.

Danh sách liên kết đôi lưu cả con trỏ trước và sau:

- Có thể tháo một nút khỏi bất kỳ vị trí nào trong \(O(1)\).
- Có thể đưa nút đó lên đầu trong \(O(1)\).
- Có thể loại nút cuối trong \(O(1)\).

Hash map giúp tìm đúng nút trong kỳ vọng \(O(1)\). Hai cấu trúc phối hợp để đạt chi phí cập nhật LRU thấp.

Một số triển khai dùng sentinel head và tail để giảm số trường hợp đặc biệt khi danh sách rỗng hoặc chỉ có một phần tử.

## 11. Chi phí bộ nhớ của LRU

LRU cần lưu nhiều metadata hơn một hàng đợi FIFO đơn giản.

Với \(k\) trang trong cache, cấu trúc thường cần:

- \(O(k)\) mục trong hash map.
- \(O(k)\) nút danh sách.
- Hai con trỏ liên kết cho mỗi nút.
- Khóa trang và có thể thêm timestamp hoặc metadata khác.

Do đó, dung lượng metadata là \(O(k)\), nhưng hằng số có thể đáng kể so với chỉ lưu một hàng đợi trang.

Trong cache phần cứng có số dòng lớn và yêu cầu tốc độ rất cao, cập nhật chính xác thứ tự LRU cho mọi truy cập có thể tốn nhiều bit trạng thái và logic. Vì vậy, nhiều cache dùng pseudo-LRU hoặc chính sách gần đúng.

## 12. Stack property của LRU

LRU có tính chất stack (stack property).

Xét hai cache LRU chạy trên cùng chuỗi yêu cầu, cùng trạng thái ban đầu rỗng, nhưng có dung lượng \(k\) và \(k+1\).

Tại mọi thời điểm, tập trang trong cache nhỏ là tập con của tập trang trong cache lớn:

\[
\boxed{
C_k(t)\subseteq C_{k+1}(t).
}
\]

Trực giác: LRU xếp các trang theo thứ tự thời điểm truy cập gần nhất. Cache dung lượng \(k\) giữ \(k\) trang đứng đầu trong thứ tự đó; cache dung lượng \(k+1\) giữ thêm một trang ít gần đây hơn.

Vì vậy, tăng dung lượng cache không thể làm một trang đang được giữ trong cache nhỏ biến mất khỏi cache lớn.

Hệ quả:

\[
F_{\text{LRU}}(k+1)\leq F_{\text{LRU}}(k).
\]

Tăng số khung trang không làm tăng số fault của LRU trên cùng chuỗi yêu cầu và cùng quy ước ban đầu.

## 13. Belady anomaly và tính chất stack

Belady anomaly là hiện tượng một số chính sách thay trang có thể tạo nhiều page fault hơn khi được cấp nhiều khung trang hơn.

FIFO có thể gặp hiện tượng này vì thứ tự vào cache không bảo đảm tập trang của cache nhỏ luôn là tập con của cache lớn.

LRU không gặp Belady anomaly trong mô hình paging chuẩn vì có stack property.

OPT cũng có stack property trong mô hình thay trang chuẩn.

Điều này không có nghĩa LRU luôn tạo ít fault hơn FIFO trên mọi chuỗi. Nó chỉ có nghĩa khi so sánh LRU với chính LRU trên cùng chuỗi, tăng dung lượng cache không làm số fault tăng.

## 14. LRU và competitive analysis

Một thuật toán trực tuyến không biết các yêu cầu tương lai. Competitive analysis so sánh chi phí của thuật toán trực tuyến với một thuật toán tối ưu ngoại tuyến biết trước toàn bộ chuỗi.

Gọi:

- \(A(\sigma)\): số fault của thuật toán trực tuyến \(A\) trên chuỗi \(\sigma\).
- \(OPT(\sigma)\): số fault tối thiểu của thuật toán ngoại tuyến với cùng dung lượng cache.

Thuật toán \(A\) là \(c\)-competitive nếu tồn tại hằng số cộng \(b\), không phụ thuộc chuỗi yêu cầu, sao cho:

\[
A(\sigma)\leq c\,OPT(\sigma)+b.
\]

Hằng số cộng cho phép bỏ qua ảnh hưởng khởi tạo hoặc trạng thái ban đầu.

Trong mô hình paging chuẩn với cache chứa \(k\) trang, LRU là \(k\)-competitive:

\[
\boxed{
F_{\text{LRU}}(\sigma)
\leq
kF_{\text{OPT}}(\sigma)+b.
}
\]

Kết quả này cho biết LRU không thể tệ hơn OPT quá một hệ số tỷ lệ \(k\), ngoài hằng số cộng.

## 15. Trực giác của phân tích cạnh tranh LRU

Một cách phân tích tiêu biểu chia chuỗi yêu cầu thành các phase. Mỗi phase là một đoạn tối đa chứa không quá \(k\) trang khác nhau.

Trong một phase, LRU có thể fault tối đa \(k\) lần vì chỉ có tối đa \(k\) trang khác nhau được yêu cầu trong đoạn đó.

Thuật toán tối ưu cũng phải trả chi phí fault trong các phase liên tiếp khi tập trang yêu cầu thay đổi và dung lượng chỉ là \(k\). Phân tích theo phase cho phép đối chiếu số fault của LRU với số fault mà OPT buộc phải chịu.

Từ đó suy ra hệ số cạnh tranh \(k\), với hằng số cộng để xử lý phase đầu và trạng thái ban đầu.

Ý nghĩa của kết quả không phải LRU luôn gần OPT chỉ một vài fault. Khi \(k\) lớn, hệ số cạnh tranh vẫn có thể lớn. Competitive ratio là bảo đảm worst-case trên mọi chuỗi, không phải dự đoán miss ratio trung bình của một workload cụ thể.

## 16. Ví dụ vì sao LRU có thể không tốt

LRU dựa vào recency, nhưng recency không phải lúc nào cũng dự đoán lần truy cập tiếp theo.

Một ví dụ là quét tuần tự một tập gồm \(k+1\) trang khi cache chỉ giữ được \(k\) trang, rồi lặp lại chuỗi đó.

Mỗi lần yêu cầu trang kế tiếp, trang cần dùng có thể vừa bị loại trong vòng trước. LRU có thể fault gần như ở mọi yêu cầu.

Một workload khác có thể liên tục truy cập một nhóm nhỏ trang nóng xen giữa các lần quét dữ liệu lớn. Nếu quét dữ liệu làm đẩy các trang nóng ra khỏi cache, LRU có thể chịu scan pollution.

Trong các tình huống này, chính sách có khả năng nhận diện tần suất, phân biệt dữ liệu quét một lần hoặc bảo vệ working set nóng có thể tốt hơn.

## 17. LRU, LFU và FIFO

| Chính sách | Thông tin dùng để quyết định | Ưu điểm | Hạn chế |
|---|---|---|---|
| FIFO | Thứ tự nạp vào | Đơn giản, chi phí cập nhật thấp | Bỏ qua lần truy cập gần đây |
| LRU | Thời điểm dùng gần nhất | Khai thác locality theo thời gian | Có thể bị scan pollution; cập nhật metadata mỗi hit |
| LFU | Tần suất truy cập | Giữ mục được dùng nhiều | Trang từng nóng có thể ở lại quá lâu; cần xử lý aging |
| OPT | Lần dùng tiếp theo trong tương lai | Tối ưu số fault cho trace đã biết | Không trực tuyến |
| Clock | Bit tham chiếu và con trỏ vòng | Xấp xỉ LRU với chi phí thấp | Không duy trì thứ tự recency chính xác |

LFU (Least Frequently Used) loại mục có tần suất truy cập thấp nhất. Nó có thể giữ lại trang từng rất nóng dù hiện tại không còn được dùng, nên thường cần cơ chế aging hoặc giảm trọng số lịch sử.

FIFO chỉ quan tâm thời điểm nạp, còn LRU quan tâm thời điểm truy cập gần nhất. Hai thứ tự này có thể rất khác nhau.

## 18. Clock và Second Chance

Clock là một chính sách gần đúng LRU, thường được mô tả bằng một vòng các khung trang và một con trỏ.

Mỗi khung có bit tham chiếu \(R\):

- Khi trang được truy cập, đặt \(R=1\).
- Khi cần thay trang, kiểm tra khung tại vị trí con trỏ.
- Nếu \(R=0\), chọn khung đó làm nạn nhân.
- Nếu \(R=1\), đặt \(R=0\), cho trang thêm một cơ hội và chuyển con trỏ sang khung kế tiếp.

Pseudocode khái niệm:

~~~text
chooseVictim():
    while true:
        frame = frames[hand]

        if frame.referenceBit == 0:
            victim = frame
            hand = next(hand)
            return victim

        frame.referenceBit = 0
        hand = next(hand)
~~~

Clock không cần cập nhật danh sách thứ tự recency chính xác sau mỗi hit. Nó dùng bit tham chiếu để xấp xỉ việc trang đã được dùng gần đây hay chưa.

Trong trường hợp xấu, con trỏ có thể quét qua nhiều khung trước khi tìm được nạn nhân. Nhưng chi phí trung bình thường thấp và phù hợp với hệ thống quản lý nhiều trang.

## 19. Reuse distance và hit của LRU

Reuse distance (khoảng cách tái sử dụng) của một lần truy cập là số trang khác nhau được truy cập kể từ lần truy cập trước đó của cùng trang.

Với cache LRU có dung lượng \(k\), một truy cập là hit nếu reuse distance nhỏ hơn \(k\), giả sử trang đã từng được truy cập và cache ban đầu rỗng.

Ví dụ:

~~~text
A, B, C, A
~~~

Giữa hai lần truy cập A có hai trang khác nhau: B và C. Reuse distance của A là 2.

- Với cache 3 trang, A vẫn có thể nằm trong cache: hit.
- Với cache 2 trang, A đã bị đẩy khỏi stack: fault.

Reuse distance giúp xây dựng miss ratio theo nhiều dung lượng cache từ cùng một trace, không cần mô phỏng lại mọi dung lượng từ đầu nếu đã thu thập được histogram khoảng cách.

## 20. Working set và thrashing

Working set là tập trang được sử dụng trong một cửa sổ thời gian gần đây.

Nếu working set có \(w\) trang khác nhau:

- Cache có ít nhất \(w\) khung có thể giữ phần lớn working set.
- Cache nhỏ hơn \(w\) có thể liên tục thay trang.
- Khi nhiều tiến trình cùng tranh chấp RAM, working set tổng có thể vượt số khung vật lý được cấp.

Thrashing xảy ra khi hệ thống dành quá nhiều thời gian xử lý page fault và thay trang thay vì thực hiện công việc hữu ích.

Một số dấu hiệu:

- Page fault tăng mạnh.
- Thời gian chờ I/O tăng.
- CPU utilization có thể giảm dù hệ thống bận.
- Các trang liên tục bị nạp rồi lại bị loại.
- Tăng tải thêm có thể làm throughput giảm.

LRU hoặc chính sách gần đúng có thể hỗ trợ duy trì working set, nhưng không thể khắc phục việc tổng working set vượt quá RAM nếu hệ thống không giảm mức đa chương trình hoặc điều chỉnh phân bổ bộ nhớ.

## 21. LRU trong cache phần cứng

Cache CPU thường có tổ chức theo set và associativity.

Một địa chỉ ánh xạ đến một set; trong set đó có một số way chứa các cache line có thể thay thế lẫn nhau.

LRU lý tưởng trong một set \(a\)-way cần biết thứ tự truy cập gần đây của tối đa \(a\) line. Khi associativity lớn, cập nhật chính xác thứ tự có thể cần nhiều metadata và logic.

Do đó, phần cứng có thể dùng:

- Tree-PLRU (pseudo-LRU).
- Bit tham chiếu.
- Chính sách dựa trên tuổi gần đúng.
- Random replacement.
- Chính sách thích ứng theo loại truy cập.

Không nên giả định mọi CPU dùng exact LRU. Khi phân tích cache miss phần cứng, cần xem tài liệu kiến trúc hoặc bộ đếm hiệu năng của hệ thống cụ thể.

## 22. LRU trong hệ điều hành và bộ đệm file

Hệ điều hành có thể quản lý page cache cho dữ liệu file và các trang bộ nhớ.

Một page có thể được đánh dấu đã tham chiếu hoặc đã sửa đổi (dirty). Khi loại page:

- Page sạch có thể được loại mà không cần ghi lại.
- Page bẩn có thể cần ghi xuống thiết bị trước khi tái sử dụng khung.
- Page đang được ghim hoặc dùng cho I/O có thể chưa được phép loại.

Vì vậy, chính sách thực tế không chỉ tối thiểu hóa số page fault. Nó còn phải xem chi phí ghi, khả năng thu hồi trang, I/O đang chờ và tính công bằng giữa tiến trình.

Nhiều hệ điều hành dùng các danh sách hoặc bộ đếm tham chiếu để xấp xỉ recency thay vì duy trì một danh sách LRU chính xác cho mọi trang ở mọi thời điểm.

## 23. Các biến thể chống scan pollution

Một lần quét lớn có thể đẩy các mục nóng ra khỏi cache. Một số biến thể cố gắng phân biệt truy cập mới, truy cập lặp lại và truy cập có tần suất cao.

Ví dụ:

- **LRU-K:** dùng thời điểm của \(K\) lần truy cập gần nhất để đánh giá mức tái sử dụng.
- **2Q:** dùng nhiều hàng đợi để phân biệt mục vừa vào cache với mục đã được tái sử dụng.
- **ARC:** thích ứng giữa các nhóm recency và frequency.
- **Segmented LRU:** chia cache thành các vùng để kiểm soát mục mới và mục đã được dùng lại.

Các biến thể này có metadata và logic phức tạp hơn. Chúng có thể cải thiện một số workload nhưng không đảm bảo thắng LRU trên mọi chuỗi.

Khi chọn chính sách, nên dùng trace đại diện và so sánh miss ratio, số lần ghi, độ trễ và chi phí quản lý.

## 24. Mô phỏng chính sách thay trang

Một trình mô phỏng có thể nhận:

- Chuỗi trang.
- Dung lượng cache.
- Chính sách thay thế.
- Trạng thái cache ban đầu.

Pseudocode mô phỏng LRU đơn giản bằng thứ tự danh sách:

~~~text
simulateLRU(requests, capacity):
    cache = empty list
    faults = 0

    for page in requests:
        if page is in cache:
            remove page from cache
            insert page at front
        else:
            faults = faults + 1

            if size(cache) == capacity:
                remove last page

            insert page at front

    return faults
~~~

Cách dùng danh sách thuần có thể tốn \(O(k)\) để tìm và xóa một trang. Nó phù hợp để giải thích hoặc mô phỏng cache nhỏ.

Triển khai hiệu năng cao dùng hash map và danh sách liên kết đôi để có chi phí kỳ vọng \(O(1)\) cho mỗi yêu cầu.

## 25. So sánh LRU với OPT trên trace

Với chuỗi:

\[
1,2,3,1,4,1,2,5,1,2,3,4
\]

và cache 3 trang:

- LRU có 8 fault theo mô phỏng ở trên.
- OPT có thể có 7 fault bằng cách loại trang có lần dùng tiếp theo xa nhất.

OPT dùng thông tin tương lai nên có thể chọn nạn nhân tốt hơn trong trace đã biết.

Chênh lệch một fault trong ví dụ này không chứng minh LRU luôn gần OPT theo tỷ lệ nhỏ. Competitive analysis đưa ra bảo đảm worst-case cho mọi chuỗi; còn một trace cụ thể chỉ phản ánh workload đó.

## 26. Đánh giá chính sách bằng trace

Một thí nghiệm thay trang nên ghi:

- Số yêu cầu tổng.
- Số trang khác nhau.
- Dung lượng cache.
- Số hit và fault.
- Miss ratio.
- Số trang bị thay.
- Số lần ghi trang bẩn nếu có.
- Chi phí metadata của chính sách.
- Thời gian mô phỏng hoặc thời gian truy cập thực tế.

Nên thử nhiều loại trace:

1. Lặp lại một working set nhỏ.
2. Quét tuần tự một tập lớn.
3. Truy cập ngẫu nhiên đồng đều.
4. Truy cập theo phân phối lệch, có một số trang nóng.
5. Thay đổi working set theo từng giai đoạn.
6. Chuỗi có pha nóng xen giữa scan dài.

Cần chạy cùng trace và cùng dung lượng cache cho mọi chính sách. Nếu cache ban đầu không rỗng, trạng thái ban đầu phải được thống nhất.

## 27. Quy trình chọn chính sách cache

Khi thiết kế hoặc đánh giá cache, hãy thực hiện:

1. Xác định đơn vị thay thế: page, cache line, block hay đối tượng.
2. Xác định dung lượng cache và trạng thái khởi tạo.
3. Thu thập chuỗi yêu cầu đại diện.
4. Tính hit ratio và miss ratio của chính sách hiện tại.
5. Dùng OPT trên trace đã biết làm mốc tham chiếu nếu phù hợp.
6. Mô phỏng FIFO, LRU và các chính sách gần đúng.
7. Kiểm tra working set và reuse distance.
8. Xem xét chi phí ghi khi loại mục bẩn.
9. Đo metadata và chi phí cập nhật chính sách.
10. Kiểm tra scan pollution và thrashing.
11. Thử nhiều dung lượng cache để xem quan hệ giữa capacity và faults.
12. Dùng stack property để kiểm tra kết quả LRU.
13. Đánh giá thời gian thực tế, không chỉ số fault.
14. Chọn chính sách phù hợp với workload và ràng buộc hệ thống.

## 28. Những lỗi thường gặp

- **Nhầm cache miss với page fault trong mọi hệ thống.** Page fault là khái niệm quản lý trang; cache miss có thể xảy ra ở nhiều tầng khác.
- **Coi LRU là biết trước tương lai.** LRU chỉ dùng lịch sử truy cập.
- **Coi OPT là chính sách có thể triển khai trực tiếp.** OPT cần biết chuỗi yêu cầu tương lai.
- **Không cập nhật recency khi hit.** Đây là lỗi làm sai mô phỏng LRU.
- **Dùng FIFO rồi kết luận về LRU.** Hai chính sách có quy tắc thay thế khác nhau.
- **Cho rằng tăng cache luôn giảm fault với mọi chính sách.** FIFO có thể gặp Belady anomaly; LRU có stack property.
- **Cho rằng LRU luôn tối ưu.** LRU không đạt số fault tối thiểu trên mọi trace.
- **Bỏ qua chi phí metadata.** Exact LRU cần cập nhật trạng thái trên mỗi hit.
- **Không xử lý khóa trùng hoặc trang bẩn.** Hệ thống thật có thể phải xét write-back và chi phí I/O.
- **Chỉ thử một trace.** Một workload duy nhất không đại diện mọi mẫu truy cập.
- **Chỉ tối ưu miss ratio.** Thời gian miss, số lần ghi và chi phí cập nhật chính sách cũng quan trọng.
- **Bỏ qua working set.** Nếu working set vượt dung lượng cache, thay trang liên tục có thể xảy ra dù chính sách được cài đặt đúng.

## 29. Tự kiểm tra

### Câu 1

Cache có 3 khung và chính sách LRU. Với chuỗi \(1,2,3,1,4\), trang nào bị loại khi yêu cầu 4 xuất hiện?

**Đáp án:** Trang 2. Sau yêu cầu 1 ở bước 4, thứ tự MRU đến LRU là 1, 3, 2; vì vậy trang 2 là trang ít được dùng gần đây nhất.

### Câu 2

LRU quyết định trang nạn nhân dựa trên thông tin nào?

**Đáp án:** Thời điểm truy cập gần nhất trong quá khứ. Trang lâu nhất chưa được truy cập bị loại.

### Câu 3

Vì sao OPT không phải thuật toán trực tuyến?

**Đáp án:** OPT chọn trang có lần dùng tiếp theo xa nhất, nên cần biết các yêu cầu trong tương lai.

### Câu 4

Cấu trúc dữ liệu nào giúp cài đặt LRU với chi phí kỳ vọng \(O(1)\) cho mỗi yêu cầu?

**Đáp án:** Hash map để tìm nút theo khóa và danh sách liên kết đôi để di chuyển nút lên MRU hoặc loại nút LRU trong \(O(1)\).

### Câu 5

Stack property của LRU phát biểu điều gì?

**Đáp án:** Với cùng chuỗi yêu cầu và trạng thái ban đầu rỗng, tập trang của cache LRU dung lượng \(k\) luôn là tập con của cache LRU dung lượng \(k+1\). Vì vậy tăng dung lượng không làm số fault tăng.

### Câu 6

Vì sao một lần quét dữ liệu lớn có thể làm LRU đẩy các trang nóng ra khỏi cache?

**Đáp án:** Mỗi trang được quét trở thành mới được dùng gần đây. Nếu số trang quét lớn hơn dung lượng cache, chúng có thể lần lượt đẩy các trang nóng ít được truy cập trong lúc quét ra khỏi cache.

## Kết luận

Thay trang là quyết định chọn dữ liệu bị loại khi cache đầy. FIFO dựa vào thứ tự nạp, OPT dựa vào tương lai và là mốc tối ưu ngoại tuyến, còn LRU loại trang lâu nhất chưa được truy cập. LRU tận dụng locality theo thời gian và có thể được cài đặt với hash map cùng danh sách liên kết đôi, đạt chi phí kỳ vọng \(O(1)\) cho mỗi yêu cầu. Tính chất stack bảo đảm tăng dung lượng cache không làm số fault của LRU tăng; trong mô hình paging chuẩn, LRU còn có bảo đảm cạnh tranh \(k\)-competitive so với OPT khi cache chứa \(k\) trang. Tuy vậy, LRU có thể chịu scan pollution, working set vượt cache hoặc chi phí metadata cao. Việc chọn chính sách cần dựa trên trace thực tế, miss ratio, chi phí ghi, dung lượng, locality và thời gian truy cập ở từng tầng bộ nhớ.
