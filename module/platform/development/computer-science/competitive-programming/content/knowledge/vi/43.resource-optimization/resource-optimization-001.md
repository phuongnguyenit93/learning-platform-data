# Xác định nút thắt bằng đo đạc thay vì phỏng đoán

Trong lập trình thi đấu, một lời giải đúng về mặt toán học vẫn có thể vượt giới hạn thời gian hoặc bộ nhớ. Thói quen nguy hiểm là nhìn một đoạn code “có vẻ chậm” rồi sửa ngay: đổi kiểu vòng lặp, thay thư viện hoặc tự viết bộ đọc dữ liệu. Những thay đổi đó không giúp nhiều nếu phần tốn tài nguyên thật sự nằm ở nơi khác.

**Nút thắt** là phần đang chi phối tài nguyên khiến chương trình không đáp ứng yêu cầu. Muốn tối ưu có ích, hãy kết hợp phân tích ràng buộc với phép đo có kiểm soát: biết cần đo gì, đo trên dữ liệu nào, thay đổi một điều gì và kiểm tra kết quả ra sao.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, bạn có thể:

- Phân biệt giả thuyết hiệu năng với bằng chứng đo được.
- Chia chương trình thành các pha để tìm nơi tiêu thụ thời gian.
- Thiết kế dữ liệu đo có khả năng làm lộ trường hợp xấu.
- Nhận ra khi nào phải đổi thuật toán, khi nào chỉ cần giảm hệ số hằng.
- Ước lượng bộ nhớ trước khi cấp phát và kiểm tra lại sau khi sửa.
- Giữ nguyên tính đúng đắn khi tối ưu và đọc lại phản hồi của hệ thống chấm.

Bạn cần biết độ phức tạp Big-O, mảng, vòng lặp và cách đọc/ghi dữ liệu cơ bản. Ví dụ dùng C++17, nhưng quy trình đo áp dụng được cho các ngôn ngữ khác.

## 2. Bắt đầu từ giới hạn, không bắt đầu từ đồng hồ

Trước khi đo, ghi lại:

1. Kích thước lớn nhất của từng tham số.
2. Tổng kích thước qua nhiều bộ test, nếu đề có ràng buộc tổng.
3. Giới hạn thời gian, bộ nhớ và phạm vi giá trị số.
4. Những cấu trúc dữ liệu cùng tồn tại ở thời điểm dùng nhiều bộ nhớ nhất.
5. Các thao tác bị lặp lại nhiều nhất theo cách cài đặt hiện tại.

Ví dụ, nếu `n, q ≤ 200000`, một thuật toán duyệt cả mảng cho mỗi truy vấn có thể cần tới:

```text
n × q = 200000 × 200000 = 40000000000 lượt xử lý phần tử
```

Đây đã là dấu hiệu phải xem lại thuật toán. Không cần chạy hết một ca khổng lồ để chứng minh từng phép cộng đủ chậm. Hãy dùng ca nhỏ hơn để kiểm tra xu hướng và xác định đúng đoạn code thực hiện lượng công việc này.

Ngược lại, hai lời giải đều có độ phức tạp `O(n log n)` vẫn có thể chênh lệch lớn vì số lần cấp phát, cách truy cập bộ nhớ hoặc lượng dữ liệu sao chép. Phép đo giúp phân biệt các cách cài đặt cùng bậc độ phức tạp.

Không có quy tắc phổ quát như “mỗi giây luôn chạy được một số cố định phép toán”. Phép toán số nguyên, truy cập ngẫu nhiên, cấp phát và thao tác chuỗi có chi phí khác nhau; máy chấm và giới hạn của từng ngôn ngữ cũng khác nhau.

## 3. Xác định triệu chứng trước khi chọn phép đo

| Phản hồi hoặc triệu chứng | Điều cần kiểm tra trước |
|---|---|
| Time Limit Exceeded (TLE) | Lượng công việc, vòng lặp không dừng, thời gian từng pha, dữ liệu xấu |
| Memory Limit Exceeded (MLE) | Đỉnh bộ nhớ, kích thước cấp phát, bản sao, dung lượng dự phòng, ngăn xếp |
| Runtime Error (RE) | Vượt chỉ số, đệ quy quá sâu, cấp phát thất bại, phép toán không hợp lệ |
| Wrong Answer (WA) sau tối ưu | Bất biến bị phá, sai chỉ số, tràn số, dữ liệu bị sửa ngoài ý muốn |
| Chạy nhanh trên mẫu nhưng chậm ở test lớn | Mẫu chưa kích hoạt đường chạy tốn kém hoặc chưa đủ lớn |

Phản hồi của hệ thống chấm là triệu chứng, không phải bản đồ chỉ ra dòng code có lỗi. Cũng không nên hiểu thứ tự các lỗi là tuyệt đối: chương trình có thể dừng do lỗi bộ nhớ trước khi chạm giới hạn thời gian.

Nếu kết quả đang sai, cần có một bản đúng để đối chiếu trước khi đánh giá tốc độ. Một chương trình bỏ qua nửa số truy vấn có thể rất nhanh nhưng không phải một cải tiến hợp lệ.

## 4. Lập giả thuyết có thể kiểm chứng

Một giả thuyết tốt phải đi kèm dự đoán quan sát được.

| Giả thuyết | Phép đo phù hợp | Dấu hiệu ủng hộ |
|---|---|---|
| Mỗi truy vấn đang quét lại quá nhiều phần tử | Đo riêng pha truy vấn; tăng `n`, giữ `q` | Thời gian truy vấn tăng gần theo `n` |
| Đọc dữ liệu chiếm phần lớn tổng thời gian | Tách pha đọc khỏi pha tính | Pha đọc chiếm tỉ lệ lớn trên cùng đầu vào |
| Mỗi lần gọi hàm tạo một bản sao mảng | Xem chữ ký hàm, đo số lần gọi và bộ nhớ | Có tham số truyền theo giá trị; chi phí tăng theo kích thước mảng |
| Thuật toán dùng quá nhiều bộ nhớ cùng lúc | Ước lượng các vùng sống đồng thời, đo đỉnh bộ nhớ | Đỉnh gần hoặc vượt giới hạn dù kích thước cuối cùng nhỏ |
| Một nhánh hiếm làm thuật toán chậm | Tạo dữ liệu buộc đi qua nhánh đó | Ca ngẫu nhiên nhanh nhưng ca có cấu trúc chậm rõ |

Một phép đo không đủ để kết luận nguyên nhân nếu nhiều yếu tố cùng thay đổi. Chẳng hạn, đổi cấu trúc dữ liệu, đổi trình biên dịch và đổi bộ test trong một lần sẽ làm mất khả năng quy kết cải thiện cho một thay đổi cụ thể.

## 5. Đo từ tổng thể đến từng pha

### 5.1. Phân rã theo công việc thực sự

Một chương trình xử lý truy vấn thường có các pha:

```text
Đọc đầu vào → Tiền xử lý → Trả lời truy vấn → Ghi kết quả
```

Đo tổng thời gian trước, rồi đo từng pha nếu tổng chưa đạt yêu cầu. Chỉ đặt đồng hồ sâu hơn bên trong pha đang chi phối; không cần bọc mọi dòng code bằng phép đo.

Các mốc đo phải khớp với cấu trúc chương trình. Nếu chương trình vừa đọc vừa trả lời truy vấn thì thời gian của vòng lặp đó gồm cả hai công việc. Không được gọi nó là “thời gian tính toán thuần” khi chưa tách được chi phí đọc.

### 5.2. Ví dụ đo bằng đồng hồ đơn điệu

`std::chrono::steady_clock` phù hợp để đo khoảng thời gian vì không bị điều chỉnh theo đồng hồ lịch. Ví dụ tối thiểu:

```cpp
#include <chrono>
#include <iostream>

using Clock = std::chrono::steady_clock;

auto begin = Clock::now();

// Đoạn công việc cần đo.
// Kết quả phải được dùng hoặc kiểm tra sau đó.

auto end = Clock::now();
double milliseconds =
    std::chrono::duration<double, std::milli>(end - begin).count();

std::cerr << "solve_ms=" << milliseconds << '\n';
```

Đây là đoạn mã đặt trong hàm, không phải chương trình độc lập. Nó đo thời gian trôi qua, gồm cả thời gian tiến trình bị hệ điều hành tạm ngừng. Thời gian CPU và thời gian trôi qua là hai đại lượng khác nhau; hãy ghi rõ bạn đang đọc đại lượng nào.

Lưu ý khi đo:

- Không in nhật ký bên trong vòng lặp nóng; việc ghi nhật ký có thể trở thành nút thắt mới.
- Nếu một đoạn quá ngắn để đo ổn định, đo nhiều lần trong điều kiện kiểm soát rồi xem xu hướng. Không lặp tùy tiện một hàm làm thay đổi dữ liệu.
- Kết quả tính toán phải thực sự được sử dụng. Trình biên dịch có thể loại bỏ công việc không ảnh hưởng đến hành vi quan sát được.
- Không đưa thông tin chẩn đoán vào `stdout`, nơi hệ thống chấm mong nhận đáp án. Dùng cờ biên dịch như `LOCAL` để tắt chẩn đoán khi nộp.
- Thời gian đo bên trong chương trình không tự bao gồm toàn bộ khởi động, kết thúc tiến trình hay các chi phí ngoài khoảng đặt mốc.

Nếu pha ghi kết quả cần được đo tới lúc bộ đệm của luồng được đẩy ra, hãy `flush` tại cuối pha đo. Điều này không có nghĩa là nên `flush` sau từng dòng trong chương trình chính.

### 5.3. Đừng để công cụ đo làm sai thí nghiệm

Chạy cùng trình biên dịch, cùng chế độ tối ưu và cùng môi trường khi so sánh hai phiên bản. Một bản dựng có bộ kiểm tra lỗi bộ nhớ phù hợp để tìm lỗi, nhưng không nên đem thời gian của nó so trực tiếp với bản tối ưu không có bộ kiểm tra đó.

Khi máy đang bận, một lần chạy chậm bất thường chưa chứng minh thuật toán có vấn đề. Với mỗi ca:

1. Chạy lặp lại vài lần, chẳng hạn 5 lần.
2. Ghi các kết quả, lấy trung vị để giảm ảnh hưởng của lần bất thường.
3. Quan sát cả độ dao động, không chỉ một con số đẹp nhất.
4. Nếu hai phiên bản chỉ khác nhau nhỏ hơn mức dao động, chưa nên kết luận phiên bản nào nhanh hơn.

Với chương trình rất ngắn, chi phí khởi động và bộ đệm có thể chi phối. Với chương trình dài, cách truy cập dữ liệu có thể làm kết quả thay đổi theo hình dạng đầu vào. Đo lặp trên một ca không thay thế được việc chọn nhiều loại ca.

## 6. Chọn dữ liệu làm lộ nút thắt

Một bộ dữ liệu đo nên có mục đích rõ ràng.

| Nhóm dữ liệu | Mục đích |
|---|---|
| Rất nhỏ, biết đáp án | Kiểm tra tính đúng và công cụ đo |
| Kích thước tăng dần | Quan sát tốc độ tăng chi phí |
| Kích thước tối đa hợp lệ | Kiểm tra khả năng đáp ứng giới hạn |
| Có cấu trúc bất lợi | Kích hoạt đường chạy xấu của thuật toán |
| Nhiều test nhỏ | Phát hiện chi phí khởi tạo, cấp phát hoặc xóa dữ liệu lặp lại |
| Giá trị biên | Kiểm tra tràn số, số âm, khóa trùng, miền giá trị lớn |

“Ngẫu nhiên” không đồng nghĩa với “khó nhất”. Ví dụ:

- Với truy vấn tổng đoạn bằng cách duyệt, các đoạn dài tốn nhiều thời gian hơn các đoạn một phần tử.
- Với đồ thị dùng danh sách kề, số cạnh ảnh hưởng đến thời gian duyệt; chỉ tăng số đỉnh chưa chắc đủ.
- Với đệ quy trên cây, cây dây làm sâu ngăn xếp hơn cây cân bằng.
- Với cấu trúc có nhiều khóa trùng, dữ liệu toàn khác nhau có thể bỏ sót một đường chạy quan trọng.

Nếu dùng bộ sinh ngẫu nhiên, lưu hạt giống và thông số sinh để tái tạo đúng đầu vào. Sinh dữ liệu trước khi đo chương trình cần đánh giá; đừng vô tình tính cả thời gian tạo test vào thời gian giải bài.

### Đọc tốc độ tăng một cách thận trọng

Khi tăng kích thước gấp đôi, các mô hình lý tưởng thường cho xu hướng:

| Mô hình | Tỉ lệ chi phí xấp xỉ |
|---|---|
| `O(n)` | Gấp 2 |
| `O(n log n)` | Hơi lớn hơn 2 với kích thước đủ lớn |
| `O(n²)` | Gấp 4 |

Đây là bằng chứng hỗ trợ, không phải chứng minh độ phức tạp từ vài số đo. Chi phí cố định, bộ đệm và dữ liệu đầu vào có thể làm tỉ lệ lệch đi.

Với thuật toán `O(nq)`, phải nói rõ tăng biến nào. Tăng cả `n` và `q` gấp đôi có thể làm phần quét tăng khoảng 4 lần; chỉ tăng `q` thì phần đó tăng khoảng 2 lần.

## 7. Ví dụ xuyên suốt: truy vấn tổng đoạn trên mảng tĩnh

### 7.1. Đề bài

Cho mảng `a[1..n]` và `q` truy vấn. Mỗi truy vấn gồm `l, r`, yêu cầu in tổng `a[l] + ... + a[r]`.

Ràng buộc giả định của ví dụ:

- `1 ≤ n, q ≤ 200000`.
- `-10^9 ≤ a[i] ≤ 10^9`.
- `1 ≤ l ≤ r ≤ n`.
- Mảng không thay đổi giữa các truy vấn.
- Giới hạn minh họa: 2 giây và 256 MiB.

Định dạng đầu vào: dòng đầu là `n q`, tiếp theo là `n` phần tử, sau đó là `q` cặp `l r`. Mỗi đáp án nằm trên một dòng.

Ví dụ:

```text
Input
6 3
3 -2 7 1 -4 5
2 5
1 6
4 4

Output
2
10
1
```

### 7.2. Giả thuyết đầu tiên

Lời giải trực tiếp:

```cpp
long long sum = 0;
for (int i = l; i <= r; ++i) {
    sum += a[i];
}
```

Chi phí một truy vấn là độ dài đoạn; trường hợp xấu của toàn bộ truy vấn là `O(nq)`. Có thể dùng cách này làm lời giải đối chiếu cho test nhỏ, nhưng không phù hợp với trường hợp nhiều đoạn dài ở giới hạn lớn.

Giả thuyết cần kiểm tra: **phần quét lại mảng chi phối thời gian, không phải phần đọc dữ liệu**.

### 7.3. Cách đọc bảng đo

Bảng sau là **số liệu giả định để luyện diễn giải, không phải kết quả benchmark đã chạy**. Các dòng dùng cùng một bộ dữ liệu cố định với `n = q = 50000`, có nhiều đoạn dài; các cột không tính một số chi phí ngoài phạm vi đặt mốc.

| Phiên bản | Đọc | Tiền xử lý | Truy vấn | Ghi | Tổng các pha |
|---|---:|---:|---:|---:|---:|
| A: quét trực tiếp, I/O ban đầu | 90 ms | 0 ms | 1820 ms | 35 ms | 1945 ms |
| B: chỉ đổi sang I/O nhanh | 30 ms | 0 ms | 1820 ms | 20 ms | 1870 ms |
| C: giữ I/O của B, dùng tổng tiền tố | 30 ms | 1 ms | 2 ms | 20 ms | 53 ms |

Từ A sang B, tổng giảm 75 ms, khoảng 3,9%. I/O thực sự nhanh hơn nhưng chưa xử lý phần chi phối.

Từ B sang C, chi phí truy vấn giảm mạnh vì lượng công việc thay đổi. Không nên diễn giải bảng này thành “tổng tiền tố luôn nhanh hơn đúng một hệ số cố định” hay “C chắc chắn được chấp nhận”. Còn phải kiểm tra kích thước tối đa, đáp án và môi trường chấm.

Khi chuyển từ B sang C, phần đọc và ghi trở thành phần lớn của tổng mới. **Nút thắt có thể dịch chuyển sau mỗi cải tiến.**

### 7.4. Thay đổi thuật toán dựa trên phần việc lặp lại

Vì mảng tĩnh, đặt:

```text
pref[0] = 0
pref[i] = pref[i - 1] + a[i]
sum(l, r) = pref[r] - pref[l - 1]
```

Các phần tử trước vị trí `l` xuất hiện trong cả hai tổng nên bị triệt tiêu. Phần còn lại đúng là đoạn `[l, r]`.

Với ví dụ trên:

```text
i        0  1  2  3  4  5   6
pref[i]  0  3  1  8  9  5  10

sum(2, 5) = pref[5] - pref[1] = 5 - 3 = 2
```

Tiền xử lý mất `O(n)`, mỗi truy vấn mất `O(1)`, tổng `O(n + q)`. Tổng tuyệt đối có thể lên đến `2 × 10^14`, nên kiểu số nguyên 32 bit không đủ; ví dụ dùng `long long`.

Điều kiện “mảng không thay đổi” là quan trọng. Nếu đề có cập nhật, không thể giữ nguyên lời giải này mà vẫn coi mọi truy vấn đúng.

### 7.5. Chương trình có các mốc đo rõ ràng

Phiên bản dưới đây cố ý lưu truy vấn và đáp án để tách bốn pha. Đây là một lựa chọn tổ chức phục vụ đo đạc, không phải yêu cầu bắt buộc của bài toán.

```cpp
#include <chrono>
#include <iostream>
#include <vector>

struct Query {
    int l, r;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

#ifdef LOCAL
    using Clock = std::chrono::steady_clock;
    const auto t0 = Clock::now();
#endif

    int n, q;
    if (!(std::cin >> n >> q)) return 0;

    std::vector<long long> a(n + 1);
    for (int i = 1; i <= n; ++i) std::cin >> a[i];

    std::vector<Query> queries(q);
    for (auto& query : queries) {
        std::cin >> query.l >> query.r;
    }

#ifdef LOCAL
    const auto t1 = Clock::now();
#endif

    std::vector<long long> pref(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        pref[i] = pref[i - 1] + a[i];
    }

#ifdef LOCAL
    const auto t2 = Clock::now();
#endif

    std::vector<long long> answers(q);
    for (int i = 0; i < q; ++i) {
        answers[i] =
            pref[queries[i].r] - pref[queries[i].l - 1];
    }

#ifdef LOCAL
    const auto t3 = Clock::now();
#endif

    for (long long answer : answers) {
        std::cout << answer << '\n';
    }

#ifdef LOCAL
    std::cout.flush();
    const auto t4 = Clock::now();

    auto ms = [](Clock::time_point from, Clock::time_point to) {
        return std::chrono::duration<double, std::milli>(
            to - from).count();
    };

    std::cerr << "read_ms=" << ms(t0, t1) << '\n'
              << "preprocess_ms=" << ms(t1, t2) << '\n'
              << "query_ms=" << ms(t2, t3) << '\n'
              << "write_ms=" << ms(t3, t4) << '\n'
              << "total_ms=" << ms(t0, t4) << '\n';
#endif
}
```

Cách hiểu các mốc:

- Pha đọc gồm cả cấp phát mảng đầu vào và truy vấn.
- Pha tiền xử lý gồm cấp phát và xây dựng `pref`.
- Pha truy vấn gồm cấp phát và ghi mảng đáp án.
- Pha ghi trong bản `LOCAL` gồm việc đẩy bộ đệm `cout` ở cuối.
- Tổng không gồm toàn bộ thời gian khởi động và hủy các đối tượng sau mốc cuối.

Đây là cách đặt tên trung thực theo công việc nằm giữa hai mốc. Nếu cần biết riêng chi phí cấp phát, hãy đo sâu hơn sau khi xác nhận pha tương ứng đáng quan tâm.

Khi đo, nên chuyển đầu vào và đầu ra qua tệp hoặc một đích nhất quán, không in hàng trăm nghìn dòng lên cửa sổ terminal. Terminal có thể làm pha ghi chậm hơn nhiều so với việc xuất vào tệp.

Khi nộp bài, không định nghĩa `LOCAL`; các mốc đo và nhật ký trong ví dụ sẽ bị loại khỏi bản biên dịch. Vẫn phải chạy kiểm tra đáp án trên chính bản nộp cuối cùng.

## 8. Đo bộ nhớ: nhìn đỉnh, không chỉ kích thước cuối

Đồng hồ thời gian không đo bộ nhớ. Muốn tìm nút thắt bộ nhớ, dùng hai lớp thông tin:

1. **Ước lượng từ cấu trúc dữ liệu:** số phần tử nhân kích thước phần tử, xét những vùng cùng sống.
2. **Quan sát đỉnh dùng bộ nhớ:** từ công cụ của môi trường chạy hoặc số liệu hệ thống chấm cung cấp, sau khi hiểu định nghĩa đại lượng đó.

Trong chương trình minh họa, phần dữ liệu chính xấp xỉ:

```text
a        : (n + 1) × sizeof(long long)
pref     : (n + 1) × sizeof(long long)
queries  : q × sizeof(Query)
answers  : q × sizeof(long long)
```

Nếu `long long` là 8 byte và `Query` là 8 byte trong môi trường đang dùng, với `n = q = 200000`, tổng phần tử của bốn mảng là 6400016 byte, khoảng 6,10 MiB. Đây chưa phải toàn bộ bộ nhớ tiến trình: còn thông tin quản lý, thư viện, ngăn xếp và các vùng khác.

Những nguồn đội bộ nhớ thường bị bỏ sót:

- `vector` có dung lượng dự phòng lớn hơn số phần tử đang dùng.
- Bản sao tạm thời khi truyền hoặc trả dữ liệu theo một cách cài đặt cụ thể.
- Bảng nhiều chiều có thêm thông tin quản lý từng hàng.
- Trạng thái đệ quy còn nằm trên ngăn xếp.
- Hai phiên bản dữ liệu cùng tồn tại trong lúc chuyển đổi.
- Dữ liệu từ test trước chưa được giải phóng hoặc vẫn giữ dung lượng.

Số đo “đỉnh bộ nhớ tiến trình” thường không chỉ đếm các mảng bạn tạo; cách tính cụ thể tùy công cụ. Đỉnh cũng không nhất thiết giảm sau khi một biến ra khỏi phạm vi vì bộ cấp phát có thể giữ lại vùng đã cấp. Không lấy hiệu hai số đỉnh để kết luận chắc chắn một hàm đã cấp phát bao nhiêu.

### Đổi cách tổ chức khi bộ nhớ thực sự là nút thắt

Trong bài tổng đoạn, có thể xây `pref` ngay lúc đọc từng phần tử. Sau đó đọc từng truy vấn, tính và in đáp án ngay. Cách này không cần giữ `a`, `queries` và `answers`, bộ nhớ phụ chủ yếu còn `O(n)`.

Đánh đổi: các pha đọc, tính và ghi bị đan xen, nên không còn áp dụng nguyên cách tách mốc của chương trình trên. Hãy đo tổng ở phiên bản mới; nếu cần tách pha, thiết kế phép đo phù hợp với cấu trúc mới.

Không giảm bộ nhớ một cách mù quáng: lưu kết quả có thể thuận tiện, hoặc cần thiết nếu thứ tự xử lý khác thứ tự xuất. Phải dựa vào yêu cầu bài toán và giới hạn thực tế.

## 9. Chọn thay đổi có sức ảnh hưởng lớn nhất

Giả sử một pha chiếm tỉ lệ `p` của tổng thời gian và bạn làm pha đó nhanh hơn `s` lần. Nếu các phần khác giữ nguyên, hệ số tăng tốc toàn chương trình là:

```text
speedup = 1 / ((1 - p) + p / s)
```

Ví dụ, pha truy vấn chiếm 80%, được làm nhanh gấp 10 lần:

```text
speedup = 1 / (0,2 + 0,8 / 10) ≈ 3,57
```

Toàn chương trình không nhanh gấp 10 vì vẫn còn 20% chưa thay đổi.

Ngược lại, nếu một phần chỉ chiếm 5%, kể cả xóa bỏ hoàn toàn phần đó, mức tăng tốc tối đa theo mô hình này cũng chỉ khoảng `1 / 0,95 ≈ 1,053` lần. Vì vậy, rút ngắn một dòng code nhìn phức tạp chưa chắc là việc đáng làm.

Ưu tiên thường hợp lý:

1. Loại bỏ lượng công việc không cần thiết hoặc đổi thuật toán sai bậc.
2. Giảm số lần truy cập/cấp phát/sao chép trong pha đang chi phối.
3. Chọn cấu trúc dữ liệu phù hợp hơn với mẫu truy cập.
4. Tối ưu I/O nếu phép đo cho thấy nó đáng kể.
5. Chỉ thực hiện tinh chỉnh nhỏ khi cần và có bằng chứng ổn định.

Đây không phải thứ tự bất biến. Nếu ngay từ đầu I/O chiếm phần lớn và thuật toán đã tối ưu, hãy xử lý I/O trước.

## 10. Giữ tính đúng trong vòng lặp tối ưu

Mỗi cải tiến cần được coi là một thí nghiệm có điều kiện chấp nhận:

```text
Bản đúng ban đầu
    ↓
Một giả thuyết + một thay đổi
    ↓
So sánh đáp án
    ↓
Đo cùng bộ test, cùng môi trường
    ↓
Giữ thay đổi nếu đúng và có ích
    ↓
Đo lại để tìm nút thắt mới
```

### Tự tạo ca kiểm thử

Với bài tổng đoạn, nên có ít nhất:

- `n = 1`, truy vấn đúng phần tử duy nhất.
- Truy vấn `[1, n]`, `[1, 1]`, `[n, n]`.
- Mảng toàn 0, toàn âm, có cả âm và dương.
- Giá trị lớn để phát hiện việc dùng nhầm `int`.
- Nhiều truy vấn lặp lại một đoạn dài.
- Test nhỏ ngẫu nhiên, so từng đáp án với lời giải quét trực tiếp.

So sánh toàn bộ đáp án trên các test đúng đắn, không chỉ một mã kiểm tổng hợp có thể bị trùng. Tách ca nhỏ phục vụ đối chiếu khỏi ca lớn phục vụ đo thời gian; không cần ép lời giải vét cạn chạy hết test lớn.

Nếu một thay đổi làm WA, quay lại bản đúng và kiểm tra bất biến đã thay đổi. Đừng tiếp tục chồng thêm tối ưu lên một bản chưa xác định được tính đúng.

### Đọc kết quả hệ thống chấm sau khi nộp

- **Accepted:** lời giải vượt các test của lần chấm đó; ghi nhận thời gian và bộ nhớ cùng môi trường liên quan.
- **TLE:** xem lại ca xấu, tổng ràng buộc và sự khác biệt giữa môi trường đo với môi trường chấm.
- **MLE:** kiểm tra đỉnh cấp phát trên test lớn hoặc khi có nhiều test; đừng chỉ đổi vòng lặp.
- **WA/RE mới xuất hiện:** ưu tiên tìm sai lệch do tối ưu trước khi tiếp tục đo tốc độ.

Thời gian của hai lần nộp rất gần nhau không đủ chứng minh một tinh chỉnh tốt hơn. Điểm quan trọng là có lời giải đúng, đủ khoảng an toàn với giới hạn và không làm code khó kiểm soát không cần thiết.

## 11. Nhật ký thí nghiệm ngắn nhưng tái hiện được

Mỗi lần so sánh nên lưu các thông tin sau ở nơi bạn quản lý bài giải:

| Mục | Ví dụ cần ghi |
|---|---|
| Phiên bản | Quét trực tiếp hoặc tổng tiền tố |
| Thay đổi duy nhất | Đổi cách trả lời truy vấn |
| Công cụ xây dựng | Trình biên dịch, phiên bản, chế độ tối ưu |
| Dữ liệu | `n`, `q`, mẫu sinh, hạt giống nếu có |
| Kiểm tra đáp án | Các ca đã so khớp với bản đối chiếu |
| Thời gian | Các lần chạy, trung vị, pha chi phối |
| Bộ nhớ | Ước lượng và số đỉnh đo được nếu có |
| Kết luận | Giữ, bỏ hoặc cần đo thêm |

Một kết luận tốt là: “Trên các ca đoạn dài cùng kích thước, pha truy vấn chiếm phần lớn; tổng tiền tố giảm số lần duyệt và vẫn khớp bản đối chiếu.” Một kết luận yếu là: “Code này trông tối ưu hơn.”

## 12. Bài tập tự kiểm tra

### Đề bài

**Câu 1.** Một chương trình có trung vị tổng thời gian 1000 ms: đọc 100 ms, tiền xử lý 50 ms, xử lý 800 ms, ghi 50 ms. Có hai phương án độc lập:

- A: làm pha đọc nhanh gấp đôi.
- B: làm pha xử lý nhanh gấp đôi.

Giả sử các phần khác không đổi, phương án nào có ích hơn và tổng mới là bao nhiêu?

**Câu 2.** Bản mới mất 192 ms, bản cũ mất 200 ms trong một lần chạy. Khi chạy lại nhiều lần, cả hai đều dao động trong khoảng 185–215 ms. Bạn đã có đủ bằng chứng để kết luận bản mới nhanh hơn chưa? Nêu bước tiếp theo.

**Câu 3.** Một chương trình giữ hai ma trận, mỗi ma trận có `3000 × 3000` số nguyên 8 byte. Chỉ tính phần tử, tổng bộ nhớ là bao nhiêu byte và khoảng bao nhiêu MiB? Giới hạn 128 MiB có đủ không?

**Câu 4.** Sau khi tối ưu truy vấn, chương trình tổng đoạn dùng phần lớn thời gian cho đọc và ghi. Bạn có nên kết luận việc đổi thuật toán không có ích không? Nếu đề thêm cập nhật mảng, điều gì phải xem lại?

### Tự đối chiếu

**Câu 1.** A cho tổng `50 + 50 + 800 + 50 = 950 ms`. B cho tổng `100 + 50 + 400 + 50 = 600 ms`. B có ích hơn vì tác động vào phần chi phối.

**Câu 2.** Chưa đủ. Mức chênh 8 ms nhỏ hơn độ dao động đang thấy. Cần dùng cùng dữ liệu, cùng cấu hình, chạy lặp và quan sát trung vị/độ phân tán; nếu vẫn không phân biệt được thì chưa khẳng định cải thiện.

**Câu 3.** Tổng là `2 × 3000 × 3000 × 8 = 144000000 byte`, khoảng `137,33 MiB`. Đã vượt 128 MiB ngay cả trước khi tính chi phí khác.

**Câu 4.** Không. Nút thắt dịch chuyển là điều bình thường sau khi giảm mạnh phần truy vấn. Nếu thêm cập nhật, phải xem lại tính đúng và chi phí duy trì tổng tiền tố, không được áp dụng nguyên công thức với mảng tiền tố đã cũ.

## 13. Checklist trước khi chốt một tối ưu

- [ ] Tôi đã kiểm tra ràng buộc lớn nhất và tổng qua nhiều test.
- [ ] Tôi có giả thuyết cụ thể về phần chi phối tài nguyên.
- [ ] Dữ liệu đo có cả ca lớn và ca bất lợi có cấu trúc.
- [ ] Tôi so sánh cùng đầu vào, cấu hình và điều kiện xuất dữ liệu.
- [ ] Tôi không để nhật ký hoặc công cụ kiểm lỗi làm méo phép so sánh.
- [ ] Tôi đã đối chiếu đáp án sau từng thay đổi.
- [ ] Tôi phân biệt thời gian từng pha, thời gian toàn tiến trình và đỉnh bộ nhớ.
- [ ] Tôi có bằng chứng đủ rõ để giữ thay đổi, không chỉ một lần chạy may mắn.
- [ ] Bản nộp cuối đã tắt chẩn đoán và được kiểm tra lại.

**Điểm cốt lõi:** phân tích cho biết lượng công việc có hợp lý không; đo đạc cho biết chương trình đang tốn tài nguyên ở đâu. Tối ưu tốt là thay đổi đúng phần, giữ nguyên đáp án và chứng minh được lợi ích trên dữ liệu phù hợp.
