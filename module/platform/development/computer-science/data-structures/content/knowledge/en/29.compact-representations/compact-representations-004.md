# Vector bit với các phép rank và select

Trong module `COMPUTER_SCIENCE_DATA_STRUCTURES`, ta lựa chọn cấu trúc dữ liệu dựa trên bất biến cần duy trì và chi phí thời gian, bộ nhớ của các thao tác. Khi mỗi phần tử chỉ biểu diễn một trạng thái đúng/sai, lưu từng giá trị bằng một byte hoặc một số nguyên thường lãng phí bộ nhớ. **Vector bit** đóng gói nhiều trạng thái vào các bit của một số nguyên máy. Hai phép toán `rank` và `select` bổ sung khả năng đếm số bit có giá trị cần tìm trong một tiền tố và xác định vị trí của phần tử thứ \(k\).

Các kỹ thuật này hữu ích trong bitmap, chỉ mục nén, cấu trúc dữ liệu gọn cho cây và đồ thị, cũng như những hệ thống cần ánh xạ giữa vị trí logic và dữ liệu được lưu trữ. Chúng minh họa cách một biểu diễn nhỏ có thể hỗ trợ các truy vấn giàu thông tin mà không cần giải nén toàn bộ dãy.

## 1. Vector bit và bất biến biểu diễn

Một vector bit là dãy:

\[
B = B[0], B[1], \ldots, B[n-1], \qquad B[i] \in \{0,1\}.
\]

Mỗi vị trí chỉ có hai trạng thái. Ví dụ, một bitmap có thể dùng bit 1 để đánh dấu một hồ sơ đang hoạt động và bit 0 để đánh dấu hồ sơ đã bị vô hiệu hóa. Một vector khác có thể ghi nhận ô nào trong lưới đã được thăm, cạnh nào tồn tại, hoặc phần tử nào thỏa một bộ lọc.

Nếu máy xử lý một từ có \(w\) bit, ta có thể lưu khoảng \(w\) phần tử trong một từ. Với quy ước trong bài này, bit tại chỉ số \(i\) nằm ở:

- Từ có chỉ số \(q = \lfloor i/w \rfloor\).
- Vị trí \(r = i \bmod w\) trong từ đó.

Ta quy ước vị trí \(r=0\) là bit thấp nhất (least significant bit). Một hệ thống có thể chọn thứ tự bit khác, nhưng mọi thao tác đọc, ghi, nén và giải nén phải dùng cùng một quy ước.

**Bất biến quan trọng:** chỉ \(n\) bit đầu tiên thuộc vector. Nếu từ cuối còn các bit đệm do số phần tử không chia hết cho \(w\), các bit đệm không được tính vào kết quả truy vấn. Ví dụ, vector có 70 phần tử dùng hai từ 64 bit; 58 bit còn lại của từ thứ hai là vùng đệm, không phải phần tử của vector.

Đóng gói bit giúp phần dữ liệu chính dùng xấp xỉ \(n\) bit thay vì \(n\) byte nếu mỗi trạng thái được lưu bằng một byte. Tuy nhiên, thao tác chèn hoặc xóa ở giữa có thể phải dịch chuyển nhiều bit và cập nhật chỉ mục phụ. Vector bit đặc biệt phù hợp với dữ liệu có kích thước ổn định hoặc có nhiều truy vấn đọc.

## 2. Định nghĩa rank và select

Hai phép toán cần một quy ước chỉ số rõ ràng. Bài này dùng **chỉ số vị trí bắt đầu từ 0**, **rank nhận độ dài tiền tố**, còn **select nhận thứ tự phần tử bắt đầu từ 1**.

### 2.1. Rank: đếm trong một tiền tố

\(\operatorname{rank}_1(i)\) là số bit 1 trong tiền tố có độ dài \(i\), tức các vị trí từ 0 đến \(i-1\):

\[
\operatorname{rank}_1(i) = \sum_{0 \le j < i} B[j], \qquad 0 \le i \le n.
\]

Đây là định nghĩa **loại trừ vị trí \(i\)** (exclusive prefix). Vì vậy:

- \(\operatorname{rank}_1(0)=0\): tiền tố rỗng không có bit 1.
- \(\operatorname{rank}_1(i+1)-\operatorname{rank}_1(i)=B[i]\).
- \(\operatorname{rank}_1(n)\) là tổng số bit 1 trong toàn vector.

Tương tự, số bit 0 trong tiền tố là:

\[
\operatorname{rank}_0(i) = i - \operatorname{rank}_1(i).
\]

Ta không cần lưu một chỉ mục riêng cho bit 0 nếu đã tính được rank của bit 1.

### 2.2. Select: tìm vị trí của phần tử thứ k

\(\operatorname{select}_1(k)\) trả về chỉ số của bit 1 thứ \(k\) trong vector:

\[
\operatorname{select}_1(k)=p
\]

nếu \(B[p]=1\) và có đúng \(k-1\) bit 1 ở các vị trí trước \(p\). Thứ tự \(k\) bắt đầu từ 1, còn vị trí trả về bắt đầu từ 0. \(\operatorname{select}_0(k)\) được định nghĩa tương tự cho bit 0.

Nếu \(k=0\) hoặc \(k\) lớn hơn tổng số bit cần tìm, kết quả không tồn tại. API thực tế nên quy định rõ cách biểu diễn trường hợp này, chẳng hạn trả về `optional`, giá trị sentinel hoặc phát sinh lỗi.

### 2.3. Ví dụ có thể kiểm tra bằng tay

Xét:

\[
B = 1\ 0\ 1\ 1\ 0\ 0\ 1\ 0
\]

Các chỉ số của vector là 0 đến 7. Bảng sau cho thấy rank của mọi tiền tố:

| Độ dài tiền tố \(i\) | Bit được tính | \(\operatorname{rank}_1(i)\) |
|---:|---|---:|
| 0 | rỗng | 0 |
| 1 | 1 | 1 |
| 2 | 10 | 1 |
| 3 | 101 | 2 |
| 4 | 1011 | 3 |
| 5 | 10110 | 3 |
| 6 | 101100 | 3 |
| 7 | 1011001 | 4 |
| 8 | 10110010 | 4 |

Do đó:

- \(\operatorname{select}_1(1)=0\), \(\operatorname{select}_1(2)=2\), \(\operatorname{select}_1(3)=3\), \(\operatorname{select}_1(4)=6\).
- \(\operatorname{select}_0(1)=1\), \(\operatorname{select}_0(2)=4\), \(\operatorname{select}_0(3)=5\), \(\operatorname{select}_0(4)=7\).

Ví dụ, \(\operatorname{rank}_1(4)=3\) vì bốn vị trí 0, 1, 2, 3 chứa ba bit 1. Trong khi đó, \(\operatorname{select}_1(3)=3\) vì bit 1 thứ ba nằm tại chỉ số 3.

### 2.4. Quan hệ kiểm tra giữa rank và select

Nếu \(p=\operatorname{select}_1(k)\), hai đẳng thức sau phải đúng:

\[
\operatorname{rank}_1(p)=k-1,\qquad
\operatorname{rank}_1(p+1)=k.
\]

Đẳng thức thứ nhất nói rằng trước \(p\) có \(k-1\) bit 1; đẳng thức thứ hai tính thêm chính bit tại \(p\). Với bit 0, ta có các quan hệ tương tự dùng \(\operatorname{rank}_0\) và \(\operatorname{select}_0\).

Đây cũng là cách kiểm tra kết quả select: vị trí trả về phải chứa đúng giá trị bit, rank trước vị trí phải bằng \(k-1\), và rank sau vị trí phải bằng \(k\).

## 3. Tính rank bằng thao tác trên từ máy

Đếm lần lượt từ đầu vector sẽ tốn \(O(i)\) thời gian cho một truy vấn \(\operatorname{rank}_1(i)\). Ta có thể tăng tốc bằng cách lưu số bit 1 đã gặp trước các vùng dữ liệu, sau đó dùng lệnh đếm bit 1 trong một từ (thường gọi là population count hoặc `popcount`) cho phần còn lại.

Một thiết kế thực dụng chia vector thành hai cấp:

- **Superblock:** 4096 bit. Lưu tổng số bit 1 nằm trước mỗi superblock bằng một bộ đếm đủ rộng, chẳng hạn `size_t`.
- **Subblock:** 512 bit nằm trong một superblock. Lưu số bit 1 từ đầu superblock đến đầu subblock bằng bộ đếm 16 bit. Giá trị lớn nhất nhỏ hơn 4096 nên kiểu 16 bit đủ chứa.
- **Từ hiện tại:** dùng `popcount` trên tối đa 7 từ đầy đủ nằm giữa đầu subblock và từ chứa vị trí truy vấn, rồi đếm các bit thấp hơn vị trí truy vấn trong từ hiện tại.

Với \(i<n\), đặt \(s=\lfloor i/4096 \rfloor\), \(t=\lfloor i/512 \rfloor\), \(q=\lfloor i/64 \rfloor\), và \(r=i\bmod64\). Khi đó:

\[
\begin{aligned}
\operatorname{rank}_1(i) ={}&
  \text{superPrefix}[s]
  + \text{subPrefix}[t]\\
  &+ \sum_{q'=8t}^{q-1}\operatorname{popcount}(W[q'])
  + \operatorname{popcount}(W[q]\ \&\ (2^r-1)).
\end{aligned}
\]

Khi \(r=0\), mặt nạ của phần cuối là 0. Khi \(i=n\), có thể trả về tổng số bit 1 đã lưu trực tiếp để tránh truy cập từ nằm ngoài vector.

Số từ được xét trong tổng luôn bị chặn bởi 7 vì mỗi subblock có 8 từ 64 bit. Do đó rank cần một số thao tác cố định, tức \(O(1)\) trong mô hình máy có từ kích thước cố định. Chỉ mục hai cấp trong ví dụ này cần xấp xỉ 64 bit cho mỗi 4096 bit dữ liệu và 16 bit cho mỗi 512 bit dữ liệu: khoảng 4,7% kích thước phần bit thô, chưa tính phần quản lý bộ nhớ của các vector.

Kích thước superblock và subblock là tham số thiết kế. Superblock lớn giảm số bộ đếm toàn cục nhưng làm bộ đếm cục bộ lớn hơn; subblock nhỏ giảm số phép `popcount` trong truy vấn nhưng tăng số bộ đếm phụ. Cần cân bằng dung lượng bộ nhớ, tốc độ truy vấn và đặc điểm phần cứng.

## 4. Tính select từ rank

Rank của bit 1 là hàm không giảm theo \(i\). Ta có thể tìm vị trí đầu tiên \(p\) sao cho:

\[
\operatorname{rank}_1(p+1) \ge k.
\]

Vì rank chỉ tăng một đơn vị khi gặp bit 1, vị trí đầu tiên thỏa điều kiện chính là bit 1 thứ \(k\). Tìm kiếm nhị phân trên đoạn chỉ số \([0,n)\) cần \(O(\log n)\) lần gọi rank. Với bit 0, thay biểu thức kiểm tra bằng:

\[
\operatorname{rank}_0(p+1)
= p+1-\operatorname{rank}_1(p+1).
\]

Cách này đơn giản và có giới hạn thời gian rõ ràng khi rank là \(O(1)\). Nó phù hợp làm nền tảng cho một triển khai dễ kiểm tra. Các cấu trúc succinct nâng cao có thể xây thêm chỉ mục chọn mẫu và xử lý những vùng thưa/dày để hỗ trợ select \(O(1)\) trong các mô hình tính toán và giả thiết từ máy thích hợp; chi phí chỉ mục và độ phức tạp triển khai sẽ cao hơn.

## 5. Cài đặt minh họa bằng C++20

Đoạn mã sau đóng gói dữ liệu vào các từ 64 bit, xây chỉ mục rank hai cấp như phần trên, và dùng tìm kiếm nhị phân để cài đặt select. Mã dùng `std::popcount` của C++20. Đầu vào là dãy byte 0/1 để giao diện ví dụ dễ sử dụng; sau khi khởi tạo, dữ liệu chính được lưu dưới dạng bit.

```cpp
#include <algorithm>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

class BitVector {
public:
    explicit BitVector(const std::vector<std::uint8_t>& bits)
        : n_(bits.size()) {
        words_.assign((n_ + WORD_BITS - 1) / WORD_BITS, 0);

        for (std::size_t i = 0; i < n_; ++i) {
            if (bits[i] != 0) {
                words_[i / WORD_BITS] |=
                    (std::uint64_t{1} << (i % WORD_BITS));
            }
        }

        const std::size_t super_count =
            (n_ + SUPERBLOCK_BITS - 1) / SUPERBLOCK_BITS;
        const std::size_t sub_count =
            (n_ + SUBBLOCK_BITS - 1) / SUBBLOCK_BITS;

        super_prefix_.assign(super_count + 1, 0);
        sub_prefix_.assign(sub_count + 1, 0);

        std::size_t total = 0;
        constexpr std::size_t SUBBLOCKS_PER_SUPERBLOCK =
            SUPERBLOCK_BITS / SUBBLOCK_BITS;
        constexpr std::size_t WORDS_PER_SUBBLOCK =
            SUBBLOCK_BITS / WORD_BITS;

        for (std::size_t s = 0; s < super_count; ++s) {
            super_prefix_[s] = total;
            std::size_t local = 0;

            const std::size_t first_sub =
                s * SUBBLOCKS_PER_SUPERBLOCK;
            const std::size_t end_sub = std::min(
                first_sub + SUBBLOCKS_PER_SUPERBLOCK, sub_count);

            for (std::size_t sub = first_sub; sub < end_sub; ++sub) {
                sub_prefix_[sub] = static_cast<std::uint16_t>(local);

                const std::size_t first_word =
                    sub * WORDS_PER_SUBBLOCK;
                const std::size_t end_word = std::min(
                    first_word + WORDS_PER_SUBBLOCK, words_.size());

                for (std::size_t w = first_word; w < end_word; ++w) {
                    local += static_cast<std::size_t>(
                        std::popcount(words_[w]));
                }
            }

            total += local;
        }

        super_prefix_[super_count] = total;
        total_ones_ = total;
    }

    std::size_t size() const {
        return n_;
    }

    // Đếm bit 1 trong các vị trí [0, i).
    std::size_t rank1(std::size_t i) const {
        if (i > n_) {
            throw std::out_of_range("rank index out of range");
        }
        if (i == n_) {
            return total_ones_;
        }

        const std::size_t super = i / SUPERBLOCK_BITS;
        const std::size_t sub = i / SUBBLOCK_BITS;
        const std::size_t word = i / WORD_BITS;
        const unsigned offset =
            static_cast<unsigned>(i % WORD_BITS);

        std::size_t count =
            super_prefix_[super] + sub_prefix_[sub];

        const std::size_t first_word =
            sub * (SUBBLOCK_BITS / WORD_BITS);
        for (std::size_t w = first_word; w < word; ++w) {
            count += static_cast<std::size_t>(
                std::popcount(words_[w]));
        }

        if (offset != 0) {
            const std::uint64_t mask =
                (std::uint64_t{1} << offset) - 1;
            count += static_cast<std::size_t>(
                std::popcount(words_[word] & mask));
        }

        return count;
    }

    // Đếm bit 0 trong các vị trí [0, i).
    std::size_t rank0(std::size_t i) const {
        return i - rank1(i);
    }

    // k bắt đầu từ 1; kết quả là chỉ số bắt đầu từ 0.
    std::size_t select1(std::size_t k) const {
        return select(true, k);
    }

    std::size_t select0(std::size_t k) const {
        return select(false, k);
    }

private:
    std::size_t select(bool want_one, std::size_t k) const {
        const std::size_t available =
            want_one ? total_ones_ : n_ - total_ones_;
        if (k == 0 || k > available) {
            throw std::out_of_range("select occurrence out of range");
        }

        std::size_t low = 0;
        std::size_t high = n_;
        while (low < high) {
            const std::size_t mid = low + (high - low) / 2;
            const std::size_t ones = rank1(mid + 1);
            const std::size_t seen =
                want_one ? ones : (mid + 1 - ones);

            if (seen >= k) {
                high = mid;
            } else {
                low = mid + 1;
            }
        }
        return low;
    }

    static constexpr std::size_t WORD_BITS = 64;
    static constexpr std::size_t SUBBLOCK_BITS = 512;
    static constexpr std::size_t SUPERBLOCK_BITS = 4096;

    std::size_t n_ = 0;
    std::size_t total_ones_ = 0;
    std::vector<std::uint64_t> words_;
    std::vector<std::size_t> super_prefix_;
    std::vector<std::uint16_t> sub_prefix_;
};
```

Ví dụ sử dụng:

```cpp
#include <iostream>

int main() {
    const std::vector<std::uint8_t> bits{1, 0, 1, 1, 0, 0, 1, 0};
    const BitVector bv(bits);

    std::cout << bv.rank1(4) << "\n";  // 3
    std::cout << bv.rank0(6) << "\n";  // 3
    std::cout << bv.select1(3) << "\n"; // 3
    std::cout << bv.select0(2) << "\n"; // 4
}
```

Trong chương trình đầy đủ, đặt định nghĩa lớp và hàm `main` trong cùng một tệp hoặc đưa lớp vào header rồi include header đó. Phần ví dụ thứ hai chỉ bổ sung `<iostream>`; các include của lớp vẫn cần có.

Độ phức tạp của triển khai:

| Thao tác | Thời gian | Ghi chú |
|---|---:|---|
| Khởi tạo và xây chỉ mục | \(O(n)\) | Đọc từng bit đầu vào và đếm các từ |
| `rank1(i)`, `rank0(i)` | \(O(1)\) | Xét tối đa 7 từ đầy đủ và một từ có mặt nạ |
| `select1(k)`, `select0(k)` | \(O(\log n)\) | Tìm kiếm nhị phân, mỗi bước gọi rank |
| Đọc hoặc đổi một bit | \(O(1)\) cho dữ liệu thô | Chỉ mục đếm cần được cập nhật tương ứng |

Đây là triển khai tĩnh để minh họa cách tổ chức chỉ mục. Nó không tự cập nhật các bộ đếm rank khi bit thay đổi. Với dữ liệu chỉ đọc sau khi xây dựng, cách làm này đơn giản và hiệu quả. Với dữ liệu thay đổi thường xuyên, cần thiết kế riêng cho cập nhật động hoặc xây lại chỉ mục sau một đợt thay đổi.

## 6. Ứng dụng trong cấu trúc dữ liệu

**Bitmap và tập hợp trên miền khóa nhỏ.** Nếu khóa nằm trong miền \([0,n)\), bit \(i\) có thể cho biết khóa \(i\) có thuộc tập hợp hay không. Rank đếm số khóa hiện diện nhỏ hơn một ngưỡng; select lấy khóa hiện diện thứ \(k\). Ví dụ, nếu bit 1 đánh dấu các vị trí còn chỗ, select có thể tìm vị trí trống thứ \(k\).

**Ánh xạ giữa chỉ số logic và mảng nén.** Giả sử một mảng chỉ lưu các phần tử có bit đánh dấu bằng 1. Với vị trí gốc \(i\) có \(B[i]=1\), chỉ số của phần tử đó trong mảng nén (đánh số từ 0) là:

\[
\operatorname{rank}_1(i).
\]

Ngược lại, vị trí gốc của phần tử nén thứ \(k\) (đánh số từ 0) là:

\[
\operatorname{select}_1(k+1).
\]

Nhờ đó, một bitmap có thể đóng vai trò chỉ mục để truy cập dữ liệu nén mà không cần lưu một số nguyên cho từng vị trí gốc.

**Cấu trúc dữ liệu succinct.** Các biểu diễn gọn của cây, đồ thị hoặc chuỗi có thể mã hóa quan hệ bằng dãy bit. Rank và select giúp tìm ranh giới, đếm nhánh hoặc ánh xạ vị trí trong biểu diễn. Một số cấu trúc như wavelet tree dùng các bitmap ở nhiều mức để trả lời truy vấn trên chuỗi mà không cần lưu lại toàn bộ dữ liệu ở dạng thông thường tại mỗi mức.

**Lọc và phân vùng dữ liệu.** Một lượt xử lý có thể tạo bitmap cho biết bản ghi nào được giữ lại. Rank xác định vị trí ghi của bản ghi được giữ trong vùng kết quả đã nén; select có thể truy ngược từ vị trí kết quả về bản ghi gốc.

Vector bit không phải lựa chọn tốt cho mọi tập hợp. Nếu miền khóa rất lớn nhưng chỉ có vài khóa hiện diện, bitmap có thể lãng phí bộ nhớ; bảng băm hoặc cấu trúc thưa có thể phù hợp hơn. Nếu mỗi phần tử cần mang theo một giá trị tùy ý, một bit chỉ biểu diễn được trạng thái thành viên chứ không thay thế phần dữ liệu đó.

## 7. Chi phí, giới hạn và lỗi thường gặp

Khi chọn vector bit cùng chỉ mục rank/select, cần xem xét cả kích thước dữ liệu và kiểu truy vấn:

- **Bộ nhớ:** phần dữ liệu thô cần \(n\) bit; chỉ mục phụ làm tăng dung lượng. Với dữ liệu rất nhỏ, chi phí đối tượng, căn chỉnh và cấp phát có thể lớn hơn phần tiết kiệm.
- **Tần suất truy vấn:** rank/select hữu ích khi cần đếm tiền tố hoặc tìm phần tử thứ \(k\) nhiều lần. Nếu chỉ cần kiểm tra một bit, thao tác truy cập trực tiếp có thể đã đủ.
- **Cập nhật:** chèn hoặc xóa ở giữa thường làm dịch chuyển bit. Đổi một bit cũng làm thay đổi các bộ đếm ở những vùng phía sau. Cấu trúc tĩnh phù hợp với dữ liệu ít thay đổi; cấu trúc động có chi phí và độ phức tạp cao hơn.
- **Độ thưa:** nếu số bit 1 rất ít, một danh sách vị trí các bit 1 có thể tiết kiệm hơn bitmap. Nếu cần truy vấn cả bit 0 và bit 1 nhanh, bitmap cân bằng thường hấp dẫn hơn.
- **Giới hạn chỉ số:** tổng số bit và bộ đếm phải dùng kiểu số đủ rộng. Tránh để phép tính kích thước hoặc tổng số phần tử tràn số nguyên.

Các lỗi dễ gặp nhất là:

1. **Nhầm rank bao gồm hay không bao gồm vị trí truy vấn.** Theo định nghĩa ở đây, \(\operatorname{rank}_1(i)\) chỉ tính các vị trí nhỏ hơn \(i\). Nếu API khác dùng rank tại vị trí \(i\), cần đổi công thức nhất quán.
2. **Nhầm thứ tự của select.** Đối số \(k\) bắt đầu từ 1, nhưng kết quả là chỉ số bắt đầu từ 0. Vì thế phần tử đầu tiên là \(\operatorname{select}_1(1)\).
3. **Đếm cả bit đệm.** Các bit ngoài đoạn \([0,n)\) không phải phần tử. Khi dùng phép đảo bit để xử lý bit 0, phải che các bit đệm ở từ cuối.
4. **Dịch bit bằng độ rộng của từ.** Trong C++, biểu thức dịch một số nguyên 64 bit đi 64 vị trí không hợp lệ. Mã trên xử lý riêng trường hợp offset bằng 0, nên chỉ dịch từ 1 đến 63 vị trí.
5. **Không xử lý truy vấn ngoài miền.** Rank chỉ nhận \(0 \le i \le n\); select chỉ nhận thứ tự nằm trong số bit tương ứng. Kiểm tra đầu vào giúp tránh đọc ngoài vùng nhớ hoặc trả về vị trí không tồn tại.
6. **Quên cập nhật chỉ mục sau khi sửa dữ liệu.** Nếu bit thay đổi mà các bộ đếm vẫn giữ giá trị cũ, kết quả rank và select sẽ sai dù phần bit thô đã đúng.

## 8. Cách tự kiểm tra một triển khai

Với một vector ngắn, có thể so sánh cấu trúc tối ưu với cách cài đặt chậm nhưng dễ hiểu:

- Tính rank bằng cách duyệt từ vị trí 0 đến \(i-1\), rồi so sánh với kết quả của chỉ mục.
- Tính select bằng cách duyệt tuần tự và đếm lần xuất hiện của bit cần tìm.
- Kiểm tra mọi \(i\) từ 0 đến \(n\), gồm cả tiền tố rỗng và toàn vector.
- Kiểm tra mọi \(k\) hợp lệ cho cả bit 0 và bit 1; đồng thời kiểm tra \(k=0\) và \(k\) lớn hơn số bit hiện có.
- Thử kích thước quanh ranh giới từ và block, chẳng hạn 0, 1, 63, 64, 65, 511, 512, 513, 4095, 4096 và 4097 bit.
- Thử vector toàn 0, toàn 1, xen kẽ 0/1, chỉ có một bit 1, và bit 1 nằm ở đầu hoặc cuối vector.

Những trường hợp quanh ranh giới đặc biệt quan trọng vì chúng kiểm tra cách tính chỉ số từ, subblock, superblock và phần đệm. Các quan hệ giữa rank và select ở mục 2.4 cũng là bất biến kiểm thử hữu ích.

## 9. Ghi nhớ

Vector bit lưu mỗi trạng thái bằng một bit. Rank đếm số bit có giá trị cần tìm trong một tiền tố; select trả về vị trí của lần xuất hiện thứ \(k\). Khi quy ước chỉ số được xác định rõ, hai phép toán liên hệ chặt chẽ và hỗ trợ ánh xạ giữa dữ liệu gốc với dữ liệu nén.

Một chỉ mục rank dựa trên bộ đếm theo block và `popcount` có thể đưa truy vấn về \(O(1)\). Select có thể được triển khai đơn giản bằng tìm kiếm nhị phân trên rank với chi phí \(O(\log n)\), hoặc tăng tốc bằng chỉ mục chuyên biệt. Lựa chọn cuối cùng phụ thuộc vào bất biến dữ liệu, mật độ bit, tần suất truy vấn, nhu cầu cập nhật và ngân sách bộ nhớ.
