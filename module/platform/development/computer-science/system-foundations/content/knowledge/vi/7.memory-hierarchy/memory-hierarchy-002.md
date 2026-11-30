# Tính cục bộ theo thời gian, theo không gian và tập dữ liệu đang dùng

Một chương trình có thể thực hiện cùng một số phép tính nhưng chạy nhanh hoặc chậm khác nhau tùy cách nó truy cập bộ nhớ. CPU xử lý phép toán rất nhanh, trong khi dữ liệu có thể nằm ở nhiều tầng lưu trữ với độ trễ khác nhau: thanh ghi, cache, RAM và thiết bị lưu trữ. Nếu chương trình thường xuyên dùng lại dữ liệu vừa truy cập hoặc đọc các vùng địa chỉ gần nhau, phần lớn yêu cầu có cơ hội được phục vụ từ tầng bộ nhớ nhanh hơn.

Hai nguyên lý giải thích hành vi đó là **tính cục bộ theo thời gian** (*temporal locality*) và **tính cục bộ theo không gian** (*spatial locality*). Tập dữ liệu được truy cập thường xuyên trong một khoảng thời gian được gọi là **working set** (tập làm việc). Ba khái niệm này giúp giải thích vì sao một vòng lặp duyệt mảng tuần tự thường hiệu quả, vì sao dữ liệu vừa dùng có thể vẫn nằm trong cache và vì sao một tập dữ liệu vượt quá dung lượng cache có thể làm hiệu năng giảm.

Bài này thuộc chương **Phân cấp bộ nhớ** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ liên hệ mẫu truy cập của chương trình với cache line, trang bộ nhớ, TLB, dung lượng cache và hành vi của hệ điều hành để suy luận hiệu năng.

## 1. Vì sao vị trí dữ liệu ảnh hưởng tới tốc độ?

CPU thường không lấy từng byte từ RAM cho mỗi lệnh. Phần cứng tổ chức bộ nhớ thành nhiều tầng. Dữ liệu được tìm ở tầng gần CPU trước; nếu chưa có, hệ thống tiếp tục tìm ở tầng xa hơn.

Một mô hình đơn giản:

~~~mermaid
flowchart TB
    CPU["CPU: thanh ghi"]
    L1["Cache L1"]
    L2["Cache L2"]
    L3["Cache L3"]
    RAM["RAM"]
    SSD["SSD / lưu trữ"]
    CPU --> L1 --> L2 --> L3 --> RAM --> SSD
~~~

Tầng càng gần CPU thường có độ trễ thấp hơn, nhưng dung lượng nhỏ hơn và chi phí trên mỗi byte cao hơn. Khi dữ liệu cần dùng đã có ở cache, CPU tránh được một lần truy cập tầng bộ nhớ chậm hơn. Nếu dữ liệu liên tục bị đẩy khỏi cache trước khi được dùng lại, CPU phải chờ nhiều hơn.

**Tính cục bộ** mô tả xu hướng truy cập bộ nhớ của chương trình. Nó không phải một cơ chế cache cụ thể; cache, TLB, bộ đệm của hệ thống tệp và nhiều cơ chế khác tận dụng tính cục bộ để tăng hiệu năng.

## 2. Tính cục bộ theo thời gian (temporal locality)

**Tính cục bộ theo thời gian** là xu hướng một địa chỉ hoặc một vùng dữ liệu đã được truy cập gần đây có khả năng được truy cập lại trong tương lai gần.

Ví dụ:

- Một biến đếm được cập nhật liên tục trong vòng lặp.
- Một phần tử của cấu trúc dữ liệu được đọc nhiều lần trong một phép tính.
- Một hàm hoặc đoạn mã trong vòng lặp được thực thi lặp lại.
- Một bảng tra cứu nhỏ được nhiều yêu cầu cùng sử dụng.

~~~c
long sum = 0;
for (int i = 0; i < n; ++i) {
    sum += values[i];
}
~~~

Trong ví dụ, biến sum được đọc và ghi qua từng vòng lặp. Giá trị của nó thường được giữ trong thanh ghi khi trình biên dịch tối ưu, nhưng ví dụ vẫn minh họa việc một dữ liệu được sử dụng lặp lại trong khoảng thời gian ngắn. Nếu một vùng dữ liệu được truy cập lại khi bản sao của nó còn nằm trong cache, lần truy cập sau có thể nhanh hơn.

Một ví dụ khác là phép nhân ma trận: mỗi phần tử của ma trận A có thể được dùng trong nhiều phép nhân với các phần tử của ma trận B. Nếu thứ tự vòng lặp khiến dữ liệu A được dùng nhiều lần trước khi bị thay thế khỏi cache, chương trình tận dụng được temporal locality.

**Điểm quan trọng:** temporal locality nói về khả năng dùng lại dữ liệu hoặc lệnh gần đây. Nó không bảo đảm lần truy cập tiếp theo sẽ là cache hit. Nếu giữa hai lần truy cập có quá nhiều dữ liệu khác, cache line cũ có thể đã bị thay thế.

## 3. Tính cục bộ theo không gian (spatial locality)

**Tính cục bộ theo không gian** là xu hướng khi một địa chỉ được truy cập, các địa chỉ ở gần nó cũng có khả năng được truy cập trong tương lai gần.

Ví dụ:

- Duyệt các phần tử liên tiếp của một mảng.
- Đọc tuần tự các byte trong một bộ đệm.
- Thực thi các lệnh nằm gần nhau trong mã máy.
- Duyệt các trường liên tiếp trong một cấu trúc dữ liệu.

~~~c
for (int i = 0; i < n; ++i) {
    process(values[i]);
}
~~~

Khi values là mảng liên tục trong bộ nhớ, phần tử values[i + 1] thường nằm gần values[i]. Cache thường nạp dữ liệu theo **cache line** (dòng cache), tức một khối byte liên tiếp, chứ không chỉ nạp đúng byte được yêu cầu. Vì vậy, một lần lấy line có thể đưa nhiều phần tử lân cận vào cache để những lần truy cập kế tiếp sử dụng.

Kích thước cache line phụ thuộc kiến trúc; 64 byte là giá trị phổ biến trên nhiều CPU hiện đại nhưng không phải quy tắc chung. Nếu một line dài 64 byte và mỗi phần tử là số nguyên 8 byte, một line có thể chứa 8 phần tử liên tiếp, giả sử mảng được bố trí phù hợp và không có ranh giới đặc biệt.

Spatial locality cũng giúp **instruction cache**: mã máy thường được thực thi theo các vùng lệnh gần nhau, đặc biệt trong các đoạn mã tuần tự và vòng lặp. Rẽ nhánh khó dự đoán hoặc gọi hàm qua nhiều vùng mã có thể làm mẫu truy cập lệnh kém tuần tự hơn.

## 4. So sánh hai loại tính cục bộ

| Đặc điểm | Temporal locality | Spatial locality |
|---|---|---|
| Ý tưởng | Dùng lại dữ liệu vừa truy cập | Truy cập dữ liệu ở địa chỉ gần nhau |
| Mẫu truy cập | Lặp lại cùng biến hoặc cùng vùng | Đi tuần tự hoặc theo stride nhỏ |
| Ví dụ | Đọc lại phần tử, biến tích lũy, bảng tra cứu nóng | Duyệt mảng, đọc buffer, chạy lệnh tuần tự |
| Cơ chế tận dụng | Giữ dữ liệu vừa dùng trong cache | Nạp cache line chứa các byte lân cận |
| Khi kém hiệu quả | Dữ liệu bị thay thế trước khi dùng lại | Bước nhảy địa chỉ quá lớn hoặc truy cập ngẫu nhiên |

Hai loại tính cục bộ thường cùng xuất hiện. Một chương trình có thể vừa đọc một vùng địa chỉ liên tiếp vừa lặp lại vùng đó nhiều lần. Ngược lại, chương trình có thể có temporal locality tốt nhưng spatial locality kém nếu liên tục truy cập lại các nút rải rác trong một cấu trúc dữ liệu liên kết.

## 5. Cache line và lý do truy cập tuần tự thường có lợi

Cache truyền dữ liệu theo những khối gọi là **cache line**. Khi CPU đọc một địa chỉ chưa có trong cache, phần cứng tìm line chứa địa chỉ đó và nạp line vào cache. Nếu chương trình tiếp tục đọc các byte khác trong cùng line, chúng có thể được phục vụ ngay từ cache.

Ví dụ giả sử:

- Cache line dài 64 byte.
- Mỗi phần tử mảng là 8 byte.
- Mảng được căn chỉnh và lưu liên tiếp.

Một line có thể chứa 8 phần tử:

~~~text
Địa chỉ tăng dần  --->
+--------+--------+--------+--------+--------+--------+--------+--------+
| item 0 | item 1 | item 2 | item 3 | item 4 | item 5 | item 6 | item 7 |
+--------+--------+--------+--------+--------+--------+--------+--------+
       Một cache line gồm 64 byte (ví dụ)
~~~

Nếu chương trình đọc lần lượt item 0 đến item 7, lần đọc đầu tiên có thể gây cache miss, còn các lần tiếp theo có thể là cache hit. Đây là cách spatial locality được tận dụng.

Nếu chương trình chỉ đọc item 0, sau đó nhảy tới item 1024, rồi item 2048, mỗi lần truy cập có thể chạm vào một line khác. Khi đó nhiều byte được nạp nhưng không được sử dụng, làm giảm hiệu quả của mỗi lần nạp cache.

Cache line cũng là đơn vị quan trọng trong **false sharing**: hai luồng cập nhật hai biến độc lập nhưng hai biến nằm trên cùng một cache line có thể khiến line liên tục chuyển quyền sở hữu giữa các lõi. Về mặt logic, hai biến không chia sẻ; ở mức cache coherence, chúng vẫn tranh chấp cùng một line.

## 6. Working set là gì?

**Working set** là tập các khối dữ liệu mà một tiến trình hoặc workload đang cần sử dụng trong một khoảng thời gian quan sát. Khái niệm này thường được diễn đạt theo một cửa sổ thời gian \(\Delta\): working set tại thời điểm \(t\) là tập các trang hoặc khối đã được tham chiếu trong khoảng từ \(t-\Delta\) đến \(t\).

Có thể mô tả khái niệm bằng ký hiệu:

\[
W(t,\Delta)=\{\text{các trang được tham chiếu trong }(t-\Delta,t]\}.
\]

Số lượng phần tử của tập này là kích thước working set theo đơn vị trang:

\[
WS(t,\Delta)=|W(t,\Delta)|.
\]

Trong thực tế, working set có thể được tính theo trang, cache line, khối dữ liệu hoặc đối tượng tùy mục đích phân tích. Khi nói về quản lý bộ nhớ của hệ điều hành, working set thường được mô tả bằng các trang của tiến trình. Khi nói về cache của chương trình, người ta có thể quan tâm tới tập cache line hoặc byte được tái sử dụng trong một giai đoạn.

### Ví dụ working set theo cửa sổ tham chiếu

Giả sử một tiến trình tham chiếu các trang theo chuỗi:

~~~text
P1, P2, P3, P1, P4, P2, P5, P1
~~~

Nếu cửa sổ quan sát chỉ chứa ba lần tham chiếu gần nhất tại thời điểm hiện tại, working set là tập các trang xuất hiện trong ba tham chiếu đó. Tập hợp loại bỏ phần tử lặp, nên số trang khác nhau có thể nhỏ hơn số lần tham chiếu.

Working set thay đổi theo giai đoạn chạy. Khi chương trình chuyển từ xử lý ảnh sang phân tích dữ liệu, tập trang hoặc cache line được dùng thường xuyên có thể thay đổi đáng kể.

## 7. Working set và dung lượng cache

Khi working set nóng của chương trình vừa với dung lượng cache phù hợp, dữ liệu có cơ hội được giữ lại để tái sử dụng. Nếu working set lớn hơn nhiều so với cache, các line có thể liên tục bị thay thế trước khi được truy cập lại. Điều này làm tăng miss rate và số lần phải lấy dữ liệu từ tầng thấp hơn.

~~~mermaid
flowchart TD
    W["Working set đang hoạt động"] --> FIT{"Có phù hợp với cache hữu dụng?"}
    FIT -->|"Tương đối phù hợp"| HIT["Dữ liệu nóng có cơ hội được giữ lại"]
    FIT -->|"Vượt quá nhiều"| MISS["Thay thế line thường xuyên"]
    HIT --> FAST["Nhiều lần truy cập có thể là cache hit"]
    MISS --> SLOW["Tăng cache miss và truy cập tầng thấp hơn"]
~~~

Không nên hiểu điều kiện này là một phép so sánh dung lượng đơn giản. Cache có nhiều cấp, được chia thành set và way; các line khác nhau có thể xung đột cùng một set. Cache còn bị chia sẻ giữa lõi hoặc luồng tùy thiết kế. Vì thế, một working set có tổng kích thước nhỏ hơn dung lượng cache vẫn có thể có miss rate cao do xung đột hoặc do nhiều workload cùng sử dụng cache.

Ngược lại, working set lớn hơn cache không có nghĩa tất cả truy cập đều miss. Một chương trình vẫn có thể có locality tốt nếu mỗi giai đoạn chỉ dùng một phần dữ liệu nhỏ, hoặc dữ liệu được tái sử dụng theo từng khối.

### Chia dữ liệu thành khối (blocking/tiling)

Một kỹ thuật phổ biến là chia bài toán lớn thành những khối nhỏ để phần dữ liệu đang xử lý vừa với cache. Ví dụ, thay vì xử lý toàn bộ ma trận theo cách khiến dữ liệu bị nạp lại nhiều lần, thuật toán có thể chia ma trận thành các tile và hoàn tất nhiều phép tính trên một tile trước khi chuyển sang tile khác.

~~~mermaid
flowchart TB
    M["Ma trận lớn"] --> T["Chia thành các tile nhỏ"]
    T --> LOAD["Đưa tile hiện tại vào cache"]
    LOAD --> COMPUTE["Thực hiện nhiều phép tính trên tile"]
    COMPUTE --> NEXT{"Còn tile?"}
    NEXT -->|Có| LOAD
    NEXT -->|Không| DONE["Hoàn tất"]
~~~

Blocking có thể cải thiện temporal locality vì dữ liệu trong tile được dùng lại nhiều lần trước khi bị thay thế. Nó cũng có thể cải thiện spatial locality khi các phần tử trong tile được bố trí và duyệt hợp lý.

## 8. Ví dụ: thứ tự duyệt mảng hai chiều

Trong C, mảng hai chiều được lưu theo thứ tự hàng (*row-major*): các phần tử liên tiếp của một hàng nằm cạnh nhau trong bộ nhớ. Vì vậy, thứ tự vòng lặp ảnh hưởng đến locality.

Duyệt theo hàng:

~~~c
for (int i = 0; i < rows; ++i) {
    for (int j = 0; j < cols; ++j) {
        sum += matrix[i][j];
    }
}
~~~

Duyệt theo cột:

~~~c
for (int j = 0; j < cols; ++j) {
    for (int i = 0; i < rows; ++i) {
        sum += matrix[i][j];
    }
}
~~~

Ở phiên bản duyệt theo hàng, vòng lặp trong thay đổi j, nên các phần tử liên tiếp của hàng được truy cập liên tiếp. Phiên bản duyệt theo cột thay đổi i, mỗi lần truy cập có thể nhảy một khoảng tương đương một hàng. Với ma trận lớn, cách duyệt theo cột thường tận dụng cache line kém hơn.

Ví dụ này giả định ma trận thực sự được lưu theo row-major, như mảng hai chiều thông thường trong C. Ngôn ngữ hoặc thư viện khác có thể dùng bố cục column-major, view, stride hoặc dữ liệu không liên tục; cần kiểm tra bố cục thực tế trước khi kết luận.

## 9. Ví dụ: danh sách liên kết và mảng

Một mảng lưu phần tử liên tiếp, còn danh sách liên kết thường lưu mỗi nút ở một vị trí có thể cách xa nút kế tiếp. Khi duyệt mảng, phần cứng có thể tận dụng cache line để nạp nhiều phần tử lân cận. Khi duyệt danh sách liên kết, mỗi nút thường cần đọc con trỏ next rồi mới biết địa chỉ nút tiếp theo.

| Đặc điểm | Mảng liên tục | Danh sách liên kết |
|---|---|---|
| Bố trí dữ liệu | Phần tử thường liền nhau | Nút có thể nằm rải rác |
| Spatial locality | Thường tốt khi duyệt tuần tự | Có thể kém do con trỏ nhảy địa chỉ |
| Truy cập phần tử thứ i | Có thể tính trực tiếp địa chỉ | Thường phải đi qua các nút trước đó |
| Chèn/xóa | Có thể cần dịch chuyển phần tử | Có thể chỉ cần đổi liên kết nếu đã có vị trí |
| Chi phí phụ | Ít metadata cho mỗi phần tử | Mỗi nút cần lưu liên kết |

~~~mermaid
flowchart LR
    subgraph ARRAY["Mảng: vùng liên tục"]
        A1["A[0]"] --> A2["A[1]"] --> A3["A[2]"] --> A4["A[3]"]
    end
    subgraph LIST["Danh sách liên kết: nút rải rác"]
        N1["Node 1"] --> N2["Node 2"]
        N2 --> N3["Node 3"]
        N3 --> N4["Node 4"]
    end
~~~

Danh sách liên kết vẫn có thể phù hợp khi thao tác chèn/xóa hoặc cấu trúc truy cập yêu cầu liên kết linh hoạt. Tuy nhiên, với workload duyệt tuần tự lớn, mảng hoặc cấu trúc dữ liệu có bố trí liên tục thường có lợi thế về cache locality. Hiệu năng cuối cùng còn phụ thuộc kích thước phần tử, allocator, truy cập thực tế và chi phí thuật toán.

## 10. Stride, truy cập ngẫu nhiên và reuse distance

**Stride** là khoảng cách địa chỉ giữa hai lần truy cập liên tiếp trong một mẫu truy cập. Nếu chương trình duyệt mảng theo bước 1, stride thường bằng kích thước một phần tử. Nếu chỉ đọc mỗi phần tử thứ 16, stride lớn hơn và có thể bỏ qua nhiều byte trong mỗi cache line.

| Mẫu truy cập | Đặc điểm | Tác động locality có thể gặp |
|---|---|---|
| Tuần tự | Địa chỉ tăng đều từng phần tử | Spatial locality tốt |
| Stride nhỏ | Nhảy một số phần tử cố định | Có thể tận dụng một phần cache line |
| Stride lớn | Nhảy qua nhiều line | Nhiều byte được nạp nhưng không dùng |
| Ngẫu nhiên | Địa chỉ khó dự đoán, rải rác | Spatial locality thường kém |
| Lặp lại một tập nhỏ | Truy cập lại các line gần nhau theo thời gian | Temporal locality có thể tốt |

Một khái niệm liên quan là **reuse distance** (khoảng cách tái sử dụng): số lượng khối dữ liệu khác nhau được truy cập giữa hai lần truy cập cùng một khối. Nếu reuse distance nhỏ hơn khả năng chứa hữu dụng của cache và không có xung đột đáng kể, line có cơ hội còn trong cache khi được dùng lại. Đây là mô hình suy luận, không phải bảo đảm tuyệt đối vì cache associativity, chính sách thay thế và các luồng khác cũng ảnh hưởng kết quả.

## 11. Tính cục bộ ở cấp trang và TLB

Cache thường hoạt động theo cache line, còn bộ nhớ ảo được tổ chức theo **trang** (*page*). Khi chương trình truy cập một địa chỉ ảo, MMU cần dịch địa chỉ đó sang địa chỉ vật lý. **TLB** lưu một số bản dịch gần đây để tránh phải duyệt bảng trang thường xuyên.

Tính cục bộ theo thời gian và không gian cũng có ích cho TLB:

- Nếu chương trình tiếp tục truy cập các địa chỉ trong cùng một trang, bản dịch trang có thể được tái sử dụng.
- Nếu chương trình truy cập một số ít trang lặp đi lặp lại, các mục TLB tương ứng có cơ hội được giữ lại.
- Nếu chương trình nhảy ngẫu nhiên qua rất nhiều trang, TLB miss có thể tăng.

Một chương trình có thể có cache locality tương đối tốt nhưng TLB locality kém, hoặc ngược lại. Cache line và trang có kích thước khác nhau, phục vụ các tầng dịch vụ khác nhau. Vì thế, khi hiệu năng kém, cần xem cả cache miss lẫn TLB miss thay vì coi chúng là một chỉ số.

## 12. Working set của tiến trình và hiện tượng thrashing

Trong quản lý bộ nhớ của hệ điều hành, working set thường được dùng để mô tả các trang mà tiến trình đang cần trong một cửa sổ thời gian. Nếu hệ thống cấp cho tiến trình đủ khung trang để giữ working set hoạt động, tiến trình có thể chạy với số lỗi trang ở mức phù hợp.

Nếu tổng working set của các tiến trình đang hoạt động vượt quá lượng RAM có thể cấp cho chúng, hệ điều hành phải liên tục đưa trang ra và nạp trang vào. Khi việc này diễn ra quá thường xuyên, hệ thống có thể rơi vào **thrashing**: phần lớn thời gian dành cho hoạt động phân trang thay vì thực hiện công việc hữu ích.

~~~mermaid
flowchart TD
    WS["Tổng working set của các tiến trình"] --> CMP{"Có vượt RAM khả dụng?"}
    CMP -->|Không| OK["Có khả năng giữ các trang nóng trong RAM"]
    CMP -->|Có| PRESS["Áp lực bộ nhớ tăng"]
    PRESS --> SWAP["Nạp/đưa trang ra liên tục"]
    SWAP --> THRASH["Thrashing: hiệu năng giảm mạnh"]
~~~

Các dấu hiệu có thể gồm page fault tăng, hoạt động swap cao, độ trễ ứng dụng tăng và CPU không đạt hiệu quả mong muốn. Hướng xử lý có thể là giảm số workload đồng thời, giảm working set, tăng RAM, cải thiện locality hoặc điều chỉnh chính sách cấp phát. Không nên chỉ nhìn một chỉ số page fault rồi kết luận thrashing; cần đối chiếu mức độ hoạt động lưu trữ và tiến độ công việc.

## 13. Prefetch và giới hạn của dự đoán truy cập

CPU có thể dùng **hardware prefetcher** để dự đoán mẫu truy cập tuần tự hoặc theo stride, rồi nạp dữ liệu trước khi lệnh cần tới. Phần mềm cũng có thể gợi ý prefetch trong một số trường hợp.

Prefetch hiệu quả khi mẫu truy cập đủ đều và dữ liệu dự đoán thực sự được dùng. Nếu dự đoán sai hoặc nạp quá sớm, dữ liệu có thể chiếm chỗ trong cache và đẩy các line hữu ích ra ngoài. Với truy cập ngẫu nhiên hoặc phụ thuộc con trỏ, phần cứng khó dự đoán địa chỉ tiếp theo hơn.

Do đó, prefetch không thay thế việc tổ chức dữ liệu hợp lý. Cần đo trên workload thực tế vì hành vi prefetch và cache phụ thuộc CPU, compiler, kích thước dữ liệu và mức tải đồng thời.

## 14. Cách cải thiện locality khi viết chương trình

Một số kỹ thuật thường dùng:

1. **Duyệt tuần tự khi phù hợp:** truy cập phần tử liên tiếp để tận dụng cache line.
2. **Tái sử dụng dữ liệu gần nhau về thời gian:** hoàn tất nhiều phép tính trên dữ liệu đang nóng trước khi chuyển sang vùng khác.
3. **Chọn cấu trúc dữ liệu phù hợp:** cân nhắc mảng, vector, cấu trúc dạng phẳng hoặc bố trí theo mảng thay vì nhiều đối tượng rải rác khi workload chủ yếu duyệt tuần tự.
4. **Dùng blocking/tiling:** chia ma trận hoặc dữ liệu lớn thành các khối có working set nhỏ hơn.
5. **Giảm truy cập con trỏ phụ thuộc:** cấu trúc nhiều cấp hoặc danh sách liên kết có thể làm CPU khó dự đoán địa chỉ tiếp theo.
6. **Chú ý false sharing:** tránh để các luồng cập nhật độc lập nhưng liên tục ghi vào các biến chung cache line nếu phép đo cho thấy tranh chấp coherence.
7. **Đo cache và TLB miss:** dùng profiler hoặc bộ đếm hiệu năng phần cứng để kiểm tra giả thuyết thay vì chỉ suy đoán từ mã nguồn.

Không có cấu trúc dữ liệu tốt nhất cho mọi trường hợp. Tối ưu locality có thể làm một thao tác nhanh hơn nhưng khiến thao tác khác tốn kém hơn, ví dụ chèn/xóa, cập nhật hoặc đồng bộ. Cần chọn theo workload chính và yêu cầu của hệ thống.

## 15. Quy trình phân tích một mẫu truy cập bộ nhớ

Khi một chương trình chậm và nghi ngờ nút thắt bộ nhớ, có thể thực hiện:

1. **Xác định vùng dữ liệu nóng:** tìm mảng, bảng, đối tượng hoặc cấu trúc được truy cập thường xuyên.
2. **Mô tả mẫu truy cập:** tuần tự, lặp lại, stride, ngẫu nhiên hay phụ thuộc con trỏ.
3. **Ước lượng working set:** tính số byte, cache line hoặc trang được dùng trong giai đoạn quan tâm.
4. **Đối chiếu với tầng bộ nhớ:** xem working set có phù hợp cache/TLB/RAM hữu dụng hay có dấu hiệu vượt quá.
5. **Đo bằng profiler:** kiểm tra cache miss, TLB miss, memory bandwidth, page fault và thời gian CPU.
6. **Thử thay đổi có kiểm soát:** đổi thứ tự vòng lặp, bố trí dữ liệu hoặc dùng blocking; giữ nguyên đầu vào và đo lại.
7. **Kiểm tra tác động phụ:** xác nhận kết quả đúng, mức sử dụng bộ nhớ, độ trễ và throughput của workload.

## 16. Ví dụ tính kích thước dữ liệu và working set

Giả sử một chương trình xử lý một mảng gồm \(1.000.000\) phần tử, mỗi phần tử 8 byte:

\[
S=1.000.000\times8=8.000.000\text{ byte}\approx7,63\text{ MiB}.
\]

Nếu chương trình trong một giai đoạn chỉ truy cập một vùng 64 KiB của mảng, working set dữ liệu trong giai đoạn đó có thể nhỏ hơn nhiều so với tổng kích thước mảng. Ngược lại, nếu mỗi lần lặp lại chạm vào một phần tử ở một vùng khác nhau trên toàn bộ mảng, tập line hoạt động có thể lớn và khó giữ trong cache nhỏ.

Giả sử cache line 64 byte, một mảng 8 byte mỗi phần tử có khoảng 8 phần tử trên mỗi line. Nếu duyệt tuần tự, số line cần đọc cho toàn bộ mảng xấp xỉ:

\[
\frac{8.000.000}{64}=125.000\text{ cache line}.
\]

Đây là ước lượng số line khác nhau trong một lần duyệt, giả định căn chỉnh đơn giản và không xét các line dùng chung với dữ liệu khác. Nếu duyệt lại ngay sau đó, hiệu quả phụ thuộc cache có giữ được phần lớn working set hay không và các workload khác có chiếm chỗ hay không.

## 17. Những nhầm lẫn thường gặp

1. **Cho rằng spatial locality chỉ là đọc byte kế tiếp.** Nó là xu hướng truy cập các địa chỉ gần nhau; bước nhảy có thể lớn hơn một byte và hiệu quả phụ thuộc cache line.
2. **Cho rằng temporal locality bảo đảm cache hit.** Dữ liệu vừa dùng có thể bị thay thế trước lần dùng lại.
3. **Cho rằng working set luôn bằng toàn bộ kích thước chương trình.** Working set là tập dữ liệu được tham chiếu trong một cửa sổ thời gian, có thể chỉ là một phần nhỏ của vùng dữ liệu đã cấp phát.
4. **Đồng nhất working set của cache với working set của hệ điều hành.** Đơn vị phân tích có thể là cache line hoặc trang; mục đích và cửa sổ đo cũng khác nhau.
5. **Cho rằng working set nhỏ hơn dung lượng cache thì không có miss.** Associativity, xung đột set, cache dùng chung và chính sách thay thế vẫn có thể gây miss.
6. **Cho rằng duyệt mảng luôn nhanh hơn mọi cấu trúc khác.** Cần xét thao tác chính, kích thước dữ liệu, bố cục và chi phí cập nhật.
7. **Cho rằng tăng cache hoặc bật prefetch luôn giải quyết được vấn đề.** Nút thắt có thể nằm ở TLB, độ trễ truy cập ngẫu nhiên, băng thông, đồng bộ hoặc thiết bị lưu trữ.

## 18. Ghi nhớ

Temporal locality là xu hướng dùng lại dữ liệu vừa truy cập; spatial locality là xu hướng truy cập các địa chỉ gần nhau. Cache line giúp tận dụng spatial locality, còn việc giữ dữ liệu nóng trong cache giúp tận dụng temporal locality. Working set mô tả tập dữ liệu đang hoạt động trong một cửa sổ thời gian; nếu tập này phù hợp với tầng bộ nhớ nhanh, khả năng tái sử dụng thường tốt hơn.

Khi phân tích hiệu năng, hãy xem chương trình truy cập dữ liệu theo mẫu nào, working set có kích thước bao nhiêu, dữ liệu có được tái sử dụng hay không và các lần truy cập có nằm gần nhau hay không. Tổ chức dữ liệu, thứ tự duyệt và kỹ thuật blocking có thể cải thiện locality, nhưng kết quả cần được đo trên workload thực tế và đối chiếu với cache, TLB cùng hành vi phân trang.
