# Chẩn đoán Compilation Error và khác biệt cấu hình biên dịch

Compilation Error cho biết hệ thống chưa tạo được chương trình theo cơ chế chuẩn bị của lần nộp. Bạn cần đọc thông báo và xác định lỗi ở mã, lựa chọn ngôn ngữ, thư viện hay quá trình liên kết trước khi kiểm tra đáp án của thuật toán.

Một cách sửa hiệu quả là **giữ đúng phiên bản mã, tái hiện cấu hình có liên quan, xử lý nguyên nhân đầu tiên rồi biên dịch lại**. Đổi ngẫu nhiên chuẩn ngôn ngữ, thêm nhiều header hoặc sửa công thức theo phỏng đoán thường làm mất dấu lỗi thật.

Bài học tập trung vào C++17 và ví dụ lệnh g++. Các câu thông báo được nêu dưới dạng minh họa nhóm lỗi, không phải log đã chạy trên một phiên bản compiler cụ thể. Tên verdict, dòng thông báo và cách phân loại có thể khác giữa các hệ thống; luôn đọc chi tiết của lần nộp đang xem.

## 1. Biên dịch thất bại khác với chạy sai

### 1.1. Xác định chương trình đã đi đến đâu

| Trạng thái quan sát | Câu hỏi đầu tiên |
|---|---|
| Compiler báo lỗi và không tạo được chương trình | Mã và cấu hình chuẩn bị có hợp lệ không? |
| Đã tạo được chương trình nhưng gặp lỗi khi chạy | Dữ liệu, chỉ số, bộ nhớ và phép toán có hợp lệ trong lần chạy không? |
| Chạy xong nhưng bị Wrong Answer | Thuật toán, cài đặt và đầu ra có đúng hợp đồng không? |
| Chương trình cục bộ vẫn chạy sau một lần biên dịch lỗi | Có đang chạy tệp thực thi cũ không? |

Nếu lỗi là thiếu một khai báo hàm, thử thêm các ca đầu vào không làm compiler hiểu được tên đó. Nếu mã đã biên dịch nhưng tổng bị tràn ở dữ liệu lớn, sửa dấu chấm phẩy không giải quyết nguyên nhân số học.

Tách giai đoạn giúp chọn đúng loại bằng chứng: thông báo compiler cho lỗi chuẩn bị; đầu vào tái hiện, trạng thái và kết quả cho lỗi chạy.

### 1.2. Chữ “compilation” trên giao diện có thể bao trùm nhiều bước

Với C++, quá trình tạo chương trình có thể gồm tiền xử lý, biên dịch, hợp dịch và liên kết. Tùy chọn dừng sớm như `-c` tạo tệp đối tượng mà chưa liên kết thành chương trình thực thi; kiểm tra cú pháp riêng cũng chưa kiểm tra bước liên kết. [Nguồn: GCC — Overall Options](https://gcc.gnu.org/onlinedocs/gcc/Overall-Options.html).

Một hệ thống có thể gom lỗi của các bước này vào cùng nhóm Compilation Error. Vì vậy, cần phân biệt:

- Không tìm thấy header khi xử lý include.
- Không phân tích được cú pháp hoặc kiểu.
- Không tìm được định nghĩa hàm lúc liên kết.
- Không chuẩn bị được tệp theo giao diện mà bài yêu cầu.

Không xem mọi thông báo trong nhóm ấy đều là “cú pháp sai”.

## 2. Giữ đúng tệp và cấu hình trước khi đọc lỗi

### 2.1. Phiên bản mã là một phần của bằng chứng

Trước khi sửa, xác nhận:

1. Kết quả đang xem thuộc lần nộp nào?
2. Tệp được nộp có đúng nội dung đã lưu không?
3. Lựa chọn ngôn ngữ có đúng C++ và đúng mức chuẩn dự định không?
4. Bạn có vô tình gửi một tệp Python, một bản nháp hoặc phần ghi chú kèm code không?
5. Bài cần chương trình đầy đủ hay chỉ một hàm hoặc lớp theo giao diện cho sẵn?

Một đoạn mã có `main` không tự phù hợp với bài chỉ yêu cầu triển khai một hàm. Ngược lại, chỉ nộp một hàm không tạo được chương trình độc lập nếu hệ thống cần một chương trình có điểm vào theo quy định.

Không sửa một tệp đang mở rồi nộp lại tệp khác cùng tên ở thư mục khác. Khi có nhiều bản, dùng cách nhận diện phiên bản đủ rõ cho chính quá trình luyện tập.

### 2.2. Ghi cấu hình có liên quan

Thông tin tối thiểu:

```text
Compiler và phiên bản:
Chuẩn hoặc chế độ ngôn ngữ:
Lệnh biên dịch thực tế:
Tệp nguồn:
Thông báo lỗi đầy đủ hoặc phần đầu đủ ngữ cảnh:
Cấu hình của hệ thống chấm đã xác nhận:
Khác biệt đã biết giữa hai môi trường:
```

Tên C++17 mô tả mức chuẩn ngôn ngữ; tên và phiên bản g++ mô tả công cụ. Một compiler có thể có nhiều chế độ, còn hai compiler cùng hỗ trợ một chuẩn có thể khác về thư viện và thông báo chẩn đoán.

Không điền cấu hình phỏng đoán như thể đã được xác nhận. Nếu hệ thống không công bố toàn bộ, ghi rõ phần chưa biết và tiếp tục kiểm tra những lớp có bằng chứng.

## 3. Đọc thông báo theo cấu trúc, không đọc như một bức tường chữ

### 3.1. Tìm lỗi đầu tiên có ý nghĩa

Một thông báo thường có các phần:

```text
Tệp : dòng : cột : mức chẩn đoán : nội dung
Dòng mã liên quan
Vị trí hoặc phần biểu thức được đánh dấu
Các ghi chú về khai báo, ứng viên hoặc quá trình gọi
```

Hình thức cụ thể phụ thuộc compiler. Các từ như `error`, `warning`, `note` thể hiện vai trò khác nhau; một note không tự là một lỗi mới.

Bắt đầu từ lỗi xuất hiện sớm có khả năng là nguyên nhân. Nếu thiếu dấu ngoặc hoặc dấu chấm phẩy, compiler có thể hiểu sai các dòng sau rồi tạo hàng loạt thông báo theo. Sửa đúng điểm đầu, biên dịch lại và đọc tập thông báo mới trước khi sửa tất cả cùng lúc.

“Lỗi đầu tiên” là một hướng ưu tiên, không phải định luật rằng dòng báo đầu luôn chính xác là dòng bạn đã gõ sai. Một lỗi ở cấu trúc phía trước có thể chỉ được nhận ra khi compiler gặp token phía sau.

### 3.2. Xem cả vài dòng trước vị trí được báo

Ví dụ:

```cpp
struct Item {
    int value;
}  // Thiếu dấu chấm phẩy kết thúc khai báo struct.

int main() {
    return 0;
}
```

Thông báo có thể xuất hiện ở vùng sau dấu đóng ngoặc. Nếu chỉ sửa dòng `int main`, bạn đang sửa nơi compiler mất khả năng tiếp tục, không phải nguyên nhân cấu trúc bị thiếu.

Các điểm tương tự cần xem gồm chuỗi chưa đóng dấu nháy, bình luận chưa kết thúc, ngoặc tròn hoặc ngoặc nhọn không cân bằng.

### 3.3. Với lỗi template hoặc overload, đọc phần gắn với mã của mình

Một lời gọi sai kiểu vào hàm thư viện có thể tạo chuỗi thông báo dài trong các tệp header. Hãy tìm dòng gọi từ mã của bạn và các ghi chú về kiểu được truyền.

Ví dụ:

```cpp
int n = 5;
long long best = 10;
auto result = std::max(n, best);
```

Lời gọi mẫu hai đối số thông thường cần suy ra một kiểu phù hợp cho cả hai toán hạng. Hai kiểu khác nhau có thể làm quá trình suy kiểu thất bại. Nếu mô hình thật sự cần so sánh bằng long long, chuyển toán hạng nhỏ sang kiểu đó trước khi gọi:

```cpp
auto result = std::max(static_cast<long long>(n), best);
```

Không chọn ép kiểu chỉ để làm mất thông báo. Xác nhận phép chuyển giữ đúng giá trị và kết quả cần có. Ép một tổng lớn xuống int có thể biên dịch được nhưng làm mất tính đúng.

## 4. Nhóm lỗi cú pháp, tên và phạm vi

### 4.1. Thiếu dấu hoặc sai cấu trúc

Các nguyên nhân thường gặp:

- Thiếu `;` sau một câu lệnh hoặc khai báo cần nó.
- Thiếu `;` sau định nghĩa struct hoặc class.
- Thiếu hoặc thừa một dấu ngoặc.
- Viết điều kiện, danh sách tham số hoặc biểu thức không đúng cú pháp.
- Dán cả dấu markdown như ba dấu backtick vào tệp nguồn.
- Dùng dấu nháy kiểu văn bản thay cho ký tự cú pháp của ngôn ngữ.

Với một đoạn dài vừa thay đổi, có thể dùng định dạng và thụt lề để nhìn lại khối. Không thêm ngoặc cho đến khi “số lượng bằng nhau” mà không hiểu khối nào phải chứa câu lệnh nào.

Một chương trình có số ngoặc cân bằng vẫn có thể chia khối sai và giải sai bài. Sửa cú pháp phải bảo toàn cấu trúc thuật toán dự định.

### 4.2. Tên chưa được khai báo

Nếu gặp thông báo theo nghĩa “tên không tồn tại ở phạm vi này”, kiểm tra:

- Viết sai chính tả hoặc khác chữ hoa, chữ thường.
- Biến được khai báo trong một khối rồi dùng ngoài khối.
- Hàm được gọi trước khi có khai báo phù hợp.
- Thiếu namespace hoặc thiếu header khai báo tên thư viện.
- Một macro hoặc khai báo khác làm thay đổi cách tên được hiểu.

Ví dụ:

```cpp
if (condition) {
    long long answer = 0;
}
// answer không thuộc phạm vi ở đây.
```

Không chuyển mọi biến thành toàn cục chỉ để tên dễ nhìn thấy. Hãy đặt biến ở phạm vi thực sự cần, khởi tạo theo nhánh và chứng minh rằng trước lúc dùng nó đã có giá trị hợp lệ.

### 4.3. Header và namespace là hai yêu cầu khác nhau

Để dùng vector theo giao diện chuẩn:

```cpp
#include <vector>

std::vector<int> values;
```

Có `using namespace std;` không tự include thư viện. Có `<vector>` cũng không tự cho phép dùng mọi tên chuẩn không có tiền tố ở mọi phạm vi.

Nếu dùng sort, include `<algorithm>`; nếu dùng accumulate, include `<numeric>`. Đừng dựa vào việc một header khác tình cờ kéo theo khai báo cần dùng ở một phiên bản thư viện.

Một header gom tất cả của một bộ công cụ có thể có trên máy này và thiếu trên máy khác. Nếu chọn dùng nó, phải biết phụ thuộc ấy. Với lời giải dùng ít thành phần, các header chuẩn trực tiếp làm cấu hình cần thiết rõ hơn.

## 5. Nhóm lỗi kiểu và giao diện hàm

### 5.1. Chữ ký hàm là một hợp đồng

Khai báo và lời gọi phải thống nhất về tên, số tham số, kiểu và cách nhận dữ liệu.

```cpp
long long sumValues(const std::vector<long long>& values);
```

Một `vector<int>` không tự trở thành `vector<long long>` chỉ vì các phần tử int riêng lẻ có thể chuyển sang long long. Đây là hai kiểu container khác nhau.

Nếu đang dùng vector<int> cho từng giá trị và chỉ cần tổng rộng, có thể thiết kế hàm nhận đúng kiểu đó và cộng bằng long long. Nếu miền phần tử vượt int, cần đổi biểu diễn đầu vào. Quyết định phải đến từ ràng buộc, không chỉ từ chữ ký tiện dùng.

### 5.2. Tham chiếu hằng và hàm sửa dữ liệu

Nếu hàm nhận:

```cpp
void process(const std::vector<int>& values);
```

thì cố sửa phần tử hoặc sắp xếp chính vector ấy không phù hợp quyền đọc mà giao diện đã nêu.

Có ba hướng khác nhau:

- Hàm phải sửa dữ liệu gốc: nhận tham chiếu không hằng và nêu rõ tác dụng.
- Hàm chỉ cần đọc: giữ const và bỏ thao tác sửa không thuộc nhiệm vụ.
- Hàm cần một bản sao độc lập để biến đổi: nhận hoặc tạo bản sao có chủ đích, tính cả thời gian và bộ nhớ.

Không bỏ const ở mọi nơi chỉ để compiler dừng báo lỗi. Lỗi có thể đang chỉ ra giao diện và thuật toán không thống nhất.

### 5.3. Giá trị trả về và điểm vào chương trình

Nếu một hàm cần trả kết quả, các đường xử lý liên quan phải đáp ứng giao diện ấy. Việc thiếu return có thể được cảnh báo hoặc gây vấn đề theo quy tắc của hàm và cấu hình. Không tự biến mọi cảnh báo thành điều vô hại.

Với chương trình C++ độc lập theo mô hình thông thường, dùng một `main` có chữ ký hợp lệ. Nếu bài có hàm do hệ thống gọi, phải theo đúng giao diện được cung cấp, không tự thêm hay đổi chữ ký để hợp thói quen.

Một macro thay toàn bộ từ khóa kiểu có thể vô tình sửa cả chữ ký hàm. Kiểu rõ cho từng vai trò giúp tránh những thay đổi rộng khó nhận ra.

## 6. Phân biệt lỗi liên kết với chưa có khai báo

### 6.1. Biết hàm có tồn tại không có nghĩa đã có phần thực hiện

Đoạn sau có khai báo để compiler hiểu lời gọi:

```cpp
long long calculate(int n);

int main() {
    return static_cast<int>(calculate(3));
}
```

Nhưng nếu chương trình không có định nghĩa phù hợp cho calculate và không liên kết với nơi cung cấp nó, quá trình tạo chương trình có thể thất bại ở bước liên kết. Nhóm thông báo có thể mang nghĩa `undefined reference` hoặc một cách diễn đạt tương ứng.

Thêm lại cùng một khai báo không cung cấp thân hàm. Cần viết định nghĩa đúng hoặc sửa cách đưa các phần nguồn vào quá trình tạo chương trình, theo cơ chế hệ thống cho phép.

Nếu khai báo nhận long long nhưng bạn chỉ định nghĩa một overload nhận int ở nơi khác, phải đối chiếu chữ ký thực sự được gọi. Các tên trông giống nhau chưa bảo đảm là cùng một hàm.

### 6.2. Quá nhiều định nghĩa cũng có thể thất bại

Dán hai chương trình đầy đủ vào một tệp có thể tạo hai main hoặc hai định nghĩa trùng. Tách hàm thành nhiều đoạn nhưng giữ nguyên bản cũ cũng có thể gây lỗi tương tự.

Nếu bài chỉ nhận một tệp nguồn, lời giải không thể phụ thuộc vào một tệp tiện ích cá nhân chưa được nộp. Nếu cơ chế cho nhiều tệp, kiểm tra cách chúng được ghép và biên dịch.

Không thêm một main bất kỳ khi gặp lỗi thiếu điểm vào mà chưa đọc loại bài. Có thể bạn đã chọn sai chế độ nộp hoặc gửi phần giao diện chưa đúng yêu cầu.

## 7. Khác biệt cấu hình biên dịch

### 7.1. Chuẩn ngôn ngữ và chế độ mở rộng

GCC có các lựa chọn như `-std=c++17` để chọn mức chuẩn và các chế độ `gnu++...` gắn với chuẩn cơ sở cùng phần mở rộng GNU. Không dựa vào chuẩn mặc định vì mặc định có thể khác theo phiên bản và cấu hình công cụ. [Nguồn: GCC — Language Standards](https://gcc.gnu.org/onlinedocs/gcc/Standards.html).

Cần đọc đầy đủ lựa chọn trên hệ thống chấm. Một nhãn có năm chuẩn không mô tả toàn bộ compiler, thư viện hoặc tùy chọn, nhưng nó là một dữ kiện quan trọng.

Ví dụ, structured bindings là một tính năng C++17:

```cpp
std::pair<int, int> position{2, 5};
auto [row, column] = position;
```

Nếu phải nhắm một mức cũ không có tính năng ấy, có thể viết bằng các trường first và second. Không chỉ đổi nhãn ngôn ngữ khi hệ thống không cung cấp lựa chọn tương ứng.

### 7.2. Mảng kích thước lúc chạy có thể được chấp nhận như phần mở rộng

```cpp
int n;
std::cin >> n;
int values[n];
```

Đây không phải một mảng có kích thước hằng theo C++17 chuẩn. GCC mô tả việc chấp nhận mảng độ dài biến đổi trong C++ là một phần mở rộng. [Nguồn: GCC — Arrays of Variable Length](https://gcc.gnu.org/onlinedocs/gcc/Variable-Length.html).

Vì vậy, “máy tôi biên dịch được” chưa chứng minh mã thuộc phần chuẩn cần dùng. Một lựa chọn phù hợp khi n chỉ biết lúc chạy thường là:

```cpp
std::vector<int> values(n);
```

Thay bằng vector còn thay vị trí và cách quản lý vùng phần tử. Vẫn phải kiểm tra kích thước, kiểu và bộ nhớ; một cấu trúc động quá lớn không trở thành khả thi chỉ vì nó dùng giao diện chuẩn.

### 7.3. Cảnh báo có thể trở thành lỗi

Trong GCC, `-Wall` bật một nhóm cảnh báo, không phải tất cả cảnh báo có thể có. `-Werror` có thể nâng cảnh báo thành lỗi; các tùy chọn pedantic có vai trò chẩn đoán các trường hợp liên quan tới mức chuẩn và phần mở rộng. [Nguồn: GCC — Warning Options](https://gcc.gnu.org/onlinedocs/gcc/Warning-Options.html).

Nếu bản cục bộ chỉ cảnh báo nhưng cấu hình đích từ chối, kiểm tra tùy chọn thật. Không mặc định mọi hệ thống bật Werror, cũng không mặc định cảnh báo luôn được bỏ qua.

Sửa nguyên nhân khi nó thể hiện điều kiện chưa an toàn, kiểu không phù hợp hoặc mã không tương thích. Không tắt tất cả cảnh báo chỉ để mất thông báo mà chưa hiểu chương trình.

### 7.4. Compiler và thư viện cùng ảnh hưởng khả dụng

Một tính năng ngôn ngữ được compiler nhận cú pháp chưa có nghĩa mọi tiện ích thư viện bạn muốn dùng đều được cung cấp bởi bộ thư viện đang liên kết.

Nếu thông báo nói một tên trong std không có, hãy kiểm tra theo thứ tự: đúng header chưa, đúng tên và namespace chưa, đúng mức chuẩn chưa, compiler và thư viện có hỗ trợ thành phần ấy không?

Đừng quy mọi tên bị thiếu cho “phiên bản quá cũ” ngay từ đầu. Viết sai tên một ký tự hoặc thiếu header là nguyên nhân đơn giản hơn cần loại trước.

### 7.5. Chọn nhầm C thay cho C++

Một tệp chứa vector, namespace hoặc cú pháp C++ không thể được coi như cùng ngôn ngữ với một chương trình C chỉ vì hai bên có cấu trúc main và dấu ngoặc tương tự.

Nếu có nhiều lựa chọn nộp, kiểm tra đúng nhãn. Với công cụ cục bộ, dùng driver C++ phù hợp và lưu lệnh thật. Không thêm nhiều tùy chọn liên kết thử ngẫu nhiên trước khi biết công cụ đã hiểu tệp là ngôn ngữ nào.

## 8. Ví dụ thực hành: chọn k số nhỏ nhất và tính tổng

### 8.1. Hợp đồng bài minh họa

Cho n số nguyên và số k. Chọn đúng k vị trí sao cho tổng các giá trị được chọn nhỏ nhất. Chỉ cần in tổng, không cần in các vị trí.

```text
1 ≤ k ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, k rồi n số. Đầu ra là một số nguyên.

Ca tự kiểm tra:

```text
Input
5 3
8 -2 4 -2 9

Output
0
```

Ba giá trị nhỏ nhất là −2, −2 và 4. Chúng thuộc ba vị trí khác nhau nên hai giá trị trùng đều được dùng. Sắp xếp không làm mất yêu cầu vị trí gốc vì đầu ra chỉ hỏi tổng của một tập k vị trí, không hỏi đoạn liên tiếp.

### 8.2. Phân chia các lỗi có thể gặp

Nếu viết lời giải với sort và vector, có thể chẩn đoán:

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| Không nhận tên vector | Header, namespace, ngôn ngữ được chọn |
| Không nhận tên sort | Header algorithm, namespace và lời gọi |
| Không gọi được hàm do kiểu tham số | So chữ ký với kiểu dữ liệu thật |
| Có khai báo hàm nhưng không tìm thấy định nghĩa khi tạo chương trình | Thân hàm, chữ ký và phần nguồn được đưa vào |
| Mảng độ dài n chỉ chạy trên một cấu hình | Phụ thuộc mở rộng và cách chọn chế độ |
| Mã tạo được nhưng tổng lớn sai | Đây là bước kiểm tra số học sau biên dịch, không phải CE |

Không cần cố tạo mọi lỗi cùng lúc. Mỗi lần thử nên thay một yếu tố có mục đích để hiểu quan hệ giữa thông báo và nguyên nhân.

### 8.3. Cài đặt C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

long long sumSmallestInPlace(vector<long long>& values, int k) {
    // Hàm thay đổi thứ tự values bằng cách sắp xếp.
    sort(values.begin(), values.end());

    long long total = 0;
    for (int i = 0; i < k; ++i) {
        total += values[i];
    }
    return total;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;

    vector<long long> values(n);
    for (long long& value : values) {
        cin >> value;
    }

    cout << sumSmallestInPlace(values, k) << '\n';
    return 0;
}
```

Các lựa chọn có cơ sở:

- Header chuẩn trực tiếp cho từng thành phần.
- Hàm được định nghĩa trước nơi gọi, không có phần định nghĩa bỏ quên ở tệp khác.
- Nhận tham chiếu không hằng vì hàm sắp xếp dữ liệu gốc.
- Tên InPlace nhắc tác dụng thay đổi thứ tự.
- Tổng có độ lớn không vượt `2 × 10¹⁴`, nên dùng long long phù hợp trên môi trường thi thông dụng.
- Không dùng cú pháp chỉ để làm chương trình phụ thuộc một chuẩn mới hơn nhu cầu.

Sau khi sắp xếp, k phần tử đầu có tổng nhỏ nhất: nếu một cách chọn chứa phần tử ở sau mà bỏ một phần tử nhỏ hơn ở trước, thay thế không làm tổng tăng. Lặp lại phép thay cho một lựa chọn gồm k phần tử đầu. Thuật toán cần `O(n log n)` thời gian, `O(n)` bộ nhớ tổng cho dãy, cùng phần phụ của sắp xếp.

Đây là cài đặt hướng dẫn và đáp án tự tính. Bài học không tuyên bố đã biên dịch, chạy benchmark hoặc nộp nó lên hệ thống chấm.

## 9. Quy trình tái hiện lỗi ở máy cục bộ

### 9.1. Dùng lệnh rõ thay cho nút Run chưa biết cấu hình

Ví dụ lệnh cho một công cụ g++ có sẵn:

```text
g++ --version
g++ -std=c++17 -O2 -Wall -Wextra main.cpp -o main
```

Đây là các lệnh minh họa riêng, không phải một cam kết công cụ đã được cài. Ghi đường dẫn hoặc cơ chế chọn compiler nếu máy có nhiều bản.

Khi muốn phát hiện một số phụ thuộc ngoài chuẩn, có thể thực hiện một lượt kiểm tra cục bộ nghiêm ngặt hơn, chẳng hạn dùng pedantic phù hợp với công cụ. Ghi rõ đó là cấu hình bổ sung, không giả vờ nó giống hoàn toàn cấu hình hệ thống chấm.

Không thay đổi nhiều yếu tố cùng lúc rồi kết luận không rõ cái nào giải quyết lỗi. Trước hết tái hiện cấu hình liên quan, sau đó thử một thay đổi có lý do.

### 9.2. Xác nhận biên dịch thành công trước khi chạy

Nếu một tệp thực thi cũ còn tồn tại sau khi biên dịch bản mới thất bại, chạy tên tệp ấy có thể vẫn cho kết quả đúng mẫu của bản cũ. Điều đó không chứng minh mã mới đã được tạo.

Đọc trạng thái kết thúc của lệnh biên dịch và log. Chỉ chuyển sang chạy bản vừa tạo sau khi xác nhận bước trước thành công. Công cụ tự động nên có điều kiện phụ thuộc này, không cứ chạy tiếp bất kể kết quả.

Giữ tên tệp hoặc dấu nhận diện phiên bản đủ rõ trong công việc cục bộ. Không thêm dấu nhận diện ấy vào stdout của lời giải khi đề không yêu cầu.

### 9.3. Thu gọn mã nhưng giữ cấu hình gây lỗi

Nếu thông báo quá dài, tạo một bản tái hiện nhỏ trong quy trình luyện tập:

1. Giữ include, khai báo và lời gọi liên quan.
2. Bỏ từng phần không cần thiết.
3. Biên dịch lại với cấu hình đang gây lỗi.
4. Chỉ giữ thay đổi nếu lỗi cần điều tra vẫn còn.

Không gọi một đoạn chỉ thiếu main là “tái hiện cùng lỗi” nếu lỗi gốc nằm ở suy kiểu một hàm và giờ bạn chỉ còn lỗi liên kết thiếu điểm vào. Phải xác nhận đúng loại thông báo còn tồn tại.

Khi nhờ giải thích, cung cấp đoạn đủ tái hiện, compiler, chế độ và thông báo đầu đủ ngữ cảnh. Chỉ gửi câu “không compile” khiến người đọc không biết đang kiểm tra điều kiện nào.

## 10. Sau khi hết Compilation Error cần làm gì?

Biên dịch được chỉ kết thúc một giai đoạn. Với ví dụ chọn k số, tiếp tục kiểm tra các ca độc lập:

- k = 1: chọn giá trị nhỏ nhất.
- k = n: tổng toàn dãy.
- Mọi giá trị bằng nhau: giữ đủ k lần xuất hiện.
- Các giá trị âm: không khởi tạo hoặc giới hạn kết quả theo 0.
- Tổng có độ lớn vượt 32 bit: xác nhận kiểu cộng và lưu.
- Đầu vào chưa sắp xếp: xác nhận bước sắp xếp thực sự được gọi.

Có thể đối chiếu bằng liệt kê mọi tập k vị trí khi n nhỏ. Không dùng lời giải vét cạn ở n tối đa để kiểm tra tốc độ của bản sắp xếp.

Nếu bản sửa kiểu hoặc giao diện làm thay đổi sao chép, thứ tự dữ liệu hay phạm vi biến, kiểm tra lại các phần bị ảnh hưởng. “Đã hết lỗi biên dịch” không đồng nghĩa mọi thay đổi đều bảo toàn thuật toán.

Nếu compiler phát hiện rất ít cảnh báo, cũng chưa thể kết luận không có lỗi chạy. Truy cập ngoài mảng, tràn số và điều kiện biên có thể cần phân tích cận, dữ liệu kiểm thử hoặc công cụ kiểm tra cục bộ phù hợp.

## 11. Nhật ký chẩn đoán ngắn

Một bản ghi giúp lần sửa có thể được đánh giá:

```text
Bài, lần nộp và phiên bản mã:
Ngôn ngữ được chọn trên hệ thống:
Compiler và lệnh cục bộ:
Thông báo đầu có ý nghĩa:
Phân loại: cú pháp / tên / kiểu / liên kết / môi trường
Nguyên nhân đã xác nhận:
Thay đổi duy nhất hoặc nhóm thay đổi có liên quan:
Kết quả biên dịch lại:
Ca chạy cần xác nhận sau khi biên dịch thành công:
Verdict thực tế của bản mới nếu đã nộp:
```

Ví dụ nguyên nhân rõ: “Hàm nhận vector<long long> nhưng dữ liệu thật là vector<int>; sửa biểu diễn theo cận đầu vào và giữ tổng long long”. Kết luận “đổi sang C++ mới nhất là hết” chưa cho biết lỗi gì đã được sửa hoặc lựa chọn mới có trên hệ thống hay không.

Không ghi Accepted chỉ vì compiler không còn báo lỗi. Ghi đúng mức: đã biên dịch, đã chạy ca nào, đã đối chiếu gì và verdict thật nếu có.

## 12. Bài tập tự đối chiếu

1. Vì sao một dấu chấm phẩy thiếu sau struct có thể làm compiler báo lỗi ở dòng sau?
2. Có using namespace std nhưng thiếu header vector thì tên vector có được bảo đảm đã khai báo không?
3. Khai báo một hàm rồi gọi nó có đủ để tạo chương trình nếu không có định nghĩa được liên kết không?
4. Khi std::max không suy được kiểu từ int và long long, vì sao cần xem miền giá trị trước khi ép kiểu?
5. Một mảng `int a[n]` với n đọc lúc chạy được compiler cục bộ nhận. Có thể kết luận nó thuộc C++17 chuẩn không?
6. Nếu dùng -Werror, một cảnh báo có thể ảnh hưởng kết quả tạo chương trình thế nào?
7. Sau khi biên dịch thất bại mà một tệp main cũ vẫn chạy, kết quả ấy xác nhận được gì về mã mới?
8. Nếu chương trình đã biên dịch nhưng in nhầm số test, cần điều tra lớp nào tiếp theo?

### Gợi ý đối chiếu

1. Compiler chỉ nhận ra cấu trúc khai báo không thể tiếp tục khi gặp token tiếp theo; vị trí báo không luôn là vị trí gốc thiếu ký tự.
2. Không. Namespace và khai báo từ header là hai yêu cầu khác nhau.
3. Không. Lời gọi cần một định nghĩa phù hợp trong chương trình cuối theo cơ chế bài.
4. Ép về kiểu quá nhỏ có thể làm mất giá trị dù lời gọi biên dịch được. Chọn kiểu so sánh phù hợp cả hai miền.
5. Không. GCC có thể nhận nó như phần mở rộng; cần xét mức chuẩn và chế độ chẩn đoán.
6. Tùy cảnh báo và cấu hình áp dụng, nó có thể được nâng thành lỗi khiến quá trình thất bại.
7. Không xác nhận mã mới đã tạo được chương trình hoặc chạy đúng. Cần xác nhận biên dịch thành công và chạy đúng tệp vừa tạo.
8. Kiểm tra hợp đồng đầu vào, trạng thái và đầu ra khi chạy; không coi mọi lỗi tiếp theo là lỗi compiler.

Khi gặp Compilation Error, hãy cố định bằng chứng rồi sửa nguyên nhân ở đúng giai đoạn. Một thông báo được giải thích bằng cấu trúc mã và cấu hình thật sẽ giúp bạn tạo được chương trình có thể kiểm tra tiếp về thuật toán, kết quả và tài nguyên.