# Phân biệt cấu trúc cho khóa số nguyên với cây chỉ dựa vào phép so sánh

Khóa số nguyên có một đặc điểm mà khóa tổng quát như chuỗi hoặc đối tượng không nhất thiết có: ngoài quan hệ lớn hơn, nhỏ hơn, ta còn có thể khai thác biểu diễn nhị phân, độ rộng từ máy và các phép toán số học. Vì vậy, bên cạnh cây tìm kiếm cân bằng, có những cấu trúc chuyên cho khóa số nguyên như bảng địa chỉ trực tiếp, trie nhị phân, radix trie và van Emde Boas tree.

Khác biệt này không có nghĩa mọi cấu trúc chuyên cho số nguyên đều nhanh hơn cây tìm kiếm. Lợi thế phụ thuộc vào miền khóa, độ rộng khóa, mật độ dữ liệu, thao tác cần hỗ trợ và mô hình tính toán. Một cây đỏ-đen hoặc AVL vẫn là lựa chọn tốt khi cần thứ tự tổng quát, còn trie hoặc bitmap có thể phù hợp hơn khi cần tận dụng các bit của khóa.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào cách kiểu khóa ảnh hưởng đến thiết kế cấu trúc, đặc biệt là sự khác nhau giữa mô hình chỉ so sánh và mô hình có thể thao tác trực tiếp trên từ nhị phân.

## 1. Hai cách khai thác khóa

### 1.1. Cấu trúc chỉ dựa vào phép so sánh

Cây tìm kiếm nhị phân và các biến thể cân bằng như AVL, cây đỏ-đen tổ chức khóa dựa trên phép so sánh:

- Nếu khóa mới nhỏ hơn khóa ở nút hiện tại, đi sang cây con trái.
- Nếu lớn hơn, đi sang cây con phải.
- Nếu bằng, xử lý theo quy tắc khóa trùng của cấu trúc.

Để tìm một khóa, thuật toán chỉ cần biết kết quả so sánh giữa hai khóa. Nó không cần biết khóa được biểu diễn bằng bao nhiêu bit, có phải số nguyên hay không, hoặc các bit ở vị trí nào.

Nếu cây cân bằng với n khóa, chiều cao là O(log n), nên tìm kiếm, chèn và xóa thường có thời gian O(log n). Cây còn duy trì thứ tự, vì vậy có thể hỗ trợ tìm phần tử nhỏ nhất/lớn nhất, tiền nhiệm, kế nhiệm và duyệt theo khoảng.

### 1.2. Cấu trúc khai thác biểu diễn số nguyên

Với khóa là số nguyên không âm có độ rộng cố định w bit, ta có thể dùng trực tiếp:

- Các bit của khóa để đi xuống nhánh 0 hoặc 1 trong trie.
- Một nhóm bit để chọn nhánh trong radix trie.
- Giá trị khóa làm chỉ số nếu miền đủ nhỏ.
- Các phép chia, dịch bit và mặt nạ để tách phần cao và phần thấp.

Mô hình thường dùng để phân tích là **word-RAM**: một từ máy chứa w bit và các phép toán cơ bản trên một từ như so sánh, cộng, dịch bit hoặc AND/OR có chi phí O(1). Trong mô hình này, một số nguyên w bit có thể được xử lý theo từng từ máy. Nếu khóa là số nguyên tùy ý có hàng nghìn bit và không vừa một từ, chi phí thao tác thực tế còn phụ thuộc w.

Điểm khác biệt cốt lõi:

| Mô hình | Thông tin được phép khai thác | Ví dụ |
|---|---|---|
| Chỉ so sánh | Thứ tự giữa hai khóa | AVL, cây đỏ-đen, B-tree |
| Khai thác khóa nguyên | Thứ tự, bit, phép toán số học và độ rộng khóa | Direct-address table, bitmap, binary trie, radix trie, van Emde Boas tree |

Một cấu trúc vẫn có thể dùng phép so sánh dù khóa là số nguyên. Phân loại ở đây nói về cách thuật toán định vị và tổ chức khóa, không phải chỉ về kiểu dữ liệu của biến.

## 2. Cây tìm kiếm dựa trên so sánh

Cây tìm kiếm nhị phân giữ bất biến:

- Mọi khóa trong cây con trái nhỏ hơn khóa ở nút.
- Mọi khóa trong cây con phải lớn hơn khóa ở nút.
- Các cây con cũng phải thỏa cùng bất biến.

Cây không cân bằng có thể cao O(n), khiến thao tác tìm kiếm, chèn và xóa suy giảm về O(n). AVL và cây đỏ-đen duy trì cân bằng để giới hạn chiều cao ở O(log n).

Ưu điểm của cây so sánh:

- Không yêu cầu miền khóa nhỏ hoặc độ rộng bit cố định.
- Hỗ trợ tìm tiền nhiệm, kế nhiệm và truy vấn theo khoảng một cách tự nhiên.
- Có thể lưu khóa là số nguyên, chuỗi, ngày tháng hoặc đối tượng miễn là có quan hệ thứ tự nhất quán.
- Cây cân bằng cho giới hạn O(log n) theo số phần tử, không phụ thuộc trực tiếp độ lớn của giá trị khóa.

Hạn chế:

- Mỗi tầng thường cần một phép so sánh và một lần đi theo con trỏ.
- Cấu trúc nút có chi phí con trỏ và metadata.
- Trong mô hình chỉ so sánh, một số bài toán có giới hạn dưới không thể vượt qua chỉ bằng cách chọn cây khác. Chẳng hạn, sắp xếp tổng quát bằng so sánh cần Ω(n log n) phép so sánh trong trường hợp xấu.

Ví dụ, cây đỏ-đen lưu một tỷ mã số nguyên vẫn có chiều cao tỷ lệ theo logarit của số khóa đang lưu. Giá trị khóa có thể là 7 hoặc 9.000.000.000; độ phức tạp tìm kiếm phụ thuộc số nút, không phụ thuộc khoảng cách giữa các giá trị.

## 3. Bảng địa chỉ trực tiếp và bitmap

Khi khóa nằm trong một miền nhỏ [L, H], bảng địa chỉ trực tiếp dùng chỉ số:

~~~text
U = H - L + 1
index(x) = x - L
~~~

Ô tại index(x) đại diện riêng cho khóa x. Tìm, thêm và xóa có thời gian O(1) worst-case trong mô hình truy cập mảng. Nếu chỉ cần lưu trạng thái có/không, có thể dùng một bit cho mỗi khóa và tạo bitmap.

Ví dụ, nếu mã trạng thái nằm trong khoảng 0 đến 255, mảng 256 ô hoặc bitmap 256 bit cho phép truy cập trực tiếp. Không cần so sánh khóa với các nút của cây và cũng không có va chạm giữa các khóa khác nhau.

Đổi lại, bộ nhớ là O(U), kể cả các khóa chưa xuất hiện. Nếu khóa là số nguyên 64 bit và miền hợp lệ có thể trải từ 0 đến 2^64 - 1, cấp phát toàn bộ bảng trực tiếp không thực tế. Bảng trực tiếp chỉ phù hợp khi miền đủ nhỏ hoặc khi có thể giới hạn một khoảng con hợp lý.

Bitmap còn hỗ trợ hợp, giao và hiệu tập hợp bằng OR, AND và AND NOT trên các từ máy. Nếu cần biểu diễn miền lớn và thưa, có thể dùng bitmap nén như Roaring Bitmap, chia miền thành các vùng và chọn container theo mật độ cục bộ.

## 4. Trie nhị phân cho khóa số nguyên

**Binary trie** tổ chức khóa theo từng bit từ bit quan trọng nhất đến bit ít quan trọng nhất. Mỗi nút trong có hai nhánh:

- Nhánh 0 cho khóa có bit hiện tại bằng 0.
- Nhánh 1 cho khóa có bit hiện tại bằng 1.

Với khóa có độ rộng cố định w bit, đường đi của một khóa có tối đa w tầng. Tìm kiếm, chèn và xóa có thời gian O(w), không phụ thuộc trực tiếp số khóa n. Nếu w cố định theo kiểu số nguyên của máy, có thể xem đây là số bước bị chặn bởi độ rộng từ.

Ví dụ với khóa 4 bit:

| Khóa thập phân | Nhị phân |
|---:|---|
| 3 | 0011 |
| 6 | 0110 |
| 9 | 1001 |
| 12 | 1100 |

Khi tìm khóa 9, trie lần lượt đi theo đường 1 → 0 → 0 → 1. Các khóa có chung tiền tố bit sẽ dùng chung các nút trên phần đầu đường đi.

### 4.1. Bất biến và thao tác

Mỗi nút ở độ sâu i đại diện cho một tiền tố gồm i bit. Mọi khóa trong cây con của nút phải có cùng tiền tố đó. Lá hoặc nút kết thúc khóa ghi nhận khóa đầy đủ đã tồn tại.

Để chèn khóa:

1. Đọc từng bit từ trái sang phải.
2. Đi theo nhánh tương ứng; tạo nút nếu nhánh chưa tồn tại.
3. Đánh dấu nút kết thúc khóa sau khi xử lý đủ w bit.

Để xóa, bỏ dấu kết thúc khóa rồi thu hồi các nút không còn hậu duệ hoặc khóa nào khác cần dùng. Không được xóa một nút tiền tố vẫn thuộc đường đi của khóa khác.

### 4.2. Bộ nhớ và biến thể nén

Trie nhị phân đơn giản có thể cần O(nw) nút trong trường hợp xấu, vì nhiều khóa có thể tạo các đường đi dài. Các nút đơn con liên tiếp có thể được nén bằng **Patricia trie** hoặc compressed radix trie. Cấu trúc nén lưu các tiền tố hoặc vị trí bit phân biệt, nhờ đó giảm số nút, thường về O(n), trong khi thao tác vẫn cần kiểm tra các bit liên quan và có thể tốn O(w) thời gian.

Trie đặc biệt hữu ích khi cần truy vấn theo tiền tố bit, tìm khóa gần nhau theo cấu trúc bit hoặc hỗ trợ các phép tìm tiền nhiệm/kế nhiệm dựa trên thứ tự nhị phân. Tuy nhiên, cần cẩn thận với khóa có dấu và quy ước thứ tự.

## 5. Radix trie và nhóm bit

Radix trie tổng quát hóa binary trie bằng cách xử lý nhiều bit trong một tầng. Nếu mỗi tầng dùng r bit, một nút có thể có tối đa 2^r nhánh và chiều sâu khoảng:

~~~text
levels = ceil(w / r)
~~~

Ví dụ, với khóa 32 bit và r = 8, mỗi tầng xử lý một byte và có tối đa 256 nhánh. Số tầng giảm từ 32 xuống 4, nhưng mỗi nút có thể cần mảng nhánh lớn hơn. Triển khai thực tế thường dùng bảng con, bitmap nhánh hoặc nén các nhánh để tránh cấp phát đủ 2^r con trỏ cho mọi nút.

Radix trie có thể giảm số lần đi qua nút và tận dụng thao tác dịch bit, mặt nạ. Đổi lại, nút lớn hơn có thể tăng bộ nhớ và gây truy cập cache kém nếu nhánh thưa.

### 5.1. Trie theo byte

Giả sử khóa là số nguyên 32 bit không dấu, chia thành bốn byte:

~~~text
b3 = (x >> 24) AND 255
b2 = (x >> 16) AND 255
b1 = (x >> 8)  AND 255
b0 = x AND 255
~~~

Có thể dùng từng byte làm chỉ số nhánh trong bốn tầng. Khóa có cùng byte cao sẽ chia sẻ các tầng đầu. Khi dữ liệu có tiền tố chung hoặc phân bố thuận lợi, cấu trúc này có thể giảm chi phí so với một cây so sánh.

## 6. Cấu trúc tiền nhiệm và kế nhiệm cho miền số nguyên

Một bài toán quan trọng với khóa có thứ tự là **predecessor/successor**:

- Predecessor(x): khóa lớn nhất trong tập nhưng nhỏ hơn x.
- Successor(x): khóa nhỏ nhất trong tập nhưng lớn hơn x.

Cây tìm kiếm cân bằng trả lời hai truy vấn này trong O(log n). Với miền khóa nguyên có độ rộng w, có cấu trúc khai thác bit để đạt thời gian phụ thuộc w.

### 6.1. Van Emde Boas tree

Van Emde Boas tree (vEB) hỗ trợ thành viên, chèn, xóa, minimum, maximum, predecessor và successor trên miền nguyên có kích thước U. Với U là lũy thừa của 2 và khóa có w = log2(U) bit, các thao tác có thời gian O(log w), hay O(log log U), trong mô hình chuẩn.

Ý tưởng là chia khóa thành hai phần:

~~~text
high(x) = floor(x / sqrt(U))
low(x)  = x mod sqrt(U)
~~~

Một cấu trúc summary ghi nhận những cụm high nào đang có phần tử; mỗi cụm có một cấu trúc con lưu các giá trị low. Truy vấn predecessor có thể tìm trong cụm hiện tại, hoặc dùng summary để tìm cụm có phần tử gần nhất trước đó.

vEB có thời gian rất nhanh theo độ rộng khóa nhưng phiên bản cổ điển có thể dùng O(U) bộ nhớ, kể cả khi chỉ lưu ít khóa. Vì vậy, nó không tự động phù hợp với miền 32 bit hoặc 64 bit rộng. Các biến thể tối ưu bộ nhớ có thể giảm lãng phí nhưng phức tạp hơn.

### 6.2. X-fast và Y-fast trie

X-fast trie lưu các tiền tố xuất hiện ở nhiều độ dài và dùng bảng băm để tìm tiền tố dài nhất. Nó hỗ trợ predecessor trong O(log w) thời gian kỳ vọng, nhưng cần bộ nhớ O(nw) cho các tiền tố.

Y-fast trie kết hợp x-fast trie để định vị nhóm với các cây tìm kiếm nhỏ bên trong nhóm. Thiết kế này đạt thời gian predecessor O(log w) kỳ vọng và bộ nhớ O(n) theo mô hình chuẩn. Đây là lựa chọn nâng cao khi cần truy vấn thứ tự trên khóa nguyên có độ rộng cố định và muốn giảm bộ nhớ so với x-fast trie.

Các cấu trúc này phức tạp hơn cây AVL hoặc cây đỏ-đen. Chỉ nên chọn khi số lượng truy vấn tiền nhiệm/kế nhiệm lớn, giới hạn thời gian là quan trọng và miền khóa có độ rộng phù hợp.

## 7. Sắp xếp số nguyên và giới hạn so sánh

Sắp xếp là ví dụ rõ ràng về lợi thế của việc khai thác khóa nguyên.

### 7.1. Sắp xếp bằng so sánh

Merge sort và heap sort có thời gian O(n log n); quicksort có thời gian trung bình O(n log n) nhưng trường hợp xấu O(n²) nếu không có cơ chế bảo vệ. Trong mô hình chỉ so sánh, sắp xếp tổng quát cần Ω(n log n) phép so sánh ở trường hợp xấu.

### 7.2. Counting sort

Nếu khóa nguyên nằm trong miền nhỏ [0, U - 1], counting sort đếm số lần xuất hiện của mỗi khóa:

~~~text
count = array_of_zero(U)
for x in input:
    count[x] = count[x] + 1

for key from 0 to U - 1:
    repeat count[key] times:
        output key
~~~

Thời gian O(n + U), bộ nhớ phụ O(U) nếu chỉ lưu bộ đếm và đầu ra được tính riêng. Khi U không lớn so với n, counting sort có thể nhanh hơn sắp xếp bằng so sánh. Khi U rất lớn và n nhỏ, chi phí cấp phát và quét U ô khiến nó kém phù hợp.

### 7.3. Radix sort

Radix sort sắp xếp theo từng chữ số hoặc nhóm bit. Nếu mỗi lượt xử lý r bit, có khoảng ceil(w / r) lượt. Dùng counting sort ổn định cho mỗi lượt, thời gian thường được mô tả là:

~~~text
O((n + 2^r) × ceil(w / r))
~~~

Với w và r cố định theo kiểu khóa, số lượt và kích thước bảng đếm bị giới hạn, nên thời gian có thể gần tuyến tính theo n. Radix sort cần thuật toán sắp xếp từng lượt ổn định để bảo toàn thứ tự của các chữ số đã xử lý trước.

### 7.4. Số nguyên có dấu

Nếu sắp xếp số nguyên có dấu bằng các lượt radix theo biểu diễn hai's complement, thứ tự không dấu của bit thô không trùng thứ tự số học có dấu. Với từ w bit, có thể biến đổi khóa bằng cách đảo bit dấu:

~~~text
ordered_key = unsigned_key XOR (1 << (w - 1))
~~~

Phép biến đổi này đưa các số âm về trước số không và các số dương về sau theo thứ tự tăng dần của biểu diễn không dấu. Cần thực hiện bằng kiểu không dấu đủ w bit để tránh tràn hoặc hành vi dịch bit không xác định trong ngôn ngữ cụ thể.

## 8. So sánh các lựa chọn

Gọi n là số khóa đang lưu, U là kích thước miền khóa và w là số bit của khóa:

| Cấu trúc | Tìm / thành viên | Tiền nhiệm / kế nhiệm | Bộ nhớ điển hình | Điểm mạnh |
|---|---:|---:|---:|---|
| AVL / cây đỏ-đen | O(log n) | O(log n) | O(n) | Có thứ tự, hỗ trợ khóa tổng quát |
| Bảng địa chỉ trực tiếp | O(1) worst-case | O(U) nếu quét; có thể bổ sung cấu trúc | O(U) | Rất nhanh khi miền nhỏ |
| Hash map | O(1) kỳ vọng | Không hỗ trợ thứ tự tự nhiên | O(n) kỳ vọng | Thành viên nhanh, miền lớn và thưa |
| Binary trie | O(w) | O(w) với cách duyệt phù hợp | O(nw) bản đơn giản | Khai thác bit khóa |
| Patricia / compressed trie | O(w) | O(w) | Thường O(n) nút | Nén tiền tố chung |
| Van Emde Boas | O(log w) | O(log w) | O(U) bản cổ điển | Truy vấn thứ tự rất nhanh trên miền nguyên |
| Y-fast trie | O(log w) kỳ vọng | O(log w) kỳ vọng | O(n) | Tiền nhiệm nhanh với bộ nhớ tuyến tính |

Các mức độ phức tạp là mô hình chuẩn; chi phí thực tế phụ thuộc cách cài đặt, độ rộng khóa, truy cập cache, bộ nhớ và giả định về hàm băm. Không nên so sánh O(log w) với O(log n) mà bỏ qua việc w có thể là 32 hoặc 64 trong khi n thay đổi theo quy mô dữ liệu.

## 9. Khóa có dấu, khóa trùng và quy tắc thứ tự

### Khóa có dấu

Trie và radix trie cần một thứ tự bit thống nhất. Với số nguyên có dấu, phải quyết định thứ tự mong muốn là thứ tự không dấu của bit hay thứ tự số học. Nếu cần thứ tự số học tăng dần, hãy dùng phép biến đổi bit dấu phù hợp hoặc xử lý riêng nhánh âm và dương.

### Khóa trùng

Một tập hợp chỉ ghi nhận khóa có mặt hoặc vắng mặt. Nếu bài toán là multiset hoặc ánh xạ nhiều bản ghi vào cùng khóa, nút lá hoặc ô tương ứng cần lưu bộ đếm, danh sách giá trị hoặc tham chiếu tới các bản ghi. Khi xóa một bản ghi, chỉ xóa khóa khỏi cấu trúc khi không còn bản ghi nào mang khóa đó.

### Phép so sánh phải nhất quán

Cây so sánh cần một quan hệ thứ tự toàn phần hoặc một quy tắc so sánh nhất quán. Nếu phép so sánh coi hai khóa khác nhau là bằng nhau, cây có thể ghi đè hoặc không tìm thấy phần tử theo mong đợi. Cấu trúc theo bit cũng cần quy ước độ rộng và chuẩn hóa khóa ổn định giữa lúc thêm, tìm và xóa.

## 10. Chọn cấu trúc theo yêu cầu

Hãy bắt đầu từ thao tác chính và hình dạng miền khóa:

1. **Chỉ cần thành viên hoặc ánh xạ chính xác:** dùng hash map khi miền rộng và thưa; dùng bảng địa chỉ trực tiếp hoặc bitmap khi miền nhỏ.
2. **Cần thứ tự, min/max, predecessor/successor và truy vấn khoảng:** dùng cây cân bằng nếu muốn cấu trúc đơn giản, linh hoạt; cân nhắc Y-fast hoặc vEB nếu miền nguyên cố định và tốc độ truy vấn thứ tự là yêu cầu trọng tâm.
3. **Khóa có độ rộng cố định và có thể khai thác bit:** cân nhắc binary trie, Patricia trie hoặc radix trie.
4. **Cần sắp xếp nhiều khóa nguyên trong miền nhỏ:** counting sort có thể đạt O(n + U).
5. **Cần sắp xếp khóa nguyên độ rộng cố định:** radix sort có thể tận dụng các nhóm bit để tránh giới hạn Ω(n log n) của mô hình chỉ so sánh.
6. **Dữ liệu nằm trên đĩa hoặc cần truy vấn theo trang:** B-tree hoặc biến thể vẫn có thể phù hợp hơn vì tối ưu số lần đọc/ghi khối dữ liệu.

Không nên chọn cấu trúc chỉ vì khóa là số nguyên. Nếu U rất lớn, direct addressing và vEB cổ điển có thể tốn bộ nhớ quá mức. Nếu ứng dụng cần duyệt theo thứ tự và truy vấn khoảng, hash map dù nhanh cho thành viên vẫn không thay thế được cây có thứ tự.

## 11. Ghi nhớ

Cây tìm kiếm dựa trên so sánh chỉ cần quan hệ thứ tự giữa các khóa và thường cho thao tác O(log n) khi cân bằng. Cấu trúc chuyên cho khóa số nguyên khai thác thêm bit, phép toán trên từ máy và miền giá trị: bảng trực tiếp có O(1) thao tác nhưng O(U) bộ nhớ; trie có thời gian theo độ rộng w; vEB và Y-fast trie hỗ trợ predecessor/successor nhanh theo w; counting sort và radix sort tận dụng miền hoặc biểu diễn số nguyên để sắp xếp.

Lựa chọn đúng phụ thuộc vào n, U, w, mật độ khóa và loại truy vấn. Hãy xác định mô hình tính toán, bất biến cần giữ và chi phí bộ nhớ trước khi quyết định. Cấu trúc số nguyên có thể vượt giới hạn của mô hình chỉ so sánh trong những bài toán phù hợp, còn cây cân bằng vẫn là lựa chọn mạnh khi cần thứ tự tổng quát và hành vi dễ dự đoán.
