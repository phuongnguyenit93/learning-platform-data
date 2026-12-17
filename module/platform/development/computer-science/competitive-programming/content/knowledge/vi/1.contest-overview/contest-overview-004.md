# Phân biệt bài chuẩn, bài tương tác, bài xuất kết quả và bài tối ưu

Trước khi chọn thuật toán, cần biết mình phải nộp thứ gì, chương trình sẽ trao đổi dữ liệu với ai và hệ thống đánh giá kết quả theo tiêu chí nào. Một lời giải tính đúng vẫn có thể thất bại nếu được nộp sai dạng hoặc vi phạm giao thức tương tác.

Trong lập trình thi đấu, bốn tên gọi thường gặp là **bài chuẩn**, **bài tương tác**, **bài xuất kết quả** và **bài tối ưu**. Chúng không tạo thành bốn nhóm hoàn toàn tách biệt: ba tên đầu chủ yếu mô tả cách đưa dữ liệu và nộp lời giải; tính tối ưu mô tả mục tiêu của bài và đôi khi cả cơ chế tính điểm.

Bài học này giúp bạn nhận diện từng dạng, hiểu cách kiểm thử tương ứng và đọc phản hồi chấm để sửa lỗi đúng chỗ.

## 1. Phân loại theo hai câu hỏi độc lập

### Câu hỏi thứ nhất: lời giải được đưa tới hệ thống như thế nào?

| Dạng giao tiếp hoặc nộp bài | Thứ thường được nộp | Dữ liệu được xử lý thế nào? |
|---|---|---|
| Bài chuẩn, thường gọi là batch hoặc non-interactive | Mã nguồn chương trình hoặc phần cài đặt theo giao diện đề yêu cầu | Hệ thống cung cấp dữ liệu; chương trình tính và xuất đáp án, không hỏi thêm hệ thống |
| Bài tương tác, interactive | Mã nguồn chương trình | Chương trình gửi truy vấn hoặc hành động rồi nhận phản hồi từ một chương trình giám khảo |
| Bài xuất kết quả, output-only | Các tệp đáp án theo quy cách đề yêu cầu | Người giải có những bộ dữ liệu được công bố và tạo kết quả cho từng bộ trước khi nộp |

### Câu hỏi thứ hai: kết quả được đánh giá theo mục tiêu nào?

- **Đáp án phải thỏa điều kiện đầy đủ của bài:** có thể là một số đúng, một cấu hình hợp lệ hoặc một nghiệm tối ưu chính xác.
- **Đáp án được chấm theo chất lượng:** hệ thống có thể cho điểm từng mức tùy giá trị mục tiêu, bên cạnh kiểm tra tính hợp lệ.

Vì thế, “bài tối ưu” cần được đọc kỹ hơn. Có bài yêu cầu tìm giá trị nhỏ nhất chính xác và chỉ chấp nhận kết quả đúng. Có bài cho phép nộp nghiệm chưa tốt nhất rồi tính điểm theo chất lượng. Không thể suy ra cơ chế chấm chỉ từ động từ “tối thiểu hóa” hoặc “tối đa hóa”.

Ví dụ, một bài output-only có thể yêu cầu tìm một lịch làm việc có chi phí thấp. “Output-only” cho biết bạn nộp lịch dưới dạng tệp; “tối ưu” cho biết mục tiêu là giảm chi phí. Hai mô tả cùng áp dụng cho một bài.

## 2. Bài chuẩn: nhận dữ liệu rồi tính đáp án

### 2.1. Luồng làm việc

Ở dạng quen thuộc nhất, hệ thống chạy chương trình với một đầu vào và kiểm tra đầu ra:

```text
Dữ liệu kiểm thử → Chương trình của bạn → Kết quả → Bộ kiểm tra
```

Chương trình không đặt câu hỏi cho hệ thống để lấy thêm thông tin. Mọi dữ kiện cần thiết được cung cấp qua đầu vào theo đề, dù chương trình có thể đọc và xử lý lần lượt thay vì lưu toàn bộ một lúc.

Ví dụ:

```text
Nhiệm vụ: Cho n số nguyên, in tổng của chúng.

Đầu vào:
4
3 -2 8 1

Đầu ra:
10
```

Một cách cài đặt C++17:

```cpp
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    long long sum = 0;
    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        sum += x;
    }

    cout << sum << '\n';
    return 0;
}
```

Ví dụ này giả sử ràng buộc của đề bảo đảm tổng nằm trong miền biểu diễn của `long long`. Khi làm bài thật, phải kiểm tra điều đó từ miền giá trị và số lượng phần tử.

### 2.2. Không phải mọi bài chuẩn đều có một chuỗi đầu ra duy nhất

Có bài cho phép nhiều cấu hình hợp lệ. Chẳng hạn, đề yêu cầu in bất kỳ cách chia nhóm nào thỏa điều kiện; hệ thống có thể dùng một bộ kiểm tra riêng để xác minh tính hợp lệ thay vì so sánh nguyên văn với một tệp đáp án.

Điều này vẫn là bài chuẩn nếu chương trình chỉ nhận dữ liệu rồi xuất kết quả, không đối thoại với giám khảo.

Đối với số thực, đề có thể quy định sai số. Đối với nhiều đáp án, đề có thể quy định thứ tự hoặc tiêu chí kiểm tra. Hãy làm theo phần đầu ra và phần chấm điểm, không tự giả định cách so sánh.

### 2.3. Cách kiểm thử phù hợp

Bạn có thể chuẩn bị một tệp đầu vào, chạy chương trình và kiểm tra kết quả. Những nhóm kiểm thử quan trọng gồm:

- Kích thước nhỏ nhất và các trường hợp đặc biệt được phép.
- Giá trị biên, số âm hoặc giá trị trùng nhau nếu hợp lệ.
- Dữ liệu lớn để đánh giá thời gian và bộ nhớ.
- Các ca phản ví dụ cho giả định của thuật toán.

Với bài có nhiều đáp án hợp lệ, so sánh đầu ra với một đáp án mẫu bằng phép so sánh văn bản có thể kết luận sai. Cần kiểm tra điều kiện hợp lệ của kết quả, hoặc dùng đúng checker được cung cấp nếu có.

## 3. Bài tương tác: giải bài trong một cuộc đối thoại có quy tắc

### 3.1. Khác biệt quan trọng nhất

Trong bài tương tác, một phần dữ liệu có thể được giấu. Chương trình của bạn phải gửi truy vấn để nhận thông tin hoặc thực hiện hành động. Phản hồi sau đó có thể quyết định truy vấn tiếp theo.

```text
Chương trình → Truy vấn → Giám khảo
Chương trình ← Phản hồi ← Giám khảo
                 ...
Chương trình → Đáp án cuối cùng → Giám khảo
```

Giám khảo tương tác là một chương trình khác. Nó chỉ hiểu những thông điệp đúng cú pháp và đúng thứ tự đã mô tả trong đề. Một dòng giải thích thừa cũng có thể bị hiểu thành một truy vấn không hợp lệ.

Cần xác định rõ:

- Có dữ liệu ban đầu nào phải đọc không?
- Cú pháp mỗi loại truy vấn là gì?
- Phản hồi có ý nghĩa thế nào và có những giá trị nào?
- Có bao nhiêu lượt truy vấn hoặc hành động được phép?
- Khi nào phải gửi đáp án cuối cùng và kết thúc?
- Phản hồi nào báo lỗi hoặc yêu cầu dừng?

### 3.2. Ví dụ học tập: đoán một số ẩn

Giả sử giao thức được quy định đầy đủ như sau:

1. Giám khảo chọn một số nguyên cố định `x` với `1 ≤ x ≤ 100`. Không có dữ liệu khởi đầu cần đọc.
2. Chương trình được gửi tối đa **7 truy vấn** dạng `? m`, với `1 ≤ m ≤ 100`.
3. Giám khảo trả về `1` nếu `x ≥ m`, và `0` nếu `x < m`.
4. Khi biết đáp án, chương trình gửi `! x` rồi kết thúc. Dòng đáp án cuối không tính là một truy vấn.
5. Nếu nhận `-1`, hoặc không đọc được phản hồi, chương trình phải dừng ngay. Giao thức này không yêu cầu đọc xác nhận sau dòng đáp án cuối.

Đây là giao thức minh họa của bài học; một đề tương tác khác có thể dùng quy tắc hoàn toàn khác.

Ta giữ khoảng `[left, right]` chứa số ẩn. Chọn điểm giữa phía trên:

```text
mid = left + (right - left + 1) / 2
```

- Nếu phản hồi là `1`, giữ khoảng `[mid, right]`.
- Nếu phản hồi là `0`, giữ khoảng `[left, mid - 1]`.

Điểm giữa phía trên giúp khoảng tiếp tục thu hẹp khi chỉ còn hai khả năng. Mỗi truy vấn giảm số khả năng còn lại xuống không quá một nửa, làm tròn lên. Vì `2⁷ ≥ 100`, tối đa 7 truy vấn đủ xác định số ẩn.

Một cuộc đối thoại khi `x = 73`:

| Lượt | Truy vấn | Phản hồi | Khoảng sau cập nhật |
|---|---|---:|---|
| 1 | `? 51` | 1 | `[51, 100]` |
| 2 | `? 76` | 0 | `[51, 75]` |
| 3 | `? 63` | 1 | `[63, 75]` |
| 4 | `? 69` | 1 | `[69, 75]` |
| 5 | `? 72` | 1 | `[72, 75]` |
| 6 | `? 74` | 0 | `[72, 73]` |
| 7 | `? 73` | 1 | `[73, 73]` |

Sau đó chương trình gửi `! 73` và kết thúc.

### 3.3. Đẩy dữ liệu khỏi bộ đệm là một phần của giao thức

Xuất một dòng chưa chắc đã làm dòng đó tới giám khảo ngay: thư viện vào/ra có thể giữ dữ liệu trong bộ đệm. Nếu chương trình chờ phản hồi trong khi truy vấn chưa được gửi đi, hai phía có thể chờ nhau.

Với C++, có thể gọi `cout.flush()` sau khi in truy vấn. `std::endl` cũng ghi ký tự xuống dòng và đẩy bộ đệm, còn ký tự `'\n'` tự nó không bảo đảm đẩy bộ đệm của `cout`.

Cài đặt cho đúng giao thức minh họa:

```cpp
#include <iostream>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int left = 1;
    int right = 100;

    while (left < right) {
        int mid = left + (right - left + 1) / 2;

        cout << "? " << mid << '\n';
        cout.flush();

        int reply;
        if (!(cin >> reply) || reply == -1) {
            return 0;
        }
        if (reply != 0 && reply != 1) {
            return 0;
        }

        if (reply == 1) {
            left = mid;
        } else {
            right = mid - 1;
        }
    }

    cout << "! " << left << '\n';
    cout.flush();
    return 0;
}
```

Ở đây, `cin.tie(nullptr)` bỏ liên kết tự đẩy `cout` trước khi đọc bằng `cin`. Các lệnh `flush()` tường minh vì vậy đặc biệt cần thiết cho giao tiếp. Không nên sao chép cấu hình vào/ra từ bài chuẩn sang bài tương tác mà bỏ qua ảnh hưởng này.

### 3.4. Kiểm thử và chẩn đoán

Một tệp chứa riêng số ẩn không thay thế được giám khảo của giao thức trên: chương trình thí sinh không được đọc trực tiếp `x`, mà chỉ được nhận phản hồi cho từng truy vấn.

Nếu ban tổ chức cung cấp interactor hoặc công cụ chạy cục bộ, dùng đúng hướng dẫn của công cụ. Nếu tự mô phỏng, cần một chương trình hoặc bộ điều phối đọc truy vấn, kiểm tra cú pháp, trả lời và giới hạn số lượt. Nhật ký nên tách rõ thông điệp của hai phía.

Một phiên kiểm thử nên xác minh cả thuật toán lẫn giao thức: số ẩn ở hai đầu miền, tổng số truy vấn, việc dừng sau phản hồi lỗi, và thời điểm gửi đáp án cuối. Trong ví dụ nhỏ này, có thể mô phỏng lần lượt cả 100 giá trị số ẩn.

Nếu bị quá thời gian hoặc không hoạt động, kiểm tra tình trạng hai phía chờ nhau trước khi chỉ tập trung tối ưu thuật toán. Nếu bị sai đáp án, kiểm tra cả ý nghĩa phản hồi, cách cập nhật khoảng và số lượt truy vấn. Tên phản hồi cụ thể phụ thuộc hệ thống chấm.

Không in thông tin gỡ lỗi lên kênh dành cho giao thức. Nếu dùng một kênh nhật ký riêng, vẫn cần tuân thủ quy định và môi trường của đề.

## 4. Bài xuất kết quả: nộp đáp án cho dữ liệu đã công bố

### 4.1. Điểm khác với bài chuẩn

Trong dạng output-only thường gặp, bạn được cung cấp một tập dữ liệu cụ thể trước khi nộp. Bạn phải tạo tệp kết quả tương ứng với từng dữ liệu, rồi nộp đúng tệp hoặc gói tệp theo yêu cầu.

```text
Dữ liệu được công bố
        ↓
Công cụ hoặc chương trình tạo nghiệm của bạn
        ↓
Các tệp đáp án
        ↓
Hệ thống kiểm tra và tính điểm
```

Hệ thống chủ yếu đánh giá những tệp đáp án đã nộp, thay vì chạy mã nguồn của bạn trên các dữ liệu ẩn theo cách của bài chuẩn. Tuy nhiên, đề có thể có yêu cầu bổ sung về cách tạo nghiệm hoặc tài nguyên sử dụng; không tự suy ra rằng mọi phương pháp hay mọi công cụ đều được phép.

Tên “bài xuất kết quả” không có nghĩa là mọi bài dùng lệnh `print` đều thuộc dạng này. Điểm nhận diện là **đối tượng phải nộp là các đáp án cho những bộ dữ liệu cụ thể**, theo quy định output-only của đề.

### 4.2. Ví dụ: chọn vật phẩm cho một bộ dữ liệu đã biết

Giả sử một tệp dữ liệu có giới hạn khối lượng `W = 10` và các vật phẩm sau; mỗi vật phẩm được chọn nhiều nhất một lần:

| Chỉ số | Khối lượng | Giá trị |
|---:|---:|---:|
| 1 | 2 | 3 |
| 2 | 3 | 4 |
| 3 | 4 | 6 |
| 4 | 5 | 7 |
| 5 | 6 | 9 |
| 6 | 7 | 10 |

Quy cách đáp án của ví dụ là: dòng đầu ghi số vật phẩm được chọn, dòng sau ghi các chỉ số phân biệt. Một tệp hợp lệ có thể chứa:

```text
2
3 5
```

Tổng khối lượng là `4 + 6 = 10`, tổng giá trị là `6 + 9 = 15`. Hai chỉ số đều tồn tại và không bị lặp. Tệp này có thể được chấm theo tính hợp lệ, theo việc có đạt tối ưu hay không, hoặc theo giá trị đạt được; phải đọc cơ chế chấm của bài để biết.

Nếu nộp mã nguồn sinh ra hai dòng trên thay vì tệp đáp án được yêu cầu, bạn vẫn nộp sai đối tượng, dù mã nguồn có khả năng tạo nghiệm đúng.

### 4.3. Những việc cần kiểm tra trước khi nộp

Kiểm tra từng tệp đáp án gắn với đúng bộ dữ liệu, đúng tên, đúng định dạng và đúng cách đóng gói. Sau đó dùng bộ kiểm tra được cung cấp hoặc bộ kiểm tra tự viết để xác minh tính hợp lệ.

Với ví dụ vật phẩm, bộ kiểm tra cục bộ cần xác minh:

- Số chỉ số đọc được khớp với số lượng đã khai báo.
- Mọi chỉ số nằm trong `1..6` và không lặp.
- Tổng khối lượng không vượt `10`.
- Tổng giá trị được tính từ dữ liệu gốc, không tin vào một con số do chương trình tạo nghiệm tự báo.

Nên giữ lại nghiệm hợp lệ tốt nhất cho mỗi bộ dữ liệu. Khi thử thuật toán mới, kiểm tra nghiệm mới trước khi thay thế tệp đang dùng. Một nghiệm có giá trị mục tiêu cao nhưng sai ràng buộc có thể không được tính điểm.

## 5. Bài tối ưu: phân biệt nghiệm hợp lệ, giá trị mục tiêu và cơ chế chấm

### 5.1. Ba khái niệm cần tách biệt

**Nghiệm hợp lệ** thỏa mọi ràng buộc cứng. Trong ví dụ vật phẩm, không được chọn một vật hai lần hoặc vượt khối lượng cho phép.

**Hàm mục tiêu** gán một giá trị cho nghiệm để so sánh chất lượng. Ở đây là tổng giá trị vật phẩm; càng lớn càng tốt.

**Cơ chế chấm** chuyển tính hợp lệ và chất lượng thành kết quả chấp nhận hoặc điểm số. Cơ chế này do đề quy định, không nhất thiết trùng trực tiếp với hàm mục tiêu.

Chẳng hạn, chọn vật phẩm `5` và `6` cho tổng giá trị `19`, nhưng khối lượng `13` vượt giới hạn. Không thể coi đây là nghiệm tốt hơn nghiệm hợp lệ có giá trị `15` chỉ vì số `19` lớn hơn.

### 5.2. Tối ưu chính xác

Một bài có thể yêu cầu tìm tổng giá trị lớn nhất **chính xác**. Khi đó, một nghiệm hợp lệ nhưng chưa tối ưu vẫn sai.

Với bộ dữ liệu nhỏ ở trên, tập `{3, 5}` đạt giá trị `15`, cũng là giá trị tối ưu. Để nộp cho một bài yêu cầu tối ưu chính xác trên dữ liệu tổng quát, bạn cần thuật toán có bảo đảm phù hợp, chẳng hạn quy hoạch động khi ràng buộc cho phép. Một quy tắc chọn theo cảm tính không đủ chứng minh đáp án tối ưu.

Bài này vẫn có thể là bài chuẩn: chương trình đọc các vật phẩm từ đầu vào ẩn rồi tính giá trị tối ưu và xuất kết quả.

### 5.3. Chấm theo chất lượng nghiệm

Ở một bài khác, hệ thống có thể chấp nhận nhiều nghiệm hợp lệ và cho điểm cao hơn khi giá trị tốt hơn. Khi đó, một hướng giải tìm nghiệm ban đầu rồi cải thiện dần có thể có ý nghĩa.

Ví dụ học tập: giả sử đề của một bộ dữ liệu quy định điểm như sau:

```text
Nghiệm không hợp lệ: 0 điểm
Nghiệm hợp lệ: 100 × min(V / 15, 1) điểm
```

Trong công thức minh họa này, `V` là tổng giá trị được kiểm tra từ các chỉ số đã chọn; `15` là mốc do đề cung cấp cho bộ dữ liệu đó. Đây không phải công thức chung cho mọi bài tối ưu.

- Tập `{1, 2}` có khối lượng `5`, giá trị `7`, nên nhận khoảng `46,67` điểm.
- Tập `{3, 5}` có khối lượng `10`, giá trị `15`, nên nhận `100` điểm.
- Tập `{5, 6}` không hợp lệ, nên nhận `0` điểm dù tổng giá trị là `19`.

Cơ chế thực tế có thể dùng công thức khác, gộp điểm qua nhiều bộ dữ liệu hoặc chỉ công bố một phần thông tin. Phải phân biệt điểm hiển thị với điều đã được kiểm chứng về chất lượng nghiệm.

### 5.4. Kiểm thử một phương pháp cải thiện nghiệm

Với thuật toán heuristic hoặc có ngẫu nhiên, hãy đo đồng thời:

- Tỷ lệ tạo ra nghiệm hợp lệ.
- Giá trị mục tiêu trên từng bộ dữ liệu.
- Thời gian và bộ nhớ cần dùng.
- Độ ổn định qua nhiều lần chạy nếu kết quả phụ thuộc ngẫu nhiên.

Giữ cách đánh giá nhất quán khi so sánh hai phiên bản. Một lần chạy tốt trên một dữ liệu chưa đủ kết luận phương pháp mới tốt hơn ở mọi dữ liệu. Nếu dùng ngẫu nhiên, lưu hạt giống của các lần thử quan trọng giúp tái hiện kết quả khi sửa lỗi.

Nếu chỉ cần cải thiện lời giải cho một bộ output-only, bạn có thể lưu nghiệm tốt nhất đã tìm thấy. Nếu phải nộp chương trình chạy trong giới hạn thời gian, chính chương trình đó phải tạo được nghiệm đúng quy định trong thời gian được cấp. Hai hoàn cảnh dẫn tới cách quản lý tài nguyên khác nhau.

## 6. Cùng một ý tưởng bài toán, nhiều cách tổ chức

| Tình huống | Cách nhận diện |
|---|---|
| Đọc danh sách vật phẩm, in giá trị lớn nhất chính xác; hệ thống chạy trên các dữ liệu kiểm thử | Bài chuẩn, có mục tiêu tối ưu chính xác |
| Được tải sẵn vài danh sách vật phẩm, nộp tệp chỉ số đã chọn; điểm tăng theo giá trị | Output-only kết hợp chấm chất lượng nghiệm |
| Được hỏi giám khảo một số thông tin còn giấu trước khi đưa ra quyết định | Bài tương tác; tiêu chí đúng hoặc tính điểm phải đọc thêm |
| Đọc một đồ thị rồi in bất kỳ một cấu hình hợp lệ nào; checker xác minh cấu hình | Bài chuẩn có nhiều đáp án hợp lệ, chưa đủ căn cứ gọi là bài chấm tối ưu |

Bảng này cho thấy cần đọc cả giao diện và tiêu chí chấm. Chỉ nhìn thấy từ “lớn nhất” không biết phải nộp mã hay tệp; chỉ thấy có checker không biết bài có tương tác hay không.

## 7. Quy trình nhận diện trước khi viết lời giải

1. **Xác định đối tượng phải nộp.** Mã nguồn, một hàm, một tệp đáp án hay một gói nhiều tệp?
2. **Đọc luồng dữ liệu.** Chương trình đọc dữ liệu có sẵn, hay phải gửi truy vấn rồi chờ phản hồi?
3. **Ghi điều kiện hợp lệ.** Giới hạn chỉ số, số truy vấn, cấu trúc kết quả, ràng buộc tài nguyên và quy tắc kết thúc.
4. **Đọc yêu cầu chất lượng.** Phải tìm tối ưu chính xác, chỉ cần một nghiệm hợp lệ hay được chấm điểm theo giá trị?
5. **Chọn cách kiểm thử tương ứng.** Tệp đầu vào cho bài chuẩn; interactor cho bài tương tác; kiểm tra tệp đầu ra cho output-only; đo chất lượng cùng tính hợp lệ cho bài chấm tối ưu.
6. **Đọc phản hồi theo đúng loại bài.** Một lỗi giao thức cần được điều tra khác với một nghiệm hợp lệ có điểm thấp.

Sau bước này mới nên chốt thuật toán. Việc thuật toán dùng tìm kiếm nhị phân, quy hoạch động hay tìm kiếm cục bộ không tự xác định kiểu giao tiếp của bài.

## 8. Tự kiểm tra

Hãy trả lời trước khi xem phần đối chiếu.

1. Đề cho một đồ thị và yêu cầu in bất kỳ đường đi nào thỏa điều kiện. Hệ thống dùng checker riêng. Chỉ từ những dữ kiện đó, có thể kết luận đây là bài tương tác không?
2. Chương trình in `? 50`, sau đó đọc phản hồi nhưng cả hai phía đều chờ. Cần kiểm tra vấn đề vào/ra nào đầu tiên?
3. Trong bài đoán số minh họa, nếu nhận `-1`, có nên đoán tiếp để cố tìm đáp án không?
4. Bạn được tải trước mười bộ dữ liệu và phải nộp mười tệp lịch làm việc. Điểm tăng khi tổng chi phí giảm. Hãy mô tả cả dạng nộp và mục tiêu chấm.
5. Một bài yêu cầu tối thiểu hóa chi phí. Thuật toán của bạn tạo nghiệm hợp lệ, nhưng chưa chứng minh nhỏ nhất. Có chắc được chấp nhận không?
6. Với dữ liệu vật phẩm của bài, tập `{1, 2, 4}` có hợp lệ không và có giá trị bao nhiêu? Nó được bao nhiêu điểm theo công thức minh họa?

### Gợi ý đối chiếu

1. Không. Checker riêng có thể chỉ kiểm tra một trong nhiều đáp án hợp lệ của bài chuẩn. Cần có quy định trao đổi truy vấn và phản hồi mới xác định được tương tác.
2. Kiểm tra truy vấn đã được đẩy khỏi bộ đệm chưa, đồng thời kiểm tra đúng thứ tự đọc/ghi và cú pháp giao thức. Thiếu `flush` là một nguyên nhân phổ biến của tình trạng chờ nhau.
3. Không. Giao thức minh họa yêu cầu dừng ngay khi nhận `-1` hoặc không đọc được phản hồi.
4. Đây là dạng output-only, đồng thời chấm chất lượng nghiệm theo mục tiêu giảm chi phí. Cần đọc công thức điểm và ràng buộc của lịch để đánh giá chính xác.
5. Chưa chắc. Nếu đề yêu cầu tối ưu chính xác thì nghiệm đó có thể sai; nếu chấm chất lượng thì có thể nhận một mức điểm, tùy quy định.
6. Tổng khối lượng là `2 + 3 + 5 = 10`, tổng giá trị là `3 + 4 + 7 = 14`, nên hợp lệ. Điểm theo công thức riêng của ví dụ là `100 × 14 / 15`, xấp xỉ `93,33`.

## 9. Bài thực hành ngắn

Với bài đoán số, hãy viết ra toàn bộ cuộc đối thoại khi số ẩn là `1`, rồi khi số ẩn là `100`. Đếm số truy vấn, kiểm tra khoảng luôn chứa số ẩn và xác nhận câu trả lời cuối được gửi đúng định dạng.

Với dữ liệu vật phẩm, tự tạo ba tệp đáp án: một nghiệm hợp lệ, một nghiệm lặp chỉ số và một nghiệm vượt khối lượng. Kiểm tra riêng tính hợp lệ và giá trị mục tiêu của từng tệp. Bài tập này giúp bạn hình thành thói quen xác minh hợp đồng giao tiếp và điều kiện của nghiệm trước khi tập trung nâng chất lượng thuật toán.