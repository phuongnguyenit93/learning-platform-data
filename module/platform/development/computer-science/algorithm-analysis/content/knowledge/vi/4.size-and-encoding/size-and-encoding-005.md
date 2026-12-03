# Đồ thị theo số đỉnh, số cạnh và độ dài trọng số

Khi phân tích một thuật toán trên đồ thị, chỉ dùng một biến `n` để mô tả kích thước đầu vào thường không đủ. Một đồ thị có thể có nhiều đỉnh nhưng rất ít cạnh, hoặc có số cạnh gần tối đa. Hai đồ thị cùng số đỉnh và số cạnh vẫn có thể khác nhau đáng kể nếu trọng số cạnh được biểu diễn bằng số nguyên nhỏ hoặc số nguyên có hàng nghìn bit.

Vì vậy, mô hình kích thước của đồ thị thường cần ít nhất hai tham số: số đỉnh `V` và số cạnh `E`. Với đồ thị có trọng số, cần xét thêm độ dài biểu diễn của trọng số. Những tham số này ảnh hưởng đến lượng dữ liệu phải lưu, số thao tác mà thuật toán thực hiện và chi phí của từng thao tác số học.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất. Việc mô tả đúng quy mô đồ thị giúp áp dụng các phương pháp đó chính xác hơn, đồng thời kết nối phân tích thuật toán với mã hóa đầu vào, chi phí I/O và đo thực nghiệm.

## 1. Vì sao cần cả số đỉnh và số cạnh?

Một đồ thị được biểu diễn bằng:

\[
G = (V, E)
\]

Trong đó `V` là tập đỉnh và `E` là tập cạnh. Ta thường dùng:

- `V = |V|`: số đỉnh của đồ thị.
- `E = |E|`: số cạnh của đồ thị.

Số đỉnh cho biết số đối tượng hoặc trạng thái có thể được xét. Số cạnh cho biết số quan hệ kết nối giữa các đỉnh. Một thuật toán duyệt đồ thị thường phải xử lý cả hai loại đối tượng, nên chi phí tự nhiên có dạng theo `V` và `E`.

Ví dụ, hai mạng có cùng 10.000 máy nhưng cấu trúc kết nối khác nhau. Mạng thứ nhất chỉ có khoảng 12.000 kết nối; mạng thứ hai có hàng triệu kết nối. Thuật toán phải kiểm tra các kết nối sẽ làm lượng công việc khác nhau dù số máy bằng nhau.

Với đồ thị đơn vô hướng không có khuyên và không có cạnh song song, số cạnh tối đa là:

\[
E_{max} = \frac{V(V-1)}{2}
\]

Với đồ thị đơn có hướng không có khuyên, số cạnh tối đa là:

\[
E_{max} = V(V-1)
\]

Do đó, trong đồ thị đơn, `E` có thể tăng đến bậc `V²`. Đồ thị thưa có số cạnh nhỏ so với `V²`, thường là `E = O(V)` trong nhiều ứng dụng. Đồ thị dày có số cạnh cùng bậc với `V²`. Nếu cho phép cạnh song song hoặc khuyên, các cận trên này không còn áp dụng nếu không có thêm giới hạn.

Đừng bỏ qua đỉnh cô lập. Một đỉnh không có cạnh vẫn thuộc `V` và có thể cần được khởi tạo, lưu trữ hoặc xét khi thuật toán duyệt toàn bộ đồ thị. Chỉ biết `E` không đủ để suy ra `V`.

## 2. Ba cách biểu diễn đồ thị phổ biến

Cách lưu đồ thị ảnh hưởng đến cả bộ nhớ lẫn chi phí truy cập. Cùng một đồ thị có thể được lưu dưới dạng danh sách cạnh, danh sách kề hoặc ma trận kề.

### Danh sách cạnh

Danh sách cạnh lưu từng cạnh dưới dạng cặp đỉnh đầu mút `(u, v)`. Với đồ thị có trọng số, mỗi bản ghi còn có trọng số `w`.

```python
edges = [
    (0, 1, 7),
    (0, 3, 4),
    (1, 2, 9),
    (2, 3, 2),
]
```

Nếu lưu thêm danh sách đỉnh hoặc biết trước miền chỉ số đỉnh, cấu trúc cần `O(V + E)` đơn vị lưu trữ. Duyệt tất cả cạnh mất `O(E)`. Tuy nhiên, muốn tìm tất cả hàng xóm của một đỉnh, ta có thể phải quét toàn bộ danh sách cạnh, tốn `O(E)` cho một lần truy vấn nếu chưa xây cấu trúc phụ.

### Danh sách kề

Danh sách kề lưu các hàng xóm của mỗi đỉnh. Với đồ thị có trọng số, mỗi phần tử kề chứa đỉnh đích và trọng số cạnh.

```python
adj = {
    0: [(1, 7), (3, 4)],
    1: [(0, 7), (2, 9)],
    2: [(1, 9), (3, 2)],
    3: [(0, 4), (2, 2)],
}
```

Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách kề của cả hai đầu mút. Vì vậy, tổng số mục kề là `2E`; với đồ thị có hướng, mỗi cạnh thường xuất hiện một lần ở danh sách của đỉnh xuất phát. Trong cả hai trường hợp, bộ nhớ có bậc `O(V + E)`.

Danh sách kề thuận tiện cho việc duyệt hàng xóm của một đỉnh. Tổng thời gian duyệt tất cả danh sách kề là `O(V + E)`, nếu mỗi mục kề được xử lý trong thời gian hằng số theo mô hình đang dùng.

### Ma trận kề

Ma trận kề dùng một ma trận `V × V`. Ô tại hàng `u`, cột `v` cho biết có cạnh từ `u` đến `v` hay không; với đồ thị có trọng số, ô có thể lưu trọng số hoặc một giá trị đánh dấu không có cạnh.

```text
       0  1  2  3
    0  -  7  -  4
    1  7  -  9  -
    2  -  9  -  2
    3  4  -  2  -
```

Ma trận cần `Θ(V²)` ô nhớ, kể cả khi đồ thị có rất ít cạnh. Kiểm tra trực tiếp xem hai đỉnh có nối với nhau hay không thường mất `O(1)`. Nhưng tìm tất cả hàng xóm của một đỉnh cần quét một hàng, mất `O(V)`.

| Biểu diễn | Bộ nhớ theo số đơn vị lưu trữ | Duyệt toàn bộ cạnh | Kiểm tra cạnh `(u, v)` |
|---|---:|---:|---:|
| Danh sách cạnh | `O(V + E)` nếu lưu cả miền đỉnh | `O(E)` | `O(E)` nếu phải quét danh sách |
| Danh sách kề | `O(V + E)` | `O(V + E)` | Phụ thuộc bậc của `u`, thường phải tìm trong danh sách kề |
| Ma trận kề | `O(V²)` | `O(V²)` nếu quét toàn ma trận | `O(1)` |

Các bậc trên mô tả số mục hoặc số ô, chưa tính số bit cần để mã hóa nhãn đỉnh và trọng số. Khi trọng số có độ dài khác nhau, cần mở rộng mô hình bộ nhớ.

## 3. Quy mô đồ thị ảnh hưởng đến thời gian thuật toán

Xét thuật toán duyệt theo chiều rộng (BFS). Với danh sách kề, mỗi đỉnh được đưa vào hàng đợi tối đa một lần và mỗi cạnh được xét một số lần hằng số. Do đó:

\[
T_{BFS}(V,E) = O(V + E)
\]

Với ma trận kề, khi xử lý một đỉnh, thuật toán phải quét cả hàng gồm `V` ô để tìm hàng xóm. Nếu duyệt toàn bộ đồ thị, tổng chi phí là `O(V²)`.

Sự khác biệt thể hiện rõ khi đồ thị thưa. Nếu `E = O(V)`, BFS trên danh sách kề có chi phí `O(V)`, trong khi quét ma trận vẫn cần `O(V²)` ô. Với đồ thị dày có `E = Θ(V²)`, hai cách biểu diễn có thể dẫn đến bậc thời gian tương đương cho việc duyệt toàn bộ, dù mức sử dụng bộ nhớ và chi phí truy cập cụ thể vẫn khác nhau.

Một số thuật toán khác cũng phụ thuộc đồng thời vào `V` và `E`. Chẳng hạn, Dijkstra dùng hàng đợi ưu tiên dạng heap nhị phân và danh sách kề thường được mô tả với cận `O((V + E) log V)` trong mô hình mà thao tác trên khóa có chi phí hằng số. Nếu thay đổi biểu diễn đồ thị hoặc cấu trúc hàng đợi, công thức thời gian có thể thay đổi. Vì vậy, khi nêu độ phức tạp cần ghi rõ thuật toán và cấu trúc dữ liệu được giả định.

## 4. Trọng số cạnh cần được mô tả bằng độ dài mã hóa

Trong đồ thị có trọng số, mỗi cạnh có thể mang một số như khoảng cách, thời gian, dung lượng hoặc chi phí. Nếu tất cả trọng số là số nguyên không âm nằm trong một miền cố định, chẳng hạn vừa trong một từ máy, mô hình RAM thường xem phép so sánh và cộng trọng số là thao tác `O(1)`.

Nhưng nếu trọng số có thể là số nguyên rất lớn, chi phí số học phụ thuộc số bit cần để biểu diễn chúng. Gọi `b_e` là số bit dùng để mã hóa trọng số của cạnh `e`. Tổng độ dài mã hóa trọng số là:

\[
W = \sum_{e \in E} b_e
\]

Nếu mọi trọng số đều có độ dài không quá `b` bit thì `W = O(Eb)`. Một thuật toán có thể chỉ thực hiện `O(E)` phép cộng trọng số, nhưng nếu mỗi phép cộng xử lý số có hàng nghìn bit thì tổng số thao tác bit lớn hơn nhiều so với mô hình coi mỗi phép cộng là một đơn vị.

### Chi phí cộng và so sánh số nguyên lớn

Với hai số nguyên có tối đa `b` bit, phép cộng thông thường cần `O(b)` thao tác bit. So sánh cũng có thể cần kiểm tra đến `O(b)` bit trong trường hợp xấu nhất. Vì vậy, nếu một thuật toán thực hiện `K` phép cộng hoặc so sánh trên các số có độ dài tối đa `b`, một cận đơn giản cho phần số học là `O(Kb)` thao tác bit.

Trong bài toán đường đi ngắn nhất với trọng số không âm, một đường đi đơn có nhiều nhất `V - 1` cạnh. Nếu mỗi trọng số có tối đa `b` bit, tổng trọng số trên một đường đi có thể cần đến khoảng `b + ⌈log₂ V⌉` bit. Vì vậy, ngay cả khi từng trọng số vừa trong một từ máy, tổng đường đi có thể cần nhiều bit hơn. Mô hình RAM cần kiểm tra giới hạn từ máy; mô hình bit cần tính độ dài số trung gian.

Với trọng số âm, độ lớn của tổng có thể tăng theo số cạnh tương tự; điều quan trọng là xét số bit cần biểu diễn giá trị tuyệt đối và dấu. Với số hữu tỉ, cần tính độ dài mã hóa của cả tử số và mẫu số. Số thực tùy ý không có biểu diễn hữu hạn nói chung, nên phân tích thực tế thường giả định số dấu phẩy động có độ chính xác cố định hoặc một dạng mã hóa hữu hạn khác.

## 5. Kích thước đầu vào theo mô hình từ máy và mô hình bit

Trong mô hình từ máy (word-RAM), một từ có độ rộng cố định theo tham số máy và có thể chứa một nhãn đỉnh hoặc trọng số nếu các giá trị vừa trong từ đó. Khi giả định này phù hợp, số mục lưu trữ thường được mô tả bằng `O(V + E)` cho danh sách kề hoặc danh sách cạnh.

Trong mô hình bit, ta đếm số bit trong biểu diễn đầu vào. Nếu nhãn đỉnh là số nguyên trong khoảng `0` đến `V - 1`, mỗi nhãn cần khoảng `⌈log₂ V⌉` bit. Với danh sách cạnh có trọng số, mỗi cạnh cần mã hóa hai đầu mút và trọng số. Bỏ qua một số chi tiết định dạng như dấu phân cách, độ dài đầu vào có dạng xấp xỉ:

\[
L_{input} = O(V \log V + E \log V + W)
\]

Trong đó `W` là tổng số bit mã hóa trọng số. Công thức giả định đỉnh được đánh số trong miền có kích thước `V`; nếu nhãn là chuỗi tùy ý, cần cộng độ dài mã hóa nhãn. Với danh sách kề, hệ số số lần lưu đầu mút có thể khác do cạnh vô hướng được lưu hai chiều, nhưng bậc tổng thể vẫn theo số mục kề và số bit của các giá trị được lưu.

Với ma trận kề, nếu mỗi ô chỉ là một bit biểu thị có hoặc không có cạnh, ma trận cần `Θ(V²)` bit. Nếu mỗi ô lưu một trọng số có độ dài tối đa `b` bit hoặc một giá trị đánh dấu, dung lượng có thể lên đến `Θ(V² b)` bit theo mô hình đơn giản. Cách nén ma trận hoặc dùng kiểu số cố định có thể thay đổi hằng số và cách tính thực tế.

Đầu vào còn phải chứa thông tin cho các đỉnh cô lập và cấu trúc phân tách bản ghi. Vì vậy, khi tính kích thước chính xác của tệp dữ liệu, cần tính cả cách mã hóa số lượng đỉnh, số cạnh, nhãn và dấu phân cách, thay vì chỉ nhân số cạnh với số trường.

## 6. Ví dụ: cùng cấu trúc, trọng số có độ dài khác nhau

Giả sử hai đồ thị đều có `V = 1.000` đỉnh và `E = 3.000` cạnh, được lưu bằng danh sách cạnh. Đồ thị thứ nhất dùng trọng số nguyên 16 bit; đồ thị thứ hai dùng trọng số nguyên có thể dài tới 4.096 bit.

Nếu chỉ đếm số đỉnh và số cạnh, hai đầu vào có cùng quy mô cấu trúc. Một thuật toán duyệt cạnh sẽ xét cùng số lượng bản ghi. Nhưng trong mô hình bit, đọc, sao chép, so sánh và cộng trọng số ở đồ thị thứ hai có thể tốn nhiều thao tác hơn đáng kể. Kích thước tệp cũng lớn hơn vì mỗi trọng số chiếm nhiều bit hơn.

Điều này không có nghĩa mọi thuật toán trên đồ thị thứ hai đều chậm hơn theo đúng tỷ lệ `4096/16`. Có thể thuật toán chỉ lưu trọng số mà không thực hiện phép toán trên chúng, hoặc runtime dùng biểu diễn và cache riêng. Kết luận chính xác cần dựa vào thao tác thực sự và mô hình máy được chọn. Ví dụ chỉ ra rằng `V` và `E` mô tả cấu trúc, còn độ dài trọng số mô tả thêm chi phí biểu diễn và xử lý giá trị.

## 7. Đọc và lưu đồ thị cũng có chi phí

Khi đầu vào được lưu trong tệp, thuật toán cần đọc dữ liệu trước khi xử lý. Nếu mỗi cạnh có hai đầu mút và một trọng số, số byte phải đọc phụ thuộc số cạnh và độ dài mã hóa các trường. Trong mô hình I/O, có thể đếm số khối kích thước `B` được truyền thay vì chỉ đếm số phép tính CPU.

Ví dụ, đọc tuần tự một danh sách cạnh có `E` bản ghi thường cần thời gian tuyến tính theo kích thước dữ liệu đầu vào và khoảng `Θ(L_input / B)` lần truyền khối trong mô hình I/O lý tưởng. Nếu dữ liệu được lưu rời rạc hoặc thuật toán truy cập các phần không liên tiếp, số lần truyền khối có thể tăng.

Việc chuyển từ danh sách cạnh sang danh sách kề cũng cần thời gian và bộ nhớ. Nếu xây danh sách kề từ `E` bản ghi, cần khởi tạo cấu trúc cho `V` đỉnh và thêm các mục kề tương ứng, thường tốn `O(V + E)` thời gian và bộ nhớ theo mô hình từ máy. Nếu chỉ thực hiện một truy vấn trên đồ thị, chi phí chuyển đổi có thể không đáng; nếu chạy nhiều thuật toán trên cùng đồ thị, chi phí xây dựng có thể được chia sẻ.

## 8. Cách chọn tham số cho bài toán cụ thể

Khi phân tích thuật toán đồ thị, hãy ghi rõ những đại lượng cần thiết:

1. **Số đỉnh `V`:** bao gồm cả đỉnh cô lập và các đỉnh không xuất hiện ở đầu mút cạnh nếu chúng vẫn thuộc đồ thị.
2. **Số cạnh `E`:** nêu rõ đồ thị có hướng hay vô hướng, có khuyên hoặc cạnh song song không, và cách đếm cạnh vô hướng.
3. **Độ dài trọng số:** dùng `b` nếu mọi trọng số có tối đa `b` bit, hoặc dùng `W` nếu cần tổng số bit của toàn bộ trọng số.
4. **Cách biểu diễn:** danh sách cạnh, danh sách kề, ma trận kề hoặc cấu trúc khác.
5. **Mô hình chi phí:** word-RAM, mô hình bit, mô hình I/O hay mô hình có xét bộ nhớ đệm và giao tiếp.
6. **Loại thao tác:** duyệt đỉnh, duyệt cạnh, so sánh trọng số, cộng trọng số, cấp phát hoặc truyền dữ liệu.

Sau đó biểu diễn chi phí bằng các tham số đã chọn, chẳng hạn `T(V, E)` cho thuật toán duyệt cấu trúc, hoặc `T(V, E, W)` khi chi phí mã hóa và số học trọng số cần được tính đến. Không nên tự động thay mọi tham số bằng `n`; chỉ có thể rút gọn khi nêu rõ quan hệ giữa chúng. Ví dụ, với đồ thị dày `E = Θ(V²)`, biểu thức `O(V + E)` có thể rút gọn thành `O(V²)`, nhưng kết luận này không đúng với mọi đồ thị.

## 9. Những lỗi thường gặp

- **Chỉ dùng số đỉnh:** bỏ qua số cạnh có thể làm đánh giá sai khối lượng công việc của thuật toán duyệt hoặc xử lý cạnh.
- **Bỏ qua đỉnh cô lập:** số cạnh không xác định đầy đủ số đỉnh và chi phí khởi tạo.
- **Mặc định đồ thị vô hướng và có hướng giống nhau:** số lần lưu cạnh và giới hạn số cạnh tối đa khác nhau.
- **Không nêu cách biểu diễn:** danh sách kề và ma trận kề có chi phí bộ nhớ, truy vấn và duyệt khác nhau.
- **Coi mọi trọng số là một từ máy:** giả định này không phù hợp nếu trọng số hoặc tổng đường đi có thể dài tùy ý.
- **Chỉ đếm phép tính:** đọc tệp, tạo danh sách kề, truyền dữ liệu và cấp phát bộ nhớ có thể chi phối chi phí thực tế.
- **Rút gọn `V` và `E` thiếu điều kiện:** chỉ được thay `E` bằng `Θ(V²)` khi bài toán hoặc lớp đồ thị bảo đảm đồ thị dày.

Một mô hình tốt cho thuật toán đồ thị bắt đầu bằng việc xác định cấu trúc `V` và `E`, sau đó bổ sung độ dài mã hóa của nhãn và trọng số khi cần. Nhờ đó, kết quả phân tích phản ánh cả lượng quan hệ trong đồ thị lẫn chi phí lưu trữ và xử lý các giá trị gắn với những quan hệ đó.
