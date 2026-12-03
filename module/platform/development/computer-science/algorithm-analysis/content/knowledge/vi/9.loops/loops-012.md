# Phần tử vào–ra cấu trúc hữu hạn lần và chi phí tổng

Nhiều vòng lặp có vẻ như lặp lại rất nhiều lần vì bên trong có một vòng `while` hoặc vì một cấu trúc dữ liệu liên tục thay đổi. Tuy nhiên, tổng số bước thực hiện có thể chỉ tuyến tính nếu mỗi phần tử chỉ được đưa vào và lấy ra khỏi cấu trúc một số lần bị chặn.

Cách phân tích này xuất hiện trong hàng đợi của BFS, ngăn xếp đơn điệu, thuật toán hai con trỏ và cửa sổ trượt. Thay vì chỉ đếm số vòng lặp nhìn thấy trong mã nguồn, ta theo dõi vòng đời của từng phần tử: phần tử được đưa vào khi nào, rời khỏi cấu trúc khi nào, và mỗi sự kiện tốn bao nhiêu chi phí.

## 1. Mô hình vòng đời của phần tử

Giả sử đầu vào có n phần tử. Thuật toán lưu trữ hoặc xử lý chúng thông qua một cấu trúc dữ liệu S, chẳng hạn ngăn xếp, hàng đợi, hàng đợi ưu tiên hoặc tập hợp.

Với mỗi phần tử x, hãy đếm:

- e(x): số lần x được đưa vào S.
- r(x): số lần x được lấy ra khỏi S.
- q(x): số sự kiện khác gắn với x, chẳng hạn kiểm tra, cập nhật hoặc chuyển x sang cấu trúc khác.

Tổng số sự kiện liên quan đến các phần tử là:

\[
E = \sum_{x} (e(x) + r(x) + q(x))
\]

Nếu mỗi phần tử có nhiều nhất a lần vào, b lần ra và c sự kiện khác, trong đó a, b, c là các hằng số không phụ thuộc n, thì:

\[
E \leq (a+b+c)n = O(n)
\]

Nếu mỗi sự kiện tốn O(1), tổng chi phí liên quan đến các sự kiện là O(n).

Đây là ý tưởng cốt lõi: một vòng lặp bên trong có thể chạy nhiều lần trong một lượt của vòng lặp bên ngoài, nhưng nếu mỗi lần chạy thành công tiêu thụ hoặc loại bỏ một phần tử và mỗi phần tử chỉ bị tiêu thụ một số lần bị chặn, tổng số lần chạy thành công vẫn bị chặn tuyến tính.

Cần phân biệt số sự kiện với chi phí của một sự kiện. Nếu thao tác đưa phần tử vào cây cân bằng tốn O(log n), thì O(n) lần vào/ra tạo ra O(n log n) tổng chi phí. Kết luận O(n) chỉ đúng khi mỗi sự kiện có chi phí O(1), hoặc khi đã có một bảo đảm chi phí tương ứng.

## 2. “Hữu hạn lần” phải có cận như thế nào?

Với đầu vào hữu hạn, một chương trình kết thúc thì mỗi phần tử đương nhiên chỉ trải qua hữu hạn sự kiện trong lần chạy đó. Điều kiện này quá yếu để suy ra độ phức tạp.

Điều cần chứng minh là số lần vào, ra và cập nhật của mỗi phần tử bị chặn bởi một hàm đã biết theo kích thước đầu vào. Một số trường hợp thường gặp:

| Số lần mỗi phần tử tham gia | Tổng số sự kiện với n phần tử |
|---|---:|
| Tối đa một hằng số lần, ví dụ 2 lần | O(n) |
| Tối đa O(log n) lần | O(n log n) |
| Tối đa O(n) lần | O(n²) |
| Không có cận chung theo n | Chưa thể kết luận chỉ từ điều kiện “hữu hạn” |

Ví dụ, nếu mỗi phần tử được đưa vào rồi lấy ra đúng một lần, số sự kiện là tuyến tính. Nhưng nếu với mỗi phần tử ta thực hiện n lần đưa vào và lấy ra, thì mỗi phần tử vẫn chỉ tham gia hữu hạn lần trên một đầu vào hữu hạn, trong khi tổng số sự kiện là Θ(n²).

Vì vậy, trong chứng minh độ phức tạp, hãy viết rõ “mỗi phần tử vào tối đa hai lần” hoặc “mỗi phần tử bị loại bỏ tối đa một lần”. Tránh dùng riêng cụm từ “mỗi phần tử chỉ vào và ra hữu hạn lần” mà không nêu cận phụ thuộc n.

## 3. Quy tắc cộng chi phí theo sự kiện

Giả sử có n phần tử và mỗi phần tử tạo ra tối đa k(n) sự kiện. Nếu chi phí lớn nhất của một sự kiện là g(n), thì một cận tổng quát là:

\[
T(n) = O(n \cdot k(n) \cdot g(n))
\]

Công thức này giúp tách ba câu hỏi:

1. Có bao nhiêu phần tử?
2. Mỗi phần tử có thể tạo ra bao nhiêu sự kiện?
3. Mỗi sự kiện tốn bao nhiêu thời gian?

Nếu các phần tử không có cùng số sự kiện, có thể cộng trực tiếp:

\[
T(n) \leq \sum_{x} \sum_{j=1}^{k_x} cost(x,j)
\]

Trong nhiều thuật toán, mỗi sự kiện vào/ra tốn O(1), nhưng còn có các lần kiểm tra điều kiện vòng lặp. Cần đếm cả các lần kiểm tra thất bại. Với một vòng `while`, mỗi lần điều kiện đúng thường tương ứng với một lần loại bỏ phần tử; sau các lần đúng, điều kiện có thể được kiểm tra thêm một lần và sai. Nếu mỗi lượt của vòng ngoài chỉ tạo tối đa một lần kiểm tra thất bại, tổng số lần kiểm tra cũng tuyến tính.

Một phép đếm đầy đủ thường gồm: số lần thêm, số lần lấy ra, số lần kiểm tra điều kiện thành công, số lần kiểm tra thất bại và chi phí khởi tạo hoặc kết thúc.

## 4. Ví dụ: BFS với hàng đợi

Trong duyệt đồ thị theo chiều rộng (BFS), hàng đợi lưu các đỉnh đang chờ xử lý. Khi phát hiện một đỉnh chưa thăm, thuật toán đánh dấu đỉnh đó và đưa nó vào hàng đợi. Mỗi lần lấy một đỉnh ra, thuật toán xem xét các cạnh kề của đỉnh ấy.

~~~text
BFS(G, s):
    đánh dấu s đã thăm
    enqueue(s)

    while queue không rỗng:
        u = dequeue()

        for mỗi đỉnh v kề với u:
            if v chưa được thăm:
                đánh dấu v đã thăm
                enqueue(v)
~~~

Giả sử đồ thị có V đỉnh và E cạnh, được biểu diễn bằng danh sách kề.

- Mỗi đỉnh được đánh dấu đã thăm ngay khi được đưa vào hàng đợi.
- Vì vậy, mỗi đỉnh được enqueue tối đa một lần.
- Mỗi đỉnh đã đưa vào hàng đợi được dequeue đúng một lần.
- Với đồ thị vô hướng, mỗi cạnh xuất hiện trong danh sách kề của hai đầu mút nên được xem xét tối đa hai lần. Với đồ thị có hướng, mỗi cung được xem xét một lần từ danh sách kề của đỉnh nguồn.

Do đó, tổng số thao tác hàng đợi là O(V), tổng số lượt xét phần tử trong danh sách kề là O(E), và thời gian chạy là:

\[
T(V,E) = O(V+E)
\]

Một lưu ý quan trọng: cần đánh dấu đỉnh ngay lúc enqueue. Nếu chỉ đánh dấu lúc dequeue, nhiều đỉnh có thể được đưa vào hàng đợi nhiều lần bởi các đỉnh cha khác nhau. Khi ấy, lập luận “mỗi đỉnh vào hàng đợi tối đa một lần” không còn đúng, và số sự kiện hàng đợi có thể tăng đáng kể.

BFS minh họa cách biến một cấu trúc dữ liệu đang thay đổi liên tục thành một phép đếm tổng thể: mỗi đỉnh có một vòng đời hàng đợi bị chặn, còn tổng công việc trên các cạnh được tính riêng.

## 5. Ví dụ: ngăn xếp đơn điệu tìm phần tử lớn hơn kế tiếp

Bài toán phần tử lớn hơn kế tiếp yêu cầu tìm, với mỗi vị trí i, vị trí gần nhất bên phải có giá trị lớn hơn a[i]. Có thể giải bằng ngăn xếp đơn điệu:

~~~text
nextGreater(a):
    stack = rỗng
    answer = mảng n phần tử

    for i từ 0 đến n - 1:
        while stack không rỗng và a[stack.top] < a[i]:
            j = stack.pop()
            answer[j] = i

        stack.push(i)

    while stack không rỗng:
        j = stack.pop()
        answer[j] = NONE

    return answer
~~~

Vòng `while` nằm bên trong vòng `for` có thể khiến người đọc nghi ngờ thuật toán có thời gian O(n²). Nhưng phép đếm theo vòng đời chỉ số cho kết quả khác:

- Mỗi chỉ số i được push đúng một lần.
- Một chỉ số chỉ có thể bị pop một lần vì sau khi lấy ra, nó không còn trong ngăn xếp.
- Tổng số lần pop trong vòng `while` đầu tiên không vượt quá n.
- Mỗi lượt của vòng `for` có nhiều nhất một lần kiểm tra điều kiện `while` thất bại để kết thúc vòng lặp. Những lần kiểm tra thành công được tính theo số lần pop.
- Vòng `while` cuối cùng lấy ra mỗi chỉ số còn lại tối đa một lần.

Vì vậy có tối đa n lần push, n lần pop và O(n) lần kiểm tra điều kiện. Tổng thời gian là O(n), bộ nhớ phụ là O(n).

Điểm cần chứng minh không phải là mỗi lượt của vòng ngoài chỉ chạy một lần vòng trong. Vòng trong có thể chạy nhiều lần ở một lượt. Điều quyết định là mỗi lần chạy thành công làm giảm số phần tử còn nằm trong ngăn xếp, và mỗi phần tử chỉ có thể bị loại bỏ một lần.

## 6. Ví dụ: cửa sổ trượt và hai con trỏ

Cho mảng n số không âm và một giới hạn K không âm. Ta muốn tìm đoạn con liên tiếp dài nhất có tổng không vượt quá K. Có thể duy trì cửa sổ [left, right]:

~~~text
left = 0
sum = 0
best = 0

for right từ 0 đến n - 1:
    sum = sum + a[right]

    while sum > K:
        sum = sum - a[left]
        left = left + 1

    best = max(best, right - left + 1)
~~~

Điều kiện các phần tử không âm bảo đảm rằng khi tổng vượt K, tăng left và loại phần tử ở đầu cửa sổ sẽ không làm tổng tăng lên. Khi cửa sổ đã hợp lệ, việc mở rộng right là cách tiếp tục tìm đoạn dài hơn.

Phép đếm:

- Con trỏ right tăng đúng n lần, nên mỗi phần tử được đưa vào cửa sổ đúng một lần.
- Con trỏ left chỉ tăng, không lùi; nó tăng tối đa n lần, nên mỗi phần tử bị loại khỏi cửa sổ tối đa một lần.
- Mỗi lần vòng `while` chạy thành công đều tăng left. Vì left tăng tối đa n lần, tổng số lượt chạy thành công của vòng trong không vượt quá n.
- Có tối đa một lần kiểm tra thất bại cho mỗi lượt của vòng ngoài.

Tổng số lần cập nhật và kiểm tra là O(n), nên thời gian là O(n), bộ nhớ phụ là O(1).

Nếu mảng chứa số âm, điều kiện trên không còn bảo đảm rằng bỏ phần tử bên trái sẽ làm tổng giảm. Khi ấy thuật toán cửa sổ trượt này có thể bỏ qua đáp án; phép đếm tuyến tính không thay thế được việc chứng minh thuật toán đúng. Một phân tích vòng lặp luôn cần cả hai phần: chứng minh số bước bị chặn và chứng minh các bước đó giải quyết đúng bài toán.

## 7. Khi chi phí mỗi lần vào hoặc ra không phải O(1)

Số lần sự kiện ít chưa đủ để kết luận tổng thời gian tuyến tính. Chi phí của thao tác cấu trúc dữ liệu cũng phải được tính.

| Cấu trúc hoặc thao tác | Chi phí thường gặp | Nếu có O(n) lần thao tác |
|---|---:|---:|
| Push/pop trên ngăn xếp | O(1) | O(n) |
| Enqueue/dequeue trên hàng đợi liên kết | O(1) | O(n) |
| Chèn/xóa trong cây tìm kiếm cân bằng | O(log n) | O(n log n) |
| Thêm/lấy phần tử trong heap nhị phân | O(log n) | O(n log n) |
| Thao tác trên bảng băm | O(1) kỳ vọng, có thể O(n) trường hợp xấu nhất | O(n) kỳ vọng theo mô hình phù hợp; cận xấu nhất có thể lớn hơn |

Ví dụ, nếu mỗi phần tử được đưa vào và lấy ra khỏi heap tối đa một lần, ta có O(n) lần thao tác heap. Mỗi thao tác tốn O(log n), nên tổng thời gian là O(n log n), không phải O(n).

Nếu một lần vào cấu trúc còn phải quét toàn bộ n phần tử, thì O(n) sự kiện có thể tạo tổng chi phí O(n²). Hãy tính riêng chi phí của từng loại sự kiện trước khi kết luận.

## 8. Chứng minh số lần vào–ra bằng bất biến và đại lượng giảm

Có hai cách lập luận thường dùng để chứng minh mỗi phần tử chỉ tham gia một số lần bị chặn.

**Dựa trên trạng thái đã xử lý.** Duy trì một dấu hiệu cho biết phần tử đã được đưa vào hoặc đã bị loại bỏ. Nếu thuật toán không bao giờ xóa dấu hiệu đó hoặc đưa phần tử đã xử lý trở lại cấu trúc, mỗi phần tử chỉ có một lần chuyển trạng thái tương ứng.

Ví dụ, BFS đánh dấu `visited[v] = true` trước khi enqueue(v). Mọi cạnh gặp lại v đều thấy trạng thái đã thăm và không enqueue v thêm lần nữa.

**Dựa trên đại lượng giảm.** Xác định một đại lượng không âm, chẳng hạn số phần tử còn trong cấu trúc hoặc số phần tử chưa xử lý. Mỗi lần vòng lặp bên trong chạy thành công phải làm đại lượng đó giảm ít nhất một đơn vị. Nếu đại lượng ban đầu không vượt quá n và không thể âm, vòng lặp thành công tối đa n lần.

Trong ngăn xếp đơn điệu, mỗi lần pop làm giảm kích thước ngăn xếp một đơn vị. Trong cửa sổ trượt, mỗi lần vòng trong chạy làm left tăng một đơn vị và left không vượt quá n.

Để lập luận chặt chẽ, cần nêu cả điều kiện khởi tạo, quy tắc cập nhật và giới hạn của đại lượng. Chỉ nói “mỗi vòng lặp làm tiến triển” là chưa đủ nếu không định lượng được tổng mức tiến triển.

## 9. Mở rộng: mỗi phần tử có thể tham gia O(log n) hoặc O(n) lần

Phương pháp đếm theo phần tử không chỉ dùng để chứng minh O(n). Nếu mỗi phần tử có thể vào/ra O(log n) lần và mỗi sự kiện tốn O(1), tổng số sự kiện là O(n log n). Nếu số lần tham gia là O(n), tổng có thể lên đến O(n²).

Ví dụ, một thuật toán có thể cập nhật mức ưu tiên của một phần tử qua O(log n) tầng. Khi ấy, số lần tham gia cần được nhân với số phần tử. Nếu mỗi sự kiện ở một tầng còn tốn O(log n) để cập nhật heap, cận tổng có thể là O(n log² n). Không được bỏ qua một trong hai hệ số.

Cũng cần chú ý đến việc một phần tử được sao chép thành nhiều bản ghi. Khi đó hãy xác định đơn vị được đếm là phần tử logic, bản ghi vật lý hay sự kiện tạo bản sao. Một phần tử logic có thể sinh ra nhiều bản ghi; nếu không tính việc nhân bản, cận sự kiện sẽ thiếu.

## 10. Quy trình phân tích một vòng lặp có cấu trúc dữ liệu

Khi gặp vòng lặp có `push`, `pop`, `enqueue`, `dequeue`, thêm/xóa hoặc chuyển phần tử, hãy thực hiện các bước sau:

1. **Xác định đơn vị:** phần tử đầu vào, đỉnh đồ thị, chỉ số, bản ghi hay một bản sao của phần tử.
2. **Liệt kê sự kiện:** vào, ra, cập nhật, kiểm tra và chuyển giữa các cấu trúc.
3. **Chứng minh cận mỗi phần tử:** nêu số lần tối đa và vì sao phần tử không thể vượt quá cận đó.
4. **Cộng trên toàn bộ phần tử:** nhân cận mỗi phần tử với n hoặc cộng theo các nhóm phần tử nếu chúng có giới hạn khác nhau.
5. **Tính chi phí mỗi sự kiện:** dùng đúng bảo đảm của cấu trúc dữ liệu và mô hình phân tích.
6. **Đếm kiểm tra vòng lặp:** bao gồm cả lần điều kiện sai dùng để kết thúc vòng `while`.
7. **Cộng phần việc còn lại:** khởi tạo, duyệt dữ liệu, xử lý kết quả và bộ nhớ phụ.
8. **Kiểm tra tính đúng đắn:** chứng minh bất biến và điều kiện đầu vào cần thiết cho thuật toán.

Có thể trình bày kết quả bằng một bảng nhỏ:

| Loại sự kiện | Cận số lần | Chi phí mỗi lần | Tổng chi phí |
|---|---:|---:|---:|
| Đưa n phần tử vào ngăn xếp | O(n) | O(1) | O(n) |
| Lấy phần tử ra | O(n) | O(1) | O(n) |
| Kiểm tra điều kiện vòng trong | O(n) | O(1) | O(n) |
| **Tổng** |  |  | **O(n)** |

Bảng này buộc người phân tích nêu rõ cơ sở của mỗi cận. Nếu một hàng chưa có cận số lần hoặc chi phí mỗi lần, kết luận tổng thể vẫn chưa được chứng minh.

## 11. Những lỗi thường gặp

- **Coi “hữu hạn” là “hằng số”:** số lần hữu hạn có thể tăng theo n. Phải nêu cận cụ thể.
- **Chỉ đếm vòng ngoài:** vòng `while` bên trong có thể chạy nhiều lần; hãy cộng số lần chạy thành công trên toàn bộ đầu vào.
- **Bỏ qua lần kiểm tra cuối:** điều kiện vòng lặp thường được kiểm tra thêm một lần để kết thúc. Hãy đưa các lần kiểm tra thất bại vào phép đếm.
- **Giả định phần tử không quay lại:** nếu thuật toán có thể đưa phần tử đã lấy ra trở lại cấu trúc, cần chứng minh số lần quay lại vẫn bị chặn.
- **Quên chi phí cấu trúc dữ liệu:** O(n) lần thao tác heap không có nghĩa thời gian O(n), vì mỗi thao tác có thể tốn O(log n).
- **Chỉ chứng minh thời gian:** số lần vào/ra còn ảnh hưởng đến dung lượng tối đa của cấu trúc và bộ nhớ phụ.
- **Bỏ qua điều kiện đúng đắn:** cửa sổ trượt dựa trên tính không âm của phần tử; BFS dựa trên việc đánh dấu đỉnh đúng thời điểm. Phép đếm không chứng minh được các giả định này thay cho ta.

## 12. Ghi nhớ

Một vòng lặp có cấu trúc dữ liệu thường được phân tích tốt nhất bằng cách theo dõi vòng đời của từng phần tử. Nếu mỗi phần tử chỉ tạo ra một số sự kiện bị chặn độc lập với n, tổng số sự kiện là O(n). Nếu mỗi sự kiện có chi phí O(1), tổng thời gian tương ứng là O(n), ngay cả khi một vòng `while` bên trong có thể chạy nhiều lần trong một lượt của vòng ngoài.

Muốn kết luận chính xác, hãy chứng minh số lần vào–ra của từng phần tử, tính chi phí của mỗi sự kiện, đếm cả các lần kiểm tra điều kiện và xác nhận thuật toán duy trì đúng các bất biến cần thiết.
