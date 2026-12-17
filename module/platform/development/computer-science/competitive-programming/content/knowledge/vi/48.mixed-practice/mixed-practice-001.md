# Chọn thuật toán từ nhiều mức ràng buộc của cùng một bài

Trong lập trình thi đấu, cùng một yêu cầu có thể dẫn tới nhiều lời giải đúng nhưng chỉ một số lời giải chạy đủ nhanh. Ràng buộc không chỉ cho biết dữ liệu lớn đến đâu; chúng còn cho biết ta được phép dựa vào tính chất nào, chẳng hạn mọi phần tử đều dương hay có cả số âm.

Bài thực hành này dùng một bài toán xuyên suốt để luyện quy trình: đọc giới hạn, xây dựng lời giải cơ sở, tìm phần công việc lặp lại, chọn cấu trúc dữ liệu, rồi tự kiểm thử trước khi nộp.

## 1. Bài toán xuyên suốt

Cho mảng số nguyên `a[1..n]` và số nguyên `K`. Đếm số **đoạn con liên tiếp, không rỗng** có tổng bằng `K`.

Hai đoạn được tính riêng nếu cặp chỉ số đầu và cuối khác nhau. Không được sắp xếp lại mảng vì việc đó làm thay đổi các đoạn con.

### Dữ liệu vào

- Dòng đầu chứa `n K`.
- Dòng tiếp theo chứa `n` số nguyên `a[i]`.

### Dữ liệu ra

Một số nguyên: số đoạn con thỏa mãn.

### Giới hạn chung của bài luyện

- `1 ≤ n ≤ 200 000`.
- `-10^9 ≤ a[i] ≤ 10^9`.
- `-10^15 ≤ K ≤ 10^15`.
- Ngân sách giả định để luyện phân tích: 2 giây, 128 MiB.

Đây là bộ giới hạn phục vụ bài học, không phải cam kết thời gian chạy trên một hệ thống chấm cụ thể. Chi phí thao tác cây, băm, nhập xuất và ngôn ngữ đều ảnh hưởng thời gian thực tế.

### Ví dụ

```text
Input
4 1
1 -1 1 0

Output
5
```

Năm đoạn hợp lệ, đánh số từ 1, là `[1,1]`, `[1,3]`, `[1,4]`, `[3,3]`, `[3,4]`.

### Các mức ràng buộc cần phân tích

Mỗi dòng dưới đây là một nhóm dữ liệu của **cùng bài toán**. Không cộng các nhóm thành một đầu vào.

| Nhóm | Giới hạn bổ sung | Câu hỏi cần trả lời |
|---|---|---|
| A | `n ≤ 60` | Có thể duyệt trực tiếp mọi đoạn và tính tổng lại không? |
| B | `n ≤ 4 000` | Có thể tránh tính đi tính lại tổng một đoạn không? |
| C | `n ≤ 200 000`, mọi `a[i] ≥ 1` | Tính dương giúp loại bỏ vòng lặp nào? |
| D | Chỉ có giới hạn chung, có số âm và số 0 | Cần thay tính đơn điệu bằng quan hệ đại số nào? |

**Trước khi xem lời giải**, hãy ghi cho mỗi nhóm: thuật toán dự kiến, độ phức tạp, kiểu số và một ca có thể làm hỏng ý tưởng của bạn.

## 2. Đọc giới hạn trước khi chọn thuật toán

### 2.1. Có bao nhiêu ứng viên?

Mảng có:

```text
n(n + 1) / 2
```

đoạn con không rỗng. Với `n = 200 000`, số đoạn là `20 000 100 000`. Một lời giải kiểm tra từng đoạn riêng lẻ khó phù hợp với ngân sách ngắn, kể cả khi mỗi lần kiểm tra chỉ mất thời gian hằng số.

Với `n = 4 000`, số đoạn là `8 002 000`. Đây là quy mô có thể cân nhắc cho các vòng lặp số học đơn giản, nhưng vẫn phải xét ngân sách thực tế, không dùng một “số phép tính mỗi giây” cố định cho mọi máy.

### 2.2. Những đại lượng nào vượt quá số nguyên 32 bit?

- Tổng tiền tố có trị tuyệt đối tối đa `200 000 × 10^9 = 2 × 10^14`.
- Đáp án tối đa là `20 000 100 000`, xuất hiện khi mọi phần tử bằng 0 và `K = 0`.
- Giá trị `prefix - K` cũng phải được tính bằng kiểu đủ lớn.

Trong C++17, dùng `long long` cho `K`, tổng, khóa của bảng đếm và đáp án. Nếu tính số đoạn bằng công thức, viết `1LL * n * (n + 1) / 2`; gán kết quả của một phép nhân `int` đã tràn vào `long long` không sửa được lỗi.

## 3. Nhóm A: lời giải trực tiếp làm mốc đúng

Duyệt mọi cặp `l, r`, rồi cộng lại các phần tử từ `l` đến `r`.

```cpp
long long countCubic(const vector<long long>& a, long long K) {
    int n = static_cast<int>(a.size());
    long long answer = 0;

    for (int l = 0; l < n; ++l) {
        for (int r = l; r < n; ++r) {
            long long sum = 0;
            for (int p = l; p <= r; ++p) {
                sum += a[p];
            }
            if (sum == K) {
                ++answer;
            }
        }
    }
    return answer;
}
```

- Thời gian: `O(n^3)`.
- Bộ nhớ phụ: `O(1)`, ngoài mảng đầu vào.
- Số phép cộng thực hiện chính xác là `n(n+1)(n+2)/6`, bằng `37 820` khi `n = 60`.

Lời giải này có giá trị dù không giải được nhóm lớn: cấu trúc rất gần định nghĩa, nên thích hợp làm chương trình đối chiếu trên dữ liệu nhỏ.

## 4. Nhóm B: loại bỏ phần công việc lặp lại

Giữ cố định đầu trái `l`. Khi đầu phải chuyển từ `r - 1` sang `r`, tổng mới chỉ cần cộng thêm `a[r]`.

```cpp
long long countQuadratic(const vector<long long>& a, long long K) {
    int n = static_cast<int>(a.size());
    long long answer = 0;

    for (int l = 0; l < n; ++l) {
        long long sum = 0;
        for (int r = l; r < n; ++r) {
            sum += a[r];
            if (sum == K) {
                ++answer;
            }
        }
    }
    return answer;
}
```

### Vì sao đúng?

Với mỗi `l`, ngay sau phép cộng ở vòng lặp trong, `sum` bằng tổng đoạn `a[l..r]`. Mỗi cặp `l ≤ r` xuất hiện đúng một lần, vì vậy mọi đoạn hợp lệ được đếm đúng một lần.

### Độ phức tạp

- Thời gian: `O(n^2)`.
- Bộ nhớ phụ: `O(1)`.

Có thể dùng tổng tiền tố để tính mỗi tổng đoạn trong `O(1)`, nhưng nếu vẫn duyệt mọi cặp đầu mút thì tổng thời gian vẫn là `O(n^2)`. Tối ưu phép tính bên trong và giảm số ứng viên là hai việc khác nhau.

**Không dừng khi `sum > K` ở nhóm B hoặc D.** Nếu còn số âm, tổng có thể giảm về `K` khi kéo dài đoạn. Ví dụ `[5, -3]`, `K = 2`: đoạn dài 2 là một đáp án.

## 5. Nhóm C: hai con trỏ nhờ mọi phần tử dương

Khi mọi phần tử lớn hơn 0:

- Tăng đầu phải làm tổng tăng.
- Tăng đầu trái làm tổng giảm.
- Với một đầu phải cố định, nhiều nhất một đầu trái tạo ra tổng `K`.

Vì vậy có thể duy trì một cửa sổ và loại bỏ phần đầu khi tổng vượt `K`.

```cpp
// Tiền điều kiện bắt buộc: mọi phần tử a[i] >= 1.
long long countPositive(const vector<long long>& a, long long K) {
    if (K <= 0) {
        return 0; // Tổng của đoạn không rỗng luôn dương.
    }

    int left = 0;
    long long sum = 0;
    long long answer = 0;

    for (int right = 0; right < static_cast<int>(a.size()); ++right) {
        sum += a[right];

        while (left <= right && sum > K) {
            sum -= a[left];
            ++left;
        }

        if (sum == K) {
            ++answer;
        }
    }
    return answer;
}
```

### Vì sao không bỏ sót?

Nếu tổng cửa sổ vượt `K`, mọi đoạn giữ nguyên đầu trái đó và kéo dài thêm đều có tổng lớn hơn `K`. Bỏ đầu trái ấy là an toàn.

Sau vòng `while`, tổng không vượt `K`. Nếu tổng bằng `K`, đó là đoạn hợp lệ duy nhất kết thúc tại `right`. Bỏ thêm một phần tử dương sẽ làm tổng nhỏ hơn `K`.

Mỗi con trỏ chỉ đi sang phải tối đa `n` lần. Mặc dù có vòng `while` nằm trong vòng `for`, tổng thời gian là `O(n)`, không phải `O(n^2)`. Bộ nhớ phụ là `O(1)`.

### Hai phản ví dụ phải tự nhớ

**Có số âm:** `[2, -1]`, `K = 1`. Nếu bỏ số 2 ngay khi tổng vượt 1, ta mất đoạn `[2, -1]`.

**Có số 0:** `[0, 0]`, `K = 0` có 3 đáp án. Một đầu phải có thể đi với nhiều đầu trái, nên cách “gặp tổng đúng thì cộng 1” không còn đủ. Ngay cả `[0, 1]`, `K = 1` cũng có 2 đoạn kết thúc ở vị trí cuối.

Số không âm vẫn có những kỹ thuật hai con trỏ phù hợp, nhưng đó không phải chính thuật toán đếm cho số dương ở trên. Chỉ một thay đổi từ `a[i] ≥ 1` thành `a[i] ≥ 0` đã làm mất một phần chứng minh.

## 6. Nhóm D: tổng tiền tố và đếm trạng thái đã gặp

Khi không thể dựa vào tính đơn điệu, hãy viết lại điều kiện cần tìm.

Đặt:

```text
P[0] = 0
P[j] = a[1] + a[2] + ... + a[j]
```

Đoạn `[l, r]` có tổng `K` khi và chỉ khi:

```text
P[r] - P[l-1] = K
P[l-1] = P[r] - K
```

Với mỗi đầu phải `r`, thay vì thử mọi `l`, ta hỏi:

> Trong những tổng tiền tố trước vị trí r, có bao nhiêu giá trị bằng P[r] - K?

Dùng bảng `freq` lưu số lần mỗi tổng tiền tố đã xuất hiện.

### Thứ tự thao tác

1. Khởi tạo `freq[0] = 1`, đại diện cho tiền tố rỗng trước phần tử đầu tiên.
2. Đọc phần tử mới và cập nhật tổng tiền tố `prefix`.
3. Cộng `freq[prefix - K]` vào đáp án nếu khóa đó tồn tại.
4. Sau đó mới tăng `freq[prefix]`.

Phải lưu **tần suất**, không chỉ lưu “đã xuất hiện”. Trong ví dụ `[1, -1, 1]`, `K = 1`, trước phần tử thứ ba đã có hai tiền tố mang giá trị 0, ứng với hai đoạn khác nhau.

### Lần vết ví dụ

Với `a = [1, -1, 1, 0]`, `K = 1`, ban đầu `freq = {0: 1}`:

| Vị trí r | P[r] | Cần tìm P[r] - K | Số tiền tố trước đó khớp | Đáp án lũy kế |
|---|---:|---:|---:|---:|
| 1 | 1 | 0 | 1 | 1 |
| 2 | 0 | -1 | 0 | 1 |
| 3 | 1 | 0 | 2 | 3 |
| 4 | 1 | 0 | 2 | 5 |

Sau khi xử lý từng dòng, mới đưa `P[r]` vào bảng để phục vụ các vị trí tiếp theo.

### Chứng minh tính đúng đắn

Trước khi xử lý vị trí `r`, bất biến là:

> `freq[x]` bằng số chỉ số `i` trong `0..r-1` thỏa mãn `P[i] = x`.

Vì thế, khi truy vấn `prefix - K`, mỗi tiền tố được đếm tương ứng duy nhất với đoạn không rỗng `[i+1, r]` có tổng `K`. Ngược lại, mỗi đoạn hợp lệ kết thúc tại `r` đều có đúng một tiền tố như vậy.

Sau truy vấn, thêm `P[r]` giữ đúng bất biến cho vị trí tiếp theo. Mỗi đoạn được đếm tại đầu phải của nó, nên không bị bỏ sót hay đếm trùng.

**Nếu thêm trước khi truy vấn**, khi `K = 0` ta sẽ đếm cả cặp tiền tố hiện tại với chính nó, tức một đoạn rỗng không được phép.

## 7. Chọn cấu trúc dữ liệu: cây cân bằng hay bảng băm?

Cùng quan hệ tổng tiền tố có thể được cài bằng nhiều cấu trúc.

| Cấu trúc | Thời gian cho toàn bài | Bộ nhớ | Điểm cần cân nhắc |
|---|---|---|---|
| `std::map<long long, long long>` | `O(n log n)` | `O(n)` | Bảo đảm theo trường hợp xấu nhất, mỗi nút có chi phí bộ nhớ |
| `std::unordered_map<long long, long long>` | `O(n)` kỳ vọng | `O(n)` | Có thể suy giảm mạnh khi va chạm băm; không có bảo đảm `O(n)` trong trường hợp xấu nhất |

Tổng tiền tố có thể âm và có miền rất rộng, nên không thể lấy trực tiếp giá trị đó làm chỉ số của một mảng đếm nhỏ.

Lựa chọn trong bài luyện:

- Nếu muốn một bản tham chiếu dễ lập luận về thời gian xấu nhất, dùng `map`.
- Nếu ngân sách thực tế đòi hỏi nhanh hơn và môi trường chấm phù hợp, có thể thử `unordered_map`, nhưng phải hiểu đặc tính băm và đo trên dữ liệu gần giới hạn.
- `reserve` và điều chỉnh hệ số tải giúp giảm tái băm, không loại bỏ được mọi tình huống va chạm bất lợi.

Không gọi hai phương án này là “cùng độ phức tạp” và không mặc định một phương án chắc chắn nhanh hơn trên mọi bộ test.

## 8. Chương trình C++17 đầy đủ cho giới hạn chung

Bản sau dùng `map`, xử lý được số âm, số dương, số 0 và mọi `K` trong đề. Độ phức tạp là `O(n log n)` thời gian và `O(n)` bộ nhớ. Với ngân sách cụ thể của một cuộc thi, vẫn cần đo thời gian và bộ nhớ trên môi trường tương ứng.

```cpp
#include <iostream>
#include <map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long K;
    cin >> n >> K;

    map<long long, long long> freq;
    freq[0] = 1;

    long long prefix = 0;
    long long answer = 0;

    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        prefix += x;

        auto it = freq.find(prefix - K);
        if (it != freq.end()) {
            answer += it->second;
        }

        ++freq[prefix];
    }

    cout << answer << '\n';
    return 0;
}
```

Không cần lưu toàn bộ mảng: mỗi phần tử chỉ được dùng để cập nhật tổng tiền tố. Bảng có tối đa `n + 1` khóa, nhưng cũng có thể ít hơn nếu các tổng tiền tố trùng nhau.

Dùng `find` khi truy vấn giúp tránh tạo thêm khóa có tần suất 0. Phép `++freq[prefix]` chủ động tạo khóa khi cần.

Nếu chuyển sang bảng băm, phần khởi tạo có thể là:

```cpp
#include <unordered_map>
// ...
unordered_map<long long, long long> freq;
freq.max_load_factor(0.7f);
freq.reserve(static_cast<size_t>(n) + 1);
freq[0] = 1;
```

Các bước truy vấn rồi cập nhật giữ nguyên. Đổi cấu trúc dữ liệu không được làm thay đổi bất biến.

## 9. Tự tạo kiểm thử để phân biệt các lời giải

Không chỉ thử các ví dụ “đẹp”. Mỗi ca nên nhắm vào một giả định hoặc một lỗi cụ thể.

### Bộ kiểm thử tự đối chiếu

Các hàng dưới đây là các lần chạy độc lập.

| Mảng a | K | Kết quả | Điều cần kiểm tra |
|---|---:|---:|---|
| `[5]` | 5 | 1 | Đoạn bắt đầu từ phần tử đầu; cần tiền tố 0 |
| `[5]` | 0 | 0 | Không được tính đoạn rỗng |
| `[0, 0, 0]` | 0 | 6 | Nhiều tiền tố trùng và nhiều đầu trái |
| `[2, -1]` | 1 | 1 | Không dùng hai con trỏ cho dữ liệu có số âm |
| `[1, -1, 1]` | 1 | 3 | Phải lưu tần suất, không dùng tập hợp |
| `[-2, -3, 5]` | -5 | 1 | Tổng và K âm |
| `[1, 2, 3]` | 10 | 0 | Không có đáp án |
| `[1000000000, 1000000000, 1000000000]` | 3000000000 | 1 | Tổng và K vượt 32 bit |

### Kiểm thử đối chiếu ngẫu nhiên

Giữ bản `O(n^2)` làm lời giải đối chiếu, vì nó ngắn và không dựa vào cấu trúc dữ liệu phức tạp.

Quy trình có thể tự cài:

1. Chọn `n` nhỏ, chẳng hạn từ 1 đến 12.
2. Sinh phần tử trong `[-3, 3]`, sinh `K` trong `[-10, 10]`.
3. Chạy bản `O(n^2)` và bản tổng tiền tố trên cùng dữ liệu.
4. Nếu khác nhau, in nguyên đầu vào, hai kết quả và hạt giống sinh ngẫu nhiên để tái hiện.
5. Riêng bản hai con trỏ ở nhóm C, chỉ so sánh trên mảng có mọi phần tử từ 1 trở lên.

Vượt qua nhiều test ngẫu nhiên là bằng chứng hữu ích để tìm lỗi, không thay thế chứng minh.

### Ca gần giới hạn

- `n = 200 000`, mọi phần tử bằng 0, `K = 0`: đáp án `20 000 100 000`; kiểm tra tràn biến đếm.
- `n = 200 000`, mọi phần tử bằng 1, `K = 1`: đáp án `200 000`; có nhiều tổng tiền tố phân biệt.
- `n = 200 000`, mọi phần tử bằng `10^9`, `K = 10^15`: đáp án 0; tổng tiền tố cuối bằng `2 × 10^14`.

Không dùng thời gian của test toàn số 0 để kết luận chi phí bộ nhớ của bảng: ca đó chỉ có một khóa.

## 10. Đọc kết quả chấm để sửa đúng nguyên nhân

| Kết quả | Điều nên kiểm tra trước |
|---|---|
| Wrong Answer | Có đếm đoạn rỗng không? Quên `freq[0] = 1`? Cập nhật trước truy vấn? Dùng tập thay tần suất? |
| Chỉ qua nhóm dương | Có dùng giả định tổng tăng khi thêm phần tử cho nhóm có số âm không? |
| Chỉ sai ca lớn | Kiểu số có đủ lớn? Có tính công thức bằng `int` trước khi gán không? |
| Time Limit Exceeded | Có còn duyệt mọi cặp không? Độ phức tạp có phù hợp `n` lớn nhất không? Nếu dùng băm, có ca va chạm bất lợi không? |
| Memory Limit Exceeded | Có lưu mọi đoạn? Có tạo khóa truy vấn không cần thiết? Chi phí thực tế của cấu trúc dữ liệu là bao nhiêu? |
| Runtime Error | Có truy cập đầu trái ngoài mảng? Có dùng số âm làm chỉ số mảng đếm không? |

Kết quả chấm là tín hiệu, không phải chẩn đoán chắc chắn. Tìm một ca tái hiện nhỏ trước khi sửa. Không chữa Time Limit Exceeded bằng tối ưu nhập xuất nếu thuật toán còn phải duyệt hàng chục tỉ đoạn.

## 11. Tổng hợp lựa chọn và bài tự luyện

| Mức dữ liệu | Lời giải hợp lý để học | Thời gian | Giả định quyết định |
|---|---|---|---|
| A | Duyệt đoạn, cộng lại | `O(n^3)` | n rất nhỏ |
| B | Cố định đầu trái, cộng dồn đầu phải | `O(n^2)` | n đủ nhỏ để duyệt mọi đoạn |
| C | Hai con trỏ | `O(n)` | Mọi phần tử dương nghiêm ngặt |
| D | Tổng tiền tố và bảng tần suất | `O(n log n)` với cây, `O(n)` kỳ vọng với băm | Không cần tính đơn điệu |

Đây là các phương án để hiểu ràng buộc, không phải yêu cầu chương trình cuối phải có bốn nhánh. Một lời giải tổng quát đủ nhanh có thể xử lý tất cả nhóm. Chỉ phân nhánh theo tính chất dữ liệu khi bạn đã chứng minh đúng và có lý do thực tế.

### Bài tập

1. Với nhóm B, viết lại lời giải dùng tổng tiền tố. Giải thích vì sao thời gian vẫn là `O(n^2)`.
2. Tìm một ca `K = 0` làm sai bản tổng tiền tố nếu đặt `++freq[prefix]` trước truy vấn.
3. Vì sao không thể chỉ đếm số lần từng giá trị tiền tố xuất hiện trên **toàn bộ mảng** rồi bỏ qua thứ tự chỉ số? Hãy dùng `[1, -1]`, `K = 1` để giải thích.
4. Nếu đề thêm nhiều bộ test, cần đọc thêm giới hạn nào ngoài `n` của mỗi test?
5. Giả sử bạn chỉ có đủ thời gian thi để hoàn thiện một lời giải nhóm B. Bạn sẽ giữ gì trong mã để sau đó nâng lên nhóm D và đối chiếu kết quả?

### Gợi ý tự đối chiếu

- Câu 2: `[0]`, `K = 0` phải có đáp án 1. Cập nhật sớm sẽ tính thừa tiền tố hiện tại.
- Câu 3: dãy tiền tố là `[0, 1, 0]`. Có hai số 0, nhưng chỉ số 0 **trước** tiền tố 1 mới tạo đoạn tổng 1; số 0 phía sau tạo hiệu theo chiều ngược lại. Đáp án là 1, không phải 2.
- Câu 4: cần số test và giới hạn tổng `n` qua mọi test. Tổng chi phí là tổng chi phí từng test, không chỉ chi phí của một test lớn nhất.
- Câu 5: giữ hàm `O(n^2)` riêng làm bộ đối chiếu trên ca nhỏ; tách đọc dữ liệu và giải bài để so sánh dễ hơn.

## 12. Checklist trước khi nộp

- [ ] Tôi đã đọc cả giới hạn giá trị, dấu của phần tử, số test và tổng kích thước.
- [ ] Tôi phân biệt được tính chất của một nhóm nhỏ với tính chất của toàn bộ đề.
- [ ] Tôi nêu được số ứng viên và độ phức tạp theo đúng cách cài.
- [ ] Tôi có chứng minh cho bước bỏ ứng viên hoặc gom ứng viên.
- [ ] Mọi tổng, khóa truy vấn và đáp án đều dùng kiểu đủ lớn.
- [ ] Tôi đã thử số âm, số 0, tiền tố trùng, không có đáp án và ca gần giới hạn.
- [ ] Tôi có ca nhỏ đối chiếu trước khi dựa vào hệ thống chấm.

Điểm cốt lõi không phải nhớ “n lớn thì dùng bảng băm”. Hãy đi từ giới hạn đến nút thắt, từ nút thắt đến tính chất có thể khai thác, rồi từ tính chất đến một thuật toán có chứng minh và kiểm thử.

