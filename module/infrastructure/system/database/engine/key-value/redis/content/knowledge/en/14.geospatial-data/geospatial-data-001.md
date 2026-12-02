# GEOADD và mô hình tọa độ địa lý trong Redis

Redis hỗ trợ dữ liệu **geospatial** để lưu các điểm trên bề mặt Trái Đất và tìm những điểm ở gần một vị trí. Ứng dụng thường gặp gồm tìm cửa hàng gần khách hàng, vị trí điểm nhận hàng, trạm dịch vụ, hoặc danh sách địa điểm nằm trong một bán kính. Lệnh bắt đầu cho mô hình này là **`GEOADD`**: ghi **kinh độ**, **vĩ độ** và **định danh của một điểm** vào một key Redis.

Khác với một bản đồ đầy đủ hoặc cơ sở dữ liệu GIS chuyên dụng, Redis Geospatial tập trung vào **điểm tọa độ** và truy vấn khoảng cách/khu vực cơ bản. Redis mã hóa vị trí địa lý thành score trong **Sorted Set**; vì thế cần hiểu thứ tự kinh độ–vĩ độ, giới hạn tọa độ, độ chính xác và tác động khi cập nhật cùng một member.

Bài này thuộc chương **Dữ liệu địa lý** của mô-đun Redis, liên hệ với thiết kế khóa, String/Hash/Set/Sorted Set/Streams, TTL, cache, giao dịch, replication, clustering, Java client và quan sát hiệu năng. Mục tiêu là biết mô hình hóa dữ liệu vị trí **đúng ngữ nghĩa** trước khi viết các truy vấn gần nhất.

> Phạm vi: Những địa điểm và tọa độ trong các ví dụ là **dữ liệu giả định để thực hành**. Không sử dụng kết quả Redis Geospatial làm căn cứ duy nhất cho dẫn đường, ranh giới pháp lý, đo đạc địa chính, an toàn hoặc quyết định đòi hỏi độ chính xác vị trí cao.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích được cấu trúc của một điểm địa lý gồm **longitude**, **latitude** và **member**.
2. Sử dụng `GEOADD` để tạo, bổ sung hoặc cập nhật vị trí trong một key Redis Geospatial.
3. Phân biệt cách `GEOADD` trả số phần tử thêm mới với trường hợp **cập nhật** tọa độ member đã có.
4. Sử dụng các tùy chọn `NX`, `XX`, `CH` và kiểm tra dữ liệu bằng `GEOPOS`, `GEOHASH`, `GEODIST`.
5. Mô tả cơ chế lưu điểm địa lý trên Sorted Set, giới hạn vĩ độ và sai số do lượng tử hóa tọa độ.
6. Thực hiện truy vấn địa điểm trong bán kính bằng `GEOSEARCH` với khoảng cách và thứ tự gần–xa.
7. Thiết kế key, member, metadata và TTL phù hợp, đồng thời nhận biết giới hạn trong Redis Cluster và khi nhiều client cập nhật.
8. Xác định khi nào mô hình điểm của Redis là phù hợp, khi nào cần một hệ thống GIS có dữ liệu hình học hoặc phép đo chính xác hơn.

## 2. Một điểm địa lý gồm những dữ liệu nào?

Một điểm có thể được biểu diễn như sau:

```text
Point:
  longitude = 106.7001   # kinh độ, đơn vị độ
  latitude  = 10.7768    # vĩ độ, đơn vị độ
  member    = "point:a"  # định danh điểm trong Redis
```

Các thành phần có ý nghĩa:

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| **Longitude (kinh độ)** | Vị trí theo hướng Đông–Tây, đo bằng độ | Redis nhận kinh độ trong khoảng từ **−180° đến +180°** |
| **Latitude (vĩ độ)** | Vị trí theo hướng Bắc–Nam, đo bằng độ | Redis Geospatial giới hạn khoảng **−85,05112878° đến +85,05112878°** |
| **Member** | ID duy nhất của một địa điểm trong key | Nếu ghi lại cùng member thì mặc định cập nhật tọa độ |
| **Geo key** | Tập các điểm địa lý có cùng phạm vi nghiệp vụ | Một key Redis chứa nhiều member, được lưu bằng cấu trúc Sorted Set |

**Thứ tự rất quan trọng: `longitude latitude member`**, nghĩa là **kinh độ trước, vĩ độ sau**. Đây là điểm dễ nhầm vì nhiều tài liệu hoặc màn hình bản đồ thường trình bày “latitude, longitude”.

Ví dụ:

```text
Đúng: GEOADD geo:places 106.7001 10.7768 point:a
Sai:  GEOADD geo:places 10.7768 106.7001 point:a
```

Ở dòng sai, Redis diễn giải `106.7001` là **vĩ độ** nên trả lỗi tọa độ ngoài phạm vi, thay vì tự động đảo lại cho bạn. Một lỗi tinh vi hơn xảy ra khi cả hai con số vẫn nằm trong miền hợp lệ: Redis có thể nhận dữ liệu **nhưng điểm nằm ở một nơi hoàn toàn sai**.

### 2.1. Redis Geospatial dùng hệ tọa độ nào?

Redis Geospatial dùng cặp **kinh độ/vĩ độ địa lý theo WGS 84**, dưới dạng giá trị độ. Đối với một phần lớn hệ thống ứng dụng, đây là dạng tọa độ quen thuộc nhận từ GPS hoặc API bản đồ sau khi đã thống nhất hệ tọa độ.

Đừng đưa trực tiếp các giá trị **tọa độ phẳng theo mét** (ví dụ hệ tọa độ chiếu UTM hoặc Web Mercator) vào `GEOADD` rồi kỳ vọng Redis tự chuyển đổi. Khi dữ liệu đầu vào dùng CRS khác, ứng dụng phải chuyển đổi đúng sang longitude/latitude WGS 84 trước khi ghi.

Redis không yêu cầu bạn khai báo lại hệ quy chiếu cho từng key. Vì vậy, để tránh nhập nhằng, **hợp đồng API** cần ghi rõ tên và đơn vị trường:

```json
{
  "placeId": "point:a",
  "longitude": 106.7001,
  "latitude": 10.7768,
  "coordinateSystem": "WGS84"
}
```

Trường `coordinateSystem` là metadata ở tầng ứng dụng để minh họa, **không phải tham số của lệnh `GEOADD`**.

### 2.2. Vì sao vĩ độ chỉ khoảng ±85,0511°?

Redis sử dụng cách mã hóa Geohash nội bộ liên quan đến miền tọa độ thường gặp ở Web Mercator. Do đó miền vĩ độ được hỗ trợ **không bao phủ toàn bộ ±90°** của địa cầu.

Một điểm gần cực có vĩ độ, chẳng hạn `89°`, không thể được ghi bằng cơ chế Geo của Redis. Điều này không có nghĩa vĩ độ WGS 84 trên Trái Đất chỉ đạt 85°; đó là **giới hạn của công cụ lưu trữ/truy vấn này**.

## 3. Cú pháp và ý nghĩa của `GEOADD`

Cú pháp cơ bản:

```text
GEOADD key [NX | XX] [CH] longitude latitude member
       [longitude latitude member ...]
```

Trong đó:

- `key` là key Redis đại diện cho một tập điểm.
- Mỗi bộ ba gồm `longitude`, `latitude` và `member`.
- Có thể ghi **nhiều điểm trong cùng một lệnh**.
- `NX` chỉ thêm member **chưa tồn tại**; không cập nhật member đã có.
- `XX` chỉ cập nhật member **đã tồn tại**; không tạo member mới.
- `CH` thay cách đếm kết quả để tính cả các member **đã được cập nhật tọa độ**, ngoài member mới.

`NX` và `XX` là hai chế độ loại trừ nhau; không kết hợp cả hai trong một lệnh.

**Giá trị trả về mặc định của `GEOADD` là số member mới được thêm**, không phải tổng số bộ tọa độ hợp lệ gửi vào. Nếu một member đã có và bạn ghi tọa độ khác, thao tác cập nhật có thể thành công nhưng lệnh vẫn trả `0`.

### 3.1. Tạo dữ liệu cho môi trường thực hành

Ví dụ sau sử dụng Redis local cổng 6379. Chỉ tạo key có prefix `demo:geo:` trong instance dành riêng cho lab.

```bash
redis-cli GEOADD demo:geo:places 106.7001 10.7768 point:a
redis-cli GEOADD demo:geo:places 106.7050 10.7795 point:b
redis-cli GEOADD demo:geo:places 106.8500 10.9000 point:c
```

Nếu key chưa tồn tại, ba lệnh trên lần lượt trả `1`. Có thể thêm nhiều điểm trong một lệnh:

```bash
redis-cli GEOADD demo:geo:more \
  106.7001 10.7768 point:a \
  106.7050 10.7795 point:b \
  106.8500 10.9000 point:c
```

Dấu `\` ở cuối dòng là cú pháp tiếp nối dòng của shell kiểu Bash. Trên PowerShell hoặc môi trường khác, có thể viết lệnh trên **một dòng**. Với key `demo:geo:more` chưa tồn tại, lệnh một lần này trả `3`.

### 3.2. Cập nhật vị trí của cùng một member

```bash
redis-cli GEOADD demo:geo:places 106.7070 10.7800 point:b
redis-cli GEOPOS demo:geo:places point:b
```

Nếu `point:b` đã có, lệnh `GEOADD` đầu tiên **trả `0`** theo mặc định nhưng đã cập nhật vị trí của `point:b`. `GEOPOS` phản ánh tọa độ mới, có thể khác vài chữ số thập phân do độ chính xác lưu trữ.

Đừng coi số 0 là lỗi ghi. Nếu quy trình cần phân biệt “thêm mới” với “thay đổi vị trí”, hãy dùng cách đếm phù hợp và/hoặc kiểm tra state trước/sau theo yêu cầu nghiệp vụ.

### 3.3. `NX`: chỉ ghi điểm mới

```bash
redis-cli GEOADD demo:geo:places NX 106.7100 10.7820 point:b
redis-cli GEOADD demo:geo:places NX 106.7110 10.7830 point:d
```

`point:b` đã tồn tại nên không được cập nhật bởi `NX`; `point:d` chưa có nên được thêm. Với từng lệnh như trên, kết quả dự kiến lần lượt là `0` và `1`, giả sử trạng thái theo đúng thứ tự ví dụ.

Ứng dụng có thể dùng `NX` khi vị trí ban đầu không được ghi đè bằng một request tạo mới lặp lại. Tuy nhiên, nếu muốn **cập nhật vị trí đang di chuyển**, `NX` sẽ chặn việc cập nhật member đã có.

### 3.4. `XX`: chỉ cập nhật điểm hiện có

```bash
redis-cli GEOADD demo:geo:places XX 106.7200 10.7900 point:a
redis-cli GEOADD demo:geo:places XX 106.7200 10.7900 point:missing
```

Lệnh đầu cập nhật `point:a` nhưng có thể trả `0` theo kiểu đếm mặc định. Lệnh sau không thêm `point:missing` do member này chưa tồn tại.

`XX` hữu ích khi ứng dụng phân biệt rõ **đăng ký địa điểm** với **cập nhật tọa độ**, tránh tự động tạo mới ID bị gõ sai.

### 3.5. `CH`: đếm cả member bị thay đổi

```bash
redis-cli GEOADD demo:geo:places CH 106.7300 10.8000 point:a
redis-cli GEOADD demo:geo:places CH 106.7300 10.8000 point:a
```

Trong điều kiện `point:a` đang có tọa độ khác và không có client khác sửa xen giữa:

- Lệnh thứ nhất dự kiến trả `1` vì tọa độ **đã thay đổi**.
- Lệnh thứ hai dự kiến trả `0` vì tọa độ đã bằng giá trị đang lưu, sau quy trình lượng tử hóa của Redis.

Trong Redis, cách mã hóa tọa độ có độ chính xác hữu hạn. Hai tọa độ đầu vào khác nhau rất ít có thể lượng tử hóa về cùng vị trí lưu trữ, khiến `CH` không phản ánh “đầu vào khác chuỗi số” theo cách bạn kỳ vọng.

## 4. Redis thực sự lưu dữ liệu Geo bằng Sorted Set

Điểm Geo của Redis **không phải một kiểu key Redis độc lập** có tên `geo`. Bên dưới, Redis lưu thông tin vị trí trong một **Sorted Set**:

- **Member** của ZSET là ID địa điểm.
- **Score** là một số được tạo từ mã hóa Geohash nội bộ **52 bit** của kinh độ/vĩ độ.
- Các lệnh Geo biết cách giải mã score để tìm tọa độ và tính toán vùng lân cận.

Thử:

```bash
redis-cli TYPE demo:geo:places
redis-cli ZCARD demo:geo:places
redis-cli ZSCORE demo:geo:places point:a
```

Kết quả:

- `TYPE` trả `zset`.
- `ZCARD` cho biết số **member địa lý** đang có.
- `ZSCORE` trả **score mã hóa tọa độ**, **không phải** kinh độ, vĩ độ, mét hay khoảng cách.

```mermaid
flowchart LR
    Data["GEOADD key lon lat member"] --> Encode["Mã hóa vị trí thành score Geohash"]
    Encode --> ZSet["Redis Sorted Set"]
    ZSet --> ID["Member = ID điểm"]
    ZSet --> Score["Score = mã vị trí 52 bit"]
    ZSet --> Decode["GEOPOS / GEOSEARCH / GEODIST"]
```

### 4.1. Những điều không nên làm với score Geo

Đừng ghi score của địa điểm bằng `ZADD` như thể đó là **điểm số leaderboard**, ví dụ:

```text
ZADD demo:geo:places 100 point:a    # SAI VỀ NGỮ NGHĨA GEO
```

`ZADD` là lệnh hợp lệ cho kiểu ZSET, nhưng nó có thể **phá ý nghĩa mã hóa tọa độ** mà lệnh Geo đang trông đợi. Lệnh `ZINCRBY` cũng không dùng để “di chuyển 100 mét”. Việc các lệnh cùng tác động tới ZSET không có nghĩa score địa lý có cùng ngữ nghĩa với điểm xếp hạng.

Ngược lại, `ZREM demo:geo:places point:a` có thể dùng để **xóa một member địa lý**, vì đây là thao tác xóa khỏi ZSET mà không tự tạo score sai.

### 4.2. Geohash không phải sắp xếp khoảng cách tuyến tính

Các điểm gần nhau trên bản đồ có xu hướng sở hữu một số đặc tính tiền tố chung khi được mã hóa không gian. Nhưng `ZRANGE` trên Geo ZSET chỉ trả theo **thứ tự score mã hóa**; đó **không phải thứ tự từ gần đến xa một vị trí tùy ý**.

Để tìm điểm gần nhất, phải dùng lệnh **Geo** như `GEOSEARCH ... ASC` thay vì tìm các score nhỏ nhất bằng `ZRANGE`.

## 5. Kiểm tra dữ liệu đã ghi: `GEOPOS`, `GEOHASH` và `GEODIST`

### 5.1. `GEOPOS`: đọc lại kinh độ và vĩ độ

```bash
redis-cli GEOPOS demo:geo:places point:a
redis-cli GEOPOS demo:geo:places point:a point:b point:missing
```

`GEOPOS key member [member ...]` trả vị trí theo cặp **longitude, latitude** cho các member tìm được; member không tồn tại tương ứng với giá trị nil. Kết quả có thể gần với số đầu vào nhưng **không nhất thiết giống hệt từng chữ số thập phân**.

Lý do là Redis mã hóa tọa độ vào một số bit hữu hạn. `GEOPOS` giải mã vị trí đã lưu; không trả bản gốc dạng chuỗi số người dùng nhập.

Nếu cần lưu lại giá trị đo **đúng như nguồn gửi** để kiểm toán, hoặc có metadata về độ chính xác GPS, hãy lưu thêm dữ liệu gốc vào Hash/String hoặc cơ sở dữ liệu phù hợp. Đừng dựa vào `GEOPOS` như một bản sao đầy đủ của phép đo.

### 5.2. `GEOHASH`: mã biểu diễn vị trí

```bash
redis-cli GEOHASH demo:geo:places point:a point:b
```

`GEOHASH` trả chuỗi biểu diễn không gian cho các member được hỏi. Đây là cách quan sát cách vị trí được mã hóa, nhưng **không nên coi chuỗi Geohash Redis trả về như tọa độ gốc không mất mát**.

Hệ mã hóa có độ chính xác hữu hạn và miền vĩ độ Redis hỗ trợ khác miền ±90° của một số triển khai Geohash khác. Khi tích hợp với thư viện ngoài, hãy kiểm tra quy ước tọa độ, mức chính xác và cách giải mã; không mặc định mọi thư viện xử lý Geohash hoàn toàn giống nhau.

### 5.3. `GEODIST`: khoảng cách giữa hai member trong cùng key

```bash
redis-cli GEODIST demo:geo:places point:a point:b m
redis-cli GEODIST demo:geo:places point:a point:b km
redis-cli GEODIST demo:geo:places point:a point:missing km
```

Cú pháp:

```text
GEODIST key member1 member2 [m | km | ft | mi]
```

- Mặc định lệnh trả khoảng cách bằng **mét** nếu không nêu đơn vị.
- Có thể chọn **km**, **ft** hoặc **mi**.
- Khoảng cách tính trên mô hình Trái Đất gần đúng dạng cầu, không phải độ dài lộ trình giao thông.
- Nếu thiếu một trong hai member, lệnh trả nil; không nên tự coi nil là khoảng cách bằng 0.

**Một ví dụ kết quả:** hai điểm gần nhau trong dữ liệu lab có thể cách nhau khoảng vài trăm mét. Con số cụ thể phụ thuộc tọa độ đang lưu, nhất là khi các lệnh `GEOADD XX/CH` phía trên đã thay đổi `point:a` hoặc `point:b`.

### 5.4. Khoảng cách địa lý và quãng đường di chuyển không giống nhau

`GEODIST` tính khoảng cách theo bề mặt Trái Đất gần đúng, thường gọi là *great-circle distance* trên mô hình cầu. Nó không xét:

- Đường một chiều, cầu, sông, núi hay địa hình.
- Quãng đường hoặc thời gian đi bộ/lái xe.
- Độ cao, tầng nhà, tuyến đường, điều kiện giao thông.
- Đường biên khu vực, rào chắn hoặc tuyến đường hợp pháp.

Muốn tính thời gian giao hàng hoặc chỉ đường thực tế, ứng dụng cần dữ liệu mạng lưới giao thông và dịch vụ định tuyến riêng. Redis Geo phù hợp để **lọc ứng viên ban đầu**, không phải một routing engine.

## 6. Tìm các địa điểm gần một tọa độ bằng `GEOSEARCH`

Các ứng dụng thực tế ít khi chỉ lưu điểm; thường phải trả lời **“điểm nào nằm trong bán kính R?”**. Trên Redis 6.2 trở lên, `GEOSEARCH` là lệnh phù hợp cho truy vấn kiểu này.

Cú pháp khái quát:

```text
GEOSEARCH key
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius m|km|ft|mi | BYBOX width height m|km|ft|mi]
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Trong đó:

- `FROMLONLAT` chọn **tọa độ trung tâm** được truyền vào lệnh.
- `FROMMEMBER` dùng vị trí member đang tồn tại trong cùng key làm tâm.
- `BYRADIUS` lọc theo bán kính; `BYBOX` lọc theo khu vực dạng hộp với kích thước đã nêu.
- `ASC` sắp từ gần đến xa; `DESC` từ xa đến gần.
- `COUNT` giới hạn số kết quả; `ANY` có thể giúp trả sớm nhưng **không bảo đảm trả đúng k điểm gần nhất**.
- `WITHDIST` thêm khoảng cách, `WITHCOORD` thêm tọa độ, `WITHHASH` thêm score mã hóa.

### 6.1. Ví dụ truy vấn gần một điểm giả định

Để kết quả dễ đối chiếu, tạo **một key riêng** chưa bị các lệnh cập nhật ở mục trước tác động:

```bash
redis-cli GEOADD demo:geo:nearby \
  106.7001 10.7768 point:a \
  106.7050 10.7795 point:b \
  106.8500 10.9000 point:c
```

Tìm các điểm trong bán kính 2 km quanh `point:a`:

```bash
redis-cli GEOSEARCH demo:geo:nearby FROMMEMBER point:a BYRADIUS 2 km ASC WITHDIST WITHCOORD
```

Với những tọa độ giả định trên, `point:a` nằm ngay tại tâm, `point:b` ở tương đối gần, còn `point:c` xa hơn nhiều. Kết quả dự kiến chứa **point:a** và **point:b**, thứ tự tăng dần theo khoảng cách nếu Redis hỗ trợ cú pháp `ASC` như trên.

Tìm theo một tọa độ bất kỳ, không cần center member có sẵn:

```bash
redis-cli GEOSEARCH demo:geo:nearby FROMLONLAT 106.7001 10.7768 BYRADIUS 2 km ASC COUNT 10 WITHDIST
```

Kết quả có thể trả tên điểm và khoảng cách tương ứng. Cách diễn giải không đổi: giá trị tọa độ đầu vào là **kinh độ trước**.

### 6.2. `COUNT` và `ANY`: giới hạn số kết quả không có cùng ý nghĩa

Nếu người dùng muốn **10 địa điểm gần nhất trong phạm vi 5 km**, một thiết kế thường dùng:

```bash
redis-cli GEOSEARCH demo:geo:nearby \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 5 km ASC COUNT 10 WITHDIST
```

`ASC` chỉ định thứ tự gần trước, `COUNT 10` giới hạn số điểm trả về.

Tùy mục đích, có thể thêm `ANY`:

```bash
redis-cli GEOSEARCH demo:geo:nearby \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 5 km ASC COUNT 10 ANY WITHDIST
```

Nhưng `ANY` cho phép cơ chế tìm kiếm **dừng khi có đủ ứng viên**, nghĩa là tập 10 điểm trả về **không được bảo đảm là 10 điểm gần nhất toàn phạm vi**, dù có sắp lại thứ tự trong số ứng viên. Dùng khi ứng dụng chỉ cần “một số điểm phù hợp trong vùng” và ưu tiên tốc độ hơn tối ưu gần nhất.

### 6.3. Redis Geo tìm điểm, không phải mọi hình học

`BYRADIUS` phù hợp tìm điểm trong phạm vi bán kính. `BYBOX` phù hợp khu vực khung chữ nhật theo kích thước đầu vào. Nhưng Redis Geo không tự thực hiện:

- Point-in-polygon với đường biên phức tạp.
- Phân tích tuyến đường, giao cắt hoặc vùng phủ theo mạng giao thông.
- Truy vấn độ cao trong không gian 3D.
- Tính đường đi tối ưu hoặc thời gian di chuyển theo giao thông thực tế.

Nếu ứng dụng cần các loại dữ liệu hình học và truy vấn trên, hãy cân nhắc công cụ GIS chuyên dụng, ví dụ một cơ sở dữ liệu không gian phù hợp, và sử dụng Redis làm lớp cache/chỉ mục ứng viên khi cần.

## 7. Vòng đời member: thêm, di chuyển, xóa và metadata

### 7.1. Member đại diện cho một định danh ổn định

Nên đặt member là **ID bất biến** của đối tượng, chẳng hạn:

```text
place:1001
place:1002
place:1003
```

Không nên dùng trực tiếp tên cửa hàng hay tên người dùng làm member khi chúng có thể đổi hoặc trùng. Khi dùng ID, ứng dụng có thể đổi tên hiển thị mà không phải xóa/thêm lại một member địa lý.

Một mô hình đơn giản:

```text
Key Geo:    geo:places:tenant42
Member:     place:1001
Coordinate: longitude=106.7001, latitude=10.7768

Key Hash:   place:tenant42:1001
Fields:     name, status, category, address, updated_at
```

**Redis Geo chỉ giữ vị trí và member**, không tự lưu đầy đủ địa chỉ, tên, giờ hoạt động hoặc trạng thái dịch vụ bên trong một “Geo object”. Những thuộc tính đó nên được lưu bằng Hash/String hoặc nguồn dữ liệu khác.

### 7.2. Cập nhật vị trí không tạo member mới

```bash
redis-cli GEOADD demo:geo:nearby XX 106.7060 10.7790 point:b
redis-cli GEOPOS demo:geo:nearby point:b
redis-cli ZCARD demo:geo:nearby
```

Vì `point:b` đã tồn tại, `ZCARD` vẫn giữ nguyên số member sau khi di chuyển. Việc cập nhật cùng member là cơ sở cho các ứng dụng có đối tượng thay đổi vị trí.

Tuy nhiên, Redis không tự biết tọa độ nào **mới hơn theo thời gian nguồn**. Nếu bản cập nhật vị trí cũ đến sau bản mới, nó vẫn có thể ghi đè. Với vị trí xe/trạm di động, cần timestamp hoặc sequence number trong metadata và chính sách chống cập nhật lỗi thời.

### 7.3. Xóa một vị trí

```bash
redis-cli ZREM demo:geo:nearby point:c
redis-cli GEOPOS demo:geo:nearby point:c
redis-cli ZCARD demo:geo:nearby
```

`ZREM` xóa member khỏi Sorted Set; `GEOPOS` sau đó trả nil đối với member đã xóa. Không sử dụng `ZINCRBY`, `ZADD` với score ngẫu nhiên để “xóa” hoặc “di chuyển” điểm.

Khi metadata đặt trong Hash riêng, `ZREM` **không tự xóa Hash**. Ngược lại, xóa Hash metadata **không tự xóa điểm** khỏi Geo index. Ứng dụng phải thiết kế vòng đời và tính nhất quán giữa hai key.

### 7.4. Tách index Geo và nguồn dữ liệu gốc

Một quy trình cập nhật có thể được tổ chức như sau:

```mermaid
flowchart TD
    Event["Lệnh cập nhật địa điểm"] --> Validate["Kiểm tra ID / WGS84 / longitude / latitude"]
    Validate --> Persist["Lưu bản ghi nguồn và version/timestamp"]
    Persist --> UpdateGeo["GEOADD index theo ID"]
    UpdateGeo --> Query["GEOSEARCH lấy danh sách ID ứng viên"]
    Query --> Enrich["Đọc metadata / kiểm tra trạng thái hiện hành"]
    Enrich --> Return["Trả địa điểm hợp lệ cho ứng dụng"]
```

Nếu cập nhật nguồn và Geo index là **hai thao tác độc lập**, có thể có cửa sổ không nhất quán. Với yêu cầu nghiêm ngặt cần thiết kế cơ chế transaction/script khi các key ở cùng node/slot, hoặc **event-driven projection** có retry, idempotency và reconciliation khi dữ liệu nằm trên nhiều hệ thống.

## 8. TTL và xóa theo thời gian của Geo index

Vì Geo là một key ZSET, các lệnh TTL của Redis hoạt động **ở cấp key**:

```bash
redis-cli EXPIRE demo:geo:nearby 3600
redis-cli TTL demo:geo:nearby
```

Nếu key hết hạn, **toàn bộ tập điểm** ở key đó không còn hợp lệ. Redis không tự áp dụng TTL riêng cho từng member địa lý thông qua `GEOADD`.

| Nhu cầu | Hướng thiết kế |
| --- | --- |
| Tập địa điểm cố định tồn tại dài hạn | Duy trì một Geo index không đặt TTL, quản lý xóa/cập nhật theo sự kiện nghiệp vụ |
| Cache kết quả tìm kiếm gần nhất | Lưu cache ở key riêng và đặt TTL phù hợp |
| Chỉ giữ vị trí thiết bị cập nhật trong 5 phút | Lưu timestamp hoạt động riêng; dọn member quá hạn hoặc dùng mô hình cập nhật có chính sách |
| Tất cả điểm trong key chỉ tồn tại một giờ | Có thể đặt TTL cả key nếu phù hợp vòng đời |
| Từng điểm có hạn riêng | Cần metadata deadline và job dọn/kiểm tra hoặc mô hình khác |

Đừng suy ra rằng gọi `GEOADD` cho một member sẽ tự gia hạn TTL của cả key. Các thao tác cập nhật member trong ZSET thường **giữ nguyên TTL key** trừ khi có lệnh thay đổi TTL riêng.

### 8.1. Vì sao dùng score Geo để xóa theo timestamp là sai?

`ZREMRANGEBYSCORE` của Sorted Set bình thường loại member dựa trên score. Nhưng **score Geo đang mã hóa vị trí**, không phải thời gian.

Do đó:

```text
ZREMRANGEBYSCORE geo:places 0 1700000000000
```

không có nghĩa “xóa các điểm có timestamp cũ”. Nó có thể xóa hàng loạt vị trí tùy score mã hóa địa lý và làm mất dữ liệu ngoài ý muốn.

Nếu cần retention theo tuổi của từng thiết bị, hãy dùng **một chỉ mục timestamp riêng** (ví dụ một Sorted Set có score là last-seen time) cùng quy trình đồng bộ với Geo index. Khi cả hai cấu trúc cùng được cập nhật, cân nhắc tính nguyên tử và ràng buộc hash slot.

## 9. Tọa độ, độ chính xác và các trường hợp biên

### 9.1. Tọa độ ngoài phạm vi được hỗ trợ

Redis không nhận longitude/latitude tùy ý. Với giá trị ngoài phạm vi hỗ trợ, `GEOADD` sẽ báo lỗi thay vì tự cắt hoặc tự đổi sang giá trị hợp lệ.

Ví dụ **cố ý sai, chỉ chạy trong lab**:

```bash
redis-cli GEOADD demo:geo:invalid 106.7001 89.0000 polar-point
redis-cli GEOADD demo:geo:invalid 200.0000 10.7768 invalid-longitude
```

Lệnh đầu có vĩ độ vượt giới hạn; lệnh sau có kinh độ vượt ±180°. Ứng dụng nên validate tọa độ ở đầu vào để trả lỗi dễ hiểu cho người dùng thay vì chờ Redis từ chối.

**Lỗi thường gặp khác:** đảo thứ tự latitude/longitude. Ví dụ cả hai con số đều hợp lệ sau khi đảo sẽ khiến Redis **nhận một vị trí sai**, khó phát hiện chỉ bằng việc kiểm tra lệnh trả `1`.

### 9.2. Số chữ số thập phân không bằng độ chính xác thực tế

Việc nhập `106.7001000000` không bảo đảm Redis lưu chính xác 10 chữ số thập phân của kinh độ. Geo index dùng score lượng tử hóa có giới hạn bit; thêm nữa GPS và thiết bị đo cũng có sai số nguồn.

Nếu ứng dụng cần độ chính xác mét, centimet hoặc mốc pháp lý, phải biết:

- Độ chính xác và sai số của **nguồn GPS**.
- Sai số do **mã hóa vị trí trong Redis**.
- Sai số của phép tính khoảng cách trên **mô hình Trái Đất gần đúng dạng cầu**.
- Quy tắc nghiệp vụ xử lý điểm sát biên một bán kính/vùng.

Redis Geo có thể đáp ứng truy vấn gợi ý vị trí gần đó, nhưng điểm **rất gần ranh giới bán kính** có thể cần được kiểm tra lại bằng phương pháp phù hợp nếu kết quả ảnh hưởng đến tiền, quyền truy cập hoặc an toàn.

### 9.3. Kinh tuyến 180°, vùng cực và điểm gần nhau qua ranh giới

Kinh độ `+180°` và `−180°` biểu diễn vùng ranh giới quy ước của kinh tuyến đổi ngày. Những vị trí nằm hai phía ranh giới đó có thể rất gần nhau trên bề mặt Trái Đất, dù giá trị kinh độ có vẻ cách xa nếu trừ trực tiếp hai số.

Vì vậy, **không tính khoảng cách địa lý** bằng:

```text
distance = abs(longitude1 - longitude2)
         + abs(latitude1 - latitude2)
```

Đây không phải đơn vị mét và không xử lý đúng hình học Trái Đất. Redis Geo đã có lệnh khoảng cách địa lý; khi cần phép đo chính xác hơn, dùng công cụ geodesic chuyên biệt.

### 9.4. Mô hình 2D, không có độ cao

`GEOADD` không nhận altitude/z-value. Hai địa điểm cùng cặp kinh độ/vĩ độ nhưng ở tầng 1 và tầng 20 sẽ có cùng vị trí Geo theo mô hình 2D. Nếu cần khoảng cách theo độ cao hoặc định tuyến trong nhà, phải lưu thêm tầng/altitude và dùng mô hình phù hợp.

## 10. GEOSEARCH và bài toán chọn cửa hàng gần nhất

Giả sử hệ thống có khoảng 50.000 điểm bán hàng. Một request tìm 10 cửa hàng gần vị trí khách hàng trong vòng 5 km có thể gồm các bước:

1. Validate đầu vào `longitude`, `latitude` và giới hạn bán kính.
2. Xác định **Geo key** theo phạm vi hợp lý, ví dụ theo tenant hoặc quốc gia.
3. Gọi `GEOSEARCH` để lấy tối đa một số điểm ứng viên, có thứ tự theo khoảng cách.
4. Đọc metadata từng ID để loại cửa hàng đóng cửa, bị khóa hoặc không cung cấp mặt hàng.
5. Nếu cần **10 cửa hàng hợp lệ**, có thể phải mở rộng số ứng viên hoặc truy vấn lại khi một số điểm bị loại ở bước 4.
6. Trả kết quả kèm đơn vị khoảng cách; không ngầm hiểu đây là quãng đường lái xe.

```text
Client location (lon, lat)
       |
       v
GEOSEARCH geo:places ... BYRADIUS 5 km ASC COUNT 20
       |
       v
20 Geo IDs gần tâm (hoặc ít hơn)
       |
       v
HGET / nguồn dữ liệu gốc: status, category, opening hours
       |
       v
Lọc nghiệp vụ -> trả tối đa 10 cửa hàng hợp lệ
```

Điểm quan trọng là **GEOSEARCH không tự lọc metadata trong Hash khác**. Nếu người dùng yêu cầu chỉ cửa hàng mở cửa, không thể kỳ vọng `GEOSEARCH` hiểu field `isOpen=true` nằm ở key khác.

### 10.1. Tên key: toàn cục, theo tenant hay theo nhóm?

Một vài lựa chọn:

```text
geo:places:global
geo:places:tenant42
geo:places:city:hcm
geo:devices:active:tenant42
```

| Thiết kế | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Một Geo key toàn hệ thống | Query đơn giản trên một tập điểm | Dễ thành **hot key/hot slot**, khó phân tán tải |
| Một Geo key theo tenant | Cô lập dữ liệu, giảm kích thước tập truy vấn | Không có truy vấn nhiều tenant đơn giản trong một lệnh |
| Theo vùng/thành phố | Thu hẹp phạm vi, dễ phân chia tải | Cần xử lý điểm gần ranh giới và đối tượng di chuyển giữa vùng |
| Theo loại đối tượng | Query trực tiếp từng nhóm | Có thể cần tổng hợp từ nhiều nhóm cho một request |

Không có lựa chọn nào đúng cho mọi ứng dụng. Hãy cân nhắc **mẫu truy vấn thực tế**, độ nóng mỗi key và khả năng cập nhật một điểm nằm ở nhiều chỉ mục.

## 11. Redis Cluster và giới hạn của một Geo key

Redis Cluster chia các key vào **16.384 hash slot**. Một Geo key, dù có rất nhiều member, vẫn thuộc **một hash slot** trên một primary.

Hệ quả:

- Một lệnh `GEOADD geo:key ...` hay `GEOSEARCH geo:key ...` chỉ làm việc với **một Geo key**.
- Không có nghĩa rằng các member của cùng Geo key được tự động phân tán trên nhiều primary.
- Một key có hàng triệu member hoặc tần suất query rất cao có thể là **hot key**; thêm primary không tự chia nhỏ key đó.
- Nếu dùng `GEOSEARCHSTORE destination source ...` hoặc Lua/transaction cập nhật **Geo key và metadata key** trong Cluster, các key tham gia thao tác nhiều key phải thỏa yêu cầu **cùng hash slot**.
- Hash tag như `geo:{tenant42}:places` có thể giúp những key cần thao tác nguyên tử được đặt cùng slot, nhưng gom **mọi tenant** vào cùng hash tag sẽ gây lệch tải.

Ví dụ key cần xử lý chung:

```text
geo:{tenant42}:places
geo:{tenant42}:metadata:1001
geo:{tenant42}:lastSeen
```

Các key trên cùng hash tag `{tenant42}` nên cùng slot. Nếu một tenant lớn cần mở rộng mạnh, phải đánh giá cách chia theo vùng hoặc partition logic, chấp nhận rằng truy vấn “gần nhất trên toàn partition” có thể phải tổng hợp ở ứng dụng.

### 11.1. Không nhầm `GEOSEARCHSTORE` với một bảng kết quả khoảng cách bất biến

Redis có lệnh `GEOSEARCHSTORE` để lưu kết quả tìm kiếm vào key đích. Nếu chọn tùy chọn `STOREDIST`, các score của kết quả có thể được lưu dưới dạng **khoảng cách đến tâm**, không còn là score mã hóa tọa độ chuẩn của Geo index.

Vì vậy, không mặc định có thể dùng mọi kết quả `GEOSEARCHSTORE ... STOREDIST` như một Geo key để gọi tiếp `GEOPOS` hoặc `GEOSEARCH`. Phải hiểu **ngữ nghĩa score của key đích** trước khi sử dụng nó.

## 12. Java Lettuce: ghi và đọc tọa độ cơ bản

Ví dụ sau dùng **Lettuce** làm Redis client cho Java. Dự án cần dependency `lettuce-core` tương thích; giả sử Redis local không có ACL/TLS trong lab. Các API có thể khác ít nhiều theo phiên bản client nhưng nguyên tắc **kinh độ trước, vĩ độ sau** không thay đổi.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisGeoAddExample {

    public static void main(String[] args) {
        String redisUrl = System.getenv().getOrDefault(
                "REDIS_URL",
                "redis://127.0.0.1:6379"
        );

        RedisClient client = RedisClient.create(redisUrl);

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String geoKey = "demo:geo:java:places";

            // Lettuce nhận longitude, latitude, member.
            redis.geoadd(geoKey, 106.7001, 10.7768, "point:a");
            redis.geoadd(geoKey, 106.7050, 10.7795, "point:b");

            // Khoảng cách mặc định do lệnh GEODIST trả về theo mét.
            Double distanceMeters =
                    redis.geodist(geoKey, "point:a", "point:b");

            System.out.println("Meters = " + distanceMeters);

            // Số member của Geo index: TYPE thực tế là Sorted Set.
            System.out.println("Points = " + redis.zcard(geoKey));
        } finally {
            client.shutdown();
        }
    }
}
```

Trong ví dụ:

- Ghi lại cùng `point:a` sẽ cập nhật vị trí, không tạo member thứ hai.
- `geodist` có thể trả `null` nếu một member không tồn tại; ứng dụng phải kiểm tra trước khi dùng số.
- `zcard` đếm số member, không trả toàn bộ vị trí và cũng không thực hiện phép tìm gần nhất.
- Với yêu cầu tìm trong bán kính, dùng API `GEOSEARCH` của phiên bản Lettuce được chọn, hoặc mô hình truy vấn tương ứng; cần kiểm tra chữ ký API khi tích hợp thực tế.
- Kết nối Redis Cluster cần **cluster-aware client** và chiến lược chọn Geo key/shard phù hợp, không chỉ thay URL của standalone.

### 12.1. Validate đầu vào trước khi gọi Redis

Ở tầng Java, nên kiểm tra:

```java
public static void validateCoordinates(double longitude, double latitude) {
    double maxLatitude = 85.05112878;

    if (!Double.isFinite(longitude) || !Double.isFinite(latitude)) {
        throw new IllegalArgumentException("Coordinates must be finite");
    }
    if (longitude < -180.0 || longitude > 180.0) {
        throw new IllegalArgumentException("Longitude out of range");
    }
    if (latitude < -maxLatitude || latitude > maxLatitude) {
        throw new IllegalArgumentException("Latitude out of Redis Geo range");
    }
}
```

Đoạn validate giúp tránh NaN/infinity và nhập sai miền tọa độ. Nó **không thể tự phát hiện** mọi trường hợp đảo latitude/longitude khi cả hai số vẫn nằm trong miền hợp lệ. Vì vậy, hợp đồng JSON/API và kiểm thử dữ liệu mẫu vẫn quan trọng.

## 13. Tính nhất quán khi nhiều client cập nhật vị trí

Với đối tượng di chuyển, các bản cập nhật có thể đến **không theo thứ tự nguồn**:

```text
GPS event A: observed_at = 10:00:01, lon=106.7000
GPS event B: observed_at = 10:00:05, lon=106.7050

Redis nhận B trước, A sau.
Nếu chỉ GEOADD theo thứ tự nhận:
  -> A ghi đè B, vị trí hiện tại bị lùi về quá khứ.
```

**GEOADD không tự kiểm tra timestamp.** Muốn tránh cập nhật cũ đè mới, ứng dụng có thể:

1. Lưu `lastSeen` hoặc sequence number theo member ở một chỉ mục riêng.
2. Chỉ chấp nhận update có timestamp/sequence hợp lệ so với state đã lưu.
3. Khi yêu cầu nghiêm ngặt, **gộp kiểm tra phiên bản và GEOADD** thành một thao tác nguyên tử (Lua/Redis Function hoặc chiến lược tương đương) trên cùng node/slot.
4. Thiết kế cơ chế retry/idempotency, xử lý event trùng và nguồn GPS sai.
5. Có job reconcile để kiểm tra index với dữ liệu nguồn khi hệ thống hồi phục sau sự cố.

Nếu metadata và tọa độ nằm trong hai key khác nhau, ở Redis Cluster cần đặt key theo cùng hash slot nếu muốn Lua/transaction cập nhật nguyên tử hai key. Nếu dữ liệu trải qua nhiều hệ thống, Redis không cung cấp một giao dịch nguyên tử xuyên DB/API bên ngoài.

## 14. Hiệu năng và chi phí bộ nhớ

Redis Geo dựa trên Sorted Set, nên các đặc tính hiệu năng cơ bản có liên hệ đến thao tác ZSET:

| Hoạt động | Đặc điểm chi phí | Hướng sử dụng |
| --- | --- | --- |
| `GEOADD` thêm/cập nhật một điểm | Thường liên quan tới thao tác ZSET O(log N) với N member | Phù hợp cập nhật theo ID; giới hạn tốc độ ghi khi dữ liệu rất nóng |
| `GEOPOS` một/vài member | Tra cứu member trong cấu trúc Redis | Đọc vị trí đã biết mà không phải quét mọi điểm |
| `GEODIST` hai member | Tra vị trí hai member và tính khoảng cách | Hữu ích khi ID của cả hai điểm đã biết |
| `GEOSEARCH` theo vùng | Tìm ứng viên dựa trên mã hóa không gian rồi lọc khoảng cách/hình hộp | Chi phí tăng theo phân bố điểm, bán kính và số kết quả |
| `GEOSEARCH ... ASC` | Có thêm yêu cầu xếp thứ tự theo khoảng cách | Không lạm dụng với bán kính cực lớn và tập kết quả quá nhiều |
| `ZCARD` | O(1) | Đếm member toàn key |
| `ZREM` | O(log N) với một member | Gỡ một vị trí khi đối tượng rời phạm vi |

**Không coi bán kính nhỏ là bảo đảm câu lệnh luôn có chi phí hằng số.** Mật độ địa điểm trong vùng có thể rất cao; truy vấn “5 km trong khu vực đông đúc” có thể nặng hơn nhiều so với “50 km vùng thưa”. Kết quả trả về hàng nghìn tọa độ và khoảng cách cũng tiêu tốn network/client memory.

### 14.1. Chỉ số cần quan sát

```bash
redis-cli TYPE demo:geo:nearby
redis-cli ZCARD demo:geo:nearby
redis-cli MEMORY USAGE demo:geo:nearby
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
```

- `MEMORY USAGE` cho biết mức bộ nhớ Redis ước tính dùng cho key.
- `INFO commandstats` giúp quan sát số lần gọi và thời gian lệnh theo nhóm.
- `SLOWLOG` tập trung vào thời gian thực thi lệnh server, không bao gồm toàn bộ thời gian mạng hoặc làm giàu metadata.
- Đo **p95/p99** của truy vấn trong ứng dụng, số ứng viên trả về, tỷ lệ điểm bị lọc vì trạng thái không hợp lệ và số request phải mở rộng bán kính.
- Theo dõi **độ trễ cập nhật vị trí** để biết index có bị chậm so với nguồn GPS/DB không.

### 14.2. Tránh dùng Geo index làm nguồn dữ liệu duy nhất

Nếu metadata nguồn quan trọng hoặc vị trí cần khả năng khôi phục sau sự cố, cần xem xét:

- AOF/RDB, cấu hình lưu bền và thời điểm đồng bộ dữ liệu.
- Replication và rủi ro replica trễ sau update.
- Backup/restore và khả năng **tái dựng Geo index từ dữ liệu nguồn**.
- TTL, xóa nhầm toàn key và các thao tác migration.
- Khả năng giải trình dữ liệu GPS gốc; score Geo không giữ nguyên mọi chữ số đầu vào.

Redis Geo thường phù hợp làm một **chỉ mục truy vấn nhanh** hoặc lớp cache vị trí, còn nguồn dữ liệu gốc và quy tắc chất lượng vị trí cần được quản lý riêng.

## 15. Những lỗi thường gặp và cách khắc phục

| Triệu chứng hoặc lỗi | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `GEOADD` báo tọa độ không hợp lệ | Longitude vượt ±180 hoặc latitude vượt ±85,05112878 | Validate miền tọa độ trước khi gửi |
| Điểm xuất hiện ở vị trí bất thường | Truyền latitude trước longitude | Thống nhất `longitude latitude member` và kiểm thử mẫu |
| `GEOADD` trả `0` nên tưởng ghi thất bại | Member đã tồn tại, được cập nhật | Hiểu giá trị trả mặc định; đọc lại `GEOPOS` hoặc cân nhắc `CH` |
| `NX` không di chuyển vị trí | `NX` chỉ thêm member chưa tồn tại | Dùng cập nhật mặc định/`XX` theo nghiệp vụ |
| `XX` không tạo địa điểm mới | `XX` chỉ cập nhật member đã có | Dùng `GEOADD` hoặc `NX` cho đăng ký mới |
| `GEOPOS` không giống y hệt tọa độ đầu vào | Redis mã hóa tọa độ với độ chính xác hữu hạn | Lưu tọa độ gốc riêng nếu cần |
| `ZSCORE` trả số lớn khó hiểu | Score là mã vị trí, không phải tọa độ hay khoảng cách | Dùng `GEOPOS` / `GEODIST` |
| Dùng `ZADD` rồi `GEOSEARCH` cho kết quả sai | Đã ghi score không theo mã Geo | Chỉ dùng `GEOADD` để tạo/cập nhật vị trí |
| `GEODIST` trả nil | Thiếu một trong hai member | Kiểm tra `GEOPOS`, vòng đời member và key |
| `GEOSEARCH` tìm thiếu địa điểm mở cửa | Redis chỉ lọc không gian, metadata nằm nơi khác | Lấy thêm ứng viên và lọc metadata ở ứng dụng |
| `COUNT ... ANY` không trả các điểm gần nhất toàn vùng | `ANY` cho phép dừng sớm | Bỏ `ANY` khi cần chọn gần nhất chính xác trong phạm vi truy vấn |
| Key Geo biến mất sau `EXPIRE` | TTL áp dụng cho cả Geo key | Dùng TTL riêng cho cache, quản lý vòng đời member |
| Muốn xóa điểm cũ bằng score timestamp | Score đang mã hóa vị trí, không phải thời gian | Duy trì chỉ mục `lastSeen` riêng |
| Script nhiều key báo `CROSSSLOT` | Key Geo và metadata ở hash slot khác | Thiết kế hash tag cùng phạm vi thao tác |
| Geo key rất lớn làm primary quá tải | Toàn bộ member của một Geo key nằm cùng slot | Chia key theo tenant/vùng, kiểm soát truy vấn và tổng hợp |
| Vị trí bị cập nhật lùi thời gian | Event cũ đến sau event mới | So sánh version/timestamp nguyên tử trước `GEOADD` |
| Số địa điểm hiển thị ít hơn `COUNT` | Một số ứng viên không thỏa metadata hoặc không đủ điểm trong vùng | Chọn chiến lược lấy ứng viên/giới hạn phù hợp |
| Lấy khoảng cách Redis làm thời gian di chuyển | Geo không có mạng đường và traffic | Dùng routing service khi cần quãng đường thực tế |

## 16. Bài thực hành tổng hợp

**Bối cảnh:** ứng dụng hiển thị điểm nhận hàng giả định gần khách hàng. Mỗi địa điểm có ID ổn định; Redis lưu tọa độ trong một Geo key, metadata nghiệp vụ ở nơi khác.

### Bước 1. Tạo Geo index

```bash
redis-cli GEOADD demo:geo:exercise \
  106.7001 10.7768 pickup:a \
  106.7050 10.7795 pickup:b \
  106.8500 10.9000 pickup:c

redis-cli TYPE demo:geo:exercise
redis-cli ZCARD demo:geo:exercise
```

**Kết quả kỳ vọng:** key có kiểu `zset`, số member là 3, giả sử chưa có dữ liệu trước đó.

### Bước 2. Tìm điểm gần nhất trong 2 km

```bash
redis-cli GEOSEARCH demo:geo:exercise \
  FROMLONLAT 106.7001 10.7768 \
  BYRADIUS 2 km ASC WITHDIST WITHCOORD
```

**Kết quả kỳ vọng:** `pickup:a` và `pickup:b` nằm trong vùng, `pickup:c` ở xa nên không xuất hiện. Thứ tự khoảng cách tăng dần; số thập phân cụ thể phụ thuộc tọa độ giải mã của Redis.

### Bước 3. Di chuyển một điểm và đo khoảng cách

```bash
redis-cli GEOADD demo:geo:exercise XX CH 106.7100 10.7810 pickup:b
redis-cli GEOPOS demo:geo:exercise pickup:b
redis-cli GEODIST demo:geo:exercise pickup:a pickup:b km
```

**Câu hỏi:** vì sao `ZCARD` vẫn là 3?

**Đáp án:** `pickup:b` là member đã có; `XX` cho phép cập nhật, `CH` đếm thay đổi nhưng **không tạo member thứ tư**.

### Bước 4. Truy vấn một member không tồn tại

```bash
redis-cli GEOPOS demo:geo:exercise pickup:missing
redis-cli GEODIST demo:geo:exercise pickup:a pickup:missing km
```

**Đáp án:** kết quả tương ứng là nil do member không tồn tại; không xem nil là tọa độ hoặc khoảng cách 0.

### Bước 5. Dọn dữ liệu bài tập

```bash
redis-cli UNLINK demo:geo:exercise
```

Chỉ xóa key `demo:geo:exercise` của lab. Không dùng `FLUSHDB` hoặc `FLUSHALL` trên Redis dùng chung.

## 17. Câu hỏi vận dụng có đáp án

**Câu 1.** Tại sao cú pháp `GEOADD` dùng longitude trước latitude lại dễ gây lỗi trong ứng dụng?

**Đáp án:** Nhiều API khác trình bày latitude trước longitude. Nếu đảo thứ tự, lệnh có thể bị từ chối vì vượt miền vĩ độ hoặc tệ hơn là được nhận nhưng lưu một vị trí sai. Cần hợp đồng dữ liệu và validation rõ ràng.

**Câu 2.** Một `GEOADD` trên member đã tồn tại trả `0`. Có chắc thao tác thất bại không?

**Đáp án:** Không. Mặc định kết quả đếm **member mới thêm**. Ghi lại member cũ có thể cập nhật tọa độ thành công. Dùng `GEOPOS` để quan sát hoặc `CH` khi cần biết số member được thay đổi.

**Câu 3.** Vì sao `TYPE geo:places` là `zset`?

**Đáp án:** Redis lưu member địa lý trong Sorted Set, dùng score mã hóa vị trí (Geohash nội bộ). Geo là nhóm lệnh và quy ước score, không phải một loại key tách biệt.

**Câu 4.** Score trả về từ `ZSCORE geo:places point:a` có phải khoảng cách từ điểm a tới điểm b không?

**Đáp án:** Không. Score là giá trị mã hóa vị trí của **một member**. Để tính khoảng cách hai điểm trong cùng Geo key, dùng `GEODIST`.

**Câu 5.** Ứng dụng muốn tìm năm địa điểm gần nhất trong 5 km. Có nên thêm `ANY` vào `COUNT 5` không?

**Đáp án:** Không nếu bắt buộc là **năm điểm gần nhất** trong phạm vi. `ANY` có thể chọn đủ ứng viên sớm mà không bảo đảm gần nhất toàn vùng; muốn ưu tiên gần nhất thì dùng `ASC COUNT 5` không kèm `ANY`.

**Câu 6.** Ứng dụng dùng `GEOSEARCH` chọn điểm giao hàng, có thể lấy quãng đường lái xe từ `WITHDIST` không?

**Đáp án:** Không. Đây là khoảng cách địa lý gần đúng giữa tọa độ, không xét mạng đường. Cần dịch vụ định tuyến nếu muốn quãng đường/thời gian di chuyển.

**Câu 7.** Một Geo key có 100.000 member, mỗi member cần TTL riêng 5 phút kể từ lần GPS cuối. `EXPIRE geo:key 300` có đáp ứng không?

**Đáp án:** Không. `EXPIRE` áp dụng cho cả key. Cần lưu last-seen/expiry cho từng member và có chính sách loại member hết hạn, hoặc thiết kế phân vùng dữ liệu phù hợp.

**Câu 8.** Tại sao không nên dùng `ZREMRANGEBYSCORE` với timestamp trên một Geo key?

**Đáp án:** Vì score của Geo key **không phải timestamp**. Lệnh sẽ so sánh mã vị trí với số timestamp, dẫn đến xóa sai hoặc không có ý nghĩa. Nếu cần dọn theo thời gian, thiết kế chỉ mục timestamp riêng.

**Câu 9.** Khi metadata của địa điểm có field `status=closed`, `GEOSEARCH` có tự bỏ địa điểm đó không?

**Đáp án:** Không. Redis Geo chỉ biết vị trí và member; muốn lọc theo trạng thái, ứng dụng phải đối chiếu metadata hoặc duy trì chỉ mục được thiết kế cho truy vấn đó.

**Câu 10.** Một Geo key cực lớn chạy trên Redis Cluster có tự được chia member sang các shard không?

**Đáp án:** Không. **Cả key nằm ở một slot**. Muốn phân tán tải cần chia thành nhiều Geo key theo phạm vi hợp lý, đồng thời giải quyết truy vấn xuyên vùng và điểm gần ranh giới.

## 18. Ghi nhớ

- **`GEOADD key longitude latitude member`**: luôn truyền **kinh độ trước, vĩ độ sau**, đơn vị **độ** theo quy ước WGS 84.
- Redis Geo hỗ trợ kinh độ **−180° đến +180°**, nhưng chỉ nhận vĩ độ khoảng **−85,05112878° đến +85,05112878°**.
- **Một member là một điểm duy nhất trong một Geo key.** Ghi lại cùng member cập nhật vị trí; kết quả `0` của `GEOADD` mặc định không có nghĩa thao tác thất bại.
- **`NX`** chỉ thêm điểm mới, **`XX`** chỉ cập nhật điểm cũ, **`CH`** thay cách đếm để tính cả tọa độ đã thay đổi.
- **Redis lưu Geo bằng Sorted Set.** Score là mã vị trí 52 bit, không phải kinh độ, khoảng cách hoặc timestamp.
- Dùng **`GEOPOS`** đọc tọa độ gần đúng, **`GEODIST`** đo khoảng cách địa lý, **`GEOSEARCH`** tìm điểm theo vùng; đừng coi khoảng cách Redis là quãng đường giao thông.
- **TTL là của cả key**, không của từng điểm. Metadata, độ chính xác nguồn GPS và timestamp cập nhật cần mô hình riêng khi nghiệp vụ yêu cầu.
- **Một Geo key thuộc một hash slot** trong Redis Cluster. Thiết kế phân vùng theo tenant/vùng và cân nhắc cross-slot cho thao tác nhiều key.
- Kết quả Geo phù hợp cho **lọc ứng viên theo vị trí**, không thay thế hệ thống GIS, routing hoặc quy trình quyết định cần phép đo hình học chính xác cao.

Khi hiểu rõ cách Redis biểu diễn longitude, latitude và member, bạn có thể dùng `GEOADD` để xây Geo index nhỏ gọn, kiểm tra bằng `GEOPOS`/`GEODIST` và phát triển tiếp truy vấn gần nhất. Hãy luôn gắn Geo index với nguồn dữ liệu đáng tin cậy, cơ chế cập nhật có thứ tự và giám sát chất lượng vị trí.

