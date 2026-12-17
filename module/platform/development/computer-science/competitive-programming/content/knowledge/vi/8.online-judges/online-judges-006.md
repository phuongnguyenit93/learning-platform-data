# Phân tích Memory Limit Exceeded và bộ nhớ cấp phát gián tiếp

Memory Limit Exceeded, thường viết MLE, cho biết lần chạy đã vượt giới hạn bộ nhớ theo cơ chế đo của hệ thống. Muốn sửa, bạn cần biết **những dữ liệu nào đang cùng tồn tại ở thời điểm đỉnh**, không chỉ nhìn vào mảng lớn nhất được khai báo rõ trong mã.

Nhiều vùng nhớ được tạo gián tiếp: truyền vector theo giá trị, sao chép một hàng trong vòng lặp, thêm một bản ghi vào bảng băm, tăng dung lượng container, tạo chuỗi con hoặc giữ các trạng thái cũ trong hàng đợi ưu tiên. Một chương trình được mô tả bộ nhớ O(n) vẫn có thể vượt hạn nếu hệ số lớn hoặc có nhiều cấu trúc O(n) cùng sống.

Bài học trình bày cách đọc phản hồi MLE, lập dự toán bộ nhớ đỉnh, tìm cấp phát gián tiếp và sửa dựa trên vòng đời dữ liệu. Ví dụ chính dùng quy hoạch động đường đi trên lưới để giảm bộ nhớ mà vẫn bảo toàn trạng thái và tính đúng đắn.

## 1. Hiểu phản hồi trước khi tối ưu

### 1.1. MLE là kết quả, chưa phải nguyên nhân

Một phản hồi vượt bộ nhớ không tự chỉ ra cấu trúc nào đã gây đỉnh. Các nguyên nhân có thể gồm:

- Bảng trạng thái có quá nhiều ô.
- Kiểu phần tử hoặc bản ghi đắt hơn dự kiến.
- Nhiều bản sao dữ liệu cùng tồn tại.
- Container giữ dung lượng lớn dù số phần tử hiện tại nhỏ.
- Số mục được thêm vào lớn hơn số đối tượng của đầu vào.
- Đệ quy sâu hoặc dữ liệu riêng của từng lời gọi.
- Nhiều bộ kiểm thử giữ lại cấu trúc của các bộ trước.
- Đọc toàn bộ input, tạo token và giữ output đồng thời với cấu trúc chính.

Hãy coi đây là các giả thuyết cần kiểm tra. Không đổi ngẫu nhiên kiểu số hoặc container chỉ vì nó được cho là “nhẹ hơn”.

### 1.2. Cách đo phụ thuộc hệ thống

Giới hạn có thể áp dụng theo chỉ số và phạm vi được nền tảng quy định. Cần đọc đơn vị, cách xử lý các lần chạy, các lựa chọn ngôn ngữ và thông tin đo được công bố.

Mức bộ nhớ mà công cụ cục bộ báo có thể không đồng nhất với chỉ số hệ thống chấm dùng. Nếu chưa biết cách đo, ghi rõ phần chưa xác nhận trong kết luận; không coi một số đo cục bộ là dự đoán chính xác tuyệt đối.

Một lần cấp phát thất bại hoặc tràn ngăn xếp cũng có thể được phản ánh bằng lỗi khi chạy hay thông báo khác, tùy môi trường. Không dùng tên verdict để loại trừ mọi nguyên nhân bộ nhớ khác.

### 1.3. Xác nhận đúng phiên bản mã và dữ liệu

Nếu vừa sửa một bảng nhưng đang xem kết quả của bản cũ, bạn có thể tiếp tục tối ưu nhầm. Lưu định danh lần nộp, phiên bản mã, ngôn ngữ và cấu hình liên quan.

Nếu có ca tái hiện cục bộ, giữ chính đầu vào đó hoặc cách sinh có thể lặp lại. Nếu chưa có ca, tạo dữ liệu hợp lệ nhắm tới kích thước hoặc trạng thái đỉnh được dự đoán.

Không suy nội dung một test ẩn từ số thứ tự của nó. “MLE ở test 10” không chứng minh test ấy là đồ thị dày hay có n lớn nhất.

## 2. Tính byte và thời điểm cùng tồn tại

### 2.1. Công thức khởi đầu

Với một vùng dữ liệu thuần:

```text
Dung lượng = số phần tử × số byte mỗi phần tử.
```

Với nhiều cấu trúc, không chỉ cộng tất cả những gì từng xuất hiện trong mã. Hãy cộng những phần **còn sống đồng thời** tại một thời điểm, rồi tìm mức lớn nhất qua các giai đoạn.

```text
Bộ nhớ đỉnh theo thiết kế
    = max theo thời điểm của tổng vùng dữ liệu còn tồn tại
      + các chi phí liên quan cần tính trong môi trường.
```

Một vector tạm được tạo để thay thế vector cũ có thể sống cùng bản cũ trong một giai đoạn. Hai bảng dùng ở hai bước nhưng bảng đầu chưa được giải phóng vẫn phải cộng vào cùng một đỉnh.

### 2.2. Giữ đúng đơn vị

```text
1 MB  = 1 000 000 byte theo hệ thập phân
1 MiB = 1 048 576 byte.
```

Một giới hạn 128 MiB tương ứng 134 217 728 byte. Nếu trang đề chỉ ghi MB, đọc cách hệ thống định nghĩa đơn vị thay vì tự giả định.

Các phép tính ví dụ dưới đây giả sử int 4 byte và long long 8 byte ở môi trường thi đang xét. Dùng kích thước thực tế nếu môi trường khác.

### 2.3. Bộ nhớ phụ khác với bộ nhớ tổng

Một hàm chỉ dùng ba biến ngoài dữ liệu đầu vào có thể là O(1) bộ nhớ phụ. Nếu toàn chương trình vẫn giữ dãy n phần tử, bộ nhớ tổng theo dữ liệu vẫn là O(n).

Tương tự, một thuật toán “không lưu đáp án” vẫn có thể đọc toàn bộ input thành chuỗi, split thành nhiều token rồi tạo thêm danh sách số. Các vùng ấy thuộc chương trình dù không xuất hiện trong công thức trạng thái chính.

Khi trình bày lời giải, nói rõ đang tính bộ nhớ phụ hay tổng để tránh bỏ thiếu cấu trúc.

## 3. Lập bảng dự toán trước khi đo

Một bảng hữu ích có dạng:

| Cấu trúc | Số mục tối đa | Byte mỗi mục hoặc cách ước lượng | Khi nào còn sống? |
|---|---|---|---|
| Input gốc | Theo kích thước đầu vào | Kiểu phần tử hoặc độ dài văn bản | Có cần sau tiền xử lý không? |
| Trạng thái chính | Tích các chiều | Kiểu trạng thái | Toàn thuật toán hay một giai đoạn? |
| Container phụ | Theo số mục được thêm | Tính cả khóa, giá trị, quản lý | Có mục cũ chưa xóa không? |
| Bản sao | Số phần tử được sao chép | Theo phần tử thật | Có chồng với bản gốc không? |
| Đệ quy | Độ sâu đang hoạt động | Khung gọi và dữ liệu riêng | Đỉnh sâu nhất |
| Input/output đệm | Số byte hoặc chuỗi đang giữ | Theo biểu diễn | Có chồng với bảng chính không? |

Thay các câu mơ hồ như “chắc khoảng vài MB” bằng một phép tính có giả thiết. Nếu chi phí container không biết chính xác, ghi đó là phần cần kiểm tra thay vì coi nó bằng 0.

Sau đó tìm giai đoạn có tổng cao nhất. Có thể đó là lúc sắp xếp bản sao, lúc hàng đợi đạt đỉnh hoặc lúc nối tất cả chuỗi output, không phải lúc thuật toán vừa kết thúc.

## 4. Cấp phát gián tiếp do sao chép

### 4.1. Truyền container theo giá trị

```cpp
long long evaluate(std::vector<long long> values);
```

Khi gọi với một vector hiện có theo cách tạo bản sao, hàm có vùng phần tử riêng. Nếu bản gốc chứa một triệu long long, riêng phần dữ liệu của bản sao có thể thêm khoảng 8 triệu byte theo giả thiết 8 byte mỗi phần tử.

Nếu chỉ cần đọc:

```cpp
long long evaluate(const std::vector<long long>& values);
```

Nếu hàm cần sửa dữ liệu gốc, dùng giao diện cho phép sửa và nói rõ tác dụng. Nếu cần bản sao độc lập, giữ bản sao có mục đích và tính nó trong dự toán. Không bỏ bản sao bằng mọi giá nếu thuật toán thật sự cần bảo toàn đầu vào.

### 4.2. Vòng lặp phạm vi có thể sao chép cả hàng

```cpp
for (auto row : table) {
    // row là một bản sao của hàng nếu phần tử table là vector.
}
```

Nếu chỉ đọc, có thể dùng:

```cpp
for (const auto& row : table) {
    // Đọc hàng gốc.
}
```

Với bản sao từng hàng, các bản sao thường không cùng tồn tại qua mọi lượt, nhưng một hàng tạm vẫn chồng với toàn bảng. Tổng thời gian sao chép cũng cần tính riêng.

Nếu mỗi hàng chứa nhiều chuỗi hoặc đối tượng có vùng cấp phát riêng, một phép sao chép có thể kéo theo nhiều cấp phát con. Kích thước đối tượng quản lý hàng không mô tả đủ công việc ấy.

### 4.3. Trả về theo giá trị không luôn là sao chép toàn bộ

Không kết luận mọi hàm trả vector theo giá trị đều tạo thêm một bản sao đầy đủ sống lâu. Ngôn ngữ và cách viết có thể cho phép loại bỏ sao chép hoặc di chuyển dữ liệu.

Ngược lại, gán từ một đối tượng nguồn còn phải giữ nguyên có thể thật sự tạo bản sao. Cần xem thao tác và vòng đời thực tế, không chỉ đếm số tên biến.

Nếu muốn dùng di chuyển để chuyển quyền sở hữu, hiểu rằng trạng thái của nguồn sau đó không còn được dùng như bản dữ liệu cũ trừ các thao tác hợp lệ đã được xác định. Không thay copy bằng move trong một thuật toán vẫn cần truy cập nguồn như trước.

### 4.4. Chuỗi con và chuỗi nối có thể có vùng riêng

Tạo nhiều substring bằng bản sao có thể giữ các phần văn bản trùng lặp với chuỗi gốc. Nối lặp bằng cách tạo một chuỗi mới từ toàn bộ tiền tố cũ có thể phát sinh cả vùng cũ và vùng mới ở cùng giai đoạn.

Một view không sở hữu có thể tránh bản sao trong một số thiết kế, nhưng nó phụ thuộc vòng đời nguồn. Nếu nguồn bị hủy hoặc thay đổi làm mất hiệu lực vùng được nhìn, tiết kiệm bộ nhớ đã đi kèm lỗi truy cập.

Chọn cách lưu dựa trên nhu cầu giữ nội dung, thời gian tồn tại và thao tác cần làm. Không coi “không sao chép” là một lý do đủ để bỏ qua tính hợp lệ.

## 5. size nhỏ không có nghĩa dung lượng đang giữ nhỏ

### 5.1. size và capacity của vector

Vùng phần tử được cấp phát của vector liên quan tới capacity, không chỉ size. Một vector từng có nhiều phần tử rồi clear có thể còn giữ dung lượng để tái sử dụng.

```cpp
values.clear();
```

xóa các phần tử nhưng không tự làm capacity về 0. Điều này có lợi nếu tiếp tục dùng lại, nhưng vẫn cần tính vùng nhớ còn giữ trong bộ nhớ đỉnh.

`shrink_to_fit()` là một yêu cầu giảm dung lượng mà thư viện không bắt buộc thực hiện. Không dựa vào nó như một bảo đảm tuyệt đối rằng bộ nhớ toàn tiến trình sẽ giảm ngay sau câu lệnh.

### 5.2. Cấp phát lại có thể tạo đỉnh tạm

Khi tăng vùng lưu, một cài đặt có thể cần vùng cũ và vùng mới trong quá trình chuyển phần tử. Nếu chương trình sát giới hạn, chỉ tính dung lượng cuối cùng có thể bỏ sót mức cao trong lúc chuyển.

Reserve một giới hạn đã biết có thể giảm các lần tăng vùng, nhưng reserve quá lớn lại cấp phát dư. Chỉ yêu cầu dung lượng có cơ sở từ ràng buộc và số mục thật sự cần lưu.

Không dùng reserve thay resize rồi truy cập các phần tử chưa tồn tại. Capacity chuẩn bị vùng lưu, không làm các chỉ số từ 0 tới capacity−1 tự trở thành phần tử hợp lệ.

### 5.3. Hủy đối tượng khác với số đo bộ nhớ giảm ngay

Khi một đối tượng cục bộ ra khỏi phạm vi, tài nguyên nó sở hữu được giải phóng theo quy tắc của đối tượng. Bộ cấp phát hoặc môi trường có thể tiếp tục giữ vùng đã được trả để tái sử dụng, nên chỉ số quan sát của tiến trình chưa chắc giảm tức thì theo cùng số byte.

Phân tích vòng đời vẫn cần thiết để biết vùng nào còn có thể truy cập hợp lệ và vùng nào không còn cần. Khi dùng phép đo, đọc chỉ số đang xem: hiện tại, đỉnh hoặc một cách tổng hợp khác.

Không lấy việc số đo chưa giảm làm bằng chứng chắc chắn một biến vẫn còn sống; cũng không lấy việc ra khỏi phạm vi làm lời bảo đảm bộ nhớ đỉnh trước đó đã được xóa khỏi lịch sử đo.

## 6. Container và số trạng thái phát sinh

### 6.1. Cấu trúc theo nút có chi phí ngoài khóa và giá trị

Một map hoặc set có thể giữ con trỏ, thông tin quản lý và chi phí cấp phát theo nút. Bảng băm còn có vùng tổ chức bucket và các chi phí phụ thuộc cài đặt.

Không dự toán một map có một triệu khóa chỉ bằng một triệu lần kích thước khóa cộng kích thước giá trị. Ngược lại, không mặc định mọi cấu trúc thưa đều đắt hơn mảng dày: nếu chỉ rất ít trạng thái xuất hiện, cấu trúc thưa có thể tiết kiệm nhiều.

So sánh bằng số trạng thái thật sự có thể xuất hiện và chi phí mỗi trạng thái. Độ lớn của miền tiềm năng không bằng số mục được tạo, nhưng số mục cũng không nhất thiết nhỏ chỉ vì ví dụ mẫu nhỏ.

### 6.2. Danh sách cạnh có thể lưu nhiều bản ghi hơn số cạnh đề cho

Đồ thị vô hướng thường lưu hai bản ghi kề cho mỗi cạnh. Nếu vừa giữ danh sách cạnh gốc vừa xây danh sách kề, hai biểu diễn có thể cùng tồn tại.

Một bản ghi gồm int và long long có thể có phần đệm căn chỉnh. Cần xem sizeof của kiểu thực tế trong môi trường, không luôn cộng kích thước trường rồi coi đó là dung lượng chính xác.

Đối với nhiều danh sách vector nhỏ, còn có đối tượng quản lý cho từng danh sách và dung lượng dự trữ. Mô tả O(n+m) hữu ích về tốc độ tăng nhưng chưa trả lời đủ bài toán byte khi giới hạn chặt.

### 6.3. Hàng đợi ưu tiên có thể giữ cả trạng thái cũ

Một cách cài tìm đường có thể thêm bản ghi khoảng cách mới rồi chỉ bỏ qua bản cũ khi lấy ra. Khi đó số mục đang giữ không tự bị chặn bởi đúng một bản ghi cho mỗi đỉnh.

Phải phân tích số lần cập nhật và số lần push của cài đặt. Nếu bộ nhớ theo m thay vì chỉ n, một đồ thị nhiều cạnh có thể gây đỉnh lớn hơn dự đoán dựa trên số đỉnh.

Giải pháp như thay chính sách cập nhật hoặc dùng cấu trúc khác cần bảo toàn tính đúng và chi phí thao tác. Không xóa bản ghi tùy ý vì trông như “quá nhiều” mà chưa biết bản ghi nào có thể bỏ.

### 6.4. Đánh dấu quá muộn có thể đưa trùng vào hàng đợi

Trong BFS thông thường, đánh dấu đã phát hiện ngay khi đưa một đỉnh vào hàng đợi giúp mỗi đỉnh chỉ được thêm một lần. Nếu để tới lúc lấy ra mới đánh dấu, nhiều đỉnh trước đó có thể cùng đưa lại nó vào hàng đợi.

Đỉnh bộ nhớ có thể khác đáng kể khi nhiều đường cùng tới một đỉnh. Cần kiểm tra đúng quy tắc phát hiện của thuật toán đang dùng, không áp một cách đánh dấu chung cho mọi thuật toán có trạng thái nhiều chiều.

### 6.5. Đệ quy giữ trạng thái đang hoạt động

Mỗi lời gọi đang hoạt động có dữ liệu phục vụ tiếp tục và quay về. Nếu mỗi mức còn giữ một bản sao vector hoặc một mảng cục bộ lớn, chi phí tăng theo cả độ sâu và dữ liệu mỗi mức.

Tổng số lần gọi không giống số lần gọi cùng tồn tại. Với cây dạng đường, độ sâu có thể bằng n; với cây cân bằng, nhỏ hơn nhiều.

Ngăn xếp tường minh giúp kiểm soát vùng lưu ở một số bài, nhưng vẫn phải chứa đủ trạng thái. Đổi đệ quy sang một vector không tự biến bộ nhớ thành O(1).

## 7. Ví dụ chính: chi phí nhỏ nhất qua một lưới

### 7.1. Đề bài và dữ kiện

Cho lưới h hàng và w cột, mỗi ô có chi phí nguyên không âm. Đi từ ô `(1,1)` tới `(h,w)`, mỗi bước chỉ sang phải hoặc xuống dưới. Chi phí đường đi là tổng chi phí tất cả ô đã đi qua, gồm cả ô đầu và ô cuối.

Hãy in chi phí nhỏ nhất.

Giới hạn minh họa:

```text
1 ≤ h,w ≤ 5000
0 ≤ cost[row][column] ≤ 10⁹
Có đúng một bộ dữ liệu.
Giới hạn bộ nhớ giả định: 128 MiB.
```

Đầu vào gồm h, w rồi h×w số theo thứ tự từng hàng. Đầu ra là một số nguyên. Không có ô cấm và không yêu cầu in đường đi.

Ca tự kiểm tra:

```text
Input
3 4
1 3 1 5
2 1 1 2
4 2 1 1

Output
7
```

Một đường đạt 7 đi qua các ô `(1,1)`, `(2,1)`, `(2,2)`, `(2,3)`, `(3,3)`, `(3,4)` với chi phí `1+2+1+1+1+1`.

Các ràng buộc bộ nhớ ở đây dùng cho ví dụ học tập, không mô tả một đề nền tảng cụ thể. Việc chạy trong thời gian cho phép còn cần được phân tích và đo nếu có ngân sách thời gian riêng.

### 7.2. Bảng đầy đủ đúng nhưng quá lớn

Đặt:

```text
dp[row][column] = chi phí nhỏ nhất để tới ô này.
```

Mỗi ô trừ ô đầu có thể đến từ phía trên hoặc bên trái:

```text
dp[row][column]
    = min(dp[row−1][column], dp[row][column−1])
      + cost[row][column].
```

Nếu lưu bảng chi phí int kích thước `5000×5000` và bảng dp long long kích thước `5001×5001`, phần dữ liệu thuần là:

| Cấu trúc | Phép tính | Byte |
|---|---|---:|
| Lưới chi phí | `5000×5000×4` | 100.000.000 |
| Bảng DP có ô đệm | `5001×5001×8` | 200.080.008 |
| Tổng | Cộng hai vùng trên | 300.080.008 |

Riêng hai bảng đã vượt 134.217.728 byte của 128 MiB. Chi phí vector hàng, cấp phát, bộ đệm và môi trường còn chưa được tính.

Đây là nguyên nhân rõ theo thiết kế, không cần thử cấp phát bảng lớn rồi chờ lỗi. Đổi vài biến đếm sang kiểu nhỏ hơn không giải quyết phần chi phối này.

### 7.3. Không thể tùy tiện giảm DP xuống int

Mọi đường chỉ đi phải và xuống có đúng `h+w−1` ô. Chi phí đường có thể tới:

```text
(5000+5000−1) × 10⁹ = 9 999 000 000 000.
```

Giá trị này không vừa số nguyên có dấu 32 bit. Dùng long long cho DP là có căn cứ. Muốn giảm bộ nhớ, cần bỏ những trạng thái không còn dùng, thay vì làm miền số không đủ.

### 7.4. Chỉ hàng trước và phần đã xử lý của hàng hiện tại còn cần

Khi duyệt theo hàng từ trái sang phải:

- Trước khi cập nhật cột j, dp[j] đang là kết quả ở hàng trước, cùng cột.
- dp[j−1] đã là kết quả ở hàng hiện tại, cột bên trái.
- Chi phí ô hiện tại được đọc và dùng ngay.

Có thể ghi đè dp[j] bằng kết quả mới. Không cần giữ các hàng DP cũ hơn hoặc lưới chi phí đã đọc xong.

Một vector w+1 phần tử long long ở w = 5000 cần:

```text
5001 × 8 = 40 008 byte
```

cho vùng phần tử. Đây là giảm từ bảng hai chiều sang O(w) và bỏ cả dữ liệu đầu vào đã dùng. Bộ nhớ toàn tiến trình còn có phần quản lý và nhập xuất, nhưng cấu trúc chính đã nhỏ hơn rất nhiều.

### 7.5. Cài đặt C++17 đọc tuần tự

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int rows, columns;
    cin >> rows >> columns;

    const long long INF = numeric_limits<long long>::max() / 4;
    vector<long long> dp(columns + 1, INF);

    for (int row = 1; row <= rows; ++row) {
        for (int column = 1; column <= columns; ++column) {
            long long cost;
            cin >> cost;

            if (row == 1 && column == 1) {
                dp[column] = cost;
            } else {
                dp[column] = min(dp[column], dp[column - 1]) + cost;
            }
        }
    }

    cout << dp[columns] << '\n';
    return 0;
}
```

Cột đệm dp[0] luôn là INF. Ở hàng đầu, các vị trí chưa tính cũng là INF, nên chỉ đường từ bên trái có giá trị hữu hạn. Ở cột đầu của các hàng sau, chỉ ô phía trên có giá trị hữu hạn.

Mọi ô đều tới được trong lưới không có ô cấm. Vì vậy, trừ ô đầu đã xử lý riêng, ít nhất một trong hai nguồn là giá trị đường hợp lệ. Chương trình không cần cộng cost vào một giá trị min bằng INF.

INF lớn hơn mọi chi phí đường hợp lệ theo cận đã chứng minh. Cộng cost vào giá trị hữu hạn cũng nằm trong cận đường đi, vừa long long. Nếu đổi bài để có ô cấm, cần xử lý trạng thái không tới được và phân tích lại trước khi cộng.

### 7.6. Vì sao việc nén không đổi đáp án?

Chứng minh bằng thứ tự các ô. Tại ô đầu, dp[1] được đặt đúng chi phí bắt đầu. Giả sử các kết quả đã tính đúng theo thứ tự duyệt.

Ở một ô khác:

- Mọi đường hợp lệ tới ô phải đến từ trên hoặc trái.
- Hai nguồn này được giữ đúng trong dp[column] và dp[column−1] trước khi ghi đè.
- Lấy chi phí nhỏ hơn rồi cộng chi phí ô xét đầy đủ hai khả năng của bước cuối.

Kết quả mới vì vậy đúng. Ghi đè phần phía trên không làm mất thông tin tương lai cần: các cột bên phải của hàng hiện tại chỉ cần ô vừa tính ở bên trái; hàng sau sẽ cần chính giá trị hàng hiện tại.

Thuật toán cần O(hw) thời gian và O(w) bộ nhớ theo dữ liệu. Đọc tuần tự phù hợp vì chỉ in giá trị tối ưu. Nếu cần dựng một đường đi, phải thiết kế thêm thông tin hoặc phương pháp khôi phục và tính lại tài nguyên; bản một hàng hiện tại chưa tự cung cấp đường đi.

## 8. Đo có mục tiêu để kiểm tra dự toán

### 8.1. Chọn ca nhắm vào đỉnh

Các dạng ca cần cân nhắc:

- Mọi chiều của bảng gần giới hạn.
- Đồ thị có số cạnh hoặc số cập nhật lớn theo miền hợp lệ.
- Cây dạng đường để tạo đệ quy sâu.
- Các trạng thái khiến hàng đợi hoặc tập kết quả chưa giảm sớm.
- Một bộ lớn rồi bộ nhỏ nếu có nhiều bộ trong cùng chương trình.
- Giai đoạn tạo bản sao hoặc chuyển vùng trong khi bản gốc còn sống.

Với ví dụ lưới, h = w = 5000 kiểm tra dung lượng theo kích thước. Lưới toàn 0 có đáp án 0; lưới toàn `10⁹` có đáp án `(h+w−1)×10⁹`. Hai ca có đáp án bằng công thức, thuận tiện kiểm tra kiểu và giá trị mà không cần một bản DP đầy đủ quá lớn.

Các mã trong bài là hướng dẫn; bài học không tuyên bố đã chạy, đo đỉnh bộ nhớ hoặc nhận verdict trên một hệ thống chấm.

### 8.2. Ghi cả giai đoạn và chỉ số đo

Một bản ghi nên có:

```text
Phiên bản mã và môi trường:
Ca đầu vào hoặc cách sinh:
Kích thước, số mục và kiểu của cấu trúc chính:
Giai đoạn dự đoán có đỉnh:
Chỉ số bộ nhớ quan sát và công cụ:
Giới hạn hệ thống cần đáp ứng:
Khác biệt đã biết giữa cách đo cục bộ và hệ thống:
```

Đo sau khi chương trình đã giải phóng bảng có thể bỏ lỡ đỉnh trước đó nếu công cụ chỉ báo mức hiện tại. Ngược lại, một chỉ số đỉnh sẽ không tự giảm khi bảng được hủy. Hiểu đúng chỉ số trước khi so sánh.

Nếu thêm công cụ kiểm tra bộ nhớ hoặc hành vi không xác định, bản chạy có thể có chi phí bổ sung. Ghi cấu hình ấy riêng, không coi con số thu được là số của bản nộp với cấu hình khác.

### 8.3. sizeof không nhìn sâu vào mọi cấp phát

`sizeof(vector<T>)` chỉ đo đối tượng quản lý, không gồm vùng chứa phần tử. `sizeof` một cấu trúc có string cũng không tự cộng vùng ký tự được cấp phát riêng của từng string.

Có thể dùng capacity và sizeof phần tử để dự toán một vùng vector, rồi bổ sung dữ liệu động bên trong phần tử nếu có. Đối với các ngôn ngữ quản lý đối tượng, cũng phải hiểu phép đo container có bao gồm các đối tượng được tham chiếu hay không.

Không trộn kích thước nông của một đối tượng với đỉnh bộ nhớ toàn chương trình trong báo cáo.

## 9. Sửa theo nguồn chi phí, rồi kiểm tra lại tính đúng

### 9.1. Thứ tự xem xét hữu ích

1. Bỏ dữ liệu không cần giữ sau khi xử lý.
2. Bỏ bản sao ngoài ý muốn và kiểm tra giao diện hàm.
3. Nén trạng thái dựa trên quan hệ phụ thuộc đã chứng minh.
4. Chọn biểu diễn phù hợp với số mục và thao tác thật.
5. Kiểm soát dung lượng dự trữ và số trạng thái được thêm.
6. Chọn kiểu nhỏ hơn chỉ khi cận giá trị cho phép.
7. Xem lại thuật toán nếu số trạng thái bản chất vẫn quá lớn.

Đây là hướng phân tích, không phải thứ tự bắt buộc cho mọi lỗi. Nếu bảng n² đã vượt hàng trăm lần giới hạn, có thể cần thay mô hình trạng thái ngay.

### 9.2. Tiết kiệm bộ nhớ có thể đổi chi phí thời gian

Tính lại một giá trị thay vì lưu nó có thể giảm bộ nhớ nhưng tăng thời gian. Cấu trúc thưa có thể giảm số ô nhưng thêm chi phí băm hoặc so sánh. Lưu liên tục có thể rẻ hơn quản lý nhiều nút nhưng khó hỗ trợ thao tác động cần thiết.

Phân tích cả hai sau thay đổi. Một bản hết MLE nhưng TLE vẫn chưa hoàn thành mục tiêu của lời giải.

Trong ví dụ lưới, nén một hàng không làm tăng số trạng thái tính: mỗi ô vẫn xử lý một lần. Đây là một thay đổi có lợi rõ theo quan hệ phụ thuộc, nhưng không được mở rộng tự động sang DP cần toàn bộ lịch sử.

### 9.3. Chạy lại ca có thể lộ thông tin bị mất

Sau nén DP, kiểm tra ô đầu, một hàng, một cột và trường hợp hai hướng cho giá trị khác nhau. Nếu cập nhật sai thứ tự, bản tiết kiệm có thể đọc một trạng thái đã bị ghi đè không đúng ý nghĩa.

Sau đổi container, kiểm tra phần tử trùng và thứ tự. Sau bỏ bản sao, kiểm tra dữ liệu gốc có bị sửa ngoài dự kiến không. Sau giảm kiểu, kiểm tra giá trị lớn nhất và giá trị trung gian.

Không xem mức bộ nhớ thấp là bằng chứng tính đúng. Hai yêu cầu cần được xác nhận riêng.

## 10. Bài tập tự đối chiếu

1. Một vector có size bằng 0 sau clear có nhất thiết không còn giữ vùng phần tử không?
2. Vì sao nhận một vector lớn theo giá trị có thể tạo MLE dù hàm chỉ thêm vài biến cục bộ?
3. Khi duyệt bảng bằng `for (auto row : table)`, phần cấp phát nào có thể phát sinh gián tiếp?
4. Một hàng đợi ưu tiên dùng bản ghi mới cho mỗi lần cập nhật có nhất thiết chỉ chứa một mục cho mỗi đỉnh không?
5. Vì sao không giảm DP của ví dụ lưới xuống int để tiết kiệm một nửa bộ nhớ?
6. Trước khi cập nhật dp[column] trong bản một hàng, nó đang biểu diễn hàng nào? dp[column−1] biểu diễn hàng nào?
7. Nếu đề yêu cầu in đường đi, vì sao chưa thể kết luận toàn bộ lời giải mới vẫn dùng đúng O(w) bộ nhớ như mã hiện tại?
8. Một công cụ báo bộ nhớ đỉnh không giảm sau khi hủy bảng. Điều ấy có chứng minh bảng vẫn tồn tại không?

### Gợi ý đối chiếu

1. Không. Capacity có thể vẫn được giữ để tái sử dụng.
2. Bản sao vùng phần tử có thể cùng tồn tại với bản gốc, tạo đỉnh lớn hơn dự toán chỉ nhìn biến bên trong hàm.
3. Bản sao mỗi hàng, và có thể cả các dữ liệu động bên trong các phần tử của hàng.
4. Không. Bản cũ có thể còn nằm trong cấu trúc tới lúc được lấy ra và bỏ qua; phải tính theo chính sách push và cập nhật.
5. Chi phí đường có thể gần `10¹³`, vượt miền số nguyên có dấu 32 bit.
6. dp[column] là ô cùng cột ở hàng trước; dp[column−1] đã là ô bên trái ở hàng hiện tại.
7. Cần thêm thiết kế khôi phục và dữ liệu liên quan. Mã chỉ giữ đủ thông tin cho giá trị cuối, không giữ mọi lựa chọn trước đó.
8. Không. Đỉnh là mức cao nhất đã từng ghi nhận, không phải mức còn sống tại thời điểm hiện tại.

Khi nhận MLE, hãy chuyển câu “chương trình dùng O(n)” thành một bảng vùng nhớ, số mục và vòng đời cụ thể. Tìm đúng đỉnh, bỏ thông tin không còn cần theo một lập luận rõ, rồi kiểm tra lại cả đáp án lẫn thời gian của bản đã sửa.