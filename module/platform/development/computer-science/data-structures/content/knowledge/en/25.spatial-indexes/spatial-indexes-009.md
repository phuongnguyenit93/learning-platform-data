# So sánh phân chia điểm với phân chia vùng dữ liệu

Chỉ mục không gian sắp xếp dữ liệu theo tọa độ để trả lời các truy vấn như tìm điểm trong một khu vực, tìm đối tượng gần nhất hoặc tìm những hình học giao với một vùng. Nếu không có chỉ mục, chương trình thường phải kiểm tra lần lượt toàn bộ dữ liệu, khiến một truy vấn có thể tốn thời gian tuyến tính theo số đối tượng.

Có hai cách tổ chức thường gặp: **phân chia dựa trên điểm** (point-based partitioning) và **phân chia dựa trên vùng** (region-based partitioning). Khác biệt cốt lõi nằm ở cách tạo ranh giới phân hoạch:

- Phân chia điểm lấy tọa độ của các điểm dữ liệu làm cơ sở đặt đường chia.
- Phân chia vùng bắt đầu từ một miền không gian và chia miền đó thành các ô hoặc vùng con theo quy tắc hình học.

Hai cách này là chiến lược tổ chức chỉ mục, không đơn thuần là phân biệt dữ liệu đầu vào có kiểu điểm hay kiểu đa giác. Một hệ thống có thể dùng dữ liệu điểm với cả hai chiến lược; dữ liệu đường hoặc vùng còn cần xử lý thêm phần hình học mở rộng.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. Chỉ mục không gian là một ứng dụng của tư duy đó: ta chọn cách phân hoạch, cấu trúc nút và quy tắc truy vấn dựa trên dạng dữ liệu cũng như thao tác cần tối ưu.

## 1. Bài toán và khái niệm chung

Giả sử mỗi bản ghi có vị trí hai chiều **(x, y)**. Với dữ liệu địa lý, vị trí có thể có thêm độ cao hoặc nhiều thành phần tọa độ khác. Các truy vấn không gian phổ biến gồm:

- **Truy vấn phạm vi:** tìm tất cả điểm nằm trong hình chữ nhật hoặc đa giác đã cho.
- **Truy vấn lân cận:** tìm điểm gần một vị trí truy vấn nhất, hoặc tìm tất cả điểm trong bán kính cho trước.
- **Truy vấn giao nhau:** tìm đường, vùng hoặc hộp bao có giao với một hình học truy vấn.
- **Truy vấn chứa:** xác định đối tượng nào chứa một điểm hoặc một vùng khác.

Một chỉ mục thường lưu thêm thông tin về miền không gian mà mỗi nút hoặc ô đại diện. Khi truy vấn, chương trình dùng thông tin này để loại bỏ nhanh những nhánh chắc chắn không thể chứa kết quả. Phần dữ liệu còn lại là **ứng viên**; với hình học phức tạp, chương trình vẫn cần kiểm tra chính xác để loại các ứng viên không thật sự thỏa điều kiện.

Ví dụ, truy vấn hình chữ nhật chỉ cần xét những nhánh có miền giao với hình chữ nhật đó. Nếu miền của một nhánh hoàn toàn nằm ngoài truy vấn, có thể bỏ qua toàn bộ nhánh mà không kiểm tra từng điểm bên trong.

## 2. Phân chia dựa trên điểm

Trong phân chia dựa trên điểm, các điểm dữ liệu quyết định vị trí của một hoặc nhiều đường chia. Một nút có thể lưu một điểm đại diện; tọa độ của điểm đó được dùng làm ngưỡng để chia tập dữ liệu hoặc miền tìm kiếm thành các phần.

### 2.1. Cây k-d

Cây k-d (k-dimensional tree) là ví dụ điển hình. Với dữ liệu hai chiều, mỗi nút chọn một trục để chia:

1. Ở độ sâu chẵn, nút có thể chia theo trục **x**; ở độ sâu lẻ, chia theo trục **y**.
2. Nút chọn một điểm và dùng tọa độ trên trục đang xét làm ngưỡng.
3. Các điểm có tọa độ nhỏ hơn ngưỡng đi về một nhánh; các điểm còn lại đi về nhánh kia. Quy tắc xử lý điểm có tọa độ bằng ngưỡng phải nhất quán.
4. Các tầng tiếp theo tiếp tục chia theo trục luân phiên hoặc theo lịch chọn trục đã định.

Mỗi đường chia là một siêu phẳng vuông góc với trục được chọn. Trong hai chiều, đường chia theo **x** là đường thẳng đứng; đường chia theo **y** là đường nằm ngang.

Ví dụ, nút chứa điểm **C(4, 4)** và chia theo trục **x** có thể đưa các điểm có **x < 4** sang trái, các điểm có **x >= 4** sang phải. Hai nhánh tương ứng với hai nửa mặt phẳng. Ở tầng tiếp theo, mỗi nhánh có thể được chia theo **y**.

Để cây cân bằng, cách dựng phổ biến là chọn điểm có tọa độ trung vị trên trục đang chia. Nếu mỗi lần chia đều tách tập điểm thành hai phần có kích thước gần bằng nhau, chiều cao cây thường ở mức **O(log n)**. Nếu chọn điểm tùy tiện hoặc chèn dữ liệu theo một thứ tự bất lợi, cây có thể lệch và cao đến **O(n)**.

### 2.2. Point quadtree

Point quadtree cũng dùng tọa độ của điểm để tạo ranh giới, nhưng mỗi nút chia mặt phẳng thành bốn góc phần tư. Với nút chứa điểm **(x0, y0)**, hai đường đi qua tọa độ **x0** và **y0** tạo ra bốn vùng: tây nam, tây bắc, đông nam và đông bắc. Mỗi vùng có một nhánh con tương ứng.

Điểm mới được đưa xuống nhánh phù hợp dựa trên vị trí của nó so với điểm tại nút. Vì vị trí đường chia phụ thuộc vào điểm được chèn, thứ tự chèn có thể ảnh hưởng mạnh đến hình dạng cây. Dữ liệu được chèn gần như theo một hướng có thể tạo ra cây rất sâu.

### 2.3. Bất biến và đặc điểm

Với cây k-d, bất biến quan trọng là mọi điểm trong một cây con phải thỏa tất cả ràng buộc phân hoạch từ các nút tổ tiên. Chẳng hạn, nếu nhánh trái của nút gốc có điều kiện **x < 4**, không điểm nào trong toàn bộ nhánh đó được vi phạm điều kiện này. Với point quadtree, mỗi điểm trong cây con phải thuộc đúng góc phần tư được xác định bởi điểm chia ở tổ tiên.

Ưu điểm:

- Ranh giới được đặt theo dữ liệu, nên cây có thể thích nghi với phân bố điểm.
- Khi cây cân bằng, việc tìm kiếm và loại bỏ nhánh không liên quan thường hiệu quả.
- Cây k-d hỗ trợ tốt các truy vấn phạm vi và truy vấn láng giềng trong không gian có số chiều thấp.
- Không cần tạo trước một lưới ô phủ kín toàn bộ miền tọa độ.

Hạn chế:

- Cây dễ mất cân bằng nếu chọn điểm chia hoặc thứ tự chèn không phù hợp.
- Chèn và xóa động có thể làm cấu trúc lệch; một số cách triển khai cần dựng lại một phần cây.
- Khi số chiều tăng cao, nhiều nhánh có thể trở thành ứng viên và lợi ích cắt tỉa giảm.
- Điểm trùng tọa độ đòi hỏi quy tắc phụ, chẳng hạn so sánh thêm mã định danh, gom điểm trùng vào cùng nút hoặc lưu danh sách tại nút.

## 3. Phân chia dựa trên vùng

Phân chia dựa trên vùng bắt đầu từ một miền không gian xác định, chẳng hạn hình chữ nhật bao phủ toàn bộ khu vực cần lập chỉ mục. Miền được chia thành các ô con theo quy tắc hình học. Ranh giới có thể được đặt trước hoặc được tạo bằng cách chia đôi miền hiện tại; vị trí các điểm không trực tiếp quyết định tọa độ đường chia.

### 3.1. Lưới đều

Lưới đều (regular grid) chia miền thành các ô có kích thước cố định. Với gốc lưới **(xmin, ymin)**, chiều rộng ô **w** và chiều cao ô **h**, chỉ số ô chứa điểm **(x, y)** có thể được tính bằng:

~~~text
column = floor((x - xmin) / w)
row    = floor((y - ymin) / h)
~~~

Phép tính này giúp ánh xạ một điểm vào ô trong thời gian hằng số. Mỗi ô lưu danh sách các điểm hoặc tham chiếu đến các đối tượng thuộc ô đó. Khi truy vấn một hình chữ nhật, chỉ cần xét các ô giao với hình chữ nhật rồi lọc các đối tượng bên trong các ô ấy.

Lưới phù hợp khi miền tọa độ và độ phân giải mong muốn đã biết, đồng thời các thao tác thêm điểm diễn ra thường xuyên. Tuy nhiên, kích thước ô ảnh hưởng trực tiếp đến hiệu quả:

- Ô quá lớn chứa nhiều điểm, khiến mỗi truy vấn phải kiểm tra nhiều ứng viên.
- Ô quá nhỏ làm tăng số ô cần quản lý và số ô mà một truy vấn lớn phải đi qua.
- Nếu điểm tập trung ở một khu vực, một số ô có thể rất đông trong khi phần lớn ô trống.

Có thể lưu lưới dày bằng mảng khi số ô vừa phải, hoặc dùng bảng băm ánh xạ tọa độ ô sang danh sách điểm để chỉ cấp phát những ô đang có dữ liệu.

### 3.2. Region quadtree

Region quadtree cũng chia miền thành bốn vùng con, nhưng đường chia đi qua trung điểm của vùng hiện tại, không đi qua tọa độ của một điểm dữ liệu. Mỗi vùng có thể được chia tiếp khi số điểm vượt ngưỡng, mật độ quá cao hoặc cần đạt độ phân giải nhất định.

Một vùng hình chữ nhật được chia thành bốn phần:

~~~text
+-------------+-------------+
| Tây Bắc     | Đông Bắc    |
|             |             |
+-------------+-------------+
| Tây Nam     | Đông Nam    |
|             |             |
+-------------+-------------+
~~~

Quá trình chia có thể dừng khi vùng chứa không quá số điểm cho phép, khi cạnh vùng nhỏ hơn độ phân giải tối thiểu hoặc khi đạt độ sâu tối đa. Các vùng rỗng có thể được giữ dưới dạng nút rỗng hoặc không cần tạo nút con, tùy cách cài đặt.

Region quadtree thích nghi với mật độ dữ liệu bằng cách chia sâu hơn ở khu vực đông điểm. Dù quyết định có chia tiếp hay không có thể dựa trên số điểm trong vùng, vị trí đường chia vẫn được xác định bởi hình học của vùng: các đường đi qua trung điểm.

### 3.3. Bất biến và đặc điểm

Với lưới hoặc region quadtree, các ô con phải phủ đúng vùng cha và phần bên trong của chúng không chồng lấn. Cần có quy ước biên rõ ràng để một điểm nằm trên đường chia chỉ thuộc một ô. Một quy ước thường dùng là các khoảng nửa kín, ví dụ **[xmin, xmax)** và **[ymin, ymax)**, với cách xử lý riêng cho biên ngoài cùng.

Ưu điểm:

- Cấu trúc vùng dễ giải thích và dễ xác định ô chứa một điểm.
- Lưới đều cho phép ánh xạ tọa độ sang ô nhanh, thuận tiện khi thêm dữ liệu.
- Region quadtree phân giải thích nghi: vùng đông điểm được chia nhỏ, vùng thưa có thể giữ ở mức thô.
- Các ô tạo thành đơn vị tự nhiên để phân vùng công việc, lưu trữ hoặc xử lý song song.

Hạn chế:

- Lưới đều có thể phân bố tải không đều khi dữ liệu tập trung ở một số khu vực.
- Truy vấn lớn có thể giao với rất nhiều ô; ô nhỏ làm tăng chi phí duyệt ô.
- Region quadtree có thể phát triển sâu khi nhiều điểm nằm sát nhau; cần giới hạn độ sâu hoặc xử lý điểm trùng.
- Với đường hoặc đa giác kéo qua nhiều ô, một đối tượng có thể cần được tham chiếu từ nhiều ô. Khi truy vấn phải loại kết quả trùng lặp.

## 4. Ví dụ trên cùng một tập điểm

Xét sáu điểm trong miền tọa độ **[0, 10) × [0, 10)**:

| Điểm | Tọa độ |
|---|---|
| A | (1, 2) |
| B | (2, 7) |
| C | (4, 4) |
| D | (7, 3) |
| E | (8, 8) |
| F | (9, 1) |

### 4.1. Dùng cây k-d

Chọn **C(4, 4)** làm điểm gốc và chia theo trục **x**. Các điểm có **x < 4** đi vào cây con trái, gồm A và B; các điểm có **x > 4** đi vào cây con phải, gồm D, E và F. Sau đó, mỗi cây con tiếp tục chia theo trục **y**.

Ranh giới đầu tiên là đường thẳng **x = 4**. Nó được đặt theo tọa độ của điểm C. Nếu tập điểm thay đổi đáng kể, việc chọn lại các điểm trung vị có thể tạo ra một cây cân bằng hơn.

### 4.2. Dùng lưới vùng

Chia miền thành bốn ô bằng nhau với đường **x = 5** và **y = 5**. Các điểm được gán vào ô theo vị trí:

| Ô | Miền tọa độ | Điểm |
|---|---|---|
| Tây Nam | [0, 5) × [0, 5) | A, C |
| Tây Bắc | [0, 5) × [5, 10) | B |
| Đông Nam | [5, 10) × [0, 5) | D, F |
| Đông Bắc | [5, 10) × [5, 10) | E |

Các đường **x = 5** và **y = 5** được xác định bởi cách chia miền thành bốn phần, không phụ thuộc vào vị trí của A, B, C, D, E hay F. Nếu một điểm được thêm vào, lưới vẫn giữ nguyên ranh giới.

### 4.3. Cùng một truy vấn phạm vi

Giả sử cần tìm điểm trong hình chữ nhật **0 ≤ x ≤ 3** và **0 ≤ y < 5**.

- Với cây k-d, hình chữ nhật truy vấn nằm hoàn toàn về phía **x < 4**. Có thể bỏ qua cây con phải tại nút gốc, rồi kiểm tra các điểm còn lại ở cây con trái. A thỏa điều kiện; B bị loại vì **y = 7**.
- Với lưới, hình chữ nhật chỉ giao với ô Tây Nam. Ta đọc A và C trong ô đó rồi kiểm tra chính xác tọa độ; A thỏa điều kiện, còn C bị loại vì **x = 4**.

Hai chỉ mục trả về cùng kết quả, nhưng cách cắt tỉa khác nhau. Cây k-d dùng ranh giới gắn với điểm chia; lưới dùng ranh giới cố định của ô. Với một truy vấn khác, số nhánh hoặc số ô phải kiểm tra có thể thay đổi.

## 5. So sánh trực tiếp

| Tiêu chí | Phân chia dựa trên điểm | Phân chia dựa trên vùng |
|---|---|---|
| Cơ sở đặt ranh giới | Tọa độ của điểm đại diện hoặc giá trị tọa độ lấy từ dữ liệu | Miền không gian, kích thước ô và quy tắc chia vùng |
| Ví dụ | Cây k-d, point quadtree | Lưới đều, region quadtree |
| Hình dạng phân hoạch | Cây k-d tạo các nửa không gian; point quadtree chia theo điểm thành bốn vùng | Các ô phủ miền; quadtree chia vùng cha thành bốn vùng con |
| Khả năng thích nghi | Phụ thuộc cách chọn điểm chia và cân bằng cây | Lưới đều không thích nghi; region quadtree có thể chia sâu ở vùng đông |
| Thêm điểm | Có thể phải đi qua cây; thứ tự chèn ảnh hưởng hình dạng cây | Tính ô chứa điểm rồi thêm vào danh sách của ô |
| Phân bố lệch | Cây có thể mất cân bằng nếu điểm chia không tốt | Lưới có thể có ô quá đông; quadtree có thể chia sâu ở vùng tập trung |
| Truy vấn phạm vi | Cắt tỉa cây bằng các ràng buộc phân hoạch | Duyệt các ô giao với vùng truy vấn rồi lọc ứng viên |
| Bộ nhớ | Lưu nút, điểm chia và thông tin cây; không cần lưu mọi ô của miền | Lưu ô hoặc nút vùng; lưới dày có thể tốn chỗ cho ô rỗng |
| Dữ liệu mở rộng | Cần quy tắc lưu hình học theo miền hoặc hộp bao | Đối tượng có thể xuất hiện trong nhiều ô và cần loại trùng |

Không có chiến lược nào luôn nhanh hơn. Hiệu quả phụ thuộc vào phân bố dữ liệu, kích thước và hình dạng truy vấn, số chiều, tỷ lệ cập nhật và giới hạn bộ nhớ.

## 6. Độ phức tạp và các thao tác chính

Ký hiệu **n** là số điểm, **k** là số kết quả truy vấn và **c** là số ô được truy cập. Các mức dưới đây là mô hình thường gặp; dữ liệu lệch, số chiều cao hoặc cách cài đặt cụ thể có thể làm kết quả xấu hơn.

### Cây k-d và point quadtree

- **Dựng cây k-d:** có thể đạt **O(n log n)** khi chọn trung vị hiệu quả ở mỗi tầng. Nếu sắp xếp lại toàn bộ tập con ở từng tầng, cách dựng đơn giản có thể tốn **O(n log² n)**.
- **Tìm kiếm hoặc chèn:** thường khoảng **O(log n)** khi cây cân bằng và số chiều thấp; trường hợp xấu có thể là **O(n)** khi cây lệch.
- **Truy vấn phạm vi:** trong hai chiều, cây k-d cân bằng thường có mức tham khảo **O(√n + k)** cho truy vấn trực giao; trường hợp xấu vẫn có thể phải xét **O(n)** điểm.
- **Tìm láng giềng gần nhất:** thường cắt tỉa được nhiều nhánh trong không gian ít chiều, nhưng trường hợp xấu vẫn là **O(n)**. Khi số chiều tăng, cắt tỉa thường kém hiệu quả.
- **Xóa:** phức tạp hơn chèn vì phải giữ các ràng buộc phân hoạch. Một cách triển khai có thể dựng lại cây con bị ảnh hưởng.

Với point quadtree, thời gian đi xuống cây phụ thuộc chiều cao **h**: thao tác có thể tốn **O(h)**. Cây cân bằng có chiều cao nhỏ, nhưng thứ tự chèn bất lợi có thể khiến **h** tiến gần **n**.

### Lưới đều và region quadtree

- **Ánh xạ một điểm vào ô lưới:** **O(1)** khi kích thước ô và gốc lưới đã biết.
- **Thêm điểm vào ô:** thường **O(1)** nếu danh sách của ô hỗ trợ thêm cuối danh sách và không cần xử lý phụ.
- **Truy vấn lưới:** chi phí gồm duyệt **c** ô giao truy vấn và kiểm tra các ứng viên trong các ô đó. Có thể biểu diễn gần đúng là **O(c + m)**, với **m** là số ứng viên phải kiểm tra; trường hợp xấu vẫn là **O(n)**.
- **Region quadtree:** nếu độ sâu cây là **d**, việc định vị vùng thường tốn **O(d)**, sau đó cộng chi phí kiểm tra các điểm hoặc đối tượng ứng viên. Độ sâu phụ thuộc độ phân giải tối đa và tiêu chí chia.
- **Bộ nhớ lưới:** lưới dày cần bộ nhớ theo tổng số ô, kể cả ô rỗng; lưới thưa có thể dùng bảng băm để chỉ lưu ô có dữ liệu.

Các con số này không nên được so sánh tách rời. Ví dụ, một lưới có thể định vị ô trong **O(1)** nhưng vẫn chậm nếu ô chứa quá nhiều điểm. Một cây có chiều cao **O(log n)** cũng chưa bảo đảm truy vấn láng giềng nhanh nếu nhiều miền con vẫn có khoảng cách tối thiểu gần như nhau so với điểm truy vấn.

## 7. Chọn chiến lược nào?

**Ưu tiên cây k-d** khi dữ liệu là điểm, số chiều thấp, cần truy vấn phạm vi hoặc láng giềng và có thể xây dựng cây cân bằng. Cách chọn điểm trung vị giúp hạn chế cây lệch. Nếu dữ liệu cập nhật liên tục, cần cân nhắc chi phí tái cân bằng hoặc dựng lại.

**Ưu tiên lưới đều** khi miền tọa độ và độ phân giải có thể xác định trước, thao tác thêm điểm diễn ra thường xuyên và mật độ dữ liệu không quá chênh lệch. Lưới cũng hữu ích khi cần gom dữ liệu theo ô để xử lý theo khu vực.

**Ưu tiên region quadtree** khi mật độ điểm thay đổi mạnh theo vị trí. Cấu trúc này có thể chia nhỏ khu vực đông dữ liệu trong khi giữ vùng thưa ở mức lớn, nhờ đó tránh phải dùng một kích thước ô rất nhỏ cho toàn miền.

**Cân nhắc cấu trúc khác cho hình học mở rộng.** Đường, đa giác và vùng thường chiếm một miền diện tích thay vì một tọa độ đơn. R-tree và các biến thể như R*-tree tổ chức các hộp bao tối thiểu (minimum bounding rectangles) theo nhiều tầng. Các hộp bao ở cùng tầng có thể chồng lấn, nên R-tree là chỉ mục phân cấp theo vùng bao chứ không phải một phép chia miền thành các ô con rời nhau như region quadtree. Đây thường là lựa chọn phù hợp hơn khi cần tìm các hình học giao nhau.

Trước khi chọn, hãy trả lời bốn câu hỏi:

1. Dữ liệu chủ yếu là điểm hay là đường, đa giác và vùng có kích thước?
2. Truy vấn cần tối ưu là truy vấn phạm vi, tìm láng giềng hay kiểm tra giao nhau?
3. Phân bố điểm đồng đều hay tập trung thành cụm?
4. Dữ liệu được nạp một lần rồi đọc nhiều, hay được thêm và xóa liên tục?

## 8. Các bất biến cần bảo vệ khi cài đặt

### Quy tắc biên và điểm trùng

Một điểm nằm đúng trên đường chia phải được gán theo một quy tắc duy nhất. Chẳng hạn, với cây k-d, mọi điểm có tọa độ bằng ngưỡng có thể được đưa sang nhánh phải; với lưới, có thể dùng khoảng nửa kín để mỗi điểm thuộc đúng một ô. Nếu quy tắc không nhất quán giữa lúc thêm và lúc truy vấn, chỉ mục có thể bỏ sót kết quả.

Nếu nhiều điểm có cùng tọa độ, không nên để phép so sánh tạo ra vòng lặp chèn hoặc làm mất điểm. Có thể lưu một danh sách điểm tại cùng vị trí, hoặc dùng thêm khóa phụ ổn định như mã bản ghi.

### Phạm vi vùng và tính đầy đủ

Với region quadtree, hợp của bốn vùng con phải bằng đúng vùng cha và phần trong của các vùng con không được chồng lấn. Với cây k-d, mọi điểm trong cây con phải tiếp tục thỏa các điều kiện từ tất cả nút tổ tiên. Đây là các bất biến cốt lõi để truy vấn cắt tỉa mà không làm mất kết quả hợp lệ.

### Đối tượng chiếm nhiều ô

Một điểm chỉ thuộc một ô theo quy ước gán ô. Ngược lại, một đường hoặc đa giác có thể giao với nhiều ô. Nếu lưu tham chiếu đối tượng trong từng ô giao nhau, truy vấn cần loại các mã đối tượng đã gặp hoặc hợp nhất kết quả trước khi trả về. Sau bước lấy ứng viên, hãy kiểm tra lại quan hệ hình học chính xác để tránh trả về đối tượng chỉ có hộp bao giao truy vấn nhưng bản thân hình học không giao.

### Hệ tọa độ và khoảng cách

Không nên mặc định khoảng cách Euclid trên kinh độ, vĩ độ luôn phản ánh đúng khoảng cách địa lý. Với dữ liệu địa lý, cần chọn hệ tọa độ và phép đo phù hợp với khu vực cũng như yêu cầu chính xác. Nếu dùng phép chiếu phẳng, phải hiểu giới hạn biến dạng của phép chiếu; nếu dùng tọa độ cầu, bước tính cận khoảng cách để cắt tỉa cũng phải phù hợp.

### Cân bằng và cập nhật

Theo dõi chiều cao cây, số điểm trung bình trong ô và tỷ lệ ô rỗng giúp phát hiện cấu trúc đang hoạt động kém. Khi phân bố dữ liệu thay đổi, có thể cần dựng lại cây k-d, chia tiếp một vùng của quadtree hoặc điều chỉnh kích thước ô lưới. Việc cập nhật phải duy trì cùng quy tắc phân hoạch mà truy vấn đang sử dụng.

## 9. Kết luận

Phân chia dựa trên điểm đặt ranh giới theo tọa độ của các điểm dữ liệu; cây k-d và point quadtree là những ví dụ tiêu biểu. Phân chia dựa trên vùng chia một miền hình học thành các ô; lưới đều và region quadtree là những ví dụ phổ biến. Cây k-d có thể thích nghi với dữ liệu khi được cân bằng tốt, lưới đều đơn giản và nhanh khi ánh xạ điểm vào ô, còn region quadtree thích nghi với mật độ không gian không đồng đều.

Khi thiết kế chỉ mục, hãy xác định loại truy vấn cần tối ưu, phân bố dữ liệu và nhịp độ cập nhật trước. Sau đó kiểm tra bất biến phân hoạch, quy tắc biên và chi phí bộ nhớ. Đó là cách áp dụng tư duy chọn cấu trúc dữ liệu theo thao tác và độ phức tạp vào bài toán không gian.
