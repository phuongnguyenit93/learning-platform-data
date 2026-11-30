# Khóa phân cách, sao chép khóa và liên kết giữa các lá

## 1. Vì sao cây nhiều nhánh cần khóa phân cách?

Một **cây tìm kiếm nhị phân** chỉ có tối đa hai nhánh con tại mỗi nút. Khi dữ liệu nằm trên đĩa hoặc trong các trang bộ nhớ có kích thước lớn, đi qua quá nhiều mức cây làm tăng số lần đọc trang. **Cây nhiều nhánh**, đặc biệt là **B-tree** và **B+ tree**, giảm chiều cao bằng cách cho mỗi nút có nhiều khóa và nhiều con.

Trong các cây này, khóa ở nút trong thường làm nhiệm vụ **phân chia miền giá trị** để quyết định phải đi xuống nhánh nào. Ở B+ tree, dữ liệu hoặc con trỏ tới bản ghi thường nằm ở các **lá**, còn nút trong giữ các **khóa phân cách (separator keys)** để định tuyến. Các lá còn có thể nối với nhau thành một danh sách có thứ tự, giúp truy vấn theo khoảng hiệu quả.

Ba ý tưởng cần phân biệt:

1. **Khóa phân cách:** giá trị ở nút trong dùng để chia miền khóa giữa các cây con.
2. **Sao chép khóa (copy-up):** khi tách lá B+ tree, một khóa được đưa lên nút cha làm separator nhưng **vẫn còn ở lá**.
3. **Liên kết lá (leaf links):** con trỏ next/prev nối các lá theo thứ tự khóa để quét tuần tự qua nhiều trang lá.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Cây nhiều nhánh** này tập trung vào cách nút trong định tuyến, cách separator được duy trì qua split và cách liên kết lá hỗ trợ range query.

Sau bài học, bạn có thể:

- Giải thích vai trò của separator trong B-tree/B+ tree.
- Phân biệt quy ước separator **min-right** và **max-left**.
- Phân biệt copy-up trong B+ tree với việc đưa median lên trong B-tree.
- Mô tả cách split lá cập nhật separator và liên kết next/prev.
- Giải thích vì sao tìm kiếm theo khoảng bắt đầu ở một lá rồi đi qua các lá kế tiếp.
- Nhận diện các bất biến cần giữ khi chèn, xóa, mượn và gộp trang.
- Phân tích chi phí tìm kiếm điểm, quét khoảng và bộ nhớ.

## 2. Cấu trúc nhiều nhánh: một nút có nhiều khóa và nhiều con

Trong một nút tìm kiếm nhiều nhánh, các khóa được lưu theo thứ tự tăng:

\[
k_1<k_2<\cdots<k_r.
\]

Các khóa này chia không gian thành tối đa r+1 miền, tương ứng với các cây con:

~~~text
                  [ k1 | k2 | k3 ]
                 /     |    |     \
               C0     C1   C2      C3
~~~

Với quy ước separator min-right ở mục 3, các miền khóa là:

| Cây con | Miền khóa |
| --- | --- |
| C0 | \(key<k_1\) |
| C1 | \(k_1\le key<k_2\) |
| C2 | \(k_2\le key<k_3\) |
| C3 | \(key\ge k_3\) |

Khi tra cứu một khóa x, ta so sánh x với các separator để chọn **đúng một con**. Sau đó lặp lại ở nút con cho đến khi tới lá.

### 2.1. Fanout và số separator

Nếu một nút có tối đa **m con**, nó cần tối đa **m−1 separator** để chia các miền:

\[
\boxed{\#children=\#separators+1}
\]

Đây là bất biến cơ bản của nút trong có đủ các miền con. Nút có thể chưa đầy, nhưng nếu có r separator thì phải có r+1 con.

**Fanout** là số con tối đa của một nút trong. Fanout lớn làm cây thấp hơn, nhưng mỗi nút phải chứa và tìm trong nhiều separator hơn. Trong hệ thống lưu trữ, kích thước trang, kích thước khóa và con trỏ ảnh hưởng trực tiếp fanout thực tế.

### 2.2. Ví dụ một nút định tuyến

Giả sử nút trong có separator [20, 35, 60]:

~~~text
                 [20 | 35 | 60]
                /    |    |    \
              C0    C1   C2     C3
~~~

Với min-right:

- Khóa 12 đi C0.
- Khóa 20 đi C1.
- Khóa 34 đi C1.
- Khóa 35 đi C2.
- Khóa 59 đi C2.
- Khóa 60 đi C3.

**Quy tắc bằng separator:** khi x bằng separator, đi sang **cây con bên phải** của separator đó. Điều này tương ứng với miền \([k_i,k_{i+1})\).

## 3. Hai quy ước separator thường gặp

Không phải mọi cài đặt B-tree/B+ tree dùng cùng một quy ước. Cần đọc hợp đồng của cấu trúc trước khi viết tìm kiếm, split hoặc xóa.

### 3.1. Min-right: separator là khóa nhỏ nhất của cây con bên phải

Đây là quy ước được dùng xuyên suốt các ví dụ và mã trong bài.

Với các con C0, C1, ..., Cr và separator s1, ..., sr:

\[
s_i=\min(C_i),\qquad i=1,\ldots,r.
\]

Các miền:

\[
C_0:\ x<s_1
\]

\[
C_i:\ s_i\le x<s_{i+1}
\]

\[
C_r:\ x\ge s_r.
\]

Vì khóa bằng separator thuộc miền bên phải, tìm chỉ số con thường dùng **upper_bound** hoặc hàm **bisect_right**.

### 3.2. Max-left: separator là khóa lớn nhất của cây con bên trái

Một cài đặt khác lưu:

\[
s_i=\max(C_{i-1}).
\]

Khi đó miền có dạng:

- C0: \(x\le s_1\).
- Ci: \(s_i<x\le s_{i+1}\).
- Cr: \(x>s_r\).

Khóa bằng separator được định tuyến về **cây con bên trái**. Khi cài đặt tìm kiếm, cần dùng quy tắc lower/upper bound tương ứng.

### 3.3. Không trộn hai quy ước

| Việc cần làm | Min-right | Max-left |
| --- | --- | --- |
| Giá trị separator | Min của con phải | Max của con trái |
| Khóa bằng separator | Đi phải | Đi trái |
| Cập nhật separator khi min con phải đổi | Có thể phải cập nhật | Không trực tiếp theo định nghĩa này |
| Cập nhật separator khi max con trái đổi | Không trực tiếp theo định nghĩa này | Có thể phải cập nhật |

Nếu phần tìm kiếm dùng min-right nhưng phần split lại ghi max-left, khóa đúng tại ranh giới có thể đi nhầm cây con. Hậu quả thường khó nhận ra nếu chỉ thử khóa nằm giữa các separator.

## 4. Separator không nhất thiết là bản ghi dữ liệu

Trong B+ tree, cần phân biệt **giá trị dùng để định tuyến** với **bản ghi thực**.

- **Lá:** giữ khóa dữ liệu và giá trị hoặc con trỏ tới record.
- **Nút trong:** giữ separator và con trỏ tới các nút con.

Một separator có thể là **bản sao của khóa trong lá** hoặc là **giá trị ranh giới** được suy ra từ cây con, tùy cài đặt. Nó không nhất thiết mang payload của bản ghi.

~~~text
Nút trong:
            [20 | 35]
            /   |   \
          P0   P1   P2

Lá:
P0: [5, 10, 15]
P1: [20, 25, 30]
P2: [35, 40, 45]
~~~

Theo min-right, separator 20 là khóa nhỏ nhất của P1; separator 35 là khóa nhỏ nhất của P2. Các khóa 20 và 35 vẫn tồn tại ở lá, vì lá giữ dữ liệu.

**Điểm cần nhớ:** một giá trị khóa có thể xuất hiện ở nút trong với vai trò separator và ở lá với vai trò khóa dữ liệu. Hai lần xuất hiện có vai trò khác nhau, không phải hai bản ghi dữ liệu độc lập.

## 5. Copy-up trong B+ tree: sao chép separator lên cha

Khi một lá vượt sức chứa, B+ tree tách lá thành hai lá. Với quy ước min-right, **khóa đầu tiên của lá phải mới** được sao chép lên nút cha làm separator.

### 5.1. Ví dụ trước khi split

Giả sử một lá chứa:

~~~text
Leaf L:
[5, 10, 15, 20, 25, 30]
~~~

Với sức chứa minh họa là **5 khóa**, khi thêm khóa thứ sáu lá phải tách. Sau khi phân chia:

~~~text
Leaf trái L:  [5, 10, 15]
Leaf phải R:  [20, 25, 30]
~~~

Khóa nhỏ nhất ở lá phải là 20. Ta **copy 20 lên cha**:

~~~text
                 [20]
                /    \
     L: [5,10,15]    R: [20,25,30]
~~~

Khóa 20 có hai vai trò:

- Ở nút cha: separator để chọn L hay R.
- Ở lá R: khóa dữ liệu thực, gắn với record hoặc payload.

Đây là **copy-up**, không phải move-up khỏi lá.

### 5.2. Vì sao khóa vẫn phải ở lá?

Nếu bỏ 20 khỏi lá R sau khi đưa lên cha, B+ tree có thể mất bản ghi dữ liệu 20, vì nút trong chỉ dùng để định tuyến. Với cấu trúc B+ tree thông dụng, **tất cả khóa dữ liệu nằm ở lá**; do đó separator sao chép lên cha phải giữ nguyên khóa dữ liệu ở lá.

### 5.3. Thêm separator và con trỏ con

Giả sử trước đó cha đang có các con P0, P1 và separator [40]. Một lá P0 tách thành L và R:

~~~text
Trước:
              [40]
             /    \
           P0      P1

Sau khi P0 split:
              [20 | 40]
             /    |    \
            L     R     P1
~~~

Cha phải nhận thêm:

- Một separator mới 20.
- Một con trỏ tới lá phải R.

Số con tăng 1, số separator tăng 1, nên quan hệ **children = separators + 1** vẫn đúng.

## 6. Copy-up khác với promote median trong B-tree

Thuật ngữ “đưa khóa lên cha” dễ gây nhầm vì B-tree và B+ tree có cách lưu bản ghi khác nhau.

### 6.1. B+ tree: khóa dữ liệu vẫn nằm ở lá

Trong ví dụ split lá:

~~~text
Lá trái: [5, 10, 15]
Lá phải: [20, 25, 30]

Cha nhận separator: 20
Lá phải vẫn giữ khóa dữ liệu: 20
~~~

Separator là **bản sao** để định tuyến. Bản ghi 20 vẫn ở lá.

### 6.2. B-tree: median được move-up

Trong B-tree, khóa và bản ghi có thể nằm cả ở nút trong lẫn lá. Khi một nút đầy được tách, khóa median thường được **đưa lên cha và loại khỏi hai nút con**:

~~~text
Nút đầy:
[10 | 20 | 30 | 40 | 50]

Promote median:
              [30]
             /    \
       [10 | 20]  [40 | 50]
~~~

Ở ví dụ B-tree này, khóa 30 được chuyển lên nút cha; nó không còn nằm trong nút con trái hoặc phải. Bản ghi tương ứng có thể nằm ngay ở nút cha.

### 6.3. So sánh

| Đặc điểm | B-tree | B+ tree |
| --- | --- | --- |
| Bản ghi dữ liệu | Có thể ở nút trong và lá | Thường tập trung ở lá |
| Separator trong nút trong | Có thể là khóa dữ liệu được promote | Thường là bản sao/fence key để định tuyến |
| Split lá | Tùy biến thể; không có quy tắc chung copy-up của B+ tree | Thường copy separator lên cha và giữ khóa ở lá |
| Quét tuần tự theo khóa | Có thể cần traversal qua cây | Leaf links hỗ trợ quét lá liên tiếp |

**Không áp dụng quy tắc copy-up của B+ tree cho mọi B-tree.** Khi học hoặc triển khai, cần xác định loại cây và quy tắc separator cụ thể.

## 7. Split nút trong của B+ tree

Khi một nút trong vượt sức chứa, bản thân nút trong cũng phải split. Với min-right, separator giữa được **đưa lên cha** để chia hai nhóm con.

### 7.1. Ví dụ split nút trong

Giả sử nút trong có bốn separator và năm con:

~~~text
              [20 | 40 | 60 | 80]
             /    |    |    |    \
            P0   P1   P2   P3    P4
~~~

Tách quanh separator 60:

~~~text
Nút trái:  [20 | 40]  với các con P0, P1, P2
Nút phải:  [80]      với các con P3, P4

Separator 60 được đưa lên cha.
~~~

Khác với split lá, separator 60 **được loại khỏi nút trong vừa tách** để làm ranh giới giữa hai nút mới. Nếu 60 là khóa dữ liệu trong B+ tree, bản ghi 60 vẫn được lưu ở một lá bên dưới; nút trong chỉ giữ bản sao định tuyến.

### 7.2. Vì sao không copy separator theo cách giống split lá?

Nút trong đã lưu separator để chia **các miền con**. Khi tách nút trong, separator giữa trở thành ranh giới ở cấp cha; giữ nó đồng thời trong cả hai nút con có thể tạo một miền trùng lặp hoặc sai quan hệ giữa số con và separator.

Vì vậy:

- **Split lá:** copy khóa min-right lên cha, khóa dữ liệu vẫn ở lá.
- **Split nút trong:** promote separator giữa lên cha, loại separator đó khỏi hai nút trong mới; các con được chia theo ranh giới.

Chi tiết chỉ số median và số khóa ở mỗi bên phụ thuộc **fanout tối đa, mức lấp tối thiểu và quy ước split** của cài đặt.

## 8. Root split và tăng chiều cao

Nếu nút bị split là **gốc**, không có cha cũ để nhận separator. Ta tạo một gốc mới:

~~~text
Trước:
           Leaf root
       [5, 10, 15, 20, 25, 30]

Sau:
                 [20]       <- root mới
                /    \
      [5, 10, 15]    [20, 25, 30]
~~~

Chiều cao cây tăng thêm một mức. Trong B+ tree, các lá vẫn ở cùng độ sâu; hai lá mới trở thành con của root mới.

Nếu nút trong ở root bị split, root mới cũng chứa separator được promote và hai nút trong mới làm con. Root mới có thể chỉ có hai con dù fanout tối đa lớn hơn.

### 8.1. Vì sao root là trường hợp đặc biệt?

- Nút không phải root luôn có một cha để nhận separator và con trỏ mới.
- Root không có cha; phải cấp phát root mới.
- Root mới cần cập nhật metadata của cây, ví dụ page ID, root pointer hoặc metadata lưu trữ.
- Nếu cấu trúc được ghi trên đĩa, việc công bố root mới cần nhất quán với transaction/recovery.

## 9. Liên kết giữa các lá (leaf links)

B+ tree thường nối các lá theo thứ tự khóa. Mỗi lá có thể lưu:

- **next:** lá kế tiếp có miền khóa lớn hơn.
- **prev:** lá trước đó có miền khóa nhỏ hơn (nếu dùng danh sách liên kết đôi).

~~~text
Root:
              [20 | 35]
             /    |    \
            P0    P1    P2

Leaf chain:
P0 [5, 10, 15] <-> P1 [20, 25, 30] <-> P2 [35, 40, 45]
~~~

Leaf links không thay thế con trỏ con trong cây. Chúng là **một lớp liên kết bổ sung** để đi ngang giữa các lá mà không phải quay lại root rồi tìm lại từ đầu.

### 9.1. Liên kết đơn hay đôi?

- Danh sách **đơn** chỉ cần next, tiết kiệm một con trỏ/trang.
- Danh sách **đôi** có cả next và prev, hỗ trợ quét ngược và di chuyển hai chiều.

Nếu dùng liên kết đôi, phải giữ bất biến:

\[
L.next=R\Longleftrightarrow R.prev=L.
\]

Với liên kết đơn, không có prev để kiểm tra chiều ngược; thao tác đi ngược cần một đường khác hoặc tìm lại từ root.

### 9.2. Bất biến thứ tự lá

Với chuỗi lá L0, L1, ..., Lq:

- Mọi khóa trong Li nhỏ hơn mọi khóa trong Li+1, theo quy tắc khóa duy nhất hoặc composite key đã chọn.
- Li.next = L(i+1).
- Nếu liên kết đôi, L(i+1).prev = Li.
- Lá đầu tiên có prev=None; lá cuối cùng có next=None.
- Mỗi lá trong cây xuất hiện **đúng một lần** trong leaf chain.

Leaf links phải phản ánh cùng thứ tự với phép duyệt cây theo thứ tự tăng. Nếu cây được split hoặc merge mà quên sửa liên kết lá, tìm kiếm điểm có thể vẫn đúng nhưng range scan có thể bỏ sót hoặc trả trùng dữ liệu.

## 10. Truy vấn theo khoảng: tìm một lần, quét nhiều lá

Giả sử cần lấy tất cả khóa trong đoạn đóng \([18,38]\). Cách làm trong B+ tree:

1. Dùng root và các separator để tìm **lá có thể chứa khóa 18**.
2. Trong lá đó, tìm vị trí đầu tiên có khóa ≥ 18.
3. Đọc tuần tự các khóa còn lại trong lá.
4. Khi hết lá, đi theo **next** sang lá kế tiếp.
5. Dừng khi gặp khóa > 38 hoặc hết chuỗi lá.

~~~text
Root:
              [20 | 35]
             /    |    \
            P0    P1    P2

Leaf chain:
P0 [5, 10, 15] -> P1 [20, 25, 30] -> P2 [35, 40, 45]
      bắt đầu tìm 18
      (bỏ 5,10,15)
                   trả 20,25,30
                                        trả 35, dừng trước 40
~~~

Kết quả là **20, 25, 30, 35**. Ta không cần quay lại root cho từng khóa; chỉ cần một lần định vị ban đầu và tiếp tục qua các lá.

### 10.1. Range scan có điều kiện biên

Với khoảng \([low,high]\), truy vấn lấy cả hai biên:

\[
low\le key\le high.
\]

Với khoảng nửa mở \([low,high)\):

\[
low\le key<high.
\]

Điều kiện dừng phải khớp với hợp đồng truy vấn. Nếu dùng điều kiện **key >= high** làm điều kiện dừng cho khoảng nửa mở, khóa đúng bằng high không được trả về.

### 10.2. Độ phức tạp

Gọi:

- f: fanout trung bình của nút trong.
- N: số khóa trong cây.
- P: số trang lá phải đọc để trả kết quả.
- K: số bản ghi thực sự trả về.

Chiều cao cây B+ tree có thứ tự tăng theo log cơ số f:

\[
O(\log_f N).
\]

Một range scan có chi phí gần:

\[
\boxed{O(\log_f N+P+K)}
\]

trong mô hình có tính cả việc xử lý từng bản ghi; nếu mỗi trang lá chứa B khóa và dữ liệu được quét theo khối, số lần đọc trang gần \(O(\log_f N+P)\), còn chi phí xuất K bản ghi là O(K).

**Lưu ý:** Đây là phân tích theo fanout/trang và số bản ghi trả về; thời gian thực tế còn phụ thuộc cache, kích thước trang, I/O và độ phân mảnh.

## 11. Tìm kiếm điểm và tìm kiếm khoảng khác nhau thế nào?

| Truy vấn | Cách đi | Vai trò leaf links |
| --- | --- | --- |
| Tìm một khóa k | Root → một con mỗi mức → một lá → tìm trong lá | Thường không cần |
| Tìm mọi khóa ≥ k | Root định vị lá đầu → tìm vị trí trong lá → đi next | Cần |
| Tìm khoảng [a,b] | Định vị lá chứa a → quét tới b | Cần |
| Quét toàn bộ chỉ mục tăng dần | Tìm lá trái nhất → theo next tới cuối | Là đường đi chính |
| Quét ngược | Định vị lá cuối → theo prev | Cần liên kết đôi hoặc cơ chế khác |

Nếu không có leaf links, vẫn có thể duyệt cây theo inorder hoặc dùng stack để quay lại cha và tìm lá kế tiếp. Nhưng việc phải quay qua các nút trong làm range scan phức tạp hơn và thường tốn nhiều thao tác định tuyến hơn.

### 11.1. Vì sao không tìm lại root cho từng lá?

Giả sử một khoảng chạm 100 trang lá. Nếu mỗi lần muốn sang trang tiếp theo đều quay về root rồi định tuyến lại, ta lặp chi phí \(O(\log_f N)\) tới 100 lần. Với leaf links, ta chỉ trả chi phí định vị ban đầu rồi đi qua các trang kế tiếp bằng liên kết.

### 11.2. Khi lá có nhiều khóa

Trong một lá, khóa thường được lưu theo thứ tự. Ta có thể dùng binary search để tìm vị trí bắt đầu, sau đó quét tuyến tính từ vị trí đó tới cuối lá. Khi sang lá kế tiếp, tiếp tục từ đầu lá.

Với sức chứa B khóa/lá, tìm vị trí trong lá tốn O(log B) phép so sánh nếu dùng binary search; quét K khóa tốn O(K) phép xử lý.

## 12. Cập nhật separator khi khóa nhỏ nhất thay đổi

Với min-right, separator của một cạnh tới cây con phải phải bằng **khóa nhỏ nhất của cây con ấy**:

\[
s_i=\min(C_i).
\]

Nếu xóa khóa nhỏ nhất khỏi một lá và lá vẫn còn khóa khác, separator ở cha có thể phải thay bằng khóa nhỏ nhất mới.

Ví dụ:

~~~text
Trước:
               [20]
              /    \
      L: [5,10,15]  R: [20,25,30]

Xóa 20 khỏi R:
               [25]
              /    \
      L: [5,10,15]  R: [25,30]
~~~

Separator đổi từ 20 thành 25; bản ghi 20 bị xóa khỏi lá. Nếu quên cập nhật separator, một truy vấn tìm 20 có thể đi sang cây con phải dù khóa không còn ở đó, hoặc truy vấn 25 có thể bị định tuyến sai tùy điều kiện biên.

### 12.1. Nếu khóa nhỏ nhất của cây con đầu tiên thay đổi

Con đầu tiên C0 không có separator đứng trước nó trong nút cha. Nếu min(C0) thay đổi, nút cha có thể không cần thay separator cục bộ. Tuy nhiên, nếu C0 cũng là con đầu tiên của cha nó, thay đổi có thể tiếp tục lan lên. Ta đi lên tới **tổ tiên gần nhất mà cây con nằm ở vị trí khác 0**; separator tương ứng tại tổ tiên đó cần phản ánh min mới.

### 12.2. Không phải mọi cập nhật khóa đều thay separator

Nếu xóa một khóa không phải nhỏ nhất của cây con phải, separator min-right vẫn giữ nguyên. Chỉ khi **giá trị biên được lưu** thay đổi, ta mới cần cập nhật separator liên quan.

## 13. Split lá phải cập nhật leaf links như thế nào?

Giả sử trước split, L có lá kế tiếp là N:

~~~text
Trước:
P <-> L <-> N
~~~

L tách thành L (nửa trái) và R (nửa phải). Chuỗi đúng sau split:

~~~text
Sau:
P <-> L <-> R <-> N
~~~

Với danh sách liên kết đôi:

- L.next = R.
- R.prev = L.
- R.next = N.
- Nếu N tồn tại, N.prev = R.
- Nếu L.prev tồn tại, liên kết ngược từ P tới L vẫn đúng.
- L giữ prev cũ; R nhận next cũ của L.

### 13.1. Trình tự thao tác

1. Lưu tham chiếu tới lá kế tiếp cũ N = L.next.
2. Tạo lá mới R và phân phối khóa.
3. Đặt L.next = R, R.prev = L.
4. Đặt R.next = N.
5. Nếu N khác rỗng, đặt N.prev = R.
6. Thêm separator và con trỏ R vào cha; nếu cha tràn, xử lý split đệ quy.

Khi dùng lưu trữ trên đĩa, các thay đổi liên kết và thay đổi parent/index cần được thực hiện trong một transaction hoặc giao thức cập nhật có thể phục hồi. Nếu chỉ ghi một phần, leaf chain có thể trỏ tới trang chưa được cha định tuyến tới hoặc ngược lại.

### 13.2. Split lá đầu hoặc lá cuối

- **Split lá đầu:** không có prev cũ; lá mới nằm sau lá trái và trước next cũ.
- **Split lá cuối:** next cũ là None; lá mới trở thành lá cuối.
- **Split lá giữa:** phải nối cả hai chiều với lá trước và lá sau.

Đừng chỉ kiểm thử split ở giữa; lỗi null pointer thường xuất hiện ở hai đầu chuỗi.

## 14. Merge lá và sửa liên kết

Khi xóa làm một lá xuống dưới mức lấp tối thiểu, B+ tree có thể **mượn khóa từ lá anh em** hoặc **gộp hai lá** nếu tổng số khóa phù hợp sức chứa.

Giả sử gộp R vào L, với N là lá sau R:

~~~text
Trước:
P <-> L <-> R <-> N

Sau:
P <-> L(đã nhận khóa của R) <-> N
~~~

Với danh sách liên kết đôi:

- L nhận các khóa của R theo thứ tự.
- L.next = R.next.
- Nếu N tồn tại, N.prev = L.
- R bị loại khỏi leaf chain và khỏi cây.
- Separator và con trỏ tới R bị xóa khỏi cha.

Nếu việc xóa separator khiến nút trong thiếu khóa, xử lý mượn/gộp ở tầng trong và có thể tiếp tục tới root.

### 14.1. Mượn khóa không nhất thiết làm đổi số lá

Khi mượn khóa từ lá anh em, hai lá vẫn tồn tại; ta di chuyển một khóa từ lá có dư sang lá thiếu và cập nhật separator nếu giá trị biên thay đổi. Leaf links thường giữ nguyên vì thứ tự các trang lá không đổi.

### 14.2. Gộp có thể làm giảm chiều cao

Nếu gộp lan lên root và root chỉ còn một con, root có thể được thay bằng con duy nhất ấy. Chiều cao cây giảm một mức. Khi đó cần cập nhật root pointer và metadata liên quan.

## 15. Python: mô hình hóa nút trong và chuỗi lá

Ví dụ dưới đây minh họa một B+ tree nhỏ với:

- Nút trong lưu separator theo quy ước **min-right**.
- Lá lưu khóa và giá trị.
- Mỗi lá có **next** và **prev**.
- Khóa dữ liệu là số nguyên **duy nhất** để đơn giản hóa điều kiện biên.

Mã dùng kiểu hợp nhất với toán tử | trong type annotation, yêu cầu **Python 3.10 trở lên**.

~~~python
from bisect import bisect_right, bisect_left
from dataclasses import dataclass, field


@dataclass(eq=False)
class Leaf:
    keys: list[int]
    values: list[str]
    next: "Leaf | None" = None
    prev: "Leaf | None" = None
    parent: "Internal | None" = field(default=None, repr=False)


@dataclass(eq=False)
class Internal:
    # separators[i] = min(children[i + 1])
    separators: list[int]
    children: list["Internal | Leaf"]
    parent: "Internal | None" = field(default=None, repr=False)


Node = Internal | Leaf


def find_leaf(root: Node, key: int) -> Leaf:
    node = root
    while isinstance(node, Internal):
        # Bằng separator thì đi sang con phải.
        child_index = bisect_right(node.separators, key)
        node = node.children[child_index]
    return node


def range_scan(root: Node, low: int, high: int):
    """Trả các cặp (key, value) trong khoảng đóng [low, high]."""
    if low > high:
        return []

    leaf = find_leaf(root, low)
    result = []
    while leaf is not None:
        start = bisect_left(leaf.keys, low)
        for index in range(start, len(leaf.keys)):
            key = leaf.keys[index]
            if key > high:
                return result
            result.append((key, leaf.values[index]))
        leaf = leaf.next
    return result


# Ba lá có thứ tự.
l0 = Leaf([5, 10, 15], ["a", "b", "c"])
l1 = Leaf([20, 25, 30], ["d", "e", "f"])
l2 = Leaf([35, 40, 45], ["g", "h", "i"])

l0.next = l1
l1.prev, l1.next = l0, l2
l2.prev = l1

root = Internal([20, 35], [l0, l1, l2])
for child in root.children:
    child.parent = root

assert find_leaf(root, 19) is l0
assert find_leaf(root, 20) is l1
assert find_leaf(root, 35) is l2
assert range_scan(root, 18, 38) == [
    (20, "d"), (25, "e"), (30, "f"), (35, "g")
]
~~~

**Giới hạn của ví dụ:** Đây là mô hình tĩnh với một tầng nút trong, không phải thư viện B+ tree hoàn chỉnh. Nó chưa triển khai insert, split, delete, borrow, merge, persistence, transaction hoặc concurrency. Mục tiêu là làm rõ **separator min-right, chọn lá và quét next**.

### 15.1. Kiểm tra chuỗi lá

Khi có tham chiếu tới lá trái nhất, ta có thể kiểm tra leaf chain:

~~~python
def validate_leaf_chain(first: Leaf):
    seen = set()
    previous = None
    last_key = None
    count = 0
    leaf = first

    while leaf is not None:
        identity = id(leaf)
        if identity in seen:
            raise ValueError("leaf chain có chu trình")
        seen.add(identity)

        if leaf.prev is not previous:
            raise ValueError("liên kết prev/next không khớp")
        if len(leaf.keys) != len(leaf.values):
            raise ValueError("số khóa và giá trị khác nhau")
        if leaf.keys != sorted(leaf.keys):
            raise ValueError("khóa trong lá chưa được sắp xếp")

        for key in leaf.keys:
            if last_key is not None and key <= last_key:
                raise ValueError("khóa giữa các lá không tăng nghiêm ngặt")
            last_key = key
            count += 1

        previous = leaf
        leaf = leaf.next

    return count


assert validate_leaf_chain(l0) == 9
~~~

Hàm kiểm tra này giả định khóa duy nhất. Nếu ứng dụng cho phép nhiều bản ghi có cùng khóa logic, cần dùng composite key hoặc điều chỉnh điều kiện tăng nghiêm ngặt thành thứ tự không giảm kèm quy tắc định danh bản ghi.

### 15.2. Kiểm tra separator min-right

Một kiểm tra cơ bản cho nút trong:

~~~python
def validate_index(root: Node, first_leaf: Leaf):
    """Kiểm tra min-right, miền khóa, độ sâu lá và leaf chain."""
    tree_seen = set()

    def visit(node, depth):
        identity = id(node)
        if identity in tree_seen:
            raise ValueError("cây có chu trình hoặc nút được chia sẻ")
        tree_seen.add(identity)

        if isinstance(node, Leaf):
            if not node.keys:
                raise ValueError("lá rỗng trong chỉ mục không rỗng")
            if node.keys != sorted(node.keys):
                raise ValueError("khóa trong lá không tăng")
            if len(node.keys) != len(node.values):
                raise ValueError("số khóa và giá trị khác nhau")
            return node.keys[0], node.keys[-1], [node], {depth}

        if len(node.children) < 2:
            raise ValueError("nút trong phải có ít nhất hai con")
        if len(node.children) != len(node.separators) + 1:
            raise ValueError("số con phải bằng số separator + 1")
        if node.separators != sorted(node.separators):
            raise ValueError("separator không tăng")

        parts = []
        for child in node.children:
            if child.parent is not node:
                raise ValueError("parent pointer không khớp")
            parts.append(visit(child, depth + 1))

        for index, separator in enumerate(node.separators):
            left_max = parts[index][1]
            right_min = parts[index + 1][0]
            if left_max >= right_min:
                raise ValueError("miền khóa hai cây con bị chồng lấn")
            if separator != right_min:
                raise ValueError("separator không bằng min của con phải")

        leaves = [
            leaf
            for part in parts
            for leaf in part[2]
        ]
        depths = set().union(*(part[3] for part in parts))
        if len(depths) != 1:
            raise ValueError("các lá không cùng độ sâu")
        return parts[0][0], parts[-1][1], leaves, depths

    if isinstance(root, Leaf):
        if root.parent is not None:
            raise ValueError("root leaf không được có parent")
        tree_leaves = [root]
        visit(root, 0)
    else:
        if root.parent is not None:
            raise ValueError("root internal không được có parent")
        tree_leaves = visit(root, 0)[2]

    chain = []
    seen = set()
    leaf = first_leaf
    previous = None
    while leaf is not None:
        if id(leaf) in seen:
            raise ValueError("leaf chain có chu trình")
        seen.add(id(leaf))
        if leaf.prev is not previous:
            raise ValueError("liên kết prev/next không khớp")
        chain.append(leaf)
        previous, leaf = leaf, leaf.next

    if chain != tree_leaves:
        raise ValueError("leaf chain khác thứ tự lá trong cây")
    return True


assert validate_index(root, l0)
~~~

Hàm kiểm tra dùng khóa duy nhất và cây con không rỗng. Nó kiểm cả miền khóa hai cây con, separator min-right, parent pointer, độ sâu lá, chu trình leaf link và thứ tự leaf chain so với cây. Một triển khai sản xuất vẫn cần kiểm thêm occupancy, giới hạn sức chứa, root/first_leaf/last_leaf, tính nhất quán khi cập nhật đồng thời và trạng thái trang trên đĩa.

## 16. Xử lý khóa trùng

Các ví dụ đến đây giả định **khóa duy nhất**. Trong chỉ mục thực tế, một khóa có thể gắn với nhiều bản ghi. Ví dụ một chỉ mục theo họ tên có nhiều người cùng tên hoặc chỉ mục theo ngày có nhiều sự kiện cùng ngày.

Khi khóa trùng được phép, separator min-right và quy tắc bằng separator cần được xác định cẩn thận. Nếu giá trị 20 xuất hiện ở cả hai lá:

~~~text
L: [10, 20]
R: [20, 20, 30]

Separator min-right = 20
~~~

Nếu tìm 20 luôn đi sang phải, các bản ghi 20 nằm trong L có thể bị bỏ sót khi tìm **tất cả bản ghi bằng 20**.

### 16.1. Ba cách xử lý phổ biến

1. **Composite key:** dùng cặp (user_key, record_id) có thứ tự toàn phần. Ví dụ (20,101), (20,102), (20,103). Separator là min của cặp khóa bên phải; mỗi bản ghi có thứ tự duy nhất.
2. **Duplicate bucket:** lưu một danh sách các record ID cho cùng một khóa logic ở một entry, để khóa trong cây vẫn duy nhất.
3. **Search-leftmost:** khi tìm một khóa trùng, định tuyến tới vị trí có thể chứa lần xuất hiện đầu tiên, rồi quét lá kế tiếp cho tới khi khóa lớn hơn giá trị cần tìm.

### 16.2. Hợp đồng phải rõ

Trước khi cài đặt, trả lời:

- Một khóa logic có thể có nhiều record không?
- Cấu trúc lưu từng record riêng hay gom vào một bucket?
- Separator so sánh theo khóa logic hay composite key?
- Tìm bằng khóa logic phải trả một record, mọi record hay một iterator?
- Range scan có thứ tự ổn định giữa các record cùng khóa không?

**Không dùng điều kiện tăng nghiêm ngặt trong validator nếu dữ liệu hợp lệ cho phép trùng khóa** mà chưa định nghĩa cách sắp xếp/định danh.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Trộn min-right và max-left | Khóa biên đi nhầm cây con | Chọn một quy ước và ghi rõ dấu bằng |
| Copy separator lên cha rồi xóa khóa khỏi lá B+ tree | Mất bản ghi dữ liệu | Copy-up giữ khóa ở lá |
| Split nút trong nhưng giữ separator giữa ở cả hai nút con | Miền khóa và số con sai | Promote separator giữa, chia con đúng ranh giới |
| Thêm separator nhưng quên thêm con trỏ | children != separators + 1 | Cập nhật hai mảng đồng bộ |
| Split lá nhưng không nối leaf links | Range scan bỏ sót trang | Nối L, R và lá kế tiếp cũ |
| Gộp lá nhưng không sửa prev của lá sau | Quét ngược sai | Cập nhật cả next và prev |
| Đổi min của cây con nhưng quên separator | Tìm kiếm định tuyến sai | Cập nhật separator min-right trên đường tổ tiên |
| Quên xử lý root split | Không có gốc định tuyến mới | Tạo root mới và cập nhật root pointer |
| Giả định khóa luôn duy nhất | Tìm equality bỏ sót bản ghi trùng | Composite key hoặc duplicate bucket |
| Dùng leaf links thay cho cây con | Tìm kiếm điểm phải quét tuần tự | Dùng root để định vị lá, leaf links để quét |

## 18. Độ phức tạp và chi phí bộ nhớ

Gọi N là số khóa, f là fanout trung bình, B là số khóa trung bình mỗi lá, h là chiều cao cây.

Với cây cân bằng nhiều nhánh:

\[
h=O(\log_f N).
\]

| Thao tác | Chi phí điển hình | Ghi chú |
| --- | --- | --- |
| Tìm khóa trong cây | O(log_f N + log B) | Định tuyến qua nút trong, tìm trong lá |
| Chèn một khóa | O(log_f N) trang đường đi, cộng chi phí split | Split có thể lan lên root |
| Tìm vị trí đầu của range | O(log_f N + log B) | Chỉ định vị một lần |
| Quét K bản ghi | O(K) xử lý | Có thể chạm khoảng O(K/B) trang lá |
| Quét khoảng | O(log_f N + P + K) | P trang lá được đọc |
| Lưu leaf links | O(number of leaves) | Một hoặc hai con trỏ mỗi lá |
| Lưu separator | O(number of internal separators) | Nút trong cần thêm bộ nhớ cho khóa và con |

Nếu xét I/O đĩa, mục tiêu của fanout lớn là giảm **số trang nút trong phải đọc**. Leaf links giảm việc quay lại root khi quét dải khóa. Tuy nhiên, fanout lớn làm mỗi nút có nhiều separator hơn; cài đặt có thể dùng binary search trong trang hoặc tìm tuyến tính tùy kích thước và cache.

## 19. Kiểm thử các tình huống split/merge

Một bài kiểm thử B+ tree không nên chỉ kiểm tìm kiếm điểm. Hãy kiểm tra cả cấu trúc cây và chuỗi lá:

1. Split lá đầu tiên: prev của lá trái phải là None.
2. Split lá cuối: next của lá phải phải là None.
3. Split lá giữa: lá trước, trái, phải và lá sau có next/prev khớp.
4. Split nút trong: separator được promote đúng; số con = số separator + 1.
5. Root split: root pointer trỏ tới root mới và mọi lá ở cùng độ sâu.
6. Xóa min của cây con phải: separator min-right đổi đúng.
7. Xóa khóa không phải min: separator không bị đổi sai.
8. Borrow từ anh em trái/phải: thứ tự khóa và separator vẫn đúng.
9. Merge lá: leaf chain bỏ đúng lá đã xóa và nối lá kế tiếp.
10. Merge lan tới root: root một con được co lại theo quy tắc cài đặt.
11. Range scan qua nhiều lá: không thiếu và không lặp khóa.
12. Khóa trùng: kết quả tuân theo chính sách duplicate đã công bố.

### 19.1. Kiểm tra chéo hai cách duyệt

Một cách kiểm thử mạnh là lấy danh sách khóa theo inorder từ cấu trúc cây và so sánh với danh sách khóa khi đi theo leaf links:

\[
\text{keysByTreeTraversal}=\text{keysByLeafChain}.
\]

Nếu hai danh sách khác nhau, thường có lỗi ở một trong các nơi:

- Separator hoặc con trỏ con sau split/merge.
- Leaf links next/prev.
- Một lá bị bỏ khỏi cây hoặc khỏi chuỗi.
- Khóa bị sao chép sai hoặc mất khỏi lá.

## 20. Ứng dụng và lựa chọn thiết kế

### 20.1. Chỉ mục cơ sở dữ liệu

B+ tree phù hợp với chỉ mục trên đĩa vì fanout lớn giảm chiều cao và leaf links hỗ trợ range scan. Nút trong chủ yếu điều hướng, còn các lá chứa khóa và record pointer hoặc dữ liệu tùy thiết kế.

### 20.2. Hệ thống tệp

Thư mục lớn có thể cần chỉ mục nhiều nhánh để tìm tên và duyệt các tên theo thứ tự. Leaf links giúp lấy một dải tên kế tiếp sau khi tìm vị trí bắt đầu.

### 20.3. Dữ liệu theo thời gian

Chỉ mục sự kiện theo timestamp thường cần truy vấn các bản ghi trong khoảng thời gian. Cây định vị timestamp đầu, sau đó leaf chain quét các trang chứa sự kiện cho tới timestamp cuối.

### 20.4. Khi nào leaf links không đủ?

Leaf links chỉ cho phép đi tuần tự giữa các lá theo thứ tự. Chúng không thay thế:

- Tìm kiếm điểm qua separator.
- Cơ chế khóa hoặc đồng bộ khi có cập nhật đồng thời.
- Snapshot/MVCC để đọc một trạng thái nhất quán.
- Transaction và recovery khi ghi nhiều trang.
- Xử lý duplicate key và ranh giới range.

## 21. Mini project: mô phỏng chỉ mục B+ tree có range scan

**Bối cảnh:** Một cửa hàng lưu chỉ mục SKU số nguyên và muốn tìm một SKU nhanh, đồng thời liệt kê mọi SKU trong một khoảng.

### 21.1. Mô hình

~~~text
BPlusIndex:
    root: Internal | Leaf
    first_leaf: Leaf
    last_leaf: Leaf
    key_policy: unique integer
    separator_policy: min-right

Leaf:
    keys, values, prev, next, parent

Internal:
    separators, children, parent
~~~

### 21.2. Yêu cầu chức năng

1. **find(key):** định tuyến qua separator và tìm trong lá.
2. **range(low, high):** định vị lá đầu và quét next.
3. **insert(key, value):** chèn vào lá, split khi vượt sức chứa, copy separator lên cha.
4. **delete(key):** xóa khóa, cập nhật separator; borrow/merge nếu thiếu khóa.
5. **validate():** kiểm thứ tự cây, separator min-right, số con, độ sâu lá và leaf chain.
6. **scan_all():** đi từ first_leaf qua next tới cuối.

### 21.3. Bất biến

- Khóa trong từng lá tăng theo chính sách duplicate.
- Separator i bằng min của cây con i+1 theo min-right.
- Số con bằng số separator + 1 ở nút trong.
- Các lá ở cùng độ sâu.
- Leaf chain có cùng thứ tự với inorder của cây.
- Nếu liên kết đôi, next/prev đối ứng hai chiều.
- Mỗi khóa dữ liệu xuất hiện đúng số lần theo chính sách duplicate.

### 21.4. Kịch bản

- Chèn dữ liệu tăng dần để buộc split ở lá phải.
- Chèn dữ liệu giảm dần để split ở lá trái.
- Chèn xen kẽ để split lá giữa.
- Tạo split nút trong và root split.
- Range scan đi qua 3 lá trở lên.
- Xóa separator min để kiểm cập nhật min-right.
- Xóa tới mức phải borrow và merge.
- Kiểm leaf chain sau mỗi lần cập nhật.

### 21.5. Tiêu chí hoàn thành

Sau mọi thao tác, kết quả find/range phải khớp với một danh sách tham chiếu đã sắp xếp trong bộ nhớ. Validator phải phát hiện được separator sai, thiếu con, chu trình leaf link, prev/next lệch, lá sai thứ tự hoặc độ sâu lá không đồng đều.

## 22. Bài tập tự luyện và gợi ý

### Bài 1 — Vai trò separator

Một nút trong có separator [20, 35] và ba con. Theo min-right, khóa 35 đi cây con nào?

**Gợi ý:** C2, tức cây con bên phải của separator 35.

### Bài 2 — Min-right và max-left

Với min-right, separator 50 là min của cây con nào? Nếu dùng max-left, khóa bằng 50 được định tuyến về phía nào?

**Gợi ý:** Min-right: min của con bên phải; max-left: max của con bên trái và khóa bằng separator đi trái.

### Bài 3 — Copy-up ở lá

Một lá [4, 8, 12, 16, 20, 24] split thành [4,8,12] và [16,20,24]. Separator nào được copy lên theo min-right? Khóa đó còn ở đâu?

**Gợi ý:** 16; nó xuất hiện trong nút cha làm separator và vẫn nằm ở lá phải làm khóa dữ liệu.

### Bài 4 — B-tree promote median

Một nút B-tree có [10,20,30,40,50] và median là 30. Sau split, 30 còn trong hai nút con không?

**Gợi ý:** Không; 30 được đưa lên cha. B-tree có thể lưu bản ghi ở nút trong.

### Bài 5 — Số con và separator

Một nút trong có 5 separator. Nó phải có bao nhiêu con?

**Gợi ý:** 6 con, theo children = separators + 1.

### Bài 6 — Range scan

Các lá là [2,4,6], [8,10,12], [14,16,18]. Hãy mô tả cách trả khoảng [5,15].

**Gợi ý:** Định vị lá đầu có thể chứa 5, bỏ 2,4,6; quét next và trả 8,10,12,14; dừng trước 16.

### Bài 7 — Cập nhật separator

Separator min-right là 20, lá phải [20,25,30]. Xóa 20 nhưng không làm lá thiếu khóa. Separator mới là gì?

**Gợi ý:** 25, là khóa nhỏ nhất mới của lá phải.

### Bài 8 — Split leaf links

Chuỗi P <-> L <-> N. L split thành L và R. Liệt kê bốn liên kết phải cập nhật.

**Gợi ý:** L.next=R; R.prev=L; R.next=N; nếu N tồn tại thì N.prev=R.

### Bài 9 — Merge leaf links

Chuỗi P <-> L <-> R <-> N; gộp R vào L. Liên kết sau merge?

**Gợi ý:** L.next=N; nếu N tồn tại thì N.prev=L; loại R khỏi chuỗi.

### Bài 10 — Root split

Vì sao khi root split phải tạo root mới?

**Gợi ý:** Root không có cha để nhận separator và con trỏ tới hai nút mới.

### Bài 11 — Leaf links có thay con trỏ cây?

Nếu đã có next giữa các lá, có thể bỏ toàn bộ children của nút trong không?

**Gợi ý:** Không. Leaf links chỉ hỗ trợ quét tuần tự; tìm kiếm điểm vẫn cần định tuyến từ root.

### Bài 12 — Duplicate key

Hai lá có thể cùng chứa khóa logic 20. Nếu tìm 20 luôn đi sang phải, nguy cơ là gì?

**Gợi ý:** Có thể bỏ sót các bản ghi 20 nằm ở lá trái; dùng composite key, bucket hoặc search-leftmost.

### Bài 13 — Phân tích I/O

Một B+ tree có fanout 100 và khoảng một triệu khóa. Ước lượng số mức định tuyến theo log cơ số 100, bỏ qua hệ số làm tròn.

**Gợi ý:** \(log_{100}(10^6)=3\), tức cỡ ba mức theo mô hình lý tưởng.

### Bài 14 — Leaf chain sai

Tìm kiếm điểm vẫn đúng nhưng range scan bỏ mất một lá giữa. Những bất biến nào cần kiểm?

**Gợi ý:** next/prev, mỗi lá xuất hiện đúng một lần, thứ tự khóa giữa các lá và so sánh leaf chain với inorder.

### Bài 15 — Min của cây con đầu

Vì sao thay min(C0) có thể không làm đổi separator ở cha hiện tại nhưng vẫn cần truyền thay đổi lên tổ tiên?

**Gợi ý:** C0 không có separator đứng trước trong cha; nhưng nếu cha nằm ở vị trí con đầu tiên của ông nó, min mới có thể ảnh hưởng separator ở tổ tiên cao hơn.

### Bài 16 — Internal split

Một nút trong có separator [20,40,60,80] và các con P0..P4. Nếu promote 60, separator và nhóm con ở hai nút mới là gì?

**Gợi ý:** Trái [20,40] với P0,P1,P2; phải [80] với P3,P4; 60 lên cha.

### Bài 17 — Single hay double leaf links?

Ứng dụng chỉ quét tăng dần, không bao giờ quét ngược. Có thể dùng danh sách lá đơn không? Đánh đổi là gì?

**Gợi ý:** Có; chỉ cần next, tiết kiệm một liên kết mỗi lá, nhưng không đi ngược trực tiếp.

### Bài 18 — Tìm kiếm trong lá

Một lá chứa B khóa đã sắp. Dùng binary search để tìm vị trí đầu tiên ≥ low tốn bao nhiêu phép so sánh tiệm cận?

**Gợi ý:** O(log B), sau đó quét các khóa phù hợp.

### Bài 19 — B-tree hay B+ tree

Ứng dụng thường trả về một dải khóa liên tiếp và cần quét theo thứ tự. Vì sao B+ tree thường thuận tiện?

**Gợi ý:** Bản ghi ở lá và leaf links tạo đường quét tuần tự.

### Bài 20 — Xây validator

Viết validator kiểm số con = số separator + 1, min-right đúng, leaf links không chu trình, prev/next khớp và mọi lá cùng độ sâu.

**Gợi ý:** Duyệt cây để thu các lá theo thứ tự, sau đó duyệt leaf chain từ first_leaf và so identity hai danh sách.

## 23. Checklist và tổng kết

Trước khi triển khai hoặc debug B+ tree, hãy kiểm:

1. **Loại cây:** B-tree hay B+ tree? Bản ghi nằm ở đâu?
2. **Separator convention:** min-right hay max-left?
3. **Điều kiện bằng:** khóa bằng separator đi trái hay phải?
4. **Số con:** có đúng bằng số separator + 1?
5. **Leaf split:** khóa separator được copy lên nhưng vẫn còn ở lá?
6. **Internal split:** separator giữa có được promote và loại khỏi hai nút mới?
7. **Root split:** root pointer có trỏ tới root mới?
8. **Leaf links:** next/prev có khớp ở đầu, giữa và cuối?
9. **Range scan:** đã định vị một lần rồi quét qua lá kế tiếp?
10. **Separator update:** min/max cây con đổi có cập nhật ranh giới?
11. **Borrow/merge:** có sửa cả cấu trúc cây và leaf chain?
12. **Duplicate:** khóa trùng được xử lý bằng quy tắc nào?
13. **Validation:** leaf chain có cùng thứ tự với inorder traversal?
14. **Độ phức tạp:** đã tách chi phí định vị, đọc trang và xuất bản ghi?
15. **Lưu trữ:** cập nhật nhiều trang có transaction/recovery phù hợp?

### Những điểm cần nhớ

- **Separator** chia miền khóa để định tuyến xuống đúng cây con.
- Với **min-right**, separator là min của con phải; khóa bằng separator đi phải.
- Khi **split lá B+ tree**, khóa đầu tiên của lá phải được copy lên cha nhưng vẫn nằm ở lá như khóa dữ liệu.
- Khi **split nút trong**, separator giữa được promote lên cha và bị loại khỏi hai nút trong mới.
- **B-tree** thường move-up median; không nhầm với copy-up của lá B+ tree.
- **Leaf links** nối các lá theo thứ tự, hỗ trợ range scan sau một lần tìm lá đầu.
- Split/merge phải cập nhật đồng bộ separator, child pointers và next/prev.
- Khóa trùng đòi hỏi hợp đồng riêng; min-right đơn giản nhất khi dùng khóa duy nhất hoặc composite key.

**Kết luận:** Khóa phân cách xác định đường đi trong cây nhiều nhánh; copy-up giữ bản ghi ở lá trong khi bổ sung bản sao định tuyến ở cha; leaf links cho phép quét liên tục qua các trang lá. Ba cơ chế phối hợp tạo nên ưu thế thực tiễn của B+ tree trong chỉ mục lưu trữ: tìm kiếm điểm đi qua số mức nhỏ, còn truy vấn theo khoảng chỉ cần định vị vị trí bắt đầu một lần rồi quét theo thứ tự. Để cấu trúc luôn đúng, phải giữ nhất quán quy ước separator, quan hệ số con, việc split/merge và chuỗi liên kết lá.

