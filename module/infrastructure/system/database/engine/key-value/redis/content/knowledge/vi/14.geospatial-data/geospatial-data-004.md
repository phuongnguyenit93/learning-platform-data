# Đơn vị khoảng cách, giới hạn tọa độ và sắp xếp kết quả

Redis hỗ trợ lưu vị trí địa lý theo cặp **kinh độ–vĩ độ** và tìm những địa điểm nằm trong một vùng quanh tâm truy vấn. Đây là nền tảng cho các tính năng như tìm cửa hàng gần nhất, lọc điểm giao nhận trong bán kính, gợi ý điểm dịch vụ và hiển thị những địa điểm phù hợp trên bản đồ. Tuy nhiên, kết quả chỉ đáng tin cậy khi ứng dụng hiểu đúng **đơn vị khoảng cách**, **giới hạn tọa độ** và **thứ tự trả về**.

Bài học thuộc chương **Dữ liệu địa lý** của mô-đun Redis. Trọng tâm là các lệnh `GEOADD`, `GEODIST`, `GEOSEARCH` và những tùy chọn `BYRADIUS`, `BYBOX`, `ASC`, `DESC`, `COUNT`, `ANY`. Bên cạnh thao tác Redis CLI, bài viết giải thích mô hình đo khoảng cách, cách kiểm tra đầu vào trong Java, những sai lầm thường gặp và các giới hạn khi áp dụng vào hệ thống thực tế.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

- Gọi đúng `GEOADD key longitude latitude member` và phân biệt kinh độ với vĩ độ.
- Nêu chính xác giới hạn kinh độ và vĩ độ mà Redis có thể lập chỉ mục.
- Phân biệt `m`, `km`, `ft` và `mi`; biết lệnh nào mặc định dùng mét và lệnh nào phải khai báo đơn vị.
- Dùng `GEODIST` và `GEOSEARCH` để đo và tìm khoảng cách với đơn vị thống nhất.
- Giải thích tác dụng của `ASC`, `DESC`, `COUNT n` và `COUNT n ANY`.
- Hiểu vì sao khoảng cách địa lý của Redis không phải quãng đường lái xe và vì sao kết quả tọa độ có thể chênh nhẹ với đầu vào.
- Thiết kế kiểm thử, xác thực tọa độ và lựa chọn cách truy vấn gần nhất phù hợp yêu cầu nghiệp vụ.

## 2. Redis biểu diễn vị trí địa lý thế nào?

Redis lưu chỉ mục địa lý dưới dạng một **Sorted Set**. Khi gọi `GEOADD`, Redis mã hóa cặp tọa độ thành một giá trị geohash số nguyên 52 bit để sử dụng làm score của member. Các lệnh địa lý dùng cấu trúc này để thu hẹp vùng cần tìm, sau đó kiểm tra khoảng cách thực tế của ứng viên.

```text
Redis key: demo:geo:places      Kiểu Redis: zset

Member          Kinh độ         Vĩ độ
center          106.700         10.800
east-near       106.705         10.800
north-near      106.700         10.810
far-away        106.900         10.900

Mỗi member có vị trí (longitude, latitude).
Score nội bộ: geohash được mã hóa, KHÔNG phải km hoặc mét.
```

Cần phân biệt:

- **Redis key**: định danh tập địa điểm, ví dụ `demo:geo:places`.
- **Member**: tên hoặc ID duy nhất của địa điểm, ví dụ `store:101`.
- **Tọa độ**: kinh độ và vĩ độ tương ứng member.
- **Score của Sorted Set**: mã geohash phục vụ lập chỉ mục; không phải khoảng cách đến người dùng.

Nếu một member được cập nhật bằng `GEOADD` với tọa độ mới, vị trí địa lý của member đó thay đổi. Thứ tự `ZRANGE` theo score geohash không tự nhiên tương đương thứ tự từ gần đến xa so với một tâm bất kỳ.

### 2.1. Không nhầm GEO với số đo đường đi

Redis dùng mô hình Trái Đất gần đúng hình cầu và công thức khoảng cách trên bề mặt, thường gọi là *great-circle distance* hoặc phép tính dựa trên Haversine. Đây là **khoảng cách địa lý trực tiếp theo bề mặt**, không phải:

- Độ dài tuyến đường xe máy hoặc ô tô trên đường giao thông.
- Thời gian đi lại dự đoán theo giao thông hiện tại.
- Quãng đường đi bộ có xét cầu, sông, hẻm, đường một chiều.
- Khoảng cách không gian ba chiều có tính cao độ.

Ví dụ hai địa điểm ở hai bờ sông có thể rất gần nhau theo `GEODIST`, nhưng đường lái xe cần đi vòng xa. Redis phù hợp cho bước lọc nhanh ứng viên theo vị trí; muốn định tuyến hoặc ước lượng thời gian di chuyển cần dịch vụ bản đồ/định tuyến phù hợp.

## 3. Thứ tự tọa độ: kinh độ trước, vĩ độ sau

Lệnh lưu vị trí:

```redis
GEOADD key longitude latitude member [longitude latitude member ...]
```

Redis yêu cầu **longitude trước, latitude sau**. Trong một số giao diện người dùng, API hoặc dữ liệu GPS, cặp tọa độ lại được hiển thị dưới dạng `(latitude, longitude)`. Nếu truyền nguyên thứ tự đó vào Redis, địa điểm có thể bị đặt sai vùng hoặc lệnh bị từ chối do vượt giới hạn.

| Đại lượng | Tên tiếng Anh | Vị trí trong GEOADD | Ý nghĩa |
| --- | --- | --- | --- |
| Kinh độ | Longitude, lon, x | Tham số thứ nhất | Đông/tây so với kinh tuyến gốc |
| Vĩ độ | Latitude, lat, y | Tham số thứ hai | Bắc/nam so với xích đạo |

Ví dụ vị trí giả lập trong khu vực Việt Nam:

```redis
GEOADD demo:geo:places 106.700 10.800 "center"
GEOADD demo:geo:places 106.705 10.800 "east-near"
GEOADD demo:geo:places 106.700 10.810 "north-near"
GEOADD demo:geo:places 106.900 10.900 "far-away"
```

Các tọa độ và ID trong ví dụ chỉ dành cho thực hành thuật toán, **không đại diện cho địa chỉ kinh doanh đã được xác minh**.

Có thể kiểm tra tọa độ đã được Redis lưu:

```redis
GEOPOS demo:geo:places center east-near
```

`GEOPOS` trả cặp kinh độ và vĩ độ theo thứ tự này. Kết quả có thể khác đầu vào ở một vài chữ số thập phân do phép mã hóa vị trí có độ chính xác hữu hạn; không nên dùng so sánh chuỗi thập phân tuyệt đối để kiểm thử.

## 4. Giới hạn tọa độ Redis chấp nhận

Không phải mọi cặp kinh độ–vĩ độ có ý nghĩa trên Trái Đất đều có thể được đưa vào chỉ mục GEO của Redis.

| Thành phần | Giá trị nhỏ nhất hợp lệ | Giá trị lớn nhất hợp lệ | Đơn vị |
| --- | ---: | ---: | --- |
| Kinh độ | `-180` | `180` | Độ |
| Vĩ độ | `-85.05112878` | `85.05112878` | Độ |

Các giới hạn này xuất phát từ miền tọa độ được hỗ trợ bởi cách lập chỉ mục kiểu Mercator. Trong địa lý thông thường, vĩ độ có thể từ `-90°` đến `90°`, nhưng Redis GEO **không lập chỉ mục được những vùng quá sát hai cực** ngoài khoảng ±85,05112878°.

### 4.1. Giá trị hợp lệ và không hợp lệ

```redis
GEOADD demo:geo:limits 0 0 equator
GEOADD demo:geo:limits -180 0 west-edge
GEOADD demo:geo:limits 180 0 east-edge
```

Đây là những cặp tọa độ nằm trong miền hợp lệ.

Ngược lại:

```redis
GEOADD demo:geo:limits 181 10 invalid-longitude
GEOADD demo:geo:limits 10 90 north-pole
GEOADD demo:geo:limits 10 -86 beyond-south-limit
```

Những lệnh `GEOADD` trên có tọa độ ngoài miền và sẽ báo lỗi. Redis **không âm thầm cắt** kinh độ `181` về `180` hoặc vĩ độ `90` về `85.05112878`.

Một hệ thống thực tế nên xác thực tọa độ **trước khi gửi vào Redis** để trả lỗi nghiệp vụ rõ ràng, đồng thời vẫn xử lý lỗi phía Redis vì xác thực client không thay thế kiểm soát máy chủ.

### 4.2. Kinh độ âm, vĩ độ âm là hợp lệ

Tọa độ âm không phải lỗi:

- Kinh độ âm biểu thị phía tây kinh tuyến gốc.
- Vĩ độ âm biểu thị phía nam xích đạo.
- Giá trị `0` của kinh độ hoặc vĩ độ cũng hợp lệ.

Ví dụ:

```redis
GEOADD demo:geo:world -73.9857 40.7484 "point-west"
GEOADD demo:geo:world 151.2093 -33.8688 "point-south"
```

Không được viết validation kiểu “kinh độ/vĩ độ phải lớn hơn 0” vì sẽ loại bỏ rất nhiều vị trí hợp lệ.

### 4.3. Kiểm soát dữ liệu NaN, Infinity và thiếu tọa độ

Đầu vào có thể đến từ JSON, CSV, GPS hoặc API bên ngoài. Cần loại bỏ:

- `null`/giá trị thiếu;
- Chuỗi không chuyển được thành số;
- `NaN` hoặc `Infinity`;
- Giá trị vượt giới hạn;
- Cặp tọa độ bị đảo thứ tự;
- Giá trị có đơn vị radian nhưng lại được dùng như **độ**.

Đặc biệt, `106.7` và `10.8` đều có thể nằm trong giới hạn của cả hai chiều. Nếu đảo thành `10.8 106.7` thì vĩ độ sẽ vượt giới hạn và Redis từ chối; nhưng với những cặp số nhỏ hơn, việc đảo thứ tự có thể **vẫn hợp lệ về mặt miền số nhưng sai địa điểm**. Vì vậy không đủ chỉ kiểm tra khoảng min/max: cần kiểm tra hợp đồng dữ liệu của nguồn tọa độ.

### 4.4. Ranh giới bản đồ và vùng gần hai cực

Khi truy vấn gần kinh tuyến 180° hoặc những vùng sát giới hạn vĩ độ, hình học trên Trái Đất có đặc điểm khác với mặt phẳng thông thường. Không tự viết phép kiểm tra kiểu:

```text
abs(lonA - lonB) < threshold
abs(latA - latB) < threshold
```

để thay thế khoảng cách địa lý: số độ kinh tuyến ứng với quãng đường thực thay đổi theo vĩ độ và kinh tuyến có điểm nối quanh ±180°. Nên sử dụng phép tìm kiếm GEO phù hợp hoặc thuật toán địa lý được thiết kế cho trường hợp cần độ chính xác cao.

## 5. Bốn đơn vị khoảng cách được hỗ trợ

Các lệnh Redis GEO dùng bốn ký hiệu đơn vị:

| Đơn vị Redis | Ý nghĩa | Quy đổi gần/chuẩn |
| --- | --- | --- |
| `m` | Mét | 1 m |
| `km` | Kilômét | 1 km = 1.000 m |
| `ft` | Foot (bộ) | 1 ft = 0,3048 m |
| `mi` | Mile (dặm Anh/Mỹ) | 1 mi = 1.609,344 m |

Với dữ liệu Việt Nam, thường dùng `m` hoặc `km`. Dùng `ft`/`mi` khi cần tương thích giao diện và dữ liệu sử dụng hệ đo Anh–Mỹ.

**Không có đơn vị `cm`, `nm` hoặc `degree`** trong các lựa chọn trên. Muốn truy vấn bán kính 500 cm, chuyển trước thành `5 m`. Redis GEO không nhận “0,5 km” dưới dạng số có dấu phẩy thập phân theo cách hiển thị Việt Nam; trong lệnh dùng dấu chấm, ví dụ `0.5 km`.

### 5.1. Lệnh nào cần chỉ định đơn vị?

| Lệnh | Có cần đơn vị? | Mặc định khi bỏ qua |
| --- | --- | --- |
| `GEODIST key member1 member2 [unit]` | Không bắt buộc | `m` |
| `GEOSEARCH ... BYRADIUS radius unit` | **Bắt buộc** | Không có |
| `GEOSEARCH ... BYBOX width height unit` | **Bắt buộc** | Không có |
| `GEOSEARCHSTORE ... BYRADIUS/BYBOX ... unit` | **Bắt buộc** | Không có |
| `GEOADD key longitude latitude member` | Không có tham số đơn vị khoảng cách | Tọa độ luôn tính bằng **độ** |

Các đơn vị viết thường như `m`, `km`, `ft`, `mi` dùng được với những bản Redis phổ biến. Hỗ trợ **tên đơn vị chữ hoa** được bổ sung ở Redis 7.0; để tương thích với Redis 6.2, nên dùng chữ thường.

### 5.2. Các sai lầm đổi đơn vị

Giả sử sản phẩm yêu cầu “bán kính 3 km”:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3 km ASC
```

Tương đương về mặt đơn vị với bán kính 3.000 m:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3000 m ASC
```

Nhưng **không tương đương** với:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 3 m ASC
```

Lệnh cuối chỉ tìm trong phạm vi 3 mét, nhỏ hơn 1.000 lần so với 3 km. Nên đặt biến có đơn vị rõ như `radiusMeters` hoặc `radiusKm`, tránh tên chung `distance` khi nhiều tầng ứng dụng dùng đơn vị khác nhau.

## 6. GEODIST: đo khoảng cách giữa hai member

`GEODIST` trả khoảng cách địa lý giữa hai member đã tồn tại trong cùng một chỉ mục GEO:

```redis
GEODIST key member1 member2 [m|km|ft|mi]
```

Ví dụ từ bộ dữ liệu công khai trong tài liệu Redis:

```redis
GEOADD demo:geo:sicily 13.361389 38.115556 Palermo 15.087269 37.502669 Catania
GEODIST demo:geo:sicily Palermo Catania
GEODIST demo:geo:sicily Palermo Catania km
GEODIST demo:geo:sicily Palermo Catania mi
```

Đầu ra minh họa tương ứng:

```text
GEODIST ...                     -> "166274.1516" (m)
GEODIST ... km                  -> "166.2742"    (km)
GEODIST ... mi                  -> "103.3182"    (mi)
```

Số liệu có thể bị làm tròn khi hiển thị và phụ thuộc vào vị trí đã được mã hóa trong Redis. Khoảng cách được tính theo mô hình Trái Đất gần đúng hình cầu, không phải đo trên đường bộ; sai số địa lý của mô hình có thể đáng kể trong một số tình huống đòi độ chính xác chuyên biệt.

### 6.1. Nếu thiếu một trong hai member?

```redis
GEODIST demo:geo:sicily Palermo missing-city km
```

Kết quả là `nil` (null ở mức giao thức tương ứng), **không phải 0 km**. 0 là khoảng cách hợp lệ giữa hai vị trí trùng nhau hoặc rất gần nhau ở mức độ phân giải của dữ liệu; nhầm null với 0 có thể khiến ứng dụng coi “không có dữ liệu” là “địa điểm ngay cạnh”.

### 6.2. GEODIST không nhận tọa độ tùy ý

`GEODIST` yêu cầu **hai member** đã nằm trong cùng một key GEO. Nếu tâm truy vấn là tọa độ GPS của người dùng chưa được lưu thành member, nên dùng `GEOSEARCH ... FROMLONLAT ...` để tìm địa điểm trong vùng; khi cần tính khoảng cách một cách độc lập, có thể áp dụng công thức địa lý trong ứng dụng, hoặc thiết kế một cách quản lý dữ liệu phù hợp. Không cần tạo một member tạm cho mỗi lần truy vấn nếu `GEOSEARCH` đã đáp ứng yêu cầu.

## 7. GEOSEARCH: chọn vùng tròn hoặc hình chữ nhật

`GEOSEARCH` được hỗ trợ từ Redis 6.2 và là lựa chọn hiện đại thay cho `GEORADIUS`/`GEORADIUSBYMEMBER` đã bị đánh dấu không khuyến nghị trong Redis.

Cú pháp chính:

```redis
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius unit | BYBOX width height unit
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Các dòng trên chỉ để thể hiện cú pháp; khi chạy trong `redis-cli`, nhập cả lệnh trên một dòng hoặc dùng cách tiếp dòng hợp lệ của shell.

Phải chọn:

- **Một nguồn tâm:** `FROMMEMBER` hoặc `FROMLONLAT`.
- **Một hình dạng:** `BYRADIUS` hoặc `BYBOX`.

### 7.1. Tìm trong vòng tròn bằng BYRADIUS

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 5 km
```

Lệnh tìm những member nằm trong bán kính 5 km quanh kinh độ 106.700, vĩ độ 10.800. Vì **chưa có `ASC` hoặc `DESC`**, không nên giả định thứ tự trả về là gần trước hoặc xa trước.

Muốn biết khoảng cách và ưu tiên gần nhất:

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYRADIUS 5 km ASC WITHDIST
```

Khoảng cách trong `WITHDIST` được trả về theo **km**, đúng đơn vị đã dùng trong `BYRADIUS`.

### 7.2. Tìm quanh một member có sẵn

```redis
GEOSEARCH demo:geo:places FROMMEMBER center BYRADIUS 5 km ASC WITHDIST
```

Đây là cách tiện lợi khi tâm là một cửa hàng, kho hàng hoặc điểm dịch vụ đã nằm trong cùng Redis GEO key. Không cần truy vấn `GEOPOS` rồi truyền lại tọa độ vào một lệnh khác.

### 7.3. Tìm theo hộp giới hạn bằng BYBOX

```redis
GEOSEARCH demo:geo:places FROMLONLAT 106.700 10.800 BYBOX 5 3 km ASC WITHDIST
```

Lệnh trên tìm trong **vùng hình chữ nhật có chiều rộng 5 km và chiều cao 3 km** quanh tâm. Đừng hiểu nhầm đây là bán kính 5 km: `BYBOX` có vùng bao phủ khác `BYRADIUS`.

`BYBOX` hữu ích cho bài toán chọn vùng quanh khung bản đồ hoặc giới hạn không gian theo hai chiều; còn `BYRADIUS` phù hợp với yêu cầu “trong phạm vi tối đa N km quanh vị trí hiện tại”.

### 7.4. Mối quan hệ giữa hình dạng và khoảng cách trả về

Với `BYRADIUS`, các điểm kết quả nằm trong đường tròn theo khoảng cách trực tiếp tới tâm. Với `BYBOX`, một điểm ở góc hình chữ nhật có thể cách tâm **xa hơn một nửa chiều rộng hoặc một nửa chiều cao**. `WITHDIST` vẫn trả **khoảng cách từ tâm đến từng điểm**, theo đơn vị của truy vấn.

Do đó, không suy luận rằng `BYBOX 5 3 km` luôn trả các điểm trong bán kính 2,5 km. Hai cách lọc có ranh giới khác nhau.

## 8. Sắp xếp ASC và DESC: gần trước hay xa trước?

Redis có các tùy chọn:

- `ASC`: sắp xếp kết quả theo khoảng cách **tăng dần**, địa điểm gần tâm hơn xuất hiện trước.
- `DESC`: sắp xếp kết quả theo khoảng cách **giảm dần**, địa điểm xa hơn xuất hiện trước.
- **Không khai báo:** không có bảo đảm thứ tự theo khoảng cách; không dựa vào vị trí phần tử trong phản hồi để suy ra độ gần.

### 8.1. Ví dụ sắp xếp có kiểm soát

Chuẩn bị bộ dữ liệu với các điểm nằm cùng vĩ độ gần xích đạo:

```redis
DEL demo:geo:ranking
GEOADD demo:geo:ranking 0 0 center 0.01 0 east-1 0.03 0 east-3 0.20 0 far
```

Các tọa độ này được chọn chỉ để minh họa: `east-1` cách tâm khoảng 1,1 km, `east-3` khoảng 3,3 km, `far` khoảng 22 km.

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

Thứ tự kỳ vọng:

```text
1. center   — gần 0 km
2. east-1   — khoảng 1,1 km
3. east-3   — khoảng 3,3 km

far không nằm trong bán kính 5 km.
```

Nếu đổi thành `DESC`:

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km DESC WITHDIST
```

Thứ tự kỳ vọng đảo ngược: `east-3`, `east-1`, `center`.

### 8.2. Không nhầm ASC/DESC của GEOSEARCH với score ZSet

Redis lưu GEO bằng Sorted Set, nhưng **score nội bộ chứa geohash**, không chứa khoảng cách đến tâm hiện tại. Vì vậy:

```redis
ZRANGE demo:geo:ranking 0 -1 WITHSCORES
```

không tương đương với:

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

`ZRANGE` sắp theo geohash score; `GEOSEARCH ... ASC` sắp theo khoảng cách tới tâm đã chọn. Nếu mục tiêu là xếp hạng địa điểm gần nhất, dùng tùy chọn sắp xếp của `GEOSEARCH`.

### 8.3. Hai vị trí có khoảng cách bằng nhau

Trong thực tế, các địa điểm có thể có khoảng cách bằng nhau hoặc rất gần nhau sau khi tọa độ được làm tròn. Không nên kỳ vọng **thứ tự phụ** cố định của hai member bằng khoảng cách nếu Redis không cam kết quy tắc secondary sort phù hợp nghiệp vụ.

Nếu giao diện cần thứ tự ổn định khi khoảng cách bằng nhau, ứng dụng có thể áp dụng thêm tiêu chí như `storeId` hoặc `name` sau khi nhận kết quả, với chính sách tie-break rõ ràng. Tuy nhiên, nếu kết quả đã bị cắt bằng `COUNT`, việc sắp xếp thêm phía client **không làm xuất hiện những member đã bị loại trước đó**.

## 9. COUNT và ANY: giới hạn kết quả khác với chọn đúng N nơi gần nhất

Đây là phần thường gây hiểu lầm nhất trong hệ thống tìm kiếm địa điểm.

### 9.1. COUNT không kèm ANY

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 WITHDIST
```

Ý nghĩa: tìm các địa điểm trong bán kính 30 km, **sắp xếp gần trước**, trả tối đa 2 kết quả. Với bộ dữ liệu trên, kỳ vọng `center` và `east-1`.

Tùy chọn `ASC COUNT 2` thích hợp cho câu hỏi “hai địa điểm gần nhất trong vùng” khi ứng dụng cần xét toàn bộ ứng viên khớp để chọn theo khoảng cách. Tuy nhiên, Redis vẫn có thể cần kiểm tra nhiều ứng viên trong vùng lớn; `COUNT 2` **không bảo đảm truy vấn sẽ rẻ chỉ vì kết quả trả về ít**.

Nếu không có `ASC`, `COUNT` chỉ giới hạn số kết quả, không cung cấp thứ tự khoảng cách được bảo đảm. Muốn “gần nhất”, hãy nói rõ `ASC`.

### 9.2. COUNT n ANY

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 ANY WITHDIST
```

`ANY` cho phép Redis **dừng sớm khi đã tìm đủ số kết quả**, giảm khối lượng tìm kiếm trong nhiều trường hợp. Đánh đổi quan trọng: những kết quả được chọn **không nhất thiết là hai địa điểm gần nhất trên toàn bộ vùng**. Tài liệu Redis cũng lưu ý kết quả có thể không bảo đảm thứ tự mong đợi trong một số trường hợp kết hợp `ANY`.

Vì vậy:

- **Ưu tiên gần nhất chính xác theo phép đo Redis:** dùng `ASC COUNT n`, **không thêm `ANY`**.
- **Ưu tiên nhanh, chấp nhận các địa điểm phù hợp bất kỳ:** cân nhắc `COUNT n ANY`.
- **Cần xa nhất:** dùng `DESC COUNT n` không có `ANY` nếu thật sự muốn chọn theo khoảng cách xa nhất trong vùng.

Không dùng `ANY` cho những nghiệp vụ mà việc bỏ sót địa điểm gần hơn sẽ gây ảnh hưởng quan trọng, chẳng hạn chọn đối tác ứng cứu gần nhất theo quy tắc cứng.

### 9.3. So sánh quyết định

| Truy vấn | Bảo đảm về tiêu chí khoảng cách | Đánh đổi |
| --- | --- | --- |
| `BYRADIUS 5 km` | Lọc theo vùng, **không cam kết thứ tự** | Trả mọi member khớp |
| `BYRADIUS 5 km ASC` | Gần → xa | Có chi phí sắp xếp |
| `BYRADIUS 5 km DESC` | Xa → gần | Có chi phí sắp xếp |
| `BYRADIUS 5 km ASC COUNT 10` | Tối đa 10 member gần nhất trong các kết quả khớp | Có thể vẫn phải xét nhiều ứng viên |
| `BYRADIUS 5 km COUNT 10 ANY` | Tối đa 10 member khớp bất kỳ, không cam kết gần nhất | Có thể giảm công việc |
| `BYRADIUS 5 km ASC COUNT 10 ANY` | Có `ASC` nhưng **không dựa vào để cam kết top 10 gần nhất toàn vùng** | Ưu tiên ngừng tìm sớm |

`COUNT` không giống phân trang có `OFFSET`. `GEOSEARCH` không có tham số “trang số 2” theo thứ tự địa lý. Gửi lại một truy vấn với `COUNT` lớn hơn hoặc lọc kết quả phía client có thể dùng cho một số giao diện nhỏ, nhưng không tạo ra phân trang snapshot ổn định nếu vị trí và member thay đổi liên tục.

## 10. WITHDIST, WITHCOORD và WITHHASH: đọc đúng phản hồi

`GEOSEARCH` có thể trả những thông tin bổ sung:

| Tùy chọn | Nội dung thêm | Khi nào hữu ích |
| --- | --- | --- |
| `WITHDIST` | Khoảng cách tới tâm, theo đơn vị truy vấn | Hiển thị “cách 1,2 km”, kiểm tra sắp xếp |
| `WITHCOORD` | Kinh độ và vĩ độ của member | Hiển thị marker hoặc đối soát vị trí |
| `WITHHASH` | Số nguyên geohash 52 bit của member | Chẩn đoán cấu trúc vị trí, thường không cần trong UI |

Ví dụ:

```redis
GEOSEARCH demo:geo:sicily FROMLONLAT 15 37 BYRADIUS 200 km ASC WITHDIST WITHCOORD
```

Phản hồi chứa các bản ghi có member, khoảng cách và cặp tọa độ. Với dữ liệu `Palermo` và `Catania` ở phần trước, `Catania` gần tâm hơn nên đứng trước khi dùng `ASC`. Khoảng cách trả về xấp xỉ 56 km và 190 km tương ứng trong ví dụ của tài liệu Redis.

**Phải giải mã phản hồi dựa trên chính các tùy chọn đã yêu cầu.** Nếu không có tùy chọn `WITH*`, kết quả chỉ gồm tên member. Nếu thêm `WITHDIST`, `WITHCOORD` hoặc `WITHHASH`, mỗi item có thêm các trường trong một cấu trúc lồng. Đừng viết parser giả định mọi truy vấn đều trả một cấu trúc cố định.

### 10.1. Đơn vị của WITHDIST

```redis
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
GEOSEARCH demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5000 m ASC WITHDIST
```

Hai truy vấn nói về cùng một bán kính, nhưng khoảng cách ở phản hồi thứ nhất là **km**, ở phản hồi thứ hai là **m**. Đó không phải lỗi làm tròn: yêu cầu đã chọn đơn vị khác nhau. Với `BYBOX`, khoảng cách cũng theo đơn vị của hình dạng được chỉ định.

### 10.2. WITHHASH không phải khoảng cách

Giá trị `WITHHASH` là mã geohash nội bộ. Không được đem số này chia 1.000 để thành km, cũng không lấy chênh lệch của hai mã geohash để suy ra khoảng cách. Muốn khoảng cách:

- `GEODIST` giữa hai member có sẵn;
- `GEOSEARCH ... WITHDIST` đối với tâm và các địa điểm khớp;
- Công cụ địa lý khác khi yêu cầu nằm ngoài phạm vi Redis GEO.

## 11. GEOSEARCHSTORE và bẫy khi lưu kết quả có score

`GEOSEARCHSTORE` cho phép lưu danh sách kết quả vào một Sorted Set khác:

```redis
GEOSEARCHSTORE demo:geo:nearest demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3
```

Mặc định, score lưu vào đích vẫn là **geohash của vị trí**, nên đích tiếp tục chứa dữ liệu geospatial phù hợp.

Nếu thêm `STOREDIST`:

```redis
GEOSEARCHSTORE demo:geo:distance-ranking demo:geo:ranking FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3 STOREDIST
ZRANGE demo:geo:distance-ranking 0 -1 WITHSCORES
```

Thì score trong đích là **khoảng cách từ tâm theo đơn vị km**, thuận tiện cho `ZRANGE` xếp hạng theo khoảng cách đã lưu. Nhưng lúc đó score **không còn là mã vị trí geohash**; không được xem khóa `demo:geo:distance-ranking` như một chỉ mục GEO hợp lệ để tiếp tục tìm kiếm địa lý.

Hai cách lưu phục vụ mục tiêu khác nhau:

| Cách lưu | Score trong đích | Công dụng |
| --- | --- | --- |
| `GEOSEARCHSTORE` mặc định | Geohash của member | Chỉ mục vị trí phụ |
| `GEOSEARCHSTORE ... STOREDIST` | Khoảng cách tới tâm truy vấn | Bảng xếp hạng khoảng cách tại thời điểm lưu |

Tập kết quả được lưu là một **ảnh chụp tại lúc chạy lệnh**, không tự cập nhật khi member nguồn di chuyển. Nếu muốn dùng tiếp, cần quản lý làm mới, TTL và việc xóa khóa đích. Trong Redis Cluster, lệnh thao tác nhiều key như `GEOSEARCHSTORE` phải tuân thủ ràng buộc **cùng hash slot** của key nguồn và key đích.

## 12. Sai số, độ chính xác và trường hợp giáp ranh

### 12.1. Tọa độ được lượng tử hóa

Redis mã hóa vị trí thành geohash hữu hạn bit. Do đó:

```redis
GEOADD demo:geo:precision 106.70012345 10.80012345 test-point
GEOPOS demo:geo:precision test-point
```

Cặp số từ `GEOPOS` có thể **không trùng từng chữ số** với đầu vào. Đây là hệ quả của độ phân giải lưu trữ, không mặc nhiên là dữ liệu bị hỏng. Kiểm thử nên dùng sai số vị trí hợp lý và tránh so sánh chuỗi float.

### 12.2. Phép đo địa lý là gần đúng

Redis giả định Trái Đất là hình cầu. Hình dạng thực tế gần với ellipsoid và đường đi giao thông thường khác xa đường địa lý trực tiếp; với những ứng dụng đo đạc, hàng không, địa chính hoặc quy tắc pháp lý yêu cầu độ chính xác rất cao, Redis GEO **không thay thế được hệ thống GIS chuyên dụng**.

Nếu một địa điểm cách ranh giới tìm kiếm khoảng vài mét theo một nguồn dữ liệu khác, kết quả “nằm trong” hay “ngoài” vùng có thể bị ảnh hưởng bởi sai số đo vị trí đầu vào, cách mã hóa và mô hình khoảng cách. Cần xác định biên dung sai thích hợp hoặc kiểm tra lại bằng công cụ có độ chính xác phù hợp.

### 12.3. Tâm truy vấn và dữ liệu đang thay đổi

Một lần `GEOSEARCH` được Redis xử lý như một lệnh. Nhưng trong hệ thống có nhiều bước:

```text
1. GEOSEARCH tìm 10 cửa hàng gần nhất.
2. Đọc Hash chi tiết cửa hàng.
3. Kiểm tra giờ mở cửa và tồn kho.
4. Trả kết quả cho khách hàng.
```

Vị trí hoặc trạng thái cửa hàng có thể thay đổi giữa các bước. `GEOSEARCH` không tự cung cấp transaction bao gồm Hash, database, giờ mở cửa và các API bên ngoài. Khi độ chính xác nghiệp vụ quan trọng, cần xác định điều kiện nhất quán và cơ chế kiểm tra lại trước khi thực hiện quyết định.

## 13. Ví dụ Java với Spring Data Redis

Trong ứng dụng Java, nên quản lý **kinh độ/vĩ độ bằng các biến riêng có tên rõ**, tránh hoán đổi thứ tự khi chuyển từ DTO hoặc API bản đồ sang Redis.

Ví dụ dưới đây sử dụng `StringRedisTemplate`, `GeoOperations` và `GeoReference` của Spring Data Redis (các API `search` trên Redis 6.2 trở lên). Giả định ứng dụng đã cấu hình Redis connection factory và Redis client phù hợp.

```java
import java.util.Objects;
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.connection.RedisGeoCommands;
import org.springframework.data.redis.core.GeoOperations;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.domain.geo.GeoReference;

public final class NearbyStoreService {
    private final GeoOperations<String, String> geo;
    private final String key = "demo:geo:stores";

    public NearbyStoreService(StringRedisTemplate template) {
        this.geo = Objects.requireNonNull(template).opsForGeo();
    }

    public void save(String storeId, double lon, double lat) {
        validate(lon, lat);
        if (storeId == null || storeId.isBlank()) {
            throw new IllegalArgumentException("storeId required");
        }
        geo.add(key, new Point(lon, lat), storeId);
    }

    public void printNearest(double centerLon, double centerLat) {
        validate(centerLon, centerLat);

        RedisGeoCommands.GeoSearchCommandArgs options =
            RedisGeoCommands.GeoSearchCommandArgs
                .newGeoSearchArgs()
                .sortAscending()
                .limit(10)
                .includeDistance();

        GeoResults<RedisGeoCommands.GeoLocation<String>> results =
            geo.search(
                key,
                GeoReference.fromCoordinate(centerLon, centerLat),
                new Distance(5, Metrics.KILOMETERS),
                options
            );

        if (results == null) {
            return;
        }
        for (GeoResult<RedisGeoCommands.GeoLocation<String>> item
                : results) {
            System.out.println(item.getContent().getName()
                + " -> " + item.getDistance());
        }
    }

    private static void validate(double lon, double lat) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180.0 || lon > 180.0
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("Invalid Redis GEO coordinates");
        }
    }
}
```

Trong ví dụ:

1. `new Point(lon, lat)` sử dụng **kinh độ trước, vĩ độ sau**.
2. `GeoReference.fromCoordinate(centerLon, centerLat)` biểu diễn tâm truy vấn.
3. `new Distance(5, Metrics.KILOMETERS)` dùng bán kính 5 km.
4. `sortAscending()` yêu cầu sắp từ gần đến xa.
5. `limit(10)` giới hạn số kết quả, **không bật `ANY`**, phù hợp khi muốn các địa điểm gần nhất theo khoảng cách Redis.
6. `includeDistance()` cho phép ứng dụng hiển thị khoảng cách đã được Redis tính.

Cần kiểm tra phiên bản Spring Data Redis thực tế vì gói import, kiểu trả về và khả năng hỗ trợ GEO có thể khác nhau; nếu dùng Lettuce/Jedis trực tiếp, vẫn áp dụng cùng nguyên tắc đơn vị, thứ tự tọa độ và chính sách sắp xếp. Trong code production, quản lý Redis timeout, retry, connection pool, bảo mật kết nối và tình huống không có kết quả.

### 13.1. Đừng chuyển đơn vị hai lần

Nếu REST API nhận `radiusMeters = 5000`, có hai cách đúng:

```java
new Distance(5000, Metrics.METERS);
// hoặc:
new Distance(5, Metrics.KILOMETERS);
```

Không dùng `new Distance(5000, Metrics.KILOMETERS)` nếu yêu cầu thật là 5 km. Nên viết test xác nhận request 5.000 mét và request 5 kilômét biểu diễn bán kính như nhau.

### 13.2. Phân loại lỗi đầu vào và lỗi Redis

Khi validate sai tọa độ, trả lỗi ứng dụng rõ ràng, chẳng hạn HTTP 400 với thông tin field `longitude` hoặc `latitude`. Khi Redis timeout hoặc mất kết nối, **không** trả “không có cửa hàng gần đây” như một kết quả tìm kiếm hợp lệ: đó là lỗi hạ tầng hoặc kết quả chưa xác định, cần chính sách retry/fallback phù hợp.

Nếu một lệnh `GEOADD` bị timeout, Redis có thể đã nhận và ghi vị trí. Retry cùng member với cùng tọa độ thường cho trạng thái cuối giống nhau, nhưng cập nhật đến muộn có thể ghi đè vị trí mới nếu thiết bị vừa gửi tọa độ khác. Dữ liệu vị trí liên tục cần version/timestamp và quy tắc bỏ qua bản cập nhật cũ.

## 14. Kiểm thử khoảng cách và thứ tự

### 14.1. Bộ dữ liệu nhỏ, có khoảng cách rõ ràng

Dùng bộ dữ liệu quanh xích đạo để kiểm tra thứ tự:

```redis
DEL test:geo:order
GEOADD test:geo:order 0 0 center 0.01 0 near 0.03 0 middle 0.20 0 far
```

**Trường hợp 1 — bán kính 5 km:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km ASC WITHDIST
```

Kỳ vọng member `center`, `near`, `middle` theo thứ tự đó; `far` không nằm trong vùng. Các khoảng cách gần đúng tương ứng 0 km, 1,1 km và 3,3 km.

**Trường hợp 2 — DESC:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km DESC WITHDIST
```

Kỳ vọng `middle`, `near`, `center`.

**Trường hợp 3 — ASC COUNT 2:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 30 km ASC COUNT 2 WITHDIST
```

Kỳ vọng `center` và `near`.

**Trường hợp 4 — ANY:**

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 30 km COUNT 2 ANY
```

Chỉ nên kiểm tra tối đa 2 member, mỗi member thuộc vùng 30 km, **không bắt buộc** là hai member gần nhất.

### 14.2. Test đơn vị

So sánh các truy vấn:

```redis
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5 km ASC
GEOSEARCH test:geo:order FROMLONLAT 0 0 BYRADIUS 5000 m ASC
```

Với dữ liệu không thay đổi, hai kết quả nên có cùng member và thứ tự. Đừng so sánh trực tiếp khoảng cách `WITHDIST` nếu chưa quy đổi về cùng đơn vị.

### 14.3. Test giới hạn tọa độ

Các trường hợp cần bao phủ:

| Đầu vào | Kỳ vọng |
| --- | --- |
| `lon=0, lat=0` | Hợp lệ |
| `lon=-180, lat=0` | Hợp lệ |
| `lon=180, lat=0` | Hợp lệ |
| `lon=181, lat=10` | Từ chối |
| `lon=10, lat=90` | Từ chối |
| `lon=10, lat=-86` | Từ chối |
| `lon=NaN` hoặc `lat=Infinity` | Từ chối ở validation |
| `lon=106.7, lat=10.8` | Hợp lệ |

Với kiểm thử `GEOPOS` sau `GEOADD`, dùng **dung sai** thay vì so sánh số thực đúng tuyệt đối.

### 14.4. Test vùng tròn và vùng hộp

Chọn một điểm gần **góc** hình hộp nhưng ở ngoài đường tròn có bán kính tương ứng để xác nhận hai hình không trả cùng tập một cách ngẫu nhiên. Đừng kiểm tra chỉ bằng các điểm nằm đúng tâm: mọi hình có cùng tâm đều nhận những điểm đó nên không phân biệt được lỗi sử dụng `BYRADIUS` và `BYBOX`.

### 14.5. Test khi dữ liệu thay đổi

Giả sử `store:101` di chuyển gần hơn giữa hai lần `GEOSEARCH`. Kết quả ranking có thể thay đổi dù cả hai truy vấn đúng. Nếu cần kết quả **ổn định trong nhiều trang**, phải có thiết kế snapshot/version hoặc cố định tập ứng viên; `GEOSEARCH ASC COUNT n` không tự tạo cơ chế phân trang nhất quán.

## 15. Hiệu năng, Redis Cluster và vận hành

### 15.1. Giới hạn số lượng kết quả không đồng nghĩa giới hạn chi phí tìm kiếm

Redis sử dụng vùng hộp giới hạn để lấy các ứng viên rồi lọc theo hình truy vấn. Với một bán kính rất lớn trong tập dữ liệu dày đặc, số ứng viên cần kiểm tra có thể cao. Lệnh `GEOSEARCH` có độ phức tạp phụ thuộc số phần tử trong vùng ứng viên và vùng thực tế, chứ không phải `O(1)`.

| Quyết định | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| Giới hạn bán kính tối đa ở API | Ngăn truy vấn toàn thành phố/quốc gia ngoài dự kiến | Cần phù hợp sản phẩm |
| `ASC COUNT n` | Trả kết quả gần nhất theo Redis | Có thể phải xét/sắp xếp nhiều ứng viên |
| `COUNT n ANY` | Có thể dừng sớm và giảm tải | Không bảo đảm top n gần nhất |
| Phân vùng địa điểm theo tenant/khu vực | Giảm dữ liệu mỗi key | Truy vấn xuyên vùng phức tạp |
| Cache một số truy vấn phổ biến | Giảm tính toán lặp | Vị trí thay đổi làm cache cũ |

Đừng truyền bán kính khổng lồ hoặc `COUNT` không giới hạn từ input người dùng mà không kiểm soát. Nên đặt ngưỡng, theo dõi latency và giới hạn lưu lượng trên những truy vấn có khả năng tiêu tốn nhiều CPU.

### 15.2. Redis Cluster lưu cả tập GEO dưới một key

Redis GEO dùng Sorted Set nên **toàn bộ một chỉ mục GEO một key** thuộc một hash slot/node trong Redis Cluster. Redis không tự rải các member của một key trên nhiều shard. Nếu số truy vấn hoặc cập nhật vị trí quá cao, một key lớn có thể thành điểm nóng.

Các cách xử lý gồm chia theo khu vực/tenant và hợp nhất kết quả ở ứng dụng, nhưng khi cần top-K **toàn cục**, việc chỉ lấy top-K của một vùng rồi bỏ qua các vùng bên cạnh có thể gây sai lệch. Phải thiết kế thuật toán hợp nhất và xử lý ranh giới phân vùng.

### 15.3. TTL và vòng đời member

`EXPIRE geo:key 3600` đặt TTL cho **toàn bộ chỉ mục GEO**, không đặt TTL riêng cho mỗi địa điểm. Sau khi key hết hạn, `GEOSEARCH` không còn dữ liệu từ key đó. Nếu mỗi xe giao hàng hoặc thiết bị GPS có tuổi thọ cập nhật riêng, Redis GEO không tự biết member nào đã “offline”; cần lưu timestamp trạng thái ở Hash/Sorted Set khác hoặc một cơ chế expiry riêng.

`ZREM geo:key member` có thể xóa một địa điểm khỏi Sorted Set GEO. Khi thay đổi vị trí bằng `GEOADD` trên key đang tồn tại, TTL ở cấp key thường tiếp tục tồn tại; không nên cho rằng cập nhật tọa độ tự gia hạn thời gian sống của cả chỉ mục.

### 15.4. Quan sát và chẩn đoán

Các số liệu nên theo dõi:

- Lỗi nhập tọa độ ngoài miền và tỷ lệ kinh độ/vĩ độ bị đảo trong dữ liệu nguồn.
- Độ trễ `GEOSEARCH` theo bán kính, `COUNT`, `ANY` và kích thước key.
- Tỷ lệ truy vấn không trả kết quả, phân biệt với Redis timeout/lỗi kết nối.
- Mức chênh lệch giữa khoảng cách Redis và khoảng cách tuyến đường (nếu sản phẩm hiển thị cả hai).
- Số member mỗi GEO key, tần suất cập nhật vị trí và hotspot trong Cluster.
- Tần suất đọc lại địa điểm đã lỗi thời hoặc đã thay đổi vị trí.

Không ghi vị trí GPS cá nhân hoặc lịch sử di chuyển nhạy cảm vào log không kiểm soát. Khi theo dõi chỉ số, tránh dùng tọa độ hoặc ID thiết bị riêng lẻ làm metric label có cardinality quá lớn.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `GEOADD key latitude longitude member` | Đảo tọa độ; đặt sai vị trí hoặc lỗi ngoài miền | Luôn `longitude latitude` |
| Cho phép vĩ độ ±90° | Redis từ chối vùng sát cực | Giới hạn ±85.05112878° |
| Cho rằng longitude âm/latitude âm là không hợp lệ | Loại bỏ nửa thế giới | Kiểm tra đúng miền âm/dương |
| Gọi `GEODIST` không có unit rồi hiểu là km | Sai hệ số 1.000 | Mặc định là mét |
| Dùng `BYRADIUS 5000 km` khi muốn 5 km | Truy vấn vùng quá lớn | Chuẩn hóa đơn vị trước khi gửi |
| Dùng `WITHDIST` nhưng quên đơn vị của truy vấn | Hiển thị sai khoảng cách | Giữ unit cùng dữ liệu kết quả |
| Cho rằng `GEOSEARCH` mặc định trả gần nhất trước | Hiển thị sai thứ tự | Khai báo `ASC` |
| Dùng `ASC COUNT 10 ANY` để cam kết top 10 gần nhất | Bỏ sót địa điểm gần hơn | Bỏ `ANY` khi cần top gần nhất |
| Sắp theo `ZRANGE` geohash score để tìm gần nhất | Kết quả không xếp theo khoảng cách tới tâm | Dùng `GEOSEARCH ... ASC` |
| Dùng `GEOSEARCHSTORE ... STOREDIST` rồi tiếp tục `GEOSEARCH` trên đích | Score không còn là tọa độ mã hóa | Chỉ dùng đích STOREDIST để xếp hạng khoảng cách |
| So sánh `GEOPOS` với input bằng equality tuyệt đối | Test sai do lượng tử hóa | Dùng sai số chấp nhận |
| Diễn giải km đường chim bay là km lái xe | Ước tính tuyến đường sai | Dùng dịch vụ định tuyến |
| Cho rằng `COUNT` cung cấp phân trang ổn định | Trùng/thiếu khi dữ liệu thay đổi | Dùng snapshot/version hoặc pagination riêng |
| Gán TTL cho GEO key rồi nghĩ từng member tự hết hạn | Thiết bị offline vẫn xuất hiện hoặc cả tập hết hạn | Quản lý freshness từng member |

## 17. Bài tập thực hành

### Bài 1 — Thứ tự tọa độ

Ứng dụng nhận `latitude=10.800` và `longitude=106.700`. Viết lệnh để thêm member `store:1`.

**Đáp án:**

```redis
GEOADD exam:geo 106.700 10.800 store:1
```

### Bài 2 — Giới hạn vĩ độ

Tọa độ `longitude=30, latitude=89` có hợp lệ trong Redis GEO không?

**Đáp án:** Không, vì `89°` vượt giới hạn vĩ độ `85.05112878°`. Vùng địa lý vẫn tồn tại trên Trái Đất nhưng không nằm trong miền chỉ mục GEO được Redis hỗ trợ.

### Bài 3 — Đổi đơn vị

Người dùng muốn tìm tất cả điểm trong phạm vi 2,5 km. Nếu dùng đơn vị mét, truyền bán kính bao nhiêu?

**Đáp án:** `2500 m`.

```redis
GEOSEARCH exam:geo FROMLONLAT 106.7 10.8 BYRADIUS 2500 m ASC
```

### Bài 4 — Mặc định của GEODIST

`GEODIST key A B` trả `"1800.0000"`. Khoảng cách là 1.800 km hay 1,8 km?

**Đáp án:** 1.800 mét = 1,8 km vì `GEODIST` mặc định dùng `m`.

### Bài 5 — Chọn top-K gần nhất

Ứng dụng cần trả đúng tối đa ba điểm gần nhất **trong bán kính 5 km**. Hai câu lệnh nào dưới đây phù hợp hơn?

```redis
GEOSEARCH key FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3
GEOSEARCH key FROMLONLAT 0 0 BYRADIUS 5 km ASC COUNT 3 ANY
```

**Đáp án:** Lệnh đầu phù hợp hơn vì không bật `ANY`, nên mục tiêu chọn các điểm gần nhất không bị đánh đổi cho cơ chế dừng tìm sớm.

### Bài 6 — COUNT và thứ tự

Một truy vấn `GEOSEARCH ... BYRADIUS 10 km COUNT 10` trả 10 member. Có thể khẳng định đó là 10 địa điểm gần nhất không?

**Đáp án:** Không, vì lệnh chưa có `ASC` để yêu cầu sắp xếp theo khoảng cách.

### Bài 7 — So sánh BYBOX và BYRADIUS

Truy vấn hình chữ nhật `BYBOX 4 4 km` có tương đương vòng tròn `BYRADIUS 2 km` không?

**Đáp án:** Không. Hình vuông rộng/cao 4 km có các góc cách tâm hơn 2 km, còn đường tròn bán kính 2 km chỉ chứa điểm cách tâm tối đa 2 km theo phép đo tương ứng.

### Bài 8 — Redis GEO và tuyến đường thực tế

Redis trả hai cửa hàng cách người dùng lần lượt 1,5 km và 2,0 km. Có thể kết luận cửa hàng thứ nhất có thời gian lái xe ngắn hơn?

**Đáp án:** Không. Khoảng cách GEO không xét đường giao thông, cầu, tắc đường hoặc đường một chiều.

### Bài 9 — Lưu kết quả khoảng cách

Vì sao sau `GEOSEARCHSTORE dest src ... STOREDIST` không nên dùng `GEOSEARCH dest ...` như chỉ mục vị trí?

**Đáp án:** `STOREDIST` thay score geohash bằng khoảng cách đến tâm; dữ liệu trong `dest` không còn giữ định dạng score tọa độ cần cho tìm kiếm GEO.

### Bài 10 — Vị trí cập nhật liên tục

Thiết bị gửi vị trí t1, mạng chậm rồi gửi t2; request t1 đến Redis sau t2. Chỉ gọi `GEOADD` có bảo đảm giữ tọa độ mới nhất không?

**Đáp án:** Không. `GEOADD` cập nhật member theo thứ tự lệnh đến Redis, không tự phân biệt t1/t2 là thời gian GPS. Cần timestamp/version và logic chỉ chấp nhận cập nhật mới hơn, đồng thời xét tính nguyên tử của các bước kiểm tra–ghi.

## 18. Checklist trước khi sử dụng Redis GEO trong production

- [ ] Đã thống nhất hợp đồng dữ liệu `(longitude, latitude)`, tính theo **độ**.
- [ ] Đã kiểm tra `-180 ≤ longitude ≤ 180` và `-85.05112878 ≤ latitude ≤ 85.05112878`.
- [ ] Đã từ chối dữ liệu NaN/Infinity và kiểm tra cặp tọa độ bị đảo.
- [ ] Đã đặt đơn vị có tên rõ trong DTO/API, không nhầm m với km hoặc ft với mi.
- [ ] Đã nhớ `GEODIST` mặc định trả mét, còn `GEOSEARCH` yêu cầu unit cho vùng truy vấn.
- [ ] Khi cần kết quả gần nhất, dùng `ASC COUNT n` và kiểm soát việc có dùng `ANY` hay không.
- [ ] Không kỳ vọng thứ tự có nghĩa nếu thiếu `ASC`/`DESC`.
- [ ] Đã biết `WITHDIST` theo unit truy vấn và `WITHHASH` là mã vị trí, không phải khoảng cách.
- [ ] Đã kiểm thử trường hợp hai member cùng khoảng cách và các điểm sát ranh giới.
- [ ] Đã chấp nhận sai số địa lý/lượng tử hóa và không dùng Redis GEO thay thế thuật toán định tuyến.
- [ ] Đã có chiến lược với dữ liệu di chuyển, GPS lỗi thời, TTL member, failover và retry.
- [ ] Đã đo độ trễ, giới hạn bán kính/COUNT, kiểm soát hot key trong Redis Cluster.
- [ ] Đã xử lý riêng lỗi kết nối Redis với kết quả truy vấn rỗng hợp lệ.

**Kết luận:** Redis GEO giúp tìm địa điểm theo tọa độ nhanh chóng, nhưng tính đúng đắn nằm ở ba yếu tố: **dùng đúng đơn vị**, **tôn trọng giới hạn kinh độ/vĩ độ**, và **chọn sắp xếp/giới hạn kết quả phù hợp mục tiêu**. `GEODIST` mặc định dùng mét; `GEOSEARCH` yêu cầu đơn vị và chỉ sắp gần–xa khi được yêu cầu. `ASC COUNT n` phù hợp khi cần gần nhất theo phép đo Redis; `COUNT n ANY` phù hợp khi chấp nhận ưu tiên tốc độ thay vì top-K chính xác. Những quyết định này cần được kiểm thử cùng với dữ liệu cập nhật, sai số vị trí và yêu cầu vận hành.

## Tài liệu tham khảo

- [Redis — GEOADD: thứ tự tọa độ và giới hạn hợp lệ](https://redis.io/docs/latest/commands/geoadd/)
- [Redis — GEODIST: đơn vị và công thức khoảng cách](https://redis.io/docs/latest/commands/geodist/)
- [Redis — GEOSEARCH: BYRADIUS/BYBOX, ASC/DESC và COUNT ANY](https://redis.io/docs/latest/commands/geosearch/)
- [Redis — GEOSEARCHSTORE: ý nghĩa STOREDIST](https://redis.io/docs/latest/commands/geosearchstore/)
- [Spring Data Redis — GeoOperations](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/core/GeoOperations.html)
