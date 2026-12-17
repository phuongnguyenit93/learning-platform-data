# Phân biệt xuất thông tin gỡ lỗi với xuất kết quả

Khi truy vết một chương trình, bạn có thể muốn biết tổng hiện tại, hai đầu cửa sổ, trạng thái quy hoạch động hoặc một đỉnh vừa được lấy khỏi hàng đợi. Những thông tin ấy giúp kiểm tra cài đặt, nhưng chúng không tự trở thành một phần của đáp án mà đề yêu cầu.

**Xuất kết quả thực hiện hợp đồng đầu ra; xuất gỡ lỗi cung cấp bằng chứng để kiểm tra chương trình.** Hai việc có mục đích, đối tượng đọc và vòng đời khác nhau. Nếu trộn chúng, một thuật toán đúng có thể bị chấm sai hoặc chậm đi vì tạo quá nhiều dữ liệu.

Bài học hướng dẫn tổ chức hai luồng xuất, bật tắt log có chủ đích và kiểm tra bản mã chuẩn bị nộp. Ví dụ C++17 dùng cửa sổ trượt để cho thấy một log có ý nghĩa cần gắn với trạng thái và bất biến cụ thể, thay vì chỉ in thật nhiều biến.

## 1. Xác định phần nào thật sự thuộc đáp án

### 1.1. Đọc phần Output như một hợp đồng

Giả sử đề yêu cầu in tổng lớn nhất của một đoạn có đúng k phần tử. Đầu ra hợp lệ của một bộ có thể chỉ là:

```text
7
```

Các dòng sau chứa thông tin thêm:

```text
Reading input...
Current window: 2 4
Maximum sum = 7
Done
```

Chúng không đáp ứng hợp đồng chỉ in một số, dù người đọc hiểu con số đúng nằm ở dòng thứ ba.

Ngay cả một dòng ngắn như `answer=7` cũng không giống token số nguyên `7` nếu đề không yêu cầu nhãn. Không cho rằng bộ chấm sẽ tự tìm con số có vẻ là đáp án và bỏ mọi thứ còn lại.

### 1.2. Đánh giá theo vai trò, không theo nội dung có phải số hay không

Một số nguyên có thể là đáp án hoặc chỉ là trạng thái phụ. Một dòng chữ có thể là log hoặc chính là kết quả `YES` mà đề yêu cầu.

| Thông tin xuất | Vai trò phụ thuộc hợp đồng |
|---|---|
| `7` | Có thể là đáp án hoặc một tổng tạm bị in nhầm |
| `YES` | Có thể là kết quả tồn tại được yêu cầu |
| `left=2 right=4` | Thường là log, trừ khi đề có định dạng đúng như vậy |
| Danh sách đỉnh của một đường đi | Là kết quả nếu đề yêu cầu dựng đường |
| Thời gian chạy tự đo | Là thông tin gỡ lỗi nếu đề không yêu cầu |

Trước mỗi câu lệnh xuất trong mã, bạn nên nói được: dòng này thuộc trường nào của đầu ra, hay nó chỉ phục vụ kiểm tra cục bộ?

### 1.3. Thông tin không được yêu cầu có thể gây nhiều loại lỗi

Log thừa có thể làm bộ chấm không phân tích được đầu ra, làm sai số lượng token hoặc gắn kết quả vào bộ dữ liệu sai. Khi số lượng log lớn, chương trình còn có thể tốn thời gian hoặc vượt hạn mức đầu ra của môi trường nếu có.

Cách phân loại verdict khác nhau giữa các hệ thống. Đừng trông đợi mọi lỗi này đều có một thông báo riêng tên “lỗi định dạng”; chúng có thể xuất hiện dưới các nhóm kết quả khác nhau.

## 2. stdout và stderr là hai luồng, không phải hai mức đúng sai

### 2.1. Các luồng C++ thường dùng

Trong một chương trình C++ chạy theo lô:

| Luồng | Đối tượng C++ thường dùng | Mục đích trong mã thi |
|---|---|---|
| Đầu vào chuẩn | `std::cin` | Đọc dữ liệu theo đề |
| Đầu ra chuẩn | `std::cout` | Xuất đáp án theo hợp đồng |
| Lỗi chuẩn | `std::cerr`, `std::clog` | Chẩn đoán cục bộ khi có chủ đích |

Các hàm C như `printf` hoặc `puts` thường ghi ra đầu ra chuẩn trong cách dùng thông thường, còn ghi qua `fprintf(stderr, ...)` đi tới luồng lỗi chuẩn. Khi rà soát log, đừng chỉ tìm đúng từ `cout` rồi bỏ qua những cách xuất khác đang được dùng.

Một hàm tiện ích có thể gọi một hàm xuất bên trong. Việc `main` chỉ có một câu lệnh cout chưa chứng minh chương trình chỉ tạo một kết quả.

### 2.2. Vì sao tách luồng hữu ích khi tự kiểm tra?

Nếu đáp án chỉ đi tới stdout và log đi tới stderr, công cụ cục bộ có thể thu chúng riêng để bạn:

- So sánh đầu ra chương trình với kết quả mong đợi.
- Xem diễn tiến trạng thái mà không tự chèn nhãn vào file đáp án.
- Lưu một ca sai cùng log tương ứng.
- Thấy rõ phần nào cần tắt trước khi nộp.

Tuy nhiên, một terminal hoặc công cụ chạy có thể hiển thị hai luồng chung trên màn hình. Bạn thấy một dòng log nằm giữa đáp án không có nghĩa dòng ấy thật sự đi qua stdout. Ngược lại, một cấu hình gộp hai luồng khi lưu có thể làm file so sánh chứa cả log.

Khi cần phân biệt, hãy kiểm tra cách công cụ thu luồng, không chỉ nhìn thứ tự hiển thị.

### 2.3. Không mặc định hệ thống chấm bỏ qua stderr

Cách thu, hiển thị, tính thời gian và áp dụng hạn mức cho stderr phụ thuộc môi trường. Đưa log từ cout sang cerr là cách tách vai trò, nhưng chưa đủ để khẳng định nó không ảnh hưởng quá trình chấm.

Cả việc tính dữ liệu cho log, định dạng và ghi ra luồng đều cần tài nguyên. Với bản nộp, tắt các log không thuộc yêu cầu thay vì dựa vào một giả định rằng stderr luôn vô hại.

Nếu bài hoặc môi trường có quy định cụ thể về chẩn đoán, hãy đối chiếu quy định ấy. Bài học không đưa ra một quyền sử dụng chung cho mọi hệ thống chấm.

### 2.4. Thứ tự nhìn thấy giữa hai luồng không phải một dòng thời gian tuyệt đối

Hai luồng có cơ chế bộ đệm và cách được công cụ thu khác nhau. Một câu lệnh ghi stdout trước một câu lệnh ghi stderr không bảo đảm mọi giao diện sẽ hiển thị hai dòng đúng thứ tự bạn dự đoán.

Khi cần truy vết thứ tự, dùng một luồng chẩn đoán nhất quán và đánh số bước hoặc ghi chỉ số bộ, vị trí đang xử lý. Không chèn thêm xả luồng ở mọi bước chỉ để làm một cửa sổ hiển thị đẹp hơn rồi dùng thời gian ấy làm phép đo thuật toán.

## 3. Log phải trả lời một câu hỏi kiểm tra cụ thể

### 3.1. Bắt đầu bằng một giả thuyết lỗi

Thay vì in toàn bộ chương trình, xác định điều muốn kiểm tra:

| Giả thuyết | Thông tin cần log |
|---|---|
| Cửa sổ bỏ sai phần tử cũ | Hai đầu mút, phần tử ra, phần tử vào và tổng mới |
| Đếm trùng một trạng thái | Khóa trạng thái và số lần thêm hoặc đếm |
| Sai khởi tạo | Các giá trị trước bước xử lý đầu tiên |
| Dữ liệu bộ trước còn sót | Chỉ số bộ, kích thước và trạng thái sau khởi tạo |
| Đọc thiếu một dòng | Số thứ tự dòng, độ dài và dữ liệu cần thiết để xác nhận |
| Truy vấn bị đổi thứ tự | Chỉ số gốc và vị trí lưu câu trả lời |

Một dòng có ý nghĩa tốt hơn nhiều dòng chỉ in những số không có tên và không biết thuộc bước nào.

### 3.2. Gắn log với một bất biến

Với cửa sổ `[left,right]`, bất biến có thể là:

> currentSum bằng tổng các phần tử từ left đến right, tính cả hai đầu.

Log nên ghi cả left, right và currentSum. Với một dãy nhỏ, bạn có thể tự tính tổng phạm vi ấy để xác nhận bất biến.

Nếu chỉ in currentSum, khi gặp giá trị sai bạn còn phải đoán nó đang mô tả đoạn nào. Nếu in quá nhiều trạng thái không liên quan, điểm sai đầu tiên lại khó nhận ra.

### 3.3. Giới hạn log theo phạm vi đang điều tra

Có thể chỉ log:

- Một bộ dữ liệu gây sai.
- Một vài bước quanh chỗ kết quả bắt đầu khác.
- Các lần cập nhật đáp án.
- Một thuộc tính tổng hợp như kích thước cấu trúc lớn nhất.
- Dữ liệu nhỏ mà người đọc còn tính được bằng tay.

Không coi log bị cắt cụt trong giao diện là toàn bộ lịch sử chạy. Nếu cần đầu vào lớn để tái hiện, có thể thu nhỏ phản ví dụ trước rồi log chi tiết hơn.

Lấy mẫu chỉ giúp quan sát một phần trạng thái. Nó không bảo đảm những bước không được ghi đều đúng.

## 4. Bật tắt log mà không thay đổi thuật toán

### 4.1. Cờ lúc chạy và cờ lúc biên dịch

Một điều kiện lúc chạy có thể dùng khi muốn giữ khả năng bật log trong cùng một bản chương trình:

```cpp
if (debugEnabled) {
    std::cerr << "sum=" << currentSum << '\n';
}
```

Đặt cả công việc tạo thông tin nặng bên trong điều kiện. Nếu luôn tạo một chuỗi mô tả lớn trước rồi chỉ kiểm tra cờ ở câu lệnh in, phần tốn công ấy vẫn chạy dù không xuất gì.

Với cờ lúc biên dịch:

```cpp
#ifdef CP_LOCAL_DEBUG
std::cerr << "sum=" << currentSum << '\n';
#endif
```

khối mã không có trong bản được biên dịch khi CP_LOCAL_DEBUG không được định nghĩa. Tên cờ phải do bạn kiểm soát trong cấu hình cục bộ, không dựa vào phỏng đoán mọi hệ thống sẽ tự cung cấp một macro quen thuộc nào đó.

### 4.2. Một hàm log rỗng chưa đủ loại bỏ mọi chi phí hoặc tác dụng phụ

Giả sử bạn viết một hàm debug khi tắt chỉ có thân rỗng, nhưng gọi:

```cpp
debug(buildLargeDescription(data));
```

Đối số vẫn phải được đánh giá theo ngữ nghĩa lời gọi trước khi vào hàm. Công việc tạo mô tả có thể tốn thời gian và bộ nhớ; nếu có tác dụng phụ, nó còn có thể thay đổi trạng thái.

Muốn không thực hiện phần đó, đặt lời gọi và việc chuẩn bị đối số bên trong một điều kiện không chạy hoặc một khối biên dịch có kiểm soát. Đừng phụ thuộc vào việc công cụ tối ưu chắc chắn bỏ mọi thứ theo cách bạn mong đợi.

### 4.3. Không để log làm công việc của thuật toán

Một lời gọi gỡ lỗi không nên chứa thao tác mà thuật toán cần để đúng:

```cpp
// Không đặt việc lấy phần tử ra khỏi container trong biểu thức chỉ dùng để log.
```

Nếu log có thao tác tăng chỉ số, pop một phần tử hoặc cập nhật đáp án, tắt log có thể thay kết quả. Các bước xử lý phải đứng trong luồng thuật toán bình thường; log chỉ quan sát giá trị tại một thời điểm có ý nghĩa.

Với macro nhận biểu thức, còn phải chú ý khả năng đối số được đánh giá nhiều lần. Một hàm có kiểu thường dễ kiểm tra hơn, nhưng vẫn cần đặt lời gọi đúng phạm vi khi tắt.

### 4.4. Giữ cùng một thuật toán cho bản cục bộ và bản nộp

Có thể tắt log hoặc thêm kiểm tra cục bộ, nhưng tránh duy trì hai bản thuật toán khác nhau chỉ bằng các nhánh biên dịch khó theo dõi.

Nếu bản có log đúng còn bản tắt log sai, kiểm tra:

- Log có thay đổi trạng thái không?
- Biến có được khởi tạo chỉ trong nhánh debug không?
- Hai cấu hình có dùng khác kiểu, công thức hoặc đường xử lý không?
- Có lỗi bộ nhớ hoặc hành vi không xác định khiến thay đổi bố trí chương trình làm biểu hiện khác đi không?

Không lấy việc thêm một câu lệnh in làm “cách sửa” cho một lỗi chưa hiểu rõ.

## 5. Ví dụ hoàn chỉnh: tổng lớn nhất của cửa sổ độ dài k

### 5.1. Đề bài

Mỗi bộ gồm dãy n số nguyên và số k. Cần tìm tổng lớn nhất của một đoạn liên tiếp có **đúng k phần tử**.

Dữ kiện:

```text
1 ≤ số bộ ≤ 100
1 ≤ k ≤ n ≤ 200 000
−10⁹ ≤ a[i] ≤ 10⁹
Tổng n qua mọi bộ không vượt 200 000
```

Đầu vào có số bộ, rồi với mỗi bộ là `n k` và n số. Đầu ra có đúng một số nguyên cho mỗi bộ, theo thứ tự đầu vào. Không có nhãn bộ, chỉ số đoạn hoặc thời gian chạy.

Ví dụ:

```text
Input
2
5 3
-2 5 -1 3 -4
3 2
-8 -2 -5

Output
7
-7
```

Với bộ đầu, các tổng cửa sổ là 2, 7, −2. Với bộ thứ hai, các tổng là −10 và −7. Không được khởi tạo đáp án bằng 0 rồi giữ 0 khi mọi cửa sổ đều âm.

### 5.2. Thuật toán và trạng thái cần quan sát

Tính tổng k phần tử đầu, dùng nó làm đáp án ban đầu. Sau đó với mỗi phần tử mới ở vị trí right:

1. Cộng phần tử mới.
2. Trừ phần tử vừa ra khỏi cửa sổ.
3. Cập nhật tổng lớn nhất.

Nếu dùng chỉ số từ 0, phần tử ra là `a[right-k]`. Sau cập nhật, cửa sổ là `[right-k+1,right]`.

Một log cục bộ hữu ích gồm chỉ số bộ, hai đầu cửa sổ theo quy ước đã nói, tổng hiện tại và tổng tốt nhất sau khi xét cửa sổ ấy.

### 5.3. Cài đặt C++17 có log được điều khiển rõ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

#ifdef CP_LOCAL_DEBUG
void traceWindow(int caseIndex, int left, int right,
                 long long sum, long long best) {
    cerr << "[case " << caseIndex << "] window=["
         << left << ',' << right << "] sum=" << sum
         << " best=" << best << '\n';
}
#endif

void solveCase(int caseIndex) {
    int n, k;
    cin >> n >> k;
    vector<long long> a(n);
    for (long long& value : a) {
        cin >> value;
    }

    long long currentSum = 0;
    for (int i = 0; i < k; ++i) {
        currentSum += a[i];
    }
    long long bestSum = currentSum;

#ifdef CP_LOCAL_DEBUG
    if (n <= 20) {
        // Các đầu mút trong log dùng chỉ số từ 1.
        traceWindow(caseIndex, 1, k, currentSum, bestSum);
    }
#endif

    for (int right = k; right < n; ++right) {
        currentSum += a[right];
        currentSum -= a[right - k];
        bestSum = max(bestSum, currentSum);

#ifdef CP_LOCAL_DEBUG
        if (n <= 20) {
            traceWindow(caseIndex, right - k + 2, right + 1,
                        currentSum, bestSum);
        }
#endif
    }

    cout << bestSum << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCases;
    cin >> testCases;
    for (int caseIndex = 1; caseIndex <= testCases; ++caseIndex) {
        solveCase(caseIndex);
    }
    return 0;
}
```

Ở cấu hình không định nghĩa CP_LOCAL_DEBUG, hàm trace và các lời gọi trace không được biên dịch. `caseIndex` chỉ phục vụ chẩn đoán trong solveCase; việc nó không được dùng ở bản không log không làm thay đổi tính toán.

Cấu hình cục bộ có thể định nghĩa cờ ấy bằng tùy chọn phù hợp của trình biên dịch hoặc cấu hình xây dựng. Khi tạo bản nộp, chủ động kiểm tra cờ không được bật, thay vì dựa vào một điều kiện môi trường không được xác nhận.

Giới hạn n ≤ 20 trong phần log chỉ là lựa chọn quan sát cho ví dụ. Nó không phải một phần của thuật toán và không làm chương trình bỏ xử lý các bộ lớn hơn.

### 5.4. Đầu ra và log của cùng một lần chạy

Với đầu vào mẫu, stdout phải chỉ chứa:

```text
7
-7
```

Ở cấu hình bật log, stderr của phần truy vết có dạng:

```text
[case 1] window=[1,3] sum=2 best=2
[case 1] window=[2,4] sum=7 best=7
[case 1] window=[3,5] sum=-2 best=7
[case 2] window=[1,2] sum=-10 best=-10
[case 2] window=[2,3] sum=-7 best=-7
```

Hai khối trên mô tả hai luồng riêng, không phải một khối đầu ra để nộp. Nếu công cụ cục bộ gộp chúng trên màn hình, vẫn cần thu stdout riêng khi so sánh với đáp án.

Log cho phép tự kiểm tra từng cửa sổ. Chẳng hạn, `[2,4]` của bộ đầu chứa `5,-1,3`, tổng 7. Nếu chương trình ghi tổng 4 cho cùng phạm vi, có một sai lệch cụ thể cần truy vết ở bước cộng hoặc trừ.

### 5.5. Tính đúng đắn và tài nguyên của thuật toán không đến từ log

Bất biến: sau mỗi lần chuyển cửa sổ, currentSum là tổng đúng k phần tử của cửa sổ mới. Cộng phần tử mới và trừ đúng phần tử cũ bảo toàn bất biến. Mọi cửa sổ độ dài k được xét đúng một lần, nên bestSum sau lần cuối là tổng lớn nhất.

Cả khi tắt log, lập luận ấy vẫn áp dụng. Các dòng chẩn đoán không phải điều kiện để thuật toán đúng.

Tổng có độ lớn không vượt `2 × 10¹⁴` ở các ràng buộc đã nêu, phù hợp với long long trên môi trường thi thông dụng. Trong quá trình cộng phần tử mới trước khi trừ phần tử cũ, số phần tử tạm tính không vượt n, nên cận ấy vẫn đủ.

Thời gian bản không log là `O(n)` cho một bộ, bộ nhớ `O(n)` do lưu dãy. Log có chi phí định dạng và xuất riêng; nếu mở rộng để ghi mọi trạng thái cho n lớn, nó có thể ảnh hưởng đáng kể tới thời gian thực tế dù lớp tăng trưởng theo số dòng vẫn tuyến tính.

## 6. Tách log khi chạy cục bộ và so sánh đúng phần kết quả

### 6.1. Xác định công cụ đang thu những gì

Một công cụ chạy có thể:

- Lưu stdout và stderr vào hai tệp hoặc hai trường riêng.
- Hiển thị cả hai nhưng giữ thông tin nguồn.
- Gộp cả hai thành một dòng dữ liệu chung.

Nếu file được đem so sánh chứa log, hãy kiểm tra bạn đã thu nhầm cả stderr hay chương trình thật sự đang in log ra stdout. Hai nguyên nhân cần cách sửa khác nhau.

Tên tệp như `output.txt` không chứng minh nội dung chỉ có đáp án. Nội dung phụ thuộc cách chuyển luồng và cách chương trình ghi.

### 6.2. So sánh theo đúng hợp đồng

Với ví dụ tổng cửa sổ, kết quả chỉ là các số nguyên theo thứ tự nên dễ đối chiếu. Nếu bài có nhiều phương án hợp lệ, so sánh nguyên văn với một phương án tham chiếu có thể báo khác dù chương trình đúng.

Log không nên bị bộ đối chiếu tự “lọc lấy những số có vẻ là đáp án”. Một bộ lọc tùy ý có thể vô tình che một lỗi đầu ra thật. Hãy sửa đường xuất hoặc cách thu luồng để file kết quả chứa đúng hợp đồng ngay từ đầu.

### 6.3. Thử cả bản có log và bản không log

Với một ca gây lỗi, bản có log giúp giải thích trạng thái. Sau khi sửa, chạy bản không log trên ca đó và các ca biên liên quan để xác nhận hành vi của bản chuẩn bị nộp.

Nếu đã thay cả thuật toán lẫn cấu hình, đừng xem kết quả cũ là kiểm chứng cho bản mới. Giữ việc xác nhận gắn với đúng phiên bản mã và đúng cấu hình thực tế sẽ dùng.

Không cần chạy lặp vô hạn sau khi các kiểm tra phù hợp đã đạt. Chỉ mở rộng khi có thay đổi, lỗi mới hoặc phần chưa được xác nhận.

## 7. Log và phép đo thời gian

### 7.1. Không dùng thời gian có log dày để kết luận về bản không log

In nhiều dòng có thể chiếm phần lớn thời gian chạy. Nếu đang đánh giá tài nguyên của thuật toán, tắt log trạng thái chi tiết và đo đúng bản dự kiến dùng.

Khi cần xác định giai đoạn tốn thời gian, có thể đo khoảng thời gian rồi ghi một vài số tổng hợp cục bộ. Phải biết phạm vi đo bao gồm đọc, xử lý và xuất phần nào; một hàm nhanh không tự chứng minh toàn chương trình dưới giới hạn.

### 7.2. Đoạn tạo log cũng có thể làm thay đổi quy mô công việc

Nếu mỗi bước trong n bước đều tạo một chuỗi chứa toàn bộ mảng n phần tử để in, riêng phần chuẩn bị log đã có thể là `Θ(n²)` thời gian và tạo nhiều dữ liệu tạm.

Việc đổi nơi xuất từ cout sang cerr không giảm số lần duyệt mảng ấy. Muốn đánh giá thuật toán chính, loại cả công việc tạo mô tả không cần thiết, không chỉ ẩn cửa sổ hiển thị.

### 7.3. Đừng dùng log để sửa triệu chứng của lỗi không ổn định

Thêm hoặc bỏ một câu lệnh in có thể thay đổi biểu hiện của lỗi truy cập bộ nhớ, biến chưa khởi tạo hoặc hành vi không xác định. Nếu chương trình chỉ đúng khi có log, đó là dấu hiệu cần điều tra, không phải lý do giữ log trong lời giải.

Truy tìm giá trị đầu tiên sai, kiểm tra chỉ số và khởi tạo. Khi phù hợp, công cụ kiểm tra cục bộ có thể giúp phát hiện lỗi trên các ca đã chạy; nó không thay thế phân tích cận và chứng minh tính đúng đắn.

## 8. Bài tương tác cần tuân theo giao thức riêng

Trong bài chấm theo lô, chương trình đọc dữ liệu rồi xuất đáp án. Trong bài tương tác, stdout có thể chứa câu hỏi gửi tới bên chấm và câu trả lời cuối, theo một giao thức chính xác.

Một dòng gỡ lỗi trên stdout có thể bị hiểu là một câu hỏi hoặc câu trả lời sai. Một câu hỏi chưa được xả khỏi bộ đệm cũng có thể khiến bên kia chưa nhận được để trả lời. Vì vậy, phải đọc quy định về cú pháp và xả luồng của bài tương tác.

Không suy từ bài theo lô rằng mọi lần flush đều không cần, hoặc từ bài tương tác rằng mọi dòng log được phép xả ra stdout. Hai mục đích phải được tách rõ theo giao thức cụ thể.

Ngay cả khi dùng stderr cho chẩn đoán cục bộ, vẫn cần kiểm tra cách môi trường tương tác xử lý luồng ấy và tắt log không cần trong bản nộp. Việc tách luồng là một kỹ thuật tổ chức, không tự cấp quyền bỏ qua quy định của bài.

## 9. Rà soát mã trước khi nộp

Một lượt rà soát tập trung có thể đi theo luồng dữ liệu:

1. Liệt kê các vị trí xuất: trong main, hàm giải, hàm tiện ích và cấu hình gỡ lỗi.
2. Gắn mỗi vị trí xuất với một trường đầu ra hoặc một mục đích chẩn đoán.
3. Tắt chẩn đoán không được yêu cầu ở đúng cấu hình nộp.
4. Kiểm tra các biểu thức bị tắt không chứa bước xử lý cần thiết.
5. Chạy ca nhỏ có đáp án biết trước và thu stdout riêng.
6. Kiểm tra số dòng, token, thứ tự và trường hợp đặc biệt.
7. Nếu đo thời gian, dùng bản không có log chi tiết và dữ liệu hợp lệ phù hợp với giới hạn.

Đây là cách kiểm tra trực tiếp sản phẩm đầu ra, không phải một quy tắc rằng cần xóa mọi công cụ gỡ lỗi khỏi kho mã cá nhân. Các tiện ích có thể được giữ để học và sử dụng cục bộ nếu cấu hình và quyền sử dụng của phiên thi cho phép.

Điều quan trọng là bạn biết chính xác phần nào hoạt động trong mã nộp, thay vì hy vọng bộ chấm bỏ qua phần thừa.

## 10. Bài tập tự đối chiếu

1. Đề chỉ yêu cầu in một số, chương trình in `answer=12`. Vì sao việc con số 12 đúng chưa đủ để xác nhận đầu ra đúng?
2. Chuyển một triệu dòng log từ cout sang cerr có bảo đảm thời gian không bị ảnh hưởng không?
3. Nếu IDE hiển thị cả log và đáp án chung trên màn hình, có thể kết luận stdout đang bị trộn log không?
4. Vì sao một hàm log thân rỗng chưa chắc loại được công việc tạo đối số nặng ở nơi gọi?
5. Một lệnh gỡ lỗi tăng chỉ số trong lúc in. Tại sao tắt lệnh ấy có thể làm thay đổi kết quả?
6. Với ví dụ cửa sổ, tại sao phải khởi tạo bestSum từ tổng cửa sổ đầu thay vì từ 0?
7. Nếu log ghi cửa sổ `[2,4]`, cần nói rõ thêm quy ước nào để người đọc tính tay đúng phạm vi?
8. Một chương trình chỉ chạy đúng khi thêm câu lệnh in. Nên giữ lệnh in như cách sửa hay tiếp tục điều tra?
9. Khi chuyển sang bài tương tác, vì sao không được áp dụng nguyên kết luận rằng chỉ cần xuống dòng mà không xả luồng?

### Gợi ý đối chiếu

1. Chuỗi `answer=` không thuộc hợp đồng và có thể làm bộ chấm không đọc được giá trị mong đợi ở vị trí đó.
2. Không. Định dạng, tạo dữ liệu và ghi ra luồng vẫn tốn tài nguyên; cách thu stderr cũng tùy môi trường.
3. Không. Cần xem công cụ có gộp hiển thị hai luồng hay không và thu stdout riêng để xác nhận.
4. Đối số được đánh giá trước khi vào hàm; phải đặt cả việc tạo đối số trong phạm vi tắt phù hợp nếu muốn không thực hiện.
5. Log đã chứa tác dụng phụ thuộc thuật toán. Cần đưa bước xử lý ra luồng bình thường và để log chỉ quan sát.
6. Tổng tối ưu có thể âm. Ví dụ `[-8,-2,-5]`, k=2 có đáp án −7, không có cửa sổ tổng 0.
7. Chỉ số bắt đầu từ 0 hay 1 và hai đầu có được tính cả hay không.
8. Tiếp tục điều tra biến chưa khởi tạo, truy cập sai, hành vi không xác định hoặc khác biệt cấu hình. Lệnh in không phải căn cứ sửa nguyên nhân.
9. Bên chấm có thể cần nhận câu hỏi trước khi phản hồi; giao thức của bài quyết định khi nào phải flush.

Hãy để stdout kể đúng kết quả đề yêu cầu, còn log cục bộ trả lời những câu hỏi kiểm tra đã được xác định. Tách vai trò, kiểm soát cấu hình và xác nhận bản không log giúp việc truy vết hỗ trợ lời giải mà không làm thay đổi hợp đồng hay tài nguyên của chương trình nộp.