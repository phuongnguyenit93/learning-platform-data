# GEOPOS, GEODIST và GEOHASH trong Redis

Redis không chỉ lưu String, Hash, Set, Sorted Set và Streams; nó còn có nhóm lệnh **geospatial** để quản lý vị trí địa lý. Giả sử ứng dụng giao hàng lưu các điểm nhận hàng, một nền tảng học trực tuyến lưu vị trí những cơ sở đào tạo hoặc một hệ thống vận hành cần kiểm tra hai địa điểm cách nhau bao nhiêu. Khi đó, ba câu hỏi thường xuất hiện:

- **Điểm A có tọa độ nào đang được lưu?** Dùng `GEOPOS`.
- **Hai điểm A và B cách nhau bao nhiêu theo đường chim bay?** Dùng `GEODIST`.
- **Điểm A có mã geohash biểu diễn vị trí là gì?** Dùng `GEOHASH`.

Ba lệnh này **đọc** thông tin đã có; để nạp hoặc cập nhật tọa độ, trước hết dùng `GEOADD`. Redis lưu tập dữ liệu geospatial trên nền **Sorted Set** với score mã hóa vị trí; do đó thiết kế key, tính nhất quán, TTL, memory và Redis Cluster vẫn là những vấn đề quan trọng.

Bài thuộc chương **Dữ liệu địa lý** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là thực hành chính xác cú pháp, thứ tự kinh độ/vĩ độ, đơn vị khoảng cách, trường hợp member không tồn tại, giới hạn độ chính xác, cách tích hợp Java client và lựa chọn khi nào Redis phù hợp hoặc không phù hợp với bài toán địa lý.

## 1. Mô hình geospatial: key, member và cặp tọa độ

Một bộ dữ liệu geospatial có cấu trúc logic:

```text
Redis key: lab:geo:campus
Type:      zset

Member       Kinh độ (longitude)   Vĩ độ (latitude)
point:a      106.7000              10.8000
point:b      106.7000              10.8100
point:c      106.7100              10.8000
```

Đây là **tọa độ giả lập để luyện lệnh**, không phải địa chỉ hoặc cơ sở có thật. Cả ba điểm được cố ý đặt gần nhau để dễ so sánh khoảng cách.

| Khái niệm | Diễn giải | Quy tắc cần nhớ |
| --- | --- | --- |
| `key` | Tên của tập điểm, chẳng hạn `lab:geo:campus` | Một key chứa nhiều điểm |
| `member` | Định danh duy nhất của điểm trong key, chẳng hạn `point:a` | Thêm lại cùng member sẽ **cập nhật vị trí**, không tạo bản sao |
| Longitude | Kinh độ, theo hướng Đông–Tây | Đối số **đứng trước**, miền -180 đến +180 độ |
| Latitude | Vĩ độ, theo hướng Bắc–Nam | Đối số **đứng sau**, Redis giới hạn xấp xỉ -85,05112878 đến +85,05112878 độ |
| Score nội bộ | Giá trị mã hóa vị trí theo không gian | Không phải khoảng cách tính bằng mét |
| TTL | Thời hạn của toàn bộ key | Không có TTL tự động riêng cho từng member geo |

Redis dùng tọa độ địa lý theo đơn vị **độ thập phân**. Cú pháp `GEOADD` là **`longitude latitude`**, khác nhiều API hoặc cách nói thông thường thường liệt kê “vĩ độ, kinh độ”. Nhập ngược hai giá trị có thể gây lỗi tọa độ hoặc, nguy hiểm hơn, lưu một điểm **hợp lệ về mặt số học nhưng sai vị trí**.

Đặc biệt, Redis dùng miền vĩ độ giới hạn theo cơ chế mã hóa geospatial, không nhận mọi vĩ độ gần hai cực. Không coi nó như một hệ thống GIS tùy ý cho mọi hệ tọa độ, độ cao và phép chiếu.

## 2. Tạo dữ liệu bằng GEOADD trước khi đọc

Chạy các lệnh sau trong `redis-cli` của **Redis lab riêng**:

```redis
DEL lab:geo:campus
GEOADD lab:geo:campus 106.7000 10.8000 point:a 106.7000 10.8100 point:b 106.7100 10.8000 point:c
TYPE lab:geo:campus
ZCARD lab:geo:campus
```

Kết quả mong đợi:

- `DEL` có thể trả `0` nếu key chưa được tạo.
- `GEOADD` trả **3** vì tạo ba member mới.
- `TYPE` trả **`zset`**, không có kiểu dữ liệu Redis riêng tên `geo`.
- `ZCARD` trả **3** vì có ba member.

`GEOADD` có thể nạp nhiều bộ ba **`longitude latitude member`** trong một lệnh; nếu member đã có, lệnh cập nhật tọa độ của member đó:

```redis
GEOADD lab:geo:campus 106.7010 10.8000 point:a
GEOPOS lab:geo:campus point:a
ZCARD lab:geo:campus
```

Sau cập nhật, `ZCARD` vẫn là **3**. Theo mặc định, `GEOADD` trả số **member mới được thêm**, không phải số vị trí đã thay đổi. Có thể dùng tùy chọn `CH` khi cần đếm cả member mới và member có score vị trí thay đổi; `NX` chỉ thêm member chưa tồn tại, `XX` chỉ cập nhật member đã tồn tại. Không sử dụng `NX` và `XX` cùng lúc.

> Những phần thực hành tiếp theo giả định dữ liệu mẫu ở trạng thái **gốc**. Nếu đã thực hiện lệnh cập nhật `point:a` ngay phía trên, hãy chạy lại `DEL` và `GEOADD` ở đầu mục này trước khi kiểm tra khoảng cách.

### Tại sao đây là Sorted Set nhưng không nên tùy tiện dùng ZADD?

Redis lưu tọa độ vào một giá trị score được mã hóa, để các lệnh geo có thể giải mã ra kinh độ và vĩ độ. Nếu dùng `ZADD lab:geo:campus 100 point:a`, score `100` không phải là “điểm tọa độ ở 100 mét” mà sẽ ghi đè dữ liệu mã hóa của `point:a` theo cách không phù hợp với ý định địa lý. Khi cần cập nhật tọa độ, dùng **`GEOADD`**; khi cần loại bỏ một điểm, có thể dùng **`ZREM`**.

```redis
ZCARD lab:geo:campus
ZSCORE lab:geo:campus point:a
```

`ZSCORE` cho thấy giá trị score của member trong Sorted Set, **không** trả kinh độ, vĩ độ hay khoảng cách. Để đọc tọa độ, dùng `GEOPOS`.

## 3. GEOPOS — đọc tọa độ của một hoặc nhiều member

Cú pháp:

```text
GEOPOS key member [member ...]
```

Ví dụ:

```redis
GEOPOS lab:geo:campus point:a
GEOPOS lab:geo:campus point:a point:b point:missing point:c
```

Mỗi member đầu vào tương ứng với **một vị trí trong mảng kết quả**, theo đúng thứ tự được truyền vào:

```text
GEOPOS ... point:a point:b point:missing point:c
           │       │       │             │
           ▼       ▼       ▼             ▼
          [lon,lat] [lon,lat] nil        [lon,lat]
```

Với `point:a`, tọa độ gần **(106.7000, 10.8000)**. Hai số luôn mang ý nghĩa **[longitude, latitude]**. `point:missing` không tồn tại nên vị trí kết quả tương ứng là **nil/null**, không phải tọa độ `(0, 0)`.

### Vì sao GEOPOS có thể trả về tọa độ hơi khác giá trị đã nhập?

Redis mã hóa tọa độ với **độ phân giải hữu hạn** trong score của Sorted Set. Khi giải mã, kinh độ/vĩ độ lấy lại là **tọa độ xấp xỉ**, thường rất gần nhưng không nhất thiết có đúng chuỗi thập phân `106.7000`, `10.8000` như lúc nhập.

Trong bài kiểm thử, nên:

1. So sánh hai số theo **sai số cho phép**, không so khớp String thập phân tuyệt đối.
2. Giữ đúng thứ tự **longitude rồi latitude** khi tạo DTO hoặc truyền vào thư viện bản đồ.
3. Xử lý riêng kết quả `nil` cho từng member, tránh dùng cặp `0,0` làm sentinel giả.
4. Không suy ra member được tìm thấy chỉ vì key tồn tại; cần kiểm tra **đúng member đó**.

Một lệnh gọi `GEOPOS` có thể lấy nhiều vị trí và giảm số lượt mạng so với nhiều lệnh gọi liên tiếp. Tuy nhiên, trả về hàng trăm nghìn tọa độ trong một response vẫn có chi phí băng thông và bộ nhớ phía client.

### Key vắng mặt và sai kiểu

```redis
GEOPOS lab:geo:not-created point:a point:b
SET lab:geo:not-a-zset "hello"
GEOPOS lab:geo:not-a-zset point:a
```

Với key chưa tồn tại, các phần tử kết quả tương ứng là **nil**. Với key tồn tại nhưng là String không chứa Sorted Set, Redis trả lỗi **`WRONGTYPE`**. Không cố sửa lỗi bằng cách `DEL` một key đang thuộc ứng dụng khác; phải kiểm tra tên key, phạm vi tenant và kiểu dữ liệu trước.

## 4. GEODIST — tính khoảng cách giữa hai member

Cú pháp:

```text
GEODIST key member1 member2 [m | km | ft | mi]
```

`GEODIST` đọc **hai member trong cùng một key geospatial** và tính khoảng cách địa lý xấp xỉ giữa hai tọa độ. Đơn vị mặc định là **mét**:

| Đơn vị | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Mét | `m` | Mặc định khi không ghi đơn vị |
| Kilômét | `km` | 1 km = 1.000 m |
| Dặm Anh | `mi` | Khoảng 1.609,344 m |
| Feet | `ft` | 1 foot = 0,3048 m |

Thực hành với bộ điểm gốc:

```redis
GEODIST lab:geo:campus point:a point:b
GEODIST lab:geo:campus point:a point:b km
GEODIST lab:geo:campus point:a point:c m
GEODIST lab:geo:campus point:a point:a m
GEODIST lab:geo:campus point:a point:missing km
```

Kết quả kỳ vọng ở mức ý nghĩa:

- `point:a` tới `point:b` cách nhau khoảng **1,1 km** vì lệch khoảng 0,01 độ vĩ độ.
- `point:a` tới `point:c` cũng cách nhau khoảng **1,1 km**, nhưng là độ kinh độ ở vùng vĩ độ gần 10,8 độ, không nhất thiết giống đúng kết quả A–B.
- Một member so với **chính nó** trả khoảng cách **0** nếu member đang tồn tại.
- Nếu **một trong hai member không tồn tại**, Redis trả **nil/null**, không phải số 0.

Đừng viết assertion cố định dựa trên một chuỗi khoảng cách thập phân cụ thể khi không kiểm soát phiên bản, dữ liệu hoặc độ làm tròn. Với các ví dụ trên, bài test có thể kiểm tra khoảng cách A–B nằm trong một **khoảng hợp lý**, chẳng hạn từ 1,0 đến 1,2 km.

### Khoảng cách “đường chim bay”, không phải khoảng cách di chuyển

`GEODIST` dựa trên tọa độ địa lý và mô hình Trái Đất xấp xỉ hình cầu. Kết quả **không** phản ánh:

- Chiều dài tuyến đường bộ hoặc thời gian lái xe.
- Cầu, sông, đường một chiều, phương tiện giao thông hoặc tình trạng giao thông.
- Độ cao, tầng lầu và khoảng cách di chuyển trong tòa nhà.
- Hình học phức tạp của vùng, ranh giới hành chính hay vùng cấm.

Nếu ứng dụng cần **định tuyến** hoặc ETA, phải dùng thuật toán bản đồ/đường sá hoặc dịch vụ định tuyến phù hợp. `GEODIST` chỉ là phép đo khoảng cách địa lý xấp xỉ giữa **hai điểm đã lưu**.

## 5. GEOHASH — lấy mã địa lý của điểm

Cú pháp:

```text
GEOHASH key member [member ...]
```

Ví dụ:

```redis
GEOHASH lab:geo:campus point:a
GEOHASH lab:geo:campus point:a point:b point:c point:missing
```

Redis trả một mảng có **mã geohash** cho từng member hợp lệ và **nil** cho member không tồn tại. Mã thường có dạng **chuỗi 11 ký tự** theo cách biểu diễn geohash của Redis. Nó là một cách biểu diễn vị trí với độ phân giải hữu hạn, **không phải ID duy nhất bất biến của địa điểm**.

### Geohash diễn giải như thế nào?

Geohash biểu diễn một vùng tọa độ bằng cách mã hóa xen kẽ thông tin kinh độ và vĩ độ, rồi chuyển các bit đó thành ký tự. Khi cùng quy ước mã hóa, các **tiền tố dài hơn** thường tương ứng với ô lưới địa lý nhỏ hơn.

```text
Tọa độ (lon, lat)
      │
      ▼
  mã hóa không gian
      │
      ▼
  chuỗi geohash
      │
      ├─ Tiền tố ngắn: ô lưới lớn hơn
      └─ Tiền tố dài: ô lưới nhỏ hơn
```

Nhưng cần hiểu đúng giới hạn:

1. **Không phải phép đo khoảng cách.** Hai mã có tiền tố giống nhau có thể cùng ô lưới; hai điểm rất gần nhau nhưng nằm hai bên ranh giới ô lưới có thể khác tiền tố sớm. Muốn số mét giữa hai member đã lưu, dùng `GEODIST`.
2. **Không được mặc định tương thích tuyệt đối với mọi thư viện.** Cần xác minh miền tọa độ, quy ước mã hóa, độ dài và cách biểu diễn khi trao đổi geohash giữa Redis và một SDK khác.
3. **Không phải khóa định danh thực thể.** Hai địa điểm khác nhau có thể có cùng geohash ở một độ phân giải nhất định; ID nghiệp vụ nên được lưu riêng bằng member ổn định.
4. **Không bảo đảm độ chính xác vô hạn.** Redis đã lượng tử hóa tọa độ khi lưu; không nên lấy một geohash rồi giả định có thể khôi phục tọa độ gốc với tất cả chữ số thập phân.

Với ứng dụng tìm “các điểm trong bán kính 2 km”, **không nên chỉ lọc những geohash có tiền tố giống nhau**. Redis có lệnh `GEOSEARCH` để truy vấn theo bán kính hoặc hộp giới hạn phù hợp hơn; geohash là **mã biểu diễn**, không thay thế bộ lọc khoảng cách.

## 6. So sánh nhanh ba lệnh

| Câu hỏi | Lệnh | Kết quả | Hành vi khi member thiếu |
| --- | --- | --- | --- |
| Tọa độ hiện đang lưu của điểm A? | `GEOPOS key A` | Một mảng chứa cặp kinh độ/vĩ độ | Phần tử tương ứng `nil` |
| Tọa độ của A, B và C cùng lúc? | `GEOPOS key A B C` | Ba phần tử, mỗi phần tử là cặp hoặc nil | Giữ vị trí nil theo đầu vào |
| A và B cách nhau bao xa? | `GEODIST key A B km` | Khoảng cách số theo đơn vị yêu cầu | `nil` nếu thiếu một trong hai |
| Mã geohash của A? | `GEOHASH key A` | Một chuỗi mã trong mảng kết quả | Phần tử tương ứng `nil` |
| Mã geohash của A, B? | `GEOHASH key A B` | Hai chuỗi/nil theo thứ tự | Giữ vị trí nil theo đầu vào |

Các lệnh này **không ghi dữ liệu**, nên không tự làm mới TTL của key. `GEOPOS` và `GEOHASH` xử lý nhiều member trong một lần gọi; riêng `GEODIST` nhận **đúng hai member** và đo khoảng cách giữa chúng. Nếu cần tìm một tập điểm theo bán kính thay vì đã biết sẵn hai ID, `GEOSEARCH` là nhóm thao tác khác.

## 7. Geo index chỉ là một key: thêm, cập nhật, xóa và TTL

Vì tập geo là một Sorted Set, mỗi member đại diện vị trí hiện tại mà ứng dụng đã ghi. Redis không tự lưu **lịch sử di chuyển** mỗi khi `GEOADD` cập nhật tọa độ của member cũ; muốn lịch sử, phải thiết kế Stream hoặc một kho dữ liệu khác.

```redis
GEOADD lab:geo:campus 106.7000 10.8000 point:a
GEOPOS lab:geo:campus point:a
ZREM lab:geo:campus point:c
GEOPOS lab:geo:campus point:c
ZCARD lab:geo:campus
```

`ZREM` xóa một member và vị trí của nó khỏi key. Với bộ ba điểm ban đầu, xóa `point:c` khiến `ZCARD` còn **2**. Nếu xóa tất cả member cuối cùng, Redis không giữ một Sorted Set rỗng; key cũng trở nên không tồn tại.

### TTL áp dụng cho toàn bộ tập, không phải một điểm

```redis
EXPIRE lab:geo:campus 300
TTL lab:geo:campus
GEOPOS lab:geo:campus point:a
GEODIST lab:geo:campus point:a point:b km
GEOHASH lab:geo:campus point:a
TTL lab:geo:campus
```

`EXPIRE` gắn hạn sống **300 giây cho toàn key `lab:geo:campus`**. Những lệnh đọc phía sau không tự gia hạn; nếu cả key hết hạn, mọi điểm của nhóm đều biến mất. `GEOADD` trên một key đang tồn tại **thường giữ nguyên TTL**, không tự kéo dài thời hạn; khi key đã mất và `GEOADD` tạo lại key mới, không có TTL cũ để kế thừa.

Nếu mỗi thiết bị có hạn hiệu lực riêng (ví dụ “không hiển thị vị trí nếu đã 30 giây chưa gửi GPS”), **không thể chỉ gọi `EXPIRE` cho một member geo**. Cần lưu thêm `last_seen` hoặc thông tin hết hạn theo member rồi lọc, dọn stale member theo policy; hoặc chọn cách lưu khác như các key độc lập cùng TTL. Trong Redis Cluster, hai cấu trúc chỉ mục có thể nằm ở các slot khác nhau, nên đồng bộ và giao dịch nhiều key cần thiết kế riêng.

## 8. Độ chính xác: tọa độ, khoảng cách và sai số

### 8.1. Tọa độ là số thực, nhưng lưu có độ phân giải hữu hạn

Redis sử dụng mã hóa geospatial dạng số nguyên trong score của Sorted Set. Kết quả `GEOPOS` sau khi đọc lại là **gần tọa độ nhập**, không bắt buộc bằng hoàn toàn. Độ chính xác khoảng cách cũng có giới hạn do lượng tử hóa tọa độ và mô hình địa lý xấp xỉ.

Ví dụ hai vị trí gần nhau:

```redis
DEL lab:geo:precision
GEOADD lab:geo:precision 106.700000 10.800000 first 106.700001 10.800001 second
GEOPOS lab:geo:precision first second
GEODIST lab:geo:precision first second m
GEOHASH lab:geo:precision first second
```

Không nên khẳng định kết quả khoảng cách phải khác 0 chỉ vì hai cặp số nguồn khác nhau ở vài chữ số cuối: sau lượng tử hóa, các vị trí rất gần có thể được mã hóa về cùng ô độ phân giải. Nếu cần độ chính xác centimet hoặc đo đạc chuyên ngành, phải đánh giá công cụ phù hợp thay vì giả định Redis đáp ứng.

### 8.2. Đơn vị và tính nhất quán

Ứng dụng phải thống nhất:

- **Định dạng:** sử dụng kinh độ và vĩ độ dạng số thực theo **độ**; không truyền radian hoặc khoảng cách mét vào `GEOADD`.
- **Thứ tự:** `longitude latitude`; sai thứ tự có thể tạo kết quả sai nhưng vẫn hợp lệ.
- **Đơn vị khoảng cách:** `m`, `km`, `ft`, `mi`; định dạng đáp ứng API không được nhầm kilomet và mét.
- **Độ sai số chấp nhận được:** bài toán điều phối gần đúng có yêu cầu khác bản đồ địa chính hoặc định vị trong nhà.
- **Nguồn tọa độ:** GPS có thể nhiễu, vị trí được cung cấp có thể cũ; Redis không tự xác thực tính chính xác của cảm biến.

Đừng dùng một kết quả `GEODIST` làm bằng chứng pháp lý hoặc ràng buộc an toàn có độ chính xác cao khi không biết chất lượng tọa độ nguồn và các giới hạn của thuật toán.

## 9. Thiết kế key và mô hình truy vấn cho ứng dụng thực tế

Một key có thể nhóm các điểm cùng phạm vi:

```text
edu:v1:tenant:acme:geo:campuses
edu:v1:tenant:acme:geo:delivery-hubs
edu:v1:tenant:acme:geo:vehicles:region-1
```

Các key nên có **tenant**, loại đối tượng, phạm vi hoặc phiên bản cấu trúc khi cần. Member nên là ID ổn định, ví dụ `campus:42` hoặc `vehicle:7`, không phải tên hiển thị dễ đổi.

| Mẫu truy cập | Cách dùng Redis | Khi cần cân nhắc |
| --- | --- | --- |
| Xem vị trí nhiều cơ sở theo ID | `GEOPOS key id1 id2 ...` | Giới hạn số ID để tránh response quá lớn |
| Đo khoảng cách hai cơ sở đã biết | `GEODIST key id1 id2 km` | Phải cùng key; đây không phải quãng đường đi |
| Hiển thị mã geohash để kiểm tra dữ liệu | `GEOHASH key id` | Không coi mã là địa chỉ hoặc ID vĩnh viễn |
| Tìm điểm trong bán kính | `GEOSEARCH` theo member hoặc lon/lat | Cần thiết kế giới hạn kết quả, độ mới và thứ tự |
| Lấy vị trí cuối cùng của xe | `GEOADD` cập nhật member | Cần lưu thời điểm gửi tọa độ, tránh cập nhật cũ ghi đè mới |
| Lưu lịch sử đường đi | Không chỉ dùng một key geo hiện tại | Streams, database time-series hoặc kho lịch sử phù hợp |
| Tra cứu chính thức, cần vùng/polygon/join | Redis geo có giới hạn | Cân nhắc PostGIS/GIS hoặc search engine chuyên dụng |

```mermaid
flowchart TD
    A["API cần thông tin địa lý"] --> B{"Đã biết member chưa?"}
    B -->|"Đã biết, lấy tọa độ"| C["GEOPOS"]
    B -->|"Đã biết hai member, đo khoảng cách"| D["GEODIST"]
    B -->|"Đã biết member, lấy mã vị trí"| E["GEOHASH"]
    B -->|"Chưa biết, cần tìm quanh một vị trí"| F["GEOSEARCH"]
    C --> G["Kiểm tra độ mới, độ chính xác, giới hạn quyền truy cập"]
    D --> G
    E --> G
    F --> G
```

Để đo khoảng cách giữa **hai member thuộc hai key khác nhau**, `GEODIST` không nhận cả hai tên key. Có thể xây một key chung nếu phép đo này là nhu cầu thường xuyên và hợp lý về tenant/quyền, hoặc lấy tọa độ bằng `GEOPOS` và tính khoảng cách tại ứng dụng với thuật toán nhất quán. Không tự gộp dữ liệu của các tenant chỉ để tiện truy vấn nếu điều đó vi phạm ranh giới truy cập.

## 10. Redis Cluster, replication và cập nhật đồng thời

### Một lệnh trên một key

`GEOPOS`, `GEODIST` và `GEOHASH` đều hoạt động trên **một Redis key**, nên trong Redis Cluster client có thể định tuyến lệnh đến primary sở hữu slot của key đó. Điều này khác các lệnh nhiều key cần chú ý `CROSSSLOT`.

Tuy nhiên, một key geo lớn và được cập nhật rất nhiều bởi các thiết bị có thể trở thành **hot key** trên một primary/shard. Không có việc mọi member trong một key tự động phân tán sang nhiều shard. Có thể tách theo khu vực/nhóm đối tượng/ngày tùy mẫu truy vấn, nhưng khi đó các phép đo giữa hai nhóm cần tính ngoài key hoặc một chỉ mục tổng hợp được thiết kế riêng.

### Đồng thời và tọa độ cũ

`GEOADD` cập nhật một member nguyên tử ở mức lệnh Redis. Nhưng hai nguồn GPS có thể gửi dữ liệu theo thứ tự đến server **khác** thứ tự thời điểm đo:

```text
GPS A đo lúc 10:00:05 -> gửi chậm
GPS B đo lúc 10:00:08 -> gửi nhanh

GEOADD vị trí mới từ B
GEOADD vị trí cũ từ A (đến muộn)
=> vị trí cuối trong Redis có thể là dữ liệu cũ
```

Redis không tự biết timestamp nghiệp vụ của vị trí. Cần lưu thời điểm đo và áp dụng quy tắc **chỉ cập nhật nếu mới hơn**, ví dụ thiết kế so sánh có điều kiện ở nơi lưu dữ liệu có thẩm quyền hoặc script/transaction phù hợp. Nếu lưu timestamp trong một key riêng và vị trí trong key geo, việc ghi hai key phải cân nhắc đồng bộ, retry và quy tắc cùng slot ở Redis Cluster.

### Đọc từ replica và tính lưu bền

Replication có thể khiến replica đọc được vị trí **chậm hơn primary** trong một khoảng thời gian. Redis persistence (RDB/AOF) hỗ trợ khôi phục trạng thái theo cấu hình, nhưng không đảm bảo có đầy đủ lịch sử GPS hay thay thế bản lưu dữ liệu chính. Với những quyết định nhạy cảm về thời gian hoặc độ tin cậy, hãy thiết kế kỳ vọng về độ trễ, failover và nguồn dữ liệu cụ thể.

## 11. Hiệu năng và quan sát vận hành

| Vấn đề | Hệ quả | Cách tiếp cận |
| --- | --- | --- |
| Gọi `GEOPOS` cho hàng chục nghìn member | Response lớn, nhiều dữ liệu về Java | Phân lô vừa phải; chỉ lấy member cần hiển thị |
| Gọi `GEODIST` lặp lại theo từng cặp | Nhiều network round trip | Chọn mô hình truy vấn phù hợp; pipeline có kiểm soát nếu cần |
| Một key geo chứa quá nhiều vị trí thay đổi liên tục | Hot key và tăng RAM trên một shard | Phân vùng theo nhu cầu thực tế; benchmark |
| Kết quả khác kỳ vọng vài chữ số thập phân | Tọa độ bị lượng tử hóa, tính khoảng cách xấp xỉ | So sánh với sai số hợp lý, ghi đơn vị |
| Một điểm biến mất | `ZREM`, TTL cả key, eviction hoặc xóa | Kiểm tra `TYPE`, `ZCARD`, `TTL` và đường ghi |
| Vị trí xe hiện ra đã cũ | GPS gửi trễ, cập nhật không có version hoặc replica lag | Theo dõi timestamp và tuổi dữ liệu tại ứng dụng |
| Truy vấn chậm vì tính từng khoảng cách tại Java | Quá nhiều cặp điểm, truy vấn N × M | Cân nhắc `GEOSEARCH` và giới hạn số ứng viên |

Các lệnh kiểm tra:

```redis
TYPE lab:geo:campus
ZCARD lab:geo:campus
MEMORY USAGE lab:geo:campus
TTL lab:geo:campus
INFO memory
INFO stats
```

`MEMORY USAGE` ước lượng RAM của key; không chỉ phụ thuộc số member mà còn cách mã hóa Sorted Set, tên member và metadata. `TTL` trả `-1` khi key còn nhưng không có hạn, `-2` khi key không tồn tại; một số giây không âm khi key có TTL. `INFO stats` là số liệu tổng quan server, không tự cung cấp metric “vị trí GPS đã cũ” theo nghiệp vụ. Nên đo thêm p95/p99, tỉ lệ cache hit/miss, số member, số lần cập nhật lỗi và tuổi dữ liệu trong ứng dụng Java.

Tránh duyệt toàn bộ key bằng `KEYS *` trên Redis lớn. Nếu chỉ cần tên key, có thể dùng `SCAN` theo lượt; nếu cần đọc tất cả member của một Sorted Set rất lớn, không vô điều kiện dùng `ZRANGE key 0 -1` trong API vì response có thể quá lớn.

## 12. Ví dụ Java với Jedis

Ví dụ dưới đây giả định Redis lab đang chạy ở `127.0.0.1:6379` và dự án Java đã có phiên bản Jedis tương thích với `JedisPooled`. Mã chỉ minh họa thao tác đọc/ghi trên **key thử nghiệm**, không tự tạo Redis hoặc cài dependency:

```java
import redis.clients.jedis.JedisPooled;

public class RedisGeoDemo {
    public static void main(String[] args) {
        String key = "lab:geo:java:campus";

        try (JedisPooled redis = new JedisPooled("127.0.0.1", 6379)) {
            redis.del(key);

            // Thứ tự tham số: kinh độ, vĩ độ, member.
            redis.geoadd(key, 106.7000, 10.8000, "point:a");
            redis.geoadd(key, 106.7000, 10.8100, "point:b");

            System.out.println(redis.geopos(key, "point:a", "point:missing"));
            System.out.println(redis.geodist(key, "point:a", "point:b")); // mét
            System.out.println(redis.geohash(key, "point:a", "point:b"));

            redis.del(key);
        }
    }
}
```

Phiên bản Jedis có thể khác nhau về API nhận đơn vị, kiểu dữ liệu trả về cho tọa độ và cấu hình kết nối; cần tham khảo chính xác dependency của dự án. Khi client nhận `nil` từ Redis, kiểu Java tương ứng có thể là `null` trong danh sách kết quả hoặc một kiểu phản hồi khác tùy thư viện. **Không map một vị trí thiếu thành tọa độ 0,0** rồi tiếp tục tính khoảng cách như đó là dữ liệu thật.

Trong service production, thiết kế lớp truy cập Redis để:

1. Chuẩn hóa và validate kinh độ/vĩ độ, member ID, tenant và đơn vị khoảng cách trước khi gọi Redis.
2. Truyền và diễn giải kết quả theo đúng thứ tự member đầu vào.
3. Xử lý trường hợp key/member thiếu, lỗi `WRONGTYPE`, timeout, failover và ACL.
4. Ghi dữ liệu về thời điểm đo cùng version nếu vị trí thay đổi liên tục.
5. Tránh log vị trí chính xác của con người hoặc token bí mật khi không có lý do và quyền phù hợp.

## 13. Bài lab tổng hợp: xác minh ba lệnh

Chỉ thực hiện trên Redis **dành riêng cho thực hành**. Có thể dùng Docker:

```bash
docker pull redis:7.4
docker run --name redis-geo-lab --rm -d redis:7.4
docker exec redis-geo-lab redis-cli PING
docker exec -it redis-geo-lab redis-cli
```

Container ví dụ **không publish Redis port ra host**, chỉ truy cập bằng `docker exec`. Sau lệnh cuối, nhập các khối `redis` dưới đây trong phiên `redis-cli` tương tác. Nếu tên container đã tồn tại, kiểm tra đó có phải container của mình không; đừng xóa/dừng môi trường khác chỉ vì trùng tên.

### Bài A — Nạp ba điểm và đọc tọa độ

```redis
DEL lab:geo:exercise:campus
GEOADD lab:geo:exercise:campus 106.7000 10.8000 point:a 106.7000 10.8100 point:b 106.7100 10.8000 point:c
TYPE lab:geo:exercise:campus
ZCARD lab:geo:exercise:campus
GEOPOS lab:geo:exercise:campus point:c point:missing point:a
```

**Dự kiến:** `GEOADD` trả 3, `TYPE` là `zset`, `ZCARD` là 3. `GEOPOS` có ba phần tử theo đúng **c, missing, a**, trong đó phần tử giữa là `nil`. Tọa độ của c gần (106.7100, 10.8000), của a gần (106.7000, 10.8000).

### Bài B — Khoảng cách và đơn vị

```redis
GEODIST lab:geo:exercise:campus point:a point:b
GEODIST lab:geo:exercise:campus point:a point:b km
GEODIST lab:geo:exercise:campus point:a point:c mi
GEODIST lab:geo:exercise:campus point:a point:a m
GEODIST lab:geo:exercise:campus point:a point:missing m
```

**Dự kiến:** cặp A–B gần 1.100 m (~1,1 km), A–C nhỏ hơn 1 mi; A–A bằng 0; A–missing là nil. Tính tỷ số gần đúng giữa kết quả đơn vị mét và kilomet cho cùng cặp điểm để kiểm tra hiểu đơn vị.

### Bài C — Mã geohash và tính ổn định theo tọa độ

```redis
GEOHASH lab:geo:exercise:campus point:a point:b point:missing
GEOADD lab:geo:exercise:campus 106.7020 10.8000 point:a
GEOPOS lab:geo:exercise:campus point:a
GEOHASH lab:geo:exercise:campus point:a
ZCARD lab:geo:exercise:campus
```

**Dự kiến:** mã của a và b là chuỗi, member thiếu nhận nil; sau khi cập nhật vị trí a, `ZCARD` vẫn 3, tọa độ và geohash của a có thể thay đổi. Giải thích vì sao geohash không phải ID định danh cố định của địa điểm.

### Bài D — TTL của cả key

```redis
EXPIRE lab:geo:exercise:campus 90
TTL lab:geo:exercise:campus
GEOPOS lab:geo:exercise:campus point:a
GEODIST lab:geo:exercise:campus point:a point:b km
GEOHASH lab:geo:exercise:campus point:c
TTL lab:geo:exercise:campus
```

TTL tiếp tục giảm dần, không tự trở về 90 sau các lệnh đọc. Khi key hết hạn, các member cùng biến mất.

### Dọn các khóa đúng phạm vi bài

```redis
UNLINK lab:geo:campus lab:geo:not-created lab:geo:not-a-zset lab:geo:precision lab:geo:java:campus lab:geo:exercise:campus
```

`UNLINK` chỉ gỡ các key được liệt kê; giá trị trả về có thể nhỏ hơn số lượng key trong danh sách nếu chúng chưa từng tồn tại hoặc đã hết hạn. Không dùng `FLUSHDB` hay `FLUSHALL` trên Redis chia sẻ. Gõ `exit` để rời CLI, sau đó dùng `docker stop redis-geo-lab` ở terminal host nếu bạn đã tạo container lab.

## 14. Lỗi thường gặp và câu hỏi tự kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Điểm được lưu ở vị trí rất xa mong muốn | Nhập nhầm thứ tự latitude/longitude | Nhớ `GEOADD key longitude latitude member`; so sánh với nguồn tọa độ |
| `GEOADD` báo tọa độ không hợp lệ | Giá trị ngoài miền Redis cho phép | Kiểm tra miền longitude/latitude và dữ liệu nguồn |
| `GEOPOS` có nhiều chữ số khác số nhập | Lượng tử hóa tọa độ trong Redis | So sánh theo sai số, không ép khớp chuỗi |
| `GEODIST` trả nil | Một hoặc cả hai member không tồn tại | `GEOPOS`/`ZCARD`, kiểm tra key và quy ước member |
| Khoảng cách không khớp Google Maps tuyến đường | Redis đo đường chim bay, không tính giao thông | Dùng routing engine nếu cần quãng đường/ETA |
| Kết quả mét/kilomet khác kỳ vọng | Nhầm đơn vị | Ghi rõ `m`, `km`, `ft` hoặc `mi` trong lệnh và API |
| Geohash không giống thư viện khác | Khác quy ước mã hóa hoặc độ phân giải | Kiểm tra cách giải mã, vùng tọa độ và chuẩn giữa hệ thống |
| Vị trí cập nhật nhưng số member không tăng | `GEOADD` cập nhật member cũ | `ZCARD` và `GEOPOS` để xác nhận |
| Key có TTL nhưng từng member không hết hạn riêng | TTL chỉ gắn với toàn bộ Sorted Set | Lưu thời điểm đo và cơ chế lọc/dọn theo member |
| Đọc sai dữ liệu sau failover | Replica lag hoặc nguồn cập nhật chưa đồng bộ | Quan sát replication và chính sách đọc primary |
| `WRONGTYPE` | Key không phải Sorted Set | `TYPE key` và kiểm tra quy ước tên khóa |
| Vị trí xe lùi về điểm cũ | Tọa độ cũ tới Redis muộn | Dùng timestamp/version để tránh ghi đè trạng thái mới |

Tự kiểm tra:

1. Trong `GEOADD` và `GEOPOS`, tọa độ nào đứng trước: kinh độ hay vĩ độ? Vì sao nhập ngược có thể khó phát hiện?
2. `GEOPOS key a missing b` trả bao nhiêu phần tử? Vị trí member thiếu được biểu diễn như thế nào?
3. Vì sao `GEOPOS` có thể trả số thập phân hơi khác giá trị ban đầu đã gửi từ Java?
4. `GEODIST key a b km` khác `GEODIST key a b` ra sao? Trường hợp nào Redis trả nil thay vì 0?
5. Khoảng cách 1 km theo đường chim bay có đồng nghĩa tuyến đường ô tô dài 1 km không?
6. `GEOHASH` có nên được dùng thay ID member hoặc so tiền tố để quyết định chắc chắn hai điểm gần nhau không? Vì sao?
7. Tại sao `TYPE` của một key geo trả `zset`? Điều gì có thể xảy ra nếu cập nhật vị trí bằng `ZADD` score tùy ý?
8. Một key geo chứa vị trí hàng nghìn xe. Bạn cần phát hiện xe có GPS cũ hơn 30 giây. Vì sao TTL cấp key không đủ?
9. Nếu hai lần cập nhật vị trí tới Redis không theo thứ tự thời điểm đo, trạng thái cuối có thể sai như thế nào?
10. Nếu ứng dụng cần tìm địa điểm trong bán kính 2 km nhưng chưa biết member, bạn nên cân nhắc lệnh Redis nào thay vì `GEODIST`?

**Ghi nhớ:** `GEOPOS` trả **tọa độ kinh độ–vĩ độ** theo từng member; `GEODIST` tính **khoảng cách xấp xỉ theo đường chim bay** giữa hai member cùng key, có thể chọn `m`, `km`, `ft`, `mi`; `GEOHASH` trả **mã geohash** biểu diễn vị trí, không phải ID hay khoảng cách. Các lệnh đọc không tự cập nhật tọa độ hoặc gia hạn TTL. Dữ liệu geo nằm trong **Sorted Set**, dùng `GEOADD` để ghi/cập nhật và `ZREM` để xóa member. Thiết kế đáng tin cậy cần kiểm tra thứ tự tọa độ, sai số, dữ liệu thiếu, tuổi vị trí, phạm vi tenant và giới hạn Redis so với hệ thống GIS/định tuyến.
