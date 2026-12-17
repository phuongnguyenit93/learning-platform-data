# Tích hợp bản đồ, marker và lớp dữ liệu vị trí

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **bản đồ nền**, **camera/viewport**, **marker**, **annotation**, **polyline/polygon/circle**, **tile layer** và **nguồn dữ liệu vị trí**.
- Tích hợp SDK native: **Google Maps SDK for Android qua Maps Compose** và **MapKit cho SwiftUI/iOS**, đồng thời biết khi nào cần View-based APIs hoặc giải pháp khác.
- Thiết kế mô hình **ID ổn định, tọa độ có kiểm chứng, lớp dữ liệu có nguồn gốc và quyền truy cập**, tách Map UI khỏi Repository.
- Hiểu hệ tọa độ **WGS84 (latitude/longitude)**, thứ tự tọa độ trong **GeoJSON**, giới hạn phép chiếu **Web Mercator**, đường kinh tuyến 180° và tác động đến viewport/bounding box.
- Tạo, cập nhật và chọn marker; hiển thị **nhiều lớp** trạng thái thiết bị, tuyến khảo sát, vùng cảnh báo và **vòng độ chính xác vị trí** theo ý nghĩa dữ liệu.
- Tải dữ liệu theo viewport, tránh truy vấn lặp khi kéo/zoom, xử lý **request cạnh tranh và kết quả cũ**, cache và pagination.
- Xin **quyền vị trí đúng thời điểm**, hỗ trợ **approximate/reduced accuracy**, dữ liệu cũ, vị trí không có sẵn và chế độ **xem bản đồ không cần GPS**.
- Đảm bảo riêng tư, API key restrictions, quyền truy cập geodata theo tài khoản, chính sách bản đồ/tiles và trải nghiệm offline.
- Lập **ma trận kiểm thử** cho tọa độ, marker, layer, lifecycle, quyền, hiệu năng và khả năng tiếp cận.

## 1. Tình huống xuyên suốt: bản đồ kiểm tra thiết bị

Trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**, đội phát triển một ứng dụng native Android/iOS để kỹ thuật viên quản lý phiếu kiểm tra. Sản phẩm có **bản đồ hiện trường**: người dùng xem trạm/thiết bị, mở phiếu từ marker, bật các lớp dữ liệu, và chỉ khi nhấn **“Vị trí của tôi”** mới đề nghị OS cung cấp tọa độ thiết bị.

Các dữ kiện dưới đây đều **giả định phục vụ bài học**, không phải vị trí thực của người dùng hoặc bản đồ chính xác của một cơ sở ngoài đời.

| ID thiết bị | Tên hiển thị | Latitude | Longitude | Trạng thái |
| --- | --- | ---: | ---: | --- |
| EQ-204 | Bơm số 204 | 10.0000 | 106.0000 | Cần kiểm tra |
| EQ-310 | Tủ điện 310 | 10.0060 | 106.0080 | Bình thường |
| EQ-502 | Van 502 | 9.9960 | 106.0130 | Đang bảo trì |
| EQ-710 | Cảm biến 710 | 10.0120 | 106.0050 | Cảnh báo |

Ứng dụng có thêm:

- **Lớp “Thiết bị”**: marker theo trạng thái.
- **Lớp “Tuyến khảo sát”**: polyline nối các điểm của một lịch trình do người dùng chọn, không phải chức năng tự động dẫn đường.
- **Lớp “Vùng kiểm soát”**: polygon mô tả khu vực nội bộ từ backend.
- **Lớp “Vị trí của tôi”**: biểu tượng và vòng sai số khi OS cung cấp dữ liệu đủ mới.
- **Bộ lọc**: chỉ xem thiết bị cảnh báo hoặc các thiết bị thuộc phiếu được phân công.
- **Offline**: có thể xem dữ liệu địa điểm app đã lưu hợp lệ khi không có mạng; bản đồ nền có thể không tải được nếu nhà cung cấp không cho cache/offline.

### 1.1. Những màn hình cần xây

~~~text
Danh sách thiết bị  <---- chọn ID ---->  Bản đồ
       |                                  |
       v                                  v
Chi tiết thiết bị / phiếu <---- marker selection
       |
       v
Lưu/chỉnh sửa phiếu trên Android/iOS
~~~

**Bản đồ không phải nguồn sự thật của thiết bị.** Thiết bị EQ-204 có ID, trạng thái và quyền truy cập ở lớp domain/repository; marker chỉ là một cách hiển thị và chọn nó.

### 1.2. Tiêu chí nghiệm thu cơ bản

1. Bản đồ hiện **bốn marker đúng vị trí** từ dữ liệu fixture, kể cả khi chưa cấp quyền vị trí.
2. Chạm marker EQ-204 mở đúng chi tiết EQ-204; không suy ID từ index danh sách hoặc từ tên hiển thị.
3. Bật/tắt lớp “Tuyến khảo sát” không làm mất lựa chọn marker và không tự đưa camera về điểm khởi đầu.
4. User pan/zoom bản đồ thì app không liên tục giật camera về vị trí cũ.
5. Các sự kiện “GPS bị từ chối”, “tọa độ quá cũ” và “bản đồ nền mất mạng” có thông báo/fallback khác nhau.
6. Nếu backend trả điểm không hợp lệ hoặc user không có quyền xem, app không vẽ/không rò vị trí đó.
7. Sau process death, app khôi phục **filter/selectedID/map region** hợp lý nhưng vẫn kiểm tra lại dữ liệu và quyền OS.

## 2. Bản đồ nền không đồng nghĩa dữ liệu nghiệp vụ

### 2.1. Sáu thành phần chính

| Thành phần | Công dụng | Ai sở hữu? |
| --- | --- | --- |
| **Basemap** | Đường, địa danh, nền vệ tinh hoặc bản đồ vector | Nhà cung cấp bản đồ/tiles theo điều khoản |
| **Camera/viewport** | Vùng, độ zoom, hướng, góc nghiêng đang hiển thị | Trạng thái UI |
| **Markers/annotations** | Một hoặc nhiều đối tượng có tọa độ | Dữ liệu domain + renderer |
| **Geometries/overlays** | Đường, vùng, vòng tròn, ảnh phủ, tiles bổ sung | Repository/data layer theo feature |
| **Location fix** | Vị trí do thiết bị/OS ước lượng kèm độ chính xác, thời gian | Android Location/Core Location |
| **Map interaction** | Nhấn marker, pan, zoom, chọn lớp, nút “Tôi đang ở đâu” | UI state + domain navigation |

**Lỗi thiết kế thường gặp:** đưa toàn bộ vị trí thiết bị, quyền GPS, trạng thái mạng và logic upload vào một `MapView` hoặc `Composable`. Điều này khiến việc kiểm thử, khôi phục trạng thái và thay SDK khó khăn.

### 2.2. “Lớp” có nhiều nghĩa

- **Visual layer**: nhóm phần tử trên bản đồ, như “marker cảnh báo”, “tuyến khảo sát”, “vùng hạn chế”.
- **Data layer**: tập dữ liệu với schema, nguồn, version, filter, quyền truy cập và cách tải.
- **Rendering layer**: cơ chế SDK cụ thể như `Marker`, `Polygon`, `Polyline`, `TileOverlay` hoặc MapKit overlays.
- **Business layer**: domain entities và policies quyết định dữ liệu nào được nhìn thấy.

Một visual layer có thể lấy từ nhiều data sources; một data source có thể tạo nhiều visual layers (marker, label, đường).

### 2.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart TB
    API["Backend có kiểm soát quyền"] --> REPO["LocationFeatureRepository"]
    DB[("Local cache / persistent DB")] <--> REPO
    FILTER["Filter + selected IDs"] --> VM["Map ViewModel / state owner"]
    REPO --> VM
    LOC["OS Location adapter<br/>chỉ chạy khi user yêu cầu"] --> VM
    VIEW["Camera viewport / zoom / layer toggles"] --> VM
    VM --> RENDER["Platform map renderer"]
    RENDER --> AND["Android Google Maps Compose"]
    RENDER --> IOS["iOS SwiftUI MapKit"]
    RENDER --> EVENTS["Tap/select/pan/zoom"]
    EVENTS --> VM
    VM --> NAV["Navigation by stable equipment ID"]
~~~

Không nối thẳng SDK map với database để SDK tự quyết định toàn bộ quyền nhìn thấy/đồng bộ. **Repository phải xác minh scope dữ liệu theo tài khoản**, còn UI chỉ render những features đã được policy cho phép.

## 3. Tọa độ địa lý: thứ tự, phạm vi, hệ quy chiếu

### 3.1. Latitude và longitude là hai giá trị khác nhau

Ví dụ điểm giả định:

~~~text
latitude  = 10.0000   // độ vĩ
longitude = 106.0000  // độ kinh
~~~

Tọa độ địa lý theo **WGS84 latitude/longitude** thường dùng đơn vị **độ thập phân**. Phạm vi toán học:

- Latitude: từ -90° đến +90°.
- Longitude: thông thường -180° đến +180°; kinh độ ±180° biểu thị cùng kinh tuyến nếu không giữ thông tin đường quấn.
- Không dùng `0.0` làm dấu “không có vị trí”: (0°, 0°) là tọa độ hợp lệ.
- Giá trị `NaN`/`Infinity`/ngoài miền phải bị từ chối hoặc chuẩn hóa theo policy rõ ràng.

### 3.2. Hai chuẩn API có thứ tự khác nhau

| API/format | Thứ tự | Ví dụ |
| --- | --- | --- |
| Google Maps Android `LatLng` | latitude, longitude | `LatLng(10.0, 106.0)` |
| MapKit `CLLocationCoordinate2D` | latitude, longitude | `CLLocationCoordinate2D(latitude: 10.0, longitude: 106.0)` |
| GeoJSON `coordinates` | **longitude, latitude** | `[106.0, 10.0]` |
| Bbox phổ biến | west, south, east, north | `[105.99, 9.99, 106.02, 10.02]` |

Không gán một mảng `[10.0, 106.0]` cho GeoJSON rồi mong điểm hiển thị đúng. Định nghĩa field named giúp tránh lỗi:

~~~kotlin
data class GeoPoint(
    val latitude: Double,
    val longitude: Double
) {
    init {
        require(latitude.isFinite() && longitude.isFinite())
        require(latitude in -90.0..90.0)
        require(longitude in -180.0..180.0)
    }
}
~~~

**Không quên kiểm khi deserialize:** một số SDK tự clamp/wrap LatLng; domain không nên dựa vào hành vi đó để âm thầm sửa nguồn sai.

### 3.3. GeoJSON point đúng format

~~~json
{
  "type": "Feature",
  "id": "EQ-204",
  "geometry": {
    "type": "Point",
    "coordinates": [106.0, 10.0]
  },
  "properties": {
    "title": "Bơm số 204",
    "status": "needs_inspection"
  }
}
~~~

Trong GeoJSON, cặp `coordinates` phải theo **longitude trước, latitude sau**. `properties` là business data có thể thay đổi; `id` là định danh ổn định cho selection và diffing. Không tự suy ID từ thứ tự mảng khi cập nhật.

### 3.4. Web Mercator và giới hạn khi hiển thị

Nhiều bản đồ nền trực tuyến dùng **Web Mercator**, một phép chiếu không thể hiển thị hai cực. Phần lớn tile/rendering systems giới hạn vùng vĩ độ khoảng **±85,0511°**. Dữ liệu WGS84 **có thể** chứa vĩ độ lớn hơn giới hạn này; đừng tự xóa dữ liệu địa lý hợp lệ chỉ vì tile map không render được, hãy xử lý capability hoặc thông báo rõ.

Phép chiếu cũng làm méo khoảng cách/diện tích ở vĩ độ cao. **Không tính khoảng cách thực chỉ bằng độ dài pixel trên bản đồ hoặc trừ trực tiếp longitude rồi nhân một hằng số toàn cầu**.

### 3.5. Đường kinh tuyến 180° (antimeridian)

Một viewport có thể đi từ 170°E qua ±180° đến 170°W. Trong biểu diễn bbox, thường:

~~~text
west = 170
east = -170
~~~

Điều này **không nhất thiết là bbox vô hiệu**. Có thể hiểu nó gồm hai khoảng kinh độ:

~~~text
lon ∈ [170, 180] OR lon ∈ [-180, -170]
~~~

Backend và client phải có **cùng hợp đồng** khi bbox cắt antimeridian; có thể chia thành hai request/bbox để truy vấn. Không viết điều kiện `west <= longitude && longitude <= east` cho mọi trường hợp.

## 4. Thiết kế schema dùng chung cho Android và iOS

### 4.1. Điểm thiết bị có identity ổn định

~~~json
{
  "id": "EQ-204",
  "title": "Bơm số 204",
  "position": {
    "latitude": 10.0,
    "longitude": 106.0
  },
  "status": "needs_inspection",
  "updatedAt": "2026-12-15T09:00:00Z",
  "version": 7,
  "visibilityScope": "assigned-team"
}
~~~

**Ý nghĩa các field:**

- `id`: khóa domain ổn định, không dựa vào vị trí hoặc nhãn.
- `position`: điểm WGS84 đã validate, không phải x/y màn hình.
- `status`: enum đã cho phép, quyết định icon/color/label.
- `updatedAt`: thời điểm data record thay đổi, **khác** thời điểm location sensor đo được.
- `version`: hỗ trợ diff/caching/conflict.
- `visibilityScope`: gợi ý chính sách; **backend vẫn phải xác thực quyền**, không tin một field client tự khai.

### 4.2. Tách điểm thiết bị và vị trí người dùng

Thiết bị EQ-204 có tọa độ được quản trị từ backend. **Vị trí của kỹ thuật viên** là một `LocationFix` có thể hết hạn và sai số:

~~~text
LocationFix
  latitude, longitude
  horizontalAccuracyMeters
  capturedAtUtc
  receivedAtMonotonic
  provider/quality (nếu có)
  isSynthetic: true/false
~~~

Không ghi đè `position` của EQ-204 bằng GPS người dùng trừ khi user thực hiện **hành động cập nhật vị trí thiết bị** có kiểm tra và quyền phù hợp.

### 4.3. Mô hình lớp dữ liệu và hình học

~~~text
MapLayer
  layerId: "equipment" | "inspection_route" | "restricted_zone"
  kind: markers | line | polygon | circle | tiles
  visible: Boolean
  zOrder: Int
  filter: state / team / time-range
  source: local-cache / remote-API / selected-route
  refreshPolicy: on-demand / viewport / fixed-interval
  lastLoadedAt: optional
~~~

Hình học (geometry) nên có kiểu rõ: `Point`, `LineString`, `Polygon`, `MultiPolygon`, `Circle(center,radiusMeters)`. Không coi một `List<GeoPoint>` bất kỳ là polygon hợp lệ khi số đỉnh, độ khép kín và self-intersection chưa được xử lý.

### 4.4. Các bất biến cốt lõi

1. **I1:** Marker có ID domain ổn định và tọa độ hợp lệ.
2. **I2:** UI không phát tán dữ liệu vị trí chưa được backend cho phép.
3. **I3:** Tap marker trả về ID, không tự suy từ label hay index.
4. **I4:** Thay filter/layer không tự xóa selectedID nếu feature còn tồn tại và hợp lệ; nếu đã bị loại, có UX rõ.
5. **I5:** Không tự động đưa camera về trung tâm khi mỗi lần UI recomposition hoặc state update.
6. **I6:** LocationFix được kiểm freshness/accuracy trước khi dùng như “vị trí hiện tại”.
7. **I7:** Bản đồ vẫn cho khám phá địa điểm khi user từ chối GPS nếu use case không cần GPS.
8. **I8:** Kết quả API load viewport cũ không ghi đè viewport mới.
9. **I9:** Offline cache có timestamp/nguồn và không giả làm dữ liệu trực tuyến mới nhất.
10. **I10:** Các lớp có URL/tiles được dùng theo điều khoản nhà cung cấp và với attribution đầy đủ.

## 5. Chọn nền tảng bản đồ và thiết kế ranh giới thay thế

### 5.1. Các lựa chọn thường gặp

| Nền tảng | SDK phổ biến | Phù hợp |
| --- | --- | --- |
| Android native | **Google Maps SDK for Android** + **Maps Compose** | App Jetpack Compose dùng Google Maps; có billing/API key và policy |
| iOS native | **MapKit / MapKit for SwiftUI** | Tích hợp Apple Maps trên Apple platforms |
| Android/iOS hoặc bản đồ tùy biến | **MapLibre/engine khác** với nguồn tiles được phép | Custom styles/vector tiles/offline theo license và nhà cung cấp |
| Chỉ cần thông tin địa lý đơn giản | Static image/list/địa chỉ + link hệ thống | Giảm tích hợp phức tạp và rủi ro location |

**Không có SDK duy nhất phù hợp mọi dự án.** Cần đánh giá device support, vùng dữ liệu bản đồ, licensing, chi phí/quotas, khả năng offline, style/customization, a11y, privacy và chính sách xuất bản.

### 5.2. Tách interface khỏi SDK

~~~text
MapFeatureRepository      // trả domain features
LocationSource            // trả LocationFix khi user yêu cầu
MapScreenState            // selected ID, camera, layer toggles
MapRenderer (platform)    // biến features thành markers/overlays
MapInteractionHandler     // tap, drag, camera idle, select
~~~

Không cần xây một “map engine trừu tượng” khổng lồ để che mọi chi tiết SDK. Ranh giới hữu ích là **domain features, viewport requests, selection events và location policy**; camera animation/native renderer vẫn có thể được xử lý tại platform layer.

### 5.3. Phân biệt map rendering với dịch vụ tìm đường

`Polyline` nối các điểm chỉ là **vẽ một đường**, không mặc nhiên là tuyến di chuyển hợp pháp/nhanh nhất. Nếu sản phẩm sau này cần chỉ đường:

- Phải dùng routing service/engine với data thích hợp.
- Quản lý chi phí, quota, licensing, sự thay đổi đường và vùng hỗ trợ.
- Hiểu thứ tự waypoints, phương tiện, ETA và các ràng buộc.
- Không tự gọi đường thẳng giữa thiết bị là “route tối ưu”.

Trong bài này, lớp “Tuyến khảo sát” là **đường tham khảo do dữ liệu ứng dụng cung cấp**, không phải navigation engine.

## 6. Chuẩn bị tích hợp SDK và quản lý credential

### 6.1. Android Google Maps SDK for Android

Các đầu việc tổng quát:

1. Chọn Maps SDK/Maps Compose phù hợp **Android minSdk, Kotlin, Compose BOM và Gradle/AGP** mà app đang dùng.
2. Bật API cần thiết trong **Google Cloud project** và cấu hình billing/quota theo dịch vụ/điều khoản.
3. Tạo API key và **hạn chế theo Android app package name + signing certificate fingerprints** khi dùng credential dành cho Android SDK.
4. Hạn chế key theo **API scopes cần dùng**; không mở tất cả APIs nếu không cần.
5. Cấu hình key cho từng môi trường debug/release với đúng chữ ký phân phối, tránh tình trạng debug hiển thị được map còn production trống.
6. Thiết lập monitoring/quota/budget alerts và kiểm tra chính sách attribution/caching.
7. Thử bản phát hành ký thật để xác minh map tiles, bản đồ vệ tinh, markers và services được phép.

**API key nhúng trong ứng dụng mobile không phải một secret có thể giấu tuyệt đối.** Có thể trích xuất binary. Phòng vệ chính là **restrictions, quota, monitoring và cấu hình API**, không chỉ dùng `local.properties` để ẩn khỏi Git.

### 6.2. Gradle dependency và manifest

Ví dụ cấu hình **minh họa**, dùng version catalog đã được dự án tạo:

~~~kotlin
// app/build.gradle.kts
dependencies {
    // Thay bằng alias Maps Compose đã đăng ký
    // với version chính thức tương thích dự án.
    implementation(libs.google.maps.compose)
}
~~~

Trong manifest của Android app:

~~~xml
<application>
    <!-- Key được inject bởi build configuration an toàn. -->
    <meta-data
        android:name="com.google.android.geo.API_KEY"
        android:value="@string/google_maps_api_key" />
</application>
~~~

Ví dụ này là **một phần tử trong AndroidManifest.xml**, không phải manifest hoàn chỉnh. Resource `google_maps_api_key` phải được tạo bằng cấu hình build của môi trường thích hợp (ví dụ build-generated string resource), không đưa key production không bị hạn chế vào source public. Cần test **manifest đã merge**. Với ứng dụng có networking, SDK sẽ cần các điều kiện mạng/thiết bị phù hợp; không tự xin location chỉ để hiển thị bản đồ.

### 6.3. iOS MapKit

MapKit là framework của Apple có thể tích hợp vào iOS app:

- Dùng `import MapKit` trong SwiftUI; với việc sử dụng bản đồ Apple theo SDK native, không áp một Google Maps Android key.
- Xác định deployment target: API MapKit for SwiftUI hiện đại, `MapCameraPosition`, `MapPolyline` và nội dung builder cụ thể phụ thuộc iOS version (ví dụ các API ở iOS 17+).
- Nếu chỉ xem địa điểm bản đồ, **không mặc nhiên xin Core Location**.
- Nếu dùng user location, khai purpose string `NSLocationWhenInUseUsageDescription` phù hợp và quyền runtime.
- Xem điều khoản Apple Maps, network behavior, chi phí/trường hợp dùng MapKit JS và các API liên quan riêng; không suy mọi API liên quan đều không có quota.

### 6.4. Sai lầm giữa “bản đồ được render” và “đã bật GPS”

~~~text
Map displayed:
  Basemap tiles + markers từ dữ liệu công ty.

User Location:
  Nguồn OS riêng, có permission và freshness/accuracy.
~~~

Một user **Deny location** vẫn có thể xem marker EQ-204 nếu máy có dữ liệu bản đồ hoặc cache hợp lệ. Chỉ những tính năng thực sự cần vị trí hiện tại (chẳng hạn nút đưa camera tới user) phải có nhánh permission.

## 7. Trạng thái bản đồ: domain, UI và nguồn dữ liệu

### 7.1. MapScreenState

~~~text
MapScreenState
  selectedEquipmentId: String?
  markerFilter: All | Alert | Assigned
  visibleLayers: { Equipment, Routes, RestrictedZones, Accuracy }
  viewport: { center, zoom, bearing, tilt, optional bounds }
  viewportOwner: Initial | User | ExplicitCommand
  features: List<MapFeature>
  loadState: Loading | Fresh | Cached | Failed
  locationState: Unrequested | Waiting | Ready | Denied | Stale | Unavailable
~~~

**`viewportOwner`** giúp tách camera do user pan/zoom khỏi camera do app chủ động điều khiển. Nếu không có concept này, rất dễ viết một effect “markers thay đổi thì đưa camera về trung tâm”, khiến map nhảy liên tục.

### 7.2. Sự kiện

~~~text
OnMapLoaded
OnMarkerSelected(equipmentId)
OnCameraMoved(viewport, initiatedByUser)
OnCameraIdle(viewport)
OnLayerToggled(layerId, visible)
OnFilterChanged(filter)
OnLocateMeClicked
OnLocationPermissionResult
OnViewportLoadResult(requestGeneration, features)
OnNetworkChanged
~~~

Trạng thái và event là **logic app**, không nhất thiết khớp tên API trong SDK. Mỗi nền tảng map adapter chuyển callbacks cụ thể thành domain/UI events thống nhất.

### 7.3. Không chia sẻ `selectedID` bằng vị trí tọa độ

Hai thiết bị có thể cùng tọa độ (ví dụ hai tầng của một tòa nhà); một thiết bị cũng có thể được di chuyển sau cập nhật. Lựa chọn phải gắn **equipment ID**, không gắn lat/lon. Nếu cần chọn giữa hai markers chồng nhau, UI có thể đưa ra danh sách các IDs tại điểm đó.

### 7.4. Trạng thái lưu theo vòng đời

Nên lưu những gì **hợp lý**: filter, layer toggles, selected ID, camera snapshot theo phiên. Không lưu hàng nghìn MapKit/Google Maps objects hoặc `MapView`/`GoogleMap` instance vào SavedState/SwiftData. Sau process death, khôi phục state nhỏ, fetch lại domain features theo quyền, rồi render.

## 8. Android: bản đồ với Google Maps Compose

### 8.1. Các thành phần chính

Maps Compose cung cấp:

| Thành phần | Công dụng |
| --- | --- |
| `GoogleMap` | Map Composable, xử lý vòng đời ở mức thư viện |
| `rememberCameraPositionState` | Giữ camera của bản đồ trong Compose |
| `Marker` / `AdvancedMarker` | Gắn một vị trí, label và tương tác |
| `rememberUpdatedMarkerState` | Duy trì state tọa độ marker |
| `Polyline` | Vẽ đường từ danh sách LatLng |
| `Polygon` | Vẽ vùng khép kín |
| `Circle` | Vẽ vùng bán kính theo mét |
| `TileOverlay` | Nguồn tile khi đã kiểm quyền/cấu hình |
| `MapProperties` / `MapUiSettings` | Tùy chỉnh thuộc tính và tương tác |

Các API cụ thể có thể đổi theo version Maps Compose/Maps SDK; luôn kiểm tra **[tài liệu Maps Compose chính thức](https://developers.google.com/maps/documentation/android-sdk/maps-compose)** và bản resolved thực của project.

### 8.2. Data model cho pin

~~~kotlin
data class EquipmentPin(
    val id: String,
    val title: String,
    val latitude: Double,
    val longitude: Double,
    val status: EquipmentStatus
)

enum class EquipmentStatus {
    Normal,
    NeedsInspection,
    InMaintenance,
    Alert
}

fun EquipmentPin.isValid(): Boolean =
    latitude.isFinite() &&
    longitude.isFinite() &&
    latitude in -90.0..90.0 &&
    longitude in -180.0..180.0
~~~

**Không gọi `LatLng` trực tiếp trên tọa độ chưa validate.** Một số SDK có hành vi clamp/wrap; bộ dữ liệu phải giải thích rõ nếu tọa độ từ backend sai thay vì âm thầm vẽ vị trí khác.

### 8.3. Composable hiển thị marker

~~~kotlin
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.key
import androidx.compose.ui.Modifier
import com.google.android.gms.maps.model.CameraPosition
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.GoogleMap
import com.google.maps.android.compose.Marker
import com.google.maps.android.compose.MapProperties
import com.google.maps.android.compose.MapUiSettings
import com.google.maps.android.compose.rememberCameraPositionState
import com.google.maps.android.compose.rememberUpdatedMarkerState

@Composable
fun EquipmentMap(
    pins: List<EquipmentPin>,
    onSelected: (String) -> Unit
) {
    val initialCenter = LatLng(10.0, 106.0)
    val cameraState = rememberCameraPositionState {
        position = CameraPosition.fromLatLngZoom(
            initialCenter,
            12f
        )
    }

    GoogleMap(
        modifier = Modifier.fillMaxSize(),
        cameraPositionState = cameraState,
        properties = MapProperties(
            isMyLocationEnabled = false
        ),
        uiSettings = MapUiSettings(
            myLocationButtonEnabled = false
        )
    ) {
        pins.filter(EquipmentPin::isValid).forEach { pin ->
            key(pin.id) {
                Marker(
                    state = rememberUpdatedMarkerState(
                        position = LatLng(
                            pin.latitude,
                            pin.longitude
                        )
                    ),
                    title = pin.title,
                    snippet = pin.id,
                    onClick = {
                        onSelected(pin.id)
                        true
                    }
                )
            }
        }
    }
}
~~~

Đây là một ví dụ **tự chứa cho phần render**, giả định dependencies Maps Compose/Google Maps SDK và khóa API đã được cấu hình. Trong bản production, `pins` phải đến từ ViewModel/repository, được scope theo tài khoản và có logic cập nhật nếu số lượng rất lớn. `CameraUpdateFactory` không cần cho Composable này, có thể bỏ import nếu IDE báo unused.

### 8.4. Vì sao ví dụ chủ động tắt My Location?

`MapProperties(isMyLocationEnabled = false)` và nút UI false đảm bảo **màn bản đồ cơ bản không phụ thuộc GPS permission**. Khi user nhấn “Vị trí của tôi”, app mới đánh giá permission và dùng `LocationSource` tương ứng. Không bật `isMyLocationEnabled` khi chưa có quyền hợp lệ; tùy Maps SDK, việc bật sai có thể gây SecurityException hoặc hành vi không mong muốn.

### 8.5. Stable ID quan trọng hơn marker object

Giả sử backend đổi trạng thái EQ-204 từ “Cần kiểm tra” thành “Bình thường”:

~~~text
same id: EQ-204
same coordinates: (10.0, 106.0)
new status: Normal
~~~

Đây là **cập nhật cùng một entity**, không phải xóa marker cũ rồi tạo business ID mới. `key(pin.id)` giúp Compose giữ identity của nhóm nội dung tương ứng; repository dùng `id` để merge/diff, và `onSelected` phát đúng ID. Không dùng `forEachIndexed` rồi trả index làm định danh.

### 8.6. Marker click không nên thực hiện network I/O dài

Callback marker nên cập nhật selection và điều hướng:

~~~text
onMarkerClick("EQ-204")
  -> selectedID = "EQ-204"
  -> navigate to equipment/inspection detail
  -> detail ViewModel loads data via repository
~~~

Không gửi full entity qua navigation route; truyền ID và fetch lại dữ liệu đã xác thực quyền. Nếu item bị xóa/không còn được phân quyền giữa lúc user tap và detail load, detail phải hiển thị NotFound/Forbidden phù hợp.

### 8.7. Không set camera trong mọi lần render

Sai về mặt UX:

~~~kotlin
// Tránh gọi animate/move mỗi lần danh sách pins đổi:
// cameraState.move(
//     CameraUpdateFactory.newLatLngZoom(
//         LatLng(10.0, 106.0), 12f
//     )
// )
~~~

Nếu pin status cập nhật từ server nhiều lần, map sẽ giật về center và user không thể pan. Chỉ điều khiển camera khi có **intent cụ thể** (mở bản đồ lần đầu, nhấn “Xem tất cả”, chọn vị trí user, chọn kết quả tìm kiếm), có generation/owner nếu việc cập nhật bất đồng bộ.

## 9. Android: marker status, tooltip và lựa chọn

### 9.1. Trạng thái có ý nghĩa domain

| Status | Hình tượng minh họa | Nhãn accessibility |
| --- | --- | --- |
| Normal | Chấm tròn trung tính | “EQ-310, bình thường” |
| NeedsInspection | Biểu tượng clipboard | “EQ-204, cần kiểm tra” |
| InMaintenance | Biểu tượng cờ-lê | “EQ-502, đang bảo trì” |
| Alert | Cảnh báo tam giác | “EQ-710, cảnh báo” |

**Không dựa duy nhất vào màu đỏ/xanh** để biểu thị trạng thái; người dùng mù màu hoặc dùng screen reader vẫn cần text và thao tác thay thế.

### 9.2. Info window và bottom sheet

Info window thường gọn, phù hợp title/snippet. Để hiển thị dữ liệu chi tiết, nút sửa phiếu hoặc action phức tạp, một **bottom sheet do Compose sở hữu** có thể có accessibility và state rõ ràng hơn:

~~~text
Tap marker EQ-204
  -> Set selectedEquipmentId="EQ-204"
  -> Show bottom sheet:
       Bơm số 204 — cần kiểm tra
       [Mở phiếu]  [Ẩn sheet]
~~~

Không cố đưa toàn bộ form nhập dữ liệu vào một marker info window SDK mà không kiểm soát được focus, touch targets và lifecycle.

### 9.3. Nhiều thiết bị chung tọa độ

Trường hợp EQ-204 và EQ-310 cùng vị trí:

- Ở zoom thấp, cluster hoặc một marker có số lượng.
- Khi user chọn cluster, zoom hoặc hiển thị danh sách các thiết bị tại điểm đó.
- **Không chọn ngẫu nhiên thiết bị đầu mảng**.
- Giữ IDs riêng trong domain; không hợp nhất records chỉ vì lat/lon bằng nhau.

### 9.4. Marker cần giới hạn text và dữ liệu tin cậy

Backend title có thể dài, chứa ký tự đặc biệt hoặc dữ liệu sai. Kiểm kích thước/format; không render raw HTML từ backend trong WebView/tooltip. Trong route actions, validate `equipmentId` và quyền, không tự mở URL tùy ý từ marker.

### 9.5. Giữ selection khi dữ liệu cập nhật

Nếu marker EQ-204 di chuyển 20 m, selectedID vẫn là EQ-204; camera có thể đứng yên nếu user đang quan sát vùng khác. Nếu EQ-204 bị thu hồi quyền, xóa khỏi map và detail, đồng thời clear selection theo policy và giải thích ngắn gọn; không giữ tooltip tiết lộ dữ liệu cũ.

## 10. Android: lớp đường, vùng và vòng vị trí

### 10.1. Geometry mẫu

~~~kotlin
val route = listOf(
    LatLng(10.0000, 106.0000),
    LatLng(10.0060, 106.0080),
    LatLng(9.9960, 106.0130)
)

val zone = listOf(
    LatLng(9.9920, 105.9950),
    LatLng(10.0140, 105.9950),
    LatLng(10.0140, 106.0180),
    LatLng(9.9920, 106.0180)
)
~~~

Các geometry này chỉ là tọa độ **giả định**, không tương ứng một đường giao thông hoặc vùng cấm ngoài đời.

### 10.2. Overlay theo layer toggle

~~~kotlin
import androidx.compose.runtime.Composable
import com.google.android.gms.maps.model.LatLng
import com.google.maps.android.compose.GoogleMapScope
import com.google.maps.android.compose.Polyline
import com.google.maps.android.compose.Polygon
import com.google.maps.android.compose.Circle

@Composable
fun GoogleMapScope.RenderInspectionLayers(
    showRoute: Boolean,
    showZone: Boolean,
    route: List<LatLng>,
    zone: List<LatLng>,
    locationCenter: LatLng?,
    horizontalAccuracyMeters: Double?
) {
    if (showRoute && route.size >= 2) {
        Polyline(
            points = route,
            width = 8f
        )
    }

    if (showZone && zone.size >= 3) {
        Polygon(
            points = zone,
            strokeWidth = 4f
        )
    }

    if (locationCenter != null &&
        horizontalAccuracyMeters != null &&
        horizontalAccuracyMeters.isFinite() &&
        horizontalAccuracyMeters > 0
    ) {
        Circle(
            center = locationCenter,
            radius = horizontalAccuracyMeters
        )
    }
}
~~~

**Đặt Composable này bên trong content scope của `GoogleMap`**, không gọi trực tiếp như một màn hình tự quản lý GoogleMap. Tên/kiểu API phải được đối chiếu với version Maps Compose thực tế. Trong production cần bổ sung styling, colors theo theme, visibility cho accuracy layer, geometry validation và bounded polygon complexity.

### 10.3. Vòng accuracy không phải vùng “chắc chắn user ở đây”

Android `Location.accuracy` biểu thị ước lượng horizontal accuracy theo định nghĩa của provider/OS, thường liên quan tới một độ tin cậy thống kê, **không phải ranh giới bảo đảm tuyệt đối**. Vẽ `Circle(radius=accuracy)` giúp user hiểu sai số, nhưng không khẳng định máy thực nằm chắc chắn trong vòng này.

Nếu user chỉ cấp approximate location, vòng có thể lớn và không thích hợp làm bằng chứng ở một cổng/tòa nhà. **Không giả tăng chính xác bằng cách vẽ vòng nhỏ**.

### 10.4. Polygon phức tạp và holes

Một vùng kiểm soát có thể chứa **lỗ** (ví dụ khu vực công cộng ở giữa) hoặc là MultiPolygon. SDK có hỗ trợ cách khai báo holes khác nhau; data model nên giữ đúng geometry thay vì gộp các rings thành một đường làm vùng sai. Kiểm ring orientation, closure và self-intersection theo **hợp đồng GeoJSON/geometry library** phù hợp.

### 10.5. Z-index và hit-test

Marker có thể nằm trong polygon/vòng accuracy. Cần kiểm:

- Polygon không che mất marker/khả năng tap.
- Layer hiển thị theo z-order rõ ràng.
- Bật/tắt layer không tạo duplicate overlays.
- Đường dày hoặc circle quá lớn không làm UI chậm.

Visual z-order có thể khác giữa SDKs; không gán trực tiếp “z-index = business priority” mà không kiểm hành vi render.

## 11. iOS: bản đồ với MapKit cho SwiftUI

### 11.1. Các thành phần chính

MapKit for SwiftUI cung cấp `Map`, `MapCameraPosition`, `Marker`, `Annotation`, `MapPolyline`, `MapPolygon`, `MapCircle` và các controls phù hợp. Các API trong ví dụ này hướng tới **iOS 17+**. Nếu sản phẩm hỗ trợ OS cũ hơn, cần xem cách sử dụng MapKit/UIKit và API có mặt ở deployment target thực.

| Thành phần | Ý nghĩa |
| --- | --- |
| `Map(position:)` | Hiển thị bản đồ và liên kết camera position |
| `MapCameraPosition` | Camera region/rect/item/automatic |
| `Marker` | Điểm có tiêu đề, biểu tượng tiêu chuẩn |
| `Annotation` | Tùy biến nội dung/touch target |
| `MapPolyline` | Đường từ danh sách tọa độ |
| `MapPolygon` | Vùng nhiều đỉnh |
| `MapCircle` | Vòng bán kính theo mét |
| `MapCompass` và controls | Tương tác người dùng |

**Đừng nhầm `MapCameraPosition` với vị trí GPS.** Camera chỉ là góc nhìn; nó có thể đặt tới tọa độ bất kỳ mà chưa xin `CLLocationManager` permission.

### 11.2. Domain model Swift

~~~swift
import Foundation
import CoreLocation

enum EquipmentState: String, Codable, Sendable {
    case normal
    case needsInspection
    case inMaintenance
    case alert
}

struct EquipmentPin: Identifiable, Sendable {
    let id: String
    let title: String
    let latitude: Double
    let longitude: Double
    let status: EquipmentState

    var isValid: Bool {
        latitude.isFinite && longitude.isFinite &&
        (-90.0...90.0).contains(latitude) &&
        (-180.0...180.0).contains(longitude)
    }

    var coordinate: CLLocationCoordinate2D {
        CLLocationCoordinate2D(
            latitude: latitude,
            longitude: longitude
        )
    }
}
~~~

**Chỉ gọi `coordinate` sau `isValid`** ở nơi chuyển dữ liệu từ mạng. Domain ID vẫn là `String` (EQ-204) chứ không phải `CLLocationCoordinate2D`, vì nhiều features có thể cùng tọa độ.

### 11.3. SwiftUI Map với marker chọn được

~~~swift
import SwiftUI
import MapKit

struct EquipmentMapView: View {
    let equipment: [EquipmentPin]
    let onOpenEquipment: (String) -> Void

    @State private var camera: MapCameraPosition = .region(
        MKCoordinateRegion(
            center: CLLocationCoordinate2D(
                latitude: 10.0, longitude: 106.0
            ),
            span: MKCoordinateSpan(
                latitudeDelta: 0.06, longitudeDelta: 0.06
            )
        )
    )
    @State private var selectedID: String?

    var body: some View {
        Map(position: $camera) {
            ForEach(equipment.filter(\.isValid)) { item in
                Annotation(
                    item.title,
                    coordinate: item.coordinate,
                    anchor: .bottom
                ) {
                    Button {
                        selectedID = item.id
                    } label: {
                        Image(systemName: "mappin.circle.fill")
                            .font(.title2)
                    }
                    .accessibilityLabel(
                        "\(item.title), \(item.status.rawValue)"
                    )
                }
            }
        }
        .mapControls {
            MapCompass()
        }
        .safeAreaInset(edge: .bottom) {
            if let selectedID {
                Button("Mở thiết bị \(selectedID)") {
                    onOpenEquipment(selectedID)
                }
                .padding(12)
            }
        }
    }
}
~~~

Ví dụ chỉ dùng SF Symbol/label minh họa, chưa phải hệ thống icon theo trạng thái hoàn chỉnh. Nếu người dùng cần **chọn marker, xem thông tin rồi mở phiếu**, state `selectedID` rõ ràng hơn gắn logic navigation trực tiếp vào renderer native. Thực tế nên có ViewModel/repository và loading/error UI.

### 11.4. Vì sao `@State camera` quan trọng?

`@State` giúp camera position không bị tạo mới theo mỗi lần `body` tính lại. Khi người dùng kéo bản đồ, MapKit cập nhật camera binding; `camera.positionedByUser` có thể cho biết vị trí được điều khiển bởi user. Không tự reset camera khi danh sách thiết bị thay đổi, trừ khi đó là một command rõ ràng (nhấn “Xem tất cả” hoặc chọn kết quả tìm kiếm).

### 11.5. MapKit cũng có `Marker`

Nếu không cần nút/ảnh tùy chỉnh:

~~~swift
Map(position: $camera) {
    ForEach(equipment.filter(\.isValid)) { item in
        Marker(item.title, coordinate: item.coordinate)
    }
}
~~~

Marker tiêu chuẩn thường đơn giản hơn custom annotation. Khi muốn chọn ID, có thể dùng cơ chế selection/tag phù hợp version MapKit hoặc giữ một source of truth cho selectedID qua interaction; không gắn danh tính vào title vì title có thể trùng và được dịch.

### 11.6. Không xin vị trí chỉ vì MapKit hiện bản đồ

Điểm ban đầu `(10.0,106.0)` là dữ liệu giả của app; không dùng location sensor. Khi user nhấn nút riêng “Vị trí của tôi”, controller vị trí mới request OS authorization. Điều này giúp app vẫn hoạt động nếu user deny GPS hoặc đang ở thiết bị không có fix.

## 12. iOS: MapPolyline, MapPolygon, MapCircle

### 12.1. Vẽ các layers bằng MapContent

~~~swift
import SwiftUI
import MapKit

struct InspectionLayersMap: View {
    let pins: [EquipmentPin]
    let showRoute: Bool
    let showZone: Bool
    let route: [CLLocationCoordinate2D]
    let zone: [CLLocationCoordinate2D]
    let userFix: CLLocation?

    @State private var camera: MapCameraPosition = .automatic

    var body: some View {
        Map(position: $camera) {
            ForEach(pins.filter(\.isValid)) { item in
                Marker(item.title, coordinate: item.coordinate)
            }
            if showRoute && route.count >= 2 {
                MapPolyline(coordinates: route)
                    .stroke(.blue, lineWidth: 3)
            }
            if showZone && zone.count >= 3 {
                MapPolygon(coordinates: zone)
                    .foregroundStyle(.orange.opacity(0.16))
            }
            if let fix = userFix,
               fix.horizontalAccuracy > 0,
               fix.horizontalAccuracy.isFinite {
                MapCircle(
                    center: fix.coordinate,
                    radius: fix.horizontalAccuracy
                )
                .foregroundStyle(.blue.opacity(0.10))
            }
        }
    }
}
~~~

**Chỉ truyền route/zone đã validate**; một mảng ba tọa độ chưa tự bảo đảm polygon không self-intersect/không cắt antimeridian. `userFix` trong ví dụ được đưa vào từ một adapter có permission và kiểm freshness, không nên truyền location cache quá cũ rồi ghi “đang ở đây”.

### 12.2. Vùng và đường mang ý nghĩa khác nhau

- `MapPolyline`: tuyến đã ghi hoặc tuyến do lịch trình cung cấp. Không mặc định là chỉ dẫn hợp pháp/đường chạy được.
- `MapPolygon`: vùng có ranh giới. Nếu cần hiển thị holes/MultiPolygon, phải dùng geometry representation/hỗ trợ API tương ứng.
- `MapCircle`: bán kính theo mét, thích hợp accuracy/vùng gần đúng, không phải ranh giới địa chính chuẩn.
- `MapOverlay`/renderer chi tiết: phù hợp use case cần custom shape, tiled overlays hoặc xử lý hình học cao cấp.

### 12.3. Chống lạm dụng camera automatic

`MapCameraPosition.automatic` có thể tự frame content theo thuật toán của framework. Nếu app muốn **giữ pan/zoom của user** trong khi backend cập nhật mỗi 10 giây, không được reset camera thành automatic ở mỗi update. Lưu camera với owner rõ; chỉ reframe khi user yêu cầu hoặc lần đầu load.

### 12.4. Kiểm thử style, contrast và sự chồng lấp

Đường màu xanh trên nền vệ tinh có thể khó thấy; vùng cam với alpha thấp có thể không đủ contrast. Test dark/light mode, color differentiation, zoom thấp/cao và khi map labels trùng custom marker. Có danh sách thiết bị ngoài map để user không bị phụ thuộc hoàn toàn vào màu/cử chỉ.

## 13. UIKit MKMapView khi cần kiểm soát sâu

### 13.1. Khi nào sử dụng MKMapView?

MapKit cho SwiftUI hỗ trợ nhiều use cases trực tiếp. `MKMapView` có thể hữu ích khi app cần:

- Delegate callbacks/overlay rendering tùy chỉnh.
- Annotation view reuse/clustering theo API UIKit.
- Kiểm soát camera/gesture events hoặc sự kiện map mới.
- Tương tác với code UIKit đã có.

**Không chuyển sang UIKit chỉ vì nghĩ SwiftUI Map không có marker/overlay.** Đánh giá yêu cầu cụ thể trước.

### 13.2. Kiến trúc UIViewRepresentable

~~~text
SwiftUI EquipmentMapScreen
  -> MKMapViewRepresentable
       makeUIView: tạo map, delegate
       updateUIView: diff features theo stable ID
       Coordinator: map events -> onSelected(ID)
  -> ViewModel / repository
~~~

Trong `updateUIView`, tránh **removeAnnotations(all) rồi addAnnotations(all)** mỗi lần SwiftUI update nếu danh sách lớn, vì sẽ mất selection, nhấp nháy và tốn render. Thay vào đó diff **added/changed/removed IDs** và cập nhật annotation model.

### 13.3. Một annotation model có ID

~~~swift
import Foundation
import MapKit

final class EquipmentAnnotation: NSObject, MKAnnotation {
    let equipmentID: String
    dynamic var coordinate: CLLocationCoordinate2D
    var title: String?

    init(pin: EquipmentPin) {
        self.equipmentID = pin.id
        self.coordinate = pin.coordinate
        self.title = pin.title
    }
}
~~~

Đây là model tối giản, chưa bao gồm code `MKMapViewDelegate` hoặc clustering renderer. Khi cập nhật tọa độ và title từ background, phải quản lý UI thread/actor isolation phù hợp. Bản thân annotation không mang auth token/domain repository.

### 13.4. MKOverlay khi geometry nhiều

`MKPolyline`, `MKPolygon`, `MKCircle` và `MKOverlayRenderer` hỗ trợ overlay ở UIKit. Chỉ add overlays khi layer bật, diff theo ID và kiểm hiệu năng. Nếu vùng có nhiều nghìn vertices, cần simplify geometry theo zoom/tolerance có kiểm soát và tránh làm thay đổi ranh giới có ý nghĩa pháp lý/vận hành.

## 14. Camera/viewport và tương tác người dùng

### 14.1. Ba nguồn thay đổi camera

| Nguồn | Ví dụ | Policy |
| --- | --- | --- |
| **Initial view** | Mở map lần đầu | Đặt camera một lần theo dữ liệu an toàn |
| **User gesture** | Pan/zoom/rotate/tilt | Không tự giật về center |
| **Explicit app command** | “Xem tất cả”, “Vị trí của tôi” | Animate/fit theo intent, có khả năng hủy |

Camera có thể đổi rất nhiều lần trong một gesture, nhưng **không nên gọi API backend cho từng pixel thay đổi**.

### 14.2. Quy tắc viewport data loading

~~~text
Camera moves:
  update local UI state only.

Camera idle (or debounced):
  compute visible bbox + zoom bucket.
  compare with last fulfilled request.
  request relevant features only if needed.
~~~

Tùy SDK, có thể dùng `onCameraIdle`, `CameraPositionState` hoặc MapKit camera updates. **Debounce duration** là tham số UX/performance cần đo, không có giá trị bất biến cho mọi dự án; ví dụ 200–400 ms có thể phù hợp trong một prototype nhưng chưa phải khuyến nghị tuyệt đối.

### 14.3. Fit toàn bộ markers

Nếu chỉ có bốn điểm, app có thể tính bounds và animate camera để vừa khung. Nhưng cần:

- Bỏ tọa độ invalid trước khi tính bounds.
- Có padding tránh nút và bottom sheet che marker.
- Trường hợp **0 điểm**: giữ camera trước hoặc dùng default view có thông báo.
- Trường hợp **1 điểm**: dùng zoom mặc định, không suy ra vùng vô hạn.
- Trường hợp **antimeridian**: dùng geometry/bounds logic xử lý wrap, không lấy min/max longitude ngây thơ.
- Không auto-fit lại mỗi lần marker status đổi.

### 14.4. Lưu camera snapshot sau process death

~~~text
Saved UI:
  centerLat, centerLon, zoom
  bearing, tilt
  filter, visibleLayers, selectedEquipmentId
~~~

Không nhất thiết lưu mọi camera gesture vào DB; chỉ snapshot khi screen lưu state hoặc theo lifecycle. Sau restart, validate numbers/bounds, rồi tạo camera state một lần. **Không lưu bản sao GoogleMap/MKMapView/CameraPositionState objects** vào persistent store.

### 14.5. Camera và selected marker không đồng nhất

User chọn EQ-204 rồi pan ra xa vẫn có thể giữ selectedID trong bottom sheet. Không tự xóa selection trừ khi product UX yêu cầu. Nếu selected feature bị xóa hoặc không còn được quyền thấy, mới clear selection và đóng chi tiết phù hợp.

## 15. Marker clustering khi số điểm tăng

### 15.1. Vấn đề 20.000 marker

Vẽ từng marker riêng khi zoom thấp có thể làm:

- Hàng nghìn icon chồng nhau không đọc được.
- UI tốn chi phí tạo marker, cập nhật và vẽ.
- Tap khó chọn đúng điểm.
- Accessibility tree quá lớn.
- Network và memory tải quá nhiều features ngoài vùng nhìn thấy.

**Clustering** gom nhiều marker có vị trí gần nhau trên màn hình thành một ký hiệu nhóm. Khi zoom lớn hơn, cluster được tách thành các marker hoặc cluster nhỏ hơn.

### 15.2. Hai tầng giảm tải khác nhau

| Kỹ thuật | Giảm gì? | Ví dụ |
| --- | --- | --- |
| **Viewport filtering/paging** | Số feature cần tải/giữ từ backend | Chỉ tải thiết bị trong bounding box hiện tại |
| **Marker clustering/aggregation** | Số biểu tượng cần render tại zoom hiện tại | 700 thiết bị thành 30 clusters |

Clustering **không tự thay thế quyền truy cập dữ liệu và paging**: nếu backend gửi một triệu records, client vẫn tốn download/memory dù renderer chỉ vẽ 50 clusters.

### 15.3. Sơ đồ clustering

~~~mermaid
flowchart LR
    FETCH["Features đã được phép<br/>trong viewport"] --> FILTER["Lọc theo status/layers"]
    FILTER --> LEVEL{"Zoom đủ gần?"}
    LEVEL -->|Chưa| CLUSTER["Cluster theo screen proximity"]
    LEVEL -->|Đủ| INDIV["Individual markers"]
    CLUSTER --> MAP["Render cluster count + accessibility"]
    INDIV --> MAP
    MAP --> USER["Tap cluster: zoom hoặc list members"]
~~~

### 15.4. Android và iOS

- Android Maps SDK Utility Library có **Marker Clustering Utility** với `ClusterItem`, `ClusterManager`, thuật toán và renderer. Với Maps Compose, có thể dùng thành phần clustering tương ứng với version utilities/Compose integrations; đừng gắn mã View `ClusterManager` vào Composable mà không quản lý listener/lifecycle.
- MapKit/UIKit có **MKClusterAnnotation** và clustering identifiers khi dùng `MKAnnotationView` phù hợp. Cách dùng khác MapKit SwiftUI; với dữ liệu lớn hãy kiểm API version/hành vi hiện hành.
- Nếu tự clustering, thuật toán screen-space grid/quadtree cần xử lý camera zoom, antimeridian, số điểm cùng tọa độ và stable cluster identity.

### 15.5. Clustering không làm mất định danh

~~~text
Cluster C-11
  count: 3
  memberIDs: [EQ-204, EQ-310, EQ-502]
~~~

Tap cluster có thể **zoom vào bounds các thành viên** hoặc mở danh sách có ba mục. **Không dùng cluster ID như equipment ID**, và không gửi navigation tới một thiết bị ngẫu nhiên khi user chạm nhóm.

### 15.6. Clustering phải xét bộ lọc và quyền

Nếu user chỉ được xem nhóm thiết bị được giao, cluster count phải đếm **đúng những điểm được phép**. Không hiển thị “50 thiết bị trong khu vực hạn chế” nếu người dùng chỉ được cấp quyền xem ba và server đã lọc ba — count rò dữ liệu nghiệp vụ.

Nếu UI có filter “chỉ cảnh báo”, cluster cần tính theo dataset đã lọc. Không giữ cached counts của lớp “tất cả” khi chuyển sang “cảnh báo”.

### 15.7. Kiểm hiệu năng bằng ngưỡng có cơ sở

Ví dụ test giả định:

~~~text
500 points  -> individual markers (zoom cao)
5,000 points -> clusters (zoom trung bình)
20,000 points -> viewport query + cluster
~~~

Đây **không phải ngưỡng chuẩn** của Google Maps/MapKit. QA phải đo frame jank, first render, memory, latency khi pan/zoom, số network requests và tương tác VoiceOver/TalkBack trên thiết bị mục tiêu trước khi chọn chính sách.

## 16. Hình học lớp dữ liệu: đường, vùng, đa giác và độ chính xác

### 16.1. Chọn geometry theo ý nghĩa

| Loại | Ví dụ | Kiểm tra quan trọng |
| --- | --- | --- |
| Point | EQ-204 | Lat/lon hợp lệ và ID ổn định |
| LineString | Hành trình khảo sát đã được ghi | Số điểm >=2; thứ tự có ý nghĩa |
| Polygon | Ranh giới khu vực | Ring hợp lệ, holes, self-intersection |
| MultiPolygon | Nhiều khu vực rời nhau | Không ghép thành một ring giả |
| Circle(center,radius) | Vùng phủ/sai số | Radius >0, đơn vị mét, không coi tuyệt đối |
| Raster/image overlay | Sơ đồ mặt bằng, ảnh viễn thám | Tọa độ góc và copyright/source |
| Vector/raster tiles | Lớp bản đồ nhiều đối tượng | License, caching, attribution, tile scheme |

### 16.2. GeoJSON polygon có các rings

~~~json
{
  "type": "Feature",
  "id": "zone-alpha",
  "geometry": {
    "type": "Polygon",
    "coordinates": [
      [
        [105.995, 9.992],
        [106.018, 9.992],
        [106.018, 10.014],
        [105.995, 10.014],
        [105.995, 9.992]
      ]
    ]
  },
  "properties": {
    "name": "Vùng kiểm soát — ví dụ",
    "classification": "restricted"
  }
}
~~~

GeoJSON ring thường có điểm cuối **trùng điểm đầu** để đóng ring. Tuy nhiên việc một ring đóng lại **không bảo đảm polygon không self-intersect**. Backend/adapter phải dùng geometry validation phù hợp và quyết định xử lý lỗi theo nghiệp vụ.

### 16.3. Những giới hạn phải cân nhắc

- Vùng có **holes** cần render đúng; đừng tô kín cả lỗ.
- Ranh giới qua ±180° cần xử lý chia segment/normalize projection phù hợp.
- Polyline có thể chứa nhiều nghìn điểm, cần decimation/simplification theo zoom.
- Vùng có ý nghĩa pháp lý/kỹ thuật không được đơn giản hóa tới mức đổi ranh giới vượt dung sai cho phép.
- Nếu một tuyến đi qua biên giới/poles, map renderer có thể hiển thị đường khác geodesic path.

### 16.4. Khoảng cách giữa hai điểm

Khoảng cách địa cầu giữa hai tọa độ không tính bằng:

~~~text
sqrt((lat2 - lat1)^2 + (lon2 - lon1)^2)
~~~

Biểu thức trên có đơn vị “độ”, không phải mét, và không tính độ co theo vĩ độ. Dùng `Location.distanceTo`/`SphericalUtil.computeDistanceBetween` hoặc `CLLocation.distance(from:)` theo capability, đồng thời chú ý sai số nguồn.

### 16.5. Hình học là phép diễn giải, không phải nguồn đo chuẩn

Nếu backend lưu **vùng nguy hiểm có độ chính xác cần kiểm định**, việc render Polygon trên một basemap không chứng minh dữ liệu đó là ranh giới đo đạc đã được phê duyệt. Cần metadata về datum/nguồn/độ tin cậy và test chuyên môn phù hợp trước khi dùng làm quyết định an toàn.

### 16.6. Bán kính dưới dạng mét, không phải độ

Vòng accuracy 100 m không phải cộng `0.001` vào lat/lon ở mọi vùng. Dùng SDK `Circle(radius=100.0)` hoặc MapKit `MapCircle(center:radius:)` để phép chiếu lo phần hiển thị. Với logic kiểm point-in-radius ở backend, dùng khoảng cách địa lý đúng và account for location uncertainty.

### 16.7. Layer visibility vs source availability

Người dùng tắt lớp “Vùng kiểm soát” không đồng nghĩa xóa dữ liệu khỏi DB hoặc hủy tất cả subscriptions nếu lớp khác cần dùng. Nhưng nếu source nhạy cảm và scope thay đổi, phải hủy/ẩn/xóa dữ liệu theo policy, không giữ bản stale dễ xem từ screen khác.

## 17. Viewport-driven fetching từ backend

### 17.1. Contract API

Một request minh họa:

~~~http
GET /v1/map/features?west=105.99&south=9.99&east=106.02&north=10.02&zoom=13&layer=equipment&status=alert
Authorization: Bearer <token>
~~~

Đây là **giao thức nội bộ giả định**, không phải API của Google Maps hoặc Apple MapKit. Backend phải xác thực user/tenant và giới hạn dữ liệu được trả, kể cả khi client chỉnh query params.

Response có phân trang, version:

~~~json
{
  "sourceVersion": "equipment-map-v7",
  "nextCursor": null,
  "features": [
    {
      "id": "EQ-710",
      "title": "Cảm biến 710",
      "latitude": 10.012,
      "longitude": 106.005,
      "status": "alert",
      "version": 9
    }
  ]
}
~~~

Tính năng map có thể chỉ hiển thị features trong viewport; chi tiết thiết bị vẫn phải fetch/authorize riêng qua ID khi user mở, không tin toàn bộ fields từ marker payload đủ để sửa dữ liệu.

### 17.2. Khi viewport cắt antimeridian

Request `west=170,east=-170` phải có contract cụ thể. Một cách là chia thành:

~~~text
Bbox A: west=170, east=180, south=S, north=N
Bbox B: west=-180, east=-170, south=S, north=N
~~~

Sau khi nhận, merge theo stable feature ID và deduplicate điểm nằm ở seam. Nếu backend hỗ trợ wrap-crossing bbox natively, không cần chia, nhưng client/server phải thống nhất.

### 17.3. Lỗi “đáp án cũ ghi đè mới”

~~~text
t0 viewport A -> request #41
t1 user pan tới B -> request #42
t2 request #42 trả về nhanh -> UI hiển thị B
t3 request #41 trả về chậm -> nếu apply mù quáng, UI quay về A
~~~

Cần gắn **generation/key** cho request, hủy request cũ khi có thể và **chỉ apply kết quả khớp viewport/filter/layer hiện hành**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant VM as MapViewModel
    participant API as Feature API
    U->>VM: Pan to viewport A
    VM->>API: Request A (#41)
    U->>VM: Pan to viewport B
    VM->>API: Request B (#42)
    API-->>VM: Response B (#42)
    VM->>VM: Commit B if current
    API-->>VM: Response A (#41)
    VM->>VM: Drop stale #41
~~~

### 17.4. Request identity là tổ hợp nhiều điều kiện

Không chỉ viewport:

~~~text
RequestKey:
  bbox / zoom bucket / map projection
  visible layer IDs
  filters / time window
  account/tenant/authorization context
  page cursor (if paging)
  data schema/version
~~~

Nếu user đổi filter khi request còn chạy, response cũ cũng phải bị hủy/bỏ. Nếu logout/chuyển account, cached features theo account A không được lộ ở map account B.

### 17.5. Debounce và giới hạn dữ liệu

Các biện pháp:

- Chỉ fetch sau camera idle hoặc debounce.
- **Làm tròn zoom/bbox** để tránh query khác nhau vì vài pixel không đáng kể, nhưng không để mất các điểm sát mép.
- Có **margin/prefetch bounds** vừa phải để pan nhẹ không phải fetch liên tục.
- Server có maximum `limit` và pagination/cursor stable.
- Có ETag/version/timestamps nếu dữ liệu không quá nhạy cảm và cần cache.
- Không bỏ qua kết quả “không có thiết bị”, nhưng hiển thị empty state khác network error.

### 17.6. Client cần chặn response sai

Ngay cả khi backend trả HTTP 200:

- Validate số lượng items, DTO schema và enum.
- Không render latitude=999 hoặc longitude=NaN.
- Deduplicate IDs.
- Không tự dùng title dạng HTML/URL không tin cậy để mở WebView.
- Bỏ/báo location không có field bắt buộc thay vì thay bằng (0°,0°).
- Không “tự mở rộng quyền” khi response có record của tenant khác; phát hiện và báo lỗi an toàn.

### 17.7. Dữ liệu realtime không có nghĩa gọi API không hạn chế

Nếu hệ thống có thiết bị di chuyển/stream nhiều cập nhật:

~~~text
Backend event stream
   -> validate ID + sequence/version
   -> update repository state
   -> coalesce visual updates
   -> render at controlled UI frame rate
~~~

Không bắt UI vẽ mọi sample chuyển động 100 Hz nếu bản đồ nghiệp vụ chỉ cần trạng thái mới nhất vài lần/giây. Nếu cần lịch sử hành trình, lưu các mẫu theo policy với timestamp và độ tin cậy rõ, tách khỏi marker vị trí hiện tại.

## 18. Lưu cache geodata và trải nghiệm offline

### 18.1. Hai loại dữ liệu offline khác nhau

| Dữ liệu | Ví dụ | Lưu thế nào? |
| --- | --- | --- |
| **Business geodata** | ID thiết bị, vị trí, trạng thái, vùng thuộc đội | Room/SQLite hoặc SwiftData/file trong app, theo quyền/retention |
| **Basemap tiles/styles** | Đường, địa danh, ảnh vệ tinh | Theo **điều khoản và API offline/cache** của nhà cung cấp bản đồ |

**Không tự tải hàng triệu tiles từ Google Maps/Apple Maps endpoint rồi lưu riêng chỉ để làm offline**, vì có thể vi phạm điều khoản sử dụng và gây chi phí lớn. Một nguồn offline được cấp phép riêng (ví dụ vector tile package hợp lệ) là bài toán khác với cache dữ liệu business.

### 18.2. Trạng thái nguồn geodata

~~~text
FreshRemote
  -> data mới từ backend được xác thực.

CachedWithTimestamp
  -> dữ liệu local theo bản lastSync, có thể cũ.

OfflineNoCache
  -> không có dữ liệu local, không bịa marker.

ForbiddenOrRevoked
  -> user không còn quyền; xóa/ẩn dữ liệu liên quan.

CorruptedCache
  -> bỏ cache lỗi, tải lại khi có mạng.
~~~

Không hiển thị CachedWithTimestamp như “cập nhật trực tiếp” nếu server không thể liên lạc. Với hệ thống có khu vực nguy hiểm, bản đồ offline **phải có cảnh báo về độ mới** theo policy sản phẩm.

### 18.3. Bảng local cache minh họa

~~~text
MapFeatureCache
  tenantId
  featureId
  geometryJson
  displayStatus
  serverVersion
  updatedAtUtc
  fetchedAtUtc
  visibilityScope
~~~

Cache key ít nhất phải gắn **tenant/account/authorization context** để không hiển thị các thiết bị của account A sau khi user đăng nhập B. Không dựa vào “cùng điện thoại là cùng người dùng”.

### 18.4. Reconciliation khi reconnect

~~~mermaid
flowchart TD
    START["App mở bản đồ"] --> C{"Có cache hợp lệ?"}
    C -->|Có| SHOW["Render marker cache + nhãn thời điểm"]
    C -->|Không| EMPTY["Empty/Loading state"]
    SHOW --> NET{"Backend có mạng và user có quyền?"}
    EMPTY --> NET
    NET -->|Không| OFFLINE["Giữ cache hợp lệ, báo offline"]
    NET -->|Có| LOAD["Fetch features có version/ETag"]
    LOAD --> VALID["Validate schema + permission scope"]
    VALID --> STORE["Transaction update local repository"]
    STORE --> RENDER["Render diff, không reset camera"]
~~~

### 18.5. Cần bảo vệ khỏi dữ liệu stale nguy hiểm

Thiết bị EQ-710 trước đây ở vị trí X nhưng đã được dời sang Y. Khi offline, bản cache cũ có thể hiển thị vị trí X. Cần:

- Lưu last-sync timestamp hoặc age.
- Hiển thị “Dữ liệu lưu lúc...” nếu cần.
- Định nghĩa TTL/ngưỡng tin cậy theo mục đích.
- Không dùng một vị trí stale cho quyết định an toàn/điều hành nếu chính sách yêu cầu mới.
- Có UX “Không thể xác nhận vị trí hiện tại của thiết bị” thay vì ngụy tạo real-time.

### 18.6. Map tiles offline có chính sách riêng

Nếu yêu cầu xem basemap offline thật sự, đánh giá nhà cung cấp/SDK có **offline region/package API được cấp phép** hay không, quyền lưu trữ, giới hạn dung lượng, attribution và cập nhật. Không khẳng định “MapKit/Google Maps SDK luôn có offline download API phổ quát cho mọi ứng dụng” nếu không có contract tương ứng.

### 18.7. Geodata có thể cần xóa khi quyền thu hồi

Khi user mất quyền xem một tenant/team:

- Không tiếp tục render cached markers của scope đó.
- Không để nội dung cũ trong search index/debug snapshot.
- Dọn hoặc mã hóa/giới hạn retention theo policy.
- Không gửi các cached IDs sang API khác để “xin thử” quyền.

## 19. Android: xin vị trí khi thực sự cần

### 19.1. Xem bản đồ không cần location permission

Tính năng “xem các điểm thiết bị” có thể dùng coordinates từ backend. **Chỉ nút “Vị trí của tôi”** cần đi qua location source và permission policy. Trên Android 12+, người dùng có thể cấp **approximate location** thay vì precise; hầu hết use case chọn khu vực/map overview không cần precise.

### 19.2. Permission UX bằng Activity Result

Ví dụ xin **COARSE_LOCATION**, không tự yêu cầu FINE_LOCATION:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun LocateMeButton(
    onLocateAllowed: () -> Unit,
    onLocateDenied: () -> Unit
) {
    val context = LocalContext.current
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) onLocateAllowed()
        else onLocateDenied()
    }

    Button(onClick = {
        val allowed = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        if (allowed) {
            onLocateAllowed()
        } else {
            launcher.launch(
                Manifest.permission.ACCESS_COARSE_LOCATION
            )
        }
    }) {
        Text("Vị trí của tôi")
    }
}
~~~

Ứng dụng phải khai đúng permission trong Android manifest, có **rationale** nếu phù hợp, xử lý trạng thái user từ chối nhiều lần/Settings và kiểm lại khi resume. Không gọi launcher liên tục mỗi khi Composable recompose.

Nếu nghiệp vụ cần precise, Android 12+ yêu cầu thực hiện request phù hợp **ACCESS_FINE_LOCATION cùng ACCESS_COARSE_LOCATION** theo quy tắc OS/target SDK; không chỉ xin FINE một mình. Nếu user chỉ chọn approximate, tôn trọng lựa chọn và có fallback.

### 19.3. Fused Location Provider là một nguồn, không phải bản đồ

Trên thiết bị có Google Play services, ứng dụng có thể dùng `FusedLocationProviderClient` để lấy vị trí. Đây là **dependency/location service**, không phải Maps Compose renderer; ứng dụng trên thiết bị không có Play services phải có chiến lược khác hoặc công bố rõ yêu cầu thiết bị.

~~~kotlin
import android.annotation.SuppressLint
import android.location.Location
import com.google.android.gms.location.FusedLocationProviderClient
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource

class OneShotFusedLocator(
    private val client: FusedLocationProviderClient
) {
    @SuppressLint("MissingPermission")
    fun request(
        permissionAlreadyGranted: Boolean,
        onResult: (Location?) -> Unit,
        onError: (Exception) -> Unit
    ): CancellationTokenSource? {
        if (!permissionAlreadyGranted) {
            onError(SecurityException("Location permission denied"))
            return null
        }
        val cancellation = CancellationTokenSource()
        client.getCurrentLocation(
            Priority.PRIORITY_BALANCED_POWER_ACCURACY,
            cancellation.token
        ).addOnSuccessListener(onResult)
         .addOnFailureListener(onError)
        return cancellation
    }
}
~~~

**Đây là một adapter minh họa, không phải client production hoàn chỉnh.** Biến `permissionAlreadyGranted` phải được xác minh bằng OS **ngay trước khi gọi**, không tin Boolean client tự gửi; `@SuppressLint` chỉ hợp lý khi caller enforce permission đầy đủ. Permission có thể thay đổi bất ngờ, vì vậy cần xử lý `SecurityException`/failure tại tầng gọi và cancel khi owner biến mất. Callback có thể trả `null` khi không có fix; đừng thay bằng (0,0). Tách lifecycle và thread policy phù hợp.

### 19.4. Không dùng lastLocation như currentLocation

Một `lastLocation` cache có thể rất cũ. Nếu dùng, phải kiểm **age/accuracy** trước khi công bố “Bạn đang ở đây”. Với `getCurrentLocation`, vẫn phải validate timestamp/quality và xử lý null, timeout. Thực tế OS có thể dùng cache hợp lý để trả fix tùy priority/request, nên “current” không đồng nghĩa timestamp chính xác 0 giây.

### 19.5. Background location không dành cho map mặc định

Nếu user chỉ mở bản đồ để xem marker, app không có lý do mặc định để lấy location liên tục khi background. **ACCESS_BACKGROUND_LOCATION** và foreground service/location rules có điều kiện riêng, ảnh hưởng quyền riêng tư và pin; chỉ xét khi sản phẩm có một nghiệp vụ nền được chứng minh, đáp ứng permission/OS/store policy.

### 19.6. Cập nhật camera có chủ đích

~~~text
User bấm "Vị trí của tôi"
  -> xin quyền nếu cần
  -> location source trả fix hợp lệ
  -> nếu còn cùng request generation:
       animate camera tới fix
       hiển thị marker/accuracy circle
  -> nếu user đã pan trong lúc chờ:
       tôn trọng policy: có thể không auto-recenter
~~~

Không dùng một `LaunchedEffect(location)` vô điều kiện khiến map theo GPS liên tục dù user đang đọc vùng khác. Có thể có **Follow My Location mode** riêng; khi user pan, tắt follow và hiển thị nút bật lại.

## 20. iOS: Core Location riêng với MapKit

### 20.1. Tại sao không để Map View tự xin mọi permission?

MapKit render địa danh/markers không cần biết GPS của người dùng. Core Location là **nguồn vị trí độc lập** với các states `notDetermined`, `restricted`, `denied`, `authorizedWhenInUse` và `authorizedAlways`, đồng thời có mức accuracy `fullAccuracy`/`reducedAccuracy`.

Với chức năng “Vị trí của tôi” khi app đang mở:

- Khai `NSLocationWhenInUseUsageDescription` rõ ràng.
- Xin `WhenInUse` khi user nhấn nút, không tại splash screen.
- Kiểm `accuracyAuthorization` và tôn trọng `reducedAccuracy` nếu đủ cho use case.
- Không bật background updates/Always permission nếu không có nghiệp vụ nền.

### 20.2. Adapter Core Location minh họa

~~~swift
import Foundation
import CoreLocation
import Combine

@MainActor
final class MapLocationController:
    NSObject, ObservableObject, CLLocationManagerDelegate {

    @Published private(set) var latest: CLLocation?
    @Published private(set) var statusText: String?

    private let manager = CLLocationManager()
    private var locateRequested = false

    override init() {
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyKilometer
    }

    func locateOnDemand() {
        locateRequested = true
        switch manager.authorizationStatus {
        case .notDetermined:
            manager.requestWhenInUseAuthorization()
        case .authorizedWhenInUse, .authorizedAlways:
            manager.requestLocation()
        case .denied, .restricted:
            statusText = "Vị trí chưa được cho phép."
        @unknown default:
            statusText = "Không thể xác định quyền vị trí."
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        if locateRequested {
            switch manager.authorizationStatus {
            case .authorizedWhenInUse, .authorizedAlways:
                manager.requestLocation()
            case .denied, .restricted:
                statusText = "Không có quyền truy cập vị trí."
            default:
                break
            }
        }
    }

    func locationManager(
        _ manager: CLLocationManager,
        didUpdateLocations locations: [CLLocation]
    ) {
        guard let location = locations.last else { return }
        latest = location
        locateRequested = false
    }

    func locationManager(
        _ manager: CLLocationManager,
        didFailWithError error: Error
    ) {
        locateRequested = false
        statusText = "Chưa lấy được vị trí. Có thể thử lại."
    }
}
~~~

**Giới hạn mẫu:** code cho thấy separation giữa MapKit UI và Core Location. Nó **chưa xử lý location freshness/accuracy, timeout, cancellation, stale callback, nguồn lỗi cụ thể và concurrency strict của mọi compiler Swift**. Khi dùng Swift mới, cần điều chỉnh actor-isolation/delegate annotations cho SDK/Swift version thực, không suppress cảnh báo isolation mù quáng. Đoạn code không tự hiển thị vị trí lên Map; ViewModel sẽ validate `latest` trước khi đưa vào state.

### 20.3. Reduced Accuracy là lựa chọn thực sự của user

Theo Core Location, nếu `accuracyAuthorization == .reducedAccuracy`, đổi `desiredAccuracy` sang giá trị chính xác cao **không tự làm dữ liệu precise**. Nếu nghiệp vụ thật sự cần precise tạm thời, iOS có API xin temporary full accuracy với purpose key đúng cấu hình và điều kiện; không ép user với nhiều prompts hoặc đưa dữ liệu giảm chính xác vào phép đo cần precision cao mà không báo.

Trong Field Inspection, nếu chỉ cần bản đồ khu vực quanh user, **reduced accuracy có thể đủ**; chi tiết vị trí thiết bị EQ-204 nên đến từ nguồn dữ liệu thiết bị đã được phê duyệt, không phải tự ép user cấp GPS precise.

### 20.4. Khi app vào background

Nếu map chỉ được dùng foreground, không tiếp tục `startUpdatingLocation()` không cần thiết. `requestLocation()` cho nhu cầu một lần có thể phù hợp hơn. Với tracking có lý do nghiệp vụ rõ, cần phân tích Core Location background modes, permission, scheduler, policy và pin trên máy thật; không mặc định `Task.sleep` làm location service chạy mãi.

### 20.5. Các trường hợp phải thử trên iPhone thật

1. Location services của máy bật/tắt.
2. User lần đầu NotDetermined rồi Allow/Deny.
3. Allow WhenInUse với Reduced Accuracy.
4. Thu hồi trong Settings, quay lại app.
5. GPS indoor/offline không có fix mới.
6. Bản đồ được pan trong lúc request location đang chờ.
7. App background/foreground.
8. Process bị kết thúc, mở lại và kiểm quyền thực.
9. Cảnh báo UI khi location trả lỗi/accuracy kém.
10. Không chia sẻ GPS tự động với crash/analytics SDK.

## 21. Kiểm tra độ mới, sai số và nguồn vị trí

### 21.1. Không dùng tọa độ hợp lệ như bằng chứng dữ liệu mới

~~~text
Current time: 09:00:00
Location fix: 08:25:00
Age: 35 minutes
Product policy: chỉ hiển thị "vị trí hiện tại"
                khi fix age <= 60 seconds
~~~

Với dữ kiện **giả định** trên, fix phải là **Stale**, không được gắn là “Tôi ở đây” hiện tại. Có thể vẫn hiển thị **“Vị trí cuối cùng được biết”** với timestamp và disclaimer nếu sản phẩm cho phép.

### 21.2. Android monotonic location age

Android `Location.elapsedRealtimeNanos` dùng clock monotonic tương ứng `SystemClock.elapsedRealtimeNanos()` cho độ tuổi fix trong cùng hệ quy chiếu, tránh clock timezone bị đổi:

~~~kotlin
import android.location.Location
import android.os.SystemClock

fun isRecentLocation(
    location: Location,
    maxAgeMillis: Long = 60_000L
): Boolean {
    val nowNs = SystemClock.elapsedRealtimeNanos()
    val fixNs = location.elapsedRealtimeNanos
    val ageNs = nowNs - fixNs
    if (ageNs < 0L) return false
    return ageNs <= maxAgeMillis * 1_000_000L
}
~~~

**Giả định:** `maxAgeMillis` là số dương, đủ nhỏ để nhân không overflow; production cần validate cấu hình. Nguồn vị trí mock/test có thể được đánh dấu, có thể cần thêm accuracy/validity tests. Đừng đọc `Location.time` rồi so với monotonic clock — hai loại clock khác nhau.

### 21.3. iOS timestamp và validation

`CLLocation.timestamp` là `Date` (wall-clock), không phải monotonic timestamp. Một kiểm tra minh họa:

~~~swift
import Foundation
import CoreLocation

func isRecent(
    _ location: CLLocation,
    now: Date = Date(),
    maxAgeSeconds: TimeInterval = 60
) -> Bool {
    let age = now.timeIntervalSince(location.timestamp)
    return age >= -5 &&
           age <= maxAgeSeconds &&
           location.horizontalAccuracy >= 0 &&
           CLLocationCoordinate2DIsValid(location.coordinate)
}
~~~

Cho phép tối đa 5 giây timestamp tương lai chỉ là **dung sai minh họa**, không phải quy chuẩn. Clock có thể bị thay đổi; với chuỗi thời gian đo độ trễ, nên có clock monotonic riêng và tránh dùng Date để tính duration. Khi `horizontalAccuracy` âm, Core Location có thể biểu thị invalid accuracy, nên không sử dụng làm vòng radius.

### 21.4. Thêm ngưỡng accuracy theo use case

**Fresh** chưa đồng nghĩa **accurate enough**. Một fix 3 giây tuổi nhưng radius 2 km có thể không phù hợp cho phép xác nhận vị trí thiết bị ở cửa. Cần:

~~~text
usable = validCoordinate
         AND freshEnough
         AND accuracyAcceptableForFeature
         AND authorizedWithinRequestedScope
~~~

Giá trị ngưỡng do product/QA đặt theo mục đích; không tự dùng “10m” làm chuẩn cho mọi điện thoại và môi trường.

### 21.5. GPS accuracy circle và uncertainty

Một vòng bán kính theo estimated accuracy **không phải ranh giới chắc chắn**. Không tạo business policy:

~~~text
"Điểm user nằm ngoài vòng nên chắc chắn gian lận."
~~~

Location estimate có sai số, có thể spoof/mock trong môi trường test, và không bảo đảm thiết bị nằm trong vòng trong mọi tình huống. Nếu cần xác thực vị trí cho nghiệp vụ nhạy cảm, phải có thiết kế chống giả mạo, kiểm chứng nhiều tín hiệu và đánh giá pháp lý/đạo đức riêng; map marker không tự là chứng cứ không thể chối cãi.

### 21.6. Location fix không được dùng để sửa domain data tự động

Khi user đứng gần EQ-204:

- Không tự đổi tọa độ EQ-204 thành GPS user.
- Không tự ghi “đã kiểm tra thiết bị” chỉ vì GPS gần đó.
- Không dùng location quyền giảm chính xác làm bằng chứng trong khoảng cách 5 m.

Nếu có chức năng “Đánh dấu vị trí mới của thiết bị”, cần **hành động xác nhận, quyền sửa, độ tin cậy, timestamp, audit và rollback**.

## 22. Quyền riêng tư và tính cần thiết của vị trí

### 22.1. Bốn mục đích xử lý không giống nhau

| Mục đích | Dữ liệu cần? | Cơ chế kiểm soát |
| --- | --- | --- |
| Xem marker thiết bị được giao | Tọa độ thiết bị từ backend | AuthZ thiết bị, không cần GPS user |
| “Vị trí của tôi” | Một location fix gần đúng hoặc chính xác theo nhu cầu | OS permission on demand, freshness |
| Theo dõi hành trình kỹ thuật viên | Chuỗi GPS với time | Yêu cầu nghiệp vụ riêng, thông báo/quyền/retention |
| Gửi analytics map usage | Event tổng hợp | Data minimization; không tự kèm GPS precise |

Một lần user đồng ý **vị trí để đưa camera đến chỗ mình** không tự đồng nghĩa cho phép app **theo dõi GPS nền** hoặc **chia sẻ với SDK marketing**. Phải phân loại mục đích và minh bạch phù hợp với policy/luật.

### 22.2. Giảm dữ liệu ngay từ nguồn

Nếu chỉ cần biết user đang ở khu vực nào:

- Cho chọn thành phố/khu vực thủ công.
- Ưu tiên approximate/reduced accuracy nếu đủ.
- Không gửi raw coordinates lên server khi chỉ cần recenter camera local.
- Tránh lưu location history nếu tính năng không cần.
- Không gửi từng camera pan/zoom và GPS vào crash/analytics SDK.

### 22.3. Business marker cũng có thể nhạy cảm

Vị trí tủ điện, cảm biến an ninh hoặc cơ sở khách hàng có thể là thông tin nhạy cảm của tổ chức. Không để endpoint map `/all-features` trả mọi thiết bị rồi chỉ filter ở client. Backend phải xác thực **account, role, tenant, team và vùng được phép**.

### 22.4. Nên log gì?

~~~text
Map load:
  layer=equipment, resultCount=4,
  latencyBucket=100-250ms,
  cacheHit=true

Avoid logging:
  exact user GPS, raw private polygon,
  unredacted query URLs / authorization tokens,
  IDs nhạy cảm không cần,
  toàn bộ geojson của khách hàng
~~~

Viewport bbox cũng có thể tiết lộ nơi người dùng quan tâm, nhất là khi app gắn với công việc riêng. Telemetry về camera interaction cần được đánh giá riêng, không mặc nhiên thu thập mọi pan.

### 22.5. Quyền bị thu hồi trong lúc map mở

Khi user tắt location trong Settings:

1. Kiểm tra permission lại khi app resume hoặc khi user dùng chức năng.
2. Tắt tracking/location updates theo scope.
3. Nếu có my-location overlay, hủy/ẩn hoặc gắn trạng thái cũ rõ ràng.
4. Giữ bản đồ địa điểm nếu user vẫn được quyền xem.
5. Cho nhập địa chỉ/khu vực thủ công.

**Không spam prompt “Allow location”** mỗi khi user kéo bản đồ. Bản đồ không được biến thành một màn chắn bắt buộc GPS khi nghiệp vụ chỉ cần xem marker.

### 22.6. Attribution và nhà cung cấp bản đồ

Map tiles/styles có thể thuộc Google, Apple hoặc nhà cung cấp thứ ba. Không loại bỏ logo/attribution/copyright bắt buộc, không chụp hàng loạt tiles để tái phân phối, không trộn tile nguồn khác nếu vi phạm điều khoản. Nếu hiển thị dữ liệu doanh nghiệp trên basemap, xác định rõ **nguồn bản đồ** và **nguồn thiết bị**, không gây hiểu lầm một vendor xác nhận vị trí của thiết bị.

## 23. Tìm kiếm địa điểm, geocoding và reverse geocoding

### 23.1. Ba chức năng khác nhau

| Nhu cầu | Loại xử lý | Ví dụ |
| --- | --- | --- |
| Tìm theo tên/địa chỉ | Search/forward geocoding | “Trạm EQ-204” hoặc một địa chỉ |
| Từ tọa độ sang mô tả | Reverse geocoding | “Gần khu vực X” |
| Tính đường đi | Routing/directions | Đường giữa hai điểm theo phương tiện |

Map SDK **render** không tự đồng nghĩa cung cấp mọi search/directions API miễn phí, không giới hạn hay hỗ trợ offline. Kiểm provider, billing, quota, license và vùng hỗ trợ của từng dịch vụ.

### 23.2. Search thiết bị nên ưu tiên dữ liệu nghiệp vụ

Khi user nhập `EQ-204`:

~~~text
Search Input -> EquipmentRepository.searchById/title
   -> response xác thực theo account/team
   -> selectedEquipmentId = EQ-204
   -> one-time camera command to equipment position
~~~

Không đưa mã thiết bị nội bộ vào dịch vụ public geocoding nếu không cần thiết. Geocoding public phù hợp địa chỉ/POI theo contract của provider; search dữ liệu doanh nghiệp nên ở backend/app repository.

### 23.3. Reverse geocoding không bảo đảm địa chỉ chính xác tuyệt đối

Một tọa độ có thể trả nhiều khả năng:

- Địa chỉ gần nhất, không phải đúng tòa nhà.
- Đường lân cận.
- Tên khu vực/vùng hành chính.
- Không tìm thấy gì.

Nếu ứng dụng chỉ cần user biết “đang ở gần đây”, hãy hiển thị **“Địa chỉ tham khảo”** và cho user chỉnh; không tự ghi kết quả reverse geocode vào trường địa chỉ pháp lý của phiếu mà không có xác nhận.

### 23.4. Không gọi geocoder cho mọi camera move

Nếu user kéo bản đồ 300 frame/s và app gọi reverse geocode từng frame, sẽ gây tải mạng/quota và rủi ro riêng tư. Chỉ gọi khi có hành động rõ:

~~~text
User chọn một điểm -> request reverse geocode
User xác nhận -> dùng kết quả
~~~

Hoặc debounce khi user dừng pan và chỉ nếu UI thực sự hiển thị địa chỉ. Cache hợp lệ cần theo điều khoản/retention của nhà cung cấp.

### 23.5. Search suggestion không được điều khiển camera quá sớm

Ví dụ user gõ “EQ-2”, danh sách suggestions cập nhật; không cần recenter map sau từng ký tự. Khi user chọn một kết quả:

- Validate selected ID còn tồn tại/được phép.
- Fetch coordinates có độ tin cậy.
- Gửi camera command một lần, có generation.
- Xử lý lỗi nếu feature bị xóa hoặc location invalid.

### 23.6. Tên địa điểm có thể được định vị/localized

Người dùng có thể tìm tiếng Việt, tiếng Anh hoặc mã kỹ thuật. Tách `title`, `searchTokens`, `description` và `deviceId` nếu cần. Không coi so khớp chuỗi hiển thị là authorization check hay identity.

## 24. Bảo mật lớp dữ liệu vị trí và quyền sở hữu

### 24.1. Backend không được tin bounding box client

Một API:

~~~http
GET /v1/map/features?bbox=...
~~~

cần xác thực user có quyền **từng feature** trong vùng. Chỉ vì client UI hiện đúng khu vực được phân công **không có nghĩa** client không thể sửa bbox để xin dữ liệu khu vực khác.

### 24.2. Bảo mật theo tầng

| Tầng | Cần bảo vệ |
| --- | --- |
| API authentication | Session/token hợp lệ |
| Authorization | Tenant, team, role, device ID, data layer |
| Query constraints | Giới hạn bbox, layer, time range, page size |
| Serialization | Không trả fields nhạy cảm không cần |
| Cache | Scope theo account/tenant, TTL, xóa khi logout/revoke |
| UI | Không render marker đã mất quyền |
| Logs | Redact query auth, location, private polygon |
| SDK credentials | Restrict API keys theo package/signature/API/quota |

### 24.3. Marker title và deep link đều là input không tin cậy

Backend title có thể chứa HTML, chuỗi cực dài hoặc ký tự control. Nếu app hiển thị trong native Text thường an toàn hơn so với WebView HTML chưa sanitize, nhưng vẫn cần giới hạn length và xử lý biểu tượng/font. Khi marker chứa một URL:

- Không tự mở mọi scheme.
- Không truyền token trong query.
- Kiểm allowlist domain/deep link routes.
- Nếu dẫn đến chức năng chỉnh sửa, xác thực quyền ở màn detail/backend.

### 24.4. Vị trí người dùng và vị trí thiết bị khác scope

Không đưa user's GPS vào payload để fetch tất cả thiết bị khi chỉ cần bbox hiện trên screen. Khi user muốn tìm “thiết bị gần tôi”, có thể dùng location fix *trên client* để tạo query **chỉ khi người dùng kích hoạt**, đồng thời xác định liệu server có thật sự cần GPS raw hay chỉ khu vực đã chọn.

### 24.5. Chỉnh marker qua drag cần command xác thực

Nếu admin được kéo marker để đổi vị trí EQ-204:

~~~text
UI drag preview
 -> confirm "Lưu vị trí mới?"
 -> backend update(id, newCoord, expectedVersion)
 -> authZ + validation + audit
 -> server receipt/version
 -> repository cập nhật
~~~

Không tự ghi trực tiếp vào server khi mỗi pixel drag di chuyển. Nếu có người khác chỉnh cùng lúc, dùng version/conflict policy và hiển thị kết quả.

### 24.6. API key không thay role authorization

Key của bản đồ phục vụ dịch vụ map provider, **không cấp quyền xem database thiết bị** của doanh nghiệp. Backend cần token/authorization độc lập. Không đưa API key server unrestricted vào client; không coi một Android-restricted key là secret tuyệt đối.

## 25. Hiệu năng rendering và tải dữ liệu

### 25.1. Theo dõi các chỉ số

| Chỉ số | Ý nghĩa |
| --- | --- |
| Time to first interactive map | Mốc người dùng pan/tap được |
| Time to first meaningful marker | Dữ liệu nghiệp vụ đầu tiên hiển thị |
| Marker count / cluster count | Độ lớn dataset đang render |
| Frame jank during pan/zoom | Độ mượt UI |
| Viewport fetch count / latency | Chi phí request |
| Cache hit rate | Tỷ lệ có local data đúng scope |
| Memory/CPU | Chi phí marker icons, tile layers, bitmaps |
| Data freshness | Độ mới của feature/location |
| Battery while following location | Chi phí sensor + map rendering |

**Không tự đặt một ngưỡng chung “60 FPS trên mọi máy” thành cam kết khi chưa có thiết bị/điều kiện test**; thay vào đó xác định budget theo model/OS mục tiêu và đo với release-like build.

### 25.2. Các cách giảm tải

1. Viewport filtering trước khi render.
2. Cluster ở mức zoom thấp.
3. Diff theo ID/version, không recreate tất cả markers.
4. Giới hạn size của icon textures và cache có quota.
5. Debounce camera idle requests.
6. Gộp updates cùng frame khi có realtime feed.
7. Tách xử lý geometry/indexing khỏi UI thread khi nặng.
8. Giảm polygon vertices theo tolerance có kiểm soát.
9. Cache có TTL/ETag và scope theo tenant.
10. Không liên tục cập nhật camera khi chỉ có status thay đổi.

### 25.3. Icon và hình ảnh bản đồ

Custom marker bitmap lớn có thể làm tăng GPU memory/texture upload. Ưu tiên icon kích thước hợp lý theo mật độ màn hình, tái sử dụng assets, preload có giới hạn và kiểm tình trạng khi có hàng nghìn markers. Không download logo từng marker cùng lúc từ một endpoint không có cache/quota.

### 25.4. Giới hạn polygon

Một GeoJSON polygon với 200.000 vertices có thể block main thread khi parse/build renderer. Đặt giới hạn payload/geometry, dùng simplified representations theo zoom, pagination hoặc vector tile layer có phép cấp phù hợp. Nếu vùng có ranh giới cần pháp lý chính xác, giữ dữ liệu gốc riêng và render bản giản lược có thông báo rõ nếu cần.

### 25.5. Map re-render không nên tạo network calls

~~~text
Correct:
  UI renders MapScreenState snapshot.
  ViewModel owns repository and data lifecycle.
  Effects react to explicit requests.

Risky:
  for every recomposition:
      fetchFeatures()
      requestLocation()
      animateCamera()
~~~

Trên SwiftUI, `body` có thể được tính lại thường xuyên; trên Compose, recomposition cũng có thể xảy ra nhiều lần. Data load và permission requests phải gắn lifecycle/intent, không chạy thẳng như side effect của render.

### 25.6. Kiểm tra trên thiết bị thật

- Android máy phổ thông và cao cấp theo product target.
- iPhone/iPad của OS tối thiểu và phiên bản mới.
- Zoom rất thấp và rất cao.
- 5, 500, 5.000 và 20.000 features **nếu sản phẩm hỗ trợ quy mô đó**.
- Lớp polygon dày, map tiles từ mạng yếu.
- Pan/zoom liên tục rồi mở bottom sheet.
- Screen rotate/split view, background/resume.
- Location enabled/disabled, battery saver.

Test load với fixture lớn cần **số liệu thật**, không chỉ unit test của data layer.

## 26. Khả năng tiếp cận, localization và UX bản đồ

### 26.1. Không buộc người dùng phải chọn điểm nhỏ trên map

Người dùng hỗ trợ screen reader, bàn phím hoặc người khó điều khiển tay vẫn cần:

- **Danh sách thiết bị đồng bộ với bản đồ**, có tên, trạng thái và action.
- Ô tìm kiếm theo mã/tên.
- Nút “Hiện tất cả”, “Vị trí của tôi”, “Bật lớp” có label rõ.
- Touch targets đủ lớn trên nhiều kích thước màn hình.
- Không dùng gesture phức tạp làm cách duy nhất để mở phiếu.

### 26.2. Label phải mang ý nghĩa

Sai:

~~~text
Marker đỏ
Pin 1
~~~

Đúng hơn:

~~~text
EQ-710 — Cảm biến 710 — Cảnh báo.
Nhấn để xem phiếu.
~~~

Màu/chấm cảnh báo có thể bổ sung nhưng không thay text. Nút list cần thể hiện `selectedEquipmentId` nếu user chọn từ map.

### 26.3. Hai chiều map/list

~~~text
Tap marker EQ-204 -> selectedID=EQ-204 -> list highlights EQ-204
Tap list EQ-310   -> selectedID=EQ-310 -> optional camera command
~~~

Đừng để map và list giữ hai selected IDs riêng rồi bất đồng khi user chuyển tab. Nếu feature đang bị filter ra, quyết định rõ “bỏ filter để xem item” hoặc “đây là item ngoài bộ lọc”, không âm thầm điều hướng sai.

### 26.4. Ngôn ngữ, múi giờ và đơn vị

- Tên/tình trạng thiết bị có thể dịch/localize, nhưng ID không nên thay đổi.
- Timestamp “Cập nhật lần cuối” có timezone/locale đúng.
- Khoảng cách mét/km/mi tùy user settings; **không** hiển thị kinh độ/vĩ độ thập phân như khoảng cách.
- RTL: controls/list/navigation cần layout phù hợp; kinh độ âm và số đo cần format rõ.
- Dynamic Type/font scale không được che lớp chọn và action retry.

### 26.5. Bản đồ mất mạng khác dữ liệu không có

Nếu tiles không tải được nhưng local features vẫn sẵn:

~~~text
Thông báo: "Không tải được nền bản đồ.
Các điểm đã lưu vẫn hiển thị trong danh sách."
[Xem danh sách] [Thử lại]
~~~

Nếu backend không có features hợp lệ:

~~~text
"Không có thiết bị trong vùng/bộ lọc đang chọn."
~~~

Hai lỗi trên không giống nhau. **EmptyState ≠ NetworkError ≠ Forbidden ≠ CachedData**.

### 26.6. Ký hiệu bản đồ và thông tin pháp lý

Các nguồn bản đồ yêu cầu attribution/copyright riêng. Không đặt bottom sheet che logo/attribution hoặc xóa UI bản quyền bằng custom overlay. Nếu sản phẩm dùng dữ liệu cảnh báo an toàn, có thể cần nhãn **“bản đồ tham khảo, kiểm tra quy trình hiện trường”** theo yêu cầu tổ chức; không khẳng định hình vẽ đủ chính xác cho dẫn đường an toàn.

## 27. Lifecycle, process death và tái tạo bản đồ

### 27.1. Các trạng thái cần giữ khác nhau

| Trạng thái | Cần lưu dài hạn? | Ví dụ |
| --- | --- | --- |
| selectedEquipmentId | Tùy UX, thường lưu snapshot UI | “EQ-204 đang chọn” |
| camera position | Snapshot nhỏ nếu muốn khôi phục | center/zoom/bearing/tilt |
| visible layer toggles | Có thể lưu trong preferences | equipment=true, route=false |
| map SDK object | **Không** | GoogleMap/MKMapView |
| location permission | **Không coi local cache là nguồn sự thật** | Phải kiểm OS |
| current location fix | Chỉ theo nhu cầu, freshness/retention rõ | Không tự sống mãi qua process death |
| geodata cache | Có nếu user có quyền/retention hợp lệ | Room/SwiftData records |
| in-flight HTTP tasks | Không | Fetch lại theo request key |

### 27.2. Android Compose

`rememberCameraPositionState` giữ camera trong scope Composable và có cơ chế lưu/khôi phục phù hợp với Compose state; nhưng nếu app cần persistence vượt process/kịch bản đặc biệt, hãy **snapshot các số nguyên thủy**, validate và khởi tạo camera một lần. Với ViewModel:

- User gestures → cập nhật UI state có debounce/throttle.
- Camera command → chuyển thành một event một lần có ID.
- Markers từ repository → cập nhật nhưng không reset camera.
- Location request → cancel/cleanup khi owner rời màn theo policy.

Không gắn `rememberCameraPositionState` với một data entity persistent hoặc serialize toàn bộ framework object.

### 27.3. iOS SwiftUI

`MapCameraPosition` lưu bằng `@State` trong một SwiftUI view/lifecycle thích hợp. Nếu scene bị destroy hoặc app process chết, có thể lưu region snapshot vào app state nếu muốn; không giữ `MKMapView` và annotation object trong SwiftData.

Nếu app hỗ trợ multiwindow/iPad, hai scenes có thể có **hai camera positions và hai selected IDs**. Không dùng singleton camera toàn app khiến một cửa sổ pan thì cửa sổ kia nhảy, trừ khi sản phẩm có chức năng đồng bộ camera được thiết kế rõ.

### 27.4. Khi app đang lấy vị trí thì bị đưa vào nền

~~~text
T0: user bấm "Vị trí của tôi"
T1: permission đã được cấp, location request bắt đầu
T2: user chuyển app vào background
T3: callback location đến
~~~

Với map chỉ cần foreground, nên quản lý cancellation/owner. Nếu callback đến muộn khi user đã quay sang phiếu khác, dùng **request/session ID** để không tự đưa camera của màn hình mới tới vị trí từ request cũ.

### 27.5. Khi process chết trong lúc fetch dữ liệu viewport

~~~text
Viewport A request #41 in flight
Process killed
App restart
Saved camera snapshot = viewport A
Cache v7 available
~~~

Sau restart:

1. Tái tạo UI state nhỏ.
2. Kiểm account và quyền hiện tại.
3. Render cache hợp lệ với nhãn dữ liệu nếu cần.
4. Fetch viewport A lại nếu có mạng.
5. Không mong request cũ hay Map SDK instance sống qua process death.

### 27.6. Không phân biệt camera restoration với geodata freshness sẽ gây sai

Camera có thể phục hồi chính xác góc nhìn user yêu thích, nhưng **tọa độ thiết bị trong cache có thể đã cũ**. Đừng dùng “khôi phục map thành công” như bằng chứng dữ liệu vị trí còn mới.

### 27.7. Split-screen/tablet và map resizing

Khi màn hình đổi kích thước:

- Camera viewport bounds thay đổi dù center/zoom có thể giữ.
- Cần tính lại bbox/load khi resize ổn định.
- Tránh camera auto-fit vô hạn theo layout.
- Sidebar/bottom sheet có thể che marker; fit bounds với padding phù hợp.
- Đảm bảo map/list selection liên tục.

## 28. Chiến lược kiểm thử với dữ liệu giả

### 28.1. Fake repository quan trọng hơn fake map SDK

Có thể unit test domain mà không mở renderer:

~~~kotlin
interface MapFeatureRepository {
    suspend fun getFeatures(
        bounds: GeoBounds,
        status: EquipmentStatus?
    ): List<EquipmentPin>
}

data class GeoBounds(
    val west: Double,
    val south: Double,
    val east: Double,
    val north: Double
) {
    init {
        require(listOf(west, south, east, north).all {
            it.isFinite()
        })
        require(west in -180.0..180.0)
        require(east in -180.0..180.0)
        require(south in -90.0..90.0)
        require(north in -90.0..90.0)
        require(south <= north)
    }

    fun contains(p: GeoPoint): Boolean {
        val latOk = p.latitude in south..north
        val lonOk = if (west <= east) {
            p.longitude in west..east
        } else {
            p.longitude >= west || p.longitude <= east
        }
        return latOk && lonOk
    }
}

class FakeFeatureRepo(
    private val all: List<EquipmentPin>
) : MapFeatureRepository {
    override suspend fun getFeatures(
        bounds: GeoBounds,
        status: EquipmentStatus?
    ): List<EquipmentPin> = all.filter { pin ->
        pin.isValid() &&
        (status == null || pin.status == status) &&
        bounds.contains(
            GeoPoint(pin.latitude, pin.longitude)
        )
    }
}
~~~

Đây là phép membership với các tọa độ đã chuẩn hóa, phù hợp **fixture đơn giản**. Trong production, bounding box có thể có khoảng longitude không chuẩn hóa, kích thước gần toàn cầu, các điểm seam ±180, projection/hình học phức tạp; server spatial index và geospatial library phải xử lý đầy đủ. Fake test không chứng minh map SDK render đúng tiles.

### 28.2. Test antimeridian

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class GeoBoundsTest {
    @Test
    fun crossingDateLineIncludesBothSides() {
        val b = GeoBounds(
            west = 170.0,
            south = -10.0,
            east = -170.0,
            north = 10.0
        )
        assertTrue(b.contains(GeoPoint(0.0, 175.0)))
        assertTrue(b.contains(GeoPoint(0.0, -175.0)))
        assertFalse(b.contains(GeoPoint(0.0, 0.0)))
    }
}
~~~

Test này chứng minh **logic bbox**, không chứng minh MapKit/Google Maps luôn render một polyline qua dateline theo đường ngắn nhất. Cần test renderer/thật cho geometry đặc biệt.

### 28.3. Test giá trị 0 là hợp lệ

~~~kotlin
@Test
fun zeroCoordinateIsNotMissing() {
    val zero = GeoPoint(0.0, 0.0)
    assertTrue(
        GeoBounds(-1.0, -1.0, 1.0, 1.0)
            .contains(zero)
    )
}
~~~

Nếu hệ thống dùng `(0,0)` làm sentinel “không có dữ liệu”, một feature hợp lệ ở tọa độ đó sẽ bị mất. Nên dùng optional/null/error type rõ.

### 28.4. Test request generation

~~~kotlin
data class ViewportRequest(
    val generation: Long,
    val bounds: GeoBounds,
    val filter: EquipmentStatus?
)

fun acceptResult(
    responseGeneration: Long,
    currentGeneration: Long
): Boolean = responseGeneration == currentGeneration
~~~

Hai giá trị equal là điều kiện tối thiểu trong unit test; production còn cần kiểm **account, filter, layer và viewport key** vì generation có thể reset qua các owner/process. Request #41 không được ghi đè #42 dù #41 trả thành công sau.

### 28.5. Fake location source

~~~kotlin
sealed interface LocationResult {
    data class Fix(
        val point: GeoPoint,
        val accuracyMeters: Double,
        val ageMillis: Long
    ) : LocationResult
    data object Denied : LocationResult
    data object Unavailable : LocationResult
    data object Timeout : LocationResult
}

interface CurrentLocationSource {
    suspend fun locateOnce(): LocationResult
}

class FakeCurrentLocation(
    private val answer: LocationResult
) : CurrentLocationSource {
    override suspend fun locateOnce() = answer
}
~~~

Với fake này, có thể test UI:

- Denied → không mở location mode, map tiếp tục hoạt động.
- Unavailable → hiển thị “Không thể lấy vị trí” và retry.
- Fix age=35 phút → Stale, không recenter như current.
- Fix accuracy=1.500 m → vòng sai số lớn hoặc fallback theo business policy.
- Timeout → không spinner mãi.

### 28.6. Test lớp dữ liệu với nhiều mức

| Tier | Cần chứng minh | Hạn chế |
| --- | --- | --- |
| Pure unit | GeoBounds, filter, dedup, selection reducer, generation | Không biết SDK vẽ marker thế nào |
| Adapter integration | JSON/GeoJSON parser, database cache, location mapping | Không chứng minh tile API key đúng |
| Android emulator | Map Compose, marker taps, permission, camera lifecycle | GPS accuracy/pin ngoài đời |
| iOS simulator | MapKit SwiftUI, selection, overlays, location simulation | Phần cứng/accuracy iPhone thật |
| Physical devices | Rendering, gestures, screen reader, battery/network | Không bao phủ mọi môi trường địa lý |
| Backend contract | Scope, bbox, paging, auth, stale/revision | Không bảo đảm client UX |

### 28.7. Bằng chứng cần lưu

~~~text
Case ID:
Build/version:
OS/device/emulator:
Map SDK version:
Provider/API config:
Synthetic fixture IDs:
Camera center/zoom/filter/layers:
Permission state:
Network/cache state:
Observed markers/overlays/request IDs:
Expected result:
PASS / FAIL / BLOCKED / NOT_RUN:
Owner and redacted artifacts:
~~~

Không đưa GPS người dùng thật hay dữ liệu vị trí tổ chức nhạy cảm vào issue công khai. Các test coordinates trong bài đều mang tính tổng hợp và không được dùng như dữ liệu hiện trường đã xác minh.

## 29. Ma trận 80 tình huống kiểm thử hồi quy

Mỗi tình huống phải nêu rõ **tier** (unit, emulator/simulator, thiết bị thật, backend) khi thực thi. Các giá trị số (zoom/viewport/số marker) là fixture của ví dụ, không mặc nhiên là chuẩn performance/accuracy.

### 29.1. Tọa độ, GeoJSON và hình học

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-01 | Latitude/longitude 10, 106 | Parse/render đúng tọa độ trong app |
| MAP-02 | GeoJSON [106, 10] | Đổi sang LatLng(latitude=10, longitude=106) |
| MAP-03 | GeoJSON đảo [10, 106] | Contract validator phát hiện/sửa nguồn, không âm thầm vẽ sai |
| MAP-04 | Latitude=91 hoặc -91 | Từ chối dữ liệu domain không hợp lệ |
| MAP-05 | Longitude=181 hoặc -181 | Từ chối hoặc normalize có policy, không bất ngờ |
| MAP-06 | Latitude=NaN hoặc Infinity | Không đưa vào renderer |
| MAP-07 | (0,0) hợp lệ | Không xem như “thiếu tọa độ” |
| MAP-08 | Viewport west=170, east=-170 | Membership/query chia antimeridian đúng |
| MAP-09 | Điểm ở seam ±180° | Không duplicate khi merge hai bbox |
| MAP-10 | Polygon có ring chưa đóng | Validate/normalize theo geometry contract |
| MAP-11 | Polygon có lỗ | Không tô kín vùng lỗ ngoài policy |
| MAP-12 | Polygon self-intersection | Từ chối/sửa theo process, không vẽ như ranh giới chuẩn |

### 29.2. Android Maps Compose và camera

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-13 | Android map start với 4 fixture pins | Render bốn IDs đúng và tiles khi dịch vụ sẵn |
| MAP-14 | Google Maps API key debug hợp lệ | Map hiển thị, không cảnh báo key sai |
| MAP-15 | Signed release key/restrictions | Bản phát hành ký thật hiển thị bản đồ |
| MAP-16 | Không có quyền GPS | Marker từ repository vẫn hiển thị |
| MAP-17 | Tap EQ-204 | selectedID/navigate đúng EQ-204 |
| MAP-18 | Hai markers cùng title | Tap trả ID riêng, không dựa title |
| MAP-19 | Backend cập nhật status EQ-204 | Chỉ style/status đổi, ID giữ |
| MAP-20 | User pan rồi data refresh | Camera không giật về initial center |
| MAP-21 | Nhấn “Xem tất cả” | Camera fit markers với padding phù hợp |
| MAP-22 | Không có markers | Giữ camera/default hợp lý, không crash |
| MAP-23 | Chỉ một marker | Camera dùng zoom thích hợp, không fit bounds lỗi |
| MAP-24 | Bật/tắt route/zone/circle | Overlays không bị nhân đôi hoặc mất selection |

### 29.3. iOS MapKit và lifecycle

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-25 | SwiftUI Map iOS target được hỗ trợ | MapKit mở và hiển thị fixture pins |
| MAP-26 | Tap custom Annotation EQ-310 | selectedID đúng, action có accessibility |
| MAP-27 | Marker title trùng | Không mở thiết bị sai |
| MAP-28 | MapPolyline bật/tắt | Đường có điểm đúng, không reset camera |
| MAP-29 | MapPolygon bật/tắt | Vùng đúng, không che action không cần |
| MAP-30 | MapCircle accuracy=1.000 m | Hiển thị khoảng gần đúng, không gán ý nghĩa chắc chắn |
| MAP-31 | SwiftUI body recompute | Không reset camera hoặc tạo network requests lặp |
| MAP-32 | UIKit MKMapView diff annotations | Không remove/add tất cả gây flicker |
| MAP-33 | iPad hai windows | Mỗi scene giữ selectedID/camera đúng scope |
| MAP-34 | iOS scene inactive/active | Location/source lifecycle đúng policy |
| MAP-35 | Process death + camera snapshot | Restore camera/filters nhỏ, không giữ MKMapView object |
| MAP-36 | iOS map khi Location Denied | Hiển thị dữ liệu thiết bị và fallback |

### 29.4. Marker, clustering và overlays

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-37 | Hai thiết bị chung coordinate | Đều giữ IDs riêng; cluster/list hỗ trợ chọn |
| MAP-38 | 5.000 markers ở zoom thấp | Clustering hoặc viewport aggregation theo budget |
| MAP-39 | Tap cluster count 3 | Zoom/list đúng ba IDs được phép |
| MAP-40 | Cluster với filter “cảnh báo” | Count không bao gồm records ngoài filter |
| MAP-41 | Team A không được xem Team B | Marker/cluster không rò thiết bị Team B |
| MAP-42 | Marker bị xóa từ backend | Remove marker/selection an toàn |
| MAP-43 | Marker di chuyển cùng ID | Update position mà không tạo business ID mới |
| MAP-44 | Polyline hai điểm | Vẽ đúng thứ tự geometry |
| MAP-45 | Polyline chỉ một điểm | Không crash/vẽ đường vô nghĩa |
| MAP-46 | Overlay nhiều polygons | Giữ đúng z-order và hit-testing |
| MAP-47 | Accuracy location có radius âm/NaN | Không render Circle không hợp lệ |
| MAP-48 | Geometry 100.000 vertices | Giới hạn/simplify/performance test có số liệu |

### 29.5. Viewport, API và caching

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-49 | Camera pan liên tục | Không fetch cho từng pixel; debounce/idle đúng |
| MAP-50 | Request viewport A trả chậm hơn B | Response A không ghi đè B |
| MAP-51 | Filter đổi khi request đang chạy | Response filter cũ bị bỏ |
| MAP-52 | Layer toggle đổi khi request đang chạy | Request/result key khớp layer hiện tại |
| MAP-53 | Zoom khác nhưng bbox gần giống | Fetch theo policy/zoom bucket đúng |
| MAP-54 | Bbox cắt antimeridian | Backend/client có contract split/wrap |
| MAP-55 | Backend trả duplicate feature IDs | UI dedup, version rule rõ |
| MAP-56 | Backend trả tọa độ invalid | Không render, log sanitized error |
| MAP-57 | Backend trả 0 features hợp lệ | Empty state, không tự coi network error |
| MAP-58 | Backend HTTP timeout | Cache/fallback có trạng thái rõ |
| MAP-59 | Backend cursor paging | Không bỏ/nhân features giữa các pages |
| MAP-60 | Remote realtime event cũ | Không ghi đè version mới của cùng ID |
| MAP-61 | Offline với cache cũ | Hiển thị timestamp/cảnh báo stale theo policy |
| MAP-62 | User chuyển tenant/logout | Cache cũ không lộ marker cho user mới |

### 29.6. Vị trí hiện tại, quyền và dữ liệu cũ

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-63 | Map mở trước khi request GPS | Không hiện system location prompt tự động |
| MAP-64 | Nhấn “Vị trí của tôi”, chưa cấp quyền | Xin đúng thời điểm, rationale phù hợp |
| MAP-65 | Android user chỉ cho approximate | Map hoạt động với fix gần đúng, không ép precise |
| MAP-66 | Android location request trả null | Không thay bằng (0,0), có UX retry |
| MAP-67 | Android cached fix 35 phút | Không gắn “vị trí hiện tại” nếu policy ≤60s |
| MAP-68 | iOS `reducedAccuracy` | Không tự giả vị trí chính xác dù desiredAccuracy cao |
| MAP-69 | iOS user Denied/restricted | Map vẫn xem marker được, nút fallback |
| MAP-70 | User revoke permission trong Settings | App resume kiểm lại, dừng location update |
| MAP-71 | Location fix horizontalAccuracy invalid | Không vẽ vòng bán kính sai |
| MAP-72 | User pan trong lúc “locate me” đang chờ | Camera không giật về vị trí cũ trái UX |

### 29.7. Riêng tư, tiếp cận, tài nguyên và bàn giao

| Mã | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| MAP-73 | User chỉ được xem Team A | API trả đúng scope, không chỉ filter UI |
| MAP-74 | Marker title chứa text không tin cậy | Không chạy HTML/deep link ngoài allowlist |
| MAP-75 | API key client bị trích xuất | Restrictions/API quotas giảm khả năng lạm dụng |
| MAP-76 | Map mất tiles khi mạng yếu | UI có danh sách/cached info, không giả còn nền mới |
| MAP-77 | TalkBack/VoiceOver | Có danh sách/nhãn/action thay cho pin nhỏ |
| MAP-78 | Zoom lớn, nhiều icons | Jank/memory/network đo theo budget trên máy thật |
| MAP-79 | App background/kill rồi restart | Restore camera/selection hợp lý, quyền/data được kiểm lại |
| MAP-80 | Test geodata trên thiết bị thật chưa chạy | Báo NOT_RUN/BLOCKED, không đánh dấu PASS |

### 29.8. Một mẫu Given–When–Expect

~~~text
Case: MAP-50
Given:
  Backend dataset synthetic EQ-204/EQ-310/EQ-502/EQ-710.
  User đang ở viewport A, filter = All.
When:
  Request #41 cho A đang chạy.
  User pan sang viewport B, request #42.
  Response #42 đến trước và được render.
  Response #41 đến sau.
Expect:
  UI tiếp tục hiển thị data thuộc B.
  Request #41 bị bỏ do generation/key cũ.
  Camera giữ vị trí user chọn.
  Không có marker thuộc A bị đưa vào B trái policy.
Evidence:
  VM state, repository trace with synthetic IDs,
  UI screenshot, request generation logs.
~~~

**Không coi “không crash” là PASS** nếu map vẫn vẽ marker sai ID hoặc response cũ ghi đè mới. Với quyền/địa điểm thật, cần kiểm thử trên thiết bị phù hợp nhưng dữ liệu test nên synthetic hoặc đã được bảo vệ.

## 30. Những sai lầm thường gặp khi tích hợp bản đồ

**“Chỉ cần show MapView là đã tích hợp vị trí.”** Sai. Basemap, GPS user, business markers và permission là các nguồn/luồng độc lập.

**“Mọi bản đồ phải xin location permission lúc khởi động.”** Sai. Xem marker thiết bị có thể dùng tọa độ backend mà không biết GPS user.

**“User đã từ chối GPS thì phải khóa toàn bộ màn bản đồ.”** Không cần nếu chức năng xem địa điểm độc lập với vị trí hiện tại; cần fallback đúng.

**“Tọa độ (0,0) nghĩa là dữ liệu bị thiếu.”** Sai. Đây là điểm địa lý hợp lệ; dùng null/error type khi không có fix.

**“GeoJSON coordinates là latitude trước.”** Sai. GeoJSON Point dùng **longitude, latitude**.

**“LatLng sẽ tự sửa mọi tọa độ backend sai, nên không cần kiểm.”** Không nên. Domain phải validate để tránh dữ liệu sai bị render bất ngờ.

**“Mọi latitude WGS84 đều hiển thị được trên Web Mercator tile map.”** Sai. Phép chiếu Web Mercator hạn chế vĩ độ vùng cực.

**“Bbox west > east luôn không hợp lệ.”** Sai. Có thể cắt antimeridian.

**“Tính khoảng cách bằng độ chênh lat/lon rồi xem là mét.”** Sai. Cần geodesic distance/SDK helper thích hợp.

**“Một thiết bị có thể có nhiều tên nên lấy title làm ID cũng được.”** Sai. Dùng ID ổn định, tách identity khỏi display text.

**“Hai markers cùng tọa độ là một thiết bị.”** Sai. Nhiều thiết bị/các tầng tòa nhà có thể chung tọa độ.

**“Cluster count được tính trước auth filter cũng không sao.”** Sai. Có thể rò số thiết bị ngoài quyền user.

**“Tap cluster chọn luôn phần tử đầu danh sách.”** Sai. User có thể muốn xem nhiều thành viên; ID riêng phải được giữ.

**“Polyline nối thẳng các điểm là tuyến đường lái xe hợp lệ.”** Sai. Polyline hiển thị geometry, không phải routing validation.

**“Circle accuracy là vùng chắc chắn GPS user đang nằm trong đó.”** Sai. Đây là ước lượng uncertainty theo OS/source.

**“Một polygon ba đỉnh luôn là vùng hợp lệ.”** Chưa chắc. Có thể self-intersect, sai ring orientation hoặc wrap.

**“Chỉ cần chọn một icon đỏ là đủ báo trạng thái nguy hiểm.”** Sai. Cần label/text, độ tương phản và accessibility.

**“Có marker thì không cần danh sách thiết bị.”** Sai. Người dùng screen reader/khó thao tác map cần phương án list/search.

**“MapCameraPosition là vị trí user.”** Sai. Nó là camera/viewpoint, có thể chỉ tới một điểm bất kỳ.

**“Khi repository trả dữ liệu mới, luôn recenter camera.”** Sai. Gây mất quyền điều khiển khi user pan.

**“Có thể animate camera ngay trong mỗi lần Compose recomposition/SwiftUI body.”** Sai. Side effects cần gắn explicit intent/lifecycle.

**“Mọi camera move phải gọi backend để tải geodata.”** Sai. Cần camera idle/debounce/filter/viewport key.

**“Request #41 trả sau #42 thì cứ dùng response cuối đến.”** Sai. Phải bỏ stale generation.

**“Zoom 13.0001 và 13.0002 nhất thiết phải fetch lại toàn bộ 5.000 markers.”** Không hợp lý nếu cùng zoom bucket/viewport; cần chính sách caching.

**“Clustering ở UI tự khắc giảm network payload.”** Sai. Cần viewport filtering/paging/server aggregation.

**“Cache không có dữ liệu mới vẫn có thể hiển thị như realtime.”** Sai. Có dữ liệu stale phải có thông tin freshness, nhất là location nhạy cảm.

**“Bản đồ nền tự động offline nên tải được không giới hạn tiles.”** Sai. Map vendor có license/cache/offline policy riêng.

**“Không có tile thì mọi thiết bị đã lưu biến mất.”** Không nhất thiết. App có thể hiển thị list và geodata cache hợp lệ, giải thích giới hạn nền bản đồ.

**“Chỉ cần API key của Google Maps là user được đọc mọi dữ liệu thiết bị trong backend.”** Sai. Backend auth/authZ độc lập với map provider key.

**“Ẩn marker Team B ở client là đủ bảo mật.”** Sai. Backend không được trả dữ liệu người dùng không có quyền.

**“User chuyển account vẫn có thể giữ map cache để nhanh hơn.”** Chỉ khi cache được scope/authorize phù hợp; không được để lộ địa điểm từ tenant cũ.

**“API key đã giấu trong local.properties nên không cần restrictions.”** Sai. Client binary có thể bị reverse engineer; phải hạn chế key theo app/signature/API/quota.

**“SDK basemap luôn xác thực độ chính xác vị trí thiết bị của doanh nghiệp.”** Sai. Marker nghiệp vụ lấy từ nguồn riêng, có thể không đúng/cũ.

**“CLLocation.timestamp là monotonic clock giống SystemClock.elapsedRealtimeNanos.”** Sai. Core Location Date là wall-clock; Android elapsedRealtimeNanos là monotonic.

**“Location.getLastLocation chắc chắn đại diện vị trí hiện tại.”** Sai. Cached fix có thể cũ hàng phút/giờ.

**“Location accuracy 100 m được phép dùng làm vị trí chính xác 5 m.”** Sai. Không thu nhỏ uncertainty để phù hợp yêu cầu.

**“User Allow Approximate thì app có thể nâng precise bằng đổi desiredAccuracy.”** Sai. Phải tôn trọng quyền và API permission của OS.

**“Nhấn 'Vị trí của tôi' là đồng ý theo dõi GPS 24 giờ.”** Sai. Mục đích một lần khác với tracking liên tục/background.

**“GPS gần EQ-204 có nghĩa đã kiểm tra EQ-204.”** Sai. Vị trí không tự chứng minh người dùng thực hiện thao tác nghiệp vụ.

**“MapKit/Google Maps API key và SDK version đều không đổi theo năm.”** Sai. Cần đối chiếu tài liệu/compatibility, quota, policy.

**“Dùng Google Maps TileOverlay cho tiles của bất kỳ nguồn nào mà không cần license.”** Sai. Tiles và attribution có quyền sử dụng riêng.

**“Một device flagship đủ đại diện tất cả Android/iOS.”** Sai. Cần kiểm trên thiết bị/OS phân bố theo người dùng mục tiêu.

**“Một screenshot đẹp chứng minh data layer đúng.”** Sai. Cần assert ID, tọa độ, geometry, permissions, cache, auth và request state.

**“Không chạy được test GPS thực vẫn có thể đánh dấu PASS vì simulator chạy.”** Sai. Simulation PASS chỉ chứng minh lớp đã thử; phần cứng cần ghi NOT_RUN/BLOCKED.

## 31. Quy trình triển khai, kiểm thử và checklist phát hành

### 31.1. Quy trình 20 bước

1. **Định nghĩa use case**: user xem những địa điểm nào, có cần GPS, chỉ đường hay offline không?
2. **Chọn provider/SDK** theo nền tảng, license, quota, cost, device support và vùng phủ.
3. **Bật API/billing và hạn chế credentials** đúng package/signature/API.
4. **Định nghĩa schema geodata**: stable ID, GeoPoint WGS84, version, timestamp, status, scope.
5. **Định nghĩa GeoJSON/bbox contract**: thứ tự lon/lat, kinh tuyến 180°, invalid values.
6. **Tách repository, location source và renderer**, không gắn business logic vào MapView.
7. **Tạo map mặc định không cần GPS**, dùng dữ liệu fixture đầu bài.
8. **Render markers theo ID** và định nghĩa action chọn/navigate.
9. **Tạo camera state có owner**: initial/user/explicit command.
10. **Bổ sung visual layers**: polyline, polygon, accuracy circle với dữ liệu có kiểm chứng.
11. **Thêm viewport-driven loading**, debounce/cancel/generation và paging.
12. **Thêm clustering/aggregation** khi số điểm hoặc zoom yêu cầu.
13. **Tạo cache geodata theo tenant/TTL/version**, xử lý offline/cache stale.
14. **Thêm nút “Vị trí của tôi”** với permission on demand/approximate/reduced accuracy.
15. **Kiểm freshness/accuracy**, UI Denied/Unavailable/Stale và follow-mode.
16. **Tạo map/list synchronized selection và accessibility**, không chỉ dựa màu/cử chỉ.
17. **Kiểm authZ và privacy**, không trả địa điểm ngoài quyền hoặc log GPS cần bảo vệ.
18. **Đo performance và camera gesture** trên emulator/simulator và device thật.
19. **Thử process death, background, multiwindow, network loss và account switch**.
20. **Đối chiếu license, API key restrictions, QA evidence và release criteria** trước publish.

### 31.2. Checklist domain/data

- [ ] Tọa độ dùng đúng WGS84, latitude/longitude có tên rõ.
- [ ] GeoJSON [longitude,latitude] không bị đảo.
- [ ] Không dùng (0,0) làm null sentinel.
- [ ] Kiểm invalid numbers trước render.
- [ ] Stable ID cho marker/selection/navigation.
- [ ] Có xử lý antimeridian trong bbox/query.
- [ ] Geometry có validation phù hợp từng loại.
- [ ] Server xác thực tenant/team/role khi trả geodata.
- [ ] Response cũ không ghi đè viewport/filter mới.
- [ ] Data cache có version/timestamp/scope, không giả realtime.

### 31.3. Checklist Android

- [ ] Maps Compose tương thích dependencies/minSdk mục tiêu.
- [ ] Key bị hạn chế theo app signing/package, API, quota.
- [ ] Release signed build hiển thị bản đồ.
- [ ] Map không tự xin location nếu chỉ xem marker.
- [ ] `ACCESS_COARSE_LOCATION` và precise request được xử lý theo policy OS.
- [ ] My Location chỉ bật khi permission hợp lệ.
- [ ] Chạm marker trả đúng equipment ID.
- [ ] Camera không reset theo recomposition/data refresh.
- [ ] Polyline/Polygon/Circle và clustering hoạt động theo scope.
- [ ] Có test máy thật cho accuracy/permission/lifecycle khi cần.

### 31.4. Checklist iOS

- [ ] MapKit for SwiftUI API phù hợp iOS deployment target.
- [ ] `MapCameraPosition` giữ pan/zoom khi view update.
- [ ] Markers/Annotations có ID và action/accessibility.
- [ ] MapPolyline/MapPolygon/MapCircle chỉ render geometry hợp lệ.
- [ ] `MKMapView` nếu dùng có diff/reuse annotations, không recreate vô hạn.
- [ ] `NSLocationWhenInUseUsageDescription` chỉ khi cần Core Location.
- [ ] Reduced Accuracy/Denied/Restricted có fallback.
- [ ] Không bật background updates vô cớ.
- [ ] iPad multiwindow có camera/selection scope rõ.
- [ ] App Privacy/data handling phản ánh vị trí app thực xử lý.

### 31.5. Checklist UI, an toàn và hoạt động

- [ ] Có danh sách thiết bị/song song với map.
- [ ] Labels trạng thái không chỉ dùng màu.
- [ ] Touch targets, VoiceOver/TalkBack và Dynamic Type hợp lệ.
- [ ] Map offline mất tiles vẫn có fallback text/list khi có data.
- [ ] Có timestamp/chú thích nếu geodata cache stale.
- [ ] Không đưa GPS chính xác vào logs/analytics ngoài mục đích.
- [ ] Attribution/logo/terms của tiles được bảo toàn.
- [ ] Feature editing cần xác nhận, version conflict và audit.
- [ ] Marker selection không rò private IDs khi user chuyển tenant.
- [ ] TEST PASS của simulator không bị ghi thành hardware verified.

### 31.6. Tiêu chí chốt cho dự án

~~~text
Render:
  Marker, overlays và selected IDs đúng.

Camera:
  User gestures được tôn trọng, viewport requests có kiểm soát.

Data:
  Backend scope hợp lệ, invalid/stale được xử lý.

Location:
  On-demand permission, approximate/reduced/freshness/accuracy.

Offline:
  Cache business data minh bạch, tiles theo license.

Accessibility:
  Có danh sách/labels/actions, không chỉ pin trên map.

Evidence:
  Unit + platform integration + device + backend tests.
~~~

Nếu chưa có evidence của một lớp bắt buộc, ghi rõ **NOT_RUN/BLOCKED** và xử lý trước release thay vì suy từ một màn map chạy tốt.

## 32. Bài tập thực hành và câu hỏi phản biện

Các bài tập sử dụng **tọa độ và IDs tổng hợp** của Field Inspection. Mỗi bài là một tình huống độc lập; không cộng dồn các bước di chuyển/vị trí của bài khác nếu đề không yêu cầu.

### Bài tập 1 — Thứ tự tọa độ

Backend gửi:

~~~json
{
  "type": "Point",
  "coordinates": [106.008, 10.006]
}
~~~

Hãy viết cách dựng `LatLng` trên Android và `CLLocationCoordinate2D` trên iOS. Nếu code dùng phần tử đầu làm latitude, UI có thể xảy ra điều gì? Cần đặt quy ước tên field ở đâu để tránh sai?

### Bài tập 2 — Không có vị trí và tọa độ (0,0)

Ba record:

~~~text
A: latitude=0, longitude=0
B: latitude=null, longitude=106
C: latitude=95, longitude=106
~~~

Hãy xác định record nào có tọa độ hợp lệ, invalid hoặc thiếu dữ liệu; viết điều kiện validation và không dùng một sentinel gây loại nhầm record A.

### Bài tập 3 — Bbox qua kinh tuyến 180°

~~~text
viewport:
  west=170, south=-10
  east=-170, north=10

P1=(lat=0, lon=175)
P2=(lat=0, lon=-175)
P3=(lat=0, lon=0)
~~~

Hãy cho biết P1/P2/P3 nằm trong viewport hay không và cách chia request thành hai bbox nếu backend chỉ hỗ trợ `west<=east`.

### Bài tập 4 — Phân biệt geometry và tuyến chỉ đường

App có LineString:

~~~text
EQ-204 -> EQ-310 -> EQ-502
~~~

Hãy giải thích tại sao vẽ một `Polyline` qua ba points không chứng minh đó là tuyến ngắn nhất hoặc đường giao thông khả thi. Nếu product yêu cầu ETA theo xe máy/ô tô, cần thêm lớp dịch vụ và những điều kiện gì?

### Bài tập 5 — Identity khi marker đổi trạng thái

Backend gửi EQ-204 status=NeedsInspection, sau đó thành Normal và đổi tọa độ nhẹ. User đang chọn EQ-204 trong bottom sheet.

Hãy thiết kế reducer cập nhật marker mà:

1. selectedID không đổi.
2. Camera không auto-recenter khi user đang pan.
3. Không tạo hai entity chỉ vì tọa độ mới.
4. Nếu backend thu hồi quyền, UI xóa marker/selection đúng.

### Bài tập 6 — Android Google Maps Compose

Bạn cần màn bản đồ hiển thị bốn thiết bị EQ-204, EQ-310, EQ-502, EQ-710. Màn này không cần vị trí người dùng.

Hãy nêu những Composables/fields cần dùng, thứ tự kiểm data, camera ban đầu và vì sao `isMyLocationEnabled=false` là lựa chọn đúng. Khi tap EQ-710 nên truyền dữ liệu gì sang màn chi tiết?

### Bài tập 7 — iOS SwiftUI MapKit

Một SwiftUI `Map` bị reset về center mặc định mỗi khi API cập nhật marker status.

Hãy xác định vấn đề của camera state, đề xuất dùng `@State MapCameraPosition` và phân biệt **user pan** với **app command “Xem tất cả”**. Bài này có cần xin `NSLocationWhenInUseUsageDescription` chỉ để render EQ-204 không?

### Bài tập 8 — Bật/tắt visual layers

Người dùng có:

~~~text
showEquipment = true
showRoute = false
showZone = true
selectedEquipmentId = "EQ-204"
~~~

Khi bật showRoute, mô tả những thành phần sẽ được render và những state nào **không được tự thay đổi**. Nếu một polygon zone che điểm marker, kiểm thử hit-test/z-order ra sao?

### Bài tập 9 — Marker clustering

Trong một viewport có 700 thiết bị, 200 thiết bị trạng thái Alert và 500 Normal. User bật filter chỉ Alert.

1. Cluster count được tính trên bao nhiêu điểm?
2. Nếu backend chỉ trả 150 Alert do user không có quyền xem 50 còn lại, tổng trong UI là bao nhiêu?
3. Tap cluster nên mở thông tin gì?
4. Tại sao không lấy cluster ID thay equipment ID?

### Bài tập 10 — Polygon có lỗ

Backend cung cấp GeoJSON Polygon với một outer ring và một inner ring (lỗ) mô tả sân công cộng không thuộc vùng hạn chế.

Hãy đề xuất cách lưu geometry và render để sân công cộng **không bị tô thành vùng hạn chế**, những validation cần thiết và những trường hợp qua antimeridian cần kiểm.

### Bài tập 11 — Request viewport đến sai thứ tự

~~~text
T0 request #41, bounds A, filter All.
T1 user pan sang B, request #42.
T2 response #42 đến, UI render B.
T3 response #41 đến, chứa thiết bị chỉ thuộc A.
~~~

Hãy mô tả điều kiện discard response, chiến lược cancellation/debounce và tại sao so mỗi timestamp HTTP không đủ để biết response nào hiện hành.

### Bài tập 12 — API paging, authZ và invalid geometry

Backend trả 500 features trong bbox, trong đó:

~~~text
1 record có latitude=999;
1 record có ID trùng;
1 record thuộc tenant khác do lỗi backend;
remaining records thuộc scope hợp lệ.
~~~

Hãy cho biết trách nhiệm của backend/client trong từng lỗi, cách không rò tọa độ tenant khác và cách test trường hợp này. Có được chỉ ẩn record tenant khác ở UI rồi coi hệ thống đã an toàn không?

### Bài tập 13 — Android location approximate

User bấm “Vị trí của tôi” trên Android 12+, app chỉ cần biết khu vực chung. User cho phép `ACCESS_COARSE_LOCATION` nhưng không precise.

Hãy chỉ ra cách ứng dụng xin quyền, cách dùng kết quả, camera/circle, và các điều **không** nên làm (gây áp lực xin FINE, bật tracking nền, ghi vị trí chính xác giả).

### Bài tập 14 — iOS reduced accuracy

User cấp WhenInUse nhưng chỉ cho `reducedAccuracy`. Developer đặt `desiredAccuracy=kCLLocationAccuracyBest` rồi nghĩ rằng đã có GPS precise.

Hãy phân tích vì sao sai và nêu UX nếu business thật sự cần precision cao tạm thời. Khi nào map vẫn hoạt động với reduced accuracy?

### Bài tập 15 — Location freshness

~~~text
now = 09:00:00
fix timestamp = 08:25:00
product maxAge = 60 seconds
horizontalAccuracy = 30m
~~~

1. Fix cũ bao nhiêu phút?
2. Có được gọi “vị trí hiện tại” không?
3. Nếu app có cached fix, hiển thị thông điệp gì?
4. Trên Android nên dùng clock nào khi kiểm age, trên iOS `CLLocation.timestamp` có kiểu gì?

### Bài tập 16 — Bản đồ offline

App có Room/SwiftData cache 4 thiết bị nhưng không có tiles ngoại tuyến được cấp phép. Khi máy mất mạng:

1. Nên giữ/hiển thị gì?
2. Những gì **không nên hứa**?
3. Nếu EQ-710 đã được dời vị trí hai ngày trước nhưng cache cũ, UX cần thông tin gì?
4. Có nên tải hàng loạt tiles từ map provider không có offline license?

### Bài tập 17 — Quyền trên geodata

Kỹ thuật viên thuộc Team A kéo bản đồ ra khu vực của Team B. Client vẫn có endpoint:

~~~http
GET /v1/map/features?west=...&east=...
~~~

Hãy thiết kế backend authorization, giới hạn fields, cache isolation và test attack khi client sửa bbox. Vì sao API key Google Maps không bảo vệ dữ liệu thiết bị nội bộ?

### Bài tập 18 — Accessibility và map/list

Một ứng dụng chỉ vẽ pin màu đỏ/xanh, không có danh sách, và user phải zoom/pan để chọn đúng điểm nhỏ.

Hãy thiết kế ít nhất sáu thay đổi UX/a11y giúp người dùng screen reader, bàn phím, mù màu hoặc font lớn mở được phiếu EQ-204 mà không dựa hoàn toàn vào map gestures.

### Bài tập 19 — Performance và clustering

Một lần pan trên map tạo 80 API requests và UI hiển thị 20.000 markers riêng lẻ. Các markers thường cập nhật status trong realtime feed.

Hãy đề xuất kế hoạch tối ưu **tầng network**, **domain state** và **renderer**, cùng ít nhất năm chỉ số cần đo trên máy thật. Tại sao chỉ tăng CPU/GPU hoặc thêm clustering ở UI không giải quyết hết vấn đề?

### Bài tập 20 — Nghiệm thu toàn bộ Field Inspection

Hãy lập kế hoạch ít nhất **12 ca Given–When–Expect**, bao gồm:

- Android Maps Compose + API key debug/release.
- iOS MapKit annotations/overlays.
- GeoJSON đảo thứ tự/invalid coordinates và antimeridian.
- Marker ID/selection khi status/position thay đổi.
- Cluster và multi-point selection.
- Viewport requests tới sai thứ tự.
- Permission Denied/Approximate/Reduced Accuracy.
- Location stale và no-fix.
- Offline cache và tiles không tải.
- Backend authZ và account switch.
- TalkBack/VoiceOver và performance.
- Process death/multiwindow nếu sản phẩm hỗ trợ.

Với mỗi test, nêu **tier, fixture, build/OS, assertion, data privacy và điều chưa thể kết luận**. Không gọi test simulator là GPS accuracy test của phần cứng thật.

<details>
<summary>Gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1:** GeoJSON `[106.008,10.006]` là longitude=106.008, latitude=10.006. Android `LatLng(10.006,106.008)`; iOS `CLLocationCoordinate2D(latitude:10.006,longitude:106.008)`. Nếu đảo, latitude=106.008 vượt phạm vi và data phải bị reject, không để SDK âm thầm clamp. Định nghĩa DTO schema/API contract và unit tests.

**Bài 2:** A (0,0) hợp lệ; B thiếu latitude, không dùng; C latitude=95 ngoài [-90,90], invalid. Model optional cho missing, validation cho finite/range; không lấy 0 làm sentinel.

**Bài 3:** P1 (175°) và P2 (-175°) thuộc bbox qua antimeridian, P3 (0°) không thuộc. Chia request thành longitude [170,180] và [-180,-170] cùng khoảng latitude [-10,10]; merge/dedup ID ở seam.

**Bài 4:** Polyline chỉ nối geometry theo thứ tự, không tính mạng lưới đường hoặc ràng buộc giao thông. Cần routing engine/service với phương tiện, turn restrictions, road data, time/traffic nếu cần, waypoint order, phí/quota, ETA và kiểm điều khoản.

**Bài 5:** Merge feature theo EQ-204 stable ID và server version. Update status/position, giữ selectedID nếu vẫn được phép; không auto-recenter khi user pan. Nếu auth bị thu hồi, bỏ marker, clear selection và xử lý cache theo policy.

**Bài 6:** Tạo `GoogleMap` + `rememberCameraPositionState`, với `Marker` keyed by ID/`rememberUpdatedMarkerState`. Validate points trước render; camera lần đầu đặt gần fixture; `isMyLocationEnabled=false` vì không cần GPS. Tap chỉ truyền `equipmentId` (EQ-710) sang detail, detail fetch theo auth.

**Bài 7:** Dùng `@State MapCameraPosition` và chỉ set lại khi explicit command; user gesture có quyền sở hữu camera. Nếu chỉ render EQ-204 từ backend, không cần xin location permission. MapKit camera không phải user GPS.

**Bài 8:** Bật showRoute render thêm Polyline; Equipment markers + zone Polygon vẫn giữ; selectedEquipmentId không đổi, camera không reset. Test polygon hit-target và z-order cả khi zone phủ marker, có list fallback để chọn.

**Bài 9:** Filter Alert trong 700 points có 200 candidates, nhưng backend trả đúng **150** đã được phép; UI cluster count tính từ 150, không lộ 50 còn lại. Tap cluster zoom/list member IDs; cluster ID không phải ID thiết bị.

**Bài 10:** Giữ outer/inner rings và hole semantics của GeoJSON, validate closure, ≥3 đỉnh khác nhau, self-intersection/geometry validity, longitude wrap; dùng Map SDK hỗ trợ holes hoặc renderer phù hợp. Không tô kín sân công cộng.

**Bài 11:** Khi #42 là request hiện hành, response #41 bị discard vì generation/key không khớp; cancel #41 khi có thể, debounce camera movement. HTTP timestamp chỉ cho biết thời điểm response đến, không chứng minh kết quả khớp viewport/filter hiện tại.

**Bài 12:** Backend phải **lọc authorization** và không trả record tenant khác; client không nên render record sai scope, phải báo sanitized error/security. Invalid latitude loại, duplicate ID dedup theo version/policy. Không thể chỉ filter trên client vì dữ liệu đã rời server.

**Bài 13:** Xin ACCESS_COARSE_LOCATION on demand; dùng location fix/accuracy đủ cho map overview, vòng sai số phù hợp. Không ép FINE, không theo dõi nền hoặc khai tọa độ chính xác giả. Nếu cần precise nghiệp vụ khác, triển khai request phù hợp Android rules.

**Bài 14:** `desiredAccuracy` là mục tiêu, không vượt `accuracyAuthorization.reducedAccuracy`. Nếu business thật cần precise tạm thời, xem API `requestTemporaryFullAccuracyAuthorization` và purpose key cùng disclosure, đồng thời có fallback Denied. Overview map vẫn hoạt động bằng reduced fix hoặc chọn khu vực thủ công.

**Bài 15:** Age = **35 phút**, vượt 60 giây; không gọi current. Có thể hiển thị “Vị trí cuối cùng lúc 08:25” với UX phù hợp, request fix mới. Android so `elapsedRealtimeNanos` với `SystemClock.elapsedRealtimeNanos()`; iOS `CLLocation.timestamp` là `Date`/wall clock, phải xét clock uncertainty.

**Bài 16:** Giữ marker business đã cache với timestamp và danh sách; không hứa tiles/bản đồ nền sẽ offline nếu provider không có offline feature/license. Khi EQ-710 đã di chuyển, báo cache stale/“chưa thể xác nhận vị trí mới”. Không tự tải hàng loạt tiles trái quyền.

**Bài 17:** Backend xác thực role/team/tenant cho từng record trong bbox, giới hạn fields/paging, log không lộ GPS, cache partition theo account; penetration/security test request khu vực Team B phải không có data nhạy cảm. Maps API key chỉ kiểm sử dụng dịch vụ maps, không thay backend authZ.

**Bài 18:** Danh sách tìm kiếm theo ID/tên; labels trạng thái text; action accessible “Mở phiếu”; touch targets đủ; focus management; contrast/theme; support keyboard; không chỉ dùng màu; sync selection list/map; font scaling/Dynamic Type; offline fallback.

**Bài 19:** Network: viewport idle/debounce, prefetch vừa phải, pagination, cache. Domain: dedup by ID/version, coalesce realtime updates, permission filtering. Renderer: clustering/aggregation, icon reuse, geometry simplify, diff markers. Đo requests/min, p95 fetch, first meaningful marker, jank, memory, CPU, pin. Clustering không giảm server payload tự động.

**Bài 20:** Một bộ nghiệm thu tốt có ca cho Android/iOS render, permission on demand, invalid GeoJSON, dateline, marker selection, cluster, stale viewport, offline, account switch, accessibility, process death và physical location. Mỗi case ghi tier/OS/build/fixture và state/data evidence; simulation PASS không chứng minh GPS accuracy hay pin thực.

</details>

## 33. Tài liệu tham khảo chính thức và cập nhật phiên bản

Các API, chính sách credential, điều khoản tile, quota, SDK versions và cách hệ điều hành cấp quyền **có thể thay đổi theo thời gian**. Những đường dẫn sau là điểm bắt đầu để đối chiếu với phiên bản Android Studio/AGP/Maps Compose/Xcode/iOS và build thực của dự án:

### 33.1. Google Maps và Android

1. **Maps SDK for Android — Maps Compose Library:** https://developers.google.com/maps/documentation/android-sdk/maps-compose
2. **Maps SDK for Android — Overview:** https://developers.google.com/maps/documentation/android-sdk/overview
3. **Google Maps Android Marker Clustering Utility:** https://developers.google.com/maps/documentation/android-sdk/utility/marker-clustering
4. **Maps SDK — Get an API key:** https://developers.google.com/maps/documentation/android-sdk/get-api-key
5. **Google Maps Platform API Security Best Practices:** https://developers.google.com/maps/api-security-best-practices
6. **Android location permissions:** https://developer.android.com/develop/sensors-and-location/location/permissions
7. **Android request location access at runtime:** https://developer.android.com/develop/sensors-and-location/location/permissions/runtime
8. **Android Location APIs overview:** https://developer.android.com/develop/sensors-and-location/location
9. **Google Maps Platform Terms of Service:** https://cloud.google.com/maps-platform/terms

### 33.2. Apple MapKit và Core Location

1. **MapKit for SwiftUI:** https://developer.apple.com/documentation/mapkit/mapkit-for-swiftui
2. **MapCameraPosition:** https://developer.apple.com/documentation/mapkit/mapcameraposition
3. **MKMapView:** https://developer.apple.com/documentation/mapkit/mkmapview
4. **MapKit:** https://developer.apple.com/documentation/mapkit
5. **Core Location:** https://developer.apple.com/documentation/corelocation
6. **CLLocationManager:** https://developer.apple.com/documentation/corelocation/cllocationmanager
7. **CLLocationManager.accuracyAuthorization:** https://developer.apple.com/documentation/corelocation/cllocationmanager/accuracyauthorization
8. **Getting the current location of a device:** https://developer.apple.com/documentation/corelocation/getting-the-current-location-of-a-device
9. **MapKit SwiftUI overlays:** https://developer.apple.com/documentation/mapkit/mapkit-for-swiftui

### 33.3. Định dạng dữ liệu

1. **RFC 7946 — The GeoJSON Format:** https://www.rfc-editor.org/rfc/rfc7946
2. **WGS 84 — EPSG Geodetic CRS concepts:** https://epsg.org/
3. **OpenStreetMap Copyright and License:** https://www.openstreetmap.org/copyright

### 33.4. Khi đọc tài liệu, hãy xác minh

- **Android:** Google Maps/Maps Compose resolved versions, minSdk/AGP/Compose, marker/cluster APIs, location permission theo targetSdk, API key signing/restrictions.
- **iOS:** MapKit for SwiftUI availability, MapCameraPosition APIs, Core Location accuracy authorization, deployment target và strict concurrency của Swift.
- **Data:** thứ tự GeoJSON, geometry validity, bbox/antimeridian, account scope, caching/retention, last sync.
- **Map provider:** license/attribution, tile storage/offline, quota, rate limits, server vs client keys.
- **QA:** physical-device accuracy/latency, camera gestures, access denied, process death, stale caches và performance.

Đây là tài liệu **đào tạo kỹ thuật**, không phải chứng nhận rằng một lớp dữ liệu đã được hiệu chuẩn địa lý, đủ an toàn để dẫn đường hoặc tuân thủ đầy đủ mọi quy định cho tất cả khu vực. Phải đánh giá theo bản build, đối tượng, dữ liệu và điều khoản áp dụng.

## Tổng kết

**Tích hợp bản đồ, marker và lớp dữ liệu vị trí** trong ứng dụng mobile native là bài toán phối hợp **renderer, camera, dữ liệu địa lý, quyền và vòng đời**, không chỉ là đặt vài pins lên một basemap. Android với **Google Maps Compose** và iOS với **MapKit for SwiftUI** đều hỗ trợ marker, annotation và overlays; nhưng **chọn thiết bị theo ID ổn định, giữ camera khi user pan, cập nhật geodata theo viewport và xác thực phạm vi dữ liệu** phải được thiết kế ở lớp app/repository.

Với dữ liệu địa lý, **latitude/longitude WGS84, GeoJSON longitude–latitude, phép chiếu Web Mercator và antimeridian** cần được kiểm tra để tránh marker sai vị trí hoặc bbox mất dữ liệu. Với lớp thiết bị, tuyến khảo sát và vùng hạn chế, cần phân biệt **nguồn dữ liệu, hình học, biểu diễn và mức độ tin cậy**; một polyline không tự là route có chỉ đường và vòng accuracy không phải bằng chứng tọa độ chính xác tuyệt đối. Khi số marker tăng, **viewport filtering/paging, clustering và diff theo ID** giúp giảm tải mà không làm lộ data ngoài quyền.

**Bản đồ không cần tự xin vị trí người dùng.** Chỉ khi chức năng thực sự cần, Android Location và iOS Core Location mới nên yêu cầu quyền theo ngữ cảnh, tôn trọng **approximate/reduced accuracy**, kiểm timestamp/accuracy và có fallback khi Denied hoặc no-fix. Với dữ liệu offline, app có thể lưu **business geodata** đã được phép, nhưng **basemap tiles** cần tuân theo chính sách/giấy phép riêng; mọi cached marker phải có scope và thông tin độ mới khi cần. Bộ kiểm thử phải chứng minh được từ **tọa độ, ID, geometry, camera, quyền, caching, authZ, accessibility và performance** chứ không chỉ thấy màn hình bản đồ mở được. **Một bản đồ đáng tin cậy cho biết rõ nguồn nào tạo ra từng điểm, user có quyền xem gì, vị trí mới đến đâu và điều gì chưa được xác minh.**
