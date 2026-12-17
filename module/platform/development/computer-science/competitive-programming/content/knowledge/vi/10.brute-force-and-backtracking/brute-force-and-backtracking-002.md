# Thiết kế trạng thái đệ quy và thao tác khôi phục

Quay lui không chỉ là gọi một hàm từ chính nó. Bạn đang duyệt một cây quyết định, trong đó mỗi lời gọi đại diện cho một phần cấu hình. Muốn các nhánh độc lập, trạng thái phải có ý nghĩa rõ trước khi đi xuống và được khôi phục đúng khi quay về.

Một lỗi thiếu `pop_back`, quên bỏ cờ đã dùng hoặc giữ tham chiếu tới đường đi đang thay đổi có thể làm nhánh sau nhận dữ liệu của nhánh trước. Chương trình vẫn chạy và tạo một số kết quả có vẻ hợp lệ, nhưng đã bỏ sót hoặc thêm cấu hình sai.

Nguyên tắc trung tâm của bài học là:

> Khi một nhánh kết thúc, mọi dữ liệu dùng chung có vai trò mô tả nhánh hiện tại phải trở lại trạng thái trước lúc thử lựa chọn đó.

Không phải mọi biến đều cần hoàn tác. Tham số truyền theo giá trị đã có bản riêng; dữ liệu cố định không bị sửa; kết quả tổng hợp có thể cần được giữ lại. Bài học dùng C++17 và bài N quân hậu để thiết kế những vai trò ấy, chứng minh bất biến và kiểm thử quá trình khôi phục.

## 1. Xác định một lời gọi đại diện cho điều gì

### 1.1. Mô tả trạng thái bằng một câu

Trước khi viết thân hàm, hoàn thành câu:

```text
search(state) xử lý mọi cách hoàn thiện của ...
```

Ví dụ:

- `search(index,sum)` xét các quyết định còn lại từ index khi phần trước có tổng sum.
- `search(row)` xét cách đặt hậu ở các hàng từ row trở đi khi các hàng trước đã được đặt hợp lệ.
- `search(currentVertex)` xét các đường tiếp tục từ đỉnh hiện tại với tập vị trí đã dùng trong đường hiện tại.

Tên tham số chưa đủ. Cần biết phần dữ liệu nào đã cố định bởi quyết định trước, phần nào chưa được quyết định và những điều kiện nào luôn đúng tại đầu lời gọi.

### 1.2. Trạng thái phải đủ để quyết định bước tiếp theo

Nếu chỉ truyền số phần tử đã chọn nhưng điều kiện còn phụ thuộc các vị trí đã chọn, bạn vẫn cần thông tin về chúng hoặc một biểu diễn tương đương.

Nếu đang tìm đường không lặp đỉnh, chỉ biết đỉnh hiện tại chưa đủ để biết đỉnh nào còn được phép đi trong nhánh ấy. Nếu đặt quân hậu, chỉ biết số hậu đã đặt chưa cho biết cột và đường chéo nào bị chiếm.

Ngược lại, không cần giữ lại mọi chi tiết nếu một biểu diễn gọn đã đủ. Cờ chiếm cột và đường chéo cho phép kiểm tra xung đột nhanh mà không duyệt lại tất cả quân đã đặt.

Một trạng thái tốt vừa đủ cho lựa chọn, điều kiện kết thúc và kết quả. Tính đủ phải có căn cứ từ mô hình, không chỉ từ việc chương trình chạy được một ca.

## 2. Phân loại dữ liệu trước khi quyết định hoàn tác

| Vai trò | Ví dụ | Cách quản lý thường phù hợp |
|---|---|---|
| Dữ liệu cố định | Giá trị đầu vào, kích thước bàn cờ | Truyền đọc qua tham chiếu hằng hoặc lưu ở phạm vi có hợp đồng rõ |
| Trạng thái riêng một lời gọi | index, row, tổng truyền theo giá trị | Mỗi lời gọi có giá trị riêng, không cần sửa lại biến của cha |
| Trạng thái nhánh dùng chung | path, used, các cờ xung đột | Cập nhật trước đệ quy và khôi phục sau đệ quy |
| Kết quả tổng hợp | Số lời giải, tổng tốt nhất | Giữ đóng góp của các nhánh; không xóa khi hoàn tác đường đi |
| Bản lời giải cần lưu | Một đường hoặc cấu hình hoàn chỉnh | Sao chép hoặc chuyển dữ liệu theo vòng đời được xác định |

### 2.1. Tổng truyền theo giá trị không cần trừ lại

```cpp
void search(int index, long long sum) {
    // Nhánh chọn dùng sum + value trong lời gọi mới.
}
```

Nếu sum là tham số giá trị, gọi `search(index+1,sum+value)` không thay sum của cha. Sau khi quay về, sum cũ vẫn còn; thêm một phép trừ để “hoàn tác” có thể làm chính giá trị cha sai.

Nếu thay bằng một biến sum dùng chung và sửa trực tiếp, bạn lại cần quản lý khôi phục. Hai thiết kế đều có thể đúng nhưng không được trộn quy tắc của chúng.

### 2.2. Kết quả không phải trạng thái đường đi

Trong bài đếm mọi cấu hình, một nhánh tìm được ba lời giải phải đóng góp ba vào kết quả chung. Khi quay lại thử nhánh khác, bạn bỏ các lựa chọn trên đường nhưng không trừ số lời giải đã tìm.

Nếu dùng biến global cho kết quả, nó cần khởi tạo một lần cho mỗi bài hoặc bộ dữ liệu, không khởi tạo ở mọi lời gọi và cũng không hoàn tác như used.

Một thiết kế khác là mỗi lời gọi trả về số hoàn thiện và cha cộng các kết quả. Cách này làm rõ dữ liệu tổng hợp, giảm trạng thái ngoài hàm và thuận tiện kiểm tra độc lập.

### 2.3. Chép toàn bộ trạng thái là một lựa chọn có chi phí

Có thể cho mỗi lời gọi một bản sao path và cờ để tránh hoàn tác dùng chung. Điều đó đơn giản hóa một số lập luận nhưng có thể sao chép nhiều dữ liệu ở rất nhiều nút.

Nếu trạng thái kích thước n và cây có M nút, phần sao chép có thể tạo công việc O(nM) cùng nhiều vùng nhớ tạm. Không coi truyền theo giá trị của một vector là một phép toán hằng.

Dùng dữ liệu chung và hoàn tác thường tiết kiệm hơn khi trạng thái lớn, nhưng cần bất biến chặt. Chọn theo quy mô và khả năng kiểm chứng của bài, không áp một cách cho mọi đệ quy.

## 3. Mẫu chọn, đệ quy, khôi phục

Một mẫu tổng quát:

```text
search(state):
    nếu cấu hình đã hoàn chỉnh:
        ghi nhận kết quả
        trả về

    với mỗi lựa chọn hợp lệ:
        lưu thông tin cũ cần thiết
        áp dụng lựa chọn vào trạng thái dùng chung
        gọi search cho phần còn lại
        khôi phục đúng trạng thái trước lựa chọn
```

### 3.1. Bất biến khi vào và ra hàm

Cần hai lời hứa:

1. **Khi vào:** dữ liệu dùng chung mô tả đúng phần cấu hình đã quyết định.
2. **Khi ra:** dữ liệu dùng chung đã trở lại đúng trạng thái lúc hàm được gọi, trừ các kết quả tổng hợp được phép giữ.

Lời hứa thứ hai cho phép cha tiếp tục thử lựa chọn khác mà không phải biết chi tiết các nhánh con vừa đi qua.

Một nhánh có thể sửa nhiều cấu trúc. Hoàn tác chỉ path mà quên used vẫn phá bất biến. Ghi rõ danh sách thay đổi của một lựa chọn giúp đối chiếu từng phần khôi phục.

### 3.2. Khôi phục theo thứ tự ngược dễ suy luận

Nếu một lựa chọn thêm phần tử vào path, đặt cờ rồi cập nhật một cấu trúc phụ, khôi phục theo thứ tự ngược thường giúp giữ quan hệ phụ thuộc rõ ràng.

Không phải mọi thao tác đều buộc thứ tự ngược về toán học, nhưng đây là cách tổ chức giảm việc dùng một giá trị đã bị xóa trước khi cấu trúc khác còn cần nó.

Nếu trạng thái có thể đã có giá trị trước đó, lưu giá trị cũ rồi gán lại thường rõ hơn mặc định xóa về 0. Chỉ được gán false khi biết chính nhánh hiện tại đã đổi cờ từ false sang true và không có chủ sở hữu khác cần cờ ấy.

### 3.3. Hoàn tác phải đi cùng một lựa chọn cụ thể

Nếu đánh dấu `used[c]` trước lời gọi, phải khôi phục đúng c đó. Một biến chỉ số dùng chung bị nhánh con sửa có thể làm bạn xóa nhầm cờ khi quay lại.

Giữ những chỉ số xác định lựa chọn bằng biến cục bộ hoặc tham số giá trị giúp biết chính xác phần nào cần khôi phục. Không dùng một biến global cho cả vòng lựa chọn của mọi độ sâu.

## 4. Ví dụ chính: đếm cách đặt N quân hậu

### 4.1. Đề bài minh họa

Có bàn cờ n×n. Đặt n quân hậu sao cho không có hai quân cùng hàng, cùng cột hoặc cùng đường chéo. Hãy đếm tất cả cách đặt, coi hai cách khác nhau nếu tập ô đặt hậu khác nhau.

Dữ kiện:

```text
1 ≤ n ≤ 13
Có đúng một bộ dữ liệu.
Không có ô cấm.
Không gộp các cấu hình đối xứng do quay hoặc phản chiếu.
```

Đầu vào là n. Đầu ra là một số nguyên: số cách đặt. Không yêu cầu in bàn cờ.

Ví dụ:

```text
Input
4

Output
2
```

Theo chỉ số cột từ 1, hai cấu hình lần lượt theo hàng là:

```text
2 4 1 3
3 1 4 2
```

Chúng là hai cách khác nhau theo hợp đồng, dù có quan hệ đối xứng. Không tự chia kết quả theo đối xứng nếu đề không yêu cầu và chưa có phân tích kích thước các nhóm tương đương.

### 4.2. Chọn một quân ở mỗi hàng

Đặt lần lượt từ hàng 0 tới hàng n−1. Tại hàng row, các hàng trước đã có đúng một quân hợp lệ. Nhờ chọn từng hàng một lần, không cần mảng đánh dấu hàng.

Trạng thái dùng chung:

```text
placement[r] : cột của hậu ở hàng r đã đặt; −1 nếu chưa đặt
usedColumn[c] : cột c có hậu ở một hàng trước hay chưa
usedDown[d]   : đường chéo r−c có hậu hay chưa
usedUp[d]     : đường chéo r+c có hậu hay chưa.
```

row là tham số truyền theo giá trị. n và các kích thước cố định theo một bài. Số lời giải hoàn thiện được trả về từ hàm.

placement giúp mô tả và kiểm tra cấu hình. Với bài chỉ đếm, có thể bỏ nó nếu không cần quan sát đường đi; các cờ đã đủ cho quyết định tiếp theo. Trong bài học, giữ placement để minh họa cả lưu lựa chọn và khôi phục.

### 4.3. Ánh xạ đường chéo vào chỉ số mảng

Với r,c thuộc 0..n−1:

```text
r+c thuộc 0..2n−2.
r−c thuộc −(n−1)..n−1.
```

Dùng:

```text
down = r−c+n−1
up = r+c.
```

Cả hai thuộc 0..2n−2, nên mỗi mảng đường chéo có 2n−1 phần tử.

Kiểu chỉ số có dấu phù hợp cho phép trừ r−c. Không đổi r và c sang kiểu không dấu mà vẫn giữ nguyên suy luận về các giá trị âm trung gian.

## 5. Hợp đồng của lời gọi search(row)

### 5.1. Điều đúng khi vào hàm

- Các hàng 0 tới row−1 có đúng một quân mỗi hàng.
- Các quân ấy không xung đột.
- placement của phần đã đặt mô tả đúng các cột đã chọn.
- Các hàng row tới n−1 chưa có lựa chọn, placement bằng −1.
- Mỗi mảng cờ đánh dấu chính xác các cột hoặc đường chéo bị phần đã đặt chiếm.

Hàm cần đếm mọi cách hoàn thiện các hàng còn lại và trả số ấy. Khi trả về, placement và các mảng cờ phải giống lúc vào.

### 5.2. Điều kiện hợp lệ cho một cột

Tại ô `(row,column)`, kiểm tra ba cờ:

```text
Cột chưa dùng.
Đường chéo down chưa dùng.
Đường chéo up chưa dùng.
```

Hàng hiện tại chưa có hậu theo bất biến. Ba kiểm tra vì vậy đủ để bảo đảm thêm hậu không xung đột với phần trước.

Không cần cấm những ô mà chỉ có thể bị một quân ở hàng tương lai chiếu tới: những hàng ấy chưa có quân. Các lựa chọn tương lai sẽ được kiểm tra khi tới lượt.

### 5.3. Áp dụng và khôi phục

Với một ô hợp lệ:

1. Lưu placement[row] cũ.
2. Gán placement[row]=column.
3. Đặt ba cờ tương ứng thành true.
4. Đệ quy row+1.
5. Xóa ba cờ và khôi phục placement[row].

Tại thời điểm đặt, ba cờ đều false do vừa kiểm tra. Chúng là tài nguyên của lựa chọn hiện tại; các quân trước không dùng những cờ đó. Nhánh con cũng có lời hứa hoàn tác trước khi trả, nên xóa chúng về false là đúng.

Nếu các điều kiện đó không được bảo đảm, gán false tùy ý có thể xóa thông tin của một lựa chọn khác. Khả năng hoàn tác phụ thuộc bất biến, không chỉ hình thức ba câu lệnh đánh dấu.

## 6. Cài đặt C++17 hoàn chỉnh

```cpp
#include <iostream>
#include <vector>
using namespace std;

long long search(int row, int n, vector<int>& placement,
                 vector<unsigned char>& usedColumn,
                 vector<unsigned char>& usedDown,
                 vector<unsigned char>& usedUp) {
    if (row == n) {
        return 1;
    }

    long long ways = 0;
    for (int column = 0; column < n; ++column) {
        int down = row - column + n - 1;
        int up = row + column;

        if (usedColumn[column] || usedDown[down] || usedUp[up]) {
            continue;
        }

        int oldPlacement = placement[row];
        placement[row] = column;
        usedColumn[column] = 1;
        usedDown[down] = 1;
        usedUp[up] = 1;

        ways += search(row + 1, n, placement,
                       usedColumn, usedDown, usedUp);

        usedUp[up] = 0;
        usedDown[down] = 0;
        usedColumn[column] = 0;
        placement[row] = oldPlacement;
    }
    return ways;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<int> placement(n, -1);
    vector<unsigned char> usedColumn(n, 0);
    vector<unsigned char> usedDown(2 * n - 1, 0);
    vector<unsigned char> usedUp(2 * n - 1, 0);

    cout << search(0, n, placement,
                   usedColumn, usedDown, usedUp) << '\n';
    return 0;
}
```

ways là biến tổng hợp riêng của mỗi lời gọi. Sau mỗi nhánh, nó giữ số hoàn thiện đã đếm; không hoàn tác ways cùng cờ.

Các vector truyền bằng tham chiếu để không chép toàn bộ ở mỗi nút. row, n, column, down, up và oldPlacement có phạm vi cục bộ hoặc là tham số giá trị, nên nhánh con không đổi các chỉ số cha đang dùng để hoàn tác.

Trong bài chỉ đếm, placement không được đọc để quyết định cột. Nó được duy trì nhất quán để hỗ trợ kiểm tra và minh họa trạng thái; có thể bỏ cùng toàn bộ thao tác liên quan khi đã có lý do tiết kiệm cấu trúc không dùng.

## 7. Chứng minh lời giải và hợp đồng khôi phục

### 7.1. Khởi tạo

Trước search(0), chưa có hậu nào. placement toàn −1 và mọi cờ false, đúng với bất biến không có hàng trước.

### 7.2. Duy trì khi đi xuống

Nếu một cột qua ba kiểm tra, ô mới không xung đột với bất kỳ hậu nào đã đặt. Các phép gán ghi đúng sự có mặt của quân mới. Những hàng chưa xét vẫn chưa có lựa chọn.

Lời gọi row+1 vì vậy nhận đúng bất biến: phần đã quyết định tăng thêm một hàng hợp lệ.

### 7.3. Khôi phục khi quay về

Theo giả thiết quy nạp, nhánh con trả lại các cấu trúc như lúc nó được gọi. Do đó các cờ của quân hiện tại vẫn đúng và không còn lựa chọn tương lai sót lại.

Các cờ hiện tại trước đó là false, được nhánh này đặt true, nên xóa về false khôi phục đúng. placement[row] cũng được gán lại giá trị cũ. Các hàng và cờ của quân trước không đổi.

Sau nhánh, trạng thái giống hệt trước lúc thử cột ấy. Vòng lặp có thể thử cột khác một cách độc lập.

### 7.4. Đầy đủ và không trùng

Mọi cấu hình hợp lệ có đúng một cột tại mỗi hàng. Khi duyệt theo các cột của cấu hình ấy, mỗi lựa chọn đều qua kiểm tra vì cấu hình không có xung đột. Do đó có một đường tới row=n tạo cấu hình đó.

Hai đường khác nhau phải chọn khác cột ở ít nhất một hàng, nên tạo hai tập ô khác nhau. Không cấu hình nào bị đếm trùng.

Ở row=n, mọi hàng đã đặt hợp lệ nên trả 1 cho đúng một cấu hình. Cộng số hoàn thiện của các nhánh tạo đúng tổng số cách.

### 7.5. Kết thúc và tài nguyên

Mỗi lần đệ quy tăng row thêm 1, độ sâu không vượt n. Vòng cột có n lượt hữu hạn nên quy trình kết thúc.

Nếu chỉ xét ràng buộc cột, các tiền tố lựa chọn là tiền tố của hoán vị. Với cách thử mọi cột ở mỗi nút, một cận trên đơn giản là O(n×n!) thời gian. Kiểm tra đường chéo loại thêm nhiều nhánh nhưng không nên dùng câu “cắt nhánh nhanh” thay cho cận có cơ sở.

Mảng trạng thái và ngăn xếp có bộ nhớ O(n). Không giữ mọi cấu hình; nếu lưu toàn bộ bàn cờ hoặc placement của mỗi nghiệm, phải tính thêm bộ nhớ theo số nghiệm và kích thước mỗi bản.

Số cấu hình không vượt n! vì mỗi cấu hình xác định một hoán vị cột. Với n≤13, ngay cận 13! vẫn vừa số nguyên có dấu 64 bit thông dụng, nên long long đủ cho ways. Đây là cận kiểu số có căn cứ, không chỉ dựa vào các đáp án nhỏ đã biết.

## 8. Truy vết việc quay về trên bàn cờ nhỏ

### 8.1. Một nhánh bị hết lựa chọn cũng phải hoàn tác

Với n=4, thử đặt hậu ở hàng 0, cột 0. Sau đó tại hàng 1 có thể thử cột 2. Tại hàng 2, không cột nào hợp lệ dưới phần đã chọn đó.

Diễn tiến cần có:

| Sự kiện | placement phần đã đặt | Cờ thuộc lựa chọn mới nhất |
|---|---|---|
| Chọn `(0,0)` | `[0]` | Cột 0, down 3, up 0 |
| Chọn `(1,2)` | `[0,2]` | Thêm cột 2, down 2, up 3 |
| Hàng 2 không có cột hợp lệ | `[0,2]` | Không tự thêm hoặc xóa gì |
| Quay về sau lời gọi hàng 2 | `[0,2]` | Vẫn giữ quân `(1,2)` cho tới đoạn hoàn tác của cha |
| Hoàn tác `(1,2)` | `[0]` | Xóa đúng ba cờ của quân ấy |
| Thử cột khác tại hàng 1 | Phụ thuộc lựa chọn tiếp theo | Không bị cột 2 cũ giữ nhầm |

Hàm con không có lựa chọn trả 0. Nó không chịu trách nhiệm xóa quân mà cha đã đặt trước lúc gọi; cha sở hữu thao tác áp dụng và hoàn tác lựa chọn đó.

Nếu cả cha và con đều xóa cùng một phần trạng thái theo hai quy tắc khác nhau, quan hệ sở hữu trở nên khó kiểm chứng. Thiết kế nhất quán là mỗi mức hoàn tác chính những gì nó đã thay đổi.

### 8.2. Log tại thời điểm có ý nghĩa

Một log cục bộ có thể ghi:

```text
ENTER row
CHOOSE row,column
RETURN row+1, numberOfWays
UNDO row,column
```

Kèm placement hoặc một số cờ liên quan trên n nhỏ để tự đối chiếu. Không cần in cả bàn cờ ở mọi nút khi chỉ đang tìm một cờ quên xóa.

Giữ log chẩn đoán riêng với đầu ra số cách. Tắt phần chuẩn bị và xuất log không cần trước khi đo hiệu năng hoặc chuẩn bị mã nộp. Chuyển từ cout sang cerr không tự làm chi phí log biến mất.

## 9. Dừng sớm mà vẫn giữ hợp đồng trạng thái

### 9.1. Tìm một lời giải khác với đếm mọi lời giải

Nếu mục tiêu là tồn tại hoặc chỉ cần một cấu hình, hàm có thể trả bool và dừng khi một nhánh thành công. Nhưng `return true` đặt trước phần hoàn tác có thể để cờ của nhánh ấy còn sót.

Một mẫu giữ hợp đồng vào-ra:

```text
áp dụng lựa chọn
found = search(next)
khôi phục lựa chọn
nếu found:
    trả true
```

Mọi đường trả về sau khi đã sửa dữ liệu phải được kiểm tra: thành công, thất bại và các nhánh dừng khác. Không chỉ đặt hoàn tác ở cuối một đường chạy duy nhất rồi thêm return ở giữa về sau.

### 9.2. Muốn lưu lời giải, sao chép trước khi khôi phục

Nếu placement là đường đi dùng chung đang thay đổi, giữ một tham chiếu hoặc con trỏ tới nó không tạo bản lời giải độc lập. Sau khi quay lui, dữ liệu ấy bị xóa hoặc đổi sang nhánh khác.

Có thể sao chép placement vào answer khi đã tìm cấu hình hoàn chỉnh, rồi khôi phục các cờ như bình thường. Chi phí sao chép O(n) cho một lời giải cần được tính, nhưng không phải lưu O(n) tại mọi nút.

Nếu lưu nhiều lời giải, mỗi bản cần có vòng đời và quyền sở hữu riêng. Đừng thêm cùng một đối tượng đường đi đang thay đổi vào một cấu trúc tham chiếu rồi tưởng đã lưu nhiều ảnh chụp độc lập.

### 9.3. Có thể chủ động để trạng thái lời giải không hoàn tác không?

Một thiết kế có thể quy định khi thành công thì giữ lại cấu hình trong trạng thái dùng chung để bên gọi đọc. Khi đó hợp đồng vào-ra đã thay đổi và mọi mức cha phải tuân theo nhánh thành công ấy.

Cách này đòi hỏi giải thích rõ, đặc biệt nếu hàm được gọi lại hoặc còn xử lý dữ liệu sau đó. Không vô tình có hành vi “thành công thì để lại cờ” chỉ vì quên hoàn tác rồi coi đó là thiết kế.

Trong giai đoạn học, giữ một hợp đồng khôi phục thống nhất và lưu answer riêng thường dễ kiểm tra hơn.

## 10. Kiểm thử khôi phục, không chỉ kiểm tra số cuối

### 10.1. Các ca nhỏ của N quân hậu

| n | Số cách | Điều hữu ích để kiểm tra |
|---:|---:|---|
| 1 | 1 | Đi tới base case bằng một lựa chọn |
| 2 | 0 | Mọi nhánh thất bại và quay về |
| 3 | 0 | Nhiều mức rồi hết lựa chọn |
| 4 | 2 | Cần tìm được các nhánh khác nhau sau hoàn tác |

Số lượng này là kết quả toán học tự đối chiếu cho bài học, không phải báo cáo đã chạy mã ở một môi trường cụ thể.

Ca n=1 có thể đúng ngay cả khi hoàn tác sai, vì không có nhiều nhánh sau đó để chịu ảnh hưởng. n=4 hữu ích hơn để lộ trạng thái nhánh trước chặn nhánh sau.

### 10.2. Kiểm tra trạng thái sau lời gọi

Với hợp đồng mã đã cho, sau search(0):

- placement phải trở lại toàn −1.
- usedColumn, usedDown, usedUp phải trở lại toàn 0.
- Kết quả số cách vẫn được giữ trong giá trị trả về.

Trong công cụ cục bộ có thể kiểm tra những hậu điều kiện ấy. Nếu số cuối tình cờ đúng mà các cờ không khôi phục, hàm vẫn chưa đáp ứng giao diện đã hứa và có thể hỏng khi dùng lại.

Gọi lại search với cùng trạng thái đã khôi phục phải cho cùng kết quả. Một hàm đếm không giữ biến tổng global chưa reset giúp phép kiểm tra này rõ hơn, nhưng vẫn phải xác nhận dữ liệu nhánh được trả lại đúng.

### 10.3. Đối chiếu bằng cách liệt kê hoán vị cột

Với n nhỏ, có thể sinh mọi hoán vị cột. Mỗi hoán vị đã có một hậu mỗi hàng và mỗi cột; kiểm tra mọi cặp hàng xem có thỏa:

```text
|r1−r2| = |column[r1]−column[r2]|
```

hay không. Nếu có thì hai hậu cùng đường chéo và loại cấu hình; nếu không thì tính một cách.

Bản đối chứng O(n²n!) chậm nhưng dùng kiểm tra cặp trực tiếp thay vì cờ đường chéo và hoàn tác, tạo một căn cứ khác cho dữ liệu nhỏ.

Khi hai bên lệch, liệt kê các cấu hình hoàn chỉnh hoặc truy vết nhánh đầu tiên thiếu. Không kết luận bên quay lui đúng chỉ vì dùng mô hình quen thuộc; bộ đối chứng và hợp đồng đối xứng cũng cần được xác nhận.

## 11. Những lỗi trạng thái thường gặp

| Lỗi | Cơ chế | Cách kiểm tra hoặc sửa có căn cứ |
|---|---|---|
| Quên bỏ used | Nhánh sau bị chặn bởi lựa chọn đã kết thúc | Đối chiếu cặp thao tác đặt và xóa theo cùng chỉ số |
| Quên pop đường đi | Đường hiện tại chứa phần tử nhánh trước | Kiểm tra kích thước và nội dung trước/sau mỗi nhánh |
| Xóa cờ thuộc lựa chọn trước | Mất thông tin xung đột đang có hiệu lực | Chứng minh cờ cũ false hoặc lưu, phục hồi giá trị cũ |
| Hoàn tác biến truyền giá trị | Làm sai trạng thái của cha vốn chưa bị đổi | Phân biệt bản riêng và dữ liệu tham chiếu |
| Reset đáp án ở mỗi mức | Mất đóng góp của nhánh khác | Tách tổng hợp khỏi trạng thái đường đi |
| Dừng sớm trước hoàn tác | Hàm trả về với cờ hoặc đường còn thay đổi | Xem mọi đường return sau khi áp dụng lựa chọn |
| Lưu tham chiếu đường đi | Lời giải đã lưu đổi theo các nhánh sau | Sao chép khi cần ảnh chụp độc lập |
| Sao chép toàn trạng thái mỗi nút không tính chi phí | Thời gian và bộ nhớ tăng ngoài dự kiến | Phân tích số nút nhân kích thước sao chép |

Cũng cần kiểm tra các lỗi không thuần hoàn tác: chỉ số đường chéo ngoài mảng, thiếu điều kiện kết thúc, kiểu đếm không đủ hoặc số liệu của bộ trước. Tên “lỗi quay lui” chưa xác định một cơ chế duy nhất.

Với bài duyệt đường, một mảng visited có thể có nghĩa “đã nằm trong đường hiện tại” hoặc “đã xử lý toàn cục”. Hai ý nghĩa cần quy tắc xóa khác nhau. Đừng sao chép việc hoàn tác visited của bài liệt kê đường sang mọi thuật toán duyệt đồ thị.

Memoization cũng cần trạng thái đầy đủ và ý nghĩa độc lập với lịch sử gọi. Chỉ cache theo row trong N quân hậu không đủ, vì cùng row với các cột và đường chéo khác nhau có số hoàn thiện khác nhau.

## 12. Bài tập tự đối chiếu

1. Vì sao tham số sum truyền theo giá trị không cần trừ lại sau lời gọi con dùng sum+value?
2. Trong N quân hậu, row đã biểu diễn thông tin gì để không cần mảng đánh dấu hàng?
3. Hai mảng đường chéo cần bao nhiêu ô và vì sao phải dịch r−c thêm n−1?
4. Khi một nhánh con không có lựa chọn, ai chịu trách nhiệm bỏ quân mà cha đã đặt trước khi gọi?
5. Vì sao biến ways không được hoàn tác như usedColumn?
6. Nếu dừng ngay khi tìm một nghiệm, cần đặt thao tác khôi phục ở đâu để giữ hợp đồng?
7. Lưu một tham chiếu tới placement tại lá có tạo một bản cấu hình độc lập không?
8. Số lời giải đúng trên n=1 có đủ xác nhận mọi thao tác hoàn tác chưa?
9. Vì sao cache chỉ theo row không đủ trong bài hậu?

### Gợi ý đối chiếu

1. Lời gọi nhận giá trị riêng; sum của cha không bị thay đổi. Một phép trừ ở cha có thể làm nó sai.
2. Các hàng trước đã có một quân và hàng hiện tại chưa có; hàm chỉ thêm đúng một quân rồi tăng row.
3. Mỗi mảng có 2n−1 ô. Phép dịch đưa miền r−c từ âm và dương về chỉ số 0..2n−2.
4. Chính mức cha sở hữu lựa chọn ấy. Hàm con chỉ hoàn tác những thay đổi do các lựa chọn bên trong nó tạo ra.
5. Ways tổng hợp các cấu hình đã tìm, không mô tả riêng nhánh hiện tại. Bỏ nó sẽ mất kết quả của các nhánh đã duyệt.
6. Áp dụng, gọi con, lưu kết quả bool, khôi phục rồi mới trả thành công, nếu hợp đồng yêu cầu trạng thái không đổi khi ra.
7. Không. Dữ liệu gốc tiếp tục thay đổi hoặc được khôi phục. Cần một bản sao hoặc một thiết kế sở hữu khác có căn cứ.
8. Không. Ca ấy hầu như không kiểm tra tác động từ nhánh trước sang nhánh sau; cần ca nhiều nhánh và hậu điều kiện trạng thái.
9. Số cách hoàn thiện còn phụ thuộc các cột và đường chéo đã chiếm, không chỉ số hàng đã đặt.

Thiết kế trạng thái bằng ý nghĩa trước, rồi xác định dữ liệu nào được chia sẻ và ai sở hữu mỗi thay đổi. Khi hợp đồng vào-ra rõ, thao tác chọn và khôi phục có thể được đối chiếu từng cặp, các nhánh hoạt động độc lập và kết quả tổng hợp được giữ đúng trong toàn bộ cây tìm kiếm.