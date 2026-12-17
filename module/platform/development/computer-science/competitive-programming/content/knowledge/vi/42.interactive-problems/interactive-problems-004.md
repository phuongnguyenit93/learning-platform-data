# Flush đúng thời điểm và xử lý phản hồi kết thúc

## Mục tiêu

Trong bài tương tác, chương trình không nhận toàn bộ đầu vào ngay từ đầu. Nó gửi truy vấn, nhận phản hồi từ bộ chấm rồi mới quyết định bước tiếp theo. Một thuật toán đúng vẫn có thể thất bại nếu truy vấn còn nằm trong bộ đệm, hoặc nếu chương trình tiếp tục hỏi sau khi bộ chấm đã kết thúc phiên.

Bài này tập trung vào hai kỹ năng:

- Đưa **một thông điệp hoàn chỉnh** ra ngoài trước khi chờ phản hồi của thông điệp đó.
- Nhận biết lúc nào phải dừng một câu hỏi, một bộ dữ liệu hoặc toàn bộ chương trình.

Ta dùng C++17 cho lời giải minh họa. Những quy tắc về thứ tự trao đổi cũng áp dụng cho ngôn ngữ khác.

## 1. Vì sao xuống dòng chưa chắc đã gửi được truy vấn?

Có thể hình dung đường đi của một truy vấn như sau:

```text
Thuật toán
    ↓ ghi ra stdout
Bộ đệm của thư viện xuất
    ↓ flush
Kênh liên lạc với bộ chấm
    ↓ bộ chấm đọc và phân tích
Phản hồi trở lại stdin của chương trình
```

Khi gọi `cout << "? 7\n";`, ta đã yêu cầu thư viện xuất chuỗi ký tự. Điều đó không bảo đảm những ký tự này đã rời bộ đệm để bộ chấm đọc được. `flush` yêu cầu đẩy phần dữ liệu đang đệm xuống kênh xuất bên dưới. Nó **không** bảo đảm bộ chấm đã xử lý thông điệp hoặc đã gửi phản hồi.

Giả sử giao thức yêu cầu mỗi truy vấn nằm trên một dòng:

```cpp
cout << "? " << mid << '\n';
cin >> response;
```

Nếu không có cơ chế flush phù hợp, có thể xuất hiện tình huống:

```text
Chương trình đợi phản hồi.
Bộ chấm đợi một dòng truy vấn.
Dòng truy vấn vẫn đang ở trong bộ đệm của chương trình.
```

Hai phía cùng chờ nhau. Tùy hệ thống, kết quả có thể là vượt giới hạn chờ tương tác, vượt thời gian hoặc một thông báo lỗi giao thức. Không nên suy luận nguyên nhân chỉ từ tên verdict.

### Dấu xuống dòng và flush làm hai việc khác nhau

| Cách xuất trong C++ | Thêm ký tự xuống dòng? | Yêu cầu flush? |
|---|---:|---:|
| `cout << '\n';` | Có | Không tự bảo đảm |
| `cout << flush;` | Không | Có |
| `cout << endl;` | Có | Có |
| `cout << '\n' << flush;` | Có | Có |

Nếu bộ chấm đọc theo dòng, flush một chuỗi chưa có ký tự xuống dòng vẫn có thể không giúp nó hoàn tất lần đọc. Ngược lại, có xuống dòng nhưng thiếu flush cũng có thể khiến hai bên bị kẹt.

**Quy tắc thực hành:** hoàn thiện đúng định dạng thông điệp, thêm dấu kết thúc mà đề yêu cầu, rồi flush trước khi chờ bộ chấm.

## 2. Đặt flush ở ranh giới thông điệp

Với một truy vấn gồm nhiều thành phần, hãy gửi đủ các thành phần trước:

```cpp
cout << "? " << left << ' ' << right << '\n' << flush;
// Chỉ sau đó mới đọc phản hồi.
```

Không cần flush sau từng ký tự hoặc từng số:

```cpp
// Thừa thao tác; không làm giao thức đúng hơn.
cout << "? " << flush;
cout << left << flush;
cout << ' ' << right << '\n' << flush;
```

Nếu dòng còn dang dở, bộ chấm đọc theo dòng vẫn phải chờ. Nhiều lần flush còn tạo thêm chi phí xuất dữ liệu. Với giao thức hỏi một lần rồi đọc một lần, thường chỉ cần một lần flush cho mỗi truy vấn hoàn chỉnh.

Cũng phải flush đáp án cuối nếu phía bên kia cần đọc nó, đặc biệt khi chương trình còn chờ verdict sau đó:

```cpp
cout << "! " << answer << '\n' << flush;
```

Không dựa vào việc chương trình sẽ tự đẩy bộ đệm lúc thoát. Nếu chương trình đang chờ verdict, nó chưa thoát; bộ chấm có thể vẫn đang chờ đáp án chưa được gửi.

### Không tự gom nhiều truy vấn thành một lô

Chỉ gửi nhiều truy vấn trước khi đọc nếu giao thức cho phép. Với giao thức tuần tự, cách sau có thể sai ngay cả khi mỗi dòng đều được flush:

```text
Gửi truy vấn 1.
Gửi truy vấn 2 trước khi đọc phản hồi 1.
Gửi truy vấn 3 trước khi đọc phản hồi 2.
```

Flush giải quyết việc đẩy dữ liệu ra kênh, không cấp quyền thay đổi thứ tự trao đổi hay vượt số truy vấn tối đa.

## 3. C++: đừng phụ thuộc vào flush ngầm

Trong cấu hình thông thường, `cin` được gắn với `cout`; một thao tác đọc từ `cin` có thể làm `cout` được flush trước. Tuy nhiên, mã thi đấu thường có:

```cpp
ios::sync_with_stdio(false);
cin.tie(nullptr);
```

Hai dòng này có ý nghĩa khác nhau:

- `sync_with_stdio(false)` bỏ cơ chế đồng bộ giữa luồng C++ và luồng C tương ứng.
- `cin.tie(nullptr)` bỏ việc tự flush luồng xuất được gắn với `cin` trước thao tác đọc.

Sau khi bỏ liên kết, không còn nên trông chờ `cin >> response` tự đẩy truy vấn từ `cout` ra ngoài. Hãy flush tường minh tại chỗ gửi truy vấn. Kể cả khi giữ cấu hình mặc định, flush tường minh vẫn khiến yêu cầu giao thức dễ nhìn và dễ kiểm tra hơn.

Hai cách phổ biến đều đúng khi đề yêu cầu dòng kết thúc bằng xuống dòng:

```cpp
cout << "? " << mid << endl;
```

hoặc:

```cpp
cout << "? " << mid << '\n' << flush;
```

Không cần dùng cả `endl` và `flush` liên tiếp vì `endl` đã flush. Nếu dùng `printf`, hãy dùng cơ chế tương ứng như `fflush(stdout)` sau thông điệp hoàn chỉnh. Không trộn lẫn các họ hàm nhập/xuất sau khi đã bỏ đồng bộ rồi giả định thứ tự sẽ vẫn như mong muốn.

Với Python, có thể viết:

```python
print("?", mid, flush=True)
```

Nếu dùng `sys.stdout.write`, cần xuất đủ dấu xuống dòng và gọi `sys.stdout.flush()` tại cùng ranh giới thông điệp.

## 4. Lập bản đồ các loại kết thúc từ đề bài

Không có một quy ước kết thúc chung cho mọi bài tương tác. Cần đọc giao thức để trả lời các câu hỏi sau trước khi viết thuật toán:

1. Bộ chấm gửi những phản hồi hợp lệ nào cho một truy vấn?
2. Có mã lỗi hoặc mã yêu cầu dừng ngay không?
3. Có phản hồi báo đã tìm thấy đáp án không? Nhận nó rồi có phải gửi đáp án cuối nữa không?
4. Sau khi gửi đáp án cuối, có phải đọc xác nhận không?
5. Nếu có nhiều bộ dữ liệu, điều kiện chuyển sang bộ tiếp theo là gì?
6. Lỗi ở một bộ dữ liệu làm dừng bộ đó hay dừng toàn bộ chương trình?

Một số đề dùng `-1` làm tín hiệu lỗi nghiêm trọng, nhưng không được biến điều này thành quy tắc chung. Trong đề khác, `-1` có thể là dữ liệu hợp lệ. Chỉ coi một token là tín hiệu kết thúc khi giao thức quy định như vậy.

### Phân biệt bốn tình huống

| Tình huống | Hành động cần xác định từ giao thức |
|---|---|
| Nhận phản hồi bình thường | Cập nhật trạng thái thuật toán rồi tiếp tục |
| Nhận tín hiệu lỗi/dừng phiên | Ngừng xuất truy vấn và thoát theo yêu cầu |
| Gửi đáp án cuối | Flush; chỉ đọc tiếp nếu giao thức yêu cầu |
| Đọc thất bại hoặc EOF | Không dùng giá trị phản hồi; dừng thay vì lặp lại vô hạn |

EOF nghĩa là không còn dữ liệu để đọc từ kênh đó. Nó không phải đáp án âm, số không hay một phản hồi thuật toán. Khi không đọc được token bắt buộc, chương trình không còn đủ thông tin để tiếp tục phiên an toàn.

Không dùng `cin.clear()` rồi hỏi lại như cách “khôi phục” thông thường. Xóa cờ lỗi không khiến bộ chấm đã đóng kênh quay lại, và việc xuất thêm có thể tiếp tục vi phạm giao thức.

## 5. Mô hình trạng thái giúp không hỏi sau khi kết thúc

Với giao thức hỏi–đáp tuần tự và có xác nhận cuối, luồng điều khiển có thể là:

```text
SẴN SÀNG HỎI
    │ gửi đúng một truy vấn, flush
    ▼
ĐỢI PHẢN HỒI
    ├─ phản hồi hợp lệ → cập nhật thuật toán
    │                         ├─ còn cần hỏi → SẴN SÀNG HỎI
    │                         └─ đã xác định đáp án → GỬI ĐÁP ÁN
    └─ lỗi / EOF / token lạ → DỪNG

GỬI ĐÁP ÁN
    │ xuất đáp án, flush
    ▼
ĐỢI XÁC NHẬN CUỐI
    ├─ được chấp nhận → kết thúc bộ dữ liệu hoặc kết thúc chương trình
    └─ lỗi / EOF / token lạ → DỪNG
```

“Token lạ” có nghĩa là token không thuộc tập phản hồi được cho phép **ở trạng thái hiện tại**. Một từ có thể hợp lệ ở bước xác nhận cuối nhưng không hợp lệ ở bước trả lời truy vấn.

Nếu đề không có xác nhận cuối, bỏ hẳn trạng thái “đợi xác nhận cuối”. Đọc một token không tồn tại sẽ khiến chương trình bị treo sau khi đã đưa ra đáp án đúng.

Nếu có nhiều bộ dữ liệu, phân biệt:

- **Kết thúc bình thường một bộ:** chuyển sang bộ tiếp theo đúng định dạng đề mô tả.
- **Lỗi kết thúc toàn phiên:** thoát toàn chương trình, không chỉ thoát vòng lặp tìm đáp án.

Lỗi thường gặp là dùng `break` trong vòng tìm kiếm, sau đó vẫn chạy đoạn in đáp án hoặc vẫn xử lý bộ dữ liệu tiếp theo. Hãy truyền trạng thái dừng về tận `main`, thay vì chỉ phá một vòng lặp ở bên trong.

## 6. Ví dụ tự chứa: tìm một số ẩn

Đây là **giao thức minh họa**, không phải quy ước mặc định của hệ thống chấm nào.

### Đề bài và giới hạn

Bộ chấm giữ một số nguyên cố định `x` trong đoạn `[1, n]`. Chỉ có **một bộ dữ liệu**.

- Dòng đầu bộ chấm gửi hai số nguyên `n K`.
- `1 ≤ n ≤ 10^18`.
- `0 ≤ K ≤ 60` và `K ≥ ⌈log₂ n⌉`. Với `n = 1`, số truy vấn cần thiết là `0`.
- Chương trình được gửi tối đa `K` truy vấn.

Một truy vấn có dạng:

```text
? m
```

với `1 ≤ m ≤ n`. Bộ chấm trả đúng một token:

- `LE` nếu `x ≤ m`.
- `GT` nếu `x > m`.
- `ERROR` nếu có lỗi giao thức; nhận token này phải kết thúc toàn chương trình ngay.

Khi đã xác định được `x`, chương trình gửi:

```text
! x
```

Sau đáp án cuối, chương trình **phải đọc đúng một token xác nhận**. Bộ chấm trả `ACCEPTED` nếu đáp án được chấp nhận, hoặc `ERROR` nếu có lỗi. Sau đó phiên kết thúc. Không có dữ liệu tiếp theo.

Mỗi thông điệp chương trình gửi phải kết thúc bằng xuống dòng và được flush. Mọi lần đọc bắt buộc bị thất bại, kể cả EOF, đều dẫn tới kết thúc chương trình mà không xuất thêm.

### Thuật toán

Duy trì đoạn `[lo, hi]` luôn chứa `x`. Khi `lo < hi`, đặt:

```text
mid = lo + (hi - lo) / 2
```

- Nhận `LE`: đặt `hi = mid`.
- Nhận `GT`: đặt `lo = mid + 1`.

Mỗi phản hồi hợp lệ giữ lại phần đoạn chứa `x`, và độ dài đoạn giảm ít nhất gần một nửa. Sau không quá `⌈log₂ n⌉` truy vấn, `lo = hi = x`.

Điểm quan trọng của bài này không chỉ là tìm kiếm nhị phân. Hàm gửi truy vấn phải bảo đảm: kiểm tra ngân sách trước khi xuất, flush, đọc thành công, phân loại token, rồi mới cho thuật toán dùng phản hồi.

### Cài đặt C++17

```cpp
#include <iostream>
#include <optional>
#include <string>

using namespace std;

// true  : phản hồi LE
// false : phản hồi GT
// nullopt: phải dừng toàn bộ phiên
optional<bool> ask(long long mid, int& used, int limit) {
    if (used >= limit) {
        return nullopt;  // Không xuất một truy vấn vượt ngân sách.
    }

    ++used;
    cout << "? " << mid << '\n' << flush;
    if (!cout) {
        return nullopt;
    }

    string response;
    if (!(cin >> response)) {
        return nullopt;  // EOF hoặc lỗi đọc.
    }

    if (response == "LE") return true;
    if (response == "GT") return false;

    // Bao gồm ERROR và mọi token không đúng giao thức.
    return nullopt;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    long long n;
    int limit;
    if (!(cin >> n >> limit)) return 0;
    if (n < 1 || n > 1000000000000000000LL ||
        limit < 0 || limit > 60) {
        return 0;
    }

    long long lo = 1, hi = n;
    int used = 0;

    while (lo < hi) {
        long long mid = lo + (hi - lo) / 2;
        optional<bool> result = ask(mid, used, limit);

        if (!result.has_value()) return 0;

        // Phải lấy giá trị bên trong, không nhầm với has_value().
        if (*result) {
            hi = mid;
        } else {
            lo = mid + 1;
        }
    }

    cout << "! " << lo << '\n' << flush;
    if (!cout) return 0;

    // Chỉ đọc vì giao thức minh họa yêu cầu xác nhận cuối.
    string verdict;
    if (!(cin >> verdict)) return 0;
    if (verdict != "ACCEPTED") return 0;

    // Không hỏi thêm, không in thông báo thành công ra stdout.
    return 0;
}
```

Trong `optional<bool>`, có hai câu hỏi khác nhau:

- `result.has_value()` kiểm tra có nhận được phản hồi hợp lệ không.
- `*result` là giá trị `true` cho `LE`, `false` cho `GT`.

Nếu viết `if (result)` để chọn nửa đoạn, cả `LE` lẫn `GT` đều được xem là “có giá trị”, làm thuật toán sai. Đó là lý do mã kiểm tra sự tồn tại rồi mới đọc giá trị bên trong.

Ở mọi nhánh lỗi, `return 0` đưa chương trình ra khỏi toàn phiên. Đoạn in đáp án cuối không được chạy nếu vừa nhận `ERROR` hoặc gặp EOF trong lúc hỏi.

Với `n ≤ 10^18`, cách tính trung điểm trên không tràn `long long`. Thuật toán dùng `O(log n)` truy vấn, `O(log n)` bước xử lý ngoài thời gian chờ bộ chấm và `O(1)` bộ nhớ.

### Theo dõi một phiên

Giả sử bộ chấm giữ `x = 10` và gửi `n = 13`, `K = 4`:

| Bước | Chương trình gửi | Bộ chấm trả | Đoạn còn lại |
|---|---|---|---|
| Khởi tạo | Chưa gửi gì | `13 4` | `[1, 13]` |
| 1 | `? 7` | `GT` | `[8, 13]` |
| 2 | `? 10` | `LE` | `[8, 10]` |
| 3 | `? 9` | `GT` | `[10, 10]` |
| Kết thúc | `! 10` | `ACCEPTED` | Kết thúc chương trình |

Mỗi dòng ở cột “chương trình gửi” đều phải được flush trước khi đọc ô tương ứng ở cột “bộ chấm trả”. Không ghi các lời giải thích trong bảng ra `stdout`.

## 7. Những lỗi kết thúc dễ bị bỏ sót

### Đọc thất bại nhưng vẫn dùng biến

```cpp
int response;
cin >> response;
// Sai: dùng response mà chưa kiểm tra lần đọc có thành công không.
```

Hãy kiểm tra ngay tại lần đọc:

```cpp
int response;
if (!(cin >> response)) return 0;
```

Nếu lần đọc thất bại, đừng suy diễn rằng `response` là một câu trả lời bình thường. Không dùng lại phản hồi từ truy vấn trước.

### Chỉ `break` khi gặp mã dừng

```cpp
while (need_query) {
    // ...
    if (response == "ERROR") break;
}
cout << "! " << answer << endl;  // Vẫn có thể chạy sau ERROR.
```

Cách này sai với giao thức yêu cầu dừng toàn phiên. Dùng `return`, hoặc truyền một kết quả “phải dừng” về người gọi để người gọi kết thúc trước khi in gì thêm.

### Tự đọc xác nhận khi đề không yêu cầu

```cpp
cout << "! " << answer << endl;
cin >> verdict;  // Có thể đợi mãi nếu đề không gửi verdict.
```

Không thêm lần đọc “cho chắc”. Ngược lại, nếu đề bắt buộc đọc verdict hoặc cần nó để biết có được chuyển sang bộ tiếp theo hay không, cũng không được bỏ qua bước đọc đó. Mã ví dụ ở trên chỉ đúng với giao thức đã nêu, gồm cả xác nhận cuối.

### Gửi lời nhắn kết thúc ra stdout

Không in `Done`, `Found answer`, lời nhắc nhập hay thông tin gỡ lỗi vào kênh giao thức. Sau một tín hiệu dừng, cũng không in thêm lời xin lỗi hoặc báo lỗi ra `stdout`.

Nếu cần nhật ký khi tự kiểm thử, dùng `cerr` hoặc kênh nhật ký riêng. Nhật ký không được làm thay đổi định dạng `stdout`, không nên quá lớn và nên tắt khi nộp bài.

## 8. Tự kiểm thử đúng phần flush và dừng phiên

Một tệp đầu vào chuẩn bị sẵn có thể giúp kiểm tra các nhánh thuật toán, nhưng **không chứng minh được flush đúng**. Nếu mọi phản hồi đã có sẵn từ đầu, chương trình có thể đọc chúng dù truy vấn chưa thực sự đến được một bộ chấm đang chờ.

Để kiểm tra hành vi tương tác, cần một trình mô phỏng bộ chấm nối hai chiều:

```text
stdout lời giải → stdin trình mô phỏng
stdout trình mô phỏng → stdin lời giải
```

Trình mô phỏng phải chờ một thông điệp hoàn chỉnh trước khi gửi phản hồi tương ứng. Nó cũng cần flush phản hồi của chính mình; nếu không, phía gây kẹt có thể là trình mô phỏng chứ không phải lời giải.

Các kiểm tra hữu ích cho giao thức minh họa:

| Ca kiểm tra | Điều cần quan sát |
|---|---|
| `n = 1`, `K = 0` | Không có truy vấn; gửi ngay `! 1`, rồi đọc xác nhận |
| `x = 1` và `x = n` | Không vượt miền, thuật toán vẫn hội tụ |
| `n` không là lũy thừa của hai | Không lệch biên khi chia đoạn |
| Đúng giới hạn truy vấn | Không xuất truy vấn thứ `K + 1` |
| Bộ chấm gửi `ERROR` tại một truy vấn | Thoát ngay, không gửi đáp án cuối |
| Bộ chấm đóng kênh trước phản hồi | Không lặp đọc vô hạn, không dùng phản hồi cũ |
| Phản hồi sai định dạng | Không coi là `LE` hoặc `GT` mặc định |
| Đáp án cuối được xác nhận | Không hỏi, không đọc và không xuất thêm sau đó |

Ca cố tình cung cấp ngân sách không đủ nằm ngoài bảo đảm của đề minh họa, nhưng vẫn hữu ích để kiểm tra nhánh bảo vệ không phát sinh truy vấn vượt hạn mức.

Nhật ký của trình mô phỏng nên ghi được thông điệp cuối cùng mỗi phía đã gửi, số truy vấn đã nhận và trạng thái đang chờ. Những thông tin này giúp phân biệt:

- Chưa nhận được truy vấn: kiểm tra flush, dấu xuống dòng và kênh nối.
- Nhận truy vấn nhưng từ chối: kiểm tra định dạng, phạm vi và ngân sách.
- Đã nhận đáp án nhưng chương trình vẫn chờ: kiểm tra quy định xác nhận cuối.
- Bộ chấm đã gửi tín hiệu dừng nhưng còn truy vấn mới: kiểm tra luồng thoát và vòng lặp nhiều bộ dữ liệu.

## 9. Bài tập tự kiểm tra

### Câu hỏi

1. Sau `cin.tie(nullptr)`, chỉ thêm `\n` vào cuối truy vấn có đủ để bảo đảm gửi truy vấn trước khi đọc không?
2. Vì sao flush chuỗi `"? 5"` vẫn có thể khiến bộ chấm chờ, nếu nó đọc mỗi truy vấn bằng một dòng?
3. Trong ví dụ số ẩn, nhận `ERROR` khi gọi `ask` thì có nên gửi đáp án tốt nhất đang biết không?
4. Nếu một đề khác yêu cầu in đáp án rồi thoát, có nên giữ phần đọc `verdict` của mã minh họa không?
5. Với `n = 1`, chương trình phải gửi mấy truy vấn?
6. Một lần đọc phản hồi thất bại có được xem như phản hồi `GT` để thuật toán tiếp tục không?

### Tự đối chiếu

1. Không. Dấu xuống dòng không thay thế yêu cầu flush; cần flush tường minh tại ranh giới truy vấn.
2. Vì thiếu ký tự kết thúc dòng. Đẩy dữ liệu ra ngoài không đồng nghĩa thông điệp đã hoàn chỉnh theo giao thức.
3. Không. Giao thức minh họa yêu cầu kết thúc toàn chương trình ngay, không xuất thêm.
4. Không. Phải bỏ phần đọc không được giao thức yêu cầu.
5. Không gửi truy vấn nào; đáp án đã là `1`.
6. Không. Đọc thất bại là tình trạng kênh nhập, không phải thông tin về số ẩn.

## 10. Checklist trước khi nộp

- [ ] Biết chính xác định dạng và dấu kết thúc của từng thông điệp.
- [ ] Mỗi truy vấn hoàn chỉnh được flush trước khi chờ phản hồi.
- [ ] Đáp án cuối cũng được flush.
- [ ] Mọi lần đọc bắt buộc đều được kiểm tra thành công hay thất bại.
- [ ] Token lỗi được nhận diện theo đúng đề, không theo thói quen từ bài khác.
- [ ] Lỗi toàn phiên thoát đến tận `main`, không chỉ thoát một vòng lặp.
- [ ] Chỉ đọc xác nhận cuối nếu giao thức yêu cầu.
- [ ] Không xuất nội dung gỡ lỗi ra `stdout`, không xuất thêm sau khi phiên kết thúc.
- [ ] Đã kiểm thử cả kết thúc bình thường lẫn lỗi, EOF và giới hạn truy vấn.

**Điểm cần nhớ:** flush đúng thời điểm giữ cho hai phía có thể tiến bước; xử lý kết thúc đúng giữ cho chương trình không phá giao thức sau khi công việc đã dừng. Cả hai là một phần của tính đúng đắn, không chỉ là tối ưu nhập/xuất.
