# Geocoding, reverse geocoding và xử lý giới hạn dịch vụ

> **Chương:** Vị trí và bản đồ  
> **Phạm vi:** Phát triển ứng dụng di động Android/iOS dùng SDK gốc hoặc nhà cung cấp bản đồ, chuyển đổi giữa địa chỉ và tọa độ, đánh giá độ tin cậy kết quả, quản lý quota/rate limit, phục hồi lỗi mạng, quyền riêng tư, lưu trữ ngoại tuyến và vòng đời ứng dụng.  
> **Loại ví dụ:** Các địa danh và tọa độ trong bài là **dữ liệu minh họa hoặc giả lập**, không phải địa chỉ đã xác minh, không là khuyến nghị định vị hay kết quả truy vấn API đã chạy.

Người dùng nhập “Kho A, đường Mẫu, thành phố Ví Dụ” vào ứng dụng giao nhận. Ứng dụng muốn đặt ghim trên bản đồ nên gửi chuỗi địa chỉ tới một dịch vụ **geocoding**. Một người khác nhấn “Dùng vị trí hiện tại” để đề xuất địa chỉ: điện thoại lấy tọa độ từ Location API rồi ứng dụng dùng **reverse geocoding** để chuyển tọa độ thành nhãn địa điểm. Hai thao tác tưởng như chỉ là chuyển đổi dữ liệu, nhưng mỗi thao tác có thể gặp **nhiều kết quả gần đúng, địa chỉ không tồn tại, dịch vụ không có mạng, hết quota, nhà cung cấp từ chối, kết quả cũ và rủi ro rò rỉ vị trí**.

Điểm quan trọng: **geocoding không phải phép toán nghịch đảo chính xác**. Một chuỗi địa chỉ có thể ứng với nhiều điểm; một tọa độ có thể được mô tả bằng nhiều nhãn, địa chỉ và cấp hành chính. API trả về kết quả không đồng nghĩa địa chỉ được xác nhận có thể giao hàng hoặc tọa độ đúng nơi người dùng định nói. Kết quả phải được mô hình hóa như **các ứng viên cần xác minh**, không phải sự thật tuyệt đối.

Bài học này đi theo một luồng hoàn chỉnh: **hiểu đầu vào → xác định loại truy vấn → chuẩn hóa có kiểm soát → gọi API theo hợp đồng nhà cung cấp → đánh giá ứng viên → cho người dùng xác nhận → xử lý quota/lỗi/cache đúng điều khoản → lưu dữ liệu tối thiểu vào tài nguyên có quyền truy cập**. Đồng thời, bài phân biệt các lớp thường bị gộp nhầm: **lấy tọa độ thiết bị**, **dịch tọa độ sang địa chỉ**, **tìm địa điểm/POI**, **tìm tuyến đường**, và **xác thực địa chỉ**.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **forward geocoding**, **reverse geocoding**, **autocomplete/place search**, **routing**, **định vị thiết bị** và **xác minh địa chỉ**.
2. Xác định đầu vào, đầu ra, giới hạn độ chính xác và bối cảnh ngôn ngữ/địa phương của một truy vấn.
3. Chuẩn hóa, kiểm tra latitude/longitude, WGS 84, khoảng thời gian và địa chỉ Unicode tiếng Việt mà không làm mất thông tin gốc.
4. Dùng Android **Geocoder** và iOS **CLGeocoder** với ví dụ bất đồng bộ, quản lý cancellation và các trường hợp không có kết quả.
5. Thiết kế **provider adapter** độc lập SDK, giao diện chọn ứng viên và lưu dữ liệu có provenance.
6. Nhận biết **rate limit, quota, burst limit, ngân sách chi phí, timeout, lỗi provider và network**; phản ứng phù hợp với 429, 5xx, 4xx và kết quả rỗng.
7. Áp dụng **debounce, latest-request-wins, concurrency limit, backoff có jitter, Retry-After, cache theo điều khoản, circuit breaker và fallback** mà không tự tăng số request.
8. Phân biệt **cache tọa độ/địa chỉ** với dữ liệu dùng cho bản đồ; kiểm soát phạm vi tài khoản, sự lỗi thời và điều khoản giấy phép nhà cung cấp.
9. Bảo vệ dữ liệu vị trí và địa chỉ khi request qua mạng, lưu local, logging, telemetry hoặc đồng bộ backend; không coi địa chỉ là bằng chứng quyền sở hữu.
10. Kiểm thử các trường hợp **địa chỉ mơ hồ, tên tiếng Việt, nhiều ứng viên, quota exhausted, không có mạng, callbacks đến muộn, process restart, lỗi phân quyền và nguồn dữ liệu thay đổi**.

## 1. Bản chất của geocoding và reverse geocoding

### 1.1. Forward geocoding: từ văn bản sang vị trí

**Geocoding** thường nhận một địa chỉ hoặc chuỗi địa danh và trả về một hoặc nhiều vị trí/đối tượng địa lý có liên quan:

~~~text
Input:
  "18 Đường Mẫu, Phường Ví Dụ, Thành phố Ví Dụ"

Forward geocoding:
  provider.searchAddress(input, language, countryBias, ...)

Candidate A:
  latitude / longitude
  formattedAddress
  address components
  match quality / result type nếu provider hỗ trợ
  provider-specific place identifier (optional)

Candidate B:
  một vị trí khác có tên hoặc địa chỉ tương tự
~~~

Đây là một **tìm kiếm dựa trên dữ liệu địa lý**, không phải “biến đổi chuỗi chắc chắn thành tọa độ”. Một số truy vấn như “Số 18, đường Mẫu” thiếu thành phố có thể khớp hàng chục điểm; trường hợp không có dữ liệu có thể trả về **không ứng viên** dù địa chỉ người dùng nhập thực sự tồn tại.

### 1.2. Reverse geocoding: từ tọa độ sang mô tả địa điểm

**Reverse geocoding** nhận một vị trí đã biết và đề xuất địa chỉ/địa danh gần đó:

~~~text
Input:
  latitude = 10.123456
  longitude = 106.123456

Reverse geocoding:
  provider.reverse(latitude, longitude, language)

Result:
  formattedAddress = "Địa chỉ gợi ý từ dữ liệu bản đồ"
  street / locality / administrativeArea / country ...
  confidence hoặc precision nếu provider có cung cấp
~~~

Tọa độ ví dụ chỉ minh họa **kiểu dữ liệu**; không khẳng định tại đó có đường Mẫu. Một điểm trên đường có thể được mô tả bằng **tuyến đường gần nhất**, một xã/phường, điểm tham quan hoặc tòa nhà. Nếu người dùng đang đứng trong bãi đỗ xe, API có thể đề xuất **đường bên cạnh**, chứ không phải chính xác cổng vào.

### 1.3. Hai phép biến đổi không phải nghịch đảo hoàn hảo

~~~mermaid
flowchart LR
    A["Địa chỉ người dùng gõ"] --> B["Forward geocoding"]
    B --> C["Nhiều ứng viên tọa độ"]
    C --> D["User chọn một điểm"]
    D --> E["Reverse geocoding"]
    E --> F["Nhãn địa chỉ do provider gợi ý"]
    F -. "Có thể KHÁC chuỗi gốc" .-> A
~~~

Không yêu cầu `reverse(geocode(address)) == address` theo phép so sánh chuỗi. Nguồn dữ liệu, văn phong, tiếng Việt có/không dấu, đơn vị hành chính, lối đi vào và thời điểm cập nhật bản đồ có thể làm kết quả khác nhau.

### 1.4. Các khái niệm gần nhưng không đồng nhất

| Khái niệm | Đầu vào chính | Đầu ra chính | Lưu ý |
| --- | --- | --- | --- |
| **Device location** | Cảm biến/Location Services và quyền OS | Ước lượng tọa độ thiết bị | Không tạo địa chỉ và không bảo đảm chính xác. |
| **Forward geocoding** | Văn bản địa chỉ/địa danh | Các vị trí ứng viên | Không xác minh địa chỉ chắc chắn tồn tại. |
| **Reverse geocoding** | Latitude/longitude | Địa chỉ/địa danh gợi ý | Có thể chọn địa chỉ gần nhất, không phải đúng tòa nhà. |
| **Autocomplete** | Tiền tố khi user đang gõ | Gợi ý chuỗi/địa điểm | Có thể có endpoint, quota, token phiên và terms khác geocode. |
| **Place/POI search** | Tên/loại địa điểm, vùng tìm kiếm | Doanh nghiệp hoặc địa điểm có metadata | Không giống việc giải cấu trúc một địa chỉ bưu chính. |
| **Routing** | Điểm đầu/cuối, phương tiện | Đường đi, ETA, chỉ dẫn | Không nên giả routing được geocoding endpoint giải quyết. |
| **Address validation** | Địa chỉ giao hàng/khách hàng | Phân tích tính đầy đủ hoặc khả năng giao | Thường cần dịch vụ và quy trình chuyên biệt. |
| **Geofencing** | Vùng ranh giới và sự kiện thiết bị | Trigger vào/ra vùng | Là phép so sánh vị trí theo thời gian, không đơn thuần geocode. |

Một ứng dụng bản đồ có thể kết hợp các phép trên, nhưng nên có **hợp đồng, trạng thái lỗi, quota và quyền riêng tư riêng** cho mỗi bước.

### 1.5. Ví dụ điền địa điểm báo cáo

Giả sử người dùng chọn **“Lấy vị trí hiện tại”** cho biên bản:

1. App giải thích mục đích và kiểm tra quyền location OS.
2. Lấy một tọa độ thiết bị đủ mới/độ chính xác phù hợp.
3. Reverse geocode **chỉ khi người dùng cần nhãn địa chỉ và chính sách cho phép gửi tọa độ tới nhà cung cấp**.
4. Hiển thị **địa chỉ gợi ý** và một marker có thể kéo.
5. Người dùng xác nhận địa điểm hoặc sửa bằng tay.
6. Lưu đúng tài khoản/biên bản, có nhãn phương pháp lựa chọn.

Nếu app có sẵn tọa độ hợp lệ và người dùng chưa cần địa chỉ, bước 3 **không nhất thiết phải chạy**. Một request ít hơn là tốt cho hiệu năng, quota và quyền riêng tư.

### 1.6. Các bất biến xuyên suốt bài

- **G1 — Không bịa kết quả:** API rỗng không tương đương tọa độ `(0,0)`, không tự tạo đường/số nhà.
- **G2 — Không ép một ứng viên:** Nhiều kết quả phải được đánh giá/cho chọn khi mơ hồ.
- **G3 — Không đổi lat/lon:** Luôn có tên trường và kiểm tra miền hợp lệ.
- **G4 — Không coi geocode là xác minh địa chỉ/định danh người dùng.**
- **G5 — Không nhân request vì UI re-render:** Cần debounce, cancellation và kiểm soát request owner.
- **G6 — Không retry vô hạn:** Phân biệt retryable rate limit/5xx với invalid input, denied hoặc quota budget exhausted.
- **G7 — Không cache/chuyển nhà cung cấp trái điều khoản:** Caching, hiển thị attribution và dùng kết quả theo provider contract.
- **G8 — Không gửi dữ liệu vị trí ngoài purpose đã thông báo.**
- **G9 — Không commit kết quả cũ sang địa chỉ/tài khoản khác.**
- **G10 — Test có trạng thái:** READY, AMBIGUOUS, NO_MATCH, RATE_LIMITED, OFFLINE, PERMISSION_MISSING và PROVIDER_ERROR là những kết quả khác nhau.

## 2. Mô hình dữ liệu và ý nghĩa của một kết quả

### 2.1. Tọa độ địa lý chuẩn hóa

Với nhiều API vị trí di động, một `GeoPoint` có thể là:

~~~text
GeoPoint:
  latitude: Double  // -90 đến +90 độ
  longitude: Double // -180 đến +180 độ
  datum: WGS84
~~~

**Latitude là vĩ độ, longitude là kinh độ.** Thứ tự này khác một số chuẩn/GeoJSON, trong đó position thường viết **[longitude, latitude]**. Không đổi thứ tự trong payload chỉ vì một SDK dùng `LatLng(lat, lng)` còn một API JSON dùng `coordinates: [lng, lat]`.

Giá trị `0.0,0.0` là **một tọa độ địa lý hợp lệ** về mặt miền số. Thiếu kết quả phải biểu thị bằng **null hoặc kiểu trạng thái riêng**, không dùng `(0,0)` làm sentinel rồi kết luận mọi tọa độ có số 0 đều sai.

### 2.2. Kiểm tra input trước khi gọi API

~~~kotlin
data class GeoPoint(
    val latitude: Double,
    val longitude: Double
) {
    init {
        require(latitude.isFinite() && latitude in -90.0..90.0)
        require(longitude.isFinite() && longitude in -180.0..180.0)
    }
}
~~~

Kiểm tra này chỉ bảo đảm **hình thức tọa độ**. Nó không bảo đảm điểm thực sự ở trong một khu đất, nằm trên đường, có thể tiếp cận bằng xe, hoặc do một thiết bị GPS thật đo được. Với đầu vào user nhập tọa độ, vẫn cần bước **xác nhận địa điểm** trước khi lưu business record.

### 2.3. Địa chỉ có cấu trúc và chuỗi đã định dạng

Một địa chỉ có thể chứa:

~~~text
houseNumber / street
subLocality / ward / district
city / province / administrativeArea
postalCode / countryCode
formattedAddress
locale
~~~

**Không có bảo đảm mỗi provider trả đủ trường**, hoặc các trường có cùng ý nghĩa ở mọi quốc gia. Ở Việt Nam, tên phường/xã/quận/huyện/thành phố và cách viết có thể thay đổi theo dữ liệu bản đồ và đơn vị hành chính. Không định nghĩa cứng một cây bậc hành chính hoặc map tên tiếng Anh một-một với `district` trong mọi API.

Giữ cả **chuỗi người dùng đã nhập** và **địa chỉ do provider gợi ý** nếu cần giải thích/correction. Tránh xóa chuỗi gốc rồi chỉ lưu formattedAddress từ provider, bởi provider có thể phân tích không đúng số nhà hoặc ngõ/hẻm.

### 2.4. Kết quả ứng viên phải có nguồn và phạm vi

Một model ở tầng ứng dụng:

~~~text
GeocodeCandidate:
  coordinate
  displayLabel
  addressComponents (optional)
  providerId / placeId (optional, provider-specific)
  precisionType (rooftop/street/area/unknown nếu có)
  matchQuality (optional, not normalized across providers)
  language / country
  fetchedAt
  attribution / license metadata
~~~

**precisionType** và **matchQuality** không phải tiêu chuẩn thống nhất của mọi SDK. Nếu một provider nói “rooftop” hoặc có score 0.9, không thể tự chuyển thành “xác suất đúng 90%” mà không đọc tài liệu định nghĩa. Không áp điểm số của provider A như thể cùng thang với provider B.

### 2.5. Geocoding có thể trả nhiều kết quả

Ví dụ chuỗi **“Nguyễn Trãi”** có thể là tên đường ở nhiều địa phương. Ngay cả khi người dùng thêm số nhà, nguồn dữ liệu có thể thiếu thông tin hoặc suy từ tâm đường. Trong UI:

~~~text
Bạn muốn chọn địa điểm nào?
  ○ Địa chỉ gợi ý A — khu vực/quận ...
  ○ Địa chỉ gợi ý B — địa phương khác ...
  ○ Không phải các địa điểm này [Chọn trên bản đồ]
~~~

Nếu business flow đòi độ chính xác cao (điểm giao hàng, vị trí hiện trường), **không âm thầm lấy ứng viên đầu tiên** khi dữ liệu rõ ràng mơ hồ. Trái lại, một màn hình tìm tên thành phố có thể chọn gợi ý đầu nếu user xác nhận; chính sách lựa chọn phụ thuộc nhiệm vụ.

### 2.6. Reverse geocoding và địa chỉ gần nhất

Reverse geocoding thường **không “đọc được số nhà từ GPS”**. Provider có thể gắn điểm vào:

- Mặt đường gần nhất.
- Điểm địa danh/POI gần.
- Một vùng hành chính có tâm/ranh giới.
- Địa chỉ xây dựng từ dữ liệu bưu chính, có thể chưa cập nhật.

**Distance** từ tọa độ input tới ứng viên không tự chứng minh đó là đúng địa chỉ. Trong khu nhà cao tầng, hai cửa hàng cùng tọa độ gần nhau có thể khác tầng, lối đi hoặc số phòng. Nếu cần xác minh giao hàng, bổ sung **unit/floor/entrance**, user confirmation và quy trình chuyên biệt.

### 2.7. Chọn kiểu kết quả theo nhu cầu nghiệp vụ

| Nhu cầu | Kết quả có thể chấp nhận | Không đủ |
| --- | --- | --- |
| Hiển thị khu vực giao dịch | Tên thành phố/vùng được user xác nhận. | Tuyên bố số nhà chính xác từ một centroid. |
| Chọn điểm giao hàng | Marker và địa chỉ người dùng xác nhận, có thể cần bổ sung hướng dẫn. | Chọn tự động ứng viên đầu cho địa chỉ mơ hồ. |
| Gắn tọa độ vào biên bản | GeoPoint nguồn xác định, accuracy/timestamp và confirmation. | Reverse label thay thế hoàn toàn nguồn tọa độ. |
| Tìm địa điểm theo tên | Place search/autocomplete có metadata phù hợp. | Coi kết quả address geocode như business verified. |

Nên mô tả ngắn tiêu chí chấp nhận trong yêu cầu sản phẩm: **“Gợi ý địa chỉ để người dùng chỉnh”** khác **“Xác thực địa chỉ giao hàng”** rất xa về rủi ro và chi phí.

## 3. Ngôn ngữ, vùng ưu tiên và dữ liệu địa chỉ ở Việt Nam

### 3.1. Unicode và dấu tiếng Việt

Người dùng có thể gõ:

~~~text
"Đường Nguyễn Huệ"
"Duong Nguyen Hue"
"Ng. Huệ"
"đường nguyễn huệ, tp ... "
~~~

Nên giữ **Unicode UTF-8** và chuỗi gốc. Việc trim whitespace, chuẩn hóa Unicode **NFC**, loại các ký tự điều khiển hiển thị không cần thiết thường hữu ích; nhưng **không loại bỏ dấu**, không tách từ theo ASCII và không tự chuyển toàn bộ thành slug trong request chính mà không thử khả năng nhận dạng của provider.

### 3.2. Hạn chế “chuẩn hóa quá mức”

Tránh các thao tác làm sai địa chỉ:

- Bỏ phần số nhà/ngõ/hẻm vì tưởng dữ liệu nhiễu.
- Chuyển **“Phường 1”** thành số 1 mà không giữ loại đơn vị.
- Bỏ từ “Đường”, “Hẻm”, “Khu phố” bất chấp chúng giúp phân biệt địa điểm.
- Tự gộp các phường/xã sau khi thay đổi hành chính bằng một bản mapping cũ.
- Chèn tên tỉnh/thành phố theo **vị trí thiết bị hiện tại** dù người dùng đang tìm địa chỉ ở nơi khác.

Một hệ thống có thể có **alias/search normalization riêng**, nhưng phải giữ input gốc để user sửa/kiểm tra và xác minh độ đúng qua test địa phương.

### 3.3. Locale, language, country bias và hard filter

Phân biệt:

- **Language/locale:** ảnh hưởng cách provider hiển thị tên, không nhất thiết thay vị trí tìm kiếm.
- **Region/country bias:** ưu tiên kết quả ở một vùng, **không chắc** loại trừ mọi kết quả ngoài vùng.
- **Bounding box:** có provider dùng để bias, có provider hỗ trợ restriction/filter thực; phải đọc contract.
- **Country restriction:** chỉ áp dụng khi sản phẩm thật sự chỉ phục vụ những nước đó và API hỗ trợ.

Ví dụ người dùng gõ “Hòa Bình” có thể muốn một địa điểm ở Việt Nam hoặc một tên đường ở nơi khác. Không dùng vị trí thiết bị như **bộ lọc bắt buộc** nếu tính năng cho phép tìm địa chỉ ở xa.

### 3.4. Múi giờ không phải thành phần geocoding

GeoPoint là tọa độ tuyệt đối, nhưng thời điểm người dùng **xác nhận địa chỉ**, **đơn vị hành chính cập nhật** và **dữ liệu provider mới/cũ** có thể quan trọng. Lưu `fetchedAt` và `confirmedAt` khi cần audit; không dùng timezone để “chỉnh tọa độ” hoặc coi địa chỉ chỉ đúng trong timezone mà user đang đứng.

### 3.5. Địa giới và dữ liệu thay đổi theo thời gian

Các nhà cung cấp có thể cập nhật đường, xã/phường và địa chỉ theo lịch khác nhau. Hai API trả nhãn khác nhau không nhất thiết có lỗi lập trình; có thể khác **nguồn, phiên bản dữ liệu, locale và thời điểm**. Khi nhãn chính thức quan trọng cho hóa đơn/hồ sơ, hãy có **quy trình xác minh** từ nguồn dữ liệu có thẩm quyền, không mặc định “địa chỉ reverse mới nhất” là văn bản pháp lý.

### 3.6. Bản đồ offline không bảo đảm geocoding offline

Có map tiles lưu sẵn không đồng nghĩa có **chỉ mục tìm địa chỉ** hoặc **reverse geocoding database** trên máy. Hệ thống offline geocoding cần bộ dữ liệu, giấy phép, dung lượng, versioning và engine riêng. Nếu app chỉ cache tiles nhưng forward geocoder phải gọi mạng, hãy hiển thị **“Không thể tìm địa chỉ lúc ngoại tuyến”** thay vì đổ lỗi cho người dùng chưa cấp quyền GPS.

## 4. Android Geocoder: hợp đồng và giới hạn thực tế

### 4.1. Android Geocoder làm việc gì?

Android SDK có lớp **`android.location.Geocoder`** để tra cứu tên địa điểm/địa chỉ từ tọa độ và ngược lại, nếu trên thiết bị có backend thực hiện chức năng đó. Hai thao tác phổ biến:

- **`getFromLocationName(...)`**: văn bản → danh sách **`Address`**.
- **`getFromLocation(...)`**: latitude/longitude → danh sách **`Address`**.

**Geocoder là một interface dịch vụ phụ thuộc thiết bị/implementation**, không phải một cơ sở dữ liệu địa chỉ tự chứa trong APK. `Geocoder.isPresent()` cho biết có implementation hay không theo khả năng hệ thống, nhưng **không bảo đảm mỗi request sẽ trả kết quả**; vẫn cần xử lý service failure, timeout, thiếu dữ liệu, networking và locale.

### 4.2. Các trường Android Address cần kiểm tra

`Address` có thể cung cấp `getAddressLine(0)`, `locality`, `subLocality`, `adminArea`, `countryCode`, `postalCode`, `featureName`, **latitude/longitude nếu có**. Không giả định:

- `getAddressLine(0)` luôn có một địa chỉ bưu chính hoàn chỉnh.
- `locality` luôn là tên thành phố hoặc `subAdminArea` luôn là quận/huyện.
- Mọi `Address` trả từ forward geocode đều có tọa độ hữu ích; kiểm tra `hasLatitude()`/`hasLongitude()`.
- `maxResults=5` nghĩa là luôn nhận đúng năm ứng viên.
- Locale tiếng Việt ép nhà cung cấp phải có mọi tên địa phương bằng tiếng Việt.

Khi thiếu trường địa chỉ, UI có thể dùng nhãn đơn giản như **“Điểm trên bản đồ”**, yêu cầu user xác nhận hoặc nhập địa chỉ bổ sung; không tự điền số nhà từ dữ liệu suy luận.

### 4.3. API bất đồng bộ trên Android 13+

Từ API level 33 có overload bất đồng bộ dùng **`Geocoder.GeocodeListener`**. Đây là lựa chọn hữu ích để tránh gọi phương thức geocoding đồng bộ trên main thread:

~~~kotlin
import android.content.Context
import android.location.Address
import android.location.Geocoder
import android.os.Build
import java.util.Locale

data class AndroidAddressCandidate(
    val label: String,
    val latitude: Double,
    val longitude: Double,
    val countryCode: String?
)

fun searchAndroidAddress33(
    context: Context,
    query: String,
    onResult: (List<AndroidAddressCandidate>, String?) -> Unit
) {
    require(Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
    val text = query.trim()
    if (text.isEmpty()) {
        onResult(emptyList(), "EMPTY_QUERY")
        return
    }
    if (!Geocoder.isPresent()) {
        onResult(emptyList(), "PROVIDER_UNAVAILABLE")
        return
    }

    val geocoder = Geocoder(context, Locale("vi", "VN"))
    geocoder.getFromLocationName(
        text,
        5,
        object : Geocoder.GeocodeListener {
            override fun onGeocode(addresses: MutableList<Address>) {
                val candidates = addresses
                    .filter { it.hasLatitude() && it.hasLongitude() }
                    .map { address ->
                        AndroidAddressCandidate(
                            label = address.getAddressLine(0)
                                ?: address.featureName
                                ?: "Vị trí gợi ý",
                            latitude = address.latitude,
                            longitude = address.longitude,
                            countryCode = address.countryCode
                        )
                    }
                onResult(candidates, null)
            }

            override fun onError(errorMessage: String?) {
                onResult(
                    emptyList(),
                    errorMessage ?: "GEOCODER_FAILURE"
                )
            }
        }
    )
}
~~~

**Giới hạn của ví dụ:** cần chạy trên Android có API 33+ và implementation geocoder. Kết quả callback **không tự được đảm bảo đến đúng UI thread/owner**; ở bản thực, đưa dữ liệu qua ViewModel/reducer và dispatch UI theo lifecycle. Chưa có `debounce`, timeout, `requestId`, rate limit, cache hay cleanup. Có thể nhận **danh sách rỗng hợp lệ** mà không có lỗi, và code không được tự coi đó là tọa độ `(0,0)`.

### 4.4. API đồng bộ đời cũ phải chạy ngoài main thread

Các overload đồng bộ của `Geocoder.getFromLocationName`/`getFromLocation` tồn tại ở nhiều bản Android cũ nhưng đã bị khuyến cáo tránh trên các OS mới vì có thể **block thread**. Nếu ứng dụng vẫn hỗ trợ Android trước API 33, cần adapter tương thích **gọi ngoài UI thread**, xử lý exception và kiểm soát timeout ở tầng kiến trúc:

~~~kotlin
import android.location.Address
import android.location.Geocoder
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Suppress("DEPRECATION")
suspend fun searchLegacyGeocoder(
    geocoder: Geocoder,
    query: String,
    maxResults: Int = 5
): Result<List<Address>> = withContext(Dispatchers.IO) {
    runCatching {
        geocoder.getFromLocationName(query, maxResults)
            ?: emptyList()
    }
}
~~~

**Đây chỉ là adapter minh họa.** `Result.success(emptyList())` và `Result.failure(error)` là hai kết quả khác nhau: caller phải map chúng sang **`NoMatch`** và **`ProviderFailure`** phù hợp (xem mục 6), không biến lỗi dịch vụ thành “địa chỉ không tồn tại”. Tác vụ đồng bộ có thể vẫn block một luồng I/O dù coroutine bên ngoài bị cancel, vì **cancellation coroutine không đảm bảo có thể ngắt lời gọi hệ thống đồng bộ**. Giới hạn số request/concurrency để không làm nghẽn thread pool.

### 4.5. Reverse geocoding trên Android

Với tọa độ đã kiểm tra hợp lệ, Android API 33+:

~~~kotlin
fun reverseAndroidAddress33(
    context: Context,
    latitude: Double,
    longitude: Double,
    onResult: (List<Address>, String?) -> Unit
) {
    require(Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
    require(latitude.isFinite() && latitude in -90.0..90.0)
    require(longitude.isFinite() && longitude in -180.0..180.0)

    if (!Geocoder.isPresent()) {
        onResult(emptyList(), "PROVIDER_UNAVAILABLE")
        return
    }
    Geocoder(context, Locale("vi", "VN")).getFromLocation(
        latitude,
        longitude,
        5,
        object : Geocoder.GeocodeListener {
            override fun onGeocode(addresses: MutableList<Address>) {
                onResult(addresses, null)
            }
            override fun onError(errorMessage: String?) {
                onResult(emptyList(), errorMessage ?: "GEOCODER_FAILURE")
            }
        }
    )
}
~~~

**Truy vấn reverse từ một tọa độ người dùng nhập hoặc marker được cung cấp** không tự đòi quyền `ACCESS_FINE_LOCATION` — vì không cần đọc vị trí thiết bị. **Nếu tọa độ bắt nguồn từ nút “Vị trí hiện tại”**, thao tác lấy nó bằng Location API cần **quyền vị trí phù hợp** và giải thích mục đích riêng. Không xin GPS chỉ để reverse geocode một điểm mà user tự cung cấp.

### 4.6. Phân biệt lỗi service với lỗi quyền OS

Một ứng dụng có thể:

~~~text
Location permission: DENIED
User manually enters address: YES
Forward geocoding: CAN BE REQUESTED according to provider/network
~~~

Trường hợp khác:

~~~text
Location permission: GRANTED
Device location: available
Reverse geocoding provider: UNAVAILABLE / RATE_LIMITED
UI: show marker / coordinates; request address later
~~~

Quyền định vị không phải chìa khóa vạn năng cho geocoder, và lỗi geocoder không phải tín hiệu user đã tắt GPS. **Không buộc người dùng đổi permission để “sửa” 429 hoặc dịch vụ geocoding mất mạng.**

### 4.7. Khi nào dùng nhà cung cấp geocoding riêng?

Android Geocoder phù hợp một số trường hợp đơn giản, nhưng không cung cấp **hợp đồng quota, chất lượng địa chỉ, SLA và metadata giống nhau** trên mọi thiết bị. Nếu sản phẩm cần kết quả ổn định giữa Android/iOS, kiểm soát billing, metrics, autocomplete hoặc tuân thủ dữ liệu, có thể chọn một nhà cung cấp cụ thể qua API/plugin và **adapter chung**. Quyết định dựa trên:

- Phạm vi quốc gia/ngôn ngữ và chất lượng thử thực tế.
- Giấy phép hiển thị/sử dụng/cache kết quả.
- Quota, burst/QPS, giá, giới hạn billing.
- Latency, vùng xử lý dữ liệu, retention và quy định riêng tư.
- Hỗ trợ place identifiers, bias/filter, result precision.
- SLA/fallback và khả năng chuyển đổi nguồn mà không vi phạm license.

Đừng mặc định “SDK hệ thống luôn miễn phí và vô hạn” hoặc “API bên ngoài luôn chính xác hơn”. **Hãy benchmark bằng địa chỉ kiểm thử đại diện** và kiểm tra hợp đồng nhà cung cấp.

## 5. iOS: CLGeocoder và sự khác biệt với MapKit Search

### 5.1. CLGeocoder xử lý địa chỉ theo Core Location

Trên iOS, **`CLGeocoder`** cung cấp geocoding/reverse geocoding. Kết quả thường là **`CLPlacemark`**, có thể chứa:

- `location` (optional `CLLocation`).
- `name`, `thoroughfare`, `subThoroughfare`, `locality`, `subLocality`, `administrativeArea`, `country`, `isoCountryCode`, `postalCode`.
- `postalAddress` khi API/framework phù hợp; không giả luôn có mọi thành phần.

**CLGeocoder không giống MKLocalSearch**. `MKLocalSearch` và các API MapKit tìm kiếm địa điểm/POI có semantics và khả năng riêng. Nếu user tìm **“quán cà phê gần đây”**, không xem đó là truy vấn địa chỉ bưu chính `CLGeocoder` thông thường. Nếu cần **gợi ý khi gõ**, chọn một API autocomplete/search phù hợp, không gọi reverse geocoding sau từng ký tự.

### 5.2. Swift: forward geocode với kết quả kiểu domain

~~~swift
import CoreLocation

struct IOSGeocodeCandidate {
    let coordinate: CLLocationCoordinate2D
    let label: String
    let countryCode: String?
}

final class ForwardGeocodingService {
    private let geocoder = CLGeocoder()

    func search(
        _ query: String,
        completion: @escaping (Result<[IOSGeocodeCandidate], Error>) -> Void
    ) {
        let trimmed = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            completion(.success([]))
            return
        }

        geocoder.geocodeAddressString(trimmed) { marks, error in
            if let error {
                completion(.failure(error))
                return
            }
            let candidates = (marks ?? []).compactMap { mark in
                guard let point = mark.location?.coordinate else {
                    return nil
                }
                return IOSGeocodeCandidate(
                    coordinate: point,
                    label: mark.name
                        ?? mark.locality
                        ?? "Địa điểm gợi ý",
                    countryCode: mark.isoCountryCode
                )
            }
            completion(.success(candidates))
        }
    }

    func cancel() {
        geocoder.cancelGeocode()
    }
}
~~~

**Đoạn code là minh họa**: cần `Foundation` hoặc import phù hợp cho chuỗi, owner/lifecycle rõ, xử lý result trên main actor khi cập nhật UI, và **quản lý request theo thứ tự**. Không gọi nhiều `search()` song song trên cùng `CLGeocoder` mà không thiết kế concurrency. Có thể hủy request bằng `cancelGeocode()`, nhưng callback hủy vẫn có thể đến; UI cần kiểm tra request ID trước khi hiển thị.

### 5.3. Swift: reverse geocode một tọa độ có sẵn

~~~swift
import CoreLocation

final class ReverseGeocodingService {
    private let geocoder = CLGeocoder()

    func reverse(
        latitude: Double,
        longitude: Double,
        completion: @escaping (Result<[CLPlacemark], Error>) -> Void
    ) {
        guard latitude.isFinite,
              longitude.isFinite,
              (-90.0...90.0).contains(latitude),
              (-180.0...180.0).contains(longitude) else {
            completion(.success([])) // Production: InvalidInput riêng.
            return
        }

        let location = CLLocation(
            latitude: latitude,
            longitude: longitude
        )
        geocoder.reverseGeocodeLocation(location) { marks, error in
            if let error {
                completion(.failure(error))
            } else {
                completion(.success(marks ?? []))
            }
        }
    }

    func cancel() {
        geocoder.cancelGeocode()
    }
}
~~~

Trong production, input sai phải trả **InvalidInput** chứ không đánh đồng với **NoMatch** như đoạn rút gọn; **CLGeocoder** có thể gặp lỗi network hoặc geocode service, và iOS có thể giới hạn khối lượng truy vấn. Cần một state máy chủ/ứng dụng cho việc hủy, no result, lỗi retryable và đã hết ngân sách.

### 5.4. Phân loại lỗi CLGeocoder

Một số lỗi Core Location có thể báo qua **`CLError`**, như:

- Không tìm thấy kết quả geocoding.
- Lỗi mạng.
- Truy vấn bị hủy.
- Kết quả không đầy đủ.
- Lỗi provider/hệ thống khác.

Không “tối ưu” bằng cách biến mọi error thành **mảng rỗng**. Với UI, **NoMatch** có thể khuyên sửa địa chỉ, **Offline** gợi ý nhập tay và thử sau, **Cancelled** không hiển thị snackbar lỗi đỏ, còn **RateLimited** phải đợi hoặc giảm số request.

### 5.5. Không dùng một CLGeocoder cho nhiều nguồn kích hoạt tự do

Một người có thể gõ liên tục, kéo marker và chuyển màn hình cùng lúc. Nếu một `CLGeocoder` duy nhất nhận các yêu cầu chồng nhau không được điều phối:

- Truy vấn mới có thể xung đột/hủy truy vấn cũ tùy API.
- Kết quả cũ đến sau và ghi đè nội dung hiện tại.
- UI có thể hiện nhãn địa chỉ không thuộc pin hiện đang chọn.
- Số request vượt mức cần thiết.

Thiết kế một **GeocodingCoordinator** nhận các tác vụ có **request ID**, quản lý **một truy vấn hiện hành hoặc concurrency hữu hạn**, hủy/bỏ kết quả cũ, và chỉ cập nhật UI của **cùng marker/report/scene**.

### 5.6. iOS privacy: không xin vị trí chỉ để geocode text

Ví dụ:

~~~text
User typed: "Địa chỉ mẫu tại thành phố khác"
App calls CLGeocoder.geocodeAddressString(...)
Device current location: NOT REQUESTED
~~~

Không cần `requestWhenInUseAuthorization()` chỉ để tìm một địa chỉ do người dùng nhập. Nhưng nếu app bấm **“Dùng vị trí hiện tại”**, việc lấy vị trí qua `CLLocationManager` là thao tác khác và phải xin quyền/giải thích theo Core Location. Reverse geocoding có thể gửi tọa độ qua dịch vụ mạng; **OS location permission không thay quyền riêng tư/chính sách disclosure cho nhà cung cấp**.

### 5.7. Kết quả Android và iOS không luôn giống nhau

Với cùng một chuỗi:

~~~text
Input = "Địa chỉ Mẫu, thành phố Ví Dụ"
Android Geocoder result A: [A1, A2]
iOS CLGeocoder result B: [B1]
Provider web result C: [C1, C2, C3]
~~~

Ví dụ là mô phỏng để giải thích **khác nguồn dữ liệu và backend**; không phải kết quả đã chạy. **Không kiểm thử bằng cách assert Android Address đầu tiên phải khớp hoàn toàn iOS CLPlacemark đầu tiên**. Nên test những bất biến sản phẩm chung: input hợp lệ, tọa độ có range đúng, người dùng có thể chọn, không bịa khi rỗng, không commit nếu chưa xác nhận, fallback hoạt động.

## 6. Hợp đồng kết quả thống nhất và trạng thái UI

### 6.1. Không trả `GeoPoint?` duy nhất

Nếu repository chỉ trả `GeoPoint?`, caller khó phân biệt:

- Không có địa chỉ khớp.
- Thiếu mạng.
- Hết quota.
- Backend/SDK không được hỗ trợ.
- User hủy.
- Input không hợp lệ.
- Có nhiều ứng viên cần chọn.

Đề xuất một **sealed result**:

~~~kotlin
sealed interface GeocodeResult {
    data class Candidates(
        val items: List<GeoCandidate>,
        val source: String,
        val fetchedAtMillis: Long
    ) : GeocodeResult

    data object NoMatch : GeocodeResult
    data object InvalidInput : GeocodeResult
    data object Offline : GeocodeResult
    data object RateLimited : GeocodeResult
    data object QuotaExhausted : GeocodeResult
    data object ProviderUnavailable : GeocodeResult
    data object UnauthorizedProvider : GeocodeResult
    data object Cancelled : GeocodeResult
    data class TemporaryFailure(val reason: String) : GeocodeResult
    data class PermanentFailure(val reason: String) : GeocodeResult
}

data class GeoCandidate(
    val latitude: Double,
    val longitude: Double,
    val label: String,
    val providerRecordId: String?
)
~~~

`RateLimited` có thể cần **retryAfter** từ header/provider response, `QuotaExhausted` có thể cần **reset time** hoặc **budget gate** ở server. Đừng đưa raw API key/error payload/URL chứa địa chỉ vào UI hoặc analytics.

### 6.2. State của một màn hình tìm địa chỉ

~~~text
Idle
  -> InputChanged
  -> WaitingForDebounce
  -> Loading(query, requestId)
      -> Candidates(1..N)
      -> NoMatch
      -> Offline / ProviderUnavailable
      -> RateLimited(retryAfter?)
      -> Failed
  -> UserSelected(candidate)
  -> Confirmed(locationMethod=GEOCODED_AND_USER_CONFIRMED)
~~~

**Nếu truy vấn mới bắt đầu, kết quả của truy vấn cũ không được update màn hình như ứng viên của truy vấn mới.** Có thể giữ hiển thị kết quả cũ có nhãn rõ khi tải lại, nhưng không được cho chúng “lén” trở thành dữ liệu xác nhận của chuỗi input mới.

### 6.3. State của màn hình reverse geocode

~~~text
Map pin moved
  -> PointChanged
  -> ReverseLookupPending
  -> Geocoder result
      -> SuggestedAddress(label)
      -> NoNearbyAddress
      -> RateLimited / Offline
  -> User confirms pin, optionally edits address
~~~

**Marker và địa chỉ là hai trường khác nhau.** Khi reverse geocoding thất bại, nếu sản phẩm cho phép, người dùng vẫn có thể xác nhận **marker** và nhập nhãn bằng tay; không cần xóa điểm hay yêu cầu GPS permission lần nữa.

### 6.4. Cẩn trọng với `NoMatch`

Một request **đã thực hiện thành công** nhưng **không có kết quả** là `NoMatch`. Một request **không chạy được vì mạng/quota/permission** không thể chứng minh địa chỉ không tồn tại, nên không hiển thị:

> “Địa chỉ này không có thật.”

Thay vào đó:

> “Chưa tìm thấy kết quả phù hợp. Hãy bổ sung tỉnh/thành phố hoặc chọn trực tiếp trên bản đồ.”

Đây vẫn chỉ là **chưa tìm thấy trong dữ liệu của provider**, không phải xác nhận địa chỉ hợp lệ/không hợp lệ theo pháp lý.

### 6.5. Không nhầm confidence với tính chính xác tuyệt đối

Nếu nhà cung cấp trả **match score/confidence/result type**, đọc đúng hợp đồng trước khi dùng làm ngưỡng. Một kết quả “street level” có thể đủ để **đặt vùng**, nhưng chưa đủ để **giao tận cửa**. Bỏ trường score hoặc đánh dấu **unknown** nếu SDK hệ thống không cung cấp, không tự cho 100 điểm để đơn giản hóa UI.

### 6.6. Sơ đồ đối chiếu toàn bộ trạng thái

~~~mermaid
flowchart TD
    A["Text address hoặc GeoPoint đã được xác nhận"] --> B{"Valid input?"}
    B -->|Không| V["INVALID_INPUT — yêu cầu sửa"]
    B -->|Có| C["Policy/budget/cache check"]
    C -->|Cache hợp lệ và được phép| H["Candidates từ cache + metadata"]
    C -->|Quota/budget blocked| Q["RATE_LIMITED hoặc QUOTA_EXHAUSTED"]
    C -->|Cần gọi| D{"Network/provider response"}
    D -->|Có ứng viên| E["CANDIDATES"]
    D -->|Không khớp| N["NO_MATCH"]
    D -->|Offline| O["OFFLINE"]
    D -->|429 hoặc provider throttle| R["RATE_LIMITED + backoff"]
    D -->|Auth/invalid| P["PERMANENT_FAILURE/CONFIGURATION"]
    D -->|5xx/timeout| T["TEMPORARY_FAILURE"]
    H --> F["User preview và chọn/confirm"]
    E --> F
    N --> G["Nhập tay/chọn marker"]
    O --> G
    Q --> G
    R --> G
    T --> G
    F --> S["Lưu locationMethod + provenance đúng owner"]
~~~

Không phải provider nào cũng gửi status code trực tiếp: Android Geocoder/CLGeocoder có thể trả exception/callback lỗi không giống HTTP 429. **Mapper của adapter** cần phân loại những gì thực sự quan sát được, không “phát minh” `Retry-After` khi SDK không cung cấp.

## 7. Các loại giới hạn dịch vụ: rate limit, quota, chi phí và quyền sử dụng

### 7.1. “Hết giới hạn” có nhiều nghĩa

Một nhà cung cấp geocoding có thể áp dụng nhiều nhóm giới hạn độc lập:

| Giới hạn | Ví dụ triệu chứng | Phản ứng phù hợp |
| --- | --- | --- |
| **Rate limit / requests per second** | Request dồn dập trong vài giây bị từ chối. | Giảm burst, queue có giới hạn, backoff và tôn trọng Retry-After. |
| **Concurrency limit** | Quá nhiều kết nối/truy vấn đồng thời. | Giới hạn số tác vụ in-flight, cancel obsolete requests. |
| **Quota theo ngày/tháng** | Không thể tiếp tục dù request chậm. | Ngừng gọi tới khi reset/được cấp quota, fallback nhập tay. |
| **Chi phí/billing budget** | Ứng dụng tự đạt ngưỡng chi tiêu an toàn. | Chặn request không cần thiết, cảnh báo vận hành, không tự tăng ngân sách. |
| **Per-user/app/project quota** | Một user hoặc API key bị giới hạn riêng. | Scope key và user, không dùng key khác để lách quy định. |
| **Độ dài/tính hợp lệ query** | 400/422, bad request. | Validate, sửa input; không retry nguyên request. |
| **Chính sách dùng dữ liệu** | Cache/bulk download/trưng bày trên map không đúng license. | Điều chỉnh kiến trúc, attribution và storage theo terms. |
| **Hạn chế khu vực/sản phẩm** | Geocode một loại địa điểm/country không có coverage. | Nêu “không có kết quả/có thể chưa hỗ trợ”, không hứa đầy đủ. |

**Quota tổng** và **rate limit ngắn hạn** khác nhau: 429 có thể là throttle tạm thời, nhưng một số provider dùng mã riêng cho quota/billing exceeded. Không tự phân loại dựa vào **mỗi HTTP status** mà bỏ nội dung hợp đồng/mã lỗi provider.

### 7.2. Ví dụ tính tải khi gọi theo từng ký tự

Giả định hoàn toàn minh họa: một người gõ 20 ký tự, UI phát 20 request trong vài giây. Có 100 người làm vậy cùng lúc:

\[
20 \times 100 = 2\,000\ \text{request}
\]

Chỉ một lần gõ địa chỉ, hệ thống đã gửi 2.000 request thay vì vài truy vấn hợp lý. Nếu màn hình còn gọi forward geocode lúc render, gắn marker, rồi reverse lại ngay, số request tăng hơn nữa.

**Giải pháp không phải chỉ tăng quota**. Trước hết cần phân biệt:

- **Autocomplete**: gợi ý trong lúc nhập, dùng API có contract/session token phù hợp.
- **Final geocoding**: chỉ gọi cho chuỗi người dùng dừng gõ hoặc xác nhận.
- **Reverse geocoding**: chỉ gọi cho marker đã ổn định, không sau mỗi frame khi kéo.

### 7.3. Cấp ngân sách request theo tầng

Một kiến trúc cân bằng:

~~~text
UI:
  debounce / ignore unchanged query / latest-request-wins
        |
Repository:
  cache / bounded concurrency / short retry
        |
Backend gateway (nếu dùng web provider):
  authenticated caller
  per-user + per-app rate limiter
  daily/monthly budget counters
  provider API key isolation
  circuit breaker + audit/metrics
        |
Geocoding provider
~~~

**Client-side limiter không đủ bảo vệ ngân sách toàn ứng dụng** nếu nhiều người dùng/thiết bị cùng gửi. Nếu API key dùng chung và provider tính phí theo request, nên cân nhắc **server-side gateway** để quản lý khóa, quota và chính sách. Tuy nhiên, gateway cũng xử lý dữ liệu địa chỉ/vị trí nên phải có bảo vệ và mục đích riêng.

### 7.4. Rate limit theo token bucket

**Token bucket** là một chính sách phổ biến: có sức chứa `capacity`, token được nạp theo `refillRate`, mỗi request tiêu thụ một token. Nếu không đủ token, request **chờ có giới hạn hoặc bị từ chối/đưa vào hàng đợi**.

Ví dụ mô phỏng (không phải quota nhà cung cấp thật):

~~~text
capacity = 5 tokens
refill = 1 token/second
cost = 1 token/request

at t=0: 5 requests được nhận
request thứ 6: wait hoặc throttle
at t=1s: có thể có thêm 1 token
~~~

Token bucket hữu ích cho **burst hữu hạn**, nhưng không thay thế **quota/ngày** và **số request đồng thời**. Một queue vô hạn sẽ gây áp lực memory và giữ các truy vấn đã lỗi thời; đặt **max queue length, deadline và cơ chế cancel**.

### 7.5. Những ngưỡng phải xuất phát từ hợp đồng thật

Không hard-code:

~~~text
ALL_PROVIDER_LIMITS = 1000 requests/day // không có cơ sở
ALL_PROVIDER_RATE  = 10 queries/sec     // không có cơ sở
~~~

Các nhà cung cấp có cách tính usage, billing và free tier khác nhau; mức giới hạn có thể phụ thuộc tài khoản, gói, endpoint, region và điều khoản hiện hành. Trong cấu hình:

~~~text
GeocodingPolicy:
  provider = <provider chosen by product>
  rateLimit = <from contract>
  maxConcurrent = <from contract + load test>
  dailyBudget = <from billing decision>
  retryMaxAttempts = <bounded risk policy>
  permittedCaching = <from terms>
  allowedDisplay = <from terms>
~~~

Chỉ sau khi team xác minh thông tin hợp đồng và ngày hiệu lực mới đặt ngưỡng thực. **Không coi các con số minh họa trong bài là giá hoặc quota hiện hành.**

### 7.6. 429 và Retry-After

Với HTTP geocoding API, response **429 Too Many Requests** thường gợi ý giới hạn tần suất, nhưng cách xử lý cụ thể tùy hợp đồng. Nếu response có **`Retry-After`**:

- Header có thể chứa **số giây** hoặc **ngày HTTP**.
- Xác định thời điểm được phép thử lại, theo giới hạn/cấu hình an toàn.
- Đừng retry trước thời điểm provider yêu cầu.
- Hạn chế các retries trên **cùng một truy vấn còn hiệu lực**; user có thể đã gõ địa chỉ mới.
- Nếu deadline của màn hình đã qua, hiển thị fallback thay vì giữ loading vô hạn.

**Không phải 429 nào cũng có Retry-After**; khi thiếu header, dùng chính sách backoff phù hợp hợp đồng và giới hạn attempt. Nếu lỗi là **quota exhausted/billing disabled**, retry nhanh sẽ không giúp; chuyển trạng thái **QUOTA_EXHAUSTED**.

### 7.7. Retry có giới hạn, exponential backoff và jitter

Ví dụ tính delay cho lỗi tạm thời:

\[
d_n=\min(d_{\max},d_{\text{base}}\times 2^{n-1}),
\qquad \text{delay}\sim U(0,d_n).
\]

**Full jitter** giúp nhiều máy không đồng loạt retry đúng cùng thời điểm sau sự cố. Những giá trị `dBase`, `dMax`, số lần tối đa và deadline phải xuất phát từ SLO, user experience, provider policy và ngân sách, không dùng một hằng số cho mọi endpoint.

Một logic mẫu:

~~~text
onTemporaryError:
  if request is obsolete -> do not retry
  if deadline exceeded -> return TemporaryFailure
  if attempts exceeded -> return TemporaryFailure
  if provider says Retry-After -> wait at least accordingly
  else -> backoff with jitter
  acquire limiter slot again
  retry only while user action still relevant
~~~

**Không retry vô hạn từ coroutine/worker**, nhất là trên mạng di động hoặc khi API tính phí theo request. **Đừng retry 400, 401, 403, key revoked hoặc invalid coordinate** như lỗi mạng tạm.

### 7.8. Bảng trạng thái HTTP của provider web

| Response/điều kiện | Cách diễn giải thường gặp | Hành động |
| --- | --- | --- |
| **200 + candidates** | Có ứng viên, có thể mơ hồ. | Validate, show preview; user confirm. |
| **200 + empty** | Không tìm thấy theo provider. | NO_MATCH; cho sửa chuỗi/chọn pin. |
| **400/422** | Payload/định dạng không hợp lệ. | Sửa input/code; không retry y nguyên. |
| **401/403** | Key/authorization/product restriction, có thể còn policy khác. | Cấu hình/permission error, cảnh báo vận hành; không yêu cầu OS GPS permission vô cớ. |
| **404** | Theo endpoint có thể là not found hoặc path sai. | Đọc contract; không kết luận địa chỉ “không tồn tại” chỉ từ status. |
| **408/timeout** | Request chậm hoặc không hoàn tất. | Retry có điều kiện và deadline; không giữ spinner mãi. |
| **429** | Throttle, quota hoặc usage policy tùy provider. | Kiểm tra mã lỗi/header, limiter/backoff hoặc budget stop. |
| **500/502/503/504** | Lỗi tạm thời phía dịch vụ (thường gặp). | Retry bounded/backoff, fallback/circuit breaker. |
| **TLS/DNS/offline** | Không có đường mạng hợp lệ. | OFFLINE/NETWORK_FAILURE; cho nhập tay/queue nếu có policy. |
| **SDK callback generic error** | Không có HTTP status lộ ra. | Phân loại theo contract lỗi SDK, không tự gán 429. |

**HTTP 200 không có nghĩa candidate đúng**, và **HTTP 429 không phải mã lỗi quyền định vị của Android/iOS**. Khi có nhiều tầng (app → backend gateway → provider), status mà client nhận có thể do **gateway của bạn** phát; cần trace/error contract rõ để tránh hiểu nhầm.

### 7.9. Không dùng dự phòng để lách quota

Nếu nhà cung cấp A giới hạn request, tự động thử cùng query trên B rồi C với **API keys/tài khoản khác nhau chỉ để né chính sách** có thể vi phạm điều khoản, tốn phí, tăng rò rỉ địa chỉ và làm kết quả khác. Fallback multi-provider chỉ nên:

1. Có **quyền sử dụng/giấy phép** cho từng provider và loại dữ liệu.
2. Có **mục đích/disclosure** về xử lý dữ liệu vị trí.
3. Có thuật toán chọn nguồn, provenance và cách giải thích kết quả.
4. Tôn trọng **circuit breaker, retry budget** và giới hạn của từng bên.
5. Không tự gửi lại cùng địa chỉ nhạy cảm cho nhiều bên nếu chưa được phép.

### 7.10. Rate limiting và UI trách nhiệm

Một người dùng không cần thấy stack trace của 429. Thông báo tốt:

> “Dịch vụ tìm địa chỉ đang quá tải. Bạn có thể nhập địa điểm hoặc chọn điểm trên bản đồ; chúng tôi sẽ thử lại khi phù hợp.”

Nếu đã xác định **ngân sách tháng hết và không được retry**, không hứa “tự động trong vài giây”. Với app ghi báo cáo offline, nên cho user **lưu địa chỉ gõ tay** chứ không chặn toàn bộ form.

## 8. Debounce, cancellation và latest-request-wins

### 8.1. Vì sao debounce là cần nhưng chưa đủ

Khi người dùng gõ:

~~~text
"1"
"18"
"18 Đ"
"18 Đường"
"18 Đường Mẫu"
~~~

Nếu phát request sau mỗi ký tự, chúng có thể vừa tốn quota vừa trả về **không theo thứ tự**. Một luồng có debounce chờ người dùng dừng gõ trong một thời gian **do UX/load test quyết định** rồi mới tìm; với autocomplete chuyên dụng, dùng hợp đồng của API đó thay vì lạm dụng full geocoding endpoint.

### 8.2. Kiểm soát tối thiểu trước request

Một quy tắc chung:

~~~text
onTextChanged(raw):
  normalizeDisplayInput(raw)
  cancel pending debounce
  increment generation
  if input too short or invalid -> show hint
  else schedule query after debounce

when debounce fires:
  if generation changed -> abandon
  if cache hit and terms allow -> show cached
  else await limiter and start provider request

when result arrives:
  if generation != active generation -> discard stale response
  else render result state
~~~

**Nếu không thể cancel HTTP/SDK request thật**, vẫn phải **bỏ kết quả cũ**. Cancellation không phải bằng chứng request đã không tới server hoặc chưa tính quota; cần phối hợp với limiter để giảm request ngay từ đầu.

### 8.3. Kotlin Flow: debounce cho forward search

~~~kotlin
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.mapLatest

data class AddressSearchState(
    val query: String,
    val result: GeocodeResult
)

@OptIn(FlowPreview::class, kotlinx.coroutines.ExperimentalCoroutinesApi::class)
fun searchAddressChanges(
    input: Flow<String>,
    repository: suspend (String) -> GeocodeResult
): Flow<AddressSearchState> =
    input
        .map { it.trim() }
        .distinctUntilChanged()
        .debounce(350)  // Ví dụ UX để thử nghiệm, không phải chuẩn.
        .filter { it.length >= 3 }
        .mapLatest { query ->
            AddressSearchState(query, repository(query))
        }
~~~

`mapLatest` hủy coroutine xử lý query cũ khi query mới tới; **nếu SDK/HTTP không hủy được request**, kết quả của call cũ vẫn cần **generation check** trong adapter, và request cũ có thể đã tiêu quota. Các `filter` trong ví dụ không phát trạng thái xóa kết quả khi query ngắn/rỗng; production cần xử lý **Clear/Idle** để không giữ gợi ý cũ trên input mới. `350 ms` và tối thiểu ba ký tự chỉ là **giá trị thử UX**, cần kiểm chứng với ngôn ngữ, accessibility và API autocomplete.

### 8.4. Reverse geocode khi kéo marker

Kéo pin trong bản đồ có thể phát nhiều event mỗi giây. Không reverse geocode mỗi vị trí pixel:

~~~text
mapDragStarted -> cancel pending reverse / hide stale label
mapCameraMoving -> update visual pin only
mapDragEnded -> debounce short or lookup once for final coordinate
reverseResult -> validate same marker/request generation
userConfirms -> save selected coordinate + label if chosen
~~~

**Không dùng độ chính xác GPS để suy vị trí pin do user kéo**. Một pin trên bản đồ là lựa chọn thủ công (selection method), reverse geocode chỉ cung cấp nhãn gợi ý.

### 8.5. Tránh chuyển tiếp vô hạn forward ↔ reverse

Anti-pattern:

~~~text
User types address
 -> Forward geocode
 -> map pin moves
 -> Pin observer reverse geocodes
 -> address text changes
 -> Text observer forward geocodes again
 -> ...
~~~

Thiết kế **nguồn sự kiện** `USER_TEXT_CHANGED`, `USER_DRAGGED_PIN`, `GEOCODE_RESULT_APPLIED` và chỉ request ở **sự kiện người dùng phù hợp**. Một thay đổi state do provider trả về **không được kích hoạt truy vấn mới** nếu không có nhu cầu nghiệp vụ.

### 8.6. Không trùng request qua nhiều màn hình

Các trang “Địa chỉ giao hàng”, “Thông tin báo cáo” và “Bản đồ” có thể cùng truy vấn một địa chỉ. Một repository dùng cache/deduplicate **in-flight** request có thể chia sẻ kết quả khi **ngữ cảnh, provider, locale, privacy scope và điều khoản cache** cho phép. Nhưng không chia sẻ response địa chỉ cá nhân của account A sang account B chỉ vì chuỗi query giống nhau.

### 8.7. Hủy khi rời route hoặc đổi account

Khi user logout, đổi report hoặc đóng màn hình:

- Hủy debounce/job chưa bắt đầu.
- Nếu API hỗ trợ cancellation, hủy request in-flight.
- Đánh dấu **generation** cũ vô hiệu dù callback vẫn về.
- Không commit suggestion vào tài khoản/địa chỉ mới.
- Không log hoặc lưu cache cá nhân dưới key toàn cục.
- Chỉ đưa kết quả đã được user xác nhận vào repository đúng owner.

### 8.8. Giao diện khi đang throttle

Một trạng thái hợp lý:

~~~text
Đang tìm địa chỉ...
  [Hủy] [Chọn trên bản đồ]

Dịch vụ cần chờ trước khi truy vấn tiếp.
  [Nhập địa chỉ thủ công] [Thử lại khi được phép]
~~~

Không giữ spinner **vĩnh viễn** khi lượt đợi vượt deadline. Nếu tác vụ nhập địa chỉ quan trọng hơn nhãn geocoding, **save draft** phải không phụ thuộc hoàn toàn vào provider online.

## 9. Retry có ngân sách, circuit breaker và điều phối provider

### 9.1. Khi nào đáng retry?

**Thường đáng thử lại có giới hạn**: timeout tạm, một số 5xx, network chập chờn, 429 có reset time thích hợp. **Không nên tự retry**: query sai không sửa, API key bị thu hồi, không có quyền sản phẩm, người dùng hủy hoặc đã thay địa chỉ.

| Lỗi | Retry tự động? | Vì sao |
| --- | --- | --- |
| Timeout trước khi có response | Có thể, bounded. | Có thể transient; vẫn tốn request nếu provider đã xử lý. |
| 503 hoặc service overloaded | Có thể, backoff. | Hệ thống tạm thời không sẵn. |
| 429 kèm Retry-After | Chỉ sau thời hạn, nếu action còn cần. | Tôn trọng throttle. |
| Quota tháng đã hết | Không tự retry nhanh. | Chưa có khả năng thành công trước reset/quyết định billing. |
| 400 bad coordinates | Không. | Cần sửa input/logic. |
| 401 invalid API key | Không. | Lỗi cấu hình/credential. |
| User đã thoát màn hình | Không. | Không còn mục đích truy vấn. |
| NoMatch | Không retry cùng input ngay. | Không có kết quả trong dữ liệu hiện tại; khuyên sửa query. |

### 9.2. Mô hình retry budget

Một giới hạn ví dụ cho **tính năng UI tương tác**, chưa phải hằng số sản phẩm:

~~~text
totalDeadline = configured per feature
maxAttempts = small bounded number
perAttemptTimeout = configured
maxBackoff = configured
retryBudget = bounded per user/service

At each attempt:
  check request owner + deadline
  check local budget / circuit state
  acquire rate + concurrency slot
  perform request
  handle result
  if transient and still relevant -> delayed retry
  else -> fallback
~~~

Không gọi ba retry tức thì khi một request đã 429; điều đó **nhân mức tải và chi phí** trong lúc nhà cung cấp đang yêu cầu giảm.

### 9.3. Thuật toán chọn delay thuần Kotlin

~~~kotlin
import kotlin.math.min
import kotlin.random.Random

fun computeBackoffMillis(
    attempt: Int,
    baseMillis: Long,
    capMillis: Long,
    random: Random
): Long {
    require(attempt >= 1)
    require(baseMillis > 0 && capMillis >= baseMillis)
    require(capMillis < Long.MAX_VALUE)
    var cap = baseMillis
    repeat(min(attempt - 1, 30)) {
        cap = if (cap >= capMillis / 2) capMillis
              else min(capMillis, cap * 2)
    }
    return random.nextLong(from = 0, until = cap + 1)
}
~~~

Đoạn code **giới hạn `capMillis < Long.MAX_VALUE`** để phép tính `cap + 1` không overflow; trong production vẫn cần kiểm soát cấu hình và deadline/budget ở caller. Đây là ví dụ tư duy **bounded exponential backoff có jitter**, không tự thực hiện việc sleep hoặc retry. Nếu provider gửi `Retry-After`, ứng dụng phải lấy thời điểm tối thiểu đó làm ràng buộc, **không dùng jitter ngắn hơn để phá giới hạn**.

### 9.4. Circuit breaker để tránh làm trầm trọng lỗi

Khi provider liên tục timeout/503:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi vượt ngưỡng theo sliding window
    Open --> HalfOpen: Qua cooldown
    HalfOpen --> Closed: Probe thành công
    HalfOpen --> Open: Probe lỗi hoặc lại bị giới hạn
~~~

- **Closed:** cho phép request khi trong quota/limiter.
- **Open:** tạm ngăn các request mới, trả fallback hoặc cache hợp lệ.
- **Half-open:** thử **rất ít probe** có ngân sách, không cho cả nghìn client cùng thử lại.

Circuit breaker phải phân biệt **lỗi hệ thống** và **NoMatch/invalid input**: địa chỉ người dùng gõ sai không nên làm breaker mở cho toàn bộ dịch vụ.

### 9.5. Quyết định retry ở server hay client

Nếu app dùng **API gateway tự quản**:

- Client retry ngắn cho lỗi mạng giữa app và gateway theo contract.
- Gateway có thể retry provider ở tầng server, nhưng **hai tầng không nên nhân retry** không giới hạn.
- Ví dụ client retry 3 lần, gateway retry 3 lần mỗi lần có thể sinh tới **9 request tới provider** cho một thao tác.
- Cần **retry ownership** rõ, structured errors, request ID và ngân sách tổng.

Nếu app dùng Android Geocoder/CLGeocoder trực tiếp, không có quyền kiểm soát đầy đủ backend của SDK; hạn chế request ở UI, phân loại lỗi và dùng fallback. **Không lách quota hệ thống bằng nhiều CLGeocoder instances/thiết bị/keys**.

### 9.6. Batch geocoding không mặc định được phép

App có thể muốn geocode **10.000 địa chỉ đơn hàng**:

- Một số provider có **batch endpoint** với giá/quota/terms riêng.
- Một số không cho phép **bulk geocoding hoặc lưu kết quả lâu dài**.
- Một nghìn lời gọi đồng thời từ mobile không phải phương án an toàn.
- Retry một batch có thể tạo duplicate bills/traffic nếu không có checkpoint/idempotency.
- Dữ liệu địa chỉ khách hàng có rủi ro quyền riêng tư và xuất ra nhà cung cấp.

Nếu có use case nghiệp vụ này, thiết kế **server-side batch job được phép, throttled queue, resumable checkpoints, scoped authorization**; **không** biến ví dụ UI một địa chỉ thành công cụ bulk harvester.

### 9.7. Cảnh báo vận hành và quyết định không tự động

Một số quyết định cần người vận hành:

- Tăng budget/billing.
- Chuyển sang provider B có điều khoản sử dụng khác.
- Bật lưu cache dài hơn.
- Gửi dữ liệu địa chỉ sang một vùng xử lý mới.

App nên **graceful degrade** và có metrics đủ để quyết định; **không tự tăng ngân sách hoặc thay nhà cung cấp** chỉ vì một HTTP error.

### 9.8. Giữ trải nghiệm khi dịch vụ giảm chất lượng

Khi forward geocode offline:

> “Không thể tra địa chỉ ngay lúc này. Bạn có thể lưu địa chỉ đã nhập hoặc đặt điểm trên bản đồ nếu dữ liệu bản đồ đang có sẵn.”

Khi reverse geocode 429:

> “Chưa thể tìm tên địa điểm. Điểm đã chọn vẫn được giữ; bạn có thể nhập mô tả và tiếp tục.”

Khi nhà cung cấp không hỗ trợ địa phương:

> “Chưa có gợi ý phù hợp tại khu vực này. Hãy chỉnh vị trí trên bản đồ hoặc nhập thêm thông tin.”

**Không gán lỗi cho người dùng** khi quota là vấn đề dịch vụ; cũng không hiển thị “địa chỉ không tồn tại” khi hệ thống chưa truy vấn được.

## 10. Cache, giấy phép nhà cung cấp và sử dụng ngoại tuyến

### 10.1. Cache giúp giảm chi phí nhưng không mặc định được phép

Một số ứng dụng có thể cache geocoding responses để:

- Tránh gọi lại khi người dùng mở màn hình cũ.
- Giảm độ trễ UI.
- Tiết kiệm quota khi một địa chỉ được tra nhiều lần.
- Hiển thị kết quả cuối được xác nhận khi offline.

Nhưng **provider terms có thể giới hạn việc lưu trữ, thời gian cache, cách hiển thị, attribution và việc sử dụng dữ liệu với bản đồ của nhà cung cấp khác**. Không tự đặt TTL 90 ngày rồi coi hợp lệ với mọi API. Cần xác minh hợp đồng được áp dụng cho **endpoint cụ thể**; kết quả từ Android/iOS system geocoder cũng không đương nhiên có quyền được đem lưu vĩnh viễn hoặc phát hành thành một cơ sở dữ liệu riêng.

### 10.2. Những loại dữ liệu có vòng đời khác nhau

| Loại dữ liệu | Ví dụ | Quy tắc cần xét |
| --- | --- | --- |
| **Input user typed** | “18 Đường Mẫu…” | Có thể là dữ liệu báo cáo/hồ sơ khách hàng; chỉ lưu theo mục đích/consent. |
| **Provider candidate** | Label/tọa độ/place ID do API trả | Caching/display theo terms, stale policy và attribution. |
| **User-confirmed point** | User kéo pin và nhấn Xác nhận | Dữ liệu lựa chọn của user; vẫn cần privacy/business retention. |
| **Reverse label** | Địa chỉ gợi ý từ tọa độ | Có thể cũ/sai; không dùng như chứng thực địa chỉ. |
| **Map tile** | Một ô bản đồ tải trước | Terms/cache khác với geocoder, không nên gộp chung TTL. |
| **Search suggestion** | Gợi ý autocomplete trong phiên | Có thể có policy về session token, không lưu như một địa chỉ đã xác nhận. |

**Dữ liệu do người dùng xác nhận** và **dữ liệu do provider tạo** có quyền sở hữu/giấy phép khác nhau. Một báo cáo lưu tọa độ tự chọn không nhất thiết đồng nghĩa có thể copy toàn bộ provider metadata vào kho vĩnh viễn.

### 10.3. Khóa cache cho forward geocoding

Cache key không nên chỉ là `query.trim()`. Kết quả có thể khác khi:

~~~text
ForwardCacheKey:
  provider + endpoint/product
  queryCanonicalForm
  language/locale
  countryBias / region filter / bounding box
  data/version selector if provider exposes it
  privacy/account scope when required
  policyVersion
~~~

Nếu không tính **country bias**, chuỗi “Springfield” ở hai vùng khác có thể bị dùng chung sai. Nếu không tính **locale**, label tiếng Việt/tiếng Anh bị trộn. Nếu không tính **account scope** trong dữ liệu có địa chỉ riêng tư, kết quả/suggestions của account A có thể lộ sang B.

### 10.4. Cache reverse theo tọa độ cẩn thận

Về kỹ thuật, có thể quantize/round tọa độ để nhiều điểm gần nhau dùng chung request; **điều này thay đổi ngữ nghĩa**:

~~~text
Reverse for:
  A: (lat1, lon1)
  B: (lat2, lon2), rất gần A

If rounded to same key:
  B may receive A's address label
~~~

Điều này có thể chấp nhận cho **nhãn khu vực** nhưng sai cho **địa chỉ giao tận cửa** hoặc **điểm kiểm tra chính xác**. Nếu dùng quantization:

1. Định nghĩa độ phân giải phù hợp **feature**.
2. Không đổi tọa độ user đã chọn trong dữ liệu report chỉ vì cache key bị làm tròn.
3. Ghi chú `approximateCacheMatch` hoặc giới hạn độ tin cậy.
4. Kiểm tra locale, provider, map data và license.
5. Không dùng cache quantization như cách kết luận hai địa chỉ là cùng một tài sản.

**Không lấy số chữ số thập phân làm bằng chứng độ chính xác**; tọa độ có thể nhiều chữ số nhưng nguồn ban đầu rất gần đúng.

### 10.5. TTL, negative cache và dữ liệu sai

**Positive cache:** có kết quả, cần TTL phù hợp terms và mức biến động dữ liệu.  
**Negative cache:** không tìm thấy, có thể cache ngắn hơn nếu terms cho phép vì dữ liệu mới có thể sớm xuất hiện.  
**Transient failure:** không nên ghi thành **NoMatch** được cache lâu.  
**RateLimit/Quota:** có thể lưu trạng thái bộ hạn chế/khung thời gian được phép, không cache lỗi đó như “địa chỉ không tồn tại”.

Thêm `fetchedAt`, `providerVersion` hoặc `expiresAt` khi có cơ sở. Nếu user đã **xác nhận/điều chỉnh** địa chỉ, không tự ghi đè dữ liệu báo cáo bởi một cache mới trả label khác khi app resume.

### 10.6. Quản lý lỗi thời khi offline

~~~text
Offline:
  - Geocoding provider network unavailable.
  - User typed address is still editable.
  - Cached candidate may be shown only when terms allow.
  - A user-confirmed marker/local draft remains accessible
    according to app policy.
  - New provider lookup may be queued for later
    only if user workflow requires it and consent/terms permit.
~~~

**Lưu địa chỉ người dùng nhập** và **khẳng định đã geocode thành công** là hai việc khác nhau. UI có thể ghi:

> “Địa chỉ đã được lưu trên thiết bị. Chưa xác minh được điểm trên bản đồ vì dịch vụ tìm địa chỉ đang ngoại tuyến.”

Khi mạng trở lại, ứng dụng không nhất thiết phải tự di chuyển pin đang được người dùng xác nhận theo một ứng viên mới. Nếu cần đối chiếu lại, đề xuất **bản cập nhật để user duyệt**.

### 10.7. Lưu kết quả và attribution

Nhà cung cấp có thể yêu cầu hiển thị **attribution/logo/link**, giới hạn cách kết hợp kết quả geocoding với maps khác hoặc hạn chế lưu place ID/coordinates. Đừng bỏ attribution chỉ vì UI nhỏ; tìm thiết kế phù hợp license. Mọi thay đổi giữa provider A và B cần review **chính sách lưu cache và map interoperability**.

### 10.8. Cơ chế làm sạch khi đổi account/xóa dữ liệu

Nếu query chứa địa chỉ nhà riêng hoặc kho của account A:

- Cache kết quả trong account-specific scope hoặc phương án riêng tư phù hợp.
- Khi A logout, không hiện lịch sử gợi ý A cho B.
- Khi user xóa report/dữ liệu, xử lý provider-derived cache theo retention chính sách.
- Không dùng một key global có raw text làm đường dẫn file dễ đọc.
- Không chuyển cache địa chỉ sang cloud analytics ngoài mục đích.

**Không tự xóa dữ liệu của ứng dụng khác hoặc cơ sở dữ liệu geocoder của OS** để “làm sạch cache”; chỉ quản lý vùng dữ liệu do app có quyền sở hữu.

## 11. Thiết kế kiến trúc repository, gateway và data provenance

### 11.1. Tách UI khỏi Android/iOS provider

Một kiến trúc dễ test:

~~~mermaid
flowchart TD
    UI["UI tìm địa chỉ / marker"] --> VM["ViewModel / Coordinator"]
    VM --> R["GeocodingRepository"]
    R --> CACHE["Cache được phép + policy version"]
    R --> LIMIT["Request dedup + rate/concurrency limiter"]
    LIMIT --> ADAPTER["GeocodingProvider interface"]
    ADAPTER --> AND["Android Geocoder"]
    ADAPTER --> IOS["iOS CLGeocoder"]
    ADAPTER --> WEB["Gateway / Web provider"]
    R --> RESULTS["Typed result + provenance"]
    RESULTS --> VM
    VM --> CONFIRM["User confirms address/point"]
    CONFIRM --> DB["ReportRepository local + backend ACL"]
~~~

UI không nên biết provider HTTP URL/API key hoặc sự khác biệt của `CLPlacemark` vs `Address`. Adapter chuẩn hóa những trường **thực sự được cung cấp**, để repository xử lý **cache policy, rate limiter, cancellation và owner** theo cùng một contract.

### 11.2. Interface miền

~~~kotlin
interface GeocodingProvider {
    suspend fun forward(
        query: AddressQuery,
        requestContext: GeocodeRequestContext
    ): GeocodeResult

    suspend fun reverse(
        point: GeoPoint,
        requestContext: GeocodeRequestContext
    ): GeocodeResult
}

data class AddressQuery(
    val rawText: String,
    val languageTag: String,
    val countryCode: String?
)

data class GeocodeRequestContext(
    val requestId: String,
    val ownerScope: String,
    val deadlineMillis: Long,
    val policyVersion: String
)
~~~

**Đây là hợp đồng minh họa**, chưa có dependency injection hay production constructors đầy đủ. `ownerScope` có thể là account/profile/report scope; không gửi raw account IDs/secret trong provider URL nếu không cần. `deadlineMillis` phải dựa trên **monotonic clock** cho timeout trong process hoặc thời điểm absolute được lưu đúng kiểu; đừng dùng một long mơ hồ giữa elapsed realtime và Unix time.

### 11.3. Kết quả cần mang provenance

~~~text
GeocodingProvenance:
  provider = SYSTEM_ANDROID | SYSTEM_IOS | CONTRACT_PROVIDER_X
  endpoint = FORWARD | REVERSE | AUTOCOMPLETE
  queryKind = MANUAL_ADDRESS | USER_SELECTED_POINT | DEVICE_FIX
  language/country bias
  fetchedAt
  resultType/precision if provider reports it
  providerAttribution/caching restrictions
  policyVersion
~~~

Không đồng nhất **source=Android Geocoder** với **một database bản đồ cụ thể** nếu implementation thay đổi theo thiết bị/OS. Với provider web đã chọn, giữ tên/phiên bản sản phẩm mà hợp đồng công bố.

### 11.4. Account và business authorization

Giả sử nhân viên A đang chỉnh địa chỉ của đơn hàng O-101, rồi logout, B login trước khi provider trả:

~~~text
T0: A/O-101 query "Địa chỉ Mẫu"; requestId=G-42.
T1: HTTP geocoding đang chờ.
T2: A logout; B login.
T3: Response G-42 trả candidates.
Expected:
  UI B không tự render địa chỉ riêng của A;
  report/order của B không nhận marker A;
  repository không dùng credential B lưu địa chỉ A.
~~~

**Backend phải kiểm tra object-level authorization** khi lưu/chỉnh đơn hàng hoặc báo cáo. Geocoding thành công không chứng minh account hiện tại có quyền sử dụng địa chỉ, xem lịch sử, hoặc gắn dữ liệu vào mọi bản ghi.

### 11.5. Idempotency của “lưu địa chỉ đã chọn”

Một request forward geocode có thể lặp do retry; **số lần provider trả kết quả không được tự tạo nhiều địa chỉ/marker lưu vào đơn hàng**. Thao tác business nên diễn ra **sau user confirmation** với idempotency semantics phù hợp:

~~~text
Query G-42 -> Candidate C-1
User confirms C-1 for report R-101 -> command S-27
Backend accepts S-27 -> one location attached
Retry S-27 with same idempotency key -> not duplicate attachment
~~~

Không tự lấy **provider place ID** làm idempotency key cho mọi báo cáo; cùng một nơi có thể được gắn vào nhiều báo cáo khác nhau. Business command ID phải scope theo operation và resource.

### 11.6. Khi API key nên ở gateway

Đối với nhà cung cấp HTTP tính phí:

- Không hardcode **server secret** vào ứng dụng APK/IPA dưới dạng chuỗi có thể trích xuất.
- Dùng cơ chế **key hạn chế theo platform/app/signature/referrer** nếu provider hỗ trợ và có lý do dùng trực tiếp.
- Với tác vụ cần secret/budget/ACL server, đặt **backend gateway** để quản lý khóa và per-user policy.
- Gateway xác thực người gọi, giới hạn QPS, không cho dùng như open proxy miễn phí.
- Không log raw address/query, token hay provider key ở cả client và server ngoài mục đích.
- Giám sát billing và lỗi key/quota tách biệt.

Không coi “có một API key trong config” là đủ bảo vệ quota: key rò rỉ có thể làm phát sinh phí hoặc bị provider vô hiệu hóa.

### 11.7. Khi cần offline-first

Một bản ghi giao nhận có thể chứa:

~~~text
UserEnteredAddress:
  rawText = "Kho A, đường Mẫu..."
  geocodingStatus = PENDING_OFFLINE
  chosenGeoPoint = null
  userConfirmed = true (chỉ xác nhận chuỗi text)
~~~

Sau khi có mạng, app có thể đề xuất geocoded candidate; **không tự điền tọa độ như thể user đã xác nhận bản đồ**. Nếu user chọn pin khi offline từ bộ bản đồ hợp pháp có sẵn, lưu method **MAP_SELECTION** và provenance; chỉ reverse label sau nếu cần và được phép.

### 11.8. Multi-platform: dùng chung domain, giữ khác biệt provider

Với Kotlin Multiplatform, Flutter hoặc React Native:

- Chia sẻ **GeoPoint validation, state machine, latest-request-wins, cache key policy và business confirmation**.
- Bọc SDK native qua abstraction/plugin đúng nền tảng.
- Giữ khác biệt **Android Address/Geocoder** và **iOS CLPlacemark/CLGeocoder**.
- Không giấu `NoMatch` vs `ProviderUnavailable` dưới một boolean `success`.
- Test hiệu lực **cancellation, re-entry, navigation and permission/OS behavior** ở mỗi platform.

Một bridge trả `latitude: Double`, `longitude: Double` thôi chưa đủ nếu sản phẩm cần **provider attribution, input locale, confidence/precision, TTL và quota policy**.

## 12. Quyền riêng tư, bảo mật và dữ liệu vị trí nhạy cảm

### 12.1. Địa chỉ gõ tay cũng là dữ liệu nhạy cảm

Ngay cả khi người dùng không bật GPS, chuỗi `“Căn hộ X, số nhà…, phường…”` có thể tiết lộ nơi ở, địa điểm công việc, sức khỏe hoặc sự kiện riêng tư. **Geocode địa chỉ** có thể gửi chuỗi đó tới nhà cung cấp dịch vụ bên ngoài. Vì vậy:

1. Nêu **mục đích** và nhà cung cấp/loại xử lý khi disclosure/consent được yêu cầu.
2. Chỉ gửi trường cần thiết, không đính tên người nhận/số điện thoại/ghi chú đơn hàng nếu không cần.
3. Hạn chế lưu raw query trong logs, crash traces và analytics.
4. Xem xét vùng xử lý dữ liệu, retention của provider và hợp đồng.
5. Cho phép người dùng **nhập/lưu địa chỉ thủ công** nếu việc tra cứu không bắt buộc.

**Không cần quyền GPS để gửi một địa chỉ do user nhập tới geocoder**, nhưng vẫn phải bảo vệ thông tin đó theo chính sách riêng tư và pháp luật áp dụng.

### 12.2. Reverse geocode có thể chia sẻ tọa độ thiết bị với bên thứ ba

Nếu app lấy vị trí thiết bị và reverse geocode:

~~~text
Location API -> (lat,lon)
                 |
                 v
             Geocoder service
                 |
                 v
             Address suggestion
~~~

Đây có thể là một **luồng truyền dữ liệu ngoài máy** tùy SDK/provider. Quyền location OS cho phép app truy cập vị trí theo phạm vi nhưng **không tự thay thế** disclosure về việc gửi tọa độ sang bên thứ ba. Nếu mục đích chỉ cần chọn marker, có thể **không reverse geocode** hoặc hiển thị nhãn khu vực khi đủ.

### 12.3. Data minimization và vị trí gần đúng

Nếu cần vùng/quận để lọc dịch vụ, không gửi **tọa độ chính xác cao** lên provider/server nếu sản phẩm chỉ cần mức gần đúng và người dùng đã chọn chế độ hạn chế. Giải pháp **làm tròn hoặc giảm độ phân giải** cần thiết kế có cơ sở:

- Giảm số chữ số không chắc tạo mức bảo vệ riêng tư đủ.
- Reverse-geocoded label có thể vẫn tiết lộ một nơi nhạy cảm.
- Cần biết kích thước ô/độ phân giải thực theo vĩ độ và mục đích.
- Không giả rằng một điểm coarse là accurate doorstep.
- Không dùng cách giảm độ chính xác để vượt quyết định quyền OS.

### 12.4. Kết quả provider không là bằng chứng quyền sở hữu

Một địa chỉ tồn tại trên bản đồ không chứng minh người nhập:

- Sống hoặc làm việc tại đó.
- Được phép giao hàng/ra vào tòa nhà.
- Có quyền sửa hồ sơ tài sản ở đó.
- Được phép xem địa chỉ riêng tư của người khác.

Mọi quyết định **authorization và xác minh danh tính** phải đi qua hệ thống nghiệp vụ riêng, không dựa trên thành công của geocoding hoặc một `placeId`.

### 12.5. Những dữ liệu không nên log

Tránh:

~~~text
GET /geocode?address=<full home address>&key=<API secret>
userEmail=<email>
exactLocation=(lat,lon)
healthOrPersonalNotes=<sensitive information>
~~~

Thay bằng telemetry ít rủi ro:

~~~text
event=geocode_request_completed
operation=FORWARD
providerClass=CONTRACT_PROVIDER
status=RATE_LIMITED
elapsedMs=420
cacheHit=false
queryLengthBucket=medium
~~~

Số `420` là dữ liệu giả để minh họa format, không phải benchmark. **Ngay cả query hash** cũng có thể bị suy đoán từ tập địa chỉ nhỏ; không mặc định hash một địa chỉ đầy đủ là ẩn danh. Giữ request ID ngẫu nhiên, không chứa PII.

### 12.6. Bảo vệ dữ liệu truyền và lưu

- Gửi HTTP geocoding qua **TLS/HTTPS** với xác thực/chính sách provider thích hợp.
- Không bỏ certificate validation để “khắc phục mạng”.
- Bảo vệ cache/DB local và đồng bộ theo threat model.
- Không gửi secret API key qua log hoặc link chia sẻ.
- Ràng buộc request với account/user nếu gateway truy vấn dữ liệu riêng.
- Kiểm tra provider response trước khi lưu và render (không tin label/JSON luôn lành tính).
- Nếu hiển thị HTML/Markdown từ địa chỉ bên ngoài, escape/sanitize đúng framework; tránh injection qua `formattedAddress`.
- Quản lý data deletion và retention theo user/workspace.

### 12.7. Sai source sau đổi account/tenant

Một lỗi nghiêm trọng:

~~~text
A nhập địa chỉ nhà riêng trong form A.
Geocode đang chờ.
B đăng nhập trước response.
App lấy kết quả A làm gợi ý địa chỉ gần đây của B.
~~~

Ngay cả khi không commit vào DB, **UI/caches/telemetry** có thể đã làm lộ địa chỉ A. Phải partition **request context, cache và UI state** theo security scope phù hợp; callback kiểm tra generation trước mọi cập nhật.

### 12.8. Không lạm dụng geocoder làm dịch vụ xác định vị trí người khác

Không dùng reverse geocoding để suy “ai đang sống ở tọa độ X” hay xác định người cụ thể từ địa chỉ. Geocoding chỉ mô tả **dữ liệu địa lý**; không nên ghép với danh sách cá nhân theo cách vi phạm quyền riêng tư. Nếu business workflow cần kiểm tra địa điểm, giới hạn dữ liệu và người có quyền truy cập, tuân thủ luật/chính sách thực tế.

### 12.9. Hành vi khi người dùng không muốn geocoding

Một app có thể cho:

> “Không tra địa chỉ tự động. Tôi sẽ nhập nhãn địa điểm và đặt marker bằng tay.”

Nếu feature làm việc được với dữ liệu đó, không ép gọi geocoding để người dùng tiếp tục. Nếu pháp lý/nghiệp vụ đòi xác minh địa chỉ, phải **giải thích điều kiện thực** và cung cấp quy trình xử lý khi API không có dữ liệu, không đánh tráo thành “cần bật GPS”.

## 13. Chẩn đoán lỗi và quan sát chất lượng dịch vụ

### 13.1. Phân loại sự cố trước khi sửa

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đầu tiên | Cách xử lý |
| --- | --- | --- | --- |
| User gõ địa chỉ nhưng không thấy kết quả | Query mơ hồ, provider không có dữ liệu, invalid locale, request không chạy | Loại lỗi `NoMatch` hay `ProviderError`, raw input đã được giữ? | Gợi ý thêm vùng, chọn marker. |
| Kết quả nhảy giữa hai nơi khi đang gõ | Callback cũ đến sau query mới | requestId/generation, debounce, cache key | Latest-request-wins, không commit stale. |
| Reverse trả đường bên cạnh | Provider chọn nearest street hoặc thiếu số nhà | Candidate type, khoảng cách, map context | Hiển thị là gợi ý, user chỉnh marker/địa chỉ. |
| Android `Geocoder.isPresent()` true nhưng request lỗi | Provider backend/service/network không khả dụng | Callback error, device/OS/API level | ProviderUnavailable/TemporaryFailure, fallback. |
| iOS `CLGeocoder` trả canceled | User đổi query hoặc app tự cancel request | Coordinator request ID, lifecycle | Không coi cancel là lỗi cần retry. |
| Nhiều 429 sau khi mở màn hình | Query trên mỗi ký tự/re-render, burst lớn | Calls/min, in-flight, event sources | Debounce, request dedup, limiter. |
| Ngừng được 429 nhưng bill vẫn tăng | Retry tầng client và gateway nhân nhau | End-to-end attempt IDs và usage | Một retry owner, budget tổng. |
| 403 sau khi đổi API key | Sai product restriction, key, domain/app restrictions hoặc billing | Provider contract, error code và account config | Fix cấu hình, không yêu cầu user bật GPS. |
| HTTP 200 nhưng không có result | Không có match/coverage | Response shape, query/country filter | NoMatch; user sửa/nhập tay. |
| Request thành công nhưng không render map | Map SDK/tile/network/UI state lỗi | Geocode vs map render status riêng | Fix map layer, không gọi geocode lại vô hạn. |
| Địa chỉ tiếng Việt bị biến dạng | Encoding/normalization/locale sai | Raw input, Unicode, URL encoding | Giữ UTF-8/NFC, sửa serializer/locale. |
| Đổi account thấy lịch sử địa chỉ cũ | Cache key không scope user, state owner stale | accountScope, request generation | Partition cache, cancel/clear UI. |
| Không hoạt động offline dù marker đã chọn | App bắt buộc geocode để save | Workflow validation | Lưu marker/nhãn thủ công, trạng thái pending lookup. |
| Kết quả khác giữa iOS và Android | Backend/maps data/locale khác | API, timestamp, region bias | Validate business constraints, không assert string equality. |
| Kết quả đảo kinh/vĩ độ | GeoJSON lng/lat vs LatLng lat/lng | Serialization fields và range | Explicit mapping, kiểm tra vị trí trên map bằng fixture. |
| API trả centroid khi user cần số nhà | Độ chính xác nguồn không đủ | `resultType/precision` và user purpose | Xác minh bổ sung; không gọi đó là rooftop. |

### 13.2. Chuỗi truy vết không chứa địa chỉ nhạy cảm

~~~text
event=geocode.query_scheduled
requestId=random-id-42
scope=report_address
queryType=FORWARD
locale=vi-VN

event=geocode.provider_finished
requestId=random-id-42
provider=CONTRACT_PROVIDER_X
status=RATE_LIMITED
attempts=1
elapsedBucket=under_1s

event=geocode.fallback_shown
requestId=random-id-42
fallback=MANUAL_ADDRESS
~~~

Không đặt **full address** hay tọa độ vào `requestId`, route, crash breadcrumbs hoặc labels để “dễ debug”. Để phân tích vấn đề do địa chỉ cụ thể, dùng **bộ địa chỉ test tổng hợp**, cơ chế hỗ trợ an toàn/được đồng ý và retention phù hợp.

### 13.3. Các chỉ số nên quan sát

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Requests per user session** | Phát hiện request spam khi gõ. | Không cần lưu raw query. |
| **RateLimited ratio** | Thấy dấu hiệu throttle/burst. | Phân theo provider/endpoint, không đánh đồng quota với network. |
| **NoMatch ratio** | Chất lượng/cấu trúc địa chỉ và coverage. | NoMatch thật khác provider failure. |
| **P50/P95 lookup latency** | UX/nhà cung cấp chậm. | Đo bằng monotonic time, ghi trạng thái cache hit. |
| **Cache hit ratio** | Hiệu quả và khả năng stale. | Chỉ dùng cache nếu license cho phép. |
| **Cancelled/obsolete response ratio** | UI gọi quá nhiều hoặc người dùng chuyển tác vụ. | Kết quả cũ bị bỏ không phải lúc nào là lỗi. |
| **Cost per completed address** | Mức request dùng cho một địa chỉ được user xác nhận. | Gắn với budget và privacy scope, không lộ địa chỉ. |
| **Fallback completion rate** | Tính năng vẫn hoàn tất khi geocoder lỗi. | Hoàn tất manual khác geocode verified. |

**Đừng tối ưu tỷ lệ NoMatch bằng cách tự giả ứng viên**; điều đó tăng “success rate” nhưng giảm chất lượng địa chỉ thực. Metrics có ý nghĩa khi **phân loại đúng trạng thái**.

### 13.4. Điều cần tìm khi xảy ra incident quota

Một quy trình triage:

1. Xác định provider/endpoint/account bị ảnh hưởng và thời điểm bắt đầu.
2. Kiểm tra rate, burst, in-flight concurrency, attempts per user action.
3. Phân biệt `429 throttle` với **quota/budget exhausted** theo contract/provider response.
4. Tìm thay đổi gần nhất: auto-search per character, observer loop, retry storm, cache TTL, backend rollout.
5. Tạm giảm concurrency/disable nonessential suggestions nếu cần và theo change-control.
6. Cho user **nhập tay/chọn marker** trong lúc dịch vụ giảm chất lượng.
7. Khi service hồi phục, **không replay mọi query cũ** nếu user đã chuyển màn hình hoặc có rủi ro privacy/billing.
8. Viết regression test ngăn nguyên nhân ban đầu.

**Không tự xoay key, gọi nhiều provider khác để vượt quota, hoặc tăng billing tự động** nếu chưa có quyền/đánh giá chi phí.

### 13.5. Kiểm thử một thay đổi dữ liệu bản đồ

Nếu provider cập nhật tên đường hoặc phường:

~~~text
Before: provider label = "Địa chỉ A"
After:  provider label = "Địa chỉ B"
User-confirmed report location unchanged
~~~

App không được tự sửa địa chỉ pháp lý hoặc trường user-confirmed một cách âm thầm chỉ vì cache refresh. Nếu sản phẩm muốn cập nhật, phải định nghĩa **proposed update → review → confirmation**, giữ audit khi cần.

### 13.6. Một API không tự xác định lỗi thuộc GPS

Một chuỗi hoàn chỉnh có thể có:

~~~text
Step 1: permission granted -> device fix acquired
Step 2: reverse geocoder -> HTTP/service unavailable
Step 3: marker still available -> user can continue
~~~

Trong ví dụ này, **sự cố thuộc bước 2**, không phải quyền location OS ở bước 1. UX “Hãy bật định vị để tìm địa chỉ” là sai nguyên nhân; cần “Chưa tra được tên địa điểm, bạn có thể đặt marker và nhập mô tả”.

## 14. Thiết kế kiểm thử đa tầng cho geocoding

### 14.1. Các tầng kiểm thử riêng biệt

| Tầng | Đầu vào/fixture | Có thể chứng minh | Không thể tự chứng minh |
| --- | --- | --- | --- |
| **Domain unit test** | GeoPoint, fake candidates, fake errors | Range, state, latest-request-wins, chọn kết quả | Provider có dữ liệu thật. |
| **Repository integration** | Fake adapter, cache in-memory/DB, limiter | Cache key, idempotency, scoped storage, retry budget | License/provider real-world semantics. |
| **HTTP contract** | Stub server 200/400/429/500/Retry-After | Parser, HTTP-to-domain error mapping | Quota/billing chính xác trên account thật. |
| **Android instrumentation/device** | Android Geocoder/real provider trên OS đích | Availability, callback, UI thread/lifecycle | Android khác OEM/OS chưa thử. |
| **iOS XCUITest/device** | CLGeocoder và MapKit trên thiết bị thử | Cancellation, UI/scene, no result, real callback | Mọi dữ liệu bản đồ/OS. |
| **Load/operations** | Synthetic address traffic | Burst control, backoff/circuit, latency/cost model | Privacy compliance nếu chưa review. |
| **Privacy/security** | Fake addresses, account A/B | Không lộ logs, ACL, cache segregation | Toàn bộ luật/vùng xử lý nếu chưa đánh giá. |

Một unit test giả lập response 429 **không chứng minh** nhà cung cấp thực đã bị rate limit; nó chứng minh ứng dụng **xử lý đúng 429** theo contract. Một device test tại một thành phố **không chứng minh** toàn Việt Nam có dữ liệu địa chỉ đầy đủ.

### 14.2. Tạo bộ dữ liệu giả, không dùng địa chỉ riêng tư

~~~text
Report R-101: kho giả A
Address Q1: "18 Đường Mẫu, Phường Ví Dụ, Thành phố Ví Dụ"
Address Q2: "Đường Trùng Tên" (mơ hồ theo fake provider)
Address Q3: "" (rỗng)
Coordinate C1: latitude=10.123456, longitude=106.123456
Coordinate C2: latitude=91.0, longitude=106.0 (invalid)
Account A: technician-A / workspace W-1
Account B: technician-B / workspace W-2
Provider: FakeProvider trả kết quả được điều khiển
Quota: FakeLimiter có token/budget do test định nghĩa
~~~

**Địa chỉ Q1 không phải địa chỉ thật được xác minh**, và `C1` không khẳng định nằm ở đường Mẫu. Với test provider thực, nên dùng **địa điểm công khai đã được phép và có thể kiểm tra** trong test dataset tách biệt; không tải file người dùng thật lên CI.

### 14.3. Mock nhà cung cấp có đáp án rõ

~~~kotlin
class FakeGeocodingProvider(
    private val results: MutableMap<String, GeocodeResult>
) {
    val queried = mutableListOf<String>()

    suspend fun forward(query: String): GeocodeResult {
        queried += query
        return results[query] ?: GeocodeResult.NoMatch
    }
}
~~~

Test cần chứng minh **trạng thái và số request thực sự được phát**. Nếu kết quả là `RateLimited`, repository không được gọi lại trong cùng khung throttle khi chưa tới hạn, và UI còn **nhập tay**. Nếu query mới đã thay thế query cũ, không được commit candidates từ query cũ.

### 14.4. Kotlin unit test chọn kết quả và không bịa tọa độ

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GeocodingResultTest {
    @Test
    fun noMatchIsNotPointZeroZero() {
        val result: GeocodeResult = GeocodeResult.NoMatch
        assertTrue(result is GeocodeResult.NoMatch)
    }

    @Test(expected = IllegalArgumentException::class)
    fun invalidLatitudeIsRejected() {
        GeoPoint(latitude = 91.0, longitude = 106.0)
    }

    @Test
    fun candidatesNeedConfirmation() {
        val result = GeocodeResult.Candidates(
            items = listOf(GeoCandidate(
                latitude = 10.123456,
                longitude = 106.123456,
                label = "Điểm giả A",
                providerRecordId = null
            )),
            source = "FAKE",
            fetchedAtMillis = 123L
        )
        assertEquals(1, result.items.size)
        // Repo chưa save business report khi user chưa Confirm.
    }
}
~~~

**Ví dụ logic chưa gọi Android/iOS geocoder**, cũng chưa có assertion repository “không save” thực: muốn chứng minh điều đó, bổ sung fake ReportRepository có `saveCalls == 0` trước nút Confirm và `saveCalls == 1` sau action hợp lệ. Không ghi DEVICE PASS từ test này.

### 14.5. Test 429/Retry-After bằng fake HTTP

~~~text
Given:
  provider returns HTTP 429
  Retry-After: 10
  active request Q1 belongs to A/R-101

Expected:
  Q1 becomes RATE_LIMITED
  no immediate retry during 10s window
  fallback manual/map visible
  user may cancel
  if A logs out, no retry under B credentials
  retry remains bounded after restriction expires
~~~

**10 giây là response giả của test**, không phải giới hạn phổ quát của provider. Cần test cả Retry-After dạng HTTP-date và header malformed: không crash, áp dụng policy an toàn, không retry sớm vô lý.

### 14.6. Test callback cũ trả sau callback mới

~~~text
T0: User enters Q1; requestId 1 dispatched, fake provider holds response.
T1: User changes to Q2; requestId 2 dispatched.
T2: Fake returns candidates for Q2.
T3: Fake releases old candidates for Q1.
Expected:
  UI shows Q2 candidates only;
  Q1 result ignored;
  Q1 result not persisted as Q2 selection.
~~~

Dùng **barrier/controlled future/test dispatcher** thay vì `Thread.sleep` để đảm bảo thứ tự sự kiện. Nếu provider không cancel được Q1, nó vẫn có thể tính phí; test riêng **số request đã phát** và **số kết quả được commit**.

### 14.7. Test cache phù hợp policy

Một bộ test:

1. Cùng query, cùng locale/provider/account với cache hợp lệ → trả kết quả cache, không gọi mạng thêm.
2. Đổi country bias hoặc locale → key khác, không dùng sai candidates.
3. Đổi account khi query riêng tư → không trả cache A cho B.
4. TTL hết → không hiển thị stale như fresh.
5. Provider không cho phép cache → repository không lưu kết quả provider.
6. Negative cache nếu hợp đồng cho phép → không biến temporary failure thành NoMatch.

Test chính sách/điều khoản là **kiểm tra cấu hình pháp lý/kỹ thuật** của sản phẩm, không thể được chứng minh chỉ từ một unit function; cần review provider terms thực.

### 14.8. Test Android/iOS khác nhau nhưng cùng tiêu chí

**Android:**

- Có/không có Geocoder implementation.
- API 33+ callback vs legacy background call.
- Empty/partial Address, hasLatitude false.
- Activity recreation, user rời màn hình, trả kết quả muộn.
- Không xin location permission khi user chỉ nhập văn bản.

**iOS:**

- CLGeocoder no result/network/cancel.
- CLPlacemark thiếu location hoặc các thành phần address.
- Một request mới sau khi user sửa, request cũ bị hủy/bỏ.
- Scene background/foreground, iPad multi-scene.
- CLGeocoder text query không bắt buộc Core Location current-device permission.

**Cả hai:** dữ liệu mơ hồ phải có user selection; key/usage/telemetry được bảo vệ; quota/graceful fallback không làm mất nháp.

### 14.9. Kết quả thật phải có phạm vi chứng minh

Một test report:

~~~text
Test ID: Gxx
Platform / OS / Device:
Provider and version:
App build / SDK:
Query type: FORWARD | REVERSE
Locale / region bias:
Precondition: network, cache, quota, account:
Actions:
Expected:
Actual:
Evidence: sanitized request ID, state, screenshot:
Result: PASS / FAIL / NOT RUN
Unverified risk:
~~~

Nếu chỉ dùng **fake provider** thì báo **FAKE/UNIT PASS**. Nếu chạy Android emulator thì báo **EMULATOR**; nếu chạy trên iPhone thật thì ghi **DEVICE iOS**. Không nâng một thành công tình cờ trên một địa chỉ mẫu thành tuyên bố dịch vụ “địa chỉ Việt Nam chính xác 100%”.

## 15. Ma trận 48 ca kiểm thử G01–G48

Ma trận là **kế hoạch kiểm thử được đề xuất**, chưa phải bằng chứng ca nào đã chạy. Các ca dùng **fake address/provider hoặc môi trường sandbox được phép**; khi thử Android/iOS thật, ghi môi trường chính xác. Các kịch bản quota, timeout và account switch **độc lập**, không cộng dồn trạng thái giữa các ca nếu không thiết kế chuỗi thao tác riêng.

### 15.1. G01–G12: ngữ nghĩa và chất lượng đầu vào

| Mã | Tiền điều kiện và thao tác | Expected |
| --- | --- | --- |
| **G01** | Forward query là chuỗi rỗng/whitespace. | InvalidInput/Idle, không gọi provider. |
| **G02** | Query địa chỉ Unicode tiếng Việt có dấu. | Giữ UTF-8/NFC và nội dung gốc, không làm hỏng byte/nhãn. |
| **G03** | Query thiếu địa phương, fake provider trả hai nơi trùng tên. | CANDIDATES(2), user chọn; không auto-commit ứng viên đầu. |
| **G04** | Query không có kết quả từ provider đang hoạt động. | NO_MATCH, không sinh tọa độ `(0,0)`. |
| **G05** | Forward trả điểm nhưng chỉ có street-level precision. | Không giới thiệu là địa chỉ cửa/rooftop xác thực. |
| **G06** | Reverse tọa độ hợp lệ và provider trả nhãn đường gần đó. | Suggested address; người dùng có thể giữ pin/chỉnh nhãn. |
| **G07** | Latitude=91 hoặc longitude=181. | InvalidInput trước gọi mạng. |
| **G08** | Tọa độ `(0,0)` được cung cấp hợp lệ. | Không coi là null chỉ vì cả hai bằng 0. |
| **G09** | Provider dùng `[lon,lat]` GeoJSON còn app dùng `(lat,lon)`. | Serializer map đúng; không đảo trục sai. |
| **G10** | Địa chỉ có số nhà/ngõ/phường và dấu cách Unicode. | Không xóa thông tin cần thiết do normalize quá mức. |
| **G11** | Cùng text, khác locale/country bias. | Không chia sẻ cache key không phù hợp; kết quả có thể khác. |
| **G12** | Reverse từ pin user chọn, location OS denied. | Không cần xin quyền current-device GPS để reverse điểm đã có. |

### 15.2. G13–G24: bất đồng bộ và giới hạn request

| Mã | Tiền điều kiện và thao tác | Expected |
| --- | --- | --- |
| **G13** | Gõ nhanh nhiều ký tự, fake clock được điều khiển. | Debounce gọi ít request cần thiết, không per-character full geocode. |
| **G14** | Q1 trả response sau Q2. | Latest-request-wins, Q1 không ghi đè Q2. |
| **G15** | User xóa toàn bộ query khi đang Loading. | UI chuyển Idle, không giữ kết quả cũ như phù hợp text rỗng. |
| **G16** | Map pin được kéo liên tục rồi thả. | Reverse một lần cho điểm cuối/cửa sổ đã ổn định. |
| **G17** | Forward result cập nhật pin, observer reverse và text observer. | Không tạo vòng request forward ↔ reverse. |
| **G18** | HTTP 429 có Retry-After 12 giây giả. | Không retry sớm, hiển thị fallback và giới hạn attempts. |
| **G19** | HTTP 429 thiếu Retry-After. | Backoff có giới hạn theo policy; không retry tức thì vô hạn. |
| **G20** | Daily quota thực nghiệm đã exhausted. | QuotaExhausted; không cố tăng calls/rotate key. |
| **G21** | Một provider trả 503 liên tục. | Circuit breaker có thể mở; giảm tải, fallback. |
| **G22** | Provider hồi phục, breaker half-open. | Một số probe hạn chế, không storm hàng loạt. |
| **G23** | Client retry và gateway retry đều được cấu hình. | Có budget tổng; không nhân số attempts ngoài hợp đồng. |
| **G24** | User hủy hoặc logout khi đang chờ Retry-After. | Không retry query cũ khi thời hạn tới. |

### 15.3. G25–G36: Android, iOS, cache và mạng

| Mã | Tiền điều kiện và thao tác | Expected |
| --- | --- | --- |
| **G25** | Android Geocoder.isPresent() false. | ProviderUnavailable, manual/map fallback. |
| **G26** | Android 33+ Geocoder callback trả rỗng. | NoMatch, không tạo điểm giả. |
| **G27** | Android callback trả Address không có latitude/longitude. | Validate/skip candidate, không crash. |
| **G28** | Android trước API 33 dùng synchronous Geocoder. | Chạy ngoài main thread, có giới hạn concurrency và error handling. |
| **G29** | iOS CLGeocoder trả nhiều CLPlacemark. | UI có lựa chọn, không ép candidate đầu. |
| **G30** | iOS geocoding bị hủy bởi request mới. | Cancelled không trở thành lỗi người dùng hay tự retry. |
| **G31** | iOS CLPlacemark thiếu location/address components. | Optional-safe mapping và fallback label. |
| **G32** | Điện thoại offline; user nhập địa chỉ. | Vẫn lưu text/manual theo policy, không báo geocode thành công. |
| **G33** | Có cached candidate hợp lệ và terms cho phép. | Có thể dùng cache, ghi nhãn/provenance đúng. |
| **G34** | Terms không cho phép cache hoặc provider yêu cầu attribution. | Không lưu trái license; attribution được hiển thị đúng. |
| **G35** | Cache từ account A, account B mở cùng chuỗi địa chỉ riêng tư. | Không lộ cache/suggestions của A cho B. |
| **G36** | Cache TTL hết hoặc dữ liệu map đổi. | Không âm thầm ghi đè địa chỉ người dùng đã xác nhận. |

### 15.4. G37–G48: bảo mật, business flow và recovery

| Mã | Tiền điều kiện và thao tác | Expected |
| --- | --- | --- |
| **G37** | HTTP 400/422 invalid query. | InvalidInput; không retry cùng payload. |
| **G38** | Provider 401/403 do key/config sai. | Provider authorization/config error; không xin GPS để “sửa”. |
| **G39** | App thiếu network, geocoder timeout; map tiles vẫn hiển thị từ cache. | Phân biệt map render và geocoding; marker/manual dùng được. |
| **G40** | User nhận reverse label rồi thay marker thủ công. | User confirmation gắn đúng marker, không giữ label cũ như sự thật. |
| **G41** | User A bắt đầu geocode, đổi account B trước callback. | Không render/lưu địa chỉ A vào account B. |
| **G42** | Backend từ chối chỉnh địa chỉ của report R-101 vì thiếu quyền. | 403 xử lý đúng, không bypass object ACL. |
| **G43** | UI refresh/rotation gây render nhiều lần. | Không tự gọi geocoder lặp; state owner đúng. |
| **G44** | iOS scene A đóng trong khi CLGeocoder callback pending. | Cancel/ignore; không update scene B. |
| **G45** | Android process bị kết thúc khi đang geocode. | Khôi phục text draft, không tự commit candidate chưa confirm. |
| **G46** | Địa chỉ provider trả chứa ký tự markup không tin cậy. | UI escape/sanitize đúng, không injection. |
| **G47** | Request lỗi, telemetry/crash captured. | Không log raw address, exact coordinates hoặc API secret. |
| **G48** | Người dùng hủy candidate, chưa nhấn Xác nhận. | Không lưu địa chỉ/điểm vào business record; fallback hoạt động. |

### 15.5. Liên kết ca test với tầng thực thi

| Nhóm | Ưu tiên kiểm thử | Bằng chứng |
| --- | --- | --- |
| G01–G12 | Unit/contract + test địa chỉ đại diện | Canonical input, nhiều ứng viên, coordinate validation. |
| G13–G24 | Deterministic fake clock/HTTP stub, load test hạn chế | Call count, timer, retryAfter, generation, circuit state. |
| G25–G31 | Android/iOS SDK adapter + thiết bị thật | Device/OS, SDK callback, typed results, lỗi. |
| G32–G36 | Repository/cache/license review + offline tests | Cache key, TTL, attribution, account scope. |
| G37–G48 | Backend ACL, security, lifecycle, UI & integration | Đúng user intent, không lộ dữ liệu, không commit stale. |

Không kết luận **G34 PASS về pháp lý** từ code cache unit test: cần đối chiếu điều khoản nhà cung cấp cho gói/endpoint đang sử dụng. Không kết luận **G25 PASS** trên tất cả thiết bị Android chỉ vì fake `isPresent=false` hiển thị đúng UI; cần bằng chứng riêng nếu báo coverage thiết bị.

### 15.6. Ví dụ test report 429

~~~text
Test ID: G18
Environment: HTTP stub / unit integration
Provider behavior: HTTP 429, Retry-After=12
Input: query Q1 thuộc account A / report R-101
Expected:
  state=RATE_LIMITED
  no provider retry before 12-second restriction
  bounded retry after permitted time and while action still active
  manual/map fallback visible immediately
  no retry under account B after logout
Actual: ...
Evidence: fake clock timeline, request counter, UI state
Status: PASS / FAIL / NOT RUN
~~~

`Retry-After=12` là **fixture giả**; không phải hạn mức được xác nhận của provider thực. Khi một nhà cung cấp có cơ chế khác, dùng đúng contract của họ và ghi rõ khác biệt trong plan.

## 16. Bài thực hành: tìm địa chỉ và gợi ý điểm trên bản đồ

### 16.1. Bối cảnh và dữ liệu đề bài

Một ứng dụng giả định **FieldNotes** trên Android/iOS cho kỹ thuật viên sửa **biên bản R-101**:

- Người dùng có thể gõ địa chỉ hoặc chọn marker trên bản đồ.
- Forward geocoding được dùng để **đề xuất vị trí ứng với chuỗi địa chỉ**.
- Reverse geocoding được dùng để **gợi ý tên địa điểm cho marker được user chọn**.
- Kết quả cần **người dùng xác nhận** trước khi lưu vào R-101.
- Nếu geocoding không sẵn, **nhập text/chọn marker** vẫn có thể lưu nháp theo quy tắc sản phẩm.
- Không yêu cầu truy cập vị trí hiện tại của thiết bị chỉ để xử lý địa chỉ/marker do user nhập.
- Account A có quyền sửa R-101, account B không được dùng dữ liệu R-101.
- Mọi địa chỉ, tọa độ, response và quota trong thực hành là **fixture hoàn toàn giả**, không phải kết quả của API thực.

Provider giả **FakeGeo** có các đầu vào/đầu ra xác định để unit test độc lập với dữ liệu bản đồ ngoài đời:

| Truy vấn hoặc sự kiện | FakeGeo trả | Ý nghĩa |
| --- | --- | --- |
| Forward Q1 = “18 Đường Mẫu, Thành phố Ví Dụ” | C-01: (10.123456,106.123456), nhãn “Khu A giả”; C-02: (10.234567,106.234567), nhãn “Khu B giả”. | Hai ứng viên mơ hồ, user phải chọn. |
| Forward Q2 = “Địa chỉ Không Có Trong Bộ Giả” | NoMatch | Không tự tạo tọa độ. |
| Reverse P1 = (10.123456,106.123456) | “Tên khu vực được gợi ý A” | Nhãn tham khảo, không chứng minh số nhà. |
| Forward Q3 = “Địa chỉ Kiểm Thử Quá Tải” | 429 + Retry-After 12 giây | Test rate limit; không phải quota thật. |
| Forward Q4 = “Địa chỉ Kiểm Thử Mất Mạng” | Temporary network failure | Test offline/manual fallback. |
| Forward Q5 = chuỗi rỗng | InvalidInput trước provider | Không dùng quota. |
| Reverse P2 = (91.0,106.0) | InvalidInput trước provider | Latitude ngoài miền. |

**Không coi C-01/C-02 là những nơi có thật.** Nếu test Android/iOS geocoder thật, không assert họ sẽ trả những nhãn giả này; dùng API/fake adapter riêng để kiểm chứng xử lý response.

### 16.2. Nhiệm vụ A — Xây model và bộ kiểm tra

Tạo:

~~~text
GeoPoint(latitude, longitude)
AddressQuery(rawText, languageTag, countryBias?)
GeocodeCandidate(point, label, providerID?, precisionType?)
GeocodeResult:
  Candidates / NoMatch / InvalidInput / RateLimited
  / Offline / TemporaryFailure / ProviderUnavailable
  / Cancelled / QuotaExhausted
~~~

Kiểm tra:

1. Latitude/longitude hữu hạn và đúng miền.
2. `(0,0)` là tọa độ được biểu diễn hợp lệ, **không phải null**.
3. Truy vấn rỗng không gọi provider.
4. Chuỗi địa chỉ tiếng Việt giữ Unicode và thông tin số nhà.
5. Nhiều ứng viên không bị thu gọn tùy tiện thành candidate đầu.

**Đầu ra A:** type definitions, validation tests và một ví dụ xử lý input có dấu.

### 16.3. Nhiệm vụ B — Android và iOS adapters

Thiết kế:

**Android**

- Wrapper `Geocoder` API 33+ nhận `GeocodeListener`.
- Nhánh tương thích cho Android cũ nếu còn hỗ trợ, chạy sync call ngoài main thread.
- Map `Address` → domain candidate chỉ khi dữ liệu tọa độ hợp lệ.
- Xử lý `Geocoder.isPresent=false`, callback error, result empty.

**iOS**

- Wrapper `CLGeocoder.geocodeAddressString` và `reverseGeocodeLocation`.
- Map `CLPlacemark` thành candidate với `location` optional.
- Xử lý cancellation, lỗi mạng và kết quả rỗng riêng.
- Kiểm tra `CLGeocoder` không bị yêu cầu đồng thời tùy tiện khi user gõ.

**Đầu ra B:** hai adapter có cùng `GeocodeResult` và bảng mapping các lỗi OS/SDK.

### 16.4. Nhiệm vụ C — Gợi ý địa chỉ nhiều kết quả

Người dùng A nhập **Q1**. FakeGeo trả **C-01 và C-02**. UI phải:

1. Hiển thị hai lựa chọn có tên và bối cảnh.
2. Không lưu vị trí vào R-101 khi user chưa xác nhận.
3. Nếu user chọn C-02, hiển thị marker C-02.
4. Nếu user chỉnh marker, lưu inputMethod **MAP_SELECTION** thay vì “provider geocoded rooftop”.
5. Chỉ khi user nhấn Xác nhận, repository mới nhận command lưu location đúng A/R-101.

**Đầu ra C:** flow sự kiện và hai assertions `saveCalls=0` trước Confirm, `saveCalls=1` sau Confirm hợp lệ.

### 16.5. Nhiệm vụ D — Rate limit 429

Cho **Q3**:

~~~text
t0: A gửi query Q3.
t1: FakeGeo trả HTTP 429 + Retry-After: 12.
t2: A chọn "Nhập địa chỉ thủ công" sau 3 giây.
t3: Hết 12 giây.

Expected:
  không retry trước thời hạn;
  không retry tại t3 nếu query/action Q3 không còn active;
  địa chỉ user gõ tay được giữ, không có marker giả.
~~~

**Dữ liệu 3 giây/12 giây thuộc một ca giả**, không là thời gian chờ phải dùng với API nào ngoài đời. Dùng **fake clock**, không sleep thực để test.

**Đầu ra D:** state transitions, count attempts và các điều kiện dừng retry.

### 16.6. Nhiệm vụ E — Không mạng và cache

**E1 — Offline:** Q4 lỗi mạng. Người dùng vẫn sửa/lưu text địa chỉ; UI nói rõ **địa chỉ chưa được geocode**. Không dùng `(0,0)`.

**E2 — Cache hit:** cùng Q1 + locale + provider + scope, có entry hợp lệ theo terms. Repository có thể trả cached candidates mà không phát request mới.

**E3 — Scope/locale đổi:** account B hoặc locale/region bias khác phải không nhận cache riêng tư của A hoặc địa chỉ theo locale cũ.

**E4 — License cấm cache:** repository không ghi provider response vào cache cho chính sách đó, dù hiệu năng có thể kém hơn.

**Đầu ra E:** bảng `cache key/TTL/policy/owner`, tests cho hit/miss và trạng thái offline.

### 16.7. Nhiệm vụ F — Reverse geocoding và marker

Người dùng kéo marker tới **P1**. Khi thả pin, reverse từ FakeGeo trả **“Tên khu vực được gợi ý A”**.

Yêu cầu:

- Không gọi reverse trên **mọi frame khi kéo**.
- Hiển thị nhãn gợi ý, không gọi đó là địa chỉ giao tận cửa chắc chắn.
- Người dùng có thể chỉnh nhãn trước khi lưu.
- Nếu provider NoMatch, **marker P1 vẫn tồn tại** để user xác nhận/ghi mô tả.
- Khi pin được di chuyển tới P2 (tọa độ sai) thì **validate và reject** trước API.

**Đầu ra F:** reducer marker state và test no result/cancel/invalid point.

### 16.8. Nhiệm vụ G — Race condition

**G1 — Query Q1 cũ đến sau Q2:** Dùng fake barrier trả Q2 trước, Q1 sau; Q1 không được ghi đè Q2.

**G2 — Account switch:** A hỏi địa chỉ trong R-101, chuyển sang B, response A về. Không được hiển thị/sao chép dữ liệu A vào B.

**G3 — Forward → Reverse loop:** Khi provider trả candidate và app di chuyển marker bằng code, không tự kích hoạt reverse rồi forward lặp lại.

**Đầu ra G:** event trace có `requestId/generation`, assertion số request và không có business commit sai.

### 16.9. Nhiệm vụ H — Báo cáo giới hạn và bảo mật

Thiết kế:

- Token bucket/concurrency limit theo contract giả.
- Retry bounded + Retry-After; phân biệt quota exhausted.
- Circuit breaker cho lỗi 503 liên tiếp.
- Cache theo license và owner.
- API key không lộ trong APK/IPA như server secret.
- Telemetry không có raw address/lat-long/token.
- Backend từ chối B sửa R-101 ngay cả khi B biết tọa độ.
- Khi cần provider B fallback, phải có disclosure/license phù hợp.

**Đầu ra H:** sơ đồ hệ thống, đường dữ liệu/riêng tư và test G18/G20/G35/G42/G47.

### 16.10. Worksheet người học tự điền

~~~text
Lesson: Geocoding, reverse geocoding và xử lý giới hạn dịch vụ
Feature: R-101 address/marker entry

Q1 has candidates: ...
When are they committed: ...
Q2 result state: ...
P1 reverse result status: ...
P2 validation result: ...
Q3 429: earliest allowed retry / canceled action: ...
Q4 offline fallback: ...
Q5 empty text: ...

Provider attribution/cache terms: ...
Cache key scopes: ...
Android SDK mapping: ...
iOS SDK mapping: ...
Privacy-sensitive data sent to provider: ...
Owner check before repository save: ...
Evidence for tests: ...
Known limitations / NOT RUN: ...
~~~

### 16.11. Tự kiểm tra đáp án cốt lõi

- **Q1:** hai ứng viên C-01/C-02; không auto-commit. User phải chọn/xác nhận.
- **Q2:** `NoMatch`; không tạo tọa độ giả.
- **P1:** Reverse trả nhãn gợi ý; marker là lựa chọn riêng và có thể được xác nhận kể cả khi nhãn không tốt.
- **Q3:** `RateLimited`; không retry trước thời hạn 12 giây; nếu action đã bị hủy sau 3 giây, không retry khi hết chờ.
- **Q4:** `Offline/TemporaryFailure` tùy mapper có bằng chứng; vẫn cho lưu text địa chỉ.
- **Q5:** `InvalidInput` trước provider.
- **P2:** latitude=91 ngoài miền; reject.
- **Cache:** chỉ dùng theo terms, cùng context/locale/provider/privacy scope; không đưa địa chỉ A sang B.
- **Android/iOS:** Geocoder/CLGeocoder khác API/provider semantics nhưng phải cùng nguyên tắc không bịa kết quả, không commit stale.
- **Backend:** quyền sửa R-101 không suy từ thành công của geocoding.

Đây là **đáp án cho FakeGeo được mô tả ở đầu bài thực hành**, không phải đáp án geocoding trên bản đồ thật. Chỉ những ca đã chạy và có `Actual/evidence` mới đánh dấu PASS; nếu chưa chạy thiết bị thật hoặc chưa kiểm tra license, ghi **NOT RUN/REVIEW REQUIRED** theo quy trình.

## 17. Checklist trước phát hành và quy trình xử lý sự cố

### 17.1. Nghiệp vụ và trải nghiệm người dùng

- [ ] Đã phân biệt **device location**, **forward geocode**, **reverse geocode**, **autocomplete/place search**, **routing** và **address validation**.
- [ ] Chỉ geocode khi chức năng cần; không gọi API mạng mỗi lần render hoặc mỗi frame kéo marker.
- [ ] Người dùng có thể **nhập địa chỉ thủ công/chọn marker** khi dịch vụ không hoạt động, nếu yêu cầu nghiệp vụ cho phép.
- [ ] Khi trả nhiều ứng viên, UI cho chọn hoặc yêu cầu xác nhận; không tự coi ứng viên đầu là địa chỉ chắc chắn.
- [ ] Reverse result có nhãn **gợi ý**, không cam kết số nhà/cổng/tầng chính xác.
- [ ] Có thông điệp riêng cho `NoMatch`, `Offline`, `RateLimited`, `QuotaExhausted`, `InvalidInput` và `ProviderUnavailable`.
- [ ] Không tạo `(0,0)` làm giá trị giả khi không có kết quả.
- [ ] Có thể lưu text hoặc marker đã xác nhận khi geocoding mất mạng theo policy.
- [ ] Đổi provider/locale không âm thầm sửa nội dung người dùng đã xác nhận.
- [ ] Nội dung địa chỉ tiếng Việt có dấu và đơn vị hành chính được giữ đủ để user kiểm tra.

### 17.2. Input, tọa độ và dữ liệu kết quả

- [ ] Latitude/longitude **hữu hạn** và trong miền [-90,90]/[-180,180].
- [ ] Mapping giữa `LatLng(lat,lon)` và GeoJSON `[lon,lat]` đã được kiểm thử.
- [ ] Chuỗi địa chỉ được trim/chuẩn hóa một cách có kiểm soát, không phá Unicode.
- [ ] Input rỗng/quá dài/không hợp lệ được xử lý trước request theo hợp đồng endpoint.
- [ ] `Address` Android và `CLPlacemark` iOS có trường optional được kiểm tra, không ép unwrap.
- [ ] Không giả mọi result đều có rooftop precision hoặc có match quality chuẩn hóa giữa providers.
- [ ] Locale/country/region bias được xử lý đúng và không tự coi bias là filter cứng.
- [ ] User sửa marker sau geocode thì lưu đúng `locationMethod`, không giả tọa độ được đo GPS.
- [ ] Có provenance, thời điểm lấy result, nhà cung cấp/attribution khi được phép và cần thiết.
- [ ] Kết quả do user xác nhận tách khỏi candidate/timestamp đang tải.

### 17.3. Android/iOS SDK

- [ ] Android `Geocoder.isPresent` được dùng như capability hint, không như bảo đảm thành công.
- [ ] Android API 33+ bất đồng bộ qua `GeocodeListener` hoặc API phù hợp version thực.
- [ ] Android trước API 33 nếu hỗ trợ có nhánh gọi đồng bộ ngoài main thread với giới hạn concurrency.
- [ ] Không dùng quyền `ACCESS_FINE_LOCATION` làm điều kiện giả để **forward geocode địa chỉ user gõ**.
- [ ] Android Address có kiểm tra `hasLatitude/hasLongitude` trước khi map.
- [ ] iOS `CLGeocoder` có error/no-result/cancel handling và owner sống đúng lifecycle.
- [ ] iOS `CLGeocoder` không bị sử dụng đồng thời tùy tiện khi user gõ nhanh.
- [ ] Geocode một địa chỉ user nhập không tự động xin `When In Use` location permission.
- [ ] Reverse một marker có sẵn không bị nhầm với việc lấy vị trí thiết bị hiện tại.
- [ ] UI state được cập nhật ở thread/actor phù hợp, không giữ callback vào view/scene đã hủy.
- [ ] Các SDK version/deployment targets đang hỗ trợ được thử, không giả mọi OS có cùng backend.

### 17.4. Rate limit, retry và vận hành

- [ ] Có **debounce** hoặc control phù hợp và không gọi API trong recomposition/onAppear không liên quan.
- [ ] Có **latest-request-wins** và chặn kết quả cũ khi query/marker/account đổi.
- [ ] Có giới hạn **in-flight concurrency** và queue không tăng vô hạn.
- [ ] Có limiter theo provider và **ngân sách usage/billing** trên tầng thích hợp.
- [ ] Phân biệt rate/burst throttle, daily quota và budget exhausted dựa trên contract.
- [ ] Tôn trọng `Retry-After`, kể cả dạng HTTP-date nếu provider dùng.
- [ ] Exponential backoff có jitter, deadline, max attempts và điều kiện **hủy retry khi không còn user intent**.
- [ ] Không retry `NoMatch`, 400, 401/403 hoặc key invalid như lỗi tạm.
- [ ] Retry ở app và gateway không tạo **multiplicative retry storm**.
- [ ] Circuit breaker nếu dùng loại trừ input invalid khỏi metrics lỗi provider.
- [ ] Có dashboard cho request rate, 429, 5xx, cache hit và cost/budget.
- [ ] Đổi provider, API key và budget phải theo quyền/phê duyệt, không tự lách limits.

### 17.5. Cache, license và quyền riêng tư

- [ ] Đã xác minh **điều khoản cache, retention, attribution, allowed map display** với provider/endpoint/gói thực tế.
- [ ] Cache key xét provider, endpoint, input, locale, region bias, policyVersion và privacy/account scope.
- [ ] Không cache `TemporaryFailure` thành `NoMatch` hoặc negative cache vô hạn.
- [ ] Reverse cache làm tròn điểm (nếu có) được kiểm tra sai lệch phù hợp feature.
- [ ] Cached address cũ không tự thay thế địa chỉ người dùng đã xác nhận.
- [ ] Dữ liệu địa chỉ và tọa độ nhạy cảm không bị log vào URL, analytics hoặc crash reports.
- [ ] Provider API secrets được quản lý đúng theo platform/gateway, không nhúng server secret vào client.
- [ ] Gửi địa chỉ/tọa độ cho bên thứ ba có purpose và disclosure/consent khi cần.
- [ ] Account A/B không dùng chung cache cá nhân và callback không ghi đè dữ liệu khác owner.
- [ ] Backend kiểm tra **resource-level authorization** khi lưu địa chỉ vào báo cáo/đơn hàng.
- [ ] Dữ liệu local/outbox có retention/deletion policy và phân biệt local saved với server ACK.
- [ ] Response text từ provider được escape/sanitize đúng cách trước khi render.

### 17.6. Test và báo cáo

- [ ] Unit test invalid input, Unicode, ambiguous candidates, NoMatch, reverse label.
- [ ] Có test callback cũ đến sau request mới bằng fake clock/barrier.
- [ ] Có test 429 với Retry-After, quota exhausted, 5xx/circuit và user hủy.
- [ ] Có test user kéo marker liên tục nhưng không spam reverse geocoding.
- [ ] Có test cache key khác locale/region/account và trường hợp license không cho cache.
- [ ] Có test Android Geocoder unavailable, API 33 callback và legacy nếu hỗ trợ.
- [ ] Có test iOS CLGeocoder cancel/empty/optional placemark trên môi trường phù hợp.
- [ ] Có test offline nhưng vẫn lưu nháp hoặc địa chỉ user nhập đúng scope.
- [ ] Có test backend 403 và không lưu khi chưa có user confirmation.
- [ ] Có test địa chỉ tiếng Việt có dấu/không dấu, trùng tên, thiếu số nhà, hành chính thay đổi (với dữ liệu test đại diện).
- [ ] Mỗi ca PASS có **Actual, environment, app build, source/provider version và evidence**.
- [ ] Những ca chưa chạy hoặc chưa review provider license ghi **NOT RUN/REVIEW REQUIRED**, không tuyên bố đã đạt.

### 17.7. Runbook khi 429 tăng đột biến

~~~text
Incident: geocoder RATE_LIMITED spike
1. Check provider/account/endpoint and exact event window.
2. Compare request count, in-flight, attempts per user action.
3. Confirm 429 classification vs budget/quota exhaustion.
4. Inspect recent changes: autocomplete, debounce, observer loop,
   cache expiration, client+gateway retries.
5. Apply bounded mitigation: disable nonessential prefetch,
   reduce concurrency/traffic per authorized change control.
6. Keep manual address/map pin workflow usable.
7. Do not rotate keys/bypass quota or silently increase spend.
8. Add regression test and monitor service recovery.
~~~

Nhật ký incident không cần chứa danh sách địa chỉ thật đã tìm. Nếu cần một ví dụ tái hiện, tạo **synthetic query** và API stub có response rõ.

### 17.8. Runbook khi provider thay đổi kết quả

~~~text
Incident: user-confirmed location label differs from new geocoder data
1. Preserve original user-confirmed value and provenance.
2. Identify provider/locale/region/data-change scenario.
3. Determine whether change is cosmetic or impacts business workflow.
4. Do not silently overwrite a legal/shipping field.
5. Propose update to user/operator for review if required.
6. Audit decision and policy version.
7. Recheck caching license and stale handling.
~~~

### 17.9. Câu hỏi quyết định trước release

1. Nếu geocoder **không có kết quả**, người dùng có tiếp tục công việc mà không mất dữ liệu không?
2. Nếu nhiều địa chỉ cùng tên, ứng dụng có **hỏi người dùng chọn** không?
3. Có tách **độ chính xác nguồn bản đồ** khỏi `Double` có nhiều chữ số không?
4. Khi gặp 429, ứng dụng **giảm tải** hay nhân request qua retry?
5. Khi provider hết quota tháng, có **dừng gọi** thay vì chạy vòng lặp tốn phí không?
6. Có biết **những loại dữ liệu được phép cache** và thời hạn thực trong hợp đồng không?
7. Khi Android/iOS trả dữ liệu khác, app có chính sách chấp nhận/đánh giá dựa trên use case không?
8. Khi B login, liệu địa chỉ riêng của A có xuất hiện từ cache/callback không?
9. Có truyền địa chỉ/tọa độ sang nhà cung cấp ngoài mà user không biết không?
10. Test report phân biệt **unit/mock/device/contract/license review** chưa?

Nếu một câu trả lời quan trọng còn thiếu, đội nên ghi **known limitation** và thiết kế fallback cụ thể thay vì phát hành một tuyên bố “geocoding chính xác và luôn hoạt động”.

## 18. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 18.1. Android SDK và nền tảng

- [Android Developers — Geocoder](https://developer.android.com/reference/android/location/Geocoder): các phương thức forward/reverse, khả năng của implementation, async listener và những overload theo API level.
- [Android Developers — Address](https://developer.android.com/reference/android/location/Address): các thành phần địa chỉ, tọa độ tùy chọn và thông tin địa lý.
- [Android Developers — Location permissions](https://developer.android.com/training/location/permissions): phân biệt lấy vị trí thiết bị với geocoding địa chỉ gõ tay.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): repository/data layer và state cho UI.
- [Android Developers — Background work](https://developer.android.com/develop/background-work): giới hạn tác vụ nền và cách tránh hứa geocoding theo lịch tuyệt đối.
- [Android Developers — Testing](https://developer.android.com/training/testing): unit, instrumentation và test thiết bị thật.

### 18.2. Apple SDK

- [Apple Developer — CLGeocoder](https://developer.apple.com/documentation/corelocation/clgeocoder): forward/reverse geocoding, request handling, cancellation.
- [Apple Developer — CLPlacemark](https://developer.apple.com/documentation/corelocation/clplacemark): địa chỉ, địa danh, tọa độ và metadata tùy chọn.
- [Apple Developer — CLError](https://developer.apple.com/documentation/corelocation/clerror): nhóm lỗi Core Location, phân biệt cancel/network/no-result.
- [Apple Developer — CLLocation](https://developer.apple.com/documentation/corelocation/cllocation): vị trí, độ chính xác, thời điểm.
- [Apple Developer — MKLocalSearch](https://developer.apple.com/documentation/mapkit/mklocalsearch): tìm địa điểm trong MapKit, không phải hợp đồng địa chỉ y hệt CLGeocoder.
- [Apple Developer — MKLocalSearchCompleter](https://developer.apple.com/documentation/mapkit/mklocalsearchcompleter): tìm gợi ý khi người dùng nhập, dùng theo API/availability tương ứng.
- [Apple Developer — App privacy details](https://developer.apple.com/app-store/app-privacy-details/): disclosure về xử lý dữ liệu khi phát hành.

### 18.3. HTTP, vận hành và bảo mật

- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status và `Retry-After`.
- [AWS Architecture Blog — Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/): các phương pháp giảm đồng bộ retry.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): bảo vệ API gateway, rate limiting và object-level authorization.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): quyền truy cập tài nguyên độc lập geocoder.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giới hạn dữ liệu nhạy cảm trong logs.
- [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/): thực hành kiểm thử ứng dụng Android/iOS.

### 18.4. Nhà cung cấp geocoding và điều khoản sử dụng

Nếu sản phẩm dùng API thương mại hoặc nguồn mở, phải đọc **chính sách của endpoint và gói đang sử dụng tại thời điểm triển khai**, không suy từ tutorial cũ:

- [Google Maps Platform — Geocoding](https://developers.google.com/maps/documentation/geocoding): tham khảo API, lỗi, phản hồi và điều khoản áp dụng khi sử dụng dịch vụ Google.
- [Mapbox — Search/Geocoding](https://docs.mapbox.com/api/search/geocoding/): tham khảo các loại tìm kiếm và cách triển khai theo hợp đồng Mapbox.
- [OpenStreetMap Foundation — Nominatim Usage Policy](https://operations.osmfoundation.org/policies/nominatim/): tham khảo chính sách sử dụng dịch vụ Nominatim công cộng; **không mặc định dùng endpoint công cộng để batch geocode hay vượt giới hạn**.

**Các liên kết là điểm bắt đầu để đối chiếu tài liệu nhà cung cấp**, không phải xác nhận bài đã chạy/kiểm tra từng API, quota, giá hoặc giấy phép hiện hành. Giới hạn có thể thay đổi theo **provider, endpoint, gói, tài khoản, vùng và ngày**, đặc biệt với dịch vụ tính phí. Với sản phẩm thật, ghi **phiên bản SDK, nguồn hợp đồng, mức usage được duyệt và ngày kiểm tra** trong tài liệu vận hành.

### 18.5. Mười câu hỏi củng cố

1. **Forward geocoding khác reverse geocoding thế nào?**  
   Forward chuyển text thành các ứng viên vị trí; reverse đề xuất nhãn địa chỉ/địa danh cho tọa độ.

2. **Có thể dùng geocoding để xác minh chắc một địa chỉ giao hàng không?**  
   Không; cần kiểm tra match precision và quy trình xác nhận/địa chỉ chuyên biệt.

3. **Tại sao Android Geocoder và CLGeocoder có thể trả khác nhau?**  
   Chúng có thể dựa vào implementation/dữ liệu/locale và cách xử lý khác nhau.

4. **Khi user chỉ gõ một địa chỉ, app có cần xin GPS permission không?**  
   Không chỉ vì forward geocoding văn bản; lấy vị trí thiết bị là thao tác riêng.

5. **Khi reverse trả tên đường gần đó, có được ghi đó là số nhà chắc chắn không?**  
   Không; chỉ là nhãn gợi ý, người dùng cần xác nhận.

6. **429 và quota exhausted có giống nhau không?**  
   Không nhất thiết; throttle ngắn hạn và ngân sách/hạn mức dài hạn cần xử lý theo provider contract.

7. **Retry-After phải dùng thế nào?**  
   Là ràng buộc thời điểm thử lại khi provider đưa ra; không retry trước thời hạn; vẫn phải kiểm tra user intent/deadline.

8. **Cache kết quả geocoding có luôn hợp lệ không?**  
   Không; phụ thuộc điều khoản lưu trữ, attribution, provider và privacy scope.

9. **Tại sao callback Q1 đến sau Q2 lại nguy hiểm?**  
   Có thể hiển thị/lưu vị trí sai query, tài khoản hoặc resource.

10. **Có nên lấy 0,0 khi API lỗi để bản đồ vẫn render không?**  
    Không; phải có trạng thái NoMatch/Unavailable và fallback. `(0,0)` là một vị trí có thể hợp lệ chứ không phải null.

### 18.6. Kết luận

**Geocoding là dịch vụ tìm ứng viên địa lý, không phải phép chuyển đổi địa chỉ–tọa độ chính xác tuyệt đối.** Forward geocoding có thể trả nhiều điểm; reverse geocoding có thể trả tên đường hoặc khu vực gần đó. Độ đúng của dữ liệu phụ thuộc chất lượng bản đồ, locale, loại kết quả, ngữ cảnh địa phương và việc **người dùng xác nhận**. Android `Geocoder` và iOS `CLGeocoder` đều cần adapter bất đồng bộ/lifecycle rõ, xử lý kết quả tùy chọn, lỗi dịch vụ và cancellation.

Để vận hành đáng tin cậy, ứng dụng phải thiết kế **debounce, latest-request-wins, limiter, quota/budget gate, bounded retry với Retry-After và jitter, circuit breaker, cache tuân thủ giấy phép, privacy/account isolation và fallback nhập tay/chọn marker**. Một địa chỉ đã xác nhận không được bị ghi đè chỉ vì provider cập nhật, một 429 không được dẫn đến retry storm, và dữ liệu của account A không được chuyển sang B khi callback về muộn.

Khi dịch vụ không khả dụng, hành vi đúng là **nói rõ giới hạn, giữ công việc của người dùng và cho lựa chọn tiếp tục hợp lệ** — không bịa tọa độ, không ép quyền GPS không liên quan, không phát sinh phí vô kiểm soát và không chia sẻ địa chỉ/tọa độ ngoài mục đích. Đó là nền tảng để tích hợp geocoding/reverse geocoding một cách ổn định, giải thích được và tôn trọng riêng tư trong ứng dụng Android/iOS.
