# Phần tử cũ trong heap khi dùng cách thêm bản ghi mới

Trong nhiều thuật toán đồ thị, một đỉnh có thể nhận được một giá trị ưu tiên tốt hơn sau khi nó đã được đưa vào hàng đợi ưu tiên. Nếu cấu trúc heap không hỗ trợ thao tác cập nhật khóa (`decrease-key`) thuận tiện, ta có thể thêm một bản ghi mới chứa giá trị tốt hơn và để bản ghi cũ nằm lại trong heap. Cách làm này đơn giản, nhưng heap lúc đó có thể chứa nhiều bản ghi cho cùng một đỉnh.

Những bản ghi không còn phản ánh trạng thái mới nhất được gọi là **bản ghi cũ** hoặc **stale entries**. Thuật toán cần nhận diện và bỏ qua chúng khi lấy phần tử khỏi heap. Nếu không, nó có thể lặp lại công việc đã hoàn thành, làm tăng đáng kể thời gian chạy và bộ nhớ.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, cấu trúc dữ liệu và cách biểu diễn quyết định chi phí thao tác của thuật toán đồ thị. Bài này giải thích kỹ thuật thêm bản ghi mới thay cho `decrease-key`, cách phát hiện phần tử cũ bằng giá trị ưu tiên hoặc phiên bản, lý do phải bỏ qua bản ghi cũ trước khi duyệt cạnh, và ảnh hưởng đến tính đúng đắn, thời gian và bộ nhớ của Dijkstra.

## 1. Vì sao heap có thể chứa nhiều bản ghi cho một đỉnh?

Xét thuật toán Dijkstra tìm đường đi ngắn nhất từ đỉnh nguồn `s` trong đồ thị có trọng số cạnh không âm. Mảng `dist[v]` lưu khoảng cách tốt nhất đã biết từ `s` đến đỉnh `v`.

Khi tìm được đường đi tốt hơn đến `v`, ta cập nhật `dist[v]`. Nếu heap hỗ trợ `decrease-key`, ta có thể tìm bản ghi cũ của `v` và giảm khóa của nó. Nhưng nhiều thư viện heap chỉ cung cấp thao tác thêm (`push`) và lấy phần tử nhỏ nhất (`pop`), không cung cấp cách sửa khóa của một phần tử đang nằm bên trong heap.

Một giải pháp là:

1. Cập nhật `dist[v]` bằng khoảng cách tốt hơn.
2. Thêm một bản ghi mới `(dist[v], v)` vào heap.
3. Để bản ghi cũ nguyên vị trí trong heap.
4. Khi một bản ghi được lấy ra, kiểm tra xem nó còn khớp với trạng thái hiện tại của `v` hay không.

Đây là kỹ thuật **lazy deletion** (xóa lười): không tìm và xóa ngay bản ghi cũ, mà đánh dấu nó là không còn hiệu lực về mặt logic và bỏ qua khi nó được lấy ra.

## 2. Ví dụ tạo ra bản ghi cũ

Xét đồ thị có các cạnh có hướng:

```text
s --10--> a
|
1
v
b --2--> a
```

Từ nguồn `s`, ban đầu ta có `dist[s]=0`, còn các khoảng cách khác là vô cùng. Dùng min-heap lưu cặp `(khoảng cách, đỉnh)`.

**Bước 1:** Lấy `(0,s)` ra khỏi heap. Từ `s`, thuật toán phát hiện:

- Đường trực tiếp đến `a` có độ dài `10`: đặt `dist[a]=10`, thêm `(10,a)`.
- Đường đến `b` có độ dài `1`: đặt `dist[b]=1`, thêm `(1,b)`.

Heap chứa `(1,b)` và `(10,a)`.

**Bước 2:** Lấy `(1,b)` ra. Qua cạnh `b → a` có trọng số `2`, ta tìm được đường đến `a` dài `1+2=3`, tốt hơn `10`. Cập nhật `dist[a]=3` và thêm bản ghi `(3,a)`.

Heap lúc này chứa cả `(3,a)` và `(10,a)`. Bản ghi `(10,a)` là bản ghi cũ: nó vẫn nằm trong heap, nhưng khoảng cách hiện tại của `a` đã là `3`.

**Bước 3:** Heap lấy `(3,a)` ra trước. Đây là bản ghi hợp lệ và thuật toán xử lý các cạnh đi ra từ `a`.

**Bước 4:** Đến lúc `(10,a)` được lấy ra, thuật toán nhận thấy nó không còn đại diện cho khoảng cách hiện tại của `a`, nên bỏ qua mà không quét lại các cạnh đi ra.

Ví dụ cho thấy một đỉnh có thể xuất hiện nhiều lần trong heap, nhưng chỉ bản ghi mới nhất được phép kích hoạt bước mở rộng đỉnh.

## 3. Kiểm tra bản ghi cũ bằng khoảng cách hiện tại

Với Dijkstra, một cách phổ biến là lưu `(d,v)` trong heap và so sánh `d` với `dist[v]` khi lấy ra:

```python
d, u = heappop(heap)
if d != dist[u]:
    continue  # bản ghi cũ
```

Khi một đường đi tốt hơn được tìm thấy, `dist[u]` giảm nghiêm ngặt và một bản ghi mới được thêm. Bản ghi cũ giữ giá trị khoảng cách trước đó, nên không còn bằng `dist[u]`.

Điều kiện kiểm tra phải đặt **trước khi duyệt danh sách kề**. Nếu chỉ kiểm tra sau khi quét cạnh, thuật toán vẫn thực hiện toàn bộ công việc thừa của bản ghi cũ.

Với số nguyên hoặc số hữu tỉ được biểu diễn chính xác, so sánh giá trị đã lưu thường đơn giản. Với số thực dấu phẩy động, bản ghi vẫn có thể so sánh trực tiếp với giá trị chính xác đã được lưu trong `dist` nếu chính giá trị được đẩy vào heap cũng chính là giá trị được gán cho `dist`. Tuy nhiên, nếu chương trình có nhiều quy tắc cập nhật, làm tròn hoặc ưu tiên phụ, bộ đếm phiên bản thường thể hiện tính hợp lệ rõ ràng hơn.

## 4. Kiểm tra bằng bộ đếm phiên bản

Một cách tổng quát là gắn cho mỗi đỉnh một số phiên bản (`version` hoặc `generation`). Mỗi khi trạng thái ưu tiên của đỉnh được cập nhật và một bản ghi mới được thêm, tăng phiên bản. Bản ghi trong heap lưu phiên bản tại thời điểm nó được tạo.

```python
dist = [INF] * n
version = [0] * n
dist[source] = 0
heap = [(0, version[source], source)]

while heap:
    d, saved_version, u = heappop(heap)

    if saved_version != version[u]:
        continue  # bản ghi đã bị phiên bản mới thay thế

    for v, weight in graph[u]:
        candidate = d + weight
        if candidate < dist[v]:
            dist[v] = candidate
            version[v] += 1
            heappush(heap, (candidate, version[v], v))
```

Ở đây `version[v]` là trạng thái có thẩm quyền. Bản ghi chỉ hợp lệ nếu phiên bản đã lưu bằng phiên bản hiện tại. Một lần cập nhật tạo phiên bản mới làm mọi bản ghi cũ của đỉnh đó mất hiệu lực, kể cả khi hai bản ghi có cùng giá trị ưu tiên do một chính sách cập nhật khác.

Với Dijkstra chuẩn, chỉ cập nhật khi `candidate < dist[v]`; không tạo bản ghi mới chỉ vì tìm được một đường đi có cùng độ dài. Nếu bài toán cần lưu nhiều đường đi ngắn nhất hoặc đếm số đường đi, phần xử lý trường hợp bằng nhau phải được thiết kế riêng, vì việc thay đổi phiên bản và dữ liệu tiền nhiệm có thể ảnh hưởng đến mục tiêu đó.

Trong Python, tuple heap sẽ dùng các trường tiếp theo để phá hòa khi hai khoảng cách bằng nhau. Ví dụ trên dùng số nguyên `v`, nên có thể so sánh. Nếu định danh đỉnh là đối tượng không so sánh được, thêm một bộ đếm tăng đơn điệu vào tuple để tránh heap phải so sánh trực tiếp các đối tượng đỉnh.

## 5. Vì sao phải bỏ qua bản ghi cũ trước khi quét cạnh?

Giả sử đỉnh `u` có `deg⁺(u)` cạnh đi ra. Một bản ghi hợp lệ của `u` cần quét các cạnh đó để thử cải thiện khoảng cách các đỉnh kề. Nhưng nếu bản ghi cũ của `u` cũng quét lại danh sách kề, cùng một nhóm cạnh có thể bị xử lý nhiều lần.

Trong Dijkstra với trọng số không âm và chỉ cập nhật khi tìm được khoảng cách nhỏ hơn, bản ghi cũ không thể tạo ra đường đi tốt hơn bản ghi hiện tại: khoảng cách cũ lớn hơn hoặc bằng khoảng cách mới nhất, nên cộng cùng trọng số cạnh vẫn cho ứng viên không tốt hơn. Vì vậy, nó thường không làm thay đổi kết quả nếu vẫn chạy phép nới lỏng đúng cách; vấn đề là nó gây công việc dư thừa.

Chi phí dư thừa có thể lớn. Một đỉnh có thể được cải thiện nhiều lần trước khi bản ghi tốt nhất của nó được lấy ra. Nếu mỗi bản ghi cũ đều quét `deg⁺(u)` cạnh, số lần quét có thể tỷ lệ với số bản ghi cũ nhân với bậc ra của đỉnh. Trên một đồ thị có nhiều cạnh đi vào và đi ra từ cùng một đỉnh, phần công việc thừa có thể tăng rất nhanh.

Do đó, quy tắc triển khai là:

```python
d, u = heappop(heap)
if d != dist[u]:
    continue
# Chỉ từ đây mới duyệt graph[u]
for v, w in graph[u]:
    ...
```

Kiểm tra stale trước khi quét cạnh đảm bảo mỗi đỉnh chỉ mở rộng từ bản ghi hiện hành.

## 6. Tính đúng đắn trong Dijkstra

Dijkstra yêu cầu trọng số cạnh không âm. Khi một bản ghi hợp lệ `(d,u)` được lấy ra với khóa nhỏ nhất trong heap, `d` là khoảng cách ngắn nhất từ nguồn đến `u`. Đây là tính chất cốt lõi của thuật toán Dijkstra.

Trong cách thêm bản ghi mới:

1. `dist[u]` luôn giữ khoảng cách tốt nhất đã biết.
2. Mỗi lần tìm được khoảng cách nhỏ hơn, thuật toán cập nhật `dist[u]` và thêm bản ghi mang giá trị mới.
3. Bản ghi cũ có phiên bản khác hoặc khóa khác với trạng thái hiện tại, nên bị bỏ qua.
4. Chỉ bản ghi hợp lệ mới được dùng để quét các cạnh đi ra.

Vì heap lấy khóa nhỏ nhất trước, một bản ghi hợp lệ được lấy ra tuân theo lập luận tham lam chuẩn của Dijkstra. Việc để bản ghi cũ nằm trong heap không làm thay đổi tập khoảng cách chuẩn, miễn là bản ghi cũ bị nhận diện và bỏ qua trước khi mở rộng đỉnh.

Nếu đồ thị có cạnh trọng số âm, Dijkstra không còn được bảo đảm đúng. Kiểm tra stale chỉ xử lý bản ghi lỗi thời; nó không khắc phục hạn chế của thuật toán với trọng số âm. Khi có cạnh âm, cần chọn thuật toán phù hợp như Bellman–Ford hoặc thuật toán khác thỏa giả định của bài toán.

## 7. Phân tích số bản ghi được thêm vào heap

Gọi `n` là số đỉnh và `m` là số cạnh. Trong Dijkstra dùng danh sách kề:

- Mỗi đỉnh được mở rộng từ bản ghi hợp lệ nhiều nhất một lần trong điều kiện chuẩn của Dijkstra.
- Mỗi lần quét một cạnh có thể dẫn đến tối đa một lần nới lỏng thành công và một lần `push`.
- Vì có `m` cạnh, số bản ghi được thêm vào heap không vượt quá `m+1` (gồm bản ghi ban đầu của nguồn).
- Mỗi bản ghi được thêm cuối cùng sẽ được lấy ra hoặc còn trong heap khi thuật toán kết thúc.

Do đó, số thao tác heap là `O(m+1)` lần thêm và lấy ra; số phần tử heap có thể đạt `O(m+1)`. Với binary heap, mỗi thao tác thêm/lấy ra tốn `O(log(m+1))` trong cận tổng quát.

Tổng thời gian có thể viết:

\[
T(n,m)=O\big(n+m+(m+1)\log(m+1)\big)
=O\big(n+m\log(m+1)\big).
\]

Với đồ thị đơn, `m=O(n²)`, nên `log(m+1)=O(log n)` và thường viết gọn `O((n+m)log n)`. Với đa đồ thị có thể có số cạnh song song lớn hơn `n²`, giữ `log m` trong biểu thức sẽ chính xác hơn.

Đây là cận của cách triển khai lazy duplicate. Nó thường được trình bày cùng dạng `O((n+m)log n)` trong bối cảnh đồ thị đơn.

## 8. Bộ nhớ và so sánh với decrease-key

Khi dùng lazy deletion, heap có thể chứa nhiều bản ghi cho cùng một đỉnh. Trong trường hợp xấu, số bản ghi là `O(m)`, nên bộ nhớ của heap là `O(m)`. Mảng `dist`, `version` và cấu trúc phụ theo đỉnh dùng `O(n)`.

| Tiêu chí | Thêm bản ghi mới (lazy) | Heap có decrease-key |
|---|---|---|
| Cập nhật ưu tiên | Thêm một bản ghi mới | Sửa khóa của phần tử hiện có |
| Bản ghi cũ | Giữ trong heap rồi bỏ qua khi pop | Không tạo bản ghi trùng cho cùng đỉnh |
| Số phần tử heap | Có thể `O(m)` | Thường `O(n)` |
| Thời gian Dijkstra với binary heap | `O(n + m log(m+1))` tổng quát | `O((n+m)log n)` với heap định vị |
| Bộ nhớ phụ cho hàng đợi | `O(m)` | `O(n)` |
| Độ phức tạp triển khai | Đơn giản với `push`/`pop` | Cần định vị phần tử và cập nhật chỉ số heap |

Trong đồ thị đơn, hai cận thời gian thường cùng dạng tiệm cận `O((n+m)log n)`, nhưng bộ nhớ hàng đợi và hằng số thực tế khác nhau. Lazy deletion thường dễ cài đặt và có thể tận dụng heap thư viện có sẵn. Decrease-key kiểm soát số bản ghi tốt hơn, hữu ích khi bộ nhớ hạn chế hoặc số lần cập nhật lớn.

Không nên chỉ so sánh số lần `push`: lazy heap có thêm các lần `pop` bản ghi cũ. Cần tính cả số bản ghi tối đa, chiều cao heap và chi phí bỏ qua.

## 9. Trường hợp tổng quát ngoài Dijkstra

Kỹ thuật bản ghi có phiên bản không chỉ dùng trong thuật toán đường đi ngắn nhất. Nó hữu ích khi một đối tượng có thể được lên lịch nhiều lần với mức ưu tiên thay đổi, nhưng hàng đợi không hỗ trợ xóa hoặc cập nhật tại chỗ.

Ví dụ trong bộ lập lịch sự kiện:

- Mỗi sự kiện có thời điểm dự kiến và một mã phiên bản.
- Khi thời điểm sự kiện thay đổi, tăng phiên bản và thêm bản ghi mới.
- Khi lấy một sự kiện khỏi heap, so phiên bản trong bản ghi với phiên bản hiện tại của sự kiện.
- Nếu không khớp, bỏ qua vì đó là lịch cũ.

Mô hình chung:

```text
UPDATE(id, new_priority):
    current_version[id] += 1
    current_priority[id] = new_priority
    PUSH(heap, (new_priority, current_version[id], id))

POP_VALID():
    while heap is not empty:
        (priority, version, id) = POP_MIN(heap)
        if version == current_version[id]:
            return (priority, id)
    return EMPTY
```

Cách làm này phù hợp khi:

- Thao tác `push` và `pop` sẵn có, còn xóa tùy ý khó hoặc không được hỗ trợ.
- Số bản ghi cũ có thể được giới hạn hoặc chấp nhận trong ngân sách bộ nhớ.
- Có thể kiểm tra hiệu lực của bản ghi bằng phiên bản, cờ hủy hoặc so sánh với trạng thái chuẩn.

Nếu một đối tượng được cập nhật quá thường xuyên nhưng các bản ghi cũ có ưu tiên rất lớn, chúng có thể nằm lâu trong heap và làm heap phình to. Có thể cân nhắc xây dựng lại heap định kỳ từ các trạng thái còn hiệu lực, nhưng chi phí và ngưỡng tái tạo phải được phân tích riêng.

## 10. Những lỗi thường gặp

**Không kiểm tra bản ghi cũ.** Thuật toán có thể quét đi quét lại cùng danh sách kề hoặc xử lý một sự kiện đã bị thay thế.

**Kiểm tra sau khi mở rộng đỉnh.** Khi đó, công việc tốn kém đã xảy ra. Kiểm tra phải nằm ngay sau `pop` và trước khi duyệt cạnh.

**Chỉ so sánh đỉnh mà không so sánh trạng thái.** Hai bản ghi cùng đỉnh có thể mang khoảng cách hoặc phiên bản khác nhau. Cần kiểm tra khóa hoặc generation.

**Coi bản ghi cũ là lỗi của heap.** Heap vẫn hoạt động đúng theo thứ tự khóa tại thời điểm chèn; bản ghi chỉ lỗi thời so với trạng thái logic bên ngoài.

**Bỏ qua giới hạn bộ nhớ.** Số bản ghi có thể tăng đến `O(m)`, không nhất thiết chỉ `O(n)`.

**Dùng Dijkstra với cạnh âm.** Stale check không làm thuật toán Dijkstra đúng với trọng số âm.

**Cập nhật cả khi khoảng cách bằng nhau mà không có chính sách rõ ràng.** Điều này có thể tạo thêm bản ghi không cần thiết hoặc gây vấn đề khi lưu tiền nhiệm, đếm đường đi. Với bài toán chỉ cần khoảng cách, thường chỉ push khi cải thiện nghiêm ngặt.

**Dùng bộ đếm phiên bản không đồng bộ với push.** Mỗi bản ghi phải lưu đúng generation tương ứng với trạng thái mà nó đại diện.

## 11. Quy trình thiết kế và phân tích lazy deletion

Khi dùng heap bằng cách thêm bản ghi mới, hãy thực hiện các bước:

1. **Xác định trạng thái chuẩn:** ví dụ `dist[v]`, `priority[id]` hoặc `version[id]` là nguồn dữ liệu hiện hành.
2. **Định nghĩa bản ghi:** lưu khóa ưu tiên, định danh đối tượng và phiên bản hoặc snapshot cần thiết.
3. **Xác định lúc bản ghi mất hiệu lực:** khi ưu tiên được cải thiện, đối tượng bị hủy hoặc trạng thái mới thay thế trạng thái cũ.
4. **Kiểm tra ngay sau pop:** bỏ qua bản ghi không khớp trước khi thực hiện công việc mở rộng.
5. **Chỉ cập nhật theo quy tắc rõ ràng:** với Dijkstra, chỉ thêm bản ghi khi tìm được khoảng cách nhỏ hơn.
6. **Chứng minh tính đúng đắn:** xác nhận bản ghi hợp lệ được xử lý theo thứ tự ưu tiên cần thiết và giả định thuật toán được thỏa mãn.
7. **Đếm số lần push:** tìm giới hạn số bản ghi được tạo từ số cạnh, số sự kiện hoặc số lần cập nhật.
8. **Tính chi phí heap:** dùng kích thước heap tối đa để tính `log` cho push/pop; tính cả các bản ghi bị bỏ qua.
9. **Tính bộ nhớ:** gồm bản ghi đang chờ, mảng trạng thái chuẩn và dữ liệu phụ.
10. **Đánh giá nhu cầu decrease-key hoặc rebuild:** nếu số bản ghi cũ gây áp lực bộ nhớ, cân nhắc cấu trúc hỗ trợ cập nhật trực tiếp hoặc tái tạo heap.

Phần tử cũ trong heap là hệ quả có chủ đích của cách cập nhật lười: ta chấp nhận lưu nhiều snapshot để tránh tìm và sửa một phần tử đang nằm trong heap. Cách làm đúng cần một trạng thái chuẩn để kiểm tra hiệu lực, bỏ qua bản ghi cũ ngay sau khi lấy ra, và phân tích số bản ghi tối đa. Với Dijkstra, điều này cho phép dùng heap chỉ có `push`/`pop` mà vẫn giữ được tính đúng đắn trên đồ thị có trọng số không âm, đồng thời làm rõ đánh đổi giữa độ đơn giản, thời gian và bộ nhớ.
