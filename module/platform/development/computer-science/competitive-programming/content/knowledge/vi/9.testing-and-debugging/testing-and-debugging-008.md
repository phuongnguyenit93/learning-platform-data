# Kiểm tra tràn số, chỉ số, trạng thái cũ và điều kiện dừng

Khi một chương trình đã có ý tưởng hợp lý nhưng vẫn bị chấm sai hoặc lỗi khi chạy, bốn nhóm vấn đề đáng kiểm tra là: **số học vượt miền biểu diễn, truy cập sai phạm vi, dữ liệu cũ đi sang lần xử lý mới và vòng lặp không dừng đúng**.

Các nhóm này có thể tương tác. Một tổng bị tràn có thể phá thứ tự của mảng tiền tố, khiến tìm kiếm nhị phân đi sai nhánh. Một chỉ số sai có thể làm hỏng trạng thái rồi chỉ biểu hiện ở bộ dữ liệu sau. Một biến không đặt lại có thể khiến vòng lặp chạy quá nhiều lần.

Cách điều tra hiệu quả không phải rà mọi dòng theo cảm giác. Hãy xác định **miền giá trị, miền chỉ số, vòng đời trạng thái và đại lượng tiến triển**, rồi tạo ca nhỏ đánh vào từng điều kiện. Bài học dùng một bài truy vấn tổng tiền tố qua nhiều bộ để thực hành cách làm đó bằng C++17.

## 1. Bốn câu hỏi nền tảng

| Nhóm lỗi | Câu hỏi cần trả lời | Bằng chứng cần xây |
|---|---|---|
| Tràn số | Mỗi phép tính trung gian có nằm trong miền kiểu không? | Cận giá trị và kiểu của các toán hạng |
| Chỉ số | Mọi truy cập có nằm trong vùng đã tạo phần tử không? | Quy ước đánh số, kích thước và thứ tự kiểm tra |
| Trạng thái cũ | Giá trị này thuộc lần xử lý nào, có được khởi tạo trước khi đọc không? | Vòng đời và bất biến tại đầu mỗi bộ hoặc lời gọi |
| Điều kiện dừng | Mỗi lượt có tiến gần kết thúc và dừng ở đúng trạng thái không? | Đại lượng nguyên giảm hoặc số lượt hữu hạn |

Verdict chỉ là định hướng. Wrong Answer có thể chứa lỗi thuộc cả bốn nhóm; Runtime Error không chỉ có một nguyên nhân; TLE có thể là một vòng lặp không tiến lên thay vì độ phức tạp thiết kế quá lớn.

Đừng dùng việc chạy đúng một mẫu để loại bỏ một nhóm. Mẫu nhỏ có thể chưa chạm cận kiểu, chưa có bộ thứ hai và chưa tạo khoảng tìm kiếm chỉ còn hai giá trị.

## 2. Ví dụ xuyên suốt: vị trí đầu tiên có tổng đủ ngưỡng

### 2.1. Đề bài và hợp đồng

Mỗi bộ dữ liệu cho dãy n số nguyên không âm và q câu hỏi. Với ngưỡng dương K, hãy in chỉ số nhỏ nhất p sao cho tổng từ phần tử đầu đến p **ít nhất bằng K**. Nếu tổng cả dãy vẫn nhỏ hơn K, in −1.

Dữ kiện:

```text
1 ≤ số bộ ≤ 100
1 ≤ n,q ≤ 200 000 cho mỗi bộ
Tổng n qua mọi bộ không vượt 200 000
Tổng q qua mọi bộ không vượt 200 000
0 ≤ a[i] ≤ 10⁹
1 ≤ K ≤ 10¹⁴
Chỉ số phần tử bắt đầu từ 1.
```

Đầu vào có số bộ. Với mỗi bộ: n, q; n số của dãy; rồi q giá trị K. Các số phân cách bằng khoảng trắng. Đầu ra có một chỉ số hoặc −1 cho mỗi câu hỏi, theo thứ tự đầu vào, không có nhãn hoặc dòng trống ngăn bộ.

Ví dụ:

```text
Input
2
4 4
1000000000 1000000000 1000000000 0
1
2000000000
3000000000
3000000001
1 1
0
1

Output
1
2
3
-1
-1
```

Ba phần tử đầu của bộ một tạo các tổng một tỷ, hai tỷ và ba tỷ. Phần tử 0 cuối không tăng tổng. Bộ hai là một dữ liệu độc lập; không có tổng dương nên ngưỡng 1 không đạt được.

### 2.2. Ý tưởng thuật toán

Đặt:

```text
prefix[0] = 0
prefix[i] = prefix[i−1] + a[i].
```

Do mọi phần tử không âm:

```text
prefix[0] ≤ prefix[1] ≤ ... ≤ prefix[n].
```

Với K cố định, điều kiện `prefix[p] ≥ K` có dạng false rồi true theo p. Có thể tìm vị trí đúng đầu tiên bằng nhị phân.

Thuật toán chỉ phù hợp với tính đơn điệu đã nêu. Nếu đề cho số âm, tổng tiền tố vẫn tính được nhưng không còn bảo đảm có thứ tự để tìm theo cùng cách.

Bài này đủ đơn giản để đối chiếu bằng cách cộng từ trái sang phải cho từng câu hỏi trên dữ liệu nhỏ. Nhờ vậy, các lỗi cài đặt không bị che sau một lời giải đối chứng cùng dùng nhị phân.

## 3. Nhóm một: kiểm tra tràn số từ đầu biểu thức

### 3.1. Tách miền phần tử và miền tổng

Ở giới hạn mỗi bộ, tổng không vượt:

```text
200 000 × 10⁹ = 2 × 10¹⁴.
```

Trong môi trường int 32 bit thông dụng, từng a[i] vừa int nhưng tổng không vừa. Trong ca mẫu, tiền tố thứ ba đã là `3 000 000 000`, vượt `2 147 483 647`.

K cũng có thể vượt miền int. Nếu chỉ đổi prefix mà vẫn đọc K vào int, hợp đồng số học vẫn chưa được đáp ứng.

Một bảng vai trò giúp kiểm tra đầy đủ:

| Đại lượng | Cận | Kiểu phù hợp trong môi trường đang xét |
|---|---:|---|
| n, q, chỉ số bộ | 200 000 hoặc 100 | int |
| Chỉ số tiền tố và vị trí trả về nội bộ | n+1 | int |
| Phần tử | `10⁹` | int hoặc long long theo biểu thức |
| Tiền tố | `2 × 10¹⁴` | long long |
| Ngưỡng K | `10¹⁴` | long long |

Chọn kiểu theo vai trò. Không cần tăng mọi chỉ số lên kiểu rộng nếu cận không đòi hỏi, nhưng mọi phép tính liên quan tổng phải đủ miền.

### 3.2. Kiểu của biến đích có thể quá muộn

```cpp
int a = 1000000000;
int b = 1000000000;
int c = 1000000000;
long long total = a + b + c;
```

Phép cộng được tính từ các toán hạng int trước khi gán. Muốn tính tổng bằng kiểu rộng ngay từ đầu, chuyển một toán hạng trước:

```cpp
long long total = static_cast<long long>(a) + b + c;
```

Trong bản tổng tiền tố có prefix long long, phép cộng với một phần tử nguyên phù hợp sẽ dùng kiểu rộng. Viết các biến rõ ràng giúp thấy điều đó, thay vì chỉ nhìn kiểu của dòng cout.

Ép kiểu ngoài cả biểu thức như `static_cast<long long>(a+b+c)` không sửa được phép cộng đã vượt miền bên trong.

### 3.3. Tràn có thể phá giả thiết của thuật toán

Nếu prefix không còn mô tả tổng chính xác, nó có thể không còn tăng theo thứ tự chương trình quan sát. Nhị phân khi đó đang chạy trên một điều kiện không còn khớp chứng minh.

Trong C++, tràn số nguyên có dấu là hành vi không xác định. Không khẳng định nó chắc chắn quay thành một số âm cụ thể. Căn cứ để sửa là cận không vừa kiểu, không phải một mẫu kết quả sai tình cờ.

Đổi sang không dấu cũng không tự khôi phục tổng chính xác: kiểu vẫn có miền hữu hạn và phép toán theo mô-đun có thể không đúng với yêu cầu.

### 3.4. Ca phân biệt cần nhỏ nhưng đủ lớn về giá trị

Dùng:

```text
1
3 1
1000000000 1000000000 1000000000
3000000000
```

Kết quả đúng là 3. Ca này đồng thời chạm miền của prefix và K. Nếu muốn thu hẹp lỗi, kiểm tra riêng kiểu K bằng một dữ liệu có tổng nhỏ và ngưỡng rất lớn, rồi kiểm tra xây prefix bằng việc quan sát các tiền tố cục bộ.

Không cần n tối đa để phát hiện tràn 32 bit. Ngược lại, ca vài phần tử nhỏ đều bằng 1 không xác nhận miền số cho dữ liệu lớn.

## 4. Nhóm hai: kiểm tra miền chỉ số và giá trị đánh dấu

### 4.1. Ghi rõ phần tử nào thật sự tồn tại

Nếu vector prefix có n+1 phần tử, chỉ số hợp lệ là:

```text
0,1,...,n.
```

Trong bài này, prefix[0] là tổng không phần tử. Câu hỏi yêu cầu p từ 1 đến n; vì K dương, p=0 không phải đáp án.

Có thể dùng n+1 làm giá trị đánh dấu “không có vị trí”, nhưng **n+1 không trở thành chỉ số được phép đọc của vector**. Giá trị đánh dấu thuộc miền kết quả nội bộ, không thuộc vùng lưu dữ liệu.

Phân biệt hai miền giúp tránh câu lệnh `prefix[result]` khi result đang là n+1.

### 4.2. Đoạn đóng và nửa mở cần công thức riêng

Một hàm có thể tìm trong khoảng giá trị chỉ số đóng `[low,high]`. Một giao diện iterator có thể dùng phạm vi nửa mở `[begin,end)`.

Với vector đánh số từ 0, `end()` là vị trí sau phần tử cuối, không phải một phần tử để giải tham chiếu. Với bản tự viết dùng n+1 làm ứng viên sentinel, cũng cần bảo đảm không đọc ở đó.

Không trộn `<=` của một vòng duyệt đoạn đóng với cách cấp phát theo độ dài đoạn nửa mở. Một phần tử, phần tử cuối và không có đáp án là các ca tốt để lộ sự trộn quy ước.

### 4.3. Kiểm tra trước khi truy cập

Nếu dùng một chỉ số có thể bằng n+1, phải xác định nó hợp lệ trước khi đọc phần tử. Một điều kiện ở dòng sau không bảo vệ truy cập ở dòng trước.

Tương tự, `reserve(k)` chỉ chuẩn bị dung lượng cho vector, không tạo k phần tử. Nếu size vẫn là 0, truy cập v[0] không hợp lệ dù capacity lớn.

Khi dùng kiểu kích thước không dấu, chú ý các biểu thức như `size−1` lúc size bằng 0. Trong đề n ≥ 1, không cần tạo ca n=0 để bác bỏ lời giải; nhưng một hàm tổng quát cam kết xử lý rỗng phải có hợp đồng riêng cho trường hợp đó.

### 4.4. Ca nhỏ cho đầu và cuối

Các ca độc lập sau nhắm vào miền chỉ số:

| Dãy | K | Đáp án | Điều cần xem |
|---|---:|---:|---|
| `[5]` | 1 | 1 | Vị trí đầu cũng là cuối |
| `[5]` | 5 | 1 | Dấu bằng ở một phần tử |
| `[5]` | 6 | −1 | Kết quả sentinel, không đọc ngoài mảng |
| `[0,0,4]` | 4 | 3 | Đáp án đúng ở phần tử cuối |
| `[2,0,3]` | 2 | 1 | Tiền tố trùng, phải lấy vị trí đầu |

Nếu chỉ sai ở trường hợp không có đáp án, xem nhánh chuyển n+1 sang −1 trước khi sửa toàn bộ cách xây tổng.

Nếu sai ở đầu trái bằng 1 của một công thức đoạn, xem truy cập prefix[0]. Nếu sai ở phần tử cuối, đối chiếu điều kiện `< n`, `<= n` và số phần tử đã cấp phát.

## 5. Nhóm ba: kiểm tra trạng thái cũ và quyền sở hữu

### 5.1. Mỗi giá trị thuộc một lần xử lý nào?

Những thành phần phải thuộc một bộ gồm:

- n, q và dãy hiện tại.
- prefix[0] và các tiền tố đang có hiệu lực.
- K của từng câu hỏi.
- low, high trong mỗi lần tìm kiếm.
- Dãy câu trả lời nếu chương trình giữ lại trước khi in.

Một bảng hướng cố định hoặc một hằng không cần đặt lại vì không chứa trạng thái của bộ trước. Mảng prefix đã tính thì khác: nó mang dữ liệu và cần được tạo hoặc ghi đè đúng trước khi dùng.

Không chỉ hỏi “đã clear chưa?”. Hãy hỏi mọi giá trị có thể được đọc đã được khởi tạo theo bộ hiện tại chưa.

### 5.2. Một lỗi thường gặp: ghi đè thiếu ô gốc

Giả sử dùng một mảng toàn cục, tính tiếp từ một biến running chưa đưa về 0 hoặc giữ prefix[0] từ một việc khác. Dãy của bộ sau có thể được cộng thêm tổng bộ trước.

Nếu luôn tạo `vector<long long> prefix(n+1,0)` trong hàm giải từng bộ và dùng đúng công thức, trạng thái ban đầu rõ ràng hơn. Nếu tái sử dụng vùng toàn cục, phải nêu chính xác vùng nào được ghi lại và ô gốc được đặt ở đâu.

Không xóa một vùng rất lớn tùy ý nếu mọi ô cần dùng sẽ được ghi đè đầy đủ. Có thể giảm công việc khởi tạo, nhưng phải chứng minh không còn nhánh đọc dữ liệu cũ.

### 5.3. Thử các bộ theo thứ tự khác nhau

Một phép kiểm tra hữu ích cho các bộ độc lập là:

- Chạy A riêng, chạy B riêng.
- Chạy A rồi B trong cùng đầu vào nhiều bộ.
- Chạy B rồi A.
- Chạy lại A sau một bộ có kích thước lớn hơn.

Kết quả của A phải không phụ thuộc bộ đi trước. Đầu ra chung có thể khác thứ tự vì bạn đã đổi thứ tự bộ, nên cần so đúng nhóm câu trả lời tương ứng, không chỉ so toàn tệp nguyên văn.

Với đề có một bộ duy nhất, không tự thêm nhiều bộ vào tệp rồi kết luận chương trình thiếu reset. Phép kiểm tra này áp dụng khi hợp đồng thật có nhiều bộ hoặc khi một hàm được thiết kế để gọi nhiều lần.

### 5.4. Một ca hai bộ nhắm vào giá trị cũ

```text
2
2 1
9 9
1
2 1
0 0
1
```

Kết quả đúng:

```text
1
-1
```

Bộ sau không có tổng dương. Nếu nó trả một chỉ số nhờ tổng hoặc dữ liệu cũ, tìm nơi biến khởi tạo còn sót.

Có thể thử thêm bộ lớn rồi nhỏ và nhỏ rồi lớn để phát hiện vòng lặp dùng kích thước cũ. Dữ liệu cũ ở phần ngoài n hiện tại không nhất thiết sai nếu không bao giờ được đọc; chính phạm vi dùng mới quyết định lỗi.

### 5.5. Trạng thái có thể bị sửa qua tham chiếu hoặc bản sao nông

Một hàm nhận quyền sửa mảng có thể làm đầu vào của phép kiểm tra sau thay đổi. Trong các ngôn ngữ có tham chiếu tới đối tượng, hai tên cũng có thể cùng trỏ một cấu trúc thay vì tạo hai dữ liệu độc lập.

Khi đối chiếu hai lời giải, giữ đầu vào gốc và biết hàm nào được phép sửa. Nếu chương trình nhanh sắp xếp dãy trước rồi bản chậm nhận đúng dãy đã đổi, hai phép tính không còn trên dữ liệu gốc như dự định.

Trạng thái cũ không chỉ là một biến global chưa reset. Nó còn là sự phụ thuộc ngầm vào lịch sử gọi hoặc việc dùng chung dữ liệu không đúng hợp đồng.

## 6. Nhóm bốn: điều kiện dừng và đại lượng tiến triển

### 6.1. Chứng minh vòng lặp sẽ tiến lên

Một vòng lặp cần:

1. Điều kiện chạy phù hợp trạng thái.
2. Mỗi nhánh xử lý làm tiến triển về phía kết thúc.
3. Giá trị trả hoặc trạng thái sau khi dừng có đúng ý nghĩa không.

Nhị phân có thể dùng độ dài khoảng làm đại lượng tiến triển. Duyệt dãy dùng số phần tử chưa xử lý. Duyệt đồ thị có thể dựa trên mỗi trạng thái được phát hiện và xử lý hữu hạn lần.

Tìm một biến “có tăng” chưa đủ nếu có nhánh không tăng hoặc sau đó lại đặt về giá trị cũ. Cần xét mọi đường đi trong thân vòng lặp.

### 6.2. Biến thể nhị phân có sentinel

Với bài tiền tố, dùng:

```text
low = 1
high = n+1
```

Giá trị n+1 đại diện cho một vị trí trả lời “không có”. Bất biến:

> Đáp án nội bộ là vị trí đầu tiên đạt K, hoặc n+1 nếu không có; nó luôn nằm trong đoạn đóng [low,high].

Khi low < high:

```text
mid = low + (high-low)/2.
```

Vì high không vượt n+1 và mid nhỏ hơn high, mid không vượt n. Do đó mọi lần đọc prefix[mid] đều nằm trong mảng.

Nếu prefix[mid] ≥ K, vị trí đầu tiên đạt ngưỡng không ở bên phải mid, nên đặt high=mid. Nếu nhỏ hơn, mọi vị trí không lớn hơn mid cũng chưa đạt, nên đặt low=mid+1.

Mỗi lần khoảng ngắn đi. Khi low=high, đó là đáp án nội bộ. Nếu nó bằng n+1, in −1 mà không truy cập prefix tại sentinel.

### 6.3. Khoảng hai giá trị làm lộ cập nhật sai

Với n=1, a=[5], K=6, bắt đầu low=1, high=2, mid=1. Điều kiện tại mid sai.

Nếu viết `low=mid`, khoảng vẫn là [1,2]. Lượt tiếp theo lặp y hệt và có thể không kết thúc. Cập nhật đúng là low=mid+1, thành [2,2].

Đây là ca nhỏ để phân biệt lỗi tiến triển với một thuật toán cần nhiều công việc ở n lớn. Nếu n=1 đã bị kẹt, benchmark n=200000 không giúp ước lượng hằng số.

### 6.4. Dừng được nhưng có thể dừng sai

Một vòng nhị phân có thể kết thúc nhưng trả phần tử đúng cuối thay vì đầu tiên. Với prefix có giá trị lặp, khác biệt trở nên rõ.

Dãy `[2,0,3]` có prefix[1]=prefix[2]=2. Ngưỡng 2 phải trả 1, không phải 2. Dùng một dấu hoặc cách cập nhật thuộc biến thể tìm vị trí cuối có thể cho đáp án hợp lệ về tổng nhưng không nhỏ nhất.

Vì vậy, kiểm tra kết thúc gồm cả sự hữu hạn và hậu điều kiện. “Không còn TLE” chưa chứng minh chỉ số tìm được đúng.

### 6.5. Đọc đến hết tệp cũng phải dựa vào thao tác đọc

Nếu một bài thật sự yêu cầu đọc tới EOF, dùng kết quả đọc để quyết định có dữ liệu hay chưa. Không dùng `while (!cin.eof())` rồi xử lý cả lần đọc đã thất bại.

Với bài hiện tại, số bộ và số câu hỏi đã được cho, nên duyệt đúng số lượng. Đừng trộn một vòng đọc đến EOF bên ngoài với một cấu trúc đã có số bộ khi không có căn cứ.

Điều kiện dừng luôn phải đến từ hợp đồng đầu vào hoặc bất biến thuật toán, không từ một mẫu vòng lặp quen tay.

## 7. Cài đặt C++17 thể hiện rõ cả bốn nhóm điều kiện

```cpp
#include <iostream>
#include <vector>
using namespace std;

int firstPrefixAtLeast(const vector<long long>& prefix,
                       long long target) {
    // prefix có n+1 phần tử, prefix[0]=0 và không giảm.
    // target > 0. Trả chỉ số từ 1..n, hoặc -1 nếu không có.
    const int n = static_cast<int>(prefix.size()) - 1;
    int low = 1;
    int high = n + 1;  // Sentinel; không truy cập prefix[high] tùy ý.

    while (low < high) {
        int mid = low + (high - low) / 2;
        if (prefix[mid] >= target) {
            high = mid;
        } else {
            low = mid + 1;
        }
    }

    return low == n + 1 ? -1 : low;
}

void solveCase() {
    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 1; i <= n; ++i) {
        long long value;
        cin >> value;
        prefix[i] = prefix[i - 1] + value;
    }

    for (int query = 0; query < q; ++query) {
        long long target;
        cin >> target;
        cout << firstPrefixAtLeast(prefix, target) << '\n';
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCases;
    if (!(cin >> testCases)) {
        return 0;
    }
    for (int caseIndex = 0; caseIndex < testCases; ++caseIndex) {
        solveCase();
    }
    return 0;
}
```

### 7.1. Những điều được bảo đảm bởi thiết kế

- Số học: tiền tố, phần tử đọc và ngưỡng dùng long long; cận tổng đã được tính.
- Chỉ số: vector có đúng n+1 phần tử; mid chỉ thuộc 1..n khi được đọc.
- Trạng thái: prefix được tạo mới theo bộ, low và high được tạo mới theo câu hỏi.
- Dừng: mỗi nhánh làm giảm độ dài khoảng nguyên; các vòng đọc có số lượt theo input.

Hàm nhận prefix qua tham chiếu hằng, không tạo một bản sao cả bảng mỗi truy vấn và không sửa dữ liệu dùng chung. Kiểu trả int phù hợp với chỉ số và giá trị −1 trong miền đề.

### 7.2. Độ phức tạp

Xây tiền tố O(n), mỗi câu hỏi O(log(n+1)), tổng theo các bộ là:

```text
O(Σn + Σq × log(Nmax+1)),
```

với Nmax là kích thước bộ lớn nhất. Một cách viết chi tiết hơn là `O(Σ(nᵢ + qᵢ log(nᵢ+1)))`.

Bộ nhớ theo dữ liệu là O(Nmax) khi xử lý tuần tự và không giữ các bảng cũ. Nếu long long 8 byte, phần tử prefix của một bộ n=200000 cần 1.600.008 byte, chưa tính môi trường và phần quản lý.

Các mã trong bài là hướng dẫn; chưa có tuyên bố đã biên dịch, đo thời gian hoặc nhận verdict của một hệ thống chấm.

## 8. Một bộ kiểm tra có mục đích cho cả bốn nhóm

### 8.1. Tách ca theo điều cần phân biệt

| Mục tiêu | Ca hoặc cách thử | Điều mong đợi |
|---|---|---|
| Cận kiểu tổng | Ba phần tử `10⁹`, K=`3×10⁹` | Trả 3 bằng số học chính xác |
| Cận kiểu ngưỡng | Dãy nhỏ, K rất lớn trong miền | Trả −1, đọc K thành công |
| Chỉ số đầu | Một phần tử đã đủ | Trả 1 |
| Chỉ số cuối | `[0,0,4]`, K=4 | Trả 3 |
| Sentinel | Một phần tử chưa đủ | Trả −1, không đọc ngoài vector |
| Tìm đầu tiên | `[2,0,3]`, K=2 | Trả 1 dù prefix trùng |
| Reset | Bộ dương rồi bộ toàn 0 | Bộ sau không dùng tổng cũ |
| Tiến triển | n=1, ngưỡng không đạt | Vòng tìm kiếm kết thúc |

Một ca có thể chạm nhiều nhóm, nhưng lúc điều tra nên biết nhóm nào đang cần xác nhận. Nếu chương trình không đọc được K vì kiểu sai, chưa nên dùng kết quả của nó để kết luận vòng nhị phân.

### 8.2. Đối chiếu bằng duyệt trực tiếp

Với dữ liệu nhỏ:

```python
def first_position_direct(values, target):
    total = 0
    for index, value in enumerate(values, start=1):
        total += value
        if total >= target:
            return index
    return -1
```

Hàm dùng đúng giả thiết phần tử không âm và ngưỡng dương của bài. Nó dừng ở lần đạt đầu tiên và không dùng nhị phân, nên tạo cách đối chiếu khác.

Trên miền nhỏ, tạo nhiều câu hỏi gồm ngưỡng ngay dưới, bằng và ngay trên các tiền tố, đồng thời giữ K trong miền dương. Nếu prefix bằng 0, một giá trị K=0 nằm ngoài hợp đồng ở đây và không dùng để bác bỏ mã chỉ cam kết K≥1.

Không chạy bản trực tiếp O(nq) ở giới hạn lớn rồi nhầm thời gian của công cụ đối chứng với bản nhanh.

### 8.3. Kiểm tra quan hệ giữa các lần chạy

Với các câu hỏi độc lập trên cùng dãy, đổi thứ tự câu hỏi phải chỉ đổi thứ tự câu trả lời tương ứng. Nếu một câu hỏi cho kết quả khác vì câu hỏi trước nó thay đổi, hàm có thể giữ trạng thái ngầm.

Với bộ dữ liệu độc lập, đổi thứ tự các bộ cũng phải giữ kết quả theo từng bộ. Đây là cách kiểm tra trạng thái cũ mà không cần biết mọi đáp án bằng tay, nhưng vẫn cần bảo đảm công cụ đối chiếu ánh xạ đúng thứ tự.

Các quan hệ này chỉ là điều kiện cần. Một chương trình luôn in −1 cũng có thể giữ kết quả qua mọi hoán vị nhưng vẫn sai trên các ca có đáp án.

## 9. Thu hẹp nguyên nhân khi có sai lệch

### 9.1. Tìm giá trị hoặc bước đầu tiên sai

Nếu prefix sai từ i=3, hãy xem phép cộng và kiểu ở đó trước khi truy vết hàng chục lượt nhị phân. Nếu prefix đúng mà low, high không đổi, tập trung điều kiện dừng và cập nhật.

Nếu chỉ sai khi chạy cùng bộ khác, kiểm tra dữ liệu khởi tạo, kích thước và biến còn sống trước khi thay toàn bộ thuật toán. Nếu sai cả khi chạy riêng, trạng thái bộ trước không phải lời giải thích đủ.

Một đường kiểm tra hữu ích:

```text
Input đã đọc đúng chưa?
Tiền tố có đúng giá trị và thứ tự không?
Khoảng tìm kiếm ban đầu có chứa đáp án không?
Mỗi lần đọc mid có hợp lệ không?
Mỗi nhánh có giữ đáp án và làm khoảng ngắn đi không?
Kết quả sentinel có được chuyển đúng không?
```

### 9.2. Thu nhỏ nhưng giữ đúng loại lỗi

Với lỗi trạng thái cũ, đừng xóa hết bộ đi trước rồi chỉ giữ bộ bị sai nếu làm vậy lỗi biến mất. Ca nhỏ có thể cần đúng hai bộ.

Với lỗi tràn, giảm mọi giá trị về 0 hoặc 1 có thể mất cơ chế. Với lỗi nhị phân không tiến lên, một phần tử thường đã đủ. Với lỗi chỉ số phụ thuộc n cụ thể, giảm n tùy ý cần được kiểm tra lại.

Sau mỗi phép giảm, tính lại đáp án và xác nhận sai lệch vẫn tồn tại trên dữ liệu hợp lệ. Không giữ một lỗi đọc thiếu do quên sửa q làm phản ví dụ cho lỗi thuật toán ban đầu.

### 9.3. Không sửa triệu chứng bằng giá trị tùy ý

Nếu một tổng sai thành âm, lấy trị tuyệt đối không khôi phục tổng đúng. Nếu một chỉ số ra ngoài, ép nó vào khoảng hợp lệ bằng min hoặc max có thể che việc tìm kiếm đã sai. Nếu vòng lặp bị kẹt, dừng sau 100 lượt chỉ làm nó kết thúc với trạng thái chưa được chứng minh.

Thay đổi cần khôi phục bất biến hoặc miền an toàn: kiểu đủ rộng, giới hạn truy cập đúng, khởi tạo thuộc bộ hiện tại và bước cập nhật tiến triển có căn cứ.

Sau sửa, chạy lại ca gây lỗi và ca biên liên quan. Nếu đổi cấu trúc hoặc sao chép, kiểm tra thêm thời gian và bộ nhớ bị ảnh hưởng.

## 10. Công cụ kiểm tra bổ sung và giới hạn của chúng

Compiler có thể cung cấp cảnh báo về kiểu, biến chưa dùng hoặc một số đường đọc chưa khởi tạo. Một công cụ kiểm tra cục bộ có thể phát hiện một số truy cập ngoài vùng và hành vi không hợp lệ trên ca đã chạy.

Những công cụ ấy hỗ trợ điều tra, không chứng minh tất cả lần chạy hợp lệ. Chúng cũng không thay thế việc biết prefix có n+1 ô và tổng có cận `2×10¹⁴`.

Khi dùng một cấu hình có kiểm tra bổ sung, lưu lệnh và thông báo. Thời gian hoặc bộ nhớ của bản ấy có thể khác bản nộp. Kiểm tra tính đúng với công cụ rồi đánh giá tài nguyên của cấu hình phù hợp, giữ rõ hai loại bằng chứng.

Nếu thêm hoặc bỏ log làm chương trình đổi kết quả, tìm lỗi khởi tạo, truy cập hoặc tác dụng phụ của log. Không giữ một câu lệnh in như cách chữa cho hành vi chưa được hiểu.

Một bản không có cảnh báo vẫn cần chứng minh và kiểm thử. Một bản đúng ca biên vẫn cần miền kiểu và điều kiện dừng áp dụng toàn đầu vào.

## 11. Ghi lại điều đã xác nhận

Một bản ghi ngắn cho mỗi lỗi:

```text
Nhóm nghi ngờ:
Phiên bản và cấu hình:
Ca nhỏ tái hiện:
Kết quả đúng:
Kết quả hoặc hành vi thực tế:
Bước đầu vi phạm miền hoặc bất biến:
Nguyên nhân đã xác nhận:
Thay đổi:
Ca chạy lại:
Phần tài nguyên cần xác nhận nếu có:
```

Ví dụ: “Ca ba số một tỷ làm prefix[3] vượt int 32 bit; đổi prefix và phép đọc K sang long long; kiểm tra lại ngưỡng bằng tổng, ngưỡng lớn hơn tổng và bộ toàn 0”. Câu này liên kết nguyên nhân, sửa và phạm vi kiểm tra.

Nếu mới có giả thuyết, ghi đúng là giả thuyết. Không gọi một lần chạy đúng là đã nhận Accepted, cũng không gọi một bảng dự toán là số đo bộ nhớ thực tế.

## 12. Bài tập tự đối chiếu

1. Với n≤200000 và a[i]≤`10⁹`, vì sao int đủ cho từng phần tử nhưng không đủ cho prefix?
2. Trong hàm nhị phân dùng high=n+1, điều gì bảo đảm mid không bằng n+1 lúc truy cập?
3. Nếu đáp án nội bộ là n+1, có được kiểm tra `prefix[answer]` trước khi in −1 không?
4. Dãy `[2,0,3]`, K=2 kiểm tra điều gì ngoài việc tổng có đạt ngưỡng?
5. Nếu một bộ chỉ sai sau một bộ khác nhưng đúng khi chạy riêng, nhóm nguyên nhân nào đáng ưu tiên?
6. Vì sao `low=mid` ở nhánh sai có thể làm vòng tìm kiếm không dừng khi low và high kề nhau?
7. Có nên tự thêm K=0 vào bộ test của lời giải chỉ cam kết xử lý K≥1 rồi coi đó là phản ví dụ hợp lệ không?
8. Tắt log làm mã chạy sai còn bật log thì đúng. Có thể xem việc bật log là cách sửa đáng tin không?

### Gợi ý đối chiếu

1. Tổng có thể tới `2×10¹⁴`, vượt miền có dấu 32 bit dù từng phần tử không vượt một tỷ.
2. Khi low<high, mid lấy sàn nên nhỏ hơn high; high≤n+1 nên mid≤n.
3. Không. Sentinel nằm ngoài các chỉ số 0..n đã cấp phát.
4. Các tiền tố bằng nhau và yêu cầu lấy vị trí đúng đầu tiên, không chỉ một vị trí có tổng đủ.
5. Trạng thái cũ, kích thước hoặc dữ liệu dùng chung chưa đặt lại; vẫn cần ca xác nhận thay vì kết luận ngay.
6. Mid có thể bằng low, nên gán lại low giữ nguyên khoảng. Cập nhật đúng của biến thể này là mid+1.
7. Không. Có thể dùng để nghiên cứu mở rộng hợp đồng, nhưng không bác bỏ bảo đảm trên miền đã nêu.
8. Không. Cần tìm tác dụng phụ, biến chưa khởi tạo hoặc hành vi không được bảo đảm khiến biểu hiện đổi.

Khi rà mã, hãy đặt bốn loại miền cạnh nhau: giá trị số, chỉ số, vòng đời và tiến triển. Một cài đặt đáng tin phải giữ được cả bốn trong từng bộ, từng lời gọi và từng lượt lặp; ca kiểm thử nhỏ giúp xác nhận các điểm dễ vi phạm, còn lập luận làm rõ vì sao chúng được bảo toàn trên toàn miền hợp lệ.