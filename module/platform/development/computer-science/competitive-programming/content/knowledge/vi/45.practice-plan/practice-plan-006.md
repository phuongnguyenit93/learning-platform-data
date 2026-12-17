# Upsolve bài chưa hoàn thành sau kỳ thi

Trong lập trình thi đấu, **upsolve** là tiếp tục giải và phân tích các bài chưa hoàn thành sau khi thời gian thi kết thúc. Mục tiêu không chỉ là đổi một kết quả sang Accepted (AC), mà là biến chỗ bị mắc thành một kỹ năng có thể dùng lại ở kỳ thi sau.

Một lần nộp AC sau khi chép lời giải mẫu chứng minh rằng chương trình đó vượt qua bộ chấm, chưa chứng minh bạn tự chọn được thuật toán, giải thích được tính đúng đắn hoặc cài đặt lại trong giới hạn thời gian. Vì vậy, upsolve cần có cả phần giải bài, tìm nguyên nhân thất bại và kiểm tra khả năng tái hiện.

## 1. Kết quả cần có sau một buổi upsolve

Sau bài học này, bạn có thể:

- Chọn bài chưa hoàn thành đáng ưu tiên thay vì xử lý tất cả theo thứ tự.
- Xác định mình mắc ở khâu đọc đề, mô hình hóa, chọn thuật toán, chứng minh, cài đặt hay kiểm thử.
- Sử dụng gợi ý tăng dần mà không biến buổi học thành chép editorial.
- Hoàn thiện một lời giải đáp ứng giới hạn thời gian và bộ nhớ.
- Ghi lại bài học đủ ngắn để ôn, rồi tự giải lại nhằm kiểm tra mức độ hiểu.

**Editorial** là phần phân tích lời giải do người ra đề hoặc cộng đồng cung cấp. Trong bài này, editorial là một công cụ học sau thi, không phải bước đầu tiên mặc định.

## 2. Bắt đầu bằng việc khôi phục trạng thái lúc thi

Trước khi xem lời giải, giữ lại những gì bạn đã làm:

1. Bản code cuối cùng và kết quả chấm của từng lần nộp quan trọng.
2. Ý tưởng đang theo đuổi, độ phức tạp dự kiến và điều chưa chứng minh được.
3. Ca kiểm thử đã khiến code sai, nếu hệ thống chấm cung cấp.
4. Thời gian đã dành cho bài và điểm bạn quyết định chuyển sang bài khác.

Không cần viết nhật ký dài. Một ghi chú như sau đã hữu ích:

> Bài C: đã nghĩ tới hai con trỏ, nhưng chưa giải thích được vì sao con trỏ trái không phải lùi. Dùng biến đáp án kiểu int. Nộp một lần và nhận WA, chưa có ca sai cụ thể.

Ghi chú này tách hai giả thuyết khác nhau: có thể sai lập luận thuật toán, cũng có thể đúng ý tưởng nhưng tràn số. Nếu chỉ ghi “bài hai con trỏ”, lần sau bạn sẽ không nhớ chính xác mình cần sửa kỹ năng nào.

Nếu chưa từng đọc bài trong kỳ thi, hãy ghi rõ “chưa đọc”. Không nên kết luận rằng mình thiếu kiến thức thuật toán chỉ vì hết thời gian.

## 3. Chọn bài để upsolve: gần khoảng trống học tập nhất

Không nhất thiết phải giải hết mọi bài chưa AC ngay sau một kỳ thi. Đối chiếu mức hiểu hiện tại với kỹ năng mà bài đòi hỏi.

| Trạng thái sau thi | Cách ưu tiên | Kết quả nên tìm |
|---|---|---|
| Có hướng rõ, code WA hoặc lỗi chạy | Thường nên làm sớm vì còn nhớ ngữ cảnh | Một ca sai nhỏ, nguyên nhân và bản sửa |
| Gần tìm ra thuật toán nhưng thiếu một bước | Phù hợp cho một buổi học tập trung | Bước suy luận còn thiếu và chứng minh |
| Chưa đọc nhưng kiến thức nền quen thuộc | Giải như một bài mới có giới hạn thời gian | Khả năng chuyển kiến thức sang đề mới |
| Ý tưởng phụ thuộc kiến thức chưa học | Tách phần học nền ra trước | Hiểu khái niệm nền rồi mới quay lại |
| Quá xa trình độ hiện tại | Có thể tạm hoãn, không xóa khỏi kế hoạch | Điều kiện cụ thể để quay lại |

Ví dụ, sau một kỳ thi giả định:

- Bài B: nhận WA với lời giải tuyến tính.
- Bài C: đã nghĩ ra quy hoạch động nhưng chưa xác định trạng thái.
- Bài D: cần một cấu trúc dữ liệu bạn chưa biết.

Một lựa chọn hợp lý là sửa B, dành buổi riêng cho C, còn D được ghi lại cùng kiến thức nền cần học. “Chưa làm D” là quyết định có lý do, không phải một khoản nợ phải hoàn thành ngay.

Đừng dùng duy nhất số người giải được hoặc thứ tự bài để quyết định. Một bài dễ hơn vẫn đáng upsolve nếu nó bộc lộ lỗi lặp lại; một bài khó hơn có thể chưa mang lại hiệu quả nếu bạn chỉ đọc mà chưa hiểu các công cụ nền.

## 4. Quy trình upsolve theo từng cổng kiểm tra

### Cổng 1: Đọc lại đề và dựng lời giải đơn giản

Trước hết, viết lại bằng lời của mình:

- Đầu vào có những đại lượng nào, miền giá trị ra sao?
- Cần xuất đúng một nghiệm, giá trị tối ưu hay số lượng nghiệm?
- Có cho phép phần tử âm, phần tử trùng, đoạn rỗng hoặc đồ thị không liên thông không?
- Tổng kích thước qua nhiều bộ test có bị giới hạn không?

Sau đó nghĩ một lời giải đơn giản nhưng chắc đúng, dù chưa đủ nhanh. Lời giải vét cạn thường giúp bạn có một bộ đối chiếu cho các ca nhỏ.

Đừng bỏ qua bước này vì “đã đọc đề lúc thi”. Việc hiểu sai một chữ như “không âm” và “dương” có thể làm thay đổi cả cách đếm.

### Cổng 2: Tự thử tiếp trước khi nhận trợ giúp

Dành một khoảng làm việc độc lập đã định trước, chẳng hạn 20–40 phút tùy độ khó và mức bạn đã tiến được trong kỳ thi. Đây là mốc tham khảo, không phải định mức bắt buộc.

Trong khoảng này, tạo sản phẩm cụ thể:

- Một giả thuyết thuật toán.
- Một phản ví dụ bác bỏ giả thuyết cũ.
- Một bất biến hoặc công thức chuyển.
- Một phân tích cho thấy cách hiện tại quá chậm.

Nếu bạn vẫn đang tạo được các sản phẩm đó, có thể tiếp tục. Nếu chỉ đọc đi đọc lại cùng một đoạn đề mà không có bước mới, nên nhận một gợi ý nhỏ thay vì kéo dài bế tắc vô hạn.

### Cổng 3: Dùng thang gợi ý tăng dần

| Mức trợ giúp | Bạn được xem | Việc phải tự làm tiếp |
|---|---|---|
| 0 | Chỉ đề và code của mình | Mô hình hóa, thử hướng giải |
| 1 | Một câu hỏi định hướng hoặc tên tính chất | Suy ra cách khai thác tính chất |
| 2 | Ý tưởng chính, chưa xem code | Viết thuật toán, chứng minh, tính độ phức tạp |
| 3 | Phân tích đầy đủ | Đóng tài liệu, tự viết lại lời giải |
| 4 | Code tham khảo | Giải thích từng phần rồi cài lại từ đầu |

Dừng ở mức thấp nhất đủ để tiếp tục. Nếu chỉ cần biết “hãy khai thác tính đơn điệu”, đừng kéo xuống đọc luôn toàn bộ code.

Khi đã đọc một phần editorial, đóng nó lại và viết ra:

1. Điều kiện nào của đề cho phép dùng ý tưởng đó?
2. Vì sao thuật toán không bỏ sót hoặc đếm lặp?
3. Phép toán nào quyết định thời gian chạy?
4. Dữ liệu nào quyết định lượng bộ nhớ?

Nếu không trả lời được, hãy đọc lại đúng đoạn chưa hiểu. Tránh thay việc hiểu bằng việc ghi nhớ câu chữ.

### Cổng 4: Cài đặt, kiểm thử và đọc kết quả chấm

Trước khi nộp, cần có:

- Giới hạn lớn nhất của các giá trị trung gian và kiểu dữ liệu phù hợp.
- Ca nhỏ tự tính được.
- Ca biên theo điều kiện của đề.
- Ca phản ví dụ cho hướng giải sai trước đó.
- Đánh giá độ phức tạp trên kích thước lớn nhất.

Có thể so sánh lời giải tối ưu với vét cạn trên nhiều dữ liệu nhỏ. Dùng cùng một bộ dữ liệu cho cả hai; khi kết quả khác nhau, giữ lại đầu vào và thu nhỏ nó. Bộ đối chiếu cũng phải được kiểm tra trên vài ví dụ tính tay, vì hai chương trình cùng sai không xác nhận được điều gì.

### Cổng 5: Xác nhận hiểu sau khi AC

Sau khi AC, đừng lập tức chuyển bài. Hãy tự giải thích lại trong vài phút, không nhìn code:

- Điểm khiến mình không hoàn thành lúc thi là gì?
- Tín hiệu nào trong đề đáng lẽ phải dẫn tới thuật toán?
- Vì sao bản sửa giải quyết nguyên nhân, không chỉ vá một test?
- Nếu một giả định của đề đổi, cách giải còn dùng được không?

Đó là lúc biến kết quả chấm thành kiến thức.

## 5. Ví dụ xuyên suốt: từ WA đến hiểu lời giải

### 5.1. Đề bài tự chứa

Cho mảng gồm `n` số nguyên **không âm** và số nguyên `K`. Đếm số đoạn con liên tiếp **không rỗng** có tổng không vượt quá `K`.

Ràng buộc:

- `1 ≤ n ≤ 200000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ K ≤ 10^18`.
- Giới hạn thời gian minh họa: 2 giây.
- Giới hạn bộ nhớ minh họa: 256 MiB.

Đầu vào:

```text
n K
a1 a2 ... an
```

Đầu ra: một số nguyên là số đoạn thỏa mãn.

Ví dụ:

```text
4 3
2 0 3 1
```

Kết quả:

```text
6
```

Sáu đoạn được xác định bằng vị trí là `[1,1]`, `[1,2]`, `[2,2]`, `[2,3]`, `[3,3]`, `[4,4]`. Hai đoạn có cùng tổng vẫn là hai đoạn khác nhau nếu cặp đầu mút khác nhau.

### 5.2. Khôi phục lỗi lúc thi

Giả sử trong kỳ thi bạn duy trì một cửa sổ có tổng không vượt quá `K`, rồi cộng đáp án thêm 1 cho mỗi vị trí phải.

Cách này chỉ ghi nhận “có ít nhất một đoạn kết thúc tại đây”, chứ chưa đếm hết các điểm bắt đầu. Với mảng `[0, 0, 0]` và `K = 0`, đáp án đúng là 6, không phải 3.

Ca nhỏ này đã chỉ ra vấn đề đếm. Chưa cần xem code tham khảo hay đo thời gian để sửa nó.

### 5.3. Tạo lời giải chậm để đối chiếu

Với mỗi vị trí bắt đầu, kéo dài đoạn sang phải và cộng dồn tổng:

```text
answer = 0
for l từ 0 đến n - 1:
    sum = 0
    for r từ l đến n - 1:
        sum += a[r]
        if sum <= K:
            answer += 1
```

Thuật toán có thời gian `O(n²)`. Ở `n = 200000`, số đoạn là:

```text
n × (n + 1) / 2 = 20 000 100 000
```

Số lần xét đoạn quá lớn cho cách duyệt trực tiếp trong giới hạn minh họa. Tuy nhiên, lời giải này phù hợp để kiểm chứng các mảng nhỏ.

### 5.4. Gợi ý nhỏ nhất có ích

Một gợi ý mức 1 có thể là:

> Khi cố định điểm cuối, điều gì xảy ra với tổng nếu bỏ phần tử bên trái, biết rằng mọi phần tử đều không âm?

Bỏ phần tử bên trái không làm tổng tăng. Vì vậy, khi đã tìm được điểm bắt đầu trái nhất hợp lệ cho một điểm cuối `right`, mọi điểm bắt đầu nằm bên phải nó và không vượt quá `right` cũng hợp lệ.

Khi tăng `right`, các điểm bắt đầu đã bị loại không thể trở lại hợp lệ: thêm một phần tử không âm không thể làm tổng của chúng giảm. Do đó con trỏ trái không cần lùi.

Đây là cơ sở của hai con trỏ, không chỉ là một tên kỹ thuật cần nhớ.

### 5.5. Thuật toán và bất biến

Duy trì `left`, `right` và tổng `sum` của cửa sổ hiện tại.

1. Thêm `a[right]` vào `sum`.
2. Khi `sum > K`, bỏ `a[left]` rồi tăng `left`.
3. Cộng `right - left + 1` vào đáp án.

Sau bước 2:

- `sum` là tổng của cửa sổ `[left, right]`, hoặc bằng 0 khi cửa sổ rỗng.
- Mọi đoạn không rỗng kết thúc tại `right` và bắt đầu từ `left` đến `right` đều hợp lệ.
- Mọi điểm bắt đầu nhỏ hơn `left` đều không hợp lệ.

Mệnh đề cuối đúng vì một điểm bắt đầu chỉ bị loại khi tổng vượt quá `K`; những lần mở rộng về sau không thể làm tổng đó giảm. Khi không có đoạn hợp lệ, `left = right + 1`, nên số lượng cộng thêm bằng 0.

Mỗi đoạn được đếm đúng một lần tại điểm cuối của nó. Nhờ vậy, tổng các số lượng ở bước 3 là đáp án của toàn bài.

### 5.6. Theo dõi ví dụ bằng tay

Bảng sau dùng chỉ số vị trí bắt đầu từ 1. Mỗi dòng là trạng thái **sau khi đã thu hẹp** cửa sổ:

| Vị trí phải | Phần tử mới | Vị trí trái | Tổng cửa sổ | Số đoạn mới | Đáp án tích lũy |
|---|---:|---:|---:|---:|---:|
| 1 | 2 | 1 | 2 | 1 | 1 |
| 2 | 0 | 1 | 2 | 2 | 3 |
| 3 | 3 | 2 | 3 | 2 | 5 |
| 4 | 1 | 4 | 1 | 1 | 6 |

Ở dòng cuối, bỏ số 0 chưa làm tổng giảm; vẫn phải bỏ tiếp số 3. Bởi vậy điều kiện thu hẹp cần là vòng `while`, không phải một câu `if`.

### 5.7. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long K;
    cin >> n >> K;

    vector<long long> a(n);
    for (long long &x : a) {
        cin >> x;
    }

    int left = 0;
    long long sum = 0;
    long long answer = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];

        while (sum > K) {
            sum -= a[left];
            ++left;
        }

        answer += right - left + 1LL;
    }

    cout << answer << '\n';
    return 0;
}
```

Vì `K ≥ 0`, cửa sổ rỗng có tổng 0 và luôn làm vòng thu hẹp dừng. Vòng lặp không cần đọc một phần tử nằm ngoài cửa sổ để tiếp tục thu hẹp.

Giới hạn số học:

- Tổng toàn mảng không vượt quá `200000 × 10^9 = 2 × 10^14`.
- `K` có thể lên tới `10^18`.
- Đáp án có thể là `20 000 100 000`, lớn hơn miền của số nguyên có dấu 32 bit thông dụng.

Do đó `K`, `sum` và `answer` dùng `long long`.

Mỗi con trỏ chỉ tăng tối đa `n` lần, nên tổng thời gian là `O(n)`, dù trong code có vòng `while` bên trong vòng `for`. Bản cài đặt này lưu toàn bộ mảng, dùng bộ nhớ `O(n)`; phần dữ liệu phần tử chiếm khoảng 1,6 MB nếu mỗi `long long` chiếm 8 byte.

Phân tích bậc tăng trưởng và lượng dữ liệu cho thấy lời giải phù hợp với ràng buộc minh họa. Thời gian thực tế vẫn phụ thuộc môi trường chấm; không suy ra một thời gian chạy chính xác chỉ từ ký hiệu `O(n)`.

### 5.8. Bộ kiểm thử có mục đích

| Mảng | K | Kết quả | Điều được kiểm tra |
|---|---:|---:|---|
| `[0]` | 0 | 1 | Đoạn một phần tử, giá trị 0 |
| `[5]` | 4 | 0 | Cửa sổ phải trở thành rỗng |
| `[0,0,0]` | 0 | 6 | Nhiều điểm bắt đầu cùng hợp lệ |
| `[4,5,6]` | 3 | 0 | Không có đoạn hợp lệ |
| `[1,2,3]` | 6 | 6 | Mọi đoạn đều hợp lệ |
| `[2,0,3,1]` | 3 | 6 | Thu hẹp nhiều lần, có số 0 |
| 200000 số 0 | 0 | 20000100000 | Đáp án cần 64 bit |

Thử thêm mảng nhỏ với phần tử trong khoảng 0 đến 5, đối chiếu với vét cạn. Nếu phát hiện sai, thu nhỏ bằng cách bỏ bớt phần tử và giảm giá trị nhưng vẫn giữ sự khác biệt giữa hai lời giải.

### 5.9. Bài học chuyển giao

Không ghi đơn thuần “đã học sliding window”. Một kết luận dùng lại được là:

> Khi các phần tử không âm, thêm bên phải không làm tổng giảm và bỏ bên trái không làm tổng tăng. Với mỗi điểm cuối, các điểm bắt đầu hợp lệ tạo thành một đoạn liên tiếp; có thể đếm bằng độ dài đoạn đó.

Nếu cho phép số âm, tính chất trên không còn đúng. Chẳng hạn `[4, -3]`, `K = 2`: đoạn `[4]` không hợp lệ, nhưng mở rộng thành `[4, -3]` lại hợp lệ. Cách loại vĩnh viễn điểm bắt đầu như trên không còn được bảo đảm đúng. Cần phân tích lại bài toán, không mang nguyên khuôn hai con trỏ sang.

## 6. Đọc kết quả chấm để tìm nguyên nhân

Kết quả chấm là bằng chứng về một lần nộp, không phải lời chẩn đoán đầy đủ.

| Kết quả | Việc nên kiểm tra trước | Tránh làm |
|---|---|---|
| Wrong Answer (WA) | Cách hiểu đề, phản ví dụ, biên chỉ số, kiểu số, công thức đếm | Đổi ngẫu nhiên `<` thành `<=` rồi nộp lại |
| Time Limit Exceeded (TLE) | Tổng số thao tác, nhiều bộ test, dữ liệu gây vòng lặp dài | Chỉ thêm tối ưu nhập xuất khi thuật toán vẫn quá chậm |
| Memory Limit Exceeded (MLE) | Kích thước mảng, bảng trạng thái, bản sao dữ liệu, bộ nhớ qua nhiều test | Chỉ giảm một hằng số mà không tính lượng bộ nhớ |
| Runtime Error (RE) | Truy cập ngoài mảng, đệ quy sâu, chia cho 0, trạng thái chưa khởi tạo | Giả định rằng thuật toán đúng nên lỗi không đáng kể |
| Accepted (AC) | Khả năng giải thích và cài lại không nhìn lời giải | Coi mọi lần AC đều là giải độc lập |

Tên kết quả cụ thể có thể khác giữa các hệ thống chấm. Nếu hệ thống chỉ báo WA mà không cung cấp đầu vào, tự tạo ca nhỏ và dùng bộ đối chiếu; không cần chờ có test chính thức mới phân tích tiếp.

Ví dụ ở phần trên, WA có thể do đếm thiếu, cũng có thể do tràn `answer`. Sửa được một nguyên nhân không chứng minh các nguyên nhân khác đã biến mất. Sau mỗi thay đổi, chạy lại cả các ca đã từng đúng.

## 7. Ghi lại một bài upsolve để lần sau dùng được

Một bản ghi nên ngắn nhưng nêu được hành động cụ thể:

```text
Bài: Đếm đoạn con có tổng không vượt K
Trạng thái trong thi: WA, đã có ý tưởng cửa sổ
Nút thắt: Chưa đếm tất cả điểm bắt đầu cho mỗi điểm cuối
Trợ giúp đã dùng: Gợi ý về tính đơn điệu, chưa xem code
Điều kiện then chốt: a[i] không âm
Ý tưởng: Thu hẹp đến trái nhất hợp lệ, cộng right - left + 1
Chứng minh cần nhớ: Điểm bắt đầu đã bị loại không trở lại hợp lệ
Độ phức tạp: O(n) thời gian, O(n) bộ nhớ ở bản lưu mảng
Ca bắt lỗi: [0,0,0], K=0, đáp án 6
Rủi ro cài đặt: Dùng while; answer cần 64 bit
Kiểm tra lại: Tự cài từ đầu, không mở ghi chú
```

Nên tách rõ ba trạng thái:

- **AC có trợ giúp:** đã hoàn thành chương trình, biết mình đã xem gì.
- **Đã giải thích được:** tự trình bày được ý tưởng, điều kiện, chứng minh và độ phức tạp.
- **Đã tái hiện độc lập:** sau một khoảng nghỉ, tự giải và cài lại được.

Không cần hạ thấp giá trị của AC có trợ giúp. Nó vẫn là tiến bộ, miễn không ghi nhầm thành năng lực giải độc lập.

## 8. Đặt upsolve vào lộ trình luyện tập

Một chu kỳ tham khảo:

1. **Ngay sau thi hoặc buổi gần nhất:** ghi lại các nút thắt khi ký ức còn rõ; chọn một hoặc hai bài ưu tiên.
2. **Buổi upsolve tập trung:** hoàn thành quy trình từ lời giải chậm đến kiểm thử và AC; ghi mức trợ giúp thực tế.
3. **Sau vài ngày:** làm lại một bài quan trọng từ đề trống, không mở code cũ.
4. **Sau khoảng một tuần:** chọn một bài biến thể để kiểm tra khả năng nhận diện điều kiện áp dụng.

Các mốc này có thể điều chỉnh theo quỹ thời gian. Điều quan trọng là lần giải lại thực sự diễn ra sau một khoảng nghỉ, không phải gõ lại ngay khi code còn nằm trong trí nhớ ngắn hạn.

Nếu không giải lại được, xác định đang quên điều gì:

- Quên tín hiệu nhận diện: ghi lại điều kiện của đề dẫn tới thuật toán.
- Quên chứng minh: luyện giải thích bằng một ví dụ và bất biến.
- Quên cài đặt: viết lại từ giả mã, tạo test biên trước.
- Mắc kiến thức nền: tách một buổi học nền, rồi quay về đúng bài.

Theo dõi chất lượng thay vì chỉ số bài AC. Hai dấu hiệu tiến bộ hữu ích là: cần ít trợ giúp hơn để hoàn thành bài tương tự, và tự tìm được ca sai trước khi nộp.

## 9. Bài thực hành và phần tự đối chiếu

### Nhiệm vụ

Dùng bài đếm đoạn con trong mục 5, chưa nhìn lại code:

1. Viết một lời giải vét cạn cho mảng nhỏ.
2. Giải thích vì sao với `n = 200000` không nên dùng cách duyệt mọi đoạn.
3. Tự viết lời giải hai con trỏ, kèm bất biến.
4. Tạo ít nhất bốn ca kiểm thử, mỗi ca nhắm vào một rủi ro khác nhau.
5. Đối chiếu hai lời giải trên các mảng nhỏ.
6. Ghi lại mức trợ giúp bạn thực sự dùng.
7. Nêu một thay đổi điều kiện khiến lời giải không còn được bảo đảm đúng.

Nếu đã biết bài này, dùng một bài chưa hoàn thành của chính bạn và thực hiện cùng quy trình. Không đọc editorial trước khi ghi lại ý tưởng cũ và nút thắt.

### Tự đối chiếu sau khi làm

- Vét cạn xét `n(n+1)/2` đoạn, có thời gian `O(n²)`.
- Hai con trỏ dựa vào tính không âm, không chỉ dựa vào việc đề yêu cầu đoạn liên tiếp.
- Sau thu hẹp, số đoạn mới là `right - left + 1`; đoạn rỗng không được đếm.
- Các rủi ro cần có test gồm nhiều số 0, không có đoạn hợp lệ, phải thu hẹp nhiều lần và đáp án vượt 32 bit.
- Khi cho phép số âm, một điểm bắt đầu từng không hợp lệ có thể trở lại hợp lệ sau khi mở rộng, nên lập luận loại vĩnh viễn bị phá vỡ.
- Nếu đã xem ý tưởng hoặc code, ghi rõ mức trợ giúp thay vì đánh dấu “tự giải”.

## 10. Checklist kết thúc

Một bài upsolve được xử lý có chất lượng khi bạn trả lời được:

- [ ] Tôi biết vì sao mình chưa hoàn thành bài trong kỳ thi.
- [ ] Tôi đã phân biệt lỗi đọc đề, lỗi thuật toán và lỗi cài đặt.
- [ ] Tôi giải thích được điều kiện áp dụng và tính đúng đắn.
- [ ] Tôi kiểm tra được thời gian, bộ nhớ và miền giá trị số.
- [ ] Tôi có ít nhất một ca kiểm thử gắn với lỗi hoặc giả thuyết sai ban đầu.
- [ ] Tôi ghi đúng mức trợ giúp đã dùng.
- [ ] Tôi có một lần tái hiện độc lập, hoặc ghi rõ việc đó còn chưa thực hiện.

**Điểm kết thúc không phải là “đã xem đáp án”, mà là biết mình đã học được gì, kiểm chứng được điều gì và còn phải luyện lại điều gì.**

