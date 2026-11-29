# Tìm đối tượng gần nhất bằng chỉ mục địa lý

## Mục tiêu bài tập

Trong chương **Bài tập tổng hợp**, bạn sẽ xây một chức năng tìm điểm nhận hàng gần vị trí người dùng bằng Redis GEO. Dữ liệu lab là các điểm giả đặt quanh một tọa độ tại Thành phố Hồ Chí Minh; chúng không đại diện cửa hàng thật.

Sau bài tập, bạn cần làm được:

- Lưu và cập nhật vị trí của một đối tượng bằng ID ổn định.
- Tìm tối đa k đối tượng gần nhất trong bán kính đã chọn.
- Trả khoảng cách và tọa độ với đơn vị rõ ràng.
- Phân biệt “gần nhất” với “tìm đủ một số đối tượng”.
- Kết hợp metadata/trạng thái mà không vô tình bỏ sót ứng viên hợp lệ.
- Tích hợp truy vấn từ Java, có giới hạn đầu vào và xử lý lỗi.

Ví dụ dùng Redis Open Source 7.2 làm mốc. GEOSEARCH và GEOSEARCHSTORE có từ Redis 6.2. Phần Java tham chiếu Spring Data Redis 3.5 và Java 17, giả định dự án đã cấu hình StringRedisTemplate cho Redis lab.

Mọi command ghi trong bài chạy trên instance hoặc namespace thử nghiệm riêng. Không cần lưu vị trí người dùng thành member chỉ để thực hiện một lần tìm kiếm; FROMLONLAT cho phép gửi tâm truy vấn trực tiếp.

## 1. Chốt nghĩa của “gần nhất”

Đề bài cơ bản:

```text
Đầu vào:
    longitude, latitude của tâm tìm kiếm
    radiusKm > 0
    limit từ 1 tới giới hạn dịch vụ

Đầu ra:
    tối đa limit đối tượng trong bán kính radiusKm
    sắp xếp khoảng cách tăng dần
    mỗi đối tượng có ID, distanceKm, longitude, latitude
```

“Gần nhất trong 2 km” không đồng nghĩa “tìm ba điểm ở bất cứ đâu trên thế giới”. Nếu trong phạm vi chỉ có hai điểm, trả hai điểm cùng phạm vi đã tìm; không tự thay đổi điều kiện mà không công bố.

Khoảng cách GEO là khoảng cách địa lý theo mô hình Redis, không phải quãng đường lái xe, thời gian giao hàng hay khả năng đi qua một cây cầu. Một điểm bên kia sông có thể gần theo tọa độ nhưng xa theo đường đi.

### 1.1. Các lớp điều kiện

```mermaid
flowchart LR
    A[Tâm, bán kính và số lượng] --> B[GEOSEARCH: ứng viên địa lý]
    B --> C[Đọc metadata theo ID]
    C --> D[Lọc trạng thái, loại và độ mới]
    D --> E[Chọn kết quả theo hợp đồng]
    E --> F[Kiểm tra lại điều kiện khi thực hiện nghiệp vụ]
```

Bài cơ bản tìm trên index tĩnh, không lọc thêm. Phần mở rộng thêm active/freshness để làm rõ vì sao top-k địa lý chưa luôn là top-k hợp lệ về nghiệp vụ.

## 2. Mô hình dữ liệu và tọa độ

### 2.1. Key và member

```text
lab:nearby:{hcm}:geo
lab:nearby:{hcm}:meta
```

Key geo chứa vị trí; member là ID ổn định như point-a. Key meta là Hash, mỗi field là một ID, value chứa metadata JSON nhỏ.

Tag {hcm} giúp hai key cùng slot nếu mở rộng thao tác nhiều key trên Redis Cluster. Nó cũng dồn dữ liệu của vùng này vào cùng slot; không phải cơ chế tự chia tải toàn thành phố.

Không dùng tên hiển thị làm member nếu tên có thể đổi hoặc trùng. Đổi member giống như tạo một ID khác; vị trí cũ có thể bị bỏ lại nếu không xóa.

### 2.2. Thứ tự luôn là longitude rồi latitude

Redis GEO nhận:

```text
longitude latitude member
```

Phạm vi hỗ trợ:

| Giá trị | Miền hợp lệ |
|---|---|
| Longitude | Từ -180 tới 180 độ |
| Latitude | Từ -85.05112878 tới 85.05112878 độ |
| Đơn vị tọa độ | Độ, không phải mét/kilômét |

Ở ví dụ này, longitude khoảng 106.7 và latitude khoảng 10.77. Đảo hai số làm latitude vượt miền hợp lệ. Ở một số khu vực khác, đảo vẫn có thể lọt kiểm tra range nhưng đặt điểm sang nơi sai.

Không truyền NaN, Infinity hoặc chuỗi số theo locale dùng dấu phẩy thập phân. Không dùng latitude 90 chỉ vì nó nằm trong phạm vi địa lý quen thuộc. Xem [GEOADD](https://redis.io/docs/latest/commands/geoadd/).

### 2.3. GEO thực chất nằm trong Sorted Set

TYPE của key GEO là zset. Score được Redis dùng để mã hóa vị trí, không phải khoảng cách tới người dùng.

Do đó:

- ZRANGE theo score không phải truy vấn các điểm gần nhất.
- Không dùng ZADD/ZINCRBY với score nghiệp vụ lên cùng key GEO.
- Không coi WITHHASH là khoảng cách hoặc ID vùng do ứng dụng tự tính.
- Muốn xóa member dùng ZREM; không cần một command GEO delete riêng.

Đây là một index vị trí. Metadata, trạng thái phục vụ và lịch sử di chuyển cần mô hình bổ sung.

## 3. Chuẩn bị bộ dữ liệu tái hiện

Tâm truy vấn giả:

```text
longitude = 106.7009
latitude = 10.7769
```

Các điểm được đặt cùng longitude để thứ tự khoảng cách dễ kiểm tra:

| ID | Longitude | Latitude | Khoảng cách xấp xỉ tới tâm |
|---|---:|---:|---:|
| point-a | 106.7009 | 10.7779 | 0.11 km |
| point-b | 106.7009 | 10.7809 | 0.44 km |
| point-c | 106.7009 | 10.7869 | 1.11 km |
| point-d | 106.7009 | 10.8069 | 3.34 km |
| point-e | 106.7009 | 10.8369 | 6.67 km |

Các khoảng trên chỉ để kiểm tra cỡ lớn/thứ tự; không phải output byte chính xác cần assert.

Trước khi seed, kiểm tra namespace lab chưa chứa dữ liệu ngoài fixture. Nếu cần reset, chỉ xóa đúng các key lab đã xác minh thuộc bài tập; không dùng FLUSHDB/FLUSHALL.

### 3.1. Nạp vị trí

Trong redis-cli:

```text
GEOADD lab:nearby:{hcm}:geo 106.7009 10.7779 point-a 106.7009 10.7809 point-b 106.7009 10.7869 point-c 106.7009 10.8069 point-d 106.7009 10.8369 point-e
TYPE lab:nearby:{hcm}:geo
ZCARD lab:nearby:{hcm}:geo
```

Với key trống, GEOADD thêm năm member; TYPE trả zset và ZCARD trả 5.

GEOADD cùng member sẽ cập nhật vị trí, không tạo thêm một bản ghi trùng ID. Giá trị trả mặc định đếm member mới thêm; cập nhật có thể trả 0 mà vẫn thành công. Option CH thay cách đếm sang thay đổi. NX/XX dùng cho các điều kiện tạo/cập nhật tương ứng.

### 3.2. Nạp metadata nhỏ

```text
HSET lab:nearby:{hcm}:meta point-a '{"name":"Point A","active":true,"category":"pickup"}' point-b '{"name":"Point B","active":true,"category":"pickup"}' point-c '{"name":"Point C","active":true,"category":"pickup"}' point-d '{"name":"Point D","active":true,"category":"pickup"}' point-e '{"name":"Point E","active":true,"category":"pickup"}'
```

JSON là hợp đồng value của field Hash trong lab, không phải Redis tự hiểu active/category để lọc trong GEOSEARCH.

Hai lần seed trên phù hợp với fixture tĩnh khi chưa có reader/writer cạnh tranh. Ở hệ thống đang phục vụ, cập nhật vị trí và metadata cần giao thức nhất quán; không tự coi hai command độc lập là một transaction.

## 4. Kiểm tra vị trí và khoảng cách nền

### 4.1. GEOPOS

```text
GEOPOS lab:nearby:{hcm}:geo point-a point-b missing-point
```

Kỳ vọng có tọa độ cho hai ID đầu và nil cho ID thiếu. Redis mã hóa vị trí với độ phân giải hữu hạn, nên tọa độ đọc lại có thể khác một lượng nhỏ ở phần thập phân so với đầu vào.

Không assert chuỗi tọa độ phải giống nguyên văn input. Dùng dung sai phù hợp mục tiêu bài và kiểm tra không bị đảo longitude/latitude. Xem [GEOPOS](https://redis.io/docs/latest/commands/geopos/).

### 4.2. GEODIST

```text
GEODIST lab:nearby:{hcm}:geo point-a point-b km
GEODIST lab:nearby:{hcm}:geo point-a point-b m
GEODIST lab:nearby:{hcm}:geo point-a missing-point km
```

Khoảng cách a-b khoảng 0.33 km hoặc khoảng 330 m; đây không phải khoảng cách a tới tâm truy vấn.

Nếu một trong hai member thiếu, GEODIST trả nil, không phải 0. Luôn ghi rõ đơn vị trong response của ứng dụng.

Redis tính trên mô hình Trái Đất hình cầu; tài liệu nêu sai số có thể tới khoảng 0.5% ở các trường hợp biên. Không dùng kết quả như đo đạc chính xác tuyệt đối. Xem [GEODIST](https://redis.io/docs/latest/commands/geodist/).

## 5. Truy vấn gần nhất trong bán kính

### 5.1. Ba điểm gần nhất trong 2 km

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 2 km ASC COUNT 3 WITHDIST WITHCOORD
```

Kỳ vọng theo thứ tự:

```text
point-a: khoảng 0.11 km
point-b: khoảng 0.44 km
point-c: khoảng 1.11 km
```

Mỗi phần tử có member, distance và coordinate theo các option yêu cầu. Distance dùng cùng đơn vị với bán kính. Không parse array như danh sách ID phẳng sau khi đã thêm WITHDIST/WITHCOORD.

Các điều kiện của lời hứa “gần nhất” ở đây là:

1. Tâm và index đúng.
2. Vùng tìm là vòng tròn 2 km.
3. Có ASC để sắp theo khoảng cách tăng.
4. Có COUNT 3 để giới hạn kết quả.
5. Không dùng ANY để dừng sớm sau một số ứng viên bất kỳ.

Tham chiếu cú pháp và semantics tại [GEOSEARCH](https://redis.io/docs/latest/commands/geosearch/).

### 5.2. Không đủ số lượng không phải lỗi Redis

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 0.2 km ASC COUNT 3 WITHDIST
```

Chỉ point-a nằm trong khoảng 200 m của fixture. Trả một điểm là đúng; COUNT không yêu cầu Redis tìm đủ ba bằng cách mở rộng bán kính.

Nếu sản phẩm muốn tăng phạm vi khi thiếu, cần policy rõ: bán kính ban đầu, cách tăng, bán kính tối đa, timeout và thông báo phạm vi cuối. Không trả kết quả 10 km nhưng vẫn ghi “trong 2 km”.

### 5.3. COUNT ANY thay đổi điều gì?

So sánh trong lab:

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 10 km ASC COUNT 3 ANY WITHDIST
```

ANY cho phép dừng khi tìm đủ số lượng, nên tập kết quả không được dùng để cam kết là ba điểm gần nhất trong toàn vùng. Việc có ASC không biến một tập ứng viên được chọn sớm thành top-3 đầy đủ của cả vùng.

Có thể một fixture nhỏ vẫn trả giống truy vấn chính xác. Điều đó không chứng minh hai semantics tương đương. Test phải kiểm tra hợp đồng, không dựa vào may mắn của một lần chạy.

COUNT nhỏ cũng không bảo đảm truy vấn chính xác rẻ: không có ANY, server vẫn có thể phải xét nhiều điểm trong vùng trước khi chọn top-k.

### 5.4. Khoảng cách bằng nhau và tie

Hai ID có thể cùng tọa độ hoặc cùng khoảng cách. Không dựa vào thứ tự ID trong các tie nếu API chưa định nghĩa.

Nếu sản phẩm cần tie-break theo ID, có thể sắp ở ứng dụng trên một tập ứng viên đủ bao phủ. Chỉ sắp lại ba phần tử sau COUNT 3 không bảo đảm tie ở ranh giới bị loại đã được xét. Cần công bố policy tie hoặc thu đủ các ứng viên liên quan.

## 6. Tâm là member có sẵn và vùng hình chữ nhật

### 6.1. FROMMEMBER

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMMEMBER point-b BYRADIUS 1 km ASC COUNT 3 WITHDIST
```

Dùng vị trí point-b làm tâm, không dùng tọa độ người dùng ở phần trước. Kết quả có thể chứa chính point-b với khoảng cách 0.

Nếu tìm “ba đối tượng khác gần point-b”, cần loại chính nó và bảo đảm thu đủ ứng viên. Lấy COUNT 3 rồi bỏ self có thể chỉ còn hai. Với dữ liệu và hợp đồng phù hợp, lấy thêm ứng viên rồi lọc; vẫn phải xét điều kiện khác nếu có.

Member tâm thiếu phải được xử lý như đầu vào/tham chiếu không hợp lệ theo kết quả command, không tự biến thành tọa độ 0,0.

### 6.2. BYBOX

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYBOX 2 2 km ASC WITHDIST
```

BYBOX nhận chiều rộng và chiều cao của hộp theo đơn vị chỉ định; không nhận cặp min/max longitude/latitude. Hộp 2 km x 2 km không giống vòng tròn bán kính 2 km.

Với fixture cùng longitude, point-c cách tâm khoảng 1.11 km về phía bắc nên có thể nằm ngoài hộp cao 2 km dù nó ở trong vòng tròn 2 km.

Chọn hình tìm theo yêu cầu. Không dùng box để thay circle rồi coi tập kết quả luôn giống nhau.

## 7. Lấy metadata và tìm đối tượng hợp lệ gần nhất

### 7.1. Đọc theo danh sách ID trả về

Với kết quả a, b, c:

```text
HMGET lab:nearby:{hcm}:meta point-a point-b point-c
```

Ghép metadata theo thứ tự ID yêu cầu. Nếu field thiếu hoặc JSON sai, phân loại dữ liệu index không nhất quán; không trả một object rỗng như điểm hợp lệ.

Một query GEO và HMGET kế tiếp không phải snapshot nguyên tử chung. Metadata có thể đổi giữa hai lệnh. Với điểm nhận hàng tĩnh, ứng dụng có thể chấp nhận mức nhất quán đó; với phân công tài xế/đặt chỗ, phải kiểm tra lại điều kiện ở bước thực hiện nghiệp vụ.

### 7.2. Bẫy lọc sau COUNT

Đánh dấu a không hoạt động:

```text
HSET lab:nearby:{hcm}:meta point-a '{"name":"Point A","active":false,"category":"pickup"}'
```

Yêu cầu mới: “ba điểm active gần nhất trong 5 km”.

Nếu GEOSEARCH ASC COUNT 3 trả a, b, c rồi ứng dụng bỏ a, chỉ còn b, c. Nhưng d cách khoảng 3.34 km vẫn là ứng viên active hợp lệ trong 5 km.

Bản tham khảo dễ kiểm tra trên fixture nhỏ:

```text
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 5 km ASC WITHDIST
HMGET lab:nearby:{hcm}:meta point-a point-b point-c point-d
```

Lọc active rồi lấy ba đầu sẽ cho b, c, d. Không lấy toàn bộ vùng lớn theo cách này trong production mà thiếu giới hạn tài nguyên.

### 7.3. Cách xử lý khi dataset lớn hơn

Có thể chọn một trong các thiết kế:

| Thiết kế | Đánh đổi |
|---|---|
| GEO riêng cho tập eligible | Query đơn giản; phải đồng bộ membership khi trạng thái đổi |
| Lấy ứng viên tăng dần có giới hạn | Ít thay mô hình; phải xử lý thiếu/truncated và nhiều lượt đọc |
| Query/read/filter có kiểm soát trong script | Nhất quán tại server; phải giới hạn số ứng viên và thời gian |
| Dùng hệ truy vấn có thuộc tính không gian kết hợp | Phù hợp filter phức tạp; có thêm hệ thống/chỉ mục cần vận hành |

Với cách tăng ứng viên, bắt đầu một COUNT lớn hơn k, lọc, rồi tăng nếu thiếu; không dùng ANY nếu vẫn cam kết gần nhất. Có ngân sách tối đa và cờ mô tả “đã hết vùng” hay “dừng vì ngân sách”.

Một tập vừa đủ ứng viên không chứng minh mọi metadata đã nhất quán tại cùng thời điểm. Cần công bố semantics đọc và kiểm tra lại trước hành động có cạnh tranh.

Không đổi yêu cầu thành “có tối đa ba điểm bất kỳ” mà vẫn đặt nhãn “ba điểm active gần nhất”.

## 8. Cập nhật và xóa đối tượng

### 8.1. Di chuyển một member

Trên fixture lab:

```text
GEOADD lab:nearby:{hcm}:geo CH 106.7009 10.77695 point-d
ZCARD lab:nearby:{hcm}:geo
GEOSEARCH lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 2 km ASC COUNT 3 WITHDIST
```

Point-d chuyển tới rất gần tâm, nên thứ tự thay đổi. ZCARD vẫn là 5 nếu không có thao tác khác.

Nếu tiếp tục các bài dựa trên vị trí ban đầu, đưa d về 10.8069 bằng GEOADD trước. Ghi rõ fixture trước mỗi ca để không nhầm lỗi query với dữ liệu lab đã đổi.

### 8.2. Xóa bằng ZREM

```text
ZREM lab:nearby:{hcm}:geo point-e
HDEL lab:nearby:{hcm}:meta point-e
GEOPOS lab:nearby:{hcm}:geo point-e
```

GEOPOS sau đó trả nil cho e. ZREM loại member khỏi index; HDEL xử lý metadata riêng. Xem [ZREM](https://redis.io/docs/latest/commands/zrem/).

Hai lệnh xóa riêng có thể để trạng thái lệch nếu bị ngắt. Trong hệ thống thật, cần giao thức cập nhật/xóa trên các key liên quan, kiểm tra lỗi và cơ chế đối soát.

### 8.3. Giao thức nhất quán cho writer

Một writer có thể cần cập nhật GEO, metadata và last_seen. Pipeline chỉ giảm số lượt mạng, không làm nhóm lệnh thành nguyên tử.

MULTI/EXEC hoặc script có thể bảo vệ sự xen kẽ khi thiết kế đúng. Tuy vậy, lỗi runtime không có rollback chung cho mọi thao tác đã chạy. Kiểm tra input, type và các điều kiện dễ lỗi trước đường ghi, đồng thời có xử lý lỗi/repair.

Trong Cluster, các key của thao tác nguyên tử phải phù hợp ràng buộc slot, và script phải khai báo các key truy cập. Không dựng key tùy ý từ ID vừa tìm trong script rồi coi khai báo một key GEO là đủ.

## 9. Đối tượng di động: vị trí gần nhưng đã cũ

Phần cơ bản dùng điểm tĩnh. Nếu chuyển sang tài xế hoặc thiết bị, tọa độ phải đi cùng độ mới.

Ví dụ thêm:

```text
lab:nearby:{hcm}:last-seen
```

Đây là Sorted Set riêng: member là ID, score là timestamp nhận hợp lệ theo policy. Nó không dùng chung score với key GEO.

### 9.1. Không EXPIRE cả index để hết hạn một người

Ở mốc Redis 7.2, TTL của key GEO áp lên toàn bộ Sorted Set. EXPIRE key geo 30 sẽ làm cả index hết hạn, không chỉ member vừa cập nhật.

Metadata key của một đối tượng hết hạn cũng không tự xóa member trong GEO. Cần lọc freshness và cleanup được thiết kế riêng. Xem [EXPIRE](https://redis.io/docs/latest/commands/expire/).

### 9.2. Lọc và dọn phải tính cạnh tranh

Giả sử chính sách chỉ nhận vị trí cập nhật trong 30 giây. Một ứng viên địa lý rất gần nhưng last_seen quá cũ phải bị loại.

Bẫy COUNT vẫn xuất hiện: top-3 địa lý đều stale có thể che những đối tượng fresh ở xa hơn nhưng vẫn trong bán kính. Thiết kế eligible index hoặc cơ chế lấy ứng viên phải xét điều đó.

Cleanup đọc “đã cũ”, nhưng trước lúc ZREM có thể có update mới. Vì vậy, thao tác xóa cần kiểm tra lại timestamp/version phù hợp trước khi loại cả GEO/metadata/freshness. Không xóa mù từ danh sách stale đã thu từ lâu.

### 9.3. Thứ tự bản tin vị trí

Một telemetry cũ tới muộn có thể ghi đè vị trí mới. Chỉ dùng “request tới sau thắng” chưa chắc đúng.

Cần sequence/generation hoặc timestamp nguồn theo hợp đồng tin cậy và kiểm tra cập nhật nguyên tử. Đồng hồ thiết bị, reboot thiết bị và duplicate request đều phải được xem xét. Vị trí gần nhất chỉ có ý nghĩa nếu index phản ánh trạng thái đủ mới theo policy.

## 10. Tích hợp Java cho truy vấn cơ bản

Lớp sau truy vấn top-k địa lý trên một index, không áp dụng filter metadata. Các giới hạn radius 20 km và limit 50 là policy mẫu của dịch vụ lab.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.geo.Distance;
import org.springframework.data.geo.GeoResult;
import org.springframework.data.geo.GeoResults;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.connection.RedisGeoCommands;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.domain.geo.GeoReference;

public final class NearbyPointService {
    private static final String GEO_KEY = "lab:nearby:{hcm}:geo";
    private final StringRedisTemplate redis;

    public NearbyPointService(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public List<NearbyPoint> find(
            double longitude, double latitude,
            double radiusKm, int limit) {
        requireCoordinate(longitude, latitude);
        if (!Double.isFinite(radiusKm) || radiusKm <= 0
                || radiusKm > 20 || limit < 1 || limit > 50) {
            throw new IllegalArgumentException("Invalid nearby query");
        }

        RedisGeoCommands.GeoSearchCommandArgs args =
            RedisGeoCommands.GeoSearchCommandArgs.newGeoSearchArgs()
                .includeDistance()
                .includeCoordinates()
                .sortAscending()
                .limit(limit, false);

        GeoResults<RedisGeoCommands.GeoLocation<String>> result =
            redis.opsForGeo().search(
                GEO_KEY,
                GeoReference.<String>fromCoordinate(longitude, latitude),
                new Distance(radiusKm, Metrics.KILOMETERS),
                args);

        if (result == null) {
            throw new IllegalStateException("Missing geo query result");
        }

        List<NearbyPoint> points = new ArrayList<>();
        for (GeoResult<RedisGeoCommands.GeoLocation<String>> hit : result) {
            RedisGeoCommands.GeoLocation<String> location = hit.getContent();
            Point point = location.getPoint();
            if (point == null || hit.getDistance() == null) {
                throw new IllegalStateException("Incomplete geo result");
            }
            points.add(new NearbyPoint(
                location.getName(),
                hit.getDistance().getValue(),
                point.getX(),
                point.getY()));
        }
        return List.copyOf(points);
    }

    private static void requireCoordinate(double lon, double lat) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878) {
            throw new IllegalArgumentException("Invalid coordinate");
        }
    }

    public record NearbyPoint(
        String id,
        double distanceKm,
        double longitude,
        double latitude
    ) {}
}
```

Point.x là longitude, Point.y là latitude theo hợp đồng ví dụ. Distance dùng KILOMETERS; kết quả WITHDIST đi cùng đơn vị đó.

`limit(limit, false)` giữ ANY tắt. Không đổi sang true chỉ để giảm latency mà không đổi lời hứa kết quả.

Các API được mô tả tại [GeoOperations 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/GeoOperations.html), [GeoReference 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/domain/geo/GeoReference.html) và [GeoSearchCommandArgs 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/RedisGeoCommands.GeoSearchCommandArgs.html).

Ví dụ dùng luồng đồng bộ bình thường. Null placeholder trong pipeline/transaction không được hiểu như “không có điểm gần”. Empty result hợp lệ khác exception hoặc result không có theo hợp đồng API.

### 10.1. Trách nhiệm chưa nằm trong lớp Java này

- Chọn index theo phạm vi/tenant đã được phép truy cập.
- Đọc và kiểm tra metadata.
- Lọc active, category hoặc freshness.
- Mô tả truncated/exhausted nếu dùng ngân sách ứng viên.
- Xử lý lỗi kết nối, WRONGTYPE và timeout.
- Kiểm tra lại điều kiện trước đặt chỗ/phân công.
- Kiểm soát lưu log vị trí và retention theo nhu cầu sản phẩm.

Không bắt mọi exception rồi trả List.of(); cách đó làm outage hoặc dữ liệu sai trông như khu vực không có đối tượng.

### 10.2. Gợi ý response của ứng dụng

```json
{
  "radiusKm": 2.0,
  "distanceUnit": "km",
  "ordering": "distance_ascending",
  "items": [
    {
      "id": "point-a",
      "distanceKm": 0.11,
      "longitude": 106.7009,
      "latitude": 10.7779
    }
  ]
}
```

Đây là shape minh họa, không phải response đầy đủ của fixture ba điểm. Giá trị hiển thị có thể được làm tròn; thứ tự/chọn ứng viên nên dùng giá trị nội bộ trước làm tròn.

Nếu thuật toán dừng vì ngân sách, cần trường mô tả điều đó. Đừng dùng cùng một response để ám chỉ “không có thêm điểm” khi thực tế chưa xét hết phạm vi.

## 11. Lưu kết quả truy vấn khi cần

GEOSEARCHSTORE có thể lưu một tập kết quả vào key đích. Ví dụ lab:

```text
GEOSEARCHSTORE lab:nearby:{hcm}:query:q-001 lab:nearby:{hcm}:geo FROMLONLAT 106.7009 10.7769 BYRADIUS 5 km ASC COUNT 3 STOREDIST
ZRANGE lab:nearby:{hcm}:query:q-001 0 -1 WITHSCORES
EXPIRE lab:nearby:{hcm}:query:q-001 30
```

Với STOREDIST, score của key đích là khoảng cách theo đơn vị truy vấn. Nó là Sorted Set xếp hạng theo khoảng cách, không còn là index GEO theo score mã hóa tọa độ.

Nếu không có STOREDIST, command lưu thông tin vị trí địa lý của kết quả. Không trộn hai kiểu key rồi dùng GEOSEARCH lên một Sorted Set có score là distance. Xem [GEOSEARCHSTORE](https://redis.io/docs/latest/commands/geosearchstore/).

### 11.1. Key kết quả có vòng đời riêng

Key q-001 phải riêng cho request/phiên phù hợp, không dùng một tên cố định cho mọi người dùng. Tập lưu không tự cập nhật khi nguồn di chuyển.

Ghi kết quả rồi EXPIRE là hai bước trong ví dụ lab. Nếu ứng dụng ngắt giữa hai bước, key tạm có thể không được dọn. Triển khai thật cần giao thức tạo cùng TTL phù hợp và retention/giới hạn số key.

Key nguồn và đích cần đáp ứng ràng buộc multi-key của topology. Hash tag trong ví dụ giúp minh họa cùng slot, nhưng không thay thiết kế phân vùng.

Không lưu mọi kết quả nếu chỉ cần trả một response nhỏ; nó tạo thêm ghi, bộ nhớ và trách nhiệm cleanup.

## 12. Hiệu năng và mở rộng phạm vi

### 12.1. COUNT không phải giới hạn công việc tuyệt đối

Query một bán kính lớn ở vùng dày đặc có thể tốn đáng kể dù COUNT chỉ là 3. Server cần tìm/xếp ứng viên theo semantics đã chọn.

Đặt giới hạn bán kính và số lượng theo sản phẩm, đo latency trên phân bố dữ liệu thật và quan sát số ứng viên. Không chỉ benchmark năm điểm lab rồi suy ra chi phí cho hàng triệu đối tượng.

Metadata fetch cũng là một phần của chi phí. Dùng batch đọc theo ID cần thiết thay vì N lượt mạng tuần tự; pipeline/batch giảm overhead nhưng không tạo snapshot chung.

### 12.2. Tìm khi không đủ k

Một chiến lược tăng bán kính cần:

```text
r0: bán kính ban đầu
rMax: bán kính tối đa
quy tắc tăng r
deadline của request
ngân sách ứng viên và lượt truy vấn
policy khi vẫn thiếu kết quả
```

Dùng cùng tâm, đơn vị và filter khi tăng. Dữ liệu di động có thể đổi giữa các lượt; không mô tả nhiều lần query như một snapshot duy nhất.

Nếu đã có đủ k ứng viên hợp lệ trong phạm vi đã xét một cách đầy đủ, các điểm ngoài bán kính đó xa hơn về hình học. Nhưng điều này chỉ đúng theo tập index/filter và thời điểm đang được xét; không tự bao trùm partition bị bỏ quên.

### 12.3. Chia nhiều index

Một key GEO chỉ thuộc một shard. Khi chia theo thành phố/vùng/tenant, cần truy vấn mọi partition có thể giao với vùng tìm.

Tìm ở một vùng chứa tâm nhưng bỏ vùng sát biên có thể bỏ lỡ đối tượng gần nhất nằm ngay bên kia ranh giới. Cần chiến lược bao phủ, gộp ID trùng nếu có và sắp lại bằng khoảng cách cùng tâm/đơn vị.

Di chuyển đối tượng qua partition có thể tạo khoảng thiếu hoặc bản sao. Phải có protocol chuyển và đối soát. Không dùng score geohash của các index làm thước đo để merge top-k.

### 12.4. Khi nào cần công cụ không gian khác?

Redis GEO phù hợp với truy vấn điểm trong circle/box và cập nhật vị trí nhanh theo mô hình này.

Nếu bài toán cần polygon phức tạp, hệ tọa độ khác, tuyến đường, giao thông hoặc truy vấn thuộc tính không gian phong phú, cần đánh giá một hệ hỗ trợ đúng mô hình. Đừng bù bằng cách lấy cả dataset rồi tính mọi thứ ở một script Redis dài.

## 13. Các lỗi phải chủ động tái hiện

| Lỗi | Triệu chứng cần nhận ra |
|---|---|
| Đảo latitude/longitude | Bị từ chối hoặc điểm nằm sai khu vực |
| Nhầm m và km | Kết quả quá ít hoặc phạm vi quá rộng |
| Không ASC | Không có hợp đồng thứ tự gần trước |
| Dùng ANY cho top-k chính xác | Tập có thể bỏ điểm gần hơn |
| ZRANGE trên GEO để tìm gần | Thứ tự score không phải distance |
| ID theo tên hiển thị | Rename tạo member mới, điểm cũ còn lại |
| GEOADD trả 0 bị coi là thất bại | Cập nhật member cũ bị báo lỗi giả |
| Key metadata thiếu | Index trả ID không dựng được object hợp lệ |
| Filter active sau COUNT k | Thiếu các đối tượng hợp lệ ở phía sau |
| EXPIRE key GEO cho một member | Cả index có thể hết hạn |
| Cleanup stale không kiểm tra lại | Xóa đối tượng vừa có vị trí mới |
| GEOSEARCHSTORE STOREDIST dùng lại làm GEO | Score không còn mang tọa độ |
| Bắt lỗi Redis thành kết quả rỗng | Outage bị hiểu là không có điểm |
| Chỉ tìm một partition sát biên | Bỏ sót điểm gần thuộc vùng bên cạnh |

Mỗi ca cần ghi input, command/API, trạng thái fixture, kết quả và giải thích. Không chỉ ghi “test fail” mà thiếu điều kiện tái hiện.

## 14. Tiêu chí nghiệm thu và bài nộp

### 14.1. Kiểm tra chức năng cơ bản

Trên fixture ban đầu:

1. GEO index có năm ID, metadata có đủ các ID tương ứng.
2. GEOPOS giữ đúng cỡ/chiều tọa độ trong dung sai.
3. Truy vấn 2 km, ASC COUNT 3 không ANY trả a, b, c theo khoảng cách.
4. Truy vấn 0.2 km chỉ trả a.
5. GEODIST và WITHDIST được giải thích đúng tâm và đơn vị.
6. Cập nhật d làm thay đổi thứ tự mà không tăng cardinality.
7. ZREM loại đúng member, không xóa cả index.
8. Java query trả cùng tập ID với CLI trên cùng fixture.

Không assert số thập phân output phải giống tuyệt đối. Dùng dung sai có ý nghĩa, chọn điểm cách ranh giới đủ xa và kiểm tra thứ tự rõ ràng. Với tie, kiểm tra tập/policy đã định nghĩa thay vì thứ tự ngẫu nhiên.

### 14.2. Kiểm tra điều kiện mở rộng

- a inactive trong phạm vi 5 km phải cho b, c, d khi yêu cầu ba điểm active.
- Một ứng viên stale phải bị loại theo cutoff đã chốt.
- Metadata thiếu/sai format được phân loại, không thành object hợp lệ.
- Budget hết phải được báo khác với vùng thực sự không còn ứng viên.
- Invalid coordinate, NaN/Infinity, radius hoặc limit ngoài policy bị từ chối.
- Query trên key sai Redis type không biến thành response rỗng.
- Dữ liệu cạnh tranh được kiểm tra lại ở bước đặt chỗ/phân công.

Không cần triển khai tất cả phương án mở rộng cùng lúc. Chọn một thuật toán filter/freshness, nêu rõ đảm bảo và giới hạn rồi kiểm tra đúng các điều đó.

### 14.3. Phần giải thích bắt buộc

Người học nộp:

- Key schema và hợp đồng member/metadata/đơn vị.
- Transcript CLI cùng kết quả top-k.
- Java query và cách kiểm soát input.
- Một ca ANY và giải thích vì sao không dùng để hứa top-k đầy đủ.
- Một ca filter sau COUNT gây thiếu kết quả cùng cách sửa.
- Thiết kế cập nhật/xóa/freshness và xử lý cạnh tranh.
- Kế hoạch giới hạn radius, candidate budget và partition.
- Quy tắc cleanup chỉ các key lab đã tạo.

Các câu hỏi tự kiểm tra:

1. Vì sao GEO là zset nhưng không thể dùng ZRANGE để tìm điểm gần nhất?
2. ASC COUNT 3 ANY có đủ để hứa ba điểm gần nhất không?
3. Vì sao metadata active cần tham gia trước khi chốt top-k hợp lệ?
4. Nếu không có điểm trong 2 km, điều gì vẫn chưa được kết luận?
5. Vì sao TTL của key GEO không phải TTL từng đối tượng?
6. Cần làm gì khi một đối tượng vừa stale vừa có bản tin mới tới?
7. Khoảng cách địa lý khác thời gian giao hàng như thế nào?
8. Khi chia index theo vùng, truy vấn sát biên cần bao phủ gì?

Bài đạt yêu cầu phải nối được tọa độ, phạm vi, thứ tự, tính hợp lệ và độ mới thành một hợp đồng kết quả rõ ràng. Command trả được vài ID mới chỉ là bước đầu.
