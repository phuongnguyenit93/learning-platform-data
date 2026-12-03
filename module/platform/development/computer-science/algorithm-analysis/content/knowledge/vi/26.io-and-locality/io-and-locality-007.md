# Thuật toán nhận biết bộ nhớ đệm và thuật toán cache-oblivious

Một thuật toán có thể thực hiện ít phép tính nhưng vẫn chạy chậm nếu liên tục phải lấy dữ liệu từ bộ nhớ xa. Trong các hệ thống hiện đại, dữ liệu thường đi qua nhiều tầng lưu trữ: cache gần CPU, bộ nhớ chính và thiết bị lưu trữ. Chi phí di chuyển dữ liệu có thể lớn hơn chi phí tính toán trên dữ liệu đã nằm trong cache.

Phân tích I/O và tính cục bộ tập trung vào số lần truyền các khối dữ liệu giữa những tầng bộ nhớ. Thuật toán nhận biết bộ nhớ đệm sử dụng thông tin về kích thước cache và kích thước khối để chọn cách truy cập. Thuật toán cache-oblivious không cần biết các thông số này khi chạy, nhưng được thiết kế để tạo ra tính cục bộ ở nhiều mức bộ nhớ.

## 1. Vì sao chi phí truy cập bộ nhớ quan trọng?

CPU có thể thực hiện phép cộng hoặc nhân rất nhanh khi toán hạng đã nằm trong thanh ghi hoặc cache. Nếu dữ liệu chưa có ở tầng gần, bộ xử lý phải chờ dữ liệu được chuyển từ tầng xa hơn.

Một hệ thống điển hình có nhiều tầng:

- Thanh ghi nằm ngay trong lõi xử lý.
- Cache L1, L2 và L3 giữ các khối dữ liệu được dùng gần đây.
- RAM lưu dữ liệu và chương trình đang hoạt động.
- SSD hoặc HDD lưu dữ liệu bền vững với dung lượng lớn hơn.
- Lưu trữ từ xa hoặc mạng có thể bổ sung độ trễ và chi phí truyền dữ liệu.

Mỗi tầng có dung lượng, độ trễ và băng thông khác nhau. Một thuật toán truy cập dữ liệu tuần tự thường tận dụng được các khối đã nạp vào cache. Một thuật toán nhảy qua bộ nhớ theo bước lớn có thể gây nhiều cache miss, dù số phép toán số học không đổi.

Vì vậy, ngoài thời gian CPU, ta cần quan tâm số lần chuyển dữ liệu và cách bố trí dữ liệu trong bộ nhớ.

## 2. Tính cục bộ theo thời gian và không gian

Hai dạng tính cục bộ thường được khai thác là:

- **Tính cục bộ theo thời gian (temporal locality):** dữ liệu vừa được truy cập có khả năng được dùng lại sớm. Giữ dữ liệu đó trong cache giúp tránh nạp lại từ tầng xa.
- **Tính cục bộ theo không gian (spatial locality):** khi một vị trí được truy cập, các vị trí gần nó cũng có khả năng được dùng. Cache thường nạp cả một khối liên tiếp thay vì chỉ một byte.

Ví dụ, duyệt mảng từ đầu đến cuối có tính cục bộ không gian tốt vì các phần tử liền kề được truy cập liên tiếp. Một vòng lặp dùng lại cùng một phần tử nhiều lần có thể khai thác tính cục bộ thời gian.

Một thuật toán tốt thường sắp xếp thứ tự tính toán để dữ liệu được nạp vào có thể phục vụ nhiều phép toán trước khi bị đẩy khỏi cache.

## 3. Mô hình I/O hai tầng

Để phân tích truyền dữ liệu, ta dùng mô hình I/O hoặc mô hình bộ nhớ ngoài (external-memory model). Mô hình đơn giản hóa hệ thống thành hai tầng:

- **Bộ nhớ nhanh:** có dung lượng M từ hoặc phần tử.
- **Bộ nhớ chậm:** lưu toàn bộ dữ liệu đầu vào.
- **Khối truyền:** mỗi lần chuyển dữ liệu giữa hai tầng, hệ thống chuyển một khối B phần tử liên tiếp.

Chi phí I/O là số lần truyền khối giữa bộ nhớ nhanh và bộ nhớ chậm. Một lần truyền B phần tử được tính là một I/O, không phải B I/O riêng biệt.

Các tham số:

- N: số phần tử dữ liệu.
- M: dung lượng bộ nhớ nhanh, tính theo số phần tử.
- B: số phần tử trong một khối truyền.

Thông thường \(M\geq B\). Nhiều phân tích cache-oblivious dùng thêm giả định tall-cache:

\[
M=\Omega(B^2)
\]

Giả định này nói bộ nhớ nhanh đủ lớn so với bình phương kích thước khối, giúp một số thuật toán đệ quy đạt cận I/O tối ưu.

Mô hình I/O đếm chi phí di chuyển dữ liệu. Nó không trực tiếp đếm số phép cộng, nhân hoặc so sánh bên trong CPU. Một thuật toán có ít I/O vẫn có thể thực hiện nhiều phép tính, và ngược lại.

## 4. Cache miss và block transfer

Trong cache thực tế, CPU yêu cầu một địa chỉ. Nếu dữ liệu đã có trong cache, đó là cache hit. Nếu chưa có, xảy ra cache miss và hệ thống phải nạp khối chứa địa chỉ đó từ tầng bộ nhớ thấp hơn.

Trong mô hình I/O, một lần nạp hoặc ghi một khối được tính là một block transfer. Số block transfer là một cách trừu tượng hóa số lần cache miss hoặc số lần truyền dữ liệu giữa hai tầng.

Cần phân biệt:

- **Số lần truy cập phần tử:** số lần thuật toán đọc hoặc ghi một ô dữ liệu.
- **Số cache miss:** số lần truy cập không tìm thấy dữ liệu ở cache đang xét.
- **Số block transfer:** số khối được chuyển giữa hai tầng trong mô hình I/O.

Một lần đọc B phần tử liên tiếp có thể chỉ cần một block transfer nếu chúng cùng nằm trong một khối. Vì vậy, đếm số phần tử đọc không thay thế được phân tích I/O.

## 5. Thuật toán nhận biết bộ nhớ đệm (cache-aware)

Thuật toán cache-aware biết hoặc được cấu hình theo các thông số của tầng bộ nhớ mục tiêu, đặc biệt là M và B. Nó sử dụng những thông số đó để chọn kích thước khối con, tile hoặc cấu trúc dữ liệu.

Ví dụ, khi nhân ma trận, thuật toán có thể chia ma trận thành các tile đủ nhỏ để những khối dữ liệu đang dùng cùng nằm trong cache. Nếu kích thước tile quá lớn, dữ liệu không vừa cache và bị thay thế liên tục. Nếu tile quá nhỏ, thuật toán có thể không khai thác hết dung lượng cache và tăng chi phí vòng lặp.

Ưu điểm của cache-aware:

- Có thể điều chỉnh cụ thể theo kiến trúc phần cứng.
- Dễ đặt kích thước tile dựa trên dung lượng cache.
- Có thể đạt hiệu năng rất tốt khi tham số được chọn phù hợp.

Hạn chế:

- Cần biết hoặc đo thông số cache.
- Cấu hình tốt cho một máy có thể không tối ưu trên máy khác.
- Hệ thống nhiều tầng cache có thể cần nhiều mức tham số hoặc chiến lược điều chỉnh.

## 6. Ví dụ cache-aware: nhân ma trận theo khối

Cho ba ma trận vuông A, B, C kích thước n. Phép nhân ma trận thông thường tính:

\[
C_{ij}=\sum_{k=1}^{n}A_{ik}B_{kj}
\]

Số phép nhân và cộng là O(n³). Nếu truy cập theo cách không phù hợp, thuật toán có thể liên tục nạp lại các hàng hoặc cột từ bộ nhớ chậm.

Một cách cải thiện là chia ma trận thành các tile có cạnh t. Khi tính một tile của C, ta cần các tile tương ứng của A và B cùng vùng kết quả của C. Nếu ba tile chiếm khoảng \(3t^2\) phần tử, ta chọn:

\[
3t^2\leq M
\]

nên có thể lấy \(t=\Theta(\sqrt M)\).

Giả mã khái quát:

~~~text
blockedMatrixMultiply(A, B, C, n, t):
    for ii = 0 to n-1 step t:
        for jj = 0 to n-1 step t:
            for kk = 0 to n-1 step t:
                multiply and accumulate
                the corresponding t-by-t tiles
~~~

Mỗi lần xử lý một tổ hợp tile, ta nạp các khối dữ liệu cần thiết, thực hiện nhiều phép nhân cộng trên chúng rồi mới chuyển sang tile khác.

Với cách chia khối phù hợp, cận I/O kinh điển cho nhân ma trận là:

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right)
\]

Số hạng đầu biểu diễn chi phí truyền dữ liệu cho phép nhân; số hạng sau bao phủ việc đọc đầu vào và ghi kết quả. Cận này thường được xét dưới giả định bộ nhớ đủ lớn so với khối, chẳng hạn \(M=\Omega(B^2)\).

## 7. Thuật toán cache-oblivious

Thuật toán **cache-oblivious** được thiết kế mà không cần biết M hoặc B khi chạy. Nó không chọn trực tiếp kích thước tile theo cache. Thay vào đó, thuật toán thường dùng chia để trị hoặc bố trí dữ liệu đệ quy để các bài toán con liên tiếp nhỏ dần.

Khi một bài toán con đủ nhỏ để nằm trong một tầng cache, các lần truy cập tiếp theo có thể tái sử dụng dữ liệu ngay tại tầng đó. Khi bài toán con lớn hơn cache, thuật toán tiếp tục chia nhỏ cho đến khi các phần con phù hợp với một tầng bộ nhớ.

Một thuật toán cache-oblivious có thể tận dụng nhiều tầng cache cùng lúc mà không cần một kích thước tile riêng cho từng tầng.

Cache-oblivious không có nghĩa là thuật toán không quan tâm đến bộ nhớ. Thuật toán vẫn được phân tích theo M và B; điểm khác biệt là chương trình không nhận hoặc sử dụng trực tiếp hai thông số này để điều chỉnh cách chạy.

## 8. Ví dụ cache-oblivious: chuyển vị ma trận

Chuyển vị ma trận A tạo ma trận B sao cho:

\[
B_{j,i}=A_{i,j}
\]

Với ma trận lưu theo hàng (row-major), các phần tử A[i][j] liên tiếp trên một hàng nằm gần nhau trong bộ nhớ. Nhưng khi ghi B[j][i] theo từng cột, các vị trí đích có thể cách nhau một khoảng lớn.

Một cách trực tiếp:

~~~text
for i = 0 to n-1:
    for j = 0 to n-1:
        B[j][i] = A[i][j]
~~~

Cách này có thể đọc A tuần tự nhưng ghi B theo bước nhảy lớn. Nếu các lần ghi làm trượt cache line, số block transfer có thể tăng mạnh.

Một cách cache-aware chia ma trận thành các tile t×t, với t được chọn sao cho tile nguồn và tile đích phù hợp với cache.

Cách cache-oblivious chia ma trận đệ quy thành bốn phần:

~~~text
transpose(A, B, n):
    if n == 1:
        B[0, 0] = A[0, 0]
        return

    split A into A11, A12, A21, A22

    transpose A11 into B11
    transpose A12 into B21
    transpose A21 into B12
    transpose A22 into B22
~~~

Trong triển khai, các chỉ số vùng con được truyền vào lời gọi đệ quy; phép chia có thể tiếp tục cho đến kích thước cơ sở nhỏ cố định. Khi các vùng con đủ nhỏ, dữ liệu của chúng có thể nằm trọn trong cache.

Với bố trí dữ liệu phù hợp và giả định tall-cache, thuật toán chuyển vị đệ quy có cận I/O:

\[
O\left(1+\frac{n^2}{B}\right)
\]

Đây là cận gần tối ưu vì bản thân ma trận có n² phần tử và mỗi block transfer mang được B phần tử.

## 9. So sánh cache-aware và cache-oblivious

| Tiêu chí | Cache-aware | Cache-oblivious |
|---|---|---|
| Biết M và B khi chạy | Có hoặc được cấu hình | Không |
| Cách chọn kích thước | Tile hoặc khối dựa trên cache | Chia để trị hoặc bố trí đệ quy |
| Điều chỉnh phần cứng | Có thể tinh chỉnh trực tiếp | Tự thích nghi qua nhiều quy mô |
| Nhiều tầng cache | Có thể cần nhiều cấu hình | Một cấu trúc đệ quy có thể phục vụ nhiều tầng |
| Độ phức tạp cài đặt | Cần quản lý tham số và tile | Có thể khó thiết kế thứ tự đệ quy và bố trí dữ liệu |
| Khả năng đạt hiệu năng cao | Rất tốt khi cấu hình phù hợp | Có thể tốt trên nhiều kiến trúc mà không cần tinh chỉnh M, B |

Hai hướng tiếp cận không loại trừ nhau trong mọi hệ thống. Một triển khai có thể dùng cấu trúc đệ quy cache-oblivious nhưng vẫn tối ưu các trường hợp cơ sở theo phần cứng cụ thể.

## 10. Cấu trúc dữ liệu và tính cục bộ

Tính cục bộ không chỉ phụ thuộc thuật toán mà còn phụ thuộc cách bố trí dữ liệu.

Một số ví dụ:

- **Mảng liên tục:** duyệt tuần tự thường tận dụng tốt cache line.
- **Danh sách liên kết:** mỗi nút có thể nằm ở một vị trí khác nhau, khiến duyệt danh sách phát sinh nhiều cache miss.
- **Cây tìm kiếm nhị phân:** mỗi bước đi theo một con trỏ, có thể nhảy đến vùng nhớ xa.
- **B-tree:** mỗi nút chứa nhiều khóa và con trỏ, giúp giảm chiều cao cây và số lần truy cập block trong bộ nhớ ngoài.
- **Bố trí van Emde Boas:** sắp xếp các nút cây đệ quy để các cây con có cơ hội nằm trong cùng một khối cache ở nhiều mức.

Nếu dữ liệu lớn hơn RAM, cấu trúc như B-tree thường được thiết kế để một nút có kích thước gần bằng một block truyền. Nhờ đó, một lần đọc nút có thể lấy nhiều khóa và nhánh con cùng lúc.

## 11. I/O của sắp xếp ngoài bộ nhớ

Khi dữ liệu lớn hơn bộ nhớ nhanh, sắp xếp cần sử dụng các lượt đọc và ghi trên thiết bị lưu trữ.

External merge sort thường gồm:

1. Đọc các đoạn dữ liệu vừa bộ nhớ, sắp xếp từng đoạn trong RAM.
2. Ghi các đoạn đã sắp xếp thành các run trên bộ nhớ ngoài.
3. Trộn nhiều run cùng lúc bằng bộ đệm đầu vào và đầu ra.
4. Lặp lại cho đến khi chỉ còn một run đã sắp xếp.

Nếu có N phần tử, bộ nhớ nhanh M phần tử và block size B, số lượt trộn phụ thuộc vào số run có thể xử lý đồng thời. Một cận I/O thường gặp là:

\[
O\left(
\frac{N}{B}
\log_{M/B}\frac{N}{B}
\right)
\]

Cận này phản ánh việc đọc và ghi các block qua các lượt trộn. Nó khác với cận O(N log N) phép so sánh trong mô hình RAM.

## 12. Tái sử dụng dữ liệu và thứ tự vòng lặp

Thứ tự vòng lặp có thể làm thay đổi số cache miss dù số phép toán không đổi.

Ví dụ, với ma trận lưu theo hàng:

~~~text
for i = 0 to n-1:
    for j = 0 to n-1:
        use A[i][j]
~~~

Vòng lặp trong truy cập các phần tử liền kề theo hàng. Nếu đảo thứ tự i và j, truy cập có thể nhảy theo cột và bỏ lỡ lợi ích của cache line.

Trong nhân ma trận, blocking thay đổi thứ tự vòng lặp để các tile A, B và C được tái sử dụng nhiều lần trước khi bị đẩy khỏi cache.

Một nguyên tắc thực tế là đưa các vòng lặp truy cập liên tiếp vào bộ nhớ vào phía trong, nhưng với thuật toán nhiều chiều cần xem đồng thời các mảng và vùng dữ liệu được tái sử dụng.

## 13. Phân tích số lần truyền dữ liệu

Khi tính I/O, hãy xác định rõ:

- Dữ liệu đầu vào có được đọc một lần hay nhiều lần?
- Kết quả trung gian có được giữ trong bộ nhớ nhanh không?
- Một block transfer mang bao nhiêu phần tử?
- Các khối được truy cập tuần tự hay ngẫu nhiên?
- Có ghi lại dữ liệu đã đọc hoặc ghi nhiều lần không?
- Dữ liệu có vừa trong cache ở một mức nào đó không?

Ví dụ, quét tuần tự một mảng N phần tử có thể cần khoảng:

\[
\Theta\left(\frac{N}{B}\right)
\]

block transfer, nếu mỗi khối chứa B phần tử và mỗi phần tử được đọc một lần.

Nếu thuật toán truy cập ngẫu nhiên N vị trí nằm ở N block khác nhau, số block transfer có thể lên đến \(\Theta(N)\). Hai thuật toán đều đọc N phần tử, nhưng chi phí I/O có thể khác nhau một hệ số gần B.

## 14. Mô hình cache lý tưởng và giới hạn thực tế

Một số kết quả cache-oblivious được chứng minh trong mô hình cache lý tưởng:

- Cache có dung lượng M.
- Dữ liệu được chuyển theo block B.
- Cache được giả sử kết hợp đầy đủ.
- Chính sách thay thế được giả sử tối ưu hoặc có tính chất phù hợp với chứng minh.
- Một số kết quả yêu cầu điều kiện tall-cache \(M=\Omega(B^2)\).

Cache thật có thể khác:

- Cache set-associative có thể xảy ra xung đột giữa các địa chỉ cùng ánh xạ vào một tập.
- Chính sách thay thế không nhất thiết tối ưu.
- Prefetcher có thể nạp trước dữ liệu tuần tự.
- TLB miss và page fault tạo thêm chi phí.
- Nhiều lõi cùng truy cập dữ liệu có thể gây tranh chấp hoặc false sharing.

Do đó, cận I/O lý thuyết giúp so sánh thiết kế, nhưng đo đạc trên hệ thống thật vẫn cần thiết để đánh giá hiệu năng cuối cùng.

## 15. Quy trình thiết kế và phân tích thuật toán có tính cục bộ

Khi tối ưu một thuật toán theo cache và I/O, hãy thực hiện:

1. **Xác định dữ liệu:** kích thước N, cách bố trí và thứ tự lưu trữ.
2. **Chọn mô hình:** RAM, cache hai tầng hay bộ nhớ ngoài.
3. **Ghi tham số:** dung lượng M và block size B.
4. **Xác định mẫu truy cập:** tuần tự, theo khối, theo cột hay ngẫu nhiên.
5. **Tìm cơ hội tái sử dụng:** dữ liệu nào có thể được dùng lại trước khi bị thay thế?
6. **Chọn chiến lược:** blocking/cache-aware hoặc chia để trị/cache-oblivious.
7. **Đếm block transfer:** tính số khối đọc, ghi và số lượt truyền.
8. **Kiểm tra giả định:** điều kiện tall-cache, bố trí ma trận, chính sách cache và mức bộ nhớ.
9. **Đo thực nghiệm:** dùng kích thước dữ liệu và kiến trúc đích để xác nhận cận có ý nghĩa thực tế.
10. **So sánh cả CPU và I/O:** không đánh đổi quá nhiều phép tính hoặc bộ nhớ phụ chỉ để giảm cache miss nếu tổng thời gian tăng.

## 16. Những lỗi thường gặp

- **Chỉ đếm phép tính:** thuật toán ít phép toán vẫn có thể tốn nhiều I/O.
- **Đồng nhất số phần tử đọc với số block transfer:** nhiều phần tử có thể nằm trong cùng một block.
- **Chọn tile quá lớn:** dữ liệu làm việc không vừa cache và bị thay thế liên tục.
- **Chọn tile quá nhỏ:** tăng overhead và không tận dụng được dung lượng cache.
- **Cho rằng cache-oblivious không cần mô hình cache:** chương trình không biết M, B nhưng chứng minh vẫn dùng các tham số này.
- **Bỏ qua thứ tự lưu trữ:** row-major và column-major có mẫu truy cập khác nhau.
- **Bỏ qua ghi dữ liệu:** chỉ đếm đọc mà quên ghi kết quả và ghi lại dữ liệu trung gian.
- **Dùng cận lý tưởng như thời gian thực tế:** cache associativity, TLB, prefetch và tranh chấp có thể thay đổi kết quả.
- **Không nêu điều kiện tall-cache:** một số cận cache-oblivious chỉ đúng dưới giả định này.

## 17. Ghi nhớ

Thuật toán cache-aware dùng thông tin về dung lượng cache M và block size B để chọn tile hoặc kích thước khối. Thuật toán cache-oblivious không dùng trực tiếp các thông số đó khi chạy; nó khai thác chia để trị và tính cục bộ ở nhiều quy mô.

Mô hình I/O đo số block transfer giữa bộ nhớ nhanh và chậm. Một thuật toán có thể thực hiện O(n³) phép tính nhưng cần số lần truyền dữ liệu khác nhau tùy cách tổ chức truy cập. Khi đánh giá, hãy tách số phép toán, số cache miss hoặc block transfer, bộ nhớ phụ và giả định của mô hình.
