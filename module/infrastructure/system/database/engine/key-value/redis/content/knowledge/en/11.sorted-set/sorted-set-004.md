# ZRANGE theo thứ hạng, điểm số và thứ tự từ điển

**Sorted Set (ZSet)** của Redis lưu các **member duy nhất**, mỗi member gắn với một **score** kiểu số thực. Redis sắp xếp tăng dần theo score; nếu nhiều member cùng score, chúng được sắp xếp theo **thứ tự từ điển của các byte member**. Vì vậy, Sorted Set phù hợp với bảng xếp hạng, truy vấn trong khoảng điểm, danh sách sự kiện theo thời gian hoặc danh sách có thứ tự.

`ZRANGE` là lệnh đọc một khoảng phần tử của Sorted Set. Điểm quan trọng là từ **Redis 6.2**, `ZRANGE` không chỉ đọc theo **thứ hạng (rank)** mà còn hỗ trợ đọc theo **khoảng điểm (BYSCORE)** và **khoảng từ điển (BYLEX)**. Kết hợp với `REV`, `LIMIT` và `WITHSCORES`, một lệnh có thể giải quyết nhiều kiểu truy vấn khác nhau. Nhưng nếu nhầm **rank với score**, đảo sai hai đầu khi dùng `REV`, hoặc dùng `BYLEX` trên các score khác nhau, kết quả sẽ không như dự kiến.

Bài học thuộc chương **Sorted Set**, mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Sau bài, người học cần lựa chọn đúng chế độ `ZRANGE`, biết tính ranh giới bao gồm/loại trừ, xử lý các trường hợp điểm bằng nhau, phân trang và đo tải. Các ví dụ phục vụ quá trình học thiết kế khóa, TTL, cache, giao dịch, replication, Redis Cluster và ứng dụng Java.

## 1. Mô hình dữ liệu và cách Redis sắp xếp member

Giả sử một khóa học có năm học viên và điểm:

| Member | Score |
| --- | ---: |
| `anna` | 70 |
| `binh` | 90 |
| `chi` | 90 |
| `dung` | 95 |
| `ha` | 100 |

Tạo dữ liệu trong Redis CLI trên môi trường thực hành riêng:

```redis
DEL lab:zrange:course:42
ZADD lab:zrange:course:42 70 anna 90 binh 90 chi 95 dung 100 ha
ZCARD lab:zrange:course:42
ZRANGE lab:zrange:course:42 0 -1 WITHSCORES
```

`ZCARD` trả **5**. Kết quả `ZRANGE 0 -1 WITHSCORES` theo thứ tự là **anna (70), binh (90), chi (90), dung (95), ha (100)**.

```text
Rank tăng dần   0        1        2        3        4
Member         anna     binh     chi      dung     ha
Score           70       90       90       95      100
                         └── Hai score bằng nhau ──┘
                             binh đứng trước chi
```

Hai member có cùng score 90 không được xếp ngẫu nhiên: theo thứ tự từ điển byte, `binh` đứng trước `chi`. Redis phân biệt chữ hoa/thường và các byte UTF-8; nó không tự dùng quy tắc sắp xếp theo ngôn ngữ tiếng Việt hoặc theo bảng chữ cái có dấu do ứng dụng lựa chọn.

`ZADD` cập nhật score nếu member đã có; **không tạo bản sao thứ hai**. Nếu cần hai dòng nghiệp vụ có tên giống nhau nhưng là hai thực thể khác nhau, hãy chọn member là **ID ổn định, duy nhất**, không dùng nhãn hiển thị làm định danh.

## 2. Cú pháp ZRANGE và các chế độ

Từ Redis 6.2, cú pháp tổng quát:

```text
ZRANGE key start stop [BYSCORE | BYLEX] [REV] [LIMIT offset count] [WITHSCORES]
```

Ý nghĩa từng thành phần:

| Thành phần | Chức năng |
| --- | --- |
| `key` | Khóa chứa Sorted Set cần đọc |
| `start`, `stop` | Hai đầu khoảng; ý nghĩa **phụ thuộc chế độ** |
| Không có `BYSCORE`/`BYLEX` | Diễn giải `start` và `stop` là **chỉ số thứ hạng** (mặc định) |
| `BYSCORE` | Diễn giải hai đầu là **score tối thiểu/tối đa**, hoặc ngược lại nếu có `REV` |
| `BYLEX` | Diễn giải hai đầu là **mốc member theo từ điển**, hoặc ngược lại nếu có `REV` |
| `REV` | Đọc theo **chiều giảm dần**, làm thay đổi cách hiểu hai đầu khoảng |
| `LIMIT offset count` | Bỏ qua `offset` phần tử và trả tối đa `count` phần tử trong chế độ `BYSCORE` hoặc `BYLEX` |
| `WITHSCORES` | Trả cả member lẫn score của chúng |

**Giới hạn cú pháp cần nhớ:**

- `BYSCORE` và `BYLEX` **loại trừ nhau**; một lần gọi không thể vừa lọc score vừa lấy khoảng từ điển theo hai chế độ đó.
- `LIMIT` chỉ dùng với `BYSCORE` hoặc `BYLEX`, **không áp dụng cho chế độ rank mặc định**. Để lấy trang theo rank, đặt `start`/`stop` trực tiếp.
- `WITHSCORES` bổ sung score trong kết quả, nhưng **không thay đổi điều kiện lọc hoặc thứ tự**.
- Với Redis **trước 6.2**, `ZRANGE key start stop` dùng theo rank; các biến thể `BYSCORE`/`BYLEX`/`REV` trong `ZRANGE` chưa có. Phiên bản cũ dùng những lệnh riêng như `ZRANGEBYSCORE`, `ZRANGEBYLEX` hoặc `ZREVRANGE`.

Có thể kiểm tra server:

```redis
INFO server
COMMAND INFO ZRANGE
```

Hãy xem `redis_version` của **server đang phục vụ ứng dụng**, không chỉ phiên bản `redis-cli` trên máy. Khi thử chế độ mới trên Redis cũ, một lệnh nhận diện được như `ZRANGE` vẫn có thể báo lỗi cú pháp vì **option** chưa được hỗ trợ.

## 3. ZRANGE theo rank: truy vấn vị trí trong bảng xếp hạng

Không dùng `BYSCORE`/`BYLEX` thì `start` và `stop` là các vị trí **đánh số từ 0** trong thứ tự score tăng dần. `stop` **được bao gồm** (*inclusive*), khác với nhiều hàm `substring(start, endExclusive)` ở Java.

```redis
ZRANGE lab:zrange:course:42 0 2
ZRANGE lab:zrange:course:42 2 4 WITHSCORES
ZRANGE lab:zrange:course:42 0 -1
ZRANGE lab:zrange:course:42 -2 -1
ZRANGE lab:zrange:course:42 0 2 REV
ZRANGE lab:zrange:course:42 0 1 REV WITHSCORES
```

| Lệnh | Member theo thứ tự trả về | Lý do |
| --- | --- | --- |
| `ZRANGE k 0 2` | anna, binh, chi | Ba rank đầu của chiều tăng |
| `ZRANGE k 2 4` | chi, dung, ha | Rank 2 tới 4, gồm cả rank 4 |
| `ZRANGE k 0 -1` | anna, binh, chi, dung, ha | `-1` là phần tử cuối |
| `ZRANGE k -2 -1` | dung, ha | Hai phần tử cuối của chiều tăng |
| `ZRANGE k 0 2 REV` | ha, dung, chi | Ba rank đầu của chiều **giảm** |
| `ZRANGE k 0 1 REV` | ha, dung | Hai member điểm cao nhất |

Trong bảng, `k` chỉ là ký hiệu viết ngắn cho `lab:zrange:course:42`; để chạy lệnh thực, dùng đúng tên khóa đầy đủ như khối Redis CLI phía trên.

### Chỉ số âm

Ở chế độ rank, `-1` chỉ phần tử cuối, `-2` là phần tử áp cuối. Redis xử lý các chỉ số vượt giới hạn và có thể trả danh sách rỗng nếu không có phần tử thuộc khoảng:

```redis
ZRANGE lab:zrange:course:42 100 120
ZRANGE lab:zrange:course:42 3 1
ZRANGE lab:zrange:course:42 -100 -1
```

Hai lệnh đầu trả kết quả rỗng; lệnh cuối lấy được toàn bộ năm member vì ranh giới âm rất nhỏ được giới hạn về đầu danh sách. Không viết logic ứng dụng dựa vào giả định “khoảng ngoài giới hạn sẽ báo lỗi”.

### REV khi lọc rank

`REV` đảo thứ tự xem xét trước khi áp dụng rank:

```text
Tăng dần:    anna(0) binh(1) chi(2) dung(3) ha(4)
Giảm dần:    ha(0) dung(1) chi(2) binh(3) anna(4)
```

Vì thế `ZRANGE key 0 2 REV` **không** phải “lấy ba phần tử thấp nhất rồi đảo lại”; nó chọn **ba phần tử cao nhất** theo chiều giảm dần. Khi cùng score, thứ tự từ điển cũng đảo: ở score 90, `chi` đứng trước `binh` trong chiều `REV`.

Để biết thứ hạng một member, dùng `ZRANK` hoặc `ZREVRANK`. Những lệnh này cũng đánh số từ 0; nếu member không tồn tại, chúng trả nil/null.

```redis
ZRANK lab:zrange:course:42 chi
ZREVRANK lab:zrange:course:42 chi
ZSCORE lab:zrange:course:42 chi
```

Trong ví dụ, `ZRANK chi` là 2, `ZREVRANK chi` cũng là 2, `ZSCORE chi` là 90. Hai rank trùng nhau ở đây chỉ là đặc điểm của tập năm phần tử; không phải quy tắc tổng quát.

## 4. ZRANGE BYSCORE: lọc khoảng điểm thay vì vị trí

Khi có `BYSCORE`, hai đối số không còn là chỉ số vị trí mà là **mốc score**. Theo mặc định, Redis duyệt từ **score thấp lên cao**:

```redis
ZRANGE lab:zrange:course:42 90 100 BYSCORE
ZRANGE lab:zrange:course:42 90 100 BYSCORE WITHSCORES
ZRANGE lab:zrange:course:42 91 99 BYSCORE
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE
```

| Khoảng score | Kết quả | Diễn giải |
| --- | --- | --- |
| `90 100` | binh, chi, dung, ha | Bao gồm cả 90 và 100 |
| `91 99` | dung | Chỉ score 95 thuộc khoảng |
| `-inf +inf` | Tất cả member theo score tăng | Khoảng không giới hạn hai đầu |

Mặc định, hai đầu score **đều được bao gồm**. Muốn **loại trừ** một đầu, thêm dấu `(` ngay trước mốc số, ví dụ `(90` (không có dấu cách ở giữa):

```redis
ZRANGE lab:zrange:course:42 (90 100 BYSCORE
ZRANGE lab:zrange:course:42 90 (100 BYSCORE
ZRANGE lab:zrange:course:42 (90 (100 BYSCORE
```

Kết quả lần lượt là:

1. `(90 100` → **dung, ha**: score phải lớn hơn 90, nhưng được bằng 100.
2. `90 (100` → **binh, chi, dung**: cho phép bằng 90 nhưng nhỏ hơn 100.
3. `(90 (100` → **dung**: phải lớn hơn 90 và nhỏ hơn 100.

### REV với BYSCORE: đảo cả thứ tự hai mốc

**Đây là lỗi cú pháp/ngữ nghĩa thường gặp:** với `BYSCORE REV`, đối số đầu phải là **score tối đa**, đối số sau là **score tối thiểu**:

```redis
ZRANGE lab:zrange:course:42 100 90 BYSCORE REV
ZRANGE lab:zrange:course:42 100 (90 BYSCORE REV WITHSCORES
```

Lệnh đầu trả **ha, dung, chi, binh**: score 100 → 95 → 90, và hai member score 90 đi theo thứ tự từ điển giảm dần. Lệnh thứ hai loại trừ score 90 nên chỉ còn **ha, dung**.

Không thay hai mốc bằng `90 100 BYSCORE REV` rồi mong Redis “tự đảo kết quả”: hai đầu khi `REV` được hiểu theo hướng **max → min**, nên cách nhập đó không biểu diễn khoảng mong muốn.

### LIMIT: lấy một phần kết quả của khoảng score

`LIMIT offset count` bỏ qua `offset` phần tử **sau khi chọn khoảng và chiều duyệt** rồi trả tối đa `count` phần tử:

```redis
ZRANGE lab:zrange:course:42 90 100 BYSCORE LIMIT 0 2
ZRANGE lab:zrange:course:42 90 100 BYSCORE LIMIT 1 2
ZRANGE lab:zrange:course:42 100 90 BYSCORE REV LIMIT 1 2
```

- `LIMIT 0 2` → **binh, chi**.
- `LIMIT 1 2` → **chi, dung**.
- `BYSCORE REV LIMIT 1 2` → **dung, chi** (bỏ qua ha trong chiều giảm).

Đơn vị của `offset` ở đây là **số phần tử bỏ qua**, không phải score; `count` là số member muốn trả, không phải vị trí stop. Một offset cực lớn có thể buộc Redis duyệt nhiều phần tử trước khi đến trang cần lấy, nên phân trang theo offset không phải lúc nào cũng tối ưu ở bảng xếp hạng khổng lồ.

## 5. ZRANGE BYLEX: truy vấn theo thứ tự từ điển

`BYLEX` chọn khoảng dựa trên **byte của member**, không dựa trên score. Quy tắc thực hành quan trọng: **chỉ dựa vào thứ tự BYLEX khi các member của Sorted Set có cùng score**. Nếu score khác nhau, thứ tự nền vẫn phụ thuộc score, nên kết quả lọc theo từ điển **không được xác định theo ý nghĩa mong muốn**.

Tạo một Sorted Set **riêng** để thực hành các tiền tố tên, tất cả score bằng 0:

```redis
DEL lab:zrange:lex:names
ZADD lab:zrange:lex:names 0 alice 0 anna 0 bob 0 brian 0 clara 0 dan
ZRANGE lab:zrange:lex:names 0 -1
ZRANGE lab:zrange:lex:names - + BYLEX
```

Cả hai lệnh đọc đều trả theo thứ tự: **alice, anna, bob, brian, clara, dan**.

Trong chế độ `BYLEX`:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `-` | Mốc thấp nhất có thể theo từ điển |
| `+` | Mốc cao nhất có thể theo từ điển |
| `[x` | Bao gồm mốc member `x` (*inclusive*) |
| `(x` | Loại trừ mốc member `x` (*exclusive*) |

Dấu `[`/`(` là **một phần của đối số** gửi cho Redis; không được bỏ ký tự đó khi muốn dùng một mốc cụ thể. Ký hiệu `-` và `+` không có nghĩa là score âm vô cực/dương vô cực ở chế độ này; chúng là biên từ điển.

```redis
ZRANGE lab:zrange:lex:names [b [d BYLEX
ZRANGE lab:zrange:lex:names (bob [d BYLEX
ZRANGE lab:zrange:lex:names - [bob BYLEX
ZRANGE lab:zrange:lex:names [d [b BYLEX REV
ZRANGE lab:zrange:lex:names - + BYLEX LIMIT 2 2
```

Giải thích:

| Lệnh | Kết quả dự kiến |
| --- | --- |
| `[b [d BYLEX` | **bob, brian, clara**: mốc `d` nhỏ hơn `dan`, nên không lấy dan |
| `(bob [d BYLEX` | **brian, clara**: loại trừ đúng member bob |
| `- [bob BYLEX` | **alice, anna, bob** |
| `[d [b BYLEX REV` | **clara, brian, bob**: đảo **biên lớn trước, biên nhỏ sau** |
| `- + BYLEX LIMIT 2 2` | **bob, brian** |

Chú ý: `[b` không chỉ khớp đúng member `b`, mà là **mốc từ điển**: các tên bắt đầu bằng b như bob, brian nằm sau b và trước d. Với `[d`, chuỗi `dan` **lớn hơn** chuỗi `d` vì có thêm byte, nên bị loại trong ví dụ trên.

### REV với BYLEX và các ký tự tiếng Việt

Giống `BYSCORE`, khi thêm `REV`, thứ tự hai mốc phải đổi thành **mốc tối đa trước, mốc tối thiểu sau**. Muốn đọc tất cả theo từ điển giảm dần, dùng:

```redis
ZRANGE lab:zrange:lex:names + - BYLEX REV
```

Kết quả là **dan, clara, brian, bob, anna, alice**.

Redis so sánh member theo các **byte nhị phân**, không tự áp dụng locale-aware collation. Chữ có dấu tiếng Việt có thể có nhiều cách biểu diễn Unicode, và thứ tự byte UTF-8 không nhất thiết giống bảng chữ cái tiếng Việt. Nếu ứng dụng cần tìm kiếm văn bản có dấu, chuẩn hóa, bỏ dấu hoặc sắp xếp theo locale, hãy cân nhắc lưu **sort key** đã được ứng dụng tính sẵn hoặc dùng database/search engine hỗ trợ collation.

## 6. Đặt ba chế độ cạnh nhau để không nhầm khoảng

| Mục đích | Ví dụ lệnh | Đầu khoảng có nghĩa là gì? |
| --- | --- | --- |
| Lấy 3 người điểm thấp nhất | `ZRANGE k 0 2` | Rank = 0 |
| Lấy 3 người điểm cao nhất | `ZRANGE k 0 2 REV` | Rank = 0 **trong chiều giảm** |
| Lấy người có score từ 90 đến 100 | `ZRANGE k 90 100 BYSCORE` | Score min = 90 |
| Lấy score 100 xuống 90 | `ZRANGE k 100 90 BYSCORE REV` | Score max = 100 |
| Lấy member từ b đến trước d | `ZRANGE lex [b (d BYLEX` | Mốc member từ điển `b` |
| Lấy member từ trước d xuống b | `ZRANGE lex (d [b BYLEX REV` | Mốc member từ điển trên `d` |
| Lấy 2 member sau khi bỏ qua 1 trong khoảng score | `ZRANGE k 90 100 BYSCORE LIMIT 1 2` | Vẫn là score min; offset là số phần tử bỏ qua |

`k` đại diện cho Sorted Set có **score khác nhau** ở phần 1; `lex` đại diện cho Sorted Set **đồng score** ở phần 5. Dòng `[b (d` loại trừ mốc d, nhưng trong dữ liệu ví dụ không có member chính xác là d nên kết quả cũng là bob, brian, clara. Trong truy vấn theo byte, mốc loại trừ vẫn quan trọng ngay khi có member mang tên đúng bằng biên.

```mermaid
flowchart TD
    A["Cần đọc member trong Sorted Set"] --> B{"Điều kiện lọc là gì?"}
    B -->|"Vị trí Top N / trang rank"| R["ZRANGE start stop [REV]"]
    B -->|"Khoảng số / timestamp"| S["ZRANGE min max BYSCORE [REV] [LIMIT]"]
    B -->|"Khoảng tên theo byte"| L["Các member cùng score?"]
    L -->|"Có"| X["ZRANGE min max BYLEX [REV] [LIMIT]"]
    L -->|"Không"| D["Đổi cấu trúc hoặc lập chỉ mục riêng"]
    R --> T["Có cần score không? WITHSCORES"]
    S --> T
    X --> T
```

## 7. Score, thứ tự hòa và độ chính xác

Redis lưu score của Sorted Set bằng số thực dấu phẩy động **double**. Các vấn đề cần cân nhắc:

1. **Điểm bằng nhau:** trong chiều tăng, member được so sánh theo byte tăng dần; `REV` đảo thứ tự. Một bảng xếp hạng có hai người cùng 90 điểm nhưng ID khác nhau vẫn có thứ tự xác định, dù đó không nhất thiết là chính sách “đồng hạng” của nghiệp vụ.
2. **Số thực:** tránh đặt logic tài chính yêu cầu độ chính xác thập phân tuyệt đối trực tiếp vào double mà không có quy tắc quy đổi. Với điểm tích lũy, nếu có thể, lưu **đơn vị nguyên nhỏ nhất** trong phạm vi an toàn để so sánh.
3. **Timestamp:** sử dụng score là Unix timestamp phù hợp với truy vấn khoảng thời gian. Nhưng nếu nhiều sự kiện có cùng timestamp, thứ tự của chúng còn phụ thuộc member. Nếu bắt buộc giữ thứ tự phát sinh chính xác, cần một ID hoặc sequence thích hợp, không chỉ dựa vào timestamp.
4. **Member không trùng:** `ZADD key 95 student:7` khi đã có `student:7` ở score 70 sẽ cập nhật score của chính member đó. Muốn lưu nhiều lần xuất hiện của cùng học viên, cần mô hình khác với member là ID sự kiện.

Ví dụ thay score:

```redis
ZADD lab:zrange:course:42 98 anna
ZRANGE lab:zrange:course:42 0 -1 WITHSCORES
```

Sau lệnh, `anna` chuyển từ rank thấp lên vùng điểm 98. Đây là một lý do khiến **phân trang theo rank trên dữ liệu đang thay đổi không phải snapshot cố định**.

Nếu định nghĩa nghiệp vụ coi những người cùng điểm là đồng hạng, phải xây cách hiển thị rank/thứ hạng phù hợp (ví dụ rank thi đấu có khoảng trống hoặc dense rank). `ZRANK` chỉ cho biết **vị trí trong thứ tự Sorted Set**, không tự tính mọi kiểu xếp hạng có đồng điểm.

## 8. Phân trang với rank, score và lex

### Phân trang theo rank

```redis
ZRANGE lab:zrange:course:42 0 1 REV WITHSCORES
ZRANGE lab:zrange:course:42 2 3 REV WITHSCORES
```

Đây là cách phân trang bằng chỉ số: trang 1 có rank 0–1, trang 2 có rank 2–3 trong chiều giảm. Nó trực quan và phù hợp với bảng xếp hạng có quy mô nhỏ hoặc chấp nhận thay đổi giữa các lần đọc.

**Rủi ro:** sau khi trang 1 được đọc, một member mới có thể được thêm hoặc score được cập nhật. Thành viên có thể dịch chuyển rank, khiến trang 2 bị lặp hoặc bỏ sót một phần tử. Redis không tự giữ snapshot xuyên nhiều request `ZRANGE`. Nếu bắt buộc kết quả nhất quán theo một mốc thời gian, cần cơ chế snapshot/version hoặc lưu trữ phù hợp.

### Phân trang theo score

```redis
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE LIMIT 0 2 WITHSCORES
ZRANGE lab:zrange:course:42 -inf +inf BYSCORE LIMIT 2 2 WITHSCORES
```

`LIMIT` là cách phân trang dễ dùng; song khi offset tăng lớn, Redis vẫn có thể phải đi qua nhiều member trước khi đến vị trí yêu cầu. Với dữ liệu lớn, có thể cân nhắc **cursor dựa trên score kết hợp member** thay vì offset lớn. Tuy nhiên, chỉ dùng score làm cursor là chưa đủ nếu **nhiều member cùng score**: dùng `(lastScore` để loại bỏ trang đã đọc sẽ bỏ luôn các member còn lại có score bằng lastScore.

Một thiết kế cursor đáng tin cần xác định rõ cách xử lý **(score, member)**, chiều duyệt và dữ liệu thay đổi đồng thời. Ứng dụng có thể dùng ranh giới score và lọc member hòa điểm theo quy tắc xác định, nhưng phải đo chi phí và độ phức tạp; đừng cho rằng chỉ thêm `LIMIT` là có phân trang hoàn hảo.

### Phân trang theo từ điển

Khi mọi member có cùng score, khoảng `BYLEX` có thể được chia theo mốc từ điển; tùy nhu cầu, một trang sau có thể dùng ranh giới **loại trừ** member cuối của trang trước:

```redis
ZRANGE lab:zrange:lex:names - + BYLEX LIMIT 0 3
ZRANGE lab:zrange:lex:names (bob + BYLEX LIMIT 0 3
```

Trang đầu trả **alice, anna, bob**; trang tiếp theo trả **brian, clara, dan**. Cách này tránh quét lại phần tử từ đầu khi muốn tiếp tục ngay sau một member, nhưng vẫn không tạo snapshot nếu danh sách đang được cập nhật.

## 9. Kiểu dữ liệu, TTL và chi phí vận hành

`ZRANGE` là **lệnh đọc**. Nó không thay đổi score, không thêm/xóa member và **không gia hạn TTL** của key. `ZADD` trên một Sorted Set hiện có thường **giữ TTL**, không tự làm mới hạn. Nếu Sorted Set đã hết hạn và `ZADD` tạo lại key, key mới không tự nhận TTL cũ.

```redis
DEL lab:zrange:ttl
ZADD lab:zrange:ttl 10 a 20 b
EXPIRE lab:zrange:ttl 120
TTL lab:zrange:ttl
ZRANGE lab:zrange:ttl 0 -1 WITHSCORES
TTL lab:zrange:ttl
ZADD lab:zrange:ttl 30 c
TTL lab:zrange:ttl
```

TTL tiếp tục giảm dần từ mốc 120 giây. Khi key bị xóa, hết hạn hoặc bị eviction, `ZRANGE` trả tập kết quả rỗng; chỉ từ kết quả đó không phân biệt được “key thiếu” với “key có nhưng khoảng truy vấn không chứa member”. Kiểm tra thêm `EXISTS`, `TYPE`, `ZCARD` và `TTL` khi chẩn đoán.

**Giới hạn và hiệu năng:**

- Với `ZRANGE` trả M member, Redis thường mô tả độ phức tạp xấp xỉ **O(log N + M)** cho cấu trúc N member; tổng thời gian còn phụ thuộc số byte trả về và chi phí mạng.
- `WITHSCORES` tăng lượng dữ liệu trong phản hồi, nên tránh dùng khi API chỉ cần member.
- `LIMIT` với offset rất lớn vẫn có thể tốn công duyệt nhiều phần tử; benchmark theo phân phối dữ liệu thực.
- `ZRANGE ... 0 -1` hoặc `BYSCORE -inf +inf` có thể trả **toàn bộ** Sorted Set. Đừng tải hàng triệu member để xử lý trong Java khi chỉ cần Top N hoặc một khoảng nhỏ.
- Một Sorted Set cực lớn/hot key vẫn ở **một hash slot** của Redis Cluster. Phân tán việc đọc qua nhiều instance Java không làm một key tự động chia qua nhiều shard.
- Score trong Redis không tự liên kết với bản ghi database chính. Nếu Redis chỉ là bảng xếp hạng cache, cần chiến lược tái tạo/đồng bộ khi dữ liệu nguồn đổi hoặc Redis failover.

Các lệnh hỗ trợ quan sát trên Redis lab:

```redis
TYPE lab:zrange:course:42
ZCARD lab:zrange:course:42
ZSCORE lab:zrange:course:42 anna
MEMORY USAGE lab:zrange:course:42
INFO memory
INFO stats
```

`MEMORY USAGE` phản ánh ước tính RAM cho key; `INFO` là số liệu cấp server. Đo thêm p95/p99 và kích thước response ở ứng dụng Java. `SLOWLOG` có thể giúp tìm lệnh xử lý chậm nhưng không đo toàn bộ thời gian mạng giữa Java và Redis.

## 10. Tích hợp với Java và thiết kế API

Ví dụ một API Java cần đọc Top 3 học viên có điểm cao nhất. Có thể thực hiện:

```redis
ZRANGE lab:zrange:course:42 0 2 REV WITHSCORES
```

Với Jedis hoặc Lettuce, phần lớn thư viện hiện đại hỗ trợ các thao tác Sorted Set theo rank; API gửi `ZRANGE` dạng mở rộng với `BYSCORE`/`BYLEX` có thể khác nhau theo phiên bản SDK. Trước khi tích hợp, xác minh **Redis server ≥ 6.2** và phiên bản client có API tương ứng, thay vì giả định cú pháp Redis CLI sẽ là tên một phương thức Java giống hệt.

Ví dụ Java tối giản với **JedisPooled** cho chế độ **rank** (dependency Jedis phải tương thích JDK của dự án):

```java
import java.util.List;
import redis.clients.jedis.JedisPooled;

public class SortedSetRankDemo {
    public static void main(String[] args) {
        String key = "lab:zrange:java:leaderboard";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);
            redis.zadd(key, 70.0, "anna");
            redis.zadd(key, 90.0, "binh");
            redis.zadd(key, 95.0, "dung");

            List<String> ascending = redis.zrange(key, 0, 2);
            System.out.println(ascending);  // [anna, binh, dung]
            System.out.println(redis.zscore(key, "binh")); // 90.0
            System.out.println(redis.zcard(key));         // 3

            redis.del(key);
        }
    }
}
```

Mã này giả định phiên bản Jedis có `zrange(String, long, long)` trả `List<String>`; chữ ký hoặc kiểu trả về ở một số phiên bản Jedis cũ có thể khác, nên cần điều chỉnh theo dependency thực tế. Các lệnh mới có thể dùng API chuyên biệt như tham số khoảng score/lex nếu phiên bản client hỗ trợ. Không cố ghép chuỗi Redis CLI vào SQL hoặc giả định mọi API `zrange` cũ nhận thêm `BYSCORE`/`BYLEX`.

### Một endpoint Top N cần chú ý gì?

- **Giới hạn N:** nhận `limit` từ request nhưng chặn giá trị quá lớn, kiểm tra số nguyên và các trường hợp 0/âm.
- **Đọc score nếu cần:** chỉ yêu cầu `WITHSCORES` khi API thực sự cần hiển thị điểm.
- **Tên member:** lưu ID ổn định như `student:7`, rồi lấy dữ liệu hồ sơ theo batch; đừng coi tên hiển thị là khóa duy nhất.
- **Thứ hạng đồng điểm:** Redis sắp theo byte của member trong nhóm bằng score. Nếu UI muốn “đồng hạng”, cần tính quy tắc thứ hạng nghiệp vụ.
- **Nguồn dữ liệu:** bảng xếp hạng Redis có thể là dữ liệu có thể tái tạo từ database; khi cập nhật điểm phải xác định quy trình đồng bộ và xử lý lỗi.
- **Lỗi mạng và replica:** dữ liệu đọc từ replica có thể chưa theo kịp primary; lựa chọn endpoint đọc có ảnh hưởng đến độ mới.

## 11. Bài lab tổng hợp ZRANGE

Chỉ chạy trên Redis **dành riêng cho thực hành**. Nếu dùng Docker và không muốn công khai Redis ra host:

```bash
docker pull redis:7.4
docker run --name redis-zrange-lab --rm -d redis:7.4
docker exec redis-zrange-lab redis-cli PING
docker exec -it redis-zrange-lab redis-cli
```

Các khối `redis` dưới đây nhập trong phiên CLI tương tác sau lệnh cuối. Redis 7.4 hỗ trợ cú pháp `ZRANGE` mở rộng; không cần Java để hoàn thành lab. Nếu tên container trùng, xác minh đúng container lab của mình trước khi dừng hoặc thay đổi. Ví dụ không tạo volume bền; dữ liệu lab không phải dữ liệu thật.

### Bài A — Khởi tạo và đọc theo rank

```redis
DEL lab:zrange:exercise:rank
ZADD lab:zrange:exercise:rank 60 student:2 90 student:7 90 student:8 100 student:9
ZRANGE lab:zrange:exercise:rank 0 -1 WITHSCORES
ZRANGE lab:zrange:exercise:rank 0 1
ZRANGE lab:zrange:exercise:rank 0 1 REV
ZRANGE lab:zrange:exercise:rank -2 -1
```

**Dự kiến:** chiều tăng là `student:2` (60), `student:7` (90), `student:8` (90), `student:9` (100). `0 1` lấy `student:2` và `student:7`; `0 1 REV` lấy `student:9` và `student:8`; `-2 -1` lấy `student:8` và `student:9`.

### Bài B — Khoảng score và dấu loại trừ

```redis
ZRANGE lab:zrange:exercise:rank 90 100 BYSCORE
ZRANGE lab:zrange:exercise:rank (90 100 BYSCORE
ZRANGE lab:zrange:exercise:rank 100 90 BYSCORE REV
ZRANGE lab:zrange:exercise:rank 90 100 BYSCORE LIMIT 1 2
```

**Dự kiến:** lần lượt **[student:7, student:8, student:9]**, **[student:9]**, **[student:9, student:8, student:7]**, **[student:8, student:9]**.

### Bài C — Khoảng từ điển trên dữ liệu cùng score

```redis
DEL lab:zrange:exercise:lex
ZADD lab:zrange:exercise:lex 0 apple 0 apricot 0 banana 0 berry 0 cherry 0 date
ZRANGE lab:zrange:exercise:lex - + BYLEX
ZRANGE lab:zrange:exercise:lex [b [d BYLEX
ZRANGE lab:zrange:exercise:lex (banana [d BYLEX
ZRANGE lab:zrange:exercise:lex [d [b BYLEX REV
```

**Dự kiến:** toàn bộ theo thứ tự `apple, apricot, banana, berry, cherry, date`; khoảng `[b [d` trả `banana, berry, cherry`; loại trừ `banana` còn `berry, cherry`; chiều giảm `[d [b REV` trả `cherry, berry, banana`.

### Bài D — So sánh TTL và trường hợp không tồn tại

```redis
DEL lab:zrange:exercise:ttl
ZADD lab:zrange:exercise:ttl 10 a 20 b
EXPIRE lab:zrange:exercise:ttl 90
ZRANGE lab:zrange:exercise:ttl 0 -1 WITHSCORES
TTL lab:zrange:exercise:ttl
ZRANGE lab:zrange:exercise:missing 0 -1
TYPE lab:zrange:exercise:missing
```

`TTL` của key hiện có giảm dần từ gần 90; truy vấn vào key không tồn tại trả mảng rỗng và `TYPE` trả `none`. Không nhầm kết quả rỗng với lỗi hoặc “đã hết điểm”.

### Dọn đúng phạm vi lab

```redis
UNLINK lab:zrange:course:42 lab:zrange:lex:names lab:zrange:ttl lab:zrange:java:leaderboard lab:zrange:exercise:rank lab:zrange:exercise:lex lab:zrange:exercise:ttl lab:zrange:exercise:missing
```

`UNLINK` chỉ gỡ các key liệt kê; giá trị trả về có thể nhỏ hơn số tên nếu một số key đã thiếu hoặc hết hạn. Không dùng `FLUSHDB`/`FLUSHALL` trên Redis dùng chung. Thoát CLI bằng `exit` và nếu đã tạo Docker lab, dừng bằng `docker stop redis-zrange-lab` ở terminal host.

## 12. Lỗi thường gặp và hướng chẩn đoán

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra và khắc phục |
| --- | --- | --- |
| `ZRANGE k 90 100` trả rỗng | Không có `BYSCORE` nên 90 và 100 là **rank**, không phải score | Thêm `BYSCORE` nếu muốn lọc theo điểm |
| `BYSCORE REV` trả rỗng | Truyền `min max` như chiều tăng thay vì `max min` | Đảo hai đầu khoảng khi dùng `REV` |
| `BYLEX` cho kết quả bất ngờ | Member có score khác nhau | Chỉ dùng BYLEX cho Sorted Set đồng score hoặc đổi mô hình dữ liệu |
| Cắt mất member cùng score khi phân trang | Cursor chỉ lưu score và dùng mốc loại trừ | Thiết kế cursor theo **score + member**, kiểm thử tie |
| `LIMIT` báo lỗi | Dùng trong chế độ rank, hoặc truyền sai offset/count | Dùng `start stop` cho rank; `LIMIT` chỉ với BYSCORE/BYLEX |
| `ZRANGE ... REV` báo lỗi cú pháp | Redis server trước 6.2 | Kiểm tra `INFO server` và phiên bản client |
| Hai người cùng score có rank khác nhau | Redis dùng member để phân giải hòa điểm | Xây quy tắc đồng hạng ở tầng nghiệp vụ nếu cần |
| Tên tiếng Việt không theo thứ tự mong đợi | So sánh byte UTF-8, không dùng collation tiếng Việt | Chuẩn hóa/sinh sort key hoặc dùng database/search có collation |
| Trang 2 lặp hoặc thiếu phần tử | Score/rank thay đổi giữa hai request | Dùng snapshot/version nếu cần nhất quán |
| API Java phản hồi chậm | Lấy `0 -1`, dùng offset rất lớn hoặc payload quá lớn | Giới hạn số trả về, đo memory và latency |
| Lệnh báo `WRONGTYPE` | Key đang chứa String/Hash/Set thay vì Sorted Set | `TYPE key`, kiểm tra quy ước tên key |
| Kết quả rỗng dù vừa cập nhật | Key hết hạn, eviction, đọc từ replica trễ hoặc khác Redis instance | `EXISTS`, `TTL`, `INFO replication` và thông tin endpoint |

## 13. Câu hỏi tự kiểm tra

1. Tại sao `ZRANGE k 0 2` trả ba phần tử, không phải hai? Có khác `subList(0, 2)` ở Java không?
2. `ZRANGE k 0 2 REV` lấy Top 3 điểm cao nhất hay lấy ba điểm thấp nhất rồi đảo?
3. Với hai member `binh` và `chi` cùng score 90, thứ tự trong `ZRANGE` mặc định và `REV` khác nhau thế nào?
4. Làm thế nào để truy vấn các member có score **lớn hơn** 90 và **nhỏ hơn hoặc bằng** 100?
5. Vì sao `ZRANGE k 90 100 BYSCORE REV` không tương đương `ZRANGE k 100 90 BYSCORE REV`?
6. Trong `BYLEX`, ký hiệu `-`/`+` và `[b`/`(b` có nghĩa gì? Tại sao yêu cầu các member cùng score?
7. Một Sorted Set dùng score Unix timestamp để lưu event. Nếu hai event cùng timestamp, Redis sắp chúng ra sao? Cần thêm thông tin gì để đảm bảo thứ tự nghiệp vụ?
8. `LIMIT 100000 10` có thể gặp vấn đề gì? Vì sao cursor chỉ chứa score không đủ khi nhiều member cùng score?
9. Nếu Redis chưa hỗ trợ `ZRANGE BYSCORE`, bạn có thể kiểm tra mốc phiên bản và cân nhắc những lệnh cũ nào?
10. Khi API lấy kết quả từ Redis replica, điều gì có thể xảy ra nếu score vừa được cập nhật trên primary?

**Ghi nhớ:** `ZRANGE` có ba cách đọc: **rank** (mặc định), **BYSCORE** (theo số), **BYLEX** (theo member, cần dữ liệu đồng score). Ở chế độ rank, `start/stop` là **vị trí, đánh số từ 0 và bao gồm stop**; ở `BYSCORE` và `BYLEX`, chúng là **cận khoảng** và có thể dùng ký hiệu loại trừ. `REV` đảo thứ tự, đồng thời đòi hỏi **cận trên trước, cận dưới sau** với score/lex. `LIMIT` chỉ dùng cho score/lex, còn `WITHSCORES` giúp trả thêm điểm. Chọn đúng chế độ và kiểm soát kích thước response là nền tảng để xây bảng xếp hạng, truy vấn theo thời gian và ứng dụng Java có hiệu năng ổn định.
