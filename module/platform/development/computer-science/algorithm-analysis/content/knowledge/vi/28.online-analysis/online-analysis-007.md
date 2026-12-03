# Thay trang, bộ nhớ đệm và phân tích chính sách LRU

Khi bộ nhớ đệm chỉ chứa được một phần dữ liệu, hệ thống phải quyết định dữ liệu nào được giữ lại và dữ liệu nào bị thay thế khi có yêu cầu mới. Quyết định này ảnh hưởng trực tiếp đến số lần phải đọc dữ liệu từ tầng lưu trữ chậm.

LRU (Least Recently Used) là chính sách thay thế loại bỏ trang hoặc khối dữ liệu ít được sử dụng gần đây nhất. LRU khai thác tính cục bộ theo thời gian: dữ liệu vừa được truy cập có xu hướng sớm được truy cập lại. Vì thuật toán chỉ dựa vào lịch sử đã quan sát, LRU là một thuật toán trực tuyến và có thể được đánh giá bằng phân tích cạnh tranh so với thuật toán tối ưu biết trước tương lai.

## 1. Bài toán thay trang và bộ nhớ đệm

Giả sử hệ thống có một bộ nhớ đệm chứa tối đa K trang. Một chuỗi yêu cầu lần lượt gọi các trang dữ liệu:

\[
\sigma=(p_1,p_2,\ldots,p_T)
\]

Khi một trang được yêu cầu:

- Nếu trang đã có trong cache, xảy ra **cache hit**.
- Nếu trang chưa có, xảy ra **cache miss** hoặc **page fault**; hệ thống phải nạp trang từ tầng lưu trữ chậm.
- Nếu cache đã đầy, hệ thống phải chọn một trang để loại bỏ trước khi nạp trang mới.

Trong mô hình cơ bản, mọi trang có kích thước và chi phí nạp như nhau. Chi phí được đo bằng số lần cache miss hoặc số lần nạp trang. Hệ thống thực tế có thể có thêm chi phí ghi lại trang bẩn, cấp phát, đồng bộ hoặc truyền dữ liệu.

Bài toán chính sách thay thế là chọn trang nào sẽ bị loại bỏ khi cache đầy. Nếu loại bỏ một trang sắp được dùng lại, hệ thống có thể phải nạp lại nó ngay sau đó. Nếu loại bỏ một trang ít khi được dùng, chi phí tương lai có thể thấp hơn.

## 2. Thuật toán trực tuyến và thuật toán ngoại tuyến

Một thuật toán **trực tuyến (online)** phải quyết định dựa trên thông tin đã quan sát đến thời điểm hiện tại. Khi nhận yêu cầu trang mới, nó không biết chắc các yêu cầu tiếp theo là gì.

Một thuật toán **ngoại tuyến (offline)** được biết toàn bộ chuỗi yêu cầu trước khi quyết định. Nó có thể sử dụng thông tin tương lai để chọn trang cần loại bỏ.

Trong bài toán thay trang:

- LRU là thuật toán trực tuyến vì nó chỉ cần thứ tự truy cập gần đây.
- OPT hoặc MIN là thuật toán ngoại tuyến, loại bỏ trang có lần sử dụng tiếp theo xa nhất trong tương lai.

OPT là chuẩn so sánh lý thuyết cho mô hình thay trang với các trang có chi phí như nhau. Hệ thống thực tế không thể triển khai OPT chính xác nếu không biết trước chuỗi yêu cầu, nhưng cận của OPT giúp đánh giá chất lượng thuật toán trực tuyến.

## 3. Nguyên tắc LRU

LRU duy trì thứ tự các trang theo thời điểm truy cập gần nhất:

- Trang vừa được truy cập nằm ở đầu danh sách, tức là **most recently used**.
- Trang lâu nhất chưa được truy cập nằm ở cuối danh sách, tức là **least recently used**.

Khi có yêu cầu:

1. Nếu trang đã ở trong cache, chuyển trang đó lên đầu danh sách.
2. Nếu trang chưa có và cache còn chỗ, nạp trang rồi đưa lên đầu.
3. Nếu trang chưa có và cache đầy, loại bỏ trang ở cuối danh sách, nạp trang mới và đưa trang mới lên đầu.

LRU không dự đoán chính xác tương lai. Nó dùng lịch sử gần đây làm tín hiệu để ước lượng khả năng tái sử dụng.

## 4. Ví dụ LRU với cache có hai khung

Giả sử cache chứa tối đa K = 2 trang và chuỗi yêu cầu là:

\[
A,\ B,\ A,\ C,\ A,\ B
\]

Ta ghi thứ tự cache từ trang mới được dùng gần nhất đến trang lâu nhất chưa được dùng:

| Yêu cầu | Kết quả | Cache sau thao tác (mới → cũ) | Trang bị loại |
|---|---|---|---|
| A | Miss | A | — |
| B | Miss | B, A | — |
| A | Hit | A, B | — |
| C | Miss | C, A | B |
| A | Hit | A, C | — |
| B | Miss | B, A | C |

Tổng cộng có 4 cache miss và 2 cache hit.

Khi C được yêu cầu, B là trang lâu nhất chưa được dùng nên bị loại. Sau đó A được truy cập lại, nên A trở thành trang mới nhất. Khi B xuất hiện lần cuối, C là trang ít được dùng gần đây nhất và bị thay thế.

Ví dụ cho thấy cùng một cache có thể có số lần nạp khác nhau tùy chính sách thay thế.

## 5. So sánh LRU với FIFO và OPT

Ba chính sách thường được dùng làm mốc so sánh:

| Chính sách | Quy tắc thay thế | Thông tin cần dùng |
|---|---|---|
| FIFO | Loại trang được nạp vào cache sớm nhất | Thứ tự nạp |
| LRU | Loại trang lâu nhất chưa được truy cập | Lịch sử truy cập gần đây |
| OPT/MIN | Loại trang có lần dùng tiếp theo xa nhất | Toàn bộ tương lai |

FIFO đơn giản nhưng không xem xét trang có vừa được sử dụng lại hay không. LRU lưu thông tin recency nên thường khai thác tốt tính cục bộ thời gian.

OPT có số lỗi trang nhỏ nhất trên một chuỗi yêu cầu đã biết, nhưng cần thông tin tương lai nên chủ yếu dùng làm chuẩn lý thuyết.

Với chuỗi yêu cầu A, B, A, C, A, B và cache hai trang, LRU có 4 lỗi trang. FIFO có 5 lỗi trang vì sau khi nạp C, nó loại A dù A vừa được truy cập gần đó. OPT có thể biết trước yêu cầu tiếp theo và chọn trang có lần dùng lại xa nhất.

## 6. Giả mã và cài đặt LRU

Một cách cài đặt phổ biến kết hợp bảng băm và danh sách liên kết đôi:

- Bảng băm ánh xạ khóa trang sang nút trong danh sách.
- Danh sách liên kết đôi duy trì thứ tự từ mới nhất đến cũ nhất.
- Đầu danh sách là trang vừa được dùng gần đây nhất.
- Cuối danh sách là trang cần loại bỏ tiếp theo.

Giả mã:

~~~text
LRU.request(page):
    if page exists in map:
        node = map[page]
        move node to front
        return HIT

    if cache is full:
        victim = remove tail
        delete map[victim.page]

    node = new node(page)
    insert node at front
    map[page] = node
    return MISS
~~~

Tra cứu bảng băm có chi phí O(1) kỳ vọng. Di chuyển một nút đã biết vị trí trong danh sách liên kết đôi, thêm nút mới hoặc loại bỏ nút cuối đều có chi phí O(1).

Vì vậy, mỗi yêu cầu có chi phí O(1) kỳ vọng và bộ nhớ phụ O(K) cho K trang đang lưu. Cận này giả định bảng băm có hiệu năng kỳ vọng O(1) và thao tác nạp trang không được tính vào phần quản lý cấu trúc dữ liệu.

## 7. Tính cục bộ theo thời gian và working set

LRU hoạt động tốt khi chương trình có tính cục bộ theo thời gian: trang vừa được dùng có khả năng sớm được dùng lại.

Một khái niệm liên quan là **working set**. Với một cửa sổ Δ yêu cầu gần nhất, working set là tập các trang khác nhau xuất hiện trong cửa sổ đó.

Nếu working set có kích thước nhỏ hơn hoặc bằng K, cache K trang có khả năng giữ phần lớn dữ liệu đang hoạt động. Khi working set lớn hơn K trong thời gian dài, một số trang cần thiết sẽ liên tục bị thay thế, gây ra thrashing.

Ví dụ, một chương trình lặp lại trên một tập nhỏ các trang có thể đạt tỷ lệ hit cao sau khi nạp dữ liệu ban đầu. Một chương trình quét liên tục qua một vùng dữ liệu lớn hơn nhiều so với cache có thể tạo ra nhiều miss dù truy cập theo thứ tự đều đặn.

LRU phản ứng với sự thay đổi working set bằng cách ưu tiên các trang được dùng gần đây.

## 8. Phân tích cạnh tranh

Phân tích cạnh tranh đánh giá thuật toán trực tuyến bằng cách so sánh chi phí của nó với thuật toán ngoại tuyến tối ưu trên cùng chuỗi yêu cầu.

Gọi:

- \(C_A(\sigma)\) là số lỗi trang của thuật toán A trên chuỗi σ.
- \(C_{OPT}(\sigma)\) là số lỗi trang tối thiểu của thuật toán biết trước toàn bộ chuỗi.
- K là số trang cache có thể chứa.

Một thuật toán A là c-competitive nếu tồn tại một hằng số phụ thuộc K sao cho:

\[
C_A(\sigma)\leq c\,C_{OPT}(\sigma)+\alpha
\]

với mọi chuỗi yêu cầu σ. \(\alpha\) là hằng số cộng, thường phụ thuộc trạng thái cache ban đầu và K nhưng không tăng theo độ dài chuỗi.

Cận cạnh tranh không nói thuật toán luôn có số lỗi trang gần OPT trên từng đoạn ngắn. Nó giới hạn tỷ lệ chi phí trên mọi chuỗi đủ dài, cho phép một phần chi phí khởi động cố định.

## 9. LRU là K-competitive

Trong mô hình paging chuẩn với K khung cache có kích thước bằng nhau, LRU là K-competitive:

\[
C_{LRU}(\sigma)
\leq K\,C_{OPT}(\sigma)+O(K)
\]

Kết quả này nói rằng số lỗi trang của LRU không vượt quá K lần số lỗi của OPT, ngoài một phần chi phí khởi động phụ thuộc K.

Ý tưởng của chứng minh dựa trên việc một lần LRU phải nạp lại trang p chỉ xảy ra sau khi đã có đủ K trang khác nhau được truy cập kể từ lần gần nhất p được dùng. Trong khoảng đó, thuật toán ngoại tuyến với K khung cũng phải trả ít nhất một lỗi trang để giữ hoặc nạp các trang cạnh tranh. Một lập luận đánh dấu và tính phí cho các khoảng yêu cầu này cho thấy mỗi lỗi của OPT có thể được dùng để trả cho không quá K lỗi của LRU.

Trong mô hình paging chuẩn, K cũng là cận dưới cạnh tranh cho mọi thuật toán trực tuyến xác định trên một tập trang đủ lớn. Vì vậy, bảo đảm K-competitive của LRU là tối ưu theo bậc trong lớp thuật toán xác định.

## 10. Tính chất stack của LRU

LRU có **tính chất stack**: với cùng một chuỗi yêu cầu, tập trang nằm trong cache có sức chứa K luôn là tập con của tập trang nằm trong cache có sức chứa K + 1.

Có thể hình dung LRU duy trì một danh sách toàn cục các trang theo thứ tự recency. Cache K trang giữ K phần tử đầu danh sách; cache K + 1 trang giữ K + 1 phần tử đầu.

Hệ quả là khi tăng dung lượng cache, số lỗi trang của LRU không tăng. Đây là tính chất hữu ích khi đánh giá hiệu quả của việc mở rộng bộ nhớ đệm.

FIFO không có tính chất stack. Với một số chuỗi yêu cầu, tăng số khung FIFO có thể làm số lỗi trang tăng; hiện tượng đó được gọi là Belady's anomaly.

## 11. LRU và hiện tượng Belady

Một chuỗi yêu cầu kinh điển để minh họa Belady's anomaly của FIFO là:

\[
1,2,3,4,1,2,5,1,2,3,4,5
\]

Với FIFO:

- Cache 3 khung có 9 lỗi trang.
- Cache 4 khung có 10 lỗi trang.

Tăng dung lượng cache nhưng số lỗi trang lại tăng.

LRU không gặp hiện tượng này nhờ tính chất stack: cache K trang luôn là tập con của cache K + 1 trang trên cùng chuỗi yêu cầu. Vì thế, tăng dung lượng cache không thể làm số lỗi trang LRU tăng.

Tính chất này không có nghĩa LRU luôn đạt số lỗi trang tối thiểu trên mọi chuỗi. OPT vẫn có thể tốt hơn vì biết trước tương lai.

## 12. Điểm yếu của LRU và các biến thể

LRU dựa trên giả định rằng trang được dùng gần đây có khả năng được dùng lại. Giả định này không luôn đúng.

Một ví dụ là **sequential scan**: chương trình đọc một vùng dữ liệu rất lớn đúng một lần. Các trang mới liên tục được đưa vào cache và có thể đẩy các trang nóng đang được nhiều luồng khác sử dụng ra ngoài. Hiện tượng này thường được gọi là scan pollution.

Một số biến thể nhằm giảm vấn đề:

- **LRU-K:** theo dõi K lần truy cập gần nhất để phân biệt trang được dùng lặp lại với trang chỉ xuất hiện một lần.
- **2Q:** chia cache thành vùng cho trang mới và vùng cho trang được tái sử dụng, giúp hạn chế một lượt quét làm ô nhiễm cache.
- **ARC:** điều chỉnh động giữa các trang được dùng gần đây và các trang được dùng thường xuyên.
- **CLOCK:** dùng bit tham chiếu và vòng quay để xấp xỉ LRU với chi phí cập nhật thấp hơn.

Các biến thể này đánh đổi độ phức tạp quản lý, bộ nhớ metadata và chất lượng dự đoán. Không có chính sách nào tốt nhất cho mọi phân phối yêu cầu.

## 13. LRU trong hệ điều hành và CPU cache

Khái niệm LRU có thể xuất hiện ở nhiều tầng:

- **Bộ nhớ ảo:** hệ điều hành chọn trang nào trong RAM để thay khi cần nạp trang mới.
- **CPU cache:** phần cứng hoặc chính sách gần LRU chọn cache line để thay trong một tập.
- **Cache của ứng dụng:** máy chủ giữ đối tượng, ảnh, kết quả truy vấn hoặc bản ghi được dùng gần đây.
- **Cache hệ thống tệp:** hệ điều hành giữ các block tệp được truy cập gần đây trong RAM.

Trong hệ điều hành, một trang bị thay thế có thể là trang bẩn. Nếu trang bẩn, hệ thống phải ghi nội dung về bộ nhớ nền trước khi tái sử dụng khung trang. Vì vậy, số lỗi trang không phải lúc nào cũng phản ánh đầy đủ chi phí I/O; cần tính thêm write-back.

Trong CPU cache, cập nhật chính xác thứ tự LRU cho mọi truy cập có thể tốn phần cứng và năng lượng. Nhiều cache dùng pseudo-LRU hoặc chính sách gần LRU để giảm chi phí metadata.

## 14. Đánh giá chính sách bằng chuỗi yêu cầu

Khi so sánh LRU với FIFO hoặc OPT, cần giữ cố định:

1. Chuỗi yêu cầu trang.
2. Dung lượng cache K.
3. Trạng thái cache ban đầu.
4. Quy tắc nạp trang và thay thế.
5. Cách tính chi phí hit, miss và ghi trang bẩn.

Một bảng mô phỏng nên ghi cache sau mỗi yêu cầu, trang bị loại và kết quả hit/miss. Việc này giúp phát hiện lỗi trong cập nhật thứ tự recency.

Với dữ liệu thực tế, có thể đo:

- Số lỗi trang hoặc cache miss.
- Hit ratio = số hit / tổng số yêu cầu.
- Miss ratio = số miss / tổng số yêu cầu.
- Số byte đọc/ghi từ tầng lưu trữ chậm.
- Thời gian trung bình và phân vị độ trễ.
- Tỷ lệ trang bẩn bị ghi lại khi thay thế.

Hai chính sách có cùng số miss vẫn có thể có thời gian khác nhau nếu chi phí ghi trang bẩn, kích thước block hoặc độ trễ của các tầng khác nhau.

## 15. Quy trình phân tích LRU

Khi giải một bài toán thay trang hoặc đánh giá cache, hãy làm theo:

1. **Xác định đơn vị dữ liệu:** trang, cache line, block hay đối tượng ứng dụng.
2. **Xác định dung lượng K:** số trang hoặc khối cache có thể giữ.
3. **Ghi chuỗi yêu cầu:** xác định thứ tự truy cập và trạng thái ban đầu.
4. **Mô phỏng chính sách:** với LRU, cập nhật thứ tự recency sau mọi hit và miss.
5. **Đếm chi phí:** số miss, số lần ghi lại trang bẩn và tổng block transfer.
6. **So sánh đối chứng:** dùng FIFO hoặc OPT trên cùng chuỗi.
7. **Phân tích trực tuyến:** xác định thuật toán có dùng thông tin tương lai hay không.
8. **Dùng cận cạnh tranh:** so sánh chi phí trực tuyến với OPT trên mọi chuỗi.
9. **Kiểm tra tính cục bộ:** xác định working set và nguy cơ thrashing hoặc scan pollution.
10. **Đánh giá triển khai:** tính chi phí metadata, tra cứu, cập nhật danh sách và đồng bộ.

## 16. Những lỗi thường gặp

- **Nhầm LRU với FIFO:** LRU dựa trên lần truy cập gần nhất, FIFO dựa trên thời điểm nạp.
- **Không cập nhật thứ tự khi hit:** một hit phải làm trang được dùng gần đây nhất.
- **Loại nhầm trang:** LRU loại trang lâu nhất chưa được truy cập, không phải trang được nạp sớm nhất.
- **Coi OPT là thuật toán triển khai trực tuyến:** OPT cần biết trước tương lai.
- **Nhầm K-competitive với số miss luôn bằng OPT:** đây là cận tỷ lệ, không phải kết quả bằng nhau.
- **Bỏ qua trạng thái ban đầu:** cache rỗng và cache đã có trang tạo số miss khác nhau.
- **Coi LRU luôn tốt nhất:** chuỗi quét lớn có thể làm LRU loại các trang nóng.
- **Chỉ đếm page fault:** trang bẩn có thể phát sinh thêm ghi I/O khi bị thay.
- **Bỏ qua chi phí quản lý:** danh sách liên kết và bảng băm cần bộ nhớ, cập nhật và đồng bộ.

## 17. Ghi nhớ

LRU thay trang ít được sử dụng gần đây nhất, khai thác tính cục bộ theo thời gian và chỉ cần thông tin lịch sử nên phù hợp với mô hình trực tuyến. Với cache K trang trong mô hình paging chuẩn, LRU có bảo đảm K-competitive so với OPT và có tính chất stack, nên tăng dung lượng cache không làm số lỗi trang tăng.

Tuy nhiên, LRU vẫn có thể bị ảnh hưởng bởi lượt quét dữ liệu lớn, trang bẩn và chi phí cập nhật metadata. Khi phân tích, hãy xác định chuỗi yêu cầu, dung lượng cache, trạng thái ban đầu, chi phí miss và giả định của mô hình trước khi so sánh chính sách.
