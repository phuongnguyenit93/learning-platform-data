# Căn chỉnh, phần đệm và chi phí thông tin phụ của nút

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Bộ nhớ và biểu diễn

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **căn chỉnh bộ nhớ (alignment)**, **phần đệm (padding)** và lý do kích thước một cấu trúc có thể lớn hơn tổng kích thước các trường.
2. Phân biệt **đệm giữa các trường** với **đệm cuối cấu trúc**, và hiểu cách chúng ảnh hưởng đến từng phần tử trong mảng.
3. Ước lượng chi phí của **payload**, **con trỏ/liên kết**, **metadata** và **bộ cấp phát** cho nút của danh sách, cây hoặc đồ thị.
4. Dùng **sizeof**, **alignof** và **offsetof** trong C++ để quan sát layout trên nền tảng đang chạy, không coi ví dụ 64-bit là tiêu chuẩn cho mọi máy.
5. So sánh các cách biểu diễn theo cả **bộ nhớ** lẫn **hiệu năng truy cập**, nhận diện các đánh đổi khi đổi thứ tự trường, dùng mảng, chỉ số hoặc bộ nhớ cấp phát theo nhóm.

## 1. Vì sao chỉ đếm số trường là chưa đủ?

Giả sử cần lưu một triệu số nguyên 32-bit. Nếu chỉ tính **4 byte dữ liệu cho mỗi số**, lượng dữ liệu là:

~~~text
1.000.000 × 4 byte = 4.000.000 byte ≈ 4 MB (hệ thập phân)
~~~

Nhưng nếu mỗi số nằm trong một **nút danh sách liên kết**, nút còn cần chỉ đường đến nút tiếp theo. Trên một nền tảng phổ biến có con trỏ 8 byte và yêu cầu căn chỉnh con trỏ theo mốc 8 byte, một nút chứa **4 byte giá trị** và **8 byte con trỏ** lại có thể chiếm **16 byte**.

~~~text
Nút danh sách liên kết đơn, ví dụ 64-bit:

| 4 byte value | 4 byte đệm | 8 byte next |
0              4            8             16

Kích thước dữ liệu hữu ích:       4 byte
Kích thước nút theo sizeof:       16 byte
Chi phí ngoài payload trong nút:  12 byte
~~~

Với một triệu nút, riêng phần thân nút đã chiếm xấp xỉ **16 MB**, gấp **4 lần** 4 MB payload. Đó **chưa** tính chi phí của từng lần cấp phát động, phân mảnh bộ nhớ hoặc cấu trúc quản lý danh sách.

Điều này không khiến danh sách liên kết trở thành một cấu trúc “sai”. Liên kết giữa các nút giúp thao tác trên quan hệ nút trong một số tình huống thuận tiện hơn. Tuy nhiên, muốn đánh giá cấu trúc dữ liệu, cần biết ta đã trả thêm bao nhiêu bộ nhớ để có những khả năng ấy.

## 2. Căn chỉnh bộ nhớ là gì?

**Căn chỉnh (alignment)** là yêu cầu về địa chỉ bắt đầu hợp lệ của một đối tượng trong bộ nhớ. Ví dụ, nếu một loại dữ liệu yêu cầu căn chỉnh **8 byte**, địa chỉ bắt đầu của nó thường phải là bội số của 8.

~~~text
Địa chỉ byte:  0  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15
Mốc bội số 8:  ^                       ^
~~~

Các kiểu dữ liệu có thể có yêu cầu căn chỉnh khác nhau. Một cấu hình thường gặp trong chương trình C++ chạy trên môi trường 64-bit là:

| Kiểu dữ liệu | Kích thước minh họa | Căn chỉnh minh họa |
| --- | ---: | ---: |
| char / std::uint8_t | 1 byte | 1 byte |
| std::uint32_t | 4 byte | 4 byte |
| std::uint64_t | 8 byte | 8 byte |
| Con trỏ thông thường, ví dụ Node* | 8 byte | 8 byte |

**Các số này là ví dụ, không phải cam kết di động.** Nền tảng, ABI (quy ước nhị phân), trình biên dịch, chế độ biên dịch và kiểu cụ thể có thể cho kết quả khác. Đặc biệt, “máy 64-bit” tự nó chưa đủ để xác định mọi kích thước và căn chỉnh.

### Vì sao có yêu cầu căn chỉnh?

Căn chỉnh giúp chương trình tuân thủ quy tắc biểu diễn của nền tảng và thường tạo điều kiện để CPU truy cập các giá trị có kích thước cố định hiệu quả. Một số kiến trúc/hướng dẫn máy có thể xử lý truy cập không căn chỉnh với chi phí cao hơn; trường hợp khác có thể hạn chế hoặc gây lỗi nếu truy cập sai cách.

Trong C++, truy cập một đối tượng qua con trỏ **không đáp ứng yêu cầu căn chỉnh của kiểu đó** có thể gây **hành vi không xác định (undefined behavior)**. Vì vậy, không thể xem việc ép địa chỉ bất kỳ thành con trỏ đến một struct là cách cài đặt di động.

**Phân biệt:** Căn chỉnh kiểu dữ liệu là quy tắc về **địa chỉ đối tượng**; kích thước **cache line** (ví dụ 64 byte trên nhiều CPU) là đặc tính phân cấp bộ nhớ. Hai khái niệm liên quan đến hiệu năng nhưng **không đồng nhất**.

## 3. Padding: vì sao có những byte không chứa payload?

**Phần đệm (padding)** là những byte được chèn để đặt trường hoặc đối tượng tiếp theo tại địa chỉ đáp ứng căn chỉnh. Hai loại thường gặp là:

- **Đệm giữa các trường (internal padding):** Nằm giữa hai thành viên trong struct.
- **Đệm cuối (tail padding):** Nằm sau thành viên cuối để kích thước mỗi phần tử phù hợp với căn chỉnh khi đặt nhiều struct liên tiếp trong mảng.

Xét cấu trúc sau:

~~~cpp
#include <cstdint>

struct LooseNode {
    std::uint8_t state;    // 1 byte
    LooseNode* next;       // con trỏ, giả sử 8 byte
    std::uint32_t value;   // 4 byte
};
~~~

Giả sử con trỏ cần căn chỉnh 8 byte, **value** cần 4 byte và căn chỉnh toàn struct là 8 byte:

~~~text
Byte offset:    0       1..7          8..15          16..19       20..23
              +-------+-------------+-------------+------------+----------+
LooseNode     | state | padding (7) | next (8)    | value (4)  | đệm (4) |
              +-------+-------------+-------------+------------+----------+

sizeof(LooseNode) = 24 byte
Payload nghiệp vụ nếu chỉ tính state và value = 1 + 4 = 5 byte
Con trỏ liên kết = 8 byte; padding = 7 + 4 = 11 byte
~~~

Lưu ý: **next** là thông tin điều hướng cấu trúc, không phải payload nghiệp vụ trong ví dụ này. Tỷ lệ overhead vì thế phụ thuộc vào điều gì được coi là dữ liệu có ích của ứng dụng.

### Vì sao phải có đệm cuối?

Giả sử phần cuối **value** nằm ở byte offset 19. Nếu struct chỉ dài 20 byte, trong mảng **LooseNode nodes[2]**, phần tử thứ hai sẽ bắt đầu ở offset 20, không chia hết cho 8. Đệm cuối đưa kích thước từ 20 lên **24 byte**, để phần tử kế tiếp bắt đầu tại địa chỉ hợp lệ:

~~~text
nodes[0] bắt đầu offset 0
nodes[1] bắt đầu offset 24
nodes[2] bắt đầu offset 48

Khoảng cách giữa hai phần tử = sizeof(LooseNode) = 24 byte
~~~

Kích thước struct thường là bội số của căn chỉnh của chính struct. Với mảng các phần tử có cùng kiểu, nhờ đó từng phần tử tiếp theo có thể được đặt hợp lệ.

### Thay thứ tự trường có thể giảm padding

Xét đúng ba loại trường ở trên nhưng đổi thứ tự:

~~~cpp
struct CompactNode {
    CompactNode* next;     // 8 byte
    std::uint32_t value;   // 4 byte
    std::uint8_t state;    // 1 byte
};
~~~

~~~text
Byte offset:    0..7           8..11        12           13..15
              +-------------+------------+------------+-----------+
CompactNode   | next (8)    | value (4)  | state (1)  | đệm (3)  |
              +-------------+------------+------------+-----------+

sizeof(CompactNode) = 16 byte trên cấu hình đang giả định
Tiết kiệm: 24 - 16 = 8 byte mỗi nút
~~~

Với một triệu nút, chỉ riêng phần thân nút có thể giảm khoảng **8 MB**. Trình biên dịch C++ thông thường **giữ thứ tự khai báo thành viên** theo quy tắc của ngôn ngữ, vì thế đổi thứ tự trường trong mã nguồn là một cách chủ động thay đổi layout.

**Nhưng không nên đổi thứ tự tùy tiện** với struct có layout là giao thức nhị phân, đối tượng được trao đổi giữa thư viện/ABI, định dạng tệp, hoặc mã phụ thuộc offset. Thứ tự trường cũng có thể mang ý nghĩa khi khởi tạo, nên cần xem xét ngữ nghĩa chương trình.

## 4. Đo layout bằng sizeof, alignof và offsetof

Thay vì ghi nhớ một bảng kích thước cho mọi hệ thống, hãy để chương trình in thông tin **trên chính nền tảng đang chạy**:

~~~cpp
#include <cstddef>
#include <cstdint>
#include <iostream>

struct SingleNode {
    std::uint32_t value;
    SingleNode* next;
};

struct DoubleNode {
    std::uint32_t value;
    DoubleNode* prev;
    DoubleNode* next;
};

struct LooseNode {
    std::uint8_t state;
    LooseNode* next;
    std::uint32_t value;
};

struct CompactNode {
    CompactNode* next;
    std::uint32_t value;
    std::uint8_t state;
};

int main() {
    std::cout << "pointer: " << sizeof(void*) << " bytes\n";
    std::cout << "uint32_t: " << sizeof(std::uint32_t) << " bytes\n";
    std::cout << "SingleNode sizeof/alignof: "
              << sizeof(SingleNode) << "/" << alignof(SingleNode) << "\n";
    std::cout << "DoubleNode sizeof/alignof: "
              << sizeof(DoubleNode) << "/" << alignof(DoubleNode) << "\n";
    std::cout << "LooseNode sizeof/alignof: "
              << sizeof(LooseNode) << "/" << alignof(LooseNode) << "\n";
    std::cout << "CompactNode sizeof/alignof: "
              << sizeof(CompactNode) << "/" << alignof(CompactNode) << "\n";
    std::cout << "LooseNode.next offset: "
              << offsetof(LooseNode, next) << "\n";
    std::cout << "LooseNode.value offset: "
              << offsetof(LooseNode, value) << "\n";
    std::cout << "CompactNode.state offset: "
              << offsetof(CompactNode, state) << "\n";
}
~~~

Ví dụ kết quả trên một ABI phổ biến có con trỏ 8 byte và căn chỉnh 8 byte:

~~~text
pointer: 8 bytes
uint32_t: 4 bytes
SingleNode sizeof/alignof: 16/8
DoubleNode sizeof/alignof: 24/8
LooseNode sizeof/alignof: 24/8
CompactNode sizeof/alignof: 16/8
LooseNode.next offset: 8
LooseNode.value offset: 16
CompactNode.state offset: 12
~~~

Ý nghĩa:

| Công cụ | Câu hỏi trả lời | Điều không nên suy ra |
| --- | --- | --- |
| **sizeof(T)** | Một đối tượng kiểu T chiếm bao nhiêu byte trong layout của kiểu? | Không bao gồm mọi chi phí ngoài đối tượng do allocator quản lý |
| **alignof(T)** | Đối tượng kiểu T yêu cầu căn chỉnh bao nhiêu byte? | Không cho biết toàn bộ đặc tính cache hay tốc độ truy cập |
| **offsetof(T, field)** | Thành viên field bắt đầu tại offset bao nhiêu byte trong T? | Không phải một cơ chế chung cho mọi kiểu lớp phức tạp |

Trong C++, **offsetof** được dùng an toàn, di động theo chuẩn cho các kiểu **standard-layout** như các struct đơn giản trên. Nếu một lớp có layout phức tạp, quy tắc có thể khác và cần kiểm tra yêu cầu của ngôn ngữ/trình biên dịch.

> Ví dụ dùng **std::uint32_t** để diễn đạt rõ “giá trị 32-bit”; kiểu này chỉ có sẵn khi nền tảng cung cấp kiểu số nguyên có đúng 32 bit. Các kết quả đo vẫn phải kiểm chứng trên môi trường biên dịch thực tế.

## 5. Chi phí thông tin phụ của một nút gồm những gì?

Với một cấu trúc dạng nút, ta nên phân biệt các nhóm byte sau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Payload** | Dữ liệu nghiệp vụ cần lưu | key, value, tên, trạng thái |
| **Liên kết/metadata cấu trúc** | Hỗ trợ duyệt, thay đổi quan hệ, giữ bất biến | next, prev, parent, left, right, màu nút, chiều cao |
| **Padding** | Đáp ứng căn chỉnh của trường hoặc đối tượng | Khoảng trống giữa value và next |
| **Overhead bộ cấp phát** | Quản lý một lần xin/cấp phát vùng nhớ | Header allocator, thông tin khối, vùng làm tròn kích thước |
| **Bộ nhớ phụ của cấu trúc bao ngoài** | Quản lý tập hợp các nút | head, tail, root, số lượng phần tử, bảng chỉ mục |

**sizeof(Node)** chỉ phản ánh các thành viên và padding **nằm trong đối tượng Node**. Nó không nhất thiết tính header của heap allocator, khoảng trống do phân mảnh bên ngoài, bộ nhớ của con trỏ quản lý toàn bộ danh sách hay vùng dự trữ của container.

Khi ước lượng, ta có thể bắt đầu bằng:

~~~text
Số byte thân nút ≈ N × sizeof(Node)

Tổng bộ nhớ thực tế ≈
    N × sizeof(Node)
  + chi phí các lần cấp phát (nếu có)
  + bộ nhớ quản lý cấu trúc bao ngoài
  + dung lượng dự trữ và phân mảnh (nếu có)
~~~

Đây là **mô hình lập ngân sách**, không phải công thức cho kết quả chính xác trên mọi runtime. Chi phí allocator có thể đã được nội bộ làm tròn theo lớp kích thước; cũng có thể được gộp lại khi nhiều nút dùng chung một vùng cấp phát.

### 5.1. Nút danh sách liên kết đơn

~~~cpp
struct SingleNode {
    std::uint32_t value;
    SingleNode* next;
};
~~~

Với giả định căn chỉnh ở các phần trên:

- **Payload:** 4 byte cho value.
- **Liên kết:** 8 byte cho next.
- **Padding:** 4 byte giữa value và next.
- **sizeof(SingleNode): 16 byte**, trong đó **12 byte** không phải payload.

Tỷ lệ phần thân nút so với payload là **16 / 4 = 4 lần**.

### 5.2. Nút danh sách liên kết đôi

~~~cpp
struct DoubleNode {
    std::uint32_t value;
    DoubleNode* prev;
    DoubleNode* next;
};
~~~

Trên cùng giả định:

- **Payload:** 4 byte.
- **Hai liên kết:** 8 + 8 = 16 byte.
- **Padding:** 4 byte.
- **sizeof(DoubleNode): 24 byte**, trong đó **20 byte** không phải payload.

Danh sách liên kết đôi hỗ trợ đi cả hai chiều và có thể hỗ trợ xóa nút khi đã có tham chiếu đến nút thuận tiện hơn, nhưng thông tin **prev** tiêu tốn bộ nhớ; mỗi thao tác cũng phải duy trì đúng cả hai chiều liên kết.

### 5.3. Một triệu phần tử: con số cụ thể

Các số dưới đây tính theo **byte thập phân** và **chỉ tính vùng chứa phần tử**, chưa cộng allocator/container:

| Biểu diễn | Byte mỗi phần tử | 1.000.000 phần tử | So với mảng uint32_t |
| --- | ---: | ---: | ---: |
| Mảng các giá trị std::uint32_t liên tiếp | 4 | 4 MB | 1 lần |
| Một triệu **SingleNode** | 16 | 16 MB | 4 lần |
| Một triệu **DoubleNode** | 24 | 24 MB | 6 lần |
| Một triệu **CompactNode** (có thêm state) | 16 | 16 MB | Không hoàn toàn cùng payload |
| Một triệu **LooseNode** (có thêm state) | 24 | 24 MB | Không hoàn toàn cùng payload |

Hai dòng cuối có trường **state** nên chỉ dùng để đánh giá **ảnh hưởng của thứ tự trường**, không nên kết luận chúng thay thế trực tiếp cho các phần tử chỉ chứa số nguyên.

Nếu N tăng gấp đôi, các biểu diễn trên đều có **độ phức tạp bộ nhớ O(N)**. Tuy nhiên, hệ số 4, 16 hay 24 byte/phần tử khiến **dung lượng thực tế** khác đáng kể. Big-O giúp mô tả tốc độ tăng, nhưng không thể tự thay thế bảng tính byte khi thiết kế theo giới hạn RAM.

## 6. Cây, heap và đồ thị cũng phải trả giá cho biểu diễn

### Cây nhị phân

Một nút cây tìm kiếm nhị phân có thể cần **key**, **left**, **right**, đôi khi còn có **parent**, **height**, **color** hoặc **subtree_size** để duy trì các tính chất phục vụ thao tác.

~~~cpp
struct TreeNode {
    std::uint32_t key;
    TreeNode* left;
    TreeNode* right;
};
~~~

Với con trỏ 8 byte và căn chỉnh 8 byte, **sizeof(TreeNode)** thường là **24 byte**: key 4 byte, padding 4 byte và hai con trỏ 16 byte. Nếu bổ sung parent hoặc trường cân bằng, chi phí có thể tăng theo **thành viên mới và padding phát sinh**.

Tính đúng của cây phụ thuộc **bất biến quan hệ** (ví dụ thứ tự khóa, cân bằng khi cần), còn layout quyết định chi phí biểu diễn những quan hệ ấy.

### Heap

**Heap nhị phân** thường được cài trên một **mảng động**. Với phần tử ở chỉ số i, vị trí con có thể tính từ i mà không cần lưu con trỏ left/right tại từng nút. Điều đó có thể giảm overhead cho liên kết.

Đổi lại, mảng động có thể giữ **capacity lớn hơn size** và đôi khi phải cấp phát lại, di chuyển phần tử khi tăng dung lượng. Heap vẫn cần chi phí tính toán để duy trì bất biến ưu tiên trong các thao tác thêm và lấy phần tử cực trị.

### Đồ thị

Với đồ thị, **danh sách kề**, **ma trận kề** và các cách lưu cạnh bằng mảng có mô hình bộ nhớ khác nhau:

- **Danh sách kề:** Thường cần O(V + E) dung lượng theo số đỉnh V và số cạnh E, nhưng danh sách, nút cạnh hoặc container riêng cho từng đỉnh có metadata và dung lượng dự trữ.
- **Ma trận kề:** Cần O(V²) ô biểu diễn, có thể lãng phí nếu đồ thị thưa; thuận tiện để kiểm tra nhanh sự tồn tại của cạnh nếu biết chỉ số đỉnh.
- **Lưu cạnh liên tiếp theo chỉ số/offset:** Có thể hạn chế con trỏ cho từng cạnh, thuận lợi cho duyệt tuần tự, nhưng cập nhật cấu trúc động có thể phức tạp hoặc tốn chi phí.

Hai biểu diễn đều có thể mang **cùng tập đỉnh và cạnh**; chi phí bộ nhớ và thao tác phụ thuộc cách tổ chức, kiểu phần tử, mức độ thưa và nhu cầu cập nhật.

### Bảng băm

Bảng băm có thể cần **mảng bucket/slot**, thông tin trạng thái ô, hash hoặc liên kết va chạm, và **dung lượng dự phòng** để giữ hệ số tải phù hợp. Vì vậy không nên suy luận bộ nhớ của map chỉ bằng tổng số byte của các cặp khóa–giá trị.

Một số cài đặt lưu phần tử ngay trong bảng, một số dùng các nút cấp phát riêng; hai phương án có đặc tính locality, di chuyển phần tử và chi phí metadata khác nhau.

## 7. Vì sao chi phí byte ảnh hưởng đến tốc độ?

**Căn chỉnh và padding là câu chuyện về tính hợp lệ của layout; locality là câu chuyện về việc CPU truy cập dữ liệu.** Hai vấn đề có liên hệ nhưng không phải một.

### 7.1. Dữ liệu liên tiếp và cache locality

Nếu ta duyệt một mảng số nguyên, các giá trị thường nằm cạnh nhau trong bộ nhớ. CPU có thể tận dụng bộ nhớ đệm (cache), việc lấy trước dữ liệu (prefetch) và số lần truy cập vùng nhớ tương đối ít.

~~~text
Mảng liên tiếp:
[v0][v1][v2][v3][v4][v5][v6][v7] ...
     duyệt tuần tự theo vị trí

Danh sách nút cấp phát rời rạc:
[v0|next] -----> [v1|next] --------> [v2|next] ...
    các nút có thể ở những vùng nhớ xa nhau
~~~

Trong danh sách liên kết, việc biết nút tiếp theo có thể phụ thuộc vào **đọc con trỏ next của nút hiện tại**. Chuỗi phụ thuộc này gọi là **pointer chasing**; nếu các nút nằm rải rác, có thể xảy ra nhiều lần trượt cache.

Do đó, một thao tác duyệt toàn bộ mảng và danh sách liên kết đều là **O(N)** nhưng **thời gian thực tế** có thể khác nhiều. Không thể lấy O(N) để kết luận chúng có hiệu năng ngang nhau.

### 7.2. Metadata làm giảm mật độ dữ liệu hữu ích

Nếu mỗi phần tử payload 4 byte được lưu trong nút 16 byte, cùng một dung lượng bộ nhớ có thể chứa ít hơn nhiều giá trị so với mảng 4 byte/phần tử. Đệm và con trỏ khiến nhiều byte được tải vào cache nhưng không trực tiếp là dữ liệu nghiệp vụ.

Tuy nhiên, nếu thao tác chủ đạo là **chèn/xóa nút đã biết vị trí trong danh sách**, chi phí liên kết có thể đổi lại thao tác phù hợp hơn. Thiết kế cần xem **khối lượng công việc thực tế** thay vì chỉ tối thiểu hóa số byte.

### 7.3. Cấp phát động và phân mảnh

Khi mỗi nút dùng một lần **new/malloc**, chương trình có thể phải trả thêm chi phí quản lý cấp phát, đồng bộ bộ cấp phát, làm tròn kích thước và phân mảnh. Con số cụ thể thay đổi theo allocator và thời điểm chạy; **không có một khoản “8 byte overhead” cố định cho mọi nút và mọi môi trường**.

Ngược lại, mảng động hoặc **memory pool** có thể cấp phát một vùng lớn rồi phân phối các phần tử trong đó. Cách này đôi khi cải thiện locality và giảm số lần cấp phát riêng, nhưng có thể giữ lại dung lượng dư và cần quản lý vòng đời đối tượng cẩn thận.

## 8. Giảm overhead như thế nào cho hợp lý?

### 8.1. Xem lại thứ tự các trường

Nhóm các trường có căn chỉnh lớn cùng nhau có thể giảm padding trong một struct. Như ví dụ **LooseNode 24 byte → CompactNode 16 byte** trong giả định 64-bit. Hãy đo bằng **sizeof/alignof/offsetof** vì lợi ích thay đổi theo nền tảng, đồng thời kiểm tra các ràng buộc ABI và serialization.

### 8.2. Chỉ lưu những liên kết cần dùng

Nếu chỉ cần đi tới nút kế tiếp, **singly linked list** có thể đủ; nếu bắt buộc đi hai chiều hoặc xóa nút ở vị trí đã có tham chiếu, **doubly linked list** có thể đáng phần con trỏ **prev** bổ sung.

Tương tự, có nên lưu **parent** trong cây hay tính lại từ cấu trúc khác? Đổi ít bộ nhớ hơn lấy thêm thời gian tìm kiếm/điều hướng là một đánh đổi cần tính.

### 8.3. Cân nhắc dùng chỉ số thay cho con trỏ

Nếu các nút nằm trong một vùng mảng quản lý tập trung, ta có thể lưu **chỉ số 32-bit** để chỉ đến nút thay vì con trỏ 64-bit:

~~~cpp
struct IndexNode {
    std::uint32_t value;
    std::uint32_t next_index;
};
~~~

Với giả định hai trường 32-bit có căn chỉnh 4 byte, nút có thể dài **8 byte**. Cần định nghĩa **giá trị sentinel** cho “không có nút”, giới hạn số phần tử biểu diễn bằng chỉ số, và cập nhật chỉ số nếu di chuyển nút. Nếu mảng thay đổi bố trí mà chỉ số vẫn trỏ đúng phần tử theo quy tắc quản lý, phương án này có thể thuận tiện.

**Không được mặc định chỉ số thay thế hoàn toàn cho con trỏ**: nó phụ thuộc vào bảng/vùng lưu nút, phương pháp tái sử dụng ô, quản lý phần tử bị xóa và giới hạn miền giá trị.

### 8.4. Cấp phát theo lô hoặc dùng pool

**Pool/arena** gom nhiều nút vào các vùng nhớ lớn, có thể làm giảm số lần gọi allocator và cải thiện locality; allocator vẫn phải giữ thông tin về ô đang dùng, ô trống hoặc vòng đời các vùng.

Các cấu trúc dùng **pool** đòi hỏi thiết kế rõ thời điểm thu hồi nút. Nếu còn tham chiếu đến một nút đã thu hồi và tái sử dụng, mã có thể truy cập nhầm dữ liệu hoặc gây lỗi nghiêm trọng.

### 8.5. Chọn biểu diễn theo cách truy cập

- Duyệt nhiều, truy cập theo chỉ số thường xuyên: ưu tiên cân nhắc **mảng/mảng động**.
- Chèn/xóa tại nút đã biết thường xuyên, không cần truy cập ngẫu nhiên: cân nhắc **danh sách liên kết** hoặc các cấu trúc nút phù hợp.
- Hàng đợi FIFO cần thêm cuối/lấy đầu thường xuyên: **deque** hoặc **mảng vòng** có thể giữ thao tác hiệu quả mà không cần một con trỏ cho mỗi phần tử.
- Tập quan hệ ít đổi, duyệt nhiều: biểu diễn cạnh liên tiếp có thể giúp locality; cập nhật cạnh thường xuyên có thể cần cấu trúc linh hoạt hơn.

### 8.6. Vì sao không ép đóng gói mọi struct?

Một số trình biên dịch có tùy chọn như **#pragma pack** hoặc thuộc tính **packed** để giảm padding. Những cơ chế này **không phải cách tối ưu mặc định**:

1. Chúng có thể tạo trường không căn chỉnh đúng yêu cầu tự nhiên, làm truy cập kém hiệu quả hoặc không hợp lệ nếu sử dụng sai.
2. Chúng phụ thuộc trình biên dịch/ABI và có thể phá vỡ tương thích với cấu trúc bên ngoài.
3. Nếu muốn lập định dạng tệp/gói mạng với byte layout cố định, cần quy định rõ **thứ tự byte (endianness)**, độ rộng trường, serialization/deserialization và căn chỉnh của đối tượng trong bộ nhớ, thay vì chỉ giả định “struct đóng gói = định dạng truyền tải”.

Cách an toàn thường là **thiết kế layout có chủ đích và đo lường**, dùng serialization rõ ràng khi trao đổi dữ liệu ở dạng byte.

## 9. Ví dụ quyết định: hàng đợi một triệu tác vụ

Giả sử mỗi tác vụ chỉ cần **mã 32-bit** và hệ thống phải xử lý theo thứ tự **vào trước, ra trước (FIFO)**.

**Phương án A — Một nút liên kết đơn cho mỗi tác vụ**

- Giá trị 4 byte, con trỏ next 8 byte, padding 4 byte theo giả định minh họa → **16 MB thân nút** cho 1 triệu tác vụ.
- Cần thêm head/tail, bộ cấp phát và các chi phí ngoài thân nút.
- Nếu có head và tail, enqueue/dequeue có thể **O(1)** theo mô hình thao tác, với điều kiện cập nhật hai đầu đúng khi hàng đợi rỗng/không rỗng.

**Phương án B — Mảng vòng chứa mã 32-bit**

- Một triệu vị trí chứa mã dùng khoảng **4 MB phần tử**, chưa kể head/tail, capacity và vùng trống dự phòng.
- Enqueue/dequeue ở hai đầu có thể **O(1)** nếu còn dung lượng; cần chính sách khi đầy (báo lỗi, chặn hoặc mở rộng).
- Nếu cần mở rộng mảng, có thể phải sao chép phần tử, vì vậy cần phân biệt **O(1) trong điều kiện còn chỗ** với **O(1) trung bình phân bổ** của phiên bản tự mở rộng phù hợp.

**Quyết định:** Nếu giới hạn RAM quan trọng và dung lượng hàng đợi dự đoán được, mảng vòng là ứng viên đáng cân nhắc. Nếu nút cần tồn tại riêng, thao tác liên kết phức tạp hoặc phân bổ theo từng phần tử là yêu cầu thiết kế, danh sách liên kết vẫn có thể phù hợp. Cả hai phải giữ cùng bất biến FIFO; khác nhau ở **biểu diễn** và **chi phí**.

## 10. Các ngộ nhận cần tránh

1. **“4 byte dữ liệu + 8 byte con trỏ = 12 byte nút.”** Chưa chắc: căn chỉnh có thể tạo thêm 4 byte padding, khiến sizeof = 16.
2. **“sizeof cho biết toàn bộ RAM một nút tốn.”** Không: allocator, phân mảnh và cấu trúc bao ngoài có thể nằm ngoài đối tượng.
3. **“Đổi thứ tự trường sẽ luôn giảm kích thước.”** Không: phụ thuộc loại trường, căn chỉnh, ABI và layout ban đầu; phải đo.
4. **“Mọi máy 64-bit đều có layout giống nhau.”** Không: ABI, trình biên dịch và kiểu cụ thể có thể khác.
5. **“O(N) bộ nhớ nghĩa là mọi cấu trúc tốn RAM tương tự.”** Không: cùng bậc tăng trưởng nhưng hệ số byte/phần tử có thể khác nhiều lần.
6. **“Danh sách liên kết chèn O(1) nên luôn nhanh hơn mảng.”** Không: còn chi phí tìm vị trí, cấp phát, cache miss và overhead mỗi nút.
7. **“Ép packed làm giảm padding nên chắc chắn tối ưu hơn.”** Không: có rủi ro về căn chỉnh, tính di động và tốc độ.
8. **“Căn chỉnh 8 byte đồng nghĩa CPU tải đúng 8 byte từ RAM.”** Không: đơn vị căn chỉnh kiểu và cách hệ thống bộ nhớ/cache vận hành là hai khái niệm khác.

## 11. Tự kiểm tra

**Câu 1.** Trên nền tảng giả định có con trỏ 8 byte, uint32_t 4 byte, căn chỉnh tương ứng 8 và 4, tại sao struct có **uint32_t value; Node* next;** thường chiếm 16 thay vì 12 byte?

**Câu 2.** Với layout **LooseNode** ở phần 3, có bao nhiêu byte internal padding và tail padding? Nếu đổi sang **CompactNode**, kích thước thay đổi bao nhiêu?

**Câu 3.** Một triệu phần tử được lưu bằng **DoubleNode** 24 byte thay vì mảng số 4 byte/phần tử. Chênh lệch phần thân phần tử là bao nhiêu MB? Có được xem đó là chênh lệch RAM cuối cùng của chương trình không?

**Câu 4.** Vì sao hai cách duyệt qua một triệu phần tử đều là O(N) nhưng thời gian thực tế của mảng và danh sách liên kết có thể khác nhau?

**Câu 5.** Khi nào lưu **next_index** 32-bit có thể tiết kiệm hơn **next** là con trỏ 64-bit? Hãy nêu ít nhất hai điều kiện hoặc rủi ro.

**Câu 6.** Nếu dùng **#pragma pack** để giảm kích thước struct, cần kiểm tra thêm những gì ngoài giá trị sizeof?

<details>
<summary>Gợi ý đáp án</summary>

1. **value** ở offset 0–3, cần 4 byte padding để **next** bắt đầu tại offset 8; con trỏ chiếm byte 8–15, tổng **16 byte**.
2. **LooseNode:** 7 byte đệm giữa state và next, 4 byte đệm cuối; tổng 11 byte đệm, sizeof 24. **CompactNode:** 3 byte đệm cuối, sizeof 16; giảm **8 byte/nút** trong giả định đã nêu.
3. **24 MB − 4 MB = 20 MB** phần thân phần tử (theo hệ thập phân). Chưa phải tổng RAM cuối vì allocator, vùng dự trữ và cấu trúc quản lý còn chiếm bộ nhớ.
4. Mảng cho dữ liệu liên tiếp và thường có locality tốt; danh sách liên kết có thể đòi hỏi pointer chasing và gây nhiều lần trượt cache nếu các nút ở xa nhau.
5. Khi có một vùng lưu nút được đánh chỉ số và miền chỉ số đủ chứa mọi nút; phải quản lý sentinel, giới hạn số phần tử, cập nhật/ổn định chỉ số và tái sử dụng ô.
6. Kiểm tra căn chỉnh hợp lệ, tính di động theo compiler/ABI, chi phí truy cập không căn chỉnh, yêu cầu giao tiếp nhị phân và kết quả đo hiệu năng thực tế.

</details>

## Ghi nhớ

**Kích thước nút không chỉ là tổng payload và các con trỏ.** Căn chỉnh có thể sinh padding; linked structure còn mang liên kết, metadata và chi phí cấp phát. **sizeof** giúp đo phần thân đối tượng, **alignof** xác định yêu cầu căn chỉnh, **offsetof** cho thấy vị trí các trường; cả ba đều cần diễn giải theo nền tảng cụ thể.

Khi chọn giữa mảng, danh sách liên kết, cây, heap, bảng băm và đồ thị, hãy kết hợp **bất biến**, **thao tác cần ưu tiên**, **độ phức tạp thời gian**, **chi phí bộ nhớ thực tế** và **cache locality**. Một cấu trúc có cùng Big-O với cấu trúc khác vẫn có thể dùng nhiều RAM hơn và chạy chậm hơn trên khối lượng công việc thực.
