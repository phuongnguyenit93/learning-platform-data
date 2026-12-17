# Sử dụng lập luận trao đổi trong thuật toán tham lam

Thuật toán tham lam đưa ra một lựa chọn ở thời điểm hiện tại rồi tiếp tục với phần bài toán còn lại. Khó khăn không nằm ở việc tìm một quy tắc có vẻ hợp lý, mà ở việc chứng minh lựa chọn đó không làm mất cơ hội đạt tối ưu toàn cục.

**Lập luận trao đổi** giải quyết khó khăn này bằng cách bắt đầu từ một phương án tối ưu và biến đổi nó. Ta thay một phần lựa chọn hoặc thứ tự của phương án đó bằng lựa chọn tham lam, rồi chứng minh tính hợp lệ vẫn được giữ và giá trị mục tiêu không xấu đi. Nếu làm được, tồn tại ít nhất một phương án tối ưu đồng ý với bước tham lam; từ đó có thể tiếp tục xử lý phần còn lại.

Đây là một phương pháp chứng minh có điều kiện cụ thể, không phải bảo đảm rằng mọi quy tắc chọn “nhỏ nhất”, “lớn nhất” hoặc “tốt nhất trước mắt” đều đúng.

## 1. Mục tiêu của một phép trao đổi

Giả sử thuật toán tham lam chọn đối tượng `g` ở bước đầu. Ta lấy một phương án tối ưu `O` bất kỳ.

Có hai khả năng:

- `O` đã chứa `g` ở vai trò phù hợp: bước đầu đã tương thích với một phương án tối ưu.
- `O` chưa đồng ý với bước đó: cần xây dựng phương án `O'` bằng một phép trao đổi.

Để phép trao đổi có giá trị chứng minh, phải trả lời đủ ba câu hỏi:

1. **Đổi chính xác phần nào?** Thay một đối tượng, đổi chỗ hai công việc hay chuyển một lượng tài nguyên?
2. **Vì sao phương án mới hợp lệ?** Có vi phạm thời gian, sức chứa, số lượng hoặc điều kiện khác không?
3. **Vì sao mục tiêu không xấu đi?** So sánh bằng số lượng, tổng chi phí, tổng lợi ích hoặc đại lượng mà đề yêu cầu.

Nếu `O` tối ưu và `O'` hợp lệ, không xấu hơn `O`, thì `O'` cũng tối ưu. Kết luận cần thiết là **tồn tại một phương án tối ưu có lựa chọn tham lam**, không nhất thiết mọi phương án tối ưu đều phải có lựa chọn đó.

Điểm này giúp xử lý trường hợp hòa. Hai lựa chọn có thể dẫn đến hai phương án tối ưu khác nhau; thuật toán chỉ cần chọn được một phương án tối ưu.

## 2. Từ một lựa chọn an toàn đến toàn bộ thuật toán

Chỉ chứng minh được bước đầu chưa đủ để chứng minh một chuỗi lựa chọn, trừ khi giải thích được phần bài toán còn lại.

Một khung chứng minh thường dùng là:

1. Xác định bài toán và lựa chọn tham lam đầu tiên.
2. Dùng trao đổi để chứng minh tồn tại lời giải tối ưu chứa lựa chọn đó.
3. Cố định lựa chọn, loại các đối tượng không còn phù hợp.
4. Chỉ ra phần còn lại có cùng dạng bài toán và những tiền đề cần thiết vẫn đúng.
5. Áp dụng lại lập luận hoặc dùng quy nạp theo số đối tượng còn lại.

Một cách diễn đạt tương đương là duy trì phát biểu:

> Sau mỗi bước, tồn tại một phương án tối ưu mở rộng được toàn bộ các lựa chọn tham lam đã cố định.

Mỗi phép trao đổi làm phương án tối ưu đồng ý thêm một lựa chọn mà không phá phần đã cố định. Khi không còn lựa chọn nào cần thực hiện, phương án tham lam chính là một phương án tối ưu.

Tuy nhiên, không phải mọi chứng minh trao đổi đều dùng cùng một dạng. Với bài sắp thứ tự, đổi chỗ hai phần tử kề nhau để loại nghịch thế có thể tự nhiên hơn việc cố định từng đối tượng được chọn.

## 3. Ví dụ 1: chọn nhiều khoảng thời gian nhất

### 3.1. Đặc tả chính xác

Có `n` hoạt động. Hoạt động `i` chiếm khoảng thời gian nửa mở `[s[i], f[i])`, với `s[i] < f[i]`. Mỗi hoạt động đã có thời điểm bắt đầu và kết thúc cố định.

Chọn nhiều hoạt động nhất sao cho không có hai hoạt động được chọn chồng thời gian. Một hoạt động kết thúc đúng lúc hoạt động khác bắt đầu được xem là tương thích.

Ví dụ:

| Hoạt động | Khoảng thời gian |
| --- | --- |
| A | `[0, 4)` |
| B | `[1, 2)` |
| C | `[2, 3)` |
| D | `[3, 5)` |

Có thể chọn B, C, D được `3` hoạt động. Chọn A trước sẽ làm mất cơ hội chọn B và C.

Mỗi hoạt động có cùng giá trị là một đơn vị đếm. Đây chưa phải bài mỗi hoạt động có lợi ích khác nhau.

### 3.2. Quy tắc tham lam

Trong những hoạt động còn tương thích với phần đã chọn, chọn hoạt động kết thúc sớm nhất.

Một cách cài đặt là sắp xếp tất cả hoạt động theo thời điểm kết thúc tăng dần, sau đó quét một lần. Nếu hoạt động hiện tại bắt đầu không sớm hơn kết thúc của hoạt động vừa chọn, ta chọn nó.

Trực giác là kết thúc sớm để dành thời gian cho những hoạt động sau. Trực giác gợi ra quy tắc; lập luận trao đổi mới xác nhận quy tắc đúng cho mục tiêu này.

## 4. Phép trao đổi cho hoạt động đầu tiên

Gọi `g` là hoạt động có thời điểm kết thúc nhỏ nhất trong toàn bộ tập đang xét.

Lấy một phương án tối ưu `O`, sắp các hoạt động của nó theo thời gian thực hiện. Gọi `o` là hoạt động đầu tiên của `O`.

Nếu `o = g`, phương án tối ưu đã bắt đầu bằng lựa chọn tham lam. Nếu không, xét việc thay `o` bằng `g`.

### 4.1. Tính hợp lệ được giữ

Theo cách chọn `g`:

```text
f[g] ≤ f[o]
```

Mọi hoạt động `h` đứng sau `o` trong phương án `O` đều bắt đầu không sớm hơn lúc `o` kết thúc:

```text
s[h] ≥ f[o]
```

Kết hợp hai bất đẳng thức:

```text
s[h] ≥ f[o] ≥ f[g]
```

Vì vậy, `g` tương thích với tất cả các hoạt động đứng sau `o`. Không có hoạt động đứng trước `o` cần giữ vì `o` là hoạt động đầu tiên.

Nếu `g` đã nằm trong `O`, nó phải là hoạt động đầu tiên: một hoạt động có độ dài dương nằm sau `o` sẽ kết thúc muộn hơn `f[o]`, mâu thuẫn với việc `g` kết thúc không muộn hơn `o`. Do đó, khi `o` khác `g`, phép thay không tạo ra việc chọn cùng một hoạt động hai lần.

### 4.2. Giá trị mục tiêu được giữ

Ta bỏ một hoạt động và thêm một hoạt động. Số lượng hoạt động không thay đổi. Phương án mới hợp lệ và có cùng số hoạt động với phương án tối ưu, nên cũng tối ưu.

Vậy tồn tại một phương án tối ưu bắt đầu bằng hoạt động kết thúc sớm nhất.

### 4.3. Điều gì thực sự được sử dụng?

Chứng minh không cần `g` ngắn nhất, cũng không cần `g` bắt đầu sớm nhất. Nó cần bất đẳng thức về **thời điểm kết thúc**, vì đó là đại lượng quyết định khi nào những hoạt động sau có thể bắt đầu.

Chứng minh cũng dùng việc mục tiêu chỉ là số hoạt động: thay một bằng một giữ nguyên giá trị. Nếu mỗi hoạt động có trọng số khác nhau, phần so sánh mục tiêu này không còn tự đúng.

## 5. Tiếp tục trao đổi sau một tiền tố đã chọn

Sau khi chọn `g`, chỉ những hoạt động có `s[i] ≥ f[g]` còn có thể đứng sau nó. Bài toán trên tập còn lại vẫn là chọn nhiều hoạt động không chồng nhau nhất.

Giả sử đã cố định một chuỗi tham lam và có một phương án tối ưu bắt đầu bằng chuỗi đó. Gọi `L` là thời điểm kết thúc hoạt động cuối trong chuỗi.

Trong những hoạt động bắt đầu không sớm hơn `L`, chọn `g` kết thúc sớm nhất. Lấy hoạt động tiếp theo `o` của phương án tối ưu đang xét:

- `g` tương thích với tiền tố vì được chọn trong tập bắt đầu từ `L` trở đi.
- `g` kết thúc không muộn hơn `o`, nên vẫn tương thích với phần sau của phương án tối ưu.
- Thay `o` bằng `g` giữ nguyên số lượng.

Như vậy, có thể mở rộng phần trùng với lựa chọn tham lam thêm một hoạt động. Lặp lại đến hết chứng minh toàn bộ thuật toán.

Nếu không còn hoạt động nào tương thích, một phương án tối ưu mở rộng tiền tố cũng không thể chứa thêm hoạt động sau đó. Nếu có hoạt động như vậy, nó đã thuộc tập ứng viên còn lại, tạo ra mâu thuẫn.

## 6. Cài đặt và ranh giới của chứng minh

Ví dụ C++17 dưới đây đọc `n`, sau đó đọc `n` cặp `start finish`. Giả sử `n ≥ 0`, mỗi khoảng có `start < finish`, các thời điểm nằm trong kiểu 64 bit và toàn bộ số lượng hoạt động vừa kiểu `int` theo ràng buộc bài.

```cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>

struct Activity {
    std::int64_t start;
    std::int64_t finish;
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    if (!(std::cin >> n)) {
        return 0;
    }

    std::vector<Activity> activities(n);
    for (auto& activity : activities) {
        std::cin >> activity.start >> activity.finish;
    }

    std::sort(activities.begin(), activities.end(),
              [](const Activity& a, const Activity& b) {
                  if (a.finish != b.finish) {
                      return a.finish < b.finish;
                  }
                  return a.start < b.start;
              });

    int answer = 0;
    bool has_previous = false;
    std::int64_t last_finish = 0;

    for (const auto& activity : activities) {
        if (!has_previous || activity.start >= last_finish) {
            ++answer;
            last_finish = activity.finish;
            has_previous = true;
        }
    }

    std::cout << answer << '\n';
    return 0;
}
```

Biến `has_previous` tránh dùng `0` như một thời điểm kết thúc giả định cho trường hợp chưa chọn gì. Vì vậy, mã vẫn xử lý đúng nếu thời gian đầu vào được phép âm. Nếu đề quy định thời gian không âm, một cách khởi tạo khác có thể phù hợp, nhưng phải có căn cứ.

Khi hai hoạt động có cùng thời điểm kết thúc, bất kỳ hoạt động tương thích nào được chọn trước cũng có cùng mốc kết thúc cho phần sau. Quy tắc phụ theo thời điểm bắt đầu trong mã giúp thứ tự rõ ràng; chứng minh tối ưu chỉ cần mốc kết thúc nhỏ nhất trong các ứng viên phù hợp.

Sắp xếp tốn `O(n log n)` thời gian, phần quét tốn `O(n)`. Dữ liệu hoạt động dùng `O(n)` bộ nhớ; bộ nhớ phụ của sắp xếp phụ thuộc cách triển khai. Phần quét chỉ giữ số biến hằng số.

Những chi tiết cần đối chiếu giữa mã và chứng minh:

- Dùng `start >= last_finish` vì hai khoảng chạm nhau được phép cùng chọn.
- Bộ so sánh dùng dấu `<`, không dùng `<=` trong vai trò quan hệ sắp xếp.
- Chỉ cập nhật `last_finish` khi thực sự chọn hoạt động.
- Không đổi tiêu chí sang độ dài hoạt động mà vẫn giữ chứng minh kết thúc sớm.

## 7. Quy tắc nhìn hợp lý nhưng không có phép trao đổi đúng

### 7.1. Chọn hoạt động bắt đầu sớm nhất

Xét:

```text
A = [0, 10)
B = [1, 2)
C = [2, 3)
D = [3, 4)
```

Chọn A vì bắt đầu sớm nhất chỉ được một hoạt động. Chọn B, C, D được ba.

Nếu thay hoạt động đầu của một phương án tối ưu bằng A, thời điểm kết thúc tăng từ `2` lên `10`, có thể làm các hoạt động sau không còn tương thích. Bước giữ tính hợp lệ của phép trao đổi bị hỏng.

### 7.2. Chọn hoạt động ngắn nhất

Xét:

```text
A = [0, 3)
B = [3, 6)
C = [2, 4)
```

C ngắn nhất, dài `2`, nhưng chồng với cả A và B. Chọn C chỉ được một; chọn A và B được hai.

Độ dài nhỏ không bảo đảm kết thúc đủ sớm hoặc chỉ xung đột với một hoạt động trong phương án tối ưu. Không có phép thay một đối tượng bằng một đối tượng giữ số lượng và tính tương thích như chứng minh trước.

Phản ví dụ không chỉ cho biết quy tắc sai; nó còn chỉ ra đại lượng đã so sánh chưa phù hợp với ràng buộc cần giữ.

## 8. Ví dụ 2: giảm tổng thời điểm hoàn thành

### 8.1. Đặc tả

Có `n` công việc độc lập, đều sẵn sàng tại thời điểm `0`, thực hiện trên một máy. Công việc `i` cần thời gian `p[i] > 0`. Mỗi công việc được thực hiện liên tục đến khi xong, không chia nhỏ và không chạy đồng thời với công việc khác.

Gọi `C[i]` là thời điểm hoàn thành công việc `i`. Mục tiêu là tối thiểu hóa:

```text
C[1] + C[2] + ... + C[n]
```

Không có ràng buộc thứ tự trước sau, thời điểm xuất hiện riêng hay trọng số riêng cho công việc trong ví dụ này. Ta có thể bắt đầu công việc đầu tiên tại `0` và không chèn thời gian rỗi: bỏ thời gian rỗi không làm bất kỳ thời điểm hoàn thành nào tăng.

### 8.2. Quy tắc tham lam

Thực hiện công việc có thời gian xử lý ngắn hơn trước, tức sắp các `p[i]` theo thứ tự không giảm.

Thay vì trao đổi một công việc đầu tiên với cả phần còn lại, ta dùng **trao đổi hai công việc kề nhau**.

### 8.3. Chọn một cặp sai thứ tự

Giả sử một lịch có hai công việc kề nhau A rồi B, với:

```text
p[A] > p[B]
```

Gọi `T` là thời điểm bắt đầu A. Trước khi đổi, hai thời điểm hoàn thành là:

```text
C[A] = T + p[A]
C[B] = T + p[A] + p[B]
Tổng = 2T + 2p[A] + p[B]
```

Sau khi đổi thành B rồi A:

```text
C'[B] = T + p[B]
C'[A] = T + p[B] + p[A]
Tổng mới = 2T + 2p[B] + p[A]
```

Hiệu giữa tổng cũ và tổng mới là:

```text
p[A] − p[B] > 0
```

Đổi chỗ làm tổng của hai thời điểm hoàn thành giảm nghiêm ngặt.

### 8.4. Những công việc khác không bị ảnh hưởng

Các công việc trước cặp A, B không đổi. Tổng thời gian của cặp vẫn là `p[A] + p[B]`, nên mọi công việc sau cặp bắt đầu và kết thúc ở cùng thời điểm như trước.

Tính hợp lệ được giữ vì các công việc độc lập, cùng sẵn sàng từ đầu và không có yêu cầu A phải trước B. Mục tiêu toàn bộ giảm đúng bằng phần giảm của hai công việc.

Nếu có thời điểm xuất hiện riêng hoặc ràng buộc trước sau, đổi chỗ có thể không còn hợp lệ. Những điều kiện của đặc tả là một phần không thể bỏ qua của chứng minh.

### 8.5. Vì sao đạt được thứ tự tối ưu?

Mọi dãy thời gian xử lý chưa không giảm đều có một cặp kề nhau bị đảo thứ tự. Đổi cặp như trên làm giảm số nghịch thế và không làm mục tiêu xấu đi. Sau hữu hạn lần đổi, ta có thứ tự không giảm.

Vì có thể biến mọi lịch thành lịch không giảm với mục tiêu không lớn hơn, lịch sắp công việc ngắn trước là tối ưu.

Nếu hai công việc có cùng thời gian xử lý, đổi chỗ giữ nguyên mục tiêu. Do đó, không cần một thứ tự duy nhất giữa các công việc hòa nhau.

### 8.6. Ví dụ tính tay

Với ba công việc có thời gian `[5, 2, 3]`:

```text
Thứ tự 5, 2, 3:
Hoàn thành ở 5, 7, 10 → tổng 22.

Thứ tự 2, 3, 5:
Hoàn thành ở 2, 5, 10 → tổng 17.
```

Thời điểm hoàn thành công việc cuối cùng đều là `10`; thứ tự chỉ thay đổi thời điểm hoàn thành của các công việc trước. Vì mục tiêu là **tổng các thời điểm hoàn thành**, thứ tự vẫn quan trọng.

Nếu mục tiêu chỉ là thời điểm hoàn thành công việc cuối cùng dưới đúng các điều kiện trên, tổng thời gian xử lý không phụ thuộc thứ tự. Không được mang kết luận tối ưu của một hàm mục tiêu sang một hàm khác mà không kiểm tra lại.

## 9. Hai dạng trao đổi và cách chọn

| Dạng | Tác động | Phù hợp với kiểu bài |
| --- | --- | --- |
| Thay một lựa chọn | Đưa đối tượng tham lam vào một phương án tối ưu | Chọn tập hoạt động, chọn phần tử theo ràng buộc phù hợp |
| Đổi hai phần tử kề nhau | Loại một cặp sai thứ tự mà không ảnh hưởng phần còn lại | Sắp lịch, chọn thứ tự xử lý |
| Chuyển một phần tài nguyên | Tăng phần dành cho đối tượng có lợi hơn, giảm ở đối tượng khác | Bài cho phép chia nhỏ theo lượng liên tục |

Đây là cách tổ chức suy nghĩ, không phải danh sách công thức. Một bài có thể cần trao đổi nhiều đối tượng cùng lúc, hoặc không có phép trao đổi cục bộ đủ mạnh để chứng minh quy tắc đang thử.

Khi chọn dạng trao đổi, hãy tìm phần thay đổi nhỏ nhất mà vẫn đưa phương án gần lựa chọn tham lam hơn. Thay quá nhiều phần cùng lúc thường làm khó việc giữ ràng buộc và so sánh mục tiêu.

## 10. Vì sao tính chia nhỏ có thể quyết định phép trao đổi?

Xét một bài chứa đồ vật trong sức chứa `W`, mỗi đồ vật có khối lượng dương và giá trị dương.

Nếu được lấy một phần bất kỳ của mỗi đồ vật, quy tắc ưu tiên giá trị trên một đơn vị khối lượng cao hơn có thể được chứng minh bằng cách chuyển một lượng khối lượng nhỏ từ đồ vật có tỉ lệ thấp sang đồ vật có tỉ lệ cao.

Giả sử chuyển lượng khối lượng `δ > 0`:

- Tổng khối lượng không đổi.
- Không vượt giới hạn lấy của đồ vật nếu chọn `δ` trong phạm vi cho phép.
- Giá trị thay đổi bằng `δ` nhân với chênh lệch hai tỉ lệ, nên không giảm khi chuyển sang tỉ lệ cao hơn.

Nếu chỉ được lấy nguyên đồ vật, phép chuyển lượng nhỏ đó không hợp lệ. Một quy tắc tỉ lệ có thể thất bại.

Ví dụ sức chứa `50`, các đồ vật `(khối lượng, giá trị)`:

```text
(10, 60), (20, 100), (30, 120)
```

Tỉ lệ giảm dần là `6`, `5`, `4`. Quy tắc lấy nguyên theo tỉ lệ chọn hai món đầu, khối lượng `30`, giá trị `160`, rồi không còn đủ chỗ cho món thứ ba. Trong khi hai món sau có khối lượng `50`, giá trị `220`.

Điểm khác biệt không nằm ở công thức tỉ lệ, mà ở miền các phương án hợp lệ. Một phép trao đổi hợp lệ cho bài chia nhỏ không được dùng để chứng minh bài chọn nguyên.

## 11. Thay đổi mục tiêu có thể làm chứng minh cũ mất hiệu lực

Trong bài chọn hoạt động, giả sử mỗi hoạt động có lợi ích riêng:

```text
A = [0, 2), lợi ích 1
B = [0, 3), lợi ích 100
```

Chọn kết thúc sớm nhất lấy A, nhưng tối đa hóa tổng lợi ích phải chọn B. Phép thay B bằng A vẫn giữ tính không chồng nhau và số hoạt động, nhưng làm tổng lợi ích giảm mạnh.

Vậy chứng minh cũ hỏng ở bước so sánh mục tiêu, dù bước giữ tính hợp lệ vẫn đúng.

Tương tự, nếu bài đổi tiền yêu cầu ít đồng nhất, quy tắc chọn đồng lớn nhất không đúng cho mọi hệ mệnh giá. Với các mệnh giá `{1, 3, 4}` và số tiền `6`, tham lam chọn `4 + 1 + 1` dùng ba đồng, trong khi `3 + 3` chỉ dùng hai.

Không thể nói một đồng lớn luôn thay thế tốt hơn một nhóm đồng nhỏ nếu chưa chứng minh việc thay giữ được số tiền và không làm tăng số đồng trong mọi trường hợp. Hệ mệnh giá là điều kiện quan trọng, không phải chi tiết phụ.

## 12. Những lỗ hổng thường gặp trong chứng minh trao đổi

### Chỉ nói “chọn tốt nhất trước mắt sẽ tốt nhất về sau”

Đây là điều cần chứng minh, không phải lý do. Hãy chỉ rõ phương án tối ưu ban đầu, đối tượng được thay và những ràng buộc được giữ.

### Chứng minh phương án mới hợp lệ nhưng quên mục tiêu

Một lịch mới vẫn chạy được không có nghĩa tổng chi phí không tăng. Cần viết đại lượng trước và sau hoặc một bất đẳng thức đủ rõ.

### Giữ mục tiêu nhưng làm hỏng ràng buộc

Đổi thứ tự có thể giữ tổng thời gian nhưng vi phạm thời điểm xuất hiện. Chuyển khối lượng có thể giữ sức chứa nhưng vi phạm quy định phải chọn nguyên đồ vật. Cần kiểm tra tính hợp lệ riêng.

### Chỉ chứng minh bước đầu

Phải chỉ ra lập luận vẫn dùng được sau khi đã cố định một tiền tố, hoặc có cách biến đổi hữu hạn đưa toàn bộ phương án về dạng tham lam.

### Giả định phương án tối ưu có thứ tự thuận tiện

Nếu muốn gọi một hoạt động là “đầu tiên”, phải có cách sắp nó theo lịch hợp lệ. Nếu muốn có cặp nghịch thế kề nhau, phải giải thích vì sao một dãy chưa có thứ tự luôn có cặp như vậy.

### Đòi cải thiện nghiêm ngặt khi không cần

Nếu có trường hợp hòa, một phép trao đổi giữ nguyên mục tiêu đã đủ để tạo một phương án tối ưu đồng ý với tham lam. Khi dùng một quá trình trao đổi lặp lại, vẫn cần một đại lượng khác như số nghịch thế hoặc độ dài tiền tố để bảo đảm tiến triển.

## 13. Từ chứng minh đến ca kiểm thử

Mỗi bước của phép trao đổi gợi ra một nhóm test:

| Chi tiết trong chứng minh | Test cần cân nhắc |
| --- | --- |
| Dùng `f[g] ≤ f[o]` | Nhiều hoạt động cùng thời điểm kết thúc |
| Cho phép hai khoảng chạm nhau | Một hoạt động kết thúc đúng lúc hoạt động sau bắt đầu |
| Bỏ một, thêm một | Các khoảng trùng nhau nhưng là hoạt động riêng biệt |
| Tham lam được chọn trong phần còn tương thích | Có nhiều hoạt động kết thúc sớm nhưng bắt đầu trước mốc đã chọn |
| Thời điểm không bị giả định bắt đầu từ 0 | Khoảng thời gian âm nếu đề cho phép |
| Đổi cặp kề nhau không ảnh hưởng phần sau | Lịch có nhiều công việc trước và sau cặp đang đổi |
| Hòa thời gian xử lý | Nhiều công việc có cùng độ dài |

Kiểm thử không chứng minh toàn bộ quy tắc tham lam, nhưng có thể phát hiện mã không thực hiện đúng quy tắc đã được chứng minh. Khi thử một quy tắc chưa rõ đúng, hãy tìm dữ liệu nhỏ làm mất một bước của phép trao đổi.

Có thể dùng lời giải vét cạn cho `n` nhỏ để đối chiếu số hoạt động tối ưu hoặc mọi thứ tự công việc. Khi có sai khác, lưu đầu vào và xác định đó là lỗi cài đặt hay lỗi của chính quy tắc chọn.

## 14. Khung viết một chứng minh trao đổi

Bạn có thể dùng mẫu sau:

```text
Bài toán và mục tiêu:
    Nêu rõ điều kiện hợp lệ và đại lượng tối ưu.

Lựa chọn tham lam:
    Đối tượng nào được chọn, trong tập ứng viên nào?

Phương án đối chứng:
    Lấy một phương án tối ưu, xác định phần khác lựa chọn tham lam.

Phép trao đổi:
    Bỏ, thêm hoặc đổi chỗ chính xác những gì?

Giữ tính hợp lệ:
    Kiểm tra mọi ràng buộc bị tác động.

So sánh mục tiêu:
    Viết số lượng hoặc chi phí trước, sau; chỉ ra không xấu đi.

Tiến triển:
    Tiền tố phù hợp dài thêm, số nghịch thế giảm hoặc phần chưa xử lý nhỏ đi.

Kết luận:
    Suy ra tồn tại tối ưu đồng ý với toàn bộ thuật toán.
```

Nếu không hoàn thành được một mục, hãy coi đó là một câu hỏi mở của lời giải. Có thể cần một lập luận khác, một quy tắc khác hoặc một phản ví dụ để bác bỏ hướng hiện tại.

Sau chứng minh, vẫn cần phân tích thời gian, bộ nhớ và biểu diễn số. Một công thức tổng thời điểm hoàn thành có thể vượt kiểu số dù từng thời gian xử lý riêng lẻ nhỏ. Chứng minh tham lam đúng không thay thế kiểm tra tài nguyên và cài đặt.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Trao đổi hoạt động.** Trong bài chọn nhiều khoảng nhất, hãy viết chuỗi bất đẳng thức cho thấy hoạt động kết thúc sớm nhất tương thích với mọi hoạt động đứng sau hoạt động đầu của một phương án tối ưu.

**Bài 2 — Trường hợp hòa.** Hai hoạt động có cùng thời điểm kết thúc. Có cần chứng minh rằng chỉ một trong hai có thể xuất hiện trong mọi lời giải tối ưu không? Điều gì thực sự cần để thuật toán chọn một trong hai?

**Bài 3 — Quy tắc sai.** Với các khoảng `[0, 3)`, `[3, 6)`, `[2, 4)`, quy tắc chọn ngắn nhất cho kết quả gì? Phép thay một bằng một gặp vấn đề nào?

**Bài 4 — Đổi công việc kề nhau.** Hai công việc A, B có thời gian lần lượt `7`, `3`, bắt đầu cả cặp tại thời điểm `T = 5`. Tính tổng thời điểm hoàn thành của hai thứ tự và mức giảm. Vì sao những công việc sau cặp không đổi thời điểm hoàn thành?

**Bài 5 — Thay đổi đặc tả.** Nếu công việc B chỉ xuất hiện sau khi A bắt đầu, phép đổi B lên trước A có còn chắc hợp lệ không? Chỉ ra tiền điều kiện của ví dụ sắp lịch đã bị bỏ.

**Bài 6 — Tính chia nhỏ.** Vì sao trao đổi một lượng khối lượng `δ` dùng được cho bài lấy một phần đồ vật nhưng không tự chứng minh được bài chọn nguyên? Dùng ví dụ sức chứa `50` để đối chiếu.

**Bài 7 — Chứng minh toàn bộ.** Bạn đã chứng minh tồn tại một phương án tối ưu chứa lựa chọn đầu tiên. Cần bổ sung điều gì để kết luận cả thuật toán lặp lại quy tắc đó là tối ưu?

### Gợi ý tự đối chiếu

1. Nếu `g` kết thúc sớm nhất, `o` là hoạt động đầu của phương án tối ưu và `h` đứng sau `o`, ta có `s[h] ≥ f[o] ≥ f[g]`. Vì vậy `h` vẫn đứng sau `g` được.
2. Không cần mọi phương án tối ưu đều chọn cùng một hoạt động. Cần cho thấy một lựa chọn tương thích có thể thay thế hoạt động đầu tương ứng mà không làm giảm số lượng; cùng mốc kết thúc giữ các cơ hội cho phần sau.
3. Nó chọn `[2, 4)` và chỉ được một hoạt động, trong khi hai khoảng đầu cùng chọn được. Khoảng ngắn nhất xung đột với cả hai khoảng của phương án tối ưu nên không thể chỉ thay một mà giữ tính hợp lệ và số lượng.
4. A rồi B hoàn thành ở `12`, `15`, tổng `27`; B rồi A hoàn thành ở `8`, `15`, tổng `23`, giảm `4 = 7 - 3`. Cặp có cùng tổng thời gian `10` nên phần sau bắt đầu tại cùng mốc `15`.
5. Không chắc hợp lệ. Ví dụ trước yêu cầu mọi công việc đều sẵn sàng tại thời điểm `0` và không có ràng buộc thứ tự. Thời điểm xuất hiện riêng có thể ngăn B chạy ở vị trí mới.
6. Vì một phần nhỏ của đồ vật là phương án hợp lệ trong bài chia nhỏ, nhưng không thuộc miền chọn nguyên. Theo tỉ lệ, bản chọn nguyên có thể lấy giá trị `160`, trong khi chọn hai món khối lượng `20` và `30` đạt `220`.
7. Cần chỉ ra phần còn lại có cùng cấu trúc và tiền đề, rồi áp dụng quy nạp; hoặc duy trì tồn tại phương án tối ưu mở rộng tiền tố tham lam và chứng minh mỗi phép đổi làm tiền tố đó dài thêm cho đến khi kết thúc.

Lập luận trao đổi có sức thuyết phục khi phép biến đổi được mô tả cụ thể, mọi ràng buộc liên quan được giữ và mục tiêu được so sánh rõ. Khi không làm được một trong các bước ấy, đó là nơi cần tiếp tục phân tích quy tắc tham lam trước khi dành thời gian cài đặt.