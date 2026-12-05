# Bộ nhớ đệm kết quả, vòng đời đối tượng và khả năng thu hồi

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt bộ nhớ đệm (cache), bộ đệm tạm (buffer) và lưu kết quả trung gian bằng memoization.
- Ước lượng dung lượng bộ nhớ theo số mục, kích thước khóa, giá trị và metadata.
- Phân tích cách số trạng thái đã tính ảnh hưởng đến bộ nhớ của thuật toán.
- Mô tả vòng đời của đối tượng từ lúc cấp phát đến khi không còn được sử dụng và được thu hồi.
- Phân biệt bộ nhớ đã cấp phát, bộ nhớ còn sống, bộ nhớ có thể truy cập và bộ nhớ đã được thu hồi.
- Giải thích cách quản lý bộ nhớ thủ công, đếm tham chiếu, RAII và garbage collection.
- Tính bộ nhớ đỉnh khi nhiều đối tượng cùng tồn tại, kể cả ngăn xếp đệ quy và đầu ra.
- Đánh giá ảnh hưởng của chính sách thay thế, phân mảnh và cấp phát lặp lại.
- Cân bằng thời gian chạy, dung lượng cache, chi phí tính lại và giới hạn bộ nhớ.

## 1. Bộ nhớ là tài nguyên có vòng đời

Phân tích thuật toán thường bắt đầu bằng số phép toán, nhưng bộ nhớ cũng có thể quyết định một giải pháp có dùng được hay không. Một thuật toán có thể giảm thời gian bằng cách lưu kết quả đã tính, giữ cấu trúc chỉ mục hoặc tạo các đối tượng trung gian. Đổi lại, các dữ liệu đó chiếm chỗ trong bộ nhớ và phải được quản lý trong suốt vòng đời của chương trình.

Khi phân tích bộ nhớ, cần trả lời ba câu hỏi:

1. Dữ liệu nào được tạo hoặc cấp phát?
2. Dữ liệu nào còn cần thiết tại cùng một thời điểm?
3. Khi nào vùng nhớ có thể được thu hồi hoặc tái sử dụng?

Số byte đã từng được cấp phát trong toàn bộ lần chạy không đồng nghĩa với bộ nhớ cần có tại một thời điểm. Một chương trình có thể cấp phát và giải phóng hàng triệu đối tượng nhỏ theo thứ tự, nhưng chỉ giữ một số ít đối tượng sống cùng lúc. Ngược lại, một cache giữ mọi kết quả từ đầu đến cuối có thể làm lượng bộ nhớ sống tăng theo số truy vấn.

Để mô tả đúng, ta thường quan tâm đến **bộ nhớ đang sống (live memory)** và **bộ nhớ đỉnh (peak memory)**, bên cạnh tổng lượng cấp phát.

## 2. Phân biệt cache, buffer và memoization

Ba khái niệm này đều liên quan đến việc giữ dữ liệu, nhưng mục đích khác nhau.

| Cơ chế | Mục đích | Ví dụ | Câu hỏi về vòng đời |
|---|---|---|---|
| Cache (bộ nhớ đệm) | Giữ dữ liệu có thể cần lại để tránh truy cập hoặc tính lại | Cache kết quả truy vấn, trang web, dữ liệu đã giải mã | Khi nào mục bị loại bỏ hoặc hết hạn? |
| Buffer (bộ đệm) | Giữ tạm dữ liệu trong lúc truyền, đọc, ghi hoặc xử lý theo lô | Bộ đệm đọc tệp, gom dữ liệu trước khi ghi | Khi nào dữ liệu được tiêu thụ và buffer được dùng lại? |
| Memoization | Lưu kết quả của lời gọi hàm theo đầu vào hoặc trạng thái để tránh tính lại | Lưu các trạng thái đã giải trong quy hoạch động | Có bao nhiêu trạng thái khác nhau được lưu? |

Một buffer thường được tái sử dụng sau khi dữ liệu được tiêu thụ. Một cache có thể giữ dữ liệu qua nhiều thao tác để phục vụ lần truy cập sau. Memoization thường là một dạng lưu kết quả có khóa theo tham số hoặc trạng thái; bảng kết quả có thể sống đến hết phép tính hoặc lâu hơn nếu được giữ trong đối tượng dùng chung.

Các khái niệm có thể chồng lấp. Ví dụ, một hệ thống có thể dùng buffer để gom các kết quả cache trước khi ghi xuống đĩa. Khi phân tích, hãy xác định mục đích và thời điểm giải phóng của từng cấu trúc.

## 3. Mô hình dung lượng của bộ nhớ đệm

Giả sử cache giữ \(k\) mục. Mỗi mục gồm:

- Khóa (key), dùng để tìm lại mục.
- Giá trị (value), là kết quả cần giữ.
- Metadata, chẳng hạn thời điểm tạo, thời điểm hết hạn, bộ đếm truy cập hoặc liên kết trong danh sách LRU.

Nếu mỗi mục có kích thước trung bình gần cố định, dung lượng cache có dạng:

\[
S_{\mathrm{cache}}(k)=O(k).
\]

Nếu cần mô hình theo byte chi tiết hơn, có thể viết:

\[
M_{\mathrm{cache}}
=
\sum_{i=1}^{k}
\left(
B_{\mathrm{key},i}
+B_{\mathrm{value},i}
+B_{\mathrm{meta},i}
\right)
+M_{\mathrm{index}},
\]

trong đó \(M_{\mathrm{index}}\) là bộ nhớ cho bảng băm, cây tìm kiếm hoặc cấu trúc chỉ mục.

Nếu khóa và giá trị có kích thước thay đổi, giới hạn số mục không đủ để suy ra giới hạn byte chính xác. Một cache có 1.000 mục nhỏ có thể nhẹ hơn cache có 100 mục chứa các mảng lớn.

### Ví dụ: cache kết quả truy vấn

Giả sử mỗi mục cache giữ:

- Khóa truy vấn dài trung bình 80 byte.
- Kết quả dài trung bình 2.000 byte.
- Metadata và cấu trúc liên kết 120 byte.

Với \(k=500\) mục, phần payload và metadata xấp xỉ:

\[
500(80+2000+120)=1{,}100{,}000\text{ byte}.
\]

Con số thực tế còn có thể lớn hơn do header đối tượng, căn chỉnh bộ nhớ, dung lượng dự phòng của bảng băm và allocator. Phép tính này là ước lượng dung lượng logic, không phải cam kết số byte tiến trình sẽ sử dụng.

### Bộ nhớ phụ và bộ nhớ đầu ra

Khi phân tích thuật toán, cần nêu rõ có tính dữ liệu đầu ra hay không. Nếu thuật toán trả về một danh sách gồm \(k\) kết quả và giữ danh sách đó trong bộ nhớ, đầu ra có thể chiếm \(O(k)\). Nếu chỉ ghi kết quả ra luồng và không lưu lại, bộ nhớ phụ có thể nhỏ hơn.

Tương tự, cache dùng chung của ứng dụng có thể được xem là trạng thái lưu trữ lâu dài hoặc bộ nhớ phụ của một yêu cầu, tùy phạm vi đang phân tích. Phải xác định ranh giới đo trước khi cộng các thành phần.

## 4. Memoization và số trạng thái đã tính

Memoization lưu kết quả của các trạng thái đã giải. Trong quy hoạch động dạng đệ quy, cùng một trạng thái có thể được yêu cầu nhiều lần. Lưu kết quả giúp tránh tính lại, nhưng mỗi trạng thái đã lưu cần bộ nhớ.

Gọi:

- \(q\) là số trạng thái khác nhau thực sự được tính.
- \(b\) là dung lượng trung bình cho khóa, kết quả và metadata của một trạng thái.
- \(h\) là độ sâu lời gọi đệ quy lớn nhất.

Khi bảng nhớ có \(q\) mục, bộ nhớ bảng xấp xỉ:

\[
S_{\mathrm{memo}}=O(qb).
\]

Nếu \(b\) là hằng số theo mô hình đếm từ, ta viết \(O(q)\). Nếu giá trị mỗi trạng thái chứa một cấu trúc lớn, cần tính dung lượng cấu trúc đó thay vì coi mỗi mục là một từ nhớ.

Ngăn xếp đệ quy là một thành phần riêng. Nếu mỗi khung lời gọi chiếm dung lượng hằng số và độ sâu tối đa là \(h\), ngăn xếp dùng \(O(h)\). Tổng bộ nhớ phụ có thể là:

\[
S(n)=O(qb+h).
\]

Không nên đồng nhất số lời gọi hàm với số trạng thái. Một trạng thái có thể được yêu cầu nhiều lần nhưng chỉ tính và lưu một lần. Số lời gọi tổng cộng có thể lớn hơn nhiều so với \(q\).

### Ví dụ: Fibonacci có memoization

Dãy Fibonacci được định nghĩa:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2).
\]

Cách đệ quy trực tiếp tính lại nhiều giá trị trung gian. Nếu lưu kết quả theo chỉ số, mỗi trạng thái từ 0 đến \(n\) chỉ cần tính một lần.

~~~text
FIB-MEMO(n, memo):
    if n is 0 or n is 1:
        return n

    if memo contains n:
        return memo[n]

    value = FIB-MEMO(n - 1, memo)
          + FIB-MEMO(n - 2, memo)

    memo[n] = value
    return value
~~~

Có \(O(n)\) trạng thái khác nhau và bảng nhớ giữ \(O(n)\) kết quả. Độ sâu đệ quy lớn nhất cũng là \(O(n)\). Vì vậy, bộ nhớ phụ tổng thể là \(O(n)\) nếu mỗi giá trị và khung lời gọi được tính là kích thước hằng số.

Thời gian giảm từ dạng tăng theo hàm mũ của cách đệ quy lặp lại xuống \(O(n)\) phép tính trạng thái, với giả định phép toán số học có chi phí hằng số. Nếu số Fibonacci lớn đến mức cần số nguyên nhiều byte, chi phí số học và dung lượng mỗi giá trị tăng theo \(n\); khi đó mô hình từ nhớ hằng số là một đơn giản hóa cần nêu rõ.

## 5. Số trạng thái được lưu có thể nhỏ hơn toàn bộ không gian trạng thái

Một lợi ích của memoization là chỉ lưu các trạng thái thực sự được truy cập. Gọi \(N\) là tổng số trạng thái có thể có và \(q\) là số trạng thái được yêu cầu trong một lần chạy. Ta có:

\[
q\leq N.
\]

Nếu bài toán có rất nhiều trạng thái tiềm năng nhưng một đầu vào cụ thể chỉ chạm đến một phần nhỏ, memoization có thể dùng ít bộ nhớ hơn bảng quy hoạch động đầy đủ.

Ngược lại, nếu hầu hết trạng thái đều được truy cập, bảng memoization có thể có kích thước gần bằng bảng tabulation. Khi đó, cách đệ quy còn phải trả thêm chi phí ngăn xếp lời gọi.

### Ví dụ: đường đi trong lưới có chướng ngại

Một bảng có \(m\) hàng và \(n\) cột có tối đa \(mn\) trạng thái vị trí. Nếu chỉ một vùng nhỏ có thể đi tới từ ô xuất phát, memoization có thể chỉ lưu các ô được thăm. Trong trường hợp xấu nhất, mọi ô đều có thể được thăm và bảng nhớ cần \(O(mn)\) mục.

Bảng quy hoạch động lặp thường cấp phát toàn bộ bảng ngay từ đầu, nên bộ nhớ là \(O(mn)\) bất kể có bao nhiêu ô được truy cập trong lần chạy. Có thể giảm bộ nhớ nếu công thức chỉ cần một số hàng hoặc cột trước đó, nhưng điều đó phụ thuộc quan hệ phụ thuộc giữa các trạng thái.

### Bảng so sánh

| Cách lưu | Số mục lưu | Thành phần bổ sung |
|---|---:|---|
| Memoization thưa | Số trạng thái thực sự được truy cập \(q\) | Khóa, bảng băm, khung đệ quy |
| Tabulation đầy đủ | Toàn bộ bảng \(N\) | Mảng hoặc ma trận kết quả |
| Tabulation cuộn | Các hàng/cột cần cho bước hiện tại | Bộ đệm hàng trước và hàng hiện tại |

Việc chọn cách nào phụ thuộc vào mật độ trạng thái được truy cập, chi phí tra cứu, độ sâu đệ quy và khả năng tối ưu hóa quan hệ phụ thuộc.

## 6. Cache có giới hạn và chính sách thay thế

Cache không giới hạn có thể tiếp tục tăng bộ nhớ khi số khóa mới tăng. Một cache thực tế thường có giới hạn theo số mục, số byte hoặc một ngân sách tài nguyên.

Khi cache đầy, hệ thống phải chọn mục để loại bỏ. Một số chính sách phổ biến:

- **LRU (Least Recently Used):** loại bỏ mục ít được truy cập gần đây nhất.
- **FIFO (First In, First Out):** loại bỏ mục được đưa vào sớm nhất.
- **LFU (Least Frequently Used):** ưu tiên giữ mục có tần suất truy cập cao.
- **TTL (Time To Live):** mục hết hạn sau một khoảng thời gian.
- **Theo kích thước:** loại bỏ mục hoặc nhóm mục để đưa tổng dung lượng về dưới ngân sách.

Với cache tối đa \(k\) mục có kích thước giới hạn, bộ nhớ payload và metadata được chặn theo \(O(k)\) trong mô hình mỗi mục có dung lượng bị chặn. Nếu giới hạn theo byte \(B\), hệ thống có thể kiểm soát dung lượng dữ liệu tốt hơn, nhưng vẫn cần tính overhead của chỉ mục và đối tượng.

### Ví dụ: LRU với bảng băm và danh sách liên kết

Một cách cài đặt LRU thường kết hợp:

- Bảng băm ánh xạ khóa sang nút.
- Danh sách liên kết đôi lưu thứ tự truy cập gần đây.
- Mỗi nút chứa khóa, giá trị và hai liên kết.

Với \(k\) mục, bảng băm và danh sách đều dùng \(O(k)\) bộ nhớ. Việc lấy mục theo khóa và chuyển nút lên đầu danh sách thường có thời gian kỳ vọng \(O(1)\) khi bảng băm hoạt động theo giả định thông thường. Đây là chi phí thời gian thao tác; dung lượng cache vẫn tăng theo số mục được giữ.

~~~text
GET(key):
    if key not in table:
        return MISS

    node = table[key]
    move node to front of recencyList
    return node.value

PUT(key, value):
    if key exists:
        node = table[key]
        update value
        move node to front
        return

    create node and insert at front
    add node to table

    if cache exceeds capacity:
        victim = remove node from back
        remove victim.key from table
~~~

Khi loại bỏ một nút, cần gỡ cả tham chiếu trong danh sách và bảng băm. Nếu chỉ xóa một phía, nút có thể vẫn được giữ lại và không được thu hồi. Trong môi trường có garbage collection, việc gỡ tham chiếu làm nút đủ điều kiện thu hồi khi không còn tham chiếu nào khác. Trong môi trường quản lý thủ công, cần giải phóng đúng vùng nhớ theo quy tắc sở hữu.

## 7. Cache cần chính sách nhất quán và vô hiệu hóa

Một mục cache chỉ có ích nếu nó vẫn đúng với dữ liệu mà ứng dụng cần. Khi dữ liệu gốc thay đổi, kết quả cũ có thể trở nên lỗi thời. Vì vậy, cache cần một chính sách xác định khi nào mục còn hợp lệ.

Một số cách thường dùng:

- Vô hiệu hóa theo sự kiện khi dữ liệu gốc thay đổi.
- TTL để giới hạn tuổi của mục.
- Phiên bản hoặc dấu thời gian trong khóa cache.
- Xóa toàn bộ cache khi thay đổi cấu hình hoặc nguồn dữ liệu.
- Kiểm tra lại điều kiện hợp lệ trước khi sử dụng.

Chính sách này liên quan trực tiếp đến bộ nhớ. Nếu mục không bao giờ bị xóa hoặc hết hạn, số mục có thể tăng theo số khóa từng gặp. Nếu TTL chỉ đánh dấu mục hết hạn nhưng không có bước dọn dẹp, bộ nhớ thực tế có thể vẫn giữ các mục đó lâu hơn dự kiến.

Cần phân biệt **hết hạn về mặt logic** với **đã được giải phóng khỏi bộ nhớ**. Một mục hết hạn có thể vẫn tồn tại trong bảng cho đến khi có truy cập, tác vụ dọn dẹp hoặc chính sách thu hồi chạy.

## 8. Vòng đời của một đối tượng

Một đối tượng thường trải qua các giai đoạn:

1. **Cấp phát:** chương trình yêu cầu vùng nhớ để chứa đối tượng.
2. **Khởi tạo:** các trường được gán giá trị hợp lệ và các bất biến được thiết lập.
3. **Sử dụng:** một hoặc nhiều biến, cấu trúc dữ liệu hay thành phần chương trình giữ tham chiếu đến đối tượng.
4. **Ngừng sử dụng:** đối tượng không còn cần cho công việc hiện tại.
5. **Mất khả năng truy cập hoặc giải phóng:** tham chiếu cuối cùng được gỡ bỏ, hoặc chương trình gọi cơ chế giải phóng theo mô hình quản lý.
6. **Thu hồi và tái sử dụng:** vùng nhớ được trả lại allocator hoặc runtime để có thể dùng cho cấp phát khác.

Các giai đoạn này không phải lúc nào cũng xảy ra sát nhau. Đối tượng có thể ngừng cần thiết về mặt logic nhưng vẫn còn tham chiếu trong cache, biến toàn cục, closure hoặc hàng đợi. Khi đó, runtime vẫn xem nó là đang được giữ.

Trong hệ thống quản lý bộ nhớ tự động, đối tượng không còn có thể truy cập thường trở thành ứng viên thu gom. Việc thu gom có thể xảy ra sau đó, không nhất thiết ngay tại thời điểm tham chiếu cuối cùng biến mất.

## 9. Stack, heap và vùng lưu trữ có vòng đời khác nhau

Hai vùng lưu trữ thường được nhắc đến là stack (ngăn xếp) và heap (vùng cấp phát động).

### Ngăn xếp lời gọi

Mỗi lần gọi hàm có thể tạo một khung lời gọi chứa tham số, biến cục bộ, địa chỉ quay về và thông tin thực thi. Khi hàm kết thúc, khung thường được loại khỏi ngăn xếp.

Nếu độ sâu đệ quy là \(h\) và mỗi khung chiếm dung lượng \(c\), bộ nhớ ngăn xếp xấp xỉ:

\[
S_{\mathrm{stack}}=O(ch)=O(h)
\]

khi \(c\) là hằng số.

Đệ quy sâu có thể gây tràn ngăn xếp ngay cả khi thuật toán chỉ giữ ít dữ liệu trên heap. Chuyển sang vòng lặp có thể loại bỏ phần lớn khung lời gọi, nhưng cần xem liệu thuật toán có phải tự lưu trạng thái vào một stack tường minh hay không.

### Heap và cấp phát động

Heap thường được dùng cho đối tượng có kích thước hoặc thời gian sống không gắn đơn giản với phạm vi của một lời gọi hàm. Đối tượng heap có thể được giữ bởi nhiều thành phần và tồn tại sau khi hàm tạo ra nó kết thúc.

Ví dụ, một hàm tạo danh sách kết quả và trả danh sách đó cho bên gọi. Các nút của danh sách có thể tiếp tục sống sau khi khung lời gọi của hàm đã biến mất.

Không nên coi stack và heap là hai vùng có cùng quy tắc thu hồi. Stack thường tuân theo thứ tự gọi và trả về; heap cần quy tắc sở hữu, giải phóng hoặc thu gom riêng.

## 10. Quản lý bộ nhớ thủ công

Trong mô hình quản lý thủ công, chương trình hoặc lập trình viên phải giải phóng vùng nhớ khi không còn dùng. Cấp phát và giải phóng thường xuất hiện thành cặp thao tác rõ ràng.

~~~text
buffer = allocate(size)

if allocation failed:
    return ERROR

use(buffer)
release(buffer)
~~~

Nếu quên giải phóng vùng nhớ không còn cần thiết, chương trình có thể bị rò rỉ bộ nhớ (memory leak). Nếu giải phóng quá sớm trong khi còn tham chiếu sử dụng, chương trình có thể truy cập vùng nhớ không còn hợp lệ. Nếu giải phóng cùng vùng nhiều lần, hành vi có thể không xác định hoặc làm hỏng allocator, tùy hệ thống.

### Quy tắc sở hữu

Một cách giảm lỗi là quy định rõ ai sở hữu đối tượng và ai có quyền giải phóng nó. Một đối tượng nên có một quy tắc sở hữu dễ hiểu:

- Chủ sở hữu tạo và chịu trách nhiệm kết thúc vòng đời.
- Bên mượn chỉ sử dụng trong thời hạn được phép.
- Khi chuyển quyền sở hữu, bên cũ không tiếp tục giải phóng hoặc sử dụng như chủ sở hữu.
- Nếu nhiều bên cùng chia sẻ, phải có cơ chế đếm tham chiếu hoặc quy tắc đồng bộ phù hợp.

Trong C++, RAII gắn tài nguyên với vòng đời của đối tượng: khi đối tượng sở hữu ra khỏi phạm vi hoặc bị hủy, destructor giải phóng tài nguyên. Smart pointer như unique_ptr và shared_ptr thể hiện các dạng sở hữu khác nhau. RAII cũng hữu ích cho tệp, khóa và socket, không chỉ bộ nhớ.

Trong Rust, quyền sở hữu và borrow checker giúp kiểm soát việc dùng tham chiếu và thời điểm hủy đối tượng; Rc và Arc hỗ trợ chia sẻ bằng đếm tham chiếu trong các trường hợp cần thiết. Các cơ chế này thay đổi cách biểu diễn vòng đời nhưng không làm biến mất nhu cầu phân tích dung lượng và số đối tượng sống.

## 11. Đếm tham chiếu và giới hạn của nó

Đếm tham chiếu gắn với mỗi đối tượng một bộ đếm số tham chiếu đang giữ nó. Khi có tham chiếu mới, bộ đếm tăng; khi tham chiếu bị loại bỏ, bộ đếm giảm. Khi bộ đếm về 0, đối tượng có thể được giải phóng ngay theo cơ chế này.

Ưu điểm:

- Vòng đời thường dễ dự đoán hơn so với thu gom theo đợt.
- Đối tượng không còn tham chiếu có thể được thu hồi nhanh.
- Có thể kết hợp với sở hữu chia sẻ.

Hạn chế:

- Mỗi thay đổi tham chiếu có thêm chi phí cập nhật bộ đếm.
- Bộ đếm và thao tác đồng bộ có thể tốn kém trong môi trường đa luồng.
- Chu trình tham chiếu có thể khiến các đối tượng giữ lẫn nhau dù không còn đường truy cập từ chương trình.

### Ví dụ về chu trình tham chiếu

Giả sử đối tượng A giữ tham chiếu đến B và B giữ tham chiếu đến A. Khi bên ngoài bỏ cả hai tham chiếu, bộ đếm của mỗi đối tượng vẫn lớn hơn 0 do tham chiếu bên trong chu trình. Bộ đếm tham chiếu đơn thuần không thể kết luận rằng cả hai đều không còn dùng được.

Một số runtime giải quyết vấn đề này bằng garbage collector truy vết, tham chiếu yếu (weak reference), hoặc quy tắc thiết kế tránh chu trình sở hữu. Khi dùng cache chứa đối tượng có liên kết vòng, cần hiểu cơ chế runtime đang sử dụng.

## 12. Garbage collection và khả năng thu hồi

Garbage collection (GC) tự động xác định những đối tượng không còn được chương trình giữ theo tập gốc truy cập (roots) và thu hồi vùng nhớ của chúng.

Một bộ thu gom truy vết thường bắt đầu từ các gốc như stack đang hoạt động, biến toàn cục và tham chiếu runtime, sau đó đánh dấu các đối tượng có thể đi tới. Đối tượng không được đánh dấu có thể được thu hồi.

Các thuật toán GC có nhiều biến thể:

- **Mark-sweep:** đánh dấu đối tượng còn sống rồi quét và thu hồi vùng không được đánh dấu.
- **Copying collector:** sao chép đối tượng còn sống sang vùng khác và bỏ vùng cũ.
- **Generational collector:** ưu tiên thu gom các đối tượng trẻ vì nhiều đối tượng thường có vòng đời ngắn.
- **Incremental hoặc concurrent GC:** chia công việc thu gom thành các phần hoặc chạy phối hợp với ứng dụng để giảm thời gian dừng dài.

Các kỹ thuật này có chi phí CPU, metadata và có thể tạo ra thời gian tạm dừng. GC không làm cho bộ nhớ trở thành vô hạn. Nếu chương trình giữ tham chiếu đến mọi kết quả trong một cache không giới hạn, GC không thể thu hồi các kết quả đó vì chúng vẫn còn được truy cập.

### Có thể thu hồi không đồng nghĩa đã thu hồi

Khi một đối tượng không còn tham chiếu mạnh, nó có thể đủ điều kiện để GC thu gom. Nhưng thời điểm GC chạy do runtime quyết định. Bộ nhớ được thu hồi ở cấp allocator cũng chưa chắc được trả ngay cho hệ điều hành; allocator có thể giữ lại để phục vụ lần cấp phát tiếp theo.

Do đó, cần phân biệt:

- Đối tượng không còn reachable (không thể truy cập từ các gốc).
- Đối tượng đã được GC thu hồi.
- Vùng nhớ đã được allocator đánh dấu có thể tái sử dụng.
- Bộ nhớ đã được trả lại hệ điều hành.

Bốn trạng thái này có thể xuất hiện ở các thời điểm khác nhau.

## 13. Đối tượng còn được giữ dù chương trình không còn cần

Một nguồn tăng bộ nhớ phổ biến là tham chiếu còn sót lại. Đối tượng có thể vẫn reachable nên không được thu hồi, dù chức năng ban đầu đã hoàn tất.

Ví dụ:

- Một biến toàn cục giữ danh sách kết quả của mọi yêu cầu.
- Cache không có giới hạn và không xóa khóa cũ.
- Closure giữ tham chiếu đến một đối tượng lớn.
- Listener hoặc callback chưa được tháo khỏi một thành phần đã đóng.
- Hàng đợi giữ các tác vụ đã hoàn thành nhưng chưa được loại bỏ.
- Một view nhỏ giữ tham chiếu đến toàn bộ buffer lớn bên dưới.

### Ví dụ: view giữ cả mảng lớn

Giả sử một mảng lớn có kích thước 100 MB. Chương trình tạo một view chỉ biểu diễn 1 KB dữ liệu nhưng view giữ tham chiếu đến buffer gốc. Nếu view còn được giữ, buffer 100 MB có thể vẫn sống.

Dung lượng dữ liệu nhìn thấy qua view không nhất thiết bằng dung lượng vùng nhớ được giữ. Khi phân tích bộ nhớ, phải lần theo tham chiếu đến vùng cấp phát gốc.

### Memory leak trong các mô hình khác nhau

- Với quản lý thủ công, leak có thể xảy ra khi vùng nhớ đã cấp phát bị mất mọi con đường giải phóng.
- Với GC truy vết, leak thường xảy ra khi tham chiếu không còn cần thiết vẫn được giữ, khiến đối tượng tiếp tục reachable.
- Với đếm tham chiếu, chu trình tham chiếu có thể giữ các đối tượng sống nếu không có cơ chế xử lý chu trình.

Vì vậy, “có GC” không đồng nghĩa không thể rò rỉ bộ nhớ.

## 14. Bộ nhớ đỉnh và tập đối tượng sống

Để phân tích không gian, hãy xem bộ nhớ như một hàm theo thời gian chạy \(t\).

Gọi \(L(t)\) là tổng dung lượng các đối tượng đang sống tại thời điểm \(t\). Bộ nhớ đỉnh là:

\[
M_{\mathrm{peak}}=\max_t L(t).
\]

Nếu có các thành phần đồng thời tồn tại, có thể ước lượng:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{cache}}
+M_{\mathrm{working}}
+M_{\mathrm{stack}}
+M_{\mathrm{output}}
+M_{\mathrm{runtime}}.
\]

Công thức này là cách chia nhóm để kiểm kê; phải tránh cộng hai lần một vùng nhớ được nhiều biến cùng tham chiếu. \(M_{\mathrm{runtime}}\) có thể gồm metadata, bộ nhớ allocator, bảng quản lý GC và các cấu trúc nội bộ khác.

### Cấp phát nhiều không nhất thiết làm bộ nhớ đỉnh lớn

Giả sử một thuật toán xử lý từng bản ghi:

~~~text
for record in input:
    temp = allocateTemporary(record)
    process(temp)
    release(temp)
~~~

Nếu mỗi lần chỉ giữ một đối tượng tạm và giải phóng trước lần tiếp theo, lượng bộ nhớ tạm sống đồng thời có thể là \(O(1)\), dù tổng số lần cấp phát là \(O(n)\).

Nếu thay vào đó chương trình giữ mọi đối tượng trong một danh sách đến cuối:

~~~text
all = []

for record in input:
    temp = allocateTemporary(record)
    all.append(temp)
~~~

bộ nhớ giữ lại có thể tăng đến \(O(n)\).

Hai chương trình có thể thực hiện cùng số lần tạo đối tượng, nhưng vòng đời khác nhau dẫn đến bộ nhớ đỉnh khác nhau.

## 15. Đánh giá bộ nhớ theo số mục và theo byte

Giới hạn cache theo số mục dễ cài đặt nhưng không phản ánh tốt kích thước biến thiên. Một cache có 10.000 mục có thể chứa các giá trị rất nhỏ hoặc một số giá trị cực lớn.

Có hai dạng giới hạn:

- **Giới hạn số mục:** tối đa \(k\) khóa.
- **Giới hạn dung lượng:** tổng byte ước tính không vượt ngân sách \(B\).

Nếu mỗi mục có kích thước tối đa \(b_{\max}\), giới hạn số mục \(k\) cho cận payload \(O(kb_{\max})\). Nếu kích thước không bị chặn, chỉ biết số mục không đủ để đưa ra cận byte.

Với giới hạn byte, khi thêm mục mới có kích thước \(b\), cache cần tính cả kích thước khóa, giá trị và overhead. Một số hệ thống dùng kích thước ước lượng, vì dung lượng thật của đối tượng có thể khó đo chính xác.

Cũng cần tính phần dự phòng của cấu trúc dữ liệu. Ví dụ, bảng băm thường cấp phát nhiều bucket hơn số mục hiện có để duy trì hệ số tải; mảng động có thể giữ capacity lớn hơn length. Vì vậy, số byte sử dụng có thể cao hơn tổng kích thước payload.

## 16. Phân mảnh và chi phí cấp phát

Cấp phát và giải phóng liên tục các khối có kích thước khác nhau có thể tạo phân mảnh bộ nhớ.

- **Phân mảnh nội bộ:** một khối được cấp phát lớn hơn lượng dữ liệu thực sự cần, phần dư không dùng được cho đối tượng khác.
- **Phân mảnh ngoại bộ:** tổng vùng trống đủ lớn nhưng bị chia thành các mảnh nhỏ, khiến một yêu cầu vùng liên tục lớn khó được đáp ứng.

Allocator có thể dùng size class, pool, slab hoặc chiến lược khác để giảm phân mảnh và tăng tốc cấp phát. Những cơ chế này có thể giữ lại vùng nhớ dự phòng sau khi đối tượng đã được giải phóng.

### Pool và arena allocation

Nếu nhiều đối tượng có vòng đời gần giống nhau, cấp phát từ một pool hoặc arena có thể giảm overhead của từng lần cấp phát. Khi toàn bộ nhóm đối tượng hết cần thiết, có thể thu hồi cả vùng cùng lúc.

Ví dụ, trình biên dịch có thể tạo nhiều nút cú pháp trong lúc xử lý một tệp. Nếu tất cả nút chỉ cần sống trong một giai đoạn biên dịch, một arena cho giai đoạn đó có thể đơn giản hóa quản lý và giảm chi phí cấp phát riêng lẻ.

Đổi lại, đối tượng trong arena thường không được giải phóng riêng lẻ. Một đối tượng hết cần thiết sớm vẫn chiếm chỗ cho đến khi toàn bộ arena được thu hồi. Vì vậy, cách cấp phát theo vùng phù hợp khi vòng đời của các đối tượng tương đồng.

## 17. Bộ nhớ đệm và đánh đổi thời gian - không gian

Cache thường giảm thời gian bằng cách tránh tính lại hoặc truy cập nguồn dữ liệu chậm. Tuy nhiên, cache cần bộ nhớ và thao tác quản lý.

Gọi:

- \(T_{\mathrm{compute}}\) là thời gian tính kết quả khi cache miss.
- \(T_{\mathrm{lookup}}\) là thời gian tra cache.
- \(p\) là xác suất cache hit.

Thời gian kỳ vọng cho một yêu cầu có thể mô tả đơn giản bằng:

\[
\mathbb E[T]
=
pT_{\mathrm{lookup}}
+(1-p)(T_{\mathrm{lookup}}+T_{\mathrm{compute}}).
\]

Biểu thức giả định cả hit và miss đều cần tra cache, và miss phải tính kết quả. Nó chưa bao gồm chi phí cập nhật, eviction, đồng bộ hoặc ghi dữ liệu xuống nguồn lưu trữ.

Nếu cache quá nhỏ, hit rate có thể thấp và chi phí quản lý không mang lại lợi ích đáng kể. Nếu cache quá lớn, bộ nhớ bị chiếm dụng, có thể làm tăng áp lực GC, paging hoặc tranh chấp tài nguyên với các thành phần khác.

### Không phải mọi kết quả đều đáng cache

Một kết quả chỉ dùng một lần, rất nhỏ hoặc rẻ để tính lại có thể không đáng lưu. Cache hữu ích hơn khi:

- Một khóa có khả năng được truy cập nhiều lần.
- Chi phí tính lại hoặc truy cập nguồn cao.
- Kết quả đủ nhỏ so với lợi ích thu được.
- Dữ liệu có quy tắc hết hạn hoặc vô hiệu hóa rõ ràng.
- Có thể đặt giới hạn dung lượng phù hợp.

Memoization trong quy hoạch động thường có lợi vì các trạng thái lặp lại tạo ra lượng tính toán trùng lặp lớn. Nhưng nếu mọi trạng thái chỉ được gọi một lần và bảng lưu có overhead cao, cách lưu có thể không tiết kiệm thời gian.

## 18. Đồng thời và cache dùng chung

Trong chương trình đa luồng, nhiều luồng có thể truy cập cùng cache. Việc chia sẻ giúp tránh lưu nhiều bản sao, nhưng cần bảo vệ cấu trúc khỏi cập nhật đồng thời không nhất quán.

Một số chi phí cần xem xét:

- Bộ khóa hoặc cơ chế đồng bộ.
- Bản sao dữ liệu tạm khi nhiều yêu cầu cùng tính một khóa.
- Bộ nhớ cho tác vụ đang chờ hoặc hàng đợi cập nhật.
- Phiên bản dữ liệu cục bộ của từng luồng.
- Dữ liệu bị giữ bởi một tác vụ chậm dù các tác vụ khác đã hoàn thành.

Nếu mỗi luồng có cache riêng kích thước \(k\) và có \(p\) luồng, tổng dung lượng cache có thể lên đến \(O(pk)\). Cache dùng chung có thể giảm bản sao nhưng cần chi phí đồng bộ và có thể trở thành điểm tranh chấp.

Một tình huống phổ biến là nhiều yêu cầu cùng gặp cache miss cho một khóa. Nếu tất cả cùng tính lại, bộ nhớ tạm và CPU có thể tăng đột biến. Cơ chế single-flight hoặc hợp nhất yêu cầu có thể cho phép một tác vụ tính kết quả và các tác vụ khác chờ kết quả đó. Cơ chế này giảm tính toán trùng nhưng cần giữ trạng thái chờ và xử lý lỗi hoặc timeout.

## 19. Quy trình phân tích bộ nhớ cho cache và đối tượng

Khi đánh giá một thuật toán hoặc thành phần có lưu kết quả, hãy thực hiện:

1. **Xác định phạm vi đo:** tính bộ nhớ phụ, đầu ra, cache dùng chung hay toàn bộ tiến trình?
2. **Liệt kê cấu trúc lưu:** mảng, bảng băm, danh sách, cây, hàng đợi, buffer và đối tượng tạm.
3. **Đếm mục tối đa:** có bao nhiêu trạng thái hoặc khóa có thể được giữ?
4. **Ước lượng kích thước mục:** tính khóa, giá trị, metadata, header và liên kết.
5. **Xác định thời gian sống:** mục tồn tại trong một vòng lặp, một yêu cầu, một phiên hay toàn bộ tiến trình?
6. **Theo dõi tham chiếu:** thành phần nào giữ đối tượng sau khi công việc chính kết thúc?
7. **Xác định cơ chế thu hồi:** giải phóng thủ công, RAII, đếm tham chiếu, GC hay thu hồi theo vùng?
8. **Tính bộ nhớ đỉnh:** tìm thời điểm nhiều cấu trúc cùng sống và cộng phần không trùng lặp.
9. **Xem xét giới hạn và eviction:** cache có chặn theo số mục hoặc byte không, mục hết hạn có được dọn không?
10. **Tính overhead:** allocator, metadata, phân mảnh, dự phòng capacity và đồng bộ có thể làm tăng mức dùng thực tế.
11. **So sánh thời gian và không gian:** cache có giảm tính toán đủ nhiều để xứng đáng với bộ nhớ giữ lại không?
12. **Nêu giả định:** kích thước giá trị, số luồng, hit rate, phân phối truy cập và thời điểm giải phóng.

## 20. Ví dụ tổng hợp: cache kết quả của một phép phân tích

Một dịch vụ nhận nhiều yêu cầu phân tích cùng một dữ liệu. Kết quả được lưu trong cache theo khóa gồm mã dữ liệu và phiên bản thuật toán.

Giả sử:

- Cache giữ tối đa \(k\) mục.
- Mỗi kết quả có kích thước trung bình \(b_v\).
- Khóa và metadata có kích thước trung bình \(b_m\).
- Cấu trúc chỉ mục cần thêm \(M_i(k)\) byte.

Dung lượng ước lượng:

\[
M_{\mathrm{cache}}
=
O(k(b_v+b_m)+M_i(k)).
\]

Khi có phiên bản dữ liệu mới, khóa mới được tạo. Nếu không xóa hoặc hết hạn phiên bản cũ, cache có thể giữ nhiều kết quả không còn hữu ích. Giới hạn \(k\) hoặc ngân sách byte \(B\) giúp chặn tăng trưởng, nhưng cần chính sách thay thế để quyết định mục nào bị loại bỏ.

Giả sử một yêu cầu cache miss tạo ra một buffer lớn kích thước \(r\) trong lúc tính kết quả. Nếu tối đa \(p\) yêu cầu được xử lý đồng thời, phần bộ nhớ tạm có thể lên đến \(O(pr)\). Do đó, bộ nhớ đỉnh không chỉ là dung lượng cache:

\[
M_{\mathrm{peak}}
\approx
M_{\mathrm{cache}}+O(pr)+M_{\mathrm{runtime}}.
\]

Sau khi yêu cầu hoàn tất, buffer tạm có thể được giải phóng hoặc trở thành ứng viên GC. Nếu một đối tượng kết quả giữ tham chiếu đến buffer gốc, buffer có thể tiếp tục sống dù chỉ một phần kết quả được sử dụng. Cần xem đồ thị tham chiếu thực tế để xác định vùng nào được thu hồi.

Ví dụ này cho thấy giới hạn số mục cache chưa đủ để bảo đảm toàn bộ tiến trình nằm trong ngân sách. Phải tính cả kết quả, metadata, tác vụ đang chạy, dữ liệu tạm và thời điểm các tham chiếu được gỡ bỏ.

## 21. Những lỗi thường gặp

- **Đếm tổng số lần cấp phát như bộ nhớ đỉnh.** Bộ nhớ đỉnh phụ thuộc vào lượng dữ liệu sống đồng thời.
- **Chỉ đếm payload.** Khóa, header, metadata, liên kết và capacity dự phòng cũng chiếm chỗ.
- **Cho rằng cache có giới hạn số mục là có giới hạn byte chính xác.** Giá trị có thể có kích thước rất khác nhau.
- **Cho rằng mục hết TTL đã được giải phóng.** Hết hạn logic và thu hồi vật lý có thể xảy ra ở thời điểm khác nhau.
- **Nhầm đối tượng không còn cần với đối tượng không còn reachable.** Tham chiếu sót lại có thể giữ đối tượng sống.
- **Cho rằng GC thu hồi ngay khi tham chiếu cuối cùng biến mất.** Thời điểm thu gom phụ thuộc runtime.
- **Bỏ qua chu trình tham chiếu.** Đếm tham chiếu đơn thuần có thể không thu hồi được chu trình.
- **Bỏ qua ngăn xếp đệ quy.** Memoization có thể dùng \(O(q)\) cho bảng và thêm \(O(h)\) cho stack.
- **Tính trùng bộ nhớ dùng chung.** Nhiều biến có thể tham chiếu cùng một đối tượng; không cộng dung lượng đối tượng nhiều lần.
- **Bỏ qua đối tượng bị giữ gián tiếp.** Closure, listener, view và hàng đợi có thể giữ buffer lớn.
- **Cho rằng cache càng lớn càng tốt.** Cache có thể gây áp lực bộ nhớ, GC và giảm tài nguyên cho phần khác.
- **Không phân tích đồng thời.** Nhiều yêu cầu cùng tạo buffer hoặc cache cục bộ có thể làm bộ nhớ đỉnh tăng theo số tác vụ.

## 22. Tự kiểm tra

### Câu 1

Một memoization table lưu \(q\) trạng thái. Mỗi mục có kích thước trung bình hằng số. Bảng cần bao nhiêu bộ nhớ?

**Đáp án:** \(O(q)\). Nếu mỗi mục có kích thước thay đổi, cần cộng dung lượng khóa, giá trị và metadata của từng mục thay vì chỉ đếm số trạng thái.

### Câu 2

Một thuật toán đệ quy có độ sâu tối đa \(h\) và bảng nhớ \(q\) trạng thái. Bộ nhớ phụ gồm những thành phần nào?

**Đáp án:** Bảng nhớ dùng \(O(q)\) khi mỗi mục có kích thước hằng số; ngăn xếp lời gọi dùng \(O(h)\). Tổng là \(O(q+h)\), chưa tính đầu ra hoặc runtime.

### Câu 3

Một cache giới hạn 1.000 mục có bảo đảm không vượt một ngân sách byte cố định không?

**Đáp án:** Không, nếu kích thước mỗi giá trị không bị chặn. Muốn giới hạn byte cần đo hoặc ước lượng kích thước mục và áp dụng ngân sách dung lượng.

### Câu 4

Trong GC truy vết, một đối tượng đã hết cần thiết nhưng vẫn được biến toàn cục giữ tham chiếu có được thu hồi không?

**Đáp án:** Không. Nó vẫn reachable từ gốc truy cập nên được xem là còn sống. Cần gỡ tham chiếu hoặc giới hạn vòng đời của cấu trúc giữ nó.

### Câu 5

Một chương trình cấp phát và giải phóng một buffer kích thước hằng số trong mỗi vòng của vòng lặp \(n\) lần. Bộ nhớ tạm đỉnh có nhất thiết là \(O(n)\) không?

**Đáp án:** Không. Nếu mỗi buffer được giải phóng trước khi tạo buffer tiếp theo và không có bản sao hoặc tham chiếu giữ lại, bộ nhớ tạm sống đồng thời có thể là \(O(1)\), dù tổng số lần cấp phát là \(O(n)\).

## Kết luận

Bộ nhớ đệm và memoization giúp giảm công việc lặp lại bằng cách giữ dữ liệu hoặc kết quả đã tính, nhưng dung lượng tăng theo số mục, kích thước giá trị và metadata. Để đánh giá đúng, cần theo dõi vòng đời của từng đối tượng, xác định tham chiếu nào còn giữ nó và hiểu cơ chế thu hồi đang dùng. Bộ nhớ đỉnh phụ thuộc vào những vùng nhớ cùng sống tại một thời điểm, gồm cache, dữ liệu tạm, stack, đầu ra và overhead runtime. Giới hạn dung lượng, chính sách thay thế, quy tắc sở hữu và thời điểm giải phóng giúp kiểm soát mức sử dụng bộ nhớ; quyết định cache cần cân bằng lợi ích giảm thời gian với chi phí lưu trữ và quản lý.
