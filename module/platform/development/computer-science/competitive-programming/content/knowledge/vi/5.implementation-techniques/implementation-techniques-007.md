# Tổ chức mã nguồn, hằng số, kiểu dữ liệu và hàm tiện ích

Trong lập trình thi đấu, mã nguồn cần thể hiện đúng thuật toán và đủ rõ để bạn kiểm tra, sửa lỗi trong thời gian giới hạn. Khi mọi công việc được dồn vào một hàm dài, bạn dễ quên khởi tạo trạng thái, dùng nhầm biến, làm thay đổi dữ liệu ngoài ý muốn hoặc sửa một phần khiến phần khác sai theo.

Tổ chức mã tốt bắt đầu từ ý nghĩa: **mỗi biến có một vai trò, mỗi hàm có một nhiệm vụ có thể mô tả, mỗi hằng số có căn cứ và mỗi kiểu dữ liệu chứa được miền giá trị cần thiết**. Không cần tạo một khuôn ứng dụng lớn cho một bài thi ngắn. Cần một cấu trúc vừa đủ để nối mô hình, chứng minh, cài đặt và kiểm thử.

Bài học dùng C++17 và một ví dụ tìm đường ngắn nhất trên lưới. Trọng tâm là cách tổ chức lời giải: tách đọc dữ liệu khỏi thuật toán, giới hạn trạng thái theo từng bộ kiểm thử, chọn hằng số và kiểu biểu diễn, rồi xác định giao diện của các hàm tiện ích.

## 1. Tổ chức theo luồng dữ liệu của lời giải

Một chương trình thi đấu thường có luồng:

```text
Đọc đầu vào
     ↓
Tạo biểu diễn dữ liệu đúng mô hình
     ↓
Chạy thuật toán và cập nhật trạng thái
     ↓
Tạo kết quả theo hợp đồng đầu ra
```

Với nhiều bộ dữ liệu độc lập, luồng này được lặp lại. Cấu trúc mã nên cho thấy rõ bước nào thực hiện một lần cho toàn chương trình và bước nào phải thực hiện lại cho mỗi bộ.

Một cách phân chia thường hữu ích:

| Thành phần | Nhiệm vụ |
|---|---|
| `main` | Thiết lập nhập xuất, đọc số bộ nếu đề có và điều phối |
| `solveCase` | Đọc một bộ, tạo dữ liệu cho bộ đó, gọi thuật toán và in kết quả |
| Hàm thuật toán | Thực hiện một nhiệm vụ có đầu vào, đầu ra và điều kiện rõ |
| Kiểu dữ liệu | Biểu diễn một đối tượng có ý nghĩa trong bài |
| Hằng số | Ghi những giá trị cố định cần dùng nhất quán |
| Hàm tiện ích | Thực hiện một thao tác nhỏ có hợp đồng đủ rõ để dùng lại |

Không bắt buộc bài nào cũng có đủ các lớp trên. Nếu lời giải chỉ đọc hai số và in tổng, tách thêm nhiều hàm sẽ không giúp nhiều. Nếu bài có xây đồ thị, tìm đường và dựng phương án, tách theo các bước ấy thường dễ kiểm tra hơn.

Một nguyên tắc thực dụng: khi bạn cần giải thích một đoạn mã bằng một câu có ý nghĩa trong thuật toán, câu đó có thể gợi ý ranh giới hàm. Không chia hàm chỉ vì đã đủ một số dòng tùy ý.

## 2. Đặt tên để giữ đúng ý nghĩa biến

### 2.1. Tên nên phản ánh vai trò

Các tên ngắn quen thuộc như n, m, i, j vẫn phù hợp khi phạm vi nhỏ và ý nghĩa rõ. Tuy nhiên, một hàm dài có nhiều kích thước hoặc nhiều loại tổng nên dùng tên phân biệt được:

```cpp
int rows, columns;
int source, destination;
long long currentSum, bestSum;
```

Nếu cùng có số đỉnh và số truy vấn, dùng một biến `m` cho cả hai ở các đoạn gần nhau làm tăng nguy cơ nhầm. Tên rõ giúp đọc được điều kiện của thuật toán mà không phải lần lại mọi khai báo.

Với các đầu mút, nên thể hiện hoặc ghi ngắn quy ước: đoạn đóng `[left,right]` hay nửa mở `[left,right)`. Tên biến không thay thế được quy ước biên, nhưng giúp bạn dùng quy ước ấy nhất quán.

### 2.2. Một biến nên có một vai trò trong phạm vi đang dùng

Nếu `distance` đang là số bước đến một ô, đừng dùng lại nó để lưu số lượng bộ kiểm thử sau đó trong cùng luồng xử lý. Việc tái dùng bộ nhớ có thể được thiết kế khi cần, nhưng thay đổi ý nghĩa của một biến không nên xảy ra chỉ để giảm số khai báo.

Khi một giá trị có thể thay đổi hợp lệ, tên phải mô tả trạng thái ấy. `remainingBudget` rõ hơn một tên hàm ý ngân sách gốc nếu bạn liên tục trừ khỏi biến.

Nếu cần cả giá trị ban đầu và giá trị thay đổi, giữ chúng riêng để không vô tình làm mất dữ kiện dùng trong chứng minh hoặc đầu ra.

### 2.3. Tránh che khuất biến quan trọng

Một biến cục bộ cùng tên với biến ở phạm vi ngoài có thể làm mã khó đọc: bạn nhìn thấy tên giống nhau nhưng chương trình đang cập nhật đối tượng khác.

Nếu một hàm cần kích thước lưới, có thể truyền rõ hoặc lấy từ lưới theo một bảo đảm đã biết. Không nên vừa có kích thước toàn cục vừa có kích thước cục bộ cùng tên mà không rõ nguồn nào điều khiển vòng lặp.

Mã ngắn không đồng nghĩa với mã dễ sửa. Việc dùng một tên khác vài ký tự thường rẻ hơn thời gian truy tìm một biến bị che khuất.

## 3. Hằng số phải có căn cứ

### 3.1. Dùng constexpr cho giá trị cố định trong chương trình

Trong C++17, có thể khai báo hằng bằng `constexpr` khi giá trị được xác định tại thời điểm biên dịch:

```cpp
constexpr int NOT_REACHED = -1;
```

Đây là một giá trị đánh dấu, không phải khoảng cách hợp lệ. Muốn dùng an toàn, cần biết các khoảng cách thật không âm.

Một bảng hướng cố định cũng có thể là hằng. Ngược lại, số hàng được đọc từ đầu vào là dữ liệu lúc chạy. Có thể giữ nó bằng biến `const` nếu không thay đổi sau khi khởi tạo, nhưng không biến một giá trị đầu vào thành hằng biên dịch bằng cách đặt tên viết hoa.

Cách đặt tên hằng có thể khác nhau giữa các nhóm hoặc cá nhân. Điều quan trọng là dùng nhất quán và phân biệt được giá trị cố định với trạng thái thay đổi.

### 3.2. Không thay mọi con số bằng một tên mới

Các giá trị như 0 để khởi tạo số lượng hoặc 1 để tăng chỉ số thường đã có ý nghĩa trực tiếp. Tạo hằng tên chung như `ZERO` không làm công thức rõ hơn.

Nên đặt tên khi giá trị thể hiện một quy ước hoặc khái niệm: trạng thái chưa đến, bộ bốn hướng, mô-đun mà đề yêu cầu hoặc giới hạn cố định thật sự cần dùng.

Không tự đưa một mô-đun quen thuộc vào bài chỉ vì template có sẵn. Hằng số phải đến từ yêu cầu hoặc thiết kế được chứng minh của bài đang giải.

### 3.3. Giá trị đánh dấu phải nằm ngoài miền hợp lệ

Nếu đáp án có thể âm, dùng −1 để biểu thị “không có” có thể gây mơ hồ. Có thể cần một cờ riêng hoặc cách biểu diễn trạng thái phù hợp.

Trong bài đường đi có trọng số không âm, một giá trị `INF` đôi khi được dùng cho chưa tìm được khoảng cách. Trước khi chọn cần kiểm tra:

- Mọi khoảng cách hợp lệ có nhỏ hơn INF không?
- Chương trình có cộng trọng số vào INF không?
- Tổng của khoảng cách hữu hạn và trọng số có vừa kiểu không?
- Hai trạng thái bằng INF được so sánh hoặc cập nhật ra sao?

Chọn `numeric_limits<long long>::max()/4` có thể tạo khoảng dư cho một số phép tính, nhưng không tự bảo đảm an toàn cho mọi miền trọng số. Vẫn cần cận của bài và điều kiện trước phép cộng.

Nếu chỉ có hai trạng thái đã đến và chưa đến với khoảng cách không âm, đánh dấu −1 có thể đơn giản hơn việc phát minh một số dương rất lớn.

### 3.4. Kích thước tối đa không thay thế kích thước thực

Một mảng cố định `MAX_N` có thể phù hợp khi có lý do dùng vùng lưu sẵn. Tuy nhiên, mọi vòng lặp không tự động cần duyệt đủ `MAX_N`.

Nếu đề có nhiều bộ nhỏ, xóa toàn bộ mảng lớn mỗi bộ có thể tốn công việc khác với dự tính theo tổng dữ liệu. Dùng kích thước thực của bộ và chọn cách khởi tạo theo thiết kế.

Với cấu trúc kích thước động, tạo đúng số phần tử cần có thể làm phạm vi dữ liệu rõ hơn. Dù chọn cách nào, phải chứng minh chỉ số không vượt vùng đã cấp phát.

## 4. Kiểu dữ liệu thể hiện miền giá trị và cấu trúc đối tượng

### 4.1. Chọn kiểu theo vai trò

Ví dụ, n không vượt 200 000 có thể dùng `int` trên môi trường thi có `int` 32 bit. Tổng của n số độ lớn `10⁹` có thể cần `long long`.

Nếu thường xuyên dùng một kiểu số dài, có thể đặt bí danh:

```cpp
using i64 = long long;
```

Bí danh không thay đổi độ rộng hay quy tắc tính biểu thức. Nếu a và b đều là `int`, viết `i64 product = a*b` vẫn có thể tràn ở phép nhân trước khi gán. Cần chuyển kiểu trước phép toán nếu miền tích yêu cầu.

Không cần tạo bí danh cho mọi kiểu. Bí danh hữu ích khi giảm sự lặp hoặc thể hiện một khái niệm thật sự dùng nhiều lần, không phải khi buộc người đọc nhớ thêm hàng chục tên viết tắt.

### 4.2. Dùng struct khi các trường có ý nghĩa riêng

Một tọa độ lưới có thể viết:

```cpp
struct Cell {
    int row;
    int column;
};
```

So với `pair<int,int>`, truy cập `cell.row` và `cell.column` thể hiện vai trò trực tiếp. Pair vẫn thích hợp với một cặp đơn giản, quen thuộc và phạm vi ngắn; không cần thay mọi pair bằng struct.

Khi một bản ghi có nhiều trường như đỉnh, khoảng cách và trạng thái, tên trường giúp tránh đổi nhầm vị trí. Cũng cần tính kích thước thực tế của bản ghi khi lưu số lượng lớn, vì phần đệm cấu trúc có thể làm `sizeof` lớn hơn tổng kích thước các trường.

### 4.3. Tránh macro thay đổi kiểu trên toàn bộ mã

Mẫu như `#define int long long` thay văn bản trên phạm vi rộng, có thể ảnh hưởng chữ ký hàm, overload, kích thước cấu trúc và giao diện thư viện ngoài dự kiến.

Nó cũng che mất câu hỏi cần trả lời: đại lượng nào thật sự cần kiểu rộng? Dùng kiểu rõ cho từng vai trò hoặc một bí danh có phạm vi dễ hiểu giúp phân tích bộ nhớ và biểu thức chính xác hơn.

Macro vẫn có những công dụng riêng, nhưng một hàm hoặc hằng có kiểu thường phù hợp hơn cho các tiện ích số học và cấu hình bài thi đơn giản.

## 5. Thiết kế hàm bằng hợp đồng nhỏ

Trước một hàm quan trọng, cần biết:

```text
Nhận gì?
Đòi hỏi dữ liệu thỏa điều kiện nào?
Trả gì?
Có sửa dữ liệu đầu vào hoặc trạng thái ngoài hàm không?
Chi phí thời gian, bộ nhớ là bao nhiêu?
```

Không nhất thiết viết cả năm dòng thành bình luận trong mọi mã nộp. Bạn phải có câu trả lời để dùng hàm đúng và kiểm tra nó độc lập.

### 5.1. Truyền dữ liệu theo quyền sử dụng

```cpp
long long sum(const std::vector<long long>& values);
void sortInPlace(std::vector<long long>& values);
```

Hàm đầu đọc vector mà không tạo bản sao từ một vector hiện có. Hàm thứ hai nhận quyền sửa dữ liệu và tên cho biết tác dụng đó.

Nhận theo giá trị có thể phù hợp nếu muốn một bản sao độc lập để sửa. Khi đó tính cả thời gian và bộ nhớ sao chép trong thiết kế. Không đổi mọi hàm sang tham chiếu theo thói quen, cũng không truyền một dãy lớn theo giá trị mà không nhận ra bản sao.

Các đối tượng nhỏ như một cặp tọa độ có thể truyền theo giá trị để giao diện đơn giản. Quyết định cần phù hợp kích thước và ý nghĩa dữ liệu.

### 5.2. Giá trị trả về phải mô tả kết quả

Một hàm tìm đường có thể trả số bước hoặc giá trị đánh dấu không tìm thấy. Một hàm kiểm tra có thể trả bool. Tránh kiểu hàm trả một con số nhưng thực chất còn âm thầm sửa nhiều biến toàn cục mà bên gọi phải biết.

Nếu cần trả nhiều thông tin có quan hệ, có thể dùng một struct kết quả hoặc cập nhật qua giao diện rõ. Chọn theo dữ liệu cần dùng, không ép mọi kết quả vào một biến có nhiều nghĩa.

Nếu hàm in trực tiếp, nó gắn chặt với định dạng đầu ra. Đôi khi đó là lựa chọn ngắn gọn hợp lý; khi cần thử nhiều trường hợp hoặc tái sử dụng kết quả, trả giá trị rồi để bên gọi in thường dễ kiểm tra hơn.

### 5.3. Giữ một nhiệm vụ chính trong mỗi hàm

Một hàm vừa đọc số bộ, đọc đồ thị, sắp xếp, tìm đường và in toàn bộ kết quả khó có hợp đồng gọn. Có thể tách những bước có ý nghĩa thuật toán riêng.

Ngược lại, không cần tạo một hàm chỉ để cộng 1 cho biến đếm nếu nó không thể hiện thêm ý nghĩa. Hàm tiện ích cần làm rõ suy luận hoặc giảm một đoạn lặp có nguy cơ sai, không chỉ thay một câu lệnh bằng một tên gọi.

Các hàm có biến phụ thuộc toàn cục cần được xem xét kỹ: chúng chỉ đúng sau một thứ tự gọi ngầm hay có thể gọi với dữ liệu được truyền rõ? Trong mã thi ngắn, trạng thái toàn cục có thể có lý do sử dụng, nhưng hợp đồng và việc khởi tạo không được bị bỏ quên.

## 6. Phạm vi biến và nhiều bộ kiểm thử

### 6.1. Trạng thái cục bộ giúp khởi tạo theo bộ

Nếu mỗi bộ độc lập, tạo dữ liệu và trạng thái trong `solveCase` hoặc hàm thuật toán giúp vòng đời đi cùng một bộ.

```cpp
void solveCase() {
    int n;
    std::cin >> n;
    std::vector<long long> values(n);
    // Đọc và xử lý bộ hiện tại.
}
```

Khi hàm kết thúc, các đối tượng cục bộ được hủy theo quy tắc ngôn ngữ. Cách này giảm nguy cơ một biến đếm hoặc một mảng visited còn giữ trạng thái từ bộ trước.

Điều đó không có nghĩa được bỏ qua mọi khởi tạo. Một biến số cục bộ chưa gán giá trị vẫn không tự thành 0 theo nhu cầu của bài.

### 6.2. Nếu dùng vùng toàn cục, xác định phần phải đặt lại

Một lời giải có thể dùng mảng toàn cục để tránh ngăn xếp lớn hoặc tái sử dụng dung lượng. Khi ấy cần liệt kê rõ:

- Số đỉnh, số cạnh và vùng dữ liệu đang có hiệu lực.
- Các danh sách cần xóa.
- Bộ đếm, trạng thái đã thăm và kết quả cần đặt lại.
- Phần dữ liệu nào được ghi đè đầy đủ nên không cần xóa trước.

Một bộ lớn rồi một bộ nhỏ, tiếp theo lại một bộ lớn có thể làm lộ dữ liệu cũ mà chỉ thử các bộ cùng kích thước chưa thấy.

Không khởi tạo bằng một cách chỉ phù hợp một kiểu rồi áp dụng cho mọi cấu trúc. Ví dụ, gán một giá trị cho từng phần tử bằng `fill` diễn đạt trực tiếp giá trị cần có; thao tác đặt từng byte không tương đương với gán mọi số nguyên thành một số tùy ý.

### 6.3. Kiểm tra đầu vào có thực sự chứa số bộ không

Mẫu `cin >> testCases; while (testCases--) solveCase();` chỉ phù hợp khi đề có số bộ ở đầu. Không đưa nguyên template nhiều bộ vào bài chỉ có một bộ và coi số đầu là số lượng test.

Cấu trúc điều phối là một phần của hợp đồng đầu vào. Tổ chức mã gọn không sửa được việc đọc sai hợp đồng ấy.

## 7. Ví dụ xuyên suốt: tìm đường trên lưới nhiều bộ dữ liệu

### 7.1. Đề bài và ràng buộc

Mỗi bộ dữ liệu là một lưới chữ nhật có h hàng và w cột. Mỗi ô chứa một trong các ký tự:

- `#`: tường, không đi vào được.
- `.`: ô đi được.
- `S`: vị trí xuất phát.
- `T`: vị trí đích.

Có đúng một S và một T, ở hai ô khác nhau. Mỗi bước được đi sang một ô chung cạnh trên, dưới, trái hoặc phải, nằm trong lưới và không phải tường. Không được đi chéo. Mọi bước có cùng chi phí 1.

In số bước ít nhất từ S tới T; nếu không có đường, in −1.

Giới hạn:

```text
1 ≤ số bộ ≤ 100
1 ≤ h,w ≤ 1000
Mỗi bộ có h×w ≥ 2
Tổng số ô qua mọi bộ không vượt 1 000 000
Mỗi hàng có đúng w ký tự và không chứa khoảng trắng.
```

Đầu vào có số bộ ở dòng đầu, rồi với mỗi bộ là h, w và h hàng. Đầu ra có một kết quả cho mỗi bộ.

Ví dụ:

```text
Input
3
3 4
S...
.##.
...T
1 3
S#T
1 2
ST

Output
5
-1
1
```

Trong bộ đầu, cần ít nhất hai bước xuống và ba bước sang phải. Có đường đạt năm bước dọc hàng trên rồi xuống cột cuối, nên đáp án là 5.

### 7.2. Chốt kiểu và các phần của chương trình

| Thành phần | Thiết kế |
|---|---|
| Dữ liệu lưới | `vector<string>`; mỗi hàng là một chuỗi |
| Vị trí | `Cell` có hai chỉ số hàng, cột |
| Hướng di chuyển | Bảng bốn cặp độ lệch cố định |
| Khoảng cách | Mảng hai chiều int, giá trị chưa đến là −1 |
| Thứ tự xử lý | Hàng đợi các ô cho BFS |
| Hàm nhỏ | `insideGrid` kiểm tra một tọa độ nằm trong lưới |
| Hàm thuật toán | `shortestDistance`, chỉ đọc lưới và trả khoảng cách |
| Điều phối từng bộ | `solveCase`, đọc lưới, tìm S và T rồi in kết quả |

Khoảng cách ngắn nhất nếu tồn tại không cần lặp lại ô: nếu đường đi có vòng, bỏ vòng không làm tăng số bước. Vì vậy số bước không vượt `h×w−1`, nhỏ hơn một triệu. Kiểu int 32 bit thông dụng đủ cho khoảng cách và chỉ số của phiên bản này.

Không cần dùng long long cho mọi ô khoảng cách chỉ vì nhiều bài khác cần tổng 64 bit. Chọn theo cận cụ thể, rồi tính bộ nhớ theo kiểu đã chọn.

### 7.3. Hợp đồng hàm thuật toán

```text
shortestDistance(grid, source, target)

Tiền điều kiện:
    Lưới chữ nhật, không rỗng, kích thước và ký tự đúng đề.
    source và target là các ô hợp lệ, không phải tường.

Kết quả:
    Số bước ngắn nhất theo bốn hướng, hoặc −1 nếu không đi được.

Tác dụng phụ:
    Không sửa grid, source hoặc target của bên gọi.

Trạng thái nội bộ:
    Khoảng cách và hàng đợi được tạo mới mỗi lần gọi.
```

Vì đề bảo đảm dữ liệu hợp lệ, chương trình thi không cần xây một hệ thống báo lỗi cho mọi lưới sai định dạng. Tuy nhiên, chính các bảo đảm đó phải đủ để mọi truy cập trong thuật toán có ý nghĩa.

## 8. Cài đặt C++17 hoàn chỉnh

```cpp
#include <array>
#include <iostream>
#include <queue>
#include <string>
#include <utility>
#include <vector>
using namespace std;

using Grid = vector<string>;

struct Cell {
    int row;
    int column;
};

constexpr int NOT_REACHED = -1;
constexpr array<pair<int, int>, 4> DIRECTIONS{{
    {-1, 0},
    {1, 0},
    {0, -1},
    {0, 1}
}};

bool insideGrid(int row, int column, int rows, int columns) {
    return 0 <= row && row < rows &&
           0 <= column && column < columns;
}

int shortestDistance(const Grid& grid, Cell source, Cell target) {
    const int rows = static_cast<int>(grid.size());
    const int columns = static_cast<int>(grid[0].size());

    vector<vector<int>> distance(
        rows, vector<int>(columns, NOT_REACHED));
    queue<Cell> pending;

    distance[source.row][source.column] = 0;
    pending.push(source);

    while (!pending.empty()) {
        Cell current = pending.front();
        pending.pop();

        if (current.row == target.row &&
            current.column == target.column) {
            return distance[current.row][current.column];
        }

        for (const auto& [dRow, dColumn] : DIRECTIONS) {
            int nextRow = current.row + dRow;
            int nextColumn = current.column + dColumn;

            if (!insideGrid(nextRow, nextColumn, rows, columns)) {
                continue;
            }
            if (grid[nextRow][nextColumn] == '#') {
                continue;
            }
            if (distance[nextRow][nextColumn] != NOT_REACHED) {
                continue;
            }

            distance[nextRow][nextColumn] =
                distance[current.row][current.column] + 1;
            pending.push({nextRow, nextColumn});
        }
    }

    return NOT_REACHED;
}

void solveCase() {
    int rows, columns;
    cin >> rows >> columns;

    Grid grid(rows);
    Cell source{-1, -1};
    Cell target{-1, -1};

    for (int row = 0; row < rows; ++row) {
        cin >> grid[row];
        for (int column = 0; column < columns; ++column) {
            if (grid[row][column] == 'S') {
                source = {row, column};
            } else if (grid[row][column] == 'T') {
                target = {row, column};
            }
        }
    }

    cout << shortestDistance(grid, source, target) << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCases;
    if (!(cin >> testCases)) {
        return 0;
    }
    while (testCases--) {
        solveCase();
    }
    return 0;
}
```

Các giá trị ban đầu −1 của source và target được thay bằng tọa độ thật do đầu vào bảo đảm có S và T. Nếu tái dùng hàm đọc cho dữ liệu không có bảo đảm ấy, phải bổ sung kiểm tra trước khi gọi thuật toán, không dùng các tọa độ đánh dấu để truy cập mảng.

## 9. Đối chiếu tổ chức mã với tính đúng đắn

### 9.1. Hàm kiểm tra biên bảo vệ trước truy cập

Chương trình tính tọa độ kế tiếp, gọi `insideGrid`, rồi mới đọc `grid[nextRow][nextColumn]` và mảng khoảng cách.

Nếu đảo thứ tự và truy cập trước khi kiểm tra, điều kiện đúng ở dòng sau không cứu được truy cập đã ra ngoài mảng. Một hàm tiện ích có ích khi vị trí gọi cũng tuân theo hợp đồng của nó.

### 9.2. Trạng thái được đánh dấu khi đưa vào hàng đợi

Khoảng cách của ô mới được gán trước `push`. Vì vậy, một ô đã được phát hiện không được đưa vào lần nữa qua một ô hàng xóm khác.

Queue xử lý theo thứ tự phát hiện. Với mọi bước có chi phí 1, các ô được phát hiện theo các lớp khoảng cách tăng dần. Lần đầu một ô được phát hiện đã cho số bước ngắn nhất tới nó. Đây là cơ sở dùng BFS; nếu bước đi có trọng số khác nhau, không giữ nguyên bảo đảm chỉ vì vẫn có một hàng đợi.

Biến distance vừa lưu kết quả trung gian vừa xác định ô đã phát hiện. Không cần thêm mảng visited riêng trong phiên bản này, vì giá trị chưa đến nằm ngoài miền khoảng cách hợp lệ.

### 9.3. Đọc giá trị trước khi pop

```cpp
Cell current = pending.front();
pending.pop();
```

current là một bản sao nhỏ của ô đầu. Sau khi xóa phần tử khỏi queue, chương trình vẫn dùng được bản sao ấy.

Không giữ một tham chiếu tới phần tử front rồi pop và tiếp tục dùng tham chiếu như thể phần tử còn tồn tại. Đây là chi tiết về vòng đời dữ liệu, không phải về công thức BFS.

### 9.4. Trạng thái từng lần gọi độc lập

distance và pending là biến cục bộ của `shortestDistance`, còn grid, source, target thuộc một lần gọi `solveCase`. Không bộ nào dùng lại khoảng cách hoặc hàng đợi của bộ trước.

DIRECTIONS và NOT_REACHED ở phạm vi ngoài nhưng là hằng, không chứa trạng thái thay đổi cần xóa. Đây là khác biệt giữa chia sẻ một bảng cố định và chia sẻ một mảng đã thăm.

Cấu trúc ấy giúp kiểm tra thứ tự gọi: `solveCase` chỉ cần đọc đúng một bộ rồi gọi hàm, không phải nhớ thêm một hàm reset ở bên ngoài.

### 9.5. Chi phí vẫn phải phân tích cho cả chương trình

Mỗi ô được đưa vào queue nhiều nhất một lần và xét bốn hướng, nên thời gian của một bộ là `O(hw)`, tính cả khởi tạo bảng và đọc lưới. Bộ nhớ là `O(hw)` cho lưới, khoảng cách và hàng đợi trong trường hợp xấu nhất.

Qua nhiều bộ, thời gian theo tổng số ô. Nếu xử lý tuần tự và không giữ lại dữ liệu cũ, bộ nhớ theo dữ liệu phụ thuộc bộ lớn nhất, cộng chi phí môi trường và container.

Tách hàm không tự làm tăng lớp độ phức tạp trong thiết kế này: lưới được truyền qua tham chiếu hằng, không chép toàn bộ lưới ở mỗi lần gọi. Ngược lại, một hàm nhận lưới theo giá trị bên trong vòng xử lý từng ô có thể gây chi phí rất khác; giao diện cần được xem cùng số lần gọi.

## 10. Hàm tiện ích và template cần vừa đủ

### 10.1. Giữ hợp đồng của tiện ích đi cùng cách dùng

Một hàm `ceilDiv(a,b)` cần nói rõ a, b có được âm không và b có thể bằng 0 không. Một hàm lấy mô-đun cần biết mô-đun dương và phép nhân trung gian có vừa kiểu không. Một hàm tìm kiếm cần biết dữ liệu đã có thứ tự nào.

Tên ngắn hoặc dùng nhiều lần không làm các điều kiện đó biến mất. Nếu sao chép tiện ích từ nguồn đã được phép sử dụng, phải hiểu miền áp dụng và kiểm tra nó phù hợp bài đang giải.

Không cần nhét một bộ thư viện số học vào bài BFS trên lưới khi không dùng đến. Mã không liên quan có thể che cảnh báo, gây trùng tên hoặc tạo thêm điều phải kiểm tra khi biên dịch.

### 10.2. Ưu tiên hàm có kiểu thay cho macro biểu thức dễ gây tác dụng phụ

Một macro dạng:

```cpp
#define SQUARE(x) ((x) * (x))
```

vẫn có thể đánh giá đối số nhiều lần. Truyền một biểu thức có tác dụng phụ như tăng biến không tương đương việc tính đối số một lần rồi bình phương.

Một hàm có kiểu giúp quy định cách nhận đối số rõ hơn, nhưng bản thân hàm nhân vẫn phải được phân tích cận để tránh tràn. Đổi macro thành hàm không tự bảo đảm mọi phép toán đúng.

Đối với những tiện ích đơn giản, có thể dùng hàm bình thường hoặc một hàm tổng quát khi thật sự cần nhiều kiểu. Không cần viết template phức tạp chỉ để thay một phép toán dùng một lần.

### 10.3. Template khởi đầu phải khớp môi trường và đề

Một khung đầu có thể chuẩn bị cấu hình nhập xuất, các include cần thiết và vị trí của solveCase. Trước mỗi bài, kiểm tra:

- Có đúng chuẩn ngôn ngữ được chọn không?
- Đề có một bộ, có số bộ hay đọc đến hết tệp?
- Có tên kiểu, macro hoặc hằng không dùng và dễ xung đột không?
- Có cấu hình tệp cục bộ hoặc dòng gỡ lỗi còn sót không?
- Thư viện và tính năng có trong môi trường chấm không?

Các header chuẩn được dùng trong ví dụ giúp nhìn rõ phụ thuộc. Một header gom tất cả là mở rộng của một số môi trường, không phải bảo đảm của mọi trình biên dịch C++17.

## 11. Bình luận, gỡ lỗi và kiểm thử cấu trúc mã

### 11.1. Bình luận điều kiện và lý do

Bình luận có ích khi nhắc một bất biến, quy ước biên hoặc lý do của thứ tự thao tác:

```text
Đánh dấu trước khi đưa vào queue để mỗi ô chỉ được thêm một lần.
```

Bình luận “tăng i” ngay cạnh `++i` thường không thêm thông tin. Một bình luận cũ không còn khớp với mã có thể gây hiểu nhầm hơn việc không có bình luận; khi sửa thuật toán, sửa cả mô tả liên quan.

Nếu đã chọn tên hàm rõ và hợp đồng đơn giản, không cần viết lại toàn bộ mã bằng văn xuôi giữa từng câu lệnh.

### 11.2. Dòng gỡ lỗi phải có phạm vi rõ

Khi truy vết, có thể tạm ghi bộ hiện tại, ô đang xử lý và khoảng cách để đối chiếu với một lưới nhỏ. Tránh in toàn bộ trạng thái ở mọi bước trên ca lớn rồi đo thời gian như thể chương trình không có log.

Trước khi nộp, đầu ra phải đúng yêu cầu. Không dựa vào việc log dùng một luồng khác để mặc định mọi hệ thống đều bỏ qua nó hoặc việc ghi log không tốn tài nguyên. Tắt các phần gỡ lỗi không cần thiết theo cấu hình mã nộp.

### 11.3. Kiểm tra ranh giới giữa các hàm

Với ví dụ lưới, các ca đáng thử là:

- S và T kề nhau: xác nhận cách tính số bước.
- Không có đường: xác nhận giá trị đánh dấu đầu ra.
- Lưới một hàng hoặc một cột: xác nhận hàm kiểm tra biên.
- Nhiều đường cùng độ dài: không yêu cầu một đường cụ thể vì chỉ in khoảng cách.
- Một bộ tìm được đường, bộ sau không có đường: kiểm tra trạng thái độc lập.
- Một bộ lớn rồi bộ nhỏ: kiểm tra kích thước và dữ liệu cũ.

Chỉ dùng dữ liệu đúng hợp đồng: không thử một lưới chỉ có một ô rồi đòi có đồng thời S và T ở hai ô khác nhau.

Khi sai, xác định lỗi ở đâu trong luồng: đọc nhầm lưới, tìm sai tọa độ, chuyển chỉ số sai, kiểm tra biên sai hay xử lý BFS sai. Sự phân chia hàm có ý nghĩa giúp mỗi lần truy vết tập trung vào một hợp đồng nhỏ.

## 12. Bài tập tự đối chiếu

1. Vì sao trạng thái có thể thay đổi như mảng khoảng cách nên được phân biệt với bảng bốn hướng cố định?
2. Nếu khoảng cách hợp lệ có thể âm, dùng −1 cho chưa có kết quả có luôn phù hợp không?
3. Tại sao khai báo bí danh `i64` không tự sửa `i64 product = a*b` khi a, b là int và tích vượt miền int?
4. Khi nào một hàm nhận vector theo giá trị là có mục đích hợp lý?
5. Trong BFS, vì sao đọc front thành một giá trị trước khi pop lại dễ quản lý vòng đời hơn giữ một tham chiếu rồi xóa phần tử?
6. Nếu mã có nhiều bộ nhưng visited là mảng toàn cục, cần bổ sung quyết định gì vào kế hoạch cài đặt?
7. Có cần tạo hàm riêng cho từng câu lệnh cộng hoặc gán không? Tiêu chí nào hữu ích hơn số dòng?
8. Nếu đề đổi để yêu cầu in cả đường đi, phần kết quả và trạng thái của `shortestDistance` còn đủ chưa?

### Gợi ý đối chiếu

1. Khoảng cách thuộc một lần giải và phải được khởi tạo đúng; bảng hướng là hằng dùng chung không mang dữ liệu của bộ trước.
2. Không. Cần một giá trị ngoài miền hợp lệ hoặc biểu diễn có cờ/trạng thái riêng để không nhầm đáp án thật.
3. Kiểu của các toán hạng quyết định phép nhân trước khi gán. Cần chuyển kiểu trước phép toán và kiểm tra cận tích.
4. Khi muốn một bản sao độc lập để sửa mà không ảnh hưởng dữ liệu của bên gọi, và đã tính chi phí bản sao.
5. Bản sao nhỏ vẫn tồn tại sau pop; tham chiếu tới phần tử bị xóa không còn hợp lệ để dùng như trước.
6. Xác định phần phải đặt lại, khi nào đặt lại và chi phí theo từng bộ; không chỉ dựa vào khởi tạo một lần đầu chương trình.
7. Không. Ranh giới hàm nên thể hiện một nhiệm vụ hoặc thao tác có hợp đồng rõ và giúp kiểm tra, giảm lặp có ý nghĩa.
8. Chưa. Cần thiết kế lưu thông tin cha hoặc cách dựng lại đường, thay kết quả trả về và tính lại bộ nhớ, đầu ra cùng các điều kiện hợp lệ.

Trước khi cài đặt, hãy phác luồng dữ liệu, đặt tên cho các vai trò và viết hợp đồng của những hàm quyết định. Sau đó chọn hằng số, kiểu và phạm vi biến từ chính mô hình ấy. Cấu trúc mã sẽ giúp bảo toàn lập luận của lời giải và thu hẹp nguyên nhân khi chương trình bị chấm sai hoặc vượt tài nguyên.