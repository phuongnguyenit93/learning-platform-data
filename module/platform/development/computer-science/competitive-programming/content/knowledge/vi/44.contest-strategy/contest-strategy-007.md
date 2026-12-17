# Phân công, trao đổi và rà soát chéo trong thi đấu đội

## Mục tiêu bài học

Trong thi đấu lập trình theo đội, một lời giải đúng chưa chắc đã tạo ra một lượt nộp hiệu quả. Hai người có thể cùng làm một bài mà không biết nhau, một ý tưởng tốt có thể bị cài đặt sai khi bàn giao, hoặc cả đội có thể chờ máy trong khi không ai kiểm tra chứng minh.

Bài học này hướng dẫn tổ chức công việc để đội chuyển từ đọc đề đến lời giải được hệ thống chấm chấp nhận với ít thời gian chờ và ít lỗi truyền đạt hơn. Sau bài học, bạn cần làm được bốn việc:

- Giao mỗi bài cho một người chịu trách nhiệm chính, nhưng vẫn tận dụng người hỗ trợ.
- Bàn giao ý tưởng kèm giả thiết, chứng minh, độ phức tạp và ca kiểm thử.
- Rà soát chéo đúng chỗ trước khi dùng thời gian máy hoặc nộp bài.
- Cập nhật trạng thái và đổi phân công khi một hướng giải không còn triển vọng.

Các quy trình dưới đây phù hợp để luyện giải đề trong giới hạn thời gian và bộ nhớ. Khi áp dụng vào cuộc thi cụ thể, đội phải điều chỉnh theo thể lệ: số người, số máy, cách tính điểm, quyền dùng tài liệu và công cụ, quyền trao đổi, cũng như thông tin hệ thống chấm cung cấp.

## 1. Tối ưu tiến độ của đội, không chỉ tốc độ của từng người

Giả sử một đội ba người có một máy dùng chung. Người đang gõ mã không nhất thiết là người duy nhất đang làm việc có ích. Hai người còn lại có thể:

- Đọc và phân loại các bài chưa có người phụ trách.
- Chứng minh hướng giải cho bài sắp được cài đặt.
- Tạo phản ví dụ cho giả thiết đang dùng.
- Kiểm tra mã in ra giấy hoặc rà soát cùng người gõ nếu thể lệ cho phép.
- Chuẩn bị dữ liệu vào và kết quả mong đợi cho lượt kiểm thử tiếp theo.

Nút thắt có thể thay đổi theo thời điểm. Lúc đầu, đội thiếu thông tin về đề; giữa buổi, máy có thể là tài nguyên khan hiếm; cuối buổi, đội thiếu thời gian để kiểm tra và nộp lại. Phân công tốt phải phản ứng với nút thắt hiện tại.

Một cách đánh giá đơn giản là hỏi:

> Việc tiếp theo của tôi có giúp đội sớm có thêm một lời giải được kiểm chứng, hoặc tránh được một rủi ro đáng kể không?

Điều này không có nghĩa mọi người luôn phải làm ba bài khác nhau. Hai người cùng xử lý một bài là hợp lý nếu một người tìm phản ví dụ hoặc kiểm tra một bước chứng minh quan trọng. Vấn đề cần tránh là **trùng việc ngoài ý muốn**, không phải mọi hình thức làm chung.

## 2. Tạo bản đồ công việc chung ngay từ đầu

### 2.1. Mỗi bài có một người phụ trách chính

Người phụ trách chính có trách nhiệm:

1. Đọc đầy đủ đề và ràng buộc của bài.
2. Giữ thông tin mới nhất về hướng giải.
3. Báo rõ điều đã biết, điều chưa chứng minh và điểm đang mắc.
4. Đề nghị cài đặt, nhờ rà soát hoặc bàn giao khi phù hợp.
5. Cập nhật kết quả sau mỗi lượt nộp.

“Phụ trách” không có nghĩa là độc quyền bài đó. Thành viên khác vẫn có thể hỗ trợ, nhưng cần thống nhất ai đang làm bước nào. Nếu đổi người phụ trách, cả hai xác nhận việc bàn giao để không có bài bị bỏ quên.

Không nên chỉ giao “bạn giỏi đồ thị làm mọi bài đồ thị”. Năng lực chuyên môn là một yếu tố, nhưng còn phải xét độ sẵn sàng, mức độ chắc chắn của ý tưởng, độ dài phần cài đặt và việc người đó có đang giữ một bài khác hay không.

### 2.2. Bảng trạng thái tối thiểu

Đội có thể dùng giấy hoặc công cụ được phép. Bảng nên đủ ngắn để cập nhật trong vài giây:

| Bài | Người chính | Trạng thái | Điều đã chắc | Bước tiếp theo |
|---|---|---|---|---|
| A | An | Đã chấp nhận | Không còn việc sửa | Đóng bài |
| B | Bình | Sẵn sàng cài đặt | Đã chứng minh, đã rà soát | Chờ máy |
| C | Chi | Đang phân tích | Có thuật toán bậc hai | Tìm cách giảm độ phức tạp |
| D | An | Đang đọc | Chưa phân loại | Báo lại ràng buộc chính |

Nên phân biệt các trạng thái:

- **Chưa đọc:** chưa có đủ thông tin để đánh giá.
- **Đang phân tích:** có người làm nhưng chưa đủ cơ sở để cài đặt.
- **Chờ rà soát:** đã có ý tưởng, cần kiểm tra độc lập.
- **Sẵn sàng cài đặt:** thuật toán, điều kiện áp dụng và chi phí đã rõ.
- **Đang cài đặt / kiểm thử:** đang dùng tài nguyên thực thi.
- **Đã nộp, chờ kết quả:** cần gắn với đúng phiên bản mã.
- **Đang sửa:** đã có kết quả không được chấp nhận và có nhiệm vụ điều tra.
- **Tạm dừng:** ghi rõ điểm mắc và điều kiện để quay lại.
- **Đã chấp nhận:** hệ thống đã chấp nhận bài; chưa sửa tiếp nếu không có lý do.

“Có ý tưởng” không phải một trạng thái đủ rõ. Một ý tưởng chưa chứng minh và một lời giải chỉ còn gõ mã có nhu cầu hỗ trợ rất khác nhau.

### 2.3. Thống nhất tín hiệu trao đổi

Trước khi luyện hoặc thi, đội nên thống nhất các tín hiệu ngắn:

- “Cần phản biện hai phút”: xin kiểm tra một ý tưởng có mục tiêu rõ.
- “Có lỗi chặn”: phát hiện sai giả thiết hoặc mã đang chuẩn bị nộp sai nghiêm trọng.
- “Đặt lượt máy”: đã sẵn sàng cài đặt, kèm thời lượng ước tính.
- “Bàn giao”: chuyển trách nhiệm chính, không chỉ chuyển một mẩu ý tưởng.
- “Tạm dừng”: dừng có ghi chú, không để người khác tưởng bài vẫn tiến triển.

Đây là quy ước nội bộ, không phải lời nhắc để cả đội liên tục ngắt nhau. Việc không khẩn cấp có thể chờ đến điểm dừng tự nhiên.

## 3. Phân công theo mức độ sẵn sàng và nút thắt

### 3.1. Tách vai trò theo công việc, không cố định theo người

Một bài thường có các vai trò sau:

| Vai trò | Sản phẩm cần tạo |
|---|---|
| Người phân tích | Mô hình, thuật toán, lý do đúng, độ phức tạp |
| Người cài đặt | Mã bám sát thuật toán đã thống nhất |
| Người phản biện | Phản ví dụ, điểm thiếu trong chứng minh, lỗi biên |
| Người kiểm thử | Bộ test có kết quả mong đợi, so sánh với mã |
| Người điều phối | Trạng thái chung, lượt máy, các điểm cần quyết định |

Một thành viên có thể đảm nhiệm nhiều vai trò và đổi vai trò theo bài. Không nhất thiết cần một người điều phối toàn thời gian; đội nhỏ có thể chọn một người duy trì bảng trong từng giai đoạn.

Người mạnh về thuật toán không phải lúc nào cũng nên ngồi máy. Nếu họ có thể giải phóng hai bài đang mắc về ý tưởng, việc để người khác cài đặt một lời giải đã rõ có thể tốt hơn.

### 3.2. Ưu tiên bài có đường đi rõ đến lượt nộp

Khi hai bài cùng chờ máy, đội nên trao đổi các thông tin:

- Ý tưởng đã được chứng minh đến đâu?
- Còn bao nhiêu phần chưa cài đặt?
- Có ca kiểm thử độc lập chưa?
- Rủi ro lỗi cài đặt hoặc quá giới hạn tài nguyên là gì?
- Chi phí còn lại ước tính là bao nhiêu?
- Kết quả bài đó có giá trị thế nào theo cách tính điểm của cuộc thi?

Không có thứ tự cố định đúng cho mọi thể lệ. Trong cuộc thi chấm theo số bài được chấp nhận, một bài ngắn đã chắc thường đáng ưu tiên hơn bài dài còn thiếu lập luận. Trong cuộc thi có điểm thành phần, giá trị của một phương án chưa tối ưu có thể khác. Đội phải biết quy tắc chấm trước khi chọn.

Ước lượng thời gian chỉ dùng để so sánh và điều phối, không phải lời cam kết tuyệt đối. Khi vượt đáng kể ước lượng, người đang làm cần báo lại phần còn thiếu thay vì im lặng giữ máy.

### 3.3. Đặt điểm kiểm tra khi mắc kẹt

Thay vì “cứ nghĩ tiếp”, hãy xác định một nhiệm vụ nhỏ và mốc xem lại:

> “Mình kiểm tra xem quan hệ này có đơn điệu không. Sau khoảng vài phút, nếu chưa có chứng minh hoặc phản ví dụ thì nhờ một người đọc lại.”

Tại điểm kiểm tra, có ba hướng:

1. **Tiếp tục:** vừa có tiến triển cụ thể, chẳng hạn loại được một trường hợp hoặc chứng minh được bổ đề.
2. **Đổi cách làm:** giả thiết vừa bị bác bỏ, cần chuyển mô hình hoặc thuật toán.
3. **Tạm dừng / chuyển người:** chưa có tiến triển, trong khi còn việc khác có triển vọng hơn.

Không đổi bài chỉ vì một khoảng thời gian cứng đã hết. Cũng không tiếp tục chỉ vì đã đầu tư nhiều thời gian. Quyết định nên dựa trên phần việc còn lại và cơ hội hiện tại của đội.

## 4. Bàn giao ý tưởng bằng một hợp đồng ngắn

Một lời bàn giao như “dùng hai con trỏ là được” không đủ để người khác cài đặt an toàn. Tên thuật toán không cho biết điều kiện đúng, cách xử lý biên hoặc thứ tự cập nhật.

Một bản bàn giao tốt có sáu phần:

1. **Đầu vào và đầu ra:** cần tính chính xác đại lượng nào?
2. **Điều kiện áp dụng:** tính không âm, đồ thị có hướng, dữ liệu đã sắp xếp hay các giả thiết khác.
3. **Thuật toán:** các bước, trạng thái được lưu và thứ tự cập nhật.
4. **Lý do đúng:** bất biến hoặc lập luận giải thích tại sao không bỏ sót và không đếm thừa.
5. **Tài nguyên:** thời gian, bộ nhớ, miền giá trị của các biến lớn.
6. **Kiểm thử và điểm chưa chắc:** test nhỏ, test biên, điều còn cần kiểm tra.

Có thể dùng mẫu sau:

```text
Bài:
Người chính / người nhận:

Cần tính:
Ràng buộc quyết định:
Ý tưởng và điều kiện áp dụng:
Bất biến hoặc lý do đúng:
Các bước cài đặt:
Độ phức tạp và kiểu số:
Test phân biệt các lỗi dễ mắc:
Điểm chưa chắc:
Bước tiếp theo:
```

Đặc biệt, không giấu “điểm chưa chắc” để lời giải nghe thuyết phục hơn. Một giả thiết được nêu rõ sẽ được kiểm tra nhanh hơn một lỗ hổng chỉ lộ ra sau nhiều lượt nộp.

### Xác nhận vòng kín

Sau khi nghe bàn giao, người nhận nói lại phần cốt lõi:

> “Mình hiểu là chỉ áp dụng vì mọi phần tử không âm; thu hẹp bằng vòng lặp đến khi tổng hợp lệ; sau đó mới cộng số đoạn kết thúc tại vị trí phải.”

Người phân tích xác nhận hoặc sửa ngay. Cách này phát hiện hiểu nhầm sớm hơn câu hỏi “hiểu chưa?”, vốn thường chỉ nhận được câu trả lời “rồi”.

## 5. Rà soát chéo: kiểm tra độc lập trước, đọc cùng sau

Rà soát chéo không phải ngồi nhìn người khác gõ mã rồi đồng ý với họ. Người rà soát cần có cơ hội xây dựng mô hình của mình và tìm điểm sai.

Một quy trình ngắn gồm hai lớp.

### 5.1. Lớp thứ nhất: rà soát thuật toán

Trước khi đọc chi tiết mã, người phản biện kiểm tra:

- Bài toán được diễn đạt lại có trùng yêu cầu đề không?
- Thuật toán có phụ thuộc vào giả thiết nào không được đề bảo đảm?
- Mọi đầu vào hợp lệ có được xử lý không?
- Có bước nào chỉ là trực giác nhưng đang được xem như chứng minh?
- Độ phức tạp có tính tổng trên toàn bộ dữ liệu vào, kể cả nhiều bộ test, không?
- Trạng thái có đủ thông tin để quyết định bước sau không?
- Với bài đếm, mỗi đối tượng hợp lệ được tính đúng một lần bằng cách nào?

Câu phản biện hữu ích chỉ vào một mệnh đề cụ thể:

> “Tại sao sau khi tăng đầu phải, đầu trái không bao giờ phải lùi lại?”

Câu “mình thấy hơi sai” không giúp người phân tích biết phải kiểm tra chỗ nào.

### 5.2. Lớp thứ hai: rà soát cài đặt

Khi thuật toán đã rõ, kiểm tra mã có thực hiện đúng hợp đồng không:

- Chỉ số bắt đầu và kết thúc, đoạn đóng hay nửa mở.
- Thứ tự cập nhật trạng thái và tính kết quả.
- Điều kiện so sánh nghiêm ngặt hay không nghiêm ngặt.
- Dữ liệu có được khởi tạo lại giữa các bộ test không?
- Kiểu số của biến và của biểu thức trung gian.
- Độ sâu đệ quy, kích thước mảng, vùng nhớ cấp phát.
- Định dạng đầu vào, đầu ra và số lượng kết quả cần in.
- Các nhánh đặc biệt: dữ liệu nhỏ nhất, kết quả rỗng, không có lời giải.

Không cần hai người đọc mọi dòng theo cùng một thứ tự. Có thể chia mục tiêu: một người bám bất biến của vòng lặp, người khác kiểm tra kiểu số và test biên. Tuy vậy, mỗi lượt kiểm tra phải gắn với đúng bản mã dự định nộp.

### 5.3. Khi có bất đồng

Không bỏ phiếu xem thuật toán đúng hay sai. Chuyển bất đồng thành một việc kiểm chứng:

1. Viết rõ mệnh đề đang tranh luận.
2. Liệt kê điều kiện của mệnh đề.
3. Tìm phản ví dụ nhỏ hoặc viết chứng minh.
4. Nếu cần và được phép, dùng chương trình vét cạn trên dữ liệu nhỏ để so sánh.

Thử nghiệm nhiều ca có thể tìm lỗi, nhưng việc chưa tìm thấy phản ví dụ không tự biến thành chứng minh tổng quát.

Nếu không giải quyết được ngay, ghi chính xác điểm còn mở. Đừng giao cài đặt như thể toàn bộ thuật toán đã được xác nhận.

## 6. Ví dụ xuyên suốt: đếm đoạn con có tổng không vượt ngưỡng

### 6.1. Đề bài để đội cùng phân tích

Cho mảng gồm `n` số nguyên không âm và một ngưỡng `K`. Hãy đếm số đoạn con liên tiếp **không rỗng** có tổng không vượt quá `K`.

Ràng buộc:

- `1 ≤ n ≤ 200 000`.
- `0 ≤ a[i] ≤ 10^9`.
- `0 ≤ K ≤ 10^14`.

Trong ví dụ này, giả sử đội ba người có một máy: An phân tích, Bình cài đặt, Chi rà soát và chuẩn bị test. Đây là cách phân công cho riêng bài này, không phải vai trò cố định cho cả cuộc thi.

### 6.2. Bàn giao ban đầu và câu hỏi phản biện

An báo: “Hai con trỏ, mỗi con trỏ chỉ tăng, nên thời gian tuyến tính.”

Chi chưa đồng ý ngay mà hỏi:

- Vì sao tăng đầu trái chỉ làm tổng giảm hoặc giữ nguyên?
- Khi có số 0, có còn đếm đủ các vị trí bắt đầu không?
- Nếu một phần tử lớn hơn `K`, cửa sổ có thể trở thành rỗng không?
- Đáp án lớn nhất có vừa số nguyên 32 bit không?

Những câu hỏi này kiểm tra đúng điều kiện và cách đếm, thay vì yêu cầu An nhắc lại tên thuật toán.

### 6.3. Hợp đồng được thống nhất

Gọi cửa sổ hiện tại là đoạn `[l, r]`, với chỉ số bắt đầu từ 0.

Với mỗi `r`:

1. Thêm `a[r]` vào tổng.
2. Khi tổng lớn hơn `K`, bỏ phần tử đầu trái và tăng `l`.
3. Cộng `r - l + 1` vào đáp án.

Nếu đã bỏ hết phần tử, `l = r + 1`, số cộng thêm bằng 0.

**Vì sao được dùng hai con trỏ?**

Do các phần tử không âm, bỏ phần tử bên trái không thể làm tổng tăng. Khi đã tìm được đầu trái nhỏ nhất hợp lệ ở một bước, những vị trí đã bị loại trước đó không thể trở nên hợp lệ sau khi thêm một phần tử không âm mới ở bên phải.

Sau vòng thu hẹp tại vị trí `r`:

- Mọi vị trí bắt đầu từ `l` đến `r` đều hợp lệ, vì bỏ tiếp các phần tử không âm không làm tổng tăng.
- Mọi vị trí bắt đầu trước `l` đều không hợp lệ: chúng đã bị loại khi tổng còn quá lớn và việc mở rộng bên phải không thể làm tổng giảm.

Vậy có đúng `r - l + 1` đoạn hợp lệ kết thúc tại `r`. Mỗi đoạn con có một đầu phải duy nhất nên không bị đếm hai lần.

**Tài nguyên:**

- Mỗi đầu mút tăng tối đa `n` lần, thời gian `O(n)`.
- Nếu lưu mảng để truy cập phần tử bị bỏ, bộ nhớ là `O(n)`; phần trạng thái phụ của thuật toán là `O(1)`.
- Tổng của cả mảng tối đa `200 000 × 10^9 = 2 × 10^14`.
- Đáp án tối đa là `n(n + 1)/2`, bằng `20 000 100 000` khi `n = 200 000`.

Vì vậy tổng, ngưỡng và đáp án cần kiểu số nguyên đủ rộng. Trong mã C++17 dưới đây, chúng dùng `long long`.

### 6.4. Test được chuẩn bị trước khi đọc mã

Chi đưa cho Bình các test kèm mục tiêu:

| Mảng | K | Đáp án | Điều cần phát hiện |
|---|---:|---:|---|
| `[2]` | 2 | 1 | Dùng nhầm `< K` thay vì `≤ K` |
| `[3]` | 2 | 0 | Cửa sổ rỗng sau thu hẹp |
| `[0, 0, 0]` | 0 | 6 | Số 0 và nhiều đầu trái cùng hợp lệ |
| `[1, 1, 3]` | 3 | 4 | Cần thu hẹp nhiều lần, không chỉ một lần |
| `[0, 2, 0, 1]` | 2 | 8 | Kết hợp số 0 và đổi đầu trái |

Với test cuối:

- Có 4 đoạn độ dài 1 hợp lệ.
- Có 3 đoạn độ dài 2 hợp lệ.
- Có 1 đoạn độ dài 3 hợp lệ: `[0, 2, 0]`.
- Đoạn độ dài 4 có tổng 3 nên không hợp lệ.

Tổng là `4 + 3 + 1 = 8`.

Ca lớn gồm toàn số 0 với `n = 200 000`, `K = 0` phải cho `20 000 100 000`; đây là test cho kiểu của đáp án, không cần liệt kê thủ công mọi đoạn.

### 6.5. Mã sau khi thống nhất hợp đồng

Giả sử định dạng đầu vào là một dòng chứa `n K`, tiếp theo là `n` phần tử. In một số nguyên là đáp án.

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
    for (long long &x : a) cin >> x;

    int l = 0;
    long long sum = 0;
    long long answer = 0;

    for (int r = 0; r < n; ++r) {
        sum += a[r];

        while (l <= r && sum > K) {
            sum -= a[l];
            ++l;
        }

        answer += r - l + 1;
    }

    cout << answer << '\n';
}
```

Chi rà soát ba điểm trước khi Bình nộp:

1. Mã dùng `while`, không phải `if`, để cửa sổ thực sự hợp lệ trước khi đếm.
2. `answer` và `sum` là `long long`; biểu thức số đoạn mỗi bước nằm trong miền của `int`, sau đó được cộng vào biến rộng.
3. Đề bảo đảm không có số âm. Nếu đổi yêu cầu cho phép số âm, lập luận hai con trỏ này không còn được bảo đảm.

Một test có số âm không phải test hợp lệ của đề hiện tại. Nó chỉ giúp giải thích vì sao điều kiện không âm phải nằm trong bản bàn giao.

### 6.6. Giá trị của cách làm việc này

An không cần đứng cạnh máy suốt quá trình gõ. Bình không phải đoán ý nghĩa công thức. Chi không chỉ chạy lại ví dụ trong đề mà kiểm tra những chỗ dễ sai theo lập luận.

Bài được chia thành các sản phẩm có thể kiểm tra: hợp đồng thuật toán, mã và tập test có đáp án. Đó là điểm khác biệt giữa làm việc song song có phối hợp và ba người cùng nhìn một màn hình.

## 7. Quản lý máy và phiên bản mã

### 7.1. Đặt lượt máy kèm mức độ sẵn sàng

Lời xin máy nên có nội dung như:

> “Bài B đã được rà soát, cần cài khoảng 10 phút; còn hai test biên đã ghi sẵn.”

Thông tin này tốt hơn “cho mình máy”, vì cả đội biết mức sẵn sàng và có thể so sánh với các bài đang chờ. Con số chỉ là ước lượng; nếu đang sửa một lỗi gần xác định được, đội có thể quyết định tiếp tục thay vì đổi người ngay.

Khi rời máy, bàn giao:

- File nào là bản đang dùng?
- Đã biên dịch chưa?
- Đã chạy những test nào?
- Có thay đổi nào chưa kiểm tra?
- Có lượt nộp nào đang chờ kết quả?
- Người tiếp theo được sửa gì?

Nếu cuộc thi cho nhiều máy hoặc có kho mã được phép, vẫn cần quy ước quyền chỉnh sửa. Tránh hai người thay cùng một đoạn mã mà không biết ai giữ bản mới nhất.

### 7.2. Gắn kết quả chấm với đúng bản nộp

Sau mỗi lần nộp, ghi ngắn:

```text
Bài / file:
Lượt nộp hoặc dấu mốc phiên bản:
Thay đổi từ lần trước:
Kết quả:
Giả thuyết lỗi:
Người đang điều tra:
```

Không suy luận về mã hiện tại từ kết quả của một bản cũ. Nếu đã thay đổi mã trong lúc chờ chấm, phải biết kết quả vừa về thuộc phiên bản nào.

Khi nhận kết quả:

- **Sai đáp án:** tìm khác biệt giữa yêu cầu, chứng minh và cài đặt; cố tạo test nhỏ làm lộ sai lệch.
- **Quá thời gian:** xem lại độ phức tạp thực tế, tổng kích thước dữ liệu và các thao tác ẩn trong vòng lặp.
- **Lỗi thực thi:** xem giới hạn chỉ số, bộ nhớ, chia cho 0, độ sâu đệ quy và các thao tác không hợp lệ.
- **Quá bộ nhớ:** kiểm tra kích thước cấu trúc, bản sao dữ liệu và thời điểm giữ nhiều vùng nhớ.
- **Được chấp nhận:** cập nhật bảng và giải phóng việc liên quan đến bài.

Các loại kết quả này định hướng điều tra, không tự chỉ ra một nguyên nhân duy nhất. Tránh việc cả đội sửa ngẫu nhiên nhiều chỗ chỉ vì một kết quả chấm.

## 8. Trao đổi dưới áp lực mà không làm gián đoạn cả đội

### 8.1. Báo cáo ngắn nhưng có nội dung

Một cập nhật nên trả lời ba câu: đã có gì, đang mắc gì, cần ai làm gì.

```text
Đã có: thuật toán O(n log n), đã chứng minh phần chọn tham lam.
Đang mắc: chưa xử lý các phần tử bằng nhau.
Cần: một người tìm phản ví dụ cho cách phá hòa hiện tại.
```

Báo “khó quá” hoặc “sắp xong” không đủ để người điều phối quyết định. Nếu đang cài đặt, hãy nói phần còn lại: “xong đọc dữ liệu và lõi xử lý, chưa kiểm tra nhánh không có đáp án”.

### 8.2. Ngắt lời theo mức độ khẩn cấp

Có thể chia thành ba mức:

- **Cần nói ngay:** phát hiện giả thiết sai, nộp nhầm bài, hoặc bản sắp nộp có lỗi rõ ràng.
- **Cần tại điểm dừng gần nhất:** muốn nhờ rà soát, có hướng giải khác, cần đặt lượt máy.
- **Có thể ghi lại:** nhận xét cải tiến mã, ý tưởng chưa chắc, việc tổng kết sau buổi.

Khi góp ý, mô tả lỗi của lời giải thay vì đánh giá người viết:

> “Ở test này, cửa sổ còn tổng 4 nhưng đã được đếm với K bằng 3.”

Thông tin cụ thể giúp đội sửa nhanh và giữ được khả năng trao đổi khi căng thẳng.

### 8.3. Không đồng thời sửa nhiều giả thuyết thiếu kiểm soát

Khi một bài bị sai, hãy phân việc theo giả thuyết:

- Một người kiểm tra lại ý tưởng và giả thiết.
- Một người thu nhỏ test gây lỗi.
- Một người kiểm tra mã đúng tại nhánh đang nghi ngờ.

Nếu tìm được lỗi, báo lại trước khi thay đổi hướng điều tra của cả đội. Mỗi thay đổi cần có lý do và kiểm tra hồi quy những test đã qua, đặc biệt nếu sửa điều kiện biên hoặc công thức đếm.

## 9. Điều chỉnh khi sắp hết thời gian

Thời gian còn lại ảnh hưởng đến cả cách phân công và phạm vi sửa:

1. **Đóng các việc đã hoàn tất.** Xác nhận bài được chấp nhận, không mất thời gian chỉnh đẹp mã đã nộp đúng.
2. **Chọn ít mục tiêu khả thi.** Ưu tiên bài có đường đi rõ từ trạng thái hiện tại đến lượt nộp còn kiểm tra được.
3. **Giảm thay đổi lớn.** Việc viết lại toàn bộ thuật toán sát hạn thường mang rủi ro khác với sửa một lỗi đã có phản ví dụ.
4. **Dành thời gian cho thao tác cuối.** Biên dịch, chọn đúng bài và ngôn ngữ, nộp đúng file, kiểm tra hệ thống đã nhận.
5. **Giữ một người theo dõi trạng thái.** Tránh cả đội chỉ nhìn mã trong khi một lượt nộp cần được kiểm tra hoặc một bài khác đã sẵn sàng.

Không áp dụng cứng “cứ nộp thử vì không mất gì”. Tác động của lượt nộp sai phụ thuộc thể lệ, thời gian còn lại và mức độ chắc chắn của bản sửa.

## 10. Luyện quy trình và rút kinh nghiệm

Nên luyện cách phối hợp trong các buổi mô phỏng, không đợi đến cuộc thi mới thỏa thuận.

Sau mỗi buổi, chọn vài sự kiện cụ thể để xem lại:

| Dấu hiệu | Câu hỏi cần trả lời | Điều chỉnh có thể thử |
|---|---|---|
| Máy trống nhưng chưa có gì để cài | Ý tưởng có được chốt và chuyển giao kịp không? | Thêm trạng thái “chờ rà soát” |
| Nhiều người cùng đọc một bài | Có ai được giao chính thức chưa? | Ghi người chính ngay khi nhận bài |
| Mã đúng ý tưởng sai | Phản biện có kiểm tra điều kiện áp dụng không? | Bắt buộc nêu giả thiết khi bàn giao |
| Ý tưởng đúng mã sai nhiều lần | Test có nhằm vào bất biến và biên không? | Chuẩn bị test trước khi đọc mã |
| Đổi người rồi mất tiến độ | Bàn giao có ghi phần chưa làm không? | Dùng mẫu bàn giao ngắn |
| Giữ máy lâu mà không tiến triển | Có mốc báo lại và giả thuyết lỗi không? | Chia lượt sửa theo mục tiêu cụ thể |

Có thể ghi thời gian chờ máy, số lượt nộp lại do hiểu sai bàn giao và thời gian từ khi có ý tưởng đến khi nộp. Dùng các số liệu này để phát hiện điểm nghẽn, không để xếp hạng hoặc đổ lỗi cho từng người.

Mỗi buổi chỉ nên thử một vài thay đổi có thể quan sát. Nếu thay cả quy trình một lúc, đội sẽ khó biết điều gì thực sự giúp ích.

## 11. Bài tập tự luyện

### Tình huống

Một đội ba người có một máy và còn 55 phút:

- Bài P: An đã có thuật toán, chưa chứng minh một bước chọn tham lam; ước tính cài đặt 15 phút.
- Bài Q: Bình có lời giải đã được Chi kiểm tra, cài đặt khoảng 8 phút; test biên đã sẵn sàng.
- Bài R: Chi đang điều tra một lượt sai đáp án; có test nhỏ gây sai, nhưng chưa biết lỗi ý tưởng hay cài đặt.
- Máy vừa trống.

Hãy đề xuất phân công trong giai đoạn tiếp theo. Ghi rõ:

1. Ai dùng máy trước, vì sao?
2. Hai người còn lại tạo ra sản phẩm gì?
3. Mốc nào cần cập nhật lại quyết định?
4. Thông tin nào phải có trước khi đổi người dùng máy?

### Gợi ý tự đối chiếu

Một phương án hợp lý là cho Bình cài Q trước vì lời giải đã được kiểm tra và có test. An viết rõ mệnh đề tham lam đang thiếu, rồi kiểm tra chứng minh hoặc tìm phản ví dụ. Chi phân tích test nhỏ của R và ghi lại khác biệt giữa kết quả mong đợi với mã, thay vì chờ máy thụ động.

Sau lượt kiểm thử Q hoặc khi một người phát hiện lỗi chặn, đội cập nhật lại bảng. Nếu Q vượt ước lượng mà vẫn chưa xác định được phần còn lại, cần báo tình trạng để cân nhắc lượt máy. Nếu R xác định được một lỗi nhỏ chắc chắn, nó có thể trở thành ứng viên dùng máy kế tiếp. Nếu P chưa có chứng minh, không tự động chuyển sang cài chỉ vì đã đến lượt An.

Trước khi đổi người, lưu rõ file, trạng thái biên dịch, các test đã chạy, thay đổi chưa kiểm tra và lượt nộp đang chờ. Không có một thứ tự tối ưu duy nhất nếu chưa biết cách tính điểm và giá trị các bài; điều cần đánh giá là chất lượng thông tin dùng để quyết định.

## 12. Checklist mang vào buổi luyện

**Khi nhận bài**

- Có đúng một người chịu trách nhiệm chính.
- Đã đọc ràng buộc và xác định kết quả cần tính.
- Đã ghi bước tiếp theo, không chỉ ghi “đang làm”.

**Trước khi cài đặt**

- Nêu được điều kiện áp dụng và lý do đúng.
- Có độ phức tạp thời gian, bộ nhớ và kiểu số phù hợp.
- Người nhận có thể nói lại thuật toán.
- Có test nhỏ với đáp án độc lập và test biên có mục tiêu.

**Trước khi nộp**

- Thuật toán và cài đặt đã được kiểm tra ở hai lớp khác nhau.
- Bản mã dự định nộp là bản vừa biên dịch và kiểm thử.
- Đúng bài, đúng file, đúng ngôn ngữ và định dạng đầu ra.
- Có người theo dõi kết quả và cập nhật bảng.

**Khi tạm dừng hoặc bàn giao**

- Ghi điều đã chắc, điều chưa chắc và test đang dùng.
- Xác nhận người chịu trách nhiệm tiếp theo.
- Giải phóng tài nguyên không còn cần giữ.

Một đội phối hợp tốt không phải đội nói nhiều nhất hay luôn đồng ý nhanh nhất. Đó là đội làm cho trạng thái công việc rõ ràng, truyền đạt đủ để người khác tiếp tục và kiểm chứng những điểm có thể khiến cả lời giải thất bại.

