# ZUNION, ZINTER, ZDIFF và kết hợp tập có trọng số

## 1. Khi một bảng xếp hạng không còn đủ để trả lời câu hỏi nghiệp vụ

Redis **Sorted Set (ZSet)** là tập hợp các *member* duy nhất, mỗi member gắn với một **score**. Redis tổ chức member theo thứ tự score tăng dần; nếu hai score bằng nhau, Redis dùng thứ tự từ điển theo byte của member để xác định vị trí. ZSet đặc biệt phù hợp cho bảng xếp hạng, điểm hoạt động, phân loại đối tượng có trọng số, lịch ưu tiên và danh sách xét điều kiện.

Khi ứng dụng có **nhiều ZSet**, các phép toán tập hợp là cách khai thác sức mạnh của Redis mà không phải tải hết dữ liệu về ứng dụng Java:

- **`ZUNION`**: gom những member xuất hiện ở *ít nhất một* tập đầu vào; kết hợp score cho member trùng nhau.
- **`ZINTER`**: chỉ giữ những member xuất hiện ở *mọi* tập đầu vào; kết hợp score theo quy tắc đã chọn.
- **`ZDIFF`**: giữ những member thuộc tập **đầu tiên** nhưng không thuộc những tập còn lại; score lấy từ tập đầu tiên.
- **`WEIGHTS`** và **`AGGREGATE`**: quy định cách nhân và tổng hợp score khi tính hợp/giao; chẳng hạn điểm bài kiểm tra quan trọng gấp đôi điểm dự án.

Ví dụ hệ thống học trực tuyến lưu điểm bài kiểm tra và điểm dự án:

~~~text
quiz-score    = {alice: 10, bob: 5, cara: 7}
project-score = {alice:  3, bob:12, diana:9}
~~~

Câu hỏi có thể là:

1. Ai có điểm ở ít nhất một hoạt động và **tổng điểm** bao nhiêu?
2. Ai đã tham gia **cả hai** hoạt động?
3. Ai có điểm bài kiểm tra nhưng **chưa có** điểm dự án?
4. Nếu điểm quiz có hệ số **2**, dự án hệ số **3**, bảng xếp hạng thay đổi ra sao?

Redis có thể trả lời cả bốn câu hỏi bằng các lệnh ZSet, thay vì `ZRANGE` từng tập, hợp nhất ở JVM rồi ghi lại.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích chính xác sự khác biệt giữa hợp, giao và hiệu của ZSet.
2. Đọc và sử dụng cú pháp `ZUNION`, `ZINTER`, `ZDIFF` và ba lệnh `*STORE` tương ứng.
3. Tính thủ công score khi dùng `WEIGHTS` và `AGGREGATE SUM/MIN/MAX`.
4. Phân biệt kết quả *đọc tạm thời* với kết quả được ghi vào một khóa đích.
5. Xử lý trường hợp tập rỗng, member trùng nhau, lỗi kiểu và key ở khác hash slot.
6. Áp dụng vào xếp hạng có trọng số, cohort, lọc ứng viên, Java Lettuce và chẩn đoán hiệu năng.

## 2. Ôn tập ZSet: member là duy nhất, score có thể trùng

Tạo các ZSet dùng xuyên suốt:

~~~redis
ZADD lab:z:quiz 10 alice 5 bob 7 cara
ZADD lab:z:project 3 alice 12 bob 9 diana
~~~

Một số lệnh nền tảng:

~~~redis
ZCARD lab:z:quiz
# (integer) 3

ZSCORE lab:z:quiz alice
# "10"

ZSCORE lab:z:quiz diana
# (nil) - diana không có trong quiz

ZMSCORE lab:z:quiz alice bob diana
# Lần lượt có score 10, 5 và nil

ZRANGE lab:z:quiz 0 -1 WITHSCORES
# bob 5, cara 7, alice 10 (hiển thị theo cặp member-score)
~~~

Với ZSet:

- Một member xuất hiện **tối đa một lần** trong mỗi khóa. `ZADD` cùng member với score mới thông thường cập nhật score chứ không tạo bản sao.
- Hai member khác nhau **được phép có cùng score**. Đây là lý do không nên dùng mỗi score làm khóa định danh.
- Thứ tự dùng cho xếp hạng dựa trên **score** (và member khi hòa điểm), không dựa trên thời điểm gọi `ZADD`.
- `TYPE lab:z:quiz` trả `zset`. Nếu khóa đang là String/Hash/List, các lệnh chỉ chấp nhận ZSet có thể trả `WRONGTYPE`.
- Score được Redis lưu dưới dạng số thực **double**; không phải bất kỳ số thập phân nào cũng có thể biểu diễn chính xác tuyệt đối.

### Thứ tự của member và phép toán tập hợp là hai khái niệm

Để biết một member có thuộc tập hay không, xét membership. Để biết kết quả được xếp hạng ra sao, xét score **sau khi tổng hợp**. Ví dụ `bob` có score thấp nhất trong quiz nhưng cao nhất trong project; trong hợp có trọng số, vị trí của `bob` có thể thay đổi hoàn toàn.

## 3. Cú pháp chung: numkeys, key và các tùy chọn

Nhóm lệnh trả trực tiếp kết quả (hỗ trợ từ Redis 6.2):

~~~text
ZUNION numkeys key [key ...] [WEIGHTS weight [weight ...]]
       [AGGREGATE SUM|MIN|MAX] [WITHSCORES]

ZINTER numkeys key [key ...] [WEIGHTS weight [weight ...]]
       [AGGREGATE SUM|MIN|MAX] [WITHSCORES]

ZDIFF numkeys key [key ...] [WITHSCORES]
~~~

`numkeys` là số khóa đầu vào theo sau. Ví dụ:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WITHSCORES
~~~

`2` nói Redis có **hai khóa đầu vào**. Nó **không** có nghĩa lấy hai member đầu tiên.

Nếu chỉ có một đầu vào:

~~~redis
ZUNION 1 lab:z:quiz WITHSCORES
~~~

kết quả có cùng membership/score như tập đó. Nếu có ba khóa thì dùng `numkeys=3` và khai báo đủ ba khóa tương ứng. Khi dùng `WEIGHTS`, cần cung cấp **một trọng số cho mỗi khóa**, theo đúng thứ tự key xuất hiện.

### Không đánh đồng các tùy chọn

| Tùy chọn | Dùng với | Tác dụng |
|---|---|---|
| `WEIGHTS` | ZUNION, ZINTER và biến thể STORE | Nhân score của từng tập đầu vào với trọng số tương ứng |
| `AGGREGATE SUM` | ZUNION, ZINTER và STORE | Cộng các score đã nhân trọng số; đây là cách tổng hợp mặc định |
| `AGGREGATE MIN` | ZUNION, ZINTER và STORE | Chọn score **nhỏ nhất** trong các đóng góp có mặt |
| `AGGREGATE MAX` | ZUNION, ZINTER và STORE | Chọn score **lớn nhất** trong các đóng góp có mặt |
| `WITHSCORES` | ZUNION, ZINTER, ZDIFF dạng trả kết quả | Trả thêm score cho từng member |
| Không có `WITHSCORES` | Các lệnh đọc tương ứng | Chỉ trả member |

**`ZDIFF` không có `WEIGHTS` và `AGGREGATE`.** Phép hiệu chỉ xét membership của những tập bị trừ; score của member còn lại được giữ từ khóa đầu tiên.

## 4. ZUNION: hợp các tập và kết hợp score

Hợp tập hợp giữ mọi member xuất hiện ở ít nhất một input:

~~~text
quiz    = {alice, bob, cara}
project = {alice, bob, diana}

union   = {alice, bob, cara, diana}
~~~

Chạy:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WITHSCORES
~~~

Mặc định Redis **cộng** score của cùng một member trên các tập:

| Member | Quiz | Project | Score hợp mặc định |
|---|---:|---:|---:|
| alice | 10 | 3 | 13 |
| bob | 5 | 12 | 17 |
| cara | 7 | Không có | 7 |
| diana | Không có | 9 | 9 |

Kết quả khi nhìn theo **thứ tự score tăng**:

~~~text
cara   7
diana  9
alice 13
bob   17
~~~

Member không có mặt trong một tập **không bị loại** khỏi kết quả hợp. Với `AGGREGATE SUM`, chỉ những đóng góp **thực sự hiện diện** mới được cộng; cách tính score của member chỉ nằm trong một tập là score đầu vào của member đó (sau khi áp trọng số nếu có).

### Có thể hợp nhiều hơn hai tập

~~~redis
ZADD lab:z:bonus 2 alice 4 cara 6 erin
ZUNION 3 lab:z:quiz lab:z:project lab:z:bonus WITHSCORES
~~~

Ví dụ, `alice` nhận `10 + 3 + 2 = 15`, `cara` nhận `7 + 4 = 11` và `erin` nhận `6`. Khi thêm nhiều nguồn điểm, cần thống nhất **đơn vị score** trước khi cộng; không nên cộng trực tiếp “điểm 100” với “phần trăm” hoặc “mili giây” rồi coi là cùng đại lượng.

## 5. ZINTER: giao các tập, chỉ giữ member hiện diện ở tất cả

Giao tập hợp chỉ giữ member có mặt trong **mọi khóa đầu vào**:

~~~text
quiz    = {alice, bob, cara}
project = {alice, bob, diana}

inter   = {alice, bob}
~~~

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WITHSCORES
~~~

Với tổng hợp mặc định `SUM`:

~~~text
alice 13   (10 + 3)
bob   17   ( 5 + 12)
~~~

`cara` không có trong project nên **bị loại**, dù quiz có score 7. `diana` không có trong quiz cũng bị loại. Đây là khác biệt căn bản với `ZUNION`.

### Ví dụ lọc ứng viên đáp ứng hai điều kiện

~~~text
skills:java         = {alice, bob, cara}
skills:redis        = {alice, bob, diana}
ứng viên biết cả hai = {alice, bob}
~~~

Nếu điểm trong hai tập biểu thị độ thành thạo, `ZINTER` có thể vừa lọc ứng viên đạt đủ hai điều kiện vừa tính điểm tổng hợp. Nếu các tập chỉ biểu thị membership có/không, **Set** với `SINTER` có thể là lựa chọn nhẹ và rõ hơn; không nhất thiết dùng ZSet khi không cần score.

## 6. ZDIFF: hiệu có hướng và giữ score từ tập đầu tiên

Hiệu tập hợp **không giao hoán**:

~~~text
A \ B = các member thuộc A nhưng không thuộc B
B \ A = các member thuộc B nhưng không thuộc A
~~~

Với dữ liệu mẫu:

~~~redis
ZDIFF 2 lab:z:quiz lab:z:project WITHSCORES
# cara 7

ZDIFF 2 lab:z:project lab:z:quiz WITHSCORES
# diana 9
~~~

Trong biểu thức đầu, `cara` được giữ cùng score `7` lấy từ `lab:z:quiz`. `ZDIFF` không cộng score, không áp trọng số cho score của phần tử còn lại và không cung cấp `AGGREGATE MIN/MAX`.

### Hiệu với nhiều tập

~~~redis
ZDIFF 3 lab:z:quiz lab:z:project lab:z:bonus WITHSCORES
~~~

Redis lấy những member từ **tập đầu tiên**, sau đó loại mọi member có mặt trong **bất cứ** tập tiếp theo. Với ví dụ trên, `cara` có trong bonus, còn `alice` và `bob` có trong project, nên kết quả hiệu rỗng.

Phép hiệu thích hợp cho các câu hỏi như:

- Ai đã làm bài kiểm tra nhưng chưa hoàn thành bất kỳ bài tập dự án nào?
- Sản phẩm nào nằm trong tập được đề xuất nhưng đã có trong ít nhất một tập “đã xem/đã mua” cần loại?
- Thành viên nào thuộc danh sách A mà không thuộc danh sách chặn B?

Nếu mong muốn **giữ membership và tính điểm theo trọng số**, hãy tách hai khâu: phép lọc các member và tính điểm nghiệp vụ; không thêm `WEIGHTS` vào `ZDIFF` vì lệnh không hỗ trợ tùy chọn này.

## 7. WEIGHTS: điều chỉnh đóng góp của mỗi tập

`WEIGHTS` nhân score trong **mỗi tập nguồn** với một hệ số trước khi thực hiện `AGGREGATE`. Cú pháp:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 WITHSCORES
~~~

Ở đây:

- Score trong `lab:z:quiz` nhân **2**.
- Score trong `lab:z:project` nhân **3**.
- Tổng hợp mặc định là **SUM**.

Công thức cho member `m` trong hợp:

\[
\operatorname{score}_{union}(m)
= \sum_{i:\,m\in K_i} w_i\,s_i(m)
\]

Trong giao, member phải có mặt ở **mọi** tập:

\[
\operatorname{score}_{inter}(m)
= \sum_{i=1}^{n} w_i\,s_i(m),
\qquad m\in\bigcap_{i=1}^{n} K_i
\]

Với dữ liệu mẫu:

| Member | Quiz × 2 | Project × 3 | Score hợp có trọng số |
|---|---:|---:|---:|
| alice | 10 × 2 = 20 | 3 × 3 = 9 | **29** |
| bob | 5 × 2 = 10 | 12 × 3 = 36 | **46** |
| cara | 7 × 2 = 14 | Không có | **14** |
| diana | Không có | 9 × 3 = 27 | **27** |

Kết quả `ZUNION ... WEIGHTS 2 3 WITHSCORES` xếp theo điểm tăng:

~~~text
cara   14
diana  27
alice  29
bob    46
~~~

Với giao:

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 WITHSCORES
# alice 29
# bob   46
~~~

### Trọng số không bắt buộc là số nguyên dương

Redis dùng score kiểu double; có thể áp các hệ số thập phân hoặc âm khi chúng có **ý nghĩa nghiệp vụ**:

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 0.4 0.6 WITHSCORES
~~~

Ví dụ `alice` nhận `10 × 0,4 + 3 × 0,6 = 5,8`. Với trọng số âm, đóng góp của một tập bị trừ khỏi điểm kết quả; có thể dùng cho penalty nếu đã thiết kế công thức rõ ràng.

Không tùy tiện dùng trọng số quá lớn/nhỏ hoặc cộng nhiều số thập phân rồi kỳ vọng kết quả có độ chính xác của sổ cái tài chính. Với score kiểu double, có thể có sai số biểu diễn; số nguyên lớn hơn ngưỡng chính xác tuyệt đối của double cũng cần được xem xét riêng.

## 8. AGGREGATE SUM, MIN và MAX: cùng membership, score khác nhau

Sau khi nhân trọng số, Redis cho ba cách tổng hợp:

| Cách | Score kết quả với member có nhiều đóng góp | Ý nghĩa thường gặp |
|---|---|---|
| `SUM` (mặc định) | Tổng score đã nhân trọng số | Tổng điểm/đóng góp |
| `MIN` | Score nhỏ nhất trong các đóng góp | Hiệu năng theo “mắt xích yếu nhất” |
| `MAX` | Score lớn nhất trong các đóng góp | Chọn đánh giá mạnh nhất |

### So sánh trên cùng một bộ dữ liệu

~~~redis
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE SUM WITHSCORES
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MIN WITHSCORES
ZUNION 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MAX WITHSCORES
~~~

| Member | Đóng góp quiz | Đóng góp project | SUM | MIN | MAX |
|---|---:|---:|---:|---:|---:|
| alice | 20 | 9 | 29 | 9 | 20 |
| bob | 10 | 36 | 46 | 10 | 36 |
| cara | 14 | Không có | 14 | 14 | 14 |
| diana | Không có | 27 | 27 | 27 | 27 |

**Quan trọng:** `AGGREGATE MIN` trên phép **hợp** không làm member vắng ở một nguồn nhận score bằng `0`. Với `cara` chỉ có trong quiz, nguồn project không đóng góp; kết quả MIN vẫn là `14`, không phải `0`.

Với phép **giao**, chỉ `alice` và `bob` còn lại:

~~~redis
ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MIN WITHSCORES
# alice 9
# bob   10

ZINTER 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE MAX WITHSCORES
# alice 20
# bob   36
~~~

Tập hợp membership **không thay đổi khi đổi SUM/MIN/MAX**, chỉ giá trị score của những member được giữ lại thay đổi.

### MIN/MAX không biến điểm thành điều kiện lọc

`AGGREGATE MIN` lấy đóng góp thấp nhất của member **đã thuộc kết quả**, không phải điều kiện “loại member nếu điểm dưới 5”. Nếu cần ngưỡng, sau đó phải lọc theo score bằng `ZRANGEBYSCORE`/`ZRANGE BYSCORE` hoặc thiết kế logic khác; đừng gán một quy tắc nghiệp vụ không có sẵn cho `MIN`.

## 9. Cách hiểu chính xác khi dùng Set thường làm đầu vào

`ZUNION` và `ZINTER` có thể nhận **Sorted Set hoặc Set thường** làm tập đầu vào. Khi một input là Set thường, Redis xem mỗi member của Set ấy có **score mặc định bằng 1** để tính kết hợp.

Ví dụ các user được phép tham gia chương trình:

~~~redis
SADD lab:z:eligible alice cara

ZINTER 2 lab:z:quiz lab:z:eligible WEIGHTS 1 100 AGGREGATE SUM WITHSCORES
~~~

Với những member có mặt trong cả quiz và eligible:

~~~text
alice: 10 × 1 + 1 × 100 = 110
cara:   7 × 1 + 1 × 100 = 107
~~~

Tính toán trên **thực sự cộng 100 điểm** cho mỗi user được phép. Nếu mục tiêu chỉ là **lọc theo membership**, nên dùng:

~~~redis
ZINTER 2 lab:z:quiz lab:z:eligible WEIGHTS 1 0 AGGREGATE SUM WITHSCORES
~~~

Kết quả `alice 10` và `cara 7`, bởi score từ Set được nhân với `0`. Cách này hữu ích khi muốn giữ score xếp hạng gốc và dùng Set thứ hai chỉ như bộ lọc.

Khi chỉ cần điều kiện “có nằm trong tập hay không?” mà **không cần score**, `SINTER` giữa các Set thường có thể rõ nghĩa hơn. Khi kết hợp input Set/ZSet, phải chắc chắn client và Redis version hỗ trợ phép toán đang dùng và hiểu rằng giá trị từ Set có score giả định `1`.

## 10. ZUNIONSTORE và ZINTERSTORE: ghi kết quả thành một khóa ZSet

Các lệnh `ZUNION`/`ZINTER` trả kết quả trực tiếp cho client, **không tạo khóa mới**. Khi muốn dùng kết quả ở nhiều request tiếp theo, có thể ghi vào ZSet đích:

~~~text
ZUNIONSTORE destination numkeys key [key ...]
    [WEIGHTS weight [weight ...]] [AGGREGATE SUM|MIN|MAX]

ZINTERSTORE destination numkeys key [key ...]
    [WEIGHTS weight [weight ...]] [AGGREGATE SUM|MIN|MAX]
~~~

Ví dụ:

~~~redis
ZUNIONSTORE lab:z:result:total 2 lab:z:quiz lab:z:project WEIGHTS 2 3 AGGREGATE SUM
# (integer) 4 - số member được ghi vào kết quả

ZRANGE lab:z:result:total 0 -1 WITHSCORES
# cara 14, diana 27, alice 29, bob 46
~~~

Giao có trọng số:

~~~redis
ZINTERSTORE lab:z:result:both 2 lab:z:quiz lab:z:project WEIGHTS 2 3
# (integer) 2

ZRANGE lab:z:result:both 0 -1 WITHSCORES
# alice 29, bob 46
~~~

### Khác biệt quan trọng giữa dạng đọc và STORE

| Khía cạnh | `ZUNION` / `ZINTER` | `ZUNIONSTORE` / `ZINTERSTORE` |
|---|---|---|
| Kết quả | Trả member, có thể kèm score | Trả **số member** trong tập đích |
| Khóa đích | Không tạo | **Tạo hoặc thay thế** ZSet đích |
| `WITHSCORES` | Có | Không; muốn xem score thì truy vấn khóa đích |
| Dữ liệu được giữ cho lần sau | Không, nếu không tự lưu ở client | Có, cho đến khi bị thay, xóa, hết hạn hoặc eviction |
| Rủi ro bộ nhớ | Chủ yếu kết quả trả về/bộ nhớ xử lý | Thêm một ZSet có thể rất lớn |
| Sử dụng phù hợp | Truy vấn tức thời với kết quả vừa phải | Materialized view/ranking tạm có chủ đích |

Nếu destination đã tồn tại, các lệnh `*STORE` **ghi đè** nội dung destination. Đừng trỏ vào một khóa dữ liệu chính nếu chưa có kế hoạch thay thế. Giá trị đích mới là ZSet; TTL cũ của destination không được giữ như một chính sách mặc định khi ghi đè.

~~~redis
EXPIRE lab:z:result:total 300
TTL lab:z:result:total
# Gần 300 giây
~~~

Nên đặt thời hạn cho **tập kết quả cache** khi không cần giữ lâu. Chú ý `ZUNIONSTORE` và `EXPIRE` ở trên là **hai lệnh riêng**; nếu ứng dụng chết giữa hai lệnh, khóa kết quả có thể không có TTL. Với yêu cầu chặt về vòng đời, có thể gộp logic phù hợp bằng Lua/Redis Function.

## 11. ZDIFFSTORE: lưu hiệu tập hợp

`ZDIFFSTORE` ghi member thuộc tập đầu tiên nhưng không thuộc các tập tiếp theo vào một khóa ZSet:

~~~text
ZDIFFSTORE destination numkeys key [key ...]
~~~

Ví dụ:

~~~redis
ZDIFFSTORE lab:z:result:quiz-only 2 lab:z:quiz lab:z:project
# (integer) 1

ZRANGE lab:z:result:quiz-only 0 -1 WITHSCORES
# cara 7
~~~

Giống `ZUNIONSTORE`/`ZINTERSTORE`:

- Giá trị trả về là **số member được lưu**, không phải score.
- Destination bị thay bằng kết quả tính được; nên dùng tên khóa tạm rõ ràng.
- Kết quả rỗng khiến destination không còn Set kết quả để lưu; kiểm tra `EXISTS` nếu cần.
- Dạng STORE tăng số khóa/bộ nhớ và có thể tạo thêm tải persistence/replication.

`ZDIFFSTORE` **không** nhận `WEIGHTS`, `AGGREGATE` hay `WITHSCORES`. Score của những member còn lại lấy từ tập đầu tiên.

## 12. Kiểm tra tình huống không có giao, không có hiệu và khóa thiếu

### Hai tập không có phần tử chung

~~~redis
ZADD lab:z:disjoint:a 1 x 2 y
ZADD lab:z:disjoint:b 3 z

ZINTER 2 lab:z:disjoint:a lab:z:disjoint:b WITHSCORES
# Kết quả rỗng

ZUNION 2 lab:z:disjoint:a lab:z:disjoint:b WITHSCORES
# x 1, y 2, z 3 (theo score tăng)
~~~

### Khóa đầu vào không tồn tại

Với các phép tập hợp Redis, khóa thiếu được xem như tập rỗng:

~~~redis
ZUNION 2 lab:z:quiz lab:z:missing WITHSCORES
# Giữ các member/score của quiz

ZINTER 2 lab:z:quiz lab:z:missing WITHSCORES
# Rỗng

ZDIFF 2 lab:z:quiz lab:z:missing WITHSCORES
# Giữ các member/score của quiz

ZDIFF 2 lab:z:missing lab:z:quiz WITHSCORES
# Rỗng
~~~

Nếu một phép `*STORE` tạo kết quả rỗng, Redis không duy trì một ZSet rỗng làm khóa đích. Logic phân biệt “chưa tính”, “đã tính rỗng”, “cache vừa hết hạn” cần **metadata riêng** nếu có ý nghĩa nghiệp vụ.

### Sai kiểu dữ liệu

~~~redis
SET lab:z:wrongtype "not-a-set"
ZINTER 2 lab:z:quiz lab:z:wrongtype
# WRONGTYPE
~~~

Các đầu vào phù hợp là ZSet hoặc các kiểu Set thường được phép cho phép toán. Một String không trở thành ZSet chỉ vì nó chứa số.

## 13. Thứ tự kết quả, hòa điểm và truy vấn top N

Kết quả ZSet được xếp hạng theo score, nhưng khi **hai member hòa score**, Redis áp dụng thứ tự từ điển theo byte của member. Để kiểm tra thứ tự, dùng một bộ dữ liệu nhỏ:

~~~redis
ZADD lab:z:tie 10 alice 10 bob 5 cara
ZRANGE lab:z:tie 0 -1 WITHSCORES
# cara 5, alice 10, bob 10

ZRANGE lab:z:tie 0 2 REV WITHSCORES
# bob 10, alice 10, cara 5
~~~

Khi tổng hợp score, nhiều member trước đây khác điểm có thể trở thành **hòa điểm**. Nếu yêu cầu nghiệp vụ phân thứ tự theo một tiebreaker như “người hoàn thành sớm hơn”, cần thiết kế thêm trường/tập chỉ mục hoặc quy tắc score phụ rõ ràng; không coi thứ tự tên member là thứ tự hoàn thành.

### Truy vấn top N

Lệnh dạng trả trực tiếp có thể tạo một **kết quả hợp/giao rất lớn** trước khi client chỉ lấy top 10. Nếu dữ liệu đã được lưu vào khóa đích:

~~~redis
ZRANGE lab:z:result:total 0 9 REV WITHSCORES
~~~

trả nhiều nhất 10 member có score cao nhất trong ZSet kết quả.

**Đánh đổi:** việc tính và lưu `ZUNIONSTORE` vẫn phải xử lý tập nguồn và ghi kết quả; `ZRANGE 0 9` chỉ giảm lượng dữ liệu trả trong **bước đọc top 10**, không xóa chi phí tính hợp ban đầu. Nếu thường xuyên cần top N, cân nhắc duy trì ranking theo sự kiện cập nhật thay vì liên tục hợp lại các ZSet lớn.

## 14. Tổng hợp score là đại số tập hợp, không phải phép ghép JSON

Mỗi member được so sánh theo giá trị byte đầy đủ. Nếu một ứng dụng lưu:

~~~text
user:42
42
{"userId":42}
~~~

Redis coi đây là **ba member khác nhau**. Vì vậy, kết quả hợp/giao/hiệu sẽ sai về mặt nghiệp vụ nếu các dịch vụ không thống nhất cách mã hóa ID.

Khuyến nghị:

- Sử dụng ID ổn định và một quy ước prefix/serialization nhất quán.
- Không dùng toàn bộ JSON có field thay đổi để đại diện một member.
- Kiểm tra encoding UTF-8/byte codec giữa các client Java.
- Xác định score là đơn vị gì: điểm, mili giây, mức ưu tiên hay giá trị quy đổi.
- Chỉ áp trọng số khi các score thực sự **có thể so sánh và tổng hợp**.

Ví dụ điểm quiz thang 10 và điểm dự án thang 100 có hệ số 2/3 không tương đương nếu chưa chuẩn hóa thang đo. Một bảng xếp hạng “đúng lệnh Redis” vẫn có thể “sai mô hình dữ liệu”.

## 15. Lựa chọn phép toán theo nhu cầu thực tế

| Câu hỏi nghiệp vụ | Phép toán đề xuất | Score kết quả |
|---|---|---|
| Người xuất hiện ở **ít nhất một** bảng điểm | `ZUNION` | Kết hợp score của các bảng có member |
| Người xuất hiện ở **mọi** bảng điểm | `ZINTER` | Kết hợp score của tất cả các bảng |
| Người ở A nhưng **không ở B/C** | `ZDIFF` | Giữ score từ A |
| Tổng điểm có hệ số cho nhiều hoạt động | `ZUNION ... WEIGHTS ... SUM` | Tổng các score đã nhân hệ số |
| Chỉ xét người đủ các hoạt động, tính điểm tổng | `ZINTER ... WEIGHTS ... SUM` | Tổng có hệ số của các member chung |
| Chọn thành tích thấp nhất của mỗi người trong các hoạt động | `ZINTER ... AGGREGATE MIN` | Điểm thấp nhất trong các đóng góp |
| Ưu tiên điểm tốt nhất của mỗi người qua nhiều nguồn | `ZUNION ... AGGREGATE MAX` | Điểm lớn nhất trong những nguồn có member |
| Duy trì bảng tổng hợp để đọc nhiều lần | `ZUNIONSTORE` hoặc `ZINTERSTORE` | Lưu ZSet đích |
| Lưu danh sách người chỉ có ở A | `ZDIFFSTORE` | Lưu hiệu ZSet |
| Chỉ cần **số lượng** member chung | `ZINTERCARD` trên phiên bản hỗ trợ | Trả số, không trả member/score |

Sử dụng `ZDIFF` để lọc người “chưa hoàn thành B” chỉ có nghĩa **không có member trong B tại thời điểm thực thi**. Nó không chứng minh vì sao người đó vắng mặt: chưa học, dữ liệu chưa đồng bộ, TTL hết hạn hoặc cache bị eviction.

## 16. ZINTERCARD: chỉ cần đếm thì đừng tải toàn bộ giao

Khi muốn biết “bao nhiêu user có trong cả hai tập?” nhưng không cần member/score, Redis hỗ trợ `ZINTERCARD` (từ Redis 7.0):

~~~text
ZINTERCARD numkeys key [key ...] [LIMIT limit]
~~~

Ví dụ:

~~~redis
ZINTERCARD 2 lab:z:quiz lab:z:project
# (integer) 2
~~~

Tham số `LIMIT` giúp **ngừng đếm sớm** khi số member giao đạt mức chỉ định:

~~~redis
ZINTERCARD 2 lab:z:quiz lab:z:project LIMIT 1
# (integer) 1 - đã đạt giới hạn 1, không nhất thiết là tổng giao thực tế
~~~

`LIMIT 0` có nghĩa không áp giới hạn đếm. Không dùng kết quả có `LIMIT` để báo tổng chính xác nếu có thể có nhiều member giao hơn giới hạn; đây là công cụ hữu ích khi câu hỏi chỉ là “có ít nhất N người chung không?”.

Với môi trường Redis trước 7.0, cần xem khả năng lệnh tương ứng được hỗ trợ; không nên giả định mọi ZSet API mới đều có sẵn trên phiên bản cũ.

## 17. Độ phức tạp: kết quả trả về và thao tác STORE có thể rất nặng

Những phép toán tập hợp phải xem xét **tất cả hoặc nhiều member đầu vào** để tính ra membership và score mới. Chúng không đơn giản có chi phí O(1) như một phép `ZADD` một member hay `ZSCORE`.

| Phép toán | Công việc nổi bật | Điều cần đo |
|---|---|---|
| `ZUNION` | Hợp member, tổng hợp score, sắp thứ tự kết quả | Tổng số member nguồn, số member khác nhau trong kết quả |
| `ZINTER` | Tìm member chung, tổng hợp score | Kích thước tập nhỏ nhất, số nguồn và độ lớn giao |
| `ZDIFF` | Giữ member của tập đầu, loại member có trong các tập sau | Kích thước tập đầu và các tập loại trừ |
| `*STORE` | Tính kết quả rồi tạo/thay thế ZSet đích | Kích thước đích, RAM tạm, persistence, replication |
| `... WITHSCORES` | Trả cả member và score | Byte truyền, xử lý response ở Java |
| `ZRANGE dest 0 9 REV` | Đọc top 10 từ kết quả đã lưu | Chi phí xây dựng/làm mới dest vẫn tồn tại |

Redis dùng cấu trúc nội bộ để tối ưu từng trường hợp, nhưng **big key** vẫn có thể gây latency spike. Với ba ZSet mỗi tập hàng triệu member, một phép hợp/truy vấn giao hoàn chỉnh có thể dùng CPU, RAM và băng thông đáng kể trên shard.

Thực hành vận hành:

1. Đo `ZCARD` trước khi nghĩ đến hợp/giao quy mô lớn.
2. Xác định có thực sự cần **toàn bộ kết quả** hay chỉ top N/đếm.
3. Dùng giới hạn ở tầng ứng dụng để tránh truy vấn động ghép quá nhiều key.
4. Tránh gọi phép hợp lớn trên mỗi request web nếu kết quả có thể được cập nhật incrementally.
5. Theo dõi độ trễ p95/p99, `SLOWLOG`, RAM và kích thước response, không chỉ số lệnh/giây.

### Thận trọng với ZUNIONSTORE trên chính dữ liệu nguồn

Hãy đặt tên destination rõ ràng như `ranking:combined:2026-W48`, không trùng khóa nguồn quan trọng. Một phép STORE ghi đè destination có thể làm mất dữ liệu mà ứng dụng đang coi là nguồn chính; muốn thử hãy dùng khóa `lab:` hoặc một key kết quả độc lập.

## 18. Redis Cluster: cùng hash slot cho phép toán nhiều khóa

`ZUNION`, `ZINTER`, `ZDIFF` và các biến thể `*STORE` đều có thể truy cập **nhiều khóa**. Trong Redis Cluster, các khóa của một phép toán nhiều khóa thông thường phải thuộc **cùng hash slot**, kể cả khóa đích khi dùng `*STORE`.

Hai tên khóa như:

~~~text
ranking:quiz:42
ranking:project:42
~~~

không mặc định thuộc cùng slot chỉ vì chúng có chung số `42`.

Một cách thiết kế key để cố định cùng slot là **hash tag**:

~~~text
ranking:{course-42}:quiz
ranking:{course-42}:project
ranking:{course-42}:combined
~~~

Ví dụ:

~~~redis
ZUNIONSTORE ranking:{course-42}:combined 2 ranking:{course-42}:quiz ranking:{course-42}:project WEIGHTS 2 3
~~~

Ba khóa cùng hash tag `{course-42}` được đưa vào cùng hash slot nên phép đa khóa có thể được thực hiện trên node sở hữu slot đó. Nếu các khóa rơi vào slot khác nhau, client có thể nhận lỗi:

~~~text
(error) CROSSSLOT Keys in request don't hash to the same slot
~~~

### Đánh đổi khi dồn khóa vào cùng slot

- **Lợi ích:** hỗ trợ phép toán nhiều khóa nguyên tử trên Redis Cluster.
- **Chi phí:** tất cả dữ liệu cùng tag tập trung vào một slot/shard. Một khóa học rất lớn có thể tạo **hot shard**.
- **Giới hạn:** hash tag không thay thế phân quyền, persistence hay giao dịch với database bên ngoài.

Nếu cần hợp điểm xuyên nhiều shard, có thể phải tính tổng hợp ở tầng ứng dụng hoặc một dịch vụ aggregator với chính sách consistency rõ ràng. Việc tải ZSet từ nhiều shard về Java để trộn lại có chi phí mạng và bộ nhớ; không được ngầm giả định nó nguyên tử như một lệnh chạy trong một slot.

## 19. Tính nguyên tử của lệnh và race condition khi nhiều client cùng cập nhật

Một lệnh `ZUNION` hoặc `ZUNIONSTORE` đơn lẻ được Redis xử lý như một thao tác nguyên tử trên server: giữa lúc thực thi lệnh, các lệnh Redis thông thường của client khác không xen ngang vào **phần tính kết quả của lệnh đó**.

Nhưng:

- Sau khi Redis trả kết quả, các ZSet nguồn có thể **đã đổi ngay lập tức** do producer khác.
- `ZUNIONSTORE` tạo một snapshot tại thời điểm lệnh chạy; destination **không tự cập nhật** khi nguồn đổi.
- `ZUNIONSTORE` và `EXPIRE destination 300` là hai lệnh riêng, có khoảng trống nếu không gộp.
- Một ứng dụng đọc `ZCARD` trước, rồi thực thi `ZUNION` sau không được bảo đảm số member nguồn vẫn bằng khi đọc.
- Kết quả tính trong Redis không tự commit cùng database quan hệ, message broker hay một nguồn bên ngoài.

Ví dụ:

~~~text
T0: ZUNIONSTORE ranking:combined ...       -> kết quả phiên bản A
T1: ZINCRBY ranking:quiz 5 alice            -> nguồn đã thay đổi
T2: ZRANGE ranking:combined 0 9 REV         -> vẫn đọc kết quả A
~~~

Đây không phải lỗi Redis mà là **bài toán đồng bộ cache/materialized view**. Muốn kết quả luôn cập nhật, cần tính lại theo sự kiện, duy trì bảng tổng hợp incremental hoặc chấp nhận độ trễ làm mới theo SLA.

### Cập nhật dữ liệu có điều kiện

Nếu cần “tính lại chỉ khi phiên bản nguồn vẫn bằng V”, việc `GET version` rồi `ZUNIONSTORE` trong hai lệnh là không đủ. Có thể xem xét `WATCH`/`MULTI/EXEC` hoặc Lua/Redis Function khi dữ liệu và điều kiện nằm trên cùng server/slot, đồng thời thiết kế retry cho các trường hợp có xung đột.

Không nhầm atomicity của một lệnh với **durability**: `ZUNIONSTORE` trả số member không bảo đảm AOF đã fsync hay mọi replica đã nhận thay đổi.

## 20. TTL và vòng đời của khóa kết quả

Tập nguồn và tập đích là các khóa riêng:

~~~redis
EXPIRE lab:z:quiz 3600
EXPIRE lab:z:project 1800

ZUNIONSTORE lab:z:result:temporary 2 lab:z:quiz lab:z:project
TTL lab:z:result:temporary
# (integer) -1 nếu key kết quả tồn tại và chưa gán TTL
~~~

`ZUNIONSTORE` **không suy ra TTL của destination** từ các tập nguồn. Destination mới thường không có expiry trừ khi ứng dụng đặt tiếp.

~~~redis
EXPIRE lab:z:result:temporary 300
~~~

Nếu kết quả `ZINTERSTORE` rỗng, destination không còn khóa để đặt TTL, nên `EXPIRE` trả `0`. Khi ghi đè một destination đã có TTL, không nên trông chờ TTL cũ được giữ nguyên.

### Khi nào cần chính sách làm mới?

Ví dụ cache xếp hạng tổng hợp có SLA tối đa 5 phút chậm:

~~~text
Nguồn:
  score:{course-42}:quiz
  score:{course-42}:project

Đích:
  ranking:{course-42}:combined

Cứ khi có sự kiện thay đổi hoặc theo lịch:
  ZUNIONSTORE -> EXPIRE (hoặc cập nhật trạng thái refresh)
~~~

Nếu Redis chỉ là cache, cần có cách xây lại bảng xếp hạng sau eviction/restart. Nếu ZSet là nguồn dữ liệu chính, cần đánh giá persistence RDB/AOF, backup và replication; TTL của một bảng tổng hợp không thể thay thế chính sách lưu bền dữ liệu gốc.

## 21. Bảo mật và quyền truy cập nhiều khóa

Trong Redis có ACL, một tài khoản dùng `ZUNION` cần có quyền đối với **lệnh và các khóa đầu vào**. Với `ZUNIONSTORE`, quyền trên khóa **destination** cũng quan trọng vì lệnh ghi đè khóa đích.

Phân biệt lỗi:

| Phản hồi | Vấn đề thường gặp | Hướng kiểm tra |
|---|---|---|
| `NOAUTH` | Kết nối chưa xác thực | Cấu hình AUTH/HELLO và secret |
| `NOPERM` | Không được gọi lệnh hoặc truy cập một khóa nguồn/đích | ACL user, key pattern, quyền đọc/ghi |
| `WRONGTYPE` | Đầu vào có kiểu không phù hợp | `TYPE` từng khóa, quy ước key naming |
| `CROSSSLOT` | Khóa thuộc nhiều slot trong Cluster | Hash tag/thiết kế slot |
| Kết quả rỗng | Không có giao/hiệu hoặc khóa thiếu | `ZCARD`, `ZSCORE`, tên khóa, TTL |
| Score khác kỳ vọng | Nhầm WEIGHTS, AGGREGATE hoặc thứ tự key | Kiểm tra công thức bằng bảng nhỏ |

Đừng dùng `DEL`, `FLUSHDB` hoặc cấp `+@all` để sửa tạm lỗi kiểu/ACL trên môi trường thật. Điều đó có thể xóa dữ liệu hoặc mở rộng đặc quyền ngoài phạm vi cần thiết.

## 22. Java Lettuce: tổng hợp score phía Redis

Với ứng dụng Java, Lettuce cho phép gọi lệnh ZSet và Redis Lua. Ví dụ sau tạo dữ liệu lab, tính **hợp có trọng số**, sau đó đọc kết quả theo score. Script ở đây chỉ gọi một lệnh `ZUNIONSTORE`; nó minh họa cách chuyển tùy chọn mà không phụ thuộc tên builder của từng phiên bản Lettuce. Không cần Lua nếu client đang dùng hỗ trợ `ZUNIONSTORE ... WEIGHTS/AGGREGATE` trực tiếp.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.ScoredValue;
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

public class RedisWeightedSetsDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String quiz = "lab:java:zset:quiz";
            String project = "lab:java:zset:project";
            String combined = "lab:java:zset:combined";

            // Chỉ xóa các khóa lab mà ví dụ sở hữu.
            redis.del(quiz, project, combined);
            redis.zadd(quiz, 10, "alice");
            redis.zadd(quiz, 5, "bob");
            redis.zadd(quiz, 7, "cara");

            redis.zadd(project, 3, "alice");
            redis.zadd(project, 12, "bob");
            redis.zadd(project, 9, "diana");

            String script =
                "return redis.call('ZUNIONSTORE', KEYS[1], 2, KEYS[2], KEYS[3], " +
                "'WEIGHTS', ARGV[1], ARGV[2], 'AGGREGATE', 'SUM')";

            Long members = redis.eval(
                script,
                ScriptOutputType.INTEGER,
                new String[] {combined, quiz, project},
                "2", "3"
            );
            redis.expire(combined, 300);

            System.out.println("Members in combined: " + members);
            List<ScoredValue<String>> ranking = redis.zrangeWithScores(combined, 0, -1);
            for (ScoredValue<String> entry : ranking) {
                System.out.println(entry.getValue() + " -> " + entry.getScore());
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Kỳ vọng:** `cara 14`, `diana 27`, `alice 29`, `bob 46` theo thứ tự score tăng.

Lưu ý thiết kế:

- Kết quả trả về từ `eval` ở đây là **số member của destination**, không phải danh sách score.
- `redis.expire` sau `eval` vẫn là một lệnh thứ hai; nếu cần tính cùng TTL nguyên tử, có thể đưa `EXPIRE` vào script sau khi `ZUNIONSTORE` thành công với tham số TTL đã kiểm tra.
- Với Redis Cluster, các khóa `quiz`, `project` và `combined` phải cùng slot; ví dụ trên dùng Redis standalone.
- Script chỉ minh họa; ứng dụng thực tế cần ACL, TLS, timeout, chiến lược retry, metric và quản lý phiên bản thư viện.
- Nếu client hỗ trợ trực tiếp API `zunion`/`zinter` và các tùy chọn trọng số, ưu tiên API có kiểu rõ ràng thay vì dùng script cho một lệnh đơn.

### Tại sao không hợp nhất bằng Java Stream?

Pseudocode sau khiến ứng dụng phải tải toàn bộ hai tập:

~~~text
ZRANGE quiz 0 -1 WITHSCORES
ZRANGE project 0 -1 WITHSCORES
deserialize tất cả member-score tại JVM
group by member, cộng score có trọng số
sort toàn bộ tại JVM
~~~

Với vài phần tử, cách làm có thể chấp nhận; nhưng trên tập lớn, nó làm tăng byte truyền, heap/GC và nguy cơ trạng thái nguồn thay đổi giữa các lần đọc. Một lệnh `ZUNION` hoặc `ZUNIONSTORE` trên Redis vừa ngắn gọn vừa có ngữ nghĩa tập hợp/score rõ ràng hơn.

## 23. Các bài thực hành có đáp án

Thực hiện với `redis-cli` trên instance thử nghiệm, chỉ dùng khóa `lab:`. Trước khi chạy, xác minh phiên bản Redis hỗ trợ `ZUNION`/`ZINTER`/`ZDIFF`. Các lệnh `*STORE` có thể thay thế key đích, nên không chọn key thuộc dữ liệu quan trọng.

### Bài A — Tính hợp và giao mặc định

~~~redis
ZADD lab:quiz:a 2 u1 4 u2 8 u3
ZADD lab:project:a 3 u1 5 u3 9 u4

ZUNION 2 lab:quiz:a lab:project:a WITHSCORES
ZINTER 2 lab:quiz:a lab:project:a WITHSCORES
~~~

**Đáp án:** hợp chứa `u1=5`, `u2=4`, `u3=13`, `u4=9`; giao chỉ có `u1=5` và `u3=13`. Khi hiển thị theo score tăng, thứ tự hợp là `u2, u1, u4, u3`.

### Bài B — Cộng điểm có hệ số

Giữ nguyên hai tập bài A:

~~~redis
ZUNION 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE SUM WITHSCORES
~~~

**Đáp án:** `u1 = 2×3 + 3×2 = 12`, `u2 = 4×3 = 12`, `u3 = 8×3 + 5×2 = 34`, `u4 = 9×2 = 18`. `u1` và `u2` hòa điểm; thứ tự của chúng do member quyết định, không do thời gian thêm.

### Bài C — MIN và MAX

~~~redis
ZINTER 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE MIN WITHSCORES
ZINTER 2 lab:quiz:a lab:project:a WEIGHTS 3 2 AGGREGATE MAX WITHSCORES
~~~

**Đáp án:** giao chỉ có `u1` và `u3`. Với MIN: `u1=6`, `u3=10`. Với MAX: `u1=6`, `u3=24`. Member của giao không thay đổi khi đổi hàm tổng hợp.

### Bài D — Hiệu không giao hoán

~~~redis
ZDIFF 2 lab:quiz:a lab:project:a WITHSCORES
ZDIFF 2 lab:project:a lab:quiz:a WITHSCORES
~~~

**Đáp án:** kết quả đầu là `u2=4`; kết quả sau là `u4=9`. Không truyền `WEIGHTS` vào `ZDIFF` vì cú pháp không hỗ trợ.

### Bài E — Materialize rồi đọc top

~~~redis
ZUNIONSTORE lab:ranking:a 2 lab:quiz:a lab:project:a WEIGHTS 3 2
ZRANGE lab:ranking:a 0 1 REV WITHSCORES
EXPIRE lab:ranking:a 60
~~~

**Đáp án:** `ZUNIONSTORE` trả `4` member. Hai member đứng đầu theo score là `u3=34` rồi `u4=18`. TTL thuộc về **khóa kết quả** và phải được quản lý riêng.

### Bài F — Giao với Set chỉ dùng để lọc

~~~redis
SADD lab:quiz:eligible u1 u3
ZINTER 2 lab:quiz:a lab:quiz:eligible WEIGHTS 1 0 WITHSCORES
~~~

**Đáp án:** `u1=2`, `u3=8`. Các member trong Set thường có score mặc định 1, nhưng nhân trọng số 0 để membership chỉ đóng vai trò bộ lọc.

### Bài G — Kiểm tra empty result và key mất

~~~redis
ZADD lab:disjoint:left 1 aa
ZADD lab:disjoint:right 2 bb
ZINTERSTORE lab:disjoint:result 2 lab:disjoint:left lab:disjoint:right
EXISTS lab:disjoint:result
~~~

**Đáp án:** lệnh STORE trả `0`; không tồn tại key result vì không có member chung. Nếu hệ thống cần phân biệt kết quả rỗng đã tính và chưa tính, phải có một dấu trạng thái khác.

### Bài H — Thiết kế Redis Cluster

Ba khóa:

~~~text
score:quiz:course42
score:project:course42
score:total:course42
~~~

Hỏi làm sao bảo đảm `ZUNIONSTORE` có thể hoạt động trong Redis Cluster mà vẫn lưu kết quả vào Redis.

**Đáp án gợi ý:** dùng các khóa cùng hash tag, chẳng hạn `score:{course42}:quiz`, `score:{course42}:project`, `score:{course42}:total`; kiểm soát việc dồn dữ liệu lớn vào cùng một shard.

### Bài I — Trường hợp ZDIFF không phù hợp

Ứng dụng muốn “giữ những user chỉ tham gia quiz rồi nhân điểm quiz với 2”. Có thể chạy `ZDIFF ... WEIGHTS 2` hay không?

**Đáp án:** Không. `ZDIFF` không hỗ trợ `WEIGHTS`. Có thể dùng `ZDIFFSTORE` để tạo tập đã lọc rồi `ZUNION` một đầu vào với trọng số 2, hoặc tổ chức công thức phía server/client phù hợp và quản lý chi phí/TTL của kết quả trung gian.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “ZUNION chỉ ghép các member, không đổi score.” | Member trùng được **tổng hợp score** theo SUM mặc định hoặc MIN/MAX. |
| “ZINTER trả mọi member từ ít nhất một tập.” | ZINTER chỉ giữ member có trong **tất cả** input. |
| “ZDIFF có thể trừ score của B khỏi A.” | ZDIFF trừ **membership** của B; score còn lại lấy từ A. |
| “ZDIFF không phụ thuộc thứ tự key.” | Hiệu có hướng: A \ B thường khác B \ A. |
| “WEIGHTS áp dụng cho member chứ không cho tập.” | Mỗi trọng số tương ứng một **key đầu vào** theo thứ tự. |
| “AGGREGATE MIN trên ZUNION coi member vắng mặt là score 0.” | Member không xuất hiện ở nguồn thì **không có đóng góp** để so MIN/MAX. |
| “AGGREGATE MAX chọn top 1 member.” | Nó chọn **score lớn nhất của từng member** qua các nguồn, không giới hạn số member kết quả. |
| “ZUNIONSTORE trả danh sách member.” | STORE trả **số member** trong destination. |
| “WITHSCORES dùng cho ZUNIONSTORE.” | WITHSCORES là tùy chọn dạng đọc; STORE ghi ZSet rồi dùng ZRANGE để xem score. |
| “Kết quả STORE tự cập nhật mỗi khi nguồn đổi.” | STORE tạo **kết quả tại thời điểm lệnh**, không tạo view live. |
| “Destination STORE tự giữ TTL của nguồn.” | TTL của khóa kết quả phải quản lý riêng. |
| “ZSet trả về luôn theo thứ tự thêm member.” | Redis xếp theo **score**, hòa điểm theo thứ tự member. |
| “Có thể lấy mọi ZSet từ mọi shard bằng một ZUNION.” | Redis Cluster có ràng buộc **cùng hash slot** cho lệnh đa khóa. |
| “Pipelining xóa chi phí tính hợp/giao nhiều triệu member.” | Pipeline chỉ giảm round trip, không làm biến mất công việc server/bộ nhớ/byte trả về. |
| “Kết quả từ Redis nghĩa là bền vững trên mọi replica.” | Atomicity khác durability và replication. |

## 25. Checklist trước khi dùng phép toán ZSet trong ứng dụng

- [ ] Nhu cầu thật sự là **hợp**, **giao** hay **hiệu**?
- [ ] Đã xác định đúng **thứ tự key** và `numkeys` chưa?
- [ ] Score của các nguồn có cùng đơn vị hoặc đã chuẩn hóa thang điểm chưa?
- [ ] Mỗi `WEIGHTS` tương ứng đúng key theo thứ tự chưa?
- [ ] Nên cộng điểm (SUM), chọn thấp nhất (MIN) hay cao nhất (MAX)?
- [ ] Với ZDIFF, đã ghi nhớ rằng score không được tổng hợp/trừ theo trọng số?
- [ ] Có cần member/score trực tiếp hay chỉ cần **số lượng giao**?
- [ ] Kết quả có quá lớn để trả nguyên khối cho Java client không?
- [ ] Có nên lưu bằng `*STORE`, TTL bao lâu và bao lâu phải làm mới?
- [ ] Nếu khóa đích đã tồn tại, có chấp nhận bị **ghi đè** không?
- [ ] Nếu kết quả rỗng, ứng dụng có phân biệt được với cache chưa tính không?
- [ ] Các key nguồn/đích có cùng slot khi dùng Redis Cluster không?
- [ ] Có kiểm soát quyền ACL trên cả khóa nguồn và đích không?
- [ ] Có xử lý timeout, retries, replica lag, restart/failover và dữ liệu nguồn thay đổi đồng thời?
- [ ] Đã đo `ZCARD`, kích thước RAM, phản hồi mạng, p95/p99 latency và số lần tính tổng hợp chưa?

## 26. Tổng kết

`ZUNION`, `ZINTER` và `ZDIFF` là ba phép toán quan trọng trên Redis Sorted Set: **hợp**, **giao** và **hiệu có hướng**. `ZUNION`/`ZINTER` có thể kết hợp điểm bằng **`WEIGHTS`** và **`AGGREGATE SUM/MIN/MAX`**, trong khi `ZDIFF` chỉ lọc member và giữ score từ tập đầu tiên. Các lệnh `ZUNIONSTORE`, `ZINTERSTORE` và `ZDIFFSTORE` lưu kết quả vào một khóa ZSet mới hoặc ghi đè khóa đích, thích hợp cho ranking tổng hợp và cache kết quả.

Trong ứng dụng Java và hệ thống Redis nhiều node, việc chọn phép toán phải đi kèm thiết kế **đơn vị score, ID member, kích thước dữ liệu, TTL, chính sách làm mới, phân quyền, tính nguyên tử và hash slot**. Khi ZSet là dữ liệu cache hay dữ liệu chính, cũng cần tách biệt thành công của một lệnh với bảo đảm về replication, persistence và khôi phục. Kết hợp đúng membership và score giúp Redis xử lý bảng xếp hạng có trọng số hiệu quả hơn việc tải tất cả tập hợp sang client rồi tự tổng hợp.
