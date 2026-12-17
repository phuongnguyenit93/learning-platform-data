# Thay đổi biểu diễn trạng thái để giảm bộ nhớ

Trong lập trình thi đấu, một thuật toán có thể đúng và đủ nhanh nhưng vẫn bị **Memory Limit Exceeded (MLE)** vì mỗi trạng thái được lưu quá tốn chỗ. Cách khắc phục hiệu quả thường không phải đổi máy hay chuyển mảng từ stack sang vùng nhớ toàn cục, mà là thay đổi **thông tin nào cần lưu, lưu trong bao lâu và mã hóa bằng bao nhiêu bit**.

Bài này tập trung vào việc giữ nguyên ý nghĩa lời giải trong khi thay đổi biểu diễn trạng thái. Hai ví dụ xuyên suốt là quy hoạch động ba lô 0/1 và kiểm tra tổng tập con.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn có thể:

- Ước lượng dung lượng của một bảng trạng thái trước khi cài đặt.
- Bỏ chiều chỉ dùng để phân biệt các lớp tính toán đã hết vai trò.
- Nén trạng thái đúng/sai thành bit mà không biến đổi sai phép chuyển.
- Phân biệt khi nào nên dùng mảng đặc, tập trạng thái thưa hoặc mã hóa trạng thái bằng số nguyên.
- Kiểm tra việc giảm bộ nhớ có làm mất thông tin truy vết, làm sai thứ tự cập nhật hoặc tăng thời gian quá mức hay không.

Kiến thức cần có: mảng, vòng lặp, độ phức tạp, quy hoạch động cơ bản và phép toán bit. Các đoạn mã sử dụng C++17.

## 2. Tính bộ nhớ từ trạng thái, không chỉ từ kích thước đầu vào

Với mảng đặc có \(N\) phần tử, mỗi phần tử \(b\) byte:

\[
M = N \times b.
\]

Với nhiều chiều, \(N\) là tích số phần tử của các chiều, kể cả phần tử biên. Ví dụ, chỉ số từ \(0\) đến \(W\) cần \(W+1\) phần tử.

Trong bài này:

\[
1\ \text{MiB} = 2^{20}\ \text{byte}.
\]

Hãy kiểm tra cách hệ thống chấm diễn giải đơn vị giới hạn bộ nhớ nếu đề hoặc nền tảng có quy định riêng.

### Ví dụ ngân sách

Xét ba lô với \(n=200\), \(W=200\,000\). Mỗi giá trị DP được lưu bằng số nguyên 64 bit, tức 8 byte:

| Biểu diễn | Dung lượng phần dữ liệu |
|---|---:|
| Bảng \((n+1)\times(W+1)\) | 321.601.608 byte, khoảng 306,70 MiB |
| Hai hàng \(2\times(W+1)\) | 3.200.016 byte, khoảng 3,05 MiB |
| Một hàng \(W+1\) | 1.600.008 byte, khoảng 1,53 MiB |

Nếu giới hạn là 64 MiB, bảng đầy đủ rõ ràng không phù hợp. Một hàng DP còn để lại nhiều khoảng trống cho dữ liệu đầu vào và phần còn lại của chương trình.

Những con số trên **chỉ là phần dữ liệu**, chưa phải bộ nhớ đỉnh của cả tiến trình. Còn phải tính đến:

- Dữ liệu đầu vào được giữ lại.
- Hàng đợi, ngăn xếp, bảng băm, thông tin truy vết.
- Phần dung lượng được cấp phát dư và metadata của container.
- Hai biểu diễn cùng tồn tại trong lúc chuyển đổi hoặc sao chép.
- Bộ nhớ đệ quy và các vùng nhớ phụ khác.

Đổi một mảng lớn từ biến cục bộ sang biến toàn cục có thể tránh tràn stack, nhưng không làm số byte dữ liệu của mảng nhỏ đi.

## 3. Nguyên tắc: giảm cách lưu, không làm mất ý nghĩa cần thiết

Một trạng thái thường chứa cả thông tin thiết yếu lẫn thông tin có thể suy ra hoặc không còn cần nữa. Trước khi nén, hãy trả lời ba câu hỏi:

1. **Kết quả cần xuất là gì?** Chỉ giá trị tối ưu, tính khả thi, số cách hay cả một lời giải cụ thể?
2. **Phép chuyển tiếp theo cần đọc gì?** Lớp trước, mọi lớp trước hay chỉ một tập nhỏ trạng thái?
3. **Hai trạng thái trông giống nhau có thực sự thay thế nhau được không?** Chúng phải có đủ thông tin để quyết định mọi bước tiếp theo.

Ví dụ, với bài kiểm tra tổng tập con, trạng thái “tổng 12 đạt được” chỉ cần một bit. Nhưng nếu đề hỏi có bao nhiêu tập con đạt tổng 12, một bit không thể thay thế số đếm.

Tương tự, lưu giá trị tối ưu sau mỗi vòng không đồng nghĩa với còn đủ thông tin để truy lại các lựa chọn đã tạo ra giá trị đó.

> Chỉ bỏ dữ liệu khi bạn giải thích được vì sao mọi phép chuyển và mọi kết quả cần xuất vẫn xác định được từ dữ liệu còn lại.

## 4. Bỏ chiều lịch sử: từ DP hai chiều xuống một chiều

### 4.1. Bài toán ba lô 0/1

Có \(n\) đồ vật. Đồ vật \(i\) có trọng lượng nguyên dương \(w_i\), giá trị không âm \(v_i\). Mỗi đồ vật được lấy nhiều nhất một lần. Chọn các đồ vật có tổng trọng lượng không vượt quá \(W\), sao cho tổng giá trị lớn nhất.

Đặt:

\[
dp[i][c] = \text{giá trị lớn nhất khi dùng } i \text{ đồ vật đầu, sức chứa tối đa } c.
\]

Điều kiện đầu:

\[
dp[0][c]=0.
\]

Công thức:

\[
dp[i][c] =
\begin{cases}
dp[i-1][c], & c < w_i,\\
\max(dp[i-1][c],\ dp[i-1][c-w_i]+v_i), & c\ge w_i.
\end{cases}
\]

Hàng \(i\) chỉ phụ thuộc hàng \(i-1\). Khi đã tính xong hàng \(i\), các hàng trước \(i-1\) không còn cần cho việc tìm giá trị tối ưu cuối cùng.

### 4.2. Hai hàng: tách rõ dữ liệu cũ và mới

Có thể giữ hai mảng:

- `prev[c]`: kết quả sau các đồ vật trước.
- `cur[c]`: kết quả sau khi xét đồ vật hiện tại.

Mỗi vòng phải gán đủ giá trị cho `cur` trước khi đổi vai trò hai mảng. Không được để ô không cập nhật mang dữ liệu sót từ vòng cũ.

Cách này dùng \(O(W)\) bộ nhớ và khá dễ kiểm chứng vì nguồn đọc, đích ghi tách biệt. Nếu phép chuyển khó cập nhật tại chỗ, hai lớp thường là lựa chọn an toàn hơn việc cố ép xuống một lớp.

### 4.3. Một hàng: thứ tự cập nhật thay cho chiều bị bỏ

Gộp hai hàng thành một mảng `dp[c]`. Cập nhật sức chứa **giảm dần**:

```cpp
for (int c = W; c >= w; --c) {
    dp[c] = max(dp[c], dp[c - w] + v);
}
```

Vì \(w>0\), chỉ số \(c-w\) nhỏ hơn \(c\). Khi đi từ phải sang trái, ô `dp[c-w]` chưa bị đồ vật hiện tại sửa đổi, nên nó vẫn thuộc lớp trước.

**Bất biến trước khi cập nhật ô \(c\):**

- Các ô có chỉ số lớn hơn \(c\) đã thuộc lớp hiện tại.
- Các ô có chỉ số không vượt quá \(c\) vẫn thuộc lớp trước.
- Cả `dp[c]` và `dp[c-w]` được đọc theo đúng công thức hai chiều.

Vậy chiều “số đồ vật đã xét” không biến mất khỏi thuật toán. Nó được thể hiện qua vòng lặp ngoài và thời điểm các ô bị ghi đè, thay vì được lưu thành một chiều của mảng.

### 4.4. Vì sao đi tăng dần lại sai?

Chỉ có một đồ vật: trọng lượng 2, giá trị 3; sức chứa \(W=4\).

Nếu đi tăng dần:

- Tại `c = 2`, gán `dp[2] = 3`.
- Tại `c = 4`, đọc `dp[2] = 3` vừa được cập nhật, rồi gán `dp[4] = 6`.

Đồ vật đã bị lấy hai lần. Kết quả đúng là 3.

Đi tăng dần có thể phù hợp với một số công thức ba lô không giới hạn số lần lấy, nhưng không đúng với bài 0/1 ở đây. Không chọn chiều vòng lặp theo thói quen; hãy xác định mỗi ô nguồn phải thuộc lớp cũ hay lớp mới.

### 4.5. Chương trình hoàn chỉnh

Giả sử \(n\le200\), \(W\le200\,000\), \(1\le w_i\), \(0\le v_i\le10^9\). Tổng giá trị có thể vượt số nguyên 32 bit có dấu nên dùng `long long`.

Đầu vào: dòng đầu chứa `n W`; mỗi dòng tiếp theo chứa `w_i v_i`. Đầu ra: giá trị lớn nhất.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, W;
    cin >> n >> W;

    vector<long long> dp(W + 1, 0);

    for (int i = 0; i < n; ++i) {
        int w;
        long long v;
        cin >> w >> v;

        for (int c = W; c >= w; --c) {
            dp[c] = max(dp[c], dp[c - w] + v);
        }
    }

    cout << dp[W] << '\n';
}
```

Đọc và xử lý ngay mỗi đồ vật giúp không cần giữ cả danh sách đồ vật. Điều này hợp lệ vì bài chỉ yêu cầu giá trị tối ưu, không yêu cầu sắp xếp hay xử lý lại đầu vào.

- Thời gian: \(O(nW)\).
- Bộ nhớ DP: \(O(W)\).
- Với giới hạn ví dụ, có tối đa khoảng 40 triệu lượt xét ô. Giảm bộ nhớ **không tự chứng minh** thời gian sẽ đạt giới hạn của mọi hệ thống chấm.

### 4.6. Hai giới hạn quan trọng

**Nếu phải đạt trọng lượng đúng bằng \(W\):** Khởi tạo mọi ô bằng 0 sẽ sai, vì nó coi mọi trọng lượng đều đạt được. Cần chỉ đặt `dp[0] = 0`, còn lại là trạng thái không đạt được. Khi dùng giá trị âm rất nhỏ làm sentinel, phải kiểm tra ô nguồn có hợp lệ trước khi cộng giá trị.

**Nếu phải in các đồ vật đã chọn:** Mảng một chiều cuối cùng thường không đủ. Một mảng “cha” bị ghi đè theo sức chứa có thể trỏ đến một phiên bản trạng thái khác với phiên bản lúc cập nhật. Cần thiết kế truy vết riêng, lưu lịch sử có kiểm soát hoặc tái tính toán theo một chiến lược đã chứng minh đúng. Đừng cộng thêm bảng truy vết \(O(nW)\) rồi vẫn tuyên bố cả lời giải chỉ dùng \(O(W)\) bộ nhớ.

## 5. Đổi trạng thái đúng/sai thành bit

### 5.1. Khi mỗi trạng thái chỉ có hai giá trị

Xét bài tổng tập con: cho các số nguyên không âm \(a_i\), mỗi số được dùng nhiều nhất một lần; hỏi có thể chọn một tập con có tổng bằng \(S\) hay không.

Trạng thái:

\[
reachable[s] = \text{có thể tạo tổng } s.
\]

Một mảng byte lưu giá trị 0 hoặc 1 dùng 8 bit cho một thông tin chỉ cần 1 bit. Với \(S=10\,000\,000\):

| Biểu diễn | Dung lượng dữ liệu |
|---|---:|
| Một số nguyên 32 bit cho mỗi tổng | 40.000.004 byte, khoảng 38,15 MiB |
| Một byte cho mỗi tổng | 10.000.001 byte, khoảng 9,54 MiB |
| Các từ 64 bit chứa bit | 1.250.008 byte, khoảng 1,19 MiB |

Số từ 64 bit cần dùng là:

\[
\left\lceil\frac{S+1}{64}\right\rceil.
\]

Không dùng \((S+1)/64\) với phép chia nguyên rồi quên làm tròn lên.

### 5.2. Phép chuyển cũng phải đổi cách biểu diễn

Gọi \(B\) là dãy bit, bit \(s\) biểu diễn `reachable[s]`. Ban đầu chỉ tổng 0 đạt được:

\[
B_0=1.
\]

Với số \(a\):

\[
B_{\text{mới}} = B_{\text{cũ}}\ \text{OR}\ (B_{\text{cũ}}\ll a).
\]

Giải thích:

- Giữ nguyên bit cũ: không chọn \(a\).
- Dịch trái \(a\) bit: chọn \(a\), tổng cũ \(s\) trở thành \(s+a\).
- OR hai tập khả năng lại.

Công thức chỉ đúng nếu phần dịch sử dụng dữ liệu của **trước khi xét số hiện tại**. Tương tự ba lô 0/1, cập nhật tại chỗ cần xử lý từ lớn xuống nhỏ.

Vì \(a_i\ge0\), tổng đã lớn hơn \(S\) không thể giảm về \(S\) bằng các số còn lại. Vì vậy, chỉ giữ các bit từ 0 đến \(S\) là hợp lệ. Nếu cho phép số âm, lập luận này không còn đúng.

### 5.3. Cài đặt bằng các từ 64 bit

C++17 có `std::bitset<N>` khi số bit được xác định lúc biên dịch. Khi giới hạn cần lấy từ đầu vào, có thể tự lưu bằng `vector<uint64_t>`.

Chương trình sau đọc `n S`, rồi \(n\) số nguyên không âm; in `YES` nếu tạo được tổng \(S\), ngược lại in `NO`. Giả sử \(0\le S\le10^7\) và mỗi số đầu vào vừa kiểu `int`.

```cpp
#include <cstdint>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, S;
    cin >> n >> S;

    const int last = S / 64;
    vector<uint64_t> bits(last + 1, 0);
    bits[0] = 1; // Tong 0 luon dat duoc.

    for (int i = 0; i < n; ++i) {
        int a;
        cin >> a;

        // So 0 khong tao tong moi. So lon hon S khong can chon.
        if (a == 0 || a > S) continue;

        const int wordShift = a / 64;
        const int offset = a % 64;

        for (int d = last; d >= wordShift; --d) {
            const int src = d - wordShift;
            uint64_t shifted = bits[src] << offset;

            if (offset != 0 && src > 0) {
                shifted |= bits[src - 1] >> (64 - offset);
            }

            bits[d] |= shifted;
        }

        // Xoa cac bit nam ngoai mien tong [0, S].
        const int validBits = (S % 64) + 1;
        if (validBits < 64) {
            bits[last] &= (uint64_t{1} << validBits) - 1;
        }
    }

    const bool possible = ((bits[S / 64] >> (S % 64)) & 1) != 0;
    cout << (possible ? "YES" : "NO") << '\n';
}
```

Mỗi lần dịch có hai phần:

1. `wordShift`: số từ 64 bit dịch nguyên.
2. `offset`: số bit dịch thêm bên trong mỗi từ.

Bit của từ đích có thể đến từ hai từ nguồn liền nhau. Nhánh `offset != 0` không chỉ để tối ưu: dịch một số nguyên 64 bit đi đúng 64 bit là thao tác không hợp lệ trong C++.

Khi `wordShift == 0`, từ nguồn có thể chính là từ đích. Biến `shifted` được tính từ giá trị cũ trước câu lệnh OR ghi vào từ đích. Từ nguồn thấp hơn chưa bị sửa vì vòng lặp đang đi giảm dần.

Chi phí:

- Bộ nhớ: \(O(\lceil(S+1)/64\rceil)\) từ máy.
- Thời gian xấu nhất: \(O(n\lceil(S+1)/64\rceil)\) phép xử lý từ máy.

Đây vừa là nén bộ nhớ vừa xử lý song song nhiều trạng thái bằng phép toán bit. Tuy nhiên, vẫn phải đối chiếu \(n\) và \(S\) với thời gian cho phép.

### 5.4. Không áp dụng máy móc

- OR biểu diễn “có ít nhất một cách”, không biểu diễn phép cộng số cách.
- Một bit không lưu được số đồ vật ít nhất để đạt một tổng.
- Một bit không lưu được giá trị tối ưu của tổng đó.
- `vector<bool>` là một chuyên biệt hóa của thư viện C++, không có hành vi tham chiếu giống `vector<char>`. Nó có thể hữu ích cho cờ, nhưng các phép dịch toàn bộ tập trạng thái không được cung cấp như trong `bitset`.
- Khi tự đóng gói bit, phải quản lý phần từ cuối, kiểu không dấu và số bit dịch.

## 6. Mã hóa một trạng thái hợp thành bằng chỉ số nguyên

Trạng thái không nhất thiết phải là một đối tượng chứa nhiều trường. Nếu mỗi trường thuộc một miền hữu hạn, có thể mã hóa cả bộ thành một chỉ số duy nhất.

Ví dụ, tìm đường trên lưới \(R\times C\), tại mỗi ô có thể đang giữ một tập trong \(K\) loại chìa khóa. Trạng thái là:

\[
(r,c,mask),\quad 0\le mask<2^K.
\]

Đặt \(Q=2^K\). Một cách mã hóa:

\[
id=((r\times C)+c)\times Q+mask.
\]

Giải mã:

\[
mask=id\bmod Q,\quad
cell=\lfloor id/Q\rfloor,\quad
r=\lfloor cell/C\rfloor,\quad c=cell\bmod C.
\]

Vì biết rõ miền giá trị, mỗi bộ trạng thái có một chỉ số khác nhau. Bạn có thể:

- Lưu `visited[id]` bằng bit thay vì một đối tượng trạng thái trong tập.
- Lưu `id` trong hàng đợi, rồi giải mã khi lấy ra.
- Tránh tạo nhiều container nhỏ cho từng hàng hoặc từng ô.

**Điều kiện bắt buộc:** Phải tính giới hạn lớn nhất của \(R\times C\times Q\), dùng kiểu đủ rộng trong phép nhân trung gian và bảo đảm chỉ số phù hợp với bộ nhớ thực tế.

Đặc biệt, đừng bỏ `mask` và chỉ đánh dấu ô \((r,c)\) đã thăm. Đến cùng một ô với các bộ chìa khóa khác nhau có thể mở ra các đường đi khác nhau. Đó là mất trạng thái cần thiết, không phải nén biểu diễn.

### Cẩn thận với bộ nhớ ngoài mảng đánh dấu

Nếu \(R\times C=250\,000\), \(K=6\), có 16 triệu trạng thái:

- Cờ một byte cho mỗi trạng thái cần khoảng 15,26 MiB.
- Cờ một bit cần khoảng 1,91 MiB.
- Chỉ riêng 16 triệu mã trạng thái 32 bit đã cần khoảng 61,04 MiB.

Số phần tử hàng đợi đồng thời có thể nhỏ hơn nhiều tùy đồ thị và cách duyệt, nhưng không được mặc định là nhỏ mà không có căn cứ. Đổi `visited` sang bit chưa chắc đủ để vượt giới hạn bộ nhớ nếu hàng đợi hoặc mảng khoảng cách vẫn lớn.

## 7. Đổi miền trạng thái: mảng đặc hay tập thưa?

Nén bit phù hợp khi miền chỉ số tương đối nhỏ hoặc phần lớn miền đều được sử dụng. Nếu miền giá trị rất lớn nhưng ít trạng thái thực sự xuất hiện, cách lưu thưa có thể phù hợp hơn.

### 7.1. Mảng đặc

Lưu toàn bộ miền \(0\ldots U\).

Ưu điểm:

- Truy cập trực tiếp, ít metadata.
- Các ô liên tiếp có tính cục bộ bộ nhớ tốt.
- Chi phí mỗi trạng thái dễ tính.

Nhược điểm: vẫn cấp phát cho các trạng thái không bao giờ đạt được.

### 7.2. Tập trạng thái đạt được

Chỉ giữ \(k\) trạng thái đang có, chẳng hạn trong vector đã sắp xếp hoặc bảng băm.

Ưu điểm: không cấp phát toàn bộ miền lớn.

Nhược điểm:

- Một phần tử bảng băm thường tốn nhiều hơn kích thước khóa, do metadata, bucket và cấp phát.
- Tập đạt được có thể tăng nhanh ở các bước sau.
- Hợp nhất, sắp xếp và loại trùng có chi phí thời gian.
- Tạo tập mới trong khi vẫn giữ tập cũ làm tăng bộ nhớ đỉnh.

Với tổng tập con, số tổng phân biệt sau \(i\) số có thể tới \(\min(2^i,S+1)\). Vì vậy, chỉ dùng tập thưa khi có căn cứ về số trạng thái đạt được hoặc đã chấp nhận được giới hạn xấu nhất. “Ban đầu ít trạng thái” không phải bằng chứng đủ.

### 7.3. Nén tọa độ không tự làm mất một miền chuyển trạng thái

Nếu chỉ quan tâm các nhãn đã xuất hiện và các phép toán dùng thứ tự hoặc tính bằng nhau, có thể ánh xạ chúng vào các chỉ số liên tiếp.

Nhưng trong DP tổng:

\[
s\longrightarrow s+a,
\]

không thể thay \(s\) và \(a\) bằng thứ hạng rồi cộng các thứ hạng. Ánh xạ nén không bảo toàn phép cộng. Bạn vẫn cần tính tổng thật và ánh xạ tổng đó về chỉ số nếu nó thuộc tập trạng thái đã được chuẩn bị đúng.

Tương tự, nén tọa độ hình học không bảo toàn khoảng cách nếu không giữ và sử dụng giá trị tọa độ gốc.

### 7.4. Loại trạng thái bị trội chỉ khi có chứng minh

Trong ba lô tối đa giá trị với giới hạn trọng lượng, sau **cùng một số đồ vật đã xét**, trạng thái A có:

\[
weight_A\le weight_B,\qquad value_A\ge value_B.
\]

Nếu các lựa chọn còn lại giống nhau, mọi phần chọn thêm khả thi từ B cũng khả thi từ A, và kết quả từ A không kém hơn. B có thể bị loại khi mục tiêu chỉ là giá trị tối ưu.

Điều kiện “cùng các lựa chọn còn lại” rất quan trọng. Hai trạng thái đã dùng những tập đồ vật khác nhau nhưng không có cùng ranh giới xử lý chưa chắc thay thế được nhau. Ngoài ra, nếu yêu cầu đếm mọi cách, loại trạng thái bị trội theo giá trị có thể phá hủy đáp án.

Đây là giảm số trạng thái cần giữ dựa trên ý nghĩa bài toán, không phải một quy tắc áp dụng cho mọi cặp số.

## 8. Chọn kiểu và bố trí dữ liệu sau khi đã chọn đúng trạng thái

### 8.1. Kiểu nhỏ phải chứa được toàn bộ miền giá trị

Một vài quy tắc thực hành:

- Chỉ số tối đa và số lượng trạng thái là hai đại lượng khác nhau. Miền 0 đến 65.535 có 65.536 trạng thái.
- Nếu dùng một giá trị làm sentinel, phải dành chỗ cho giá trị đó ngoài miền hợp lệ.
- Tổng của nhiều giá trị nhỏ có thể vượt kiểu của từng giá trị.
- Phép nhân tính số ô phải được mở rộng kiểu **trước khi nhân**, không phải chỉ gán kết quả đã tràn vào biến lớn hơn.
- Vòng lặp giảm dần có thể sai nếu dùng kiểu không dấu và trông chờ chỉ số đi xuống dưới 0.

Ví dụ, nếu khoảng cách chỉ trong \(0\ldots60\,000\), `uint16_t` có thể chứa các khoảng cách và sentinel 65.535. Nếu khoảng cách hợp lệ có thể bằng 65.535 thì sentinel đó không còn phân biệt được trạng thái chưa thăm.

Trong mã C++, có thể dùng các kiểu có độ rộng xác định từ `<cstdint>` để thể hiện rõ ý định. Luôn kiểm tra tính khả dụng và kích thước kiểu theo môi trường biên dịch được dùng.

### 8.2. Mảng phẳng và cấu trúc có metadata

Một mảng phẳng:

```cpp
vector<int> dp(rows * cols);
```

có thể tránh metadata và nhiều lần cấp phát của `vector<vector<int>>`. Khi kích thước lớn, hãy tính tích bằng kiểu đủ rộng, chẳng hạn `size_t`, và kiểm tra ngân sách trước khi cấp phát.

Tuy nhiên, đổi từ nhiều mảng con sang mảng phẳng không thay đổi số ô cần lưu. Nếu bảng DP chính đã vượt giới hạn gấp nhiều lần, chỉ thay bố trí thường không giải quyết được vấn đề.

Một `struct` cũng có thể chứa phần đệm để căn chỉnh. Không cộng nhẩm kích thước các trường rồi khẳng định đó là `sizeof(struct)`. Khi mỗi trạng thái chỉ cần một mã số hoặc một bit, thay đổi cách biểu diễn thường có tác động lớn hơn việc sắp lại vài trường.

## 9. Quy trình lựa chọn biểu diễn

Áp dụng theo thứ tự sau để tránh tối ưu sai chỗ:

1. **Viết trạng thái và kết quả cần xuất.** Nêu rõ ý nghĩa từng chiều.
2. **Tính số byte của lời giải trực tiếp.** Bao gồm phần truy vết, container phụ và bộ nhớ đỉnh.
3. **Vẽ phụ thuộc giữa các lớp.** Chiều nào chỉ là lịch sử có thể bị ghi đè?
4. **Chọn thứ tự cập nhật.** Mỗi ô nguồn phải thuộc lớp cũ hay lớp mới?
5. **Kiểm tra miền giá trị.** Cần một bit, một số nhỏ, một số lớn hay cả một đối tượng?
6. **Xem độ dày của miền trạng thái.** Mảng đặc hay tập thưa có giới hạn tốt hơn?
7. **Chứng minh không mất thông tin.** Đặc biệt với truy vết, đếm cách và tính khả thi chính xác.
8. **Đánh giá lại thời gian.** Bộ nhớ nhỏ hơn không tự loại bỏ số phép chuyển quá lớn.

| Đặc điểm bài toán | Biểu diễn đáng cân nhắc | Điều phải kiểm tra |
|---|---|---|
| DP chỉ đọc lớp ngay trước | Hai lớp luân phiên | Mỗi ô đích được gán đủ |
| DP có thể ghi đè nguồn đúng thứ tự | Một lớp | Nguồn cũ hay nguồn mới |
| Mỗi trạng thái chỉ đúng/sai | Bitset hoặc từ bit | Phép chuyển có biểu diễn bằng bit được không |
| Miền cực lớn, số trạng thái đạt được ít | Vector/tập/bảng băm thưa | Sự tăng trưởng và overhead |
| Trạng thái là bộ các trường hữu hạn | Mã số nguyên | Ánh xạ một-một, tràn chỉ số |
| Giá trị có miền hẹp đã chứng minh | Kiểu số nhỏ hơn | Sentinel và phép tính trung gian |

## 10. Kiểm thử nhắm vào lỗi do nén

Không chỉ kiểm tra đáp án trên ví dụ đề bài. Hãy tạo các ca phân biệt biểu diễn đúng và sai.

### Ba lô một chiều

- Một đồ vật \((w,v)=(2,3)\), \(W=4\): đáp án 3, bắt lỗi lấy lại đồ vật.
- \(W=0\), mọi trọng lượng dương: đáp án 0.
- Mọi đồ vật nặng hơn \(W\): đáp án 0.
- Nhiều đồ vật cùng trọng lượng: vẫn là các đồ vật riêng, mỗi đồ vật được chọn một lần.
- Tổng giá trị lớn hơn \(2^{31}-1\): bắt lỗi dùng số nguyên có dấu 32 bit cho đáp án.
- Bài yêu cầu trọng lượng chính xác nhưng không có cách đạt: phải phân biệt với giá trị tối ưu bằng 0.

### Tổng tập con đóng gói bit

- \(S=0\): luôn có tập rỗng.
- Một số 2, \(S=4\): `NO`, bắt lỗi cập nhật tái sử dụng số hiện tại.
- \(S=63,64,65\): kiểm tra ranh giới giữa hai từ.
- Một số 64, \(S=64\): `YES`, kiểm tra `offset=0`.
- Một số 65, \(S=65\): `YES`, kiểm tra dịch nguyên từ và phần dư.
- Các số 63 và 2, \(S=65\): `YES`, kiểm tra bit đi qua ranh giới từ.
- Số 0 hoặc số lớn hơn \(S\): không được tạo tổng dương giả.
- Miền số bit không chia hết cho 64: kiểm tra cách xử lý từ cuối.

Một cách tự kiểm tra khi luyện tập là giữ lời giải trực tiếp làm đối chứng trên đầu vào nhỏ: so sánh DP hai chiều với một chiều, hoặc mảng đúng/sai với dãy bit. Với \(n\) nhỏ, còn có thể liệt kê mọi tập con để có đáp án độc lập. Khi nộp, chỉ giữ các cấu trúc cần thiết cho lời giải cuối.

## 11. Bài tập tự luyện

### Bài 1: Giảm bộ nhớ có đủ chưa?

Một DP có \(1.001\) lớp và \(100.001\) trạng thái mỗi lớp. Mỗi ô là số nguyên 64 bit. Lớp hiện tại chỉ đọc lớp ngay trước. Đề chỉ yêu cầu một giá trị cuối cùng.

1. Tính dung lượng dữ liệu của toàn bảng và của hai hàng.
2. Có thể kết luận ngay rằng một hàng luôn đúng không?
3. Nếu mỗi lớp phải chuyển từ mọi trạng thái sang mọi trạng thái khác, giảm bộ nhớ có đủ bảo đảm chạy nhanh không?

### Bài 2: Bit có thay được số nguyên?

Bạn đang dùng `dp[s]` để lưu số lượng phần tử ít nhất cần chọn để tạo tổng đúng bằng \(s\). Một bạn đề xuất thay mỗi ô bằng một bit vì “chỉ cần biết tổng đó có đạt được”.

Hãy chỉ ra thông tin bị mất và loại yêu cầu đầu ra nào mới phù hợp với đề xuất đó.

### Bài 3: Nén trạng thái tìm đường

Trạng thái là \((r,c,mask)\), nhưng chương trình chỉ đánh dấu `visited[r][c]` để giảm bộ nhớ.

1. Vì sao hai lần đến cùng ô có thể không thay thế được nhau?
2. Đề xuất biểu diễn vẫn giữ đủ thông tin mà giảm số byte cho cờ đã thăm.
3. Ngoài cờ đã thăm, cần ước lượng cấu trúc nào trước khi kết luận lời giải đạt giới hạn bộ nhớ?

### Gợi ý đối chiếu

**Bài 1:**

- Toàn bảng: \(1.001\times100.001\times8=800.808.008\) byte, khoảng 763,71 MiB.
- Hai hàng: \(2\times100.001\times8=1.600.016\) byte, khoảng 1,53 MiB.
- Chưa thể kết luận một hàng đúng: phải biết các chỉ số nguồn và có thứ tự ghi đè an toàn hay không.
- Nếu mỗi lớp xét mọi cặp trạng thái thì thời gian vẫn là \(O(LW^2)\), dù bộ nhớ chỉ còn \(O(W)\).

**Bài 2:** Bit chỉ giữ tính khả thi, không phân biệt cần 1 phần tử hay 10 phần tử. Đề xuất phù hợp nếu chỉ hỏi có tồn tại cách chọn hay không, không phù hợp với mục tiêu tối thiểu số lượng.

**Bài 3:** Bộ chìa khóa khác nhau có thể dẫn đến các bước tiếp theo khác nhau. Mã hóa đầy đủ \((r,c,mask)\) thành chỉ số rồi dùng một bit cho mỗi trạng thái là một cách giảm dung lượng cờ. Cần tính thêm hàng đợi, mảng khoảng cách, dữ liệu lưới và truy vết nếu có.

## 12. Kết luận

Giảm bộ nhớ bằng thay đổi biểu diễn có ba hướng chính:

- **Không giữ quá khứ không còn cần thiết:** giảm chiều lịch sử bằng lớp luân phiên hoặc cập nhật tại chỗ có chứng minh.
- **Không dành quá nhiều bit cho một giá trị:** đóng gói cờ, chọn kiểu theo miền giá trị và mã hóa trạng thái hợp thành.
- **Không giữ mọi phần tử của một miền không cần thiết:** dùng tập thưa hoặc loại trạng thái có chứng minh.

Một biểu diễn tốt không chỉ nhỏ. Nó còn giữ đủ thông tin để phép chuyển đúng, đáp ứng đầu ra và chạy trong giới hạn thời gian của bài.
