# Đánh giá ngưỡng nên dùng phép nhân trực tiếp thay cho biến đổi

Trong lập trình thi đấu, biết tích chập có thể tính bằng FFT hoặc NTT trong \(O(N\log N)\) chưa đủ để chọn lời giải chạy nhanh. Với mảng ngắn, hai độ dài rất lệch nhau, hoặc chỉ cần một phần kết quả, phép nhân trực tiếp có thể ít việc hơn đáng kể.

Bài này tập trung vào **cách chọn và đo điểm chuyển giữa nhân trực tiếp và biến đổi**. Mục tiêu là quyết định dựa trên ràng buộc thời gian, bộ nhớ và kiểu dữ liệu của bài, không học thuộc một ngưỡng độ dài áp dụng cho mọi hệ thống.

## 1. Xác định đúng hai phương án đang so sánh

Cho hai dãy có độ dài \(n,m\):

\[
A(x)=\sum_{i=0}^{n-1}a_i x^i,\qquad
B(x)=\sum_{j=0}^{m-1}b_j x^j.
\]

Tích chập tuyến tính có \(L=n+m-1\) hệ số:

\[
c_k=\sum_{\substack{0\le i<n\\0\le j<m\\i+j=k}}a_i b_j.
\]

Nếu một dãy rỗng, quy ước kết quả rỗng; không áp dụng công thức \(n+m-1\) cho trường hợp này.

### Nhân trực tiếp

Duyệt mọi cặp \((i,j)\), cộng \(a_i b_j\) vào \(c_{i+j}\):

- Thời gian: \(O(nm)\).
- Bộ nhớ bổ sung: \(O(L)\) cho kết quả.
- Không cần đệm đến lũy thừa của hai.
- Dễ sửa thành chỉ tính một phần hệ số hoặc bỏ qua các phần tử bằng không.

### Nhân bằng biến đổi

Với FFT/NTT radix-2 thông thường, chọn:

\[
N=2^{\lceil\log_2 L\rceil}.
\]

Quy trình gồm hai biến đổi thuận, nhân từng điểm và một biến đổi nghịch:

- Thời gian: \(O(N\log N)\).
- Bộ nhớ: \(O(N)\), nhưng hằng số phụ thuộc cách lưu mảng, nghiệm đơn vị và vùng làm việc.
- Cần tính cả chi phí cấp phát, điền số không, sao chép và chuẩn hóa kết quả.
- Có thêm điều kiện đúng đắn: độ dài biến đổi hợp lệ, mô-đun phù hợp hoặc kiểm soát sai số.

Hai phương án phải trả về **cùng một loại kết quả**. Không được so nhân trực tiếp theo một mô-đun bất kỳ với một NTT theo mô-đun khác rồi xem đó là hai lời giải thay thế nhau.

## 2. Đếm lượng việc trước khi nói đến ngưỡng

Đặt:

\[
W_D=nm.
\]

Đây là số lần cập nhật hệ số của cách nhân trực tiếp tính toàn bộ tích chập, không bỏ qua số không.

Với một NTT radix-2, mỗi tầng có \(N/2\) butterfly, có \(\log_2N\) tầng. Ba lần biến đổi thực hiện:

\[
W_B=\frac{3N}{2}\log_2N
\]

butterfly, ngoài nhân từng điểm, chuẩn hóa và các thao tác phụ.

**Một cập nhật trực tiếp không tương đương một butterfly.** Butterfly còn có phép nhân với nghiệm đơn vị; cách sinh lũy thừa nghiệm đơn vị cũng tạo chi phí. Các con số này chỉ giúp nhận diện hình dạng đầu vào, không thay thế phép đo thời gian.

| \(n\) | \(m\) | \(nm\) | \(N\) | Butterfly của ba biến đổi |
|---:|---:|---:|---:|---:|
| 32 | 32 | 1.024 | 64 | 576 |
| 2 | 100.000 | 200.000 | 131.072 | 3.342.336 |
| 4.096 | 4.096 | 16.777.216 | 8.192 | 159.744 |

Ở hàng thứ nhất, chênh lệch số lượng phép toán nhỏ và chi phí chuẩn bị có thể quyết định kết quả. Ở hàng thứ hai, biến đổi phải xử lý một miền lớn dù dãy ngắn chỉ có hai phần tử. Ở hàng cuối, nhân trực tiếp có lượng việc lớn hơn nhiều; đây là ứng viên rõ ràng để đo phương án biến đổi.

Không kết luận thời gian cụ thể chỉ từ bảng trên.

## 3. Vì sao không có một ngưỡng duy nhất?

### 3.1. Đầu vào cân bằng và lệch độ dài là hai bài đo khác nhau

Khi \(n\approx m=s\), nhân trực tiếp tăng gần theo \(s^2\), còn biến đổi tăng gần theo \(s\log s\).

Nhưng nếu \(n=2\) và \(m\) tăng, nhân trực tiếp chỉ cần \(2m\) cập nhật. Dùng quy tắc “\(n+m\) lớn thì NTT” có thể chọn sai ngay trong trường hợp này.

Vì vậy cần quan sát ít nhất:

- Tích \(nm\), biểu diễn số cặp của phương án trực tiếp.
- Độ dài đệm \(N\), biểu diễn kích thước biến đổi thực sự.
- \(\min(n,m)\) và mức lệch giữa hai độ dài.

Ngưỡng theo \(\min(n,m)\) thường dễ dùng trong bộ nhân đa thức lai, nhưng vẫn phải đo với các dãy dài khác nhau. Một ngưỡng đo chỉ từ \(n=m\) chưa đủ cơ sở cho mọi cặp \((n,m)\).

### 3.2. Đệm gây ra bước nhảy chi phí

Xét hai trường hợp gần nhau:

| \(n=m\) | Số hệ số \(L\) | \(N\) |
|---:|---:|---:|
| 2.048 | 4.095 | 4.096 |
| 2.049 | 4.097 | 8.192 |

Số cặp trực tiếp chỉ tăng từ \(2.048^2\) lên \(2.049^2\), nhưng kích thước biến đổi tăng gấp đôi. Do đó điểm chuyển không nhất thiết là một đường trơn theo độ dài.

Khi đo gần ngưỡng, luôn thêm các ca mà \(n+m-1\) nằm ngay trước, đúng tại và ngay sau một lũy thừa của hai.

### 3.3. Kiểu số làm thay đổi hằng số chi phí

Các tác vụ sau không có cùng chi phí:

- Nhân số nguyên nhỏ và cộng trong một kiểu đủ rộng.
- Nhân rồi lấy mô-đun sau mỗi lần cập nhật.
- FFT số phức rồi làm tròn.
- NTT theo một mô-đun thuận tiện.
- Nhiều NTT và ghép kết quả bằng CRT.

Nếu bài yêu cầu kết quả theo mô-đun không hỗ trợ trực tiếp độ dài NTT cần dùng, chi phí của các phép biến đổi bổ sung có thể đẩy điểm chuyển lên cao hơn. Không mang ngưỡng của NTT một mô-đun sang trường hợp CRT mà không đo lại.

### 3.4. Cách gọi hàm cũng quan trọng

Một phép nhân duy nhất trong lời giải khác với hàng chục nghìn phép nhân ngắn trong chia để trị:

- Cấp phát lặp lại có thể chiếm phần đáng kể tổng thời gian.
- Bảng đảo bit hoặc nghiệm đơn vị có thể được dùng lại.
- Một toán hạng cố định có thể đã được biến đổi từ trước.
- Tái sử dụng bộ đệm làm giảm chi phí chuẩn bị.

Ngưỡng cần phù hợp với **hàm thực sự được gọi**. Nếu lúc đo đã chuẩn bị sẵn phổ của \(A\), nhưng lúc chạy bài thật phải biến đổi lại \(A\) ở mỗi lần gọi, kết quả đo đã bỏ sót chi phí.

## 4. Lọc theo tính đúng đắn và bộ nhớ trước khi tối ưu tốc độ

### 4.1. Độ dài NTT phải được hỗ trợ

Ví dụ, với:

\[
p=998244353=119\cdot2^{23}+1,
\]

NTT radix-2 dưới mô-đun này hỗ trợ độ dài lũy thừa của hai không vượt quá \(2^{23}\), sử dụng nghiệm nguyên thủy phù hợp.

Nếu \(N\) vượt giới hạn, đây không còn là câu hỏi “NTT có nhanh hơn không”. Cách cài đặt đó không hợp lệ cho kích thước đang xét. Phải chọn kỹ thuật khác, chia bài toán, hoặc quay lại nhân trực tiếp **nếu lượng việc còn đáp ứng giới hạn**.

Quay lại thuật toán bậc hai không phải một phương án cứu hộ tự động cho mọi đầu vào lớn.

### 4.2. Ước tính bộ nhớ đỉnh

Một bản NTT dùng hai mảng 32-bit dài \(N\) cần riêng phần mảng biến đổi khoảng:

\[
2\cdot4N=8N\text{ byte}.
\]

Nếu \(N=2^{23}\), hai mảng này đã chiếm 64 MiB. Chưa tính dữ liệu đầu vào, bảng tiền xử lý, vùng tạm, phần quản lý của bộ nhớ và các cấu trúc khác trong lời giải.

FFT số phức hoặc nhiều mô-đun có thể có bố trí bộ nhớ khác. Đếm theo bản cài đặt cụ thể, không chỉ ghi \(O(N)\).

### 4.3. Tránh đánh đổi kết quả đúng lấy một phép đo đẹp

- Tính theo mô-đun: hai cách phải dùng cùng mô-đun và cùng quy ước chuẩn hóa.
- Tính số nguyên chính xác: kiểu tích trung gian và kiểu chứa tổng phải đủ rộng.
- Dùng FFT: xác định cách làm tròn và miền hệ số an toàn của cách cài đặt.
- Chỉ lấy vài hệ số đầu: không tự ý cắt độ dài biến đổi xuống dưới mức cần thiết, vì tích chập vòng có thể làm hệ số cao quay về cộng vào hệ số thấp.

Tốc độ chỉ có ý nghĩa sau khi các phương án đều hợp lệ.

## 5. Một quy trình đo ngưỡng dùng được trong thi đấu

### Bước 1: Chọn khối lượng công việc đại diện

Lập một tập kích thước gồm:

1. Cân bằng: \((s,s)\), với \(s\) tăng theo cấp số nhân.
2. Lệch: \((2,M),(8,M),(32,M)\), cùng nhiều giá trị \(M\).
3. Gần bước nhảy đệm.
4. Các kích thước xuất hiện nhiều trong thuật toán chính.

Nếu lời giải nhân các đa thức sinh từ cây hoặc chia để trị, ghi lại phân bố độ dài mà nó tạo ra. Tối ưu một cặp rất lớn nhưng chỉ xuất hiện một lần có thể ít lợi hơn tối ưu hàng nghìn cặp ngắn.

### Bước 2: Dùng đúng hai bản cài đặt dự định nộp

Giữ nguyên:

- Kiểu số và mô-đun.
- Cách cấp phát hoặc tái sử dụng bộ đệm.
- Tiền xử lý dùng chung.
- Tùy chọn biên dịch và chế độ tối ưu hóa.
- Phạm vi công việc: toàn bộ tích chập hay một phần kết quả.

Không so một vòng lặp trực tiếp chưa tối ưu với một thư viện NTT đã tối ưu rồi kết luận thuật toán trực tiếp nói chung kém hơn ở một ngưỡng cụ thể.

### Bước 3: Tách dữ liệu và I/O khỏi vùng đo

Sinh đầu vào trước khi bấm giờ. Không in kết quả, đọc tệp hay lấy số ngẫu nhiên trong phần đang đo.

Cho hàm chạy khởi động trước, đo nhiều lần, và tiêu thụ kết quả để trình biên dịch không xem phép tính là vô ích. Xen kẽ thứ tự chạy để giảm ảnh hưởng của thứ tự và trạng thái máy.

Dùng trung vị thay vì chỉ lấy lần nhanh nhất. Với phép gọi quá ngắn, độ phân giải đồng hồ và chi phí đọc đồng hồ có thể đáng kể; cần gom nhiều lời gọi trong một lượt đo và chia cho số lần gọi.

### Bước 4: Ghi lại cả thời gian và kích thước đệm

Một bảng đo hữu ích gồm:

| \(n\) | \(m\) | \(nm\) | \(N\) | Trực tiếp | Biến đổi | Tỉ lệ |
|---:|---:|---:|---:|---:|---:|---:|
| ... | ... | ... | ... | \(T_D\) | \(T_F\) | \(T_D/T_F\) |

- Tỉ lệ nhỏ hơn 1: trực tiếp nhanh hơn trong phép đo này.
- Tỉ lệ lớn hơn 1: biến đổi nhanh hơn.
- Nếu các lần đo đổi bên thắng liên tục, đó là vùng chưa có kết luận chắc chắn.

Đơn vị thời gian phải được ghi rõ và thống nhất. Không lấy các số giả định trong một ví dụ làm dữ liệu hiệu năng thực.

### Bước 5: Kiểm tra tổng thời gian lời giải

Giả sử một thuật toán tạo ra \(q\) phép nhân. Điều cần tối ưu là:

\[
T_{\text{tổng}}
=\sum_{t=1}^{q}T(n_t,m_t)
+T_{\text{phần còn lại}}.
\]

Sau khi chọn ngưỡng, chạy lại toàn bộ lời giải trên ca lớn, ca lệch và ca đối nghịch. Một mức tăng tốc ở microbenchmark không đảm bảo hệ thống chấm sẽ giảm thời gian tương ứng.

## 6. Chương trình C++17 để tự đo hai phương án

Chương trình dưới đây tính tích chập **theo mô-đun \(998244353\)**. Nó cung cấp đủ hai thuật toán và một phép đo cơ bản, không phụ thuộc vào thư viện tích chập bên ngoài.

Các hệ số đầu vào phải nằm trong \([0,p)\). Nếu đề cho số âm, chuẩn hóa trước khi gọi: \(((x\bmod p)+p)\bmod p\).

Chương trình:

- Sinh dữ liệu dày đặc trước khi đo.
- So sánh toàn bộ kết quả của hai cách.
- Khởi động cả hai cách.
- Đo bảy lần, xen kẽ thứ tự và lấy trung vị.
- Tính checksum ngoài vùng đo để sử dụng kết quả.
- Đo thời gian tạo kết quả, bao gồm các bộ đệm nội bộ; không tính checksum và việc hủy vector kết quả trả về.

Đây là điểm bắt đầu. Với đầu vào rất ngắn, hãy bổ sung phép đo theo lô như đã nói ở trên.

~~~cpp
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <utility>
#include <vector>

using namespace std;

constexpr int MOD = 998244353;
constexpr int ROOT = 3;
constexpr int MAX_N = 1 << 23;

int mod_pow(int a, int e) {
    int r = 1;
    while (e > 0) {
        if (e & 1) r = int(1LL * r * a % MOD);
        a = int(1LL * a * a % MOD);
        e >>= 1;
    }
    return r;
}

int padded_length(size_t need) {
    int n = 1;
    while (size_t(n) < need && n < MAX_N) n <<= 1;
    if (size_t(n) < need)
        throw length_error("Do dai vuot gioi han NTT");
    return n;
}

vector<int> convolution_naive(const vector<int>& a,
                              const vector<int>& b) {
    if (a.empty() || b.empty()) return {};
    vector<int> c(a.size() + b.size() - 1, 0);

    for (size_t i = 0; i < a.size(); ++i) {
        for (size_t j = 0; j < b.size(); ++j) {
            c[i + j] = int((c[i + j] + 1LL * a[i] * b[j]) % MOD);
        }
    }
    return c;
}

// Tien dieu kien: a.size() la luy thua cua 2, khong vuot MAX_N.
void ntt(vector<int>& a, bool inverse) {
    const int n = int(a.size());

    for (int i = 1, j = 0; i < n; ++i) {
        int bit = n >> 1;
        while (j & bit) {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if (i < j) swap(a[i], a[j]);
    }

    for (int len = 2; len <= n; len <<= 1) {
        int wlen = mod_pow(ROOT, (MOD - 1) / len);
        if (inverse) wlen = mod_pow(wlen, MOD - 2);

        for (int start = 0; start < n; start += len) {
            int w = 1;
            for (int j = 0; j < len / 2; ++j) {
                int u = a[start + j];
                int v = int(1LL * a[start + j + len / 2] * w % MOD);

                int sum = u + v;
                if (sum >= MOD) sum -= MOD;
                int diff = u - v;
                if (diff < 0) diff += MOD;

                a[start + j] = sum;
                a[start + j + len / 2] = diff;
                w = int(1LL * w * wlen % MOD);
            }
        }
    }

    if (inverse) {
        int inv_n = mod_pow(n, MOD - 2);
        for (int& x : a) x = int(1LL * x * inv_n % MOD);
    }
}

vector<int> convolution_ntt(const vector<int>& a,
                            const vector<int>& b) {
    if (a.empty() || b.empty()) return {};

    const size_t need = a.size() + b.size() - 1;
    const int n = padded_length(need);
    vector<int> fa(n, 0), fb(n, 0);
    copy(a.begin(), a.end(), fa.begin());
    copy(b.begin(), b.end(), fb.begin());

    ntt(fa, false);
    ntt(fb, false);
    for (int i = 0; i < n; ++i)
        fa[i] = int(1LL * fa[i] * fb[i] % MOD);
    ntt(fa, true);

    fa.resize(need);
    return fa;
}

volatile uint64_t checksum_sink = 0;

void consume(const vector<int>& a) {
    uint64_t h = 0;
    for (int x : a) h = h * 1000003ULL + uint64_t(x);
    checksum_sink = checksum_sink ^ h;
}

template<class F>
double one_call_ms(F&& fn) {
    const auto begin = chrono::steady_clock::now();
    auto result = fn();
    const auto end = chrono::steady_clock::now();

    consume(result); // Ngoai vung do, nhung ket qua van duoc su dung.
    return chrono::duration<double, milli>(end - begin).count();
}

double median(vector<double> values) {
    sort(values.begin(), values.end());
    return values[values.size() / 2];
}

pair<double, double> benchmark(const vector<int>& a,
                               const vector<int>& b) {
    auto direct = [&]() { return convolution_naive(a, b); };
    auto fast = [&]() { return convolution_ntt(a, b); };

    {
        auto expected = direct();
        auto actual = fast();
        if (expected != actual)
            throw runtime_error("Hai ket qua khong khop");
        consume(expected);
        consume(actual);
    }

    // Khoi dong, khong dua vao thong ke.
    one_call_ms(direct);
    one_call_ms(fast);

    vector<double> td, tf;
    for (int rep = 0; rep < 7; ++rep) {
        if ((rep & 1) == 0) {
            td.push_back(one_call_ms(direct));
            tf.push_back(one_call_ms(fast));
        } else {
            tf.push_back(one_call_ms(fast));
            td.push_back(one_call_ms(direct));
        }
    }
    return {median(td), median(tf)};
}

int main() {
    mt19937 rng(123456789);
    const vector<pair<int, int>> shapes = {
        {8, 8}, {16, 16}, {32, 32}, {64, 64},
        {128, 128}, {256, 256}, {512, 512}, {1024, 1024},
        {2048, 2048}, {2049, 2049},
        {2, 100000}, {16, 100000}, {64, 100000}
    };

    cout << "n m pairs N direct_ms ntt_ms ratio\n";
    cout << fixed << setprecision(6);

    for (auto [n, m] : shapes) {
        vector<int> a(n), b(m);
        for (int& x : a) x = int(rng() % MOD);
        for (int& x : b) x = int(rng() % MOD);

        auto [td, tf] = benchmark(a, b);
        const int N = padded_length(size_t(n) + size_t(m) - 1);

        cout << n << ' ' << m << ' '
             << 1ULL * n * m << ' ' << N << ' '
             << td << ' ' << tf << ' ';
        if (tf > 0) cout << td / tf;
        else cout << "NA";
        cout << '\n';
    }

    cerr << "checksum=" << checksum_sink << '\n';
}
~~~

Ví dụ biên dịch trên môi trường có g++ hỗ trợ C++17:

~~~sh
g++ -O2 -std=c++17 benchmark.cpp -o benchmark
./benchmark
~~~

Lưu ý khi diễn giải:

- Không có bảng thời gian cố định kèm theo vì chương trình cần được chạy trên môi trường của bạn.
- NTT trong ví dụ tính nghiệm đơn vị theo từng tầng và cấp phát lại mỗi lần gọi. Nếu thay bằng bản có bảng tiền xử lý hoặc bộ đệm dùng lại, phải đo lại.
- Nhân trực tiếp trong ví dụ lấy mô-đun cho từng cập nhật. Bản trì hoãn phép chia dư chỉ hợp lệ khi đã chứng minh không tràn và cũng cần được đo riêng.
- Dữ liệu dày đặc không đại diện cho mọi bài có nhiều hệ số bằng không.
- Các kết quả sát độ phân giải đồng hồ không đủ để đặt ngưỡng cho đầu vào rất nhỏ.

## 7. Chuyển bảng đo thành quy tắc lựa chọn

### 7.1. Cách đơn giản: ngưỡng đã hiệu chỉnh

Với một họ đầu vào có dạng tương đối ổn định, có thể dùng:

~~~text
Nếu một dãy rỗng:
    trả kết quả rỗng

Nếu min(n, m) không vượt ngưỡng S đã đo cho họ đầu vào này:
    nhân trực tiếp

Ngược lại:
    kiểm tra độ dài đệm, bộ nhớ và điều kiện biến đổi
    dùng biến đổi nếu hợp lệ và đáp ứng giới hạn
~~~

\(S\) là tham số của **bản cài đặt và khối lượng công việc**, không phải hằng số toán học. Một thư viện chọn một con số cụ thể không chứng minh rằng con số ấy thích hợp cho lời giải của bạn.

Khi biến đổi không hợp lệ, cần xử lý như một nhánh riêng trong thiết kế thuật toán. Không âm thầm dùng trực tiếp cho một cặp có hàng nghìn tỷ tích.

### 7.2. Cách tổng quát hơn: mô hình chi phí

Một mô hình gần đúng:

\[
\widehat T_D=a\,nm+b(n+m)+c,
\]

\[
\widehat T_F=d\,N\log_2N+eN+f.
\]

Các hệ số gộp chi phí phép toán, truy cập bộ nhớ, cấp phát và khởi động. Có thể hiệu chỉnh từ nhiều dòng đo, hoặc dùng để lý giải xu hướng ngay cả khi không khớp mô hình chính thức.

Sau đó:

~~~text
Tính L và N thực sự cần dùng.

Loại phương án sai điều kiện hoặc vượt bộ nhớ.

Ước tính chi phí của các phương án còn lại.

Chọn trực tiếp nếu chi phí dự đoán nhỏ hơn;
chọn biến đổi nếu nó thắng đủ rõ.

Kiểm tra lại quyết định trên dữ liệu chưa dùng để hiệu chỉnh.
~~~

Đừng dùng phép so \(nm<N\log N\) như một định luật tốc độ: nó đang ngầm coi các hằng số chi phí bằng nhau và bỏ qua các phần còn lại.

Nếu chỉ dùng tích \(nm\) làm ngưỡng, hai cặp có cùng tích vẫn có thể có \(N\) rất khác nhau. Chẳng hạn \((100,100)\) và \((1,10000)\) cùng có 10.000 cặp, nhưng kích thước đệm là 256 và 16.384.

### 7.3. Vùng sát nhau nên ưu tiên điều gì?

Khi hai cách có thời gian gần nhau, ưu tiên nhánh có lợi ích rõ hơn cho lời giải:

- Ít bộ nhớ hơn nếu đang gần giới hạn bộ nhớ.
- Dễ kiểm chứng và ít mã hơn nếu chênh lệch thời gian không đáng kể.
- Ổn định hơn qua nhiều lần đo và nhiều hình dạng đầu vào.

Không đặt điểm chuyển từ một lần chạy duy nhất. Cũng không chọn một ngưỡng quá khít với máy cá nhân đến mức thay đổi nhỏ của môi trường có thể làm tổng thời gian vượt giới hạn.

## 8. Khi so trực tiếp với toàn bộ biến đổi là chưa đủ

### Chỉ cần một phần kết quả

Nếu chỉ cần \(c_0,\ldots,c_{K-1}\), cách trực tiếp có thể chỉ duyệt các cặp thỏa \(i+j<K\):

\[
W_{\text{prefix}}=
\sum_{i=0}^{\min(n,K)-1}
\min\bigl(m,\max(0,K-i)\bigr).
\]

Nếu \(n,m\ge K\), lượng việc này bằng \(K(K+1)/2\), không phải \(nm\). Khi \(K\) nhỏ so với hai độ dài, dùng \(nm\) để chọn nhánh sẽ đánh giá quá cao cách trực tiếp.

Có thể bỏ các hệ số đầu vào chỉ số từ \(K\) trở đi khi chỉ cần tiền tố này. Tuy nhiên, một NTT tuyến tính thông thường trên hai dãy đã cắt vẫn phải đệm đủ cho tích của chúng trước khi lấy tiền tố, trừ khi dùng thuật toán tích chập cắt cụt chuyên biệt.

### Đầu vào thưa

Nếu \(A\) có \(s_A\) hệ số khác không, \(B\) có \(s_B\), có thể duyệt các cặp vị trí khác không với \(s_As_B\) cập nhật.

Cần cộng chi phí tìm và lưu các vị trí này. Nếu vẫn trả về toàn bộ mảng hệ số, còn có chi phí khởi tạo \(O(L)\). Với kết quả dạng từ điển thưa, phải tính thêm chi phí cấu trúc dữ liệu.

### Một toán hạng dùng lại nhiều lần

Nếu nhân nhiều dãy với cùng \(A\), có thể tái sử dụng biến đổi của \(A\) khi dùng cùng độ dài và cùng quy ước biến đổi.

Lần chuẩn bị đầu có chi phí riêng; mỗi lần sau giảm được một biến đổi thuận. Ngưỡng cần đo cho cả giai đoạn chuẩn bị và giai đoạn sử dụng, thay vì mặc định luôn có ba biến đổi cho mỗi lần gọi.

Các tình huống này không phủ định ngưỡng đã đo; chúng thay đổi bài toán mà ngưỡng đó áp dụng.

## 9. Kiểm thử nhánh lai và đọc kết quả chấm

Một hàm nhân lai có thể sai chỉ ở ranh giới chuyển nhánh, dù mỗi nhánh có vẻ đúng trên các ví dụ thông thường.

### Ca kiểm thử chức năng

- Một hoặc cả hai dãy rỗng.
- Độ dài 1, hệ số bằng 0 hoặc bằng \(p-1\).
- Cả hai dãy toàn số không.
- Dãy đơn vị: chỉ một hệ số bằng 1, kiểm tra hiệu ứng dịch chỉ số.
- Độ dài ngay dưới, bằng và ngay trên ngưỡng.
- \(L\) ngay trước, bằng và ngay sau lũy thừa của hai.
- Một dãy rất ngắn, một dãy dài.
- Hệ số âm đã chuẩn hóa, nếu đề cho phép hệ số âm.

Với nhiều ca ngẫu nhiên nhỏ, dùng phép nhân trực tiếp làm đối chứng và so **toàn bộ** hệ số, không chỉ tổng hoặc checksum. Checksum trong chương trình đo có mục đích giữ kết quả được sử dụng, không thay thế việc kiểm tra đúng sai.

### Đọc phản hồi từ hệ thống chấm

| Phản hồi | Hướng kiểm tra liên quan đến lựa chọn thuật toán |
|---|---|
| Wrong Answer | Nhánh ranh giới, đệm thiếu, chuẩn hóa, mô-đun hoặc sai số làm tròn |
| Time Limit Exceeded | Phân bố kích thước thật, quá nhiều phép nhân ngắn, cặp lệch, cấp phát và tiền xử lý lặp lại |
| Memory Limit Exceeded | Hai mảng đệm, bảng nghiệm đơn vị, vùng tạm và dữ liệu còn sống đồng thời |
| Runtime Error | Độ dài biến đổi không hỗ trợ, truy cập ngoài mảng, kích thước hoặc kiểu chỉ số sai |

Bảng chỉ nêu các khả năng cần kiểm tra, không khẳng định nguyên nhân từ mỗi nhãn chấm. Ví dụ, TLE còn có thể đến từ thuật toán bên ngoài tích chập.

## 10. Tự luyện

### Đề bài

1. Hai dãy có độ dài \(n=3,m=200000\), cần toàn bộ tích chập theo \(998244353\). Tính \(L,N,nm\), rồi giải thích vì sao không nên chọn NTT chỉ vì tổng độ dài lớn.
2. Một chương trình dùng điều kiện \(n+m>1000\) để luôn chuyển sang NTT. Hãy chỉ ra hai nhóm dữ liệu cần đưa vào phép đo để kiểm tra điều kiện này.
3. Hai dãy đều có độ dài 100000, nhưng chỉ cần 20 hệ số đầu. Có bao nhiêu cập nhật trực tiếp thực sự cần thiết nếu chỉ duyệt các cặp có đóng góp?
4. Bản nhân trực tiếp thắng ở một kích thước trong một lần chạy, nhưng thua ở phần lớn các lần còn lại. Có nên đặt ngưỡng theo lần thắng đó không?
5. Bạn đã tăng tốc NTT bằng cách lưu sẵn nghiệm đơn vị và tái sử dụng bộ đệm. Ngưỡng cũ có thể giữ nguyên mà không đo lại không?

### Gợi ý tự đối chiếu

1. \(L=200002\), \(N=262144\), \(nm=600000\). Nhân trực tiếp chỉ cần ba lượt theo dãy dài; cần so với chi phí thực của biến đổi trên 262144 phần tử. Chưa có số đo thì chưa khẳng định bên thắng.
2. Ít nhất cần ca cân bằng và ca cực lệch. Thêm các ca gần bước nhảy của độ dài đệm để kiểm tra độ ổn định.
3. Vì hai dãy đều dài hơn 20, có \(20\cdot21/2=210\) cặp. Không cần duyệt \(10^{10}\) cặp.
4. Không. Cần nhiều lần đo, thống kê đại diện và dữ liệu xác nhận độc lập; lần thắng đơn lẻ có thể là nhiễu.
5. Không nên mặc định giữ nguyên. Chi phí biến đổi đã thay đổi, nên điểm chuyển có thể thay đổi theo.

## 11. Ghi nhớ khi chọn lời giải

Trước một phép tích chập, hãy trả lời lần lượt:

1. Cần toàn bộ kết quả hay chỉ một phần?
2. Có thực sự cần duyệt \(nm\) cặp, hay có thể khai thác độ thưa và độ ngắn?
3. Độ dài đệm \(N\) là bao nhiêu?
4. Phép biến đổi có đúng với mô-đun, độ chính xác và giới hạn bộ nhớ không?
5. Bản cài đặt thực tế thắng từ vùng kích thước nào?
6. Ngưỡng đó còn tốt trong tổng thời gian của lời giải không?

**Chọn nhân trực tiếp vì nó làm ít việc hơn hoặc đo được là nhanh hơn ở vùng đang xét; chọn biến đổi vì nó giải quyết lượng việc lớn hiệu quả hơn. Không chọn chỉ vì tên thuật toán hoặc độ phức tạp tiệm cận.**
