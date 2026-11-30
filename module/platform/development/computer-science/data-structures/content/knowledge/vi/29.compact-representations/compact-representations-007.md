# Biểu diễn cây theo tầng LOUDS ở mức nguyên lý

Trong chương **Biểu diễn gọn** của module COMPUTER_SCIENCE_DATA_STRUCTURES, ta xem cách lưu cấu trúc cây sao cho phần mô tả quan hệ cha–con chiếm ít bộ nhớ. Module này xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời rèn cách phân tích bất biến, thao tác và độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. LOUDS là viết tắt của *Level-Order Unary Degree Sequence* — chuỗi bậc nút theo mã đơn phân, được sắp theo thứ tự mức (level order).

## 1. Bài toán mà LOUDS giải quyết

Một cây có thể được lưu bằng các đối tượng nút liên kết với nhau. Mỗi nút giữ giá trị và một hoặc nhiều con trỏ đến các nút con; đôi khi còn có con trỏ đến nút cha. Cách này trực quan và thuận tiện khi thêm, xóa hoặc di chuyển nhánh. Tuy nhiên, mỗi con trỏ cũng tiêu tốn bộ nhớ, các nút có thể nằm rải rác trong bộ nhớ, và việc cấp phát nhiều đối tượng nhỏ tạo thêm chi phí quản lý.

Nếu cây đã được xây dựng và chủ yếu cần đọc, ta có thể muốn lưu cấu trúc của nó bằng một dãy liên tục, gọn hơn. **LOUDS** là viết tắt của *Level-Order Unary Degree Sequence* — chuỗi bậc nút theo mã đơn phân, được sắp theo thứ tự duyệt theo tầng.

Ý tưởng cốt lõi:

1. Đánh số các nút theo thứ tự duyệt rộng (BFS), bắt đầu từ gốc.
2. Với từng nút theo thứ tự đó, ghi số lượng nút con bằng một dãy bit đơn phân.
3. Nối các dãy bit lại thành một bitvector.

LOUDS mô tả cây có gốc và có thứ tự các con. Nó giữ được việc nút nào là cha của nút nào và thứ tự giữa các con, nhưng không tự lưu giá trị hoặc nhãn của nút. Các giá trị thường được đặt trong một mảng riêng theo cùng thứ tự BFS.

## 2. Quy ước mã hóa dùng trong bài

Có nhiều biến thể LOUDS khác nhau ở quy ước bit mở đầu hoặc nút giả. Để các ví dụ và công thức nhất quán, bài này dùng quy ước đơn giản sau:

- Cây có đúng một nút gốc; không thêm nút giả.
- Đánh số nút từ **1**, gốc là nút 1.
- Thứ tự nút là BFS: xử lý gốc trước, sau đó từng tầng từ trái sang phải.
- Với một nút có bậc d, tức có d con, ghi d bit 1, rồi một bit 0: d lần 1 theo sau bởi 0.
- Nối các khối theo thứ tự BFS của các nút.

Bit 1 đại diện cho một cạnh đi đến một nút con; bit 0 kết thúc phần mô tả của một nút. Vì cây có n nút thì có đúng n−1 cạnh, bitvector có:

- n−1 bit 1, mỗi bit ứng với một cạnh;
- n bit 0, mỗi bit kết thúc một nút;
- tổng cộng 2n−1 bit.

Đây là kích thước của phần mã hóa cấu trúc cây, chưa tính mảng giá trị, nhãn cạnh và cấu trúc phụ trợ để truy vấn nhanh.

## 3. Ví dụ mã hóa từng bước

Xét cây có thứ tự các con như sau:

~~~text
             R
           /   \
          A     B
         / \     \
        C   D     E
~~~

Duyệt theo tầng cho ta thứ tự nút:

~~~text
1:R, 2:A, 3:B, 4:C, 5:D, 6:E
~~~

Bậc của từng nút theo thứ tự này:

| Số nút | Nút | Số con | Khối LOUDS |
|---:|:---:|---:|:---:|
| 1 | R | 2 | 110 |
| 2 | A | 2 | 110 |
| 3 | B | 1 | 10 |
| 4 | C | 0 | 0 |
| 5 | D | 0 | 0 |
| 6 | E | 0 | 0 |

Nối các khối theo thứ tự trên:

~~~text
LOUDS = 110 | 110 | 10 | 0 | 0 | 0
      = 11011010000
~~~

Ta có 5 bit 1 vì cây có 5 cạnh, và 6 bit 0 vì cây có 6 nút. Tổng cộng 11 bit, đúng bằng 2×6−1.

### Đọc lại chuỗi bit

Mỗi bit 0 kết thúc khối của một nút. Vì vậy, ta có thể quét chuỗi từ trái sang phải và chia nó thành các khối:

~~~text
11 0 | 11 0 | 1 0 | 0 | 0 | 0
  R  |  A  |  B  | C | D | E
~~~

Khối đầu tiên cho biết gốc R có hai con. Hai bit 1 đầu tiên tương ứng với hai cạnh đến A và B. Khối thứ hai cho biết A có hai con C và D. Khối thứ ba cho biết B có một con E. Ba khối cuối chỉ có bit 0, nên C, D và E là các nút lá.

Điểm quan trọng là các bit 1 được đọc theo thứ tự toàn cục. Bit 1 thứ nhất chỉ nút 2, bit 1 thứ hai chỉ nút 3, bit 1 thứ ba chỉ nút 4, và cứ tiếp tục như vậy. Nói cách khác, bit 1 thứ k đại diện cho nút con có số thứ tự k+1.

## 4. Từ bitvector đến các thao tác trên cây

Để hiểu các thao tác, cần phân biệt hai thao tác trên bitvector:

- rank_b(B, p): số bit bằng b trong đoạn từ đầu B đến vị trí p, tính cả vị trí p.
- select_b(B, k): vị trí của lần xuất hiện thứ k của bit b, đếm từ 1.

Giả sử B là bitvector LOUDS theo quy ước ở mục 2. Gọi:

zᵢ = select₀(B, i), với z₀ = 0.

Như vậy, zᵢ là vị trí bit 0 kết thúc khối của nút thứ i.

### Tìm số con của một nút

Số bit 1 trong khối của nút i chính là số con của nút đó:

degree(i) = rank₁(B, zᵢ) − rank₁(B, zᵢ₋₁)

Trong ví dụ, khối của nút A (nút 2) nằm giữa bit 0 thứ nhất và bit 0 thứ hai. Trước khi kết thúc khối thứ nhất đã có 2 bit 1; đến hết khối thứ hai có 4 bit 1. Do đó A có 4−2=2 con.

### Tìm khoảng số thứ tự các con

Vì các bit 1 tương ứng lần lượt với các nút 2, 3, 4, ..., các con của một nút luôn tạo thành một khoảng liên tiếp trong thứ tự BFS.

Nếu nút i có ít nhất một con, số thứ tự con đầu tiên và con cuối cùng là:

- firstChild(i) = rank₁(B, zᵢ₋₁) + 2
- lastChild(i) = rank₁(B, zᵢ) + 1

Với nút A, hai giá trị lần lượt là 2+2=4 và 4+1=5. Vì vậy các con của A là nút 4 và nút 5, tức C và D. Nếu bậc bằng 0 thì nút không có khoảng con; không áp dụng công thức tìm con đầu tiên hoặc con cuối cùng.

### Tìm cha của một nút

Mọi nút trừ gốc đều tương ứng với một bit 1. Nút j tương ứng với bit 1 thứ j−1. Bit 1 đó nằm trong khối của nút cha. Số bit 0 đứng trước nó cho biết đã kết thúc bao nhiêu khối; khối kế tiếp chính là khối của cha:

parent(j) = rank₀(B, select₁(B, j−1)) + 1, với j > 1.

Chẳng hạn, nút E có số thứ tự 6 nên tương ứng với bit 1 thứ 5. Bit này nằm trong khối thứ ba; có hai bit 0 đứng trước nó, nên cha của nút 6 là nút 2+1=3, tức B.

Các công thức trên dùng chỉ số bit và quy ước rank/select đã định nghĩa ở đây. Nếu một thư viện LOUDS dùng chỉ số bắt đầu từ 0 hoặc thêm bit mở đầu, cần điều chỉnh độ lệch chỉ số tương ứng.

## 5. Dựng LOUDS bằng duyệt BFS

Có thể tạo LOUDS trực tiếp bằng một hàng đợi. Khi lấy một nút khỏi hàng đợi, ghi một bit 1 cho mỗi con và đưa các con vào cuối hàng đợi theo đúng thứ tự của chúng; sau đó ghi bit 0 để kết thúc khối của nút hiện tại.

Pseudocode:

~~~text
queue = [root]
B = empty bitvector
node_values = empty array

while queue is not empty:
    v = queue.pop_front()
    node_values.append(v.value)

    for child in v.children_in_order:
        B.append(1)
        queue.push_back(child)

    B.append(0)
~~~

Vòng lặp xử lý nút theo BFS vì hàng đợi là FIFO. Các con được thêm theo thứ tự nên thứ tự giữa anh chị em được bảo toàn. Mảng node_values lưu payload theo đúng số thứ tự nút trong LOUDS: phần tử đầu là gốc, phần tử tiếp theo là nút 2, v.v.

Với n nút, mỗi nút được lấy khỏi hàng đợi một lần và mỗi cạnh được xử lý một lần. Vì thế, thời gian dựng là O(n), còn bitvector cấu trúc có 2n−1 bit. Nếu cây đã có sẵn trong một mảng BFS, ta cũng có thể tạo các khối bằng cách lần lượt đọc bậc của từng nút.

## 6. Bộ nhớ và độ phức tạp truy vấn

Bản thân bitvector cần 2n−1 bit. Nếu bit được đóng gói sát trong bộ nhớ, phần cấu trúc này xấp xỉ n/4 byte khi n đủ lớn. Con số đó chưa bao gồm:

- mảng giá trị hoặc nhãn của n nút;
- nhãn của n−1 cạnh nếu bài toán cần chúng;
- chỉ mục phụ trợ cho rank/select;
- phần đệm, căn chỉnh bộ nhớ và chi phí của cấu trúc lưu trữ cụ thể.

Để truy vấn nhanh, triển khai thực tế thường xây dựng chỉ mục rank/select trên bitvector. Với cấu trúc phụ trợ phù hợp, rank và select có thể được hỗ trợ trong thời gian hằng số trong khi chỉ tốn thêm một lượng bộ nhớ nhỏ so với bitvector. Nếu chỉ quét chuỗi bit thô mà không có chỉ mục, một truy vấn có thể phải đi qua nhiều bit và không còn bảo đảm thời gian hằng số.

| Công việc | Chi phí điển hình khi có rank/select |
|---|---:|
| Dựng mã hóa từ cây | O(n) |
| Tìm bậc của một nút | O(1) |
| Tìm cha của một nút khác gốc | O(1) |
| Tìm khoảng các con của một nút | O(1) |
| Liệt kê tất cả k con | O(k) |
| Duyệt toàn bộ cây | O(n) |

Bảng này giả định bitvector đã có chỉ mục rank/select và thao tác truy cập mảng giá trị là O(1). Nó mô tả chi phí truy vấn cấu trúc; việc xử lý payload có thể tốn thêm thời gian tùy kiểu dữ liệu.

## 7. LOUDS phù hợp khi nào?

LOUDS hữu ích khi cây tương đối ổn định và ứng dụng cần lưu hoặc đọc cấu trúc cây với mức sử dụng bộ nhớ thấp. Một số tình huống thường gặp:

- **Trie từ điển hoặc chỉ mục chuỗi:** lưu cấu trúc các nhánh theo tầng; nhãn cạnh và cờ kết thúc từ được lưu trong các mảng phụ trợ.
- **Chỉ mục tĩnh:** cây được tạo trước rồi phục vụ nhiều truy vấn đọc.
- **Dữ liệu phân cấp lớn:** cần tuần tự hóa cấu trúc và nạp lại theo một thứ tự nhất quán.
- **Hệ thống chú trọng bộ nhớ đệm:** các bit và payload đặt trong mảng liên tục có thể tận dụng tính cục bộ bộ nhớ tốt hơn nhiều đối tượng nút cấp phát rời rạc.

LOUDS kém thuận tiện hơn khi cấu trúc thay đổi thường xuyên. Chèn hoặc xóa một nút có thể làm dịch chuyển một phần bitvector và khiến các chỉ mục phụ trợ phải cập nhật. Có những cấu trúc bitvector động hỗ trợ cập nhật, nhưng chúng phức tạp hơn và có thể làm tăng chi phí bộ nhớ hoặc thời gian.

LOUDS cũng không phải cách biểu diễn thay thế trực tiếp cho mọi cấu trúc dữ liệu:

- Nó mô tả **cây có gốc**, không biểu diễn trực tiếp đồ thị tổng quát có chu trình hoặc một nút có nhiều cha.
- Nó giữ thứ tự các con, nhưng nếu biểu diễn cây nhị phân mà một nút chỉ có một con, thứ tự một phần tử không cho biết đó là con trái hay con phải. Cần thêm thông tin vị trí hoặc dùng một quy ước mã hóa chuyên biệt.
- Nó không tự lưu giá trị nút, nhãn cạnh hay nội dung chuỗi. Những dữ liệu đó phải được lưu riêng và căn chỉnh với thứ tự BFS.
- Các thao tác dựa trên duyệt sâu hoặc lấy một cây con không nhất thiết đơn giản như với biểu diễn con trỏ; cần xem xét thêm cấu trúc phụ trợ và mẫu truy vấn thực tế.

## 8. Cách chọn giữa LOUDS và biểu diễn cây khác

| Nhu cầu chính | Biểu diễn thường phù hợp |
|---|---|
| Thêm, xóa, nối nhánh thường xuyên | Nút liên kết với danh sách con hoặc mảng con động |
| Truy cập nút theo chỉ số và duyệt theo tầng | Mảng hoặc danh sách nút theo BFS |
| Lưu cây tĩnh với cấu trúc gọn | LOUDS kèm chỉ mục rank/select |
| Cây nhị phân cần phân biệt rõ con trái và con phải | Biểu diễn nhị phân có vị trí con rõ ràng |
| Quan hệ nhiều-nhiều, có chu trình | Danh sách kề hoặc cấu trúc đồ thị phù hợp |

Khi lựa chọn, hãy bắt đầu từ các thao tác mà chương trình thực hiện nhiều nhất. Nếu cần cập nhật liên tục, tính đơn giản của biểu diễn con trỏ hoặc danh sách con thường có giá trị hơn phần tiết kiệm bit. Nếu cây gần như bất biến, số nút lớn và truy vấn đọc là chủ yếu, LOUDS có thể giảm đáng kể bộ nhớ dành cho quan hệ cha–con.

## 9. Tự kiểm tra cách hiểu

Với cây ở ví dụ trên, hãy thử trả lời:

1. Vì sao chuỗi LOUDS có 6 bit 0 và 5 bit 1?
2. Khối thứ ba là 10 cho biết điều gì về nút B?
3. Bit 1 thứ năm đại diện cho nút nào, và khối chứa bit đó cho biết cha của nút ấy là ai?
4. Nếu chỉ lưu bitvector mà bỏ mảng payload, ta có khôi phục được các giá trị R, A, B, C, D, E không?
5. Nếu cây cần chèn và xóa nhánh liên tục, yếu tố nào khiến LOUDS kém thuận tiện hơn biểu diễn bằng nút liên kết?

Một câu trả lời tốt cần phân biệt rõ **cấu trúc cây** và **dữ liệu gắn trên nút**, đồng thời nêu được điều kiện để các truy vấn rank/select đạt thời gian hằng số. Đó là cơ sở để đánh giá LOUDS như một lựa chọn biểu diễn gọn trong thiết kế cấu trúc dữ liệu.

