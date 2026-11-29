# Tìm đối tượng lân cận và kết hợp thuộc tính nghiệp vụ trong Redis

## 1. Bài toán: “gần nhất” chưa chắc là “phù hợp nhất”

Redis cung cấp nhóm lệnh dữ liệu địa lý (*geospatial*) để tìm các đối tượng theo tọa độ, bán kính hoặc vùng hình chữ nhật. Đây là một công cụ hữu ích cho ứng dụng Java như tìm cửa hàng, điểm nhận hàng, tài xế, trạm sạc hoặc cơ sở dịch vụ.

Tuy nhiên, đối tượng **gần nhất về địa lý** chưa chắc đáp ứng **điều kiện nghiệp vụ**: cửa hàng đã đóng, tài xế đang bận, trạm sạc hết chỗ, hàng tồn kho bằng 0 hoặc một địa điểm không cho phép phục vụ người dùng này.

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS` về Redis String, Hash, Set, Sorted Set, Streams, TTL, lưu bền, replication, clustering, Java client và hiệu năng, bài này tập trung vào việc **kết hợp chỉ mục GEO với metadata nghiệp vụ** để tìm đúng đối tượng cần phục vụ.

**Ví dụ xuyên suốt:** Một API cần trả tối đa 5 điểm nhận hàng trong bán kính 3 km quanh vị trí khách hàng, với các điều kiện `active=1`, `service=pickup` và `free_slots>0`, sắp theo khoảng cách tăng dần.

```text
Tọa độ người dùng
       |
       v
GEOSEARCH: IDs + khoảng cách (tập ứng viên)
       |
       v
Đọc Hash / Set / database nghiệp vụ
       |
       v
Lọc đang mở, đúng dịch vụ, còn chỗ, có quyền phục vụ
       |
       v
Kết quả phù hợp, giới hạn N, khoảng cách + metadata
```

### Sau bài này bạn cần biết

1. Lưu tọa độ bằng `GEOADD`, đọc bằng `GEOPOS`, tìm lân cận bằng `GEOSEARCH`.
2. Dùng đúng thứ tự **longitude rồi latitude**, đơn vị khoảng cách và phạm vi tọa độ hợp lệ.
3. Phân biệt `FROMLONLAT`, `FROMMEMBER`, `BYRADIUS` và `BYBOX`.
4. Hiểu `COUNT`, `ANY`, `ASC`, `WITHDIST`, `WITHCOORD` và `GEOSEARCHSTORE`.
5. Tránh thiếu kết quả sau hậu lọc (*under-fill*), và biết khi nào nên phân nhóm GEO index.
6. Xử lý nhất quán giữa vị trí và metadata, cập nhật liên tục, quyền truy cập và Redis Cluster.
7. Thiết kế adapter Java/Lettuce, batching, kiểm soát độ trễ và kết quả sai lệch theo thời gian.

## 2. Mô hình dữ liệu GEO và tọa độ

Redis GEO được lưu dựa trên **Sorted Set (ZSet)**: mỗi member có tọa độ được mã hóa thành geohash trong score của ZSet.

```text
Key: geo:pickup:city-a       TYPE = zset
  pickup-001 -> (longitude, latitude)
  pickup-002 -> (longitude, latitude)
  pickup-003 -> (longitude, latitude)

Key: pickup:001:meta         TYPE = hash
  active: "1"
  service: "pickup"
  free_slots: "2"
```

| Thành phần | Ý nghĩa |
|---|---|
| GEO key | Một chỉ mục địa lý chứa nhiều member, thuộc **một** Redis hash slot |
| GEO member | ID đối tượng duy nhất trong một chỉ mục, ví dụ `pickup-001` |
| GEO score | Giá trị mã hóa vị trí, **không phải** km hay điểm chất lượng |
| Metadata key | Hash chứa trạng thái, sức chứa, quyền hoặc loại dịch vụ |
| Kết quả tìm | Member ID và tùy chọn distance/coordinates, sau đó cần hậu lọc |

Không dùng `ZINCRBY` trên GEO index để tăng điểm uy tín vì nó thay đổi score geohash và làm sai tọa độ. Nếu cần điểm xếp hạng nghiệp vụ, lưu ở Hash hoặc một ZSet khác.

### 2.1. Longitude trước, latitude sau

```text
GEOADD key longitude latitude member
```

- **Longitude / kinh độ**: từ -180 đến 180 độ.
- **Latitude / vĩ độ**: xấp xỉ từ -85.05112878 đến 85.05112878 độ với cách mã hóa GEO Redis.
- Dữ liệu dùng hệ tọa độ kinh-vĩ độ WGS-84; không truyền trục X/Y của bản đồ pixel mà không chuyển đổi.

Redis giới hạn miền vĩ độ nhỏ hơn ±90°, nên không thể thêm một số tọa độ gần hai cực. Việc hoán đổi kinh độ và vĩ độ có thể tạo kết quả sai hoặc lỗi, ngay cả khi cả hai số vô tình nằm trong miền hợp lệ.

### 2.2. Độ chính xác và khoảng cách

Tọa độ được mã hóa và lượng tử hóa; số thập phân đọc lại bằng `GEOPOS` có thể không giống tuyệt đối từng chữ số đã ghi. Redis ước tính **khoảng cách địa lý**, không phải thời gian lái xe, đường đi theo phố, giao thông hay phí vận chuyển.

Một đối tượng cách 500 m theo đường chim bay có thể cần đi xa hơn. Nếu ứng dụng cần ETA/routing, hãy dùng một hệ định tuyến sau khi Redis đã rút gọn danh sách ứng viên.

## 3. GEOADD, GEOPOS, GEODIST và ZREM

Tạo các **điểm giả lập** để học tập, không coi chúng là địa chỉ kinh doanh thực:

```bash
redis-cli DEL lab:geo:pickup:all
redis-cli GEOADD lab:geo:pickup:all 106.70098 10.77689 pickup-001
redis-cli GEOADD lab:geo:pickup:all 106.70450 10.77850 pickup-002
redis-cli GEOADD lab:geo:pickup:all 106.71120 10.78000 pickup-003
redis-cli GEOADD lab:geo:pickup:all 106.73000 10.79000 pickup-004

redis-cli TYPE lab:geo:pickup:all
redis-cli ZCARD lab:geo:pickup:all
redis-cli GEOPOS lab:geo:pickup:all pickup-001 pickup-003 unknown
redis-cli GEODIST lab:geo:pickup:all pickup-001 pickup-002 km
```

Kết quả logic:

- `TYPE` trả `zset`; `ZCARD` trả `4`.
- `GEOPOS` trả cặp **longitude/latitude** cho member có mặt, null cho `unknown`.
- `GEODIST` trả khoảng cách giữa hai member theo `km`, null nếu không có một trong hai member.

Khi `GEOADD` lại cùng member với tọa độ mới, Redis **cập nhật vị trí** chứ không tạo một member thứ hai:

```redis
GEOADD lab:geo:pickup:all 106.70500 10.77880 pickup-002
GEOPOS lab:geo:pickup:all pickup-002
ZCARD lab:geo:pickup:all
```

`ZCARD` vẫn bằng 4. Giá trị trả về mặc định của `GEOADD` là **số member mới được thêm**, không phải số member đã di chuyển. Tùy chọn `CH` có thể thay đổi ý nghĩa số đếm đối với việc cập nhật; `NX`/`XX` kiểm soát thêm mới/cập nhật khi lệnh và phiên bản hỗ trợ.

Xóa một đối tượng khỏi chỉ mục bằng:

```redis
ZREM lab:geo:pickup:all pickup-004
```

Nếu metadata `pickup-004` còn nhưng GEO member đã bị xóa, đối tượng sẽ **không xuất hiện trong tìm kiếm**. Sau ví dụ này, có thể thêm lại bằng `GEOADD` như ở phần đầu.

## 4. GEOSEARCH: tìm theo bán kính hoặc hình chữ nhật

Từ Redis 6.2, lệnh `GEOSEARCH` có dạng:

```text
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius m|km|ft|mi | BYBOX width height m|km|ft|mi
  [ASC|DESC] [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Phải chọn **một cách xác định tâm** và **một cách xác định vùng**. Mỗi tùy chọn giải quyết một nhu cầu:

| Tùy chọn | Mục đích |
|---|---|
| `FROMLONLAT lon lat` | Tâm là tọa độ khách hàng hoặc điểm được truyền vào |
| `FROMMEMBER id` | Tâm là tọa độ đã lưu của một member |
| `BYRADIUS 3 km` | Tìm trong vùng hình tròn bán kính 3 km |
| `BYBOX 2 3 km` | Tìm trong vùng hình chữ nhật rộng 2 km, cao 3 km |
| `ASC` | Sắp theo khoảng cách tăng dần |
| `DESC` | Sắp theo khoảng cách giảm dần |
| `COUNT n` | Giới hạn số kết quả địa lý trả về |
| `ANY` | Có thể ngừng sớm khi đã có đủ ứng viên; không đảm bảo tập gần nhất toàn vùng |
| `WITHDIST` | Kèm khoảng cách từ tâm |
| `WITHCOORD` | Kèm tọa độ longitude/latitude |
| `WITHHASH` | Kèm geohash nội bộ, hữu ích khi debug |

### 4.1. Bán kính 2 km quanh người dùng

```bash
redis-cli GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.70100 10.77700 BYRADIUS 2 km ASC COUNT 20 WITHDIST WITHCOORD
```

Redis trả các member trong vùng, từ gần đến xa, kèm khoảng cách theo **km**. Không nên ghi cứng một bộ số khoảng cách “chính xác” vào test nếu không xác minh trên server, vì geohash có sai số lượng tử hóa.

### 4.2. Tìm quanh một member

```redis
GEOSEARCH lab:geo:pickup:all FROMMEMBER pickup-001 BYRADIUS 1 km ASC WITHDIST
```

Tâm là vị trí hiện có của `pickup-001`. Member tâm có thể xuất hiện trong kết quả ở khoảng cách 0. Nếu chỉ muốn tìm **những đối tượng khác**, phải bỏ member tâm trong hậu lọc, đồng thời lưu ý `COUNT` có thể bị “chiếm” một vị trí bởi chính tâm.

Nếu member được chỉ định làm tâm không tồn tại, Redis không thể xác định tâm và trả lỗi phù hợp; đây khác với một truy vấn hợp lệ nhưng không có đối tượng nào trong vùng.

### 4.3. Tìm bằng hình chữ nhật

```redis
GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYBOX 2 3 km ASC WITHDIST
```

Đây là hình chữ nhật rộng 2 km, cao 3 km, **không** phải hình tròn bán kính 2/3 km. Hình chữ nhật có thể hữu ích khi bản đồ hiển thị một viewport, nhưng không tự hiểu polygon địa giới, tuyến đường hay ranh giới vùng phục vụ phức tạp.

### 4.4. Đơn vị khoảng cách

Redis nhận `m` (mét), `km` (kilômét), `ft` (feet) và `mi` (dặm). Với `WITHDIST`, khoảng cách trả về theo **đơn vị của lệnh truy vấn**. Ứng dụng Java nên thống nhất đơn vị ở domain, ví dụ luôn lưu/trả khoảng cách mét, và chỉ chuyển đổi ở ranh giới giao tiếp Redis.

## 5. COUNT, ANY và nguy cơ trả thiếu kết quả hợp lệ

Giả sử API muốn trả **5 địa điểm gần nhất còn chỗ**. Lệnh:

```redis
GEOSEARCH lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 5 km ASC COUNT 5 WITHDIST
```

chỉ biết **5 địa điểm gần nhất về mặt địa lý**. Redis chưa kiểm tra `active`, `service` hoặc `free_slots`.

Xem dữ liệu giả định:

| Thứ tự theo GEO | Điểm | Khoảng cách giả định | Thuộc tính |
|---:|---|---|---|
| 1 | P1 | 100 m | Đã đóng |
| 2 | P2 | 200 m | Hết chỗ |
| 3 | P3 | 300 m | Sai loại dịch vụ |
| 4 | P4 | 400 m | Hợp lệ |
| 5 | P5 | 500 m | Đã đóng |
| 6 | P6 | 600 m | Hợp lệ |
| 7 | P7 | 700 m | Hợp lệ |

*Đây là bảng minh họa, không phải khoảng cách đo từ lab.*

Nếu lấy `COUNT 5` rồi lọc, chỉ có **P4**. Nhưng P6, P7 cũng đủ điều kiện và nằm trong bán kính. Đây là **under-fill**: kết quả ít hơn yêu cầu dù còn đối tượng phù hợp.

### 5.1. Lấy dư ứng viên và nạp thêm

Một chiến lược thực tế:

1. `K = 5` là số kết quả người dùng muốn.
2. Lấy `C = 20` ứng viên địa lý đầu tiên bằng `ASC COUNT 20 WITHDIST`, **không có `ANY`**.
3. Đọc metadata theo batch và lọc.
4. Nếu đủ K, trả K kết quả theo thứ tự khoảng cách.
5. Nếu chưa đủ, tăng C (ví dụ 40, 80, tối đa 200), chạy lại và bỏ qua ID đã xét.
6. Khi hết ứng viên hoặc đạt ngân sách/timeout, trả ít hơn K với chính sách partial result rõ ràng.

`GEOSEARCH` không cung cấp phân trang kiểu offset thuận tiện cho thứ tự gần nhất. Việc tăng COUNT rồi chạy lại có thể phải truy xuất lại nhiều dữ liệu; cần giới hạn tổng chi phí. Không nên lặp vô hạn chỉ để cố tìm đủ K.

**Giới hạn độ đúng:** nếu `ASC COUNT C` lấy top-C gần nhất theo tiêu chí Redis, sau hậu lọc thứ tự các đối tượng giữ lại vẫn là gần đến xa trong *tập đã xét*. Nhưng khi chưa đủ K, không thể kết luận ngoài top-C không còn điểm hợp lệ. Nếu index/metadata thay đổi giữa các lượt, toàn bộ kết quả cũng không phải snapshot nguyên tử.

### 5.2. Không dùng ANY khi hợp đồng yêu cầu “gần nhất”

`COUNT n ANY` cho phép Redis dừng khi tìm thấy đủ một số kết quả, giúp giảm chi phí ở vài workload nhưng **có thể không chọn n ứng viên gần nhất trong vùng**. Có `ASC` cũng không biến tập ứng viên được chọn sớm thành top-n toàn cục.

Nếu nghiệp vụ chỉ cần “tìm nhanh vài điểm trong bán kính” thì `ANY` có thể phù hợp; nếu cần “đúng các điểm gần nhất”, tránh dùng.

## 6. Kết hợp Hash và Set để lọc thuộc tính

Tách index và metadata:

```text
lab:geo:pickup:all        -> ZSet GEO, member ID + tọa độ
lab:geo:meta:pickup-001   -> Hash status, service, capacity ...
lab:geo:meta:pickup-002   -> Hash status, service, capacity ...
```

Tạo metadata mẫu:

```bash
redis-cli HSET lab:geo:meta:pickup-001 active 1 service pickup free_slots 2
redis-cli HSET lab:geo:meta:pickup-002 active 1 service pickup free_slots 0
redis-cli HSET lab:geo:meta:pickup-003 active 0 service pickup free_slots 3
redis-cli HSET lab:geo:meta:pickup-004 active 1 service delivery free_slots 5
```

Điều kiện:

```text
eligible =
    active == "1"
    AND service == "pickup"
    AND free_slots > 0
```

`GEOSEARCH` **không hỗ trợ trực tiếp** cú pháp như `WHERE active = 1 AND free_slots > 0` để tra các Hash ngoài chỉ mục. Ứng dụng đọc kết quả GEO, sau đó đọc metadata và lọc theo quy tắc.

### 6.1. Pipeline truy vấn hai giai đoạn

```mermaid
flowchart TD
    A["Nhận lon, lat, radius, limit"] --> B["Kiểm tra tọa độ và giới hạn"]
    B --> C["GEOSEARCH: member IDs + WITHDIST"]
    C --> D["Batch/pipeline HMGET metadata"]
    D --> E{"Đạt điều kiện nghiệp vụ?"}
    E -- Không --> F["Bỏ ứng viên"]
    E -- Có --> G["Giữ ID, distance, metadata"]
    F --> H{"Đủ limit hoặc hết budget?"}
    G --> H
    H -- Chưa --> I["Tăng số ứng viên cần lấy"]
    I --> D
    H -- Có --> J["Trả kết quả"]
```

Đọc một Hash:

```redis
HMGET lab:geo:meta:pickup-001 active service free_slots
```

`HMGET` đọc **nhiều field của một Hash key**, không phải nhiều key Hash cùng lúc. Với hàng trăm member, dùng pipeline nhiều `HMGET` để giảm round-trip; một pipeline **không** trở thành transaction hay snapshot tại một thời điểm.

### 6.2. Metadata thiếu và trạng thái không hợp lệ

Nếu GEO index có member nhưng metadata key không tồn tại, đó có thể là lỗi đồng bộ, eviction, TTL hoặc migration. Đừng tự coi `active` thiếu là “đang hoạt động”. Với điều kiện quyền/khả năng phục vụ, nên **fail closed cho candidate đó**, ghi metric và xử lý reconciliation.

Nếu `free_slots` chứa chuỗi không phải số, ứng dụng phải ghi nhận lỗi schema, không tự parse thành 0 rồi che giấu lỗi. Nếu business rule cho phép fallback, chính sách ấy phải được định nghĩa và kiểm thử.

### 6.3. Set làm chỉ mục phụ

Có thể duy trì:

```redis
SADD lab:geo:active pickup-001 pickup-002 pickup-004
SADD lab:geo:service:pickup pickup-001 pickup-002 pickup-003
```

Sau khi GEOSEARCH trả candidate, dùng `SISMEMBER` hoặc batch phù hợp để kiểm tra các Set. Tuy nhiên Redis GEOSEARCH không tự thực hiện `SINTER` với GEO index thành một câu lệnh lọc không gian có điều kiện. Các Set là **bước lọc/ứng viên bổ sung**, không thay thế hiểu biết về thứ tự khoảng cách.

## 7. Lọc trước bằng nhiều GEO index hay lọc sau?

| Thiết kế | Khi phù hợp | Đánh đổi |
|---|---|---|
| **Một GEO index chung + hậu lọc** | Điều kiện linh hoạt, dữ liệu ít, tỷ lệ đủ điều kiện cao | Có thể đọc nhiều ứng viên không phù hợp |
| **GEO index theo loại dịch vụ** | Category khá ổn định như pickup/delivery | Chuyển category phải cập nhật/xóa index cũ |
| **GEO index chỉ chứa active** | Tỷ lệ active thấp và cần lọc trước | Mỗi thay đổi active phải đồng bộ GEO |
| **GEO + Hash + Set phụ** | Nhiều cờ và metadata cần cập nhật | Không có truy vấn JOIN nguyên tử mặc định |
| **Hệ truy vấn nhiều thuộc tính chuyên dụng** | Điều kiện phức tạp, tỷ lệ pass thấp, yêu cầu search đa chiều | Tăng độ phức tạp vận hành và đồng bộ |

### 7.1. Phân nhóm tĩnh

Ví dụ:

```text
geo:city-a:pickup
geo:city-a:delivery
geo:city-a:charging
```

Khi cần pickup, truy vấn key `geo:city-a:pickup`. Điều này giảm hậu lọc service, nhưng một cửa hàng đổi loại hoặc hỗ trợ nhiều dịch vụ phải được cập nhật nhất quán ở các index.

### 7.2. Trạng thái động thường nên được hậu lọc

`free_slots` và `available` thay đổi liên tục. Nếu mỗi lần thay đổi số chỗ trống lại chuyển member giữa GEO index “còn chỗ” và “hết chỗ”, số thao tác ghi tăng và nguy cơ stale index cao. Thường nên để GEO giữ **vị trí/nhóm tương đối ổn định**, metadata giữ trạng thái động, rồi lọc lúc truy vấn.

Nếu chỉ 1% ứng viên còn đủ điều kiện, hậu lọc có thể rất tốn kém: phải xem hàng trăm hoặc hàng nghìn ứng viên mới tìm đủ vài kết quả. Khi đó cân nhắc index eligible riêng hoặc bộ máy truy vấn đa thuộc tính, dựa trên benchmark thay vì nguyên tắc cố định.

## 8. GEOSEARCHSTORE: lưu ứng viên trung gian

`GEOSEARCHSTORE` ghi kết quả truy vấn địa lý vào một Sorted Set đích:

```text
GEOSEARCHSTORE destination source
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius unit | BYBOX width height unit
  [ASC|DESC] [COUNT count [ANY]] [STOREDIST]
```

Ví dụ:

```redis
GEOSEARCHSTORE lab:geo:nearby:temp lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC COUNT 20
ZCARD lab:geo:nearby:temp
```

Ở dạng mặc định, key đích chứa các member đã chọn và score được mã hóa theo **vị trí GEO**. Bạn có thể dùng các lệnh địa lý phù hợp trên tập kết quả này. Nhưng `GEOSEARCHSTORE` **không** tự truy vấn `active` hay `free_slots` từ các Hash bên ngoài.

### 8.1. STOREDIST biến score thành khoảng cách

```redis
GEOSEARCHSTORE lab:geo:distance:temp lab:geo:pickup:all FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC COUNT 20 STOREDIST
ZRANGE lab:geo:distance:temp 0 -1 WITHSCORES
```

Khi có `STOREDIST`, score trong key đích trở thành **khoảng cách so với tâm**, theo đơn vị truy vấn (trong ví dụ là km), **không phải geohash tọa độ**. Key đích lúc này là ZSet sắp theo distance score, không nên dùng như GEO index có vị trí đúng.

| Kiểu lưu | Score đích | Ứng dụng phù hợp |
|---|---|---|
| Không có `STOREDIST` | Mã hóa tọa độ | Tập GEO con có thể tiếp tục tìm theo vị trí |
| Có `STOREDIST` | Khoảng cách từ tâm | Xếp hoặc chọn theo số đo khoảng cách |

**Chú ý vận hành:**

- Destination là một key được ghi mới/thay thế; không dùng tên chung cho nhiều request song song nếu chúng có thể ghi đè kết quả nhau.
- Key tạm chiếm RAM và **không có TTL tự động** theo ý định “tạm”; ứng dụng phải đặt expiry/dọn dẹp, cân nhắc crash giữa GEOSEARCHSTORE và EXPIRE.
- Trên Redis Cluster, source và destination của lệnh đa key phải thỏa ràng buộc **cùng hash slot**.
- Redis không tự đảm bảo một key kết quả tạm luôn phản ánh vị trí/metadata mới nhất sau khi nguồn được cập nhật.
- `COUNT` vẫn được áp dụng trước filter nghiệp vụ; `GEOSEARCHSTORE` không giải quyết under-fill.

Nếu chỉ cần trả top-N qua một request Java, thường **GEOSEARCH trực tiếp rồi hậu lọc** gọn hơn việc tạo Sorted Set tạm cho mỗi lượt tìm. GEOSEARCHSTORE phù hợp hơn nếu thực sự phải tái sử dụng tập ứng viên trung gian và có chính sách TTL rõ ràng.

## 9. Java/Lettuce: tách giao diện tìm GEO và lọc metadata

Các phiên bản Lettuce/Jedis cung cấp API địa lý và cách tạo các đối số lệnh khác nhau. Để tập trung vào logic nghiệp vụ, ví dụ dưới đây mô hình hóa một **GeoIndexPort** do ứng dụng hiện thực bằng GEOSEARCH (không phải class có sẵn trong Lettuce). Việc đọc Hash sử dụng `RedisCommands<String,String>` của Lettuce.

### 9.1. Hợp đồng dữ liệu

```java
record GeoCandidate(String id, double distanceKm) {}

record PickupResult(
        String id,
        double distanceKm,
        int freeSlots
) {}

interface GeoIndexPort {
    // Adapter gọi:
    // GEOSEARCH key FROMLONLAT lon lat BYRADIUS radiusKm km
    // ASC COUNT count WITHDIST
    // Không dùng ANY nếu cần nearest.
    java.util.List<GeoCandidate> findNearest(
            double longitude, double latitude,
            double radiusKm, int count);
}
```

Quy ước của adapter:

- ID phải đúng member trả về, không tự thay tên theo kết quả `GEOPOS`.
- Khoảng cách là số finite, đơn vị km; không dùng nó như ETA đường bộ.
- Danh sách trả theo thứ tự **khoảng cách tăng dần**, ổn định tie-break nếu cần.
- Redis timeout, lỗi ACL và lỗi schema phải ném exception, **không** chuyển thành danh sách rỗng.
- `count` phải bị giới hạn ở tầng truy cập dữ liệu để tránh response cực lớn.

### 9.2. Ví dụ service lọc và lấy dư

```java
import io.lettuce.core.api.sync.RedisCommands;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class NearbyPickupService {
    private final GeoIndexPort geo;
    private final RedisCommands<String, String> redis;

    public NearbyPickupService(GeoIndexPort geo,
                               RedisCommands<String, String> redis) {
        this.geo = geo;
        this.redis = redis;
    }

    public List<PickupResult> search(
            double lon, double lat, double radiusKm, int limit) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("invalid coordinates");
        }
        if (!Double.isFinite(radiusKm)
                || radiusKm <= 0 || radiusKm > 20) {
            throw new IllegalArgumentException("invalid radius");
        }
        if (limit < 1 || limit > 20) {
            throw new IllegalArgumentException("limit must be 1..20");
        }

        int candidateCount = Math.min(20, limit * 4);
        final int maxCandidates = 200;
        List<PickupResult> matches = new ArrayList<>();
        Set<String> examined = new HashSet<>();

        while (true) {
            List<GeoCandidate> candidates =
                    geo.findNearest(lon, lat, radiusKm, candidateCount);

            for (GeoCandidate candidate : candidates) {
                if (!examined.add(candidate.id())) {
                    continue;
                }
                String key = "lab:geo:meta:" + candidate.id();
                String active = redis.hget(key, "active");
                String service = redis.hget(key, "service");
                String freeSlotsText = redis.hget(key, "free_slots");

                if (!"1".equals(active) || !"pickup".equals(service)
                        || freeSlotsText == null) {
                    continue;
                }
                final int freeSlots;
                try {
                    freeSlots = Integer.parseInt(freeSlotsText);
                } catch (NumberFormatException ex) {
                    // Ghi metric/log data quality trong triển khai thật.
                    continue;
                }
                if (freeSlots > 0) {
                    matches.add(new PickupResult(
                            candidate.id(), candidate.distanceKm(), freeSlots));
                    if (matches.size() == limit) {
                        return matches;
                    }
                }
            }

            if (candidates.size() < candidateCount
                    || candidateCount >= maxCandidates) {
                return matches;
            }
            candidateCount = Math.min(candidateCount * 2, maxCandidates);
        }
    }
}
```

Ví dụ áp dụng một namespace lab và dùng cách đọc `HGET` dễ hiểu để minh họa. **Không coi đây là bản production hoàn chỉnh**:

- Mỗi candidate dùng ba lượt `HGET` tuần tự; production nên dùng `HMGET` cho một key và **pipeline/batch** nhiều key để giảm round-trip.
- Khi GEO/metadata thay đổi giữa các lượt, danh sách không là một snapshot nguyên tử.
- Cần deadline tổng, cancellation, metrics số lần tăng COUNT, số candidate đã xét và chính sách trả partial result.
- ID phải được chuẩn hóa và kiểm tra trước khi nối vào namespace. Không cho member ID không tin cậy truy cập ngoài vùng key được phép.
- Số chỗ trống chỉ là **giá trị quan sát**, không tự giữ chỗ. Khi người dùng đặt lịch phải kiểm tra và cập nhật năng lực phục vụ ở nguồn có thẩm quyền.

### 9.3. Tại sao mã có tập examined?

Vì khi tăng `COUNT` từ 20 lên 40, ứng dụng chạy lại cùng một truy vấn GEO và có thể nhận lại 20 ID đầu. Tập `examined` loại trùng; giả sử index không đổi và không dùng ANY, thứ tự kết quả theo khoảng cách tăng vẫn giữ khi nạp thêm.

Tuy nhiên, nếu metadata của một candidate vừa chuyển từ không hợp lệ sang hợp lệ trong quá trình nạp thêm, code trên **không kiểm tra lại ID đã xét**. Đây là sự đánh đổi của việc truy vấn dữ liệu động. Không tuyên bố kết quả là top-K tuyệt đối tại một thời điểm nếu không có snapshot nhất quán.

### 9.4. Đọc metadata theo batch

```redis
HMGET lab:geo:meta:pickup-001 active service free_slots
```

`HMGET` trả các giá trị theo thứ tự field trong **một Hash key**. Nếu cần đọc nhiều Hash key, dùng nhiều command qua pipeline/async hoặc thiết kế lưu metadata khác. Trên Cluster, client phải định tuyến mỗi command tới primary sở hữu slot của key. **Pipeline giảm chi phí mạng, không bảo đảm atomicity.**

## 10. Đồng bộ GEO index và thuộc tính nghiệp vụ

Một ứng dụng có thể cập nhật hai nơi:

```text
GEOADD geo:pickup:city-a lon lat pickup-001
HSET pickup:001:meta active 1 service pickup free_slots 2
```

Nếu hai lệnh này tách rời, lỗi xảy ra giữa chừng có thể tạo **GEO orphan** (index có member, metadata chưa có) hoặc **metadata orphan** (Hash có nhưng GEO chưa có). Khi client khác truy vấn giữa hai bước, họ có thể thấy một trạng thái chưa hoàn chỉnh.

### 10.1. Cùng Redis và cùng slot: script nguyên tử

Nếu hai key cùng hash slot trong Redis Cluster, có thể dùng Lua script/Redis Function để cập nhật cả GEO và metadata:

```text
geo:{city-a}:pickup
meta:{city-a}:pickup-001
```

Ví dụ script minh họa; hai key trong `KEYS` phải thuộc cùng slot nếu chạy Cluster:

```lua
-- KEYS[1] = GEO index
-- KEYS[2] = Hash metadata
-- ARGV[1] = member ID
-- ARGV[2] = lon
-- ARGV[3] = lat
-- ARGV[4] = active: "0" hoặc "1"
-- ARGV[5] = timestamp cập nhật
local id = ARGV[1]
local lon = tonumber(ARGV[2])
local lat = tonumber(ARGV[3])
if not id or id == '' or not lon or not lat
   or lon < -180 or lon > 180
   or lat < -85.05112878 or lat > 85.05112878 then
    return redis.error_reply('invalid geo input')
end
if ARGV[4] ~= '0' and ARGV[4] ~= '1' then
    return redis.error_reply('invalid active flag')
end

redis.call('GEOADD', KEYS[1], lon, lat, id)
redis.call('HSET', KEYS[2],
    'active', ARGV[4], 'updated_at', ARGV[5])
return 1
```

Script thực thi liên tiếp không bị lệnh của client khác chen giữa, nhưng Redis Lua **không tự rollback** các thay đổi trước một lỗi runtime. Production cần kiểm tra kiểu key, validation, version/timestamp và quyền sửa trước khi ghi; ví dụ trên **không đủ** để bảo vệ khỏi một bản tin vị trí cũ được gửi trễ sau vị trí mới.

Gom nhiều key vào cùng hash tag cũng dồn tải lên một slot. Vì vậy tính nguyên tử phải được cân bằng với nhu cầu sharding.

### 10.2. Metadata ở database nguồn

Nếu trạng thái, quyền phục vụ và tồn kho chính nằm trong database, Redis GEO thường là **chỉ mục có thể tái dựng**:

1. Database cập nhật tọa độ/trạng thái và ghi event vào outbox trong cùng transaction.
2. Consumer đọc sự kiện đã commit và cập nhật Redis GEO/Hash.
3. Dùng event ID/version để xử lý retry idempotent và ngăn sự kiện cũ ghi đè mới.
4. Job reconciliation so sánh nguồn chính với Redis, sửa missing/stale/orphan.
5. Ứng dụng tìm candidate nhanh ở Redis; khi chốt đơn hàng kiểm tra điều kiện quan trọng ở nguồn dữ liệu đáng tin cậy.

Redis không tự tạo transaction phân tán với database. Một cập nhật GEO thành công không chứng minh giao dịch đặt hàng hay trạng thái tồn kho cũng đã commit.

## 11. Vị trí di động và dữ liệu hết hạn

Ứng dụng tìm tài xế hoặc phương tiện cần quan tâm **độ mới** của vị trí. Tài xế có thể ngừng gửi tọa độ khi mất mạng, nhưng vẫn còn member trong GEO index.

### 11.1. TTL cấp GEO key không phải TTL từng member

```redis
EXPIRE geo:drivers:city-a 60
```

Lệnh này đặt hạn cho **toàn bộ ZSet GEO**, không phải cho từng tài xế. Khi hết hạn, toàn bộ index có thể biến mất, kể cả tài xế vừa gửi heartbeat.

Thay vào đó, lưu dấu `last_seen` ở nguồn riêng:

```text
geo:drivers:city-a       -> GEO/ZSet vị trí
driver:42:state          -> Hash available, vehicle, last_seen
drivers:lastseen:city-a  -> ZSet score timestamp ms, member driverId
```

Scheduler tìm những ID có timestamp quá cũ:

```redis
ZRANGEBYSCORE drivers:lastseen:city-a -inf 1730000000000
```

Đây là ví dụ ngưỡng thời gian cố định để minh họa cú pháp; hệ thống thật phải tính cutoff từ thời điểm hiện tại và timeout SLA.

**Quan trọng:** trước khi xóa driver khỏi GEO index bằng `ZREM`, phải kiểm tra lại last_seen/version. Nếu scheduler đọc danh sách quá hạn rồi driver vừa gửi heartbeat mới, xóa không kiểm tra sẽ loại nhầm người đang online. Dùng script điều kiện trên các key cùng slot hoặc một quy trình reconciliation có kiểm soát.

### 11.2. Không nhầm “đang ở gần” với “có thể được gán”

Hai khách có thể cùng thấy một tài xế gần nhất đang rảnh. `GEOSEARCH` chỉ đọc ứng viên, **không tự claim tài xế**. Quy trình an toàn hơn:

```text
GEOSEARCH -> candidates theo khoảng cách
  -> kiểm tra available, vehicle, last_seen
  -> thử claim ứng viên 1 bằng điều kiện nguyên tử
       -> thành công: giao tài xế
       -> thất bại: thử ứng viên tiếp
```

Lease/assignment phải kiểm soát retry, timeout và idempotency. “Rảnh lúc tìm kiếm” không phải “rảnh lúc xác nhận”.

## 12. Phân vùng GEO index và Redis Cluster

Một GEO index là **một Redis key**, thuộc một slot và một primary trong Redis Cluster. Tăng số node không tự chia các member của cùng index ra nhiều primary.

| Cách phân vùng | Ví dụ | Lợi ích | Rủi ro |
|---|---|---|---|
| Toàn quốc | `geo:stores:all` | Query đơn giản | Big key/hot key; một primary |
| Theo thành phố | `geo:stores:city-a` | Giảm tập search | Người dùng sát ranh giới có thể bỏ sót điểm |
| Theo tile/cell | `geo:drivers:tile-0123` | Phân tán tải chi tiết | Query nhiều cell, cập nhật khi di chuyển |
| Theo dịch vụ | `geo:pickup:city-a` | Giảm hậu lọc | Member đổi dịch vụ phải cập nhật index |
| Theo vùng + loại | `geo:pickup:city-a:delivery` | Ít ứng viên không liên quan | Nhiều index và đồng bộ phức tạp |

### 12.1. Vấn đề ranh giới

Một người dùng đứng sát ranh giới city-a/city-b có thể gần điểm trong city-b hơn bất kỳ điểm nào của city-a. Query chỉ một GEO key sẽ **bỏ sót** đối tượng dù nó nằm trong bán kính.

Nếu phân vùng theo tile/cell:

1. Xác định mọi cell **giao với vùng tìm kiếm**, không chỉ cell chứa tâm.
2. GEOSEARCH từng index liên quan bằng **cùng tâm và đơn vị**.
3. Gộp candidate, loại trùng ID, hậu lọc metadata và sort lại theo khoảng cách.
4. Xử lý trường hợp member đổi cell trong khi query (có thể tạm nằm ở cả hai hoặc chưa nằm ở đâu).

`COUNT K ANY` trên mỗi shard không đảm bảo kết quả là top-K toàn cục; các shard có thể dừng sớm. Khi filter nghiệp vụ mạnh, từng shard cũng có thể cần over-fetch.

### 12.2. Hash tag và hot shard

`geo:{city-a}:pickup` và `meta:{city-a}:pickup-001` cùng slot, thuận tiện script nhiều key. Nhưng nếu mọi dữ liệu của thành phố dùng `{city-a}`, toàn bộ dữ liệu ấy sẽ **tập trung vào một primary**.

Chỉ dùng chung hash tag ở phạm vi thực sự cần giao dịch cùng slot. Nếu không bắt buộc nguyên tử giữa GEO và metadata, có thể dùng key phân bố độc lập và chấp nhận đồng bộ sự kiện/reconciliation.

## 13. Xếp hạng đa tiêu chí và độ nhất quán của kết quả

Nếu API yêu cầu **các đối tượng gần nhất đủ điều kiện**, việc lọc `active`, `service`, `free_slots` là bước loại bỏ; kết quả còn lại giữ thứ tự khoảng cách tăng.

Nếu API yêu cầu **điểm phù hợp nhất** dựa trên khoảng cách, phí dịch vụ và chất lượng, cần một quy tắc xếp hạng minh bạch. Ví dụ:

\[
\operatorname{businessScore}(p)
=w_d\,\operatorname{normalizedDistance}(p)
+w_f\,\operatorname{normalizedFee}(p)
-w_q\,\operatorname{normalizedQuality}(p)
\]

Đây là **điểm tính ở tầng nghiệp vụ**, không phải score geohash trong GEO index. Không ghi score này vào cùng ZSet GEO.

### 13.1. Giới hạn của top-N candidate

Nếu lấy top-20 gần nhất rồi tính businessScore, một cửa hàng ở vị trí 21 (rất rẻ, rất uy tín) có thể được xếp tốt hơn tất cả top-20 nhưng chưa hề được xét. Vì vậy, nếu tuyên bố “top-K tốt nhất theo nhiều tiêu chí”, phải bảo đảm phạm vi candidate/budget đủ cho hợp đồng API hoặc mô tả rõ đây là **ranking trên shortlist địa lý**.

Khi có nhiều kết quả khoảng cách gần bằng nhau, dùng tie-break ổn định như member ID; tránh để thứ tự phụ thuộc vào cách một Map trong Java duyệt các phần tử.

### 13.2. Cache địa lý khác cache tính khả dụng

Cache danh sách điểm trong một tile có thể giảm GEOSEARCH, nhưng `free_slots` hay `active` đổi nhanh. Có thể cache shortlist không gian với TTL ngắn rồi **lọc lại metadata hiện tại**, hoặc dùng invalidation/versioned cache khi tọa độ đổi. Không coi cache từ vài giây trước là bảo đảm vẫn còn chỗ lúc đặt hàng.

## 14. Hiệu năng và phương pháp chẩn đoán

| Hiện tượng | Khả năng nguyên nhân | Hướng xử lý |
|---|---|---|
| Truy vấn GEO quá chậm | Bán kính quá rộng, GEO key lớn/hot, COUNT lớn | Giới hạn input, phân vùng, đo throughput |
| Kết quả ít sau lọc | COUNT cắt trước filter | Over-fetch, nạp thêm, index chuyên biệt |
| Java request chậm vì hàng trăm lượt HGET | Nhiều network round-trip | HMGET theo key, pipeline/batch, cache hợp lý |
| Trả cửa hàng đã đóng | Metadata/index stale, cache TTL dài | Hậu lọc, đồng bộ event, kiểm tra lại trước xác nhận |
| Không thấy điểm gần ranh giới | Chỉ query một vùng | Query các vùng giao bán kính, merge |
| Key tạm tăng RAM | GEOSEARCHSTORE không được dọn | TTL và cleanup, giới hạn request |
| Không thể dùng GEOSEARCH trên destination | Dùng `STOREDIST` nên score là khoảng cách | Dùng destination không có STOREDIST nếu muốn giữ vị trí |
| Sai số khác tuyến đường | GEO trả khoảng cách địa lý | Routing/ETA sau khi shortlist |
| Hot primary trong Cluster | Nhiều GEO key cùng slot hoặc một index quá lớn | Chỉnh hash tag, partition, giảm QPS |
| Đối tượng online bị cleanup xóa | Race với heartbeat | Kiểm tra timestamp/version nguyên tử |

### 14.1. Các lệnh kiểm tra

```bash
redis-cli TYPE lab:geo:pickup:all
redis-cli ZCARD lab:geo:pickup:all
redis-cli MEMORY USAGE lab:geo:pickup:all
redis-cli GEOPOS lab:geo:pickup:all pickup-001 pickup-002
redis-cli GEODIST lab:geo:pickup:all pickup-001 pickup-002 km
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

`SLOWLOG` đo thời gian thực thi command tại Redis, không bao gồm tất cả network latency hoặc hậu lọc Java. Một GEO key có nhiều lệnh rất nhanh vẫn có thể là **hot key** mà không xuất hiện trong slowlog. Theo dõi cả latency GEO, số metadata fetch, candidate_count, eligible_count, expansion_rounds, tỷ lệ orphan/stale và kết quả trả thiếu.

### 14.2. Cân nhắc tỷ lệ lọc

Nếu tỷ lệ pass filter khoảng 10%, để có 10 kết quả hợp lệ **trung bình có thể phải xem khoảng 100 ứng viên**. Đây chỉ là ước lượng: phân bố các điều kiện có thể phụ thuộc mạnh vào vị trí. Nếu chỉ 1% điểm đủ điều kiện, over-fetch rất tốn tài nguyên, nên đánh giá chỉ mục active/eligible hoặc công cụ tìm kiếm đa thuộc tính.

## 15. Quyền truy cập và an toàn vị trí

Dữ liệu vị trí của người dùng hoặc tài xế có thể nhạy cảm. Cần:

1. Chỉ thu thập và lưu tọa độ đủ chi tiết cho mục đích được phép.
2. Không log lon/lat chính xác hoặc member ID cá nhân nếu không cần; ẩn/giảm độ chính xác ở analytics.
3. Lọc quyền truy cập theo miền nghiệp vụ; GEO membership **không chứng minh** đối tượng được phép hiển thị.
4. Dùng ACL, TLS và secret management cho Redis; không đặt Redis trực tiếp ra Internet.
5. Giới hạn radius/COUNT/rate để tránh quét diện rộng hoặc truy vấn lạm dụng.
6. Quy định thời hạn lưu vị trí, heartbeat và dữ liệu last-seen.
7. Kiểm tra nguồn cập nhật vị trí, timestamp cũ và các bước di chuyển bất thường trước khi dùng dữ liệu.

`GEOADD` chấp nhận tọa độ hợp lệ **không đảm bảo** tọa độ đã được xác minh hay đúng với vị trí thật. Nếu một điểm tự khai vị trí, ứng dụng phải xác thực quyền sửa member và kiểm tra dữ liệu tùy rủi ro sản phẩm.

## 16. Bài tập thực hành

### Bài 1 — Tạo chỉ mục và tìm lân cận

```bash
redis-cli DEL lab:geo:practice
redis-cli GEOADD lab:geo:practice 106.70098 10.77689 p1 106.70450 10.77850 p2 106.71120 10.78000 p3
redis-cli TYPE lab:geo:practice
redis-cli ZCARD lab:geo:practice
redis-cli GEOSEARCH lab:geo:practice FROMLONLAT 106.70100 10.77700 BYRADIUS 3 km ASC WITHDIST WITHCOORD
```

**Đáp án định hướng:** `TYPE=zset`, `ZCARD=3`; GEOSEARCH trả các member trong vùng theo khoảng cách tăng dần, đơn vị km, kèm longitude/latitude. Hãy so sánh GEOPOS với tọa độ đã ghi để quan sát sai số lượng tử hóa.

### Bài 2 — COUNT và lọc điều kiện

Giả sử 10 điểm gần nhất có 7 điểm đóng cửa, 1 điểm hết chỗ và 2 điểm hợp lệ. API cần tối đa 5 điểm. Giải thích vì sao `GEOSEARCH ... ASC COUNT 5` có thể trả không đủ 5 sau lọc, và đề xuất chiến lược tăng COUNT có budget tối đa 200. Nếu dùng `ANY`, điều gì xảy ra với bảo đảm “gần nhất”?

**Đáp án định hướng:** COUNT áp dụng ở GEO trước filter. Lấy dư, lọc theo batch, nạp thêm có giới hạn; không dùng ANY nếu cần nearest.

### Bài 3 — Kết hợp GEO và Hash

```redis
HSET lab:geo:meta:p1 active 1 service pickup free_slots 0
HSET lab:geo:meta:p2 active 1 service pickup free_slots 3
HSET lab:geo:meta:p3 active 0 service pickup free_slots 5
```

Hãy tìm các candidate địa lý từ `lab:geo:practice` rồi đọc metadata; giữ đối tượng có `active=1`, `service=pickup` và `free_slots>0`. Trên dữ liệu này **p2** hợp lệ theo các field đã gán. Hãy giải thích vì sao p1 gần hơn vẫn bị loại.

### Bài 4 — STOREDIST và TTL kết quả tạm

```redis
GEOSEARCHSTORE lab:geo:practice:distance lab:geo:practice FROMLONLAT 106.701 10.777 BYRADIUS 3 km ASC STOREDIST
ZRANGE lab:geo:practice:distance 0 -1 WITHSCORES
```

Score ở destination là geohash hay khoảng cách? Nếu cần tiếp tục GEOSEARCH trên destination, phải thay đổi lựa chọn nào? Vì sao cần TTL/dọn key tạm và bảo đảm source/destination cùng slot khi dùng Cluster?

### Bài 5 — Vị trí tài xế và race condition

Tài xế D vừa xuất hiện ở GEO với trạng thái available. Hai khách đồng thời cùng tìm thấy D. Hãy thiết kế bước **claim nguyên tử**, cách trả về cho khách thua cuộc và cách xử lý D cập nhật vị trí trong lúc claim. Vì sao GEOSEARCH không đủ bảo đảm chỉ giao D cho một khách?

### Bài 6 — Phân vùng theo thành phố

Một người dùng đứng sát ranh giới city-a/city-b, bán kính truy vấn cắt cả hai vùng. Viết thuật toán GEOSEARCH từng vùng, merge candidate theo ID, so sánh khoảng cách cùng tâm/đơn vị, lọc metadata rồi sort lại. Nếu driver di chuyển qua ranh giới trong lúc query, cần xử lý những trạng thái tạm nào?

### Bài 7 — Đồng bộ chỉ mục và database

Worker đã `GEOADD` thành công nhưng lỗi trước khi cập nhật metadata. Thiết kế một cơ chế outbox/reconciliation sửa orphan, dùng version để ngăn sự kiện cũ ghi đè mới. Nếu muốn gộp GEOADD và HSET bằng script, những key nào phải cùng slot?

## 17. Câu hỏi tự kiểm tra

1. GEO index của Redis có kiểu dữ liệu gì? Score trong đó có phải khoảng cách không?
2. Trong GEOADD, longitude hay latitude đứng trước?
3. GEOSEARCH FROMLONLAT khác FROMMEMBER thế nào?
4. BYRADIUS khác BYBOX ở hình học của vùng tìm kiếm ra sao?
5. WITHDIST trả km hay m khi truy vấn dùng `BYRADIUS 2 km`?
6. `COUNT 5 ANY` có chắc là năm điểm gần nhất không?
7. Vì sao COUNT 10 có thể còn 2 điểm sau lọc `active` và `free_slots`?
8. Redis GEOSEARCH có tự đọc Hash `active=1` không?
9. HMGET nhận nhiều field của bao nhiêu Hash key?
10. GEOSEARCHSTORE STOREDIST làm score destination thay đổi thế nào?
11. Vì sao GEOSEARCHSTORE cần quản lý tên key tạm và TTL?
12. TTL của một GEO key có xóa riêng member offline hay không?
13. Có nên ghi timestamp vào score GEO index để biết tài xế online không?
14. Vì sao lọc metadata bằng nhiều lệnh không tạo snapshot nguyên tử?
15. Khi nào nên duy trì GEO index theo category hoặc trạng thái active?
16. Người dùng ở sát ranh giới partition có thể gặp lỗi gì?
17. Redis Cluster có tự chia một GEO index qua nhiều primary không?
18. Khoảng cách GEO có tương đương ETA đường bộ không?
19. Tại sao tìm thấy tài xế đang rảnh không có nghĩa đã claim được tài xế?
20. Khi nào GEO + Hash hậu lọc nên được thay bằng công cụ tìm kiếm đa thuộc tính?

## 18. Tổng kết

| Bước | Công cụ | Điểm cần nhớ |
|---|---|---|
| Lưu/cập nhật tọa độ | `GEOADD` | lon trước lat; member ID ổn định |
| Kiểm tra vị trí/khoảng cách | `GEOPOS`, `GEODIST` | Khoảng cách địa lý, không phải đường bộ |
| Tìm ứng viên | `GEOSEARCH` | Tâm/vùng, ASC, COUNT, WITHDIST |
| Yêu cầu nearest thật sự | `ASC COUNT` không dùng `ANY` | Hạn chế tìm kiếm sớm |
| Lọc nghiệp vụ | Hash/Set/database | active, service, capacity, ACL |
| Tránh under-fill | Over-fetch/nạp thêm | COUNT trước filter, giới hạn budget |
| Tối ưu truy cập metadata | HMGET/pipeline | Không tự tạo snapshot |
| Lưu tập kết quả | `GEOSEARCHSTORE` | STOREDIST đổi score; TTL/Cluster |
| Xử lý dữ liệu động | Timestamp, version, claim | Redis GEO chỉ tìm candidate |
| Mở rộng | Shard theo vùng/tile/loại | Hợp nhất vùng ranh giới, tránh hot shard |

**Nguyên tắc cốt lõi:** “gần về địa lý” là kết quả của chỉ mục GEO, còn “đủ điều kiện phục vụ” là quyết định dựa trên dữ liệu nghiệp vụ. Hãy giữ rõ ranh giới này, áp dụng hậu lọc hoặc chỉ mục phụ phù hợp, kiểm soát COUNT/ANY và xác nhận lại trạng thái trước khi tạo giao dịch thực.

### Tài liệu Redis chính thức

- [GEOADD](https://redis.io/docs/latest/commands/geoadd/) — thêm và cập nhật tọa độ.
- [GEOSEARCH](https://redis.io/docs/latest/commands/geosearch/) — tìm trong radius/box, ASC/DESC, COUNT/ANY.
- [GEOSEARCHSTORE](https://redis.io/docs/latest/commands/geosearchstore/) — lưu tập kết quả, STOREDIST.
- [GEOPOS](https://redis.io/docs/latest/commands/geopos/), [GEODIST](https://redis.io/docs/latest/commands/geodist/), [GEOHASH](https://redis.io/docs/latest/commands/geohash/) — vị trí, khoảng cách và mã geohash.
- [Redis Geospatial](https://redis.io/docs/latest/develop/data-types/geospatial/) — mô hình và truy vấn địa lý.
- [Redis Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/) — cấu trúc nền của GEO index.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — giới hạn và nguyên tắc transaction.
