# Cấp phát heap, phân mảnh trong, phân mảnh ngoài và trả bộ nhớ

Một chương trình thường không biết trước toàn bộ dữ liệu cần dùng trong suốt thời gian chạy. Nó có thể nhận yêu cầu từ người dùng, đọc một tệp có kích thước thay đổi, tạo hàng nghìn đối tượng hoặc xử lý nhiều kết nối cùng lúc. Vì vậy, chương trình cần cơ chế xin thêm bộ nhớ khi cần và trả lại vùng không còn sử dụng. Cơ chế cấp phát động phổ biến trong nhiều ngôn ngữ được xây dựng trên vùng nhớ heap.

Bài học này thuộc module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, nơi người học kết nối cách bộ nhớ, hệ điều hành và các thành phần hệ thống vận hành để giải thích vấn đề hiệu năng và độ tin cậy. Ta sẽ tìm hiểu cách heap allocator quản lý các khối bộ nhớ, vì sao xuất hiện phân mảnh trong (*internal fragmentation*) và phân mảnh ngoài (*external fragmentation*), cách allocator tái sử dụng hoặc gộp các khối đã giải phóng, và khi nào bộ nhớ có thể được trả lại cho hệ điều hành.

Sau bài học, người học có thể:

- Mô tả luồng cấp phát động từ yêu cầu của chương trình đến allocator và hệ điều hành.
- Phân biệt kích thước yêu cầu, kích thước khối allocator cấp và lượng bộ nhớ hệ điều hành ánh xạ.
- Giải thích nguyên nhân, dấu hiệu và hệ quả của phân mảnh trong và phân mảnh ngoài.
- Mô tả cách chia khối, gộp khối, free list, size class và buddy allocator hỗ trợ quản lý heap.
- Phân biệt giải phóng một đối tượng cho allocator với việc trả trang bộ nhớ về hệ điều hành.
- Nhận diện rò rỉ bộ nhớ, sử dụng sau khi giải phóng và các cách đo, giảm lãng phí bộ nhớ.

## 1. Heap nằm ở đâu trong không gian địa chỉ tiến trình?

Tiến trình thường có một không gian địa chỉ ảo riêng. Không gian này có thể chứa mã chương trình, dữ liệu toàn cục, vùng heap, vùng stack, các thư viện được ánh xạ và những vùng ánh xạ khác. Cách bố trí cụ thể phụ thuộc hệ điều hành, kiến trúc, trình nạp và cơ chế cấp phát của runtime.

**Heap** là vùng hoặc tập hợp vùng địa chỉ mà chương trình dùng cho dữ liệu có thời gian sống được quản lý động. Khác với biến cục bộ thường được quản lý theo phạm vi lời gọi hàm trên stack, đối tượng trên heap có thể tồn tại sau khi hàm tạo ra nó kết thúc. Chương trình hoặc runtime phải xác định thời điểm đối tượng không còn cần thiết để thu hồi vùng nhớ.

Trong C, các hàm như `malloc`, `calloc`, `realloc` và `free` cung cấp giao diện cấp phát động. Trong C++, `new`/`delete` và các lớp quản lý tài nguyên như smart pointer thường được sử dụng. Ngôn ngữ có bộ thu gom rác có thể tự xác định những đối tượng không còn được tham chiếu. Dù giao diện khác nhau, các cơ chế này đều cần một allocator hoặc bộ quản lý bộ nhớ để đáp ứng yêu cầu cấp phát.

Không nên hình dung heap luôn là một dải địa chỉ duy nhất nằm giữa stack và dữ liệu toàn cục. Allocator hiện đại có thể lấy bộ nhớ từ nhiều vùng ánh xạ, tạo nhiều arena hoặc heap riêng cho từng luồng, và dùng các ánh xạ riêng cho những yêu cầu lớn. Từ góc nhìn chương trình, các vùng đó vẫn phục vụ cấp phát động.

### Từ yêu cầu cấp phát đến trang bộ nhớ

Một yêu cầu cấp phát thường đi qua các lớp sau:

```text
Chương trình
    |
    | malloc / new / runtime allocation
    v
Heap allocator
    |  tìm khối trống, chia khối, cập nhật metadata
    |
    +---- Có khối phù hợp -----------------> Trả địa chỉ cho chương trình
    |
    +---- Chưa có khối phù hợp
              |
              v
       Yêu cầu thêm vùng địa chỉ / trang
              |
              v
       Hệ điều hành và quản lý bộ nhớ ảo
              |
              v
       Ánh xạ trang ảo với trang vật lý khi cần
```

Allocator thường giữ một phần bộ nhớ đã xin từ hệ điều hành để phục vụ các lần cấp phát sau. Một lời gọi `malloc` thành công không có nghĩa hệ điều hành phải cấp ngay một khung RAM vật lý riêng cho từng đối tượng. Hệ điều hành quản lý ánh xạ theo trang; trang có thể chỉ được cấp khung vật lý khi chương trình thực sự truy cập, tùy chính sách và cơ chế của nền tảng.

Do đó cần phân biệt ba mức:

| Mức | Ý nghĩa |
|---|---|
| Kích thước yêu cầu | Số byte mà chương trình muốn dùng, ví dụ 37 byte. |
| Kích thước khối allocator | Số byte allocator dành riêng, có thể lớn hơn yêu cầu do căn chỉnh, metadata hoặc size class. |
| Bộ nhớ được hệ điều hành quản lý | Các vùng/trang ảo mà allocator đã nhận hoặc ánh xạ; số trang vật lý thực sự cư trú trong RAM có thể thay đổi theo thời gian. |

Sự khác nhau giữa ba mức này là cơ sở để hiểu phân mảnh và vì sao `free` chưa chắc làm mức sử dụng bộ nhớ của tiến trình giảm ngay.

## 2. Allocator quản lý các khối bộ nhớ như thế nào?

Allocator cần theo dõi phần bộ nhớ nào đang được sử dụng, phần nào còn trống, kích thước và vị trí của các khối, cũng như cách tìm một khối đáp ứng yêu cầu mới. Thông tin quản lý này thường được gọi là **metadata**. Metadata có thể nằm ngay cạnh khối dữ liệu, trong bảng riêng hoặc được tổ chức bằng cấu trúc dữ liệu khác.

Một cách tổ chức cơ bản là lưu danh sách các khối trống (*free list*). Khi nhận yêu cầu, allocator tìm một khối đủ lớn. Nếu khối lớn hơn nhiều so với yêu cầu, allocator có thể chia khối thành phần được cấp và phần còn trống. Khi chương trình giải phóng một khối, allocator đánh dấu nó trống và có thể gộp nó với các khối trống liền kề.

Ví dụ, một vùng heap có 256 byte có thể được mô tả đơn giản như sau:

```text
Ban đầu:
+---------------------------------------------------------------+
|                         256 byte trống                        |
+---------------------------------------------------------------+

Sau khi cấp 48 byte và 64 byte:
+----------------+--------------------+--------------------------+
| Đang dùng 48 B | Đang dùng 64 B     |       Trống 144 B        |
+----------------+--------------------+--------------------------+

Sau khi giải phóng khối 48 byte:
+----------------+--------------------+--------------------------+
|    Trống 48 B  | Đang dùng 64 B     |       Trống 144 B        |
+----------------+--------------------+--------------------------+
```

Đây là mô hình minh họa đã lược bỏ metadata và căn chỉnh. Trong allocator thực tế, mỗi khối có thể có header, footer hoặc thông tin trạng thái được mã hóa trong cấu trúc riêng. Phần metadata cũng chiếm bộ nhớ và có thể ảnh hưởng đến khả năng gộp khối.

### Tìm khối trống

Một số chiến lược tìm khối thường gặp:

| Chiến lược | Cách chọn khối | Điểm mạnh và hạn chế |
|---|---|---|
| First fit | Chọn khối trống đầu tiên đủ lớn. | Tìm nhanh nếu khối phù hợp nằm gần đầu danh sách; có thể để lại nhiều mảnh nhỏ ở các vùng đã quét. |
| Next fit | Tiếp tục tìm từ vị trí lần tìm trước. | Có thể giảm việc quét lặp từ đầu; kết quả phụ thuộc lịch sử cấp phát. |
| Best fit | Chọn khối đủ lớn có phần dư nhỏ nhất. | Có thể giảm phần dư của một lần cấp phát; tìm kiếm tốn công và đôi khi tạo nhiều mảnh rất nhỏ khó tái sử dụng. |
| Segregated free lists | Chia khối trống theo nhóm kích thước hoặc size class. | Tìm nhanh cho kích thước phổ biến; có thể tạo lãng phí bên trong mỗi lớp kích thước. |

Không có chiến lược luôn tốt nhất cho mọi tải công việc. Kết quả phụ thuộc phân bố kích thước yêu cầu, thứ tự cấp phát/giải phóng, số luồng và mục tiêu tối ưu như độ trễ, thông lượng hay mức sử dụng bộ nhớ.

### Căn chỉnh và kích thước khối

CPU và ABI thường yêu cầu một số kiểu dữ liệu được đặt tại địa chỉ thỏa mãn căn chỉnh (*alignment*). Ví dụ, allocator có thể làm tròn yêu cầu 13 byte lên một kích thước khối 16 hoặc 24 byte tùy kiến trúc và cách triển khai. Allocator cũng có thể làm tròn lên một size class để tìm kiếm và tái sử dụng nhanh hơn.

Phần chênh lệch giữa kích thước khối đã cấp và kích thước chương trình thực sự cần là một nguồn của **phân mảnh trong**. Metadata là chi phí quản lý bổ sung; padding hoặc khoảng trống nằm trong khối đã cấp có thể được tính vào phần phân mảnh trong, tùy cách allocator bố trí khối.

## 3. Phân mảnh trong (internal fragmentation)

**Phân mảnh trong** xảy ra khi khối bộ nhớ đã cấp lớn hơn phần dữ liệu mà chương trình yêu cầu, khiến một phần dung lượng nằm bên trong khối không được sử dụng cho payload nhưng vẫn không thể cấp độc lập cho yêu cầu khác.

Ví dụ, chương trình yêu cầu 37 byte. Allocator dùng size class 48 byte và dành một khối 48 byte cho yêu cầu đó. Nếu bỏ qua metadata nằm ngoài khối, có 11 byte dung lượng trong khối chưa được chương trình dùng:

Phần dung lượng dư trong khối là: **48 - 37 = 11 byte**.

```text
Khối allocator cấp: 48 byte
+-----------------------------------------------+
|         Payload 37 B         |   Dư 11 B      |
+-----------------------------------------------+
                                Phân mảnh trong
```

Các nguyên nhân phổ biến gồm:

- Căn chỉnh địa chỉ theo yêu cầu của CPU, ABI hoặc kiểu dữ liệu.
- Làm tròn yêu cầu lên một size class có sẵn để allocator cấp phát nhanh.
- Cấp phát theo đơn vị cố định, chẳng hạn block hoặc slot trong pool.
- Khoảng trống do căn chỉnh hoặc padding bên trong khối; metadata là chi phí quản lý riêng và không phải lúc nào cũng được tính là phân mảnh trong.

Phân mảnh trong thường dễ dự đoán hơn vì có thể ước lượng từ kích thước yêu cầu và kích thước lớp cấp phát. Đổi lại, một số allocator chấp nhận mức lãng phí này để giảm chi phí tìm kiếm, giảm số lần truy cập metadata và tăng khả năng tái sử dụng khối có cùng kích thước.

### Ví dụ về size class

Giả sử allocator có các lớp 16, 32, 64 và 128 byte. Mỗi yêu cầu được làm tròn lên lớp nhỏ nhất đủ chứa nó:

| Yêu cầu | Lớp được cấp | Dung lượng dư trong khối |
|---:|---:|---:|
| 12 B | 16 B | 4 B |
| 29 B | 32 B | 3 B |
| 37 B | 64 B | 27 B |
| 65 B | 128 B | 63 B |

Yêu cầu ngay trên ranh giới một lớp có thể gây phần dư tương đối lớn. Allocator có thể giảm tác động bằng cách thiết kế nhiều lớp kích thước hơn, dùng lớp nhỏ cho đối tượng phổ biến hoặc có cơ chế cấp phát riêng cho khối lớn. Những lựa chọn này lại làm tăng độ phức tạp và lượng metadata.

## 4. Phân mảnh ngoài (external fragmentation)

**Phân mảnh ngoài** xảy ra khi tổng dung lượng trống đủ lớn cho một yêu cầu, nhưng dung lượng đó bị chia thành nhiều vùng rời rạc và không có một khối trống liên tục nào đủ lớn để đáp ứng yêu cầu.

Giả sử allocator quản lý một vùng 256 byte. Sau nhiều lần cấp phát và giải phóng, bố cục có thể là:

```text
+--------+----------+--------+----------+--------+----------+
| Trống  | Đang dùng| Trống  | Đang dùng| Trống  | Đang dùng|
| 32 B   | 64 B     | 40 B   | 48 B     | 24 B   | 48 B     |
+--------+----------+--------+----------+--------+----------+
```

Tổng vùng trống là 32 + 40 + 24 = 96 byte. Tuy nhiên, nếu yêu cầu mới cần một khối liên tục 80 byte thì allocator không thể đáp ứng từ các mảnh trên, dù tổng dung lượng trống lớn hơn 80 byte.

Phân mảnh ngoài thường xuất hiện khi các đối tượng có kích thước và thời gian sống khác nhau được cấp phát, giải phóng xen kẽ. Các khối còn sống nằm giữa những vùng đã giải phóng, ngăn allocator gộp các vùng trống thành một khối lớn.

### Phân biệt hai loại phân mảnh

| Tiêu chí | Phân mảnh trong | Phân mảnh ngoài |
|---|---|---|
| Vị trí dung lượng lãng phí | Bên trong khối đã cấp. | Giữa các khối đang dùng, do vùng trống bị chia nhỏ. |
| Nguyên nhân thường gặp | Căn chỉnh, làm tròn size class, cấp theo đơn vị cố định. | Mẫu cấp phát/giải phóng làm các vùng trống rời rạc. |
| Dấu hiệu | Kích thước khối cấp lớn hơn payload. | Tổng dung lượng trống đủ nhưng không có vùng liên tục đủ lớn. |
| Cách giảm | Điều chỉnh size class, căn chỉnh hoặc kích thước pool. | Gộp khối liền kề, thay chiến lược allocator, phân nhóm đối tượng theo vòng đời. |

Hai loại có thể cùng xuất hiện trong một tiến trình. Một allocator tối ưu tốt cho một loại có thể làm loại kia tăng lên, vì vậy cần đo trên tải công việc thực tế.

### Đo mức độ phân mảnh ngoài

Một cách quan sát đơn giản là so sánh tổng dung lượng trống với khối trống lớn nhất. Gọi:

- `F` là tổng số byte đang trống.
- `L` là kích thước khối trống liên tục lớn nhất.

Khi `F > 0`, tỷ lệ `1 - L/F` có thể dùng như một chỉ báo trực quan về mức độ phân tán vùng trống trong một allocator đơn giản. Nếu chỉ có một vùng trống liên tục, `L = F` và chỉ báo bằng 0. Nếu vùng trống bị chia thành nhiều mảnh nhỏ, `L` giảm so với `F`.

Đây chỉ là chỉ báo cho một mô hình quản lý khối; nó không phải thước đo chuẩn áp dụng cho mọi allocator. Một số allocator dùng nhiều arena, size class hoặc mapping riêng nên không có một danh sách khối trống duy nhất để tính theo cách này.

## 5. Chia khối và gộp khối

Để tận dụng vùng trống, allocator thường kết hợp hai thao tác:

- **Chia khối (*splitting*)**: tách một khối trống lớn thành khối cấp cho yêu cầu và phần dư tiếp tục được quản lý như khối trống, nếu phần dư đủ lớn để tạo thành khối hợp lệ.
- **Gộp khối (*coalescing*)**: kết hợp các khối trống liền kề thành một khối lớn hơn.

Ví dụ, một vùng trống 128 byte được dùng cho yêu cầu cần 40 byte. Nếu allocator có thể chia tại ranh giới phù hợp, phần còn lại sẽ tiếp tục có thể được cấp phát:

```text
Trước khi cấp:
+------------------------------------------------+
|                  Trống 128 B                   |
+------------------------------------------------+

Sau khi chia khối:
+------------------+-----------------------------+
| Đang dùng 40 B   |         Trống 88 B          |
+------------------+-----------------------------+

Sau khi khối 40 B được giải phóng:
+------------------+-----------------------------+
|    Trống 40 B    |         Trống 88 B          |
+------------------+-----------------------------+

Sau khi gộp hai khối liền kề:
+------------------------------------------------+
|                  Trống 128 B                   |
+------------------------------------------------+
```

Gộp khối giúp giảm phân mảnh ngoài khi các khối trống nằm sát nhau. Allocator có thể tìm khối liền kề bằng metadata, footer hoặc cấu trúc dữ liệu mô tả địa chỉ và kích thước khối. Việc gộp không thể kết hợp hai vùng trống bị ngăn cách bởi một đối tượng vẫn đang được sử dụng.

### Buddy allocator

Buddy allocator quản lý vùng nhớ theo các khối có kích thước lũy thừa của hai, chẳng hạn 16, 32, 64, 128 byte. Khi cần một khối nhỏ hơn, allocator chia khối thành hai nửa cùng kích thước gọi là hai buddy. Khi cả hai buddy đều trống, chúng có thể được gộp trở lại thành khối cha.

Ví dụ, một khối 128 byte có thể được chia thành hai khối 64 byte. Một khối 64 byte lại có thể chia thành hai khối 32 byte. Khi hai khối 32 byte cùng trống và đúng là buddy của nhau, allocator có thể gộp chúng thành 64 byte; nếu buddy 64 byte còn lại cũng trống, có thể gộp tiếp thành 128 byte.

Ưu điểm của buddy allocator là việc tìm buddy và gộp khối có thể thực hiện hiệu quả nhờ quan hệ kích thước và địa chỉ. Hạn chế là yêu cầu cấp phát phải làm tròn lên kích thước lũy thừa của hai, nên có thể tạo phân mảnh trong đáng kể. Buddy allocator thường phù hợp với quản lý các khối ở một số tầng hệ thống; không phải mọi heap allocator tổng quát đều dùng nó cho mọi đối tượng.

## 6. Những kỹ thuật allocator thường dùng

Allocator thực tế có thể phối hợp nhiều kỹ thuật để cân bằng tốc độ cấp phát, mức phân mảnh và khả năng chạy đồng thời.

### Size class và slab/pool

Với nhiều đối tượng nhỏ có kích thước tương tự, allocator có thể chia một vùng lớn thành các slot cùng kích thước. Mỗi nhóm slot thuộc một size class; các slot đã giải phóng được đưa trở lại danh sách để tái sử dụng. Slab hoặc pool giúp cấp phát đối tượng nhỏ nhanh và giảm nhu cầu tìm khối tùy ý.

Ví dụ, một pool gồm các slot 64 byte có thể đáp ứng nhanh những yêu cầu thuộc lớp đó. Nếu đối tượng chỉ dùng 40 byte, 24 byte còn lại trong slot là phân mảnh trong. Nếu pool hết slot trống dù các vùng trống ở pool kích thước khác còn nhiều, allocator cần cơ chế cân bằng hoặc xin thêm vùng bộ nhớ.

### Arena và cấp phát theo vùng

Arena là vùng bộ nhớ mà allocator quản lý như một đơn vị. Một số chương trình có thể cấp phát nhiều đối tượng trong cùng một giai đoạn rồi giải phóng cả vùng khi giai đoạn kết thúc. Cách này hữu ích khi vòng đời đối tượng có quan hệ gần nhau.

Nếu toàn bộ đối tượng trong arena không còn cần thiết cùng lúc, việc thu hồi cả vùng tránh phải giải phóng từng đối tượng và giảm nhu cầu quản lý từng khối. Ngược lại, nếu một đối tượng sống lâu giữ lại cả arena, những vùng khác trong arena có thể không được trả lại dù đã hết sử dụng.

### Nhiều arena và cache theo luồng

Trong chương trình nhiều luồng, một allocator dùng khóa toàn cục cho mọi yêu cầu có thể gây tranh chấp. Một số allocator tạo arena riêng hoặc cache khối trống theo luồng để giảm đồng bộ. Điều này tăng thông lượng nhưng có thể khiến bộ nhớ trống nằm ở arena hoặc cache của luồng khác, chưa sẵn sàng cho yêu cầu hiện tại. Một số allocator có cơ chế chuyển khối giữa các arena hoặc thu hồi cache theo ngưỡng.

Vì vậy, mức bộ nhớ mà tiến trình giữ lại có thể tăng khi số luồng hoặc số arena tăng, ngay cả khi tổng payload của chương trình không đổi nhiều.

## 7. Giải phóng đối tượng có trả bộ nhớ về hệ điều hành không?

Khi chương trình gọi `free(p)` trong C hoặc `delete p` trong C++, allocator thường đánh dấu khối tương ứng là có thể tái sử dụng. Nó có thể đưa khối vào free list, gộp với khối liền kề hoặc giữ lại trong cache/arena. Việc này không nhất thiết làm vùng địa chỉ ảo hoặc lượng RAM mà tiến trình đang chiếm giảm ngay.

Allocator thường giữ vùng bộ nhớ đã xin từ hệ điều hành vì xin và trả trang có chi phí. Nếu một yêu cầu mới xuất hiện, dùng lại khối đã có có thể nhanh hơn việc yêu cầu hệ điều hành cấp thêm vùng mới.

Có thể phân biệt các trạng thái sau:

1. **Đối tượng đã giải phóng:** chương trình không còn quyền sử dụng con trỏ tới đối tượng đó; khối được allocator đánh dấu có thể tái sử dụng.
2. **Khối trống trong allocator:** allocator có thể dùng khối cho yêu cầu khác, nhưng vùng chứa nó vẫn thuộc vùng quản lý của allocator.
3. **Trang được trả hoặc bỏ ánh xạ:** allocator có thể yêu cầu hệ điều hành thu hồi, bỏ ánh xạ hoặc đánh dấu trang có thể tái sử dụng tùy cơ chế nền tảng.
4. **Khung vật lý được thu hồi:** hệ điều hành có thể đưa khung vật lý trở lại tập tài nguyên chung khi không còn ánh xạ hay tham chiếu cần giữ nó.

Đây là các tầng quản lý khác nhau. Một khối trống trong allocator có thể vẫn nằm trong trang đang chứa những đối tượng khác còn sống, nên allocator không thể trả toàn bộ trang đó cho hệ điều hành.

### Khi nào allocator có thể trả trang?

Khả năng trả trang phụ thuộc vào vị trí, kích thước và cách tổ chức vùng cấp phát. Nếu một hoặc nhiều trang hoàn toàn không còn chứa khối đang dùng, allocator có thể có cơ hội bỏ ánh xạ hoặc trả chúng. Nếu trang chứa cả khối trống lẫn đối tượng đang dùng, trang thường phải được giữ lại.

Với một số hệ thống, allocator có thể giảm mức cư trú vật lý bằng cách thông báo các trang trống không cần giữ nội dung, dù vùng địa chỉ ảo vẫn được giữ để dùng lại. Với những vùng ánh xạ lớn được tạo riêng cho một yêu cầu, giải phóng có thể cho phép bỏ ánh xạ cả vùng. Hành vi chính xác phụ thuộc allocator và hệ điều hành.

Vì vậy, sau `free`, các chỉ số có thể diễn biến khác nhau:

- **Heap/virtual size** có thể giữ nguyên vì allocator vẫn giữ vùng địa chỉ ảo.
- **RSS** (*resident set size*) có thể không giảm ngay, hoặc giảm khi các trang được thu hồi khỏi tập trang cư trú.
- **Bộ nhớ allocator đang giữ** có thể vẫn cao dù nhiều khối đã trống và có thể tái sử dụng.
- **Bộ nhớ ứng dụng đang dùng** có thể giảm ngay khi đối tượng được giải phóng về mặt logic.

Không nên dùng một chỉ số duy nhất để kết luận chương trình bị rò rỉ hay allocator không trả bộ nhớ. Cần hiểu chỉ số đang đo tầng nào và quan sát xu hướng theo thời gian.

## 8. Vòng đời cấp phát trong C và các lỗi thường gặp

Ví dụ sau minh họa một vòng đời cấp phát và giải phóng đơn giản:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 100;
    int *values = malloc(count * sizeof *values);
    if (values == NULL) {
        return 1;
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)i;
    }

    printf("Gia tri cuoi: %d\n", values[count - 1]);
    free(values);
    values = NULL;
    return 0;
}
```

Chương trình kiểm tra kết quả cấp phát, chỉ truy cập các phần tử trong vùng đã cấp, gọi `free` khi không còn dùng và xóa giá trị con trỏ cục bộ để giảm nguy cơ vô tình sử dụng lại nó. Gán `NULL` không tự giải phóng thêm bộ nhớ và cũng không sửa được các bản sao con trỏ khác đang trỏ vào vùng đã giải phóng.

Các lỗi phổ biến gồm:

- **Memory leak (rò rỉ bộ nhớ):** chương trình không còn cách truy cập một khối nhưng không giải phóng nó, hoặc giữ tham chiếu đến đối tượng không còn cần thiết quá lâu. Bộ nhớ không thể được tái sử dụng đúng lúc và mức sử dụng có thể tăng theo thời gian.
- **Use-after-free:** tiếp tục đọc hoặc ghi qua con trỏ sau khi khối đã được giải phóng. Allocator có thể đã cấp cùng vùng đó cho đối tượng khác, gây hỏng dữ liệu hoặc lỗi bảo mật.
- **Double free:** giải phóng cùng một khối nhiều lần. Hành vi này không hợp lệ và có thể làm hỏng metadata của allocator.
- **Invalid free:** truyền cho `free` một con trỏ không phải giá trị được trả về từ hàm cấp phát tương ứng, hoặc một con trỏ đã bị thay đổi lệch khỏi đầu khối.
- **Allocation overflow:** phép tính kích thước như `count * sizeof(T)` bị tràn số, khiến chương trình xin vùng nhỏ hơn nhu cầu rồi ghi vượt giới hạn. Cần kiểm tra phép tính trước khi cấp phát.
- **Lifetime mismatch:** đối tượng sống lâu hơn hoặc ngắn hơn dự kiến, khiến bộ nhớ bị giữ lại không cần thiết hoặc bị truy cập sau khi hết vòng đời.

Trong C++, RAII và các smart pointer như `std::unique_ptr` giúp gắn thời điểm giải phóng với vòng đời đối tượng. Với dữ liệu dạng mảng hoặc container, các kiểu thư viện chuẩn thường quản lý cấp phát và thu hồi thay cho việc gọi `new`/`delete` thủ công.

## 9. Giảm phân mảnh và sử dụng heap hiệu quả

Không có một biện pháp đơn lẻ loại bỏ hoàn toàn mọi dạng phân mảnh. Có thể giảm tác động bằng cách điều chỉnh cách tổ chức dữ liệu và vòng đời cấp phát.

**Nhóm các đối tượng có vòng đời tương tự.** Nếu nhiều đối tượng được tạo và hủy cùng một giai đoạn, đặt chúng trong cùng arena hoặc pool giúp thu hồi theo nhóm. Điều này giảm việc các đối tượng sống lâu nằm xen giữa nhiều vùng ngắn hạn.

**Tái sử dụng đối tượng.** Với đối tượng được tạo/hủy liên tục có cùng kích thước, pool hoặc object cache có thể giảm số lần đi qua allocator tổng quát. Cần đặt giới hạn và chính sách thu hồi cho pool, nếu không pool có thể giữ bộ nhớ quá lâu.

**Chọn cấu trúc dữ liệu phù hợp.** Container có thể tăng dung lượng theo từng bước và giữ phần capacity dư để tránh cấp phát lặp. Nếu dung lượng dự kiến đã biết, đặt capacity hợp lý có thể giảm số lần cấp phát và sao chép. Tuy nhiên, capacity quá lớn làm tăng phần bộ nhớ giữ lại.

**Giải phóng theo đúng vòng đời.** Thu hồi đối tượng ngay khi không còn cần thiết giúp allocator tái sử dụng khối. Với hệ thống có garbage collector, giảm tham chiếu giữ đối tượng ngoài ý muốn để bộ thu gom có thể thu hồi chúng.

**Đo trước khi thay allocator.** Theo dõi số lần cấp phát, kích thước yêu cầu, số byte allocator giữ, RSS, số trang ánh xạ và thời gian cấp phát. Phân tích theo tải công việc giúp xác định vấn đề là phân mảnh, rò rỉ, cache theo luồng hay đơn giản là nhu cầu dữ liệu thực tế tăng.

### Compaction và giới hạn của việc di chuyển đối tượng

Một cách giảm phân mảnh ngoài là di chuyển các đối tượng đang dùng để gom vùng trống lại với nhau. Kỹ thuật này gọi là **compaction**. Bộ thu gom rác của một số runtime có thể di chuyển đối tượng và cập nhật tham chiếu, nhờ đó tạo ra vùng trống lớn hơn.

Trong chương trình C/C++ tổng quát, allocator thường không thể tự do di chuyển một khối đang dùng vì chương trình có thể lưu con trỏ trực tiếp tới địa chỉ của khối đó. Nếu di chuyển mà không cập nhật mọi con trỏ liên quan, chương trình sẽ truy cập sai địa chỉ. Vì vậy, compaction cần một runtime có khả năng theo dõi và cập nhật tham chiếu, hoặc một thiết kế dùng handle/offset thay cho con trỏ ổn định trực tiếp.

## 10. Phân biệt phân mảnh heap với phân mảnh trang vật lý

Phân mảnh heap mô tả cách allocator sắp xếp các khối cấp phát trong không gian địa chỉ ảo của tiến trình. Phân mảnh bộ nhớ vật lý mô tả cách các khung trang RAM còn trống được phân bố trong không gian địa chỉ vật lý. Hai vấn đề liên quan đến quản lý bộ nhớ nhưng không đồng nhất.

Một đối tượng heap thường cần vùng địa chỉ ảo liên tục theo yêu cầu của allocator, nhưng các trang vật lý đứng sau vùng ảo đó không nhất thiết phải liên tục. MMU và bảng trang ánh xạ các trang ảo sang các khung vật lý theo từng trang. Do đó, một vùng heap ảo liên tục có thể được hỗ trợ bởi nhiều khung RAM nằm rời rạc.

Ngược lại, hệ điều hành có thể gặp khó khăn khi cần một vùng vật lý liên tục cho một thiết bị hoặc một cơ chế đặc biệt, dù tiến trình vẫn có nhiều vùng địa chỉ ảo trống. Những trường hợp như vậy liên quan đến phân mảnh vật lý và có thể cần cơ chế riêng như cấp phát theo vùng, compaction trang hoặc IOMMU/DMA mapping tùy nền tảng.

Phân biệt hai tầng giúp tránh kết luận sai khi quan sát bộ nhớ: một yêu cầu `malloc` thất bại có thể do không có vùng địa chỉ phù hợp, giới hạn tiến trình, thiếu tài nguyên hoặc giới hạn allocator; nó không nhất thiết có nghĩa RAM vật lý đã hết hay bị phân mảnh theo một cách duy nhất.

## 11. Quy trình phân tích một vấn đề bộ nhớ

Khi chương trình tăng mức sử dụng bộ nhớ hoặc một yêu cầu cấp phát thất bại, có thể phân tích theo trình tự:

1. **Xác định tầng đang đo.** Phân biệt payload ứng dụng, kích thước khối allocator, vùng địa chỉ ảo, RSS và bộ nhớ vật lý.
2. **Kiểm tra vòng đời đối tượng.** Tìm đối tượng còn được tham chiếu, đối tượng đã hết nhu cầu nhưng chưa giải phóng, và đường đi của các nhánh lỗi.
3. **Đo mẫu cấp phát.** Thống kê kích thước, tần suất, thời gian sống và thứ tự cấp phát/giải phóng.
4. **Tìm dấu hiệu phân mảnh trong.** So sánh yêu cầu với kích thước lớp hoặc khối allocator thực tế cấp.
5. **Tìm dấu hiệu phân mảnh ngoài.** Nếu allocator cung cấp thống kê, so sánh tổng dung lượng trống với khối trống lớn nhất và số lượng mảnh.
6. **Kiểm tra hành vi giữ/trả trang.** Xem allocator giữ vùng để tái sử dụng hay có thể trả trang trống về hệ điều hành.
7. **Chỉ thay đổi sau khi có số liệu.** Thử pool, arena, điều chỉnh size class hoặc chiến lược vòng đời rồi đo lại độ trễ và mức sử dụng bộ nhớ.

Một biểu đồ RSS tăng không đủ để kết luận có memory leak. Nếu RSS tăng trong giai đoạn tải tăng rồi ổn định, đó có thể là nhu cầu bộ nhớ hoặc cache allocator. Nếu số đối tượng còn sống tăng liên tục dù tải đã ổn định, cần kiểm tra khả năng rò rỉ hoặc giữ tham chiếu ngoài ý muốn.

## 12. Tự kiểm tra

**Câu 1.** Chương trình yêu cầu 37 byte nhưng allocator dành một khối 48 byte. Phần chênh lệch thuộc loại phân mảnh nào?

**Gợi ý:** Đây là phân mảnh trong vì dung lượng dư nằm bên trong khối đã cấp và không thể được cấp độc lập cho yêu cầu khác.

**Câu 2.** Allocator có tổng cộng 96 byte trống nhưng khối trống lớn nhất chỉ có 40 byte. Vì sao yêu cầu một khối liên tục 80 byte có thể thất bại?

**Gợi ý:** Dung lượng trống bị chia thành nhiều mảnh rời rạc. Đây là dấu hiệu của phân mảnh ngoài; tổng dung lượng trống không thay thế được yêu cầu về một khối liên tục.

**Câu 3.** Vì sao gộp hai khối trống không liền kề thường không giải quyết được phân mảnh ngoài?

**Gợi ý:** Một khối đang dùng nằm giữa chúng, nên allocator không thể tạo một vùng địa chỉ liên tục từ hai mảnh đó mà không di chuyển đối tượng.

**Câu 4.** Sau khi gọi `free`, vì sao RSS của tiến trình có thể không giảm ngay?

**Gợi ý:** Allocator có thể giữ khối trống để tái sử dụng; trang chứa khối đó có thể vẫn chứa đối tượng đang dùng hoặc chưa được trả/bỏ ánh xạ về hệ điều hành.

**Câu 5.** Vì sao allocator C/C++ thông thường khó tự động compaction các đối tượng đang dùng?

**Gợi ý:** Chương trình có thể giữ con trỏ trực tiếp đến địa chỉ đối tượng. Di chuyển mà không cập nhật mọi tham chiếu sẽ làm các con trỏ trở nên không hợp lệ.

**Câu 6.** Một vùng heap ảo liên tục có bắt buộc được ánh xạ tới các khung RAM vật lý liên tục không?

**Gợi ý:** Không. Bảng trang ánh xạ từng trang ảo tới khung vật lý; các khung vật lý có thể nằm rời rạc.

## Kết luận

Heap allocator đáp ứng các yêu cầu cấp phát động bằng cách quản lý những khối đang dùng và những khối còn trống. Phân mảnh trong xuất hiện khi khối được cấp lớn hơn payload; phân mảnh ngoài xuất hiện khi vùng trống bị chia thành nhiều mảnh không đáp ứng được yêu cầu liên tục. Chia khối, gộp khối, size class, pool và arena là những kỹ thuật giúp allocator cân bằng tốc độ với mức sử dụng bộ nhớ. Khi chương trình giải phóng một đối tượng, allocator có thể tái sử dụng khối đó mà chưa trả trang về hệ điều hành. Hiểu rõ các tầng từ đối tượng, allocator, địa chỉ ảo đến trang vật lý giúp phân tích chính xác hiệu năng và các vấn đề bộ nhớ trong hệ thống.
