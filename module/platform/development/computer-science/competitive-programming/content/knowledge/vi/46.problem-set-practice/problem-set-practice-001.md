# Tìm phản ví dụ nhỏ nhất khi chỉ kiểm tra tổng chẵn trong bài chia dưa Codeforces 4A

## Mục tiêu của lượt luyện

Trong chương **Luyện đề theo mã bài**, bài này tập trung vào một kỹ năng nhỏ nhưng quan trọng: dùng ca biên để bác bỏ một điều kiện có vẻ hợp lý, rồi sửa điều kiện bằng chứng minh. Bài tham chiếu là **Codeforces 4A – Watermelon**.

Sau lượt luyện, bạn cần trả lời được ba câu hỏi:

- Vì sao tổng chẵn là điều kiện cần nhưng chưa đủ?
- Đầu vào dương nhỏ nhất khiến cách kiểm tra chỉ dựa vào tính chẵn trả lời sai là gì?
- Điều kiện đúng có thể được chứng minh bằng một cách chia cụ thể như thế nào?

Không cần cấu trúc dữ liệu hay vòng lặp trong lời giải cuối cùng. Phần khó nằm ở việc đọc đủ yêu cầu và không bỏ sót điều kiện dương của hai phần.

## 1. Đề bài tự chứa

Cho một số nguyên dương `w`, biểu diễn khối lượng của một quả dưa. Hãy xác định có thể chia quả dưa thành **đúng hai phần** sao cho:

1. Khối lượng của mỗi phần là một số nguyên dương.
2. Khối lượng của mỗi phần đều chẵn.
3. Tổng khối lượng hai phần bằng `w`.

Hai phần **không bắt buộc bằng nhau**.

### Đầu vào và đầu ra

- Đầu vào gồm một số nguyên dương `w`.
- In `YES` nếu tồn tại cách chia thỏa mãn; ngược lại in `NO`.
- Mỗi lần chạy chỉ xử lý một giá trị `w`; không có số lượng bộ kiểm tra ở đầu.

Viết bằng toán học, cần tìm hai số nguyên `a, b` sao cho:

```text
a + b = w
a > 0, b > 0
a % 2 = 0, b % 2 = 0
```

Chỉ cần quyết định có tồn tại hay không, không cần in ra `a` và `b`.

### Tự làm trước khi đọc phần đối chiếu

Hãy thử riêng ba đầu vào sau. Với mỗi đầu vào, ghi câu trả lời và một cách chia hợp lệ hoặc lý do không tồn tại.

```text
2
```

```text
4
```

```text
7
```

Sau đó kiểm tra giả thuyết: “Chỉ cần `w` chẵn thì in `YES`.” Nếu giả thuyết sai, tìm giá trị `w` dương nhỏ nhất bác bỏ nó.

Ba khối trên là **ba lần chạy độc lập**, không phải một đầu vào có ba dòng.

## 2. Vì sao cách chỉ kiểm tra chẵn dễ gây nhầm?

Ta biết tổng hai số chẵn luôn chẵn. Vì vậy, mọi cách chia hợp lệ đều dẫn đến:

```text
w % 2 == 0
```

Một cài đặt vội có thể biến nhận xét này thành toàn bộ lời giải:

```python
# Sai: chỉ kiểm tra một điều kiện cần.
w = int(input())
print("YES" if w % 2 == 0 else "NO")
```

Lỗi nằm ở bước suy luận:

> “Nếu chia được thì tổng chẵn” không đồng nghĩa với “Nếu tổng chẵn thì chia được”.

Điều kiện “mỗi phần phải dương” vẫn chưa được kiểm tra. Số 0 chẵn nhưng **không phải số nguyên dương**, nên cách chia có phần bằng 0 không được phép.

## 3. Tự đối chiếu: phản ví dụ nhỏ nhất là 2

Xét `w = 2`:

- Điều kiện `w % 2 == 0` đúng, nên chương trình sai in `YES`.
- Cách tách thành hai số nguyên dương duy nhất, không phân biệt thứ tự, là `1 + 1`. Cả hai phần đều lẻ.
- Cách `0 + 2` có hai số chẵn nhưng phần 0 vi phạm điều kiện dương.

Vì vậy, đáp án đúng là `NO`. Đây là **phản ví dụ**: một đầu vào hợp lệ mà kết quả của điều kiện đang xét khác kết quả đúng.

### Chứng minh tính nhỏ nhất

Trong miền số nguyên dương, giá trị duy nhất nhỏ hơn 2 là 1:

- Với `w = 1`, không thể có hai phần chẵn dương.
- Chương trình chỉ kiểm tra chẵn cũng in `NO`, vì 1 lẻ.

Do đó 1 không phải phản ví dụ, còn 2 là phản ví dụ. Suy ra **2 là phản ví dụ nhỏ nhất theo giá trị đầu vào**.

Không dùng `w = 0` để thay thế kết luận này: 0 không nằm trong miền đầu vào dương của bài.

### Đối chiếu ba ca đã giao

| Đầu vào riêng | Kết quả đúng | Giải thích |
|---|---|---|
| `2` | `NO` | Hai phần chẵn dương nhỏ nhất đã cần tổng bằng 4 |
| `4` | `YES` | Chia thành `2 + 2` |
| `7` | `NO` | Tổng hai số chẵn không thể lẻ |

Chỉ thử 4 và 7 thì chương trình sai vẫn vượt qua cả hai. Ca 2 kiểm tra đúng ranh giới mà hai ca đó bỏ sót.

## 4. Suy ra điều kiện đúng, không chỉ vá một ca

Mỗi số chẵn dương nhỏ nhất là 2. Nếu chia được, hai phần đều ít nhất là 2, nên tổng phải ít nhất là 4.

### Chiều cần: chia được thì điều kiện đúng

Nếu `w = a + b` với `a, b` chẵn dương:

- `w` chẵn vì là tổng hai số chẵn.
- `a >= 2` và `b >= 2`, nên `w >= 4`, tức `w > 2`.

Vậy mọi trường hợp hợp lệ đều thỏa mãn:

```text
w chẵn VÀ w > 2
```

### Chiều đủ: điều kiện đúng thì dựng được cách chia

Giả sử `w` chẵn và `w > 2`. Chọn:

```text
a = 2
b = w - 2
```

Khi đó:

- `a` chẵn dương.
- `b` chẵn vì lấy số chẵn trừ 2.
- Vì `w` chẵn và lớn hơn 2 nên `w >= 4`, dẫn đến `b >= 2`.
- `a + b = 2 + (w - 2) = w`.

Đây là một cách chia hợp lệ cho **mọi** `w` thỏa điều kiện, không chỉ vài ví dụ.

Kết hợp hai chiều:

```text
Chia được ⇔ (w % 2 == 0) and (w > 2)
```

Tương đương, có thể viết `w >= 4` thay cho `w > 2`, nhưng vẫn phải giữ điều kiện chẵn.

## 5. Cài đặt lời giải

### C++17

```cpp
#include <iostream>
using namespace std;

int main() {
    long long w;
    cin >> w;

    bool possible = (w % 2 == 0) && (w > 2);
    cout << (possible ? "YES" : "NO") << '\n';
    return 0;
}
```

### Python 3

```python
w = int(input())
possible = (w % 2 == 0) and (w > 2)
print("YES" if possible else "NO")
```

Cả hai chương trình đều:

- Đọc đúng một số.
- Kiểm tra hai điều kiện bằng phép **và**, không phải phép hoặc.
- Chỉ in câu trả lời, không thêm lời nhắc nhập hay phần giải thích.

Với mô hình số nguyên có kích thước giới hạn của bài thi, thời gian xử lý là `O(1)` và bộ nhớ phụ là `O(1)`. Không cần duyệt tất cả cách chia trong chương trình dùng để giải bài.

## 6. Kiểm thử điều kiện bằng một lời giải vét cạn độc lập

Lời giải cuối không cần vòng lặp, nhưng một bộ kiểm tra cục bộ có thể thử mọi cách tách trên các đầu vào nhỏ.

Với một giá trị `w`, thử `a` từ 1 đến `w - 1`, đặt `b = w - a`. Miền lặp này bảo đảm cả hai phần dương. Chỉ cần kiểm tra thêm tính chẵn của chúng.

Đừng viết hàm đối chiếu bằng chính điều kiện `w > 2 and w % 2 == 0`: hai phiên bản có thể cùng sai một cách. Vét cạn trực tiếp định nghĩa bài toán tạo ra cách kiểm tra độc lập hơn.

### Mã kiểm tra cục bộ

Đoạn dưới là chương trình kiểm thử riêng, **không phải định dạng lời giải để nộp**.

```python
def can_split_bruteforce(w):
    for a in range(1, w):
        b = w - a
        if a % 2 == 0 and b % 2 == 0:
            return True
    return False


def even_only(w):
    return w % 2 == 0


def corrected(w):
    return w % 2 == 0 and w > 2


# Ba ca độc lập trong lượt luyện.
for w, expected in [(2, False), (4, True), (7, False)]:
    assert can_split_bruteforce(w) == expected
    assert corrected(w) == expected

# Duyệt tăng dần để lấy phản ví dụ nhỏ nhất trong miền kiểm tra.
first_bad = None
for w in range(1, 101):
    if even_only(w) != can_split_bruteforce(w):
        first_bad = w
        break

assert first_bad == 2
print("Phan vi du dau tien:", first_bad)

# So điều kiện đã sửa với vét cạn trên cùng miền nhỏ.
for w in range(1, 101):
    assert corrected(w) == can_split_bruteforce(w), w

print("Dieu kien da sua khop vet can tren 1..100.")
```

Đầu ra **dự kiến khi tự chạy**:

```text
Phan vi du dau tien: 2
Dieu kien da sua khop vet can tren 1..100.
```

Miền `1..100` ở đây là miền kiểm thử cục bộ được chọn để đối chiếu. Việc khớp trên một miền hữu hạn không thay cho chứng minh ở phần 4.

Với một `w`, hàm vét cạn tốn tối đa `O(w)` thời gian và `O(1)` bộ nhớ phụ. Nếu thử mọi `w` từ 1 đến `M`, tổng số lần xét bị chặn bởi `O(M²)`. Chi phí này phù hợp cho bộ kiểm tra nhỏ, không phải lý do để bỏ lời giải trực tiếp.

## 7. Những lỗi gần giống cần phân biệt

| Điều kiện hoặc cách nghĩ | Ca bác bỏ | Vì sao sai |
|---|---|---|
| Chỉ cần `w` chẵn | `w = 2` | Không đủ khối lượng cho hai phần chẵn dương |
| `w >= 4` là đủ | `w = 5` | Tổng lẻ không thể bằng tổng hai số chẵn |
| `w % 2 == 0 or w > 2` | `w = 3` | Phép “hoặc” chấp nhận số lẻ lớn hơn 2 |
| Hai nửa bằng nhau phải chẵn, nên `w % 4 == 0` | `w = 6` | Không bắt buộc chia đều; `2 + 4` hợp lệ |
| Cho phép một phần bằng 0 | `w = 2` | `0 + 2` vi phạm yêu cầu hai phần dương |

Cần phân biệt hai kiểu sai:

- **Chấp nhận nhầm:** in `YES` dù không có cách chia, như điều kiện chỉ kiểm tra chẵn tại 2.
- **Từ chối nhầm:** in `NO` dù có cách chia, như điều kiện chia hết cho 4 tại 6.

Bộ kiểm tra nên có cả hai hướng, thay vì chỉ tìm những ca mà chương trình trả lời `YES` quá dễ.

## 8. Bộ ca biên và cách ghi nhận kết quả

Dùng bảng sau để kiểm tra từng lần chạy của lời giải:

| `w` | Đầu ra mong đợi | Vai trò |
|---|---|---|
| 1 | `NO` | Giá trị dương nhỏ nhất |
| 2 | `NO` | Phản ví dụ nhỏ nhất của điều kiện chỉ xét chẵn |
| 3 | `NO` | Số lẻ ngay trước ngưỡng khả thi |
| 4 | `YES` | Giá trị nhỏ nhất chia được |
| 5 | `NO` | Lớn hơn ngưỡng nhưng vẫn lẻ |
| 6 | `YES` | Cách chia không bằng nhau |
| 7 | `NO` | Ca lẻ trong dữ liệu luyện đã cho |
| 8 | `YES` | Một giá trị chẵn sau ngưỡng |

Nếu chương trình sai, quy trình sửa lỗi nên là:

1. Lưu nguyên đầu vào đầu tiên làm kết quả khác đáp án đúng.
2. Viết rõ kết quả mong đợi và kết quả chương trình thực sự in.
3. Tìm điều kiện của đề đã bị bỏ sót; ở đây là **hai phần đều dương**.
4. Sửa điều kiện và chạy lại ca lỗi cùng các ca đã đúng.
5. Giữ ca 2 trong bộ kiểm tra để tránh lặp lại lỗi khi chỉnh mã.

Một ghi chép ngắn cho lượt luyện có thể gồm:

| Mục | Nội dung cần lưu |
|---|---|
| Mã bài | Codeforces 4A |
| Lỗi giả thuyết ban đầu | Chỉ kiểm tra tổng chẵn |
| Ca làm lộ lỗi | `w = 2` |
| Kết quả đúng / kết quả của điều kiện sai | `NO` / `YES` |
| Nguyên nhân | Bỏ sót điều kiện dương của cả hai phần |
| Quyết định sửa | Dùng `w % 2 == 0 and w > 2` |
| Kiểm tra thực tế | Ghi phiên bản C++/Python, lệnh chạy và kết quả khi đã chạy |

Kết quả dự kiến trong tài liệu không phải nhật ký thực thi hay kết quả chấm từ hệ thống. Lượt luyện này không yêu cầu nộp bài trực tuyến. Nếu sau này có lần nộp thực tế, đọc lại định dạng, giới hạn và môi trường của đề, rồi ghi riêng kết quả chấm nhận được.

## Chốt kiến thức

**Phản ví dụ nhỏ nhất là `w = 2`.** Tổng chẵn mới chỉ là điều kiện cần. Hai phần chẵn dương phải có tổng ít nhất bằng 4, nên điều kiện đúng là:

```text
w chẵn và w > 2
```

Bài học có thể áp dụng rộng hơn: khi một điều kiện có vẻ hiển nhiên, hãy thử giá trị nhỏ nhất được phép và hỏi xem điều kiện đó đã bao quát **tất cả** ràng buộc hay mới chỉ một phần.

