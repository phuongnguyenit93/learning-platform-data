# Mảng liên tiếp, chuỗi và dữ liệu có kích thước thay đổi

## 1. Dữ liệu được tổ chức thế nào khi chương trình chạy?

Một chương trình thường xử lý nhiều giá trị cùng loại, văn bản, dữ liệu nhận từ mạng hoặc nội dung có độ dài chỉ biết sau khi chạy. Cách tổ chức những dữ liệu này trong bộ nhớ ảnh hưởng trực tiếp đến cách tính địa chỉ, tốc độ truy cập, chi phí cấp phát, độ an toàn và vòng đời của dữ liệu.

**Mảng liên tiếp (contiguous array)** đặt các phần tử trong một vùng nhớ liên tục theo thứ tự. **Chuỗi (string)** biểu diễn văn bản dưới dạng một dãy ký tự hoặc byte theo một quy ước mã hóa. **Dữ liệu có kích thước thay đổi (variable-size data)** là dữ liệu mà dung lượng cần thiết có thể tăng, giảm hoặc chỉ được biết khi chương trình đang chạy.

Bài thuộc chương **Biểu diễn dữ liệu** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime ở đây là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Vì vậy, bài tập trung vào cách bố trí bộ nhớ và cơ chế thực thi tổng quát; tên kiểu dữ liệu, API cấp phát và quy tắc quản lý bộ nhớ cụ thể có thể khác giữa các nền tảng.

Sau bài này, người học có thể:

- Giải thích cách mảng liên tiếp được ánh xạ vào địa chỉ bộ nhớ.
- Tính địa chỉ phần tử từ địa chỉ cơ sở, chỉ số và stride.
- Phân biệt bố trí một chiều, nhiều chiều và các dạng lưu trữ không liên tiếp.
- So sánh những cách biểu diễn chuỗi phổ biến.
- Phân biệt độ dài, dung lượng và sức chứa của buffer/mảng động.
- Hiểu việc tăng dung lượng, tái cấp phát và ảnh hưởng đến địa chỉ phần tử.
- Nhận diện rủi ro về bounds, overflow, ownership, lifetime và fragmentation.

## 2. Mảng liên tiếp là gì?

Mảng liên tiếp là một tập hợp phần tử được đặt trong vùng địa chỉ liên tục, các phần tử có cùng kích thước lưu trữ theo cách bố trí đã chọn. Nếu phần tử đầu tiên bắt đầu tại địa chỉ cơ sở base, phần tử thứ hai nằm sau phần tử thứ nhất một stride, phần tử thứ ba nằm sau hai stride, v.v.

~~~text
Địa chỉ tăng dần  ---->

base
  |
  v
+---------+---------+---------+---------+
| phần tử | phần tử | phần tử | phần tử |
|    0    |    1    |    2    |    3    |
+---------+---------+---------+---------+
     stride    stride    stride
~~~

Stride là khoảng cách byte từ đầu một phần tử đến đầu phần tử kế tiếp. Với kiểu dữ liệu có kích thước cố định và bố trí thông thường, stride thường bằng kích thước lưu trữ của phần tử, bao gồm padding nếu có.

### 2.1. Công thức tính địa chỉ

Với mảng đánh chỉ số từ 0, địa chỉ phần tử tại chỉ số i có thể tính bằng:

\[
address(i) = base + i \times stride
\]

Nếu mảng có chỉ số bắt đầu tại L thay vì 0, công thức tổng quát là:

\[
address(i) = base + (i-L) \times stride
\]

Ví dụ: mảng số nguyên có địa chỉ cơ sở 0x1000 và mỗi phần tử chiếm 4 byte. Địa chỉ phần tử thứ 3 theo chỉ số bắt đầu từ 0 là:

\[
0x1000 + 3 \times 4 = 0x100C
\]

Phép tính này giải thích vì sao truy cập một phần tử mảng theo chỉ số thường có thể thực hiện trong thời gian hằng số: hệ thống tính địa chỉ trực tiếp từ chỉ số và stride, không cần đi qua các phần tử trước.

### 2.2. Kích thước vùng nhớ

Với N phần tử và stride S, dung lượng vùng phần tử cơ bản là:

\[
size = N \times S
\]

Phép nhân này cần được kiểm tra overflow khi N hoặc S đến từ đầu vào hay dữ liệu có thể thay đổi. Nếu kết quả bị tràn, chương trình có thể cấp phát vùng nhỏ hơn yêu cầu rồi ghi vượt vùng nhớ.

Dung lượng vùng nhớ thực tế có thể còn chịu ảnh hưởng của căn chỉnh, metadata của allocator, padding đầu/cuối và cách cấp phát. Công thức trên mô tả phần dữ liệu mảng theo bố trí liên tiếp đơn giản.

## 3. Vì sao mảng liên tiếp có thể truy cập nhanh?

Mảng liên tiếp có một số đặc tính hữu ích:

- **Truy cập theo chỉ số trực tiếp:** địa chỉ được tính từ base, index và stride.
- **Tính cục bộ không gian (spatial locality):** khi truy cập một phần tử, các phần tử lân cận thường nằm gần nhau trong bộ nhớ.
- **Ít chi phí theo dõi từng phần tử:** không cần một con trỏ riêng giữa mỗi phần tử như danh sách liên kết.
- **Dễ truyền theo khối:** một vùng liên tục có thể phù hợp với thao tác sao chép, đọc/ghi hoặc xử lý theo lô.

CPU thường đưa dữ liệu theo cache line vào cache. Nếu chương trình duyệt mảng theo thứ tự liên tiếp, nhiều phần tử kế tiếp có thể đã nằm trong cache sau lần nạp đầu, giúp giảm số lần truy cập bộ nhớ chậm hơn.

Tuy nhiên, **liên tiếp không đảm bảo mọi truy cập đều nhanh**. Truy cập ngẫu nhiên trên mảng rất lớn có thể gây cache miss; nhiều luồng truy cập cùng vùng dữ liệu có thể tranh chấp; stride lớn hoặc bố trí không phù hợp có thể làm giảm hiệu quả cache. Hiệu năng phụ thuộc kích thước dữ liệu, mẫu truy cập, CPU và hệ thống bộ nhớ.

### 3.1. Mảng liên tiếp và danh sách liên kết

| Đặc điểm | Mảng liên tiếp | Danh sách liên kết |
| --- | --- | --- |
| Bố trí | Phần tử nằm liên tục, theo stride. | Mỗi nút có thể ở vị trí khác nhau và chứa liên kết tới nút khác. |
| Truy cập phần tử thứ i | Thường tính trực tiếp từ chỉ số. | Thường phải đi qua các nút trước đó. |
| Chèn/xóa giữa vùng | Có thể cần dịch chuyển nhiều phần tử. | Có thể chỉ cần đổi liên kết sau khi tìm được vị trí. |
| Tính cục bộ cache | Thường tốt khi duyệt tuần tự. | Có thể kém hơn do nút phân tán. |
| Chi phí phụ | Có thể có dung lượng dự trữ và chi phí tăng vùng. | Có thêm liên kết và chi phí cấp phát từng nút. |

Không có cấu trúc nào tốt nhất cho mọi tình huống. Nếu cần truy cập ngẫu nhiên theo chỉ số và duyệt tuần tự, mảng thường phù hợp. Nếu cần chèn/xóa thường xuyên ở nhiều vị trí và đã có tham chiếu đến nút, cấu trúc liên kết có thể thuận tiện hơn.

## 4. Stride, alignment và padding của phần tử

Kích thước phần tử trong mảng không phải lúc nào cũng bằng tổng kích thước các trường logic. Một cấu trúc có thể có padding để đáp ứng alignment. Khi đó stride là khoảng cách giữa hai phần tử liên tiếp, có thể lớn hơn tổng số byte nội dung trường.

Ví dụ minh họa: một phần tử có trường 1 byte và trường 4 byte, trường thứ hai cần căn chỉnh 4 byte:

~~~text
Offset trong một phần tử:
0       : trường A (1 byte)
1..3    : padding (3 byte)
4..7    : trường B (4 byte)

Tổng kích thước / stride ví dụ: 8 byte
~~~

Nếu mảng có 10 phần tử, vùng dữ liệu cơ bản cần 10 × 8 = 80 byte. Địa chỉ phần tử thứ i được tính theo stride 8 byte, không phải 5 byte.

Trong một số hệ thống, mảng có thể có stride tùy chỉnh, chẳng hạn một vùng chứa các bản ghi được căn theo cache line hoặc một ma trận lưu theo lát. Vì vậy khi xử lý dữ liệu nhị phân, cần dùng đúng stride do định dạng hoặc API quy định.

## 5. Mảng nhiều chiều

Mảng hai chiều có thể được biểu diễn như các hàng và cột, nhưng khi đặt trong bộ nhớ tuyến tính, hệ thống phải quy định thứ tự lưu.

### 5.1. Row-major

Trong bố trí **row-major**, các phần tử của cùng một hàng nằm liên tiếp, rồi đến hàng kế tiếp. Đây là một quy ước phổ biến:

~~~text
Ma trận 2 x 3:

[ a00  a01  a02 ]
[ a10  a11  a12 ]

Bộ nhớ:
a00, a01, a02, a10, a11, a12
~~~

Với chỉ số bắt đầu từ 0, số cột là C, stride phần tử là S, địa chỉ tại hàng r và cột c:

\[
address(r,c) = base + (r \times C + c) \times S
\]

### 5.2. Column-major

Trong bố trí **column-major**, các phần tử cùng cột nằm liên tiếp trước khi chuyển sang cột kế:

~~~text
Ma trận 2 x 3:

[ a00  a01  a02 ]
[ a10  a11  a12 ]

Bộ nhớ:
a00, a10, a01, a11, a02, a12
~~~

Với R là số hàng:

\[
address(r,c) = base + (c \times R + r) \times S
\]

### 5.3. Mẫu duyệt ảnh hưởng hiệu năng

Nếu dữ liệu được lưu row-major, duyệt theo từng hàng thường tận dụng locality tốt hơn duyệt theo từng cột. Với column-major, điều ngược lại thường đúng.

| Bố trí | Duyệt liên tiếp thường thuận lợi |
| --- | --- |
| Row-major | Tăng cột trước, rồi sang hàng tiếp theo. |
| Column-major | Tăng hàng trước, rồi sang cột tiếp theo. |

Đây là lý do thuật toán cùng độ phức tạp có thể có hiệu năng khác nhau khi đổi thứ tự vòng lặp. Ngoài ra, một “mảng nhiều chiều” trong một runtime có thể là một khối liên tục, hoặc là mảng các tham chiếu đến các hàng/vùng con riêng biệt. Không thể suy ra bố trí vật lý chỉ từ cú pháp chỉ số hai chiều.

## 6. Mảng cố định và mảng có thể thay đổi kích thước

Mảng cố định có số phần tử được xác định khi tạo vùng chứa hoặc khi thiết lập cấu trúc dữ liệu. Mảng động cho phép số phần tử thay đổi trong lúc chạy.

| Đặc điểm | Mảng cố định | Mảng động |
| --- | --- | --- |
| Số phần tử | Không đổi trong vòng đời vùng chứa. | Có thể tăng hoặc giảm. |
| Dung lượng | Được xác định khi tạo. | Có thể tăng theo chính sách cấp phát. |
| Khi thêm phần tử vượt chỗ | Không thể thêm nếu không tạo vùng mới. | Có thể cần cấp phát vùng lớn hơn và chuyển dữ liệu. |
| Địa chỉ phần tử | Thường ổn định trong vòng đời vùng chứa. | Có thể thay đổi khi tái cấp phát. |
| Chi phí quản lý | Đơn giản hơn nếu kích thước đã biết. | Cần theo dõi length/capacity và chính sách tăng vùng. |

Mảng động thường được triển khai bằng một vùng liên tiếp có dung lượng dự trữ. Khi số phần tử vượt capacity, runtime hoặc thư viện cấp phát vùng mới, sao chép/di chuyển dữ liệu và cập nhật địa chỉ cơ sở.

## 7. Length, capacity và allocated size

Ba khái niệm này thường bị nhầm:

- **Length (độ dài/số phần tử hiện có):** số phần tử hợp lệ mà cấu trúc đang chứa.
- **Capacity (sức chứa):** số phần tử có thể chứa trong vùng đã cấp phát trước khi cần mở rộng.
- **Allocated size (dung lượng đã cấp):** số byte thực tế được dành cho vùng dữ liệu, có thể bao gồm phần dự trữ và overhead tùy cách đo.

Ví dụ:

~~~text
Mảng động:

Length   = 5 phần tử
Capacity = 8 phần tử

+----+----+----+----+----+----+----+----+
| 10 | 20 | 30 | 40 | 50 | -- | -- | -- |
+----+----+----+----+----+----+----+----+
  <------ phần tử đang dùng ------>
  <----------- vùng capacity ----------->
~~~

Năm ô đầu chứa phần tử hợp lệ; ba ô còn lại là dung lượng dự trữ. Chúng không nhất thiết chứa dữ liệu có ý nghĩa và không được coi là phần tử hợp lệ nếu length vẫn là 5.

Khi thêm phần tử thứ sáu, cấu trúc có thể sử dụng chỗ dự trữ mà không cần cấp phát lại. Khi thêm phần tử thứ chín, cần mở rộng nếu capacity hiện tại là 8.

## 8. Mở rộng mảng động và tái cấp phát

Khi mảng động hết capacity, hệ thống có thể:

1. Tính capacity mới theo chính sách tăng.
2. Yêu cầu allocator cấp vùng mới đủ lớn.
3. Sao chép hoặc di chuyển các phần tử đang dùng sang vùng mới.
4. Cập nhật base address và capacity.
5. Giải phóng vùng cũ nếu allocator và mô hình sở hữu cho phép.

~~~mermaid
flowchart TD
    A["Mảng hiện tại<br/>length = capacity"]
    B["Yêu cầu thêm phần tử"]
    C["Tính capacity mới"]
    D["Cấp vùng nhớ mới"]
    E["Chuyển dữ liệu hiện có"]
    F["Cập nhật base và capacity"]
    G["Tiếp tục thêm phần tử"]
    A --> B --> C --> D --> E --> F --> G
~~~

Không phải lần mở rộng nào cũng bắt buộc di chuyển dữ liệu: allocator có thể mở rộng vùng tại chỗ nếu có không gian phù hợp. Nhưng chương trình phải giả định rằng địa chỉ có thể thay đổi nếu API không cam kết ổn định.

### 8.1. Chiến lược tăng capacity

Một chiến lược phổ biến là tăng theo hệ số nhân, chẳng hạn capacity mới gần gấp đôi capacity cũ. Nếu capacity tăng theo cấp số nhân, việc thêm một phần tử thường có chi phí nhỏ, còn những lần mở rộng hiếm hơn có thể phải sao chép nhiều phần tử.

Với chiến lược tăng hình học, thao tác append vào cuối thường có chi phí **amortized O(1)** trong một chuỗi dài thao tác, dù một lần append riêng lẻ có thể mất O(n) khi phải di chuyển n phần tử. Hệ số tăng cụ thể không cố định; nó là quyết định của runtime/thư viện và có thể cân bằng giữa bộ nhớ dư với số lần cấp phát.

### 8.2. Địa chỉ và tham chiếu có thể mất hiệu lực

Nếu mảng được chuyển sang vùng mới, con trỏ/tham chiếu tới phần tử trong vùng cũ có thể không còn hợp lệ. Điều này đặc biệt quan trọng khi:

- Một thành phần giữ địa chỉ phần tử sau khi mảng được mở rộng.
- Một buffer được chia sẻ với thiết bị hoặc API bên ngoài.
- Một slice/view đang trỏ vào vùng dữ liệu cũ.
- Một luồng khác đang đọc dữ liệu trong lúc luồng thứ nhất thay đổi capacity.

Sau thao tác có khả năng tái cấp phát, cần dùng địa chỉ/tham chiếu mới theo hợp đồng của API. Không nên lưu địa chỉ phần tử rồi mặc định nó tồn tại vĩnh viễn.

## 9. Chuỗi là dữ liệu gì?

Chuỗi biểu diễn văn bản, nhưng trong bộ nhớ nó có thể được tổ chức theo nhiều cách. Cần phân biệt:

- **Byte:** đơn vị lưu trữ.
- **Code unit:** đơn vị mã hóa của một encoding.
- **Code point:** mã điểm Unicode đại diện cho một giá trị trong bảng mã.
- **Grapheme cluster:** nhóm ký tự mà người đọc thường cảm nhận như một ký tự hiển thị.

Trong UTF-8, một code point có thể được mã hóa bằng từ 1 đến 4 byte. Vì vậy, số byte của chuỗi không nhất thiết bằng số code point hoặc số ký tự người dùng nhìn thấy. Một ký tự hiển thị cũng có thể gồm nhiều code point kết hợp.

Ví dụ, một chuỗi có 5 code point không nhất thiết dài 5 byte trong UTF-8. Khi tính offset, dung lượng mạng hoặc kích thước buffer, cần xác định đang đo byte, code unit, code point hay grapheme.

## 10. Những cách biểu diễn chuỗi phổ biến

### 10.1. Chuỗi kết thúc bằng sentinel

Một cách biểu diễn phổ biến là lưu dãy byte liên tiếp và dùng một giá trị đặc biệt để đánh dấu kết thúc, ví dụ byte 0 (NUL):

~~~text
'C'  'a'  't'  NUL
43   61   74   00   (hex minh họa)
~~~

Với cách này, độ dài thường được tìm bằng cách quét cho đến sentinel. Ưu điểm là không cần trường length riêng nếu quy ước sentinel luôn hợp lệ; nhược điểm là việc tìm độ dài cần O(n), và dữ liệu nhị phân có thể chứa chính giá trị sentinel.

Nếu byte 0 có thể xuất hiện trong nội dung, chuỗi kết thúc NUL không thể biểu diễn trực tiếp toàn bộ dữ liệu mà không có quy ước escape hoặc lớp đóng gói khác. Đây là lý do cần phân biệt **chuỗi văn bản** với **buffer byte tổng quát**.

### 10.2. Chuỗi có trường length

Một cách khác là lưu độ dài tường minh cùng nội dung:

~~~text
+--------+-----------------------------+
| length | bytes                       |
+--------+-----------------------------+
|   3    | 43 61 74                    |
+--------+-----------------------------+
~~~

Độ dài có thể được lưu trong header, metadata của đối tượng hoặc một trường riêng. Cách này cho phép nội dung chứa byte 0 và lấy độ dài trong thời gian hằng số nếu trường length sẵn có.

Đổi lại, mọi thao tác sửa nội dung phải cập nhật length đúng; khi nhận dữ liệu từ bên ngoài cần kiểm tra length không vượt dung lượng thực tế và không gây overflow khi tính offset.

### 10.3. Con trỏ, length và capacity

Một mô tả chuỗi hoặc buffer động có thể gồm:

~~~text
descriptor:
    data_pointer -> vùng byte
    length       -> số byte đang dùng
    capacity     -> số byte vùng đã cấp
~~~

Đây là dạng biểu diễn khái niệm thường gặp ở string/buffer có thể thay đổi. Descriptor có thể nằm riêng khỏi vùng byte. Khi vùng byte được tái cấp phát, data_pointer phải được cập nhật; length và capacity cũng phải duy trì bất biến.

### 10.4. Slice hoặc view

Slice/view là mô tả một đoạn của vùng dữ liệu gốc, thường gồm địa chỉ bắt đầu và độ dài, đôi khi kèm stride hoặc metadata khác. Nó có thể tránh sao chép nội dung khi chỉ cần quan sát một phần chuỗi hoặc mảng.

Đổi lại, view thường phụ thuộc vòng đời vùng dữ liệu gốc. Nếu vùng gốc bị giải phóng, thay đổi hoặc tái cấp phát, view có thể trở thành không hợp lệ hoặc nhìn thấy nội dung khác. Một view không mặc nhiên sở hữu dữ liệu mà nó tham chiếu.

## 11. Chuỗi văn bản và encoding

Một chuỗi byte chỉ có thể được diễn giải đúng thành văn bản khi biết encoding. Nếu bên gửi mã hóa UTF-8 còn bên nhận diễn giải theo một encoding khác, nội dung có thể bị sai dù byte được truyền nguyên vẹn.

### 11.1. Byte length khác character count

Ví dụ khái niệm:

| Nội dung | Số code point | Số byte UTF-8 |
| --- | ---: | ---: |
| A | 1 | 1 |
| é (dạng một code point) | 1 | 2 |
| € | 1 | 3 |
| Một ký hiệu ngoài BMP | 1 | 4 |

Một ký tự có dấu cũng có thể được biểu diễn bằng ký tự cơ sở cộng dấu kết hợp, tức nhiều code point. Do đó, ngay cả số code point cũng không luôn bằng số ký tự hiển thị.

Khi cắt chuỗi theo byte offset, phải tránh cắt giữa một chuỗi byte mã hóa nhiều byte nếu mục tiêu là giữ văn bản hợp lệ. Khi giới hạn độ dài đầu vào, cần nói rõ giới hạn tính theo byte hay theo ký tự hiển thị.

### 11.2. Null byte và dữ liệu nhị phân

Buffer byte có thể chứa mọi giá trị từ 0 đến 255. Nếu dùng API chuỗi kết thúc NUL để xử lý buffer nhị phân, byte 0 ở giữa dữ liệu có thể bị hiểu nhầm là điểm kết thúc. Hãy dùng API nhận độ dài tường minh cho dữ liệu nhị phân.

Một tệp ảnh, gói mạng hoặc vùng mã hóa không nên được xem là chuỗi văn bản chỉ vì nó được lưu trong một vùng byte liên tiếp. **Kiểu dữ liệu logic và cách lưu byte là hai khái niệm khác nhau.**

## 12. Dữ liệu có kích thước thay đổi

Nhiều loại dữ liệu chỉ biết kích thước sau khi nhận đầu vào hoặc xử lý:

- Nội dung tệp có độ dài không cố định.
- Chuỗi do người dùng nhập.
- Gói mạng và payload.
- Danh sách kết quả truy vấn.
- Buffer giải mã hoặc nén.
- Ảnh có kích thước do metadata đầu vào quyết định.
- Cấu trúc lồng nhau có số phần tử thay đổi.

Một chương trình có thể cấp phát bộ nhớ động khi cần, sử dụng pool/arena có dung lượng định trước hoặc xử lý dữ liệu theo từng khối (streaming) mà không giữ toàn bộ nội dung trong RAM.

### 12.1. Heap và allocator

Trong mô hình có heap, runtime hoặc thư viện quản lý bộ nhớ có thể yêu cầu allocator cấp một vùng đủ kích thước. Allocator theo dõi những vùng đã cấp và còn trống, đáp ứng yêu cầu cấp phát/giải phóng và có thể quản lý metadata riêng.

Kích thước yêu cầu của ứng dụng không nhất thiết bằng chính xác dung lượng vật lý allocator dành ra. Allocator có thể làm tròn theo lớp kích thước, alignment hoặc metadata; vùng lớn có thể được cấp theo cơ chế riêng. Vì vậy, số byte payload và mức tiêu thụ bộ nhớ thực tế có thể khác nhau.

### 12.2. Arena, pool và vùng nhớ theo vòng đời

Ngoài cấp phát từng đối tượng, một số runtime dùng:

- **Arena/region:** cấp nhiều đối tượng từ một vùng; giải phóng cả vùng khi hoàn tất một giai đoạn.
- **Object pool:** tái sử dụng các khối có kích thước tương tự để giảm chi phí cấp phát lặp.
- **Ring buffer:** vùng liên tiếp dùng theo vòng, phù hợp luồng dữ liệu tuần tự với quy tắc producer/consumer.
- **Streaming/chunking:** xử lý dữ liệu theo từng khối nhỏ, tránh giữ toàn bộ nội dung lớn cùng lúc.

Các cách này có thể giảm overhead và phân mảnh trong workload phù hợp, nhưng đòi hỏi quản lý vòng đời và giới hạn dung lượng chính xác. Ví dụ, dữ liệu được cấp trong arena không thể được giải phóng riêng lẻ theo cách thông thường nếu arena chỉ hỗ trợ giải phóng toàn vùng.

## 13. Tăng dung lượng buffer và xử lý luồng dữ liệu

Một buffer nhận dữ liệu mạng có thể chưa biết tổng kích thước từ đầu. Có một số chiến lược:

| Chiến lược | Cách hoạt động | Ưu/nhược điểm |
| --- | --- | --- |
| **Cấp trước theo giới hạn** | Cấp vùng có dung lượng tối đa đã biết. | Đơn giản, nhưng có thể lãng phí hoặc từ chối dữ liệu lớn hơn giới hạn. |
| **Tăng dần** | Khi vùng gần đầy, cấp vùng lớn hơn và chuyển dữ liệu. | Linh hoạt, nhưng có chi phí tái cấp phát và có thể invalidated pointer/view. |
| **Chunked buffer** | Lưu dữ liệu thành nhiều khối riêng. | Tránh di chuyển toàn bộ dữ liệu, nhưng truy cập tuần tự/ghép khối phức tạp hơn. |
| **Streaming** | Xử lý từng phần rồi giải phóng hoặc chuyển tiếp. | Giảm RAM, nhưng thuật toán phải hỗ trợ xử lý theo dòng và trạng thái từng phần. |

Không nên để buffer tăng không giới hạn theo dữ liệu do bên ngoài gửi. Cần giới hạn kích thước, kiểm tra length, timeout và chính sách khi vượt ngưỡng để tránh cạn bộ nhớ.

### 13.1. Ring buffer

Ring buffer sử dụng vùng cố định và hai vị trí logic thường gọi là head/tail. Khi con trỏ đến cuối vùng, nó quay về đầu nếu còn chỗ theo quy tắc hàng đợi.

~~~text
Vùng ring buffer:
+----+----+----+----+----+----+
| A  | B  | C  |    |    |    |
+----+----+----+----+----+----+
  ^              ^
 tail           head

Khi đến cuối, vị trí tiếp theo quay về đầu vùng.
~~~

Ring buffer hữu ích cho luồng dữ liệu tuần tự như nhận gói, âm thanh hoặc sự kiện. Nếu có nhiều producer/consumer hoặc nhiều luồng, cần cơ chế đồng bộ và quy tắc phân biệt đầy/rỗng; chỉ có hai chỉ số head/tail không tự đảm bảo an toàn đồng thời.

## 14. Ownership, lifetime và địa chỉ của dữ liệu

Khi dữ liệu được cấp phát động hoặc được nhiều thành phần tham chiếu, cần biết **ai chịu trách nhiệm quản lý vùng nhớ** và **vùng nhớ còn hợp lệ đến khi nào**.

- **Ownership:** thành phần nào có trách nhiệm sở hữu và giải phóng dữ liệu.
- **Lifetime:** khoảng thời gian vùng dữ liệu còn hợp lệ để truy cập.
- **Borrow/reference/view:** tham chiếu đến dữ liệu mà không nhất thiết sở hữu nó.
- **Reallocation:** thay vùng lưu trữ, có thể làm thay đổi địa chỉ cơ sở.

Các vấn đề thường gặp:

| Lỗi | Ý nghĩa |
| --- | --- |
| **Memory leak** | Vùng nhớ không còn cần nhưng vẫn không được giải phóng hoặc thu hồi. |
| **Use-after-free** | Truy cập vùng nhớ sau khi vùng đó đã được giải phóng/tái sử dụng. |
| **Dangling pointer/view** | Tham chiếu vẫn tồn tại nhưng vùng đích không còn hợp lệ. |
| **Double free** | Cùng một vùng bị giải phóng nhiều lần trong mô hình yêu cầu giải phóng đúng một lần. |
| **Buffer overrun/underrun** | Ghi hoặc đọc vượt ranh giới vùng dữ liệu hợp lệ. |
| **Data race** | Nhiều luồng truy cập dữ liệu dùng chung mà không có đồng bộ phù hợp, trong đó có ít nhất một thao tác ghi. |

Một API trả về view của mảng động có thể rất hiệu quả vì không cần sao chép. Nhưng nếu một thao tác append làm mảng tái cấp phát, view cũ có thể không còn hợp lệ. Hợp đồng API cần nói rõ khi nào tham chiếu bị invalidated.

## 15. Overflow và kiểm tra ranh giới khi xử lý dữ liệu thay đổi

Khi tính kích thước buffer, offset hoặc số phần tử, cần kiểm tra cả phép nhân và phép cộng:

~~~text
bytes = element_count * element_size
end   = start_offset + bytes
~~~

Hai phép tính đều có thể overflow. Nếu bytes bị tính nhỏ hơn thực tế, cấp phát không đủ; nếu end bị tràn, kiểm tra end <= buffer_size có thể cho kết quả sai.

Một cách kiểm tra tổng quát:

~~~text
nếu element_size != 0 và element_count > MAX / element_size:
    từ chối vì kích thước vượt giới hạn
ngược lại:
    bytes = element_count * element_size

nếu start_offset > buffer_size hoặc bytes > buffer_size - start_offset:
    từ chối vì vùng truy cập vượt giới hạn
~~~

Đây là mã giả độc lập ngôn ngữ. Cần dùng kiểu số phù hợp, xử lý giá trị âm nếu có và xác định MAX theo kiểu lưu trữ thực tế.

Đối với chuỗi và payload bên ngoài, cần kiểm tra:

- Độ dài khai báo có phù hợp với số byte thực sự nhận được không.
- Có vượt giới hạn tài nguyên hoặc giới hạn giao thức không.
- Có phép chuyển đổi byte/code point nào làm sai offset không.
- Có byte kết thúc sentinel bắt buộc hay không.
- Có trường hợp dữ liệu rỗng, dữ liệu cực lớn hoặc dữ liệu bị cắt giữa chừng không.

## 16. Phân mảnh bộ nhớ và tác động đến cấp phát

**External fragmentation** xảy ra khi tổng vùng nhớ trống đủ lớn nhưng bị chia thành nhiều khoảng nhỏ rời rạc, không có khoảng liên tục đủ lớn cho một yêu cầu cần vùng liên tiếp. **Internal fragmentation** là phần dung lượng bên trong vùng đã cấp nhưng không được payload sử dụng, ví dụ do làm tròn kích thước hoặc alignment.

Mảng liên tiếp cần một vùng đủ lớn tại một thời điểm. Nếu heap bị phân mảnh, allocator có thể không tìm được vùng liên tiếp phù hợp dù tổng bộ nhớ trống nhìn chung còn nhiều. Mảng động có thể phải cấp vùng mới và chuyển dữ liệu; nếu không thể cấp vùng mới, thao tác mở rộng thất bại.

Những cách giảm rủi ro tùy workload:

- Dùng pool/arena cho đối tượng có vòng đời tương tự.
- Tái sử dụng buffer thay vì cấp phát/giải phóng liên tục.
- Dùng chunked storage nếu không cần một vùng duy nhất liên tục.
- Giới hạn kích thước và số lượng dữ liệu tồn tại đồng thời.
- Xử lý streaming thay vì giữ toàn bộ payload lớn trong RAM.
- Đo phân mảnh và thời gian cấp phát trên môi trường thực tế.

Không phải mọi allocator đều bị ảnh hưởng giống nhau; có allocator dùng size class, slab, arena hoặc cơ chế cấp phát vùng lớn riêng. Phân mảnh là đặc tính phụ thuộc mẫu cấp phát/giải phóng và triển khai quản lý bộ nhớ.

## 17. Ví dụ xuyên suốt: nhận và xử lý một thông điệp

Giả sử một dịch vụ nhận thông điệp có độ dài thay đổi qua mạng:

1. Bộ nhận đọc header, lấy độ dài payload được khai báo.
2. Hệ thống kiểm tra length có nằm trong giới hạn cho phép và phép tính kích thước có overflow không.
3. Một buffer có capacity phù hợp được cấp hoặc lấy từ pool.
4. Dữ liệu được đọc vào buffer; nếu dùng streaming, từng chunk có thể được xử lý ngay.
5. Phần văn bản được giải mã theo encoding đã thống nhất; phần nhị phân được xử lý theo định dạng byte.
6. Nếu cần giữ dữ liệu lâu hơn vòng đời buffer hiện tại, ứng dụng sao chép hoặc chuyển ownership theo hợp đồng.
7. Sau khi xử lý, buffer được tái sử dụng hoặc giải phóng đúng cách.

~~~mermaid
flowchart TD
    A["Nhận header và length"]
    B["Kiểm tra giới hạn / overflow"]
    C["Cấp hoặc lấy buffer"]
    D["Đọc payload theo byte/chunk"]
    E["Kiểm tra định dạng và encoding"]
    F["Xử lý dữ liệu"]
    G["Chuyển ownership / giữ kết quả nếu cần"]
    H["Tái sử dụng hoặc giải phóng buffer"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Nếu length do bên gửi khai báo lớn hơn giới hạn, dịch vụ nên từ chối hoặc xử lý theo chính sách thay vì cấp phát vô hạn. Nếu payload là UTF-8, việc cắt chuỗi cần tôn trọng ranh giới encoding; nếu payload là dữ liệu nhị phân, byte 0 không phải ký hiệu kết thúc trừ khi định dạng quy định như vậy.

## 18. Những nhầm lẫn thường gặp

**“Mảng nhiều chiều luôn là một vùng liên tiếp.”** Không. Có runtime biểu diễn thành khối liên tục, có runtime dùng mảng tham chiếu đến các hàng/vùng con riêng.

**“Mảng động có length bằng capacity.”** Không. Length là số phần tử hợp lệ; capacity là số phần tử có thể chứa trước khi cần mở rộng.

**“Append không bao giờ làm đổi địa chỉ.”** Không. Khi cần tái cấp phát, vùng dữ liệu có thể chuyển sang địa chỉ mới.

**“Một ký tự luôn là một byte.”** Không. Encoding như UTF-8 dùng số byte thay đổi; một ký tự hiển thị còn có thể gồm nhiều code point.

**“Chuỗi kết thúc NUL có thể chứa mọi byte tùy ý.”** Không. Byte 0 thường đánh dấu kết thúc nên không thể biểu diễn trực tiếp nội dung chứa NUL ở giữa nếu không có quy ước khác.

**“Có đủ tổng RAM thì luôn cấp được mảng liên tiếp lớn.”** Không. Phân mảnh, giới hạn vùng địa chỉ, quota và chính sách allocator có thể khiến yêu cầu thất bại.

**“View/slice sở hữu dữ liệu nó tham chiếu.”** Không nhất thiết. View có thể phụ thuộc lifetime của vùng gốc và mất hiệu lực sau khi vùng bị giải phóng hoặc tái cấp phát.

**“Chỉ cần kiểm tra length <= buffer_size.”** Chưa đủ nếu length được tính từ phép nhân/cộng có thể overflow hoặc offset nằm ngoài vùng hợp lệ.

## 19. Tình huống tự kiểm tra

**Tình huống A — Tính địa chỉ.** Mảng bắt đầu tại 0x2000, stride 8 byte, chỉ số bắt đầu từ 0. Phần tử có index 5 nằm ở đâu? **0x2000 + 5 × 8 = 0x2028.**

**Tình huống B — Length và capacity.** Một buffer có length 120 byte và capacity 256 byte. Có bao nhiêu byte đang chứa dữ liệu hợp lệ và bao nhiêu byte còn dự trữ? **120 byte đang dùng, 136 byte còn dự trữ.**

**Tình huống C — Mảng động mở rộng.** Một thành phần giữ con trỏ đến phần tử thứ hai. Sau khi append làm mảng tái cấp phát, con trỏ cũ có chắc chắn còn hợp lệ không? **Không.** Cần theo hợp đồng API và lấy lại địa chỉ/tham chiếu sau khi mở rộng.

**Tình huống D — UTF-8.** Một chuỗi có 4 code point nhưng dùng 9 byte. Có mâu thuẫn không? **Không.** UTF-8 dùng 1–4 byte cho mỗi code point; số byte khác số code point.

**Tình huống E — Buffer mạng.** Header khai báo 4 tỷ phần tử, mỗi phần tử 8 byte. Vì sao không nên nhân ngay để cấp phát? **Phép nhân có thể overflow hoặc vượt giới hạn tài nguyên; phải kiểm tra miền và giới hạn trước.**

**Tình huống F — Mảng hai chiều.** Một ma trận row-major có 4 cột. Khi duyệt tuần tự, phần tử nào thường liền kề trong bộ nhớ: phần tử kế tiếp theo hàng hay theo cột? **Phần tử kế tiếp theo cột trong cùng hàng.**

**Tình huống G — Fragmentation.** Tổng vùng nhớ trống là 100 MiB nhưng không có khoảng liên tục nào lớn hơn 4 MiB. Yêu cầu mảng liên tiếp 20 MiB có thể thất bại không? **Có.** Tổng dung lượng trống không đảm bảo có một vùng liên tục đủ lớn.

## 20. Ghi nhớ

**Mảng liên tiếp** dùng địa chỉ cơ sở và stride để xác định vị trí phần tử; bố trí liên tiếp hỗ trợ truy cập theo chỉ số và tính cục bộ dữ liệu. **Chuỗi** là dữ liệu văn bản có quy tắc biểu diễn và encoding; byte length không nhất thiết bằng số code point hoặc ký tự hiển thị. **Dữ liệu có kích thước thay đổi** cần quản lý length, capacity, cấp phát, tái cấp phát và vòng đời.

Khi thiết kế hoặc phân tích runtime, hãy kiểm tra công thức địa chỉ, stride, alignment, bounds, overflow, encoding, ownership và lifetime. Nếu dữ liệu lớn hoặc thay đổi thường xuyên, cân nhắc pool, chunked buffer, ring buffer hoặc streaming. Những nguyên tắc này áp dụng cho chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình.
