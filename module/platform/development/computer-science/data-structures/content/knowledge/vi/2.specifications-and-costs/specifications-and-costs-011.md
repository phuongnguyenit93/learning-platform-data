# Vai trò của phân bố dữ liệu và chuỗi thao tác thực tế

Trong phân tích cấu trúc dữ liệu, câu hỏi “thao tác này mất O(1), O(log n) hay O(n)?” là điểm khởi đầu, chưa phải toàn bộ câu trả lời. Hai chương trình cùng dùng bảng băm, cùng có một triệu mục và cùng thực hiện một trăm nghìn thao tác vẫn có thể khác biệt rõ rệt về thời gian chạy, bộ nhớ và độ trễ. Lý do là **dữ liệu có hình dạng nào**, **truy cập phân bố ra sao**, **các thao tác diễn ra theo thứ tự nào** và **trạng thái cấu trúc thay đổi như thế nào**.

Bài học thuộc chương **Đặc tả và chi phí** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta dùng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị để hiểu cách gắn đặc tả thao tác với phân tích thời gian/bộ nhớ, từ đó lựa chọn cấu trúc phù hợp với bài toán thực tế.

## 1. Đặc tả thao tác phải đi trước lựa chọn cấu trúc

**Đặc tả** cho biết cấu trúc phải làm được gì và điều kiện nào luôn phải đúng. **Phân tích chi phí** cho biết cần bao nhiêu công sức để thực hiện những việc đó dưới các giả định cụ thể.

Ví dụ, với một kho sản phẩm, “tìm sản phẩm” vẫn chưa phải đặc tả đủ rõ. Cần biết ta tìm **theo mã SKU chính xác**, **theo khoảng giá**, hay **theo thứ tự được thêm vào**. Một bảng băm thích hợp với truy cập theo khóa chính xác; cây tìm kiếm cân bằng hỗ trợ cả tìm theo khóa và truy vấn theo thứ tự; mảng thích hợp với truy cập theo vị trí và duyệt tuần tự.

Các câu hỏi cần chốt:

1. **Tập thao tác:** tra cứu, thêm, xóa, cập nhật, duyệt, truy vấn khoảng, lấy min/max, lấy phần tử đầu/cuối, kiểm tra quan hệ…?
2. **Bất biến:** khóa có duy nhất không; thứ tự có phải được bảo toàn không; cây có phải cân bằng không; heap có giữ quy tắc ưu tiên không?
3. **Kích thước và phạm vi:** có bao nhiêu mục *n*, có bao nhiêu truy vấn *q*, số đỉnh *V* và cạnh *E* là bao nhiêu?
4. **Phân bố và lịch sử:** khóa có trùng nhiều không; giá trị đã sắp xếp hay ngẫu nhiên; truy cập tập trung vào một số ít mục hay trải đều; thêm và xóa diễn ra theo đợt hay xen kẽ?
5. **Mục tiêu hiệu năng:** cần tối ưu thời gian tổng, độ trễ từng thao tác, độ trễ cực đại, bộ nhớ đỉnh hay sự ổn định khi dữ liệu bất lợi?

Không phải lúc nào cũng cần mô tả phân bố bằng một mô hình xác suất phức tạp. Đếm tần suất thao tác, kích thước dữ liệu ở từng thời điểm và các đặc điểm nổi bật của dữ liệu thường đã giúp loại bỏ nhiều lựa chọn không phù hợp.

## 2. Phân biệt bốn khái niệm chi phí

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Trường hợp xấu nhất (worst case)** | Một thao tác có thể tệ đến mức nào trong những trạng thái/đầu vào được phép? | Tra cứu bảng băm có thể O(n) khi xảy ra nhiều xung đột, tùy cách xử lý. |
| **Chi phí kỳ vọng (expected case)** | Trung bình theo mô hình ngẫu nhiên đã nêu thì sao? | Tra cứu bảng băm kỳ vọng O(1) nếu giả định phân bố băm phù hợp và hệ số tải được kiểm soát. |
| **Chi phí phân bổ (amortized)** | Trong **cả chuỗi** thao tác, chi phí lớn thi thoảng có được bù bởi nhiều thao tác rẻ không? | Thêm vào cuối mảng động là O(1) phân bổ khi tăng dung lượng theo cấp số nhân. |
| **Chi phí quan sát được** | Trên dữ liệu, mã cài đặt và phần cứng thực tế, độ trễ và bộ nhớ là bao nhiêu? | Cấu trúc mảng thường tận dụng tính liên tục bộ nhớ tốt hơn danh sách liên kết khi duyệt. |

Ba điểm dễ nhầm:

- **O(1) phân bổ không có nghĩa mỗi lần đều O(1).** Một lần tăng dung lượng mảng động vẫn có thể phải sao chép O(n) phần tử.
- **O(1) kỳ vọng không phải bảo đảm cho mọi khóa.** Kết luận kỳ vọng chỉ đúng theo giả định về băm và dữ liệu/chiến lược ngẫu nhiên.
- **Đếm thao tác như nhau không bảo đảm thời gian như nhau.** Vị trí chèn, kích thước hiện tại, tính cục bộ bộ nhớ và cách cài đặt đều có thể làm chi phí khác nhau.

Giả sử một chuỗi có *m* thao tác. Nếu chi phí thao tác thứ *i* khi cấu trúc ở trạng thái *Sᵢ* là *cᵢ*, thì:

\[
T_{\text{total}}=\sum_{i=1}^{m}c_i(S_i,\text{đầu vào}_i),\qquad
\overline{T}=\frac{T_{\text{total}}}{m}.
\]

Đây là cách diễn đạt tổng chi phí của chuỗi; **không** phải công thức cho rằng mọi thao tác đều có cùng chi phí. Để đánh giá bộ nhớ cũng phải xét **mức sử dụng lớn nhất theo thời gian**, cùng phần dung lượng đã cấp phát nhưng chưa trả lại.

## 3. “Phân bố dữ liệu” gồm những gì?

Trong thực hành, cần tách **phân bố của các mục đang lưu** khỏi **phân bố của các yêu cầu truy cập**.

### 3.1. Phân bố của dữ liệu được lưu

- **Thứ tự:** khóa tăng dần, giảm dần, ngẫu nhiên hay được nhóm theo một thuộc tính. Đối với cây tìm kiếm nhị phân không tự cân bằng, **thứ tự chèn** quan trọng hơn việc chỉ biết tập khóa.
- **Độ trùng lặp:** một triệu bản ghi nhưng chỉ có một nghìn khóa khác nhau? Cần xác định cấu trúc cho phép khóa trùng, ghi đè giá trị hay đếm tần suất.
- **Mức độ trải rộng:** ID liên tiếp, ID rất thưa, chuỗi ngắn/dài, phân phối trọng số không đều… có thể ảnh hưởng đến cách mã hóa, kích thước và chi phí so sánh/băm.
- **Hình dạng quan hệ:** trong đồ thị, số lượng cạnh và phân bố bậc đỉnh quyết định lượng công việc tại từng đỉnh khi duyệt danh sách kề.
- **Mức độ biến động:** số mục ổn định, tăng liên tục hay thường xuyên tăng rồi co lại quyết định yêu cầu cấp phát và thu hồi bộ nhớ.

### 3.2. Phân bố của truy cập

- **Đều:** mọi mục có xác suất được hỏi gần như nhau.
- **Lệch (skewed):** một nhóm nhỏ khóa được đọc hoặc cập nhật rất thường xuyên; thường gọi là các khóa “nóng” (*hot keys*).
- **Có tính cục bộ thời gian:** mục vừa truy cập có khả năng sớm được truy cập lại.
- **Có tính cục bộ không gian:** sau khi xử lý mục ở vị trí *i*, chương trình thường xử lý vị trí *i + 1*.
- **Có tương quan:** một lượt xem sản phẩm có thể dẫn đến truy cập nhiều sản phẩm liên quan trong đồ thị.

**Lưu ý quan trọng:** truy vấn tập trung vào một khóa nóng **không tự động làm tăng xung đột băm**. Xung đột là chuyện các **khóa khác nhau** được ánh xạ đến cùng vị trí/nhóm chứa. Tần suất truy cập cao vào một khóa có thể tác động đến cache, tranh chấp đồng thời hoặc độ nóng của vùng dữ liệu, nhưng phải đánh giá riêng.

## 4. Phân bố tác động thế nào đến từng cấu trúc?

| Cấu trúc | Dữ liệu/chuỗi thao tác đáng chú ý | Hệ quả về chi phí |
| --- | --- | --- |
| **Mảng, mảng động** | Truy cập theo chỉ mục, duyệt liên tiếp; chèn/xóa ở đầu hay giữa; tăng kích thước theo đợt | Truy cập chỉ mục O(1); chèn/xóa giữa thường O(n); thêm cuối O(1) phân bổ với chính sách tăng dung lượng thích hợp. |
| **Danh sách liên kết** | Có sẵn tham chiếu tới nút cần sửa hay phải tìm từ đầu; cần chèn đầu/cuối thường xuyên | Chèn sau nút đã biết O(1) với danh sách đơn; tìm nút theo vị trí thường O(n). Thêm cuối O(1) nếu duy trì tham chiếu đuôi phù hợp. |
| **Stack** | Số lượt push liên tiếp trước khi pop; độ sâu tối đa | Push/pop O(1) hoặc O(1) phân bổ tùy cài đặt; bộ nhớ phụ thuộc độ sâu và dung lượng cấp phát. |
| **Queue/deque** | Dòng sự kiện liên tục hay các đợt dồn; kích thước hàng đợi cực đại | Enqueue/dequeue O(1) hoặc O(1) phân bổ với deque/mảng vòng phù hợp; phiên bản mảng phải dịch trái mỗi lần lấy đầu có thể O(n). |
| **Bảng băm** | Chất lượng hàm băm, khóa trùng, hệ số tải, xung đột, lần mở rộng bảng | Tra cứu/chèn/xóa thường O(1) kỳ vọng theo giả định chuẩn; có thể O(n) trong tình huống bất lợi, và mở rộng bảng gây chi phí đột biến. |
| **Cây tìm kiếm** | Thứ tự chèn, mức cân bằng, phân bố truy vấn theo khoảng | BST không cân bằng có thể cao O(n); cây cân bằng giữ chiều cao O(log n), hỗ trợ truy vấn có thứ tự. |
| **Heap** | Mẫu ưu tiên được chèn, số lần lấy cực trị, kích thước hàng đợi ưu tiên | Với heap nhị phân, xem min/max O(1), thêm và lấy cực trị O(log n) trường hợp xấu; giá trị ưu tiên có thể ảnh hưởng số bước hoán đổi thực tế. |
| **Đồ thị** | Số cạnh, bậc của từng đỉnh, mức độ dày đặc, số lần hỏi cạnh/duyệt láng giềng | Danh sách kề tốn O(V + E) bộ nhớ; BFS/DFS toàn đồ thị O(V + E); chi phí xử lý riêng một đỉnh có thể phụ thuộc bậc đỉnh. |

**Chi phí bộ nhớ và bất biến** cũng đổi theo lựa chọn: nút của danh sách liên kết cần tham chiếu bổ sung; bảng băm giữ dung lượng dự phòng; cây cân bằng giữ thông tin cấu trúc; heap giữ bất biến ưu tiên; đồ thị có thể chọn danh sách kề hoặc ma trận kề. Độ phức tạp trong bảng là mô hình thông dụng, không thay thế kiểm tra API cụ thể.

## 5. Trường hợp 1: cùng tập khóa, khác thứ tự chèn vào cây

Giả sử ta chèn các khóa **1, 2, 3, 4, 5** vào **cây tìm kiếm nhị phân (BST) không tự cân bằng**, mỗi khóa một lần.

~~~text
Chèn theo thứ tự 1, 2, 3, 4, 5:

1
 \
  2
   \
    3
     \
      4
       \
        5

Cây suy biến thành một đường dài.
~~~

Tập khóa không có gì bất thường; chính **chuỗi chèn theo thứ tự tăng dần** tạo ra cây cao. Nếu mỗi lần chèn khóa mới lớn hơn tất cả các khóa trước, thao tác thứ *k* phải lần qua *k − 1* nút. Với *n* khóa, tổng số lần so sánh trong mô hình này là:

\[
0+1+2+\cdots+(n-1)=\frac{n(n-1)}{2}=\Theta(n^2).
\]

Chẳng hạn, với **10.000** khóa chèn tăng dần, tổng khoảng **49.995.000** lần so sánh với nút có sẵn theo cách cài đặt này. Đảo thứ tự chèn hay chèn ngẫu nhiên có thể cho cây nông hơn, nhưng BST không cân bằng **vẫn không bảo đảm** chiều cao O(log n) ở trường hợp xấu.

Với **AVL** hoặc **cây đỏ-đen** có cơ chế tái cân bằng, chiều cao được giữ ở O(log n), nên mỗi lần tìm/chèn/xóa thường có chặn trên O(log n) theo mô hình so sánh khóa; chèn *n* mục có tổng O(n log n).

**Bài học:** nếu nguồn dữ liệu thường đến theo mã tăng dần (ID sinh tuần tự, thời gian sự kiện), thứ tự thao tác là đặc điểm đầu vào quan trọng. Muốn tìm theo khoảng hoặc duyệt có thứ tự, cân nhắc cây cân bằng thay vì dựa vào BST không cân bằng.

## 6. Trường hợp 2: dữ liệu có khóa nóng và lựa chọn cách tra cứu

Giả sử một cửa hàng có **100.000 sản phẩm**. Hệ thống thực hiện **1.000** truy vấn chính xác theo SKU. Có hai lựa chọn:

**A.** Lưu danh sách chưa sắp xếp, mỗi truy vấn quét từ đầu đến khi tìm thấy SKU.

**B.** Dựng dictionary/bảng băm ánh xạ **SKU → sản phẩm**, sau đó tra cứu theo SKU.

Nếu vị trí sản phẩm được truy vấn phân bố gần đều trên các vị trí và mọi truy vấn đều tìm thấy mục, mỗi lượt quét có thể cần trung bình khoảng **50.000** lần kiểm tra. Một nghìn lượt quét tương đương khoảng **50 triệu** lần kiểm tra. Với bảng băm có hàm băm/phân bố phù hợp, dựng bảng là O(n) kỳ vọng và **1.000** lượt tra cứu thêm khoảng O(1.000) kỳ vọng.

Đổi lại, phương án B cần **bộ nhớ cho cấu trúc chỉ mục** và công bảo trì khi thêm/xóa/đổi SKU. Nếu chỉ truy vấn **một lần**, thời gian và bộ nhớ dựng bảng băm có thể không đáng; quét một lượt có thể đủ. Đây là ví dụ vì sao **số lượng và thứ tự thao tác** phải nằm trong quyết định.

### Nếu 90% lượt truy vấn hỏi cùng một SKU?

Khi truy cập lệch, số lần kiểm tra của cách quét còn phụ thuộc **vị trí của SKU nóng** trong danh sách. Đưa mục nóng lên đầu có thể giảm trung bình, nhưng cơ chế đổi thứ tự sẽ có chi phí và có thể không đáp ứng yêu cầu giữ thứ tự ban đầu. Bảng băm vẫn cần xử lý xung đột dựa vào **phân bố khóa khác nhau và hàm băm**, không dựa đơn thuần vào việc SKU nóng được hỏi nhiều.

Trong hệ thống nhiều luồng, một khóa nóng còn có thể tạo **tranh chấp cập nhật** nếu nhiều yêu cầu cùng sửa một bản ghi. Đây là vấn đề đồng thời và đồng bộ hóa, không tự giải quyết bằng việc đổi loại cấu trúc dữ liệu.

## 7. Trường hợp 3: chuỗi thao tác làm lộ chi phí phân bổ

Mảng động thường tăng dung lượng theo hệ số (ví dụ gấp đôi) khi đầy. Trong một lần mở rộng, nó phải cấp phát vùng chứa mới và sao chép những mục cũ:

~~~text
Số mục | Dung lượng trước | Khi thêm tiếp
   1   |        1         | cần mở rộng lên 2
   2   |        2         | cần mở rộng lên 4
   4   |        4         | cần mở rộng lên 8
   8   |        8         | cần mở rộng lên 16
~~~

Giả sử bắt đầu với dung lượng 1 và gấp đôi khi đầy. Trong **n** lượt thêm cuối, tổng các mục bị sao chép do mở rộng có dạng:

\[
1+2+4+\cdots < 2n.
\]

Cộng với **n** thao tác ghi phần tử mới, tổng chi phí là O(n), tức **O(1) phân bổ mỗi lần thêm**, dù một lượt mở rộng riêng lẻ có thể tốn O(n).

Kết luận này phụ thuộc **chính sách tăng dung lượng**. Nếu một mảng phải cấp phát lại và sao chép toàn bộ sau **mỗi** lần thêm, thì chuỗi **n** lượt thêm có thể tốn Θ(n²). Ngược lại, với cấu trúc tăng dung lượng theo cấp số nhân, muốn hạn chế độ trễ của từng lần thêm có thể cấp trước dung lượng phù hợp hoặc dùng cấu trúc khác nếu độ trễ cực đại là yêu cầu nghiêm ngặt.

### Chuỗi push/pop và bộ nhớ đỉnh

Xét hai chương trình đều có **50.000 push** và **50.000 pop** trên stack:

~~~text
Chuỗi A: push × 50.000, sau đó pop × 50.000
          Độ sâu tối đa = 50.000 phần tử.

Chuỗi B: lặp 50.000 lần { push; pop; }
          Độ sâu tối đa = 1 phần tử.
~~~

Hai chuỗi có cùng số thao tác, nhưng **số phần tử đang sống tối đa** hoàn toàn khác. Với stack cấp phát động, bộ nhớ đã **đặt trước** có thể còn lớn sau một đợt tăng kích thước, tùy chính sách thu hẹp; phải phân biệt dung lượng cấp phát với số phần tử còn sống.

Tình huống tương tự xảy ra ở **queue**: nếu yêu cầu đến nhanh hơn khả năng xử lý trong một khoảng thời gian, kích thước hàng đợi có thể tăng mạnh dù enqueue/dequeue đều O(1). Cần quan sát **độ dài hàng đợi cực đại**, độ trễ chờ và khả năng xử lý đột biến.

## 8. Trường hợp 4: đồ thị thưa, đồ thị dày và đỉnh bậc lớn

Giả sử đồ thị có *V* đỉnh và *E* cạnh. Với **danh sách kề**, mỗi đỉnh lưu tập/danh sách các đỉnh kề:

~~~text
A: [B, C, D, E]    ← A có bậc 4
B: [A]
C: [A]
D: [A]
E: [A]
~~~

Trong đồ thị này, việc liệt kê láng giềng của A tốn Θ(4), trong khi của B tốn Θ(1). Ở đồ thị lớn, vài **đỉnh trung tâm** có thể có bậc rất cao, dẫn đến độ trễ khác nhau theo truy vấn, dù BFS/DFS trên **toàn bộ** đồ thị vẫn có chặn trên O(V + E) nếu dùng danh sách kề và đánh dấu đã thăm phù hợp.

| Câu hỏi thường gặp | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| Bộ nhớ | O(V + E) | O(V²) |
| Kiểm tra cạnh **u → v** | O(bậc(u)) nếu danh sách chưa lập chỉ mục; có thể O(1) kỳ vọng nếu tập băm kề | O(1) |
| Liệt kê mọi láng giềng của **u** | O(bậc(u)) | O(V) |
| Duyệt BFS/DFS toàn bộ đồ thị | O(V + E) | O(V²) |

Các con số giả định truy cập trực tiếp đến đỉnh và thao tác trên danh sách/tập kề thông dụng. Với đồ thị **thưa** (*E* nhỏ so với *V²*), danh sách kề thường tiết kiệm bộ nhớ. Với đồ thị **dày**, phải kiểm tra rất nhiều cặp đỉnh và có đủ bộ nhớ, ma trận kề có thể thích hợp.

Phân bố bậc còn ảnh hưởng cách chia việc: nếu 90% cạnh tập trung ở ít đỉnh, chia đồng đều số **đỉnh** cho các luồng không chắc chia đồng đều số **cạnh** cần xử lý. Khi đó nên đo tổng số cạnh được duyệt và tải thực tế của từng nhóm công việc.

## 9. Trường hợp 5: ưu tiên, trùng lặp và thứ tự trong heap

**Binary heap** duy trì bất biến: với min-heap, **ưu tiên của cha không lớn hơn ưu tiên của con**. Vì hình dạng là cây nhị phân hoàn chỉnh và thường lưu trong mảng, chiều cao heap là O(log n).

- **peek** phần tử ưu tiên nhỏ nhất: O(1).
- **push** một phần tử: O(log n) trường hợp xấu.
- **pop** phần tử ưu tiên nhỏ nhất: O(log n) trường hợp xấu.
- **heapify** từ *n* phần tử: O(n) theo thuật toán xây heap từ dưới lên.

Phân bố mức ưu tiên ảnh hưởng tới **số lần so sánh/đổi chỗ thực tế**, nhưng không làm thay đổi chặn trên O(log n) của push/pop trong binary heap. Nếu nhiều mục có cùng mức ưu tiên, cấu trúc heap **không mặc nhiên bảo đảm ổn định theo thời điểm đến**. Muốn các tác vụ cùng ưu tiên được lấy theo FIFO, có thể sử dụng thêm **số thứ tự tăng dần** để phá hòa:

~~~python
import heapq
from itertools import count

pending = []
sequence = count()

def enqueue(priority, task):
    heapq.heappush(pending, (priority, next(sequence), task))

def dequeue():
    priority, _, task = heapq.heappop(pending)
    return priority, task

enqueue(2, "gửi hóa đơn")
enqueue(1, "xử lý lỗi")
enqueue(2, "lưu báo cáo")

assert dequeue() == (1, "xử lý lỗi")
assert dequeue() == (2, "gửi hóa đơn")
assert dequeue() == (2, "lưu báo cáo")
~~~

Ở đây, số thứ tự bảo đảm sự ổn định **trong các phần tử có cùng priority**, đồng thời tránh phải so sánh trực tiếp đối tượng **task**. Nếu chỉ lấy phần tử đến trước thì queue là đủ; nếu cần lấy theo ưu tiên, heap có ích dù mỗi lần lấy thường đắt hơn queue.

## 10. Chuỗi thao tác và bất biến phải được đánh giá cùng nhau

Lựa chọn cấu trúc còn phụ thuộc các thay đổi mà một thao tác gây ra cho những thao tác kế tiếp.

| Chuỗi thao tác | Điều gì thay đổi sau mỗi bước? | Cấu trúc cần xem xét |
| --- | --- | --- |
| Thêm rồi truy cập ngẫu nhiên theo chỉ mục nhiều lần | Vị trí phần tử ổn định nếu chỉ thêm cuối | Mảng/mảng động. |
| Chèn và xóa liên tục tại đầu | Các phần tử phải dịch chuyển trong mảng | Danh sách liên kết có head; deque thích hợp nếu cần thao tác ở hai đầu. |
| Tìm theo ID lặp lại, ít thay đổi dữ liệu | Xây chỉ mục một lần rồi dùng nhiều lần | Bảng băm/map; bổ sung cấu trúc giữ thứ tự nếu cần truy vấn khoảng. |
| Chèn dần các khóa tăng theo thời gian | BST thường có nguy cơ lệch nếu không cân bằng | Cây cân bằng hoặc cấu trúc khác theo đặc tả truy vấn. |
| Ưu tiên thay đổi trong lúc chờ | Heap phải khôi phục bất biến và cần cơ chế cập nhật vị trí nếu muốn thay khóa trực tiếp | Heap có quản lý vị trí, hoặc chèn bản ghi ưu tiên mới và bỏ qua bản ghi cũ khi lấy theo chính sách phù hợp. |
| Xóa đỉnh/cạnh rồi truy vấn quan hệ | Danh sách kề/ma trận phải phản ánh đồ thị mới; tập visited cũ có thể lỗi thời | Mô hình đồ thị hỗ trợ cập nhật và truy vấn tương ứng. |

Ví dụ, nếu luôn muốn lấy phần tử thứ *k* của danh sách liên kết, dù chèn rất nhanh, các lần tìm theo vị trí có thể trở thành nút thắt O(n). Nếu chuyển sang mảng, chèn đầu có thể O(n). Không có lựa chọn “tối ưu mọi thao tác” nếu đặc tả đòi hỏi các thao tác với tính chất đối nghịch.

Với **queue cài bằng mảng vòng**, bất biến có thể gồm: **head** trỏ mục đầu hợp lệ, **size** đếm số phần tử, vị trí truy cập được tính theo modulo dung lượng. Thao tác dequeue chỉ cần dịch **head**, không dịch mọi phần tử. Ngược lại, một cách cài bằng mảng liên tục mà mỗi lần dequeue dịch tất cả phần tử còn lại sẽ có chi phí O(n) cho mỗi lần lấy đầu khi hàng đợi dài. Cùng tên cấu trúc “queue”, **cài đặt** khác nhau cho chi phí khác nhau.

## 11. Từ mô tả công việc đến hồ sơ tải thực tế

Trước khi chọn cấu trúc, nên lập một **hồ sơ tải** (*workload profile*) tối thiểu:

| Chỉ số cần quan sát | Cách đo hoặc câu hỏi | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ thao tác | Bao nhiêu % get, insert, delete, scan, min/max? | Thao tác chiếm đa số có thể quyết định tổng thời gian. |
| Kích thước theo thời gian | *n* trung bình, *n* lớn nhất, tần suất tăng/giảm | Dự báo bộ nhớ, số lần mở rộng, độ sâu cây/heap. |
| Độ trùng và số khóa riêng biệt | Có bao nhiêu mục, bao nhiêu khóa khác nhau? | Quyết định chính sách map, multimap, tập hợp hoặc đếm. |
| Tần suất khóa nóng | 1%, 5%, 10% khóa phổ biến nhất nhận bao nhiêu truy vấn? | Thấy độ lệch truy cập, khả năng cache/tranh chấp. |
| Thứ tự chèn | Tăng dần, theo thời gian, theo lô hay ngẫu nhiên? | Giải thích cây lệch, việc mở rộng, tải theo đợt. |
| Phân bố vị trí thao tác | Chèn/xóa thường ở đầu, giữa hay cuối? | Phân biệt mảng, linked list, deque. |
| Hình dạng đồ thị | *V*, *E*, phân bố bậc, độ dày đặc | Chọn biểu diễn và đánh giá độ trễ ở đỉnh bậc lớn. |
| Độ trễ và bộ nhớ | Trung vị, p95/p99, cực đại, cấp phát, bộ nhớ đỉnh | Phát hiện đợt mở rộng và thao tác tốn kém hiếm gặp. |

Một đoạn Python đơn giản dưới đây **thống kê phân bố yêu cầu**, không giả vờ đo tốc độ của một cấu trúc:

~~~python
from collections import Counter

# Mỗi sự kiện gồm (thao_tác, khóa).
events = [
    ("put", "SP-01"),
    ("put", "SP-02"),
    ("get", "SP-01"),
    ("get", "SP-01"),
    ("get", "SP-02"),
    ("delete", "SP-02"),
    ("get", "SP-01"),
]

counts = Counter(op for op, key in events)
lookups = Counter(key for op, key in events if op == "get")
lookup_total = sum(lookups.values())

hot_key = lookups.most_common(1)
hot_share = (
    hot_key[0][1] / lookup_total
    if lookup_total else 0.0
)

present = set()
peak_distinct_keys = 0
for op, key in events:
    if op == "put":
        present.add(key)
    elif op == "delete":
        present.discard(key)
    peak_distinct_keys = max(peak_distinct_keys, len(present))

print("Tần suất thao tác:", counts)
print("Tỷ lệ get vào khóa nóng nhất:", hot_share)
print("Số khóa hiện diện tối đa:", peak_distinct_keys)
~~~

Đoạn mã giả định thao tác **put** tạo hoặc cập nhật một khóa duy nhất và **delete** xóa khóa nếu tồn tại. Với dữ liệu có bản ghi trùng khóa hoặc cấu trúc cho phép nhiều giá trị trên một khóa, cần thay cách đếm cho đúng đặc tả. Trên hệ thống thực, có thể đo thêm số lần di chuyển phần tử, số lần so sánh khóa, số lần rehash, chiều cao cây, độ dài hàng đợi và bậc của những đỉnh được duyệt.

### Ma trận thử nghiệm để tránh kết luận thiên lệch

Không chỉ benchmark trên một mảng sinh ngẫu nhiên. Hãy thử tối thiểu những kiểu tải **phù hợp với ứng dụng**:

| Dữ liệu | Chuỗi thao tác | Điều cần kiểm tra |
| --- | --- | --- |
| Khóa tăng dần và khóa xáo trộn | Chèn lần lượt, rồi tìm và xóa | BST có lệch không? Cây cân bằng có giữ giới hạn? |
| Khóa phân tán và nhiều khóa dễ xung đột | Get/put theo khóa | Bảng băm xử lý collision và tăng dung lượng thế nào? |
| Truy cập đều và truy cập khóa nóng | Lặp nhiều lượt get/update | Tác động đến thời gian thực, cache và tranh chấp nếu có đồng thời. |
| Kích thước ổn định và tăng theo đợt | Thêm liên tục, xen kẽ thêm/xóa | Độ trễ đột biến, bộ nhớ cấp phát và khả năng thu hẹp. |
| Đồ thị thưa và đồ thị có hub | Liệt kê láng giềng, tìm cạnh, BFS | Chi phí phụ thuộc bậc và kiểu lưu cạnh. |
| Nhiều mục có ưu tiên bằng nhau | Enqueue/dequeue ưu tiên | Thứ tự hòa và chi phí cập nhật ưu tiên có đáp ứng đặc tả? |

**Giữ công bằng khi đo:** dùng cùng tập thao tác có cùng kết quả quan sát được, định nghĩa rõ chi phí dựng chỉ mục, chạy đủ dữ liệu để thấy trường hợp đắt, đo cả thời gian và bộ nhớ. Phân biệt thời gian **khởi tạo**, **xử lý ổn định** và **dọn dẹp**; độ trễ p99 có thể quan trọng hơn trung bình trong dịch vụ nhạy với trễ.

## 12. Quy trình chọn cấu trúc từ phân bố và chuỗi thao tác

Giả sử bài toán là lưu hàng triệu sự kiện và thường hỏi “sự kiện có ID này là gì?”, đôi lúc cần “mọi sự kiện trong khoảng thời gian này”, và các sự kiện đến thành từng đợt:

1. **Chốt đặc tả:** ID có duy nhất? Có cần thứ tự theo thời gian? Có cho cập nhật/xóa không?
2. **Đo tải:** bao nhiêu truy vấn ID, bao nhiêu truy vấn khoảng, số sự kiện mỗi đợt, số mục tối đa?
3. **Liệt kê ứng viên:** bảng băm theo ID để truy vấn chính xác; cây cân bằng hoặc mảng đã sắp xếp theo thời gian để hỏi khoảng; một cấu trúc có thể không phục vụ tốt cả hai loại truy vấn.
4. **Ước lượng tổng chi phí:** dựng và bảo trì chỉ mục + các lượt truy vấn + chi phí cấp phát + bộ nhớ. Nếu giữ đồng thời nhiều cấu trúc, cần duy trì bất biến **cùng một sự kiện phải có mặt/được xóa nhất quán**.
5. **Thử trên chuỗi đại diện:** khóa tăng dần, truy cập nóng, đợt ghi lớn, kích thước đạt ngưỡng mở rộng; kiểm tra cả thời gian trung bình và độ trễ đột biến.
6. **Chọn theo mục tiêu thực:** ưu tiên sự ổn định nếu có yêu cầu độ trễ cứng; ưu tiên truy cập nhanh theo khóa nếu đó là phần lớn tải; ưu tiên biểu diễn gọn nếu bộ nhớ bị giới hạn.

Có thể dùng một sơ đồ quyết định ngắn:

~~~text
Biết vị trí và truy cập ngẫu nhiên nhiều?  ──► Mảng
Chèn/xóa sau nút đã biết thường xuyên?     ──► Danh sách liên kết
Lấy vào sau ra trước?                       ──► Stack
Lấy vào trước ra trước?                     ──► Queue/deque
Tra cứu bằng khóa chính xác thường xuyên?  ──► Bảng băm
Tìm theo thứ tự/khoảng, cập nhật liên tục? ──► Cây tìm kiếm cân bằng
Lấy phần tử có ưu tiên cao/thấp nhất?       ──► Heap
Duyệt quan hệ giữa các đối tượng?          ──► Đồ thị
~~~

Sơ đồ trên là **gợi ý định hướng**, không thay thế đặc tả và đo đạc; một bài toán thực có thể cần kết hợp nhiều cấu trúc.

## 13. Câu hỏi tự kiểm tra

1. Hai chương trình cùng thực hiện 100.000 lượt push và pop. Vì sao bộ nhớ tối đa có thể khác nhau rất lớn?
2. Vì sao cùng tập khóa 1 đến 10.000, BST không cân bằng lại có hiệu năng khác nhau khi thay thứ tự chèn?
3. Một SKU được đọc 80% số lượt truy vấn. Điều đó có đủ để kết luận bảng băm của hệ thống có nhiều xung đột không? Vì sao?
4. Vì sao thêm cuối mảng động vừa có thể có **một lần O(n)**, vừa có thể đạt **O(1) phân bổ**?
5. Nếu phần lớn truy vấn cần liệt kê láng giềng trong đồ thị thưa, nên cân nhắc kiểu lưu cạnh nào? Khi nào ma trận kề đáng xem xét?
6. Nếu 1% yêu cầu mất 100 ms vì rehash hay mở rộng bộ nhớ nhưng phần còn lại dưới 1 ms, chỉ số trung bình đã phản ánh đủ trải nghiệm người dùng chưa?

**Điểm cần nhớ:** chi phí của cấu trúc dữ liệu là thuộc tính của **cấu trúc + cài đặt + phân bố đầu vào + chuỗi thao tác + mục tiêu đo lường**. Độ phức tạp Big-O giúp xác định giới hạn và xu hướng tăng trưởng; còn phân bố dữ liệu, thứ tự thao tác, bất biến và đo lường thực tế quyết định cấu trúc nào phù hợp nhất với một bài toán cụ thể.
