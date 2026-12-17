# Mô hình hóa chi phí kết nối bằng cây khung

Một đề bài yêu cầu nối các địa điểm với tổng chi phí nhỏ nhất thường gợi đến cây khung nhỏ nhất. Tuy nhiên, điều quyết định lời giải là cách diễn đạt yêu cầu bằng đồ thị: những đối tượng nào bắt buộc được kết nối, liên kết nào thực sự được phép xây, và trọng số đang đo chi phí xây dựng hay chi phí đi lại?

Bài học này xây dựng mô hình từ các câu hỏi đó, giải thích vì sao cây xuất hiện trong bài toán kết nối, rồi chuyển mô hình thành lời giải có thể cài đặt trong một cuộc thi lập trình. Các số liệu minh họa trong bài được đặt riêng để làm rõ từng quyết định mô hình hóa.

## 1. Kết quả cần đạt

Sau bài học, bạn cần làm được các việc sau:

- Chuyển một yêu cầu kết nối thành đồ thị vô hướng có trọng số, nêu rõ ý nghĩa đỉnh, cạnh và chi phí.
- Giải thích điều kiện để bài toán mạng kết nối rẻ nhất có một lời giải tối ưu là cây.
- Phân biệt cây khung bất kỳ, cây khung nhỏ nhất và cây đường đi ngắn nhất.
- Phát hiện trường hợp không tồn tại cây khung; xử lý đúng một đỉnh, cạnh song song, cạnh tự nối và chi phí bằng không.
- Chọn cách biểu diễn đồ thị và thuật toán phù hợp với giới hạn thời gian, bộ nhớ.
- Biến liên kết có sẵn hoặc lựa chọn xây trạm thành mô hình kết nối thích hợp.
- Tự xây dựng những ca nhỏ có thể phát hiện sai mô hình trước khi phân tích lỗi cài đặt.

Kiến thức nền cần có là đồ thị vô hướng, thành phần liên thông, chu trình và ý nghĩa của một tổng trọng số. Phần cài đặt sẽ giới thiệu đủ giao diện của DSU để theo dõi lời giải.

## 2. Bắt đầu từ một hợp đồng mô hình

Giả sử có nhiều cơ sở cần nối mạng. Khi chọn xây một tuyến cáp, ta trả chi phí xây tuyến đó đúng một lần. Sau khi hoàn thành, dữ liệu có thể truyền theo cả hai chiều trên tuyến cáp, và có thể đi qua cơ sở trung gian.

Nếu đề chỉ yêu cầu mọi cơ sở liên lạc được với nhau, ta không cần xây cáp trực tiếp giữa mọi cặp. Một chuỗi liên kết qua nhiều cơ sở đã thỏa mãn tính liên thông.

Trước khi gọi tên thuật toán, hãy điền bảng sau cho bài đang giải.

| Thành phần | Câu hỏi phải trả lời | Cách hiểu trong ví dụ mạng cáp |
|---|---|---|
| Đỉnh | Những đối tượng nào phải được phục vụ? | Mỗi cơ sở là một đỉnh |
| Cạnh ứng viên | Có thể xây trực tiếp liên kết nào? | Một tuyến cáp được phép xây giữa hai cơ sở |
| Hướng | Đi từ u sang v có đồng nghĩa đi từ v sang u không? | Có, nên cạnh vô hướng |
| Trọng số | Khi chọn cạnh, ta phải trả bao nhiêu? | Chi phí xây toàn tuyến cáp một lần |
| Điều kiện hợp lệ | Mạng cuối cùng phải bảo đảm điều gì? | Mọi cặp cơ sở có đường đi |
| Hàm mục tiêu | Đại lượng nào được tối thiểu hóa? | Tổng chi phí các tuyến được chọn |
| Ràng buộc bổ sung | Có giới hạn băng thông, độ trễ, số cổng hay dự phòng không? | Chưa có trong mô hình cơ bản |

Bảng này là hợp đồng giữa đề bài và thuật toán. Nếu một dòng chưa rõ, việc viết Kruskal ngay có thể chỉ tạo ra một lời giải đúng cho một bài toán khác.

### 2.1. Đỉnh phải bao phủ đúng tập bắt buộc

Nếu có n cơ sở bắt buộc được nối, đồ thị phải có đủ n đỉnh, kể cả cơ sở không xuất hiện ở bất kỳ cạnh đầu vào nào. Cơ sở không có cạnh chính là một lý do khiến kết nối toàn bộ bất khả thi khi n lớn hơn 1.

Không lấy số đỉnh bằng số nhãn khác nhau xuất hiện trong danh sách cạnh, trừ khi đề định nghĩa tập đỉnh theo cách đó. Với đầu vào khai báo n đỉnh đánh số từ 1 đến n, phải giữ nguyên cả tập này.

Nếu nhãn là tên hoặc số rất lớn, có thể nén nhãn sang chỉ số liên tiếp. Việc nén phải bao gồm mọi đối tượng bắt buộc, không chỉ hai đầu các cạnh đọc được.

### 2.2. Cạnh diễn tả khả năng xây, không diễn tả một lời hứa

Một cạnh (u, v, w) có nghĩa là có thể chọn xây liên kết u–v với chi phí w. Nó chưa có nghĩa liên kết đó đã tồn tại hoặc bắt buộc phải được chọn.

Nếu giữa hai đỉnh không có cạnh, điều đó thường có nghĩa không được xây trực tiếp. Không tự thêm cạnh trọng số 0 để lấp chỗ trống trong ma trận.

Một cạnh đắt vẫn là cạnh khả thi. Ngược lại, một tuyến bị cấm không trở thành khả thi chỉ vì ta gán cho nó một số rất lớn. Trong biểu diễn bằng danh sách cạnh, bỏ hẳn tuyến bị cấm thường rõ nghĩa hơn.

### 2.3. Trọng số phải cộng được theo đúng quyết định

Mô hình cơ bản dùng:

~~~text
chi_phi(F) = tổng w(e) với mọi cạnh e được chọn trong F
~~~

Công thức này giả định chi phí mỗi cạnh độc lập với các cạnh khác. Chọn hai cạnh không làm xuất hiện ưu đãi theo gói, phụ phí dùng chung, hoặc chi phí mở một loại thiết bị chưa được tính.

Ví dụ, nếu xây bất kỳ tuyến nào của nhà cung cấp X đều phải trả thêm phí mở hợp đồng một lần, chỉ đặt chi phí riêng trên từng tuyến có thể không biểu diễn đúng tổng tiền. Cần xử lý quyết định mở hợp đồng thay vì cộng phí đó một cách tùy ý vào mọi cạnh.

Cũng cần thống nhất đơn vị. Nếu một phần chi phí tính bằng nghìn đồng và phần khác bằng đồng, phải quy đổi trước khi so sánh hoặc cộng.

## 3. Phát biểu bằng đồ thị

Gọi G = (V, E) là đồ thị vô hướng có trọng số, với:

- V là tập n đỉnh bắt buộc;
- E là tập m liên kết ứng viên;
- w(e) là chi phí của cạnh e.

Ta chọn tập cạnh F là tập con của E sao cho đồ thị (V, F) liên thông, đồng thời tối thiểu hóa tổng chi phí.

Trong mô hình mạng xây dựng cơ bản, giả sử mọi w(e) không âm và không có yêu cầu nào ngoài tính liên thông. Khi đó, nếu một phương án khả thi tồn tại, sẽ có một phương án tối ưu là cây khung.

Cây khung của G là một đồ thị con chứa toàn bộ đỉnh và tạo thành cây. Cây khung nhỏ nhất, viết tắt MST từ minimum spanning tree, là cây khung có tổng trọng số nhỏ nhất trong tất cả các cây khung. Định nghĩa này gắn với tổng trọng số, không phụ thuộc đỉnh gốc. [Tham khảo định nghĩa MST trên CP-Algorithms](https://cp-algorithms.com/graph/mst_kruskal.html).

### 3.1. Vì sao có thể bỏ chu trình?

Xét một phương án kết nối có chu trình. Chọn một cạnh e trên chu trình đó.

Khi bỏ e, hai đầu của e vẫn nối được với nhau bằng phần còn lại của chu trình. Vì vậy mạng vẫn liên thông. Những đường đi trước đây dùng e có thể thay đoạn đó bằng đường vòng trên chu trình.

Nếu w(e) không âm, tổng chi phí sau khi bỏ e không tăng:

~~~text
chi_phi_moi = chi_phi_cu - w(e) <= chi_phi_cu
~~~

Lặp lại việc bỏ cạnh trên chu trình cho đến khi không còn chu trình. Mạng vẫn chứa đủ đỉnh và liên thông, nên mạng còn lại là cây khung, với chi phí không lớn hơn phương án ban đầu.

Lập luận này cho phép chuyển từ “chọn một mạng liên thông rẻ nhất” sang “chọn một cây khung nhỏ nhất” dưới các giả định đã nêu.

Có hai kết luận cần tách rõ:

- Nếu mọi chi phí dương, một phương án chứa chu trình có thể được làm rẻ hơn bằng cách bỏ một cạnh trên chu trình.
- Nếu có chi phí bằng 0, một phương án chứa chu trình có thể đồng tối ưu với một cây. Ta bảo đảm có một cây tối ưu, không khẳng định mọi phương án tối ưu đều là cây.

### 3.2. Vì sao cây có n − 1 cạnh?

Bắt đầu với n đỉnh riêng lẻ. Khi thêm một cạnh nối hai thành phần khác nhau, số thành phần giảm đúng 1. Để từ n thành phần còn 1 thành phần, cần đúng n − 1 lần nối như vậy.

Trong một tập cạnh không có chu trình, mỗi cạnh thêm vào đều nối hai thành phần khác nhau. Vì vậy một tập cạnh vừa liên thông vừa không chu trình có đúng n − 1 cạnh.

Với một đồ thị vô hướng có đúng n đỉnh, các cặp điều kiện sau là những cách tương đương để nhận biết cây:

| Điều kiện được kiểm tra | Kết luận |
|---|---|
| Liên thông và không có chu trình | Là cây |
| Liên thông và có đúng n − 1 cạnh | Là cây |
| Không có chu trình và có đúng n − 1 cạnh | Là cây |

Chỉ đếm n − 1 cạnh thì chưa đủ. Một phần đồ thị có thể chứa chu trình, trong khi phần khác bị tách rời.

Với n = 1, cây khung là tập cạnh rỗng và có chi phí 0. Không cần một cạnh tự nối để “kết nối đỉnh với chính nó”.

### 3.3. Giới hạn của lập luận khi có chi phí âm

Bài toán **chọn một cây khung có tổng trọng số nhỏ nhất** vẫn được định nghĩa khi có cạnh âm. Kruskal vẫn xử lý được các trọng số đó.

Tuy nhiên, bài toán **chọn một đồ thị con liên thông bất kỳ có tổng trọng số nhỏ nhất** có thể khác bài toán MST khi có cạnh âm và được phép giữ thêm cạnh.

Xét ba đỉnh A, B, C với cả ba cạnh AB, BC, CA đều có chi phí −1:

| Phương án | Số cạnh | Tổng chi phí |
|---|---:|---:|
| Một cây khung | 2 | −2 |
| Chọn cả chu trình | 3 | −3 |

Nếu mục tiêu cho phép mọi mạng liên thông, phương án có chu trình rẻ hơn mọi cây. Bỏ một cạnh âm làm tổng chi phí tăng lên.

Do đó, cần phân biệt hai loại đề:

1. Đề yêu cầu kết quả là một cây: MST áp dụng được cả với cạnh âm.
2. Đề chỉ yêu cầu liên thông: phải kiểm tra điều kiện chi phí trước khi quy về MST.

Trong các ví dụ chi phí xây dựng tiếp theo, mọi chi phí đều không âm.

## 4. Ví dụ xuyên suốt: nối năm cơ sở

Có năm cơ sở A, B, C, D, E. Mọi cơ sở đều phải nối được với nhau bằng các tuyến hai chiều. Chỉ được xây tám tuyến trong bảng, trả tiền một lần cho mỗi tuyến được chọn. Không có giới hạn lưu lượng hoặc số tuyến đi qua một cơ sở.

| ID | Tuyến ứng viên | Chi phí |
|---:|---|---:|
| 1 | A–B | 4 |
| 2 | A–C | 3 |
| 3 | A–E | 10 |
| 4 | B–C | 1 |
| 5 | B–D | 5 |
| 6 | C–D | 6 |
| 7 | C–E | 7 |
| 8 | D–E | 2 |

### 4.1. Chuyển đề sang mô hình

- Năm cơ sở trở thành năm đỉnh.
- Tám tuyến là tám cạnh vô hướng.
- Trọng số là chi phí xây tuyến, không phải thời gian truyền tin.
- Mọi đỉnh bắt buộc thuộc cùng một thành phần liên thông.
- Chi phí độc lập, không âm; không có yêu cầu dự phòng.
- Vì vậy có thể tìm một MST.

Một phương án là chọn A–B, A–C, C–D và D–E. Nó là cây khung với tổng chi phí:

~~~text
4 + 3 + 6 + 2 = 15
~~~

Một phương án tốt hơn là chọn B–C, D–E, A–C và B–D:

~~~text
1 + 2 + 3 + 5 = 11
~~~

~~~mermaid
graph LR
    A["A"] ---|"3"| C["C"]
    C ---|"1"| B["B"]
    B ---|"5"| D["D"]
    D ---|"2"| E["E"]
~~~

Sơ đồ là **mạng đã chọn**, không phải toàn bộ các cạnh ứng viên.

### 4.2. Vì sao không lấy bốn cạnh rẻ nhất?

Bốn cạnh có chi phí thấp nhất là:

~~~text
B–C: 1
D–E: 2
A–C: 3
A–B: 4
~~~

Tổng bằng 10, nhưng ba cạnh A–B, B–C, A–C tạo thành chu trình ở phía A, B, C. Hai đỉnh D, E vẫn nằm trong một thành phần khác.

Phương án có đủ n − 1 = 4 cạnh và tổng nhỏ hơn 11 nhưng không hợp lệ. Bài toán cần tối thiểu chi phí **trong tập phương án liên thông**, nên không thể chỉ chọn theo trọng số rồi bỏ qua cấu trúc.

### 4.3. Thêm cạnh có ích là thêm một kết nối mới

Nếu đã chọn B–C, D–E và A–C, ta có hai nhóm:

~~~text
{A, B, C}     {D, E}
~~~

Cạnh A–B có hai đầu trong cùng nhóm, nên không giúp nối hai nhóm. Cạnh B–D thì có ích: nó ghép hai nhóm thành một.

Đây là phép kiểm tra cấu trúc mà Kruskal thực hiện sau khi sắp cạnh theo chi phí.

## 5. Tránh nhầm hàm mục tiêu

Cùng một đồ thị có trọng số có thể dẫn đến những bài toán rất khác nhau. Hãy đọc trọng số theo đúng cách đề sử dụng nó.

### 5.1. Tổng tiền xây dựng và độ dài đường đi

Trong bài toán MST, chọn cạnh e thì trả w(e) một lần, dù sau đó bao nhiêu cặp đỉnh sử dụng cạnh đó. Mục tiêu là tổng trọng số của các cạnh được xây.

Trong bài toán đường đi ngắn nhất, ta quan tâm tổng trọng số các cạnh trên một đường đi từ nguồn đến đích. Mỗi đỉnh đích có thể có một đường đi tối ưu riêng.

Ví dụ có ba cạnh:

~~~text
A–B: 2
B–C: 2
A–C: 3
~~~

MST chọn A–B và B–C với tổng tiền xây bằng 4. Nhưng trong cây này, đường từ A đến C dài 4, trong khi đồ thị ban đầu có cạnh A–C dài 3.

Nếu cần giữ khoảng cách ngắn nhất từ A, cây gồm A–B và A–C có tổng trọng số 5 nhưng đường từ A đến C ngắn hơn.

Chọn thuật toán theo câu hỏi:

| Yêu cầu | Đại lượng đang tối ưu |
|---|---|
| Nối toàn bộ địa điểm với tổng tiền xây thấp nhất | Tổng trọng số các cạnh được chọn |
| Tìm đường ngắn nhất từ một nguồn | Độ dài đường đi từ nguồn đến từng đỉnh |
| Giảm tổng thời gian đi lại của nhiều người | Hàm của các đường đi và nhu cầu di chuyển |
| Bảo đảm đường đi giữa các cặp có nhiều nhất k chặng | Số cạnh trên đường đi, kèm ràng buộc bổ sung |

Ba yêu cầu sau không tự động trở thành MST chỉ vì đề có các từ “nối mạng” hoặc “chi phí”.

### 5.2. Tổng chi phí và cạnh đắt nhất

Một yêu cầu khác là làm nhỏ nhất chi phí của cạnh đắt nhất trong cây. Đây là mục tiêu nút thắt.

MST cũng đạt giá trị nút thắt nhỏ nhất có thể, nhưng một cây tối ưu theo nút thắt chưa chắc có tổng chi phí nhỏ nhất. Tính chất một chiều này được nêu trong [các tính chất MST của CP-Algorithms](https://cp-algorithms.com/graph/mst_kruskal.html).

Ví dụ tam giác có trọng số:

~~~text
A–B: 1
A–C: 2
B–C: 2
~~~

Cây chọn A–B và A–C có tổng 3, cạnh lớn nhất bằng 2. Cây chọn A–C và B–C có tổng 4, cạnh lớn nhất vẫn bằng 2.

Nếu đề hỏi tổng tiền, trả về 2 là trả lời sai đại lượng. Nếu đề hỏi ngưỡng chi phí lớn nhất, trả về 3 cũng sai đại lượng.

### 5.3. Cây khung bất kỳ và cây khung nhỏ nhất

DFS hoặc BFS có thể tạo một cây khung của một đồ thị liên thông. Tuy nhiên, thứ tự duyệt thông thường không bảo đảm tổng trọng số nhỏ nhất.

Nếu mọi cạnh có cùng chi phí c, mọi cây khung đều có tổng (n − 1)c, nên một cây khung bất kỳ đã tối ưu theo tổng. Khi chi phí khác nhau, phải dùng lập luận phù hợp với trọng số.

Một cây khung nhỏ nhất cũng không nhất thiết duy nhất. Nếu có nhiều cây cùng tổng nhỏ nhất, thuật toán có thể trả về bất kỳ cây nào trong số đó, trừ khi đề yêu cầu cách phá hòa cụ thể.

Các trọng số đôi một khác nhau là điều kiện đủ để MST duy nhất. Có trọng số bằng nhau chưa đủ để kết luận có nhiều MST: đồ thị chỉ gồm A–B và B–C với cả hai trọng số bằng 1 vẫn chỉ có một cây khung. [Tham khảo tính duy nhất trên CP-Algorithms](https://cp-algorithms.com/graph/mst_kruskal.html).

## 6. Nhận diện khi mô hình cây khung không đáp ứng đề

Trước khi cài đặt, thử loại bỏ một cạnh bất kỳ khỏi cây dự kiến. Cây sẽ tách thành hai phần. Nếu đề không cho phép điều đó khi một tuyến hỏng, yêu cầu đã vượt khỏi tính liên thông thông thường.

| Dữ kiện trong đề | Điều cần xem xét |
|---|---|
| Đường đi chỉ có một chiều | Mô hình có hướng; không dùng MST vô hướng một cách trực tiếp |
| Phải chịu được hỏng một liên kết | Cây có mọi cạnh là cầu, nên thiếu dự phòng |
| Chỉ một số địa điểm bắt buộc, có thể dùng điểm trung gian tùy chọn | Có thể là bài toán Steiner hoặc một biến thể khác |
| Mỗi cơ sở có tối đa một số cổng kết nối | Có ràng buộc bậc của đỉnh |
| Mỗi tuyến có công suất và phải chở một lượng hàng | Phải xét năng lực và luồng, không chỉ tính liên thông |
| Giới hạn số chặng hoặc độ trễ từ trung tâm | Phải xét đường đi trong mạng cuối cùng |
| Hai tuyến không được xây đồng thời | Các cạnh không còn là các lựa chọn độc lập |
| Phải đi qua tất cả địa điểm rồi quay về | Cần mô hình hành trình, không chỉ một mạng liên thông |
| Một tuyến có sẵn và được dùng miễn phí | Có thể mô hình bằng chi phí bổ sung 0 hoặc co thành phần |
| Có thể tự xây trạm tại từng địa điểm | Có thể xét phép thêm đỉnh ảo nếu ý nghĩa phục vụ phù hợp |

Bảng này giúp xác định hướng đọc đề, không phải quy tắc thay thế tên bài toán bằng một thuật toán duy nhất. Mỗi phép biến đổi vẫn cần chứng minh rằng phương án trong mô hình tương ứng với phương án của đề.

## 7. Từ mô hình đến thuật toán Kruskal

Sau khi xác nhận rằng bài toán là MST trên đồ thị vô hướng, ta có thể tách hai nhiệm vụ:

1. Xây dựng danh sách cạnh đúng với đề.
2. Tìm cây khung có tổng chi phí nhỏ nhất trên danh sách đó.

Kruskal thực hiện nhiệm vụ thứ hai bằng cách xét cạnh theo trọng số tăng dần, chỉ nhận cạnh nối hai thành phần hiện tại khác nhau. DSU, còn gọi là Union-Find, hỗ trợ việc kiểm tra và ghép thành phần. Đây là cách kết hợp chuẩn được trình bày trong [Kruskal với DSU của CP-Algorithms](https://cp-algorithms.com/graph/mst_kruskal_with_dsu.html).

### 7.1. Trạng thái trong quá trình chọn cạnh

Ban đầu chưa chọn cạnh nào. Mỗi đỉnh là một thành phần riêng.

Khi xét cạnh u–v:

- Nếu u và v đang ở hai thành phần khác nhau, nhận cạnh và ghép hai thành phần.
- Nếu u và v đã trong cùng một thành phần, bỏ cạnh vì thêm nó sẽ tạo chu trình.

Những cạnh được nhận luôn tạo thành một rừng: có thể còn nhiều cây rời nhau, nhưng chưa có chu trình.

Sau khi nhận đủ n − 1 cạnh, rừng chỉ còn một thành phần và trở thành cây khung. Có thể dừng xét cạnh ở thời điểm này.

Nếu đã xét hết mọi cạnh mà chưa đủ n − 1 cạnh, đồ thị ban đầu không liên thông. Không thể tạo cây khung phủ toàn bộ đỉnh bằng các cạnh được phép.

### 7.2. Lần vết trên ví dụ năm cơ sở

Giữ ID cạnh như bảng trước. Sắp theo cặp (chi phí, ID) để thứ tự hòa được xác định.

| Thứ tự | Cạnh | Chi phí | Quyết định | Các thành phần sau bước |
|---:|---|---:|---|---|
| 1 | B–C | 1 | Nhận | {A}, {B,C}, {D}, {E} |
| 2 | D–E | 2 | Nhận | {A}, {B,C}, {D,E} |
| 3 | A–C | 3 | Nhận | {A,B,C}, {D,E} |
| 4 | A–B | 4 | Bỏ, hai đầu đã cùng nhóm | {A,B,C}, {D,E} |
| 5 | B–D | 5 | Nhận | {A,B,C,D,E} |

Đã nhận bốn cạnh, tổng bằng 11, nên dừng. Hai cạnh C–D và C–E cùng cạnh A–E không cần xét tiếp.

Phá hòa bằng ID giúp chương trình có kết quả ổn định giữa các lần chạy với cùng đầu vào. Nó không chứng minh cây tìm được là cây tối ưu duy nhất.

### 7.3. Vì sao lựa chọn tham lam là an toàn?

Việc một cạnh không tạo chu trình chỉ chứng minh tính hợp lệ của việc thêm cạnh. Để chứng minh tối ưu, còn phải dùng thứ tự trọng số.

Giả sử F là các cạnh Kruskal đã nhận, và tồn tại một MST T chứa toàn bộ F. Điều này đúng lúc bắt đầu vì F rỗng.

Gọi e = (u, v) là cạnh tiếp theo được nhận. Hai đầu e thuộc hai thành phần khác nhau của F.

Nếu T đã chứa e, không cần thay đổi. Nếu T chưa chứa e, thêm e vào T sẽ tạo đúng một chu trình: cạnh e cộng với đường đi duy nhất từ u đến v trong T.

Lấy S là tập đỉnh của thành phần chứa u trong F. Vì v nằm ngoài S, đường đi từ u đến v trong T phải có ít nhất một cạnh f đi từ S ra ngoài S.

Cạnh f không thuộc F, vì không cạnh nào của F rời khỏi thành phần S.

Mặt khác, w(e) không lớn hơn w(f). Nếu f có trọng số nhỏ hơn e, Kruskal đã xét f trước e. Hai đầu f hiện vẫn ở hai thành phần khác nhau của F, nên ở thời điểm trước đó chúng cũng chưa thể cùng thành phần: quá trình chỉ ghép, không tách thành phần. Khi ấy f đã phải được nhận, trái với việc f đi ra ngoài S ở trạng thái hiện tại.

Thay f bằng e trong T:

- Vẫn là một cây khung: chu trình bị cắt đi một cạnh.
- Vẫn chứa mọi cạnh của F vì f không thuộc F.
- Tổng chi phí không tăng vì w(e) <= w(f).

Do T vốn là MST, cây mới cũng là MST và chứa F cùng e. Bất biến được duy trì.

Khi F có n − 1 cạnh, bản thân F là cây khung và nằm trong một MST, nên F chính là MST.

Lập luận này cũng cho thấy cạnh âm không làm Kruskal sai trong bài toán chọn cây: phép so sánh w(e) <= w(f) không đòi hỏi hai trọng số không âm. Điều kiện không âm trước đó thuộc về phép quy từ một mạng liên thông bất kỳ sang cây.

## 8. Cài đặt đầy đủ bằng C++17

Chương trình dưới đây giải mô hình cơ bản, chưa gắn thêm liên kết có sẵn hoặc đỉnh ảo.

### 8.1. Quy ước đầu vào và đầu ra

Đầu vào:

~~~text
n m
u1 v1 w1
u2 v2 w2
...
um vm wm
~~~

Quy ước:

- 1 <= n <= 200000.
- 0 <= m <= 400000.
- Các đỉnh đánh số 1 đến n.
- 0 <= w <= 1000000000 trong mô hình chi phí xây dựng này.
- Cạnh vô hướng; có thể có cạnh song song và cạnh tự nối.
- ID cạnh là thứ tự đọc, từ 1 đến m.

Đầu ra của ví dụ cài đặt:

- Nếu không thể kết nối mọi đỉnh, in một dòng IMPOSSIBLE.
- Nếu có thể, dòng đầu in tổng chi phí nhỏ nhất.
- Dòng thứ hai in số cạnh được chọn.
- Dòng thứ ba in ID các cạnh được chọn, theo thứ tự Kruskal nhận chúng. Với cây rỗng, dòng này để trống.

Đây là giao diện phục vụ bài học. Khi nộp cho một hệ thống chấm, phải in đúng định dạng của đề cụ thể; nếu đề chỉ yêu cầu tổng chi phí thì bỏ hai dòng thông tin phụ.

### 8.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <vector>

using namespace std;

struct Edge {
    int u;
    int v;
    long long w;
    int id;
};

class DSU {
private:
    vector<int> parent;
    vector<int> size_;

public:
    explicit DSU(int n) : parent(n + 1), size_(n + 1, 1) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        if (parent[x] == x) {
            return x;
        }
        return parent[x] = find(parent[x]);
    }

    bool unite(int a, int b) {
        a = find(a);
        b = find(b);

        if (a == b) {
            return false;
        }

        if (size_[a] < size_[b]) {
            swap(a, b);
        }

        parent[b] = a;
        size_[a] += size_[b];
        return true;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    vector<Edge> edges;
    edges.reserve(m);

    for (int id = 1; id <= m; ++id) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        edges.push_back({u, v, w, id});
    }

    sort(edges.begin(), edges.end(),
         [](const Edge& a, const Edge& b) {
             if (a.w != b.w) {
                 return a.w < b.w;
             }
             return a.id < b.id;
         });

    DSU dsu(n);
    long long totalCost = 0;
    vector<int> chosen;
    chosen.reserve(n - 1);

    for (const Edge& e : edges) {
        if (static_cast<int>(chosen.size()) == n - 1) {
            break;
        }

        if (dsu.unite(e.u, e.v)) {
            totalCost += e.w;
            chosen.push_back(e.id);
        }
    }

    if (static_cast<int>(chosen.size()) != n - 1) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    cout << totalCost << '\n';
    cout << chosen.size() << '\n';

    for (size_t i = 0; i < chosen.size(); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << chosen[i];
    }
    cout << '\n';

    return 0;
}
~~~

### 8.3. Những dòng gắn trực tiếp với mô hình

**Tạo DSU với đủ n đỉnh.** Một đỉnh cô lập vẫn có thành phần riêng, nên kiểm tra cuối cùng phát hiện được việc không thể nối nó.

**Chỉ cộng tiền khi unite trả về true.** Cạnh bị bỏ vì tạo chu trình không được tính vào chi phí.

**Giữ ID cạnh gốc.** Sau khi sắp xếp, vị trí trong mảng cạnh không còn là ID trong đầu vào. ID giúp khôi phục đúng lựa chọn nếu đề yêu cầu xuất phương án.

**Kiểm tra số cạnh đã nhận.** Cần đủ n − 1 cạnh mới có cây khung. Tổng của một số cạnh rời rạc không phải đáp án của bài yêu cầu kết nối toàn bộ.

**Xử lý n = 1.** Số cạnh cần nhận bằng 0. Vòng lặp dừng trước khi nhận bất kỳ cạnh nào, đầu ra có tổng 0 và số cạnh 0.

**Không có bước tạo cạnh ngược.** Trong Kruskal, mỗi cạnh vô hướng chỉ cần một bản ghi (u, v, w). DSU không cần danh sách kề có cả hai chiều.

### 8.4. Đầu vào và đầu ra của ví dụ xuyên suốt

Đánh số A = 1, B = 2, C = 3, D = 4, E = 5:

~~~text
5 8
1 2 4
1 3 3
1 5 10
2 3 1
2 4 5
3 4 6
3 5 7
4 5 2
~~~

Đầu ra theo giao diện đã quy định:

~~~text
11
4
4 8 2 5
~~~

Các ID 4, 8, 2, 5 tương ứng với B–C, D–E, A–C, B–D.

### 8.5. Kiểu số và phép so sánh

Với n <= 200000 và trọng số không quá 10^9, tổng chi phí của cây có thể gần:

~~~text
(n - 1) * 10^9 <= 199999000000000
~~~

Giá trị này lớn hơn giới hạn số nguyên có dấu 32 bit. Vì vậy trọng số và tổng dùng long long.

Không viết bộ so sánh theo dạng trả về a.w - b.w. Bộ so sánh của sort phải trả về một quan hệ thứ tự chặt, và phép trừ có thể tràn khi dùng kiểu số không phù hợp. So sánh trực tiếp bằng < và phá hòa bằng ID rõ ràng hơn.

Nếu đề cho trọng số hoặc tổng lớn hơn miền long long, phải chọn kiểu rộng hơn theo đúng giới hạn. Việc dùng long long không thay thế bước ước lượng giá trị cực đại.

Với chi phí tính từ tọa độ, chú ý kiểu của phép nhân trước khi gán. Chẳng hạn dx * dx có thể tràn ở kiểu int dù biến nhận kết quả là long long; phải chuyển kiểu trước phép nhân nếu cần.

### 8.6. Thời gian và bộ nhớ

Sắp xếp m cạnh mất O(m log m) thời gian. DSU với nén đường đi và ghép theo kích thước hỗ trợ chuỗi thao tác với chi phí khấu hao rất nhỏ, thường ký hiệu O(alpha(n)) cho mỗi thao tác, trong đó alpha là hàm Ackermann ngược.

Với cách cài đặt trên, có thể viết đầy đủ:

~~~text
Thời gian: O(n + m log(m + 1) + m alpha(n))
Bộ nhớ: O(n + m)
~~~

Hạng O(n) tính cả khởi tạo DSU, kể cả khi m = 0. Trong cách trình bày thông dụng với m đủ lớn, thời gian thường được viết gọn là O(m log m).

Danh sách cạnh chiếm O(m); DSU và danh sách cạnh được chọn chiếm O(n). Không cần ma trận n nhân n cho đồ thị thưa.

Một cấu trúc Edge có thể có phần đệm căn chỉnh trong bộ nhớ. Khi giới hạn bộ nhớ chặt, tính theo sizeof(Edge) trong môi trường biên dịch thực tế thay vì chỉ cộng số byte các trường theo lý thuyết.

## 9. Không liên thông và rừng khung

Cây khung của đồ thị vô hướng tồn tại khi và chỉ khi đồ thị liên thông, với quy ước một đỉnh là liên thông.

Ví dụ:

~~~text
4 2
1 2 1
3 4 2
~~~

Sau khi nhận hai cạnh, ta có hai thành phần {1,2} và {3,4}. Không có cạnh ứng viên đi giữa chúng.

Tổng 3 là tổng chi phí nối tối ưu **bên trong từng thành phần**, nhưng không thể là chi phí để cả bốn đỉnh kết nối với nhau. Chương trình cơ bản phải in IMPOSSIBLE.

Nếu đề thực sự yêu cầu một rừng khung nhỏ nhất, thì xét hết mọi cạnh bằng Kruskal sẽ tìm một MST trong mỗi thành phần liên thông của đồ thị ban đầu.

Nếu đồ thị ban đầu có c thành phần, rừng này có:

~~~text
n - c cạnh
~~~

Bởi vì thành phần có ni đỉnh đóng góp ni − 1 cạnh, và tổng các ni bằng n.

Không tự đổi bài yêu cầu một mạng liên thông thành bài rừng chỉ để luôn trả về một con số. “Không thể” là một kết quả hợp lệ khi đầu vào không có đủ khả năng kết nối.

## 10. Cạnh đặc biệt và ý nghĩa của chúng

### 10.1. Cạnh song song

Hai cạnh cùng nối u và v có thể đại diện cho hai tuyến thi công hoặc hai nhà cung cấp khác nhau.

Trong mô hình cơ bản, nếu chỉ khác chi phí và không có ràng buộc riêng, cạnh đắt hơn bị cạnh rẻ hơn chi phối: thay cạnh đắt bằng cạnh rẻ vẫn kết nối cùng hai đầu và không tăng chi phí.

Tuy nhiên, không bắt buộc phải tiền xử lý để loại cạnh đắt. Kruskal sẽ xét cạnh rẻ trước; khi cạnh đắt không còn giúp ghép thành phần, nó bị bỏ.

Nếu đề yêu cầu ID cạnh, giữ tất cả cạnh thường đơn giản hơn việc rút gọn rồi khôi phục. Nếu các cạnh còn có thuộc tính như màu sắc bắt buộc, công suất hay giới hạn nhà cung cấp, không được kết luận chi phối chỉ từ hai đầu và chi phí.

### 10.2. Cạnh tự nối

Một cạnh u–u không giúp nối hai đỉnh khác nhau. Nó không thể thuộc cây khung.

DSU tự loại cạnh này vì find(u) luôn bằng chính nó. Không tăng biến đếm cạnh và không cộng tiền cho cạnh tự nối.

Nếu bài toán chỉ yêu cầu mạng liên thông bất kỳ và có cạnh tự nối âm được phép chọn, mô hình tối ưu có thể lại khác MST. Đây là một biểu hiện khác của lưu ý về chi phí âm.

### 10.3. Chi phí bằng không

Cạnh 0 là cạnh hợp lệ, không phải cạnh không tồn tại. Kruskal xét chúng trước các cạnh dương và vẫn kiểm tra chu trình bình thường.

Ví dụ ba đỉnh với ba cạnh đều bằng 0 có nhiều cây khung chi phí 0. Chọn hai cạnh đủ kết nối là được; không cần nhận cạnh thứ ba.

Trong ma trận, nếu 0 được đề dùng để biểu thị “không có tuyến”, phải phân biệt quy ước đó với việc thực sự có tuyến miễn phí. Ý nghĩa của dữ liệu đến từ đề, không từ thói quen cài đặt.

### 10.4. Các trọng số bằng nhau

Không cần chọn cùng một MST với lời giải mẫu nếu đề chấp nhận mọi phương án tối ưu. Cần bảo đảm:

- Các cạnh được xuất đều tồn tại.
- Kết quả là cây khung.
- Tổng trọng số đúng và đạt giá trị tối ưu.
- Các điều kiện phụ của định dạng đầu ra được đáp ứng.

Nếu hệ thống chấm yêu cầu chính xác một dãy cạnh cụ thể, đề phải có quy tắc lựa chọn tương ứng hoặc cơ chế kiểm tra phương án phù hợp. Khi đề quy định phá hòa từ điển, không tự giả định rằng mọi kiểu sắp xếp theo ID đều đáp ứng mục tiêu từ điển đó.

## 11. Chọn cách biểu diễn theo ràng buộc

Nhận diện MST chưa kết thúc phân tích độ phức tạp. Kích thước danh sách cạnh phụ thuộc vào cách đề mô tả các liên kết.

| Dạng đầu vào hoặc hàm chi phí | Hướng triển khai thường phù hợp |
|---|---|
| Danh sách m cạnh với m tương đối nhỏ | Kruskal và DSU |
| Đồ thị thưa có danh sách kề | Có thể dùng Prim với cấu trúc chọn cạnh nhỏ nhất |
| Ma trận chi phí đầy đủ, n vừa phải | Prim dạng O(n²) là lựa chọn tự nhiên |
| Mọi cặp đỉnh đều có cạnh, chi phí tính được nhanh | Có thể dùng Prim dạng dày và tính trọng số khi cần |
| n rất lớn, chi phí có cấu trúc hình học hoặc đại số | Cần tìm cách giảm cạnh ứng viên bằng lập luận riêng |

Với đồ thị đầy đủ, số cạnh là n(n − 1)/2. Ví dụ n = 200000 dẫn đến gần 20 tỷ cạnh. Sinh toàn bộ cạnh rồi sắp xếp là không khả thi trong giới hạn bộ nhớ và thời gian thông thường.

Prim dạng dày duy trì cho mỗi đỉnh chưa chọn chi phí cạnh rẻ nhất nối nó với tập đỉnh đã chọn. Mỗi vòng chọn một đỉnh rồi cập nhật các đỉnh còn lại. Nếu tính một trọng số mất O(1), cách này mất O(n²) thời gian và có thể chỉ cần O(n) bộ nhớ bổ sung khi trọng số được tính theo yêu cầu, không lưu toàn bộ ma trận. [Tham khảo Prim cho đồ thị dày trên CP-Algorithms](https://cp-algorithms.com/graph/mst_prim.html#dense-graphs-on2).

Cách đó tránh O(n²) bộ nhớ, nhưng không làm mất O(n²) thời gian. Với n rất lớn, vẫn phải tìm thêm cấu trúc của bài.

Không được tự giữ k hàng xóm gần nhất của mỗi đỉnh rồi tuyên bố MST không đổi, trừ khi có chứng minh cho công thức chi phí và phép lọc cụ thể. Một bộ cạnh ít hơn nhưng làm mất mọi phương án tối ưu là mô hình sai dù chạy rất nhanh.

## 12. Mạng đã có một số liên kết miễn phí

Nhiều đề cho biết một số tuyến đã xây xong. Yêu cầu là bỏ thêm ít tiền nhất để toàn bộ mạng liên thông.

Chi phí lịch sử của các tuyến đó thường không còn thuộc hàm mục tiêu: ta đang tối thiểu **chi phí bổ sung từ hiện tại**. Nếu đề yêu cầu một đại lượng khác, chẳng hạn tổng chi phí gồm cả phần đã đầu tư, phải tính đúng phần hằng số được mô tả.

Giả sử các tuyến cũ luôn được sử dụng, không có phí sử dụng thêm và không có yêu cầu loại bỏ chúng. Có hai cách mô hình hóa tương đương cho mục tiêu chi phí bổ sung.

### 12.1. Cách thứ nhất: thêm cạnh trọng số 0

Giữ mọi đỉnh và biểu diễn mỗi liên kết có sẵn bằng một cạnh trọng số 0, rồi tìm MST cùng với các cạnh có thể xây mới.

Việc chọn một tập con các cạnh cũ trong cây của mô hình không có nghĩa phải tháo các tuyến cũ còn lại. Những tuyến đó vẫn tồn tại ngoài tập cạnh chứng minh tính liên thông và không làm tăng chi phí bổ sung.

Vì vậy mạng vật lý cuối cùng có thể chứa chu trình do hạ tầng cũ. Điều được bảo đảm là có một cây khung đủ để chứng minh rằng toàn mạng kết nối với chi phí mới tối ưu.

### 12.2. Cách thứ hai: ghép trước bằng DSU

Khởi tạo DSU, rồi unite hai đầu của tất cả liên kết có sẵn. Không cộng tiền cho những phép ghép này.

Sau đó xét các cạnh xây mới theo chi phí tăng dần. Một cạnh chỉ được nhận nếu nối hai thành phần hiện tại khác nhau.

Có thể hình dung mỗi thành phần do mạng cũ tạo ra là một siêu đỉnh. Bài toán còn lại là tìm MST trên đồ thị các siêu đỉnh.

Giả sử ban đầu sau khi ghép hạ tầng cũ có k thành phần. Ta cần nhận k − 1 cạnh mới, thay vì n − 1 cạnh mới. Nếu k = 1, chi phí bổ sung bằng 0.

Mã giả:

~~~text
DSU có n đỉnh
components = n

với mỗi cạnh có sẵn (u, v):
    nếu unite(u, v) thành công:
        components giảm 1

totalCost = 0
chosenNew = rỗng

sắp xếp các cạnh xây mới theo chi phí tăng dần

với mỗi cạnh mới (u, v, w):
    nếu components == 1:
        dừng

    nếu unite(u, v) thành công:
        totalCost += w
        thêm cạnh vào chosenNew
        components giảm 1

nếu components != 1:
    không thể kết nối toàn bộ
ngược lại:
    trả totalCost và các cạnh mới được chọn
~~~

Lưu ý chỉ giảm components khi unite thành công. Một chu trình gồm các tuyến cũ không làm số thành phần giảm thêm ở cạnh khép chu trình.

### 12.3. Ví dụ cụ thể

Có bốn địa điểm 1, 2, 3, 4. Các tuyến 1–2 và 3–4 đã có và dùng miễn phí.

Các tuyến có thể xây mới:

| Tuyến | Chi phí mới |
|---|---:|
| 2–3 | 6 |
| 2–4 | 7 |
| 1–3 | 8 |

Sau khi ghép tuyến cũ, chỉ còn hai siêu đỉnh:

~~~text
{1, 2}     {3, 4}
~~~

Chọn tuyến 2–3 với chi phí 6 là đủ. Ta chỉ xây thêm một cạnh, dù n − 1 bằng 3.

Nếu quên các kết nối có sẵn, chương trình có thể xây thêm quá nhiều hoặc báo không thể nối. Nếu ghép trước đúng nhưng vẫn yêu cầu số cạnh **mới** bằng n − 1, chương trình lại có thể bác bỏ phương án hợp lệ.

### 12.4. Vì sao phép co thành phần giữ đúng đáp án?

Trong mỗi thành phần cũ, mọi đỉnh đã nối được với nhau mà không trả thêm tiền. Vì vậy khi xây một cạnh từ bất kỳ đỉnh nào của thành phần A sang bất kỳ đỉnh nào của thành phần B, ta đã nối được toàn bộ A với toàn bộ B.

Một phương án hợp lệ của bài gốc tạo ra một đồ thị liên thông giữa các thành phần cũ. Với chi phí mới không âm, có thể bỏ chu trình ở mức thành phần mà không tăng tiền.

Ngược lại, một cây nối mọi siêu đỉnh, khi mở mỗi siêu đỉnh trở lại thành phần cũ tương ứng, cho phép mọi đỉnh gốc đi tới nhau.

Chi phí chỉ đến từ các cạnh xây mới và được giữ nguyên qua hai chiều biến đổi. Do đó tối ưu trên siêu đỉnh cho đúng chi phí bổ sung tối ưu.

### 12.5. Không nhầm “đã xây” với “bắt buộc chọn và phải trả”

Một tuyến có sẵn miễn phí và một tuyến bắt buộc phải xây bằng tiền mới là hai dữ kiện khác nhau.

Nếu đề có một tập cạnh bắt buộc và yêu cầu kết quả chính xác là cây, tập cạnh bắt buộc phải không chứa chu trình. Nếu nó đã có chu trình, không thể có cây chứa toàn bộ tập đó.

Nếu đề chỉ yêu cầu mạng liên thông và chấp nhận chu trình của các tuyến bắt buộc, có thể phải giữ chúng, cộng chi phí bắt buộc đúng một lần rồi tối ưu phần nối thêm. Không áp dụng máy móc điều kiện “mọi cạnh cuối cùng phải là một cây” cho trường hợp này.

## 13. Tự xây trạm hay kết nối sang nơi khác: thêm đỉnh ảo

Xét bài toán khác:

- Có n địa điểm.
- Tại địa điểm i, có thể xây một trạm cung cấp với chi phí ai.
- Có thể xây một số tuyến hai chiều giữa các địa điểm, với chi phí cho trước.
- Một địa điểm được phục vụ nếu trong cùng thành phần các tuyến đã xây có ít nhất một trạm.
- Mỗi trạm có khả năng phục vụ mọi địa điểm trong thành phần của nó; không có giới hạn công suất, số khách hàng hoặc hao hụt theo đường đi.
- Mọi chi phí không âm và độc lập.
- Cần phục vụ tất cả địa điểm với tổng chi phí nhỏ nhất.

Đề này không nhất thiết yêu cầu mọi địa điểm nằm trong cùng một thành phần vật lý. Hai khu vực có hai trạm riêng vẫn có thể đều được phục vụ.

### 13.1. Mô hình hóa quyết định xây trạm bằng cạnh

Thêm một đỉnh ảo 0.

- Mỗi tuyến thật i–j vẫn là cạnh i–j có chi phí xây tuyến.
- Quyết định xây trạm tại i trở thành cạnh 0–i có trọng số ai.

Sau đó tìm MST trên n + 1 đỉnh, gồm đỉnh 0 và tất cả địa điểm thật.

Ý nghĩa của đường đi từ 0 đến một địa điểm là: thành phần tuyến thật chứa địa điểm đó đã có một trạm được chọn.

Đỉnh 0 không đại diện cho một tuyến vật lý miễn phí giữa mọi trạm. Nó là công cụ biểu diễn việc có nguồn phục vụ.

### 13.2. Chứng minh hai chiều

**Từ một phương án phục vụ sang đồ thị mở rộng.**

Lấy mọi tuyến đã xây làm cạnh thật, và thêm cạnh 0–i cho từng trạm đã xây tại i.

Vì mỗi địa điểm đi được bằng tuyến thật đến ít nhất một trạm, mọi địa điểm đi được đến 0. Đồ thị mở rộng vì thế liên thông.

Tổng trọng số của các cạnh được đưa vào đúng bằng tiền xây tuyến cộng tiền xây trạm. Nếu có chu trình, chi phí không âm cho phép bỏ bớt cạnh để lấy một cây khung mà không tăng tiền. Vì vậy giá trị MST trên đồ thị mở rộng không lớn hơn giá trị của bất kỳ phương án phục vụ nào.

**Từ một cây khung mở rộng sang phương án phục vụ.**

Với mỗi cạnh 0–i được chọn, xây trạm tại i. Với mỗi cạnh thật i–j được chọn, xây tuyến tương ứng.

Xóa đỉnh 0 và các cạnh kề nó khỏi cây. Mỗi thành phần còn lại chứa đúng một đầu mút của một cạnh từng nối với 0:

- Không thể có thành phần không chứa đầu mút nào, vì trước khi xóa nó sẽ không nối được đến 0.
- Không thể có hai cạnh từ 0 đi vào cùng một thành phần, vì đường đi trong thành phần cộng hai cạnh đó sẽ tạo chu trình trong cây ban đầu.

Vì vậy mỗi thành phần tuyến thật có một trạm và mọi địa điểm được phục vụ. Chi phí giữ nguyên.

Hai chiều cho thấy MST mở rộng có chi phí bằng phương án phục vụ tối ưu.

### 13.3. Ví dụ cần hai trạm

Có ba địa điểm với chi phí xây trạm:

| Địa điểm | Chi phí trạm |
|---:|---:|
| 1 | 4 |
| 2 | 9 |
| 3 | 3 |

Các tuyến thật:

| Tuyến | Chi phí |
|---|---:|
| 1–2 | 2 |
| 2–3 | 8 |
| 1–3 | 10 |

Đồ thị mở rộng có thêm các cạnh 0–1 giá 4, 0–2 giá 9, 0–3 giá 3.

Một MST chọn:

~~~text
1–2: 2       tuyến thật
0–3: 3       xây trạm tại 3
0–1: 4       xây trạm tại 1
Tổng: 9
~~~

Diễn giải kết quả:

- Địa điểm 1 có trạm, phục vụ cả 1 và 2 qua tuyến 1–2.
- Địa điểm 3 có trạm riêng.
- Không xây tuyến thật giữa nhóm {1,2} và nhóm {3}.

Nếu ép chỉ xây một trạm, phương án rẻ nhất phải xây cả tuyến 1–2 giá 2 và 2–3 giá 8, cùng trạm tại 3 giá 3, tổng 13. Vì thế cho phép nhiều trạm làm thay đổi đáp án.

Nếu đề yêu cầu **mọi địa điểm thật phải nối vật lý với nhau**, phương án tổng 9 chưa thỏa yêu cầu đó. Không được dùng tính liên thông qua đỉnh ảo để kết luận các địa điểm thật đã liên thông bằng các tuyến thật.

### 13.4. Đếm cạnh và xuất phương án

Cây mở rộng có n + 1 đỉnh nên chọn đúng n cạnh.

Nếu có k cạnh nối với 0 trong cây, ta xây k trạm và n − k tuyến thật. Xóa 0 tạo ra k thành phần tuyến thật, mỗi thành phần có một trạm.

Khi cài đặt, nên lưu loại cạnh hoặc kiểm tra một đầu có phải 0 hay không:

~~~text
cạnh 0–i được chọn       -> xuất địa điểm xây trạm i
cạnh i–j thật được chọn  -> xuất tuyến i–j
~~~

Nếu dùng DSU hỗ trợ nhãn 0 đến n, phải cấp phát đủ n + 1 phần tử và tính số đỉnh toán học là n + 1. Không dùng nhầm điều kiện dừng n − 1 cạnh của bài có n đỉnh thật.

Với hàm khởi tạo DSU trong mã cơ bản, DSU(n) đã tạo các chỉ số 0..n. Tuy vậy, phần đếm số cạnh của thuật toán vẫn phải đổi riêng: bài mở rộng cần n cạnh, không phải n − 1.

### 13.5. Những giả định khiến đỉnh ảo không còn đủ

Phép thêm đỉnh ảo ở đây dựa vào việc một trạm có thể phục vụ toàn bộ thành phần kết nối.

Nếu mỗi trạm chỉ phục vụ tối đa B địa điểm, việc có đường đi đến trạm chưa bảo đảm đủ năng lực. Nếu một tuyến chỉ truyền được lượng giới hạn, tính liên thông cũng chưa đủ.

Nếu đề bắt buộc xây đúng một trạm, MST mở rộng thông thường có thể chọn nhiều trạm như ví dụ trên. Nếu bắt buộc đúng k trạm, ta có thêm ràng buộc về số cạnh kề đỉnh 0; không thể bỏ qua nó.

Nếu chi phí phục vụ tính theo khoảng cách từ trạm đến từng khách hàng, tiền xây cạnh một lần không còn là toàn bộ hàm mục tiêu.

## 14. Quy trình giải trong giới hạn cuộc thi

Có thể dùng một trình tự ngắn trước khi viết mã:

### Bước 1: viết một câu mô tả điều kiện hợp lệ

Ví dụ:

~~~text
Chọn các tuyến được phép sao cho tất cả n địa điểm thuộc một thành phần.
~~~

Hoặc, với bài xây trạm:

~~~text
Mỗi thành phần của các tuyến được chọn phải chứa ít nhất một trạm.
~~~

Hai câu khác nhau dẫn đến hai mô hình khác nhau.

### Bước 2: viết hàm chi phí

Ví dụ:

~~~text
tổng chi phí cạnh mới
~~~

Hoặc:

~~~text
tổng chi phí trạm được xây + tổng chi phí tuyến được xây
~~~

Nếu không thể viết hàm chi phí thành các hạng độc lập trên quyết định, cần phân tích thêm trước khi gán trọng số.

### Bước 3: giải thích vì sao được xét cây

Nêu rõ không có yêu cầu dự phòng, mọi chi phí không âm và bỏ chu trình không làm mất điều kiện hợp lệ. Nếu đề yêu cầu cây ngay từ đầu, dùng chính yêu cầu đó; không cần giả định không âm để định nghĩa MST.

### Bước 4: tính số đỉnh và số cạnh sau biến đổi

- Co hạ tầng có sẵn làm giảm số thành phần cần nối.
- Thêm đỉnh ảo làm tăng số đỉnh lên n + 1.
- Sinh cạnh cho mọi cặp có thể làm số cạnh tăng bậc hai.
- Một đồ thị trung gian quá lớn có thể khiến cách dựng trực tiếp không phù hợp.

### Bước 5: chọn thuật toán và kiểu số

Dùng ràng buộc n, m và công thức trọng số để quyết định Kruskal hay một dạng Prim thích hợp. Ước lượng cả tổng chi phí và bộ nhớ.

### Bước 6: quy kết quả về quyết định của đề

Không chỉ lấy tổng trọng số. Nếu cần xuất phương án, biết mỗi cạnh được chọn tương ứng với tuyến nào, trạm nào hoặc lựa chọn nào trong đầu vào.

### Bước 7: đối chiếu với một ca nhỏ

Một tam giác, một đỉnh cô lập hoặc hai thành phần cũ thường đủ làm lộ sai mô hình mà một bộ dữ liệu ngẫu nhiên lớn khó giải thích.

## 15. Tự tạo ca kiểm thử có mục đích

Các ca sau là gợi ý để người học kiểm tra lời giải. Kết quả dự kiến được suy ra từ cấu trúc của từng ca; bài học không khẳng định mã đã được chạy trên hệ thống chấm.

### 15.1. Một đỉnh, không có cạnh

~~~text
1 0
~~~

Chi phí 0, số cạnh 0. Ca này phát hiện việc đòi phải nhận ít nhất một cạnh hoặc xử lý sai n − 1.

Theo giao diện chương trình, đầu ra có hai dòng đầu là 0 và 0, sau đó là dòng danh sách cạnh rỗng.

### 15.2. Hai đỉnh không có tuyến

~~~text
2 0
~~~

Kết quả IMPOSSIBLE. Không trả 0 chỉ vì chưa cộng chi phí nào.

### 15.3. Một chu trình rẻ

~~~text
3 3
1 2 1
2 3 2
1 3 10
~~~

Chi phí tối ưu bằng 3, chọn ID 1 và 2. Không cộng cả chu trình.

### 15.4. Cạnh song song và cạnh tự nối

~~~text
3 4
1 2 9
1 2 2
2 3 4
2 2 0
~~~

Chi phí tối ưu bằng 6, chọn ID 2 và 3. Cạnh tự nối ID 4 không được tính là một bước ghép thành phần.

### 15.5. Đủ n − 1 cạnh nhưng không liên thông

~~~text
4 3
1 2 1
2 3 1
1 3 1
~~~

Có ba cạnh, nhưng đỉnh 4 cô lập. Kết quả IMPOSSIBLE.

Ca này phát hiện cách kiểm tra sai bằng số cạnh đầu vào thay vì số cạnh được nhận vào rừng.

### 15.6. Nhiều cây tối ưu

~~~text
3 3
1 2 1
1 3 1
2 3 1
~~~

Chi phí tối ưu bằng 2. Có ba lựa chọn bỏ một cạnh khỏi tam giác.

Với quy tắc sắp theo trọng số rồi ID của chương trình, nhận ID 1 và 2. Một lời giải khác nhận ID 1 và 3 vẫn hợp lệ nếu đề chấp nhận mọi MST.

### 15.7. Tất cả tuyến miễn phí

~~~text
3 3
1 2 0
2 3 0
1 3 0
~~~

Chi phí 0 nhưng vẫn cần một cấu trúc nối đủ ba đỉnh. Giá trị tổng bằng 0 tự nó không chứng minh tính liên thông.

### 15.8. Tổng vượt số nguyên 32 bit

~~~text
4 3
1 2 1000000000
2 3 1000000000
3 4 1000000000
~~~

Đồ thị đã là cây, nên phải chọn cả ba cạnh. Tổng bằng 3000000000.

Nếu một chương trình dùng kiểu 32 bit cho tổng, lỗi có thể xảy ra dù từng trọng số đầu vào vẫn biểu diễn được.

### 15.9. Hai mô hình cần bộ kiểm thử riêng

Ngoài định dạng cơ bản, hãy thử:

- Mạng cũ đã nối tất cả đỉnh: chi phí bổ sung phải bằng 0.
- Mạng cũ có chu trình: số thành phần chỉ giảm theo các lần ghép thực sự.
- Sau khi co mạng cũ, vẫn còn hai nhóm không có tuyến nối: phải báo không thể.
- Trạm rẻ ở hai khu vực nhưng tuyến giữa khu vực rất đắt: đỉnh ảo có thể chọn nhiều trạm.
- Một trạm rẻ và mọi tuyến lan truyền rẻ: mô hình có thể chọn một trạm cùng nhiều tuyến.
- Chỉ có một địa điểm trong bài xây trạm: phải trả chi phí trạm tại đó; khác với bài kết nối cơ bản có một đỉnh và chi phí 0.

Ca cuối giúp phát hiện việc dùng lại kết luận “một đỉnh luôn trả 0” mà quên rằng bài xây trạm có thêm quyết định bắt buộc.

## 16. Đối chiếu với vét cạn trên đồ thị rất nhỏ

Khi tự luyện, có thể xây một lời giải tham chiếu để kiểm tra lời giải tối ưu. Việc này đặc biệt hữu ích nếu vừa thêm một phép biến đổi mô hình.

Với n nhỏ và m cũng nhỏ, xét mọi tập con gồm n − 1 cạnh:

1. Khởi tạo một DSU mới.
2. Với từng cạnh trong tập, thử ghép hai đầu.
3. Nếu có cạnh không ghép được, tập đó tạo chu trình nên bỏ.
4. Nếu sau cùng mọi đỉnh liên thông, tính tổng trọng số.
5. Lấy tổng nhỏ nhất trong các cây tìm được.
6. Nếu không có cây nào, kết luận không tồn tại cây khung.

Số tập phải xét là tổ hợp C(m, n − 1), nên cách này chỉ phục vụ các ca rất nhỏ. Ví dụ có thể giữ n không quá 6 và m không quá 12 khi thiết kế một công cụ đối chiếu đơn giản.

Với n = 1, tập con rỗng là ứng viên hợp lệ và có tổng 0. Với m < n − 1 và n > 1, không có đủ cạnh để tạo cây.

Khi so sánh hai lời giải, ưu tiên so sánh:

- Có hoặc không có phương án.
- Tổng tối ưu.
- Tính hợp lệ của các cạnh mà lời giải nhanh xuất ra.

Không bắt buộc hai chương trình xuất cùng một tập ID nếu có nhiều MST.

### 16.1. Kiểm tra riêng phép biến đổi đỉnh ảo

Với vài địa điểm, có thể vét cạn theo các quyết định gốc:

- Tập địa điểm xây trạm.
- Tập tuyến thật được xây.

Với mỗi phương án, xác định các thành phần của tuyến thật và kiểm tra mỗi thành phần có trạm hay không. Tính tiền theo đúng trạm và tuyến được chọn.

Sau đó so sánh giá trị nhỏ nhất này với MST của đồ thị có đỉnh 0. Cách đối chiếu này kiểm tra cả phép mô hình hóa, thay vì chỉ so sánh hai cách cài đặt MST trên cùng một đồ thị.

### 16.2. Giới hạn của kết quả kiểm thử

Một bộ ca vượt qua được không chứng minh thuật toán đúng với mọi đầu vào. Chứng minh mô hình và chứng minh thuật toán vẫn cần thiết.

Ngược lại, một phản ví dụ nhỏ có thể bác bỏ ngay một ý tưởng, chẳng hạn “lấy n − 1 cạnh rẻ nhất” hoặc “chọn một tuyến rẻ nhất cho mỗi địa điểm”. Hãy rút gọn ca lỗi đến mức có thể vẽ bằng tay rồi chỉ ra chính xác giả định nào bị vi phạm.

## 17. Đọc kết quả chấm để định hướng sửa lỗi

Khi hệ thống chấm báo lỗi, giữ nguyên câu hỏi đầu tiên: chương trình đang giải đúng mô hình chưa?

| Kết quả hoặc biểu hiện | Hướng kiểm tra cụ thể |
|---|---|
| Wrong Answer ở ca có đỉnh cô lập | Có giữ đủ n đỉnh và kiểm tra đã nối toàn bộ không? |
| Wrong Answer ở ca có nhiều cạnh rất rẻ trong một vùng | Có bỏ cạnh tạo chu trình và tiếp tục nối các vùng khác không? |
| Wrong Answer ở ca nhiều đáp án | Bộ kiểm tra tự viết có đòi sai một tập ID duy nhất không? |
| Tổng tiền sai sau khi sắp xếp | Có nhầm ID gốc với vị trí mới hoặc cộng cạnh bị bỏ không? |
| Sai ở tổng lớn | Có dùng kiểu đủ rộng cho trọng số, tổng và các phép nhân không? |
| Sai sau khi thêm liên kết có sẵn | Có yêu cầu nhầm n − 1 cạnh mới thay vì nối các thành phần còn lại không? |
| Sai ở bài xây trạm | Có thêm đủ cạnh trạm, đủ n + 1 đỉnh và cho phép nhiều trạm theo đề không? |
| Time Limit Exceeded | Số cạnh thực tế sau khi dựng có vượt dự tính không? DSU có nén đường đi và ghép theo kích thước không? |
| Memory Limit Exceeded | Có vô tình lưu ma trận hoặc sinh mọi cạnh của đồ thị đầy đủ không? |
| Runtime Error | Có chỉ số ngoài miền, đặc biệt là đỉnh 0 và nhãn sau nén không? |

Các hướng này là giả thuyết cần kiểm tra bằng ca cụ thể. Không suy từ một nhãn lỗi rằng chắc chắn phải thay thuật toán.

Nếu sai mô hình, tối ưu tốc độ không chữa được đáp án. Nếu mô hình đúng nhưng không khớp định dạng đầu ra, cần sửa giao diện xuất thay vì thay chứng minh.

## 18. Ba bài tự luyện về mô hình

Các tình huống dưới đây độc lập với nhau. Hãy viết ý nghĩa đỉnh, cạnh, trọng số, điều kiện hợp lệ và kết quả cần xuất trước khi xem phần tự đối chiếu.

### Tình huống A: tuyến trực tiếp đắt hơn đường vòng

Có ba cơ sở A, B, C, tất cả phải nối được với nhau. Các tuyến hai chiều ứng viên:

~~~text
A–B: 3
B–C: 4
A–C: 8
~~~

Mỗi tuyến được xây trả tiền một lần. Không có điều kiện nào về số chặng hoặc thời gian đi lại.

Cần xác định chi phí nhỏ nhất và giải thích vì sao không phải xây cả ba tuyến.

### Tình huống B: hạ tầng có sẵn tạo ba nhóm

Có năm địa điểm. Các tuyến 1–2 và 4–5 đã có, miễn phí sử dụng.

Các tuyến xây mới có thể chọn:

~~~text
2–3: 6
3–4: 2
1–5: 4
2–4: 9
~~~

Cần nối toàn bộ năm địa điểm với chi phí bổ sung nhỏ nhất. Hãy xác định số cạnh mới cần nhận và chọn các tuyến.

### Tình huống C: có thêm yêu cầu dự phòng

Có ba cơ sở với ba tuyến khả thi, mỗi tuyến chi phí 1. Đề yêu cầu sau khi bất kỳ một tuyến đã xây nào bị hỏng, cả ba cơ sở vẫn liên lạc được.

Hãy xác định MST có đáp ứng điều kiện không, và phương án nào thỏa đề trong ví dụ này.

## 19. Tự đối chiếu lập luận

### Tình huống A

Đồ thị có ba đỉnh và ba cạnh vô hướng. Chi phí độc lập, dương, chỉ cần liên thông, nên có thể tìm MST.

Chọn A–B và B–C, tổng 3 + 4 = 7. Cơ sở A đi đến C qua B, nên không cần tuyến trực tiếp A–C.

Nếu đề thay yêu cầu thành “đường từ A đến C có nhiều nhất một chặng”, phương án này không còn đủ. Đó là thay đổi điều kiện hợp lệ, không chỉ thay đổi cách tính tổng.

### Tình huống B

Các thành phần có sẵn là:

~~~text
X = {1, 2}
Y = {3}
Z = {4, 5}
~~~

Đồ thị sau khi co có ba siêu đỉnh. Các cạnh xây mới tương ứng:

~~~text
X–Y: 6
Y–Z: 2
X–Z: 4
X–Z: 9
~~~

Chọn Y–Z giá 2 và X–Z giá 4, tổng bằng 6. Cụ thể xây tuyến 3–4 và 1–5.

Chỉ cần hai cạnh mới vì ban đầu có ba thành phần. Những tuyến miễn phí đã có chịu trách nhiệm kết nối bên trong X và Z.

### Tình huống C

MST có hai cạnh. Bất kỳ cạnh nào trong cây cũng là cầu; nếu nó hỏng, cây mất liên thông. Vì vậy chi phí MST bằng 2 nhưng phương án đó không hợp lệ với yêu cầu dự phòng.

Trong tam giác này phải xây cả ba cạnh, tổng bằng 3. Sau khi mất một cạnh, hai cạnh còn lại vẫn nối cả ba đỉnh.

Ví dụ cho thấy kết quả “có thể bỏ chu trình” phụ thuộc điều kiện hợp lệ. Khi cần chịu lỗi cạnh, bỏ một cạnh trên chu trình có thể làm mất khả năng chịu lỗi.

## 20. Bản ghi lời giải nên có gì?

Một lời giải rõ ràng cho dạng bài này có thể được trình bày bằng các đoạn sau:

1. **Mô hình:** Mỗi đối tượng bắt buộc là một đỉnh; mỗi lựa chọn xây là một cạnh vô hướng có trọng số bằng chi phí bổ sung.
2. **Tương ứng:** Một tập cạnh hợp lệ tương ứng với một mạng đáp ứng yêu cầu đề và có cùng chi phí.
3. **Quy về cây:** Vì chỉ cần liên thông và chi phí không âm, có thể bỏ cạnh trên chu trình mà không tăng tiền, nên tồn tại một lời giải tối ưu là cây.
4. **Thuật toán:** Dùng Kruskal, xét cạnh tăng dần và chỉ nhận cạnh nối hai thành phần khác nhau.
5. **Đúng đắn:** Dùng bất biến rằng các cạnh đã nhận nằm trong một MST, chứng minh bằng phép đổi cạnh.
6. **Khả thi:** Nhận đủ số cạnh cần thiết thì có cây khung; nếu hết cạnh mà còn nhiều thành phần thì không thể.
7. **Độ phức tạp và số học:** Phân tích theo số đỉnh, số cạnh sau mọi phép biến đổi và dùng kiểu tổng đủ rộng.
8. **Diễn giải đầu ra:** Chuyển cạnh đã chọn trở lại tuyến mới, trạm hoặc quyết định gốc.

Không cần sao chép nguyên tám đoạn này cho mọi đề. Cần giữ đủ những lập luận mà mô hình cụ thể đòi hỏi, đặc biệt ở bước biến đổi hạ tầng có sẵn hoặc thêm đỉnh ảo.

## 21. Tài liệu đọc thêm

- [CP-Algorithms — Minimum Spanning Tree: Kruskal](https://cp-algorithms.com/graph/mst_kruskal.html): định nghĩa, các tính chất cơ bản và lập luận trao đổi.
- [CP-Algorithms — Kruskal with Disjoint Set Union](https://cp-algorithms.com/graph/mst_kruskal_with_dsu.html): tổ chức DSU trong thuật toán.
- [CP-Algorithms — Prim's Algorithm](https://cp-algorithms.com/graph/mst_prim.html): các cách triển khai cho đồ thị dày và thưa.
- [USACO Guide — Minimum Spanning Trees](https://usaco.guide/gold/mst): tài liệu luyện tập tiếp theo về Kruskal và Prim.

Khi gặp một đề nối mạng mới, hãy viết trước điều kiện hợp lệ và ý nghĩa chi phí. Chỉ sau khi hai phần đó khớp với mô hình cây khung, việc chọn và cài đặt thuật toán MST mới giải đúng bài cần giải.
