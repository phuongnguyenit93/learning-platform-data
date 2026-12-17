# Giảm độ sâu đệ quy và tránh nổ bộ nhớ tạm

Một lời giải có thời gian `O(n)` vẫn có thể bị Runtime Error (RE) trên cây dạng đường thẳng. Một thuật toán chia để trị có độ sâu `O(log n)` vẫn có thể bị Memory Limit Exceeded (MLE) nếu giữ nhiều vùng nhớ tạm cùng lúc. Khi luyện lập trình thi đấu, cần kiểm soát cả **số lời gọi đang hoạt động** lẫn **dữ liệu còn sống tại cùng một thời điểm**.

Bài này dùng C++17 để minh họa. Bạn cần biết hàm đệ quy, `vector`, danh sách kề và cách duyệt cây.

## 1. Hai nguồn bộ nhớ cần phân biệt

Mỗi lần gọi hàm thường cần một khung gọi hàm (stack frame) chứa thông tin quay về, tham số và một phần biến cục bộ. Các khung của những lời gọi chưa kết thúc cùng tồn tại trên ngăn xếp gọi hàm.

Ngoài ra, chương trình còn có dữ liệu cấp phát động. Chẳng hạn:

```cpp
void visit(int u) {
    std::vector<int> temp(100000);
    // ...
}
```

Đối tượng quản lý `temp` nằm trong phạm vi hàm, còn vùng chứa phần tử của `std::vector` được cấp phát động. Nếu `visit` gọi đệ quy trước khi `temp` bị hủy, vùng chứa ấy vẫn tồn tại trong lúc hàm con chạy.

Có thể dùng mô hình ước lượng:

```text
Bộ nhớ đỉnh ≈ dữ liệu nền
             + các khung gọi hàm đang sống
             + các vùng cấp phát động đang sống
             + chi phí quản lý, dung lượng dư và bộ đệm khác
```

Nếu độ sâu lớn nhất là `H`, mỗi khung dùng khoảng `F` byte, riêng phần khung gọi đã gần `H × F`. Đây chỉ là mô hình: kích thước khung thật còn phụ thuộc trình biên dịch, tùy chọn biên dịch và biến cục bộ.

Ví dụ, **giả sử** mỗi khung cần 128 byte và `H = 200000`, phần này đã xấp xỉ 24,4 MiB. Không thể suy từ ví dụ đó ra một ngưỡng đệ quy an toàn chung.

Cần nhớ:

- Giới hạn ngăn xếp có thể nhỏ hơn giới hạn bộ nhớ tổng của bài.
- Không có quy tắc đáng tin cậy kiểu “đệ quy đến 100000 luôn an toàn”.
- Chuyển dữ liệu từ stack sang heap chỉ thay nơi cấp phát; không tự làm giảm tổng dung lượng.
- Bảng kích thước dự kiến phải tính cả bản sao, `capacity` của container và dữ liệu dùng để kiểm thử nếu chúng nằm trong chương trình nộp.

## 2. Độ sâu phụ thuộc hình dạng dữ liệu

Số đỉnh hoặc số phần tử chưa đủ để kết luận độ sâu đệ quy.

| Cách xử lý | Trường hợp làm đệ quy sâu | Độ sâu có thể đạt |
|---|---|---|
| DFS trên cây | Cây là một đường thẳng | `O(n)` |
| Chia đôi đoạn mảng | Mỗi bước chia gần đều | `O(log n)` |
| Quicksort đệ quy hai phía | Phân hoạch liên tiếp thành 0 và phần còn lại | `O(n)` |
| Gọi hàm để xử lý phần tử tiếp theo | Mỗi lời gọi chỉ tăng chỉ số thêm 1 | `O(n)` |

Cây hình sao và cây đường thẳng cùng có `n` đỉnh, `n - 1` cạnh, nhưng DFS đệ quy từ tâm cây hình sao có độ sâu nhỏ, còn DFS từ đầu đường thẳng có thể giữ `n` khung gọi.

**Câu hỏi đầu tiên khi đọc ràng buộc:** đầu vào hợp lệ có thể tạo một chuỗi phụ thuộc dài bao nhiêu?

Nếu câu trả lời là hàng trăm nghìn bước, đừng chờ đến khi bị RE mới xem xét cách duyệt không dùng đệ quy.

## 3. Chọn cách loại bỏ hoặc chặn đệ quy

### 3.1. Một nhánh nối tiếp: dùng vòng lặp

Nếu hàm không cần quay lại xử lý gì sau lời gọi con, thường có thể chuyển trực tiếp thành vòng lặp.

Ví dụ: cộng các phần tử từ vị trí `i` đến cuối mảng.

```cpp
long long suffixSum(const std::vector<int>& a, int i) {
    long long result = 0;
    for (int j = i; j < static_cast<int>(a.size()); ++j) {
        result += a[j];
    }
    return result;
}
```

Với điều kiện `0 <= i <= a.size()`, hàm dùng `O(n - i)` thời gian và `O(1)` bộ nhớ phụ. Kiểu `long long` phải đủ chứa tổng theo ràng buộc của bài.

Đừng dựa vào kỳ vọng trình biên dịch sẽ tự loại bỏ đệ quy đuôi. C++17 không bảo đảm tối ưu hóa này; hơn nữa, biểu thức kiểu `a[i] + solve(i + 1)` còn có việc phải làm sau khi hàm con trả về.

### 3.2. Chỉ cần thăm đỉnh: ngăn xếp tường minh

Có thể thay lời gọi DFS bằng một `vector<int>` đóng vai trò ngăn xếp:

1. Đưa đỉnh bắt đầu vào ngăn xếp.
2. Lấy một đỉnh ra, xử lý đỉnh đó.
3. Đưa các đỉnh chưa được phát hiện kề với nó vào.
4. Lặp đến khi ngăn xếp rỗng.

Với đồ thị tổng quát, đánh dấu một đỉnh **ngay khi đưa vào ngăn xếp** giúp tránh việc nhiều cạnh cùng đưa đỉnh ấy vào nhiều lần. Tuy nhiên, thứ tự và quan hệ cha của cách duyệt đơn giản này có thể khác DFS đệ quy.

Ngăn xếp tường minh vẫn có thể dùng `O(n)` bộ nhớ. Nó giúp tránh giới hạn của call stack và cho phép chủ động quản lý dữ liệu, chứ không bảo đảm bộ nhớ phụ trở thành `O(1)`.

### 3.3. Cần thời điểm quay lui: lưu trạng thái khung gọi

Một DFS có thao tác “sau khi xử lý xong con” không thể thay bằng việc chỉ đẩy tất cả hàng xóm rồi bỏ phần quay lui.

Ví dụ, nếu phải mô phỏng đúng DFS trên cây, một khung tường minh có thể chứa:

```text
Frame = (đỉnh u, cha của u, vị trí hàng xóm tiếp theo)
```

Quy trình:

- Xét khung trên cùng.
- Nếu còn hàng xóm, tăng vị trí xét cạnh trong khung hiện tại rồi đi xuống con.
- Nếu hết hàng xóm, thực hiện thao tác kết thúc đỉnh và bỏ khung đó.

Vị trí cạnh phải được giữ lại để khi quay lên không xét lại từ đầu danh sách kề. Với thuật toán như tìm cầu hoặc điểm khớp, cần giữ đúng quan hệ cây DFS và bước cập nhật sau khi con hoàn tất; thứ tự thăm bất kỳ không thay thế được chúng.

Một bẫy C++: `push_back` có thể cấp phát lại `vector`, làm mất hiệu lực tham chiếu đến phần tử trong đó. Không giữ `Frame& f = stack.back()` rồi tiếp tục dùng `f` sau một lần `stack.push_back(...)` có thể cấp phát lại.

## 4. Ví dụ hoàn chỉnh: kích thước cây con không dùng đệ quy

### Đề bài

Cho một cây vô hướng gồm `n` đỉnh, đánh số từ 1 đến `n`, gốc tại đỉnh 1.

- `1 <= n <= 200000`.
- Có đúng `n - 1` cạnh, đồ thị liên thông và không có chu trình.
- Hãy in số đỉnh trong cây con của từng đỉnh, tính cả chính nó.

**Đầu vào:** dòng đầu là `n`; mỗi dòng tiếp theo chứa hai đầu mút của một cạnh.

**Đầu ra:** `n` số, số thứ `u` là kích thước cây con của đỉnh `u`.

Ví dụ:

```text
Input
5
1 2
1 3
3 4
3 5

Output
5 1 3 1 1
```

Công thức quen thuộc là:

```text
size[u] = 1 + tổng size[v] với v là con của u
```

DFS đệ quy tính được công thức này, nhưng cây đường thẳng dài 200000 đỉnh là ca cần tránh phụ thuộc vào call stack.

### Ý tưởng: tạo thứ tự cha trước con, rồi xử lý ngược

Không nhất thiết phải mô phỏng toàn bộ DFS. Bài toán chỉ yêu cầu mỗi đỉnh được xử lý sau các con của nó.

Ta tạo mảng `order`:

1. Bắt đầu với gốc.
2. Lần lượt lấy một đỉnh đã có trong `order`, thêm các con của nó vào cuối mảng.
3. Ghi lại cha của từng đỉnh.
4. Duyệt ngược `order`, cộng kích thước của mỗi đỉnh vào cha.

Ở đây `order` vừa là danh sách chờ được duyệt bằng chỉ số, vừa là thứ tự cần dùng ở lượt ngược. Không cần một ngăn xếp riêng. Cách tạo thứ tự này là duyệt theo lớp, không phải DFS; nó vẫn đáp ứng đúng quan hệ cha-trước-con cần cho bài.

### Cài đặt C++17

```cpp
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::cin >> n;

    std::vector<std::vector<int>> adj(n);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        std::cin >> u >> v;
        --u;
        --v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    std::vector<int> parent(n, -1);
    std::vector<int> order;
    order.reserve(n);
    order.push_back(0);

    for (std::size_t i = 0; i < order.size(); ++i) {
        int u = order[i];  // Sao chép giá trị, không giữ tham chiếu.
        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }
            parent[v] = u;
            order.push_back(v);
        }
    }

    std::vector<int> subtreeSize(n, 1);
    for (int i = n - 1; i > 0; --i) {
        int u = order[i];
        subtreeSize[parent[u]] += subtreeSize[u];
    }

    for (int u = 0; u < n; ++u) {
        if (u > 0) {
            std::cout << ' ';
        }
        std::cout << subtreeSize[u];
    }
    std::cout << '\n';
}
```

### Vì sao đúng?

**Lượt tạo thứ tự:** trong một cây, từ gốc đến mỗi đỉnh có đúng một đường đi. Khi xét các cạnh của `u`, bỏ cạnh về cha sẽ chỉ còn các cạnh xuống con. Do đó mỗi đỉnh khác gốc được thêm đúng một lần, sau cha của nó.

**Lượt cộng ngược:** một đỉnh luôn đứng sau cha, nên trong thứ tự đảo, mọi con và hậu duệ của `u` đều được xử lý trước `u`. Ban đầu `subtreeSize[u] = 1` tính chính đỉnh `u`. Khi đến lượt `u`, đóng góp từ các con đã được cộng đầy đủ; cộng giá trị này vào cha là đúng công thức.

Vòng lặp ngược dừng ở chỉ số 1, nên không truy cập `parent[0] = -1`. Với `n = 1`, vòng này không chạy và kết quả là 1.

### Chi phí

- Mỗi cạnh được xét hai lần khi tạo thứ tự: `O(n)` thời gian.
- Lượt cộng ngược và in kết quả: `O(n)` thời gian.
- Danh sách kề: `O(n)` bộ nhớ.
- `parent`, `order`, `subtreeSize`: `O(n)` bộ nhớ phụ.
- Không có chuỗi lời gọi đệ quy tăng theo `n`.

Với giả định `int` chiếm 4 byte, ba mảng phụ ở `n = 200000` có phần dữ liệu khoảng 2,29 MiB nếu mỗi mảng có dung lượng đúng `n`. Đây chưa phải tổng bộ nhớ: còn các đối tượng `vector`, dung lượng dư của từng danh sách kề, bộ cấp phát và các thành phần khác.

**Giới hạn áp dụng:** bỏ duy nhất cạnh về cha chỉ đủ vì đầu vào là cây. Không dùng nguyên đoạn tạo thứ tự này cho đồ thị có chu trình; khi đó cần đánh dấu đã phát hiện để tránh thêm đỉnh lặp hoặc lặp vô hạn.

## 5. Giữ đệ quy nhưng chỉ gọi nhánh nhỏ

Không phải bài nào cũng cần bỏ hết đệ quy. Trong một số thuật toán chia đoạn, có thể:

- Đệ quy trên phần nhỏ hơn.
- Xử lý phần lớn hơn bằng vòng lặp trong khung hiện tại.

Ví dụ dưới đây minh họa cho quicksort, dùng chỉ số đoạn đóng `[l, r]`:

```cpp
#include <utility>
#include <vector>

int partitionLast(std::vector<int>& a, int l, int r) {
    int pivot = a[r];
    int pos = l;

    for (int j = l; j < r; ++j) {
        if (a[j] <= pivot) {
            std::swap(a[pos], a[j]);
            ++pos;
        }
    }
    std::swap(a[pos], a[r]);
    return pos;
}

void quickSort(std::vector<int>& a, int l, int r) {
    while (l < r) {
        int p = partitionLast(a, l, r);
        int leftSize = p - l;
        int rightSize = r - p;

        if (leftSize < rightSize) {
            quickSort(a, l, p - 1);
            l = p + 1;
        } else {
            quickSort(a, p + 1, r);
            r = p - 1;
        }
    }
}
```

Gọi với `quickSort(a, 0, static_cast<int>(a.size()) - 1)`, giả sử kích thước mảng biểu diễn được bằng `int`.

Sau phân hoạch một đoạn dài `m`, nhánh nhỏ có không quá `(m - 1) / 2` phần tử. Vì chỉ nhánh này tạo lời gọi mới, kích thước bài toán giảm ít nhất gần một nửa mỗi khi đi xuống sâu hơn. Độ sâu ngăn xếp vì vậy là `O(log n)`.

Phần lớn vẫn phải được xử lý, nhưng nó dùng lại khung hiện tại. Nếu một phân hoạch tạo nhánh rỗng và nhánh dài `m - 1`, chương trình không đệ quy xuống nhánh dài ấy.

**Điều được cải thiện là độ sâu, không phải thời gian xấu nhất.** Chọn phần tử cuối làm chốt như trên có thể khiến mảng đã sắp xếp hoặc mảng toàn phần tử bằng nhau mất `O(n²)` thời gian. Không dùng ví dụ này để kết luận quicksort đã có thời gian xấu nhất `O(n log n)`.

Trong bài chỉ yêu cầu sắp xếp thông thường, hãy ưu tiên công cụ thư viện phù hợp. Kỹ thuật đệ quy nhánh nhỏ hữu ích khi bạn thực sự cần tự xây dựng một quy trình chia để trị tương tự.

## 6. Tránh bộ nhớ tạm nhân với độ sâu

### 6.1. Một mảng lớn trong mỗi khung

Xét mẫu chương trình trên cây:

```cpp
void dfs(int u, int p) {
    std::vector<int> temp(n, 0);

    for (int v : adj[u]) {
        if (v != p) {
            dfs(v, u);
        }
    }
    // temp vẫn còn sống đến cuối hàm.
}
```

Giả sử `n`, `adj` đã được khai báo và `n` là tổng số đỉnh. Nếu đường đệ quy dài `H`, có thể cùng tồn tại `H` vector, mỗi vector chứa `n` phần tử.

- Dung lượng các vùng tạm đạt `O(nH)`.
- Với cây đường thẳng, `H = n`, nên đạt `O(n²)`.
- Việc khởi tạo `n` phần tử tại mỗi đỉnh cũng đã gây `O(n²)` thời gian trên toàn lượt duyệt.

Chuyển `temp` sang một đối tượng cấp phát bằng `new` không giải quyết vấn đề: dữ liệu phần tử của vector vốn đã nằm trong vùng cấp phát động.

Hãy xác định điều thuật toán thực sự cần:

- Nếu `temp` chỉ dùng trước khi gọi con, có thể kết thúc phạm vi sống của nó trước lời gọi.
- Nếu các lời gọi dùng bộ đệm độc lập theo thời gian, có thể truyền một bộ đệm chung.
- Nếu cha cần giữ dữ liệu để kết hợp sau khi con trả về, không được cho con ghi đè tùy ý. Cần đổi cách biểu diễn, lưu phần kết quả tối thiểu, hoặc dùng các vùng không chồng nhau.

### 6.2. Tránh truyền mảng chỉ đọc bằng giá trị

Với chữ ký:

```cpp
void solve(std::vector<int> a, int u);
```

Một lời gọi `solve(a, v)` truyền một vector có tên sẽ sao chép các phần tử vào tham số, trừ khi bạn chủ động dùng cơ chế khác phù hợp. Trên một chuỗi lời gọi, nhiều bản sao có thể còn sống đồng thời.

Nếu không cần sở hữu một bản sao, hãy biểu đạt đúng nhu cầu:

```cpp
void solve(const std::vector<int>& a, int u);  // Chỉ đọc.
void modify(std::vector<int>& a, int u);       // Sửa chung dữ liệu.
```

Tránh tạo mảng con chỉ để mô tả một đoạn. Thường có thể giữ nguyên mảng và truyền hai chỉ số `l, r`. Việc này vừa giảm sao chép, vừa làm rõ vùng được xử lý.

Không đổi sang tham chiếu một cách máy móc nếu thuật toán thực sự cần bản sao độc lập. Hai nhánh sửa cùng mảng có thể làm sai trạng thái nếu không có cơ chế hoàn tác hoặc phân chia vùng ghi.

### 6.3. Dùng một bộ đệm chung khi vòng đời cho phép

Trong merge sort, có thể cấp phát một mảng phụ dài `n` đúng một lần rồi truyền tham chiếu cùng chỉ số đoạn cho các lời gọi.

Sau khi hai nửa đã được sắp xếp, hàm cha dùng vùng phụ tương ứng để trộn. Cha chưa cần vùng tạm cho phép trộn của mình trong lúc các con còn đang chạy, nên có thể tái sử dụng cùng bộ đệm theo đoạn.

Chi phí điển hình khi đó là:

- Dữ liệu đầu vào: `O(n)`.
- Một bộ đệm phụ: `O(n)`.
- Khung gọi do chia đôi cân bằng: `O(log n)`.

Lưu ý quan trọng: không phải cứ tạo mảng tạm trong chia để trị là bộ nhớ đỉnh thành `O(n log n)`. Nếu kích thước vùng tạm trên đường đang hoạt động lần lượt là `n, n/2, n/4, ...`, tổng vẫn nhỏ hơn `2n`, tức `O(n)`. Tổng số phần tử được cấp phát qua mọi lời gọi và lượng bộ nhớ cùng sống tại đỉnh là hai đại lượng khác nhau.

### 6.4. Phạm vi sống và dung lượng dự trữ

- Đưa biến tạm vào một khối `{ ... }` có thể làm nó bị hủy sớm hơn, nếu kết quả của nó không còn cần thiết.
- `vector.clear()` xóa phần tử nhưng giữ `capacity`; đừng tính như đã trả toàn bộ vùng chứa.
- `reserve(k)` dự trữ dung lượng cho ít nhất `k` phần tử, không tạo ra `k` phần tử để truy cập bằng chỉ số.
- `reserve` giúp giảm cấp phát lại khi biết cận phù hợp, nhưng dự trữ quá lớn cho mọi container có thể làm tăng bộ nhớ đáng kể.
- `shrink_to_fit()` là yêu cầu không bắt buộc được đáp ứng; không nên dựa vào nó như một bước bảo đảm cứu MLE.

Khi một vùng cấp phát được giải phóng, bộ cấp phát có thể giữ nó để tái sử dụng thay vì trả ngay cho hệ điều hành. Vì vậy, số đo bộ nhớ tiến trình không nhất thiết giảm ngay sau khi một vector bị hủy.

## 7. Lập dự toán trước khi tối ưu

Với mỗi cấu trúc, ghi ba thông tin:

| Dữ liệu | Số phần tử lớn nhất | Có bao nhiêu bản cùng tồn tại? |
|---|---:|---:|
| Danh sách kề cây | Tổng cộng `2(n - 1)` đầu mút | Một |
| Mảng cha, kết quả, thứ tự | Mỗi mảng `n` phần tử | Một cho mỗi loại |
| Khung gọi đệ quy | Theo độ sâu `H` | `H` |
| Mảng tạm trong hàm | Theo bài toán con | Đếm trên các lời gọi còn sống |
| Bản sao đầu vào | Có thể là `n` phần tử mỗi bản | Tùy cách truyền và lưu |

Dùng `sizeof` theo kiểu dữ liệu thực tế khi ước lượng byte. Không giả định mọi phần tử số đều chiếm cùng dung lượng. Đối với `vector<vector<int>>`, ngoài số đầu mút còn có đối tượng quản lý cho từng vector con và dung lượng dư của chúng.

Một quy trình thực dụng:

1. **Phân tích ràng buộc:** hình dạng nào gây độ sâu lớn nhất?
2. **Viết công thức bộ nhớ đỉnh:** phần nào nhân với `H`, phần nào chỉ cấp phát một lần?
3. **Chọn thay đổi nhỏ nhất giữ đúng thuật toán:** vòng lặp, khung tường minh, thứ tự xử lý ngược, hoặc đệ quy nhánh nhỏ.
4. **Giảm dữ liệu còn sống:** bỏ sao chép không cần thiết, thu hẹp phạm vi biến tạm, tái sử dụng bộ đệm khi an toàn.
5. **Kiểm tra lại thời gian:** một cách tiết kiệm bộ nhớ có thể phải tính lại dữ liệu nhiều lần và gây TLE.
6. **Đọc kết quả chấm cùng ca tái hiện:** RE có thể do tràn stack, chỉ số sai hoặc lỗi khác; MLE không tự chỉ ra container nào gây ra.

Đưa mảng lớn ra ngoài hàm đôi khi giảm áp lực lên stack, nhưng vẫn giữ nguyên lượng dữ liệu. Đây không phải cách sửa cho một thuật toán cần bộ nhớ vượt giới hạn tổng.

## 8. Tự tạo ca kiểm thử đúng điểm yếu

Đừng chỉ dùng đầu vào ngẫu nhiên nhỏ. Đầu vào gây chiều sâu cực đại thường có cấu trúc rất đơn giản.

| Ca kiểm thử | Mục tiêu | Kết quả cần kiểm tra với bài cây con |
|---|---|---|
| Một đỉnh | Điều kiện dừng, cha của gốc | `1` |
| Đường thẳng `1-2-...-n` | Độ sâu cực đại của bản đệ quy | `n, n-1, ..., 1` |
| Hình sao, tâm là 1 | Số con lớn và danh sách chờ rộng | Gốc là `n`, các đỉnh khác là 1 |
| Cây gần cân bằng | Nhiều nhánh và bước tổng hợp | So với lời giải đơn giản trên cây nhỏ |
| Đảo thứ tự các cạnh đầu vào | Phụ thuộc ngoài ý muốn vào thứ tự kề | Kết quả không đổi |

Với cây nhỏ, có thể dùng bản đệ quy đơn giản làm lời giải đối chiếu. Chỉ chạy bản này trên kích thước đủ nhỏ để mục đích so sánh không bị che khuất bởi tràn stack.

Với cây lớn nhất hợp lệ, kiểm tra cả thời gian lẫn bộ nhớ. Duyệt không đệ quy có thể xử lý tốt đường thẳng nhưng vẫn giữ nhiều đỉnh chờ trên cây hình sao; phải tính cả hai hình dạng.

Nếu thử quicksort ở mục 5, dùng mảng tăng dần, giảm dần, toàn giá trị bằng nhau và mảng ngẫu nhiên. Đo riêng thời gian và độ sâu lớn nhất: ngăn xếp đã an toàn hơn không có nghĩa là thời gian đã tốt.

Không in toàn bộ trạng thái duyệt trên đầu vào lớn khi đo. Dữ liệu ghi log và thời gian xuất có thể làm sai lệch điều bạn đang kiểm tra.

## 9. Bài tập tự kiểm tra

### Câu hỏi

1. Một DFS trên cây có `n` đỉnh, mỗi khung chỉ giữ vài số nguyên. Đầu vào hợp lệ có cây đường thẳng. Có thể kết luận bộ nhớ phụ là `O(log n)` không?
2. Đổi DFS sang `vector<int>` làm ngăn xếp có bảo đảm bộ nhớ phụ `O(1)` không?
3. Một chuỗi `H` lời gọi cùng giữ bản sao của vector dài `n`. Phần bộ nhớ dữ liệu bản sao lớn nhất theo `n, H` là bao nhiêu?
4. Với bài cây con, tại sao duyệt ngược một thứ tự cha-trước-con là đủ, dù thứ tự ấy không phải DFS?
5. Một thuật toán chia đôi giữ vùng tạm có kích thước bằng đoạn đang xử lý trong mỗi lời gọi. Các nhánh được gọi lần lượt. Chỉ xét vùng tạm trên một đường lời gọi đang hoạt động, bộ nhớ đỉnh là `O(n)` hay `O(n log n)`?
6. Cha cần dùng lại kết quả mảng tạm sau khi con trả về. Có thể đưa ngay mảng đó thành một bộ đệm chung cho mọi lời gọi không?

### Tự đối chiếu

1. Không. Độ sâu xấu nhất là `n`, nên riêng các khung gọi đã dùng `O(n)` bộ nhớ.
2. Không. Ngăn xếp tường minh vẫn có thể giữ `O(n)` đỉnh; khác biệt là không dựa vào chuỗi call stack.
3. `O(nH)`; nếu `H = n` thì thành `O(n²)`.
4. Mọi hậu duệ đứng sau tổ tiên trong thứ tự thuận, nên đứng trước tổ tiên khi đảo lại. Các đóng góp từ con đã đầy đủ khi xử lý cha.
5. `O(n)`, vì `n + n/2 + n/4 + ... < 2n`. Cần tính thêm những vùng còn sống khác nếu cài đặt thực tế có chúng.
6. Chưa thể kết luận. Phải bảo toàn dữ liệu cha còn cần: lưu kết quả cần thiết, chia vùng không chồng nhau, hoặc đổi thứ tự xử lý trước khi dùng chung.

## 10. Checklist trước khi nộp

- [ ] Đã xét hình dạng đầu vào làm độ sâu lớn nhất.
- [ ] Không dựa vào một ngưỡng đệ quy an toàn chưa được kiểm chứng.
- [ ] Nếu bỏ đệ quy, vẫn giữ đúng thao tác trước và sau khi xử lý con.
- [ ] Không truyền container lớn bằng giá trị khi chỉ cần đọc hoặc sửa chung.
- [ ] Đã tính các vùng tạm còn sống đồng thời, không chỉ kích thước một hàm.
- [ ] Không nhầm `clear()` với giải phóng dung lượng, hoặc `reserve()` với tạo phần tử.
- [ ] Bộ đệm dùng chung không ghi đè trạng thái còn cần.
- [ ] Đã thử ca nhỏ nhất, cấu trúc sâu nhất và cấu trúc có nhiều nhánh.
- [ ] Đã kiểm tra lại thời gian sau thay đổi bộ nhớ.

**Điểm chốt:** kiểm soát tài nguyên bằng độ sâu của chuỗi công việc và vòng đời của dữ liệu. Một lời giải tốt không chỉ có độ phức tạp tổng quát phù hợp; nó còn tránh giữ những khung gọi và bản sao không cần thiết ở thời điểm bộ nhớ cao nhất.

