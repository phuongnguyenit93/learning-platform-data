# Cân bằng độ phức tạp, hằng số ẩn và độ an toàn cài đặt

Trong lập trình thi đấu, thuật toán có độ phức tạp thấp hơn không tự động tạo ra lời giải tốt hơn ở mọi giới hạn dữ liệu. Một cách làm có nhiều đối tượng cấp phát, truy cập bộ nhớ rời rạc hoặc thao tác đắt có thể chậm hơn cách làm đơn giản trên dữ liệu nhỏ. Ngược lại, vài tối ưu ở câu lệnh hiếm khi cứu được một thuật toán có tốc độ tăng trưởng không phù hợp với dữ liệu lớn.

Quyết định cần đạt là: **lời giải đúng, chạy đủ nhanh, dùng đủ ít bộ nhớ và có thể cài đặt đáng tin cậy trong thời gian còn lại**. Độ phức tạp là công cụ để loại bỏ hướng không khả thi; phân tích hằng số và đo đạc giúp chọn giữa các hướng còn lại; độ an toàn cài đặt giúp kết quả dự kiến trở thành một chương trình thực sự được chấp nhận.

## 1. Ba lớp của một quyết định kỹ thuật

Có thể đánh giá một phương án qua ba lớp:

| Lớp đánh giá | Câu hỏi chính | Bằng chứng cần có |
| --- | --- | --- |
| Tính đúng và điều kiện áp dụng | Thuật toán có giải đúng mọi đầu vào hợp lệ không? | Lập luận, bất biến, điều kiện được đề bảo đảm |
| Khả năng đáp ứng tài nguyên | Thời gian và bộ nhớ tăng ra sao, có phù hợp ràng buộc không? | Phân tích tổng công việc và bộ nhớ lớn nhất |
| Mức tin cậy của cài đặt | Có thể viết, kiểm tra và sửa lỗi phương án này kịp không? | Mã đã hiểu, ca kiểm thử, kinh nghiệm với kỹ thuật và thời gian còn lại |

Không thể dùng lớp sau để bù cho lớp trước. Một chương trình rất nhanh nhưng bỏ sót trường hợp không phải lời giải đúng. Một mã ngắn không có nghĩa an toàn nếu nó che giấu quy ước chỉ số hoặc phụ thuộc vào hành vi không được bảo đảm.

Tương tự, một thuật toán có chứng minh đúng nhưng cần mảng hàng nghìn tỉ ô không phải lựa chọn khả thi. Hãy đánh giá đủ cả ba lớp thay vì chỉ xếp các phương án theo ký hiệu Big-O.

## 2. Độ phức tạp cho biết xu hướng, không cho biết số giây

Giả sử hai phương án có lượng công việc được mô tả gần đúng bởi:

```text
A(n) = c1 × n²
B(n) = c2 × n × log2(n)
```

Với `n` đủ lớn và các hệ số cố định dương, phương án B có tốc độ tăng chậm hơn. Nhưng khi `n` nhỏ, giá trị của `c1`, `c2` và các chi phí khởi động có thể làm A nhanh hơn.

Không được bỏ hằng số khỏi phân tích tiệm cận rồi kết luận chúng không ảnh hưởng thực thi. Việc bỏ hằng số giúp so bậc tăng trưởng, không xóa chi phí thật của phép toán.

### Một mô hình minh họa

Giả sử chỉ để so sánh toán học, không phải đo trên máy:

```text
A(n) = n² đơn vị
B(n) = 50 × n × log2(n) đơn vị
```

| `n` | Mô hình A | Mô hình B |
| --- | --- | --- |
| 32 | 1024 | 8000 |
| 1024 | 1048576 | 512000 |

Ở mức nhỏ, A có ít đơn vị hơn; ở mức lớn hơn, B có lợi thế. Những con số này không phải thời gian chạy của một cấu trúc dữ liệu cụ thể. Chúng chỉ minh họa vì sao cần xét cả quy mô lẫn chi phí mỗi bước.

Trong bài thật, hệ số không nhất thiết ổn định hoàn toàn theo `n`: dữ liệu có thể không còn vừa bộ nhớ đệm, cấu trúc có thể phải cấp phát thêm hoặc thao tác số học có thể dùng số dài hơn. Vì vậy, đo đạc vẫn có vai trò sau khi đã phân tích.

## 3. Dùng độ phức tạp để loại bỏ hướng trước

Trước khi tối ưu chi tiết, hãy ước lượng số thao tác hoặc số trạng thái ở cận dữ liệu.

Ví dụ, với `n = 200000`:

```text
Số cặp chỉ số i < j = n(n − 1)/2 = 19999900000
```

Một lời giải duyệt tất cả các cặp phải thực hiện gần hai mươi tỉ lượt phần thân, chưa tính đọc dữ liệu và các thao tác khác. Thay cách in, bỏ vài phép gán hoặc đổi tên biến không làm mất số cặp đó. Cần tìm cách giảm lượng công việc, chẳng hạn bằng sắp xếp, đếm tần suất, tìm kiếm hoặc một tính chất khác tùy bài.

Ngược lại, với `n ≤ 500`, số cặp chỉ là `124750`. Một cách bậc hai đơn giản có thể đáng cân nhắc nếu mỗi bước nhẹ và số bộ dữ liệu không quá lớn. Bạn vẫn phải tính tổng qua mọi bộ và xem giới hạn thực tế.

Quy trình phù hợp là:

1. Loại phương án sai điều kiện áp dụng.
2. Loại phương án có số trạng thái, thời gian hoặc bộ nhớ rõ ràng quá lớn.
3. So sánh các phương án còn lại theo chi phí triển khai và mức tin cậy.
4. Đo khi hai hướng đều có khả năng phù hợp hoặc một hướng còn sát giới hạn.

## 4. Hằng số ẩn thường đến từ đâu?

### 4.1. Loại thao tác trong mỗi bước

Một phép cộng số nguyên, một phép so sánh chuỗi dài và một thao tác cấp phát bộ nhớ không phải các công việc có cùng chi phí.

Nếu mỗi trong `q` truy vấn tìm kiếm nhị phân trên `n` chuỗi, số lần so sánh có thể là `O(q log n)`. Nhưng nếu các chuỗi có tiền tố chung dài, việc so sánh phải đọc nhiều ký tự. Cần tính thêm độ dài liên quan khi phân tích trường hợp xấu.

Tương tự, phép toán trên số nguyên có độ lớn tùy ý không luôn có chi phí hằng số. Một công thức ngắn xử lý số có hàng triệu chữ số có thể tốn hơn nhiều vòng lặp trên số nguyên cố định.

### 4.2. Truy cập bộ nhớ

Dữ liệu nằm liên tiếp trong mảng thường thuận lợi cho việc duyệt tuần tự. Các nút cấp phát rời rạc có thể cần theo nhiều con trỏ và truy cập các vùng khác nhau.

Điều này giúp giải thích vì sao hai cấu trúc có cùng một cận thời gian không nhất thiết chạy giống nhau. Tuy nhiên, không thể suy ra một cấu trúc luôn nhanh hơn chỉ từ vị trí bộ nhớ; số thao tác, kích thước khóa và cách triển khai cũng quan trọng.

### 4.3. Cấp phát, sao chép và đối tượng trung gian

Các thao tác dễ bị bỏ sót gồm:

- Sao chép cả dãy khi truyền tham số hoặc tạo đoạn con.
- Tạo nhiều chuỗi nhỏ trong vòng lặp.
- Cấp phát một nút cho mỗi thao tác thay vì dùng vùng lưu đã có.
- Xóa và dựng lại cấu trúc lớn dù chỉ một phần nhỏ thay đổi.
- Đóng hộp các giá trị nguyên thủy thành đối tượng trong một số ngôn ngữ.

Một lời giải ghi `O(n log n)` có thể vẫn chịu chi phí lớn nếu mỗi nút đệ quy giữ bản sao dữ liệu không cần thiết. Đôi khi việc sao chép còn làm thay đổi cả bậc tăng trưởng, chứ không chỉ hằng số.

### 4.4. Đọc và xuất dữ liệu

Với dữ liệu lớn và thuật toán chính đã gần tuyến tính, cách đọc và ghi có thể ảnh hưởng rõ rệt. Đọc từng đơn vị quá nhỏ, tạo quá nhiều đối tượng hoặc buộc đẩy bộ đệm sau từng dòng đều có thể tốn thời gian.

Tuy vậy, không nên quy mọi TLE cho vào/ra. Nếu chương trình duyệt hàng tỉ cặp, thay bộ đọc thường chưa giải quyết đúng điểm nghẽn. Hãy tách thời gian đọc, xử lý và xuất khi đo nếu cần xác định nguyên nhân.

## 5. So sánh tổng chi phí theo số truy vấn

Một lựa chọn thường gặp là có nên tiền xử lý hay không.

Giả sử có dãy `n` phần tử và `q` truy vấn kiểm tra một giá trị có xuất hiện trong dãy:

| Phương án | Tiền xử lý | Mỗi truy vấn | Tổng thời gian | Dữ liệu cần lưu |
| --- | --- | --- | --- | --- |
| Quét dãy cho từng truy vấn | Không đáng kể ngoài đọc dữ liệu | `O(n)` | `O(nq + n + q)` | Dãy gốc |
| Sắp xếp rồi tìm nhị phân | `O(n log n)` | `O(log n)` | `O(n log n + q log n)` cộng chi phí đọc | Dãy đã sắp xếp hoặc bản sao |
| Lập cấu trúc tra cứu theo giá trị | Phụ thuộc cấu trúc | Phụ thuộc cấu trúc | Theo tổng thao tác | Có thể cần thêm bộ nhớ |

Nếu chỉ có một truy vấn và không cần giữ thứ tự để làm việc khác, một lần quét tuyến tính có thể đơn giản hơn việc sắp xếp. Nếu có rất nhiều truy vấn, trả chi phí tiền xử lý một lần có thể giảm tổng công việc đáng kể.

Không được chỉ so sánh `O(n)` với `O(log n)` của một truy vấn rồi bỏ qua chi phí xây cấu trúc. Cũng không được chỉ nhìn tiền xử lý đắt hơn rồi bỏ qua số lần nó được tái sử dụng.

Nếu sắp xếp tại chỗ, phải xác nhận không cần thứ tự ban đầu nữa. Nếu cần giữ thứ tự, bản sao có thêm chi phí `O(n)` thời gian và bộ nhớ. Mọi lựa chọn đều cần được gắn với yêu cầu cụ thể của bài.

## 6. Cận kỳ vọng, khấu hao và trường hợp xấu

### 6.1. Bảng băm và cấu trúc có thứ tự

Bảng băm thường có thời gian tra cứu, thêm hoặc xóa trung bình hay kỳ vọng gần hằng số dưới các giả định phù hợp. Nhưng bảo đảm trường hợp xấu có thể khác, và hiệu năng còn chịu ảnh hưởng của va chạm, hệ số tải, hàm băm và kiểu khóa.

Một cây tìm kiếm cân bằng thường cung cấp cận `O(log n)` cho các thao tác tương ứng trong trường hợp xấu, cùng những thao tác theo thứ tự mà bảng băm không cung cấp trực tiếp.

Nếu chỉ cần đếm tần suất trên một tập giá trị đã biết, sắp xếp hoặc nén tọa độ rồi dùng mảng có thể là một lựa chọn khác. Thay vì hỏi “cấu trúc nào nhanh nhất”, hãy hỏi:

- Cần tra cứu bằng nhau hay còn cần phần tử nhỏ nhất, tiền nhiệm hoặc truy vấn theo khoảng?
- Khóa là số nguyên hay đối tượng dài?
- Dữ liệu có được biết trước không?
- Cần loại bảo đảm nào ở trường hợp xấu?
- Mức bộ nhớ nào chấp nhận được?

Không nên nói bảng băm luôn có `O(1)` mà bỏ điều kiện, cũng không nên loại nó khỏi mọi bài chỉ vì có trường hợp xấu.

### 6.2. Mảng động và chi phí khấu hao

Thêm cuối mảng động có thể được bảo đảm `O(1)` khấu hao theo cơ chế tăng dung lượng phù hợp. Một lần riêng lẻ vẫn có thể phải cấp phát và sao chép nhiều phần tử.

Nếu biết trước số lượng phần tử sẽ lưu, một số cấu trúc cho phép dự trữ dung lượng để giảm số lần cấp phát. Chỉ nên dự trữ theo một cận bộ nhớ hợp lý; yêu cầu dung lượng quá lớn có thể làm chương trình hết bộ nhớ.

Khấu hao phân tích tổng chi phí của một chuỗi thao tác. Nó khác với việc kỳ vọng dựa vào dữ liệu ngẫu nhiên. Phân biệt hai khái niệm giúp bạn hiểu đúng loại bảo đảm đang dựa vào.

## 7. Bộ nhớ, hằng số và khả năng cài đặt liên quan với nhau

Một cách làm nhanh hơn có thể đổi lấy nhiều bộ nhớ hơn: bảng tiền xử lý, lưu đáp án cho nhiều trạng thái, giữ bản sao đã sắp xếp hoặc bộ đệm đầu ra lớn.

Trước khi chọn, hãy tính dung lượng theo số phần tử và cách biểu diễn thực tế:

```text
Số ô × dung lượng mỗi ô + cấu trúc phụ + vùng tạm + ngăn xếp
```

Một triệu số nguyên 64 bit cần khoảng 8 triệu byte cho vùng phần tử. Nếu thay mỗi số bằng một đối tượng hoặc một nút có nhiều trường, tổng có thể lớn hơn đáng kể. Dung lượng tệp mã nguồn không phản ánh bộ nhớ của chương trình lúc chạy.

### Ví dụ: bảng DP hai chiều và một chiều

Một bài chọn tập con dùng trạng thái theo `n` phần tử và tổng `W` có thể dùng bảng hai chiều `dp[i][s]`, hoặc chỉ giữ một mảng theo tổng khi có thể cập nhật đúng thứ tự.

| Phương án | Ưu điểm | Điều cần kiểm tra |
| --- | --- | --- |
| Bảng hai chiều | Ý nghĩa trạng thái và truy vết có thể rõ hơn | Bộ nhớ `O(nW)` có đủ không? |
| Hai hàng | Giảm bộ nhớ xuống `O(W)` và giữ tách biệt bước cũ, mới | Có đặt lại hàng mới và dùng đúng hàng không? |
| Một hàng | Ít vùng lưu và có thể truy cập gọn hơn | Chiều cập nhật có vô tình dùng một phần tử nhiều lần không? |

Không nên nén bộ nhớ chỉ để mã trông tinh gọn khi bảng đầy đủ đã nhỏ và dễ kiểm chứng hơn. Ngược lại, nếu bảng đầy đủ vượt giới hạn, việc thay đổi biểu diễn là yêu cầu thiết yếu, không còn là tối ưu tùy chọn.

Nếu cần in phương án, việc chỉ giữ giá trị tối ưu có thể không đủ để truy vết. Khi đó, hãy tính cả dữ liệu phục hồi đáp án hoặc thiết kế một cách phục hồi khác có chứng minh rõ.

## 8. Đệ quy và lặp: ưu tiên theo độ sâu và mức rõ ràng

Đệ quy có thể diễn đạt tự nhiên quan hệ cây con hoặc chia để trị. Dùng vòng lặp và ngăn xếp tường minh có thể kiểm soát vùng nhớ và tránh phụ thuộc vào giới hạn ngăn xếp lời gọi ở những trường hợp rất sâu.

Nhưng chuyển sang dạng lặp không tự động an toàn. Bạn có thể phải quản lý trạng thái vào, ra của mỗi đỉnh hoặc thứ tự hậu tố mà đệ quy trước đó giữ hộ.

Ví dụ, tính kích thước cây con cần xử lý con trước cha. Nếu đổi DFS đệ quy sang một vòng lặp chỉ xử lý đỉnh khi vừa lấy khỏi ngăn xếp, bạn phải bảo đảm thứ tự cập nhật vẫn đúng. Có thể lưu thứ tự duyệt rồi xử lý ngược, hoặc dùng trạng thái cho mỗi lần vào và ra.

Cần đánh giá:

- Độ sâu xấu nhất của dữ liệu là bao nhiêu?
- Mỗi khung lời gọi giữ bao nhiêu dữ liệu?
- Dạng lặp có thêm nhiều trạng thái khó kiểm tra không?
- Bạn đã có một cách cài đã hiểu và kiểm thử chưa?

Tăng giới hạn đệ quy trong một môi trường không bảo đảm đủ tài nguyên ngăn xếp và không sửa được điều kiện dừng sai. Bảo đảm đầu vào là cây cũng không có nghĩa cây luôn cân đối; cây dạng đường đi có thể sâu tuyến tính theo số đỉnh.

## 9. Độ an toàn cài đặt có thể được đánh giá cụ thể

“Cách này an toàn hơn” cần có lý do. Một số đặc điểm làm phương án dễ kiểm tra hơn gồm:

- Ít quy ước chỉ số và các quy ước được dùng nhất quán.
- Ý nghĩa của mỗi trạng thái có thể giải thích ngắn gọn.
- Ít dữ liệu dùng chung cần đặt lại giữa nhiều test.
- Không phụ thuộc thứ tự duyệt không được ngôn ngữ bảo đảm.
- Tính toán bằng kiểu đủ rộng và có cận rõ cho giá trị trung gian.
- Dùng cấu trúc chuẩn phù hợp thay vì tự viết một cấu trúc phức tạp chưa hiểu.
- Có thể đối chiếu với lời giải chậm trên dữ liệu nhỏ.

Độ dài mã không phải thước đo duy nhất. Một biểu thức rút gọn khó đọc có thể dễ sai hơn vài câu lệnh minh bạch. Một hàm phụ nhỏ với điều kiện đầu vào rõ có thể giảm nhầm lẫn, dù làm số dòng tăng lên.

Khi thi có đồng hồ, thời gian cần để hoàn thành, kiểm tra và sửa lỗi cũng là tài nguyên. Một thuật toán tinh vi mà bạn chưa biết cách chứng minh hoặc cài đặt có thể chưa phải lựa chọn tốt nhất trong thời gian còn lại, nếu đã có một phương án đơn giản đủ đáp ứng toàn bộ ràng buộc.

## 10. Ví dụ quyết định: tổng đoạn tĩnh

### 10.1. Đề bài minh họa

Cho dãy `n` số nguyên, sau đó có `q` truy vấn. Mỗi truy vấn cho `l`, `r` và yêu cầu tổng các phần tử từ `l` đến `r`, tính cả hai đầu. Dãy không thay đổi giữa các truy vấn.

Giả sử:

```text
1 ≤ n, q ≤ 200000
|a[i]| ≤ 10^9
0 ≤ l ≤ r < n
```

### 10.2. So sánh các hướng

| Hướng | Thời gian | Bộ nhớ phụ điển hình | Nhận xét |
| --- | --- | --- | --- |
| Cộng trực tiếp từng đoạn | `O(nq)` trường hợp xấu | `O(1)` ngoài dãy | Đơn giản nhưng số truy vấn dài làm công việc rất lớn |
| Tổng tiền tố | `O(n + q)` | `O(n)` nếu lưu bảng | Khai thác việc dãy không đổi |
| Cây đoạn | Thường `O(n + q log n)` với cách xây tuyến tính | `O(n)` với hệ số theo cách cài | Hỗ trợ thêm khả năng mà bài tĩnh này chưa cần |

Cây đoạn có độ phức tạp tốt hơn cộng trực tiếp, nhưng tổng tiền tố còn phù hợp hơn với cấu trúc bài tĩnh. Nó có ít thao tác hơn cho mỗi truy vấn và một công thức dễ kiểm chứng.

Đây là một quyết định dựa trên yêu cầu, không phải kết luận rằng cây đoạn kém hơn trong mọi bài. Nếu có cập nhật dãy, tổng tiền tố tĩnh không còn đủ để giữ chi phí như trên.

### 10.3. Quy ước giúp giảm lỗi

Đặt:

```text
prefix[0] = 0
prefix[k] = tổng k phần tử đầu tiên của dãy
```

Khi truy vấn đoạn đóng `[l, r]`, đáp án là:

```text
prefix[r + 1] − prefix[l]
```

Cách thêm một ô đầu bằng `0` tránh phải viết nhánh riêng cho `l = 0`. Nó đổi thêm một lượng bộ nhớ hằng số để công thức thống nhất hơn.

### 10.4. Cài đặt C++17

```cpp
#include <cstdint>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, q;
    if (!(std::cin >> n >> q)) {
        return 0;
    }

    std::vector<std::int64_t> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        std::int64_t value;
        std::cin >> value;
        prefix[i + 1] = prefix[i] + value;
    }

    for (int i = 0; i < q; ++i) {
        int left, right;
        std::cin >> left >> right;
        std::cout << prefix[right + 1] - prefix[left] << '\n';
    }

    return 0;
}
```

Định dạng đầu vào là `n q`, tiếp theo là `n` giá trị và `q` cặp chỉ số. Chương trình không cần giữ thêm một bản dãy gốc nếu chỉ dùng các tổng tiền tố cho yêu cầu này.

Mỗi tổng tiền tố có trị tuyệt đối không vượt `2 × 10^14`. Cận thô cho hiệu hai tổng tiền tố cũng nằm trong phạm vi số nguyên 64 bit có dấu, nên kiểu đã chọn đủ cho biểu thức. Không nên chỉ dùng kiểu 32 bit vì mỗi `a[i]` riêng lẻ vừa kiểu đó.

Với `n = 200000`, vùng phần tử của `200001` số 64 bit cần `1600008` byte, chưa tính đối tượng `vector`, bộ đệm và môi trường chạy. Tổng bộ nhớ chương trình vẫn cần đánh giá theo cách triển khai thực tế, nhưng phần dữ liệu chính có cận rất rõ.

### 10.5. Kiểm thử gắn với rủi ro

- Đoạn một phần tử: kiểm tra hai chỉ số biên có đúng không.
- Đoạn bắt đầu tại `0`: kiểm tra ô đầu của bảng tiền tố.
- Đoạn kết thúc tại `n - 1`: kiểm tra kích thước `n + 1`.
- Dãy chứa số âm: kiểm tra không dùng một giả định chỉ đúng cho số không âm.
- Tổng có trị tuyệt đối vượt số nguyên 32 bit: kiểm tra kiểu số.
- Nhiều truy vấn dài: so hiệu năng với cách cộng trực tiếp trên dữ liệu lớn.

Một cấu trúc đơn giản, một quy ước thống nhất và một kiểu số đủ rộng cùng tạo ra độ an toàn. Chúng không phải những việc tách rời khỏi tối ưu hiệu năng.

## 11. Đo hiệu năng để trả lời một câu hỏi cụ thể

Đo đạc hữu ích khi bạn cần phân biệt các phương án đều có khả năng đáp ứng, hoặc cần biết chương trình đang tốn thời gian ở đâu.

Trước khi đo, hãy nêu câu hỏi. Ví dụ:

- Bảng băm hay sắp xếp rồi quét phù hợp hơn trên loại khóa và quy mô này?
- Việc sao chép mảng có chiếm phần đáng kể của thời gian không?
- Tối ưu bộ đọc có thay đổi kết quả khi phần xử lý đã tuyến tính không?
- Bản một chiều có thực sự giảm đủ bộ nhớ so với bản hai hàng không?

Một phép đo có ý nghĩa nên:

1. Dùng cùng đầu vào và cùng môi trường cho các bản được so sánh.
2. Ghi rõ phiên bản, cấu hình biên dịch hoặc môi trường chạy liên quan.
3. Kiểm tra kết quả đúng trước khi so thời gian.
4. Có dữ liệu lớn và cấu trúc gây nhiều công việc theo phân tích.
5. Lặp lại hợp lý để nhận ra dao động, nhưng không kéo dài việc đo khi câu hỏi đã được trả lời.
6. Đo đúng phạm vi: toàn chương trình hay riêng một giai đoạn.

Nếu dùng công cụ phát hiện lỗi bộ nhớ hoặc hành vi không xác định, bản kiểm tra có thể chậm và dùng nhiều bộ nhớ hơn. Số đo của bản đó không đại diện trực tiếp cho bản chạy hiệu năng thông thường.

Máy cục bộ cũng không tái tạo chính xác máy chấm. Một bản chỉ vừa sát giới hạn trên máy của bạn cần được xem xét thêm; khoảng dự phòng hợp lý có ích, nhưng không có một tỉ lệ dự phòng cố định phù hợp cho mọi hệ thống.

## 12. Thứ tự cải thiện khi bị TLE hoặc MLE

Khi TLE, thử kiểm tra theo thứ tự:

1. Có vòng lặp không dừng hoặc số lần xử lý lớn hơn dự kiến không?
2. Độ phức tạp có thực sự phù hợp cận từng test và tổng dữ liệu không?
3. Có thao tác tuyến tính ẩn trong mỗi truy vấn, sao chép lớn hoặc khởi tạo miền lớn mỗi test không?
4. Có thể dùng cấu trúc hoặc cách biểu diễn phù hợp hơn không?
5. Sau đó, những chi phí như đọc/ghi, cấp phát và thao tác lặp thừa có còn đáng kể không?

Khi MLE, xem các vùng lớn trước: bảng trạng thái, danh sách cạnh, bản sao, đối tượng trung gian, ngăn xếp đệ quy và đầu ra tích lũy. Giảm vài biến hằng số thường không tác động đáng kể nếu vấn đề là một bảng có hàng trăm triệu ô.

Mỗi thay đổi cần một giả thuyết và một cách kiểm tra. Nếu bạn bỏ một mảng để tiết kiệm bộ nhớ, phải kiểm tra rằng dữ liệu cần cho truy vết hoặc bước sau vẫn còn. Nếu thay cấu trúc tra cứu, phải giữ đúng ý nghĩa xử lý giá trị trùng và thứ tự.

Không tắt các kiểm tra cần thiết cho tính đúng chỉ để chương trình chạy nhanh hơn. Có thể bỏ việc xác minh lại một bảo đảm đầu vào mà hệ thống đã cam kết, nhưng không được bỏ điều kiện tạo đáp án hoặc bước duy trì bất biến của thuật toán.

## 13. Quyết định trong thời gian thi còn ít

Giả sử bạn có một bản đã được kiểm tra và một ý tưởng mới hứa hẹn nhanh hơn. Trước khi thay toàn bộ, hãy xem:

- Bản hiện tại có thật sự không đủ tài nguyên hay chỉ chưa đo?
- Bản mới có giải đúng cùng một miền dữ liệu không?
- Thay đổi có thể được tách thành một bước nhỏ và đối chiếu không?
- Cần bao lâu để kiểm tra các trường hợp biên sau thay đổi?
- Luật kỳ thi giữ lần nộp tốt nhất hay chỉ tính lần cuối?

Nếu bản hiện tại đã đủ đáp ứng toàn bộ ràng buộc và được kiểm chứng tốt, tối ưu thêm có thể có lợi ít hơn việc dành thời gian cho bài khác. Nếu bản hiện tại rõ ràng bậc hai ở cận rất lớn, giữ nguyên vì “an toàn” cũng không tạo được một lời giải toàn bộ khả thi.

Độ an toàn nên được hiểu là khả năng hoàn thành một lời giải đúng và đủ tài nguyên, chứ không phải tránh mọi thay đổi. Khi cần đổi thuật toán, giữ lại bản cũ để làm đối chứng trên dữ liệu nhỏ và lưu riêng ca lỗi đã có.

## 14. Một bảng quyết định trước khi chốt lời giải

Với mỗi phương án còn cân nhắc, bạn có thể ghi:

| Mục | Nội dung cần có |
| --- | --- |
| Điều kiện đúng | Tính chất nào từ đề và lập luận nào đang được dùng? |
| Thời gian | Cận theo mọi tham số, gồm tổng nhiều test |
| Bộ nhớ | Dữ liệu lớn nhất cùng tồn tại và kích thước thực ước lượng |
| Chi phí đáng chú ý | Cấp phát, sao chép, so sánh khóa dài, đọc/ghi |
| Rủi ro cài đặt | Chỉ số, thứ tự cập nhật, tràn số, độ sâu và trạng thái dùng chung |
| Cách kiểm tra | Ca biên, đối chiếu và dữ liệu hiệu năng phù hợp |
| Chi phí hoàn thành | Còn thiếu phần ý tưởng, mã hoặc kiểm thử nào? |

Bảng này có thể chỉ là vài dòng ghi chú. Mục tiêu là làm rõ lý do lựa chọn, không tạo thêm giấy tờ cho mọi bài nhỏ.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Cận tốt hơn có luôn nhanh hơn?** Một cách `O(n²)` có phần thân rất nhẹ, một cách `O(n log n)` cần nhiều thao tác phức tạp. Có thể khẳng định cách thứ hai luôn nhanh hơn với mọi `n` không? Cần những bằng chứng gì để chọn ở một ràng buộc cụ thể?

**Bài 2 — Tổng chi phí.** Dãy có `n = 100000` phần tử và chỉ một truy vấn kiểm tra có giá trị `x` hay không. Bạn có cần sắp xếp chỉ để dùng tìm kiếm nhị phân không? Nếu có thêm một trăm nghìn truy vấn, cách cân nhắc thay đổi ra sao?

**Bài 3 — Bộ nhớ và tính đúng.** Bạn nén DP tập con từ hai hàng xuống một hàng để tiết kiệm bộ nhớ. Vì sao phải xem lại chiều duyệt tổng? Nếu phiên bản hai hàng đã nhỏ hơn nhiều so với giới hạn và dễ kiểm tra hơn, có bắt buộc nén tiếp không?

**Bài 4 — Rủi ro số nguyên.** Mỗi phần tử riêng lẻ nằm trong kiểu số nguyên có dấu 32 bit. Có đủ để dùng kiểu đó cho tổng tiền tố không? Với `n ≤ 200000` và `|a[i]| ≤ 10^9`, cần tính cận nào?

**Bài 5 — Cận kỳ vọng.** Một lời giải dùng bảng băm và ghi “mỗi truy vấn luôn `O(1)`”. Phát biểu còn thiếu điều kiện gì? Nếu cần truy vấn giá trị nhỏ nhất lớn hơn `x`, bảng băm có tự cung cấp thao tác đó như một cấu trúc có thứ tự không?

**Bài 6 — Đo lường.** Hai bản lời giải được đo trên hai bộ dữ liệu khác nhau, một bản bật công cụ kiểm tra lỗi bộ nhớ còn bản kia không bật. Có thể dùng kết quả để kết luận bản nào có hằng số tốt hơn không? Cần sửa cách đo thế nào?

**Bài 7 — Cấu trúc đủ dùng.** Bài tổng đoạn ở mục 10 không có cập nhật. Vì sao tổng tiền tố là lựa chọn phù hợp hơn việc tự viết một cây đoạn phức tạp? Nếu bổ sung cập nhật phần tử giữa các truy vấn, điều gì trong phân tích cũ không còn giữ nguyên?

### Gợi ý tự đối chiếu

1. Không. Bậc tăng trưởng tốt hơn cho lợi thế khi dữ liệu đủ lớn, nhưng hằng số và chi phí khởi động có thể ảnh hưởng ở cỡ nhỏ. Cần chứng minh đúng, phân tích số công việc ở cận dữ liệu, đánh giá bộ nhớ và đo có kiểm soát khi cần.
2. Với một truy vấn, quét một lần là `O(n)` và không phải trả chi phí sắp xếp. Với nhiều truy vấn, tiền xử lý có thể giảm tổng từ `O(nq)` xuống một cận phù hợp hơn; phải so toàn bộ chi phí chứ không chỉ một truy vấn.
3. Một hàng có thể đọc trạng thái vừa cập nhật bởi cùng phần tử, làm phần tử được dùng lặp nếu duyệt sai chiều. Không bắt buộc nén khi phương án hiện tại đã đáp ứng và việc nén chưa đem lại lợi ích cần thiết.
4. Không đủ. Tổng có thể đạt trị tuyệt đối `2 × 10^14`, nên cần kiểu đủ rộng cho tổng và các biểu thức trung gian. Cận của từng phần tử không tự chặn tổng trong cùng kiểu.
5. Cần phân biệt trung bình, kỳ vọng và trường hợp xấu cùng các giả định về hàm băm, dữ liệu và cấu trúc. Bảng băm thông thường không duy trì thứ tự để tự cung cấp truy vấn kế nhiệm như cây có thứ tự.
6. Chưa có căn cứ so trực tiếp. Dùng cùng dữ liệu, cùng cấu hình tương ứng và môi trường nhất quán; kiểm tra đầu ra đúng, đo đúng phạm vi và tách bản tìm lỗi khỏi bản đánh giá hiệu năng.
7. Dữ liệu tĩnh cho phép mỗi tổng đoạn là hiệu hai tổng tiền tố, tạo tổng thời gian `O(n + q)` với công thức ngắn. Khi có cập nhật, một thay đổi có thể ảnh hưởng nhiều tổng tiền tố, nên không còn giữ nguyên chi phí cập nhật và truy vấn như bài tĩnh.

Chọn lời giải là một quyết định dựa trên các ràng buộc và bằng chứng. Hãy dùng độ phức tạp để hiểu quy mô, dùng phân tích thao tác và đo đạc để nhận biết chi phí thực, rồi chọn cách biểu diễn và cài đặt mà bạn có thể kiểm chứng. Một lời giải đáng tin cậy phải đồng thời giữ được tính đúng và đáp ứng tài nguyên của bài.