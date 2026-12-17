# Nhận diện truy vấn không hợp lệ và điều kiện dừng bắt buộc

Trong bài tương tác, chương trình không chỉ phải suy ra đáp án. Mỗi dòng gửi đi còn phải tuân theo một giao thức: hỏi điều gì, ở thời điểm nào, tối đa bao nhiêu lần và nhận phản hồi theo thứ tự nào. Một ý tưởng đúng vẫn có thể bị loại nếu hỏi một chỉ số ngoài miền hoặc tiếp tục in sau khi bộ tương tác đã báo lỗi.

Bài này tập trung vào ranh giới giữa **được phép tiếp tục** và **phải kết thúc**. Mục tiêu là biến những quy định trong đề thành các kiểm tra cụ thể trong mã nguồn, không để thuật toán vô tình điều khiển sai phiên tương tác.

## 1. Hai phía của một lần hỏi đáp

Một lượt tương tác thường có dạng:

1. Chương trình tạo một truy vấn.
2. Chương trình in truy vấn đúng định dạng và đẩy dữ liệu ra ngoài bằng `flush`.
3. Bộ tương tác kiểm tra truy vấn, rồi gửi phản hồi.
4. Chương trình đọc phản hồi và quyết định bước tiếp theo.

Bộ tương tác, hay *interactor*, là chương trình đối thoại với lời giải. Nó có thể phát hiện lỗi giao thức trước khi thuật toán đi đến đáp án cuối cùng.

Cần phân biệt ba sự kiện:

- **Nhận được một phản hồi hợp lệ:** tiếp tục theo ý nghĩa của phản hồi đó.
- **Nhận được tín hiệu lỗi hoặc kết thúc được đề quy định:** thực hiện đúng hành động dừng hoặc chuyển trạng thái tương ứng.
- **Không đọc được phản hồi:** không được lấy giá trị cũ hay một giá trị mặc định để tiếp tục tính toán.

Không phải bài nào cũng dùng cùng ký hiệu. `-1`, `ERROR`, `0` hoặc một chuỗi khác chỉ là tín hiệu dừng nếu đề nói như vậy. Một bài cho phép kết quả tổng âm có thể dùng `-1` như dữ liệu bình thường.

> Viết lại hợp đồng giao thức trước khi cài đặt. Không bê nguyên quy ước lỗi của bài cũ sang bài mới.

## 2. Những loại truy vấn không hợp lệ

### 2.1. Sai cú pháp

Ví dụ, đề yêu cầu:

```text
? l r
```

nhưng chương trình lại in:

```text
query l=2 r=7
```

Dù ý định hỏi đúng đoạn, bộ tương tác không có nghĩa vụ hiểu cách trình bày này. Các lỗi thường gặp gồm thiếu ký hiệu đầu dòng, thừa dữ liệu, sai số đối số hoặc in thông báo gỡ lỗi vào `stdout`.

Dòng `cout << "mid = " << mid;` có thể vô hại trong bài thông thường nhưng phá vỡ giao thức tương tác.

### 2.2. Sai miền giá trị

Nếu truy vấn yêu cầu `1 ≤ l ≤ r ≤ n`, cần kiểm tra cả ba điều kiện:

- Chỉ số nằm trong đoạn `[1, n]`.
- Đầu trái không vượt đầu phải.
- Đối số có kiểu và giá trị mà giao thức cho phép.

Truy vấn `? 0 5` là sai khi đề dùng chỉ số bắt đầu từ 1. Truy vấn `? 8 3` vẫn sai dù cả hai đầu đều nằm trong mảng.

Đừng đồng nhất các miền sau:

- Miền của chỉ số hoặc giá trị **được phép hỏi**.
- Miền ứng viên **thuật toán còn đang xét**.

Một giá trị có thể thuộc miền truy vấn hợp lệ nhưng không còn đem lại thông tin. Ngược lại, một giá trị tính được từ công thức có thể ra ngoài miền hợp lệ do lỗi biên.

### 2.3. Vi phạm quan hệ giữa các đối số

Miền riêng của từng đối số chưa đủ. Một số giao thức còn yêu cầu:

- Hai chỉ số phải khác nhau.
- Các phần tử trong tập truy vấn không được lặp.
- Tổng kích thước các tập không vượt một giới hạn.
- Đỉnh truy vấn phải chưa bị loại ở bước trước.
- Một thao tác chỉ được dùng sau khi thao tác chuẩn bị đã thành công.

Vì vậy, hàm gửi truy vấn nên kiểm tra cả ràng buộc quan hệ, thay vì chỉ kiểm tra từng số.

### 2.4. Vượt ngân sách

Nếu tối đa `Q` truy vấn, truy vấn thứ `Q + 1` là không hợp lệ, kể cả khi nó hỏi một giá trị trong miền.

Cần xác định từ đề:

- Ngân sách tính cho mỗi ca hay toàn bộ phiên?
- Các loại truy vấn có dùng chung ngân sách không?
- Truy vấn có trọng số hay tất cả đều tính một lần?
- Dòng đáp án cuối có được tính là truy vấn không?
- Truy vấn lặp có bị tính thêm hoặc bị cấm không?

Không tự cho rằng hỏi trùng là miễn phí. Không đặt lại bộ đếm ở một thời điểm mà đề chưa cho phép.

Kiểm tra ngân sách **trước khi in**, không phải sau khi đã gửi quá giới hạn.

### 2.5. Sai thứ tự hoặc sai trạng thái

Những dòng có cú pháp đúng vẫn có thể sai nếu gửi không đúng lúc:

- Gửi thêm câu hỏi khi còn chưa đọc phản hồi cho câu trước.
- Gửi truy vấn sau khi đã nộp đáp án cuối.
- Gửi hai đáp án cuối cho cùng một ca.
- Tiếp tục hỏi sau khi nhận tín hiệu lỗi nghiêm trọng.
- Đọc thêm một lời xác nhận mà giao thức không hề hứa sẽ gửi.

Một số bài cho phép gửi nhiều truy vấn theo lô; nhiều bài khác không cho phép. Chỉ dùng kiểu gửi theo lô khi đề quy định rõ.

## 3. Khi nào bắt buộc phải dừng?

| Tình huống | Cách xử lý |
|---|---|
| Nhận mã lỗi được quy định là kết thúc phiên | Dừng toàn bộ phiên theo yêu cầu, không gửi thêm truy vấn hoặc đáp án |
| Không đọc được dữ liệu do EOF hoặc lỗi nhập | Kết thúc an toàn; không dùng biến phản hồi chưa hợp lệ |
| Thuật toán sắp tạo truy vấn ngoài miền | Chặn trước khi in; xem đây là lỗi cài đặt hoặc lỗi bất biến |
| Đã hết ngân sách nhưng vẫn chưa có đáp án | Không gửi truy vấn tiếp; cần sửa chiến lược, không đoán bừa để che lỗi |
| Đã gửi đáp án cuối, đề không có xác nhận | Kết thúc hoặc chuyển ca đúng như đề yêu cầu, không tự chờ thêm |
| Đã gửi đáp án cuối, đề có xác nhận | Chỉ đọc phần xác nhận được quy định, rồi xử lý đúng trạng thái |
| Nhận kết quả thành công cuối cùng | Không in thêm nội dung ngoài những gì giao thức còn yêu cầu |

**Dừng phiên không nhất thiết giống dừng một hàm.** Nếu `ask()` trả về `-1` nhưng vòng lặp ngoài vẫn hỏi tiếp, chương trình chưa thực sự dừng.

Trong bài nhiều ca, một lỗi nghiêm trọng có thể yêu cầu kết thúc cả tiến trình, không chỉ `break` vòng lặp của ca hiện tại. Phải đọc đúng phạm vi dừng được đề quy định. Tương tự, xác nhận thành công của một ca có thể chỉ cho phép chuyển sang ca kế tiếp, chưa phải kết thúc toàn bộ bài.

Khi phát hiện lỗi, không tự in `! -1` để “báo lại”. Dòng đó chỉ hợp lệ nếu chính giao thức định nghĩa nó.

## 4. Dùng trạng thái để ngăn các hành động không còn hợp lệ

Với một giao thức hỏi tuần tự và có xác nhận sau đáp án cuối, có thể mô hình hóa như sau:

```text
ĐƯỢC_HỎI
   |
   | gửi truy vấn hợp lệ, flush
   v
CHỜ_PHẢN_HỒI
   |
   | nhận phản hồi hợp lệ
   +------------------------> ĐƯỢC_HỎI

ĐƯỢC_HỎI -- gửi đáp án cuối, flush --> CHỜ_XÁC_NHẬN
CHỜ_XÁC_NHẬN -- xác nhận thành công --> ĐÃ_KẾT_THÚC

Bất kỳ trạng thái đọc nào -- lỗi nghiêm trọng / không đọc được --> DỪNG
```

Mô hình này làm rõ hai nguyên tắc:

1. Mỗi truy vấn được ghép với đúng một phản hồi theo thứ tự mà đề yêu cầu.
2. Sau một trạng thái kết thúc, không còn thao tác hỏi nào được phép chạy.

Nếu hàm `ask()` bao trọn cả gửi và đọc, trạng thái chờ phản hồi có thể nằm bên trong hàm. Không cần biến mọi bài thành một bộ máy trạng thái phức tạp, nhưng cần biết rõ hàm nào sở hữu quyền in và đọc.

Một thiết kế dễ kiểm soát là:

- Chỉ lớp giao thức được ghi vào `stdout`.
- Thuật toán gọi `ask(...)` và `answer(...)`.
- Lớp giao thức kiểm tra miền, ngân sách, phản hồi và điều kiện dừng.
- Lỗi nghiêm trọng đi qua một đường thoát chung, không trả về như dữ liệu thông thường.

## 5. Ví dụ tự chứa: tìm một số bí mật

Đây là **giao thức giả lập để học**, không phải quy ước chung của mọi hệ thống chấm.

### 5.1. Đề bài và hợp đồng giao thức

Bộ tương tác chọn cố định một số nguyên `h`, với `1 ≤ h ≤ n`. Ban đầu, chương trình nhận một số nguyên `n`, trong đó `1 ≤ n ≤ 100`. Chỉ có **một ca** trong phiên.

Chương trình được hỏi tối đa **7 truy vấn**:

```text
? x
```

với `1 ≤ x ≤ n`. Mỗi truy vấn phải được kết thúc bằng xuống dòng và `flush`. Phản hồi là đúng một token:

| Phản hồi | Ý nghĩa |
|---|---|
| `0` | `x = h` |
| `1` | `x < h` |
| `2` | `x > h` |
| `-1` | Lỗi nghiêm trọng, phải kết thúc ngay toàn bộ chương trình |

Khi biết đáp án, chương trình in:

```text
! h
```

Dòng đáp án cuối **không tính vào 7 truy vấn**. Sau đó, chương trình phải đọc đúng một token xác nhận:

- `1`: đáp án được chấp nhận, kết thúc chương trình.
- `-1`: đáp án bị từ chối hoặc phiên lỗi, kết thúc ngay.

Sau khi gửi đáp án cuối, không được hỏi thêm. Nếu không đọc được dữ liệu ở bất kỳ bước đọc nào, chương trình cũng phải dừng.

Chú ý: `1` có hai ý nghĩa khác nhau tùy trạng thái. Sau truy vấn nó nghĩa là “số hỏi còn nhỏ”; sau đáp án cuối nó nghĩa là “được chấp nhận”.

### 5.2. Chiến lược

Duy trì đoạn ứng viên `[lo, hi]`, ban đầu là `[1, n]`. Chọn:

```text
mid = lo + (hi - lo) / 2
```

- Nếu phản hồi là `0`, nộp `mid`.
- Nếu phản hồi là `1`, đặt `lo = mid + 1`.
- Nếu phản hồi là `2`, đặt `hi = mid - 1`.
- Nếu phản hồi là `-1`, dừng trước khi thực hiện bất kỳ cập nhật thuật toán nào.

Với `n ≤ 100`, tìm kiếm nhị phân cần không quá 7 lần hỏi trong trường hợp xấu nhất. Phải chứng minh giới hạn này trước khi nộp, thay vì chỉ hy vọng bộ đếm không chạm trần.

### 5.3. Mã C++17

Mã sau dành riêng cho hợp đồng ở trên. Khi dùng cho bài khác, phải thay đồng bộ miền truy vấn, số lượt hỏi, token phản hồi và quy tắc xác nhận cuối.

```cpp
#include <bits/stdc++.h>
using namespace std;

enum class Phase {
    CanAsk,
    WaitingVerdict,
    Done
};

class Protocol {
private:
    int n;
    int used = 0;
    static constexpr int LIMIT = 7;
    Phase phase = Phase::CanAsk;

    [[noreturn]] void stop(const string& reason) {
        phase = Phase::Done;
        // Chi dung de chan doan, khong ghi ly do vao stdout.
        cerr << reason << '\n';
        std::exit(0);
    }

    string readToken() {
        string token;
        if (!(cin >> token)) {
            stop("Khong doc duoc phan hoi: EOF hoac loi nhap.");
        }
        if (token == "-1") {
            stop("Bo tuong tac yeu cau dung phien.");
        }
        return token;
    }

public:
    explicit Protocol(int size) : n(size) {}

    int ask(int x) {
        if (phase != Phase::CanAsk) {
            stop("Khong duoc hoi o trang thai hien tai.");
        }
        if (x < 1 || x > n) {
            stop("Truy van vuot mien.");
        }
        if (used >= LIMIT) {
            stop("Khong con ngan sach truy van.");
        }

        ++used;
        cout << "? " << x << '\n' << flush;

        // Ham nay khong tra ve cho thuat toan truoc khi doc xong.
        string token = readToken();
        if (token == "0") return 0;
        if (token == "1") return 1;
        if (token == "2") return 2;
        stop("Token khong hop le sau truy van.");
    }

    void answer(int h) {
        if (phase != Phase::CanAsk) {
            stop("Khong duoc nop dap an o trang thai hien tai.");
        }
        if (h < 1 || h > n) {
            stop("Dap an ngoai mien.");
        }

        phase = Phase::WaitingVerdict;
        cout << "! " << h << '\n' << flush;

        string verdict = readToken();
        if (verdict != "1") {
            stop("Token xac nhan cuoi khong hop le.");
        }
        phase = Phase::Done;
    }

    [[noreturn]] void inconsistent() {
        stop("Doan ung vien rong: kiem tra thuat toan va giao thuc.");
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;
    if (n < 1 || n > 100) return 0;

    Protocol protocol(n);
    int lo = 1, hi = n;

    while (lo <= hi) {
        int mid = lo + (hi - lo) / 2;
        int reply = protocol.ask(mid);

        if (reply == 0) {
            protocol.answer(mid);
            return 0;
        }
        if (reply == 1) {
            lo = mid + 1;
        } else { // ask() chi co the tra ve 0, 1 hoac 2.
            hi = mid - 1;
        }
    }

    protocol.inconsistent();
}
```

### 5.4. Những hàng rào quan trọng trong mã

**Không dùng lỗi như một kết quả so sánh.** `readToken()` xử lý `-1` và lỗi nhập trước khi trả dữ liệu cho thuật toán. Nhờ vậy, nhánh `else` của tìm kiếm nhị phân không thể vô tình hiểu `-1` là “lớn hơn”.

**Không gửi rồi mới kiểm tra.** Miền và ngân sách đều được kiểm tra trước `cout`. Khi chặn một truy vấn sai, chương trình chưa làm hỏng luồng giao thức bằng chính truy vấn ấy.

**Không phụ thuộc vào việc đọc sẽ tự flush.** Sau `cin.tie(nullptr)`, cần `flush` rõ ràng sau mỗi dòng gửi đi. Chỉ in `'\n'` không bảo đảm dữ liệu đã đến bộ tương tác.

**Không chỉ thoát vòng lặp trong cùng.** Đường lỗi nghiêm trọng kết thúc tiến trình bằng `std::exit(0)`. Nếu dùng cơ chế khác như ngoại lệ hoặc trả trạng thái, phải bảo đảm lỗi được truyền lên đến nơi thực sự kết thúc phiên.

Mã thoát `0` ở đây chỉ là cách dừng chương trình. Nó không biến một phiên sai giao thức thành kết quả Accepted; kết quả chấm vẫn phụ thuộc những gì bộ tương tác đã quan sát.

**Không đoán phản hồi cuối.** `answer()` chỉ chấp nhận token `1` vì ví dụ quy định có xác nhận này. Bỏ phần đọc xác nhận khi chuyển sang bài không có bước đó; thêm một lần đọc không cần thiết có thể làm chương trình treo chờ.

**Không in thông báo chẩn đoán ra kênh giao thức.** Ví dụ dùng `cerr`. Khi kiểm thử cục bộ, cũng cần cấu hình công cụ để không trộn `stderr` vào luồng `stdout` chuyển cho bộ tương tác.

## 6. Chứng minh ngắn về tính hợp lệ và ngân sách

Giả sử bộ tương tác tuân thủ giao thức và `h` cố định.

### Bất biến ứng viên

Trước mỗi lần hỏi, `h` thuộc `[lo, hi]`.

- Ban đầu đúng vì `1 ≤ h ≤ n`.
- Nếu trả `1`, ta biết `mid < h`, nên bỏ mọi số không lớn hơn `mid`.
- Nếu trả `2`, ta biết `h < mid`, nên bỏ mọi số không nhỏ hơn `mid`.
- Nếu trả `0`, đã tìm được chính xác `h`.

Vì `mid` thuộc đoạn ứng viên, mỗi câu hỏi đều nằm trong `[1, n]`. Với dữ liệu đúng hợp đồng, đoạn ứng viên không thể rỗng trước khi tìm thấy `h`.

### Ngân sách

Sau mỗi lần hỏi chưa tìm thấy đáp án, đoạn còn lại có không quá một nửa số ứng viên trước đó, làm tròn xuống. Với tối đa 100 ứng viên, số ứng viên còn lại trong trường hợp lớn nhất lần lượt không vượt:

```text
100 → 50 → 25 → 12 → 6 → 3 → 1
```

Sau tối đa 6 lần chưa thành công chỉ còn một ứng viên; lần hỏi thứ 7 xác định nó. Do đó không cần truy vấn thứ 8.

Số truy vấn và thời gian xử lý là `O(log n)`; bộ nhớ phụ là `O(1)` theo các token có kích thước cố định của giao thức này.

### An toàn khi giao tiếp thất bại

Nếu nhận `-1` hoặc không đọc được phản hồi, đường dừng chạy ngay trong thao tác đọc. Không còn lệnh gửi tiếp theo được thực hiện. Đây là tính chất độc lập với chứng minh tìm kiếm nhị phân: thuật toán đúng không thay thế cho xử lý lỗi giao thức đúng.

## 7. Theo dõi một phiên hợp lệ

Chọn `n = 10`, số bí mật `h = 8`. Nhãn ở cột trái chỉ để giải thích, không phải nội dung chương trình được phép in.

| Bên gửi | Nội dung |
|---|---|
| Bộ tương tác | `10` |
| Chương trình | `? 5` |
| Bộ tương tác | `1` |
| Chương trình | `? 8` |
| Bộ tương tác | `0` |
| Chương trình | `! 8` |
| Bộ tương tác | `1` |

Sau token cuối, chương trình kết thúc. Nó không gửi `? 8` lần nữa để “xác nhận cho chắc”.

Nếu bộ tương tác thay phản hồi sau `? 5` bằng `-1`, toàn bộ phần còn lại của bảng phải biến mất: không có `? 8`, không có `! 8` và không chờ thêm xác nhận.

## 8. Các lỗi cài đặt dễ bỏ sót

### Lỗi A: đọc thất bại nhưng vẫn dùng biến

```cpp
int reply;
cin >> reply;
if (reply == 0) {
    // ...
}
```

Nếu phép đọc thất bại, chương trình không có một phản hồi hợp lệ để xử lý. Hãy kiểm tra trực tiếp:

```cpp
int reply;
if (!(cin >> reply)) {
    return 0; // O main(); trong ham phu can truyen lenh dung len tren.
}
```

Sau đó vẫn phải kiểm tra mã lỗi và tập giá trị hợp lệ theo đề.

### Lỗi B: gom mọi giá trị khác 0 và 1 vào một nhánh

```cpp
if (reply == 0) found();
else if (reply == 1) moveRight();
else moveLeft();
```

Cấu trúc này chỉ an toàn khi một lớp trước đó đã bảo đảm `reply` chỉ thuộc `{0, 1, 2}`. Nếu chưa kiểm tra `-1`, một phản hồi lỗi sẽ bị biến thành chỉ dẫn thuật toán.

### Lỗi C: thử lại sau lỗi mà đề không cho phép

Bộ tương tác không giống một dịch vụ mạng mà chương trình có thể tự ý gửi lại yêu cầu. Một lần thử lại có thể bị tính thêm ngân sách, vi phạm thứ tự hoặc xuất hiện sau khi phiên đã đóng.

Không tự động hỏi lại khi gặp token lỗi, EOF hay phản hồi không đúng tập giá trị. Chỉ thử lại nếu giao thức quy định cụ thể việc đó.

### Lỗi D: nhầm “đã tìm thấy” với “đã hoàn thành giao thức”

Trong ví dụ, phản hồi `0` cho biết đã biết `h`, nhưng vẫn phải gửi dòng `! h` và đọc xác nhận. Ở bài khác, phản hồi tìm thấy có thể tự kết thúc ca. Đề bài, không phải thói quen, quyết định bước nào còn bắt buộc.

## 9. Tự tạo ca kiểm thử cho đường dừng

Chỉ kiểm thử các phiên thành công sẽ bỏ sót phần nguy hiểm nhất. Một bộ tương tác cục bộ nên ghi lại toàn bộ `stdout` của lời giải và kiểm tra cả những dòng **không được xuất hiện**.

Với giao thức ví dụ, có thể dùng bảng sau:

| Ca thử | Hành vi mong đợi |
|---|---|
| `n = 1, h = 1` | Hỏi trong miền, nộp đúng một đáp án, đọc xác nhận rồi dừng |
| `n = 100, h = 1` và `h = 100` | Không quá 7 truy vấn, không lệch chỉ số biên |
| Trả `-1` ngay sau truy vấn đầu | Kết thúc, không có truy vấn hay đáp án tiếp theo |
| Đóng luồng phản hồi sau truy vấn đầu | Dừng khi đọc thất bại, không dùng dữ liệu cũ |
| Trả token `3` hoặc `abc` sau truy vấn | Dừng vì token ngoài giao thức |
| Trả `-1` sau đáp án cuối | Dừng, không hỏi lại và không nộp lại |
| Trả `1` sau đáp án cuối | Dừng thành công, không in thêm |
| Gọi thử `ask(0)` trong kiểm thử lớp giao thức | Bị chặn trước khi dòng hỏi được in |
| Gọi lần hỏi thứ 8 trong kiểm thử lớp giao thức | Bị chặn trước khi dòng hỏi thứ 8 được in |

Hai ca cuối nhằm kiểm tra lớp bảo vệ riêng, không phải yêu cầu thuật toán đúng tự tạo ra truy vấn sai.

Khi mô phỏng EOF bằng chương trình tương tác cục bộ, phía mô phỏng cần thực sự đóng đầu ghi của luồng phản hồi. “Không gửi gì nữa nhưng vẫn giữ luồng mở” có thể chỉ làm lời giải chờ mãi; đó chưa phải EOF.

Một tệp nhập tĩnh có thể giúp thử một nhánh đọc, nhưng không chứng minh rằng chương trình đã `flush` đúng hoặc luân phiên hỏi đáp đúng. Muốn kiểm tra giao tiếp, cần chạy lời giải cùng bộ tương tác cục bộ hoặc công cụ tương tác mà bài cung cấp.

## 10. Đọc kết quả chấm để sửa đúng chỗ

Tên kết quả phụ thuộc hệ thống chấm, nhưng có thể khoanh vùng bằng các dấu hiệu:

- Báo truy vấn không hợp lệ: kiểm tra dòng cuối đã gửi, miền đối số, ngân sách và trạng thái.
- Chờ quá lâu hoặc vượt giới hạn thời gian: kiểm tra thiếu `flush`, chờ một token không tồn tại, hai phía cùng chờ nhau hoặc vòng lặp không thu hẹp ứng viên.
- Sai đáp án: kiểm tra suy luận, cập nhật biên, cách diễn giải phản hồi và cả quy tắc giao thức.
- Kết thúc bất thường: kiểm tra lỗi nhập, đường thoát, truy cập bộ nhớ và các giả định về dữ liệu đầu vào.

Đây là hướng điều tra, không phải kết luận chắc chắn từ một nhãn chấm. Nếu có nhật ký của bộ tương tác, ưu tiên tìm **sự kiện đầu tiên lệch giao thức**. Những lỗi phía sau có thể chỉ là hậu quả.

Không sửa bằng cách tăng số lượt hỏi vượt đề, bỏ kiểm tra mã lỗi hoặc thêm lần đọc “cho chắc”. Mỗi thay đổi phải khớp lại với hợp đồng.

## 11. Bài tập tự đối chiếu

### Câu hỏi

1. Một bài cho phép phản hồi là mọi số nguyên trong `[-10, 10]`. Có thể mặc định coi `-1` là lỗi không?
2. Trong giao thức ví dụ, nhận `0` sau truy vấn có được kết thúc ngay không?
3. Sau khi nhận lỗi nghiêm trọng, `break` khỏi vòng lặp tìm kiếm rồi chuyển sang ca tiếp theo có luôn đúng không?
4. Nếu đã dùng đủ 7 truy vấn và chưa biết đáp án, có nên hỏi thêm một lần rồi mới báo lỗi?
5. Vì sao một lần đọc sau đáp án cuối có thể đúng ở bài này nhưng gây treo ở bài khác?

### Gợi ý đối chiếu

1. Không. Chỉ nhận diện tín hiệu lỗi theo định nghĩa của chính bài; `-1` có thể là dữ liệu hợp lệ.
2. Không. Ví dụ yêu cầu nộp `! h`, đọc xác nhận rồi mới kết thúc.
3. Không. Phải xem lệnh dừng có áp dụng cho cả phiên hay không; lỗi nghiêm trọng không được âm thầm biến thành “xong ca”.
4. Không. Truy vấn thứ 8 vi phạm hợp đồng; cần sửa chứng minh ngân sách hoặc cài đặt.
5. Vì có giao thức gửi xác nhận cuối, có giao thức không gửi. Chương trình chỉ được chờ dữ liệu mà hợp đồng hứa cung cấp.

## 12. Danh sách kiểm tra trước khi nộp

- [ ] Đã ghi rõ định dạng và miền của từng loại truy vấn.
- [ ] Đã kiểm tra ràng buộc giữa các đối số, không chỉ từng đối số riêng lẻ.
- [ ] Đã chứng minh số truy vấn trong trường hợp xấu nhất.
- [ ] Đã kiểm tra ngân sách trước khi in.
- [ ] Mỗi dòng giao thức được gửi ra ngoài đúng thời điểm bằng `flush`.
- [ ] Mỗi lần đọc đều xử lý trường hợp không đọc được.
- [ ] Mã lỗi được xử lý trước dữ liệu thuật toán.
- [ ] Tập phản hồi hợp lệ được kiểm tra theo đúng trạng thái.
- [ ] Sau lỗi bắt buộc dừng, không còn đường gửi tiếp.
- [ ] Sau đáp án cuối, chỉ đọc hoặc chuyển ca nếu đề yêu cầu.
- [ ] Không có nhật ký hay dòng thừa trên `stdout`.
- [ ] Đã thử ít nhất một phiên lỗi và xác minh không có đầu ra tiếp theo.

Điểm cốt lõi: **truy vấn đúng phải đúng cả nội dung, ngân sách và thời điểm; dừng đúng phải ngăn mọi hành động còn lại mà giao thức đã cấm.**

