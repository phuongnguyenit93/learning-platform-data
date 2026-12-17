# Biến lời giải vét cạn thành oracle và xây dựng stress test

Trong một bài thi lập trình, lời giải chậm chưa chắc là công sức bỏ đi. Nếu nó đơn giản và đúng trên dữ liệu nhỏ, ta có thể giữ lại làm **oracle**: chương trình tham chiếu dùng để kiểm tra lời giải tối ưu.

Bài này xây dựng một quy trình hoàn chỉnh: viết vét cạn, tạo dữ liệu hợp lệ, chạy hai lời giải, phát hiện khác biệt, lưu ca lỗi và thu nhỏ nó. Ví dụ xuyên suốt là đếm đoạn con có tổng bằng một giá trị cho trước.

## 1. Mục tiêu và giới hạn của phương pháp

Sau bài học, bạn có thể:

- Chọn miền dữ liệu đủ nhỏ để oracle chạy nhanh nhưng vẫn làm lộ lỗi của lời giải tối ưu.
- Tách bộ sinh dữ liệu, oracle, lời giải cần kiểm tra và bộ so sánh.
- Tạo stress test có seed tái hiện được và in ra đầy đủ đầu vào gây lỗi.
- Phân biệt kiểm tra tính đúng đắn với đo thời gian, bộ nhớ.
- Dùng phản ví dụ để sửa lỗi có căn cứ thay vì sửa ngẫu nhiên theo kết quả chấm.

**Stress test** là việc chạy nhiều ca kiểm thử, thường có sinh ngẫu nhiên hoặc sinh theo mẫu, để tìm trường hợp chương trình sai hoặc không đáp ứng yêu cầu. Trong bài này, hình thức chính là **kiểm thử đối chiếu**: oracle và lời giải tối ưu cùng nhận một đầu vào, sau đó so sánh kết quả.

Một trăm nghìn lần đối chiếu thành công chỉ có nghĩa là chưa tìm thấy lỗi trong những ca đã chạy. Nó không thay thế chứng minh thuật toán, kiểm tra tràn số hay phân tích độ phức tạp.

## 2. Bài toán mẫu: đếm đoạn con có tổng bằng K

Cho dãy số nguyên `a[0..n-1]` và số nguyên `K`. Đếm số cặp chỉ số `(l, r)` thỏa mãn:

- `0 ≤ l ≤ r < n`;
- `a[l] + a[l+1] + ... + a[r] = K`.

Chỉ đếm đoạn con **không rỗng**. Hai đoạn có cùng các giá trị nhưng khác vị trí vẫn được tính riêng.

### Ràng buộc

- `1 ≤ n ≤ 200000`;
- `-10^9 ≤ a[i] ≤ 10^9`;
- `-10^14 ≤ K ≤ 10^14`.

### Đầu vào

Dòng đầu chứa `n K`. Dòng tiếp theo chứa `n` phần tử của dãy.

### Đầu ra

Một số nguyên duy nhất: số đoạn con thỏa mãn.

Ví dụ:

~~~text
4 0
1 -1 1 -1
~~~

Kết quả:

~~~text
4
~~~

Bốn đoạn theo chỉ số bắt đầu từ 0 là `[0,1]`, `[0,3]`, `[1,2]`, `[2,3]`.

Dãy có số âm, vì vậy không được mặc định rằng tổng tăng khi mở rộng đoạn. Cách hai con trỏ dùng cho dãy số không âm không tự động áp dụng được ở đây.

## 3. Tạo oracle bằng lời giải vét cạn

### 3.1. Ưu tiên cấu trúc dễ kiểm chứng

Với mỗi vị trí trái `l`, mở rộng vị trí phải `r` từ `l` đến `n-1`, duy trì tổng hiện tại và đếm khi tổng bằng `K`.

~~~cpp
using i64 = long long;

i64 brute(const std::vector<i64>& a, i64 k) {
    i64 answer = 0;
    int n = static_cast<int>(a.size());

    for (int l = 0; l < n; ++l) {
        i64 sum = 0;
        for (int r = l; r < n; ++r) {
            sum += a[r];
            if (sum == k) {
                ++answer;
            }
        }
    }
    return answer;
}
~~~

Mỗi đoạn không rỗng có đúng một cặp `(l,r)`. Hai vòng lặp duyệt mỗi cặp như vậy đúng một lần. Trước phép so sánh tại `r`, biến `sum` đúng bằng tổng từ `l` đến `r`, nên oracle đếm đúng các đoạn cần tìm.

- Thời gian: `O(n²)`.
- Bộ nhớ phụ: `O(1)`, không tính dãy đầu vào.

Không cộng lại toàn bộ đoạn ở mỗi cặp chỉ số, vì điều đó biến oracle thành `O(n³)` mà không làm nó dễ hiểu hơn đáng kể.

### 3.2. Giới hạn miền chạy oracle

Oracle chỉ cần phục vụ dữ liệu nhỏ. Chẳng hạn, với `n ≤ 40`, mỗi ca xét nhiều nhất:

`40 × 41 / 2 = 820` đoạn.

Với `n = 200000`, số đoạn là `20000100000`, không phù hợp cho vòng đối chiếu lặp lại.

Giữ nguyên hợp đồng bài toán, chỉ thu nhỏ kích thước. Không vô tình bỏ số âm, bỏ `K = 0` hoặc buộc mọi phần tử khác nhau nếu đề không có các điều kiện đó.

### 3.3. Oracle cũng phải được kiểm tra

Oracle không đúng chỉ vì nó mang tên oracle. Trước khi dùng, đối chiếu vài ca tính tay:

| Dãy | K | Đáp án | Điều cần kiểm tra |
|---|---:|---:|---|
| `[0]` | 0 | 1 | Không đếm thêm đoạn rỗng |
| `[1]` | 1 | 1 | Đoạn bắt đầu ở phần tử đầu |
| `[1]` | 0 | 0 | Không có lời giải |
| `[1,-1,1,-1]` | 0 | 4 | Tổng tiền tố lặp |
| `[0,0,0,0]` | 0 | 10 | Nhiều đoạn cùng thỏa mãn |
| `[-3,-2,-1]` | -3 | 2 | Giá trị và mục tiêu âm |
| `[1,2,3]` | 7 | 0 | Mục tiêu không đạt được |

Tránh viết oracle bằng chính công thức và thứ tự cập nhật của lời giải tối ưu. Hai bản sao của cùng một lỗi sẽ luôn đồng ý với nhau.

## 4. Lời giải cần kiểm tra: đếm tổng tiền tố

Đặt `P[0] = 0`, `P[j] = a[0] + ... + a[j-1]`. Tổng đoạn `[l,r]` là:

`P[r+1] - P[l]`.

Do đó cần đếm các cặp `i < j` sao cho:

`P[i] = P[j] - K`.

Khi đã tính tổng tiền tố hiện tại `prefix = P[j]`, ta cần biết có bao nhiêu tiền tố **trước nó** bằng `prefix - K`.

~~~cpp
i64 fast(const std::vector<i64>& a, i64 k) {
    std::map<i64, i64> frequency;
    frequency[0] = 1;

    i64 prefix = 0;
    i64 answer = 0;

    for (i64 x : a) {
        prefix += x;

        auto it = frequency.find(prefix - k);
        if (it != frequency.end()) {
            answer += it->second;
        }

        ++frequency[prefix];
    }

    return answer;
}
~~~

Hai chi tiết quyết định:

1. `frequency[0] = 1` biểu diễn tiền tố rỗng trước phần tử đầu. Thiếu nó sẽ bỏ sót một số đoạn bắt đầu tại chỉ số 0.
2. **Truy vấn trước, thêm tiền tố hiện tại sau.** Nếu thêm trước, khi `K = 0` chương trình đếm cả cặp tiền tố có cùng vị trí, tương ứng với đoạn rỗng.

Trước mỗi truy vấn, bảng chỉ chứa các `P[i]` với `i < j`. Mỗi tiền tố khớp tạo thành một đoạn kết thúc tại `j-1`. Sau khi đếm xong, thêm `P[j]` để dùng cho các bước sau.

Ở đây dùng `std::map` để có thời gian `O(n log n)` và bộ nhớ `O(n)`. Nếu chuyển sang bảng băm, phải phân biệt thời gian kỳ vọng với bảo đảm trong trường hợp xấu nhất.

### Kiểu số

Theo ràng buộc:

- Trị tuyệt đối của tổng tiền tố không quá `2 × 10^14`.
- Trị tuyệt đối của `prefix - K` không quá `3 × 10^14`.
- Số đoạn tối đa là `20000100000`.

Các đại lượng này nằm trong số nguyên có dấu 64 bit, nhưng đáp án không nằm trong số nguyên có dấu 32 bit. Dùng kiểu 64 bit cho phần tử, tổng, khóa của bảng đếm, tần suất và đáp án. Khi tính công thức bằng `n`, cũng phải ép phép nhân sang 64 bit, ví dụ `1LL * n * (n + 1) / 2`.

## 5. Kiến trúc của một bộ stress test

~~~text
seed + chỉ số ca
       |
       v
  bộ sinh dữ liệu
       |
       +------------+
       |            |
       v            v
    oracle      lời giải nhanh
       |            |
       +-----+------+
             v
          so sánh
             |
       khác nhau?
        /        \
      có        không
      |            |
 in đầu vào,     ca tiếp theo
 seed, kết quả
~~~

Bốn thành phần nên tách biệt:

| Thành phần | Trách nhiệm |
|---|---|
| Bộ sinh | Tạo đầu vào đúng ràng buộc, đa dạng về cấu trúc |
| Oracle | Tính đáp án bằng cách đơn giản trên dữ liệu nhỏ |
| Lời giải nhanh | Hàm hoặc chương trình thật cần kiểm tra |
| Bộ so sánh | Quyết định hai kết quả có tương đương theo đề không |

Với ví dụ này, đầu ra chỉ là một số nguyên nên so sánh bằng `expected == actual`.

Nếu đề cho nhiều phương án hợp lệ, không so sánh chuỗi đầu ra một cách máy móc. Hãy kiểm tra từng phương án có hợp lệ không, rồi so sánh giá trị tối ưu nếu đề yêu cầu. Với số thực, dùng quy tắc sai số của đề, không tự chọn một ngưỡng tùy ý.

## 6. Thiết kế bộ sinh: ngẫu nhiên có chủ đích

Một bộ sinh chỉ lấy số dương trong khoảng rộng có thể chạy rất lâu mà không tạo được ca chứa tổng tiền tố lặp. Ngược lại, dãy toàn 0 làm lỗi thứ tự cập nhật xuất hiện ngay.

Nên trộn nhiều nhóm:

| Nhóm | Lỗi dễ bị phát hiện |
|---|---|
| `n = 1` | Sai biên, đếm đoạn rỗng, quên tiền tố ban đầu |
| Toàn số 0, `K = 0` | Cập nhật trước truy vấn, đếm thiếu số lần xuất hiện |
| Mọi phần tử bằng nhau | Sai khi nhiều giá trị trùng |
| Hai giá trị đối nhau xen kẽ | Tổng tiền tố lặp nhiều lần |
| Toàn dương hoặc toàn âm | Giả định sai về dấu, xử lý mục tiêu âm |
| Nhiều số 0 xen vài giá trị lớn | Biên số học và cấu trúc thưa |
| Giá trị sát giới hạn | Dùng nhầm kiểu 32 bit |
| K lấy từ tổng một đoạn có thật | Bảo đảm có ít nhất một lời giải |
| K rất lớn hoặc rất nhỏ | Các lần truy vấn không có khóa phù hợp |

Không phải mọi lỗi kiểu số đều lộ ra với số nhỏ. Ví dụ, vài phần tử gần `10^9` đã có thể làm tràn tổng 32 bit, dù dãy chỉ dài 4.

Ngược lại, lỗi tràn **đáp án** 32 bit cần nhiều đoạn. Vì vậy vẫn phải có ca lớn được kiểm tra bằng công thức, không chỉ stress với oracle nhỏ.

## 7. Chương trình stress test C++17 hoàn chỉnh

Chương trình dưới đây chứa cả oracle, lời giải nhanh, các ca cố định và bộ sinh. Mỗi hàm tạo trạng thái riêng, không sửa dãy đầu vào.

Cách dùng:

- Tham số thứ nhất: seed, mặc định `123456789`.
- Tham số thứ hai: số ca ngẫu nhiên, mặc định `50000`.
- Nếu sai: in đầu vào đầy đủ ra stdout, thông tin chẩn đoán ra stderr và trả mã thoát 1.
- Nếu không tìm thấy khác biệt: chỉ in thông báo lên stderr và trả mã thoát 0.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using i64 = long long;
using u64 = uint64_t;

struct Test {
    vector<i64> a;
    i64 k;
};

i64 brute(const vector<i64>& a, i64 k) {
    i64 answer = 0;
    int n = static_cast<int>(a.size());

    for (int l = 0; l < n; ++l) {
        i64 sum = 0;
        for (int r = l; r < n; ++r) {
            sum += a[r];
            if (sum == k) {
                ++answer;
            }
        }
    }
    return answer;
}

i64 fast(const vector<i64>& a, i64 k) {
    map<i64, i64> frequency;
    frequency[0] = 1;

    i64 prefix = 0;
    i64 answer = 0;

    for (i64 x : a) {
        prefix += x;

        auto it = frequency.find(prefix - k);
        if (it != frequency.end()) {
            answer += it->second;
        }

        ++frequency[prefix];
    }
    return answer;
}

struct Generator {
    mt19937_64 rng;

    explicit Generator(u64 seed) : rng(seed) {}

    i64 pick(i64 lo, i64 hi) {
        // Chỉ dùng với các khoảng nhỏ, hợp lệ trong bài này.
        u64 width = static_cast<u64>(hi - lo + 1);
        return lo + static_cast<i64>(rng() % width);
    }

    Test next() {
        int n = static_cast<int>(pick(1, 40));
        int mode = static_cast<int>(pick(0, 7));
        vector<i64> a(n);

        i64 c = pick(-6, 6);
        if (c == 0) c = 1;

        const i64 pool[] = {
            -1000000000LL, -1, 0, 1, 1000000000LL
        };

        for (int i = 0; i < n; ++i) {
            if (mode == 0) {
                a[i] = pick(-5, 5);
            } else if (mode == 1) {
                a[i] = 0;
            } else if (mode == 2) {
                a[i] = c;
            } else if (mode == 3) {
                a[i] = (i % 2 == 0 ? c : -c);
            } else if (mode == 4) {
                a[i] = pick(1, 8);
            } else if (mode == 5) {
                a[i] = pick(-8, -1);
            } else if (mode == 6) {
                a[i] = (pick(0, 3) == 0
                        ? (pick(0, 1) == 0
                           ? -1000000000LL : 1000000000LL)
                        : 0);
            } else {
                a[i] = pool[static_cast<int>(pick(0, 4))];
            }
        }

        i64 k = pick(-20, 20);
        int targetMode = static_cast<int>(pick(0, 5));

        if (targetMode == 0) {
            // Chọn tổng một đoạn không rỗng có thật.
            int l = static_cast<int>(pick(0, n - 1));
            int r = static_cast<int>(pick(l, n - 1));
            k = 0;
            for (int i = l; i <= r; ++i) k += a[i];
        } else if (targetMode == 1) {
            k = 0;
        } else if (targetMode == 2) {
            k = 100000000000000LL;
        } else if (targetMode == 3) {
            k = -100000000000000LL;
        }

        return {a, k};
    }
};

void printInput(const Test& t) {
    cout << t.a.size() << ' ' << t.k << '\n';
    for (size_t i = 0; i < t.a.size(); ++i) {
        if (i != 0) cout << ' ';
        cout << t.a[i];
    }
    cout << '\n';
}

bool check(const Test& t, u64 seed, const string& label) {
    i64 expected = brute(t.a, t.k);
    i64 actual = fast(t.a, t.k);

    if (expected == actual) return true;

    cerr << "MISMATCH\n"
         << "seed=" << seed << " case=" << label << '\n'
         << "expected=" << expected << " actual=" << actual << '\n';
    printInput(t);
    return false;
}

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    u64 seed = (argc > 1 ? stoull(argv[1]) : 123456789ULL);
    u64 rounds = (argc > 2 ? stoull(argv[2]) : 50000ULL);

    vector<Test> fixed = {
        {{0}, 0},
        {{1}, 1},
        {{1}, 0},
        {{1, -1, 1, -1}, 0},
        {{0, 0, 0, 0}, 0},
        {{-3, -2, -1}, -3},
        {{1, 2, 3}, 7},
        {{1000000000LL, 1000000000LL,
          1000000000LL, 1000000000LL}, 4000000000LL},
        {{1000000000LL, -1000000000LL,
          1000000000LL, -1000000000LL}, 0}
    };

    for (size_t i = 0; i < fixed.size(); ++i) {
        if (!check(fixed[i], seed, "fixed:" + to_string(i))) {
            return 1;
        }
    }

    Generator generator(seed);
    for (u64 i = 0; i < rounds; ++i) {
        Test t = generator.next();
        if (!check(t, seed, "random:" + to_string(i))) {
            return 1;
        }
    }

    cerr << "OK: " << fixed.size() << " fixed cases, "
         << rounds << " random cases; seed=" << seed << '\n';
    return 0;
}
~~~

Ví dụ biên dịch và chạy trong môi trường có GCC cùng shell hỗ trợ chuyển hướng:

~~~sh
g++ -std=c++17 -O2 -Wall -Wextra -Wshadow stress.cpp -o stress
./stress 123456789 50000 > fail.in
~~~

Nếu không có khác biệt, `fail.in` rỗng là bình thường. Nếu có khác biệt, file chứa đúng định dạng đầu vào của bài, còn thông báo lỗi nằm trên stderr. Lưu ngay file này trước khi chạy lại với cùng tên đích vì phép chuyển hướng có thể ghi đè nó.

Bộ sinh dùng phép chia dư để lựa chọn, có thể có độ lệch xác suất rất nhỏ. Mục đích ở đây là kiểm tra lỗi, không phải tạo mẫu thống kê đều tuyệt đối. Các mẫu có chủ đích và ca cố định vẫn là phần quan trọng của độ phủ.

### Seed giúp gì?

Seed cố định giúp tái hiện chuỗi sinh khi dùng lại cùng chương trình và cấu hình. Tuy nhiên, sửa thứ tự các lần gọi bộ sinh có thể làm ca thứ 100 thay đổi. **Đầu vào lỗi đã lưu là bằng chứng bền vững hơn chỉ ghi seed và số thứ tự.**

Đừng dùng thời gian hiện tại làm seed mà không in nó ra. Cũng đừng thay seed liên tục khi chưa hiểu một phản ví dụ đã tìm thấy.

## 8. Chủ động cấy lỗi để kiểm tra bộ kiểm thử

Một bộ stress test có thể luôn báo thành công vì gọi nhầm cùng một hàm hai lần, vì bộ sinh quá hẹp hoặc vì bộ so sánh bỏ qua đáp án. Cấy một lỗi đã biết vào bản thử nghiệm là cách kiểm tra rằng bộ kiểm thử thực sự phản ứng.

### Lỗi A: quên tiền tố rỗng

Xóa:

~~~cpp
frequency[0] = 1;
~~~

Ca `a = [1], K = 1` phải trả về 1, nhưng lời giải lỗi trả về 0.

### Lỗi B: thêm trước khi truy vấn

Thay thứ tự trong vòng lặp thành:

~~~cpp
prefix += x;
++frequency[prefix];

auto it = frequency.find(prefix - k);
if (it != frequency.end()) {
    answer += it->second;
}
~~~

Với `a = [0], K = 0`, oracle trả về 1, còn bản lỗi trả về 2. Nó đã đếm thêm đoạn rỗng.

### Lỗi C: lưu tổng trong int

Dãy bốn phần tử đều bằng `1000000000`, với `K = 4000000000`, có đúng một đoạn thỏa mãn. Tổng tiền tố vượt phạm vi số nguyên có dấu 32 bit. Tràn số có dấu trong C++ là hành vi không xác định, không nên suy luận rằng nó luôn quay vòng theo một cách cố định.

Sau khi xác nhận bộ kiểm thử bắt được lỗi cố ý, khôi phục bản đúng rồi mới tiếp tục. Đây là kiểm tra độ nhạy của bộ kiểm thử, không phải chứng minh nó bao phủ mọi lỗi.

## 9. Khi phát hiện khác biệt: đừng sửa vội

Một lần `MISMATCH` chỉ chứng minh hai kết quả khác nhau. Chưa chắc lời giải nhanh là phía sai.

Thực hiện theo thứ tự:

1. **Lưu đầu vào đầy đủ**, seed, chỉ số ca, hai kết quả và bản mã đang dùng.
2. Chạy lại đúng ca đó. Nếu kết quả thay đổi, kiểm tra biến chưa khởi tạo, trạng thái dùng chung và hành vi không xác định.
3. Kiểm tra đầu vào có hợp lệ theo đề không.
4. Tính tay hoặc liệt kê các đoạn của ca nhỏ để kiểm tra oracle.
5. Thu nhỏ ca lỗi để nhìn ra điều kiện gây sai.
6. Sửa nguyên nhân, rồi thêm ca lỗi vào tập cố định.
7. Chạy lại các ca cũ và nhiều seed mới.

Không chỉ sửa sao cho qua một phản ví dụ. Hãy diễn đạt được bất biến đã bị vi phạm. Ví dụ: “Bảng tần suất phải chỉ chứa các tiền tố đứng trước vị trí hiện tại.”

### Nếu hai hàm cùng sửa dữ liệu

Ví dụ một bài khác cần sắp xếp dãy trong lời giải nhanh. Nếu oracle nhận dãy sau khi nó bị sửa, hai hàm không còn giải cùng đầu vào ban đầu.

Cách tránh:

- Truyền tham chiếu hằng nếu không cần sửa.
- Nếu cần sửa, mỗi hàm nhận một bản sao riêng.
- Không dùng chung bảng đếm, mảng đánh dấu hay biến toàn cục chưa được đặt lại.

Đối chiếu trong cùng một tiến trình rất tiện cho thuật toán. Tuy nhiên, nó có thể bỏ sót lỗi đọc dữ liệu, in kết quả và xử lý nhiều test. Trước khi nộp, còn phải chạy chương trình hoàn chỉnh qua stdin/stdout đúng định dạng đề.

## 10. Thu nhỏ phản ví dụ

Một dãy dài 40 phần tử có thể gây lỗi do đúng một phần tử 0. Ca nhỏ sẽ giúp giải thích lỗi tốt hơn một bản ghi dài.

Gọi:

`fails(t) = (brute(t.a, t.k) != fast(t.a, t.k))`.

Bắt đầu với ca đã xác nhận `fails(t) = true`. Thử lần lượt các biến đổi:

1. Xóa một phần tử, nhưng giữ `n ≥ 1`.
2. Đưa một phần tử về 0.
3. Chia một phần tử cho 2, làm tròn về 0.
4. Đưa `K` về 0 hoặc chia `K` cho 2.

**Chỉ nhận biến đổi nếu đầu vào còn hợp lệ và vẫn gây khác biệt.** Xóa một phần tử cũng phải cập nhật `n` khi xuất lại dữ liệu.

Mã giả:

~~~text
lặp:
    đã_thay_đổi = false
    tạo các ứng viên nhỏ hơn từ ca hiện tại
    với mỗi ứng viên:
        nếu hợp lệ và vẫn gây lỗi:
            nhận ứng viên
            đã_thay_đổi = true
            bắt đầu lại vòng lặp
    nếu không thay đổi:
        dừng
~~~

Để tránh vòng lặp, mỗi bước được nhận phải giảm một thước đo, chẳng hạn cặp:

`(n, |K| + tổng |a[i]|)`

theo thứ tự từ điển. Bỏ qua ứng viên giống hệt ca hiện tại. Với ràng buộc bài này, tổng trị tuyệt đối nói trên vẫn nằm trong 64 bit.

Cách tham lam này chỉ tìm ca không thu nhỏ thêm được bằng các phép đang thử, không bảo đảm nhỏ nhất toàn cục. Nó cũng không cần giữ nguyên đáp án ban đầu; chỉ cần giữ tính chất lỗi và tính hợp lệ.

Với ca lỗi do tràn số, đưa mọi giá trị về nhỏ có thể làm lỗi biến mất. Khi đó giữ các giá trị lớn cần thiết là đúng, không phải quá trình thu nhỏ thất bại.

## 11. Bổ sung khi oracle không đủ hoặc quá chậm

### 11.1. Vét cạn toàn bộ một miền rất nhỏ

Thay vì chỉ ngẫu nhiên, có thể liệt kê mọi dãy:

- `1 ≤ n ≤ 6`;
- mỗi phần tử thuộc `{-1, 0, 1}`;
- `K` từ `-6` đến `6`.

Số lần đối chiếu là:

`13 × (3 + 3² + ... + 3⁶) = 14196`.

Điều này bao phủ hoàn toàn miền đã chọn và đặc biệt hữu ích với lỗi biên, lặp giá trị và số âm. Nó không kiểm tra được lỗi chỉ xuất hiện ở giá trị lớn hoặc kích thước lớn.

### 11.2. Kiểm tra quan hệ giữa các đầu vào

Không cần biết đáp án cụ thể để biết một số phép biến đổi phải giữ nguyên đáp án:

- **Đảo ngược dãy:** mỗi đoạn cũ tương ứng với một đoạn mới có cùng tổng.
- **Đổi dấu cả dãy và K:** phương trình tổng bằng K vẫn tương đương.
- **Nhân cả dãy và K với cùng số nguyên khác 0:** giữ số đoạn thỏa mãn, nếu dữ liệu mới vẫn trong ràng buộc và mọi phép tính an toàn.

Đây là kiểm thử theo quan hệ biến đổi. Nó bổ sung cho đối chiếu oracle, nhưng một chương trình luôn trả về 0 vẫn có thể thỏa cả ba quan hệ. Không dùng nó một mình để kết luận đúng.

### 11.3. Ca lớn có đáp án bằng công thức

Với dãy gồm `n` số 0:

- `K = 0`: đáp án là `n(n+1)/2`;
- `K ≠ 0`: đáp án là 0.

Chạy riêng lời giải nhanh ở `n = 200000, K = 0` và so với `20000100000`. Không gọi oracle bậc hai trên ca này. Đây là phép kiểm tra tràn đáp án và quy mô mà bộ sinh nhỏ không thay thế được.

## 12. Kiểm tra lỗi chạy và hiệu năng riêng

Bộ kiểm thử ở trên so sánh hai giá trị trả về. Nếu chương trình gặp lỗi truy cập bộ nhớ trước khi so sánh, nó có thể dừng mà chưa kịp in đầu vào.

Trong quá trình phát triển:

- Dùng cảnh báo trình biên dịch.
- Khi công cụ hỗ trợ, chạy bản có AddressSanitizer và UndefinedBehaviorSanitizer để tìm truy cập sai và một số hành vi không xác định.
- Với chương trình dễ bị crash, ghi ca hiện tại ra file **trước** khi gọi nó, hoặc chạy từng lời giải trong tiến trình riêng.
- Nếu dùng tiến trình riêng, kiểm tra mã thoát, timeout và việc phân tích đầu ra, không chỉ so sánh văn bản.

Phân biệt các nhóm kiểm tra:

| Nhóm | Dữ liệu | Cách đánh giá |
|---|---|---|
| Đối chiếu tính đúng | Nhỏ, nhiều cấu trúc | Oracle bằng lời giải nhanh |
| Số học | Giá trị lớn, đáp án lớn | Công thức, kiểu số, công cụ phát hiện lỗi |
| Định dạng và trạng thái | Chương trình hoàn chỉnh, nhiều test nếu đề có | Đọc/ghi và đặt lại dữ liệu đúng |
| Hiệu năng | Kích thước tối đa và cấu trúc bất lợi | Thời gian, bộ nhớ trong môi trường phù hợp |

Không đo hiệu năng bằng tổng thời gian chạy cả oracle và bộ sinh rồi kết luận lời giải nhanh bị chậm. Đo riêng bản tối ưu với cờ biên dịch và cấu hình gần môi trường chấm; bản có sanitizer có chi phí khác.

Nếu hệ thống chấm báo:

- **Wrong Answer:** dùng nhóm sinh nhắm vào giả định còn thiếu, định dạng, kiểu số và biên.
- **Runtime Error:** ưu tiên truy cập bộ nhớ, chia cho 0, đệ quy sâu và trạng thái chưa khởi tạo.
- **Time Limit Exceeded:** kiểm tra độ phức tạp, cấu trúc bất lợi và tổng kích thước qua mọi test.

Không suy ra thuật toán đúng chỉ vì đã tránh được lỗi chạy, hoặc đủ nhanh chỉ vì qua vài ca nhỏ.

## 13. Bài tự luyện

### Bài 1: kiểm tra độ nhạy

Trên một bản sao của chương trình, lần lượt cấy từng lỗi:

1. Bỏ tiền tố rỗng.
2. Chuyển cập nhật tần suất lên trước truy vấn.
3. Đổi đáp án sang `int`.

Với mỗi lỗi, ghi lại ca nào bắt được và giải thích tại sao. Không để nhiều lỗi cùng tồn tại, vì chúng có thể che lấp nhau.

### Bài 2: mở rộng bộ sinh

Thêm một nhóm có nhiều tổng tiền tố trùng nhưng không toàn số 0. Viết rõ nhóm đó nhắm vào giả định nào. Chạy nhiều seed và giữ lại mọi ca lỗi mới thành kiểm thử hồi quy.

### Bài 3: triển khai thu nhỏ

Viết hàm thu nhỏ dùng các phép ở mục 10. Sau mỗi lần nhận ứng viên, xác nhận:

- đầu vào vẫn đúng ràng buộc;
- vẫn có khác biệt;
- thước đo đã giảm.

### Tự đối chiếu

- Lỗi thứ nhất có phản ví dụ `[1], K = 1`.
- Lỗi thứ hai có phản ví dụ `[0], K = 0`.
- Lỗi thứ ba không nhất thiết bị bắt bởi dãy dài tối đa 40. Dãy 200000 số 0 với `K = 0` có đáp án vượt 32 bit; dùng công thức thay oracle.
- Một nhóm phù hợp cho bài 2 là lặp các cặp `x, -x`, có thể xen số 0. Nó tạo nhiều lần trở lại cùng tổng tiền tố.

## 14. Checklist trước khi nộp

- [ ] Oracle đủ đơn giản, đã qua vài ca tính tay và không dùng lại logic dễ sai của lời giải nhanh.
- [ ] Bộ sinh chỉ tạo dữ liệu hợp lệ, có cả mẫu ngẫu nhiên lẫn mẫu có chủ đích.
- [ ] Hai lời giải thực sự nhận cùng dữ liệu, không chia sẻ trạng thái bị sửa.
- [ ] So sánh theo hợp đồng đầu ra của đề.
- [ ] Có seed, đầu vào lỗi đầy đủ và cách chạy lại.
- [ ] Các lỗi đã sửa đều trở thành ca cố định.
- [ ] Đã kiểm tra số học, định dạng đầu vào/đầu ra và hiệu năng riêng.
- [ ] Có lập luận đúng đắn và độ phức tạp, không chỉ dựa vào thông báo OK.

Giá trị lớn nhất của stress test không phải số lượng ca đã chạy, mà là khả năng biến một nghi ngờ mơ hồ thành một đầu vào nhỏ, tái hiện được và giải thích được.

