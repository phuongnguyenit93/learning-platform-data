# Không gian đầu vào, đầu ra và không gian phụ trợ

Khi đánh giá một thuật toán, ta không chỉ hỏi nó thực hiện bao nhiêu phép toán mà còn cần biết nó giữ bao nhiêu dữ liệu trong bộ nhớ khi chạy. Một thuật toán có thể dùng rất ít thời gian nhưng cần một mảng trung gian lớn; một thuật toán khác có thể xử lý chậm hơn nhưng chỉ cần vài biến và một vùng đệm nhỏ.

Để phân tích bộ nhớ rõ ràng, ta tách ba phần: **không gian đầu vào** là bộ nhớ dành cho dữ liệu được cung cấp; **không gian đầu ra** là bộ nhớ để tạo hoặc lưu kết quả; **không gian phụ trợ** là bộ nhớ bổ sung mà thuật toán sử dụng trong quá trình xử lý. Cách tách này giúp so sánh công bằng hơn và tránh nhầm lẫn giữa kích thước dữ liệu vốn có với bộ nhớ phát sinh do cách giải.

Trong học phần phân tích thuật toán, việc phân biệt các loại không gian kết hợp với phân tích thời gian, tính đúng đắn và mô hình chi phí. Ta cần nói rõ đang tính bộ nhớ cực đại nào, có tính dữ liệu đầu vào và kết quả hay không, đồng thời xem xét cách biểu diễn và cấp phát thực tế.

## 1. Không gian đầu vào

**Không gian đầu vào** là lượng bộ nhớ cần để biểu diễn dữ liệu mà thuật toán nhận. Nếu đầu vào là một mảng có `n` số nguyên và mỗi số dùng một từ máy cố định, kích thước đầu vào theo mô hình từ máy là `Θ(n)` từ. Nếu mỗi phần tử là số nguyên có độ dài tùy ý, cần tính tổng số bit của các phần tử thay vì mặc định mỗi phần tử chiếm một lượng cố định.

Một số ví dụ:

- Mảng gồm `n` số nguyên có độ rộng cố định: `Θ(n)` từ máy.
- Ma trận `r × c`: `Θ(rc)` phần tử.
- Đồ thị lưu bằng danh sách kề: `Θ(|V| + |E|)` mục lưu trữ, ngoài chi phí nhãn và con trỏ.
- Tập `n` chuỗi có tổng độ dài `L`: `Θ(L)` ký hiệu hoặc byte theo cách mã hóa đã chọn, cộng metadata của các chuỗi.
- Một số nguyên lớn có `b` bit: `Θ(b)` bit để lưu biểu diễn.

Trong phân tích thuật toán, dữ liệu đầu vào thường được xem là đã tồn tại trước khi thuật toán bắt đầu. Vì vậy, khi báo cáo **không gian phụ trợ**, ta thường không tính lại bộ nhớ dành cho đầu vào. Tuy nhiên, nếu chương trình sao chép đầu vào sang một cấu trúc mới, bản sao đó là bộ nhớ bổ sung và phải được tính.

Việc truyền đầu vào bằng tham chiếu hay bằng giá trị cũng có thể ảnh hưởng bộ nhớ. Truyền tham chiếu thường chỉ truyền một địa chỉ hoặc một handle, còn truyền bằng giá trị có thể tạo bản sao tùy ngôn ngữ và kiểu dữ liệu. Khi phân tích, cần mô tả cách cài đặt được giả định.

## 2. Không gian đầu ra

**Không gian đầu ra** là lượng bộ nhớ cần để biểu diễn kết quả mà bài toán yêu cầu. Kích thước đầu ra phụ thuộc đặc tả, không chỉ phụ thuộc cách thuật toán được cài đặt.

Ví dụ:

- Trả về một số nguyên hoặc một chỉ số: đầu ra thường có kích thước `O(1)` từ máy.
- Trả về bản sao đã sắp xếp của mảng `n` phần tử: đầu ra cần `Θ(n)` phần tử.
- Trả về ma trận tích của hai ma trận vuông `n × n`: đầu ra có `Θ(n²)` phần tử.
- Trả về tất cả cặp phần tử thỏa một điều kiện: số lượng kết quả có thể lên tới `Θ(n²)` cặp.
- Trả về một đường đi gồm tối đa `n` đỉnh: đầu ra có thể cần `O(n)` mục.

Nếu đầu ra bắt buộc chứa `m` phần tử hoặc `L` bit, thì chỉ riêng việc lưu kết quả đầy đủ đã cần ít nhất lượng không gian tương ứng với kích thước đó. Đây là một cận dưới do đặc tả áp đặt.

Trong một số bài toán, kết quả có thể được ghi trực tiếp ra tệp hoặc luồng dữ liệu thay vì giữ toàn bộ trong RAM. Khi đó, bộ nhớ đệm có thể nhỏ, nhưng lượng dữ liệu đầu ra vẫn là `m` phần tử hoặc `L` byte. Cần phân biệt **không gian RAM đang dùng** với **dung lượng lưu trữ của kết quả**.

## 3. Không gian phụ trợ

**Không gian phụ trợ** (auxiliary space) là bộ nhớ bổ sung mà thuật toán cần ngoài dữ liệu đầu vào. Tùy quy ước, đầu ra cũng thường được loại khỏi đại lượng này để tập trung vào bộ nhớ làm việc của thuật toán.

Không gian phụ trợ có thể bao gồm:

- Các biến vô hướng, bộ đếm và chỉ số.
- Mảng, danh sách, bảng băm hoặc cấu trúc dữ liệu trung gian.
- Bản sao của đầu vào hoặc một phần đầu vào.
- Vùng đệm khi đọc, ghi, sắp xếp hoặc hợp nhất dữ liệu.
- Ngăn xếp lời gọi hàm và các khung ngăn xếp của đệ quy.
- Bộ nhớ được cấp phát động và còn sống trong lúc thuật toán chạy.

Nếu thuật toán dùng `O(1)` biến phụ có kích thước cố định, không gian phụ trợ là `O(1)` từ máy. Nếu tạo một mảng phụ có `n` phần tử, không gian phụ trợ là `O(n)` từ máy.

Không gian phụ trợ cần được đo theo lượng bộ nhớ **đang còn sống đồng thời** ở thời điểm sử dụng cao nhất, trừ khi đề bài yêu cầu đo một đại lượng khác như tổng số byte đã cấp phát trong toàn bộ vòng đời. Một chương trình có thể cấp phát rồi giải phóng nhiều vùng nhớ nối tiếp; tổng lượng đã cấp phát có thể lớn, nhưng bộ nhớ cực đại đồng thời vẫn nhỏ hơn nhiều.

## 4. Tổng không gian và quy ước báo cáo

Nếu tách riêng ba phần và các vùng nhớ không chồng lấn, ta có thể mô tả tổng không gian đang xét bằng:

\[
S_{\text{total}}(n)
=S_{\text{input}}(n)
+S_{\text{output}}(n)
+S_{\text{aux}}(n).
\]

Đây là cách phân loại theo mục đích sử dụng bộ nhớ. Trong một tiến trình thật, cần tránh đếm hai lần các vùng dữ liệu dùng chung hoặc các buffer được tái sử dụng. Nếu đầu ra được tạo ngay trong vùng nhớ đầu vào, hai phần có thể không cộng độc lập.

Khi báo cáo độ phức tạp không gian, thường gặp hai quy ước:

1. **Tổng không gian:** tính cả đầu vào, đầu ra và vùng phụ trợ.
2. **Không gian phụ trợ:** chỉ tính bộ nhớ bổ sung, thường loại trừ đầu vào và có thể loại trừ cả đầu ra.

Vì hai quy ước có thể cho kết quả khác nhau, hãy ghi rõ đại lượng đang dùng. Cụm từ “độ phức tạp không gian `O(n)`” chưa đủ nếu không biết `n` là số phần tử, số bit hay kích thước mã hóa, và có tính đầu vào/đầu ra hay không.

## 5. Đo bộ nhớ cực đại trong quá trình chạy

Không gian thường được phân tích bằng lượng bộ nhớ lớn nhất mà thuật toán cần tại bất kỳ thời điểm nào. Nếu `M(t)` là lượng bộ nhớ còn sống tại thời điểm `t`, thì bộ nhớ cực đại là:

\[
S_{\text{peak}}=\max_t M(t).
\]

Đối với không gian phụ trợ, chỉ cộng các vùng nhớ được tính là phụ trợ trong `M(t)`. Các vùng đã được giải phóng hoặc không còn được tham chiếu thường không còn đóng góp vào bộ nhớ sống, dù trình quản lý bộ nhớ có thể chưa trả chúng về hệ điều hành.

Ví dụ, thuật toán tạo một mảng tạm kích thước `n`, dùng xong rồi giải phóng, sau đó mới tạo một mảng tạm khác cũng kích thước `n`. Nếu hai mảng không cùng tồn tại, bộ nhớ phụ trợ cực đại có thể là `Θ(n)`, không phải `Θ(2n)` về mặt bậc tăng trưởng; nếu cả hai cùng tồn tại, tổng vẫn là `Θ(n)` nhưng hệ số bộ nhớ thực tế lớn hơn.

Trong hệ thống có bộ gom rác, vùng nhớ không còn được dùng có thể vẫn chiếm heap cho đến khi bộ gom rác chạy. Phân tích thuật toán trừu tượng thường xét các đối tượng còn sống theo thuật toán; đo thực nghiệm cần tính đến chính sách cấp phát và thu hồi của môi trường chạy.

## 6. Ví dụ: đảo ngược một mảng

Giả sử bài toán yêu cầu đảo thứ tự `n` phần tử của mảng `A`.

### Cách 1: đổi chỗ tại chỗ

```text
reverseInPlace(A):
    left = 0
    right = length(A) - 1
    while left < right:
        swap(A[left], A[right])
        left = left + 1
        right = right - 1
```

Thuật toán dùng hai chỉ số và một biến tạm cho phép đổi chỗ. Số biến phụ không phụ thuộc `n`, nên:

\[
S_{\text{aux}}(n)=\Theta(1).
\]

Đầu vào vẫn là mảng `A` gồm `n` phần tử. Kết quả được ghi đè lên chính mảng đầu vào, nên không cần tạo mảng đầu ra riêng.

### Cách 2: tạo mảng kết quả mới

```text
reverseCopy(A):
    B = new array of length length(A)
    for i from 0 to length(A) - 1:
        B[i] = A[length(A) - 1 - i]
    return B
```

Mảng `B` có `n` phần tử, vì vậy không gian phụ trợ hoặc không gian đầu ra là `Θ(n)`, tùy quy ước phân loại. Nếu đầu ra được tính riêng, ta ghi `S_output = Θ(n)` và `S_aux = Θ(1)` cho biến vòng lặp; nếu chỉ xét bộ nhớ bổ sung so với đầu vào, bản sao `B` vẫn khiến không gian bổ sung là `Θ(n)`.

| Tiêu chí | Đảo tại chỗ | Tạo mảng mới |
| --- | --- | --- |
| Số phần tử đầu vào | `n` | `n` |
| Bộ nhớ phụ trợ | `Θ(1)` | `Θ(n)` nếu tính vùng kết quả là phần bổ sung |
| Có thay đổi đầu vào? | Có | Không |
| Có mảng kết quả riêng? | Không | Có |

Hai cách đều có thời gian `Θ(n)`, nhưng nhu cầu bộ nhớ khác nhau. Vì vậy, chỉ phân tích thời gian là chưa đủ để đánh giá khả năng sử dụng của thuật toán.

## 7. Ví dụ: tìm kiếm nhị phân lặp và đệ quy

Hai phiên bản tìm kiếm nhị phân có thể có cùng số phép so sánh tiệm cận nhưng dùng không gian phụ trợ khác nhau.

Phiên bản lặp giữ `left`, `right` và `mid`, nên dùng `Θ(1)` không gian phụ trợ trong mô hình từ máy.

Phiên bản đệ quy gọi lại hàm trên nửa đoạn tìm kiếm. Mỗi lần gọi tạo một khung ngăn xếp chứa tham số, biến cục bộ và thông tin trở về. Độ sâu đệ quy tối đa là `Θ(log n)`, nên ngăn xếp cần `Θ(log n)` từ máy.

| Phiên bản | Độ sâu gọi hàm | Không gian phụ trợ |
| --- | --- | --- |
| Lặp | Không có đệ quy | `Θ(1)` |
| Đệ quy | `Θ(log n)` | `Θ(log n)` cho ngăn xếp |

Không nên bỏ qua ngăn xếp chỉ vì mã đệ quy ngắn. Nếu ngôn ngữ hoặc trình biên dịch hỗ trợ tối ưu hóa lời gọi đuôi, một số khung có thể được tái sử dụng; tuy nhiên, không được giả định tối ưu hóa này nếu mô hình phân tích hoặc môi trường thực thi không bảo đảm.

## 8. Ví dụ: Merge Sort và bộ nhớ trung gian

Merge Sort chia mảng thành hai nửa, sắp xếp từng nửa rồi trộn hai dãy đã sắp xếp. Trong một cài đặt phổ biến, thao tác trộn dùng mảng tạm có tổng cộng `n` phần tử. Vì vậy, vùng đệm cần `Θ(n)` bộ nhớ.

Phiên bản đệ quy còn dùng ngăn xếp có độ sâu `Θ(log n)`. Tổng không gian phụ trợ là:

\[
S_{\text{aux}}(n)=\Theta(n)+\Theta(\log n)=\Theta(n).
\]

Mảng tạm chi phối ngăn xếp đệ quy. Nếu cài đặt tái sử dụng một vùng đệm qua các mức, không cần cấp phát một mảng mới cho mỗi lời gọi; phân tích bộ nhớ cực đại vẫn là `Θ(n)` cho vùng đệm cộng với `Θ(log n)` cho ngăn xếp.

Điều này cho thấy cần phân biệt số lần cấp phát với lượng bộ nhớ sống đồng thời. Một mảng tạm kích thước `n` có thể được tái sử dụng ở nhiều mức đệ quy mà không làm bộ nhớ cực đại tăng thành `Θ(n log n)`.

## 9. Thuật toán tại chỗ và giới hạn của khái niệm

Một thuật toán **tại chỗ** (in-place) xử lý dữ liệu ngay trong vùng nhớ đầu vào và chỉ dùng một lượng bộ nhớ phụ nhỏ. Trong cách hiểu nghiêm ngặt thường gặp, thuật toán tại chỗ dùng `O(1)` không gian phụ trợ ngoài đầu vào. Một số tài liệu cho phép tính ngăn xếp `O(log n)` riêng hoặc dùng định nghĩa rộng hơn; vì vậy cần nêu quy ước khi phân loại.

Ví dụ về các lựa chọn:

- Đảo mảng bằng cách đổi chỗ hai đầu: `O(1)` bộ nhớ phụ trợ.
- Sắp xếp chèn trên mảng: thường `O(1)` bộ nhớ phụ trợ.
- Heap Sort trên mảng: thường `O(1)` bộ nhớ phụ trợ trong phiên bản lặp.
- Quick Sort tại chỗ: phân vùng có thể dùng `O(1)` biến phụ, nhưng ngăn xếp đệ quy có thể là `O(log n)` trung bình và `O(n)` trong trường hợp xấu nhất nếu chọn pivot không tốt và không giới hạn độ sâu.
- Merge Sort trên mảng: thường cần `O(n)` bộ nhớ phụ trợ cho vùng trộn.

“Tại chỗ” không có nghĩa là thuật toán không dùng thêm byte nào. Nó có nghĩa lượng bộ nhớ phụ trợ nhỏ theo quy ước cụ thể, thường không tăng tuyến tính theo kích thước đầu vào.

## 10. Cấp phát động và cấu trúc dữ liệu

Nhiều thuật toán không biết trước lượng bộ nhớ cần thiết và phải cấp phát động trong khi chạy. Khi phân tích, hãy tính kích thước các đối tượng được tạo và thời điểm chúng cùng tồn tại.

Ví dụ:

- Danh sách liên kết có `n` nút cần `Θ(n)` bộ nhớ cho các nút, cộng các con trỏ liên kết.
- Bảng băm chứa `n` phần tử thường cần `Θ(n)` ô hoặc bucket theo hệ số tải và chiến lược cấp phát; dung lượng thực tế có thể lớn hơn số phần tử đang lưu.
- Mảng động có sức chứa `C` cần `Θ(C)` bộ nhớ, trong đó `C` có thể lớn hơn số phần tử hiện tại `n` do dự trữ chỗ trống.
- Cây nhị phân có `n` nút cần `Θ(n)` bộ nhớ cho nút và liên kết; cây cân bằng có chiều cao `Θ(log n)`, còn cây suy biến có chiều cao `Θ(n)`.

Với mảng động tăng dung lượng theo cấp số nhân, số phần tử đã lưu là `n` nhưng dung lượng cấp phát có thể nằm trong khoảng từ `n` đến một hằng số nhân với `n`. Vì vậy, bộ nhớ vẫn là `Θ(n)`, dù hệ số phụ thuộc chính sách tăng dung lượng.

Nếu thuật toán tạo nhiều cấu trúc dữ liệu trung gian, hãy vẽ vòng đời của từng cấu trúc: lúc nào được cấp phát, lúc nào được sử dụng, khi nào không còn cần và có được giải phóng hoặc tái sử dụng không. Tổng các kích thước cùng sống tại một thời điểm quyết định bộ nhớ cực đại.

## 11. Không gian theo bit và theo từ máy

Trong mô hình RAM từ máy, một từ có độ rộng cố định `w` bit. Biến số nguyên vừa trong một từ thường được tính là `O(1)` từ. Nhưng nếu thuật toán xử lý số nguyên có độ dài tùy ý, một số nguyên `b` bit cần `Θ(b)` bit hoặc khoảng `Θ(b/w)` từ để lưu.

Ví dụ, một thuật toán chỉ giữ một biến `x` vẫn có thể dùng `Θ(b)` bit nếu `x` là số nguyên lớn có độ dài `b` bit. Do đó, câu “chỉ dùng một biến” không luôn đồng nghĩa với không gian `O(1)` theo mô hình bit.

Tương tự, một mảng gồm `n` chuỗi có tổng độ dài `L` có thể cần `Θ(L)` byte cho nội dung, cộng bộ nhớ mô tả chuỗi và các tham chiếu. Nếu chỉ đếm số chuỗi mà bỏ qua độ dài của chúng, kết quả phân tích có thể thiếu chính xác.

Khi dữ liệu có kích thước thay đổi, nên nêu tham số như `n` (số phần tử), `L` (tổng độ dài biểu diễn), `b` (độ dài số nguyên lớn nhất) và `w` (độ rộng từ máy). Chọn đúng tham số giúp kết quả có thể so sánh và áp dụng được.

## 12. Xử lý theo luồng và giới hạn bộ nhớ

Nếu dữ liệu lớn hơn bộ nhớ chính, thuật toán có thể xử lý từng phần thay vì nạp toàn bộ đầu vào. Một thuật toán xử lý theo luồng (streaming) đọc từng khối, cập nhật trạng thái nhỏ và chuyển sang khối tiếp theo.

Ví dụ, để tính tổng `n` số nguyên trong một tệp, ta có thể đọc từng số và cập nhật một biến tổng. Nếu mỗi số vừa trong một từ, bộ nhớ phụ trợ có thể là `O(1)` từ, dù đầu vào có `n` số. Nếu cần lưu toàn bộ các số trước khi tính, bộ nhớ phụ trợ sẽ tăng thành `O(n)`.

Để xử lý luồng hiệu quả, thuật toán thường cần:

- Một vùng đệm có kích thước giới hạn.
- Một trạng thái tích lũy đủ để tiếp tục tính toán.
- Cách ghi kết quả từng phần nếu không cần giữ toàn bộ đầu ra trong RAM.
- Quy tắc xử lý khi dữ liệu lỗi hoặc luồng bị gián đoạn.

Streaming có thể giảm bộ nhớ RAM, nhưng không tự động giảm tổng lượng dữ liệu cần đọc hoặc ghi. Nó cũng có thể giới hạn loại truy vấn được hỗ trợ, vì thuật toán không còn truy cập tùy ý vào toàn bộ đầu vào đã đọc.

## 13. Đánh đổi giữa thời gian và không gian

Một thuật toán có thể dùng thêm bộ nhớ để giảm thời gian tính toán. Ví dụ, lưu kết quả các bài toán con trong memoization giúp tránh tính lại, nhưng cần một bảng nhớ có thể tăng theo số trạng thái. Ngược lại, tính lại kết quả thay vì lưu có thể tiết kiệm bộ nhớ nhưng làm tăng thời gian.

Một số ví dụ:

- Quy hoạch động thường lưu bảng `O(n)` hoặc `O(n²)` để tránh lặp lại các phép tính.
- Memoization lưu kết quả theo trạng thái đã gặp; bộ nhớ phụ thuộc số trạng thái thực sự được thăm.
- Bảng tra cứu hoặc cache dùng bộ nhớ để giảm số lần tính toán hoặc truy cập chậm.
- Thuật toán streaming giữ trạng thái nhỏ để giảm RAM, nhưng có thể phải đọc tuần tự và không hỗ trợ truy vấn ngẫu nhiên.

Không có một lựa chọn tối ưu cho mọi ràng buộc. Khi so sánh, cần xem giới hạn bộ nhớ, thời gian đáp ứng, kích thước đầu vào, chi phí I/O và khả năng lưu trữ của hệ thống.

## 14. Quy trình phân tích không gian

Khi đánh giá bộ nhớ của một thuật toán, có thể làm theo các bước:

1. Xác định cách biểu diễn đầu vào và kích thước của nó: số phần tử, số byte hoặc số bit.
2. Mô tả đầu ra bắt buộc và lượng bộ nhớ cần để lưu toàn bộ kết quả.
3. Liệt kê biến, cấu trúc dữ liệu, bản sao, vùng đệm và khung ngăn xếp mà thuật toán tạo ra.
4. Xác định kích thước của từng vùng nhớ theo tham số đầu vào.
5. Theo dõi vòng đời để biết vùng nhớ nào cùng tồn tại và vùng nào có thể tái sử dụng.
6. Tìm thời điểm bộ nhớ phụ trợ sống đồng thời đạt cực đại.
7. Cộng các thành phần theo quy ước tổng không gian hoặc không gian phụ trợ.
8. Rút gọn bằng ký pháp tiệm cận và ghi rõ mô hình từ máy hay mô hình bit.

```mermaid
flowchart TD
    A[Xác định biểu diễn đầu vào] --> B[Đo không gian đầu vào]
    B --> C[Đo kích thước đầu ra]
    C --> D[Liệt kê vùng nhớ phụ trợ]
    D --> E[Theo dõi cấp phát và vòng đời]
    E --> F[Tìm bộ nhớ sống cực đại]
    F --> G[Áp dụng quy ước báo cáo]
    G --> H[Kết luận độ phức tạp không gian]
```

## 15. Những lỗi thường gặp

- **Đếm đầu vào là bộ nhớ phụ trợ:** nếu đầu vào đã được cung cấp, không gian của nó thường được báo riêng; chỉ bản sao hoặc cấu trúc mới tạo thêm mới được tính vào phụ trợ.
- **Bỏ qua đầu ra:** nếu đề bài yêu cầu lưu một kết quả lớn, không gian đầu ra có thể là thành phần chi phối tổng bộ nhớ.
- **Bỏ qua ngăn xếp đệ quy:** mỗi lời gọi có thể tạo một khung ngăn xếp; độ sâu đệ quy quyết định phần bộ nhớ này.
- **Đếm tổng số byte đã cấp phát thay cho bộ nhớ cực đại:** các vùng được cấp phát ở các thời điểm khác nhau có thể không sống đồng thời.
- **Giả định mảng động chỉ dùng đúng `n` ô:** dung lượng dự trữ có thể lớn hơn số phần tử hiện tại, dù vẫn cùng bậc `Θ(n)`.
- **Đánh đồng số biến với số byte:** một biến số nguyên lớn hoặc một chuỗi dài có thể chiếm bộ nhớ tăng theo kích thước biểu diễn.
- **Gọi thuật toán là tại chỗ mà không nêu quy ước:** cần nói rõ có tính ngăn xếp, vùng đệm và đầu ra hay không.
- **Cộng trùng vùng nhớ:** nếu một cấu trúc vừa được xem là đầu vào vừa được sửa đổi tại chỗ, không được tính nó hai lần.

## 16. Danh sách kiểm tra

Trước khi kết luận độ phức tạp không gian, hãy tự hỏi:

- Kích thước đầu vào được đo theo phần tử, byte, bit hay từ máy?
- Đầu vào có được sao chép trong quá trình xử lý không?
- Kết quả cần lưu toàn bộ hay có thể ghi theo luồng?
- Đã tính các mảng tạm, cấu trúc dữ liệu, biến lớn và vùng đệm chưa?
- Có lời gọi đệ quy hoặc cấu trúc ngăn xếp nào không?
- Các vùng nhớ nào cùng tồn tại ở thời điểm bộ nhớ đạt cực đại?
- Đang báo cáo tổng không gian hay chỉ không gian phụ trợ?
- Mô hình tính toán có giả định độ rộng từ cố định hay số nguyên độ dài tùy ý?
- Kết luận có phản ánh đúng ràng buộc bộ nhớ của ứng dụng không?

Phân biệt không gian đầu vào, đầu ra và phụ trợ giúp ta hiểu bộ nhớ được dùng cho dữ liệu vốn có, kết quả bắt buộc và công việc trung gian. Khi kết hợp cách phân loại này với bộ nhớ cực đại, vòng đời cấp phát và mô hình biểu diễn, ta có thể so sánh các thuật toán một cách nhất quán và lựa chọn giải pháp phù hợp với giới hạn của hệ thống.
