# Giới hạn truy vấn địa lý và khi cần hệ thống chuyên dụng

> **Chương:** Dữ liệu địa lý  
> **Phạm vi:** Redis Open Source Geospatial dựa trên Sorted Set; đánh giá tính phù hợp, giới hạn hình học và truy vấn, hiệu năng theo mật độ điểm, Redis Cluster, lưu bền và tích hợp Java. Bài học tập trung vào **quyết định kiến trúc** khi dùng Redis GEO hoặc hệ thống địa lý chuyên dụng.

Redis cung cấp các lệnh `GEOADD`, `GEOSEARCH`, `GEODIST`, `GEOPOS`, `GEOHASH` để lưu tọa độ và truy vấn các **điểm địa lý** gần một tâm hoặc nằm trong một hình đơn giản. Chúng phù hợp cho tình huống “tìm cửa hàng gần người dùng”, “kiểm tra điểm giao hàng có nằm trong bán kính phục vụ không” hoặc tạo một **chỉ mục địa lý tốc độ cao** bên cạnh dữ liệu nghiệp vụ.

Nhưng địa lý thực tế không chỉ có tọa độ điểm và khoảng cách đường chim bay. Hệ thống bản đồ còn phải trả lời những câu hỏi như: “Điểm có thực sự nằm trong đa giác địa giới hành chính không?”, “Tài xế có thể đi đến đây theo đường nào?”, “Tuyến xe nào cắt vùng cấm?”, “Kết quả gần nhất theo thời gian lái xe là gì?”, “Dữ liệu trên Trái Đất có bao nhiêu hệ tọa độ?”. Đây là lúc cần phân biệt Redis GEO với **cơ sở dữ liệu không gian** và **hệ thống định tuyến**.

**Mục tiêu học tập:**

- Mô tả Redis GEO lưu điểm dưới dạng Sorted Set mã hóa vị trí, không phải một GIS đầy đủ.
- Sử dụng `GEOADD`, `GEOSEARCH`, `GEODIST` và kết quả trả về đúng ngữ nghĩa, nhận diện các giới hạn tọa độ.
- Giải thích vì sao bán kính, hộp địa lý, `COUNT`, `ANY` và mật độ dữ liệu ảnh hưởng chất lượng và độ trễ truy vấn.
- Nhận biết các trường hợp Redis không đáp ứng: polygon chính xác, topology, spatial join, đường đi, bản đồ 3D, phép chiếu hoặc dữ liệu không gian phức tạp.
- Quyết định khi nào dùng Redis đơn lẻ, khi nào kết hợp PostgreSQL/PostGIS, OpenSearch/Elasticsearch hoặc routing engine.
- Thiết kế partition/namespace, cập nhật vị trí, TTL, geo index và consistency khi kết hợp nguồn dữ liệu khác.
- Xác định chỉ số đo, chiến lược benchmark, quy trình chuyển đổi và ví dụ Java Jedis có kiểm soát.

## 1. Redis GEO giải quyết bài toán nào?

Trong Redis, dữ liệu địa lý cơ bản gồm:

```text
Tên key chỉ mục GEO: geo:stores:tenant42

member = "store:101"    longitude = 106.7000    latitude = 10.7700
member = "store:102"    longitude = 106.7050    latitude = 10.7760
member = "store:103"    longitude = 106.7160    latitude = 10.7840
```

Một **member** đại diện cho một điểm trong cùng chỉ mục. Redis mã hóa tọa độ thành score của Sorted Set và sử dụng cấu trúc này để tìm ứng viên theo khu vực.

Redis GEO trả lời khá trực tiếp:

1. Có các điểm nào trong bán kính 2 km quanh một tọa độ?
2. Có các điểm nào trong hình hộp rộng 4 km, cao 3 km quanh tâm?
3. Khoảng cách địa lý gần đúng giữa hai member đã lưu là bao nhiêu?
4. Tọa độ đang lưu cho một member là gì?
5. Các điểm gần tâm nhất trong một vùng đơn giản là điểm nào, theo khoảng cách địa lý?

Redis GEO **không lưu sẵn** tuyến đường, ranh giới hành chính, kết cấu đường phố, vùng cấm, tình trạng giao thông hoặc danh sách điểm của một polygon. Không thể lấy một bán kính Redis làm bằng chứng rằng một người giao hàng đi được đến mọi vị trí trong bán kính đó.

### 1.1. Những thao tác thường dùng

| Lệnh | Trách nhiệm | Ghi chú |
| --- | --- | --- |
| `GEOADD` | Ghi tọa độ của member | Tạo mới hoặc cập nhật vị trí; cùng key là một Sorted Set |
| `GEOSEARCH` | Tìm member trong hình tròn hoặc hộp | Từ tâm là tọa độ hoặc member đã lưu |
| `GEOSEARCHSTORE` | Ghi kết quả truy vấn GEO sang key đích | Key kết quả cần quản lý vòng đời/kiểu score |
| `GEODIST` | Khoảng cách địa lý giữa hai member | Không phải quãng đường lái xe |
| `GEOPOS` | Lấy tọa độ member | Có thể có chênh lệch nhỏ do mã hóa |
| `GEOHASH` | Trả chuỗi geohash Redis cho member | Không giả định tương thích 1:1 với mọi geohash ngoài Redis |
| `ZREM` | Loại member khỏi chỉ mục | GEO dùng Sorted Set nên có các thao tác ZSET tương thích |
| `ZCARD` | Đếm số member của chỉ mục | Độ lớn index không phải số điểm đang sẵn sàng phục vụ |

Các ví dụ dưới đây dùng Redis 6.2+ cho `GEOSEARCH`. Những lệnh cũ `GEORADIUS` và `GEORADIUSBYMEMBER` đã được thay bằng API hiện đại `GEOSEARCH` cho nhiều use case; khi nâng cấp hệ thống cần kiểm tra phiên bản server và client.

## 2. Cách Redis lưu dữ liệu GEO ảnh hưởng đến giới hạn

Redis GEO được tổ chức trên **Sorted Set**. Member là một định danh chuỗi; score chứa vị trí đã lượng tử hóa/mã hóa theo geohash. Từ cách tổ chức này phát sinh những tính chất:

- **Mỗi member có một vị trí tại một thời điểm** trong một geo key. Gọi `GEOADD` lại cho cùng member sẽ cập nhật tọa độ, không tạo bản sao lịch sử.
- **Một key GEO nằm trên một Redis node/slot** trong Cluster. Member trong cùng chỉ mục không tự phân tán theo từng vùng địa lý sang nhiều node.
- **Tìm kiếm dựa trên chỉ mục địa lý đã mã hóa**, có giai đoạn lấy ứng viên trong vùng bao rồi lọc theo hình yêu cầu. Vì vậy độ trễ phụ thuộc không chỉ số lượng kết quả cuối mà cả mật độ ứng viên cần xét.
- **Độ chính xác tọa độ có giới hạn** do cách mã hóa; vị trí trả từ `GEOPOS` có thể hơi khác tọa độ nhập. Không nên dùng làm nguồn lưu trữ phép đo địa chính xác tuyệt đối.
- **Dữ liệu chỉ là điểm.** Redis không mô hình hóa polygon/line/đường, các quan hệ topology hay nhiều hệ tọa độ theo cách GIS chuyên dụng.

### 2.1. Giới hạn longitude và latitude

Theo phạm vi tọa độ Redis GEO thông dụng:

| Thành phần | Miền hợp lệ |
| --- | --- |
| Longitude / kinh độ | `-180` đến `180` độ |
| Latitude / vĩ độ | Xấp xỉ `-85.05112878` đến `85.05112878` độ |
| Thứ tự truyền vào `GEOADD` | **longitude rồi latitude** |
| Thứ tự dùng với `FROMLONLAT` | **longitude rồi latitude** |

Giới hạn vĩ độ không bao phủ trực tiếp hai vùng rất gần cực Bắc/cực Nam. Đây không phải hệ thống địa lý hỗ trợ mọi điểm trên địa cầu theo mọi hệ quy chiếu.

Trong thực hành, lỗi phổ biến là đảo thứ tự latitude/longitude. Với một tọa độ có cả hai số đều thuộc miền hợp lệ, Redis có thể **chấp nhận** nhưng lưu điểm sai xa vị trí thực tế; đây là lỗi nguy hiểm hơn trường hợp server báo sai tham số.

### 2.2. Ví dụ nhập dữ liệu demo

Toàn bộ tọa độ sau chỉ là **dữ liệu giả lập để học**, không đại diện địa chỉ chính xác của cửa hàng có thật:

```redis
GEOADD lab:geo:006:stores 106.7000 10.7700 store:101
GEOADD lab:geo:006:stores 106.7050 10.7760 store:102
GEOADD lab:geo:006:stores 106.7160 10.7840 store:103
ZCARD lab:geo:006:stores
GEOPOS lab:geo:006:stores store:101 store:102
```

Với key mới, ba lần thêm sẽ tạo ba member; `ZCARD` trả `3`. Đừng kiểm tra `GEOPOS` bằng so sánh chuỗi tọa độ chính xác tuyệt đối: do lượng tử hóa, kết quả có thể khác chữ số thập phân cuối.

```redis
GEOADD lab:geo:006:stores 106.7110 10.7790 store:102
GEOPOS lab:geo:006:stores store:102
ZCARD lab:geo:006:stores
```

Sau lần cập nhật, `store:102` chỉ còn **một** vị trí (tọa độ mới), `ZCARD` vẫn bằng `3`. Nếu cần lịch sử di chuyển, Redis GEO riêng lẻ không giữ các bản ghi cũ.

## 3. GEOSEARCH: hình tròn, hình hộp và tâm tìm kiếm

Cú pháp chính:

```redis
GEOSEARCH key
  FROMMEMBER member | FROMLONLAT longitude latitude
  BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI
  [ASC | DESC] [COUNT count [ANY]]
  [WITHCOORD] [WITHDIST] [WITHHASH]
```

Trong Redis CLI, nhập cú pháp trên **một dòng**. Hai dạng tâm là:

- `FROMMEMBER member`: lấy tâm từ tọa độ của một member đã được lưu trong cùng geo key.
- `FROMLONLAT longitude latitude`: lấy tâm từ cặp tọa độ cung cấp khi truy vấn.

Hai dạng vùng:

- `BYRADIUS radius unit`: vùng tròn quanh tâm, đơn vị `M`, `KM`, `FT` hoặc `MI`.
- `BYBOX width height unit`: vùng hộp chữ nhật định hướng theo trục kinh/vĩ độ địa lý của cách tìm Redis, dùng kích thước theo đơn vị đã chọn; **không phải polygon tùy ý**.

Ví dụ tìm các member trong bán kính 2 km quanh tâm giả lập:

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM
```

Ví dụ lấy tọa độ và khoảng cách:

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM ASC WITHDIST WITHCOORD
```

Với `WITHDIST`, khoảng cách hiển thị theo đơn vị của vùng tìm. `WITHCOORD` bổ sung tọa độ được Redis lưu. Khi không yêu cầu các phần bổ sung, kết quả thông thường là member ID; ứng dụng có thể dùng ID để đọc thông tin từ hệ thống khác.

### 3.1. ASC và DESC khác gì về ý nghĩa?

- `ASC`: sắp xếp theo khoảng cách từ tâm **tăng dần** trong tập ứng viên phù hợp.
- `DESC`: sắp xếp theo khoảng cách **giảm dần**.
- Không yêu cầu sắp xếp: không nên dựa vào thứ tự trả về để xác định “điểm gần nhất”.

Ngay cả với `ASC`, ý nghĩa “gần nhất” vẫn là **gần nhất theo khoảng cách địa lý** do Redis tính, không phải thời gian lái xe, số lần chuyển phương tiện, chi phí vận chuyển hay khả năng thực sự tới nơi.

### 3.2. GEOSEARCHSTORE để materialize kết quả

Có thể lưu kết quả vào một Sorted Set khác:

```redis
GEOSEARCHSTORE lab:geo:006:nearby lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM
ZCARD lab:geo:006:nearby
```

Tùy chọn `STOREDIST` làm score của các member trong key đích trở thành **khoảng cách** theo đơn vị truy vấn, thay vì giá trị mã hóa tọa độ. Nếu bật `STOREDIST`, không được coi key kết quả là một **geo index đầy đủ** để tiếp tục gọi mọi lệnh GEO như trên source.

```redis
GEOSEARCHSTORE lab:geo:006:distance-scores lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM STOREDIST
ZRANGE lab:geo:006:distance-scores 0 -1 WITHSCORES
```

Các key materialized result cần có TTL/retention riêng; tạo hàng nghìn kết quả tạm mà không dọn có thể làm tăng bộ nhớ.

Trong Redis Cluster, `GEOSEARCHSTORE` có cả source và destination: phải kiểm tra ràng buộc **hash slot** cho nhiều key. Không mặc định gọi được giữa hai slot.

## 4. Khoảng cách địa lý không phải tuyến đường

`GEODIST` trả khoảng cách địa lý giữa hai member trên bề mặt Trái Đất, theo mô hình tính khoảng cách gần đúng Redis sử dụng:

```redis
GEODIST lab:geo:006:stores store:101 store:102 KM
```

Đây là **khoảng cách bề mặt gần nhất kiểu đường chim bay**, không phải tuyến đi theo mạng đường phố. Trong thực tế, hai cửa hàng cách nhau 700 mét qua sông có thể cần đi đường vòng nhiều kilomet hoặc mất rất lâu vào giờ cao điểm.

| Câu hỏi nghiệp vụ | Redis GEO trả lời? | Điều còn thiếu |
| --- | --- | --- |
| Hai điểm cách nhau bao xa về mặt địa lý? | Có, xấp xỉ bằng `GEODIST` | Không có lộ trình trên đường |
| Điểm nào nằm trong bán kính 3 km? | Có, với `GEOSEARCH BYRADIUS` | Không xét vật cản, cổng vào hay đường một chiều |
| Cửa hàng nào mất ít thời gian lái xe nhất? | Không trực tiếp | Routing graph, tốc độ đường, traffic |
| Giao hàng được trong 15 phút từ kho nào? | Không trực tiếp | Thời gian chuẩn bị, đường đi, năng lực tài xế |
| Vùng đường đi dưới 10 phút (isochrone) là polygon nào? | Không | Routing engine/isochrone service |
| Tuyến xe có đi qua một vùng cấm không? | Không trực tiếp | Line/polygon geometry và spatial intersection |

Một hệ thống tìm địa điểm có thể dùng Redis GEO làm **bộ lọc ứng viên ban đầu**, rồi gọi dịch vụ định tuyến để tính quãng đường/thời gian thực cho số ít ứng viên.

```mermaid
flowchart TD
    A[Tọa độ người dùng] --> B[GEOSEARCH bán kính tương đối rộng]
    B --> C[Danh sách ứng viên gần về địa lý]
    C --> D[Kiểm tra trạng thái và bộ lọc nghiệp vụ]
    D --> E[Routing engine tính khoảng cách hoặc ETA]
    E --> F[Sắp xếp theo ETA, SLA, điều kiện giao hàng]
    F --> G[Trả kết quả]
```

Không được suy ra “cửa hàng gần nhất Redis = cửa hàng đến nhanh nhất” nếu bài toán đòi hỏi tuyến đường.

## 5. Giới hạn về hình học và hệ tọa độ

### 5.1. Redis GEO làm việc chủ yếu với point

Redis GEO không có cấu trúc native để lưu một **Polygon** gồm nhiều đỉnh, các lỗ bên trong polygon, **MultiPolygon**, đường **LineString**, vùng đệm (buffer), hình học 3D hay quan hệ chứa/chạm/cắt theo chuẩn GIS.

Ví dụ vùng giao hàng theo phường không phải hình tròn:

```text
        ┌──────────────┐
        │   Vùng được  │
   ┌────┘  phục vụ     └──┐
   │                      │
   └─────────┐      ┌─────┘
             └──────┘
```

Một `BYRADIUS` bao lấy vùng có thể chứa nhiều điểm **ngoài** ranh giới thực. Một `BYBOX` cũng không tương đương truy vấn “point nằm trong polygon”.

Đối với polygon nghiệp vụ quan trọng, nên lưu geometry tại hệ thống hỗ trợ **point-in-polygon** và index không gian, ví dụ PostGIS `ST_Contains`/`ST_Covers` theo đúng semantics đường biên. Chỉ dùng Redis GEO như bước lọc thô nếu cần và kiểm tra chính xác ở bước sau.

### 5.2. Đường biên polygon có ý nghĩa riêng

Trong PostGIS, các predicate có khác biệt ngữ nghĩa trên đường biên. Ví dụ `ST_Contains` và `ST_Covers` không nên dùng thay thế nhau vô điều kiện: nếu vị trí rơi đúng trên biên, kết quả có thể khác. Redis GEO không cho chọn kiểu quan hệ topology này.

Với khu vực được phân quyền hoặc thu phí theo địa giới, **một mét sai lệch** có thể gây lỗi nghiệp vụ. Cần lựa chọn hệ tọa độ, độ chính xác vị trí, phép thử đường biên và chính sách xử lý sai số ở tầng GIS chuyên dụng.

### 5.3. Hệ tọa độ, phép chiếu, độ cao

Redis GEO xử lý dữ liệu longitude/latitude trong miền hỗ trợ và không cung cấp cơ chế tổng quát để khai báo/biến đổi nhiều hệ tọa độ như EPSG:4326, hệ tọa độ phẳng địa phương, tọa độ trắc địa, độ cao hoặc hệ tọa độ 3D.

Các hệ thống GIS chuyên dụng có thể hỗ trợ:

- Geometry/geography kèm SRID và chuyển đổi tọa độ.
- Khoảng cách/diện tích theo hệ phù hợp, chú ý đơn vị và độ méo phép chiếu.
- Point, MultiPoint, LineString, Polygon, MultiPolygon và các tập hình học.
- Spatial index cho dữ liệu nhiều chiều và toán tử quan hệ không gian.
- Chồng lớp, clipping, intersection, buffer, polygon subdivision, spatial join.

**Không** lưu nhầm tọa độ mét của một hệ chiếu địa phương vào `GEOADD` như thể chúng là longitude/latitude. Phải chuyển đổi ở nơi có thư viện/procedure phù hợp trước.

### 5.4. Vùng cực, đường đổi ngày và biên toàn cầu

Redis giới hạn vĩ độ xấp xỉ ±85.05112878°, nên không phù hợp để biểu diễn mọi vị trí sát hai cực. Với khu vực cắt qua kinh tuyến ±180° (đường đổi ngày), truy vấn vùng rộng có thể cần cách diễn giải và xử lý ranh giới chuyên biệt; không tự mặc định một hộp đơn giản trả đúng mọi điểm hai phía.

Nếu ứng dụng địa lý trên toàn cầu có yêu cầu chính xác cao tại cực, qua đường đổi ngày hoặc ở khoảng cách lớn, hãy xác minh bằng bộ test không gian và xem xét GIS chuyên dụng.

## 6. Giới hạn hiệu năng: mật độ điểm quan trọng hơn số kết quả

Một hiểu lầm thường gặp là “chỉ yêu cầu `COUNT 10` thì Redis chỉ cần đọc đúng 10 điểm”. Không phải mọi trường hợp như vậy.

Redis dùng vùng bao của hình truy vấn để lấy ứng viên, sau đó kiểm tra khoảng cách/điều kiện. Một vùng trung tâm đông đúc có thể chứa rất nhiều điểm ứng viên dù chỉ lấy 10 kết quả cuối.

### 6.1. Cách nhìn theo candidate set

```text
Các điểm trong GEO index:          1.000.000
Ứng viên trong vùng bao truy vấn:    150.000
Điểm thực sự nằm trong hình tròn:   100.000
Kết quả API cần hiển thị:                10
```

Các số chỉ là minh họa. Chi phí thực tế phụ thuộc cách Redis duyệt cấu trúc, kích thước vùng, mật độ các điểm, các tuỳ chọn truy vấn và việc sắp xếp. Kết quả ít không đồng nghĩa chi phí truy vấn thấp nếu hệ thống phải xét nhiều ứng viên để tìm đủ điểm gần nhất.

Tài liệu `GEOSEARCH` mô tả độ phức tạp theo số phần tử trong vùng bao quanh hình và số member phù hợp; vì vậy không nên quảng bá mọi truy vấn GEO là `O(log N)` độc lập với diện tích và mật độ.

### 6.2. COUNT và ANY: hiệu năng đổi lấy bảo đảm chọn điểm

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 5 KM ASC COUNT 10
```

`COUNT 10` giới hạn số kết quả được yêu cầu. Khi kết hợp với `ASC`, mục tiêu là các điểm gần theo khoảng cách địa lý trong vùng tìm. Tuy nhiên, server vẫn có thể cần kiểm tra nhiều ứng viên trước khi quyết định kết quả theo thứ tự.

```redis
GEOSEARCH lab:geo:006:stores FROMLONLAT 106.7000 10.7700 BYRADIUS 5 KM ASC COUNT 10 ANY
```

`ANY` cho phép Redis **ngừng tìm sớm hơn khi đã thu đủ** số lượng yêu cầu, đổi lại không bảo đảm luôn chọn ra **10 điểm gần nhất toàn cục** trong vùng. Nếu mục tiêu chỉ là “có một số cửa hàng đủ gần” và chất lượng tối ưu tuyệt đối không bắt buộc, cách này có thể giảm chi phí. Nếu cần chọn khoảng cách tối thiểu chặt chẽ, **không dùng `ANY` như lời hứa kết quả k-nearest chính xác**.

Cần kiểm tra kỹ cả các trường hợp kết quả ít hơn `COUNT` do chỉ có ít điểm phù hợp, sự thay đổi dữ liệu và chính sách giới hạn của ứng dụng.

### 6.3. ASC/DESC và vùng cực lớn

Sắp xếp toàn bộ tập ứng viên phù hợp có thể tiêu tốn thêm công việc. Một truy vấn bán kính hàng nghìn kilomet chứa hầu hết điểm của một chỉ mục đô thị không còn là “nearby search” có ý nghĩa.

Thực hành hiệu năng:

1. Chọn bán kính tối đa theo yêu cầu nghiệp vụ, ví dụ 2–20 km cho dịch vụ tại đô thị, thay vì không giới hạn.
2. Giới hạn `COUNT`; khi chỉ cần đủ vài lựa chọn thì đánh giá `ANY`.
3. Đo separately vùng thưa, vùng đông, giờ cao điểm và điểm sát ranh giới.
4. Cân nhắc chia index theo phạm vi thành phố, tenant hoặc miền nghiệp vụ.
5. Đo p95/p99 server và client; không chỉ đo độ trễ trung bình.
6. Tránh gọi `GEOSEARCH` quá thường xuyên cho mọi lần cập nhật vị trí GPS nếu chỉ cần lưu vị trí mới.

**Không chọn giới hạn bán kính cố định cho mọi hệ thống**: đơn vị phục vụ nội đô khác giao hàng liên tỉnh hay hệ thống an toàn hàng hải. Các số ví dụ chỉ để mở đầu benchmark.

## 7. Kết quả tìm kiếm không đồng nghĩa phù hợp nghiệp vụ

Redis GEO chỉ biết **tọa độ và member**. Nhiều thông tin quan trọng không nằm trong geospatial index:

- Cửa hàng còn mở cửa hay không.
- Còn hàng, còn chỗ, có khả năng nhận đơn hay không.
- Có phục vụ địa chỉ cụ thể hay không.
- Trạng thái tài xế: online, bận, sắp hết ca.
- Quyền tenant, khu vực kinh doanh, mức ưu tiên SLA.
- Giá, đánh giá, khả năng tiếp cận, điều kiện thời tiết.

Một hệ thống thực tế thường cần hai lớp:

```mermaid
flowchart LR
    A[API tìm điểm gần] --> B[GEOSEARCH lấy candidate IDs]
    B --> C[Đọc trạng thái từ Redis Hash/DB nguồn]
    C --> D[Lọc quyền, còn hàng, trạng thái]
    D --> E[Đánh giá distance/ETA nếu cần]
    E --> F[Trả top-N theo quy tắc nghiệp vụ]
```

### 7.1. Kết quả sau lọc có thể không đủ N

Ví dụ `GEOSEARCH COUNT 10` tìm 10 điểm gần nhất, nhưng sau khi kiểm tra **cửa hàng còn mở**, chỉ còn 2 điểm. Điều đó không có nghĩa khu vực chỉ có 2 cửa hàng phù hợp; có thể có cửa hàng thứ 11–20 còn mở, nhưng không được lấy từ bước đầu.

Có thể giải quyết bằng:

- Over-fetch một số lượng ứng viên có kiểm soát, sau đó lọc; định nghĩa khi nào cần mở rộng radius/batch.
- Duy trì chỉ mục GEO riêng cho nhóm trạng thái nếu tần suất thay đổi và chi phí đồng bộ cho phép; chú ý tính nhất quán.
- Chuyển một phần predicate sang hệ thống tìm kiếm/spatial engine có khả năng áp dụng bộ lọc đồng thời với vị trí.
- Thiết kế vòng tìm với giới hạn số lượt/chi phí; không truy vấn bán kính tăng vô hạn.

Trong bài toán *“trả chính xác 10 điểm gần nhất **còn hàng**”*, việc chỉ lấy 10 điểm gần nhất **bất kể trạng thái** rồi lọc là thuật toán không đầy đủ.

### 7.2. Không nên tin member ID từ một phía chưa xác thực

Nếu API nhận `tenantId` từ query parameter rồi truy vấn thẳng `geo:tenant:<tenantId>`, người dùng có thể điều chỉnh tenant và suy ra sự tồn tại của vị trí khác. Lấy phạm vi tenant từ ngữ cảnh đã xác thực và kiểm tra authorization trước khi truy vấn, đặc biệt khi dữ liệu vị trí là nhạy cảm.

## 8. Phân trang và trạng thái cập nhật liên tục

`GEOSEARCH` có `COUNT` nhưng **không phải một API phân trang cursor/snapshot tổng quát** cho kết quả địa lý. Hệ thống dùng:

```text
Tìm N gần nhất → xử lý trang 1
Đổi bán kính hoặc lọc ở client → xử lý trang 2
```

không tự bảo đảm không trùng, không thiếu hoặc giữ thứ tự khi vị trí của các member thay đổi giữa hai lần truy vấn.

### 8.1. Những nguyên nhân làm kết quả trang 2 đổi

- Tài xế di chuyển nên cập nhật `GEOADD` của member.
- Cửa hàng ngừng hoạt động và bị `ZREM` khỏi chỉ mục.
- Bán kính mở rộng khiến tập ứng viên thay đổi.
- Hai điểm có khoảng cách rất gần, hoặc vị trí lượng tử hóa khiến thứ tự phụ thuộc chi tiết xử lý.
- Sau khi lọc trạng thái, danh sách có thể ít hơn `COUNT` và thay đổi theo thời gian.

Nếu cần **phân trang nhất quán** theo khoảng cách và nhiều bộ lọc, có thể tạo một snapshot/candidate ID list có TTL và version hoặc chuyển sang hệ thống hỗ trợ truy vấn snapshot/cursor phù hợp. Snapshot phải có giới hạn bộ nhớ, thời hạn, quyền truy cập và mục tiêu consistency được định nghĩa.

### 8.2. Không xây API “page=1000” bằng quét gần như cả vùng

Nếu client yêu cầu trang rất sâu, chạy lại truy vấn và yêu cầu `COUNT` cực lớn rồi cắt phần cuối trong Java có thể làm băng thông, heap, CPU tăng đột biến. Đặt giới hạn page depth hoặc dùng chiến lược index/search engine cho những use case cần phân trang sâu.

## 9. Cập nhật vị trí thời gian thực: nhanh nhưng không có lịch sử

Redis GEO phù hợp với **vị trí mới nhất**:

```redis
GEOADD geo:drivers:active 106.7000 10.7700 driver:17
GEOADD geo:drivers:active 106.7010 10.7710 driver:17
```

Member `driver:17` được cập nhật tọa độ. Redis GEO không lưu “driver đã đi qua tuyến nào”, không biết timestamp của vị trí được gửi và không biết bản cập nhật nào mới hơn về mặt thời gian nghiệp vụ.

### 9.1. Vấn đề gói tin đến sai thứ tự

Một thiết bị gửi:

```text
Vị trí A tại 10:00:05
Vị trí B tại 10:00:10
```

Nếu request chứa vị trí B tới Redis trước rồi A tới sau do network retry, `GEOADD` thuần túy sẽ **ghi lại vị trí cũ A**, dù ứng dụng muốn giữ vị trí mới nhất theo event timestamp.

Thiết kế cần:

1. Mỗi cập nhật kèm timestamp/sequence do nguồn tin cậy cung cấp.
2. Kiểm tra bản cập nhật mới hơn trước khi ghi, theo tiêu chí đã thống nhất.
3. Gộp so sánh và ghi nếu có thể trong một script/Function hoặc lưu vị trí tại nơi có conditional update phù hợp.
4. Xử lý duplicate, đồng hồ thiết bị sai, mất network và failover.
5. Giám sát độ tươi của vị trí, không chỉ member có trong GEO index.

Nếu metadata timestamp nằm tại Hash bên cạnh GEO key, hai thao tác riêng **không tự nguyên tử**. Redis Cluster còn có điều kiện cùng slot nếu dùng script nhiều key.

### 9.2. Xóa vị trí không còn hoạt động

Ví dụ tài xế offline hoặc sự kiện GPS đã quá hạn:

```redis
ZREM geo:drivers:active driver:17
```

`ZREM` loại member khỏi Sorted Set GEO. Nhưng Redis không tự expire từng member theo thời gian: TTL thông thường chỉ áp dụng **toàn key**. Nếu dùng một geo key chứa mọi tài xế, `EXPIRE geo:drivers:active 60` sẽ làm **mất toàn bộ index sau 60 giây**, không phải tự xóa từng tài xế quá thời hạn.

Một giải pháp thường dùng là theo dõi timestamp/lease per driver ở Hash/Sorted Set phụ, có worker dọn điểm quá hạn và kiểm tra **lần cập nhật mới nhất** trước khi xóa. Với SLA chặt, không tin mọi điểm trong GEO index đều đang online; truy vấn trạng thái và độ tươi trước khi chọn.

## 10. TTL, eviction và khả năng khôi phục

Một geo index Redis là dữ liệu lưu trong Sorted Set và chịu cùng vòng đời key:

- `EXPIRE key seconds` áp TTL cho **cả geo key**, không phải từng member.
- `GEOADD` cập nhật một member trong key đã tồn tại thường **không làm mới TTL** của cả key.
- Nếu geo key hết hạn, mọi member cùng biến mất.
- `ZREM` xóa một member; nếu xóa phần tử cuối, key có thể biến mất.
- Dữ liệu có thể bị loại khi Redis chạy `maxmemory` với chính sách eviction phù hợp.
- Replication, AOF/RDB và failover ảnh hưởng khả năng giữ lại vị trí, tương tự các dạng dữ liệu Redis khác.

**Không dùng eviction như quy trình dữ liệu địa lý chính xác.** Nếu một điểm mất khỏi geo index do eviction, dịch vụ có thể trả thiếu điểm dù địa điểm vẫn còn hoạt động.

### 10.1. Nguồn dữ liệu có thẩm quyền

Với cửa hàng, kho, trạm sạc và địa điểm tương đối tĩnh:

- Lưu tọa độ và metadata chính thức tại database có giao dịch và backup.
- Xem Redis GEO là **read index/cache có thể dựng lại**.
- Khi tọa độ thay đổi, cập nhật nguồn chính thức rồi phát sự kiện hoặc job cập nhật Redis.
- Có cơ chế đối soát/rebuild khi mất kết nối, failover hoặc index bị sai version.

Với vị trí di động, có thể chấp nhận Redis là lớp vị trí nóng để phục vụ request trong thời gian ngắn, nhưng vẫn cần nguồn event/history nếu nghiệp vụ yêu cầu truy vết.

## 11. Redis Cluster: GEO key vẫn chỉ nằm trên một hash slot

Trong Redis Cluster, mỗi key thuộc một **hash slot**. Vì toàn bộ thành viên của `geo:stores:cityA` nằm trong **một Sorted Set key**, chúng cùng nằm trên một node tại một thời điểm. Tăng số node cluster **không tự chia** các member của một geo key đang hot.

```text
geo:tenant42:cityA   -> một Redis key / một slot
geo:tenant42:cityB   -> một Redis key / một slot
geo:tenant43:cityA   -> một Redis key / một slot
```

Chia theo tenant, thành phố hoặc khu vực giúp phân tán tải và giới hạn cardinality của mỗi index. Tuy nhiên, query quanh ranh giới giữa hai thành phố/khu vực cần xem **cả hai index**. Nếu chỉ tìm trong cityA, một cửa hàng thuộc cityB nhưng gần hơn có thể bị bỏ sót.

### 11.1. Quy tắc thiết kế partition

Một phương án:

```text
geo:stores:{tenant42:regionA}
geo:stores:{tenant42:regionB}
geo:stores:{tenant42:regionC}
```

Đưa các key khác nhau vào hash tag khác nhau có thể phân tán theo slot; nhưng việc định nghĩa vùng và xử lý truy vấn **băng qua ranh giới** phải do application orchestrator quản lý.

Nếu muốn query một bán kính quanh tâm nằm sát ranh giới, hệ thống phải:

1. Xác định các partition có thể giao với vùng truy vấn.
2. Truy vấn tất cả partition liên quan, có concurrency/rate limits phù hợp.
3. Tổng hợp member ID, loại trùng.
4. Tính/chuẩn hóa khoảng cách từ cùng tâm; sắp xếp lại nếu cần top-N toàn vùng.
5. Lọc các điều kiện nghiệp vụ và xử lý kết quả thiếu/thất bại một phần.
6. Đảm bảo bản cập nhật di chuyển từ partition A sang B không tạo thiếu/dư vĩnh viễn.

Một cluster-aware client không tự biến các geo key khác nhau thành **một GEOSEARCH toàn cluster** có snapshot nguyên tử.

### 11.2. GEOSEARCH một key khác GEOSEARCHSTORE nhiều key

`GEOSEARCH` chỉ truy vấn một geo key nên có thể được định tuyến tới node của key đó. `GEOSEARCHSTORE` có key nguồn và đích, chịu quy tắc multi-key; có thể cần cùng slot, và việc đọc kết quả sau đó phải phân biệt geohash score với `STOREDIST`.

**Không** đặt tất cả geo index của toàn hệ thống vào một hash tag `{global}` để tiện lưu kết quả; nguy cơ hot slot/hot node là rất cao.

## 12. Khi nào chỉ dùng Redis GEO là hợp lý?

Một use case phù hợp có phần lớn những đặc điểm sau:

- Dữ liệu chính là **điểm** với ID và một cặp longitude/latitude.
- Truy vấn chủ yếu là tìm trong bán kính/hộp, lấy vài điểm gần một tâm.
- Khoảng cách bề mặt đủ tốt để **lọc trước**; không yêu cầu tuyến đường hoặc polygon chính xác.
- Quy mô mỗi index và mật độ ứng viên đã được benchmark trong điều kiện xấu.
- Có giới hạn bán kính, số kết quả và số truy vấn đồng thời.
- Lưu bền/TTL và chính sách dựng lại index được xác định.
- Không cần spatial join, projection hay phân trang sâu.
- Nguồn dữ liệu chính có thể cung cấp metadata và kiểm tra tính hợp lệ.

**Ví dụ điển hình:** website hiển thị 5 cửa hàng demo gần người dùng trong phạm vi 5 km, rồi lấy giờ mở cửa từ database chính. Với trường hợp này, Redis GEO là một lớp index đơn giản và có thể có latency rất thấp nếu kích thước/mật độ phù hợp.

### 12.1. Dấu hiệu “Redis GEO chưa đủ”

| Dấu hiệu | Vấn đề ẩn | Nên đánh giá |
| --- | --- | --- |
| Truy vấn theo ranh giới phường/quận phức tạp | Cần point-in-polygon | PostGIS hoặc spatial engine |
| Đường giao hàng được phép đi qua mạng đường | Cần road graph và routing | OSRM, Valhalla, GraphHopper, routing service |
| Chọn điểm gần nhất theo **ETA** | Khoảng cách địa lý không phải thời gian | Routing/traffic engine |
| Nhiều polygon/line cần giao/cắt/chứa | Cần topology và spatial index | PostGIS |
| Tìm kiếm văn bản + bộ lọc + geo ranking | Cần full-text/index đa chiều | OpenSearch/Elasticsearch hoặc hệ search phù hợp |
| Cần tổng hợp địa lý nhiều lớp, GIS analytics | Cần spatial join, projection, raster/vector | PostGIS/GIS chuyên dụng |
| Vùng rất lớn với mật độ điểm cao, top-N chặt | Candidate scan và sort có thể đắt | Phân vùng, benchmark, engine khác |
| Cần phân trang sâu/ổn định trong dữ liệu thay đổi | GEOSEARCH không phải snapshot/cursor tổng quát | Search/database có snapshot hoặc pagination phù hợp |
| Cần theo dõi lộ trình, sự kiện theo thời gian | Một member chỉ giữ vị trí hiện tại | Time-series/event store + spatial |
| Phải lưu vị trí có tính pháp lý/địa chính | Cần độ chính xác, SRID và audit | GIS/database chuyên dụng với quy trình kiểm định |

Không có một ngưỡng “trên 1 triệu điểm thì bắt buộc bỏ Redis” áp dụng cho mọi hệ thống. Điểm quyết định là **truy vấn cần gì, mật độ thế nào, SLA ra sao, độ chính xác đến đâu và dữ liệu thay đổi với tần suất nào**.

## 13. Chọn hệ thống chuyên dụng theo câu hỏi cần trả lời

### 13.1. PostgreSQL + PostGIS

Thích hợp khi:

- Có point/line/polygon/multipolygon và quan hệ hình học chính xác.
- Cần giao dịch cập nhật dữ liệu nghiệp vụ cùng geometry.
- Truy vấn `ST_DWithin`, `ST_Intersects`, `ST_Contains`/`ST_Covers`, spatial join.
- Cần chỉ mục GiST/SP-GiST phù hợp, SRID và chuyển đổi tọa độ.
- Muốn SQL để lọc địa lý đồng thời với điều kiện tồn kho/tenant và các bảng khác.

Ví dụ SQL minh họa với PostGIS:

```sql
-- Bảng minh họa: stores(id, tenant_id, active, location)
-- location thuộc kiểu geography(Point, 4326), có spatial index phù hợp.
SELECT id
FROM stores
WHERE tenant_id = 42
  AND active = TRUE
  AND ST_DWithin(
        location,
        ST_SetSRID(ST_MakePoint(106.7000, 10.7700), 4326)::geography,
        2000
      )
ORDER BY ST_Distance(
        location,
        ST_SetSRID(ST_MakePoint(106.7000, 10.7700), 4326)::geography
      )
LIMIT 10;
```

Với `geography` trong ví dụ, tham số khoảng cách là **mét**. Trong PostGIS, dùng `geometry` và `geography` có các khác biệt về đơn vị, tính toán và index; không áp dụng máy móc cú pháp này cho cột geometry trong hệ phẳng mà không xử lý SRID.

Chỉ mục phù hợp cần được xây dựng và benchmark dựa trên query thật. PostGIS không tự giải bài toán **routing theo đường phố** nếu không có dữ liệu mạng đường và công cụ/extension phù hợp.

### 13.2. OpenSearch hoặc Elasticsearch

Thích hợp khi cần phối hợp **tìm kiếm văn bản, lọc thuộc tính và tiêu chí địa lý**:

- Search theo tên, danh mục, ngôn ngữ, đánh giá kết hợp `geo_distance`.
- Phân loại theo facet, filter và sắp xếp ranking.
- Dùng kiểu `geo_point` hoặc `geo_shape` (khả năng phụ thuộc engine/version).
- Có yêu cầu mở rộng search và phân tán chỉ mục.

Các hệ thống search có tính chất indexing/refresh, consistency và mô hình vận hành khác cơ sở dữ liệu giao dịch. **Không** mặc định document vừa ghi sẽ luôn xuất hiện tức thì trong mọi search; cũng không coi search index là nguồn sự thật duy nhất cho giao dịch thanh toán/quyền truy cập.

### 13.3. Routing engine chuyên dụng

Nếu câu hỏi là **đường đi hoặc thời gian đến nơi**, cần đồ thị mạng đường:

- **OSRM**, **Valhalla**, **GraphHopper** hoặc dịch vụ routing phù hợp.
- Dữ liệu đường, hướng đường, hạn chế phương tiện, chi phí cạnh và khả năng cập nhật traffic.
- Các thao tác route, matrix distance/duration, isochrone, map matching theo tính năng của engine.

Một routing engine có thể cần dữ liệu cập nhật/tiền xử lý và có giới hạn riêng. Lời giải thường là **kết hợp Redis GEO và routing**: Redis tìm hàng chục ứng viên, routing engine tính ETA cho số lượng đã giới hạn.

### 13.4. Index ô không gian H3/S2

H3/S2 là những công cụ mô hình ô không gian giúp chia vùng, nhóm điểm hoặc tạo phân vùng để tìm ứng viên. Chúng có thể hỗ trợ thiết kế shard hoặc chọn vùng lân cận, nhưng **bản thân mã ô không thay thế** phép point-in-polygon chính xác, định tuyến theo đường hoặc database lưu trữ/transaction.

Chọn kích thước ô phải cân đối khả năng bỏ sót ở ranh giới, mức độ fan-out và số ứng viên phải lọc chính xác. Không chỉ lấy ô chứa tâm rồi coi đó là mọi điểm trong bán kính.

## 14. So sánh theo tiêu chí kiến trúc

| Tiêu chí | Redis GEO | PostGIS | OpenSearch/Elasticsearch | Routing engine |
| --- | --- | --- | --- | --- |
| Dữ liệu chính | Điểm geo dưới một key Sorted Set | Hình học đa dạng và dữ liệu quan hệ | Tài liệu search, geo_point/geo_shape | Đồ thị đường và mạng di chuyển |
| Bán kính quanh một điểm | Có | Có | Có | Thường không phải chức năng chính |
| Polygon phức tạp, spatial join | Không trực tiếp | Mạnh | Có khả năng geo_shape/filter tùy engine | Không phải trọng tâm |
| Lọc metadata phức tạp cùng geo | Thường kết hợp truy vấn khác | SQL join/filter | Query DSL, full-text, ranking | Không phải trọng tâm |
| Tối ưu route/ETA | Không | Không tự có road routing | Không tự có road routing | Có |
| Hỗ trợ SRID/chiếu tọa độ | Hạn chế | Đầy đủ theo PostGIS | Theo mapping/tính năng engine | Theo dữ liệu/map engine |
| Đọc/ghi in-memory latency thấp | Mạnh khi query phù hợp và dữ liệu trong RAM | Phụ thuộc index/DB/cache | Phụ thuộc index/refresh | Phụ thuộc route graph và tính toán |
| Dữ liệu giao dịch chính | Thường là index/cache | Có thể là source of truth | Thường là search index | Dữ liệu đồ thị phục vụ định tuyến |
| Vận hành và chi phí | RAM, hot key, persistence, sharding | DB tuning, spatial index, backup | Cluster/search index, shard/refresh | OSM/graph update, routing infrastructure |

Không chọn theo một bảng “công nghệ X nhanh hơn Y”. Phải thử với **dữ liệu, mật độ, đường truy vấn và SLA** thực tế.

## 15. Kiến trúc kết hợp: database nguồn + Redis GEO

Một thiết kế phổ biến cho cửa hàng gần người dùng:

```mermaid
flowchart TD
    W[Admin cập nhật cửa hàng] --> DB[(Database nguồn)]
    DB --> E[Outbox hoặc sự kiện cập nhật]
    E --> I[Geo index updater]
    I --> R[(Redis GEO)]
    API[API nearby] --> R
    R --> IDs[IDs của ứng viên]
    IDs --> DB
    DB --> F[Lọc tenant, còn hoạt động, dữ liệu hiện tại]
    F --> O[Trả kết quả]
```

### 15.1. Vì sao phải có cơ chế đồng bộ?

Giả sử hệ thống ghi `store:101` tại vị trí A vào database, rồi sự kiện cập nhật Redis bị mất. Redis vẫn trả vị trí B cũ. Đây là vấn đề **stale index**.

Các lựa chọn:

- Outbox/CDC có cơ chế giao lại event; updater phải **idempotent**.
- Gắn version/sequence cho bản cập nhật để ngăn event đến sai thứ tự ghi đè tọa độ mới.
- Periodic reconciliation so số lượng, checksum hoặc mẫu tọa độ giữa Redis và DB.
- Quy trình rebuild index có thể lặp lại và có giới hạn lưu lượng, không xóa toàn cluster tùy tiện.
- Metrics độ trễ index từ khi DB commit đến khi truy vấn Redis thấy dữ liệu mới.

### 15.2. Chuyển đổi GEO index không làm gián đoạn truy vấn

Khi cần đổi schema hoặc cách partition, có thể:

1. Tạo index phiên bản mới, ví dụ `geo:stores:v2:regionA`.
2. Nạp dữ liệu từ nguồn chính thức, xác nhận cardinality và lấy mẫu tọa độ.
3. Phát các thay đổi mới vào cả v1/v2 hoặc replay delta từ nguồn theo sequence.
4. Kiểm thử truy vấn ở môi trường shadow: so phạm vi, khoảng cách và IDs.
5. Chuyển read traffic dần sang v2.
6. Khi v1 không còn writer/reader, dọn v1 theo quy trình có kiểm soát (có thể dùng `UNLINK` với key lớn).
7. Giữ rollback window hoặc cách dựng lại nếu phát hiện lỗi.

Quy trình này tránh việc xóa một geo key đang được truy vấn rồi mất toàn bộ kết quả trong khi rebuild.

## 16. Java Jedis: ghi vị trí và kiểm tra dữ liệu GEO

Ví dụ Java dùng Jedis trên **Redis standalone test**, với `JedisPool` đã được cấu hình, không lưu password trong source:

```java
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class GeoIndexService {
    private static final String KEY = "geo:stores:tenant42";
    private final JedisPool pool;

    public GeoIndexService(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public long putPoint(String member, double longitude, double latitude) {
        if (member == null || member.isBlank()) {
            throw new IllegalArgumentException("member required");
        }
        if (!Double.isFinite(longitude) || !Double.isFinite(latitude)
                || longitude < -180 || longitude > 180
                || latitude < -85.05112878 || latitude > 85.05112878) {
            throw new IllegalArgumentException("Unsupported geo coordinates");
        }

        try (Jedis jedis = pool.getResource()) {
            // Thứ tự của GEOADD là LONGITUDE, LATITUDE, MEMBER.
            // Kết quả thường đếm số member mới được thêm (không đếm update).
            return jedis.geoadd(KEY, longitude, latitude, member);
        }
    }

    public double approximateDistanceKm(String memberA, String memberB) {
        try (Jedis jedis = pool.getResource()) {
            Double distanceKm = jedis.geodist(KEY, memberA, memberB,
                    redis.clients.jedis.args.GeoUnit.KM);
            if (distanceKm == null) {
                throw new IllegalArgumentException("One or both members missing");
            }
            return distanceKm;
        }
    }

    public long removePoint(String member) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.zrem(KEY, member);
        }
    }
}
```

Lưu ý API `geodist` có các overload và kiểu enum/response thay đổi theo phiên bản Jedis; khi tích hợp thật hãy đối chiếu dependency và tài liệu client đang dùng. Mục đích ví dụ là làm rõ quy tắc tọa độ, member và chi phí giữ connection; không phải mẫu hoàn chỉnh cho routing hoặc đồng bộ dữ liệu.

### 16.1. Truy vấn GEOSEARCH từ Java

Với phiên bản Jedis hỗ trợ `GEOSEARCH`, client thường có API nhận tham số tìm kiếm (ví dụ nhóm `GeoSearchParam`) để chỉ định tâm, vùng, sort và số lượng. Chữ ký chính xác thay đổi theo phiên bản, nên dưới đây là **mã giả Java** diễn tả luồng xử lý ở service:

```java
// Pseudocode - không phải đoạn Java có thể biên dịch nguyên xi.
List<GeoResult> nearby = geoClient.search(
        key = "geo:stores:tenant42",
        center = LonLat(106.7000, 10.7700),
        radiusKm = 2.0,
        order = ASC,
        count = 50
);

List<String> ids = nearby.stream().map(GeoResult::member).toList();
List<Store> stores = sourceDatabase.loadAuthorizedActiveStores(ids);

// Không tự cho rằng top-10 sau lọc là top-10 của toàn bộ dữ liệu.
return rankAndLimit(stores, 10);
```

Ví dụ sử dụng cụ thể từ Redis CLI:

```redis
GEOSEARCH geo:stores:tenant42 FROMLONLAT 106.7000 10.7700 BYRADIUS 2 KM ASC COUNT 50 WITHDIST
```

Trong production, phải quy định cách **over-fetch và tiếp tục tìm khi không đủ kết quả** sau lọc và xử lý lỗi một phần khi Redis/DB nguồn bị timeout. Đừng trả kết quả từ Redis trực tiếp thành quyết định giao hàng nếu chưa kiểm tra metadata và quyền truy cập.

## 17. Chọn dữ liệu kiểm thử và benchmark đúng vấn đề

Một phép thử “10.000 điểm rải đều, radius 1 km” chưa chứng minh hệ thống chịu được “500.000 điểm dồn tại trung tâm thành phố, radius 3 km”. Cần tạo dữ liệu đại diện các trường hợp:

| Trường hợp | Điều cần đo |
| --- | --- |
| Mật độ thấp, bán kính nhỏ | Độ trễ cơ sở và tốc độ trả kết quả |
| Mật độ cao, bán kính nhỏ | Số ứng viên lớn dù khu vực hẹp |
| Bán kính rất lớn | Worst-case CPU và số candidate |
| Tâm ở rìa phân vùng | Khả năng không bỏ sót kết quả ở partition khác |
| Điểm sát biên bán kính/hộp | Sai số vị trí, quy tắc ranh giới |
| Cập nhật cùng member rất thường xuyên | Throughput ghi, lock/CPU/hot key, stale updates |
| Truy vấn `ASC COUNT n` | Chất lượng nearest và sorting |
| Truy vấn `COUNT n ANY` | Chênh lệch latency và độ tối ưu của kết quả |
| Tỷ lệ lọc nghiệp vụ cao | Số lượng over-fetch và nguồn dữ liệu cần đọc |
| Khi Redis failover hoặc index thiếu | Phương án fallback và rebuild |
| Dữ liệu cross-region/cross-tenant | Rủi ro phân vùng, bảo mật và fan-out |

Các chỉ số vận hành:

- p50/p95/p99 latency **Redis GEOSEARCH**, latency tổng API và timeout rate.
- Số member mỗi geo key (`ZCARD`), kích thước bộ nhớ (`MEMORY USAGE`), tổng RAM (`INFO memory`).
- Số lệnh/sec, CPU, network input/output, pool wait của Jedis và Redis blocked/connected clients.
- Chất lượng kết quả: recall@N của top-N sau lọc, sai khác khi so với hệ thống GIS/routing chuẩn.
- Độ tươi của vị trí, độ trễ đồng bộ, số điểm bị thiếu/trùng, sự kiện đến sai thứ tự.
- Chi phí fallback, số lần gọi routing engine, tỷ lệ không đủ điểm hợp lệ.

Một số lệnh kiểm tra:

```redis
ZCARD lab:geo:006:stores
MEMORY USAGE lab:geo:006:stores
INFO memory
INFO commandstats
SLOWLOG GET 10
```

`SLOWLOG` đo thời gian xử lý lệnh trên Redis, không gồm network I/O và thời gian Java xử lý kết quả; vì thế cần metric đầu cuối ở ứng dụng. Không chạy một truy vấn GEO cực lớn trên production để “xem Redis chịu nổi không”.

## 18. Bài thực hành: thấy rõ giới hạn Redis GEO

**Điều kiện:** Redis standalone 6.2+ trên môi trường học tập hoặc database được phép ghi thử. Mọi điểm và tọa độ dưới đây chỉ dùng cho bài demo, không xác nhận vị trí doanh nghiệp thực.

### 18.1. Thêm điểm và đo khoảng cách

```redis
GEOADD lab:geo:006:lab 106.7000 10.7700 store:A
GEOADD lab:geo:006:lab 106.7030 10.7740 store:B
GEOADD lab:geo:006:lab 106.7150 10.7820 store:C
GEOPOS lab:geo:006:lab store:A store:B store:C
GEODIST lab:geo:006:lab store:A store:B KM
ZCARD lab:geo:006:lab
```

Dự kiến `ZCARD = 3`, tọa độ `GEOPOS` gần với tọa độ đã nhập, `GEODIST` trả khoảng cách theo km; không nên đòi kết quả đúng tuyệt đối tới từng chữ số thập phân.

### 18.2. Tìm theo bán kính và sắp xếp

```redis
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM ASC WITHDIST WITHCOORD
GEOSEARCH lab:geo:006:lab FROMMEMBER store:A BYRADIUS 3 KM ASC COUNT 2 WITHDIST
```

Quan sát thứ tự theo khoảng cách. `COUNT 2` giới hạn số member trả về; đó không phải `OFFSET/LIMIT` để duyệt mọi trang một cách ổn định khi dữ liệu cập nhật.

### 18.3. Thử BYBOX và COUNT ANY

```redis
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYBOX 3 3 KM WITHDIST
GEOSEARCH lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM ASC COUNT 1 ANY
```

Đối chiếu tập member của hai dạng hình. Đừng mặc định hai vùng trả cùng kết quả vì kích thước/biên của hình tròn và hình hộp khác nhau. `ANY` là lựa chọn tối ưu có thể đánh đổi tính tối ưu toàn cục; với chỉ ba điểm bài tập, chênh lệch hiệu năng có thể không đáng kể.

### 18.4. Cập nhật vị trí một member

```redis
GEOADD lab:geo:006:lab 106.7060 10.7760 store:A
GEOPOS lab:geo:006:lab store:A
ZCARD lab:geo:006:lab
```

Dự kiến số member vẫn là 3. Không có cách nào chỉ từ một geo key hiện tại biết **vị trí trước khi cập nhật** nếu không lưu thêm history/event.

### 18.5. Lưu kết quả và khác biệt STOREDIST

```redis
GEOSEARCHSTORE lab:geo:006:output lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM
ZCARD lab:geo:006:output

GEOSEARCHSTORE lab:geo:006:distances lab:geo:006:lab FROMLONLAT 106.7000 10.7700 BYRADIUS 3 KM STOREDIST
ZRANGE lab:geo:006:distances 0 -1 WITHSCORES
```

Với `STOREDIST`, score mang ý nghĩa khoảng cách. Không tự sử dụng các score đó như geohash/toạ độ trong các bước GEO tiếp theo.

### 18.6. Giới hạn cần ghi lại sau thực hành

Tự trả lời:

1. Từ `GEODIST` có suy ra thời gian lái xe không?
2. Một member cập nhật ba lần trong cùng GEO key có lưu ba vị trí lịch sử không?
3. Tìm trong `BYBOX` có tương đương “nằm trong vùng hành chính bất kỳ” không?
4. Nếu có 100 điểm trong vùng nhưng chỉ 5 điểm còn mở, `COUNT 5` trước khi lọc có đủ để tìm 5 điểm gần nhất **còn mở** không?
5. Nếu 500.000 điểm tụ trong vùng bán kính 2 km, `COUNT 10` có buộc Redis chỉ xét 10 candidate không?
6. Trên Cluster, một geo key có thể tự động chia member qua nhiều node không?
7. Nếu cần lọc point theo polygon chính xác, nên dùng nhóm chức năng nào trong PostGIS?
8. Nếu cần thời gian di chuyển theo đường, thành phần nào cần bổ sung?

### 18.7. Dọn đúng dữ liệu học tập

```redis
UNLINK lab:geo:006:stores lab:geo:006:nearby
UNLINK lab:geo:006:distance-scores lab:geo:006:lab
UNLINK lab:geo:006:output lab:geo:006:distances
```

Chỉ xóa key do bài học tạo ra tại Redis test. Không dùng `FLUSHALL` hoặc `FLUSHDB` trên môi trường dùng chung, không xóa key geo thuộc tenant khác.

## 19. Câu hỏi tình huống và đáp án gợi ý

**Câu 1.** Dịch vụ giao đồ ăn muốn “10 nhà hàng có thể giao tới khách trong 20 phút”. Redis GEOSEARCH `ASC COUNT 10` đã đủ chưa?

**Câu 2.** Redis chứa hai cửa hàng cách nhau 400 m nhưng ở hai bên sông, cầu gần nhất cách 5 km. `GEODIST` có giúp chọn cửa hàng giao nhanh hơn không?

**Câu 3.** Khu vực được phép giao hàng là một MultiPolygon có lỗ và đường biên pháp lý. Dùng `BYBOX` có cho kết quả đủ chính xác không? Giải pháp nên dùng?

**Câu 4.** Index GEO của thành phố chứa 2 triệu điểm, đa phần tập trung ở trung tâm. Vì sao `COUNT 5` không chắc làm truy vấn O(5)?

**Câu 5.** Redis Cluster có 12 node, nhưng chỉ có một key `geo:drivers:all`. Việc thêm node có tự phân tán các member trong key không?

**Câu 6.** Tài xế báo vị trí mới ở thời điểm 10:02, sau đó bản ghi cũ của 10:01 đến muộn. `GEOADD` xử lý thế nào nếu không có kiểm tra sequence?

**Câu 7.** Một query `GEOSEARCH COUNT 10` trả 10 cửa hàng, chỉ 3 cửa hàng còn mở. Có thể kết luận chỉ 3 cửa hàng còn mở trong bán kính tìm kiếm không?

**Câu 8.** Khi nào nên dùng PostGIS thay Redis GEO? Khi nào nên dùng routing engine? Nêu ví dụ cho từng loại.

**Câu 9.** `GEOSEARCHSTORE ... STOREDIST` tạo key kết quả với score mang ý nghĩa gì? Có thể dùng như geo index thông thường không?

**Câu 10.** Một geo key được đặt TTL 10 phút. Việc cập nhật `GEOADD` cho một member sau phút thứ 9 có tự kéo dài TTL của cả key không?

**Gợi ý đáp án:** (1) Chưa; cần trạng thái nhà hàng, khả năng phục vụ, routing/ETA và SLA. (2) Không; khoảng cách bề mặt khác đường đi. (3) Không; dùng PostGIS với polygon và predicate phù hợp, xử lý biên. (4) Redis có thể phải xét nhiều ứng viên và sort/lọc theo khoảng cách. (5) Không; một key thuộc một slot/node tại một thời điểm. (6) Ghi đè vị trí mới bằng cũ nếu event đến sau; cần version/timestamp và conditional update. (7) Không; điểm hợp lệ khác có thể nằm ngoài 10 ứng viên đầu tiên. (8) PostGIS cho polygon/spatial join; routing cho đường đi/ETA. (9) Score là khoảng cách theo đơn vị truy vấn, không phải geohash; không dùng như index GEO chuẩn. (10) Không; cập nhật in-place không mặc định reset TTL toàn key.

## Tài liệu tham khảo

- [Redis Geospatial indexes — tổng quan dữ liệu địa lý](https://redis.io/docs/latest/develop/data-types/geospatial/)
- [Redis GEOADD — tọa độ hợp lệ, lưu/ghi đè vị trí](https://redis.io/docs/latest/commands/geoadd/)
- [Redis GEOSEARCH — hình tròn, hình hộp, COUNT/ANY và độ phức tạp](https://redis.io/docs/latest/commands/geosearch/)
- [Redis GEOSEARCHSTORE — lưu kết quả và STOREDIST](https://redis.io/docs/latest/commands/geosearchstore/)
- [Redis GEODIST — khoảng cách giữa member](https://redis.io/docs/latest/commands/geodist/)
- [Redis GEOPOS — tọa độ của member](https://redis.io/docs/latest/commands/geopos/)
- [Redis GEOHASH — biểu diễn geohash](https://redis.io/docs/latest/commands/geohash/)
- [Redis ZREM — loại member khỏi Sorted Set/GEO index](https://redis.io/docs/latest/commands/zrem/)
- [Redis EXPIRE — TTL ở cấp key](https://redis.io/docs/latest/commands/expire/)
- [Redis Cluster specification — hash slot và multi-key](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [PostGIS documentation — spatial types và predicates](https://postgis.net/documentation/)
- [OpenSearch geospatial search documentation](https://docs.opensearch.org/latest/query-dsl/geo-and-xy/)
- [OSRM — routing engine](https://project-osrm.org/)
- [Valhalla — routing engine](https://valhalla.github.io/valhalla/)
- [Redis Jedis — Java client](https://redis.io/docs/latest/develop/clients/jedis/)

**Ghi nhớ:** Redis GEO hiệu quả khi bạn cần **lưu và tìm các điểm theo bán kính/hộp trong bộ nhớ**, với chỉ mục vừa sức và yêu cầu khoảng cách địa lý. Khi cần **polygon/topology chính xác, spatial join, nhiều hệ tọa độ, tuyến đường/ETA, lọc đa chiều và truy vấn phân tán phức tạp**, hãy chọn PostGIS, search engine hoặc routing engine phù hợp — hoặc phối hợp chúng với Redis GEO như lớp lấy ứng viên nhanh.
