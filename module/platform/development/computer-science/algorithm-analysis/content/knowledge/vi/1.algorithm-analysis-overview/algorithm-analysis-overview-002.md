# Phân biệt tính đúng, khả năng giải và hiệu quả thực hiện

Khi đánh giá một thuật toán, ta thường nghe ba nhận xét: “bài toán này giải được”, “thuật toán này đúng” và “thuật toán này chạy hiệu quả”. Ba nhận xét có liên quan, nhưng trả lời ba câu hỏi khác nhau. Một bài toán có thể giải được nhưng lời giải cụ thể lại sai; một thuật toán có thể đúng nhưng quá chậm để dùng với dữ liệu lớn.

Để phân tích rõ ràng, trước hết cần mô tả bài toán bằng **đầu vào**, **đầu ra mong muốn** và **các điều kiện hợp lệ**. Chẳng hạn, bài toán tìm kiếm nhận một dãy số và một giá trị cần tìm; kết quả phải cho biết vị trí của giá trị đó hoặc thông báo rằng nó không xuất hiện. Khi đặc tả chưa rõ, ta không thể kết luận chính xác thuật toán đúng hay sai.

## 1. Ba khái niệm trả lời ba câu hỏi

| Khía cạnh | Câu hỏi cần trả lời | Đối tượng được đánh giá |
|---|---|---|
| **Khả năng giải (solvability)** | Có tồn tại một thuật toán tổng quát để giải bài toán với mọi đầu vào hợp lệ không? | Bản thân bài toán |
| **Tính đúng (correctness)** | Thuật toán cụ thể có luôn tạo ra kết quả đúng theo đặc tả và kết thúc theo yêu cầu không? | Một thuật toán cùng đặc tả của nó |
| **Hiệu quả thực hiện (efficiency)** | Thuật toán cần bao nhiêu thời gian, bộ nhớ hoặc tài nguyên khác khi kích thước đầu vào tăng? | Chi phí của thuật toán theo quy mô đầu vào |

### Khả năng giải: có thuật toán hay không?

Một bài toán được xem là **giải được bằng thuật toán** nếu tồn tại một quy trình hữu hạn, có thể thực hiện một cách cơ học, cho kết quả đúng với mọi đầu vào thuộc miền đã xác định và kết thúc sau hữu hạn bước. Câu hỏi này tập trung vào sự tồn tại của lời giải, chưa yêu cầu lời giải phải nhanh.

Ví dụ, với một dãy hữu hạn các số, ta có thể tìm giá trị lớn nhất bằng cách duyệt từng phần tử và giữ lại giá trị lớn nhất đã gặp. Quy trình luôn kết thúc sau khi duyệt hết dãy, nên bài toán tìm giá trị lớn nhất là giải được.

Ngược lại, có những bài toán tổng quát không thể được giải bằng một thuật toán luôn đúng và luôn kết thúc. **Bài toán dừng** hỏi liệu một chương trình bất kỳ, khi chạy với một đầu vào bất kỳ, có kết thúc hay không. Không tồn tại thuật toán tổng quát có thể trả lời chính xác câu hỏi này cho mọi cặp chương trình và đầu vào. Đây là một ví dụ về bài toán không quyết định được (undecidable).

Không nên đồng nhất “không giải được” với “khó giải”. Một bài toán có thể có thuật toán kết thúc trong mọi trường hợp, nhưng số bước cần thiết tăng quá nhanh khiến việc giải chính xác trở nên không thực tế khi đầu vào lớn. Đó là vấn đề về độ phức tạp và hiệu quả, không phải bằng chứng rằng bài toán không có lời giải.

### Tính đúng: thuật toán có đáp ứng đặc tả không?

Khi đã có một bài toán giải được, ta vẫn phải kiểm tra từng thuật toán được đề xuất. Một thuật toán **đúng** khi nó đáp ứng đặc tả với mọi đầu vào hợp lệ. Đặc tả thường bao gồm:

- **Tiền điều kiện (precondition):** những gì được giả định về đầu vào trước khi thuật toán chạy.
- **Hậu điều kiện (postcondition):** tính chất mà kết quả phải thỏa mãn khi thuật toán kết thúc.
- **Điều kiện kết thúc:** thuật toán phải dừng theo yêu cầu, thay vì lặp vô hạn hoặc đệ quy không có điểm dừng.

Trong lý luận về chương trình, tính đúng từng phần nghĩa là nếu thuật toán kết thúc thì kết quả thỏa mãn hậu điều kiện. Tính đúng toàn phần còn yêu cầu chứng minh thuật toán chắc chắn kết thúc với mọi đầu vào hợp lệ. Với một thuật toán được kỳ vọng luôn trả lời, tính đúng toàn phần là yêu cầu cần quan tâm.

Kiểm thử bằng các ví dụ giúp phát hiện lỗi, nhưng một số lượng hữu hạn trường hợp chạy thành công không chứng minh được thuật toán đúng với mọi đầu vào. Để lập luận chặt chẽ hơn, ta có thể dùng quy nạp, bất biến vòng lặp, lập luận theo trường hợp hoặc chứng minh rằng mỗi bước đều bảo toàn một tính chất cần thiết.

### Hiệu quả: phải trả bao nhiêu tài nguyên?

Một thuật toán đúng vẫn có thể tiêu tốn quá nhiều tài nguyên. Phân tích hiệu quả đo chi phí theo kích thước đầu vào, thường tập trung vào:

- **Thời gian:** số phép toán hoặc số bước tính toán cần thực hiện.
- **Bộ nhớ:** lượng không gian phụ cần dùng trong quá trình chạy.
- **I/O và truyền dữ liệu:** số lần đọc, ghi hoặc trao đổi dữ liệu, đặc biệt khi dữ liệu lớn hơn bộ nhớ chính.
- **Tài nguyên song song:** số bộ xử lý, thời gian thực hiện và chi phí phối hợp giữa các tác vụ.

Nếu gọi \(n\) là kích thước đầu vào, ta thường mô tả thời gian bằng \(T(n)\) và bộ nhớ bằng \(S(n)\). Ký pháp tiệm cận như \(O(n)\), \(O(n\log n)\) hay \(O(n^2)\) giúp so sánh tốc độ tăng của chi phí khi \(n\) lớn. Chẳng hạn, thuật toán có thời gian \(O(n^2)\) thường tăng chi phí nhanh hơn thuật toán \(O(n\log n)\) khi quy mô dữ liệu đủ lớn.

Ký pháp tiệm cận mô tả xu hướng tăng trưởng theo mô hình phân tích đã chọn; nó không trực tiếp cho biết số giây chạy trên một máy cụ thể. Thời gian đo thực tế còn phụ thuộc vào phần cứng, ngôn ngữ, trình biên dịch, cách cài đặt, dữ liệu và môi trường chạy. Vì vậy, phân tích lý thuyết và đo thực nghiệm bổ sung cho nhau.

## 2. Ví dụ: tìm kiếm trong một dãy đã sắp xếp

Xét bài toán: cho dãy \(A\) gồm \(n\) phần tử được sắp xếp tăng dần và giá trị \(x\), hãy trả về vị trí của \(x\) nếu nó xuất hiện; nếu không, trả về \(-1\). Điều kiện dãy đã được sắp xếp là một phần của đặc tả.

Ta có thể dùng tìm kiếm tuyến tính: lần lượt so sánh \(x\) với từng phần tử cho đến khi tìm thấy hoặc duyệt hết dãy. Ta cũng có thể dùng tìm kiếm nhị phân: so sánh \(x\) với phần tử ở giữa, rồi chỉ tiếp tục ở nửa dãy có khả năng chứa \(x\).

Một cài đặt tìm kiếm nhị phân như sau:

```python
def binary_search(a, x):
    left, right = 0, len(a) - 1

    while left <= right:
        mid = left + (right - left) // 2

        if a[mid] == x:
            return mid
        if a[mid] < x:
            left = mid + 1
        else:
            right = mid - 1

    return -1
```

Ba khía cạnh thể hiện khác nhau trong ví dụ này:

1. **Khả năng giải:** bài toán tìm kiếm trên dãy hữu hạn là giải được. Cả duyệt tuyến tính lẫn tìm kiếm nhị phân đều là những cách giải có thể thực hiện.
2. **Tính đúng:** tìm kiếm nhị phân đúng khi dãy đầu vào đã được sắp xếp. Mỗi lần lặp, thuật toán loại bỏ một nửa khoảng tìm kiếm mà theo thứ tự tăng dần không thể chứa \(x\). Nếu tìm thấy \(x\), nó trả về một vị trí hợp lệ; nếu khoảng tìm kiếm rỗng, không còn vị trí nào có thể chứa \(x\). Nếu bỏ qua tiền điều kiện sắp xếp, lập luận này không còn đúng và thuật toán có thể bỏ sót phần tử.
3. **Hiệu quả:** tìm kiếm tuyến tính cần \(O(n)\) thời gian trong trường hợp xấu nhất. Tìm kiếm nhị phân cần \(O(\log n)\) thời gian vì mỗi bước giảm khoảng tìm kiếm còn khoảng một nửa. Phiên bản lặp ở trên dùng \(O(1)\) bộ nhớ phụ.

Hai thuật toán giải cùng một bài toán và đều có thể đúng, nhưng có mức chi phí khác nhau. Nếu dữ liệu ban đầu chưa được sắp xếp, ta cũng phải tính chi phí sắp xếp trước khi dùng tìm kiếm nhị phân; không nên chỉ so sánh thời gian tìm kiếm rồi bỏ qua bước chuẩn bị dữ liệu. Nếu dữ liệu được tìm kiếm nhiều lần và chỉ cần sắp xếp một lần, chi phí sắp xếp có thể được phân bổ qua nhiều truy vấn.

## 3. Giải được không có nghĩa là thực tế để giải

Bài toán người du lịch là một ví dụ điển hình. Cho một tập thành phố và chi phí di chuyển giữa từng cặp thành phố, mục tiêu là tìm hành trình đi qua mỗi thành phố đúng một lần rồi quay lại điểm xuất phát với tổng chi phí nhỏ nhất.

Với số thành phố hữu hạn, ta có thể liệt kê mọi thứ tự ghé thăm, tính chi phí của từng hành trình và chọn hành trình rẻ nhất. Cách làm này kết thúc, nên bài toán có thể giải bằng thuật toán vét cạn. Tuy nhiên, số hành trình tăng theo tốc độ giai thừa của số thành phố. Khi số thành phố tăng, việc liệt kê mọi phương án nhanh chóng trở nên quá tốn kém.

Bài toán tối ưu người du lịch thuộc nhóm NP-hard. Điều đó diễn tả độ khó tính toán của bài toán tổng quát; nó không có nghĩa là bài toán không có lời giải. Trong thực tế, ta có thể cần dùng thuật toán xấp xỉ, heuristic, giới hạn quy mô đầu vào hoặc khai thác cấu trúc riêng của dữ liệu để tìm lời giải hữu ích trong thời gian cho phép.

Ví dụ này cho thấy cần tách hai câu hỏi: “Có thuật toán kết thúc và tìm được đáp án không?” và “Có thể tìm đáp án đủ nhanh cho quy mô đang xét không?”. Câu hỏi thứ nhất thuộc khả năng giải; câu hỏi thứ hai thuộc phân tích hiệu quả.

## 4. Ba khía cạnh liên hệ với nhau như thế nào?

Ba khía cạnh là những bước đánh giá khác nhau trong quá trình thiết kế giải pháp:

- Nếu bài toán không giải được theo nghĩa thuật toán tổng quát, ta không thể đưa ra một thuật toán luôn kết thúc và giải chính xác mọi trường hợp. Có thể cần giới hạn miền đầu vào hoặc thay đổi yêu cầu.
- Nếu bài toán giải được nhưng thuật toán cụ thể sai, cần sửa thuật toán hoặc đặc tả. Tốc độ chạy nhanh không làm cho kết quả sai trở thành đúng.
- Nếu thuật toán đúng nhưng quá tốn thời gian hoặc bộ nhớ, cần tìm cách giảm chi phí, tận dụng cấu trúc dữ liệu, thay đổi chiến lược hoặc chấp nhận một dạng lời giải gần đúng khi bài toán cho phép.
- Một giải pháp tốt cần đáp ứng yêu cầu đúng đắn và có chi phí phù hợp với giới hạn tài nguyên cũng như quy mô dữ liệu thực tế.

Trong phân tích thuật toán, thứ tự đánh giá thường là: xác định chính xác bài toán và miền đầu vào; xem xét bài toán có giải được không; xây dựng và chứng minh thuật toán đúng; sau đó phân tích thời gian, bộ nhớ và các tài nguyên liên quan. Đo thực nghiệm trên dữ liệu đại diện giúp kiểm tra xem mô hình chi phí có phản ánh tốt môi trường triển khai hay không.

## 5. Những nhầm lẫn thường gặp

| Nhận định | Vì sao chưa chính xác? |
|---|---|
| “Chạy được trên vài bộ kiểm thử là thuật toán đúng.” | Kiểm thử chỉ bao phủ một tập hữu hạn trường hợp; vẫn có thể còn đầu vào làm lộ lỗi. |
| “Thuật toán đúng thì chắc chắn dùng được.” | Thuật toán có thể quá chậm, dùng quá nhiều bộ nhớ hoặc tạo quá nhiều chi phí I/O. |
| “Bài toán NP-hard là bài toán không giải được.” | NP-hard nói về độ khó tính toán; nhiều bài toán NP-hard vẫn có thuật toán chính xác, nhưng chi phí có thể tăng rất nhanh. |
| “Có độ phức tạp \(O(n\log n)\) thì luôn chạy nhanh hơn \(O(n^2)\).” | Với đầu vào nhỏ, hằng số, chi phí khởi tạo và cách cài đặt có thể khiến kết quả đo thực tế khác với xu hướng tiệm cận. |
| “\(n\) luôn là giá trị số lớn nhất trong đầu vào.” | \(n\) thường biểu diễn kích thước biểu diễn của đầu vào. Với một số nguyên rất lớn \(k\), số bit cần để biểu diễn nó xấp xỉ \(\log_2 k\), không phải \(k\). |

Khi đọc hoặc xây dựng một phân tích thuật toán, hãy kiểm tra rõ ba điều: bài toán được đặc tả có lời giải thuật toán hay không; thuật toán được đề xuất có chứng minh được tính đúng với mọi đầu vào hợp lệ hay không; và chi phí của thuật toán có đáp ứng quy mô cùng giới hạn tài nguyên cần thiết hay không. Tách bạch ba câu hỏi này giúp tránh nhầm lẫn giữa một bài toán khó, một thuật toán sai và một thuật toán đúng nhưng kém hiệu quả.
