# Mã hóa cấu hình và ghi nhớ trạng thái đã xử lý

Trong vét cạn và quay lui, nhiều chuỗi quyết định khác nhau có thể dẫn tới cùng một bài toán còn lại. Nếu tiếp tục giải lại phần ấy từ đầu, cây tìm kiếm có thể chứa nhiều công việc lặp. Ghi nhớ trạng thái giúp tính một kết quả một lần rồi dùng lại.

Tuy nhiên, việc hai nhánh có một vài biến giống nhau chưa đủ để gộp chúng. **Khóa phải giữ đủ thông tin quyết định các lựa chọn và kết quả của phần còn lại**, còn cách mã hóa phải phân biệt được những trạng thái cần phân biệt.

Bài học dùng bài đếm đường Hamilton từ nguồn tới đích để giải thích mặt nạ bit, khóa nhiều thành phần, bảng ghi nhớ và sự khác nhau giữa “đã gặp” với “đã tính xong kết quả”. Nội dung cũng chỉ ra khi nào khử trùng trạng thái làm mất số cách hoặc dùng lại dữ liệu của một bài khác.

## 1. Từ cây tìm kiếm tới các bài toán con dùng chung

### 1.1. Cấu hình đầy đủ và trạng thái còn lại

Một cấu hình đầy đủ có thể chứa toàn bộ đường đi hoặc thứ tự đã chọn. Nhưng khi quyết định bước tiếp theo, đôi khi không cần giữ mọi chi tiết của lịch sử.

Ví dụ, để tiếp tục một đường không được lặp đỉnh, có thể cần:

- Đỉnh hiện tại.
- Những đỉnh đã dùng.
- Đồ thị và đích cố định của bài.

Thứ tự ghé những đỉnh trước đó có thể không ảnh hưởng các bước đi còn được phép, nếu đề không có điều kiện bổ sung theo thứ tự. Khi ấy nhiều tiền tố khác nhau tạo cùng một trạng thái còn lại.

Ghi nhớ không có nghĩa hai tiền tố là cùng một đường. Nó có nghĩa **kết quả về các cách hoàn thiện của chúng giống nhau và có thể được tính chung**.

### 1.2. Câu hỏi quyết định khóa

Trước khi chọn cách mã hóa, hãy hỏi:

> Nếu hai lời gọi có cùng khóa, mọi lựa chọn hợp lệ về sau và giá trị hàm cần trả có chắc giống nhau không?

Nếu câu trả lời phụ thuộc một dữ kiện chưa có trong khóa, trạng thái chưa đủ.

Một khóa ngắn nhưng thiếu thông tin có thể làm chương trình nhanh và sai. Một khóa chứa cả lịch sử đầy đủ có thể đúng nhưng không còn gộp được công việc. Thiết kế cần giữ thông tin đủ, đồng thời bỏ chi tiết đã được chứng minh không ảnh hưởng tương lai.

### 1.3. Chọn kết quả trả về phù hợp

Hàm có thể trả:

- Có hay không có cách hoàn thiện.
- Số cách hoàn thiện.
- Chi phí nhỏ nhất của phần còn lại.
- Giá trị lớn nhất có thể thu thêm.

Định nghĩa này phải được viết trước khi cache. Đừng cache một tổng đã cộng cả chi phí lịch sử nếu khóa chỉ mô tả phần còn lại, trừ khi chi phí lịch sử cũng đã được xác định duy nhất từ khóa.

Trả giá trị tương lai riêng rồi cộng phần đã tích lũy ở bên gọi thường làm sự độc lập rõ hơn.

## 2. Mã hóa tập lựa chọn bằng mặt nạ bit

### 2.1. Một bit cho một đối tượng

Với n đối tượng có chỉ số 0..n−1, dùng bit i để đánh dấu đối tượng i đã được chọn hoặc đã đi qua.

```text
bit i = 1: đối tượng i thuộc tập.
bit i = 0: đối tượng i chưa thuộc tập.
```

Với n=4, mask `0101` biểu diễn tập chỉ số `{0,2}`. Nó không biểu diễn thứ tự đi 0 rồi 2 hay 2 rồi 0; thứ tự đã bị bỏ khỏi mã hóa.

Bỏ thông tin này chỉ đúng khi tập đã đủ cho phần điều kiện liên quan. Nếu trạng thái còn cần đỉnh cuối, phải bổ sung nó vào khóa.

### 2.2. Các phép toán cơ bản

Với kiểu không dấu đủ rộng và chỉ số trong miền hợp lệ:

```cpp
uint32_t bit = uint32_t{1} << index;

bool present = (mask & bit) != 0;
uint32_t added = mask | bit;
uint32_t removed = mask & ~bit;
```

Cần thư viện `<cstdint>` và môi trường cung cấp kiểu tương ứng. Số vị trí dịch phải nhỏ hơn độ rộng toán hạng. Trong ví dụ n≤18, một kiểu không dấu 32 bit là đủ.

Không dùng phép cộng để thêm một bit mà chưa biết nó đang bằng 0. Phép OR thể hiện trực tiếp thao tác đưa vào tập và không tạo hiệu ứng nhớ sang bit khác khi đã có phần tử.

Tương tự, XOR chỉ phù hợp để bỏ bit khi đã biết bit đang bằng 1 và thật sự muốn đảo nó. Xóa bằng AND với mặt nạ phủ định diễn đạt điều kiện bỏ phần tử trực tiếp hơn.

### 2.3. Truyền mask theo giá trị giúp tránh một lớp hoàn tác

Trong lời gọi con, có thể dùng `mask | bit` như một giá trị mới. mask của cha không bị thay đổi, nên không cần xóa bit khi quay về.

Nếu bạn sửa một mask dùng chung, cần quản lý khôi phục. Đừng vừa truyền giá trị mới vừa “hoàn tác” mask của cha theo thói quen, vì cha vốn chưa đổi.

Mã hóa và cách truyền trạng thái là hai quyết định liên quan nhưng khác nhau. Biết mặt nạ là gì chưa tự xác định được ai sở hữu việc sửa nó.

## 3. Khóa nhiều thành phần phải tránh nhập nhằng

### 3.1. Dùng bộ giá trị làm khóa

Một trạng thái có thể là `(mask,last)`, `(index,remaining)` hoặc `(row,column,direction)`. Có thể lưu bằng nhiều chiều của mảng, cấu trúc tuple hoặc một struct có quan hệ bằng nhau phù hợp.

Nếu ghép thành một số, cần chứng minh công thức không gộp hai bộ khác nhau trong miền đang dùng.

Với `0≤last<n`, cách trải phẳng:

```text
key = mask×n + last
```

là một-một theo `(mask,last)`: chia key cho n khôi phục mask, lấy dư n khôi phục last.

Công thức chỉ an toàn nếu phép nhân và kích thước vùng lưu vừa kiểu, đồng thời có đủ ô cho mọi key cần dùng. Chuyển sang size_t trước phép nhân không biến một bảng quá lớn thành khả thi về bộ nhớ.

### 3.2. Ghép chuỗi không có ranh giới có thể va chạm

Nếu mã hóa hai số bằng cách nối trực tiếp dạng thập phân, `(1,23)` và `(12,3)` đều có thể thành chuỗi `123`.

Dùng cấu trúc có trường, độ dài rõ hoặc dấu phân cách không nhập nhằng theo miền dữ liệu. Khi phần dữ liệu chứa chính dấu phân cách, cần quy tắc escape hoặc một cách biểu diễn khác.

Một lỗi khóa như vậy không phải lỗi ngẫu nhiên của bảng băm. Hai trạng thái đã bị mã hóa thành đúng cùng một chuỗi trước khi băm.

### 3.3. Giá trị băm khác với khóa đầy đủ

Một bảng băm giữ khóa và dùng phép bằng nhau để phân biệt các khóa trong cùng vùng băm. Hai khóa có cùng hash không tự trở thành một khóa nếu cơ chế lưu và so sánh được thực hiện đúng.

Nếu bạn chỉ lưu một số hash rồi coi nó là danh tính tuyệt đối của cấu hình, có thể gộp các trạng thái khác nhau khi hash va chạm. Không gọi một mã băm ngắn là mã hóa không va chạm cho một miền lớn mà chưa có chứng minh.

Với miền bitmask nhỏ, chỉ số mảng một-một có thể vừa rõ vừa dễ dự toán. Với miền thưa hoặc cấu trúc lớn, cần cân nhắc khóa đầy đủ cùng cấu trúc lưu phù hợp.

## 4. Ví dụ chính: đếm đường Hamilton có hướng

### 4.1. Đề bài minh họa

Cho đồ thị có hướng gồm n đỉnh, đánh số 1..n. Hãy đếm số đường đi bắt đầu ở đỉnh 1, kết thúc ở đỉnh n và ghé **mỗi đỉnh đúng một lần**.

Dữ kiện:

```text
1 ≤ n ≤ 18
0 ≤ m ≤ n(n−1)
Không có cạnh tự khuyên.
Không có hai cạnh trùng cùng hướng.
Cạnh u→v khác cạnh v→u.
Có đúng một bộ dữ liệu.
```

Đầu vào gồm n, m rồi m cạnh có hướng. Đầu ra là số đường. Nếu n=1, quy ước có một đường dài 0 cạnh gồm chính đỉnh đó, nên kết quả là 1. Nếu không có đường phù hợp, kết quả là 0.

Ví dụ:

```text
Input
4 5
1 2
1 3
2 3
3 2
2 4

Output
1
```

Đường `1→3→2→4` ghé đủ bốn đỉnh và hợp lệ. Tiền tố `1→2→3` không thể hoàn thiện tới 4 vì không có cạnh `3→4`, còn không được quay lại 2.

### 4.2. Trạng thái cần ghi nhớ

Đổi sang chỉ số 0..n−1 trong chương trình. Đặt:

```text
F(mask,last) = số cách tiếp tục từ last tới đích,
              ghé mỗi đỉnh chưa có trong mask đúng một lần,
              khi các đỉnh trong mask đã được ghé.
```

Trong mọi lời gọi đạt được:

- mask chứa đỉnh nguồn 0.
- mask chứa last.
- Đường đã đi không lặp đỉnh.
- Đồ thị và đích cố định trong một lần giải.

Lịch sử thứ tự trước last không làm thay đổi những đỉnh còn dùng được hoặc các cạnh đi ra từ last. Vì vậy `(mask,last)` đủ cho số cách tiếp tục của phiên bản này.

Nếu đề còn giới hạn một mẫu thứ tự, chi phí phụ thuộc cạnh trước hoặc số lần dùng một loại hành động, cần bổ sung trạng thái tương ứng. Không giữ nguyên khóa chỉ vì câu chuyện vẫn là đường đi.

## 5. Vì sao một thành phần riêng lẻ chưa đủ?

### 5.1. Chỉ mask thiếu đỉnh cuối

Trong ví dụ, hai tiền tố:

```text
1→2→3
1→3→2
```

đã dùng cùng tập `{1,2,3}`. Nhưng tiền tố đầu kết thúc ở 3 và không thể đi tới 4, còn tiền tố thứ hai kết thúc ở 2 và có cạnh tới 4.

Nếu cache chỉ theo tập đã dùng, hai lời gọi có thể dùng nhầm kết quả 0 hoặc 1 của nhau. Cùng những đỉnh đã ghé không có nghĩa cùng lựa chọn tiếp theo.

### 5.2. Chỉ last thiếu tập đã dùng

Cũng trong đồ thị ấy, xét đang ở đỉnh 3:

- Tiền tố `1→3` chưa ghé 2, nên có thể tiếp tục `3→2→4`.
- Tiền tố `1→2→3` đã dùng 2, nên không được đi lại nó và không có cách hoàn thiện.

Cùng đỉnh cuối nhưng phần đỉnh còn lại khác nhau, nên số cách tiếp tục khác nhau.

### 5.3. Cả hai thành phần đủ vì có một tương ứng giữa các hậu tố

Khi hai tiền tố có cùng mask và last, mọi hậu tố hợp lệ của tiền tố thứ nhất dùng đúng các đỉnh ngoài mask, bắt đầu tại last và theo các cạnh của cùng đồ thị.

Nối chính hậu tố đó vào tiền tố thứ hai cũng hợp lệ. Ánh xạ ngược tương tự, nên các hậu tố tương ứng một-một. Số cách hoàn thiện vì vậy giống nhau.

Đây là căn cứ của ghi nhớ. Nó không đến từ việc mã hóa hai biến thành một số ngắn hay từ việc số kết quả thử nghiệm tình cờ bằng nhau.

## 6. Công thức đệ quy và trạng thái đã xử lý

### 6.1. Điều kiện kết thúc

Nếu last là đích:

```text
Trả 1 nếu mask đã chứa toàn bộ n đỉnh.
Trả 0 nếu vẫn còn đỉnh chưa ghé.
```

Không đi tiếp sau khi đã đến đích, vì đường cần kết thúc ở đó và không được ghé lại. Một đường tới đích sớm không thể bỏ qua các đỉnh còn lại.

Khi n=1, lời gọi đầu đã ở đích với mask đầy đủ, nên trả 1 đúng quy ước.

### 6.2. Chuyển trạng thái

Với mỗi cạnh từ last tới next chưa có trong mask:

```text
F(mask,last) += F(mask hợp {next},next).
```

Mỗi đường hoàn thiện có một đỉnh kế tiếp duy nhất, nên thuộc đúng một nhóm theo next. Những nhóm khác nhau không trùng nhau, và mọi bước hợp lệ được xét.

Đồ thị không có cạnh trùng cùng hướng theo đầu vào. Nếu một phiên bản có nhiều cạnh trùng, cần xác định các đường được phân biệt theo dãy đỉnh hay dãy cạnh; giữ nguyên danh sách cạnh có thể đếm thêm theo một ngữ nghĩa khác.

### 6.3. Cache số 0 cũng là kết quả

Một trạng thái không có cách hoàn thiện có kết quả 0. Nó vẫn đã được giải xong và cần được nhớ nếu gặp lại.

Nếu dùng 0 vừa làm “chưa tính” vừa làm “đã tính nhưng không có cách”, chương trình có thể giải lại các nhánh thất bại nhiều lần. Tính đúng cuối cùng có thể vẫn giữ ở một số thiết kế nhưng lợi ích tài nguyên bị mất.

Vì mọi kết quả đếm không âm, có thể dùng −1 làm chưa tính trong bảng long long. Với bài có kết quả âm hợp lệ, chọn dấu hiệu hoặc cờ riêng phù hợp, không sao chép giá trị −1 tùy ý.

### 6.4. Trạng thái chỉ được ghi xong khi đã tổng hợp đủ

Nếu đánh dấu hoàn tất trước khi tính các nhánh rồi trả lại một giá trị còn thiếu, lời gọi khác có thể dùng kết quả chưa hoàn chỉnh.

Trong bài này, mỗi bước tăng số bit 1 thêm một, nên đồ thị phụ thuộc trạng thái không có chu trình. Một lời gọi không thể quay lại cùng `(mask,last)` trong ngăn xếp đang hoạt động.

Nếu bài khác có chuyển trạng thái tạo chu trình, một cờ đang xử lý khác với đã xử lý. Cần phân tích chu trình và ngữ nghĩa kết quả; ghi nhớ đơn giản không tự giải được số đường vô hạn hoặc quan hệ phụ thuộc vòng.

## 7. Cài đặt C++17 hoàn chỉnh

```cpp
#include <cstdint>
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

class HamiltonCounter {
public:
    HamiltonCounter(int inputN, vector<vector<int>> inputEdges)
        : n(inputN), target(inputN - 1),
          fullMask((uint32_t{1} << inputN) - 1),
          edges(std::move(inputEdges)),
          memo(static_cast<size_t>(uint32_t{1} << inputN) * inputN,
               -1) {}

    long long solve() {
        return countWays(uint32_t{1}, 0);
    }

private:
    int n;
    int target;
    uint32_t fullMask;
    vector<vector<int>> edges;
    vector<long long> memo;

    long long countWays(uint32_t mask, int last) {
        if (last == target) {
            return mask == fullMask ? 1 : 0;
        }

        size_t key = static_cast<size_t>(mask) * n + last;
        long long& cached = memo[key];
        if (cached != -1) {
            return cached;
        }

        long long ways = 0;
        for (int next : edges[last]) {
            uint32_t bit = uint32_t{1} << next;
            if ((mask & bit) == 0) {
                ways += countWays(mask | bit, next);
            }
        }

        cached = ways;
        return cached;
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    cin >> n >> m;
    vector<vector<int>> edges(n);
    for (int i = 0; i < m; ++i) {
        int from, to;
        cin >> from >> to;
        --from;
        --to;
        edges[from].push_back(to);
    }

    HamiltonCounter solver(n, std::move(edges));
    cout << solver.solve() << '\n';
    return 0;
}
```

### 7.1. Vai trò của các phần cài đặt

mask truyền theo giá trị nên cha không cần bỏ bit sau khi con trả. edges cố định trong một đối tượng giải. Mỗi ô memo lưu kết quả của một khóa đầy đủ trong chính đồ thị và đích ấy.

key nhỏ hơn `2ⁿ×n` vì mask thuộc 0..`2ⁿ−1` và last thuộc 0..n−1. Phép nhân được đưa sang size_t trước, nhưng tính khả thi bộ nhớ vẫn cần dự toán riêng.

Tham chiếu cached trỏ vào một vector đã có kích thước cố định và không resize trong đệ quy. Vì vậy các lời gọi khác không cấp phát lại memo làm mất hiệu lực tham chiếu ấy.

Một số base case trả trực tiếp mà không ghi memo. Chúng chỉ làm công việc hằng nên không gây mất lớp thời gian đã phân tích. Các trạng thái có quá trình duyệt cạnh được ghi sau khi tính xong.

### 7.2. Kiểu số đếm

Với n≥2, một đường Hamilton từ nguồn cố định đến đích cố định được xác định bởi thứ tự n−2 đỉnh bên trong. Số đường không vượt `(n−2)!`, ngay cả khi đồ thị có đủ mọi cạnh cần thiết.

Tại n=18, cận là `16! = 20 922 789 888 000`, vừa số nguyên có dấu 64 bit thông dụng. Khi n=1, kết quả là 1. long long và giá trị đánh dấu −1 vì vậy phù hợp với phiên bản này.

Các số đếm trạng thái con cũng được chặn bởi số thứ tự của phần đỉnh còn lại, không cần vượt cận kiểu ấy. Nếu tăng n hoặc thêm cách phân biệt cạnh trùng, phải tính lại cận; không giữ kiểu chỉ vì mã cũ đã dùng nó.

## 8. Đánh dấu đã gặp khác với ghi nhớ số cách

### 8.1. Hai tiền tố khác nhau vẫn đóng góp riêng

Trên đồ thị có hướng đầy đủ năm đỉnh, hai tiền tố:

```text
1→2→3→4
1→3→2→4
```

có cùng tập đã ghé `{1,2,3,4}` và cùng đỉnh cuối 4. Phần tiếp tục tới đích 5 có đúng một lựa chọn là `4→5`.

F của trạng thái ấy bằng 1 và chỉ cần tính một lần. Nhưng cả hai tiền tố là hai đường đầy đủ khác nhau sau khi nối hậu tố, nên mỗi tiền tố phải nhận đóng góp 1.

Nếu dùng `visited[mask][last]` rồi lần gặp sau trả 0 chỉ vì đã thấy, bạn đã bỏ mất đóng góp của tiền tố thứ hai. Cache phải trả lại **kết quả đã tính**, không phải từ chối mọi lần dùng lại.

### 8.2. Khi nào visited phù hợp?

Trong một bài tìm các đỉnh có thể tới, có thể chỉ cần xử lý mỗi đỉnh một lần vì mục tiêu là tập đỉnh, không phải số đường. Trong một phép tìm kiếm tồn tại, giá trị bool ghi nhớ cũng có ngữ nghĩa riêng.

Không áp quy tắc “đã gặp thì bỏ” của duyệt tới được sang mọi bài đếm. Cần xác định đối tượng được đếm và mỗi lần tới trạng thái đại diện cho bao nhiêu tiền tố.

Nếu duyệt theo hướng cộng số cách đi tới trạng thái, các đóng góp cũng phải được tổng hợp đúng trước khi lan truyền, với thứ tự phụ thuộc phù hợp. Đó là một thiết kế quy hoạch động khác, cần lập luận riêng.

### 8.3. Khử trùng cấu hình khác với dùng lại kết quả

Khử trùng có thể loại những cấu hình thật sự tương đương theo đầu ra. Memoization trong ví dụ không tuyên bố hai đường tiền tố là cùng một đường; nó chỉ chia sẻ phép tính hậu tố.

Sự phân biệt này quan trọng trong mọi bài đếm. Hai tiền tố dẫn tới cùng phần còn lại có thể tạo hai lời giải đầy đủ khác nhau, dù số cách hoàn thiện từ đó giống nhau.

## 9. Ghi nhớ với mục tiêu tối ưu và dữ liệu ngoài khóa

### 9.1. Giá trị tương lai giúp khóa độc lập với chi phí đã đi

Giả sử hai đường cùng tới `(mask,last)` nhưng có chi phí tích lũy lần lượt 5 và 10. Nếu khóa không chứa chi phí lịch sử, không thể cache trực tiếp “tổng chi phí của cả đường từ nguồn” lấy từ lần gọi đầu rồi dùng nguyên cho lần sau.

Có thể định nghĩa hàm là chi phí nhỏ nhất còn phải trả từ trạng thái tới đích. Khi bài có cùng quy tắc chi phí cho mọi hậu tố, giá trị tương lai ấy độc lập với hai chi phí tiền tố; bên gọi cộng phần đã đi phù hợp.

Một cách khác lưu chi phí tới trạng thái và áp quan hệ tối ưu hóa có chứng minh. Không gộp hai thiết kế mà không xác định rõ chiều và ý nghĩa dữ liệu.

### 9.2. Đồ thị, đích và điều kiện cố định có thể không nằm trong khóa nếu phạm vi cache đúng

Trong một đối tượng HamiltonCounter, graph và target không đổi nên không cần lặp lại chúng trong mỗi key. Chúng vẫn là phần ngữ cảnh quyết định kết quả.

Nếu tái dùng cùng bảng memo cho một đồ thị hoặc đích khác mà không reset, cùng key có thể trả kết quả của bài trước. Muốn chia sẻ cache giữa các ngữ cảnh, phải bổ sung định danh ngữ cảnh đủ hoặc có một chứng minh kết quả không phụ thuộc phần đã đổi.

Tạo bảng mới theo từng bài là một cách giữ vòng đời rõ. Nếu tối ưu bằng tái sử dụng vùng lưu, cần cơ chế đánh dấu phiên hoặc đặt lại có căn cứ và tính cả chi phí.

### 9.3. Điều kiện cắt toàn cục có thể làm kết quả cache phụ thuộc lịch sử

Một hàm đang bị cắt vì best toàn cục có thể chưa tính đầy đủ tối ưu hoặc số cách của trạng thái. Nếu ghi một kết quả tạm thành giá trị chính xác rồi dùng lại sau, cache có thể sai.

Cần phân biệt kết quả chính xác với một cận, hoặc chỉ ghi những trạng thái đã được tính theo hợp đồng đầy đủ. Không tự phối hợp memoization và nhánh cận bằng cách thêm một map vào mọi điểm return.

Một khóa đủ về dữ liệu chưa sửa được việc ô cache đang mang sai loại thông tin.

## 10. Bộ nhớ và số trạng thái thật sự cần tính

### 10.1. Bảng dày theo mọi mask và last

Có tối đa `2ⁿ×n` ô. Với n=18 và mỗi ô long long 8 byte, vùng memo cần:

```text
262 144 × 18 × 8 = 37 748 736 byte = 36 MiB.
```

Còn có danh sách cạnh, vector quản lý, ngăn xếp và môi trường chạy. So với giới hạn đề phải tính tổng phù hợp, không chỉ số byte của bảng.

Nhiều ô không đạt được, chẳng hạn mask không chứa nguồn hoặc không chứa last. Bảng dày vẫn cấp phát cho chúng vì ưu điểm truy cập trực tiếp và mã hóa đơn giản.

### 10.2. Cấu trúc thưa có đánh đổi

Có thể chỉ lưu các trạng thái thật sự được gọi trong một map hoặc bảng băm. Nếu số trạng thái rất ít, cách này có thể giảm vùng theo miền đầy đủ.

Mỗi mục lại có khóa, giá trị và chi phí quản lý; không mặc định cấu trúc thưa luôn tiết kiệm hơn một mảng liên tục. Thời gian tra cứu và bảo đảm xấu nhất hoặc kỳ vọng cũng cần phân tích.

Nếu giữ khóa hash đơn lẻ để tiết kiệm mà không có cách phân biệt va chạm, bạn đang thay mô hình độ đúng chứ không chỉ tối ưu container.

### 10.3. Độ phức tạp sau memoization

Một trạng thái `(mask,last)` tính một lần và duyệt các cạnh đi ra từ last. Cận theo cách lưu danh sách cạnh là O((n+m)2ⁿ) tính cả khởi tạo bảng và duyệt chuyển, có thể viết O(n²2ⁿ) ở đồ thị dày.

Bộ nhớ O(n2ⁿ+n+m), độ sâu đệ quy O(n). Số lần gọi lại có thể nhiều, nhưng lần đã có cache chỉ trả kết quả thay vì mở lại toàn bộ cây hậu tố.

Giảm từ việc lặp các thứ tự về không gian trạng thái vẫn có thể tốn lớn khi n tăng. Memoization không biến mọi bài mũ thành đa thức theo n.

## 11. Kiểm thử khóa, cache và ngữ nghĩa số cách

### 11.1. Ca nhỏ có thể tự xác nhận

| Trường hợp | Kết quả | Điều kiểm tra |
|---|---:|---|
| Một đỉnh, không cạnh | 1 | Quy ước đường không cạnh và base case |
| Hai đỉnh, không cạnh | 0 | Cache hoặc base case cho không có cách |
| Hai đỉnh, cạnh 1→2 | 1 | Chuyển đơn giản |
| Chuỗi 1→2→3→4 | 1 | Ghé đủ trước khi tới đích |
| Chỉ có cạnh 1→4 trong đồ thị bốn đỉnh | 0 | Đến đích sớm không được chấp nhận |
| Đồ thị ví dụ bốn đỉnh | 1 | Cùng mask nhưng khác last có kết quả khác |
| Đồ thị có hướng đầy đủ năm đỉnh, không tự khuyên | 6 | Sáu thứ tự ba đỉnh bên trong, không bỏ số cách khi gặp lại trạng thái |

Các con số là giá trị tự đối chiếu bằng mô hình, không phải kết quả một lượt chạy đã được thực hiện trong bài học.

### 11.2. Đối chứng bằng hoán vị trên n nhỏ

Cố định nguồn và đích, liệt kê mọi hoán vị của các đỉnh bên trong. Nối nguồn ở đầu, đích ở cuối rồi kiểm tra từng cạnh liên tiếp có tồn tại.

Với n=1, xử lý theo quy ước riêng. Với n≥2, mỗi đường Hamilton hợp lệ tương ứng đúng một hoán vị đỉnh bên trong, nên bản này dễ chứng minh đầy đủ và không trùng.

So với bản memo trên cùng dữ liệu nhỏ. Đừng để bản memo sửa adjacency hoặc thứ tự dữ liệu mà bản đối chứng sau đó nhận một đầu vào khác ngoài ý muốn.

### 11.3. Kiểm tra chi phí ghi nhớ

Có thể thêm thống kê cục bộ về số trạng thái mới tính và số lần dùng lại cache. Nếu các trạng thái có kết quả 0 liên tục bị tính lại, xem dấu hiệu chưa tính.

Nếu cùng một đồ thị mà gọi solve lần hai cho kết quả khác không có lý do, kiểm tra trạng thái đang được cộng lặp hoặc kết quả tạm chưa hoàn chỉnh. Nếu đổi đồ thị, phải dùng ngữ cảnh và cache tương ứng.

Không ghi toàn bộ mọi trạng thái trong phép đo hiệu năng rồi quy thời gian log cho thuật toán chính. Các bản có công cụ kiểm tra hoặc thống kê cần được mô tả đúng phạm vi.

## 12. Bài tập tự đối chiếu

1. Vì sao mặt nạ của tập đỉnh đã ghé chưa đủ để tiếp tục đường đi nếu không biết đỉnh cuối?
2. Với công thức key=mask×n+last, điều kiện nào giúp khôi phục duy nhất hai thành phần?
3. Hai trạng thái có cùng giá trị hash có luôn là cùng khóa không?
4. Vì sao phải nhớ cả kết quả 0 của một bài toán con?
5. Trong bài đếm, vì sao lần thứ hai tới cùng trạng thái không được tự trả 0 chỉ vì đã gặp?
6. Nếu hàm cache tổng chi phí từ nguồn nhưng khóa bỏ chi phí tiền tố, điều gì có thể sai?
7. Khi đổi đích hoặc đồ thị, vì sao cùng mask và last không bảo đảm cùng giá trị cache cũ?
8. Bảng n2ⁿ ô có chắc khả thi khi n từ 18 tăng lên 30 không?

### Gợi ý đối chiếu

1. Cạnh đi tiếp phụ thuộc last; hai tiền tố dùng cùng tập có thể kết thúc ở hai đỉnh với hậu tố hợp lệ khác nhau.
2. n cố định dương và 0≤last<n; phép chia nguyên và lấy dư theo n tách được mask, last, miễn phép tính không tràn.
3. Không. Hash có thể va chạm; cơ chế khóa đầy đủ và so bằng nhau mới phân biệt được các khóa khác nhau.
4. Nó cũng là một kết quả đã giải xong. Không ghi nhớ nó có thể khiến các nhánh thất bại bị giải lại nhiều lần.
5. Hai tiền tố khác nhau có thể ghép với cùng các hậu tố thành những đường đầy đủ khác nhau. Phải trả số cách hoàn thiện đã tính để mỗi tiền tố nhận đóng góp đúng.
6. Hai lần tới cùng phần còn lại có thể có chi phí đã đi khác nhau, nên giá trị toàn đường không còn chỉ phụ thuộc khóa.
7. Ngữ cảnh cố định đã đổi, làm tập cạnh hoặc yêu cầu kết thúc khác. Cache phải reset hoặc chứa định danh ngữ cảnh đủ.
8. Không. Phải nhân số ô và số byte; tốc độ tăng theo 2ⁿ vẫn rất lớn dù đã loại công việc lặp.

Hãy chứng minh hai lời gọi cùng khóa thật sự có cùng bài toán còn lại, rồi mới chọn cách mã hóa và container. Ghi rõ ô nhớ chứa kết quả gì, khi nào nó đã hoàn tất và ngữ cảnh nào làm kết quả còn hiệu lực. Đó là điều giúp ghi nhớ trạng thái tăng hiệu quả mà không làm thay đổi đối tượng và số lượng lời giải của bài.