# Phân biệt cấu trúc dữ liệu gọn với chỉ nén toàn bộ dữ liệu thành một khối

Nén dữ liệu và thiết kế cấu trúc dữ liệu gọn đều nhằm giảm bộ nhớ, nhưng chúng giải quyết hai bài toán khác nhau. Nén toàn bộ dữ liệu thành một khối thường tối ưu dung lượng lưu trữ hoặc truyền tải; để truy vấn, chương trình có thể phải giải nén một phần lớn hoặc toàn bộ khối. Một **cấu trúc dữ liệu gọn (compact data structure)** được thiết kế để lưu ít bit hơn cách biểu diễn trực tiếp mà vẫn hỗ trợ các thao tác cần thiết như truy cập, tìm kiếm, đếm, duyệt hoặc truy vấn theo khoảng.

Điểm phân biệt nằm ở khả năng thao tác trên biểu diễn đã nén. Một tệp nén có thể rất nhỏ nhưng không thuận tiện cho truy cập ngẫu nhiên. Ngược lại, một cấu trúc dữ liệu gọn có thể dùng thêm chỉ mục, mẫu kiểm tra hoặc metadata để định vị và trả lời truy vấn mà không phải giải nén toàn bộ dữ liệu. Những phần phụ này làm tăng bộ nhớ, nhưng đổi lại cấu trúc vẫn hoạt động như một cấu trúc dữ liệu.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Hiểu sự khác biệt giữa khối dữ liệu nén và cấu trúc gọn giúp chọn đúng cách lưu khi ứng dụng cần cả tiết kiệm RAM lẫn truy vấn hiệu quả.

## 1. Hai mục tiêu khác nhau

### 1.1. Nén một khối dữ liệu

Một bộ nén tổng quát nhận chuỗi byte, mã hóa nó thành một chuỗi byte ngắn hơn nếu dữ liệu có thể nén, rồi giải mã để khôi phục chuỗi ban đầu. Ví dụ, một mảng số nguyên có thể được tuần tự hóa thành byte rồi nén thành một khối.

Quy trình thường là:

~~~text
Mảng / cấu trúc ban đầu
        |
        v
Tuần tự hóa thành byte
        |
        v
Nén thành một khối
        |
        v
Lưu trữ hoặc truyền tải
~~~

Khi cần đọc, chương trình giải nén khối để khôi phục byte rồi mới dựng lại cấu trúc. Nếu định dạng chỉ cung cấp một luồng nén liên tục và không có chỉ mục định vị, muốn đọc phần tử ở giữa có thể phải giải nén từ đầu tới vị trí đó hoặc giải nén toàn bộ.

Nén khối phù hợp khi thao tác chủ yếu là:

- Lưu trữ lâu dài hoặc truyền dữ liệu.
- Đọc tuần tự toàn bộ nội dung.
- Tạo bản sao lưu, gói dữ liệu hoặc snapshot.
- Chấp nhận giải nén trước khi truy vấn.

### 1.2. Cấu trúc dữ liệu gọn

Cấu trúc gọn mã hóa dữ liệu theo cách có chủ đích để vẫn hỗ trợ các thao tác truy vấn. Nó có thể dùng bit packing, bitmap, delta, trie, bảng phụ, checkpoint hoặc các cấu trúc hỗ trợ khác.

Mô hình khái quát:

~~~text
Dữ liệu logic
    |
    v
Biểu diễn gọn + chỉ mục / metadata
    |
    +----> get / find / rank / select
    |
    +----> range query / iteration
    |
    +----> update (nếu cấu trúc hỗ trợ)
~~~

Không nhất thiết mọi cấu trúc gọn đều hỗ trợ mọi loại cập nhật. Có cấu trúc được tối ưu cho truy vấn tĩnh, có cấu trúc hỗ trợ cập nhật cục bộ, và có cấu trúc cần xây dựng lại khi dữ liệu thay đổi. Điều quan trọng là các thao tác được hỗ trợ phải được xác định rõ cùng chi phí của chúng.

## 2. So sánh trực tiếp

| Tiêu chí | Một khối nén tổng quát | Cấu trúc dữ liệu gọn |
|---|---|---|
| Mục tiêu chính | Giảm dung lượng byte | Giảm bộ nhớ nhưng giữ khả năng thao tác |
| Đơn vị truy cập | Thường là luồng hoặc khối nén | Phần tử, nút, block hoặc vùng logic |
| Truy cập ngẫu nhiên | Có thể cần giải nén từ đầu hoặc giải nén nhiều dữ liệu | Có thể định vị bằng chỉ mục hoặc cấu trúc hỗ trợ |
| Tìm kiếm | Thường giải nén rồi tìm, trừ khi có chỉ mục riêng | Có thể tìm trực tiếp trên biểu diễn gọn |
| Cập nhật | Có thể phải giải nén và nén lại khối lớn | Có thể cập nhật một vùng hoặc tạo đường dẫn mới |
| Metadata | Thường ít nếu chỉ là một luồng | Có thể cần chỉ mục, checkpoint và redundancy |
| Duyệt tuần tự | Thường rất tốt | Phụ thuộc cách giải mã và tổ chức block |
| Tỷ lệ nén | Có thể rất cao | Có thể dùng thêm bit để tăng tốc truy vấn |

Một định dạng nén có block index, checkpoint và khả năng seek đã tiến gần hơn tới một cấu trúc có thể truy cập. Ranh giới không phải lúc nào cũng tuyệt đối: một hệ thống có thể kết hợp nén khối với cấu trúc chỉ mục bên ngoài để đạt cả dung lượng nhỏ lẫn truy vấn có định vị.

## 3. Ví dụ: đọc phần tử thứ i trong một mảng

Giả sử có một mảng một tỷ số nguyên. Ta muốn lưu gọn và thường xuyên đọc phần tử tại chỉ số i.

### 3.1. Nén toàn bộ mảng thành một khối

Chương trình tuần tự hóa toàn bộ mảng rồi nén thành một luồng duy nhất. Khi cần phần tử i, nếu bộ nén không hỗ trợ truy cập ngẫu nhiên và không có chỉ mục:

1. Giải nén dữ liệu.
2. Dựng lại mảng hoặc vùng byte tương ứng.
3. Đọc phần tử tại i.

Nếu phải giải nén toàn bộ, chi phí giải nén là O(N) theo kích thước dữ liệu N; sau đó đọc chỉ số có thể là O(1). Nếu nhiều truy vấn được thực hiện, giải nén một lần rồi giữ mảng trong RAM có thể hợp lý, nhưng lúc đó ứng dụng phải trả chi phí bộ nhớ của mảng đã giải nén.

### 3.2. Nén theo block có chỉ mục

Chia mảng thành các block có kích thước cố định b phần tử. Mỗi block được nén độc lập; một chỉ mục lưu offset byte của từng block:

~~~text
index[0] -> vị trí block 0
index[1] -> vị trí block 1
index[2] -> vị trí block 2
...
~~~

Để đọc phần tử i:

~~~text
block_id = i // b
offset_in_block = i % b
compressed_block = read_block(index[block_id])
values = decompress(compressed_block)
return values[offset_in_block]
~~~

Chương trình chỉ cần đọc và giải nén một block thay vì toàn bộ mảng. Nếu block có b phần tử, chi phí giải nén tỷ lệ với kích thước block; chỉ mục có khoảng ceil(N / b) mục. Block nhỏ giúp truy cập ngẫu nhiên nhanh hơn nhưng tăng metadata và có thể giảm tỷ lệ nén. Block lớn thường nén tốt hơn nhưng mỗi truy vấn phải giải nén nhiều dữ liệu hơn.

Đây là thiết kế trung gian hữu ích: dữ liệu vẫn được nén theo khối, nhưng chỉ mục làm cho việc định vị có thể dự đoán được.

### 3.3. Bit-packed array

Nếu mỗi phần tử nằm trong miền 0 đến 15, mỗi phần tử chỉ cần 4 bit. Ta có thể lưu hai phần tử trong một byte:

~~~text
values:  3, 12, 7, 1
bits:    0011 1100 0111 0001
bytes:   00111100 01110001
~~~

Phần tử i được định vị trực tiếp bằng phép tính bit và byte. Với độ rộng cố định k bit:

~~~text
bit_position = i * k
byte_index = bit_position // 8
bit_offset = bit_position % 8
~~~

Nếu phần tử không vượt qua ranh giới từ máy hoặc byte, thao tác có thể rất nhanh; nếu nó trải qua hai byte hoặc nhiều từ, cần ghép các phần bit liên quan. Đây là biểu diễn gọn có truy cập theo chỉ số mà không phải giải nén toàn bộ mảng.

## 4. Ví dụ: đồ thị lưu bằng CSR và dữ liệu nén

Đồ thị có hướng với n đỉnh và m cạnh thường được lưu bằng danh sách kề. Cách đơn giản tạo một đối tượng danh sách cho mỗi đỉnh; mỗi cạnh được lưu trong một phần tử hoặc nút. Cách này thuận tiện cập nhật nhưng có thể tốn nhiều metadata và con trỏ.

**Compressed Sparse Row (CSR)** lưu đồ thị bằng hai mảng:

- offsets có n + 1 phần tử, xác định đoạn hàng xóm của từng đỉnh.
- neighbors chứa m đích cạnh nối tiếp nhau.

Để lấy hàng xóm của đỉnh v:

~~~text
start = offsets[v]
end = offsets[v + 1]
neighbors_of_v = neighbors[start ... end)
degree(v) = end - start
~~~

CSR là một biểu diễn gọn có cấu trúc: nó loại bỏ nhiều đối tượng danh sách và con trỏ, nhưng vẫn hỗ trợ truy cập hàng xóm trực tiếp. Nếu các đỉnh kề được sắp xếp, có thể tìm một cạnh từ v tới u bằng tìm kiếm nhị phân trong đoạn của v, với chi phí O(log degree(v)).

Nếu cần giảm dung lượng hơn nữa, dãy neighbors của mỗi đỉnh có thể được mã hóa bằng delta hoặc mã biến độ dài. Khi đó cần cân nhắc truy cập ngẫu nhiên trong danh sách kề: giải mã tuần tự cả hàng xóm của một đỉnh có thể tốn O(degree(v)); checkpoint trong đoạn giúp nhảy tới một vùng gần vị trí cần đọc.

Một khối nén duy nhất chứa toàn bộ danh sách kề có thể có tỷ lệ nén tốt, nhưng nếu không có chỉ mục theo đỉnh, truy vấn hàng xóm của một đỉnh có thể buộc giải mã nhiều dữ liệu không liên quan. CSR và các biến thể nén theo block giữ lại ranh giới logic của từng đỉnh.

## 5. Cấu trúc hỗ trợ truy vấn trực tiếp trên dữ liệu gọn

### 5.1. Bitmap có rank và select

Bitmap lưu một bit cho mỗi vị trí. Bản thân bitmap đã hỗ trợ kiểm tra một vị trí nhanh, nhưng nếu cần đếm số bit 1 trước vị trí i hoặc tìm vị trí của bit 1 thứ k, ta cần thêm thao tác:

- rank1(i): số bit 1 trong đoạn từ đầu đến i theo quy ước chỉ số đã chọn.
- select1(k): vị trí chứa bit 1 thứ k.

Một bitmap đơn giản có thể tính rank bằng cách quét từ đầu, tốn O(U) trong trường hợp xấu. Cấu trúc hỗ trợ rank/select lưu thêm tổng theo block, mẫu hoặc chỉ mục để định vị nhanh. Metadata làm tăng bộ nhớ, nhưng cho phép truy vấn trực tiếp mà không giải mã toàn bộ bitmap.

### 5.2. Wavelet tree

Wavelet tree biểu diễn một dãy ký hiệu trong bảng chữ cái có kích thước sigma bằng các bitmap ở nhiều tầng. Nó hỗ trợ các truy vấn như access, rank, select, đếm số ký hiệu trong một khoảng và tìm quantile mà không cần dựng lại toàn bộ dãy ban đầu.

Với một dãy n phần tử và bảng chữ cái sigma, biểu diễn cơ bản dùng khoảng n log2(sigma) bit cho các bitmap ở các tầng, cộng phần hỗ trợ truy vấn. Các thao tác thường đi qua O(log sigma) tầng. Đây là ví dụ điển hình của cấu trúc dữ liệu nén/gọn có khả năng trả lời truy vấn trên biểu diễn đã mã hóa.

### 5.3. Danh sách số nguyên tăng dần

Một dãy ID đã sắp xếp có thể dùng delta encoding hoặc Elias-Fano. Chỉ lưu các khoảng cách liên tiếp giúp giảm số bit, nhưng nếu muốn đọc phần tử thứ i hoặc tìm vị trí theo giá trị, cấu trúc cần hỗ trợ select, predecessor hoặc chỉ mục. Elias-Fano được thiết kế để cân bằng giữa dung lượng gọn và một số truy vấn trên dãy tăng dần.

Các ví dụ này cho thấy nén có cấu trúc: cách mã hóa được lựa chọn cùng với các phép truy vấn cần hỗ trợ.

## 6. Định vị, giải mã và truy vấn là ba bước riêng

Khi một dữ liệu được nén theo block, truy vấn thường gồm ba công đoạn:

1. **Định vị:** tìm block hoặc vùng chứa dữ liệu cần thiết.
2. **Giải mã:** khôi phục dữ liệu trong block hoặc giải mã các bit cần thiết.
3. **Truy vấn:** thực hiện phép tìm, đếm, so sánh hoặc cập nhật trên dữ liệu đã định vị.

Có thể mô hình hóa chi phí:

~~~text
T_query = T_locate + T_decode + T_operation
~~~

Với một luồng nén không có chỉ mục, T_locate có thể buộc phải đọc từ đầu; T_decode có thể tỷ lệ với toàn bộ dữ liệu. Với block index, T_locate có thể là O(1) nếu tính được block trực tiếp hoặc O(log q) nếu tìm trong q block bằng tìm kiếm nhị phân; T_decode chỉ liên quan block được chọn. Với succinct structure, định vị và truy vấn có thể đi trực tiếp qua bitmap, trie hoặc metadata.

Không nên chỉ so sánh kích thước file nén. Cần đo cả thời gian định vị, lượng byte phải đọc, số byte giải mã và số thao tác cần để trả lời truy vấn.

## 7. Cập nhật: khối nén và cấu trúc gọn khác nhau thế nào?

### 7.1. Cập nhật trong một khối nén

Nếu một luồng nén được tạo như một khối duy nhất, thay một phần tử có thể yêu cầu:

1. Giải nén toàn bộ khối.
2. Thay đổi phần tử.
3. Nén lại toàn bộ dữ liệu.

Chi phí có thể là O(N) theo kích thước dữ liệu. Một số định dạng có hỗ trợ cập nhật cục bộ hoặc khối độc lập, nhưng đó là tính năng bổ sung của định dạng và cách tổ chức lưu trữ.

### 7.2. Cập nhật trong cấu trúc gọn

Một cấu trúc gọn có thể hỗ trợ:

- Sửa trực tiếp một trường bit nếu biểu diễn cho phép.
- Giải mã và mã hóa lại đúng một block.
- Cập nhật chỉ mục hoặc metadata liên quan.
- Dùng path copying để tạo phiên bản mới mà không sửa vùng đang được chia sẻ.

Tuy nhiên, không phải cấu trúc gọn nào cũng hỗ trợ cập nhật hiệu quả. Wavelet tree tĩnh hoặc một mã hóa entropy toàn cục có thể cần xây dựng lại khi dữ liệu thay đổi. Khi chọn cấu trúc, phải kiểm tra rõ các thao tác cập nhật được hỗ trợ và chi phí worst-case hoặc amortized.

### 7.3. Block size là một tham số thiết kế

Giả sử có N byte dữ liệu và block kích thước b byte. Số block gần:

~~~text
q = ceil(N / b)
~~~

Nếu mỗi offset dùng s byte, chỉ mục cơ bản cần khoảng q × s byte. Block càng nhỏ, chỉ mục càng lớn và dữ liệu có thể nén kém hơn do mỗi block có ít ngữ cảnh. Block càng lớn, số mục chỉ mục giảm và tỷ lệ nén có thể tốt hơn, nhưng mỗi truy vấn ngẫu nhiên có thể phải đọc/giải mã nhiều byte hơn.

Chọn b bằng cách đo workload: tỷ lệ đọc tuần tự, truy vấn ngẫu nhiên, kích thước bản ghi và ngân sách bộ nhớ.

## 8. Tổ chức chỉ mục và checkpoint

Chỉ mục là phần tạo nên khả năng định vị của nhiều cấu trúc gọn. Một số kiểu thường gặp:

- **Offset table:** lưu byte offset của từng block hoặc từng nhóm phần tử.
- **Checkpoint:** lưu trạng thái giải mã tại một số vị trí; khi cần đọc ở giữa, bắt đầu từ checkpoint gần nhất.
- **Prefix sum:** lưu tổng kích thước hoặc số phần tử trước mỗi block để định vị theo chỉ số logic.
- **Rank directory:** lưu tổng số bit bật ở các block trước để tính rank nhanh.
- **Dictionary:** ánh xạ mã ngắn sang giá trị gốc khi dữ liệu có nhiều giá trị lặp.
- **Tree index:** định vị vùng dữ liệu bằng cây B-tree, trie hoặc cây phân cấp.

Metadata không phải phần thừa vô ích. Nó là chi phí có chủ đích để đổi lấy thao tác nhanh. Cấu trúc gọn tốt cần kiểm soát lượng metadata sao cho tổng bộ nhớ vẫn thấp hơn hoặc có lợi hơn cách biểu diễn trực tiếp.

## 9. Đánh giá theo workload

Không có một biểu diễn tối ưu cho mọi kiểu truy cập. Hãy mô tả workload trước khi chọn:

| Workload | Nén toàn bộ thành một khối | Cấu trúc gọn có chỉ mục |
|---|---|---|
| Đọc toàn bộ tuần tự | Thường rất phù hợp | Cũng phù hợp nếu giải mã tuần tự hiệu quả |
| Đọc ngẫu nhiên một phần tử | Có thể rất tốn nếu phải giải nén từ đầu | Có thể định vị block hoặc phần tử |
| Đếm hoặc truy vấn theo khoảng | Thường phải giải nén rồi quét | Có thể dùng rank, prefix sum hoặc index |
| Tìm một khóa | Thường cần giải nén hoặc chỉ mục riêng | Có thể tìm trên biểu diễn gọn |
| Cập nhật một vị trí | Có thể phải nén lại khối lớn | Có thể sửa block hoặc path-copy nếu hỗ trợ |
| Truyền tải snapshot | Thường có lợi thế tỷ lệ nén | Metadata và chỉ mục có thể làm tăng kích thước |

Ví dụ, nếu ứng dụng chỉ tạo snapshot mỗi ngày và khôi phục toàn bộ khi cần, nén khối tổng quát thường đơn giản. Nếu ứng dụng liên tục hỏi hàng xóm của một đỉnh, số bit 1 trước vị trí i, hoặc phần tử thứ k trong một dãy ID, cần cấu trúc có định vị và thao tác tương ứng.

## 10. Chọn giữa ba phương án

### Phương án A: nén một khối

Chọn khi dữ liệu chủ yếu được lưu, truyền hoặc đọc tuần tự; ít truy vấn ngẫu nhiên; có thể giải nén toàn bộ khi cần. Ưu tiên tỷ lệ nén và tính đơn giản.

### Phương án B: nén theo block và có chỉ mục

Chọn khi muốn giữ định dạng nén nhưng cần seek hoặc đọc một phần dữ liệu. Cần chọn block size, offset table và checkpoint. Chi phí truy vấn phụ thuộc lượng dữ liệu phải giải mã trong block.

### Phương án C: cấu trúc dữ liệu gọn

Chọn khi ứng dụng có các thao tác cụ thể cần chạy trực tiếp trên dữ liệu đã mã hóa, chẳng hạn rank/select, access, predecessor, range count hoặc duyệt đồ thị. Cấu trúc có thể dùng thêm metadata hoặc redundancy để bảo đảm các thao tác đó nhanh.

Ba phương án có thể kết hợp. Ví dụ, một cấu trúc gọn có thể được lưu trong các block nén; một khối nén có thể có B-tree index bên ngoài; một đồ thị CSR có thể mã hóa delta riêng từng danh sách kề.

## 11. Quy trình thiết kế

1. **Liệt kê thao tác:** cần đọc toàn bộ, get(i), tìm khóa, rank/select, truy vấn khoảng hay cập nhật?
2. **Đo kích thước dữ liệu:** số phần tử, kích thước payload, phân bố giá trị và mức lặp.
3. **Xác định yêu cầu truy cập:** tuần tự, ngẫu nhiên, theo block, theo khóa hay theo vùng.
4. **Chọn cách biểu diễn:** bit packing, bitmap, delta, run encoding, trie, CSR, wavelet tree hoặc khối nén.
5. **Thiết kế chỉ mục:** offset, checkpoint, prefix sum, rank directory hoặc tree index.
6. **Tính tổng bộ nhớ:** payload nén cộng metadata, padding, dictionary và buffer.
7. **Phân tích độ phức tạp:** định vị, giải mã, truy vấn, cập nhật và xây dựng lại.
8. **Đo trên workload thật:** tỷ lệ nén, RAM, byte đọc, độ trễ p50/p95/p99 và thông lượng.
9. **Kiểm tra tính đúng:** giải mã phải khôi phục dữ liệu; truy vấn trên biểu diễn gọn phải cho kết quả giống nguồn chuẩn.

## 12. Bất biến và lỗi thường gặp

### Mất ranh giới logic

Khi nén nhiều danh sách hoặc bản ghi thành một luồng, phải giữ cách xác định ranh giới. Nếu không biết block hoặc bản ghi bắt đầu/kết thúc ở đâu, truy vấn một phần có thể phải giải mã từ đầu hoặc không thể khôi phục đúng cấu trúc.

### Chỉ mục không khớp dữ liệu

Nếu dữ liệu được nén lại nhưng offset table hoặc checkpoint không được cập nhật, truy vấn có thể đọc sai block. Chỉ mục và payload phải được cập nhật như một đơn vị nhất quán; khi ghi file, nên dùng phiên bản hoặc giao dịch để tránh trạng thái nửa cũ nửa mới.

### Chỉ đo tỷ lệ nén

Một khối có tỷ lệ nén rất tốt vẫn có thể không phù hợp nếu truy vấn ngẫu nhiên chậm. Hãy đo cả thời gian giải mã, lượng byte đọc và chi phí truy vấn.

### Quên chi phí metadata

Một chỉ mục cho mỗi phần tử có thể làm mất lợi ích nén. Có thể giảm metadata bằng checkpoint theo block hoặc chỉ mục phân cấp, nhưng cần đo tác động tới thời gian định vị.

### Giải mã nhiều hơn mức cần thiết

Block quá lớn khiến truy vấn nhỏ phải giải mã nhiều dữ liệu không liên quan. Block quá nhỏ làm tăng metadata và giảm hiệu quả nén. Hãy chọn block theo kích thước truy vấn và phân bố dữ liệu.

### Cập nhật làm mất tính nhất quán

Thay đổi payload mà không cập nhật offset, prefix sum, rank directory hoặc metadata dẫn xuất sẽ phá vỡ bất biến. Sau mỗi cập nhật, cần bảo đảm tất cả chỉ mục phản ánh đúng nội dung mới.

### Nhầm nén với bảo mật

Nén không mã hóa dữ liệu và không bảo vệ tính bí mật. Nếu dữ liệu nhạy cảm, cần cơ chế mã hóa và quản lý khóa riêng; không xem tỷ lệ nén hoặc cấu trúc gọn là biện pháp bảo mật.

## 13. Ghi nhớ

Nén toàn bộ dữ liệu thành một khối chủ yếu tối ưu dung lượng lưu trữ và truyền tải. Nếu không có chỉ mục, truy vấn ngẫu nhiên thường phải giải nén từ đầu hoặc giải nén toàn bộ. Cấu trúc dữ liệu gọn được thiết kế để vẫn hỗ trợ các thao tác trên biểu diễn đã mã hóa, thường bằng cách dùng thêm chỉ mục, checkpoint hoặc redundancy.

Nén theo block có chỉ mục là phương án trung gian: chỉ giải nén vùng cần thiết. Cấu trúc như bitvector có rank/select, wavelet tree, CSR hoặc dãy số nguyên mã hóa có hỗ trợ truy vấn giữ được ranh giới và khả năng định vị logic. Hãy chọn theo workload, tính cả payload lẫn metadata, và đo đồng thời bộ nhớ với thời gian truy vấn. Mục tiêu là biểu diễn nhỏ mà vẫn phục vụ được các thao tác thực tế của ứng dụng.
