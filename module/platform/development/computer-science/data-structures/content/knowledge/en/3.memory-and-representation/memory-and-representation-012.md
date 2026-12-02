# Bộ duyệt và điều kiện làm mất hiệu lực khi cấu trúc thay đổi

Khi duyệt các phần tử trong một cấu trúc dữ liệu, ta thường muốn vừa đọc vừa xử lý từng phần tử mà không cần quan tâm dữ liệu nằm liên tiếp trong mảng, phân tán qua các nút liên kết hay được tổ chức theo cây. **Bộ duyệt** (*iterator*) là cơ chế giúp tách thao tác “đi qua các phần tử” khỏi cách biểu diễn chúng trong bộ nhớ. Nhưng bộ duyệt đang hoạt động sẽ ra sao nếu cấu trúc bên dưới được thêm, xóa, thay thế hoặc sắp xếp lại?

Đó là vấn đề **làm mất hiệu lực bộ duyệt** (*iterator invalidation*). Hiểu vấn đề này là một phần của chương **Bộ nhớ và biểu diễn** trong học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**: từ mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap đến đồ thị; đặc biệt là mối liên hệ giữa bất biến cấu trúc, thao tác cập nhật, chi phí thời gian và bộ nhớ.

Sau bài này, bạn có thể:

- Phân biệt bộ duyệt, con trỏ, tham chiếu, chỉ số và ảnh chụp dữ liệu (*snapshot*).
- Giải thích vì sao cập nhật một cấu trúc có thể làm bộ duyệt trỏ sai, bỏ sót phần tử hoặc truy cập vùng nhớ không còn hợp lệ.
- Nhận diện điều kiện mất hiệu lực thường gặp với mảng động, danh sách liên kết, bảng băm, cây và các cấu trúc chứa khác.
- Đọc hợp đồng API để xác định khi nào được phép thêm/xóa trong lúc duyệt; viết vòng lặp cập nhật an toàn.
- Chọn giữa cơ chế **fail-fast**, **snapshot** và **weakly consistent** dựa trên yêu cầu đúng đắn, độ mới của dữ liệu và chi phí.

## 1. Bộ duyệt là gì và nó đang giữ trạng thái nào?

Một **bộ duyệt** cung cấp cách lấy lần lượt các phần tử của một tập hợp mà không bắt người gọi biết chi tiết tổ chức bộ nhớ. Giao diện trừu tượng có thể gồm:

- `iterator()`: tạo bộ duyệt ở vị trí bắt đầu.
- `hasNext()`: cho biết còn phần tử để duyệt hay không.
- `next()`: lấy phần tử tiếp theo và dịch vị trí duyệt.

Ở nhiều ngôn ngữ, cách diễn đạt khác nhau: vòng lặp `for...of`, `for...in`, giao thức `__iter__/__next__` của Python hoặc cặp bộ duyệt `begin()/end()` của C++. Bản chất vẫn là một **trạng thái tiến trình duyệt** (*cursor state*) cùng quy tắc chuyển sang phần tử tiếp theo.

Trạng thái đó có thể được lưu bằng các cách khác nhau:

| Cách duyệt | Trạng thái bộ duyệt điển hình | Hậu quả khi dữ liệu thay đổi |
| --- | --- | --- |
| Mảng/mảng động | Chỉ số hiện tại và tham chiếu đến vùng chứa | Chèn/xóa có thể dịch vị trí; cấp phát lại có thể làm con trỏ/tham chiếu vào vùng cũ mất hiệu lực |
| Danh sách liên kết | Con trỏ đến nút hiện tại hoặc nút kế tiếp | Xóa đúng nút đang được trỏ đến làm con trỏ không còn đại diện cho nút hợp lệ |
| Cây tìm kiếm | Nút hiện tại và cách tìm nút kế tiếp theo thứ tự | Xóa nút đang duyệt có thể hủy nút; cân bằng cây hoặc thay liên kết có quy tắc khác nhau tùy API |
| Bảng băm | Chỉ số bucket, vị trí trong bucket hoặc địa chỉ phần tử | Rehash thay đổi vị trí/bucket; xóa phần tử đang trỏ đến có thể làm mất hiệu lực |
| Đồ thị | Bộ duyệt đỉnh/cạnh, con trỏ vào danh sách kề hoặc hàng đợi thuật toán | Thêm/xóa đỉnh, cạnh có thể thay vùng chứa và làm thay đổi tập phần tử cần đi qua |

**Bộ duyệt không mặc nhiên là bản sao của dữ liệu.** Thông thường nó giữ một vị trí trong cấu trúc đang tồn tại. Mỗi lần `next()` có thể đọc từ chính cấu trúc ấy; vì vậy tính hợp lệ của bộ duyệt phụ thuộc vào việc cấu trúc còn duy trì được những điều kiện mà bộ duyệt cần hay không.

### 1.1. Những khái niệm dễ bị lẫn

- **Chỉ số** (*index*): số biểu diễn vị trí, chẳng hạn `i = 3` trong mảng. Sau khi chèn phần tử vào trước vị trí này, `i` vẫn là số hợp lệ nhưng có thể trỏ đến **phần tử khác**.
- **Con trỏ** (*pointer*): mang địa chỉ vùng nhớ. Khi đối tượng bị giải phóng hoặc di chuyển, địa chỉ cũ có thể không còn trỏ đến đối tượng hợp lệ.
- **Tham chiếu** (*reference*): cho phép truy cập một đối tượng cụ thể; quy tắc mất hiệu lực của tham chiếu và bộ duyệt **không nhất thiết giống nhau**.
- **Bộ duyệt** (*iterator*): giữ trạng thái và tuân thủ giao thức duyệt; bên trong có thể dùng chỉ số, con trỏ, đường đi trên cây hoặc bộ đếm phiên bản.
- **Ảnh chụp** (*snapshot*): tập dữ liệu hoặc tập khóa được cố định tại một thời điểm theo hợp đồng; có thể sao chép phần tử, chỉ sao chép tham chiếu, hoặc dùng cấu trúc bất biến/chia sẻ bộ nhớ.

Một đối tượng phần tử vẫn tồn tại trong bộ nhớ **không có nghĩa** bộ duyệt cũ còn hợp lệ. Ngược lại, một chỉ số vẫn nằm trong phạm vi của mảng **không có nghĩa** nó còn chỉ đúng phần tử đã chọn ban đầu.

## 2. Khi nào cấu trúc thay đổi làm bộ duyệt mất hiệu lực?

Không phải mọi cập nhật đều tác động như nhau. Ta cần xét cả **thao tác**, **vị trí cập nhật**, **chiến lược lưu trữ** và **hợp đồng cụ thể của thư viện**.

### 2.1. Cập nhật giá trị và cập nhật cấu trúc

- **Cập nhật giá trị**: thay dữ liệu bên trong một phần tử đã tồn tại, nhưng không thay số phần tử hoặc cách các phần tử được gắn kết. Ví dụ: tăng số lượng hàng tồn của một khóa đã có trong map.
- **Cập nhật cấu trúc** (*structural modification*): thêm/xóa phần tử, đổi bố trí phần tử, thay thứ tự duyệt hoặc cấp phát lại vùng chứa. Ví dụ: xóa phần tử trong mảng, thêm khóa mới vào bảng băm, thay cạnh trong đồ thị.

Đây là cách phân loại hữu ích, **không phải định nghĩa chung cho mọi API**. Chẳng hạn sửa khóa dùng để sắp thứ tự trong cây tìm kiếm có thể phá bất biến dù không thay số nút; thay trọng số cạnh có thể làm thay đổi kết quả thuật toán dù bộ duyệt vẫn đọc được dữ liệu. Phải kiểm tra hợp đồng của cấu trúc và thuật toán.

### 2.2. Những hậu quả khác nhau của mất hiệu lực

| Hiện tượng | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Con trỏ treo** (*dangling pointer*) | Xóa nút liên kết đang được duyệt, bộ duyệt còn giữ địa chỉ nút | Truy cập vùng đã giải phóng; trong C/C++ có thể dẫn đến hành vi không xác định |
| **Dịch vị trí** | Xóa `A[i]`, các phần tử sau dịch trái | Vòng lặp dựa trên chỉ số có thể bỏ sót phần tử |
| **Cấp phát lại** | Mảng động tăng dung lượng và chuyển sang vùng nhớ mới | Con trỏ/tham chiếu/bộ duyệt trỏ vào vùng cũ có thể mất hiệu lực |
| **Tái băm** (*rehash*) | Bảng băm mở rộng và phân bố lại các bucket | Bộ duyệt lưu vị trí bucket cũ không thể tiếp tục theo cách cũ |
| **Thay đổi tập đích duyệt** | Thêm cạnh trong lúc DFS/BFS | Có thể thăm hoặc không thăm cạnh mới tùy cách duyệt; kết quả không còn phù hợp giả định ban đầu |
| **Báo lỗi chủ động** | Bộ duyệt theo dõi phiên bản phát hiện cập nhật ngoài ý muốn | Ném ngoại lệ hoặc trả trạng thái lỗi thay vì tiếp tục |

Những hậu quả này **không tương đương**. “Mất hiệu lực” có thể chỉ có nghĩa API không bảo đảm kết quả, có thể là ngoại lệ được định nghĩa, hoặc có thể là truy cập bộ nhớ không hợp lệ trong ngôn ngữ quản lý bộ nhớ thủ công.

### 2.3. Ví dụ: xóa khi đang duyệt mảng

Giả sử mảng chứa:

```text
Vị trí:   0    1    2    3
Giá trị:  10   20   30   40
             ^
          bộ duyệt ở vị trí 1 (20)
```

Nếu xóa `20`, các phần tử phía sau dịch trái:

```text
Vị trí:   0    1    2
Giá trị:  10   30   40
             ^
       vị trí 1 giờ là 30
```

Nếu vòng lặp tăng chỉ số từ `1` lên `2` sau khi xóa, nó sẽ đọc `40` và **bỏ qua `30`**. Không cần có con trỏ treo mới phát sinh lỗi: chỉ một thay đổi ý nghĩa của vị trí là đủ.

## 3. Bảng quy tắc điển hình theo cấu trúc dữ liệu

Bảng sau mô tả **xu hướng phổ biến** để giải thích cơ chế. Quy tắc chính xác phải đọc trong tài liệu API của ngôn ngữ và loại container đang dùng.

| Cấu trúc | Thao tác | Bộ duyệt nào có thể mất hiệu lực? | Giải thích |
| --- | --- | --- | --- |
| Mảng kích thước cố định | Đổi giá trị ở vị trí hợp lệ | Thường giữ được vị trí; quy tắc phụ thuộc loại đối tượng và hợp đồng | Không chuyển vùng chứa; nhưng nội dung quan sát được thay đổi |
| Mảng động | Thêm phần tử làm **cấp phát lại** | Thường tất cả bộ duyệt/con trỏ/tham chiếu vào vùng chứa cũ | Toàn bộ phần tử có thể chuyển sang địa chỉ khác |
| Mảng động | Chèn/xóa giữa mảng dù **không** cấp phát lại | Những vị trí tại hoặc sau điểm cập nhật thường bị ảnh hưởng | Các phần tử bị dồn/di chuyển; vị trí “cuối” cũng có thể thay |
| Danh sách liên kết có nút ổn định | Thêm nút mà không xóa nút cũ | Thường giữ được bộ duyệt tới các nút hiện hữu | Nút cũ vẫn có địa chỉ ổn định |
| Danh sách liên kết có nút ổn định | Xóa một nút | Bộ duyệt/tham chiếu tới chính nút bị xóa | Nút không còn tồn tại |
| Bảng băm | Chèn kích hoạt rehash | Bộ duyệt dựa trên bảng bucket có thể mất hiệu lực diện rộng | Phân bố bucket thay đổi |
| Bảng băm | Xóa một phần tử | Ít nhất bộ duyệt đến phần tử bị xóa | Phần tử không còn thuộc tập hợp |
| Cây tìm kiếm cân bằng | Thêm nút/cân bằng lại | Với cây dựa trên nút ổn định, bộ duyệt tới nút cũ thường còn hợp lệ | Phép xoay đổi liên kết nhưng không nhất thiết hủy nút |
| Cây tìm kiếm cân bằng | Xóa nút | Ít nhất bộ duyệt trỏ đến nút bị xóa | Nút có thể bị hủy hoặc thay thế theo cách cài đặt |
| Heap lưu bằng mảng | Thêm/xóa rồi vun đống | Bộ duyệt theo vị trí có thể còn đọc được nhưng không còn cùng phần tử logic; cấp phát lại có thể làm địa chỉ cũ mất hiệu lực | Hoán đổi để phục hồi bất biến heap |
| Danh sách kề của đồ thị | Thêm cạnh vào vector kề hoặc xóa đỉnh | Bộ duyệt của danh sách kề hoặc đỉnh liên quan có thể bị ảnh hưởng | Mở rộng, dịch vị trí và thay quan hệ liên kết |

**Hai quy tắc đối với C++ cần phân biệt rõ:**

1. `std::vector`: khi chèn mà **có cấp phát lại**, toàn bộ iterator, reference và pointer vào các phần tử đều mất hiệu lực. Khi chèn **không cấp phát lại**, iterator/reference tại hoặc sau vị trí chèn mất hiệu lực; các vị trí trước đó còn được bảo đảm. `erase` làm mất hiệu lực iterator/reference tại hoặc sau vị trí xóa, kể cả `end()` cũ. `push_back` không cấp phát lại vẫn làm mất hiệu lực `end()` cũ.
2. `std::list`: `insert` không làm mất hiệu lực iterator/reference đến các phần tử đã có; `erase` chỉ làm mất hiệu lực các iterator/reference tới phần tử bị xóa. Với `std::unordered_map`, `rehash` làm mất hiệu lực **iterator**, nhưng không làm mất hiệu lực con trỏ/tham chiếu tới phần tử còn tồn tại; `erase` làm mất hiệu lực iterator/reference của phần tử bị xóa.

Điều này cho thấy không thể kết luận “đã mất iterator thì mọi reference cũng mất” hoặc “đã giữ được địa chỉ phần tử thì iterator vẫn duyệt được”. `std::deque` có quy tắc phức tạp hơn tùy chèn/xóa ở đầu, cuối hay giữa; cần tra đúng thao tác thay vì suy từ mảng hay danh sách liên kết.

## 4. Bộ duyệt và bất biến của từng cấu trúc

### 4.1. Mảng động: dung lượng, địa chỉ và phần tử logic

Mảng động thường duy trì bất biến `0 <= size <= capacity`. Khi hết dung lượng, `append` có thể cấp phát mảng mới, chuyển/sao chép phần tử, rồi giải phóng vùng cũ:

```text
Trước mở rộng:
  vùng A: [8][5][ ][ ]  size=2, capacity=4
              ↑
       con trỏ vào vùng A

Khi cần mở rộng:
  vùng B: [8][5][3][7][ ][ ][ ][ ]
  vùng A: không còn dùng

Con trỏ vào vùng A không tự chuyển sang vùng B.
```

Trong các ngôn ngữ có bộ nhớ được quản lý, trình biên dịch hoặc runtime có thể ẩn địa chỉ thực, nhưng **logic invalidation vẫn tồn tại**: số thứ tự thay đổi, bộ duyệt có thể gặp thay đổi phiên bản hoặc nhận tập phần tử khác. Việc dùng bộ gom rác không tự định nghĩa lại hợp đồng duyệt.

### 4.2. Danh sách liên kết: ổn định nút không có nghĩa xóa tùy ý

Danh sách liên kết đơn có dạng `A -> B -> C -> D`. Một bộ duyệt đang trỏ vào nút `B` có thể tiếp tục an toàn khi chèn `X` sau `C`, nếu nút hiện tại không bị hủy và API bảo đảm tính ổn định của nút. Nhưng nếu xóa `B`, địa chỉ nút ấy không thể dùng tiếp.

Với danh sách liên kết đơn, để xóa nút cần biết nút đứng trước hoặc dùng API xóa đặc biệt. Với danh sách liên kết đôi, iterator có thể chuyển cả hai chiều, nhưng việc xóa nút đang trỏ vẫn cần **lấy vị trí kế tiếp hợp lệ theo hợp đồng** rồi mới duyệt tiếp.

### 4.3. Bảng băm: rehash khác với xóa một phần tử

Bảng băm phân nhóm phần tử vào bucket theo mã băm. Khi tải tăng, nó có thể tăng số bucket rồi **rehash**. Dù cặp khóa–giá trị cũ vẫn còn, thứ tự và vị trí duyệt theo bucket có thể thay đổi hoàn toàn.

Ví dụ, bộ duyệt đang lưu `bucketIndex = 2` và vị trí thứ hai trong bucket. Sau khi số bucket tăng gấp đôi, phần tử ở bucket 2 có thể sang bucket khác. Tiếp tục từ chỉ số cũ sẽ không còn biểu diễn đúng “phần tử kế tiếp” theo trạng thái mới.

Một số API giữ ổn định **tham chiếu tới node** khi rehash nhưng hủy tính hợp lệ của iterator. Các API khác quản lý cả địa chỉ phần tử theo cách khác. Do vậy phải xét riêng ba cam kết: **iterator**, **reference/pointer**, và **thứ tự duyệt**.

### 4.4. Cây và heap: địa chỉ ổn định khác với thứ tự phần tử

Một cây tìm kiếm cân bằng dựa trên nút có thể xoay cây sau khi chèn nhưng vẫn giữ nguyên địa chỉ các nút cũ. Khi đó iterator trỏ đến một nút cụ thể có thể tiếp tục hợp lệ nếu API cam kết như vậy. Tuy nhiên, **xóa nút đang duyệt** vẫn làm nó mất hiệu lực; khóa được phép sửa hay không còn liên quan đến bất biến thứ tự tìm kiếm.

Heap nhị phân thường được cài bằng mảng. Sau thao tác chèn hoặc lấy gốc, thuật toán `sift-up`/`sift-down` có thể hoán đổi phần tử giữa các vị trí. Một chỉ số `i` không còn bảo đảm đang chứa **cùng phần tử logic**. Đây là lý do nhiều priority queue chỉ cung cấp thao tác thêm, xem/lấy phần tử ưu tiên nhất, **không phơi bày** iterator công khai với ngữ nghĩa ổn định.

### 4.5. Đồ thị: đúng bộ nhớ chưa chắc đúng thuật toán

Xét BFS đang duyệt danh sách kề của đỉnh `A`. Nếu một luồng khác thêm cạnh `A -> Z`, có ba câu hỏi khác nhau:

1. Iterator của danh sách kề còn hợp lệ hay không?
2. BFS có nhìn thấy cạnh vừa thêm hay không?
3. Dù chương trình không lỗi, kết quả BFS có còn đúng theo **đồ thị tại thời điểm bắt đầu** hay không?

Trong thuật toán đồ thị động, phải xác định **phiên bản đồ thị** được truy vấn hoặc chính sách chấp nhận thay đổi. Giữ an toàn bộ nhớ mới chỉ giải quyết câu hỏi thứ nhất.

## 5. Ba hợp đồng duyệt khi dữ liệu có thể thay đổi

Các thư viện chọn những chiến lược khác nhau để định nghĩa hành vi cập nhật đồng thời với việc duyệt.

| Chiến lược | Hành vi khi cấu trúc thay đổi | Lợi ích | Giới hạn/chi phí |
| --- | --- | --- | --- |
| **Fail-fast** | Phát hiện cập nhật không được phép và báo lỗi, thường bằng bộ đếm phiên bản | Phát hiện sớm vòng lặp dùng sai hợp đồng | Không phải cơ chế bảo đảm phát hiện mọi cuộc đua hoặc bảo đảm an toàn luồng |
| **Snapshot** | Duyệt một hình ảnh nhất quán của tập phần tử tại thời điểm xác định | Kết quả ổn định trước cập nhật về sau | Sao chép toàn bộ có thể tốn `O(n)` thời gian/bộ nhớ; snapshot nông không cố định nội dung đối tượng được tham chiếu |
| **Weakly consistent** | Cho phép tiếp tục khi có cập nhật, có thể thấy một số cập nhật mới hoặc không | Hữu ích cho cấu trúc đồng thời ưu tiên thông lượng | Không mặc nhiên bảo đảm một ảnh chụp nguyên tử, thứ tự cố định hay thấy đủ các thay đổi |

### 5.1. Fail-fast và bộ đếm phiên bản

Một thiết kế đơn giản gắn mỗi container một biến `modCount`. Bộ duyệt lưu `expectedModCount` khi khởi tạo. Mỗi lần gọi `next()`, nó so sánh hai giá trị:

```text
Container:
  items
  modCount = 0

iterator():
  return Iterator(index=0, expectedModCount=modCount)

insertOrErase(...):
  thay đổi cấu trúc
  modCount += 1

Iterator.next():
  if expectedModCount != container.modCount:
      throw ConcurrentModificationError
  if index >= container.size:
      throw StopIteration
  value = container.items[index]
  index += 1
  return value
```

Đây là **mã giả của một thiết kế**, không phải một API dùng chung. Nó cho thấy cập nhật từ bên ngoài iterator có thể bị phát hiện ở lần đọc kế tiếp. Nếu API cung cấp `iterator.remove()` thì phương thức này có thể cập nhật cả container lẫn phiên bản dự kiến của chính iterator, cho phép xóa phần tử cuối cùng đã trả về theo hợp đồng.

Thông thường kiểm tra phiên bản chỉ tốn thêm `O(1)` thao tác cho mỗi bước. Tuy nhiên, trong bối cảnh đa luồng, việc so sánh bộ đếm phiên bản mà **không có đồng bộ phù hợp** có thể bỏ sót thay đổi; fail-fast là cơ chế phát hiện lỗi lập trình theo nỗ lực tốt nhất, **không thay cho khóa, bộ nhớ nguyên tử hay cơ chế kiểm soát truy cập đồng thời**.

### 5.2. Snapshot: xác định thứ gì được chụp

`snapshot = list(collection)` tạo bản sao nông của các phần tử trong nhiều trường hợp Python. Cấu trúc danh sách mới không thay đổi khi container gốc thêm/xóa, nhưng nếu các phần tử là đối tượng có thể sửa, thay đổi **nội dung đối tượng** có thể vẫn xuất hiện qua cùng tham chiếu.

Snapshot có thể là:

- **Sao chép khóa/phần tử nông:** ổn định tập phần tử được duyệt, chưa chắc ổn định trạng thái sâu của mỗi phần tử.
- **Sao chép sâu:** cố định nhiều nội dung hơn nhưng tăng chi phí và không phải lúc nào cũng khả thi.
- **Snapshot theo phiên bản / cấu trúc bất biến:** nhiều bộ duyệt có thể chia sẻ phần lớn nút cũ; cần quy tắc quản lý phiên bản và bộ nhớ.

Vì vậy, câu “iterator là snapshot” vẫn chưa đủ: phải nói rõ nó cố định **thành viên, giá trị, thứ tự, hay toàn bộ quan hệ đối tượng**.

### 5.3. Weakly consistent và thay đổi đồng thời

Một số cấu trúc đồng thời cho phép duyệt trong khi các luồng khác thêm/xóa. Iterator có thể tiếp tục chạy mà không báo `ConcurrentModificationError`, song không bảo đảm các phần tử mới hoặc vừa bị xóa sẽ xuất hiện thế nào, trừ khi tài liệu API quy định rõ. Đây có thể là lựa chọn phù hợp cho thống kê, giám sát hoặc hiển thị gần thời gian thực.

Nếu cần **báo cáo chính xác tại một thời điểm**, phải dùng snapshot có bảo đảm nhất quán, khóa bảo vệ vùng đọc/cập nhật, hoặc một cơ chế phiên bản/giao dịch phù hợp; chỉ dùng iterator weakly consistent là chưa đủ.

## 6. Các ví dụ thực tế theo ngôn ngữ

### 6.1. Python: vòng lặp trên `list` có thể bỏ qua phần tử

Ví dụ sau **không** tạo ra một bản sao của `numbers`:

```python
numbers = [10, 20, 30, 40]

for value in numbers:
    if value == 20:
        numbers.remove(value)

print(numbers)  # [10, 30, 40]
```

Trong quá trình lặp, sau khi xóa `20`, vị trí kế tiếp có thể trỏ tới `40`; `30` bị bỏ qua. Ví dụ chỉ thể hiện một tình huống cụ thể; thay đổi danh sách khi đang lặp có thể làm bỏ sót, lặp lại hoặc cho kết quả khó dự đoán tùy kiểu thay đổi.

**Cách an toàn khi cần lọc: tạo kết quả mới rồi thay sau vòng duyệt.**

```python
numbers = [10, 20, 30, 40]
filtered = [value for value in numbers if value != 20]
numbers[:] = filtered
assert numbers == [10, 30, 40]
```

Chi phí thời gian và bộ nhớ phụ của phép lọc này là `O(n)`; gán lát cắt `numbers[:]` giữ nguyên đối tượng danh sách để các nơi đang tham chiếu chính danh sách đó có thể thấy nội dung mới. Tuy nhiên, **những iterator được tạo trước đó vẫn không có bảo đảm về ngữ nghĩa tiếp tục sau khi thay đổi**.

### 6.2. Python: `dict`/`set` có quy tắc khác `list`

Với các bộ duyệt `dict` và `set` thông thường của Python, thay đổi kích thước trong khi đang duyệt có thể kích hoạt `RuntimeError`. Ví dụ:

```python
counts = {"A": 0, "B": 3, "C": 0}

# Duyệt trên ảnh chụp danh sách khóa.
for key in list(counts):
    if counts[key] == 0:
        del counts[key]

assert counts == {"B": 3}
```

`list(counts)` chụp tập **khóa** trước vòng lặp (tốn `O(n)` bộ nhớ phụ). Nếu một chương trình chỉ thay **giá trị của khóa đã có**, điều này thường không đổi kích thước `dict` và có quy tắc khác với thêm/xóa khóa. Không nên khái quát việc “không tăng kích thước” thành bảo đảm tuyệt đối cho mọi biến thể và mọi thao tác cập nhật: hãy theo hợp đồng thư viện.

### 6.3. C++: dùng iterator do `erase` trả về

Trong `std::vector`, iterator tại và sau vị trí bị xóa mất hiệu lực. Sau `erase(it)`, sử dụng lại `it` cũ là sai hợp đồng; cần lấy iterator hợp lệ do `erase` trả về.

```cpp
#include <vector>

int main() {
    std::vector<int> values{1, 2, 3, 4, 5, 6};

    for (auto it = values.begin(); it != values.end();) {
        if (*it % 2 == 0) {
            it = values.erase(it); // iterator tới phần tử tiếp theo
        } else {
            ++it;
        }
    }
    // values = {1, 3, 5}
}
```

`erase` từng phần tử trên `vector` có thể dồn dữ liệu và tốn `O(n)` cho mỗi lần xóa; nếu cần xóa nhiều phần tử, mẫu gom bằng `std::erase_if` (C++20) hoặc `remove_if` kết hợp `erase` có thể giảm chi phí dịch chuyển. **Đúng về iterator** không đồng nghĩa đã tối ưu về thời gian.

Đối với `std::list`, vòng lặp tương tự có thể dùng `erase` để chuyển sang nút kế tiếp mà không làm mất iterator đến những nút còn lại. Với `std::unordered_map`, nếu vòng lặp xóa phần tử hiện tại, `erase(it)` cũng trả iterator kế tiếp hợp lệ; nhưng **chèn có thể dẫn đến rehash**, nên không được tùy tiện chèn thêm trong cùng vòng lặp nếu giữ iterator cũ.

### 6.4. C++: lưu reference qua thao tác mở rộng mảng động

```cpp
std::vector<int> values;
values.push_back(10);
int& first = values[0];

values.push_back(20); // có thể gây cấp phát lại
// Không dùng first nữa nếu push_back đã cấp phát lại.
```

Nếu cần bảo đảm không cấp phát lại trong một số lần thêm, `reserve` có thể chuẩn bị dung lượng đủ lớn trước khi lấy iterator/reference; nhưng `reserve` **tự nó có thể gây cấp phát lại**, và khi vượt dung lượng đã dự trữ thì rủi ro quay lại. Giải pháp cũng có thể là dùng khóa hoặc chỉ số và tìm lại phần tử theo hợp đồng, hoặc chọn container có quy tắc ổn định nút phù hợp.

## 7. Cập nhật an toàn khi đang duyệt: chọn chiến lược theo yêu cầu

| Nhu cầu | Cách tiếp cận | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| Xóa các phần tử thỏa điều kiện | Lọc sang dãy mới, rồi thay vùng chứa | Dễ hiểu, ít sai lệch vị trí | Có thể cần `O(n)` bộ nhớ phụ; với mảng, sao chép/dịch chuyển có chi phí |
| Xóa trong vòng lặp nhưng API hỗ trợ | Dùng `iterator.remove()` hoặc giá trị trả về từ `erase` | Không cần tìm lại phần tử sau mỗi lần xóa | Phải dùng đúng hợp đồng container và kiểm tra chi phí |
| Chỉ cần duyệt tập khóa ban đầu | Chụp `list(keys)` rồi duyệt | Thứ tự/tập khóa ban đầu được cố định ở mức snapshot | Giá trị gắn với khóa có thể tiếp tục thay đổi |
| Cần kết quả nhất quán của toàn bộ đồ thị | Snapshot có phiên bản hoặc bảo vệ bằng khóa | Thuật toán làm việc trên một phiên bản xác định | Chi phí tạo phiên bản, giữ bộ nhớ hoặc khóa |
| Cần đọc gần thời gian thực trên cấu trúc đồng thời | Iterator weakly consistent được API bảo đảm | Tránh giữ khóa đọc trong thời gian dài ở một số thiết kế | Dữ liệu mới/xóa có thể được quan sát không đồng nhất |
| Cần tránh cấp phát lại mảng động | Dự trữ dung lượng trước khi tạo iterator | Giảm khả năng invalidation do mở rộng | Không giải quyết invalidation do chèn/xóa ở giữa và không bảo đảm khi vượt dung lượng |

### 7.1. Quy trình kiểm tra trước khi sửa code

1. **Xác định phần tử nào đang được duyệt.** Iterator đại diện địa chỉ nút, chỉ số, khóa, bucket hay phiên bản dữ liệu?
2. **Liệt kê mọi thao tác cập nhật**, kể cả những hàm được gọi gián tiếp trong thân vòng lặp: thêm/xóa, sắp xếp, mở rộng, rehash hoặc sửa khóa.
3. **Đọc quy tắc invalidation của đúng container và đúng thao tác.** Tránh lấy quy tắc của `list` áp cho `vector` hoặc ngược lại.
4. **Xác định ngữ nghĩa cần giữ:** chỉ cần không bị lỗi, phải duyệt đúng một lần mỗi phần tử ban đầu, hay phải thấy cả phần tử mới?
5. **Chọn cơ chế**: iterator-aware erase, lọc sau vòng lặp, snapshot, khóa hoặc phiên bản.
6. **Phân tích chi phí**: snapshot, dịch chuyển phần tử, cấp phát lại, khóa và giữ phiên bản có thể làm thay đổi đáng kể thời gian/bộ nhớ.
7. **Kiểm thử các tình huống biên**: tập rỗng, xóa phần tử đầu/cuối, xóa nhiều phần tử liền nhau, cập nhật kích hoạt cấp phát lại/rehash, và cập nhật đồng thời nếu API cho phép.

### 7.2. Quy tắc thiết kế API cho bộ duyệt

Nếu tự xây một container, hãy ghi rõ trong tài liệu:

- Iterator có giữ một phiên bản cố định hay đọc trạng thái đang sống?
- Thao tác nào làm iterator, reference và pointer mất hiệu lực? Có sự khác biệt giữa cập nhật giá trị và cập nhật cấu trúc không?
- Có được xóa phần tử đang duyệt không? Nếu có, gọi phương thức nào và nhận lại vị trí kế tiếp ra sao?
- Khi container bị hủy, chuyển quyền sở hữu, di chuyển, sao chép hoặc cấp phát lại, iterator cũ có còn hợp lệ không?
- Trong môi trường nhiều luồng, có bảo đảm nào về đồng bộ, khả năng quan sát cập nhật và thứ tự duyệt?
- Chi phí khởi tạo iterator, gọi `next()`, duyệt toàn bộ và tạo snapshot là bao nhiêu?

Một API tốt cho người dùng **hợp đồng có thể kiểm tra được**, thay vì dựa trên tình cờ “vòng lặp thử trên máy hiện tại vẫn chạy”.

## 8. Bài tập tự kiểm tra

**Bài 1 — Chỉ số thay đổi.** Danh sách `[1, 2, 3, 4, 5]` được duyệt theo chỉ số tăng. Tại `i = 1`, chương trình xóa phần tử `2` rồi tăng `i`. Phần tử nào bị bỏ qua? Hãy mô tả cách sửa nếu muốn duyệt mọi phần tử còn lại đúng một lần.

**Bài 2 — Mảng động và dung lượng.** Có một `std::vector` với `size = capacity = 8`. Bạn lấy `auto it = v.begin()`, rồi gọi `v.push_back(x)`. Hãy cho biết tại sao không được tiếp tục dùng `it`; nếu trước đó `capacity = 16` thì quy tắc nào thay đổi?

**Bài 3 — Danh sách liên kết.** Bộ duyệt đang ở nút `B` trong danh sách `A -> B -> C`. Phân tích hai thao tác: (a) chèn nút `X` sau `C`; (b) xóa nút `B`. Với một API danh sách nút ổn định, iterator tới `B` có thể tiếp tục dùng trong từng trường hợp không?

**Bài 4 — Bảng băm.** Một `unordered_map` tăng số bucket do rehash. Phân biệt số phận của iterator với reference đến phần tử chưa bị xóa trong C++ và giải thích vì sao không được coi chúng là cùng loại bảo đảm.

**Bài 5 — Duyệt đồ thị có thay đổi.** BFS bắt đầu tại `A` trên một đồ thị có thể được cập nhật từ luồng khác. Hãy chỉ ra ít nhất ba đặc tính khác nhau cần quy định nếu yêu cầu kết quả BFS ứng với đồ thị tại thời điểm bắt đầu.

**Bài 6 — Chọn chiến lược.** Một dịch vụ muốn duyệt toàn bộ danh sách yêu cầu đang chờ để tính báo cáo nhất quán; trong lúc báo cáo chạy, các luồng khác vẫn thêm/xóa yêu cầu. Chọn fail-fast, weakly consistent hay snapshot/đồng bộ có phiên bản? Giải thích lựa chọn và chi phí có thể phát sinh.

<details>
<summary>Gợi ý đáp án</summary>

1. Sau khi xóa `2`, dãy là `[1, 3, 4, 5]`, tăng `i` từ `1` lên `2` sẽ bỏ qua `3`. Khi xóa tại chỉ số hiện tại, không tăng `i` ở lượt đó; hoặc lọc sang dãy mới sau khi duyệt.
2. `size = capacity` khiến `push_back` phải cấp phát lại để chứa thêm phần tử, làm iterator cũ mất hiệu lực. Nếu `capacity = 16` và chưa cấp phát lại, iterator tới các phần tử trước vị trí thêm ở cuối vẫn hợp lệ, nhưng `end()` cũ mất hiệu lực.
3. (a) Bộ duyệt `B` còn hợp lệ nếu API bảo đảm việc chèn không hủy nút cũ. (b) Không: xóa chính `B` làm iterator tới nó mất hiệu lực.
4. `rehash` làm iterator của `std::unordered_map` mất hiệu lực nhưng reference/pointer tới phần tử còn tồn tại vẫn được bảo đảm hợp lệ; vì iterator phụ thuộc cách đi qua bucket, còn phần tử có thể giữ địa chỉ nút.
5. Cần xác định phiên bản đồ thị, bảo vệ dữ liệu khỏi invalidation hoặc sử dụng snapshot, và bảo đảm danh sách cạnh/đỉnh được duyệt là của cùng phiên bản. Cũng phải xác định chính sách xử lý các cập nhật đến sau thời điểm bắt đầu.
6. Snapshot có bảo đảm nhất quán, hoặc khóa/phiên bản giao dịch phù hợp, mới đáp ứng báo cáo tại một thời điểm. Weakly consistent có thể bỏ sót hoặc thấy thay đổi ở thời điểm khác; fail-fast chỉ phát hiện một số sửa đổi và buộc báo cáo làm lại. Cần tính bộ nhớ giữ snapshot, chi phí đồng bộ và thời gian lưu phiên bản.

</details>

## 9. Ghi nhớ

**Bộ duyệt là một hợp đồng giữa trạng thái duyệt và cấu trúc lưu trữ.** Thao tác thêm/xóa hoặc tổ chức lại bộ nhớ có thể làm con trỏ treo, thay ý nghĩa chỉ số, hủy vị trí bucket hoặc thay thứ tự phần tử. Độ an toàn phụ thuộc vào **loại container, thao tác cập nhật và quy tắc của API**, không thể suy chỉ từ tên gọi “iterator”.

Đối với mảng, danh sách liên kết, bảng băm, cây, heap hay đồ thị, hãy phân biệt ba câu hỏi: **vị trí duyệt còn hợp lệ không, phần tử đang đại diện có còn giống trước không, và kết quả thuật toán có còn đúng theo phiên bản dữ liệu mong muốn không?** Khi cần cập nhật trong lúc duyệt, hãy chọn phương thức xóa được API hỗ trợ, lọc sau vòng lặp, snapshot hoặc đồng bộ phù hợp; sau đó đánh giá thêm chi phí thời gian và bộ nhớ.
