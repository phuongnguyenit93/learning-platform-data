# Áp dụng quy tắc cộng, nhân và đếm theo phần bù

Nhiều bài đếm trong lập trình thi đấu không cần một công thức tổ hợp phức tạp. Khó khăn nằm ở việc mô tả đúng đối tượng, tách các trường hợp không giao nhau và nhận ra khi nào đếm những đối tượng không mong muốn đơn giản hơn.

Ba công cụ nền tảng là:

- **Quy tắc cộng:** ghép số lượng của các trường hợp rời nhau.
- **Quy tắc nhân:** xây một đối tượng qua các bước có số lựa chọn xác định.
- **Đếm theo phần bù:** lấy toàn bộ trừ những đối tượng không thỏa yêu cầu.

Bài học đi từ mô hình tập hợp và cây lựa chọn tới một chương trình C++17 đếm chuỗi nhị phân có ít nhất một cặp 11 liên tiếp. Trong ví dụ đó, quy tắc nhân đếm toàn bộ chuỗi, quy tắc cộng xây số chuỗi tránh 11, còn phần bù cho đáp án cần tìm.

## 1. Xác định chính xác thứ đang được đếm

Trước khi cộng hoặc nhân, hãy hoàn thành câu:

> Một đối tượng hợp lệ là ..., và hai đối tượng được xem là khác nhau khi ...

Điều này quyết định mọi phép tính phía sau.

### 1.1. Chuỗi, số và tập không phải cùng một đối tượng

Với ba ký tự 0,1,2, hai chuỗi 12 và 21 khác nhau vì thứ tự vị trí khác nhau. Tập {1,2} và {2,1} lại là cùng một tập.

Một mã gồm ba chữ số có thể cho phép 007. Một số nguyên có đúng ba chữ số thập phân thì không thể bắt đầu bằng 0. Hai đề có cùng tập ký hiệu nhưng số lượng khác nhau.

Chọn hai người cho hai vai trò “trưởng nhóm” và “thư ký” có thứ tự vai trò. Chọn một nhóm hai người không gắn chức danh không có thứ tự ấy.

Nếu không phân biệt từ đầu, lời giải có thể đếm đúng một tập khác với tập đề yêu cầu.

### 1.2. Những câu cần đọc từ đề

| Thuộc tính | Câu cần xác định |
|---|---|
| Thứ tự | AB và BA có khác nhau không? |
| Lặp lại | Một ký hiệu hoặc một người được dùng nhiều lần không? |
| Vị trí | Các ô, người nhận, nhiệm vụ có được phân biệt không? |
| Độ dài | Chính xác n, tối đa n hay một khoảng? |
| Số 0 đầu | Có được phép ở vị trí đầu không? |
| Đồng nhất | Hai vật cùng giá trị có vẫn là hai vật phân biệt không? |
| Điều kiện | “Ít nhất”, “đúng”, “nhiều nhất” áp dụng cho đại lượng nào? |

Không tự thêm điều kiện “không lặp” chỉ vì đề nói chọn. Cũng không mặc định các vật cùng màu là không phân biệt nếu input cho các vật có ID riêng.

### 1.3. Tập vũ trụ và tập cần đếm

Gọi U là tập tất cả đối tượng đang xét, A là tập đối tượng thỏa yêu cầu. Ký hiệu |A| là số phần tử của A.

Ví dụ:

~~~text
U = các chuỗi độ dài 4 trên {a,b,0,1}
A = các chuỗi trong U có ít nhất một chữ số
~~~

Các phép đếm đều phải giữ đúng U này. Không lấy tổng chuỗi độ dài 4 rồi trừ chuỗi sai có độ dài 3.

### 1.4. Không chọn gì cũng có thể là một cách

Có đúng một chuỗi độ dài 0: chuỗi rỗng. Có đúng một cách chọn tập con rỗng. Điều này không giống không có lời giải.

~~~text
0 cách: không tồn tại đối tượng hợp lệ
1 cách rỗng: tồn tại đúng một đối tượng, không có thành phần
~~~

Khi xây đối tượng qua 0 bước, số cách thường là tích rỗng, bằng 1. Khi cộng số cách của một tập trường hợp rỗng, tổng bằng 0.

Đây là nguồn gốc của nhiều giá trị khởi tạo trong công thức và quy hoạch động, không chỉ một mẹo để code chạy.

## 2. Quy tắc cộng: chia thành các trường hợp rời nhau

Nếu:

~~~text
A = A1 ∪ A2 ∪ ... ∪ Ak
Ai và Aj không có phần tử chung khi i≠j
~~~

thì:

~~~text
|A| = |A1|+|A2|+...+|Ak|
~~~

Mỗi đối tượng nằm trong đúng một nhóm, nên cộng số lượng các nhóm không làm thiếu hoặc trùng.

Cần kiểm tra cả hai điều:

1. **Phủ hết:** mọi đối tượng cần đếm thuộc ít nhất một nhóm.
2. **Rời nhau:** không đối tượng nào thuộc hai nhóm khác nhau.

Chia trường hợp theo một thuộc tính có giá trị duy nhất, như độ dài hoặc ký tự đầu, thường giúp đạt cả hai điều.

### 2.1. Ví dụ: chuỗi có hai độ dài

Cho bảng chữ cái {A,B,C}; cho phép lặp. Đếm các chuỗi có độ dài 2 hoặc 3.

Các nhóm theo độ dài rời nhau:

~~~text
độ dài 2: 3^2=9 chuỗi
độ dài 3: 3^3=27 chuỗi
tổng: 9+27=36
~~~

Không có chuỗi nào đồng thời dài 2 và dài 3.

Không lấy 9×27: đó sẽ là đếm một cặp gồm một chuỗi dài 2 và một chuỗi dài 3, khác đối tượng ban đầu.

### 2.2. Chữ “hoặc” không tự bảo đảm rời nhau

Đếm các số trong 1..30 chia hết cho 4 hoặc 6.

~~~text
chia hết cho 4: 4,8,12,16,20,24,28
chia hết cho 6: 6,12,18,24,30
~~~

Cộng 7+5=12 đếm 12 và 24 hai lần.

Có thể sửa bằng một phân hoạch:

~~~text
nhóm 1: chia hết cho 4
nhóm 2: chia hết cho 6 nhưng không chia hết cho 4
~~~

Nhóm 2 là 6,18,30, có 3 số. Đáp án:

~~~text
7+3=10
~~~

Không nhất thiết phải học ngay một công thức cho rất nhiều tập giao nhau. Trước hết, hãy biết kiểm tra giao và viết lại các nhóm sao cho rời nhau.

### 2.3. Chọn một đại diện phân loại duy nhất

Giả sử cần đếm các chuỗi có ký tự 1. Chia theo “có 1 ở vị trí i” thường trùng: chuỗi 111 thuộc nhiều nhóm.

Chia theo “vị trí xuất hiện đầu tiên của 1” thì không trùng, vì mỗi chuỗi có 1 chỉ có một vị trí đầu tiên như vậy.

Tương tự có thể dùng:

~~~text
vị trí cuối cùng thỏa điều kiện
chỉ số nhỏ nhất của một phần tử được chọn
giá trị chính xác của một tham số
số lượng chính xác các thành phần đặc biệt
~~~

Cách phân loại phải được định nghĩa từ đối tượng cuối, không phụ thuộc một lựa chọn tùy ý của người đếm.

### 2.4. Nhóm có 0 phần tử vẫn hợp lệ

Một nhánh có thể không tạo được đối tượng nào; đóng góp của nó là 0. Đừng bỏ kiểm tra biên chỉ vì một công thức đúng với hầu hết trường hợp.

Ví dụ đếm chuỗi dài n có đúng k vị trí bằng 1: nếu k>n thì đáp án là 0. Không cần cố biến k thành một chỉ số hợp lệ khác.

## 3. Quy tắc nhân: xây đối tượng qua các bước

Giả sử mỗi đối tượng được tạo qua k bước. Với mọi tiền tố hợp lệ tới bước i−1, có đúng ci lựa chọn cho bước i, và mỗi chuỗi lựa chọn tạo một đối tượng khác nhau.

Khi đó:

~~~text
số đối tượng = c1×c2×...×ck
~~~

Cần hai bảo đảm:

- Mọi chuỗi lựa chọn được tính đều tạo đối tượng hợp lệ và mọi đối tượng cần đếm tạo được.
- Không có hai chuỗi lựa chọn khác nhau cùng tạo một đối tượng được xem là giống nhau.

Quy tắc cộng và nhân được giải thích bằng tập hợp và các cặp có thứ tự trong [Discrete Mathematics: An Open Introduction — Additive and Multiplicative Principles](https://discrete.openmathbooks.org/dmoi3/sec_counting-addmult.html).

### 3.1. Ví dụ: mã theo vị trí

Một mã có hai chữ cái A..Z, tiếp theo ba chữ số 0..9. Cho phép lặp và cho phép số 0 ở phần chữ số.

~~~text
vị trí 1: 26 lựa chọn
vị trí 2: 26 lựa chọn
vị trí 3: 10 lựa chọn
vị trí 4: 10 lựa chọn
vị trí 5: 10 lựa chọn

tổng = 26×26×10×10×10 = 676 000
~~~

Các vị trí phân biệt, nên đổi thứ tự ký tự có thể tạo mã khác. Quy trình chọn từng vị trí xác định mã duy nhất và ngược lại.

Nếu hai chữ cái phải khác nhau, phần đầu thành 26×25. Không được giữ 26×26 rồi trừ một số lượng không xác định ở cuối.

### 3.2. Lựa chọn cụ thể có thể phụ thuộc bước trước

Có 5 ký hiệu. Đếm chuỗi dài 3 mà hai ký hiệu kề nhau luôn khác nhau.

~~~text
ký hiệu đầu: 5 cách
ký hiệu thứ hai: 4 cách, loại ký hiệu đầu
ký hiệu thứ ba: 4 cách, loại ký hiệu thứ hai

tổng = 5×4×4 = 80
~~~

Tập 4 ký hiệu được chọn ở bước sau phụ thuộc ký hiệu trước, nhưng **số lượng** luôn là 4. Vì vậy vẫn nhân được.

Nếu yêu cầu mọi ký hiệu khác nhau, bước thứ ba chỉ còn 3 cách:

~~~text
5×4×3 = 60
~~~

Không đánh đồng “khác ký hiệu ngay trước” với “khác tất cả ký hiệu trước”.

### 3.3. Không cần độc lập xác suất để nhân số cách

Trong bài chọn không hoàn lại, lựa chọn thứ hai phụ thuộc lựa chọn đầu. Ví dụ chọn người cho hai vai trò khác nhau từ 6 người, không ai nhận cả hai vai trò:

~~~text
6×5=30
~~~

Danh tính 5 người còn lại phụ thuộc người đã chọn, nhưng số người còn lại luôn là 5.

“Độc lập” trong xác suất là một khái niệm khác. Điều cần chứng minh ở đây là số nhánh tiếp theo tại mỗi bước phù hợp với hệ số đang nhân, không phải xác suất của các sự kiện độc lập.

### 3.4. Khi số nhánh không giống nhau

Có hai loại mẫu:

~~~text
loại A: 2 mẫu, mỗi mẫu có 3 hậu tố
loại B: 3 mẫu, mỗi mẫu có 2 hậu tố
~~~

Một đối tượng giữ cả loại, mã mẫu và hậu tố. Số lượng:

~~~text
loại A: 2×3=6
loại B: 3×2=6
tổng: 6+6=12
~~~

Không lấy tổng 5 mẫu rồi nhân 3 hậu tố, vì các mẫu loại B chỉ có 2 hậu tố. Cũng không nhân 2×3×3×2, vì một đối tượng không chọn đồng thời cả hai loại.

Khi số lựa chọn phụ thuộc nhóm tiền tố, hãy chia tiền tố thành nhóm phù hợp, nhân bên trong nhóm rồi cộng các nhóm.

### 3.5. Nhân có thể đếm quá nhiều nếu quy trình không duy nhất

Chọn một nhóm hai người từ 4 người A,B,C,D.

Quy trình “chọn người thứ nhất rồi người thứ hai khác người đầu” cho:

~~~text
4×3=12
~~~

Nhưng nhóm {A,B} được tạo bởi cả (A,B) và (B,A). Có đúng 2 thứ tự cho mỗi nhóm, nên số nhóm là 12/2=6.

Phép chia 2 có lý do: **mọi** nhóm bị đếm đúng hai lần. Không được thấy đáp án có vẻ lớn rồi chia tùy ý.

Nếu hai vai trò phân biệt, (A,B) và (B,A) là hai phân công khác nhau; khi ấy không chia.

Các bài có phần tử trùng nhau hoặc các lớp đối tượng có số cách biểu diễn khác nhau cần xem lại số lần đếm. Không phải mọi bài “không quan tâm thứ tự” đều sửa được bằng cùng một phép chia máy móc.

## 4. Cây lựa chọn kết hợp cộng và nhân

Một cây lựa chọn có:

~~~text
gốc: chưa chọn gì
cạnh: một lựa chọn
nút trong: tiền tố đã chọn
lá: một đối tượng hoàn chỉnh
~~~

Số lá dưới một nút bằng tổng số lá dưới các con của nó. Nếu các nhánh có cùng số lá, tổng ấy có thể viết thành phép nhân.

Ví dụ loại mẫu ở mục 3.4:

~~~text
gốc
├─ loại A
│  ├─ mẫu A1 -> 3 hậu tố
│  └─ mẫu A2 -> 3 hậu tố
└─ loại B
   ├─ mẫu B1 -> 2 hậu tố
   ├─ mẫu B2 -> 2 hậu tố
   └─ mẫu B3 -> 2 hậu tố

số lá = (3+3)+(2+2+2) = 2×3+3×2 = 12
~~~

Cây không nhất thiết phải được dựng trong bộ nhớ. Nó là công cụ suy luận để xác định đang cộng các nhánh hay nhân các lựa chọn liên tiếp.

### 4.1. Dùng cây để phát hiện sai đối tượng

Mỗi lá phải khớp một đối tượng cần đếm. Nếu hai lá cho cùng đối tượng, quy trình đang đếm trùng. Nếu một đối tượng không có lá, quy trình bỏ sót.

Ví dụ chọn hai người cho một nhóm không thứ tự có hai lá (A,B) và (B,A) cùng khớp nhóm {A,B}. Cây không sai về số đường chọn, nhưng số đường chọn không bằng số nhóm.

Nếu đếm đường đi trong đồ thị, các đường khác nhau tới cùng một đỉnh có thể là các đối tượng khác nhau. Nếu đếm số đỉnh đến được, không được cộng số đường rồi dùng làm số đỉnh.

### 4.2. Đây cũng là nền tảng của quy hoạch động đếm

Trong một bài đếm tiền tố, nhiều cách chọn có thể đi tới cùng trạng thái. Ta lưu số cách đến trạng thái đó và cộng các đóng góp từ những nhánh cuối rời nhau.

Nếu mỗi cách ở trạng thái có c lựa chọn tiếp theo cùng loại, đóng góp có thể nhân c. Nếu số lựa chọn khác nhau, phải giữ thêm thông tin hoặc tách trạng thái để phép chuyển đúng.

Quy hoạch động không miễn kiểm tra đếm trùng: mỗi đối tượng cuối vẫn cần được tạo đúng một lần trong các nhánh mà ta cộng.

## 5. Đếm theo phần bù

Với A là tập con của U, phần bù của A trong U là:

~~~text
B = U \ A
~~~

A và B rời nhau, đồng thời hợp lại bằng U. Do quy tắc cộng:

~~~text
|U|=|A|+|B|
=> |A|=|U|-|B|
~~~

Cách này có lợi khi B được mô tả đơn giản hơn A. Phép trừ phần bù dựa trên cùng một tập vũ trụ; xem [LibreTexts — Addition and subtraction rules](https://math.libretexts.org/Bookshelves/Combinatorics_and_Discrete_Mathematics/Elementary_Foundations:_An_Introduction_to_Topics_in_Discrete_Mathematics_(Sylvestre)/20:_Counting/20.02:_Addition_and_subtraction_rules).

### 5.1. “Ít nhất một” thường có phần bù đơn giản

Đếm chuỗi dài 4 trên {a,b,0,1} có ít nhất một chữ số. Lặp ký tự được phép.

~~~text
U: toàn bộ chuỗi, có 4^4=256
B: không có chữ số, chỉ dùng a,b, có 2^4=16
A: 256-16=240
~~~

Đếm trực tiếp theo số chữ số 1,2,3,4 cũng được, nhưng cần chọn các vị trí tương ứng. Phần bù chỉ có một điều kiện “mọi vị trí đều là chữ cái”.

“Ít nhất một chữ số” bao gồm cả chuỗi toàn chữ số. Nếu đề yêu cầu có cả chữ và số, đó là một tập khác.

### 5.2. Số có chữ số 0 khác mã chứa ký tự 0

Đếm số nguyên có đúng ba chữ số, có ít nhất một chữ số 0:

~~~text
toàn bộ số ba chữ số: 9×10×10=900
không có chữ số 0: 9×9×9=729
đáp án: 900-729=171
~~~

Nếu là mã dài 3 gồm chữ số, cho phép 0 đầu:

~~~text
toàn bộ mã: 10^3=1000
không có 0: 9^3=729
đáp án: 271
~~~

Cùng cụm “có 0” nhưng tập vũ trụ khác, đáp án khác 100. Đây là lý do phải định nghĩa đối tượng trước khi dùng công thức.

### 5.3. Viết đúng phủ định của điều kiện

| Điều kiện cần đếm | Điều kiện phần bù |
|---|---|
| Có ít nhất một vị trí đặc biệt | Không có vị trí đặc biệt |
| Mọi phần tử đều đạt P | Có ít nhất một phần tử không đạt P |
| Số lượng vị trí đặc biệt <=k | Số lượng vị trí đặc biệt >=k+1 |
| Có cả P và Q | Thiếu P hoặc thiếu Q |
| Không có hai số 1 liên tiếp | Có ít nhất một cặp 11 liên tiếp |

Phủ định của “có cả P và Q” không phải “thiếu cả P và Q”. Nếu dùng phần bù sai, phép trừ có thể vẫn cho một số dương trông hợp lý.

Đếm “thiếu P hoặc thiếu Q” cũng cần xem hai nhóm có giao nhau không. Phần bù không tự loại bỏ vấn đề giao của nhiều tập.

### 5.4. Phần bù vẫn cần được đếm đúng

Nếu yêu cầu chuỗi có cả chữ và số, các chuỗi sai là toàn chữ hoặc toàn số. Với độ dài 4 trên {a,b,0,1}, hai loại sai này rời nhau:

~~~text
4^4-2^4-2^4=224
~~~

Nhưng nếu yêu cầu “có ít nhất một a và ít nhất một 0”, hai nhóm sai “không có a” và “không có 0” giao nhau ở các chuỗi chỉ dùng b,1. Trừ thẳng cả hai số lượng sẽ trừ các chuỗi ấy hai lần.

Có thể chia nhóm sai thành các trường hợp rời nhau hoặc dùng một phương pháp xử lý giao phù hợp. Điều phải kiểm tra vẫn là mỗi đối tượng sai bị loại đúng một lần.


## 6. Đếm trực tiếp hay dùng phần bù?

Hai cách không đối lập về tính đúng. Cách tốt hơn là cách có mô hình dễ chứng minh và tính được trong giới hạn.

### 6.1. Cùng một bài, hai cách đúng

Đếm chuỗi nhị phân dài n có ít nhất một bit 1.

**Phần bù:** toàn bộ có 2^n chuỗi; chỉ một chuỗi không có 1, là chuỗi toàn 0:

~~~text
đáp án = 2^n-1
~~~

**Chia theo vị trí bit 1 đầu tiên:** nếu bit 1 đầu tiên ở vị trí j, các vị trí trước buộc là 0, vị trí j buộc là 1, phía sau chọn tùy ý:

~~~text
số cách trong nhóm j = 2^(n-j)
đáp án = Σ từ j=1 tới n của 2^(n-j)
~~~

Các nhóm theo vị trí đầu tiên rời nhau. Tổng bằng 2^n−1.

Với n=3:

~~~text
1 đầu ở vị trí 1: 100,101,110,111 -> 4
1 đầu ở vị trí 2: 010,011         -> 2
1 đầu ở vị trí 3: 001             -> 1
tổng 7
~~~

Với n=0, không có nhóm vị trí nào; tổng rỗng bằng 0. Công thức phần bù cũng cho 2^0−1=0.

### 6.2. Một cách trực tiếp sai do đánh dấu tùy ý

Nếu “chọn một vị trí đặt 1, rồi điền các vị trí còn lại tùy ý”, ta được:

~~~text
n×2^(n-1)
~~~

Với n=3, biểu thức cho 12, không phải 7.

Lý do: chuỗi có k bit 1 được tạo k lần, tùy vị trí 1 được đánh dấu lúc đầu. Chuỗi 001 bị đếm một lần, 011 bị đếm hai lần, 111 bị đếm ba lần.

Không thể chia cho một hằng số để sửa mọi đối tượng, vì số lần đếm không đồng đều. Chọn vị trí **đầu tiên** tạo quy tắc duy nhất và sửa được vấn đề.

### 6.3. Phần bù không phải lúc nào cũng dễ hơn

Nếu điều kiện cần đếm đã chia thành ít trường hợp rời nhau còn phần bù phức tạp, đếm trực tiếp có thể gọn hơn.

Ví dụ mã dài 3 trên {a,b,0,1} có đúng một chữ số:

~~~text
chọn vị trí chữ số: 3 cách
chọn chữ số: 2 cách
hai vị trí còn lại là chữ: 2×2 cách

đáp án = 3×2×2^2 = 24
~~~

Ba nhóm theo vị trí chữ số duy nhất rời nhau. Phần bù “không phải đúng một chữ số” gồm 0,2,3 chữ số, không giúp đơn giản.

Không chọn phương pháp chỉ vì thấy từ “ít nhất” hoặc “đúng”. Hãy viết cả điều kiện và phủ định, rồi xem phía nào dễ đếm hơn.

## 7. Bài mẫu: chuỗi nhị phân chứa 11 liên tiếp

### 7.1. Đề bài

Cho n và m:

~~~text
0<=n<=1 000 000
1<=m<=1 000 000 007
~~~

Đếm số chuỗi nhị phân độ dài n có ít nhất một cặp 11 ở hai vị trí kề nhau. In đáp án modulo m.

Đây là chuỗi, nên số 0 đầu được phép. Một chuỗi chỉ được tính một lần dù có nhiều cặp 11. Chuỗi rỗng không chứa 11.

Ví dụ n=3, các chuỗi thỏa là:

~~~text
011,110,111
~~~

Đáp án chính xác là 3.

### 7.2. Vì sao cộng theo vị trí cặp 11 sai?

Với mỗi vị trí bắt đầu i, cố định s[i]=s[i+1]=1 rồi chọn các vị trí còn lại tùy ý. Nếu n>=2, một nhóm có 2^(n−2) chuỗi.

Nhưng cộng:

~~~text
(n-1)×2^(n-2)
~~~

đếm một chuỗi nhiều lần khi nó chứa nhiều cặp 11.

Với n=3:

~~~text
cặp ở vị trí 1: 110,111
cặp ở vị trí 2: 011,111
~~~

Cộng được 4, vì 111 xuất hiện hai lần. Bài yêu cầu số chuỗi, không yêu cầu số cặp “chuỗi và một lần xuất hiện được đánh dấu”.

### 7.3. Đổi sang phần bù

Gọi:

~~~text
total[n] = số chuỗi nhị phân dài n
avoid[n] = số chuỗi nhị phân dài n không có 11
answer[n] = số chuỗi có ít nhất một 11
~~~

Ta có:

~~~text
total[n] = 2^n
answer[n] = total[n]-avoid[n]
~~~

Đếm toàn bộ dùng quy tắc nhân: mỗi vị trí có 2 lựa chọn. Còn tập tránh 11 có ràng buộc kề nhau, nên số lựa chọn cho bit tiếp theo phụ thuộc bit cuối.

Không thể nhân cố định 2 ở mọi vị trí của tập tránh 11. Cần nhớ thông tin đủ để biết bit nào được nối.

### 7.4. Hai trạng thái cho phần bù

Sau i vị trí, đặt:

~~~text
end0[i]: số chuỗi tránh 11 kết thúc bằng 0
end1[i]: số chuỗi tránh 11 kết thúc bằng 1
~~~

Với i>=1, hai tập này rời nhau, phủ hết các chuỗi tránh 11:

~~~text
avoid[i]=end0[i]+end1[i]
~~~

Để dùng cùng một vòng lặp từ i=0, quy ước end0[0]=1 đại diện chuỗi rỗng; end1[0]=0. Ở i=0, nhãn end0 là trạng thái khởi đầu, không phải khẳng định chuỗi rỗng có ký tự cuối 0.

Phép chuyển:

~~~text
end0[i+1] = end0[i]+end1[i]
end1[i+1] = end0[i]
~~~

Giải thích:

- Nối 0 vào chuỗi tránh 11 bất kỳ đều hợp lệ. Hai nhóm tiền tố kết thúc 0 và 1 rời nhau, nên cộng.
- Chỉ được nối 1 sau tiền tố kết thúc 0, hoặc sau chuỗi rỗng ở bước đầu. Mỗi tiền tố ấy có đúng một lựa chọn nối là 1.
- Không nối 1 sau trạng thái end1, vì sẽ tạo 11.

Để tính bước mới, giữ hai biến next0,next1 trước khi ghi đè hai biến cũ.

### 7.5. Bảng tính tay

| n | Tổng chuỗi 2^n | Tránh 11 | Có ít nhất một 11 |
|---:|---:|---:|---:|
| 0 | 1 | 1 | 0 |
| 1 | 2 | 2 | 0 |
| 2 | 4 | 3 | 1 |
| 3 | 8 | 5 | 3 |
| 4 | 16 | 8 | 8 |
| 5 | 32 | 13 | 19 |
| 6 | 64 | 21 | 43 |

Với n=2, ba chuỗi tránh 11 là 00,01,10. Chuỗi còn lại là 11.

Có thể nhận ra avoid tạo một truy hồi dạng Fibonacci, nhưng không cần nhớ tên dãy để giải bài. Cách chuyển từ việc nối bit chính là chứng minh cho truy hồi.

### 7.6. Chứng minh không thiếu và không trùng

Giả sử hai trạng thái ở độ dài i đếm đúng.

Mỗi chuỗi tránh 11 độ dài i+1 kết thúc bằng 0 có đúng một tiền tố độ dài i, cũng tránh 11. Tiền tố đó thuộc đúng một trạng thái cũ; vì thế phép cộng tạo đúng một lần chuỗi này.

Mỗi chuỗi tránh 11 độ dài i+1 kết thúc bằng 1 phải có tiền tố kết thúc bằng 0, trừ trường hợp chuỗi chỉ có một bit. Quy ước chuỗi rỗng trong end0[0] xử lý trường hợp đầu. Bỏ bit cuối và nối lại 1 là hai thao tác ngược nhau, nên không thiếu hoặc trùng.

Hai trạng thái mới khác bit cuối nên rời nhau. Từ giá trị đầu đúng, suy ra mọi bước đếm đúng avoid. Lấy tổng chuỗi trừ avoid loại đúng các chuỗi không có 11 và giữ đúng các chuỗi cần tìm.

## 8. C++17: cộng, nhân và phần bù trong một chương trình

### 8.1. Mã nguồn

Input có một dòng gồm n,m theo miền ở mục 7.1.

~~~cpp
#include <cstdint>
#include <iostream>
using namespace std;

using i64 = int64_t;

i64 countContaining11(int n, i64 mod) {
    i64 total = 1 % mod;
    i64 end0 = 1 % mod;  // Chuoi rong o buoc 0.
    i64 end1 = 0;

    for (int i = 0; i < n; ++i) {
        i64 next0 = (end0 + end1) % mod;
        i64 next1 = end0;

        end0 = next0;
        end1 = next1;
        total = total * 2 % mod;
    }

    i64 avoid = (end0 + end1) % mod;
    return (total - avoid + mod) % mod;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    i64 mod;
    if (!(cin >> n >> mod)) {
        return 0;
    }

    cout << countContaining11(n, mod) << '\n';
}
~~~

Input:

~~~text
3 1000000007
~~~

Output kỳ vọng:

~~~text
3
~~~

Một input khác:

~~~text
4 5
~~~

Output kỳ vọng:

~~~text
3
~~~

Vì có đúng 8 chuỗi dài 4 chứa 11, và 8 mod5=3.

Với n=0 hoặc n=1, output bằng 0 với mọi modulus hợp lệ. Với m=1, mọi phần dư bằng 0, kể cả các giá trị khởi tạo 1%m.

### 8.2. Chuẩn hóa phép trừ modulo

Từ đẳng thức nguyên:

~~~text
answer=total-avoid
~~~

suy ra:

~~~text
answer mod m = ((total mod m)-(avoid mod m)) mod m
~~~

Nhưng phần dư của total có thể nhỏ hơn phần dư của avoid. Ví dụ n=4,m=5:

~~~text
total mod5=16 mod5=1
avoid mod5=8 mod5=3
1-3=-2
~~~

Phần dư không âm cần là 3. Code dùng:

~~~text
(total-avoid+mod)%mod
~~~

vì total và avoid đã nằm trong [0,mod−1], nên chỉ cần cộng mod một lần.

Không dùng quy tắc “cộng mod một lần” cho một hiệu nhiều hạng có thể nhỏ hơn −mod mà không xét chặn. Nếu trừ liên tiếp nhiều phần, có thể chuẩn hóa sau từng bước hoặc dùng một biểu thức đã được chứng minh đủ rộng.

### 8.3. Vì sao kiểu int64_t đủ cho code này?

Mỗi biến phần dư <mod<=1 000 000 007. Các biểu thức:

~~~text
end0+end1 < 2mod
total×2 < 2mod
total-avoid+mod nằm trong [1,2mod-1]
~~~

đều nhỏ hơn rất nhiều giới hạn int64_t. Nếu mod=1, các biến bằng 0 và biểu thức chuẩn hóa vẫn hợp lệ.

Không có phép nhân hai số gần mod trong mã này. Nếu mở rộng sang công thức nhân hai phần dư, phải kiểm tra tích riêng.

mod=0 bị loại trong tiền điều kiện vì %0 không hợp lệ. Không cần modulus nguyên tố: bài chỉ dùng cộng, nhân và trừ, không dùng nghịch đảo modulo.

### 8.4. Độ phức tạp

Mỗi vị trí thực hiện số thao tác cố định:

~~~text
thời gian O(n)
bộ nhớ phụ O(1)
~~~

Không sinh 2^n chuỗi và không lưu bảng n phần tử chỉ để lấy trạng thái cuối.

Nếu có nhiều truy vấn n với cùng m, có thể tiền xử lý đáp án tới n lớn nhất và trả lời từng truy vấn. Nếu các m khác nhau, không lấy bảng phần dư của một m để dùng cho m khác.

Nếu n lên tới 10^18, vòng lặp O(n) không phù hợp; cần một cách tính truy hồi nhanh hơn. Đó là thay đổi thuật toán theo ràng buộc, không chỉ thay kiểu của biến n.

Bài trình bày mã và các output kỳ vọng để người học tự thực hành; không tuyên bố đã biên dịch, thực thi hoặc đo hiệu năng.

## 9. Số cách có thể vượt kiểu rất sớm

### 9.1. Input nhỏ không có nghĩa đáp án nhỏ

Số chuỗi nhị phân dài n là 2^n. Chỉ tăng n thêm 1 đã nhân đôi số lượng.

~~~text
2^31 vượt miền dương int32_t
2^63 vượt miền dương int64_t
2^64 vượt uint64_t
~~~

Với n rất lớn, dùng modulo nếu đề yêu cầu; nếu đề yêu cầu số nguyên đầy đủ, cần kiểu số nguyên nhiều chữ số hoặc một giới hạn khác cho phép tính chính xác.

Không thay đếm nguyên bằng số thực rồi ép về nguyên. Khi giá trị lớn, số thực không giữ mọi đơn vị nguyên.

### 9.2. Kết quả cuối vừa kiểu vẫn chưa đủ

Trong phép đếm phần bù, total có thể lớn hơn đáp án. Với n=64, total=2^64 không vừa uint64_t, dù số chuỗi có 11 nhỏ hơn total vì có các chuỗi tránh 11.

Vì vậy cần xét cả số hạng trung gian, không chỉ dự đoán đáp án cuối. Nếu tính chính xác, phải đủ rộng cho total và avoid hoặc thiết kế một cách tính khác có chặn rõ.

Khi đề yêu cầu modulo, tính các đại lượng modulo ngay trong vòng lặp như mã mẫu, tránh dựng total nguyên quá lớn.

### 9.3. Lỗi của biểu thức dịch bit

~~~cpp
1 << n
~~~

thường dùng kiểu int của hằng 1, không phải số nguyên có độ dài tùy ý. Dịch quá số bit của kiểu là không hợp lệ; ngay cả 1ULL<<n cũng không tạo được 2^64 khi n=64.

Dùng lũy thừa nhị phân modulo cho số mũ lớn, hoặc nhân modulo từng bước nếu đã có vòng lặp O(n) cần chạy cho phần khác.

Với chuỗi chỉ cần tổng 2^n, lũy thừa nhị phân cho O(log n) phép nhân. Với ví dụ tránh 11, vòng lặp còn tính trạng thái phần bù nên việc cập nhật total song song là phù hợp.

### 9.4. Phép chia sau khi đếm cần điều kiện riêng

Nếu một mô hình đếm mỗi đối tượng đúng c lần, có thể chia số lượng nguyên cho c. Nhưng nếu đang giữ phần dư modulo m, không được mặc định chia phần dư cho c vẫn đúng.

Ví dụ có 6 nhóm hai người trong 4 người, vì số cặp có thứ tự là 12 rồi chia 2. Modulo 4, 12 có phần dư 0; lấy 0/2=0 không bằng 6 mod4=2.

Để tính modulo sau một phép chia, cần một cách xử lý hợp lệ: có thể chia một thừa số trong số nguyên trước khi nhân khi công thức cho phép, hoặc dùng nghịch đảo chỉ khi tồn tại. Không bổ sung phép chia vào một công thức modulo mà chưa chứng minh.


## 10. Các mẫu áp dụng khác

### 10.1. Cặp có thứ tự với hai thành phần khác nhau

Có n đối tượng phân biệt. Đếm cặp (x,y), x và y khác nhau.

**Trực tiếp:**

~~~text
chọn x: n cách
chọn y khác x: n-1 cách
tổng n(n-1)
~~~

**Phần bù:**

~~~text
mọi cặp: n^2
cặp x=y: n
đáp án n^2-n
~~~

Hai cách đếm cùng một tập và cho cùng biểu thức. Các cặp (x,y) và (y,x) là khác nhau nếu x≠y.

Nếu đề hỏi cặp không thứ tự, mỗi cặp hợp lệ có đúng hai thứ tự, nên số lượng là n(n−1)/2. Nếu n=0 hoặc n=1, không có cặp với hai thành phần khác nhau, đáp án bằng 0.

### 10.2. Cặp vị trí có giá trị khác nhau

Cho dãy:

~~~text
[1,1,2,3]
~~~

Đếm các cặp vị trí có thứ tự (i,j), cho phép xét mọi i,j, với a[i]≠a[j].

Có n^2=16 cặp vị trí. Các cặp có giá trị bằng nhau được nhóm theo giá trị v. Nếu v xuất hiện f_v lần thì có f_v^2 cặp vị trí cùng mang v.

Các nhóm theo giá trị rời nhau:

~~~text
cặp bằng giá trị = 2^2+1^2+1^2=6
cặp khác giá trị = 16-6=10
~~~

Đối tượng là cặp **vị trí**, nên hai phần tử cùng giá trị 1 ở hai chỉ số vẫn được phân biệt. Nếu chỉ đếm cặp giá trị khác nhau lấy từ tập {1,2,3}, sẽ là một bài khác.

Các cặp i=j đã nằm trong phần có giá trị bằng nhau và bị loại. Không trừ riêng n lần nữa.

Nếu cần i<j, mỗi cặp khác giá trị có đúng hai thứ tự và không có đường chéo, nên kết quả là 10/2=5. Nếu cần i<j nhưng điều kiện không đối xứng, chẳng hạn a[i]<a[j], không thể tự chia đôi số cặp bất kỳ mà chưa xem quan hệ giữa hai thứ tự.

### 10.3. Chọn bước xây trước để số nhánh rõ hơn

Đếm số nguyên ba chữ số, các chữ số khác nhau, chữ số cuối chẵn.

Các chữ số chẵn gồm 0,2,4,6,8; nhưng 0 đặc biệt ở vị trí đầu. Chia theo chữ số cuối:

~~~text
cuối là 0:
    hàng trăm: 9 cách
    hàng chục: 8 cách
    số lượng = 1×9×8 = 72

cuối thuộc {2,4,6,8}:
    chữ số cuối: 4 cách
    hàng trăm: 8 cách, không 0 và khác chữ số cuối
    hàng chục: 8 cách, loại hai chữ số đã dùng
    số lượng = 4×8×8 = 256

tổng = 72+256 = 328
~~~

Hai nhóm rời nhau theo việc chữ số cuối có bằng 0 hay không. Trong từng nhóm, số lựa chọn cho các vị trí đã rõ.

Nếu chọn hàng trăm trước, vẫn giải được nhưng cần xét khi chữ số hàng trăm chẵn hoặc lẻ. Thứ tự xây đối tượng là lựa chọn của người giải; nên chọn thứ tự giúp ít chia nhánh hơn.

### 10.4. Mẫu đầu vào và đối tượng cuối có thể có nhiều cách sinh

Giả sử được chọn một trong hai mẫu chữ “AB” hoặc “A”, rồi chọn một hậu tố. Nếu hai quy trình khác nhau có thể cùng tạo chuỗi “ABC”, tổng số quy trình không tự bằng số chuỗi khác nhau.

Cần giữ rõ đối tượng có bao gồm ID mẫu hay chỉ là chuỗi cuối:

~~~text
đối tượng = (ID mẫu, hậu tố): hai ID khác nhau có thể tạo hai đối tượng
đối tượng = chuỗi ký tự cuối: cần gộp các cách sinh trùng
~~~

Trong các bài ghép chuỗi, phân tách số hoặc sinh cấu hình, đây là lỗi thường gặp: đếm số cách mô tả thay vì số đối tượng đề yêu cầu.

Một cách sửa là quy định một biểu diễn chuẩn duy nhất cho mỗi đối tượng, nếu có thể. Nếu bài thực sự hỏi số cách tạo, giữ các biểu diễn khác nhau lại là đúng. Quyết định đến từ định nghĩa của đề.

## 11. Tự kiểm tra bằng dữ liệu nhỏ

### 11.1. Bộ ca cho bài chứa 11

| n | m | Đáp án kỳ vọng | Mục đích |
|---:|---:|---:|---|
| 0 | 7 | 0 | Chuỗi rỗng |
| 1 | 7 | 0 | Chưa đủ hai vị trí |
| 2 | 7 | 1 | Chỉ chuỗi 11 |
| 3 | 1000000007 | 3 | 111 không bị đếm hai lần |
| 4 | 1000000007 | 8 | Nhiều kiểu vị trí cặp |
| 5 | 1000000007 | 19 | Kiểm tra truy hồi |
| 6 | 1000000007 | 43 | Kiểm tra bước lặp |
| 4 | 5 | 3 | Phép trừ phần dư âm |
| 5 | 2 | 1 | Modulus nhỏ |
| 6 | 1 | 0 | Mọi phần dư bằng 0 |

Ca n=3 rất hữu ích: công thức sai cộng theo vị trí cho 4 thay vì 3. Ca n=4,m=5 phát hiện thiếu chuẩn hóa phép trừ. Ca n=0 phát hiện giá trị đầu sai.

Không chỉ thử n lớn và so output với một con số không có cách đối chiếu. Dữ liệu nhỏ có thể kiểm bằng danh sách đầy đủ.

### 11.2. Vét cạn độc lập cho n nhỏ

Với n<=15, có thể duyệt mọi chuỗi nhị phân bằng mask. Mỗi bit ở một vị trí là một ký tự. Một chuỗi thỏa khi tồn tại i sao cho cả bit i và i+1 đều bằng 1.

~~~text
count=0
for mask từ 0 tới 2^n-1:
    found=false
    for i từ 0 tới n-2:
        nếu bit i và i+1 đều là 1:
            found=true
    nếu found:
        count+=1
~~~

Biến found chỉ làm count tăng một lần cho mỗi chuỗi. Không tăng count ngay mỗi lần thấy một cặp 11, vì như vậy đang đếm số lần xuất hiện thay vì số chuỗi.

Với n=0, có một mask đại diện chuỗi rỗng, không có cặp cần xét, count vẫn bằng 0.

Giới hạn nhỏ làm 1ULL<<n hợp lệ trong bộ vét cạn này. Không bê phép dịch bit sang input n<=10^6 của chương trình chính.

Đối chiếu:

~~~text
count nguyên từ vét cạn %m
phải bằng countContaining11(n,m)
~~~

Thử nhiều m, gồm 1,2,5 và một modulus lớn. Bộ vét cạn xét trực tiếp điều kiện chứa 11, trong khi lời giải chính đếm phần bù; hai cách khác nhau giúp phát hiện lỗi mô hình.

### 11.3. Những bất biến nên kiểm khi phát triển

Trên miền n nhỏ còn tính chính xác được:

~~~text
total[n] = avoid[n]+answer[n]
0<=avoid[n]<=2^n
0<=answer[n]<=2^n
avoid[n] = end0[n]+end1[n]
answer[0]=answer[1]=0
~~~

Với n>=2:

~~~text
avoid[n]=avoid[n-1]+avoid[n-2]
~~~

Đó là một cách đối chiếu thêm với trạng thái hai biến, nhưng vẫn bắt nguồn từ cùng cấu trúc nên không thay thế bộ vét cạn độc lập.

Khi chỉ giữ phần dư, không kiểm so sánh thứ tự giữa các phần dư rồi suy ra thứ tự giữa số lượng thật. total%m có thể nhỏ hơn avoid%m dù total>=avoid trong số nguyên.

### 11.4. Đọc phản hồi của hệ thống chấm

Nếu Wrong Answer chỉ xuất hiện ở các ca nhỏ, kiểm tra chuỗi rỗng, n=1 và việc đếm trùng chuỗi có nhiều lần xuất hiện mẫu.

Nếu kết quả có thể âm hoặc khác khi modulus nhỏ, kiểm tra chuẩn hóa phép trừ. Nếu sai ở n lớn nhưng đúng ở ca nhỏ, kiểm tra tràn số và việc lấy modulo sau từng phép tính cần thiết.

Nếu Time Limit Exceeded do sinh mọi chuỗi, số đối tượng là 2^n; tối ưu vòng lặp sinh không biến thuật toán đó thành phù hợp với n=10^6. Cần dùng công thức và số trạng thái nhỏ như mô hình đã chứng minh.

Không dùng một kết quả Accepted cho bộ dữ liệu cụ thể làm lý do bỏ qua định nghĩa đối tượng hoặc chặn số học khi tái sử dụng mã cho đề khác.

## 12. Lỗi thường gặp

| Lỗi | Điều bị đếm sai | Cách sửa |
|---|---|---|
| Thấy “hoặc” là cộng ngay | Phần giao bị tính nhiều lần | Chứng minh rời nhau hoặc sửa phân hoạch |
| Thấy “và” là nhân ngay | Không chắc đó là hai bước xây đối tượng | Viết rõ mỗi bước và số nhánh |
| Đòi mọi lựa chọn phải không phụ thuộc nhau | Bỏ lỡ quy tắc nhân khi chỉ số nhánh cố định | Phân biệt tập lựa chọn và số lượng lựa chọn |
| Dùng một hệ số cho nhánh có số lựa chọn thay đổi | Nhân quá nhiều hoặc quá ít | Chia nhóm tiền tố trước |
| Chọn một vị trí đặc biệt bất kỳ | Đối tượng có nhiều vị trí bị tính nhiều lần | Dùng vị trí đầu/cuối duy nhất hoặc phần bù |
| Đếm thứ tự rồi quên đối tượng không có thứ tự | Các nhóm bị đếm trùng | Chứng minh số biểu diễn mỗi đối tượng |
| Chia một hằng số dù số lần đếm không đều | Không sửa được mọi trường hợp | Đổi cách sinh để có biểu diễn duy nhất |
| Dùng sai phủ định | Trừ sai tập đối tượng | Viết điều kiện phần bù bằng logic |
| Trừ phần bù của tập vũ trụ khác | Kết quả không có ý nghĩa | Giữ cùng độ dài, bảng chữ cái và quy ước |
| Xem chuỗi rỗng là 0 cách | Sai giá trị khởi tạo | Phân biệt một đối tượng rỗng và không có đối tượng |
| Dùng số đếm modulo để so độ lớn | Mất thông tin số nguyên | Chỉ dùng đồng dư cho các phép tính hợp lệ |
| Trừ phần dư mà không chuẩn hóa | Output âm hoặc sai | Đưa về [0,m−1] bằng chặn phù hợp |
| Chỉ xét đáp án cuối có vừa kiểu | Trung gian vẫn tràn | Kiểm tra từng tích, tổng và số hạng phần bù |
| Cập nhật trạng thái DP tại chỗ sai thứ tự | Dùng lẫn bước cũ và bước mới | Tạo next trước rồi gán |
| Vét cạn tăng đếm theo số lần xuất hiện | Đếm mẫu xuất hiện, không đếm chuỗi | Dùng điều kiện tồn tại và tăng một lần |

## 13. Liên hệ ngắn với xác suất

Nếu chọn đều một chuỗi trong tất cả 2^n chuỗi nhị phân dài n, xác suất chuỗi có 11 là:

~~~text
số chuỗi có 11 / 2^n
~~~

Với n=3, xác suất bằng 3/8 vì có ba chuỗi 011,110,111 trong tám chuỗi có cùng khả năng được chọn.

Công thức số trường hợp thuận lợi chia tổng số trường hợp cần giả định **các đối tượng trong U đồng khả năng**. Nếu bit 0 và 1 được sinh với xác suất khác nhau, các chuỗi có thể có trọng số khác nhau; không dùng tỷ lệ số lượng đơn thuần mà chưa xét mô hình.

Đáp án đếm modulo cũng không phải xác suất số thực. Không lấy phần dư của số trường hợp rồi chia phần dư của tổng để diễn giải thành một tỷ lệ thông thường. Đề yêu cầu xác suất modulo cần quy ước và điều kiện phép chia riêng.

Quy tắc phần bù vẫn có dạng xác suất tương ứng: xác suất thỏa bằng 1 trừ xác suất không thỏa, với cùng không gian mẫu. Bài này tập trung vào số lượng hữu hạn; điều quan trọng là giữ đúng tập đối tượng trước khi chuyển sang xác suất.

## 14. Bài tập tự luyện

Các bài độc lập. Viết rõ đối tượng, các nhóm hoặc các bước chọn trước khi tính.

### Bài 1 — Cộng theo độ dài

Cho bảng chữ cái {A,B,C,D}, cho phép lặp. Đếm các chuỗi có độ dài 1,2 hoặc 3. Giải thích vì sao các trường hợp được cộng.

### Bài 2 — Số lựa chọn phụ thuộc danh tính

Có 6 ký hiệu. Đếm chuỗi dài 4 sao cho hai ký hiệu kề nhau khác nhau. So sánh với số chuỗi mà cả bốn ký hiệu đều khác nhau.

Trong mỗi bài, nêu số lựa chọn cho từng bước.

### Bài 3 — Mã và số nguyên

Tính:

1. Số mã dài 4 gồm chữ số 0..9 có ít nhất một ký tự 0, cho phép 0 đầu.
2. Số nguyên có đúng bốn chữ số thập phân có ít nhất một chữ số 0.

Nêu rõ tập vũ trụ của hai câu.

### Bài 4 — Đúng một loại ký tự đặc biệt

Cho chuỗi dài 5 trên {a,b,0,1}. Đếm các chuỗi có đúng một chữ số. Chỉ ra một cách phân nhóm rời nhau và các phép nhân bên trong.

### Bài 5 — Phát hiện giao

Đếm các số nguyên trong 1..50 chia hết cho 3 hoặc 5. Không cộng hai số lượng rồi bỏ qua phần giao. Có thể chia thành “chia hết cho 3” và “chia hết cho 5 nhưng không chia hết cho 3”.

### Bài 6 — Cặp vị trí khác giá trị

Cho dãy:

~~~text
[2,2,2,5,5]
~~~

Đếm cặp vị trí có thứ tự (i,j) sao cho a[i]≠a[j]. Sau đó đếm các cặp i<j thỏa điều kiện ấy.

Giải bằng toàn bộ trừ các cặp có giá trị bằng nhau.

### Bài 7 — Một lời giải đếm trùng

Một lời giải đếm chuỗi nhị phân dài 4 có ít nhất một 1 bằng:

~~~text
chọn vị trí đặt 1: 4 cách
điền ba vị trí còn lại: 2^3 cách
kết quả 32
~~~

Chỉ ra số lần chuỗi 0001,0011,1111 bị tính. Sửa bằng phần bù hoặc vị trí 1 đầu tiên.

### Bài 8 — Chuỗi chứa 11

Dùng truy hồi phần bù để tính số chuỗi nhị phân dài 5 có ít nhất một cặp 11. Sau đó lấy modulo 7.

Giải thích vì sao (n−1)×2^(n−2) không phải đáp án.

### Bài 9 — Chọn đúng phủ định

Với chuỗi dài 4 trên {a,b,0,1}, đếm chuỗi có cả chữ cái lẫn chữ số. Liệt kê phần bù thành hai loại và giải thích tại sao chúng rời nhau.

Nếu đổi yêu cầu thành “có ít nhất một a và ít nhất một 0”, hai nhóm sai “không a” và “không 0” còn rời nhau không? Đưa ra một chuỗi thuộc cả hai nhóm sai.

### Bài 10 — Xây bộ đối chiếu

Viết bộ vét cạn cho n=0..15 và so với chương trình đếm chứa 11 cho các m trong {1,2,5,7,1000000007}.

Khi có khác biệt, in n,m, đáp án vét cạn và đáp án chương trình. Bộ kiểm tra phải tăng số chuỗi một lần dù chuỗi có nhiều cặp 11.

Đây là yêu cầu thực hành dành cho người học, không phải báo cáo một bộ kiểm tra đã được chạy.

## 15. Tự đối chiếu

**Bài 1.**

~~~text
4+4^2+4^3=4+16+64=84
~~~

Các chuỗi có độ dài khác nhau không thể là cùng một đối tượng, nên ba nhóm rời nhau và phủ hết độ dài cho phép.

**Bài 2.**

Khác ký hiệu kề trước:

~~~text
6×5×5×5=750
~~~

Mọi ký hiệu khác nhau:

~~~text
6×5×4×3=360
~~~

Trong bài đầu, ký hiệu thứ ba có thể bằng ký hiệu thứ nhất. Các lựa chọn cụ thể phụ thuộc tiền tố, nhưng số lượng cho bước sau vẫn cố định theo điều kiện.

**Bài 3.**

Mã dài 4:

~~~text
10^4-9^4=10000-6561=3439
~~~

Số nguyên có đúng bốn chữ số:

~~~text
9×10^3-9^4=9000-6561=2439
~~~

Trong trường hợp số nguyên, vị trí đầu không được là 0 ngay ở tập vũ trụ.

**Bài 4.**

~~~text
vị trí chữ số duy nhất: 5 cách
chữ số tại đó: 2 cách
bốn vị trí còn lại: 2^4 cách
tổng = 5×2×16=160
~~~

Mỗi chuỗi có đúng một vị trí chữ số nên chỉ thuộc một nhóm vị trí.

**Bài 5.**

~~~text
chia hết cho 3: floor(50/3)=16
chia hết cho 5: floor(50/5)=10
chia hết cho cả hai: floor(50/15)=3
~~~

Nhóm chia hết cho 5 nhưng không cho 3 có 10−3=7 số. Tổng 16+7=23.

**Bài 6.**

~~~text
mọi cặp vị trí có thứ tự: 5^2=25
cặp bằng giá trị: 3^2+2^2=13
cặp khác giá trị: 25-13=12
~~~

Với i<j, mỗi cặp khác giá trị có đúng hai thứ tự và không có đường chéo:

~~~text
12/2=6
~~~

Cũng có thể chọn một vị trí mang 2 và một vị trí mang 5: 3×2=6 cặp không thứ tự.

**Bài 7.**

~~~text
0001 bị đếm 1 lần
0011 bị đếm 2 lần
1111 bị đếm 4 lần
~~~

Số lần đếm không cố định. Phần bù cho đáp án:

~~~text
2^4-1=15
~~~

Chia theo vị trí 1 đầu tiên cũng cho 8+4+2+1=15.

**Bài 8.**

Số chuỗi tránh 11 ở các độ dài 0..5 là:

~~~text
1,2,3,5,8,13
~~~

Đáp án nguyên:

~~~text
2^5-13=19
~~~

Modulo 7 là 5. Công thức cộng theo vị trí 11 đếm chuỗi có nhiều lần xuất hiện nhiều lần; chẳng hạn 11111 có bốn vị trí bắt đầu cặp 11.

**Bài 9.**

Các chuỗi không có cả hai loại là toàn chữ hoặc toàn số. Với độ dài 4>0, không chuỗi nào vừa toàn chữ vừa toàn số:

~~~text
4^4-2^4-2^4=224
~~~

Ở yêu cầu đổi, chuỗi bbbb không có a và cũng không có 0, nên hai nhóm sai giao nhau. Không trừ cả hai số lượng rồi bỏ qua giao.

**Bài 10.**

So đáp án nguyên của vét cạn sau khi lấy %m với kết quả DP. Các ca n=0,1,2,3 kiểm tra giá trị đầu và đếm trùng; các modulus nhỏ kiểm tra chuẩn hóa phép trừ. Khi xét một mask, điều kiện cần là tồn tại cặp 11, vì thế số lần tìm thấy cặp không làm số chuỗi tăng thêm.

## 16. Tài liệu và bài luyện tiếp

- [Discrete Mathematics: An Open Introduction — Additive and Multiplicative Principles](https://discrete.openmathbooks.org/dmoi3/sec_counting-addmult.html) giải thích quy tắc cộng, nhân và cách diễn đạt bằng tập hợp.
- [LibreTexts — Addition and subtraction rules](https://math.libretexts.org/Bookshelves/Combinatorics_and_Discrete_Mathematics/Elementary_Foundations:_An_Introduction_to_Topics_in_Discrete_Mathematics_(Sylvestre)/20:_Counting/20.02:_Addition_and_subtraction_rules) trình bày liên hệ giữa phân hoạch tập hợp và đếm qua phần bù.
- [CSES — Bit Strings](https://cses.fi/problemset/task/1617/) yêu cầu đếm mọi chuỗi bit dài n modulo 10^9+7. Đây là bài luyện quy tắc nhân và tính lũy thừa; đề không có điều kiện chứa 11 như ví dụ trong bài học.

Khi làm một bài đếm, hãy kiểm tra theo thứ tự: đối tượng là gì, mọi đối tượng đã được phủ hết chưa, một đối tượng có bị tạo nhiều lần không, và số học có giữ được các đại lượng cần tính không. Sau đó mới chọn công thức hoặc cài đặt.

Quy tắc cộng xử lý các trường hợp rời nhau; quy tắc nhân xử lý các bước tạo một đối tượng; phần bù đổi việc đếm sang một tập dễ hơn trong cùng vũ trụ. Việc kết hợp ba cách này có thể rút một phép vét cạn theo số đối tượng thành một công thức ngắn hoặc một chương trình chỉ giữ vài trạng thái.
