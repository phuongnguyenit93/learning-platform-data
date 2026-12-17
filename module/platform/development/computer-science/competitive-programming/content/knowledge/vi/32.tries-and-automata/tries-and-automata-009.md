# Quản lý bộ nhớ nút và lựa chọn biểu diễn cạnh

Trie thường được mô tả là cấu trúc có thời gian theo độ dài chuỗi, nhưng giới hạn bộ nhớ của bài thi lại phụ thuộc mạnh vào cách lưu mỗi nút và mỗi cạnh. Một triệu nút với hai con khác xa một triệu nút với 256 con; một vector rỗng trong mỗi nút vẫn có phần dữ liệu quản lý; xóa hết từ cũng không tự làm vùng nhớ đã cấp biến mất.

Bài học này hướng dẫn đếm số nút, tính bộ nhớ theo biểu diễn thật, chọn cạnh dày hoặc thưa, giữ chỉ số nút ổn định và tái sử dụng vùng đã bỏ. Phần cài đặt dùng trie đa tập với pool nút, pool cạnh và danh sách rảnh; phần automaton chỉ rõ vì sao liên kết failure làm việc thu hồi nút phức tạp hơn trie thuần.

## 1. Ba con số không được đánh đồng

Gọi:

~~~text
D: tổng độ dài mọi lần thêm từ
U: số nút thuộc cấu trúc đang dùng
E: số cạnh trie thật đang dùng
P: số ô nút đã có trong pool, kể cả ô rảnh
C: capacity mà vùng chứa nút đang được cấp
σ: kích thước alphabet
~~~

Với trie thuần một gốc, mỗi nút khác gốc có đúng một cạnh cha:

~~~text
E = U - 1
~~~

Nếu chỉ thêm và không thu hồi nút, số nút đã tạo bị chặn bởi:

~~~text
U <= D + 1
~~~

Gốc là phần cộng 1. Mỗi ký tự của một lần thêm tạo tối đa một nút mới; thêm trùng hoặc chung tiền tố không bắt buộc tạo nút.

Nếu xóa logic nhưng giữ đường cũ, U trong nghĩa cấu trúc đã cấp vẫn có thể lớn hơn nhiều số tiền tố của các từ hiện sống. Khi dùng pool có tái sử dụng:

~~~text
số nút sống <= số ô pool <= capacity
~~~

Ba đại lượng tương ứng ba câu hỏi:

- Có bao nhiêu trạng thái còn tham gia lời giải?
- Có bao nhiêu ô đã từng được tạo trong vùng chứa?
- Có bao nhiêu ô bộ nhớ hiện được dành cho vùng chứa?

Không dùng số từ đang có để thay cho cả ba.

### 1.1. Ví dụ đếm nút bằng tiền tố khác nhau

Thêm:

~~~text
"car"
"cat"
"dog"
"car" lần nữa
~~~

Các tiền tố không rỗng khác nhau là:

~~~text
c, ca, car, cat, d, do, dog
~~~

Có 7 nút ngoài gốc:

~~~text
U = 8
E = 7
D = 12
~~~

Bản sao "car" thứ hai không tạo nút, nhưng có thể tăng bộ đếm tần suất. Vì vậy số bản sao và số nút là hai trục độc lập.

Nếu chỉ thêm một từ dài một triệu ký tự, trie có thể là một đường dài với khoảng một triệu nút. Không cần nhiều từ mới có rủi ro bộ nhớ lớn hoặc stack sâu.

### 1.2. Nhiều test và lịch sử thao tác

Giả sử mỗi thời điểm chỉ có một từ, nhưng lần lượt:

~~~text
thêm từ mới
xóa từ đó
thêm một từ mới khác
...
~~~

Với xóa logic, các tiền tố đã gặp vẫn nằm trong bộ nhớ. Chặn “tối đa một từ đang sống” không chặn số nút lịch sử.

Cần đọc chính xác đề cho:

- Tổng độ dài mọi lần thêm.
- Tổng độ dài các từ đang sống tại một thời điểm.
- Tổng quy mô qua nhiều test.
- Số ký tự khác nhau có thể xuất hiện.

Các loại chặn này dẫn đến cách cấp phát và thu hồi khác nhau.

## 2. Tính bộ nhớ từ cấu trúc dữ liệu thật

Một công thức tổng quát:

~~~text
B ≈ capacity_nút × sizeof(Node)
  + capacity_cạnh × sizeof(Edge)
  + các mảng theo nút
  + dữ liệu mẫu và văn bản còn giữ
  + hàng đợi, đường đi tạm, danh sách kết quả
  + phần quản lý và cấp phát khác
~~~

Đây là ngân sách theo các thành phần, không phải số bộ nhớ tiến trình đã đo. Cần tính những vùng cùng tồn tại tại thời điểm đạt đỉnh.

Nếu Node chứa vector hoặc map, sizeof(Node) chỉ bao gồm đối tượng container và các trường trực tiếp. Vùng động mà container sở hữu còn phải cộng riêng. Ngược lại, không cộng hai lần những trường đã nằm trong Node.

### 2.1. Padding và kích thước môi trường

Xét:

~~~cpp
#include <array>
#include <cstdint>

struct DenseNode {
    std::array<int, 26> child;
    int64_t terminal;
    int64_t subtree;
};
~~~

Nếu int 4 byte và int64_t 8 byte, tổng kích thước trường là 120 byte. Trên một môi trường có sizeof(DenseNode) = 120, một triệu phần tử đã cần:

~~~text
120 000 000 byte ≈ 114,44 MiB
~~~

Không suy rằng mọi struct luôn bằng tổng kích thước trường. Trình biên dịch có thể thêm padding để đáp ứng căn chỉnh. sizeof của kiểu lớp tính cả phần padding của đối tượng. [cppreference — sizeof](https://en.cppreference.com/cpp/language/sizeof).

Nên tự đo sizeof trên trình biên dịch tương đương hệ thống chấm khi quyết định sát bộ nhớ:

~~~cpp
#include <iostream>
#include <vector>

std::cout << sizeof(DenseNode) << '\n';
std::cout << sizeof(std::vector<int>) << '\n';
~~~

Đo kích thước đối tượng không thay thế việc đo capacity và bộ nhớ động bên trong.

### 2.2. MB và MiB

Bài này dùng:

~~~text
1 MiB = 1 048 576 byte
1 MB theo hệ thập phân = 1 000 000 byte
~~~

Đừng đổi 120 triệu byte thành 120 MiB. Khi giới hạn đề ghi MB, nên xem cách hệ thống chấm định nghĩa nếu phải quyết định sát biên. Một phương án chỉ “vừa” khi bỏ qua các vùng phụ vẫn chưa đủ để kết luận an toàn.

## 3. Mảng con dày: nhanh, đơn giản nhưng nhân theo alphabet

Mỗi nút giữ một ô cho mọi ký tự:

~~~cpp
struct Node {
    int child[26];
    int terminal;
};
~~~

Một ô child[c] là chỉ số nút con hoặc sentinel không có cạnh. Tìm/chèn một cạnh theo ký tự O(1), không cần tìm trong danh sách.

### 3.1. Ngân sách cơ bản

Nếu mỗi chỉ số 4 byte, riêng bảng con chiếm:

~~~text
4σU byte
~~~

Với U = 1 000 000:

| Alphabet | Riêng các ô child |
|---|---:|
| Hai bit 0, 1 | 8 000 000 byte |
| 26 chữ thường | 104 000 000 byte |
| 256 giá trị byte | 1 024 000 000 byte |

Thêm bộ đếm, failure link, trạng thái output hoặc các mảng phụ sau đó.

Một alphabet nhỏ là điều kiện quan trọng. Dùng bảng 256 con vì “char có 256 giá trị” có thể tốn gấp gần mười lần bảng 26 con, dù dữ liệu chỉ chứa a–z.

### 3.2. Tốn cả công khởi tạo ô rỗng

Một nút mới cần các ô child có giá trị ban đầu xác định. Với -1 làm sentinel:

~~~cpp
std::fill(std::begin(child), std::end(child), -1);
~~~

Khởi tạo U nút dày tốn O(σU). Với σ cố định nhỏ, thường gộp vào O(U); với alphabet lớn phải giữ hệ số ấy.

Không để mảng chưa khởi tạo rồi chỉ gán cạnh vừa dùng. Những ô còn lại có thể bị đọc như các chỉ số hợp lệ và tạo lỗi truy cập bộ nhớ.

### 3.3. Khi nào nên chọn?

Mảng dày là ứng viên tốt khi:

- Alphabet nhỏ, cố định.
- Truy cập chuyển theo ký tự diễn ra rất nhiều.
- Số nút sau biến đổi vừa bộ nhớ.
- Cần duyệt các con theo thứ tự ký tự đơn giản.
- Muốn bảng chuyển automaton đầy đủ cho DP.

Không cần ép mọi bài sang cạnh thưa nếu bảng dày đã vừa và thuận tiện. Ngược lại, “truy vấn O(L)” không đủ biện hộ cho một bảng không thể cấp trong giới hạn.

## 4. Cạnh thưa: chỉ lưu những cạnh thật có

Trie có U − 1 cạnh thật, nhưng bảng dày chứa σU ô. Cạnh thưa tận dụng chênh lệch này.

Tại một nút có bậc d, cần ánh xạ:

~~~text
nhãn ký tự -> chỉ số nút con
~~~

Cách lưu ánh xạ quyết định thời gian tìm, chi phí cập nhật và khả năng duyệt có thứ tự.

### 4.1. Vector cạnh riêng trong mỗi nút

Ví dụ:

~~~cpp
#include <utility>
#include <vector>

struct SparseNode {
    std::vector<std::pair<unsigned char, int>> children;
    int64_t terminal = 0;
};
~~~

Ưu điểm: không lưu 26 hoặc 256 ô rỗng ở mỗi nút.

Cần tính thêm:

- Đối tượng vector tại mọi nút, kể cả nút lá.
- capacity của từng vector con.
- Padding của pair hoặc Edge.
- Nhiều lần cấp các vùng nhỏ.
- Bộ nhớ tạm khi một danh sách con tăng.

Nếu mỗi vector có kích thước đối tượng 24 byte trong môi trường đang xét, một triệu vector con đã là 24 triệu byte trước các phần tử cạnh. Con số 24 là giả định môi trường, không phải hằng số chuẩn C++.

Nếu danh sách chưa sắp, tìm một ký tự O(d). Nếu danh sách sắp, tìm bằng nhị phân O(log(d + 1)), nhưng chèn giữa có thể dịch O(d) phần tử. Với d thường nhỏ, tìm tuyến tính có thể là lựa chọn hợp lý; cần đo ở dữ liệu tương ứng thay vì chỉ nhìn bậc log.

### 4.2. Pool cạnh toàn cục và danh sách liên kết bằng chỉ số

Lưu một mảng cạnh chung:

~~~cpp
struct Edge {
    int to;
    int next;
    unsigned char label;
};
~~~

Mỗi nút chỉ giữ first, là chỉ số cạnh đầu hoặc -1. Các cạnh cùng cha nối qua next:

~~~text
first[v] -> cạnh e1 -> cạnh e2 -> ... -> -1
~~~

Một cạnh gồm nhãn, đích và liên kết tới cạnh anh em kế. Tìm ký tự bằng cách quét d cạnh. Không có cấp phát container riêng cho từng nút.

Với trie thuần, chỉ có U − 1 cạnh. Nếu Node 24 byte và Edge 12 byte theo môi trường đang xét:

~~~text
B_phần_tử = 24U + 12(U - 1)
           = 36U - 12 byte
~~~

Một triệu nút cần khoảng 36 triệu byte dữ liệu phần tử, thấp hơn ví dụ DenseNode 120 triệu byte. So sánh này chỉ đúng cho các trường đã nêu; nếu thêm nhiều thông tin khác, tính lại cả hai.

Đổi lại, mỗi bước đi cần tìm nhãn thay vì truy cập trực tiếp. Danh sách chèn ở đầu không tự có thứ tự từ điển; truy vấn kth cần một cách duyệt nhãn tăng riêng.

### 4.3. Map và hash map

Map có thứ tự hỗ trợ tìm theo nhãn với O(log(d + 1)) và duyệt các con có thứ tự. Tuy nhiên mỗi phần tử thường có nhiều liên kết và phần quản lý của cây; không tính bộ nhớ chỉ bằng sizeof(pair<label, id>).

Hash map thuận tiện khi alphabet rộng, có truy cập tìm cạnh trung bình nhanh. Nó có bucket, phần quản lý và thường không có thứ tự duyệt theo nhãn. Chặn thời gian còn phụ thuộc cơ chế hash, không tự là O(1) xấu nhất.

Một container riêng tại mọi nút, kể cả hàng trăm nghìn nút lá, có thể tốn hơn một pool cạnh đơn giản. Không chọn map chỉ vì cạnh thưa mà bỏ qua số container.

### 4.4. Bảng so sánh thao tác

| Biểu diễn | Tìm cạnh tại bậc d | Thêm cạnh | Duyệt nhãn tăng |
|---|---|---|---|
| Mảng σ con | O(1) | O(1) sau khi có nút mới | Quét σ ô |
| Vector không sắp | O(d) | Push ở cuối khấu hao O(1) | Cần sắp hoặc chọn nhãn riêng |
| Vector đã sắp | O(log(d + 1)) | O(d) do dịch phần tử | Trực tiếp theo danh sách |
| Pool liên kết chỉ số | O(d) | O(1) gắn cạnh sau khi biết chưa có | Không tự có thứ tự |
| Map có thứ tự | O(log(d + 1)) | O(log(d + 1)) | Có thứ tự |
| Hash map | Trung bình phụ thuộc hash | Trung bình phụ thuộc hash | Không tự có thứ tự |

Bảng chỉ nói về một tập con tại một nút. Thao tác trên một từ phải cộng chi phí qua các ký tự, cộng cả việc tạo, khởi tạo và cấp phát nút nếu có.

## 5. Dữ liệu tĩnh có thể được đóng gói theo đoạn cạnh

Nếu chỉ xây một lần rồi truy vấn, có thể chuyển sang dạng giống CSR:

~~~text
offset[0..U]
label[0..E)
to[0..E)
~~~

Các cạnh của nút v nằm trong:

~~~text
[offset[v], offset[v + 1])
~~~

Có thể sắp các cạnh trong mỗi đoạn theo label để tìm bằng nhị phân hoặc quét d cạnh liền nhau.

Ưu điểm:

- Không cần trường next cho từng cạnh.
- Các cạnh cùng cha nằm liên tiếp.
- Không có vector con tại mỗi nút.
- Dễ tính số phần tử đã cấp.

Với offset và to 4 byte, label 1 byte, riêng các mảng cạnh là:

~~~text
4(U + 1) + 4E + E
~~~

Đây là công thức phần tử cho các mảng tách rời; nếu đóng label và to vào struct, padding có thể làm cạnh thành 8 byte thay vì 5.

### 5.1. Chi phí chuyển đổi và bộ nhớ đỉnh

Một cách xây:

1. Dựng trie tạm.
2. Đếm bậc từng nút.
3. Tính tổng tiền tố tạo offset.
4. Ghi các cạnh vào mảng phẳng.
5. Sắp từng đoạn nếu cần.
6. Giải phóng biểu diễn tạm sau khi bản mới đã sẵn sàng.

Trong bước 4–5, có thể cùng tồn tại trie tạm, mảng mới và các bộ đếm. Nếu giới hạn hẹp, bộ nhớ lúc chuyển có thể cao hơn cả hai trạng thái cuối riêng lẻ.

Không thể “xóa nguồn trước rồi ghi đích” nếu chưa có cách giữ đủ thông tin. Muốn tránh cùng tồn tại, cần thuật toán chuyển tại chỗ hoặc cách dựng khác đã được thiết kế rõ.

### 5.2. Hạn chế cập nhật

Chèn thêm một cạnh vào đoạn giữa CSR có thể buộc dịch các cạnh và sửa nhiều offset. Vì vậy nó phù hợp hơn với:

~~~text
xây xong -> đóng băng cấu trúc -> truy vấn nhiều lần
~~~

Nếu chỉ cập nhật tần suất của các từ đã có sẵn đường, vẫn có thể giữ cạnh tĩnh và thay các bộ đếm. Nếu cho thêm từ có tiền tố mới, cần một tầng cập nhật bổ sung hoặc xây lại.

Biểu diễn tĩnh không có nghĩa mọi trường đều bất biến; cần phân biệt cấu trúc cạnh với giá trị đếm.

## 6. Số nút, số cạnh và số chuyển trong automaton

Trie có U − 1 cạnh thật, nhưng một DFA với bảng chuyển đầy đủ có thể cần:

~~~text
U × σ chuyển
~~~

Trong Aho–Corasick, một cạnh trie thiếu vẫn có thể có chuyển fallback tới một nút khác hoặc về gốc. Các chuyển này không tạo nút mới nhưng có thể tạo nhiều ô nhớ.

Ba lựa chọn phổ biến:

- Giữ cạnh trie thưa và tính chuyển bằng failure link.
- Lưu go đầy đủ bằng bảng dày để mỗi ký tự chuyển O(1).
- Lưu một phần chuyển đã tính và bộ nhớ đệm cho phần cần dùng.

Cách thứ ba có thể dần tạo nhiều cặp (trạng thái, ký tự), tới O(Uσ) nếu mọi cặp đều được hỏi. “Lazy” không bảo đảm bộ nhớ luôn O(U).

Tài liệu [CP-Algorithms — Aho–Corasick](https://cp-algorithms.com/string/aho_corasick.html) phân biệt các cạnh trie với chuyển đầy đủ và mô tả lựa chọn bảng chuyển hoặc biểu diễn thích hợp cho alphabet lớn.

### 6.1. Không cộng hai bảng nếu code chỉ dùng một bảng

Một số cài đặt có cả next cho cạnh trie và go cho chuyển đầy đủ. Khi ấy phải tính cả hai.

Một số cài đặt dùng cùng một bảng:

~~~text
trước build: cạnh trie, thiếu = -1
sau build: điền cả fallback
~~~

Khi ấy không cộng thêm một bảng go không tồn tại. Nhưng bảng sau build không còn là cây con thuần; không được tiếp tục chèn như cũ hoặc dùng mọi ô khác -1 để DFS “các con”. Các chuyển fallback có thể tạo vòng hoặc quay về tổ tiên.

### 6.2. Các mảng và output đi kèm

Ngoài cạnh, Aho–Corasick có thể giữ:

~~~text
failure[U]
outputLink[U]
bad[U] hoặc số mẫu kết thúc
thứ tự BFS hoặc hàng đợi
id nút kết thúc cho từng mẫu
các bộ đếm theo trạng thái
~~~

Nếu chỉ cần tổng số lần xuất hiện, không nhất thiết sao chép mọi id mẫu theo failure vào từng nút. Với nhiều mẫu là hậu tố của nhau, các danh sách kế thừa có thể rất lớn.

Ví dụ các mẫu:

~~~text
a, aa, aaa, ..., a^h
~~~

Nếu mỗi trạng thái giữ toàn bộ id của các mẫu hậu tố, tổng số phần tử có thể là Θ(h²), dù trie chỉ có h + 1 nút. Tùy yêu cầu, có thể dùng một tổng outCount, output link hoặc lan truyền bộ đếm thay cho sao chép danh sách.

Nếu thực sự phải xuất từng lần khớp, số kết quả vẫn có thể lớn; không có biểu diễn nào làm mất chi phí xuất những kết quả được yêu cầu.


## 7. Giữ chỉ số ổn định trong pool nút

Pool là vùng lưu nhiều nút cùng một kiểu. Thay vì new riêng từng nút, có thể đặt chúng trong vector<Node> và lưu các liên kết bằng chỉ số:

~~~text
nút 0: gốc
nút 1, 2, ...: các ô trong pool
child hoặc edge.to: chỉ số vào pool
~~~

Khi vector chuyển sang vùng nhớ mới, số thứ tự các phần tử không đổi nếu không chèn/xóa giữa hoặc sắp xếp lại. Nhờ đó id vẫn dùng được dù địa chỉ thay đổi.

### 7.1. Không giữ tham chiếu qua push/emplace

Mẫu nguy hiểm:

~~~cpp
// Khong dung:
//
// int& target = nodes[u].child[c];
// if (target == -1) {
//     target = static_cast<int>(nodes.size());
//     nodes.emplace_back();
// }
// u = target; // target co the tro vao vung nho cu.
~~~

Nếu emplace_back làm tái cấp phát, tham chiếu target không còn hợp lệ. Cách an toàn hơn:

~~~cpp
int target = nodes[u].child[c];

if (target == -1) {
    target = static_cast<int>(nodes.size());
    nodes.emplace_back();
    nodes[u].child[c] = target;
}

u = target;
~~~

Các u, target là giá trị chỉ số, không phải tham chiếu tới ô trong vector. Sau khi thêm, truy cập lại nodes[u] trong vùng hiện tại.

reserve có thể tránh tái cấp phát khi số phần tử vẫn trong capacity đã cấp, nhưng code dùng chỉ số vẫn dễ giữ đúng khi chặn thay đổi. reserve cũng có thể tự làm mất hiệu lực các tham chiếu nếu nó tăng capacity. [cppreference — vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve).

### 7.2. Không dùng vector.erase để thu hồi một id

Nếu xóa phần tử thứ 5 trong vector, các phần tử sau nó bị dịch sang trước. Một cạnh đang lưu to = 100 không còn chỉ cùng nút cũ.

Với pool liên kết bằng id:

~~~text
không erase một ô ở giữa
không sort các Node đang được tham chiếu
không chèn giữa để đổi thứ tự Node
~~~

Có thể để ô rảnh rồi tái sử dụng chính id ấy. Nếu muốn nén lại toàn pool, phải tạo ánh xạ oldId -> newId và sửa **mọi** liên kết phụ thuộc, kể cả failure, output, id mẫu hoặc dữ liệu bên ngoài.

Quy tắc mất hiệu lực của erase và việc dịch các phần tử được mô tả trong [cppreference — vector::erase](https://en.cppreference.com/cpp/container/vector/erase). Với trie, lỗi không chỉ là iterator: các số nguyên id vẫn còn giá trị nhưng đã chỉ sai đối tượng.

### 7.3. Con trỏ riêng từng nút và arena

Một cách khác là cấp từng Node trên heap và giữ con trỏ. Địa chỉ của một nút không thay đổi vì nút khác được thêm, nhưng phải trả giá cho:

- Số lần cấp phát nhiều.
- Phần quản lý mỗi vùng cấp.
- Con trỏ thường rộng hơn một chỉ số 32 bit.
- Truy cập có thể phân tán.
- Quản lý hủy và tái sử dụng.

Arena theo khối có thể giảm số lần cấp phát và giữ địa chỉ ổn định nếu các khối không bị di chuyển. Tuy nhiên, arena phải quản lý căn chỉnh, vòng đời đối tượng và hủy tài nguyên đúng nếu Node chứa container. Không cần tự viết allocator phức tạp khi vector theo id đã đáp ứng bài thi.

Không trả con trỏ ra ngoài rồi tái sử dụng ô của nó cho một nút mới mà không có quy tắc quyền sở hữu. Một con trỏ “vẫn đọc được” có thể trỏ tới một đối tượng khác với ý nghĩa ban đầu.

## 8. Size, capacity và bộ nhớ đỉnh

### 8.1. reserve không tạo phần tử

~~~cpp
std::vector<Node> nodes;
nodes.reserve(limit);
~~~

Sau hai dòng này:

~~~text
nodes.size() vẫn bằng 0
nodes.capacity() ít nhất bằng limit nếu thành công
~~~

Không được truy cập nodes[0] cho đến khi tạo phần tử, chẳng hạn emplace_back.

Ngược lại:

~~~cpp
std::vector<Node> nodes(limit);
~~~

tạo limit đối tượng Node. Nếu Node dày khởi tạo 26 con, toàn bộ công khởi tạo cũng xảy ra theo số đối tượng đó, dù cuối cùng chỉ dùng một ít.

Chọn giữa:

- Cấp sẵn toàn bộ phần tử bằng mảng/vector cố định.
- reserve vùng rồi tạo dần phần tử.
- Tăng vector theo nhu cầu.
- Cấp theo từng khối.

Mỗi cách có thời gian khởi tạo, capacity và đỉnh cấp phát khác nhau.

### 8.2. Tăng vùng chứa có thể cần cả vùng cũ và mới

Khi capacity hết, vector có thể cấp một vùng mới rồi di chuyển các phần tử. Trong quá trình ấy, bộ nhớ cũ và mới có thể cùng tồn tại.

Không có một hệ số tăng capacity cố định chung cho mọi thư viện C++. Để lập ngân sách sát:

~~~text
B_cuối = capacity × sizeof(Node)
B_tạm_cấp_lại có thể gồm vùng cũ + vùng mới
~~~

Nếu một lần chạy đã sát giới hạn, capacity cuối thấp hơn giới hạn chưa chứng minh đỉnh bộ nhớ cũng thấp hơn giới hạn.

reserve một chặn hợp lý có thể tránh nhiều lần tăng. Nhưng reserve một chặn quá thô cũng chiếm vùng lớn ngay cả khi các từ chia sẻ nhiều tiền tố. Cần chọn theo thông tin đề và giới hạn, không reserve một số “thật lớn cho chắc”.

Gọi reserve(size + 1) trước từng lần thêm có thể gây quá nhiều lần tái cấp phát ở những cài đặt chỉ cấp theo yêu cầu. Không dùng nó thay cho cơ chế tăng vùng hoặc một lần dự kiến dung lượng.

### 8.3. clear không đồng nghĩa trả capacity

clear hủy các phần tử và đặt size bằng 0, nhưng giữ capacity của vector. [cppreference — vector::clear](https://en.cppreference.com/cpp/container/vector/clear).

Điều này hữu ích khi xử lý nhiều test:

~~~text
test sau dùng lại vùng của test trước
~~~

nhưng không phải cách chắc chắn làm giảm bộ nhớ đã dành cho vector.

shrink_to_fit là yêu cầu giảm capacity, có thể không được thực hiện; nếu có tái cấp phát, nó còn có chi phí và có thể làm mất hiệu lực tham chiếu. [cppreference — vector::shrink_to_fit](https://en.cppreference.com/cpp/container/vector/shrink_to_fit).

Nếu muốn kết thúc vòng đời cả cấu trúc, có thể để nó ra khỏi scope hoặc hủy/reset đúng đối tượng. Bộ cấp phát/runtime có thể còn quản lý vùng đã trả, nên không đồng nhất “container đã nhả vùng” với việc một công cụ theo dõi tiến trình chắc chắn giảm ngay con số RSS.

### 8.4. Nhiều test: xóa đúng vùng đã dùng

Với mảng dung lượng MAX_NODE, memset toàn bộ MAX_NODE × σ mỗi test có thể tốn nhiều công dù test nhỏ.

Một lựa chọn là:

- Chỉ khởi tạo mỗi nút khi nó được tạo.
- Lưu số nút đã dùng.
- Khi bắt đầu test mới, đặt lại trạng thái gốc, bộ đếm pool và danh sách rảnh.
- Mọi ô được cấp lại phải được khởi tạo trước khi dùng.

Không chỉ đặt used = 1 mà giữ gốc có các con trỏ/id cũ. Nếu gốc vẫn trỏ tới những ô được coi là rảnh, trie mới có thể nhìn thấy dữ liệu của test trước.

## 9. Ba mức xóa và tái sử dụng

### 9.1. Xóa logic

Giảm tần suất từ và số lượng cây con, giữ các nút/cạnh đã tạo. Cách này đơn giản và phù hợp nếu tổng độ dài lịch sử đã đủ nhỏ.

Chỉ số ổn định, thêm lại dùng đường cũ. Bộ nhớ theo lịch sử, không theo tập hiện sống.

### 9.2. Cắt nhánh rỗng

Trong trie đa tập, lưu:

~~~text
terminal[v] = số bản sao kết thúc tại v
subtree[v] = số bản sao trong cây con v
~~~

Nếu đã kiểm tra một từ có tồn tại, xóa một bản sao làm giảm subtree trên toàn đường và terminal ở cuối.

Khi subtree[v] = 0, không còn bản sao nào trong cả cây con đó. Có thể bỏ nhánh khỏi cha. Nhưng việc bỏ một liên kết chưa đủ để thu hồi tất cả ô con bên dưới; phải duyệt hoặc cắt từ dưới lên.

Với xóa một từ trong một trie đã luôn giữ gọn, đi ngược đường từ cuối về gốc:

1. Nếu nút còn subtree > 0, dừng cắt.
2. Nếu subtree = 0, nút sâu nhất cần cắt phải không còn con sống.
3. Gỡ cạnh cha–con.
4. Đưa cạnh và nút vào danh sách rảnh.
5. Tiếp tục với cha, không thu hồi gốc.

Nếu terminal về 0 nhưng subtree còn dương, nút vẫn cần cho các từ dài hơn. Không cắt chỉ vì từ tại nút đã hết bản sao.

### 9.3. Danh sách rảnh

Một ô được bỏ không cần xóa khỏi vector. Có thể dùng một trường không còn cần của ô đó để nối danh sách rảnh:

~~~text
freeNode -> ô nút rảnh -> ô nút rảnh khác -> -1
freeEdge -> ô cạnh rảnh -> ô cạnh rảnh khác -> -1
~~~

Khi cấp mới:

- Nếu có ô rảnh, lấy đầu danh sách và reset toàn bộ trường.
- Nếu không có, emplace_back.
- Chỉ gắn liên kết từ cấu trúc sống tới ô sau khi nó đã có nội dung đúng.

Một trường có hai nghĩa tùy vòng đời cần được mô tả rõ. Trong cài đặt dưới:

~~~text
Node.first:
    nút sống -> cạnh đầu
    nút rảnh -> nút rảnh kế tiếp

Edge.next:
    cạnh sống -> cạnh anh em kế tiếp
    cạnh rảnh -> cạnh rảnh kế tiếp
~~~

Một ô không được đồng thời nằm trong cấu trúc sống và danh sách rảnh.

## 10. Cài đặt C++17: pool cạnh thưa có tái sử dụng

### 10.1. Phạm vi của ví dụ

Đây là **trie thuần**, không có failure link, output link hoặc các id nút do bên ngoài giữ. Các thao tác:

~~~text
ADD s      thêm một bản sao
DEL s      xóa một bản sao, in 1/0
COUNT s    số bản sao đúng bằng s
PREFIX p   số bản sao có tiền tố p
STATS      in số nút sống, ô nút pool, cạnh sống, ô cạnh pool
~~~

Input dòng đầu là q, tiếp theo q thao tác. Từ input không rỗng, chỉ a–z. Có thể dùng:

~~~text
q <= 200 000
tổng độ dài mọi từ trong thao tác ADD <= 1 000 000
tổng độ dài mọi tham số chuỗi <= 2 000 000
~~~

Các chỉ số nút/cạnh vừa int theo các chặn này. Bộ đếm dùng int64_t. Lớp vẫn có thể nhận "" khi gọi API trực tiếp, nhưng định dạng token >> không nhập chuỗi rỗng.

Biểu diễn cạnh là danh sách không sắp. Tìm con quét các cạnh thật của một nút, tối đa 26 trong alphabet của đề. Bài không hỗ trợ truy vấn thứ tự từ điển trực tiếp bằng thứ tự lưu cạnh.

### 10.2. Mã nguồn

~~~cpp
#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
using namespace std;

class RecycledSparseTrie {
private:
    struct Node {
        int64_t subtree = 0;
        int64_t terminal = 0;
        int first = -1;
    };

    struct Edge {
        int to = -1;
        int next = -1;
        unsigned char label = 0;
    };

    vector<Node> nodes;
    vector<Edge> edges;

    int freeNode = -1;
    int freeEdge = -1;
    int liveNodes = 1;
    int liveEdges = 0;

    static bool validWord(const string& s) {
        for (char ch : s) {
            if (ch < 'a' || ch > 'z') {
                return false;
            }
        }
        return true;
    }

    int findEdge(int u, unsigned char label) const {
        for (int e = nodes[u].first; e != -1; e = edges[e].next) {
            if (edges[e].label == label) {
                return e;
            }
        }
        return -1;
    }

    int allocateNode() {
        int id;

        if (freeNode != -1) {
            id = freeNode;
            freeNode = nodes[id].first;
            nodes[id] = Node{};
        } else {
            assert(nodes.size() <
                   static_cast<size_t>(numeric_limits<int>::max()));
            id = static_cast<int>(nodes.size());
            nodes.emplace_back();
        }

        ++liveNodes;
        return id;
    }

    int allocateEdge(unsigned char label, int to, int next) {
        int id;

        if (freeEdge != -1) {
            id = freeEdge;
            freeEdge = edges[id].next;
            edges[id] = Edge{};
        } else {
            assert(edges.size() <
                   static_cast<size_t>(numeric_limits<int>::max()));
            id = static_cast<int>(edges.size());
            edges.emplace_back();
        }

        edges[id].label = label;
        edges[id].to = to;
        edges[id].next = next;
        ++liveEdges;
        return id;
    }

    void releaseNode(int u) {
        assert(u != 0);
        assert(nodes[u].first == -1);
        assert(nodes[u].terminal == 0);
        assert(nodes[u].subtree == 0);

        nodes[u] = Node{};
        nodes[u].first = freeNode;
        freeNode = u;
        --liveNodes;
    }

    void detachAndReleaseEdge(int parent, int targetEdge) {
        int previous = -1;
        int current = nodes[parent].first;

        while (current != -1 && current != targetEdge) {
            previous = current;
            current = edges[current].next;
        }

        assert(current == targetEdge);
        int nextSibling = edges[targetEdge].next;

        if (previous == -1) {
            nodes[parent].first = nextSibling;
        } else {
            edges[previous].next = nextSibling;
        }

        edges[targetEdge] = Edge{};
        edges[targetEdge].next = freeEdge;
        freeEdge = targetEdge;
        --liveEdges;
    }

    int locate(const string& s) const {
        assert(validWord(s));

        int u = 0;
        for (unsigned char label : s) {
            int e = findEdge(u, label);
            if (e == -1) {
                return -1;
            }
            u = edges[e].to;
        }
        return u;
    }

public:
    RecycledSparseTrie() {
        nodes.emplace_back(); // Goc khong bao gio bi thu hoi.
    }

    void insert(const string& s) {
        assert(validWord(s));

        // Tao duong truoc, chi giu cac chi so qua emplace_back.
        int u = 0;
        for (unsigned char label : s) {
            int e = findEdge(u, label);

            if (e == -1) {
                int v = allocateNode();
                int oldFirst = nodes[u].first;
                e = allocateEdge(label, v, oldFirst);
                nodes[u].first = e;
            }

            u = edges[e].to;
        }

        // Duong da co du; cap nhat so luong.
        ++nodes[0].subtree;
        u = 0;

        for (unsigned char label : s) {
            int e = findEdge(u, label);
            assert(e != -1);
            u = edges[e].to;
            ++nodes[u].subtree;
        }

        ++nodes[u].terminal;
    }

    int64_t countExact(const string& s) const {
        int u = locate(s);
        return (u == -1 ? 0 : nodes[u].terminal);
    }

    int64_t countPrefix(const string& s) const {
        int u = locate(s);
        return (u == -1 ? 0 : nodes[u].subtree);
    }

    bool eraseOne(const string& s) {
        assert(validWord(s));

        vector<int> path;
        vector<int> incoming;
        path.reserve(s.size() + 1);
        incoming.reserve(s.size());
        path.push_back(0);

        int u = 0;

        // Kiem tra va ghi lai duong, chua thay doi so luong.
        for (unsigned char label : s) {
            int e = findEdge(u, label);
            if (e == -1) {
                return false;
            }

            incoming.push_back(e);
            u = edges[e].to;
            path.push_back(u);
        }

        if (nodes[u].terminal == 0) {
            return false;
        }

        --nodes[u].terminal;
        for (int v : path) {
            --nodes[v].subtree;
        }

        // Di nguoc; moi nut duoc thu hoi da khong con con.
        for (size_t depth = incoming.size(); depth > 0; --depth) {
            int child = path[depth];

            if (nodes[child].subtree > 0) {
                break;
            }

            int parent = path[depth - 1];
            int e = incoming[depth - 1];

            detachAndReleaseEdge(parent, e);
            releaseNode(child);
        }

        return true;
    }

    int64_t size() const {
        return nodes[0].subtree;
    }

    void printStats(ostream& out) const {
        out << liveNodes << ' ' << nodes.size() << ' '
            << liveEdges << ' ' << edges.size() << '\n';
    }

    size_t reservedElementBytes() const {
        return nodes.capacity() * sizeof(Node)
             + edges.capacity() * sizeof(Edge);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int q;
    if (!(cin >> q)) {
        return 0;
    }

    RecycledSparseTrie trie;

    for (int i = 0; i < q; ++i) {
        string operation;
        cin >> operation;

        if (operation == "STATS") {
            trie.printStats(cout);
            continue;
        }

        string s;
        cin >> s;

        if (operation == "ADD") {
            trie.insert(s);
        } else if (operation == "DEL") {
            cout << (trie.eraseOne(s) ? 1 : 0) << '\n';
        } else if (operation == "COUNT") {
            cout << trie.countExact(s) << '\n';
        } else if (operation == "PREFIX") {
            cout << trie.countPrefix(s) << '\n';
        }
    }
}
~~~

### 10.3. Ví dụ thể hiện tái sử dụng

Input:

~~~text
13
ADD car
ADD cat
STATS
DEL car
STATS
COUNT car
PREFIX ca
ADD cab
STATS
DEL cat
DEL cab
STATS
PREFIX c
~~~

Output kỳ vọng:

~~~text
5 5 4 4
1
4 5 3 4
0
1
5 5 4 4
1
1
1 5 0 4
0
~~~

Sau car và cat, các nút sống là gốc, c, ca, car, cat. Xóa car làm một nút và một cạnh rảnh. Thêm cab tái dùng chúng, nên số ô pool không tăng.

Sau xóa cả cat và cab, chỉ gốc còn sống:

~~~text
liveNodes = 1
liveEdges = 0
~~~

nhưng vector vẫn có 5 ô nút và 4 ô cạnh. Đó là vùng có thể dùng lại, không phải bộ nhớ đã trả về hệ thống.

### 10.4. Vì sao thu hồi từ dưới lên đúng?

Sau khi xóa một bản sao:

- Nếu nút cuối còn terminal > 0, subtree cũng > 0, nên không cắt.
- Nếu nút cuối có từ dài hơn còn sống, subtree > 0, nên không cắt.
- Nếu subtree bằng 0, mọi bản sao trong cây con đã hết.

Bản cài đặt luôn thu hồi các nút rỗng ngay sau mỗi lần xóa thành công. Vì vậy không tồn tại nhánh con sống với số lượng 0. Khi đi ngược đường, các hậu duệ rỗng đã được cắt trước; nút chuẩn bị thu hồi không còn cạnh con.

Một cha còn một từ hoặc một nhánh khác sống sẽ có subtree > 0, làm vòng cắt dừng. Như vậy không mất phần chung mà từ còn sống cần dùng.

Các path, incoming được dùng nội bộ trong chính lần xóa. Khi ô con đã vào danh sách rảnh, vòng lặp chỉ tiếp tục với tổ tiên, không truy cập nó như một nút sống nữa.

### 10.5. Những giới hạn của cài đặt

- Không cung cấp id nút ra bên ngoài; id thu hồi có thể mang nghĩa khác ở lần thêm sau.
- Không tự giảm capacity sau xóa.
- Không chịu trách nhiệm phục hồi thao tác nếu cấp phát bộ nhớ ném ngoại lệ giữa chừng; bài mẫu giả định ngân sách đủ.
- Chỉ nhận alphabet đã được bảo đảm. assert là công cụ phát triển, có thể bị bỏ qua khi NDEBUG.
- Không có thứ tự từ điển trong danh sách cạnh; thứ tự chèn đầu không phải thứ tự nhãn.
- Không phải cấu trúc cập nhật mẫu động cho Aho–Corasick.

### 10.6. Độ phức tạp và các bộ nhớ tạm

Gọi L là độ dài tham số, d_v là bậc nút trên đường. Tìm mỗi cạnh quét tối đa d_v cạnh:

~~~text
tra từ/tiền tố: O(L + tổng d_v trên đường)
thêm:          hai lượt tương tự, tạo nút/cạnh O(1) khấu hao mỗi ô
xóa:           tra đường, cập nhật, gỡ cạnh anh em
               O(L + tổng bậc các nút liên quan)
~~~

Với alphabet a–z, d_v <= 26, nên thường viết O(26L) = O(L). Với alphabet lớn, cần giữ hệ số bậc; không gọi danh sách liên kết là truy cập cạnh O(1).

Xóa lưu path dài L + 1 và incoming dài L, cần O(L) bộ nhớ tạm. Cùng với chuỗi input, một từ rất dài vẫn tạo bộ nhớ theo độ dài dù cấu trúc không dùng đệ quy.

reservedElementBytes chỉ tính capacity của hai mảng phần tử. Nó không tính path, incoming, chuỗi, các đối tượng vector hoặc runtime; không báo con số này như toàn bộ bộ nhớ tiến trình.

Nếu free-list được dùng đúng và không có ô thất lạc, số ô pool của từng loại chỉ tăng khi mọi ô hiện có đều đang được dùng. Với cấu trúc một gốc này, các số ô gắn với mức đỉnh từng đạt của số nút/cạnh sống. Capacity vẫn có thể cao hơn số ô do cách tăng vector.


## 11. Không thu hồi nút automaton như nút trie thuần

Trong trie thuần, mỗi nút ngoài gốc chỉ được cha trỏ tới qua một cạnh. Nếu không có id bên ngoài, gỡ cạnh cha rồi bỏ cây con là một bài toán quyền sở hữu tương đối rõ.

Trong Aho–Corasick, một trạng thái còn có thể được tham chiếu bởi failure link, output link, các ô go đã tính, id kết thúc mẫu, thứ tự BFS, bảng DP hoặc trạng thái đang quét văn bản. Một nút không còn mẫu hoạt động trong cây con trie chưa chắc không còn liên kết tới từ nơi khác.

### 11.1. Ví dụ liên kết chéo

Có các mẫu "ab", "b". Nút "ab" có failure link tới nút "b". Nếu bỏ mẫu b rồi thu hồi ngay nút b theo quy tắc “không còn từ trong nhánh b”, failure của ab vẫn có thể trỏ tới id ấy.

Khi id b được dùng lại cho một nút khác, liên kết failure có thể trỏ vào một đối tượng hợp lệ về bộ nhớ nhưng sai nghĩa. Lỗi này khó phát hiện chỉ bằng kiểm tra id nằm trong mảng.

Do đó, không áp dụng nguyên RecycledSparseTrie cho một automaton đã có các liên kết chéo.

### 11.2. Các hướng xử lý

Tùy yêu cầu đề:

- Giữ cấu trúc automaton cố định, chỉ thay dữ liệu hoạt động của mẫu với thuật toán phù hợp.
- Xây lại toàn automaton theo lô khi cần.
- Chọn một phương pháp nhiều cấu trúc hoặc cấu trúc động đã được chứng minh.
- Nếu tái đánh số/thu hồi thật, sửa hoặc xây lại mọi liên kết phụ thuộc.

Không chỉ đổi terminal thành 0 rồi tin các tổng outCount hoặc bad đã lan theo failure tự cập nhật. Những tổng ấy là dữ liệu dẫn xuất; thay một mẫu có thể ảnh hưởng nhiều trạng thái.

Bài học không triển khai automaton động. Điều cần rút ra là quyền sở hữu của một nút phụ thuộc **mọi liên kết đang tham chiếu**, không chỉ cạnh cha trong trie.

## 12. Biểu diễn cạnh phải khớp cách dùng chuyển

### 12.1. Quét văn bản khác với hỏi mọi cặp trạng thái–ký tự

Nếu giữ cạnh trie và lần theo failure khi thiếu cạnh, trong một lượt quét văn bản có thể phân tích tổng số lần lùi theo độ sâu:

- Một ký tự làm độ sâu tăng tối đa 1 khi đi cạnh trie.
- Mỗi failure làm độ sâu giảm.
- Tổng công lùi được gắn với công tăng trong cùng lượt quét.

Điều đó không có nghĩa một truy vấn go(v, c) tùy ý từ một trạng thái được chọn sẵn luôn chỉ cần O(1) lần lùi. Một truy vấn riêng có thể đi qua nhiều failure.

Trong DP, có thể cần hỏi chuyển cho rất nhiều trạng thái và ký tự độc lập ở mỗi lớp. Không tự chuyển phân tích khấu hao của một lượt quét văn bản sang tất cả truy vấn độc lập ấy.

Vì thế bảng go đầy đủ có thể đáng giá cho DP trên automaton nhỏ, dù cạnh trie thưa tiết kiệm hơn cho bài tra từ. Nếu tìm cạnh ở mỗi failure bằng map hoặc danh sách, còn phải tính chi phí tìm cạnh tương ứng.

### 12.2. Cache chuyển là một quyết định bộ nhớ

Nếu memoize kết quả go(v, c), mỗi cặp đã hỏi có thể chiếm thêm một ô hoặc một bản ghi. Với T cặp khác nhau đã cache:

~~~text
bộ nhớ cache theo T
T <= Uσ với alphabet hữu hạn
~~~

Quét ít dữ liệu có thể chỉ dùng ít cặp. DP hỏi mọi cặp có thể làm cache thành bảng gần đầy đủ.

Nếu đã lưu một bảng go dày để “đánh dấu chưa tính”, nó đã cấp Uσ ô dù mới dùng vài chuyển. Lazy về thời gian tính không đồng nghĩa lazy về vùng lưu.

Cần tách ba câu hỏi:

~~~text
có cấp ô cho cặp chưa hỏi không?
có tính chuyển cho cặp chưa hỏi không?
có giữ kết quả sau khi đã hỏi không?
~~~

### 12.3. Tìm đúng nhãn hay duyệt có thứ tự?

Tra từ và đếm tiền tố chỉ cần tìm cạnh có nhãn bằng ký tự. Danh sách chèn đầu không sắp vẫn làm đúng.

Truy vấn từ thứ k theo từ điển cần xét các nhãn tăng dần. Có thể quét bảng con theo alphabet, giữ danh sách đã sắp, sắp một bản biểu diễn tĩnh hoặc sắp tạm các con khi truy vấn với chi phí được tính riêng.

Không duyệt pool theo id tăng rồi coi đó là từ điển. Id phụ thuộc thứ tự thêm, và sau tái sử dụng còn phản ánh lịch sử xóa.

Với alphabet lớn và rank/kth nhiều, map có thứ tự vẫn chưa tự có tổng trọng số của các nhánh nhỏ hơn. Lựa chọn biểu diễn cạnh không tách rời loại truy vấn.

## 13. Các cách giảm số ô hoặc số nút

### 13.1. Nén alphabet có điều kiện

Nếu biết trước chỉ có σ' ký tự cần phân biệt, có thể ánh xạ chúng về 0..σ' − 1 thay vì cấp toàn miền mã.

Với trie tĩnh, truy vấn có ký tự chưa từng xuất hiện trong dữ liệu không thể tiếp tục qua cạnh tương ứng.

Với Aho–Corasick cho các mẫu cố định, một ký tự không có trong **bất kỳ mẫu nào** đưa trạng thái về gốc: không có hậu tố không rỗng kết thúc bằng ký tự ấy mà là tiền tố mẫu. Có thể xử lý nhóm ký tự ngoài mẫu riêng.

Nếu đang **đếm số chuỗi** trên một alphabet lớn, các ký tự ngoài mẫu vẫn là nhiều lựa chọn phân biệt. Khi gộp chúng thành một loại chuyển về gốc, phải giữ trọng số bằng số ký tự của nhóm, không biến cả nhóm thành một lựa chọn.

Nếu cần thứ tự từ điển, ánh xạ nén phải bảo toàn thứ tự nhãn. Nếu thêm ký tự mới online, phải thiết kế cách mở rộng; đổi số thứ tự ký tự giữa chừng có thể làm bảng cũ sai.

### 13.2. Biểu diễn lai

Nhiều trie có rất nhiều nút bậc 0 hoặc 1 và ít nút bậc cao. Có thể giữ vài ô con ngay trong nút cho bậc nhỏ, rồi chuyển dạng khi vượt ngưỡng.

Lợi ích là tránh cấp riêng cho danh sách ngắn và giữ tra nhanh ở nút dày. Chi phí là trường đánh dấu loại, logic chuyển dạng và phần dung lượng dư.

Một cách lai khác là bảng dày ở một số tầng nông, cạnh thưa ở phần sâu. Các tầng nông thường được đi qua nhiều, nhưng giả định về bậc và tần suất vẫn cần phù hợp dữ liệu.

Không chọn ngưỡng từ một ví dụ. Tính sizeof của mọi biến thể, số nút mỗi loại và khả năng cập nhật làm chuyển dạng nhiều lần.

### 13.3. Nén đường bằng radix trie

Một đoạn đường không rẽ nhánh, không có điểm kết thúc từ cần giữ riêng ở giữa, có thể được thay bằng một cạnh có nhãn là cả đoạn ký tự.

Một từ rất dài khi ấy không bắt buộc có một đối tượng nút cho từng ký tự. Tuy nhiên, truy vấn vẫn phải so các ký tự nhãn cạnh; tổng công không tự biến thành O(1) theo độ dài từ.

Các điểm cần thiết kế:

- Chèn có thể tách nhãn ở vị trí khác nhau.
- Một từ kết thúc giữa nhãn phải tạo ranh giới phù hợp.
- Xóa có thể cho phép gộp lại đường một con.
- Nhãn có thể là offset–length vào vùng ký tự ổn định để tránh sao chép.
- Vùng chứa ký tự phải còn sống và giữ nội dung đúng khi cạnh dùng tới.

Không trỏ nhãn vào biến string input được dùng lại ở mỗi vòng lặp. Nếu dùng string_view, phải giữ đúng vòng đời và sự ổn định của vùng chứa.

Nén đường khác với chỉ đổi mảng con dày sang thưa. Muốn dùng cùng Aho–Corasick phải xét lại các trạng thái trung gian theo ký tự; không bỏ nút rồi giữ nguyên failure logic của trie thường.

### 13.4. Chỉ lưu trường cần dùng

Một template có thể giữ parent, depth, terminal, subtree, distinct, failure, outputLink, bfsOrder, cả next và go, rồi danh sách id mẫu. Một bài tra tồn tại từ không cần tất cả.

Trước khi bỏ trường, xác định nó có dùng trong thuật toán hoặc khôi phục không. Trước khi giữ trường, tính số byte nhân U và xem có thể suy từ thông tin khác với chi phí hợp lý không.

Ví dụ, xóa có thể lưu đường tạm theo từ truy vấn thay cho parent ở mọi nút. Đây là đổi chi phí lưu lâu theo U lấy vùng tạm theo độ dài từ.

Không hạ bộ đếm từ int64 xuống int32 nếu miền số lượng không cho phép. Chỉ số nút và tần suất có chặn khác nhau, nên chọn kiểu riêng cho từng trường.

## 14. So sánh bằng một ngân sách cụ thể

Giả sử:

~~~text
U = 800 001 nút
E = 800 000 cạnh thật
alphabet a-z
cần hai bộ đếm int64 mỗi nút
không có failure link
~~~

Các kích thước giả định:

~~~text
DenseNode: 120 byte
SparseNode có head và hai bộ đếm: 24 byte
LinkedEdge: 12 byte
đối tượng vector con: 24 byte
cạnh trong vector con sau padding: 8 byte
~~~

Bỏ capacity dư để có mốc phần tử:

| Phương án | Công thức phần chính | Byte |
|---|---:|---:|
| Mảng 26 con | 120U | 96 000 120 |
| Pool cạnh liên kết | 24U + 12E | 28 800 024 |
| Vector con mỗi nút, cộng hai bộ đếm | 40U + 8E | 38 400 040 |
| Cạnh tĩnh mảng tách, hai bộ đếm mỗi nút | 16U + 4(U+1) + 5E | 20 000 024 |

Ở phương án vector con, phần đối tượng tại nút được giả định là 24 + 16 = 40 byte; phải xác nhận sizeof thật. Ở phương án tĩnh, 5E là label 1 byte và to 4 byte trong hai mảng riêng, không phải một struct 5 byte.

Các mốc xấp xỉ lần lượt là 91,55 MiB, 27,47 MiB, 36,62 MiB và 19,07 MiB.

Không tuyên bố phương án cuối luôn tốt nhất. Nó cần cạnh tĩnh và có thể tốn vùng chuyển đổi; pool liên kết thuận tiện cập nhật nhưng phải tìm nhãn bằng quét; bảng dày có thể đáng giá cho hiệu năng nếu giới hạn cho phép.

Với giới hạn 64 MiB, phương án dày đã vượt chỉ từ mốc phần tử. Ba phương án còn lại mới là ứng viên cần tính nốt.

### 14.1. Cộng đúng các vùng cùng tồn tại

Nếu giữ input gồm tổng D ký tự và các offset, cộng vùng đó. Nếu xây CSR từ pool liên kết, có thể cùng tồn tại:

~~~text
pool cũ + mảng mới + bộ đếm bậc + con trỏ ghi
~~~

Trong ví dụ, hai mốc 28,8 triệu và 20 triệu đã cộng gần 48,8 triệu byte trước capacity, input và vùng tạm.

Không nhân bộ nhớ với số test nếu xử lý tuần tự rồi hủy trước test sau. Nhưng nếu cấu trúc lớn của test trước vẫn còn sống khi xây test sau, vùng nhớ có thể cộng hai lần ngoài ý muốn.

### 14.2. Kiểu chỉ số và phép nhân kích thước

Chỉ số 16 bit chỉ phù hợp khi toàn miền id và sentinel mã hóa vừa. Nếu uint16_t dùng 65535 làm sentinel, phải loại giá trị ấy khỏi các id hợp lệ.

Với int32 và sentinel -1, bảo đảm mọi phép ép nodes.size(), edges.size() và phép cộng offset đều hợp lệ.

Kiểm tra trước các biểu thức:

~~~text
số phần tử × sizeof(T)
U × σ
D + 1
offset[v] + degree[v]
~~~

Dùng size_t rộng không chứng minh vùng nhớ có thể cấp. Một số lượng vừa miền kiểu vẫn có thể vượt giới hạn bộ nhớ hàng nghìn lần.

### 14.3. Mảng tách trường hay struct?

Struct theo nút thuận tiện khi mỗi thao tác cần nhiều trường cùng một nút. Mảng tách có thể giảm padding hoặc tránh đọc các trường không cần khi quét.

Ví dụ to và next là mảng int, label là mảng unsigned char. Theo giả định 4, 4, 1 byte, phần tử cạnh chiếm 9E thay vì 12E của struct có padding.

Đổi lại phải quản lý ba vùng và giữ size/capacity cùng nghĩa theo id. Giảm số byte không tự chứng minh nhanh hơn; nhiều luồng truy cập mảng và cách tìm cạnh cần được đo trên thao tác thực tế.

## 15. Quy trình lựa chọn trước khi viết

Một phiếu ngắn nên gồm:

1. **Dữ liệu:** alphabet, tổng độ dài, có trùng, thêm/xóa online hay xây một lần.
2. **Cấu trúc:** chặn U, E thật, có bảng go đầy đủ hoặc liên kết phụ nào.
3. **Thao tác:** tìm đúng nhãn, duyệt nhãn tăng, rank/kth hay hỏi mọi ký tự.
4. **Bộ nhớ:** sizeof, capacity, input, hàng đợi, đường tạm, output và chuyển đổi.
5. **Vòng đời:** xóa logic, thu hồi nhánh, reset test hay hủy toàn bộ.
6. **Quyền sở hữu:** có ai giữ id, con trỏ hoặc view bên ngoài không.
7. **Quyết định:** phương án thỏa cả thời gian và bộ nhớ; ca nào sẽ đo phần chưa rõ.

Cạnh thưa có thể cứu MLE nhưng làm TLE nếu mỗi bước phải quét bậc rất lớn. Bảng dày có thể giúp chuyển nhanh nhưng không cấp nổi. Cần chọn một phương án thỏa cả hai giới hạn với cùng mô hình sử dụng.

Đo đạc hữu ích sau khi loại các phương án rõ ràng không thể vừa. Không cần cố cấp hơn một GB để kiểm chứng một biểu thức đã vượt giới hạn vài chục MiB.

## 16. Thiết kế kiểm thử quản lý bộ nhớ

Các kết quả dưới đây là kỳ vọng để người học tự kiểm thử. Bài không báo cáo đã chạy code, sanitizer hay benchmark.

### 16.1. Thêm trùng không tạo nút

Thêm "abc" ba lần:

~~~text
liveNodes = 4
liveEdges = 3
countExact("abc") = 3
countPrefix("a") = 3
~~~

Xóa một lần vẫn giữ 4 nút, 3 cạnh, còn tần suất 2. Ca này phân biệt số bản sao với số nút.

Nếu thêm trùng tạo một đường mới dù đã có cạnh cùng nhãn, có thể sinh nhiều con cùng nhãn và làm tra từ mơ hồ.

### 16.2. Tiền tố và phần chung

Thêm a, ab, ac rồi xóa a. Nút a vẫn sống vì ab và ac còn:

~~~text
countExact("a") = 0
countPrefix("a") = 2
~~~

Xóa ab chỉ thu hồi b; xóa ac cuối cùng thu hồi c rồi a, giữ gốc. Điều kiện cắt dựa trên subtree, không chỉ terminal.

### 16.3. Thu hồi cạnh đầu, giữa và cuối

Thêm các từ một ký tự a, b, c. Với chèn đầu, danh sách gốc có thứ tự c, b, a.

Tự thử xóa cạnh đầu, giữa và cuối ở các trạng thái phù hợp, rồi tra các từ còn lại. Ca này kiểm tra cả first của cha và next của cạnh trước. Một đường đơn không phát hiện lỗi nối cạnh anh em.

### 16.4. Xóa thất bại không đổi dữ liệu

Chỉ thêm abcd, rồi xóa ab hoặc abce:

~~~text
DEL trả false
mọi tần suất giữ nguyên
số nút và cạnh sống giữ nguyên
~~~

path có thể được cấp tạm trước khi phát hiện thất bại, nhưng không có số lượng hoặc liên kết sống nào bị sửa.

### 16.5. Tái sử dụng và id cũ

Lặp thêm một từ, xóa hoàn toàn, rồi thêm từ khác có cùng hoặc ít hơn số ký tự. Khi ô rảnh đủ, số ô pool không cần tăng.

Kiểm tra ô tái sử dụng đã reset mọi trường; không còn nhãn, con hoặc terminal cũ. Id cũ nay có thể mang nghĩa tiền tố mới. Bộ debug cũng phải tôn trọng vòng đời, không dùng id ấy làm bằng chứng nội dung cũ còn tồn tại.

### 16.6. Báo cáo size và capacity riêng

STATS mẫu in số ô theo size, không in capacity. Khi tự khảo sát, có thể ghi riêng:

~~~text
nút sống, ô nút pool, capacity nút
cạnh sống, ô cạnh pool, capacity cạnh
reservedElementBytes
bộ nhớ tiến trình đỉnh nếu công cụ hỗ trợ
~~~

Một dòng “đã xóa hết từ” không chứng minh chương trình không giữ vùng lớn.

Các họ dữ liệu lớn nên gồm từ chung tiền tố dài, từ ít chia sẻ tiền tố, một từ rất dài, nhiều nhãn tại cùng cha, nhiều vòng tái sử dụng và nhiều test sau một test lớn.

Với automaton, thêm ca nhiều mẫu là hậu tố của nhau để kiểm tra output kế thừa. Với alphabet byte mở rộng, kiểm tra byte lớn hơn 127 để phát hiện lỗi char có dấu.

## 17. Bất biến để tự kiểm tra trên ca nhỏ

Có thể dùng map<string, frequency> làm chuẩn cho COUNT, PREFIX và tổng bản sao. Phần quản lý pool cần kiểm tra riêng:

~~~text
gốc luôn sống
mỗi cạnh sống có đúng một cha
mỗi nút sống ngoài gốc có đúng một cạnh vào
không có hai cạnh cùng nhãn tại một cha
mọi id sống nằm trong miền pool
không có ô vừa sống vừa thuộc free-list
free-list không có vòng hoặc phần tử lặp
mọi ô pool thuộc đúng một nhóm sống/rảnh
liveEdges = liveNodes - 1
~~~

Với bộ đếm:

~~~text
terminal[v] >= 0
subtree[v] = terminal[v] + tổng subtree các con sống
nút sống ngoài gốc có subtree > 0 sau khi kết thúc thao tác
~~~

Khi ô rảnh, first/next là liên kết rảnh, không phải cạnh con/anh em. Bộ kiểm tra phải biết vòng đời trước khi diễn giải trường.

Một lượt debug có thể đánh dấu các ô tới được từ gốc, rồi duyệt hai free-list để đánh dấu rảnh. Chạy toàn pool sau mọi thao tác lớn có thể tốn nhiều công; dùng cho dữ liệu nhỏ hoặc điểm chẩn đoán.

Đáp án từ điển đúng chưa chứng minh pool không thất lạc ô. Ô thất lạc có thể chưa làm truy vấn sai nhưng gây MLE sau nhiều cập nhật.

## 18. Chẩn đoán lỗi

| Biểu hiện | Nguyên nhân nên xem xét |
|---|---|
| MLE ngay khi khởi tạo | Alphabet nhân MAX_NODE quá lớn hoặc tạo mọi Node từ đầu |
| MLE sau nhiều ADD/DEL | Chỉ xóa logic hoặc free-list bị thất lạc |
| Crash khi vượt một mốc số nút | Tham chiếu vector mất hiệu lực hoặc thiếu dung lượng mảng |
| Từ cũ xuất hiện sau reset | Gốc, sentinel hoặc bộ đếm chưa đặt lại |
| Tra nhầm sau xóa giữa vector | Id bị dịch do erase |
| Xóa từ làm mất từ dài hơn | Cắt theo terminal thay vì subtree |
| Thêm lại đi nhầm nhánh cũ | Ô chưa reset hoặc chưa gỡ liên kết cha cũ |
| Rank/kth sai với cạnh thưa | Duyệt thứ tự chèn thay vì nhãn tăng |
| AC sai sau xóa mẫu | Failure, output hoặc go còn thông tin cũ |
| CSR cuối nhỏ nhưng chuyển đổi MLE | Hai biểu diễn cùng tồn tại ở đỉnh |
| Clear rồi vùng nhớ vẫn cao | Capacity được giữ hoặc runtime còn quản lý vùng |
| Tìm cạnh chậm tại vài nút | Bậc lớn hoặc truy cập phân tán |
| Byte tạo chỉ số âm | Char có dấu hoặc ánh xạ không khớp alphabet |
| Ước lượng thiếu nhiều | Bỏ padding, capacity, vùng động hoặc output kế thừa |

Đổi biểu diễn là thay đổi một phần thuật toán. Sau khi đổi, kiểm tra lại tìm cạnh, thứ tự, vòng đời id và chặn thời gian, không chỉ thay struct rồi giữ mọi giả định cũ.

## 19. Bài tập thực hành

### 19.1. Đề bài

**Bài 1 — Đếm.** Thêm "to", "tea", "ten", "to". Tính D, các tiền tố khác nhau, U và E. Vì sao lần thêm cuối không tăng nút?

**Bài 2 — Ngân sách.** Có U <= 700 001, alphabet 26, hai bộ đếm int64. Giả sử DenseNode 120 byte, SparseNode 24 byte, LinkedEdge 12 byte. Tính mốc hai cách. Cách nào bị loại dưới 64 MiB chỉ từ phần tử?

**Bài 3 — Capacity.** nodes.size() = 100 000, capacity = 131 072, sizeof(Node) = 24. Hiện có 100 nút sống. Tính vùng phần tử dành cho vector. Free-list có tự làm vùng ấy giảm không?

**Bài 4 — Thu hồi.** Thêm a, ab, abc rồi xóa ab, abc, a. Sau mỗi lần ghi các tiền tố còn cần và số nút/cạnh sống.

**Bài 5 — Tham chiếu.** Một hàm lưu int& next = nodes[u].child[c], gọi emplace_back rồi đọc next. Nêu điều kiện gây lỗi và cách sửa bằng id.

**Bài 6 — CSR.** U = 500 001, E = 500 000. offset/to 4 byte, label 1 byte, terminal 8 byte mỗi nút. Tính mốc mảng tách. Vì sao chuyển từ pool cũ có thể dùng nhiều hơn mốc cuối?

**Bài 7 — Failure.** Với mẫu ab và b, tại sao không thu hồi nút b như trie thuần sau khi xóa mẫu b? Cần xét những liên kết nào?

**Bài 8 — Gộp alphabet.** Alphabet có 100 ký tự, mọi mẫu chỉ dùng a, b. Khi đếm chuỗi tránh mẫu, có thể gom 98 ký tự còn lại thành chuyển về gốc không? Trọng số phải là bao nhiêu?

**Bài 9 — Kiểm thử.** Tạo chuỗi thao tác thu hồi cạnh đầu, giữa, cuối rồi thêm nhãn mới để dùng lại ô. Nêu bất biến sống/rảnh cần kiểm tra.

### 19.2. Phần tự đối chiếu

**Bài 1.**

~~~text
D = 2 + 3 + 3 + 2 = 10
tiền tố: t, to, te, tea, ten
U = 6
E = 5
~~~

Thêm trùng chỉ tăng tần suất trên đường, không tạo tiền tố mới.

**Bài 2.**

~~~text
dày:
120 × 700 001 = 84 000 120 byte ≈ 80,11 MiB

pool:
24 × 700 001 + 12 × 700 000
= 25 200 024 byte ≈ 24,03 MiB
~~~

Dày đã vượt 64 MiB. Pool mới là ứng viên cần cộng capacity, input và vùng phụ.

**Bài 3.**

~~~text
131 072 × 24 = 3 145 728 byte = 3 MiB
~~~

Số nút sống không đổi capacity. Free-list cho phép dùng lại, không tự trả vùng vector.

**Bài 4.**

Ban đầu U = 4, E = 3. Xóa ab vẫn giữ mọi nút vì abc còn. Xóa abc cắt abc rồi ab, giữ a: U = 2, E = 1. Xóa a giữ gốc: U = 1, E = 0.

Số ô pool có thể vẫn là đỉnh 4 nút và 3 cạnh.

**Bài 5.**

Nếu emplace_back vượt capacity, vector có thể dời vùng chứa và next trỏ vào vùng cũ. Lưu chỉ số con bằng giá trị int, thêm nút, rồi truy cập lại nodes[u].child[c] để gán.

**Bài 6.**

~~~text
B = 4(U + 1) + 4E + E + 8U
  = 8 500 016 byte
  ≈ 8,11 MiB
~~~

Lúc chuyển còn cần pool cũ, các mảng mới và vùng tạm. Bộ nhớ đỉnh là tổng các vùng cùng sống.

**Bài 7.**

failure của ab trỏ tới b. Ngoài cha, còn xét failure, output, go cache/điền, id mẫu và các bảng theo trạng thái. Tái sử dụng id có thể làm liên kết cũ vẫn nằm trong miền nhưng sai nghĩa.

**Bài 8.**

Có thể gộp với trọng số 98. Gán 1 sẽ đếm một loại thay vì 98 ký tự phân biệt.

**Bài 9.**

Một hướng là tạo a, b, c dưới gốc rồi xóa theo vị trí danh sách thực. Thêm d, e, f để dùng lại. Kiểm tra nhãn duy nhất ở cha, không cạnh sống tới nút rảnh, free-list không vòng, mọi ô thuộc đúng nhóm và E_sống = U_sống − 1.

Đáp án đúng chưa đủ chứng minh không thất lạc ô; cần kiểm tra cả khả năng tái sử dụng.

## 20. Tài liệu đọc thêm

- [CP-Algorithms — Aho–Corasick](https://cp-algorithms.com/string/aho_corasick.html): cạnh trie, fallback và biểu diễn alphabet.
- [cppreference — sizeof](https://en.cppreference.com/cpp/language/sizeof): kích thước đối tượng và padding.
- [cppreference — vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve): capacity và mất hiệu lực tham chiếu.
- [cppreference — vector::erase](https://en.cppreference.com/cpp/container/vector/erase): ảnh hưởng khi xóa giữa vùng chứa.
- [cppreference — vector::clear](https://en.cppreference.com/cpp/container/vector/clear): xóa phần tử nhưng giữ capacity.
- [cppreference — vector::shrink_to_fit](https://en.cppreference.com/cpp/container/vector/shrink_to_fit): giới hạn bảo đảm của yêu cầu thu nhỏ.

Lựa chọn cạnh nên đi từ số nút, alphabet và thao tác thật sự cần. Sau đó tính byte theo capacity và thời điểm sống của dữ liệu, rồi xác định id nào được thu hồi. Một pool đúng phải giữ đồng thời tính đúng của từ điển, tính ổn định của liên kết và khả năng dùng lại vùng đã bỏ.
