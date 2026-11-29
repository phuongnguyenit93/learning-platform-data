# ZADD với điều kiện cập nhật và trả về số thay đổi

## 1. Bài toán: thêm thành viên, cập nhật điểm và biết điều gì đã đổi

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ, hỗ trợ String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication và clustering. Trong các cấu trúc đó, **Sorted Set (ZSet)** lưu những **member duy nhất** kèm một **score** dạng số, và sắp thứ tự các member theo score. Nó hữu ích cho bảng xếp hạng, lịch tác vụ theo thời điểm, điểm ưu tiên, thống kê điểm và danh sách cần truy vấn theo khoảng.

Một tập xếp hạng có thể được hình dung như sau:

~~~text
Key: game:season:2026:leaderboard      (Sorted Set)

Member       Score
alice        120
bob          85
carol        100

Thứ tự tăng dần theo score: bob (85), carol (100), alice (120).
~~~

Lệnh **ZADD** thêm member mới hoặc cập nhật score của member đã tồn tại. Với một bảng xếp hạng có nhiều worker, ứng dụng thường cần thêm điều kiện: chỉ thêm người chưa có điểm, chỉ sửa người đã có điểm, chỉ nhận điểm tốt hơn, hoặc chỉ nhận thời gian nhỏ hơn. Redis cung cấp các tùy chọn **NX**, **XX**, **GT**, **LT** cho những nhu cầu đó. Tùy chọn **CH** quyết định lệnh trả về **số member thay đổi** thay vì chỉ số member mới thêm, còn **INCR** biến ZADD thành thao tác tăng score có phản hồi khác.

Ba câu hỏi phải được tách rõ:

1. **Có được thêm/cập nhật không?** Điều kiện NX, XX, GT, LT quyết định.
2. **Đã có bao nhiêu member mới?** ZADD mặc định trả số member được thêm mới.
3. **Có bao nhiêu member thực sự đổi?** ZADD CH tính cả member mới và member cũ có score thay đổi; ZADD INCR trả score mới chứ không trả số lượng.

Sau bài học, bạn có thể viết đúng các tổ hợp tùy chọn hợp lệ, giải thích mọi giá trị 0/null, thiết kế thao tác cập nhật score nguyên tử, sử dụng redis-cli và Java Lettuce, đồng thời phát hiện các lỗi về TTL, kiểu số và Redis Cluster.

## 2. Cấu trúc lệnh ZADD và giá trị trả về mặc định

### 2.1. Cú pháp đầy đủ

Hình thức phổ biến trên Redis hiện đại:

~~~text
ZADD key [NX | XX] [GT | LT] [CH] [INCR] score member [score member ...]
~~~

Các tùy chọn mang nghĩa:

| Thành phần | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **key** | Tên Redis key chứa Sorted Set | Nếu key chưa tồn tại, Redis có thể tạo ZSet khi phép thêm được cho phép |
| **score** | Số dùng để sắp xếp member | Dùng số dấu phẩy động độ chính xác kép; tránh NaN và lỗi làm tròn |
| **member** | Giá trị thành viên duy nhất trong ZSet | Cùng member không tạo bản sao; giá trị score có thể đổi |
| **NX** | Chỉ thêm member **chưa có** | Không cập nhật score của member đã tồn tại |
| **XX** | Chỉ cập nhật member **đã có** | Không thêm member mới |
| **GT** | Với member đã có, chỉ cập nhật khi **score mới lớn hơn** score cũ | Member mới vẫn được thêm nếu không có XX |
| **LT** | Với member đã có, chỉ cập nhật khi **score mới nhỏ hơn** score cũ | Member mới vẫn được thêm nếu không có XX |
| **CH** | Trả **số member mới hoặc có score thay đổi** | Mặc định chỉ đếm member mới |
| **INCR** | Xem score như **lượng tăng**, tương tự ZINCRBY | Chỉ được truyền **một cặp score/member**; trả score mới hoặc null |

**Tổ hợp hợp lệ:** NX và XX loại trừ nhau; GT và LT loại trừ nhau; **NX không kết hợp với GT/LT**. **XX** có thể đi với GT hoặc LT, chẳng hạn **ZADD key XX GT CH 120 alice**. CH có thể kết hợp với các điều kiện. Khi có INCR, ZADD xử lý duy nhất một member và **không còn trả về số lượng thay đổi**.

**Phân biệt phiên bản:** NX, XX, CH và INCR đã có trong những phiên bản Redis cũ; **GT/LT được bổ sung từ Redis 6.2**. Nếu đang dùng server hoặc dịch vụ managed phiên bản cũ hơn, hãy kiểm tra tài liệu của đúng phiên bản trước khi đưa các tùy chọn này vào ứng dụng.

### 2.2. Member là duy nhất, score được phép trùng

Redis đảm bảo mỗi member chỉ xuất hiện một lần trong **một Sorted Set key**. Hai member khác nhau có thể cùng score. Nếu cập nhật score của member đã có, Redis thay đổi vị trí sắp xếp khi cần; không tạo một entry thứ hai cho member đó.

~~~bash
redis-cli -p 6379 ZADD lab:zadd:basic 20 alice 10 bob
redis-cli -p 6379 ZADD lab:zadd:basic 35 alice
redis-cli -p 6379 ZCARD lab:zadd:basic
redis-cli -p 6379 ZRANGE lab:zadd:basic 0 -1 WITHSCORES
~~~

Nếu bắt đầu từ key trống, ZADD đầu tiên trả **2** vì thêm alice và bob. ZADD thứ hai thường trả **0** dù alice đổi score từ 20 sang 35: lệnh không thêm member mới. **ZCARD** vẫn là 2. ZRANGE hiển thị bob (10), alice (35) theo thứ tự score tăng dần.

### 2.3. Vì sao mặc định ZADD trả 0 dù score thay đổi?

Ở chế độ mặc định, Redis trả **Integer = số member mới được thêm vào ZSet**. Các tình huống sau đều có thể trả 0:

- Member đã có và score **được cập nhật**.
- Member đã có nhưng score mới **bằng** score cũ.
- NX chặn ghi vì member đã tồn tại.
- XX chặn thêm vì member chưa tồn tại.
- GT/LT chặn cập nhật vì điều kiện so sánh không đạt.

Vì vậy, **không được diễn giải ZADD trả 0 là lệnh thất bại hoặc chắc chắn không có thay đổi**. Muốn biết số member thực sự có score thay đổi, dùng **CH** hoặc đọc/so sánh trạng thái theo nghiệp vụ phù hợp.

## 3. NX và XX: kiểm soát việc thêm hay cập nhật member

### 3.1. NX: chỉ ghi member chưa có

~~~bash
redis-cli -p 6379 DEL lab:zadd:nx
redis-cli -p 6379 ZADD lab:zadd:nx NX 100 alice
redis-cli -p 6379 ZADD lab:zadd:nx NX 150 alice
redis-cli -p 6379 ZADD lab:zadd:nx NX 80 bob
redis-cli -p 6379 ZRANGE lab:zadd:nx 0 -1 WITHSCORES
~~~

Kết quả dự kiến:

| Lệnh | Phản hồi Integer | Trạng thái |
| --- | --- | --- |
| ZADD ... NX 100 alice | **1** | Tạo alice với score 100 |
| ZADD ... NX 150 alice | **0** | Không thay score alice |
| ZADD ... NX 80 bob | **1** | Thêm bob với score 80 |
| ZRANGE ... WITHSCORES | Danh sách | bob (80), alice (100) |

NX xét **member bên trong Sorted Set**, không xét sự tồn tại của **key**. Nếu ZSet đã tồn tại nhưng chưa có bob, **ZADD ... NX 80 bob vẫn thành công**. Điều này khác với **SET key value NX** trên String, vốn kiểm tra sự tồn tại của cả Redis key.

NX phù hợp khi giá trị đầu tiên được coi là giá trị khởi tạo không cho phép worker sau ghi đè, ví dụ điểm ban đầu hoặc thời điểm một yêu cầu được ghi nhận. Nếu muốn điểm được cải thiện sau đó, NX có thể quá hạn chế; GT có thể phù hợp hơn.

### 3.2. XX: chỉ sửa member đang có

~~~bash
redis-cli -p 6379 DEL lab:zadd:xx
redis-cli -p 6379 ZADD lab:zadd:xx XX 100 alice
redis-cli -p 6379 ZCARD lab:zadd:xx
redis-cli -p 6379 ZADD lab:zadd:xx 100 alice
redis-cli -p 6379 ZADD lab:zadd:xx XX 120 alice
redis-cli -p 6379 ZADD lab:zadd:xx XX 90 bob
redis-cli -p 6379 ZSCORE lab:zadd:xx alice
redis-cli -p 6379 ZSCORE lab:zadd:xx bob
~~~

Trên key ban đầu chưa có, **ZADD ... XX 100 alice** trả 0 và không tạo member; ZCARD trả 0. Lệnh thêm alice không điều kiện trả 1. Sau đó **ZADD ... XX 120 alice** cập nhật score alice thành 120 nhưng **vẫn trả 0 theo mặc định**. ZADD XX 90 bob không tạo bob.

XX không xác nhận rằng client đang cập nhật đúng **phiên bản** của score hoặc sở hữu member. Hai writer cùng cập nhật alice bằng XX có thể đều thành công, và writer sau cùng xác định score cuối; nếu yêu cầu chỉ nhận điểm cao hơn thì dùng **GT**, hoặc nếu cần so sánh một expected score cụ thể thì dùng cơ chế CAS thích hợp.

### 3.3. Nhiều member trong một ZADD

~~~bash
redis-cli -p 6379 DEL lab:zadd:batch
redis-cli -p 6379 ZADD lab:zadd:batch NX 10 alice 20 bob 30 carol
redis-cli -p 6379 ZADD lab:zadd:batch NX 40 alice 50 dave
redis-cli -p 6379 ZRANGE lab:zadd:batch 0 -1 WITHSCORES
~~~

Lệnh đầu trả **3** nếu cả ba member chưa có. Lệnh thứ hai trả **1** vì chỉ dave được thêm, còn alice đã có. Với một lệnh ZADD nhiều cặp, Redis áp dụng điều kiện **cho từng member**, và giá trị trả về là tổng số thành viên đáp ứng quy tắc đếm tương ứng.

Không nên truyền trùng một member nhiều lần trong một batch từ application: kết quả cuối có thể phụ thuộc thứ tự xử lý cặp, khiến việc giải thích số lượng thay đổi khó hơn. Tốt nhất chuẩn hóa input theo member duy nhất và quyết định score cuối trước khi gửi.

## 4. GT và LT: chỉ chấp nhận score tốt hơn theo hướng mong muốn

**GT (greater than)** và **LT (less than)** so sánh **score được đề xuất** với **score hiện tại của chính member ấy**. Redis không đem score mới so với điểm của các member khác trong bảng xếp hạng.

### 4.1. GT: chỉ nâng score đã có

~~~bash
redis-cli -p 6379 DEL lab:zadd:gt
redis-cli -p 6379 ZADD lab:zadd:gt 100 alice
redis-cli -p 6379 ZADD lab:zadd:gt GT 90 alice
redis-cli -p 6379 ZADD lab:zadd:gt GT CH 120 alice
redis-cli -p 6379 ZSCORE lab:zadd:gt alice
~~~

Lệnh **GT 90 alice** không làm score giảm từ 100 xuống 90, nên trả 0. Lệnh **GT CH 120 alice** tăng score từ 100 lên 120 và trả **1** vì CH tính một member có score thay đổi.

GT hữu ích cho **kỷ lục điểm cao nhất**: nhiều worker có thể đồng thời đề xuất các score khác nhau, nhưng score của mỗi member chỉ tăng (trừ khi có lệnh khác không tuân thủ cùng quy tắc).

### 4.2. LT: chỉ hạ score đã có

~~~bash
redis-cli -p 6379 DEL lab:zadd:lt
redis-cli -p 6379 ZADD lab:zadd:lt 250 job-A
redis-cli -p 6379 ZADD lab:zadd:lt LT 280 job-A
redis-cli -p 6379 ZADD lab:zadd:lt LT CH 200 job-A
redis-cli -p 6379 ZSCORE lab:zadd:lt job-A
~~~

LT 280 không làm thay đổi score 250. LT CH 200 hạ score từ 250 xuống 200 và trả 1. LT hữu ích khi **score nhỏ hơn được coi là tốt hơn**, chẳng hạn thời gian hoàn tất tốt nhất hoặc một deadline được phép chuyển sớm hơn.

### 4.3. GT/LT vẫn thêm member mới, trừ khi dùng XX

Đây là điểm dễ nhầm:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:gt GT 5 newcomer
redis-cli -p 6379 ZADD lab:zadd:gt XX GT 6 another-newcomer
~~~

**GT 5 newcomer** vẫn thêm newcomer, dù score 5 nhỏ hơn các score khác của tập. GT chỉ so sánh khi **member đã tồn tại**. **XX GT 6 another-newcomer** không thêm member chưa có, vì XX chặn thêm mới.

| Mong muốn | Tổ hợp nên dùng |
| --- | --- |
| Thêm member mới, không sửa member cũ | **NX** |
| Chỉ sửa member đã có, bất kể score tăng/giảm | **XX** |
| Thêm member mới và chỉ nâng score của member cũ | **GT** |
| Thêm member mới và chỉ hạ score của member cũ | **LT** |
| Không thêm member mới, chỉ nâng score đã có | **XX GT** |
| Không thêm member mới, chỉ hạ score đã có | **XX LT** |

Không thể dùng **NX GT** hoặc **NX LT** trong cùng một ZADD. Hai ý tưởng đó được biểu diễn rõ ràng bằng NX nếu chỉ muốn tạo mới, hoặc bằng GT/LT nếu muốn tạo mới **và** cập nhật score đã có theo một hướng.

## 5. CH: đếm thay đổi thực tế thay vì chỉ đếm member mới

### 5.1. Sự khác biệt giữa ZADD mặc định và ZADD CH

~~~bash
redis-cli -p 6379 DEL lab:zadd:ch
redis-cli -p 6379 ZADD lab:zadd:ch 10 alice 20 bob
redis-cli -p 6379 ZADD lab:zadd:ch 15 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 18 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 18 alice
redis-cli -p 6379 ZADD lab:zadd:ch CH 25 bob 30 carol
~~~

Giả sử chưa có key, các kết quả lần lượt:

| Lệnh | Integer trả về | Giải thích |
| --- | --- | --- |
| ZADD 10 alice 20 bob | **2** | Thêm hai member mới |
| ZADD 15 alice | **0** | Score alice từ 10 thành 15, nhưng mặc định không đếm cập nhật |
| ZADD CH 18 alice | **1** | Score alice thật sự đổi từ 15 sang 18 |
| ZADD CH 18 alice | **0** | Score alice đã là 18, không đổi |
| ZADD CH 25 bob 30 carol | **2** | bob đổi score 20 → 25; carol là member mới |

**CH = changed**, đếm những member mới **hoặc** member cũ có score đổi. CH **không đếm số byte thay đổi**, không trả rank mới và không khẳng định điều kiện nghiệp vụ tổng thể đã thành công. CH trả 0 khi lệnh không làm thay đổi tập theo tiêu chí này.

### 5.2. CH với NX, XX, GT và LT

~~~text
ZADD key NX CH 10 member     -> 1 nếu thêm mới, 0 nếu member đã có.
ZADD key XX CH 20 member     -> 1 nếu score của member cũ đổi, 0 nếu không.
ZADD key GT CH 30 member     -> 1 nếu thêm mới hoặc nâng điểm thành công.
ZADD key XX LT CH 10 member  -> 1 nếu hạ điểm của member cũ thành công.
~~~

Với nhiều member, kết quả có thể lớn hơn 1. Với XX và **không có CH**, tổng số member mới luôn là **0** kể cả khi score của hàng trăm member đã được cập nhật; đừng dùng giá trị này làm metric “số dòng cập nhật”.

### 5.3. Phân biệt "đã xử lý" và "đã đổi"

Một lệnh có thể được Redis xử lý hoàn chỉnh và trả 0 vì tất cả score đã đúng hoặc điều kiện không đạt. Ví dụ một worker cập nhật lại kỷ lục điểm 120 bằng **ZADD GT CH 120 alice** khi score hiện tại cũng là 120: trả 0 vì không có thay đổi, chứ không phải server lỗi.

Trong pipeline hoặc transaction, phải đọc **kết quả riêng của từng lệnh**. Một Redis Error reply như WRONGTYPE khác về bản chất với Integer 0. Nếu phía Java map CH vào Long, 0 là kết quả dữ liệu thông thường; không ném exception chỉ vì giá trị bằng 0.

## 6. INCR: tăng score và đổi kiểu phản hồi

### 6.1. INCR khác với cách đếm của CH

Khi thêm **INCR**, tham số score được hiểu là **độ tăng** thay vì score tuyệt đối. Redis hoạt động tương tự **ZINCRBY** và chỉ nhận **một cặp amount/member** trong lệnh đó.

~~~bash
redis-cli -p 6379 DEL lab:zadd:incr
redis-cli -p 6379 ZADD lab:zadd:incr 10 alice
redis-cli -p 6379 ZADD lab:zadd:incr INCR 5 alice
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
~~~

ZADD INCR 5 alice trả **score mới là 15** (được biểu diễn qua giao thức như một chuỗi số phù hợp), không trả Integer 0 hoặc 1 như ZADD không có INCR.

Nếu member chưa tồn tại và không có XX, **ZADD ... INCR amount new-member** có thể tạo member với score khởi đầu là amount. Nếu điều kiện NX/XX/GT/LT chặn thao tác, phản hồi **null** thay vì một số lượng thay đổi.

### 6.2. Kết hợp INCR với điều kiện

~~~bash
redis-cli -p 6379 ZADD lab:zadd:incr XX INCR 3 alice
redis-cli -p 6379 ZADD lab:zadd:incr XX INCR 3 missing
redis-cli -p 6379 ZADD lab:zadd:incr NX INCR 7 alice
redis-cli -p 6379 ZADD lab:zadd:incr NX INCR 7 bob
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
redis-cli -p 6379 ZSCORE lab:zadd:incr bob
~~~

Sau khi alice có 15, XX INCR 3 alice thành **18** và trả score mới 18. XX INCR 3 missing không tạo member, trả null. NX INCR 7 alice không thay alice, trả null; NX INCR 7 bob tạo bob với score 7 và trả score mới 7.

Với **GT/LT kết hợp INCR**, điều kiện so sánh trên **score kết quả sau khi cộng**, không phải trên độ tăng mang tên score:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:incr GT INCR -2 alice
redis-cli -p 6379 ZADD lab:zadd:incr LT INCR -2 alice
redis-cli -p 6379 ZSCORE lab:zadd:incr alice
~~~

Alice đang là 18. GT INCR -2 bị chặn vì điểm kết quả 16 không lớn hơn 18, trả null. LT INCR -2 thành công, trả score mới 16. Đây là ví dụ về khả năng so sánh score sau phép tăng, nhưng trong ứng dụng hãy xác định rõ score đang mang ý nghĩa gì để chọn GT/LT hợp lý.

### 6.3. Khi nào dùng ZINCRBY thay cho ZADD INCR?

Nếu chỉ muốn **cộng delta** vào một member và không cần tùy chọn điều kiện của ZADD, lệnh **ZINCRBY key increment member** diễn đạt mục đích rõ ràng hơn. Nếu muốn đồng thời có **XX**, **NX**, **GT** hoặc **LT**, ZADD INCR hỗ trợ kiểm tra theo điều kiện.

Không bao giờ suy ra một giá trị phản hồi 15 từ ZADD INCR nghĩa là “đã sửa 15 thành viên”: đó là **score mới của đúng một member**. Nếu ứng dụng cần số lượng member đã sửa, không dùng INCR như một lệnh đếm CH.

## 7. Ma trận điều kiện ZADD và cách đọc phản hồi

Trước khi triển khai, nên phân biệt rõ **phản hồi mặc định**, **phản hồi CH** và **phản hồi INCR** theo trạng thái member.

Giả sử key ZSet đã có **alice=100**, còn **bob** chưa tồn tại. Tất cả các hàng dưới đây là **tình huống độc lập**, bắt đầu lại từ cùng trạng thái giả định.

| Lệnh thử | Điều kiện đạt? | Thay đổi thực tế | Kết quả dự kiến |
| --- | --- | --- | --- |
| **ZADD key 120 alice** | Không có điều kiện | alice: 100 → 120 | **0** (không có member mới) |
| **ZADD key CH 120 alice** | Không có điều kiện | alice: 100 → 120 | **1** (một member đổi score) |
| **ZADD key CH 100 alice** | Không có điều kiện | Không đổi | **0** |
| **ZADD key NX 120 alice** | Không (alice đã có) | Không đổi | **0** |
| **ZADD key NX 80 bob** | Có (bob chưa có) | Thêm bob=80 | **1** |
| **ZADD key XX 120 alice** | Có (alice đã có) | alice: 100 → 120 | **0** (đếm mặc định) |
| **ZADD key XX CH 120 alice** | Có | alice: 100 → 120 | **1** |
| **ZADD key XX CH 80 bob** | Không (bob chưa có) | Không đổi | **0** |
| **ZADD key GT CH 120 alice** | Có (120 > 100) | alice: 100 → 120 | **1** |
| **ZADD key GT CH 90 alice** | Không (90 không lớn hơn 100) | Không đổi | **0** |
| **ZADD key LT CH 90 alice** | Có (90 < 100) | alice: 100 → 90 | **1** |
| **ZADD key LT CH 120 alice** | Không (120 không nhỏ hơn 100) | Không đổi | **0** |
| **ZADD key GT CH 80 bob** | Có (bob mới) | Thêm bob=80 | **1** |
| **ZADD key XX GT CH 80 bob** | Không (bob mới, XX chặn) | Không đổi | **0** |
| **ZADD key INCR 5 alice** | Có | alice: 100 → 105 | **score mới 105** |
| **ZADD key XX INCR 5 bob** | Không (bob mới) | Không đổi | **null** |

**Cách đọc bảng:** phản hồi Integer 0 của ZADD thường chỉ nói **không có member mới được thêm** (hoặc với CH là không có member nào thay đổi); nó không đại diện cho lỗi. Với INCR, phản hồi là **score kết quả hoặc null**, nên client không được ép nó về cùng một kiểu đếm.

### 7.1. Khi thêm nhiều cặp score/member trong cùng lệnh

Giả sử một lần cập nhật batch:

~~~text
Trước: alice=100, bob=80, carol chưa có.
Lệnh: ZADD leaderboard GT CH 110 alice 70 bob 90 carol
Sau:  alice=110, bob=80, carol=90.
Kết quả: 2.
~~~

Alice tăng điểm và carol mới được thêm, nên CH trả 2. Bob không được hạ điểm vì GT không cho phép, nên không đóng góp vào bộ đếm. Nếu bỏ CH, lệnh trả **1** vì chỉ có carol là member mới.

Từ đây có thể thiết kế metric:

- **added_count:** gọi ZADD không CH nếu chỉ cần đếm member mới.
- **changed_count:** gọi ZADD CH để đếm member mới **và** member có score thực sự đổi.
- **accepted_candidate_count:** không đồng nhất với hai chỉ số trên; cần định nghĩa thêm logic theo ứng dụng, vì một đề xuất giữ nguyên score cũng có thể được xét hợp lệ nhưng không tạo thay đổi.

### 7.2. Cùng score không phải thay đổi

Giả sử alice có score 100. Lệnh **ZADD key CH 100 alice** trả 0. Ngay cả khi phía Java biểu diễn 100.0 thay vì 100, Redis so sánh score số đã lưu; cùng giá trị số thì không tính là member có score mới.

Không dùng CH để tính **số request xử lý thành công**: một request hợp lệ có thể ghi cùng score và trả 0, trong khi một ZADD với nhiều member có thể trả lớn hơn 1 dù chỉ là một request.

## 8. Điểm, thứ hạng và các giá trị số cần thận trọng

### 8.1. Score là số, member là dữ liệu nhận diện

Sorted Set giữ thứ tự **theo score tăng dần**; nhiều lệnh có thể truy vấn ngược để lấy score cao trước.

~~~bash
redis-cli -p 6379 DEL lab:zadd:rank
redis-cli -p 6379 ZADD lab:zadd:rank 100 alice 100 bob 90 carol
redis-cli -p 6379 ZRANGE lab:zadd:rank 0 -1 WITHSCORES
redis-cli -p 6379 ZRANGE lab:zadd:rank 0 -1 REV WITHSCORES
redis-cli -p 6379 ZRANK lab:zadd:rank alice
redis-cli -p 6379 ZREVRANK lab:zadd:rank alice
~~~

**ZRANGE** lấy member theo thứ tự phù hợp với score; **REV** đảo chiều (cú pháp ZRANGE với REV hỗ trợ trên Redis hiện đại). **ZRANK** là vị trí theo thứ tự tăng dần, đánh số từ 0; **ZREVRANK** là vị trí theo thứ tự giảm dần. Rank có thể thay đổi khi điểm của member khác được cập nhật, ngay cả khi score của chính member bạn quan sát không đổi.

Khi **hai member có cùng score**, Redis có quy tắc sắp xếp xác định dựa trên thứ tự từ điển của chuỗi byte member. Vì vậy, score bằng nhau không có nghĩa thứ hạng hoàn toàn ngẫu nhiên, nhưng nếu nghiệp vụ muốn tie-break theo thời gian hoặc một tiêu chí riêng thì phải thiết kế rõ; không nên mặc định ZADD luôn bảo toàn thứ tự ai được thêm trước.

### 8.2. Độ chính xác kép của score

Redis lưu score theo dạng **floating-point double** (IEEE 754). Điều này có các hệ quả:

- Điểm nguyên trong khoảng có thể biểu diễn chính xác của double (chẳng hạn những số nguyên có độ lớn không vượt **2^53**) đáng tin cậy hơn khi dùng để tính score chính xác.
- Những số thập phân như 0.1 không được biểu diễn nhị phân chính xác tuyệt đối; khi cộng dồn có thể xuất hiện sai khác làm tròn.
- Nếu dùng thời gian làm score, nên thống nhất **giây/mili giây** hoặc đơn vị khác và xét miền số có thể biểu diễn chính xác. Unix timestamp mili giây thông thường nằm trong miền số nguyên double chính xác, còn timestamp nano giây hiện nay có thể vượt miền đó.
- Không dùng score double để thay thế mô hình tiền tệ cần tính toán thập phân chính xác. Nếu có thể, dùng số nguyên đại diện đơn vị nhỏ nhất, kiểm soát miền giá trị và cách chuyển đổi.
- **NaN** không phải score hợp lệ cho ZADD; client cần loại bỏ các giá trị đầu vào không hợp lệ, đặc biệt khi tính toán từ dữ liệu chia cho 0 hoặc phép toán bất thường.

GT/LT so sánh **giá trị double được Redis tiếp nhận/lưu**, không so sánh chuỗi chữ người dùng nhập. Những trường hợp score gần nhau có thể trở thành bằng nhau sau làm tròn, khiến **ZADD GT CH** không cập nhật dù hai chuỗi thập phân gốc trông khác nhau.

### 8.3. Score bằng nhau và yêu cầu ổn định thứ hạng

Một bảng xếp hạng có thể yêu cầu “cùng điểm thì người đạt trước được xếp cao hơn”. Redis **không tự ghi thời điểm đạt score cho mỗi member**. Nếu cần tiêu chí phụ, có thể:

1. Giữ timestamp trong một key/cấu trúc dữ liệu riêng và hợp nhất ở tầng ứng dụng.
2. Thiết kế cách mã hóa score kết hợp hai tiêu chí trong phạm vi chính xác double, với giới hạn rõ ràng và kiểm thử cạnh tranh.
3. Dùng một hệ dữ liệu khác nếu truy vấn cần nhiều trường sắp xếp/phân trang phức tạp hơn.

Tránh dùng một công thức “cộng một phần thập phân cực nhỏ để tie-break” không có kiểm chứng: làm tròn double có thể xóa mất phần đó hoặc đổi thứ tự khi quy mô số tăng.

### 8.4. TTL gắn với key Sorted Set

Mặc định **EXPIRE/TTL** áp dụng cho **toàn bộ ZSet key**, không phải từng member. ZADD thêm hoặc cập nhật member trong một key còn tồn tại thường **không tự xóa TTL của key**. Khi ZSet hết hạn hoặc bị xóa/evict, toàn bộ member biến mất; lần ZADD tiếp theo không có XX có thể tạo ZSet mới.

~~~bash
redis-cli -p 6379 DEL lab:zadd:ttl
redis-cli -p 6379 ZADD lab:zadd:ttl 10 alice
redis-cli -p 6379 EXPIRE lab:zadd:ttl 120
redis-cli -p 6379 ZADD lab:zadd:ttl GT CH 20 alice
redis-cli -p 6379 TTL lab:zadd:ttl
~~~

TTL vẫn đang giảm nếu key chưa hết hạn. Nếu tạo key mới bằng ZADD mà ứng dụng cần TTL ngay, phải có chiến lược khởi tạo và đặt hạn dùng nguyên tử phù hợp, tránh cửa sổ crash giữa **ZADD** và **EXPIRE** khi TTL là yêu cầu bắt buộc.

## 9. Cạnh tranh giữa các client và giới hạn của điều kiện ZADD

### 9.1. GT giúp bảo toàn điểm cao nhất trên một primary

Giả sử alice đang có score 100; hai worker đề xuất 110 và 130:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis primary
    participant B as Worker B
    A->>R: ZADD board GT CH 110 alice
    R-->>A: 1
    B->>R: ZADD board GT CH 130 alice
    R-->>B: 1
    Note over R: Score cuối = 130
~~~

Nếu hai lệnh chạy theo thứ tự ngược lại, worker B ghi 130 trước; lệnh GT 110 sau sẽ không ghi và trả 0. Trong cả hai trường hợp, điểm cuối là **130** trên primary đó, nếu mọi writer đều tuân thủ quy tắc GT và không có xóa, hết hạn hoặc ghi đè từ đường khác.

**Điều kiện và ghi của một ZADD được Redis xử lý nguyên tử ở mức một lệnh.** Không cần chuỗi ZSCORE → so sánh trong Java → ZADD để giữ kỷ lục cao nhất; chuỗi đó có race condition giữa thời điểm đọc và ghi.

### 9.2. LT giữ mốc tốt nhất khi càng nhỏ càng tốt

Giả sử score lưu **thời gian hoàn tất tính bằng mili giây**, càng ít càng tốt. Hai worker có kết quả 190 và 175 cho cùng member:

~~~text
ZADD best-times LT 190 alice
ZADD best-times LT 175 alice
~~~

LT cho phép tạo member mới và chỉ hạ score khi thời gian mới ngắn hơn. Kết quả cuối là **175** nếu không có thao tác khác phá quy tắc. Nếu muốn người tham gia phải được đăng ký trước, dùng **XX LT** và xử lý member thiếu như một lỗi nghiệp vụ riêng.

### 9.3. Khi chỉ muốn cập nhật nếu score cũ bằng một giá trị cụ thể

GT/LT chỉ so sánh **hướng thay đổi** của score, không phải kiểm tra **score đang đúng bằng giá trị mà client đã đọc**. Ví dụ một workflow muốn chuyển trạng thái “đã lên lịch lúc 10:00” sang “11:00” chỉ khi lịch chưa bị worker khác đổi: chỉ dùng XX/GT/LT không thể bảo vệ expected score.

Khi đó cân nhắc **WATCH/MULTI/EXEC** hoặc một Lua script thực hiện ZSCORE, so sánh expected, rồi ZADD trong cùng một thao tác nguyên tử. Ví dụ script dưới đây chỉ cập nhật member nếu score cũ khớp **dạng chuỗi số chuẩn hóa** mà Redis trả về:

~~~lua
-- KEYS[1]: Sorted Set key
-- ARGV[1]: member
-- ARGV[2]: expected score đã đọc từ ZSCORE
-- ARGV[3]: new score hợp lệ
local old = redis.call('ZSCORE', KEYS[1], ARGV[1])
if not old then return 0 end
if old ~= ARGV[2] then return 0 end
redis.call('ZADD', KEYS[1], ARGV[3], ARGV[1])
return 1
~~~

Đây chỉ là minh họa CAS. Trong production cần kiểm tra **new score là số hợp lệ** trước khi ghi, chuẩn hóa cách biểu diễn expected score hoặc dùng chính sách so sánh số với miền giá trị rõ ràng, kiểm tra kiểu key, và quyết định trường hợp thiếu member có được phép tạo hay không. Script chạy nguyên tử đối với lệnh khác trên cùng instance, nhưng nếu thao tác phức tạp có lỗi sau khi đã ghi, Redis không tự rollback các lệnh script trước lỗi.

### 9.4. Vì sao conditional ZADD chưa bảo đảm cập nhật bền vững?

GT, LT, NX, XX bảo vệ điều kiện **trên một Redis primary ở thời điểm lệnh được xử lý**. Redis replication thường bất đồng bộ; một lệnh đã được primary xác nhận vẫn có thể chưa đến replica trước failover. TTL, eviction hoặc DEL có thể xóa key; khi key được tạo lại, lịch sử score cũ không còn để so sánh.

Nếu ứng dụng dùng Sorted Set làm **cache bảng xếp hạng** từ dữ liệu đã có trong database nguồn, rủi ro này có thể xử lý bằng rebuild. Nếu Redis là nguồn duy nhất cho một sự kiện quan trọng, phải đánh giá persistence, backup, cơ chế xác nhận, RPO/RTO và tính lặp lại của nghiệp vụ. Một lựa chọn ZADD GT không tự tạo ra lịch sử bất biến hay commit bền vững.

## 10. Ví dụ nghiệp vụ: chọn đúng tập tùy chọn

| Nhu cầu | Cách dùng | Lý do |
| --- | --- | --- |
| Đăng ký điểm ban đầu, không ghi đè | **ZADD rank NX initial member** | Chỉ thêm member mới |
| Nạp lại điểm cho thành viên đã đăng ký | **ZADD rank XX score member** | Không tạo thành viên mới ngoài danh sách |
| Giữ điểm cao nhất | **ZADD rank GT CH score member** | Member mới được thêm, member cũ chỉ tăng; CH cho biết có đổi |
| Chỉ nâng điểm người đã có | **ZADD rank XX GT CH score member** | XX chặn thêm người chưa đăng ký |
| Giữ thời gian tốt nhất (nhỏ nhất) | **ZADD times LT CH duration member** | Chỉ hạ score khi tốt hơn |
| Đẩy deadline sớm hơn, không thêm job | **ZADD schedule XX LT CH deadline jobId** | Tránh tạo job mới do update muộn |
| Đếm số member mới trong batch | **ZADD rank NX ...** | Phản hồi mặc định là số member mới |
| Đếm số member thay score trong batch | **ZADD rank CH ...** | Phản hồi gồm thêm mới và sửa score |
| Cộng điểm thưởng vào một member | **ZINCRBY** hoặc **ZADD INCR** | Tránh đọc-score-cộng-ghi ở Java |
| Chỉ cộng điểm nếu member đã tồn tại | **ZADD rank XX INCR delta member** | Phản hồi score mới/null |

### 10.1. Lịch tác vụ: tại sao GT hay LT phụ thuộc quy ước?

Một Sorted Set lập lịch thường lưu score bằng **Unix timestamp**: score nhỏ hơn đại diện cho thời điểm sớm hơn. Nếu chỉ muốn đẩy một job **sớm hơn**, dùng **LT**. Nếu chỉ muốn dời nó **muộn hơn**, dùng **GT**. Nhưng nếu nghiệp vụ cho phép dời theo cả hai chiều, chỉ dùng **XX** mà không có GT/LT.

Thời điểm lịch được biểu diễn bằng score không chứng minh job đã chạy. Việc consumer lấy job và xóa khỏi ZSet, ghi trạng thái thực thi hoặc xử lý retry là một giao thức riêng; không nên suy ra ZADD XX cập nhật deadline sẽ có tính exactly-once cho worker.

### 10.2. Xếp hạng theo điểm cao và theo thời gian

Một leaderboard dùng điểm cao nhất nên có cùng quy ước GT cho tất cả writer. Một bảng “thời gian nhanh nhất” dùng LT. Nếu bạn cố dùng một Sorted Set cho cả hai mục tiêu nhưng có writer dùng GT, writer khác dùng LT, score có thể dao động và không còn tính chất đơn điệu.

Đặt tên key và mô tả domain rõ ràng:

~~~text
game:season:2026:highest-score   -> GT
race:2026:fastest-time-ms        -> LT
jobs:reminder:due-at-ms          -> XX/GT/LT tùy quy tắc đổi lịch
~~~

Với điểm cần khấu trừ hoặc hoàn tác, **GT** có thể không phù hợp vì chặn giảm điểm. Khi đó nên tính điểm chính xác ở một nguồn dữ liệu có thẩm quyền rồi dùng ZADD bình thường hoặc CAS, thay vì cố ép nghiệp vụ qua GT.

## 11. Java Lettuce: đọc đúng kiểu trả về khi cập nhật score

Ứng dụng Java nên dùng Redis client đã hỗ trợ Sorted Set và các tùy chọn của phiên bản Redis đang triển khai. Ví dụ dưới đây dùng **Lettuce**, kết nối vào Redis lab tại **127.0.0.1:6379**, minh họa **ZAddArgs** và sự khác biệt giữa **số member** với **score**. Cần khai báo dependency Lettuce phù hợp trong dự án; khi dùng GT/LT, server phải hỗ trợ các tùy chọn này.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ZAddArgs;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class ConditionalZAddDemo {
    private ConditionalZAddDemo() {}

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        String key = "lab:java:zadd:leaders";

        try (StatefulRedisConnection<String, String> conn = client.connect()) {
            RedisCommands<String, String> redis = conn.sync();
            redis.del(key);

            // NX: chỉ thêm alice nếu chưa có.
            Long created = redis.zadd(
                    key, ZAddArgs.Builder.nx(), 100.0, "alice");

            // Không sửa alice đã có: trả 0.
            Long blocked = redis.zadd(
                    key, ZAddArgs.Builder.nx(), 150.0, "alice");

            // XX + CH: cập nhật score của member hiện có và đếm thay đổi.
            Long updated = redis.zadd(
                    key, ZAddArgs.Builder.xx().ch(), 120.0, "alice");

            // GT + CH: chỉ nâng điểm khi score đề xuất cao hơn.
            Long improved = redis.zadd(
                    key, ZAddArgs.Builder.gt().ch(), 130.0, "alice");
            Long notImproved = redis.zadd(
                    key, ZAddArgs.Builder.gt().ch(), 125.0, "alice");

            // ZINCRBY trả score mới, không phải số member thay đổi.
            Double afterBonus = redis.zincrby(key, 5.0, "alice");
            Double current = redis.zscore(key, "alice");

            System.out.println("created = " + created);       // 1
            System.out.println("blocked = " + blocked);       // 0
            System.out.println("updated = " + updated);       // 1
            System.out.println("improved = " + improved);     // 1
            System.out.println("notImproved = " + notImproved);// 0
            System.out.println("afterBonus = " + afterBonus); // 135.0
            System.out.println("current = " + current);       // 135.0

            redis.del(key); // Dọn key chỉ trong môi trường lab.
        } finally {
            client.shutdown();
        }
    }
}
~~~

Những điều cần phân biệt trong Java:

| API | Kiểu kết quả điển hình | Diễn giải |
| --- | --- | --- |
| **zadd(key, score, member)** | Long | Số member mới, 0 nếu chỉ cập nhật score member cũ |
| **zadd(key, args, score, member)** | Long | Số member mới hoặc số thay đổi nếu args chứa CH |
| **zscore(key, member)** | Double hoặc null | Score của member, null khi không có |
| **zincrby(key, delta, member)** | Double | Score mới sau khi tăng |
| **zcard(key)** | Long | Tổng số member hiện có |
| **zrank(key, member)** | Long hoặc null | Vị trí theo score tăng dần, từ 0 |

Trong ví dụ, **created/updated/improved** là các bộ đếm phản hồi của ZADD, còn **afterBonus/current** là điểm số. Nếu dùng **ZADD INCR** qua API tương ứng của một phiên bản Lettuce, cần kiểm tra phản hồi **score mới hoặc null**, không ép nó thành Long chỉ vì những lời gọi ZADD khác trả Long.

Các overload và tên builder của Lettuce có thể thay đổi giữa các major version. Khi tích hợp trong dự án thực, đối chiếu với API/JavaDoc đúng phiên bản dependency đang khóa, đặc biệt nếu dùng một phiên bản client cũ chưa hỗ trợ GT/LT.

### 11.1. Phân biệt null hợp lệ và exception

**ZSCORE trả null** là một tình huống member vắng mặt. **ZADD INCR với điều kiện không đạt cũng có thể trả null**, nhưng nó có nghĩa là không cập nhật score. Ngược lại, lỗi sai kiểu Redis key, lệnh không được hỗ trợ, permission bị từ chối hoặc timeout thường xuất hiện dưới dạng exception tại client.

Không nên viết code kiểu “nếu giá trị phản hồi bằng 0 thì ném RedisException”. ZADD CH trả 0 là kết quả bình thường khi điểm không tăng, và có thể chính là điều mong muốn của thuật toán giữ kỷ lục.

### 11.2. Khi có nhiều worker Java cập nhật cùng member

Nếu mọi worker đều dùng **ZADD GT**, Redis giúp bảo đảm score của member không giảm **trên cùng primary hiện tại**. Client không cần giữ một lock trong Java cho riêng việc so sánh score tăng dần. Tuy nhiên, phần nghiệp vụ khác như ghi log sự kiện, cập nhật database nguồn hay gửi thông báo “đã đạt kỷ lục mới” cần thiết kế idempotency/transaction thích hợp.

Ví dụ CH trả 1 cho một cập nhật thành công không có nghĩa sự kiện bên ngoài sẽ được xử lý exactly-once. Timeout có thể xảy ra sau khi ZADD đã chạy, và retry có thể trả 0 vì score mới đã được lưu. Nếu logic chỉ gửi thông báo khi CH=1, một phản hồi bị mất có thể làm bỏ qua thông báo. Cần cơ chế ghi nhận sự kiện hoặc đồng bộ với nguồn dữ liệu có thẩm quyền nếu thông báo đó là yêu cầu quan trọng.

## 12. Thực hành kiểm chứng NX, XX, GT, LT, CH và INCR

Các bước dưới đây thực hiện trên **Redis lab** tại cổng **6379**, chỉ thao tác với key có tiền tố **lab:zadd:**. Nên chạy lần lượt trên một Redis instance dành cho học tập. Một số tùy chọn như GT/LT hoặc ZRANGE REV cần Redis đủ mới.

### Bước 1 — Xác nhận score và thứ tự

~~~bash
redis-cli -p 6379 DEL lab:zadd:lesson
redis-cli -p 6379 ZADD lab:zadd:lesson 70 alice 90 bob
redis-cli -p 6379 ZCARD lab:zadd:lesson
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

Kỳ vọng ZADD trả **2**, ZCARD trả **2**. ZRANGE trả alice với score 70 rồi bob với score 90. Thứ tự hiển thị của redis-cli có thể khác chế độ raw/RESP, nhưng dữ liệu theo score không đổi.

### Bước 2 — NX và XX

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson NX 100 alice
redis-cli -p 6379 ZADD lab:zadd:lesson NX 50 carol
redis-cli -p 6379 ZADD lab:zadd:lesson XX 110 bob
redis-cli -p 6379 ZADD lab:zadd:lesson XX 40 dave
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

Kỳ vọng:

- NX 100 alice → **0**; alice vẫn 70.
- NX 50 carol → **1**; thêm carol.
- XX 110 bob → **0**; bob cập nhật lên 110, nhưng không thêm member mới.
- XX 40 dave → **0**; dave không được thêm.
- ZRange theo thứ tự tăng dần: carol 50, alice 70, bob 110.

### Bước 3 — CH làm hiện số member cập nhật

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson CH 80 alice
redis-cli -p 6379 ZADD lab:zadd:lesson CH 80 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX CH 120 bob
redis-cli -p 6379 ZSCORE lab:zadd:lesson bob
~~~

Lần đầu trả **1** vì alice đổi 70 → 80. Lần hai trả **0** vì alice vẫn 80. XX CH 120 bob trả **1** vì bob đổi 110 → 120; ZSCORE bob trả **120**.

### Bước 4 — GT và LT chặn cập nhật sai hướng

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 60 alice
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 100 alice
redis-cli -p 6379 ZADD lab:zadd:lesson LT CH 110 alice
redis-cli -p 6379 ZADD lab:zadd:lesson LT CH 75 alice
redis-cli -p 6379 ZSCORE lab:zadd:lesson alice
~~~

Alice bắt đầu bước này ở 80:

1. GT 60 → **0**; điểm 80 giữ nguyên.
2. GT 100 → **1**; điểm thành 100.
3. LT 110 → **0**; điểm 100 giữ nguyên.
4. LT 75 → **1**; điểm thành 75.
5. ZSCORE xác nhận score cuối là **75**.

### Bước 5 — GT với member mới và XX GT

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 1 erin
redis-cli -p 6379 ZADD lab:zadd:lesson XX GT CH 2 frank
redis-cli -p 6379 ZSCORE lab:zadd:lesson erin
redis-cli -p 6379 ZSCORE lab:zadd:lesson frank
~~~

Erin là member mới nên GT CH thêm với score **1**, trả 1. Frank cũng chưa có nhưng XX cấm thêm, nên XX GT CH trả 0 và ZSCORE frank là null. GT không so score của erin với những member khác.

### Bước 6 — INCR trả score thay vì số đếm

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson INCR 5 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX INCR 3 alice
redis-cli -p 6379 ZADD lab:zadd:lesson XX INCR 3 missing
redis-cli -p 6379 ZADD lab:zadd:lesson NX INCR 3 alice
redis-cli -p 6379 ZSCORE lab:zadd:lesson alice
~~~

Alice bắt đầu bước này ở 75. INCR 5 trả **80**; XX INCR 3 trả **83**. XX INCR missing và NX INCR alice đều trả null vì điều kiện không đạt. ZSCORE alice cuối cùng là **83**.

### Bước 7 — Lệnh nhiều member và số thay đổi

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson GT CH 100 alice 130 bob 25 george
redis-cli -p 6379 ZRANGE lab:zadd:lesson 0 -1 WITHSCORES
~~~

Ở cuối bước 6, alice=83 và bob=120. Lệnh GT CH trên cập nhật alice lên 100, bob lên 130 và thêm george=25: **ba member thay đổi**, nên phản hồi là **3**. Bỏ CH trong một ví dụ tương đương sẽ chỉ trả **1** do george là member mới.

### Bước 8 — Lỗi tùy chọn không hợp lệ

Trên cùng Redis lab, thử:

~~~bash
redis-cli -p 6379 ZADD lab:zadd:lesson NX XX 10 alice
redis-cli -p 6379 ZADD lab:zadd:lesson GT LT 10 alice
redis-cli -p 6379 ZADD lab:zadd:lesson NX GT 10 alice
~~~

Ba tổ hợp này **không hợp lệ**; Redis phải từ chối thay vì xem lệnh là thao tác cập nhật hợp lệ có phản hồi 0. Lỗi cú pháp và lỗi điều kiện không đạt là hai trường hợp khác nhau.

### Bước 9 — Xóa dữ liệu của bài

~~~bash
redis-cli -p 6379 DEL lab:zadd:lesson lab:zadd:basic lab:zadd:nx lab:zadd:xx
redis-cli -p 6379 DEL lab:zadd:batch lab:zadd:gt lab:zadd:lt lab:zadd:ch
redis-cli -p 6379 DEL lab:zadd:incr lab:zadd:rank lab:zadd:ttl
~~~

DEL trả số key bị xóa thực tế. Chỉ xóa các key lab do bạn tự tạo; không dùng FLUSHDB hoặc FLUSHALL để dọn một bài thực hành.

## 13. Lỗi thường gặp, độ phức tạp và tác động của Redis Cluster

### 13.1. Phân biệt kết quả 0/null với lỗi Redis

| Kết quả hoặc tình huống | Bản chất | Cách xử lý phù hợp |
| --- | --- | --- |
| **ZADD không CH trả 0** | Không có member mới được thêm | Có thể score member cũ đã thay đổi; đừng coi là lỗi |
| **ZADD CH trả 0** | Không có member mới hoặc đổi score | Có thể do cùng score hay điều kiện chặn; kết quả hợp lệ |
| **ZADD INCR trả null** | Điều kiện chặn phép tăng | Không cập nhật; phân biệt với số 0 là score hợp lệ |
| **ZSCORE trả null** | Member/key không có | Nhánh dữ liệu thông thường |
| **ERR syntax error** | Tổ hợp NX/XX/GT/LT sai hoặc cú pháp không đúng | Sửa code và kiểm tra phiên bản Redis; không retry mù |
| **ERR wrong number of arguments** | Thiếu cặp score/member hoặc INCR nhận quá một cặp | Sửa request |
| **ERR value is not a valid float** | Score không phân tích được hoặc giá trị NaN không hợp lệ | Kiểm tra đầu vào, đơn vị và kết quả tính toán |
| **WRONGTYPE** | Key đang lưu String/Hash/List thay vì Sorted Set | Sửa schema/naming, không ghi đè tùy tiện |
| **NOAUTH / NOPERM** | Kết nối chưa xác thực hoặc không đủ ACL | Kiểm tra user/quyền, không mở rộng quá mức |
| **OOM** | Redis từ chối ghi do chính sách/tình trạng bộ nhớ | Kiểm tra maxmemory, eviction, kích thước dữ liệu |
| **READONLY** | Ghi vào replica chỉ đọc | Tìm lại primary/master phù hợp |
| **MOVED / ASK** | Cluster yêu cầu chuyển hướng slot | Dùng cluster-aware client để cập nhật định tuyến |
| **Timeout / mất kết nối** | Chưa nhận được phản hồi hoàn chỉnh | Lệnh có thể đã chạy; xét idempotency trước retry |

Nếu gửi ZADD trên key trước đó là một String, Redis báo **WRONGTYPE**, không tự đổi key thành Sorted Set. Nếu key **chưa tồn tại**, ZADD có thể tự tạo Sorted Set mới khi điều kiện cho phép; sự khác biệt này cần được tính trong thiết kế key.

### 13.2. Retry sau timeout: khác biệt giữa GT và INCR

Giả sử client gửi:

~~~text
ZADD board GT CH 120 alice
~~~

Lệnh thành công nhưng phản hồi bị mất. Khi retry cùng **score tuyệt đối 120**:

- Nếu alice đã đạt 120 và không có thay đổi phá quy tắc, GT CH lần hai trả **0**, không cộng thêm 120 điểm. Tác động cập nhật score có tính lặp lại an toàn trong tình huống này.
- Nếu nghiệp vụ dùng **CH=1 để gửi một sự kiện**, lần retry CH=0 có thể làm ứng dụng bỏ sót thông báo rằng điểm đã được nâng trong lần trước.

Với:

~~~text
ZADD board INCR 5 alice
~~~

retry có thể **cộng 5 lần thứ hai**, gây sai điểm. Khi một thao tác tăng điểm đại diện cho sự kiện nghiệp vụ, ứng dụng cần **request ID**, bảng sự kiện đã xử lý hoặc cơ chế xác nhận tương đương. Chỉ tăng score nguyên tử ở Redis không tạo bảo đảm exactly-once cho yêu cầu từ hệ thống ngoài.

Ngay cả với **ZADD XX score member**, retry score tuyệt đối có thể ghi đè cập nhật mới hơn từ client khác, và với GT/LT một score đề xuất đã cũ có thể bị chặn bởi điểm mới. Phải chọn chiến lược retry dựa trên cách score được định nghĩa, không dựa đơn thuần vào tên ZADD.

### 13.3. Độ phức tạp và vùng dữ liệu lớn

ZADD thông thường có chi phí khoảng **O(log N) cho mỗi member**, với N là số member của Sorted Set; cập nhật M member trong một lệnh có thể tốn khoảng **O(M log N)**. Một batch rất lớn làm tăng thời gian CPU của một lời gọi và có thể ảnh hưởng độ trễ p95/p99 của client khác.

Những nguyên tắc thực tế:

- Giới hạn batch theo số member và tổng byte gửi; dùng pipeline/batching hợp lý khi cần nhiều lệnh nhỏ.
- Không dùng một ZSet khổng lồ như cấu trúc chung cho mọi tenant khi một số tenant nhận lượng truy cập quá lớn; một Redis key thuộc một master trong Cluster.
- **ZRANGE** có thể trả lượng dữ liệu lớn nếu lấy toàn bộ bằng **0 -1 WITHSCORES**. Trong ứng dụng cần phân trang, sử dụng khoảng rank/score giới hạn, đồng thời hiểu thứ hạng có thể đổi khi score được cập nhật.
- **ZSCAN** có thể dùng khi cần duyệt tập lớn theo từng đợt; nó không cung cấp kết quả có thứ tự rank và không tạo snapshot bất biến khi dữ liệu đang sửa.
- Đo **ZCARD**, **MEMORY USAGE**, **INFO commandstats**, **SLOWLOG** và độ trễ phía Java theo tải thực tế; số member không phản ánh đầy đủ kích thước value hoặc mức độ nóng của key.

### 13.4. Redis Cluster định tuyến theo key Sorted Set

Một lệnh **ZADD** chỉ nhắm đến **một Redis key**, nên các member trong cùng ZSet không có hash slot riêng. Tất cả member của một bảng xếp hạng như **game:season:2026:leaders** nằm trên cùng một master đang sở hữu slot của key ấy. Hash tag như **game:{season-2026}:leaders** hữu ích khi một transaction hoặc script phải thao tác cùng một slot với những key liên quan khác.

~~~text
game:{season-2026}:leaders  -> một ZSet trên một slot
game:{season-2026}:meta     -> key khác, cùng slot nhờ hash tag
game:{season-2027}:leaders  -> có thể trên slot/master khác
~~~

Cluster-aware client phải xử lý topology, MOVED/ASK khi chủ sở hữu slot thay đổi. **ZADD GT/LT không phải giao thức đồng thuận xuyên shard**, và một ZSet cực nóng không được tự chia cho nhiều master chỉ nhờ tăng số node. Nếu cần phân tải bảng xếp hạng rất lớn, thiết kế nhiều partition theo phạm vi nghiệp vụ rồi hợp nhất kết quả với những đánh đổi về thứ tự và nguyên tử.

Vì ZADD chỉ có **một Redis key**, nó không gây lỗi **CROSSSLOT** chỉ vì cập nhật nhiều member trong cùng lệnh. Nhưng khi một transaction hoặc Lua script cần thao tác thêm **key khác**, những key đó vẫn phải thỏa yêu cầu cùng slot của Redis Cluster. Trong Java Lettuce, kết nối vào Cluster cần **RedisClusterClient** để học topology và định tuyến lệnh; ví dụ RedisClient standalone ở phần trước chỉ dành cho một Redis instance lab.

## 14. Checklist lựa chọn ZADD và tự kiểm tra

### 14.1. Trước khi triển khai

| Câu hỏi | Quy tắc quyết định |
| --- | --- |
| Member mới có được thêm không? | Dùng **XX** nếu chỉ cho phép sửa member đã có; **NX** nếu chỉ muốn tạo |
| Score có được tăng hoặc giảm tự do không? | Dùng ZADD thường nếu cho phép cả hai chiều |
| Có phải chỉ giữ score lớn nhất? | Dùng **GT**, hoặc **XX GT** nếu không muốn thêm member |
| Có phải chỉ giữ score nhỏ nhất? | Dùng **LT**, hoặc **XX LT** nếu không muốn thêm member |
| Cần đếm số member **mới**? | Phản hồi mặc định của ZADD không INCR |
| Cần đếm số member **có score thực sự thay đổi**? | **ZADD CH** |
| Cần biết score mới sau cộng delta? | **ZADD INCR** hoặc **ZINCRBY** |
| Có cần so sánh expected score/version trước ghi? | WATCH/MULTI/EXEC hoặc Lua CAS, không chỉ NX/XX/GT/LT |
| Có cần TTL? | Đặt thời hạn cho **key** theo chính sách lifecycle |
| Có thể retry sau timeout không? | Phân biệt score tuyệt đối với delta INCR; xác định idempotency |
| Có chạy Redis Cluster không? | Dùng cluster-aware client; một ZSet vẫn thuộc một slot |
| Điểm có giới hạn số/độ chính xác không? | Kiểm soát số double, NaN, thập phân và miền số nguyên |

### 14.2. Những nhầm lẫn thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “ZADD trả 0 nghĩa là không có cập nhật.” | Mặc định ZADD chỉ đếm member mới; score member cũ có thể đã đổi. |
| “CH trả số lệnh đã chạy thành công.” | CH trả số member mới hoặc có score đổi, không phải số request. |
| “NX kiểm tra Redis key chưa tồn tại.” | NX của ZADD xét **member** chưa tồn tại trong Sorted Set. |
| “XX GT cho phép thêm người mới với score lớn.” | XX chặn member mới; GT chỉ ràng buộc hướng score của member đã có. |
| “GT chỉ thêm nếu score lớn hơn tất cả member khác.” | GT so với **score cũ của chính member đó**. |
| “GT/LT không bao giờ thêm member.” | Chúng thêm member mới trừ khi có XX. |
| “NX GT là cách vừa tạo mới vừa tăng score.” | NX và GT không được kết hợp. GT đã cho phép thêm mới nếu không dùng XX. |
| “INCR trả Integer là số member được thay đổi.” | INCR trả score mới hoặc null khi điều kiện không đạt. |
| “Cùng score có nghĩa thứ tự member ngẫu nhiên.” | Redis dùng thứ tự xác định theo member khi score bằng nhau. |
| “Một ZSet trong Cluster phân bố member trên nhiều node.” | Một Redis key thuộc một hash slot; member không có slot riêng. |
| “ZADD GT giúp ngăn mọi mất dữ liệu khi failover.” | Replication thường bất đồng bộ; vẫn có thể mất ghi cuối cùng. |

### 14.3. Câu hỏi tự kiểm tra

1. Một ZSet có alice=10. Lệnh **ZADD board 20 alice** trả số mấy và score của alice sau lệnh là bao nhiêu?
2. Thay bằng **ZADD board CH 20 alice**, kết quả thay đổi thế nào?
3. **ZADD board NX 15 alice** có ghi không nếu alice đã tồn tại? Điều kiện này khác **SET key value NX** thế nào?
4. **ZADD board XX 5 bob** có tạo bob khi bob chưa tồn tại không?
5. Nếu alice=100, **ZADD board GT CH 90 alice** và **ZADD board LT CH 90 alice** khác nhau thế nào?
6. **ZADD board GT 5 carol** có thêm carol khi score lớn nhất của ZSet đã là 100 không?
7. **ZADD board XX GT CH 120 alice** và **ZADD board XX GT 120 alice** khác nhau về **giá trị trả về** như thế nào khi alice từ 100 lên 120?
8. Với alice=10, **ZADD board INCR 5 alice** trả 1, 0 hay score 15?
9. Vì sao không nên retry vô điều kiện **ZADD INCR** sau timeout?
10. Một batch với alice tăng điểm và bob được thêm mới sẽ trả mấy nếu dùng CH? Nếu không dùng CH thì sao?
11. Tại sao không nên dùng score double để lưu phép tính tiền cần chính xác đến từng đơn vị nhỏ nhất mà không có quy tắc chuyển đổi?
12. Redis Cluster có tự chia một Sorted Set thành nhiều shard khi bảng xếp hạng quá lớn không?

**Gợi ý:** (1) trả 0 nhưng score thành 20; (2) CH trả 1; (3) không, ZADD NX xét member, SET NX xét key; (4) không; (5) GT chặn, LT cho cập nhật và CH trả 1; (6) có, vì carol mới; (7) có CH trả 1, không CH trả 0; (8) trả score 15; (9) delta có thể cộng hai lần; (10) CH trả 2, mặc định trả 1; (11) có sai số dấu phẩy động/giới hạn chính xác; (12) không, một key thuộc một slot.

Nắm vững ZADD là phân biệt **quy tắc ghi** với **quy tắc đếm kết quả**. NX/XX kiểm soát member đã có hay chưa; GT/LT kiểm soát hướng thay đổi score; CH cho biết bao nhiêu member thực sự được thêm hoặc đổi điểm; INCR trả score sau khi cộng. Khi dùng Sorted Set trong ứng dụng Java có nhiều worker, hãy kết hợp những tùy chọn này với việc kiểm soát kiểu số, TTL, timeout/retry và giám sát tải Redis để giữ đúng ngữ nghĩa nghiệp vụ.
