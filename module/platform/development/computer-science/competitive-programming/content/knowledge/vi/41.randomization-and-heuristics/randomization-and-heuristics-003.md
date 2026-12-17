# Phân tích xác suất sai và khả năng lặp lại của kết quả

Trong lập trình thi đấu, một lời giải dùng ngẫu nhiên không chỉ cần chạy nhanh trên vài bộ dữ liệu. Ta phải trả lời được hai câu hỏi độc lập:

1. Với một đầu vào hợp lệ đã cố định, xác suất lời giải trả kết quả sai là bao nhiêu?
2. Nếu lần chạy đó sai hoặc quá chậm, làm thế nào tái hiện chính xác để tìm nguyên nhân?

Bài học này trình bày cách xây dựng cận xác suất, phân bổ rủi ro cho nhiều truy vấn, lặp để giảm sai số và tổ chức thử nghiệm có thể chạy lại. Trọng tâm là lời giải trong giới hạn thời gian, bộ nhớ và quy tắc của hệ thống chấm, không phải dùng ngẫu nhiên để thay thế chứng minh.

## 1. Phân biệt các loại bảo đảm

| Kiểu lời giải | Điều được bảo đảm | Điều còn ngẫu nhiên hoặc chưa bảo đảm |
| --- | --- | --- |
| Tất định chính xác | Đúng trên mọi đầu vào hợp lệ, nếu cài đặt đúng | Không có lựa chọn ngẫu nhiên |
| Las Vegas | Mọi kết quả được trả về đều đúng | Thời gian chạy có thể thay đổi theo lựa chọn ngẫu nhiên |
| Monte Carlo | Thời gian hoặc số bước được khống chế theo thiết kế | Có xác suất trả kết quả sai |
| Heuristic | Có thể tìm được nghiệm hợp lệ hoặc nghiệm tốt trong thực nghiệm | Không mặc nhiên có cận sai số hay bảo đảm đạt tối ưu |

Ví dụ, thuật toán luôn kiểm tra một chứng chỉ trước khi trả lời có thể tránh trả lời sai. Nhưng nếu nó lặp cho đến khi tìm thấy chứng chỉ, thời gian hoàn thành vẫn cần được phân tích. Dừng sau một số lần thử rồi kết luận “không tồn tại” có thể biến cách làm đó thành Monte Carlo.

Với một heuristic tìm kiếm, cần phân biệt thêm:

- **Tính hợp lệ:** nghiệm có thỏa mọi ràng buộc không? Có thể có bộ kiểm tra chính xác.
- **Chất lượng:** giá trị mục tiêu có đủ tốt không?
- **Tính tối ưu:** có chứng minh không thể tìm được nghiệm tốt hơn không?

Kiểm tra chính xác tính hợp lệ không chứng minh chất lượng hoặc tính tối ưu. Lặp heuristic nhiều lần và giữ nghiệm tốt nhất cũng chưa tự tạo ra một cận xác suất.

## 2. Xác định rõ không gian ngẫu nhiên

Gọi đầu vào là $x$, kết quả đúng là $f(x)$ và chuỗi lựa chọn ngẫu nhiên là $R$. Một phát biểu sai số có ý nghĩa thường có dạng:

$$
\forall x\text{ hợp lệ},\qquad
\Pr_R[A(x;R)\ne f(x)]\le p.
$$

Đầu vào được cố định trước; xác suất nằm ở các lựa chọn ngẫu nhiên bên trong thuật toán. Điều này khác với phát biểu “đúng trên 99,9% dữ liệu sinh ngẫu nhiên”, vốn chỉ nói về phân phối dữ liệu thử đã chọn.

### Những điều phải ghi ra trước khi tính

- Sự kiện thất bại cụ thể là gì: trả sai, bỏ sót nghiệm, không đạt điểm mục tiêu hay vượt thời gian?
- Biến nào được lấy ngẫu nhiên và phân phối của nó là gì?
- Đầu vào có thể được chọn sau khi biết seed hoặc các lựa chọn ngẫu nhiên không?
- Các lượt thử có độc lập, hoặc có một cận xác suất có điều kiện đủ mạnh không?
- Có bao nhiêu cơ hội thất bại trong toàn bộ một lần chạy?

Đối với bộ sinh giả ngẫu nhiên, một seed và một trạng thái cố định tạo ra một chuỗi cố định. Phân tích toán học thường giả sử các mẫu độc lập, đều; khi cài đặt, ta dùng bộ sinh đủ phù hợp để mô phỏng mô hình đó. Cận lý thuyết không phải là lời bảo đảm chống một đối thủ biết trước toàn bộ chuỗi của một bộ sinh không dùng cho bảo mật.

## 3. Sai một phía và sai hai phía

### 3.1. Sai một phía

Giả sử bài toán hỏi một đối tượng có tồn tại không. Thuật toán tìm ứng viên ngẫu nhiên rồi dùng một bộ kiểm tra chính xác:

- Trả **CÓ** khi đã tìm và xác minh được đối tượng, nên câu trả lời CÓ luôn đúng.
- Trả **KHÔNG** khi các lần tìm đều thất bại, nên có thể bỏ sót đối tượng tồn tại.

Nếu mỗi lần thử tìm được đối tượng với xác suất ít nhất $s$, và các lần thử độc lập, thì sau $k$ lần:

$$
\Pr[\text{bỏ sót}]\le (1-s)^k.
$$

Chỉ cần một lần tìm được chứng chỉ hợp lệ là đủ kết luận CÓ. Cách gộp này dựa vào chiều sai số; không phải bài nào cũng có thể dùng quy tắc “một lần thành công là chấp nhận”.

### 3.2. Sai hai phía

Giả sử một phép thử nhị phân trả sai ở cả hai phía nhưng mỗi lần có xác suất sai không quá $p<1/2$. Với $k$ lẻ và các lần thử độc lập, có thể lấy đa số phiếu.

Nếu xác suất sai mỗi lần bằng $p$, xác suất đa số sai là:

$$
\sum_{i=(k+1)/2}^{k}\binom{k}{i}p^i(1-p)^{k-i}.
$$

Nếu xác suất sai chỉ được chặn trên bởi $p$, tổng trên vẫn là một cận trên dưới giả thiết độc lập. Một cận đơn giản hơn là:

$$
\Pr[\text{đa số sai}]
\le \exp\!\left(-2k(1/2-p)^2\right).
$$

Ví dụ, với $p\le1/4$, cận này là $e^{-k/8}$. Đây là cận bảo thủ; có thể tính đuôi nhị thức để chọn số lần lặp chặt hơn.

Không áp dụng đa số phiếu một cách máy móc cho đầu ra bất kỳ. Với một bài tối ưu, “lấy đa số giá trị mục tiêu” không có cùng lập luận như một phép thử nhị phân.

## 4. Khi nào được nhân xác suất?

Công thức $p^k$ là một trong những công thức dễ dùng sai nhất.

### 4.1. Điều kiện đủ thứ nhất: độc lập

Nếu mỗi lần thử có xác suất thất bại không quá $p$, các sự kiện thất bại độc lập và thuật toán chỉ thất bại khi tất cả các lần đều thất bại, ta có:

$$
\Pr[F_1\cap F_2\cap\cdots\cap F_k]\le p^k.
$$

Chạy lại cùng chương trình với cùng đầu vào, cùng seed và cùng luồng thực thi không tạo ra lần thử độc lập. Nếu lần đầu sai, lần chạy lại đó cũng sai.

### 4.2. Điều kiện đủ thứ hai: cận có điều kiện

Đôi khi không cần chứng minh độc lập hoàn toàn. Nếu ở mọi lượt $i$, sau bất kỳ lịch sử thất bại có thể xảy ra nào, vẫn có:

$$
\Pr[F_i\mid F_1\cap\cdots\cap F_{i-1}]\le p,
$$

thì quy tắc nhân xác suất cũng cho cận $p^k$. Phải chứng minh cận có điều kiện này, không suy ra nó chỉ từ xác suất thất bại riêng lẻ của mỗi lượt.

### 4.3. Những nguồn tương quan thường gặp

- Khởi tạo lại bộ sinh bằng cùng seed trong mỗi vòng lặp.
- Seed theo đồng hồ có độ phân giải thấp, khiến nhiều lần khởi tạo nhận cùng giá trị.
- Dùng cùng mẫu cho nhiều phép thử rồi coi các kết quả là độc lập.
- Hai hàm băm có cùng điểm yếu cấu trúc nhưng được gọi là “hai lớp độc lập”.
- Thay seed bằng `seed + 1` rồi mặc nhiên kết luận có một chứng minh độc lập.

Trong chương trình thông thường, nên khởi tạo bộ sinh một lần và dùng tiếp trạng thái của nó. Nhiều truy vấn có thể chia sẻ bộ sinh; điều đó không có nghĩa các truy vấn độc lập theo nghĩa toán học, nhưng cũng không ngăn ta dùng cận hợp ở phần tiếp theo.

## 5. Từ sai số một phép thử đến sai số toàn bài

Giả sử chương trình thực hiện $Q$ phép kiểm tra. Gọi $E_i$ là sự kiện phép kiểm tra thứ $i$ sai. Cận hợp, hay union bound, cho:

$$
\Pr[\text{có ít nhất một kết quả sai}]
=\Pr\!\left[\bigcup_{i=1}^{Q}E_i\right]
\le \sum_{i=1}^{Q}\Pr[E_i].
$$

Nếu mỗi phép kiểm tra có sai số không quá $\delta$, cận toàn bài là $Q\delta$, hoặc $\min(1,Q\delta)$ nếu muốn viết cận xác suất đầy đủ. Cận hợp **không cần các sự kiện độc lập**.

Tuy nhiên, mỗi cận $\Pr[E_i]\le\delta$ vẫn phải hợp lệ trong bối cảnh đang xét. Nếu truy vấn được tạo thích nghi dựa trên thông tin về lựa chọn ngẫu nhiên trước đó, cần một lập luận phù hợp, thường là cận có điều kiện theo lịch sử; không tự dùng lại kết quả dành cho một danh sách truy vấn cố định.

### Chọn số lần lặp theo ngân sách sai số

Nếu một phép kiểm tra thất bại không quá $p^k$ và muốn xác suất toàn bộ $Q$ phép kiểm tra có lỗi không quá $\varepsilon$, chọn:

$$
Qp^k\le\varepsilon
\quad\Longrightarrow\quad
k\ge\left\lceil\frac{\ln(Q/\varepsilon)}{\ln(1/p)}\right\rceil,
\qquad 0<p<1.
$$

Giả sử $Q\le200\,000$, $p=1/2$, mục tiêu $\varepsilon=10^{-6}$:

$$
k\ge\left\lceil\log_2(2\cdot10^{11})\right\rceil=38.
$$

| Số lần thử $k$ | Cận cho một phép kiểm tra | Cận cho tối đa 200.000 phép kiểm tra |
| --- | --- | --- |
| 20 | $2^{-20}\approx9{,}54\cdot10^{-7}$ | Khoảng $0{,}191$ |
| 38 | $2^{-38}\approx3{,}64\cdot10^{-12}$ | Khoảng $7{,}28\cdot10^{-7}$ |
| 48 | $2^{-48}\approx3{,}55\cdot10^{-15}$ | Khoảng $7{,}11\cdot10^{-10}$ |

Cột cuối là cận trên, không phải xác suất chính xác. Bảng cho thấy “một truy vấn chỉ sai cỡ một phần triệu” vẫn có thể chưa đủ an toàn khi chạy hàng trăm nghìn truy vấn.

Không có một $\varepsilon$ chung được mọi hệ thống chấm chấp nhận. Nếu đề đòi lời giải tất định hoặc xác suất không phù hợp với mô hình dữ liệu, cần chọn thuật toán khác.

## 6. Ví dụ xuyên suốt: lấy mẫu tìm phần tử chiếm đa số trong đoạn

### 6.1. Đề bài và giả định

Cho mảng $a$ có $n$ phần tử và các truy vấn đoạn $[l,r]$. Với mỗi truy vấn, trả về phần tử xuất hiện **nhiều hơn một nửa** số vị trí trong đoạn; nếu không có, trả về `NONE`.

Ta xét một kỹ thuật ngẫu nhiên để minh họa phân tích, không khẳng định đây luôn là thuật toán tốt nhất. Có các cách xử lý truy vấn đa số bằng cấu trúc dữ liệu tất định.

Với một đoạn dài $L=r-l+1$, thuật toán:

1. Chọn đều một vị trí trong đoạn.
2. Lấy giá trị ở vị trí đó làm ứng viên.
3. Đếm **chính xác** số lần ứng viên xuất hiện trong đoạn.
4. Nếu số lần xuất hiện lớn hơn $L/2$, trả về ứng viên.
5. Thử tối đa $k$ lần; chưa tìm được thì trả `NONE`.

Các lần lấy mẫu được phép chọn lại một vị trí đã chọn trước đó. Đây là lấy mẫu có hoàn lại, phù hợp với mô hình độc lập dùng trong chứng minh.

### 6.2. Vì sao sai số chỉ ở một phía?

Nếu đoạn không có phần tử đa số, không ứng viên nào vượt qua bước đếm chính xác. Thuật toán chắc chắn trả `NONE`.

Nếu đoạn có phần tử đa số $v$, gọi $c$ là số lần xuất hiện của nó. Mỗi mẫu chọn trúng $v$ với xác suất $c/L>1/2$. Thuật toán chỉ sai khi cả $k$ mẫu đều không trúng:

$$
\Pr[\text{trả NONE dù có đa số}]
=\left(1-\frac cL\right)^k
<2^{-k}.
$$

Để có một cận đơn giản dùng chung, ta viết $\Pr[\text{sai}]\le2^{-k}$. Các đoạn gần ngưỡng một nửa là những trường hợp khó nhất cho phương pháp này.

Với các truy vấn cố định trước và tổng số truy vấn không quá $Q$, cận có ít nhất một câu trả lời sai là $Q2^{-k}$. Các đoạn có thể chồng lấn, vì bước áp dụng cận hợp không yêu cầu chúng độc lập.

### 6.3. Kiểm tra ứng viên nhanh

Sau khi nén giá trị, lưu `pos[v]` là danh sách vị trí xuất hiện tăng dần của giá trị `v`. Số lần xuất hiện trong $[l,r]$ bằng:

```cpp
upper_bound(pos[v].begin(), pos[v].end(), r)
- lower_bound(pos[v].begin(), pos[v].end(), l)
```

Mỗi lần xác minh mất $O(\log n)$. Không quét toàn bộ đoạn sau mỗi mẫu, vì như vậy có thể làm thời gian tăng tới $O(Qkn)$.

### 6.4. Cài đặt C++17 có thể tái hiện

Chương trình dưới đây đọc:

- Dòng đầu: `n q`, với $1\le n,q\le200\,000$.
- Dòng tiếp theo: $n$ số nguyên có dấu 64 bit.
- $q$ dòng tiếp theo: `l r`, chỉ số từ 1, với $1\le l\le r\le n$.

Tham số dòng lệnh tùy chọn là seed. Mặc định seed bằng `123456789` để ví dụ chạy lại được. `NONE` biểu diễn không tìm thấy phần tử đa số, không dùng một số đặc biệt có thể trùng giá trị mảng.

```cpp
#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    uint64_t seed = 123456789ULL;
    if (argc > 1) seed = stoull(argv[1]);
    mt19937_64 rng(seed);
    cerr << "seed=" << seed << '\n';

    int n, q;
    if (!(cin >> n >> q)) return 0;
    vector<long long> a(n), values;
    for (auto& x : a) cin >> x;
    values = a;
    sort(values.begin(), values.end());
    values.erase(unique(values.begin(), values.end()), values.end());

    vector<int> id(n);
    vector<vector<int>> pos(values.size());
    for (int i = 0; i < n; ++i) {
        id[i] = int(lower_bound(values.begin(), values.end(), a[i])
                    - values.begin());
        pos[id[i]].push_back(i);
    }

    constexpr int K = 48;
    while (q--) {
        int l, r;
        cin >> l >> r;
        --l; --r;
        int length = r - l + 1;
        uniform_int_distribution<int> pick(l, r);
        optional<long long> answer;

        for (int t = 0; t < K; ++t) {
            int candidate = id[pick(rng)];
            const auto& p = pos[candidate];
            auto count = upper_bound(p.begin(), p.end(), r)
                       - lower_bound(p.begin(), p.end(), l);
            if (2LL * count > length) {
                answer = values[candidate];
                break;
            }
        }

        if (answer.has_value()) cout << *answer << '\n';
        else cout << "NONE\n";
    }
}
```

Ví dụ:

```text
Input
7 4
5 5 1 5 2 2 2
1 4
3 7
1 2
3 3

Output mong muốn
5
2
5
1
```

Các kết quả trên là đáp án đúng để đối chiếu. Vì đây là Monte Carlo, chúng không phải cam kết rằng mọi seed đều cho đúng trên mọi input.

Chi phí tiền xử lý là $O(n\log n)$, bộ nhớ $O(n)$ và thời gian xử lý truy vấn là $O(Qk\log n)$ với chi phí lấy mẫu kỳ vọng hằng số trong cách triển khai thông thường. Vòng lặp chính có tối đa $k$ lượt mỗi truy vấn; bộ phân phối số nguyên có thể dùng lấy mẫu loại bỏ ở bên trong, nên không nên biến mô tả này thành một khẳng định chặn cứng số lần gọi bộ sinh.

Với $Q=200\,000$ và $k=48$, chương trình có thể xác minh tới 9.600.000 ứng viên. Cận sai số nhỏ không bảo đảm chạy kịp: phải đo thời gian ở giới hạn lớn, và cân nhắc giảm $k$ theo ngân sách đã tính hoặc đổi thuật toán.

**Lưu ý về seed trong ví dụ:** seed cố định phục vụ tái hiện, không phải là một bảo đảm xác suất trước dữ liệu được cố ý chọn khi đã biết seed. Cận $Q2^{-k}$ ở trên thuộc mô hình mẫu đều độc lập. Khi dùng bộ sinh giả ngẫu nhiên thực tế, cần phân biệt mô hình chứng minh với chuỗi xác định mà mã nguồn sinh ra. Đổi sang seed lấy lúc chạy có thể giảm khả năng bị đoán trước theo cách thông thường, nhưng bản thân việc đổi seed không chứng minh độc lập hay an toàn trước đối thủ.

## 7. Băm và phép so sánh xác suất: đếm đúng số cơ hội va chạm

Giả sử với hai đối tượng phân biệt đã cố định, một họ hàm băm ngẫu nhiên có xác suất va chạm không quá $\delta$. Nếu thuật toán dùng $M$ phép so sánh như vậy, cận có ít nhất một so sánh nhầm là $M\delta$.

Nếu phải xét mọi cặp trong $N$ đối tượng, số cặp là $\binom N2$, không phải $N$. Khi cận cho từng cặp đều hợp lệ, ta có:

$$
\Pr[\text{có va chạm trong tập}]
\le \binom N2\delta.
$$

Đó là lý do “băm có rất nhiều giá trị” chưa đủ để kết luận rủi ro nhỏ. Số cặp có thể tăng theo bình phương.

Ba lưu ý quan trọng:

1. Không mặc nhiên gán $\delta=1/m$ chỉ vì kết quả được lấy modulo $m$. Cận va chạm phụ thuộc họ hàm băm, cách chọn tham số và miền đầu vào.
2. Với băm đa thức, cận sai số có thể phụ thuộc độ dài đối tượng. Cần dùng đúng định lý và giả thiết của cách băm đang chọn.
3. Hai lớp băm chỉ cho phép nhân cận khi có giả thiết độc lập thích hợp. Dùng hai modulus khác nhau tự nó chưa chứng minh toàn bộ hai sự kiện va chạm độc lập.

Khi có thể, dùng băm để lọc ứng viên rồi so sánh chính xác trước khi kết luận. Tuy nhiên, nếu nhiều ứng viên lọt qua làm bước xác minh trở nên quá tốn kém, vẫn cần phân tích thời gian riêng.

## 8. Khả năng lặp lại: seed là cần thiết nhưng chưa đủ

### 8.1. Một ca lỗi cần lưu gì?

Một bản ghi tối thiểu nên gồm:

```text
input đầy đủ hoặc tệp input
seed của lời giải
seed của bộ sinh dữ liệu, nếu có
phiên bản mã nguồn
trình biên dịch, cờ biên dịch, phiên bản thư viện chuẩn
giới hạn thời gian/bộ nhớ và môi trường chạy
kết quả mong muốn, kết quả thực tế, mã thoát
```

Seed của bộ sinh dữ liệu và seed của thuật toán có vai trò khác nhau. Chỉ lưu một trong hai có thể không đủ để dựng lại ca lỗi.

Để tái hiện ví dụ C++ trong cùng môi trường, có thể chạy:

```bash
./solution 123456789 < failing.in > actual.out 2> run.log
```

Lệnh này không tạo thêm tính ngẫu nhiên: nó cố ý lặp lại cùng chuỗi để phục vụ gỡ lỗi.

### 8.2. Những gì có thể làm cùng seed cho kết quả khác

- Mã nguồn tiêu thụ thêm một số ngẫu nhiên ở một nhánh mới.
- Duyệt qua cấu trúc có thứ tự phụ thuộc môi trường, rồi lấy mẫu theo thứ tự đó.
- Chạy đa luồng hoặc có race condition.
- Đọc giá trị chưa khởi tạo, vượt chỉ số hoặc có hành vi không xác định.
- Khác biệt số thực hoặc điều kiện dừng theo thời gian.
- Khác cách triển khai `uniform_int_distribution` hoặc `shuffle` giữa các thư viện chuẩn.

`mt19937_64` có cơ chế chuyển trạng thái được chuẩn hóa, nhưng cùng seed không đủ để cam kết mọi tiện ích phân phối hay xáo trộn tạo cùng kết quả trên mọi thư viện. Muốn replay giữa các môi trường, hãy cố định toolchain hoặc lưu chính các lựa chọn đã sinh; nếu tự quy định cách ánh xạ số ngẫu nhiên, phải bảo đảm nó không làm lệch phân phối.

Không dùng `rng() % length` chỉ để dễ tái hiện mà bỏ qua modulo bias. Nếu số giá trị có thể sinh không chia hết cho `length`, một số vị trí nhận xác suất cao hơn. Cận toán học dựa trên mẫu đều cần được giữ đúng hoặc phân tích lại.

### 8.3. Ngân sách theo số bước hay theo đồng hồ?

Heuristic chạy “đến khi hết 1 giây” có thể làm số lượt thử khác nhau trên hai máy, dù seed giống nhau. Khi gỡ lỗi:

- Cố định số vòng lặp hoặc số lần đánh giá để đối chiếu logic.
- Sau khi logic ổn, đo thêm phiên bản dừng theo thời gian trong môi trường gần hệ thống chấm.
- Tách log khỏi chuẩn đầu ra; log quá nhiều có thể tự gây chậm.

Một ngưỡng thời gian có thể cần thiết khi thi, nhưng không nên nhầm nó với một thí nghiệm có số mẫu cố định và dễ tái hiện.

## 9. Thử nghiệm để tìm lỗi, không thay thế chứng minh

### 9.1. Dùng lời giải chậm làm đối chứng

Với dữ liệu nhỏ, viết lời giải chính xác đơn giản. Với bài truy vấn đa số, có thể đếm mọi giá trị trong từng đoạn bằng bảng đếm rồi lấy phần tử vượt một nửa.

Quy trình kiểm tra chéo:

```text
cho từng seed sinh dữ liệu:
    tạo một bộ dữ liệu nhỏ
    tính đáp án bằng lời giải chậm chính xác
    cho từng seed của lời giải cần thử:
        chạy lời giải trên đúng bộ dữ liệu đó
        nếu khác đáp án:
            lưu input + cả hai seed + hai đầu ra
            dừng để điều tra
```

Cần có cả dữ liệu ngẫu nhiên lẫn ca được thiết kế:

- Đoạn dài 1, hai đầu đoạn, toàn bộ mảng.
- Mọi giá trị giống nhau.
- Không có đa số.
- Giá trị xuất hiện đúng một nửa, phải trả `NONE`.
- Giá trị xuất hiện vừa quá một nửa, chẳng hạn 51 trên 101 vị trí.
- Nhiều truy vấn giống nhau và nhiều đoạn chồng lấn.
- Giá trị âm, giá trị lớn và nhiều giá trị phân biệt.

Chạy với $k$ nhỏ trong chế độ thử có thể làm lộ các lần bỏ sót sớm hơn, giúp kiểm tra rằng bộ đối chứng và bản ghi seed hoạt động. Không dùng tham số thử đó cho bản nộp nếu nó không đạt ngân sách sai số.

### 9.2. “Không thấy lỗi” nói được đến đâu?

Nếu quan sát 0 lỗi trong $T$ phép thử Bernoulli độc lập, cùng phân phối với xác suất lỗi $p$, cận trên một phía ở mức tin cậy 95% là:

$$
p_{\text{upper}}=1-0{,}05^{1/T}\approx\frac3T.
$$

Ví dụ, 0 lỗi trong 1.000.000 lần thử độc lập chỉ hỗ trợ cận thống kê xấp xỉ $3\cdot10^{-6}$ ở mức tin cậy đó. Nó không chứng minh sai số bằng 0 hoặc cỡ $10^{-12}$.

Cận này nói về phân phối thí nghiệm đã dùng, không phải sai số tệ nhất trên mọi đầu vào. Hàng triệu truy vấn trên cùng một input hoặc lặp cùng seed cũng không tự tạo ra hàng triệu phép thử Bernoulli độc lập.

Vì vậy:

- Dùng chứng minh để đánh giá cận sai số.
- Dùng thử nghiệm để tìm lỗi cài đặt, sai giả thiết và vấn đề hiệu năng.
- Dùng ca lỗi đã lưu để xác nhận việc sửa thực sự giải quyết nguyên nhân.

## 10. Quy trình đọc kết quả hệ thống chấm và sửa lỗi

| Kết quả | Điều nên kiểm tra trước | Điều không nên kết luận vội |
| --- | --- | --- |
| Wrong Answer | Sai số học, chỉ số, bộ kiểm tra ứng viên, giả thiết xác suất, số cơ hội sai | “Chắc chỉ xui, nộp lại là được” |
| Time Limit Exceeded | Số lượt thử, bước xác minh, số lần khởi tạo bộ sinh, ca xấu nhất | “Xác suất sai nhỏ nên thuật toán đã đủ tốt” |
| Memory Limit Exceeded | Cấu trúc lưu vị trí, bản sao dữ liệu, nhật ký hay quần thể heuristic | “Do bộ sinh ngẫu nhiên” khi chưa đo |
| Runtime Error | Vượt chỉ số, modulo 0, tràn số, đệ quy, trạng thái không hợp lệ | “Chạy seed khác để né lỗi” |
| Accepted | Lời giải qua bộ chấm hiện tại | “Đã chứng minh không thể sai” |

Với Wrong Answer, trước tiên tái hiện bằng đúng input và seed nếu có. Sau đó phân loại:

1. **Lỗi tất định:** một ứng viên không hợp lệ vẫn được chấp nhận hoặc phép đếm sai. Sửa logic, tăng số lượt thử không giải quyết được.
2. **Lỗi mô hình:** mẫu không đều, các lượt lặp lại cùng lựa chọn, số phép kiểm tra bị đếm thiếu. Sửa giả thiết hoặc sửa cách lấy mẫu.
3. **Thất bại Monte Carlo hợp lệ:** cài đặt phù hợp mô hình nhưng một sự kiện hiếm xảy ra. Đánh giá lại ngân sách rủi ro toàn bài và chi phí giảm sai số.

Nộp lại nhiều lần để chờ một seed thuận lợi không thay thế việc phân tích. Nếu seed được cố định và môi trường không đổi, nộp lại thậm chí có thể lặp y nguyên thất bại.

## 11. Bài tập tự kiểm tra

### Đề bài

1. Mỗi lượt tìm chứng chỉ thành công với xác suất ít nhất $1/4$, độc lập giữa các lượt. Cần bao nhiêu lượt để xác suất bỏ sót không quá $10^{-6}$?
2. Có tối đa $10^5$ truy vấn, mỗi truy vấn thất bại không quá $2^{-k}$. Chọn $k$ nhỏ nhất để cận sai số toàn bài không quá $10^{-6}$.
3. Một chương trình chạy lại 100 lần với cùng input và cùng seed. Có được kết luận sai số giảm từ $p$ xuống $p^{100}$ không?
4. Trong bài truy vấn đa số, nếu bỏ bước đếm chính xác và luôn trả ứng viên đầu tiên thì phần nào của chứng minh bị hỏng?
5. Một heuristic thử 50 lần chưa tìm được nghiệm tốt hơn. Có thể kết luận nghiệm hiện tại là tối ưu với xác suất cao không?

### Tự đối chiếu

1. Cần $(3/4)^k\le10^{-6}$, nên $k\ge\lceil\ln(10^{-6})/\ln(3/4)\rceil=49$.
2. Cần $10^5\cdot2^{-k}\le10^{-6}$, nên $k\ge\lceil\log_2(10^{11})\rceil=37$.
3. Không. Trong thực thi tất định ngoài bộ sinh, cùng seed lặp lại cùng kết quả; không có khuếch đại xác suất.
4. Mất bảo đảm không trả ứng viên sai. Ngay cả đoạn không có đa số cũng có thể nhận một giá trị trả về, nên sai số không còn một phía như đã chứng minh.
5. Không, nếu chưa có cận xác suất tìm ra nghiệm tốt hơn trong mỗi lượt và chưa biết điều kiện áp dụng. Việc chưa tìm thấy không phải chứng chỉ tối ưu.

## 12. Danh sách kiểm tra trước khi nộp

- [ ] Đã phân biệt sai kết quả, không đạt mục tiêu và vượt thời gian.
- [ ] Đã nêu sự kiện thất bại và mô hình ngẫu nhiên cho một đầu vào cố định.
- [ ] Đã chứng minh lý do được nhân xác suất khi lặp.
- [ ] Đã tính tổng số truy vấn, so sánh hoặc cặp có thể gây lỗi.
- [ ] Đã chọn số lượt thử từ ngân sách sai số toàn bài, rồi kiểm tra lại thời gian và bộ nhớ.
- [ ] Đã xác minh ứng viên chính xác khi có thể, thay vì tin trực tiếp vào mẫu hoặc băm.
- [ ] Đã lưu đủ input, seed và phiên bản để tái hiện.
- [ ] Đã kiểm tra chéo với lời giải chậm và các ca sát biên.
- [ ] Đã hiểu rằng kết quả thực nghiệm hoặc Accepted không thay thế chứng minh.

Mục tiêu không phải làm cho lời giải trông có vẻ “rất khó sai”, mà là biết rõ nó có thể sai ở đâu, tổng rủi ro đến từ đâu và làm thế nào điều tra được một lần thất bại cụ thể.
