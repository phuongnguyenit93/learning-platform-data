# Phân tích các nhóm ràng buộc và cơ hội lấy điểm từng phần

Trong một bài có điểm từng phần, bảng nhóm ràng buộc không chỉ mô tả dữ liệu kiểm thử. Nó còn chỉ ra những phiên bản nhỏ hơn của bài toán, những tính chất có thể khai thác và các mốc tiến bộ có thể đạt trong thời gian thi. Một lời giải chưa xử lý được toàn bộ dữ liệu vẫn có thể mang lại điểm nếu nó giải đúng những nhóm được quy định.

Muốn tận dụng cơ hội đó, bạn cần phân biệt ba việc: **thuật toán giải được miền dữ liệu nào**, **chương trình hiện tại thực sự xử lý được miền nào**, và **hệ thống chuyển kết quả kiểm thử thành điểm ra sao**. Ba việc này liên quan nhưng không đồng nhất. Một ý tưởng đúng cho dữ liệu nhỏ chưa có điểm cho đến khi được cài đặt, kiểm tra và nộp theo đúng thể lệ.

## 1. Trước hết, xác nhận bài có chấm điểm từng phần

Không phải mọi kỳ thi đều cho điểm khi lời giải chỉ đúng một số dữ liệu. Trong mô hình chỉ tính bài được chấp nhận hoàn toàn, vượt qua nhiều test nhưng thất bại ở một test vẫn có thể không làm tăng số bài đã giải.

Ở bài có điểm, những cách tổ chức thường gặp gồm:

- Mỗi test có một số điểm riêng.
- Các test được chia thành nhóm; phải vượt qua toàn bộ test của nhóm mới nhận điểm nhóm.
- Một nhóm chỉ được tính khi các nhóm phụ thuộc cũng đã đạt.
- Một bộ kiểm tra chấm chất lượng phương án thay vì chỉ đúng hoặc sai.

Bài học này tập trung vào các bài yêu cầu đáp án chính xác nhưng cho điểm theo nhóm ràng buộc. Khi đọc một đề cụ thể, cần xác nhận cơ chế đang được dùng, không suy ra chỉ từ việc đề có liệt kê các mức `n` khác nhau.

| Thông tin cần đọc | Câu hỏi cần trả lời |
| --- | --- |
| Điểm tối đa và trọng số nhóm | Mỗi nhóm đáng bao nhiêu điểm? |
| Điều kiện nhận điểm nhóm | Đúng một số test hay phải đúng tất cả? |
| Quan hệ phụ thuộc | Có cần đạt nhóm khác trước không? |
| Cách gộp các lần nộp | Lấy lần tốt nhất, lần cuối hay kết quả tốt nhất theo từng nhóm? |
| Thông tin phản hồi | Có biết nhóm nào sai, thời gian chạy hoặc test nào thất bại không? |
| Giới hạn số lần nộp và thời gian | Một bản thử nghiệm tốn những tài nguyên nào? |

## 2. Đọc điều kiện chung trước điều kiện từng nhóm

Mỗi nhóm được hiểu trên nền những ràng buộc chung của bài. Một dòng “nhóm 1: `n ≤ 20`” thường là điều kiện bổ sung, không phải thay thế tất cả các điều kiện khác.

Giả sử điều kiện chung nói đồ thị có hướng, trọng số có thể âm và `n ≤ 200000`. Nhóm 1 chỉ bổ sung `n ≤ 100`. Bạn không được vì dữ liệu nhỏ mà tự bỏ chiều cạnh hoặc giả định trọng số không âm.

Một cách ghi chép rõ ràng là:

```text
Miền chung D: tất cả đầu vào hợp lệ của bài.
Miền nhóm Dg: các đầu vào thuộc D và thỏa điều kiện bổ sung của nhóm g.
Miền lời giải A: các đầu vào mà thuật toán A được chứng minh đúng và đủ tài nguyên.
```

Để khẳng định thuật toán A giải được nhóm `g`, cần chứng minh mọi đầu vào của `Dg` đều nằm trong miền xử lý của A. Chỉ chạy được một ví dụ thuộc nhóm không đủ.

Ngoài giới hạn từng test, phải xem tổng kích thước mọi test trong một lần chạy. Thuật toán `O(n²)` có thể phù hợp với một test nhỏ nhưng không phù hợp nếu có rất nhiều test và không có cận tổng đủ chặt.

## 3. Phân biệt các kiểu nhóm ràng buộc

### 3.1. Các nhóm tăng dần về kích thước

Ví dụ:

```text
Nhóm 1: n ≤ 20.
Nhóm 2: n ≤ 2000.
Nhóm 3: không có ràng buộc bổ sung, với điều kiện chung n ≤ 200000.
```

Các miền này lồng nhau về kích thước. Lời giải tổng quát đúng và đủ nhanh thường xử lý được cả ba. Một lời giải vét cạn có thể chỉ đủ nhóm 1; lời giải bậc hai có thể đủ nhóm 2; lời giải gần tuyến tính có thể hướng tới toàn bộ bài.

Tuy nhiên, không thể chỉ nhìn `O(n²)` và một cận `n` để bảo đảm đạt thời gian. Phải xét số test, số phép toán trong mỗi bước, cấu trúc lưu trữ, ngôn ngữ và giới hạn thực thi.

### 3.2. Các nhóm có cấu trúc đặc biệt

Ví dụ:

```text
Nhóm 1: đồ thị là đường đi.
Nhóm 2: đồ thị là cây.
Nhóm 3: không có ràng buộc bổ sung.
```

Ở đây, cơ hội không chỉ đến từ dữ liệu nhỏ. Cấu trúc đặc biệt có thể làm thay đổi bản chất thuật toán. Đường đi có thể được biểu diễn như một dãy; cây cho phép phân tích theo cây con; đồ thị tổng quát có thể cần xử lý chu trình.

Một thuật toán nhanh cho đường đi không tự mở rộng thành thuật toán đúng cho cây. Phải xác định chính xác điều nào trong chứng minh cần mỗi đỉnh có nhiều nhất hai hàng xóm.

### 3.3. Các nhóm khác nhau theo nhiều tham số

Ví dụ, một nhóm có `n` nhỏ nhưng miền giá trị lớn, nhóm khác có `n` lớn nhưng tổng trọng lượng nhỏ. Hai nhóm này có thể không chứa nhau.

Khi đó, không nên lập danh sách “nhóm dễ đến nhóm khó” chỉ theo số thứ tự. Hãy lập bảng riêng cho từng tham số và từng tính chất. Một thuật toán theo số phần tử và một thuật toán theo miền giá trị có thể bổ sung cho nhau trong cùng chương trình.

### 3.4. Nhóm phụ thuộc và nhóm độc lập

Nếu nhóm B phụ thuộc nhóm A, việc vượt các test riêng của B có thể chưa đủ để nhận điểm B. Cần đọc cách hệ thống thực thi quan hệ đó.

Ngược lại, “độc lập về tính điểm” không nhất thiết có nghĩa các miền dữ liệu không giao nhau. Hai nhóm độc lập vẫn có thể cùng chứa đầu vào có `n` nhỏ và giá trị không âm; chúng chỉ không bị ràng buộc điểm theo một điều kiện phụ thuộc được nêu.

## 4. Biến bảng nhóm thành bản đồ thuật toán

Với mỗi hướng giải, hãy ghi bốn thông tin:

1. Điều kiện để thuật toán đúng.
2. Thời gian theo từng tham số.
3. Bộ nhớ cần dùng.
4. Nhóm nào được bao phủ đầy đủ.

Một bảng làm việc có thể như sau:

| Hướng giải | Điều kiện đúng | Thời gian | Bộ nhớ | Phạm vi dự kiến |
| --- | --- | --- | --- | --- |
| Liệt kê mọi tập con | Không cần cấu trúc bổ sung | Theo số tập con và cách tính tổng | Tùy cách duyệt | Nhóm có ít phần tử |
| Quy hoạch động theo tổng | Các giá trị và mục tiêu phù hợp mô hình trạng thái | `O(nW)` | `O(W)` | Nhóm có mục tiêu nhỏ |
| Công thức cho các giá trị bằng nhau | Mọi giá trị bằng nhau, dấu và ràng buộc phù hợp | Có thể `O(n)` để đọc và kiểm tra | Có thể rất nhỏ | Nhóm cấu trúc đặc biệt |
| Thuật toán tổng quát | Theo chứng minh riêng | Theo phân tích riêng | Theo cấu trúc lưu trữ | Toàn bộ bài nếu đủ giới hạn |

Bảng không thay thế chứng minh. Nó giúp tránh hai lỗi: cho rằng một thuật toán bao phủ nhóm mà nó chưa xử lý đúng, và bỏ qua một nhóm khác mà thuật toán thực ra đã xử lý được.

## 5. Ví dụ xuyên suốt: chọn tổng lớn nhất không vượt mục tiêu

### 5.1. Đề bài minh họa

Cho `n` số nguyên dương `a[0], a[1], ..., a[n - 1]` và số nguyên không âm `W`. Chọn một tập con các phần tử sao cho tổng không vượt quá `W` và tổng đó lớn nhất có thể. Mỗi vị trí chỉ được chọn nhiều nhất một lần. Được phép chọn tập rỗng, có tổng `0`.

Ràng buộc chung:

```text
1 ≤ n ≤ 40
0 ≤ W ≤ 10^12
1 ≤ a[i] ≤ 10^12
```

Ví dụ:

```text
n = 5, W = 12
a = [3, 8, 4, 5, 10]
Đáp án: 12
```

Có thể chọn `8 + 4` hoặc `3 + 4 + 5`. Bài chỉ yêu cầu in tổng tối ưu, không yêu cầu in các vị trí.

Giả sử bài tối đa `100` điểm, gồm bốn nhóm **độc lập về tính điểm**, mỗi nhóm chỉ được điểm khi vượt tất cả test của nhóm:

| Nhóm | Ràng buộc bổ sung | Điểm |
| --- | --- | --- |
| 1 | `n ≤ 20` | 20 |
| 2 | `W ≤ 200000` | 25 |
| 3 | Mọi `a[i]` bằng nhau | 15 |
| 4 | Không có ràng buộc bổ sung | 40 |

Đây là dữ liệu minh họa của bài học. Không áp dụng các trọng số hoặc luật gộp này cho một kỳ thi khác.

### 5.2. Nhận ra các tham số khác nhau

Nếu chỉ nhìn `n ≤ 40`, bạn có thể nghĩ ngay đến liệt kê tập con. Nhưng số tập con là:

```text
2^20 = 1048576
2^40 = 1099511627776
```

Cùng một dạng tăng trưởng, tăng gấp đôi số phần tử từ `20` lên `40` làm số trạng thái tăng hơn một triệu lần. Liệt kê toàn bộ tập con của `40` phần tử không phải sự mở rộng nhỏ của lời giải cho `20` phần tử.

Trong khi đó, nhóm 2 không giảm `n`, mà giảm `W`. Nó gợi ý một trục trạng thái khác: tổng có thể đạt, từ `0` đến `W`.

Nhóm 3 lại không giảm kích thước hay mục tiêu. Nó giảm sự đa dạng của các giá trị, làm cho bài chỉ còn quyết định số lượng phần tử được lấy.

## 6. Lời giải cho từng nhóm và lý do có thể nhận điểm

### 6.1. Nhóm 1: liệt kê mọi tập con

Với `n ≤ 20`, có thể duyệt chọn hoặc không chọn từng phần tử, duy trì tổng hiện tại và cập nhật tổng hợp lệ lớn nhất.

Một cách duyệt đệ quy có thể tạo `O(2^n)` nút theo cấp độ lớn nhất và dùng `O(n)` ngăn xếp, nếu cập nhật tổng trực tiếp theo nhánh. Nếu duyệt từng mặt nạ rồi tính lại tổng bằng cách quét mọi bit, thời gian là `O(n × 2^n)`.

Sự khác biệt này cần được ghi đúng. “Vét cạn tập con” chưa xác định đầy đủ chi phí của cách cài đặt.

Do các số đều dương, nếu một nhánh đã có tổng vượt `W`, thêm phần tử sẽ không làm tổng giảm. Có thể bỏ nhánh đó. Tuy nhiên, để đánh giá khả năng chạy trong trường hợp xấu, không nên dựa hoàn toàn vào việc cắt nhánh sẽ luôn loại được phần lớn trạng thái.

### 6.2. Nhóm 2: quy hoạch động theo tổng

Đặt `reachable[s]` cho biết có thể chọn một tập con từ các phần tử đã xử lý để có tổng đúng bằng `s` hay không.

Khởi tạo:

```text
reachable[0] = true
Các trạng thái khác = false
```

Khi xử lý phần tử có giá trị `x ≤ W`, cập nhật từ tổng lớn xuống tổng nhỏ:

```text
Với s chạy từ W xuống x:
    reachable[s] = reachable[s] hoặc reachable[s − x]
```

Chiều duyệt giảm bảo đảm mỗi phần tử chỉ được dùng một lần trong lượt cập nhật của nó. Nếu duyệt tăng, một phần tử có thể bị tái sử dụng ngay trong cùng lượt, làm biến bài toán thành một mô hình khác.

Các phần tử lớn hơn `W` có thể bỏ qua vì đều dương, nên không thể nằm trong tập con có tổng không vượt `W`.

Sau khi xử lý hết, tìm tổng lớn nhất `s ≤ W` có `reachable[s] = true`. Thời gian `O(nW)`, bộ nhớ `O(W)`. Với nhóm minh họa, `nW` không vượt `40 × 200000 = 8000000` lượt theo cận thô; vẫn cần tính chi phí triển khai và giới hạn thực tế.

Không thể cấp phát cùng mảng đó cho `W = 10^12`. Việc thuật toán đúng về toán học không có nghĩa biểu diễn trạng thái khả thi cho mọi ràng buộc.

### 6.3. Nhóm 3: mọi phần tử bằng nhau

Gọi giá trị chung là `x > 0`. Chọn `k` phần tử bất kỳ tạo tổng `kx`. Số phần tử tối đa có thể chọn là:

```text
k = min(n, floor(W / x))
Đáp án = k × x
```

Mọi tập con có cùng số phần tử đều có cùng tổng, nên không cần thử từng cách chọn vị trí. Đây là lời giải dựa trên cấu trúc, không phải giảm kích thước dữ liệu.

Chương trình vẫn cần đọc đủ đầu vào. Nếu muốn dùng nhánh này trong một lời giải tổng hợp mà không biết test thuộc nhóm nào, cần kiểm tra tất cả phần tử có bằng nhau hay không.

### 6.4. Hướng giải toàn bộ: chia đôi tập phần tử

Chia dãy thành hai nửa, mỗi nửa có không quá `20` phần tử. Liệt kê các tổng tập con của từng nửa. Với mỗi tổng bên trái `L ≤ W`, tìm tổng lớn nhất bên phải không vượt `W - L`.

Nếu sắp xếp danh sách tổng bên phải, có thể tìm giá trị phù hợp bằng tìm kiếm nhị phân. Hướng này thường được gọi là chia đôi để gặp nhau.

Với hai nửa cân bằng, số tổng của mỗi nửa là cỡ `2^(n/2)`, thay vì `2^n` tổng của toàn dãy. Nếu việc sinh tổng được cài hiệu quả, sắp xếp một phía và tìm kiếm cho phía còn lại cho thời gian cỡ `O(2^(n/2) × n)` và bộ nhớ cỡ `O(2^(n/2))`.

Cần tính bộ nhớ cụ thể: một triệu tổng 64 bit cần khoảng 8 triệu byte cho vùng phần tử, chưa kể dung lượng dự trữ và cấu trúc phụ. Giữ hai danh sách, các bản sao hoặc bộ nhớ sắp xếp có thể làm mức dùng tăng thêm.

Trong ví dụ này, hướng tổng quát cũng xử lý được ba nhóm đầu nếu được cài đúng và chạy đủ nhanh. Vì vậy, các nhánh riêng có thể phục vụ mốc điểm an toàn hoặc học tập; không nhất thiết là cấu trúc cuối cùng tốt nhất nếu đã hoàn thành lời giải toàn bộ.

## 7. Gộp các lời giải thành một chương trình

Hệ thống thường không truyền một biến cho biết “đây là nhóm 2”. Chương trình phải chọn nhánh dựa trên dữ liệu quan sát được, hoặc dùng một thuật toán xử lý đồng thời nhiều nhóm.

Với ví dụ trên, một bản hướng tới ba nhóm đầu có thể tổ chức như sau:

```text
Đọc toàn bộ dữ liệu.
Nếu tất cả phần tử bằng nhau:
    Dùng công thức của nhóm 3.
Ngược lại, nếu W ≤ 200000:
    Dùng quy hoạch động theo tổng.
Ngược lại, nếu n ≤ 20:
    Liệt kê tập con.
Ngược lại:
    Chưa có thuật toán bảo đảm đúng tối ưu cho miền này.
```

Các miền có thể giao nhau. Thứ tự nhánh không làm mất điểm nếu mỗi nhánh được chọn đều giải đúng mọi đầu vào thỏa điều kiện nhánh. Ví dụ, dữ liệu vừa có `n ≤ 20` vừa có `W ≤ 200000` có thể được xử lý bằng một trong hai cách đã chứng minh.

Điều quan trọng là không chọn một nhánh chỉ vì nó “có vẻ giống nhóm”. Muốn dùng công thức mọi phần tử bằng nhau, phải kiểm tra tính bằng nhau, không chỉ nhìn hai phần tử đầu.

### Nhánh chưa giải được phải được hiểu trung thực

Nếu ở nhánh cuối bạn in `0`, đó là tổng của một tập con hợp lệ, nhưng **chưa chắc là tổng tối ưu**, nên có thể bị chấm sai đáp án. Bài này yêu cầu tối ưu chính xác, không tự cho điểm dựa trên việc tạo ra một tổng gần đúng.

Việc in một giá trị mặc định không tạo ra bảo đảm điểm cho nhóm chưa giải. Mục tiêu của bản một phần là giữ đúng các miền đã có chứng minh, đồng thời nhận rõ miền còn thiếu.

Nếu mọi test của các nhóm 1, 2, 3 đều được xử lý đúng và đủ tài nguyên, bản này hướng tới `20 + 25 + 15 = 60` điểm theo luật minh họa. Không thể suy thêm `40` điểm của nhóm 4 chỉ vì một số test của nhóm 4 tình cờ rơi vào nhánh đã hỗ trợ; nhóm 4 yêu cầu vượt toàn bộ test của nó.

## 8. Điểm của một lần nộp và điểm cuối cùng của bài

Giả sử nhóm có trọng số `w[g]`, và một lần nộp nhận điểm theo kiểu vượt toàn bộ nhóm. Có thể mô tả điểm một lần nộp `r` bằng:

```text
score[r] = tổng w[g] của những nhóm mà lần nộp r đạt đủ điều kiện nhận điểm
```

Điểm cuối của bài còn phụ thuộc quy tắc gộp.

### 8.1. Lấy lần nộp có tổng điểm tốt nhất

Giả sử:

- Lần X đạt nhóm 1 và 2: `45` điểm.
- Lần Y đạt nhóm 1 và 3: `35` điểm.

Nếu lấy tổng điểm tốt nhất của một lần nộp, kết quả là `45`, không phải `60`. Hai chương trình riêng biệt chưa được tự động gộp thành chương trình giải cả ba nhóm.

Muốn đạt `60` theo cơ chế này, bạn cần một lần nộp xử lý đúng đồng thời các nhóm tương ứng, chẳng hạn bằng cách gộp các nhánh đúng trong cùng chương trình.

### 8.2. Lấy kết quả tốt nhất theo từng nhóm

Nếu thể lệ cho phép giữ thành tích tốt nhất của từng nhóm qua nhiều lần nộp, X và Y ở trên có thể cùng đóng góp để đạt `60` điểm. Chỉ được áp dụng cách tính đó khi luật nêu rõ.

### 8.3. Chỉ tính lần cuối hoặc lần được chọn

Nếu tính lần cuối, một bản thử mới có thể làm giảm điểm cuối so với bản trước. Nếu được chọn một lần nộp để chấm, bạn phải hoàn tất thao tác chọn đúng theo thể lệ.

Ngay cả khi giữ điểm tốt nhất, vẫn nên lưu bản ổn định cục bộ để truy vết và tái sử dụng. Điểm đã được giữ trên hệ thống không thay thế việc biết chính xác mã nào đã tạo ra nó.

## 9. Ưu tiên nhóm nào khi thời gian có hạn?

Không phải luôn chọn nhóm nhiều điểm nhất trước, cũng không phải luôn chọn nhóm đánh số đầu tiên. Hãy cân nhắc:

- Số điểm **bổ sung** mà hướng đó tạo ra so với bản hiện có.
- Thời gian cần để tìm ý tưởng, cài đặt và kiểm thử.
- Mức độ chắc chắn của lập luận và mức quen thuộc với kỹ thuật.
- Khả năng dùng hướng đó làm bước đệm cho lời giải toàn bộ.
- Nguy cơ làm hỏng các nhóm đang giải đúng khi tích hợp.
- Thời gian và số lần nộp còn lại.

Điểm bổ sung cần được tính theo độ bao phủ, không cộng lặp. Nếu bạn đã có một thuật toán giải cả nhóm 1 và 2, việc viết một thuật toán khác chỉ giải nhóm 1 không tự thêm `20` điểm.

Một cách ước lượng thô là so lợi ích điểm bổ sung với thời gian và độ tin cậy của việc hoàn thành. Không cần biến nó thành một con số chính xác giả tạo. Nhận định như “công thức nhóm bằng nhau mất ít thời gian và có chứng minh ngắn” thường đã đủ giúp quyết định.

Cũng có lúc bỏ một bản một phần để làm thẳng thuật toán tổng quát là hợp lý. Ví dụ, nếu bạn đã nắm rõ cách chia đôi và còn đủ thời gian kiểm tra, một lời giải chung có thể đơn giản hơn việc duy trì ba nhánh khác nhau.

## 10. Kiểm thử theo từng nhóm và tại giao điểm

Một bản nhiều nhánh có thêm một nguồn lỗi: chọn sai thuật toán dù từng thuật toán riêng có vẻ đúng.

Nên có dữ liệu cho ba loại vùng:

1. Chỉ một nhánh đặc biệt phù hợp.
2. Nhiều nhánh đều phù hợp.
3. Không có nhánh một phần nào phù hợp, để nhận biết rõ giới hạn hiện tại.

Với ví dụ tổng tập con, các ca kiểm tra hữu ích gồm:

| Ca | Điều cần kiểm tra |
| --- | --- |
| `n = 1`, `a[0] > W` | Tập rỗng cho đáp án `0` |
| `W = 0`, mọi số dương | Không chọn phần tử nào |
| Mọi số bằng nhau, `W < a[0]` | Công thức không tạo số lượng âm hoặc vượt giới hạn |
| Mọi số bằng nhau, `W` rất lớn | Số phần tử chọn không vượt `n` |
| `W = 200000` | Biên cuối của nhánh quy hoạch động |
| `W = 200001`, `n = 20` | Chuyển sang nhánh phù hợp tiếp theo |
| Nhiều phần tử trùng nhưng không phải tất cả bằng nhau | Không chọn nhầm công thức nhóm 3 |
| Một phần tử lớn hơn `W` trong nhánh DP | Không đánh chỉ số vượt mảng hoặc dùng phần tử không thể chọn |
| Tổng tối ưu lớn hơn số nguyên 32 bit | Dùng kiểu đủ rộng ở đáp án và trung gian |

Đối với các ca nhỏ nằm trong giao điểm, chạy cả hai thuật toán để đối chiếu rất có ích. Ví dụ, so quy hoạch động với liệt kê tập con trên nhiều dãy nhỏ. Nếu kết quả khác nhau, giữ lại đầu vào để phân tích.

Đừng chỉ kiểm tra đầu ra. Một bản có thể đúng kết quả trên ca nhỏ nhưng cấp phát mảng theo `W` trước khi kiểm tra `W` có nhỏ hay không. Khi `W = 10^12`, chương trình đã thất bại trước khi đến đúng nhánh. Điều kiện chọn nhánh phải có trước các cấp phát hoặc phép chuyển kiểu chỉ hợp lệ trong nhánh đó.

## 11. Đọc phản hồi nhóm để cải thiện lời giải

Nếu hệ thống cho biết nhóm nào đạt, hãy dùng thông tin đó để tạo giả thuyết thay vì sửa ngẫu nhiên.

Ví dụ:

- Nhóm nhỏ đạt, nhóm lớn TLE: kiểm tra độ phức tạp và trường hợp xấu.
- Nhóm `W` nhỏ sai nhưng nhóm mọi giá trị bằng nhau đạt: xem trạng thái DP, chiều cập nhật và điều kiện bỏ phần tử quá lớn.
- Từng nhánh chạy riêng đúng nhưng bản gộp sai: kiểm tra điều kiện chọn nhánh, kiểu dữ liệu và trạng thái dùng chung.
- Các nhóm đầu đạt nhưng nhóm tổng quát WA: xem lại những tiền đề chỉ đúng cho nhóm đặc biệt.
- Một nhóm nhiều test chỉ đạt khi chạy từng test riêng: kiểm tra đặt lại dữ liệu giữa các test.

Không nên suy ra quá nhiều từ điểm số đơn lẻ. Cùng mất một nhóm có thể do lỗi thuật toán, lỗi cài đặt, vượt thời gian hoặc vượt bộ nhớ. Nếu phản hồi không chỉ rõ nguyên nhân, cần tạo các ca cục bộ để phân biệt.

Cũng không nên điều chỉnh chương trình chỉ để khớp một mẫu điểm vừa thấy. Mỗi lần sửa cần hướng tới một miền dữ liệu và một lập luận đúng, vì test ẩn có thể chứa trường hợp bạn chưa gặp.

## 12. Từ lời giải một phần đến lời giải toàn bộ

Lời giải một phần có thể làm nền cho việc học nếu bạn tổng kết được điều còn thiếu.

Với ví dụ xuyên suốt:

- Liệt kê toàn bộ cho thấy bản chất chọn hoặc không chọn từng phần tử.
- DP theo tổng cho thấy cách gộp nhiều lựa chọn thành cùng một trạng thái tổng.
- Trường hợp bằng nhau cho thấy danh tính phần tử không còn quan trọng đối với tổng khi chỉ cần số lượng chọn.
- Chia đôi cho thấy có thể chia không gian lựa chọn thành hai phần rồi ghép kết quả hiệu quả hơn.

Sau buổi thi, hãy tự hỏi vì sao mỗi cách dừng ở một giới hạn. DP không dùng được cho `W` lớn vì số trạng thái, không phải vì nó sai về tính đúng. Liệt kê tập con không đủ cho `n = 40` vì số lượng tổ hợp, không phải vì dữ liệu chứa số lớn. Phân biệt hai nguyên nhân giúp tìm đúng hướng cải thiện.

Khi hoàn thiện lời giải toàn bộ, nên chạy lại các ca đã dùng cho lời giải một phần. Chúng vẫn là bằng chứng quan trọng về điều kiện biên. Nếu thuật toán chung đã đủ tốt, có thể bỏ các nhánh không còn cần thiết để giảm độ phức tạp cài đặt, nhưng chỉ sau khi xác nhận phạm vi xử lý và tài nguyên.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa cách nghĩ |
| --- | --- |
| Vượt một nửa số test là được nửa điểm | Điểm phụ thuộc trọng số, quy tắc nhóm và quan hệ phụ thuộc |
| Nhóm trước luôn dễ hơn nhóm sau | So theo tham số và cấu trúc, không chỉ số thứ tự |
| Điều kiện của một nhóm áp dụng cho toàn bài | Đánh dấu rõ phạm vi từng bảo đảm |
| Hai lần nộp đạt hai nhóm tự gộp thành tổng điểm | Kiểm tra luật gộp các lần nộp |
| Thuật toán đúng là đủ nhận điểm | Cần đủ thời gian, bộ nhớ, giao diện và cài đặt đúng |
| Có thể nhận biết nhóm từ ví dụ mẫu | Chọn nhánh bằng thuộc tính thật của dữ liệu |
| In một phương án hợp lệ sẽ được điểm ở bài tối ưu chính xác | Phải tạo đúng giá trị tối ưu trừ khi đề quy định chấm chất lượng |
| Đạt một phần điểm là đã hiểu xong bài | Ghi rõ miền đã giải và nguyên nhân phần còn thiếu |

## 14. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Độ bao phủ.** Một bài có nhóm A `n ≤ 100`, nhóm B `W ≤ 1000` và nhóm C không có điều kiện bổ sung. Hai nhóm A và B có nhất thiết lồng nhau không? Cần thông tin gì để khẳng định một thuật toán `O(nW)` giải được nhóm B?

**Bài 2 — Tính điểm.** Dùng bảng điểm ở mục 5. Lần X đạt nhóm 1 và 2, lần Y đạt nhóm 2 và 3. Điểm cuối là bao nhiêu nếu lấy tổng điểm tốt nhất của một lần nộp? Nếu lấy tốt nhất theo từng nhóm thì sao? Không có lần nào đạt nhóm 4.

**Bài 3 — Chọn nhánh.** Trong bài tổng tập con, một chương trình dùng công thức nhóm 3 khi `a[0] == a[1]`. Vì sao điều kiện này chưa đủ? Hãy tạo một đầu vào hợp lệ nhỏ làm lộ vấn đề.

**Bài 4 — Chiều cập nhật.** Với `W = 6` và chỉ một phần tử `3`, DP tập con cập nhật `s` theo chiều tăng có thể đánh dấu tổng `6`. Vì sao đó là lỗi? Tổng tối ưu đúng bằng bao nhiêu?

**Bài 5 — Điểm bổ sung.** Bạn đã có bản chắc chắn đạt nhóm 1 và 2, tổng `45` điểm. Viết lại một thuật toán khác chỉ giải nhóm 1 có tự tăng điểm không? Hướng nào trong ví dụ có thể thêm điểm mà chưa cần hoàn thành toàn bộ?

**Bài 6 — Kiểm tra biên nhánh.** Bạn dùng DP khi `W ≤ 200000`. Hãy nêu hai ca ở hai phía biên và giải thích vì sao phải kiểm tra điều kiện trước khi cấp phát hoặc chuyển `W` sang một kiểu nhỏ hơn.

### Gợi ý tự đối chiếu

1. Không nhất thiết. Một đầu vào có thể có `n` lớn, `W` nhỏ hoặc ngược lại. Cần biết cận `n`, số test, tổng dữ liệu, giới hạn thời gian, bộ nhớ và chi phí triển khai; `W ≤ 1000` một mình chưa mô tả toàn bộ tài nguyên.
2. X đạt `45`, Y đạt `40`. Lấy lần có tổng tốt nhất cho `45`; lấy tốt nhất theo từng nhóm cho `60`. Không được cộng hai tổng thành `85` vì nhóm 2 đã bị tính lặp.
3. Chỉ hai giá trị đầu bằng nhau không nói lên các phần tử còn lại. Ví dụ `a = [3, 3, 4]`, `W = 4`: đáp án là `4`, còn công thức giả sử mọi số bằng `3` sẽ cho `3`.
4. Chiều tăng dùng trạng thái vừa được cập nhật bởi chính phần tử `3`, làm phần tử đó bị chọn hai lần. Với mỗi vị trí chỉ được chọn một lần, đáp án đúng là `3`.
5. Không tự tăng điểm vì không mở rộng độ bao phủ. Nhóm mọi giá trị bằng nhau có thể bổ sung `15` điểm nếu được tích hợp và kiểm tra đúng. Hướng chia đôi là lựa chọn để tiến tới toàn bộ bài.
6. Có thể dùng `W = 200000` và `W = 200001`, đồng thời chọn `n` và dãy để biết nhánh nào phải chạy. Với `W` rất lớn, cấp phát trước theo `W` có thể thất bại; chuyển kiểu trước khi kiểm tra có thể làm mất giá trị và chọn sai nhánh.

Phân tích nhóm ràng buộc giúp bạn biến một bài lớn thành các miền có thể giải thích và kiểm chứng riêng. Mỗi mốc điểm cần gắn với một thuật toán đúng trên toàn miền, một cài đặt đủ tài nguyên và một cách tính điểm đã hiểu rõ. Từ đó, quyết định làm phần nào trước mới có căn cứ về cả kỹ thuật lẫn thời gian thi.