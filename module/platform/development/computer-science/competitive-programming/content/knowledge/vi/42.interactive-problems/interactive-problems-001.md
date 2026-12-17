# Đọc giao thức hỏi đáp và giới hạn số truy vấn

## Mục tiêu

Trong bài tương tác, tìm được thuật toán đúng chưa đủ. Chương trình còn phải nói chuyện đúng với **bộ tương tác** (interactor): gửi câu hỏi hợp lệ, đẩy dữ liệu ra đúng lúc, đọc đúng phản hồi và kết thúc theo quy định.

Sau bài này, bạn có thể:

- Chuyển mô tả đề thành một giao thức có thứ tự gửi, nhận rõ ràng.
- Phân biệt dữ liệu công khai, dữ liệu ẩn, truy vấn và đáp án cuối.
- Chứng minh số truy vấn trong trường hợp xấu nhất trước khi cài đặt.
- Nhận ra lỗi giao tiếp dù ý tưởng thuật toán không sai.

Ví dụ xuyên suốt là một bài tự xây dựng về tìm số bí mật. Các ký hiệu và quy tắc của ví dụ chỉ áp dụng cho ví dụ này; khi thi, luôn lấy giao thức trong đề làm chuẩn.

## 1. Bài tương tác khác bài đọc đầu vào thông thường thế nào?

Với bài thông thường, dữ liệu đầu vào đã có sẵn. Chương trình đọc dữ liệu, tính toán rồi in đáp án.

Với bài tương tác, một phần dữ liệu bị ẩn. Chương trình được phép hỏi một số câu, và câu trả lời phụ thuộc vào câu vừa hỏi:

```text
Chương trình                         Bộ tương tác
    |                                      |
    | <----- dữ liệu công khai ------------|
    |                                      |
    | ------ truy vấn thứ nhất ----------->|
    | <----- phản hồi thứ nhất ------------|
    |                                      |
    | ------ truy vấn tiếp theo ---------->|
    | <----- phản hồi tiếp theo -----------|
    |                                      |
    | ------ đáp án cuối ----------------->|
    |           kết thúc                   |
```

Nếu chương trình chờ đọc phản hồi khi chưa gửi câu hỏi, hai phía có thể cùng chờ. Nếu chương trình in sai định dạng, bộ tương tác có thể không hiểu câu hỏi. Nếu hỏi quá giới hạn, lời giải vẫn bị loại dù đáp án cuối đúng.

Có hai lớp tính đúng cần kiểm tra độc lập:

1. **Đúng về suy luận:** mọi phản hồi hợp lệ đều được xử lý để tìm đúng đáp án.
2. **Đúng về giao thức:** mỗi thao tác gửi, đọc và kết thúc đều tuân thủ đề.

## 2. Đọc đề theo một bản hợp đồng giao tiếp

Đừng bắt đầu bằng cách viết vòng lặp hỏi đáp. Trước hết, ghi lại các mục sau.

| Mục cần đọc | Câu hỏi phải trả lời được |
|---|---|
| Dữ liệu ban đầu | Đọc những giá trị nào trước truy vấn đầu tiên? Có bao nhiêu bộ test? |
| Trạng thái ẩn | Cần tìm gì? Dữ liệu được cố định hay bộ tương tác được phép thích nghi? |
| Câu hỏi hợp lệ | Ký hiệu mở đầu, số đối số, miền giá trị và cách xuống dòng là gì? |
| Phản hồi | Mỗi truy vấn nhận bao nhiêu giá trị? Từng giá trị có ý nghĩa gì? |
| Giới hạn truy vấn | Tối đa bao nhiêu? Tính riêng từng test hay cộng cả lần chạy? |
| Báo lỗi | Giá trị nào yêu cầu dừng ngay? Mất kết nối hoặc hết đầu vào xử lý ra sao? |
| Đáp án cuối | In theo mẫu nào? Có tính vào số truy vấn không? |
| Sau đáp án | Thoát ngay, đọc xác nhận, hay chuyển sang test kế tiếp? |
| Đẩy dữ liệu | Phải flush sau thao tác nào? Có giao diện thư viện thay cho stdin/stdout không? |

### 2.1. Không tự suy diễn quy tắc còn thiếu

Các giao thức sau khác nhau dù cùng mô tả “hỏi giá trị tại vị trí i”:

```text
? i
```

```text
1 i
```

```text
query i
```

Một giao thức có thể đánh số vị trí từ 1, giao thức khác từ 0. Một phản hồi âm có thể là dữ liệu hợp lệ, không nhất thiết là báo lỗi. Một bài yêu cầu đọc xác nhận sau đáp án, bài khác yêu cầu thoát ngay.

Vì vậy:

- Không thêm ký hiệu cho “dễ hiểu”.
- Không thêm dòng giải thích vào đầu ra.
- Không sao chép cách kết thúc từ một bài tương tác khác.
- Không giả định mọi bài đều giao tiếp bằng từng dòng văn bản. Nếu đề cung cấp hàm hỏi qua thư viện, phải dùng đúng giao diện đó.

### 2.2. Chú ý bộ tương tác thích nghi

Trong một số bài, dữ liệu ẩn được chọn cố định từ đầu. Trong bài khác, bộ tương tác được phép trả lời thích nghi, miễn các phản hồi vẫn thỏa điều kiện đề quy định.

Không được dựa vào một giả định như “số bí mật chắc đã được chọn ngẫu nhiên” nếu đề không bảo đảm điều đó. Cần chứng minh chiến lược hoạt động với mọi chuỗi phản hồi được phép. Ví dụ ở bài này dùng **một số bí mật cố định**.

## 3. Giao thức mẫu: tìm số bí mật bằng câu hỏi đúng/sai

### 3.1. Đề bài tự chứa

Bộ tương tác giữ một số nguyên cố định x trong đoạn [1, N]. Bạn phải tìm chính xác x.

Ngay đầu chương trình, bộ tương tác gửi một dòng:

```text
N Q
```

Trong đó:

- 1 ≤ N ≤ 1.000.000.000.
- 0 ≤ Q ≤ 30.
- Q đủ lớn cho chiến lược dùng tối đa ceil(log2 N) truy vấn.
- Chỉ có **một bộ test** trong một lần chạy.

Bạn được gửi truy vấn:

```text
? y
```

với y là số nguyên thuộc [1, N]. Sau khi nhận một truy vấn hợp lệ, bộ tương tác gửi đúng một số nguyên:

| Phản hồi | Ý nghĩa |
|---|---|
| 1 | x ≤ y |
| 0 | x > y |
| -1 | Giao tiếp không hợp lệ hoặc có lỗi; chương trình phải dừng ngay |

Mỗi dòng bắt đầu bằng `?` là một truy vấn, kể cả hỏi lại cùng một y. Không được gửi quá Q truy vấn.

Khi đã biết x, gửi:

```text
! x
```

Dòng đáp án cuối không tính vào số truy vấn. Phải flush sau mỗi truy vấn và sau đáp án cuối. Sau dòng đáp án, chương trình kết thúc ngay, không chờ thêm phản hồi. Đây là quy tắc riêng của ví dụ.

### 3.2. Tóm tắt bằng trạng thái

```text
Đọc N, Q
   |
   v
Còn nhiều ứng viên? --- không ---> In "! x", flush, kết thúc
   |
   có
   v
Kiểm tra ngân sách còn lại
   |
   v
In "? y" và flush
   |
   v
Đọc đúng một phản hồi
   |
   +--- EOF / -1 / phản hồi ngoài miền ---> Dừng, không gửi thêm
   |
   v
Thu hẹp tập ứng viên
   |
   +-------------------------------------> quay lại
```

Đọc thất bại không phải là phản hồi 0. Dòng báo lỗi cũng không phải dữ liệu để tiếp tục suy luận.

## 4. Thiết kế thuật toán từ ý nghĩa phản hồi

Duy trì một đoạn [L, R] chứa toàn bộ ứng viên còn có thể là x.

Ban đầu:

```text
L = 1
R = N
```

Khi L < R, chọn:

```text
mid = L + (R - L) / 2
```

Phép chia ở đây là chia nguyên lấy phần nguyên xuống.

Gửi `? mid`:

- Nếu nhận 1, biết x ≤ mid, đặt R = mid.
- Nếu nhận 0, biết x > mid, đặt L = mid + 1.

Khi L = R, chỉ còn một ứng viên, có thể in đáp án mà không cần truy vấn xác nhận.

### 4.1. Vì sao cập nhật như vậy là đúng?

Bất biến của vòng lặp là:

> Trước mỗi truy vấn, x luôn thuộc [L, R].

Bất biến đúng lúc đầu vì đề bảo đảm x thuộc [1, N].

Nếu phản hồi là 1, x thuộc [L, mid], nên giữ nửa này không loại mất đáp án. Nếu phản hồi là 0, x thuộc [mid + 1, R], nên giữ nửa còn lại cũng không loại mất đáp án.

Khi L < R, luôn có L ≤ mid < R. Vì vậy, mỗi lần cập nhật đều làm đoạn ngắn đi. Đến lúc L = R, bất biến cho biết x bằng chính giá trị đó.

### 4.2. Hai lỗi lệch biên thường gặp

**Lỗi 1: nhận 0 nhưng đặt L = mid.**

Nếu [L, R] = [4, 5], thì mid = 4. Phản hồi 0 mà đặt L = 4 sẽ giữ nguyên đoạn, dẫn đến hỏi lặp và hết ngân sách.

**Lỗi 2: nhận 1 nhưng đặt R = mid - 1.**

Phản hồi 1 chỉ cho biết x ≤ mid. Giá trị x = mid vẫn có thể đúng, nên loại mid sẽ làm mất đáp án.

Ý nghĩa phản hồi quyết định biên cập nhật. Không áp dụng máy móc một mẫu tìm kiếm nhị phân khác.

## 5. Đếm truy vấn trước khi viết mã

### 5.1. Giới hạn trường hợp xấu nhất

Giả sử hiện còn s ứng viên liên tiếp. Sau một truy vấn ở giữa, số ứng viên còn lại không vượt quá:

```text
ceil(s / 2)
```

Sau k truy vấn, số ứng viên không vượt quá ceil(N / 2^k). Muốn chỉ còn một ứng viên, chỉ cần:

```text
2^k ≥ N
k = ceil(log2 N)
```

Với N ≤ 1.000.000.000:

```text
2^29 = 536.870.912
2^30 = 1.073.741.824
```

Do đó, nhiều nhất 30 truy vấn là đủ. Với N = 1, không cần hỏi gì.

Có thể tính cận này hoàn toàn bằng số nguyên:

```text
needed = 0
size = N
while size > 1:
    size = (size + 1) / 2
    needed += 1
```

Trong giới hạn của ví dụ, `size + 1` không gây tràn với số nguyên 64 bit. Với miền giá trị khác, phải kiểm tra lại phép tính trung gian.

### 5.2. Vì sao phải lấy cận xấu nhất?

N = 13 có thể tìm ra đáp án sau 3 truy vấn trong một số nhánh, nhưng chiến lược vẫn có nhánh cần 4 truy vấn. Không thể lấy “thường khoảng 3 câu” làm bảo đảm.

Nếu Q = 3 và N = 13, không có chiến lược luôn đúng chỉ với các phản hồi 0/1 trong giao thức này. Một cây quyết định sâu tối đa 3 có nhiều nhất 2^3 = 8 lá, không đủ phân biệt 13 giá trị x khác nhau.

Lập luận tổng quát: với Q câu trả lời nhị phân, cần 2^Q ≥ N để phân biệt mọi khả năng. Tìm kiếm nhị phân đạt cận ceil(log2 N) trong trường hợp xấu nhất.

### 5.3. Ngân sách không phải thời gian chạy

Bài tương tác thường có nhiều giới hạn cùng lúc:

- **Số truy vấn:** số câu hỏi gửi cho bộ tương tác.
- **Thời gian:** bao gồm tính toán và chi phí giao tiếp.
- **Bộ nhớ:** dữ liệu chương trình giữ lại.
- **Kích thước truy vấn:** một số đề giới hạn số phần tử hoặc độ dài câu hỏi.

Một thuật toán có thời gian CPU nhỏ vẫn có thể bị loại vì hỏi quá nhiều. Ngược lại, ít truy vấn không bảo đảm chạy nhanh nếu mỗi truy vấn cần xử lý cục bộ quá nặng.

Ví dụ này dùng O(log N) truy vấn, O(log N) bước xử lý cục bộ và O(1) bộ nhớ, ngoài chi phí vào/ra.

### 5.4. Nếu có nhiều bộ test

Ví dụ của bài chỉ có một test. Khi gặp đề nhiều test, phải đọc rõ:

- Có số T ban đầu hay không?
- Q được cấp lại cho từng test hay dùng chung?
- Sau đáp án có cần đọc mã xác nhận trước khi đọc test tiếp theo?
- Khi có phản hồi lỗi, phải dừng cả chương trình hay xử lý theo quy định riêng?

Bộ đếm đặt sai phạm vi cũng là vi phạm giao thức, dù thuật toán cho từng test đúng.

## 6. Một phiên hỏi đáp hoàn chỉnh

Giả sử N = 13, Q = 4 và số bí mật là x = 8. Chương trình không được biết trước x.

| Bước | Đoạn trước khi hỏi | Dòng chương trình gửi | Phản hồi | Đoạn sau cập nhật |
|---|---|---|---|---|
| 1 | [1, 13] | `? 7` | 0 | [8, 13] |
| 2 | [8, 13] | `? 10` | 1 | [8, 10] |
| 3 | [8, 10] | `? 9` | 1 | [8, 9] |
| 4 | [8, 9] | `? 8` | 1 | [8, 8] |

Sau đó chương trình gửi `! 8`, flush và kết thúc. Tổng cộng đúng 4 truy vấn; dòng đáp án không làm tổng tăng thành 5.

Nhật ký diễn giải:

```text
Bộ tương tác -> chương trình: 13 4
Chương trình -> bộ tương tác: ? 7
Bộ tương tác -> chương trình: 0
Chương trình -> bộ tương tác: ? 10
Bộ tương tác -> chương trình: 1
Chương trình -> bộ tương tác: ? 9
Bộ tương tác -> chương trình: 1
Chương trình -> bộ tương tác: ? 8
Bộ tương tác -> chương trình: 1
Chương trình -> bộ tương tác: ! 8
```

Các nhãn “Chương trình -> bộ tương tác” chỉ để đọc nhật ký, không phải nội dung phải in.

Đây không phải một khối đầu vào tĩnh chứa cả câu hỏi lẫn câu trả lời. Nếu muốn phát lại riêng nhánh trên bằng tay, đầu vào của chương trình chỉ gồm:

```text
13 4
0
1
1
1
```

Cách phát lại này chỉ kiểm tra được nhánh tương ứng. Nó không thay thế bộ tương tác thật và không tự phát hiện chương trình hỏi sai câu.

## 7. Flush: gửi thật trước khi chờ đọc

Dữ liệu in ra thường đi qua một bộ đệm. Viết ký tự xuống dòng không luôn có nghĩa là bên kia đã nhận được dữ liệu.

Tình huống bị treo:

1. Chương trình ghi câu hỏi vào bộ đệm nhưng chưa đẩy ra.
2. Chương trình chờ đọc phản hồi.
3. Bộ tương tác chưa nhận câu hỏi nên cũng chờ.
4. Không phía nào tiếp tục.

Trong C++, hai cách phổ biến để đẩy câu hỏi ra là:

```cpp
cout << "? " << y << endl;          // Xuống dòng và flush.
```

hoặc:

```cpp
cout << "? " << y << '\n' << flush;
```

Nếu dùng `cin.tie(nullptr)`, không nên trông cậy việc đọc bằng `cin` tự flush `cout`. Hãy flush rõ ràng tại ranh giới giao thức.

Không cần flush sau từng ký tự. Cần hoàn thành câu hỏi theo đúng định dạng, rồi flush trước khi chờ câu trả lời.

## 8. Cài đặt C++17 theo đúng giao thức mẫu

Hàm `ask` gom các trách nhiệm giao tiếp vào một chỗ:

- Kiểm tra truy vấn thuộc miền hợp lệ.
- Không vượt Q.
- In đúng định dạng và flush.
- Đọc đúng một phản hồi.
- Dừng khi đầu vào kết thúc hoặc xuất hiện phản hồi lỗi.

```cpp
#include <iostream>
#include <cstdlib>
using namespace std;

long long N;
int Q;
int used = 0;

int ask(long long y) {
    // Các nhánh này cho thấy lời giải đang vi phạm giao thức.
    // Dừng thay vì tiếp tục gửi câu hỏi sai.
    if (y < 1 || y > N || used >= Q) {
        exit(0);
    }

    ++used;
    cout << "? " << y << endl;

    int reply;
    if (!(cin >> reply)) {
        exit(0);                  // EOF hoặc lỗi đọc.
    }
    if (reply == -1) {
        exit(0);                  // Không in đáp án sau báo lỗi.
    }
    if (reply != 0 && reply != 1) {
        exit(0);                  // Phản hồi ngoài giao thức mẫu.
    }

    return reply;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    if (!(cin >> N >> Q)) {
        return 0;
    }
    if (N < 1 || N > 1000000000LL || Q < 0 || Q > 30) {
        return 0;
    }

    int needed = 0;
    for (long long size = N; size > 1; size = (size + 1) / 2) {
        ++needed;
    }
    if (needed > Q) {
        return 0;                 // Không đúng giả thiết của đề mẫu.
    }

    long long L = 1;
    long long R = N;

    while (L < R) {
        long long mid = L + (R - L) / 2;
        int reply = ask(mid);

        if (reply == 1) {
            R = mid;
        } else {
            L = mid + 1;
        }
    }

    cout << "! " << L << endl;
    return 0;                     // Đề mẫu không có bước đọc xác nhận.
}
```

### 8.1. Những điều đoạn mã cố ý không làm

- Không đọc x, vì x là dữ liệu ẩn.
- Không in lời nhắc như `Enter response:`.
- Không hỏi lại khi đọc lỗi, vì bộ tương tác có thể đã kết thúc.
- Không đọc thêm sau dòng đáp án, vì giao thức mẫu không gửi xác nhận.
- Không hỏi xác nhận khi L = R, vì bất biến đã đủ để kết luận.
- Không coi việc `exit(0)` là “được chấm đúng”. Nó chỉ ngừng giao tiếp; kết quả chấm do hệ thống quyết định.

Dùng `long long` và công thức `L + (R - L) / 2` giúp tránh kiểu viết cộng hai biên một cách bất cẩn. Trong mỗi bài mới, vẫn phải kiểm tra giới hạn và kiểu dữ liệu cụ thể.

## 9. Tự kiểm thử cả suy luận lẫn giao tiếp

### 9.1. Kiểm thử suy luận bằng bộ trả lời giả

Để thử thuật toán cục bộ, có thể thay việc gửi/đọc trong hàm hỏi bằng một hàm biết trước x:

```text
fake_ask(y):
    kiểm tra 1 ≤ y ≤ N
    tăng bộ đếm truy vấn
    kiểm tra bộ đếm ≤ Q
    trả về 1 nếu x ≤ y, ngược lại trả về 0
```

Lặp qua mọi x của các N nhỏ và kiểm tra:

```text
đáp án thuật toán == x
số truy vấn ≤ ceil(log2 N)
```

Đây là cách kiểm tra bất biến, lệch biên và ngân sách. Bộ trả lời giả là công cụ thử nghiệm, không phải mã được dùng để tự tạo phản hồi khi nộp bài.

Nó cũng không chứng minh chương trình đã flush đúng. Để kiểm tra giao tiếp thật giữa hai tiến trình, dùng công cụ tương tác do đề cung cấp hoặc một bộ tương tác cục bộ tuân thủ đúng giao thức.

### 9.2. Các ca tối thiểu nên có

| Ca | Điều cần quan sát |
|---|---|
| N = 1, Q = 0 | In `! 1` ngay, không gửi truy vấn |
| N = 2, x = 1 | Phản hồi 1 giữ đúng biên trái |
| N = 2, x = 2 | Phản hồi 0 tăng L, vòng lặp kết thúc |
| N = 13, x = 8 | Dùng đủ 4 truy vấn mà không hỏi câu thứ 5 |
| N = 13, x = 1 và x = 13 | Không loại nhầm hai đầu đoạn |
| N = 1.000.000.000, x ở hai đầu | Không vượt 30 truy vấn, tính biên an toàn |
| Đầu vào kết thúc sau một câu hỏi | Dừng, không dùng giá trị phản hồi cũ |
| Nhận -1 | Dừng ngay, không gửi thêm câu hỏi hoặc đáp án |
| Nhận giá trị khác -1, 0, 1 | Không tiếp tục suy luận từ dữ liệu ngoài giao thức |

Nếu bộ tương tác cục bộ lưu nhật ký, hãy đọc theo từng cặp “câu hỏi, phản hồi”. Đừng chỉ xem đáp án cuối.

### 9.3. Chẩn đoán theo triệu chứng

| Triệu chứng | Điều nên kiểm tra đầu tiên |
|---|---|
| Chờ mãi ngay truy vấn đầu | Đã flush chưa? Có đọc trước khi hỏi không? |
| Bộ tương tác báo lỗi sớm | Định dạng, số đối số, miền giá trị, số truy vấn |
| Chỉ sai ở N nhỏ | Điều kiện L < R và cập nhật biên |
| Tìm được đáp án nhưng vẫn không kết thúc | Có chờ một xác nhận không được giao thức quy định không? |
| Vượt ngân sách sát cuối | Có hỏi thừa khi chỉ còn một ứng viên không? |
| Chạy được với một bản phát lại nhưng sai khi chấm | Có nhầm bản phát lại cố định với bộ tương tác thật không? |

Tên kết quả chấm cụ thể phụ thuộc nền tảng. Không kết luận rằng mọi lần chờ lâu đều do thiếu flush: sai thứ tự đọc/ghi, định dạng sai hoặc chờ dữ liệu không tồn tại cũng có thể gây triệu chứng tương tự.

Mọi thông tin gỡ lỗi phải tách khỏi đầu ra giao thức. Khi môi trường cho phép, có thể ghi vào `cerr` trong lúc thử; không ghi nhật ký vào `cout`, và nên bỏ nhật ký không cần thiết trước khi nộp.

## 10. Bài tập tự đối chiếu

### Đề luyện

1. Với N = 10 và x = 9, hãy ghi từng câu hỏi, phản hồi, đoạn còn lại và tổng số truy vấn của thuật toán trên.
2. Với N = 1, vì sao một truy vấn “xác nhận” có thể làm lời giải bị loại nếu Q = 0?
3. Một bạn cho rằng Q = 6 luôn đủ khi N = 100. Hãy kiểm tra bằng lập luận số thông tin có thể phân biệt.
4. Nếu một đề khác yêu cầu đọc một mã xác nhận sau `! x`, đoạn kết thúc chương trình cần thay đổi ở đâu?
5. Tìm lỗi trong thao tác sau: sau phản hồi 0 cho `? mid`, chương trình đặt `R = mid`.

### Gợi ý đối chiếu

1. Các câu hỏi lần lượt là 5, 8, 9; phản hồi là 0, 0, 1. Các đoạn lần lượt thành [6, 10], [9, 10], [9, 9]. In `! 9` sau 3 truy vấn.
2. Chỉ còn đúng một ứng viên từ đầu. Hỏi thêm là vượt ngân sách, không tạo thêm thông tin cần thiết.
3. Sáu phản hồi nhị phân phân biệt được nhiều nhất 64 khả năng, ít hơn 100. Cần ít nhất 7 truy vấn trong trường hợp xấu nhất; chiến lược tìm kiếm nhị phân dùng tối đa 7.
4. Sau khi in đáp án và flush, đọc đúng mã mà đề quy định rồi xử lý việc kết thúc hoặc chuyển test. Không thêm bước này vào giao thức mẫu hiện tại.
5. Phản hồi 0 nghĩa là x > mid. Phải giữ nửa phải bằng `L = mid + 1`; đặt R = mid có thể loại toàn bộ vùng chứa đáp án.

## 11. Checklist trước khi nộp

- [ ] Đã biết chính xác dữ liệu đọc lúc đầu và phạm vi từng bộ test.
- [ ] Truy vấn có đúng ký hiệu, đối số và miền giá trị.
- [ ] Mỗi câu hỏi được flush trước khi đọc phản hồi.
- [ ] Mỗi lần hỏi đều được tính vào bộ đếm theo quy tắc đề.
- [ ] Đã chứng minh cận truy vấn trong trường hợp xấu nhất.
- [ ] Không lẫn phản hồi lỗi với dữ liệu hợp lệ.
- [ ] Đọc thất bại làm chương trình dừng, không tiếp tục với biến cũ.
- [ ] Đáp án cuối có đúng định dạng và cách kết thúc.
- [ ] Không có lời nhắc hoặc nhật ký trên luồng đầu ra giao thức.
- [ ] Đã kiểm thử biên nhỏ, nhánh dài nhất và trường hợp dùng hết ngân sách.

Điểm cốt lõi: hãy coi đề tương tác là một hợp đồng giao tiếp. Đọc hết hợp đồng, chứng minh ngân sách, rồi mới cài đặt chiến lược hỏi đáp.

