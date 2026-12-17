# Ghi log trao đổi riêng để điều tra lỗi giao thức

Trong bài tương tác, chương trình không chỉ tính một đáp án từ dữ liệu có sẵn. Nó phải trao đổi đúng lượt với **interactor**, tức chương trình đóng vai hệ thống chấm: gửi truy vấn, đẩy dữ liệu ra ngoài, đọc phản hồi rồi mới quyết định bước tiếp theo. Một thuật toán đúng vẫn có thể bị từ chối vì in thừa một dòng, thiếu `flush`, đọc sai kiểu hoặc tiếp tục hỏi sau tín hiệu kết thúc.

Log trao đổi giúp tìm **sự kiện đầu tiên lệch khỏi giao thức**, thay vì chỉ nhìn kết quả cuối cùng như Wrong Answer hoặc Time Limit Exceeded. Điều quan trọng là log phải đi qua một kênh riêng, không trở thành dữ liệu gửi cho interactor.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, bạn có thể:

- Tách dữ liệu giao thức khỏi thông tin chẩn đoán.
- Ghi lại truy vấn, phản hồi, trạng thái thuật toán và số lượt hỏi.
- Phân biệt “đã chuẩn bị gửi”, “đã gọi flush thành công” và “phía chấm đã nhận”.
- Lần theo log để tìm lỗi định dạng, lỗi lượt trao đổi, lỗi đọc hoặc vượt ngân sách.
- Biết giới hạn của log, nhất là khi hai tiến trình đang chờ nhau.

Bạn nên biết nhập xuất cơ bản trong C++ và ý nghĩa của tìm kiếm nhị phân. Ví dụ dưới đây dùng C++17; nguyên tắc tách kênh và ghi sự kiện áp dụng cho các ngôn ngữ khác.

## 2. Hai kênh có hai nhiệm vụ khác nhau

Mô hình thường dùng khi chạy cục bộ:

```text
stdout của lời giải  ── truy vấn / đáp án ──>  interactor
stdin của lời giải   <── phản hồi ──────────  interactor

stderr của lời giải ── thông tin chẩn đoán ──> log riêng
```

Trong mô hình này:

| Kênh | Nội dung nên có | Nội dung không nên có |
|---|---|---|
| `stdout` | Đúng các thông điệp mà đề cho phép | Lời giải thích, trạng thái vòng lặp, nhãn DEBUG |
| `stdin` | Dữ liệu đầu vào và phản hồi theo giao thức | Dữ liệu tự giả định khi lần đọc thất bại |
| `stderr` hoặc tệp log cục bộ | Sự kiện trao đổi và thông tin điều tra | Dữ liệu mà interactor bắt buộc phải nhận |

Ví dụ, nếu truy vấn hợp lệ là `? 50`, chương trình chỉ gửi:

```text
? 50
```

Không gửi:

```text
DEBUG: lo=1 hi=100
? 50
```

Interactor có thể đọc `DEBUG:` như một lệnh không hợp lệ và kết thúc phiên ngay lập tức.

**Kênh riêng là thuộc tính của cách nối luồng, không phải chỉ của tên luồng.** Nếu runner gộp `stderr` vào `stdout` rồi chuyển cả hai cho interactor, log vẫn phá giao thức. Với shell hỗ trợ cú pháp này, thao tác `2>&1` có thể gây chính sự gộp luồng đó. Hãy kiểm tra runner thật sự dẫn mỗi luồng đi đâu.

Trên hệ thống chấm, đọc quy định về `stderr`, giới hạn đầu ra và thông tin được trả về. Không giả định rằng mọi nền tảng đều lưu hoặc hiển thị log chẩn đoán. Cách an toàn cho bản nộp thường là tắt log chi tiết nhưng giữ nguyên các kiểm tra và thao tác `flush` cần thiết.

## 3. Thiết kế một bản ghi có thể dùng để điều tra

Một bản ghi hữu ích cần trả lời được bốn câu hỏi: sự kiện nào, xảy ra thứ mấy, ở bước trao đổi nào, và dữ liệu là gì?

Có thể dùng cấu trúc:

```text
sequence | elapsed_us | event | payload
```

- **sequence**: số thứ tự tăng dần trong một tiến trình.
- **elapsed_us**: thời gian đã trôi qua từ mốc bắt đầu ghi, dùng đồng hồ đơn điệu.
- **event**: loại sự kiện, chẳng hạn `STATE`, `SEND_BEGIN`, `SEND_FLUSHED`, `RECV_WAIT`, `RECV_LINE`.
- **payload**: nội dung trao đổi hoặc trạng thái liên quan.

Thời gian giúp nhận ra khoảng chờ dài. Số thứ tự giúp xác định thứ tự sự kiện mà không phụ thuộc độ phân giải của đồng hồ.

### Những sự kiện nên ghi

| Sự kiện | Thời điểm ghi | Ý nghĩa |
|---|---|---|
| `STATE` | Trước khi chọn hoặc gửi truy vấn | Khoảng ứng viên, số câu hỏi đã dùng, tham số sắp hỏi |
| `SEND_BEGIN` | Ngay trước thao tác ghi ra `stdout` | Chương trình đã chuẩn bị thông điệp |
| `SEND_FLUSHED` | Sau khi ghi, flush và kiểm tra trạng thái luồng | Thao tác gửi phía lời giải đã hoàn tất ở mức luồng C++ |
| `RECV_WAIT` | Ngay trước lời gọi đọc có thể chặn | Chương trình sắp chờ phản hồi |
| `RECV_LINE` | Sau khi đọc thành công, trước phân tích | Dòng phản hồi mà lời giải thực sự đọc được |
| `READ_FAIL`, `WRITE_FAIL` | Khi thao tác nhập xuất thất bại | Không được tiếp tục dùng dữ liệu chưa có |
| `STOP` | Khi kết thúc bình thường hoặc gặp tín hiệu lỗi | Lý do phiên kết thúc |

Đừng đặt tên sự kiện là “interactor đã nhận” chỉ vì `cout.flush()` thành công. Điều đó chưa chứng minh phía bên kia đã đọc, phân tích hay chấp nhận truy vấn. Muốn biết thêm, cần phản hồi hoặc log ở phía interactor.

### Ghi dữ liệu sao cho không gây hiểu nhầm

Nếu log chứa ký tự xuống dòng thật trong payload, một sự kiện có thể trông giống hai sự kiện. Nên đặt dữ liệu trong dấu ngoặc kép và biểu diễn ký tự điều khiển bằng dạng nhìn thấy được, ví dụ:

- Tab thành `\t`.
- Carriage return thành `\r`.
- Xuống dòng thành `\n`.
- Dấu ngoặc kép và dấu gạch chéo ngược được escape.

Với giao thức theo dòng, `getline` lấy nội dung trước ký tự xuống dòng và loại bỏ ký tự phân cách đó. Vì vậy, log kết quả `getline` **không phải bản sao đầy đủ từng byte của đường truyền**. Nếu nghi ngờ lỗi xuống dòng hoặc dữ liệu bị chia thành nhiều lần ghi, cần log ở lớp runner đọc luồng thô.

## 4. Ví dụ tự chứa: tìm số bí mật bằng truy vấn

Để tập trung vào việc ghi log, ta quy ước một giao thức cục bộ đơn giản.

### Đặc tả

- Interactor giữ một số nguyên bí mật `x` trong đoạn `[1, 100]`.
- Lời giải được gửi tối đa **7 truy vấn**.
- Mỗi truy vấn có dạng `? q`, với `1 ≤ q ≤ 100`, kết thúc bằng xuống dòng.
- Với mỗi truy vấn hợp lệ, interactor trả đúng một dòng chứa:
  - `<` nếu `x < q`;
  - `>` nếu `x > q`;
  - `=` nếu `x = q`.
- Khi nhận `=`, lời giải gửi đáp án `! q`, flush rồi kết thúc.
- Đáp án cuối không tính vào số truy vấn. Sau đáp án cuối, không có lượt đọc xác nhận nào trong giao thức này.
- Nếu nhận `-1` thay cho phản hồi thông thường, lời giải phải dừng ngay, không gửi thêm truy vấn hay đáp án.

Đây là giao thức dùng riêng cho ví dụ. Không mang các quy ước `<`, `>`, `=`, `-1` hoặc số lượt hỏi này sang đề khác nếu đề không quy định.

### Vì sao 7 truy vấn đủ?

Mỗi lần hỏi ở giữa đoạn, nếu chưa trúng số thì đoạn còn lại có nhiều nhất một nửa số ứng viên trước đó, làm tròn xuống. Từ 100 ứng viên, kích thước lớn nhất qua các phản hồi chưa trúng là:

```text
100 → 50 → 25 → 12 → 6 → 3 → 1 → 0
```

Khi chỉ còn một ứng viên, truy vấn tiếp theo phải tìm thấy số đó nếu interactor tuân thủ đặc tả. Do đó không cần quá 7 truy vấn.

Với `x = 73`, một phiên hợp lệ là:

| Lượt hỏi | Đoạn trước khi hỏi | Truy vấn | Phản hồi | Hành động |
|---:|---|---|---|---|
| 1 | [1, 100] | `? 50` | `>` | Đổi đoạn thành [51, 100] |
| 2 | [51, 100] | `? 75` | `<` | Đổi đoạn thành [51, 74] |
| 3 | [51, 74] | `? 62` | `>` | Đổi đoạn thành [63, 74] |
| 4 | [63, 74] | `? 68` | `>` | Đổi đoạn thành [69, 74] |
| 5 | [69, 74] | `? 71` | `>` | Đổi đoạn thành [72, 74] |
| 6 | [72, 74] | `? 73` | `=` | Gửi `! 73` rồi dừng |

## 5. Cài đặt C++17: log riêng, flush tường minh

Đoạn chương trình sau là **lời giải**, không phải interactor. Nó phải chạy cùng một interactor tuân thủ giao thức ở trên; chạy riêng mà không cung cấp phản hồi sẽ khiến nó chờ ở thao tác đọc.

```cpp
#include <bits/stdc++.h>
using namespace std;

#ifdef LOCAL_TRACE
const auto trace_start = chrono::steady_clock::now();
unsigned long long trace_sequence = 0;

string escaped(const string& s) {
    const char* hex = "0123456789ABCDEF";
    string result = "\"";
    for (unsigned char c : s) {
        if (c == '\\') result += "\\\\";
        else if (c == '"') result += "\\\"";
        else if (c == '\n') result += "\\n";
        else if (c == '\r') result += "\\r";
        else if (c == '\t') result += "\\t";
        else if (c < 32 || c == 127) {
            result += "\\x";
            result += hex[c >> 4];
            result += hex[c & 15];
        } else {
            result += static_cast<char>(c);
        }
    }
    result += '"';
    return result;
}

void trace(const string& event, const string& payload) {
    auto elapsed = chrono::duration_cast<chrono::microseconds>(
        chrono::steady_clock::now() - trace_start
    ).count();

    cerr << ++trace_sequence << " | " << elapsed << "us | "
         << event << " | " << escaped(payload) << '\n';
    cerr.flush();
}
#else
void trace(const string&, const string&) {}
#endif

bool send_line(const string& line) {
    trace("SEND_BEGIN", line);
    cout << line << '\n' << flush;

    if (!cout) {
        trace("WRITE_FAIL", "stdout is not usable");
        return false;
    }

    trace("SEND_FLUSHED", line);
    return true;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    // Log không được vô tình flush cout thông qua stream tie.
    cerr.tie(nullptr);

    int lo = 1, hi = 100;
    int used = 0;
    const int limit = 7;

    while (lo <= hi && used < limit) {
        int q = lo + (hi - lo) / 2;
        ++used;

        trace("STATE",
              "query=" + to_string(used) +
              " lo=" + to_string(lo) +
              " hi=" + to_string(hi) +
              " q=" + to_string(q));

        if (!send_line("? " + to_string(q))) return 0;

        trace("RECV_WAIT", "query=" + to_string(used));

        string line;
        if (!getline(cin, line)) {
            trace("READ_FAIL",
                  "query=" + to_string(used) +
                  " eof=" + to_string(cin.eof()) +
                  " fail=" + to_string(cin.fail()) +
                  " bad=" + to_string(cin.bad()));
            return 0;
        }

        trace("RECV_LINE", line);

        // Cho phép khoảng trắng bao quanh, nhưng chỉ một token.
        istringstream parser(line);
        string reply, extra;
        if (!(parser >> reply) || (parser >> extra)) {
            trace("STOP", "expected exactly one response token");
            return 0;
        }

        if (reply == "-1") {
            trace("STOP", "interactor reported an error");
            return 0;
        }

        if (reply == "=") {
            if (!send_line("! " + to_string(q))) return 0;
            trace("STOP", "final answer written; no more reads");
            return 0;
        }

        if (reply == "<") {
            hi = q - 1;
        } else if (reply == ">") {
            lo = q + 1;
        } else {
            trace("STOP", "unknown response token: " + reply);
            return 0;
        }
    }

    if (lo > hi) {
        trace("STOP", "responses eliminated every candidate");
    } else {
        trace("STOP", "query limit reached without equality");
    }
    return 0;
}
```

Để bật log khi biên dịch cục bộ:

```sh
g++ -std=c++17 -O2 -DLOCAL_TRACE solution.cpp -o solution
```

Bỏ `-DLOCAL_TRACE` để tắt phần xuất log. Runner vẫn phải nối `stdin` và `stdout` của lời giải với interactor, đồng thời thu `stderr` riêng nếu muốn giữ log.

### Những lựa chọn quan trọng trong mã

1. **Mọi thông điệp giao thức đi qua `send_line`.** Nhờ đó, truy vấn và đáp án cuối đều có xuống dòng, flush và kiểm tra trạng thái luồng.
2. **Log ghi cả trước và sau thao tác gửi.** Nếu tiến trình bị treo ngay trong lúc ghi, sự kiện `SEND_BEGIN` còn có thể cho biết nó định gửi gì.
3. **Dòng phản hồi được log trước khi phân tích.** Nếu phân tích thất bại, bạn vẫn thấy dữ liệu đã đọc thay vì chỉ thấy một biến chưa được gán.
4. **Không thay phản hồi lỗi bằng giá trị mặc định.** EOF hay lỗi đọc làm chương trình dừng, không tự coi như nhận `<` hoặc `>`.
5. **Giới hạn truy vấn thuộc về logic chính.** Tắt log không được làm mất kiểm tra `used < limit`.
6. **Không đọc tiếp sau đáp án cuối hoặc `-1`.** Đây là điều kiện kết thúc theo giao thức ví dụ, không phải quyết định của bộ ghi log.

`cin` và `cerr` có thể gắn với `cout` qua cơ chế stream tie. Trong ví dụ, các liên kết đó được tách ra để việc đọc hoặc ghi log không vô tình thay thế thao tác flush bắt buộc. Dù log bật hay tắt, `cout` vẫn được flush tường minh.

## 6. Đọc log để tìm điểm lệch đầu tiên

Một đoạn log minh họa cho truy vấn đầu có thể như sau. Thời gian chỉ dùng để minh họa:

```text
1 | 12us | STATE | "query=1 lo=1 hi=100 q=50"
2 | 25us | SEND_BEGIN | "? 50"
3 | 36us | SEND_FLUSHED | "? 50"
4 | 41us | RECV_WAIT | "query=1"
5 | 117us | RECV_LINE | ">"
6 | 125us | STATE | "query=2 lo=51 hi=100 q=75"
```

Đọc theo trình tự:

- Truy vấn được chọn từ đoạn đúng.
- Chuỗi định gửi đúng cú pháp.
- Thao tác ghi và flush không báo lỗi.
- Lời giải bắt đầu chờ rồi đọc được `>`.
- Theo quy ước `x > q`, cận trái được cập nhật thành 51.

Nếu dòng 6 lại là `lo=1 hi=49`, lỗi nằm ở cách diễn giải phản hồi hoặc cập nhật đoạn, không phải ở việc interactor chưa trả lời.

### Không nhảy từ triệu chứng sang kết luận

| Quan sát trong log | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Có `SEND_BEGIN`, thiếu `SEND_FLUSHED` | Không thấy thao tác gửi hoàn tất | Chắc chắn thiếu flush |
| Có `SEND_FLUSHED`, rồi dừng ở `RECV_WAIT` | Lời giải chưa hoàn tất lần đọc tiếp theo | Interactor đã đọc và cố tình không trả lời |
| Có `READ_FAIL` với `eof=1` | Luồng đầu vào đã gặp kết thúc khi đọc | Vì sao phía gửi đóng luồng |
| Có `RECV_LINE` với token lạ | Lời giải đã đọc được dữ liệu khác đặc tả | Chắc chắn hệ thống chấm sai |
| Có `STOP` sau `-1` | Lời giải tuân thủ yêu cầu dừng tại đây | Truy vấn ngay trước đó là lỗi đầu tiên |

Nếu dừng ở `RECV_WAIT`, cần xem phía interactor:

- Nó có nhận đủ một dòng truy vấn không?
- Nó có đang chờ một ký tự hoặc một trường khác không?
- Nó đã ghi và flush phản hồi chưa?
- Nó đã kết thúc do một truy vấn sai trước đó chưa?
- Runner có đang giữ các đầu pipe khiến EOF chưa truyền tới lời giải không?

Log của một phía chỉ mô tả những gì phía đó quan sát được. Khi không đủ bằng chứng, giữ nguyên kết luận ở mức đó.

## 7. Ghi log ở runner để quan sát cả hai phía

Nếu bạn có local runner, cách hữu ích là ghi **transcript hai chiều** ngay tại nơi runner chuyển tiếp dữ liệu:

```text
S -> J | "? 50\n"
J -> S | ">\n"
S -> J | "? 75\n"
J -> S | "<\n"
```

Trong đó `S` là solution và `J` là judge/interactor. Ký hiệu `\n` trong ví dụ là cách hiển thị một byte xuống dòng, không phải hai ký tự mà runner gửi thêm.

Transcript loại này bổ sung cho log nội bộ:

- Log nội bộ giải thích **vì sao** chương trình chọn truy vấn.
- Transcript của runner cho thấy dữ liệu **đã đi qua điểm quan sát nào**.
- Log interactor cho thấy nó **đã phân tích và xử lý dữ liệu thế nào**.

Runner nên có mã phiên, hướng truyền, số thứ tự và mốc thời gian thống nhất cho các sự kiện nó quan sát. Nếu mỗi tiến trình dùng một mốc đồng hồ riêng, không thể ghép các giá trị “microsecond từ lúc bắt đầu” rồi coi đó là một trục thời gian chung.

Một vài yêu cầu kỹ thuật cần nhớ:

- Không trộn log vào pipe dùng cho giao thức.
- Thu cả `stderr` của lời giải và interactor nếu chúng có thể xuất nhiều log. Để một pipe log không được đọc có thể làm bên ghi bị chặn khi bộ đệm đầy.
- Khi thu dữ liệu theo khối byte, không giả định một khối bằng một dòng hoặc một thông điệp. Một dòng có thể tới qua nhiều khối; một khối có thể chứa nhiều dòng.
- Thu theo dòng thuận tiện hơn khi giao thức theo dòng, nhưng có thể không cho thấy phần dữ liệu chưa có ký tự xuống dòng.
- Đặt thời hạn chờ và ghi nhận trạng thái tiến trình khi hết hạn. Bản thân lời gọi đọc đang chặn không tự sinh ra một dòng log “timeout”.

Không cần viết runner phức tạp ngay từ đầu. Nhưng cần hiểu năng lực của công cụ đang dùng để tránh đọc transcript như một bằng chứng mà nó không cung cấp.

## 8. Quy trình điều tra một phiên lỗi

### Bước 1: Giữ lại phiên có thể tái hiện

Lưu cục bộ những dữ kiện cần thiết:

- Phiên bản mã nguồn hoặc mã bản dựng.
- Cấu hình biên dịch, trạng thái bật/tắt log.
- Dữ liệu bí mật hoặc seed của interactor do bạn tự chạy.
- Giới hạn truy vấn, giới hạn thời gian và phiên bản runner.
- Log riêng từng phía và mã thoát nếu runner cung cấp.

Không cần log toàn bộ mảng lớn ở mỗi lượt. Với ví dụ nhị phân, `lo`, `hi`, `q`, `used` và phản hồi thường đã đủ. Chỉ bổ sung trạng thái lớn khi đang kiểm tra một giả thuyết cụ thể.

### Bước 2: Tìm lỗi đầu tiên, không chỉ dòng cuối

Một phản hồi `-1` thường xuất hiện sau khi có điều gì đó không hợp lệ. Duyệt ngược tới truy vấn liên quan rồi kiểm tra từ đầu phiên:

- Số lượt hỏi có vượt giới hạn không?
- Tham số có nằm trong miền hợp lệ không?
- Có thông điệp nào được gửi sai lượt không?
- Có in thông tin chẩn đoán vào `stdout` không?
- Sau mỗi truy vấn, lời giải có đọc đúng số trường mà đề yêu cầu không?

Nếu chương trình lỡ in thêm một số, interactor có thể đọc số đó ở lượt sau. Lỗi biểu hiện muộn hơn lỗi gốc.

### Bước 3: Kiểm tra bất biến thuật toán

Với ví dụ này, sau mỗi phản hồi hợp lệ chưa trúng, cần có:

- `lo ≤ x ≤ hi` nếu interactor nhất quán.
- Truy vấn vừa gửi thuộc đoạn ứng viên trước khi cập nhật.
- Số ứng viên giảm.
- `used ≤ 7`.

Khi chạy cục bộ với `x` đã biết, đối chiếu bất biến giúp phân biệt lỗi thuật toán với lỗi trao đổi. Không đưa việc biết `x` vào lời giải thật; dữ liệu đó thuộc công cụ kiểm thử.

### Bước 4: Tạo phiên nhỏ nhất vẫn lộ lỗi

Giữ lại chuỗi trao đổi ngắn nhất dẫn tới điểm sai, nhưng phải giữ **tính hợp lệ** của phản hồi. Với bài có bộ chấm thích nghi, phản hồi còn phụ thuộc lịch sử truy vấn; không thể xóa tùy ý vài lượt rồi coi phần còn lại là cùng một ca.

Một tệp phản hồi cố định chỉ có ích nếu lời giải vẫn gửi đúng chuỗi truy vấn tương ứng. Nếu truy vấn thay đổi mà bạn tiếp tục phát lại phản hồi cũ, phép thử không còn mô phỏng giao thức gốc.

### Bước 5: Sửa và chạy lại bằng trao đổi thật

Sau khi sửa:

1. Chạy lại ca lỗi cùng cấu hình.
2. Kiểm tra vài ca biên và các ca ngẫu nhiên cục bộ.
3. Chạy lại với log tắt.
4. Xác nhận không có đầu ra chẩn đoán trên kênh giao thức.
5. Xác nhận ngân sách hỏi, giới hạn thời gian và điều kiện kết thúc vẫn đúng.

Không kết luận đã sửa deadlock chỉ vì chương trình chạy được khi đọc toàn bộ phản hồi từ tệp. Tệp có sẵn dữ liệu không kiểm tra được việc interactor phải đợi truy vấn mới trả lời.

## 9. Vì sao bật log đôi khi làm lỗi biến mất?

Ghi log làm thay đổi thời gian chạy và có thể tác động đến việc đẩy bộ đệm. Hai trường hợp cần chú ý:

### Trường hợp A: log vô tình làm flush đầu ra

Một bản lỗi có thể quên flush sau truy vấn, nhưng thao tác ghi log hoặc thao tác đọc có stream tie lại đẩy `cout` ra ngoài. Khi tắt log hoặc đổi cấu hình luồng, lời giải bắt đầu treo.

Cách sửa là flush ở đúng chỗ gửi thông điệp, không giữ log như một “biện pháp chữa treo”.

### Trường hợp B: log quá nhiều làm phát sinh lỗi mới

In toàn bộ trạng thái lớn sau mỗi câu hỏi có thể:

- Làm tăng thời gian và dung lượng đầu ra.
- Khiến pipe log đầy nếu runner không đọc.
- Làm phần log quan trọng bị cắt khi nền tảng giới hạn đầu ra.
- Che mất quan hệ giữa truy vấn và phản hồi trong hàng nghìn dòng phụ.

Ưu tiên một vài sự kiện ngắn cho mỗi lượt trao đổi. Nếu cần nhiều chi tiết, giới hạn theo lượt, theo loại sự kiện hoặc theo một phiên đang điều tra.

Với ví dụ trên, thuật toán cần `O(log N)` truy vấn cho miền `[1, N]`. Bộ ghi log tạo số sự kiện tỉ lệ với số truy vấn; dung lượng còn phụ thuộc độ dài payload. Việc log cả một cấu trúc kích thước `N` ở mỗi lượt có thể biến chi phí ghi log thành `O(N log N)` ký tự dù thuật toán chính vẫn dùng ít truy vấn.

## 10. Bài tập tự kiểm tra

### Đề bài

1. Một lời giải ghi `SEND_FLUSHED` rồi `RECV_WAIT` nhưng không có thêm sự kiện. Nêu ít nhất ba nguyên nhân khác nhau và bằng chứng cần tìm để phân biệt.
2. Với giao thức tìm số ở trên, hãy viết chuỗi truy vấn và phản hồi khi `x = 1`. Có vượt 7 truy vấn không?
3. Sau truy vấn `? 50`, log cho thấy `RECV_LINE | "greater"`. Vì sao không nên tự quy đổi token này thành `>`?
4. Chương trình chỉ chạy đúng khi bật log ra `cerr`. Nêu một giả thuyết liên quan đến luồng xuất và một phép đối chiếu phù hợp.
5. Trong local runner, bạn giả lập lần lượt: một dòng trống, token `-1`, đóng đầu gửi để tạo EOF, và một dòng có hai token. Với mỗi tình huống, lời giải ví dụ phải làm gì?

### Gợi ý tự đối chiếu

1. Có thể thiếu phản hồi từ interactor, thiếu ký tự kết thúc dòng, interactor chưa flush, nối sai pipe hoặc interactor đã kết thúc nhưng runner vẫn giữ đầu ghi. Cần transcript, log phía interactor, trạng thái tiến trình và cách nối luồng; riêng `RECV_WAIT` không phân biệt được các nguyên nhân.
2. Chuỗi truy vấn là `50, 25, 12, 6, 3, 1`; các phản hồi lần lượt là `<, <, <, <, <, =`. Có 6 truy vấn, sau đó gửi `! 1`.
3. Giao thức chỉ chấp nhận các token đã đặc tả. Tự đoán nghĩa sẽ che lỗi định dạng, lỗi nối luồng hoặc sai interactor. Giữ nguyên dữ liệu trong log và dừng.
4. Có thể log vô tình flush `cout` qua stream tie. Đối chiếu bản log bật/tắt với cùng dữ liệu, kiểm tra flush ngay sau truy vấn và tách tác động của log khỏi kênh giao thức.
5. Dòng trống và dòng có hai token bị từ chối khi phân tích; `-1` làm dừng ngay; EOF làm lần đọc thất bại và dừng. Không trường hợp nào được dùng một phản hồi cũ để gửi tiếp truy vấn.

## 11. Checklist trước khi nộp

- [ ] `stdout` chỉ chứa thông điệp đúng giao thức.
- [ ] Mỗi thông điệp có đủ ký tự phân cách và flush theo yêu cầu.
- [ ] Lỗi đọc, lỗi ghi và tín hiệu dừng được xử lý ngay.
- [ ] Số câu hỏi được đếm độc lập với việc bật log.
- [ ] Không đọc thêm sau điểm kết thúc mà đề quy định.
- [ ] Khi chạy cục bộ, runner tách kênh log khỏi kênh trao đổi.
- [ ] Đã kiểm tra lại khi log tắt và với interactor thật của bộ thử cục bộ.

**Điểm cốt lõi:** log tốt không phải log nhiều. Nó phải tách khỏi giao thức, giữ đúng dữ liệu quan sát được, đánh dấu các mốc gửi/nhận rõ ràng và giúp bạn tìm ra sự kiện đầu tiên sai.

