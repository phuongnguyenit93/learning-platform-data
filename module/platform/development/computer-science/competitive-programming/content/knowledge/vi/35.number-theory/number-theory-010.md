# Kiểm thử số 1, số nguyên tố, lũy thừa nguyên tố và tích lớn

Một thuật toán lý thuyết số có thể đúng trên nhiều số ngẫu nhiên nhưng sai ở một cấu trúc rất cụ thể: coi 1 là nguyên tố, bỏ ước đúng bằng căn bậc hai, thiếu số mũ lặp hoặc làm tràn khi nhân hai số lớn. Những lỗi đó cần bộ ca có chủ đích, không chỉ một danh sách giá trị nhìn có vẻ đa dạng.

Bài học tổ chức kiểm thử theo bốn nhóm: số 1, số nguyên tố, lũy thừa nguyên tố và tích lớn. Mỗi nhóm gắn với kết quả mong đợi, bất biến kiểm tra và loại lỗi có thể phát hiện. Phần cài đặt minh họa là một bộ xác nhận phân tích thừa số: nó kiểm tra các cơ số nguyên tố và chia dần số gốc, thay vì tạo lại một tích có thể vượt kiểu.

Các ca và mã trong bài là tài liệu để người học tự thực hiện quá trình kiểm thử. Không có tuyên bố rằng một chương trình đã được chạy, đo thời gian hoặc nhận Accepted chỉ từ việc trình bày những ca này.

## 1. Viết hợp đồng trước khi chọn ca kiểm thử

Trước một hàm số học, cần xác định chính xác miền đầu vào và đầu ra. Một bộ kiểm thử không thể tự quyết định thay đề bài những quy ước còn thiếu.

Ví dụ một hợp đồng thường dùng là:

- Kiểm tra nguyên tố nhận số nguyên có dấu và chỉ trả true cho số nguyên tố dương lớn hơn 1.
- Phân tích thừa số nhận N>=1, trả các cặp (p,e) với p nguyên tố dương, e>=1, cơ số tăng dần.
- Phân tích của 1 là danh sách rỗng; 0 không nằm trong miền phân tích.
- Gcd luôn không âm, với gcd(0,0)=0 theo quy ước.
- Lcm của một cặp có số 0 bằng 0; nếu kết quả vượt kiểu, API phải có một cách báo riêng hoặc không nhận đầu vào đó.

Không truyền 0 vào một hàm chỉ nhận N>=1 rồi coi việc hàm không trả kết quả là bằng chứng nó sai hợp đồng. Có thể kiểm tra xử lý dữ liệu không hợp lệ ở một lớp API khác, nhưng phải phân biệt với ca hợp lệ của thuật toán chính.

### Kiểu số và giới hạn thời gian là hai phần khác nhau

Một N vừa long long không bảo đảm chia thử tới √N chạy kịp. Ngược lại, một miền rất nhỏ về giá trị vẫn có thể sai nếu dùng một quy tắc toán học không đúng ở 1.

Vì vậy mỗi ca nên ghi rõ đang kiểm tra điều gì:

| Loại kiểm tra | Câu hỏi |
|---|---|
| Kết quả | Tính nguyên tố, cơ số, số mũ hoặc số lượng có đúng không? |
| Miền hợp lệ | Có xử lý đúng các đầu mút mà đề cho phép không? |
| Trung gian số học | Có phép nhân, đổi dấu hoặc cộng nào vượt kiểu trước khi lấy kết quả không? |
| Thời gian | Trường hợp nào buộc thuật toán thực hiện nhiều bước nhất? |
| Bộ nhớ | Miền tiền xử lý và dữ liệu phụ có vừa ngân sách không? |

Một ca có thể phục vụ nhiều mục tiêu, nhưng không nên suy từ việc nó chạy nhanh rằng những ca khác cũng nhanh. Số rất lớn chứa nhiều thừa số 2 có thể dễ hơn nhiều một số nguyên tố nhỏ hơn nó.

## 2. Nhóm số 1: trường hợp không có thừa số nguyên tố

Số 1 không nguyên tố và không hợp số. Nó không có một cơ số nguyên tố trong phân tích; biểu diễn đúng là danh sách rỗng, với tích rỗng bằng 1.

Đây là ca đơn giản nhưng kiểm tra nhiều nhánh mà các số lớn không đi qua:

- Vòng thử ước có thể không chạy.
- Vòng phân tích có thể không lấy thừa số nào.
- Vector kết quả có thể rỗng.
- Không có ước nguyên tố nhỏ nhất hoặc lớn nhất để đọc.

### Các kết quả mong đợi

| Đại lượng của 1 | Kết quả |
|---|---:|
| Có nguyên tố không? | Không |
| Số cơ số nguyên tố phân biệt | 0 |
| Tổng số mũ thừa số nguyên tố | 0 |
| Số ước dương tau(1) | 1 |
| Tổng các ước dương sigma(1) | 1 |
| Phi(1), đếm trong [1,1] | 1 |
| Có chính phương không? | Có |

Số lượng ước bằng 1 không phải số lượng cơ số nguyên tố bằng 1. Một bên đếm ước dương là chính số 1; bên kia không có số nguyên tố nào để đếm.

Nếu hàm trả một giá trị đại diện cho “không tồn tại ước nguyên tố nhỏ nhất”, giá trị đó phải theo hợp đồng đầu ra. Không tự thêm cặp (1,1) để tránh danh sách rỗng: 1 không phải cơ số nguyên tố và sẽ làm sai các phép đếm tiếp theo.

### Các lỗi thường lộ ở 1

Một hàm kiểm tra nguyên tố chỉ chạy vòng từ 2 tới căn rồi trả true sẽ nhận nhầm 1, vì vòng không chạy. Phải có điều kiện N<2 trả false trước khi dùng lập luận về ước của một hợp số.

Một bảng SPF có thể dùng spf[1]=1 làm giá trị nội bộ. Khi kiểm tra nguyên tố, điều kiện spf[x]==x phải đi kèm x>=2. Khi phân tích, vòng phải dừng ở x=1; chia x cho spf[1]=1 không làm x giảm và có thể lặp mãi.

Nếu lấy `factors.back()` để đọc cơ số lớn nhất, ca 1 buộc phải có nhánh rỗng. Nó kiểm tra hợp đồng truy cập dữ liệu, không chỉ một công thức số học.

## 3. Nhóm số nguyên tố: không có ước nhỏ để dừng sớm

Một số nguyên tố p có phân tích đúng một cặp (p,1). Nó chỉ có hai ước dương, nên:

\[
\tau(p)=2,\qquad \sigma(p)=p+1,\qquad\varphi(p)=p-1.
\]

Các công thức cho sigma và phi không thay cho việc xác nhận p nguyên tố; chúng là kết quả mong đợi khi đầu vào đã được xác nhận thuộc nhóm này.

### Bộ số nhỏ giải thích được

Các giá trị 2,3,5,7,11,97 giúp kiểm tra nhiều nhánh:

- 2 kiểm tra ngoại lệ số chẵn nguyên tố.
- 3 kiểm tra số lẻ nhỏ mà vòng thử từ 3 có thể chưa chạy.
- 5 và 7 kiểm tra các trường hợp tiếp theo sau nhánh đầu.
- 11 và 97 kiểm tra vòng thử có ứng viên nhưng không tìm được ước.

Với 97, chỉ cần xác nhận không chia hết cho các nguyên tố 2,3,5,7, là những số nguyên tố không vượt √97. Không phải giả định rằng một số lẻ có vẻ lớn là nguyên tố.

### Kiểm tra cả phần còn lại nguyên tố

Trong phân tích bằng chia thử, nếu sau khi hết vòng còn remaining>1, phải lưu nó. Một đầu vào nguyên tố làm phần còn lại bằng chính số gốc, nên phát hiện ngay lỗi quên nhánh cuối.

Với SPF, một nguyên tố lớn hơn √U vẫn phải có spf[p]=p. Ca này phát hiện việc chỉ sàng tới căn rồi để các ô nguyên tố lớn còn bằng 0 mà không có bước hoàn thiện.

Nếu chỉ thử các số hợp có ước 2 hoặc 3, cả hai lỗi này có thể không xuất hiện.

### Vai trò trong kiểm tra thời gian

Chia thử một p nguyên tố phải thử mọi ứng viên cần thiết tới gần √p. Phần remaining không giảm, nên các tối ưu dừng khi phần còn lại nhỏ không giúp được.

Khi có nhiều truy vấn nguyên tố gần cận U, phải xét chi phí tổng gần Q√U của cách chia thử độc lập. Một kết quả đúng trên một nguyên tố không có nghĩa cùng thuật toán đủ nhanh trên hàng trăm nghìn số như vậy.

Nếu một phương pháp kiểm tra nguyên tố dùng thuật toán khác, cấu trúc ca xấu có thể khác. Ghi rõ đang đo phần nào thay vì dùng nhãn “nguyên tố lớn” như một kết luận hiệu năng chung cho mọi phương pháp.

## 4. Nhóm lũy thừa nguyên tố: số mũ và cận căn

Lấy N=p^e với p nguyên tố và e>=1. Phân tích chuẩn là đúng một cặp (p,e). Nếu e>=2 thì N là hợp số dù chỉ có một cơ số phân biệt.

Các đại lượng mong đợi:

\[
\tau(p^e)=e+1,
\]

\[
\sigma(p^e)=1+p+p^2+\cdots+p^e,
\]

\[
\varphi(p^e)=p^e-p^{e-1}.
\]

N là chính phương khi và chỉ khi e chẵn. Tổng số mũ bằng e, nhưng số cơ số phân biệt vẫn bằng 1.

### Bình phương nguyên tố kiểm tra dấu bằng

Các số 4,9,25,49,121 lần lượt là bình phương của 2,3,5,7,11. Ước nguyên tố nhỏ nhất nằm đúng tại căn bậc hai.

Nếu vòng thử dùng d*d<N thay vì d*d<=N, nó có thể bỏ ước ở cận và nhận nhầm số đó là nguyên tố. Khi dùng cách tránh tràn d<=N/d, dấu bằng cũng phải giữ.

Ca 49 còn kiểm tra nhánh thêm remaining cuối: nếu bỏ ước 7, hàm có thể trả (49,1). Tích vẫn bằng 49, nhưng cơ số không nguyên tố. Vì thế một bộ xác nhận chỉ nhân lại kết quả chưa đủ.

### Số mũ lớn kiểm tra vòng chia lặp

Các giá trị 8=2³,16=2⁴,27=3³,81=3⁴,1024=2¹⁰ buộc lấy nhiều bản sao của cùng một thừa số.

Một vòng phân tích đúng phải lấy hết p rồi mới chuyển sang cơ số khác, hoặc gom đủ các lần p lặp ở kết quả cuối. Chỉ chia một lần và in số mũ 1 sẽ cho kết quả thiếu.

Sau khi chia dần hết một lũy thừa, remaining có thể thành 1. Không thêm cặp (1,1) ở bước cuối; không gọi lại SPF của 1 để tìm một cơ số tiếp theo.

### Không nhận mọi số dạng p^e mà chưa kiểm tra p

Số 36=6² là chính phương nhưng 6 không nguyên tố. Phân tích chuẩn là 2²·3², không phải (6,2).

Bộ ca gồm cả bình phương của nguyên tố và bình phương của hợp số giúp phân biệt hai yêu cầu: kiểm tra chính phương và phân tích thừa số nguyên tố. Chúng liên quan nhưng không thay thế nhau.
## 5. Nhóm tích có nhiều cơ số: phần còn lại và sự phân biệt số mũ

Sau các ca chỉ có một cơ số, cần những số chứa nhiều nguyên tố khác nhau. Chúng kiểm tra việc chuyển từ một nhóm số mũ sang nhóm tiếp theo và giữ đúng thứ tự kết quả.

Ví dụ:

\[
72=2^3\cdot3^2,
\qquad 360=2^3\cdot3^2\cdot5,
\qquad 2310=2\cdot3\cdot5\cdot7\cdot11.
\]

| N | Cơ số phân biệt | Tổng số mũ | Số ước dương |
|---:|---:|---:|---:|
| 72 | 2 | 5 | 12 |
| 360 | 3 | 6 | 24 |
| 2310 | 5 | 5 | 32 |

Số có nhiều cơ số khác nhau giúp phát hiện việc quên đặt lại exponent=0 trước khi đếm một p mới. Nếu số mũ của 3 trong 360 bị cộng tiếp từ số mũ 3 của cơ số 2, kết quả sai dù từng phép chia có thể vẫn hợp lệ.

### Phần còn lại nguyên tố sau một thừa số nhỏ

Lấy N=2*97=194. Sau khi lấy thừa số 2, phần còn lại 97 là nguyên tố. Một bản phân tích quên nhánh remaining>1 sẽ chỉ in (2,1), làm mất một cơ số.

Lấy N=2²*97=388 để kiểm tra đồng thời lấy hết số mũ của 2 và giữ cơ số lớn ở cuối. Đây là một cặp ca có mục đích rõ hơn hai giá trị ngẫu nhiên không biết trước cấu trúc.

### Bình phương của một tích

Số 900=2²*3²*5² có tất cả số mũ chẵn nhưng nhiều cơ số phân biệt. Nó là chính phương, có tau(900)=3³=27 và phi(900)=240.

Ca này phân biệt việc kiểm tra “mọi số mũ đều chẵn” với một quy tắc sai như “chỉ có một cơ số với số mũ chẵn”. Một số chính phương không bắt buộc là lũy thừa của chỉ một nguyên tố.

## 6. Nhóm tích lớn: đúng miền kiểu chưa chắc đủ thời gian

Một tích lớn có thể được tạo từ những thừa số nhỏ dễ biết hoặc hai nguyên tố lớn. Hai dạng này có thể có độ lớn gần nhau nhưng làm chia thử tốn thời gian rất khác.

### Tích lớn nhưng lấy thừa số rất nhanh

Các giá trị sau đều nằm trong miền số nguyên có dấu 64 bit:

| Giá trị | Phân tích đã biết | Điều được kiểm tra |
|---|---|---|
| 2³⁰=1073741824 | (2,30) | Nhiều lần chia và bước gần miền int |
| 2³¹=2147483648 | (2,31) | Giá trị vượt int 32 bit có dấu |
| 3²⁰=3486784401 | (3,20) | Lũy thừa lẻ, vượt int 32 bit |
| 2⁶⁰=1152921504606846976 | (2,60) | Độ lớn 64 bit nhưng chỉ có một cơ số |
| 10¹² | (2,12),(5,12) | Hai cơ số, nhiều bản sao |
| 10¹⁸ | (2,18),(5,18) | Tích lớn vẫn có thừa số nhỏ |

Những ca vượt cận đầu vào của một bài cụ thể không được đưa vào bộ test hợp lệ của bài đó. Chúng là gợi ý cho API hoặc bài toán có nhận miền 64 bit tương ứng.

Một hàm chia thử lấy hết 2 và 5 có thể phân tích 10¹⁸ nhanh, nhưng điều đó không chứng minh nó xử lý nhanh mọi số tới10¹⁸. Phần khó của chia thử là số ứng viên không chia hết trước khi tìm được ước, không chỉ số chữ số của đầu vào.

### Tích hai nguyên tố lớn gần nhau

Nếu N=p*q với p,q nguyên tố lớn và p<=q, chia thử có thể phải tăng d tới p. Khi hai cơ số gần nhau, p gần √N nên đây là kiểu đầu vào khó của chia thử.

Có thể dùng p=1000000007,q=1000000009 làm các cơ số nguyên tố đã được xác nhận độc lập. Khi dựng bộ kiểm tra, tính nguyên tố của từng cơ số có thể được kiểm chứng riêng bằng chia thử chỉ tới khoảng31623, rẻ hơn rất nhiều việc chia thử tích của chúng tới khoảng10^9.

Tích chính xác là:

\[
N=1000000016000000063
 =1000000007\cdot1000000009.
\]

N vừa long long 64 bit nhưng không phải đầu vào phù hợp để mong một vòng chia thử tới căn chạy nhanh. Nó có ích để đánh giá giới hạn phương pháp khi bài nhận các số lớn như vậy.

Bình phương của cơ số đầu là:

\[
1000000014000000049=1000000007^2.
\]

Hai số lớn tương tự về giá trị nhưng kết quả khác dạng: một số có hai cơ số số mũ1, số kia có một cơ số số mũ2. Chúng cùng kiểm tra các thuật toán phân tích ở miền rộng, nếu thuật toán được thiết kế cho miền ấy.

Không đặt một ca ngoài khả năng dự kiến vào một bộ chia thử nhỏ rồi coi sự chậm đó là một lỗi giá trị. Nó chứng minh cần chọn phương pháp theo ràng buộc, không chứng minh đáp án toán học mà hàm sẽ trả là sai.

## 7. Phép nhân trong bộ kiểm tra cũng phải an toàn

Giả sử một chương trình trả các cặp (p,e). Cách xác nhận tự nhiên là tính product*=p lặp e lần rồi so với N. Nhưng đầu ra sai có thể làm product vượt kiểu trước khi bộ kiểm tra phát hiện khác N.

Một bộ kiểm tra gây tràn không còn là nguồn xác nhận đáng tin. Cần tránh trung gian lớn ở cả chương trình giải lẫn chương trình kiểm tra.

### Kiểm tra trước khi nhân

Với product,p dương và cần giữ product<=N, có thể kiểm tra:

```cpp
if (product > N / p) {
    // Tich se vuot N; khong can thuc hien phep nhan.
}
```

Chỉ được chia khi đã biết p>0. Nếu điều kiện không xảy ra, phép nhân mới không vượt N và vừa kiểu khi N vừa kiểu.

Cách này kiểm tra tích ứng viên không vượt N, nhưng vẫn phải xác nhận từng cơ số nguyên tố và số mũ hợp lệ. Product=36 từ các cặp (4,1),(9,1) đúng về tích nhưng sai về phân tích nguyên tố.

### Chia dần số gốc

Một cách khác giữ remaining=N. Với mỗi p,e hợp lệ:

1. Kiểm tra remaining chia hết p trước mỗi lần chia.
2. Chia remaining cho p đúng e lần.
3. Sau khi xử lý tất cả các cặp, yêu cầu remaining=1.

Không tạo một tích đầy đủ. Nếu số mũ lớn hơn thực tế, một lần chia sẽ gặp phần dư khác0; nếu thiếu thừa số, remaining cuối lớn hơn1.

Các điều kiện p>=2, e>=1 và cơ số tăng nghiêm ngặt phải được kiểm tra trước. P=0 tạo phép chia không hợp lệ; p=1 không làm remaining giảm; cơ số trùng chưa phải định dạng gom số mũ chuẩn.

### Đổi kiểu trước khi nhân, không sau khi nhân

Biểu thức sau có thể sai khi a,b là int:

```cpp
long long product = a * b;
```

Kiểu của biến nhận không làm phép nhân int tự rộng hơn. Cần chọn kiểu toán hạng trước phép nhân, chẳng hạn 1LL*a*b, khi đã chứng minh tích vừa long long.

Nếu tích thật vượt cả long long, thêm1LL cũng không giải quyết được. Cần chặn trước, chọn kiểu rộng được hỗ trợ hoặc dùng số nguyên lớn phù hợp yêu cầu đầu ra.

### Lcm: kết quả vừa kiểu nhưng tích thô có thể không vừa

Với a=b=10¹², lcm bằng10¹² nhưng a*b bằng10²⁴, vượt64 bit. Cách a*b/gcd(a,b) có thể tràn trước khi chia; cách (a/gcd(a,b))*b tránh trung gian thừa trong ca này.

Ngược lại, với a=10¹²,b=10¹²-1, hai số nguyên tố cùng nhau nên lcm bằng a*b, thực sự vượt long long. Phải báo vượt giới hạn biểu diễn theo API hoặc dùng kiểu đủ lớn, không trả một số quay vòng rồi coi đó là lcm.

Hai ca kiểm tra hai lỗi khác nhau: thứ tự phép tính và kết quả ngoài miền kiểu. Cần cả hai để không đánh đồng “chia trước” với “không bao giờ tràn”.

## 8. Chọn nguồn đáp án chuẩn độc lập

Một bộ kiểm thử có đầu vào nhưng không biết kết quả mong đợi chỉ giúp quan sát chương trình, chưa đủ xác nhận tính đúng. Cần một nguồn đáp án chuẩn, thường gọi là oracle hoặc lời giải tham chiếu.

### Dữ liệu nhỏ: cách chậm nhưng trực tiếp

Với N nhỏ, kiểm tra nguyên tố bằng cách thử mọi d trong [2,N). Với phân tích, có thể chia thử các d tăng dần và lấy hết số mũ. Thời gian chậm hơn nhưng dễ đối chiếu theo định nghĩa.

Nếu đang kiểm tra chính dấu bằng ở căn, một oracle cũng dùng nguyên cùng điều kiện căn có thể chứa cùng lỗi. Trên miền rất nhỏ, dùng vòng tới N-1 cho kiểm tra nguyên tố giúp tách phần cận đó ra khỏi mã cần xác minh.

Nếu đang kiểm tra bảng SPF, có thể tìm ước nhỏ nhất bằng vòng d từ2 tới N, lấy d đầu chia hết. Không dùng chính bảng SPF ấy để khẳng định các cơ số do nó trả là nguyên tố rồi coi việc xác nhận là độc lập.

### Dữ liệu lớn: dựng từ những thành phần đã xác nhận

Chọn trước các cơ số nguyên tố p_i đã kiểm chứng và các số mũ e_i. Dựng N bằng phép nhân có kiểm tra cận. Đáp án kỳ vọng theo từng cặp đã được biết từ cách tạo.

Nguồn kiểm chứng nguyên tố của các p_i phải độc lập với chương trình đang thử. Không gọi hàm isPrime cần kiểm thử để chọn cơ số rồi nhận nguyên trạng kết luận của nó làm chuẩn.

Dữ liệu dựng theo cấu trúc không thay thế mọi dữ liệu ngẫu nhiên, nhưng cho phép tạo ca có mục tiêu: căn nguyên tố, nhiều bản sao một cơ số, nhiều cơ số hoặc phần còn lại lớn ở cuối.

### Đầu vào, đáp án và điều kiện hiệu năng

Với mỗi ca, có thể giữ một bản mô tả học tập gồm:

```text
Giá trị hoặc cách tạo N.
Miền đầu vào mà ca thuộc về.
Phân loại và phân tích mong đợi.
Lỗi cụ thể muốn phát hiện.
Thuật toán nào dự kiến đủ nhanh trên ca này.
```

Khi luyện bài, một danh sách ngắn có các thông tin đó thường dễ giải thích hơn hàng trăm số ngẫu nhiên không rõ đáp án. Bộ ngẫu nhiên vẫn hữu ích sau khi các ca cấu trúc đã được bao phủ.
## 9. Bài toán minh họa: xác nhận một phân tích được đề xuất

Cho một số nguyên dương N và một danh sách k cặp (p_i,e_i) được một chương trình đề xuất là phân tích thừa số nguyên tố của N. Hãy in `VALID` khi và chỉ khi danh sách thỏa tất cả điều kiện:

1. Các p_i là số nguyên tố dương và tăng nghiêm ngặt.
2. Mọi số mũ e_i đều dương.
3. Tích các p_i^e_i đúng bằng N.

Với N=1, chỉ danh sách rỗng hợp lệ. Không chấp nhận cặp (1,1) hoặc cặp có số mũ0 dù chúng không làm đổi một tích theo một cách diễn giải khác.

Ràng buộc:

\[
1\le T\le20,\qquad 1\le N\le10^{12},
\]

\[
0\le k\le20,\qquad\sum k\le30,
\]

\[
0\le p_i\le10^{18},\qquad 0\le e_i\le60.
\]

Các p_i,e_i là dữ liệu ứng viên nên được phép không hợp lệ về mặt phân tích, kể cả p_i bằng0 hoặc1. Chương trình phải từ chối chúng an toàn, không đưa thẳng vào phép chia.

Ngân sách bộ nhớ minh họa là64 MiB. Miền N của bộ xác nhận này không bao gồm các tích cỡ10^18 đã bàn ở phần hiệu năng. Những ca đó cần một bộ xác nhận nguyên tố thích hợp nếu muốn xử lý với thời gian thực tế trong một miền lớn hơn.

### Dữ liệu vào và ra

Dòng đầu chứa T. Với mỗi ca, một dòng chứa N k, sau đó là k dòng p_i e_i. Dữ liệu được đọc đúng số cặp ngay cả khi một cặp đầu đã đủ chứng minh ứng viên không hợp lệ.

Mỗi ca in một dòng `VALID` hoặc `INVALID`.

Ví dụ vào:

```text
9
1 0
97 1
97 1
49 1
49 1
49 1
7 2
36 2
4 1
9 1
72 2
2 3
3 2
72 2
2 2
3 2
8 2
2 1
2 2
1 1
1 1
```

Ví dụ ra:

```text
VALID
VALID
INVALID
VALID
INVALID
VALID
INVALID
INVALID
INVALID
```

Các ca sai lần lượt phát hiện: cơ số49 không nguyên tố, cơ số4 và9 không nguyên tố, thiếu một thừa số2 của72, cơ số2 bị tách thành hai cặp thay vì gom số mũ, và dùng1 làm cơ số của phân tích số1.

Danh sách [(2,1),(2,2)] có tích bằng8 nhưng không đúng định dạng cơ số tăng nghiêm ngặt. Nếu một đề cho phép danh sách thừa số chưa gom, hợp đồng kiểm tra phải đổi; không dùng kết luận của bộ xác nhận này cho một định dạng khác.

## 10. Cài đặt C++17 đầy đủ

```cpp
#include <iostream>
#include <utility>
#include <vector>
using namespace std;

bool isPrimeTrial(long long value) {
    if (value < 2) {
        return false;
    }
    if (value % 2 == 0) {
        return value == 2;
    }
    for (long long divisor = 3;
         divisor <= value / divisor;
         divisor += 2) {
        if (value % divisor == 0) {
            return false;
        }
    }
    return true;
}

bool validFactorization(long long original,
                         const vector<pair<long long, int>>& factors) {
    // Hop dong: 1 <= original <= 10^12.
    long long remaining = original;
    long long previousPrime = 1;

    for (const auto& factor : factors) {
        long long prime = factor.first;
        int exponent = factor.second;

        if (prime < 2 || exponent <= 0 || prime <= previousPrime) {
            return false;
        }
        // Mot co so duong khong the chia phan con lai nho hon no.
        // Kiem tra truoc de khong chia thu mot ung vien khong can thiet.
        if (prime > remaining) {
            return false;
        }
        if (!isPrimeTrial(prime)) {
            return false;
        }

        for (int count = 0; count < exponent; ++count) {
            if (remaining % prime != 0) {
                return false;
            }
            remaining /= prime;
        }
        previousPrime = prime;
    }
    return remaining == 1;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int testCount;
    if (!(cin >> testCount)) {
        return 0;
    }
    for (int test = 0; test < testCount; ++test) {
        long long original;
        int factorCount;
        cin >> original >> factorCount;

        vector<pair<long long, int>> factors(factorCount);
        for (auto& factor : factors) {
            cin >> factor.first >> factor.second;
        }

        cout << (validFactorization(original, factors)
                 ? "VALID" : "INVALID") << '\n';
    }
    return 0;
}
```

### Vì sao không chia cho0 hoặc1?

Điều kiện prime<2 được kiểm tra trước mọi phép `% prime` hoặc `/ prime`. Những ứng viên0,1 và số mũ không dương bị loại ngay.

PreviousPrime giữ cơ số trước đó, nên các cơ số phải tăng nghiêm ngặt. Một cơ số lặp hoặc danh sách đảo thứ tự bị từ chối dù tích vẫn có thể bằng N.

Khi remaining đã thành1 mà vẫn còn một cặp khác, prime>=2>remaining nên từ chối. Không cần tìm một thừa số cho1 và không có vòng chia cho1.

### Vì sao không thử nguyên tố tới căn của một p_i cỡ10^18?

N không vượt10^12 và remaining không lớn hơn N. Nếu prime>remaining thì với số mũ dương nó không thể nằm trong phân tích còn lại, nên bị loại trước khi gọi isPrimeTrial.

Mọi ứng viên thật sự được kiểm tra nguyên tố vì thế không vượt10^12. Đây là lý do cận thời gian của bộ xác nhận vẫn dựa vào miền N nhỏ hơn, dù dữ liệu ứng viên cho phép một giá trị sai tới10^18.

Việc loại sớm đó giữ được mọi phân tích hợp lệ: ở một danh sách đúng, mỗi cơ số chưa xử lý luôn chia phần remaining nên không thể lớn hơn nó.

### Chứng minh chiều chấp nhận

Nếu hàm trả true, mọi cơ số đã qua kiểm tra nguyên tố, số mũ đều dương và các cơ số tăng nghiêm ngặt. Mỗi lần chia chỉ được thực hiện khi còn chia hết.

Gọi P là tích toán học của các thừa số đã chia, không phải một biến được nhân trong mã. Bất biến là N=P*remaining. Khi hết danh sách và remaining=1, tích toàn bộ ứng viên đúng bằng N.

Vậy danh sách được nhận thỏa đầy đủ hợp đồng. Không một cơ số hợp số hoặc một phân tích thiếu thừa số nào được chấp nhận chỉ vì một phần phép chia vẫn thực hiện được.

### Chứng minh chiều không loại nhầm

Giả sử danh sách là phân tích chuẩn của N. Các điều kiện về cơ số, số mũ và thứ tự đều đúng. Tại mỗi cặp, prime chia remaining đúng số lần cần lấy, nên không kiểm tra nào thất bại.

Sau toàn bộ các cặp, mọi thừa số của N đã được lấy hết, remaining=1. Với N=1, danh sách rỗng cũng đi thẳng tới cùng kết luận. Hàm vì thế chấp nhận mọi danh sách hợp lệ.

### Chi phí và giới hạn của bộ xác nhận

Gọi k_j là số cặp ở ca thứ j và e_{j,i} là các số mũ. Phần kiểm tra nguyên tố có cận trên O(sum k_j*√U), với U=10^12; phần chia dần thêm O(sum e_{j,i}). Có thể dừng sớm ở một ca sai nhưng không dựa vào đó để giảm cận xấu nhất.

Theo tổng số cặp không vượt30, có nhiều nhất khoảng15 triệu ứng viên lẻ trong cận chia thử thô cho các cơ số tới10^12. Đây là ước lượng công việc, không phải số đo hoặc lời hứa thời gian trên một hệ thống chấm cụ thể.

Chương trình giữ danh sách của một ca, nên bộ nhớ O(k_j). Nó đọc đủ danh sách trước khi xác nhận, tránh làm lệch dữ liệu ca sau khi một ứng viên bị từ chối sớm.

Bộ xác nhận dùng cùng chia thử có thể phù hợp để kiểm tra đầu ra của một bảng SPF hoặc một thuật toán khác trên miền này. Nếu chính hàm isPrimeTrial đang được kiểm thử, cần kiểm tra hàm đó riêng bằng một nguồn độc lập; không dùng nó tự xác nhận kết luận của nó rồi coi là một phép đối chiếu đủ mạnh.

## 11. Kiểm thử chính bộ kiểm tra bằng các ứng viên sai

Một bộ xác nhận cần biết từ chối đầu ra sai, không chỉ nhận những danh sách đúng. Có thể bắt đầu từ một phân tích đúng rồi cố ý sửa một chi tiết:

| Sửa ứng viên | Ví dụ | Kết quả phải có |
|---|---|---|
| Thiếu một số mũ | 72: (2,2),(3,2) | INVALID vì còn remaining=2 |
| Thừa một số mũ | 72: (2,4),(3,2) | INVALID khi phép chia thêm cho2 không hết |
| Bỏ một cơ số | 360: (2,3),(3,2) | INVALID vì còn5 |
| Thêm cơ số | 12: (2,2),(3,1),(5,1) | INVALID khi đã hết phần còn lại |
| Dùng cơ số hợp số | 36: (4,1),(9,1) | INVALID dù tích đúng |
| Tách cùng một cơ số | 8: (2,1),(2,2) | INVALID theo định dạng gom số mũ |
| Đảo thứ tự | 6: (3,1),(2,1) | INVALID theo yêu cầu tăng dần |
| Số mũ0 | 1: (2,0) | INVALID dù tích hình thức bằng1 |
| Cơ số1 | 1: (1,1) | INVALID vì1 không nguyên tố |
| Cơ số0 | 12: (0,1) | INVALID và không thực hiện chia cho0 |
| Danh sách rỗng sai | 12: không có cặp | INVALID vì remaining khác1 |

Việc không chấp nhận thứ tự đảo là một yêu cầu định dạng của bài minh họa. Một bộ kiểm tra cho đề cho phép thứ tự bất kỳ có thể sort ứng viên trước, nhưng lúc đó cần xác định có được gom cơ số lặp hay phải bác bỏ chúng.

Các ca biến đổi từ một đầu ra đúng giúp biết rõ lý do mong đợi bị từ chối. Chúng bổ sung cho kiểm tra một ca đúng ở từng nhóm1,nguyên tố,lũy thừa và tích nhiều cơ số.

Một lỗi của bộ xác nhận có thể che lỗi của chương trình giải hoặc tạo một báo lỗi giả. Vì vậy giữ riêng kiểm tra miền đầu vào, tính nguyên tố của cơ số và phần kiểm tra tích bằng chia dần giúp tìm đúng tầng có vấn đề.
## 12. Sinh lũy thừa và tích mà không tạo lỗi trong dữ liệu chuẩn

Nếu bộ sinh test cũng tràn số, đầu vào nhận được có thể khác hoàn toàn số dự định kiểm tra. Một ca mang tên “p²” nhưng đã quay vòng khi nhân không còn kiểm tra đúng cận căn của p².

Giữ các số nguyên ngay trong quá trình sinh, thay vì dùng pow số thực rồi ép kiểu. Với p>=2 và giới hạn LIMIT dương, trước mỗi lần nhân value*=p, kiểm tra:

\[
value\le\left\lfloor\frac{LIMIT}{p}\right\rfloor.
\]

Nếu không thỏa, không thực hiện phép nhân; giảm số mũ, chọn cơ số khác hoặc ghi nhận ca đó ngoài miền đang sinh.

### Hàm dựng một lũy thừa có cận

```cpp
#include <optional>
using namespace std;

optional<long long> powerWithinLimit(long long base, int exponent,
                                     long long limit) {
    // Hop dong: base >= 2, exponent >= 0, limit >= 1.
    long long value = 1;
    for (int i = 0; i < exponent; ++i) {
        if (value > limit / base) {
            return nullopt;
        }
        value *= base;
    }
    return value;
}
```

Hàm trả1 khi exponent=0, đúng với lũy thừa nguyên. Nhưng nếu muốn tạo một cặp phân tích (p,e), số mũ phải dương theo hợp đồng đầu ra. Việc một hàm toán học nhận số mũ0 không khiến cặp (p,0) hợp lệ trong định dạng đã chọn.

Base chưa được hàm này xác nhận nguyên tố. Muốn tạo **lũy thừa nguyên tố**, phải chọn base từ một nguồn nguyên tố đã kiểm chứng. Base=6,exponent=2 tạo36 hợp lệ về lũy thừa, nhưng đáp án phân tích chuẩn không phải (6,2).

Nếu dựng một tích từ nhiều cặp, kiểm tra giới hạn trước mỗi lần nhân bằng cùng nguyên tắc. Việc từng p^e vừa kiểu chưa bảo đảm tích của nhiều lũy thừa cũng vừa.

### Tạo bình phương và hai phía của bình phương

Chọn một nguyên tố p đã biết, dựng p² an toàn rồi thử p²-1,p²,p²+1 nếu cả ba còn trong miền. P² kiểm tra dấu bằng ở cận căn; hai giá trị lân cận giúp kiểm tra sự thay đổi của cận vòng.

Không mặc định p²-1 hoặc p²+1 là nguyên tố. Chẳng hạn49-1=48 và49+1=50 đều hợp số. Những ca lân cận cần có đáp án riêng, không nhận nhãn theo việc chúng đứng cạnh một bình phương.

Nếu p² đúng bằng LIMIT, phép cộng thêm1 có thể ra ngoài hợp đồng. Dữ liệu sinh đúng cần ghi nhận điều đó, không chỉ kiểm tra phép nhân p*p rồi bỏ qua bước cộng sau.

### Literal và kiểu của biểu thức trong mã test

Khi viết các đầu mút trong C++, cần bảo đảm literal được diễn giải bằng kiểu phù hợp. Với một test cho giá trị âm nhỏ nhất64 bit, có thể dùng numeric_limits<long long>::min() thay vì tạo một literal dương vượt miền rồi đặt dấu trừ phía trước.

Các ví dụ2³¹,3²⁰ và10¹⁸ phải được lưu bằng kiểu chứa đủ giá trị. Nếu chương trình sinh dùng một biến int để tạo chúng, lỗi đã xảy ra trước khi dữ liệu được đưa vào chương trình cần kiểm tra.

Bộ test đúng cần cả giá trị chính xác lẫn tên ca chính xác. Một nhãn “tích hai nguyên tố” không làm một số bị tạo sai trở thành một tích như dự định.

## 13. Các quan hệ để tạo thêm ca có kết quả dự đoán được

Ngoài các giá trị cố định, có thể biến đổi một số đã biết phân tích để suy ra kết quả mới. Các phép biến đổi phải được thực hiện trong miền và bằng kiểu an toàn.

### Nhân thêm một nguyên tố

Nếu N có phân tích đã biết và p là nguyên tố:

- Nếu p đã có số mũ e, N*p có số mũ e+1 của p.
- Nếu p chưa có, thêm cặp (p,1).
- Tổng số mũ tăng đúng1.
- Số cơ số phân biệt chỉ tăng khi p chưa có trong N.

Ví dụ360*3=1080=2³*3³*5. Nó kiểm tra việc tăng số mũ của một cơ số ở giữa danh sách, không phải luôn thêm một cơ số cuối mới.

Cần kiểm tra p<=LIMIT/N trước khi nhân. Không dùng quan hệ đúng trên số nguyên để tạo một đầu vào máy đã bị tràn.

### Bình phương một số đã biết

Nếu N=prod p_i^e_i, thì N²=prod p_i^(2e_i). Số cơ số phân biệt giữ nguyên, tổng số mũ gấp đôi và mọi số mũ thành chẵn.

Ví dụ30=2*3*5 cho900=2²*3²*5². Số ước đổi từ2³=8 thành3³=27, không đơn giản là bình phương số ước cũ64.

Quan hệ này giúp kiểm tra các công thức suy ra từ phân tích. Nhưng phải bảo đảm N² không vượt cận số đang thử; một bình phương có thể làm giá trị tăng rất nhanh dù số cơ số không đổi.

### Nhân hai số có phân tích đã biết

Trong tích A*B, số mũ của mỗi nguyên tố là tổng số mũ của nó trong A và B. Không cần A,B nguyên tố cùng nhau để cộng số mũ theo cơ số.

Nếu A,B nguyên tố cùng nhau, số ước có tính nhân:

\[
\tau(AB)=\tau(A)\tau(B).
\]

Nếu có cơ số chung, không áp dụng nguyên công thức đó. Ví dụ A=4,B=2 cho tau(8)=4, trong khi tau(4)*tau(2)=3*2=6.

Một test có thừa số chung và một test không có thừa số chung giúp kiểm tra giả thiết của các phép tổng hợp, không chỉ việc phân tích riêng từng số.

### Chia bỏ một thừa số đã biết

Nếu p^e là một phần của phân tích N, chia N cho p làm số mũ giảm1; khi số mũ về0, bỏ hẳn cơ số đó khỏi danh sách chuẩn.

Ví dụ72/2=36 thay (2,3) bằng (2,2);36/4=9 bỏ cơ số2 và chỉ còn (3,2). Khi chia hết mọi thừa số, kết quả1 phải trở về danh sách rỗng.

Phép chia ở đây có điều kiện chia hết đã biết, không phải chia nguyên có bỏ phần dư. Nếu tự chọn một p không chia N rồi dùng `/`, kết quả không còn theo quan hệ số mũ vừa chứng minh.

### Không dùng các quan hệ sai làm tiêu chí kiểm tra

- N lẻ không kéo theo N nguyên tố;9 và25 là phản ví dụ.
- N thuộc dạng6k±1 không kéo theo nguyên tố;25 và35 vẫn hợp số.
- Một số có đúng một cơ số nguyên tố chưa chắc nguyên tố;8 có một cơ số với số mũ3.
- Hai số có cùng số lượng cơ số phân biệt chưa chắc có cùng số ước;6 và12 lần lượt có4 và6 ước.
- N+1 không có phân tích suy ra trực tiếp từ phân tích N; phải xác nhận độc lập.

Các phép đối chiếu theo quan hệ chỉ đáng tin khi chính quan hệ đúng và mọi giả thiết được giữ. Một chương trình đúng có thể bị báo sai bởi một bộ test dựa trên một khẳng định không đúng.

## 14. Kết hợp vét cạn nhỏ với ca cấu trúc lớn

### Miền nhỏ kiểm tra toàn bộ

Chọn một U nhỏ phù hợp thời gian của lời giải tham chiếu, rồi thử mọi N từ1 tới U. Đối chiếu tính nguyên tố và toàn bộ danh sách cơ số,số mũ.

Nếu đang thử SPF, dựng bảng ở nhiều limit khác nhau, không chỉ một limit lớn. Các limit1,2,4,49,100 kiểm tra khởi tạo, bình phương và các nguyên tố lớn hơn căn của miền.

Các ca nguyên tố, bình phương nguyên tố và lũy thừa nhiều số mũ tự xuất hiện trong miền vét cạn. Tuy nhiên, vẫn giữ các ca có tên riêng để giải thích nhanh khi chúng thất bại và để kiểm tra các nhánh vượt cỡ nhỏ.

### Ca lớn kiểm tra cận và giả định hiệu năng

Sau khi đã có độ tin cậy trên miền nhỏ, dùng các ca lớn đã biết cấu trúc:

- Một lũy thừa của2 gần cận để kiểm tra số mũ và kiểu.
- Một số nguyên tố gần cận hợp lệ đã có nguồn xác nhận.
- Một bình phương nguyên tố gần cận để kiểm tra điều kiện bằng và chi phí tìm ước.
- Một tích có thừa số rất nhỏ cùng phần còn lại lớn.
- Một tích hai nguyên tố lớn gần nhau nếu thuật toán và miền bài được thiết kế cho nó.

Không dùng các ca ngoài cận đề để đánh giá tính đúng của một chương trình chỉ được yêu cầu xử lý miền nhỏ hơn. Có thể dùng chúng để nghiên cứu giới hạn phương pháp, nhưng cần ghi rõ đó là một phép mở rộng hợp đồng.

### Nhiều truy vấn kiểm tra trạng thái giữa các lần gọi

Một số lỗi chỉ xuất hiện khi chạy nhiều truy vấn trong cùng tiến trình: quên xóa vector kết quả, không đặt lại số mũ hoặc sửa nhầm bảng tiền xử lý.

Có thể thử chuỗi:

```text
360, 1, 97, 49, 360, 1
```

Hai lần360 phải cho cùng kết quả; số1 sau một phân tích dài phải có danh sách rỗng; số97 không được nhận cơ số còn sót từ truy vấn trước.

Hoán đổi thứ tự các truy vấn chỉ được hoán đổi tương ứng các kết quả, nếu hợp đồng nói các truy vấn độc lập. Đây là một phép kiểm tra trạng thái, không cần thay đổi từng số.

Với SPF đọc toàn bộ truy vấn trước để lấy max, thử bộ toàn1 và bộ có giá trị lớn nhất ở cuối. Bảng phải được dựng đủ miền trước khi phân tích mọi truy vấn, không phụ thuộc vị trí xuất hiện của max.

### Dữ liệu ngẫu nhiên bổ sung

Sau các ca có mục đích, sinh nhiều số nhỏ và đối chiếu tham chiếu. Có thể lấy mẫu cả giá trị trực tiếp lẫn các tích dựng từ nguyên tố đã biết để không chỉ gặp một kiểu phân bố.

Giữ hạt giống hoặc dữ liệu cụ thể của ca thất bại nếu bộ sinh hỗ trợ tái hiện. Khi rút gọn ca, giữ lại đặc điểm gây lỗi, chẳng hạn một cơ số lặp, ước đúng ở căn hoặc một phần còn lại lớn bị bỏ sót.

Không thay một ca sai cụ thể bằng việc chạy lại một loạt ngẫu nhiên khác rồi kết luận lỗi đã hết vì chưa thấy lặp lại. Cần đưa ca đã phát hiện vào tập kiểm tra sau sửa.

## 15. Đọc phản hồi để khoanh vùng nguyên nhân

| Phản hồi hoặc dấu hiệu | Những điểm nên kiểm tra trước |
|---|---|
| Sai riêng ở1 | Nhánh n<2, danh sách rỗng, spf[1], truy cập back() |
| Sai ở2 | Nhánh loại số chẵn có giữ ngoại lệ2 không |
| Sai ở bình phương nguyên tố | Dấu bằng của cận, phép d*d và việc dùng căn số thực |
| Sai số mũ nhưng cơ số đúng | Vòng chia lặp, đặt lại exponent, gom các cơ số trùng |
| Thiếu cơ số cuối | Nhánh remaining>1, cập nhật cận theo phần còn lại |
| Tích đúng nhưng cơ số là hợp số | Bộ xác nhận chỉ kiểm tra tích, hoặc vòng thử bỏ mất ước |
| Sai khi giá trị vượt2³¹-1 | Kiểu int, kiểu của phép nhân hoặc phép đọc đầu vào |
| Sai ở lcm lớn | Nhân trước khi chia, kết quả thật vượt kiểu hoặc thiếu kiểm tra giới hạn |
| Chậm trên nguyên tố nhưng nhanh trên số chẵn | Chi phí thử các ước không chia hết, không phải số lần chia thành công |
| Kết quả đổi khi hoán vị truy vấn | Dữ liệu cũ chưa xóa hoặc bảng dùng chung bị sửa |

### Wrong Answer

Giữ một ca sai và so từng tầng: phân loại, danh sách cặp, số mũ, rồi các công thức như tau hoặc phi. Nếu phân tích đúng mà số ước sai, không cần sửa thuật toán tìm thừa số; kiểm tra công thức tích(e+1) và kiểu tích lũy.

Nếu một chương trình dùng số thực để dựng p^e hoặc căn của N, xác nhận lại giá trị nguyên thực sự được nhận trước. Có thể lỗi nằm ở dữ liệu sinh hoặc cận số thực, không phải vòng chia chính.

Đối chiếu bằng một nguồn độc lập và kết quả mong đợi của ca. Không chỉ đổi cách viết một điều kiện cho tới khi một đầu ra trông giống ví dụ.

### Time Limit Exceeded

Đếm khối lượng công việc theo toàn bộ đầu vào. Chia thử độc lập có thể cần O(sum √N_i), còn SPF cần tiền xử lý theo U=max N_i rồi các bước chia theo số mũ.

Đo riêng tiền xử lý và truy vấn khi luyện tập. Một bảng quá lớn cho vài truy vấn là lãng phí; ngược lại, chia thử lại trên rất nhiều số nhỏ có thể bỏ lỡ lợi ích dùng chung bảng.

Không xem việc10¹⁸ có phân tích nhanh thành2¹⁸*5¹⁸ là bằng chứng một vòng chia thử đủ cho mọi số64 bit. Tích hai nguyên tố gần nhau mới tạo kiểu áp lực khác của chính phương pháp đó.

### Lỗi thực thi hoặc không kết thúc

Kiểm tra0 bị đưa vào vòng chia hết, p=0 hoặc1 trong ứng viên, truy vấn vượt bảng SPF và vòng lặp không giảm remaining. Những lỗi miền này cần được xử lý trước khi tính tới tối ưu.

Tràn signed có thể tạo nhiều dạng biểu hiện, không chỉ một số âm dễ nhận ra. Không dựa vào việc chương trình “vẫn chạy” để xác nhận phép d*d, tích cơ số hoặc phép lcm an toàn.

Một kết quả sai sau phép nhân lớn cần được đối chiếu với cận toán học của trung gian. Thêm `%` sau một phép nhân đã vượt kiểu không sửa lại được giá trị đúng.

### Memory Limit Exceeded

Tính bảng theo miền giá trị U, không theo số truy vấn Q. Nếu U rất lớn nhưng chỉ có vài số được hỏi, SPF toàn miền có thể không phù hợp dù từng truy vấn sau tiền xử lý rất nhanh.

Tính cả các bảng phụ như số lượng ước, phi, danh sách nguyên tố và kết quả mọi truy vấn đang giữ. Nếu chỉ cần in từng phân tích, không nhất thiết lưu toàn bộ các vector kết quả đến cuối chương trình.

Một mảng cỡ U có thể có hệ số nhỏ, nhưng U=10¹² vẫn không phải một miền cấp phát trực tiếp phù hợp với ngân sách thông thường. Cận tiệm cận phải đi cùng ước lượng byte thực tế.

## 16. Bộ ca hồi quy nhỏ và cách ghi nhận kết quả

Một bộ ca ban đầu có thể gồm1,2,3,4,8,9,25,49,97,194,360,900. Chúng bao phủ danh sách rỗng, ngoại lệ chẵn, căn nguyên tố, số mũ lặp, cơ số cuối và nhiều cơ số.

Thêm các ca gần giới hạn kiểu và giới hạn đề mà phương pháp dự kiến xử lý được. Mỗi ca mới từ một lần sai nên được giữ lại cùng phân tích hoặc kết quả chuẩn, để lần sửa sau không làm lỗi cũ quay lại.

Khi ghi nhận kết quả thực nghiệm, phân biệt các mức bằng chứng:

- Đã tính đáp án bằng tay cho một ca.
- Đã đối chiếu đầu ra với lời giải tham chiếu trên một miền nhỏ.
- Đã kiểm tra thời gian và bộ nhớ trên một tập đầu vào cụ thể, trong môi trường cụ thể.
- Đã nhận phản hồi từ hệ thống chấm cho một phiên bản mã cụ thể.

Mỗi mức xác nhận một phạm vi khác nhau. Một lần đúng không chứng minh toàn bộ thuật toán; một lần Accepted cũng không làm mọi thay đổi mã về sau tự đúng. Cận toán học, bất biến chương trình và kiểm thử có chủ đích bổ sung cho nhau.

Bài học chỉ cung cấp cách thiết kế ca và mã minh họa. Người học cần thực hiện các bước kiểm tra trong môi trường của mình và đọc phản hồi thực tế trước khi ghi nhận đã chạy hoặc đã qua hệ thống chấm.

## 17. Câu hỏi tự kiểm tra

1. **Phân tích của1 là gì?** Danh sách rỗng;1 không phải cơ số nguyên tố.
2. **Vì sao2 cần một ca riêng?** Nó là số nguyên tố chẵn duy nhất và dễ bị nhánh loại số chẵn bỏ nhầm.
3. **Bình phương nguyên tố phát hiện lỗi nào ở cận vòng?** Dấu nghiêm ngặt thay cho dấu bằng khi thử tới căn.
4. **Một cơ số phân biệt có đủ kết luận N nguyên tố không?** Không; phải có số mũ1, như(p,1), còn p^e với e>=2 là hợp số.
5. **Vì sao194 là ca hữu ích?** Sau thừa số nhỏ2 còn nguyên tố97, kiểm tra nhánh lưu phần còn lại.
6. **Số rất lớn có luôn khó hơn số nhỏ hơn không?** Không;thừa số nhỏ có thể làm remaining giảm ngay, trong khi nguyên tố hoặc tích gần căn buộc nhiều phép thử.
7. **Tích các cặp bằng N đã đủ xác nhận phân tích nguyên tố chưa?** Chưa;mọi cơ số còn phải nguyên tố, số mũ dương và định dạng cơ số đúng.
8. **Vì sao chia dần N hữu ích cho bộ kiểm tra?** Nó xác nhận tính chia hết và số mũ mà không tạo một tích lớn từ đầu ra có thể sai.
9. **Kiểu biến nhận long long có sửa phép nhân hai int đã tràn không?** Không;cần kiểu đủ rộng trước phép nhân hoặc chặn tích trước.
10. **Chia trước khi tính lcm có loại mọi nguy cơ tràn không?** Không;lcm thật vẫn có thể vượt kiểu.
11. **Có thể dùng hàm nguyên tố đang thử để tự xác nhận các cơ số do nó chọn không?** Chưa tạo được nguồn đáp án độc lập;phải có cách đối chiếu riêng.
12. **Dùng pow số thực rồi ép kiểu có phải cách mặc định để sinh p^e không?** Không;nên nhân nguyên có kiểm tra giới hạn để giữ đúng giá trị dự định.
13. **Bộ test nhiều truy vấn giúp phát hiện thêm gì?** Trạng thái cũ chưa xóa, số mũ không đặt lại hoặc bảng dùng chung bị sửa.
14. **Tại sao phải phân biệt ca hợp lệ với ca ngoài miền?** Chương trình chỉ được yêu cầu theo hợp đồng đề;ca ngoài miền phục vụ nghiên cứu giới hạn hoặc kiểm tra lớp nhận dữ liệu khác.

Khi kiểm thử một lời giải số học, hãy gắn từng cấu trúc số với kết quả chuẩn và một loại giả định cần xác minh. Số1,nguyên tố,lũy thừa và tích lớn bổ sung cho nhau;kiểm tra an toàn của chính bộ sinh và bộ xác nhận giúp những ca đó trở thành bằng chứng đáng tin trong quá trình sửa và tối ưu lời giải.