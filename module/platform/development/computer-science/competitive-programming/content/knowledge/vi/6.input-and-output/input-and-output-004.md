# Quản lý bộ đệm và tránh thao tác flush không cần thiết

Một chương trình in rất nhiều kết quả có thể chậm vì yêu cầu đẩy dữ liệu đi sau từng dòng. Ngược lại, trong bài tương tác, chương trình có thể chờ mãi nếu đã tạo câu hỏi nhưng chưa đẩy nó tới bên chấm trước khi đọc phản hồi.

Vấn đề không phải luôn bật hoặc luôn tắt flush. Cần hiểu lúc nào dữ liệu được giữ trong bộ đệm, khi nào bên nhận phải nhìn thấy nó và thao tác nào đang gây đồng bộ không cần thiết. Bài học này dùng C++17 để minh họa các lựa chọn phổ biến.

Sau bài học, bạn cần có khả năng:

- Phân biệt ghi ký tự xuống dòng với yêu cầu flush bộ đệm.
- Hiểu tác dụng riêng của `sync_with_stdio(false)` và `cin.tie(nullptr)`.
- Xuất nhiều kết quả theo cách phù hợp cho bài thông thường mà không tạo thêm flush mỗi dòng.
- Flush đúng điểm trong giao thức tương tác.
- Kiểm tra cả thời gian, bộ nhớ và tính toàn vẹn khi gom kết quả thành chuỗi hoặc thành khối.

## 1. Bộ đệm giải quyết vấn đề gì?

Một câu lệnh như:

```cpp
cout << value;
```

không có nghĩa là chương trình phải thực hiện ngay một thao tác truyền riêng cho từng ký tự tới nơi nhận cuối cùng. Luồng có thể giữ dữ liệu trong một vùng nhớ đệm rồi chuyển đi theo khối.

Có thể hình dung đường đi:

```text
Giá trị trong chương trình
        ↓ định dạng thành ký tự
Bộ đệm của thư viện nhập xuất
        ↓ chuyển dữ liệu khi cần
Hệ điều hành, tệp hoặc đường ống
        ↓
Chương trình chấm hoặc nơi nhận
```

Chi tiết triển khai thay đổi theo môi trường, nhưng ý tưởng chính là gom nhiều thao tác nhỏ để giảm chi phí truyền và đồng bộ.

Ở phía nhập, thư viện cũng có thể đọc trước một khối ký tự rồi phục vụ nhiều lần đọc token từ bộ đệm. Không phải mỗi phép `cin >> x` đều tương ứng đúng một lần đọc từ hệ điều hành.

## 2. Flush là một yêu cầu đẩy dữ liệu đang chờ

Với luồng xuất, flush yêu cầu đồng bộ bộ đệm của luồng với nơi nhận ở tầng tiếp theo theo cơ chế của luồng đó.

Flush không có nghĩa là:

- Thuật toán của bên nhận đã xử lý xong dữ liệu.
- Dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ vật lý.
- Mỗi lần flush chắc chắn tương ứng đúng một lời gọi hệ thống.

Trong bài thi, điều cần quan tâm thường là dữ liệu đang chờ có được chuyển khỏi bộ đệm xuất để bên chấm có thể nhận hay chưa.

Bộ đệm có thể được đẩy đi vì nhiều nguyên nhân: đầy, một yêu cầu flush tường minh, một thao tác đồng bộ do liên kết luồng hoặc cơ chế hoàn tất luồng khi chương trình kết thúc bình thường. Không cần chèn flush ở mọi nơi chỉ để bảo đảm cuối cùng có kết quả.

## 3. `\n`, `endl` và `flush` làm những việc khác nhau

| Cách viết | Thêm xuống dòng | Yêu cầu flush tường minh |
|---|---|---|
| `cout << '\n';` | Có | Không |
| `cout << "\n";` | Có | Không |
| `cout << endl;` | Có | Có |
| `cout << flush;` | Không | Có |
| `cout.flush();` | Không | Có |

`'\n'` là nội dung cần xuất. `endl` vừa đưa ký tự xuống dòng vào luồng vừa yêu cầu flush.

Vì vậy:

```cpp
cout << answer << '\n';
```

và:

```cpp
cout << answer << endl;
```

tạo cùng dạng dòng kết quả về mặt nội dung, nhưng có hành vi đồng bộ khác nhau.

Nếu lặp `200000` lần với `endl`, bạn yêu cầu flush sau từng dòng. Bộ đệm không còn cơ hội gom nhiều dòng theo cách thông thường. Với bài không tương tác, yêu cầu này thường không mang thêm lợi ích về tính đúng.

Cũng cần phát biểu chính xác: dùng `'\n'` không yêu cầu flush tường minh, nhưng dữ liệu vẫn có thể được đẩy do bộ đệm đầy hoặc một nguyên nhân khác. Không nên suy ra rằng “có `'\n'` thì chắc chắn dữ liệu còn nằm nguyên trong bộ đệm”.

### Đừng thay bằng một cách viết khác có cùng chi phí

```cpp
cout << answer << '\n' << flush;
```

vẫn flush mỗi dòng. Tách hai thao tác không loại bỏ yêu cầu đẩy dữ liệu.

Ngoài ra, nếu bật:

```cpp
cout << unitbuf;
```

luồng được yêu cầu đồng bộ sau các thao tác xuất theo cơ chế `unitbuf`. Cờ này tiếp tục có hiệu lực cho đến khi thay đổi, chẳng hạn bằng `nounitbuf`. Khi tìm nguyên nhân flush dày, cần xem cả cấu hình của luồng chứ không chỉ tìm từ `endl`.

## 4. Hai cấu hình C++ thường đi cùng nhau nhưng có tác dụng riêng

### 4.1. `ios::sync_with_stdio(false)`

```cpp
ios::sync_with_stdio(false);
```

Lệnh này tắt cơ chế đồng bộ mặc định giữa các luồng nhập xuất chuẩn của C++ và hệ nhập xuất chuẩn của C. Nó thường giúp C++ quản lý bộ đệm độc lập và có thể cải thiện hiệu năng.

Nó không có nghĩa là:

- Tắt mọi bộ đệm.
- Tắt mọi flush.
- Bỏ liên kết giữa `cin` và `cout`.
- Bảo đảm nhanh hơn một tỉ lệ cố định trên mọi môi trường.

Nên đặt cấu hình trước các thao tác nhập xuất cần dùng. Không đổi chế độ giữa chừng rồi dựa vào một hành vi nhất quán trên mọi hệ thống.

Sau khi tắt đồng bộ, hãy dùng nhất quán một hệ nhập xuất. Trộn `cin`, `cout` với `scanf`, `printf` cho cùng dữ liệu có thể làm thứ tự nhìn thấy hoặc việc quản lý phần đã đọc trước trở nên khó kiểm soát.

Ví dụ:

```cpp
ios::sync_with_stdio(false);
cout << "A";
printf("B");
cout << "C";
```

không phải cách nên dùng để dựa vào thứ tự truyền của hai bộ đệm độc lập. Viết toàn bộ bằng một hệ đơn giản hơn việc bổ sung nhiều flush để vá sự trộn lẫn đó.

### 4.2. `cin.tie(nullptr)`

Theo cấu hình mặc định thông thường của các luồng chuẩn C++, `cin` được liên kết với `cout`. Trước thao tác đọc thích hợp, luồng nhập có thể flush luồng xuất được liên kết để lời nhắc đã in được nhìn thấy trước khi chờ nhập.

```cpp
cin.tie(nullptr);
```

bỏ liên kết đó. Với bài chấm theo lô, đầu vào đã có sẵn và không cần in lời nhắc trước mỗi token, nên việc bỏ liên kết thường phù hợp.

Hai dòng thường dùng là:

```cpp
ios::sync_with_stdio(false);
cin.tie(nullptr);
```

Chúng giải quyết hai cơ chế khác nhau. Chỉ gọi `sync_with_stdio(false)` không tự làm `cin` mất liên kết với `cout`.

### 4.3. Vì sao bỏ `endl` rồi vẫn có thể flush thường xuyên?

Xét vòng lặp xen kẽ:

```cpp
for (int i = 0; i < n; ++i) {
    cin >> x;
    cout << process(x) << '\n';
}
```

Nếu `cin` còn liên kết với `cout`, thao tác đọc tiếp theo có thể flush kết quả của vòng trước. Vì vậy, dù đã dùng `'\n'`, vẫn có thể phát sinh đồng bộ trước nhiều lần đọc.

Với bài không tương tác, có thể bỏ liên kết nếu hợp đồng cho phép, hoặc tổ chức đọc và xử lý phù hợp. Không cần lưu toàn bộ đầu vào chỉ để tránh liên kết nếu có thể dùng cấu hình luồng đúng.

## 5. Bài thông thường: để thư viện gom dữ liệu

Với bài mà toàn bộ đầu vào được cung cấp độc lập với đầu ra, bên chấm không cần nhận từng dòng ngay trước khi gửi dữ liệu kế tiếp. Khi đó, cách xuất trực tiếp bằng `'\n'` thường là lựa chọn đơn giản.

Ví dụ: cho `1 ≤ n ≤ 200000` số nguyên, mỗi số có trị tuyệt đối không quá `10⁹`; in tổng tiền tố sau mỗi phần tử.

```cpp
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    long long prefix = 0;
    for (int i = 0; i < n; ++i) {
        long long value;
        cin >> value;
        prefix += value;
        cout << prefix << '\n';
    }
}
```

Với đầu vào:

```text
3
1 2 -5
```

kết quả là:

```text
1
3
-2
```

Tổng có trị tuyệt đối không vượt `2 · 10¹⁴`, nên `long long` đủ chứa. Thuật toán dùng `O(n)` phép xử lý và bộ nhớ phụ hằng số ngoài các bộ đệm của thư viện.

Không có flush tường minh sau từng kết quả. Chương trình kết thúc bình thường qua `main`, các luồng xuất được hoàn tất theo cơ chế thông thường; không cần thêm `endl` vào mỗi dòng để bảo đảm kết quả được xuất.

Nếu chương trình bị dừng bất thường, không nên coi dữ liệu đang đệm là chắc chắn đã được chuyển hết. Đây không phải lý do để flush mọi dòng trong bài thông thường; cần sửa nguyên nhân dừng bất thường.

## 6. Gom kết quả vào một chuỗi: có lợi và có chi phí

Một lựa chọn là tạo chuỗi kết quả rồi ghi một lần:

```cpp
string output;
for (long long answer : answers) {
    output += to_string(answer);
    output.push_back('\n');
}
cout << output;
```

Cách này giảm số thao tác xuất ở mức mã của bạn, nhưng cần bộ nhớ chứa toàn bộ chuỗi. Nếu kết quả có `B` ký tự, riêng phần nội dung cần `O(B)` bộ nhớ; dung lượng dự trữ, dữ liệu đáp án đã lưu và các chuỗi tạm có thể làm bộ nhớ thực lớn hơn.

Không thể kết luận chắc chắn rằng nối chuỗi luôn nhanh hơn `cout << answer << '\n'`. `cout` đã có bộ đệm, còn `to_string` và nối chuỗi cũng có chi phí chuyển đổi và cấp phát. Cần đo trên dữ liệu phù hợp nếu phần này thực sự là nút thắt.

### 6.1. Không lưu kết quả khổng lồ chỉ để xuất một lần

Nếu có `10⁶` dòng và mỗi dòng khoảng `22` ký tự kể cả xuống dòng, nội dung đã có cỡ `22` triệu ký tự. Với giả thiết một ký tự lưu trong một byte ở môi trường đang dùng, đó là cỡ `22` MB cho nội dung, chưa kể dung lượng dư và cấu trúc khác.

Nếu bài có giới hạn bộ nhớ thấp, xuất trực tiếp có đệm hoặc ghi theo khối có thể phù hợp hơn. Không cần giữ mọi đáp án sau khi đã có thể xuất chúng, trừ khi thuật toán còn cần dùng lại.

### 6.2. Ghi theo khối có kích thước giới hạn

Có thể gom một lượng vừa phải rồi gửi sang `cout`:

```cpp
#include <string>

string output;
const size_t BLOCK_SIZE = 1u << 16;
output.reserve(BLOCK_SIZE + 64);

for (long long answer : answers) {
    output += to_string(answer);
    output.push_back('\n');

    if (output.size() >= BLOCK_SIZE) {
        cout << output;
        output.clear();
    }
}

cout << output; // Phan cuoi co the chua du mot khoi.
```

Đoạn minh họa giả sử `answers` là danh sách đã có. Nếu thuật toán tạo được từng đáp án lần lượt, có thể áp dụng cùng thao tác ngay khi tạo đáp án để không cần lưu cả danh sách.

Bộ đệm chuỗi có thể vượt ngưỡng một lượng bằng bản ghi cuối vừa thêm. Với bản ghi số có độ dài bị chặn, bộ nhớ phần chuỗi vẫn có cỡ kích thước khối. Nếu bản ghi có thể rất dài, cần tính thêm độ dài bản ghi đó.

`cout << output` gửi một khối vào luồng xuất; nó không đồng nghĩa một lệnh flush. Bạn vẫn đang cho phép bộ đệm của luồng quản lý việc truyền tiếp theo.

### 6.3. Hai lỗi làm mất kết quả

**Quên phần khối cuối.** Nếu chỉ xuất khi chuỗi đạt ngưỡng, các dòng còn lại sau vòng lặp có thể chưa được gửi. Phải xuất phần dư.

**Xóa trước khi ghi.** `output.clear()` làm chuỗi rỗng về mặt nội dung. Nó phải xảy ra sau khi nội dung đã được chuyển sang luồng. Dung lượng chuỗi có thể được giữ để tái sử dụng; điều đó không làm các ký tự cũ tiếp tục tồn tại như kết quả chưa xuất.

## 7. Bài tương tác: flush là một phần của giao thức

Trong bài tương tác, bên chấm có thể chỉ gửi phản hồi sau khi nhận câu hỏi của chương trình. Nếu câu hỏi vẫn ở bộ đệm mà chương trình đã chờ đọc, hai bên có thể cùng chờ nhau.

Giả sử giao thức của một bài cụ thể quy định câu hỏi có dạng `? i`, rồi trả về một số. Một đoạn giao tiếp có thể là:

```cpp
cout << "? " << index << '\n';
cout.flush();

long long reply;
if (!(cin >> reply)) {
    return 0;
}
```

Cần flush **sau khi tạo đầy đủ câu hỏi và trước khi chờ phản hồi**.

Cũng có thể viết:

```cpp
cout << "? " << index << endl;
```

Trong trường hợp này, flush đi kèm `endl` có mục đích cụ thể: chuyển câu hỏi để bên chấm tiếp tục giao thức.

### 7.1. Xuống dòng có thể là cần nhưng chưa đủ

Giao thức có thể yêu cầu mỗi câu hỏi kết thúc bằng xuống dòng. Dùng `'\n'` tạo đúng nội dung, nhưng sau khi bỏ liên kết `cin` với `cout`, không nên dựa vào lần đọc tiếp theo để đẩy câu hỏi ra. Hãy flush tường minh ở điểm giao tiếp cần thiết.

### 7.2. Flush sau khi đọc phản hồi là quá muộn

```cpp
cout << "? " << index << '\n';
cin >> reply;
cout.flush();
```

Nếu câu hỏi chưa được bên chấm nhận, phép đọc có thể không hoàn tất để chương trình đi tới dòng flush. Thứ tự thao tác là một phần của tính đúng.

### 7.3. Không flush từng mảnh của một câu hỏi

Thường không cần:

```cpp
cout << "? " << flush;
cout << index << flush;
cout << '\n' << flush;
```

Nếu giao thức yêu cầu một câu hỏi hoàn chỉnh theo dòng, tạo đủ dòng rồi flush một lần. Vừa tránh đồng bộ thừa vừa giữ rõ ranh giới thông điệp.

Mỗi bài tương tác còn có quy tắc riêng về số truy vấn, phản hồi lỗi và định dạng kết thúc. Không tự coi một giá trị như `-1` là lỗi nếu giao thức không quy định; nó có thể là dữ liệu hợp lệ trong bài khác.

## 8. Flush không phải cách làm sạch phần nhập

Một nhầm lẫn phổ biến là dùng ý tưởng “flush” để bỏ ký tự xuống dòng còn lại sau khi đọc số.

`cout.flush()` xử lý phần xuất. Nó không lấy ký tự nào khỏi `cin`, không bỏ token sai và không chuẩn bị sẵn dòng tiếp theo cho `getline`.

Nếu định dạng cho phép bỏ phần còn lại của một dòng số trước khi đọc dòng kế tiếp, cần dùng thao tác tiêu thụ dữ liệu nhập phù hợp, ví dụ:

```cpp
cin.ignore(numeric_limits<streamsize>::max(), '\n');
```

Chỉ làm như vậy khi phần còn lại của dòng thực sự được phép bỏ. Không dùng các cách như `fflush(stdin)` như một giải pháp chuẩn, di động cho việc bỏ dữ liệu nhập.

Tương tự, `sync_with_stdio(false)` là cấu hình quan hệ đồng bộ giữa hai hệ nhập xuất, không phải lệnh xóa bộ đệm nhập hay khôi phục một phép đọc đã thất bại.

## 9. Dữ liệu gỡ lỗi cũng có thể gây chậm

In một dòng trạng thái trong mỗi lần lặp có thể tạo lượng xuất lớn hơn nhiều so với đáp án. Chuyển toàn bộ sang luồng lỗi không làm chi phí biến mất.

`cerr` được dùng cho thông báo lỗi và có cách đồng bộ hướng tới việc đưa thông báo ra sớm. Ghi dày vào đó vẫn có thể làm chương trình chậm hoặc gây tác động khác tùy môi trường nhận dữ liệu.

Trong lúc tự thử, có thể giới hạn gỡ lỗi bằng điều kiện biên dịch:

```cpp
#ifdef LOCAL
cerr << "processed = " << count << '\n';
#endif
```

Khi nộp, không để các dòng gỡ lỗi lẫn vào kết quả chuẩn. Cũng không dựa vào việc bên chấm chắc chắn bỏ qua mọi lượng dữ liệu trên luồng lỗi để cho phép xuất không giới hạn.

Nếu chỉ cần kiểm tra tiến độ, có thể giảm tần suất ghi trong môi trường tự thử. Với bài tương tác, các thông báo không thuộc giao thức trên luồng kết quả có thể làm hỏng giao tiếp ngay cả khi thuật toán chính đúng.

## 10. Đo hiệu năng mà không làm sai phép so sánh

Nếu nghi ngờ flush là nút thắt, hãy so sánh các phiên bản có cùng kết quả và cùng khối lượng dữ liệu:

1. Giữ nguyên thuật toán, đầu vào, số dòng và định dạng.
2. Chỉ thay cách xuất hoặc cấu hình đang kiểm tra.
3. Dùng điều kiện biên dịch và môi trường chạy tương đương.
4. Tính cả việc chuyển phần dữ liệu còn chờ ra khỏi luồng trước khi kết thúc khoảng đo xuất.
5. Kiểm tra kết quả không bị thiếu, lặp hoặc đổi nội dung.

Một đoạn đo cục bộ có thể có dạng:

```cpp
auto start = chrono::steady_clock::now();

produce_output();
cout.flush();

auto finish = chrono::steady_clock::now();
```

Ở đây flush cuối giúp tránh chỉ đo thời gian đưa dữ liệu vào bộ đệm mà bỏ phần truyền còn chờ. Bạn cần khai báo đầy đủ hàm và header khi đưa mẫu vào chương trình tự thử.

Nơi nhận kết quả ảnh hưởng phép đo. Hiển thị hàng trăm nghìn dòng lên cửa sổ terminal có thể đo cả chi phí trình bày của terminal, khác với ghi ra tệp hoặc đường ống của hệ thống chấm. Không lấy một lần chạy trên cửa sổ hiển thị làm tỉ lệ tốc độ phổ quát.

Các số đo cụ thể chỉ có ý nghĩa trong điều kiện đã đo. Một kết luận tốt là “phiên bản này giảm chi phí xuất trong phép thử này”, thay vì khẳng định một lệnh luôn nhanh hơn một số lần cố định.

## 11. Bộ đệm không sửa được lượng công việc sai

Nếu thuật toán thực hiện `O(n²)` công việc với `n` rất lớn, đổi `endl` thành `'\n'` có thể chưa đủ để đạt giới hạn. Cần tách:

- Chi phí tính toán.
- Chi phí định dạng kết quả.
- Số ký tự thực sự phải xuất.
- Chi phí flush và đồng bộ.

Nếu đáp án yêu cầu `B` ký tự, việc tạo và truyền kết quả có chi phí ít nhất theo lượng dữ liệu đó. Gom khối không làm `B` nhỏ đi.

Tương tự, nếu chương trình đang in dữ liệu thừa và vượt giới hạn xuất, dùng một chuỗi lớn hơn không giải quyết nguyên nhân. Cần xuất đúng những gì đề yêu cầu.

Về bộ nhớ, gom toàn bộ đầu ra có thể gây Memory Limit Exceeded dù thuật toán chính dùng ít bộ nhớ. Khi cần, đổi sang xuất trực tiếp có đệm hoặc giới hạn khối, thay vì chỉ tăng dung lượng dự trữ.

## 12. Tự kiểm thử tính đúng của phần xuất có đệm

Không chỉ đo thời gian. Khi đổi cách xuất, hãy kiểm tra các trường hợp:

| Trường hợp | Lỗi có thể phát hiện |
|---|---|
| Không có kết quả nếu đề cho phép | Không truy cập phần tử đầu hoặc in thêm dữ liệu không được yêu cầu |
| Một dòng ngắn | Phần dư chưa đạt ngưỡng vẫn được xuất |
| Tổng độ dài vừa qua ngưỡng khối | Không mất hoặc lặp dữ liệu ở ranh giới |
| Nhiều khối và một phần dư | Có xử lý phần cuối |
| Số âm và số nhiều chữ số | Dấu âm, độ dài chuyển đổi và dấu phân cách |
| Nhiều test | Không nối thiếu xuống dòng hoặc giữ chuỗi của test trước |
| Bài tương tác mẫu | Câu hỏi được flush trước khi đọc phản hồi |

Có thể so sánh nội dung đầu ra của cách xuất trực tiếp với cách gom khối trên cùng một danh sách đáp án. Nếu đề yêu cầu chính xác dòng và ký tự, so sánh đúng mức đó, thay vì chỉ nhìn vài dòng đầu.

Khi tự kiểm tra với một ngưỡng khối nhỏ, ví dụ vài chục ký tự, bạn dễ tạo dữ liệu chạm nhiều ranh giới hơn. Sau đó có thể dùng ngưỡng phù hợp cho bản nộp; ý nghĩa định dạng không được thay đổi theo ngưỡng.

## 13. Đọc kết quả từ hệ thống chấm

Nếu bị Time Limit Exceeded và chương trình có nhiều dòng kết quả, hãy kiểm tra `endl`, `flush`, liên kết `cin`–`cout`, `unitbuf` và dữ liệu gỡ lỗi. Đồng thời vẫn phải kiểm tra độ phức tạp thuật toán.

Nếu bài tương tác bị chờ hoặc vượt thời gian, thiếu flush trước khi đọc phản hồi là một khả năng, nhưng không phải nguyên nhân duy nhất. Câu hỏi sai định dạng, vượt số truy vấn hoặc không tuân thủ giao thức cũng có thể làm bên chấm không tiếp tục.

Nếu bị Wrong Answer sau khi đổi sang gom chuỗi, hãy kiểm tra phần dư, thứ tự dòng, dấu phân cách và việc xóa chuỗi giữa các test. Một tối ưu xuất không được làm thay đổi nội dung mà thuật toán đã tính đúng.

Đừng thêm flush khắp nơi chỉ vì chương trình đang sai. Flush có một mục đích về truyền dữ liệu; nó không sửa công thức, giá trị đáp án hay cấu trúc bản ghi.

## 14. Bài tập tự luyện

### Bài 1 — Hai đoạn mã cùng nội dung

So sánh `cout << answer << '\n';` với `cout << answer << endl;` trong một vòng lặp in `200000` dòng của bài không tương tác. Khác biệt chính là gì? Có thể suy ra chính xác số lời gọi hệ thống chỉ từ số lần `endl` không?

### Bài 2 — Đã bỏ `endl` nhưng vẫn đồng bộ

Một chương trình luân phiên đọc một số bằng `cin` rồi in một kết quả bằng `cout`, không dùng `endl`. Vì sao vẫn có thể flush trước nhiều lần đọc? Lệnh nào điều khiển liên kết liên quan trong bài chấm theo lô?

### Bài 3 — Điểm flush của bài tương tác

Chương trình in câu hỏi, đọc phản hồi rồi mới gọi `cout.flush()`. Vì sao thứ tự này có thể làm hai bên cùng chờ? Nên đặt flush ở đâu?

### Bài 4 — Khối cuối chưa đủ ngưỡng

Một bộ đệm chỉ được xuất khi có ít nhất `65536` ký tự. Tổng đầu ra chỉ có `100` ký tự, và chương trình không xuất phần dư sau vòng lặp. Điều gì xảy ra? Vì sao kết thúc chương trình bình thường không tự đưa nội dung của biến chuỗi riêng này vào `cout`?

### Bài 5 — Bộ đệm và bộ nhớ

Có `10⁶` dòng, mỗi dòng khoảng `22` ký tự. Nêu chi phí bộ nhớ của cách gom toàn bộ vào một chuỗi và một cách giảm lượng nội dung phải giữ cùng lúc.

### Bài 6 — Đồng bộ hai hệ nhập xuất

Sau khi gọi `sync_with_stdio(false)`, bạn trộn `printf` và `cout` rồi dựa vào thứ tự truyền đúng như thứ tự câu lệnh. Vì sao thiết kế này khó kiểm soát? Nêu lựa chọn đơn giản hơn.

### Bài 7 — Flush và xuống dòng

Nếu giao thức yêu cầu kết thúc một câu hỏi bằng ký tự xuống dòng, chỉ dùng `cout << flush` đã đủ chưa? Nếu đã in `'\n'` sau khi bỏ liên kết luồng, có nên coi đó là bảo đảm câu hỏi đã được đẩy ra trước khi chờ không?

## 15. Gợi ý tự đối chiếu

**Bài 1.** `endl` thêm một yêu cầu flush sau mỗi dòng, còn `'\n'` chỉ thêm ký tự xuống dòng. Cả hai có thể tạo cùng nội dung nhưng chi phí đồng bộ khác nhau. Không thể suy ra chính xác số lời gọi hệ thống vì còn phụ thuộc bộ đệm và cách triển khai.

**Bài 2.** `cin` có thể còn được liên kết với `cout`, làm thao tác đọc flush luồng xuất được liên kết. Với bài thông thường không cần giao tiếp theo lượt, `cin.tie(nullptr)` bỏ liên kết đó. `sync_with_stdio(false)` có tác dụng khác và không tự thay thế lệnh này.

**Bài 3.** Bên chấm có thể chưa nhận câu hỏi nên không gửi phản hồi; chương trình lại đang chờ phản hồi nên chưa đến dòng flush. Cần flush sau câu hỏi hoàn chỉnh và trước phép đọc phản hồi.

**Bài 4.** Không có ký tự nào từ chuỗi được đưa vào luồng xuất. Việc hoàn tất `cout` chỉ xử lý dữ liệu đã được ghi vào luồng đó, không tự tìm và xuất một biến `string` bất kỳ. Phải xuất phần chuỗi còn lại sau vòng lặp.

**Bài 5.** Nội dung cỡ `22` triệu ký tự, tức cỡ `22` MB nếu mỗi ký tự chiếm một byte, chưa tính dung lượng dư và dữ liệu khác. Có thể xuất trực tiếp bằng luồng có đệm hoặc gom thành các khối giới hạn rồi tái sử dụng chuỗi.

**Bài 6.** Hai hệ có thể quản lý các bộ đệm độc lập, nên không nên dựa vào thứ tự nhìn thấy theo trực giác giữa các thao tác trộn. Dùng nhất quán `cin`/`cout` hoặc nhất quán hệ C phù hợp với bài sẽ rõ ràng hơn.

**Bài 7.** `flush` không thêm ký tự xuống dòng nên chưa đủ về nội dung. Ngược lại, `'\n'` không yêu cầu flush tường minh; trong bài tương tác nên tạo đủ dòng rồi flush trước khi chờ phản hồi.

## 16. Danh sách tự kiểm tra trước khi nộp

1. Bài chấm theo lô hay tương tác theo lượt?
2. Có `endl`, `flush` hoặc `unitbuf` trong vòng lặp xuất dày không?
3. `cin` còn liên kết với `cout` và có cần liên kết đó không?
4. Cấu hình đồng bộ đã được đặt trước thao tác nhập xuất chưa?
5. Có trộn hai hệ nhập xuất mà chưa kiểm soát quan hệ bộ đệm không?
6. Nếu gom chuỗi, phần cuối và ranh giới khối có được xuất đầy đủ không?
7. Tổng bộ nhớ cho đầu ra có phù hợp giới hạn không?
8. Dữ liệu gỡ lỗi có bị in quá nhiều hoặc lẫn vào kết quả không?
9. Trong bài tương tác, mỗi câu hỏi hoàn chỉnh có được flush trước khi đọc phản hồi không?
10. Sau tối ưu, nội dung đầu ra có giữ đúng định dạng và thứ tự không?

Quản lý bộ đệm tốt là chọn đúng thời điểm truyền dữ liệu. Với bài thông thường, hãy tránh đồng bộ thừa và để dữ liệu được gom hiệu quả; với bài tương tác, hãy đặt flush tại đúng ranh giới mà giao thức cần bên nhận tiếp tục.