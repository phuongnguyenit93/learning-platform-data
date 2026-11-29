# GEOSEARCH và GEOSEARCHSTORE trong Redis

Một ứng dụng đặt xe, giao hàng, tìm cửa hàng hoặc tra cứu thiết bị tại hiện trường thường phải trả lời hai câu hỏi: **“Những địa điểm nào nằm gần vị trí này?”** và **“Có thể lưu lại tập địa điểm đã lọc để tiếp tục xử lý không?”**. Trong Redis, hai lệnh **GEOSEARCH** và **GEOSEARCHSTORE** đáp ứng lần lượt nhu cầu truy vấn địa lý và lưu kết quả truy vấn.

Hai lệnh không phải một hệ quản trị bản đồ đầy đủ. Redis lưu tọa độ theo dạng mã địa lý (geohash) trong **Sorted Set**, thực hiện tìm ứng viên dựa trên ô địa lý rồi lọc theo khoảng cách hoặc khung chữ nhật. Hiểu cách tìm tâm, hình dạng vùng tìm kiếm, độ chính xác của score, cách chọn phần tử bằng **COUNT ANY** và ý nghĩa của **STOREDIST** là điều kiện để xây dựng tính năng chính xác, dễ vận hành.

Bài thuộc chương **Dữ liệu địa lý** của module Redis, sử dụng các ví dụ Redis CLI, thiết kế khóa và Java/Spring Data Redis; đồng thời liên hệ với TTL, Sorted Set, Redis Cluster, an toàn dữ liệu vị trí và xử lý tải cao.

## 1. Bài toán và mô hình dữ liệu

Giả sử một dịch vụ giao hàng muốn lưu các điểm nhận hàng. Với mỗi điểm có:

- **ID** ổn định, ví dụ **site:A**, **site:B** hoặc **site:C**.
- **Longitude** (kinh độ), ví dụ 106.7000.
- **Latitude** (vĩ độ), ví dụ 10.7800.
- Metadata không gian như tên, địa chỉ, trạng thái hoạt động và loại cửa hàng.

Redis Geo lưu thành viên cùng tọa độ trong một key:

~~~text
Key: geo:{city-demo}:sites

Member    Longitude    Latitude
site:A    106.7000     10.7800
site:B    106.7050     10.7820
site:C    106.7300     10.8000
site:D    106.8000     10.9000
~~~

Các tọa độ trên **chỉ để thực hành**, không đại diện cho những doanh nghiệp hoặc địa điểm thực tế. Với tâm gần site:A, site:B ở khoảng vài trăm mét, site:C xa hơn vài kilomet, còn site:D cách nhiều kilomet.

Có thể mô tả luồng truy vấn:

~~~mermaid
flowchart LR
    A["Ứng dụng gửi vị trí / điểm tâm"] --> B["GEOSEARCH"]
    B --> C["Redis chọn ứng viên theo geohash"]
    C --> D["Lọc theo bán kính hoặc hộp"]
    D --> E["Sắp xếp / giới hạn kết quả"]
    E --> F["Trả danh sách member"]
    E --> G["GEOSEARCHSTORE: lưu Sorted Set đích"]
    F --> H["Tra metadata trong Hash / database"]
~~~

Redis Geo **không tự lưu tên cửa hàng, giờ mở cửa hoặc địa chỉ đầy đủ** vào mỗi member. Nên dùng Geo làm **chỉ mục vị trí**, còn metadata nằm ở Hash, String, database hoặc một hệ thống tìm kiếm thích hợp.

## 2. Chuẩn bị dữ liệu bằng GEOADD

Trước khi gọi GEOSEARCH, cần tạo vị trí:

~~~redis
GEOADD key longitude latitude member [longitude latitude member ...]
~~~

Ví dụ:

~~~bash
redis-cli DEL 'geo:{city-demo}:sites'

redis-cli GEOADD 'geo:{city-demo}:sites' \
  106.7000 10.7800 site:A \
  106.7050 10.7820 site:B \
  106.7300 10.8000 site:C \
  106.8000 10.9000 site:D
# (integer) 4 nếu ban đầu chưa có member nào
~~~

**Thứ tự đối số là kinh độ rồi vĩ độ**: longitude trước, latitude sau. Nhiều API địa lý ở các hệ thống khác lại biểu diễn tọa độ theo (latitude, longitude), nên cần thống nhất và kiểm tra ngay tại biên hệ thống.

Một số lệnh hỗ trợ kiểm tra:

~~~bash
redis-cli GEOPOS 'geo:{city-demo}:sites' site:A site:B
redis-cli GEODIST 'geo:{city-demo}:sites' site:A site:B km
redis-cli GEOHASH 'geo:{city-demo}:sites' site:A
redis-cli TYPE 'geo:{city-demo}:sites'
~~~

Kết quả **TYPE** là **zset** vì Redis hiện thực cấu trúc địa lý bằng Sorted Set. GEOADD lưu một mã geohash số nguyên trong score, không lưu khoảng cách tới một tâm cố định. Vì vậy:

- **ZSCORE** trên key Geo trả mã điểm geohash đã mã hóa, **không phải số kilomet**.
- **GEOHASH** trả chuỗi geohash theo biểu diễn riêng, khác với số từ **ZSCORE**.
- **GEOPOS** trả tọa độ đã được Redis mã hóa và giải mã, có thể hơi lệch tọa độ đầu vào vì lượng tử hóa.

### 2.1. Một member chỉ có một vị trí hiện hành

~~~bash
redis-cli GEOADD 'geo:{city-demo}:sites' 106.7060 10.7830 site:B
redis-cli GEOPOS 'geo:{city-demo}:sites' site:B
~~~

GEOADD cùng member **cập nhật tọa độ của member đó**, không tạo hai site:B trong một key. Nếu cần lịch sử di chuyển của một tài xế hoặc thiết bị, chỉ một key Geo theo vị trí hiện tại là không đủ: cần kho lưu lịch sử hoặc cơ chế event phù hợp.

### 2.2. Phạm vi tọa độ được hỗ trợ

Redis sử dụng không gian mã hóa geohash có giới hạn theo Web Mercator. Kinh độ hợp lệ thường thuộc khoảng **-180 đến +180 độ**; vĩ độ được hỗ trợ xấp xỉ **-85,05112878 đến +85,05112878 độ**. Tọa độ vượt miền này bị từ chối.

Geo index không thích hợp để lưu điểm chính xác cực địa ngoài miền vĩ độ hỗ trợ. Nó cũng không phải hệ tọa độ địa phương tùy ý: nếu dữ liệu đầu vào là VN-2000, UTM hoặc tọa độ pixel của bản đồ, phải chuyển đổi sang longitude/latitude tương thích trước khi GEOADD.

## 3. GEOSEARCH: cú pháp tổng quát

Lệnh **GEOSEARCH** xuất hiện từ **Redis 6.2** và tìm các member trong vùng địa lý quanh một tâm.

~~~redis
GEOSEARCH key
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI]
  [ASC | DESC]
  [COUNT count [ANY]]
  [WITHCOORD]
  [WITHDIST]
  [WITHHASH]
~~~

Dòng trên được xuống dòng để dễ đọc; khi gọi CLI, có thể nhập thành một dòng.

Mỗi truy vấn cần chọn **một cách xác định tâm** và **một hình dạng vùng tìm kiếm**:

| Nhóm | Lựa chọn | Ý nghĩa |
| --- | --- | --- |
| Tâm | **FROMMEMBER member** | Lấy vị trí hiện tại của member có trong key Geo làm tâm |
| Tâm | **FROMLONLAT lon lat** | Dùng tọa độ do ứng dụng truyền làm tâm |
| Vùng | **BYRADIUS r unit** | Tìm trong hình tròn theo bán kính |
| Vùng | **BYBOX width height unit** | Tìm trong khung có chiều rộng/cao xác định |
| Sắp thứ tự | **ASC** | Kết quả gần tâm trước |
| Sắp thứ tự | **DESC** | Kết quả xa tâm trước |
| Giới hạn | **COUNT n** | Giới hạn tối đa số kết quả trả về |
| Tối ưu | **COUNT n ANY** | Có thể dừng tìm sớm khi đủ ứng viên, không bảo đảm là n kết quả gần nhất |
| Dữ liệu thêm | **WITHDIST** | Trả khoảng cách từ tâm |
| Dữ liệu thêm | **WITHCOORD** | Trả tọa độ của từng member |
| Dữ liệu thêm | **WITHHASH** | Trả giá trị geohash số nguyên dùng làm score |

Nếu không có **ASC** hoặc **DESC**, không nên dựa vào một thứ tự ổn định của kết quả. Để xây dựng API “gần nhất”, hãy dùng **ASC** và xác định rõ chính sách xử lý khi các khoảng cách rất gần nhau.

## 4. Chọn tâm bằng FROMLONLAT

**FROMLONLAT** phù hợp khi tâm là vị trí hiện tại của người dùng, địa chỉ đã geocode hoặc tọa độ từ một request API — và vị trí tâm **không cần tồn tại dưới dạng member trong Redis**.

Ví dụ tìm các site trong bán kính 2 km từ tọa độ 106.7000, 10.7800:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km
~~~

Với dữ liệu thử nghiệm, kết quả sẽ bao gồm những site đủ gần, như **site:A** và **site:B**; site:C và site:D ở xa hơn phạm vi 2 km. **Thứ tự nếu không có ASC/DESC không phải hợp đồng API**.

Sắp xếp theo khoảng cách:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km ASC
~~~

Khi tâm gần site:A, site:A dự kiến đứng trước site:B. Các khoảng cách thực tế do Redis tính từ tọa độ lưu trữ đã được lượng tử hóa; không nên dựa vào con số gần đúng được suy luận bằng mắt để kiểm thử đến từng centimet.

### 4.1. Tâm là vị trí do người dùng gửi lên

Một request API có thể nhận:

~~~json
{
  "longitude": 106.7000,
  "latitude": 10.7800,
  "radiusKm": 2,
  "limit": 10
}
~~~

Ứng dụng nên kiểm tra **giá trị hữu hạn**, giới hạn longitude/latitude, radius dương và limit hợp lý trước khi gọi Redis. Không đưa trực tiếp radius rất lớn hoặc COUNT không giới hạn cho mỗi request công khai.

### 4.2. Tránh nhầm longitude và latitude

Sai:

~~~text
FROMLONLAT 10.7800 106.7000
~~~

Ở đây 106.7000 bị đặt vào vị trí latitude và nằm ngoài miền hợp lệ. Một số trường hợp đảo tọa độ vẫn nằm trong miền cho phép và khó phát hiện hơn, khiến truy vấn trả về địa điểm ở sai vùng. Đặt tên biến rõ ràng như **longitude**, **latitude**, không chỉ **x**, **y** hoặc **coord1**, **coord2**.

## 5. Chọn tâm bằng FROMMEMBER

Khi điểm tâm đã được lưu trong cùng key Geo, dùng:

~~~redis
GEOSEARCH key FROMMEMBER member BYRADIUS radius unit
~~~

Ví dụ:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:A BYRADIUS 2 km ASC
~~~

Redis đọc tọa độ hiện tại của **site:A** làm tâm, rồi tìm các member ở phạm vi đã chọn. Nếu site:A thuộc bán kính, **site:A cũng có thể có mặt trong kết quả** với khoảng cách 0; ứng dụng cần tự loại bỏ nếu bài toán là “các site khác gần A”.

### 5.1. Member tâm phải tồn tại

Nếu **site:missing** chưa có trong key:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:missing BYRADIUS 2 km
~~~

Redis sẽ không tìm được vị trí của member tâm và có thể báo lỗi tương ứng. Điều này **khác** với việc tìm bằng **FROMLONLAT** trong một key trống: vị trí tâm vẫn có sẵn do client cung cấp, nên danh sách kết quả chỉ đơn giản là rỗng.

Ứng dụng cần phân biệt:

- **Member tâm không tồn tại**: dữ liệu định vị tham chiếu chưa sẵn sàng; cần cập nhật hoặc chọn tâm khác.
- **Có tâm nhưng không có site phù hợp**: kết quả tìm kiếm hợp lệ nhưng rỗng.
- **Key Geo bị xóa/evict/hết TTL**: cần khởi tạo lại chỉ mục hoặc trả trạng thái suy giảm dịch vụ theo chính sách.
- **Sai kiểu dữ liệu** tại key Geo: lỗi WRONGTYPE, phải điều tra namespace và thao tác ghi.

### 5.2. Tâm có thể thay đổi khi member di chuyển

Nếu một tài xế được GEOADD lại với tọa độ mới, truy vấn **FROMMEMBER driver:42** sau đó dùng tọa độ mới. Vì vậy hai truy vấn giống hệt nhau có thể trả kết quả khác nhau nếu dữ liệu nguồn cập nhật đồng thời.

Nếu nghiệp vụ cần một tâm cố định tại thời điểm bắt đầu phiên xử lý, lưu tọa độ snapshot và dùng **FROMLONLAT** thay vì để tâm thay đổi ngoài ý muốn.

## 6. BYRADIUS: tìm trong hình tròn

**BYRADIUS** là lựa chọn tự nhiên cho câu hỏi “cách vị trí này không quá N kilomet”.

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 5 km WITHDIST ASC
~~~

Vùng kết quả được xét theo **khoảng cách địa lý từ tâm tới từng điểm**. Redis xử lý trên mặt cầu xấp xỉ với các công thức khoảng cách phù hợp; không coi kinh độ/vĩ độ là trục tọa độ phẳng và tự áp dụng định lý Pythagoras với đơn vị độ.

Đơn vị được hỗ trợ:

| Ký hiệu | Đơn vị |
| --- | --- |
| **m** | Mét |
| **km** | Kilomet |
| **ft** | Feet |
| **mi** | Mile |

Các lựa chọn trên chỉ định **đơn vị của tham số bán kính và khoảng cách đầu ra**, không thay đổi tọa độ địa lý đã lưu.

### 6.1. Kết quả WITHDIST

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMMEMBER site:A BYRADIUS 5 km \
  ASC WITHDIST
~~~

Khi bật WITHDIST, mỗi kết quả gồm **member và khoảng cách đến tâm**. Khoảng cách được trả theo **đơn vị khai báo trong BYRADIUS** (ở đây là km).

Ví dụ về dạng dữ liệu, không phải số đo chính xác của bộ mẫu:

~~~text
site:A -> distance ≈ 0 km
site:B -> distance ≈ 0.6 km
site:C -> distance ≈ 4 km
~~~

Các giá trị nêu trên chỉ để hình dung, phải dùng đầu ra thật của Redis khi viết assertion trong bài kiểm thử.

### 6.2. Kiểm tra yếu tố nghiệp vụ ngoài khoảng cách

Trong ứng dụng giao hàng, “site cách khách dưới 5 km” **không đồng nghĩa** “site có thể giao tới khách trong 5 km đường đi”. Geo Redis ước tính khoảng cách địa lý giữa hai điểm, không tính:

- Đường giao thông một chiều hoặc cấm đường.
- Cầu, sông, đèo, khoảng cách lái xe và thời gian di chuyển thực tế.
- Địa giới phục vụ, khu vực hạn chế hay trạng thái cửa hàng.
- Công suất xử lý đơn, giờ mở cửa, tồn kho.

Cách tiếp cận phù hợp là dùng GEOSEARCH để **lọc ứng viên nhanh**, sau đó kết hợp quy tắc nghiệp vụ hoặc dịch vụ định tuyến khi cần.

## 7. BYBOX: tìm trong khung chữ nhật

**BYBOX width height unit** tìm các điểm nằm trong vùng hình chữ nhật có tâm là vị trí chỉ định.

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYBOX 3 3 km
~~~

Lệnh tìm trong hộp có **chiều rộng 3 km** và **chiều cao 3 km** xung quanh tâm. Không nhầm 3 km là nửa chiều rộng; đó là kích thước toàn vùng.

~~~text
                Bắc
                 ^
      +--------------------+
      |                    |
      |       tâm          |   Chiều cao: 3 km
      |          o         |
      |                    |
      +--------------------+
          Chiều rộng: 3 km
                 |
                 v
                Nam
~~~

**BYRADIUS 3 km** và **BYBOX 3 3 km** là hai vùng khác nhau:

- BYRADIUS 3 km: tập điểm trong một **hình tròn bán kính 3 km**.
- BYBOX 3 3 km: tập điểm trong một **hình chữ nhật có kích thước 3 × 3 km**.

Nếu cùng một đơn vị, hộp 3 × 3 km thường nhỏ hơn đáng kể hình tròn bán kính 3 km; không đổi giữa hai cấu hình mà cho rằng chúng tương đương.

### 7.1. Khi nào BYBOX hữu ích?

- Lọc địa điểm trong khung đang xem trên một bản đồ, nếu khung có thể được mô tả bằng tâm và chiều rộng/cao.
- Tiền xử lý ứng viên trước khi áp thêm polygon hay điều kiện không gian phức tạp.
- Truy vấn khu vực có phạm vi kinh độ/vĩ độ xấp xỉ hình chữ nhật.

**BYBOX không phải truy vấn một đa giác bất kỳ**. Nó cũng không thể hiện chính xác mọi viewport của bản đồ web trong mọi phép chiếu và độ cao vĩ độ; nếu cần kiểm soát ranh giới pháp lý hoặc polygon nhiều cạnh, cần kiểm tra ứng viên qua công cụ địa lý phù hợp.

## 8. Sắp xếp ASC, DESC và nhóm đồng khoảng cách

Mặc định thứ tự kết quả của GEOSEARCH **không nên được xem là ổn định**. Khi cần “gần nhất” hoặc “xa nhất”:

~~~redis
GEOSEARCH key FROMLONLAT lon lat BYRADIUS 5 km ASC
GEOSEARCH key FROMLONLAT lon lat BYRADIUS 5 km DESC
~~~

- **ASC**: khoảng cách nhỏ hơn đứng trước.
- **DESC**: khoảng cách lớn hơn đứng trước.

Đây là khoảng cách tới **tâm tìm kiếm**, không phải điểm số geohash đang nằm trong ZSET.

### 8.1. Các điểm gần như đồng khoảng cách

Khi hai site cách tâm gần bằng nhau:

- Khoảng cách tính từ tọa độ đã lưu có sai số lượng tử hóa.
- Bài toán nghiệp vụ có thể muốn ưu tiên site đang mở, site có tồn kho hoặc site có ID nhỏ.
- Không nên dựa vào thứ tự mặc định của Redis nếu cần quy tắc tie-breaker có thể kiểm chứng.

Nếu thứ tự cuối phải là **distance ASC → priority DESC → site ID ASC**, có thể lấy tập ứng viên phù hợp rồi áp một comparator ở tầng ứng dụng. Cần kiểm tra chi phí xử lý khi tập ứng viên lớn; nếu chỉ lấy COUNT 10 quá sớm, có thể bỏ mất site ưu tiên cao ở khoảng cách ngang nhau. Với yêu cầu nghiêm ngặt, phải định nghĩa ngưỡng khoảng cách được xem là đồng hạng và cách lấy thêm ứng viên ở ranh giới.

### 8.2. BYBOX vẫn có thể dùng ASC/DESC

Dù hình tìm kiếm là chữ nhật, **ASC/DESC vẫn dựa trên khoảng cách từ tâm**, không dựa trên vị trí x/y trong hộp hoặc kinh độ/latitude. Một điểm nằm gần góc hộp có thể xa tâm hơn điểm ở cạnh.

## 9. COUNT và COUNT ANY: giới hạn kết quả đúng mục đích

### 9.1. COUNT n

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km ASC COUNT 2
~~~

Với **ASC COUNT 2**, Redis tìm các điểm phù hợp và trả **tối đa hai kết quả gần tâm nhất** theo cách xếp hạng được yêu cầu, xét trong những điểm đúng phạm vi. Nếu có ít hơn hai điểm hợp lệ, chỉ trả số tìm được.

Không thêm COUNT nếu không thật sự muốn trả toàn bộ các site có thể rất nhiều. Một endpoint công khai có thể đặt **limit tối đa** (ví dụ 50 hoặc 100) và bắt client phân trang/tăng độ phân giải nếu cần.

### 9.2. COUNT n ANY

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km ASC COUNT 2 ANY
~~~

Tùy chọn **ANY** cho phép Redis dừng tìm sớm sau khi tìm được đủ ứng viên phù hợp, giảm công việc trong những vùng có mật độ lớn. Đổi lại, **hai kết quả không được bảo đảm là hai địa điểm gần nhất trong toàn bộ vùng**.

Bảng chọn lựa:

| Nhu cầu | Cấu hình phù hợp | Lưu ý |
| --- | --- | --- |
| Tìm **5 site gần nhất** trong bán kính | **ASC COUNT 5**, không ANY | Ưu tiên độ đúng của top-k |
| Chỉ cần **bất kỳ 5 site đủ điều kiện** | **COUNT 5 ANY** | Có thể nhanh hơn, không cam kết gần nhất |
| Lấy toàn bộ site trong vùng để batch | Không COUNT hoặc COUNT theo chính sách batch | Cần giới hạn tải và số kết quả |
| Tìm site xa nhất trong vùng | **DESC COUNT n** | Không nhầm với top-k gần nhất |

**ANY không có nghĩa “bỏ qua hình học”**: các member trả về vẫn phải phù hợp điều kiện vùng tìm kiếm, nhưng việc chọn nhóm kết quả có thể không tối ưu theo khoảng cách toàn vùng.

### 9.3. COUNT không phải phân trang

GEOSEARCH không có tham số **offset/page** tương đương một API phân trang đầy đủ. **COUNT 10** nghĩa là tối đa mười phần tử, không phải “trang số 10”. Nếu giao diện cần phân trang ổn định theo khoảng cách khi dữ liệu liên tục di chuyển, có thể cần chiến lược snapshot, cursor tự thiết kế hoặc một hệ tìm kiếm/địa lý chuyên dụng.

## 10. WITHDIST, WITHCOORD và WITHHASH

GEOSEARCH mặc định trả **member**. Các tùy chọn mở rộng giúp client nhận thêm thông tin:

~~~bash
redis-cli GEOSEARCH 'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 5 km ASC COUNT 10 \
  WITHDIST WITHCOORD WITHHASH
~~~

Dạng đầu ra RESP/CLI có thể là các phần tử lồng nhau; khi dùng client Java, hãy parse theo **giao thức và thư viện đang dùng**, không giả định lúc nào server cũng trả một mảng String phẳng.

| Tùy chọn | Thông tin bổ sung | Cách dùng |
| --- | --- | --- |
| **WITHDIST** | Khoảng cách từ tâm, theo đơn vị truy vấn | Hiển thị “cách bạn 1,2 km”, sắp xếp hoặc lọc thêm |
| **WITHCOORD** | Longitude và latitude được lưu | Hiển thị marker trên bản đồ hoặc đối chiếu tọa độ |
| **WITHHASH** | Số nguyên geohash được lưu ở score Sorted Set | Chẩn đoán hoặc phân tích nội bộ; không phải distance |
| Không tùy chọn | Chỉ member | Thích hợp khi ứng dụng chỉ cần danh sách ID |

**WITHHASH không phải chuỗi GEOHASH**, và không phải một phép đo khoảng cách. Không đưa giá trị hash ra UI như một con số kilomet.

### 10.1. Sai số vị trí và hiển thị

Redis Geo mã hóa vị trí dưới dạng geohash có độ phân giải hữu hạn, nên GEOPOS/WITHCOORD có thể trả tọa độ hơi khác đầu vào. Khoảng cách được tính trên mô hình địa lý xấp xỉ, không nhất thiết trùng phép đo GPS độ chính xác cao hoặc cự ly đường thực.

Đối với giao diện:

- Hiển thị khoảng cách với số chữ số phù hợp, chẳng hạn một chữ số thập phân theo km.
- Không hứa độ chính xác centimet từ Redis Geo.
- Với vùng tìm kiếm rất nhỏ, cân nhắc sai số tọa độ, GPS của thiết bị và dữ liệu đầu vào.
- Khi cần quy tắc vào/ra vùng chính xác tuyệt đối ở ranh giới, đánh giá lại khả năng của mô hình Redis Geo và công cụ GIS thích hợp.

## 11. GEOSEARCHSTORE: lưu kết quả thành Sorted Set mới

Lệnh **GEOSEARCHSTORE** lưu các member phù hợp truy vấn vào **destination**:

~~~redis
GEOSEARCHSTORE destination source
  [FROMMEMBER member | FROMLONLAT longitude latitude]
  [BYRADIUS radius M|KM|FT|MI | BYBOX width height M|KM|FT|MI]
  [ASC | DESC]
  [COUNT count [ANY]]
  [STOREDIST]
~~~

Khác với GEOSEARCH, lệnh này **ghi dữ liệu vào Redis** và trả về **số member được lưu**. Nó không trả trực tiếp danh sách member cùng WITHDIST/WITHCOORD/WITHHASH.

Ví dụ:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:near-2km' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km ASC

redis-cli TYPE 'geo:{city-demo}:near-2km'
# zset

redis-cli ZRANGE 'geo:{city-demo}:near-2km' 0 -1 WITHSCORES
~~~

### 11.1. Không có STOREDIST: score vẫn là vị trí mã hóa

Mặc định, các member được sao chép sang destination với **score geohash** của chúng. Vì vậy đích vẫn là một **geo index được xây bằng Sorted Set** và có thể phục vụ một số lệnh GEO phù hợp:

~~~bash
redis-cli GEOPOS 'geo:{city-demo}:near-2km' site:A site:B

redis-cli GEOSEARCH 'geo:{city-demo}:near-2km' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km
~~~

Điều quan trọng: **ZRANGE ... WITHSCORES** trên đích mặc định trả mã geohash, **không phải cự ly kilomet**, và thứ tự score không phải thứ tự gần nhất từ tâm.

### 11.2. STOREDIST: thay score bằng khoảng cách đến tâm

Thêm **STOREDIST** khi muốn lưu kết quả dưới dạng một **Sorted Set xếp theo khoảng cách**:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:distance-2km' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 2 km ASC STOREDIST

redis-cli ZRANGE 'geo:{city-demo}:distance-2km' 0 -1 WITHSCORES
~~~

Với **STOREDIST**, score trên đích là **khoảng cách từ tâm**, theo đơn vị truy vấn (ở đây **km**), thay vì mã geohash vị trí.

Điều này cho phép dùng **ZRANGE** hoặc **ZRANK** trên đích như một danh sách xếp theo khoảng cách tại thời điểm tìm kiếm. Nhưng **không được tiếp tục xem Sorted Set ấy là một Geo index hợp lệ**: các score đã bị đổi thành số khoảng cách, không còn là mã geohash tọa độ để GEOSEARCH/GEOPOS diễn giải.

| GEOSEARCHSTORE | Score ở destination | Có thể dùng làm gì? |
| --- | --- | --- |
| Không STOREDIST | Geohash vị trí | Geo index con, tra tọa độ, tiếp tục truy vấn vị trí |
| Có STOREDIST | Khoảng cách từ tâm | Xếp theo cự ly, dùng lệnh ZSET thông thường |
| Cả hai trường hợp | Member của các điểm phù hợp | Danh sách ID; metadata vẫn cần nguồn khác |

### 11.3. Một tình huống cần tránh

Nếu gọi:

~~~redis
GEOSEARCHSTORE geo:{city-demo}:sites geo:{city-demo}:sites
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km STOREDIST
~~~

thì **destination trùng source** và lệnh có thể ghi đè ngay key vị trí ban đầu bằng danh sách score khoảng cách. Điều này phá ý nghĩa Geo index của dữ liệu gốc.

**Luôn dùng tên destination khác với key Geo nguồn**, đặc biệt khi có **STOREDIST**. Với một kết quả cache, nên đặt tên phản ánh bản chất như **geo:{city-demo}:nearby-hash** hoặc **geo:{city-demo}:distance-cache**.

## 12. Ghi đè destination, TTL và kết quả rỗng

**GEOSEARCHSTORE là lệnh ghi tạo/thay thế destination**, không phải append từng member như GEOADD.

Hệ quả:

1. Nếu destination đã tồn tại, kết quả cũ sẽ bị thay bởi tập member mới. Không coi đó là một phép hợp với danh sách trước.
2. Nếu truy vấn không có kết quả, destination trước đó có thể bị loại bỏ; đừng giả định cache cũ được giữ nguyên.
3. Destination mới thường không kế thừa TTL của source hay TTL cũ ở destination. Nếu cần cache tạm, hãy đặt TTL theo quy tắc của ứng dụng.
4. Nếu dữ liệu nguồn thay đổi sau khi lưu, destination **không tự cập nhật**. Kết quả lưu là snapshot của một lần tìm kiếm.
5. TTL của source chỉ áp dụng cho toàn bộ Geo key, không áp dụng riêng từng member.

Ví dụ:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:cache:near' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km ASC COUNT 20

redis-cli EXPIRE 'geo:{city-demo}:cache:near' 60
redis-cli TTL 'geo:{city-demo}:cache:near'
~~~

**Lưu ý tính nguyên tử:** GEOSEARCHSTORE và EXPIRE là **hai lệnh riêng**. Nếu Java client bị lỗi sau khi STORE nhưng trước EXPIRE, destination có thể không có thời hạn. Nếu bắt buộc tạo tập kết quả kèm TTL mà không có trạng thái trung gian, cần gom logic vào giao dịch hoặc script phù hợp và tuân thủ ràng buộc Redis Cluster.

### 12.1. Cache theo tâm tìm kiếm phải có khóa đủ phân biệt

Không dùng một destination chung như **geo:nearby:result** cho mọi request. Hai request khác tâm/bán kính có thể ghi đè dữ liệu của nhau.

Một key cache có thể gắn:

~~~text
geo:{city-demo}:cache:r2km:tile-123:v1
~~~

Trong đó **tile-123** là ô vị trí đã làm tròn theo quy tắc ứng dụng. Tuy nhiên, việc gộp nhiều tâm vào một tile có thể cho kết quả không hoàn toàn tương đương. Cần cân nhắc sai số và định nghĩa cache key theo đủ yếu tố: vị trí/tile, radius/box, unit, phiên bản chỉ mục, bộ lọc nghiệp vụ.

## 13. COUNT ANY khi lưu kết quả

GEOSEARCHSTORE hỗ trợ **COUNT n** và **COUNT n ANY** tương tự GEOSEARCH:

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{city-demo}:sample' \
  'geo:{city-demo}:sites' \
  FROMLONLAT 106.7000 10.7800 \
  BYRADIUS 10 km COUNT 2 ANY
~~~

Ở đây destination chỉ là một **mẫu** site phù hợp, không nên gọi nó là “hai site gần nhất”. Dù thêm ASC, lựa chọn **ANY** cho phép dừng sớm và không bảo đảm đã xét toàn vùng để chọn top-k chính xác.

Nếu dịch vụ đặt xe cần tài xế **gần nhất** trước khi áp tiêu chí khác, chọn **ASC COUNT n** mà không dùng ANY (và cân nhắc số ứng viên phải lấy rộng hơn n để áp điều kiện kinh doanh). Nếu chỉ cần vài site để gửi thông báo thử nghiệm hoặc kiểm tra tình trạng, COUNT ANY có thể tiết kiệm CPU.

## 14. GEOSEARCHSTORE trong Redis Cluster

Redis Cluster phân bố key vào các **hash slot**. GEOSEARCH chỉ đọc một key Geo, được client Cluster định tuyến tới primary/replica phù hợp theo chính sách đọc của client. Nhưng **GEOSEARCHSTORE** thao tác với **source và destination** trong một lệnh ghi, nên hai key phải **cùng hash slot** trên Redis Cluster.

Ví dụ **không được bảo đảm** cùng slot:

~~~text
geo:city-demo:sites
geo:city-demo:nearby
~~~

Thiết kế dùng hash tag:

~~~text
geo:{city-demo}:sites
geo:{city-demo}:nearby
geo:{city-demo}:distance-2km
~~~

Phần **{city-demo}** là input để tính hash slot, nên các key trên thuộc cùng slot.

~~~mermaid
flowchart TD
    A["geo:{city-demo}:sites"] --> S["Hash slot city-demo"]
    B["geo:{city-demo}:nearby"] --> S
    C["geo:{city-demo}:distance-2km"] --> S
    D["geo:{another-city}:sites"] --> T["Hash slot another-city"]
~~~

**Không dùng cùng hash tag cho tất cả thành phố hoặc tenant.** Một Geo key lớn theo vùng, hoặc quá nhiều cache trong cùng slot, có thể dồn tải và RAM lên một shard. Khi một thành phố quá lớn, cần thiết kế phân vùng địa lý hoặc theo tenant từ đầu, chấp nhận logic truy vấn/ghép kết quả giữa các vùng ở ứng dụng.

### 14.1. CROSSSLOT và việc chuyển dữ liệu giữa node

Nếu source và destination ở các slot khác nhau, Redis Cluster có thể trả **CROSSSLOT**. GEOSEARCHSTORE không phải công cụ copy dữ liệu từ shard này sang shard khác.

Khi cần hợp nhất ứng viên từ nhiều shard/vùng, có thể gọi GEOSEARCH riêng trên từng key và ghép/deduplicate/sắp theo cự ly trong ứng dụng. Nhưng mô hình đó cần xác định ranh giới không gian, độ trễ và snapshot có nhất quán không. Không nên trông đợi một lệnh GEOSEARCH đơn lẻ tự tìm trên toàn bộ các Geo key của Cluster.

## 15. Hiệu năng và quy mô dữ liệu

Redis Geo thường tổ chức tìm kiếm bằng geohash và Sorted Set, không đơn giản là duyệt mọi member một cách tuyến tính cho mọi truy vấn. Tuy nhiên hiệu năng phụ thuộc vào:

- **Số điểm trong vùng ứng viên** sau khi giải mã các ô địa lý.
- **Mật độ điểm** quanh tâm.
- **Kích thước radius hoặc box**; vùng càng lớn có thể lấy nhiều ứng viên.
- Việc cần **sort ASC/DESC** và lọc top-k chính xác.
- **COUNT ANY** có cho phép dừng sớm hay không.
- Số trường trả về như WITHDIST/WITHCOORD/WITHHASH và kích thước payload.
- Áp lực trên Redis node/shard, mạng và số client truy vấn đồng thời.

Không nên tuyên bố GEOSEARCH luôn O(log N) chỉ vì Geo được lưu trong ZSet. Truy vấn phải xem xét các điểm trong vùng ứng viên; vùng bán kính rất lớn hoặc cực đông điểm vẫn có thể tốn tài nguyên đáng kể.

### 15.1. Kiến trúc hai giai đoạn

Một API “cửa hàng gần bạn” thường nên làm:

~~~mermaid
flowchart TD
    A["Request: lon, lat, bán kính, limit"] --> B["Validate input và quyền"]
    B --> C["GEOSEARCH: lấy site ID + distance"]
    C --> D["Batch lấy metadata"]
    D --> E["Loại site đóng cửa / hết hàng"]
    E --> F["Sắp theo distance + quy tắc nghiệp vụ"]
    F --> G["Trả tối đa N site"]
~~~

Nếu loại site không đủ điều kiện **sau** GEOSEARCH **ASC COUNT N**, có thể chỉ còn vài site hoặc không có site phù hợp, dù xa hơn vẫn còn nhiều site hoạt động. Cân nhắc lấy **N × k ứng viên** theo ngân sách hợp lý hoặc thiết kế chỉ mục phụ theo trạng thái hoạt động. Không tăng radius vô hạn để bù dữ liệu không sạch.

### 15.2. Quy trình cập nhật điểm di động

Dịch vụ định vị xe có thể cập nhật liên tục bằng GEOADD:

~~~redis
GEOADD geo:{city-demo}:drivers 106.7050 10.7820 driver:42
~~~

Một member được cập nhật tại vị trí mới; GEOSEARCH tiếp theo đọc trạng thái mới. Nhưng Geo index không tự lưu lịch sử, thứ tự sự kiện hoặc tuổi của lần cập nhật. Nếu cần loại tài xế quá cũ, nên lưu **lastUpdatedAt** ở cấu trúc khác và lọc theo điều kiện, cùng quy trình dọn member stale.

Không tự xóa một member chỉ dựa trên key TTL vì TTL áp dụng **toàn bộ Geo key**, không theo từng tài xế.

## 16. Mô hình Java với Spring Data Redis

Một ứng dụng Java có thể dùng **StringRedisTemplate** cho các lệnh Geo của Redis. API Spring Data Redis có thể khác nhau theo phiên bản, vì vậy cần kiểm tra phiên bản đã tích hợp, nhất là đối với các tùy chọn GEOSEARCH/GEOSEARCHSTORE mới.

### 16.1. Thêm điểm và đọc khoảng cách

~~~java
import org.springframework.data.geo.Distance;
import org.springframework.data.geo.Metrics;
import org.springframework.data.geo.Point;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class GeoIndexService {
    private final StringRedisTemplate redis;

    public GeoIndexService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public long addSite(String key, String siteId,
                        double longitude, double latitude) {
        if (!Double.isFinite(longitude) || !Double.isFinite(latitude)
                || longitude < -180 || longitude > 180
                || latitude < -85.05112878 || latitude > 85.05112878) {
            throw new IllegalArgumentException("Invalid geo coordinate");
        }

        Long added = redis.opsForGeo().add(
            key, new Point(longitude, latitude), siteId
        );
        if (added == null) {
            throw new IllegalStateException("Redis did not return a result");
        }
        return added;
    }

    public Distance distanceKm(String key, String a, String b) {
        return redis.opsForGeo().distance(key, a, b, Metrics.KILOMETERS);
    }
}
~~~

Ở đây **Point(x, y)** được truyền theo **x = longitude, y = latitude**. Phương thức add trả số member mới thêm theo ngữ nghĩa GEOADD; cập nhật tọa độ một member đã có có thể trả 0 dù vị trí đã đổi. Giá trị distance có thể là null nếu một trong các member không có.

### 16.2. Gọi GEOSEARCH bằng low-level command

Để minh họa rõ cú pháp **FROMLONLAT / BYRADIUS / ASC / COUNT / WITHDIST**, có thể gọi lệnh Redis qua kết nối cấp thấp:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class NearbyLookup {
    private final StringRedisTemplate redis;

    public NearbyLookup(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object nearby(String geoKey, double lon, double lat,
                         double radiusKm, int count) {
        if (!Double.isFinite(lon) || !Double.isFinite(lat)
                || lon < -180 || lon > 180
                || lat < -85.05112878 || lat > 85.05112878
                || !Double.isFinite(radiusKm) || radiusKm <= 0
                || count <= 0 || count > 100) {
            throw new IllegalArgumentException("Invalid search parameters");
        }

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "GEOSEARCH",
                utf8(geoKey),
                utf8("FROMLONLAT"),
                utf8(Double.toString(lon)),
                utf8(Double.toString(lat)),
                utf8("BYRADIUS"),
                utf8(Double.toString(radiusKm)),
                utf8("km"),
                utf8("ASC"),
                utf8("COUNT"),
                utf8(Integer.toString(count)),
                utf8("WITHDIST")
            )
        );
    }
}
~~~

Đoạn code dùng **RedisConnection.execute** để minh họa việc gửi trực tiếp một lệnh đến Redis khi driver hỗ trợ. **Object** trả về phụ thuộc driver và giao thức RESP, có thể chứa danh sách lồng nhau và byte array; trong production cần parse thành DTO rõ ràng (siteId, distanceKm) theo phiên bản Spring Data Redis/Lettuce/Jedis đang dùng. Nếu phiên bản Spring Data có API **GeoOperations.search** phù hợp, nên ưu tiên API typed thay vì xây chuỗi lệnh thủ công.

Trong code trên, count bị giới hạn tối đa 100 để tránh trả quá nhiều dữ liệu. Giá trị 100 chỉ là **quy tắc minh họa của ứng dụng**, không phải giới hạn bắt buộc của Redis.

### 16.3. Lưu kết quả bằng GEOSEARCHSTORE

Ở tầng ứng dụng, lệnh tương ứng có dạng:

~~~redis
GEOSEARCHSTORE geo:{city-demo}:cache:near geo:{city-demo}:sites
  FROMLONLAT 106.7000 10.7800
  BYRADIUS 2 km ASC COUNT 20
~~~

Có thể gửi bằng API geo search-and-store của thư viện nếu phiên bản hỗ trợ, hoặc low-level **RedisConnection.execute("GEOSEARCHSTORE", ...)** với tham số byte array và xử lý số lượng member trả về. Không nên đưa destination do client tự chọn mà không kiểm tra namespace; một request sai có thể ghi đè Geo key quan trọng.

Đối với công việc thực tế, hãy gắn TTL hợp lý và kiểm tra rủi ro **source/destination cùng tên** trước khi STORE. Với Cluster, phải bảo đảm hai key cùng slot, và không dùng STOREDIST nếu cần truy vấn địa lý tiếp trên đích.

## 17. TTL, eviction, replication và độ tin cậy

### 17.1. TTL ở cấp Geo key

~~~bash
redis-cli EXPIRE 'geo:{city-demo}:sites' 3600
redis-cli TTL 'geo:{city-demo}:sites'
~~~

TTL áp dụng cho **toàn bộ Geo key**, không áp dụng từng member. Nếu muốn tài xế tự hết hạn sau 30 giây không cập nhật, cần một chỉ mục thời gian phụ hoặc hệ thống cleanup:

- GEOADD cập nhật vị trí.
- Ghi **lastSeen** theo driver ID hoặc một ZSet timestamp riêng.
- Worker xác định driver quá hạn và **ZREM** khỏi Geo key tương ứng.
- Đồng bộ hai bước theo quy tắc và cơ chế đối soát, đặc biệt nếu có nhiều cập nhật đồng thời.

**Không chỉ EXPIRE một Geo key** nếu muốn mỗi driver có thời hạn độc lập.

### 17.2. Eviction

Nếu instance dùng **allkeys-lru/allkeys-lfu**, Redis có thể loại bỏ **cả Geo key** khi thiếu RAM, kể cả khi chưa hết TTL. Khi index mất, GEOSEARCH trả rỗng không có nghĩa ngoài đời không còn địa điểm nào.

Cần phân biệt cache vị trí **có thể xây dựng lại** với dữ liệu định vị mà ứng dụng coi là nguồn sự thật. Với dữ liệu quan trọng, cân nhắc noeviction, nguồn database và cơ chế backup/đối soát; noeviction có thể làm lệnh ghi trả OOM khi đầy bộ nhớ.

### 17.3. Replication/failover

Cập nhật GEOADD và GEOSEARCHSTORE là các thao tác ghi chịu ngữ nghĩa persistence/replication của Redis. Một primary có thể xác nhận cập nhật trước khi dữ liệu đến hoặc được ghi bền vững ở mọi replica. Sau failover, Geo key có thể tạm thời không phản ánh cập nhật cuối mà client đã thấy.

Nếu truy vấn vị trí cần độ mới rất cao, cần xác định rõ **read-after-write**, chính sách đọc replica, nguồn cập nhật và cách ứng dụng xử lý dữ liệu stale; không coi GEOSEARCH là một giao dịch địa lý toàn hệ thống.

## 18. Bảo vệ dữ liệu vị trí và quyền truy cập

Tọa độ vị trí của người dùng/thiết bị có thể là **dữ liệu nhạy cảm**. Dù Redis giúp truy vấn nhanh, việc lưu từng vị trí với ID cố định có thể cho phép suy ra lịch trình nếu dữ liệu bị truy cập trái phép.

Các biện pháp cần thiết:

1. Chỉ thu thập vị trí khi có mục đích nghiệp vụ và quyền/đồng ý phù hợp.
2. Giới hạn ACL Redis, bảo vệ kênh kết nối bằng TLS khi cần và tách key theo tenant.
3. Không trả danh sách ID/tọa độ toàn bộ người dùng từ GEOSEARCH cho API công khai nếu không có kiểm tra quyền.
4. Tránh ghi vị trí chính xác, ID định danh nhạy cảm và token vào log truy vấn.
5. Đặt chính sách lưu trữ, dọn dữ liệu cũ và tối thiểu hóa độ chính xác nếu sản phẩm không cần chi tiết cao.
6. Không dùng geo key hay dữ liệu cache của tenant này để trả kết quả cho tenant khác.

Hash tag **{tenant42}** phục vụ phân bổ slot trong Redis Cluster, **không phải cơ chế bảo vệ tenant**. Quyền dữ liệu vẫn phải được thực thi ở ứng dụng và cấu hình hạ tầng.

## 19. Chẩn đoán lỗi phổ biến

Các lệnh quan sát cơ bản:

~~~bash
redis-cli TYPE 'geo:{city-demo}:sites'
redis-cli ZCARD 'geo:{city-demo}:sites'
redis-cli GEOPOS 'geo:{city-demo}:sites' site:A
redis-cli GEOHASH 'geo:{city-demo}:sites' site:A
redis-cli GEODIST 'geo:{city-demo}:sites' site:A site:B km
redis-cli ZSCORE 'geo:{city-demo}:sites' site:A
redis-cli TTL 'geo:{city-demo}:sites'
redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
~~~

| Dấu hiệu | Nguyên nhân cần xem | Hướng xử lý |
| --- | --- | --- |
| GEOADD báo lỗi tọa độ | Đảo lon/lat hoặc vượt miền hỗ trợ | Kiểm tra thứ tự, giới hạn và nguồn dữ liệu |
| Tâm FROMMEMBER gây lỗi | Member chưa có hoặc đã bị xóa | GEOPOS/ZSCORE kiểm tra nguồn, xử lý missing |
| Truy vấn không thấy site gần đó | Sai đơn vị, radius quá nhỏ, site chưa cập nhật hoặc sai key | Kiểm tra GEOPOS, GEODIST, tham số và namespace |
| COUNT ANY không trả site gần nhất | ANY cho phép dừng sớm | Bỏ ANY nếu cần nearest-k |
| Thứ tự kết quả thay đổi | Không dùng ASC/DESC hoặc tọa độ đang cập nhật | Yêu cầu ASC và định nghĩa snapshot |
| BYBOX khác dự đoán BYRADIUS | Hình chữ nhật khác hình tròn | Xác nhận width/height, radius và unit |
| ZSCORE không phải km | Score gốc là geohash | Dùng WITHDIST hoặc GEODIST |
| GEOSEARCH trên đích STOREDIST không ra vị trí đúng | Score đã thành khoảng cách, không phải geohash | Chỉ dùng ZRANGE cho tập distance |
| Cache đích biến mất sau STORE | Kết quả rỗng hoặc TTL/eviction | Kiểm tra số member trả về, TTL và policy |
| Source Geo key mất sau GEOSEARCHSTORE | Destination trùng source hoặc bị ghi đè | Tách namespace và bảo vệ key nguồn |
| CROSSSLOT | Source/destination khác slot | Dùng hash tag có chủ đích |
| Latency tăng khi tìm vùng rất lớn | Nhiều ứng viên, sắp xếp và trả payload lớn | Thu nhỏ phạm vi, áp COUNT, đo tài nguyên |
| Vị trí tài xế cũ vẫn xuất hiện | Chưa có lastSeen/cleanup theo member | Thêm chỉ mục thời gian và đối soát |

**SLOWLOG** chủ yếu phản ánh thời gian Redis thực thi lệnh, không bao gồm toàn bộ mạng và thời gian xếp hàng ở client. Không thấy lệnh trong SLOWLOG không chứng minh request end-to-end không chậm.

## 20. Bài thực hành tổng hợp

Thực hành trên Redis local/staging riêng, dùng prefix **geo:{lab}:**. Không chỉnh maxmemory hoặc xóa Geo key production.

### Bài 1 — Tạo Geo index

~~~bash
redis-cli DEL 'geo:{lab}:sites'
redis-cli GEOADD 'geo:{lab}:sites' \
  106.7000 10.7800 site:A \
  106.7050 10.7820 site:B \
  106.7300 10.8000 site:C \
  106.8000 10.9000 site:D
redis-cli TYPE 'geo:{lab}:sites'
redis-cli GEOPOS 'geo:{lab}:sites' site:A site:B
~~~

Giải thích tại sao TYPE trả zset và GEOPOS có thể không hiển thị tọa độ đúng từng chữ số như đầu vào.

### Bài 2 — FROMMEMBER và FROMLONLAT

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMMEMBER site:A BYRADIUS 2 km ASC WITHDIST

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 2 km ASC WITHDIST
~~~

So sánh kết quả. Vì sao chúng có thể gần như giống nhau, nhưng vẫn có khác biệt nhỏ do tọa độ site:A đã mã hóa/lượng tử hóa?

### Bài 3 — BYBOX và BYRADIUS

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYBOX 3 3 km

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 3 km
~~~

Vẽ hình tương ứng. Giải thích tại sao diện tích và tập member không bắt buộc bằng nhau.

### Bài 4 — COUNT so với COUNT ANY

~~~bash
redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 20 km \
  ASC COUNT 2

redis-cli GEOSEARCH 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 20 km \
  ASC COUNT 2 ANY
~~~

Nêu sự khác nhau về **đảm bảo gần nhất**. Trên một tập dữ liệu nhỏ, hai câu lệnh có thể tình cờ trả cùng kết quả; không xem điều đó là bằng chứng ANY bảo đảm top-k.

### Bài 5 — Lưu một Geo subset

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{lab}:nearby-hash' 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km ASC

redis-cli TYPE 'geo:{lab}:nearby-hash'
redis-cli GEOPOS 'geo:{lab}:nearby-hash' site:A
redis-cli ZRANGE 'geo:{lab}:nearby-hash' 0 -1 WITHSCORES
~~~

Giải thích tại sao score là geohash chứ không phải km. Sau đó thử GEOSEARCH trên Geo subset để thấy nó vẫn lưu tọa độ.

### Bài 6 — Lưu khoảng cách bằng STOREDIST

~~~bash
redis-cli GEOSEARCHSTORE \
  'geo:{lab}:nearby-distance' 'geo:{lab}:sites' \
  FROMLONLAT 106.7000 10.7800 BYRADIUS 5 km \
  ASC STOREDIST

redis-cli ZRANGE 'geo:{lab}:nearby-distance' 0 -1 WITHSCORES
~~~

Giải thích vì sao destination này **không nên dùng như Geo index**, và vì sao ZRANGE tăng dần gần tương ứng thứ tự khoảng cách đến tâm ở thời điểm STORE.

### Bài 7 — TTL của kết quả lưu

~~~bash
redis-cli EXPIRE 'geo:{lab}:nearby-hash' 60
redis-cli TTL 'geo:{lab}:nearby-hash'
~~~

Gọi GEOSEARCHSTORE lần nữa vào cùng destination, rồi kiểm tra lại TTL. Thảo luận vì sao một kết quả cache nên được tạo với TTL rõ ràng và cần tránh việc client crash giữa STORE và EXPIRE.

### Bài 8 — Thiết kế API geospatial cho nhiều pod Java

Giả sử có một dịch vụ giao hàng với:

- 100.000 địa điểm nhận hàng phân bố ở nhiều vùng.
- Vị trí người dùng thay đổi khi di chuyển.
- Cần trả tối đa 10 điểm gần nhất còn hoạt động.
- Những địa điểm đã đóng cửa phải bị loại khỏi kết quả.
- Redis Cluster có nhiều shard và API phải hoạt động khi một node failover.

Hãy đề xuất tên Geo key/partition, vị trí lưu metadata, truy vấn GEOSEARCH phù hợp, COUNT ban đầu, cách xử lý không đủ 10 địa điểm hợp lệ, chính sách TTL/eviction và cách theo dõi độ trễ.

### Câu hỏi tự đánh giá

1. GEOSEARCH khác GEOSEARCHSTORE ở tác dụng với Redis keyspace như thế nào?
2. Khi nào nên dùng FROMMEMBER thay vì FROMLONLAT?
3. Tại sao GEOADD và FROMLONLAT nhận **longitude trước latitude**?
4. BYRADIUS 3 km có giống BYBOX 3 3 km không?
5. ASC/DESC trong GEOSEARCH sắp theo geohash hay khoảng cách?
6. COUNT 10 ANY có đảm bảo 10 site gần nhất không?
7. WITHDIST, WITHCOORD và WITHHASH trả thêm thông tin gì?
8. Vì sao ZSCORE của Geo key không phải khoảng cách kilomet?
9. Khi GEOSEARCHSTORE không có STOREDIST, destination có còn dùng để tra cứu tọa độ không?
10. Khi dùng STOREDIST, tại sao không được đọc destination như một Geo key?
11. Khi truy vấn không có điểm phù hợp, destination cũ có luôn được giữ nguyên không?
12. Vì sao phải dùng source/destination cùng hash slot trong Redis Cluster?
13. TTL của một Geo key có làm từng member hết hạn riêng được không?
14. Khi cần lọc “site đang mở cửa”, vì sao phải kết hợp Geo index với metadata và quy tắc nghiệp vụ?
15. Redis Geo có trả khoảng cách lái xe thật trên mạng đường phố không?
16. Khi nhiều request có tâm khác nhau cùng ghi một destination, lỗi dữ liệu có thể xảy ra như thế nào?
17. Tại sao cache Geo query cần cả key phân biệt và TTL hợp lý?
18. Cần bảo vệ thông tin vị trí của người dùng như thế nào khi lưu trong Redis?

**Điểm cần nhớ:** **GEOSEARCH** truy vấn các member của Geo index theo **tâm + hình vùng + cách sắp xếp**, còn **GEOSEARCHSTORE** ghi tập tìm được sang một **Sorted Set đích**. Các tùy chọn **FROMMEMBER/FROMLONLAT**, **BYRADIUS/BYBOX**, **ASC/DESC**, **COUNT/ANY** và **WITHDIST/WITHCOORD/WITHHASH** quyết định hình học và dữ liệu trả về. **STOREDIST** thay score vị trí bằng **khoảng cách**, vì vậy làm thay đổi cách sử dụng destination. Khi triển khai thực tế, hãy kiểm soát sai số tọa độ, hash slot, TTL/eviction, quyền truy cập và quy tắc nghiệp vụ thay vì coi Redis Geo là một dịch vụ bản đồ hoàn chỉnh.
