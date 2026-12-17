# Thiết kế trạng thái theo gốc và thông tin từ các cây con

DP trên cây không bắt đầu từ việc viết một hàm DFS. Nó bắt đầu từ câu hỏi: sau khi giải xong một cây con, phần còn lại của cây cần biết những gì để sử dụng lời giải đó?

Một giá trị “tốt nhất trong cây con” có thể chưa đủ. Nếu lời giải tốt nhất chọn chính gốc của cây con, nó có thể xung đột với lựa chọn của đỉnh cha. Nếu cần chọn đúng một số lượng đỉnh, phần cha còn phải biết đã dùng bao nhiêu. Trạng thái DP phải giữ được những khác biệt có ảnh hưởng đến việc ghép, đồng thời bỏ các chi tiết không còn cần thiết.

Bài học xây dựng cách thiết kế trạng thái từ cây có gốc, dùng bài chọn tập đỉnh không kề nhau có tổng trọng số lớn nhất làm ví dụ xuyên suốt. Sau đó, ta đối chiếu với bài đếm phương án, phủ cạnh và ghép cặp để thấy vì sao hình dạng cây giống nhau chưa chắc dẫn đến cùng một công thức.

## 1. Mục tiêu của một trạng thái DP

Một trạng thái cần trả lời đủ ba phần:

1. **Phạm vi:** đang xét những đỉnh hoặc cạnh nào?
2. **Điều kiện:** gốc cây con đang ở tình huống nào, hoặc cần thỏa điều gì ở biên?
3. **Giá trị lưu:** tối ưu, số cách, khả thi hay một thông tin tổng hợp khác?

Ví dụ mô tả đủ nghĩa:

~~~text
take[u] là tổng trọng số lớn nhất của một tập đỉnh độc lập
nằm hoàn toàn trong cây con u, với điều kiện bắt buộc chọn u.
~~~

Mô tả “take[u] là đáp án khi lấy u” còn thiếu phạm vi và điều kiện hợp lệ. Mô tả “dp[u] là đáp án ở u” chưa cho biết phải tính gì.

Trước khi viết chuyển trạng thái, hãy thử đọc định nghĩa thành một câu. Nếu không phân biệt được hai ô DP bằng điều kiện của chúng, việc ghép công thức rất dễ dựa vào trực giác sai.

### 1.1. DFS chỉ quyết định lịch tính

DFS có thể giúp tính con trước cha, nhưng nó không tự xác định:

- Cần mấy trạng thái.
- Trạng thái nào ghép được với nhau.
- Dùng cộng, nhân, min hay max.
- Trạng thái nào bất khả thi.
- Đáp án phải lấy ở đâu.

Hai chương trình đều chạy DFS hậu thứ tự có thể giải hai bài hoàn toàn khác nhau.

### 1.2. Thông tin đi lên phải đủ cho phần bên ngoài

Ta muốn nén tất cả các phương án trong một cây con thành một số ít nhóm.

Hai phương án có thể được đặt chung một trạng thái nếu chúng để lại cùng các khả năng tương tác với phần bên ngoài. Khi đó:

- Bài tối đa hóa có thể chỉ giữ phương án có giá trị lớn nhất trong nhóm.
- Bài tối thiểu hóa giữ giá trị nhỏ nhất.
- Bài đếm cộng số phương án trong nhóm.
- Bài kiểm tra tồn tại chỉ cần biết nhóm có phương án hay không.

Nếu phần bên ngoài còn phân biệt được hai phương án mà trạng thái đã gộp chúng, DP có thể mất một lựa chọn cần thiết.

## 2. Chọn gốc để định nghĩa bài toán con

Cho cây vô hướng T có n đỉnh. Chọn r làm gốc, thường lấy r = 1.

Sau khi chọn gốc:

- parent[u] là đỉnh trước u trên đường từ r tới u.
- children(u) là các con trực tiếp của u.
- T_u là cây con gồm u và mọi hậu duệ của u.

Với mỗi con v của u, T_v là một phần nằm hoàn toàn bên dưới u. Những cây con trực tiếp T_v rời nhau về đỉnh.

### 2.1. Một cây con chỉ nối với phần còn lại qua một cạnh

Với u khác gốc, cạnh duy nhất nối T_u với bên ngoài là parent[u]–u.

Nếu có một cạnh khác từ một đỉnh trong T_u sang bên ngoài, hợp cạnh đó với những đường trong cây sẽ tạo chu trình. Điều này trái giả định cây.

Vì vậy nhiều ràng buộc cục bộ giữa hai đầu cạnh chỉ có thể truyền ra ngoài qua u và cạnh cha–u. Đây là lý do trạng thái theo gốc cây con thường nhỏ.

Ví dụ, nếu cấm chọn hai đỉnh kề nhau, cha chỉ cần biết u có được chọn hay không. Cha không cần biết mọi nhãn được chọn sâu trong T_u để kiểm tra cạnh cha–u.

### 2.2. Gốc là cách tổ chức, không tự là ràng buộc đề bài

Nếu bài chỉ hỏi một tập đỉnh tốt nhất trên cây vô hướng, chọn gốc khác không thay đổi đáp án cuối.

Tuy nhiên:

- Cây con thay đổi.
- Giá trị các trạng thái trung gian thay đổi.
- Công thức lấy đáp án tại gốc phải đúng với ý nghĩa trạng thái.

Không mặc định gốc phải được chọn, bị bỏ hoặc có giá trị 0, trừ khi đề yêu cầu.

### 2.3. Không phải mọi bài trên cây chỉ cần trạng thái của u

Nếu yêu cầu phụ thuộc khoảng cách đến một đỉnh được chọn bên ngoài, trạng thái có thể cần thêm khoảng cách.

Nếu cần chọn đúng K đỉnh, có thể cần thêm số lượng đã chọn. Nếu phải duy trì một thành phần liên thông đi qua u, cần nói rõ sự liên thông và việc u có nằm trong phần đang xây không.

Tính chất “chỉ một cạnh đi ra ngoài” giúp xác định nơi tương tác. Nó không khẳng định mọi tương tác đều diễn tả được bằng một cờ 0/1.

## 3. Từ quan sát cấu trúc đến thiết kế DP

Có thể đi theo sáu bước sau.

### Bước 1: viết một phương án đầy đủ và ràng buộc của nó

Ví dụ: chọn một tập đỉnh sao cho không có cạnh nào có cả hai đầu được chọn; tối đa hóa tổng trọng số các đỉnh đã chọn.

Xác định có cho phép tập rỗng không, có bắt buộc chọn gốc không, có giới hạn số đỉnh không.

### Bước 2: cắt tưởng tượng cạnh cha–u

Xét mọi lựa chọn trong T_u. Hỏi lựa chọn đó ảnh hưởng phần bên ngoài qua thông tin nào.

Với ràng buộc không kề nhau, chỉ trạng thái chọn/bỏ u quyết định khả năng chọn cha.

### Bước 3: chia phương án thành các trường hợp không nhập nhằng

Tách thành:

~~~text
u được chọn
u không được chọn
~~~

Mỗi phương án thuộc đúng một trường hợp.

Tách như vậy giúp xử lý cả tính hợp lệ lẫn tối ưu. Với bài đếm, tính không chồng lặp còn giúp không đếm hai lần.

### Bước 4: xác định những lựa chọn hợp lệ ở con

Nếu chọn u, mọi con phải bỏ. Nếu bỏ u, mỗi con có thể chọn hoặc bỏ, miễn phương án trong cây con đó hợp lệ.

Không viết max trước khi đã xác định những trạng thái nào được phép.

### Bước 5: xác định phép ghép

Nếu đã cố định lựa chọn tại u và các cây con không còn ràng buộc chéo, tổng trọng số bằng giá trị tại u cộng tổng đóng góp từ mỗi con.

Một con có thể có nhiều lựa chọn: lấy lựa chọn tốt nhất **trong con đó**. Sau đó cộng qua các con vì tất cả những phần này đều cùng tham gia phương án.

### Bước 6: xác định cơ sở, thứ tự và đầu ra

- Lá không có cây con để ghép.
- Cha phải được tính sau con.
- Gốc không có cha thật ở ngoài, nên các điều kiện biên phải được đóng lại.
- Nếu cần xuất phương án, phải lưu hoặc suy lại các quyết định tạo ra giá trị tối ưu.

## 4. Ví dụ chính: tập đỉnh độc lập có trọng số

Mỗi đỉnh u có trọng số w[u], có thể âm. Cần chọn tập I sao cho:

~~~text
với mọi cạnh u–v:
    không được đồng thời có u thuộc I và v thuộc I
~~~

Mục tiêu là làm lớn nhất:

~~~text
tổng w[u] với u thuộc I
~~~

Trong bài minh họa, **cho phép tập rỗng**, có tổng 0.

### 4.1. Vì sao một giá trị best[u] chưa đủ?

Xét cây con chỉ có hai đỉnh v–x, với v là gốc của cây con.

Trường hợp A:

~~~text
w[v] = 10
w[x] = 0
~~~

Giá trị tốt nhất trong cây con là 10, do chọn v. Nếu cha của v đã được chọn, v bị cấm; lúc đó chỉ còn giá trị tốt nhất 0.

Trường hợp B:

~~~text
w[v] = 0
w[x] = 10
~~~

Giá trị tốt nhất vẫn là 10, nhưng có thể đạt bằng chọn x và bỏ v. Nếu cha của v được chọn, cây con vẫn đóng góp 10.

Cả hai trường hợp có best[v] = 10, nhưng đóng góp khi cha được chọn khác nhau. Một số best[v] không chứa đủ thông tin để cha ghép đúng.

Cần ít nhất tách “v bị bỏ” và “v được chọn”.

### 4.2. Định nghĩa hai trạng thái

~~~text
skip[u]:
    tổng trọng số lớn nhất của một tập độc lập trong T_u,
    với điều kiện u không được chọn.

take[u]:
    tổng trọng số lớn nhất của một tập độc lập trong T_u,
    với điều kiện u bắt buộc được chọn.
~~~

Các trạng thái chỉ tính đỉnh trong T_u. Không cộng trọng số cha hoặc bất kỳ đỉnh ngoài cây con.

Trạng thái take không có nghĩa “được phép chọn u”. Nó nghĩa là đã chọn u. Nếu không, hai trạng thái sẽ chồng lặp và công thức cưỡng chế con có thể sai.

### 4.3. Thông tin bên ngoài dùng hai trạng thái ra sao?

Nếu cha của u được chọn, chỉ skip[u] tương thích.

Nếu cha của u không được chọn, có thể lấy max(skip[u],take[u]).

Nhờ hai giá trị này, bên ngoài không cần biết các quyết định sâu hơn. Mọi ràng buộc với phần ngoài đều đã được phản ánh bởi việc u được chọn hay không.

### 4.4. Công thức khi chọn u

Nếu chọn u, mỗi con v buộc phải bỏ. Các cây con của những con khác nhau không có cạnh nối chéo, nên có thể ghép đồng thời các phương án skip[v]:

~~~text
take[u] = w[u] + tổng skip[v]
với v thuộc children(u)
~~~

Cộng w[u] đúng một lần ở u. Các giá trị skip[v] không chứa u, nên không bị lặp.

### 4.5. Công thức khi bỏ u

Nếu bỏ u, cạnh u–v không cấm việc chọn v. Mỗi con tự chọn trạng thái tốt hơn:

~~~text
skip[u] = tổng max(skip[v], take[v])
với v thuộc children(u)
~~~

Vị trí của max và tổng rất quan trọng:

~~~text
đúng: tổng theo con của max hai trạng thái tại con đó
~~~

Không phải:

~~~text
max(tổng skip của tất cả con, tổng take của tất cả con)
~~~

Công thức sai chỉ xét “bỏ mọi con” hoặc “chọn mọi con”, bỏ mất những phối hợp mà con này nên chọn còn con khác nên bỏ.

### 4.6. Lá là trường hợp tổng rỗng

Với lá u:

~~~text
skip[u] = 0
take[u] = w[u]
~~~

Không cần viết riêng một công thức cho lá nếu khởi tạo skip=0, take=w[u], rồi cộng qua danh sách con rỗng.

Nếu w[u] âm, take[u] vẫn phải âm vì trạng thái bắt buộc chọn u. Không thay bằng max(0,w[u]); làm vậy cho phép trạng thái “đã chọn” lén bỏ u.

Việc chọn trạng thái tốt hơn được thực hiện ở nơi có quyền chọn, chẳng hạn khi cha bị bỏ hoặc khi lấy đáp án toàn cây.

### 4.7. Đáp án ở gốc

Gốc r không có cha để cấm nó. Hai khả năng đều hợp lệ:

~~~text
answer = max(skip[r], take[r])
~~~

Nếu mọi trọng số âm, đáp án bằng 0 do tập rỗng.

Nếu đề bắt buộc chọn r, đáp án là take[r]. Nếu đề bắt buộc bỏ r, đáp án là skip[r]. Đó là các yêu cầu riêng; không sửa nghĩa trạng thái để thay cho việc chọn đúng đầu ra.

## 5. Lần vết trên cây bảy đỉnh

Chọn gốc 1, với trọng số:

| Đỉnh | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| w | 5 | 4 | 7 | 6 | −2 | 3 | 8 |

Các cạnh:

~~~text
1–2, 1–3, 2–4, 2–5, 3–6, 3–7
~~~

~~~mermaid
graph TD
    N1["1: 5"] --> N2["2: 4"]
    N1 --> N3["3: 7"]
    N2 --> N4["4: 6"]
    N2 --> N5["5: -2"]
    N3 --> N6["6: 3"]
    N3 --> N7["7: 8"]
~~~

### 5.1. Tính từ lá

| u | skip[u] | take[u] | Diễn giải |
|---:|---:|---:|---|
| 4 | 0 | 6 | Bỏ lá hoặc chọn lá trọng số 6 |
| 5 | 0 | −2 | Trạng thái chọn phải giữ −2 |
| 6 | 0 | 3 | Bỏ hoặc chọn trọng số 3 |
| 7 | 0 | 8 | Bỏ hoặc chọn trọng số 8 |

### 5.2. Ghép tại đỉnh 2

~~~text
take[2] = 4 + skip[4] + skip[5]
        = 4

skip[2] = max(0,6) + max(0,-2)
        = 6
~~~

Khi bỏ 2, tốt nhất là chọn 4 và bỏ 5.

Nếu viết max(tổng skip,tổng take), ta nhận max(0,6−2)=4 và bỏ lỡ phương án chỉ chọn đỉnh 4 có tổng 6.

### 5.3. Ghép tại đỉnh 3

~~~text
take[3] = 7 + 0 + 0 = 7
skip[3] = max(0,3) + max(0,8) = 11
~~~

Bỏ 3 và chọn cả 6,7 tốt hơn chọn 3.

Hai đỉnh 6 và 7 cùng được chọn là hợp lệ: chúng có chung cha nhưng không có cạnh nối trực tiếp với nhau.

### 5.4. Ghép tại gốc

~~~text
take[1] = 5 + skip[2] + skip[3]
        = 5 + 6 + 11
        = 22

skip[1] = max(6,4) + max(11,7)
        = 17
~~~

Đáp án 22, một phương án là:

~~~text
I = {1,4,6,7}
tổng = 5 + 6 + 3 + 8 = 22
~~~

Không có cạnh nào nối hai đỉnh trong I.

Bảng đầy đủ:

| u | skip[u] | take[u] | Tốt nhất khi không có hạn chế từ cha |
|---:|---:|---:|---:|
| 1 | 17 | 22 | 22 |
| 2 | 6 | 4 | 6 |
| 3 | 11 | 7 | 11 |
| 4 | 0 | 6 | 6 |
| 5 | 0 | −2 | 0 |
| 6 | 0 | 3 | 3 |
| 7 | 0 | 8 | 8 |

### 5.5. Vì sao không tham lam theo trọng số riêng?

Trong cây hình sao có tâm trọng số 7 và hai lá đều trọng số 5:

- Chọn đỉnh có trọng số riêng lớn nhất là tâm, tổng 7.
- Chọn cả hai lá có tổng 10.

Một quyết định tại u ảnh hưởng lựa chọn ở các cây con. DP so sánh tổng phương án sau khi xét các hệ quả đó, không chỉ w[u] với trọng số một đỉnh kề.

Cũng không luôn chọn lá dương rồi xóa cha: có thể cha có trọng số rất lớn, còn nhiều lựa chọn ở dưới vẫn kết hợp được theo cách khác. Cần một lập luận riêng trước khi thay DP bằng tham lam.

## 6. Chứng minh tính đúng qua cây con

Cần chứng minh cả tính hợp lệ và tính tối ưu cho từng trạng thái, không chỉ cho đáp án ở gốc.

### 6.1. Cơ sở tại lá

Nếu bỏ lá u, tập rỗng là phương án duy nhất trong phạm vi còn lại, tổng 0.

Nếu chọn lá u, tập {u} hợp lệ và có tổng w[u].

Hai trạng thái đúng theo định nghĩa.

### 6.2. Bước quy nạp khi chọn u

Giả sử các trạng thái tại mọi con đã đúng.

Mọi phương án hợp lệ chọn u buộc bỏ mỗi con v. Phần của phương án trong T_v vì thế không thể vượt skip[v]. Tổng toàn bộ không vượt w[u] + tổng skip[v].

Ngược lại, chọn u rồi ghép các phương án đạt skip[v] tạo một tập độc lập hợp lệ:

- Không xung đột trên cạnh u–v vì v bị bỏ.
- Không có cạnh nối hai cây con khác nhau.
- Bên trong từng cây con đã hợp lệ.

Do đó cận trên đạt được, công thức take[u] đúng.

### 6.3. Bước quy nạp khi bỏ u

Mỗi con v có thể được chọn hoặc bỏ, nên giá trị trong T_v không vượt max(skip[v],take[v]).

Các lựa chọn ở những cây con khác nhau ghép được khi u bị bỏ. Chọn một phương án tốt nhất cho từng con tạo tổng bằng tổng các max.

Vậy công thức skip[u] vừa không bỏ sót phương án tốt hơn, vừa đạt được giá trị tính ra.

### 6.4. Kết thúc tại gốc

Mọi tập độc lập trên toàn cây hoặc chọn r hoặc bỏ r. Hai trường hợp bao phủ toàn bộ và không nhập nhằng.

Lấy max của hai giá trị tối ưu có điều kiện cho đúng tối ưu toàn cây.

Cấu trúc chứng minh này có thể tái sử dụng cho nhiều bài: định nghĩa trạng thái chính xác, chứng minh giới hạn mọi phương án hợp lệ, rồi xây một phương án đạt công thức.

## 7. Tạo thứ tự để con được tính trước cha

Công thức của u cần skip[v] và take[v] của mọi con v. Nếu tính u trước khi các giá trị đó hoàn tất, dữ liệu chưa sẵn sàng.

Có thể dùng DFS đệ quy và tính sau các lời gọi con. Tuy nhiên cây có thể là một đường dài n đỉnh, làm độ sâu lời gọi lên đến n.

Một cách không đệ quy:

1. Chọn gốc và tạo parent.
2. Ghi một thứ tự order trong đó cha luôn đứng trước con.
3. Duyệt order theo chiều ngược lại để tính DP.

Thứ tự bước 2 có thể đến từ BFS hoặc DFS phù hợp. Không bắt buộc là thứ tự Euler của cây con.

### 7.1. Tạo thứ tự bằng một vector làm hàng đợi

~~~text
parent[root] = root
order = [root]

với head từ 0 khi head còn nhỏ hơn order.size:
    u = order[head]

    với mỗi láng giềng v của u:
        nếu v == parent[u]:
            bỏ qua

        parent[v] = u
        thêm v vào cuối order
~~~

Vì input là cây, mọi láng giềng khác cha của u đều là một con chưa được đưa vào thứ tự từ một đường khác.

Với cây bảy đỉnh trong ví dụ, một order là:

~~~text
1,2,3,4,5,6,7
~~~

Duyệt ngược:

~~~text
7,6,5,4,3,2,1
~~~

Mọi con đã được tính trước cha, dù toàn bộ thứ tự không phải hậu thứ tự DFS chuẩn. Điều DP cần là thứ tự phụ thuộc đúng, không phải một tên gọi cụ thể của phép duyệt.

### 7.2. Không cộng DP trong lượt vừa phát hiện con

Khi thấy cạnh u–v lần đầu, chưa xử lý cây con v. Chỉ ghi parent hoặc dữ liệu cục bộ có thể tính ngay.

Phần:

~~~text
take[u] += skip[v]
skip[u] += max(skip[v],take[v])
~~~

phải nằm trong lượt tính ngược hoặc sau khi v đã hoàn tất.

Nếu các mảng tình cờ được khởi tạo 0, đọc sớm không gây lỗi truy cập nhưng vẫn cho một kết quả sai có vẻ hợp lệ. Đây là lỗi lịch tính.

### 7.3. Không cần lưu danh sách con riêng

Với danh sách kề vô hướng và parent[u], có thể quét mọi láng giềng rồi bỏ qua parent[u]. Những đỉnh còn lại là con.

Nếu đã tạo children[u] trong lượt duyệt, có thể dùng nó để diễn đạt rõ hơn. Không cần giữ đồng thời cả hai cấu trúc nếu bộ nhớ chặt và không có lợi ích khác.

Đừng xử lý cả cha như một cây con: sẽ vừa đếm lặp đỉnh, vừa tạo phụ thuộc vòng giữa DP của u và cha.

## 8. Khôi phục một phương án tối ưu

Hai giá trị skip và take cho biết tổng tốt nhất nhưng chưa là danh sách đỉnh được chọn.

Với bài hiện tại, có thể suy lại quyết định mà không lưu mọi tập:

- Ở gốc, chọn take nếu take[root] > skip[root]; nếu hòa, chọn skip.
- Với một con v:
  - Nếu cha được chọn, v buộc bỏ.
  - Nếu cha bị bỏ, chọn take[v] khi nó lớn hơn skip[v]; nếu hòa, chọn skip[v].

Tiếp tục từ cha xuống con.

### 8.1. Vì sao phải truyền quyết định thực tế của cha?

Giả sử take[v] > skip[v], nhưng cha của v đã được chọn. Không được chọn v chỉ vì trạng thái take của nó lớn hơn.

Giá trị tối ưu có điều kiện và phương án toàn cục khác nhau: tại mỗi bước truy vết phải chọn trạng thái tương thích với trạng thái đang được dùng ở phía trên.

Một lỗi thường gặp là lấy mọi u thỏa take[u] > skip[u] rồi hợp lại. Các đỉnh đó có thể kề nhau và tạo tập không hợp lệ.

### 8.2. Phá hòa không chứng minh tính duy nhất

Chọn skip khi hòa tạo một quy tắc cụ thể để truy vết. Quy tắc đó không khẳng định:

- Chỉ có một phương án tối ưu.
- Phương án ít đỉnh nhất.
- Phương án nhỏ nhất theo thứ tự từ điển.

Muốn tối ưu thêm một tiêu chí, phải đưa tiêu chí vào so sánh trạng thái hoặc có chứng minh cho cách truy vết tương ứng.

Ví dụ một đỉnh trọng số 0 có hai tập tối ưu: rỗng và {u}. Quy tắc hòa chọn skip trả tập rỗng nhưng không loại sự tồn tại của tập còn lại.

### 8.3. Chỉ cần giá trị thì có thể bỏ truy vết

Nếu hệ thống chấm chỉ hỏi tổng lớn nhất, không in danh sách hoặc số lượng đỉnh phụ.

Tài liệu và mã dưới đây xuất cả giá trị lẫn một tập để minh họa rằng quyết định từ trạng thái có thể tạo thành một lời giải cụ thể.

## 9. Chương trình C++17 đầy đủ

### 9.1. Hợp đồng đầu vào và đầu ra

Đầu vào:

~~~text
n
w[1] w[2] ... w[n]
n - 1 dòng cạnh u v
~~~

Giả định minh họa:

- 1 <= n <= 200000.
- −10^9 <= w[u] <= 10^9.
- Các đỉnh đánh số 1 đến n.
- Input là một cây vô hướng hợp lệ.
- Cho phép tập rỗng.
- Cần tối đa hóa tổng trọng số.

Đầu ra của chương trình minh họa:

1. Tổng trọng số tối ưu.
2. Số đỉnh được chọn.
3. Nhãn các đỉnh được chọn, tăng dần; nếu không chọn đỉnh nào, dòng này rỗng.

Nếu đề chỉ yêu cầu một số, phải bỏ hai dòng thông tin phương án khi nộp.

### 9.2. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <vector>

using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) {
        return 0;
    }

    vector<long long> weight(n + 1);
    for (int u = 1; u <= n; ++u) {
        cin >> weight[u];
    }

    vector<vector<int>> adj(n + 1);
    for (int i = 0; i < n - 1; ++i) {
        int u, v;
        cin >> u >> v;
        adj[u].push_back(v);
        adj[v].push_back(u);
    }

    const int root = 1;
    vector<int> parent(n + 1, 0);
    vector<int> order;
    order.reserve(n);

    parent[root] = root;
    order.push_back(root);

    // Every parent is placed before its children.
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

    vector<long long> skip(n + 1, 0);
    vector<long long> take(n + 1, 0);

    // Reverse the dependency order: children first.
    for (int i = static_cast<int>(order.size()) - 1;
         i >= 0; --i) {
        int u = order[i];

        skip[u] = 0;
        take[u] = weight[u];

        for (int v : adj[u]) {
            if (v == parent[u]) {
                continue;
            }

            skip[u] += max(skip[v], take[v]);
            take[u] += skip[v];
        }
    }

    long long answer = max(skip[root], take[root]);

    vector<unsigned char> picked(n + 1, 0);
    picked[root] = take[root] > skip[root];

    // Parents first: reconstruct compatible child states.
    for (size_t i = 1; i < order.size(); ++i) {
        int u = order[i];
        int p = parent[u];

        if (picked[p]) {
            picked[u] = 0;
        } else {
            picked[u] = take[u] > skip[u];
        }
    }

    vector<int> chosen;
    for (int u = 1; u <= n; ++u) {
        if (picked[u]) {
            chosen.push_back(u);
        }
    }

    cout << answer << '\n';
    cout << chosen.size() << '\n';

    for (size_t i = 0; i < chosen.size(); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << chosen[i];
    }
    cout << '\n';

    return 0;
}
~~~

### 9.3. Vì sao các mảng có ý nghĩa đúng?

weight dùng nhãn gốc 1..n. skip và take cũng được truy cập bằng nhãn đỉnh, không phải vị trí của đỉnh trong order.

order chỉ điều khiển lịch tính. Nếu order[i] = u, phải đọc skip[u], không dùng skip[i] để thay.

parent[root] = root là quy ước cho phần duyệt. Nó không tạo một cạnh tự nối trong cây và không thêm điều kiện cấm chọn gốc.

picked lưu lựa chọn của phương án đang truy vết, khác với việc trạng thái take tồn tại ở mọi u.

### 9.4. Ví dụ vào–ra

~~~text
7
5 4 7 6 -2 3 8
1 2
1 3
2 4
2 5
3 6
3 7
~~~

Đầu ra dự kiến:

~~~text
22
4
1 4 6 7
~~~

Gốc được chọn. Hai con 2,3 bị bỏ. Trong cây con 2, đỉnh 4 được chọn còn 5 bỏ. Trong cây con 3, cả 6,7 được chọn.

Danh sách nhãn tăng dần được tạo bằng vòng cuối quét 1..n, không cần sắp thêm.

### 9.5. Đầu vào phải là cây đúng nghĩa

Mã chỉ bỏ qua cha khi duyệt, vì đề đã bảo đảm cây.

Với đồ thị có chu trình hoặc cạnh song song không phù hợp, một đỉnh có thể được đưa vào order nhiều lần. Thêm visited có thể ngăn lặp nhưng chỉ cho một cây duyệt, không làm các cạnh còn lại biến mất khỏi ràng buộc tập độc lập.

Nếu đồ thị tổng quát có thêm cạnh giữa hai nhánh con, ghép độc lập hai lời giải có thể chọn hai đầu cạnh đó. Công thức DP trên cây không còn đúng chỉ bằng việc thêm một mảng visited.

Khi tự tạo input, có thể xây một cây bằng cách cho mỗi đỉnh mới nối với một đỉnh đã tồn tại. Chỉ có n−1 dòng cạnh chưa đủ nếu dữ liệu có lặp cạnh hoặc thành phần rời.

## 10. Độ phức tạp và giới hạn số học

Mỗi đỉnh có hai trạng thái. Với mỗi cạnh cha–con, chuyển trạng thái chỉ dùng một số hằng phép toán.

Tổng số con qua mọi đỉnh là n−1. Do đó:

~~~text
Tạo parent và order: O(n)
Tính DP: O(n)
Truy vết: O(n)
Tổng thời gian: O(n)
Bộ nhớ: O(n)
~~~

Danh sách kề lưu hai bản ghi mỗi cạnh. Các mảng weight, skip, take, parent, order và picked đều tuyến tính.

### 10.1. Hai vòng lặp lồng nhau vẫn có thể tuyến tính

Vòng tính DP đi qua mọi đỉnh; bên trong đi qua các láng giềng của đỉnh đó.

Tổng độ dài các danh sách kề bằng 2(n−1), không phải n ở mỗi đỉnh. Vì vậy tổng công việc là O(n).

Ngược lại, nếu với mỗi con ta quét lại toàn bộ các con khác, một đỉnh có bậc lớn có thể tạo O(deg(u)^2). Cây hình sao là ca dễ làm lộ lỗi độ phức tạp đó.

Không suy thời gian chỉ từ số chiều dp; còn phải đếm số lựa chọn được xét trong mỗi chuyển.

### 10.2. Dùng kiểu đủ cho tổng

Với n <= 200000 và |w[u]| <= 10^9, trị tuyệt đối tổng của một tập không vượt 2*10^14.

int 32 bit không đủ, nên weight, skip, take và answer dùng long long.

Trạng thái take có thể âm. Không dùng kiểu số nguyên không dấu cho giá trị DP của bài này.

Chỉ số đỉnh và số phần tử nằm trong miền int theo giới hạn minh họa. Điều đó không có nghĩa tổng trọng số cũng dùng int.

### 10.3. Không cần trạng thái bất khả thi trong bài cơ bản

skip[u] luôn có phương án rỗng. take[u] luôn có phương án chỉ chọn u, dù có thể mang tổng âm.

Vì thế cả hai trạng thái đều khả thi ở mọi u, không cần −INF.

Nếu thêm điều kiện bắt buộc chọn một số đỉnh, giới hạn số lượng hoặc trạng thái ghép đặc biệt, có thể xuất hiện ô không có phương án. Khi đó không được tự khởi tạo tất cả về 0.

## 11. Giữ biên giống nhau nhưng đổi bài tối ưu

Cùng nhãn “chọn/bỏ u” có thể được dùng cho nhiều bài, nhưng quy tắc tương thích phải xuất phát từ ràng buộc đề.

### 11.1. Phủ mọi cạnh bằng các đỉnh được chọn

Cho chi phí c[u] không âm. Chọn tập C sao cho mỗi cạnh có ít nhất một đầu thuộc C; tối thiểu hóa tổng chi phí.

Định nghĩa:

~~~text
cover0[u]: chi phí nhỏ nhất phủ mọi cạnh hoàn toàn trong T_u,
           với u không được chọn.

cover1[u]: chi phí nhỏ nhất phủ mọi cạnh hoàn toàn trong T_u,
           với u được chọn.
~~~

Cạnh cha–u chưa nằm hoàn toàn trong T_u và sẽ do cha kiểm tra.

Nếu u bị bỏ, để phủ cạnh u–v, mỗi con v phải được chọn:

~~~text
cover0[u] = tổng cover1[v]
~~~

Nếu u được chọn, các cạnh u–v đã được phủ; con chọn hay bỏ đều được:

~~~text
cover1[u] = c[u] + tổng min(cover0[v], cover1[v])
~~~

Cơ sở lá: cover0=0, cover1=c[u]. Đáp án min ở gốc.

So với tập độc lập:

| Ràng buộc cạnh | Khi bỏ u | Khi chọn u |
|---|---|---|
| Không được chọn cả hai đầu | Con được chọn hoặc bỏ | Con buộc bỏ |
| Phải chọn ít nhất một đầu | Con buộc chọn | Con được chọn hoặc bỏ |

Không đổi max thành min rồi giữ nguyên mọi điều kiện của bài cũ.

### 11.2. Dữ liệu điều kiện hay giá trị mục tiêu?

Trong tập độc lập, w[u] là lợi ích được cộng khi chọn. Trong phủ cạnh, c[u] là chi phí được cộng khi chọn.

Tập rỗng hợp lệ ở bài tập độc lập nhưng không phủ được một cây có cạnh. Ở bài phủ cạnh chỉ có một đỉnh và không có cạnh, tập rỗng lại hợp lệ và tối ưu nếu chi phí không âm.

Đọc điều kiện hợp lệ trước khi dùng cùng dạng mảng.

### 11.3. Cần biết “đã được phục vụ” hay “cần cha phục vụ”

Xét bài chọn trạm sao cho mọi đỉnh được chọn hoặc kề một đỉnh được chọn. Lúc này “u bị bỏ” chưa cho biết u đã có một con được chọn để phục vụ hay đang chờ cha.

Có thể cần tách những tình huống:

~~~text
u được chọn
u không được chọn nhưng đã được một con phục vụ
u không được chọn và chưa được phục vụ, cần cha xử lý
~~~

Đây mới là hướng định nghĩa trạng thái, chưa là công thức hoàn chỉnh. Điều kiện ghép phải bảo đảm trường hợp “đã được con phục vụ” thực sự có ít nhất một con được chọn.

Bài này cho thấy hai phương án cùng bỏ u vẫn có thể khác nhau ở điều phần bên ngoài phải làm. Nếu gộp chúng vào một trạng thái, cha có thể tưởng một yêu cầu chưa được đáp ứng đã hoàn tất.

## 12. Đổi từ tối ưu sang đếm cách

Xét bài tô mỗi đỉnh trắng hoặc đen, không cho hai đỉnh kề nhau cùng đen. Mỗi tập đỉnh đen là một tập độc lập.

Dạng bài đếm như vậy được nêu trong [AtCoder Educational DP — Independent Set](https://atcoder.jp/contests/dp/tasks/dp_p). Ở đây ta chỉ dùng mô hình để đối chiếu phép ghép, không dùng trọng số của ví dụ tối ưu trước.

Định nghĩa:

~~~text
ways0[u]: số cách tô T_u hợp lệ khi u trắng
ways1[u]: số cách tô T_u hợp lệ khi u đen
~~~

### 12.1. Cộng các trường hợp, nhân các phần độc lập

Nếu u đen, con phải trắng:

~~~text
ways1[u] = tích ways0[v]
~~~

Nếu u trắng, mỗi con có hai trường hợp loại trừ nhau:

~~~text
ways0[u] = tích (ways0[v] + ways1[v])
~~~

Lá có:

~~~text
ways0[u] = 1
ways1[u] = 1
~~~

Tích rỗng bằng 1, vì với lựa chọn màu u đã cố định, có đúng một cách hoàn thành một danh sách con rỗng.

Đáp án:

~~~text
ways0[root] + ways1[root]
~~~

Hai trường hợp ở gốc không giao nhau.

### 12.2. Vì sao không dùng tổng qua các con?

Giả sử u trắng có hai lá con v và x. Mỗi lá có hai màu hợp lệ.

Có 2*2 = 4 phối hợp của hai lá. Cộng 2+2 cũng tình cờ bằng 4 trong trường hợp này, nhưng ba lá cho 2*2*2 = 8, khác 2+2+2 = 6.

Phép nhân diễn tả chọn đồng thời một phương án cho mỗi cây con. Phép cộng diễn tả chọn một trong các trường hợp khác nhau.

Không dùng cùng một ký hiệu “cộng kết quả con” cho cả tối ưu lợi ích và đếm số cách mà không xét ý nghĩa đại lượng.

### 12.3. Lấy môđun không đổi tính hợp lệ

Nếu đề yêu cầu số cách modulo M, lấy môđun sau các phép cộng và nhân.

Không lấy môđun cho **giá trị lợi ích trước khi so max** trong bài tối đa hóa. Phần dư không giữ thứ tự của các số, nên có thể làm chọn sai phương án.

Nếu M xấp xỉ 10^9, tích hai số dư có thể cỡ 10^18, cần kiểu đủ rộng cho phép nhân trước khi lấy môđun.

### 12.4. Đếm số phương án đạt tối ưu

Nếu cần cả tổng lớn nhất và số tập đạt tổng đó, mỗi trạng thái có thể lưu:

~~~text
bestValue
numberOfWays
~~~

Khi so hai lựa chọn:

- Giá trị lớn hơn: lấy giá trị và số cách của lựa chọn đó.
- Giá trị bằng nhau: cộng số cách vì hai lựa chọn thuộc hai trường hợp khác nhau.
- Ghép các cây con độc lập: cộng giá trị, nhân số cách.

Ví dụ một đỉnh trọng số 0 có hai trạng thái cùng giá trị 0, mỗi trạng thái có một tập. Đáp án tối ưu 0 có hai tập, không phải một.

Nếu chỉ lưu một lựa chọn khi hòa từ đầu rồi mới muốn đếm sau, những phương án đã bỏ không tự khôi phục được từ một số giá trị tối ưu đơn lẻ.

Đếm theo môđun có thể cho số dư 0 dù thực sự có phương án. Nếu cần biết khả thi, lưu cờ riêng hoặc suy từ giá trị hợp lệ; không dùng số cách modulo khác 0 làm kiểm tra tồn tại.

## 13. Các cây con có thể cạnh tranh một quyền dùng tại u

Tính rời nhau của các cây con chưa đủ để luôn chọn phương án tốt nhất của từng con độc lập.

Nếu nhiều lựa chọn cùng sử dụng tài nguyên ở u, chúng có thể xung đột. Bài ghép cặp cạnh là ví dụ rõ ràng.

Một matching là tập cạnh mà mỗi đỉnh là đầu mút của nhiều nhất một cạnh được chọn. Dạng tối đa hóa số cạnh matching trên cây được nêu trong [CSES — Tree Matching](https://cses.fi/problemset/task/1130).

### 13.1. Hai trạng thái về cạnh nối u với các con

Định nghĩa trong T_u, không tính cạnh cha–u:

~~~text
none[u]:
    số cạnh matching lớn nhất khi không chọn cạnh nào
    từ u xuống một con trực tiếp.

one[u]:
    số cạnh matching lớn nhất khi chọn đúng một cạnh
    từ u xuống một con trực tiếp.
~~~

none[u] không có nghĩa cả cây con không được chọn cạnh. Những cạnh nằm sâu bên dưới vẫn có thể được chọn.

one[u] không có nghĩa u được ghép với cha. Cạnh cha–u nằm ngoài phạm vi và do cha xử lý.

### 13.2. Không ghép u với con nào

Nếu không dùng cạnh u–v, con v có thể ghép với một con của nó hoặc không. Các cây con được chọn độc lập:

~~~text
base = tổng max(none[v], one[v])
none[u] = base
~~~

### 13.3. Ghép u với đúng một con x

Khi chọn cạnh u–x:

- Cộng 1 cho cạnh mới.
- Trong T_x, x không thể dùng thêm cạnh xuống con vì x đã ghép với u.
- Vì vậy buộc lấy none[x].
- Với các con v khác x, vẫn lấy tốt nhất của chúng.

Với một x cố định:

~~~text
candidate(x)
= 1 + none[x]
  + tổng max(none[v],one[v]) với v khác x
~~~

Dùng tổng base để thay một đóng góp:

~~~text
candidate(x)
= base - max(none[x],one[x]) + none[x] + 1
~~~

Sau đó:

~~~text
one[u] = max candidate(x)
trên các con x
~~~

Hướng ghép theo một con được chọn và thay đóng góp của con đó được giải thích trong [USACO Guide — DP on Trees](https://usaco.guide/gold/dp-trees).

Có thể tính base trong lượt đầu qua các con, rồi xét mọi candidate trong lượt thứ hai. Không tính lại tổng các con khác cho mỗi x.

### 13.4. Lá và trạng thái bất khả thi

Một lá có:

~~~text
none[u] = 0
one[u] = bất khả thi
~~~

Không có cạnh đi xuống để chọn đúng một cạnh.

Nếu đặt one[u] = 0, ta đã đổi định nghĩa thành một trạng thái cho phép không chọn cạnh. Giá trị tối đa cuối cùng có thể tình cờ không đổi ở vài ca, nhưng đếm cách hoặc truy vết theo trạng thái “đúng một” sẽ sai.

Có một thiết kế khác dùng trạng thái “tốt nhất với nhiều nhất một cạnh xuống con”; nó có thể cho giá trị 0 ở lá. Thiết kế đó cũng được phép nếu viết và dùng đúng định nghĩa. Không trộn công thức của “đúng một” với cơ sở của “nhiều nhất một”.

### 13.5. Vì sao không cộng mọi candidate?

Cây hình sao có tâm u và ba lá. Mỗi cạnh tâm–lá đều tạo được một matching gồm một cạnh.

Nhưng không thể chọn cả ba vì chúng cùng dùng u. Công thức phải lấy max theo **một con được ghép**, không cộng ba lợi ích độc lập.

Điều ràng buộc các nhánh là một quyền sử dụng đỉnh u. Trạng thái và bước gộp phải giữ quyền đó.

Đây là khác biệt với tập độc lập khi u bị bỏ: trong bài tập độc lập, chọn hai con không gây xung đột vì chúng không kề nhau.

### 13.6. Điều kiện từ cha được truyền xuống như thế nào?

Nếu cha chọn cạnh cha–u trong matching, u đã có một cạnh được dùng. Phần bên trong T_u buộc dùng none[u].

Nếu cha không chọn cạnh đó, nó có thể dùng max(none[u],one[u]).

Cạnh cha–u được đếm ở cha, đúng một lần. Không cộng 1 ở cả phía cha và phía con.

Mô tả rõ nơi đếm một đối tượng giúp tránh lặp cạnh trong nhiều bài DP trên cây.

## 14. Khi cần chọn đúng K đỉnh

Quay lại tập độc lập có trọng số, nhưng thêm yêu cầu chọn **đúng K đỉnh**.

Một giá trị skip/take mỗi u không cho biết phương án dùng bao nhiêu đỉnh. Phương án có tổng tốt hơn ở một cây con có thể dùng quá nhiều chỗ, làm phần còn lại không đạt đúng K.

Cần thêm chiều số lượng:

~~~text
dp[u][b][t]:
    tổng trọng số lớn nhất của tập độc lập trong T_u,
    chọn đúng t đỉnh,
    với b = 0 nếu bỏ u, b = 1 nếu chọn u.
~~~

### 14.1. Khởi tạo trước khi gộp con

Khi mới chỉ xét đỉnh u:

~~~text
dp tạm[0][0] = 0
dp tạm[1][1] = w[u] nếu K >= 1
mọi ô khác bất khả thi
~~~

Không đặt mọi ô bằng 0. Ví dụ một lá không thể có trạng thái chọn đúng hai đỉnh.

### 14.2. Ghép từng cây con như một phép phân bổ số lượng

Giả sử H[b][i] là kết quả của u cùng những cây con đã xử lý, dùng đúng i đỉnh.

Với con v, tạo mảng G mới toàn bất khả thi:

~~~text
với trạng thái b của u
với số lượng i đã dùng
với trạng thái c của v
với số lượng j ở T_v:

    nếu b = 1 và c = 1:
        bỏ vì cạnh u–v bị vi phạm

    nếu H[b][i] và dp[v][c][j] khả thi
    và i+j <= K:
        G[b][i+j] =
            max(G[b][i+j],
                H[b][i] + dp[v][c][j])
~~~

Sau khi xét đủ kết hợp, thay H bằng G rồi chuyển sang con tiếp theo.

Đỉnh u đã được tính trong khởi tạo H. Khi ghép con không cộng w[u] thêm lần nữa.

### 14.3. Vì sao cần một mảng mới khi gộp?

Nếu ghi trực tiếp vào H rồi tiếp tục đọc các ô vừa được cập nhật trong cùng lượt con v, có thể sử dụng T_v nhiều lần.

Mảng G tách:

- H: kết quả trước khi dùng con v.
- G: kết quả sau khi dùng con v đúng một lần.

Một số bài ba lô có thứ tự duyệt tại chỗ an toàn, nhưng cần chứng minh theo cặp chỉ số và trạng thái. Dùng hai mảng là lựa chọn dễ theo dõi khi mới thiết kế.

### 14.4. Đầu ra và độ phức tạp

Đáp án:

~~~text
max(dp[root][0][K], dp[root][1][K])
~~~

Nếu cả hai bất khả thi, không tồn tại tập hợp yêu cầu. Không trả 0 như thể tập rỗng là lời giải cho K > 0.

Một cận trên trực tiếp cho cách gộp là O(nK^2), bộ nhớ O(nK). Chặn số lượng theo min(K, kích thước phần đã xử lý) giúp giảm phần việc không cần thiết; cận chính xác còn tùy cách gộp và miền trạng thái.

Không khẳng định “DP trên cây luôn O(n)” khi vừa thêm một chiều K cùng vòng thử mọi cách chia i+j.

### 14.5. “Đúng”, “ít nhất” và “nhiều nhất” là những trạng thái khác nhau

Nếu dp lưu đúng t, bài hỏi nhiều nhất K lấy max theo t <= K ở gốc.

Nếu dp lưu nhiều nhất t, giá trị tại t có thể đã dùng ít hơn t. Dùng nó như một trạng thái đúng t có thể làm tổng số lượng không đúng.

Định nghĩa số lượng phải theo sát chuyển trạng thái và cách lấy đáp án.

## 15. Không được dùng 0 thay mọi trạng thái không tồn tại

Số 0 có thể là một giá trị hợp lệ, chẳng hạn tập rỗng hoặc tổng có số âm triệt tiêu.

Trong bài tối đa hóa có trạng thái bất khả thi, có thể:

- Lưu một cờ reachable riêng.
- Hoặc dùng một giá trị −INF nằm ngoài miền mọi kết quả hợp lệ.

Với tối thiểu hóa dùng +INF tương ứng.

### 15.1. Không cộng vào vô cực một cách vô điều kiện

Nếu −INF là giá trị rất nhỏ, cộng thêm một giá trị âm có thể tràn kiểu. Cũng có thể làm một ô không hợp lệ biến thành một số có vẻ hợp lệ nếu chọn sentinel không đủ xa.

Trước khi ghép:

~~~text
nếu một trong hai trạng thái bất khả thi:
    không xét chuyển này
ngược lại:
    cộng hai giá trị
~~~

Chọn INF theo cận bài và kiểu số, hoặc dùng cờ khả thi để không phụ thuộc giá trị đặc biệt.

### 15.2. Ví dụ với trọng số âm và chọn đúng số lượng

Một lá trọng số −5:

~~~text
chọn đúng 0 đỉnh: giá trị 0
chọn đúng 1 đỉnh: giá trị -5
chọn đúng 2 đỉnh: bất khả thi
~~~

Khởi tạo cả ba ô bằng 0 sẽ vừa bỏ mất giá trị âm bắt buộc, vừa tạo một phương án hai đỉnh không tồn tại.

### 15.3. Bắt buộc chọn ít nhất một đỉnh

Bài cơ bản cho tập rỗng, nên mọi trọng số âm trả 0. Nếu đề yêu cầu không rỗng, không thể giữ nguyên đầu ra rồi cho rằng 0 là đáp án.

Một hướng là thêm cờ “đã chọn ít nhất một đỉnh” và ghép bằng phép OR, đồng thời giữ cờ chọn/bỏ gốc để kiểm tra cạnh.

Không đặt skip[u] bất khả thi cho mọi lá nhằm cấm tập rỗng: một phương án không rỗng trên toàn cây vẫn có thể cần để một cây con lá hoàn toàn rỗng.

Điều kiện toàn cục phải được giữ trong trạng thái thích hợp rồi kiểm tra ở gốc, không cấm mọi phần rỗng cục bộ.

## 16. Tóm tắt thông tin nào nên truyền lên cha?

Có thể xem mỗi cây con gửi một thông điệp về phía cha.

| Dạng ràng buộc | Thông tin có thể cần trong thông điệp |
|---|---|
| Hai đầu cạnh không cùng được chọn | Gốc cây con chọn hay bỏ |
| Mỗi đỉnh được dùng bởi tối đa một cạnh | Gốc đã bận với một cạnh bên trong hay còn rảnh |
| Chọn đúng K đối tượng | Số lượng đã dùng |
| Kết nối một cấu trúc qua gốc cây con | Phần được chọn có nối với gốc hay không |
| Đỉnh chưa được phục vụ cần bên ngoài giúp | Nghĩa vụ còn chờ cha |
| Giới hạn khoảng cách đến đỉnh được chọn | Một khoảng cách hoặc trạng thái khoảng cách đủ phân biệt |
| Tô màu với cấm màu kề nhau | Màu của gốc cây con |
| Tính tổng hoặc đếm không có điều kiện biên | Có thể chỉ cần một giá trị |

Bảng là gợi ý đặt câu hỏi, không phải công thức sẵn cho mọi đề. Chỉ thêm thông tin mà phần ngoài thực sự dùng, và chứng minh rằng không có thông tin khác cần giữ.

### 16.1. Phân biệt trạng thái điều kiện và dữ liệu tiện tính

parent, depth, subtreeSize và order có thể hỗ trợ duyệt hoặc giới hạn vòng lặp, nhưng không nhất thiết là chiều trạng thái DP.

Ví dụ depth[u] cố định sau khi chọn gốc. Nếu không có ràng buộc nào phụ thuộc độ sâu của lựa chọn, không cần dp[u][depth[u]] chỉ để ghi lại một thông tin vốn đã biết.

Thêm chiều không cần thiết làm tốn thời gian và bộ nhớ, còn thiếu chiều cần thiết làm mất tính đúng.

### 16.2. Khi trạng thái có vẻ quá nhỏ

Thử tạo hai phương án trong T_u có cùng trạng thái và cùng hoặc khác giá trị, nhưng phản ứng khác với một lựa chọn ở cha.

Nếu có thể tìm được trường hợp như vậy, trạng thái đã gộp quá nhiều.

Ví dụ chỉ dùng best[u] cho tập độc lập thất bại vì một phương án đạt best có thể chọn u, phương án khác bỏ u. Trạng thái chọn/bỏ giải quyết đúng sự khác biệt cha nhìn thấy.

### 16.3. Khi trạng thái có vẻ quá lớn

Nếu hai giá trị của một chiều không làm thay đổi:

- Những trạng thái con được phép.
- Cách ghép ở cha.
- Điều kiện lấy đáp án.
- Giá trị mục tiêu cần xuất.

thì có thể chiều đó không cần được lưu.

Tuy nhiên, đừng xóa một chiều chỉ vì hai công thức trông giống nhau ở một vài ví dụ. Cần so tính tương thích trong mọi tình huống hợp lệ.

## 17. Thông tin từ phía cha và bài toán đổi gốc

DP từ con lên cha chỉ tóm tắt T_u theo gốc đã chọn. Nếu bài hỏi đáp án cho **mỗi đỉnh làm tâm hoặc làm gốc**, còn có phần cây nằm phía cha mà DP dưới u chưa thấy.

Ví dụ tính tổng khoảng cách từ mọi đỉnh đến toàn cây không thể chỉ lấy tổng khoảng cách trong cây con của từng u làm đáp án.

Kỹ thuật đổi gốc thường có hai lượt:

1. Tính thông tin từ các cây con đi lên.
2. Truyền thông tin bổ sung từ phía ngoài đi xuống.

Bài học này tập trung vào lượt đầu và cách thiết kế trạng thái. Khi mở rộng, nguyên tắc vẫn là xác định thông tin đi qua một cạnh.

### 17.1. Không dùng lại toàn bộ dp[cha] như một nhánh độc lập

dp[cha] tính trên cây con của cha thường đã bao gồm T_u. Nếu đưa nguyên dp[cha] xuống u rồi cộng dp[u], có thể đếm T_u hai lần.

Cần lấy đúng đóng góp **ngoài T_u**, có thể bằng tổng trừ đóng góp của u khi phép toán cho phép, hoặc prefix/suffix khi không có phép trừ thích hợp.

Làm rõ phạm vi của mỗi trạng thái giúp nhận ra lỗi đếm lặp này trước khi viết công thức đổi gốc.

### 17.2. Gốc không quan trọng với đáp án toàn cục của ví dụ chính

Bài tập độc lập không có yêu cầu theo gốc. Có thể tiền xử lý từ một gốc khác, dùng cùng định nghĩa take/skip và lấy max tại gốc mới.

Giá trị tối ưu phải giữ nguyên, dù các ô trung gian thay đổi. Đây là một phép đối chiếu hữu ích khi tự kiểm tra cài đặt.

## 18. Bộ ca kiểm thử cho chương trình tập độc lập

Các ca sau theo định dạng phần 9 và độc lập với nhau. Kết quả dự kiến được suy ra bằng tay; bài học không khẳng định mã đã được chạy hay được hệ thống chấm chấp nhận.

### Ca A: một đỉnh dương

~~~text
1
7
~~~

Tổng tối ưu 7, chọn {1}.

Ca này kiểm tra cơ sở lá và cách lấy đáp án ở gốc.

### Ca B: một đỉnh âm, được phép rỗng

~~~text
1
-5
~~~

Tổng tối ưu 0, tập rỗng. Hai dòng đầu của đầu ra minh họa là 0 và 0; dòng danh sách sau đó để trống.

Trạng thái take[1] vẫn phải là −5. Kết quả 0 đến từ việc chọn skip, không phải sửa take thành 0.

### Ca C: tham lam trọng số riêng không đủ

~~~text
3
7 5 5
1 2
1 3
~~~

Tổng tối ưu 10, chọn {2,3}. Chọn đỉnh có trọng số riêng lớn nhất là 1 chỉ cho tổng 7.

### Ca D: phải phối hợp trạng thái khác nhau giữa các con

~~~text
3
-10 6 -2
1 2
1 3
~~~

Tổng tối ưu 6, chọn {2}.

Khi bỏ gốc, cần chọn con 2 và bỏ con 3. Công thức chỉ xét chọn mọi con hoặc bỏ mọi con sẽ trả không đúng.

### Ca E: mọi trọng số âm

~~~text
4
-3 -1 -4 -2
1 2
2 3
3 4
~~~

Tổng tối ưu 0, chọn rỗng theo hợp đồng.

Nếu đề yêu cầu không rỗng, bài này có đáp án khác. Không dùng ca này để kết luận tập rỗng hợp lệ trong mọi phiên bản của bài.

### Ca F: nhiều phương án hòa

~~~text
2
0 0
1 2
~~~

Tổng tối ưu 0. Có ba tập tối ưu: {}, {1}, {2}.

Chương trình hòa chọn skip trả tập rỗng. Không được kết luận bài có một phương án chỉ vì chương trình xuất một tập.

### Ca G: truy vết phải tôn trọng cha

~~~text
2
10 9
1 2
~~~

Tổng tối ưu 10, chọn {1}.

take[2] > skip[2], nhưng không được chọn 2 vì gốc đã chọn. Ca này phát hiện cách truy vết bằng việc lấy mọi đỉnh có take lớn hơn skip.

### Ca H: đường có nhiều phương án tối ưu

~~~text
4
4 -5 4 4
1 2
2 3
3 4
~~~

Tổng tối ưu 8. Các tập {1,3} và {1,4} đều hợp lệ.

Theo quy tắc hòa chọn skip tại từng bước của mã, một đầu ra dự kiến là {1,4}. Nếu một lời giải khác trả {1,3}, cần kiểm tra tổng và tính hợp lệ thay vì bác vì khác nhãn.

### Ca I: tổng vượt 32 bit

~~~text
5
1000000000 1000000000 1000000000 1000000000 1000000000
1 2
1 3
1 4
1 5
~~~

Tổng tối ưu 4000000000, chọn bốn lá {2,3,4,5}.

Từng trọng số nằm trong int 32 bit, nhưng tổng thì không.

### Ca J: cây đường dài và cây hình sao lớn

Hai kiểu hình học nên có trong kiểm thử hiệu năng:

- Đường 1–2–...–n: phát hiện đệ quy quá sâu và việc truy vết đi lại nhiều lần.
- Sao có n−1 lá: phát hiện vòng lặp lồng qua mọi cặp con gây bậc hai.

Mã ở phần 9 dùng order không đệ quy và mỗi lần quét danh sách kề có tổng độ dài O(n).

## 19. Đối chiếu bằng vét cạn trên cây rất nhỏ

Với n nhỏ, chẳng hạn không quá khoảng 18 đến 20 tùy môi trường, có thể duyệt mọi tập con bằng bitmask.

Với mỗi mask:

1. Kiểm tra mọi cạnh u–v.
2. Nếu cả hai đầu có bit 1, bỏ mask.
3. Nếu hợp lệ, cộng trọng số những bit 1.
4. Cập nhật tổng lớn nhất và một phương án đạt được.

Mask 0 là tập rỗng và phải được xét trong phiên bản bài học.

So giá trị tối ưu với DP. Nếu chương trình xuất phương án, kiểm tra thêm:

- Không có nhãn ngoài 1..n hoặc nhãn lặp.
- Không cạnh nào có cả hai đầu được chọn.
- Tổng trọng số của nhãn xuất bằng giá trị đã in.
- Giá trị đó khớp tối ưu vét cạn.

Không yêu cầu hai phương án có cùng tập nhãn nếu tồn tại nhiều nghiệm tối ưu.

### 19.1. Kiểm tra trạng thái có điều kiện

Không chỉ so đáp án toàn cây. Trên từng T_u nhỏ, có thể vét cạn riêng và chia tập con theo việc chứa u hay không.

So:

~~~text
tối ưu khi bỏ u  với skip[u]
tối ưu khi chọn u với take[u]
~~~

Một trạng thái sai có thể chưa làm sai đáp án gốc ở một ca, vì nó không được dùng hoặc bị trạng thái khác lớn hơn che đi. So từng trạng thái giúp phát hiện sớm lỗi cơ sở và phạm vi.

### 19.2. Dữ liệu ngẫu nhiên nên chạm vào nhiều quyết định

Sinh trọng số từ một miền hẹp gồm âm, 0 và dương để thường xuất hiện:

- take âm nhưng vẫn phải tồn tại.
- Hai trạng thái hòa.
- Có con nên chọn, có con nên bỏ.
- Phương án rỗng tối ưu.
- Nhiều phương án cùng tổng.

Với cây ngẫu nhiên, có thể cho mỗi đỉnh i từ 2 đến n nối với một cha trong 1..i−1, rồi hoán vị nhãn để không vô tình dựa vào nhãn cha nhỏ hơn con trong lời giải.

### 19.3. Các phép biến đổi kiểm tra bổ sung

Đối với giá trị tối ưu của bài cơ bản:

- Đảo thứ tự dòng cạnh không làm đổi đáp án.
- Đảo hai đầu một cạnh vô hướng không làm đổi đáp án.
- Đổi nhãn đồng thời cho trọng số, cạnh và tập phương án không làm đổi giá trị.
- Chọn gốc tiền xử lý khác không làm đổi giá trị tối ưu.
- Nhân mọi trọng số với cùng một hằng số dương làm đáp án nhân hằng số đó.

Đáp án không đổi không có nghĩa các mảng take/skip tại cùng nhãn phải giữ nguyên sau đổi gốc, vì phạm vi T_u đã thay đổi.

Kiểm thử giúp tìm phản ví dụ; chứng minh theo trạng thái vẫn cần để khẳng định thuật toán cho mọi dữ liệu hợp lệ.

## 20. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Kiểm tra trước |
|---|---|
| Sai ở n=1 | Cơ sở lá và đầu ra tại gốc |
| Sai khi có trọng số âm | take có bị thay thành max(0,w[u]) hoặc dùng kiểu không dấu không? |
| Sai ở cây có nhiều con khác lợi ích | Có viết tổng của max, hay max của hai tổng? |
| Tập xuất có hai đỉnh kề nhau | Truy vết có truyền quyết định của cha không? |
| Giá trị DP đúng nhưng tổng nhãn xuất sai | Có chọn trạng thái tương thích và xử lý hòa nhất quán không? |
| Sai trên tổng lớn | Trọng số và giá trị DP có dùng long long xuyên suốt không? |
| Chương trình treo trên cây đường | Đệ quy sâu hoặc đi ngược cạnh cha |
| Chậm trên cây hình sao | Có quét lại mọi con cho mỗi lựa chọn con không? |
| Đếm cách sai ở lá | Tích rỗng có được khởi tạo 1 không? |
| Đếm cách sai khi hòa | Có cộng số cách của các trường hợp khác nhau không? |
| Chọn đúng K cho ra 0 ở trạng thái không tồn tại | Có khởi tạo bất khả thi thay vì 0 không? |
| Matching chọn nhiều cạnh chung u | Có ghép độc lập những lựa chọn cạnh tranh tại u không? |
| Sai chỉ khi đổi thứ tự kề | Có đọc DP con trước khi nó hoàn tất không? |
| Thêm visited mà bài đồ thị vẫn sai | Ràng buộc cạnh chéo có phá tính độc lập các cây con không? |

Khi debug, ghi với từng u:

~~~text
u parent[u] weight[u] skip[u] take[u]
~~~

Với một ca rất nhỏ, liệt kê những tập tương ứng hai trạng thái. Nếu giá trị không khớp định nghĩa, sửa chỗ chuyển hoặc khởi tạo.

Nếu định nghĩa trạng thái tự nó không cung cấp đủ thông tin cha cần, thêm dữ liệu vào trạng thái trước khi sửa các hằng số trong công thức.

## 21. Bài tự luyện về định nghĩa trạng thái

Các tình huống dưới đây độc lập. Hãy viết phạm vi, điều kiện và giá trị lưu trước khi tính.

### Tình huống 1: chọn đỉnh

Cây gốc 1 có cạnh 1–2, 1–3, 2–4. Trọng số lần lượt:

~~~text
w[1..4] = 4,5,2,6
~~~

Tính skip và take tại từng đỉnh, rồi khôi phục một tập tối ưu.

### Tình huống 2: cùng cây, đổi điều kiện

Mọi chi phí đều bằng 1. Cần chọn ít đỉnh nhất để mỗi cạnh có ít nhất một đầu được chọn.

Nếu bỏ 1, đỉnh 2 và 3 có được tự chọn trạng thái tốt hơn của chúng không? Vì sao?

### Tình huống 3: đếm thay vì tối ưu

Cây là đường 1–2–3. Đếm số tập độc lập, tính cả tập rỗng.

Viết ways0 và ways1, chú ý cơ sở lá là số cách chứ không phải trọng số.

### Tình huống 4: quyền ghép chung tại gốc

Một cây hình sao có tâm 1 và bốn lá. Cần chọn số cạnh matching lớn nhất.

Có thể lấy một cạnh tốt nhất từ mỗi lá rồi cộng lại không? Trạng thái ở gốc cần giữ hạn chế gì?

### Tình huống 5: điều kiện không rỗng

Một cây chỉ có đỉnh u trọng số −3. So sánh:

- Phiên bản cho phép rỗng.
- Phiên bản bắt buộc chọn ít nhất một đỉnh.

Có nên thay take[u] bằng 0 trong một trong hai phiên bản không?

## 22. Tự đối chiếu

### Tình huống 1

Lá 3 có (skip,take) = (0,2). Lá 4 có (0,6).

Đỉnh 2:

~~~text
skip[2] = max(0,6) = 6
take[2] = 5 + 0 = 5
~~~

Gốc 1:

~~~text
skip[1] = max(6,5) + max(0,2) = 8
take[1] = 4 + 6 + 0 = 10
~~~

Đáp án 10, chọn {1,4}. Đỉnh 2 bị bỏ để 1 và 4 có thể cùng được chọn; chúng không kề nhau.

### Tình huống 2

Không. Nếu bỏ 1, cạnh 1–2 buộc chọn 2 và cạnh 1–3 buộc chọn 3.

Quy tắc của phủ cạnh khác với tập độc lập. Với chi phí 1, có thể chọn {1,2}, tổng 2, hoặc {2,3}, tổng 2; cả hai phủ đủ ba cạnh.

Sự có mặt của nhiều phương án không ảnh hưởng giá trị tối thiểu, nhưng ảnh hưởng nếu đề yêu cầu đếm.

### Tình huống 3

Tại lá 3: ways0=1, ways1=1.

Tại 2:

~~~text
ways0[2] = 1 + 1 = 2
ways1[2] = 1
~~~

Tại 1:

~~~text
ways0[1] = 2 + 1 = 3
ways1[1] = 2
~~~

Tổng 5 tập: {}, {1}, {2}, {3}, {1,3}.

### Tình huống 4

Không thể cộng bốn cạnh tâm–lá vì chúng chung đầu mút 1. Matching lớn nhất có một cạnh.

Trạng thái và chuyển tại gốc phải giữ điều kiện “chọn nhiều nhất một cạnh đi xuống”, hoặc chia rõ none và one rồi lấy max hợp lệ.

### Tình huống 5

Cho phép rỗng: đáp án 0 từ skip[u].

Bắt buộc không rỗng: đáp án −3 từ phương án {u}.

Trong cả hai trường hợp, take[u] = −3 vì đã định nghĩa nó là bắt buộc chọn u. Thay take bằng 0 làm mất ý nghĩa trạng thái.

## 23. Cách viết lời giải để người đọc kiểm tra được

Một lời giải DP trên cây nên trình bày theo thứ tự:

1. Chọn gốc và định nghĩa phạm vi T_u.
2. Giải thích điều gì ở biên cha–con ảnh hưởng việc ghép.
3. Định nghĩa từng trạng thái bằng một câu đầy đủ.
4. Viết cơ sở, gồm cả trường hợp bất khả thi.
5. Dẫn công thức từ những trạng thái con tương thích.
6. Giải thích vì sao các phần ghép độc lập, hoặc cách xử lý ràng buộc chung.
7. Nêu lịch tính con trước cha và đầu ra ở gốc.
8. Nếu cần, mô tả truy vết và phá hòa.
9. Chứng minh theo quy nạp trên cây con.
10. Phân tích số trạng thái, chi phí gộp, bộ nhớ và kiểu số.

Không cần thuộc lòng một bộ công thức cho mọi bài. Cần biết phần ngoài phân biệt những phương án trong cây con bằng thông tin nào, rồi giữ đúng thông tin đó.

## 24. Tài liệu đọc thêm

- [USACO Guide — DP on Trees](https://usaco.guide/gold/dp-trees): một cách tiếp cận DP từ cây có gốc và ví dụ ghép cặp.
- [AtCoder Educational DP — Independent Set](https://atcoder.jp/contests/dp/tasks/dp_p): luyện trạng thái chọn/bỏ trong bài đếm tập độc lập.
- [CSES — Tree Matching](https://cses.fi/problemset/task/1130): luyện tình huống các nhánh cạnh tranh một quyền sử dụng đỉnh.
- [CP-Algorithms — Introduction to Dynamic Programming](https://cp-algorithms.com/dynamic_programming/intro-to-dp.html): cơ sở lưu trạng thái và lịch tính theo phụ thuộc.

Một trạng thái tốt nén được các phương án trong cây con mà vẫn giữ mọi điều cha cần biết. Khi phạm vi và điều kiện biên đã rõ, công thức ghép và thứ tự tính có thể được suy ra từ cấu trúc cây.
