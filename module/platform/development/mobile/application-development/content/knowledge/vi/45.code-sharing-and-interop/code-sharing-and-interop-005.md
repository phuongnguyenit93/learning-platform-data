# Viết plugin hoặc native module cho khả năng chưa có

Ứng dụng dùng chung mã vẫn cần những khả năng do Android, iOS hoặc một SDK chuyên biệt cung cấp. Có lúc thư viện hiện có chưa hỗ trợ thiết bị mới, chưa expose một API vừa được nền tảng thêm, hoặc không đáp ứng yêu cầu về dữ liệu, hiệu năng và phạm vi truy cập. Khi ấy, plugin/native module là một phần sản phẩm phải thiết kế và duy trì: có API cho ứng dụng, implementation native, đăng ký với runtime, cấu hình build, kiểm thử consumer và kế hoạch cập nhật.

Bài thuộc chương **Chia sẻ mã và tích hợp** của học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, xử lý quyền, vòng đời, lưu trữ ngoại tuyến và tác vụ nền; đánh giá khi nào nên chọn giải pháp đa nền tảng. Trọng tâm là **xây một khả năng native còn thiếu thành module có thể tích hợp và phát hành**, không chỉ gọi thử một hàm Kotlin hoặc Swift.

> **Đích kiểm chứng:** Consumer gọi được một contract nhỏ; mỗi nền tảng thực thi đúng ý nghĩa của contract; module được đăng ký và đóng gói đúng; lỗi, giới hạn và phần chưa hỗ trợ được thể hiện rõ; artifact phân phối có bằng chứng kiểm phù hợp.

Các tên ứng dụng, dữ liệu, versions và kết quả trong bài đều là **synthetic**. Code là mẫu học tập, chưa được build/chạy trong lần soạn. API framework, code generation, toolchain và cách đóng gói phải đối chiếu phiên bản thực khi áp dụng. Những đoạn ghi `sketch` hoặc `pseudocode` cố ý mô tả ranh giới thay vì giả cung cấp SDK hoàn chỉnh.

## 1. Mục tiêu và ranh giới của bài

### 1.1. Sau bài học, người học làm được gì?

1. Chứng minh khoảng trống capability trước khi quyết định viết plugin.
2. Chọn package thuần ngôn ngữ dùng chung, plugin nền tảng, native UI component hoặc FFI theo loại công việc.
3. Xác định public API, native core và framework adapter thành các phần có trách nhiệm riêng.
4. Thiết kế request/response nhỏ, có kiểu dữ liệu, giới hạn và mã lỗi ổn định.
5. Tạo cấu trúc plugin Android/iOS và nối đăng ký runtime đúng framework.
6. Triển khai một native operation có I/O mà không block UI thread.
7. Phân biệt schema source, generated bindings và handwritten implementation.
8. Nối một SDK native mới qua adapter có thể fake/test.
9. Đóng gói dependency, cấu hình quyền và resources đủ cho consumer.
10. Kiểm plugin trong một app consumer độc lập, gồm release build.
11. Phát hiện lỗi registration, codec/schema, linking, shrinker và availability.
12. Bàn giao plugin với compatibility matrix, evidence và owner duy trì.

### 1.2. Phần nào chỉ nhắc làm điều kiện đầu vào?

Giao tiếp Kotlin/Swift nói chung và thiết kế API shared có nhiều chi tiết riêng. Bài này chỉ dùng những quy tắc cần để xây module. Quản lý vòng đời, handle, cleanup và callback races được xem là **hợp đồng module phải đáp ứng**, không triển khai lại toàn bộ chuyên đề ownership.

Tương tự, module không thay quy trình ký/phân phối của ứng dụng. Nó cần nói rõ những thay đổi manifest, entitlements, resources và native binaries mà consumer phải kiểm trong bản ký cuối.

### 1.3. Plugin không đồng nghĩa một file bridge

Một plugin tối thiểu có thể chỉ vài chục dòng. Một plugin dùng được trong sản phẩm thường cần nhiều phần:

~~~text
consumer-facing API
  + transport/schema contract
  + native implementation on each supported platform
  + runtime registration
  + build/dependency metadata
  + permission/resource integration instructions
  + example consumer
  + tests and supported-version matrix
  + release and maintenance ownership
~~~

Nếu thiếu registration, code native không được gọi. Nếu thiếu native dependency đúng slice, plugin có thể chạy simulator nhưng archive thiết bị lỗi. Nếu thiếu contract, hai implementation có thể cùng trả success nhưng hiểu kết quả khác nhau.

### 1.4. Những câu hỏi trước khi bắt đầu

| Câu hỏi | Đầu ra cụ thể |
| --- | --- |
| Khả năng thiếu chính xác là gì? | Một use case và giới hạn được duyệt |
| Vì sao chưa dùng thư viện có sẵn? | Gap analysis và lựa chọn đã so |
| Có cần native code thật không? | Lý do liên quan SDK/OS/performance/policy |
| Nền tảng nào thực sự hỗ trợ? | Capability matrix theo OS/device |
| Consumer cần biết gì? | API hẹp và outcomes có nghĩa |
| Ai duy trì sau PoC? | Owner, ngân sách version/testing và release path |

Không dùng mục tiêu “tăng phần trăm native” hoặc “tăng tỷ lệ code share” làm lý do kỹ thuật. Lựa chọn phải giúp tính năng và hệ thống có thể kiểm chứng.

## 2. Chứng minh khoảng trống capability

### 2.1. Từ yêu cầu sản phẩm đến khoảng trống cụ thể

Yêu cầu “hỗ trợ máy quét mới” còn rộng. Cần tách:

~~~text
Device/SDK:
  Which vendor, device model, OS and SDK versions?
Operation:
  Scan one item, continuous scan, configure reader or update firmware?
Input/output:
  Raw barcode, normalized value, image, confidence or device event?
Constraints:
  Offline, latency, privacy, entitlement and deployment limits?
Missing piece:
  No native SDK, no wrapper, wrong wrapper contract or wrong integration?
~~~

Không có native SDK hoặc quyền OS cho phép thì viết bridge không tự tạo capability. Nếu platform cấm một hành vi, plugin cần trả unsupported và sản phẩm cần đường thay thế; không tìm cách bỏ qua sandbox.

### 2.2. Năm lựa chọn trước khi viết mới

| Lựa chọn | Khi hợp lý | Chi phí cần kiểm |
| --- | --- | --- |
| Package shared thuần | Thuật toán/data logic không cần OS-specific API | Performance và runtime constraints |
| Plugin hiện có | Contract, platform support và bảo trì phù hợp | License, maintenance, quyền và dependencies |
| Đóng góp upstream | Thiếu một API nhỏ trong plugin được duy trì | Review/release cadence và ownership |
| Adapter nội bộ | SDK đã có nhưng cần contract của sản phẩm | Native integration và test theo app |
| Plugin riêng | Capability và consumers cần interface/version độc lập | Đóng gói, compatibility và hỗ trợ dài hạn |

Có thể bắt đầu local plugin để chứng minh khả năng rồi tách package khi có consumer thứ hai thật. Tách nhiều packages ngay không làm capability chính xác hơn nếu contract còn đang đổi mỗi ngày.

### 2.3. Không viết plugin chỉ vì thuật toán có bản native

Một phép SHA-256 có thể thực hiện trong nhiều runtime. Nếu dữ liệu đã nằm ở shared layer và throughput đủ, package thuần có thể đơn giản hơn. Native plugin chỉ hợp lý khi có lý do rõ như cần sử dụng native asset catalog, tránh đưa bytes lớn qua bridge, dùng native SDK đã được chuẩn hóa hoặc đáp ứng một contract storage cụ thể.

Ví dụ xuyên suốt sau đây dùng **native asset catalog đã tồn tại trong app** và cần đọc streaming ngay tại nơi nắm file. Đây là giả định kiến trúc của tình huống học tập, không phải khuyến nghị mọi app phải đưa hashing vào native code.

### 2.4. Bản ghi quyết định ngắn

~~~yaml
decisionId: CAP-GAP-012
feature: "inspect digest of an imported app-owned asset"
existingArchitecture: "native platform asset catalogs own file references"
consumerRuntime: "Flutter app-facing code in the primary example"
missingContract: "streaming digest by opaque asset ID and immutable revision"
alternativesReviewed:
  - "shared-language hashing with byte transfer"
  - "existing file plugins with raw path APIs"
  - "small local plugin around native asset resolver"
selectedApproach: "local typed plugin; package later if reuse is demonstrated"
notClaimed:
  - "SHA-256 itself requires a custom plugin"
  - "all storage providers expose stable readable files"
owner: "mobile platform team role"
~~~

Trong dự án thật, alternatives cần evidence và phiên bản thư viện đã đánh giá. Không ghi “không có plugin” chỉ vì một lần tìm kiếm không thấy tên tương tự.

### 2.5. PoC phải kiểm rủi ro lớn nhất

Một PoC chỉ gọi `getPlatformVersion()` thường chưa chạm rủi ro của capability mới. Nếu rủi ro là vendor framework không link trên thiết bị, PoC phải link và gọi SDK trên thiết bị. Nếu rủi ro là truyền file lớn, PoC phải đo native I/O và bridge payload.

Đối với AssetDigest, các câu hỏi PoC là:

1. Native resolver có mở đúng asset/revision mà không nhận arbitrary path không?
2. Có đọc streaming được file lớn trong giới hạn memory không?
3. Hai nền tảng tạo cùng digest cho cùng bytes không?
4. Consumer nhận lỗi có nghĩa khi asset mất hoặc revision đổi không?
5. Release consumer có đăng ký/link module đúng không?

Đây là success criteria có thể đo, khác với “nút demo hiện ra”.

## 3. Tình huống AssetDigest cho FieldArchive Mobile

### 3.1. Bối cảnh nghiệp vụ

**FieldArchive Mobile** dùng Flutter cho phần lớn UI. Nhân viên nhập tài liệu/ảnh khi offline rồi đồng bộ. Android và iOS đã có native asset catalogs quản file app-owned, quota và quyền đọc nguồn ngoài. Shared UI chỉ có opaque asset ID, không nên nhận absolute file path hoặc bytes của toàn bộ tệp.

Sản phẩm cần xác định SHA-256 và byte count của **một revision bất biến** để đối chiếu integrity nội bộ và hỗ trợ protocol upload. Không dùng hash để xác thực người dùng, không coi hai tài liệu cùng hash là cùng quyền truy cập và không xóa original chỉ vì đã tính xong hash.

### 3.2. Dữ liệu fixture

| Thuộc tính | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| App | FieldArchive Mobile | Tình huống học tập |
| Plugin | `asset_digest` | Local plugin được xây |
| Channel base | `com.example.asset_digest/host` | Tên minh họa, cần namespace thật khi dùng |
| Protocol revision | 1 | Hợp đồng transport |
| Asset | `ASSET-240` | Opaque identifier |
| Asset revision | 3 | Revision immutable được yêu cầu |
| Owner | `EDITOR-A / REGION-WEST` | Scope dữ liệu |
| Other account | `EDITOR-B / REGION-EAST` | Negative test |
| Request | `REQ-DIGEST-240-1` | Correlation của một invocation |
| Upload operation | `OP-UPLOAD-240-1` | Logical mutation khác digest request |
| Pending records | 24 | Dữ liệu offline cần giữ |
| Pending originals | 8 | Chưa có server ACK |
| Limit minh họa | 64 MiB | Policy của fixture, không là giới hạn OS |
| Chunk minh họa | 64 KiB | Native read buffer, cần đo thực tế |

Mỗi bài tập sẽ chỉ rõ dữ kiện độc lập. Không cộng số records/originals giữa các lần setup và không dùng ID này như token đăng nhập thật.

### 3.3. Contract nghiệp vụ của digest

~~~text
Input:
  opaque asset ID + requested immutable revision
  request ID for this invocation
  maximum bytes within native policy
Output on success:
  digest algorithm and lowercase hexadecimal digest
  actual byte count read
  asset ID and revision that were inspected
Meaning:
  digest covers exactly the bytes of that immutable revision
No side effects:
  no upload, deletion, account change or new permission prompt
~~~

`requestId` không thay `operationId` của upload. Retry digest có thể có request trace khác, trong khi upload mutation vẫn giữ ID theo protocol. Không trộn hai loại IDs rồi suy exactly-once cho mọi bước.

### 3.4. Những điều implementation chưa được tự hứa

- Không hứa chạy nền bền vững sau process death.
- Không hứa resolve mọi URI/URL bên ngoài như một file app-owned.
- Không hứa snapshot ổn định nếu asset catalog cho phép mutate revision đang đọc.
- Không hứa cancel có thể dừng ngay giữa mọi lần native read.
- Không hứa byte count do client báo là authority của backend.
- Không hứa dùng cùng buffer size sẽ có cùng latency trên Android/iOS.

Các giới hạn này phải có trong API/docs thay vì chỉ xuất hiện sau khi có lỗi production.

### 3.5. Sơ đồ các thành phần

~~~mermaid
flowchart TD
  UI["Flutter feature/use case"] --> API["AssetDigest public Dart API"]
  API --> TRANS["Typed transport adapter"]
  TRANS --> AND["Android plugin entrypoint"]
  TRANS --> IOS["iOS plugin entrypoint"]
  AND --> AK["Kotlin digest service"]
  IOS --> SK["Swift digest service"]
  AK --> AC["Android AssetCatalog adapter"]
  SK --> IC["iOS AssetCatalog adapter"]
  AC --> AF["Authorized immutable asset bytes"]
  IC --> IF["Authorized immutable asset bytes"]
~~~

Native catalog là dependency của app trong tình huống này. Plugin không tự biết database/catalog nội bộ của consumer. Composition root native phải cung cấp adapter đã được kiểm, hoặc package phải định nghĩa storage contract khác rõ ràng.

## 4. Chọn loại module và cơ chế gọi

### 4.1. Plugin method không phải native view

| Nhu cầu | Loại tích hợp thường xem |
| --- | --- |
| Một lần lấy metadata/tính digest | Async method plugin/native module |
| Stream sensor/progress dài hạn | Event API có subscription contract |
| Hiển thị map/camera preview native | Native UI component/platform view |
| Gọi C ABI tính toán nặng | FFI wrapper có ownership/ABI rõ |
| Shared Kotlin gọi platform service | Platform adapter/interface hoặc expect/actual phù hợp |
| JS gọi Android/iOS SDK | Native module theo architecture RN đang dùng |

AssetDigest không cần native UI và không cần giữ camera. Vì thế không yêu cầu Activity/ViewController để thực hiện digest app-owned file. Nếu sau này thêm picker UI, đó là một capability/contract khác cần lifecycle của host UI.

### 4.2. Platform channel và typed generation

Flutter plugin thường nối Dart với platform implementation bằng platform channels; Pigeon có thể sinh bindings typed từ schema. Loại package, plugin platforms và cơ chế đăng ký được tài liệu Flutter mô tả riêng. [Developing packages & plugins](https://docs.flutter.dev/packages-and-plugins/developing-packages)

Bài dùng **MethodChannel truyền envelope nhỏ** để minh họa luồng end-to-end dễ đọc, rồi trình bày cách chuyển contract sang generated bindings. Chọn một cơ chế cho production; không duy trì hai implementation transport chạy song song không có lý do.

### 4.3. Khi nên dùng schema/code generation

Generated bindings hữu ích khi nhiều methods/models, hai phía dễ lệch tên field hoặc cần compile-time interface rõ. Tuy nhiên vẫn phải validate business ranges, asset ownership và outcomes; generator chỉ đảm bảo phần kiểu/schema mà nó hỗ trợ.

Nếu schema source thay, phải regenerate cùng version công cụ và compile mọi target. Sửa generated Kotlin/Swift để build tạm là khoản nợ sẽ bị ghi đè lần sinh sau.

### 4.4. Khi FFI phù hợp hơn

Nếu capability chính là thư viện C/C++ xử lý buffer và cần gọi số lượng lớn với chi phí thấp, FFI có thể hợp lý. Nhưng FFI đưa thêm trách nhiệm về ABI, pointer, buffer lifetime, alignment và thread safety. Nó không tự giải quyết OS permission hoặc native UI.

AssetDigest mẫu sử dụng Java/Swift platform APIs và native catalog sẵn có. Đưa thêm C ABI chỉ để “native hơn” sẽ tăng build matrix mà chưa có lợi ích đo được.

### 4.5. Tránh generic native executor

Không expose API dạng:

~~~text
executeNative(className, methodName, arguments)
readAnyFile(path)
runShell(command)
getSystemObject(name)
~~~

API rộng làm mất capability boundary và khó review quyền. Thay vào đó dùng operation có mục đích: `digestAsset(assetId, revision, limit)`. Native side vẫn validate mỗi request và không tin shared caller chỉ vì ở trong cùng app.

## 5. Thiết kế protocol trước implementation

### 5.1. Envelope request revision 1

~~~json
{
  "protocolRevision": 1,
  "requestId": "REQ-DIGEST-240-1",
  "assetId": "ASSET-240",
  "assetRevision": 3,
  "maxBytes": 67108864
}
~~~

`maxBytes` dùng byte, không KiB/MiB. `67108864 = 64 × 1024 × 1024`. Plugin áp dụng thêm hard limit/policy native; caller không được nâng vô hạn bằng cách truyền số lớn hơn.

### 5.2. Success response

~~~json
{
  "protocolRevision": 1,
  "requestId": "REQ-DIGEST-240-1",
  "assetId": "ASSET-240",
  "assetRevision": 3,
  "algorithm": "sha256",
  "digestHex": "64_LOWERCASE_HEX_CHARACTERS_MEASURED_FROM_BYTES",
  "byteCount": 12582912
}
~~~

Digest placeholder trên không hợp lệ để dùng thật. Parser success phải kiểm kiểu, algorithm, độ dài/hex format, request/asset/revision correlation và byte count trong range. Một map có key `digestHex` nhưng giá trị rỗng không được coi thành công.

### 5.3. Mã lỗi có nghĩa ổn định

| Code | Ý nghĩa cho consumer | Retry mặc định |
| --- | --- | --- |
| `invalid_argument` | Input sai schema/range | Không, sửa caller |
| `protocol_unsupported` | Native không hỗ trợ revision | Không tự fallback cùng request |
| `unsupported` | Platform/capability không có | Dùng product fallback |
| `not_configured` | Native catalog/service chưa được wire | Sửa tích hợp |
| `asset_unavailable` | Asset không mở được trong scope hợp lệ | Theo recovery/data policy |
| `revision_mismatch` | Revision cần không còn đúng/không immutable | Refresh/reconcile có chủ đích |
| `too_large` | Vượt limit được phép | Chọn phương án sản phẩm |
| `busy` | Capacity native đang đầy | Backoff có giới hạn nếu phù hợp |
| `cancelled` | Owner yêu cầu dừng và outcome theo contract | Do owner quyết |
| `io_failure` | Lỗi đọc không thuộc nhóm cụ thể hơn | Theo native classification |
| `internal` | Lỗi không mong đợi đã redacted | Không vòng lặp vô hạn |

Không trả raw exception text cho UI. Native diagnostics có thể giữ cause ở kênh được bảo vệ, còn public details chỉ có safe categories/correlation ID cần thiết.

### 5.4. Availability không phải một boolean toàn cục

~~~json
{
  "protocolRevision": 1,
  "platformImplementation": "android",
  "supportsSha256": true,
  "requiresConfiguredCatalog": true,
  "catalogConfigured": false,
  "maxConcurrentRequests": 1,
  "maxBytes": 67108864
}
~~~

Nền tảng có thuật toán nhưng catalog chưa wire thì operation chưa sẵn sàng. `supported=true` không được dùng để bỏ qua runtime file access, quota hoặc account scope.

### 5.5. Phân biệt invalid input với không được phép

Native có thể tránh lộ sự tồn tại asset của account khác bằng lỗi public chung `asset_unavailable`, trong khi diagnostics nội bộ phân loại đủ để điều tra. Policy đó cần nhất quán trên Android/iOS và không biến mọi programmer error thành “không tìm thấy”.

`assetId` không phải secret chứng minh ownership. Catalog phải resolve theo session/tenant context native đã được xác thực trong kiến trúc app; client không được truyền một chuỗi `owner=A` rồi tự cấp quyền.

### 5.6. Quy tắc numeric và nullability

Protocol cần số nguyên trong range đã định nghĩa. Không làm tròn `assetRevision=3.7` thành 3. Không ép string `"67108864"` thành integer âm thầm. `null`, missing và zero có nghĩa khác nhau và phải được xử lý rõ.

Nếu transport đi qua JavaScript ở framework khác, cần chú ý precision của integer lớn; không tự đem một file length 64-bit bất kỳ qua `Double` rồi bảo toàn mọi bit. Giữ limits trong range hỗ trợ hoặc dùng representation được schema chấp nhận.

### 5.7. Semantics của retry

Digest là operation chỉ đọc nên retry thường không tạo mutation nghiệp vụ. Tuy vậy, asset bytes/revision và ownership có thể đã đổi giữa hai lần. Retry phải dùng revision mong muốn và resolver phải bảo đảm snapshot; không tự dùng revision mới nhất rồi trả dưới request của revision cũ.

Tính lại hash không phải server ACK và không được làm outbox upload thành completed. Khi module được tích hợp vào use case lớn hơn, trạng thái từng bước phải giữ độc lập.

## 6. Tạo skeleton và tổ chức package

### 6.1. Tạo local plugin trong dự án thật

Lệnh minh họa, chỉ chạy khi có workspace/toolchain và quyền tạo package phù hợp:

~~~bash
flutter create \
  --template=plugin \
  --platforms=android,ios \
  --org com.example \
  asset_digest
~~~

Flutter tạo cấu trúc theo template của phiên bản đang cài. Đừng giả mọi template đều dùng cùng layout CocoaPods/Swift Package hay cùng Gradle DSL. Ghi Flutter/Dart, Kotlin/AGP/JDK, Xcode/Swift và deployment targets trước khi sửa generated project.

### 6.2. Cấu trúc có chủ đích

~~~text
asset_digest/
  lib/
    asset_digest.dart
    src/
      model.dart
      platform.dart
      method_channel_asset_digest.dart
      protocol_codec.dart
  android/
    src/main/kotlin/.../
      AssetDigestPlugin.kt
      DigestService.kt
      AssetResolver.kt
      ProtocolDecoder.kt
  ios/
    Sources/asset_digest/              # layout depends on template
      AssetDigestPlugin.swift
      DigestService.swift
      AssetResolver.swift
      ProtocolDecoder.swift
  example/
    lib/
      main.dart
    android/
      ... consumer native bootstrap ...
    ios/
      ... consumer native bootstrap ...
  test/
    protocol_codec_test.dart
    facade_test.dart
  integration_test/
    digest_consumer_test.dart
~~~

Tách core khỏi adapter giúp native unit test không cần khởi động Flutter engine cho mọi test. Cấu trúc chỉ là đề xuất; compiler/package metadata phải theo layout thực của template.

### 6.3. Public exports tối thiểu

~~~dart
// lib/asset_digest.dart
library asset_digest;

export 'src/model.dart'
    show DigestRequest, DigestSnapshot, DigestFailure, DigestFailureCode;
export 'src/platform.dart' show AssetDigest;
~~~

Không export MethodChannel, native paths hoặc internal decoder chỉ vì tiện debug. Consumer cần operation và outcomes, không cần biết transport map keys nếu implementation thay sang generated bindings.

### 6.4. Metadata đăng ký plugin

Excerpt YAML minh họa:

~~~yaml
flutter:
  plugin:
    platforms:
      android:
        package: com.example.asset_digest
        pluginClass: AssetDigestPlugin
      ios:
        pluginClass: AssetDigestPlugin
~~~

`package`/`pluginClass` phải khớp source namespace và class thật. Metadata có mặt không chứng minh plugin đã được link/registered trong custom engine host; cần test consumer path thực.

### 6.5. App bootstrap cung cấp catalog

Native asset catalog của app không thể được plugin tự tìm bằng reflection. Thiết kế một integration point rõ:

~~~text
App native composition root
  -> construct app AssetCatalogAdapter
  -> construct/configure AssetDigest service for the intended engine
  -> register plugin instance with that service
  -> expose Dart API only after bootstrap completes
~~~

Nếu dùng automatic registration, plugin có thể khởi tạo ở state `not_configured` và app cung cấp dependency qua integration API được thiết kế. Không dùng global singleton vô danh làm nơi mọi engine/account lấy cùng resolver mà không kiểm scope.

Bài không cung cấp một class bootstrap dùng được cho mọi host. `example` cần triển khai đúng embedding của app: standard Flutter app khác add-to-app/custom engine. Tài liệu package phải ghi rõ đường được hỗ trợ và cách phát hiện chưa cấu hình.

### 6.6. Không ép consumer làm việc ngoài contract

Nếu plugin yêu cầu consumer sửa generated files, giữ một reference private ở AppDelegate hoặc gọi một thứ tự undocumented, integration sẽ dễ hỏng sau nâng framework. Hãy biến prerequisite thành public native integration API có type/name và test.

Các requirement hợp lệ cần nói rõ: catalog adapter interface, engine scope, init order, supported OS và optional capability. Những thứ không nên yêu cầu: copy secret vào package, tắt sandbox hoặc cho module đọc arbitrary storage.

## 7. Public Dart API và transport adapter

### 7.1. Model request và snapshot

~~~dart
class DigestRequest {
  const DigestRequest({
    required this.requestId,
    required this.assetId,
    required this.assetRevision,
    required this.maxBytes,
  });

  final String requestId;
  final String assetId;
  final int assetRevision;
  final int maxBytes;
}

class DigestSnapshot {
  const DigestSnapshot({
    required this.requestId,
    required this.assetId,
    required this.assetRevision,
    required this.algorithm,
    required this.digestHex,
    required this.byteCount,
  });

  final String requestId;
  final String assetId;
  final int assetRevision;
  final String algorithm;
  final String digestHex;
  final int byteCount;
}
~~~

Đây là immutable snapshots ở Dart. Constructor đơn giản chưa tự đảm bảo mọi invariant; facade/decoder cần validate input và output. Không để consumer tạo success từ một malformed map mà chưa kiểm.

### 7.2. Failure code ở app-facing layer

~~~dart
enum DigestFailureCode {
  invalidArgument,
  protocolUnsupported,
  unsupported,
  notConfigured,
  assetUnavailable,
  revisionMismatch,
  tooLarge,
  busy,
  cancelled,
  ioFailure,
  invalidResponse,
  internal,
}

class DigestFailure implements Exception {
  const DigestFailure(this.code, {this.correlationId});

  final DigestFailureCode code;
  final String? correlationId;

  @override
  String toString() => 'DigestFailure(${code.name})';
}
~~~

`toString()` cố ý không in asset path, owner hoặc bytes. UI map code sang thông báo được localize. Một code mới từ native phải được xử lý theo unknown policy, không map thành success hoặc `cancelled` tùy tiện.

### 7.3. Facade có dependency injection

~~~dart
abstract interface class AssetDigestTransport {
  Future<DigestSnapshot> digest(DigestRequest request);
}

class AssetDigest {
  AssetDigest(this._transport);

  final AssetDigestTransport _transport;

  Future<DigestSnapshot> inspect(DigestRequest request) {
    if (request.requestId.isEmpty || request.requestId.length > 128) {
      throw const DigestFailure(DigestFailureCode.invalidArgument);
    }
    if (request.assetId.isEmpty || request.assetId.length > 128) {
      throw const DigestFailure(DigestFailureCode.invalidArgument);
    }
    if (request.assetRevision < 0 || request.maxBytes <= 0) {
      throw const DigestFailure(DigestFailureCode.invalidArgument);
    }
    return _transport.digest(request);
  }
}
~~~

Dart validation giúp caller nhận lỗi sớm. Native vẫn validate vì transport boundary không được tin tuyệt đối. Giới hạn độ dài/range trong snippet là policy fixture; project cần thống nhất trong schema và contract tests.

### 7.4. MethodChannel implementation

~~~dart
import 'package:flutter/services.dart';

class MethodChannelAssetDigest implements AssetDigestTransport {
  MethodChannelAssetDigest({MethodChannel? channel})
      : _channel = channel ?? const MethodChannel(
          'com.example.asset_digest/host',
        );

  final MethodChannel _channel;

  @override
  Future<DigestSnapshot> digest(DigestRequest request) async {
    try {
      final raw = await _channel.invokeMethod<Object?>(
        'digestAsset',
        <String, Object?>{
          'protocolRevision': 1,
          'requestId': request.requestId,
          'assetId': request.assetId,
          'assetRevision': request.assetRevision,
          'maxBytes': request.maxBytes,
        },
      );
      return decodeDigestSnapshot(raw, request);
    } on PlatformException catch (error) {
      throw mapPlatformFailure(error);
    } on MissingPluginException {
      throw const DigestFailure(DigestFailureCode.notConfigured);
    }
  }
}
~~~

`decodeDigestSnapshot` và `mapPlatformFailure` là các hàm app-owned ở phần tiếp theo. Snippet giả định các model/import được tổ chức như skeleton; chưa là package đã compile. Production có thể chọn phân biệt missing registration với catalog chưa cấu hình thành code khác nếu support cần rõ hơn.

### 7.5. Decoder không ép kiểu âm thầm

~~~dart
DigestSnapshot decodeDigestSnapshot(
  Object? raw,
  DigestRequest request,
) {
  if (raw is! Map) {
    throw const DigestFailure(DigestFailureCode.invalidResponse);
  }

  final revision = raw['protocolRevision'];
  final requestId = raw['requestId'];
  final assetId = raw['assetId'];
  final assetRevision = raw['assetRevision'];
  final algorithm = raw['algorithm'];
  final digest = raw['digestHex'];
  final byteCount = raw['byteCount'];

  final wellTyped = revision is int &&
      requestId is String &&
      assetId is String &&
      assetRevision is int &&
      algorithm is String &&
      digest is String &&
      byteCount is int;

  if (!wellTyped || revision != 1) {
    throw const DigestFailure(DigestFailureCode.invalidResponse);
  }
  if (requestId != request.requestId ||
      assetId != request.assetId ||
      assetRevision != request.assetRevision) {
    throw const DigestFailure(DigestFailureCode.invalidResponse);
  }
  if (algorithm != 'sha256' ||
      !RegExp(r'^[0-9a-f]{64}$').hasMatch(digest as String) ||
      (byteCount as int) < 0 ||
      byteCount > request.maxBytes) {
    throw const DigestFailure(DigestFailureCode.invalidResponse);
  }

  return DigestSnapshot(
    requestId: requestId as String,
    assetId: assetId as String,
    assetRevision: assetRevision as int,
    algorithm: algorithm as String,
    digestHex: digest,
    byteCount: byteCount,
  );
}
~~~

Decoder cố ý kiểm correlation trước khi tạo snapshot. Trong code thực, có thể dùng pattern matching hoặc typed local extraction rõ hơn để tránh cast; cần compile với Dart version đã chọn và tests cho type promotion. Mục tiêu không phải tối ưu số dòng mà là không tin map chỉ vì platform gọi `success`.

### 7.6. Map lỗi ổn định và giữ unknown an toàn

~~~dart
DigestFailure mapPlatformFailure(PlatformException error) {
  final code = switch (error.code) {
    'invalid_argument' => DigestFailureCode.invalidArgument,
    'protocol_unsupported' => DigestFailureCode.protocolUnsupported,
    'unsupported' => DigestFailureCode.unsupported,
    'not_configured' => DigestFailureCode.notConfigured,
    'asset_unavailable' => DigestFailureCode.assetUnavailable,
    'revision_mismatch' => DigestFailureCode.revisionMismatch,
    'too_large' => DigestFailureCode.tooLarge,
    'busy' => DigestFailureCode.busy,
    'cancelled' => DigestFailureCode.cancelled,
    'io_failure' => DigestFailureCode.ioFailure,
    _ => DigestFailureCode.internal,
  };
  return DigestFailure(code);
}
~~~

Nếu details chứa correlation ID, parse theo schema allowlist. Không forward `error.message/details` nguyên vẹn sang UI/analytics vì native SDK có thể chứa path, identifier hoặc payload nhạy cảm.

### 7.7. Consumer gọi theo use case

~~~dart
final snapshot = await digest.inspect(
  const DigestRequest(
    requestId: 'REQ-DIGEST-240-1',
    assetId: 'ASSET-240',
    assetRevision: 3,
    maxBytes: 64 * 1024 * 1024,
  ),
);

// Persist under the same asset/revision only after checking current scope.
// This does not mark OP-UPLOAD-240-1 as acknowledged by the server.
~~~

Use case phải kiểm session/draft hiện tại trước persist/render. Chi tiết cancellation/cleanup thuộc contract lifecycle; ở đây chỉ nhấn rằng plugin success là một bước cục bộ, không phải kết quả toàn bộ upload.

## 8. Native core Android: tách service khỏi Flutter

### 8.1. Resolver contract trước thuật toán

~~~kotlin
import java.io.InputStream

interface ReadAssetLease : AutoCloseable {
    val assetId: String
    val revision: Long
    val declaredByteCount: Long?
    fun openStream(): InputStream
    override fun close()
}

interface AssetResolver {
    fun acquireImmutable(
        assetId: String,
        revision: Long
    ): ReadAssetLease
}
~~~

`ReadAssetLease` là interface của bài, không phải Android SDK. Implementation app-owned cần giữ revision stable trong thời gian lease, kiểm session/tenant và trả stream chỉ cho asset hợp lệ. Nếu không thể đảm bảo immutable bytes, không được gọi output là digest của revision ổn định.

Lease không cấp quyền truy cập rộng qua bridge. Caller chỉ gửi asset ID; native adapter quyết quyền và storage path. File-provider URI, cloud-backed file hay source bên ngoài cần được import/giữ quyền theo storage contract trước đó.

### 8.2. Request và error nội bộ

~~~kotlin
data class DigestCommand(
    val requestId: String,
    val assetId: String,
    val assetRevision: Long,
    val maxBytes: Long
)

data class DigestOutput(
    val requestId: String,
    val assetId: String,
    val assetRevision: Long,
    val algorithm: String,
    val digestHex: String,
    val byteCount: Long
)

class DigestProblem(
    val publicCode: String,
    cause: Throwable? = null
) : Exception(publicCode, cause)
~~~

Public code giữ ổn định; cause chỉ cho diagnostics nội bộ. Không dùng text của `IOException` làm machine contract hoặc UI content. Các lỗi resolver cần map sang danh mục có nghĩa trước khi ra bridge.

### 8.3. Streaming digest service

~~~kotlin
import java.io.IOException
import java.security.MessageDigest

class DigestService(
    private val resolver: AssetResolver,
    private val policyMaxBytes: Long = 64L * 1024L * 1024L
) {
    fun inspect(command: DigestCommand): DigestOutput {
        val limit = minOf(command.maxBytes, policyMaxBytes)
        if (limit <= 0L) throw DigestProblem("invalid_argument")

        try {
            resolver.acquireImmutable(
                command.assetId,
                command.assetRevision
            ).use { lease ->
                if (lease.assetId != command.assetId ||
                    lease.revision != command.assetRevision) {
                    throw DigestProblem("revision_mismatch")
                }
                val declared = lease.declaredByteCount
                if (declared != null && declared > limit) {
                    throw DigestProblem("too_large")
                }

                val digest = MessageDigest.getInstance("SHA-256")
                val buffer = ByteArray(64 * 1024)
                var count = 0L

                lease.openStream().use { input ->
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        if (read == 0) continue
                        if (read.toLong() > limit - count) {
                            throw DigestProblem("too_large")
                        }
                        digest.update(buffer, 0, read)
                        count += read.toLong()
                    }
                }

                val hex = digest.digest().joinToString("") {
                    "%02x".format(it.toInt() and 0xff)
                }
                return DigestOutput(
                    requestId = command.requestId,
                    assetId = command.assetId,
                    assetRevision = command.assetRevision,
                    algorithm = "sha256",
                    digestHex = hex,
                    byteCount = count
                )
            }
        } catch (problem: DigestProblem) {
            throw problem
        } catch (io: IOException) {
            throw DigestProblem("io_failure", io)
        }
    }
}
~~~

Service là code minh họa có interface dependencies chưa cung cấp. Kiểm cancellation/thread interruptions, resolver error mapping, read behavior và policy validation đầy đủ trong implementation thật. Không nuốt lỗi I/O rồi trả digest của prefix đã đọc như digest toàn file.

### 8.4. Vì sao vẫn đếm bytes sau metadata preflight?

`declaredByteCount` có thể vắng hoặc chỉ là metadata chưa đủ tin. Cần kiểm mỗi chunk để không đọc vượt limit thực. Điều kiện `read > limit - count` tránh cộng rồi mới phát hiện overflow khi count/limit lớn.

Nếu đọc lỗi sau 10 MiB của file 12 MiB, không trả success 10 MiB. Output success có nghĩa EOF đạt theo contract, trừ khi module được thiết kế rõ là digest một range riêng. Không thay semantics chỉ để demo hoàn tất.

### 8.5. File thay đổi giữa chừng

Metadata trước/sau cùng size chưa chứng minh bytes không đổi. Hai nội dung khác nhau có thể cùng độ dài; time metadata cũng không là snapshot guarantee. Cần resolver cung cấp immutable revision, lock/snapshot/copy phù hợp storage hoặc primitive native có semantics được xác minh.

Nếu app chưa có cơ chế ấy, ghi blocker kiến trúc. Bridge không thể biến file mutable thành immutable chỉ bằng cách thêm `assetRevision` vào map.

### 8.6. Core service không phụ thuộc MethodCall

Giữ `DigestService` không import Flutter giúp unit test trực tiếp bằng streams và fake lease. Transport adapter chỉ decode, gọi service ở executor phù hợp rồi encode outcome. Khi đổi framework, native core có thể tái sử dụng nếu contract storage/ownership vẫn phù hợp.

Không đưa Dart channel name vào resolver hoặc dùng app UI để format exception từ core. Các layer độc lập làm lỗi dễ phân loại và giúp consumer khác tích hợp cùng capability.

## 9. Android plugin entrypoint và đăng ký runtime

### 9.1. Entrypoint chịu trách nhiệm gì?

~~~text
attach to the intended engine messenger
register the channel/method handler
decode and validate transport arguments
dispatch blocking native work away from UI thread
map typed native output/error to transport
reply on the required platform-thread context
detach safely and stop accepting work under the lifecycle contract
~~~

Ở đây không cần Activity để đọc app-owned asset. Nếu plugin khởi tạo một Activity reference “cho chắc”, nó tăng coupling/lifecycle risk mà không thêm capability.

### 9.2. Decoder Kotlin cho request revision 1

~~~kotlin
fun decodeCommand(arguments: Any?): DigestCommand {
    val map = arguments as? Map<*, *>
        ?: throw DigestProblem("invalid_argument")

    val protocol = map["protocolRevision"]
    if (protocol != 1 && protocol != 1L) {
        throw DigestProblem("protocol_unsupported")
    }
    val requestId = map["requestId"] as? String
        ?: throw DigestProblem("invalid_argument")
    val assetId = map["assetId"] as? String
        ?: throw DigestProblem("invalid_argument")

    fun exactInteger(value: Any?): Long = when (value) {
        is Int -> value.toLong()
        is Long -> value
        else -> throw DigestProblem("invalid_argument")
    }

    val revision = exactInteger(map["assetRevision"])
    val maxBytes = exactInteger(map["maxBytes"])
    if (requestId.isBlank() || requestId.length > 128 ||
        assetId.isBlank() || assetId.length > 128 ||
        revision < 0L || maxBytes <= 0L) {
        throw DigestProblem("invalid_argument")
    }
    return DigestCommand(requestId, assetId, revision, maxBytes)
}
~~~

Decoder không nhận `Double` rồi `toLong()` vì như vậy `3.7` có thể thành revision 3. Với typed generation, compiler giảm phần casting nhưng range và business validation vẫn cần.

### 9.3. Entry class sketch

~~~kotlin
class AssetDigestPlugin : FlutterPlugin, MethodCallHandler {
    private var channel: MethodChannel? = null
    private val main = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private var service: DigestService? = null

    // Native host calls this through the documented bootstrap route.
    fun configure(resolver: AssetResolver) {
        check(service == null) { "already configured" }
        service = DigestService(resolver)
    }

    override fun onAttachedToEngine(
        binding: FlutterPlugin.FlutterPluginBinding
    ) {
        channel = MethodChannel(
            binding.binaryMessenger,
            "com.example.asset_digest/host"
        ).also { it.setMethodCallHandler(this) }
    }

    override fun onMethodCall(call: MethodCall, result: MethodChannel.Result) {
        if (call.method != "digestAsset") {
            result.notImplemented()
            return
        }
        val command = try {
            decodeCommand(call.arguments)
        } catch (problem: DigestProblem) {
            result.error(problem.publicCode, "Request rejected", null)
            return
        }
        val configured = service
        if (configured == null) {
            result.error("not_configured", "Service unavailable", null)
            return
        }
        worker.execute {
            val outcome = runCatching { configured.inspect(command) }
            main.post {
                outcome.fold(
                    onSuccess = { value -> result.success(value.toWire()) },
                    onFailure = { error ->
                        val code = (error as? DigestProblem)?.publicCode
                            ?: "internal"
                        result.error(code, "Digest unavailable", null)
                    }
                )
            }
        }
    }

    override fun onDetachedFromEngine(
        binding: FlutterPlugin.FlutterPluginBinding
    ) {
        channel?.setMethodCallHandler(null)
        channel = null
        // Full implementation ends engine-owned requests by its contract.
        // See lifecycle requirements; this sketch is not a release-ready owner.
    }
}
~~~

Imports FlutterPlugin, MethodChannel, Handler/Looper và Executors được lược để tập trung trách nhiệm. Sketch chưa có bounded queue, engine-generation guard, shutdown/re-attach handling hoặc single-terminal settlement object. Các phần ấy là yêu cầu release ở phần kiểm, không được coi sketch là implementation đầy đủ.

### 9.4. Encode output nhỏ

~~~kotlin
fun DigestOutput.toWire(): Map<String, Any> = mapOf(
    "protocolRevision" to 1,
    "requestId" to requestId,
    "assetId" to assetId,
    "assetRevision" to assetRevision,
    "algorithm" to algorithm,
    "digestHex" to digestHex,
    "byteCount" to byteCount
)
~~~

Không đưa `ByteArray` toàn file vào response. Digest response có kích thước gần như hằng theo file size, còn bytes được đọc native theo chunks. Nếu sau này cần stream media, thiết kế API khác thay vì nhét base64 vào cùng field.

### 9.5. Single worker chưa đồng nghĩa bounded capacity

`newSingleThreadExecutor()` có thể xếp hàng nhiều requests nếu không giới hạn admission. Production cần max concurrent/queued policy: từ chối `busy`, hàng đợi bounded hoặc controller đã thiết kế. Không dùng thread pool để che việc caller bắn vô hạn requests.

Một request duplicate có thể được deduplicate đang chạy hoặc bị từ chối theo contract. `requestId` phải có scope engine/session để không trùng ngoài ý định. Cache digest chỉ hợp lệ theo immutable asset revision và không làm lộ dữ liệu account khác.

### 9.6. Standard app và custom engine

Standard Flutter template thường hỗ trợ generated plugin registration theo metadata. Custom engine/add-to-app có thể cần đường đăng ký khác. Nếu plugin không xuất hiện, kiểm engine thực consumer dùng và generated registration trước khi sửa native service.

Không đăng ký cả tự động lẫn thủ công cùng channel cho một engine mà không hiểu kết quả. Hai handlers cùng tên có thể ghi đè hoặc đưa call tới instance chưa cấu hình; symptoms dễ bị hiểu nhầm là catalog lỗi.

### 9.7. Multi-engine là compatibility case

Mỗi engine có thể có plugin instance riêng. Không giữ messenger/channel của engine đầu tiên trong static variable rồi dùng cho engine sau. Nếu native catalog/service dùng chung, scope quyền và coordination phải được thiết kế rõ; engine-specific request routing vẫn tách.

Tài liệu Flutter nhấn mạnh không giả plugin chỉ có một instance và cần giữ state theo engine. [Multiple Flutter instances](https://docs.flutter.dev/packages-and-plugins/developing-packages#supporting-multiple-flutter-instances)

## 10. Native core iOS: giữ cùng semantics bằng API khác

### 10.1. Resolver là protocol native độc lập

~~~swift
import Foundation

protocol ReadAssetLease {
    var assetID: String { get }
    var revision: Int64 { get }
    var declaredByteCount: Int64? { get }
    func openReadHandle() throws -> FileHandle
    func close() throws
}

protocol AssetResolving {
    func acquireImmutable(
        assetID: String,
        revision: Int64
    ) throws -> any ReadAssetLease
}
~~~

Protocol của bài không tự biến external URL thành FileHandle bền vững. App-owned implementation phải đảm bảo asset scope, immutable revision và access lifetime theo storage đã chọn. Nếu cần security-scoped access, nó thuộc adapter native chứ không phải một URL string được Dart gửi vào.

### 10.2. Commands và failures

~~~swift
struct DigestCommand {
    let requestID: String
    let assetID: String
    let assetRevision: Int64
    let maxBytes: Int64
}

struct DigestOutput {
    let requestID: String
    let assetID: String
    let assetRevision: Int64
    let algorithm: String
    let digestHex: String
    let byteCount: Int64
}

enum DigestProblem: Error {
    case invalidArgument
    case protocolUnsupported
    case notConfigured
    case assetUnavailable
    case revisionMismatch
    case tooLarge
    case busy
    case cancelled
    case ioFailure
    case internalFailure
}
~~~

Dùng enum nội bộ giúp mapping lỗi rõ. Public wire code vẫn cần giống Android ở cùng outcome. Không dựa `String(describing: error)` hoặc localized NSError text để tạo API code.

### 10.3. Streaming SHA-256 bằng CryptoKit

~~~swift
import CryptoKit
import Foundation

final class DigestService {
    private let resolver: any AssetResolving
    private let policyMaxBytes: Int64

    init(
        resolver: any AssetResolving,
        policyMaxBytes: Int64 = 64 * 1024 * 1024
    ) {
        self.resolver = resolver
        self.policyMaxBytes = policyMaxBytes
    }

    func inspect(_ command: DigestCommand) throws -> DigestOutput {
        let limit = min(command.maxBytes, policyMaxBytes)
        guard limit > 0 else { throw DigestProblem.invalidArgument }

        let lease = try resolver.acquireImmutable(
            assetID: command.assetID,
            revision: command.assetRevision
        )
        defer { try? lease.close() }

        guard lease.assetID == command.assetID,
              lease.revision == command.assetRevision else {
            throw DigestProblem.revisionMismatch
        }
        if let declared = lease.declaredByteCount, declared > limit {
            throw DigestProblem.tooLarge
        }

        let handle = try lease.openReadHandle()
        defer { try? handle.close() }
        var hash = SHA256()
        var count: Int64 = 0

        while true {
            let chunk = try handle.read(upToCount: 64 * 1024) ?? Data()
            if chunk.isEmpty { break }
            let amount = Int64(chunk.count)
            guard amount <= limit - count else {
                throw DigestProblem.tooLarge
            }
            hash.update(data: chunk)
            count += amount
        }

        let hex = hash.finalize().map {
            String(format: "%02x", $0)
        }.joined()

        return DigestOutput(
            requestID: command.requestID,
            assetID: command.assetID,
            assetRevision: command.assetRevision,
            algorithm: "sha256",
            digestHex: hex,
            byteCount: count
        )
    }
}
~~~

CryptoKit hỗ trợ cập nhật digest theo nhiều khối rồi finalize; ưu tiên API nhận Data thay vì quản pointer nếu không cần. [CryptoKit incremental hashing](https://developer.apple.com/documentation/cryptokit/sha256/update(bufferpointer:))

Snippet cần kiểm availability của CryptoKit/FileHandle APIs theo deployment target. `try?` trong defer rút gọn phần cleanup; production phải giữ diagnostics phù hợp nếu close failure quan trọng, không tự báo mọi cleanup đã được xác nhận. Đây chưa là service cancellation-aware hoàn chỉnh.

### 10.4. Read upToCount không hứa luôn đủ chunk

`read(upToCount:)` đọc tối đa số bytes yêu cầu và có thể trả ít hơn; vòng lặp phải xử lý theo bytes thực. Không giả mọi read đều đúng 64 KiB rồi cộng count bằng buffer capacity. [FileHandle read(upToCount:)](https://developer.apple.com/documentation/foundation/filehandle/read(uptocount:))

Input EOF tạo digest cho toàn bytes đã đọc; input error phải ra failure. Nếu native API trả dữ liệu partial rồi lỗi ở lần tiếp, không trả prefix digest dưới nhãn file complete. Cross-platform tests cần chứng minh cùng semantics cho empty file, short reads và lỗi giữa chừng.

### 10.5. Swift concurrency không tự offload I/O

Gắn `async` vào một method không tự chuyển blocking file read sang background executor. Plugin phải chọn queue/task execution model phù hợp và đáp ứng Swift concurrency checks của toolchain. Không đặt toàn bộ digest service trên MainActor rồi đọc 64 MiB đồng bộ.

Nếu dùng DispatchQueue trong ví dụ, xác định state nào confined trên queue và kết quả nào quay main. Nếu chuyển sang actor/Task, kiểm Sendable và isolation thật; không thêm `@unchecked Sendable` chỉ để compiler im lặng khi chưa có synchronization contract.

### 10.6. Mapping failures không làm mất nguyên nhân

Native boundary có thể map:

~~~text
DigestProblem.tooLarge      -> too_large
DigestProblem.assetUnavailable -> asset_unavailable
Known file access failure  -> asset_unavailable or io_failure by policy
Unknown programmer failure -> internal + restricted diagnostic cause
~~~

Không catch tất cả rồi trả `asset_unavailable`; như vậy lỗi wiring/bug nội bộ bị che thành dữ liệu user mất. Cũng không public error chứa path sandbox, URL signed hoặc toàn NSError userInfo.

### 10.7. Đảm bảo byte parity thay vì code giống nhau

Android dùng InputStream/MessageDigest, iOS dùng FileHandle/CryptoKit. Code khác là bình thường; oracle là cùng immutable bytes → cùng SHA-256 và byte count. Chuỗi hash phải có canonical casing/format theo protocol.

Không hash text sau khi platform tự normalize newline/Unicode nếu contract nói hash raw bytes. File UTF-8 có CRLF khác file LF về bytes; thuật toán đúng phải phản ánh khác biệt ấy. Nếu muốn hash semantic content, đó là contract khác cần canonicalization được quy định riêng.

## 11. iOS plugin adapter và host integration

### 11.1. Entrypoint sketch

~~~swift
import Flutter
import Foundation

public final class AssetDigestPlugin: NSObject, FlutterPlugin {
    private let worker = DispatchQueue(
        label: "com.example.asset_digest.worker",
        qos: .utility
    )
    private var service: DigestService?

    public static func register(with registrar: FlutterPluginRegistrar) {
        let channel = FlutterMethodChannel(
            name: "com.example.asset_digest/host",
            binaryMessenger: registrar.messenger()
        )
        let instance = AssetDigestPlugin()
        registrar.addMethodCallDelegate(instance, channel: channel)
        // Native consumer bootstrap must obtain/configure the intended instance
        // through the documented integration point of the real package.
    }

    func configure(resolver: any AssetResolving) {
        precondition(service == nil, "already configured")
        service = DigestService(resolver: resolver)
    }

    public func handle(
        _ call: FlutterMethodCall,
        result: @escaping FlutterResult
    ) {
        guard call.method == "digestAsset" else {
            result(FlutterMethodNotImplemented)
            return
        }

        let command: DigestCommand
        do {
            command = try decodeCommand(call.arguments)
        } catch {
            result(FlutterError(
                code: publicCode(for: error),
                message: "Request rejected",
                details: nil
            ))
            return
        }
        guard let configured = service else {
            result(FlutterError(
                code: "not_configured",
                message: "Service unavailable",
                details: nil
            ))
            return
        }

        worker.async {
            let outcome = Result { try configured.inspect(command) }
            DispatchQueue.main.async {
                switch outcome {
                case .success(let output):
                    result(output.toWire())
                case .failure(let error):
                    result(FlutterError(
                        code: publicCode(for: error),
                        message: "Digest unavailable",
                        details: nil
                    ))
                }
            }
        }
    }
}
~~~

Đây là sketch minh họa entrypoint, không có đầy đủ bootstrap registry/injection API, capacity guard, engine invalidation và Swift Sendable handling. Compile với Swift mode thực và hoàn thiện contract trước release. Không copy phần comment cấu hình thành một tích hợp đã hoạt động.

### 11.2. Integration API phải có câu trả lời cụ thể

Trong package thật, chọn rõ một đường:

1. Plugin instance được tạo bởi app-native registrar với resolver được inject.
2. Automatic registration tạo instance; một native extension point có kiểm scope cấu hình instance ấy trước use.
3. Plugin tự sở hữu asset catalog theo một public import API được thiết kế riêng.

AssetDigest fixture dùng (1) hoặc (2) tùy host. Nếu chọn (3), import và ownership/storage trở thành thêm API cần kiểm; không giả rằng package có thể đọc catalog riêng của mọi app.

### 11.3. Decoder Swift phải giữ integer semantics

Standard codec có thể chuyển numeric values thành các Foundation representations. Decoder cần kiểm đúng kiểu số nguyên, range và không chấp nhận Boolean như integer chỉ vì bridge dùng NSNumber. Schema-generated bindings có thể giảm logic này nhưng business checks vẫn còn.

Pseudocode kiểm:

~~~text
decode protocolRevision as exact supported integer
require requestId and assetId are nonblank bounded strings
decode assetRevision as exact nonnegative integer
require maxBytes is exact positive integer within supported wire range
reject fractional, NaN, infinity and Boolean values where integer required
construct native DigestCommand only after all checks pass
~~~

Không đưa một Swift cast ngắn `as? Int64` vào mọi deployment rồi giả nó xử lý hết codec variants. Test decoder bằng payload thực từ engine và fixtures malformed.

### 11.4. toWire giữ representation đơn giản

~~~swift
extension DigestOutput {
    func toWire() -> [String: Any] {
        [
            "protocolRevision": 1,
            "requestId": requestID,
            "assetId": assetID,
            "assetRevision": assetRevision,
            "algorithm": algorithm,
            "digestHex": digestHex,
            "byteCount": byteCount
        ]
    }
}
~~~

Không trả native enum, URL, FileHandle hoặc Error object tùy ý qua StandardMessageCodec. Nếu cần details mới, bổ sung schema/version rules và test both sides.

### 11.5. App extension không tự có plugin runtime

Nếu sản phẩm có share extension, không assume Flutter plugin trong host app sẵn có ở extension process. Có thể tái dùng native core bằng native integration khác, nhưng dependencies, API extension-safety, App Group/resource access và lifecycle phải kiểm theo target.

Không link toàn Flutter engine hoặc vendor SDK vào extension chỉ để reuse một helper nếu native core nhỏ có thể tách phù hợp. Lựa chọn cần xem size, extension API restrictions và consumer build graph thực.

### 11.6. Availability và deployment target

Nếu implementation dùng API chỉ có từ OS version nhất định, có ba đường hợp lệ: nâng supported minimum có quyết định sản phẩm, dùng implementation fallback cùng semantics, hoặc trả unsupported cho feature trên OS cũ theo contract. Không gọi API unavailable rồi trông chờ `try/catch` xử lý crash/link issue.

Capability discovery nên phản ánh implementation thực. Có native class trong binary không đồng nghĩa feature sẵn trên mọi thiết bị hỗ trợ app.

## 12. Chuyển từ map protocol sang generated bindings

### 12.1. Schema là nguồn, generated code là output

Pigeon cho phép khai báo Host API và sinh Dart/native bindings. Async annotations và generated signatures thay đổi theo phiên bản, nên cần pin generator/runtime requirements và đọc generated interfaces thực. [Pigeon package](https://pub.dev/packages/pigeon)

Pipeline khái niệm:

~~~text
reviewed schema source
  -> pinned generator invocation
  -> generated Dart + Kotlin + Swift bindings
  -> handwritten native implementation of generated contracts
  -> native and consumer compilation
  -> contract/integration tests
~~~

Không chỉnh generated Dart để nhận một field mà generated Swift chưa biết. Các phía cần được sinh đồng bộ từ cùng schema revision.

### 12.2. Schema sketch cho AssetDigest

~~~dart
import 'package:pigeon/pigeon.dart';

class DigestInputMessage {
  DigestInputMessage({
    required this.requestId,
    required this.assetId,
    required this.assetRevision,
    required this.maxBytes,
  });

  String requestId;
  String assetId;
  int assetRevision;
  int maxBytes;
}

class DigestOutputMessage {
  DigestOutputMessage({
    required this.requestId,
    required this.assetId,
    required this.assetRevision,
    required this.digestHex,
    required this.byteCount,
  });

  String requestId;
  String assetId;
  int assetRevision;
  String digestHex;
  int byteCount;
}

@HostApi()
abstract class AssetDigestHostApi {
  @async
  DigestOutputMessage digest(DigestInputMessage input);
}
~~~

Đây là schema shape minh họa cho Pigeon version hỗ trợ kiểu/annotations ấy. Thực tế cần options/output paths, error policy và generated signature review theo generator đã khóa. Không đặt protocol revision bằng tay vào mọi message nếu generated schema đã được package versioning quản, trừ khi compatibility strategy có lý do.

### 12.3. Async signature không được đoán từ bài cũ

Pigeon đã có thay đổi cách sinh async methods qua các versions. Một bài hướng dẫn dùng callback result ở Kotlin/Swift có thể không khớp generated `suspend`/`async` của version mới. [Pigeon changelog](https://pub.dev/packages/pigeon/changelog)

Cách làm:

1. Khóa generator version trong package/tooling.
2. Sinh bindings trong working tree được kiểm.
3. Đọc interface Kotlin/Swift mà implementation phải conform.
4. Viết adapter theo interface ấy, không theo tên callback tưởng tượng.
5. Compile Android/iOS và app consumer.
6. Lưu version/schema hash vào provenance khi phát hành package.

Không nâng generator trong cùng thay đổi capability lớn nếu không cần; nếu buộc nâng, tách diff generated code và behavior để reviewer hiểu ảnh hưởng.

### 12.4. Generated types không thay public domain model

Có thể giữ `DigestRequest/DigestSnapshot` ở app-facing API rồi map sang generated messages trong transport adapter. Consumer không cần import generated file, nhờ đó thay schema implementation không buộc sửa toàn ứng dụng.

Nếu export generated messages trực tiếp là quyết định có chủ đích, chấp nhận chúng trở thành public compatibility surface và kiểm breaking changes tương ứng. Đừng public chúng vô tình chỉ vì file nằm trong `lib`.

### 12.5. Generator reproducibility

Một kiểm CI có ích là regenerate rồi xác nhận working tree không có diff ngoài dự kiến trong package thật. Nó phát hiện schema và checked-in bindings lệch nhau. Chính sách có commit generated code hay sinh trong build tùy hệ thống, nhưng consumer build không được phụ thuộc một phiên bản generator “latest” không khóa.

Phải xem version requirements của Dart/Flutter/native toolchain. Generator compile thành công không đủ nếu consumer đang dùng runtime cũ không tương thích codec/channel format.

### 12.6. Khi typed schema vẫn chưa đủ

Generated bindings không biết asset ID có thuộc account hiện tại không, revision có immutable không, maxBytes có vượt quota sản phẩm không hoặc operation có được gọi trong context hợp lệ không. Những invariant ấy nằm ở service/resolver/admission policy và test.

Tương tự, một model non-null không chứng minh string là 64 lowercase hex characters. Giữ validation semantics quan trọng ở ranh giới phù hợp dù compiler đã đảm bảo loại `String`.

## 13. Đưa SDK native mới vào module

### 13.1. Giữ vendor SDK phía sau adapter nhỏ

Giả sử sản phẩm sau này cần vendor document inspection SDK chưa có plugin. Không expose vendor class trực tiếp lên Dart. Tạo adapter nội bộ:

~~~kotlin
interface DocumentInspectionEngine {
    fun inspect(input: AuthorizedDocumentInput): NativeInspectionResult
}

class VendorInspectionAdapter(
    private val vendorSdk: VendorSdkFacade
) : DocumentInspectionEngine {
    override fun inspect(
        input: AuthorizedDocumentInput
    ): NativeInspectionResult {
        // Translate app-owned input to the actual vendor SDK.
        // Use only APIs verified against the licensed SDK version.
        return vendorSdk.inspectAuthorizedDocument(input)
    }
}
~~~

`VendorSdkFacade` và tên methods trên là **synthetic seam**, không tuyên bố SDK thật có API ấy. Khi có SDK thực, đọc tài liệu/header/license và tạo PoC đúng interface. Không bịa code gọi vendor classes rồi trình bày như implementation đã chạy.

### 13.2. Checklist đánh giá SDK trước wrapping

| Mục | Cần chứng minh |
| --- | --- |
| Capability | SDK thực hỗ trợ use case và output cần |
| Platform | Android/iOS/device/simulator support thực |
| License | Quyền redistribute binary và dùng trong app phù hợp |
| Dependencies | Runtime libraries, transitive SDKs và conflicts |
| Threading | Queue gọi, callback delivery và reentrancy |
| Data | Có upload/analytics/network mặc định không |
| Availability | OS/device/hardware/entitlement constraints |
| Packaging | AAR/framework/XCFramework/resources/symbols |
| Failure | Error codes, partial result và unsupported behavior |
| Maintenance | Release cadence, security fixes và compatibility |

Không xem wrapper là cách bỏ qua license hoặc privacy behavior của SDK. Consumer của plugin vẫn nhận toàn bộ native dependency surface.

### 13.3. Normalize outputs có chủ đích

Hai SDK nền tảng có thể trả confidence, page count, orientation hoặc error codes khác nhau. Chỉ normalize khi semantics thực sự tương đương. Nếu confidence Android là score 0–100 còn iOS là calibrated probability 0–1, chia 100 chưa chứng minh ý nghĩa giống nhau.

Contract có thể expose capability-specific fields hoặc platform detail có enum/documentation giới hạn. Đừng tạo một `success=true` chung che việc một platform không thực hiện được phần quan trọng của use case.

### 13.4. SDK init và license state

Nếu SDK cần khởi tạo hoặc license activation, tách trạng thái `not_initialized`, `license_unavailable`, `unsupported_device` theo contract phù hợp. Không đưa license secret backend/server credential vào Dart bundle hoặc public plugin source.

SDK key dành cho client có thể không phải secret bảo vệ được khỏi trích xuất; quản theo hướng dẫn vendor và server enforcement nếu có. Cần nói rõ cách consumer cấu hình, environments và failure UX.

### 13.5. Resources và model files

Một SDK có thể cần model ML, config hoặc resource bundle. Kiểm resource có trong final consumer artifact, lookup từ bundle đúng target và hash/version tương ứng. Unit test ở package source có thể tìm file local trong khi installed app không đóng gói file ấy.

Nếu tải model sau cài, cần integrity/version/offline policy riêng. Không đánh module “offline supported” khi lần dùng đầu bắt buộc download mà chưa có fallback được mô tả.

### 13.6. Partial results không là full success

Một inspector có thể xử lý 7/8 pages rồi fail. Contract phải nói partial output có được dùng không, có flag completeness không và consumer có thể tiếp tục nghiệp vụ nào. Không trả một digest/result toàn tài liệu nếu chỉ xử lý prefix.

AssetDigest mẫu chọn all-or-failure cho một immutable byte stream. Khi thêm range/partial capability, đặt API/outcome khác và test riêng để không làm consumer cũ hiểu sai.

### 13.7. SDK callback vào module khác thread

Vendor callback context cần được adapter normalize theo module contract. Đừng cho public consumer phụ thuộc thread ngẫu nhiên của một SDK version. Khi đổi SDK, chạy lại callback/thread tests và admission/cancellation cases liên quan.

Chi tiết ownership/cleanup cần tuân bài chuyên đề vòng đời; điểm ở đây là SDK seam phải làm các điều kiện ấy nhìn thấy trong module review, không giấu hoàn toàn sau một method `run()`.

## 14. Quyền, dữ liệu và bề mặt public của plugin

### 14.1. Plugin không tự sở hữu consent của app

Nếu capability mới cần camera, location hoặc notification, consumer app phải có use case, cấu hình đóng gói và UI permission phù hợp. Plugin cần công bố prerequisites và trả typed outcome khi denied/restricted; không tự mở mọi permission prompt ngay lúc đăng ký engine.

AssetDigest fixture chỉ đọc app-owned asset đã được import, nên không yêu cầu broad storage/photo permission theo quán tính. Nếu resolver đọc source ngoài, trách nhiệm quyền/access thuộc import/storage contract cần kiểm trước khi gọi digest.

### 14.2. Manifest và plist là phần package contract

Một plugin Android có thể đóng góp permissions/components qua manifest merge. Một plugin iOS/SDK có thể cần usage descriptions, entitlements, privacy declarations hoặc resources. Tài liệu tích hợp cần phân biệt phần plugin tự thêm với phần app phải cấu hình.

Không tự thêm quyền rộng để hỗ trợ mọi use case tương lai. Mỗi declaration cần feature owner và lý do. Consumer phải inspect final signed artifacts khi đưa plugin vào release, vì file plugin source không phải toàn bộ metadata cuối.

### 14.3. Opaque asset ID thay raw path

API `digest('/data/...')` hoặc `digest('file:///...')` đẩy việc chọn file sang runtime caller và làm scope khó kiểm. Asset resolver nên map opaque ID sang storage đã authorize. Các kiểm cần gồm traversal, symlink/replacement risks theo storage, ownership và revision stability.

Không giả “nằm trong sandbox” là đủ nếu sandbox chứa dữ liệu nhiều accounts. App vẫn phải kiểm asset thuộc scope nào và callback không ghi result sang account mới.

### 14.4. Hash không phải authorization hoặc encryption

SHA-256 giúp đối chiếu bytes, không mã hóa tài liệu và không chứng minh caller có quyền đọc. Hash tài liệu nhạy cảm cũng có thể là metadata cần bảo vệ theo threat model, nhất là nếu có thể dùng để nhận diện tài liệu đã biết.

Không log toàn digest kèm user/account/file name mặc định. Chỉ ghi correlation/outcome/size buckets khi đủ; evidence cần digest thật có thể được lưu trong nơi được kiểm soát quyền đọc.

### 14.5. Giới hạn input là kiểm tài nguyên

Length/range validation, maxBytes, max concurrent requests và bounded queue giúp tránh memory/CPU/I/O bị dùng ngoài dự kiến. Không tin UI đã disable nút thì native không nhận concurrent calls; consumer khác hoặc lỗi logic có thể gọi trực tiếp.

Ví dụ admission policy fixture:

~~~yaml
limits:
  requestIdCharacters: 128
  assetIdCharacters: 128
  maxBytes: 67108864
  activeRequestsPerEngine: 1
  queuedRequestsPerEngine: 0
  onCapacityExceeded: busy
  diagnosticPayload: "no raw file bytes or paths"
~~~

Đây là policy học tập cần đo/chọn theo sản phẩm. Không suy mọi plugin nên dùng một active request; sensor streams, parallel uploads và batch document processing có mô hình khác.

### 14.6. Debug surface phải có giới hạn

Example app có thể có nút tạo fixture `abc`, in byte count và dump capabilities. Release app không nên có generic catalog dump, arbitrary file reader hoặc API override scope để tiện support.

Nếu giữ diagnostics public, nó chỉ trả metadata đã duyệt và không cho caller mutate authorization. Kiểm exported API/symbols và feature flags trong release consumer, không chỉ hide debug screen ở UI.

### 14.7. Dependency supply chain đi theo plugin

Một package Dart nhỏ có thể kéo native binary lớn cùng transitive dependencies. Ghi source/version/checksum theo hệ thống build, license, resources và symbols. Nếu binary được tải từ URL không khóa, build sau có thể khác dù pubspec giữ cùng version.

Không đặt download script thực thi code tùy ý trong consumer build mà không review. Pin/tool verification giúp biết artifact nào thực sự được link; nó không thay đánh giá behavior/privacy của SDK.

## 15. Đóng gói Android/iOS và kiểm consumer độc lập

### 15.1. Package build và consumer build là hai điều kiện

Plugin source compile trong example local chưa chứng minh consumer cài package từ registry/artifact có đủ code/resources. Local path dependency có thể thấy file nằm ngoài danh sách package hoặc vô tình dùng cấu hình app demo.

Cần kiểm tối thiểu:

~~~text
plugin native core unit tests
  -> plugin example app build/run
  -> package archive/content inspection
  -> fresh independent consumer installation
  -> Android release and iOS device archive
  -> intended distribution-like install when required
~~~

Mỗi bước trả lời câu hỏi khác. Không dùng một unit test mock MethodChannel để tuyên bố AAR/XCFramework đã được link vào ứng dụng.

### 15.2. Android dependency và toolchain matrix

Ghi rõ minSdk, compile/target compatibility của consumer, Kotlin/JDK/AGP constraints, native ABI nếu có C/C++ và dependency versions. Tránh plugin tự ép toàn bộ app nâng toolchain ngoài range đã công bố mà release notes không nói.

Nếu vendor cung cấp AAR:

- Kiểm AAR nguồn và quyền redistribute.
- Kiểm transitive dependency requirements.
- Kiểm manifest contributions.
- Kiểm JNI libraries/ABIs nếu có.
- Kiểm consumer shrinker rules theo SDK thực.
- Kiểm resources và resource name conflicts.
- Kiểm release consumer khi minification bật theo setup sản phẩm.

Không thêm keep rule `-keep class ** { *; }` cho toàn ứng dụng để chữa lỗi chưa xác định. Nếu SDK dùng reflection, rule cần theo tài liệu và bằng chứng consumer release.

### 15.3. iOS dependency và binary slices

Nếu dùng Apple framework/XCFramework, kiểm supported platform/architecture, deployment target, static/dynamic linkage, resources và symbols. Simulator slice không thay device slice; CPU architecture giống nhau cũng chưa đủ nếu platform variant khác.

Nếu template dùng Swift Package Manager hoặc CocoaPods, giữ integration path nhất quán với phiên bản Flutter/toolchain đã chọn. Không duy trì hai cơ chế link cùng binary mà không hiểu duplicate symbols/resource behavior.

AssetDigest dùng Foundation/CryptoKit trong mẫu nên không có vendor binary để redistribute. Khi thêm SDK thật, build matrix phải mở rộng tương ứng; không giữ checklist “không có dependency native” từ phiên bản trước.

### 15.4. Package contents kiểm theo allowlist

Trước publish nội bộ hoặc public, inspect package archive:

~~~text
public Dart API files are present
native platform sources/build metadata are present
required resources/models/license notices are present
generated bindings match schema strategy
example fixtures contain no production data
no keystore, p12, API private keys or tokens
no local absolute paths or developer-only dependency references
no large unintended build caches or temporary native artifacts
~~~

Nếu phân phối binary, checksum/provenance/symbol retention theo quy trình tổ chức. Một archive nhỏ không tự tốt nếu thiếu resource; một archive lớn cần giải thích phần dung lượng có ích.

### 15.5. Consumer test không copy example config một cách vô thức

Tạo app nhỏ mới, chỉ thêm dependency theo tài liệu công bố, rồi làm integration steps được yêu cầu. Nếu phải đọc source example để đoán một bước init chưa có docs, đó là finding documentation/integration contract.

Với AssetDigest, consumer native phải cung cấp catalog adapter qua đường bootstrap đã chọn. Test cần kiểm cả trạng thái chưa configure trả lỗi rõ và trạng thái cấu hình đúng thực hiện digest. Không hide prerequisite bằng static singleton chỉ có trong example.

### 15.6. Release build phát hiện gì khác debug?

| Bề mặt | Vì sao debug có thể che lỗi |
| --- | --- |
| Registration | Hot reload/dev setup giữ trạng thái đã khởi tạo |
| Android shrinker | Class/method reflection bị loại trong release |
| iOS linking | Debug simulator khác device archive/link flags |
| Resources | Local development paths tồn tại trên máy dev |
| Native symbols | Binary/symbol slice không khớp artifact phát |
| Permissions/config | Debug flavor có metadata khác production |
| Timing | Debug overhead che hoặc làm đổi races/capacity |
| Dependencies | Local path/cache có file không có trong package |

Vì vậy acceptance cần release consumer phù hợp. Không cần chạy mọi test trên mọi build mode, nhưng các đường chạm packaging/linking phải có evidence bản được phát.

### 15.7. Semantic versioning cần xem nhiều lớp

Đổi public Dart signature là thay API. Đổi wire schema, minimum OS, native dependencies hoặc behavior/error codes cũng có thể phá consumer dù method name giữ nguyên. Changelog cần nói cụ thể phần nào thay và migration path.

Ví dụ thay `byteCount` từ bytes sang KiB là breaking semantic change dù type vẫn `int`. Đổi `asset_unavailable` thành success với empty digest là thay contract nguy hiểm, không được gọi “fix null handling”.

### 15.8. Compatibility matrix có owner

~~~yaml
pluginRelease: "example release label"
consumerFramework: "pinned Flutter/Dart range tested"
android:
  toolchain: "tested Kotlin/AGP/JDK references"
  osRange: "supported and tested cohorts"
  architectures: "if native binaries are present"
ios:
  toolchain: "tested Xcode/Swift references"
  deploymentTarget: "declared minimum"
  deviceAndSimulatorSlices: "actual supported set"
contract:
  publicApiRevision: 1
  transportStrategy: "manual channel OR generated bindings"
  generatedToolVersion: "if applicable"
ownership:
  maintainerRole: "mobile platform"
  consumerAppOwner: "FieldArchive team"
  securityDependencyOwner: "assigned role"
~~~

Không viết “Android/iOS supported” rồi bỏ range/limits. Matrix không cần bao phủ mọi version từng tồn tại; nó phải nói rõ scope đã được support và scope mới chỉ có compile evidence.

## 16. Biến capability thành React Native module hoặc KMP adapter

### 16.1. Giữ native core, thay framework adapter

`DigestService` và `AssetResolver` không biết Flutter có thể tái dùng trong một app React Native nếu native packaging và storage semantics phù hợp. Phần channel entrypoint/Dart API phải thay bằng integration của RN. Không copy MethodChannel vào RN rồi gọi đó là native module.

Với KMP app, có thể không cần một plugin kiểu Flutter/RN. Shared use case gọi port và native composition root inject implementation, hoặc dùng platform-specific declarations thích hợp. Điều cần reuse là capability contract/core, không phải cố giữ một transport framework không cần thiết.

### 16.2. React Native Turbo Native Module pipeline

RN hướng dẫn quy trình typed specification → Codegen → native implementation → đăng ký vào runtime. Generated interfaces là một phần contract của module, cùng code handwritten mà native team cung cấp. [Native Modules: Introduction](https://reactnative.dev/docs/turbo-native-modules-introduction)

Không dùng hướng dẫn legacy bridge và New Architecture lẫn nhau trong cùng skeleton mà không xác định framework version/architecture. Một module compile theo template cũ có thể không khớp runtime consumer đang dùng.

### 16.3. Specification shape minh họa

~~~typescript
import type {TurboModule} from 'react-native';
import {TurboModuleRegistry} from 'react-native';

export type DigestInput = {
  requestId: string;
  assetId: string;
  assetRevision: number;
  maxBytes: number;
};

export type DigestOutput = {
  requestId: string;
  assetId: string;
  assetRevision: number;
  algorithm: string;
  digestHex: string;
  byteCount: number;
};

export interface Spec extends TurboModule {
  digestAsset(input: DigestInput): Promise<DigestOutput>;
}

export default TurboModuleRegistry.getEnforcing<Spec>(
  'NativeAssetDigest',
);
~~~

Đây là specification shape cần kiểm với Codegen-supported types của RN version thực, không là cam kết mọi version chấp nhận toàn bộ alias/object shape trên. Validate number integer/range ở native; JavaScript `number` không biểu diễn chính xác mọi integer 64-bit.

### 16.4. Codegen không phải implementation

Sau khi generated interfaces có mặt, native class vẫn phải decode/validate, gọi core đúng executor, settle Promise theo contract và register đúng module name. Class Kotlin/ObjC++/Swift adapter phải theo generated base/protocol của version đã chọn.

`NativeAssetDigest` trong registry, metadata/codegen config và native registration phải khớp. Lỗi “module not found” cần kiểm wiring trước khi sửa digest algorithm. [Using Codegen](https://reactnative.dev/docs/the-new-architecture/using-codegen)

### 16.5. Promise type không hứa cancellation

Nếu consumer cần cancel, thiết kế request ID/cancel API hoặc abstraction tương ứng được framework hỗ trợ. Một Promise reject do screen unmount không tự stop native stream. Phần này nối với contract vòng đời: operation owner và terminal outcome phải có quy tắc rõ.

Không thêm event emitter/progress chỉ vì một module mẫu có sẵn. AssetDigest one-shot có thể trả outcome một lần; chỉ thêm progress khi sản phẩm có nhu cầu và event rate/capacity đã được thiết kế.

### 16.6. KMP port nhỏ

~~~kotlin
interface AssetDigestPort {
    suspend fun inspect(
        assetId: String,
        revision: Long,
        maxBytes: Long
    ): AssetDigestOutcome
}

sealed interface AssetDigestOutcome {
    data class Success(
        val assetId: String,
        val revision: Long,
        val digestHex: String,
        val byteCount: Long
    ) : AssetDigestOutcome

    data class Failure(val code: String) : AssetDigestOutcome
}
~~~

Đây là common-facing port shape, không triển khai lại chủ đề Kotlin/Swift export. Native source set/app adapter gọi service và map result; shared domain không nhận FileHandle/InputStream. Nếu export port qua language boundary, generated API/types cần review theo toolchain như bài interop riêng.

### 16.7. Không xây một abstraction quá rộng cho mọi framework

Một package nội bộ có thể tách native core dùng lại và framework adapters riêng. Nhưng giữ tất cả Flutter, RN, KMP, MAUI, web trong một public API khổng lồ có thể làm maintenance khó hơn nhu cầu thực.

Chọn consumers hiện có và kế hoạch gần có evidence. Định nghĩa contract core ổn định; chỉ thêm adapter mới khi có owner/toolchain/test consumer cho nó. “Hỗ trợ framework” là trách nhiệm release, không chỉ thêm folder source.

## 17. Kiểm thử từ contract đến thiết bị

### 17.1. Sáu lớp kiểm cần phân biệt

| Lớp | Kiểm điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| Public facade unit | Validation và mapping outcomes | Native registration/linking |
| Transport codec | Payload types, fields và correlation | Native file access thật |
| Native core unit | Streaming/count/limit/error semantics | Engine integration |
| Native adapter integration | Resolver/SDK thật trong scope | Consumer package distribution |
| Consumer build/run | Registration, dependencies và resources | Mọi device/OS chưa thử |
| Release/device acceptance | Behavior của artifact thực | Production readiness ngoài scope |

Unit tests nhanh giúp cô lập lỗi, device tests giúp thấy platform behavior. Không bỏ lớp rẻ rồi dồn mọi câu hỏi vào một E2E flaky; cũng không thay mọi native test bằng mock MethodChannel luôn success.

### 17.2. Known-answer vectors

Hai vector raw bytes chuẩn để tự đối chiếu SHA-256:

~~~text
Input bytes: empty sequence
Byte count: 0
SHA-256:
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855

Input bytes: ASCII abc, no newline
Hex input bytes: 61 62 63
Byte count: 3
SHA-256:
ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
~~~

Không dùng một file tạo bằng editor có newline cuối mà mong vector `abc` vẫn đúng. Fixtures cần tạo bytes rõ ràng, so byte count trước khi so hash. Known vector chỉ kiểm thuật toán/format cho input ấy; không chứng minh authorization hoặc immutable revision.

### 17.3. Native core unit cases

Dùng fake resolver/lease để tạo:

- Empty stream.
- Three-byte stream `abc`.
- Short reads với chunks không đều.
- Metadata size vắng.
- Declared size lớn hơn limit.
- Actual size vượt limit dù metadata nhỏ.
- IOException/read error giữa chừng.
- Wrong asset/revision returned by faulty resolver.
- Stream close/lease close path theo contract.
- Input mutable không được resolver chấp nhận như immutable revision.

Fake nên mô tả failure thật, không chỉ trả `ByteArrayInputStream` cho mọi tình huống. Tách outcome digest failure khỏi cleanup diagnostics nếu core contract yêu cầu.

### 17.4. Transport malformed payload cases

~~~text
missing protocolRevision
unsupported protocolRevision
null assetId
blank or oversized requestId
fractional revision
negative revision
zero/negative limit
Boolean in integer field
response with mismatched requestId
response with wrong assetRevision
response with uppercase or nonhex digest under lowercase policy
response byteCount greater than requested limit
~~~

Mỗi case cần expected code/state. Nếu policy cho forward-compatible fields, unknown field handling được định nghĩa rõ; không tự reject hoặc ignore mọi field mới ở mọi API.

### 17.5. Consumer registration test

Một test có ý nghĩa gọi qua public API trong app có engine thật và native plugin đã đăng ký. Kiểm trước configure nhận lỗi dự kiến, sau configure với native fixture catalog nhận vector đúng. Dùng exact framework/plugin/native versions và ghi artifact context.

Mock channel test chỉ xác nhận Dart gọi đúng method/envelope. Nó không phát hiện native class chưa được đóng gói, channel khác tên hoặc iOS registrar chưa chạy.

### 17.6. File lớn và memory

Với fixture 12 MiB, 64 MiB và vượt limit theo policy, đo peak memory, thời gian native processing và thời gian end-to-end. Không suy memory bằng file size × số lần copy trên giấy rồi báo kết quả thật.

Mong đợi thiết kế streaming là không cần giữ toàn file trong memory để trả digest. Allocator/runtime vẫn có overhead và caching; evidence profiler cần ghi thiết bị/build mode. Nếu peak tăng bất thường, kiểm base64 conversion, hidden SDK copy hoặc queue concurrent trước khi tăng heap.

### 17.7. Threading và responsiveness

Test UI vẫn đáp ứng trong lúc đọc file lớn và không có blocking read trên main/JS/UI executor. Có thể instrument entry/worker/result stages bằng timestamps/correlation IDs không chứa payload.

Không đặt một SLA cứng cho mọi thiết bị chỉ vì desktop simulator đọc nhanh. Chọn budget sản phẩm và device cohort thực, rồi báo p50/p95 nếu có đủ mẫu. Một lần chạy không có phân phối latency để gọi p95 có ý nghĩa.

### 17.8. Interruption cases liên quan capability

Không triển khai lại toàn bộ ownership trong bài, nhưng acceptance của module phải có:

~~~text
engine detaches while digest is queued/running
consumer screen closes before result
account scope changes before result persistence
process ends before operation returns
asset access is revoked or source disappears
native read blocks/fails under storage conditions
application restarts with upload still pending
~~~

Kết quả cần theo contract: operation in-memory không tự có durable completion sau process death; outbox/originals vẫn do app giữ. Plugin không được tự xóa asset để “cleanup request”.

### 17.9. Cross-platform parity

Cùng fixtures bytes/asset revision, Android/iOS phải trả algorithm, digest format và byteCount cùng semantics. Error parity so business meaning; native cause codes có thể khác và được giữ trong diagnostics riêng.

Một platform không có capability có thể trả unsupported hợp lệ. Không giả kết quả parity bằng cách dùng cùng fake response ở Dart cho cả hai rồi bỏ native test.

### 17.10. Test package như người dùng mới

Build một consumer không tham chiếu thư mục plugin source ngoài dependency. Dọn setup theo cơ chế dự án cho phép, cài dependency từ package artifact dự định phát và làm đúng docs. Nếu cần native bootstrap, thực hiện qua documented API.

Ghi những bước manual còn lại. Bước manual hợp lệ cần có lý do; bước undocumented là defect. Mục tiêu là consumer có thể tích hợp từ contract và package, không cần tác giả plugin ngồi cạnh chỉ đường.

## 18. Ma trận 64 ca PLG-01–PLG-64

### 18.1. Quy ước kết quả

Ma trận dưới đây là **test designs chưa chạy**. `PASS` chỉ dùng khi đã có observed trên đúng scope. `FAIL` có mismatch, `BLOCKED` thiếu điều kiện/evidence, `NOT_RUN` chưa thực hiện và `N/A` có lý do kiến trúc được ghi rõ.

Không cộng N/A thành PASS hoặc dùng overall rate bù một mandatory data/security/integration failure. Mỗi row cần plugin/framework/native SDK version, platform, artifact và test evidence khi áp dụng thực tế.

### 18.2. Gap và public contract: PLG-01–PLG-08

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-01 | Yêu cầu chưa nêu capability thiếu cụ thể | Gap analysis BLOCKED, không bắt đầu wrapper rộng |
| PLG-02 | Thuật toán shared đáp ứng đủ, native không có lợi ích đã chứng minh | Xem lại quyết định plugin theo constraints |
| PLG-03 | Native SDK không hỗ trợ device mục tiêu | Unsupported/đổi product plan, bridge không tạo API |
| PLG-04 | Caller truyền path tùy ý thay asset ID | Input không được API public cho phép |
| PLG-05 | Required public model field thiếu | Invalid argument/response theo phía phát hiện |
| PLG-06 | Native trả unknown error code | Fallback an toàn, không success |
| PLG-07 | Byte unit đổi bytes thành KiB không đổi API version | Compatibility finding |
| PLG-08 | Capability discovery nói ready nhưng catalog chưa wire | State contract FAIL |

### 18.3. Codec/schema: PLG-09–PLG-16

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-09 | Revision số thập phân | Reject, không truncate |
| PLG-10 | Boolean ở integer field | Reject theo schema |
| PLG-11 | requestId rỗng/vượt bound | Reject trước native work |
| PLG-12 | Response requestId khác invocation | Invalid response, không persist |
| PLG-13 | digestHex sai length/nonhex | Invalid response |
| PLG-14 | response byteCount âm/vượt requested limit | Invalid response |
| PLG-15 | Schema đổi nhưng một generated platform binding cũ | Regeneration/compile check FAIL |
| PLG-16 | Generator version không khóa | Reproducibility finding trước release |

### 18.4. Native core: PLG-17–PLG-24

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-17 | Empty byte sequence | Count 0 và known digest đúng |
| PLG-18 | ASCII abc không newline | Count 3 và known digest đúng |
| PLG-19 | Short reads không đều | Digest/count bằng cùng full bytes |
| PLG-20 | Metadata size vắng | Actual count vẫn được kiểm |
| PLG-21 | Metadata nhỏ nhưng stream vượt limit | too_large, không prefix success |
| PLG-22 | Read lỗi giữa chừng | Failure, không digest toàn file giả |
| PLG-23 | Resolver trả revision khác requested | revision_mismatch |
| PLG-24 | Resolver không giữ bytes immutable | Không claim revision-stable result |

### 18.5. Registration và host: PLG-25–PLG-32

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-25 | Plugin metadata class name sai | Consumer integration phát hiện registration fail |
| PLG-26 | Native channel name khác Dart | Không nhầm thành file/digest error |
| PLG-27 | Automatic và manual registration trùng | Phát hiện wiring instance không rõ |
| PLG-28 | Custom engine không register module | Missing module được chẩn đoán đúng lớp |
| PLG-29 | Catalog chưa cấu hình | not_configured, không crash/default broad access |
| PLG-30 | Hai engines với catalog scopes riêng | Routing/scopes không trộn |
| PLG-31 | Engine detach khi worker chưa trả | Outcome/cleanup theo lifecycle contract |
| PLG-32 | Capacity đã đầy | busy hoặc queue policy đã duyệt, không vô hạn |

### 18.6. Packaging và native SDK: PLG-33–PLG-40

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-33 | Android release shrinker bật | Module/SDK vẫn hoạt động theo documented rules |
| PLG-34 | iOS chỉ có simulator binary slice | Device archive BLOCKED/FAIL, không claim iOS ready |
| PLG-35 | Resource/model vắng trong package | Consumer integration FAIL |
| PLG-36 | Local path dependency che file thiếu | Fresh package consumer phát hiện |
| PLG-37 | SDK license không cho redistribution theo plan | Packaging decision BLOCKED |
| PLG-38 | SDK thêm network/analytics behavior | Data/privacy review trước phân phối |
| PLG-39 | Native dependency update thay min OS | Compatibility/migration review |
| PLG-40 | SDK xử lý partial document | Không map thành full success ngoài contract |

### 18.7. Quyền và dữ liệu: PLG-41–PLG-48

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-41 | Asset của B được A request | Resolver deny theo policy, không lộ bytes |
| PLG-42 | Caller tự báo owner=A cho asset B | Không tự cấp quyền từ client string |
| PLG-43 | Source ngoài mất grant trước digest | Typed unavailable/recovery, không broad fallback |
| PLG-44 | Plugin thêm permission không cần | Capability finding có owner |
| PLG-45 | Native exception chứa path/token | Public/log redaction giữ dữ liệu |
| PLG-46 | Hash thành công bị dùng mark upload ACK | Workflow invariant FAIL |
| PLG-47 | A logout/B login trước result | Result A không ghi vào B |
| PLG-48 | Digest failure làm xóa pending original | Data integrity FAIL/NO-GO |

### 18.8. Hiệu năng và consumer parity: PLG-49–PLG-56

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-49 | 12 MiB file trên device được chọn | Đo latency/memory, không giả desktop result |
| PLG-50 | 64 MiB đúng policy limit | Complete hoặc failure có nghĩa, không UI block |
| PLG-51 | 64 MiB + 1 byte | too_large theo fixture |
| PLG-52 | Burst concurrent requests | Admission/queue bounded |
| PLG-53 | Large bytes/base64 qua channel ngoài thiết kế | Payload/performance contract finding |
| PLG-54 | Android/iOS cùng bytes | Digest/count/format parity |
| PLG-55 | Platform unsupported | Fallback product đúng, không fake success |
| PLG-56 | Chỉ mock transport PASS | Native/consumer scopes vẫn NOT_RUN |

### 18.9. Release và maintenance: PLG-57–PLG-64

| ID | Ca kiểm | Oracle |
| --- | --- | --- |
| PLG-57 | Public API đổi nullability/error semantics | Compatibility review và migration |
| PLG-58 | Package archive chứa secrets/build caches | Package content gate FAIL |
| PLG-59 | Consumer dùng version range chưa kiểm | Ghi limitation/compatibility gap |
| PLG-60 | Docs thiếu native bootstrap bắt buộc | Integration documentation FAIL |
| PLG-61 | Plugin upgrade với 24 records/8 originals pending | Data/operation IDs còn trước ACK |
| PLG-62 | Native SDK security fix cần update | Owner/cadence và regression scope rõ |
| PLG-63 | Mandatory case BLOCKED nhưng tổng PASS cao | Decision BLOCKED, không lách bằng rate |
| PLG-64 | End-to-end public API → native core → release consumer | Có evidence scope đầy đủ để xét decision |

### 18.10. Mẫu evidence một ca

~~~yaml
caseId: PLG-54
pluginRelease: "exact version/commit"
contractRevision: 1
platformRuns:
  android:
    artifactReference: "exact consumer build/hash"
    osDevice: "actual setup"
    observed: NOT_RUN
  ios:
    artifactReference: "exact consumer build/hash"
    osDevice: "actual setup"
    observed: NOT_RUN
input:
  assetFixture: "immutable raw bytes fixture reference"
  revision: 3
  expectedByteCount: "measured from fixture"
expected:
  algorithm: sha256
  sameDigestForSameBytes: true
status: NOT_RUN
evidence: []
owner: "assigned plugin reviewer role"
~~~

Mẫu cố ý chưa có PASS. Điền observed digest/count thực ở nơi có quyền đọc phù hợp; không dùng hash placeholder làm evidence.

## 19. Tình huống nghiệm thu: AssetDigest RC1 chưa sẵn sàng

### 19.1. Các quan sát giả lập

Giả sử nhóm kiểm RC1 thu được:

| Finding | Observed synthetic | Contract bị ảnh hưởng |
| --- | --- | --- |
| AD-01 | Android decoder nhận revision 3.8 rồi truncate thành 3 | Exact integer input |
| AD-02 | iOS đọc toàn file vào Data trước hashing | Streaming/capacity design |
| AD-03 | Custom engine không có native catalog bootstrap | Ready/not_configured integration |
| AD-04 | Android SDK helper thêm broad storage permission không dùng | Capability minimization |
| AD-05 | Sau digest success, caller xóa original dù chưa server ACK | Data workflow invariant |

Không có scan/build thật trong bảng. Đây là dữ kiện đặt ra để thực hành phân lớp: có lỗi transport, implementation, integration, packaging và use case ở consumer.

### 19.2. Đừng gán mọi lỗi cho bridge

AD-01 nằm ở validation/codec semantics, không phải SHA-256 algorithm. AD-02 nằm ở native I/O/memory strategy, dù transport chỉ trả map nhỏ. AD-03 là wiring instance/engine. AD-04 là dependency/manifest surface. AD-05 là consumer workflow; plugin không upload nhưng outcome bị caller hiểu quá rộng.

Một lần đổi MethodChannel sang Pigeon có thể giảm AD-01 nếu schema/validation đúng, nhưng không tự chữa bốn finding còn lại. Code generation là công cụ contract, không phải thay thế kiến trúc storage hoặc release integration.

### 19.3. Kế hoạch sửa theo evidence

~~~text
AD-01:
  reject fractional/Boolean/noninteger values;
  add malformed payload fixtures and native codec integration test.
AD-02:
  replace full Data load with bounded read loop;
  profile on target device using large immutable fixture.
AD-03:
  document and implement the chosen native bootstrap route;
  test not_configured before wiring and success after wiring.
AD-04:
  trace manifest contribution to SDK helper/config;
  remove unnecessary surface through supported configuration;
  inspect final release manifest and retest file access.
AD-05:
  separate digest state from upload acknowledgment;
  retain originals until canonical ACK and retention policy permits cleanup.
~~~

Mỗi fix có candidate/evidence mới khi artifact đổi. Không sửa report RC1 thành xanh; giữ lịch sử finding và link tới RC2 retest.

### 19.4. RC2 acceptance theo lớp

- **Public API/transport:** input exact types/ranges, response correlation và failure mapping.
- **Native core:** known vectors, short reads, limit enforcement và no prefix success.
- **Native integration:** resolver authorize immutable revision và resource access hợp lệ.
- **Consumer build:** plugin registration, bootstrap, dependencies và release artifacts.
- **Data workflow:** 24 records/8 originals còn trước ACK, operation ID không bị digest request thay thế.
- **Performance:** measured latency/memory trong budget sản phẩm trên devices được chọn.

Nếu performance còn chưa đo, không gọi “streaming memory PASS” chỉ vì code dùng buffer. Nó là thiết kế có cơ sở nhưng cần actual evidence để kết luận trên device.

### 19.5. Release decision giả định

RC1 **NO-GO** vì AD-05 vi phạm dữ liệu bắt buộc và các integration/validation gaps còn mở. RC2 chỉ có thể xét GO trong scope khi mandatory gates đạt, package consumer đúng và owner duy trì đã được phân công.

Nếu chưa có iOS device archive, iOS scope phải BLOCKED/NOT_RUN. Android PASS không tự cấp trạng thái ready cho cả plugin đa nền tảng.

## 20. Bài tập độc lập A–J

### 20.1. Quy tắc làm bài

Mỗi phần độc lập, trừ timeline nằm trong phần ấy. Mọi data/IDs là synthetic. Hãy giải đề trước rồi đọc đáp án tự đối chiếu ở mục 21. Không gọi test đã PASS chỉ vì expected được ghi rõ trong đề.

Đầu ra mỗi phần gồm kết luận, lý do theo contract, lớp cần sửa và evidence cần thêm. Những bài tính toán cần giữ đơn vị byte/KiB/MiB rõ ràng.

### 20.2. A — có cần plugin không?

Một app có toàn bộ bytes trong shared runtime và cần hash file 200 KiB vài lần một ngày. Package shared được duy trì đã đáp ứng algorithm/format và device budget trong phép đo được cho. Nhóm muốn viết plugin mới vì “native chắc nhanh hơn”.

Hãy đưa ra quyết định có điều kiện, thông tin còn thiếu và tiêu chí nào có thể làm quyết định thay đổi. Không suy mọi hashing đều cần native hoặc mọi plugin đều không đáng viết.

### 20.3. B — giới hạn và đơn vị

Fixture chọn `maxBytes=64 MiB`, chunk 64 KiB. File A có 12 MiB; file B có `64 MiB + 1 byte`.

Nộp:

1. 64 MiB bằng bao nhiêu bytes?
2. 64 KiB bằng bao nhiêu bytes?
3. File A có bao nhiêu chunk đầy nếu mọi read đúng 64 KiB?
4. B phải success hay `too_large` theo fixture?
5. Vì sao số lần read thực không nhất thiết bằng phép chia lý tưởng?

### 20.4. C — hash raw bytes

Consumer ghi text `abc` bằng editor và file có newline LF cuối. Test expected dùng SHA-256 vector của ASCII `abc` không newline. Native trả digest khác expected nhưng byteCount=4.

Hãy xác định có đủ evidence nói native hashing sai không; fixtures cần sửa thế nào; vì sao không trim file trong plugin để test xanh nếu contract nói raw bytes.

### 20.5. D — schema lệch

Dart request schema revision mới thêm required field `assetRevision`, Android generated bindings đã regenerate, iOS bindings vẫn từ schema cũ. Unit test Dart dùng fake transport trả success; iOS consumer chưa build.

Nộp trạng thái từng lớp đã kiểm, root cause integration có thể gặp và pipeline cần sửa. Có được phát package vì Dart tests xanh không?

### 20.6. E — immutable revision chưa được đảm bảo

Resolver mở file mutable của asset revision 3. Trong lúc digest, một luồng khác ghi đè giữa file nhưng giữ cùng byte size. Metadata trước/sau có cùng size và timestamp được làm tròn nên trông giống nhau.

Hãy đánh giá claim “digest của revision 3”, hai phương án storage/lease hợp lệ có điều kiện và bằng chứng nào metadata equality không cung cấp. Không đề xuất retry vô hạn cho đến khi tình cờ không có writer.

### 20.7. F — missing module hay file lỗi?

Consumer dùng custom Flutter engine. Dart gọi `digestAsset`; native method handler chưa từng được đăng ký ở engine đó. UI hiện “tài liệu không tồn tại” vì catch mọi exception thành `asset_unavailable`.

Nộp root cause layer, mapping lỗi cần thay, thông tin diagnostic đủ và test nào bắt được. Có cần sửa SHA-256 service hoặc yêu cầu broad storage permission không?

### 20.8. G — memory và concurrency

Một iOS implementation load full file 40 MiB vào Data. Ba requests cùng chạy và implementation còn tạo một bản copy đầy đủ cho mỗi request trước hashing. Bỏ qua mọi overhead khác trong phép tính học tập.

Nộp lower-bound bytes cho hai full buffers × ba requests, đổi sang MiB; vì sao số đo peak thực có thể cao hơn; streaming và admission policy giúp vấn đề nào, chưa tự chứng minh vấn đề nào.

### 20.9. H — percentage và mandatory gate

Kế hoạch có 64 checks: 56 PASS, 3 FAIL, 2 BLOCKED, 2 NOT_RUN, 1 N/A có lý do. Một FAIL là original bị xóa trước ACK; đó là mandatory gate.

Nộp số checks có kết quả PASS/FAIL, số chưa có evidence kết luận, tỷ lệ PASS trong checks có kết quả, và decision. Không dùng N/A hoặc overall percentage để bù data loss.

### 20.10. I — hai request IDs

A bắt đầu digest `REQ-DIGEST-240-1` cho asset revision 3. Mạng chưa có nên upload `OP-UPLOAD-240-1` vẫn PENDING. App tính lại digest sau restart bằng request `REQ-DIGEST-240-2` cho cùng immutable revision.

Nộp vì sao request digest có thể đổi nhưng logical upload operation không tự đổi; những fields cần so trước persist result; điều kiện cleanup original theo fixture.

### 20.11. J — public capability chưa có implementation

Package metadata khai Android/iOS. Android implementation đã có native integration evidence. iOS class trả một map success với digest hardcoded từ fixture để demo UI; chưa đọc asset thật, chưa device archive.

Nộp trạng thái iOS, cách công bố support đúng và việc cần làm trước khi claim parity. Có được coi hardcoded success là fallback hợp lệ không?

### 20.12. Dossier người học nộp

~~~text
capability gap and selected alternative
public API and wire/schema strategy
native dependency/resolver integration contract
Android and iOS implementation boundaries
bootstrap/registration path for actual host architecture
permission/resource/package requirements
contract/native/consumer test plan and statuses
performance budget and device measurements or NOT_RUN
compatibility/versioning matrix
A-J answers with units and assumptions
mandatory release gates and maintainer ownership
~~~

Dossier đầy đủ không bắt buộc có publish thật. Nó phải phân biệt phần đã làm, phần thiết kế và phần còn thiếu; không tự tạo hashes, logs hoặc device PASS.

## 21. Tự đối chiếu bài tập

### 21.1. Đáp án A — giữ lựa chọn đơn giản khi đủ evidence

Với dữ kiện package shared đã đáp ứng semantics và budget đo trên thiết bị, chưa có lý do kỹ thuật đủ để viết plugin chỉ vì kỳ vọng native nhanh hơn. Tiếp tục dùng package phù hợp hoặc đo thêm nếu có requirement chưa nêu.

Quyết định có thể thay đổi khi bytes do native catalog sở hữu, cần tránh transfer lớn, SDK chỉ có native, target hardware mới hoặc shared implementation không đạt budget thực. Khi ấy PoC phải chạm đúng rủi ro mới, không chỉ đo một microbenchmark khác luồng sản phẩm.

### 21.2. Đáp án B — phép tính có đơn vị

`64 MiB = 64 × 1024 × 1024 = 67.108.864 bytes`. `64 KiB = 65.536 bytes`. File 12 MiB có `12 × 1024 × 1024 / 65.536 = 192` chunks đầy trong trường hợp lý tưởng đã nêu.

File B vượt một byte nên phải `too_large` theo policy fixture. Actual reads có thể short-read hoặc bị I/O/provider behavior chia nhỏ; vòng lặp dùng số bytes thực mỗi lần. Không đếm bằng số chunks × buffer capacity rồi báo byteCount sai.

### 21.3. Đáp án C — input khác vector

Chưa có bằng chứng native hashing sai. ByteCount 4 phù hợp `61 62 63 0a`, trong khi vector `abc` chỉ ba bytes `61 62 63`. Tạo fixture raw bytes chính xác, xác nhận count rồi đối chiếu digest riêng của bytes ấy.

Không trim newline trong plugin vì điều đó đổi contract raw bytes và làm hai files khác nhau bị xử lý như một semantic text. Nếu sản phẩm cần canonicalization text, thiết kế API/algorithm revision khác rõ ràng và test mọi normalization rules.

### 21.4. Đáp án D — fake không chứng minh generated iOS contract

Dart unit tests chỉ chứng minh logic consumer với fake. Android binding regenerate chưa chứng minh iOS compile. iOS scope **NOT_RUN/BLOCKED** cho integration đến khi sinh binding cùng schema/version và build consumer.

Pipeline phải khóa generator, regenerate các targets đồng bộ, kiểm generated diff và compile handwritten implementations/consumers. Không phát package đa nền tảng như đã ready chỉ dựa Dart tests xanh; có thể giới hạn support thực tế nếu product/release policy cho phép và metadata/docs phản ánh đúng.

### 21.5. Đáp án E — metadata giống không là snapshot

Không đủ cơ sở claim digest của revision 3 ổn định. Size/timestamp equality không chứng minh cùng bytes trong suốt read. Có thể cần immutable file per revision, snapshot/copy trước inspect, hoặc read lease/lock thật ngăn writer theo storage contract.

Mỗi phương án phải xử lý atomic publish, failure, ownership và quota phù hợp. Không chỉ thêm check size sau read. Nếu chưa có cơ chế đảm bảo, ghi kiến trúc BLOCKED thay vì hứa revision semantics không làm được.

### 21.6. Đáp án F — wiring lỗi, không phải asset mất

Root cause là registration ở custom engine. `MissingPluginException` hoặc missing module cần được map thành lỗi tích hợp/cấu hình có diagnostic category rõ, không thành tài liệu user không tồn tại.

Kiểm engine ID/reference nội bộ, plugin registration metadata/path, channel/method names và package/native artifacts. Test consumer engine thật bắt được; mock transport không bắt được. Không cần sửa hashing core hoặc thêm broad storage permission vì native handler chưa nhận call.

### 21.7. Đáp án G — lower bound 240 MiB

Hai buffers × 40 MiB × ba requests = **240 MiB**, tương đương `251.658.240 bytes`, trước overhead. Peak thực có thể cao hơn vì allocator, bridge/runtime, SDK copies, temporary objects và hệ thống.

Streaming giảm nhu cầu giữ full-file buffers; admission bounded giảm số requests chạy/đợi ngoài dự kiến. Chúng chưa tự chứng minh peak/latency thật hoặc correctness của immutable snapshot. Cần profiler/device measurements với implementation mới.

### 21.8. Đáp án H — tỷ lệ không vượt data gate

Có **59 checks có kết quả PASS/FAIL**: 56 PASS và 3 FAIL. Có **4 checks chưa có evidence kết luận**: 2 BLOCKED và 2 NOT_RUN. Một N/A loại khỏi scope theo lý do đã ghi, không là PASS.

Tỷ lệ trong checks có kết quả là `56/59≈94,92%`. Mandatory original-before-ACK FAIL dẫn đến **NO-GO**, bất kể tỷ lệ. Những checks chưa chạy vẫn cần xử lý theo scope, không được làm tròn thành đạt.

### 21.9. Đáp án I — correlation khác idempotency mutation

Hai digest invocations có request IDs khác để trace từng lần tính; chúng không tự tạo logical upload mới. `OP-UPLOAD-240-1` giữ theo protocol retry/idempotency của mutation đang pending, trừ khi người dùng tạo thay đổi nghiệp vụ mới có quy tắc riêng.

Trước persist result, so asset ID, immutable revision, algorithm, request correlation và session/owner context hiện tại. Original không được cleanup chỉ vì digest xong; cần canonical server ACK và retention policy cho phép theo fixture.

### 21.10. Đáp án J — stub phải lộ rõ là stub

iOS chưa có implementation capability thật và chưa có archive evidence: **NOT_IMPLEMENTED/NOT_RUN**, không parity PASS. Hardcoded success chỉ có thể là fake/test fixture được tách và gắn nhãn rõ, không là production fallback.

Metadata/docs cần công bố support thật. Trước claim iOS, viết resolver/core/adapter, register/wire đúng, kiểm package/device build, known vectors với bytes thật, errors và parity. Unsupported có nghĩa trung thực tốt hơn success giả làm consumer xóa hoặc đồng bộ dữ liệu sai.

## 22. Runbook chẩn đoán plugin/native module

### 22.1. Thu thập đúng dữ kiện

~~~text
consumer app build and artifact reference
plugin package version/commit and package source
framework/runtime architecture and versions
Android/iOS toolchain and OS/device
public API operation and contract/schema revision
engine/module/channel registration route
native SDK/dependency versions and binary slices
request correlation, asset revision and safe outcome code
observed stage: import/build/link/register/decode/read/reply/persist
expected vs observed and evidence references
~~~

Không log token, file contents, private paths hoặc toàn exception userInfo chỉ để có nhiều dữ liệu. Dữ kiện đủ là dữ kiện phân biệt được lớp lỗi và tái hiện scope.

### 22.2. Module/channel không tìm thấy

Kiểm package dependency có native platform implementation không, metadata class/module name, consumer build sau thêm native code và runtime/engine thực. Xác nhận automatic/manual registration không bị bỏ hoặc trùng. So channel/module names từ public adapter đến native entrypoint.

Chỉ khi handler nhận được call mới điều tra decoder/service. Hot reload không thay mọi thay đổi native; thực hiện rebuild/relaunch theo framework khi cần, ghi rõ thao tác. Không “fix” bằng retry vô hạn missing module.

### 22.3. Compile hoặc link lỗi sau thêm SDK

Kiểm binary platform/architecture, deployment/min SDK, linkage mode, transitive dependencies và resource requirements. Tạo consumer tối thiểu để cô lập SDK integration khỏi UI nghiệp vụ. Đọc license/SDK docs đúng version trước khi thêm flags/keep rules.

Không tải binary ngẫu nhiên cùng tên để chữa thiếu slice. Không tắt toàn bộ linker/shrinker optimizations khi chưa biết symbol nào cần giữ; mỗi thay đổi phải có lý do và release consumer test.

### 22.4. Decode lỗi hoặc response invalid

So schema source/generator versions, generated binding revisions, field types và numeric rules. Kiểm missing/null/Boolean/fractional inputs; xác nhận response correlation đúng request và asset revision. Đọc safe payload shape từ test fixture thay vì log tài liệu thật.

Nếu chỉ một platform lỗi, so generated/native adapter implementation của platform ấy. Không nới decoder để nhận mọi kiểu string/number cho “linh hoạt” khi contract cần exactness.

### 22.5. Digest sai hoặc chỉ sai file lớn

Xác nhận raw bytes fixture, newline/encoding, count thực và chunk loop. Kiểm hash có reset mỗi request không, read errors có bị nuốt không, mutable source có được snapshot không và concurrent requests có chia sẻ hasher sai không.

Known vectors giúp cô lập algorithm/format. File lớn còn cần limit/overflow, partial reads, buffer reuse và capacity tests. Không sửa expected hash theo output thực nếu chưa chứng minh input fixture đúng.

### 22.6. UI lag hoặc memory tăng

Ghi entry/worker/result timestamps và native memory evidence trên device/build mode phù hợp. Kiểm file I/O có chạy main không, full-file Data/byte arrays/base64 copies, concurrent queue size và SDK hidden buffering.

Tối ưu theo bottleneck đã đo. Đổi framework transport không tự giúp nếu native service vẫn load toàn file. Tăng max heap không chữa unbounded requests hoặc source mutable.

### 22.7. Chạy debug nhưng release fail

So registration, minification/linking, resources, build configuration, native dependency graph và platform metadata. Cài consumer từ package artifact định phát, không chỉ local path. Kiểm exact dSYM/R8 mapping khi điều tra crash.

Nếu SDK reflection cần keep rule, dùng rule có phạm vi và test. Nếu resources lookup sai bundle, sửa packaging/lookup đúng target. Không coi release error là “toolchain khó chịu” rồi bỏ release gate.

### 22.8. Kết quả đúng nhưng dữ liệu user sai

Nếu result của A ghi vào B, hoặc original bị xóa trước upload ACK, root cause có thể ở consumer use case/session state. Ghi correlation, asset revision và operation ownership an toàn; kiểm callback application point và workflow state machine.

Plugin outcome đúng không miễn trách nhiệm integration. Thêm regression test từ public API đến persistence/upload state, giữ data fixture pending và không gỡ app để làm test dễ hơn.

## 23. Release gates và bàn giao duy trì

### 23.1. Mười sáu gate PLG-G01–PLG-G16

| Gate | Điều cần đạt khi áp dụng | Evidence |
| --- | --- | --- |
| PLG-G01 | Khoảng trống capability được xác định | Gap record và alternatives |
| PLG-G02 | Public API hẹp và semantics rõ | Contract/model/error review |
| PLG-G03 | Input/output validation đúng | Malformed payload fixtures |
| PLG-G04 | Schema/generated code đồng bộ | Generator pin và compile/diff |
| PLG-G05 | Native cores đúng cùng semantics | Known vectors/count/short-read tests |
| PLG-G06 | Asset/SDK adapter authorize đúng | Resolver/SDK integration evidence |
| PLG-G07 | Immutable revision thực sự được bảo đảm | Storage/lease contract và tests |
| PLG-G08 | Registration/bootstrap đúng host | Engine/module consumer run |
| PLG-G09 | Threading/capacity không vượt policy | Main-thread/admission/performance checks |
| PLG-G10 | Lifecycle outcomes theo contract | Detach/cancel/late-result scope tests |
| PLG-G11 | Quyền/resources/dependencies phù hợp | Final artifacts và dependency review |
| PLG-G12 | Package consumer độc lập hoạt động | Package contents + fresh consumer |
| PLG-G13 | Android/iOS release targets được kiểm | Release/device archive/install scope |
| PLG-G14 | Dữ liệu pending và owner không bị phá | 24 records/8 originals/operation evidence |
| PLG-G15 | Versioning/docs/limits chính xác | Changelog/matrix/integration guide |
| PLG-G16 | Có maintainer và release decision | Owner, findings, support/update plan |

Không phải mọi gate cần cùng số tests. Gate có mandatory FAIL không được bù bằng số lượng unit tests xanh; gate BLOCKED phải ghi thiếu điều kiện nào và ai xử lý.

### 23.2. Checklist trước khi gọi plugin “đã hỗ trợ”

- [ ] Capability thực có trên platform/device mục tiêu.
- [ ] Có lý do chọn plugin thay vì package shared hoặc upstream extension.
- [ ] Public API không expose arbitrary path/command/vendor object.
- [ ] Input/output có exact types, ranges, units và stable codes.
- [ ] Generated schema/bindings dùng version đã khóa khi áp dụng.
- [ ] Native core không phụ thuộc framework transport không cần thiết.
- [ ] Android/iOS dùng cùng semantics cho bytes/outcomes đã hứa.
- [ ] Bootstrap/registration có đường tích hợp được document và test.
- [ ] Unsupported/not_configured không bị giả thành success.
- [ ] Native work không block UI và capacity có giới hạn.
- [ ] Permissions/resources/native dependencies được công bố rõ.
- [ ] Package archive có đủ files và không chứa secrets/caches ngoài ý định.
- [ ] Consumer độc lập và release build có evidence.
- [ ] Old pending data/owner/operation IDs giữ đúng theo integration contract.
- [ ] Docs/changelog/compatibility matrix có scope thật.
- [ ] Maintainer có kế hoạch SDK/toolchain/security updates.

### 23.3. Hồ sơ bàn giao

~~~yaml
plugin:
  name: asset_digest
  releaseReference: "actual version/commit"
  packageArtifact: "measured package reference/hash"
contract:
  publicApiRevision: 1
  transport: "selected strategy"
  schemaAndGenerator: "if applicable"
  errorsAndLimits: "published contract reference"
platforms:
  android: "implementation + toolchain + consumer evidence"
  ios: "implementation + toolchain + consumer evidence"
integration:
  bootstrapRoute: "documented native host setup"
  assetResolverContract: "authorization and immutable revision"
  permissionsAndResources: "actual requirements"
quality:
  contractTests: "statuses and evidence"
  nativeTests: "statuses and evidence"
  packageConsumer: "statuses and evidence"
  performance: "device measurements or NOT_RUN"
  dataSafety: "pending data and owner invariants"
maintenance:
  ownerRole: "assigned maintainer"
  dependencyUpdatePolicy: "cadence and security response"
  compatibilityMatrix: "supported/tested scope"
decision:
  result: "GO / NO_GO / BLOCKED"
  mandatoryGates: "PLG-G01..PLG-G16"
  openFindings: "owner and next action"
  approvalReference: "actual authorized workflow reference"
~~~

Đừng điền placeholders thành chứng cứ. Nếu package chưa publish, record nói local/draft artifact; nếu device test chưa chạy, giữ NOT_RUN. Một tài liệu bàn giao trung thực giúp maintainer tiếp tục đúng chỗ hơn một nhãn “ready” không có scope.

### 23.4. Bảo trì sau phát hành

Theo dõi framework/toolchain breaking changes, native SDK fixes, OS behavior, store requirements và consumer issues. Mỗi update cần chọn regression scope từ surface thay đổi: codec, registration, packaging, permissions hoặc algorithm/resolver.

Không chờ plugin có bug mới tìm ai sở hữu. Người duy trì phải biết nơi giữ source, package credentials theo quy trình tổ chức, build matrix, consumer tests và cách tạo bản sửa. Credentials không thuộc public plugin docs hoặc code samples.

## 24. Nguồn chính thức và những điều cần nhớ

### 24.1. Nguồn theo cơ chế

- [Flutter — Developing packages & plugins](https://docs.flutter.dev/packages-and-plugins/developing-packages): package types, platform declarations, templates và plugin organization.
- [Flutter — Platform channels](https://docs.flutter.dev/platform-integration/platform-channels): transport giữa Dart và host platform.
- [Pigeon](https://pub.dev/packages/pigeon): typed schema/bindings và constraints theo phiên bản.
- [Pigeon changelog](https://pub.dev/packages/pigeon/changelog): breaking changes của generated signatures/toolchain requirements.
- [React Native — Native Modules introduction](https://reactnative.dev/docs/turbo-native-modules-introduction): typed specification, Codegen và native registration workflow.
- [React Native — Using Codegen](https://reactnative.dev/docs/the-new-architecture/using-codegen): generation integration với Android/iOS build.
- [Kotlin — Multiplatform platform-specific APIs](https://kotlinlang.org/docs/multiplatform-expect-actual.html): lựa chọn declarations theo target khi không cần plugin framework.
- [Apple — CryptoKit SHA256 incremental update](https://developer.apple.com/documentation/cryptokit/sha256/update(bufferpointer:)): update/finalize theo chunks.
- [Apple — FileHandle read(upToCount:)](https://developer.apple.com/documentation/foundation/filehandle/read(uptocount:)): đọc tối đa một số bytes bằng API phù hợp deployment.
- [Android — App architecture](https://developer.android.com/topic/architecture): phân lớp và dependency boundaries trong app native.

Đối chiếu đúng phiên bản đang triển khai. Đặc biệt, async generator signatures, runtime architecture và template packaging có thể thay đổi. Bài không gắn “latest” vào dependency hoặc tuyên bố mọi API shape đều compile trên mọi toolchain.

### 24.2. Những phản mẫu cần tránh

| Phản mẫu | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Viết wrapper khi chưa rõ gap | Module dư và khó duy trì | Chốt use case/alternatives |
| Generic native executor | Public surface quá rộng | Operation có mục đích và validation |
| Ép kiểu numeric tùy tiện | Sai revision/limit | Exact integer/range contract |
| Hash source mutable | Result không đại diện revision đã hứa | Immutable storage/lease |
| Load toàn file vì bridge async | Memory cao dù UI API trả Future | Streaming native và capacity |
| Edit generated bindings | Sinh lại mất fix, các phía lệch | Sửa schema/generator strategy |
| Stub platform trả success | Consumer tưởng capability thật | Unsupported/NOT_IMPLEMENTED trung thực |
| Debug demo thay consumer release | Bỏ registration/link/resource bugs | Fresh package consumer |
| Plugin success coi upload ACK | Xóa dữ liệu pending | Tách local result và canonical server state |
| Không có maintainer | OS/SDK update làm capability hỏng | Ownership và update plan |

### 24.3. Điểm kết thúc của một lượt triển khai

Một capability mới được đóng thành module có ích khi consumer biết gọi gì, nhận gì và giới hạn ở đâu; native implementation làm đúng semantics; host đăng ký/wire đúng instance; package chứa đủ dependencies/resources; bản release consumer được kiểm; dữ liệu và quyền không bị mở rộng ngoài ý định.

Plugin không xóa khác biệt Android/iOS. Nó gom khác biệt vào một ranh giới nhỏ có thể review và test. Khi không có capability thật, hãy nói unsupported; khi thiếu evidence, hãy ghi BLOCKED/NOT_RUN; khi có success, chỉ khẳng định điều contract đã kiểm chứng. Cách làm ấy giúp shared code sử dụng SDK gốc mà vẫn giữ quyền truy cập, dữ liệu offline và khả năng bảo trì của ứng dụng trong phạm vi được thiết kế.
