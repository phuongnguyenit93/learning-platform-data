# Top-K: theo dõi các phần tử xuất hiện nhiều trong Redis

## 1. Mục tiêu và bài toán cần giải quyết

Trong hệ thống thương mại điện tử, giám sát ứng dụng hoặc phân tích log, một câu hỏi thường gặp là: **“Những K phần tử nào xuất hiện nhiều nhất trong một luồng sự kiện?”**. Chẳng hạn:

- Năm mã sản phẩm được xem nhiều nhất trong một đợt khuyến mại.
- Mười từ khóa được tìm kiếm nhiều nhất trong một khoảng thời gian.
- Những hashtag xuất hiện liên tục trên mạng xã hội.
- Những IP hoặc endpoint nhận số request tăng bất thường.
- Những mã lỗi xuất hiện nhiều nhất trong hàng triệu bản ghi.

Nếu lưu bộ đếm chính xác cho **mọi** phần tử, ứng dụng phải duy trì một bảng có kích thước tăng theo số lượng phần tử phân biệt. Với lượng dữ liệu lớn, nhiều phần tử chỉ xuất hiện một vài lần nhưng vẫn phải cấp phát bộ nhớ cho từng bộ đếm.

**Redis Top-K** là cấu trúc dữ liệu **xác suất** (*probabilistic data structure*) giúp theo dõi các phần tử xuất hiện nhiều (*heavy hitters*) với bộ nhớ giới hạn. Thay vì giữ tất cả phần tử và số đếm chính xác, nó ước lượng và duy trì một danh sách tối đa **K ứng viên có tần suất cao**.

Trong chương **Dữ liệu chuyên biệt** của module Redis, bài học này tập trung vào:

1. Hiểu Top-K và thuật toán HeavyKeeper ở mức dùng được trong thiết kế hệ thống.
2. Tạo sketch với `TOPK.RESERVE` và đưa dữ liệu bằng `TOPK.ADD` hoặc `TOPK.INCRBY`.
3. Truy vấn danh sách với `TOPK.LIST`, kiểm tra ứng viên bằng `TOPK.QUERY`, xem cấu hình qua `TOPK.INFO`.
4. Hiểu vì sao kết quả **không bảo đảm là top-K chính xác**, vì sao `TOPK.COUNT` không phù hợp làm số liệu nghiệp vụ chính xác.
5. Chọn `k`, `width`, `depth` và `decay` theo đánh đổi bộ nhớ, độ chính xác và hiệu năng.
6. Tích hợp Java, quản lý cửa sổ thời gian, xử lý retry/idempotency, TTL và Redis Cluster.

> **Điều kiện thực hành:** máy chủ Redis cần có chức năng Top-K thuộc nhóm dữ liệu xác suất, có thể được cung cấp bởi RedisBloom hoặc bản phân phối Redis có tích hợp chức năng tương ứng. Không phải mọi Redis server tối giản đều nhận các lệnh `TOPK.*`. Hãy kiểm tra phiên bản, tính năng được kích hoạt và quyền ACL trước khi chạy.

## 2. Top-K khác bảng xếp hạng chính xác thế nào?

Giả sử luồng sự kiện sản phẩm gồm:

```text
p101, p102, p101, p103, p101, p102, p104, p101, p102, p105
```

Bảng đếm **chính xác**, nếu lưu toàn bộ sự kiện, sẽ là:

| Product ID | Số lần xuất hiện thực tế |
| --- | ---: |
| `p101` | 4 |
| `p102` | 3 |
| `p103` | 1 |
| `p104` | 1 |
| `p105` | 1 |

Nếu cần hai mã sản phẩm đứng đầu theo số đếm thực tế, đáp án chính xác là `p101` và `p102`. Nhưng trong một luồng hàng tỷ sự kiện có hàng triệu mã chỉ xuất hiện một lần, việc lưu mọi mã có thể không phù hợp.

Top-K cung cấp cách tiếp cận khác:

```text
                     Luồng sự kiện liên tục
 p101  p102  p101  p103  p101  p102  p104  p101 ...
                       |
                       v
                  Redis Top-K sketch
          +---------------------------------+
          | Bộ đếm xác suất có giới hạn     |
          | Danh sách K ứng viên nổi bật     |
          +---------------------------------+
                       |
                       v
               TOPK.LIST key
              "p101", "p102", ...

 Không lưu mọi (member -> exact_count).
 Danh sách theo dõi có thể thay đổi khi luồng mới đến.
```

**Top-K trả lời câu hỏi về xu hướng tần suất**, không phải bảng đối soát đếm chính xác. Sự khác biệt này quyết định bạn nên chọn nó khi nào.

### 2.1. “Heavy hitter” nghĩa là gì?

Một *heavy hitter* là phần tử có số lần xuất hiện hoặc trọng số cộng dồn lớn so với phần còn lại của luồng. Trong thống kê click, đó có thể là sản phẩm được xem hàng nghìn lần khi phần lớn sản phẩm chỉ được xem một vài lần.

Redis Top-K sử dụng ý tưởng của thuật toán **HeavyKeeper**, gồm bộ đếm dựa trên hash và cơ chế lựa chọn các ứng viên đang nổi bật. Các phần tử có tần suất nhỏ có thể bị làm suy giảm ảnh hưởng để dành chỗ cho phần tử thực sự lặp lại nhiều.

Không nên đọc “K phần tử” thành “bộ nhớ chứa đúng K chuỗi và không hơn”. Bên trong sketch còn cần bảng đếm và metadata phục vụ ước lượng; chi phí phụ thuộc cấu hình.

### 2.2. Một phác họa về sai số

Giả sử Top-K với `k = 3` nhận lượng lớn sự kiện:

```text
Thực tế toàn luồng:
  A -> 100.000
  B ->  80.000
  C ->  30.000
  D ->  29.900
  E ->  12.000
  ...

Top-K sketch (ví dụ minh họa):
  A, B, D
```

Đây chỉ là **mô hình minh họa về khả năng sai số**, không phải kết quả chạy Redis được bảo đảm. Khi `C` và `D` có tần suất gần nhau, phương pháp xác suất có thể xếp hạng khác bảng đếm chính xác.

Nếu ứng dụng cần chứng minh “phần tử thứ ba nhất định phải là C”, hoặc trả thưởng dựa trên một vị trí tuyệt đối, Top-K đơn lẻ không đủ.

## 3. So sánh Top-K với Hash, Sorted Set, Count-Min Sketch và HyperLogLog

| Cấu trúc | Câu hỏi giải quyết | Bản chất kết quả | Có giữ mọi phần tử? |
| --- | --- | --- | --- |
| Redis Hash + `HINCRBY` | Từng item xuất hiện **chính xác** bao nhiêu lần? | Bộ đếm chính xác nếu ingest đúng | Thường có, một field cho mỗi item |
| Redis Sorted Set + `ZINCRBY` | Ai đang đứng đầu và score chính xác? | Score chính xác theo thao tác ghi thành công | Thường có, một member cho mỗi item |
| Redis Top-K | Những item nào **có khả năng** nằm trong nhóm tần suất cao nhất? | Danh sách/ước lượng xác suất | Không, chỉ duy trì ứng viên và sketch |
| Count-Min Sketch | Ước lượng số lần xuất hiện của một item | Số đếm ước lượng từ bảng hash | Không giữ danh sách đầy đủ các item |
| HyperLogLog | Có khoảng bao nhiêu **phần tử phân biệt**? | Ước lượng cardinality | Không giữ item để liệt kê |
| Redis Set | Item này thuộc tập hay không? | Membership chính xác khi thao tác đúng | Có, giữ các member phân biệt |

**Điểm phân biệt quan trọng:** Count-Min Sketch thích hợp khi bạn đã biết item cần hỏi tần suất ước lượng; nó không tự đưa ra một danh sách heavy hitters đầy đủ nếu bạn không có tập ứng viên. Top-K tích hợp **danh sách ứng viên** và ước lượng để trả về các item nổi bật trực tiếp.

### 3.1. Khi nào chọn Sorted Set thay vì Top-K?

Chọn Sorted Set khi:

- Cần kết quả **đúng** theo các increment đã được hệ thống chấp nhận.
- Cần truy vấn top N, rank, score chính xác, tie-break theo member.
- Cần đọc/lọc theo khoảng score, xóa item cụ thể hoặc điều chỉnh score giảm.
- Số item phân biệt không quá lớn, hoặc chi phí lưu từng member là chấp nhận được.

Chọn Top-K khi:

- Có rất nhiều item phân biệt nhưng chỉ quan tâm **một nhóm nhỏ thường xuyên nhất**.
- Có thể chấp nhận sai số và thành viên nhóm top biến động.
- Ưu tiên bộ nhớ giới hạn và khả năng cập nhật từ luồng sự kiện.
- Muốn phát hiện xu hướng nhanh để làm tín hiệu giám sát, gợi ý hoặc phân tích sơ bộ.

Trong nhiều hệ thống, có thể dùng **Top-K để tìm ứng viên**, sau đó kiểm tra ứng viên bằng kho đếm chính xác khi cần ra quyết định quan trọng.

## 4. Các lệnh Redis Top-K cần nắm

| Lệnh | Cú pháp cơ bản | Chức năng |
| --- | --- | --- |
| `TOPK.RESERVE` | `TOPK.RESERVE key k [width depth decay]` | Khởi tạo Top-K sketch |
| `TOPK.ADD` | `TOPK.ADD key item [item ...]` | Ghi nhận mỗi item xuất hiện thêm một lần |
| `TOPK.INCRBY` | `TOPK.INCRBY key item increment [item increment ...]` | Ghi nhận item xuất hiện thêm theo trọng số nguyên |
| `TOPK.LIST` | `TOPK.LIST key [WITHCOUNT]` | Danh sách ứng viên top K, có thể kèm số ước lượng |
| `TOPK.QUERY` | `TOPK.QUERY key item [item ...]` | Hỏi item hiện có nằm trong nhóm ứng viên top K không |
| `TOPK.INFO` | `TOPK.INFO key` | Xem thông số `k`, `width`, `depth` và `decay` |
| `TOPK.COUNT` | `TOPK.COUNT key item [item ...]` | Đọc số đếm không chính xác; **đã bị đánh dấu deprecated** |

Những lệnh này làm việc với **một key có kiểu Top-K**, không phải một Redis String/Hash/ZSET thông thường. Sau khi `TOPK.RESERVE` thành công, các lệnh còn lại sử dụng chính key đó.

## 5. TOPK.RESERVE: tạo sketch

### 5.1. Cú pháp

```redis
TOPK.RESERVE key topk [width depth decay]
```

Các tham số:

| Tham số | Ý nghĩa | Tác động chính |
| --- | --- | --- |
| `key` | Tên key chứa Top-K sketch | Namespace, TTL, vị trí hash slot |
| `topk` hoặc `k` | Số ứng viên nổi bật muốn giữ | Kích thước nhóm top |
| `width` | Số ô đếm trong mỗi hàng hash | Ảnh hưởng va chạm, bộ nhớ |
| `depth` | Số hàng hash | Ảnh hưởng chi phí cập nhật và ước lượng |
| `decay` | Hệ số suy giảm xác suất trong HeavyKeeper | Điều chỉnh khả năng các item tần suất nhỏ bị giảm ảnh hưởng |

`k`, `width` và `depth` phải là số nguyên dương theo giới hạn được phiên bản server cho phép. `decay` phải **lớn hơn 0 và không vượt 1**.

Ví dụ tạo sketch theo dõi **năm** sản phẩm:

```redis
TOPK.RESERVE demo:topk:products 5 100 5 0.9
TOPK.INFO demo:topk:products
```

Lệnh `TOPK.RESERVE` thành công trả `OK`. `TOPK.INFO` cho thông số:

```text
k     = 5
width = 100
depth = 5
decay = 0.9
```

Hình dạng phản hồi `TOPK.INFO` có thể là cặp tên/giá trị ở RESP2 hoặc map ở RESP3; giá trị thập phân `decay` có thể được hiển thị với phần sai số biểu diễn floating-point.

### 5.2. Có thể bỏ width/depth/decay không?

Có:

```redis
TOPK.RESERVE demo:topk:default 5
TOPK.INFO demo:topk:default
```

Redis sẽ chọn **giá trị mặc định** cho các tham số không cung cấp. Khi cần tái lập benchmark, nên ghi **đầy đủ** `k width depth decay` vì tài liệu/phương thức client ở các phiên bản có thể trình bày thứ tự mặc định width/depth khác nhau. `TOPK.INFO` là cách trực tiếp để xác nhận sketch đang chạy thực sự dùng thông số nào.

Không truyền mỗi `width` mà thiếu `depth` và `decay` khi dùng cú pháp có tùy chọn: ba thông số này được cung cấp **cùng nhau**.

### 5.3. Vì sao không tăng K tùy ý sau khi tạo?

Top-K sketch được khởi tạo với một bộ tham số. Không có lệnh tương đương `ZINCRBY` để chỉ thay `k` hoặc độ rộng bảng đếm trên cùng key mà vẫn giữ nguyên toàn bộ lịch sử.

Nếu muốn thay từ top 5 sang top 100 hoặc thay đổi cấu hình sai số, hãy **tạo sketch mới**, phát lại luồng sự kiện hoặc ingest vào hai sketch song song trong thời gian chuyển đổi. Đừng chỉ sửa cấu hình ở tầng Java và tin rằng dữ liệu sketch cũ đã tự đổi.

### 5.4. Không ghi đè key đã tồn tại

```redis
TOPK.RESERVE demo:topk:products 10
```

Nếu key `demo:topk:products` đã tồn tại, Redis báo lỗi `key already exists`. Không nên tự `DEL` key production chỉ để chạy lại thao tác reserve. Mọi ví dụ xóa key trong bài đều giới hạn ở namespace `demo:topk:lab:` trên môi trường học tập.

## 6. TOPK.ADD: ghi nhận lần xuất hiện

### 6.1. Cú pháp và kết quả

```redis
TOPK.ADD key item [item ...]
```

Mỗi item truyền vào tương ứng với **một lần xuất hiện**. Bạn có thể truyền nhiều item, kể cả **lặp lại tên item**, để mô phỏng nhiều sự kiện:

```redis
TOPK.ADD demo:topk:products p101 p102 p101 p103 p101 p102
```

Lệnh không trả số lần ghi thành công kiểu `SADD`. Nó trả **một phần tử kết quả cho mỗi item đầu vào**:

- `nil`/null khi lần cập nhật đó không làm một item khác bị đẩy khỏi danh sách Top-K.
- Tên item bị đẩy khỏi nhóm Top-K nếu lần cập nhật đó khiến danh sách thay đổi.

Ví dụ về dạng phản hồi:

```text
1) (nil)
2) (nil)
3) (nil)
4) (nil)
5) (nil)
6) (nil)
```

Đây là một kịch bản **có thể xảy ra** khi nhóm chưa cần thay thế ứng viên. Không nên kiểm thử mặc định rằng mọi lần `TOPK.ADD` đều phải trả nil: khi nhiều item tranh vị trí trong nhóm top, có thể có item bị đẩy ra.

### 6.2. Phần tử bị đẩy ra có phải dữ liệu bị xóa khỏi Redis?

Không nên hiểu phản hồi bị đẩy ra như `SPOP` hoặc `ZREM`:

```text
TOPK.ADD key newItem
         |
         +-- newItem trở thành ứng viên top K
         |
         +-- oldItem có thể bị loại khỏi danh sách top K
```

Top-K là một sketch xác suất với **danh sách ứng viên**. “Bị đẩy ra” nghĩa là không còn giữ vị trí trong nhóm top đang theo dõi, không đồng nghĩa xóa một bản ghi sản phẩm, xóa event gốc hoặc đảm bảo rằng item ấy không bao giờ được chọn lại.

Item bị đẩy ra có thể xuất hiện thường xuyên trở lại trong tương lai và quay lại nhóm top.

### 6.3. Top-K không phải cơ chế deduplication

```redis
TOPK.ADD demo:topk:products p101 p101 p101
```

Ba lần `p101` được xem là ba lần xuất hiện, không bị khử trùng lặp như `SADD`. Điều này phù hợp cho bộ đếm lượt xem, nhưng nguy hiểm nếu một event nghiệp vụ **bị retry hai lần ngoài ý muốn**.

Trong ứng dụng thật, hãy xử lý event ID, nguồn dữ liệu và idempotency trước khi đưa sự kiện vào Top-K nếu đếm trùng là vấn đề.

## 7. TOPK.INCRBY: cộng nhiều lượt một lúc

### 7.1. Cú pháp

```redis
TOPK.INCRBY key item increment [item increment ...]
```

Ví dụ:

```redis
TOPK.INCRBY demo:topk:products p101 10 p102 5 p103 2
```

Lệnh ghi nhận số lần xuất hiện có trọng số/tăng thêm cho từng item. Nó cũng trả **mảng tên item bị đẩy ra hoặc nil**, tương ứng với mỗi cặp đầu vào, chứ không phải mảng các bộ đếm mới.

### 7.2. Giới hạn increment

Theo tài liệu Redis, `TOPK.INCRBY` có giới hạn increment tối đa **100.000** trên mỗi cặp trong các phiên bản được mô tả; để tránh lỗi hoặc hành vi không phù hợp, dùng increment **nguyên dương** trong khoảng được hỗ trợ, ví dụ `1..100000`.

Ví dụ không nên chạy:

```redis
TOPK.INCRBY demo:topk:products p101 -10
TOPK.INCRBY demo:topk:products p101 1000000000
```

Top-K không được thiết kế như một bộ đếm cho phép tăng/giảm tự do hoặc thực hiện điều chỉnh âm. Nếu sự kiện “đã xem” bị hủy, không có thao tác “giảm chính xác lượt xem cũ” tương đương với `HINCRBY key field -1`.

### 7.3. Khi nhận số lượng sự kiện đã gộp

Một pipeline Java có thể tổng hợp số click trong một khoảng ngắn:

```text
Window 1:
  p101 = 250 lượt
  p102 = 80 lượt
  p103 = 15 lượt
```

Thay vì gửi 345 đối số item lặp, ứng dụng có thể gửi:

```redis
TOPK.INCRBY demo:topk:products p101 250 p102 80 p103 15
```

Đây là cách giảm số lần trao đổi mạng, nhưng vẫn phải bảo đảm **batch không bị xử lý hai lần** khi retry. Với batch có increment lớn hơn giới hạn, cần chia thành các increment hợp lệ và kiểm soát trạng thái xử lý; đừng tự gửi số vượt giới hạn rồi kỳ vọng Redis cắt tự động.

### 7.4. TOPK.INCRBY không đồng nghĩa tăng score chính xác

Redis có thể điều chỉnh bộ đếm xác suất nội bộ, va chạm hash và danh sách ứng viên. Gửi `TOPK.INCRBY key p101 250` không có nghĩa `TOPK.COUNT key p101` chắc chắn trả đúng `250` khi đọc lại.

Nếu dữ liệu kế toán, lượt mua hàng tính tiền hoặc quota dựa trên **số nguyên chính xác**, hãy dùng bộ đếm chính xác ở hệ lưu trữ phù hợp.

## 8. TOPK.LIST: xem các ứng viên nổi bật

### 8.1. Cú pháp

```redis
TOPK.LIST key [WITHCOUNT]
```

Ví dụ:

```redis
TOPK.LIST demo:topk:products
```

Lệnh trả **tối đa K item** được giữ trong nhóm ứng viên hiện tại. Theo đặc tả, danh sách được sắp theo **số đếm ước lượng giảm dần**.

### 8.2. WITHCOUNT cung cấp số gì?

```redis
TOPK.LIST demo:topk:products WITHCOUNT
```

Phản hồi RESP2 có thể có dạng:

```text
1) "p101"
2) (integer) 15
3) "p102"
4) (integer) 7
5) "p103"
6) (integer) 3
```

Đây là **ví dụ minh họa**, không phải các giá trị chính xác được bảo đảm sau lệnh ở mục trước. Các số là **ước lượng liên quan trạng thái sketch**, không phải một sổ cái count chuẩn.

Nếu ứng dụng chỉ cần hiển thị “top sản phẩm đang nổi bật”, có thể trả danh sách ứng viên mà không hiển thị count. Nếu giao diện muốn hiển thị số lượt xem chính xác (“15 người đã xem”), phải lấy số thật từ nguồn dữ liệu có bảo đảm tương ứng.

### 8.3. Có được coi thứ tự là ranking chính xác?

Không. `TOPK.LIST` sắp xếp theo **ước lượng**. Hai item có tần suất thực tế gần nhau có thể đổi vị trí vì sai số xác suất, lịch sử luồng và tham số sketch.

Trên những item đồng hạng hoặc sát nhau, đừng viết kiểm thử khẳng định item A luôn phải đứng trước item B. Nếu cần quy tắc tie-break chính xác, hãy lấy ứng viên từ Top-K rồi xét điểm chính xác bằng một cấu trúc khác.

## 9. TOPK.QUERY: hỏi item có thuộc nhóm top hiện tại không

### 9.1. Cú pháp

```redis
TOPK.QUERY key item [item ...]
```

Ví dụ:

```redis
TOPK.QUERY demo:topk:products p101 p102 missing-id
```

Kết quả gồm một giá trị cho mỗi item được hỏi. Ở RESP2 thường là `1` (đang có trong Top-K) hoặc `0` (không có). Với RESP3 hoặc client đã chuyển đổi, có thể là boolean.

### 9.2. QUERY = 0 nói lên điều gì?

Giả sử:

```text
TOPK.QUERY key p500 -> 0
```

Điều đó **không chứng minh** `p500` chưa bao giờ xuất hiện trong luồng. Nó chỉ cho biết `p500` **không nằm trong danh sách ứng viên Top-K hiện tại**.

Một item có thể đã xuất hiện rất nhiều lần trong lịch sử nhưng sau đó bị các item khác vượt qua, hoặc bị cơ chế xác suất không giữ lại. Top-K **không lưu toàn bộ lịch sử membership**.

### 9.3. QUERY = 1 có phải bằng chứng item nằm trong top K thật?

Không. Nó cho biết item có trong nhóm ứng viên mà sketch đang duy trì, nhưng sketch có thể nhầm so với thứ hạng thực tế. Khi cần bằng chứng thứ hạng tuyệt đối, đối chiếu với số đếm chính xác.

## 10. TOPK.INFO và TOPK.COUNT: quan sát đúng loại dữ liệu

### 10.1. TOPK.INFO

```redis
TOPK.INFO demo:topk:products
```

Thông tin được trả:

- `k`: số ứng viên mục tiêu.
- `width`: số bộ đếm trong mỗi hàng.
- `depth`: số hàng.
- `decay`: tham số suy giảm.

`TOPK.INFO` **không trả** bảng tần suất chính xác của mọi item. Đây là lệnh quan sát cấu hình sketch, hữu ích khi điều tra vì sao một môi trường có độ chính xác khác môi trường khác.

### 10.2. TOPK.COUNT đã deprecated

```redis
TOPK.COUNT demo:topk:products p101 p102 p999
```

Tài liệu Redis đánh dấu `TOPK.COUNT` là **deprecated** và cảnh báo số đếm của nó **không đại diện chính xác cho tổng số lần một item xuất hiện**; thường có thể thấp hơn số đếm thật.

Vì vậy:

- Không dùng `TOPK.COUNT` để tính phí, quota, số lượng giao dịch hoặc báo cáo pháp lý.
- Không viết logic “nếu COUNT = 0 thì item chưa từng xuất hiện”.
- Không thiết kế tính năng mới phụ thuộc việc `TOPK.COUNT` luôn còn sẵn trong mọi phiên bản tương lai.
- Nếu mục tiêu chỉ là liệt kê ứng viên, dùng `TOPK.LIST`; nếu cần số thật, lưu bộ đếm chính xác theo phương án riêng.

**Phân biệt:** `TOPK.LIST ... WITHCOUNT` cũng cung cấp **ước lượng** trong sketch, không phải một giải pháp thay thế để tạo count chính xác.

## 11. Chọn K, width, depth và decay

### 11.1. K là yêu cầu của sản phẩm, không phải toàn bộ số item

Nếu dashboard chỉ cần top 10 endpoint, `k = 10` là điểm khởi đầu dễ hiểu. Nếu cần top 100 ứng viên để đưa qua một bước xếp hạng chính xác, `k = 100` có thể phù hợp hơn.

**K quá nhỏ** có thể khiến các item nằm sát ranh giới bị loại khỏi danh sách ứng viên. **K quá lớn** tăng bộ nhớ và chi phí liệt kê, đồng thời có thể giảm lợi thế so với lưu bộ đếm đầy đủ nếu số item phân biệt vốn đã nhỏ.

### 11.2. Width: ảnh hưởng mức va chạm hash

`width` là số ô đếm ở mỗi hàng nội bộ. Với cùng `depth`, tăng width thường giảm áp lực va chạm giữa item khác nhau, nhưng cần thêm bộ nhớ.

Không thể suy một công thức tuyến tính đơn giản “width gấp đôi → sai số giảm đúng một nửa” cho mọi workload. Kết quả còn phụ thuộc phân bố tần suất, `decay` và thuật toán.

### 11.3. Depth: số hàng theo dõi

`depth` là số hàng hash. Tăng depth thay đổi khả năng duy trì ước lượng và chi phí cập nhật/CPU. Chọn quá thấp có thể không đủ chất lượng, trong khi chọn quá cao tăng chi phí xử lý.

### 11.4. Decay: suy giảm xác suất, không phải TTL thời gian

`decay` ảnh hưởng xác suất giảm bộ đếm khi có va chạm/cạnh tranh giữa item. Đây là thành phần của thuật toán HeavyKeeper; **không phải** “mỗi phút giảm 10% lượt xem” và **không phải** Redis TTL.

Ví dụ `decay = 0.9` không có nghĩa dữ liệu tự quên 10% sau một giờ. Khi không có sự kiện mới và sketch không bị xóa, Redis không tự chạy bộ hẹn giờ để nhân mọi bộ đếm với 0.9 theo thời gian thực.

### 11.5. Kích thước và chất lượng phải được đo trên dữ liệu thật

Redis có gợi ý chọn width/depth dựa trên `K log K` và `log K` như một điểm khởi đầu. Nhưng các giá trị hợp lý phải được **benchmark** trên chính workload:

| Tham số điều chỉnh | Kết quả có thể được cải thiện | Cái giá |
| --- | --- | --- |
| Tăng `k` | Có thêm ứng viên sát ranh giới | Tăng bộ nhớ, chi phí đọc danh sách |
| Tăng `width` | Giảm va chạm, khả năng tăng chất lượng | Tăng bộ nhớ |
| Tăng `depth` | Thay đổi/đôi khi cải thiện chất lượng nhận diện | Tăng CPU và bộ nhớ |
| Thử `decay` khác | Phù hợp hơn với phân bố dữ liệu cụ thể | Phải kiểm tra lại chất lượng, không có một mức tốt nhất chung |

Vì các nguồn tài liệu API có thể mô tả mặc định khác nhau, các ví dụ cần lặp lại kết quả nên truyền **tường minh** cả ba tham số tùy chọn và ghi nhận `TOPK.INFO` trong báo cáo.

## 12. Top-K là sketch xác suất: giới hạn cần hiểu

### 12.1. Không có bảo đảm tuyệt đối về tập heavy hitters

Top-K có thể bỏ sót một item nằm trong top thực tế, nhất là các item có tần suất rất gần nhau hoặc sketch cấu hình quá nhỏ. Nó cũng có thể giữ một item ở vị trí mà bảng đếm chính xác sẽ không chọn.

Do đó, chỉ từ `TOPK.QUERY`/`TOPK.LIST` không thể suy ra **toàn bộ lịch sử** hoặc chứng minh xếp hạng chính xác.

### 12.2. Không giữ số lần xuất hiện chính xác

Sketch không duy trì một hash đếm chính xác cho mọi item, do vậy các số `WITHCOUNT`/`COUNT` không thể làm nguồn sự thật cho số click, giao dịch hay mức thanh toán.

### 12.3. Không có lệnh xóa item khỏi sketch theo cách chính xác

Các lệnh Top-K tập trung vào thêm xuất hiện, tăng trọng số, liệt kê và hỏi membership. Không có `TOPK.REM` với ngữ nghĩa “xóa item và trừ mọi ảnh hưởng của nó khỏi lịch sử” như `ZREM` hoặc `HDEL`.

Nếu cần rút lại một event đã tính hoặc tái tính chính xác lịch sử, hãy:

1. Dùng kho dữ liệu/event log gốc có khả năng replay.
2. Tạo lại sketch trên key mới theo tập sự kiện đã được hiệu chỉnh.
3. Hoặc duy trì bộ đếm chính xác riêng nếu cập nhật âm/xóa là yêu cầu thường xuyên.

### 12.4. Không đồng nghĩa “tần suất trong N phút gần nhất”

Top-K tích lũy thông tin theo các lần cập nhật đã nhận; tham số decay **không phải cửa sổ thời gian**. Nếu muốn “10 sản phẩm nổi bật trong 15 phút gần đây”, bạn cần thiết kế **window** và vòng đời sketch rõ ràng, không chỉ tạo một key Top-K duy nhất tồn tại mãi mãi.

## 13. Quản lý cửa sổ thời gian: phút, giờ, ngày

### 13.1. Một sketch cho mỗi bucket thời gian

Ví dụ namespace:

```text
prod:shop:topk:products:hour:20261129T08
prod:shop:topk:products:hour:20261129T09
prod:shop:topk:products:day:20261129
```

Mỗi key chỉ nhận những sự kiện thuộc bucket được xác định ở tầng ứng dụng. Nếu dùng thời gian UTC, nên chuẩn hóa rõ (ví dụ `2026-11-29T01Z`) để tránh lệch bucket khi đổi timezone.

### 13.2. Khởi tạo và đặt TTL

Ví dụ trên key demo:

```redis
TOPK.RESERVE demo:topk:lab:hour:20261129T08 10 200 7 0.9
EXPIRE demo:topk:lab:hour:20261129T08 7200
TOPK.ADD demo:topk:lab:hour:20261129T08 p101 p102 p101
TTL demo:topk:lab:hour:20261129T08
```

`EXPIRE` đặt TTL **cho toàn bộ key Top-K**. Một lần `TOPK.ADD` bình thường không tự gia hạn TTL theo chính sách 2 giờ; nếu ứng dụng muốn gia hạn, phải thiết kế riêng.

Khi key hết hạn, dữ liệu sketch **biến mất**. Nếu producer sau đó gửi `TOPK.ADD` vào key không tồn tại, lệnh không tự tạo lại sketch; phải gọi `TOPK.RESERVE` hoặc quy trình khởi tạo phù hợp trước.

### 13.3. Không thể gộp tùy ý các sketch thành top chính xác của nhiều bucket

Nếu có sketch theo từng giờ, không thể chỉ lấy **top 10 của mỗi giờ** rồi hợp nhất để suy ra **top 10 chính xác của cả ngày**. Một item đứng thứ 11 trong nhiều giờ vẫn có thể có tần suất cả ngày rất cao, nhưng vắng mặt trong tất cả top 10 từng giờ.

Nếu cần top ngày, nên có một sketch **được ingest độc lập cho ngày** hoặc tính lại từ event log gốc. Việc gộp danh sách ứng viên chỉ là một **heuristic**, cần đo chất lượng và không có bảo đảm exact.

### 13.4. Late events và tính đúng bucket

Một event xuất hiện muộn trong hệ thống có thể thuộc giờ trước theo `eventTime` nhưng được Redis nhận ở giờ hiện tại theo `ingestTime`. Cần quyết định:

- Dùng thời gian nghiệp vụ hay thời gian ingest để gán bucket?
- Có chấp nhận sửa lại bucket cũ chưa hết TTL không?
- Nếu bucket cũ đã hết hạn, sự kiện đến muộn được bỏ qua, đưa sang bucket sửa lỗi hay tính lại?
- Cần tính chính xác theo một cửa sổ trượt hay chỉ xấp xỉ theo bucket?

Không để lựa chọn bucket phát sinh ngẫu nhiên do mỗi worker dùng múi giờ khác nhau.

## 14. Tính nguyên tử, retry và xử lý sự kiện trùng

### 14.1. Một lệnh cập nhật là nguyên tử trong Redis

`TOPK.ADD` hoặc `TOPK.INCRBY` là những lệnh server xử lý như một thao tác. Với nhiều producer ghi cùng key, Redis tuần tự hóa các lệnh cập nhật ở mức thực thi.

Điều đó **không** giải quyết được lỗi gửi lại:

```text
Producer gửi TOPK.ADD key p101
Redis thực thi thành công
Mạng bị mất phản hồi
Producer retry TOPK.ADD key p101
Redis ghi nhận p101 thêm một lần nữa
```

Top-K đếm các sự kiện được gửi tới nó; nó **không biết** hai request đến từ cùng một event gốc.

### 14.2. Idempotency khi cần đếm đúng mỗi event một lần

Nếu cần tránh nhân đôi do retry, một giải pháp có thể gồm:

- Mỗi event mang `eventId` duy nhất.
- Một kho trạng thái ghi nhận event đã được xử lý.
- Chỉ khi event chưa được nhận trước đó mới cập nhật Top-K.
- Phần kiểm tra “chưa xử lý” và cập nhật phải phù hợp với yêu cầu nguyên tử; nếu tách thành hai lời gọi Redis không có kiểm soát, có thể phát sinh race condition.
- Thiết kế TTL của trạng thái dedup dài hơn cửa sổ retry có ý nghĩa.

Đôi khi ứng dụng chỉ dùng Top-K cho gợi ý xu hướng và chấp nhận ít sai số do retry. Khi đó có thể chọn giải pháp đơn giản hơn, nhưng quyết định phải rõ ràng, **không phải vô tình đếm trùng**.

### 14.3. Xác suất không thay thế kiểm soát bảo mật

Trong phát hiện lưu lượng bất thường, Top-K có thể làm tín hiệu tìm ra endpoint/IP nổi bật. Nó không nên là điều kiện duy nhất để khóa tài khoản hoặc tự động chặn IP: NAT, proxy, bot hợp lệ, load test và sai số sketch đều có thể tạo tín hiệu sai.

Hãy dùng additional context như auth logs, rate limits, baseline theo thời gian và chính sách phản ứng có thể kiểm toán.

## 15. Thực hành Redis CLI: tạo sketch và quan sát heavy hitters

Mọi lệnh thực hành dùng prefix `demo:topk:lab:`. Chạy trên Redis có Top-K và **chỉ xóa key demo** nếu muốn bắt đầu lại. Do cấu trúc xác suất, **không kiểm thử kết quả bằng một danh sách cứng trong mọi tình huống**.

### Bài 1. Khởi tạo sketch và xem cấu hình

```redis
DEL demo:topk:lab:basic
TOPK.RESERVE demo:topk:lab:basic 3 100 5 0.9
TOPK.INFO demo:topk:lab:basic
TOPK.LIST demo:topk:lab:basic
```

**Kỳ vọng:** reserve trả `OK`, info hiển thị `k = 3`, `width = 100`, `depth = 5` và `decay = 0.9`. Ban đầu danh sách ứng viên rỗng hoặc không chứa item có ý nghĩa (tùy định dạng client).

### Bài 2. Ghi nhận một luồng có phần tử lặp

```redis
TOPK.ADD demo:topk:lab:basic p101 p102 p101 p103 p101 p102 p104 p101
TOPK.LIST demo:topk:lab:basic
TOPK.QUERY demo:topk:lab:basic p101 p102 p999
```

**Kỳ vọng:** `p101` có tần suất thực tế trong luồng mẫu cao nhất. Với cấu hình thử khá rộng và ít item, nó rất có khả năng nằm trong danh sách; tuy nhiên không dùng một thứ tự toàn phần cố định làm oracle của test xác suất. `p999` chưa hề xuất hiện nên bình thường không phải ứng viên top.

### Bài 3. Đọc ước lượng cùng danh sách

```redis
TOPK.LIST demo:topk:lab:basic WITHCOUNT
```

**Kỳ vọng:** danh sách các cặp item/số ước lượng. Không khẳng định giá trị này bằng bộ đếm chính xác của tám lần `TOPK.ADD`.

### Bài 4. Tăng theo batch

```redis
TOPK.INCRBY demo:topk:lab:basic p102 20 p103 10
TOPK.LIST demo:topk:lab:basic WITHCOUNT
```

**Kỳ vọng:** xu hướng của `p102`, `p103` tăng sau batch; nhóm ứng viên và thứ tự có thể thay đổi. Phản hồi `TOPK.INCRBY` là các item bị đẩy ra hoặc nil, **không phải tổng số mới** của từng item.

### Bài 5. Quan sát việc một item bị loại khỏi danh sách

```redis
TOPK.INCRBY demo:topk:lab:basic p200 100 p201 100 p202 100
TOPK.LIST demo:topk:lab:basic
TOPK.QUERY demo:topk:lab:basic p101 p200 p201 p202
```

**Kỳ vọng:** khi có nhiều item mới xuất hiện rất nhiều lần, top 3 thay đổi và có thể xuất hiện phản hồi tên item bị đẩy ra. Một item mất vị trí không có nghĩa nó chưa từng xuất hiện.

### Bài 6. Key chưa tồn tại

```redis
DEL demo:topk:lab:missing
TOPK.LIST demo:topk:lab:missing
TOPK.ADD demo:topk:lab:missing x
```

**Kỳ vọng:** các lệnh trả lỗi về key Top-K không tồn tại. Không nhầm hành vi với `SADD` hay `HINCRBY` vốn có thể tự tạo key.

### Bài 7. Key sai kiểu

```redis
SET demo:topk:lab:wrongtype "plain-string"
TOPK.QUERY demo:topk:lab:wrongtype x
```

**Kỳ vọng:** lỗi kiểu dữ liệu/Top-K key không hợp lệ theo server. Redis không tự diễn giải String chứa văn bản thành Top-K sketch.

### Bài 8. TTL của Top-K

```redis
DEL demo:topk:lab:ttl
TOPK.RESERVE demo:topk:lab:ttl 5 100 5 0.9
EXPIRE demo:topk:lab:ttl 60
TOPK.ADD demo:topk:lab:ttl a b a
TTL demo:topk:lab:ttl
```

**Kỳ vọng:** TTL được giữ và giảm theo đồng hồ; `TOPK.ADD` không tự tạo lại TTL 60 giây. Sau khi hết hạn, cần khởi tạo key mới theo chính sách.

### Bài 9. So sánh Top-K với bảng đếm thật

Tạo dữ liệu đối chiếu ở **Hash riêng**:

```redis
DEL demo:topk:lab:exact
HINCRBY demo:topk:lab:exact p101 4
HINCRBY demo:topk:lab:exact p102 3
HINCRBY demo:topk:lab:exact p103 1
HGETALL demo:topk:lab:exact
```

**Kỳ vọng:** Hash trả chính xác các số `4`, `3`, `1` vì được cập nhật theo những increment này. Đây là **một bộ đếm tham chiếu minh họa**, không tự đồng bộ với Top-K của Bài 2 sau khi đã tiếp tục thêm các batch ở Bài 4, 5.

Để benchmark đúng, cả Hash và Top-K phải được cấp **cùng một chuỗi sự kiện** từ cùng điểm bắt đầu.

## 16. Java với Jedis: theo dõi Top-K sản phẩm

Nhiều phiên bản Jedis có các phương thức tương ứng `topkReserve`, `topkAdd`, `topkIncrBy`, `topkList`, `topkListWithCount`, `topkQuery` và `topkInfo`. API/kiểu trả về có thể khác theo phiên bản Jedis, nên cần đối chiếu dependency thực tế.

Ví dụ dưới đây minh họa luồng nghiệp vụ bằng một lớp Java:

```java
import java.util.List;
import java.util.Map;

import redis.clients.jedis.Jedis;

public final class TopKProductDemo {
    public static void main(String[] args) {
        String key = "demo:topk:java:products";

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // Chay tren Redis thuc hanh; khong DEL key production.
            jedis.del(key);

            // K=5, width=100, depth=5, decay=0.9.
            jedis.topkReserve(key, 5, 100, 5, 0.9);

            // Moi item trong danh sach tuong ung mot lan xuat hien.
            List<String> evicted = jedis.topkAdd(
                key, "p101", "p102", "p101", "p103", "p101"
            );
            System.out.println("Items displaced: " + evicted);

            // Mot batch du lieu da duoc tong hop.
            Map<String, Long> batch = Map.of(
                "p101", 20L,
                "p102", 10L,
                "p104", 3L
            );
            jedis.topkIncrBy(key, batch);

            List<String> candidates = jedis.topkList(key);
            Map<String, Long> approximations = jedis.topkListWithCount(key);

            System.out.println("Top-K candidates: " + candidates);
            System.out.println("Sketch estimates: " + approximations);
            System.out.println("Sketch parameters: " + jedis.topkInfo(key));
        }
    }
}
```

Đây là ví dụ **Jedis đồng bộ** ở mức API Top-K. Trong một số phiên bản Jedis, overload `topkReserve`, `topkAdd`, `topkIncrBy` hoặc kiểu return sẽ khác đôi chút; cần kiểm tra chữ ký theo thư viện đang sử dụng trước khi biên dịch. Một kết nối `Jedis("localhost",6379)` chỉ phù hợp môi trường demo; hệ thống production cần cấu hình xác thực, TLS, pooling, timeout và cluster-aware client khi cần.

### 16.1. Không coi danh sách evicted là danh sách “sự kiện lỗi”

Phản hồi của `topkAdd`/`topkIncrBy` là danh sách những item có thể bị thay thế khỏi nhóm top khi xử lý. Đó là **thông tin biến động xu hướng**, không chứng minh một event trước đó bị hoàn tác.

Nếu muốn phát thông báo “sản phẩm A vừa rơi khỏi top 5”, có thể xử lý thông tin evicted, nhưng nên kiểm tra lại trạng thái/điều kiện phát thông báo để tránh spam khi item liên tục đi vào và rời nhóm top.

### 16.2. Tạo DTO thể hiện tính ước lượng

Không nên khai báo DTO tên `exactViewCount` khi số lấy từ Top-K:

```java
public record TrendingProduct(
    String productId,
    long estimatedFrequency,
    String sourceSketchKey,
    boolean approximate
) {}
```

Nếu cần số chính xác, chỉ điền `exactViewCount` từ bộ đếm exact được quản lý riêng. Các số từ `topkListWithCount` nên được đặt tên và chú thích rõ là **ước lượng**, tránh để downstream sử dụng làm số liệu giao dịch.

### 16.3. Java thu thập event theo window

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class TopKKeyFactory {
    private static final DateTimeFormatter HOUR =
        DateTimeFormatter.ofPattern("yyyyMMdd'T'HH")
            .withZone(ZoneOffset.UTC);

    public static String hourKey(Instant occurredAt) {
        return "prod:shop:topk:products:hour:"
            + HOUR.format(occurredAt) + "Z";
    }
}
```

Hàm này chỉ **tạo tên key**. Quy trình ứng dụng phải đảm bảo sketch được reserve đúng tham số và đặt TTL khi bucket mới xuất hiện; khi nhiều worker cùng khởi tạo, cần xử lý cạnh tranh `TOPK.RESERVE` báo key đã tồn tại. Đừng bắt tất cả exception rồi coi như khởi tạo thành công: lỗi kết nối, sai kiểu và sai tham số cần được phân biệt.

## 17. Tối ưu hiệu năng và theo dõi bộ nhớ

### 17.1. Chi phí cập nhật

Theo tài liệu lệnh Redis:

- `TOPK.RESERVE`: O(1) ở mức khởi tạo theo cú pháp, nhưng lượng bộ nhớ cấp phát vẫn phụ thuộc tham số sketch.
- `TOPK.ADD`: mức công việc tăng theo số item được gửi và tham số depth.
- `TOPK.INCRBY`: mức công việc còn tăng theo increment, vì vậy batch có trọng số cực lớn không miễn phí.
- `TOPK.LIST`: trả tối đa K ứng viên; không nên liên tục yêu cầu danh sách lớn từ mọi request HTTP.
- `TOPK.QUERY`: chi phí tăng theo số item được hỏi.
- `TOPK.INFO`: xem cấu hình, thường nhẹ hơn so với quét dữ liệu.

Đừng suy rằng “Top-K dùng ít bộ nhớ” đồng nghĩa **mọi cấu hình và mọi workload đều nhanh hơn Hash/ZSET**. Trên tập key nhỏ chỉ có vài chục item, bộ đếm chính xác có thể đơn giản hơn và đủ nhanh.

### 17.2. Một Top-K key có thể trở thành hot key

Trong Redis Cluster, một key Top-K nằm trên một hash slot. Nếu mọi dịch vụ đều cập nhật `prod:shop:topk:all-products` với lưu lượng rất cao, shard đang giữ key có thể thành điểm nóng.

Những cách chia tải có thể cân nhắc:

- Partition theo tenant, category, service hoặc bucket thời gian.
- Thu thập theo batch có giới hạn ở tầng producer.
- Dùng pipeline để giảm round-trip mạng, nhưng vẫn kiểm soát số lệnh gửi trong một lượt.
- Chọn kiến trúc ingest theo luồng và giới hạn retry.
- Nếu cần top toàn cục, thiết kế nguồn event và aggregator **có thể tái tính**, không kỳ vọng chỉ gộp các danh sách top từng partition sẽ cho kết quả chính xác.

### 17.3. Theo dõi key

```redis
TOPK.INFO demo:topk:lab:basic
TOPK.LIST demo:topk:lab:basic
TTL demo:topk:lab:basic
MEMORY USAGE demo:topk:lab:basic
```

`TOPK.INFO` cho cấu hình; `TTL` cho thời hạn key; `MEMORY USAGE` có thể giúp ước lượng bộ nhớ Redis dùng cho key khi lệnh được hỗ trợ và ACL cho phép. Khi đo, so sánh trên cùng môi trường/version và cùng quy mô sự kiện.

## 18. Đánh giá chất lượng Top-K bằng ground truth

Một benchmark đáng tin cậy không chỉ kiểm tra lệnh có trả `OK`. Hãy lấy một **chuỗi sự kiện mẫu có thể phát lại**, đồng thời tính số đếm chính xác bằng Hash hoặc công cụ offline.

### 18.1. Dựng bảng đếm đúng

Giả sử bộ dữ liệu test có 10.000 event. Trên mỗi event:

```text
event = productView(productId)

Exact counts:
    exact[productId] += 1

Sketch:
    TOPK.ADD sketchKey productId
```

Sau khi ingest xong, sắp xếp `exact` giảm dần để lấy top K chuẩn. So sánh danh sách trả từ `TOPK.LIST` với danh sách đó.

**Điều kiện:** cả hai nhánh phải nhận **cùng sự kiện đúng một lần**. Nếu nhánh Hash mất event hoặc nhánh sketch bị retry trùng, bạn không còn đo sai số thuật toán một cách công bằng.

### 18.2. Precision@K và Recall@K

Gọi `E` là tập K item top thật; `A` là tập ứng viên Top-K trả về.

\[
\operatorname{Precision@K} =
\frac{|A \cap E|}{|A|}
\qquad
\operatorname{Recall@K} =
\frac{|A \cap E|}{|E|}
\]

Nếu `A` luôn có K item và `E` có K item, hai chỉ số này bằng nhau. Nhưng ở giai đoạn đầu ít item hoặc có ties, nên kiểm soát cách xác định ground truth và độ lớn tập thực tế.

Ví dụ:

```text
Exact Top-5 = {A, B, C, D, E}
Sketch     = {A, B, C, D, X}
Overlap    = 4

Precision@5 = 4/5 = 0.8
Recall@5    = 4/5 = 0.8
```

### 18.3. Kiểm tra thêm sai số ước lượng và độ ổn định

Nếu giao diện có hiển thị số `WITHCOUNT`, đo chênh lệch so với số thật của từng ứng viên. Với sketch có đặc tính ước lượng không chính xác, đánh giá riêng **kết quả nhận diện ứng viên** và **độ chính xác của count**.

Nên chạy nhiều workload:

- Phân bố đồng đều (nhiều item có tần suất gần nhau).
- Phân bố lệch mạnh (một vài heavy hitter rõ rệt).
- Một nhóm heavy hitter xuất hiện muộn.
- Luồng lớn có nhiều item chỉ xuất hiện một lần.
- Sự kiện có trọng số/`INCRBY`.
- Nhiều producer và những batch đến không theo thứ tự thời gian nghiệp vụ.

Đo đồng thời `MEMORY USAGE`, CPU, latency cập nhật và độ chính xác để chọn tham số cân bằng.

## 19. Tình huống ứng dụng: bảng top sản phẩm theo lượt xem

Một dịch vụ `shop` muốn hiển thị **“Top 10 sản phẩm được quan tâm trong giờ hiện tại”**. Luồng sự kiện có dạng:

```json
{"eventId":"evt-001","productId":"p101","type":"product_view","occurredAt":"2026-11-29T01:10:00Z"}
```

Đề xuất:

1. Chọn bucket theo `occurredAt` UTC, ví dụ `prod:shop:topk:views:hour:20261129T01Z`.
2. Khởi tạo `TOPK.RESERVE key 10 200 7 0.9` khi bucket được tạo; `EXPIRE` dài hơn cửa sổ 1 giờ để còn thời gian truy vấn và xử lý event trễ.
3. Với một view hợp lệ, cập nhật `TOPK.ADD key p101`; với batch đã kiểm soát, có thể dùng `TOPK.INCRBY`.
4. Gọi `TOPK.LIST key` để lấy danh sách ứng viên rồi lấy thông tin sản phẩm từ nguồn sản phẩm/cached catalog.
5. Nếu cần hiển thị **lượt xem chính xác**, bổ sung bộ đếm exact hoặc hệ analytics đã được đối soát.
6. Chấp nhận rằng nếu người dùng yêu cầu 10 sản phẩm mà thời điểm đầu giờ chỉ có 3 item, kết quả có thể ít hơn 10.

### 19.1. Các quyết định nghiệp vụ quan trọng

| Câu hỏi | Quyết định phải xác định |
| --- | --- |
| Một người refresh trang 5 lần có tính là 5 view? | Cần event definition và anti-bot, không chỉ TOPK.ADD |
| Event bị retry có được tính lại? | Idempotency theo eventId |
| Event trễ được đưa vào giờ nào? | Event time hay ingestion time |
| Lượt xem của bot/nhân viên nội bộ có tính? | Bộ lọc trước khi cập nhật sketch |
| Có cần giải thích chính xác vì sao p101 xếp #1? | Chọn exact counts hoặc phép xác minh ngoài Top-K |
| Một sản phẩm bị xóa khỏi catalog thì sao? | Lọc kết quả khi render; không có TOPK.REM chính xác |
| Khi nào bucket biến mất? | TTL và chính sách retention |

### 19.2. Không trực tiếp dùng sketch để quyết định tiền thưởng

Top-K phù hợp làm **tín hiệu gợi ý/xu hướng**. Nếu người bán được thưởng vì đứng top 1 theo lượt mua, cần một hệ đếm có tính kiểm toán và chống trùng giao dịch. Sai số hoặc event trùng từ sketch không phù hợp làm cơ sở thanh toán.

## 20. Những lỗi thiết kế thường gặp

| Nhầm lẫn | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Coi `TOPK.LIST` là top K chính xác | Hiển thị thứ hạng như chắc chắn đúng | Ghi nhãn ước lượng, xác minh bằng exact counts khi quan trọng |
| Coi `TOPK.LIST WITHCOUNT` là số lượt xem thật | Báo cáo sai | Dùng bộ đếm chính xác cho dữ liệu tài chính |
| Dùng `TOPK.COUNT` cho tính năng mới | Phụ thuộc lệnh deprecated/ước lượng không đại diện | Tránh dùng, lưu exact count khi cần |
| `TOPK.QUERY = 0` nghĩa item chưa xuất hiện | Diễn giải sai lịch sử | QUERY chỉ nói về nhóm ứng viên hiện tại |
| `TOPK.ADD` trả nil nghĩa lệnh không ghi | Bỏ qua event hợp lệ | Nil chỉ nói không có item bị đẩy ra |
| `TOPK.ADD` trả một tên nghĩa đã xóa event | Nhầm biến động ứng viên và xóa dữ liệu | Evicted là thành viên rời Top-K |
| Dùng `TOPK.INCRBY` với số âm | Lỗi tham số, không sửa được sự kiện | Dùng exact counter hoặc rebuild |
| Dùng increment quá 100.000 | Lệnh báo lỗi/không phù hợp | Giới hạn/chia batch và kiểm soát retry |
| Cho rằng decay giảm 10% mỗi phút | Kết quả thời gian sai | Decay là xác suất nội bộ, không phải thời gian |
| Dùng một sketch mãi mãi cho top “15 phút” | Không có sliding window thực sự | Thiết kế bucket/window và retention |
| Gộp top 10 của 24 giờ thành top 10 ngày và coi exact | Mất item đứng #11 nhiều giờ | Ingest sketch ngày hoặc tái tính từ log gốc |
| Producer retry cùng event | Count bị nhân đôi | Idempotency trước cập nhật |
| Khởi tạo Top-K khi key đã tồn tại | `TOPK.RESERVE` lỗi | Reserve một lần, xử lý race và trạng thái triển khai |
| `TOPK.ADD` vào key đã hết TTL | Lỗi key chưa được reserve | Khởi tạo lại theo vòng đời bucket |
| Chọn K, width, depth theo cảm tính | Bộ nhớ lớn hoặc chất lượng kém | Benchmark với ground truth |
| Đưa user ID/IP vào dashboard tùy tiện | Rò rỉ dữ liệu nhạy cảm | ACL, hashing/aggregation hợp lý và chính sách bảo mật |

## 21. Câu hỏi tự đánh giá

1. Vì sao Top-K thường dùng ít bộ nhớ hơn một Hash lưu bộ đếm của **mọi** phần tử phân biệt?
2. `TOPK.QUERY key p101` trả `1` có chứng minh `p101` nằm chính xác trong top K của toàn bộ sự kiện không?
3. `TOPK.ADD` trả tên `p200` có nghĩa Redis đã xóa một bản ghi `p200` khỏi hệ thống hay không?
4. `TOPK.INCRBY key p101 1000` có bảo đảm `TOPK.COUNT key p101` tăng đúng 1000 không?
5. Vì sao `TOPK.COUNT` không nên được dùng để lập báo cáo doanh thu?
6. Làm thế nào để có top 10 sản phẩm được xem **trong một giờ**, thay vì từ lúc khởi tạo server?
7. `decay = 0.9` có đồng nghĩa tự giảm bộ đếm 10% mỗi giờ không?
8. Nếu một item đứng thứ 11 trong mọi giờ nhưng có tổng ngày cao, việc gộp top 10 từng giờ có thể làm mất nó như thế nào?
9. So sánh Top-K với Sorted Set khi cần hỗ trợ xóa item hoặc trừ score.
10. Khi cùng event được gửi lại sau timeout, Top-K có tự loại trừ trùng lặp không?
11. Nếu muốn đổi `k` từ 10 thành 100, tại sao cần chiến lược khởi tạo lại và replay dữ liệu?
12. Vì sao bài benchmark cần kiểm tra cả precision/recall và latency/memory?

## 22. Checklist trước khi dùng Redis Top-K trong production

1. **Đã kiểm tra hỗ trợ TOPK?** Server có chức năng Top-K/RedisBloom; client và ACL cho phép các lệnh liên quan.
2. **Đã xác định ý nghĩa “xuất hiện”?** Event hợp lệ, chống bot, khử trùng lặp, thời điểm và tenant rõ ràng.
3. **Đã chọn K theo yêu cầu?** Không lấy K vô hạn hoặc nhỏ quá mức khi phải giữ nhiều ứng viên.
4. **Đã đo width/depth/decay?** Dùng workload thật và ground truth; ghi lại tham số trong tài liệu vận hành.
5. **Đã phân biệt xấp xỉ và exact?** Không dùng kết quả sketch làm dữ liệu đối soát, thanh toán, quota.
6. **Đã hiểu tất cả phản hồi?** `ADD/INCRBY` trả item bị đẩy hoặc nil; `LIST` là danh sách ứng viên; `QUERY` là membership hiện tại.
7. **Không phụ thuộc TOPK.COUNT?** Lệnh deprecated và count không đại diện cho số xuất hiện thực tế.
8. **Đã thiết kế window?** Chọn event time/ingest time, bucket, TTL và late events.
9. **Đã xử lý key lifecycle?** Reserve đúng lúc, tránh tạo trùng, khởi tạo lại nếu TTL hết hạn.
10. **Đã có idempotency?** Retry có thể cập nhật sketch nhiều lần; yêu cầu chống trùng phải được xử lý rõ.
11. **Đã thiết kế khi thay đổi tham số?** Tạo sketch mới, chạy song song/replay và chuyển đổi có kiểm soát.
12. **Đã tính đến hot key/cluster?** Partition phù hợp, batch có giới hạn, giám sát shard quá tải.
13. **Đã kiểm soát tài nguyên?** Theo dõi memory, CPU, latency, số key bucket và eviction policy.
14. **Đã phân quyền thông tin?** Bảo vệ item ID, tên người dùng, IP hoặc thông tin nhạy cảm trong kết quả.
15. **Đã kiểm thử khả năng khôi phục?** Persistence, backup/restore, failover và replay event nguồn theo yêu cầu sản phẩm.

## 23. Tài liệu tham khảo

- Redis — [Top-K data type](https://redis.io/docs/latest/develop/data-types/probabilistic/top-k/): giới thiệu thuật toán HeavyKeeper, các kịch bản heavy hitters và điều chỉnh tham số.
- Redis — [TOPK.RESERVE](https://redis.io/docs/latest/commands/topk.reserve/): cú pháp khởi tạo, `k`, `width`, `depth`, `decay`.
- Redis — [TOPK.ADD](https://redis.io/docs/latest/commands/topk.add/): cập nhật luồng và item bị đẩy khỏi danh sách.
- Redis — [TOPK.INCRBY](https://redis.io/docs/latest/commands/topk.incrby/): cập nhật có trọng số và giới hạn increment.
- Redis — [TOPK.LIST](https://redis.io/docs/latest/commands/topk.list/), [TOPK.QUERY](https://redis.io/docs/latest/commands/topk.query/), [TOPK.INFO](https://redis.io/docs/latest/commands/topk.info/): đọc ứng viên, membership hiện tại và cấu hình.
- Redis — [TOPK.COUNT](https://redis.io/docs/latest/commands/topk.count/): cảnh báo deprecated và giới hạn độ chính xác của count.

**Kết luận:** Redis Top-K giúp phát hiện **những phần tử xuất hiện nhiều** trong luồng sự kiện bằng một sketch xác suất có kích thước kiểm soát được. Nó đặc biệt hữu ích cho dashboard xu hướng, cảnh báo lưu lượng bất thường và chọn ứng viên nổi bật khi bộ đếm exact cho mọi item quá tốn bộ nhớ. Tuy nhiên, `TOPK.LIST` và số đếm đi kèm không phải chứng cứ xếp hạng hay tần suất tuyệt đối; thiết kế tốt cần kết hợp tham số phù hợp, cửa sổ thời gian rõ ràng, idempotency, kiểm thử so với ground truth và nguồn đếm chính xác khi kết quả ảnh hưởng trực tiếp tới nghiệp vụ.
