# So sánh chi phí xây dựng, cập nhật, duyệt và truy vấn hàng loạt

Một cấu trúc dữ liệu không nên được chọn chỉ vì một thao tác riêng lẻ có độ phức tạp Big-O đẹp. Trong một ứng dụng thực tế, dữ liệu phải được nạp vào, cập nhật, duyệt, tìm kiếm và đôi khi xử lý theo lô. Cấu trúc có truy vấn điểm rất nhanh có thể tốn nhiều chi phí xây dựng hoặc bộ nhớ; cấu trúc cập nhật dễ dàng có thể duyệt và truy vấn theo khoảng kém hiệu quả.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta lựa chọn giữa mảng, danh sách liên kết, bảng băm, cây, heap và các cấu trúc liên quan dựa trên bất biến, thao tác và chi phí thời gian, bộ nhớ. Bài này đặt bốn nhóm thao tác vào cùng một khung so sánh: **xây dựng**, **cập nhật**, **duyệt**, và **truy vấn hàng loạt**.

## 1. Bắt đầu từ workload, không bắt đầu từ tên cấu trúc

Trước khi chọn cấu trúc, hãy mô tả cách ứng dụng thực sự sử dụng dữ liệu. Một workload (mẫu công việc) có thể được tóm tắt bằng:

- \(N\): số phần tử cần lưu.
- \(B\): số phần tử được nạp hoặc xử lý trong một lô.
- \(U\): số lần thêm, sửa hoặc xóa trong một khoảng thời gian.
- \(Q\): số truy vấn cần thực hiện.
- \(S\): số lượt duyệt toàn bộ hoặc gần toàn bộ dữ liệu.
- \(K\): tổng số phần tử được trả về bởi các truy vấn.

Không phải mọi workload đều cần đủ các tham số này. Điều quan trọng là phân biệt truy vấn điểm với truy vấn khoảng, thao tác đơn lẻ với thao tác theo lô, và cập nhật trực tuyến với cập nhật có thể gom lại.

Ví dụ, hai ứng dụng đều lưu một triệu bản ghi nhưng có nhu cầu rất khác:

| Workload | Mẫu thao tác chủ đạo | Hướng lựa chọn ban đầu |
|---|---|---|
| Bộ đếm theo mã người dùng | Nạp một lần, tra cứu và cập nhật theo khóa | Bảng băm |
| Danh mục sản phẩm gần như tĩnh | Sắp xếp một lần, tìm kiếm và duyệt theo khoảng giá | Mảng đã sắp xếp |
| Chỉ mục dữ liệu lớn trên SSD | Cập nhật thường xuyên, tìm kiếm và truy vấn khoảng | B+ tree |
| Hàng đợi xử lý công việc | Thêm công việc, lấy phần tử ưu tiên cao nhất | Heap |
| Luồng dữ liệu chỉ duyệt một lần | Nạp và xử lý tuần tự | Mảng hoặc vùng đệm tuần tự |

Đây chỉ là điểm xuất phát. Cần xét cả kích thước dữ liệu, phân bố khóa, tần suất cập nhật, yêu cầu thứ tự, giới hạn bộ nhớ và chi phí I/O.

## 2. Khung chi phí tổng thể

Một cách so sánh thực dụng là ước lượng tổng công việc trong một chu kỳ vận hành:

\[
T_{\text{total}} =
T_{\text{build}}
+ U \cdot T_{\text{update}}
+ Q \cdot T_{\text{query}}
+ S \cdot T_{\text{scan}}
+ T_{\text{batch}}.
\]

Đây là mô hình kế toán chi phí, không phải công thức Big-O duy nhất. Các thời gian đơn lẻ có thể khác nhau theo loại thao tác; \(T_{\text{batch}}\) biểu diễn chi phí của những đợt xử lý có thể gom hoặc tối ưu chung.

Với mỗi cấu trúc, hãy trả lời bốn câu hỏi:

1. **Xây dựng:** tạo cấu trúc từ dữ liệu thô tốn bao nhiêu? Có cần sắp xếp, cấp phát nhiều nút hoặc xây chỉ mục phụ không?
2. **Cập nhật:** thêm, sửa, xóa một phần tử tốn bao nhiêu? Có phải dịch chuyển phần tử, tái cân bằng, mở rộng bảng hoặc ghi lại trang không?
3. **Duyệt:** đọc toàn bộ phần tử theo thứ tự nào? Có tận dụng được bộ nhớ liên tục và cache không?
4. **Truy vấn hàng loạt:** nếu có hàng nghìn khóa hoặc khoảng cần hỏi, có thể sắp xếp truy vấn, quét một lượt, gom I/O hoặc tái sử dụng kết quả trung gian không?

Big-O mô tả tốc độ tăng theo kích thước đầu vào, nhưng chưa thể hiện đầy đủ chi phí cấp phát, cache miss, số lần đọc trang, độ lớn hằng số, tranh chấp khóa hay số byte phải di chuyển. Với dữ liệu nhỏ, những chi phí này có thể quyết định kết quả.

## 3. So sánh các cấu trúc phổ biến

Bảng dưới đây dùng các giả định phổ biến: vector động có truy cập theo chỉ số; bảng băm có hàm băm tốt và hệ số tải được kiểm soát; cây tìm kiếm được cân bằng; các thao tác cập nhật trên danh sách liên kết đã biết đúng nút đứng trước hoặc vị trí cần thiết theo loại danh sách. Nếu điều kiện giả định thay đổi, chi phí cũng thay đổi.

| Cấu trúc | Xây dựng từ \(N\) phần tử | Cập nhật một phần tử | Duyệt toàn bộ | Truy vấn hàng loạt phù hợp |
|---|---|---|---|---|
| Vector chưa sắp xếp | \(O(N)\) nếu thêm cuối theo amortized cost | Sửa theo chỉ số \(O(1)\); chèn/xóa giữa \(O(N)\) | \(O(N)\), locality tốt | Quét một lượt cho nhiều điều kiện; mỗi truy vấn tìm tuyến tính có thể tốn \(O(N)\) |
| Vector đã sắp xếp | \(O(N\log N)\) nếu phải sort; \(O(N)\) nếu đầu vào đã có thứ tự | Tìm vị trí \(O(\log N)\), chèn/xóa \(O(N)\) do dịch chuyển | \(O(N)\), theo thứ tự | \(Q\) truy vấn điểm độc lập \(O(Q\log N)\); truy vấn đã sắp xếp có thể xử lý bằng merge scan |
| Danh sách liên kết | \(O(N)\) nếu nối nút trong một lượt | Chèn/xóa \(O(1)\) khi đã có nút đứng trước hoặc vị trí phù hợp theo loại danh sách; tìm vị trí vẫn \(O(N)\) | \(O(N)\), locality thường kém | Thường phải quét \(O(N)\); ít lợi thế cho truy vấn theo khóa |
| Bảng băm | \(O(N)\) kỳ vọng, có thể phát sinh rehash | Tra cứu/thêm/xóa \(O(1)\) kỳ vọng | Thường \(O(N+C)\), với \(C\) là số bucket; không có thứ tự khóa | \(Q\) truy vấn bằng khóa \(O(Q)\) kỳ vọng; truy vấn khoảng không phù hợp |
| Cây tìm kiếm cân bằng | \(O(N\log N)\) nếu chèn lần lượt; có thể \(O(N)\) khi xây trực tiếp từ dữ liệu đã sắp xếp hợp lệ | \(O(\log N)\) | \(O(N)\) theo thứ tự khóa | Tìm điểm \(O(Q\log N)\); truy vấn khoảng \(O(\log N+K)\) |
| Heap nhị phân | \(O(N)\) bằng bottom-up heapify | Thêm/lấy cực trị \(O(\log N)\); sửa khóa tùy vị trí và cách theo dõi | \(O(N)\), không theo thứ tự | Lấy \(K\) phần tử ưu tiên \(O(K\log N)\); tìm khóa bất kỳ thường \(O(N)\) |
| B+ tree | Bulk-load từ dữ liệu đã sắp xếp khoảng \(O(N/B)\) trang ghi sau khi chuẩn bị dữ liệu | Khoảng \(O(\log_F N)\) I/O để tìm lá và cập nhật, chưa kể split/merge | Duyệt theo thứ tự khoảng \(O(N/B)\) I/O | Truy vấn khoảng và lô khóa có thứ tự tận dụng đường lá, khoảng \(O(\log_F N+K/B)\) I/O cho một khoảng liên tục |

Trong bảng, \(C\) là dung lượng bucket của bảng băm, \(B\) là số bản ghi mỗi trang, \(F\) là hệ số phân nhánh của B+ tree, còn \(K\) là số phần tử kết quả. Các con số I/O là mô hình xấp xỉ; bộ đệm, cache và vị trí lưu bản ghi ảnh hưởng đến số lần truy cập thiết bị thực tế. Ước lượng truy vấn khoảng của B+ tree thuận lợi nhất khi bản ghi nằm ngay trong trang lá hoặc được bố trí gần nhau theo thứ tự khóa; nếu lá chỉ lưu con trỏ đến các bản ghi phân tán, việc đọc bản ghi thật có thể phát sinh thêm I/O ngẫu nhiên.

### 3.1. Vector chưa sắp xếp

Vector phù hợp khi cần lưu dữ liệu liên tục, duyệt nhanh và cập nhật chủ yếu ở cuối. Thêm cuối có chi phí amortized \(O(1)\): đôi khi phải cấp phát vùng mới và sao chép \(N\) phần tử, nhưng chi phí đó được phân bổ trên nhiều lần thêm.

Chèn hoặc xóa giữa vector thường phải dịch chuyển phần tử phía sau, nên tốn \(O(N)\). Nếu chỉ cần tìm một khóa, vector chưa sắp xếp phải quét tuyến tính. Tuy nhiên, nếu có nhiều điều kiện cần áp dụng lên mọi bản ghi, một lượt quét có thể kiểm tra tất cả điều kiện và tránh lặp lại nhiều lượt quét riêng.

### 3.2. Vector đã sắp xếp

Sắp xếp dữ liệu ban đầu tốn \(O(N\log N)\), nhưng sau đó tìm kiếm điểm bằng binary search chỉ tốn \(O(\log N)\), và truy vấn khoảng có thể trả về \(K\) phần tử với chi phí \(O(\log N+K)\).

Điểm yếu là cập nhật giữa vector tốn \(O(N)\) do dịch chuyển phần tử. Nếu có một đợt cập nhật lớn, đôi khi hiệu quả hơn khi thu thập các thay đổi, sắp xếp chúng rồi trộn với vector cũ thành vector mới. Chi phí một lần xây lại có thể thấp hơn tổng chi phí của hàng nghìn lần chèn riêng lẻ.

### 3.3. Danh sách liên kết

Danh sách liên kết cho phép nối hoặc tháo nút nhanh khi đã có con trỏ tới đúng vị trí. Nhưng tìm nút theo khóa vẫn phải duyệt từ đầu, và mỗi nút có thêm chi phí lưu con trỏ. Các nút thường nằm ở nhiều vùng bộ nhớ khác nhau, nên duyệt có thể gây nhiều cache miss.

Không nên chọn danh sách liên kết chỉ vì thao tác chèn/xóa là \(O(1)\). Nếu ứng dụng thường xuyên phải tìm vị trí trước khi chèn, chi phí tìm kiếm \(O(N)\) có thể lấn át lợi ích của thao tác cập nhật.

### 3.4. Bảng băm

Bảng băm phù hợp khi truy vấn chủ yếu là tìm chính xác theo khóa. Chi phí tra cứu, thêm và xóa thường là \(O(1)\) kỳ vọng, nhưng có thể xấu đi khi hàm băm kém, khóa đối kháng hoặc bảng có hệ số tải quá cao. Rehash làm một lần cập nhật riêng lẻ có thể tốn \(O(N)\), dù chi phí thêm thường được phân bổ theo amortized analysis.

Bảng băm không giữ thứ tự khóa. Muốn lấy tất cả khóa trong một khoảng, thường phải duyệt toàn bộ bảng hoặc duy trì thêm một cấu trúc có thứ tự. Nếu ứng dụng cần cả truy vấn bằng khóa và truy vấn khoảng, hãy tính chi phí và bộ nhớ của việc duy trì hai chỉ mục.

### 3.5. Cây tìm kiếm cân bằng

Cây tìm kiếm cân bằng duy trì thứ tự khóa và giới hạn chiều cao \(O(\log N)\). Nó hỗ trợ tìm điểm, chèn, xóa và truy vấn khoảng. Duyệt inorder trả về khóa theo thứ tự trong \(O(N)\).

Xây cây bằng cách chèn lần lượt \(N\) phần tử thường tốn \(O(N\log N)\). Nếu dữ liệu đã sắp xếp, có thể xây cây cân bằng trực tiếp bằng cách chọn phần tử giữa làm gốc rồi đệ quy trên hai nửa, đạt \(O(N)\). Cách xây trực tiếp phải tạo đúng cấu trúc cân bằng và không được đơn giản chèn theo thứ tự tăng dần vào một cây nhị phân tìm kiếm không tự cân bằng.

### 3.6. Heap

Heap tối ưu cho việc liên tục lấy phần tử nhỏ nhất hoặc lớn nhất. Xây heap từ một mảng bằng bottom-up heapify tốn \(O(N)\), tốt hơn \(O(N\log N)\) nếu chèn từng phần tử. Tuy nhiên, heap không hỗ trợ tìm một khóa tùy ý hiệu quả và duyệt mảng heap không trả về thứ tự đã sắp xếp.

Nếu cần lấy toàn bộ phần tử theo thứ tự, có thể lặp pop với tổng chi phí \(O(N\log N)\), hoặc dùng heapsort. Nếu chỉ cần top \(K\), heap thường là lựa chọn tự nhiên.

## 4. Xây dựng một lần hay cập nhật liên tục?

Chi phí xây dựng cần được tính cùng tần suất cập nhật. Có hai tình huống điển hình:

**Dữ liệu tĩnh hoặc gần tĩnh.** Dữ liệu được nạp theo lô, sau đó phục vụ nhiều truy vấn đọc. Ta có thể trả chi phí sort hoặc bulk-build một lần để giảm chi phí mỗi truy vấn. Ví dụ, danh mục sản phẩm thay đổi mỗi đêm có thể được sắp xếp và dựng chỉ mục trước khi công bố phiên bản mới.

**Dữ liệu thay đổi liên tục.** Các thao tác thêm, xóa và sửa diễn ra xen kẽ với truy vấn. Ta cần cấu trúc hỗ trợ cập nhật trực tuyến, chẳng hạn bảng băm cho tra cứu điểm hoặc cây cân bằng cho cả thứ tự và truy vấn khoảng.

Một quy tắc hữu ích là so sánh chi phí cập nhật riêng lẻ với chi phí gom lô:

\[
T_{\text{individual}} = U \cdot T_{\text{update}}
\]

và

\[
T_{\text{rebuild}} =
T_{\text{collect}} + T_{\text{sort/build}} + T_{\text{publish}}.
\]

Nếu cập nhật có thể trì hoãn và gom lại, chọn cách có tổng chi phí nhỏ hơn mà vẫn đáp ứng yêu cầu độ trễ và tính nhất quán. Không thể dùng xây lại theo lô nếu ứng dụng cần mọi thay đổi có hiệu lực ngay lập tức.

### 4.1. Ví dụ: cập nhật vector đã sắp xếp

Giả sử vector có \(N\) khóa và cần chèn \(U\) khóa mới. Chèn từng khóa bằng binary search để tìm vị trí vẫn phải dịch chuyển phần tử:

\[
O(U\log N + UN)
\]

trong trường hợp xấu nếu mỗi lần chèn làm dịch chuyển một đoạn dài.

Nếu có thể gom các khóa mới, ta sắp xếp lô mới rồi trộn hai dãy đã sắp xếp:

\[
O(U\log U + N + U).
\]

Với \(U\) đủ lớn, một lần trộn tuần tự thường tốt hơn nhiều lần dịch chuyển. Nếu \(U\) rất nhỏ và cần cập nhật ngay, chèn riêng có thể vẫn phù hợp.

## 5. Duyệt toàn bộ: locality và thứ tự truy cập

Hai cấu trúc đều có thể duyệt \(N\) phần tử trong \(O(N)\), nhưng thời gian thực tế có thể khác đáng kể.

- **Vector:** phần tử liên tiếp trong bộ nhớ; CPU thường đọc trước và tận dụng cache line hiệu quả.
- **Danh sách liên kết:** phải theo con trỏ từ nút này sang nút khác; các nút có thể phân tán, gây cache miss và khó vector hóa.
- **Bảng băm:** duyệt bucket và các vùng chứa phần tử; thứ tự không ổn định, có thể phải đi qua cả bucket rỗng.
- **Cây:** duyệt theo con trỏ; inorder có thể trả kết quả theo thứ tự, nhưng cấu trúc nút phân tán có thể kém locality hơn vector.
- **Heap:** mảng heap có locality tốt, nhưng thứ tự duyệt chỉ bảo đảm quan hệ cha-con chứ không phải thứ tự toàn phần.

Nếu thao tác chủ đạo là quét toàn bộ, hãy quan tâm đến số byte đọc, số lần cấp phát, cache miss và cách bố trí bộ nhớ, bên cạnh \(O(N)\). Một vector có thể thắng danh sách liên kết dù cả hai đều duyệt tuyến tính, vì vector tận dụng bộ nhớ liên tục.

## 6. Truy vấn hàng loạt: gom công việc để giảm chi phí

Một nghìn truy vấn không nhất thiết phải được thực hiện như một nghìn truy vấn độc lập. Nếu biết trước toàn bộ truy vấn, có thể sắp xếp hoặc nhóm chúng để chia sẻ công việc.

### 6.1. Nhiều truy vấn điểm trên dữ liệu đã sắp xếp

Giả sử dữ liệu \(A\) đã sắp xếp và có \(Q\) khóa truy vấn. Cách đơn giản là chạy binary search cho từng khóa, tốn:

\[
O(Q\log N).
\]

Nếu có thể sắp xếp bản sao danh sách truy vấn, ta có thể dùng hai con trỏ:

1. Sắp xếp các truy vấn theo khóa, đồng thời giữ chỉ số gốc để trả kết quả đúng thứ tự đầu vào.
2. Duyệt dữ liệu và danh sách truy vấn đã sắp xếp từ nhỏ đến lớn.
3. Khi khóa dữ liệu nhỏ hơn khóa truy vấn, tiến con trỏ dữ liệu; khi bằng nhau, ghi nhận kết quả; khi lớn hơn, chuyển sang truy vấn kế tiếp.

Chi phí là:

\[
O(Q\log Q + N + Q).
\]

Khi \(Q\) lớn, dữ liệu có thể được quét một lần thay vì nhảy đến nhiều vị trí bằng binary search. Nếu danh sách truy vấn đã được sắp xếp sẵn, phần sắp xếp \(O(Q\log Q)\) biến mất.

### 6.2. Nhiều truy vấn khoảng

Với dữ liệu đã sắp xếp, một truy vấn khoảng \([L,R]\) có thể tìm biên trái và phải bằng hai lần binary search, rồi đọc \(K\) kết quả:

\[
O(\log N + K).
\]

Nếu có nhiều khoảng không chồng lấn và đã sắp xếp theo \(L\), có thể quét dữ liệu cùng danh sách khoảng bằng hai con trỏ. Khi đó, phần dữ liệu đi qua chỉ được xét một lần. Với các khoảng chồng lấn, cần xác định có cho phép một phần tử xuất hiện trong nhiều kết quả hay không; việc tránh đọc lặp có thể cần bộ đệm hoặc một cách biểu diễn kết quả khác.

### 6.3. Nhiều truy vấn bằng khóa trên bảng băm

Với \(Q\) khóa độc lập, bảng băm thường có chi phí kỳ vọng \(O(Q)\). Nếu mỗi truy vấn cần tra cứu một khóa, đây có thể là cách tốt hơn quét toàn bộ dữ liệu. Nhưng nếu truy vấn cần tổng hợp theo nhiều điều kiện hoặc kiểm tra mọi bản ghi, một lượt quét bảng có thể rẻ hơn việc lặp lại nhiều thao tác tra cứu và xử lý trùng lặp.

### 6.4. Truy vấn tổng hợp theo lô

Giả sử cần đếm số đơn hàng theo mã khách hàng. Có thể:

- Duyệt một lần và cập nhật bảng băm bộ đếm: kỳ vọng \(O(N)\).
- Sắp xếp đơn hàng theo mã khách hàng rồi quét các nhóm liên tiếp: \(O(N\log N)\) để sort, sau đó \(O(N)\) để nhóm.
- Nếu dữ liệu đã nằm trong B+ tree theo mã khách hàng, duyệt các lá theo thứ tự có thể hỗ trợ tổng hợp tuần tự.

Lựa chọn phụ thuộc việc dữ liệu đã có thứ tự hay chưa, cần giữ thứ tự kết quả hay không, và cấu trúc hiện tại có được tái sử dụng cho nhiều lần tổng hợp không.

## 7. Ví dụ lựa chọn theo workload

Giả sử một dịch vụ lưu \(N=2\,000\,000\) hồ sơ. Trong một ngày, hệ thống:

- Nạp lại toàn bộ dữ liệu một lần vào đầu ngày.
- Thực hiện \(Q=1\,500\,000\) truy vấn bằng mã hồ sơ.
- Thực hiện \(R=30\,000\) truy vấn khoảng theo ngày tạo.
- Có \(U=2\,000\) cập nhật nhỏ.
- Cuối ngày cần xuất toàn bộ hồ sơ theo ngày tạo.

Một bảng băm đơn thuần có thể xử lý truy vấn bằng mã hồ sơ nhanh theo kỳ vọng, nhưng không hỗ trợ truy vấn khoảng theo ngày và xuất theo thứ tự. Một vector đã sắp xếp theo ngày hỗ trợ khoảng và xuất tuần tự tốt, nhưng cập nhật chèn/xóa riêng lẻ có thể tốn \(O(N)\). Cây cân bằng hoặc B+ tree theo ngày hỗ trợ cả cập nhật và truy vấn khoảng; một bảng băm phụ theo mã hồ sơ có thể bổ sung tra cứu điểm.

Nếu dữ liệu nằm trong RAM và cần giữ hai kiểu truy vấn, có thể duy trì hai chỉ mục: bảng băm theo mã và cây theo ngày. Chi phí là bộ nhớ tăng và mỗi lần cập nhật phải sửa cả hai chỉ mục trong cùng một thao tác logic. Nếu dữ liệu lớn hơn RAM, B+ tree thường phù hợp hơn cho chỉ mục theo thứ tự trên lưu trữ ngoài bộ nhớ.

Nếu hồ sơ hầu như không thay đổi trong ngày, một lựa chọn khác là xây hai chỉ mục từ lô dữ liệu đầu ngày, ghi nhận cập nhật mới vào một vùng nhỏ riêng, rồi hợp nhất định kỳ. Cách này giảm chi phí cập nhật trên chỉ mục lớn nhưng làm phức tạp việc đọc nhất quán giữa dữ liệu chính và vùng thay đổi.

Ví dụ cho thấy không phải lúc nào cũng có một cấu trúc duy nhất tối ưu. Một ứng dụng có thể dùng một cấu trúc chính và các chỉ mục phụ, miễn là tính cả chi phí cập nhật đồng bộ, bộ nhớ và xây dựng lại.

## 8. Bộ nhớ và chi phí ẩn

Ngoài Big-O thời gian, hãy so sánh dung lượng và chi phí vận hành:

- **Vector:** ít metadata, phần tử liên tục; có thể có dung lượng dự phòng do capacity lớn hơn size.
- **Danh sách liên kết:** mỗi nút cần một hoặc nhiều con trỏ; cấp phát từng nút làm tăng overhead và phân mảnh.
- **Bảng băm:** cần bucket dư để giữ hệ số tải hợp lý; rehash tạm thời có thể cần thêm bộ nhớ cho bảng mới.
- **Cây cân bằng:** mỗi nút có con trỏ con, thông tin cân bằng hoặc màu; cấp phát nút làm tăng overhead.
- **Heap:** thường lưu trong vector, ít metadata và có locality tốt.
- **B+ tree:** cần trang nút, khóa phân cách, con trỏ và có thể có vùng trống để hỗ trợ cập nhật mà không split quá thường xuyên.

Với dữ liệu lớn, số byte trên mỗi phần tử có thể quyết định cấu trúc nào vừa RAM. Nếu cấu trúc vừa RAM, truy vấn có thể tránh I/O ngoài bộ nhớ; nếu vượt RAM, chi phí đọc trang và locality trở nên quan trọng hơn.

## 9. Những sai lầm khi so sánh

1. **Chỉ so sánh một thao tác.** Tra cứu \(O(1)\) kỳ vọng không đủ để chọn bảng băm nếu workload chủ yếu là duyệt theo thứ tự hoặc truy vấn khoảng.
2. **Bỏ qua chi phí xây dựng.** Một cây cân bằng có truy vấn tốt nhưng phải xây lại liên tục có thể đắt hơn vector hoặc bảng băm.
3. **Bỏ qua cập nhật hàng loạt.** \(U\) lần chèn riêng lẻ có thể đắt hơn một lần sắp xếp và trộn lô cập nhật.
4. **Đồng nhất \(O(N)\) với thời gian như nhau.** Duyệt vector thường tận dụng cache tốt hơn duyệt danh sách liên kết có nút phân tán.
5. **Bỏ qua đầu ra.** Nếu truy vấn phải trả \(K\) phần tử, ít nhất cần \(O(K)\) công việc để tạo hoặc chuyển kết quả.
6. **Dùng trung bình mà không nêu giả định.** Chi phí kỳ vọng của bảng băm phụ thuộc hàm băm, phân bố khóa và hệ số tải; trường hợp xấu có thể khác nhiều.
7. **Không tính bộ nhớ của chỉ mục phụ.** Duy trì cả bảng băm và cây có thể tăng tốc truy vấn nhưng làm tăng bộ nhớ và chi phí cập nhật.
8. **Không đo workload đại diện.** Dữ liệu thật, phân bố truy vấn, cache và kích thước bản ghi có thể làm kết quả khác với dự đoán lý thuyết.

## 10. Quy trình ra quyết định

Khi chọn cấu trúc cho một bài toán, hãy thực hiện lần lượt:

1. Viết các thao tác cần hỗ trợ và bất biến phải duy trì.
2. Ước lượng \(N\), số cập nhật \(U\), số truy vấn \(Q\), số lượt duyệt \(S\), và lượng kết quả \(K\).
3. Xác định truy vấn cần thứ tự khóa, tìm chính xác, tìm khoảng, top-\(K\), hay tổng hợp toàn bộ.
4. Tính chi phí xây dựng một lần và chi phí cập nhật trong suốt vòng đời dữ liệu.
5. Xem xét có thể gom cập nhật hoặc truy vấn thành lô để quét/sắp xếp/trộn một lần hay không.
6. Ước lượng bộ nhớ, locality, cấp phát, cache miss và I/O.
7. Chọn cấu trúc đơn giản đáp ứng yêu cầu; chỉ thêm chỉ mục phụ khi lợi ích truy vấn lớn hơn chi phí bộ nhớ và cập nhật.
8. Đo trên workload đại diện, ghi nhận cả thời gian, bộ nhớ, thông lượng và độ trễ ở phân vị cao.

Một mô hình điểm đơn giản có thể gán trọng số cho các nhóm thao tác:

\[
C =
w_b C_{\text{build}}
+ w_u C_{\text{update}}
+ w_s C_{\text{scan}}
+ w_q C_{\text{query}}
+ w_m C_{\text{memory}},
\]

trong đó \(w_b,w_u,w_s,w_q,w_m\) biểu diễn tầm quan trọng của từng loại chi phí trong ứng dụng. Đây không phải công thức thay thế benchmark; nó giúp làm rõ vì sao một cấu trúc được chọn. Trọng số phải xuất phát từ yêu cầu sản phẩm, tần suất thao tác và giới hạn tài nguyên.

## 11. Ghi nhớ

Chi phí xây dựng, cập nhật, duyệt và truy vấn hàng loạt phải được đánh giá cùng nhau. Vector phù hợp với dữ liệu liên tục, duyệt nhanh và cập nhật cuối; vector đã sắp xếp phù hợp với tìm kiếm và truy vấn khoảng khi cập nhật ít; bảng băm phù hợp với tra cứu bằng khóa; cây cân bằng giữ thứ tự cùng khả năng cập nhật; heap tối ưu cho lấy phần tử ưu tiên; B+ tree phù hợp với dữ liệu lớn cần truy vấn theo thứ tự và theo khoảng.

Khi biết trước nhiều truy vấn hoặc cập nhật, hãy tìm cách gom chúng: sắp xếp truy vấn rồi merge scan, trộn lô cập nhật vào vector đã sắp xếp, hoặc bulk-load chỉ mục. Cách xử lý theo lô có thể giảm lặp lại công việc và tận dụng locality tốt hơn.

Không có cấu trúc dữ liệu tốt nhất cho mọi workload. Hãy bắt đầu từ bất biến và thao tác thực tế, tính tổng chi phí trong suốt vòng đời dữ liệu, xét cả bộ nhớ và locality, rồi đo trên dữ liệu đại diện trước khi chốt thiết kế.
