# Kiểm thử bằng tuyến mô phỏng và thiết bị di chuyển thực

Một ứng dụng bản đồ hiển thị dấu chấm vị trí đúng trên máy giả lập chưa chắc theo dõi hành trình đúng khi người dùng thật **đi bộ, đi xe, vào hầm, khóa màn hình, tắt GPS chính xác, chuyển 4G sang Wi-Fi hoặc mất mạng**. Ngược lại, chỉ mang điện thoại ra đường chạy thử không giúp tái hiện chính xác lỗi “điểm đến muộn khiến quãng đường tăng đột biến” nếu không có dữ liệu đầu vào, đồng hồ và kết quả kỳ vọng được ghi lại.

Bài học này kết hợp **tuyến mô phỏng có thể phát lại** (deterministic fixture, Android Emulator GPX/KML và Xcode GPX) với **kiểm thử trên thiết bị đang di chuyển thật**. Mục tiêu là chứng minh tính đúng đắn của logic tọa độ, tốc độ, độ chính xác, vị trí cũ, hiển thị bản đồ, quyền truy cập, vòng đời và lưu ngoại tuyến trong những điều kiện mà phần mềm không kiểm soát hoàn toàn.

Bài thuộc chương **Vị trí và bản đồ**, dịch vụ **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; xử lý quyền, vòng đời, lưu trữ ngoại tuyến, tác vụ nền, đồng thời cân nhắc các lớp chia sẻ mã khi phát triển đa nền tảng. Ví dụ dùng **Kotlin/Android Fused Location Provider**, **Swift/Core Location/XCTest** và ứng dụng giả định **FieldNotes** lưu một phiếu khảo sát ngoại tuyến. Tọa độ và mã `F-204` trong bài là **dữ liệu học tập tổng hợp**, không phải hành trình, địa chỉ hoặc lịch sử vị trí của bất kỳ người dùng thật nào.

> **Nguyên tắc:** Tuyến mô phỏng chứng minh *logic hoạt động đúng với những gì mình đưa vào*; thiết bị đang di chuyển chứng minh *app chịu được chất lượng tín hiệu và hành vi hệ điều hành trong thực tế*. Không thay hai loại bằng nhau và không lấy một “GPS fix” đơn lẻ làm bằng chứng tính năng theo dõi tuyến đã đạt.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Lập kế hoạch **unit/replay → emulator/simulator → field test trên thiết bị thật**, gắn mỗi tầng với lỗi có thể phát hiện.
2. Thiết kế **route fixture** có tọa độ WGS 84, timestamp, expected speed/distance, accuracy, heading, trạng thái permission và mốc mất dữ liệu.
3. Phân biệt **tuyến gốc**, **tuyến được cung cấp cho OS**, **điểm nhận tại client**, **đường polyline trên bản đồ** và **tuyến được làm mượt/snap vào đường**.
4. Đo khoảng cách bằng công thức Haversine, tính tốc độ có thời gian thực, kiểm đơn vị và xử lý lon qua kinh tuyến ±180°.
5. Xây dựng một **location source abstraction** để test bộ lọc vị trí bằng dữ liệu phát lại và đồng hồ giả, không phụ thuộc sensor/permission trong unit tests.
6. Cài đặt và điều khiển route playback bằng Android Emulator Extended Controls, GPX/KML và nắm được cú pháp `geo fix longitude latitude`.
7. Phân biệt Android `FusedLocationProviderClient`, `LocationRequest`, mock-mode test, thời gian monotonic và quyền precise/approximate.
8. Dùng Xcode/Simulator GPX và `XCUILocation` để kiểm vị trí iOS, không nhầm vị trí của test bundle với tiến trình app.
9. Kiểm Core Location `CLLocationManager`, reduced accuracy, lifecycle và các giới hạn cập nhật nền theo chính sách OS.
10. Thực hiện khảo sát thiết bị thật có kế hoạch an toàn, log thống kê chất lượng GPS, pin, mạng, độ trễ, GPS drift, out-of-order/gaps.
11. Kiểm các tình huống địa hình tín hiệu kém, geofence, map markers, offline map, permission revoke, logout/account isolation.
12. Tạo báo cáo so sánh **expected vs observed** với ngưỡng đo được định nghĩa theo sản phẩm; tách lỗi thuật toán, sensor, map service và hạ tầng.
13. Thiết kế ma trận kiểm thử, bài tập tự đối chiếu và checklist phát hành cho một tính năng vị trí.

## 2. Ba tầng kiểm thử có mục đích khác nhau

| Tầng | Cách đưa dữ liệu vị trí | Điều kiểm được | Không chứng minh được |
| --- | --- | --- | --- |
| **T1 — Unit/deterministic replay** | Feed `GeoFix` giả qua interface và fake clock | Distance, speed, filters, geofence state, timeout, UI reducer, out-of-order | GNSS thật, permission OS, scheduler, pin |
| **T2 — OS integration** | Android Emulator Routes/GPX/KML/mock; Xcode GPX/Simulator/UI test | Vòng đời API, permission callbacks, map, integration và luồng dữ liệu qua OS | Multipath thật, RF noise, độ trễ hạ tầng di động, thermal trên đường |
| **T3 — Thiết bị di chuyển thực** | GPS/GNSS + cellular/Wi-Fi, người/xe di chuyển có kiểm soát | Accuracy thực, sky view, đô thị/hầm, pin/nhiệt, background, tốc độ và mạng | Dễ tái lập từng timestamp/lỗi hiếm với độ chính xác tuyệt đối |

**Tầng nào cũng cần chạy**, nhưng tần suất chạy khác nhau: deterministic unit tests trong mọi CI; emulator/simulator trong regression; thiết bị thật trong pilot/release hoặc khi thay location algorithm/SDK/target OS.

~~~mermaid
flowchart TD
    REQUIRE["Feature contract: chọn vị trí / theo dõi tuyến / geofence"] --> FIXTURE["Dữ liệu tổng hợp + expected output"]
    FIXTURE --> UNIT["T1: pure replay + fake clock"]
    UNIT --> OS["T2: Android Emulator / Xcode GPX + OS permission"]
    OS --> FIELD["T3: thiết bị di chuyển có an toàn"]
    FIELD --> COMPARE["So expected với observed + quality metrics"]
    COMPARE --> DECIDE{"Đạt acceptance criteria?"}
    DECIDE -->|"Không"| DIAG["Phân loại: logic / OS / tín hiệu / map / network"]
    DIAG --> FIXTURE
    DECIDE -->|"Có"| RELEASE["Đóng băng fixture + kết quả + test evidence"]
~~~

### 2.1. Một phép thử “thành công” phải chỉ ra assertion

“Dấu chấm chạy trên bản đồ” là mô tả trực quan, không phải assertion đầy đủ. Các kết quả có thể kiểm:

- Không đặt marker tại `(0,0)` khi không có fix hợp lệ.
- Với fixture di chuyển 60 m, summary quãng đường **gần** 60 m trong ngưỡng định nghĩa, không thành 6 km.
- App không tính vận tốc vô hạn nếu hai điểm cùng timestamp.
- Không ghi nhận “đã đến điểm” khi horizontal accuracy là 400 m và vùng đích chỉ có bán kính 25 m.
- Không ghi lại vị trí giả vào backend thực hoặc trộn route của tài khoản A và B.
- Dấu chỉ hướng và các đường trên bản đồ không quay ngược do nhầm bearing/display orientation.
- App không tiếp tục đọc GPS khi user đã kết thúc tính năng và theo dõi nền không được phê duyệt.

## 3. Định nghĩa contract trước khi đi tuyến

Một tính năng “Theo dõi hành trình” cần có ít nhất:

| Trường contract | Câu hỏi |
| --- | --- |
| `useCase` | Chỉ gắn vị trí một lần hay đo đường đi liên tục? |
| `routeId/fixtureVersion` | Dữ liệu mô phỏng nào là nguồn sự thật? |
| `coordinateReference` | WGS 84 latitude/longitude theo degrees? |
| `sourceFrequency` | Bao nhiêu fix/s là mục tiêu, batching cho phép thế nào? |
| `distancePolicy` | Dùng Haversine, route snap, hay distance do OS cung cấp? |
| `speedPolicy` | Tốc độ do sensor có hay suy từ hai điểm? |
| `minQuality` | Horizontal accuracy, age, gap, monotonic order, outlier filters? |
| `privacyScope` | Foreground/coarse/precise, có lưu raw path không? |
| `backgroundPolicy` | Dừng, pause hay thực sự chạy nền với justification? |
| `networkPolicy` | Offline có lưu record/route trên máy không? |
| `mapPolicy` | Có dùng tiles offline, camera follow, polyline transform không? |
| `error/fallback` | Manual pin/nhập địa điểm khi không có fix hoặc permission? |
| `acceptance` | So sánh expected và observed theo metric/ngưỡng nào? |

**Hai use case không thể chia một ngưỡng chung.** Gắn địa điểm khảo sát với bán kính chấp nhận 200 m khác hoàn toàn kiểm tra xe đi qua một geofence 15 m hay vẽ track thể thao. Giá trị accuracy threshold phải do product/algorithm định nghĩa và xác minh từ thử nghiệm, không chọn theo cảm giác.

### 3.1. Product không cần track thì đừng tự thu track

Nếu người dùng chỉ muốn “Gắn vị trí phiếu F-204”, có thể dùng một lần `getCurrentLocation`/`requestLocation` hoặc cho chọn ghim thủ công. Không cần bật GPS mỗi giây suốt ca làm việc chỉ để chứng minh một chức năng một lần. Bài vẫn trình bày route tracking vì đây là **tình huống kiểm thử**, không phải yêu cầu mọi app lưu toàn bộ đường đi của người dùng.

## 4. Hệ tọa độ, thứ tự lat/lon và các đơn vị

Hầu hết API vị trí di động dùng **WGS 84** (latitude, longitude theo độ thập phân), nhưng **thứ tự trường không đồng nhất** giữa APIs/format:

| Bề mặt | Cách biểu diễn | Lưu ý |
| --- | --- | --- |
| Android `Location` | `latitude`, `longitude` | Fields riêng theo độ |
| Apple `CLLocationCoordinate2D` | `latitude`, `longitude` | Fields riêng theo độ |
| GPX waypoint `<wpt>` | `lat="..." lon="..."` | Attributes có tên, thứ tự XML không quyết định |
| GPX trackpoint `<trkpt>` | `lat="..." lon="..."` | Kèm `<time>` nếu route fixture có temporal anchors |
| GeoJSON `coordinates` | **[longitude, latitude]** | Rất dễ đảo thứ tự khi import |
| Android emulator console `geo fix` | **longitude latitude** | Đảo ngược thứ tự từ cách nói “lat/lon” |
| API geocoding/map provider | Theo hợp đồng API | Không suy từ tên biến `x/y` |
| Altitude | Mét, có reference vertical datum khác nhau | Không coi mọi altitude cùng mốc |
| Speed | `m/s` trong Android `Location.speed` và iOS `CLLocation.speed` | Chuyển km/h bằng ×3,6 |
| Bearing/course | Độ, thường 0° Bắc và tăng theo chiều kim đồng hồ | Không phải hướng máy tự cầm, đặc biệt khi đứng yên |
| Horizontal accuracy | Mét, độ không chắc chắn được framework ước lượng | Không phải lời hứa “sai số tối đa” |

### 4.1. Kiểm phạm vi và cặp tọa độ

- Latitude: từ `−90°` tới `90°`.
- Longitude: từ `−180°` tới `180°` (tùy chuẩn hóa có thể dùng 180 tương đương −180).
- Không coi `(0,0)` tự động là vị trí invalid về mặt địa lý: đó là tọa độ hợp lệ, dù không nên dùng làm giá trị “chưa biết”.
- Không lưu “missing coordinate” thành numeric zero. Dùng `null`/optional/explicit state.
- Một độ kinh độ không bằng một độ vĩ độ theo mét, và độ dài kinh độ thay đổi theo cos(latitude).
- Hướng la bàn/heading của thân máy **khác** course của một đối tượng đang di chuyển.

### 4.2. Đo trên hình cầu chỉ là xấp xỉ

Với tuyến vài chục mét, công thức Haversine dùng bán kính trung bình Earth `R≈6.371.000m` phù hợp để tạo expected rough distance cho bài tập. Với độ chính xác trắc địa cấp cm hoặc độ cao/chênh cao lớn, cần mô hình ellipsoid/geodesic/vertical datum phù hợp và **thiết bị đo đã được hiệu chuẩn**; không gán độ chính xác centimet cho GPS điện thoại.

## 5. Tuyến giả lập chuẩn của bài: ROUTE-F204-V1

Tuyến hoàn toàn **tổng hợp**, dùng tọa độ WGS 84 vô danh và bốn điểm kiểm thử cách nhau 15 giây. Mục đích là kiểm đường đi hình chữ L, tốc độ đi bộ và chuyển hướng; **không tương ứng một con đường hoặc địa điểm đã được xác nhận**.

| Keyframe | Tương đối `t` | Latitude | Longitude | Expected behavior |
| --- | ---: | ---: | ---: | --- |
| `P0` | 0 s | 10.000000 | 106.000000 | Start, đứng ở vị trí ban đầu |
| `P1` | 15 s | 10.000180 | 106.000000 | Đi về Bắc khoảng 20,0 m |
| `P2` | 30 s | 10.000360 | 106.000000 | Đi tiếp về Bắc khoảng 20,0 m |
| `P3` | 45 s | 10.000360 | 106.000180 | Rẽ sang Đông khoảng 19,7 m |

**Ước lượng tuyến:**

- `P0→P1≈20,02m`; `P1→P2≈20,02m`.
- `P2→P3≈19,71m` do kinh độ quy ra khoảng cách ở latitude ≈10°.
- Tổng khoảng **59,75 m** trong 45 s.
- Tốc độ trung bình khoảng `59,75/45≈1,33m/s≈4,78km/h`.
- `P1/P2` có hướng dịch chuyển xấp xỉ Bắc (bearing 0°), `P3` chuyển sang Đông (bearing 90°).

Các số trên là **ước lượng ground-truth lý tưởng** để kiểm thuật toán, không phải giá trị đo từ GPS thật. Chênh lệch nhỏ do mô hình geodesic là bình thường; ngưỡng chấp nhận phải phù hợp mục tiêu.

### 5.1. 4 keyframes khác stream 1Hz

Bảng trên chỉ có **4 điểm mốc**, không phải 46 fix đều mỗi giây. Một replay engine có thể **nội suy** ra mẫu 1Hz nếu policy yêu cầu; Android Emulator/Xcode GPX playback có thể có tốc độ, interpolation và timestamps theo công cụ. Không viết assertion “phải nhận đúng 46 callbacks” nếu OS chỉ cung cấp 4 điểm hoặc batching/permission làm thay đổi số mẫu.

### 5.2. Mô phỏng hướng cua đúng là một test quan trọng

Nếu app hiển thị mũi tên hướng đi, tại `P2→P3` course phải thay đổi từ Bắc sang Đông theo chính sách smoothing. Nếu app chỉ vẽ đường thẳng `P0→P3` mà bỏ P1/P2, tổng khoảng cách theo đường thẳng sẽ **ngắn hơn** tuyến gấp khúc và không thể dùng để xác nhận distance accumulation.

### 5.3. Không dùng tuyến thật của người dùng làm fixture mặc định

Để có deterministic regression, ưu tiên dữ liệu tổng hợp. Nếu dùng GPX thu từ field test thực, phải có authorization, giới hạn retention, loại PII, làm mờ các điểm gần nhà/cơ sở nhạy cảm và không commit toàn bộ vị trí của người dùng vào repo công khai. Chi tiết quyền riêng tư ở phần sau.

## 6. Công thức tính distance, speed, bearing để tạo oracle

Gọi điểm A và B có latitude `φ1, φ2` và longitude `λ1, λ2` theo **radian**; `Δφ=φ2−φ1`, `Δλ=λ2−λ1`:

\[
a=\sin^2\!\left(\frac{\Delta\varphi}{2}\right)+
\cos\varphi_1\cos\varphi_2\sin^2\!\left(\frac{\Delta\lambda}{2}\right),
\quad
d=2R\operatorname{atan2}(\sqrt a,\sqrt{1-a}).
\]

**Giới hạn số học:** clamp `a` trong `[0,1]` trước căn, vì số thực dấu phẩy động có thể tràn nhẹ. Chuyển độ sang radian trước khi dùng `sin/cos`.

Với hai fix có thời gian monotonic `t1,t2` và `Δt>0`:

\[
v=\frac{d}{\Delta t}\quad(\mathrm{m/s}),\qquad
v_{\mathrm{km/h}}=3.6v.
\]

Course ban đầu từ Bắc, thuận chiều kim đồng hồ:

\[
\theta=\operatorname{atan2}\!\left(
\sin(\Delta\lambda)\cos\varphi_2,\,
\cos\varphi_1\sin\varphi_2-
\sin\varphi_1\cos\varphi_2\cos(\Delta\lambda)
\right).
\]

Đổi radians sang độ rồi chuẩn hóa `(θ_deg+360)%360`. Đừng dùng course khi `d≈0` hoặc jitter lớn hơn displacement: hướng có thể ngẫu nhiên dù app vẽ mũi tên rất mượt.

### 6.1. Sai số vị trí không cộng trừ như một con số chắc chắn

Nếu mỗi fix có horizontal accuracy khoảng 25 m, một bước dịch 5 m **không đủ cơ sở** để chắc chắn đã đi 5 m; GPS drift khi đứng yên có thể tạo nhiều đoạn nhỏ cộng lại thành “đã đi xa”. Accuracy là ước lượng không chắc chắn, không phải bán kính bảo đảm, và nhiều errors có tương quan. Filter cần xét **distance so với accuracy, elapsed time, mode di chuyển, source quality** trước cộng vào tổng; không đơn giản bỏ mọi fix có accuracy lớn hơn 20 m vì người dùng có thể ở vùng tín hiệu yếu.

### 6.2. Không dùng wall clock để tính tốc độ

Một người điều chỉnh đồng hồ điện thoại hoặc đồng hồ tự đồng bộ NTP có thể làm UTC timestamp nhảy. Thời gian đo `Δt` nên dựa clock monotonic/elapsed realtime khi API cung cấp. UTC được lưu cho hiển thị/audit nhưng **không lấy làm nguồn duy nhất cho velocity khi có time jump**.

## 7. Timestamp, latency, old fixes và thứ tự cập nhật

| Bề mặt | Giá trị | Công dụng |
| --- | --- | --- |
| Android `Location.time` | Unix epoch milliseconds | Hiển thị hoặc correlation logs, có thể nhảy |
| Android `Location.elapsedRealtimeNanos` | Nanoseconds kể từ boot, monotonic | Sắp thứ tự fix trong cùng boot, age và `Δt` |
| Android `SystemClock.elapsedRealtimeNanos()` | Cùng time base elapsed realtime | Đo fix age khi nhận |
| iOS `CLLocation.timestamp` | `Date` absolute time | Check age và correlation trong hệ iOS, cẩn trọng clock changes |
| App receive time | Đồng hồ khi callback đến | Đo delivery latency/queue, không thay fix time |
| Fixture relative time | `tSeconds` do test định nghĩa | Kiểm logic deterministic, không phụ thuộc OS clock |
| Backend receive time | Server time | Audit nhận payload, không phải thời gian GPS đã đo |

**Mẫu cũ:** Fused provider `getLastLocation` có thể trả ngay nhưng đã cũ hoặc null; không dùng fix 20 phút trước làm “đang ở đây” cho check-in. Ưu tiên `getCurrentLocation` khi cần vị trí mới một lần, hoặc `requestLocationUpdates` khi thật sự cần theo dõi. <https://developer.android.com/develop/sensors-and-location/location/retrieve-current>.

### 7.1. Out-of-order không có nghĩa người dùng đi ngược

Nếu `t=10s` đến sau `t=12s` do batching/queued callbacks, **không xử lý như điểm mới cuối tuyến** và làm đường zigzag. Có thể sort trong bounded window, bỏ fix lạc thời gian, hoặc đánh segment `OUT_OF_ORDER` tùy contract. Không sort lại toàn bộ historical track mỗi frame, và không âm thầm che mọi vi phạm timing khỏi metrics.

### 7.2. Stale fix từ trước khi user bấm

~~~text
10:00:00    location fix gần ga (accuracy 20m)
10:12:00    user bấm "Gắn vị trí hiện tại"
10:12:00    getLastLocation trả fix 10:00:00
Sai: lưu điểm như vị trí mới đo 10:12:00
Đúng: kiểm age/source/accuracy; yêu cầu fresh fix
      hoặc cho user chọn ghim thủ công
~~~

### 7.3. Timestamp iOS và reboot

`CLLocation.timestamp` phục vụ wall-clock correlation; với test deterministic, định nghĩa `FixtureFix.relativeSeconds` riêng và fake clock. Khi cần đánh giá iOS live GPS gap, so từng update timestamp với thời gian nhận và kiểm thiếu/lùi thời gian, không giả định timestamps từ nhiều devices có clock hoàn toàn đồng bộ.

## 8. Định dạng fixture: keyframes, GPX, CSV và JSON

Một route-fixture tốt cần **mã tuyến, version, số mốc, đơn vị, hệ tọa độ, expected output và fault annotations**, chứ không chỉ là polyline.

### 8.1. Dạng canonical JSON dùng cho unit tests

~~~json
{
  "fixtureId": "ROUTE-F204-V1",
  "coordinateReference": "WGS84",
  "timestampMode": "relative_seconds",
  "interpolation": "none_for_unit_test",
  "keyframes": [
    {"t":0, "lat":10.000000, "lon":106.000000, "accuracyM":5},
    {"t":15, "lat":10.000180, "lon":106.000000, "accuracyM":5},
    {"t":30, "lat":10.000360, "lon":106.000000, "accuracyM":5},
    {"t":45, "lat":10.000360, "lon":106.000180, "accuracyM":5}
  ],
  "expected": {
    "distanceMApprox": 59.75,
    "durationSeconds": 45,
    "averageSpeedMpsApprox": 1.33,
    "turnAtKeyframe": "P2",
    "maxSegmentSpeedMps": 2.0
  }
}
~~~

Dạng JSON trên là **schema học tập**, không phải API bắt buộc. Nếu thêm samples lỗi, ghi `faultKind`, `allowedDrops` hoặc `expectedQuality`; không sửa ngầm một fixture chuẩn rồi làm các CI tests trở nên không tái lập.

### 8.2. CSV thuận tiện phân tích

~~~csv
t_s,lat_deg,lon_deg,hacc_m,expected_event
0,10.000000,106.000000,5,START
15,10.000180,106.000000,5,NORTH
30,10.000360,106.000000,5,TURN
45,10.000360,106.000180,5,EAST_END
~~~

Nêu rõ dấu chấm thập phân `.`, units trong header và encoding; ở một số locale Excel tự chuyển số hoặc dấu phân cách cột, dễ đảo lon/lat/decimal. Không chọn số timestamp UTC tùy tiện mà không ghi timezone.

### 8.3. GPX mẫu làm route playback

GPX cơ bản dùng WGS84. Để làm đơn giản, ví dụ **4 waypoints**; một số công cụ route playback diễn giải `wpt` khác với `trk/trkpt`. Dùng chức năng **Load GPX/KML**/Xcode GPX đúng theo tài liệu phiên bản công cụ và xác minh thực sự có cập nhật chạy theo thứ tự. Không khẳng định mọi parser sẽ tuân đúng `<time>` như fake clock:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1"
     creator="FieldNotes Synthetic Fixture"
     xmlns="http://www.topografix.com/GPX/1/1">
  <wpt lat="10.000000" lon="106.000000">
    <name>P0</name><time>2026-01-01T00:00:00Z</time>
  </wpt>
  <wpt lat="10.000180" lon="106.000000">
    <name>P1</name><time>2026-01-01T00:00:15Z</time>
  </wpt>
  <wpt lat="10.000360" lon="106.000000">
    <name>P2</name><time>2026-01-01T00:00:30Z</time>
  </wpt>
  <wpt lat="10.000360" lon="106.000180">
    <name>P3</name><time>2026-01-01T00:00:45Z</time>
  </wpt>
</gpx>
~~~

**GPX là input trao đổi dữ liệu**, còn Android Emulator/Xcode có thể tự quyết định interpolation, playback speed và update cadence. Muốn oracle 15 giây chính xác, **T1 replay** với fake clock mới là nơi assert những timestamps cụ thể.

### 8.4. GPX route `trkpt` khi cần track

Một số công cụ ưu tiên `<trk><trkseg><trkpt ...>` để thể hiện đường liên tục; đổi từ waypoints sang trackpoints chỉ khi tool ingest hỗ trợ. **Không copy file GPS thực chứa lịch sử nhà/đơn vị vào tài liệu**; fixture học tập nên dùng synthetic coordinates.

## 9. Bộ tình huống tuyến mô phỏng phải có cả dữ liệu xấu

Một tuyến đi bộ lý tưởng chỉ kiểm được **happy path**. Bộ route fixtures nên bao gồm các biến thể có gắn nhãn lỗi để tái tạo đúng một lỗi mỗi lần:

| Fixture | Thay đổi so với `ROUTE-F204-V1` | Điều cần assert |
| --- | --- | --- |
| `F01-NORMAL` | 4 keyframes đều, accuracy=5 m | Tổng distance ~60m, một lần rẽ |
| `F02-STATIONARY` | Tọa độ không đổi, có jitter 2–8 m | Không cộng drift thành hàng trăm mét |
| `F03-STALE` | Fix nhận lúc 45s nhưng timestamp 0s | Không đánh marker “vị trí hiện tại” |
| `F04-OUT-OF-ORDER` | Phát P2 rồi mới phát P1 | Không tính tốc độ âm hoặc track ngược |
| `F05-DUPLICATE` | Lặp P1 với cùng timestamp | Không chia cho `Δt=0` |
| `F06-TELEPORT` | Giữa hai mốc có bước nhảy 5km/1s | Outlier flag, không vẽ spike như thật |
| `F07-POOR-ACCURACY` | Một fix accuracy=400m | Không tự xác nhận geofence 20m |
| `F08-PERMISSION-DENIED` | Không có location stream | UI fallback, không ghi tọa độ giả |
| `F09-APPROXIMATE` | Chỉ có vị trí gần đúng | Không ép precise hoặc công bố sai độ chính xác |
| `F10-NETWORK-OFFLINE` | Có GPS updates, không có Internet | Route/draft vẫn lưu local theo policy |
| `F11-GAP` | Mất vị trí 30s rồi cập nhật | Đánh segment gap, không auto nối “đã đi qua” |
| `F12-REPLAY-TWICE` | Phát lại cùng operation ID | Không nhân đôi event/DB/outbox |
| `F13-LOOP` | Trở về P0, đi vòng | Không nhầm route length với khoảng cách thẳng đầu-cuối |
| `F14-ANTIMERIDIAN` | Đi từ 179,999° sang −179,999° lon | Không vẽ đường băng qua toàn thế giới |
| `F15-TIME-JUMP` | UTC thiết bị nhảy +1h | Dựa monotonic cho Δt trên Android |
| `F16-BACKGROUND` | App foreground → background → resume | Không hứa updates nền nếu không được phép |
| `F17-USER-CANCEL` | Người dùng dừng giữa tuyến | Cancel subscriptions, không ghi route ảo |
| `F18-MULTI-ACCOUNT` | A đo, B đăng nhập trước upload | Dữ liệu A không gửi dưới token B |

Mỗi fixture cần **expected quality status** và thông báo UI khi không thể xác nhận tuyến. Đừng “sửa” P1 thành P2 trong dữ liệu nguồn chỉ để test qua; nếu muốn làm sạch phải ghi rõ cleaned route là **output mới của thuật toán**.

### 9.1. Các lỗi chỉ field test thật mới tạo được

- GNSS bị che bởi tòa nhà, cây, mái nhà; multipath phản xạ.
- Hướng chuyển động thay đổi liên tục, xe đỗ chậm, tín hiệu định vị từ Wi-Fi/cellular trộn vào.
- User bỏ điện thoại trong túi, xoay màn hình, pin yếu, Low Power Mode, thermal throttle.
- Chuyển giao mạng/tắt mạng, app bị OS suspend/kill và nhận update dồn sau khi hồi phục.
- Heading từ GPS không đáng tin khi đứng yên, trong khi compass bị nhiễu từ trường.
- Map tiles không tải dù GPS vẫn chạy, hoặc ngược lại.

Mô phỏng tốt cần **fault injection** nhưng không thể tạo độ nhiễu vật lý giống GNSS thực; đó là lý do vẫn phải đi thử có kiểm soát.

## 10. Tách location source, business reducer và map renderer

Một kiến trúc dễ test có các ranh giới rõ:

~~~mermaid
flowchart TD
    SOURCE["LocationSource: Android/iOS/Fixture"] --> QUALITY["Fix validation: time, accuracy, coordinates"]
    QUALITY --> TRACK["TrackReducer: distance, speed, gaps, visit state"]
    TRACK --> STORE["Repository: account-scoped local session/outbox"]
    TRACK --> VIEW["UI State: location marker, polyline, quality"]
    VIEW --> MAP["Map adapter: Google Maps / MapKit / other"]
    FIX["Fixture + virtual clock"] --> SOURCE
    NATIVE["LocationManager / Fused / Core Location"] --> SOURCE
~~~

**Không gọi GPS từ bên trong UI reducer.** UI chỉ nhận vị trí đã chuẩn hóa hoặc event state; T1 test đưa fixture vào reducer mà không yêu cầu OS permission, còn T2/T3 đưa vị trí thật qua **cùng contract**. Bắt đầu bằng interface nhỏ:

~~~text
LocationSource
  start(request: LocationRequestPolicy, sessionId)
  events() -> stream<LocationEvent>
  stop(sessionId)

LocationEvent
  Fix(fix: GeoFix)
  PermissionChanged(state)
  LocationUnavailable(cause)
  Paused(reason)
  Resumed
  TerminalError(reason)
~~~

Event `Fix` cần mang **sourceKind**, timestamp, horizontalAccuracy, optional speed/bearing/altitude cùng validity flags; event `PermissionChanged` không phải một tọa độ có latitude=0.

### 10.1. Đồng hồ test phải được inject

Một đơn vị tính distance chỉ cần `tSeconds` từ fixture. Timeout “nếu 10 giây không có fix” cần một **Clock** có thể điều khiển trong test:

~~~text
FakeClock starts at 0s
Emit P0 at 0s
Advance fake time to 5s: no timeout
Advance to 11s without fix: emit GPS_STALE
Emit P1 at 15s: evaluate recovery
~~~

Không đặt `Thread.sleep(15000)` trong unit tests để đợi route. Lỗi timeout là logic thuần có thể kiểm trong milliseconds bằng fake clock, giúp CI nhanh và không flaky.

### 10.2. Same fix stream, multiple consumers

Route reducer xử lý **mọi fix hợp lệ** theo policy; map UI có thể render 2–5 lần/giây dù nhận vị trí 1Hz hoặc bất chợt nhận batch; storage có thể lưu theo segment/lần chốt, analytics chỉ ghi thống kê aggregate được phê duyệt. **Không ép mỗi callback thành một lần DB insert + network request + camera animation**.

## 11. Kotlin thuần: Haversine, kiểm fix và tích lũy tuyến

Mã sau dùng **relative seconds** đã chuẩn hóa và không phụ thuộc Android SDK; đưa vào unit tests/JVM. Nó tính distance theo Haversine, bỏ fix invalid/out-of-order/quá kém chất lượng hoặc vượt tốc độ đi bộ cho chính *fixture học tập*.

~~~kotlin
import kotlin.math.*

data class GeoFix(
    val tSeconds: Double,
    val latitude: Double,
    val longitude: Double,
    val horizontalAccuracyM: Double
)

enum class FixDecision {
    ACCEPTED, INVALID, OUT_OF_ORDER,
    POOR_ACCURACY, IMPLAUSIBLE_SPEED
}

data class RouteProgress(
    val acceptedCount: Int,
    val distanceMeters: Double,
    val lastFix: GeoFix?
)

fun haversineMeters(a: GeoFix, b: GeoFix): Double {
    val r = 6_371_000.0
    val p1 = Math.toRadians(a.latitude)
    val p2 = Math.toRadians(b.latitude)
    val dp = p2 - p1
    val dl = Math.toRadians(b.longitude - a.longitude)

    val h = sin(dp / 2).pow(2) +
        cos(p1) * cos(p2) * sin(dl / 2).pow(2)
    val bounded = h.coerceIn(0.0, 1.0)
    return 2.0 * r * atan2(
        sqrt(bounded), sqrt(1.0 - bounded)
    )
}

class RouteReducer(
    private val maxAccuracyM: Double = 30.0,
    private val maxPlausibleSpeedMps: Double = 7.0
) {
    private var last: GeoFix? = null
    private var count = 0
    private var totalMeters = 0.0

    fun add(fix: GeoFix): FixDecision {
        if (!fix.tSeconds.isFinite() ||
            !fix.latitude.isFinite() ||
            !fix.longitude.isFinite() ||
            !fix.horizontalAccuracyM.isFinite() ||
            fix.latitude !in -90.0..90.0 ||
            fix.longitude !in -180.0..180.0 ||
            fix.horizontalAccuracyM < 0.0
        ) return FixDecision.INVALID

        if (fix.horizontalAccuracyM > maxAccuracyM) {
            return FixDecision.POOR_ACCURACY
        }

        val previous = last
        if (previous == null) {
            last = fix
            count++
            return FixDecision.ACCEPTED
        }

        val dt = fix.tSeconds - previous.tSeconds
        if (dt <= 0.0) return FixDecision.OUT_OF_ORDER

        val segmentMeters = haversineMeters(previous, fix)
        if (segmentMeters / dt > maxPlausibleSpeedMps) {
            return FixDecision.IMPLAUSIBLE_SPEED
        }

        totalMeters += segmentMeters
        last = fix
        count++
        return FixDecision.ACCEPTED
    }

    fun progress() = RouteProgress(
        acceptedCount = count,
        distanceMeters = totalMeters,
        lastFix = last
    )
}
~~~

**Giới hạn của ví dụ** cần hiểu trước khi dùng production:

- `maxAccuracyM=30` và `maxPlausibleSpeedMps=7` là **policy của fixture đi bộ**, không hợp lệ cho tracking ô tô/đường hầm.
- Bộ lọc **không loại GPS jitter khi đứng yên** nếu jitter vẫn dưới ngưỡng; production cần stationary detection, confidence/uncertainty gating và filtering phù hợp.
- Nếu bỏ một fix kém accuracy nhưng dùng một fix tốt sau 30 giây, code sẽ nối hai vị trí; production phải **đánh segment GAP** khi `dt` vượt ngưỡng, không chỉ cộng distance.
- Code không tự kiểm map snapping, turn-by-turn, độ cao hay geofence; các logic đó thuộc reducer khác.
- Nếu có hàng loạt fix lỗi rồi cuối cùng một fix rất xa được nhận, cần cách đánh `discontinuity` chứ không tin tự động route liên tục.
- Accuracy âm có thể xuất hiện như sentinel trong Core Location, phải được coi invalid; Android fix và iOS fix cần adapter đúng semantics.

### 11.1. Kotlin JUnit: kiểm đường chữ L bằng oracle

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RouteReducerTest {
    private fun fix(t: Double, lat: Double, lon: Double) =
        GeoFix(t, lat, lon, horizontalAccuracyM = 5.0)

    @Test
    fun syntheticLRouteIsAboutSixtyMeters() {
        val reducer = RouteReducer()
        val points = listOf(
            fix(0.0, 10.000000, 106.000000),
            fix(15.0, 10.000180, 106.000000),
            fix(30.0, 10.000360, 106.000000),
            fix(45.0, 10.000360, 106.000180)
        )

        val decisions = points.map(reducer::add)
        assertTrue(
            decisions.all { it == FixDecision.ACCEPTED }
        )
        val result = reducer.progress()
        assertEquals(4, result.acceptedCount)
        assertEquals(59.75, result.distanceMeters, 1.0)
    }

    @Test
    fun repeatedTimestampIsNotDividedByZero() {
        val reducer = RouteReducer()
        reducer.add(fix(0.0, 10.0, 106.0))
        assertEquals(
            FixDecision.OUT_OF_ORDER,
            reducer.add(fix(0.0, 10.00018, 106.0))
        )
    }

    @Test
    fun teleportIsRejected() {
        val reducer = RouteReducer()
        reducer.add(fix(0.0, 10.0, 106.0))
        assertEquals(
            FixDecision.IMPLAUSIBLE_SPEED,
            reducer.add(fix(1.0, 10.05, 106.0))
        )
    }
}
~~~

Unit test không cần GPS thật, Internet hay quyền vị trí. Khi fixture thay đổi, test phải fail nếu output sai; không “sửa expected” để vượt qua mà không hiểu hệ quả.

## 12. Kotlin: deterministic route replay bằng Flow, không ngủ theo thời gian thật

Bộ phát lại **phát toàn bộ keyframes theo thứ tự fixture**; `tSeconds` được giữ làm dữ liệu. Thời gian chờ thật không nằm trong source nên test có thể hoàn tất tức thì:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

interface RouteSource {
    fun fixes(): Flow<GeoFix>
}

class FixtureRouteSource(
    private val keyframes: List<GeoFix>
) : RouteSource {
    override fun fixes(): Flow<GeoFix> = flow {
        for (fix in keyframes) {
            emit(fix)
        }
    }
}
~~~

Để test **timeout** và **scheduling**, inject virtual clock/scheduler ở tầng orchestration thay vì dùng `delay()` thật. Nếu cần phát route theo tốc độ thời gian thực trong demo, có thể dùng một hàm có `suspend fun advanceBy(seconds)` được thay bằng test scheduler; test có thể chuyển fake time nhanh mà không đợi 45 giây.

### 12.1. Replay events không chỉ coordinates

~~~text
Fixture events:
  00s FIX P0 accuracy=5m
  15s FIX P1 accuracy=5m
  22s APP_BACKGROUND
  30s NO_FIX (pause scheduled updates)
  35s PERMISSION_CHANGED approximate
  45s FIX P3 accuracy=200m
  50s APP_FOREGROUND
  60s USER_CANCEL

Assertions:
  no fake fixes during pause
  P3 not treated as precise
  no background collection outside approved policy
  no outbox upload under wrong account
~~~

Đây là **fault scenario riêng**, không cộng dồn vào route chuẩn để so expected distance=59,75 m. Cách tách fixture bình thường và fixture lỗi giúp giải thích nguyên nhân test fail.

### 12.2. State transitions nên thành assertions riêng

Một `RouteSession` có thể có `IDLE/REQUESTING_PERMISSION/WAITING_FOR_FIX/TRACKING/PAUSED/DEGRADED/COMPLETED/FAILED`. Gửi `PERMISSION_DENIED` khi đang `TRACKING` phải dẫn đến `PAUSED/FAILED` theo policy, giải phóng OS subscription. Khi user quay về và cấp quyền, không nối thời gian gap làm một tuyến “liên tục” mà không đánh dấu.

## 13. Android Emulator: điểm đơn, Routes và GPX/KML

Android Studio Emulator **Extended Controls → Location** cung cấp `Single points` và `Routes`. Theo tài liệu Android, người dùng có thể tạo tuyến với các điểm dừng, lưu tuyến và **Play route**, thay đổi playback speed, chọn **Repeat playback**, hoặc **Load GPX/KML** để nạp data địa lý. <https://developer.android.com/studio/run/emulator-extended-controls>.

### 13.1. Quy trình thao tác bằng UI

1. Mở AVD có API/Google Play services phù hợp app test; cài bản debug của FieldNotes và bật location trong emulator.
2. Trong Emulator chọn **More (⋯) → Location**.
3. Dùng **Single points** để kiểm một điểm/ghim hiện tại; sau đó dùng **Routes** để tạo tuyến đơn giản hoặc nạp file GPX/KML tổng hợp.
4. Lưu route và nhấn **Play route**; xem playback speed; tắt **Repeat playback** nếu test cần một lượt.
5. Trong app, bật test telemetry **được phép**: ghi source/permission, sample timestamp, accuracy, accepted/rejected fixes và UI markers.
6. Ghi lại route ID, OS/AVD image, playback speed và các event nhận; dừng playback.
7. Đối chiếu với acceptance theo khoảng, không mặc định OS giao đúng số lượng callback.
8. Reset app state/route session trước khi phát lại cùng fixture.

**Không phải mọi AVD có đầy đủ GNSS/cellular behavior**; route playback là vị trí mô phỏng được OS cấp, **không thay một chuyến đi thực**. Hiện hướng UI/tùy chọn có thể thay đổi theo phiên bản Emulator, nhưng các ý tưởng point/route/GPX vẫn là cơ chế chính thức.

### 13.2. Dòng lệnh geo fix: thứ tự longitude trước latitude

Emulator console hỗ trợ:

~~~text
geo fix <longitude> <latitude> [altitude] [satellites] [velocity]
~~~

Ví dụ cho P0:

~~~text
geo fix 106.000000 10.000000
~~~

**Không viết ngược `geo fix 10.000000 106.000000`**: latitude=106 nằm ngoài phạm vi hợp lệ. Đây là cú pháp của **emulator console**, không phải command PowerShell thông thường; kết nối console/port theo tài liệu, xác thực token nếu console yêu cầu. <https://developer.android.com/studio/run/emulator-console>.

Các tham số `altitude` theo mét, `velocity` theo knots trong tài liệu console; **không nhập velocity m/s mà không đổi**. Console gửi từng fix riêng, không tự tạo một profile 1Hz có clock chính xác nếu chỉ gọi command bốn lần không đo delay. Muốn route đủ timestamps, ưu tiên unit replay hoặc emulator Routes/GPX và quan sát thực tế.

### 13.3. Kiểm quyền approximate và vị trí bị tắt

Trên AVD thử:

- Location toàn thiết bị `ON/OFF`.
- App `allow once`/`while using`/denied theo version.
- Android 12+ user chọn **Approximate** thay **Precise** dù app mong muốn precise.
- App về background, màn hình khóa, rồi foreground.
- Quyền thay đổi trong Settings khi app đã đang chạy.

**Không giả định location update ngay cả khi route đang Play**: permission hoặc location service đã bị tắt có thể khiến app không nhận fix mới.

## 14. Android: FusedLocationProviderClient và chính sách request

Trên thiết bị có Google Play services, **Fused Location Provider (FLP)** có API khác nhau cho vị trí một lần và luồng cập nhật:

- `getLastLocation()`: có thể nhanh/ít tốn pin, nhưng cached fix có thể null/cũ.
- `getCurrentLocation(...)`: phù hợp với nhu cầu **một fix mới**; vẫn có thể timeout/null.
- `requestLocationUpdates(...)`: dành cho **cập nhật liên tục** khi feature thật cần, cần `removeLocationUpdates` đúng vòng đời.

Xem [Android — Get the last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current) và [Request location updates](https://developer.android.com/develop/sensors-and-location/location/request-updates).

### 14.1. Kotlin sườn đăng ký continuous updates có kiểm scope

~~~kotlin
import android.os.Looper
import com.google.android.gms.location.LocationCallback
import com.google.android.gms.location.LocationRequest
import com.google.android.gms.location.LocationResult
import com.google.android.gms.location.Priority
import com.google.android.gms.location.FusedLocationProviderClient

class ForegroundRouteCollector(
    private val client: FusedLocationProviderClient,
    private val onLocation: (android.location.Location) -> Unit
) {
    private var subscribed = false

    private val callback = object : LocationCallback() {
        override fun onLocationResult(result: LocationResult) {
            for (fix in result.locations) {
                // Adapter must validate timestamp,
                // accuracy and session generation.
                onLocation(fix)
            }
        }
    }

    // Call only after current OS permission check.
    @Suppress("MissingPermission")
    fun start() {
        if (subscribed) return

        val request = LocationRequest.Builder(
            Priority.PRIORITY_BALANCED_POWER_ACCURACY,
            5_000L
        )
            .setMinUpdateIntervalMillis(2_000L)
            .setMaxUpdateDelayMillis(10_000L)
            .build()

        subscribed = true
        client.requestLocationUpdates(
            request, callback, Looper.getMainLooper()
        ).addOnFailureListener {
            subscribed = false
            // Report error to owner; don't silently mark active.
        }
    }

    fun stop() {
        subscribed = false
        client.removeLocationUpdates(callback)
    }
}
~~~

**Sườn chưa đủ cho production:** bảo vệ permission bằng `ContextCompat.checkSelfPermission` ngay trước call và handle `SecurityException`/failure; `subscribed` phải được serialize trên một owner thread; xử lý result chỉ khi generation/foreground/account hợp lệ. Mỗi `LocationResult` có thể chứa **nhiều fixes (batch)**, không chỉ một; API `intervalMillis` và `maxUpdateDelayMillis` là yêu cầu không đảm bảo exact cadence. Tốc độ battery và latency phụ thuộc priority/OS/hardware/others clients.

**Đừng copy nguyên policy** cho mọi feature: check-in một lần nên thử `getCurrentLocation` thay liên tục 5 giây; navigation/route tracking có thể cần `PRIORITY_HIGH_ACCURACY` khi user thực sự yêu cầu precise, với battery/privacy review riêng.

### 14.2. Chọn battery/accuracy profile theo tính năng

| Profile | Mục đích | Quyết định |
| --- | --- | --- |
| One-shot check-in | Một tọa độ mới lúc user bấm | `getCurrentLocation`, timeout/fallback |
| Manual map pin | User kéo ghim | Không cần GPS sensor |
| Route preview | Theo dõi lúc màn hình active | Updates có giới hạn, stop khi rời route |
| Walking navigation | Cập nhật tương tác | Ưu tiên latency/accuracy, kiểm pin |
| Long-term background tracking | Chỉ nếu requirement đủ mạnh | Permission foreground/background, foreground service/policy riêng |
| Offline sync of prior fixes | Upload route đã lưu | Không có lý do yêu cầu GPS lần nữa |

## 15. Android: fake GPS qua FLP mock mode cho integration tests

`FusedLocationProviderClient.setMockMode(true)` và `setMockLocation(Location)` có thể dùng **trong môi trường thử nghiệm đủ quyền** để gửi fixes do test điều khiển qua FLP. API chính thức cảnh báo mock mode **tác động toàn bộ FLP**, kể cả client khác và các APIs như geofencing; **phải đưa về `false` khi kết thúc**, không dùng trên thiết bị cá nhân/production. <https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient>.

### 15.1. Điều kiện sử dụng

- Trên Android đời mới, thiết bị phải cho phép **Select mock location app** trong Developer options; app thử nghiệm phải đáp ứng điều kiện mock location theo OS/policy.
- Dùng **test build/test-only app** và thiết bị được phép; không ship test-only UI/FLP mock controls trong Release.
- Timestamps của `Location` được đặt hợp lệ và tăng monotonic; `setMockLocation` có thể reject/reroute nếu không.
- Test runner phải xử lý asynchronous result và cleanup mock mode ngay cả khi test failure/cancellation.
- **Không dùng mock location để giả mạo vị trí thực tế cho tài khoản khác hoặc vượt điều kiện chứng thực địa điểm của một dịch vụ.**

### 15.2. Sườn mock-injection trong instrumentation test

~~~kotlin
import android.location.Location
import android.os.SystemClock
import com.google.android.gms.location.FusedLocationProviderClient
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext
import kotlinx.coroutines.tasks.await

// Only inside an authorized instrumentation test,
// after the test app is selected as mock location app.
suspend fun injectTestFix(
    client: FusedLocationProviderClient,
    latitude: Double,
    longitude: Double
) {
    // Await Google Task using a suitable test integration
    // e.g. kotlinx-coroutines-play-services await().
    client.setMockMode(true).await()
    try {
        val mock = Location("fieldnotes-fixture").apply {
            this.latitude = latitude
            this.longitude = longitude
            accuracy = 5f
            time = System.currentTimeMillis()
            elapsedRealtimeNanos =
                SystemClock.elapsedRealtimeNanos()
        }
        client.setMockLocation(mock).await()
        // Test assertions consume the app's location callback.
    } finally {
        // Restore provider state even if the test coroutine
        // was cancelled after the mock injection.
        withContext(NonCancellable) {
            client.setMockMode(false).await()
        }
    }
}
~~~

Ở đây `await()` cần dependency `kotlinx-coroutines-play-services`; `setMockMode(true/false)` được minh họa cho **một fix**, không phải batch replay đầy đủ. Khi phát nhiều fixes, duy trì mock mode trong toàn phiên rồi cleanup một lần; timestamps phải tăng theo clock thực/mock scheduler sao cho FLP chấp nhận. Cleanup trong `finally` vẫn có thể bị hủy theo structured concurrency; production-grade test nên dùng cleanup scope không bị hủy, verify kết quả cleanup và reset device state.

### 15.3. Mock flag không phải cơ chế chống giả mạo đáng tin tuyệt đối

Android `Location.isMock` (API mới) hoặc `LocationCompat.isMock` có thể nhận biết nhiều locations từ test provider. Đây là **test metadata/heuristic**, không phải bằng chứng mật mã rằng tọa độ ngoài đời là thật hay giả. Tránh đưa ra quyết định chống gian lận/geofence thanh toán chỉ bằng một boolean; dùng mô hình trust/authorization/server verification theo mức rủi ro, và không xóa/giấu metadata mock trong test logs.

## 16. Android permission matrix: approximate, precise, foreground và background

| Tình huống | Permission/API | Hành vi cần kiểm |
| --- | --- | --- |
| App không dùng GPS, chỉ kéo ghim | Không yêu cầu OS location | Cho lưu một vị trí được chọn |
| Cần vị trí gần đúng khi user bấm | `ACCESS_COARSE_LOCATION` | User có thể cho khu vực thô |
| Cần precise khi user yêu cầu chức năng tương ứng | `ACCESS_FINE_LOCATION` và `ACCESS_COARSE_LOCATION` theo guidance OS/target | Android 12+ user vẫn có thể chỉ cấp Approximate |
| User denied/revoked | Runtime permission check | Không tạo fix giả/cưỡng ép prompt |
| Location service toàn máy OFF | Location setting/availability | Báo service OFF, cho fallback |
| GPS chạy khi app foreground | Request updates phù hợp | Stop đúng lúc và kiểm latency |
| Location nền | `ACCESS_BACKGROUND_LOCATION` theo OS/version/policy | Không coi foreground permission là nền |
| Foreground Service cho location | FGS types/permissions, notification restrictions theo target | Không phải lối đi vòng background location |
| User chuyển precise→approximate | Permission state changed | Không tiếp tục coi fix là high accuracy |
| Data offline chưa sync | Room/WorkManager | Đồng bộ fixes đã lưu, không cần đọc GPS mới |

**Android 12+** cho người dùng chọn approximate ngay cả khi app xin precise; khi request fine trên các phiên bản tương ứng, cần tuân hướng dẫn request **cả fine và coarse** trong cùng request để hệ thống cho phép người dùng chọn phạm vi. Kiểm API/target version thực, không ghi một manifest chung rồi tin hành vi tất cả máy như nhau. <https://developer.android.com/develop/sensors-and-location/location/permissions>.

### 16.1. Denied và quyền giảm không cùng một trạng thái

- **DENIED**: không có nguồn vị trí hợp lệ → UI cho manual selection, không báo “đang theo dõi”.
- **APPROXIMATE/COARSE**: có location với độ chính xác thấp hơn → hiển thị vòng sai số/nhãn gần đúng; không tự kích hoạt check-in bán kính 10m.
- **PRECISE**: được cấp mức quyền nhưng fix hiện tại vẫn có thể sai số lớn vì GNSS yếu. **Permission precise ≠ accuracy đủ tốt.**
- **LOCATION_DISABLED**: user đã bật permission cho app nhưng location service toàn thiết bị OFF.
- **BACKGROUND_RESTRICTED**: foreground hoạt động, nhưng app không được giữ stream nền; phải ghi session paused chứ không fake location events.

### 16.2. Geofencing không nhất thiết đồng nhất streaming GPS

Android Geofencing API và các giải pháp OS có cơ chế scheduling, dwell, accuracy và background limitations; không được suy từ mock route rằng `ENTER`/`EXIT` sẽ luôn đến ngay đúng lúc qua ranh giới 10m. Unit test geofence logic thuần bằng synthetic fixes; integration test API thật bằng mock/emulator; field test xét accuracy/time delay ở vùng cho phép.

## 17. Android integration: permissions, foreground, batching và route assertions

Android instrumentation test cần đánh giá những gì **unit test không chạm**: runtime dialog, FLP callbacks, permission changes, location setting, lifecycle và sự có mặt của Google Play services.

### 17.1. Kiểm data thực tế nhận được

Cho replay ROUTE-F204-V1:

1. Xác nhận app đã xin đúng permission mức cần thiết và user đang ở feature.
2. Bật route playback trong emulator, chỉ log dữ liệu giả an toàn.
3. Ghi `Location.time`, `elapsedRealtimeNanos`, `accuracy`, `hasSpeed()/speed`, `hasBearing()/bearing`, provider/mock marker (nếu khả dụng).
4. Ghi `callbackArrivedAt` riêng để đo độ trễ; không thay timestamp fix.
5. Kiểm số fix accepted/rejected, gap, thứ tự, segment distance, map polyline state.
6. Stop route, quay về screen khác, xác nhận callback không còn thay UI/DB.
7. Lặp lại với permission approximate, services OFF và Network OFF.
8. Kiểm có batch nhiều fixes đến trong một `LocationResult`; reducer phải xử lý từng fix, không bỏ các điểm trước điểm cuối.

**Không assert số callbacks bằng số keyframes**: fused provider có thể nội suy, skip, batch, coalesce hoặc cập nhật chậm theo request/battery policy. Kết quả acceptance dùng metric và ngưỡng/fixture level phù hợp, và lưu OS/tool version để so sánh.

### 17.2. Kiểm age bằng elapsed realtime

~~~kotlin
import android.location.Location
import android.os.SystemClock
import java.util.concurrent.TimeUnit

fun ageMillis(fix: Location): Long? {
    val nowNs = SystemClock.elapsedRealtimeNanos()
    val elapsedNs = nowNs - fix.elapsedRealtimeNanos
    if (elapsedNs < 0) return null // clock/source mismatch
    return TimeUnit.NANOSECONDS.toMillis(elapsedNs)
}

fun goodEnoughForCheckIn(
    fix: Location,
    maximumAgeMillis: Long = 10_000L,
    maxHorizontalAccuracyMeters: Float = 100f
): Boolean {
    val reportedAccuracy =
        if (fix.hasAccuracy()) fix.accuracy
        else return false

    val age = ageMillis(fix) ?: return false
    return age <= maximumAgeMillis &&
        reportedAccuracy in 0f..maxHorizontalAccuracyMeters
}
~~~

`ageMillis` trên chỉ dùng trong **cùng một boot/time base**. Đừng dùng nó để so hai thiết bị hoặc một fix đã serialize rồi restore qua reboot; các dữ liệu đó cần timestamp/provenance riêng. Nếu `elapsedRealtimeNanos` của một fixture là từ tương lai, cần flag sai clock thay vì âm thầm coi age=0. Ở mức production, bảo vệ cả non-finite coordinates và session ownership.

### 17.3. Không dùng quyền background để “giúp test dễ hơn”

Bắt đầu bằng foreground route với notification/location app permissions tối thiểu. Kiểm background riêng **chỉ khi product có yêu cầu thật** và đã review chính sách; geofence/significant change có điều kiện riêng. Không xin `ACCESS_BACKGROUND_LOCATION` chỉ để giữ emulator route chạy khi app ẩn. WorkManager sync một tuyến đã lưu không cần đọc GPS mới.

### 17.4. Test app không nên “đầu độc” thiết bị thật

FLP mock mode có thể ảnh hưởng **mọi app** dùng FLP trên thiết bị. Không chạy mock trên điện thoại cá nhân đang dùng ứng dụng bản đồ/đặt xe, nhất là trong một chuyến đi thực. Dùng AVD/test-only device, restore mock mode, xóa test accounts và không cho test GPS còn hoạt động sau QA.

## 18. Xcode/Simulator: GPX, Run scheme và Test plan

Apple cung cấp **Simulate Location** trong Xcode/Simulator, GPX để phát lại tuyến và cấu hình `Simulated Location` trong Test Plan. Luồng UI cụ thể thay đổi theo Xcode version, nhưng các khái niệm cố định là:

- **Run scheme**: chọn simulated location khi app chạy debug, bao gồm tùy chọn GPX theo cấu hình tool.
- **Simulator location**: chọn một địa điểm/tuyến đã định nghĩa hoặc GPX; app nhận qua Core Location khi có quyền/location service.
- **Test plan**: có mục `Localization → Simulated Location` và hỗ trợ thêm GPX để phát lại hành trình trong **test context**.
- **UI automation**: có cơ chế `XCUIDevice.shared.location`/`XCUILocation` để đặt vị trí cho app được điều khiển bởi UI test.

Nguồn: [Apple — Simulating location in tests](https://developer.apple.com/documentation/xcode/simulating-location-in-tests) và [Customizing build schemes](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project).

### 18.1. Quy trình kiểm bằng GPX trên Simulator

1. Tạo GPX tổng hợp có các `wpt/trkpt` và mốc kỳ vọng, đưa vào workspace/scheme/test plan theo phiên bản Xcode.
2. Chạy app debug trên iOS Simulator, **chọn simulated location** tương ứng.
3. Trên app, chọn quyền When In Use, xác định precise/reduced authorization và start location feature.
4. Quan sát tọa độ, đường polyline/marker, timestamp và state theo route.
5. Thử chạy lại GPX, thay các điểm, chuyển ứng dụng sang background/foreground và đổi quyền/location services.
6. So kết quả với fixture expected **theo tolerance phù hợp**, không đòi OS dùng đúng khoảng thời gian của XML.
7. Test với thiết bị iPhone thật sau khi simulator regression đạt.

Nếu Xcode không hiển thị GPX như kỳ vọng, kiểm scheme đang chọn, test plan configuration, cấu trúc GPX và quyền vị trí; đừng tự sửa expected oracle để “khớp” một route playback chưa thực sự chạy.

### 18.2. Test bundle location không đồng nghĩa app location trong UI test

Apple lưu ý **Simulated Location trong test plan có thể chỉ đổi vị trí của code chạy trong test bundle**. UI automation chạy app như một **process riêng**, nên không thể giả định cấu hình test bundle sẽ đổi vị trí trong app đích. Với UI tests, dùng `XCUIDevice.shared.location` theo API Xcode hiện hành hoặc một cơ chế được hỗ trợ để đặt location của device under test. Đây là một khác biệt quan trọng, đặc biệt khi CI unit tests qua nhưng UI test vẫn hiển thị tọa độ cũ.

### 18.3. GPX playback không mô phỏng GNSS RF thật

Xcode GPX có thể đưa đường di chuyển, độ cao/tốc độ, nhưng **không chứng minh** iPhone thật sẽ đạt horizontal accuracy tương đương, không mô phỏng đầy đủ nhiễu sóng đô thị hoặc tần suất callback khi iPhone ở chế độ tiết kiệm pin. Để test quality filters, tự inject `CLLocation` có accuracy và time do test kiểm soát trong T1.

## 19. Swift: Core Location owner cho một phiên foreground

`CLLocationManager` cho phép app nhận vị trí qua delegate hoặc API stream hiện đại; mẫu dưới minh họa cách cổ điển (delegate) để đọc trên nhiều deployment targets, **không tự khởi chạy khi app mở**.

~~~swift
import Foundation
import CoreLocation

@MainActor
final class ForegroundLocationOwner: NSObject,
    CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private(set) var isRequested = false

    var onFix: ((CLLocation) -> Void)?
    var onStatus: ((String) -> Void)?

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy =
            kCLLocationAccuracyHundredMeters
        manager.distanceFilter = 5.0 // meters, hint
    }

    func beginByUserAction() {
        isRequested = true

        guard CLLocationManager.locationServicesEnabled()
        else {
            onStatus?("LOCATION_SERVICES_DISABLED")
            return
        }

        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            manager.startUpdatingLocation()
        case .denied, .restricted:
            onStatus?("PERMISSION_DENIED")
        @unknown default:
            onStatus?("PERMISSION_UNAVAILABLE")
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        guard isRequested else { return }

        switch manager.authorizationStatus {
        case .authorizedWhenInUse, .authorizedAlways:
            manager.startUpdatingLocation()
        case .denied, .restricted:
            manager.stopUpdatingLocation()
            onStatus?("PERMISSION_DENIED")
        case .notDetermined:
            break
        @unknown default:
            onStatus?("PERMISSION_UNAVAILABLE")
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations fixes: [CLLocation]
    ) {
        guard isRequested else { return }

        for fix in fixes {
            guard fix.horizontalAccuracy >= 0 else {
                continue
            }
            // Adapter further checks timestamp age, source
            // authorization and session/account generation.
            onFix?(fix)
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        onStatus?("LOCATION_FAILED")
    }

    func stop() {
        isRequested = false
        manager.stopUpdatingLocation()
    }
}
~~~

**Lưu ý:** trên Swift 6 strict concurrency/Apple SDK versions khác nhau, actor isolation của `CLLocationManagerDelegate` cần cấu hình theo compiler/runtime và có thể cần isolation adapter. Code là sườn về trách nhiệm lifecycle và permission; không triển khai observer/run loop/scene owner/energy metrics đủ cho sản phẩm.

- `desiredAccuracy` là **mục tiêu**, không bảo đảm kết quả có sai số tương ứng. Khi reduced accuracy, `desiredAccuracy` không khiến iOS tự bật precise.
- `distanceFilter` là mức thay đổi vị trí tối thiểu mong muốn trước callback, **không phải tần suất Hz**.
- `didUpdateLocations` có thể cung cấp **mảng nhiều fixes**, có cached/older fixes; mỗi fix phải được kiểm age/order/quality.
- Khi scene rời active và use case chỉ foreground, stop theo policy rõ; không để `isRequested=true` khiến camera/GPS chạy ngoài mục đích.
- Chỉ xin `requestAlwaysAuthorization`/background modes nếu sản phẩm có use case và disclosure thật sự; không cần cho một lượt gắn vị trí.

### 19.1. Info.plist và quyền When In Use

~~~xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>FieldNotes lấy vị trí khi bạn chọn Gắn địa điểm
cho phiếu khảo sát. Bạn có thể chọn ghim thủ công.</string>
~~~

Đây là mẫu purpose string. Nếu sản phẩm thực ghi tuyến liên tục hoặc upload dữ liệu vị trí sang bên thứ ba, notice phải phản ánh **thực tế**. Permission dialog không thay privacy policy, retention controls hay backend authorization.

### 19.2. Reduced accuracy trên iOS

Kiểm `manager.accuracyAuthorization` theo OS availability để biết `.fullAccuracy` hay `.reducedAccuracy`. Khi reduced, đừng hiển thị một điểm chính xác tới số nhà hoặc tự kích hoạt geofence 10–20m như đã có fix đủ tốt. Có cơ chế xin temporary full accuracy theo purpose keys khi thật sự cần, nhưng không lạm dụng để buộc người dùng cấp precise cho tính năng tùy chọn.

## 20. Swift XCTest: route reducer và XCUITest vị trí mô phỏng

### 20.1. Test pure distance bằng CLLocationCoordinate2D

~~~swift
import CoreLocation
import Foundation

func distanceMeters(
    _ a: CLLocationCoordinate2D,
    _ b: CLLocationCoordinate2D
) -> CLLocationDistance {
    let first = CLLocation(
        latitude: a.latitude,
        longitude: a.longitude
    )
    let second = CLLocation(
        latitude: b.latitude,
        longitude: b.longitude
    )
    return first.distance(from: second)
}
~~~

~~~swift
import XCTest
import CoreLocation

final class RouteDistanceTests: XCTestCase {
    func testSyntheticRouteDistance() {
        let route = [
            CLLocationCoordinate2D(
                latitude: 10.000000, longitude: 106.000000
            ),
            CLLocationCoordinate2D(
                latitude: 10.000180, longitude: 106.000000
            ),
            CLLocationCoordinate2D(
                latitude: 10.000360, longitude: 106.000000
            ),
            CLLocationCoordinate2D(
                latitude: 10.000360, longitude: 106.000180
            )
        ]

        var sum = 0.0
        for i in 1..<route.count {
            sum += distanceMeters(
                route[i - 1], route[i]
            )
        }
        XCTAssertEqual(sum, 59.75, accuracy: 1.0)
    }
}
~~~

Đây là test **oracle/geometry** với input tổng hợp; nó không chạy `CLLocationManager` và không cần hardware. `CLLocation.distance(from:)` sử dụng mô hình địa lý của Core Location và có thể khác một chút Haversine bán kính trung bình; tolerance 1 m cho tổng ~60 m là **tolerance học tập**, không phải độ chính xác thiết bị thật.

### 20.2. UI automation dùng XCUILocation

Theo tài liệu Apple hiện đại, `XCUIDevice` có thể đặt vị trí mô phỏng cho UI test. Mẫu dưới chạy trên một test target có APIs hỗ trợ:

~~~swift
import XCTest
import CoreLocation

final class LocationJourneyUITests: XCTestCase {
    func testMarkerReceivesSimulatedPoint() {
        let synthetic = CLLocation(
            latitude: 10.000000,
            longitude: 106.000000
        )

        XCUIDevice.shared.location =
            XCUILocation(location: synthetic)

        let app = XCUIApplication()
        app.launch()
        // Arrange UI permission state and navigate to map.
        // Assert accessible label/state for the marker.
        // Avoid fixed sleeps or hardcoded screen pixels.
    }
}
~~~

**Đây là UI test một điểm**, không phải ví dụ route 4 điểm có thời gian chính xác. Một route UI test có thể thiết lập `XCUIDevice.shared.location` theo từng mốc cùng fake/test scheduler, nhưng phải xác minh API/time delivery và không đặt assertions quá chặt vào callback cadence của OS. Đừng nhầm `XCUIDevice`/`XCUILocation` với `CLLocationManager` API trong app Release.

### 20.3. Khi UI test “đặt vị trí” nhưng app không cập nhật

Kiểm **test target/process**, permission của app được điều khiển, app đang request updates hay chỉ đọc cached one-shot, location services, UI visibility và stale location policy. Không kết luận Xcode simulation hỏng chỉ vì marker giữ tọa độ trước đó: app có thể đã stop stream hoặc filter bỏ fix do age/accuracy.

### 20.4. Fake location source cho unit tests Swift

Có thể cung cấp `AsyncSequence`/protocol trả `GeoFix` tổng hợp hoặc fake `CLLocation`; tốt nhất **không** ép unit test gọi `CLLocationManager.startUpdatingLocation`. Inject fake clock, permission state và event sequences để kiểm cancellation, timeout, gap và account switch một cách deterministic.

## 21. iOS: accuracy, background, authorization và region monitoring

| Trạng thái/use case | Điều cần kiểm |
| --- | --- |
| `notDetermined` | Chỉ hỏi khi user chọn feature |
| `authorizedWhenInUse` | Foreground location trong phạm vi |
| `authorizedAlways` | Không coi là yêu cầu mặc định |
| `denied/restricted` | UI fallback, stop |
| `reducedAccuracy` | Không gán fix chính xác hơn những gì OS cung cấp |
| `locationServicesEnabled=false` | Không có location service dù app previously authorized |
| GPS yếu, `horizontalAccuracy<0` | Fix invalid, bỏ/flag |
| `distanceFilter` | Số callbacks có thể ít đi khi đứng yên |
| App background | OS pause/suspend theo policy; không hứa stream liên tục |
| Region entry/exit | Đến trễ hoặc không đến nếu accuracy/system conditions không đủ |
| Background URLSession upload | Upload dữ liệu đã lưu, không ngụ ý quyền đọc GPS mới |
| Temporary full accuracy | User action, purpose key và authorization phù hợp khi thật sự cần |

### 21.1. Một thử nghiệm foreground không chứng minh background

Nếu app chạy đúng trên iPhone đang mở màn hình, **chưa thể kết luận** nó sẽ thu đường đi khi user khóa máy. Trên iOS, các cơ chế standard location updates, significant-change services, region monitoring, background location indicators/modes và hệ thống energy policy có contract khác nhau. Không bật `allowsBackgroundLocationUpdates` hoặc Always chỉ để “cho test dễ”.

Nếu yêu cầu sản phẩm chỉ là **gắn vị trí một lần**, test background phải xác minh rằng app **không** tiếp tục theo dõi ngoài ý muốn, thay vì cố giữ GPS liên tục.

### 21.2. Region monitoring trên iOS khác unit circle test

Region monitor là cơ chế OS điều phối; không bảo đảm event ngay khi vượt biên 10m, nhất là khi accuracy kém, app bị suspend hoặc permission reduced. Thiết kế geofence có hysteresis/dwell và “unknown/uncertain” state; test thuần với fixture, test OS callback bằng simulator, sau cùng kiểm trên máy thật theo điều kiện được phép.

### 21.3. Heading không đồng nghĩa course

`CLLocation.course` có thể phản ánh hướng dịch chuyển; `CLHeading` từ magnetometer phản ánh hướng thiết bị, độ tin cậy thay đổi theo môi trường. Khi người dùng đi lùi/cầm máy quay ngược, hai vector khác nhau. Ở tốc độ gần 0, course có thể không hợp lệ/không ổn định; không tự xoay mũi tên chỉ đường theo heading mà không ghi policy.

## 22. Kiểm đồ họa bản đồ: marker, polyline, map camera và offline tiles

Một tuyến sai trên bản đồ chưa chắc là GPS sai. Hãy tách:

| Dữ liệu/khung hình | Source of truth | Lỗi có thể gặp |
| --- | --- | --- |
| Vị trí `GeoFix` | Location source + timestamp | Stale/jitter/permission |
| Trạng thái accepted/rejected | Quality reducer | Bỏ nhầm fix hoặc nhận outlier |
| Polyline thô | Accepted locations | Sai thứ tự, lon/lat đảo |
| Polyline đã smooth/snap | Map-matching/smoothing layer | Sai con đường do snap sai |
| Marker của người dùng | Latest trusted fix | Marker đứng tại vị trí cũ khi GPS mất |
| Camera follow | UI/map viewport state | Giật/pan liên tục hoặc auto follow khi user kéo bản đồ |
| Heading arrow | Bearing/heading adapter | Sai hướng/mirror/orientation |
| Tiles/labels | Google Maps/MapKit/network/cache | Bản đồ trắng dù tọa độ đúng |
| Distance summary | Track reducer | Tổng khác polyline snap |
| Route destination | User-selected pin/server record | Nhầm mục tiêu/permission |

### 22.1. Test map khi không có mạng

Một vị trí GNSS hợp lệ có thể xuất hiện khi Internet tắt, nhưng **bản đồ nền (tiles)** vẫn có thể không tải nếu chưa có cache hoặc không hỗ trợ offline maps. App phải phân biệt `LOCATION_UNAVAILABLE` với `MAP_TILES_UNAVAILABLE`. Nếu không có tiles, có thể hiển thị tọa độ/địa chỉ đã nhập và trạng thái lưu draft, không tạo GPS “không có” chỉ vì map trống.

### 22.2. Không dùng snapped route làm raw evidence

Map matching có thể kéo một fix GPS bị lệch vào đường gần nhất, tạo một tuyến nhìn đẹp hơn. **Không thay raw track trong audit** bằng snapped geometry mà không ghi source/algorithm version. Một con đường chưa cập nhật trên bản đồ cũng có thể khiến snapping sai. Tách `rawLocationTrace`/`cleanedTrace`/`snappedPolyline` và quyết định retention từng loại.

### 22.3. Tránh vượt antimeridian khi vẽ polyline

Khi kinh độ từ 179,999° sang −179,999°, delta lon thực theo đường ngắn là 0,002° qua kinh tuyến ±180°, không phải hành trình 359,998°. Haversine xử lý khoảng cách nhờ tính tuần hoàn lượng giác, nhưng UI map/polyline adapter có thể cần **wrap/split segment** để không vẽ đường vòng thế giới. Test fixture `F14-ANTIMERIDIAN` rất hữu ích dù tuyến chính không qua nơi đó.

## 23. Thiết kế field test an toàn trên thiết bị di chuyển thực

Đi thử phải có **kế hoạch có thể lặp lại**, không phải ngẫu nhiên “mang điện thoại ra đường”:

1. Chọn tuyến công cộng/an toàn theo quyền truy cập; không vào vùng cấm hoặc theo dõi người khác.
2. Dùng **tài khoản/test data** có consent rõ, không để khách hàng thật trong ảnh/screenshot/GPX.
3. Nếu kiểm trong ô tô, **người điều khiển phương tiện không thao tác điện thoại**; người ngồi ghế phụ hoặc nhân sự quan sát kiểm thiết bị.
4. Định nghĩa điểm start/end/mốc tham chiếu **có thể xác minh hợp pháp**. Với đoạn đo distance chuẩn cao, dùng reference survey/device phù hợp nếu có, không lấy một phone khác làm ground truth tuyệt đối.
5. Ghi điều kiện thời tiết/sky view, thiết bị, OS, pin/mạng, vị trí cầm/gá máy và version app.
6. Chạy một baseline “đứng yên” trước tuyến để đo drift.
7. Bật foreground tracking theo scope đã đồng ý, không tự chạy nền/thu dữ liệu người xung quanh.
8. Đi một lượt tuyến, ghi mốc thực tế theo cách an toàn; thử pause/resume/denied/offline theo kịch bản **ở nơi an toàn**.
9. Dừng sensor và lưu báo cáo chất lượng; kiểm log không chứa địa chỉ/tọa độ cá nhân vượt purpose.
10. Lặp lại với phiên bản OS/thiết bị khác hoặc điều kiện tín hiệu khó khi có kế hoạch và không tạo rủi ro an toàn.

### 23.1. Kế hoạch tối thiểu hai vòng

| Vòng | Môi trường | Mục đích |
| --- | --- | --- |
| `FIELD-A` | Không gian thoáng, người kiểm thử đi bộ | Baseline GPS quality, heading/speed, accuracy và energy |
| `FIELD-B` | Khu có che khuất hợp pháp, người kiểm thử đi bộ/đứng yên | Drift/multipath, gaps, stale fixes, map snaps |
| `FIELD-C` (tùy chọn) | Hành khách kiểm thử trong xe, không phải tài xế | Speed changes, handover, app lifecycle, không thao tác lái xe |
| `FIELD-D` (tùy chọn) | Vị trí cố định, thiết bị lock screen | Background behavior khi feature thực sự yêu cầu |

Không cần cố thu đủ mọi tình huống trong một chuyến. **So sánh các vòng theo cùng metric** mới giúp phân biệt lỗi sản phẩm với sự khác nhau về môi trường.

### 23.2. Dữ liệu kiểm thử ngoài trời cần mã hóa và phân quyền

Một GPX đời thực chứa thời gian và tọa độ có thể tiết lộ địa chỉ nhà, lịch sinh hoạt và nơi làm việc; dùng test data minimization, lưu trữ hạn chế, TTL, không tải vào dịch vụ công khai để xem “cho tiện”. Nếu phải chia sẻ lỗi với developer, làm mờ/cắt các đoạn nhạy cảm hoặc thay bằng tuyến tổng hợp tái tạo cùng pattern.

## 24. Thu thập metric khi di chuyển: không chỉ “pin có tụt không”

Mọi field session cần một báo cáo có thể so sánh:

| Metric | Ý nghĩa | Cách đo/giới hạn |
| --- | --- | --- |
| Time to first usable fix | Thời gian từ yêu cầu tới fix đủ chất lượng | Monotonic start/end khi có; không tính từ app launch |
| Fix rate | Số valid fixes/giây | Có thể batch, không mặc định 1 Hz |
| `horizontalAccuracy` median/p95 | Uncertainty do OS báo | Không trực tiếp là positional error thực |
| Position error vs reference | Khoảng cách từ fix đến mốc/ground truth biết trước | Reference có sai số, phải công bố |
| Speed median/max | Phát hiện ngoại lệ, phù hợp mode | OS speed có thể unavailable |
| Bearing/course stability | Hướng khi đang di chuyển | Không assert khi đứng yên |
| Gap count/max | Mất update theo threshold | Chọn threshold theo request/mode |
| Stale fix ratio | Fix quá tuổi khi UI nhận | Arrival vs sample time |
| Out-of-order/duplicate | Thứ tự/timestamp và xử lý | Không tính distance từ fixes invalid |
| Teleport/outlier ratio | Bước nhảy phi lý | Policy theo tốc độ/mode |
| Distance difference | `|d_measured−d_reference|` | Chỉ có ý nghĩa khi reference đáng tin |
| Geofence event delay | Đến/ra khu vực vs event OS | Accuracy/dwell/background ảnh hưởng |
| UI lag | Fix accepted → marker updated | Đo render/frame latency |
| Map tile availability | Có map khi offline/roaming? | GPS và maps là hai nguồn khác |
| Battery/power | Energy trong cùng duration/setting | Baseline brightness/network/thermal |
| CPU/thermal | Chi phí lọc/maps/updating | Profile release-like, nhiều runs |
| Offline outbox health | Pending/ack/retry/duplicate | Không cần GPS mới khi sync |
| Permission state changes | Precise/approximate/denied | Thời điểm UI và tracking phản ứng |

### 24.1. Quality gate theo use case, không gắn một ngưỡng thần kỳ

Một bảng **mẫu ban đầu để thảo luận với product**, không phải tiêu chuẩn pháp lý hay GNSS:

| Tính năng | Ngưỡng thử nghiệm ví dụ | Nếu không đạt |
| --- | --- | --- |
| Gắn vị trí phiếu | Fix tuổi ≤10 s, hAcc ≤100 m | Cho chọn pin thủ công |
| Track đi bộ foreground | Không nối segment qua gap >15 s | Đánh dấu gap hoặc chia segment |
| Check-in bán kính 25 m | Chỉ xác nhận khi location quality đủ phân biệt inside/outside | Hiển thị “chưa xác định” |
| Walking mode outlier | Bước nhảy >7 m/s cần review | Không tự cộng bước nhảy |
| UI marker | Cập nhật accepted fix và state rõ | Hiện “last seen” nếu stale |
| Offline saving | 100% accepted operations có durable local state | Báo lưu lỗi, không nói synced |
| Account switch | 0 cross-account writes/uploads | Chặn/tách session và sửa lỗi |

Các thresholds chỉ là **ví dụ phục vụ bài**. hAcc=100 m không hợp cho một geofence 25 m; điều này là lý do phải tách quality gate theo feature. Một fix có accuracy nhỏ hơn ngưỡng vẫn có thể lỗi lớn do bias, multipath hoặc reference không chắc chắn.

### 24.2. So sánh hai đường đi cần căn thời gian

Nếu reference device và app phone có timestamps khác nhau, so hai điểm “cùng index” là sai khi tần suất updates khác. Cần align theo **time, location và time synchronization uncertainty**, nội suy có ghi chú nếu cần, cắt các đoạn bắt đầu/kết thúc khác nhau. Không lấy pixel trên ảnh bản đồ làm ground truth distance/position.

## 25. Mất mạng, lưu offline và đồng bộ tuyến đã thu

**GPS fix và Internet là hai chức năng độc lập.** Nhiều thiết bị vẫn có thể xác định vị trí khi Internet mất, nhưng bản đồ nền, reverse geocoding, directions, traffic, backend và map matching server có thể không hoạt động. Test phải phân biệt rõ:

~~~mermaid
flowchart TD
    LOC["OS location fixes"] --> VALID["Validate fix and session"]
    VALID --> LOCAL["App-private route session / Room / Core Data"]
    LOCAL --> MAP["UI marker/polyline, tiles may be unavailable"]
    LOCAL --> OUTBOX["Durable outbox operation"]
    OUTBOX --> NET{"Network + correct account authorization?"}
    NET -->|"No"| PENDING["PENDING, backoff, no data loss"]
    NET -->|"Yes"| API["Backend checks ownership/idempotency"]
    API --> ACK["ACK/revision"]
    ACK --> LOCAL
~~~

### 25.1. Không đồng nhất “GPS đã ghi” với “đã đồng bộ”

Một phiên route có thể ở:

| Trạng thái | Nghĩa | UI đúng |
| --- | --- | --- |
| `TRACKING` | Đang thu vị trí hợp lệ | Dấu chấm/trạng thái theo dõi |
| `PAUSED_NO_LOCATION` | Permission/service/hardware không cấp fix | “Không có vị trí mới”, không bịa coordinate |
| `SAVED_LOCAL` | Data đã commit vào local DB | “Đã lưu trên máy” |
| `PENDING_SYNC` | Đã enqueue upload | “Chờ đồng bộ” |
| `SYNCING` | Network job đang thực hiện | Progress/không tạo duplicate |
| `SYNCED` | Server ACK đúng operation/revision | “Đã đồng bộ” |
| `SYNC_FAILED_RETRYABLE` | Network/session issue | Retry theo policy |
| `SYNC_FAILED_TERMINAL` | Access denied/invalid data | Báo cần xử lý, không loop mãi |

**Không dùng WorkManager hay background URLSession để tiếp tục đọc GPS vô hạn chỉ vì muốn upload tuyến.** Hai APIs đó có thể gửi **dữ liệu đã thu trong foreground**, không biến foreground permission thành quyền truy cập sensor nền.

### 25.2. Account isolation và logout giữa chuyến

Ví dụ A theo dõi F-204, sau đó logout và B login. Khi app kết nối lại:

- Route segment/outbox record gắn `accountId=A`, `tenantId`, `sessionEpoch` và `operationId`.
- Không sử dụng access token của B để gửi route thuộc A.
- Server authorize mỗi request/phiếu; client guards không thay backend controls.
- Khi A token invalid, outbox A có thể pending/recovery/delete theo approved policy.
- Không hiển thị polyline/last GPS của A trong map B, kể cả overlay cache và local notifications.
- Delete/export phải biết bản sao local, remote, logs và backup đang giữ gì.

### 25.3. Idempotency khi mạng dao động

Một upload route batch có thể đến server nhưng app mất ACK; retry không được tạo hai route records hoặc cộng distance hai lần. Dùng `operationId` idempotent và server-side uniqueness/versioning, kiểm payload hashes khi phù hợp. Test offline→online→offline ở đúng khoảng giữa server commit và ACK để chứng minh duplicate handling.

### 25.4. Tiles, routing và vị trí được thu độc lập

Nếu map tiles không offline-ready, UI map có thể trắng khi không có mạng nhưng **route data vẫn hợp lệ và có thể lưu**. Không xóa track hoặc tự nối đường theo provider map chỉ vì routing service trả lỗi. Nếu sản phẩm thật hỗ trợ offline map, cần kiểm tile download/storage/license/region version và memory, đó là tính năng riêng ngoài location sensor.

## 26. Tần suất update, pin và lifecycle trên thiết bị thực

Xin update 1Hz không bảo đảm OS giao chính xác một fix mỗi giây. GPS, Wi-Fi/cellular, foreground/background throttling, batching và các app khác làm thay đổi cadence. Một test nên đo **actual delivery** thay vì dùng desired interval làm mẫu thống kê.

### 26.1. Cấu hình theo nhu cầu, không theo “càng nhanh càng tốt”

| Nhu cầu | Request policy gợi ý | Rủi ro nếu cấu hình rộng |
| --- | --- | --- |
| Chọn điểm thủ công | Không mở GPS | Không có |
| Một vị trí mới | One-shot `getCurrentLocation` / `requestLocation` | Continuous GPS gây hao pin |
| Walking track active | Update/distance interval tùy đặc trưng | 1Hz high-accuracy liên tục có thể tốn pin |
| Hiển thị marker trên bản đồ | UI throttle, update khi accepted fix | Recompose/view redraw quá thường xuyên |
| Map-follow navigation | Latency/precision theo SLA | Batching lớn gây chậm mũi tên |
| Background tracking | Chỉ nếu business và OS policy hỗ trợ | OS có thể pause/kill, privacy risk |
| Offline upload | WorkManager/URLSession scheduling | Không cần GPS sensor mới |

### 26.2. Đo battery/thermal có baseline

Hai lượt `FIELD-A`:

- **Baseline:** cùng thiết bị, mức sáng/mạng/trạng thái pin, app không tracking, trong khoảng thời gian tương đương.
- **Tracking:** app foreground theo tuyến, cùng màn hình và network policy.
- So pin/energy/CPU/thermal ở **nhiều lượt**, ghi confidence/variability; tránh kết luận “1Hz tốn 5% mỗi giờ” từ một chuyến duy nhất.
- Nếu dùng iOS Instruments Energy Log/Android power profiler, cần xem cả sensor access, screen, map rendering, network và location service; tỷ lệ pin hiển thị làm tròn nhiều, không đủ để so các thay đổi nhỏ.

### 26.3. Lifecycle: dừng không đồng nghĩa xóa lịch sử

Khi user rời route:

- Ngừng OS location subscription/stopUpdatingLocation nếu không có background use case đã duyệt.
- Chốt segment và ghi `PAUSED` hoặc `COMPLETED` với timestamp.
- Giữ **dữ liệu đã commit** theo policy và sẵn sàng offline sync.
- Cancel callback cũ bằng `sessionGeneration`; không cập nhật route mới từ callback đã queue.
- Khi quay lại, xác định resume có tạo **segment mới** hay một session mới; không nối xuyên một khoảng nghỉ 30 phút thành “đi thẳng”.

### 26.4. Foreground service/Always permission không miễn background QA

Android FGS location và iOS Always/background modes có những quy tắc platform/policy riêng. Ngay cả có quyền cũng không chứng minh location stream liên tục khi màn hình tắt, điều kiện pin khắt khe hoặc app bị force quit. Nếu tính năng đòi background, lập ma trận riêng cho từng OS/target, kiểm notification/indicator, user control và real-device behavior; **không dùng một route GPX trong simulator làm bằng chứng duy nhất**.

## 27. Geofence, “đã đến nơi” và vùng không chắc chắn

Một geofence test cần tính cả **hình học và chất lượng fix**. Với một vùng tròn tâm C, bán kính `r` và một fix P có khoảng cách `d=distance(P,C)`, horizontalAccuracy `a`:

- Nếu `d+a<r`, theo xấp xỉ vòng sai số, fix có dấu hiệu **nằm trong** vùng.
- Nếu `d-a>r`, có dấu hiệu **nằm ngoài** vùng.
- Trường hợp khác **UNCERTAIN**: vùng sai số cắt ranh giới.

Đây là **quy tắc minh họa dựa uncertainty radius**, không phải xác suất được bảo đảm: accuracy thực tế có phân phối, hệ số và tương quan phức tạp. Trong sản phẩm check-in rủi ro cao, cần verification bổ sung và chính sách không thể chỉ dựa GPS.

### 27.1. Ví dụ số

Geofence bán kính `r=25m`:

| Fix | `d` | `a` | Phân loại sơ bộ |
| --- | ---: | ---: | --- |
| A | 5m | 3m | `d+a=8<25` → likely inside |
| B | 40m | 5m | `d-a=35>25` → likely outside |
| C | 20m | 15m | Vùng sai số cắt ranh → uncertain |
| D | 10m | 100m | Không thể kết luận check-in theo vị trí này |

**Không ép `C` thành “inside”** chỉ vì marker hiển thị trong vòng tròn. Marker có thể nằm trong vùng dù uncertainty quá lớn. Muốn giảm false trigger, cân nhắc **dwell time**, nhiều fixes tốt liên tiếp, hysteresis vào/ra với hai ngưỡng và UX xác nhận bằng QR/nhập tay khi phù hợp.

### 27.2. Event của OS không phải được phát ngay khi đường hình học cắt vòng

Android geofencing API/iOS region monitoring có chính sách batching, responsiveness, dwell, threshold/hysteresis và authorization/background restrictions. Route mock đi qua geofence không bảo đảm event `ENTER` xuất hiện trong đúng giây hoặc ngay khi tọa độ số học bằng bán kính. T1 test reducer theo event deterministic; T2 test OS callback; T3 test độ tin cậy ngoài đời. Không biến lỗi delay OS thành bug Haversine và ngược lại.

### 27.3. Bảo mật vùng check-in

Nếu một geofence kích hoạt trả lương, quyền truy cập hoặc một hành động chống gian lận, **GPS client-side không phải bằng chứng danh tính/sự hiện diện duy nhất**; mock marker/`isMock` cũng không phải nguồn sự thật bảo mật. Backend cần authorize user/role/location request, đánh giá độ tin cậy và có chính sách xác minh bổ sung theo mức rủi ro, không cung cấp hướng dẫn giả mạo vị trí để vượt kiểm soát.

## 28. Ma trận regression Android/iOS từ mô phỏng tới thiết bị thật

| ID | Tình huống | T1 Replay | T2 Emulator/Xcode | T3 Field | Acceptance |
| --- | --- | :---: | :---: | :---: | --- |
| TC01 | Route L 4 mốc | ✓ | ✓ | — | ~60m, đúng thứ tự |
| TC02 | Fix duplicate timestamp | ✓ | Có thể inject | — | Không `dt=0` |
| TC03 | Out-of-order locations | ✓ | Mock/injected | Có thể quan sát | Không ghi ngược track |
| TC04 | GPS teleport 5km/1s | ✓ | Mock/injected | Không cố tạo | Outlier rejected |
| TC05 | Stationary jitter | ✓ | Inject | ✓ | Không tích lũy drift quá mức |
| TC06 | Poor accuracy 400m | ✓ | Inject/permission | ✓ | Không check-in bán kính 25m |
| TC07 | Không có permission | ✓ state | ✓ | ✓ | Fallback, no fake GPS |
| TC08 | Approximate/reduced | ✓ state | ✓ | ✓ | Scope UI/quality chính xác |
| TC09 | Location service OFF | ✓ state | ✓ | ✓ | No location state |
| TC10 | Cached/stale fix | ✓ | ✓ | ✓ | Không gắn “hiện tại” |
| TC11 | App background/lock | ✓ state | ✓ | ✓ | Đúng lifecycle/policy |
| TC12 | App bị kill rồi restart | ✓ state | ✓ | ✓ | Restore only durable session |
| TC13 | iOS XCUITest simulated location | ✓ pure | ✓ | — | App process nhận đúng UI test state |
| TC14 | Android Emulator GPX/KML | ✓ oracle | ✓ | — | Route playback có version/speed |
| TC15 | FLP mock mode cleanup | ✓ fake | ✓ | Không trên máy cá nhân | Tắt mock mode sau test |
| TC16 | Antimeridian | ✓ | ✓ map polyline | — | Không vẽ ngang thế giới |
| TC17 | Map tiles OFF, GPS ON | ✓ reducer | ✓ | ✓ | Không báo GPS mất vì tiles |
| TC18 | Offline→online upload retry | ✓ repository | ✓ | ✓ | Không duplicate route |
| TC19 | Logout A/login B | ✓ owner | ✓ | ✓ controlled | Không cross-account data |
| TC20 | Location delivery batching | ✓ events | ✓ | ✓ | Dùng fix timestamp, không callback time |
| TC21 | Geofence uncertain | ✓ | ✓ OS geofence | ✓ | Không false positive |
| TC22 | Bearing khi đứng yên | ✓ | ✓ | ✓ | Không khẳng định course hợp lệ |
| TC23 | Accuracy multipath urban | Partial fault | Không RF thật | ✓ | Quality state đúng |
| TC24 | Battery/thermal | — | Baseline simulation | ✓ | Within agreed device budget |
| TC25 | Screen route change | ✓ state | ✓ | ✓ | Stop subscription khi không cần |
| TC26 | High speed/transport mode | ✓ fixture | ✓ speed playback | ✓ passenger | Policy speed/outlier theo mode |
| TC27 | Kinh độ/vĩ độ đảo | ✓ validation | ✓ map | — | Test bắt được tọa độ sai |
| TC28 | Pin drag/manual fallback | ✓ | ✓ | ✓ | Không yêu cầu GPS permission |
| TC29 | Two routes played twice | ✓ | ✓ | — | Không double count/outbox |
| TC30 | Clock skew/reboot | ✓ | Một phần | ✓ | Không so monotonic across devices |

**Không phải mọi test cần ba tầng.** TC04 “dịch chuyển 5km trong 1s” nên dùng injection có kiểm soát, không yêu cầu người kiểm thử ngoài đời tạo một điều kiện nguy hiểm. TC23 multipath thật **chỉ T3** mới có ý nghĩa.

### 28.1. Test artifact cần lưu cùng kết quả

~~~text
TestRun {
  testCaseId: "TC01"
  fixtureId: "ROUTE-F204-V1"
  appBuild: "debug-release-like"
  platform: "Android / iOS"
  osVersion: "recorded at run"
  deviceModel: "emulator or physical model"
  permissionState: "precise / approximate / denied"
  playbackSpeed: "1x"
  locationSource: "REPLAY / EMULATOR / XCODE / REAL"
  routeReducerVersion: "v1"
  observedDistanceM: 59.8
  acceptedFixes: 4
  rejectedFixes: 0
  maxGapSeconds: 15
  mapRenderResult: "passed"
  storageSyncResult: "local_saved"
  outcome: "PASS"
}
~~~

Các giá trị là **ví dụ giả**, không phải báo cáo đã chạy trên Android Emulator/iPhone. Bài hướng dẫn phương pháp; worker **không thực thi app/device test** vì không có build/device của dự án trong phạm vi đọc/ghi đã giao.

## 29. Case Study: FieldNotes kiểm thử tuyến và gắn vị trí phiếu F-204

### 29.1. Bối cảnh và phạm vi

FieldNotes là app khảo sát có hai feature:

- **F01 — Gắn địa điểm một lần**: user mở phiếu `F-204` và chọn vị trí hiện tại hoặc kéo ghim; không cần theo dõi liên tục.
- **F02 — Ghi một đoạn hành trình ngắn** (tính năng giả định riêng để thực hành kiểm thử): user bấm Start, app thu một đoạn tuyến trong foreground, có thể offline, và dừng theo lựa chọn. Không yêu cầu background GPS.

Dữ liệu tài khoản thử: `test-A`, không có dữ liệu khách hàng, tất cả route fixtures đều tổng hợp.

### 29.2. Bước 1 — Xác minh thuật toán với tuyến ROUTE-F204-V1

| Mốc | Latitude | Longitude | `t` | Distance segment dự kiến |
| --- | ---: | ---: | ---: | ---: |
| P0 | 10.000000 | 106.000000 | 0s | Start |
| P1 | 10.000180 | 106.000000 | 15s | ~20,02m |
| P2 | 10.000360 | 106.000000 | 30s | ~20,02m |
| P3 | 10.000360 | 106.000180 | 45s | ~19,71m |

**Expected:** tổng ~59,75m, thời lượng 45s, tốc độ trung bình ~1,33m/s, hai segments Bắc và một segment Đông. Giữ permission/sensor ngoài phép thử: T1 chỉ inject bốn `GeoFix` với accuracy=5m, không cần Internet.

Một kết quả trả về “4 accepted; distance=59,7m” là **PASS về thuật toán** trong tolerance đã định. Nó **không chứng minh** iPhone hay Android ngoài trời sẽ giao đủ bốn fixes với accuracy 5m.

### 29.3. Bước 2 — T2 chạy trên Android Emulator và iOS Simulator

Android:

1. Import GPX hoặc chọn route từ Extended Controls, đảm bảo không repeat.
2. Cấp quyền While Using/Precise khi chức năng thực sự cần.
3. Bật feature route tracking, phát tuyến theo speed setting ghi trong TestRun.
4. Kiểm GPS callbacks, polyline, marker/camera follows, stale/gaps và app-private DB.
5. Thử lại với Approximate, location OFF, offline mạng, app background.

iOS:

1. Cấu hình GPX/scheme/test plan hoặc UI tests với `XCUILocation`.
2. Chạy app được điều khiển với When In Use/Full Accuracy.
3. Ghi nguồn/timestamps/accuracy và quan sát polyline/marker.
4. Thử reduced accuracy và pause/permission denied.
5. Không kỳ vọng Test Plan simulated location của **test bundle** tự thay vị trí app trong UI automation.

**Kết quả so sánh** nên xem thuật toán/UX chính xác trong những điều kiện hệ thống thực giao; không assert cố định “emulator phải trả đúng 4 callbacks trong 45s”.

### 29.4. Bước 3 — T3 đi một tuyến thực hợp pháp đã được định nghĩa

Đối với field test, chọn **một đoạn đường công cộng an toàn** có reference length/markers do nhóm kiểm thử xác định trước. Không dùng chính 4 tọa độ synthetic làm địa chỉ ngoài đời bắt buộc đi qua. Ví dụ **độc lập** với GPX:

~~~text
FIELD-A (illustrative only)
Reference walking course: approx 60m surveyed/test markers
Device: Android physical handset
Environment: open sky, foreground, user consent
Requested update interval: 5s (not guaranteed)
Observed fixes: 11 usable, 1 rejected poor-accuracy
Observed raw accepted-path distance: 62.3m
Observed max gap: 8.2s
Offline: true; route saved locally, sync pending
Permission: precise (for authorized test)
Result: app correct if field acceptance permits
        error, gaps, and battery budget observed
~~~

Đây là **số liệu giả định** để minh họa một mẫu báo cáo, không phải thử nghiệm đã thực hiện. Sai khác `62,3−60≈2,3m` (khoảng 3,8% so với mốc 60m) không tự chứng minh độ chính xác GNSS; reference length, điều kiện đo và sample density vẫn có uncertainty. Với một đường đi chỉ 60m, số fix ít và GPS noise có thể làm relative error rất lớn; cần thống kê nhiều lượt.

### 29.5. Bước 4 — Kiểm lỗi cụ thể

| Fault | Cách dựng lại | Expected |
| --- | --- | --- |
| P1/P2 bị đảo | T1 fixture F04 | Không tính speed âm/route reverse |
| GPS 5km trong 1s | T1 fixture F06 | Không cộng 5km |
| Mất 30s fixes | Fake clock/field tunnel gap | Mark GAP/DEGRADED |
| Location reduced accuracy | Settings Android/iOS | UI circle + manual fallback |
| Map tiles không tải | Tắt Internet | Không bỏ GPS data/draft |
| Logout A rồi B đăng nhập | Inject pending outbox | Không upload tuyến A dưới B |
| Server nhận mà ACK mất | Fake network failure | Retry idempotent |
| User rời route | Lifecycle transition | Stop subscription, giữ committed draft |

### 29.6. Tiêu chí kết thúc ca

- App không crash, không tạo `(0,0)` giả.
- Permission và lifecycle thay đổi làm state đúng.
- Distance logic PASS deterministic fixture.
- T2 nhận được simulated OS updates và UI phản ứng hợp lệ.
- T3 có báo cáo quality/battery/permission, không nhầm mô phỏng với thực nghiệm.
- Offline draft/route không mất khi restart trong điều kiện đã commit.
- Data A không lọt sang B khi chuyển account.
- Không khẳng định GPS chuẩn trắc địa hoặc geofence nhạy cảm chỉ từ demo emulator.

## 30. Fault injection có kế hoạch, không phá môi trường QA

Một lần thử chỉ nên thay **một điều kiện chính** để xác định lỗi:

~~~text
Base: ROUTE-F204-V1
State: foreground, precise, online, account test-A

Fault A: set permission DENIED before start
    Expected: no subscription, fallback

Fault B: insert 5km jump at t=16s
    Expected: reject outlier, quality flag

Fault C: stop location updates t=20..50s
    Expected: gap/paused, no invented samples

Fault D: offline t=25s
    Expected: local session valid, outbox pending

Fault E: logout A, login B before network ACK
    Expected: no A upload under B

Fault F: disable map tiles but keep location source
    Expected: route data remains valid; map error separate

Fault G: app background then return
    Expected: only allowed updates, segment status clear
~~~

### 30.1. Không chuyển lỗi giả sang sản phẩm thật

- Dùng fake provider/replay trong **test-only build**, không thêm debug controls vào Release.
- Mock FLP cleanup/tắt khi test kết thúc; không thay location của các app khác trên máy thật.
- Không dùng test GPX thực chứa địa chỉ cá nhân trong telemetry công khai.
- Không bật permission nền hoặc all-time tracking để “lấy thêm log”.
- Không can thiệp vào ứng dụng của người khác hoặc giả mạo vị trí để đạt lợi ích ngoài mục đích kiểm thử được phép.

### 30.2. Xác minh test không phụ thuộc thứ tự chạy

Một test route phải reset `sessionId`, fake clock, database fixtures, permission/mocks/scheme state và expected state trước khi chạy. Nếu TC01 chỉ pass sau TC02 vì hệ thống còn cached last location, đó là **test pollution**; cần xử lý state setup/teardown thay vì đổi thứ tự tests.

## 31. Anti-patterns và cách sửa

| Sai lầm | Tác động | Cách sửa |
| --- | --- | --- |
| Chỉ test một marker đứng yên trên simulator | Không biết distance/time/order đúng | Route replay nhiều keyframes + faults |
| Chỉ đi thử ngoài đời, không giữ trace/expected | Không tái lập lỗi | Synthetic fixture + sanitized recorded route |
| Dùng GPS thật trong unit tests | CI flaky, permission/hardware dependence | Inject location source + fake clock |
| Dùng `Thread.sleep(45s)` để kiểm route 45s | CI chậm, phụ thuộc scheduling | Virtual-time replay |
| Đảo lat/lon giữa GPX/GeoJSON/console | Điểm xuất hiện sai lục địa | Named fields + unit tests order |
| Bỏ tọa độ `(0,0)` theo heuristics mù | Chặn một vị trí địa lý hợp lệ | Dùng explicit missing/validity status |
| Tin 1Hz requested = một callback/giây | Fail giả hoặc che lỗi batching | Đo sample timestamps và actual rate |
| Dùng `Date.now` làm sample time trên Android | Sai age/speed khi clock nhảy | `elapsedRealtimeNanos` |
| So monotonic timestamps hai devices | Thứ tự vô nghĩa | Time synchronization/UTC anchor |
| Dùng last known fix cho “hiện tại” | Check-in sai địa điểm | Age/quality check, fresh fix |
| Bỏ qua `horizontalAccuracy` | Geofence false positive | Quality/uncertainty policy |
| Coi accuracy ≤10m là cam kết sai số ≤10m | Tin tưởng quá mức | Dùng mô hình sai số/validation |
| Cộng mọi GPS jitter khi đứng yên thành distance | Tăng quãng đường ảo | Stationary filtering/quality-aware |
| Nối gap 5 phút thành đoạn thẳng | Giả định đã đi qua đường đó | Gap/segment state |
| Chỉ dùng avg Hz, bỏ p95/max gaps | Che mất khoảng trống | Rate và interval distribution |
| Teleport được cộng vào route | Distance quá lớn | Speed outlier + contextual policy |
| Dùng threshold đi bộ cho xe | Loại hết dữ liệu hợp lệ | Mode-specific policy |
| GPX tool playback đổi tốc độ mà vẫn assert timestamps | Test false fail | Oracle theo fixture, integration tolerance |
| Tin test plan location luôn tác động UI app process | UI test vẫn vị trí cũ | XCUILocation/device-level simulation |
| Coi emulator mock là RF GNSS thật | Thiếu bug multipath/tunnels | Physical device field trials |
| Để mock mode FLP bật sau test | Ảnh hưởng nhiều ứng dụng | Test-only + cleanup/verification |
| Dùng `isMock` như chứng cứ chống gian lận tuyệt đối | False trust/security gap | Server-side policy/trust signals |
| Xin precise/background chỉ để test dễ | Privacy/policy không phù hợp | Minimal permission by feature |
| Map blank nghĩa GPS không có | Che lỗi tiles/network | Tách map tiles vs location state |
| Dùng snapped polyline thay raw evidence | Không truy vết sửa đường | Giữ source/processed distinction |
| Vẽ antimeridian như 359° kinh độ | Đường vòng trái đất | Wrap/split route properly |
| Dùng screenshot bản đồ làm ground truth distance | Sai tỉ lệ/projection | Geodesic/reference |
| Tài xế thao tác điện thoại khi test | Mất an toàn | Test passenger/observer only |
| Lưu GPX thật vào public repo | Lộ hành trình cá nhân | Synthetic/anonymized, TTL, access control |
| WorkManager background sync được coi là background GPS | Xin quyền dư, hoạt động thất thường | Upload prior data only |
| A logout, B upload route A | Cross-account leak | Account-scoped outbox + server auth |
| Server ACK bị mất, upload lặp route | Double count | Idempotency key |
| Đổi code/SDK mà không bump fixture/test run version | Không tái lập regression | Versioned manifests and fixtures |

## 32. Bài tập thực hành có đáp án tự đối chiếu

### Bài A — Lập tuyến chuẩn có thể phát lại

Với `ROUTE-F204-V1`, liệt kê chính xác bốn keyframes P0–P3, duration và các segment expected. Nếu chỉ phát 4 keyframes theo timestamp 0/15/30/45s, có thể assert nhận đúng 46 GPS callbacks trên emulator không? Giải thích.

### Bài B — Tính distance và velocity

Dựa vào tổng tuyến `59,75m` trong `45s`, tính average speed theo `m/s` và `km/h`. Chênh lệch nhỏ giữa Haversine và `CLLocation.distance(from:)` trong phép tính ~60m có thể cho qua nếu test dùng tolerance 1m hay không?

### Bài C — Kiểm longitude/latitude

Một nhóm dùng `geo fix 10.000000 106.000000` khi muốn P0. Hãy chỉ rõ vì sao sai, sửa command, và so thứ tự với `GeoJSON.coordinates`.

### Bài D — Một timestamp lặp

Route reducer nhận P0 tại `t=0`, P1 tại `t=15`, sau đó một P1 copy cũng tại `t=15`. Có thể tính `distance/Δt` cho cặp cuối không? Policy đúng nên làm gì?

### Bài E — Một teleport rõ ràng

Test fixture đưa hai fixes cách nhau 5.000m nhưng chỉ 1s. App đang ở walking mode với `maxPlausibleSpeedMps=7`. Suy ra tốc độ và expected decision. Có nên coi điểm sau “mãi mãi invalid” dù các fixes kế tiếp đều có chất lượng tốt?

### Bài F — Stationary GPS jitter

Người dùng đứng yên 2 phút, 20 fixes có vị trí biến động ±5m. Nếu cộng tổng distance của mọi fix, app báo người dùng đã đi 80m. Hãy đề xuất ít nhất ba biện pháp không tạo quãng đường ảo, và vì sao chỉ giảm tần suất GPS không tự giải quyết.

### Bài G — Cached location

User bấm `Gắn vị trí hiện tại` lúc 10:12, `getLastLocation` trả fix từ 10:00 với accuracy=10m. Coi vị trí đó đã đủ chính xác cho check-in 25m không? Hãy phân biệt accuracy và age, đề xuất next step.

### Bài H — Batching/out-of-order

`LocationResult.locations` trả ba fixes có timestamp 10, 15 và 12 giây. Ghi thứ tự xử lý, policy sort/drop nếu app đã xử lý fix 15 từ callback trước, và vì sao không dùng callback arrival time để tính vận tốc.

### Bài I — Location source abstraction

Thiết kế tối thiểu `LocationSource` với events `Fix/PermissionChanged/Unavailable/Paused` và fake clock. Đưa một ví dụ test nhận `NoFix` sau 10 giây mà không sử dụng `sleep(10000)`.

### Bài J — Emulator GPX/KML

Mô tả quy trình chạy P0–P3 bằng Android Emulator Extended Controls và cách kiểm app đã nhận route. Nêu ít nhất ba yếu tố làm số callbacks khác số waypoints trong file.

### Bài K — FLP mock mode

Một instrumentation test bật `setMockMode(true)`, gọi `setMockLocation` rồi crash trước khi tắt mock mode. Hậu quả là gì, và làm thế nào cải thiện test cleanup? Test này có được thực hiện trên máy cá nhân đang dùng ứng dụng bản đồ/đặt xe không?

### Bài L — Android approximate location

App yêu cầu precise nhưng user trên Android 12+ chỉ cấp approximate. Với feature ghi địa điểm một lần, app nên cho phép thao tác nào? Có nên ép user cấp precise để mở màn hình viết phiếu không?

### Bài M — iOS Xcode simulated location

Phân biệt **Run scheme location**, **Simulated Location trong Test Plan**, và `XCUIDevice.shared.location` trong UI automation. Nếu Test Plan đã set GPX nhưng app chạy ở UI test process khác không nhận route, điều gì cần sửa?

### Bài N — iOS Core Location policy

Developer đặt `desiredAccuracy=kCLLocationAccuracyBest` nhưng user chỉ cấp reduced accuracy. Có thể tự bảo đảm GPS 5m không? `distanceFilter=5m` có nghĩa OS sẽ gửi fix mỗi 5 giây không?

### Bài O — Geofence có sai số

Vùng tròn bán kính `25m` có ba fix:

- A: `d=5m, accuracy=3m`.
- B: `d=20m, accuracy=15m`.
- C: `d=40m, accuracy=5m`.

Dùng quy tắc khoảng sai số `d+a<r` và `d−a>r` phân loại inside/outside/uncertain. Có được coi classification là bằng chứng gian lận hoặc bảo đảm pháp lý không?

### Bài P — GPS vs tiles

Phone vẫn có vị trí GNSS hợp lệ khi user tắt Internet, nhưng màn hình MapKit/Google Maps không hiện tiles. Có nên chuyển `GPS_UNAVAILABLE` và xóa route không? Đề xuất UI/fallback và outbox state.

### Bài Q — Field test đo sai số

Một tuyến kiểm thử thực dài gần `60m` theo mốc reference đã được phê duyệt, app ước lượng `62,3m`. Tính sai khác tuyệt đối và tỷ lệ phần trăm. Tại sao không thể khẳng định “GPS sai chính xác 3,8% trên mọi máy” chỉ từ số này?

### Bài R — Bearing và heading

User đứng tại một điểm, xoay điện thoại từ Bắc sang Đông nhưng không đi bộ. `CLLocation.course` hoặc `Location.bearing` có nhất thiết thay đổi như `CLHeading`/magnetometer không? Khi vẽ mũi tên di chuyển nên dùng đại lượng nào và xử lý khi speed thấp?

### Bài S — Logout A/login B

Outbox chứa route của tài khoản A cho F-204, chưa được server ACK. Khi user login B và mạng online, worker cố upload. Liệt kê những checks về `accountId/tenantId/sessionEpoch/operationId` và backend authorization cần có.

### Bài T — Segment gap

User đi 15s, app background 30s không có GPS, sau đó user tiếp tục 15s. Có được tính khoảng cách thẳng từ điểm trước gap tới điểm sau gap là toàn bộ đường người dùng đã đi không? Report/UI phải nêu gì?

### Bài U — Test matrix đa nền tảng

Chọn 12 tests bao phủ tuyến synthetic bình thường, stale/duplicate/outlier, permission, approximate/reduced, offline, background, antimeridian, map tiles, battery, account và field multipath. Gán mỗi test vào T1/T2/T3 và giải thích một test bắt buộc có thiết bị thật.

### Bài V — Data minimization

Product chỉ cần biết “nhân viên đã gắn địa điểm khảo sát” nhưng developer dự kiến thu toàn bộ tuyến liên tục 8 giờ, gửi mỗi fix cho analytics. Hãy thiết kế lại scope quyền, loại dữ liệu, tần suất, retention, bên nhận và trường hợp không có GPS.

### Bài W — API route realtime có kết quả sai

Một test UI chạy Xcode với `XCUIDevice.shared.location` đặt P0, nhưng bản đồ chỉ hiển thị P0 dù test đã đặt P1. Nêu ít nhất năm nguyên nhân không nhất thiết do Xcode (app không subscribe, filter distance, permission, UI state, stale age, mock timestamps…) và cách debug theo tầng.

### Bài X — Acceptance chất lượng

Chọn hai use case **gắn vị trí một lần** và **theo dõi người đi bộ 45s**; viết các ngưỡng/điều kiện chất lượng **khác nhau** về age, accuracy, max gap, outlier và lỗi cho phép. Đừng coi các ngưỡng trong bài là tiêu chuẩn bắt buộc cho sản phẩm thật.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

- **A:** P0(10.000000,106.000000,t0), P1(10.000180,106.000000,t15), P2(10.000360,106.000000,t30), P3(10.000360,106.000180,t45); khoảng 20,02m + 20,02m + 19,71m. Không khẳng định đúng 46 callbacks: OS/simulator có thể nội suy, batch hoặc bỏ fixes.
- **B:** `59,75/45≈1,3278m/s≈4,78km/h`. Có thể pass tolerance 1m khi cùng mô hình học tập; phải xác nhận source/reference trước.
- **C:** `geo fix` yêu cầu longitude trước latitude: `geo fix 106.000000 10.000000`. GeoJSON cũng `[lon,lat]`, còn Android `Location`/iOS `CLLocationCoordinate2D` có hai named fields.
- **D:** `Δt=0` → không chia; reject `OUT_OF_ORDER/DUPLICATE`, không cộng distance hay update last trusted fix.
- **E:** `5.000m/s`, vượt max 7 m/s; đánh outlier, không cộng teleport. Các fixes tiếp theo có thể được đánh segment mới/recovery theo chính sách, không chặn vĩnh viễn.
- **F:** Check accuracy/uncertainty, speed/threshold/hysteresis, stationary detection, smoothing/segments và không cộng mỗi jitter; giảm Hz không làm GPS không nhiễu.
- **G:** Accuracy tốt không cứu được fix **12 phút tuổi**. Xin current fix mới với timeout, hoặc manual pin, không coi cached point là current.
- **H:** Xử lý theo sample time, sort trong bounded batch khi phù hợp; nếu fix 15 đã commit, fix 12 về sau phải reject/handle out-of-order, không chèn ngược track một cách im lặng.
- **I:** Inject fake clock, emit P0 ở `t=0`, advance tới 11s mà không có fix → event STALE/TIMEOUT; CI không chờ 11s thật.
- **J:** Extended Controls → Location → Routes/Load GPX/KML → Play route → observe app telemetry; số callbacks bị ảnh hưởng request interval, batching, accuracy/privacy mode, OS/provider scheduling, playback speed.
- **K:** Mock mode có thể ảnh hưởng toàn FLP và các apps khác. Dùng test-only AVD/device, cleanup trong `finally` với scope không hủy, verify mock mode off, reset device; không dùng trên thiết bị cá nhân đang đi lại.
- **L:** Show approximate point/accuracy circle hoặc manual selection; không ép precise cho core editing. Nếu feature thật đòi precise thì nêu lý do và fallback khi user không cấp.
- **M:** Run scheme áp simulated location trong phiên debug; Test Plan configuration có thể chỉ tác động test bundle; UI tests cần `XCUILocation`/device-level simulation đúng toolchain.
- **N:** Không; reduced accuracy vẫn giới hạn độ chính xác. `distanceFilter=5m` là ngưỡng distance thay đổi để OS cân nhắc update, không phải “5 giây”.
- **O:** A inside (`5+3=8<25`); B uncertain (`20±15` cắt biên); C outside (`40−5=35>25`). Không phải bảo đảm pháp lý hay anti-fraud.
- **P:** Đây là MAP_TILES_UNAVAILABLE, không phải GPS_UNAVAILABLE. Giữ fix/route local, UI message/coordinates, outbox pending khi offline.
- **Q:** Sai khác `2,3m` và `2,3/60≈3,83%`. Chỉ một lần đo, reference và môi trường có uncertainty; cần nhiều runs/devices.
- **R:** Course/bearing mô tả hướng di chuyển, không bắt buộc đổi khi xoay thân máy đứng yên. Đừng dùng course khi speed rất thấp; heading chỉ khi UX cần hướng thân máy.
- **S:** Outbox gắn owner A, account/tenant/session epoch, idempotency operation ID; worker chỉ dùng authorized token A và server verify mỗi request, B không được nhận A data.
- **T:** Đánh `GAP/PAUSED` và tách segments; đường nối thẳng chỉ là đường hình học giữa hai fixes, không phải quãng đường đã quan sát.
- **U:** T1 cho geometry/age/outlier/account, T2 cho OS permission/simulator/map, T3 cho multipath/energy/GNSS thực. Ít nhất TC23 field multipath và TTFF thật cần thiết bị.
- **V:** Chỉ lấy một fix khi user bấm hoặc manual pin, không raw track 8h; retention theo phiếu, không gửi analytics không cần thiết, có xóa/consent và ownership.
- **W:** Kiểm OS test process, app permission, active updates, stale fix, accuracy gate, distance filter, map binding, cache và XCTest timing; debug source→reducer→UI thay vì đổ lỗi GPX.
- **X:** Check-in có thể cần freshness/accuracy tại thời điểm thao tác; walking track cần max gaps, tốc độ hợp lý, timestamp monotonic/segment rules. Ngưỡng cụ thể phải được product/QA phê duyệt từ dữ liệu thực.

</details>

## 33. Checklist thực hành và release

**Đầu vào và oracle**

- [ ] Mỗi feature có contract mục đích: one-shot, track, map display hay geofence.
- [ ] Có route fixture versioned (WGS84, units, relative time, expected output).
- [ ] Không đảo lat/lon giữa GPX, GeoJSON, emulator console và Android/iOS API.
- [ ] Có baseline tuyến bình thường và các fixture stale/duplicate/outlier/gap/approximate.
- [ ] Distance, speed, bearing tính từ timestamp/source đúng và có numerical tolerance.
- [ ] Có route sample ở antimeridian và test vẽ polyline không vòng thế giới.
- [ ] Tách raw source, cleaned track, snapped path và map overlay.

**Deterministic test**

- [ ] LocationSource được inject, test không phụ thuộc GPS permission.
- [ ] Timeout dùng fake clock; không `sleep` thật trong unit tests.
- [ ] Test `Δt=0`, out-of-order, NaN/invalid coordinates và stale fix.
- [ ] Test stationary jitter và teleport theo mode phù hợp.
- [ ] Có quality state cho insufficient accuracy và route GAP.
- [ ] Test account switch/operation ID và offline retry idempotent.

**Android**

- [ ] Emulator Extended Controls Routes/GPX/KML được chạy với speed/version ghi rõ.
- [ ] `geo fix` sử dụng **longitude latitude**, không đảo.
- [ ] Đã tách `getCurrentLocation`, `getLastLocation`, `requestLocationUpdates` theo use case.
- [ ] Đọc `elapsedRealtimeNanos`/accuracy/hasSpeed, không lấy callback arrival làm sample time.
- [ ] Xử lý multiple fixes trong `LocationResult` và remove updates đúng lifecycle.
- [ ] Android 12+ approximate vs precise và permission revoked được test.
- [ ] Không xin background location chỉ để chạy một ca replay.
- [ ] FLP mock mode chỉ dùng AVD/test device, cleanup verified và không ship Release.
- [ ] Foreground service/geofence/background policies được thử riêng nếu feature đòi hỏi.

**iOS**

- [ ] GPX được cấu hình trong Xcode Scheme/Simulator/Test Plan đúng test target.
- [ ] Test Plan simulated location không bị hiểu nhầm tự tác động UI app process.
- [ ] XCUITest `XCUIDevice.shared.location` được dùng đúng API/availability khi cần.
- [ ] `CLLocationManager` chỉ start sau user action và stop đúng scene/session.
- [ ] Test `notDetermined/denied/restricted/reducedAccuracy/authorized`.
- [ ] `horizontalAccuracy`/timestamp/distanceFilter được hiểu đúng semantics.
- [ ] Không yêu cầu Always/location background modes vô cớ.
- [ ] Geofence/region events được thử thực tế, không giả định exact timing.
- [ ] Không suy vị trí từ course/heading khi đứng yên.

**Thiết bị thực và hiệu năng**

- [ ] Có kế hoạch thử an toàn; người lái xe không thao tác điện thoại.
- [ ] Test uses synthetic/consented location data; không thu vị trí người khác.
- [ ] Có FIELD-A open-sky và FIELD-B signal-challenged nếu phù hợp.
- [ ] Ghi app build, OS, device, accuracy, time-to-first-fix, gap, outlier, battery.
- [ ] So expected/observed với reference uncertainty, không lấy một phone làm chuẩn tuyệt đối.
- [ ] Test offline/roaming/maps tiles unavailable độc lập với GPS.
- [ ] Test app pause/lock/restart, permission changed, low power/thermal.
- [ ] Có field evidence theo nhiều lượt, không kết luận từ một test đẹp.

**Dữ liệu, quyền riêng tư và phát hành**

- [ ] Route/draft local được commit bền vững trước báo “Đã lưu”.
- [ ] Sync đúng account/tenant với operation ID idempotent.
- [ ] Data của A không hiển thị/gửi dưới B sau logout.
- [ ] TTL/retention/delete policy cho raw route, logs, exports, backup được duyệt.
- [ ] Không phát lại GPX cá nhân trên thiết bị/sản phẩm không có phép.
- [ ] Không hứa độ chính xác GPS hoặc bảo đảm chống gian lận ngoài bằng chứng.
- [ ] Store/privacy declarations phản ánh location data và SDK recipients thật.
- [ ] Fixture/algorithm/device test report được versioned và có owner review.

## 34. Tổng kết

- **Một tuyến mô phỏng không thay được thiết bị di chuyển thật, và một chuyến đi thật không thay được deterministic replay.** Mỗi tầng có loại lỗi và giới hạn riêng.
- **Xác định oracle ngay từ đầu:** WGS84, thứ tự lat/lon, units, timestamp, expected segment distances, quality rules và tolerance.
- **Android Emulator** có Routes và GPX/KML; console `geo fix` dùng thứ tự **longitude latitude**. FLP mock mode chỉ dùng trong môi trường được phép và phải cleanup.
- **Xcode/Simulator** dùng GPX và simulated location; **Test Plan test bundle và UI app là hai tiến trình** nên XCUITest cần cơ chế simulated location phù hợp.
- **Android Fused Location Provider** có getLast/current/updates phục vụ mục đích khác nhau; `elapsedRealtimeNanos` giúp kiểm age và thứ tự. **iOS Core Location** có desiredAccuracy/distanceFilter/authorization không đảm bảo exact cadence/precision.
- **Dữ liệu vị trí có độ không chắc chắn**, ngay cả khi OS cho precise: GPS jitter, multipath, cached fixes, permission reduced, đi vào vùng che khuất và background đều ảnh hưởng.
- **Không biến vị trí không xác định thành `(0,0)` hoặc tọa độ cũ thành vị trí hiện tại.** Quality state phải minh bạch và có đường chọn ghim thủ công.
- **Tính distance/speed đúng phải xét timestamp, accuracy và mode di chuyển**; đừng cộng teleport, gap, jitter hoặc out-of-order như tuyến thật.
- **Map tiles, polyline, snapping và GPS là các layer riêng**; map blank khi offline không có nghĩa location unavailable.
- **Geofence entry/exit phụ thuộc chất lượng GPS và OS delivery**; một bán kính nhỏ không đủ để xác nhận hiện diện khi uncertainty lớn.
- **Field test cần an toàn, quyền riêng tư và số liệu**, gồm TTFF, accuracy, gaps, outlier, battery và dữ liệu đối chiếu có uncertainty.
- **Offline-first và account isolation** đảm bảo route của A không bị upload dưới B, không mất khi mạng chập chờn, và chỉ báo `SYNCED` sau server ACK.
- **Đầu ra kiểm thử tốt là bộ fixture + test logs + báo cáo PASS/DEGRADED/FAIL có căn cứ** chứ không chỉ screenshot chấm xanh của GPS.

Một chức năng vị trí đáng tin là chức năng **biết lúc nào vị trí đủ tốt để dùng, lúc nào cần cho người dùng chọn cách khác và bằng chứng nào chứng minh nó vận hành đúng trên thiết bị thật**.

## Tài liệu tham khảo chính thức

- Android Developers — [Extended controls, settings, and help: Location and Routes](https://developer.android.com/studio/run/emulator-extended-controls).
- Android Developers — [Send emulator console commands: geo fix](https://developer.android.com/studio/run/emulator-console).
- Android Developers — [Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
- Android Developers — [Request background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background).
- Android Developers — [Get the last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current).
- Android Developers — [Request location updates](https://developer.android.com/develop/sensors-and-location/location/request-updates).
- Android Developers — [Location API reference](https://developer.android.com/reference/android/location/Location).
- Android Developers — [LocationManager API reference](https://developer.android.com/reference/android/location/LocationManager).
- Android Developers — [Geofencing](https://developer.android.com/develop/sensors-and-location/location/geofencing).
- Android Developers — [WorkManager persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Offline-first app architecture](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Google for Developers — [FusedLocationProviderClient reference: mock mode](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient).
- Google for Developers — [Maps SDK for Android](https://developers.google.com/maps/documentation/android-sdk/overview).
- Apple Developer — [Simulating location in tests](https://developer.apple.com/documentation/xcode/simulating-location-in-tests).
- Apple Developer — [Customizing build schemes for a project](https://developer.apple.com/documentation/xcode/customizing-the-build-schemes-for-a-project).
- Apple Developer — [Core Location](https://developer.apple.com/documentation/corelocation).
- Apple Developer — [CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager).
- Apple Developer — [CLLocation](https://developer.apple.com/documentation/corelocation/cllocation).
- Apple Developer — [CLLocationCoordinate2D](https://developer.apple.com/documentation/corelocation/cllocationcoordinate2d).
- Apple Developer — [CLLocationManager.desiredAccuracy](https://developer.apple.com/documentation/corelocation/cllocationmanager/desiredaccuracy).
- Apple Developer — [CLLocationManager.distanceFilter](https://developer.apple.com/documentation/corelocation/cllocationmanager/distancefilter).
- Apple Developer — [CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization).
- Apple Developer — [CLLocationSourceInformation.isSimulatedBySoftware](https://developer.apple.com/documentation/corelocation/cllocationsourceinformation/issimulatedbysoftware).
- Apple Developer — [MapKit](https://developer.apple.com/documentation/mapkit).
- Apple Developer — [MKPolyline](https://developer.apple.com/documentation/mapkit/mkpolyline).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [XCUILocation](https://developer.apple.com/documentation/xctest/xcuilocation).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
- Apple Developer — [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/).
- IETF RFC Editor — [RFC 7946: The GeoJSON Format](https://www.rfc-editor.org/rfc/rfc7946).
- Topografix — [GPX: GPS Exchange Format](https://www.topografix.com/gpx.asp).
- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
