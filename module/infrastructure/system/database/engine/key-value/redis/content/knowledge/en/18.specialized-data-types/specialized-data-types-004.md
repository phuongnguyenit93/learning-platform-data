# TS.MRANGE, gộp mẫu và tổng hợp theo thời gian trong Redis

Hệ thống giám sát có thể ghi liên tục các mẫu nhiệt độ, CPU, độ trễ API, điện năng, lượng truy cập hoặc tín hiệu từ thiết bị IoT. Khi số chuỗi đo lên tới hàng nghìn hoặc hàng triệu, ứng dụng cần truy vấn không chỉ một sensor mà còn những câu hỏi dạng: **nhiệt độ trung bình mỗi hai phút tại khu vực phía bắc là bao nhiêu**, **máy chủ nào có giá trị cao nhất trong mỗi cửa sổ**, hoặc **trong một giờ vừa qua có bao nhiêu mẫu hợp lệ?**

Trong hệ sinh thái Redis, **RedisTimeSeries** cung cấp các lệnh chuyên dụng cho chuỗi thời gian. **TS.MRANGE** truy vấn đồng thời nhiều time series theo **labels**, **AGGREGATION** gộp các mẫu của từng chuỗi vào bucket thời gian, còn **GROUPBY ... REDUCE** tổng hợp các chuỗi thuộc cùng nhóm. Nếu không phân biệt ba tầng này, dashboard rất dễ hiển thị một phép tính đúng về kỹ thuật nhưng sai về nghiệp vụ.

Bài thuộc chương **Dữ liệu chuyên biệt** của module Redis, kết nối kiến thức về thiết kế key, TTL và retention, Java client, replication, Redis Cluster, giám sát hiệu năng và xử lý sự cố.

## 1. RedisTimeSeries và mục tiêu của TS.MRANGE

Một time series được lưu dưới một Redis key với các mẫu **(timestamp, value)**:

- **Timestamp** là số nguyên tính theo **mili giây từ Unix epoch**.
- **Value** là giá trị đo dạng số thực.
- **Labels** là metadata dạng tên–giá trị của **toàn bộ chuỗi**, ví dụ metric=temp, site=lab, zone=north.
- **Sample** khác với label: timestamp/value thuộc từng điểm đo, còn label dùng để nhận diện và lựa chọn chuỗi.

~~~text
ts:lab:temp:A
  labels: metric=temp, site=lab, zone=north, device=A
  1710000000000 -> 20
  1710000060000 -> 22
  1710000120000 -> 24
  1710000180000 -> 26
~~~

Các lệnh quan trọng:

| Lệnh | Mục đích |
| --- | --- |
| **TS.CREATE** | Tạo time series, cấu hình labels và retention |
| **TS.ADD** | Thêm một mẫu vào chuỗi |
| **TS.MADD** | Thêm nhiều mẫu |
| **TS.RANGE** | Đọc một chuỗi theo khoảng thời gian |
| **TS.MRANGE** | Đọc nhiều chuỗi được chọn bằng labels |
| **TS.MREVRANGE** | Đọc nhiều chuỗi theo chiều thời gian giảm |
| **TS.GET / TS.MGET** | Đọc mẫu gần nhất của một hoặc nhiều chuỗi |
| **TS.INFO** | Kiểm tra metadata, retention và compaction |
| **TS.CREATERULE** | Tạo quy tắc tổng hợp dữ liệu sang chuỗi khác |

RedisTimeSeries không mặc định có mặt trên mọi Redis server cơ bản. Các lệnh TS.* cần tính năng Time Series có trong bản Redis/phân phối đang dùng.

## 2. Kiểm tra môi trường và khởi tạo dữ liệu học tập

Trên Redis local hoặc staging:

~~~bash
redis-cli COMMAND INFO TS.CREATE
redis-cli COMMAND INFO TS.ADD
redis-cli COMMAND INFO TS.MRANGE
redis-cli MODULE LIST
~~~

COMMAND INFO giúp biết command có được đăng ký hay không. MODULE LIST có thể hữu ích trên bản sử dụng module, nhưng không phải phép kiểm tra duy nhất ở những bản tích hợp Time Series. Cần đối chiếu thêm phiên bản, ACL và topology Redis Cluster.

### 2.1. Ba cảm biến giả lập

Chỉ dùng các key có prefix **ts:lab:** trên môi trường test:

~~~bash
redis-cli DEL ts:lab:temp:A ts:lab:temp:B ts:lab:temp:C

redis-cli TS.CREATE ts:lab:temp:A \
  LABELS metric temp site lab zone north device A

redis-cli TS.CREATE ts:lab:temp:B \
  LABELS metric temp site lab zone north device B

redis-cli TS.CREATE ts:lab:temp:C \
  LABELS metric temp site lab zone south device C
~~~

Ghi bốn mẫu cách nhau một phút cho mỗi cảm biến:

~~~bash
redis-cli TS.ADD ts:lab:temp:A 1710000000000 20
redis-cli TS.ADD ts:lab:temp:A 1710000060000 22
redis-cli TS.ADD ts:lab:temp:A 1710000120000 24
redis-cli TS.ADD ts:lab:temp:A 1710000180000 26

redis-cli TS.ADD ts:lab:temp:B 1710000000000 18
redis-cli TS.ADD ts:lab:temp:B 1710000060000 20
redis-cli TS.ADD ts:lab:temp:B 1710000120000 22
redis-cli TS.ADD ts:lab:temp:B 1710000180000 24

redis-cli TS.ADD ts:lab:temp:C 1710000000000 30
redis-cli TS.ADD ts:lab:temp:C 1710000060000 32
redis-cli TS.ADD ts:lab:temp:C 1710000120000 34
redis-cli TS.ADD ts:lab:temp:C 1710000180000 36
~~~

Bảng dữ liệu chuẩn của bài:

| Timestamp (ms) | Phút tương đối | A: north | B: north | C: south |
| --- | ---: | ---: | ---: | ---: |
| 1710000000000 | 0 | 20 | 18 | 30 |
| 1710000060000 | 1 | 22 | 20 | 32 |
| 1710000120000 | 2 | 24 | 22 | 34 |
| 1710000180000 | 3 | 26 | 24 | 36 |

**1710000000000** là bội của **120000**, nên những ví dụ bucket 2 phút căn theo epoch có ranh giới dễ kiểm tra. Các giá trị chỉ là dữ liệu giả lập, thống nhất đơn vị độ C.

## 3. Cú pháp TS.MRANGE

Cú pháp rút gọn để nhận diện những nhóm tùy chọn chính:

~~~redis
TS.MRANGE fromTimestamp toTimestamp
  [LATEST]
  [FILTER_BY_TS timestamp ...]
  [FILTER_BY_VALUE min max]
  [WITHLABELS | SELECTED_LABELS label ...]
  [COUNT count]
  [ALIGN align]
  [AGGREGATION aggregator bucketDuration
    [BUCKETTIMESTAMP start|end|mid] [EMPTY]]
  FILTER filterExpr ...
  [GROUPBY label REDUCE reducer]
~~~

Chi tiết tùy chọn có thể thay đổi theo RedisTimeSeries version. Các nhóm cần hiểu:

| Thành phần | Ý nghĩa |
| --- | --- |
| **fromTimestamp / toTimestamp** | Giới hạn khoảng thời gian |
| **FILTER** | Chọn những time series có labels phù hợp |
| **FILTER_BY_TS** | Lọc mẫu theo timestamp cụ thể |
| **FILTER_BY_VALUE** | Lọc mẫu theo khoảng giá trị |
| **WITHLABELS** | Trả labels kèm dữ liệu |
| **SELECTED_LABELS** | Chỉ trả labels được chỉ định |
| **COUNT** | Giới hạn số mẫu/bucket kết quả |
| **ALIGN** | Căn mốc bắt đầu bucket |
| **AGGREGATION** | Gộp theo thời gian bên trong từng time series |
| **GROUPBY ... REDUCE** | Gộp giữa các time series có cùng label |

### 3.1. Đọc tất cả cảm biến

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS FILTER metric=temp site=lab
~~~

Truy vấn này chọn A, B, C vì cả ba cùng metric=temp và site=lab, đồng thời trả samples trong khoảng thời gian chỉ định. Không cần liệt kê ba key.

### 3.2. Đọc chỉ khu vực north

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER metric=temp site=lab zone=north
~~~

Kết quả chỉ gồm A và B. **FILTER zone=north chọn chuỗi có nhãn north**, không tự lọc từng sample theo vị trí lịch sử của sensor.

### 3.3. Đừng nhầm TS.RANGE với TS.MRANGE

~~~bash
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000
~~~

TS.RANGE biết rõ một key đầu vào. TS.MRANGE lựa chọn nhiều key bằng index labels và có thể gộp theo nhóm; chi phí phụ thuộc vào số chuỗi được chọn, không tự động miễn phí khi số chuỗi tăng lớn.

## 4. Thiết kế label để FILTER chính xác

Các labels thường dùng trong dữ liệu telemetry:

~~~text
metric = temp
unit   = celsius
site   = lab
zone   = north
device = A
tenant = tenant42
~~~

Một chính sách labels hợp lý:

1. Giữ **metric và unit** nhất quán; không trộn nhiệt độ với độ ẩm.
2. Giữ tên zone và site theo enum/casing thống nhất.
3. Cung cấp tenant bắt buộc nếu chia sẻ hạ tầng nhiều tổ chức.
4. Tránh ghi requestId làm label nếu không thực sự cần truy vấn theo requestId.
5. Không đổi nhãn mô tả lịch sử thiết bị tùy tiện nếu việc đổi nhãn làm các mẫu trước bị hiểu là thuộc khu vực mới.
6. Không lưu secret/password/token vào labels.

### 4.1. Filter không phải kiểm tra phân quyền

Nếu có label tenant=tenant42, Java API phải lấy tenant42 từ danh tính đã xác thực và bắt buộc giới hạn truy vấn. Nếu người dùng được phép gửi mọi bộ lọc tùy ý, họ có thể truy vấn dữ liệu tenant khác.

**Label index là công cụ tra cứu, không phải access-control boundary.** Redis ACL, phân tách key và phân quyền API vẫn cần được triển khai.

### 4.2. Chi phí cardinality

Hệ thống có 10.000 thiết bị × 5 metric có thể tạo 50.000 chuỗi. Nếu tạo riêng một time series cho mỗi request, số key và metadata nhãn có thể tăng rất nhanh.

Nên dùng định danh ổn định theo thiết bị và loại metric, kết hợp retention/compaction, thay vì biến mọi sự kiện đơn lẻ thành một chuỗi mới.

## 5. AGGREGATION gộp mẫu theo bucket thời gian

Một phép tổng hợp chia timeline thành các bucket có cùng độ dài **bucketDuration** và áp dụng aggregator cho các sample của từng chuỗi trong bucket ấy.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

**120000** nghĩa là 120.000 ms = 2 phút. Với A:

~~~text
Bucket 0: [1710000000000, 1710000120000)
  Samples: 20, 22
  avg = 21

Bucket 1: [1710000120000, 1710000240000)
  Samples: 24, 26
  avg = 25
~~~

Bảng tổng hợp riêng từng chuỗi:

| Series | Bucket bắt đầu 1710000000000 | Bucket bắt đầu 1710000120000 |
| --- | ---: | ---: |
| A | 21 | 25 |
| B | 19 | 23 |
| C | 31 | 35 |

Ở bước này **A và B chưa được gộp thành north**. Mỗi chuỗi có kết quả riêng.

### 5.1. Bucket là khoảng nửa mở

Mỗi bucket được mô tả bằng:

\[
[b,\;b+d)
\]

với b là timestamp đầu bucket và d là duration.

Mẫu đúng timestamp b+d thuộc bucket kế tiếp, không thuộc bucket trước. Khoảng TS.MRANGE từ fromTimestamp đến toTimestamp và các bucket phải được phân biệt: một truy vấn chứa mốc cuối không làm bucket kết thúc tại mốc cuối ấy.

~~~mermaid
flowchart LR
    A["Phút 0: 20"] --> B["Bucket 0: phút [0,2)"]
    C["Phút 1: 22"] --> B
    D["Phút 2: 24"] --> E["Bucket 1: phút [2,4)"]
    F["Phút 3: 26"] --> E
    B --> G["avg = 21"]
    E --> H["avg = 25"]
~~~

Một bucket có ít sample hơn dự kiến vẫn tổng hợp từ những sample hiện có; Redis không tự thêm dữ liệu thiếu để đủ số lần đo.

## 6. Các aggregator và ý nghĩa đo lường

| Aggregator | Phép tính | Tình huống phù hợp |
| --- | --- | --- |
| **avg** | Trung bình cộng theo sample | Nhiệt độ/latency trung bình theo mẫu |
| **sum** | Tổng giá trị trong bucket | Lượng sự kiện hoặc giá trị có thể cộng |
| **min** | Mẫu nhỏ nhất | Giới hạn dưới, nhiệt độ thấp nhất |
| **max** | Mẫu lớn nhất | Spike, nhiệt độ cao nhất |
| **count** | Số sample | Tần suất ghi dữ liệu |
| **first** | Giá trị đầu bucket theo thời gian | Trạng thái đầu kỳ |
| **last** | Giá trị cuối bucket theo thời gian | Trạng thái cuối kỳ |
| **range** | max - min | Biên độ dao động |
| **std.p / std.s** | Độ lệch chuẩn tổng thể / mẫu | Mức phân tán |
| **var.p / var.s** | Phương sai tổng thể / mẫu | Phân tích độ biến thiên |

Một số phiên bản có thể hỗ trợ thêm aggregator chuyên biệt. Khi dùng trong production, cần kiểm tra **tên aggregator và cách xử lý missing/NaN** trên RedisTimeSeries đã triển khai.

### 6.1. AVG theo sample không nhất thiết là AVG theo thời gian

Nếu cảm biến gửi 10 mẫu trong phút đầu và một mẫu trong phút sau, avg sẽ đặt trọng số lớn hơn cho phút đầu. Nếu nghiệp vụ cần thời gian mỗi giá trị có hiệu lực, phải thiết kế một phương pháp tính **time-weighted average** thích hợp.

### 6.2. SUM nhiệt độ thường không phải metric hữu ích

Tổng 20°C + 22°C = 42 không đại diện “nhiệt độ của phòng” theo một nghĩa vật lý hữu ích. AVG, min hoặc max thường phù hợp hơn.

Trái lại, nếu mỗi sample là số đơn phát sinh trong **một khoảng không trùng nhau**, SUM có thể đại diện tổng số đơn trong bucket.

### 6.3. Count là số lần lấy mẫu, không phải số thiết bị

Nếu một cảm biến ghi 100 lần trong bucket, AGGREGATION count trả 100. Nó không có nghĩa có 100 cảm biến hoặc 100 giây đã đo.

## 7. GROUPBY ... REDUCE gộp giữa nhiều chuỗi

TS.MRANGE hỗ trợ kết quả nhóm theo label:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg
~~~

Lệnh này gồm hai bước logic:

1. **AGGREGATION avg 120000**: lấy trung bình 2 phút của từng sensor.
2. **GROUPBY zone REDUCE avg**: tại mỗi mốc bucket, lấy trung bình giữa các sensor cùng zone.

Tính tay bucket đầu:

~~~text
A (north) = (20 + 22) / 2 = 21
B (north) = (18 + 20) / 2 = 19
C (south) = (30 + 32) / 2 = 31

north = (21 + 19) / 2 = 20
south = 31
~~~

Bucket sau:

~~~text
A (north) = (24 + 26) / 2 = 25
B (north) = (22 + 24) / 2 = 23
C (south) = (34 + 36) / 2 = 35

north = (25 + 23) / 2 = 24
south = 35
~~~

Bảng kết quả kỳ vọng:

| Group | Bucket start | REDUCE avg |
| --- | --- | ---: |
| north | 1710000000000 | 20 |
| north | 1710000120000 | 24 |
| south | 1710000000000 | 31 |
| south | 1710000120000 | 35 |

Định dạng tên chuỗi nhóm và cấu trúc RESP có thể khác giữa các phiên bản/client. Khi kiểm tra, đối chiếu trước tiên **zone, timestamp và giá trị** chứ không hardcode toàn bộ văn bản CLI.

### 7.1. Khác nhau giữa FILTER và GROUPBY

- **FILTER zone=north** chọn các chuỗi có nhãn north trước khi tính.
- **GROUPBY zone** phân chia tập chuỗi đã được FILTER chọn thành các nhóm theo giá trị zone.
- Nếu FILTER chỉ chọn north, GROUPBY không tự đưa south quay trở lại.

### 7.2. Đồng bộ timestamp trước khi REDUCE

Reducer gộp những điểm có cùng timestamp đầu ra. Nếu raw series được ghi ở những thời điểm khác nhau, GROUPBY trên raw sample có thể không cho kết quả “trung bình cùng phút” theo ý muốn.

**AGGREGATION với cùng bucketDuration và ALIGN** là cách đưa các chuỗi về các mốc thời gian có thể so sánh.

## 8. REDUCE sum, min, max, avg: chọn đúng tầng tính

Có thể thay đổi reducer:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE min
~~~

Với north, kết quả min của **các bucket averages** là **19** ở bucket 0 và **23** ở bucket 1.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE max
~~~

Với north, kết quả là **21** và **25**.

Đừng hiểu REDUCE min trên các giá trị AVG tương đương “min của mọi raw sample trong khu vực”. Muốn min của raw samples, dùng phép tổng hợp/giảm phù hợp từ đầu.

### 8.1. Sum của count

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION count 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum
~~~

Trong dữ liệu demo, mỗi chuỗi có **hai mẫu trong bucket**. Nhóm north có hai cảm biến, nên **tổng sample count = 4** trong mỗi bucket; south có một cảm biến, tổng = 2.

### 8.2. Unit và metric phải nhất quán

Không nên gộp cùng một nhóm các series có value là **nhiệt độ °C**, **độ ẩm %** và **điện năng kWh**. Label filter phải chọn đúng metric/unit trước khi GROUPBY.

## 9. Bẫy trung bình của các trung bình

Đây là lỗi đặc biệt nguy hiểm khi các thiết bị gửi mẫu với tần suất khác nhau.

Giả sử trong cùng bucket:

~~~text
Sensor A: 1 sample có value 20
Sensor B: 3 samples có values 30, 30, 30
~~~

Nếu dùng AGGREGATION avg rồi GROUPBY zone REDUCE avg:

\[
\frac{20+30}{2}=25
\]

Nhưng nếu muốn trung bình của **toàn bộ bốn sample**:

\[
\frac{20+30+30+30}{4}=27.5
\]

**25** là trung bình mỗi cảm biến có trọng số như nhau. **27,5** là trung bình mỗi sample có trọng số như nhau. Không có giá trị nào luôn đúng nếu chưa nêu rõ câu hỏi.

### 9.1. Cách tính trung bình theo sample

Tính tổng và số mẫu của từng bucket, rồi cộng giữa các sensor:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION sum 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION count 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum
~~~

Trong Java:

~~~text
weightedAverage(zone, bucket) =
    totalSum(zone, bucket) / totalCount(zone, bucket)
~~~

Chỉ chia nếu **totalCount > 0**. Ghép hai kết quả theo **(zone, timestamp)**, không dựa vào chỉ số trong hai danh sách vì bucket có thể thiếu.

**Giới hạn nhất quán:** hai TS.MRANGE chạy tách biệt có thể thấy dữ liệu thay đổi giữa hai lần gọi. Nếu cần snapshot tuyệt đối, phải thiết kế cơ chế chốt dữ liệu hoặc preaggregation riêng.

### 9.2. Trung bình theo sample khác trung bình theo thời lượng

Một sensor ghi nhiều mẫu trong lúc giá trị tăng mạnh có thể khiến sample average cao hơn time-weighted average. Nếu muốn trung bình theo thời lượng, phải xác định cách nội suy, khoảng hợp lệ của giá trị và aggregator chuyên biệt phù hợp phiên bản.

Không mặc định avg trong RedisTimeSeries thực hiện mọi kiểu weighted average.

## 10. ALIGN và ranh giới bucket

Với cùng độ dài bucket, những thời điểm căn khác nhau có thể chia sample vào các nhóm khác nhau.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

**ALIGN 0** căn theo mốc epoch. Bộ dữ liệu bài học đã chọn timestamp đầu là bội của 120000, nên hai bucket 2 phút bắt đầu ở:

~~~text
1710000000000
1710000120000
~~~

Một số phiên bản hỗ trợ cách căn theo timestamp cụ thể hoặc start/end của query. Cần kiểm tra tùy chọn được bản triển khai chấp nhận.

### 10.1. Vì sao ALIGN ảnh hưởng kết quả?

Nếu query bắt đầu lệch 30 giây và dùng cách căn theo query start, ranh giới bucket có thể không còn khớp với các phút chẵn như khi ALIGN 0. Những sample gần biên có thể rơi vào nhóm khác, dẫn đến AVG khác.

Nên thống nhất **bucket duration**, **ALIGN**, **timezone của cách diễn giải** và **quy tắc timestamp hiển thị** cho toàn bộ dashboard.

### 10.2. ALIGN không sửa dữ liệu nguồn

ALIGN chỉ tác động lên cách chia bucket trong lúc tổng hợp. TS.ADD vẫn giữ nguyên timestamp đã lưu.

## 11. BUCKETTIMESTAMP: biểu diễn kết quả ở đầu, giữa hoặc cuối bucket

Tùy chọn của AGGREGATION có thể chọn timestamp đại diện:

~~~redis
AGGREGATION avg 120000 BUCKETTIMESTAMP start
AGGREGATION avg 120000 BUCKETTIMESTAMP mid
AGGREGATION avg 120000 BUCKETTIMESTAMP end
~~~

- **start** biểu diễn bucket bằng mốc đầu.
- **mid** biểu diễn bucket bằng mốc giữa.
- **end** biểu diễn bucket bằng mốc cuối theo ngữ nghĩa của RedisTimeSeries.

Đổi BUCKETTIMESTAMP **không thay đổi sample nào thuộc bucket** và không khiến cảm biến có một mẫu mới ở timestamp đó.

### 11.1. Đồng bộ biểu đồ

Nếu một dashboard đặt điểm ở đầu bucket và dashboard khác đặt ở cuối bucket, hai đường có thể nhìn lệch dù cùng dữ liệu. Điều này đặc biệt dễ gây hiểu sai khi kết hợp số liệu RedisTimeSeries với các hệ thống telemetry khác.

Ghi rõ trong API: timestamp của kết quả aggregate là **bucket start/mid/end**, không nhất thiết là timestamp của phép đo thực.

## 12. COUNT, FILTER_BY_TS và FILTER_BY_VALUE

### 12.1. COUNT giới hạn số điểm trả về

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  COUNT 2 FILTER metric=temp site=lab
~~~

COUNT dùng để giới hạn số điểm trong kết quả của mỗi chuỗi tương ứng. Khi kết hợp AGGREGATION, hãy kiểm tra ngữ nghĩa ở phiên bản đang chạy để hiểu giới hạn tác động lên raw hay aggregated result.

Không nên mở endpoint cho phép người dùng yêu cầu COUNT vô hạn hoặc khoảng thời gian nhiều năm trên dữ liệu raw.

### 12.2. FILTER_BY_VALUE lọc mẫu theo value

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_VALUE 22 30 \
  FILTER metric=temp site=lab
~~~

Với tập demo:

- A có các mẫu 22, 24, 26.
- B có 22 và 24.
- C có 30; các mẫu 32, 34, 36 nằm ngoài khoảng.

Nếu kết hợp FILTER_BY_VALUE với AVG, cần hiểu rằng bạn đang chọn **những raw sample đạt điều kiện**, không phải chọn bucket nào có trung bình đạt điều kiện. Muốn lọc theo **AVG của bucket**, có thể tính aggregate trước rồi lọc kết quả trong Java.

### 12.3. FILTER_BY_TS chọn timestamp cụ thể

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_TS 1710000000000 1710000120000 \
  FILTER metric=temp site=lab
~~~

Lệnh lấy các mẫu có hai timestamp được yêu cầu trong phạm vi query. FILTER_BY_TS khác với điều kiện khoảng fromTimestamp/toTimestamp và khác label FILTER.

## 13. EMPTY và cách diễn giải bucket không có mẫu

Một sensor offline có thể tạo khoảng trống:

~~~text
Phút:        0   1   2   3   4   5
Sensor A:   20  21   -   -  24  25
~~~

Nếu bucket 2 phút không có sample, kết quả mặc định có thể **bỏ qua bucket đó**. Tùy chọn **EMPTY** có thể đưa bucket rỗng vào kết quả theo semantics của aggregator và phiên bản RedisTimeSeries.

~~~redis
TS.MRANGE 1710000000000 1710000300000
  AGGREGATION avg 120000 EMPTY
  FILTER metric=temp site=lab
~~~

### 13.1. Missing không phải số 0

- **0°C** là mẫu đo được có giá trị thật.
- **Không có mẫu** nghĩa là thiết bị không gửi hoặc dữ liệu bị loại.
- **Không tính được average** không được tự động coi là zero.

Tự fill 0 làm nhiệt độ trung bình giảm giả tạo. API có thể trả missing/null/gap, forward-fill trong khoảng tuổi hợp lệ, nội suy có điều kiện hoặc đánh dấu sensor offline.

### 13.2. Groupby trên dữ liệu thưa

Nếu nhóm north có A gửi mẫu nhưng B im lặng trong một bucket, REDUCE avg có thể chỉ tính trên chuỗi còn kết quả tại timestamp ấy. Như vậy group average thay đổi cả do **giá trị** lẫn **số cảm biến tham gia**.

Nên theo dõi count/số thiết bị có dữ liệu và nêu rõ policy khi sensor mất dữ liệu, nhất là với cảnh báo an toàn.

## 14. LATEST và compaction rules

RedisTimeSeries cho phép tạo chuỗi tổng hợp từ chuỗi gốc bằng **TS.CREATERULE**.

### 14.1. Tạo raw và aggregate series

~~~bash
redis-cli DEL ts:lab:raw:cpu ts:lab:avg1m:cpu

redis-cli TS.CREATE ts:lab:raw:cpu \
  LABELS metric cpu layer raw site lab device hostA

redis-cli TS.CREATE ts:lab:avg1m:cpu \
  LABELS metric cpu layer avg1m site lab device hostA

redis-cli TS.CREATERULE ts:lab:raw:cpu ts:lab:avg1m:cpu \
  AGGREGATION avg 60000
~~~

Ví dụ hai series có cùng metric nhưng **layer khác nhau**, giúp API chọn raw hoặc aggregate mà không tính đúp.

### 14.2. Bucket compaction chưa hoàn tất

Compaction rule thường materialize dữ liệu tổng hợp khi bucket đáp ứng quy tắc hoàn tất của RedisTimeSeries. Bucket hiện tại có thể còn đang nhận mẫu, nên chuỗi đích chưa có kết quả cuối như các bucket đã đóng.

**LATEST** trong một số trường hợp hỗ trợ giúp xem giá trị mới của bucket compaction chưa hoàn tất:

~~~bash
redis-cli TS.MRANGE - + LATEST \
  FILTER metric=cpu layer=avg1m site=lab
~~~

Không hiểu LATEST như một cách lấy tất cả mẫu mới nhất từ raw series. Ngữ nghĩa liên quan compaction và phải xác minh bằng bộ dữ liệu nhỏ trên đúng version.

### 14.3. Dữ liệu đến trễ

Nếu một sensor gửi mẫu quá khứ sau khi bucket đã đóng, cần hiểu RedisTimeSeries xử lý sửa kết quả compaction như thế nào trong phiên bản đang dùng. Với số liệu quan trọng, có thể cần rebuild/recompute hoặc lưu raw data đủ lâu để đối soát.

## 15. Retention, duplicate timestamp và lifecycle

### 15.1. RETENTION khác Redis EXPIRE

~~~redis
TS.CREATE ts:lab:short
  RETENTION 86400000
  LABELS metric temp site lab zone north
~~~

**86400000 ms** tương đương một ngày. RETENTION xác định chính sách giữ **mẫu cũ** trong time series theo ngữ nghĩa server.

Ngược lại:

~~~bash
redis-cli EXPIRE ts:lab:short 3600
~~~

đặt TTL cho **toàn bộ key Redis**. Sau một giờ, cả time series có thể bị xóa, không chỉ những sample quá cũ.

### 15.2. Timestamp trùng

Mỗi timestamp thường tương ứng một mẫu trong một chuỗi. Nếu producer gửi lại cùng timestamp với value khác, RedisTimeSeries có thể xử lý theo **duplicate policy** cấu hình hoặc ON_DUPLICATE khi được hỗ trợ.

Trường hợp cần xem xét:

- Thử lại cùng event do timeout.
- Hai sensor/producer cùng ghi một series.
- Muốn giữ first/last hay gộp min/max/sum tại timestamp trùng.

Nếu phép sum được dùng khi dữ liệu thực chất là một sự kiện retry, giá trị sẽ **bị đếm hai lần**. Cần phân biệt duplicate do nghiệp vụ với các mẫu độc lập có cùng thời gian.

### 15.3. Ghi mẫu lịch sử

Dữ liệu có thể đến trễ sau khi kết nối mạng được khôi phục. Ứng dụng phải xử lý giới hạn retention và khả năng cập nhật compaction, không mặc định mọi mẫu quá khứ sẽ được chấp nhận và làm thay đổi mọi aggregate đã lưu.

## 16. Gauge, counter tích lũy và số sự kiện mỗi khoảng

Ba nhóm dữ liệu dễ bị gộp sai:

| Loại metric | Ví dụ | Aggregator thường có ý nghĩa |
| --- | --- | --- |
| **Gauge** | Nhiệt độ, RAM đang dùng | avg, min, max, last |
| **Cumulative counter** | Tổng HTTP request từ lúc start | Delta/rate có xét reset, không phải sum raw counter |
| **Delta per interval** | Số request phát sinh riêng trong mỗi phút | sum các khoảng không chồng nhau |

### 16.1. Vì sao tổng cumulative counter sai?

~~~text
T0: 1000 requests kể từ khi app start
T1: 1050 requests kể từ khi app start
T2: 1090 requests kể từ khi app start
~~~

SUM của các số đó là **3140**, không phải số request phát sinh trong thời kỳ. Số tăng từ T0 tới T2 là **90** nếu counter không reset và điều kiện đo phù hợp.

Nếu container restart ở T1, counter có thể về 0; cần quy tắc nhận diện reset và tính rate/delta.

### 16.2. SUM delta phù hợp khi mỗi delta không chồng nhau

Nếu T1 ghi 5 request của phút thứ nhất và T2 ghi 7 request của phút thứ hai, SUM hai delta cho **12 request trong 2 phút**, miễn là hai khoảng không trùng nhau và không có mẫu bị thiếu.

**Unit của value phải là một phần của hợp đồng dữ liệu**, không chỉ được suy ra từ tên metric.

## 17. Hiệu năng, memory và cardinality

TS.MRANGE giúp đọc nhiều chuỗi trong một lệnh, nhưng vẫn phải xử lý dữ liệu tương ứng với tập series và các khoảng đã chọn.

Yếu tố ảnh hưởng chi phí:

1. Số series match FILTER.
2. Số sample trong from/to.
3. Bucket duration và aggregator.
4. Số nhóm và số series tham gia GROUPBY.
5. Với WITHLABELS, lượng metadata trả thêm.
6. COUNT và kích thước response.
7. Dùng raw hay compaction series.
8. Sự phân tán key trên Redis Cluster.
9. Dữ liệu thiếu, loại sample và việc sinh bucket rỗng.

### 17.1. Không tải toàn bộ lịch sử mỗi khi refresh

~~~redis
TS.MRANGE - + FILTER metric=temp
~~~

là truy vấn quá rộng nếu có hàng chục nghìn chuỗi và nhiều tháng telemetry.

Tốt hơn:

- Chọn khung thời gian đang hiển thị.
- Dùng AGGREGATION 1 phút, 5 phút hoặc 1 giờ theo độ phân giải biểu đồ.
- Chọn metric/site/tenant chặt chẽ.
- Dùng compaction cho lịch sử dài.
- Giới hạn COUNT hoặc khoảng time window ở tầng API.
- Theo dõi số chuỗi match và p95/p99 latency.

### 17.2. Chi phí metadata labels

Nhiều series ngắn có thể tiêu thụ RAM đáng kể cho key/index labels. Đo cả **series cardinality**, số mẫu, thời gian lưu, compression, label index và overhead của Redis.

Không chỉ tính RAM bằng số sample × 16 byte, vì cần tính encoding, chunk, key và dữ liệu quản trị.

## 18. Redis Cluster, replication và độ tin cậy

Một series key thuộc một hash slot. Label-based TS.MRANGE có thể cần tìm nhiều series trên những slot khác nhau.

**Khả năng multi-range phân tán và GROUPBY xuyên shard phụ thuộc RedisTimeSeries version và bản phân phối/topology**. Không khẳng định một TS.MRANGE gửi tới node bất kỳ sẽ luôn tổng hợp đầy đủ mọi key trên mọi shard nếu chưa kiểm chứng.

Ví dụ hash tag:

~~~text
ts:{site-lab}:temp:A
ts:{site-lab}:temp:B
ts:{site-lab}:temp:C
~~~

Các key cùng hash tag sẽ nằm trong cùng slot, nhưng nếu site có hàng triệu series, điều này có thể gây **hot slot**. Quyết định sharding cần cân bằng nhu cầu query nhóm và phân phối tải.

### 18.1. Snapshot và replica lag

Nếu các thiết bị ghi vào nhiều shard, dữ liệu của một lần truy vấn có thể không tương ứng một snapshot toàn cụm tại cùng thời điểm. Redis replication thường bất đồng bộ; sau failover, những mẫu mới nhất chưa lưu bền hoặc replicate đủ có thể không còn như client vừa thấy.

Với dashboard gần thời gian thực, độ trễ nhỏ có thể chấp nhận; với dữ liệu tính phí, audit hoặc SLA pháp lý, cần nguồn sự thật và quy trình chốt/đối soát.

### 18.2. Persistence và dữ liệu tổng hợp

AOF/RDB, retention raw, compaction rules và backup đều ảnh hưởng khả năng phục hồi. Không coi một phản hồi TS.ADD thành công là cam kết mọi replica và mọi aggregate đã bền vững.

## 19. Java/Spring Data Redis: gửi TS.MRANGE

Ứng dụng Java có thể dùng RedisTimeSeries client chuyên dụng, hoặc gửi raw command qua RedisConnection nếu driver hỗ trợ.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class TimeSeriesQueryService {
    private final StringRedisTemplate redis;

    public TimeSeriesQueryService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object avgByZone(long fromMs, long toMs) {
        if (fromMs < 0 || toMs < fromMs) {
            throw new IllegalArgumentException("Invalid range");
        }

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "TS.MRANGE",
                b(Long.toString(fromMs)),
                b(Long.toString(toMs)),
                b("WITHLABELS"),
                b("ALIGN"), b("0"),
                b("AGGREGATION"), b("avg"), b("120000"),
                b("FILTER"), b("metric=temp"), b("site=lab"),
                b("GROUPBY"), b("zone"), b("REDUCE"), b("avg")
            )
        );
    }
}
~~~

**Object** là kết quả low-level, có thể chứa mảng/bytes lồng nhau tùy RESP và client version. Code production cần parse typed response, không trả Object trực tiếp cho frontend.

DTO gợi ý:

~~~java
import java.util.List;

public record Bucket(long timestampMs, double value) {}

public record GroupSeries(
    String zone,
    List<Bucket> buckets
) {}
~~~

Những kiểu record là **mô hình ứng dụng**, không phải kiểu trả về RedisTimeSeries cố định.

### 19.1. Weighted average trong Java

~~~java
public final class MetricMath {
    private MetricMath() {}

    public static double mean(double sum, double count) {
        if (!Double.isFinite(sum) ||
                !Double.isFinite(count) || count <= 0.0) {
            throw new IllegalArgumentException("Invalid sum/count");
        }
        return sum / count;
    }
}
~~~

Với hai lần TS.MRANGE lấy **AGGREGATION sum REDUCE sum** và **AGGREGATION count REDUCE sum**, ghép kết quả theo **group và bucketTimestamp**, không ghép theo chỉ số vì có thể có bucket thiếu.

### 19.2. Validate input

- **Instant.toEpochMilli()** dùng milliseconds; không gửi Unix seconds.
- Bucket 2 phút là **120000**, không phải 120.
- Kiểm tra from <= to và giới hạn độ dài khoảng truy vấn.
- Allowlist labels từ người dùng và ép tenant filter.
- Giới hạn số series/mẫu trả về.
- Không retry vô hạn nếu một truy vấn nhiều năm làm Redis quá tải.
- Kiểm tra kiểu numeric và giá trị non-finite.

## 20. Chẩn đoán những kết quả không như kỳ vọng

~~~bash
redis-cli TS.INFO ts:lab:temp:A
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS FILTER metric=temp site=lab

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg

redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
~~~

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Unknown command TS.MRANGE | Thiếu Time Series hoặc ACL | Kiểm tra command/version |
| Không thấy một series | FILTER label sai hoặc key đã mất | TS.INFO, kiểm tra labels và retention |
| Chỉ thấy north, không thấy south | FILTER loại south | Xem lại điều kiện và GROUPBY |
| AVG zone khác phép tính tay | AVG của AVG, số mẫu không đều | Tính weighted average bằng sum/count |
| Bucket lệch nhau | ALIGN hoặc bucket duration khác | Chuẩn hóa căn chỉnh |
| Timestamp tổng hợp không mong muốn | BUCKETTIMESTAMP start/mid/end | Kiểm tra quy ước kết quả |
| Bucket thiếu | Sensor offline hoặc dữ liệu thưa | Phân biệt missing và 0, xem EMPTY |
| COUNT làm mất điểm cuối | Giới hạn số kết quả | Thiết kế khoảng và giới hạn phù hợp |
| LATEST khác raw | Bucket compaction chưa chốt | Kiểm tra rule và phiên bản |
| Tổng cumulative counter quá lớn | SUM các giá trị tích lũy | Tính delta/rate có xét reset |
| Latency cao | Match nhiều series/mẫu | FILTER chặt, bucket lớn, compaction |
| Kết quả Cluster thiếu shard | Topology Time Series không hỗ trợ như giả định | Kiểm tra routing/khả năng cluster-wide |
| Sau failover thiếu mẫu | Replication/persistence chưa đủ | Đối soát nguồn dữ liệu |

**Nguyên tắc kiểm chứng:** tính tay trên 2–3 bucket, so với TS.RANGE raw, rồi đối chiếu TS.MRANGE AGGREGATION và GROUPBY. Một biểu đồ trông mượt không chứng minh phép tính đúng.

## 21. Thực hành tổng hợp

Chỉ chạy trên Redis local hoặc staging, namespace **ts:lab:**.

### Bài 1 — Tạo ba chuỗi và kiểm tra raw

Chạy các lệnh ở mục 2, sau đó:

~~~bash
redis-cli TS.INFO ts:lab:temp:A
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000
redis-cli TS.RANGE ts:lab:temp:B 1710000000000 1710000180000
redis-cli TS.RANGE ts:lab:temp:C 1710000000000 1710000180000
~~~

Xác minh mỗi chuỗi có bốn sample.

### Bài 2 — Dùng label filter

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER metric=temp site=lab zone=north
~~~

Tại sao chỉ có A và B?

### Bài 3 — AVG 2 phút theo từng cảm biến

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

Dự đoán:

~~~text
A = 21, 25
B = 19, 23
C = 31, 35
~~~

### Bài 4 — AVG theo zone

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg
~~~

Kiểm tra north **20, 24**, south **31, 35**.

### Bài 5 — Min/Max của bucket averages

Thay REDUCE avg bằng REDUCE min rồi max. Với north, giải thích vì sao:

~~~text
Bucket 0: min=19, max=21
Bucket 1: min=23, max=25
~~~

Đây không phải min/max toàn bộ raw samples trong zone.

### Bài 6 — FILTER_BY_VALUE

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_VALUE 22 30 \
  FILTER metric=temp site=lab
~~~

Dự đoán các sample đạt điều kiện; sau đó thêm AGGREGATION avg và giải thích tại sao kết quả không còn là avg toàn kỳ.

### Bài 7 — Mô phỏng sample thiếu

Tạo cảm biến D zone=north chỉ ghi mẫu ở phút 0 và phút 3. So sánh query AVG theo bucket 1 phút và 2 phút, thử EMPTY nếu hỗ trợ, giải thích khác biệt giữa **missing**, **zero** và **bucket average**.

### Bài 8 — Average of averages

Tạo một chuỗi chỉ có sample 20 và một chuỗi có ba sample 30 cùng bucket. Tính REDUCE avg sau AGGREGATION avg (**25**) và weighted average mọi sample (**27,5**). Nêu trường hợp nên dùng mỗi chỉ số.

### Bài 9 — Compaction và LATEST

Tạo raw/avg1m, TS.CREATERULE với avg 60000, ghi mẫu cho nhiều bucket và so sánh TS.RANGE nguồn/đích. Thử LATEST để quan sát bucket chưa hoàn tất theo khả năng RedisTimeSeries hiện tại.

### Bài 10 — Thiết kế dashboard 100.000 sensor

Giả sử có 100.000 cảm biến, mỗi cảm biến gửi một mẫu mỗi 10 giây, raw retention 7 ngày và aggregate cần giữ 1 năm. Đề xuất nhãn metric/site/zone/device/tenant, index labels, compaction, cách chọn GROUPBY và reducer, xử lý missing, weighted average, sharding và kế hoạch backup.

### Câu hỏi tự đánh giá

1. TS.MRANGE khác TS.RANGE ở cách chọn series như thế nào?
2. Label FILTER áp dụng cho từng sample hay toàn time series?
3. Vì sao cần thống nhất metric, unit và zone trong labels?
4. AGGREGATION avg 120000 thực hiện phép tính nào?
5. Bucket thời gian thuộc khoảng nửa mở như thế nào?
6. GROUPBY zone REDUCE avg tổng hợp giữa các series tại thời điểm nào?
7. Vì sao north bucket đầu có AVG bằng 20?
8. AVG của AVG khác average mọi sample khi sample count không đều ra sao?
9. Cách tính weighted average bằng SUM/COUNT như thế nào?
10. Vì sao sum của cumulative counters thường sai?
11. ALIGN thay đổi nguồn hay cách chia bucket?
12. BUCKETTIMESTAMP mid/end có sửa sample gốc không?
13. FILTER_BY_VALUE khác FILTER label ở chỗ nào?
14. COUNT nên được giới hạn ra sao khi xây API?
15. Vì sao missing bucket không được tự chuyển thành 0?
16. LATEST có liên quan gì đến compaction rules?
17. RETENTION và EXPIRE khác nhau như thế nào?
18. Trùng timestamp cần duplicate policy/idempotency ra sao?
19. TS.MRANGE có tự động tổng hợp toàn bộ Redis Cluster trên mọi topology không?
20. Java raw command cần parse kiểu RESP và đơn vị thời gian như thế nào?
21. Replication/failover ảnh hưởng khả năng khôi phục các mẫu mới ra sao?
22. Vì sao phép tính trên dataset nhỏ cần được kiểm tra bằng tay trước khi dùng ở production?

**Điểm cần nhớ:** **TS.MRANGE** dùng **FILTER labels** để lấy nhiều chuỗi, **AGGREGATION** gộp mẫu theo bucket trong từng chuỗi, còn **GROUPBY ... REDUCE** gộp kết quả giữa những chuỗi có cùng giá trị nhãn. Kết quả chỉ có ý nghĩa khi hệ thống xác định đúng đơn vị, căn chỉnh bucket, cách xử lý missing và chính sách trung bình theo thiết bị hay theo mẫu. Với dữ liệu lớn và Java production, cần thêm retention, compaction, giới hạn truy vấn, kiểm soát tenant, quan sát Redis Cluster và khả năng phục hồi sau sự cố.
