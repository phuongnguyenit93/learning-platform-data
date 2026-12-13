# Đánh đổi giữa dễ sử dụng, linh hoạt và hiệu quả truy cập

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao cấu trúc dữ liệu dễ dùng chưa chắc có mẫu truy cập bộ nhớ hiệu quả nhất.
- So sánh mảng liên tục, danh sách liên kết, bản ghi đối tượng, AoS, SoA và AoSoA theo thao tác thực tế.
- Nhận biết chi phí của con trỏ, cấp phát rời rạc, padding, indirection và việc duy trì nhiều chỉ mục.
- Chọn cách bố trí dữ liệu phù hợp với mẫu đọc, ghi, duyệt, tra cứu và vòng đời của dữ liệu.
- Dùng ID/handle, vùng cấp phát (arena), pool hoặc chunk để cân bằng tính linh hoạt với tính cục bộ.
- Áp dụng tư duy Data-Oriented Programming: mô tả hợp đồng dữ liệu rõ ràng, tách dữ liệu khỏi xử lý, giới hạn nơi được phép thay đổi và đo hiệu năng trước khi tối ưu.

## 1. Một cấu trúc dễ viết có thể tạo ra đường truy cập đắt

Giả sử một trò chơi có một triệu thực thể. Mỗi thực thể chứa vị trí, vận tốc, mã định danh, trạng thái hoạt động và tên hiển thị. Một cách tự nhiên là tạo một đối tượng cho mỗi thực thể:

~~~cpp
struct Entity {
    float x;
    float y;
    float vx;
    float vy;
    int id;
    bool active;
    std::string name;
};

std::vector<Entity> entities;
~~~

Cách này dễ hiểu: lấy một Entity là có đủ các trường liên quan. Nhưng nếu một vòng cập nhật chỉ cần **x, y, vx, vy**, nó vẫn phải duyệt qua các bản ghi có thêm ID, cờ trạng thái và đối tượng chuỗi. Bản thân std::vector<Entity> lưu các đối tượng Entity liên tiếp, nhưng mỗi std::string có thể quản lý vùng ký tự riêng; không thể kết luận toàn bộ nội dung tên nằm ngay cạnh các trường số.

Một cách khác lưu các trường thành những dãy riêng:

~~~cpp
struct EntityData {
    std::vector<float> x, y, vx, vy;
    std::vector<int> id;
    std::vector<unsigned char> active;
    std::vector<std::string> name;
};
~~~

Nếu system chỉ cập nhật vị trí, nó có thể đọc hai dãy vị trí và hai dãy vận tốc mà không cần chạm tới tên. Mẫu này có thể tăng tính cục bộ và tạo điều kiện cho xử lý theo lô hoặc SIMD.

Đổi lại, các vector song song phải được duy trì đồng bộ: phần tử ở chỉ số i trong mọi dãy phải thuộc cùng một thực thể. Thêm, xóa, sắp xếp hoặc nén dữ liệu đòi hỏi cập nhật nhiều dãy đúng cùng một cách.

Đó là đánh đổi trung tâm của bố trí bộ nhớ:

- **Dễ sử dụng:** cấu trúc thể hiện trực tiếp khái niệm nghiệp vụ, thao tác ít bước, ít quy tắc đồng bộ.
- **Linh hoạt:** dễ thêm trường, thay đổi số phần tử, liên kết đối tượng và cập nhật từng thực thể.
- **Hiệu quả truy cập:** dữ liệu cần cho một phép xử lý nằm gần nhau, ít phải lần theo con trỏ và ít tải trường không dùng.

Không có layout tốt nhất cho mọi tình huống. Cấu trúc phù hợp phụ thuộc vào **cách chương trình sử dụng dữ liệu thường xuyên nhất**.

## 2. Bắt đầu từ mẫu truy cập, không bắt đầu từ tên cấu trúc

Trước khi chọn mảng, danh sách, bản ghi hay bảng cột, hãy mô tả công việc:

1. Có thường xuyên duyệt toàn bộ dữ liệu không?
2. Mỗi lần duyệt cần tất cả trường hay chỉ một vài trường?
3. Có thường xuyên tra cứu một phần tử theo ID không?
4. Thêm và xóa diễn ra ở cuối, ở giữa hay tại vị trí bất kỳ?
5. Dữ liệu có thay đổi kích thước thường xuyên không?
6. Các phần tử có vòng đời giống nhau hay được tạo/xóa độc lập?
7. Có nhiều luồng đọc hoặc ghi đồng thời không?
8. Kích thước dữ liệu có vượt cache hoặc lớn đến mức cần xử lý theo lô không?

Một hệ thống có thể cần nhiều cách biểu diễn cùng lúc:

- Một danh sách liên tục làm dữ liệu chính để duyệt.
- Một ánh xạ ID → chỉ số để tra cứu.
- Một tập hợp ID đang hoạt động để kiểm tra thành viên.
- Một snapshot bất biến cho báo cáo.

Điều quan trọng là chỉ rõ **nguồn sự thật** và **chỉ mục dẫn xuất**. Nếu mọi cấu trúc đều được sửa độc lập, chúng có thể nhanh chóng mâu thuẫn.

## 3. Mảng liên tục: truy cập tuần tự và theo chỉ số

Mảng (array) lưu các phần tử cùng kiểu theo một dãy có bước nhảy xác định. Với mảng T có địa chỉ đầu base và kích thước phần tử sizeof(T), vị trí phần tử thứ i có thể được tính theo:

\[
\operatorname{address}(i)=\operatorname{base}+i\times \operatorname{sizeof}(T).
\]

Đây là một trong những lý do mảng hỗ trợ truy cập theo chỉ số nhanh và duyệt tuần tự thuận lợi.

### 3.1. Điểm mạnh

- Truy cập phần tử theo chỉ số thường có chi phí **O(1)**.
- Các phần tử gần nhau trong bộ nhớ, có lợi cho cache line và prefetch khi duyệt tuần tự.
- Ít metadata cho từng phần tử hơn cấu trúc có nhiều nút liên kết.
- Dễ chia một vùng dữ liệu thành các đoạn để xử lý theo lô hoặc song song.
- Có thể phù hợp với SIMD khi kiểu dữ liệu và phép toán đồng nhất.

### 3.2. Chi phí và giới hạn

- Chèn hoặc xóa ở giữa mảng thường phải dịch chuyển phần tử phía sau, có chi phí **O(n)**.
- Mảng động có thể phải cấp phát vùng lớn hơn và chuyển dữ liệu khi hết dung lượng.
- Xóa một phần tử giữa mảng thường làm thay đổi chỉ số các phần tử phía sau.
- Nếu mỗi phần tử lớn nhưng thao tác chỉ cần một trường nhỏ, duyệt mảng AoS có thể tải thêm dữ liệu không cần thiết.

Trong C++, std::vector<T> giữ các phần tử liên tiếp. Việc thêm cuối thường có chi phí khấu hao O(1), nhưng khi cần tăng capacity, vector có thể cấp phát vùng mới và di chuyển hoặc sao chép phần tử. Một lần reserve hợp lý có thể giảm số lần mở rộng nếu ước lượng được kích thước.

~~~cpp
#include <vector>

std::vector<int> values;
values.reserve(10000);

for (int i = 0; i < 10000; ++i) {
    values.push_back(i);
}
~~~

reserve đặt dung lượng tối thiểu; nó không làm size() tăng lên 10.000. Phân biệt **size** (số phần tử hiện có) với **capacity** (số phần tử có thể chứa trước khi phải cấp phát lại).

## 4. Danh sách liên kết và cấu trúc dựa trên con trỏ

Danh sách liên kết (linked list) lưu mỗi phần tử trong một nút có dữ liệu và liên kết tới nút kế tiếp hoặc trước đó.

~~~text
head
  |
  v
[A | next] ---> [B | next] ---> [C | null]
~~~

### 4.1. Khi nào danh sách liên kết hữu ích?

- Cần chèn hoặc xóa nút khi đã có tham chiếu/iterator đến vị trí.
- Muốn giữ địa chỉ nút ổn định khi thêm hoặc xóa nút khác.
- Có thao tác nối/tách các đoạn danh sách phù hợp với cấu trúc.

Chèn/xóa một nút đã xác định trong danh sách liên kết có thể O(1), không cần dịch chuyển phần tử khác. Tuy nhiên, tìm nút theo chỉ số hoặc giá trị vẫn thường O(n).

### 4.2. Chi phí truy cập

Mỗi nút thường chứa một hoặc nhiều con trỏ. Các nút có thể nằm ở những vùng bộ nhớ khác nhau. Khi duyệt, CPU phải đọc nút hiện tại để biết địa chỉ nút kế tiếp. Địa chỉ tiếp theo vì thế có thể phụ thuộc vào lần truy cập trước.

Hệ quả có thể gồm:

- Cache miss nhiều hơn so với một dãy liên tục.
- Khó prefetch hiệu quả vì địa chỉ tiếp theo khó dự đoán.
- Mỗi phần tử tốn thêm byte cho liên kết và metadata cấp phát.
- Nhiều lần cấp phát nhỏ có thể gây phân mảnh và tăng chi phí quản lý bộ nhớ.

Vì vậy, **O(1) cho chèn/xóa không có nghĩa toàn bộ chương trình nhanh hơn**. Nếu phần lớn công việc là duyệt toàn bộ danh sách, mảng thường là lựa chọn đáng thử trước.

### 4.3. Chọn cấu trúc theo thao tác

| Thao tác chính | Mảng động / vector | Danh sách liên kết |
|---|---|---|
| Truy cập phần tử thứ i | O(1) | O(n) |
| Duyệt toàn bộ | Thường có locality tốt | Phụ thuộc con trỏ, locality có thể kém |
| Thêm cuối | Khấu hao O(1) | O(1) nếu giữ tail |
| Chèn/xóa giữa khi đã biết vị trí | Thường O(n) do dịch chuyển | O(1) với liên kết đã có |
| Tìm theo giá trị | O(n) nếu không có chỉ mục | O(n) |
| Dung lượng phụ | Có thể có capacity chưa dùng | Con trỏ và metadata trên từng nút |

Độ phức tạp không phản ánh đầy đủ chi phí cache, cấp phát và kích thước phần tử. Hãy cân nhắc cả tần suất từng thao tác.

## 5. AoS: gom các trường theo từng thực thể

**Array of Structures (AoS)** là một mảng các bản ghi; mỗi bản ghi chứa nhiều trường.

~~~cpp
struct Particle {
    float x;
    float y;
    float vx;
    float vy;
    int id;
};

std::vector<Particle> particles;
~~~

~~~text
particles:
  [x0 y0 vx0 vy0 id0]
  [x1 y1 vx1 vy1 id1]
  [x2 y2 vx2 vy2 id2]
  ...
~~~

### 5.1. Ưu điểm

- Một thực thể là một đơn vị dễ hiểu, dễ truyền cho hàm.
- Các trường thường được sử dụng cùng nhau nằm gần nhau.
- Thêm một trường mới thường chỉ cần sửa định nghĩa bản ghi và các nơi sử dụng.
- Có thể thuận tiện cho nghiệp vụ thường đọc nhiều trường của một thực thể.

### 5.2. Hạn chế

Nếu một system chỉ cần x và vx, các trường y, vy, id vẫn nằm trong stride của mỗi bản ghi. Cache line có thể chứa các trường không được dùng trong vòng lặp đó.

AoS cũng có thể có padding do alignment. Ví dụ, sizeof(Particle) có thể lớn hơn tổng kích thước các trường. Kích thước thực phụ thuộc ABI, trình biên dịch và cách khai báo; hãy đo hoặc kiểm tra trên nền tảng mục tiêu.

AoS không đồng nghĩa mỗi đối tượng có một vùng heap riêng. std::vector<Particle> lưu các bản ghi liên tiếp, nhưng nếu bản ghi chứa std::string, std::vector hoặc con trỏ, dữ liệu được tham chiếu bên trong có thể nằm ở nơi khác.

## 6. SoA: gom dữ liệu theo từng trường

**Structure of Arrays (SoA)** lưu mỗi trường trong một dãy riêng.

~~~cpp
#include <cstddef>
#include <vector>

struct ParticleSoA {
    std::vector<float> x;
    std::vector<float> y;
    std::vector<float> vx;
    std::vector<float> vy;
    std::vector<int> id;
};

void update_x(ParticleSoA& particles, float dt) {
    // Hợp đồng: x và vx có cùng số phần tử.
    for (std::size_t i = 0; i < particles.x.size(); ++i) {
        particles.x[i] += particles.vx[i] * dt;
    }
}
~~~

~~~text
x:  [x0 x1 x2 x3 ...]
y:  [y0 y1 y2 y3 ...]
vx: [v0 v1 v2 v3 ...]
vy: [w0 w1 w2 w3 ...]
id: [i0 i1 i2 i3 ...]
~~~

### 6.1. Lợi ích khi xử lý theo trường

Nếu system chỉ cần x và vx, nó có thể duyệt hai dãy đó. Các trường khác không nhất thiết được tải vào cache. Dữ liệu cùng kiểu liên tục cũng có thể giúp compiler vector hóa vòng lặp và giảm chi phí xử lý từng đối tượng.

SoA phù hợp để cân nhắc khi:

- Một phép toán được áp dụng lên cùng một trường của nhiều thực thể.
- Nhiều system sử dụng các tập trường khác nhau.
- Dữ liệu lớn hơn cache và cần hạn chế byte không hữu ích được tải.
- Cần xử lý theo lô hoặc tận dụng SIMD.

### 6.2. Chi phí đồng bộ nhiều dãy

SoA đặt ra bất biến: **các trường có cùng chỉ số phải thuộc cùng một thực thể**. Nếu thêm phần tử vào x nhưng quên thêm vào vx, hoặc xóa các vị trí không giống nhau, dữ liệu sẽ lệch.

Một cách giảm rủi ro là đóng gói các thao tác thêm/xóa vào API sở hữu toàn bộ SoA:

~~~cpp
struct ParticleSoA {
    std::vector<float> x, y, vx, vy;
    std::vector<int> id;

    void add(float px, float py, float speedX, float speedY, int entityId) {
        x.push_back(px);
        y.push_back(py);
        vx.push_back(speedX);
        vy.push_back(speedY);
        id.push_back(entityId);
    }

    bool consistent() const {
        const auto n = x.size();
        return y.size() == n && vx.size() == n &&
               vy.size() == n && id.size() == n;
    }
};
~~~

Hàm consistent có thể hữu ích trong kiểm tra hoặc xác thực ranh giới, nhưng không nên gọi lặp lại trong từng phép truy cập nóng nếu bất biến đã được bảo đảm khi xây dựng.

### 6.3. SoA không tự động tốt hơn AoS

Nếu hầu hết thao tác lấy tất cả trường của một thực thể, SoA có thể khiến chương trình phải truy cập nhiều dãy riêng. Việc chèn/xóa cũng phải giữ các dãy đồng bộ. Do đó, SoA có lợi nhất khi mẫu truy cập thực sự tập trung theo cột hoặc theo nhóm trường.

## 7. AoSoA: chia dữ liệu thành các khối

**Array of Structures of Arrays (AoSoA)** kết hợp hai cách tổ chức: chia thực thể thành các khối nhỏ, trong mỗi khối các trường được lưu thành dãy.

~~~text
Block 0:
  x:  [x0 x1 x2 x3]
  y:  [y0 y1 y2 y3]
  vx: [v0 v1 v2 v3]
  vy: [w0 w1 w2 w3]

Block 1:
  x:  [x4 x5 x6 x7]
  y:  [y4 y5 y6 y7]
  vx: [v4 v5 v6 v7]
  vy: [w4 w5 w6 w7]
~~~

Kích thước block có thể được chọn theo cách xử lý, cache hoặc độ rộng vector mục tiêu. AoSoA có thể giữ các nhóm dữ liệu nhỏ gần nhau, đồng thời cung cấp dãy trường đồng nhất trong từng block.

Đánh đổi:

- Quản lý block và phần tử cuối không đầy có thêm độ phức tạp.
- Chọn block quá nhỏ có thể không tận dụng được cache/vector; quá lớn có thể làm working set vượt vùng nhớ nhanh.
- Di chuyển hoặc thêm/xóa entity cần cập nhật vị trí trong block.

AoSoA thường đáng cân nhắc khi AoS quá rộng cho system chỉ dùng vài trường, còn SoA toàn cục làm việc quản lý chunk hoặc phân vùng khó khăn. Không nên chọn chỉ vì nó là phương án “trung gian”; cần đo trên workload mục tiêu.

## 8. Row-oriented và column-oriented storage

AoS/SoA cũng có quan hệ gần với hai kiểu lưu trữ dữ liệu bảng.

### 8.1. Lưu theo hàng (row-oriented)

Một hàng chứa các trường của một bản ghi:

~~~text
row 0: [id0 | name0 | age0 | city0]
row 1: [id1 | name1 | age1 | city1]
row 2: [id2 | name2 | age2 | city2]
~~~

Kiểu này phù hợp khi thường đọc hoặc cập nhật nhiều trường của một bản ghi, ví dụ mở trang hồ sơ người dùng.

### 8.2. Lưu theo cột (column-oriented)

Mỗi cột giữ các giá trị của một trường:

~~~text
id:   [id0 | id1 | id2 | ...]
name: [name0 | name1 | name2 | ...]
age:  [age0 | age1 | age2 | ...]
city: [city0 | city1 | city2 | ...]
~~~

Kiểu này có thể phù hợp cho báo cáo tính trung bình tuổi của hàng triệu người dùng vì chỉ cần đọc cột age, không phải tải tên và thành phố.

### 8.3. So sánh theo truy vấn

| Công việc | Row-oriented | Column-oriented |
|---|---|---|
| Lấy một bản ghi đầy đủ theo ID | Thường thuận lợi | Có thể cần lấy từ nhiều cột |
| Cập nhật vài trường của một bản ghi | Thường tự nhiên | Có thể phải cập nhật nhiều vùng/cột |
| Quét một cột trên hàng triệu dòng | Có thể đọc thừa các cột khác | Thường thuận lợi |
| Nén dữ liệu cùng kiểu | Tùy định dạng | Có thể tận dụng mẫu giống nhau trong một cột |
| Truy vấn tổng hợp theo cột | Có thể tốn byte đọc thừa | Thường phù hợp |

Hệ thống lưu trữ hiện đại có thể kết hợp row store, column store, index và cache. “Lưu theo hàng” hoặc “theo cột” là mô tả layout vật lý chủ đạo, không phải giới hạn duy nhất của mọi hệ thống.

## 9. Con trỏ, ID và handle: tách định danh khỏi vị trí

Một API hướng đối tượng có thể trả về con trỏ hoặc tham chiếu trực tiếp đến đối tượng. Điều này tiện lợi, nhưng tạo ra ràng buộc về vòng đời và địa chỉ.

Ví dụ, nếu một vector mở rộng và cấp phát lại, con trỏ tới phần tử cũ có thể mất hiệu lực. Nếu xóa phần tử và nén vector, chỉ số của các phần tử sau nó thay đổi.

### 9.1. Dùng ID ổn định

~~~cpp
struct Entity {
    int id;
    float x, y;
};

std::vector<Entity> entities;
~~~

ID mô tả thực thể logic; chỉ số trong vector chỉ mô tả vị trí vật lý hiện tại. Nếu sắp xếp lại vector, ID vẫn có thể giữ nguyên.

Khi cần tra cứu thường xuyên, có thể duy trì:

~~~text
entity_id -> current_index
~~~

Ánh xạ này là chỉ mục dẫn xuất và phải được cập nhật khi di chuyển/xóa phần tử. Cần tránh lưu chỉ số cũ lâu dài như thể nó là định danh.

### 9.2. Handle có generation để tránh dùng nhầm slot cũ

Trong một pool tái sử dụng slot, một handle có thể chứa:

- **index:** vị trí slot.
- **generation:** số phiên bản của slot.

Khi xóa entity, tăng generation. Nếu slot được tái sử dụng cho entity mới, handle cũ không còn khớp generation và có thể bị phát hiện là stale.

~~~cpp
struct Handle {
    unsigned index;
    unsigned generation;
};

struct Slot {
    unsigned generation = 0;
    bool occupied = false;
    // Dữ liệu hoặc vị trí dữ liệu tương ứng.
};
~~~

Đây là ý tưởng minh họa; triển khai thực tế cần xác định độ rộng generation, cách tránh wraparound, đồng bộ đa luồng và cách truy cập slot an toàn. Handle giúp tách định danh khỏi con trỏ vật lý, nhưng thêm một lần tra cứu và kiểm tra.

### 9.3. Khi nào vẫn nên dùng tham chiếu trực tiếp?

Nếu đối tượng có vòng đời ổn định, không bị di chuyển và chỉ dùng trong phạm vi ngắn, tham chiếu trực tiếp có thể đơn giản và hiệu quả. ID/handle không phải lúc nào cũng tốt hơn con trỏ; chúng hữu ích khi cần kiểm soát vòng đời, di chuyển dữ liệu hoặc lưu liên kết lâu dài.

## 10. Arena và pool: quản lý vòng đời theo nhóm

### 10.1. Arena allocation

**Arena** (vùng cấp phát theo đợt) dành một vùng bộ nhớ lớn rồi cấp các đoạn nhỏ từ vùng đó. Thay vì cấp phát và giải phóng từng đối tượng riêng lẻ, chương trình thường giải phóng toàn bộ arena khi một giai đoạn công việc kết thúc.

~~~text
Arena cho một lần xử lý:

| object A | object B | buffer C | temporary D | ... |
^                                                ^
begin                                          current

Kết thúc giai đoạn: reset/release cả vùng theo hợp đồng.
~~~

Arena hữu ích khi nhiều đối tượng có cùng vòng đời, ví dụ dữ liệu tạm cho một frame, một request hoặc một lần biên dịch. Nó có thể giảm chi phí quản lý nhiều lần cấp phát nhỏ và cải thiện tính gần nhau của dữ liệu được tạo cùng lúc.

Đánh đổi:

- Một đối tượng cần sống lâu hơn arena không thể giữ tham chiếu sau khi arena bị reset.
- Khó giải phóng riêng một đối tượng.
- Nếu giữ một đối tượng nhỏ nhưng giữ luôn arena lớn, bộ nhớ có thể bị giữ lâu ngoài dự kiến.
- Destructor và tài nguyên ngoài bộ nhớ (file, socket, lock) vẫn cần được quản lý đúng; reset arena không tự thay thế trách nhiệm giải phóng mọi tài nguyên.

### 10.2. Object pool

Pool giữ sẵn các slot để tái sử dụng đối tượng cùng loại. Nó có thể giảm cấp phát lặp lại khi số đối tượng sống thay đổi liên tục nhưng nằm trong một khoảng dự đoán.

Ưu điểm:

- Tái sử dụng vùng nhớ đã cấp.
- Có thể giới hạn số đối tượng tối đa.
- Có thể cải thiện locality nếu slot được tổ chức liên tục.

Rủi ro:

- Pool giữ bộ nhớ ngay cả khi ít đối tượng đang dùng.
- Slot tái sử dụng có thể làm handle cũ trỏ nhầm dữ liệu mới nếu không kiểm tra generation.
- Pool phức tạp hóa ownership, đồng thời và hủy đối tượng.
- Không đảm bảo dữ liệu trong các slot luôn liên tục theo thứ tự truy cập.

### 10.3. Arena, pool và vector khác nhau thế nào?

| Cơ chế | Mẫu vòng đời | Điểm mạnh | Điểm cần quản lý |
|---|---|---|---|
| Vector/mảng động | Tập phần tử tăng/giảm | Duyệt và truy cập theo chỉ số tốt | Reallocation, dịch chuyển, iterator invalidation |
| Arena | Nhiều đối tượng sống/chết cùng một pha | Cấp phát theo nhóm, giải phóng cả vùng | Không để dữ liệu thoát vòng đời arena |
| Pool | Đối tượng cùng loại được tái sử dụng từng slot | Giảm cấp phát lặp và kiểm soát số slot | Stale handle, slot trống, destructor, đồng bộ |

Chọn theo **vòng đời dữ liệu**. Không cần xây pool cho một danh sách nhỏ chỉ được tạo một lần; cũng không nên giữ hàng triệu đối tượng tạm trong một arena sống quá lâu.

## 11. Cache locality và chi phí indirection

### 11.1. Indirection là gì?

Indirection xảy ra khi chương trình phải đọc một giá trị trung gian (chẳng hạn con trỏ hoặc offset) để biết nơi lấy dữ liệu tiếp theo.

~~~text
Mảng liên tục:
  base + index * stride -> phần tử

Danh sách con trỏ:
  mảng tham chiếu -> con trỏ -> đối tượng -> con trỏ trường con
~~~

Mỗi bước gián tiếp có thể dẫn tới một lần truy cập khác. Nếu địa chỉ mới không ở cache và phụ thuộc vào lần đọc trước, độ trễ có thể cộng dồn.

Tuy nhiên, indirection không luôn xấu. Một chỉ mục hash map thêm bước tra cứu nhưng có thể tránh quét toàn bộ dữ liệu. Một con trỏ dùng chung đến một đối tượng lớn có thể tránh sao chép nội dung. Cần cân nhắc **chi phí truy cập thêm** so với **chi phí tính toán hoặc sao chép mà nó tránh được**.

### 11.2. Tái sử dụng dữ liệu

Nếu một khối dữ liệu được dùng nhiều lần khi còn nằm trong cache, tổng số byte phải nạp từ RAM có thể giảm. Ví dụ, một phép nhân ma trận chia block có thể dùng lại các phần tử của block cho nhiều phép nhân/cộng trước khi chuyển sang block tiếp theo.

Đây là lý do **tiling/blocking** thường được dùng trong các thuật toán số: tổ chức thứ tự tính toán để working set phù hợp hơn với cache, thay vì đọc từng phần tử một lần rồi bỏ.

### 11.3. False sharing khi nhiều luồng ghi

Hai luồng có thể cập nhật hai biến logic khác nhau nhưng chúng nằm chung một cache line. Cơ chế cache coherence vẫn phải phối hợp line giữa các lõi, gây false sharing.

Có thể giảm bằng cách phân vùng dữ liệu ghi theo luồng hoặc điều chỉnh layout khi profiler xác nhận. Padding mọi biến một cách máy móc lại làm tăng dung lượng và có thể làm giảm locality khi đọc.

## 12. Áp dụng vào ECS và xử lý theo lô

Trong kiến trúc **Entity-Component-System (ECS)**:

- **Entity** là ID đại diện thực thể.
- **Component** là nhóm dữ liệu như Position, Velocity, Health.
- **System** thực hiện phép xử lý trên nhóm entity có component phù hợp.

Một cách tổ chức có thể gom các entity cùng tập component vào **archetype/chunk**. Khi một system cần Position và Velocity, nó duyệt các chunk có cả hai loại component.

~~~text
Archetype: Position + Velocity

Chunk 0:
  Position[]  [P0 P1 P2 P3 ...]
  Velocity[]  [V0 V1 V2 V3 ...]

Chunk 1:
  Position[]  [P4 P5 P6 P7 ...]
  Velocity[]  [V4 V5 V6 V7 ...]
~~~

Lợi ích:

- System tránh kiểm tra từng entity xem có component cần thiết không trong mỗi vòng nếu archetype đã xác định nhóm phù hợp.
- Dữ liệu cùng loại có thể được duyệt theo block.
- Có thể giảm indirection và tận dụng cache.
- Các vòng lặp đồng nhất có cơ hội vector hóa.

Đánh đổi:

- Thêm hoặc xóa component có thể làm entity chuyển archetype/chunk.
- Cần cập nhật mapping entity → vị trí.
- Component lớn hoặc có trường biến độ dài có thể tạo thêm indirection.
- Một system dùng tập component rất hiếm có thể phải truy cập nhiều chunk hoặc xây chỉ mục phụ.

### 12.1. Bố trí theo system hot path

Nếu MovementSystem chạy mỗi frame trên mọi entity, còn tên hiển thị chỉ dùng khi giao diện cần, nên cân nhắc tách dữ liệu số nóng khỏi dữ liệu văn bản lạnh:

~~~text
Hot data:
  position, velocity, active flag

Cold/rarely used data:
  display name, description, metadata, audit text
~~~

Đây là cách **hot/cold data separation**. Nó giảm lượng dữ liệu nóng phải tải khi system không dùng trường lạnh. Tuy nhiên, khi cần tạo một màn hình đầy đủ, hệ thống phải tra cứu thêm dữ liệu lạnh bằng ID; API cần xác định nguồn sự thật và vòng đời của chỉ mục đó.

## 13. Bất biến, quyền sở hữu và layout vật lý

Một hiểu lầm phổ biến là muốn theo DOP thì phải tạo một bản sao bất biến cho mọi thay đổi. Điều đó có thể làm tăng lưu lượng bộ nhớ và cấp phát không cần thiết.

Có thể chia vòng đời thành các pha:

1. **Xây dựng:** một thành phần sở hữu vùng dữ liệu và được phép thêm/sửa.
2. **Xác thực:** kiểm tra độ dài, ID, tính nhất quán giữa các dãy và các bất biến miền.
3. **Công bố:** chuyển quyền đọc hoặc tạo snapshot ở ranh giới phù hợp.
4. **Xử lý:** system đọc phiên bản ổn định hoặc cập nhật vùng riêng được cấp quyền.
5. **Thu hồi/tái sử dụng:** chỉ tái sử dụng vùng nhớ khi không còn người đọc hợp lệ.

Nếu dùng SoA, bước xác thực có thể kiểm tra số phần tử của các cột bằng nhau. Nếu dùng pool, cần kiểm tra handle và generation. Nếu dùng arena, cần bảo đảm không có tham chiếu vượt vòng đời vùng nhớ.

**Bất biến là hợp đồng về những gì người đọc được phép quan sát; layout là cách byte được tổ chức để thực hiện hợp đồng đó.** Hai việc liên quan nhưng không đồng nhất.

## 14. Bảng chọn layout theo công việc

| Mẫu công việc | Layout đáng thử | Lý do | Chi phí phải chấp nhận |
|---|---|---|---|
| Đọc đủ trường của một bản ghi | AoS / row-oriented | Các trường cùng thực thể gần nhau | Có thể tải trường không dùng ở phép xử lý khác |
| Xử lý một vài trường trên hàng triệu phần tử | SoA / column-oriented | Chỉ tải các cột cần thiết, thuận lợi SIMD | Đồng bộ các dãy và quản lý vị trí |
| Vừa cần block vừa cần trường liên tục | AoSoA / chunk | Cân bằng vector hóa và working set | Quản lý block và phần dư |
| Chèn/xóa nút đã biết trong danh sách | Linked list hoặc intrusive list | Không cần dịch chuyển dãy | Indirection, cấp phát nút, duyệt kém locality |
| Nhiều đối tượng tạm cùng vòng đời | Arena | Cấp phát/thu hồi theo pha | Không được giữ tham chiếu quá vòng đời |
| Đối tượng cùng loại được tái sử dụng | Pool | Giảm cấp phát lặp | Slot trống, generation, ownership |
| Đọc toàn bộ dữ liệu dạng bảng để tổng hợp một cột | Columnar/SoA | Giảm byte trường không dùng | Ghép lại nhiều cột khi cần một hàng |
| Tra cứu ID thường xuyên, duyệt ít | Hash index + dữ liệu chính | Giảm tìm kiếm tuyến tính | Bộ nhớ chỉ mục, locality của hash |

Đây là danh sách ứng viên để thử nghiệm, không phải quy tắc bắt buộc. Một hệ thống thực tế có thể giữ dữ liệu theo một layout và xây chỉ mục phụ cho các truy vấn nóng.

## 15. Đo hiệu năng một cách có ý nghĩa

Không nên đổi cấu trúc dữ liệu chỉ vì một layout được cho là “cache-friendly”. Hãy đo theo workload đại diện:

- Kích thước dữ liệu có nằm trong L1/L2/L3 hay vượt cache?
- Tỷ lệ đọc/ghi, thêm/xóa và tra cứu ID?
- Mỗi phép xử lý dùng bao nhiêu trường của một thực thể?
- Có bao nhiêu phần tử bị bỏ qua do filter?
- Số byte cấp phát, thời gian GC hoặc chi phí allocator?
- Cache miss, memory bandwidth và CPU cycles nếu công cụ hỗ trợ?
- Throughput, độ trễ trung bình và p95/p99?
- Kết quả có còn đúng khi dữ liệu thay đổi hoặc chạy đa luồng?

Một phép đo nhỏ có thể so sánh AoS và SoA:

1. Dùng cùng số lượng thực thể và cùng giá trị đầu vào.
2. Thực hiện cùng phép cập nhật, ví dụ x += vx * dt.
3. Đảm bảo cả hai phương án tạo cùng kết quả.
4. Đo nhiều lần với tập nhỏ (có thể nằm trong cache) và tập lớn (vượt cache).
5. Đo cả khởi tạo/cập nhật layout lẫn vòng lặp nóng nếu chi phí chuyển đổi có thật trong ứng dụng.
6. Thay đổi số luồng và quan sát khi nào băng thông hoặc đồng bộ trở thành giới hạn.

Nếu chỉ benchmark vòng lặp nóng trên dữ liệu đã chuẩn bị, kết quả đó không bao gồm chi phí dựng SoA hoặc duy trì chỉ mục. Nếu ứng dụng thực tế phải làm những bước ấy, phép đo cần tính cả chúng.

## 16. Những sai lầm thường gặp

### Chọn cấu trúc chỉ dựa vào độ phức tạp Big-O

O(1) tra cứu hoặc chèn không nói lên số lần cache miss, số byte phụ và chi phí cấp phát. Hãy xét đường truy cập thực tế.

### Chọn SoA nhưng để các dãy mất đồng bộ

Nếu các cột lệch chỉ số, chương trình có thể cho kết quả sai mà không phát sinh lỗi kiểu. Hãy đóng gói thao tác thêm/xóa và kiểm tra bất biến ở ranh giới.

### Dùng con trỏ cho mọi liên kết

Con trỏ tiện khi vòng đời đối tượng ổn định, nhưng nhiều cấp indirection có thể làm duyệt chậm và tạo lỗi dangling pointer. ID/handle hoặc bảng liên kết có thể phù hợp hơn với dữ liệu di chuyển.

### Dùng pool mà không kiểm tra slot cũ

Một slot có thể được tái sử dụng cho đối tượng khác. Handle cũ cần được phát hiện là stale, chẳng hạn bằng generation.

### Tối ưu locality bằng cách nhân bản mọi trường

Sao chép tên, mô tả và dữ liệu lạnh vào từng bản ghi nóng có thể làm tăng bộ nhớ và chi phí đồng bộ. Chỉ nên nhân bản khi lợi ích truy cập đo được lớn hơn chi phí duy trì.

### Coi mọi cấp phát là xấu

Một cấp phát lớn, liên tục và có vòng đời rõ có thể tốt hơn hàng nghìn cấp phát nhỏ rời rạc. Quan trọng là số lượng, kích thước, thời gian sống và mẫu truy cập.

### Bỏ qua vòng đời khi công bố snapshot

Một vùng nhớ có thể tái sử dụng chỉ sau khi không còn người đọc. Nếu không quản lý thời điểm thu hồi, tối ưu bộ nhớ có thể gây use-after-free hoặc đọc dữ liệu đã bị ghi đè.

## 17. Quy trình lựa chọn thực tế

Khi thiết kế hoặc tái cấu trúc một mô hình dữ liệu, hãy làm theo trình tự:

1. **Mô tả hợp đồng nghiệp vụ:** thực thể, trường, ID, giá trị thiếu, thứ tự và bất biến.
2. **Liệt kê hot path:** system nào đọc/ghi trường nào và tần suất ra sao.
3. **Chọn layout ban đầu dễ hiểu:** thường bắt đầu từ bản ghi hoặc mảng đơn giản.
4. **Đo nút thắt:** CPU, cache, RAM, cấp phát, khóa, I/O hoặc mạng.
5. **Thử layout thay thế có mục tiêu:** AoS, SoA, AoSoA, chunk, arena hoặc pool.
6. **Đóng gói thao tác bảo trì layout:** thêm/xóa/sắp xếp/cập nhật chỉ mục phải giữ các bất biến.
7. **Kiểm thử vòng đời và đồng thời:** handle stale, iterator invalidation, snapshot và quyền sở hữu.
8. **So sánh chi phí toàn hệ thống:** không chỉ tốc độ vòng lặp mà cả khởi tạo, chuyển đổi, bộ nhớ và cập nhật.
9. **Ghi lại lý do lựa chọn:** layout được chọn vì mẫu truy cập nào và giới hạn nào đã đo.

Một cấu trúc dữ liệu tốt không chỉ chạy nhanh trong benchmark nhỏ. Nó còn giúp đội ngũ hiểu được ai sở hữu dữ liệu, các trường liên hệ với nhau ra sao và thay đổi ở đâu là hợp lệ.

## 18. Bài tập tự kiểm tra

### Bài 1. Chọn AoS hay SoA

Một hệ thống có 500.000 đối tượng, mỗi đối tượng gồm position, velocity, health, display_name. System chuyển động chạy mỗi frame và chỉ dùng position, velocity; UI hiển thị tên khi người dùng chọn một đối tượng.

Hãy đề xuất cách bố trí dữ liệu và giải thích vì sao có thể tách dữ liệu nóng/lạnh.

**Gợi ý:** Có thể dùng SoA hoặc chunk cho trường số và lưu tên trong bảng riêng theo ID. Cần cân nhắc chi phí tra cứu tên khi UI cần hiển thị.

### Bài 2. Tại sao linked list có thể chậm?

Một chương trình duyệt một triệu phần tử. Phương án A dùng vector liên tục; phương án B dùng linked list và cả hai đều có O(n) cho một lượt duyệt. Nêu ít nhất ba nguyên nhân khiến B có thể chậm hơn.

**Gợi ý:** Pointer chasing, cache miss, khó prefetch, metadata con trỏ và nhiều lần cấp phát nhỏ.

### Bài 3. Tìm lỗi trong SoA

Một hàm thêm entity chỉ thực hiện x.push_back(...) và vx.push_back(...), nhưng quên cập nhật id. Hậu quả là gì? Hãy nêu một cách thiết kế API để ngăn lỗi.

**Gợi ý:** Chỉ số của các cột có thể không còn đại diện cùng entity. Đóng gói thêm/xóa trong một kiểu sở hữu toàn bộ các cột và kiểm tra bất biến số phần tử.

### Bài 4. ID hay con trỏ?

Một hệ thống lưu liên kết đến các entity trong nhiều phút. Trong thời gian đó, vector entity có thể tăng capacity và sắp xếp lại. Vì sao con trỏ hoặc chỉ số cũ có thể không an toàn? Khi nào handle ID + generation phù hợp?

**Gợi ý:** Reallocation có thể làm con trỏ mất hiệu lực; xóa/sắp xếp làm chỉ số đổi nghĩa. Handle giúp tra vị trí hiện tại và phát hiện slot đã tái sử dụng.

### Bài 5. Chọn arena hay pool

Một parser tạo hàng chục nghìn node tạm cho mỗi request; mọi node được bỏ sau khi request hoàn tất. Một server khác tạo các connection object sống lâu và được thêm/xóa riêng lẻ. Hãy chọn chiến lược cấp phát khởi đầu cho mỗi trường hợp.

**Gợi ý:** Arena có thể phù hợp với node tạm cùng vòng đời request; pool có thể phù hợp với đối tượng cùng loại được tái sử dụng nhưng cần quản lý slot, generation và tài nguyên.

### Bài 6. AoSoA có ích khi nào?

Một system xử lý 8 phần tử mỗi block bằng các lệnh vector, nhưng system khác thường lấy toàn bộ trường của một entity. Hãy nêu lợi ích và chi phí khi chọn AoSoA thay cho AoS hoặc SoA.

**Gợi ý:** AoSoA có thể giữ nhóm nhỏ các trường theo block và thuận lợi cho vector hóa; đổi lại quản lý block và truy cập toàn bộ thực thể có thể phức tạp hơn.

### Bài 7. Row store hay column store?

Một ứng dụng có hai loại truy vấn: lấy hồ sơ một người dùng theo ID và tính trung bình tuổi của toàn bộ người dùng. Vì sao một layout duy nhất có thể không tối ưu cho cả hai? Hãy đề xuất chỉ mục hoặc biểu diễn phụ.

**Gợi ý:** Row-oriented thuận lợi cho lấy bản ghi đầy đủ; column-oriented thuận lợi cho quét một trường. Có thể giữ nguồn chính và tạo chỉ mục/ảnh chiếu cột cho báo cáo nếu lợi ích xứng đáng.

### Bài 8. Tối ưu nhưng làm tăng bộ nhớ

Một nhóm chuyển sang SoA và thêm map ID → index. Thời gian system giảm, nhưng bộ nhớ tăng 20%. Hãy xác định các yếu tố cần đánh giá trước khi quyết định giữ thay đổi.

**Gợi ý:** Tần suất hot path, bộ nhớ còn lại, chi phí duy trì map khi thêm/xóa, độ trễ p95/p99, cache behavior và lợi ích toàn hệ thống.

### Bài 9. Vòng đời snapshot

Một luồng đọc snapshot A trong khi luồng cập nhật chuẩn bị ghi đè vùng nhớ của A bằng phiên bản mới. Vì sao điều này nguy hiểm? Hãy đề xuất một cơ chế công bố/thu hồi phù hợp.

**Gợi ý:** Reader có thể thấy dữ liệu bị ghi đè giữa lúc đọc. Cần double buffering với xác nhận reader đã xong, reference counting, epoch/RCU hoặc cơ chế ownership phù hợp.

### Bài 10. Benchmark công bằng

Một benchmark so sánh AoS và SoA nhưng chỉ đo vòng lặp cập nhật, bỏ qua việc chuyển dữ liệu từ AoS sang SoA trước khi chạy. Vì sao kết luận có thể sai đối với ứng dụng thật?

**Gợi ý:** Chuyển đổi và duy trì SoA có chi phí. Cần đo cả khởi tạo, cập nhật, truy vấn và vòng đời thực tế, không chỉ kernel nóng đã chuẩn bị sẵn.

## Tổng kết

**Dễ sử dụng, linh hoạt và hiệu quả truy cập** là các mục tiêu có thể xung đột. AoS giúp thao tác theo thực thể tự nhiên; SoA giúp xử lý theo trường và tận dụng dữ liệu liên tục; AoSoA/chunk có thể cân bằng hai mẫu. Mảng thuận lợi cho truy cập tuần tự, còn cấu trúc liên kết có thể thuận tiện cho một số thao tác chèn/xóa nhưng phải trả chi phí indirection và locality. Arena, pool và handle giải quyết những khía cạnh khác nhau của vòng đời và định danh.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy bắt đầu từ hợp đồng dữ liệu và mẫu truy cập thực tế. Chọn layout đơn giản đủ dùng, đo hot path, rồi chỉ thay đổi khi có bằng chứng về cache, cấp phát, băng thông hoặc chi phí cập nhật. Giữ quyền sở hữu và các bất biến rõ ràng để tối ưu bộ nhớ không làm hệ thống khó hiểu hoặc sai dữ liệu.
