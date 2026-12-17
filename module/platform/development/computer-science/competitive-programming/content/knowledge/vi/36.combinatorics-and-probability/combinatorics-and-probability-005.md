# Đếm đường đi, phân hoạch và các cấu trúc tổ hợp quen thuộc

Nhiều bài đếm có hình thức khác nhau nhưng cùng dùng một cách lập luận: biểu diễn mỗi kết quả bằng một dãy quyết định, chia thành những trường hợp không giao nhau hoặc tách một cấu trúc thành các phần nhỏ hơn. Đường đi trên lưới liên hệ với tổ hợp; phân hoạch cần xác định thứ tự và nhãn; ngoặc đúng, đường đi không vượt đường chéo và một số cây có chung dãy Catalan.

Nhận ra tên một dãy số chỉ là điểm bắt đầu. Trong lập trình thi đấu, cần xác nhận đối tượng có đúng các giả thiết của công thức, đặt trường hợp rỗng và chọn tiền xử lý phù hợp với số truy vấn, giới hạn giá trị, thời gian và bộ nhớ.

Bài học xây từng mô hình từ định nghĩa, rồi đưa một chương trình C++17 trả lời các truy vấn đường đi, phân hoạch số nguyên, phân hoạch tập hợp, Catalan và lát một dải bằng gạch. Mọi số đếm trong chương trình được lấy theo modulo1000000007; các giới hạn bảo đảm những phép nghịch đảo giai thừa thật sự tồn tại.

## 1. Trước khi đếm: một kết quả là gì?

Một lời giải đếm phải xác định khi nào hai kết quả được coi là khác nhau. Có thể dùng bốn câu hỏi để kiểm tra mô hình:

1. Những đối tượng hoặc vị trí nào có nhãn riêng?
2. Đổi thứ tự các phần có tạo kết quả mới không?
3. Có được dùng phần rỗng, bước đi rỗng hoặc cấu trúc rỗng không?
4. Có hạn chế nào ngoài tổng kích thước, như vật cản, số phần, độ cao hoặc thứ tự con không?

Ví dụ cùng biểu thức5=1+4=4+1:

- Nếu đếm dãy hai số dương có thứ tự, (1,4) và (4,1) khác nhau.
- Nếu phân hoạch số nguyên5 thành hai phần, chúng là cùng một phân hoạch.
- Nếu chia năm người khác nhau thành hai nhóm không có tên, biết hai kích thước1 và4 vẫn chưa biết người nào nằm ở nhóm nào.

Ba bài đều có tổng5 và hai phần, nhưng đối tượng đếm khác nhau. Một công thức đúng cho bài này không tự áp dụng cho hai bài còn lại.

### Cộng theo trường hợp và nhân theo cấu tạo

Nếu mọi kết quả thuộc đúng một trong các trường hợp, cộng số cách của từng trường hợp. Nếu một kết quả được xác định duy nhất bằng một lựa chọn phần trái và một lựa chọn phần phải độc lập theo điều kiện đã cố định, nhân số cách của hai phần.

Đây là cơ sở của các truy hồi trong bài. Cần chứng minh vừa không thiếu, vừa không đếm trùng. Câu “dùng quy hoạch động” chưa thay cho việc mô tả ý nghĩa trạng thái và cách một kết quả đi vào đúng một nhánh.

Với cấu trúc rỗng, số cách thường là1 vì có đúng một cách không chọn gì. Giá trị đó làm phần rỗng có thể tham gia một phép nhân mà không xóa các cấu hình hợp lệ. Tuy nhiên, phải gắn nó với định nghĩa cụ thể thay vì đặt mọi ô ở biên bằng1.

## 2. Đường đi đơn điệu trên lưới không có vật cản

Xét lưới tọa độ nguyên, đi từ(0,0) tới(a,b), với a,b không âm. Mỗi bước chỉ được:

- R: từ(x,y) tới(x+1,y).
- U: từ(x,y) tới(x,y+1).

Mỗi đường đi bắt buộc có đúng a bước R và b bước U, tổng a+b bước. Không có bước quay trái hoặc đi xuống; vì vậy đường đi không thể vòng lại.

Một đường được biểu diễn duy nhất bằng dãy kí tự R,U. Chọn a vị trí đặt R trong a+b vị trí, các vị trí còn lại là U. Do đó:

\[
G(a,b)=C(a+b,a)=C(a+b,b).
\]

Công thức đếm dãy bước, không phải chọn một tập ô tùy ý trên lưới.

### Ví dụ nhỏ

Đi tới(2,1) có ba đường:

```text
RRU
RUR
URR
```

Đi tới(2,3) có C(5,2)=10 đường. Đổi a và b giữ số lượng vì có thể đổi R và U trong từng dãy, tạo một song ánh với đường tới(b,a).

Nếu a=0 hoặc b=0, chỉ có một đường thẳng theo hướng còn lại. Nếu a=b=0, có một đường rỗng, nên G(0,0)=1.

### Số ô không phải số bước

Một bảng chữ nhật có h hàng,w cột ô, đi từ ô(0,0) tới ô(h-1,w-1) bằng bước sang phải hoặc xuống, cần h-1 bước xuống và w-1 bước phải. Nếu không có ô cấm:

\[
\text{số đường}=C(h+w-2,h-1).
\]

Không dùng C(h+w,h) chỉ vì đầu vào cho h,w. Phải chuyển kích thước bảng thành khoảng cách cần đi. Bảng1 hàng hoặc1 cột vẫn có một đường; bảng1x1 có đường không thực hiện bước nào.

### Vì sao không dùng công thức nếu được đi thêm hướng?

Nếu được đi trái hoặc đi xuống trên một lưới không bị chặn, độ dài không còn bắt buộc bằng a+b. Có thể có vòng lặp và vô hạn dãy bước nếu không giới hạn độ dài hoặc cấm lặp đỉnh.

Một bài đường đi có chướng ngại, số bước cố định hoặc điều kiện không đi lại cần mô hình riêng. Công thức tổ hợp phía trên dành cho hai hướng tăng tọa độ và không có hạn chế khác.

## 3. Quy hoạch động đường đi khi có vật cản

Với cùng hai hướng R,U, gọi dp[x][y] là số đường từ gốc tới điểm(x,y) không qua điểm cấm. Nếu điểm đang xét không bị cấm:

\[
dp[x][y]=dp[x-1][y]+dp[x][y-1],
\]

trong đó một vị trí ngoài miền có số đường0. Mọi đường tới(x,y) có đúng một bước cuối: từ bên trái hoặc từ bên dưới. Hai trường hợp không giao nhau và bao phủ toàn bộ đường hợp lệ.

Đặt dp[0][0]=1 nếu điểm xuất phát được phép; một điểm cấm có dp=0. Nếu điểm xuất phát hoặc điểm đích bị cấm, đáp án bằng0, không tự giữ giá trị1 ở biên chỉ vì bảng có một hàng.

### Ví dụ điểm giữa bị cấm

Từ(0,0) tới(2,2) không có cấm có C(4,2)=6 đường. Nếu cấm(1,1), chỉ còn:

```text
RRUU
UURR
```

Có C(2,1)=2 cách tới điểm cấm và2 cách đi tiếp tới đích, nên4 đường đi qua nó. Trừ6-4=2 cũng đúng trong ca chỉ có một điểm cấm này.

Với nhiều điểm cấm, trừ độc lập số đường qua từng điểm có thể đếm trừ nhiều lần những đường đi qua nhiều điểm. Cần quy hoạch động, hoặc một phương pháp xử lý giao và thứ tự điểm cấm có chứng minh. Không coi cách trừ một điểm là công thức cho mọi số lượng vật cản.

### Cận của DP và cận của công thức

Nếu a,b vừa phải, duyệt các điểm theo thứ tự tăng x,y mất O((a+1)(b+1)) thời gian. Có thể chỉ giữ một hàng O(b+1) bộ nhớ vì mỗi ô chỉ dùng hàng trước và phần bên trái đã tính.

Nếu tọa độ cỡ10^9, không thể cấp phát hoặc duyệt mọi điểm. Nếu không có vật cản, công thức tổ hợp có thể tránh duyệt lưới, nhưng còn cần một cách tính C(a+b,a) phù hợp miền giá trị và modulo. Nếu có rất ít vật cản ở tọa độ lớn, phải khai thác cấu trúc thưa thay vì dùng DP toàn lưới.

Chọn phương pháp theo cả số điểm cần xử lý và loại hạn chế. Có công thức tổng quát không có nghĩa bảng giai thừa có thể lập tới mọi tọa độ lớn.

## 4. Ba loại phân chia có tổng kích thước giống nhau

Từ “phân hoạch” có thể chỉ các mô hình khác nhau. Cần viết thành đối tượng cụ thể trước khi chọn công thức.

| Mô hình | Ví dụ với tổng5,hai phần | Nhãn hoặc thứ tự được giữ |
|---|---|---|
| Dãy hai số dương | (1,4),(4,1) khác nhau | Vị trí thứ nhất,thứ hai khác nhau |
| Phân hoạch số nguyên | 1+4 và4+1 là cùng một kết quả | Chỉ giữ đa tập các phần dương |
| Phân hoạch tập5 phần tử có nhãn | Chia các phần tử thành hai khối | Nhãn từng phần tử còn giữ,thứ tự các khối không giữ |

### Dãy số dương có thứ tự: composition

Với n>=1,1<=k<=n, muốn x1+...+xk=n và mọi x_i>=1. Xếp n đơn vị thành một hàng, chọn k-1 trong n-1 khe giữa hai đơn vị để cắt thành k đoạn không rỗng:

\[
\operatorname{Comp}(n,k)=C(n-1,k-1).
\]

Với n=5,k=2, có4 dãy (1,4),(2,3),(3,2),(4,1). Hai thứ tự của cùng hai kích thước vẫn là hai kết quả.

Nếu cho phép x_i=0 và k>=1, số nghiệm là C(n+k-1,k-1). Đây là chọn lượng cho k vị trí hoặc loại đã có nhãn, không phải phân hoạch số nguyên không thứ tự.

Với n=k=0, dùng một dãy rỗng. Với k=0,n>0, không có dãy phần nào có tổng dương. Các trường hợp này cần tách khỏi công thức có chỉ số n-1 hoặc k-1.

### Phân hoạch số nguyên

Phân hoạch n thành đúng k phần là một đa tập k số nguyên dương có tổng n. Thường viết các phần theo thứ tự không giảm để mỗi kết quả chỉ được ghi một lần.

Với n=5,k=2, chỉ có:

```text
1+4
2+3
```

Số cách là2,khác4 composition. Không chia4 cho2! để suy công thức cho mọi n,k; các phân hoạch có phần trùng nhau có số cách sắp khác nhau.

Ví dụ n=4,k=2 có1+3 và2+2. Dãy có thứ tự tương ứng là(1,3),(3,1),(2,2),tổng3. Chia3 cho2 không cho số phân hoạch2.

### Phân hoạch một tập có nhãn

Với tập{1,2,3}, chia thành hai khối không rỗng,không đặt tên khối, có:

```text
{{1},{2,3}}
{{2},{1,3}}
{{3},{1,2}}
```

Có3 kết quả. Viết khối{2,3} trước rồi{1} sau không tạo một phân hoạch mới,nhưng đổi phần tử nào đứng riêng thì có.

Tổng kích thước các khối đều là3. Nếu chỉ giữ các kích thước1 và2,ba kết quả sẽ bị gộp làm một; đó là mất thông tin nhãn của phần tử mà mô hình này yêu cầu giữ.
## 5. DP phân hoạch số nguyên thành đúng k phần

Gọi P(n,k) là số phân hoạch số nguyên n thành đúng k phần dương, không phân biệt thứ tự. Các điều kiện biên:

\[
P(0,0)=1,
\qquad P(n,0)=0\text{ với }n>0,
\]

\[
P(0,k)=0\text{ với }k>0,
\qquad P(n,k)=0\text{ với }k>n.
\]

Không thể có nhiều hơn n phần dương khi tổng bằng n. Với n>=1, có P(n,1)=1 và P(n,n)=1, lần lượt là một phần n và n phần đều bằng1.

### Tách theo việc có phần bằng1 hay không

Với n>=k>=1, mọi phân hoạch thuộc đúng một trong hai trường hợp:

1. **Có ít nhất một phần1.** Bỏ đúng một phần1 để còn phân hoạch n-1 thành k-1 phần. Thêm lại một phần1 là phép ngược duy nhất. Không nhân số lượng phần1, vì các bản sao1 không mang nhãn riêng.
2. **Mọi phần ít nhất2.** Trừ1 khỏi từng phần để còn k phần dương có tổng n-k. Cộng1 vào từng phần là phép ngược.

Hai nhóm không giao nhau, nên:

\[
P(n,k)=P(n-1,k-1)+P(n-k,k).
\]

Nếu k>n, trả0 mà không truy cập n-k âm. Khi n=k, hạng thứ hai là P(0,k)=0 theo biên đã đặt.

### Ví dụ P(7,3)

Các phân hoạch là:

```text
1+1+5
1+2+4
1+3+3
2+2+3
```

Ba phân hoạch đầu có phần1,bỏ một1 cho các phân hoạch6 thành2 phần:1+5,2+4,3+3. Phân hoạch cuối không có1,trừ1 ở từng phần cho1+1+2, là phân hoạch4 thành3 phần.

Vì vậy P(7,3)=P(6,2)+P(4,3)=3+1=4. Đây là phép cộng theo hai lớp cấu trúc,không phải cộng số thứ tự sắp các phần.

### Thứ tự tính bảng

Duyệt n tăng từ1 tới U, rồi k từ1 tới n. Hai trạng thái phụ thuộc đều có tổng nhỏ hơn n: n-1 và n-k. Vì vậy chúng đã được tính khi cần dùng.

Bảng đầy đủ có O(U²) trạng thái,mỗi trạng thái O(1), nên tiền xử lý O(U²) thời gian và bộ nhớ. Sau đó mỗi truy vấn P(n,k) là O(1),kể cả k>n nếu giữ các ô ngoài miền bằng0.

Nếu U cỡ500,bảng phù hợp. Nếu U cỡ10^6,không được coi việc mỗi ô chỉ cộng hai số là đủ nhanh: số ô theo bình phương là một giới hạn khác cần giải quyết.

### Chỉ đếm tổng số phân hoạch của n

Nếu không hỏi số phần k,có thể dùng một DP một chiều theo kích thước phần. Khởi tạo ways[0]=1. Với mỗi part từ1 tới U,duyệt sum từ part tới U tăng dần và cộng ways[sum-part] vào ways[sum].

Sau khi xử lý part, ways[sum] đếm phân hoạch chỉ dùng các phần không vượt part. Vòng sum tăng cho phép dùng lại cùng kích thước phần nhiều lần. Xử lý các kích thước theo thứ tự cố định tránh việc đếm lại mọi hoán vị của các phần.

Nếu đảo hai vòng,lấy sum ở ngoài rồi thử mọi part ở trong,một truy hồi kiểu ways[sum]+=ways[sum-part] có thể đếm các dãy phần có thứ tự. Ví dụ tổng3 sẽ nhận cả1+2 và2+1. Thứ tự vòng là một phần của mô hình đếm,không chỉ là lựa chọn về hiệu năng.

Bảng một chiều này chỉ trả tổng số phân hoạch,không tự trả số phân hoạch đúng k phần. Chọn trạng thái giữ đủ thông tin mà truy vấn cần.

## 6. Số Stirling loại hai: chia tập có nhãn thành k khối

Gọi S(n,k) là số cách phân hoạch một tập n phần tử phân biệt thành đúng k khối không rỗng,không đặt tên hoặc thứ tự cho các khối. Đây là số Stirling loại hai.

Các biên giống về hình thức với P nhưng ý nghĩa khác:

\[
S(0,0)=1,\qquad S(n,0)=0\ (n>0),
\]

\[
S(0,k)=0\ (k>0),\qquad S(n,k)=0\ (k>n).
\]

Với n>=1, S(n,1)=S(n,n)=1. Một khối chứa tất cả phần tử hoặc n khối đơn đều chỉ có một cách khi các khối không có nhãn.

### Xét phần tử có nhãn n

Trong một phân hoạch hợp lệ,phần tử n thuộc một trong hai trường hợp:

- Nó đứng một mình thành khối{n}. Phần còn lại chia n-1 phần tử thành k-1 khối: S(n-1,k-1) cách.
- Nó nằm cùng ít nhất một phần tử khác. Bỏ n, còn k khối không rỗng của n-1 phần tử. Chọn một trong k khối để thêm n trở lại: k*S(n-1,k) cách.

Suy ra:

\[
S(n,k)=S(n-1,k-1)+kS(n-1,k).
\]

Các khối không có tên nhưng trong một phân hoạch đã cố định,chúng là k tập con khác nhau để có thể chọn khối chứa n. Hệ số k không có nghĩa đã gắn nhãn cho toàn bộ các khối trong đầu ra.

### Ví dụ so với phân hoạch số nguyên

Với n=5,k=2:

```text
Dãy hai phần dương có thứ tự: 4 cách.
Phân hoạch số nguyên thành hai phần: P(5,2)=2.
Phân hoạch tập5 phần tử thành hai khối: S(5,2)=15.
```

Để kiểm tra con số15 độc lập,chọn một tập con không rỗng và không là toàn tập làm khối thứ nhất. Có2^5-2=30 lựa chọn,mỗi phân hoạch hai khối được chọn theo hai chiều bổ sung, nên có30/2=15.

Không dùng phép chia2 đó để suy mọi công thức cho k khối. Với k tổng quát,cần đếm đúng các cách chia hoặc dùng truy hồi có chứng minh.

### Khối có nhãn và số Bell

Nếu có k hộp phân biệt và mỗi hộp phải nhận ít nhất một trong n phần tử phân biệt, số cách là:

\[
k!S(n,k).
\]

Mỗi phân hoạch k khối không nhãn có k! cách gán các khối vào k hộp. Nếu hộp được phép rỗng thì mỗi phần tử có k lựa chọn độc lập, tổng là k^n,khác yêu cầu không rỗng.

Nếu không giới hạn số khối, số phân hoạch tập là số Bell:

\[
B(n)=\sum_{k=0}^{n}S(n,k).
\]

Các giá trị B(0),...,B(5) là1,1,2,5,15,52. Tổng số phân hoạch số nguyên của5 chỉ là7; số Bell52 giữ nhãn năm phần tử nên không phải cùng bài.

Tiền xử lý bảng S tới U bằng truy hồi mất O(U²),mỗi truy vấn O(1). Nếu cần Bell cho mọi n, cộng các hàng thêm O(U²),hoặc cộng đồng thời trong lúc dựng.

## 7. Số Catalan từ đường đi không vượt đường chéo

Xét các đường từ(0,0) tới(n,n) bằng n bước R và n bước U, nhưng mọi điểm đã đi qua phải thỏa y<=x. Đường được phép chạm đường chéo,nó chỉ không được bước sang phía y>x.

Tổng số đường không ràng buộc là C(2n,n). Số đường thỏa điều kiện là số Catalan:

\[
C_n=C(2n,n)-C(2n,n+1)
   =\frac1{n+1}C(2n,n).
\]

Kí hiệu C_n cho Catalan khác C(n,k) cho hệ số nhị thức. Trong mã,nên dùng tên catalan và choose để tránh một hàm C mang hai hợp đồng.

### Phản xạ các đường sai

Với n>=1,lấy một đường sai và xác định bước đầu tiên làm y=x+1. Đổi R thành U và U thành R trên phần đầu tới hết bước ấy.

Trước phản xạ,phần đầu có nhiều hơn một U so với R. Sau đổi, tổng cả đường có n+1 bước R và n-1 bước U. Những dãy này có C(2n,n+1) cách.

Ngược lại,một dãy có n+1 R,n-1 U sẽ có thời điểm đầu tiên số R vượt số U đúng1. Đổi R,U trên phần đầu đó thu lại một đường sai kết thúc với n bước mỗi loại. Hai thao tác ngược nhau, nên số đường sai đúng bằng C(2n,n+1).

Trừ khỏi tổng đường cho công thức Catalan. Với n=0,có một đường rỗng; C(0,0)-C(0,1)=1 nếu quy ước tổ hợp ngoài miền bằng0,không cần diễn giải bước sai đầu tiên của một đường rỗng.

### Vì sao ngoặc đúng cũng được đếm bởi Catalan?

Mã hóa R là dấu mở `(`, U là dấu đóng `)`. Điều kiện y<=x nói rằng ở mọi tiền tố,số dấu đóng không vượt số dấu mở. Điểm cuối(n,n) nói rằng tổng số dấu mở bằng số dấu đóng.

Đó đúng là một dãy ngoặc cân bằng với n cặp. Mỗi đường cho một dãy ngoặc và phép đổi ngược là duy nhất, nên số dãy ngoặc đúng là C_n.

Với n=3,có5 dãy:

```text
((()))
(()())
(())()
()(())
()()()
```

Chỉ đếm dãy có đúng n dấu mở,n dấu đóng cho C(2n,n)=20 ở n=3,nhưng15 dãy có một tiền tố vi phạm cân bằng. Điều kiện số lượng cuối không thay thế điều kiện của mọi tiền tố.

## 8. Truy hồi Catalan và những cấu trúc có cùng phép tách

Một dãy ngoặc đúng không rỗng có dạng duy nhất:

```text
( A ) B
```

Dấu đóng sau A là dấu đóng khớp với dấu mở đầu tiên. Nếu A có i cặp ngoặc, B có n-1-i cặp. Có C_i cách chọn A và C_(n-1-i) cách chọn B, độc lập sau khi i đã biết.

Vì vậy:

\[
C_0=1,\qquad
C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i}\quad(n\ge1).
\]

Các giá trị đầu là1,1,2,5,14,42. Không đếm cách tách tùy ý ở bất kỳ dấu đóng nào: cần dấu đóng khớp với dấu mở đầu để một dãy chỉ có một phép phân rã.

Truy hồi này tính C_0 tới C_U trong O(U²) thời gian,O(U) bộ nhớ và chỉ dùng cộng,nhân. Nó có thể dùng theo một modulo dương bất kỳ nếu các phép toán trung gian được xử lý an toàn;không cần inverse của n+1.

### Cây nhị phân đầy đủ có thứ tự

Xét cây có gốc,mỗi nút trong có đúng hai con và phân biệt con trái với con phải. Gọi n là số nút trong; lá không được tính vào n.

Với n=0,có một cây chỉ gồm một lá. Với n>=1,bỏ nút gốc sẽ còn hai cây con,nếu trái có i nút trong thì phải có n-1-i. Số cách thỏa đúng truy hồi Catalan.

Vì vậy số cây kiểu này là C_n. Nếu không phân biệt trái–phải,hoặc cho số con theo một mô hình khác,không dùng ngay kết quả đó. Từ “cây nhị phân” cần một định nghĩa đủ rõ về con rỗng,lá và thứ tự.

### Một số song ánh quen thuộc khác

Số cách ghép2n điểm phân biệt theo vị trí quanh một đường tròn thành n cặp mà các dây không cắt nhau cũng là C_n. Xét cặp chứa điểm đầu tiên,hai phía dây cung chia thành hai bài độc lập;đối tác phải để lại số điểm chẵn ở mỗi phía.

Số cách chia một đa giác lồi có n+2 đỉnh thành các tam giác bằng những đường chéo không cắt nhau là C_n với n>=1. Điều kiện lồi và vị trí đỉnh đã được cố định là một phần của mô hình.

Các ví dụ có chung kết quả vì có song ánh hoặc cùng một phép tách với cùng biên,không phải vì đều có từ “không cắt nhau”. Khi gặp một cấu trúc mới,hãy xác định tham số kích thước và phép phân rã trước khi gán tên Catalan.

## 9. Lát dải bằng gạch: một truy hồi kiểu Fibonacci

Xét dải gồm n ô liên tiếp. Có hai loại gạch:gạch dài1 chiếm một ô và gạch dài2 chiếm hai ô kề nhau. Gạch cùng loại không mang nhãn;phải phủ kín dải,không chồng nhau và không thừa ra ngoài.

Gọi F(n) là số cách lát. Có:

\[
F(0)=1,\qquad F(1)=1.
\]

Với n>=2,xét viên gạch đầu tiên:

- Nếu dài1, phần còn lại dài n-1: F(n-1) cách.
- Nếu dài2, phần còn lại dài n-2: F(n-2) cách.

Hai trường hợp tách biệt và có phép ghép ngược duy nhất,nên:

\[
F(n)=F(n-1)+F(n-2).
\]

Dãy bắt đầu1,1,2,3,5,8. Theo cách đánh chỉ số Fibonacci quen thuộc Fib(0)=0,Fib(1)=1,ta có F(n)=Fib(n+1). Ghi rõ biên để không lệch một chỉ số chỉ vì nhớ tên dãy.

### Đếm theo số viên dài2 để kiểm tra chéo

Nếu dùng đúng j viên dài2,chúng chiếm2j ô. Còn n-2j viên dài1,tổng số viên là n-j. Chọn j vị trí trong dãy n-j viên để đặt viên dài2, nên có C(n-j,j) cách.

Suy ra:

\[
F(n)=\sum_{j=0}^{\lfloor n/2\rfloor}C(n-j,j).
\]

Với n=4,các phần đóng góp là C(4,0)+C(3,1)+C(2,2)=1+3+1=5. Mỗi dãy độ dài viên xác định duy nhất cách lát từ trái sang phải,không có thêm lựa chọn về vị trí lệch tùy ý.

Bảng F tới U tính trong O(U). Nếu chỉ hỏi một F(n),có thể giữ hai giá trị trước bằng O(1) bộ nhớ. Nếu n rất lớn,từng bước tuyến tính có thể không phù hợp;cần một cách tăng tốc truy hồi với chi phí riêng,không chỉ thay int bằng long long rồi giữ vòng lặp tới n.
## 10. Chọn cách tính theo ràng buộc và modulo

Các công thức trong bài đếm số nguyên không âm,nhưng số lượng có thể tăng rất nhanh. Một chỉ số n nhỏ hơn nhiều giới hạn int không có nghĩa P(n,k),S(n,k),C_n hay n! cũng vừa kiểu đó.

| Yêu cầu | Một cách tính theo miền vừa phải | Chi phí sau tiền xử lý |
|---|---|---|
| Đường lưới không cấm tới(a,b) | Tổ hợp C(a+b,a) | O(1) nếu bảng tổ hợp phù hợp đã có |
| Đường lưới có cấm | DP theo các điểm hoặc ô | Theo kích thước miền cần duyệt |
| Phân hoạch số nguyên đúng k phần | Bảng P(n,k) | O(1) mỗi truy vấn sau O(U²) |
| Chia tập có nhãn thành k khối | Bảng Stirling S(n,k) | O(1) mỗi truy vấn sau O(U²) |
| Catalan tới U | Truy hồi O(U²), hoặc tổ hợp trong miền hợp lệ | O(1) mỗi truy vấn sau tiền xử lý |
| Lát dải bằng gạch dài1,2 tới U | DP một chiều | O(1) mỗi truy vấn sau O(U) |

Không cần dựng mọi bảng nếu đề chỉ hỏi một loại thao tác. Chương trình tổng hợp phía sau cố ý giữ các bảng để minh họa sự khác nhau giữa mô hình;trong một bài riêng có thể bỏ phần không dùng.

### Giai thừa theo modulo nguyên tố

Để tính C(n,k) bằng factorial và inverse factorial theo modulo nguyên tố p,cần các giai thừa dùng làm mẫu khả nghịch. Một điều kiện đủ trong bài này là mọi chỉ số giai thừa nhỏ hơn p.

Chọn MOD=1000000007 và chỉ số tối đa1000. Đặt:

\[
fact[i]=i!\bmod MOD,
\qquad invFact[i]=(i!)^{-1}\bmod MOD.
\]

Tính fact tăng dần. Lấy invFact[1000] bằng lũy thừa fact[1000]^(MOD-2) modulo MOD,rồi đi xuống bằng:

\[
invFact[i-1]=invFact[i]\,i\bmod MOD.
\]

Khi0<=k<=n<=1000:

\[
C(n,k)=fact[n]invFact[k]invFact[n-k]\bmod MOD.
\]

Giảm modulo sau mỗi phép nhân hai phần dư trước khi nhân thêm thừa số thứ ba. Tích hai phần dư nhỏ hơn(MOD-1)²,vừa long long64 bit có dấu;tích ba phần dư chưa được giảm có thể vượt kiểu.

### Chỉ số phát sinh phải được tính đủ

Đường tới(a,b) cần giai thừa tới a+b. Catalan C_n cần tới2n. Nếu a,b,n đều không vượt500,giới hạn1000 là đủ.

Chỉ lập bảng tới max(a,b,n) có thể thiếu dù mọi tham số nhập đều nằm trong miền ấy. Ngược lại,nếu mọi truy vấn chỉ tới một cận nhỏ hơn,có thể đọc trước rồi lấy giới hạn thực cần dùng để tiết kiệm tiền xử lý.

### Hai cách tính Catalan và phép chia

Công thức C_n=C(2n,n)/(n+1) là phép chia nguyên chính xác trên các số đếm đầy đủ. Không dùng toán tử `/` để chia hai phần dư đã lấy modulo.

Trong chương trình dùng:

\[
C_n=C(2n,n)-C(2n,n+1)\pmod {MOD}.
\]

Nó tránh riêng phép chia cho n+1,nhưng cách tính hai tổ hợp bằng factorial vẫn cần điều kiện chỉ số nhỏ hơn MOD. Không diễn giải “dùng hiệu” là đã loại mọi giả thiết về bảng inverse factorial.

Nếu modulo hợp số hoặc chỉ số quá lớn,Pascal và các truy hồi chỉ dùng cộng,nhân là những hướng cần xét theo ràng buộc. Không tiếp tục dùng inverse của một giai thừa bằng0 chỉ vì công thức đếm về toán học vẫn đúng.

## 11. Bài toán hoàn chỉnh: tra cứu các mô hình đếm

Cho Q truy vấn thuộc năm loại dưới đây. In số cách theo modulo1000000007.

| Loại | Định dạng | Đối tượng được đếm |
|---|---|---|
| G | `G a b` | Đường từ(0,0) tới(a,b),chỉ đi R,U,không có điểm cấm |
| I | `I n k` | Phân hoạch số nguyên n thành đúng k phần dương,không phân biệt thứ tự |
| S | `S n k` | Phân hoạch một tập n phần tử có nhãn thành k khối không rỗng,không có nhãn khối |
| C | `C n` | Dãy ngoặc đúng có n cặp,một loại ngoặc |
| F | `F n` | Lát dải n ô bằng gạch dài1 và2,cùng loại không phân biệt |

Ràng buộc:

\[
1\le Q\le200000,
\qquad0\le a,b,n,k\le500.
\]

Ngân sách bộ nhớ minh họa là64 MiB. Các truy vấn độc lập;không có vật cản hoặc cập nhật được thêm ngầm vào truy vấn G.

Cấu hình rỗng được tính theo các định nghĩa đã nêu:

- G(0,0)=1,C_0=1,F(0)=1.
- P(0,0)=S(0,0)=1.
- Với n>0,P(n,0)=S(n,0)=0.
- Với k>n,P(n,k)=S(n,k)=0.

Không tính composition trong truy vấn I. Cũng không đặt tên cho k khối trong truy vấn S;muốn số cách cho các hộp có nhãn và đều không rỗng còn phải nhân k!.

### Dữ liệu vào và ra

Dòng đầu chứa Q. Q dòng sau chứa các truy vấn theo định dạng tương ứng. G,I,S đọc hai tham số;C,F đọc một tham số.

In Q dòng,mỗi dòng một đại diện trong[0,1000000007) cho số cách của truy vấn đó.

Ví dụ vào:

```text
14
G 0 0
G 2 3
I 0 0
I 5 2
I 7 3
I 3 5
S 0 0
S 5 2
S 3 5
C 0
C 3
C 4
F 0
F 5
```

Ví dụ ra:

```text
1
10
1
2
4
0
1
15
0
1
5
14
1
8
```

I(5,2)=2 và S(5,2)=15 là hai đáp án khác nhau có cùng cặp tham số. Việc chương trình dùng hai bảng là để giữ hai ý nghĩa trạng thái riêng,chứ không phải hai cách tối ưu cho cùng một số đếm.

## 12. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
#include <vector>
using namespace std;

constexpr int LIMIT = 500;
constexpr long long MOD = 1000000007LL;

long long powerModulo(long long base, long long exponent) {
    long long result = 1;
    while (exponent > 0) {
        if (exponent & 1LL) {
            result = result * base % MOD;
        }
        base = base * base % MOD;
        exponent /= 2;
    }
    return result;
}

class CountingTables {
private:
    vector<long long> factorial;
    vector<long long> inverseFactorial;
    vector<vector<long long>> integerPartitions;
    vector<vector<long long>> setPartitions;
    vector<long long> tilings;

    long long choose(int n, int k) const {
        if (k < 0 || k > n) {
            return 0;
        }
        long long result = factorial[n] * inverseFactorial[k] % MOD;
        return result * inverseFactorial[n - k] % MOD;
    }

public:
    CountingTables()
        : factorial(2 * LIMIT + 1, 1),
          inverseFactorial(2 * LIMIT + 1, 1),
          integerPartitions(LIMIT + 1,
                            vector<long long>(LIMIT + 1, 0)),
          setPartitions(LIMIT + 1,
                        vector<long long>(LIMIT + 1, 0)),
          tilings(LIMIT + 1, 0) {
        int factorialLimit = 2 * LIMIT;
        for (int i = 1; i <= factorialLimit; ++i) {
            factorial[i] = factorial[i - 1] * i % MOD;
        }
        inverseFactorial[factorialLimit] =
            powerModulo(factorial[factorialLimit], MOD - 2);
        for (int i = factorialLimit; i >= 1; --i) {
            inverseFactorial[i - 1] = inverseFactorial[i] * i % MOD;
        }

        integerPartitions[0][0] = 1;
        setPartitions[0][0] = 1;
        for (int n = 1; n <= LIMIT; ++n) {
            for (int k = 1; k <= n; ++k) {
                integerPartitions[n][k] =
                    (integerPartitions[n - 1][k - 1]
                     + integerPartitions[n - k][k]) % MOD;
                setPartitions[n][k] =
                    (setPartitions[n - 1][k - 1]
                     + k * setPartitions[n - 1][k]) % MOD;
            }
        }

        tilings[0] = 1;
        tilings[1] = 1;
        for (int n = 2; n <= LIMIT; ++n) {
            tilings[n] = (tilings[n - 1] + tilings[n - 2]) % MOD;
        }
    }

    long long gridPaths(int a, int b) const {
        return choose(a + b, a);
    }

    long long partitionInteger(int n, int k) const {
        return integerPartitions[n][k];
    }

    long long partitionSet(int n, int k) const {
        return setPartitions[n][k];
    }

    long long catalan(int n) const {
        long long result = choose(2 * n, n) - choose(2 * n, n + 1);
        if (result < 0) {
            result += MOD;
        }
        return result;
    }

    long long tileStrip(int n) const {
        return tilings[n];
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int queryCount;
    if (!(cin >> queryCount)) {
        return 0;
    }
    CountingTables tables;
    for (int query = 0; query < queryCount; ++query) {
        char type;
        int n;
        cin >> type >> n;
        long long answer = 0;

        if (type == 'G') {
            int b;
            cin >> b;
            answer = tables.gridPaths(n, b);
        } else if (type == 'I') {
            int k;
            cin >> k;
            answer = tables.partitionInteger(n, k);
        } else if (type == 'S') {
            int k;
            cin >> k;
            answer = tables.partitionSet(n, k);
        } else if (type == 'C') {
            answer = tables.catalan(n);
        } else if (type == 'F') {
            answer = tables.tileStrip(n);
        }
        cout << answer << '\n';
    }
    return 0;
}
```

### Các ô ngoài miền k<=n vẫn tồn tại và bằng0

Hai bảng phân hoạch được cấp501 hàng,501 cột và khởi tạo0. Chỉ ô(0,0) nhận1 ban đầu;vòng dựng chỉ ghi những ô1<=k<=n.

Vì vậy truy vấn k>n hoặc n=0,k>0 trả0 từ một ô hợp lệ trong bảng. Với n>0,k=0,ô vẫn0. Không cần sửa truy hồi để nhận chỉ số âm hoặc đặt mọi hàng0 thành1.

Trong P(n,k),ô P(n-k,k) có hàng nhỏ hơn n nên đã sẵn sàng. Trong S(n,k),hàng n-1 cũng đã xong. Vòng lặp không dùng một ô của tổng n hiện tại chưa hoàn tất làm dữ liệu của một tổng khác.

### Biên Catalan và phép chuẩn hóa hiệu

Ở n=0,choose(0,0)=1 còn choose(0,1)=0 nhờ nhánh ngoài miền, nên catalan(0)=1. Không truy cập inverseFactorial[-1].

Hai giá trị choose đều nằm trong[0,MOD),nên hiệu nằm trong(-MOD,MOD). Nếu âm,chỉ cộng MOD một lần là đủ chuẩn hóa. Không coi một phần dư âm là một số cách âm.

### Kiểu của biểu thức trong bảng Stirling

SetPartitions lưu long long, nên biểu thức k*setPartitions[n-1][k] được nhân bằng kiểu rộng trước khi cộng. K<=500 và mỗi phần dư nhỏ hơn MOD, nên tích nhỏ hơn khoảng5*10^11,vừa long long.

Nếu đổi bảng sang int để giảm vùng lưu,cần ép kiểu trước phép nhân,ví dụ1LL*k*setPartitions[n-1][k]. Chỉ gán biểu thức int vào biến long long sau khi nhân không sửa được tràn đã xảy ra.

Các phép nhân hai phần dư trong choose và powerModulo cũng vừa kiểu theo MOD cố định. Nếu đổi modulo lớn hơn,cần đánh giá lại chứ không chỉ sửa một hằng số.

## 13. Chứng minh chương trình và tổng chi phí

Bảng factorial, inverseFactorial đúng theo truy hồi giai thừa và Fermat,vì mọi chỉ số không vượt1000<MOD. Hàm choose vì thế trả đúng hệ số nhị thức theo modulo,đồng thời trả0 cho k ngoài miền.

Bảng integerPartitions áp dụng phép tách có hoặc không có phần1 với biên đúng. Bảng setPartitions áp dụng phép tách theo khối chứa phần tử có nhãn cuối. Quy nạp theo n cho hai bảng đúng với hai mô hình phân hoạch riêng.

Tilings được dựng theo độ dài tăng với hai lựa chọn viên đầu và các cấu hình rỗng đúng. GridPaths dùng song ánh dãy bước;Catalan dùng công thức tổng đường trừ những đường vi phạm,đã được chứng minh bằng phản xạ.

Mỗi truy vấn chỉ đọc đúng loại tham số và trả giá trị từ công thức hoặc bảng tương ứng. Do đó chương trình trả đúng số đếm đã định nghĩa theo modulo,không trộn các mô hình có cùng tham số.

### Thời gian

Gọi U=500 là giới hạn DP. Dựng hai bảng phân hoạch mất O(U²),bảng lát gạch O(U),giai thừa tới2U mất O(U) và một lần lũy thừa nhanh O(log MOD).

Mỗi truy vấn trong mã dùng O(1) phép toán kiểu số cố định sau tiền xử lý. Tổng:

\[
O(U^2+\log MOD+Q).
\]

Không dựng lại các bảng cho từng truy vấn. Đó là lợi ích của việc các truy vấn dùng chung giới hạn và modulo cố định.

### Bộ nhớ

Hai bảng DP dùng2*(U+1)² phần tử long long. Nếu long long8 byte,vùng phần tử của chúng ở U=500 chiếm4016016 byte,khoảng3.83 MiB,trước chi phí quản lý các vector hàng.

Các mảng giai thừa và lát gạch dùng O(U),truy vấn được đọc từng dòng,không lưu cả Q dòng. Tổng bộ nhớ O(U²),phù hợp ngân sách64 MiB của bài minh họa theo kích thước kiểu đã nêu.

Nếu nâng U lên hàng trăm nghìn,hai bảng bình phương không còn phù hợp. Không suy từ truy vấn O(1) rằng có thể tiền xử lý mọi giới hạn;tiền xử lý và vùng lưu vẫn là phần của toàn bộ lời giải.
## 14. Những thay đổi nhỏ về đề có thể đổi toàn bộ công thức

### Đúng k phần khác mỗi phần không vượt k

P(n,k) đếm đúng k phần dương. Nó không trực tiếp đếm các phân hoạch có mọi phần không vượt k.

Với n=5,k=2:

```text
Đúng2 phần: 1+4, 2+3                           => 2 cách.
Mỗi phần không vượt2: 1+1+1+1+1, 1+1+1+2, 1+2+2 => 3 cách.
```

Có những song ánh liên hệ các đại lượng phân hoạch. Chẳng hạn,biểu diễn một phân hoạch bằng các hàng ô có độ dài là từng phần rồi chuyển hàng thành cột cho song ánh giữa “đúng k phần” và “phần lớn nhất bằng k”. Song ánh đó không đổi “bằng k” thành “không vượt k” một cách tùy ý.

Nếu cần các phần khác nhau đôi một,phép lấy kích thước theo DP kiểu đổi tiền có thể phải giới hạn mỗi kích thước dùng một lần. Nếu có phần0 hoặc phần âm,phạm vi cấu hình lại khác hẳn;cho phép số phần không bị chặn cùng phần0 có thể tạo nhiều cách ghi cùng một tổng theo một hợp đồng chưa rõ.

Bài này luôn dùng phần dương,không phân biệt thứ tự và số phần được chỉ định ở truy vấn I. Giữ ba điều kiện đó khi dùng bảng P.

### Nhãn của khối và thứ tự bên trong khối

S(n,k) không phân biệt thứ tự các khối và cũng không xếp thứ tự các phần tử bên trong một khối. Một khối là một tập con.

Nếu mỗi khối cần là một hàng có thứ tự bên trong,nó không còn là số Stirling loại hai của bài. Nếu các hộp mang tên,cần xét phép gán nhãn khối;với đúng k hộp đều không rỗng,có k!S(n,k).

Không tự chia cho k! khi bắt đầu từ một bài cho phép hộp rỗng. Các cách gán vào k hộp có thể dùng ít hơn k hộp,hoán đổi những hộp rỗng không tạo k! cấu hình khác nhau theo cùng một phép gộp.

Ví dụ2 phần tử vào2 hộp có tên,có2²=4 cách. Chia4 cho2! cho2,nhưng số phân hoạch thành đúng2 khối chỉ là1. Hai cách dồn tất cả vào một hộp vi phạm yêu cầu đủ hai khối không rỗng.

### Ghép cặp không cắt nhau khác ghép cặp tùy ý

Với4 điểm đã cố định theo thứ tự quanh đường tròn,có3 cách ghép chúng thành hai cặp nếu cho phép dây cắt nhau. Chỉ2 cách không cắt nhau,đúng C_2=2.

Nếu bài bỏ điều kiện không cắt,không dùng Catalan. Nếu các điểm không có thứ tự hình học cố định hoặc có màu và điều kiện cặp hợp lệ riêng,cần đọc lại đối tượng và phép tách.

Tương tự,cây có thứ tự trái–phải khác cây không phân biệt hai bên. Đối xứng không thể được xử lý chỉ bằng cách chia mọi số đếm cho2 tại mỗi nút vì các cấu trúc có hai cây con giống nhau có số bản sao khác cấu trúc không đối xứng.

### Lát gạch có màu hoặc vị trí cấm

F(n)=F(n-1)+F(n-2) đúng khi mỗi loại gạch chỉ có một kiểu và mọi vị trí hợp lệ như nhau. Nếu có a màu gạch dài1 và b màu gạch dài2,phân biệt màu trong kết quả,truy hồi trở thành:

\[
F(n)=aF(n-1)+bF(n-2),
\]

với biên phải xác định lại,F(0)=1 và F(1)=a.

Nếu có ô cấm,quy tắc phủ kín cần được mô tả rõ. Nếu bài lát một bảng2 chiều bằng domino,nó không tự quy về dải1 chiều bằng cách lấy số ô làm n;hình dạng và các đường biên ảnh hưởng khả năng đặt gạch.

Một truy hồi ngắn đúng nhờ cấu trúc phần còn lại sau lựa chọn đầu. Khi hình dạng phần còn lại có thể thay đổi,n chỉ là tổng số ô có thể chưa đủ mô tả trạng thái.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả hoặc cách sửa |
|---|---|
| Dùng số hàng,cột làm số bước mà không trừ1 | Đếm đường tới sai tọa độ |
| Dùng tổ hợp không cấm cho lưới có vật cản | Nhận cả những đường vi phạm |
| Trừ riêng mọi điểm cấm mà không xét giao | Có thể trừ một đường nhiều lần |
| Xem đường đi với nhiều hướng như dãy bước có độ dài cố định a+b | Có thể bỏ vòng lặp hoặc những độ dài khác được phép |
| Dùng C(n-1,k-1) cho phân hoạch số nguyên không thứ tự | Đang đếm composition có thứ tự |
| Chia số composition cho k! | Các phần trùng nhau có số cách sắp không đều |
| Dùng cùng bảng cho P(n,k) và S(n,k) | Mất phân biệt kích thước phần với nhãn phần tử |
| Đặt mọi ô n=0 hoặc k=0 bằng1 | Nhận các cấu hình không thể tồn tại ngoài(0,0) |
| Tính P(n-k,k) với k>n | Truy cập chỉ số âm thay vì trả0 |
| Bỏ hệ số k trong truy hồi Stirling | Quên chọn khối chứa phần tử có nhãn mới |
| Nhân thêm k! vào S khi khối không có nhãn | Đếm mỗi phân hoạch theo nhiều cách đặt tên không thuộc đề |
| Dùng C(2n,n) cho ngoặc đúng | Chỉ kiểm tra cân bằng cuối,bỏ điều kiện ở mọi tiền tố |
| Dùng Catalan khi cây không có thứ tự hoặc ghép cặp được cắt | Mô hình không còn đúng phép tách đã chứng minh |
| Đặt C_0 hoặc F(0) bằng0 | Xóa các cấu trúc có phần con rỗng hoặc cách lát rỗng |
| Dùng F(n) của một cách đánh chỉ số Fibonacci khác | Có thể lệch1;chốt biên trước khi dùng tên dãy |
| Chỉ lập giai thừa tới500 | Đường và Catalan trong chương trình có thể cần tới1000 |
| Chia nguyên hai phần dư để tính Catalan | Không phải phép chia chính xác của số đếm đầy đủ |
| Dùng inverse factorial khi chỉ số chạm modulo | Có thể cần nghịch đảo của0,không tồn tại |
| Tính kết quả nguyên lớn rồi cuối cùng mới `%` | Tràn có thể xảy ra trước khi lấy dư |

### Không nhận diện công thức chỉ từ vài giá trị đầu

Các dãy khác nhau có thể cùng có giá trị1,1,2 ở những chỉ số đầu. Số Catalan và số cách lát dải đều bắt đầu như vậy nhưng tại n=3 lần lượt là5 và3.

Một số cặp tham số còn cho hai mô hình cùng kết quả tình cờ. Đường tới(1,1) có2 cách,Catalan C_2 cũng là2,nhưng tham số kích thước và đối tượng không giống nhau.

Muốn dùng một công thức cho cấu trúc mới,cần song ánh hoặc truy hồi cùng biên,không chỉ một phép tra dãy giá trị. Ca kiểm thử nhỏ giúp bác bỏ giả thuyết sai nhưng không thay cho chứng minh mô hình.

### Đầu ra modulo không phải số lượng đầy đủ

Một số dư bằng0 chưa chứng minh không có cấu hình;nó có thể là một số lượng dương chia hết MOD. So hai phần dư cũng không cho biết số lượng nguyên nào lớn hơn.

Nếu một thuật toán khác của bài cần biết “có ít nhất K cách” hoặc chọn cấu hình thứ K,phải giữ đủ thông tin cho so sánh,có thể dùng đếm bị chặn theo K hoặc kiểu khác với chứng minh thích hợp. Không sử dụng bảng modulo làm bảng số lượng chính xác rồi nhị phân theo thứ tự các giá trị phần dư.

## 16. Tự tạo ca kiểm thử và đối chiếu

Các gợi ý sau phục vụ người học kiểm tra cài đặt. Chúng chưa phải thông báo mã đã được biên dịch,đã chạy hoặc đã nhận Accepted.

### Những giá trị nhỏ tính được bằng tay

| Truy vấn | Kết quả nguyên | Điều được kiểm tra |
|---|---:|---|
| G(0,0) | 1 | Đường rỗng |
| G(0,5) | 1 | Chỉ một hướng |
| G(1,4) | 5 | Chọn vị trí của một bước khác loại |
| G(2,2) | 6 | Đường không có ràng buộc chéo |
| P(0,0) | 1 | Phân hoạch rỗng |
| P(0,2) | 0 | Tổng0 không có hai phần dương |
| P(4,2) | 2 | 1+3 và2+2 |
| P(5,3) | 2 | 1+1+3 và1+2+2 |
| P(7,3) | 4 | Cả hai nhánh có hoặc không có phần1 |
| P(3,5) | 0 | Số phần vượt tổng |
| S(0,0) | 1 | Tập rỗng chia thành0 khối |
| S(3,2) | 3 | Nhãn phần tử tạo ba cách |
| S(4,2) | 7 | Số Stirling khác phân hoạch số nguyên |
| S(4,3) | 6 | Chọn cặp duy nhất cùng khối |
| C_0,C_1,C_2,C_3,C_4,C_5 | 1,1,2,5,14,42 | Biên và các cấu trúc Catalan |
| F(0),F(1),F(2),F(3),F(4),F(5) | 1,1,2,3,5,8 | Biên và bước truy hồi lát gạch |

Các giá trị đều nhỏ hơn MOD,nên số nguyên trong bảng chính là số dư cần in. Sau những ca này,cần thử các chỉ số gần500 và truy vấn cần giai thừa tới1000 để kiểm tra cận bảng.

### Liệt kê đường đi độc lập

Với a,b nhỏ,sinh mọi dãy gồm đúng a chữ R,b chữ U. Mỗi dãy là một đường,không tạo bản sao theo thứ tự chọn hai chữ giống nhau.

Đối chiếu số dãy với C(a+b,a). Nếu có điểm cấm,đi theo tọa độ từng tiền tố của dãy và loại ngay đường chạm điểm cấm;so số còn lại với DP lưới.

Với Catalan,sinh các dãy có n chữ R,n chữ U rồi chỉ giữ những dãy có số U không vượt số R ở mọi tiền tố. Cách này kiểm tra trực tiếp điều kiện không vượt đường chéo,không dùng lại công thức hiệu hai tổ hợp.

Số dãy tăng rất nhanh,nên chỉ dùng miền nhỏ. Việc liệt kê phục vụ đối chiếu,không được đưa vào lời giải chính rồi vẫn công bố chi phí bảng O(U²+Q).

### Liệt kê phân hoạch số nguyên

Dùng tìm kiếm trên các phần viết không giảm. Ở một bước,giữ tổng còn lại,số phần còn lại và giá trị tối thiểu được phép chọn. Chỉ chọn phần tiếp theo không nhỏ hơn phần trước.

Khi số phần còn lại bằng0,chỉ tăng đáp án nếu tổng còn lại cũng bằng0. Vì mỗi đa tập phần dương có đúng một cách viết không giảm,cách sinh không đếm lại các hoán vị của cùng một phân hoạch.

Với n=4,liệt kê toàn bộ:

```text
4
1+3
2+2
1+1+2
1+1+1+1
```

Tổng5 phân hoạch,chia theo số phần lần lượt P(4,1)=1,P(4,2)=2,P(4,3)=1,P(4,4)=1. Một bộ sinh composition sẽ thêm những thứ tự khác và cho tổng8;đó là một dấu hiệu đã đếm sai mô hình.

Khi n=k=0,bộ sinh phải nhận một cấu hình hoàn tất ngay từ đầu. Nếu chỉ tăng đáp án sau khi chọn được ít nhất một phần,nó sẽ làm sai trường hợp rỗng và không còn là nguồn đối chiếu đúng.

### Liệt kê phân hoạch tập có nhãn

Trên tập nhỏ{1,...,n},xử lý phần tử theo nhãn tăng dần. Với mỗi phần tử,có thể đặt nó vào một khối đang có,hoặc tạo đúng một khối mới ở cuối danh sách khối.

Các khối được đặt thứ tự chuẩn theo thời điểm phần tử nhỏ nhất của chúng xuất hiện. Không tạo nhiều lựa chọn tên khác nhau cho cùng một khối mới. Cách này tránh liệt kê mọi hoán vị tên khối rồi phải chia sau.

Đếm các cấu hình kết thúc có k khối và so với S(n,k). Với n=4,các số theo k=1,2,3,4 là1,7,6,1,tổng Bell bằng15.

Đừng dùng cùng một bộ sinh không giảm của phân hoạch số nguyên để tham chiếu S;biết kích thước các khối chưa xác định phần tử nào nằm trong mỗi khối. Hai oracle cần bám hai định nghĩa riêng.

### Kiểm tra chéo Catalan bằng hai cách tính

Trên một miền nhỏ,tính Catalan bằng truy hồi tích C_i*C_(n-1-i) rồi so với hiệu hai tổ hợp. Hai cách dùng cùng định nghĩa nhưng thực hiện các phép toán khác nhau,giúp phát hiện lỗi ở công thức hoặc bảng giai thừa.

Ngoài ra,so với liệt kê ngoặc đúng hoặc DP trạng thái(số dấu mở đã dùng,số dấu đóng đã dùng),chỉ cho đặt dấu đóng khi chưa nhiều hơn dấu mở. Cách kiểm tra điều kiện tiền tố này không cần phép phản xạ hoặc nghịch đảo.

Nếu xây bảng tổ hợp bằng Pascal để tham chiếu,sẽ còn tách được lỗi inverse factorial. Không chỉ gọi cùng một hàm choose ở hai phía rồi coi sự bằng nhau là một đối chiếu độc lập.

Với cây,số nút trong n và số lá n+1 là hai tham số khác nhau. Nếu công cụ liệt kê dùng tổng số nút,một cây đầy đủ có2n+1 nút;phải chuyển đúng tham số trước khi so với C_n.

### Liệt kê cách lát dải

Trên n nhỏ,sinh mọi dãy các số1,2 có tổng n. Mỗi số là độ dài một viên theo thứ tự từ trái sang phải;cùng một dãy xác định đúng một cách lát.

Ví dụ n=4,có các dãy:

```text
1,1,1,1
1,1,2
1,2,1
2,1,1
2,2
```

Có5 cách. Dãy1,1,2 và2,1,1 khác vị trí viên dài2,nên không được gộp như một phân hoạch số nguyên của4.

Có thể so tiếp với tổng C(n-j,j) theo số viên dài2. Truy hồi hai trạng thái,liệt kê dãy và đếm vị trí viên là ba cách giải thích bổ sung nhau trên miền nhỏ.

### Các quan hệ cần giữ

- G(a,b)=G(b,a);với a,b>0,G(a,b)=G(a-1,b)+G(a,b-1).
- P(n,1)=P(n,n)=1 và S(n,1)=S(n,n)=1 với n>=1;hai bảng cùng có các biên này nhưng không giống nhau ở mọi ô.
- S(n,2)=2^(n-1)-1 với n>=1,do chia một tập thành hai khối không rỗng như đã giải thích.
- S(n,n-1)=C(n,2) với n>=2,vì chỉ có một khối hai phần tử,các khối còn lại đơn.
- Tổng P(5,k) trên k=0 tới5 bằng7;còn tổng S(5,k) bằng52.
- Catalan từ truy hồi và từ tổ hợp phải bằng nhau theo cùng modulo trong miền giai thừa hợp lệ.
- F(n) phải bằng tổng C(n-j,j) trên j=0 tới floor(n/2).

Khi kiểm tra các đẳng thức có tổng,tích,lũy thừa,giữ đủ kiểu hoặc so theo cùng modulo. Một chương trình kiểm tra tự tràn không còn là nguồn xác nhận đáng tin.

### Đổi thứ tự và đặt lại tên

Đổi tên các phần tử có nhãn bằng một song ánh không làm số Stirling đổi. Đổi tên R,U cùng với đổi hai tọa độ giữ số đường lưới. Đổi thứ tự các truy vấn chỉ được đổi thứ tự các dòng đáp án,vì chúng không cập nhật bảng.

Những phép đổi tên đó không đồng nghĩa bỏ nhãn hoặc bỏ thứ tự. Chuyển hai phần tử phân biệt thành cùng một loại thay đổi đối tượng đếm,không phải phép kiểm tra bất biến của cùng bài.

Hỏi lại một truy vấn sau nhiều truy vấn khác phải trả cùng kết quả. Một ca xen kẽ `I 5 2`, `S 5 2`, `C 0`, `F 0`, `G 0 0`, rồi hỏi lại hai truy vấn đầu giúp phát hiện đọc sai số tham số hoặc sửa nhầm dữ liệu dùng chung.

### Cận bảng và số học

Thử G(500,500),C_500 và các ô P,S tại n,k gần500. Những ca đó kiểm tra việc cấp1001 ô giai thừa và đủ501 chỉ số ở mỗi chiều DP.

Giữ thêm các truy vấn k>n,gồm n=0,k=500,để chắc chương trình không truy cập n-k hoặc n-k-1 âm. Truy vấn C_0 phải gọi choose ngoài miền một cách an toàn cho hạng thứ hai,không cố lấy inverse factorial có chỉ số âm.

Các số đếm lớn không thể được kiểm tra bằng cách tính giai thừa nguyên trong long long rồi lấy modulo ở cuối. Dùng Pascal,truy hồi độc lập hoặc số nguyên đủ rộng phù hợp để tạo đáp án chuẩn.

### Đọc phản hồi từ hệ thống chấm

Nếu bị Wrong Answer ngay trên dữ liệu nhỏ,hãy xác định phần bị đếm trùng:thứ tự các phần,nhãn của khối,vai trò của lá hoặc điều kiện cân bằng tiền tố. Những lỗi mô hình cần sửa định nghĩa trạng thái hoặc công thức,trước khi đổi kiểu số.

Nếu sai ở biên0,kiểm tra cấu trúc rỗng và các ô(0,0),không đặt đồng loạt toàn hàng hoặc cột bằng1. Nếu chỉ một loại truy vấn sai,đối chiếu bảng và hợp đồng riêng của loại đó thay vì thay mọi truy hồi cùng lúc.

Nếu chỉ sai ở chỉ số lớn,kiểm tra giới hạn giai thừa,kiểu của phép nhân k*S và việc giảm modulo sau từng tích. Nếu lỗi thực thi,kiểm tra chỉ số âm,kích thước U+1 và việc G,I,S đọc hai số còn C,F chỉ đọc một.

Nếu bị Time Limit Exceeded,đếm số trạng thái tiền xử lý và xem có dựng lại bảng cho mỗi truy vấn hoặc liệt kê các cấu hình chỉ để lấy số lượng hay không. Nếu bị Memory Limit Exceeded,ước lượng các bảng bình phương,vùng truy vấn lưu cùng lúc và dữ liệu liệt kê còn sót trong bản giải chính.

Đã thử nhiều ca không thay cho chứng minh ràng buộc. Ngược lại,một công thức đúng chưa thay cho kiểm tra chỉ số và kiểu số trong phiên bản thực thi. Khi luyện bài,cần kết hợp định nghĩa,phép chứng minh và kết quả chạy thực tế trên môi trường của mình.

## 17. Câu hỏi tự kiểm tra

1. **Đường không cấm từ(0,0) tới(a,b) cần bao nhiêu bước?** A bước R,b bước U,tổng a+b;chọn vị trí của một loại bước cho C(a+b,a).
2. **Bảng h hàng,w cột ô dùng khoảng cách nào?** H-1 và w-1,nếu đi giữa hai ô góc theo hai hướng đơn điệu.
3. **Vì sao có vật cản thường phải đổi phương pháp?** Công thức không cấm vẫn nhận đường qua vật cản;DP hoặc cách xử lý điều kiện phải loại chúng đúng.
4. **Composition khác phân hoạch số nguyên ở đâu?** Composition giữ thứ tự các phần,phân hoạch số nguyên chỉ giữ đa tập các phần.
5. **Vì sao không chia số composition cho k! nói chung?** Các phân hoạch có phần giống nhau có số cách sắp khác nhau.
6. **P(n,k) tách theo hai trường hợp nào?** Có ít nhất một phần1,hoặc mọi phần ít nhất2.
7. **Số Stirling S(n,k) giữ nhãn gì?** Nhãn từng phần tử được giữ;nhãn và thứ tự các khối không được giữ.
8. **Hệ số k trong truy hồi Stirling đến từ đâu?** Chọn một trong k khối đang có để thêm phần tử mới vào.
9. **Vì sao C(2n,n) chưa phải số ngoặc đúng?** Nó chỉ cố định tổng số dấu,có thể có tiền tố đóng nhiều hơn mở.
10. **C_0=1 có ý nghĩa gì?** Một cấu trúc rỗng,như một dãy ngoặc rỗng hoặc đường rỗng,phục vụ cả truy hồi tích.
11. **Cây nào được đếm bởi C_n ở ví dụ?** Cây nhị phân đầy đủ có thứ tự trái–phải,với n nút trong và n+1 lá.
12. **Dãy lát dải có biên gì?** F(0)=F(1)=1,F(n)=F(n-1)+F(n-2) với n>=2.
13. **Có thể chỉ dựng giai thừa tới max tham số nhập không?** Chưa;đường dùng a+b,Catalan dùng2n.
14. **Dùng hiệu hai tổ hợp cho Catalan đã bỏ mọi giả thiết modulo chưa?** Chưa;cách tính các tổ hợp bằng inverse factorial vẫn cần mẫu khả nghịch.
15. **Số dư0 có chứng minh không có cấu hình không?** Không;số cách thật có thể dương và chia hết modulo.
16. **Muốn nhận diện một cấu trúc Catalan hoặc Fibonacci cần gì?** Một song ánh hoặc truy hồi cùng điều kiện biên và cùng nghĩa kích thước,chứ không chỉ vài giá trị đầu giống nhau.

Khi đếm đường đi,phân hoạch hoặc một cấu trúc quen thuộc,hãy chỉ rõ nhãn,thứ tự,cấu hình rỗng và phép tách duy nhất. Từ mô hình đó mới chọn công thức hoặc DP,đánh giá số trạng thái và tổ chức số học phù hợp với giới hạn của đề.