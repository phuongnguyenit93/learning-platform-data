# Độ thưa của dữ liệu và số trạng thái thực sự đạt tới

Kích thước đầu vào không phải lúc nào cũng phản ánh trực tiếp lượng dữ liệu mà thuật toán phải xử lý. Một ma trận có thể chứa hàng triệu ô nhưng chỉ vài trăm ô khác 0. Một đồ thị có thể có rất nhiều đỉnh được khai báo nhưng chỉ một phần nhỏ có thể đi tới từ nguồn. Một bài toán trạng thái có thể có không gian lý thuyết rất lớn, trong khi thuật toán chỉ khám phá được một vùng nhỏ.

Khi phân tích các bài toán như vậy, cần tách **kích thước miền dữ liệu**, **số phần tử thực sự được lưu**, **số trạng thái có thể tồn tại** và **số trạng thái thực sự được thuật toán đạt tới**. Độ phức tạp có thể phụ thuộc vào từng đại lượng khác nhau. Nếu chỉ dùng một ký hiệu \(n\) cho tất cả, ta dễ đánh giá quá cao hoặc quá thấp chi phí.

Sau bài học, người học có thể:

- Phân biệt đầu vào dày (dense) và đầu vào thưa (sparse).
- Mô tả độ thưa bằng số phần tử khác 0 hoặc số cạnh so với kích thước miền.
- Phân tích thời gian và bộ nhớ theo số phần tử thực sự được lưu.
- Phân biệt toàn bộ không gian trạng thái với tập trạng thái đạt tới từ trạng thái ban đầu.
- Lập cận thời gian theo số trạng thái và số chuyển tiếp được khám phá.
- So sánh cách duyệt tường minh, biểu diễn thưa và sinh trạng thái khi cần.
- Nhận biết chi phí khởi tạo, đọc đầu vào, sinh láng giềng và xuất kết quả có thể chi phối cận tổng.

## 1. Nhiều đại lượng có thể mô tả một đầu vào

Giả sử một bài toán nhận một cấu trúc có kích thước miền \(N\), nhưng chỉ có \(M\) mục chứa thông tin khác rỗng. Ta có thể dùng:

- \(N\): số vị trí, ô, cặp hoặc trạng thái có thể có trong miền.
- \(M\): số mục thực sự được lưu hoặc khác giá trị mặc định.
- \(\rho=M/N\): mật độ (density), nếu \(N>0\).
- \(R\): số trạng thái thực sự được thuật toán khám phá.
- \(T_R\): số chuyển tiếp hoặc quan hệ được kiểm tra khi xử lý các trạng thái đó.

Các đại lượng này không đồng nghĩa. Chẳng hạn, một đồ thị có \(V\) đỉnh và \(E\) cạnh có thể được lưu thưa khi \(E\ll V^2\). Một thuật toán bắt đầu từ nguồn \(s\) có thể chỉ đạt tới \(R\ll V\) đỉnh. Số cạnh nối giữa các đỉnh đạt tới có thể nhỏ hơn nhiều so với tổng số cạnh \(E\).

Độ phức tạp nên được viết theo đúng đại lượng chi phối thao tác. Ví dụ, duyệt toàn bộ danh sách kề có chi phí \(O(V+E)\), còn duyệt từ một nguồn có thể chỉ cần xử lý vùng đạt tới. Nếu cài đặt vẫn khởi tạo một mảng visited kích thước \(V\), chi phí \(O(V)\) đó vẫn phải được tính dù chỉ có ít đỉnh được thăm.

## 2. Đầu vào dày và đầu vào thưa

Một cấu trúc là dày khi phần lớn vị trí trong miền đều chứa thông tin có ý nghĩa. Cấu trúc là thưa khi phần lớn vị trí không có dữ liệu hoặc mang giá trị mặc định.

Ví dụ:

- Ma trận \(n\times n\) có tối đa \(n^2\) ô; nếu chỉ có \(m\) ô khác 0 và \(m\ll n^2\), ma trận thưa.
- Đồ thị đơn vô hướng có tối đa \(V(V-1)/2\) cạnh; nếu \(E\ll V^2\), đồ thị thưa.
- Bảng ghi sự kiện theo thời gian có thể có miền thời gian rất dài nhưng chỉ một số ít thời điểm phát sinh sự kiện.
- Một hệ thống trạng thái có thể có rất nhiều trạng thái hợp lệ về mặt biểu diễn, nhưng các quy tắc chuyển chỉ cho phép đạt tới một phần nhỏ từ trạng thái ban đầu.

Với miền có \(N\) vị trí và \(M\) mục khác mặc định, mật độ được định nghĩa:

\[
\rho=\frac{M}{N}.
\]

Đối với ma trận vuông \(n\times n\), có thể dùng:

\[
\rho=\frac{M}{n^2}.
\]

Đối với đồ thị vô hướng đơn, mật độ thường được chuẩn hóa theo số cạnh tối đa:

\[
\rho=\frac{2E}{V(V-1)},\qquad V>1.
\]

Mật độ là đại lượng mô tả cấu trúc, không phải tự nó là độ phức tạp. Một thuật toán có thể chạy theo \(M\), theo \(N\), hoặc theo cả hai tùy cách cài đặt.

## 3. Biểu diễn thưa và chi phí lưu trữ

Nếu lưu một ma trận đầy đủ, ta dành chỗ cho cả các ô bằng 0. Bộ nhớ là \(O(n^2)\), dù chỉ có \(M\) ô khác 0. Nếu dùng danh sách tọa độ hoặc cấu trúc CSR (Compressed Sparse Row), ta chỉ lưu các giá trị khác 0 và chỉ số cần thiết.

Một biểu diễn thưa thường cần:

- Giá trị của mỗi mục khác 0.
- Chỉ số cột hoặc khóa xác định vị trí.
- Cấu trúc ranh giới để biết mục nào thuộc hàng, nhóm hoặc phân vùng nào.

Với \(M\) mục khác 0, bộ nhớ có thể là \(O(n+M)\) cho CSR của ma trận có \(n\) hàng, hoặc \(O(M)\) cộng phần metadata cần thiết cho một danh sách tọa độ. Chi phí chính xác phụ thuộc số bit của chỉ số và giá trị, không chỉ số lượng mục.

### Ví dụ ma trận

Ma trận \(5\times5\):

    0  0  0  7  0
    0  0  0  0  0
    0  3  0  0  0
    0  0  0  0  9
    0  0  0  0  0

Có \(N=25\) ô nhưng chỉ \(M=3\) ô khác 0. Mật độ là \(3/25\). Biểu diễn đầy đủ lưu 25 giá trị; danh sách tọa độ chỉ cần lưu ba bộ (hàng, cột, giá trị), cộng metadata nếu có.

Nếu thuật toán phải đọc từng ô của ma trận đầu vào đầy đủ, thời gian đọc vẫn là \(\Theta(n^2)\), kể cả khi chỉ có ba giá trị khác 0. Muốn đạt chi phí theo \(M\), dữ liệu phải được cung cấp hoặc chuyển đổi sang định dạng thưa mà không cần quét toàn bộ miền dày.

## 4. Chi phí phụ thuộc định dạng đầu vào

Hai tệp có thể mô tả cùng một cấu trúc nhưng có độ dài mã hóa khác nhau. Ma trận đầy đủ ghi tất cả \(N\) ô; định dạng thưa chỉ ghi \(M\) mục và thông tin định vị.

Gọi \(L\) là số ký tự hoặc byte của đầu vào đã mã hóa. Bất kỳ thuật toán nào cần đọc toàn bộ tệp đều có cận thời gian \(\Omega(L)\) chỉ cho việc đọc dữ liệu. Vì vậy:

- Nếu đầu vào được cung cấp dạng ma trận đầy đủ, chi phí đọc có thể là \(\Theta(N)\).
- Nếu đầu vào được cung cấp dạng danh sách các mục khác 0, chi phí đọc có thể là \(\Theta(M)\) cộng metadata.
- Nếu đầu vào được tạo sẵn trong bộ nhớ bằng một cấu trúc truy cập trực tiếp, chi phí khởi tạo có thể đã được tính ở bước trước và cần nêu rõ ranh giới đo.

Không thể tuyên bố thuật toán chạy \(O(M)\) toàn bộ nếu nó phải quét một tệp dài \(\Theta(N)\) để tìm \(M\) mục khác 0. Có thể nói phần xử lý sau khi nhận được danh sách thưa là \(O(M)\), nhưng phải tách riêng bước đọc hoặc chuyển đổi.

## 5. Ví dụ đồ thị thưa: danh sách kề và ma trận kề

Với đồ thị \(G=(V,E)\), danh sách kề lưu các cạnh thực sự tồn tại. Tổng số phần tử trong danh sách kề là \(E\) với đồ thị có hướng và \(2E\) với đồ thị vô hướng. Bộ nhớ là \(O(V+E)\).

Ma trận kề dùng \(V\times V\) ô, nên bộ nhớ là \(O(V^2)\). Kiểm tra một cạnh \((u,v)\) mất \(O(1)\), nhưng liệt kê hàng xóm của \(u\) cần quét \(V\) ô.

| Thao tác | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Bộ nhớ | \(O(V+E)\) | \(O(V^2)\) |
| Kiểm tra cạnh cụ thể | \(O(\deg(u))\) với danh sách thường | \(O(1)\) |
| Liệt kê hàng xóm của \(u\) | \(O(\deg(u))\) | \(O(V)\) |
| Duyệt toàn đồ thị bằng BFS/DFS | \(O(V+E)\) | \(O(V^2)\) |

Khi \(E=O(V)\), danh sách kề cho phép duyệt trong \(O(V)\), còn ma trận vẫn cần \(O(V^2)\) ô quét. Khi đồ thị dày với \(E=\Theta(V^2)\), hai cách biểu diễn có thể cho cùng bậc thời gian duyệt, nhưng khác nhau về bộ nhớ và thao tác kiểm tra cạnh.

## 6. Không gian trạng thái và tập trạng thái đạt tới

Nhiều bài toán không nhận một đồ thị tường minh. Thay vào đó, trạng thái và các bước chuyển được mô tả bằng quy tắc. Ta có thể xem chúng như một đồ thị trạng thái ngầm định (implicit state graph):

- Mỗi đỉnh là một trạng thái hợp lệ.
- Có cạnh \(u\to v\) nếu một thao tác hợp lệ chuyển trạng thái \(u\) thành \(v\).
- \(s\) là trạng thái ban đầu.
- Mục tiêu là tìm trạng thái đích, kiểm tra khả năng đạt tới hoặc duyệt các trạng thái cần thiết.

Gọi \(S\) là tổng số trạng thái có thể có theo cách biểu diễn. Gọi \(R\) là số trạng thái thực sự đạt tới từ \(s\). Luôn có:

\[
R\le S.
\]

Nếu \(S\) rất lớn nhưng \(R\) nhỏ, duyệt theo vùng đạt tới có thể tiết kiệm đáng kể. Tuy nhiên, để khám phá một trạng thái, thuật toán phải sinh các chuyển tiếp có thể đi ra từ nó. Vì thế, không chỉ đếm \(R\); cần đếm cả số chuyển tiếp được sinh hoặc kiểm tra.

Đặt \(T_R\) là tổng số chuyển tiếp ứng viên được xét khi xử lý các trạng thái đạt tới. Nếu mỗi trạng thái được đưa vào hàng đợi hoặc ngăn xếp tối đa một lần, thời gian duyệt thường có dạng:

\[
O(R+T_R),
\]

cộng chi phí khởi tạo và chi phí sinh từng chuyển tiếp nếu chúng không phải hằng số.

## 7. Duyệt trạng thái ngầm định

BFS hoặc DFS không nhất thiết cần lưu trước toàn bộ đồ thị trạng thái. Ta có thể sinh các trạng thái kế tiếp ngay khi xử lý trạng thái hiện tại:

    search(start):
        frontier = queue containing start
        visited = {start}

        while frontier is not empty:
            u = remove one state from frontier

            if isGoal(u):
                return u

            for v in generateSuccessors(u):
                if v not in visited:
                    visited.add(v)
                    frontier.add(v)

        return NO_SOLUTION

Nếu có \(R\) trạng thái được khám phá và tổng cộng \(T_R\) chuyển tiếp ứng viên được sinh, thời gian phần duyệt là \(O(R+T_R)\) khi kiểm tra visited và sinh mỗi chuyển tiếp có chi phí hằng số kỳ vọng. Nếu sinh láng giềng cần tính toán phức tạp, phải cộng chi phí đó.

Với đồ thị ngầm định, số chuyển tiếp ứng viên có thể lớn hơn số cạnh hữu ích. Ví dụ, một trạng thái có thể thử nhiều thao tác nhưng phần lớn bị loại do vi phạm ràng buộc hoặc dẫn đến trạng thái đã thăm. Chi phí kiểm tra các thao tác bị loại vẫn phải tính.

## 8. Số trạng thái đạt tới không tự động là cận đầy đủ

Giả sử chỉ có \(R\) trạng thái được đánh dấu, nhưng để xử lý mỗi trạng thái phải thử \(b\) thao tác. Khi đó số chuyển tiếp ứng viên có thể là:

\[
T_R=O(bR).
\]

Nếu \(b\) là hằng số, ta có \(O(R)\). Nếu \(b\) tăng theo \(n\), thời gian không còn tuyến tính theo \(R\).

Ví dụ, một trạng thái biểu diễn tập con của \(n\) phần tử. Từ mỗi trạng thái, thuật toán có thể thử thêm từng phần tử chưa chọn, nên số thao tác ứng viên lên đến \(O(n)\) cho một trạng thái. Nếu chỉ ghi \(O(R)\) mà bỏ qua chi phí sinh ứng viên, ta đã bỏ mất hệ số phụ thuộc \(n\).

Ngoài ra, nếu dùng mảng visited kích thước \(S\), khởi tạo mảng tốn \(O(S)\) dù chỉ đạt tới \(R\) trạng thái. Có thể dùng hash set hoặc cấu trúc thưa để lưu các trạng thái đã gặp, nhưng chi phí tra cứu thường là kỳ vọng \(O(1)\) với hash hoặc \(O(\log R)\) với cây cân bằng. Lựa chọn biểu diễn làm thay đổi cận tổng.

## 9. Ví dụ: mê cung và không gian trạng thái lớn

Một mê cung có \(N\) ô lưới. Mỗi ô đi được là một trạng thái; các cạnh nối các ô kề nhau có thể đi qua. Nếu bắt đầu ở một ô \(s\), BFS chỉ khám phá vùng ô có thể tới từ \(s\).

Gọi \(R\) là số ô thực sự đạt tới. Mỗi ô có tối đa bốn hàng xóm, nên số chuyển tiếp ứng viên không vượt quá \(4R\). Với một cấu trúc visited có chi phí tra cứu hằng số:

\[
T=O(R),\qquad S=O(R)
\]

cho phần tìm kiếm và lưu trạng thái đạt tới.

Nếu lưới được cung cấp dưới dạng ma trận đầy đủ \(n\times m\), đọc đầu vào và có thể cả khởi tạo mảng visited vẫn tốn \(O(nm)\). Vì vậy, cận toàn bộ có thể là \(O(nm+R)\), thường rút gọn thành \(O(nm)\) do \(R\le nm\). Lợi ích theo \(R\) rõ hơn khi trạng thái được sinh ngầm định hoặc biểu diễn thưa và không cần quét toàn lưới.

Nếu chỉ cần tìm một đường đến đích và dừng khi phát hiện đích, số trạng thái đã khám phá có thể nhỏ hơn vùng đạt tới đầy đủ. Gọi \(R'\) và \(T'\) là số trạng thái và chuyển tiếp đã xét trước khi dừng; chi phí thực tế là theo \(R'\) và \(T'\), nhưng cận xấu nhất vẫn có thể là toàn bộ vùng đạt tới.

## 10. Ví dụ: quy hoạch động thưa cho Subset Sum

Cho các số nguyên dương \(a_1,\ldots,a_n\) và mục tiêu \(T\). Bài toán quyết định hỏi có tập con nào có tổng đúng bằng \(T\) không.

Quy hoạch động dày thường dùng mảng Boolean có \(T+1\) trạng thái tổng:

    reachable[0] = true
    for each a in values:
        for sum from T down to a:
            reachable[sum] |= reachable[sum - a]

Thời gian là \(O(nT)\), bộ nhớ \(O(T)\). Đây là thuật toán giả đa thức theo giá trị số \(T\).

Nhưng nếu chỉ có ít tổng thực sự đạt được ở mỗi bước, có thể lưu tập các tổng đạt tới thay vì toàn bộ \(T+1\) trạng thái. Gọi \(R_i\) là số tổng đạt tới sau khi xử lý \(i\) phần tử. Mỗi bước tạo các tổng cũ và các tổng mới bằng cách cộng \(a_i\), rồi loại tổng vượt \(T\) và trùng lặp.

Với hash set, một cách triển khai có thể có thời gian kỳ vọng:

\[
O\left(\sum_{i=1}^{n}R_i\right)
\]

và bộ nhớ phụ \(O(\max_i R_i)\), nếu cập nhật tập kế tiếp và tra cứu hash có chi phí kỳ vọng hằng số. Với cây cân bằng, mỗi lần thêm hoặc kiểm tra có thể tốn \(O(\log R_i)\), nên cận tăng tương ứng.

Trong trường hợp xấu nhất, số tổng đạt tới có thể là \(\Theta(T)\), nên biểu diễn thưa không cải thiện bậc. Khi các giá trị \(a_i\) có cấu trúc khiến chỉ một số ít tổng xuất hiện, nó có thể giảm đáng kể công việc. Cần bảo đảm cập nhật theo từng phần tử chỉ dùng các tổng của bước trước; nếu sửa tập tại chỗ theo chiều không phù hợp, một phần tử có thể bị dùng nhiều lần và làm sai phiên bản 0/1.

## 11. Trạng thái đạt tới trong tìm kiếm và tối ưu

Với bài toán tìm kiếm, ta thường không cần duyệt mọi trạng thái. Có thể dừng khi tìm thấy một trạng thái đích. Nếu mục tiêu là xác nhận không tồn tại lời giải, thuật toán thường phải khám phá toàn bộ phần trạng thái có thể đạt tới theo quy tắc chuyển, trừ khi có cận hoặc lập luận khác cho phép dừng sớm.

Với BFS trên đồ thị không trọng số, khi một đỉnh được phát hiện lần đầu, khoảng cách ngắn nhất theo số cạnh đã được xác định. Nếu chỉ cần đường đi đến một đích, có thể dừng khi đích được phát hiện hoặc khi được lấy khỏi hàng đợi, tùy điều kiện cài đặt và yêu cầu.

Với Dijkstra trên trọng số không âm, một đỉnh được chốt khi lấy ra khỏi hàng đợi ưu tiên với khóa khoảng cách nhỏ nhất hiện tại. Thuật toán chỉ cần xử lý các đỉnh đạt tới từ nguồn, nhưng vẫn phải xét các cạnh đi ra từ những đỉnh được chốt.

Nếu dùng danh sách kề và heap phù hợp, một cận thường gặp cho vùng đạt tới là:

\[
O((R+E_R)\log R),
\]

với \(R\) đỉnh và \(E_R\) cạnh được xét trong vùng đó, dưới cách cài đặt heap có kích thước được kiểm soát theo \(R\). Với heap lười có thể giữ nhiều bản ghi, biểu thức chi tiết có thể phụ thuộc \(E_R\), chẳng hạn \(O(E_R\log E_R)\). Không nên bỏ qua cấu trúc hàng đợi ưu tiên khi chuyển từ BFS sang Dijkstra.

## 12. Tham số hóa theo cấu trúc dữ liệu

Đôi khi số lượng đầu vào thô \(n\) không phải đại lượng quyết định độ khó. Một tham số \(k\) mô tả cấu trúc hoặc giới hạn đặc biệt có thể giúp phân tích rõ hơn:

- \(m\): số cạnh trong đồ thị, khi so với số đỉnh \(V\).
- \(R\): số trạng thái đạt tới trong không gian trạng thái.
- \(k\): số biến, số thành phần, số lựa chọn hoặc độ rộng cấu trúc được giới hạn.
- \(d\): số giá trị phân biệt trong dữ liệu.
- \(z\): số phần tử khác 0 trong một ma trận.

Một thuật toán có thể có thời gian \(O(n+k)\), \(O(n+d)\), hoặc \(O(R+T_R)\) thay vì chỉ \(O(n^2)\). Những biểu thức này cho biết chi phí phụ thuộc vào phần nào của dữ liệu.

Trong phân tích tham số hóa, ta thường tìm dạng:

\[
T(n,k)=f(k)\,n^c,
\]

trong đó \(c\) là hằng số độc lập với \(k\), còn \(f(k)\) chỉ phụ thuộc tham số. Đây là dạng thời gian cố định theo tham số (fixed-parameter tractable, FPT). Không phải mọi biểu thức có \(k\) đều là FPT: \(n^k\) có số mũ phụ thuộc \(k\), nên không có dạng trên với \(c\) cố định.

Độ thưa hoặc số trạng thái đạt tới có thể đóng vai trò tham số mô tả cấu trúc, nhưng không tự động làm bài toán FPT. Cần chứng minh cận theo \(n\), \(k\) và chi phí xử lý mỗi trạng thái.

## 13. Mật độ thay đổi theo kích thước

Khi \(N\) tăng, số mục khác 0 \(M\) có thể tăng theo nhiều quy luật:

- **Rất thưa:** \(M=O(1)\).
- **Thưa tuyến tính:** \(M=\Theta(N)\).
- **Dày:** \(M=\Theta(N^2)\) trong miền có kích thước bình phương.
- **Trung gian:** \(M=\Theta(N\log N)\) hoặc các hàm khác.

Hai đầu vào cùng có \(N\) vị trí nhưng có thể tạo ra chi phí xử lý rất khác nếu thuật toán chỉ duyệt các mục khác 0. Ví dụ, một ma trận \(n\times n\) với \(M=O(n)\) có thể được lưu trong \(O(n)\) bộ nhớ theo dạng thưa, trong khi ma trận dày cần \(O(n^2)\).

Không nên dùng nhãn “thưa” mà không nêu quan hệ tiệm cận. Với một kích thước cố định, mật độ 10% có thể được gọi là thưa theo kinh nghiệm, nhưng khi phân tích tiệm cận cần nói \(M\) tăng thế nào theo \(N\).

## 14. Bộ nhớ: miền tiềm năng và vùng đã khám phá

Phân tích bộ nhớ cũng cần phân biệt:

- Bộ nhớ để mô tả toàn bộ miền trạng thái \(S\).
- Bộ nhớ để lưu trạng thái đã khám phá \(R\).
- Bộ nhớ frontier (hàng đợi hoặc ngăn xếp) đang chờ xử lý.
- Bộ nhớ cho các chuyển tiếp hoặc tiền nhiệm.
- Bộ nhớ cho đường đi hoặc kết quả được xuất.

Nếu đánh dấu bằng mảng Boolean kích thước \(S\), bộ nhớ là \(O(S)\) dù chỉ có \(R\) trạng thái đạt tới. Nếu lưu các khóa trạng thái trong hash set, bộ nhớ có thể là \(O(R)\) kỳ vọng theo số mục, cộng chi phí biểu diễn mỗi trạng thái và overhead của bảng.

Frontier có thể lớn đến \(O(R)\) trong trường hợp xấu nhất. Nếu cần lưu parent cho mọi trạng thái đạt tới để khôi phục đường đi, bộ nhớ cũng là \(O(R)\), nhưng mỗi trạng thái phải có một khóa hoặc chỉ số nhận diện.

Nếu trạng thái là một vector dài \(d\), việc lưu \(R\) trạng thái có thể cần \(O(Rd)\) ô, không phải \(O(R)\) từ máy. Cần nêu đơn vị đo và kích thước một trạng thái.

## 15. Đo thực nghiệm trên dữ liệu thưa

Để đánh giá một thuật toán theo độ thưa hoặc số trạng thái đạt tới, chỉ thay đổi \(n\) là chưa đủ. Nên đo các đại lượng trực tiếp:

- Kích thước miền \(N\).
- Số mục khác 0 hoặc số cạnh \(M\).
- Mật độ \(\rho=M/N\) hoặc tỷ lệ chuẩn hóa phù hợp.
- Số trạng thái được khám phá \(R\).
- Số chuyển tiếp ứng viên được sinh và số chuyển tiếp hợp lệ \(T_R\).
- Số lần kiểm tra visited hoặc tra cứu trong cấu trúc thưa.
- Bộ nhớ đỉnh của tập visited và frontier.
- Thời gian đọc đầu vào và thời gian xử lý sau khi đọc.

Một thí nghiệm có thể giữ \(N\) cố định rồi thay đổi \(M\), hoặc giữ mật độ cố định khi tăng \(N\). Với không gian trạng thái, có thể giữ tổng số trạng thái tiềm năng gần như nhau nhưng thay đổi cấu trúc chuyển để vùng đạt tới \(R\) khác nhau.

Nên kiểm tra cả trường hợp:

- Trạng thái đích gần nguồn, thuật toán dừng sớm.
- Hầu hết trạng thái đều đạt tới.
- Không có đường đến đích, buộc phải khám phá hết vùng có thể tới.
- Nhiều chuyển tiếp ứng viên dẫn đến trạng thái đã thăm.
- Dữ liệu dày bất ngờ hoặc cấu trúc đầu vào không thưa như giả định.

Đo riêng các giai đoạn giúp nhận ra chi phí đọc tệp, khởi tạo visited hoặc sinh láng giềng có đang chi phối kết quả hay không.

## 16. Quy trình phân tích theo độ thưa và trạng thái đạt tới

Khi gặp một bài toán có dữ liệu thưa hoặc không gian trạng thái lớn, hãy thực hiện:

1. **Xác định miền tiềm năng.** Có bao nhiêu ô, cạnh, khóa, cấu hình hoặc trạng thái có thể có?
2. **Đếm dữ liệu hiện hữu.** Có bao nhiêu mục khác 0, cạnh thực sự tồn tại hoặc trạng thái hợp lệ được lưu?
3. **Xác định định dạng đầu vào.** Dữ liệu được cung cấp dày hay thưa? Chi phí đọc là bao nhiêu?
4. **Xác định vùng được xử lý.** Thuật toán duyệt tất cả dữ liệu hay chỉ vùng đạt tới từ nguồn?
5. **Đếm chuyển tiếp.** Mỗi trạng thái tạo bao nhiêu ứng viên? Có bao nhiêu ứng viên bị loại hoặc trùng?
6. **Tính chi phí mỗi bước.** Sinh trạng thái, kiểm tra ràng buộc, tra cứu visited và cập nhật frontier tốn bao nhiêu?
7. **Tính chi phí khởi tạo.** Mảng kích thước toàn miền có thể làm mất lợi ích của xử lý thưa.
8. **Tách thời gian và bộ nhớ.** Dùng \(N,M,R,T_R\) cho đúng thành phần, không gộp mọi thứ thành một \(n\).
9. **Xét điều kiện dừng.** Tìm thấy đích có thể dừng sớm; chứng minh không có nghiệm thường cần duyệt rộng hơn.
10. **Nêu giả định triển khai.** Hash set cho cận kỳ vọng; cây cân bằng cho cận logarit; biểu diễn trạng thái có thể có kích thước lớn.

Một mẫu biểu thức tổng quát cho duyệt trạng thái ngầm định là:

\[
T= T_{\mathrm{input}}+T_{\mathrm{init}}
+\sum_{u\in R}C_{\mathrm{generate}}(u)
+T_{\mathrm{visited}}+T_{\mathrm{output}}.
\]

Biểu thức này giúp xác định phần nào thực sự tỷ lệ với số trạng thái đạt tới và phần nào còn phụ thuộc miền tiềm năng hoặc định dạng đầu vào.

## 17. Những lỗi phân tích thường gặp

**Đồng nhất kích thước miền với số mục có dữ liệu.** Ma trận \(n\times n\) có \(n^2\) vị trí nhưng có thể chỉ có \(M\) mục khác 0. Cần nêu rõ thuật toán đọc định dạng nào.

**Đồng nhất số trạng thái tiềm năng với số trạng thái đạt tới.** Một không gian có \(S\) trạng thái không có nghĩa thuật toán phải khám phá hết \(S\). Ngược lại, muốn chứng minh không có nghiệm có thể buộc phải duyệt toàn vùng đạt tới.

**Chỉ đếm trạng thái, bỏ qua chuyển tiếp.** Mỗi trạng thái có thể sinh nhiều thao tác ứng viên. Chi phí thường là \(O(R+T_R)\), không chỉ \(O(R)\).

**Bỏ qua khởi tạo cấu trúc kích thước toàn miền.** Một mảng visited có \(S\) ô tốn \(O(S)\) thời gian khởi tạo và bộ nhớ, dù chỉ có \(R\) trạng thái được thăm. Dùng cấu trúc thưa có thể giảm chi phí nhưng thay đổi chi phí tra cứu.

**Tuyên bố xử lý \(O(M)\) nhưng phải quét \(O(N)\) để tìm dữ liệu.** Cần tách chi phí chuyển đổi hoặc đọc định dạng dày khỏi phần xử lý danh sách thưa.

**Dùng hash set và khẳng định cận xấu nhất \(O(1)\).** Tra cứu hash thường có kỳ vọng \(O(1)\) dưới giả định phù hợp; trường hợp xấu nhất có thể lớn hơn. Nếu cần cận xác định, hãy nêu cấu trúc và chi phí tương ứng.

**Cho rằng ít trạng thái đạt tới luôn đồng nghĩa chạy nhanh.** Sinh mỗi trạng thái có thể tốn nhiều thời gian hoặc bộ nhớ. Cần tính kích thước biểu diễn và chi phí tạo trạng thái.

**Không phân biệt dừng sớm với duyệt đầy đủ.** Tìm thấy một đích có thể kết thúc sớm; xác nhận không có đích thường cần xét mọi trạng thái có thể đạt tới.

## 18. Bài tập tự kiểm tra

### Bài 1. Độ thưa của ma trận

Một ma trận \(1.000\times1.000\) có 2.000 ô khác 0. Hãy tính mật độ và so sánh bậc bộ nhớ của cách lưu đầy đủ với cách lưu danh sách các mục khác 0, chưa tính chi tiết chỉ số.

**Gợi ý:** Miền có \(10^6\) ô; biểu diễn đầy đủ tỷ lệ với \(10^6\), biểu diễn thưa tỷ lệ với số mục khác 0.

### Bài 2. Đồ thị đạt tới một phần

Một đồ thị có \(V=100.000\) đỉnh và \(E=300.000\) cạnh. Từ nguồn \(s\), chỉ có \(R=400\) đỉnh đạt tới và tổng số cạnh trong danh sách của các đỉnh được xử lý là \(T_R=1.200\). Hãy viết cận cho BFS theo vùng đạt tới và giải thích chi phí nào vẫn có thể là \(O(V)\).

**Gợi ý:** Phân biệt duyệt cạnh vùng đạt tới với khởi tạo mảng visited kích thước \(V\).

### Bài 3. Sinh trạng thái

Một trò chơi có \(R\) trạng thái được khám phá. Mỗi trạng thái thử tối đa \(b\) thao tác, trong đó \(b=n\). Hãy viết cận theo \(R\) và \(n\), rồi giải thích vì sao không thể rút gọn thành \(O(R)\) nếu \(n\) tăng.

**Gợi ý:** Đếm tổng số ứng viên chuyển tiếp.

### Bài 4. Quy hoạch động thưa

Trong bài toán Subset Sum, sau mỗi phần tử chỉ có \(R_i\) tổng khác nhau đạt tới. Hãy mô tả cận thời gian kỳ vọng khi lưu các tổng trong hash set và nêu trường hợp biểu diễn thưa không cải thiện bậc.

**Gợi ý:** Cộng số tổng được xử lý qua từng bước; xét trường hợp \(R_i\) đạt đến \(\Theta(T)\).

### Bài 5. Đọc đầu vào và xử lý

Một tệp ma trận đầy đủ có \(N\) ô nhưng chỉ \(M\) ô khác 0. Thuật toán sau khi có danh sách thưa chỉ cần \(O(M)\) thời gian. Vì sao tổng thời gian vẫn có thể là \(\Theta(N+M)\)? Làm thế nào để giảm chi phí đọc?

**Gợi ý:** Xét cận dưới đọc toàn bộ tệp và định dạng lưu trực tiếp các mục khác 0.

## 19. Kết luận

Độ thưa của dữ liệu và số trạng thái thực sự đạt tới là hai cách mô tả lượng công việc có thể nhỏ hơn nhiều so với miền tiềm năng. Với dữ liệu thưa, thuật toán có thể xử lý \(M\) mục hiện hữu thay vì quét \(N\) vị trí. Với không gian trạng thái ngầm định, thuật toán có thể chỉ khám phá \(R\) trạng thái và \(T_R\) chuyển tiếp thay vì liệt kê toàn bộ \(S\) trạng thái.

Những cận như \(O(M)\) hoặc \(O(R+T_R)\) chỉ đúng khi chi phí đọc, khởi tạo, sinh chuyển tiếp, kiểm tra trạng thái và xuất kết quả đã được tính phù hợp. Hãy luôn tách miền tiềm năng, dữ liệu hiện hữu, vùng đạt tới và số chuyển tiếp được xét; đó là cơ sở để chọn biểu diễn thưa và phân tích đúng chi phí của thuật toán.
