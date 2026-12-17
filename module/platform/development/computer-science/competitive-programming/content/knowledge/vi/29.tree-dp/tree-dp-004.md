# Tối ưu theo số phần tử bằng tree knapsack

Một cây con có thể có nhiều phương án tốt: lấy một đỉnh đem lại giá trị này, lấy hai đỉnh đem lại giá trị khác. Nếu bài yêu cầu chọn đúng K phần tử trên toàn cây, chỉ gửi lên cha một giá trị “tốt nhất” sẽ làm mất thông tin về số phần tử đã dùng.

Tree knapsack kết hợp DP trên cây với cách phân bổ số lượng của bài ba lô. Mỗi cây con gửi lên một bảng theo số lượng. Tại cha, ta ghép lần lượt các bảng và thử mọi cách chia số phần tử giữa phần đã xử lý với cây con mới.

Bài học dùng mô hình chính: chọn đúng K đỉnh, tập được chọn liên thông và chứa một gốc bắt buộc, tối đa hóa tổng giá trị đỉnh. Từ mô hình đó, ta phân biệt những biến thể như quan hệ tiên quyết, chọn một cây con liên thông ở vị trí bất kỳ, đếm phương án và ngân sách có chi phí không đồng nhất.

## 1. Đọc đúng “số phần tử” và ràng buộc cây

Giả sử cây có n đỉnh, mỗi đỉnh u có giá trị a[u]. Cần hỏi rõ:

- Phần tử là đỉnh hay cạnh?
- Chọn đúng K, nhiều nhất K hay ít nhất K?
- Các phần tử được chọn có phải liên thông không?
- Có bắt buộc chứa một đỉnh đã cho không?
- Chọn một đỉnh có buộc chọn cha hoặc tổ tiên không?
- Tập rỗng có hợp lệ không?
- Giá trị có thể âm không?

Những câu trả lời này quyết định trạng thái, khởi tạo và đầu ra.

### 1.1. Chỉ chọn đúng K đỉnh không phải lúc nào cũng cần DP cây

Nếu không có ràng buộc nào giữa các đỉnh và chỉ cần chọn đúng K giá trị có tổng lớn nhất, cấu trúc cây không ảnh hưởng: chỉ cần chọn K giá trị lớn nhất.

Tree knapsack trở nên cần thiết khi ràng buộc lựa chọn gắn với cấu trúc, chẳng hạn:

- Muốn chọn một đỉnh phải chọn đủ đường nối nó về gốc.
- Không được chọn hai đỉnh kề nhau và cần đúng K đỉnh.
- Phải chọn một vùng liên thông.
- Các lựa chọn ở các nhánh chia sẻ giới hạn số lượng hoặc ngân sách.

Không tự áp dụng DP chỉ vì đề có một cây và một số K.

### 1.2. “Cây con” có hai nghĩa cần phân biệt

Với cây đã chọn gốc r:

- T_u thường chỉ toàn bộ u cùng mọi hậu duệ của u.
- Một tập đỉnh liên thông chứa u có thể chỉ lấy một phần trong T_u, không cần lấy hết hậu duệ.

Ví dụ u có hai con v và x. Tập {u,v} là một tập liên thông, dù bỏ x và toàn bộ nhánh dưới x.

Trong bài chính, ta tối ưu **một tập liên thông được chọn trong T_u**, không phải mặc định lấy toàn bộ T_u.

### 1.3. Bảng DP không phải danh sách phương án cụ thể

dp[u][t] lưu giá trị tốt nhất với t đỉnh, không lưu t đỉnh đó là những nhãn nào.

Các phương án cùng t và cùng điều kiện ở biên có thể được nén bằng phép max. Nếu phải xuất tập đỉnh, cần thêm thông tin truy vết hoặc tái dựng các quyết định.

Một giá trị dp[u][t] hợp lệ cũng không cho biết có bao nhiêu phương án đạt nó, trừ khi ta lưu thêm số cách.

## 2. Mô hình chính: chọn đúng K đỉnh liên thông chứa gốc

Cho cây vô hướng có n đỉnh, giá trị a[u] có thể âm, và một gốc bắt buộc r.

Cần chọn S sao cho:

~~~text
|S| = K
r thuộc S
đồ thị do các đỉnh S cùng các cạnh gốc giữa chúng tạo thành liên thông
~~~

Mục tiêu:

~~~text
tối đa hóa tổng a[u] với u thuộc S
~~~

Trong mô hình này K >= 1. Nếu K = 0, không thể vừa chọn 0 đỉnh vừa chứa r. Nếu K > n, cũng không có phương án.

### 2.1. Liên thông chứa r tương đương đóng theo tổ tiên

Đặt r làm gốc. Nếu x được chọn, mọi đỉnh trên đường duy nhất từ r đến x phải được chọn. Nếu thiếu một đỉnh giữa đường, x không thể nối đến r trong tập chọn vì cây không có đường vòng.

Vậy:

~~~text
chọn x -> chọn toàn bộ các tổ tiên của x tới r
~~~

Ngược lại, nếu một tập chứa r và đóng theo tổ tiên, mỗi đỉnh được chọn có đường được chọn đầy đủ về r, nên tập liên thông.

Nhờ tương đương này, ta có thể hiểu bài là chọn các nhiệm vụ hoặc đơn vị có quan hệ tiên quyết dạng cây: muốn chọn con thì phải chọn cha.

### 2.2. Cắt ở một cây con của con trực tiếp

Xét một con v của u, trong lúc u đã được chọn.

Phần được chọn bên trong T_v chỉ có hai loại:

1. Không lấy đỉnh nào từ T_v.
2. Lấy một tập liên thông chứa v, cùng các đỉnh được chọn phía dưới v.

Không thể bỏ v rồi vẫn lấy một hậu duệ x của v, vì đường nối x về u phải qua v.

Đây là điều kiện cấu trúc cốt lõi của phép ghép. Nếu chỉ lấy “j đỉnh tốt nhất trong T_v” mà không buộc chúng chứa v và liên thông, cha không có bảo đảm nối được các đỉnh đó.

### 2.3. Có thể phải trả giá âm để mở đường đến phần tốt

Xét đường:

~~~text
1: 0  --  2: -5  --  3: 100
~~~

Gốc bắt buộc là 1.

- Chọn đúng 2 đỉnh: chỉ có {1,2}, tổng −5.
- Chọn đúng 3 đỉnh: lấy cả đường, tổng 95.

Không thể bỏ đỉnh 2 chỉ vì nó âm rồi vẫn lấy đỉnh 3.

Một quyết định cục bộ dựa vào dấu của a[u] có thể phá liên thông hoặc quan hệ tiên quyết. Tree knapsack giữ đủ phương án theo số lượng để so sánh đúng các hệ quả.

## 3. Thiết kế trạng thái theo đúng số lượng

Đặt:

~~~text
dp[u][t]:
    tổng giá trị lớn nhất của một tập gồm đúng t đỉnh,
    nằm trong T_u, liên thông và chứa u.
~~~

Chỉ các t từ 1 đến min(K, size[u]) có thể cần lưu, trong đó size[u] là số đỉnh của T_u.

Nếu một ô không có phương án, đánh dấu bất khả thi.

### 3.1. u đã được tính vào t

dp[u][1] là phương án chỉ chọn u, giá trị a[u].

Không cộng a[u] thêm một lần sau khi đã ghép mọi con, nếu khởi tạo dp[u][1] đã chứa nó.

Khi ghép một cây con dùng j đỉnh vào phần đang dùng i đỉnh, số lượng mới là i+j. Không phải i+j+1: u đã nằm trong i.

### 3.2. Trạng thái t = 0 có ý nghĩa gì?

Theo định nghĩa “chứa u”, dp[u][0] không có phương án. Nó không bằng 0 như một trạng thái cùng loại.

Tuy nhiên, khi cha xử lý nhánh u, cha được phép **bỏ cả nhánh**, với:

~~~text
lấy 0 đỉnh từ nhánh u
đóng góp 0
~~~

Có hai cách cài đặt nhất quán:

- Giữ dp[u][0] bất khả thi và xử lý lựa chọn bỏ nhánh riêng.
- Tạo một bảng lựa chọn của nhánh có ô 0 bằng 0, các ô dương lấy từ dp[u].

Bài học dùng cách đầu để không đổi nghĩa của dp.

Nếu đặt dp[u][0]=0, sau đó cho phép trạng thái đó ghép thêm các con rồi gọi kết quả là “chứa u”, chương trình có thể chọn hậu duệ mà không chọn u.

### 3.3. Chọn đúng t khác chọn nhiều nhất t

dp[u][t] yêu cầu đúng t đỉnh. Một ô âm vẫn có thể là tối ưu hợp lệ.

Với đường giá trị 0,−5,100:

~~~text
dp[1][1] = 0
dp[1][2] = -5
dp[1][3] = 95
~~~

Không thay dp[1][2] bằng 0 vì “có thể không chọn thêm”: làm như vậy đổi sang bài dùng không quá 2 đỉnh.

Nếu đề hỏi không quá K và vẫn buộc chứa r, có thể dùng bảng đúng số lượng rồi lấy:

~~~text
max dp[r][t] với 1 <= t <= K
~~~

Giữ bảng chính xác thường làm phép ghép và kiểm tra ràng buộc dễ hiểu hơn.

## 4. Phải ghép con lần lượt

Giả sử u có các con v1,v2,...,vd. Để diễn tả đầy đủ, định nghĩa thêm:

~~~text
F[h][t]:
    giá trị lớn nhất của tập đúng t đỉnh, liên thông, chứa u,
    chỉ dùng u và các cây con v1,...,vh.
~~~

Trước khi xét con nào:

~~~text
F[0][1] = a[u]
F[0][t] = bất khả thi với t khác 1
~~~

Sau khi ghép hết d con:

~~~text
dp[u][t] = F[d][t]
~~~

Chỉ cần lưu hai hàng “trước” và “sau”, nên không bắt buộc giữ chiều h trong mã tính giá trị.

Cách mô tả theo số cây con đã xử lý và số phần tử được chọn là một nền tảng của tree knapsack; [OI Wiki — DP trên cây, phần tree knapsack](https://oi-wiki.org/dp/tree/#树上背包) minh họa cách tổ chức này với quan hệ môn học tiên quyết.

### 4.1. Ghép con v với phần đã xử lý

Gọi cur[i] là hàng trước khi ghép v, còn dp[v][j] đã được tính xong.

Tạo next toàn bất khả thi.

**Bỏ cả nhánh v:**

~~~text
next[i] = max(next[i], cur[i])
~~~

**Lấy j >= 1 đỉnh từ T_v:**

~~~text
next[i+j]
= max(next[i+j], cur[i] + dp[v][j])
~~~

với điều kiện:

~~~text
cur[i] khả thi
dp[v][j] khả thi
i+j <= K
~~~

Sau khi xét đủ lựa chọn, gán cur = next.

### 4.2. Tại sao công thức bảo đảm liên thông?

cur[i] chứa u và liên thông trong phần đã xét.

dp[v][j] chứa v và liên thông trong T_v. Cạnh u–v nối hai tập này, nên hợp của chúng liên thông và chứa u.

Hai phạm vi không chung đỉnh, nên tổng giá trị cộng được và số đỉnh là i+j.

Nếu bỏ nhánh, cur vẫn giữ nguyên tính hợp lệ.

### 4.3. Tại sao không bỏ sót phương án?

Lấy một tập hợp hợp lệ sau khi ghép v.

- Nếu không chọn đỉnh nào trong T_v, nó thuộc trường hợp bỏ nhánh.
- Nếu có chọn một đỉnh trong T_v, tập phải chứa v. Phần được chọn trong T_v cũng liên thông: đường giữa hai đỉnh của T_v không đi vòng qua ngoài nhánh trong cây.

Đặt j là số đỉnh của phần đó, i là số đỉnh ở phần còn lại. Phương án được xét ở cặp i,j.

Với mỗi cách phân bổ số lượng, giữ phần tối ưu của hai phía không làm mất tính tương thích, vì cả hai đã có đúng điều kiện biên u và v.

### 4.4. max ở đâu, cộng ở đâu?

- Cộng giá trị khi ghép hai phần cùng có mặt trong một phương án.
- Lấy max giữa những cách phân bổ số lượng khác nhau hoặc những phương án thay thế cùng số lượng.

Không lấy một giá trị tốt nhất duy nhất từ mỗi con rồi cộng, vì các con cùng chia sẻ tổng K.

Ví dụ một con có phương án tốt nhất dùng 3 đỉnh, con khác cũng dùng 3 đỉnh. Nếu ngân sách còn 4, không thể lấy cả hai tối ưu riêng. Cần các bảng để thử 1+3, 2+2, 3+1 hoặc bỏ một nhánh.

## 5. Ví dụ đầy đủ với trọng số âm

Cây có gốc bắt buộc 1:

~~~mermaid
graph TD
    N1["1: 3"] --> N2["2: -4"]
    N1 --> N3["3: 5"]
    N2 --> N4["4: 10"]
    N2 --> N5["5: 2"]
    N3 --> N6["6: 4"]
    N3 --> N7["7: -6"]
~~~

Giá trị:

~~~text
a[1..7] = 3, -4, 5, 10, 2, 4, -6
~~~

Cần chọn đúng K=4 đỉnh, liên thông và chứa 1.

### 5.1. Các bảng tại lá

Mỗi lá chỉ có một trạng thái dương:

~~~text
dp[4][1] = 10
dp[5][1] = 2
dp[6][1] = 4
dp[7][1] = -6
~~~

Các ô t>1 của những lá này bất khả thi, không được tự cho giá trị 0.

### 5.2. Bảng của nhánh 2

Bắt đầu chỉ chọn 2, giá trị −4.

Sau ghép cả hai con 4,5:

| t | dp[2][t] | Một tập đạt được |
|---:|---:|---|
| 1 | −4 | {2} |
| 2 | 6 | {2,4} |
| 3 | 8 | {2,4,5} |

Để lấy lợi ích 10 ở đỉnh 4, phải tính cả chi phí −4 của đỉnh 2.

### 5.3. Bảng của nhánh 3

| t | dp[3][t] | Một tập đạt được |
|---:|---:|---|
| 1 | 5 | {3} |
| 2 | 9 | {3,6} |
| 3 | 3 | {3,6,7} |

Lấy đúng 3 đỉnh buộc gồm đỉnh 7 âm. Do đó bảng không tăng đơn điệu theo t.

Không được xóa trạng thái t=3 chỉ vì nó kém t=2: yêu cầu số lượng chính xác có thể cần nó ở một bài khác hoặc một phân bổ khác.

### 5.4. Ghép nhánh 2 vào gốc

Ban đầu:

~~~text
cur[1] = 3
~~~

Sau ghép T_2:

| t | Giá trị hiện tại | Cách lấy |
|---:|---:|---|
| 1 | 3 | Chỉ {1} |
| 2 | −1 | {1,2} |
| 3 | 9 | {1,2,4} |
| 4 | 11 | {1,2,4,5} |

Nhánh 3 chưa được dùng, nên chưa có lựa chọn chỉ lấy 1 và 3.

### 5.5. Ghép nhánh 3, xét riêng tổng số lượng 4

Muốn có đúng 4 đỉnh, những cách phân bổ giữa phần hiện tại và T_3 là:

| Số đỉnh ở phần hiện tại i | Số đỉnh lấy từ T_3 j | Tổng giá trị |
|---:|---:|---:|
| 4 | 0 | 11 |
| 3 | 1 | 9+5 = 14 |
| 2 | 2 | −1+9 = 8 |
| 1 | 3 | 3+3 = 6 |

Tốt nhất là 14, chọn:

~~~text
{1,2,3,4}
3 - 4 + 5 + 10 = 14
~~~

Tập {1,3,4,6} có tổng 22 nhưng không liên thông vì thiếu 2 giữa 1 và 4. Một thuật toán chỉ lấy các giá trị lớn có thể đưa ra phương án hấp dẫn nhưng không hợp lệ.

### 5.6. Bảng cuối nếu tính mọi số lượng

| t | dp[1][t] |
|---:|---:|
| 1 | 3 |
| 2 | 8 |
| 3 | 12 |
| 4 | 14 |
| 5 | 18 |
| 6 | 20 |
| 7 | 14 |

Chọn đúng 7 đỉnh buộc lấy cả −6, nên giá trị giảm từ 20 xuống 14.

K=4 hỏi ô 14, không hỏi giá trị lớn nhất toàn bảng là 20. K=7 cũng không được trả 20 của trạng thái chỉ dùng 6 đỉnh.

## 6. Hai lớp bất biến cần giữ khi cài đặt

### 6.1. Bất biến cây con đã hoàn tất

Trước khi u ghép con v, dp[v] phải chứa kết quả cuối cùng cho toàn bộ T_v.

Vì vậy tính con trước cha bằng hậu thứ tự DFS, hoặc tạo thứ tự cha trước con rồi duyệt ngược.

Không ghép dp[v] ngay khi vừa phát hiện cạnh u–v, lúc các cháu của v còn chưa được xử lý.

### 6.2. Bất biến phần đã ghép tại u

Trước mỗi lượt con, cur[t] chỉ dùng u và những cây con đã ghép, đúng t đỉnh, liên thông và chứa u.

Sau khi tạo next từ cur và dp[v], next có cùng ý nghĩa nhưng đã được phép dùng thêm T_v.

Giới hạn số lượng của phần hiện tại cũng chỉ phản ánh các đỉnh **đã ghép**, không phải toàn bộ T_u ngay từ đầu.

Hai bất biến này giải thích đồng thời lịch tính và giới hạn vòng lặp.

### 6.3. Cơ sở và đầu ra

Tại một đỉnh chưa ghép con:

~~~text
cur[1] = a[u]
mọi t khác bất khả thi
~~~

Tại gốc sau khi ghép hết con:

~~~text
answer = dp[r][K]
~~~

Không lấy max theo t khi đề yêu cầu đúng K. Không lấy max theo mọi u khi đề bắt buộc chứa r; làm vậy cho phép bỏ gốc bắt buộc.

Nếu K ngoài [1,n], báo không thể theo giao diện đề. Với cây hợp lệ và không có ràng buộc bổ sung, mọi K trong [1,n] đều có ít nhất một tập liên thông chứa r: bắt đầu từ r rồi thêm từng đỉnh kề phần đã chọn cho đến đủ.

## 7. Ghép bằng mảng mới để không dùng một cây con hai lần

Tại mỗi lượt con v, cur là kết quả **trước** khi dùng v. next là kết quả **sau** khi quyết định lấy bao nhiêu đỉnh từ v.

Mã giả:

~~~text
next = mảng toàn bất khả thi

với mỗi i khả thi trong cur:
    next[i] = max(next[i], cur[i])  // bỏ nhánh v

    với mỗi j >= 1 khả thi trong dp[v]:
        nếu i+j <= K:
            next[i+j] =
                max(next[i+j], cur[i] + dp[v][j])

cur = next
~~~

Mọi giá trị được đọc từ cur hoặc dp[v], không đọc từ next để tạo một cập nhật khác trong cùng lượt con.

### 7.1. Phản ví dụ cho cập nhật tăng dần tại chỗ

Gốc có giá trị 0, hai lá lần lượt giá trị 5 và −100. Cần đúng K=3 đỉnh, nên phương án duy nhất có tổng −95.

Nếu xử lý lá giá trị 5 bằng một mảng duy nhất và quét tăng dần:

~~~text
dp[1] = 0
từ dp[1] tạo dp[2] = 5
sau đó đọc ngay dp[2] vừa tạo để tạo dp[3] = 10
~~~

Ta đã dùng lá 5 hai lần. Sau khi ghép lá −100, trạng thái giả dp[3]=10 có thể che mất phương án đúng −95.

Dùng cur/next tách biệt ngăn lỗi này một cách trực tiếp.

### 7.2. Cập nhật tại chỗ giảm dần có thể đúng, nhưng cần đúng điều kiện

Với dạng ghép đang xét, có thể giữ các phương án bỏ nhánh trong mảng hiện tại, rồi duyệt số đỉnh i trước ghép theo chiều giảm dần. Mọi cập nhật i+j đi đến chỉ số lớn hơn i, nên không bị đọc lại làm nguồn ở các i nhỏ hơn.

Ví dụ:

~~~text
a = số đỉnh vật lý của phần đã ghép
b = size[v]

với i từ min(K,a) giảm đến 1:
    với j từ 1 đến min(b,K-i):
        nếu dp[u][i] và dp[v][j] khả thi:
            dp[u][i+j] =
                max(dp[u][i+j], dp[u][i] + dp[v][j])
~~~

Cần bảo đảm:

- Giới hạn nguồn i dùng kích thước **trước ghép**.
- Ô mới ngoài kích thước cũ đã được khởi tạo bất khả thi.
- j dương trong phần thêm; bỏ nhánh giữ nguyên ô cũ.
- Trạng thái con không thay đổi trong lúc cha đọc nó.

Nếu có thêm chiều trạng thái hoặc chuyển không tăng chỉ số, phải xét lại tính an toàn. Bài học dùng hai mảng để làm rõ ý nghĩa từng lượt, không đòi hỏi thuộc một quy tắc chiều lặp không kèm điều kiện.

## 8. Giới hạn bảng theo số đỉnh có thể dùng

Giả sử phần hiện tại chứa a đỉnh vật lý, cây con v có b đỉnh.

Chỉ cần:

~~~text
1 <= i <= min(K,a)
1 <= j <= min(b,K-i)
~~~

Sau ghép, bảng dài đến min(K,a+b).

### 8.1. Phần đã ghép không đồng nghĩa toàn bộ cây con u

Ban đầu a=1 vì chỉ có u.

Sau mỗi con:

~~~text
a = a + size[v]
~~~

Nếu ngay từ con đầu đã cho i chạy tới size[u] của toàn cây con u, có thể quét nhiều ô không có ý nghĩa hoặc dùng nhầm dữ liệu chưa tạo.

Khi dùng vector cục bộ, độ dài cur−1 biểu diễn giới hạn đã ghép có chặn K. Vẫn có thể lưu kích thước vật lý a riêng để tính giới hạn sau ghép.

### 8.2. Kích thước cây con khác số đỉnh đã chọn

size[v] là số đỉnh tồn tại trong T_v, độc lập với phương án.

j là số đỉnh quyết định lấy từ T_v trong một lần thử.

Không cập nhật size[u] bằng một j đang tối ưu, vì các trạng thái khác ở u có thể chọn một số lượng khác.

### 8.3. Bỏ những trạng thái vượt K là an toàn

Trong bài chính, ghép thêm con chỉ làm số đỉnh tăng hoặc giữ nguyên. Một trạng thái đã dùng hơn K không thể quay về đúng K bằng các bước sau.

Vì vậy chỉ lưu tới K không làm mất lời giải cần tìm.

Nếu biến thể có thao tác loại bớt, bù số lượng hoặc các chỉ số mang ý nghĩa khác, lập luận cắt bảng này phải được kiểm tra lại.

### 8.4. Không tự bỏ trạng thái có giá trị thấp

dp[u][3] kém dp[u][2] chưa cho phép xóa dp[u][3]. Hai trạng thái có số lượng khác nhau và có thể phục vụ những phân bổ khác nhau ở cha.

Chỉ so max giữa các phương án cùng chỉ số t và cùng điều kiện biên. Muốn dùng quy tắc trội giữa hai số lượng khác nhau cần dựa vào mục tiêu “đúng” hay “nhiều nhất” cùng các ràng buộc cụ thể.

## 9. Chương trình C++17 đầy đủ

Chương trình trả tổng giá trị lớn nhất khi chọn đúng K đỉnh liên thông và chứa r. Không xuất tập đỉnh.

### 9.1. Định dạng và giới hạn minh họa

~~~text
n K r
a[1] a[2] ... a[n]
n - 1 dòng cạnh u v
~~~

Giả định:

- 1 <= n <= 5000.
- 0 <= K <= 300.
- 1 <= r <= n.
- |a[u]| <= 10^9.
- Đầu vào là một cây vô hướng hợp lệ.
- K=0 hoặc K>n được xem là không có phương án vì buộc chứa r.

Đầu ra:

- Tổng tối ưu nếu có phương án.
- IMPOSSIBLE nếu không có phương án.

Nếu đề quy định thông báo khác, cần đổi đúng định dạng khi nộp. Một giá trị âm hợp lệ không phải dấu hiệu không thể.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <utility>
#include <vector>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, K, root;
    if (!(cin >> n >> K >> root)) {
        return 0;
    }

    vector<long long> value(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> value[u];
    }

    vector<vector<int>> adj(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    if (K < 1 || K > n) {
        cout << "IMPOSSIBLE\n";
        return 0;
    }

    vector<int> parent(n + 1, 0);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    order.push_back(root);

    // Parents are placed before children.
    for (size_t head = 0; head < order.size(); ++head) {
        int u = order[head];

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            parent[v] = u;
            order.push_back(v);
        }
    }

    const long long NEG =
        numeric_limits<long long>::lowest() / 4;

    vector<int> subtreeSize(n + 1, 0);
    vector<vector<long long>> dp(n + 1);

    // Reverse the order: finish every child before its parent.
    for (int pos = static_cast<int>(order.size()) - 1;
         pos >= 0; --pos) {
        int u = order[pos];

        vector<long long> cur(2, NEG);
        cur[1] = value[u];
        int processedSize = 1;

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            int oldLimit = static_cast<int>(cur.size()) - 1;
            int childLimit =
                static_cast<int>(dp[v].size()) - 1;
            int newLimit =
                min(K, processedSize + subtreeSize[v]);

            vector<long long> next(newLimit + 1, NEG);

            for (int i = 1; i <= oldLimit; ++i) {
                if (cur[i] == NEG) {
                    continue;
                }

                // Take no vertices from this child.
                next[i] = max(next[i], cur[i]);

                int maxTake = min(childLimit, K - i);
                for (int j = 1; j <= maxTake; ++j) {
                    if (dp[v][j] == NEG) {
                        continue;
                    }

                    next[i + j] =
                        max(next[i + j], cur[i] + dp[v][j]);
                }
            }

            processedSize += subtreeSize[v];
            cur = std::move(next);
        }

        subtreeSize[u] = processedSize;
        dp[u] = std::move(cur);
    }

    if (K >= static_cast<int>(dp[root].size()) ||
        dp[root][K] == NEG) {
        cout << "IMPOSSIBLE\n";
    } else {
        cout << dp[root][K] << '\n';
    }

    return 0;
}
~~~

### 9.3. Điểm nối giữa mã và trạng thái

**cur[1] = value[u].** Đã tính u và dùng một chỗ ngay từ đầu.

**cur[0] = NEG.** Không có tập 0 đỉnh vẫn chứa u. Việc bỏ nhánh được thực hiện bằng next[i]=cur[i], không cần đọc dp[v][0].

**Chỉ nguồn khả thi mới được cộng.** NEG không tham gia như một giá trị có thật.

**oldLimit lấy trước ghép.** Chưa có trạng thái nào dùng con v trong cur.

**childLimit là giới hạn của dp[v].** Bảng con đã được tính trước nhờ order đảo.

**processedSize tăng sau ghép.** Các vòng nguồn dùng đúng phần trước khi thêm v.

**Không gán âm thành 0.** Tổng âm có thể bắt buộc khi chọn đúng K.

**Gốc là đầu vào.** Chọn r làm gốc để điều kiện đóng theo tổ tiên đúng với yêu cầu chứa r.

### 9.4. Ví dụ vào–ra

~~~text
7 4 1
3 -4 5 10 2 4 -6
1 2
1 3
2 4
2 5
3 6
3 7
~~~

Đầu ra dự kiến:

~~~text
14
~~~

Nếu đổi K thành 3, đầu ra là 12. Nếu đổi K thành 7, đầu ra là 14 nhưng tập bắt buộc là toàn bộ bảy đỉnh.

Hai K khác nhau có thể cùng giá trị tối ưu; không suy số lượng từ tổng giá trị.

### 9.5. Vì sao dùng thứ tự không đệ quy?

Cây có thể là một đường, làm DFS đệ quy sâu n lần.

Mã tạo order cha trước con bằng một vector làm hàng đợi, rồi đảo chiều để tính DP. Tính liên tiếp của cây con trong order không cần thiết; chỉ cần mọi con đứng sau cha ở lượt đầu.

Input là cây nên bỏ qua cha là đủ. Nếu input có chu trình, một mảng visited chỉ tạo ra một cây duyệt và không khiến công thức cho đồ thị tổng quát trở thành đúng.

## 10. Số học và trạng thái bất khả thi

Với giới hạn minh họa, một trạng thái chỉ giữ tối đa K<=300 đỉnh, nên trị tuyệt đối tổng không quá:

~~~text
300 * 10^9 = 3 * 10^11
~~~

long long có đủ miền. int 32 bit thì không.

NEG bằng khoảng một phần tư giá trị nhỏ nhất của long long, nằm rất xa mọi giá trị hợp lệ của bài. Mã vẫn kiểm tra NEG trước khi cộng, không dùng khoảng cách xa đó để biện minh cho việc cộng vô điều kiện.

### 10.1. −1 hoặc 0 không phải sentinel an toàn

Một tối ưu hợp lệ có thể bằng −1, 0 hoặc bất kỳ giá trị âm nào trong miền của bài.

Nếu dùng −1 để biểu diễn bất khả thi, một phương án đúng giá trị −1 có thể bị bỏ hoặc báo không thể.

Tách cờ reachable riêng là lựa chọn khác với NEG. Dù dùng cách nào, điều kiện tồn tại phải khác phép so “giá trị có âm không”.

### 10.2. Nếu giá trị hoặc số lượng lớn hơn

Phải ước lượng lại:

- Tổng của một trạng thái.
- Tổng trung gian khi ghép hai phần.
- Giá trị dùng làm INF/NEG.
- Phép đếm số phương án nếu có thêm.

Nếu đếm cách modulo M, số dư không dùng để so lớn nhất của lợi ích. Lợi ích và số cách là hai đại lượng khác nhau.

### 10.3. Tính khả thi trong mô hình cơ bản

Với cây hợp lệ và 1<=K<=n, mọi ô dp[u][t] trong miền 1..min(K,size[u]) đều có ít nhất một tập liên thông chứa u.

Tuy vậy, giữ biểu diễn bất khả thi vẫn giúp diễn đạt đúng việc một ô nằm ngoài miền chưa tồn tại, và dễ mở rộng khi có đỉnh cấm, trạng thái biên hoặc điều kiện phụ.

Không vì mô hình đơn giản có đủ mọi số lượng mà bỏ kiểm tra sau khi thêm một biến thể làm xuất hiện lỗ trong miền khả thi.

## 11. Phân tích số phép ghép

Nhìn một lần ghép, thử mọi i và j có thể gợi đến O(K^2). Có n−1 lần ghép nên O(nK^2) là một cận trên thô.

Nếu mỗi lượt đều chạy hai vòng 1..K bất kể kích thước thật, cài đặt thực sự có thể tốn gần cận thô đó. Mã ở trên chặn theo hai phần đang ghép và i+j<=K, nên tổng tốt hơn: O(nK).

Cần giải thích từ các vòng lặp cụ thể, không nói “tree knapsack luôn O(nK)” cho mọi bài có một chiều số lượng.

### 11.1. Mỗi lượt ghép là hợp hai phần rời nhau

Tại u, phần đã ghép có a đỉnh vật lý, cây con mới có b đỉnh.

Số cặp chỉ số dương được thử không vượt:

~~~text
g(a,b)
= số cặp (i,j) sao cho
  1<=i<=a, 1<=j<=b, i+j<=K
~~~

Những giới hạn min(K,a), min(K,b) đã nằm trong điều kiện này.

Mỗi đỉnh ban đầu là một phần một đỉnh. Toàn bộ quá trình ghép ở mọi u có thể nhìn như n−1 phép hợp hai phần rời nhau, từ n phần một đỉnh thành một phần n đỉnh.

### 11.2. Một hàm thế đếm toàn bộ các lượt thử

Với s đỉnh, đặt:

~~~text
F(s) = tổng max(s-d,0) với d từ 1 đến K-1
~~~

Có thể hiểu F(s) là số cặp vị trí trong một dãy s phần tử có khoảng cách nhỏ hơn K.

Ghép một khối a phần tử và một khối b phần tử liền nhau. Các cặp của khối mới chia thành:

- Cặp nằm hoàn toàn trong khối a.
- Cặp nằm hoàn toàn trong khối b.
- Cặp băng qua biên.

Với cặp băng qua biên, gọi i là khoảng cách từ vị trí bên trái tới biên, tính phần tử sát biên là 1; j tương tự phía bên phải. Khoảng cách hai vị trí là i+j−1.

Điều kiện khoảng cách < K tương đương i+j<=K. Số cặp qua biên chính là g(a,b).

Vì vậy:

~~~text
g(a,b) = F(a+b) - F(a) - F(b)
~~~

Cách đếm này chỉ dùng kích thước hai phần, không phụ thuộc giá trị DP.

### 11.3. Tổng qua toàn bộ cây triệt tiêu

Khi cộng đẳng thức trên qua mọi lần ghép:

- Một phần trung gian được tạo sẽ có +F(size).
- Khi nó được dùng làm đầu vào lần sau, có −F(size).
- F(1)=0 ở những phần ban đầu.
- Chỉ phần n đỉnh cuối cùng còn lại.

Do đó:

~~~text
tổng g(a,b) = F(n)
~~~

Với 1<=K<=n:

~~~text
F(n)
= tổng (n-d), d=1..K-1
= (K-1)*n - K*(K-1)/2
< nK
~~~

Đây là cận cho số lượt thử i,j dương nếu duyệt đầy đủ các chỉ số được chặn như trên; bỏ qua trạng thái bất khả thi chỉ giảm số công việc thực hiện.

K=1 không có lượt lấy j>=1 nào. Vẫn còn bước bỏ nhánh, cấp phát và khởi tạo, nên tổng thuật toán không phải 0.

### 11.4. Các phần việc ngoài cặp dương

Mỗi lần ghép:

- Khởi tạo next dài không quá K+1.
- Chép lựa chọn bỏ nhánh cho không quá K trạng thái.
- Quét danh sách con.

Có n−1 lần ghép, nên những phần này thêm O(nK). Tạo order và đọc input O(n).

Vậy mã minh họa có:

~~~text
Thời gian: O(nK), với K>=1
Bộ nhớ: O(nK) theo cận trên
~~~

Cách giới hạn bảng theo kích thước phần ghép và phân tích tổng công việc của các phép hợp cũng là chủ đề của [USACO Guide — Combining Subtrees](https://usaco.guide/adv/comb-sub). Ở đây cận O(nK) dựa thêm vào ngưỡng i+j<=K và cách đếm đã nêu.

### 11.5. Khi K=n, cận trở thành O(n^2)

F(n)=n(n−1)/2 khi không bỏ cặp số lượng nào do giới hạn K.

Điều này giải thích tại sao hai vòng gộp có thể cho O(n^2) tổng thay vì O(n^3), miễn là vòng nguồn dùng kích thước **đã ghép** và kích thước **cây con mới**.

Không dùng kết luận này nếu mỗi trạng thái còn có một chiều lớn khác hoặc nếu chuyển trạng thái chạy thêm một vòng đáng kể.

### 11.6. Bộ nhớ lưu mọi bảng

Mã giữ dp[u] dài min(K,size[u])+1 sau khi hoàn tất u. Tổng số ô không vượt O(nK).

Với n=5000, K=300, phần giá trị theo cận trên khoảng:

~~~text
5001 * 301 * 8 byte
~~~

xấp xỉ 12 MB, chưa tính vector, danh sách kề và các mảng khác. Bảng thực tế có thể ngắn hơn ở những cây con nhỏ.

Không suy rằng O(nK) sẽ luôn vừa: n và K cùng cỡ 200000 là một yêu cầu hoàn toàn khác.

Nếu chỉ cần đáp án tại gốc, có thể giải phóng bảng con sau khi đã được cha ghép và không còn cần. Nhưng việc này ảnh hưởng truy vết và cần xét lịch xử lý; mã giữ mọi bảng cho rõ nghĩa và dễ đối chiếu.

## 12. Khôi phục tập đỉnh tối ưu

Mã chính chỉ in giá trị. Nếu cần xuất phương án, phải biết tại mỗi lần ghép đã lấy bao nhiêu đỉnh từ con.

Giả sử tại u có các con v1..vd theo đúng thứ tự đã ghép. Lưu:

~~~text
choice[u][h][t] = số đỉnh j lấy từ con vh
                 khi đạt trạng thái tốt nhất F[h][t]
~~~

Mỗi khi một chuyển làm next[t] tốt hơn, ghi j tương ứng. Lựa chọn bỏ nhánh ghi j=0.

### 12.1. Truy ngược từng lượt con

Bắt đầu từ trạng thái (root,K).

Với trạng thái (u,t):

1. Đánh dấu u được chọn.
2. Duyệt h=d,d−1,...,1.
3. Đọc j=choice[u][h][t].
4. Nếu j>0, thêm công việc truy vết (vh,j).
5. Đặt t=t−j để trở về số lượng trước khi ghép vh.
6. Sau hết con, t phải bằng 1.

Có thể dùng một stack các cặp (u,t) để tránh đệ quy sâu.

### 12.2. Vì sao một choice[u][t] cuối cùng chưa đủ?

Nó có thể cho biết một quyết định cuối, nhưng không tự cho biết phân bổ của tất cả các con ở những giai đoạn trước.

Nếu ghi đè cùng một ô choice theo từng lượt mà không giữ chiều giai đoạn, truy vết có thể đọc quyết định của một lượt khác với giá trị F[h−1] cần quay về.

Mỗi trạng thái nguồn có ý nghĩa theo số con đã xử lý. Thông tin truy vết cũng phải giữ được lịch đó.

### 12.3. Chi phí lưu truy vết

Tổng số lượt con trên cây là n−1. Lưu tối đa K+1 quyết định cho mỗi lượt cho cận O(nK), ngoài các bảng giá trị.

Không bắt buộc giữ mọi hàng giá trị F[h] nếu đã lưu đủ quyết định khi tạo next.

Khi hòa, có thể giữ quyết định đầu tiên để lấy một phương án bất kỳ. Muốn ít đỉnh nhất không còn là một tiêu chí thêm trong bài đúng K; muốn thứ tự từ điển hoặc một tiêu chí phụ khác phải có cách so sánh tương ứng.

### 12.4. Kiểm tra phương án xuất ra

Trước khi nộp, có thể đối chiếu trên ca nhỏ:

- Có đúng K nhãn phân biệt.
- Có gốc bắt buộc.
- Các đỉnh được chọn liên thông.
- Tổng giá trị bằng số tối ưu đã tính.
- Mọi quyết định j nằm trong miền cây con và trạng thái trước ghép.

Một con số tối ưu đúng không bảo đảm một phần truy vết viết riêng đã đúng.

## 13. Quan hệ tiên quyết và gốc giả

Một ứng dụng điển hình:

- Mỗi môn học có một giá trị tín chỉ hoặc lợi ích.
- Một môn có nhiều nhất một môn tiên quyết trực tiếp.
- Muốn chọn môn phải chọn môn tiên quyết và các tiên quyết phía trên.
- Cần chọn đúng K môn để tổng lợi ích lớn nhất.

Nếu quan hệ không có chu trình, các môn tạo thành một rừng có gốc. Các môn không có tiên quyết là các gốc thật.

### 13.1. Nối rừng bằng một gốc giả

Thêm đỉnh 0 giá trị 0, nối 0 tới mọi môn không có tiên quyết. Chọn đỉnh 0 làm gốc bắt buộc.

Một tập môn hợp lệ cộng thêm 0 trở thành tập liên thông chứa 0. Ngược lại, bỏ 0 khỏi một tập đóng theo tổ tiên trong cây mới cho một tập môn thỏa tiên quyết.

Có hai quy ước đếm:

| Quy ước | Khởi tạo ở gốc giả | Mục tiêu tại gốc giả |
|---|---|---|
| Tính gốc giả như một đỉnh trong chiều số lượng | dp[0][1]=0 | Chọn K+1 đỉnh |
| Gốc giả không tiêu thụ số lượng | cur[0]=0 chỉ ở đỉnh giả | Chọn K môn thật |

Quy ước đầu dùng trực tiếp định nghĩa “chứa u và đếm mọi đỉnh”. Quy ước sau cần một xử lý đặc biệt cho đỉnh 0.

Không vừa khởi tạo gốc giả dùng 0 chỗ vừa đọc ô K+1. Cũng không vừa tính gốc giả dùng 1 chỗ vừa đọc ô K, vì sẽ lấy thiếu một môn thật.

### 13.2. Mã cây gốc 1 không tự nhận nhãn 0

Chương trình chính đọc n đỉnh thật và gốc trong 1..n. Muốn dùng gốc giả phải sửa:

- Miền nhãn và cấp phát.
- Tổng số đỉnh vật lý.
- Cạnh nối từ gốc giả.
- Giới hạn K hoặc K+1 theo quy ước đã chọn.
- Vòng duyệt và cách đọc đầu vào.

Phép quy mô hình không có nghĩa có thể đưa một input khác hợp đồng vào mã mà không đổi các chi tiết đó.

### 13.3. Ví dụ đếm đúng môn thật

Có hai môn không tiên quyết A và B:

~~~text
A: lợi ích 3
C: lợi ích 10, tiên quyết A
B: lợi ích 5
~~~

Cần đúng 2 môn thật.

Các lựa chọn hợp lệ gồm:

~~~text
{A,C}: 13
{A,B}: 8
~~~

Không thể chọn {B,C} vì thiếu A.

Thêm gốc giả 0 giá trị 0. Theo quy ước tính gốc giả là một đỉnh, cần trạng thái đúng 3 đỉnh ở cây mới, không phải 2.

### 13.4. Quan hệ tiên quyết tổng quát có thể không phải cây

Một môn có hai tiên quyết trực tiếp có thể tạo DAG. Hai nhánh không còn là những tập độc lập rời nhau theo cùng cấu trúc, vì có thể dùng chung một môn tiên quyết.

Không nhân đôi một môn thành hai bản sao rồi cộng hai lần lợi ích hoặc số lượng.

Tree knapsack theo con áp dụng khi có mô hình cây hoặc rừng phù hợp. Với DAG tổng quát, phải phân tích lại thay vì chỉ thêm một cha giả.

## 14. Nếu tập liên thông không bắt buộc chứa một gốc cho trước

Giả sử đề yêu cầu chọn đúng K đỉnh liên thông ở **bất kỳ vị trí nào** trong cây.

Có thể chọn một gốc tổ chức tùy ý để định nghĩa T_u, rồi dùng cùng dp[u][t] chứa u.

Mỗi tập liên thông không rỗng S có một đỉnh duy nhất u có độ sâu nhỏ nhất:

- Nếu có hai đỉnh khác nhau cùng ở độ sâu nhỏ nhất trong S, đường giữa chúng đi qua LCA nông hơn.
- Tính liên thông buộc LCA đó thuộc S, mâu thuẫn.
- Mọi đỉnh của S nằm trong T_u, và đường từ u đến chúng thuộc S.

Vậy S được mô tả ở một trạng thái dp[u][K]. Đáp án:

~~~text
max dp[u][K] trên các u có trạng thái khả thi
~~~

### 14.1. Khác biệt với bài chứa gốc bắt buộc

Trong bài chính, chỉ đọc dp[r][K]. Lấy max toàn cây sẽ cho phép bỏ r và có thể tăng giá trị trái yêu cầu.

Ví dụ đường:

~~~text
1: -100 -- 2: 5 -- 3: 6
~~~

Với K=2:

- Bắt buộc chứa 1: chọn {1,2}, giá trị −95.
- Liên thông ở bất kỳ đâu: chọn {2,3}, giá trị 11.

Hai bài dùng cùng bảng nhưng khác miền lấy đáp án.

### 14.2. Phải giữ bảng nếu cần đọc ở mọi u

Nếu đã giải phóng dp[u] sau khi cha ghép, có thể cập nhật một biến đáp án toàn cục khi dp[u] hoàn tất, trước khi xóa.

Nếu còn cần truy vết tập đạt tối ưu, lưu đỉnh gốc của phương án và đủ thông tin quyết định để tái dựng.

Không vì tối ưu bộ nhớ mà bỏ mất dữ liệu cần cho câu hỏi khác đầu ra tại r.

## 15. Nếu phần tử là cạnh thay vì đỉnh

Trong một tập cạnh liên thông không rỗng của cây, nếu có K cạnh thì có K+1 đỉnh xuất hiện. Một tập một đỉnh có 0 cạnh.

Giả sử cần chọn đúng K cạnh liên thông, gắn với gốc r, tối đa hóa tổng lợi ích cạnh.

Có thể định nghĩa:

~~~text
edgeDP[u][t]:
    lợi ích lớn nhất của phần cây liên thông chứa u,
    dùng đúng t cạnh hoàn toàn trong T_u.
~~~

Khởi tạo chỉ có u, chưa có cạnh:

~~~text
edgeDP[u][0] = 0
~~~

Nếu lấy j cạnh bên trong T_v, còn phải lấy cạnh u–v để nối nhánh:

~~~text
số cạnh mới = i + j + 1
giá trị mới = cur[i] + edgeDP[v][j] + benefit(u,v)
~~~

Bỏ nhánh vẫn giữ i cạnh và giá trị cur[i].

### 15.1. Số 0 có thể biểu thị một nhánh được nối

Trong bảng cạnh của con v, edgeDP[v][0]=0 là chọn riêng đỉnh v, chưa lấy cạnh bên dưới.

Khi cha quyết định dùng nhánh v, lấy trạng thái j=0 này và cạnh u–v sẽ dùng một cạnh.

Điều đó khác với **bỏ nhánh**, không lấy v hoặc cạnh u–v. Hai lựa chọn cần tách trong phép ghép.

### 15.2. Có thể quy về đếm đỉnh, nhưng không quên lợi ích cạnh nối

Một cách khác dùng bảng theo số đỉnh chứa u, với lợi ích gốc ban đầu bằng 0 và thêm benefit(u,v) mỗi khi nhận một phần dương từ v.

Mục tiêu K cạnh tương ứng K+1 đỉnh. Tuy nhiên, phép cộng lợi ích phải đếm cạnh u–v đúng một lần, không chỉ cộng giá trị của các đỉnh.

Đừng đổi K thành K+1 rồi giữ nguyên chương trình tính giá trị đỉnh nếu dữ liệu lợi ích thực sự nằm trên cạnh.

## 16. Nếu chi phí mỗi phần tử không đồng nhất

Tree knapsack cũng được dùng cho biến thể mỗi đỉnh có:

- Lợi ích value[u].
- Chi phí cost[u] nguyên không âm.
- Tổng ngân sách không vượt B.
- Quan hệ chọn theo tổ tiên hoặc ràng buộc khác.

Chiều bảng lúc này là tổng chi phí, không phải số đỉnh.

~~~text
dp[u][b]:
    lợi ích lớn nhất theo điều kiện biên đã định,
    dùng đúng ngân sách b.
~~~

Khởi tạo đỉnh bắt buộc u:

~~~text
dp[u][cost[u]] = value[u]
~~~

nếu cost[u]<=B.

### 16.1. Không dùng size[u] làm giới hạn chi phí

Một cây con có một đỉnh chi phí 100 vẫn cần trạng thái ngân sách 100. Số đỉnh bằng 1 không cho phép cắt bảng đến 1.

Ngược lại, nhiều đỉnh chi phí 0 có thể tạo phương án dùng ngân sách 0 nhưng không rỗng.

Vì vậy:

- min(K,size[u]) là giới hạn đặc thù của chiều **số đỉnh**.
- Chiều ngân sách phải dùng cận chi phí và cận B thích hợp.
- Ô ngân sách 0 không mặc định đồng nghĩa bỏ cả nhánh nếu có đỉnh giá 0.

### 16.2. Cận O(nK) trước đó không tự thành O(nB)

Chứng minh bằng F(s) gắn một đơn vị số lượng với mỗi đỉnh và coi các bảng dài theo số đỉnh thật.

Khi một đỉnh tiêu thụ chi phí bất kỳ, số trạng thái không còn tương ứng kích thước vật lý trong cùng cách đếm.

Một phép ghép ngân sách trực tiếp có thể cần O(B^2) cho mỗi cạnh, cho cận thô O(nB^2). Có những cấu trúc tiên quyết và kỹ thuật xử lý khác cải thiện được, nhưng phải phân tích đúng thuật toán cụ thể.

Không thay ký tự K bằng B trong kết luận độ phức tạp mà không kiểm tra tiền đề.

### 16.3. Nếu mỗi đỉnh vừa có chi phí vừa có giới hạn số lượng

Có thể cần dp[u][t][b] hoặc một thiết kế khác giữ cả hai. Kích thước bảng và chi phí gộp tăng đáng kể.

Trước khi thêm nhiều chiều, đọc ràng buộc và tìm xem có thể đổi vai trò giá trị/chi phí, dùng trạng thái thưa hoặc khai thác cấu trúc đặc biệt không.

Bỏ bớt một chiều chỉ vì nó làm chậm không tạo một lời giải đúng nếu chiều đó còn ảnh hưởng điều kiện hợp lệ.

## 17. Kết hợp số lượng với các trạng thái biên khác

Ví dụ chọn đúng K đỉnh không kề nhau cần:

~~~text
dp[u][b][t]:
    tối ưu trong T_u với đúng t đỉnh,
    b = 1 nếu chọn u, b = 0 nếu bỏ u.
~~~

Khi ghép một con có trạng thái c, cặp b=c=1 không hợp lệ.

Khởi tạo trước các con:

~~~text
dp[u][0][0] = 0
dp[u][1][1] = a[u]
mọi ô khác bất khả thi
~~~

Không dùng định nghĩa liên thông chứa u của bài chính cho bài này: một phương án bỏ u vẫn có thể chọn đỉnh ở nhiều nhánh, và tập đó được phép không liên thông.

### 17.1. Số lượng không thay thế điều kiện biên

Biết “trong nhánh đã chọn t đỉnh” chưa cho biết gốc nhánh có được chọn hay không. Cha cần cờ đó để kiểm tra cạnh nối.

Ngược lại, cờ chọn/bỏ không cho biết đã dùng bao nhiêu chỗ. Hai thông tin giải quyết hai loại ràng buộc khác nhau.

### 17.2. Vẫn ghép từng con bằng hai hàng

Với trạng thái b của u và số lượng i trong phần hiện tại, xét trạng thái c và số lượng j ở con.

Nếu tương thích:

~~~text
next[b][i+j]
= max(next[b][i+j], cur[b][i] + dp[v][c][j])
~~~

Đây là cùng phép phân bổ i+j, thêm một kiểm tra biên.

Nếu mỗi đỉnh có số trạng thái biên hằng số và bảng vẫn theo số lượng được chặn bởi kích thước các phần, chi phí có thể được phân tích bằng cùng khung gộp, nhân thêm hằng số của số cặp trạng thái. Nếu số trạng thái biên cũng tăng theo n hoặc K, phải đưa nó vào cận.

## 18. Đếm số phương án thay vì chỉ tối ưu

Với mô hình liên thông chứa r và đúng K, có thể đếm số tập hợp hợp lệ bằng cách thay max bằng phép cộng số cách:

~~~text
ways mới[i+j] += ways hiện tại[i] * ways con[j]
~~~

Bỏ một nhánh có đúng một cách là không lấy đỉnh nào.

Cần khởi tạo:

~~~text
ways ban đầu[1] = 1
mọi ô khác = 0
~~~

Điều kiện “chứa u” đã cố định việc lấy u, nên có đúng một cách chọn riêng u.

### 18.1. Vì sao không đếm lặp cùng một tập?

Với thứ tự con cố định, một tập được chọn có phân chia duy nhất:

- Những đỉnh của nó trong phần đã xử lý.
- Những đỉnh của nó trong cây con mới.

Số j lấy từ mỗi con cùng tập lựa chọn cụ thể ở con xác định đúng một nhánh chuyển. Không có việc hoán vị các con để tạo thêm phương án; thứ tự con chỉ là lịch tính.

### 18.2. Đếm những phương án đạt giá trị lớn nhất

Mỗi ô lưu:

~~~text
best[t]
count[t]
~~~

Khi ghép hai trạng thái khả thi, tính candidateValue và candidateCount bằng tích số cách:

- Candidate tốt hơn best: thay best và gán count bằng candidateCount.
- Candidate bằng best: cộng candidateCount vào count.
- Candidate kém hơn: bỏ.

Lợi ích vẫn so bằng giá trị thật, còn số cách có thể lấy modulo M nếu đề yêu cầu.

Nếu dùng số dư count=0 để suy bất khả thi, có thể sai vì một số lượng phương án dương có thể chia hết cho M. Giữ tính khả thi theo best hoặc một cờ riêng.

### 18.3. Phá hòa và truy vết

Một ô có nhiều cách tối ưu nhưng chương trình chỉ cần xuất một tập thì có thể giữ một quyết định bất kỳ khi hòa.

Nếu đề vừa đếm vừa xuất, cộng đủ số cách nhưng vẫn giữ một quyết định hợp lệ để truy vết. Không cộng số cách đồng nghĩa phải lưu toàn bộ các tập.

## 19. Vì sao tham lam theo lợi ích tăng thêm chưa đủ?

Cây gồm:

~~~text
1: 0
├── 2: -5
│   └── 4: 100
└── 3: 20
~~~

Cần đúng K=3 đỉnh và chứa 1.

Nếu mỗi bước lấy đỉnh có lợi ích lớn nhất đang kề phần đã chọn:

1. Từ {1}, chọn 3 vì 20 > −5.
2. Chỉ còn một chỗ, chọn 2 với lợi ích −5.
3. Tổng là 15 và chưa đủ chỗ để lấy 4.

Phương án đúng:

~~~text
{1,2,4}, tổng 95
~~~

Bảng của nhánh 2 cho cha thấy cả hai lựa chọn:

~~~text
lấy 1 đỉnh: -5
lấy 2 đỉnh: 95
~~~

Tree knapsack so sánh cả phân bổ hai chỗ cho nhánh này, thay vì chỉ nhìn bước đầu âm.

Nếu muốn thay phép gộp DP bằng sắp lợi ích biên, cần có tính chất như độ lõm hoặc một cấu trúc trội đã được chứng minh. Bảng giá trị có thể không có tính chất đó, như ví dụ -5 rồi 95.

## 20. Bộ ca kiểm thử có mục đích

Các ca sau theo đúng định dạng chương trình phần 9 và độc lập với nhau. Kết quả được tính bằng tay; bài học không khẳng định mã đã được chạy hoặc được hệ thống chấm chấp nhận.

### Ca A: một đỉnh âm nhưng bắt buộc chọn

~~~text
1 1 1
-7
~~~

Kỳ vọng:

~~~text
-7
~~~

Tập rỗng không hợp lệ. Ca này phát hiện khởi tạo mọi ô bằng 0 hoặc lấy max với 0 ở đầu ra.

### Ca B: không thể chứa gốc với 0 đỉnh

~~~text
1 0 1
9
~~~

Kỳ vọng:

~~~text
IMPOSSIBLE
~~~

Điều kiện này là của mô hình chứa gốc bắt buộc. Một bài khác cho tập rỗng có thể định nghĩa đáp án khác.

### Ca C: K lớn hơn số đỉnh

~~~text
2 3 1
5 6
1 2
~~~

Kỳ vọng:

~~~text
IMPOSSIBLE
~~~

Không tạo trạng thái thứ ba từ giá trị 0 mặc định.

### Ca D: không được dùng một lá nhiều lần

~~~text
3 3 1
0 5 -100
1 2
1 3
~~~

Kỳ vọng:

~~~text
-95
~~~

Phải chọn toàn cây. Cập nhật tại chỗ theo chiều tăng có thể dùng lá 5 hai lần và tạo trạng thái giả.

### Ca E: phải trả giá cho đường tiên quyết

~~~text
3 2 1
0 -5 100
1 2
2 3
~~~

Kỳ vọng:

~~~text
-5
~~~

Chỉ có {1,2}. Đỉnh 3 không thể được lấy mà bỏ 2.

Nếu đổi K=3, đáp án là 95. Hai đầu vào khác nhau, không cộng kết quả của chúng.

### Ca F: phân bổ nhiều chỗ cho một nhánh có khởi đầu âm

~~~text
4 3 1
0 -5 20 100
1 2
1 3
2 4
~~~

Kỳ vọng:

~~~text
95
~~~

Chọn {1,2,4}, không chọn {1,2,3} chỉ có 15.

### Ca G: gốc bắt buộc không phải nhãn 1

~~~text
3 2 3
100 -10 1
1 2
2 3
~~~

Kỳ vọng:

~~~text
-9
~~~

Chọn {3,2}. Tập {1,2} có tổng 90 nhưng không chứa gốc 3. Tập {1,3} không liên thông.

### Ca H: nhiều phương án cùng tối ưu

~~~text
4 3 1
1 1 1 1
1 2
1 3
1 4
~~~

Kỳ vọng:

~~~text
3
~~~

Bất kỳ hai lá cùng gốc đều đạt 3. Có ba tập tối ưu nếu cần đếm.

Một quy tắc truy vết chọn một tập không chứng minh tính duy nhất.

### Ca I: mọi trọng số âm

~~~text
5 3 1
-1 -1 -1 -1 -1
1 2
1 3
2 4
3 5
~~~

Kỳ vọng:

~~~text
-3
~~~

Chọn đúng ba đỉnh thì tổng luôn −3 nếu tập liên thông và chứa gốc. Đáp án không phải 0 hoặc −1.

### Ca J: tổng vượt 32 bit

~~~text
4 3 1
1000000000 1000000000 1000000000 1000000000
1 2
1 3
1 4
~~~

Kỳ vọng:

~~~text
3000000000
~~~

Từng giá trị đầu vào vừa int có dấu 32 bit, nhưng tổng ba giá trị không vừa.

### Ca K: bảng cuối giảm ở số lượng lớn

Dùng cây bảy đỉnh trong phần 5, thay K lần lượt bằng 6 và 7.

Kỳ vọng tương ứng:

~~~text
K=6: 20
K=7: 14
~~~

Ca này phát hiện việc ép dp theo chiều số lượng luôn không giảm hoặc trả giá trị tốt nhất của mọi t<=K.

### Ca L: hình đường và hình sao lớn

Với cây đường gốc ở một đầu, một tập liên thông chứa gốc và đúng K đỉnh là tiền tố K đỉnh. Đáp án dễ kiểm tra bằng tổng K giá trị đầu trên đường.

Với cây hình sao, K>=1 yêu cầu chọn gốc và K−1 lá; đáp án bằng a[root] cộng K−1 giá trị lá lớn nhất.

Hai hình này giúp kiểm tra cả tính đúng và vòng lặp theo kích thước. Cây đường làm rõ việc cha phải được tính sau con; cây sao làm rõ nhiều con được ghép một lần và không có bước quét lại mọi con cho từng con.

## 21. Đối chiếu bằng vét cạn trên cây nhỏ

Với n nhỏ, có thể liệt kê mọi tập con bằng bitmask.

Cho mỗi tập S:

1. Chỉ xét nếu có đúng K bit được chọn.
2. Chỉ xét nếu bit gốc r được chọn.
3. Kiểm tra liên thông của tập trên cây gốc.
4. Cộng giá trị các đỉnh.
5. Giữ tổng lớn nhất và một tập đạt được.

Kiểm tra liên thông có thể chạy BFS/DFS từ r chỉ đi qua đỉnh được chọn, rồi so số đỉnh thăm với K.

Vì đã gốc hóa theo r, cũng có thể kiểm tra mỗi đỉnh được chọn khác r có cha được chọn. Hai cách tương đương trong mô hình cây; dùng cách duyệt trực tiếp làm lời giải tham chiếu sẽ độc lập hơn với phần parent của lời giải nhanh.

### 21.1. Đối chiếu từng trạng thái, không chỉ đầu ra

Với mỗi u trên cây rất nhỏ:

- Liệt kê các tập chỉ nằm trong T_u.
- Buộc chứa u.
- Chia theo số lượng t.
- Kiểm tra liên thông rồi lấy tổng lớn nhất.

So kết quả với dp[u][t].

Một ô sai ở con có thể chưa làm sai đáp án gốc tại một K cụ thể. Kiểm tra toàn bảng giúp phát hiện lỗi t=0, giới hạn trước ghép và số lần tính a[u].

### 21.2. Kiểm tra theo giai đoạn ghép

Nếu dp cuối ở u sai, in cur sau từng con:

~~~text
u, con vừa ghép, processedSize
t và cur[t] cho từng t khả thi
~~~

So hàng này với định nghĩa F[h][t] chỉ dùng những nhánh đã xử lý.

Cách này tách:

- Lỗi DP con.
- Lỗi phân bổ i+j.
- Lỗi bỏ nhánh.
- Lỗi dùng dữ liệu vừa cập nhật.
- Lỗi cộng u nhiều lần.

### 21.3. Dữ liệu ngẫu nhiên nên chứa gì?

Dùng n nhỏ, trọng số từ một miền có âm, 0 và dương. Chọn gốc ngẫu nhiên, K ngẫu nhiên, và có chủ đích các ca K=0,1,n,n+1 khi hợp đồng kiểm thử cho phép.

Sinh cây bằng cách cho mỗi đỉnh mới nối với một đỉnh cũ, rồi hoán vị nhãn. Cách này tránh một lỗi cài đặt vô tình dựa vào cha luôn có nhãn nhỏ hơn con.

Nếu chỉ dùng trọng số dương, nhiều lỗi khởi tạo 0 hoặc đổi “đúng” thành “nhiều nhất” có thể khó bị lộ.

### 21.4. Các biến đổi phải giữ đáp án

Với gốc bắt buộc r cố định về đối tượng:

- Đảo thứ tự cạnh hoặc thứ tự danh sách con không đổi giá trị tối ưu.
- Đổi nhãn toàn bộ cây, giá trị và r theo cùng một hoán vị không đổi đáp án.
- Cộng cùng một hằng số c vào mọi a[u] làm đáp án của bài đúng K tăng đúng K*c.
- Nhân mọi giá trị với một hằng số dương làm tối ưu nhân cùng hằng số.

Tính “cộng c” hữu ích để kiểm tra đếm số lượng, vì mọi phương án hợp lệ đều có đúng K đỉnh.

Không đổi gốc bắt buộc từ một đối tượng sang một đối tượng khác rồi đòi cùng đáp án: như ca G, yêu cầu chọn có thể đã thay đổi.

Kiểm thử bổ sung không thay thế chứng minh. Nó cung cấp phản ví dụ cụ thể nếu một lớp bất biến chưa đúng.

## 22. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Trả 0 cho bài bắt buộc chọn các đỉnh âm | Ô không tồn tại hoặc trạng thái chính xác bị khởi tạo 0 |
| Chọn hậu duệ mà không chọn cha | Ý nghĩa dp[v][0] và điều kiện phải chứa gốc nhánh |
| Tổng số đỉnh bị lớn hơn K | Cận i+j, việc đếm u hoặc gốc giả |
| Kết quả lớn bất thường | Đọc ô vừa cập nhật và dùng một nhánh nhiều lần |
| Sai sau con thứ hai | cur/next chưa được đặt lại hoặc phạm vi phần đã ghép sai |
| Chỉ sai khi K=n | Thiếu trạng thái cuối, bỏ đỉnh âm hoặc nhầm đoạn chỉ số |
| K=1 không bằng giá trị gốc | Đã cho lấy đỉnh khác thay gốc hoặc cộng thêm nhánh không tiêu thụ chỗ |
| Sai khi r khác 1 | Vẫn dùng parent/order theo gốc 1 |
| Rừng tiên quyết chọn thiếu một môn | Đếm gốc giả K hay K+1 chưa nhất quán |
| Tổng lớn bị âm hoặc sai | Dùng int cho giá trị DP hoặc cộng trước khi mở rộng kiểu |
| Sai khi truy vết nhưng giá trị đúng | Thiếu chiều giai đoạn con trong choice |
| Chậm khi n lớn, K nhỏ | Vòng gộp có chạy đủ n hoặc đủ K cho phần nhỏ không? |
| Bộ nhớ vượt giới hạn | Mỗi đỉnh có cấp phát nhiều hơn min(K,size[u])+1 không? |
| Biến thể chi phí bị thiếu trạng thái | Dùng số đỉnh để chặn chiều ngân sách |
| Đếm cách sai nhưng giá trị đúng | Hòa không được cộng đủ hoặc lựa chọn bỏ nhánh không có đúng một cách |

Không kết luận tree knapsack sai chỉ vì một chương trình DFS bị stack overflow. Đó là vấn đề lịch tính và cách dùng ngăn xếp, khác với công thức DP.

Cũng không tối ưu hằng số trước khi xác định chương trình đang giải “đúng K” hay “không quá K”. Hai mô hình này có thể cho cùng đáp án ở dữ liệu dương nhưng khác hẳn khi có giá trị âm.

## 23. Bài tự luyện về trạng thái và số lượng

Các tình huống sau độc lập.

### Tình huống 1: phân bổ giữa hai nhánh

Cây có gốc 1:

~~~text
1: 2
├── 2: -3
│   └── 4: 9
└── 3: 5
~~~

Cần đúng K=3 đỉnh, liên thông chứa 1.

Hãy viết bảng của nhánh 2, các lựa chọn khi gốc ghép nhánh 3 và đáp án.

### Tình huống 2: điều kiện đúng và nhiều nhất

Trên cây chỉ có cạnh 1–2, gốc 1, giá trị a[1]=4 và a[2]=−7.

So sánh chọn đúng 2 đỉnh với chọn nhiều nhất 2 đỉnh nhưng vẫn chứa gốc.

### Tình huống 3: môn tiên quyết

Có ba môn:

~~~text
A: 2, không tiên quyết
B: 6, không tiên quyết
C: 10, tiên quyết A
~~~

Cần đúng 2 môn. Nếu thêm gốc giả giá trị 0 và tính nó như một đỉnh được chọn, phải lấy ô số lượng nào? Đáp án là bao nhiêu?

### Tình huống 4: điểm gốc không bắt buộc

Đường 1–2–3 có giá trị −10,4,7. K=2.

So sánh bài chứa gốc 1 và bài chọn vùng liên thông ở bất kỳ vị trí nào.

### Tình huống 5: đếm cạnh

Cây gốc 1 có hai con 2,3. Lợi ích các cạnh 1–2 là 8, 1–3 là −1. Chọn đúng 2 cạnh.

Khởi tạo theo số cạnh ở một lá là gì? Khi cha lấy một phần từ con, số cạnh có cần cộng thêm 1 không?

## 24. Tự đối chiếu

### Tình huống 1

Nhánh 2:

~~~text
dp[2][1] = -3
dp[2][2] = 6
~~~

Ở gốc, để có 3 đỉnh:

- Lấy hai đỉnh từ nhánh 2: 2+6 = 8.
- Lấy một đỉnh từ nhánh 2 và một từ nhánh 3: 2−3+5 = 4.
- Chỉ nhánh 3 không có đủ hai đỉnh để cấp cho gốc.

Đáp án 8, tập {1,2,4}. Phải giữ trạng thái nhánh 2 có giá trị ban đầu âm để lấy được đỉnh 4.

### Tình huống 2

Chọn đúng 2 đỉnh: tập {1,2}, tổng −3.

Chọn nhiều nhất 2 nhưng chứa gốc: chọn riêng {1}, tổng 4.

Không thay ô đúng 2 thành 4. Để trả bài nhiều nhất, lấy max các ô t=1 và t=2.

### Tình huống 3

Gốc giả tiêu thụ một chỗ trong quy ước này, nên lấy trạng thái đúng 3 đỉnh của cây mới.

Chọn {A,C}, tổng 12. Tập {B,C} thiếu A nên không hợp lệ. Tập {A,B} có tổng 8.

### Tình huống 4

- Chứa gốc 1: chỉ có {1,2}, tổng −6.
- Vùng liên thông bất kỳ: chọn {2,3}, tổng 11.

Bài thứ hai lấy max dp[u][2] theo mọi đỉnh u sau khi chọn một gốc tổ chức tùy ý.

### Tình huống 5

Một lá u có edgeDP[u][0]=0 vì chọn riêng u không dùng cạnh nào.

Khi cha dùng nhánh con v, số cạnh mới là i+j+1 do phải thêm cạnh cha–v. Với đúng 2 cạnh trong ví dụ, buộc lấy cả hai, tổng 7.

Nếu chỉ cộng i+j mà không thêm cạnh nối, sẽ dùng sai chiều số lượng.

## 25. Bản ghi lời giải nên có gì?

Một lời giải tree knapsack đủ để đánh giá nên nêu:

1. Phần tử đang đếm là gì và điều kiện đúng/nhiều nhất.
2. Phạm vi cây con và điều kiện ở gốc của mỗi trạng thái.
3. Trạng thái số lượng 0 có hợp lệ hay chỉ là lựa chọn bỏ nhánh.
4. Ý nghĩa hàng trước và sau khi ghép một con.
5. Cách chia số lượng i+j và các trạng thái tương thích.
6. Biểu diễn bất khả thi, đặc biệt khi có giá trị âm.
7. Thứ tự con trước cha và cách tránh dùng một con nhiều lần.
8. Cận vòng lặp theo kích thước thật trước ghép.
9. Đáp án tại gốc, gốc giả hoặc max theo mọi u tùy mô hình.
10. Thời gian, bộ nhớ, kiểu số và truy vết nếu đề yêu cầu.

Một định nghĩa rõ cho dp[u][t] giúp các quyết định còn lại có căn cứ. Đừng sửa cơ sở hoặc đầu ra để làm một ví dụ chạy đúng mà không giữ nguyên nghĩa trạng thái.

## 26. Tài liệu đọc thêm

- [OI Wiki — DP trên cây, phần tree knapsack](https://oi-wiki.org/dp/tree/#树上背包): ghép cây con theo số lượng và mô hình tiên quyết.
- [USACO Guide — Combining Subtrees](https://usaco.guide/adv/comb-sub): phép gộp các bảng DP và cách phân tích tổng chi phí ghép.

Tree knapsack giữ một phương án tối ưu cho từng số lượng có ý nghĩa, rồi phân bổ số lượng giữa các nhánh. Tính đúng đến từ điều kiện biên và việc mỗi nhánh chỉ được dùng một lần; tính hiệu quả đến từ việc chỉ duyệt các chỉ số mà kích thước các phần đang ghép thực sự cho phép.
