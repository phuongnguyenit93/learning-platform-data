# Độ chính xác điểm số và quy tắc xử lý các phần tử đồng điểm trong Redis Sorted Set

Redis **Sorted Set (ZSet)** lưu những **member** duy nhất, mỗi member có một **score** để xếp thứ tự. Cấu trúc này thích hợp với leaderboard, bảng điểm, hàng đợi ưu tiên, lịch thực hiện tác vụ, truy vấn top-k và tìm theo khoảng điểm. Tuy vậy, khi ứng dụng cần thứ tự công bằng hoặc điểm có độ chính xác cao, có hai vấn đề cốt lõi:

- **Score** được Redis lưu dưới dạng **IEEE 754 binary64 (double)**. Không phải mọi số thập phân hay mọi số nguyên 64 bit đều được biểu diễn chính xác.
- Nếu hai member có **score bằng nhau**, Redis **sắp theo thứ tự từ điển nhị phân của member**, không theo thứ tự đưa vào và không theo thứ tự từ điển tiếng Việt.

Bài thuộc chương **Sorted Set** trong module Redis. Nội dung giúp thiết kế điểm số và quy tắc đồng điểm đúng với yêu cầu nghiệp vụ, từ leaderboard và bộ lập lịch đến Java client, Redis Cluster, TTL, persistence và chẩn đoán hiệu năng.

## 1. Mô hình dữ liệu và cách Redis sắp thứ tự

Cú pháp thường dùng:

~~~redis
ZADD key [NX|XX] [GT|LT] [CH] [INCR] score member [score member ...]
~~~

Ví dụ:

~~~bash
redis-cli DEL lab:zset:basic
redis-cli ZADD lab:zset:basic 250 alice 180 bob 250 carol 300 dave
redis-cli ZRANGE lab:zset:basic 0 -1 WITHSCORES
~~~

Thứ tự tăng dần theo cặp **(score, member)**:

~~~text
Member     Score
bob          180
alice        250
carol        250
dave         300
~~~

Điều cần phân biệt:

1. **Member là duy nhất** trong một Sorted Set; thêm lại cùng member sẽ cập nhật score (trừ khi dùng tùy chọn hạn chế), không tạo thêm bản sao.
2. **Score không duy nhất**; nhiều member có thể có cùng score.
3. Tiêu chí chính là **giá trị số của score**. Tiêu chí phụ là **chuỗi byte của member** khi score đồng nhất.
4. **ZRANGE** thường trả thứ tự tăng, còn **ZRANGE ... REV** trả thứ tự giảm theo cả score lẫn member.
5. Score không phải timestamp hoặc thứ tự thêm vào trừ khi ứng dụng chủ động mã hóa một giá trị như vậy.

~~~mermaid
flowchart TD
    A["So sánh hai member A và B"] --> B{"Score có khác nhau?"}
    B -->|Có| C["So sánh số thực score"]
    B -->|Không| D["So sánh byte của member"]
    C --> E["Tạo vị trí tăng hoặc giảm"]
    D --> E
~~~

**Không nhầm Sorted Set với danh sách giữ thứ tự insert.** Nếu alice được thêm sau carol nhưng cả hai cùng 250 điểm, Redis vẫn đặt alice trước carol trong thứ tự tăng.

## 2. Độ chính xác của score: IEEE 754 binary64

### 2.1. Số thập phân không luôn có biểu diễn nhị phân chính xác

Binary64 có độ chính xác hữu hạn. Một số như 0,5 hoặc 0,25 biểu diễn chính xác; số **0,1** và **0,2** nói chung không thể biểu diễn hoàn toàn chính xác dưới dạng nhị phân hữu hạn.

Một ví dụ dễ gặp:

~~~bash
redis-cli DEL lab:zset:decimal
redis-cli ZADD lab:zset:decimal 0.3 direct
redis-cli ZADD lab:zset:decimal 0 calculated
redis-cli ZINCRBY lab:zset:decimal 0.1 calculated
redis-cli ZINCRBY lab:zset:decimal 0.2 calculated
redis-cli ZSCORE lab:zset:decimal direct
redis-cli ZSCORE lab:zset:decimal calculated
redis-cli ZRANGE lab:zset:decimal 0 -1 WITHSCORES
~~~

Điểm **calculated** được cộng từ hai giá trị số thực. Trong binary64, tổng 0,1 + 0,2 thường xấp xỉ **0,30000000000000004**, trong khi score được nhập trực tiếp từ **0.3** có giá trị double khác. Chúng có thể **không đồng điểm** ở Redis dù giao diện cùng định dạng thành **0,30**.

~~~text
Theo số học thập phân: 0.1 + 0.2 = 0.3
Với binary64:         0.1 + 0.2 ≈ 0.30000000000000004
~~~

Redis không tự làm tròn theo hai chữ số thập phân và không áp dụng epsilon khi so sánh score. Nếu hai giá trị double khác nhau, chúng thuộc hai vị trí số khác nhau, dù chênh lệch rất nhỏ.

### 2.2. Điều đó ảnh hưởng đến truy vấn như thế nào?

Giả sử member A có score bằng double của 0.3, còn B có score bằng double gần 0.30000000000000004. Khi gọi:

~~~redis
ZRANGE key 0.3 0.3 BYSCORE
ZCOUNT key 0.3 0.3
~~~

Redis chỉ xét những member có score **chính xác nằm trong khoảng**. Nó không tự coi B tương đương 0.3 theo quy tắc làm tròn hiển thị.

**Bài học:** khi điểm yêu cầu chính xác theo đơn vị nhỏ nhất, hãy chuẩn hóa trước khi ghi (ví dụ **1234** thay cho **12,34 điểm**) chứ không dựa vào cách hiển thị score.

### 2.3. Các giá trị đặc biệt

Redis cho phép score **+inf** và **-inf** trong những ngữ cảnh hợp lệ. Giá trị **NaN** không phải score hợp lệ để lưu; những thao tác tạo NaN có thể báo lỗi.

~~~redis
ZADD lab:zset:infinity -inf lowest
ZADD lab:zset:infinity +inf highest
ZRANGE lab:zset:infinity -inf +inf BYSCORE
~~~

**-inf** và **+inf** cũng thường được dùng để chỉ ranh giới thấp nhất/cao nhất trong truy vấn theo score. Không dùng infinity như một mã trạng thái đặc biệt của nghiệp vụ nếu có cách biểu diễn rõ ràng hơn.

## 3. Miền số nguyên chính xác và giới hạn 2^53

Binary64 có **53 bit độ chính xác phần trị**. Redis có thể biểu diễn chính xác **mọi số nguyên** trong đoạn:

\[
[-2^{53},\;2^{53}]
\]

với:

\[
2^{53}=9\,007\,199\,254\,740\,992
\]

Bên ngoài khoảng đó, một số giá trị nguyên vẫn có biểu diễn chính xác, nhưng **không còn bảo đảm mọi số nguyên liền kề đều phân biệt được**.

~~~text
9007199254740992 = 2^53     -> biểu diễn chính xác
9007199254740993 = 2^53 + 1 -> không biểu diễn chính xác bằng binary64
9007199254740994 = 2^53 + 2 -> có thể biểu diễn chính xác
~~~

Quan sát trên Redis local:

~~~bash
redis-cli DEL lab:zset:limit53
redis-cli ZADD lab:zset:limit53 \
  9007199254740992 member-a \
  9007199254740993 member-b

redis-cli ZSCORE lab:zset:limit53 member-a
redis-cli ZSCORE lab:zset:limit53 member-b
redis-cli ZRANGE lab:zset:limit53 0 -1 WITHSCORES
~~~

Hai đầu vào khác nhau có thể cùng được lưu dưới score **9007199254740992** sau khi chuyển sang binary64, nên Redis áp dụng thứ tự **member-a** và **member-b** như một nhóm đồng điểm.

Phải phân biệt với Redis **String + INCR**, nơi thao tác bộ đếm dùng số nguyên có dấu 64 bit. Giới hạn **score của Sorted Set** không giống giới hạn **INCR của String**.

### 3.1. Timestamp và score tổng hợp

Timestamp mili giây trong giai đoạn hiện nay thường nằm trong vùng nguyên chính xác của binary64. Tuy nhiên, phép nhân để ghép thêm yếu tố phụ có thể vượt giới hạn:

~~~text
compositeScore = timestampMilliseconds * 10000 + sequence
~~~

Độ lớn thời gian nhân 10000 có thể vượt 2^53, gây mất khả năng phân biệt sequence liền nhau. Khi dùng công thức score tổng hợp, phải chứng minh ranh giới nhỏ nhất/lớn nhất và độ phân giải trong **toàn bộ vòng đời dự kiến**, không chỉ kiểm tra vài giá trị mẫu.

## 4. Phần tử đồng điểm: thứ tự từ điển nhị phân của member

Redis sử dụng so sánh từ điển **theo chuỗi byte**, không dùng locale của Java hay cơ chế collation tiếng Việt.

~~~bash
redis-cli DEL lab:zset:ties

redis-cli ZADD lab:zset:ties \
  100 bob \
  100 Alice \
  100 alice \
  100 carol \
  90 Zoe

redis-cli ZRANGE lab:zset:ties 0 -1 WITHSCORES
~~~

Thứ tự tăng mong đợi:

~~~text
Zoe       90
Alice    100
alice    100
bob      100
carol    100
~~~

Lấy theo thứ tự giảm:

~~~bash
redis-cli ZRANGE lab:zset:ties 0 -1 REV WITHSCORES
~~~

Kết quả:

~~~text
carol    100
bob      100
alice    100
Alice    100
Zoe       90
~~~

**REV đảo thứ tự đồng điểm**, không chỉ đảo thứ tự score.

### 4.1. Chữ hoa, chữ thường và số trong tên member

- **Alice** và **alice** là hai member khác nhau; byte ASCII của **A** nhỏ hơn **a**.
- **item10** có thể đứng trước **item2** theo so sánh byte, dù thứ tự số tự nhiên thì 2 nhỏ hơn 10.
- Các dạng mã hóa Unicode khác nhau có thể so sánh khác nhau dù cách hiển thị trông giống nhau.
- Redis không tự bỏ dấu tiếng Việt, đổi chữ hoa thành thường hoặc sắp theo từ điển tiếng Việt.

Vì thế, nếu mục tiêu là **xếp tên hiển thị theo ngôn ngữ**, cần collation phù hợp ở tầng ứng dụng, database hoặc một sort key được chuẩn hóa. Đối với leaderboard nội bộ, thường nên dùng **ID ổn định** làm member.

### 4.2. Không có quy tắc FIFO tự động

Nếu cùng score, việc gọi:

~~~text
ZADD key 10 carol
ZADD key 10 bob
ZADD key 10 alice
~~~

không làm thứ tự tăng là carol, bob, alice. Redis đặt **alice, bob, carol** vì member, bất kể thứ tự ba lệnh trên.

Nếu cập nhật một member từ score 8 lên 10, nó được đặt theo cặp **(10, member)** trong nhóm đồng điểm, không đứng cuối nhóm theo thời gian cập nhật.

## 5. Rank Redis khác hạng đồng điểm của nghiệp vụ

Các lệnh:

~~~redis
ZRANK key member
ZREVRANK key member
~~~

trả vị trí **bắt đầu từ 0** theo thứ tự tăng hoặc giảm. Trong nhóm đồng điểm, member vẫn được phân biệt bằng tie-breaker, vì vậy **ZRANK/ZREVRANK không trả cùng một rank cho tất cả người có cùng score**.

Với ví dụ ở phần 4:

| Member | Score | ZRANK (tăng) | ZREVRANK (giảm) |
| --- | ---: | ---: | ---: |
| Zoe | 90 | 0 | 4 |
| Alice | 100 | 1 | 3 |
| alice | 100 | 2 | 2 |
| bob | 100 | 3 | 1 |
| carol | 100 | 4 | 0 |

### 5.1. Ba quy tắc “hạng” không đồng nghĩa

Giả sử có bốn người, score theo thứ tự giảm là **100, 100, 100, 90**:

| Quy tắc | Hạng hiển thị |
| --- | --- |
| **Thứ tự vị trí Redis** | 1, 2, 3, 4 (tùy tie-break member) |
| **Competition rank** | 1, 1, 1, 4 |
| **Dense rank** | 1, 1, 1, 2 |

Redis cung cấp thứ tự và vị trí, nhưng không trực tiếp áp dụng competition/dense rank cho giao diện. Khi luật cuộc thi yêu cầu cùng điểm cùng hạng, ứng dụng phải định nghĩa phép tính phù hợp.

Competition rank giảm dần với score \(s\):

\[
\operatorname{rank}(s)=1+\#\{m:\operatorname{score}(m)>s\}
\]

Ví dụ:

~~~bash
redis-cli ZCOUNT lab:zset:ties '(100' +inf
# (integer) 0: không ai trên 100 điểm

redis-cli ZCOUNT lab:zset:ties 100 100
# (integer) 4: có bốn member bằng 100 điểm
~~~

Vậy bốn người cùng 100 điểm có competition rank **1**, Zoe 90 có rank **5**. Cần lưu ý nếu điểm đang thay đổi giữa lúc đọc ZSCORE và ZCOUNT, kết quả có thể không phải snapshot nhất quán.

## 6. ZRANGE và ZCOUNT khi nhiều member cùng score

### 6.1. Chọn theo thứ tự vị trí

~~~redis
ZRANGE key start stop [REV] [WITHSCORES]
~~~

Ví dụ:

~~~bash
redis-cli ZRANGE lab:zset:ties 0 2 WITHSCORES
# Zoe, Alice, alice

redis-cli ZRANGE lab:zset:ties 0 2 REV WITHSCORES
# carol, bob, alice
~~~

Hai lệnh chọn **ba vị trí đầu** của mỗi hướng, không chọn “mọi member cùng điểm”.

### 6.2. Chọn theo score

Trên Redis 6.2 trở lên:

~~~redis
ZRANGE key min max BYSCORE [WITHSCORES]
ZRANGE key max min BYSCORE REV [WITHSCORES]
~~~

Ví dụ:

~~~bash
redis-cli ZRANGE lab:zset:ties 100 100 BYSCORE WITHSCORES
# Alice, alice, bob, carol; tất cả có score 100

redis-cli ZCOUNT lab:zset:ties 100 100
# (integer) 4

redis-cli ZRANGE lab:zset:ties 90 100 BYSCORE WITHSCORES
# Zoe cùng nhóm score 100
~~~

Khi có **BYSCORE**, hai đối số là **ranh giới score**, không còn là chỉ số rank. Đừng nhầm **ZRANGE key 0 10** với **ZRANGE key 0 10 BYSCORE**.

Redis hỗ trợ ranh giới loại trừ bằng dấu **(** trước số:

~~~bash
redis-cli ZCOUNT lab:zset:ties '(90' 100
# 4: chỉ score lớn hơn 90 và không vượt 100

redis-cli ZCOUNT lab:zset:ties 90 '(100'
# 1: score từ 90 đến dưới 100
~~~

Nếu yêu cầu “bằng nhau đến 2 chữ số thập phân”, không thể suy ra từ **BYSCORE min=max** khi điểm đã bị làm tròn nhị phân không thống nhất.

### 6.3. ZRANGE BYLEX và ZSCAN

Với một Sorted Set mà **mọi member có cùng score**, có thể tìm theo chuỗi byte:

~~~bash
redis-cli DEL lab:zset:lex

redis-cli ZADD lab:zset:lex \
  0 000003:job-c \
  0 000001:job-a \
  0 000002:job-b

redis-cli ZRANGE lab:zset:lex - + BYLEX
# 000001:job-a, 000002:job-b, 000003:job-c
~~~

**BYLEX** hữu ích cho khoảng member khi có cùng score. Với nhiều score khác nhau, không được diễn giải BYLEX thành một chỉ mục từ điển toàn cục độc lập với score.

**ZSCAN** quét ZSet theo cursor để xử lý theo đợt nhưng **không bảo đảm thứ tự score/lex**. Muốn top-k hay xếp hạng cần dùng ZRANGE hoặc các lệnh rank phù hợp.

## 7. Cập nhật score và hình thành nhóm đồng điểm mới

### 7.1. ZADD thay đổi score của member hiện có

~~~bash
redis-cli DEL lab:zset:update
redis-cli ZADD lab:zset:update 10 alice 10 bob
redis-cli ZADD lab:zset:update 15 alice
redis-cli ZRANGE lab:zset:update 0 -1 WITHSCORES
# bob 10, alice 15
~~~

Khi thêm lại alice vào cùng Sorted Set, Redis **cập nhật score**, không tạo bản alice thứ hai. Nếu đổi alice về score 10, thứ tự tie-break theo tên member lại được áp dụng.

Thông thường ZADD trả số **member mới thêm**, không phải số score đã thay đổi. Tùy chọn **CH** thay đổi phép đếm để bao gồm member được thêm và cập nhật score.

### 7.2. NX, XX, GT và LT

| Tùy chọn | Ý nghĩa |
| --- | --- |
| **NX** | Chỉ thêm member mới; không cập nhật member hiện có |
| **XX** | Chỉ cập nhật member đã có |
| **GT** | Chỉ cập nhật member hiện có khi score mới lớn hơn score cũ |
| **LT** | Chỉ cập nhật member hiện có khi score mới nhỏ hơn score cũ |
| **CH** | Trả số member được thêm hoặc score bị thay đổi theo ngữ nghĩa của ZADD |

**GT/LT** có thể vẫn thêm member chưa tồn tại; không tự coi chúng là điều kiện chỉ cho update. Những tùy chọn này có giới hạn cách kết hợp theo cú pháp Redis, nên kiểm tra phiên bản đang dùng.

~~~bash
redis-cli ZADD lab:zset:update GT 12 alice
# Không giảm alice từ 15 về 12

redis-cli ZADD lab:zset:update GT 20 alice
# Cập nhật alice lên 20
~~~

### 7.3. ZINCRBY và sai số tích lũy

~~~redis
ZINCRBY key increment member
~~~

Lệnh cộng số thực vào score, phù hợp cộng điểm tích lũy, nhưng vẫn dùng binary64.

~~~bash
redis-cli DEL lab:zset:incr
redis-cli ZADD lab:zset:incr 0.3 direct 0 calculated
redis-cli ZINCRBY lab:zset:incr 0.1 calculated
redis-cli ZINCRBY lab:zset:incr 0.2 calculated
redis-cli ZRANGE lab:zset:incr 0 -1 WITHSCORES
~~~

Kết quả có thể khiến hai người dùng hiển thị **0,30 điểm** nhưng đứng khác nhóm score. Không xem phép cộng nhiều số thực trong ZINCRBY là phép cộng thập phân chính xác tuyệt đối.

## 8. Thiết kế tie-breaker theo yêu cầu nghiệp vụ

### 8.1. Chấp nhận thứ tự mặc định

Với leaderboard không có quy tắc phụ, score bằng nhau có thể hiển thị cùng hạng ở UI, còn thứ tự trong Redis được quyết định bởi member ID. Điều này đơn giản và xác định tại cùng một trạng thái dữ liệu.

### 8.2. Khi người đạt điểm trước phải đứng trước

Redis **không tự lưu thời điểm member đạt một mức score**. Thứ tự ZADD không trở thành tie-breaker thời gian.

Những lựa chọn khả thi:

1. Dùng **score là điểm chính**, member mã hóa **thời gian/sequence phụ và ID** theo một quy tắc từ điển có thể so sánh.
2. Giữ member là user ID, lưu **thời điểm đạt điểm** ở Hash/database, sắp theo tiêu chí nghiệp vụ ngoài ZSet hoặc dùng một chỉ mục phụ.
3. Mã hóa hai tiêu chí vào một **composite score** khi miền giá trị được chứng minh an toàn về độ chính xác và thứ tự.

Phải xác định **thời điểm đạt điểm** nghĩa là thời điểm nhận request, thời điểm Redis xử lý ZADD hay thời điểm trạng thái nghiệp vụ được xác nhận. Những mốc này có thể khác nhau.

### 8.3. FIFO khi nhiều job cùng mức ưu tiên

Giả sử score nhỏ hơn biểu thị ưu tiên cao hơn; dùng **ZPOPMIN** để nhận job. Để FIFO khi score bằng nhau, mã hóa member:

~~~text
000000000001:job-A
000000000002:job-B
000000000003:job-C
~~~

Nếu sequence tăng dần, được zero-pad với cùng độ dài và cấp duy nhất, thứ tự từ điển của member sẽ trùng thứ tự sequence:

~~~bash
redis-cli DEL lab:zset:fifo
redis-cli ZADD lab:zset:fifo \
  10 000000000003:job-C \
  10 000000000001:job-A \
  10 000000000002:job-B

redis-cli ZRANGE lab:zset:fifo 0 -1 WITHSCORES
# job-A, job-B, job-C theo prefix 000...001, 000...002, 000...003
~~~

Nếu chuyển sang **ZPOPMAX**, các member đồng score được chọn **theo thứ tự giảm**, nghĩa là sequence lớn hơn được chọn trước. Không giữ nguyên cách mã hóa FIFO mà không xét hướng pop.

**Đánh đổi:** member lúc này không còn chỉ là job ID. Để hủy/cập nhật job theo ID ban đầu, ứng dụng phải biết member đầy đủ hoặc duy trì ánh xạ. Hai member khác sequence nhưng cùng job ID vẫn là **hai phần tử riêng**; cần cơ chế idempotency nếu không cho phép enqueue trùng.

## 9. Fixed-point: biểu diễn điểm có độ phân giải cố định

Với score nghiệp vụ có **hai chữ số thập phân**, có thể nhân 100 và lưu **số nguyên đơn vị nhỏ nhất**:

| Điểm nghiệp vụ | Score Redis |
| ---: | ---: |
| 12,34 | 1234 |
| 12,35 | 1235 |
| -0,25 | -25 |
| 100,00 | 10000 |

Quy tắc:

\[
\mathrm{storedScore}=\mathrm{round}(\mathrm{businessValue}\times 10^p)
\]

với \(p\) là số chữ số thập phân cố định.

Nếu kết quả thuộc \([-2^{53}, 2^{53}]\), **các giá trị nguyên đã scale đều có biểu diễn chính xác** ở score double. Redis có thể so sánh đúng đơn vị nhỏ nhất, không phát sinh trạng thái 12,34 và 12,340000000000002 do các đường cộng thập phân khác nhau.

~~~bash
redis-cli DEL lab:zset:fixed
redis-cli ZADD lab:zset:fixed 1234 Alice 1234 Bob 1235 Carol
redis-cli ZRANGE lab:zset:fixed 0 -1 WITHSCORES
~~~

Nhưng fixed-point có các ràng buộc:

- **Quy tắc làm tròn** phải thống nhất giữa các service: HALF_UP, HALF_EVEN, v.v.
- **Scale** phải thống nhất. Điểm 12,34 với scale 100 không thể trộn cùng điểm 12,34 với scale 1000 trên cùng key.
- Cần kiểm tra tràn số hoặc vượt 2^53 sau nhân scale.
- Khi lấy dữ liệu về, chuyển score về đơn vị nghiệp vụ theo đúng scale.

Đối với sổ cái tiền tệ hoặc nghiệp vụ cần giao dịch và kiểm toán, chỉ dùng fixed-point trong Redis Sorted Set **không đủ** để đảm bảo độ bền, atomicity liên hệ với database và exactly-once. Hãy chọn nguồn sự thật với kiểu dữ liệu và giao dịch phù hợp.

## 10. Score tổng hợp: đừng đánh đổi thứ tự để lấy tiện lợi

Một công thức quen thuộc:

~~~text
compositeScore = primary * SCALE + secondary
~~~

Để thứ tự đúng, phải đảm bảo:

1. **secondary** nằm trong khoảng đã dự kiến; nếu SCALE = 1000, secondary không được vượt ranh giới làm chồng nhóm primary.
2. Composite score là số hữu hạn và, nếu muốn chính xác từng đơn vị, vẫn nằm trong vùng số nguyên chính xác 2^53.
3. Chiều sort đúng: ZRANGE/ZPOPMIN chọn score nhỏ; ZRANGE REV/ZPOPMAX chọn lớn.
4. Biểu diễn số âm, dấu, cách giải mã và thay đổi phiên bản đều có quy tắc.
5. Không có hai cặp primary/secondary khác nhau bị biến thành cùng double do làm tròn.

Ví dụ lỗi miền giá trị:

~~~text
primary = 1, secondary = 1200, SCALE = 1000 -> 2200
primary = 2, secondary = 0,    SCALE = 1000 -> 2000
~~~

Nếu primary nhỏ hơn phải đứng trước, hai kết quả này đảo thứ tự mong muốn. Vì thế score tổng hợp cần được **chứng minh bằng ràng buộc toán học**, không chỉ được thử bằng một vài sample.

## 11. Top-N và quy tắc mở rộng nhóm đồng điểm

Leaderboard:

~~~bash
redis-cli DEL lab:zset:leaderboard
redis-cli ZADD lab:zset:leaderboard \
  150 alice 150 bob 150 carol 120 dave 100 erin
~~~

Top 2 theo vị trí:

~~~bash
redis-cli ZRANGE lab:zset:leaderboard 0 1 REV WITHSCORES
# carol 150, bob 150
~~~

**Alice** cũng có 150 điểm nhưng không xuất hiện vì ZRANGE trả đúng **hai vị trí**.

Nếu quy tắc là “top 2 nhưng lấy **tất cả** người đồng điểm với người đứng thứ hai”, ứng dụng cần:

1. Lấy top 2 và score biên từ member thứ hai.
2. Lấy các member có score **lớn hơn hoặc bằng score biên**.
3. Hiển thị cùng hạng hoặc thứ tự phụ đúng nghiệp vụ.

Ví dụ biên là 150:

~~~bash
redis-cli ZRANGE lab:zset:leaderboard +inf 150 BYSCORE REV WITHSCORES
# carol, bob, alice (cùng score 150)
~~~

Nếu có hàng triệu người ở cùng score biên, việc “bao gồm tất cả” có thể trả kết quả cực lớn; cần quy định giới hạn và phương thức phân trang hợp lý.

**Tính nhất quán:** điểm có thể thay đổi giữa hai lần đọc. Tie-breaker theo member xác định thứ tự **tại một trạng thái cụ thể**, nhưng không đóng băng leaderboard khi các client đang cập nhật. Nếu cần snapshot nhất quán, xem xét đọc một lần bằng logic phía Redis và cơ chế version/snapshot phù hợp.

## 12. Sorted Set làm hàng đợi ưu tiên và lịch chạy

Ví dụ:

~~~text
Score  = dueTimestampMillis
Member = job ID
~~~

~~~bash
redis-cli DEL lab:zset:scheduler
redis-cli ZADD lab:zset:scheduler \
  1800000000000 job-B \
  1800000000000 job-A \
  1800000001000 job-C

redis-cli ZRANGE lab:zset:scheduler 0 -1 WITHSCORES
# job-A, job-B, job-C
~~~

Hai job cùng thời điểm được phép chạy đứng theo **member**, không theo thứ tự enqueue. Nếu nghiệp vụ yêu cầu FIFO khi cùng thời điểm, dùng prefix sequence như phần 8.3.

### 12.1. ZPOPMIN và ZPOPMAX

~~~redis
ZPOPMIN key [count]
ZPOPMAX key [count]
~~~

- **ZPOPMIN** lấy và xóa phần tử score nhỏ nhất, với tie-break member nhỏ nhất.
- **ZPOPMAX** lấy và xóa phần tử score lớn nhất, với tie-break member lớn nhất.
- Mỗi pop là thao tác nguyên tử ở Redis, nhưng **không có ACK xử lý công việc**.

Nếu worker pop rồi crash, phần tử đã rời Sorted Set; Redis không tự đưa job trở lại vì chưa hoàn tất xử lý. Với công việc quan trọng, cần cơ chế pending/processing, xác nhận và requeue, hoặc cân nhắc Redis Streams và consumer groups.

### 12.2. Không pop job ở tương lai

Nếu score là **thời điểm chạy**, một lệnh ZPOPMIN đơn giản sẽ lấy phần tử nhỏ nhất **dù nó chưa đến hạn**. Worker nên kiểm tra score với thời gian hiện tại và chỉ lấy/xóa job khi đủ hạn.

Khi nhiều worker cùng chạy, thao tác **kiểm tra rồi xóa** cần nguyên tử, ví dụ một Lua script trên key Sorted Set đó. Hai lệnh **ZRANGE → ZREM** tách rời có thể tạo race: nhiều worker cùng thấy một job hoặc một worker xóa nhầm sau khi score đã đổi.

Nếu script cần thêm key sequence/trạng thái, trên Redis Cluster phải bố trí các key cùng hash slot. Đồng thời cần xác định đơn vị thời gian, đồng hồ nguồn, retry/idempotency và độ bền dữ liệu.

## 13. Java/Spring Data Redis: chuẩn hóa trước khi ghi score

### 13.1. Bảo vệ miền số nguyên chính xác

Ví dụ Java 17+ với **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

public final class LeaderboardScoreService {
    private static final long MAX_EXACT = 9_007_199_254_740_992L;
    private final StringRedisTemplate redis;

    public LeaderboardScoreService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public boolean addScaledScore(String key, String member, long scaledScore) {
        if (scaledScore < -MAX_EXACT || scaledScore > MAX_EXACT) {
            throw new IllegalArgumentException(
                "Score cannot represent every adjacent integer exactly"
            );
        }

        Boolean created =
            redis.opsForZSet().add(key, member, (double) scaledScore);

        // true ở đây thường thể hiện member mới được thêm.
        // Không coi false là chắc chắn lệnh cập nhật điểm thất bại.
        return Boolean.TRUE.equals(created);
    }
}
~~~

Nên so sánh trực tiếp biên dương và âm thay vì dùng **Math.abs(long)**, vì Math.abs(Long.MIN_VALUE) không thể trả một số long dương tương ứng.

### 13.2. Tính điểm decimal bằng BigDecimal

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("12.345");
BigDecimal normalized =
    input.setScale(2, RoundingMode.HALF_UP);

long scaled = normalized
    .movePointRight(2)
    .longValueExact();

// input 12.345 -> normalized 12.35 -> scaled 1235
~~~

Sau đó kiểm tra scaled trong khoảng \([-2^{53},2^{53}]\) rồi ghi score bằng double. **BigDecimal → double trực tiếp** không giữ nguyên mọi chữ số thập phân; BigDecimal chỉ giúp khi ứng dụng thực hiện tính toán và chuẩn hóa **trước** khi chuyển sang kiểu score.

### 13.3. Đọc top-k và tránh nhầm rank

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ZSetOperations;

public final class LeaderboardQueryService {
    private final StringRedisTemplate redis;

    public LeaderboardQueryService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public record Entry(String member, double score) {}

    public List<Entry> top(String key, long limit) {
        if (limit <= 0) {
            return List.of();
        }

        Set<ZSetOperations.TypedTuple<String>> rows =
            redis.opsForZSet().reverseRangeWithScores(key, 0, limit - 1);

        if (rows == null) {
            return List.of();
        }

        List<Entry> result = new ArrayList<>();
        for (ZSetOperations.TypedTuple<String> row : rows) {
            if (row.getValue() != null && row.getScore() != null) {
                result.add(new Entry(row.getValue(), row.getScore()));
            }
        }
        return result;
    }
}
~~~

API range trả dữ liệu theo quy tắc sắp xếp của Redis. **Đừng sắp lại chỉ bằng score** nếu muốn giữ tie-breaker mặc định. Nếu bảng xếp hạng yêu cầu competition rank, cần thêm cách tính hạng từ score và số người có điểm cao hơn; kết quả top-k này chưa làm việc đó.

## 14. Redis Cluster, tính bền và hiệu năng

### 14.1. Hash slot

Một Sorted Set key thuộc một hash slot trên Redis Cluster; lệnh ZADD, ZRANGE, ZSCORE thường làm việc trên một key. Một leaderboard nóng có thể dồn tải vào một primary.

Nếu script cần đồng thời **cấp sequence và thêm job**:

~~~text
queue:{tenant42}:seq
queue:{tenant42}:priority
~~~

Hai key dùng hash tag **{tenant42}** để cùng slot. Không dùng cùng hash tag cho tất cả tenant nếu điều đó tạo hot slot và làm mất khả năng phân phối tải.

### 14.2. Replication và persistence

Redis replication thường bất đồng bộ. Một cập nhật điểm, sequence hoặc pop có thể được primary xác nhận trước khi xuất hiện bền vững ở mọi replica. Sau failover, trạng thái Sorted Set có thể khác điều ứng dụng đã thấy.

Do đó, điểm số quan trọng cần có nguồn sự thật, chiến lược AOF/RDB, backup, replication và đối soát phù hợp. Việc một lệnh ZADD/ZPOPMIN nguyên tử **không đảm bảo nghiệp vụ exactly-once** hay khả năng khôi phục trạng thái qua mọi sự cố.

### 14.3. TTL và eviction

TTL áp dụng cho **toàn bộ Sorted Set key**, không áp dụng riêng từng member:

~~~bash
redis-cli EXPIRE lab:zset:leaderboard 3600
~~~

Key có thể bị xóa cả bảng sau 3600 giây; không chỉ một người chơi. Nếu cần từng phần tử hết hạn, có thể dùng timestamp làm score và tác vụ xóa theo range hoặc thiết kế metadata, không trông đợi Redis tự expire từng member.

Với chính sách **allkeys-lru**, Sorted Set có thể bị eviction ngay cả khi không có TTL. Không dùng một leaderboard/cache có thể bị evict làm nguồn sự thật duy nhất cho các dữ liệu yêu cầu tính chính xác dài hạn.

### 14.4. Chọn lệnh đúng để giới hạn tải

| Nhu cầu | Lệnh phù hợp | Lưu ý |
| --- | --- | --- |
| Điểm của một member | **ZSCORE** | Tránh tải toàn bộ ZSet |
| Số member | **ZCARD** | Không cho biết có bao nhiêu score khác nhau |
| Top N | **ZRANGE ... REV WITHSCORES** | Có thể cắt giữa nhóm đồng điểm |
| Số người trong một khoảng score | **ZCOUNT** | Biên mở/dóng cần chính xác |
| Tất cả người đồng điểm | **ZRANGE s s BYSCORE** | Có thể trả tập rất lớn |
| Duyệt xử lý batch | **ZSCAN** | Không có thứ tự ổn định theo score |
| Lấy job nhỏ/lớn nhất | **ZPOPMIN/ZPOPMAX** | Không có ACK và chưa xét đến hạn |

Không trả hàng triệu member chỉ vì muốn tính một con số, và không dựa vào thứ tự kết quả ZSCAN để hiển thị thứ hạng.

## 15. Chẩn đoán các lỗi điển hình

~~~bash
redis-cli TYPE lab:zset:ties
redis-cli ZCARD lab:zset:ties
redis-cli ZSCORE lab:zset:ties Alice
redis-cli ZRANGE lab:zset:ties 0 -1 WITHSCORES
redis-cli ZRANGE lab:zset:ties 0 -1 REV WITHSCORES
redis-cli ZRANK lab:zset:ties Alice
redis-cli ZREVRANK lab:zset:ties Alice
redis-cli ZCOUNT lab:zset:ties 100 100
redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Hai điểm hiển thị 0,30 nhưng có thứ tự khác | Lỗi làm tròn binary64 | Dùng ZSCORE, chuẩn hóa fixed-point |
| Hai score lớn khác nhau đầu vào trở thành bằng nhau | Vượt vùng nguyên chính xác 2^53 | Kiểm tra chuyển đổi double và miền điểm |
| Member đồng điểm không theo thời gian thêm | Redis so member theo byte | Mã hóa tie-breaker hoặc metadata |
| Chữ hoa, chữ thường sắp không theo người dùng | Không có locale-aware collation | Chuẩn hóa ID hoặc dùng sort key khác |
| ZREVRANK của người đồng điểm khác nhau | Rank là vị trí riêng | Tính competition/dense rank nghiệp vụ |
| Top N bỏ sót người đồng điểm ở ranh giới | Cắt theo vị trí, không theo nhóm score | Mở rộng theo score biên |
| ZSCAN trả thứ tự bất thường | ZSCAN không cam kết thứ tự | Dùng ZRANGE |
| ZPOPMAX lấy job với prefix mới nhất trước | Member đồng điểm so giảm dần | Xem lại hướng pop hoặc mã hóa prefix |
| Rank chuyển giữa hai lần đọc | Điểm cập nhật đồng thời | Version/snapshot hoặc contract eventual consistency |
| Mất cập nhật sau failover | Replication/persistence chưa đủ | Đối soát với nguồn sự thật, đánh giá độ bền |

## 16. Bài thực hành

Thực hành trên Redis local hoặc staging, dùng prefix **lab:**. Không sửa dữ liệu production.

### Bài 1 — Thứ tự tăng/giảm khi đồng điểm

~~~bash
redis-cli DEL lab:zset:test-order
redis-cli ZADD lab:zset:test-order 5 delta 5 Beta 5 alpha 5 charlie
redis-cli ZRANGE lab:zset:test-order 0 -1 WITHSCORES
redis-cli ZRANGE lab:zset:test-order 0 -1 REV WITHSCORES
~~~

Dự đoán thứ tự của bốn member theo hai hướng, giải thích sự khác biệt giữa **Beta** và **alpha**.

### Bài 2 — Sai số 0,1 + 0,2

~~~bash
redis-cli DEL lab:zset:test-decimal
redis-cli ZADD lab:zset:test-decimal 0.3 direct 0 calculated
redis-cli ZINCRBY lab:zset:test-decimal 0.1 calculated
redis-cli ZINCRBY lab:zset:test-decimal 0.2 calculated
redis-cli ZSCORE lab:zset:test-decimal direct
redis-cli ZSCORE lab:zset:test-decimal calculated
redis-cli ZCOUNT lab:zset:test-decimal 0.3 0.3
~~~

Quan sát ZSCORE và giải thích vì sao điểm thập phân hiển thị bằng nhau chưa chắc đồng điểm theo Redis.

### Bài 3 — Ranh giới 2^53

~~~bash
redis-cli DEL lab:zset:test-integers
redis-cli ZADD lab:zset:test-integers \
  9007199254740992 alpha \
  9007199254740993 beta
redis-cli ZSCORE lab:zset:test-integers alpha
redis-cli ZSCORE lab:zset:test-integers beta
~~~

Đề xuất cách lưu ID 64 bit chính xác mà không đưa toàn bộ giá trị ấy vào score Sorted Set.

### Bài 4 — Đồng điểm và FIFO

~~~bash
redis-cli DEL lab:zset:test-fifo
redis-cli ZADD lab:zset:test-fifo \
  10 000003:job-c \
  10 000001:job-a \
  10 000002:job-b

redis-cli ZRANGE lab:zset:test-fifo 0 -1
redis-cli ZPOPMIN lab:zset:test-fifo
~~~

Giải thích vì sao job-a được chọn trước, và chuyện gì xảy ra với thứ tự đồng điểm nếu đổi sang ZPOPMAX.

### Bài 5 — Xếp hạng thi đấu

~~~bash
redis-cli DEL lab:zset:test-ranks
redis-cli ZADD lab:zset:test-ranks 100 alice 100 bob 100 carol 90 dave
~~~

Tính **ZREVRANK** cho từng người, competition rank, dense rank, và top 2 bao gồm mọi người đồng điểm với vị trí thứ hai.

### Bài 6 — Java fixed-point

Một điểm đầu vào **12.345** cần làm tròn HALF_UP thành **12.35**. Hãy dùng BigDecimal chuyển thành scaled integer **1235**, xác minh biên 2^53, ghi score và hiển thị lại chính xác hai chữ số. Thử một đầu vào vượt giới hạn để bảo đảm ứng dụng báo lỗi thay vì âm thầm mất độ chính xác.

### Bài 7 — Thiết kế lịch chạy cho nhiều worker

Giả sử job có score là timestamp mili giây, hai job có thể cùng hạn và worker có thể crash sau khi pop. Hãy chọn cách mã hóa member cho FIFO, cách cấp sequence an toàn, cơ chế kiểm tra job đủ hạn, xử lý pending/ACK/retry và những vấn đề Redis Cluster/hash slot cần kiểm tra.

### Câu hỏi tự đánh giá

1. Vì sao Redis không thể lưu chính xác mọi số thập phân làm score?
2. 2^53 có nghĩa mọi số nguyên lớn hơn đều mất chính xác hay chỉ không đảm bảo mọi số liền kề?
3. Khi score bằng nhau, Redis so sánh thuộc tính nào của member?
4. Vì sao thứ tự thêm member không bảo đảm FIFO trong Sorted Set?
5. ZREVRANK có trả cùng rank cho hai người đồng điểm không?
6. Phân biệt rank Redis, competition rank và dense rank.
7. **ZRANGE key 0 10** khác **ZRANGE key 0 10 BYSCORE** thế nào?
8. Vì sao ZSCAN không thể làm API top-k có thứ tự?
9. Khi nào BYLEX phù hợp và khi nào không nên dùng?
10. Có thể mã hóa tiêu chí phụ trong member như thế nào?
11. Vì sao ZPOPMAX có thứ tự tie ngược với ZPOPMIN?
12. Công thức score tổng hợp có những ràng buộc nào?
13. Fixed-point giúp tránh loại sai số nào và vẫn không giải quyết loại lỗi nào?
14. Vì sao top N có thể bỏ sót người đồng điểm ở ranh giới?
15. Lệnh ZPOPMIN có tự xác nhận công việc xử lý thành công không?
16. Redis Cluster yêu cầu gì khi Lua cần hai key sequence và priority?

**Điểm cần nhớ:** Sorted Set sử dụng **score binary64** và **member theo thứ tự byte** để phá hòa khi đồng điểm. Muốn hệ thống đúng, hãy xác định độ phân giải và miền score, chuẩn hóa các giá trị thập phân khi cần, không nhầm **thứ tự vị trí** với **hạng đồng điểm**, và chủ động thiết kế tie-breaker nếu yêu cầu khác thứ tự từ điển mặc định. Khi dùng trong Java, hàng đợi ưu tiên hoặc Redis Cluster, các quy tắc này phải được kết hợp với idempotency, persistence và cơ chế khôi phục phù hợp.
