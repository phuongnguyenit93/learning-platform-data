# Tận dụng subtask và lời giải từng phần trong thể thức phù hợp

Trong một cuộc thi có chấm điểm từng phần, một thuật toán chỉ giải được miền dữ liệu nhỏ vẫn có thể là một lời giải có giá trị. Mục tiêu không phải là viết chương trình “đúng một ít”, mà là bảo đảm chương trình **đúng hoàn toàn trên những miền dữ liệu đủ điều kiện nhận điểm**, rồi mở rộng dần nếu thời gian cho phép.

Bài học này thuộc phần chiến thuật thi đấu: phân tích thể thức, ràng buộc, thời gian và rủi ro để biến kiến thức thuật toán hiện có thành số điểm đáng tin cậy. Subtask không thay thế việc chứng minh tính đúng, kiểm thử hay phân tích độ phức tạp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra khi nào chiến thuật lấy điểm từng phần có tác dụng.
- Chuyển bảng subtask thành danh sách miền dữ liệu và lời giải tương ứng.
- Tính đúng số điểm được giữ lại theo cách tổng hợp kết quả của cuộc thi.
- Chọn bước nâng cấp theo điểm tăng thêm, thời gian thực hiện và xác suất thành công.
- Giữ lời giải đang có điểm khi thử thuật toán mới, đồng thời đọc phản hồi chấm bài để sửa đúng vấn đề.

## 2. Đọc quy tắc chấm trước khi chọn chiến thuật

**Subtask** là một nhóm yêu cầu, thường ứng với một miền ràng buộc hoặc tính chất đặc biệt của dữ liệu. Ví dụ: số phần tử nhỏ, đồ thị là cây, trọng số bằng nhau hoặc dãy đã được sắp xếp.

Sự xuất hiện của bảng subtask trong đề chưa đủ để kết luận mỗi miền có điểm độc lập. Cần xác định cả cách chấm một bài nộp lẫn cách gộp nhiều bài nộp.

### 2.1. Cách tính điểm trong một bài nộp

| Cơ chế | Ý nghĩa đối với lời giải từng phần |
|---|---|
| Chỉ công nhận toàn bài | Giải được các trường hợp nhỏ chưa tạo điểm cho bài nếu vẫn trượt kiểm thử bắt buộc khác |
| Điểm cộng theo từng kiểm thử | Mỗi kiểm thử đúng có thể đóng góp trọng số riêng; không được tự giả định mọi kiểm thử có trọng số bằng nhau |
| Điểm theo nhóm, phải đúng toàn bộ nhóm | Chỉ một kiểm thử sai hoặc quá giới hạn cũng có thể làm mất toàn bộ điểm của nhóm |
| Nhóm có phụ thuộc | Một nhóm có thể không được tính điểm nếu các nhóm tiên quyết chưa đạt |
| Bài tối ưu có điểm theo chất lượng | Có thể có điểm cho nghiệm hợp lệ chưa tối ưu; cần đọc công thức điểm và yêu cầu tính hợp lệ riêng |

Trong bài tối ưu, “nghiệm hợp lệ nhưng chưa tốt nhất” khác với “đáp án sai” của bài có đáp án chính xác. Không mang suy nghĩ rằng đáp án gần đúng sẽ được điểm sang một bài đếm hoặc bài quyết định thông thường.

Các tên gọi như IOI-style hay ICPC-style giúp hình dung sơ bộ, nhưng quy tắc của cuộc thi cụ thể mới là căn cứ. Đặc biệt, không dùng số kiểm thử mẫu đã qua để suy ra điểm ẩn.

### 2.2. Cách gộp nhiều bài nộp

Giả sử bài có ba nhóm độc lập, trọng số 20, 30 và 50 điểm:

- Bài nộp A đạt các nhóm: `(20, 0, 0)`.
- Bài nộp B đạt các nhóm: `(0, 30, 0)`.

Kết quả có thể rất khác nhau:

| Quy tắc giữ điểm | Điểm sau hai bài nộp |
|---|---:|
| Lấy điểm cao nhất của một bài nộp hoàn chỉnh | 30 |
| Lấy kết quả tốt nhất riêng cho từng nhóm qua các bài nộp | 50 |
| Chỉ lấy bài nộp cuối cùng | 30 |

Trong cơ chế lấy bài tốt nhất, **20 + 30 không tự trở thành 50**. Muốn được 50, phải có một chương trình trong cùng một lần nộp giải được cả hai nhóm. Ngược lại, nếu hệ thống thật sự gộp kết quả theo nhóm thì không nhất thiết phải ghép các lời giải để giữ hai nhóm ấy.

Ngoài ra, cần kiểm tra:

- Có giới hạn số lần nộp hoặc khoảng cách tối thiểu giữa hai lần nộp không?
- Nộp sai có ảnh hưởng đến phạt thời gian, điểm hoặc tiêu chí phụ không?
- Lỗi biên dịch, nộp lại và yêu cầu chấm lại được xử lý như thế nào?
- Kết quả nào cần hoàn tất trước hạn, và quy định về bài đang chờ chấm là gì?
- Có được nhìn điểm từng nhóm trong lúc thi không?

Đây là các điều kiện đầu vào của chiến thuật, không phải chi tiết có thể đoán theo thói quen từ cuộc thi khác.

## 3. Lập bản đồ subtask

Trước khi viết code, tạo một bảng ngắn:

| Mục cần ghi | Câu hỏi cần trả lời |
|---|---|
| Miền dữ liệu | Điều kiện nào luôn đúng trong nhóm này? |
| Điểm | Nhóm có bao nhiêu điểm, có phụ thuộc không? |
| Thuật toán | Cách nào chắc chắn đúng trên toàn miền? |
| Chi phí | Thời gian và bộ nhớ theo ràng buộc lớn nhất là bao nhiêu? |
| Điều kiện chọn nhánh | Chương trình nhận biết được miền đó từ dữ liệu đầu vào không? |
| Kiểm thử | Ca nào có thể bác bỏ lời giải hoặc làm vượt giới hạn? |

Một số hướng thường xuất hiện:

- **Ràng buộc nhỏ:** vét cạn, quay lui, quy hoạch động với nhiều trạng thái hơn.
- **Cấu trúc đơn giản:** đường đi thay cho đồ thị tổng quát, dãy đã sắp xếp thay cho dãy tùy ý.
- **Giá trị nhỏ:** đếm tần suất hoặc quy hoạch động theo tổng giá trị.
- **Số thao tác ít:** mô phỏng trực tiếp thay vì cấu trúc dữ liệu phức tạp.

Đây chỉ là tín hiệu để tìm thuật toán, không phải kết luận. Ví dụ, “giá trị nhỏ” không đủ để dùng quy hoạch động theo tổng nếu số phần tử khiến tổng vẫn quá lớn.

### 3.1. Phân biệt miền bao phủ và điểm nhóm

Nếu thuật toán giải được mọi dữ liệu của nhóm G1 và G2, với hai nhóm độc lập và cùng đạt trong bài nộp được tính điểm, nó nhận tổng điểm G1 và G2.

Nếu thuật toán chỉ giải được **một số** kiểm thử thuộc G2, không thể ghi trước điểm G2 khi nhóm yêu cầu đúng tất cả kiểm thử. Nên ghi hai cột riêng:

- **Điểm có cơ sở bảo đảm:** thuật toán có chứng minh và chi phí phù hợp cho toàn bộ miền nhóm.
- **Điểm thực tế hệ thống trả về:** còn chịu ảnh hưởng của lỗi cài đặt, giới hạn thật và quy tắc chấm.

“Có cơ sở bảo đảm” không có nghĩa code chưa kiểm thử đã chắc chắn đạt.

### 3.2. Không chọn nhánh theo mã subtask tưởng tượng

Thông thường chương trình chỉ nhận dữ liệu bài toán, không được cấp một biến nói rằng “đây là subtask 2”. Nhánh xử lý phải dựa vào tính chất quan sát được, chẳng hạn:

- `n <= 2000`;
- dãy không giảm;
- mọi trọng số bằng 1.

Không suy đoán nhóm từ thứ tự kiểm thử, thời gian chạy, tên file ẩn hoặc một kiểu dữ liệu đầu vào tình cờ gặp trong mẫu.

## 4. Ví dụ xuyên suốt: đếm cặp có tổng không vượt ngưỡng

Đây là một bài toán minh họa tự chứa, không gắn với một hệ thống chấm cụ thể.

### 4.1. Đề bài

Cho dãy gồm `n` số nguyên `a[0], a[1], ..., a[n-1]` và số nguyên `K`. Đếm số cặp chỉ số:

```text
0 <= i < j < n
a[i] + a[j] <= K
```

Hai cặp chỉ số khác nhau được tính riêng, kể cả khi các phần tử có cùng giá trị.

**Đầu vào**

- Dòng đầu: `n K`.
- Dòng thứ hai: `n` số nguyên của dãy.

**Đầu ra**

- Một số nguyên là số cặp thỏa mãn.

**Ràng buộc chung**

- `1 <= n <= 200000`.
- `-10^12 <= a[i] <= 10^12`.
- `-2 * 10^12 <= K <= 2 * 10^12`.
- Giới hạn minh họa: 2 giây, 256 MiB.

**Các nhóm chấm độc lập, không có phụ thuộc**

| Nhóm | Điểm | Điều kiện bổ sung |
|---|---:|---|
| G1 | 20 | `n <= 2000` |
| G2 | 30 | Dãy đã không giảm |
| G3 | 50 | Không có điều kiện bổ sung |

Mỗi nhóm chỉ nhận điểm nếu đúng tất cả kiểm thử trong nhóm. Điểm cuối là điểm cao nhất của **một bài nộp hoàn chỉnh**.

Miền ràng buộc giữa các nhóm có thể giao nhau; các trọng số vẫn là điểm của ba nhóm chấm riêng. Một thuật toán tổng quát có thể đạt cả ba nhóm.

**Ví dụ**

```text
Input
5 7
1 2 3 4 5

Output
6
```

Các cặp giá trị theo chỉ số là `(1,2)`, `(1,3)`, `(1,4)`, `(1,5)`, `(2,3)`, `(2,4)`. Vì vậy đáp án là 6.

### 4.2. Mốc A: vét cạn để lấy G1

Duyệt mọi cặp `i < j`:

```cpp
long long count_bruteforce(const std::vector<long long>& a, long long K) {
    long long answer = 0;
    int n = static_cast<int>(a.size());
    for (int i = 0; i < n; ++i) {
        for (int j = i + 1; j < n; ++j) {
            if (a[i] + a[j] <= K) {
                ++answer;
            }
        }
    }
    return answer;
}
```

- Đúng vì mỗi cặp chỉ số được xét đúng một lần.
- Thời gian: `O(n^2)`.
- Bộ nhớ phụ: `O(1)`, ngoài dãy đầu vào.

Với `n = 2000`, có 1.999.000 cặp. Với `n = 200000`, có 19.999.900.000 cặp. Sự khác biệt này đủ lớn để không được coi lời giải G1 là lời giải cho toàn bộ ràng buộc.

Vét cạn là một mốc có ý nghĩa: vừa có cơ sở lấy 20 điểm, vừa tạo chương trình tham chiếu cho việc kiểm thử lời giải nhanh trên dữ liệu nhỏ. Không cần loại bỏ nó ngay khi có ý tưởng tốt hơn.

### 4.3. Mốc B: khai thác dãy không giảm để lấy thêm G2

Với dãy đã không giảm, dùng hai con trỏ `left` và `right`.

- Nếu `a[left] + a[right] <= K`, mọi phần tử ở các vị trí từ `left + 1` đến `right` đều ghép được với `left`. Cộng `right - left`, rồi tăng `left`.
- Nếu tổng lớn hơn `K`, không phần tử nào từ `left` đến `right - 1` ghép được với `right`, vì chúng không nhỏ hơn `a[left]`. Giảm `right`.

```cpp
// Điều kiện trước: a đã không giảm.
long long count_sorted(const std::vector<long long>& a, long long K) {
    int left = 0;
    int right = static_cast<int>(a.size()) - 1;
    long long answer = 0;

    while (left < right) {
        if (a[left] + a[right] <= K) {
            answer += right - left;
            ++left;
        } else {
            --right;
        }
    }
    return answer;
}
```

Bất biến: trước mỗi vòng lặp, các cặp chưa được quyết định nằm trong đoạn `[left, right]`. Mỗi bước loại một đầu mút sau khi đã tính đủ các cặp hợp lệ chứa nó, hoặc chứng minh rằng không có cặp hợp lệ chứa nó. Do đó không đếm thiếu hay đếm lặp.

Mỗi bước dịch một con trỏ, nên thời gian là `O(n)`, bộ nhớ phụ `O(1)`. Lập luận vẫn đúng với số âm và phần tử trùng nhau.

Một lời giải kết hợp có thể chọn:

```text
Nếu dãy đã không giảm:
    dùng hai con trỏ
Ngược lại nếu n <= 2000:
    dùng vét cạn
Ngược lại:
    chưa có thuật toán được bảo đảm trong phiên bản hiện tại
```

Đây là bản đồ thiết kế, không phải mã nộp hoàn chỉnh. Nhánh chưa hỗ trợ không được hiểu là quyền in một giá trị tùy ý rồi coi nó đúng. Một chương trình nộp thật vẫn phải tuân thủ giao thức vào/ra; phần chưa giải được không có bảo đảm nhận điểm.

Nếu cài đặt cả hai nhánh đúng trong cùng một chương trình và không bị lỗi đọc dữ liệu, lời giải có cơ sở đạt G1 + G2 = 50 điểm. Không được tính thêm G3 chỉ vì lời giải cũng giải được vài kiểm thử dễ trong G3.

### 4.4. Mốc C: sắp xếp trước để mở rộng ra toàn bộ dữ liệu

Bài toán chỉ cần **số lượng** cặp chỉ số, không cần in lại chỉ số ban đầu. Sắp xếp là một hoán vị các phần tử; mỗi lần xuất hiện vẫn là một phần tử riêng. Vì điều kiện chỉ phụ thuộc vào hai giá trị, số cặp hợp lệ không thay đổi sau hoán vị.

Do đó:

1. Sắp xếp dãy.
2. Chạy thuật toán hai con trỏ.

Thời gian tổng: `O(n log n)`; dãy đầu vào dùng `O(n)` bộ nhớ, thuật toán hai con trỏ dùng `O(1)` bộ nhớ phụ. Với cách triển khai `std::sort` thông dụng, ngăn xếp phục vụ sắp xếp có độ lớn logarithmic; không cần tạo bảng hai chiều hay lưu mọi cặp.

Đây là mã C++17 hoàn chỉnh cho ví dụ:

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

long long count_sorted(const std::vector<long long>& a, long long K) {
    int left = 0;
    int right = static_cast<int>(a.size()) - 1;
    long long answer = 0;

    while (left < right) {
        if (a[left] + a[right] <= K) {
            answer += right - left;
            ++left;
        } else {
            --right;
        }
    }
    return answer;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    long long K;
    std::cin >> n >> K;

    std::vector<long long> a(n);
    for (long long& value : a) {
        std::cin >> value;
    }

    std::sort(a.begin(), a.end());
    std::cout << count_sorted(a, K) << '\n';
    return 0;
}
```

Dùng số nguyên 64 bit cho giá trị, tổng hai giá trị và đáp án. Đáp án lớn nhất ở ràng buộc trên là:

```text
n * (n - 1) / 2 = 19.999.900.000
```

Nếu tự tính biểu thức này bằng C++, viết `1LL * n * (n - 1) / 2` để phép nhân được thực hiện ở kiểu 64 bit, không chỉ gán một kết quả đã tràn sang biến 64 bit.

Việc mã có độ phức tạp phù hợp không thay thế chạy thử hiệu năng trên môi trường thi. Không suy từ giới hạn 2 giây rằng có một số phép toán cố định luôn được chấp nhận ở mọi máy hoặc mọi ngôn ngữ.

### 4.5. Từ ví dụ rút ra cách chọn mốc

| Phiên bản | Miền có cơ sở được giải đầy đủ | Điểm mục tiêu |
|---|---|---:|
| A: vét cạn | G1 | 20 |
| B: nhận biết dãy không giảm, kết hợp vét cạn | G1 và G2 | 50 |
| C: sắp xếp rồi hai con trỏ | G1, G2 và G3 | 100 |

Trong ví dụ này, sau khi đã có thuật toán hai con trỏ, thêm sắp xếp khá ngắn. Nếu hiểu rõ tính đúng của phép sắp xếp, đi thẳng từ A lên C có thể tốt hơn dành thời gian hoàn thiện B. Bảng mốc là công cụ ra quyết định, không phải nghi thức bắt buộc phải nộp mọi phiên bản.

## 5. Chọn bước nâng cấp theo điểm tăng thêm

Không so sánh tổng điểm của hai thuật toán mà quên số điểm đang có.

Nếu đã giữ 50 điểm, một hướng giải bao phủ cùng hai nhóm ấy không tạo thêm 50 điểm. Lợi ích điểm trực tiếp của nó là 0, dù nó vẫn có thể hữu ích nếu giảm rủi ro, đơn giản hóa code hoặc là bước đệm cho lời giải đầy đủ.

Một thước đo nhanh là:

```text
mức ưu tiên ≈ xác suất hoàn thành đúng
              × số điểm tăng thêm thực sự
              / thời gian cần thiết
```

Thời gian phải gồm suy luận, cài đặt, kiểm thử, sửa lỗi và nộp, không chỉ thời gian gõ code.

Ví dụ còn 45 phút, đang có 40 điểm, có hai hướng nâng cấp loại trừ nhau vì tổng thời gian vượt phần còn lại:

| Hướng | Điểm tăng thêm nếu thành công | Thời gian | Xác suất tự ước lượng | Điểm kỳ vọng/phút |
|---|---:|---:|---:|---:|
| X: bổ sung miền đơn giản | 15 | 12 phút | 0,9 | 1,125 |
| Y: thuật toán mới, chưa chắc chứng minh | 40 | 40 phút | 0,35 | 0,35 |

X thường là lựa chọn an toàn hơn nếu mục tiêu là tăng điểm ổn định. Nhưng đây là một mô hình quyết định sơ bộ, không phải công thức tối ưu tuyệt đối:

- Xác suất là đánh giá chủ quan, không phải thông số do hệ thống chấm cung cấp.
- Điểm tăng thêm phải tính cả phụ thuộc giữa các nhóm.
- Nếu Y có thể làm hỏng điểm cũ theo cơ chế lấy bài cuối, phải tính cả khả năng mất điểm.
- Một hướng làm xong sớm có thể tạo thời gian cho bài khác.
- Khi mục tiêu là vượt một ngưỡng điểm cụ thể, mức biến động của kết quả cũng quan trọng.

Không nên dành toàn bộ thời gian còn lại cho một hướng chỉ vì nó có trần điểm cao hơn.

## 6. Giữ điểm khi nâng cấp lời giải

### 6.1. Giữ phiên bản đã được xác nhận

Trước một thay đổi lớn, lưu lại phiên bản đã có điểm bằng cơ chế được phép trong môi trường thi. Ghi rõ:

- Phiên bản nào đã nộp.
- Điểm và nhóm nào thực tế đã đạt.
- Thuật toán và giới hạn mà phiên bản đó được thiết kế để xử lý.

Lưu code là để có thể phục hồi, không có nghĩa hệ thống sẽ tự giữ điểm từ phiên bản đó. Cách giữ điểm vẫn phụ thuộc quy tắc đã đọc ở đầu bài.

### 6.2. Coi mỗi nhánh là một hợp đồng

Mỗi nhánh có ba phần:

1. **Điều kiện trước:** dữ liệu phải thỏa tính chất gì?
2. **Cam kết:** nhánh trả về đáp án đúng nào?
3. **Chi phí:** thời gian và bộ nhớ tối đa ra sao?

Ở ví dụ trên, gọi `count_sorted` trên dãy chưa sắp xếp vi phạm điều kiện trước. Việc hàm chạy rất nhanh và đúng trên mẫu không cứu được lỗi đó.

Đặc biệt chú ý thứ tự các nhánh. Với nhiều tính chất giao nhau, một nhánh đứng trước có thể chặn một nhánh đúng hơn ở sau. Không dùng điều kiện “có vẻ thường đúng” để đưa dữ liệu lớn vào thuật toán bậc hai.

### 6.3. Dành thời gian chốt bài

Cuối cuộc thi, ưu tiên xác nhận hơn là đổi thuật toán liên tục:

- Biên dịch đúng tệp nguồn, đúng phiên bản ngôn ngữ dự định nộp.
- Chạy lại ca nhỏ, ca biên và ca lớn phù hợp.
- Xóa đầu ra gỡ lỗi, kiểm tra định dạng.
- Xác nhận bài nộp xuất hiện trên hệ thống và xem trạng thái chấm.
- Đối chiếu quy tắc giữ điểm trước khi quyết định nộp thêm hoặc khôi phục bản cũ.

Một thay đổi chưa kiểm thử có thể làm mất nhiều điểm hơn phần điểm mà nó nhắm tới.

## 7. Kiểm thử để bảo vệ các subtask

Dùng hai lớp kiểm thử: kiểm tra đáp án trên dữ liệu nhỏ và kiểm tra tài nguyên ở dữ liệu lớn.

### 7.1. Các ca chức năng cho ví dụ đếm cặp

| Dữ liệu | K | Đáp án | Lỗi dễ phát hiện |
|---|---:|---:|---|
| `[5]` | 10 | 0 | Đếm một phần tử ghép với chính nó |
| `[2, 2, 2, 2]` | 4 | 6 | Đếm cặp giá trị thay vì cặp chỉ số |
| `[1, 2, 3]` | 3 | 1 | Dùng `<` thay vì `<=` |
| `[4, 5]` | 8 | 0 | Cộng nhầm số cặp khi không có cặp hợp lệ |
| `[-5, -1, 2, 4]` | 0 | 3 | Giả định mọi số đều không âm |
| `[4, 1, 3, 2]` | 5 | 4 | Chạy hai con trỏ khi chưa sắp xếp |

Với `[-5, -1, 2, 4]`, ba cặp hợp lệ đều chứa `-5`. Với `[4, 1, 3, 2]`, các cặp có tổng không quá 5 là `(4,1)`, `(1,3)`, `(1,2)`, `(3,2)`.

### 7.2. Kiểm thử đối chiếu

Trên nhiều dãy nhỏ, chẳng hạn `1 <= n <= 30`:

1. Sinh giá trị âm, dương, bằng nhau và chọn nhiều giá trị `K`.
2. Tính đáp án bằng vét cạn.
3. Tính đáp án bằng lời giải nhanh trên một bản sao của dãy.
4. So sánh; khi khác nhau, in và lưu dữ liệu gây lỗi để phân tích.

Vét cạn trong ví dụ có cấu trúc độc lập với hai con trỏ, nên thích hợp làm bộ đối chiếu. Tuy vậy, hai chương trình cùng một lỗi về kiểu số hoặc cùng hiểu sai đề vẫn có thể cho kết quả giống nhau. Phải có cả ca được tính tay.

### 7.3. Kiểm thử đúng biên của từng nhánh

Nếu phiên bản từng phần chuyển thuật toán tại `n = 2000`, cần thử:

- `n = 1999`, `2000`, `2001`;
- dãy đã không giảm và dãy chỉ có một cặp phần tử kề bị đảo;
- dữ liệu vừa nhỏ vừa đã sắp xếp;
- dữ liệu lớn nhưng không thỏa tính chất đặc biệt.

Với lời giải đầy đủ, thử `n = 200000` và mọi giá trị bằng nhau, để tạo số cặp rất lớn. Kiểm tra cả thời gian, bộ nhớ và kiểu số. Không cần tạo thủ công hàng tỷ cặp để xác định đáp án kỳ vọng: nếu mọi cặp đều hợp lệ thì dùng `n(n-1)/2`.

## 8. Đọc phản hồi chấm để sửa đúng chỗ

| Phản hồi | Hướng điều tra trước |
|---|---|
| WA ở một nhóm từng đạt | Thay đổi gần nhất, điều kiện chọn nhánh, dấu so sánh, kiểu số, dữ liệu chưa được khởi tạo lại |
| TLE chỉ ở nhóm lớn | Độ phức tạp thật, vòng lặp lồng nhau, nhánh vét cạn bị gọi sai, thao tác sao chép lớn |
| MLE | Kích thước bảng, số bản sao dữ liệu, lưu toàn bộ cặp hoặc trạng thái |
| RE | Truy cập ngoài mảng, đệ quy quá sâu, cấp phát thất bại, hành vi không xác định |
| CE | Tệp nộp, cú pháp, thư viện và phiên bản ngôn ngữ |
| Điểm không tăng dù một nhóm có vẻ chạy đúng | Điều kiện đạt toàn nhóm, phụ thuộc nhóm, cách gộp bài nộp, trạng thái chấm chưa hoàn tất |

WA là sai đáp án, TLE là vượt thời gian, MLE là vượt bộ nhớ, RE là lỗi khi chạy và CE là lỗi biên dịch. Tên phản hồi có thể khác giữa các hệ thống.

Đừng kết luận “thuật toán sai” chỉ từ việc mất điểm; cũng đừng kết luận “chỉ cần tối ưu hằng số” khi TLE. Phản hồi chỉ khoanh vùng. Cần tạo một giả thuyết có thể kiểm chứng, rồi dùng dữ liệu nhỏ hoặc dữ liệu biên để xác nhận.

Một nhóm đạt cho biết chương trình qua các kiểm thử của nhóm đó, không phải một chứng minh tổng quát cho mọi đầu vào thỏa ràng buộc. Hãy kết hợp kết quả chấm với lập luận về thuật toán.

## 9. Bài tập tự kiểm tra

### Bài 1: Điểm nằm ở đâu?

Một bài có ba nhóm độc lập 20, 30, 50 điểm, chấm toàn nhóm. Hai bài nộp lần lượt được `(20,0,0)` và `(0,30,0)`.

1. Điểm là bao nhiêu nếu lấy bài nộp có tổng cao nhất?
2. Điểm là bao nhiêu nếu lấy tốt nhất từng nhóm qua các bài nộp?
3. Nếu lấy bài nộp có tổng cao nhất, phải thay đổi gì để có cơ sở đạt 50 điểm?

### Bài 2: Phụ thuộc có thể làm mất điểm

Một bài khác có nhóm A trị giá 10 điểm, nhóm B trị giá 30 điểm. Theo quy định, B chỉ được tính nếu cùng bài nộp đạt A. Chương trình vượt mọi kiểm thử riêng của B nhưng trượt một kiểm thử của A.

Chương trình có nhận 30 điểm của B không? Vì sao việc chỉ sửa nhánh B có thể không làm điểm tăng?

### Bài 3: Chọn việc trong 18 phút cuối

Bạn đang có một bản được xác nhận 50 điểm. Hệ thống lấy bài nộp có điểm cao nhất.

- Hướng P: ước tính 10 phút gồm kiểm thử và nộp; có 80% khả năng lấy thêm 10 điểm.
- Hướng Q: ước tính 25 phút gồm kiểm thử và nộp; có 70% khả năng lấy thêm 40 điểm.

Chọn hướng nào nếu các ước tính hiện tại đáng tin? Có thể chỉ dùng tỷ lệ điểm kỳ vọng/phút để quyết định không?

### Bài 4: Nhánh hai con trỏ

Một chương trình gọi hai con trỏ trực tiếp khi `n > 2000`, còn lại vét cạn.

Chương trình có cơ sở đạt G1 và G2 của ví dụ không? Vì sao đây chưa phải lời giải toàn bài? Thiết kế nhánh thế nào để điều kiện áp dụng của hai con trỏ rõ ràng hơn?

## 10. Tự đối chiếu

**Bài 1.** Lần lượt là 30 và 50 điểm. Với cơ chế lấy bài tốt nhất, cần một chương trình duy nhất có khả năng giải đầy đủ cả hai nhóm, và thực sự đạt cả hai trong cùng bài nộp được chấm.

**Bài 2.** Không nhận điểm B theo quy định đã cho. Phải sửa nguyên nhân khiến A chưa đạt; việc B đúng riêng lẻ không đủ mở khóa điểm.

**Bài 3.** P phù hợp với 18 phút còn lại; Q vượt ngân sách thời gian. Dù Q có tỷ lệ kỳ vọng `28/25 = 1,12` điểm/phút, cao hơn P với `8/10 = 0,8`, một hướng không kịp hoàn thành vẫn không phù hợp. Cần tính tính khả thi và giữ thời gian dự phòng, không chỉ xếp tỷ lệ.

**Bài 4.** Có cơ sở nhắm 50 điểm nếu cài đặt đúng: mọi dữ liệu G1 đi vào vét cạn; dữ liệu G2 nhỏ cũng đi vào vét cạn, còn dữ liệu G2 lớn đã được đề bảo đảm không giảm nên dùng được hai con trỏ. Tuy nhiên, `n > 2000` không tự suy ra dãy không giảm. Đầu vào lớn chưa sắp xếp thuộc miền tổng quát vẫn có thể sai, nên chưa có cơ sở lấy G3. Thiết kế hợp đồng nhánh rõ ràng hơn là kiểm tra tính không giảm trước, dùng vét cạn cho miền nhỏ còn lại; hoặc sắp xếp mọi dãy rồi dùng hai con trỏ để giải toàn bài. Không được lẫn “bao phủ đủ các nhóm mục tiêu” với “đã giải xong toàn bộ miền”.

## 11. Checklist mang vào phòng thi

- [ ] Đã biết bài có thực sự cho điểm từng phần và cách gộp nhiều bài nộp.
- [ ] Đã ghi điểm nhóm, ràng buộc và phụ thuộc.
- [ ] Mỗi lời giải mục tiêu có lập luận đúng và chi phí phù hợp cho toàn miền.
- [ ] Điểm tăng thêm không cộng trùng các nhóm đã có.
- [ ] Điều kiện chọn nhánh xuất phát từ dữ liệu, không từ suy đoán kiểm thử.
- [ ] Đã giữ bản có điểm và kiểm thử lại các miền cũ sau thay đổi.
- [ ] Còn đủ thời gian biên dịch, chạy, nộp và xác nhận trạng thái.

**Nguyên tắc chốt:** lấy phần điểm có cơ sở trước, mở rộng khi lợi ích đủ lớn, và chỉ tuyên bố một nhóm được bảo vệ khi cả điều kiện áp dụng, tính đúng lẫn giới hạn tài nguyên đều được kiểm soát.
